# Which inputs matter most?

AUC lost when one input is shuffled, on fires the model has not seen. Mean ± std over 5 folds, 10 shuffles each. Bigger = matters more.

| Model | fuel_density | moisture | slope_deg | wind_toward_target_ms | distance_m | Ranking |
|---|---|---|---|---|---|---|
| Logistic regression | 0.097 ± 0.007 | 0.056 ± 0.004 | 0.082 ± 0.003 | 0.093 ± 0.004 | 0.004 ± 0.001 | fuel_density > wind_toward_target_ms > slope_deg > moisture > distance_m |
| Random forest | 0.096 ± 0.007 | 0.053 ± 0.003 | 0.079 ± 0.003 | 0.094 ± 0.004 | 0.004 ± 0.000 | fuel_density > wind_toward_target_ms > slope_deg > moisture > distance_m |
| XGBoost | 0.098 ± 0.008 | 0.055 ± 0.004 | 0.080 ± 0.004 | 0.094 ± 0.005 | 0.004 ± 0.001 | fuel_density > wind_toward_target_ms > slope_deg > moisture > distance_m |

Is fuel or wind first? Folds (out of 5) where fuel lost more AUC than wind: Logistic regression 3, Random forest 3, XGBoost 3.

## Share of cells that ignited, by slope and wind (our own count)

Five equal-sized groups each. Slope: + = uphill. Wind: + = blowing towards the cell.

| Slope (deg) \ wind (m/s) | (-12.001, -7.16] | (-7.16, -2.29] | (-2.29, 2.44] | (2.44, 7.122] | (7.122, 12.0] |
|---|---|---|---|---|---|
| (-30.001, -17.96] | 2% | 4% | 8% | 10% | 15% |
| (-17.96, -5.864] | 4% | 7% | 14% | 15% | 25% |
| (-5.864, 6.244] | 5% | 12% | 18% | 23% | 33% |
| (6.244, 18.06] | 8% | 15% | 25% | 33% | 47% |
| (18.06, 29.99] | 16% | 23% | 30% | 45% | 54% |
