"""Trace 057's two collapsed guarded pilot games (trace-plan.md).

    CUDA_VISIBLE_DEVICES=GPU-952f24f9-5e4e-ac09-d7cd-bb96364ad3b1 \\
        .venv/bin/python experiments/057-v18-calibration/collapse_trace.py --out runs/057/trace.json

The GPU reproduction is cached in ``runs/057/trace-batches.npz`` and reused when its
games still match the archive. Every other stage runs on the CPU from the recorded points.
"""

import argparse
import base64
import gzip
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import sys
import time

import numpy as np
import torch

from block_stack_ai import engine, native
from block_stack_ai import experiment033 as e33, experiment047 as e47
from block_stack_ai import experiment056b as offline, experiment056b_frontier as f56
from block_stack_ai import experiment057_frontier as g57
from block_stack_ai.pieces import PIECES

DIRECTORY = Path(__file__).resolve().parent
SEEDS = (19431, 42641)
GRID = {19431: 8, 42641: 16}
CONTROL_SEED = 19431
RECOVERED = 130
AHEAD = 2  # batches compared after the changed one
BISECTIONS = 10
PERCENTILES = (10, 25, 50, 75, 100)
JOBS = 28
STRIDE = f56.STRIDE
PILOT = DIRECTORY / "pilot-games.json.gz"
CACHE = g57.RUNS / "trace-batches.npz"


class Abort(Exception):
    pass


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pilot_games() -> dict[int, dict]:
    pilot = g57.read(DIRECTORY / "pilot.json")
    if g57.sha(PILOT) != pilot["games_sha256"]:
        raise ValueError("The pilot archive differs from pilot.json")
    with gzip.open(PILOT, "rt", encoding="utf-8") as stream:
        return {g["seed"]: g for g in json.load(stream) if g["seed"] in SEEDS}


def same_result(got: dict, want: dict) -> list[str]:
    return [k for k, v in want.items() if k != "decision_seconds" and got.get(k) != v]


# ---------------------------------------------------------------- 1. reproduce on the GPU

def reproduce(archived: dict[int, dict]) -> dict:
    audit = g57.load_audit_module()
    device = torch.device("cuda:0")
    gpu = offline.require_idle_gpu(device)
    found, arrays = {}, {}
    with audit.worker(device) as evaluate:
        for seed in SEEDS:
            batches, errors = [], []

            @native.FrontierValues
            def record(rows, count, values):
                try:
                    compact = np.ctypeslib.as_array(rows, (count * STRIDE,)).reshape(count, STRIDE)
                    points = evaluate(compact)
                    np.ctypeslib.as_array(values, (count,))[:] = points
                    batches.append((compact.copy(), points.copy()))
                    return 0
                except Exception as error:  # noqa: BLE001 - reported after the game
                    errors.append(error)
                    return -1

            try:
                episode = f56.play_checked(seed, record, g57.GUARD, g57.AGENT)
            except native.NativeError:
                if errors:
                    raise errors[0]
                raise
            want = archived[seed]
            differing = same_result(episode["result"], want["result"])
            if episode["inputs"] != want["inputs"] or differing:
                raise ValueError(f"Seed {seed} did not reproduce the archive: {differing}")
            if len(batches) != want["frontier_batches"] or \
                    sum(len(r) for r, _ in batches) != want["frontier_boards"]:
                raise ValueError(f"Seed {seed}: batch counts differ from the archive")
            arrays[f"{seed}_sizes"] = np.array([len(r) for r, _ in batches])
            arrays[f"{seed}_rows"] = np.concatenate([r for r, _ in batches])
            arrays[f"{seed}_points"] = np.concatenate([p for _, p in batches])
            found[seed] = {"inputs_match": True, "batches": len(batches),
                           "boards": int(arrays[f"{seed}_sizes"].sum())}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CACHE, **arrays)
    return {"gpu_uuid": gpu, "games": found}


def load_batches() -> dict[int, list[tuple[np.ndarray, np.ndarray]]]:
    data = np.load(CACHE)
    out = {}
    for seed in SEEDS:
        ends = np.cumsum(data[f"{seed}_sizes"])
        rows = np.split(data[f"{seed}_rows"], ends[:-1])
        points = np.split(data[f"{seed}_points"], ends[:-1])
        out[seed] = list(zip(rows, points))
    return out


# ---------------------------------------------------------------- CPU workers

_net = None
_batches = None


def init_worker() -> None:
    global _net, _batches
    _net = e47.e36._bytes(e47.network_paths(e47.BASE)["early"])
    _batches = load_batches()


def dump_rows(compact: np.ndarray) -> bytes:
    dump = np.zeros((len(compact), native.DUMP_STRIDE), dtype=np.int32)
    dump[:, :native.WIDTH + 1] = compact[:, :native.WIDTH + 1]
    dump[:, native.WIDTH + 2:native.WIDTH + 4] = compact[:, -2:]
    return dump.tobytes()


def shallow(compact: np.ndarray) -> np.ndarray:
    return np.array(native.net_values(_net, dump_rows(compact), line_cap=430, start_level=18))


def score_batch(job: tuple[int, int]) -> tuple[int, int, np.ndarray, np.ndarray]:
    seed, k = job
    compact, _ = _batches[seed][k]
    backup, _ = native.backup_values(_net, dump_rows(compact), line_cap=430, start_level=18,
                                     double_killscreen=True, tap_interval=3)
    return seed, k, shallow(compact), np.array(backup)


def play(seed: int, values_for) -> tuple[dict | None, list[np.ndarray]]:
    """Play the guarded game with ``values_for(i, rows)`` as batch i's points; it may raise
    Abort to stop. Returns the result (None if aborted) and every batch's boards."""
    seen, errors = [], []

    @native.FrontierValues
    def callback(rows, count, values):
        try:
            compact = np.ctypeslib.as_array(rows, (count * STRIDE,)).reshape(count, STRIDE).copy()
            seen.append(compact)
            np.ctypeslib.as_array(values, (count,))[:] = values_for(len(seen) - 1, compact)
            return 0
        except Exception as error:  # noqa: BLE001 - re-raised below
            errors.append(error)
            return -1

    try:
        played = e47._game(seed, e47.BASE, frontier=callback, frontier_guard=g57.GUARD)
    except native.NativeError:
        if errors and isinstance(errors[0], Abort):
            return None, seen
        if errors:
            raise errors[0]
        raise
    return played, seen


def recorded_points(seed: int, i: int, compact: np.ndarray) -> np.ndarray:
    rows, points = _batches[seed][i]
    if not np.array_equal(rows, compact):
        raise ValueError(f"Seed {seed}: batch {i} left the recorded game")
    return points


def signature(rows: list[np.ndarray], inputs: bytes | None) -> str:
    digest = hashlib.sha256()
    for compact in rows:
        digest.update(np.ascontiguousarray(compact, dtype=np.int32).tobytes())
        digest.update(b"|")
    digest.update(b"end:" + inputs if inputs is not None else b"open")
    return digest.hexdigest()


def recorded_signature(seed: int, k: int, inputs: bytes) -> str:
    batches = _batches[seed]
    after = [rows for rows, _ in batches[k + 1:k + 1 + AHEAD]]
    return signature(after, inputs if k + AHEAD >= len(batches) else None)


def what_follows(job: tuple[int, int, np.ndarray]) -> str:
    """Batch k gets ``points``; the signature of the next ``AHEAD`` batches (or the end)."""
    seed, k, points = job

    def values_for(i, compact):
        if i < k:
            return recorded_points(seed, i, compact)
        if i == k:
            recorded_points(seed, i, compact)
            return points
        if i == k + AHEAD:
            raise Abort
        return points_after(i, compact)

    def points_after(i, compact):
        rows, recorded = _batches[seed][i] if i < len(_batches[seed]) else (None, None)
        if rows is not None and np.array_equal(rows, compact):
            return recorded
        return shallow(compact)  # off the recording: any value, only the boards are compared

    played, seen = play(seed, values_for)
    return signature(seen[k + 1:], None if played is None else played["inputs"])


def branch(job: tuple[int, int]) -> dict:
    """The guarded game through batch k, then native shallow values (the v36 rule)."""
    seed, k = job
    tick = time.perf_counter()

    def values_for(i, compact):
        return recorded_points(seed, i, compact) if i <= k else shallow(compact)

    played, _ = play(seed, values_for)
    return {"seed": seed, "after_batch": k, "score": played["score"], "lines": played["lines"],
            "pieces": played["pieces"], "seconds": time.perf_counter() - tick}


def control(seed: int) -> dict:
    """Native shallow values everywhere: the guard adds nothing, so this must be v36."""
    played, _ = play(seed, lambda i, compact: shallow(compact))
    want = e47.stored()[seed]
    fields = ("score", "lines", "frames", "pieces", "adjusts", "switches", "final_state_hash")
    return {"seed": seed, "inputs_match_v36": played["inputs"] == base64.b64decode(want["inputs"]),
            "fields_differing": [k for k in fields if played[k] != want["result"][k]],
            "score": played["score"], "lines": played["lines"]}


def classification(job: tuple[int, list[np.ndarray]]) -> dict:
    """Recorded points on the leaves we score as admitted, shallow values elsewhere. If our
    B and d agree with the native guard, the guard sees no change and the game is identical."""
    seed, masks = job

    def values_for(i, compact):
        points = recorded_points(seed, i, compact)
        return np.where(masks[i], points, shallow(compact))

    played, _ = play(seed, values_for)
    return {"seed": seed, "lines": played["lines"], "inputs": played["inputs"]}


def bisect(job: tuple[int, int, np.ndarray, np.ndarray, np.ndarray, str]) -> dict:
    """The smallest fraction s of the admitted corrections (prior + s d) whose play differs
    from native play at batch k, after BISECTIONS halvings of [0, 1]."""
    seed, k, prior, spatial, admitted, native_signature = job
    low, high, steps = 0.0, 1.0, []
    for _ in range(BISECTIONS):
        middle = (low + high) / 2
        points = np.where(admitted, prior + middle * (spatial - prior), prior)
        changed = what_follows((seed, k, points)) != native_signature
        steps.append({"fraction": middle, "differs_from_native": changed})
        low, high = (low, middle) if changed else (middle, high)
    return {"seed": seed, "batch": k, "smallest_fraction_changing": high, "steps": steps}


# ---------------------------------------------------------------- engine view of the game

def pieces_of(seed: int, inputs: bytes) -> list[dict]:
    frozen = e33._frozen()[0]
    found, count = [], -1
    with engine.create_game(**frozen["game"], seed=seed) as game:
        for action in inputs:
            state = game.state
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                heights = [next((20 - y for y, row in enumerate(state.board) if row[x]), 0)
                           for x in range(native.WIDTH)]
                found.append({"piece_count": count, "frame": state.frame, "lines": state.lines,
                              "score": state.score, "piece": state.current_piece,
                              "next": state.next_piece, "max_height": max(heights)})
            game.step(action)
    return found


def label_batches(batches, pieces) -> list[dict]:
    """A commit batch opens each piece; an adjust batch follows its piece's commit and holds
    only that piece's preview."""
    labels, piece = [], -1
    for i, (rows, _) in enumerate(batches):
        kinds = set(rows[:, -1].tolist())
        adjust = (labels and labels[-1]["kind"] == "commit" and len(kinds) == 1 and
                  PIECES[next(iter(kinds))] == pieces[piece]["next"])
        if not adjust:
            piece += 1
        labels.append({"batch": i, "kind": "adjust" if adjust else "commit", "piece": piece,
                       **{k: pieces[piece][k] for k in ("frame", "lines", "score", "max_height")}})
    return labels


# ---------------------------------------------------------------- the trace

def summarize_leaves(prior, backup, spatial):
    d = spatial - prior
    admitted = (backup > 0) & (np.abs(d) <= g57.LIMIT)
    out = {"boards": int(len(d)), "admitted": int(admitted.sum()),
           "nonpositive_backup": int((backup <= 0).sum()),
           "outside_limit": int((np.abs(d) > g57.LIMIT).sum()),
           "backup_points": {"min": float(backup.min()), "median": float(np.median(backup)),
                             "max": float(backup.max())}}
    if admitted.any():
        b, c = backup[admitted], g57.WEIGHT * d[admitted]
        out["admitted_backup_points"] = {"min": float(b.min()), "median": float(np.median(b)),
                                         "max": float(b.max())}
        out["admitted_correction_points"] = {"min": float(c.min()), "max": float(c.max()),
                                             "mean_abs": float(np.abs(c).mean())}
        out["admitted_below_100k_backup"] = int((b < 100_000).sum())
    return out, admitted


def trace(out: Path) -> dict:
    archived = pilot_games()
    started = time.perf_counter()
    reproduced = None
    if CACHE.exists():
        data = np.load(CACHE)
        if all(len(data[f"{s}_sizes"]) == archived[s]["frontier_batches"] for s in SEEDS):
            reproduced = {"cached": str(CACHE.relative_to(g57.runner.PROJECT_ROOT)),
                          "cache_sha256": g57.sha(CACHE)}
    if reproduced is None:
        reproduced = reproduce(archived) | {"cache_sha256": g57.sha(CACHE)}
    init_worker()
    batches = _batches
    context = get_context("fork")
    with context.Pool(JOBS, initializer=init_worker) as pool:
        # 1b. control, 2. scoring
        control_task = pool.apply_async(control, (CONTROL_SEED,))
        scored = {seed: [None] * len(batches[seed]) for seed in SEEDS}
        for seed, k, prior, backup in pool.imap_unordered(
                score_batch, [(s, k) for s in SEEDS for k in range(len(batches[s]))], chunksize=4):
            scored[seed][k] = (prior, backup)
        leaves, admitted = {}, {}
        for seed in SEEDS:
            leaves[seed], admitted[seed] = zip(*(summarize_leaves(p, b, batches[seed][k][1])
                                                 for k, (p, b) in enumerate(scored[seed])))
        check = pool.map(classification, [(s, list(admitted[s])) for s in SEEDS])
        classification_ok = {c["seed"]: c["inputs"] == base64.b64decode(archived[c["seed"]]["inputs"])
                             for c in check}
        print("classification", classification_ok, flush=True)

        # 3. changed decisions
        jobs = [(s, k, scored[s][k][0]) for s in SEEDS for k in range(len(batches[s]))]
        native_signatures = dict(zip([(s, k) for s, k, _ in jobs],
                                     pool.map(what_follows, jobs, chunksize=1)))
        changed = {s: [native_signatures[(s, k)] !=
                       recorded_signature(s, k, base64.b64decode(archived[s]["inputs"]))
                       for k in range(len(batches[s]))] for s in SEEDS}
        print("changed", {s: sum(c) for s, c in changed.items()},
              f"{time.perf_counter() - started:.0f} s", flush=True)

        # 4. branches: grid, then every batch where reaching 130 lines is lost
        grid = sorted({(s, k) for s in SEEDS for k in
                       list(range(0, len(batches[s]), GRID[s])) + [len(batches[s]) - 1]})
        branches = {(b["seed"], b["after_batch"]): b for b in pool.map(branch, grid, chunksize=1)}
        windows = {}
        for seed in SEEDS:
            points = sorted(k for s, k in branches if s == seed)
            failing = [k for k in points if branches[(seed, k)]["lines"] < RECOVERED]
            first_fail = next(k for k in points if all(j in failing for j in points if j >= k))
            last_ok = max([k for k in points if k < first_fail], default=-1)
            windows[seed] = (last_ok, first_fail)
        refine = [(s, k) for s, (a, b) in windows.items() for k in range(a + 1, b)
                  if (s, k) not in branches]
        branches |= {(b["seed"], b["after_batch"]): b for b in pool.map(branch, refine, chunksize=1)}
        transitions = {}
        for seed in SEEDS:
            ks = sorted(k for s, k in branches if s == seed)
            before = {k: branches[(seed, k)]["lines"] >= RECOVERED for k in ks}
            transitions[seed] = [k for a, k in zip(ks, ks[1:]) if k == a + 1 and before[a] and
                                 not before[k]]
            if -1 not in ks and ks[0] == 0 and not before[0]:
                transitions[seed].insert(0, 0)
        print("windows", windows, "transitions", transitions,
              f"{time.perf_counter() - started:.0f} s", flush=True)

        # 5. attribution
        targets = sorted({(s, next(k for k, c in enumerate(changed[s]) if c)) for s in SEEDS} |
                         {(s, k) for s, ks in transitions.items() for k in ks})
        bisected = pool.map(bisect, [(s, k, scored[s][k][0], batches[s][k][1], admitted[s][k],
                                      native_signatures[(s, k)]) for s, k in targets], chunksize=1)
        suppress_jobs, suppress_keys = [], []
        for s, k in targets:
            prior, backup = scored[s][k]
            spatial, keep = batches[s][k][1], admitted[s][k]
            for q in PERCENTILES:
                cut = np.percentile(backup[keep], q) if keep.any() else np.inf
                mask = keep & (backup > cut)
                suppress_jobs.append((s, k, np.where(mask, spatial, prior)))
                suppress_keys.append((s, k, q, float(cut), int((keep & ~mask).sum())))
        suppressed = pool.map(what_follows, suppress_jobs, chunksize=1)
        control_result = control_task.get()

    labels = {s: label_batches(batches[s], pieces_of(s, base64.b64decode(archived[s]["inputs"])))
              for s in SEEDS}
    v36 = e47.stored()
    games = []
    for seed in SEEDS:
        guarded = base64.b64decode(archived[seed]["inputs"])
        reference = base64.b64decode(v36[seed]["inputs"])
        first_frame = next(i for i, (a, b) in enumerate(zip(guarded, reference)) if a != b)
        attribution = []
        for s, k in targets:
            if s != seed:
                continue
            restored = [{"percentile": q, "backup_cut_points": cut, "suppressed": n,
                         "restores_native": sig == native_signatures[(s, k)]}
                        for (s2, k2, q, cut, n), sig in zip(suppress_keys, suppressed)
                        if (s2, k2) == (s, k)]
            prior, backup = scored[s][k]
            keep = admitted[s][k]
            d = batches[s][k][1] - prior
            order = np.argsort(backup)
            attribution.append({
                **labels[s][k], "leaves": leaves[s][k],
                "bisection": next(b for b in bisected if (b["seed"], b["batch"]) == (s, k)),
                "suppression": restored,
                "admitted_leaves": [{"backup_points": float(backup[i]), "d_points": float(d[i]),
                                     "correction_points": float(g57.WEIGHT * d[i]),
                                     "lines": int(batches[s][k][0][i, native.WIDTH])}
                                    for i in order if keep[i]]})
        per_batch = [{**labels[seed][k], "changed": changed[seed][k],
                      "admitted": leaves[seed][k]["admitted"],
                      "admitted_below_100k_backup": leaves[seed][k].get("admitted_below_100k_backup", 0),
                      "min_backup_points": leaves[seed][k]["backup_points"]["min"],
                      "median_backup_points": leaves[seed][k]["backup_points"]["median"]}
                     for k in range(len(batches[seed]))]
        games.append({"seed": seed, "guarded": archived[seed]["result"],
                      "v36": v36[seed]["result"], "first_input_difference_frame": first_frame,
                      "first_changed_batch": next(k for k, c in enumerate(changed[seed]) if c),
                      "changed_batches": sum(changed[seed]), "batches": len(batches[seed]),
                      "classification_consistent": classification_ok[seed],
                      "branch_window": windows[seed], "transitions": transitions[seed],
                      "branches": sorted((b for (s, _), b in branches.items() if s == seed),
                                         key=lambda b: b["after_batch"]),
                      "attribution": attribution, "per_batch": per_batch})
    record = {"versions": offline.runner._record_versions(), "library": offline.library_record(),
              "checkpoint_sha256": f56.WEIGHTS_SHA, "pilot_games_sha256": g57.sha(PILOT),
              "baseline_sha256": e47.BASE_GAMES_SHA256,
              "trace_plan_sha256": g57.sha(DIRECTORY / "trace-plan.md"),
              "guard": {"limit": g57.LIMIT, "weight": g57.WEIGHT}, "reproduction": reproduced,
              "control": control_result, "jobs": JOBS,
              "wall_seconds": time.perf_counter() - started, "games": games}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n",
                   encoding="utf-8")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reproduce-only", action="store_true",
                        help="refresh the GPU cache and stop")
    args = parser.parse_args()
    if str(DIRECTORY) not in sys.path:
        sys.path.insert(0, str(DIRECTORY))
    if args.reproduce_only:
        found = reproduce(pilot_games()) | {"cache_sha256": g57.sha(CACHE)}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(found) + "\n", encoding="utf-8")
        print(json.dumps(found), flush=True)
    else:
        trace(args.out)
