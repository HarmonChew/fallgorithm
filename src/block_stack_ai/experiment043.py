"""Experiment 043 (PLAN.md section 6 option C): a twice-as-wide below-230 value network,
fitted offline on 036's stored stage 2 sweep-3 training set and judged by how often its
one-piece choice agrees with the stored three-piece search's own placement. CPU only."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch

from . import experiment020 as e20, experiment023 as e23, experiment033 as e33
from . import experiment036 as e36, experiment037 as e37, experiment042 as e42
from . import native, runner
from .limits import DOUBLE_KILLSCREEN, Flight

OUT = runner.PROJECT_ROOT / "experiments" / "043-value-net"
STAGE, SWEEP, TEST_ROUND = 2, 3, 3
ARMS = ("baseline", "wide")
WIDE = (512, 256)
WIDEN_NOISE, WIDEN_SEED = 0.01, 43
MARGIN_POINTS = 2  # percentage points of agreement with the search over the baseline
PLAYED_ROUND3 = "experiments/036-20hz-full-reteach/stage2/value_sweep3.bin"
NATIVE_CHECK_BOARDS = 1000


# ---------------------------------------------------------------- the search's choices

def search_pairs(d: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray, dict[str, int]]:
    """(parent, child) row indices: each board below 230 lines and the next board of its
    game in stored row order, which is the board the search's placement of the child's
    ``last`` piece left. Game rows must be contiguous."""
    game, lines, last = d["game"], d["lines"], d["last"]
    runs = 1 + int(np.count_nonzero(game[1:] != game[:-1])) if len(game) else 0
    if runs != len(np.unique(game)):
        raise ValueError("a game's rows are not contiguous: the order cannot give choices")
    has_next = np.r_[game[1:] == game[:-1], False]
    below = lines < e36.MID_FROM
    next_piece = np.r_[last[1:], -1]
    keep = has_next & below & (next_piece >= 0)
    parent = np.flatnonzero(keep)
    return parent, parent + 1, {
        "rows": int(len(game)), "games": runs, "boards_below_230": int(below.sum()),
        "pairs": int(len(parent)),
        "dropped_last_board_of_game": int(np.count_nonzero(below & ~has_next)),
        "dropped_child_without_piece": int(np.count_nonzero(has_next & below
                                                            & (next_piece < 0))),
        "rows_past_230_with_successor": int(np.count_nonzero(has_next & ~below))}


def validate_pairs(d: dict[str, np.ndarray], parent: np.ndarray, child: np.ndarray,
                   tap_interval: int = e36.TAP_INTERVAL) -> np.ndarray:
    """True where the child board (columns and lines) is the settled board of a placement
    of the child's ``last`` piece reachable from spawn on the parent at the parent's level
    gravity and the 20 Hz tap interval (native reach and settle; dump columns are the
    visible rows, the native ones carry 2 hidden rows below bit 0)."""
    hidden = 2
    start = e33._config()["start_level"]
    ok = np.zeros(len(parent), bool)
    for n, (i, j) in enumerate(zip(parent, child)):
        piece = native.PIECES[int(d["last"][j])]
        columns = tuple(int(c) << hidden for c in d["columns"][i])
        period, rows = native.gravity(native.level_for_lines(int(d["lines"][i]), start),
                                      DOUBLE_KILLSCREEN)
        want = (tuple(int(c) << hidden for c in d["columns"][j]),
                int(d["lines"][j]) - int(d["lines"][i]))
        ok[n] = any(native.settle(columns, piece, o, x, y) == want for o, x, y, _ in
                    native.reachable(columns, piece, Flight(), period=period, rows=rows,
                                     interval=tap_interval))
    return ok


def search_agreement(choices: np.ndarray, d: dict[str, np.ndarray], parent: np.ndarray,
                     child: np.ndarray, ok: np.ndarray) -> dict[str, Any]:
    """One vote per validated board: does the network's best one-piece child for the piece
    the search placed equal the board the search left (columns and lines)?"""
    w = native.WIDTH
    pick = choices[np.arange(len(parent)), d["last"][child].astype(int)]
    same = ((pick[:, :w].astype(np.uint32) == d["columns"][child]).all(axis=1)
            & (pick[:, w] == d["lines"][child]))
    return {"votes": int(ok.sum()), "matching": int(np.count_nonzero(same & ok)),
            "no_network_choice": int(np.count_nonzero((pick[:, w] < 0) & ok)),
            "agreement": float(np.count_nonzero(same & ok) / ok.sum())}


def passes(candidate: dict[str, Any], baseline: dict[str, Any]) -> bool:
    """The fixed bar: 2 percentage points more agreement on the same votes (exact counts)."""
    if candidate["votes"] != baseline["votes"]:
        raise ValueError("the candidate and the baseline were not judged on the same votes")
    return 100 * (candidate["matching"] - baseline["matching"]) >= MARGIN_POINTS * candidate["votes"]


# ---------------------------------------------------------------- the wide network

def widen(model: e20.ValueNet, hidden: int, hidden2: int, noise: float,
          generator: torch.Generator) -> e20.ValueNet:
    """Net2Net widening of a folded (mean 0, std 1) network to ``hidden`` x ``hidden2``:
    each unit is copied (round robin), the copies' outgoing weights shared out so the
    function is unchanged, then the copies' incoming weights get Gaussian noise of
    ``noise`` x that layer's weight std to break the symmetry. Only the noiseless widening
    is function-preserving: with noise > 0 the start differs from the narrow network by up
    to a few Tetrises (1.42 at noise 0.01 in the step-0 look). The global torch RNG is
    left as it was, so the fit draws the same batches as the narrow network's."""
    first, _, second, _, third = model.layers
    n1, n2 = first.out_features, second.out_features
    if hidden < n1 or hidden2 < n2:
        raise ValueError("widen only grows a network")
    map1, map2 = torch.arange(hidden) % n1, torch.arange(hidden2) % n2
    share1 = torch.bincount(map1, minlength=n1).float()[map1]
    share2 = torch.bincount(map2, minlength=n2).float()[map2]
    with torch.random.fork_rng(devices=[]):
        wide = e20.ValueNet(hidden, hidden2, model.mean.clone(), model.std.clone(),
                            first.in_features)
    f, _, s, _, t = wide.layers
    with torch.no_grad():
        w1, b1 = first.weight[map1].clone(), first.bias[map1].clone()
        w2 = second.weight[map2][:, map1] / share1
        b2 = second.bias[map2].clone()
        w3 = third.weight[:, map2] / share2
        copy1, copy2 = torch.arange(hidden) >= n1, torch.arange(hidden2) >= n2
        w1[copy1] += noise * first.weight.std() * torch.randn(
            int(copy1.sum()), w1.shape[1], generator=generator)
        w2[copy2] += noise * second.weight.std() * torch.randn(
            int(copy2.sum()), w2.shape[1], generator=generator)
        f.weight.copy_(w1)
        f.bias.copy_(b1)
        s.weight.copy_(w2)
        s.bias.copy_(b2)
        t.weight.copy_(w3)
        t.bias.copy_(third.bias)
    return wide


def native_check(model: e20.ValueNet, weights: Path, rows: np.ndarray) -> dict[str, Any]:
    """The exported file read by the native library against the PyTorch model."""
    cap, start = e33._config()["line_cap"], e33._config()["start_level"]
    found = np.array(native.net_values(weights.read_bytes(), rows.tobytes(), line_cap=cap,
                                       start_level=start)) / e36.TETRIS_18
    with torch.no_grad():
        expected = e23._predict(model, e23._tensors(e23._boards(rows), np.zeros(len(rows)),
                                                    "cpu"), cap).numpy()
    worst = float(np.max(np.abs(found - expected)))
    if worst > 1e-3:
        raise ValueError(f"{weights}: native values differ from PyTorch by {worst}")
    header = np.frombuffer(weights.read_bytes()[:16], "<i4")
    return {"boards": len(rows), "max_abs_difference": worst,
            "header": [int(v) for v in header]}


# ---------------------------------------------------------------- step 0

def step0(jobs: int) -> dict[str, Any]:
    if jobs not in (1, 2):
        raise ValueError("jobs must be 1 or 2")
    tick = time.monotonic()
    created_at = datetime.now(timezone.utc).isoformat()
    library = e36.library_record()
    versions = runner._record_versions()
    previous = e36._path(e37.V36_EARLY)
    played = e36._path(PLAYED_ROUND3)
    test_path = e36._round_path(STAGE, TEST_ROUND)
    torch.set_num_threads(jobs)

    # the votes first, before any fit
    test_round = e23._load_npz(test_path)
    parent, child, counts = search_pairs(test_round)
    started = time.monotonic()
    ok = validate_pairs(test_round, parent, child)
    reconstruction = counts | {"failed_reach_check": int(np.count_nonzero(~ok)),
                               "failed_rows": [int(i) for i in parent[~ok][:50]],
                               "votes": int(ok.sum()),
                               "seconds": round(time.monotonic() - started, 1)}
    print(f"reconstruction: {reconstruction['votes']} votes, "
          f"{reconstruction['failed_reach_check']} failed the reach check", flush=True)
    parent_rows = e23._rows(e33._split(test_round, parent))

    def against_search(weights: Path) -> dict[str, Any]:
        return search_agreement(e42.one_piece_choices(weights, parent_rows), test_round,
                                parent, child, ok)

    # 042's context parts
    parts = e37.step0_parts("V18")
    garbage = e37.garbage_boards()
    fixed = e42.choice_rows(e23._load_npz(e36._round_path(STAGE, 0)))
    reference = e42.one_piece_choices(previous, fixed)
    built, cache = e42.training_targets(parts, previous)
    del parts
    settings = e36._load(e23.CONFIG)["fit"]
    seed = settings["torch_seed"] + 100 * STAGE + SWEEP
    cap = e33._config()["line_cap"]
    tensors = e23._tensors(built, built["goal"], "cpu")
    OUT.mkdir(parents=True, exist_ok=True)
    check_rows = parent_rows[:NATIVE_CHECK_BOARDS]

    results = {}
    for arm in ARMS:
        started = time.monotonic()
        torch.manual_seed(seed)
        model = e20.read_export(previous)
        if arm == "wide":
            model = widen(model, *WIDE, WIDEN_NOISE,
                          torch.Generator().manual_seed(WIDEN_SEED))
        log = e23._fit(model, tensors, settings, cap)
        weights = OUT / f"{arm}.bin"
        sha = e20.export(model, weights)
        fit_seconds = round(time.monotonic() - started, 1)
        results[arm] = {
            "shape": [e20.INPUTS, model.layers[0].out_features, model.layers[2].out_features, 1],
            "weights": {"path": e36._relative(weights), "sha256": sha},
            "native_check": native_check(model, weights, check_rows),
            "search_agreement": against_search(weights),
            "context_042": {
                "calibration": e37.evaluate("V18", model, garbage, "cpu"),
                "one_piece_choices_vs_v36": e42.choice_agreement(
                    reference, e42.one_piece_choices(weights, fixed)),
                "garbage_gap": e37.garbage_gap(weights, garbage)},
            "training_log": log, "fit_seconds": fit_seconds,
            "seconds": round(time.monotonic() - started, 1)}
        print(f"{arm}: sha256 {sha}, search agreement "
              f"{results[arm]['search_agreement']['agreement']:.2%}", flush=True)

    base = results["baseline"]
    wide = results["wide"]
    ctx = wide["context_042"]
    wide["context_042"]["bar_042"] = e42.passes_bar(
        ctx["calibration"]["risk_bias"], base["context_042"]["calibration"]["risk_bias"],
        ctx["one_piece_choices_vs_v36"]["agreement"], ctx["garbage_gap"])
    wide["passed"] = passes(wide["search_agreement"], base["search_agreement"])
    present = {"v36_V18": against_search(previous), "round3_player_sweep3": against_search(played)}

    report = {
        "experiment": OUT.name, "step": 0, "created_at": created_at, "device": "cpu",
        "jobs": jobs, "library": library, "versions": versions, "torch": torch.__version__,
        "test_round": {"path": e36._relative(test_path), "sha256": e36._sha(test_path)},
        "target_cache_sha256": e36._sha(cache) if cache else None,
        "reference_sha256": {e36._relative(p): e36._sha(p) for p in (previous, played)},
        "fit_settings": settings, "torch_seed": seed,
        "widen": {"noise": WIDEN_NOISE, "seed": WIDEN_SEED, "shape": list(WIDE)},
        "played_rows": int(np.count_nonzero(built["kind"] == 0)),
        "child_rows": int(np.count_nonzero(built["kind"] != 0)),
        "reconstruction": reconstruction,
        "bar": {"margin_points": MARGIN_POINTS,
                "rule": "100 x (wide matching - baseline matching) >= 2 x votes"},
        "arms": results, "present_networks": present,
        "allband": "not fitted: 036 stages 1 and 3 both teach 230-319; no 320+ training rows",
        "passed": wide["passed"], "seconds": round(time.monotonic() - tick, 1)}
    e36._write(OUT / "step0.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    offline = commands.add_parser("step0", help="fit the wide V18 and compare search agreement")
    offline.add_argument("--jobs", type=int, choices=(1, 2), default=2,
                         help="CPU fit threads (uncached backups use one child process)")
    args = parser.parse_args(argv)
    print(json.dumps(step0(args.jobs), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
