"""Experiment 039: where v39r's band-points deficit against BetaTetris comes from.

Read-only analysis of a finished ``experiment039 play`` run (no games). For each band
(18, 19-28, 29-38, 39+; a piece's band is the level at its spawn, as in ``bands``) and
overall: mean points, mean lines, mean clears by type, tetris share of clears and of
lines, points per line, and the share of games that reach the band. All means are over
every game (a game that never reaches a band adds 0), as BetaTetris's band means are.

BetaTetris's reference file has band points, total lines and reach 130/230/330 but no
per-band lines and no clear mix. Their mean lines per band are therefore only bounded,
from reach: the cumulative lines at the end of a band lie in [t, t+3] for a game that
reaches the next threshold t, and below t otherwise.

Sanity checks (every row; failures are listed, not dropped):
  * clears weighted 1/2/3/4 sum to ``lines``;
  * ``band_clears`` summed over bands equal ``clears`` by type;
  * the band lines are consistent with the thresholds (cumulative lines at the end of
    band 18 / 19-28 / 29-38 are in [t, t+3] if the game passed t = 130 / 230 / 330,
    else equal the game's lines);
  * the bands' points sum to ``score``;
  * band 18's points are 19 x (40/100/300/1200 of its clears), plus, when the game
    crossed 130, one extra base value (the crossing clear scores at level 19);
  * each band's points lie within its clears' base value times the band's lowest and
    highest scoring multiplier (19-20, 20-30, 30-40, 40-50).

Usage:
  python3 -I experiments/039-comparison-betatetris/band_deficit.py \
      RUNS/039/v39r-comparison.jsonl [--out experiments/039-comparison-betatetris/band_deficit.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BANDS = ("18", "19-28", "29-38", "39+")
CLEARS = ("single", "double", "triple", "tetris")
WEIGHT = {"single": 1, "double": 2, "triple": 3, "tetris": 4}
BASE = {"single": 40, "double": 100, "triple": 300, "tetris": 1200}
# lines threshold that starts each band (reach), and the band's scoring multipliers
START = {"18": 0, "19-28": 130, "29-38": 230, "39+": 330}
END = {"18": 130, "19-28": 230, "29-38": 330}
MULT = {"18": (19, 20), "19-28": (20, 30), "29-38": (30, 40), "39+": (40, 50)}
SETTINGS = ("30hz/normal/high", "30hz/normal/mid")


def band_lines(clears: dict) -> int:
    return sum(WEIGHT[c] * clears[c] for c in CLEARS)


def check_row(r: dict) -> list[str]:
    fails = []
    if band_lines(r["clears"]) != r["lines"]:
        fails.append(f"clears weigh {band_lines(r['clears'])} lines, row says {r['lines']}")
    for c in CLEARS:
        s = sum(r["band_clears"][b][c] for b in BANDS)
        if s != r["clears"][c]:
            fails.append(f"band {c}s sum to {s}, clears say {r['clears'][c]}")
    if sum(r["bands"][b] for b in BANDS) != r["score"]:
        fails.append(f"bands sum to {sum(r['bands'][b] for b in BANDS)}, score {r['score']}")
    cum = 0
    for b in BANDS:
        cum += band_lines(r["band_clears"][b])
        if b in END:
            t = END[b]
            ok = (t <= cum <= t + 3) if r["lines"] >= t else cum == r["lines"]
            if not ok:
                fails.append(f"cumulative lines {cum} at the end of band {b} (game {r['lines']})")
    for b in BANDS:
        base = sum(BASE[c] * r["band_clears"][b][c] for c in CLEARS)
        lo, hi = MULT[b]
        if not lo * base <= r["bands"][b] <= hi * base:
            fails.append(f"band {b} points {r['bands'][b]} outside {lo}-{hi} x {base}")
    extra = r["bands"]["18"] - 19 * sum(BASE[c] * r["band_clears"]["18"][c] for c in CLEARS)
    if r["lines"] >= 130:
        crossing = [BASE[c] for c in CLEARS if r["band_clears"]["18"][c]]
        if extra not in crossing:
            fails.append(f"band 18 extra {extra} is not one of its clears' base values")
    elif extra != 0:
        fails.append(f"band 18 extra {extra} with no crossing")
    return fails


def summarise(rows: list[dict], key: str | None) -> dict:
    n = len(rows)
    if key is None:
        pts = [r["score"] for r in rows]
        clr = [r["clears"] for r in rows]
        reach = 1.0
    else:
        pts = [r["bands"][key] for r in rows]
        clr = [r["band_clears"][key] for r in rows]
        reach = sum(r["lines"] >= START[key] for r in rows) / n
    lines = [band_lines(c) for c in clr]
    by_type = {c: sum(x[c] for x in clr) / n for c in CLEARS}
    n_clears = sum(by_type.values())
    mean_lines = sum(lines) / n
    mean_pts = sum(pts) / n
    return {
        "reach": reach,
        "points": mean_pts,
        "lines": mean_lines,
        "clears": by_type,
        "tetris_share_of_clears": by_type["tetris"] / n_clears if n_clears else None,
        "tetris_share_of_lines": 4 * by_type["tetris"] / mean_lines if mean_lines else None,
        "points_per_line": mean_pts / mean_lines if mean_lines else None,
    }


def their_cum_bounds(s: dict) -> dict:
    """Bounds on BetaTetris's mean cumulative lines at the end of bands 18 / 19-28 /
    29-38, from reach at 130 / 230 / 330 (a game that passed t ends that band at t..t+3
    lines; one that did not ends below t, but at or above the previous threshold if it
    passed that one)."""
    reach = {0: 1.0, 130: s["reach_130"], 230: s["reach_230"], 330: s["reach_330"]}
    out, prev = {}, 0
    for b, t in END.items():
        lo = reach[t] * t + (reach[prev] - reach[t]) * prev
        hi = reach[t] * (t + 3) + (1 - reach[t]) * (t - 1)
        out[b] = (lo, hi)
        prev = t
    return out


def their_band_lines(s: dict) -> dict:
    cum = their_cum_bounds(s)
    out, prev = {}, (0.0, 0.0)
    for b in BANDS:
        cur = cum.get(b, (s["lines_mean"], s["lines_mean"]))
        out[b] = (max(0.0, cur[0] - prev[1]), cur[1] - prev[0])
        prev = cur
    return out


def compare(ours: dict, s: dict) -> dict:
    lines = their_band_lines(s)
    out = {}
    for b in BANDS:
        lo, hi = lines[b]
        pts = s["bands"][b]
        o = ours[b]
        out[b] = {
            "their_points": pts,
            "points_diff": o["points"] - pts,
            "their_lines_bounds": [lo, hi],
            "lines_diff_bounds": [o["lines"] - hi, o["lines"] - lo],
            "their_points_per_line_bounds": [pts / hi, pts / lo] if lo > 0 else [pts / hi, None],
            # deficit at our lines if we had their points per line (bounds), i.e. the
            # part of the difference that points per line explains: lines_ours x dppl
            "ppl_part_bounds": [o["lines"] * (o["points_per_line"] - pts / lo) if lo > 0 else None,
                                o["lines"] * (o["points_per_line"] - pts / hi)],
        }
    out["overall"] = {"their_points": s["mean"], "points_diff": ours["overall"]["points"] - s["mean"],
                      "their_lines": s["lines_mean"],
                      "lines_diff": ours["overall"]["lines"] - s["lines_mean"],
                      "their_points_per_line": s["mean"] / s["lines_mean"]}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("records", type=Path)
    ap.add_argument("--reference", type=Path, default=HERE / "reference" / "betatetris-18f.json")
    ap.add_argument("--out", type=Path, default=HERE / "band_deficit.json")
    a = ap.parse_args()

    raw = a.records.read_bytes()
    rows = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    failures = {}
    for r in rows:
        f = check_row(r)
        if f:
            failures[str(r["seed"])] = f
    meta = {
        "records": str(a.records), "records_sha256": hashlib.sha256(raw).hexdigest(),
        "games": len(rows), "agents": sorted({r["agent"] for r in rows}),
        "tap_hz": sorted({r["tap_hz"] for r in rows}),
        "seeds_file_sha256": sorted({r["seeds_file_sha256"] for r in rows}),
        "versions": sorted({json.dumps(r["versions"], sort_keys=True) for r in rows}),
        "tap_check_failed": sum(not r["tap_check"]["passed"] for r in rows),
        "distinct_seeds": len({r["seed"] for r in rows}),
    }
    ours = {b: summarise(rows, b) for b in BANDS} | {"overall": summarise(rows, None)}
    ref = json.loads(a.reference.read_text())["settings"]
    vs = {k: compare(ours, ref[k]) for k in SETTINGS}
    result = {"meta": meta, "checks": {"rows_checked": len(rows), "rows_failed": len(failures),
                                       "failures": failures},
              "ours": ours, "vs": vs}
    a.out.write_text(json.dumps(result, indent=1) + "\n")

    print(f"{len(rows)} games, {len(failures)} failing the checks; tap checks failed "
          f"{meta['tap_check_failed']}")
    for seed, f in failures.items():
        print(f"  FAIL seed {seed}: " + "; ".join(f))
    print(f"\n{'band':8} {'reach':>7} {'points':>10} {'lines':>7} {'1':>6} {'2':>6} {'3':>6} "
          f"{'4':>6} {'T/clr':>6} {'T/ln':>6} {'pts/ln':>7}")
    for b in (*BANDS, "overall"):
        o = ours[b]
        c = o["clears"]
        print(f"{b:8} {o['reach']:7.2%} {o['points']:10,.0f} {o['lines']:7.2f} "
              f"{c['single']:6.2f} {c['double']:6.2f} {c['triple']:6.2f} {c['tetris']:6.2f} "
              f"{o['tetris_share_of_clears']:6.1%} {o['tetris_share_of_lines']:6.1%} "
              f"{o['points_per_line']:7,.0f}")
    for k in SETTINGS:
        print(f"\nvs {k}: {'their pts':>10} {'diff':>9} {'their lines':>15} {'lines diff':>15} "
              f"{'their pts/ln':>13} {'pts/ln part':>19}")
        for b in BANDS:
            v = vs[k][b]
            lo, hi = v["their_lines_bounds"]
            ppl = v["their_points_per_line_bounds"]
            part = v["ppl_part_bounds"]
            print(f"   {b:24} {v['their_points']:10,.0f} {v['points_diff']:+9,.0f} "
                  f"{lo:7.1f}-{hi:<7.1f} {v['lines_diff_bounds'][0]:+7.1f}..{v['lines_diff_bounds'][1]:+6.1f} "
                  f"{ppl[0]:6,.0f}-{ppl[1]:<6,.0f} {part[0]:+9,.0f}..{part[1]:+8,.0f}")
        v = vs[k]["overall"]
        print(f"   {'overall':24} {v['their_points']:10,.0f} {v['points_diff']:+9,.0f} "
              f"{v['their_lines']:7.1f} {'':7} {v['lines_diff']:+7.1f} {'':8} "
              f"{v['their_points_per_line']:6,.0f}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
