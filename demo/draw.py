"""Pictures for the app: 64x64 maps on shaded terrain, and small helpers to read our result files."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib import colormaps, font_manager
from PIL import Image, ImageDraw, ImageFont

from data.load_data import CELL_M, load_official

SCALE = 10                                          # pixels per cell
GREEN, RED, BLACK, BLUE, GREY = (62, 146, 74), (232, 35, 26), (22, 22, 22), (42, 111, 219), (150, 150, 150)
FONT = ImageFont.truetype(font_manager.findfont("DejaVu Sans:bold"), 13)
HEAT = colormaps["Oranges"]                         # heat and risk
SPREAD = colormaps["Purples"]                       # where the fire goes next (never mixed up with red)


@lru_cache(maxsize=1)
def _shade():
    """Light from the north-west: slopes facing it are bright, the others dark (0.75 to 1.1)."""
    gy, gx = np.gradient(load_official()["terrain"]["elevation"], CELL_M)
    light = np.clip(0.93 + 0.5 * (gx + gy), 0.75, 1.1)
    big = Image.fromarray(light.astype(np.float32)).resize((64 * SCALE, 64 * SCALE), Image.BICUBIC)
    return np.asarray(big)[..., None]


def _enlarge(rgb):
    """Colour every cell, then lay the terrain shading over it."""
    big = np.asarray(rgb, float).repeat(SCALE, axis=0).repeat(SCALE, axis=1)
    return Image.fromarray(np.clip(big * _shade(), 0, 255).astype(np.uint8))


def fire_map(fire, units=()):
    """Green unburnt, red burning, black burnt, blue suppressed, grey rock.
    units: [(label, row, col, busy)]. Yellow = busy, white = waiting."""
    rgb = np.array([GREEN, RED, BLACK, BLUE])[fire]
    rgb[~load_official()["terrain"]["burnable"]] = GREY
    img = _enlarge(rgb)
    pen = ImageDraw.Draw(img)
    for label, row, col, busy in units:
        x = np.clip(col * SCALE + SCALE // 2, 14, 64 * SCALE - 15)
        y = np.clip(row * SCALE + SCALE // 2, 14, 64 * SCALE - 15)
        pen.ellipse((x - 13, y - 13, x + 13, y + 13), fill="#ffd400" if busy else "white", outline="black", width=2)
        pen.text((x, y), label, fill="black", font=FONT, anchor="mm")
    return img


def chance_map(p, top=1.0, fire=None, unknown=None, colours=HEAT):
    """Light = low, dark = high. fire: also draw burning (red), burnt (black) and
    suppressed (blue) cells. unknown: cells without data, drawn grey."""
    rgb = colours(np.clip(p / top, 0, 1))[..., :3] * 255
    rgb[~load_official()["terrain"]["burnable"]] = GREY
    if fire is not None:
        for value, colour in ((1, RED), (2, BLACK), (3, BLUE)):
            rgb[fire == value] = colour
    if unknown is not None:
        rgb[unknown] = (205, 205, 205)
    return _enlarge(rgb)


def belief_map(p_burning, p_affected):
    """Same colours as the fire map, mixed by probability: half sure it burns = half red."""
    red, black = p_burning[..., None], np.maximum(0, p_affected - p_burning)[..., None]
    rgb = red * RED + black * np.array(BLACK) + (1 - red - black) * GREEN
    rgb[~load_official()["terrain"]["burnable"]] = GREY
    return _enlarge(rgb)


def legend(*items):
    """[(colour, text)] as one line of HTML."""
    def css(c):
        return c if isinstance(c, str) else f"rgb{tuple(c)}"
    return " &nbsp; ".join(f"<span style='display:inline-block;width:13px;height:13px;border:1px solid #777;"
                           f"background:{css(c)};vertical-align:-2px'></span> {t}" for c, t in items)


def scale_bar(low, high, colours=HEAT):
    steps = ",".join("rgb" + str(tuple(int(255 * v) for v in colours(k / 5)[:3])) for k in range(6))
    return (f"{low} <span style='display:inline-block;width:150px;height:12px;border:1px solid #777;"
            f"background:linear-gradient(90deg,{steps});vertical-align:-1px'></span> {high}")


def compass(degrees):
    return ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"][
        round(degrees / 45) % 8]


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
