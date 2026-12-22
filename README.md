# FIRELINE – Mission Control

**Forest fire simulation and response planning for the Nilgiris.** Team Zero Downtime, Ooty Hacks 2026.

Fireline predicts how a forest fire spreads over real terrain and wind, and plans where six firefighting units should
go. A machine learning model, trained on the official fire history, gives the chance that fire jumps from one cell to
the next. Our **hybrid strategy** attacks a small fire directly and cuts firebreaks ahead of a big one. On 40 test fires
it burns **42-57% less area on average** than sending every unit to the nearest flames. When the true fire is hidden
(**"The Blackout"**), a particle filter rebuilds it from late, noisy sensors. Everything runs offline on a normal laptop
without a GPU.

![Mission Control: map with units, fire, forecast lines and the decision log](docs/screenshots/mission_control.jpg)

## Set it up (Windows)

You need **Python 3.12** (we tested with 3.12.10) and Git. In PowerShell:

```powershell
git clone https://github.com/deepshikakamal-08/fireline.git
cd fireline
py -3.12 -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
```

Installing needs the internet once and takes about 5 minutes. After that everything works offline.

**Add the official dataset.** It is not on GitHub. Unzip it so that the files are exactly here:

```text
fireline\data\official\
    thermal_packets.csv   weather_packets.csv   calibration_truth.csv
    scenario_catalog.csv  checkpoints.csv       sensor_sources.csv
    core_reference\
        terrain.csv   weather.csv   resources.csv   historical_transitions.csv
```

## Run the app

```powershell
venv\Scripts\python.exe -m streamlit run app.py
```

It opens at http://localhost:8501. The fires were recorded before (`data/replays/`), so playback never waits.

| Tab | What it shows |
|---|---|
| Mission Control | One fire step by step: map, units, 30/60-minute forecast, decision log |
| Strategy Race | Baseline and hybrid on the same fire, side by side, and the 40-fire result |
| 3D Terrain | The fire on the real hills |
| Blackout | Raw sensors, our reconstruction, the truth |
| Data & Model | Data cleaning, model scores, Adaption check |

## Run the tests

Run all commands from the `fireline` folder. Each test stops with an error if something is wrong.

```powershell
venv\Scripts\python.exe test_engine.py
venv\Scripts\python.exe test_agents.py
venv\Scripts\python.exe test_blackout.py
venv\Scripts\python.exe test_app.py
```

- `test_blackout.py` scrambles all packets from the future and checks that no prediction changes.
- `test_app.py` clicks through every tab with the internet blocked.

## Repeat our results

New results go to `outputs/`. The versions we report are in [docs/results/](docs/results/README.md).

| Command (after `venv\Scripts\python.exe`) | What it does | Time* |
|---|---|---|
| `-m data.load_data` | Clean the data, write the quality report | 3 s |
| `ml\train_spread.py` | Train and compare the fire spread models | 1.5 min |
| `ml\compare_importance.py` | Which inputs matter most | 35 s |
| `experiments\validate_cal01.py` | Engine against the official fire CAL01 | 20 s |
| `experiments\test_hybrid.py` | **Main result:** strategies on 40 fires, both wind cases | 3 min |
| `experiments\compare.py --official` | Burned area, containment time and distance on the same 40 fires | 2 min |
| `-m blackout.run` | **Blackout predictions** (`outputs/blackout_predictions.csv`) and scores | 3.5 min |
| `-m blackout.improve` | Held-out test behind the filter improvement | 20 min |
| `scripts\precompute_replays.py` | Record the fires for the app again | 1-2 min |

*On our laptop (12 threads, no GPU). We ran all commands except `compare.py --official` and the last two in a new folder with a new venv: every result came out identical, including all 640 strategy runs and the blind predictions.

## Results

**Hybrid against baseline**, 40 test fires per row, mean ± standard deviation ([details](docs/results/hybrid_results.md)):

| Cells a unit may treat | Wind | Baseline burned | Hybrid burned | Less area | Hybrid better in | Contained in 10 h |
|---|---|---|---|---|---|---|
| 3x3 area | official | 1495 ± 577 ha | **745 ± 400 ha** | **50%** | 38 of 40 | 5% → 5% |
| 3x3 area | shifts to north | 1795 ± 689 ha | **763 ± 545 ha** | **57%** | 37 of 40 | 5% → 12% |
| full capacity | official | 474 ± 590 ha | **273 ± 312 ha** | **42%** | 19 of 40 | 57% → 62% |
| full capacity | shifts to north | 340 ± 573 ha | **188 ± 261 ha** | **45%** | 16 of 40 | 78% → 80% |

The rules do not say how many cells around it a unit may treat, so we tested both readings. With full capacity the hybrid
is *not* better in most single fires: it wins on average because it avoids very big ones. In the last row the
difference is not statistically certain (-312 to +7 ha).

**Containment time and travel distance**, same 40 fires, mean ± standard deviation, baseline → hybrid
([details](docs/results/official_metrics.md)):

| Cells a unit may treat | Wind | Contained | Containment time* | Distance, all units | Distance per deployment |
|---|---|---|---|---|---|
| 3x3 area | official | 5% → 5% | 105 ± 35 → 115 ± 25 min | 41.6 ± 4.2 → 52.2 ± 7.1 km | 1.20 ± 1.78 → 1.36 ± 1.14 km |
| 3x3 area | shifts to north | 5% → 12% | 105 ± 35 → 256 ± 124 min | 40.0 ± 3.9 → 50.5 ± 8.6 km | 1.14 ± 1.79 → 1.36 ± 1.15 km |
| full capacity | official | 57% → 62% | 178 ± 117 → 202 ± 146 min | 37.0 ± 10.7 → 38.9 ± 13.2 km | 2.62 ± 2.42 → 2.44 ± 1.65 km |
| full capacity | shifts to north | 78% → 80% | 211 ± 111 → 226 ± 127 min | 34.1 ± 8.8 → 36.1 ± 11.8 km | 2.71 ± 2.36 → 2.51 ± 1.60 km |

*First step with zero burning cells, contained fires only. In the 3x3 rows that is only 2 to 5 of 40 fires.

**The hybrid is not better on these two criteria.** With the 3x3 area its units walk about 10 km (26%) more: that is the
price of the smaller burned area. With full capacity the difference in distance is not certain. It does not contain fires
faster. We did not tune anything for these numbers.

**Fire spread models**, on fires they had not seen ([details](docs/results/ml_results.md)):

| Model (Platt calibrated) | AUC | Brier (lower is better) |
|---|---|---|
| **Logistic regression** (used in the simulator) | **0.832** | **0.116** |
| XGBoost | 0.828 | 0.118 |
| Random forest | 0.821 | 0.120 |
| Hand formula, not trained | 0.800 | 0.175 |

**Blackout**, AUC on the official fire CAL01, average of 5 checkpoints ([details](docs/results/blackout_results.md)):

| Question | Latest sensor reading only | Particle filter, before | Particle filter, after improving |
|---|---|---|---|
| What burns now? | 0.553 | 0.939 | **0.946** |
| What has burned so far? | 0.667 | 0.983 | **0.986** |
| New spread in 30 min | 0.561 | 0.932 | **0.937** |
| New spread in 60 min | 0.532 | 0.940 | **0.945** |

AUC: 0.5 = guessing, 1 = perfect. Late in the fire the filter still expects too few burning cells (275 of 398 at step 66).

Our predictions for the blind fires: [blackout_predictions.csv](docs/results/blackout_predictions.csv).

## How it works, and what to be careful with

- [docs/methodology.md](docs/methodology.md): how every part works and how we tested it
- [docs/assumptions_and_limitations.md](docs/assumptions_and_limitations.md): what we assumed and what does not work yet
- [docs/results/](docs/results/README.md): all result tables

| Folder | Content |
|---|---|
| `data/`, `ml/` | Data cleaning, training of the spread model |
| `sim/` | Fire engine, units, strategies |
| `blackout/` | Sensor cleaning, particle filter, predictions |
| `experiments/`, `scripts/` | Tests on many fires, recording for the app |
| `app.py`, `ui/` | The Mission Control app |

## Tools used

- **Python 3.12, NumPy, pandas, SciPy**: simulation, data, route planning
- **scikit-learn, XGBoost**: fire spread models
- **Streamlit, Plotly**: the app. Matplotlib and Pillow: pictures
- **Adaption AI**: independent check of the fire history, not needed to run Fireline
  ([how we used it](docs/adaption_usage.md))
- **Claude Code**: AI coding assistant, used for writing code, tests and documentation
