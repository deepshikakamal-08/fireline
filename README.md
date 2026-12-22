# fireline

Forest fire simulation and response planning for the Nilgiris. Team Zero Downtime, Ooty Hacks 2026.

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
