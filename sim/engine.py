"""Fireline fire engine: cellular-automata wildfire spread on a 64x64 grid.

Grid: 64 x 64 cells, each 100 m x 100 m (6.4 km square). One step = 10 minutes.
Cell states: 0 unburnt, 1 burning, 2 burnt, 3 suppressed (never burns).

Chance that a burning cell lights one of its 8 neighbours, two ways (spread_mode):
    "formula": p = BASE_P * veg * (1 - moisture) * wind_factor * slope_factor
    "ml":      p = trained model from ml/train_spread.py (models/spread_model.pkl)
Wind direction is where the wind blows TO, in compass degrees (0 = north/up, 90 = east/right).

Uses the official terrain + hourly weather when data/official/ exists, else synthetic terrain.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

from data import load_data

N = 64              # grid size (cells per side)
CELL_M = 100        # metres per cell
STEP_MIN = 10       # minutes per step

UNBURNT, BURNING, BURNT, SUPPRESSED = 0, 1, 2, 3

# A lit cell burns for this many steps (shortest, longest). 4-5 is what the official fire CAL01 shows;
# the hand formula was tuned with 1-2.
BURN_STEPS = {"formula": (1, 2), "ml": (4, 5)}
MODEL_FILE = Path(__file__).resolve().parent.parent / "models" / "spread_model.pkl"

BASE_P = 0.58       # base ignition chance per neighbour per step
WIND_K = 0.045      # how strongly wind speed (km/h) pushes the fire
SLOPE_K = 0.06      # per degree of uphill slope
DIAG = 0.75         # diagonal neighbours are farther (141 m), so a bit less likely

# The 8 neighbours as (row offset, column offset). Row -1 is north (up).
NEIGHBOURS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


# ---------------------------------------------------------------- terrain
def _smooth_noise(rng, passes=6):
    """Random field 0-1 that varies smoothly (like patches of forest)."""
    a = rng.random((N, N))
    for _ in range(passes):  # average each cell with its 4 neighbours
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return (a - a.min()) / (a.max() - a.min())


def make_synthetic_terrain(seed=0):
    """Fake Nilgiris-like terrain: two hills and a valley.
    Fallback for when the official data is not on this computer."""
    rng = np.random.default_rng(seed)
    r, c = np.mgrid[0:N, 0:N]

    def hill(row, col, height, width):
        return height * np.exp(-((r - row) ** 2 + (c - col) ** 2) / (2 * width ** 2))

    valley = -150 * np.exp(-((r - c) ** 2) / (2 * 6 ** 2))   # diagonal valley
    elevation = 2200 + hill(18, 46, 350, 9) + hill(46, 18, 280, 10) + valley  # metres

    gy, gx = np.gradient(elevation, CELL_M)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))          # steepness in degrees

    vegetation = np.clip(0.35 + 0.65 * _smooth_noise(rng), 0, 1)
    # wetter in the valley, drier on hilltops
    low = (elevation.max() - elevation) / (elevation.max() - elevation.min())
    moisture = np.clip(0.1 + 0.4 * low + 0.25 * _smooth_noise(rng), 0, 1)

    return {"elevation": elevation, "slope": slope,
            "vegetation": vegetation, "moisture": moisture,
            "burnable": np.ones((N, N), dtype=bool)}


def use_official(source):
    """source: "official", "synthetic", or "auto" (official if the files are there)."""
    if source == "official" and not load_data.available():
        raise FileNotFoundError(f"official data not found in {load_data.RAW}")
    return source == "official" or (source == "auto" and load_data.available())


# ---------------------------------------------------------------- helpers
def _views(dr, dc):
    """Slices so that src[...] and dst[...] line up as (cell, its neighbour at dr,dc).
    No wrap-around: neighbours outside the grid are simply skipped."""
    src = (slice(max(0, -dr), N - max(0, dr)), slice(max(0, -dc), N - max(0, dc)))
    dst = (slice(max(0, dr), N - max(0, -dr)), slice(max(0, dc), N - max(0, -dc)))
    return src, dst


def set_wind(state, wind):
    """wind = {"dir_deg", "speed_kmh"}: single numbers, or 64x64 maps (each cell its own wind).
    state["wind"] keeps the average for display, state["wind_grid"] is what the fire feels."""
    direction, speed = wind["dir_deg"], wind["speed_kmh"]
    state["wind_grid"] = {"dir_deg": np.broadcast_to(direction, (N, N)),
                          "speed_kmh": np.broadcast_to(speed, (N, N))}
    if np.ndim(direction):                                   # average direction as arrows
        rad = np.radians(direction)
        direction = np.degrees(np.arctan2(np.sin(rad).mean(), np.cos(rad).mean())) % 360
    state["wind"] = {"dir_deg": float(direction), "speed_kmh": float(np.mean(speed))}
    for key in ("temp_c", "humidity_pct"):                   # shown on screen, not used for spread
        if key in wind:
            state[key] = wind[key]


def wind_factor(dr, dc, wind):
    """>1 when spreading downwind, <1 when spreading against the wind."""
    spread_deg = np.degrees(np.arctan2(dc, -dr))             # compass bearing of this neighbour
    diff = np.radians(spread_deg - wind["dir_deg"])
    return np.exp(WIND_K * wind["speed_kmh"] * np.cos(diff))


# ---------------------------------------------------------------- spread probability
@lru_cache(maxsize=1)
def load_model():
    if not MODEL_FILE.exists():
        raise FileNotFoundError(f"{MODEL_FILE} not found: run ml/train_spread.py first")
    import joblib
    return joblib.load(MODEL_FILE)["model"]


_cache = {}     # the 8 probability maps only change with the wind, so keep them


def ignition_maps(state):
    """For each of the 8 directions: chance that a cell, IF burning, lights that neighbour."""
    terr, elev, wind = state["terrain"], state["elevation"], state["wind_grid"]
    key = (state["spread_mode"], *(hash(a.tobytes()) for a in (
        elev, terr["vegetation"], terr["moisture"], wind["dir_deg"], wind["speed_kmh"])))
    if key in _cache:
        return _cache[key]
    fuel = terr["vegetation"] * (1 - terr["moisture"])        # how burnable each cell is
    maps, rows = [], []
    for dr, dc in NEIGHBOURS:
        src, dst = _views(dr, dc)
        dist = CELL_M * (1.414 if dr and dc else 1.0)
        rise = np.degrees(np.arctan((elev[dst] - elev[src]) / dist))  # + uphill, - downhill
        local_wind = {k: v[src] for k, v in wind.items()}             # wind at the burning cell
        if state["spread_mode"] == "ml":
            angle = np.radians(np.degrees(np.arctan2(dc, -dr)) - local_wind["dir_deg"])
            toward = local_wind["speed_kmh"] / 3.6 * np.cos(angle)    # m/s blowing at the neighbour
            # same column order as FEATURES in ml/train_spread.py
            rows.append(np.column_stack([terr["vegetation"][dst].ravel(), terr["moisture"][dst].ravel(),
                                         rise.ravel(), toward.ravel(),
                                         np.full(rise.size, 141.42 if dr and dc else 100.0)]))
        else:
            p = BASE_P * fuel[dst] * wind_factor(dr, dc, local_wind) * np.exp(SLOPE_K * rise)
            maps.append(np.clip(p * DIAG if dr and dc else p, 0, 1))
    if state["spread_mode"] == "ml":
        p_all = load_model().predict_proba(np.vstack(rows))[:, 1]
        ends = np.cumsum([len(r) for r in rows])[:-1]
        for (dr, dc), p in zip(NEIGHBOURS, np.split(p_all, ends)):
            dst = _views(dr, dc)[1]
            can_burn = terr["burnable"][dst]
            maps.append(p.reshape(can_burn.shape) * can_burn)         # rock never burns
    if len(_cache) > 200:
        _cache.clear()
    _cache[key] = maps
    return maps


# ---------------------------------------------------------------- simulation
def init_state(seed=0, terrain=None, wind=None, ignitions=None, source="auto",
               spread_mode="formula", burn_steps=None):
    """Start a new run. Same seed -> same run every time.
    With official data and no `wind` given, the wind follows the official hourly weather."""
    if spread_mode not in ("formula", "ml"):
        raise ValueError(f"spread_mode must be 'formula' or 'ml', not {spread_mode!r}")
    burn_steps = burn_steps or BURN_STEPS[spread_mode]
    weather = None
    if terrain is None and use_official(source):
        official = load_data.load_official()
        terrain = official["terrain"]
        weather = official["weather"] if wind is None else None
        ignitions = ignitions or [official["ignition"]]
    terrain = terrain or make_synthetic_terrain(seed)
    ignitions = ignitions or [(N // 2, N // 2)]
    fire = np.zeros((N, N), dtype=np.int8)
    burn_left = np.zeros((N, N), dtype=np.int8)               # steps until a burning cell is burnt
    for r, c in ignitions:
        fire[r, c] = BURNING
        burn_left[r, c] = burn_steps[1]
    risk = terrain["vegetation"] * (1 - terrain["moisture"])  # simple static risk 0-1
    state = {
        "t": 0,
        "fire": fire,
        "risk": risk / risk.max(),
        "elevation": terrain["elevation"],
        "weather": weather,                                  # 24 hourly maps, or None
        "units": [],
        "metrics": {},
        "terrain": terrain,
        "burn_left": burn_left,
        "ever_burned": fire == BURNING,                      # every cell that ever caught fire
        "rng": np.random.default_rng(seed),
        "seed": seed,
        "spread_mode": spread_mode,
        "burn_steps": burn_steps,
    }
    set_wind(state, weather[0] if weather else wind or {"dir_deg": 90.0, "speed_kmh": 15.0})
    state["metrics"] = _metrics(state)
    return state


def _metrics(state):
    fire = state["fire"]
    return {
        # includes cells that were on fire when a unit put them out
        "burned_cells": int(state["ever_burned"].sum()),
        "water_used": 0,
        "distance_m": 0,
        "contained": bool(not np.any(fire == BURNING)),
    }


def step(state, wind=None):
    """Advance the fire by one step (10 minutes). Pass wind={...} to take over the wind;
    otherwise it follows the hourly weather, if there is any."""
    if wind is not None:
        set_wind(state, wind)
        state["weather"] = None
    elif state["weather"] and state["t"] % 6 == 0:
        set_wind(state, state["weather"][state["t"] // 6 % 24])
    fire, burn_left, rng = state["fire"], state["burn_left"], state["rng"]

    burning = fire == BURNING
    p_not = np.ones((N, N))                                   # chance a cell is NOT lit this step
    for (dr, dc), p in zip(NEIGHBOURS, ignition_maps(state)):
        src, dst = _views(dr, dc)
        p_not[dst] *= 1 - p * burning[src]                    # only from burning cells

    # Draw the same amount of random numbers every step, whatever the fire looks like.
    # So with the same seed, every strategy faces exactly the same "luck" (fair comparison).
    roll = rng.random((N, N))
    shortest, longest = state["burn_steps"]
    duration = rng.integers(shortest, longest + 1, size=(N, N))

    lit = (fire == UNBURNT) & (roll < 1 - p_not)

    # cells already burning count down, then become burnt
    burn_left[burning] -= 1
    fire[burning & (burn_left <= 0)] = BURNT

    # newly lit cells start burning
    fire[lit] = BURNING
    state["ever_burned"] |= lit
    burn_left[lit] = duration[lit]

    state["t"] += 1
    state["metrics"] = _metrics(state)
    return state


def suppress(state, cells):
    """Mark cells as suppressed (e.g. a fire line). They will never burn."""
    for r, c in cells:
        if state["fire"][r, c] == UNBURNT:
            state["fire"][r, c] = SUPPRESSED
    return state
