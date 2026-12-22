"""Fireline: the demo app. Works offline. Run from the repo root (fireline folder):
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe -m streamlit run app.py

The demo fires and Blackout maps are loaded from demo/ (made by `python -m demo.replay`).
"""
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from data import load_data

st.set_page_config(page_title="Fireline", page_icon="🔥", layout="wide")
if not load_data.available():
    st.error("The official data is missing. Unzip it into data/official/ and start the app again.")
    st.stop()

from blackout.packets import CHECKPOINTS, arrived, thermal, truth
from demo import draw, replay
from demo.draw import BLACK, BLUE, GREEN, GREY, RED
from experiments.compare import WINDS

ROOT = Path(__file__).resolve().parent
RESULTS, SCREENSHOTS = ROOT / "docs" / "results", ROOT / "docs" / "screenshots"
WIND_NAMES = {"Official weather": WINDS[0], "Shift to north at step 20": WINDS[1]}
ENGINE = "ML fire engine, official terrain and weather, 6 official units"
ORANGE, SKY, AQUA = "#eb6834", "#2a78d6", "#1baf7a"
UNITS = load_data.load_official()["units"]


# ---------------------------------------------------------------- cached work
@st.cache_data(max_entries=30, show_spinner="Running the simulation (a few seconds)...")
def get_run(seed, strategy, wind, reach):
    return replay.load_run(seed, strategy, wind, reach)


@st.cache_data(max_entries=60, show_spinner="Forecasting...")
def get_forecast(seed, strategy, wind, reach, t):
    state = replay.state_at(get_run(seed, strategy, wind, reach), t, seed, wind)
    return replay.risk_map(state), *replay.forecast_maps(state)


@st.cache_data
def get_blackout(scenario, cutoff):
    """The filter's four maps, and the latest heat reading per cell that had arrived (NaN = none)."""
    with np.load(replay.BLACKOUT) as f:
        maps = dict(zip(replay.TARGETS, f[f"{scenario}_{cutoff}"]))
    d = arrived(thermal(scenario), cutoff).sort_values(["event_step", "available_step"], kind="stable")
    last = d.drop_duplicates("cell_id", keep="last")
    heat = np.full((64, 64), np.nan)
    heat[last.row, last.col] = last.heat
    return maps, heat, len(d)


@st.cache_data
def get_tables(name):
    return draw.md_tables(RESULTS / name)


def html(text):
    st.markdown(text, unsafe_allow_html=True)


def bars(data, y, title, colours, spread=None, axis_format="d"):
    """Grouped bars with the value on top; thin lines = ± one standard deviation."""
    base = alt.Chart(data).encode(
        x=alt.X("Case:N", title=None, axis=alt.Axis(labelAngle=0, labelLimit=220, labelOverlap=False), sort=None),
        xOffset=alt.XOffset("Strategy:N", sort=list(colours)))
    chart = base.mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        y=alt.Y(f"{y}:Q", title=title, axis=alt.Axis(format=axis_format)),
        color=alt.Color("Strategy:N", scale=alt.Scale(domain=list(colours), range=list(colours.values())),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["Case", "Strategy", alt.Tooltip(f"{y}:Q", format=axis_format)] + ([spread] if spread else []))
    text = base.mark_text(dy=-8, dx=0 if not spread else 16, color="#333").encode(
        y=f"{y}:Q", text=alt.Text(f"{y}:Q", format=axis_format))
    layers = [chart, text]
    if spread:
        lines = base.transform_calculate(low=f"max(0, datum['{y}'] - datum['{spread}'])",
                                         high=f"datum['{y}'] + datum['{spread}']")
        layers.insert(1, lines.mark_rule(color="#555").encode(y="low:Q", y2="high:Q"))
    st.altair_chart(alt.layer(*layers).properties(height=320), width="stretch")


# ---------------------------------------------------------------- tab 1
def restart():
    st.session_state.step, st.session_state.playing = 0, False


def live_simulation():
    c1, c2, c3, c4 = st.columns(4)
    strategy = c1.radio("Strategy", list(replay.STRATEGIES), index=1, horizontal=True, on_change=restart)
    wind = c2.radio("Wind", list(WIND_NAMES), horizontal=True, on_change=restart)
    area = c3.radio("Cells a unit may treat", list(replay.AREAS), horizontal=True, on_change=restart,
                    help="The rules do not say clearly if a unit treats only its 3x3 area or up to its full capacity.")
    pick = c4.selectbox("Fire (seed)", [*replay.DEMO_SEEDS, "Other seed"], on_change=restart,
                        help="The five listed fires are saved. Any other seed is simulated now (a few seconds).")
    seed = pick if pick != "Other seed" else int(
        c4.number_input("Seed number", 0, 99999, 300, on_change=restart))
    job = (seed, replay.STRATEGIES[strategy], WIND_NAMES[wind], replay.AREAS[area])
    run = get_run(*job)
    st.fragment(player, run_every=0.45 if st.session_state.playing else None)(run, WIND_NAMES[wind])
    st.caption(f"Engine: {ENGINE}. 1 cell = 100 m x 100 m = 1 ha, 1 step = 10 minutes. North is at the top.")
    return job, run, f"{strategy}, {wind.lower()}, {area.lower()}, seed {seed}"


def player(run, wind):
    """Only this part of the page redraws while the fire is playing."""
    s, last = st.session_state, len(run["fire"]) - 1
    s.step = min(s.step, last)
    if s.playing:
        if s.step < last:
            s.step += 1
        else:
            s.playing = False
            st.rerun()

    picture, side = st.columns(2)
    with side:
        b1, b2, b3 = st.columns(3)
        if b1.button("⏸ Pause" if s.playing else "▶ Play", type="primary", width="stretch", key="play"):
            if s.step == last:
                s.step = 0
            s.playing = not s.playing
            st.rerun()
        b2.button("⏭ Step", width="stretch", key="one_step", disabled=s.playing or s.step == last,
                  on_click=lambda: s.update(step=min(s.step + 1, last)))
        if b3.button("↺ Restart", width="stretch", key="again"):
            restart()
            st.rerun()
        st.slider("Step", 0, last, key="step")

        t = s.step
        fire, status = run["fire"][t], [replay.STATUS[k] for k in run["status"][t]]
        busy = [k in ("moving", "treating fire") for k in status]
        contained = run["contained_step"] == t
        m1, m2 = st.columns(2)
        m1.metric("Clock", f"T + {t * 10} min")
        m2.metric("Burned", f"{run['burned'][t]:,} ha")
        m3, m4 = st.columns(2)
        m3.metric("Burning now (cells)", int((fire == 1).sum()))
        m4.metric("Units busy", f"{sum(busy)} of {len(UNITS)}")
        if contained:
            st.success(f"Fire contained after {t * 10} minutes.")
        elif t == last:
            st.warning("10 hours are over and the fire is not contained.")
        field = replay.wind_at(wind, t)
        rad = np.radians(field["dir_deg"])
        towards = np.degrees(np.arctan2(np.sin(rad).mean(), np.cos(rad).mean())) % 360
        st.write(f"**Wind:** {field['speed_kmh'].mean():.0f} km/h towards the {draw.compass(towards)}")
        st.dataframe(pd.DataFrame({"Unit": [u["id"] for u in UNITS], "Status": status,
                                   "Capacity (cells)": [u["capacity"] for u in UNITS]}),
                     hide_index=True, width="stretch")
    with picture:
        units = [(u["id"], run["y"][t][i], run["x"][t][i], busy[i]) for i, u in enumerate(UNITS)]
        st.image(draw.fire_map(fire, units), width="stretch")
        html(draw.legend((GREEN, "unburnt"), (RED, "burning"), (BLACK, "burnt"), (BLUE, "suppressed"),
                         (GREY, "rock"), ("#ffd400", "busy unit"), ("white", "waiting unit")))


# ---------------------------------------------------------------- tab 2
def risk_and_forecast(job, run, name):
    st.write(f"Fire chosen in the first tab: **{name}**")
    last = len(run["fire"]) - 1
    t = st.slider("Look at step", 0, last, min(18, last), key=f"forecast_{job}")
    fire = run["fire"][t]
    risk, in30, in60 = get_forecast(*job, t)
    st.write(f"**T + {t * 10} min**, {(fire == 1).sum()} cells burning")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("Risk map")
        st.image(draw.chance_map(risk, top=0.6), width="stretch")
        html(draw.scale_bar("0%", "60% or more"))
        st.caption("ML model: chance that a cell catches fire within 10 minutes if one neighbour burns. "
                   "Depends on fuel, moisture, slope and the wind at this time.")
    for col, title, p in ((c2, "In 30 minutes", in30), (c3, "In 60 minutes", in60)):
        with col:
            st.subheader(title)
            st.image(draw.chance_map(p, fire=fire, colours=draw.SPREAD), width="stretch")
            html(draw.scale_bar("0%", "100%", draw.SPREAD))
            st.caption(f"Chance that the fire newly reaches a cell. About **{p.sum():.0f} ha** expected.")
    html(draw.legend((RED, "burning now"), (BLACK, "already burnt"), (BLUE, "suppressed"), (GREY, "rock")))
    st.caption("Forecast: 200 simulated futures with the ML fire engine (Monte Carlo). It assumes that the wind "
               "stays the same and that the units do nothing more.")


# ---------------------------------------------------------------- tab 3
def number(text):
    return float(str(text).split("±")[0])


def baseline_vs_hybrid():
    st.subheader("Main result: 40 new fires")
    st.write(f"**Engine: {ENGINE}.** The hybrid attacks a small fire directly and cuts firebreaks once more than "
             "15 cells burn.")
    table = get_tables("hybrid_results.md")[0]
    df = pd.DataFrame({
        "Case": table["Area rule"].map({"3x3 only": "3x3 only", "up to full capacity": "Full capacity"})
                + ", wind " + table["Wind"],
        "Strategy": table["Strategy"].str.capitalize(),
        "Burned (ha)": table["Burned (ha)"].map(number),
        "Std (ha)": table["Burned (ha)"].map(lambda s: float(s.split("±")[1])),
        "Contained": table["Contained"].map(lambda s: int(s.split("(")[1].rstrip("%)")) / 100)})
    df = df[df.Strategy.isin(["Baseline", "Hybrid"])]
    c1, c2 = st.columns(2)
    with c1:
        st.write("**Burned area** (mean, thin line = ± std): lower is better")
        bars(df, "Burned (ha)", "Burned area (ha)", {"Baseline": ORANGE, "Hybrid": SKY}, "Std (ha)")
    with c2:
        st.write("**Fires contained within 10 hours**: higher is better")
        bars(df, "Contained", "Share of fires", {"Baseline": ORANGE, "Hybrid": SKY}, axis_format=".0%")
    st.caption("Wind A = official weather. Wind B = official weather, shifting to north at step 20. The hybrid burns "
               "less on average in all four cases, but not in every single fire, and it does not contain fires faster.")
    with st.expander("Full table"):
        st.dataframe(table, hide_index=True, width="stretch")

    st.subheader("Side by side: the same fire, two strategies")
    c1, c2, c3 = st.columns(3)
    seed = c1.selectbox("Fire (seed)", replay.DEMO_SEEDS, index=1, key="side_seed")
    wind = WIND_NAMES[c2.radio("Wind", list(WIND_NAMES), horizontal=True, key="side_wind")]
    reach = replay.AREAS[c3.radio("Cells a unit may treat", list(replay.AREAS), horizontal=True, key="side_area")]
    for col, (label, strategy) in zip(st.columns(2), replay.STRATEGIES.items()):
        run = get_run(seed, strategy, wind, reach)
        end = int(run["contained_step"])
        with col:
            st.write(f"**{label}: {run['burned'][-1]:,} ha burned, "
                     + (f"contained after {end * 10} min**" if end >= 0 else "not contained in 10 hours**"))
            units = [(u["id"], run["y"][-1][i], run["x"][-1][i], False) for i, u in enumerate(UNITS)]
            st.image(draw.fire_map(run["fire"][-1], units), width="stretch")
    html(draw.legend((GREEN, "unburnt"), (RED, "burning"), (BLACK, "burnt"), (BLUE, "suppressed"), (GREY, "rock")))
    st.caption(f"Engine: {ENGINE}.")

    st.subheader("Earlier experiments: baseline vs our first strategy (firebreaks only)")
    st.warning("Do not compare burned areas between engines: fires grow about 2.5 times bigger in the ML engine.")
    files = [("comparison.csv", "ML fire engine", "3x3 only"),
             ("comparison_reach2.csv", "ML fire engine", "up to full capacity"),
             ("comparison_formula.csv", "Hand formula engine (older)", "3x3 only")]
    parts = []
    for col, (file, engine, rule) in zip(st.columns(3), files):
        d = pd.read_csv(RESULTS / file)
        parts.append(d.assign(engine=engine, area_rule=rule))
        d = d[d.metric == "Burned area (ha)"]
        long = pd.concat([pd.DataFrame({"Case": "Wind " + d.wind.str[0], "Strategy": name,
                                        "Burned (ha)": d[f"{key}_mean"], "Std (ha)": d[f"{key}_std"]})
                          for name, key in (("Baseline", "baseline"), ("Firebreaks only", "optimised"))])
        with col:
            st.write(f"**{engine}**, {rule}")
            bars(long, "Burned (ha)", "Burned area (ha)", {"Baseline": ORANGE, "Firebreaks only": AQUA}, "Std (ha)")
    st.caption("20 fires each (seeds 42 and up), other fires than in the main result. With the wider area rule, "
               "firebreaks alone lose to the baseline. That is why we built the hybrid.")
    with st.expander("Full tables"):
        d = pd.concat(parts)
        st.dataframe(d[["engine", "area_rule", *[c for c in d if c not in ("engine", "area_rule")]]].astype(str),
                     hide_index=True, width="stretch")


# ---------------------------------------------------------------- tab 4
def blackout():
    st.write("The true fire is hidden. Sensors are late, noisy and contradict each other. We keep 100 possible fires "
             "and trust the ones that match the readings (**particle filter**).")
    c1, c2 = st.columns(2)
    scenario = c1.radio("Fire", ["CAL01", "BLIND01", "BLIND02"], horizontal=True,
                        help="Only CAL01 comes with the true answer.")
    cutoff = c2.radio("Checkpoint (step)", CHECKPOINTS, index=2, horizontal=True)
    maps, heat, n = get_blackout(scenario, cutoff)
    answer = truth()[cutoff] if scenario == "CAL01" else None

    st.subheader(f"What burns at T + {cutoff * 10} min?")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.write("**1. Raw sensors**")
        st.image(draw.chance_map(np.nan_to_num(heat), unknown=np.isnan(heat)), width="stretch")
        html(draw.scale_bar("cold", "hot") + " &nbsp; " + draw.legend(((205, 205, 205), "no reading"), (GREY, "rock")))
        st.caption(f"Latest reading of each cell. {n:,} usable readings had arrived; later ones are never used.")
    with c2:
        st.write("**2. Our reconstruction**")
        st.image(draw.belief_map(maps["burning_now"], maps["affected_now"]), width="stretch")
        html(draw.legend((GREEN, "unburnt"), (RED, "burning"), (BLACK, "burnt"), (GREY, "rock")))
        st.caption(f"Mixed colours = not sure. Expected: {maps['burning_now'].sum():.0f} cells burning, "
                   f"{maps['affected_now'].sum():,.0f} affected.")
    with c3:
        st.write("**3. The truth**")
        if answer:
            st.image(draw.fire_map(np.where(answer["burning_now"] == 1, 1, 2 * answer["affected_now"])), width="stretch")
            html(draw.legend((GREEN, "unburnt"), (RED, "burning"), (BLACK, "burnt"), (GREY, "rock")))
            st.caption(f"{answer['burning_now'].sum()} cells burning, {answer['affected_now'].sum():,} affected.")
        else:
            st.info(f"{scenario} is a blind fire: only the organisers know the answer. "
                    "Our predictions are in docs/results/blackout_predictions.csv.")

    st.subheader("Where will it spread next?")
    for col, minutes, key in zip(st.columns(3), (30, 60), ("new_affected_3", "new_affected_6")):
        with col:
            st.write(f"**Newly affected within {minutes} minutes**")
            st.image(draw.chance_map(maps[key], colours=draw.SPREAD), width="stretch")
            html(draw.scale_bar("0%", "100%", draw.SPREAD))
            real = f" In truth: {answer[key].sum()}." if answer else ""
            st.caption(f"Expected: {maps[key].sum():.0f} cells.{real}")

    st.subheader("How good is it? Scores on CAL01")
    names = {"burning_now": "Burning now", "affected_now": "Affected now", "new_affected_3": "Newly affected, 30 min",
             "new_affected_6": "Newly affected, 60 min"}
    methods = {"naive: AUC": "Latest reading only", "engine only: AUC": "Fire engine only", "filter: AUC": "Particle filter"}
    tables = dict(zip(names, get_tables("blackout_results.md")))
    mean = pd.DataFrame([{"Question": names[k], **{m: t.iloc[-1][c] for c, m in methods.items()}}
                         for k, t in tables.items()])
    st.dataframe(mean, hide_index=True, width="stretch")
    st.caption("AUC, average of the 5 checkpoints: 0.5 = guessing, 1 = perfect. The fire's burn time and the sensor "
               "reliability were learned on CAL01, so the blind fires may score lower.")
    with st.expander("AUC at each checkpoint"):
        st.dataframe(pd.concat([t.iloc[:-1][["Checkpoint", *methods]].rename(columns=methods).assign(Question=names[k])
                                for k, t in tables.items()])[["Question", "Checkpoint", *methods.values()]],
                     hide_index=True, width="stretch")


# ---------------------------------------------------------------- tab 5
def data_and_model():
    st.subheader("Data quality")
    quality = get_tables("data_quality_report.md")[0]
    found = ~quality.Before.str.startswith("0 ") & (quality.Issue != "cell_id to grid")
    st.write(f"We found and handled **{found.sum()} kinds of issues** in the official files. The most important ones:")
    main = ["duplicate cell_ids", "fuel_density = -999", "elevation in feet", "wind speed in km/h",
            "direction is 'wind from'", "exact duplicate rows"]
    st.dataframe(quality[quality.Issue.isin(main)][["Table", "Issue", "Before", "What we did", "Why"]],
                 hide_index=True, width="stretch")
    with st.expander("All checks"):
        st.dataframe(quality, hide_index=True, width="stretch")

    st.subheader("ML fire spread model")
    models = get_tables("ml_results.md")[0]
    st.dataframe(models, hide_index=True, width="stretch")
    st.write("**In the simulator: logistic regression with Platt calibration.** It has the most truthful "
             "probabilities (lowest Brier score): when it says 30%, about 30% of such cells really ignite.")
    st.caption("12,000 official transitions from 120 fires. 5 folds, split by fire, so no fire is in both train and test.")

    st.subheader("Adaption AI")
    st.write("We uploaded the official fire history (12,120 rows) to Adaption as an independent check. It found that "
             "fire spreads most where **steep uphill meets strong wind** (up to 62%), which confirms our rules.")
    ranking = [t for t in draw.md_tables(ROOT / "docs" / "adaption_usage.md") if "Rank" in t][0]
    st.dataframe(ranking, hide_index=True, width="stretch")
    pictures = sorted(p for p in SCREENSHOTS.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    for i in range(0, len(pictures), 2):
        for col, p in zip(st.columns(2), pictures[i:i + 2]):
            col.image(str(p), caption=p.stem.replace("_", " "), width="stretch")
    if not pictures:
        st.info("No Adaption screenshots yet. Put them into docs/screenshots/ and they appear here.")
    with st.expander("How we used Adaption (full text)"):
        text = (ROOT / "docs" / "adaption_usage.md").read_text(encoding="utf-8").split("## Where the numbers")[0]
        # the pictures are already shown above, and local image links do not work inside the app
        st.markdown("\n".join(line for line in text.splitlines() if not line.startswith(("![", "*The "))))


# ---------------------------------------------------------------- page
st.session_state.setdefault("step", 0)
st.session_state.setdefault("playing", False)
html("<style>.block-container {padding-top: 1.2rem} h1 {font-size: 2rem !important; padding: 0 !important}</style>")
st.title("🔥 Fireline")
st.caption("Forest fire simulation and response planning for the Nilgiris. Team Zero Downtime, Ooty Hacks 2026.")
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Live Simulation", "Risk & Forecast", "Baseline vs Hybrid", "Blackout (Bonus)", "Data & Model"])
with tab1:
    chosen = live_simulation()
with tab2:
    risk_and_forecast(*chosen)
with tab3:
    baseline_vs_hybrid()
with tab4:
    blackout()
with tab5:
    data_and_model()
