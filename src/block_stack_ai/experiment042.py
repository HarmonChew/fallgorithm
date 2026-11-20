"""Experiment 042 option B: a CPU-only offline V18 target comparison."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch

from . import experiment020 as e20, experiment023 as e23, experiment030 as e30
from . import experiment033 as e33, experiment036 as e36, experiment037 as e37
from . import native, runner

OUT = runner.PROJECT_ROOT / "experiments" / "042-v18-targets"
STAGE, SWEEP = 2, 3
PREFIX_LENGTH, CHOICE_SEED, CHOICE_BOARDS = 2, 1, 3000
CHILD_SEED = 36_000 + 100 * STAGE + SWEEP
AGREEMENT_MIN, GAP_MIN = 0.86, -3.0
RECIPES = ("baseline", "risky_outcome", "prefix_mean_outcome", "lambda1_triple_epochs")


def prefix_targets(parts: list[dict[str, np.ndarray]]) -> np.ndarray:
    """Average final scores once per game by its first up-to-two placed pieces."""
    games = []
    finals: dict[tuple[int, ...], list[float]] = {}
    for part in parts:
        game = part["game"]
        if not len(game):
            continue
        edges = np.r_[0, np.flatnonzero(game[1:] != game[:-1]) + 1, len(game)]
        for start, end in zip(edges[:-1], edges[1:]):
            score = part["score"][start:end]
            lines = part["lines"][start:end]
            pieces = part["last"][start + 1:min(end, start + 1 + PREFIX_LENGTH)]
            final = float(part["final"][start])
            prefixes = [tuple(map(int, pieces[:n])) for n in range(len(pieces) + 1)]
            for prefix in prefixes:
                finals.setdefault(prefix, []).append(final)
            games.append((prefixes, score, lines))

    means = {prefix: float(np.mean(group)) for prefix, group in finals.items()}
    goals = []
    for prefixes, score, lines in games:
        expected_final = np.full(len(score), means[prefixes[-1]])
        expected_final[:len(prefixes)] = [means[prefix] for prefix in prefixes]
        goals.append(((expected_final - score) / e36.TETRIS_18)[lines < e36.MID_FROM])
    return np.concatenate(goals)


def recipe_goals(built: dict[str, np.ndarray],
                 parts: list[dict[str, np.ndarray]]) -> dict[str, np.ndarray]:
    """Replace played-row targets while retaining the baseline's child targets."""
    baseline = built["goal"]
    off_policy = ((built["kind"] == 0) & (built["lines"] < 130)
                  & (built["features"][:, 0] >= 10))
    played = built["kind"] == 0
    prefix = baseline.copy()
    prefix[played] = prefix_targets(parts)
    pure = baseline.copy()
    handovers = iter(built["handover_value"])
    returns = []
    for part in parts:
        at_handover = part["lines"] >= e36.MID_FROM
        backup = np.zeros(len(at_handover))
        backup[at_handover] = np.fromiter(handovers, dtype=float, count=int(at_handover.sum()))
        returns.append(e30.handover_returns(backup, part, 1.0, late_from=e36.MID_FROM))
    pure[played] = np.concatenate(returns)
    return dict(zip(RECIPES, (baseline, np.where(off_policy, built["rest"], baseline),
                              prefix, pure)))


def training_targets(parts: list[dict[str, np.ndarray]],
                     previous: Path) -> tuple[dict[str, np.ndarray], Path | None]:
    cache = e36.DATA / f"stage{STAGE}" / f"targets{SWEEP}.npz"
    if cache.is_file():
        built = e23._load_npz(cache)
        if str(built["key"]) != e36.cache_key(STAGE, SWEEP, previous):
            raise ValueError(f"Cached targets do not match 036's sweep inputs: {cache}")
        return built, cache
    # The parent and one native worker are the two processes during target construction.
    return (e37.build_targets(parts, previous, e36.MID_FROM, e36.handover_value(STAGE, 1),
                              e36.LAMBDA, 1, np.random.default_rng(CHILD_SEED)), None)


def choice_rows(zero: dict[str, np.ndarray]) -> np.ndarray:
    """037's free-look a2.py sample, in stored row order."""
    held = np.isin(zero["seed"], e36.round_seeds(STAGE, 0)[:e36.CHECK_SEEDS])
    eligible = np.flatnonzero(held & (zero["lines"] < e36.MID_FROM))
    take = np.sort(np.random.default_rng(CHOICE_SEED).choice(eligible, CHOICE_BOARDS,
                                                            replace=False))
    return e23._rows(e33._split(zero, take))


def one_piece_choices(weights: Path, rows: np.ndarray) -> np.ndarray:
    config = e33._config()
    _, children = native.backup_values(
        weights.read_bytes(), rows.tobytes(), children=True, line_cap=config["line_cap"],
        start_level=config["start_level"], double_killscreen=config["double_killscreen"],
        tap_interval=e36.TAP_INTERVAL)
    return np.frombuffer(children, np.int32).reshape(len(rows), 7, native.DUMP_STRIDE)


def choice_agreement(reference: np.ndarray, choices: np.ndarray) -> dict[str, Any]:
    valid = reference[:, :, native.WIDTH] >= 0
    if not valid.any():
        raise ValueError("No legal one-piece choices on the fixed boards")
    if not np.array_equal(valid, choices[:, :, native.WIDTH] >= 0):
        raise ValueError("One-piece choices disagree on which board/piece pairs are legal")
    same = int(np.count_nonzero((reference == choices).all(axis=2) & valid))
    total = int(valid.sum())
    return {"boards": len(reference), "matching_choices": same, "legal_choices": total,
            "agreement": same / total}


def passes_bar(bias: float, baseline_bias: float, agreement: float, gap: float) -> dict[str, bool]:
    return {"risk_bias": abs(bias) <= abs(baseline_bias) / 3,
            "choice_agreement": agreement >= AGREEMENT_MIN,
            "garbage_gap": gap >= GAP_MIN}


def step0(jobs: int) -> dict[str, Any]:
    if jobs not in (1, 2):
        raise ValueError("jobs must be 1 or 2")
    tick = time.monotonic()
    created_at = datetime.now(timezone.utc).isoformat()
    library = e36.library_record()
    versions = runner._record_versions()
    previous = e36._path(e37.V36_EARLY)
    comparator = e36._path(e36.V18_032)
    rounds = [e36._round_path(STAGE, i) for i in range(4)]
    parts = e37.step0_parts("V18")
    test = e37.garbage_boards()
    rows = choice_rows(e23._load_npz(rounds[0]))
    built, cache = training_targets(parts, previous)
    goals = recipe_goals(built, parts)
    torch.set_num_threads(jobs)
    del parts
    reference = one_piece_choices(previous, rows)
    settings = e36._load(e23.CONFIG)["fit"]
    seed = settings["torch_seed"] + 100 * STAGE + SWEEP
    cap = e33._config()["line_cap"]
    tensors = e23._tensors(built, built["goal"], "cpu")
    OUT.mkdir(parents=True, exist_ok=True)

    results = {}
    for recipe, goal in goals.items():
        fit = settings | {"epochs": settings["epochs"] *
                          (3 if recipe == "lambda1_triple_epochs" else 1)}
        torch.manual_seed(seed)
        model = e20.read_export(previous)
        tensors["target"] = torch.tensor(goal, dtype=torch.float32, device="cpu")
        started = time.monotonic()
        log = e23._fit(model, tensors, fit, cap)
        weights = OUT / f"{recipe}.bin"
        sha = e20.export(model, weights)
        calibration = e37.evaluate("V18", model, test, "cpu")
        agreement = choice_agreement(reference, one_piece_choices(weights, rows))
        gap = e37.garbage_gap(weights, test)
        results[recipe] = {
            "calibration": calibration, "one_piece_choices": agreement, "garbage_gap": gap,
            "epochs": fit["epochs"], "training_log": log,
            "weights": {"path": e36._relative(weights), "sha256": sha},
            "seconds": round(time.monotonic() - started, 1)}
        print(f"{recipe}: bias {calibration['risk_bias']}, agreement "
              f"{agreement['agreement']:.2%}, garbage gap {gap}", flush=True)

    baseline_bias = results["baseline"]["calibration"]["risk_bias"]
    for recipe in RECIPES[1:]:
        found = results[recipe]
        found["bar"] = passes_bar(found["calibration"]["risk_bias"], baseline_bias,
                                  found["one_piece_choices"]["agreement"], found["garbage_gap"])
        found["passed"] = all(found["bar"].values())

    report = {
        "experiment": OUT.name, "step": 0, "created_at": created_at, "device": "cpu",
        "jobs": jobs, "library": library, "versions": versions, "torch": torch.__version__,
        "rounds_sha256": {f"round{i}": e36._sha(path) for i, path in enumerate(rounds)},
        "target_cache_sha256": e36._sha(cache) if cache else None,
        "target_library": e36._load(e36.stage_dir(STAGE) / f"sweep{SWEEP}.json")["library"]
                          if cache else library,
        "handover": e36.choice(1)["weights"],
        "reference_sha256": {e36._relative(path): e36._sha(path)
                             for path in (previous, comparator)},
        "unit": "Tetrises at level 18 (22,800 points)",
        "fit_settings": settings, "torch_seed": seed, "child_seed": CHILD_SEED,
        "choice_seed": CHOICE_SEED, "prefix_length": PREFIX_LENGTH,
        "played_rows": int(np.count_nonzero(built["kind"] == 0)),
        "child_rows": int(np.count_nonzero(built["kind"] != 0)),
        "thresholds": {"abs_risk_bias_max": abs(baseline_bias) / 3,
                       "choice_agreement_min": AGREEMENT_MIN, "garbage_gap_min": GAP_MIN},
        "reference_garbage_gap": {"v36": e37.garbage_gap(previous, test),
                                  "032": e37.garbage_gap(comparator, test)},
        "recipes": results, "passing": [r for r in RECIPES[1:] if results[r]["passed"]],
        "seconds": round(time.monotonic() - tick, 1),
    }
    e36._write(OUT / "step0.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    offline = commands.add_parser("step0", help="fit and compare V18 targets on saved boards")
    offline.add_argument("--jobs", type=int, choices=(1, 2), default=2,
                         help="CPU fit threads (uncached backups use one child process)")
    args = parser.parse_args(argv)
    print(json.dumps(step0(args.jobs), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
