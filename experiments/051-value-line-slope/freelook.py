"""Free look for 051 before any code, training or game (CPUs only, no games played).

Question (predeclared.md, committed first at d04c32c): is V39' pricing a *remaining line* at
the wrong rate, and would the search act on it? 048 matched every comparison on exact line
count, so it could not see a rate error; 044/036 changed what the net is taught, 042 B its
calibration, 043 its capacity. That was the untested-mechanism claim the gate rested on.

Measurement 1 is answered from stored numbers: 048's own output
(experiments/048-30hz-late-reteach/freelook-30hz.json.gz) holds, for each 320+ decision of
031's 500 stored 30 Hz games, the line count, V39's plain value of the visible board (points)
and the points the game actually earned after that spawn. Measurement 2 (does the search's
rank 0 move) is NOT reached: see "What went wrong with the gate" below.

Run from the repository root:
  PYTHONPATH=src .venv/bin/python experiments/051-value-line-slope/freelook.py

Method. Per game, inside a line window, the ordinary least squares slope of V39's value on
lines cleared and of the realised remaining points on lines cleared. The gap is realised
minus net, so a negative gap means the net's value falls more slowly than the points really
do (the net prices a remaining line as worth less than it is). Per-game slopes, weighted by
the game's decisions, 95% bootstrap over games (2,000 resamples, seed 20261125). The
per-decision discount is reported beside it from consecutive pairs that clear no line, so it
cannot be mistaken for the slope.
"""
import gzip
import json

import numpy as np

SRC = "experiments/048-30hz-late-reteach/freelook-30hz.json.gz"
CAP = 430
SEED, RESAMPLES = 20261125, 2000
GATE_GAP, GATE_FLIP, GATE_CEILING = 2000.0, 0.15, 15000.0
MIDDLE, HIGH = (3, 4, 5, 6), 14


def load():
    eps = json.load(gzip.open(SRC, "rt"))
    return eps, [g for g in eps if g["rows"]]


def matched(lines, high, err, cap):
    """048's estimator, recomputed so the base is known to be reproducible."""
    nh = np.bincount(lines[high].astype(int), minlength=cap).astype(float)
    nl = np.bincount(lines[~high].astype(int), minlength=cap).astype(float)
    sh = np.bincount(lines[high].astype(int), weights=err[high], minlength=cap)
    sl = np.bincount(lines[~high].astype(int), weights=err[~high], minlength=cap)
    ok = (nh > 0) & (nl > 0)
    w = np.minimum(nh, nl)[ok]
    d = sh[ok] / nh[ok] - sl[ok] / nl[ok]
    return float((w * d).sum() / w.sum()), int(ok.sum())


def reproduce(eps, games):
    rows = [r for g in games for r in g["rows"]]
    lines = np.array([r[0] for r in rows], float)
    mid = np.array([r[1] for r in rows], float)
    pred = np.array([r[2] for r in rows])
    real = np.array([r[3] for r in rows])
    high, err = mid >= HIGH, pred - real
    d, nb = matched(lines, high, err, CAP)
    capped = [g for g in games if g["lines"] >= CAP]
    cr = [r for g in capped for r in g["rows"]]
    cd, cnb = matched(np.array([r[0] for r in cr], float),
                      np.array([r[1] for r in cr], float) >= HIGH,
                      np.array([r[2] - r[3] for r in cr]), CAP)
    print(f"BASE: {len(eps)} games | reach 320 {len(games)} | at cap {len(capped)} "
          f"| decisions from 320 {len(rows)} | high-middle {int(high.sum())} "
          f"(share {high.mean():.4f})")
    print(f"      matched-line bias {d:+.1f} over {nb} line counts | capped-only {cd:+.0f} "
          f"over {cnb}   (048's own run: +30,706.5, -32,229)")


def slopes(games, lo, hi, minpts=10):
    """Per-game OLS slopes of V39' and of realised remaining points on lines cleared."""
    sp, sr, w = [], [], []
    for g in games:
        a = np.array(g["rows"], float)
        b = a[(a[:, 0] >= lo) & (a[:, 0] <= hi)]
        if len(b) < minpts or b[:, 0].max() == b[:, 0].min():
            continue
        x = b[:, 0] - b[:, 0].mean()
        x2 = float((x * x).sum())
        sp.append(float((x * (b[:, 2] - b[:, 2].mean())).sum() / x2))
        sr.append(float((x * (b[:, 3] - b[:, 3].mean())).sum() / x2))
        w.append(len(b))
    return np.array(sp), np.array(sr), np.array(w)


def wmean(v, w):
    return float((v * w).sum() / w.sum())


def gap_ci(games, lo, hi, rng):
    sp, sr, w = slopes(games, lo, hi)
    if len(sp) < 10:
        return None
    gap = sr - sp
    vals = []
    for _ in range(RESAMPLES):
        p = rng.integers(0, len(gap), len(gap))
        vals.append(wmean(gap[p], w[p]))
    return dict(games=len(sp), net=wmean(sp, w), real=wmean(sr, w), gap=wmean(gap, w),
                ci=np.percentile(vals, [2.5, 97.5]))


def drift(games, lo, hi):
    """d(pred - realised)/d(lines) in the band: the level artifact's own slope (048's bias)."""
    A = np.array([r for g in games for r in g["rows"]], float)
    m = (A[:, 0] >= lo) & (A[:, 0] <= hi)
    if m.sum() < 100:
        return float("nan")
    L = A[m, 0]
    X = np.stack([L, np.ones_like(L)], 1)
    return float(np.linalg.lstsq(X, A[m, 2] - A[m, 3], rcond=None)[0][0])


def discount(games, lo, hi):
    """Per-decision decay of V39' on pairs that clear no line (must not be read as the slope)."""
    vals = []
    for g in games:
        a = np.array(g["rows"], float)
        for i in range(len(a) - 1):
            if a[i, 0] >= lo and a[i + 1, 0] <= hi and a[i + 1, 0] == a[i, 0]:
                if a[i, 2] > 0 and a[i + 1, 2] > 0:
                    vals.append(a[i + 1, 2] / a[i, 2])
    v = np.array(vals)
    r = float(np.exp(np.mean(np.log(v))))
    return r, len(v)


def main():
    rng = np.random.default_rng(SEED)
    eps, games = load()
    print("== reproduce 048 (the base must not move) ==")
    reproduce(eps, games)
    r, n = discount(games, 320, 399)
    print(f"\nper-decision decay of V39' on no-line pairs: {r:.5f} = {(1 - r) * 100:.3f}% a "
          f"decision (n {n}) - why the slope must be fitted, not read off two decisions")

    print("\n== gate (a): the slope gap, and the identification test ==")
    print("band      | games |  net slope | realised |    gap | 95% CI           | bias drift")
    out = {}
    for lo, hi, name in ((320, 399, "primary"), (320, 10 ** 6, "secondary"),
                         (340, 379, ""), (360, 399, ""), (380, 419, ""),
                         (390, 419, ""), (400, 429, "")):
        g = gap_ci(games, lo, hi, rng)
        if g is None:
            continue
        out[name or f"{lo}-{hi}"] = g
        d = drift(games, lo, hi)
        lab = f"{lo}-{hi}" if hi < 10 ** 6 else f"{lo}+"
        print(f"{lab:9s} | {g['games']:5d} | {g['net']:+10.0f} | {g['real']:+8.0f} | "
              f"{g['gap']:+6.0f} | {g['ci'][0]:+7.0f}..{g['ci'][1]:+7.0f} | {d:+8.0f}")

    a = out["primary"]
    passed = a["gap"] <= -GATE_GAP and a["ci"][1] < 0
    print(f"\ngate (a), as predeclared (gap is realised minus net, so a negative gap of at "
          f"least {GATE_GAP:,.0f} means V39' prices a line too low): {a['gap']:+.0f} "
          f"(95% {a['ci'][0]:+.0f}..{a['ci'][1]:+.0f}) => {'PASS' if passed else 'FAIL'}")
    print("The last column is the identification test, added after the gate: the slope of "
          "048's *level* bias (pred minus realised) across the same band. Wherever it is "
          "large, a slope fitted to V39' inside that band cannot separate a mispriced line "
          "from 048's already-measured level compression - they are the same regression.")
    print("\nRead down the gap column: -2,956 at 320-399, -2,725 at 340-379, -1,856 at "
          "360-399, -946 at 380-419, -460 at 390-419, tracking the drift column. In the "
          "narrowest bands, where the drift is smallest, the 95% interval reaches 0.")
    print("\nVERDICT: gate (a) passes on its letter in the primary window, but the effect is "
          "not identified - it is 048's level compression seen through a different estimator, "
          "not a separate line-slope error. Gates (b) and (c) are not measured: a rank-0 flip "
          "count on boards from the same 320-399 range would inherit the same confound.")
    print("=> CLOSE 051 UNRUN (the mechanism it was gated on does not survive identification)")


if __name__ == "__main__":
    main()
