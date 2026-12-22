# FIRELINE – Mission Control

**Forest fire simulation and response planning for the Nilgiris.** Team Zero Downtime, Ooty Hacks 2026.

Fireline predicts how a forest fire spreads over real terrain and wind, and plans where six firefighting units should
go. A machine learning model, trained on the official fire history, gives the chance that fire jumps from one cell to
the next. Our **hybrid strategy** attacks a small fire directly and cuts firebreaks ahead of a big one. On 40 test fires
it burns **42-57% less area on average** than sending every unit to the nearest flames. Our newest plan, **teamwork** (crews
side by side), burns **61-73% less** on the same fires; the app plays the hybrid. When the true fire is hidden
(**"The Blackout"**), a particle filter rebuilds it from late, noisy sensors. Everything runs offline on a normal laptop
without a GPU.

![Mission Control: map with crews, fire, forecast lines and the decision log](docs/screenshots/mission_control.jpg)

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
venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
```

It opens at http://localhost:8501. The fires were recorded before (`data/replays/`), and the browser
plays them by itself (`ui/player.html`), so playback is smooth and never waits for Python.

| Tab | What it shows |
|---|---|
| Mission Control | One fire, played smoothly: map, crews, 30/60-minute forecast, key numbers, decision log in plain words |
| Strategy Race | Baseline and hybrid on the same fire, side by side, and the results of 40 test fires |
| 3D Terrain | The same moment on the real hills; drag to turn |
| You Command | Give the six crews your own orders and try to beat our plan (needs the official data) |
| Blackout | What sensors saw, what we estimate, the truth, and how often we are right |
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
- `test_app.py` checks that the browser gets exactly the recorded fires, and opens every tab with the internet blocked.

## Repeat our results

New results go to `outputs/`. The versions we report are in [docs/results/](docs/results/README.md).

| Command (after `venv\Scripts\python.exe`) | What it does | Time* |
|---|---|---|
| `-m data.load_data` | Clean the data, write the quality report | 3 s |
| `ml\train_spread.py` | Train and compare the fire spread models | 1.5 min |
| `ml\compare_importance.py` | Which inputs matter most | 35 s |
| `experiments\validate_cal01.py` | Engine against the official fire CAL01 | 20 s |
| `experiments\test_hybrid.py` | **Main result:** strategies on 40 fires, both wind cases | 3 min |
| `experiments\compare.py --official` | **All official criteria** on the same 40 fires | 2 min |
| `experiments\teamwork.py` | Newest plan: crews side by side, same 40 fires | 1.5 min |
| `-m blackout.run` | **Blackout predictions** (`outputs/blackout_predictions.csv`) and scores | 3.5 min |
| `-m blackout.improve` | Held-out test behind the filter improvement | 20 min |
| `scripts\precompute_replays.py` | Record the fires for the app again | 1-2 min |

*On our laptop (12 threads, no GPU).

## Results

**Hybrid against baseline**: the same 40 fires for both, 10 hours ([all numbers](docs/results/full_metrics.md)).

| Cells a unit may treat ¹ | Wind | Mean burned area | Worst 10% of fires ² | Hybrid better / same / worse |
|---|---|---|---|---|
| 3x3 area | official | **-50%** (1495 ± 577 → 745 ± 400 ha) | **-34%** (2138 → 1407 ha) | 38 / 1 / 1 fires |
| 3x3 area | shifts to north | **-57%** (1795 ± 689 → 763 ± 545 ha) | **-37%** (2543 → 1595 ha) | 37 / 1 / 2 fires |
| full capacity | official | **-42%** (474 ± 590 → 273 ± 312 ha) | **-43%** (1246 → 705 ha) | 19 / 6 / 15 fires |
| full capacity | shifts to north | **-45%** (340 ± 573 → 188 ± 261 ha) | **-59%** (1285 → 527 ha) | 16 / 6 / 18 fires |

¹ The rules do not say how many cells around it a unit may treat, so we tested both readings.

² 90th percentile: one fire in ten burns more than this.

**Be careful with the full capacity rows.** There the hybrid is better in fewer than half of the fires, and the
median fire is nearly the same (84 → 73 ha and 76 → 72 ha). It wins on average because it avoids very big fires. In the
last row the mean difference is not statistically certain (-312 to +7 ha).

**Adaptability: the wind turns to the north in the middle of the fire (minute 200).** With the 3x3 area this makes the
baseline burn 20% more (1495 → 1795 ha), but the hybrid only 2% more (745 → 763 ha). The hybrid makes a new forecast
when the wind changes; we did not test how much this step alone helps. With full capacity both burn less after the shift, and the hybrid stays 45% below the baseline on average.

**Containment time and travel distance**, baseline → hybrid, mean ± standard deviation:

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

### Newest plan: crews side by side ("teamwork")

The hybrid with one change: crews may cut firebreaks 3 cells apart, not 6, so the pieces join into one line. Chosen on 12 other
fires, then run once on the same 40 test fires ([details](docs/results/teamwork_results.md)). Baseline → teamwork:

| Cells a unit may treat | Wind | Mean burned area | Contained | Time until out* | Distance, all units |
|---|---|---|---|---|---|
| 3x3 area | official | **-61%** (1495 → 578 ha) | 2 → 10 of 40 | 575 → 553 min | 41.6 → 52.3 km |
| 3x3 area | shifts to north | **-73%** (1795 → 486 ha) | 2 → 14 of 40 | 575 → 516 min | 40.0 → 48.4 km |
| full capacity | official | **-64%** (474 → 171 ha) | 23 → 36 of 40 | 357 → 283 min | 37.0 → 35.1 km |
| full capacity | shifts to north | **-66%** (340 → 117 ha) | 31 → 38 of 40 | 298 → 227 min | 34.1 → 31.5 km |

*A fire that is not contained counts as the full 600 minutes. In the first row this gain is not certain. With the 3x3 area the
crews still walk more than the baseline; with full capacity they walk less, which is certain only with the wind shift. The
recorded fires in the app and the Blackout tests use the hybrid above.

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

## Reproducibility & validation

- **Fresh clone checked.** We followed the steps above in a new folder with a new venv: all four tests passed and the app
  started.
- **Results rebuild from the raw data.** In a new folder we built 10 result files again: 9 of 10 were identical, including
  the blind predictions and every single run of the 40-fire test. The tenth, `blackout_results.md`, had the same numbers
  plus one new table that we had just added. We did not rebuild the tuning files, the containment
  test and the older `comparison` files this way.
- **Held-out tuning.** The hybrid was tuned on 12 other fires (seeds 1000-1011), never on the 40 test fires.
  The spacing of the teamwork plan was chosen on the same 12 fires. The filter
  improvement was chosen by leaving one CAL01 checkpoint out at a time.
- **Same seeds for all strategies.** Every strategy meets the same fires with the same luck.
- **No future data.** `test_blackout.py` scrambles every packet from the future; the predictions do not change.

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
- **Streamlit**: the app. Its maps are drawn in the browser with plain JavaScript. Matplotlib and Pillow: pictures
- **Adaption AI**: independent check of the fire history, not needed to run Fireline
  ([how we used it](docs/adaption_usage.md))
- **Claude Code**: AI coding assistant, used for writing code, tests and documentation
