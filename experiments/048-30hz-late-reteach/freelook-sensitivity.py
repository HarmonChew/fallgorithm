"""Secondary read for 048's free look: the matched-line bias at several middle-height
thresholds, and the share of 320+ decisions each covers. Not part of the gate, which fixed
14 rows and a 25% share before the run; this only shows whether that cut was the deciding
choice. Run after freelook.py, on its saved JSON:
  PYTHONPATH=src .venv/bin/python experiments/048-30hz-late-reteach/freelook-sensitivity.py freelook-30hz.json.gz
"""
import gzip, json, sys
import numpy as np
sys.path.insert(0, "experiments/048-30hz-late-reteach")
import freelook as fl

res = json.load(gzip.open(sys.argv[1], "rt"))
cap = fl._config()["line_cap"]
games = [g for g in res if g["rows"]]
print(f"games {len(res)} | reach 320 {len(games)}")
print("cut | decisions | share | matched bias | 95% bootstrap | capped-only matched bias")
for cut in (8, 10, 12, 14, 16, 18):
    a = [np.array(g["rows"], float) for g in games]
    L = np.concatenate([x[:, 0] for x in a])
    M = np.concatenate([x[:, 1] for x in a])
    E = np.concatenate([x[:, 2] - x[:, 3] for x in a])
    H = M >= cut
    d, nb = fl.matched(L, H, E, cap)
    per = [(x[:, 0], x[:, 1] >= cut, x[:, 2] - x[:, 3]) for x in a]
    rng = np.random.default_rng(fl.SEED)
    vals = []
    for _ in range(fl.RESAMPLES):
        pick = rng.integers(0, len(per), len(per))
        vals.append(fl.matched(np.concatenate([per[i][0] for i in pick]),
                               np.concatenate([per[i][1] for i in pick]),
                               np.concatenate([per[i][2] for i in pick]), cap)[0])
    v = np.array([x for x in vals if np.isfinite(x)])
    lo, hi = np.percentile(v, [2.5, 97.5])
    capg = [g for g in games if g["lines"] >= cap]
    xc = [np.array(g["rows"], float) for g in capg]
    Lc = np.concatenate([x[:, 0] for x in xc])
    Hc = np.concatenate([x[:, 1] for x in xc]) >= cut
    Ec = np.concatenate([x[:, 2] - x[:, 3] for x in xc])
    dc, _ = fl.matched(Lc, Hc, Ec, cap)
    print(f"{cut:3d} | {int(H.sum()):6d} | {H.mean():.3f} | {d:+8.0f} | "
          f"{lo:+8.0f}..{hi:+8.0f} | {dc:+8.0f}")
