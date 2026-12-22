"""Checks for the blackout mission. Most important: no future data. We scramble every packet that has
not arrived by the checkpoint and expect exactly the same prediction. Run from the repo root."""
import os
import numpy as np
import pandas as pd

from blackout import packets
from blackout.filter import predict
from blackout.run import naive


def scrambled(df, cutoff, columns):
    df = df.copy()
    future = (df.available_step > cutoff).to_numpy()
    rng = np.random.default_rng(1)
    for c in columns:
        df.loc[future, c] = rng.uniform(0, 1, future.sum())
    return df


def forget():
    packets.thermal.cache_clear()
    packets.weather.cache_clear()


original = packets._raw()
real_raw = packets._raw
for scenario, cutoff in (("CAL01", 30), ("BLIND01", 42), ("BLIND02", 18)):
    packets._raw = real_raw
    forget()
    model = packets.sensor_model()                              # reliability is learned beforehand on CAL01
    before = predict(scenario, cutoff, model), naive(scenario, cutoff)
    fake = (scrambled(original[0], cutoff, ["thermal_value"]),
            scrambled(original[1], cutoff, ["wind_speed", "wind_from_deg", "temp_c", "humidity_pct"]))
    packets._raw = lambda: fake
    forget()
    after = predict(scenario, cutoff, model), naive(scenario, cutoff)
    for a, b in zip(before, after):
        for k in a:
            assert np.array_equal(a[k], b[k]), f"{scenario} step {cutoff}: {k} used a future packet!"
    p = before[0]
    assert all(((v >= 0) & (v <= 1)).all() for v in p.values())
    assert (p["burning_now"] <= p["affected_now"] + 1e-12).all() and (p["new_affected_3"] <= p["new_affected_6"] + 1e-12).all()
    print(f"{scenario} step {cutoff}: scrambling all future packets changes nothing ✔")

for path in ("docs/results/blackout_predictions.csv", "outputs/blackout_predictions.csv"):
    if not os.path.exists(path):
        continue
    out = pd.read_csv(path)
    assert len(out) == 2 * 5 * 4096 and not out.isna().any().any()
    assert not out.duplicated(["scenario_id", "cutoff_step", "cell_id"]).any()
    print(f"{path}: 40,960 rows, no gaps, no duplicates ✔")
