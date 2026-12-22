"""Can the filter be improved? Leave-one-checkpoint-out on CAL01. Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe -m blackout.improve

For each held-out checkpoint the best candidate is chosen on the OTHER four, then scored on the held-out one.
Strict: while choosing, the sensor model never sees the answers of the held-out checkpoint either.
Outputs: outputs/blackout_improve.npz (all scores), outputs/blackout_improve.md (the held-out table)
Kept: 200 particles + own readings (12 steps), the only parts chosen in every held-out round.
"""
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from sklearn.metrics import brier_score_loss, roc_auc_score

from blackout.filter import FIRST_SETTINGS, ParticleFilter, hazards, tidy
from blackout.packets import CHECKPOINTS, HOT, readings_at, sensor_model, thermal, truth, weather, wind_maps

TARGETS = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
FILTERS = {
    "today": {},
    "200 particles": dict(n=200),
    "speed noise 0.1": dict(noise=0.1),
    "speed noise 0.2": dict(noise=0.2),
    "noise 0.1 + pull to 1": dict(noise=0.1, pull=0.1),
    "burn time jitter": dict(jitter=0.2),
    "noise + jitter + 200": dict(n=200, noise=0.1, jitter=0.2),
    "smooth levels": dict(smooth=True),
    "smooth + noise 0.1": dict(smooth=True, noise=0.1),
    "smooth + noise + jitter + 200": dict(smooth=True, n=200, noise=0.1, jitter=0.2),
    "trust 0.5 + noise 0.1": dict(trust=0.5, noise=0.1),
    # second round, added after seeing the first: does a cell burn longer than 4-5 steps?
    "burns 4-6 steps": dict(burn=(4, 6)),
    "burns 5-6 steps": dict(burn=(5, 6)),
    "burns 5-7 steps": dict(burn=(5, 7)),
}
# what happens after the filter: nothing / idea 2 as asked / the cell's own recent readings count fully
AFTER = ["-", "2 sources agree", "own readings, 3 steps", "own readings, 12 steps"]
SEEDS, WORKERS = 3, 6
SAVED = "outputs/blackout_improve.npz"


class Compare(ParticleFilter):
    """Gives the maps of several `AFTER` variants from one single run."""
    def average(self, flag):
        maps = []
        for cell in self.cells:
            self.cell = cell if cell is None or len(cell) == self.n else np.repeat(cell, self.n // len(cell), axis=0)
            maps.append(super().average(flag))
        self.cell = None
        return np.array(maps)


def agreeing(d, cutoff):
    """Cells that 2+ sources call hot within the last 3 steps, and none calls cold."""
    d = d[d.event_step > cutoff - 3]
    g = d.assign(hot=d.heat > HOT).groupby(["row", "col"]).agg(sources=("source", "nunique"), hot=("hot", "all"))
    g = g[(g.sources >= 2) & g.hot]
    return g.index.get_level_values(0).to_numpy(int), g.index.get_level_values(1).to_numpy(int)


def one(args):
    """Scores [skip, AFTER, target, (Brier, AUC, expected cells)] of one filter at one checkpoint."""
    name, cutoff, seed = args
    settings = {**FIRST_SETTINGS, **FILTERS[name]}
    smooth = settings.pop("smooth", False)
    d = readings_at(thermal("CAL01"), cutoff)
    by_step = dict(list(d.groupby("event_step")))
    winds = wind_maps(weather("CAL01"), cutoff)
    push = [hazards(winds[t]) for t in range(cutoff + 1)]
    result = []
    for other in CHECKPOINTS:                       # other == cutoff: only the scored checkpoint is hidden
        pf = Compare(seed=seed, model=sensor_model(tuple(sorted({cutoff, other})), smooth), **settings)
        for t in range(cutoff + 1):
            if t in by_step:
                pf.assimilate(by_step[t])
            if t < cutoff:
                pf.step(push[t])
        pf.cells = [None, None]
        for recent in (3, 12):
            pf.recent = recent
            pf.look_closer(d)
            pf.cells.append(pf.cell)
        burning, affected = pf.now()
        new3, new6 = pf.forecast(push[cutoff])
        r, c = agreeing(d, cutoff)
        burning[1, r, c] = np.maximum(burning[1, r, c], 0.9)
        affected[1] = np.maximum(affected[1], burning[1])
        maps = [tidy(burning, pf.n), tidy(affected, pf.n), tidy(new3, pf.n * 4), tidy(new6, pf.n * 4)]
        result.append([[(brier_score_loss(y, m[a].ravel()), roc_auc_score(y, m[a].ravel()), m[a].sum())
                        for m, y in zip(maps, (truth()[cutoff][k].ravel() for k in TARGETS))]
                       for a in range(len(AFTER))])
    return result


def main():
    start = time.time()
    done = {}
    if os.path.exists(SAVED):                       # only run candidates that are new
        with np.load(SAVED) as f:
            done = dict(zip(f["filters"], f["s"]))
    new = [f for f in FILTERS if f not in done]
    jobs = [(f, c, k) for k in range(SEEDS) for c in reversed(CHECKPOINTS) for f in new]
    with ProcessPoolExecutor(WORKERS) as pool:
        out = dict(zip(jobs, pool.map(one, jobs)))
    # [filter, checkpoint, seed, hidden checkpoint, after, target, score]
    done.update({f: np.array([[out[f, c, k] for k in range(SEEDS)] for c in CHECKPOINTS]) for f in new})
    s = np.array([done[f] for f in FILTERS])
    os.makedirs("outputs", exist_ok=True)
    np.savez(SAVED, s=s, filters=list(FILTERS), after=AFTER)
    summary(s)
    print(f"{time.time() - start:.0f} s")


def summary(s):
    names = [(f, a) for f in FILTERS for a in AFTER]
    s = s.mean(axis=2).transpose(0, 3, 1, 2, 4, 5).reshape(len(names), 5, 5, 4, 3)  # [candidate, scored, hidden, ...]
    own = np.arange(5)
    final = s[:, own, own]                                                           # [candidate, checkpoint, ...]
    loss = s[..., 0].mean(axis=-1)                                                   # mean Brier of the four maps
    print("All candidates, each checkpoint hidden from its own sensor model (not the held-out test):")
    print("  mean Brier, burning Brier, burning AUC, burning expected at 18..66")
    for i in np.argsort(final[..., 0].mean(axis=(1, 2))):
        f = final[i]
        print(f"  {f[..., 0].mean():.5f} {f[:, 0, 0].mean():.5f} {f[:, 0, 1].mean():.4f} "
              f"{f[:, 0, 2].round().astype(int)}  {names[i]}")
    print("\nHeld-out test (chosen on four, scored on the fifth): Brier before -> after | AUC | burning count")
    picks, rows = [], []
    for h in range(5):
        train = [k for k in range(5) if k != h]
        best = loss[:, train, h].mean(axis=1).argmin()
        picks.append(final[best, h])
        a, b = final[0, h], final[best, h]
        real = truth()[CHECKPOINTS[h]]["burning_now"].sum()
        rows.append(f"| {CHECKPOINTS[h]} | {' + '.join(n for n in names[best] if n != '-')} | {a[:, 0].mean():.4f} | "
                    f"{b[:, 0].mean():.4f} | {a[:, 1].mean():.3f} | {b[:, 1].mean():.3f} | {a[0, 2]:.0f} | {b[0, 2]:.0f} | {real} |")
        print(f"  {CHECKPOINTS[h]}: {a[:, 0].mean():.5f} -> {b[:, 0].mean():.5f} | {a[:, 1].mean():.4f} -> "
              f"{b[:, 1].mean():.4f} | {a[0, 2]:.0f} -> {b[0, 2]:.0f} (true "
              f"{real})  {names[best]}")
    a, b = final[0], np.array(picks)
    print(f"  mean: {a[..., 0].mean():.5f} -> {b[..., 0].mean():.5f} | {a[..., 1].mean():.4f} -> {b[..., 1].mean():.4f}")
    rows.append(f"| **mean** | | **{a[..., 0].mean():.4f}** | **{b[..., 0].mean():.4f}** | **{a[..., 1].mean():.3f}** | "
                f"**{b[..., 1].mean():.3f}** | | | |")
    head = ["| Held-out checkpoint | Chosen on the other four | Brier before | Brier after | AUC before | AUC after | "
            "Burning before | Burning after | Burning true |", "|" + "---|" * 9]
    open("outputs/blackout_improve.md", "w", encoding="utf-8").write("\n".join(head + rows) + "\n")


if __name__ == "__main__":
    if "show" in sys.argv:
        summary(np.load(SAVED)["s"])
    else:
        main()
