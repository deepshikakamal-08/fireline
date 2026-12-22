"""Record full simulations and Blackout maps, so the app only has to load and draw them.

Prepare the demo files (about a minute). Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe -m demo.replay
Outputs: demo/runs/*.npz (40 simulations), demo/blackout.npz (particle filter maps)
"""
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from blackout.filter import NEVER, ParticleFilter, hazards, predict
from blackout.packets import CHECKPOINTS, sensor_model
from data.load_data import cell_to_rc, load_official
from experiments.compare import MAX_STEPS, WINDS, wind_schedule
from sim.agents import run_scenario
from sim.engine import BURNING, BURNT, N, NEIGHBOURS, SUPPRESSED, _views, ignition_maps, init_state, set_wind

HERE = Path(__file__).resolve().parent
RUNS, BLACKOUT = HERE / "runs", HERE / "blackout.npz"
DEMO_SEEDS = [200, 201, 202, 203, 204]      # simply the first five of the 40 test fires
STRATEGIES = {"Baseline": "baseline", "Hybrid": "hybrid"}
AREAS = {"3x3 only": 1, "Up to full capacity": 2}
TARGETS = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
STATUS = ["idle", "moving", "treating fire", "resting"]


# ---------------------------------------------------------------- simulations
def simulate(seed, strategy, wind, reach):
    """One complete run of the real engine, kept step by step (step 0 = the start)."""
    units = load_official()["units"]
    start = init_state(seed, source="official", spread_mode="ml")
    result = run_scenario(seed, strategy, None, wind_schedule(wind), MAX_STEPS, "official", spread_mode="ml",
                          reach=reach)
    history = result["history"]

    def status(h, i):
        name = h["units"][i][3]
        if name == "suppressing":           # treats once, then has to wait for its cooldown
            name = "treating fire" if h["cooldown"][i] == units[i]["cooldown_steps"] else "resting"
        return STATUS.index(name)

    ids = range(len(units))
    return {
        "fire": np.array([start["fire"]] + [h["fire"] for h in history]),
        "burn_left": np.array([start["burn_left"]] + [h["burn_left"] for h in history]),
        "burned": np.array([1] + [h["burned_cells"] for h in history]),
        "x": np.array([[u["base"][1] for u in units]] + [[h["units"][i][1] for i in ids] for h in history]),
        "y": np.array([[u["base"][0] for u in units]] + [[h["units"][i][2] for i in ids] for h in history]),
        "status": np.array([[0] * len(units)] + [[status(h, i) for i in ids] for h in history]),
        "contained_step": np.array(result["metrics"]["containment_step"] or -1),
    }


def run_file(seed, strategy, wind, reach):
    return RUNS / f"{strategy}_{wind[0]}_{reach}_{seed}.npz"


def load_run(seed, strategy, wind, reach):
    """From file if it is one of the demo fires, otherwise simulate it now (a few seconds)."""
    path = run_file(seed, strategy, wind, reach)
    if path.exists():
        with np.load(path) as f:
            return dict(f)
    return simulate(seed, strategy, wind, reach)


def save_run(job):
    np.savez_compressed(run_file(*job), **simulate(*job))


# ---------------------------------------------------------------- risk and forecast
def wind_at(wind, t):
    """The wind maps in force at step t: official hourly weather, turned north from step 20 in case B."""
    changes = wind_schedule(wind) or {}
    past = [s for s in changes if s <= t]
    return changes[max(past)] if past else load_official()["weather"][t // 6 % 24]


def state_at(run, t, seed, wind):
    """Put the simulator back to step t of a recorded run."""
    fire = run["fire"][t].copy()
    state = init_state(seed, source="official", spread_mode="ml")
    state.update(t=t, fire=fire, burn_left=run["burn_left"][t].copy(),
                 ever_burned=(fire == BURNING) | (fire == BURNT), weather=None)
    set_wind(state, wind_at(wind, t))
    return state


def risk_map(state):
    """ML model: chance that a cell catches fire within 10 minutes if ONE neighbour burns
    (average over its neighbours)."""
    total, count = np.zeros((N, N)), np.zeros((N, N))
    for (dr, dc), p in zip(NEIGHBOURS, ignition_maps(state)):
        total[_views(dr, dc)[1]] += p
        count[_views(dr, dc)[1]] += 1
    return total / count


def forecast_maps(state, runs=200):
    """Monte Carlo: share of runs in which each unburnt cell catches fire within 30 / 60 minutes.
    Same rules as sim.agents.forecast, but all runs move together in one array, so it is quick."""
    fire = state["fire"]
    many = ParticleFilter(n=runs, seed=state["seed"], spread_sd=0)
    many.lit[:] = np.where((fire == BURNING) | (fire == BURNT), 0, NEVER)
    many.out[:] = np.where(fire == BURNING, state["burn_left"], np.where(fire == BURNT, 0, NEVER))
    many.blocked = fire == SUPPRESSED
    return many.forecast(hazards(state["wind_grid"]), (3, 6), copies=1)


# ---------------------------------------------------------------- Blackout
def cal01_maps(cutoff):
    """Same settings as blackout/run.py: this checkpoint's answers are left out of the sensor model."""
    p = predict("CAL01", cutoff, sensor_model(skip=cutoff))
    return np.array([p[t] for t in TARGETS])


def save_blackout(cal01):
    maps = {f"CAL01_{c}": m for c, m in zip(CHECKPOINTS, cal01)}
    csv = pd.read_csv(HERE.parent / "docs" / "results" / "blackout_predictions.csv")     # the submitted file
    for (scenario, cutoff), d in csv.groupby(["scenario_id", "cutoff_step"]):
        rc = np.array([cell_to_rc(c) for c in d.cell_id])
        m = np.zeros((len(TARGETS), N, N))
        m[:, rc[:, 0], rc[:, 1]] = d[[f"p_{t}" for t in TARGETS]].to_numpy().T
        maps[f"{scenario}_{cutoff}"] = m
    np.savez_compressed(BLACKOUT, **{k: v.astype(np.float32) for k, v in maps.items()})


def main():
    start = time.time()
    RUNS.mkdir(parents=True, exist_ok=True)
    jobs = [(s, st, w, r) for s in DEMO_SEEDS for st in STRATEGIES.values() for w in WINDS for r in AREAS.values()]
    with ProcessPoolExecutor(6) as pool:
        cal01 = pool.map(cal01_maps, CHECKPOINTS)
        list(pool.map(save_run, jobs))
        save_blackout(list(cal01))
    size = sum(f.stat().st_size for f in [*RUNS.glob("*.npz"), BLACKOUT]) / 1e6
    print(f"{len(jobs)} runs and {len(CHECKPOINTS) * 3} Blackout checkpoints saved, {size:.1f} MB, "
          f"{time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
