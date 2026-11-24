"""050: re-derive the "39+ share -> points" arithmetic from stored 30 Hz games (no games).

Reads run 041's 500 probe B games (d3v18 at 30 Hz). Two steps, both explicit:

1. Band multiplier: a band's mean points = mult x base value of its clears (40/100/300/1200
   for 1/2/3/4 rows). mult is the 4-column least squares of a game's score on its four
   bands' base sums; the fitted mean is printed as a check against the real mean.
2. Raising the 39+ Tetris share of lines **at fixed band lines** (the neutral framing: a
   Tetris replaces 1.34 ordinary clears on average, so the clear count falls as lines are
   held). The non-Tetris mix (0.73/0.21/0.07), its mean base (69.97) and the multiplier
   are held. delta = mult x (new base - old base). Holding clear *events* fixed instead is
   printed as the alternative framing; it gives more and is not the quoted number.

Usage: .venv/bin/python -I experiments/050-39plus-tetris-premium/share-arithmetic.py \
           runs/041/b_d3v18.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BANDS = ("18", "19-28", "29-38", "39+")
NT = ("single", "double", "triple")
TYPES = NT + ("tetris",)
WEIGHT = {"single": 1, "double": 2, "triple": 3, "tetris": 4}
BASE = {"single": 40, "double": 100, "triple": 300, "tetris": 1200}


def base_of(c):
    return sum(BASE[t] * c[t] for t in TYPES)


def lines_of(c):
    return sum(WEIGHT[t] * c[t] for t in TYPES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("records", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "share-arithmetic.json")
    a = ap.parse_args()

    raw = a.records.read_bytes()
    rows = [json.loads(x) for x in raw.decode().splitlines() if x.strip()]
    n = len(rows)
    A = np.array([[base_of(r["band_clears"][b]) for b in BANDS] for r in rows], float)
    y = np.array([r["score"] for r in rows], float)
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    mult = {b: float(c) for b, c in zip(BANDS, coef)}
    resid = y - A @ coef

    pg = {b: {t: sum(r["band_clears"][b][t] for r in rows) / n for t in TYPES} for b in BANDS}
    pts = {b: sum(r["bands"][b] for r in rows) / n for b in BANDS}
    b39 = pg["39+"]
    ev = sum(b39.values())
    ln = float(lines_of(b39))
    base = base_of(b39)
    share = 4 * b39["tetris"] / ln
    rpe = (ln - 4 * b39["tetris"]) / (ev - b39["tetris"])
    mix = {t: b39[t] / (ev - b39["tetris"]) for t in NT}
    nbase = sum(BASE[t] * mix[t] for t in NT)

    def fixed_lines(s):
        tet = s * ln / 4
        nte = (ln - 4 * tet) / rpe
        b2 = BASE["tetris"] * tet + nbase * nte
        return {"share": s, "tetris_per_game": tet, "lines_per_game": ln,
                "clears_per_game": tet + nte, "base_sum": b2,
                "points_per_game": mult["39+"] * b2, "delta_vs_now": mult["39+"] * (b2 - base)}

    def fixed_events(s):
        k = s * rpe / (4 - 4 * s)
        nte = ev / (1 + k)
        tet = ev - nte
        b2 = BASE["tetris"] * tet + nbase * nte
        return {"share": s, "tetris_per_game": tet,
                "lines_per_game": 4 * tet + rpe * nte, "clears_per_game": ev, "base_sum": b2,
                "points_per_game": mult["39+"] * b2, "delta_vs_now": mult["39+"] * (b2 - base)}

    out = {"records": str(a.records), "records_sha256": hashlib.sha256(raw).hexdigest(),
           "games": n, "mean_score": float(y.mean()), "multipliers": mult,
           "fit": {"fitted_mean": float((A @ coef).mean()), "resid_sd": float(resid.std()),
                   "mean_abs_resid": float(np.abs(resid).mean())},
           "band_39": {"clears_per_game": b39, "lines_per_game": ln,
                       "points_per_game": pts["39+"], "points_over_base": pts["39+"] / base,
                       "tetris_share_of_lines": share, "rows_per_non_tetris_event": rpe,
                       "non_tetris_mix": mix, "non_tetris_base": nbase},
           "at_fixed_lines": {"0.40": fixed_lines(0.40), "0.50": fixed_lines(0.50)},
           "at_fixed_events": {"0.40": fixed_events(0.40), "0.50": fixed_events(0.50)}}
    a.out.write_text(json.dumps(out, indent=1) + "\n")

    f = out["fit"]
    print(f"{n} games, mean score {y.mean():,.0f}; fit {f['fitted_mean']:,.0f} "
          f"(resid sd {f['resid_sd']:,.0f}, mean |resid| {f['mean_abs_resid']:,.0f})")
    print("multipliers: " + ", ".join(f"{b} {mult[b]:.2f}" for b in BANDS))
    print(f"39+: lines {ln:.2f}, clears {ev:.2f}, points {pts['39+']:,.0f}, share {share:.4f}, "
          f"{rpe:.3f} rows per non-Tetris clear")
    for name, block in (("held lines", out["at_fixed_lines"]), ("held events", out["at_fixed_events"])):
        for k, v in block.items():
            print(f"  -> {k} ({name}): Tetris {v['tetris_per_game']:.2f}/g, lines "
                  f"{v['lines_per_game']:.2f}, points {v['points_per_game']:,.0f}, "
                  f"delta {v['delta_vs_now']:+,.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
