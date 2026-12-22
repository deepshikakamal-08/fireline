"""Pictures and cards of the app. No online maps: the terrain is drawn from our own elevation data."""
import base64
import io
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from data.load_data import load_official

N, ZOOM = 64, 16
FIRE, HYBRID, BASELINE = "#FF5C1E", "#FF6B35", "#8A94A6"
BURNT, FOREST, ROCK, EMPTY = "#1F2125", "#5E7050", "#747B82", "#0B0E13"
HEAT = ["#1A2230", "#7A2F16", "#FF6B35", "#FFE0C2"]                       # cold to hot, or 0% to 100%


def rgb(colour):
    return np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)


def jpeg(picture):
    file = io.BytesIO()
    Image.fromarray(np.clip(picture, 0, 255).astype(np.uint8)).save(file, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(file.getvalue()).decode()


def big(a):
    return np.asarray(a, dtype=float).repeat(ZOOM, 0).repeat(ZOOM, 1)[..., None]


# ---------------------------------------------------------------- pictures
@lru_cache(maxsize=1)
def terrain_picture():
    """Hills lit from the north-west, with a thin height line every 50 m. Green = burnable, grey = rock."""
    ground = load_official()["terrain"]
    calm = Image.fromarray(ground["elevation"].astype(np.float32)).resize((22, 22), Image.BOX)   # hills, not bumps
    height = np.asarray(calm.resize((N * ZOOM, N * ZOOM), Image.BICUBIC), dtype=float)
    south, east = np.gradient(height, 100 / ZOOM)
    light = np.clip(0.8 + 1.7 * (east + south) / np.sqrt(1 + east ** 2 + south ** 2), 0.4, 1.2)[..., None]
    level = ((height - height.min()) / np.ptp(height))[..., None]
    rock = big(~ground["burnable"])
    colour = (rgb("#3A5240") + level * (rgb("#8E976B") - rgb("#3A5240"))) * (1 - rock) + rgb(ROCK) * rock
    metres = np.abs(height - np.round(height / 50) * 50)                   # distance to the next height line ...
    pixels = metres / (np.hypot(south, east) * 100 / ZOOM + 1e-6)          # ... in pixels
    line = np.clip(1.3 - pixels, 0, 1)[..., None] * 0.28
    return (colour * light * 0.86) * (1 - line) + rgb("#0B0E13") * line


def fire_picture(burning, burnt):
    """The fire on the terrain. Values from 0 to 1 per cell, so it also works for chances."""
    picture = terrain_picture()[::2, ::2]                                  # half size is enough here
    for share, colour in ((burnt, BURNT), (burning, FIRE)):
        a = big(share)[::2, ::2] * 0.94
        picture = picture * (1 - a) + rgb(colour) * a
    return jpeg(picture)


def heat_picture(values):
    """Values from 0 (dark) to 1 (bright). Cells without a value stay empty."""
    steps = np.linspace(0, 1, len(HEAT))
    colours = np.stack([np.interp(np.nan_to_num(values), steps, [rgb(c)[k] for c in HEAT]) for k in range(3)], axis=-1)
    colours[np.isnan(values)] = rgb(EMPTY)
    return jpeg(colours.repeat(ZOOM // 2, 0).repeat(ZOOM // 2, 1))


# ---------------------------------------------------------------- html
def legend(*items):
    return "<div class='legend'>" + "".join(f"<span><i style='background:{c}'></i>{t}</span>" for c, t in items) + "</div>"


def bars(rows, top=1.0):
    """Horizontal bars. rows: [(name, value, text, colour)]"""
    return "<div class='bars'>" + "".join(
        f"<div><span>{name}</span><i><u style='width:{100 * value / top:.1f}%;background:{colour}'></u></i><b>{text}</b></div>"
        for name, value, text, colour in rows) + "</div>"


def md_tables(path):
    """Every table of a markdown file as a DataFrame of text (bold marks removed)."""
    tables, block = [], []
    for line in [*Path(path).read_text(encoding="utf-8").splitlines(), ""]:
        if line.startswith("|"):
            block.append([c.strip().replace("**", "") for c in line.strip().strip("|").split("|")])
        elif block:
            tables.append(pd.DataFrame(block[2:], columns=block[0]))
            block = []
    return tables
