"""FIRELINE. Works offline. Run from the repo root (fireline folder):
    venv\\Scripts\\python.exe -m streamlit run app.py

Everything slow was recorded before (scripts/precompute_replays.py -> data/replays/). The first three tabs are played by
the browser itself (ui/player.html), so Python does nothing while a fire is running. All results are read from docs/results/.
"""
import base64
import re
from html import escape
from pathlib import Path

import numpy as np
import streamlit as st
import streamlit.components.v1 as components

from blackout.packets import CHECKPOINTS
from data import load_data
from sim.engine import BURNING
from ui import charts, player, screens
from ui.charts import BASELINE, BURNT, EMPTY, FIRE, FOREST, HEAT, HYBRID, ROCK

st.set_page_config(page_title="FIRELINE", layout="wide")

ROOT = Path(__file__).resolve().parent
REPLAYS, RESULTS, SCREENSHOTS = ROOT / "data" / "replays", ROOT / "docs" / "results", ROOT / "docs" / "screenshots"
SEEDS = [200, 201, 202]
WINDS = ["A: official weather", "B: official + shift to north at step 20"]       # as in experiments/compare.py
QUESTIONS = {"burning_now": "What burns now?", "affected_now": "What has burned so far?",
             "new_affected_3": "Where will it burn in 30 min?", "new_affected_6": "Where will it burn in 60 min?"}


# ---------------------------------------------------------------- loading (cached)
@st.cache_data(show_spinner=False)
def get_fires():
    """All 12 recorded fires, packed small for the browser."""
    return player.pack_all(REPLAYS, SEEDS)


@st.cache_data(show_spinner=False)
def get_blackout(scenario, cutoff):
    return screens.blackout(scenario, cutoff)


@st.cache_data(show_spinner=False)
def get_tables(name):
    return charts.md_tables(RESULTS / name)


@st.cache_data(show_spinner=False)
def get_image(path):
    kind = "jpeg" if path.suffix == ".jpg" else "png"
    return f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode()


def number(cell, part=0):
    """'1495 ± 577' -> 1495 (part 0) or 577 (part 1)"""
    return float(cell.split("±")[part])


def html(text):
    st.markdown(text, unsafe_allow_html=True)


def what(text):
    html(f"<p class='what'><b>What this shows:</b> {text}</p>")


def cards(items, columns):
    """items: [(label, big value, small text)]"""
    html(f"<div class='cards' style='--n:{columns}'>" + "".join(
        f"<div class='card'><small>{a}</small><strong>{b}</strong><em>{c}</em></div>" for a, b, c in items) + "</div>")


def play(mode):
    components.html(player.page(get_fires(), mode), height=640)          # the player sets its own height


# ---------------------------------------------------------------- tab 1 and 3: only the player
def mission_control():
    play("mission")


def terrain():
    play("hills")


# ---------------------------------------------------------------- tab 2
def strategy_race():
    play("race")
    table, less, both = get_tables("full_metrics.md")[:3]
    case = [{"3x3 only": "3x3 cells per job", "up to full capacity": "Full capacity per job"}[a] + ", "
            + {"A": "official wind", "B": "wind shift"}[w] for a, w in zip(less["Area rule"], less.Wind)]
    fires = less["Hybrid better"].astype(int) + less.Same.astype(int) + less["Baseline better"].astype(int)
    html(f"<h2>Not just this fire: {fires[0]} test fires</h2>")
    cards([(c, f"{r['Mean']} less", f"burned on average. Worst fires: {r['Worst 10%']} less.<br>Better in {r['Hybrid better']} "
            f"fires, worse in {r['Baseline better']}, same in {r['Same']}.") for c, (_, r) in zip(case, less.iterrows())], 4)

    html("<h2>Newest plan: crews side by side</h2>")
    new = get_tables("teamwork_results.md")[0]
    old, new = (new[new.Strategy == s].reset_index() for s in ("baseline", "teamwork"))
    cards([(c, f"{1 - number(n['Burned area (ha)']) / number(o['Burned area (ha)']):.0%} less",
            f"burned than nearest flames.<br>Contained: {n.Contained} fires (nearest flames: {o.Contained}).<br>"
            f"Walked: {n['Total distance (km)']} km (nearest flames: {o['Total distance (km)']} km).")
           for c, (_, n), (_, o) in zip(case, new.iterrows(), old.iterrows())], 4)
    st.caption("The same plan, but firebreaks may be 3 cells apart, not 6, so they join into one line. Chosen on 12 other fires, then "
               "run once on these 40. The maps above and the table below show the hybrid plan.")

    html("<h2>All numbers of the hybrid plan</h2>")
    top, rows = max(number(v) for v in table["Burned area (ha)"]), ""
    for i, (_, r) in enumerate(table.iterrows()):
        name, colour = ("Our plan (hybrid)", HYBRID) if r.Strategy == "hybrid" else ("Nearest flames (baseline)", BASELINE)
        mean = number(r["Burned area (ha)"])
        rows += (f"<tr class='{'first' if i % 2 == 0 else ''}'><td>{case[i // 2] if i % 2 == 0 else ''}</td>"
                 f"<td><i style='background:{colour}'></i>{name}</td>"
                 f"<td class='bar'><u style='width:{60 * mean / top:.0f}%;background:{colour}'></u>{mean:,.0f} ha</td>"
                 f"<td>{int(r['Worst 10% (ha)']):,} ha</td><td>{r.Contained}</td>"
                 f"<td>{number(r['Containment time (min)']) / 60:.1f} h</td><td>{number(r['Total distance (km)']):.0f} km</td></tr>")
    html("<table class='table'><tr><th>Test</th><th>Plan</th><th>Average burned area</th><th>Worst 10% burn more than</th>"
         f"<th>Fires contained</th><th>Time to contain</th><th>Walked by all crews</th></tr>{rows}</table>")
    further = [number(v.split(" (")[0].replace("+", "")) for v in both["Total distance (km)"]]
    st.caption(f"The honest part: the hybrid plan does not contain fires faster, and its crews walk {min(further):.0f} to "
               f"{max(further):.0f} km more. Time to contain counts contained fires only. The rules do not say if a crew "
               "treats only its 3x3 cells or up to its full capacity, so we tested both.")


# ---------------------------------------------------------------- tab 4
@st.cache_data(show_spinner="The fire is burning ...", max_entries=50)
def get_command(seed, wind, orders, step):
    """The map and the numbers after `step` steps with the user's orders."""
    from ui import command
    state = command.play(seed, WINDS[wind == "B"], orders, step)
    return command.picture(state), state["metrics"], int((state["fire"] == BURNING).sum())


@st.cache_data(show_spinner=False)
def get_recorded(plan, wind, seed):
    with np.load(REPLAYS / f"{plan}_{wind}_{seed}.npz") as f:
        return f["burned"], f["distance_km"]


def you_command():
    what("now you lead the six crews. Give each crew an order, let time pass, and try to burn less than our hybrid plan.")
    if not load_data.available():
        st.info("This tab runs the real simulator, and that needs the official data. The data is not public, so it works on our "
                "laptop but not in this online version. All other tabs work here.")
        return
    from ui import command
    c1, c2, _ = st.columns([1, 1, 2])
    seed = c1.selectbox("Fire", SEEDS, index=1, key="my_fire")
    wind = "B" if c2.selectbox("Wind", ["Official wind", "Turns north at hour 3:20"], key="my_wind") != "Official wind" else "A"
    game = st.session_state.setdefault("game", {})
    if game.get("fire") != (seed, wind):                 # another fire: start again
        game.clear()
        game |= {"fire": (seed, wind), "step": 0, "orders": ()}

    left, right = st.columns([0.78, 1])
    with right:
        html("<h3>Your orders</h3>")
        boxes = st.columns(2)
        order = tuple(boxes[i % 2].selectbox(f"Crew {i + 1}: {skill}", command.ORDERS, key=f"crew{i + 1}")
                      for i, skill in enumerate(command.crews()))
        buttons = st.columns(3)
        for button, name, steps in zip(buttons, ("Next 30 minutes", "Next 2 hours"), (3, 12)):
            if button.button(name, width="stretch", disabled=game["step"] >= 60):
                game["orders"] += ((game["step"], order),)
                game["step"] = min(60, game["step"] + steps)
                st.rerun()
        if buttons[2].button("Start again", width="stretch"):
            game.clear()
            st.rerun()
        step = game["step"]
        picture, now, burning = get_command(seed, wind, game["orders"] or ((0, order),), step)
        plan, nearest = (get_recorded(p, wind, seed) for p in ("hybrid", "baseline"))
        cards([(f"You, hour {step // 6}:{step % 6}0", f"{now['burned_cells']:,} ha",
                (f"{burning} cells burning" if burning else "Fire is out") + f"<br>{now['distance_m'] / 1000:.0f} km walked"),
               *((name, f"{ha[step]:,} ha", f"at this hour<br>{km[step]:.0f} km walked")
                 for name, (ha, km) in (("Our plan (hybrid)", plan), ("Nearest flames", nearest)))], 3)
        st.caption("A crew walks, treats its 3x3 cells and then rests. New orders count from the next step. All three face the same fire.")
    with left:
        html(f"<img class='shot' src='{picture}' alt='The fire with your orders'>"
             + charts.legend((FIRE, "Fire now"), (BURNT, "Burnt"), ("#3B82F6", "Firebreak"), (FOREST, "Forest, grass"), (ROCK, "Rock")))


# ---------------------------------------------------------------- tab 5
def blackout():
    what("finding a hidden fire when the sensors are late, noisy and contradict each other. We simulate many possible fires "
         "and trust the ones that match the readings.")
    c1, c2 = st.columns([1, 1.6])
    scenario = c1.segmented_control("Official fire", screens.SCENARIOS, default="CAL01", key="scenario",
                                    required=True, label_visibility="collapsed")
    cutoff = c2.segmented_control("Moment", CHECKPOINTS, default=CHECKPOINTS[-1], key="checkpoint", required=True,
                                  format_func=lambda c: f"Hour {c // 6}:{c % 6}0", label_visibility="collapsed")
    pictures, n = get_blackout(scenario, cutoff)
    tables = get_tables("blackout_results.md")[:len(QUESTIONS)]
    one_run = ""
    if scenario == "CAL01":                              # show the published numbers: averages of several runs
        n["now"], n["touched"] = (float(t.set_index("Checkpoint")["Expected by filter"][str(cutoff)]) for t in tables[:2])
        one_run = " Average of 5 runs; the map shows one."
    colours = charts.legend((FIRE, "Fire now"), (BURNT, "Burnt"), (FOREST, "Forest, grass"), (ROCK, "Rock"))
    if "truth" in pictures:
        right = (f"<img src='{pictures['truth']}' alt='The true fire'>{colours}"
                 f"<em>{n['true_now']:,} cells on fire, {n['true_touched']:,} burning or burnt.</em>")
    else:
        right = (f"<div class='unknown'><p>{scenario} is a blind fire: only the organisers know the answer.<br><br>"
                 "Our predictions are in docs/results/blackout_predictions.csv.</p></div>")
    html("<div class='cards' style='--n:3'>"
         f"<div class='card'><h3>What sensors saw</h3><img src='{pictures['sensors']}' alt='Latest sensor readings'>"
         f"{charts.legend((HEAT[-1], 'Hot reading'), (HEAT[0], 'Cold reading'), (EMPTY, 'Never measured'))}"
         f"<em>Latest of {n['readings']:,} readings that had arrived. Later ones are never used.</em></div>"
         f"<div class='card'><h3>What we estimate</h3><img src='{pictures['estimate']}' alt='Our estimate'>{colours}"
         f"<em>About {n['now']:,.0f} cells on fire, {n['touched']:,.0f} burning or burnt.{one_run} Mixed colours = not sure.</em></div>"
         f"<div class='card'><h3>Truth</h3>{right}</div></div>")

    scores = [{k: number(t.iloc[-1][f"{k}: AUC"]) for k in ("filter", "engine only", "naive")} for t in tables]
    html(f"<h2>We tell a burning place from a safe one {scores[0]['filter']:.0%} of the time. "
         f"The latest reading alone: {scores[0]['naive']:.0%}.</h2>")
    names = {"filter": ("Our method", HYBRID), "engine only": ("Simulation, no sensors", BASELINE), "naive": ("Latest reading only", BASELINE)}
    html("<div class='cards' style='--n:4'>" + "".join(
        f"<div class='card'><small>{q}</small>" + charts.bars([(names[k][0], s[k], f"{s[k]:.0%}", names[k][1]) for k in names])
        + "</div>" for q, s in zip(QUESTIONS.values(), scores)) + "</div>")
    st.caption("How often we rank a place where it is true above a place where it is not (the AUC score). 50% = guessing, "
               "100% = perfect. Average of the moments of CAL01. We also learned the sensor errors on CAL01, so the blind fires may score lower.")


# ---------------------------------------------------------------- tab 6
CLEANING = {"duplicate cell_ids": "Map cells listed twice", "fuel_density = -999": "Fake fuel values (-999)",
            "elevation in feet": "Heights in feet, not metres", "wind speed in km/h": "Wind in km/h, not m/s",
            "direction is 'wind from'": "Wind direction converted to 'blowing towards'", "exact duplicate rows": "Copied fire records"}
INPUTS = {"fuel_density": "Fuel", "wind_toward_target_ms": "Wind", "slope_deg": "Slope", "moisture": "Moisture",
          "distance_m": "Distance"}
ADAPTION = {"adaption_heatmap": "Fire spreads most where a steep uphill meets strong wind.",
            "adaption_importance": "Wind and fuel matter most, as in our own model.",
            "adaption_predicted": "Its chances are useful, but no model is always right.",
            "adaption_data_view": "Our fire history, uploaded to Adaption.", "adaption_measure": "The Measure tab with its suggested charts."}


def data_and_model():
    what("how we repaired the official data, how well our model learned how fire spreads, and an independent check.")
    html("<h2>Data cleaning: before and after</h2>")
    quality = get_tables("data_quality_report.md")[0].set_index("Issue")
    count = lambda text: f"{int(text.split()[0]):,}"
    items = [(name, f"{count(quality.Before[k])} → {count(quality.After[k])}",
              f"{quality.Before[k].split()[1]}: {escape(quality['What we did'][k])}") for k, name in CLEANING.items()]
    k = "direction is 'wind from'"                       # not an error in the data: a conversion of every row
    items[list(CLEANING).index(k)] = (CLEANING[k], f"{count(quality.Before[k])} rows", "The files say where the wind comes from. "
                                      f"Our engine needs where it blows to, so we {escape(quality['What we did'][k])}.")
    cards(items, 3)

    text = (RESULTS / "ml_results.md").read_text(encoding="utf-8")
    rows, fires = re.search(r"(\d+) official transitions from (\d+) fires", text).groups()
    models = get_tables("ml_results.md")[0]
    best = models[models.Probabilities.isin(["Platt", "not trained"])]
    saved = re.search(r"Saved model: (.+?) with", text)[1]
    formula = "Hand formula"
    auc = {r.Model: number(r.AUC) for _, r in best.iterrows()}
    weights = get_tables("importance_comparison.md")[0].set_index("Model").loc[saved]
    weights = {name: number(weights[k]) for k, name in INPUTS.items()}
    html(f"<h2>Learned model beats the hand-written formula</h2><div class='cards' style='--n:2'><div class='card'><small>Score on fires the "
         "model has never seen</small>" + charts.bars([(m, v, f"{v:.1%}", BASELINE if m == formula else HYBRID) for m, v in auc.items()])
         + f"<em>50% = guessing, 100% = perfect (AUC). Learned from {int(rows):,} records of {fires} fires. "
         f"The simulator uses {saved.lower()}: its chances are the most truthful.</em></div>"
         "<div class='card'><small>What drives the fire</small>"
         + charts.bars([(k, v, f"{100 * v:.1f} points", HYBRID) for k, v in weights.items()], max(weights.values()))
         + "<em>Score the model loses when it may not use this input. Fuel and wind are nearly tied.</em></div></div>")

    html("<h2>Independent check with Adaption AI</h2><div class='cards' style='--n:3'>" + "".join(
        f"<div class='card'><img class='shot' "
        f"src='{get_image(SCREENSHOTS / f'{k}.png')}' alt='{t}'><em>{t}</em></div>" for k, t in ADAPTION.items())
         + "<div class='card'><small>Why we trust this check</small><em>Adaption looked at the same official fire history on "
         "its own, without our rules or our code. It found the same pattern that drives our simulator. The full story is "
         "in docs/adaption_usage.md.</em></div></div>")
    with st.expander("All cleaning steps and model scores"):
        st.dataframe(quality.reset_index()[["Table", "Issue", "Before", "After", "What we did", "Why"]], hide_index=True, width="stretch")
        st.dataframe(models, hide_index=True, width="stretch")


# ---------------------------------------------------------------- page
TABS = {"Mission Control": mission_control, "Strategy Race": strategy_race, "3D Terrain": terrain, "You Command": you_command,
        "Blackout": blackout, "Data & Model": data_and_model}

note = "works offline" if load_data.available() else "showing precomputed results"
html(f"<style>{(ROOT / 'ui' / 'style.css').read_text(encoding='utf-8')}</style>"
     f"<div class='brand'><b>FIRELINE</b><span>Team Zero Downtime · {note}</span></div>")
for tab, draw in zip(st.tabs(list(TABS), key="tab", on_change="rerun"), TABS.values()):
    if tab.open:                                        # only the open tab is drawn
        with tab:
            draw()
