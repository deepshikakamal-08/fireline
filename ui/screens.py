"""What the app shows from the official data: the ground of the maps and the Blackout pictures.
On a computer without data/official/ (for example in the cloud) the app uses the saved copy of exactly these screens.
Save it again with:  python -m ui.screens"""
import base64
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from blackout.packets import CHECKPOINTS, arrived, thermal, truth
from data import load_data
from ui import charts

REPLAYS = Path(__file__).resolve().parent.parent / "data" / "replays"
SAVED = REPLAYS / "screens.json"
SCENARIOS = ["CAL01", "BLIND01", "BLIND02"]


@lru_cache(maxsize=1)
def saved():
    return json.loads(SAVED.read_text(encoding="utf-8"))


def ground():
    """The terrain picture, fuel and slope for the tooltip, and the heights for the 3D view."""
    if not load_data.available():
        return saved()["ground"]
    land = load_data.load_official()["terrain"]
    facts = np.concatenate([(land["vegetation"] * 100).round().ravel(), land["slope"].round().ravel(),
                            (~land["burnable"]).ravel()]).astype(np.uint8)
    hills = np.asarray(Image.fromarray(land["elevation"].astype(np.float32)).resize((128, 128), Image.BICUBIC))
    return {"terrain": charts.jpeg(charts.terrain_picture()), "facts": base64.b64encode(facts.tobytes()).decode(),
            "hills": hills.round().astype(int).ravel().tolist()}


def blackout(scenario, cutoff):
    """One moment: the pictures and the counts for the texts under them."""
    if not load_data.available():
        return saved()["blackout"][f"{scenario}_{cutoff}"]
    with np.load(REPLAYS / "blackout.npz") as f:
        now, touched = f[f"{scenario}_{cutoff}"].astype(float)[:2]
    d = arrived(thermal(scenario), cutoff).sort_values(["event_step", "available_step"], kind="stable")
    last = d.drop_duplicates("cell_id", keep="last")
    heat = np.full((64, 64), np.nan)                     # the latest reading that had arrived, empty = none
    heat[last.row, last.col] = last.heat
    pictures = {"sensors": charts.heat_picture(heat),
                "estimate": charts.fire_picture(now, np.clip((touched - now) / np.maximum(1 - now, 1e-6), 0, 1))}
    counts = {"readings": len(d), "now": float(now.sum()), "touched": float(touched.sum())}
    if scenario == "CAL01":                              # only here the true fire is known
        on, all_ = truth()[cutoff]["burning_now"], truth()[cutoff]["affected_now"]
        pictures["truth"] = charts.fire_picture(on, all_ - on)
        counts |= {"true_now": int(on.sum()), "true_touched": int(all_.sum())}
    return [pictures, counts]


if __name__ == "__main__":
    if not load_data.available():
        raise SystemExit("This needs the official data in data/official/.")
    screens = {"ground": ground(), "blackout": {f"{s}_{c}": blackout(s, c) for s in SCENARIOS for c in CHECKPOINTS}}
    SAVED.write_text(json.dumps(screens, separators=(",", ":")), encoding="utf-8")
    print(f"saved {SAVED.name}: {SAVED.stat().st_size / 1e6:.1f} MB")
