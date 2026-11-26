"""Experiment 052's free look (predeclared.md): V39' refitted from scratch with the six
well-keyed features pointed at the deepest own well, against the same fit with the stored
column-9 features. No games; CPU only.

    .venv/bin/python experiments/052-well-column-repoint/freelook.py check
    .venv/bin/python experiments/052-well-column-repoint/freelook.py run [--threads N]

``check`` runs the predeclared checks only (feature reproduction, treatment share).
``run`` does both, the six fits, the held-out error and the ranking table, and writes
``freelook.json`` next to this file.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

from block_stack_ai import experiment020 as e20, experiment021 as e21, experiment023 as e23
from block_stack_ai import experiment024 as e24, experiment031 as e31, native, runner

OUT = Path(__file__).resolve().parent
TARGETS = runner.PROJECT_ROOT / "runs" / "031-data" / "targets5.npz"
SEEDS = (52_001, 52_002, 52_003)
# Stored boards (fn_dump_game rows, 021's ranking rows) hold the 20 visible rows only:
# bit 0 is the top visible row, no hidden-row bits (native board.hpp shifts by 2).
WIDTH, HEIGHT = 10, 20
VISIBLE = (1 << HEIGHT) - 1
WELL_KEYED = (3, 4, 9, 10, 11, 13)
CAP = 430
FIT = {"hidden": 256, "hidden2": 128, "batch": 4096, "epochs": 8, "lr": 0.001}
BOOT = 2_000


# ---------------------------------------------------------------- features

def _ctz(x: np.ndarray) -> np.ndarray:
    """Trailing zeros of nonzero uint32 values (garbage for 0; callers mask)."""
    x = x.astype(np.uint64)
    low = x & (~x + np.uint64(1))  # lowest set bit
    return np.log2(np.maximum(low, 1).astype(np.float64)).astype(np.int64)


def heights(columns: np.ndarray) -> np.ndarray:
    visible = columns.astype(np.uint64)
    return np.where(visible > 0, HEIGHT - _ctz(visible), 0)


def deepest_well(h: np.ndarray) -> np.ndarray:
    """predeclared.md: deepest own well, walls 20; ties to 9, then lowest index; none -> 9."""
    n = len(h)
    wall = np.full((n, 1), HEIGHT)
    padded = np.concatenate([wall, h, wall], axis=1)
    depth = np.maximum(0, np.minimum(padded[:, :-2], padded[:, 2:]) - h)
    best = depth.max(1)
    well = np.argmax(depth == best[:, None], axis=1)  # lowest index among the deepest
    nine_ties = depth[:, 9] == best
    return np.where((best == 0) | nine_ties, 9, well)


def _reserve(columns: np.ndarray, well: np.ndarray) -> np.ndarray:
    """native well_reserve with the well at ``well``: a vertical I (dy -2..1) resting on
    the well column's stack, so in visible rows ``top - 4 .. top - 1`` (rows above the
    field are hidden rows and never clear); native returns 0 when it would reach above the
    two hidden rows (``top < 2``). The full visible rows it makes, at most 4."""
    n = len(columns)
    cols = columns.astype(np.uint64)
    rows = np.arange(n)
    wcol = cols[rows, well]
    top = np.where(wcol > 0, _ctz(wcol), HEIGHT)
    ok = top >= 2
    piece = np.zeros(n, np.uint64)
    for k in range(1, 5):
        r = top - k
        piece |= np.where(ok & (r >= 0), np.uint64(1) << np.maximum(r, 0).astype(np.uint64),
                          np.uint64(0))
    placed = cols.copy()
    placed[rows, well] |= piece
    common = np.bitwise_and.reduce(placed, axis=1) & np.uint64(VISIBLE)
    cleared = np.array([bin(int(c)).count("1") for c in common])
    return np.where(ok, np.minimum(cleared, 4), 0)


def well_features(columns: np.ndarray, well: np.ndarray) -> np.ndarray:
    """f[3], f[4], f[9], f[10], f[11], f[13] (WELL_KEYED order) with the well at ``well``."""
    h = heights(columns)
    n = len(h)
    rows = np.arange(n)
    idx = np.arange(WIDTH)[None, :]
    is_well = idx == well[:, None]
    aggregate = np.where(is_well, 0, h).sum(1)
    pair_ok = ~(is_well[:, :-1] | is_well[:, 1:])
    bump = np.where(pair_ok, np.abs(h[:, :-1] - h[:, 1:]), 0).sum(1)
    lowest = np.where(is_well, HEIGHT, h).min(1)
    wh = h[rows, well]
    depth = np.maximum(0, lowest - wh)
    reserve = _reserve(columns, well)
    wall = np.full((n, 1), HEIGHT)
    hw = np.where(is_well, HEIGHT, h)  # the well counts as a wall-height neighbour
    padded = np.concatenate([wall, hw, wall], axis=1)
    pits = ((np.minimum(padded[:, :-2], padded[:, 2:]) - h >= 3) & ~is_well).sum(1)
    return np.stack([aggregate, bump, depth, reserve, wh, pits], axis=1).astype(np.int16)


def repoint(columns: np.ndarray, features: np.ndarray, well: np.ndarray) -> np.ndarray:
    out = features.astype(np.int16).copy()
    out[:, list(WELL_KEYED)] = well_features(columns, well)
    return out


# ---------------------------------------------------------------- data

def load() -> dict:
    stored = np.load(TARGETS)
    train = {k: stored[k] for k in e23.KEYS}
    goal = stored["goal"].astype(np.float64)
    zero = e23._load_npz(e31._round_path(0))
    held = np.isin(zero["seed"], np.array(e31.round_seeds(0)[:e31.CHECK_SEEDS]))
    check = {k: zero[k][held] for k in e23.KEYS}
    check_seed = zero["seed"][held]
    check_targets = stored["check_targets"].astype(np.float64)
    if len(check_targets) != len(check_seed):
        raise ValueError("check rows do not line up with check_targets")
    _, _, rank_rows, _ = e21.load_data(e24.RANK_DATA)
    return {"train": train, "goal": goal, "check": check, "check_seed": check_seed,
            "check_targets": check_targets, "rank_rows": rank_rows}


def _rank_boards(rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    at = e21.FEATURES_AT
    return rows[:, e21.HEAD:at].astype(np.uint32), rows[:, at + 9:].astype(np.int16)


def checks(d: dict) -> dict:
    out = {}
    sets = {"train": (d["train"]["columns"], d["train"]["features"]),
            "check": (d["check"]["columns"], d["check"]["features"]),
            "ranking": _rank_boards(d["rank_rows"])}
    for name, (columns, features) in sets.items():
        nine = np.full(len(columns), 9)
        mine = well_features(columns, nine)
        theirs = features[:, list(WELL_KEYED)].astype(np.int16)
        bad = (mine != theirs).any(1)
        out[f"reproduce_{name}"] = {
            "rows": int(len(columns)), "mismatched_rows": int(bad.sum()),
            "mismatch_by_feature": {f"f{f}": int((mine[:, i] != theirs[:, i]).sum())
                                    for i, f in enumerate(WELL_KEYED)}}
        well = deepest_well(heights(columns))
        out[f"share_well_not_9_{name}"] = round(float((well != 9).mean()), 4)
        changed = (repoint(columns, features, well) != features).any(1)
        out[f"share_features_changed_{name}"] = round(float(changed.mean()), 4)
        out[f"deepest_column_shares_{name}"] = {
            str(c): round(float((well == c).mean()), 4) for c in range(WIDTH)}
    out["passed"] = all(v["mismatched_rows"] == 0 for k, v in out.items()
                        if k.startswith("reproduce_"))
    return out


# ---------------------------------------------------------------- fits

def _t(boards: dict, features: np.ndarray, target: np.ndarray) -> dict:
    b = dict(boards, features=features)
    return e23._tensors(b, target, "cpu")


def fit(train: dict, seed: int) -> tuple[e20.ValueNet, list]:
    """experiment020's from-scratch fit on ``train`` (targets already in Tetrises at 18)."""
    torch.manual_seed(seed)
    n = len(train["lines"])
    sample = e20._batch_inputs(train, torch.randint(n, (200_000,)), CAP)
    mean, std = sample.mean(0), sample.std(0)
    binary = torch.ones(e20.INPUTS, dtype=torch.bool)
    at = e20.CELLS + native.BOARD_FEATURES
    binary[e20.CELLS:at] = False
    binary[at + 4:at + 6] = False
    mean = torch.where(binary, torch.zeros_like(mean), mean)
    std = torch.where(binary | (std < 1e-6), torch.ones_like(std), std)
    model = e20.ValueNet(FIT["hidden"], FIT["hidden2"], mean, std)
    y = train["target"]
    with torch.no_grad():
        model.layers[-1].bias.fill_(y.mean().item())
    steps = FIT["epochs"] * n // FIT["batch"]
    opt = torch.optim.Adam(model.parameters(), lr=FIT["lr"])
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, FIT["lr"], total_steps=steps)
    log, tick = [], time.time()
    model.train()
    for step in range(steps):
        index = torch.randint(n, (FIT["batch"],))
        loss = torch.nn.functional.mse_loss(model(e20._batch_inputs(train, index, CAP)),
                                            y[index])
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        sched.step()
        if (step + 1) % max(1, steps // 8) == 0:
            log.append({"step": step + 1, "loss": round(loss.item(), 4),
                        "seconds": round(time.time() - tick, 1)})
            print(seed, log[-1], file=sys.stderr, flush=True)
    model.eval()
    return model, log


def boot_ci(diff_by_row: np.ndarray, base_by_row: np.ndarray, game: np.ndarray) -> list:
    """95% interval of sum(diff)/sum(base) resampling games."""
    games = np.unique(game)
    gi = np.searchsorted(games, game)
    dsum = np.bincount(gi, diff_by_row, len(games))
    bsum = np.bincount(gi, base_by_row, len(games))
    rng = np.random.default_rng(52)
    pick = rng.integers(len(games), size=(BOOT, len(games)))
    stats = dsum[pick].sum(1) / bsum[pick].sum(1)
    return [round(float(np.percentile(stats, 2.5)), 5), round(float(np.percentile(stats, 97.5)), 5)]


def run(threads: int) -> dict:
    torch.set_num_threads(threads)
    d = load()
    result = {"created_at": datetime.now(timezone.utc).isoformat(),
              "versions": runner._record_versions(), "torch": torch.__version__,
              "threads": threads, "fit": FIT, "seeds": list(SEEDS),
              "targets": str(TARGETS.relative_to(runner.PROJECT_ROOT))}
    result["checks"] = checks(d)
    print(json.dumps(result["checks"], indent=1), file=sys.stderr)
    if not result["checks"]["passed"]:
        result["stopped"] = "feature reproduction failed"
        return result

    tr, ck = d["train"], d["check"]
    tr_well = deepest_well(heights(tr["columns"]))
    ck_well = deepest_well(heights(ck["columns"]))
    feats = {"control": (tr["features"], ck["features"]),
             "treatment": (repoint(tr["columns"], tr["features"], tr_well),
                           repoint(ck["columns"], ck["features"], ck_well))}
    rank_rows = d["rank_rows"]
    rcols, rfeat = _rank_boards(rank_rows)
    rank_feats = {"control": rfeat,
                  "treatment": repoint(rcols, rfeat, deepest_well(heights(rcols)))}
    y_ck = d["check_targets"]
    start_level = 18
    preds, ranks, logs = {}, {}, {}
    for arm in ("control", "treatment"):
        t_train = _t(tr, feats[arm][0], d["goal"])
        t_check = _t(ck, feats[arm][1], y_ck)
        for seed in SEEDS:
            model, log = fit(t_train, seed)
            p = e20._predict(model, t_check, CAP).numpy().astype(np.float64)
            preds[arm, seed] = p
            logs[f"{arm}/{seed}"] = log
            rows = rank_rows.copy()
            rows[:, e21.FEATURES_AT + 9:] = rank_feats[arm]
            with torch.no_grad():
                table = e21.table(rows, e24.rank_scores(model, rows, CAP, start_level, "cpu"))
            ranks[arm, seed] = table["commit 39+"]
            print(arm, seed, "mse", round(float(((p - y_ck) ** 2).mean()), 5),
                  "odd", table["commit 39+"].get("network_odd_loss"), file=sys.stderr, flush=True)

    game = d["check_seed"]
    lines = ck["lines"].astype(np.int64)
    err = {k: (v - y_ck) ** 2 for k, v in preds.items()}
    c_mean = np.mean([err["control", s] for s in SEEDS], axis=0)
    t_mean = np.mean([err["treatment", s] for s in SEEDS], axis=0)
    mse_c, mse_t = float(c_mean.mean()), float(t_mean.mean())
    gain = 1 - mse_t / mse_c
    per_seed_c = [float(err["control", s].mean()) for s in SEEDS]
    per_seed_t = [float(err["treatment", s].mean()) for s in SEEDS]
    c_gap = (max(per_seed_c) - min(per_seed_c)) / mse_c
    ci = boot_ci(c_mean - t_mean, c_mean, game)

    def sub(mask):
        return {"rows": int(mask.sum()),
                "mse_control": round(float(c_mean[mask].mean()), 5),
                "mse_treatment": round(float(t_mean[mask].mean()), 5),
                "relative_gain": round(1 - float(t_mean[mask].mean() / c_mean[mask].mean()), 5)}

    bands = {f"{lo}-{lo + 9}": sub((lines >= lo) & (lines < lo + 10))
             for lo in range(320, CAP, 10) if ((lines >= lo) & (lines < lo + 10)).any()}
    odd_key = "network_odd_loss"
    odd_c = [ranks["control", s][odd_key] for s in SEEDS]
    odd_t = [ranks["treatment", s][odd_key] for s in SEEDS]
    odd_gap = max(odd_c) - min(odd_c)
    gate_a = gain >= 0.02 and ci[0] > 0 and gain > c_gap
    gate_b = float(np.mean(odd_t)) < float(np.mean(odd_c)) - odd_gap
    result |= {
        "heldout": {"rows": int(len(y_ck)), "games": int(len(np.unique(game))),
                    "mse_control_seed_mean": round(mse_c, 5),
                    "mse_treatment_seed_mean": round(mse_t, 5),
                    "mse_control_per_seed": [round(v, 5) for v in per_seed_c],
                    "mse_treatment_per_seed": [round(v, 5) for v in per_seed_t],
                    "relative_gain": round(gain, 5), "relative_gain_95": ci,
                    "control_seed_gap_relative": round(c_gap, 5),
                    "by_band": bands, "well_not_9": sub(ck_well != 9),
                    "well_is_9": sub(ck_well == 9)},
        "ranking_39plus": {"control": {str(s): ranks["control", s] for s in SEEDS},
                           "treatment": {str(s): ranks["treatment", s] for s in SEEDS},
                           "odd_loss_control_mean": round(float(np.mean(odd_c)), 4),
                           "odd_loss_treatment_mean": round(float(np.mean(odd_t)), 4),
                           "odd_loss_control_seed_gap": round(odd_gap, 4)},
        "gate": {"a_predicts_better": bool(gate_a), "b_ranks_no_worse": bool(gate_b),
                 "open": bool(gate_a and gate_b)},
        "training_logs": logs}
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("check", "run"))
    parser.add_argument("--threads", type=int, default=24)
    args = parser.parse_args()
    if args.mode == "check":
        out = checks(load())
        print(json.dumps(out, indent=1))
        return 0 if out["passed"] else 1
    result = run(args.threads)
    (OUT / "freelook.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result.get("gate", result.get("stopped")), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
