"""Particle filter: keep 200 possible fires, trust the ones that agree with the sensors.

Each particle is a full fire. It stores WHEN every cell caught fire and when it went out, so a late
reading can be compared with the moment it was measured, not the moment it arrived.

The map is large, and no single particle is right everywhere. So the map is cut into tiles, and each
tile picks its best particles using the readings around it (a "localised" particle filter).
"""
import numpy as np

from blackout.packets import (BURNING, BURNT, UNTOUCHED, heat_bin, readings_at, sensor_model, thermal,
                              weather, wind_maps)
from data.load_data import load_official
from sim.engine import BURN_STEPS, N, NEIGHBOURS, ignition_maps

NEVER = 9999
# Chosen on made-up fires with fake sensors (blackout/tune.py), not on CAL01
FIRST_SETTINGS = {"tile": 32, "radius": 4.0, "trust": 0.25, "n": 100, "recent": 0}
# Improved with leave-one-checkpoint-out tests (blackout/improve.py): more particles, and a cell with own
# readings from the last 12 steps listens to them fully. Noise, pull, jitter and burn time were tested, not kept.
SETTINGS = {**FIRST_SETTINGS, "n": 200, "recent": 12}


def hazards(wind):
    """[direction, row, col]: how strongly a burning cell pushes fire to each neighbour (ML model)."""
    terrain = load_official()["terrain"]
    maps = ignition_maps({"terrain": terrain, "elevation": terrain["elevation"], "spread_mode": "ml",
                          "wind_grid": {k: wind[k] for k in ("dir_deg", "speed_kmh")}})
    h = np.zeros((len(NEIGHBOURS), N, N))
    for k, ((dr, dc), p) in enumerate(zip(NEIGHBOURS, maps)):
        h[k][max(0, -dr):N - max(0, dr), max(0, -dc):N - max(0, dc)] = -np.log1p(-np.minimum(p, 0.999))
    return h


class ParticleFilter:
    def __init__(self, n=100, seed=0, model=None, spread_sd=0.25, tile=8, radius=4.0, trust=1.0,
                 noise=0.05, pull=0.0, jitter=0.0, recent=0, burn=BURN_STEPS["ml"]):
        self.n, self.t, self.model, self.trust = n, 0, model, trust
        self.noise, self.pull, self.jitter, self.recent = noise, pull, jitter, recent
        self.burn = burn                                            # a cell burns this many steps (from, to)
        self.ess = []                                               # (step, effective sample size per tile)
        self.cell = None                                            # extra log weight per particle and cell
        self.rng = np.random.default_rng(seed)
        self.lit = np.full((n, N, N), NEVER, dtype=np.int16)        # step a cell caught fire
        self.out = np.full((n, N, N), NEVER, dtype=np.int16)        # step it stopped burning
        r, c = load_official()["ignition"]
        self.lit[:, r, c], self.out[:, r, c] = 0, burn[1]
        self.blocked = np.zeros((N, N), dtype=bool)                 # suppressed by units
        self.tile, self.k = tile, N // tile
        # every particle also guesses how fast this fire spreads compared with the ML model
        self.speed = np.exp(self.rng.normal(0, spread_sd, n))[:, None, None] * np.ones((1, self.k, self.k))
        self.logw = np.zeros((n, self.k, self.k))
        mid = (np.arange(self.k) + 0.5) * tile - 0.5
        self.near = np.exp(-0.5 * (np.maximum(0, np.abs(np.arange(N)[:, None] - mid) - tile / 2) / radius) ** 2)

    # ---- prediction: every particle burns on by one step
    def step(self, hazard):
        burning = (self.lit <= self.t) & (self.t < self.out)
        p, r, c = np.nonzero(burning)
        where, push = [], []
        for k, (dr, dc) in enumerate(NEIGHBOURS):
            ok = (r + dr >= 0) & (r + dr < N) & (c + dc >= 0) & (c + dc < N)
            where.append((p[ok] * N + r[ok] + dr) * N + c[ok] + dc)
            push.append(hazard[k][r[ok], c[ok]])
        total = np.bincount(np.concatenate(where), np.concatenate(push), minlength=self.n * N * N)
        at = np.flatnonzero((total > 0) & (self.lit.ravel() == NEVER))
        pp, rr, cc = at // (N * N), at // N % N, at % N
        speed = self.speed[pp, rr // self.tile, cc // self.tile]
        hit = (self.rng.random(len(at)) < 1 - np.exp(-total[at] * speed)) & ~self.blocked[rr, cc]
        self.lit.ravel()[at[hit]] = self.t + 1
        low, high = self.burn
        self.out.ravel()[at[hit]] = self.t + 1 + self.rng.integers(low, high + 1, hit.sum())
        self.t += 1

    # ---- correction: compare every particle with the readings
    def fit(self, d):
        """How well each particle explains each reading: log chance x weight, [particle, reading]."""
        when, r, c = d.event_step.to_numpy(), d.row.to_numpy(), d.col.to_numpy()
        lit, out = self.lit[:, r, c], self.out[:, r, c]
        state = np.where(lit > when, UNTOUCHED, np.where(when < out, BURNING, BURNT))
        table = self.model[d.source.to_numpy(), heat_bin(d.heat)]                    # [reading, state]
        return table[np.arange(len(d)), state] * d.weight.to_numpy()

    def look_closer(self, d):
        """A cell with its own recent reading listens to that reading fully, not only its whole tile."""
        d = d[d.event_step > self.t - self.recent]
        self.cell = np.zeros((self.n, N, N))
        if len(d):
            np.add.at(self.cell, (slice(None), d.row.to_numpy(), d.col.to_numpy()), self.fit(d) * (1 - self.trust))

    def assimilate(self, d):
        if not len(d):
            return
        r, c = d.row.to_numpy(), d.col.to_numpy()
        score = self.fit(d) * self.trust
        self.logw += np.einsum("pr,ra,rb->pab", score, self.near[r], self.near[c], optimize=True)
        self.resample(only_if_needed=True)

    def weights(self):
        w = np.exp(self.logw - self.logw.max(axis=0))
        return w / w.sum(axis=0)

    def resample(self, only_if_needed=False):
        """Per tile: copy likely particles, drop unlikely ones."""
        w = self.weights()
        ess = 1 / (w ** 2).sum(axis=0)
        self.ess.append((self.t, ess))
        few = ess < self.n / 2
        ticks = (np.arange(self.n) + self.rng.random()) / self.n
        for a, b in np.argwhere(few if only_if_needed else np.ones_like(few)):
            pick = np.minimum(np.searchsorted(np.cumsum(w[:, a, b]), ticks), self.n - 1)
            box = (slice(None), slice(a * self.tile, (a + 1) * self.tile), slice(b * self.tile, (b + 1) * self.tile))
            self.lit[box], self.out[box] = self.lit[box][pick], self.out[box][pick]
            # a little noise keeps the copies different
            self.speed[:, a, b] = (self.speed[pick, a, b] ** (1 - self.pull)
                                   * np.exp(self.rng.normal(0, self.noise, self.n)))
            if self.jitter:                 # some burning cells go out one step earlier or later
                lit, out = self.lit[box], self.out[box]
                move = (self.rng.random(out.shape) < self.jitter) * self.rng.choice([-1, 1], out.shape)
                self.out[box] = np.where((lit <= self.t) & (out > self.t), np.maximum(out + move, lit + 3), out)
            self.logw[:, a, b] = 0

    def suppress(self, mask):
        """Units treated these cells: they stop burning now and can never ignite."""
        new = mask & ~self.blocked
        self.out[:, new] = np.where(self.lit[:, new] <= self.t, np.minimum(self.out[:, new], self.t), self.out[:, new])
        self.blocked |= mask

    # ---- results
    def average(self, flag):
        """Share of particles (by weight) for which `flag` is true, per cell."""
        w = self.weights().repeat(self.tile, axis=1).repeat(self.tile, axis=2)
        if self.cell is not None:
            w = w * np.exp(self.cell - self.cell.max(axis=0))
            w /= w.sum(axis=0)
        return (w * flag).sum(axis=0)

    def now(self):
        """(chance burning now, chance affected now)"""
        return self.average((self.lit <= self.t) & (self.t < self.out)), self.average(self.lit <= self.t)

    def forecast(self, hazard, horizons=(3, 6), copies=4):
        """Chance that a cell unaffected now is affected within each horizon. The wind is assumed
        to stay as last known. Works on copies, the filter itself does not move."""
        f = object.__new__(type(self))
        f.__dict__.update(self.__dict__)
        f.rng = np.random.default_rng(self.rng.integers(2 ** 32))
        for name in ("lit", "out", "speed", "logw"):
            setattr(f, name, np.repeat(getattr(self, name), copies, axis=0))
        f.cell = None if self.cell is None else np.repeat(self.cell, copies, axis=0)
        f.n = self.n * copies
        before = f.lit <= f.t
        result = []
        for h in range(1, max(horizons) + 1):
            f.step(hazard)
            if h in horizons:
                result.append(f.average(~before & (f.lit <= f.t)))
        return result


def tidy(p, n):
    """A few hundred particles cannot prove 'impossible' or 'certain', so stay slightly inside 0-1. Rock is 0."""
    return np.where(load_official()["terrain"]["burnable"], (p * n + 0.5) / (n + 1), 0.0)


def predict(scenario, cutoff, model, use_sensors=True, seed=0, packets=None, **settings):
    """The four probability maps for one checkpoint, from packets that arrived by then."""
    d = readings_at(thermal(scenario) if packets is None else packets, cutoff)
    winds = wind_maps(weather(scenario), cutoff)
    by_step = dict(list(d.groupby("event_step"))) if use_sensors else {}
    pf = ParticleFilter(seed=seed, model=model, **{**SETTINGS, **settings})
    for t in range(cutoff + 1):
        if t in by_step:
            pf.assimilate(by_step[t])
        if t < cutoff:
            pf.step(hazards(winds[t]))
    if pf.recent and use_sensors:
        pf.look_closer(d)
    burning, affected = pf.now()
    new3, new6 = pf.forecast(hazards(winds[cutoff]))
    return {"burning_now": tidy(burning, pf.n), "affected_now": tidy(affected, pf.n),
            "new_affected_3": tidy(new3, pf.n * 4), "new_affected_6": tidy(new6, pf.n * 4)}
