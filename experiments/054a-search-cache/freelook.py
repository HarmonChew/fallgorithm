"""054A free look: how often NetSearcher re-values a board within one decision, and what
exact per-decision caches would save (predeclared.md, 59f5d77).

    # 1. the instrumented library (profile.patch on a scratch copy of native/)
    rm -rf runs/054a && mkdir -p runs/054a && cp -r native runs/054a/native-profile
    patch -p2 -d runs/054a/native-profile < experiments/054a-search-cache/profile.patch
    cmake -S runs/054a/native-profile -B runs/054a/build -DCMAKE_BUILD_TYPE=Release \
        -DBLOCK_STACK_ROOT=$(realpath ../block-stack)
    cmake --build runs/054a/build --target fallgorithm_native --parallel
    # 2. play and profile (8 d3v18 games on probe B, 8 v36 games on probe A)
    PYTHONPATH=src .venv/bin/python experiments/054a-search-cache/freelook.py play --jobs 16
    # 3. the projection and the gate
    PYTHONPATH=src .venv/bin/python experiments/054a-search-cache/freelook.py report

Each game runs in its own process with FALLGORITHM_NATIVE_LIB set to the instrumented
library, through the records' own game functions (experiment041._game for d3v18,
experiment040._game with experiment036.search() for v36), and must end on its stored score
and lines. Profiles go to runs/054a/profile/<agent>-<seed>.json.
"""

from __future__ import annotations

import argparse
import ctypes
import gzip
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "runs" / "054a" / "build" / "libfallgorithm_native.so"
OUT = ROOT / "runs" / "054a" / "profile"
HERE = Path(__file__).resolve().parent
GAMES = 8
OVERHEAD_NS = 100.0  # per lookup per tier (predeclared)
BANDS = ("18", "19-28", "29-38", "39+")

# tier sets: name -> (value-call tiers, reach tier)
#   'val' ValCache 65,536; 'c4'/'c16' ColCache alone; 'val+c4'/'val+c16' ColCache on Val misses
SETS = {
    "val": ("val", False),
    "c16": ("c16", False),
    "val+c4": ("val+c4", False),
    "val+c16": ("val+c16", False),
    "reach": (None, True),
    "val+reach": ("val", True),
    "val+c16+reach": ("val+c16", True),
}


def jobs() -> list[tuple[str, int]]:
    b = json.loads((ROOT / "runs" / "041" / "probe_b_seeds.json").read_text())["seeds"][:GAMES]
    from block_stack_ai import experiment036 as e36
    a = e36.probe_seeds("A")[:GAMES]
    return [("d3v18", s) for s in b] + [("v36", s) for s in a]


def stored() -> dict[tuple[str, int], tuple[int, int]]:
    out = {}
    for line in (ROOT / "runs" / "041" / "b_d3v18.jsonl").read_text().splitlines():
        row = json.loads(line)
        out[("d3v18", row["seed"])] = (row["score"], row["lines"])
    from block_stack_ai import experiment040 as e40
    for seed, ep in e40.stored().items():
        out[("v36", seed)] = (ep["result"]["score"], ep["result"]["lines"])
    return out


def _play(job: tuple[str, int]) -> dict:
    agent, seed = job
    os.environ["FALLGORITHM_NATIVE_LIB"] = str(LIB)
    from block_stack_ai import native
    lib = native.load()
    lib.fn_profile_reset.restype = None
    lib.fn_profile_dump.argtypes = [ctypes.c_char_p]
    lib.fn_profile_dump.restype = ctypes.c_int
    lib.fn_profile_reset()
    if agent == "d3v18":
        from block_stack_ai import experiment041 as e41
        played = e41._game(seed, "d3v18")
    else:
        from block_stack_ai import experiment036 as e36, experiment040 as e40
        played = e40._game(seed, e36.search())
    path = OUT / f"{agent}-{seed}.json"
    if lib.fn_profile_dump(str(path).encode()) != 0:
        raise RuntimeError(f"profile dump failed: {path}")
    prof = json.loads(path.read_text())
    prof.update(agent=agent, seed=seed, score=played["score"], lines=played["lines"])
    path.write_text(json.dumps(prof))
    return prof


def play(n_jobs: int) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs() if not (OUT / f"{j[0]}-{j[1]}.json").exists()]
    with Pool(n_jobs) as pool:
        for prof in pool.imap_unordered(_play, todo):
            print(prof["agent"], prof["seed"], prof["score"], prof["lines"], flush=True)


def _sum(profs: list[dict]) -> dict:
    keys = [k for k in profs[0]["cells"][0] if k not in ("band", "adjust")]
    cells = [{k: 0 for k in keys} for _ in range(8)]
    for p in profs:
        for i, c in enumerate(p["cells"]):
            for k in keys:
                cells[i][k] += c[k]
    return {"span": sum(p["span"] for p in profs), "book": sum(p["book"] for p in profs),
            "cells": cells}


def _saved(cells: list[dict], tiers: str | None, reach: bool, cyc_per_ns: float) -> tuple[float, float]:
    """(cycles saved, overhead cycles) over ``cells``."""
    saved = over = 0.0
    per = OVERHEAD_NS * cyc_per_ns
    for c in cells:
        if tiers == "val":
            saved += c["v_hit_cycles"]; over += per * c["v_calls"]
        elif tiers == "c16":
            saved += c["c16_saved"]; over += per * c["v_calls"]
        elif tiers in ("val+c4", "val+c16"):
            n = tiers[4:]
            saved += c["v_hit_cycles"] + c[f"v{n}_saved"]
            over += per * (c["v_calls"] + c["vc16_lookups"])
        if reach:
            saved += c["r_hit_cycles"]; over += per * c["r_calls"]
    return saved, over


def report(cyc_per_ns: float) -> dict:
    profs = [json.loads(p.read_text()) for p in sorted(OUT.glob("*.json"))]
    ref = stored()
    checks = []
    for p in profs:
        want = ref[(p["agent"], p["seed"])]
        checks.append({"agent": p["agent"], "seed": p["seed"], "score": p["score"],
                       "lines": p["lines"], "stored": list(want),
                       "matches": [p["score"], p["lines"]] == list(want)})
    result: dict = {"tsc_cycles_per_ns": cyc_per_ns, "overhead_ns": OVERHEAD_NS,
                    "games": checks, "all_match": all(c["matches"] for c in checks),
                    "formats": {}}
    for agent in ("d3v18", "v36"):
        mine = [p for p in profs if p["agent"] == agent]
        if not mine:
            continue
        tot = _sum(mine)
        cells = tot["cells"]
        clean = tot["span"] - tot["book"]
        search = sum(c["search_cycles"] for c in cells)
        v_cycles = sum(c["v_cycles"] for c in cells)
        r_cycles = sum(c["r_cycles"] for c in cells)
        fmt: dict = {"games": len(mine), "clean_cycles": clean,
                     # search_cycles include the bookkeeping, nearly all of it inside search
                     "search_share_of_game": (search - tot["book"]) / clean,
                     "value_share_of_game": v_cycles / clean,
                     "features_share_of_game": sum(c["v_feat"] for c in cells) / clean,
                     "start_share_of_game": sum(c["v_start"] for c in cells) / clean,
                     "reach_share_of_game": r_cycles / clean,
                     "bookkeeping_over_span": tot["book"] / tot["span"]}
        rates = {}
        for i, c in enumerate(cells):
            if not c["decisions"]:
                continue
            name = f"{BANDS[i // 2]} {'adjust' if i % 2 else 'commit'}"
            v = max(c["v_calls"], 1)
            rates[name] = {
                "decisions": c["decisions"], "share_of_search": c["search_cycles"] / search,
                "value_calls_per_decision": c["v_calls"] / c["decisions"],
                "val_unbounded_hit": 1 - c["v_uniq"] / v,
                "col_unbounded_hit": 1 - c["c_uniq"] / v,
                "val65k_hit": c["v_hit"] / v,
                "col16k_hit": c["c16_hit"] / v,
                "col16k_hit_on_val_miss": c["vc16_hit"] / max(c["vc16_lookups"], 1),
                "reach_unbounded_hit": 1 - c["r_uniq"] / max(c["r_calls"], 1),
                "reach4k_hit": c["r_hit"] / max(c["r_calls"], 1),
            }
        fmt["by_band"] = rates
        proj = {}
        for name, (tiers, reach) in SETS.items():
            saved, over = _saved(cells, tiers, reach, cyc_per_ns)
            proj[name] = {"saved_share": saved / clean, "overhead_share": over / clean,
                          "speedup": clean / (clean - saved + over)}
        # unbounded full-key value cache (upper bound, no overhead)
        ub = sum(c["vu_hit_cycles"] for c in cells)
        proj["val_unbounded_no_overhead"] = {"speedup": clean / (clean - ub)}
        fmt["projection"] = proj
        result["formats"][agent] = fmt
    sets = [s for s in SETS]
    passing = [s for s in sets if all(result["formats"][a]["projection"][s]["speedup"] >= 1.25
                                      for a in result["formats"])]
    result["gate"] = {"bar": 1.25, "passing_sets": passing,
                      "build": bool(passing) and result["all_match"] and len(result["formats"]) == 2}
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("play")
    p.add_argument("--jobs", type=int, default=16)
    r = sub.add_parser("report")
    r.add_argument("--tsc-ghz", type=float, required=True,
                   help="TSC frequency in GHz (cycles per ns)")
    args = ap.parse_args()
    if args.cmd == "play":
        play(args.jobs)
        return 0
    res = report(args.tsc_ghz)
    (HERE / "freelook.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({a: {k: round(v["speedup"], 3) for k, v in f["projection"].items()}
                      for a, f in res["formats"].items()}, indent=1))
    print("all games match stored:", res["all_match"], "| gate:", res["gate"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
