"""The tab "You Command": the user gives every crew an order and the real simulator plays it.
The simulator is not changed. Same fire + same orders = same result, so we simply play the fire again from
the start with all orders given so far."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from data.load_data import load_official
from experiments.compare import wind_schedule
from sim import agents
from sim.engine import BURNING, BURNT, N, SUPPRESSED, UNBURNT
from ui import charts

PLAN, NEAREST, STAY = "Follow our plan", "Attack the nearest flames", "Stay here"
SIDES = {"Firebreak in the north": (-1, 0), "Firebreak in the east": (0, 1),
         "Firebreak in the south": (1, 0), "Firebreak in the west": (0, -1)}
ORDERS = [PLAN, NEAREST, *SIDES, STAY]


def firebreak_cell(state, unit, side):
    """A cell 3 to 5 cells from the flames on the wished side: the closest one that is safe and not taken."""
    fire, ground = state["fire"], state["terrain"]
    old = unit["target"]
    if unit.get("side") == side and old and fire[old] == UNBURNT:
        return old                                                      # keep walking to the same place
    burning = np.argwhere(fire == BURNING)
    if len(burning) == 0:
        return None
    rows, cols = np.mgrid[0:N, 0:N]
    gap = np.min([np.maximum(abs(rows - r), abs(cols - c)) for r, c in burning], axis=0)
    south, east = rows - burning[:, 0].mean(), cols - burning[:, 1].mean()
    on_side = south * side[0] + east * side[1] >= 0.7 * np.hypot(south, east)          # within 45 degrees
    good = (on_side & (gap >= 3) & (gap <= 5) & (fire == UNBURNT) & ground["burnable"]
            & (ground["slope"] <= agents.MAX_SLOPE_DEG) & ~agents.danger_mask(state))
    for other in state["units"]:                                        # crews do not cut the same cells
        if other is not unit and other["target"]:
            r, c = other["target"]
            good &= np.maximum(abs(rows - r), abs(cols - c)) >= 3
    walk = np.where(good, np.hypot(rows - unit["y"], cols - unit["x"]), np.inf)
    return tuple(int(v) for v in np.unravel_index(walk.argmin(), walk.shape)) if good.any() else None


class Commander:
    """orders: ((step, (order of crew 1, order of crew 2, ...)), ...): valid from that step on."""
    def __init__(self, orders):
        self.orders, self.now = dict(orders), None

    def look(self, state):
        """The simulator calls this at the start of every step: new orders make a crew drop its old target."""
        new = self.orders.get(state["t"], self.now)
        for unit, before, after in zip(state["units"], self.now or new, new):
            if before != after:
                unit["target"], unit["path"] = None, []
        self.now = new
        return state

    def target(self, state, unit):
        order = self.now[[u["id"] for u in state["units"]].index(unit["id"])]
        if order == PLAN:
            return agents.hybrid_target(state, unit)
        unit["hybrid"] = unit["firebreak"] = order in SIDES             # True = walk onto the cell, around danger
        if order in SIDES:
            # the simulator's log looks up the forecast; old and empty here, so our planner still makes its own
            state.setdefault("plan", {"t": -99, "wind": None, "arrival": np.zeros((N, N)), "targets": {}})
            goal, unit["side"] = firebreak_cell(state, unit, SIDES[order]), SIDES[order]
            return goal
        return agents.baseline_target(state, unit) if order == NEAREST else None


def play(seed, wind, orders, steps):
    """The fire after `steps` steps of 10 minutes. wind: "A" official, "B" turns north."""
    boss = Commander(orders)
    return agents.run_scenario(seed, boss.target, None, wind_schedule(wind), steps, "official", spread_mode="ml",
                               observer=boss, hybrid=agents.HYBRID_RULE[1])["state"]


def picture(state):
    """The fire map with firebreaks in blue and the crews as numbers."""
    fire = state["fire"]
    view = charts.terrain_picture()
    for kind, colour in ((BURNT, charts.BURNT), (BURNING, charts.FIRE), (SUPPRESSED, "#3B82F6")):
        a = charts.big(fire == kind) * 0.94
        view = view * (1 - a) + charts.rgb(colour) * a
    image = Image.fromarray(np.clip(view, 0, 255).astype(np.uint8))
    draw, font = ImageDraw.Draw(image), ImageFont.load_default(22)
    places = {}
    for i, unit in enumerate(state["units"]):                           # crews in one cell stand side by side
        k = places[unit["y"], unit["x"]] = places.get((unit["y"], unit["x"]), -1) + 1
        x, y = unit["x"] * charts.ZOOM + 8 + 34 * k, unit["y"] * charts.ZOOM + 8
        draw.ellipse((x - 17, y - 17, x + 17, y + 17), fill="#0B0E13", outline="#FFFFFF", width=3)
        draw.text((x, y), str(i + 1), fill="#FFFFFF", font=font, anchor="mm")
    return charts.jpeg(np.asarray(image))


def crews():
    """What each crew can do, from the official resources file."""
    return [f"{u['speed_m_min']:.0f} m/min, rests {u['cooldown_steps'] * 10} min" for u in load_official()["units"]]
