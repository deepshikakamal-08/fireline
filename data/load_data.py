"""Clean the official Blackout datasets and hand them to the simulator.

Run from the repo root to rebuild the report and the cleaned training table:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe -m data.load_data

Grid: cell_id "C2867" is a running number = row * 64 + column (NOT CXXYY).
y_m points NORTH, but row 0 of our grid is the north edge, so rows are flipped.
"""
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "official" / "core_reference"
CLEAN = ROOT / "data" / "clean"
REPORT = ROOT / "outputs" / "data_quality_report.md"

N, CELL_M, STEP_MIN = 64, 100, 10
FT_TO_M = 0.3048
IGNITION_CELL = "C2015"      # official start of the fire (scenario_catalog.csv)


def available():
    return all((RAW / f).exists() for f in ("terrain.csv", "weather.csv", "resources.csv"))


def cell_to_rc(cell_id):
    """'C2015' -> (row, col) on our grid, row 0 = north."""
    row_from_south, col = divmod(int(cell_id[1:]), N)
    return N - 1 - row_from_south, col


def _note(log, table, issue, before, after, action, why):
    log.append((table, issue, before, after, action, why))


# ---------------------------------------------------------------- terrain
def _fill_from_neighbours(values, cover):
    """Fill NaN with the mean of the nearest known cells of the same land cover.
    Looks 1 cell around, then 2, ... Only measured values are used, never filled ones."""
    out = values.copy()
    widest = 0
    for r, c in np.argwhere(np.isnan(values)):
        for radius in range(1, N):
            box = (slice(max(0, r - radius), r + radius + 1), slice(max(0, c - radius), c + radius + 1))
            near = values[box][cover[box] == cover[r, c]]
            near = near[~np.isnan(near)]
            if len(near):
                out[r, c] = near.mean()
                widest = max(widest, radius)
                break
    return out, widest


def clean_terrain(log):
    df = pd.read_csv(RAW / "terrain.csv")
    n_raw = len(df)

    # 1. missing-value code first, so "most complete row" counts it as missing
    n_bad = int((df.fuel_density == -999).sum())
    df["fuel_density"] = df.fuel_density.replace(-999, np.nan)

    # 2. duplicates: keep the most complete row of each cell
    df["n_known"] = df.notna().sum(axis=1)
    df = df.sort_values(["cell_id", "n_known"], ascending=[True, False], kind="stable")
    df = df.drop_duplicates("cell_id").drop(columns="n_known")
    _note(log, "terrain", "duplicate cell_ids", f"{n_raw} rows", f"{len(df)} rows",
          f"removed {n_raw - len(df)}, kept most complete row", "each grid cell must appear once")
    _note(log, "terrain", "fuel_density = -999", f"{n_bad} rows ({int(df.fuel_density.isna().sum())} cells)",
          "0", "marked as missing", "-999 is a code for 'no data', not a real density")

    # 3. feet -> metres
    ft = df.elevation_unit == "ft"
    df.loc[ft, "elevation"] *= FT_TO_M
    _note(log, "terrain", "elevation in feet", f"{int(ft.sum())} cells", "0", "multiplied by 0.3048",
          "mixed units would create fake 5,000 m cliffs")

    # 4. onto the grid, checking cell_id against x_m / y_m
    idx = df.cell_id.str[1:].astype(int)
    matches = int((idx == df.y_m // CELL_M * N + df.x_m // CELL_M).sum())
    if len(df) != N * N or matches != N * N:
        raise ValueError(f"grid mapping broken: {len(df)} cells, {matches} match x_m/y_m")
    _note(log, "terrain", "cell_id to grid", f"{len(df)} cells", f"{matches} agree with x_m/y_m",
          "used row*64 + column", "IDs are a running number; the CXXYY reading does not match x_m/y_m")
    rows, cols = N - 1 - (df.y_m // CELL_M).to_numpy(), (df.x_m // CELL_M).to_numpy()

    def grid(col, dtype=float):
        g = np.empty((N, N), dtype=dtype)
        g[rows, cols] = df[col].to_numpy()
        return g

    cover, elevation = grid("land_cover", object), grid("elevation")

    # 5. fill gaps from neighbours, clip to 0-1
    filled = {}
    for col in ("fuel_density", "fuel_moisture"):
        raw = grid(col)
        full, widest = _fill_from_neighbours(raw, cover)
        _note(log, "terrain", f"{col} missing", f"{int(np.isnan(raw).sum())} cells",
              str(int(np.isnan(full).sum())), f"neighbour average, same land cover (within {widest} cells)",
              "nearby cells of the same type are the best local guess")
        outside = int(((full < 0) | (full > 1)).sum())
        _note(log, "terrain", f"{col} outside 0-1", f"{outside} cells", "0", "clipped to 0-1", "valid range check")
        filled[col] = np.clip(full, 0, 1)

    # 6. rock cannot burn
    burnable = cover != "rock"
    _note(log, "terrain", "rock cells with fuel > 0", f"{int((~burnable).sum())} cells", "0",
          "fuel set to 0", "rock is not burnable")

    gy, gx = np.gradient(elevation, CELL_M)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    return {"elevation": elevation, "slope": slope, "land_cover": cover, "burnable": burnable,
            "vegetation": np.where(burnable, filled["fuel_density"], 0.0),
            "moisture": filled["fuel_moisture"]}


# ---------------------------------------------------------------- weather
def clean_weather(log):
    df = pd.read_csv(RAW / "weather.csv")
    n_raw = len(df)
    df = df.drop_duplicates()
    if df.duplicated(["station_id", "hour"]).any():
        raise ValueError("same station+hour with different values: needs a rule")
    _note(log, "weather", "duplicate station+hour", f"{n_raw} rows", f"{len(df)} rows",
          f"removed {n_raw - len(df)} exact copies", "a copy would count twice in averages")

    kmh = df.speed_unit == "km/h"
    df["speed_ms"] = df.wind_speed.where(~kmh, df.wind_speed / 3.6)
    _note(log, "weather", "wind speed in km/h", f"{int(kmh.sum())} rows", "0", "divided by 3.6 to get m/s",
          "one unit for all stations")

    bad = ~df.wind_from_deg.between(0, 360)
    df["dir_invalid"] = bad
    _note(log, "weather", "wind_from_deg outside 0-360", f"{int(bad.sum())} rows", "0",
          "flagged as invalid, then filled like a missing value", "not a compass direction")

    # directions are averaged as arrows (350 and 10 average to 0, not 180)
    towards = np.radians((df.wind_from_deg + 180) % 360).where(~bad)
    df["east"], df["north"] = np.sin(towards), np.cos(towards)
    df = df.sort_values(["station_id", "hour"])
    n_missing = int(df.speed_ms.isna().sum())
    cols = ["speed_ms", "east", "north", "temp_c", "humidity_pct"]
    df[cols] = df.groupby("station_id")[cols].transform(
        lambda s: s.interpolate(limit_direction="both"))
    _note(log, "weather", "wind speed missing", f"{n_missing} rows", str(int(df.speed_ms.isna().sum())),
          "straight line between the same station's hours before and after", "wind changes smoothly by the hour")
    _note(log, "weather", "direction is 'wind from'", f"{len(df)} rows", "0", "added 180 degrees",
          "the engine needs where the wind blows TO")
    return df


def _field(s, trust=None):
    """One set of station readings -> 64x64 maps, inverse-distance weighted. Gaps are skipped.
    trust: optional extra weight per reading (e.g. less for old ones)."""
    trust = np.ones(len(s)) if trust is None else np.asarray(trust)
    rows, cols = np.mgrid[0:N, 0:N]
    x, y = (cols + 0.5) * CELL_M, (N - 1 - rows + 0.5) * CELL_M      # cell centres
    m = {}
    for c in ("speed_ms", "east", "north", "temp_c", "humidity_pct"):
        k = s[s[c].notna()]
        d2 = (x[..., None] - k.x_m.to_numpy()) ** 2 + (y[..., None] - k.y_m.to_numpy()) ** 2
        w = trust[s[c].notna().to_numpy()] / np.maximum(d2, 1.0)
        m[c] = (w / w.sum(axis=-1, keepdims=True)) @ k[c].to_numpy()
    return {"dir_deg": np.degrees(np.arctan2(m["east"], m["north"])) % 360,
            "speed_kmh": m["speed_ms"] * 3.6,
            "temp_c": m["temp_c"], "humidity_pct": m["humidity_pct"]}


def weather_fields(stations):
    """24 hourly maps (list of dicts of 64x64 arrays)."""
    return [_field(stations[stations.hour == hour]) for hour in range(24)]


def packet_weather(scenario="CAL01", log=None):
    """The real wind of one official fire, from weather_packets.csv, as a wind schedule
    {step: maps}. Uses the time of measurement, so it is for checking the engine afterwards,
    not for live prediction (packets arrive a few steps late)."""
    df = pd.read_csv(RAW.parent / "weather_packets.csv")
    df = df[df.scenario_id == scenario]
    n_raw = len(df)
    df = df.drop_duplicates("packet_id")
    speed = df.wind_speed.where(df.speed_unit == "m/s", df.wind_speed / 3.6)
    bad_speed = speed.notna() & ~((df.wind_speed >= 0) & (speed <= 40))
    bad_dir = df.wind_from_deg.notna() & ~df.wind_from_deg.between(0, 360)
    bad_temp = df.temp_c.notna() & ~df.temp_c.between(-10, 55)
    bad_hum = df.humidity_pct.notna() & ~df.humidity_pct.between(0, 100)
    towards = np.radians((df.wind_from_deg + 180) % 360).mask(bad_dir)
    df = df.assign(speed_ms=speed.mask(bad_speed), east=np.sin(towards), north=np.cos(towards),
                   temp_c=df.temp_c.mask(bad_temp), humidity_pct=df.humidity_pct.mask(bad_hum))
    if log is not None:
        _note(log, f"packets {scenario}", "duplicate packets", f"{n_raw} rows", f"{len(df)} rows",
              f"removed {n_raw - len(df)}", "same packet_id sent twice")
        for name, bad, valid in (("wind speed", bad_speed, "0-40 m/s"), ("wind direction", bad_dir, "0-360"),
                                 ("temperature", bad_temp, "-10 to 55 C"), ("humidity", bad_hum, "0-100 %")):
            _note(log, f"packets {scenario}", f"impossible {name}", f"{int(bad.sum())} rows", "0",
                  f"ignored (valid: {valid})", "sensor error; the map uses the other stations")
    return {int(step): _field(s) for step, s in df.groupby("event_step")}


# ---------------------------------------------------------------- historical + resources
def clean_transitions(log):
    df = pd.read_csv(RAW / "historical_transitions.csv")
    n_raw = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    _note(log, "historical", "exact duplicate rows", f"{n_raw} rows", f"{len(df)} rows",
          f"removed {n_raw - len(df)}", "a copy in both train and test would inflate ML scores")
    df["moisture_was_missing"] = df.moisture.isna()
    band = pd.cut(df.fuel_density, [0, 0.2, 0.4, 0.6, 0.8, 1.0], include_lowest=True)
    n_missing = int(df.moisture.isna().sum())
    df["moisture"] = df.moisture.fillna(df.groupby(band, observed=True).moisture.transform("median"))
    _note(log, "historical", "moisture missing", f"{n_missing} rows", str(int(df.moisture.isna().sum())),
          "median of its fuel band (5 bands of 0.2)", "keeps the row for ML; column moisture_was_missing marks it")
    return df


def load_resources():
    """The 6 official units. Cooldown is rounded up to whole 10-minute steps."""
    df = pd.read_csv(RAW / "resources.csv")
    return [{"id": r.unit_id, "base": cell_to_rc(r.start_cell), "speed_m_min": float(r.speed_m_per_min),
             "capacity": int(r.capacity_cells), "cooldown_steps": math.ceil(r.cooldown_min / STEP_MIN)}
            for r in df.itertuples()]


# ---------------------------------------------------------------- public entry points
@lru_cache(maxsize=1)
def load_official():
    """Everything the simulator needs, cleaned. Read once, then kept in memory."""
    log = []
    terrain = clean_terrain(log)
    weather = weather_fields(clean_weather(log))
    return {"terrain": terrain, "weather": weather, "units": load_resources(),
            "ignition": cell_to_rc(IGNITION_CELL), "log": log}


def main():
    data = load_official()
    log = list(data["log"])
    history = clean_transitions(log)
    if (RAW.parent / "weather_packets.csv").exists():
        packet_weather("CAL01", log)
    CLEAN.mkdir(parents=True, exist_ok=True)
    history.to_csv(CLEAN / "historical_transitions.csv", index=False)

    t = data["terrain"]
    lines = ["# Data quality report", "",
             "Made by `data/load_data.py`. The raw files are never changed.", "",
             "| Table | Issue | Before | After | What we did | Why |", "|---|---|---|---|---|---|"]
    lines += ["| " + " | ".join(row) + " |" for row in log]
    lines += ["", "## Things to know", "",
              "- **North:** `y_m` points north. In calibration run CAL01, wind from the south (steps 24-42) "
              "pushes the fire towards higher `y_m`. Our grid has north at the top, so rows are flipped.",
              "- **Time:** weather hour 0 = simulation step 0 (the CAL01 wind packets match it).",
              f"- **Terrain after cleaning:** {t['elevation'].min():.0f}-{t['elevation'].max():.0f} m, "
              f"mean slope {t['slope'].mean():.1f} deg, {int((t['slope'] > 30).sum())} cells steeper than 30 deg "
              "(units cannot enter them).",
              "- **Temperature and humidity** maps are built and shown, but the spread formula does not use them.",
              "- **Units:** no fixes needed. Cooldown is rounded up to whole 10-minute steps.", "",
              "| Unit | Start (row, col) | Speed m/min | Capacity (cells) | Cooldown (steps) |", "|---|---|---|---|---|"]
    lines += [f"| {u['id']} | {u['base']} | {u['speed_m_min']:.0f} | {u['capacity']} | {u['cooldown_steps']} |"
              for u in data["units"]]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
