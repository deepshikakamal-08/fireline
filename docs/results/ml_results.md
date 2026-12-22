# ML spread model results

12000 official transitions from 120 fires, 19.7% ignited. 5 folds, split by fire (`scenario_id`), so no fire is in both train and test.
Mean ± std over the 5 folds. Precision, recall and F1 use a 50% cut-off.

| Model | Probabilities | AUC | Precision | Recall | F1 | Brier |
|---|---|---|---|---|---|---|
| Logistic regression | raw | 0.832 ± 0.004 | 0.654 ± 0.012 | 0.362 ± 0.013 | 0.466 ± 0.010 | 0.116 ± 0.001 |
| **Logistic regression** | Platt | **0.832 ± 0.004** | **0.655 ± 0.010** | **0.361 ± 0.012** | **0.466 ± 0.009** | **0.116 ± 0.001** |
| Logistic regression | isotonic | 0.831 ± 0.003 | 0.647 ± 0.014 | 0.382 ± 0.029 | 0.480 ± 0.021 | 0.117 ± 0.001 |
| Random forest | raw | 0.821 ± 0.005 | 0.649 ± 0.021 | 0.348 ± 0.013 | 0.453 ± 0.014 | 0.119 ± 0.001 |
| Random forest | Platt | 0.821 ± 0.005 | 0.641 ± 0.016 | 0.357 ± 0.014 | 0.458 ± 0.013 | 0.120 ± 0.001 |
| Random forest | isotonic | 0.820 ± 0.006 | 0.646 ± 0.012 | 0.348 ± 0.033 | 0.451 ± 0.027 | 0.120 ± 0.001 |
| XGBoost | raw | 0.828 ± 0.005 | 0.658 ± 0.005 | 0.368 ± 0.014 | 0.472 ± 0.011 | 0.117 ± 0.001 |
| XGBoost | Platt | 0.828 ± 0.005 | 0.660 ± 0.007 | 0.366 ± 0.013 | 0.470 ± 0.011 | 0.118 ± 0.001 |
| XGBoost | isotonic | 0.828 ± 0.005 | 0.655 ± 0.019 | 0.372 ± 0.019 | 0.474 ± 0.015 | 0.118 ± 0.001 |
| Hand formula | not trained | 0.800 ± 0.005 | 0.460 ± 0.011 | 0.601 ± 0.017 | 0.521 ± 0.012 | 0.175 ± 0.006 |

**Saved model: Logistic regression with Platt calibration** (lowest Brier score among calibrated models).

- Brier score: lower is better. Always guessing 19.7% would score 0.158.
- Calibrated means: when the model says 30%, about 30% of such cells really ignite.
- The simulator needs truthful probabilities, not yes/no answers, so Brier decides, not F1.
