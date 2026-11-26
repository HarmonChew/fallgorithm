"""Replay the two stored baselines and evaluate the predeclared spawn sample."""

from __future__ import annotations

import argparse
import base64
import ctypes as C
import functools
import gzip
import hashlib
import json
from multiprocessing import Pool
from pathlib import Path
import subprocess

import numpy as np

from block_stack_ai import experiment013, experiment031, experiment033, experiment036
from block_stack_ai import experiment036eval, experiment040, experiment041

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUN = ROOT / "runs/054b"
LIB = RUN / "build/libfallgorithm_native.so"
CAPTURE = "d3v18-B.jsonl.gz"
REFERENCES = "d3v18-source.json"
SOURCES30 = {
    "runs/053/d3v18-B.jsonl": "9fdd40891513f65eb1cf7cbff924314ed34af6b7b83838e8baa43eb602fabf63",
    "runs/041/probe_b_seeds.json": "1025098a5c12f5c80c31451c41c1016f541fec2da0a6107dd991f8c101931533",
    "runs/041/b_d3v18.jsonl": "a0d79335f1350d8a2fa528281c1faef600036996282faf7217ddeeb9cc9528d2",
}
IDENTITY = ("score", "lines", "final_state_hash")
BANDS = ("18–28", "29–38", "39+")
SAMPLE_SIZE = 250
STAGES = ("first", "standing_b2", "standing_d3", "extra_b2", "wide_d3", "selective_d4",
          "native_standing")
ROOT_FIELDS = ("orientation", "x", "y", "b1", "b2", "standing_d3", "wide_d3", "selective_d4",
               "control", "skip_d3")
SELECTORS = ("standing", "backup2", "wide_d3", "selective_d4")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def jsonl(data: bytes) -> list[dict]:
    return [json.loads(line) for line in data.splitlines()]


def sources30() -> list[dict]:
    # Read the original evidence when it is available. A portable copy of the masks and
    # 041 reference rows supports rerunning without the old runs directories.
    if all((ROOT / name).is_file() for name in SOURCES30):
        data = [(ROOT / name).read_bytes() for name in SOURCES30]
        if [sha(d) for d in data] != list(SOURCES30.values()):
            raise ValueError("30 Hz source SHA mismatch")
        capture, order_bytes, refs = data
        order = json.loads(order_bytes)["seeds"][:200]
        originals = {r["seed"]: r for r in jsonl(refs)}
        reference = [{k: originals[s][k] for k in ("seed", *IDENTITY)} for s in order]
        (RUN / CAPTURE).write_bytes(gzip.compress(capture, mtime=0))
        (RUN / REFERENCES).write_text(json.dumps(reference, indent=2) + "\n")
    else:
        capture = gzip.decompress((HERE / "records" / CAPTURE).read_bytes())
        if sha(capture) != next(iter(SOURCES30.values())):
            raise ValueError("archived 30 Hz input SHA mismatch")
        reference = json.loads((HERE / "records" / REFERENCES).read_text())
        order = [r["seed"] for r in reference]
    rows = jsonl(capture)
    by_seed = {r["seed"]: r for r in rows}
    if len(rows) != len(by_seed) or len(order) != 200 or set(order) != by_seed.keys():
        raise ValueError("expected one 30 Hz input stream for each of the first 200 probe B seeds")
    for wanted in reference:
        actual = by_seed[wanted["seed"]]
        if not actual["matches_stored"] or any(actual[k] != wanted[k] for k in IDENTITY):
            raise ValueError(f"30 Hz reference mismatch for seed {wanted['seed']}")
    return [by_seed[s] for s in order]


@functools.cache
def format_spec(hz: int) -> dict:
    if hz == 20:
        frozen, _ = experiment033._frozen()
        paths = {k: ROOT / experiment036eval.v36()[k] for k in ("early", "mid", "late")}
        settings = experiment036.search()
        mid, late = experiment036.MID_FROM, experiment036.LATE_FROM
    else:
        frozen, _ = experiment031._frozen()
        paths = experiment041.network_paths("d3v18")
        settings = experiment041.search_of("d3v18")
        mid, late = experiment031.MID_FROM, experiment031.LATE_FROM
    limits = experiment013._limits(frozen)
    if (settings["commit_level"], settings["deep2_level"], limits.reaction_frames) != (18, 18, 18):
        raise ValueError("standing commit or reaction schedule changed")
    return {"game": frozen["game"], "cap": frozen["line_cap"], "mid": mid, "late": late,
            "interval": limits.tap_interval, "reaction": limits.reaction_frames,
            "settings": settings, "networks": {k: str(p.relative_to(ROOT)) for k, p in paths.items()},
            "weights": {k: p.read_bytes() for k, p in paths.items()}}


@functools.cache
def library():
    lib = C.CDLL(str(LIB))
    lib.fn_054b_replay.argtypes = (
        C.c_char_p, C.c_char_p, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int,
        C.c_char_p, C.c_int, C.c_void_p, C.POINTER(C.c_uint64))
    lib.fn_054b_evaluate.argtypes = (
        C.c_char_p, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int,
        C.POINTER(C.c_int), C.c_void_p, C.c_char_p, C.c_void_p, C.POINTER(C.c_int),
        C.POINTER(C.c_uint64))
    return lib


def replay(job: tuple[int, dict]) -> tuple[np.ndarray, dict]:
    hz, episode = job
    spec = format_spec(hz)
    game = spec["game"]
    masks = base64.b64decode(episode["inputs"], validate=True)
    spawns = np.empty((len(masks), 23), dtype=np.int32)
    final = (C.c_uint64 * 5)()
    count = library().fn_054b_replay(
        game["ruleset"].encode(), game["mode"].encode(), game["start_level"], game["height"],
        episode["seed"], spec["interval"], spec["reaction"], masks, len(masks), spawns.ctypes.data,
        final)
    actual = (final[0], final[1], f"{final[2]:016x}")
    reference = tuple(episode[k] for k in IDENTITY)
    if count < 1 or actual != reference or final[3] != len(masks):
        raise ValueError(f"{hz} Hz seed {episode['seed']} replay failed: {count}, {actual} / {reference}")
    if "initial_state_hash" in episode and f"{final[4]:016x}" != episode["initial_state_hash"]:
        raise ValueError(f"{hz} Hz seed {episode['seed']} initial state mismatch")
    return spawns[:count].copy(), {
        "seed": episode["seed"], **dict(zip(IDENTITY, actual, strict=True)),
        "frames": len(masks), "initial_state_hash": f"{final[4]:016x}", "spawns": count,
        "zero_root_spawns": int(np.count_nonzero(spawns[:count, 22] == 0)),
    }


def band(level: int) -> str:
    return BANDS[0] if level <= 28 else BANDS[1] if level <= 38 else BANDS[2]


def sample(pool: Pool, games: dict[int, list[dict]]) -> tuple[list, dict]:
    jobs = []
    info = {}
    for hz, episodes in games.items():
        populations = {band: [] for band in BANDS}
        verified = []
        for index, (episode, (rows, fidelity)) in enumerate(zip(
            episodes, pool.imap(replay, ((hz, e) for e in episodes)), strict=True
        )):
            verified.append(fidelity)
            for row in rows[rows[:, 22] > 0]:
                key = hashlib.sha256(f"054B/{hz}/{episode['seed']}/{row[19]}".encode("ascii")).digest()
                populations[band(row[17])].append((key, index, int(row[20]), row))
        info[hz] = {"verified_replays": verified,
                    "population": {b: len(population) for b, population in populations.items()}}
        for label, population in populations.items():
            population.sort(key=lambda row: row[:3])
            if len(population) < SAMPLE_SIZE:
                raise ValueError(f"{hz} Hz {label} has only {len(population)} eligible decisions")
            for key, index, frame, row in population[:SAMPLE_SIZE]:
                episode = episodes[index]
                prefix = base64.b64decode(episode["inputs"])[frame:frame + row[21]]
                jobs.append((hz, episode["seed"], key.hex(), row, prefix))
        print(f"{hz} Hz: verified {len(verified)} replays; populations {info[hz]['population']}",
              flush=True)
    return jobs, info


def evaluate(job: tuple[int, int, str, np.ndarray, bytes]) -> dict:
    hz, seed, key, row, prefix = job
    spec = format_spec(hz)
    depth = spec["settings"]
    game = spec["game"]
    scores = np.empty((row[22], len(ROOT_FIELDS)), dtype=np.float64)
    picks = (C.c_int * 7)()
    costs = (C.c_uint64 * (2 * len(STAGES)))()
    weights = spec["weights"]
    lines = row[18]
    net = weights["late"] if lines >= spec["late"] else (
        weights["mid"] if lines >= spec["mid"] else weights["early"])
    count = library().fn_054b_evaluate(
        net, len(net), spec["cap"], game["start_level"], game["ruleset"] == "classic_ntsc_double_killscreen",
        spec["interval"], spec["reaction"], depth["deep2_k"], (C.c_int * 5)(*depth["deep3"]),
        row.ctypes.data, prefix, scores.ctypes.data, picks, costs)
    if count != row[22]:
        raise ValueError(f"{hz} Hz seed {seed} piece {row[19]} frame {row[20]}, native status {count}")
    return {
        "hz": hz, "seed": seed, "sample_key": key, "spawn": row.tolist(),
        "prefix": prefix.hex(), "picks": dict(zip(SELECTORS, picks[:4], strict=True)),
        "root_calls": dict(zip(("standing_d3", "wide_d3", "selective_d4"), picks[4:], strict=True)),
        "cost": {stage: {"value_calls": costs[2 * i], "thread_ns": costs[2 * i + 1]}
                 for i, stage in enumerate(STAGES)},
        "roots": [[float(v) if np.isfinite(v) else None for v in root] for root in scores],
    }


def identity(path: Path) -> dict:
    return {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip(),
        "dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=path)),
    }


def run(workers: int) -> None:
    RUN.mkdir(parents=True, exist_ok=True)
    games = {
        20: [episode | episode["result"] for episode in experiment040.stored().values()],
        30: sources30(),
    }
    metadata = {
        "predeclaration": "206401c",
        "fallgorithm": identity(ROOT),
        "block_stack": identity(Path(".").resolve() / "../block-stack"),
        "scratch_library_sha256": sha(LIB.read_bytes()),
        "input_sources": {str(experiment040.BASE_GAMES): experiment040.BASE_GAMES_SHA256, **SOURCES30},
        "root_fields": ROOT_FIELDS,
        "formats": {
            hz: {k: v for k, v in format_spec(hz).items() if k != "weights"} | {
                "network_sha256": {k: sha(data) for k, data in format_spec(hz)["weights"].items()}}
            for hz in games
        },
        "workers": workers,
    }
    with Pool(workers) as pool:
        jobs, metadata["fidelity"] = sample(pool, games)
        pending = RUN / "decisions.pending.jsonl.gz"
        with gzip.open(pending, "wt", compresslevel=6) as out:
            for i, decision in enumerate(pool.imap(evaluate, jobs), 1):
                out.write(json.dumps(decision, separators=(",", ":"), allow_nan=False) + "\n")
                if i % 250 == 0:
                    print(f"{i}/{len(jobs)} decisions; last: {decision['hz']} Hz {band(decision['spawn'][17])}",
                          flush=True)
        pending.rename(RUN / "decisions.jsonl.gz")
    metadata["decision_rows_sha256"] = sha(gzip.decompress((RUN / "decisions.jsonl.gz").read_bytes()))
    (RUN / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=16)
    run(parser.parse_args().jobs)
