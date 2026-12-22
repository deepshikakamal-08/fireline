"""Which inputs matter most? Same test for our three models, to compare with Adaption's ranking.
Shuffle one input on fires the model has not seen, and measure how much AUC is lost.
Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe ml\\compare_importance.py
Output: outputs/importance_comparison.md
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.inspection import permutation_importance
from sklearn.model_selection import GroupKFold

from data.load_data import clean_transitions
from ml.train_spread import FEATURES, MODELS, TARGET

REPEATS = 10


def one_fold(name, X, y, train, test):
    model = MODELS[name]().fit(X[train], y[train])
    return permutation_importance(model, X[test], y[test], scoring="roc_auc", n_repeats=REPEATS,
                                  random_state=0).importances_mean


def main():
    df = clean_transitions([])
    X, y, fires = df[FEATURES].to_numpy(float), df[TARGET].to_numpy(), df.scenario_id.to_numpy()
    folds = list(GroupKFold(5).split(X, y, fires))
    jobs = [(n, *f) for n in MODELS for f in folds]
    drops = np.array(Parallel(n_jobs=4)(delayed(one_fold)(n, X, y, a, b) for n, a, b in jobs))
    drops = drops.reshape(len(MODELS), len(folds), len(FEATURES))

    lines = ["# Which inputs matter most?", "",
             f"AUC lost when one input is shuffled, on fires the model has not seen. Mean ± std over 5 folds, "
             f"{REPEATS} shuffles each. Bigger = matters more.", "",
             "| Model | " + " | ".join(FEATURES) + " | Ranking |", "|---|" + "---|" * (len(FEATURES) + 1)]
    for name, d in zip(MODELS, drops):
        order = " > ".join(FEATURES[i] for i in d.mean(0).argsort()[::-1])
        lines.append(f"| {name} | " + " | ".join(f"{m:.3f} ± {s:.3f}" for m, s in zip(d.mean(0), d.std(0)))
                     + f" | {order} |")
    fuel, wind = FEATURES.index("fuel_density"), FEATURES.index("wind_toward_target_ms")
    lines += ["", "Is fuel or wind first? Folds (out of 5) where fuel lost more AUC than wind: " +
              ", ".join(f"{n} {(d[:, fuel] > d[:, wind]).sum()}" for n, d in zip(MODELS, drops)) + "."]

    slope = pd.qcut(df.slope_deg, 5)
    wind_band = pd.qcut(df.wind_toward_target_ms, 5)
    share = df.groupby([slope, wind_band], observed=True)[TARGET].mean().unstack()
    lines += ["", "## Share of cells that ignited, by slope and wind (our own count)", "",
              "Five equal-sized groups each. Slope: + = uphill. Wind: + = blowing towards the cell.", "",
              "| Slope (deg) \\ wind (m/s) | " + " | ".join(str(c) for c in share.columns) + " |",
              "|---|" + "---|" * 5]
    lines += [f"| {i} | " + " | ".join(f"{v:.0%}" for v in r) + " |" for i, r in share.iterrows()]
    open("outputs/importance_comparison.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
