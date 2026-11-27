"""Experiment 056a: fit once, verify legacy wiring, and apply the offline gate."""

from __future__ import annotations

import argparse
import json
from multiprocessing import Pool
import os
from pathlib import Path
import platform
import time

import numpy as np
import torch

from . import (
    experiment020 as e20, experiment023 as e23, experiment033 as e33,
    experiment035 as e35, experiment036 as e36, experiment039 as e39,
    experiment043 as e43, experiment044 as e44, experiment046 as e46,
    experiment047 as e47, experiment055_fit as e55, native, nnue, runner,
)

ROOT = runner.PROJECT_ROOT
OUT = ROOT / "experiments/056a-avx512-nnue"
RUNS = ROOT / "runs/056a"
CONTROL = e55.OUT / "legacy_ctrl.bin"
PARITY_FILES = (
    "runs/036-data/stage2/round3.npz", "runs/036-data/stage2/round3.npz",
    "runs/036-data/stage3/round0.npz", "runs/031-data/round0.npz",
)
REPLAY30 = ROOT / "runs/053/d3v18-B.jsonl"
PROFILE = ROOT / "experiments/054a-search-cache/freelook.json"
BANDS = ("0-129", "130-229", "230-329", "330+")
HASHES = {
    e55.OUT / "result.json": "509d56b0a782ec8bf91d0b9aed167109fef1f08a21c3086daaa53cb8064670cb",
    e55.OUT / "votes.npz": "97831e6e66eb81172e8421decbf8e5f41fc3234de7be2280dd913bac6a65acf9",
    CONTROL: "315e358fd0b320865547929605075fc274e19304d451e8a062ccdbfa44bd89c4",
    ROOT / PARITY_FILES[2]: "6e6d9ddbc369db16e5796af8da191835830b70bae6cd19c7bd58cfa8d64da97b",
    ROOT / PARITY_FILES[3]: "b681ba0756a198a9ce0a54bd5326148ee9d1e8bb0b4d722ca65fa9b758f1ba3f",
    REPLAY30: "9fdd40891513f65eb1cf7cbff924314ed34af6b7b83838e8baa43eb602fabf63",
}
FIT = {"seed": 226, "threads": 8, "steps": 2915, "batch": 4096, "groups": 64,
       "lr": 0.001, "weight_decay": 0.01}
TIMING = {"warmup": 16, "passes": 128, "trials": 9}
BOOT_SEED = 56


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".partial.json")
    temp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def verify_inputs(phase: str) -> tuple[dict, dict]:
    prior = read_json(e55.OUT / "result.json")
    hashes = {e55.OUT / "result.json": HASHES[e55.OUT / "result.json"]}
    original = prior["preconditions"]["P1"]["sha256"]
    if phase == "fit":
        for path in ("runs/036-data/stage2/targets3.npz",
                     *(f"runs/036-data/stage2/round{i}.npz" for i in range(3)),
                     "experiments/044-deep-targets/deep-targets-1494152.npz"):
            hashes[ROOT / path] = original[path]
        hashes[e55.RUNS / "siblings.npz"] = prior["preconditions"]["P6"]["sha256"]
    else:
        for path in (e55.OUT / "votes.npz", CONTROL, ROOT / PARITY_FILES[2], ROOT / PARITY_FILES[3]):
            hashes[path] = HASHES[path]
        for i in e55.VOTE_ROUNDS:
            path = f"runs/036-data/stage2/round{i}.npz"
            hashes[ROOT / path] = original[path]
    actual = {}
    for path, want in hashes.items():
        got = e55._sha(path)
        if got != want:
            raise ValueError(f"{path} SHA-256 {got} != {want}")
        actual[str(path.relative_to(ROOT))] = got
    return prior, actual


def fit() -> dict:
    prior, hashes = verify_inputs("fit")
    sib_path = e55.RUNS / "siblings.npz"
    p6 = e55.p6_from_arrays(sib_path, read_json(e55.RUNS / "siblings.json"), False)
    if p6 != prior["preconditions"]["P6"]["recomputed_from_npz"]:
        raise ValueError("Sibling checks differ from 055's retained record")
    train = e55.load_fitting_data()
    B = e55.baseline_table(train["goal"], train["boards"]["lines"])
    B = np.pad(B, (0, nnue.CAP + 1 - len(B)), mode="edge")
    train_x = torch.from_numpy(nnue.features(train["boards"]))
    resid = torch.from_numpy((train["goal"] - e55.baseline_at(B, train["boards"]["lines"]))
                             .astype(np.float32))
    print(f"Prepared {len(train_x):,} value rows", flush=True)

    siblings = e55.Siblings(sib_path)
    sib_x = torch.from_numpy(nnue.features({
        "columns": siblings.child_columns, "lines": siblings.lines,
        "drought": siblings.drought, "last": siblings.piece,
    }))
    pad = torch.from_numpy(siblings.pad)
    q = torch.from_numpy(siblings.q.astype(np.float32))
    reward = torch.from_numpy(siblings.reward.astype(np.float32))
    b = torch.from_numpy(e55.baseline_at(B, siblings.lines).astype(np.float32))
    sibling_groups = siblings.groups
    del siblings, train
    print(f"Prepared {sibling_groups:,} usable sibling groups", flush=True)

    torch.set_num_threads(FIT["threads"])
    torch.set_float32_matmul_precision("highest")
    torch.manual_seed(FIT["seed"])
    model = nnue.Nnue()
    opt = torch.optim.AdamW(model.parameters(), lr=FIT["lr"], weight_decay=FIT["weight_decay"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=FIT["steps"])
    start = time.monotonic()
    log = []
    for step in range(1, FIT["steps"] + 1):
        rows = torch.randint(len(train_x), (FIT["batch"],))
        groups = torch.randint(sibling_groups, (FIT["groups"],))
        at = pad[groups]
        keep = at >= 0
        roots = at[keep]
        x = torch.cat((train_x[rows], sib_x[roots])).float()
        value, ranked = model(x).split((len(rows), len(roots)))
        val_loss = e55.hl_loss(value, e55.hl_probs(resid[rows]))
        student, teacher = torch.zeros(keep.shape), torch.zeros(keep.shape)
        student[keep] = reward[roots] + b[roots] + e55.hl_readout(ranked)
        teacher[keep] = q[roots]
        rank_loss = e55.ranking_kl(student, teacher, keep)
        loss = val_loss + e55.RANK["alpha"] * rank_loss
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        sched.step()
        if step % 250 == 0 or step == FIT["steps"]:
            log.append({"step": step, "value_loss": val_loss.item(), "ranking_kl": rank_loss.item(),
                        "seconds": round(time.monotonic() - start, 1)})
            print(log[-1], flush=True)

    RUNS.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "baseline": torch.from_numpy(B)}, RUNS / "nnue.pt")
    (RUNS / "nnue.bin").write_bytes(nnue.export(model, B))
    result = {
        "versions": runner._record_versions(), "library": e35.library_record(),
        "torch": torch.__version__, "numpy": np.__version__, "settings": FIT,
        "hl": e55.HL, "ranking": e55.RANK, "sha256": hashes,
        "value_rows": train_x.shape[0], "sibling_groups": sibling_groups,
        "usable_roots": len(sib_x), "p6": p6, "fit_log": log,
        "weights": {name: e55._sha(RUNS / name) for name in ("nnue.pt", "nnue.bin")},
    }
    write_json(RUNS / "fit.json", result)
    return result


def load_votes() -> dict:
    """Rejoin the hash-pinned vote choices to their original cache rows."""
    saved = e23._load_npz(e55.OUT / "votes.npz")
    parents, children = [], []
    for r in e55.VOTE_ROUNDS:
        data = e23._load_npz(e36._round_path(e44.STAGE, r))
        p, c, _ = e43.search_pairs(data)
        ok = e43.validate_pairs(data, p, c)
        at = e44.sample_votes(ok, e44.BOARDS)
        part = saved["round"] == r
        if not np.array_equal(p[at], saved["parent_cache"][part]):
            raise ValueError(f"Round {r}: vote parent indices differ")
        parent = e23._rows(e33._split(data, p[at]))
        child = e23._rows(e33._split(data, c[at]))
        if not (np.array_equal(parent[:, 10], saved["parent_lines"][part])
                and np.array_equal(child[:, 13], saved["piece"][part])
                and np.array_equal(child[:, :10], saved["stored_cols"][part])
                and np.array_equal(child[:, 10], saved["stored_lines"][part])):
            raise ValueError(f"Round {r}: vote context or stored boards differ")
        parents.append(parent)
        children.append(child)
    return saved | {"parent_rows": np.concatenate(parents), "child_rows": np.concatenate(children)}


def agree(model: nnue.Nnue, baseline: np.ndarray, net: bytes) -> dict:
    votes = load_votes()
    control = e55.native_choices_hits(CONTROL, votes)
    p4 = e55.p4_record(control, votes)
    if not p4["passed"] or not np.array_equal(control["primary"], votes["legacy_ctrl_primary"]):
        raise ValueError(f"Native control did not reproduce 055: {p4}")
    children = e55.enumerate_children(votes["parent_rows"], votes["piece"],
                                      votes["child_rows"][:, native.WIDTH + 2])
    shared = e55.hits_from_python(votes, children, e55.legacy_scores(CONTROL.read_bytes(), children))
    if not np.array_equal(shared["lines"], control["lines"]) or not np.array_equal(
        shared["cols"], control["cols"]
    ):
        raise ValueError("Shared one-piece scorer did not reproduce the control's chosen boards")

    x = nnue.features(children)
    native_val, _ = nnue.native_values(net, nnue.board_rows(children))
    reward = children["reward"] / e55.UNIT
    val = {"nnue": native_val}
    for tag, quantized in (("qat", True), ("float32", False)):
        val[tag] = nnue.values(model, baseline, x, children["lines"], quantized=quantized)
    arms = {k: e55.hits_from_python(votes, children, reward + v) for k, v in val.items()}
    arm = arms["nnue"]
    reference = control["primary"]

    def same_move(want: dict) -> np.ndarray:
        return e55.board_match(arm["cols"], arm["lines"], want["cols"], want["lines"])

    same_float, same_qat = same_move(arms["float32"]), same_move(arms["qat"])
    rng = np.random.default_rng(BOOT_SEED)

    def compare(mask: np.ndarray) -> dict:
        n = int(mask.sum())
        return {
            **e55.paired(reference[mask], arm["primary"][mask], rng),
            "native_qat_same": int(same_qat[mask].sum()),
            "float32_same": int(same_float[mask].sum()),
            "float32_same_share": float(same_float[mask].sum() / n),
            "float32_teacher_matches": int(arms["float32"]["primary"][mask].sum()),
            "phase3_rank_teacher_matches": int(votes["feat_v2_rank_primary"][mask].sum()),
        }

    band = nnue.bands(votes["parent_lines"])
    result = {
        "control_native_shared_board_matches": len(reference),
        "reachable_afterstates": len(x),
        "max_afterstate_value_diff_tetrises": float(np.max(np.abs(native_val - val["qat"]))),
        "pooled": compare(np.ones(len(reference), bool)),
        "rounds": {str(r): compare(votes["round"] == r) for r in e55.VOTE_ROUNDS},
        "bands": {BANDS[i]: compare(band == i) for i in range(2)},
    }
    np.savez_compressed(
        RUNS / "moves.npz", round=votes["round"], parent_cache=votes["parent_cache"],
        parent_lines=votes["parent_lines"], teacher_columns=votes["deep_cols"],
        teacher_lines=votes["deep_lines"], **{
            f"{tag}_{k}": v for tag, moves in (("control", control), *arms.items())
            for k, v in moves.items() if k in ("cols", "lines", "primary")
        },
    )
    return result


def parity_boards() -> tuple[dict, np.ndarray]:
    rng = np.random.default_rng(BOOT_SEED)
    draws, refs = [], []
    for band, path in enumerate(PARITY_FILES):
        data = e23._load_npz(ROOT / path)
        rows = np.flatnonzero(nnue.bands(data["lines"]) == band)
        at = rng.choice(rows, 500, replace=False)
        draws.append({k: data[k][at] for k in ("columns", "lines", "drought", "last")})
        refs.extend(at)
    return {k: np.concatenate([d[k] for d in draws]) for k in draws[0]}, np.array(refs)


def parity(model: nnue.Nnue, baseline: np.ndarray, net: bytes,
           boards: dict, rows: np.ndarray, refs: np.ndarray) -> dict:
    x = nnue.features(boards)
    ref = nnue.values(model, baseline, x, boards["lines"], quantized=True)
    vector, feat = nnue.native_values(net, rows, read_features=True)
    scalar, _ = nnue.native_values(net, rows, scalar=True)
    same = np.all(x == feat, axis=1)
    err = np.abs(vector - ref)
    np.savez_compressed(RUNS / "parity.npz", rows=rows, source_rows=refs, torch=ref,
                        vnni=vector, scalar=scalar, feature_parity=same)
    return {
        "boards": len(rows), "feature_matches": int(same.sum()),
        "scalar_vnni_exact_matches": int((vector == scalar).sum()),
        "max_error_tetrises": float(err.max()),
        "max_error_by_band": {name: float(err[i * 500:(i + 1) * 500].max())
                              for i, name in enumerate(BANDS)},
        "passed": bool(same.all() and np.array_equal(vector, scalar) and err.max() < 0.002),
    }


def timing(net: bytes, rows: np.ndarray, requested_cpu: int | None) -> dict:
    cpu_set = os.sched_getaffinity(0)
    cpu = min(cpu_set) if requested_cpu is None else requested_cpu
    os.sched_setaffinity(0, {cpu})
    try:
        control = CONTROL.read_bytes()
        parameters = {k: TIMING[k] for k in ("warmup", "passes")}
        result = {}
        for name, part in (("pooled", rows), *((name, rows[i * 500:(i + 1) * 500])
                                               for i, name in enumerate(BANDS))):
            trials = []
            for i in range(TIMING["trials"]):
                trial = {}
                for candidate in ((False, True) if i % 2 == 0 else (True, False)):
                    tag = "nnue" if candidate else "control"
                    us, checksum = nnue.benchmark(net if candidate else control, part,
                                                  quantized=candidate, **parameters)
                    trial[tag] = {"us_per_board": us, "checksum": checksum}
                trials.append(trial)
            median = {tag: float(np.median([r[tag]["us_per_board"] for r in trials]))
                      for tag in ("nnue", "control")}
            result[name] = {"boards": len(part), "trials": trials, "median_us_per_board": median,
                            "evaluator_speedup": median["control"] / median["nnue"]}
            print(name, median, flush=True)
    finally:
        os.sched_setaffinity(0, cpu_set)
    return {"cpu": cpu, "has_vnni": nnue.has_vnni(), "settings": TIMING, "cases": result}


def gate(agreement: dict, speed: dict, parity_result: dict) -> dict:
    saved = read_json(PROFILE)["formats"]["v36"]
    share_by_band = {
        name: saved["search_share_of_game"] * sum(
            saved["by_band"][f"{level} {phase}"]["share_of_search"]
            for phase in ("commit", "adjust")
        ) for name, level in zip(BANDS, ("18", "19-28"))
    }
    total = sum(share_by_band.values())
    projected = 1 / (1 - total + sum(
        share / speed["cases"][name]["evaluator_speedup"] for name, share in share_by_band.items()
    ))
    pooled, bands = agreement["pooled"], agreement["bands"]
    agreement_rows = (pooled, *bands.values())
    bands_ok = all(b["gain_matches"] >= 0 for b in bands.values())
    checks = {
        "value_feature_parity": parity_result["passed"],
        "vnni": speed["has_vnni"],
        "speed": all(case["median_us_per_board"]["nnue"] <= 1.5 for case in speed["cases"].values()),
        "float32_move_parity": all(r["float32_same_share"] >= 0.99 for r in agreement_rows),
        "quality_path": pooled["gain_matches"] >= 60 and bands_ok,
        "tie_path": pooled["gain_matches"] >= 0 and bands_ok and projected >= 2,
    }
    passed = (all(checks[k] for k in ("value_feature_parity", "vnni", "speed", "float32_move_parity"))
              and (checks["quality_path"] or checks["tie_path"]))
    return {"checks": checks, "passed": passed, "projected_game_speedup": projected,
            "eligible_time_share": share_by_band, "zero_cost_speedup_ceiling": 1 / (1 - total),
            "profile_sha256": e55._sha(PROFILE),
            "verdict": "conditional probe" if passed else "stop before candidate games"}


def _wiring_job(job: tuple) -> dict:
    fmt, seed, want, inputs, ids = job
    state = e20._identity(seed)
    if fmt == "20hz":
        got = e47._row_job((e47.BASE, seed, state, ids))
        row = got["row"]
        diff = [k for k in e47.ROW_FIELDS if row[k] != want[k]]
        masks_match = got["inputs"] == inputs
    else:
        episode = e46._job((e46.BASE, seed))
        row = e39.game_record(episode, state, ids)
        # Compare outcome and settings across additive ABI changes; identity
        # of the new producer is recorded separately.
        diff = [k for k in e46.row_differences(row, want) if k != "library"]
        masks_match = episode["inputs"] == inputs
    return {"seed": seed, "inputs_match": masks_match, "fields_differing": diff,
            "score": row["score"], "lines": row["lines"], "final_state_hash": row["final_state_hash"],
            "wall_seconds": row["wall_seconds"], "matched": masks_match and not diff}


def wiring(jobs: int) -> dict:
    v36 = e47.stored()
    v36_ids = e47.run_ids(e47.BASE, e47._abs(e47.BASE_GAMES), "probe A")
    d3v18 = e46.base_rows()
    d3v18_ids = e46.run_ids(e46.BASE, e46.PROBE_B)
    if e55._sha(REPLAY30) != HASHES[REPLAY30]:
        raise ValueError("053's d3v18 inputs have changed")
    replay = {r["seed"]: r for r in e39.read_records(REPLAY30)}
    work = []
    for s20, s30 in zip(e47.probe_a()[:28], e46.probe_b()[:28]):
        want20 = e47.stored_row(v36[s20], e20._identity(s20))
        work.append(("20hz", s20, want20, v36[s20]["inputs"], v36_ids))
        if not replay[s30]["matches_stored"] or any(
            replay[s30][k] != d3v18[s30][k] for k in ("score", "lines", "final_state_hash")
        ):
            raise ValueError(f"053 replay outcome differs from 041 for seed {s30}")
        work.append(("30hz", s30, d3v18[s30], replay[s30]["inputs"], d3v18_ids))
    start = time.monotonic()
    by_format = {"20hz": [], "30hz": []}
    with Pool(jobs) as pool:
        for job, result in zip(work, pool.imap(_wiring_job, work)):
            print(job[0], result["seed"], "match" if result["matched"] else result, flush=True)
            by_format[job[0]].append(result)
    matches = {fmt: sum(r["matched"] for r in games) for fmt, games in by_format.items()}
    result = {"matched": matches, "games": by_format, "jobs": jobs,
              "wall_seconds": round(time.monotonic() - start, 1),
              "library": e35.library_record(), "versions": runner._record_versions(),
              "passed": all(n == 28 for n in matches.values())}
    write_json(RUNS / "wiring.json", result)
    return result


def offline(cpu: int | None) -> dict:
    prior, hashes = verify_inputs("offline")
    sizes = read_json(RUNS / "fit.json")
    wire = read_json(RUNS / "wiring.json")
    library, versions = e35.library_record(), runner._record_versions()
    if not wire["passed"] or wire["library"] != library or wire["versions"]["engine"] != versions["engine"]:
        raise ValueError("Wiring did not pass on this native library and engine")
    for name, digest in sizes["weights"].items():
        if e55._sha(RUNS / name) != digest:
            raise ValueError(f"{name} differs from the fit record")
    saved = torch.load(RUNS / "nnue.pt", map_location="cpu", weights_only=True)
    model = nnue.Nnue().eval()
    model.load_state_dict(saved["state_dict"])
    baseline = saved["baseline"].numpy()
    net = (RUNS / "nnue.bin").read_bytes()
    if net != nnue.export(model, baseline):
        raise ValueError("Export does not reproduce the fitted network")

    torch.set_num_threads(FIT["threads"])
    boards, refs = parity_boards()
    rows = nnue.board_rows(boards)
    checks = parity(model, baseline, net, boards, rows, refs)
    if not checks["passed"]:
        write_json(RUNS / "parity-failure.json", checks)
        raise ValueError(f"Feature/value parity failed: {checks}")
    agreement = agree(model, baseline, net)
    print("Pooled agreement", agreement["pooled"], flush=True)
    # Run timing after all PyTorch worker activity has completed.
    speed = timing(net, rows, cpu)
    result = {
        "experiment": OUT.name, "library": library, "versions": versions,
        "cpu": platform.processor(), "platform": platform.platform(),
        "comparator": str(CONTROL.relative_to(ROOT)), "prior_verdict": prior["verdict"],
        "sha256": hashes, "fit": sizes, "wiring": wire["matched"],
        "parity": checks, "agreement": agreement, "speed": speed,
        "gate": gate(agreement, speed, checks),
        "artifacts": {name: e55._sha(RUNS / name) for name in
                      ("fit.json", "wiring.json", "moves.npz", "parity.npz")},
    }
    write_json(RUNS / "result.json", result)
    print(result["gate"], flush=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fit")
    commands.add_parser("wiring").add_argument("--jobs", type=int, default=16)
    commands.add_parser("offline").add_argument("--cpu", type=int)
    args = parser.parse_args()
    if args.command == "fit":
        fit()
    elif args.command == "wiring":
        return 0 if wiring(args.jobs)["passed"] else 1
    else:
        offline(args.cpu)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
