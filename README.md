# fireline

Forest fire simulation and response planning for the Nilgiris. Team Zero Downtime, Ooty Hacks 2026.

## Run the app

Put the official data into `data/official/` first. Needs Streamlit and Plotly (`..\venv\Scripts\python.exe -m pip install plotly`). From this folder:

```powershell
..\venv\Scripts\python.exe -m streamlit run app.py
```

**FIRELINE – Mission Control** works offline. All fires were recorded before (`data/replays/`), so playback never waits.
Rebuild them after changing the simulator: `python scripts/precompute_replays.py` (about a minute).

| Tab | What it shows |
|---|---|
| Mission Control | One fire step by step: map, units, 30/60-minute forecast, decision log |
| Strategy Race | Baseline and hybrid on the same fire, side by side, and the 40-fire result |
| 3D Terrain | The fire on the real hills |
| Blackout | Raw sensors, our reconstruction, the truth |
| Data & Model | Data cleaning, model scores, Adaption check |

Test: `python test_app.py` clicks through every tab with the internet blocked.

## Adaption

| Step | What we did |
|---|---|
| Upload | `historical_transitions.csv` (12,120 rows) |
| Measure | Adaption profiled the data and validated a model across folds |
| Finding | Fire spreads most where steep uphill meets strong wind (up to 62%). Wind and fuel matter most, distance hardly at all |
| Use | Independent check of our slope and wind rules and of our model's feature ranking |

Details: [docs/adaption_usage.md](docs/adaption_usage.md)

## Results and assumptions

- [docs/results/](docs/results/README.md): key results
- [docs/assumptions.md](docs/assumptions.md): what we assumed
