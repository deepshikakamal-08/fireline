"""Fireline fire engine: cellular-automata wildfire spread on a 64x64 grid.

Grid: 64 x 64 cells, each 100 m x 100 m (6.4 km square). One step = 10 minutes.
Cell states: 0 unburnt, 1 burning, 2 burnt, 3 suppressed (never burns).

Chance that a burning cell lights one of its 8 neighbours:
    p = BASE_P * veg * (1 - moisture) * wind_factor * slope_factor
Wind direction is where the wind blows TO, in compass degrees (0 = north/up, 90 = east/right).
"""
import numpy as np

N = 64              # grid size (cells per side)
CELL_M = 100        # metres per cell
STEP_MIN = 10       # minutes per step

UNBURNT, BURNING, BURNT, SUPPRESSED = 0, 1, 2, 3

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
    Will be replaced by real data from data/load_data.py."""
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
            "vegetation": vegetation, "moisture": moisture}


# ---------------------------------------------------------------- helpers
def _views(dr, dc):
    """Slices so that src[...] and dst[...] line up as (cell, its neighbour at dr,dc).
    No wrap-around: neighbours outside the grid are simply skipped."""
    src = (slice(max(0, -dr), N - max(0, dr)), slice(max(0, -dc), N - max(0, dc)))
    dst = (slice(max(0, dr), N - max(0, -dr)), slice(max(0, dc), N - max(0, -dc)))
    return src, dst


def wind_factor(dr, dc, wind):
    """>1 when spreading downwind, <1 when spreading against the wind."""
    spread_deg = np.degrees(np.arctan2(dc, -dr))             # compass bearing of this neighbour
    diff = np.radians(spread_deg - wind["dir_deg"])
    return np.exp(WIND_K * wind["speed_kmh"] * np.cos(diff))


# ---------------------------------------------------------------- simulation
def init_state(seed=0, terrain=None, wind=None, ignitions=((N // 2, N // 2),)):
    """Start a new run. Same seed -> same run every time."""
    terrain = terrain or make_synthetic_terrain(seed)
    fire = np.zeros((N, N), dtype=np.int8)
    burn_left = np.zeros((N, N), dtype=np.int8)               # steps until a burning cell is burnt
    for r, c in ignitions:
        fire[r, c] = BURNING
        burn_left[r, c] = 2
    risk = terrain["vegetation"] * (1 - terrain["moisture"])  # simple static risk 0-1
    state = {
        "t": 0,
        "fire": fire,
        "risk": risk / risk.max(),
        "elevation": terrain["elevation"],
        "wind": dict(wind or {"dir_deg": 90.0, "speed_kmh": 15.0}),
        "units": [],
        "metrics": {},
        "terrain": terrain,
        "burn_left": burn_left,
        "ever_burned": fire == BURNING,                      # every cell that ever caught fire
        "rng": np.random.default_rng(seed),
        "seed": seed,
    }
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
    """Advance the fire by one step (10 minutes). Pass wind={...} to change the wind."""
    if wind is not None:
        state["wind"] = dict(wind)
    fire, burn_left, rng = state["fire"], state["burn_left"], state["rng"]
    terr, elev = state["terrain"], state["elevation"]

    burning = fire == BURNING
    fuel = terr["vegetation"] * (1 - terr["moisture"])        # how burnable each cell is
    p_not = np.ones((N, N))                                   # chance a cell is NOT lit this step

    for dr, dc in NEIGHBOURS:
        src, dst = _views(dr, dc)
        dist = CELL_M * (1.414 if dr and dc else 1.0)
        rise = np.degrees(np.arctan((elev[dst] - elev[src]) / dist))  # + uphill, - downhill
        p = BASE_P * fuel[dst] * wind_factor(dr, dc, state["wind"]) * np.exp(SLOPE_K * rise)
        if dr and dc:
            p *= DIAG
        p = np.clip(p, 0, 1) * burning[src]                   # only from burning cells
        p_not[dst] *= 1 - p

    # Draw the same amount of random numbers every step, whatever the fire looks like.
    # So with the same seed, every strategy faces exactly the same "luck" (fair comparison).
    roll = rng.random((N, N))
    duration = rng.integers(1, 3, size=(N, N))               # 1 or 2 steps of burning

    lit = (fire == UNBURNT) & (roll < 1 - p_not)

    # cells already burning count down, then become burnt
    burn_left[burning] -= 1
    fire[burning & (burn_left <= 0)] = BURNT

    # newly lit cells burn for 1-2 steps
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
