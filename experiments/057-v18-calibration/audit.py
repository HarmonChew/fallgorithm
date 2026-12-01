"""Reproduce the opening of 056b's retained GPU games and inspect its commit scores."""

import argparse
import base64
from collections import deque
from contextlib import contextmanager, nullcontext
import gzip
import json
import multiprocessing as mp
import os
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

from block_stack_ai import engine, native, spatial_net
from block_stack_ai import experiment009 as e9, experiment033 as e33
from block_stack_ai import experiment047 as e47, experiment056b as offline
from block_stack_ai import experiment056b_frontier as frontier
from block_stack_ai.pieces import PIECES

FRAMES = 256
DIRECTORY = Path(__file__).resolve().parent
PROBE_ARCHIVE = frontier.OUT / "frontier-probe-games.json.gz"


def first_difference(left, right):
    return next((i for i, (a, b) in enumerate(zip(left, right, strict=True)) if a != b), None)


def dump_rows(compact):
    dump = np.zeros((len(compact), native.DUMP_STRIDE), dtype=np.int32)
    dump[:, :native.WIDTH + 1] = compact[:, :native.WIDTH + 1]
    dump[:, native.WIDTH + 2:native.WIDTH + 4] = compact[:, -2:]
    return dump.tobytes()


def run_worker(device, rows, values, server, stop, ready):
    if device.type == "cpu":
        # Adapt only autocast. The checkpoint, shared arrays and point conversion are production code.
        with patch.object(torch, "autocast", side_effect=lambda *args, **kwargs: nullcontext()):
            frontier.gpu_worker(device, rows, values, (server,), stop, ready)
    else:
        frontier.gpu_worker(device, rows, values, (server,), stop, ready)


@contextmanager
def worker(device):
    context = mp.get_context("spawn")
    rows = context.RawArray("i", frontier.JOBS * frontier.CAPACITY * frontier.STRIDE)
    values = context.RawArray("d", frontier.JOBS * frontier.CAPACITY)
    client, server = context.Pipe()
    response, ready = context.Pipe(duplex=False)
    stop = context.Event()
    process = context.Process(target=run_worker, args=(device, rows, values, server, stop, ready))
    process.start()
    try:
        if not response.poll(30):
            raise RuntimeError("The frontier worker failed to warm up")
        response.recv()
        packed, scores = frontier.shared_views(rows, values)

        def evaluate(batch):
            count = len(batch)
            packed[0, :count] = batch
            client.send(count)
            if not client.poll(30):
                raise TimeoutError("The frontier worker did not return values")
            client.recv()
            return scores[0, :count].copy()

        yield evaluate
    finally:
        stop.set()
        process.join(5)
        if process.is_alive():
            process.terminate()
            process.join()
        for connection in (client, server, response, ready):
            connection.close()


def prefix(seed, evaluate, record):
    play = native.late_hybrid_game
    errors = []

    def capped(*args, **kwargs):
        return play(*args, **(kwargs | {"frame_cap": FRAMES}))

    @native.FrontierValues
    def callback(rows, count, values):
        try:
            compact = np.ctypeslib.as_array(rows, (count * frontier.STRIDE,)).reshape(count, -1)
            points = evaluate(compact, len(record))
            np.ctypeslib.as_array(values, (count,))[:] = points
            record.append((compact.copy(), points.copy()))
            return 0
        except Exception as error:
            errors.append(error)
            return -1

    with patch.object(native, "late_hybrid_game", side_effect=capped):
        try:
            return e47._game(seed, e47.BASE, frontier=callback)["inputs"]
        except native.NativeError:
            if errors:
                raise errors[0]
            raise


def opening(seed, frozen, rows, points, prior, net):
    with engine.create_game(**frozen["game"], seed=seed) as game:
        state = game.state
        if state.phase != "active" or state.lines or any(map(any, state.board)):
            raise ValueError("The opening is not an empty board")
        piece = state.current_piece
    # Empty opening with two pieces placed: all four roots have seven possible pieces,
    # four kept moves each, zero reward and all afterstates stay in V18.
    if rows.shape != (112, frontier.STRIDE) or rows[:, native.WIDTH].any():
        raise ValueError("The opening does not have the expected 4 × 7 × 4 frontier")
    last = rows[:, -1].reshape(4, 7, 4)
    if not np.array_equal(last, np.broadcast_to(np.arange(7)[None, :, None], last.shape)):
        raise ValueError("The opening frontier is not in native piece order")
    backup, _ = native.backup_values(net, dump_rows(rows), line_cap=430, start_level=18,
                                     double_killscreen=True, tap_interval=3)
    backup = np.array(backup)
    correction = points - prior
    odds = np.array([native.nes_odds(piece, next_piece) for next_piece in PIECES])
    roots = backup.reshape(4, 7, 4).max(axis=2) @ odds
    corrected = (backup + correction).reshape(4, 7, 4).max(axis=2) @ odds
    return {"piece": piece, "native_root_points": roots.tolist(),
            "corrected_root_points": corrected.tolist(), "native_pick": int(roots.argmax()),
            "corrected_pick": int(corrected.argmax()), "native_backup_points": backup.tolist()}


def near_topout(episode, frozen, net, evaluate, legacy):
    """Score the four boards preceding the last four piece spawns of the actual run."""
    samples = deque(maxlen=4)
    last, drought, piece_count = -1, 0, -1
    with engine.create_game(**frozen["game"], seed=episode["seed"]) as game:
        for action in base64.b64decode(episode["inputs"]):
            state = game.state
            if state.phase == "active" and state.piece_count != piece_count:
                piece_count = state.piece_count
                columns = [sum(bool(row[x]) << y for y, row in enumerate(state.board))
                           for x in range(native.WIDTH)]
                samples.append((state.frame, state.score, state.current_piece,
                                columns + [state.lines, drought, last]))
                last = state.piece_id
                drought = 0 if state.current_piece == "I" else drought + 1
            game.step(action)
    compact = np.array([row for _, _, _, row in samples], dtype=np.int32)
    if compact.shape != (4, frontier.STRIDE) or (compact[:, -1] < 0).any():
        raise ValueError("Expected four spawn boards with a previous piece")
    native_points = legacy(compact)
    spatial_points = evaluate(compact)
    backup, children = native.backup_values(net, dump_rows(compact), line_cap=430, start_level=18,
                                            double_killscreen=True, tap_interval=3, children=True)
    children = np.frombuffer(children, dtype=np.int32).reshape(4, len(PIECES), native.DUMP_STRIDE)
    result = []
    for i, (frame, score, piece, row) in enumerate(samples):
        impossible = [p for p, child in zip(PIECES, children[i]) if child[native.WIDTH] < 0]
        stopped_odds = sum(native.nes_odds(PIECES[row[-1]], p) for p in impossible)
        result.append({"frame": frame, "score": score, "current_piece": piece, "board": row,
                       "native_points": native_points[i], "spatial_points": spatial_points[i],
                       "native_backup_points": backup[i], "no_move_probability": stopped_odds,
                       "corrected_backup_points": backup[i] + spatial_points[i] - native_points[i],
                       "remaining_points_in_replay": episode["result"]["score"] - score})
    return result


def audit(device):
    if frontier.sha(frontier.CHECKPOINT) != frontier.WEIGHTS_SHA:
        raise ValueError("Spatial checkpoint SHA-256 differs")
    probe = frontier.read(frontier.OUT / "frontier-probe.json")
    if frontier.sha(PROBE_ARCHIVE) != probe["games_sha256"]:
        raise ValueError("Probe archive SHA-256 differs")
    if device.type == "cuda":
        offline.require_idle_gpu(device)
    with gzip.open(PROBE_ARCHIVE, "rt", encoding="utf-8") as stream:
        gpu = {game["seed"]: game for game in json.load(stream)}
    baseline = e47.stored()
    frozen, _ = e33._frozen()
    net = e47.e36._bytes(e47.network_paths(e47.BASE)["early"])
    torch.set_num_threads(2)
    checkpoint = torch.load(frontier.CHECKPOINT, map_location="cpu", weights_only=True)
    model = spatial_net.SpatialValueNet().eval()
    model.load_state_dict(checkpoint["state_dict"])
    cpu = torch.device("cpu")
    games = []

    def legacy(compact, _index=None):
        return np.array(native.net_values(net, dump_rows(compact), line_cap=430, start_level=18))

    with worker(device) as evaluate:
        for seed in list(baseline)[:4]:
            for episode in (baseline[seed], gpu[seed]):
                if problems := e9._replay(episode, frozen):
                    raise ValueError(problems)
            ref = base64.b64decode(baseline[seed]["inputs"])[:FRAMES]
            recorded = base64.b64decode(gpu[seed]["inputs"])[:FRAMES]
            spatial_batches = []
            played = prefix(seed, lambda rows, _: evaluate(rows), spatial_batches)
            control = prefix(seed, legacy, [])
            suppressed = prefix(seed, lambda rows, i: evaluate(rows) if i else legacy(rows, i), [])
            divergence = first_difference(ref, recorded)
            reaction = e47.e36.e13._limits(frozen).reaction_frames
            if divergence is None or divergence >= reaction or control != ref:
                raise ValueError(f"Seed {seed}: expected a first-commit divergence and exact control")

            compact, worker_values = spatial_batches[0]
            prior = legacy(compact, 0)
            children = {"columns": compact[:, :native.WIDTH], "lines": compact[:, native.WIDTH],
                        "drought": compact[:, -2], "last": compact[:, -1],
                        "reward": np.zeros(len(compact))}
            offline_values = offline.score(model, children, checkpoint["baseline"].numpy(), cpu)
            games.append({"seed": seed, "first_recorded_difference_frame": divergence,
                          "first_worker_difference_from_v36": first_difference(ref, played),
                          "first_worker_difference_from_gpu": first_difference(recorded, played),
                          "opening_matches_archived_gpu": played[:reaction] == recorded[:reaction],
                          "opening_restored_by_suppressing_first_correction":
                              suppressed[:reaction] == ref[:reaction],
                          "max_worker_offline_discrepancy_points": float(np.max(np.abs(
                              worker_values - offline_values * offline.e55.UNIT))),
                          "opening": opening(seed, frozen, compact, worker_values, prior, net),
                          "near_topout": near_topout(gpu[seed], frozen, net, evaluate, legacy),
                          "compact_opening_boards": compact.tolist(),
                          "native_prior_points": prior.tolist(),
                          "worker_points": worker_values.tolist(),
                          "offline_points": (offline_values * offline.e55.UNIT).tolist(),
                          "prefix_masks_hex": {"v36": ref.hex(), "archived_gpu": recorded.hex(),
                                               "worker": played.hex(), "first_suppressed": suppressed.hex()}})
    return {"versions": offline.runner._record_versions(), "library": offline.library_record(),
            "checkpoint_sha256": frontier.WEIGHTS_SHA, "probe_sha256": probe["games_sha256"],
            "baseline_sha256": e47.BASE_GAMES_SHA256,
            "audit_plan_sha256": frontier.sha(DIRECTORY / "audit-plan.md"), "device": str(device),
            "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES") if device.type == "cuda" else None,
            "torch": str(torch.__version__), "frames": FRAMES, "games": games}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(torch.device(args.device))
    args.out.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
