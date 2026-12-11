"""Build the whitepaper's data (docs/static/data/) from the committed experiment records.

    .venv/bin/python scripts/build_whitepaper_data.py [--arena ../block-stack-arena]

Writes:

* ``summary.json``: every number the charts draw: the record progression (each record's
  held-out mean, read from its experiment's own result file), both record agents'
  2,000-game ``comparison`` summaries against every BetaTetris v1.0.0 setting of their
  speed (``experiment039.summary`` and ``bootstrap_vs_reference``, the functions 039 and
  041 used), points and Tetris share by level band, and the 040-057 closed experiments'
  measured effects (``CLOSED``: each cites the note it comes from; the whitepaper audit
  checks each against it).
* ``comparison-20hz.csv`` / ``comparison-30hz.csv``: one row a game of the two
  ``comparison`` runs (``runs/039/v36-comparison.jsonl``, ``runs/041eval/
  comparison-d3v18.jsonl``; runs/ is not committed, so these CSVs are the retained copy).
* ``games.json``: the demo games, each one's controller input (one byte a frame, gzipped,
  base64) with its seed and the final score, lines and state hash the replay must reach.
  Four are Block Stack Arena's recordings of the two record agents (same engine,
  ``npm run verify``), two are a held-out seed played by ``v39r`` (031b's stored game) and
  by ``d3v18`` (``docs/static/data/sources/d3v18-heldout-36234.json``, replayed by
  ``block-stack-arena/tools/make_bots.py``'s ``record_game`` at fallgorithm 5cb6fb5 and
  checked against 041's held-out row).

Stops on any number that does not match the figure the experiment notes state.
"""

from __future__ import annotations

import argparse
import base64
import csv
import gzip
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from block_stack_ai import experiment039 as e39  # noqa: E402

EXP = ROOT / "experiments"
OUT = ROOT / "docs" / "static" / "data"
BANDS = ("18", "19-28", "29-38", "39+")


def load(path: Path):
    return json.loads(path.read_text())


def dig(data, path: str):
    for key in path.split("."):
        data = data[key]
    return data


# (format, experiment, agent, what changed, file, key path, games, seeds, the note's figure)
PROGRESSION = [
    ("30", "008", "bench_plan", "006's hand evaluation under the benchmark limits",
     "008-benchmark-format/result.json", None, 300, "008's 300", 411_676),
    ("30", "009", "tuned_plan", "CEM-tuned evaluation weights",
     "009-cem-score/result.json", "tuned_plan.score.mean", 300, "008's 300", 590_203),
    ("30", "010", "reach_plan", "complete input-limited reachability",
     "010-complete-reach/result.json", "reach_plan.score.mean", 300, "008's 300", 607_113),
    ("30", "012", "cem", "native C++ search, CEM re-tuned",
     "012-native-cem/result.json", "heldout.cem.score.mean", 1000, "012 held-out", 993_477),
    ("30", "013", "deep", "one more piece of search",
     "013-deeper-search/result.json", "heldout.deep.score.mean", 1000, "012 held-out", 1_137_882),
    ("30", "014", "points", "real points instead of a proxy",
     "014-real-points/result.json", "heldout.points.score.mean", 1000, "012 held-out", 1_260_573),
    ("30", "015", "fast_deep", "faster commit search, deeper",
     "015-fast-commit/result.json", "heldout.fast_deep.score.mean", 1000, "012 held-out", 1_360_503),
    ("30", "016", "rollout", "rollouts at the adjust",
     "016-rollouts/result.json", "heldout.rollout.score.mean", 1000, "012 held-out", 1_545_389),
    ("30", "017", "commit_rollout", "rollouts at the commit too",
     "017-commit-rollouts/result.json", "heldout.commit_rollout.score.mean", 1000,
     "012 held-out", 1_799_692),
    ("30", "025", "v_h29", "value network (023) to level 28, 017 after",
     "025-hybrids/heldout.json", "summary.v_h29.mean_score", 1000, "012 held-out", 1_835_513),
    ("30", "026", "d3_d1b_k8", "expectimax commit from 29, deeper adjust",
     "026-deeper-v/heldout.json", "summary.d3_d1b_k8.mean_score", 1000, "012 held-out", 2_071_704),
    ("30", "027", "e29_k4", "two unknown pieces at the commit from 29",
     "027-deeper-39/heldout.json", "summary.e29_k4.mean_score", 1000, "012 held-out", 2_132_514),
    ("30", "029", "v39", "search-taught network for 320+ lines (V39)",
     "029-v39-search-taught/heldout.json", "summary.v39.mean_score", 1000, "012 held-out", 2_315_238),
    ("30", "030", "v29", "search-taught network for 230-319 (V29)",
     "030-v29-search-taught/heldout.json", "summary.v29.mean_score", 1000, "012 held-out", 2_346_354),
    ("30", "031b", "v39r", "V39 re-taught on v29's own games (V39')",
     "031-v39-retuned-cap/heldout.json", "summary.v39r.mean_score", 1000, "012 held-out", 2_409_955),
    ("30", "041", "d3v18", "035's search from level 18 + 032's V18",
     "041-30hz-deeper-search/record_heldout.json", "mean_score", 1000, "012 held-out", 2_567_392),
    ("20", "033", "v39r20", "the 30 Hz record played at 20 Hz",
     "033-v29-20hz/heldout.json", "summary.v39r20.mean_score", 1000, "012 held-out", 1_489_605),
    ("20", "033", "v29r20", "V29 re-taught under 20 Hz reach",
     "033-v29-20hz/heldout.json", "summary.v29r20.mean_score", 1000, "012 held-out", 1_710_180),
    ("20", "035b", "v29r20d", "deeper search from level 18",
     "035-20hz-search-probes/heldout.json", "style.v29r20d.mean_score", 1000, "012 held-out",
     1_854_852),
    ("20", "036", "v36", "V18 and V29 re-taught under that search",
     "036-20hz-full-reteach/heldout.json", "style.v36.mean_score", 1000, "012 held-out", 1_915_044),
]

# The closed experiments after the records (040-057): the measured effect each was judged
# on, from its own notes. ``points`` is a paired points-a-game effect with its 95% interval
# where the note gives one; the others are judged on another scale.
CLOSED = [
    {"id": "040 d3w", "format": "20", "what": "wider third piece (4 roots, k 4) from 29",
     "points": -8_297, "low": -22_911, "high": 6_632, "games": 500, "bar": 15_000,
     "source": "experiments/040-wide-search/notes.md"},
    {"id": "040 d3e", "format": "20", "what": "third unknown piece from level 18",
     "points": 993, "low": -23_696, "high": 25_966, "games": 500, "bar": 15_000,
     "source": "experiments/040-wide-search/notes.md"},
    {"id": "045", "format": "20", "what": "exact-reach safety rule (free look, projected)",
     "points": 2_783.5, "low": None, "high": None, "games": None, "bar": 15_000,
     "source": "experiments/045-safe-free-look/notes.md"},
    {"id": "046 d3w", "format": "30", "what": "wider third piece at 30 Hz",
     "points": 8_472, "low": -20_221, "high": 37_270, "games": 500, "bar": 15_000,
     "source": "experiments/046-wide-search-30hz/notes.md"},
    {"id": "047", "format": "20", "what": "30 Hz V29 at 230-319 in v36 (more Tetrises)",
     "points": -241_405, "low": -268_911, "high": -213_531, "games": 500, "bar": 15_000,
     "source": "experiments/047-20hz-mid-swap/notes.md"},
    {"id": "057", "format": "20", "what": "guarded spatial V18 frontier",
     "points": -18_035, "low": -97_772, "high": 58_621, "games": 100, "bar": 15_000,
     "source": "experiments/057-v18-calibration/notes.md"},
    {"id": "056b", "format": "20", "what": "spatial ConvNet V18 (unguarded)",
     "points": -1_895_993, "low": None, "high": None, "games": None, "bar": 15_000,
     "source": "PLAN.md section 3 (056b probe)"},
]


def check_note(path: str, *figures: str) -> None:
    text = (ROOT / path).read_text()
    for figure in figures:
        if figure not in text:
            raise ValueError(f"{path} does not state {figure!r}")


def progression() -> list[dict]:
    rows = []
    for fmt, exp, agent, what, rel, key, games, seeds, stated in PROGRESSION:
        data = load(EXP / rel)
        if key is None:  # 008: the 30 Hz / 300 ms format's row
            row = next(f for f in data["formats"]
                       if f["format"] == {"tap_hz": 30, "reaction_ms": 300})
            mean, n = row["score"]["mean"], row["games"]
        else:
            mean = dig(data, key)
            n = games
        if int(mean + 0.5) != stated:  # half up, as the notes round
            raise ValueError(f"{rel} {key}: {mean} is not the noted {stated}")
        rows.append({"format": fmt, "experiment": exp, "agent": agent, "change": what,
                     "mean": round(mean, 2), "games": n, "seeds": seeds, "source": f"experiments/{rel}"})
    return rows


def read_rows(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if len(rows) != 2000 or len({r["seed"] for r in rows}) != 2000:
        raise ValueError(f"{path}: not 2,000 distinct games")
    return sorted(rows, key=lambda r: r["seed"])


def tetris_share(rows: list[dict]) -> dict[str, float]:
    """Per band: 4 x mean Tetrises / mean lines (039's clear_mix.py)."""
    out = {}
    for band in BANDS:
        tetrises = statistics.fmean(r["band_clears"][band]["tetris"] for r in rows)
        lines = statistics.fmean(sum(n * r["band_clears"][band][k]
                                     for k, n in e39.CLEARS.items()) for r in rows)
        out[band] = 4 * tetrises / lines if lines else 0.0
    return out


def comparison(agent: str, rows: list[dict], reference: dict, mix: dict) -> dict:
    speed = f"{rows[0]['tap_hz']}hz"
    mine = e39.summary(rows)
    score = [r["score"] for r in rows]
    versus = {}
    for name, theirs in reference["settings"].items():
        if name.startswith(speed + "/"):
            versus[name] = {k: theirs[k] for k in ("mean", "se", "sd", "p1", "p5", "p10", "p50",
                                                   "p90", "p99", "lines_mean", "reach_130",
                                                   "reach_230", "reach_330", "reach_430",
                                                   "bands")} \
                | {"difference": e39.bootstrap_vs_reference(score, theirs["mean"], theirs["se"])} \
                | {"tetris_share": {b: mix["theirs"][name]["bands"][b]["tetris_share_of_lines"]
                                    for b in BANDS}}
    return {"agent": agent, "speed": speed, "summary": mine,
            "reach_430": sum(r["lines"] >= 430 for r in rows) / len(rows),
            "reach_level_39": sum(r["level"] >= 39 for r in rows) / len(rows),
            "tetris_share": tetris_share(rows), "versus": versus}


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as handle:
        out = csv.writer(handle)
        out.writerow(["seed", "score", "lines", "level", "stopping_reason",
                      *(f"points_{b}" for b in BANDS),
                      "singles", "doubles", "triples", "tetrises", "wall_seconds"])
        for r in rows:
            c = r["clears"]
            out.writerow([r["seed"], r["score"], r["lines"], r["level"], r["stopping_reason"],
                          *(r["bands"][b] for b in BANDS),
                          c["single"], c["double"], c["triple"], c["tetris"], r["wall_seconds"]])


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def games(arena: Path) -> list[dict]:
    bots = arena / "public" / "bots"
    index = load(bots / "index.json")
    if index["engine"] != "block-stack 4d46782" or index["fallgorithm"] != "5cb6fb5":
        raise ValueError(f"{bots}/index.json is not the 5cb6fb5 recording")
    recorded = {key: {g["seed"]: g for g in index["games"][key]}
                for key in ("18/master", "18/fallgorithm")}

    def arena_game(key: str, seed: int, title: str, about: str, agent: str, hz: int) -> dict:
        game = recorded[key][seed]
        raw = (bots / key / f"{seed}.bin").read_bytes()
        return {"id": f"{agent}-{seed}", "title": title, "about": about, "agent": agent,
                "tap_hz": hz, "level": 18, "seed": seed, "score": game["score"],
                "lines": game["lines"], "frames": game["frames"], "hash": game["hash"],
                "end": game["end"], "source": f"block-stack-arena public/bots/{key}/{seed}.bin",
                "inputs": b64(raw)}

    d3 = recorded["18/fallgorithm"]
    v36 = recorded["18/master"]
    best_d3 = max(d3.values(), key=lambda g: g["score"])["seed"]
    best_v36 = max(v36.values(), key=lambda g: g["score"])["seed"]
    # the killscreen autopsy: a v36 game that dies at 29-38 (230-319 lines), its median one
    died = sorted((g for g in v36.values() if 230 <= g["lines"] < 320 and g["end"] == "game_over"),
                  key=lambda g: g["score"])
    autopsy = died[len(died) // 2]["seed"]
    out = [
        arena_game("18/fallgorithm", best_d3, "d3v18 at 30 Hz: its best game",
                   "The 30 Hz record agent's highest score of Block Stack Arena's 100 recordings.",
                   "d3v18", 30),
        arena_game("18/master", best_v36, "v36 at 20 Hz: its best game",
                   "The 20 Hz record agent's highest score of the same 100 seeds.", "v36", 20),
        arena_game("18/master", autopsy, "v36 at 20 Hz: a top-out at 230-319 lines",
                   "The median by score of v36's games that top out between 230 and 319 lines "
                   "(levels 29-37), where most of its games that end before level 39 are lost.", "v36", 20),
    ]
    # the contrast: one held-out seed played by v39r (031b) and by d3v18 (041)
    seed = 36234
    stored = load_gz(EXP / "031-v39-retuned-cap" / "games" / "heldout-v39r.json.gz")
    v39r = next(e for e in stored["episodes"] if e["seed"] == seed)
    d3game = load(OUT / "sources" / f"d3v18-heldout-{seed}.json")
    row = next(json.loads(line) for line in (ROOT / "runs" / "041eval" / "heldout-d3v18.jsonl")
               .read_text().splitlines() if f'"seed":{seed},' in line)
    if (d3game["score"], d3game["final_state_hash"]) != (row["score"], row["final_state_hash"]):
        raise ValueError("the d3v18 contrast game is not 041's held-out game")
    result = v39r["result"]
    out.append({"id": f"v39r-{seed}", "title": "v39r at 30 Hz (record before 041)",
                "about": "031b's record agent on a held-out seed: 027's shallower search before "
                         "level 29 and 023's v15 network below 230 lines.",
                "agent": "v39r", "tap_hz": 30, "level": 18, "seed": seed,
                "score": result["score"], "lines": result["lines"], "frames": result["frames"],
                "hash": result["final_state_hash"], "end": result["stopping_reason"],
                "source": "experiments/031-v39-retuned-cap/games/heldout-v39r.json.gz",
                "inputs": b64(gzip.compress(base64.b64decode(v39r["inputs"]), 9, mtime=0))})
    out.append({"id": f"d3v18-{seed}", "title": "d3v18 at 30 Hz, same start state",
                "about": "The same seed under 041's record agent: 035's search from level 18 and "
                         "032's V18. Almost the same lines (431 against 432): +217k before level 29 (51 "
                         "Tetrises against 41) and +114k at 29-38, giving back 175k at 39+.",
                "agent": "d3v18", "tap_hz": 30, "level": 18, "seed": seed,
                "score": d3game["score"], "lines": d3game["lines"], "frames": d3game["frames"],
                "hash": d3game["final_state_hash"], "end": row["stopping_reason"],
                "source": f"docs/static/data/sources/d3v18-heldout-{seed}.json",
                "inputs": d3game["inputs_gzip_b64"]})
    return out


def load_gz(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--arena", type=Path, default=ROOT.parent / "block-stack-arena")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    reference = load(EXP / "039-comparison-betatetris" / "reference" / "betatetris-18f.json")
    mix = load(EXP / "039-comparison-betatetris" / "clear_mix.json")
    v36 = read_rows(ROOT / "runs" / "039" / "v36-comparison.jsonl")
    d3 = read_rows(ROOT / "runs" / "041eval" / "comparison-d3v18.jsonl")
    if {r["agent"] for r in v36} != {"v36"} or {r["agent"] for r in d3} != {"d3v18"}:
        raise ValueError("comparison rows of another agent")
    if [r["seed"] for r in v36] != [r["seed"] for r in d3]:
        raise ValueError("the two comparison runs are not on the same seeds")
    for item in CLOSED:
        if item["source"].startswith("experiments/"):
            check_note(item["source"], f"{abs(item['points']):,}".rstrip("0").rstrip("."))
    summary = {
        "about": "Generated by scripts/build_whitepaper_data.py; every number cites its source.",
        "progression": progression(),
        "comparison": {"20": comparison("v36", v36, reference, mix),
                       "30": comparison("d3v18", d3, reference, mix)},
        "betatetris_source": reference["source"],
        "closed": CLOSED,
    }
    for fmt, expected in (("20", (1_928_637, 48_795)), ("30", (2_580_785, 118_546))):
        c = summary["comparison"][fmt]
        got = (round(c["summary"]["mean"]),
               round(c["versus"][f"{fmt}hz/normal/high"]["difference"]["mean"]))
        if got != expected:
            raise ValueError(f"{fmt} Hz comparison {got} is not the noted {expected}")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    write_csv(OUT / "comparison-20hz.csv", v36)
    write_csv(OUT / "comparison-30hz.csv", d3)
    (OUT / "games.json").write_text(json.dumps({"engine": "block-stack 4d46782",
                                                "games": games(args.arena)}) + "\n")
    for fmt in ("20", "30"):
        c = summary["comparison"][fmt]
        d = c["versus"][f"{fmt}hz/normal/high"]["difference"]
        print(f"{fmt} Hz {c['agent']}: mean {c['summary']['mean']:,.0f}, vs BetaTetris "
              f"Normal/high {d['mean']:+,.0f} (95% {d['ci95_low']:+,.0f}..{d['ci95_high']:+,.0f})")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
