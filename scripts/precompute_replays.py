"""Record everything slow, so the app only has to load and draw it.

Run from the repo root (about a minute):
    venv\\Scripts\\python.exe scripts\\precompute_replays.py
Outputs in data/replays/:
    baseline_A_200.npz ...  12 full simulations: 2 strategies x 2 winds (A official, B shift) x 3 fires
    blackout.npz            the particle filter's maps for all three Blackout fires
"""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from blackout.filter import NEVER, ParticleFilter, hazards, predict
from blackout.packets import CHECKPOINTS, sensor_model
from data.load_data import cell_to_rc, load_official
from experiments.compare import MAX_STEPS, SHIFT_STEP, WINDS, wind_schedule
from sim.agents import run_scenario
from sim.engine import BURNING, BURNT, N, SUPPRESSED, init_state

ROOT = Path(__file__).resolve().parent.parent
REPLAYS = ROOT / "data" / "replays"
SEEDS = [200, 201, 202]                 # simply the first three of the 40 test fires
STRATEGIES = ["baseline", "hybrid"]
REACH = 1                               # a unit treats its 3x3 area only (the strict reading of the rules)
FORECAST_RUNS = 200
TARGETS = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
STATUS = ["idle", "moving", "treating fire", "resting"]


# ---------------------------------------------------------------- simulations
def wind_at(wind, t):
    """The wind maps in force at step t: official hourly weather, turned north from step 20 in case B."""
    changes = wind_schedule(wind) or {}
    past = [s for s in changes if s <= t]
    return changes[max(past)] if past else load_official()["weather"][t // 6 % 24]


def forecast_maps(fire, burn_left, wind, seed):
    """Monte Carlo: percent of runs in which each unburnt cell catches fire within 30 / 60 minutes.
    Same rules as sim.agents.forecast, but all runs move together in one array, so it is quick."""
    many = ParticleFilter(n=FORECAST_RUNS, seed=seed, spread_sd=0)
    many.lit[:] = np.where((fire == BURNING) | (fire == BURNT), 0, NEVER)
    many.out[:] = np.where(fire == BURNING, burn_left, np.where(fire == BURNT, 0, NEVER))
    many.blocked = fire == SUPPRESSED
    maps = many.forecast(hazards(wind), (3, 6), copies=1)
    return np.round(np.array(maps) * 100).astype(np.uint8)


def record(job):
    """One complete run of the real engine: fire, units, decisions and forecasts at every step."""
    strategy, wind, seed = job
    units, log = load_official()["units"], []
    start = init_state(seed, source="official", spread_mode="ml")
    result = run_scenario(seed, strategy, None, wind_schedule(wind), MAX_STEPS, "official", spread_mode="ml",
                          reach=REACH, log=log)
    history, end = result["history"], result["metrics"]["containment_step"]

    def status(h, i):
        name = h["units"][i][3]
        if name == "suppressing":           # treats once, then has to sit out its cooldown
            name = "treating fire" if h["cooldown"][i] == units[i]["cooldown_steps"] else "resting"
        return STATUS.index(name)

    ids = range(len(units))
    r = {"fire": [start["fire"]] + [h["fire"] for h in history],
         "burn_left": [start["burn_left"]] + [h["burn_left"] for h in history],
         "burned": [1] + [h["burned_cells"] for h in history],
         "distance_km": [0.0] + [h["distance_m"] / 1000 for h in history],       # all units together, so far
         "deployments": [0] + [h["deployments"] for h in history],
         "x": [[u["base"][1] for u in units]] + [[h["units"][i][1] for i in ids] for h in history],
         "y": [[u["base"][0] for u in units]] + [[h["units"][i][2] for i in ids] for h in history],
         "status": [[0] * len(units)] + [[status(h, i) for i in ids] for h in history]}
    for key in r:                           # fire out early? Keep the last picture until step 60
        r[key] = np.array(r[key] + [r[key][-1]] * (MAX_STEPS + 1 - len(r[key])))
    if end:
        r["status"][end + 1:] = 0           # the job is done, everybody waits
        log.append({"t": end, "unit": "HQ", "kind": "hq", "text": "no cell is burning any more · fire contained"})
    if wind == WINDS[1]:
        log.append({"t": SHIFT_STEP, "unit": "HQ", "kind": "hq", "text": "wind shifts · now blowing to the north"})
        log.sort(key=lambda e: e["t"])

    winds = [wind_at(wind, t) for t in range(MAX_STEPS + 1)]
    arrows = [np.exp(1j * np.radians(w["dir_deg"])).mean() for w in winds]
    r["wind_dir"] = np.degrees(np.angle(arrows)) % 360
    r["wind_speed"] = np.array([w["speed_kmh"].mean() for w in winds])
    r["forecast"] = np.array([forecast_maps(r["fire"][t], r["burn_left"][t], winds[t], seed)
                              for t in range(MAX_STEPS + 1)])
    del r["burn_left"]
    np.savez_compressed(REPLAYS / f"{strategy}_{wind[0]}_{seed}.npz", **r, contained_step=end or -1,
                        log=json.dumps(log, ensure_ascii=False))
    return f"{strategy:8s} wind {wind[0]} seed {seed}: {r['burned'][-1]} ha, {len(log)} decisions"


# ---------------------------------------------------------------- Blackout
def cal01_maps(cutoff):
    """Same settings as blackout/run.py: this checkpoint's answers are left out of the sensor model."""
    p = predict("CAL01", cutoff, sensor_model(skip=cutoff))
    return np.array([p[t] for t in TARGETS])


def save_blackout(cal01):
    maps = {f"CAL01_{c}": m for c, m in zip(CHECKPOINTS, cal01)}
    csv = pd.read_csv(ROOT / "docs" / "results" / "blackout_predictions.csv")     # the submitted file
    for (scenario, cutoff), d in csv.groupby(["scenario_id", "cutoff_step"]):
        rc = np.array([cell_to_rc(c) for c in d.cell_id])
        m = np.zeros((len(TARGETS), N, N))
        m[:, rc[:, 0], rc[:, 1]] = d[[f"p_{t}" for t in TARGETS]].to_numpy().T
        maps[f"{scenario}_{cutoff}"] = m
    np.savez_compressed(REPLAYS / "blackout.npz", **{k: v.astype(np.float32) for k, v in maps.items()})


def main():
    start = time.time()
    REPLAYS.mkdir(parents=True, exist_ok=True)
    jobs = [(st, w, s) for s in SEEDS for w in WINDS for st in STRATEGIES]
    with ProcessPoolExecutor(6) as pool:
        cal01 = pool.map(cal01_maps, CHECKPOINTS)
        for line in pool.map(record, jobs):
            print(line)
        save_blackout(list(cal01))
    size = sum(f.stat().st_size for f in REPLAYS.glob("*.npz")) / 1e6
    print(f"{len(jobs)} replays and the Blackout maps saved: {size:.1f} MB in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
