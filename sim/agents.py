"""Fireline firefighting units: movement, suppression, refilling and the safety rule.

Each 10-minute step, every unit does ONE thing: wait (cooldown), refill, suppress, or move.
Positions: x = column, y = row (row 0 is north/top).
"""
import heapq
import math
import numpy as np

from data import load_data
from sim import engine
from sim.engine import N, CELL_M, STEP_MIN, UNBURNT, BURNING, SUPPRESSED

MIN_CELLS = 3           # with less than this left, go and refill
FLAT_M_MIN = 1000 / 60 * 6 * math.exp(-3.5 * 0.05)   # Tobler's speed on flat ground: 84 m/min
MAX_SLOPE_DEG = 30      # steeper cells are impassable
SAFETY_RADIUS = 3       # cells
SAFETY_CONE_DEG = 45    # "downwind" = within 45 degrees of the wind direction
DEFAULT_BASE = (N - 4, 3)   # (row, col): bottom-left road area

MOVES = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


# ---------------------------------------------------------------- movement cost
def tobler_kmh(rise_m, dist_m):
    """Tobler's hiking function: fastest slightly downhill, slower uphill."""
    return 6 * math.exp(-3.5 * abs(rise_m / dist_m + 0.05))


def move_minutes(elev, a, b):
    """Minutes to walk from cell a to neighbouring cell b."""
    dist = CELL_M * (1.414 if a[0] != b[0] and a[1] != b[1] else 1.0)
    speed = tobler_kmh(elev[b[0]][b[1]] - elev[a[0]][a[1]], dist)
    return dist / 1000 / speed * 60, dist


_walks = {}


def walk_table(elevation):
    """{(cell, neighbour): (minutes, metres)} for the whole map. Worked out once per terrain."""
    key = hash(elevation.tobytes())
    if key not in _walks:
        elev = elevation.tolist()
        _walks.clear()                          # keep only the terrain in use
        _walks[key] = {((r, c), (r + dr, c + dc)): move_minutes(elev, (r, c), (r + dr, c + dc))
                       for r in range(N) for c in range(N) for dr, dc in MOVES
                       if 0 <= r + dr < N and 0 <= c + dc < N}
    return _walks[key]


def astar(start, goal, goal_radius, walks, blocked):
    """Fastest path (list of cells after start) to within goal_radius cells of goal.
    blocked: 2D bool array of cells we may not enter. Returns None if no path."""
    def h(c):  # optimistic minutes: best speed is 6 km/h -> 1 min per 100 m
        dr, dc = abs(c[0] - goal[0]), abs(c[1] - goal[1])
        return max(0, max(dr, dc) - goal_radius) * 1.0

    def at_goal(c):
        return max(abs(c[0] - goal[0]), abs(c[1] - goal[1])) <= goal_radius

    best = {start: 0.0}
    came = {}
    heap = [(h(start), 0.0, start)]
    while heap:
        _, g, cur = heapq.heappop(heap)
        if at_goal(cur):
            path = []
            while cur != start:
                path.append(cur)
                cur = came[cur]
            return path[::-1]
        if g > best[cur]:
            continue
        for dr, dc in MOVES:
            nxt = (cur[0] + dr, cur[1] + dc)
            if not (0 <= nxt[0] < N and 0 <= nxt[1] < N) or blocked[nxt]:
                continue
            ng = g + walks[cur, nxt][0]
            if ng < best.get(nxt, 1e18):
                best[nxt], came[nxt] = ng, cur
                heapq.heappush(heap, (ng + h(nxt), ng, nxt))
    return None


# ---------------------------------------------------------------- fire-aware masks
def _shift_any(mask, radius):
    """For each cell: is any cell within `radius` (square) True? No wrap-around."""
    out = np.zeros_like(mask)
    for dr in range(-radius, radius + 1):
        for dc in range(-radius, radius + 1):
            src, dst = engine._views(dr, dc)
            out[dst] |= mask[src]
    return out


def at_risk_mask(state):
    """Unburnt cells touching a burning cell (rock is never at risk)."""
    fire = state["fire"]
    return (fire == UNBURNT) & state["terrain"]["burnable"] & _shift_any(fire == BURNING, 1)


def danger_mask(state):
    """SAFETY RULE: cells uphill AND downwind of a burning cell within 3 cells."""
    fire, elev, wind = state["fire"], state["elevation"], state["wind_grid"]
    burning = (fire == BURNING) & (wind["speed_kmh"] > 0)
    danger = np.zeros((N, N), dtype=bool)
    cos_cone = math.cos(math.radians(SAFETY_CONE_DEG))
    for dr in range(-SAFETY_RADIUS, SAFETY_RADIUS + 1):
        for dc in range(-SAFETY_RADIUS, SAFETY_RADIUS + 1):
            if dr == dc == 0:
                continue
            bearing = math.degrees(math.atan2(dc, -dr))          # from burning cell to this cell
            src, dst = engine._views(dr, dc)                     # src = burning cell, dst = cell at risk
            downwind = np.cos(np.radians(bearing - wind["dir_deg"][src])) >= cos_cone
            danger[dst] |= burning[src] & downwind & (elev[dst] > elev[src])  # ...and uphill of it
    return danger


# ---------------------------------------------------------------- decision log
def note(state, unit, kind, text):
    """Write one line into the decision log, if someone asked for one. Never changes the simulation."""
    if state.get("log") is not None:
        state["log"].append({"t": state["t"], "unit": unit["id"] if unit else "HQ", "kind": kind, "text": text})


def cell_name(rc):
    """(row, col) -> the official cell id, e.g. C2015."""
    return f"C{(N - 1 - rc[0]) * N + rc[1]}"


def side_of_fire(view, rc):
    """Where a cell lies seen from the middle of the flames: head = downwind."""
    burning = np.argwhere(view["fire"] == BURNING)
    dr, dc = np.array(rc) - burning.mean(axis=0)
    downwind = math.cos(math.atan2(dc, -dr) - math.radians(view["wind"]["dir_deg"]))
    return "head of fire" if downwind >= 0.7 else "rear of fire" if downwind <= -0.3 else "flank of fire"


def note_order(unit, state, goal, goal_radius, danger, walks):
    """Log a new order with its reason, the walking time and whether the planned route is safe."""
    view, here = state.get("view", state), (unit["y"], unit["x"])
    if unit.get("firebreak"):
        chance = view["plan"]["arrival"][goal]
        order = f"firebreak at {cell_name(goal)} · {side_of_fire(view, goal)} · {chance:.0%} chance of fire within 60 min"
    elif unit.get("hybrid"):
        order = f"direct attack at {cell_name(goal)} · fire still small"
    else:
        order = f"attack at {cell_name(goal)} · nearest flames"
    if max(abs(goal[0] - here[0]), abs(goal[1] - here[1])) <= goal_radius:
        route = "already in position"
    elif not unit["path"]:
        route = "no route, waits"
    else:
        cells = [here, *unit["path"]]
        eta = sum(walks[a, b][0] for a, b in zip(cells, cells[1:])) * FLAT_M_MIN / unit["speed_m_min"]
        safe = not any(danger[rc] for rc in unit["path"])
        route = f"ETA {eta:.0f} min · " + ("safe route" if safe else "route crosses danger zone")
    note(state, unit, "order", f"{order} · {route}")


# ---------------------------------------------------------------- units
def generic_units(n=4, base=DEFAULT_BASE):
    """Fallback when there is no official resources.csv."""
    return [{"id": f"G{i + 1}", "base": base, "speed_m_min": FLAT_M_MIN, "capacity": 45,
             "cooldown_steps": 1} for i in range(n)]


def make_units(specs):
    """Turn unit descriptions into live units. water = cells it can still suppress."""
    return [{**s, "x": s["base"][1], "y": s["base"][0], "water": s["capacity"], "cooldown": 0,
             "target": None, "status": "idle", "path": [], "refill_left": 0, "carry": 0.0,
             "trail": [s["base"]]} for s in specs]


def can_suppress(unit, fire, at_risk):
    r, c = unit["y"], unit["x"]
    box = (slice(max(0, r - 1), r + 2), slice(max(0, c - 1), c + 2))
    return (unit["cooldown"] == 0 and unit["water"] > 0
            and bool(np.any(fire[box] == BURNING) or np.any(at_risk[box])))


def suppress(unit, state):
    """One deployment: treat up to `water` cells around the unit. reach 1 = the 3x3 area only;
    reach 2 = 3x3 first, then whatever is left over goes to the ring just outside it.
    Order inside each: burning cells, then cells at risk, then other fuel. Rock is skipped."""
    fire, at_risk = state["fire"], at_risk_mask(state)
    y, x, k = unit["y"], unit["x"], state["reach"]
    cells = [(r, c) for r in range(max(0, y - k), min(N, y + k + 1))
             for c in range(max(0, x - k), min(N, x + k + 1))
             if fire[r, c] == BURNING or (fire[r, c] == UNBURNT and state["terrain"]["burnable"][r, c])]
    cells.sort(key=lambda rc: (max(abs(rc[0] - y), abs(rc[1] - x)) == 2,
                               0 if fire[rc] == BURNING else 1 if at_risk[rc] else 2))
    cells = cells[:unit["water"]]
    flames = sum(fire[rc] == BURNING for rc in cells)
    note(state, unit, "treat", f"treats {len(cells)} cell{'s' * (len(cells) != 1)} at {cell_name((y, x))} · {flames} burning put out, "
                               f"{len(cells) - flames} protected · rests {unit['cooldown_steps'] * STEP_MIN} min")
    for rc in cells:
        fire[rc] = SUPPRESSED
        state["burn_left"][rc] = 0
    unit["water"] -= len(cells)
    if not state["refill_at_base"]:
        unit["water"] = unit["capacity"]        # full again, but it must sit out its cooldown first
    unit["cooldown"] = unit["cooldown_steps"]
    unit["status"] = "suppressing"
    state["totals"]["water_used"] += len(cells)
    state["totals"]["deployments"] += 1


def move_unit(unit, state, goal, goal_radius, danger, walks):
    """Walk along an A* path for up to 10 minutes. The safety rule can block a step.
    Tobler gives the slowdown on slopes; the unit's own speed sets its pace on flat ground.
    danger: (zones on the map the units have, real zones). A path is planned on the units' map,
    but a crew sees the real fire right in front of it."""
    fire, totals = state["fire"], state["totals"]
    known, (danger, real_danger) = state.get("view", state)["fire"], danger
    impassable = (state["terrain"]["slope"] > MAX_SLOPE_DEG) | (known == BURNING)
    if unit.get("firebreak") or unit.get("hybrid"):   # these plan AROUND danger zones up front
        impassable = impassable | danger
    here = (unit["y"], unit["x"])
    if not unit["path"] or unit["target"] != goal:
        unit["path"] = astar(here, goal, goal_radius, walks, impassable) or []
        unit["target"] = goal
    if unit.pop("new_order", False):
        note_order(unit, state, goal, goal_radius, danger, walks)
    # minutes left over from last step count too, else a slow unit could never cross a steep cell
    budget, rerouted = STEP_MIN + unit["carry"], False
    unit["carry"] = 0.0
    while unit["path"]:
        nxt = unit["path"][0]
        if fire[nxt] == BURNING and not impassable[nxt]:        # not on the map, but the crew sees it
            impassable[nxt] = True
        if real_danger[nxt] and not danger[nxt]:
            danger = danger.copy()
            danger[nxt] = True
        if impassable[nxt]:                     # fire moved onto our path: replan
            unit["path"] = astar(here, goal, goal_radius, walks, impassable) or []
            continue
        if danger[nxt]:                         # SAFETY RULE
            totals["safety_blocks"] += 1
            if not rerouted:
                note(state, unit, "safety", f"stopped before danger zone at {cell_name(nxt)} · looks for a way around")
            if rerouted:
                break
            rerouted = True                     # try once to go around the danger zone
            unit["path"] = astar(here, goal, goal_radius, walks, impassable | danger) or []
            continue
        minutes, dist = walks[here, nxt]
        minutes *= FLAT_M_MIN / unit["speed_m_min"]
        if minutes > budget:
            unit["carry"] = budget
            break
        budget -= minutes
        unit["path"].pop(0)
        here = nxt
        unit["y"], unit["x"] = here
        unit["trail"].append(here)
        totals["distance_m"] += dist
        if (unit["status"] == "moving" and not unit.get("firebreak")
                and can_suppress(unit, fire, at_risk_mask(state))):
            unit["path"] = []                   # reached the fire: stop and suppress next step
            break


# ---------------------------------------------------------------- strategies
def baseline_target(state, unit):
    """What most teams do: go to the nearest burning cell. No coordination."""
    burning = np.argwhere(state["fire"] == BURNING)
    if len(burning) == 0:
        return None
    d = (burning[:, 0] - unit["y"]) ** 2 + (burning[:, 1] - unit["x"]) ** 2
    r, c = burning[np.argmin(d)]
    return (int(r), int(c))


FORECAST_EVERY = 3      # steps between forecasts
FORECAST_STEPS = 6      # look 60 minutes ahead
FORECAST_RUNS = 10      # Monte Carlo runs
MIN_SPACING = 6         # cells between chosen targets
PRIORITY_WEIGHT = 30    # minutes of travel a top-priority target is "worth"


def forecast(state, steps=FORECAST_STEPS, runs=FORECAST_RUNS):
    """Run the fire forward without units, many times. Returns the fraction of runs in which
    each cell burns within the next hour. Uses its OWN random generator on a COPY of the
    state, so the real simulation's randomness is never touched."""
    start_unburnt = state["fire"] == UNBURNT
    burned = np.zeros((N, N))
    for k in range(runs):
        sim = {"t": state["t"], "fire": state["fire"].copy(), "burn_left": state["burn_left"].copy(),
               "ever_burned": state["ever_burned"].copy(),
               "terrain": state["terrain"], "elevation": state["elevation"],
               "wind_grid": state["wind_grid"], "weather": None,     # assume the wind stays as it is now
               "metrics": {}, "spread_mode": state["spread_mode"], "burn_steps": state["burn_steps"],
               "rng": np.random.default_rng([state["seed"], state["t"], k, 777])}
        for _ in range(steps):
            engine.step(sim)
        burned += start_unburnt & (sim["fire"] != UNBURNT) & (sim["fire"] != SUPPRESSED)
    return burned / runs


def travel_minutes(starts, elev, blocked):
    """Walking minutes (Tobler, same costs as A*) from each start cell to EVERY cell.
    Builds the grid as a graph and lets scipy's fast Dijkstra do the work.
    Returns an array of shape (len(starts), N, N); np.inf = unreachable."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    ids = np.arange(N * N).reshape(N, N)
    rows, cols, minutes = [], [], []
    for dr, dc in MOVES:
        src, dst = engine._views(dr, dc)
        dist = CELL_M * (1.414 if dr and dc else 1.0)
        speed = 6 * np.exp(-3.5 * np.abs((elev[dst] - elev[src]) / dist + 0.05))
        ok = ~blocked[src] & ~blocked[dst]
        rows.append(ids[src][ok])
        cols.append(ids[dst][ok])
        minutes.append((dist / 1000 / speed * 60)[ok])
    graph = coo_matrix((np.concatenate(minutes), (np.concatenate(rows), np.concatenate(cols))),
                       shape=(N * N, N * N)).tocsr()
    start_ids = [r * N + c for r, c in starts]
    return dijkstra(graph, directed=True, indices=start_ids).reshape(len(starts), N, N)


def pick_firebreak_targets(state, arrival, max_targets):
    """Cells on the PREDICTED fire front, best first, at least MIN_SPACING cells apart."""
    fire, terr, elev = state["fire"], state["terrain"], state["elevation"]
    # highest arrival probability among the 8 neighbours
    nb_max = np.zeros((N, N))
    for dr, dc in MOVES:
        src, dst = engine._views(dr, dc)
        nb_max[dst] = np.maximum(nb_max[dst], arrival[src])
    front = ((fire == UNBURNT) & (arrival >= 0.2) & (arrival <= 0.8)
             & (nb_max > arrival) & ~danger_mask(state))

    priority = arrival * terr["vegetation"] * (1 - terr["moisture"])
    # bonus for the HEAD of the fire: downwind of and uphill from the burning area
    burning = np.argwhere(fire == BURNING)
    if len(burning):
        cy, cx = burning.mean(axis=0)
        rows, cols = np.mgrid[0:N, 0:N]
        bearing = np.degrees(np.arctan2(cols - cx, -(rows - cy)))
        downwind = np.clip(np.cos(np.radians(bearing - state["wind"]["dir_deg"])), 0, 1)
        uphill = elev > elev[fire == BURNING].mean()
        priority = priority * (1 + 0.5 * downwind + 0.5 * uphill)

    chosen = []
    for flat in np.argsort(priority, axis=None)[::-1]:
        r, c = divmod(int(flat), N)
        if not front[r, c]:
            continue
        if all(max(abs(r - a), abs(c - b)) >= state.get("spacing", MIN_SPACING) for (a, b), _ in chosen):
            chosen.append(((r, c), float(priority[r, c])))
            if len(chosen) == max_targets:
                break
    return chosen


def plan_assignment(state):
    """Forecast (if needed), pick front cells and give each available unit one target."""
    from scipy.optimize import linear_sum_assignment
    plan = state.setdefault("plan", {"t": -99, "wind": None, "arrival": None, "targets": {}})
    if (state["t"] - plan["t"] >= FORECAST_EVERY or plan["wind"] != state["wind"]
            or plan["arrival"] is None):
        plan["arrival"] = forecast(state)
        plan["t"], plan["wind"] = state["t"], dict(state["wind"])

    units = [u for u in state["units"] if u["status"] != "refilling"]
    targets = pick_firebreak_targets(state, plan["arrival"], max_targets=3 * len(units))
    plan["targets"] = {}
    if not units or not targets:
        return plan
    blocked = (state["terrain"]["slope"] > MAX_SLOPE_DEG) | (state["fire"] == BURNING)
    minutes = travel_minutes([(u["y"], u["x"]) for u in units], state["elevation"], blocked)
    top = max(p for _, p in targets)
    cost = np.zeros((len(units), len(targets)))
    for i in range(len(units)):
        for j, (cell, p) in enumerate(targets):
            travel = minutes[i][cell] * FLAT_M_MIN / units[i]["speed_m_min"]
            travel = travel if np.isfinite(travel) else 1e6
            cost[i, j] = travel - PRIORITY_WEIGHT * p / top   # cheap to reach + important = low cost
    rows, cols = linear_sum_assignment(cost)
    for i, j in zip(rows, cols):
        plan["targets"][units[i]["id"]] = targets[j][0]
    return plan


def optimised_target(state, unit):
    """Our strategy: go where the fire WILL be and cut a firebreak there, units spread out."""
    plan = state.get("plan")
    target = plan["targets"].get(unit["id"]) if plan else None
    stale = (plan is None or state["t"] - plan["t"] >= FORECAST_EVERY
             or plan["wind"] != state["wind"]
             or target is None or state["fire"][target] != UNBURNT)
    if stale and (plan is None or plan.get("assigned_t") != state["t"]):  # at most once per step
        plan = plan_assignment(state)
        plan["assigned_t"] = state["t"]
        target = plan["targets"].get(unit["id"])
    unit["firebreak"] = True
    return target


DIRECT_SPACING = 3      # cells between units attacking the fire directly (their 3x3 areas do not overlap)
# Hybrid: (most burning cells for a direct attack, how units pick a burning cell), per treatment reach.
# Chosen on separate training fires by experiments/tune_hybrid.py.
HYBRID_RULE = {1: (15, "spread"), 2: (15, "spread")}


def assign_direct(state, asking):
    """Give every free unit its own burning cell, quickest total walk, at least 3 cells apart."""
    from scipy.optimize import linear_sum_assignment
    fire = state["fire"]
    # busy = already walking to a burning cell for a direct attack; everyone else can be sent somewhere
    is_busy = [u is not asking and not u.get("firebreak") and u["target"] is not None
               and fire[u["target"]] == BURNING for u in state["units"]]
    busy = [u["target"] for u, b in zip(state["units"], is_busy) if b]
    free = [u for u, b in zip(state["units"], is_busy)
            if not b and u["status"] != "refilling" and u["cooldown"] == 0]
    minutes = travel_minutes([(u["y"], u["x"]) for u in free], state["elevation"],
                             state["terrain"]["slope"] > MAX_SLOPE_DEG)
    minutes *= np.array([FLAT_M_MIN / u["speed_m_min"] for u in free])[:, None, None]
    cells = [(int(r), int(c)) for r, c in np.argwhere(fire == BURNING)]
    cells.sort(key=lambda rc: minutes[:, rc[0], rc[1]].min())
    chosen = []
    for r, c in cells:
        if all(max(abs(r - a), abs(c - b)) >= DIRECT_SPACING for a, b in busy + chosen):
            chosen.append((r, c))
            if len(chosen) == 3 * len(free):
                break
    if not chosen:
        return {}
    cost = np.array([[min(minutes[i][rc], 1e6) for rc in chosen] for i in range(len(free))])
    return {free[i]["id"]: chosen[j] for i, j in zip(*linear_sum_assignment(cost))}


def hybrid_target(state, unit):
    """Small fire: attack the burning cells directly. Big fire: cut firebreaks ahead of it."""
    limit, style = state["hybrid"]
    unit["hybrid"] = True
    burning = int(np.sum(state["fire"] == BURNING))
    mode = "firebreaks" if burning > limit else "direct attack"
    if state.get("mode") != mode:
        state["mode"] = mode
        note(state, None, "hq", f"{burning} cell{'s' * (burning != 1)} burning ({'more than' if burning > limit else 'at most'} {limit}) "
                                f"· strategy: {mode}")
    if burning > limit:
        return optimised_target(state, unit)            # also sets unit["firebreak"] = True
    unit["firebreak"] = False
    if style == "spread":
        if state.get("direct_t") != state["t"]:         # assign once per step
            state["direct"], state["direct_t"] = assign_direct(state, unit), state["t"]
        target = state["direct"].get(unit["id"])
        if target and state["fire"][target] == BURNING:
            return target
    return baseline_target(state, unit)                 # "nearest", or nothing left to share out


TEAM_SPACING = 3        # chosen on the training fires 1000-1011, see docs/results/teamwork_results.md


def teamwork_target(state, unit):
    """The hybrid with crews working side by side: their 3x3 firebreaks join into one line without gaps."""
    state["spacing"] = TEAM_SPACING
    return hybrid_target(state, unit)


STRATEGIES = {"baseline": baseline_target, "optimised": optimised_target, "hybrid": hybrid_target,
              "teamwork": teamwork_target}


def units_step(state, strategy):
    """Every unit takes one action for this 10-minute step.
    state["view"] (optional) = the map the units are given. They plan with it; what really burns,
    and what they can treat where they stand, always comes from the true fire."""
    fire = state["fire"]
    view = state.get("view", state)
    known = view["fire"]
    walks = walk_table(state["elevation"])
    real_danger = danger_mask(state)
    danger = (real_danger if view is state else danger_mask(view), real_danger)
    at_risk = at_risk_mask(state)
    for u in state["units"]:
        base = u["base"]
        if u["cooldown"] > 0:                                   # resting after suppressing
            u["cooldown"] -= 1
            continue
        if u["status"] != "refilling" and u["water"] < MIN_CELLS:
            u["status"], u["path"] = "refilling", []
        if u["status"] == "refilling":
            if (u["y"], u["x"]) == base:
                if u["refill_left"] == 0:
                    u["refill_left"] = 2                        # refill over 2 steps
                u["water"] = min(u["capacity"], u["water"] + u["capacity"] // 2)
                u["refill_left"] -= 1
                if u["refill_left"] == 0:
                    u["water"], u["status"], u["target"] = u["capacity"], "idle", None
            else:
                move_unit(u, state, base, 0, danger, walks)
            continue
        at_firebreak = (u.get("firebreak") and u["target"] == (u["y"], u["x"])
                        and fire[u["target"]] == UNBURNT and u["water"] > 0)
        if at_firebreak or can_suppress(u, fire, at_risk):
            suppress(u, state)
            at_risk = at_risk_mask(state)
            continue
        # A hybrid firebreak unit whose target caught fire asks again instead of waiting there
        lost = u.get("hybrid") and u.get("firebreak")
        if u["target"] is None or known[u["target"]] != BURNING or lost:  # target gone: pick a new one
            u["status"] = "idle"
            target = strategy(view, u)
            if target is None:
                if u["target"] is not None:
                    note(state, u, "order", "no useful target · holds position")
                u["target"] = None
                continue
            if target != u["target"]:
                u["target"], u["path"], u["new_order"] = target, [], True
        u["status"] = "moving"
        # baseline walks up NEXT to the fire; a firebreak unit walks ONTO its target cell
        move_unit(u, state, u["target"], 0 if u.get("firebreak") else 1, danger, walks)


def update_metrics(state):
    t, m = state["totals"], state["metrics"]
    if t["containment_step"] is None and not np.any(state["fire"] == BURNING):
        t["containment_step"] = state["t"]
    m.update(water_used=t["water_used"], deployments=t["deployments"], distance_m=round(t["distance_m"]),
             containment_step=t["containment_step"], safety_blocks=t["safety_blocks"])


# ---------------------------------------------------------------- full run
def run_scenario(seed=42, strategy="baseline", n_units=None, wind_schedule=None,
                 max_steps=60, source="auto", refill_at_base=False,
                 spread_mode="formula", burn_steps=None, reach=1, hybrid=None, observer=None, log=None):
    """Run fire + units. n_units: None = all official units (or 4 generic ones).
    wind_schedule: {step: {"dir_deg", "speed_kmh"}}, applied from that step. Steps before the first
    entry follow the official hourly weather (15 km/h east on synthetic terrain).
    refill_at_base: False (default) = capacity per deployment, then the unit stays where it is for its
    cooldown; True = capacity is a tank, refilled at the start cell. See docs/assumptions_and_limitations.md.
    spread_mode, burn_steps: see sim/engine.py. reach: see suppress().
    hybrid: (size limit, "nearest" or "spread") to override HYBRID_RULE.
    log: an empty list to be filled with every decision (see note()).
    observer: gives the units a fire map from sensors instead of the truth (blackout/contain.py).
    Returns {"metrics": final metrics, "history": one entry per step, "state": final state}."""
    wind_schedule = wind_schedule or {}
    pick_target = STRATEGIES[strategy] if isinstance(strategy, str) else strategy
    state = engine.init_state(seed=seed, wind=wind_schedule.get(0), source=source,
                              spread_mode=spread_mode, burn_steps=burn_steps)
    if engine.use_official(source):
        specs = load_data.load_official()["units"][:n_units]
    else:
        specs = generic_units(4 if n_units is None else n_units)
    state["units"] = make_units(specs)
    state["refill_at_base"], state["reach"] = refill_at_base, reach
    state["hybrid"] = hybrid or HYBRID_RULE[reach]
    state["log"] = log
    state["totals"] = {"water_used": 0, "deployments": 0, "distance_m": 0.0, "containment_step": None,
                       "safety_blocks": 0}
    update_metrics(state)
    history = []
    for t in range(max_steps):
        if observer:
            state["view"] = observer.look(state)
        units_step(state, pick_target)
        state = engine.step(state, wind=wind_schedule.get(t))
        update_metrics(state)
        history.append({**state["metrics"], "t": state["t"],
                        "burning": int(np.sum(state["fire"] == BURNING)),
                        # for replay in the app
                        "fire": state["fire"].copy(), "burn_left": state["burn_left"].copy(),
                        "cooldown": [u["cooldown"] for u in state["units"]],
                        "units": [(u["id"], u["x"], u["y"], u["status"], u["water"])
                                  for u in state["units"]]})
        if state["metrics"]["containment_step"] is not None:
            break
    return {"metrics": dict(state["metrics"]), "history": history, "state": state}
