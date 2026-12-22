"""Packs the recorded fires for the browser. ui/player.html plays them there, without asking Python again.

A cell only ever goes unburnt -> burning -> burnt (or treated). So instead of 61 maps we store three numbers per cell:
the step at which it caught fire, burnt out, and was treated (255 = never). That is exact and very small."""
import base64
import json
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

from data.load_data import load_official
from ui.charts import jpeg, terrain_picture
from ui.words import compass, sentences

NEVER = 255


def b64(raw):
    return base64.b64encode(raw).decode()


def pack_cells(fire):
    """fire (steps, 64, 64) -> three maps: first step of burning, burnt, treated."""
    return [np.where((fire == k).any(0), (fire == k).argmax(0), NEVER).astype(np.uint8) for k in (1, 2, 3)]


def unpack_cells(lit, out, treated, steps):
    """The same rule as in player.html. Used by the test to prove that nothing is lost."""
    t = np.arange(steps)[:, None, None]
    return np.where(t >= treated, 3, np.where(t >= out, 2, np.where(t >= lit, 1, 0)))


def pack_replay(path):
    with np.load(path) as f:
        run = dict(f)
    maps = np.concatenate([m.ravel() for m in (*pack_cells(run["fire"]), run["forecast"].astype(np.uint8))])
    entries = json.loads(str(run["log"]))
    log = [[t, sentences([e for e in entries if e["t"] == t], run["fire"][t], run["x"].shape[1])]
           for t in sorted({e["t"] for e in entries})]
    return {"maps": b64(zlib.compress(maps.tobytes(), 9)), "x": run["x"].tolist(), "y": run["y"].tolist(),
            "status": run["status"].tolist(), "burned": run["burned"].tolist(), "end": int(run["contained_step"]),
            "km": run["distance_km"].round(1).tolist(), "deployments": run["deployments"].tolist(),
            "wind": [[f"{v:.0f} km/h", f"to the {compass(d)}"] for v, d in zip(run["wind_speed"], run["wind_dir"])], "log": log}


def pack_all(folder, seeds):
    """Everything the player needs, as JSON text: 12 fires, the terrain picture, and fuel and slope for the tooltip."""
    ground = load_official()["terrain"]
    facts = np.concatenate([(ground["vegetation"] * 100).round().ravel(), ground["slope"].round().ravel(),
                            (~ground["burnable"]).ravel()]).astype(np.uint8)
    hills = np.asarray(Image.fromarray(ground["elevation"].astype(np.float32)).resize((128, 128), Image.BICUBIC))
    runs = {f"{plan}_{wind}_{seed}": pack_replay(Path(folder) / f"{plan}_{wind}_{seed}.npz")
            for plan in ("baseline", "hybrid") for wind in "AB" for seed in seeds}
    return json.dumps({"runs": runs, "seeds": seeds, "terrain": jpeg(terrain_picture()),
                       "facts": b64(facts.tobytes()), "hills": hills.round().astype(int).ravel().tolist()}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def page(data, mode):
    """mode: 'mission' (map, cards, decision log), 'race' (both plans side by side) or 'hills' (3D)."""
    html = (Path(__file__).parent / "player.html").read_text(encoding="utf-8")
    return html.replace('"__MODE__"', json.dumps(mode)).replace('"__DATA__"', data)
