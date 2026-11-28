"""Fit one spatial V18 and score it on the frozen 056b offline gate."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import time

import numpy as np
import torch

from . import experiment055_fit as e55, experiment056a as e56a, runner, spatial_net
from .experiment035 import library_record
from .experiment056a import read_json, write_json

ROOT = runner.PROJECT_ROOT
OUT = ROOT / "experiments/056b-spatial-convnet"
RUNS = ROOT / "runs/056b"
NNUE_MOVES = e56a.OUT / "records/moves.npz"
NNUE_SHA = "34670686392bbd17aac88f43bc16b0e6599b268493bc608f64a6eeffc9c9b877"
WEIGHTS = "spatial-v18.pt"
MOVES = "moves.npz"
COMPARATORS = {"nnue": 4883, "legacy_ctrl": 4901, "feat_v2_rank": 4983}
CONFIG = read_json(OUT / "config.json")
MIN_MATCHES = CONFIG["offline_min_matches"]
SETTINGS = CONFIG["fit"]


class GpuBusyError(RuntimeError):
    """The selected card acquired another compute process before the fit."""


def fit_inputs() -> tuple[dict, dict]:
    prior, hashes = e56a.verify_inputs("fit")
    siblings = e55.read_siblings_record(e55.RUNS / "siblings.npz",
                                        e55.RUNS / "siblings.json", smoke=False)
    if siblings["recomputed_from_npz"] != prior["preconditions"]["P6"]["recomputed_from_npz"]:
        raise ValueError("Sibling checks differ from 055's retained record")
    return hashes, siblings["recomputed_from_npz"]


def vote_inputs() -> dict[str, str]:
    prior = read_json(e55.OUT / "result.json")
    frozen = {
        **{path: e56a.HASHES[path] for path in
           (e55.OUT / "result.json", e55.OUT / "votes.npz", e56a.CONTROL)},
        NNUE_MOVES: NNUE_SHA,
    }
    for r in e55.VOTE_ROUNDS:
        rel = f"runs/036-data/stage2/round{r}.npz"
        frozen[ROOT / rel] = prior["preconditions"]["P1"]["sha256"][rel]
    for path, digest in frozen.items():
        if e55._sha(path) != digest:
            raise ValueError(f"Vote input SHA-256 differs: {path}")
    return {str(path.relative_to(ROOT)): digest for path, digest in frozen.items()}


def hit_flags(reference: dict, columns: np.ndarray, lines: np.ndarray) -> np.ndarray:
    return e55.board_match(columns, lines, reference["teacher_cols"], reference["teacher_lines"])


def prepare_votes() -> tuple[dict, dict, dict]:
    votes = e56a.load_votes()
    native = e55.native_choices_hits(e56a.CONTROL, votes)
    p4 = e55.p4_record(native, votes)
    if not p4["passed"] or not np.array_equal(native["primary"], votes["legacy_ctrl_primary"]):
        raise ValueError(f"The native control did not reproduce the 055 benchmark: {p4}")
    children = e55.enumerate_children(votes["parent_rows"], votes["piece"],
                                      votes["child_rows"][:, spatial_net.WIDTH + 2])
    shared = e55.hits_from_python(votes, children, e55.legacy_scores(e56a.CONTROL.read_bytes(),
                                                                    children))
    if not all(np.array_equal(shared[k], native[k]) for k in ("cols", "lines")):
        raise ValueError("Shared enumeration did not reproduce the native control choices")

    record = {k: votes[k] for k in ("round", "parent_cache", "parent_lines")}
    record.update(teacher_cols=votes["deep_cols"], teacher_lines=votes["deep_lines"],
                  legacy_ctrl_cols=native["cols"], legacy_ctrl_lines=native["lines"],
                  feat_v2_rank_cols=votes["feat_v2_rank_cols"],
                  feat_v2_rank_lines=votes["feat_v2_rank_lines"])
    with np.load(NNUE_MOVES, allow_pickle=False) as nnue:
        keys = {"round": "round", "parent_cache": "parent_cache", "parent_lines": "parent_lines",
                "teacher_cols": "teacher_columns", "teacher_lines": "teacher_lines"}
        if not all(np.array_equal(record[ours], nnue[theirs]) for ours, theirs in keys.items()):
            raise ValueError("056a votes differ from the frozen benchmark")
        record.update(nnue_cols=nnue["nnue_cols"], nnue_lines=nnue["nnue_lines"])
        if not np.array_equal(hit_flags(record, record["nnue_cols"], record["nnue_lines"]),
                              nnue["nnue_primary"]):
            raise ValueError("056a NNUE move flags differ from the recorded boards")
    for name, expected in COMPARATORS.items():
        if hit_flags(record, record[f"{name}_cols"], record[f"{name}_lines"]).sum() != expected:
            raise ValueError(f"{name} did not reproduce {expected} teacher matches")
    return votes, children, record


def require_idle_gpu(device: torch.device) -> str:
    # The launcher uses a UUID so driver index and CUDA ordinal cannot disagree.
    selected = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    if device != torch.device("cuda:0") or not selected.startswith("GPU-") or "," in selected:
        raise ValueError("Set CUDA_VISIBLE_DEVICES to one GPU UUID and use --device cuda:0")
    snapshot = subprocess.check_output(
        ["nvidia-smi", "--query-compute-apps=gpu_uuid", "--format=csv,noheader"],
        text=True,
    )
    if any(selected == line.strip() for line in snapshot.splitlines()):
        raise GpuBusyError(f"{selected} is in use")
    return selected


def residual_values(logits: torch.Tensor, centres: torch.Tensor) -> torch.Tensor:
    return logits.float().softmax(dim=-1) @ centres


def batch_loss(model: spatial_net.SpatialValueNet, rows: torch.Tensor, target: torch.Tensor,
               siblings: torch.Tensor, mask: torch.Tensor, q: torch.Tensor,
               reward_baseline: torch.Tensor, centres: torch.Tensor) -> tuple[torch.Tensor, ...]:
    with torch.autocast(rows.device.type, dtype=torch.bfloat16, enabled=rows.is_cuda):
        value, ranked = model(torch.cat((rows, siblings))).split((len(rows), len(siblings)))
    val_loss = e55.hl_loss(value, target)
    student = torch.zeros_like(q)
    student[mask] = reward_baseline + residual_values(ranked, centres)
    rank_loss = e55.ranking_kl(student, q, mask)
    return val_loss + e55.RANK["alpha"] * rank_loss, val_loss, rank_loss


def fit(out: Path, device: torch.device) -> dict:
    versions = runner._record_versions()
    hashes, sibling_check = fit_inputs()
    data = e55.load_fitting_data()
    boards = data["boards"]
    baseline = e55.baseline_table(data["goal"], boards["lines"])
    residuals = torch.from_numpy((data["goal"] - e55.baseline_at(baseline, boards["lines"]))
                                 .astype(np.float32))
    train = spatial_net.pack(boards)
    siblings = e55.Siblings(e55.RUNS / "siblings.npz")
    roots = spatial_net.pack({"columns": siblings.child_columns, "lines": siblings.lines,
                              "drought": siblings.drought, "last": siblings.piece})
    ranks = torch.from_numpy(siblings.pad)
    q_values = torch.from_numpy(siblings.q.astype(np.float32))
    reward_baseline = torch.from_numpy(
        (siblings.reward + e55.baseline_at(baseline, siblings.lines)).astype(np.float32))
    if len(train) != e55.FIT_ROWS or len(ranks) != 29999:
        raise ValueError("Training split does not match the predeclaration")
    del boards, data, siblings

    torch.manual_seed(SETTINGS["seed"])
    rng = torch.Generator().manual_seed(SETTINGS["seed"])
    model = spatial_net.SpatialValueNet()
    gpu_uuid = require_idle_gpu(device)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    model.to(device=device, memory_format=torch.channels_last)
    train, roots = train.to(device), roots.to(device)
    q_values, reward_baseline = q_values.to(device), reward_baseline.to(device)
    centres = e55.hl_centres().to(device, torch.float32)
    opt = torch.optim.AdamW(model.parameters(), lr=SETTINGS["lr"],
                            weight_decay=SETTINGS["weight_decay"])
    steps = SETTINGS["steps"]
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps)
    print(f"Fitting on {torch.cuda.get_device_name(device)} ({gpu_uuid})", flush=True)
    start = time.monotonic()
    log = []
    for step in range(1, steps + 1):
        rows = torch.randint(len(train), (SETTINGS["batch"],), generator=rng)
        groups = torch.randint(len(ranks), (SETTINGS["groups"],), generator=rng)
        at = ranks[groups]
        keep = at >= 0
        index = at[keep].to(device)
        mask = keep.to(device)
        q = torch.zeros_like(mask, dtype=torch.float32)
        q[mask] = q_values[index]
        target = e55.hl_probs(residuals[rows]).float().to(device)
        loss, value, ranking = batch_loss(model, train[rows.to(device)], target, roots[index],
                                          mask, q, reward_baseline[index], centres)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        scheduler.step()
        if step == 1 or step % 250 == 0 or step == steps:
            if not torch.isfinite(loss).item():
                raise ValueError(f"Nonfinite training loss at step {step}")
            log.append({"step": step, "value_loss": value.item(), "rank_kl": ranking.item(),
                        "seconds": round(time.monotonic() - start, 3)})
            print(log[-1], flush=True)
    temporary = out / "spatial-v18.partial.pt"
    torch.save({"state_dict": model.cpu().state_dict(), "baseline": torch.from_numpy(baseline)},
               temporary)
    temporary.replace(out / WEIGHTS)
    result = {
        "versions": versions, "weights_sha256": e55._sha(out / WEIGHTS),
        "torch": torch.__version__, "torch_cuda": torch.version.cuda, "numpy": np.__version__,
        "gpu": torch.cuda.get_device_name(device), "gpu_uuid": gpu_uuid, "settings": SETTINGS,
        "hl_gauss": e55.HL, "ranking": {**e55.RANK, "groups_per_step": SETTINGS["groups"]},
        "input_sha256": hashes, "value_rows": len(train), "sibling_groups": len(ranks),
        "sibling_roots": len(roots), "sibling_check": sibling_check, "log": log,
        "peak_cuda_bytes": torch.cuda.max_memory_allocated(device),
    }
    write_json(out / "fit.json", result)
    return result


def score(model: spatial_net.SpatialValueNet, children: dict, baseline: np.ndarray,
          device: torch.device) -> np.ndarray:
    centres = e55.hl_centres().to(device, torch.float32)
    packed = spatial_net.pack(children)
    with torch.inference_mode():
        delta = torch.cat([residual_values(model(rows.to(device)), centres).cpu()
                           for rows in packed.split(1024)]).numpy()
    result = delta + e55.baseline_at(baseline, children["lines"]) + children["reward"] / e55.UNIT
    if not np.isfinite(result).all():
        raise ValueError("Nonfinite value on the frozen vote set")
    return result


def agreement(record: dict) -> tuple[dict, dict]:
    for r in e55.VOTE_ROUNDS:
        if (record["round"] == r).sum() != 2000:
            raise ValueError(f"Expected 2,000 votes in round {r}")
    candidate = hit_flags(record, record["spatial_cols"], record["spatial_lines"])
    if len(candidate) != 6000:
        raise ValueError("Expected 6,000 aligned votes")
    comparisons = {}
    for name, expected in COMPARATORS.items():
        control = hit_flags(record, record[f"{name}_cols"], record[f"{name}_lines"])
        if control.sum() != expected:
            raise ValueError(f"{name} teacher matches differ from the frozen comparator")
        comparisons[name] = e55.compare(control, candidate, record["round"], record["parent_lines"])
    matches = int(candidate.sum())
    return comparisons, {"teacher_matches": matches, "required_matches": MIN_MATCHES,
                         "passed": matches >= MIN_MATCHES}


def evaluate(out: Path, device: torch.device, fitted: dict) -> dict:
    if fitted["versions"] != runner._record_versions():
        raise ValueError("Use the original fit revision and engine for evaluation")
    hashes = vote_inputs()
    weights = out / WEIGHTS
    if e55._sha(weights) != fitted["weights_sha256"]:
        raise ValueError("Weights do not match the fit record")
    votes, children, record = prepare_votes()
    saved = torch.load(weights, map_location="cpu", weights_only=True)
    model = spatial_net.SpatialValueNet().eval()
    model.load_state_dict(saved["state_dict"])
    model.to(device=device, memory_format=torch.channels_last)
    scores = score(model, children, saved["baseline"].numpy(), device)
    choices = e55.hits_from_python(votes, children, scores)
    record.update(spatial_cols=choices["cols"], spatial_lines=choices["lines"])
    comparisons, gate = agreement(record)
    temporary = out / "moves.partial.npz"
    np.savez_compressed(temporary, **record)
    temporary.replace(out / MOVES)
    result = {
        "experiment": OUT.name, "protocol_sha256": e55._sha(OUT / "predeclared.md"),
        "fit": fitted, "library": library_record(), "vote_sha256": hashes,
        "moves_sha256": e55._sha(out / MOVES), "native_control_parity": 6000,
        "reachable_afterstates": len(scores), "comparisons": comparisons, "gate": gate,
    }
    write_json(out / "result.json", result)
    print(gate, flush=True)
    return result


def verify(out: Path) -> None:
    result = read_json(out / "result.json")
    if e55._sha(out / WEIGHTS) != result["fit"]["weights_sha256"]:
        raise ValueError("Weights do not match the result")
    if e55._sha(out / MOVES) != result["moves_sha256"]:
        raise ValueError("Votes do not match the result")
    with np.load(out / MOVES, allow_pickle=False) as record:
        comparisons, gate = agreement(record)
    if comparisons != result["comparisons"] or gate != result["gate"]:
        raise ValueError("Retained choices do not reproduce the result")
    print(f"Verified {gate}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "run", "verify"))
    parser.add_argument("--out", type=Path, default=RUNS)
    parser.add_argument("--device", type=torch.device)
    args = parser.parse_args()
    torch.set_num_threads(4)
    if args.command == "prepare":
        hashes, siblings = fit_inputs()
        train = e55.load_fitting_data()
        hashes.update(vote_inputs())
        _, children, _ = prepare_votes()
        print({"input_files": len(hashes), "fit": train["check"], "siblings": siblings,
               "native_control_parity": 6000, "reachable_afterstates": len(children["lines"])},
              flush=True)
    elif args.command == "verify":
        verify(args.out)
    else:
        if args.device is None:
            parser.error("run requires --device cuda:0 and a single CUDA_VISIBLE_DEVICES UUID")
        args.out.mkdir(parents=True, exist_ok=True)
        if (args.out / "result.json").exists():
            verify(args.out)
            return 0
        try:
            fit_record = args.out / "fit.json"
            if fit_record.exists():
                require_idle_gpu(args.device)
                fitted = read_json(fit_record)
            else:
                fitted = fit(args.out, args.device)
        except GpuBusyError as error:
            print(error, flush=True)
            return 75
        evaluate(args.out, args.device, fitted)
        verify(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
