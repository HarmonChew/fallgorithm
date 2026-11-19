"""Experiment 039: BetaTetris's clear mix by line band, measured from its per-game history.

Read-only analysis (no games). Section 7 (`band_deficit.py`) could only bound BetaTetris's
lines per band and could not see its clears by type; this decodes every game's clear
history in short-stats.zip instead.

Parsing is `reference/derive.py`'s: the zip is read in place, each CSV row is seed, s130,
s230, s330, final score, lines, history, and history is ':' followed by one digit (1-4)
per line clear, in order. Each clear is replayed from 0 lines at level 18:

  * its band is set by the lines *before* it (< 130: 18, < 230: 19-28, < 330: 29-38,
    else 39+), which is the band of the piece's spawn level, as our rows' ``band_clears``;
  * it scores base (40/100/300/1200) x (level after the clear + 1), where the level after
    the clear is 18 below 130 lines and 19 + (lines - 130) // 10 from 130 on (the clear
    that crosses 130 scores at level 19, as band_deficit.py's check of our rows shows).

A game is included only if the replay reproduces all five CSV numbers: lines, final score,
and s130/s230/s330 (each the score after the clear that reached the threshold, or the final
score if the game ended first, as derive.py documents). Any other game is excluded and
counted; none is repaired.

Ours: the ``band_clears`` and ``bands`` of an ``experiment039 play`` jsonl (v39r at 30 Hz,
v36 at 20 Hz). A file still being written is read once into memory; a trailing line without
its newline is ignored and counted.

Means are over every game (a game that never reaches a band adds 0), as derive.py's and
band_deficit.py's are. Points per line is mean band points / mean band lines.

  python3 -I experiments/039-comparison-betatetris/clear_mix.py \
      ~/projects/reference/betatetris-stats-v1.0.0/short-stats.zip \
      --ours 30=runs/039/v39r-comparison.jsonl --ours 20=runs/039/v36-comparison.jsonl
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED_ZIP_SHA256 = "2610fbf54d301884ef7f5bee0eb2f5fe90e62a7746a579e2f5eeb22bdbebe383"
BANDS = ("18", "19-28", "29-38", "39+")
CLEARS = ("single", "double", "triple", "tetris")
WEIGHT = dict(zip(CLEARS, (1, 2, 3, 4)))
BASE = dict(zip(CLEARS, (40, 100, 300, 1200)))
BY_DIGIT = dict(zip("1234", CLEARS))
THRESHOLDS = (130, 230, 330)
SETTINGS = [(m, a) for m in ("normal", "aggro") for a in ("low", "mid", "high")]
START = dict(zip(BANDS, (0, *THRESHOLDS)))


def band_of(lines_before: int) -> str:
    for b, t in zip(BANDS, THRESHOLDS):
        if lines_before < t:
            return b
    return BANDS[-1]


def level_after(lines: int) -> int:
    return 18 if lines < 130 else 19 + (lines - 130) // 10


def replay(history: str) -> dict:
    """Band clears, band points, lines, score and the transition columns of one game."""
    if not history.startswith(":") or any(ch not in BY_DIGIT for ch in history[1:]):
        raise ValueError(f"unexpected history {history[:40]!r}")
    band_clears = {b: dict.fromkeys(CLEARS, 0) for b in BANDS}
    band_points = dict.fromkeys(BANDS, 0)
    lines = score = 0
    trans = {}
    for ch in history[1:]:
        c = BY_DIGIT[ch]
        b = band_of(lines)
        lines += WEIGHT[c]
        pts = BASE[c] * (level_after(lines) + 1)
        score += pts
        band_clears[b][c] += 1
        band_points[b] += pts
        for t in THRESHOLDS:
            if t not in trans and lines >= t:
                trans[t] = score
    return {"band_clears": band_clears, "bands": band_points, "lines": lines, "score": score,
            "trans": [trans.get(t, score) for t in THRESHOLDS]}


def mismatches(row: list[str], g: dict) -> list[str]:
    s130, s230, s330, final, lines = (int(x) for x in row[1:6])
    out = []
    if g["lines"] != lines:
        out.append(f"lines {g['lines']} != {lines}")
    if g["score"] != final:
        out.append(f"score {g['score']} != {final}")
    for t, got, want in zip(THRESHOLDS, g["trans"], (s130, s230, s330)):
        if got != want:
            out.append(f"s{t} {got} != {want}")
    return out


def mean_se(xs: list[float]) -> tuple[float, float]:
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else float("nan")
    return m, sd / math.sqrt(n)


def summarise(games: list[dict]) -> dict:
    """Per band and overall: reach, points, lines, clears by type, shares, points per line."""
    n = len(games)
    out = {}
    for key in (*BANDS, "overall"):
        if key == "overall":
            clr = [{c: sum(g["band_clears"][b][c] for b in BANDS) for c in CLEARS} for g in games]
            pts = [g["score"] for g in games]
            reach = 1.0
        else:
            clr = [g["band_clears"][key] for g in games]
            pts = [g["bands"][key] for g in games]
            reach = sum(g["lines"] >= START[key] for g in games) / n
        lns = [sum(WEIGHT[c] * x[c] for c in CLEARS) for x in clr]
        by_type = {c: sum(x[c] for x in clr) / n for c in CLEARS}
        n_clears = sum(by_type.values())
        lines, lines_se = mean_se(lns)
        points, points_se = mean_se(pts)
        out[key] = {
            "reach": reach, "points": points, "points_se": points_se,
            "lines": lines, "lines_se": lines_se, "clears": by_type,
            "lines_by_type": {c: WEIGHT[c] * by_type[c] for c in CLEARS},
            "tetris_share_of_clears": by_type["tetris"] / n_clears if n_clears else None,
            "tetris_share_of_lines": 4 * by_type["tetris"] / lines if lines else None,
            "points_per_line": points / lines if lines else None,
        }
    return out


def diff(ours: dict, theirs: dict) -> dict:
    """ours - theirs per band, and the points difference split exactly into a lines part
    (lines diff x their points/line) and a points-per-line part (our lines x ppl diff)."""
    out = {}
    for key in (*BANDS, "overall"):
        o, t = ours[key], theirs[key]
        d = {"points": o["points"] - t["points"], "lines": o["lines"] - t["lines"],
             "clears": {c: o["clears"][c] - t["clears"][c] for c in CLEARS},
             "reach": o["reach"] - t["reach"]}
        for k in ("tetris_share_of_clears", "tetris_share_of_lines", "points_per_line"):
            d[k] = (o[k] - t[k]) if o[k] is not None and t[k] is not None else None
        if t["points_per_line"] is not None and d["points_per_line"] is not None:
            d["lines_part"] = d["lines"] * t["points_per_line"]
            d["points_per_line_part"] = o["lines"] * d["points_per_line"]
        out[key] = d
    return out


def read_theirs(zip_path: Path) -> tuple[dict, dict]:
    raw = zip_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != EXPECTED_ZIP_SHA256:
        raise SystemExit(f"zip sha256 {sha} is not the expected {EXPECTED_ZIP_SHA256}")
    settings = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for hz in (20, 30):
            for model, agg in SETTINGS:
                name = f"{model}/{hz}hz-18-{agg}.csv"
                rows = list(csv.reader(io.TextIOWrapper(z.open(name), encoding="ascii")))
                games, excluded = [], {}
                for r in rows:
                    g = replay(r[6])
                    bad = mismatches(r, g)
                    if bad:
                        excluded[r[0]] = bad
                    else:
                        games.append(g)
                settings[f"{hz}hz/{model}/{agg}"] = {
                    "file": name, "games_parsed": len(rows), "games_included": len(games),
                    "games_excluded": len(excluded), "excluded": excluded,
                    "seed_list_sha256": hashlib.sha256(",".join(r[0] for r in rows).encode()).hexdigest(),
                    "bands": summarise(games) if games else None}
    return {"zip": str(zip_path), "zip_sha256": sha, "zip_bytes": len(raw)}, settings


def read_ours(path: Path) -> tuple[dict, dict]:
    raw = path.read_bytes()  # one read: the file may still be growing
    text = raw.decode()
    complete, _, partial = text.rpartition("\n")
    rows = [json.loads(line) for line in complete.splitlines() if line.strip()]
    games = [{"band_clears": r["band_clears"], "bands": r["bands"], "lines": r["lines"],
              "score": r["score"]} for r in rows]
    fails = {}
    for r in rows:
        f = []
        if sum(WEIGHT[c] * r["band_clears"][b][c] for b in BANDS for c in CLEARS) != r["lines"]:
            f.append("band clears do not weigh to lines")
        if sum(r["bands"].values()) != r["score"]:
            f.append("bands do not sum to score")
        if f:
            fails[str(r["seed"])] = f
    meta = {"records": str(path), "bytes_read": len(raw),
            "sha256_of_bytes_read": hashlib.sha256(raw).hexdigest(),
            "rows": len(rows), "partial_trailing_line_ignored": bool(partial.strip()),
            "distinct_seeds": len({r["seed"] for r in rows}),
            "agents": sorted({r["agent"] for r in rows}), "tap_hz": sorted({r["tap_hz"] for r in rows}),
            "seeds_file_sha256": sorted({r["seeds_file_sha256"] for r in rows}),
            "versions": sorted({json.dumps(r["versions"], sort_keys=True) for r in rows}),
            "tap_check_failed": sum(not r["tap_check"]["passed"] for r in rows),
            "rows_failing_checks": len(fails), "failures": fails}
    return meta, summarise(games)


def print_table(title: str, s: dict) -> None:
    print(f"\n{title}")
    print(f"  {'band':8} {'reach':>7} {'points':>10} {'lines':>7} {'1':>6} {'2':>6} {'3':>6} "
          f"{'4':>6} {'T/clr':>6} {'T/ln':>6} {'pts/ln':>7}")
    for b in (*BANDS, "overall"):
        o = s[b]
        c = o["clears"]
        pct = lambda x: f"{x:6.1%}" if x is not None else f"{'-':>6}"
        ppl = f"{o['points_per_line']:7,.0f}" if o["points_per_line"] is not None else f"{'-':>7}"
        print(f"  {b:8} {o['reach']:7.2%} {o['points']:10,.0f} {o['lines']:7.2f} "
              f"{c['single']:6.2f} {c['double']:6.2f} {c['triple']:6.2f} {c['tetris']:6.2f} "
              f"{pct(o['tetris_share_of_clears'])} {pct(o['tetris_share_of_lines'])} {ppl}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("zip", type=Path)
    ap.add_argument("--ours", action="append", default=[],
                    help="HZ=path to an experiment039 play jsonl (repeatable)")
    ap.add_argument("--out", type=Path, default=HERE / "clear_mix.json")
    a = ap.parse_args()

    source, theirs = read_theirs(a.zip)
    print(f"short-stats.zip sha256 {source['zip_sha256']}")
    for k, s in theirs.items():
        print(f"  {k:20} parsed {s['games_parsed']}, included {s['games_included']}, "
              f"excluded {s['games_excluded']}")
        for seed, bad in list(s["excluded"].items())[:5]:
            print(f"    excluded seed {seed}: " + "; ".join(bad))
    for k, s in theirs.items():
        if s["bands"]:
            print_table(f"BetaTetris {k} ({s['games_included']} games)", s["bands"])

    ours = {}
    for spec in a.ours:
        hz, _, path = spec.partition("=")
        meta, summ = read_ours(Path(path))
        vs = {k: diff(summ, theirs[k]["bands"]) for k in (f"{hz}hz/normal/high", f"{hz}hz/normal/mid")}
        ours[f"{hz}hz"] = {"meta": meta, "bands": summ, "vs": vs}
        print_table(f"ours {meta['agents']} at {hz} Hz ({meta['rows']} games, "
                    f"{meta['rows_failing_checks']} failing checks)", summ)
        for k, v in vs.items():
            print(f"  ours - {k}: {'points':>9} {'lines':>7} {'T/ln':>7} {'pts/ln':>7} "
                  f"{'lines part':>11} {'ppl part':>9}")
            for b in (*BANDS, "overall"):
                d = v[b]
                tl = f"{100 * d['tetris_share_of_lines']:+6.1f}pp" if d["tetris_share_of_lines"] is not None else "-"
                pl = f"{d['points_per_line']:+7,.0f}" if d["points_per_line"] is not None else "-"
                lp = f"{d['lines_part']:+11,.0f}" if "lines_part" in d else "-"
                pp = f"{d['points_per_line_part']:+9,.0f}" if "points_per_line_part" in d else "-"
                print(f"    {b:28} {d['points']:+9,.0f} {d['lines']:+7.2f} {tl:>8} {pl:>7} {lp:>11} {pp:>9}")

    result = {"source": source,
              "method": "history replayed from 0 lines at level 18; clear band from lines before "
                        "it; score base x (level after the clear + 1); a game is included only if "
                        "lines, final score and s130/s230/s330 all reproduce",
              "theirs": theirs, "ours": ours}
    a.out.write_text(json.dumps(result, indent=1) + "\n")
    print(f"\nwrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
