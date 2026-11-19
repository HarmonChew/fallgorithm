"""Batched-evaluator study for 035's search with v36's setting (../batched-evaluator.md).

    python run.py extract            # 3 stored held-out v36 games' inputs -> work dir
    python run.py play [--jobs 3]    # search_bench on each (sampled decisions)
    python run.py summarize          # -> ../batched-evaluator.json
    # every decision at batch 256 (search_bench --stride 1 --batches 256, outputs in
    # <work>/full/bench-<seed>.jsonl), then:
    python run.py parity             # adds full_game_parity to ../batched-evaluator.json

The bench (search_bench.cpp, built by CMakeLists.txt here) drives each stored game with its
stored inputs and measures every ``--stride``-th piece's commit and adjust decisions.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import os
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXP = HERE.parent
WORK = Path(os.environ.get("BENCH_WORK", ROOT / ".build" / "search-bench" / "work"))
BENCH = Path(os.environ.get("BENCH_EXE", ROOT / ".build" / "search-bench" / "search_bench"))
GAMES = ROOT / "experiments/036-20hz-full-reteach/games/heldout-v36.json.gz"
NETS = {"--early": "experiments/036-20hz-full-reteach/stage2/value_sweep2.bin",
        "--mid": "experiments/036-20hz-full-reteach/stage3/value_sweep1.bin",
        "--late": "experiments/031-v39-retuned-cap/value_sweep5.bin"}
GAME_COUNT = 3  # the first three held-out games of 036's stored v36 run
STRIDE = 12     # every 12th piece's commit and adjust decision
BATCHES = "1,16,64,256,1024,4096"
OUT = EXP / "batched-evaluator.json"


def extract() -> list[int]:
    WORK.mkdir(parents=True, exist_ok=True)
    stored = json.load(gzip.open(GAMES))
    seeds = []
    for episode in stored["episodes"][:GAME_COUNT]:
        seed = int(episode["seed"])
        (WORK / f"inputs-{seed}.bin").write_bytes(base64.b64decode(episode["inputs"]))
        seeds.append(seed)
    (WORK / "seeds.json").write_text(json.dumps(seeds))
    return seeds


def play(jobs: int, extra: list[str]) -> None:
    seeds = json.loads((WORK / "seeds.json").read_text())
    procs = []
    for seed in seeds:
        command = [str(BENCH), *[x for k, v in NETS.items() for x in (k, str(ROOT / v))],
                   "--seed", str(seed), "--inputs", str(WORK / f"inputs-{seed}.bin"),
                   "--out", str(WORK / f"bench-{seed}.jsonl"), "--stride", str(STRIDE),
                   "--batches", BATCHES, *extra]
        procs.append(subprocess.Popen(command))
        if len(procs) >= jobs:
            procs.pop(0).wait()
    for proc in procs:
        proc.wait()


# -------------------------------------------------------------------- the profile

CATEGORIES = {"reach.hpp": "placement enumeration (reach)",
              "board.hpp": "settle and board copy",
              "value.hpp": "board features (network inputs)",
              "net.cpp": "network forward",
              "net_layer2.cpp": "network forward",
              "netsearch.hpp": "tree bookkeeping (sort, max, recursion)"}


def _attribute(samples_files: list[Path]) -> dict[str, int]:
    """Each sample's innermost inlined frame in a native source file (addr2line -i)."""
    counts: dict[tuple[str, int], int] = defaultdict(int)
    for path in samples_files:
        for line in path.read_text().splitlines():
            module, address, count = line.split()
            counts[(module, int(address, 16))] += int(count)
    # the bench is linked -no-pie: its offsets are from its load address, 0x400000
    exe = [(a + 0x400000, c) for (m, a), c in counts.items() if Path(m).name == BENCH.name]
    total: dict[str, int] = defaultdict(int)
    for (m, a), c in counts.items():
        if Path(m).name != BENCH.name:
            total[f"other: {Path(m).name}"] += c
    addresses = sorted({a for a, _ in exe})
    files: dict[int, str] = {}
    chunk = 2000
    for i in range(0, len(addresses), chunk):
        part = addresses[i:i + chunk]
        out = subprocess.run(["addr2line", "-i", "-a", "-e", str(BENCH), *[hex(a) for a in part]],
                             capture_output=True, text=True, check=True).stdout.splitlines()
        chains: dict[int, list[str]] = defaultdict(list)
        current = None
        for row in out:
            if row.startswith("0x"):
                current = int(row, 16)
                continue
            name = row.split(":")[0].rsplit("/", 1)[-1]
            if current is not None and name in CATEGORIES:
                chains[current].append(name)
        # the innermost native file of the inline chain, except that board.hpp helpers
        # called by the features (value.hpp) count as the features
        for address, chain in chains.items():
            files[address] = "value.hpp" if chain[0] == "board.hpp" and "value.hpp" in chain \
                else chain[0]
    for a, c in exe:
        total[CATEGORIES.get(files.get(a, ""), "other: search_bench (libstdc++ / unattributed)")] += c
    return dict(total)


# -------------------------------------------------------------------- summary

def _bands(level: int) -> str:
    return "18" if level <= 18 else "19-28" if level <= 28 else "29-38" if level <= 38 else "39+"


def summarize() -> dict:
    seeds = json.loads((WORK / "seeds.json").read_text())
    rows, games = [], []
    for seed in seeds:
        for line in (WORK / f"bench-{seed}.jsonl").read_text().splitlines():
            item = json.loads(line)
            (games if "game" in item else rows).append(item.get("game", item))
    batches = [t["batch"] for t in rows[0]["torch"]]

    def group(selected: list[dict]) -> dict:
        n = len(selected)
        plain = sum(r["plain_s"] for r in selected)
        net = sum(r["net_s"] for r in selected)
        timed = sum(r["timed_search_s"] for r in selected)
        alone = sum(r["cpp_alone_s"] for r in selected)
        evals = sum(r["evals"] for r in selected)
        per_batch = {}
        for i, b in enumerate(batches):
            fwd = sum(r["torch"][i]["forward_s"] for r in selected)
            build = sum(r["torch"][i]["build_s"] for r in selected)
            per_batch[str(b)] = {
                "torch_forward_ms_per_decision": 1e3 * fwd / n,
                "input_build_ms_per_decision": 1e3 * build / n,
                "gain_vs_cpp_forward_in_search": net / fwd if fwd else None,
                "gain_vs_cpp_forward_alone": alone / fwd if fwd else None,
                "gain_incl_input_build": net / (fwd + build) if fwd + build else None,
                "projected_decision_ms": 1e3 * (plain - plain * net / timed + fwd + build) / n,
                "max_abs_diff_tetrises": max(r["torch"][i]["max_abs_diff"] for r in selected),
                "same_choice": sum(bool(r["torch"][i]["parity"]["same_choice"]) for r in selected),
                "decisions_with_changed_tree": sum(r["torch"][i]["parity"]["diverged_calls"] > 0
                                                   for r in selected),
            }
        return {"decisions": n, "evals_per_decision": evals / n,
                "plain_ms_per_decision": 1e3 * plain / n,
                "cpp_forward_ms_per_decision_in_search": 1e3 * net / n,
                "cpp_forward_share_of_search": net / timed,
                "cpp_forward_us_per_eval_in_search": 1e6 * net / evals,
                "cpp_forward_us_per_eval_alone": 1e6 * alone / evals,
                "torch": per_batch}

    by_group = {"all": group(rows)}
    for kind in ("commit", "adjust"):
        for band in ("18", "19-28", "29-38", "39+"):
            selected = [r for r in rows if r["kind"] == kind and _bands(r["level"]) == band]
            if selected:
                by_group[f"{kind} {band}"] = group(selected)
    profile = _attribute([WORK / f"bench-{s}.jsonl.samples" for s in seeds])
    total = sum(profile.values())
    result = {
        "what": "035's search with v36's setting on stored held-out v36 games: time split, "
                "CPU torch batching, parity (batched-evaluator.md)",
        "games": games, "stride_pieces": STRIDE, "batches": batches,
        "stored_match": sum(r["stored_match"] for r in rows), "decisions": len(rows),
        "profile_samples": total,
        "profile_share": {k: v / total for k, v in sorted(profile.items(), key=lambda kv: -kv[1])},
        "groups": by_group,
        "time_weighted_decision_mix": {
            k: sum(r["plain_s"] for r in rows if f"{r['kind']} {_bands(r['level'])}" == k) /
               sum(r["plain_s"] for r in rows) for k in by_group if k != "all"},
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    return result


def full_parity() -> dict:
    """Every decision of the stored games at one batch size (``play --stride 1 --batches
    256``, outputs in <work>/full/): moves and changed trees, added to the summary."""
    seeds = json.loads((WORK / "seeds.json").read_text())
    games, decisions, same, changed, stored = [], 0, 0, 0, 0
    for seed in seeds:
        for line in (WORK / "full" / f"bench-{seed}.jsonl").read_text().splitlines():
            item = json.loads(line)
            if "game" in item:
                games.append(item["game"])
                continue
            decisions += 1
            stored += item["stored_match"]
            parity = item["torch"][0]["parity"]
            same += parity["same_choice"]
            changed += parity["diverged_calls"] > 0
    found = {"batch": int(BATCHES_FULL),
             "games": games, "decisions": decisions, "plain_matches_stored": stored,
             "same_move": same, "decisions_with_changed_tree": changed}
    result = json.loads(OUT.read_text())
    result["full_game_parity"] = found
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    return found


BATCHES_FULL = "256"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["extract", "play", "summarize", "parity"])
    parser.add_argument("--jobs", type=int, default=3)
    args, extra = parser.parse_known_args(argv)
    if args.command == "extract":
        print(extract())
    elif args.command == "play":
        play(args.jobs, extra)
    elif args.command == "parity":
        print(json.dumps(full_parity(), indent=1))
    else:
        result = summarize()
        print(json.dumps({k: result[k] for k in ("games", "decisions", "stored_match",
                                                 "profile_share")}, indent=1))
        print(json.dumps(result["groups"]["all"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
