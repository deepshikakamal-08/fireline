"""FIRELINE - Mission Control. Works offline. Run from the repo root (fireline folder):
    venv\\Scripts\\python.exe -m streamlit run app.py

Everything slow was recorded before (scripts/precompute_replays.py -> data/replays/). The app only loads and draws.
"""
import html as text_html
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from data import load_data

st.set_page_config(page_title="FIRELINE – Mission Control", page_icon="🔥", layout="wide")
if not load_data.available():
    st.error("The official data is missing. Unzip it into data/official/ and start the app again.")
    st.stop()

from blackout.packets import CHECKPOINTS, arrived, thermal, truth
from ui import charts
from ui.charts import ACCENT, BURNING, BURNT, LATER, NEUTRAL, SOON, SUPPRESSED

ROOT = Path(__file__).resolve().parent
REPLAYS, RESULTS, SCREENSHOTS = ROOT / "data" / "replays", ROOT / "docs" / "results", ROOT / "docs" / "screenshots"
SEEDS, LAST = [200, 201, 202], 60
STATUS = ["idle", "moving", "treating fire", "resting"]             # same order as in precompute_replays.py
TARGETS = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
UNITS = [u["id"] for u in load_data.load_official()["units"]]
SPEEDS = {"1x": (1.0, 1), "2x": (0.5, 1), "4x": (0.5, 2), "8x": (0.5, 4)}      # seconds per picture, steps per picture
NO_BUTTONS = {"displayModeBar": False}
s = st.session_state


# ---------------------------------------------------------------- loading (cached)
@st.cache_resource
def get_run(strategy, shifted, seed):
    with np.load(REPLAYS / f"{strategy.lower()}_{'B' if shifted else 'A'}_{seed}.npz") as f:
        run = dict(f)
    run["log"] = json.loads(str(run["log"]))
    return run


@st.cache_resource(max_entries=250)
def get_map(strategy, shifted, seed, t, forecast, height):
    return charts.fire_map(get_run(strategy, shifted, seed), t, UNITS, height, forecast, STATUS)


@st.cache_resource(max_entries=40)
def get_3d(strategy, shifted, seed, t, stretch):
    return charts.terrain_3d(get_run(strategy, shifted, seed)["fire"][t], stretch)


@st.cache_data
def get_blackout(scenario, cutoff):
    """The filter's four maps, and the latest heat reading per cell that had arrived (empty = none)."""
    with np.load(REPLAYS / "blackout.npz") as f:
        maps = dict(zip(TARGETS, f[f"{scenario}_{cutoff}"].astype(float)))
    d = arrived(thermal(scenario), cutoff).sort_values(["event_step", "available_step"], kind="stable")
    last = d.drop_duplicates("cell_id", keep="last")
    heat = np.full((64, 64), np.nan)
    heat[last.row, last.col] = last.heat
    return maps, heat, len(d)


@st.cache_data
def get_tables(path):
    return charts.md_tables(path)


def number(cell, part=0):
    """'1495 ± 577' -> 1495 (part 0) or 577 (part 1)"""
    return float(cell.split("±")[part])


def html(text):
    st.markdown(text, unsafe_allow_html=True)


def title(text):
    html(f"<div class='title'>{text}</div>")


def plot(fig, key):
    st.plotly_chart(fig, key=key, theme=None, config=NO_BUTTONS)


def current(strategy=None):
    return get_run(strategy or s.strategy, s.shifted, s.seed)


# ---------------------------------------------------------------- clock and top bar
def tick():
    """While playing, the page redraws itself on a timer. Move the clock on, but not on every click."""
    seconds, steps = SPEEDS[s.speed]
    if s.playing and time.time() - s.last_tick > 0.7 * seconds:
        s.step, s.last_tick = min(LAST, s.step + steps), time.time()


def kpi_bar():
    run, t = current(), s.step
    fire, end = run["fire"][t], int(run["contained_step"])
    busy, burning = int((run["status"][t] > 0).sum()), int((fire == 1).sum())
    if 0 < end <= t:
        state, note = f"✔ {end * 10} min", "contained"
    elif t == LAST:
        state, note = "✖ None", "not contained in 10 h"
    else:
        state, note = "▲ Active", f"{burning} cell{'s' * (burning != 1)} burning"
    km, treated = run["distance_km"][t], int(run["deployments"][t])
    per_treatment = f"{km / treated:.1f} km per deployment" if treated else "no deployment yet"
    items = [("Burned area", f"{run['burned'][t]:,} ha", s.strategy), ("Active units", f"{busy} / {len(UNITS)}", ""),
             ("Cells suppressed", int((fire == 3).sum()), ""), ("Distance walked", f"{km:.1f} km", per_treatment),
             ("Clock", f"T+{t * 10} min", ""), ("Containment time", state, note)]
    html("<div class='kpis'>" + "".join(
        f"<div class='kpi{' main' if i == 0 else ''}'><small>{a}</small><strong>{b}</strong><em>{c}</em></div>"
        for i, (a, b, c) in enumerate(items)) + "</div>")


def restart():
    s.step, s.playing = 0, False


def play():
    s.step = 0 if s.step == LAST and not s.playing else s.step
    s.playing, s.last_tick = not s.playing, time.time()


def controls(pick_strategy=True):
    c = st.columns([1.1, 1.5, 1.3, 1, 0.8, 0.9, 1.5, 3], vertical_alignment="bottom")
    c[0].selectbox("Fire (seed)", SEEDS, key="seed", on_change=restart)
    if pick_strategy:
        c[1].selectbox("Strategy", ["Hybrid", "Baseline"], key="strategy")
    c[2].toggle("Wind shift", key="shifted", on_change=restart, help="Official weather, but from T+200 min on the "
                "wind blows to the north.")
    c[3].button("⏸ Pause" if s.playing else "▶ Play", key="play", type="primary", width="stretch", on_click=play)
    c[4].button("Step", key="one_step", width="stretch", disabled=s.playing or s.step == LAST,
                on_click=lambda: s.update(step=min(LAST, s.step + 1)))
    c[5].button("Restart", key="again", width="stretch", on_click=restart)
    c[6].select_slider("Speed", list(SPEEDS), key="speed")
    c[7].slider("Time step (10 min each)", 0, LAST, key="step")


# ---------------------------------------------------------------- tab 1
def mission_control():
    controls()
    run, t = current(), s.step
    left, right = st.columns([1.75, 1])
    with left:
        title("Situation map")
        plot(get_map(s.strategy, s.shifted, s.seed, t, True, 620), "mission_map")
        html(charts.legend((BURNING, "burning"), (BURNT, "burnt"), (SUPPRESSED, "suppressed"), ("#4f6a4a", "forest, grass"),
                           ("#7d838a", "rock"), (SOON, "may burn within 30 min (line)"),
                           (LATER, "within 60 min (dotted)")))
        html(charts.legend(*[(charts.RING[k], f"unit {k}") for k in ("moving", "treating fire", "resting", "idle")])
             .replace("<div class='legend'>", "<div class='legend'>Frame colour: &nbsp;"))
    with right:
        title("Decision log")
        lines = "".join(
            f"<div class='{e['kind']}{' now' if e['t'] == t else ''}'><b>T+{e['t'] * 10} min · {e['unit']}</b> → "
            f"{text_html.escape(e['text'])}</div>" for e in reversed([e for e in run["log"] if e["t"] <= t]))
        html(f"<div class='log'>{lines}</div>")
        html(f"<div class='legend' style='margin-top:8px'>Wind now: {run['wind_speed'][t]:.0f} km/h towards the "
             f"{charts.compass(run['wind_dir'][t])}</div>")
    st.caption("Recorded from our real simulator: ML fire engine, official terrain, weather and 6 official units; a unit "
               "treats its 3x3 area. Lines on the map = 20%, 50% and 80% chance (200 simulated futures). "
               "1 cell = 100 m x 100 m = 1 ha. North is up.")


# ---------------------------------------------------------------- tab 2
def strategy_race():
    controls(pick_strategy=False)
    t, runs = s.step, {"Baseline": (current("Baseline"), NEUTRAL), "Hybrid": (current("Hybrid"), ACCENT)}
    c1, c2, c3 = st.columns([1, 1, 0.55])
    for col, (name, (run, colour)) in zip((c1, c2), runs.items()):
        with col:
            end = int(run["contained_step"])
            title(f"{name} · {run['burned'][t]:,} ha" + (f" · contained at T+{end * 10} min" if 0 < end <= t else "")
                  + f" · {run['distance_km'][t]:.0f} km walked")
            plot(get_map(name, s.shifted, s.seed, t, False, 430), f"race_{name}")
    base, ours = (r["burned"] for r, _ in runs.values())
    with c3:
        def compare(when, now):
            less = 1 - ours[now] / base[now]
            title(when)
            html(f"<div class='big'>{abs(less):.0%} {'less' if less >= 0 else 'more'}</div>"
                 f"<div class='legend'>burned by the hybrid<br>{ours[now]:,} ha instead of {base[now]:,} ha</div><br>")
        compare(f"At T+{t * 10} min", t)
        compare("Final, after 10 hours", LAST)
        html(charts.legend((BURNING, "burning"), (BURNT, "burnt"), (SUPPRESSED, "suppressed")))
    title("Burned area over time")
    plot(charts.race_lines(runs, t, s.shifted), "race_lines")

    st.subheader("Not just this fire: 40 test fires")
    table = get_tables(RESULTS / "hybrid_results.md")[0]
    table = table[table.Strategy.isin(["baseline", "hybrid"])]
    cases = (table["Area rule"].map({"3x3 only": "3x3 area", "up to full capacity": "Full capacity"}) + ", "
             + table.Wind.map({"A": "official wind", "B": "wind shift"})).unique()
    parts = {n.capitalize(): (table[table.Strategy == n], c) for n, c in (("baseline", NEUTRAL), ("hybrid", ACCENT))}
    c1, c2 = st.columns(2)
    with c1:
        title("Burned area, mean ± std (lower is better)")
        plot(charts.bars(cases, {n: ([number(v) for v in d["Burned (ha)"]], [number(v, 1) for v in d["Burned (ha)"]], c)
                                 for n, (d, c) in parts.items()}, "Burned area (ha)"), "burned_40")
    with c2:
        title("Fires contained within 10 hours (higher is better)")
        plot(charts.bars(cases, {n: ([int(v.split("(")[1].rstrip("%)")) / 100 for v in d.Contained], None, c)
                                 for n, (d, c) in parts.items()}, "Share of fires", percent=True), "contained_40")
    title("All official criteria, mean ± std")
    st.dataframe(get_tables(RESULTS / "official_metrics.md")[0], hide_index=True, width="stretch")
    st.caption("The hybrid burns less on average in all four cases, but not in every single fire. It does **not** contain "
               "fires faster, and its units walk further: about 10 km more with the 3x3 area. Containment time counts "
               "contained fires only. Its switching point (15 burning cells) was chosen on other fires. The rules do not say "
               "whether a unit treats only its 3x3 area or up to its full capacity, so we tested both.")


# ---------------------------------------------------------------- tab 3
def terrain():
    controls()
    stretch = st.columns([1, 3])[0].select_slider("Height shown", [1, 2, 3, 4], value=2, format_func=lambda v: f"{v}x")
    plot(get_3d(s.strategy, s.shifted, s.seed, s.step, stretch), "terrain_3d")
    html(charts.legend((BURNING, "burning"), (BURNT, "burnt"), (SUPPRESSED, "suppressed"),
                       ("#2f4a35", "low ground"), ("#a9b184", "high ground")))
    st.caption("Drag to turn, scroll to zoom. The view stays when the clock moves. Official elevation data, cleaned: "
               "1,482 to 2,343 m.")


# ---------------------------------------------------------------- tab 4
def blackout():
    st.write("The true fire is hidden. Sensors are late, noisy and contradict each other. A **particle filter** keeps 200 "
             "possible fires and trusts the ones that match the readings.")
    c1, c2 = st.columns(2)
    scenario = c1.segmented_control("Scenario", ["CAL01", "BLIND01", "BLIND02"], default="CAL01", key="scenario",
                                    required=True)
    cutoff = c2.segmented_control("Checkpoint", CHECKPOINTS, default=66, key="checkpoint", required=True,
                                  format_func=lambda c: f"step {c} · T+{c * 10} min")
    maps, heat, n = get_blackout(scenario, cutoff)
    answer = truth()[cutoff] if scenario == "CAL01" else None
    colours = charts.legend((BURNING, "burning"), (BURNT, "burnt"), ("#4f6a4a", "unburnt"))

    c1, c2, c3 = st.columns(3)
    with c1:
        title("1 · Raw sensor readings")
        plot(charts.chance_map(heat, percent=False), "raw")
        st.caption(f"Latest reading of each cell; empty = never seen. {n:,} usable readings had arrived. "
                   "Later ones are never used.")
    with c2:
        title("2 · Particle filter reconstruction")
        now, touched = maps["burning_now"], maps["affected_now"]
        burnt = np.clip((touched - now) / np.maximum(1 - now, 1e-6), 0, 1)
        plot(charts.map_figure(charts.fire_picture(now, burnt), 400), "belief")
        html(colours)
        st.caption(f"Mixed colours = not sure. Expected: {now.sum():.0f} cells burning, {touched.sum():,.0f} affected.")
    with c3:
        title("3 · Truth")
        if answer:
            on, all_ = answer["burning_now"], answer["affected_now"]
            plot(charts.map_figure(charts.fire_picture(on, all_ - on), 400), "truth")
            html(colours)
            st.caption(f"{on.sum()} cells burning, {all_.sum():,} affected.")
        else:
            st.info(f"{scenario} is a blind fire: only the organisers know the answer. Our predictions are in "
                    "docs/results/blackout_predictions.csv.")

    c1, c2 = st.columns(2)
    for col, minutes, key in ((c1, 30, "new_affected_3"), (c2, 60, "new_affected_6")):
        with col:
            title(f"New spread within {minutes} minutes")
            plot(charts.chance_map(maps[key]), key)
            st.caption(f"Expected: {maps[key].sum():.0f} newly affected cells."
                       + (f" In truth: {answer[key].sum()}." if answer else ""))

    st.subheader("How good is it? AUC on CAL01")
    names = {"burning_now": "Burning now", "affected_now": "Affected now", "new_affected_3": "New spread, 30 min",
             "new_affected_6": "New spread, 60 min"}
    methods = {"naive: AUC": "Naive baseline (latest reading)", "engine only: AUC": "Fire engine only",
               "filter: AUC": "Particle filter"}
    tables = get_tables(RESULTS / "blackout_results.md")[:4]
    st.dataframe(pd.DataFrame([{"Question": q, **{m: t.iloc[-1][c] for c, m in methods.items()}}
                               for q, t in zip(names.values(), tables)]), hide_index=True, width="stretch")
    st.caption("Average of the 5 checkpoints. 0.5 = guessing, 1 = perfect. Burn time and sensor reliability were learned on "
               "CAL01, so the blind fires may score lower.")
    with st.expander("AUC at each checkpoint"):
        st.dataframe(pd.concat([t.iloc[:-1][["Checkpoint", *methods]].rename(columns=methods).assign(Question=q)
                                for q, t in zip(names.values(), tables)])[["Question", "Checkpoint", *methods.values()]],
                     hide_index=True, width="stretch")


# ---------------------------------------------------------------- tab 5
def data_and_model():
    st.subheader("Data quality: before and after cleaning")
    quality = get_tables(RESULTS / "data_quality_report.md")[0]
    main = ["duplicate cell_ids", "fuel_density = -999", "elevation in feet", "wind speed in km/h",
            "direction is 'wind from'", "exact duplicate rows"]
    columns = ["Table", "Issue", "Before", "After", "What we did", "Why"]
    st.dataframe(quality[quality.Issue.isin(main)][columns], hide_index=True, width="stretch")
    with st.expander("All checks"):
        st.dataframe(quality[columns], hide_index=True, width="stretch")

    c1, c2 = st.columns(2)
    models = get_tables(RESULTS / "ml_results.md")[0]
    best = models[models.Probabilities.isin(["Platt", "not trained"])]
    with c1:
        st.subheader("Fire spread models")
        title("AUC on fires the model has not seen (0.5 = guessing)")
        plot(charts.bars(best.Model, {"AUC": ([number(v) for v in best.AUC], [number(v, 1) for v in best.AUC], NEUTRAL)},
                         "AUC"), "models")
        st.caption("In the simulator: **logistic regression with Platt calibration**. It has the most truthful chances "
                   "(lowest Brier score): when it says 30%, about 30% of such cells really ignite.")
    with c2:
        st.subheader("What drives the spread")
        title("AUC lost when one input is shuffled (our XGBoost)")
        row = get_tables(RESULTS / "importance_comparison.md")[0].set_index("Model").loc["XGBoost"].drop("Ranking")
        names = {"fuel_density": "Fuel", "wind_toward_target_ms": "Wind", "slope_deg": "Slope", "moisture": "Moisture",
                 "distance_m": "Distance"}
        plot(charts.bars(list(names.values()), {"AUC lost": ([number(row[k]) for k in names],
                                                             [number(row[k], 1) for k in names], NEUTRAL)},
                         "AUC lost"), "importance")
        st.caption("Fuel and wind are nearly tied. Adaption ranks wind first, fuel second, then the same order.")
    with st.expander("All models and scores"):
        st.dataframe(models, hide_index=True, width="stretch")
        st.caption("12,000 official transitions from 120 fires. 5 folds, split by fire: no fire is in both train and test.")

    st.subheader("Independent check with Adaption")
    st.write("Adaption analysed the same fire history (12,120 rows) on its own. It found that fire spreads most where "
             "**steep uphill meets strong wind** (up to 62%), which confirms our rules.")
    pictures = sorted((p for p in SCREENSHOTS.glob("adaption_*.png")),
                      key=lambda p: (p.stem in ("adaption_data_view", "adaption_measure"), p.stem))
    for i in range(0, len(pictures), 2):
        for col, p in zip(st.columns(2), pictures[i:i + 2]):
            col.image(str(p), caption=p.stem.replace("_", " ").capitalize(), width="stretch")
    with st.expander("How we used Adaption (full text)"):
        text = (ROOT / "docs" / "adaption_usage.md").read_text(encoding="utf-8").split("## Where the numbers")[0]
        # the pictures are already shown above, and local image links do not work inside the app
        lines = [x for x in text.splitlines() if not (x.startswith("![") or (x.startswith("*") and not x.startswith("**")))]
        st.markdown("\n".join(lines))


# ---------------------------------------------------------------- page
TABS = {"Mission Control": mission_control, "Strategy Race": strategy_race, "3D Terrain": terrain,
        "Blackout": blackout, "Data & Model": data_and_model}


def remember():
    """Set the defaults, and keep the choices while another tab is open (Streamlit forgets hidden ones)."""
    for name, value in DEFAULTS.items():
        s[name] = s.get(name, value)


def console(timer):
    remember()
    tick()
    kpi_bar()
    for tab, draw in zip(st.tabs(list(TABS), key="tab", on_change="rerun"), TABS.values()):
        if tab.open:                                    # only the open tab is drawn, so playback stays quick
            with tab:
                draw()
    wanted = SPEEDS[s.speed][0] if s.playing and s.step < LAST and s.tab in list(TABS)[:3] else None
    if s.step == LAST and s.playing:
        s.playing, wanted = False, None
    if wanted != timer:                                 # start, stop or change the timer
        st.rerun()


DEFAULTS = dict(seed=201, strategy="Hybrid", shifted=False, step=0, speed="2x", playing=False, last_tick=0.0,
                tab="Mission Control")
remember()
html(f"<style>{(ROOT / 'ui' / 'style.css').read_text(encoding='utf-8')}</style>"
     "<div class='brand'><b>FIRELINE</b><span>Mission Control</span>"
     "<i>Nilgiris forest fire response · Team Zero Downtime · offline</i></div>")
timer = SPEEDS[s.speed][0] if s.playing and s.step < LAST and s.tab in list(TABS)[:3] else None
st.fragment(console, run_every=timer)(timer)
