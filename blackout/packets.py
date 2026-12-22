"""Clean the blackout sensor packets and learn how far each sensor can be trusted.

THE RULE: at checkpoint c only packets with available_step <= c exist. `arrived()` is the only
place that decides this, and everything that predicts gets its packets through it.
"""
from functools import lru_cache

import numpy as np
import pandas as pd

from data.load_data import RAW, _field, cell_to_rc

OFFICIAL = RAW.parent
CHECKPOINTS = [18, 30, 42, 54, 66]
SOURCES = ["DRONE_A", "DRONE_B", "GROUND_A", "SAT_A"]
UNTOUCHED, BURNT, BURNING = 0, 1, 2      # true state of a cell, as the sensors see it
N_BINS = 10                              # heat is sorted into 10 bins: 0-0.1, 0.1-0.2, ...
HOT = 0.5
CONFLICT_GAP = 0.4                       # two sensors, same cell and step, differ by more than this
CONFLICT_WEIGHT = 0.5
HALF_LIFE = 12                           # a reading loses half its weight every 12 steps (2 hours)


def arrived(df, cutoff):
    """Only the packets that have arrived by the checkpoint. No future data can pass."""
    return df[df.available_step <= cutoff]


@lru_cache(maxsize=1)
def _raw():
    return (pd.read_csv(OFFICIAL / "thermal_packets.csv").drop_duplicates("packet_id"),
            pd.read_csv(OFFICIAL / "weather_packets.csv").drop_duplicates("packet_id"))


# ---------------------------------------------------------------- thermal
@lru_cache(maxsize=8)
def thermal(scenario):
    """All usable heat readings of one fire (NOT yet limited to a checkpoint)."""
    df = _raw()[0]
    df = df[df.scenario_id == scenario]
    heat = df.thermal_value.where(df.thermal_unit == "fraction", df.thermal_value / 100)
    df = df.assign(heat=heat)[heat.between(0, 1)]
    rc = np.array([cell_to_rc(c) for c in df.cell_id])
    return df.assign(row=rc[:, 0], col=rc[:, 1], source=[SOURCES.index(s) for s in df.source_id],
                     quality=df.quality_hint.clip(0, 1)).reset_index(drop=True)


def flag_conflicts(df):
    """True where another sensor reports something very different for the same cell and step."""
    g = df.groupby(["cell_id", "event_step"])
    several = g.source_id.transform("nunique") > 1
    return several & (g.heat.transform("max") - g.heat.transform("min") > CONFLICT_GAP)


def readings_at(df, cutoff):
    """What the filter may use at a checkpoint: arrived packets with their weights."""
    df = arrived(df, cutoff)
    weight = df.quality * 0.5 ** ((cutoff - df.event_step) / HALF_LIFE)
    weight = weight * np.where(flag_conflicts(df), CONFLICT_WEIGHT, 1.0)
    return df.assign(weight=weight)


# ---------------------------------------------------------------- weather
@lru_cache(maxsize=8)
def weather(scenario):
    """All weather packets of one fire: m/s, wind TOWARDS as arrows, impossible values blanked."""
    df = _raw()[1]
    df = df[df.scenario_id == scenario]
    speed = df.wind_speed.where(df.speed_unit == "m/s", df.wind_speed / 3.6)
    speed = speed.where((df.wind_speed >= 0) & (speed <= 40))
    towards = np.radians((df.wind_from_deg + 180) % 360).where(df.wind_from_deg.between(0, 360))
    return df.assign(speed_ms=speed, east=np.sin(towards), north=np.cos(towards),
                     temp_c=df.temp_c.where(df.temp_c.between(-10, 55)),
                     humidity_pct=df.humidity_pct.where(df.humidity_pct.between(0, 100)))


def wind_maps(df, cutoff):
    """{step: wind map} for steps 0..cutoff, from arrived packets only. A reading counts less
    the further it is in time from the step (half for every 2 steps)."""
    df = arrived(df, cutoff)
    maps = {}
    for t in range(cutoff + 1):
        gap = (df.event_step - t).abs()
        near = gap <= max(6, gap.min())
        maps[t] = _field(df[near], 0.5 ** (gap[near].to_numpy() / 2))
    return maps


# ---------------------------------------------------------------- sensor reliability (CAL01 only)
@lru_cache(maxsize=1)
def truth():
    """CAL01 answers: {checkpoint: {column: 64x64 map}}"""
    df = pd.read_csv(OFFICIAL / "calibration_truth.csv")
    rc = np.array([cell_to_rc(c) for c in df.cell_id])
    out = {}
    for c in CHECKPOINTS:
        rows = (df.cutoff_step == c).to_numpy()
        out[c] = {}
        for col in ("burning_now", "affected_now", "new_affected_3", "new_affected_6"):
            m = np.zeros((64, 64), dtype=int)
            m[rc[rows, 0], rc[rows, 1]] = df[col].to_numpy()[rows]
            out[c][col] = m
    return out


@lru_cache(maxsize=8)
def labelled(skip=None):
    """CAL01 readings measured exactly at a checkpoint, with the true state of their cell.
    skip: leave this checkpoint (or these) out, used when that checkpoint is being scored."""
    skip = skip if isinstance(skip, tuple) else (skip,)
    parts = []
    for c, maps in truth().items():
        if c not in skip:
            d = thermal("CAL01")
            d = d[d.event_step == c]
            state = maps["affected_now"] + maps["burning_now"]          # 0 untouched, 1 burnt, 2 burning
            parts.append(d.assign(state=state[d.row, d.col]))
    return pd.concat(parts)


def sensor_model(skip=None, smooth=False):
    """log P(heat bin | true state) per sensor: array [source, bin, state].
    Few burning readings per sensor, so each sensor is pulled towards the average of all four.
    smooth: share counts with the neighbouring heat bins, so rare levels are not judged by luck."""
    d = labelled(skip)
    counts = np.zeros((len(SOURCES), N_BINS, 3))
    np.add.at(counts, (d.source, heat_bin(d.heat), d.state), 1)
    if smooth:
        wide = np.pad(counts, ((0, 0), (1, 1), (0, 0)), mode="edge")
        counts = 0.25 * wide[:, :-2] + 0.5 * wide[:, 1:-1] + 0.25 * wide[:, 2:]
    pooled = counts.sum(axis=0) + 0.5
    pooled /= pooled.sum(axis=0)
    table = counts + 20 * pooled
    return np.log(table / table.sum(axis=1, keepdims=True))


def heat_bin(heat):
    return np.minimum((np.asarray(heat) * N_BINS).astype(int), N_BINS - 1)


# ---------------------------------------------------------------- report
def write_report(path="outputs/blackout_data_report.md"):
    scenarios = ["CAL01", "BLIND01", "BLIND02"]
    t_all = pd.read_csv(OFFICIAL / "thermal_packets.csv")
    w_all = pd.read_csv(OFFICIAL / "weather_packets.csv")
    lines = ["# Blackout data report", "", "Made by `blackout/packets.py`. The raw files are never changed.", "",
             "## Fixes", "", "| Issue | " + " | ".join(scenarios) + " | What we did |", "|---|---|---|---|---|"]

    def row(name, fn, action):
        lines.append(f"| {name} | " + " | ".join(str(int(fn(s))) for s in scenarios) + f" | {action} |")

    def T(s):
        d = t_all[t_all.scenario_id == s].drop_duplicates("packet_id")
        return d.assign(v=d.thermal_value.where(d.thermal_unit == "fraction", d.thermal_value / 100))

    def W(s):
        d = w_all[w_all.scenario_id == s].drop_duplicates("packet_id")
        return d.assign(v=d.wind_speed.where(d.speed_unit == "m/s", d.wind_speed / 3.6))

    row("Thermal packets", lambda s: (t_all.scenario_id == s).sum(), "")
    row("- sent twice", lambda s: (t_all.scenario_id == s).sum() - len(T(s)), "removed")
    row("- in percent", lambda s: (T(s).thermal_unit == "pct").sum(), "divided by 100")
    row("- value missing", lambda s: T(s).v.isna().sum(), "dropped")
    row("- outside 0-1 (-999, -0.35, 1.35, 1.9)", lambda s: (T(s).v.notna() & ~T(s).v.between(0, 1)).sum(),
        "dropped: sensor error")
    row("- **usable**", lambda s: len(thermal(s)), "weighted by quality_hint, age and conflicts")
    row("- conflicting with another sensor", lambda s: flag_conflicts(thermal(s)).sum(), "flagged, half weight")
    row("Weather packets", lambda s: (w_all.scenario_id == s).sum(), "")
    row("- sent twice", lambda s: (w_all.scenario_id == s).sum() - len(W(s)), "removed")
    row("- in km/h", lambda s: (W(s).speed_unit == "km/h").sum(), "divided by 3.6")
    row("- speed missing", lambda s: W(s).v.isna().sum(), "ignored, other stations fill in")
    row("- impossible speed", lambda s: (W(s).v.notna() & ~((W(s).wind_speed >= 0) & (W(s).v <= 40))).sum(),
        "ignored (valid 0-40 m/s)")
    row("- direction outside 0-360", lambda s: (W(s).wind_from_deg.notna() & ~W(s).wind_from_deg.between(0, 360)).sum(),
        "flagged invalid, ignored")
    row("- direction 'from'", lambda s: W(s).wind_from_deg.between(0, 360).sum(), "turned into 'towards'")

    lines += ["", "## Packets still on their way at each checkpoint (never used)", "",
              "Measured at or before the checkpoint, but arriving later. Thermal / weather:", "",
              "| Fire | " + " | ".join(f"step {c}" for c in CHECKPOINTS) + " |", "|---|" + "---|" * len(CHECKPOINTS)]
    for s in scenarios:
        late = [" / ".join(str(int(((d.event_step <= c) & (d.available_step > c)).sum()))
                           for d in (thermal(s), weather(s))) for c in CHECKPOINTS]
        lines.append(f"| {s} | " + " | ".join(late) + " |")

    d = labelled()
    d = d.assign(hot=d.heat > HOT)
    lines += ["", "## How reliable is each sensor?", "",
              f"Learned on CAL01 only, from {len(d)} readings taken exactly at a checkpoint. Hot = above {HOT}.", "",
              "| Sensor | Finds burning cells | False alarm, untouched | False alarm, burnt | Typical noise | "
              "Readings on burning cells |", "|---|---|---|---|---|---|"]
    for i, name in enumerate(SOURCES):
        s = d[d.source == i]
        cold = s.heat[(s.state == UNTOUCHED) & ~s.hot]
        rate = [s.hot[s.state == k].mean() for k in (BURNING, UNTOUCHED, BURNT)]
        lines.append(f"| {name} | {rate[0]:.0%} | {rate[1]:.0%} | {rate[2]:.0%} | ± {cold.std():.2f} | "
                     f"{(s.state == BURNING).sum()} |")
    a, b = [thermal("CAL01")[thermal("CAL01").source_id == n].groupby(["cell_id", "event_step"]).heat.mean()
            for n in ("DRONE_A", "DRONE_B")]
    pairs = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
    lines += ["", f"DRONE_A and DRONE_B looked at the same cell in the same step {len(pairs)} times on CAL01 and "
              f"disagreed on hot / not hot in {((pairs.a > HOT) != (pairs.b > HOT)).mean():.0%} of them.",
              "False alarms do not repeat on the same cell, so several readings together are much stronger than one."]
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return "\n".join(lines)
