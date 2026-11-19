"""Derive BetaTetris v1.0.0's 20 Hz and 30 Hz, 18-frame table from short-stats.zip.

    python3 -I derive.py <short-stats.zip> <stats.json> <out dir>

Reads the zip in place (nothing is extracted or executed). Each CSV row is
seed, score at 130 lines, at 230, at 330, final score, final lines, clear history
(python/evaluate.py's get_stats: a transition column holds the score after the clear
that reached it, or the final score if the game ended first). Points by band:
18 = s130, 19-28 = s230 - s130, 29-38 = s330 - s230, 39+ = final - s330.
Percentiles are numpy's default (linear), as the repo's step0a.percentile.
"""
import csv, hashlib, io, json, sys, zipfile
from pathlib import Path

import numpy as np

SETTINGS = [(m, a) for m in ("normal", "aggro") for a in ("low", "mid", "high")]
PCTS = (1, 5, 10, 50, 90, 99)


def summarise(rows):
    s130, s230, s330, final, lines = (np.array([int(r[i]) for r in rows], dtype=np.int64)
                                      for i in range(1, 6))
    out = {"games": len(rows), "mean": float(final.mean()),
           "sd": float(final.std(ddof=1)), "sd_ddof0": float(final.std()),
           "se": float(final.std(ddof=1) / np.sqrt(len(rows)))}
    out |= {f"p{p}": float(np.percentile(final, p)) for p in PCTS}
    out["lines_mean"] = float(lines.mean())
    out["lines_median"] = float(np.median(lines))
    out |= {f"reach_{t}": float((lines >= t).mean()) for t in (130, 230, 330, 430)}
    out["bands"] = {"18": float(s130.mean()), "19-28": float((s230 - s130).mean()),
                    "29-38": float((s330 - s230).mean()), "39+": float((final - s330).mean())}
    out["checks"] = {"history_sums_to_lines": all(sum(map(int, r[6].lstrip(":"))) == int(r[5])
                                                  for r in rows),
                     "columns_non_decreasing": bool(np.all((s130 <= s230) & (s230 <= s330)
                                                           & (s330 <= final)))}
    return out


def main(zip_path, stats_path, out_dir):
    out_dir = Path(out_dir)
    zip_bytes = Path(zip_path).read_bytes()
    stats = json.loads(Path(stats_path).read_bytes())
    table, seeds = {}, {}
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        for hz in (20, 30):
            for i, (model, agg) in enumerate(SETTINGS):
                name = f"{model}/{hz}hz-18-{agg}.csv"
                rows = list(csv.reader(io.TextIOWrapper(z.open(name), encoding="ascii")))
                seeds[name] = hashlib.sha256(",".join(r[0] for r in rows).encode()).hexdigest()
                row = summarise(rows) | {"file": name}
                # stats.json lists each key's six settings; match by mean (to 1 point)
                pub = [k for k, s in enumerate(stats[f"{hz}hz_18"]) if abs(s[0][0] - row["mean"]) < 1]
                row["stats_json_index"] = pub[0] if len(pub) == 1 else None
                if len(pub) == 1:
                    row["stats_json_mean_sd"] = stats[f"{hz}hz_18"][pub[0]][0]
                table[f"{hz}hz/{model}/{agg}"] = row
    for hz in (20, 30):
        best = table[f"{hz}hz/normal/high"]["mean"]
        for key, row in table.items():
            if key.startswith(f"{hz}hz/"):
                row["mean_minus_normal_high"] = row["mean"] - best
    result = {"source": {"zip_url": "https://share.adrien.csie.org/betatetris/short-stats.zip",
                         "zip_sha256": hashlib.sha256(zip_bytes).hexdigest(),
                         "zip_bytes": len(zip_bytes),
                         "stats_json_url": "https://betatetris.github.io/btpg/stats.json",
                         "stats_json_sha256": hashlib.sha256(Path(stats_path).read_bytes()).hexdigest(),
                         "downloaded": "2026-11-19",
                         "seed_lists_identical_across_files": len(set(seeds.values())) == 1,
                         "seed_list_sha256": sorted(set(seeds.values()))},
              "columns": "seed, s130, s230, s330, final score, lines, history",
              "percentiles": "numpy linear", "sd": "ddof=1 (sd_ddof0 matches stats.json)",
              "settings": table}
    (out_dir / "betatetris-18f.json").write_text(json.dumps(result, indent=1) + "\n")
    f = lambda x: f"{x:,.0f}"
    lines = ["| setting | mean | vs Normal/high | sd | p1 | p5 | p10 | p50 | p90 | p99 | lines | "
             "reach 130 | reach 230 | reach 330 | 18 | 19-28 | 29-38 | 39+ |",
             "|---" * 18 + "|"]
    for key, r in table.items():
        b = r["bands"]
        lines.append("| " + " | ".join([key, f(r["mean"]), f"{r['mean_minus_normal_high']:+,.0f}",
                     f(r["sd"])] + [f(r[f"p{p}"]) for p in PCTS] + [f"{r['lines_mean']:.1f}"]
                     + [f"{100 * r[f'reach_{t}']:.2f}%" for t in (130, 230, 330)]
                     + [f(b[k]) for k in ("18", "19-28", "29-38", "39+")]) + " |")
    (out_dir / "betatetris-18f.md").write_text(
        "# BetaTetris v1.0.0, 18-frame reaction (derived)\n\n"
        f"From short-stats.zip (sha256 `{result['source']['zip_sha256']}`), 5,001 TetrisGYMv5 "
        "seeds a setting; made by `derive.py`. Points by band are means of the "
        "transition-score columns' differences.\n\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
