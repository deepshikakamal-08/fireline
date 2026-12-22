"""How much does not knowing the true fire cost? The hybrid strategy with three different maps:
  true fire       - the units see everything (as in experiments/test_hybrid.py)
  particle filter - the units only get the filter's best guess
  sensors only    - the units get the latest heat reading of each cell, no model

The sensors are made up: real CAL01 schedule (same cells, times and delays) with real CAL01 noise,
looking at the simulated fire. Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe -m blackout.contain
Outputs: outputs/blackout_containment.md, blackout_containment.csv
"""
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from blackout.filter import FIRST_SETTINGS, ParticleFilter, hazards
from blackout.packets import HOT, readings_at, sensor_model, thermal
from blackout.tune import fake_heat
from experiments.compare import MAX_STEPS, MIN_FIRE, WINDS, fire_alone, wind_schedule
from sim.agents import SAFETY_RADIUS, run_scenario
from sim.engine import BURNING, BURNT, N, STEP_MIN, SUPPRESSED, UNBURNT

N_SEEDS, FIRST_SEED, WORKERS = 40, 200, 6       # the same 40 fires as the hybrid test
MAPS = ["true fire", "particle filter", "sensors only"]
AREAS = {1: "3x3 only", 2: "up to full capacity"}
REMEMBER = 3                                    # steps a crew's own sighting overrules the map


def top_cells(p, allowed):
    """The most likely cells, as many as the probabilities say there should be."""
    count = int(round(p[allowed].sum()))
    score = np.where(allowed, p, -1).ravel()
    mask = np.zeros(N * N, dtype=bool)
    mask[np.argsort(-score, kind="stable")[:count]] = True
    return mask.reshape(N, N) & allowed & (p > 0)


class Observer:
    """Turns the simulated fire into late, noisy packets, and packets into a map for the units."""

    def __init__(self, seed, use_filter, schedule_wind):
        self.schedule = thermal("CAL01")
        self.rng = np.random.default_rng([seed, 99])
        self.schedule_wind = schedule_wind or {}               # {step: wind change}
        self.packets, self.view = [], None
        self.latest = np.zeros((N, N))
        self.latest_t = np.full((N, N), -1)
        self.seen, self.seen_t = np.zeros((N, N), dtype=np.int8), np.full((N, N), -99)
        self.pf = ParticleFilter(seed=seed, model=sensor_model(), **FIRST_SETTINGS) if use_filter else None

    def measure(self, state):
        """Sensors look at the true fire now. Their packets arrive later."""
        d = self.schedule[self.schedule.event_step == state["t"]]
        truth = np.where(state["fire"] == BURNING, 2, state["ever_burned"].astype(int))
        self.packets.append(fake_heat(d, truth[d.row, d.col], self.rng))

    def look(self, state):
        t, fire = state["t"], state["fire"]
        self.measure(state)
        sent = pd.concat(self.packets)
        new = readings_at(sent, t)
        new = new[new.available_step == t]                      # just arrived
        treated = fire == SUPPRESSED                            # crews report what they treated
        if self.pf:
            if t:
                self.pf.step(hazards(self.wind))                # the wind that blew during the last step
            self.pf.suppress(treated)
            self.pf.assimilate(new)
            p_burning, p_affected = self.pf.now()
            burning = top_cells(p_burning, ~treated)
            burnt = top_cells(np.maximum(0, p_affected - p_burning), ~treated & ~burning)
            left = np.where(self.pf.lit <= t, np.clip(self.pf.out - t, 0, 5), 0)
            burn_left = np.clip(np.round(self.pf.average(left) / np.maximum(p_burning, 0.01)), 1, 5)
        else:
            for r, c, when, heat in new.sort_values("event_step")[["row", "col", "event_step", "heat"]].to_numpy():
                if when >= self.latest_t[int(r), int(c)]:
                    self.latest[int(r), int(c)], self.latest_t[int(r), int(c)] = heat, when
            burning = (self.latest > HOT) & ~treated
            burnt, burn_left = np.zeros((N, N), dtype=bool), np.full((N, N), 3)
        belief = np.full((N, N), UNBURNT, dtype=np.int8)
        belief[burnt], belief[burning], belief[treated] = BURNT, BURNING, SUPPRESSED

        # crews see the real fire within 3 cells, and remember it for half an hour
        for u in state["units"]:
            k = SAFETY_RADIUS
            box = (slice(max(0, u["y"] - k), u["y"] + k + 1), slice(max(0, u["x"] - k), u["x"] + k + 1))
            self.seen[box], self.seen_t[box] = fire[box], t
        fresh = (t - self.seen_t <= REMEMBER) & ~treated
        belief[fresh] = self.seen[fresh]

        if self.view is None:
            self.view = {k: state[k] for k in ("terrain", "elevation", "units", "spread_mode", "burn_steps",
                                               "seed", "hybrid", "reach")}
        self.view.update(t=t, fire=belief, burn_left=burn_left.astype(np.int8), weather=None,
                         ever_burned=(belief == BURNING) | (belief == BURNT),
                         wind=state["wind"], wind_grid=state["wind_grid"])
        self.wind = self.upcoming_wind(state)
        return self.view

    def upcoming_wind(self, state):
        """The wind for the coming step (the weather is known, only the fire is not)."""
        change = self.schedule_wind.get(state["t"])
        if change:
            return {k: np.broadcast_to(change[k], (N, N)) for k in ("dir_deg", "speed_kmh")}
        if state["weather"] and state["t"] % 6 == 0:
            return state["weather"][state["t"] // 6 % 24]
        return state["wind_grid"]


def run(job):
    reach, wind, which, seed = job
    schedule = wind_schedule(wind)
    observer = None
    if which != "true fire":
        observer = Observer(seed, which == "particle filter", schedule)
    result = run_scenario(seed, "hybrid", None, schedule, MAX_STEPS, "official", spread_mode="ml", reach=reach,
                          observer=observer)
    m = result["metrics"]
    step = m["containment_step"]
    return {"area": AREAS[reach], "wind": wind, "map": which, "seed": seed, "burned_ha": m["burned_cells"],
            "contained": step is not None, "containment_min": step * STEP_MIN if step else np.nan,
            "distance_km": m["distance_m"] / 1000}


def main():
    start = time.time()
    with ProcessPoolExecutor(WORKERS) as pool:
        candidates = range(FIRST_SEED, FIRST_SEED + N_SEEDS + 20)
        alone = dict(zip(candidates, pool.map(fire_alone, [(s, "ml") for s in candidates])))
        seeds = [s for s in candidates if alone[s] >= MIN_FIRE][:N_SEEDS]
        jobs = [(r, w, m, s) for s in seeds for m in MAPS for r in AREAS for w in WINDS]
        df = pd.DataFrame(pool.map(run, jobs))
    df.to_csv("outputs/blackout_containment.csv", index=False)

    lines = ["# Fighting the fire without seeing it", "",
             f"Hybrid strategy, {len(seeds)} fires per row (seeds {seeds[0]}-{seeds[-1]}), ML fire engine, "
             "6 official units, 10 hours. Mean ± std.", "",
             "Extra burned = compared with the true map on the same fires, with its 95% range.", "",
             "| Area rule | Wind | Map given to the units | Burned (ha) | Extra burned (ha) | Contained | "
             "Time to containment (min) | Walked (km) |", "|---|---|---|---|---|---|---|---|"]
    for area in AREAS.values():
        for wind in WINDS:
            rows = df[(df.area == area) & (df.wind == wind)]
            true = rows[rows["map"] == "true fire"]
            for which in MAPS:
                r = rows[rows["map"] == which]
                gap = r.burned_ha.to_numpy() - true.burned_ha.to_numpy()
                margin = 1.96 * gap.std(ddof=1) / np.sqrt(len(gap))
                extra = "-" if which == "true fire" else f"{gap.mean():+.0f} ({gap.mean() - margin:+.0f} to {gap.mean() + margin:+.0f})"
                done = r.containment_min[r.contained]
                when = f"{done.mean():.0f} ± {done.std(ddof=0):.0f}" if len(done) else "never"
                lines.append(f"| {area} | {wind[0]} | {which} | {r.burned_ha.mean():.0f} ± {r.burned_ha.std(ddof=0):.0f} | "
                             f"{extra} | {r.contained.sum()}/{len(r)} ({r.contained.mean():.0%}) | {when} | "
                             f"{r.distance_km.mean():.0f} |")
    lines += ["", f"Wind {WINDS[0]}. Wind {WINDS[1]}.", "",
              "## What is assumed", "",
              "- The sensors are made up: real CAL01 schedule and delays, real CAL01 noise, simulated fire.",
              "- The filter uses the same spread model as the simulated fire. A real fire will differ more, "
              "so the real cost of not knowing is probably higher.",
              f"- Crews see the real fire within {SAFETY_RADIUS} cells and remember it for {REMEMBER * STEP_MIN} minutes. "
              "They report which cells they treated. The wind is known."]
    open("outputs/blackout_containment.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n{len(df)} runs in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
