"""Fireline firefighting units: movement, suppression, refilling and the safety rule.

Each 10-minute step, every unit does ONE thing: wait (cooldown), refill, suppress, or move.
Positions: x = column, y = row (row 0 is north/top).
"""
import heapq
import math
import numpy as np

from sim import engine
from sim.engine import N, CELL_M, STEP_MIN, UNBURNT, BURNING, SUPPRESSED

CAPACITY = 100          # water per unit
SUPPRESS_COST = 20      # water per 3x3 suppression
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


def astar(start, goal, goal_radius, elev, blocked):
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
            ng = g + move_minutes(elev, cur, nxt)[0]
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


def at_risk_mask(fire):
    """Unburnt cells touching a burning cell."""
    return (fire == UNBURNT) & _shift_any(fire == BURNING, 1)


def danger_mask(state):
    """SAFETY RULE: cells uphill AND downwind of a burning cell within 3 cells."""
    fire, elev, wind = state["fire"], state["elevation"], state["wind"]
    burning = fire == BURNING
    danger = np.zeros((N, N), dtype=bool)
    if wind["speed_kmh"] <= 0:
        return danger
    cos_cone = math.cos(math.radians(SAFETY_CONE_DEG))
    for dr in range(-SAFETY_RADIUS, SAFETY_RADIUS + 1):
        for dc in range(-SAFETY_RADIUS, SAFETY_RADIUS + 1):
            if dr == dc == 0:
                continue
            bearing = math.degrees(math.atan2(dc, -dr))          # from burning cell to this cell
            if math.cos(math.radians(bearing - wind["dir_deg"])) < cos_cone:
                continue                                         # not downwind
            src, dst = engine._views(dr, dc)                     # src = burning cell, dst = cell at risk
            danger[dst] |= burning[src] & (elev[dst] > elev[src])  # ...and uphill of it
    return danger


# ---------------------------------------------------------------- units
def make_units(n_units=4, base=DEFAULT_BASE):
    return [{"id": i, "x": base[1], "y": base[0], "water": CAPACITY, "cooldown": 0,
             "target": None, "status": "idle", "path": [], "refill_left": 0,
             "trail": [(base[0], base[1])]} for i in range(n_units)]


def can_suppress(unit, fire, at_risk):
    r, c = unit["y"], unit["x"]
    box = (slice(max(0, r - 1), r + 2), slice(max(0, c - 1), c + 2))
    return (unit["cooldown"] == 0 and unit["water"] >= SUPPRESS_COST
            and bool(np.any(fire[box] == BURNING) or np.any(at_risk[box])))


def suppress(unit, state):
    """Put out a 3x3 area around the unit: burning and unburnt cells become suppressed."""
    r, c = unit["y"], unit["x"]
    box = (slice(max(0, r - 1), r + 2), slice(max(0, c - 1), c + 2))
    area = state["fire"][box]
    area[(area == UNBURNT) | (area == BURNING)] = SUPPRESSED
    state["burn_left"][box] = 0
    unit["water"] -= SUPPRESS_COST
    unit["cooldown"] = 1
    unit["status"] = "suppressing"
    state["totals"]["water_used"] += SUPPRESS_COST


def move_unit(unit, state, goal, goal_radius, danger, elev):
    """Walk along an A* path for up to 10 minutes. The safety rule can block a step."""
    fire, totals = state["fire"], state["totals"]
    impassable = (state["terrain"]["slope"] > MAX_SLOPE_DEG) | (fire == BURNING)
    here = (unit["y"], unit["x"])
    if not unit["path"] or unit["target"] != goal:
        unit["path"] = astar(here, goal, goal_radius, elev, impassable) or []
        unit["target"] = goal
    budget, rerouted = float(STEP_MIN), False
    while unit["path"]:
        nxt = unit["path"][0]
        if impassable[nxt]:                     # fire moved onto our path: replan
            unit["path"] = astar(here, goal, goal_radius, elev, impassable) or []
            continue
        if danger[nxt]:                         # SAFETY RULE
            totals["safety_blocks"] += 1
            if rerouted:
                break
            rerouted = True                     # try once to go around the danger zone
            unit["path"] = astar(here, goal, goal_radius, elev, impassable | danger) or []
            continue
        minutes, dist = move_minutes(elev, here, nxt)
        if minutes > budget:
            break
        budget -= minutes
        unit["path"].pop(0)
        here = nxt
        unit["y"], unit["x"] = here
        unit["trail"].append(here)
        totals["distance_m"] += dist
        if unit["status"] == "moving" and can_suppress(unit, fire, at_risk_mask(fire)):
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


STRATEGIES = {"baseline": baseline_target}


def units_step(state, strategy):
    """Every unit takes one action for this 10-minute step."""
    fire, base = state["fire"], state["base"]
    elev = state["elevation"].tolist()
    danger = danger_mask(state)
    at_risk = at_risk_mask(fire)
    for u in state["units"]:
        if u["cooldown"] > 0:                                   # resting after suppressing
            u["cooldown"] -= 1
            continue
        if u["status"] != "refilling" and u["water"] < SUPPRESS_COST:
            u["status"], u["path"] = "refilling", []
        if u["status"] == "refilling":
            if (u["y"], u["x"]) == base:
                if u["refill_left"] == 0:
                    u["refill_left"] = 2                        # refill over 2 steps
                u["water"] = min(CAPACITY, u["water"] + CAPACITY // 2)
                u["refill_left"] -= 1
                if u["refill_left"] == 0:
                    u["water"], u["status"], u["target"] = CAPACITY, "idle", None
            else:
                move_unit(u, state, base, 0, danger, elev)
            continue
        if can_suppress(u, fire, at_risk):
            suppress(u, state)
            at_risk = at_risk_mask(fire)
            continue
        if u["target"] is None or fire[u["target"]] != BURNING:  # target gone: pick a new one
            u["status"] = "idle"
            target = strategy(state, u)
            if target is None:
                continue
            u["target"], u["path"] = target, []
        u["status"] = "moving"
        move_unit(u, state, u["target"], 1, danger, elev)


def update_metrics(state):
    t, m = state["totals"], state["metrics"]
    if t["containment_step"] is None and not np.any(state["fire"] == BURNING):
        t["containment_step"] = state["t"]
    m.update(water_used=t["water_used"], distance_m=round(t["distance_m"]),
             containment_step=t["containment_step"], safety_blocks=t["safety_blocks"])


# ---------------------------------------------------------------- full run
def run_scenario(seed=42, strategy="baseline", n_units=4, wind_schedule=None,
                 max_steps=60, base=DEFAULT_BASE):
    """Run fire + units. wind_schedule: {step: {"dir_deg", "speed_kmh"}}, applied from that step.
    Returns {"metrics": final metrics, "history": one entry per step, "state": final state}."""
    wind_schedule = wind_schedule or {0: {"dir_deg": 90, "speed_kmh": 15}}
    pick_target = STRATEGIES[strategy] if isinstance(strategy, str) else strategy
    state = engine.init_state(seed=seed, wind=wind_schedule.get(0))
    state["base"] = base
    state["units"] = make_units(n_units, base)
    state["totals"] = {"water_used": 0, "distance_m": 0.0, "containment_step": None,
                       "safety_blocks": 0}
    update_metrics(state)
    history = []
    for t in range(max_steps):
        units_step(state, pick_target)
        state = engine.step(state, wind=wind_schedule.get(t))
        update_metrics(state)
        history.append({**state["metrics"], "t": state["t"],
                        "burning": int(np.sum(state["fire"] == BURNING)),
                        "units": [(u["id"], u["x"], u["y"], u["status"], u["water"])
                                  for u in state["units"]]})
        if state["metrics"]["containment_step"] is not None:
            break
    return {"metrics": dict(state["metrics"]), "history": history, "state": state}
