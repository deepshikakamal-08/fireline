"""Learn the chance that a burning cell lights its neighbour in one step, from the official
historical transitions. Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe ml\\train_spread.py

Outputs: models/spread_model.pkl, outputs/ml_results.md, outputs/ml_features.png
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # find sim/ and data/

import joblib
from joblib import Parallel, delayed
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from data.load_data import clean_transitions
from sim.engine import BASE_P, DIAG, MODEL_FILE, SLOPE_K, WIND_K

FEATURES = ["fuel_density", "moisture", "slope_deg", "wind_toward_target_ms", "distance_m"]
TARGET = "ignited_next_step"
SCORES = ["AUC", "Precision", "Recall", "F1", "Brier"]

MODELS = {
    "Logistic regression": lambda: make_pipeline(StandardScaler(), LogisticRegression()),
    "Random forest": lambda: RandomForestClassifier(300, min_samples_leaf=10, random_state=0),
    "XGBoost": lambda: XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8,
                                     n_jobs=1, random_state=0),
}
CALIBRATIONS = {"raw": None, "Platt": "sigmoid", "isotonic": "isotonic"}


def fit(make_model, calibration, X, y, groups):
    """Train; if asked, learn the calibration on held-out FIRES inside the training data."""
    if calibration is None:
        return make_model().fit(X, y)
    splits = list(GroupKFold(5).split(X, y, groups))
    return CalibratedClassifierCV(make_model(), method=calibration, cv=splits, ensemble=False).fit(X, y)


def hand_formula(X):
    """The engine's own formula on the same rows, to see what the ML adds."""
    fuel, moisture, slope, wind_ms, dist = X.T
    p = BASE_P * fuel * (1 - moisture) * np.exp(WIND_K * 3.6 * wind_ms) * np.exp(SLOPE_K * slope)
    return np.clip(np.where(dist > 100, p * DIAG, p), 0, 1)


def fold_prediction(name, cal_name, X, y, fires, train, test):
    """Train on some fires, predict the others."""
    model = fit(MODELS[name], CALIBRATIONS[cal_name], X[train], y[train], fires[train])
    return model.predict_proba(X[test])[:, 1]


def score(y, p):
    guess = p >= 0.5
    return [roc_auc_score(y, p), precision_score(y, guess, zero_division=0), recall_score(y, guess),
            f1_score(y, guess), brier_score_loss(y, p)]


def main():
    start = time.time()
    df = clean_transitions([])
    X, y, fires = df[FEATURES].to_numpy(float), df[TARGET].to_numpy(), df.scenario_id.to_numpy()
    folds = list(GroupKFold(5).split(X, y, fires))
    assert all(not set(fires[a]) & set(fires[b]) for a, b in folds), "a fire is in both train and test!"
    print(f"{len(X)} rows, {len(set(fires))} fires, {y.mean():.1%} ignited. No fire is in both train and test ✔")

    # ---- 1. Cross-validation: out-of-fold prediction for every row, scores per fold
    oof, results = {}, {}
    jobs = [(name, cal, i) for name in MODELS for cal in CALIBRATIONS for i in range(len(folds))]
    predictions = Parallel(n_jobs=6)(delayed(fold_prediction)(n, c, X, y, fires, *folds[i]) for n, c, i in jobs)
    for (name, cal, i), p in zip(jobs, predictions):
        oof.setdefault((name, cal), np.zeros(len(X)))[folds[i][1]] = p
    oof["Hand formula", "not trained"] = hand_formula(X)
    for key, p in oof.items():
        results[key] = np.array([score(y[test], p[test]) for _, test in folds])

    # ---- 2. Best = lowest Brier score (most truthful probabilities) among the calibrated models
    best = min((k for k in results if k[1] in ("Platt", "isotonic")), key=lambda k: results[k][:, 4].mean())
    final = fit(MODELS[best[0]], CALIBRATIONS[best[1]], X, y, fires)
    MODEL_FILE.parent.mkdir(exist_ok=True)
    joblib.dump({"model": final, "name": " + ".join(best), "features": FEATURES}, MODEL_FILE, compress=3)

    # ---- 3. Table
    always = y.mean() * (1 - y.mean())
    lines = ["# ML spread model results", "",
             f"{len(X)} official transitions from {len(set(fires))} fires, {y.mean():.1%} ignited. "
             "5 folds, split by fire (`scenario_id`), so no fire is in both train and test.",
             "Mean ± std over the 5 folds. Precision, recall and F1 use a 50% cut-off.", "",
             "| Model | Probabilities | " + " | ".join(SCORES) + " |", "|---|---|" + "---|" * 5]
    for key, r in results.items():
        mark = "**" if key == best else ""
        cells = [f"{mark}{m:.3f} ± {s:.3f}{mark}" for m, s in zip(r.mean(0), r.std(0))]
        lines.append(f"| {mark}{key[0]}{mark} | {key[1]} | " + " | ".join(cells) + " |")
    lines += ["", f"**Saved model: {best[0]} with {best[1]} calibration** (lowest Brier score among calibrated models).", "",
              f"- Brier score: lower is better. Always guessing {y.mean():.1%} would score {always:.3f}.",
              "- Calibrated means: when the model says 30%, about 30% of such cells really ignite.",
              "- The simulator needs truthful probabilities, not yes/no answers, so Brier decides, not F1."]
    os.makedirs("outputs", exist_ok=True)
    open("outputs/ml_results.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))

    # ---- 4. Charts: what matters most (on fires the model has not seen), and calibration check
    drops = []
    for train, test in folds:
        model = fit(MODELS[best[0]], CALIBRATIONS[best[1]], X[train], y[train], fires[train])
        drops.append(permutation_importance(model, X[test], y[test], scoring="roc_auc", n_repeats=3,
                                            random_state=0).importances_mean)
    drops = np.array(drops)
    order = drops.mean(0).argsort()
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.5))
    left.barh([FEATURES[i] for i in order], drops.mean(0)[order], xerr=drops.std(0)[order], color="#e8641a", capsize=3)
    left.set_xlabel("AUC lost when this feature is shuffled")
    left.set_title("What drives ignition")
    right.plot([0, 1], [0, 1], "--", color="#9a9a9a", label="perfect")
    for key, color in ((best, "#e8641a"), (("Hand formula", "not trained"), "#2a6fdb")):
        true, said = calibration_curve(y, oof[key], n_bins=10, strategy="quantile")
        right.plot(said, true, "o-", color=color, label=f"{key[0]} ({key[1]})")
    right.set_xlabel("Probability the model says")
    right.set_ylabel("Share that really ignited")
    right.set_title("Are the probabilities truthful?")
    right.legend()
    fig.tight_layout()
    fig.savefig("outputs/ml_features.png", dpi=120)
    print("\nImportance (AUC lost):", {FEATURES[i]: round(float(drops.mean(0)[i]), 3) for i in order[::-1]})
    print(f"Saved {MODEL_FILE.name} ({MODEL_FILE.stat().st_size / 1024:.0f} KB), ml_results.md, ml_features.png "
          f"in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
