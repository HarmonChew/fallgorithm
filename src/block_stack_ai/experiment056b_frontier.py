"""Run and replay 056b's shortlisted GPU frontier with the retained checkpoint."""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
import gzip
import json
import multiprocessing as mp
from multiprocessing.connection import wait as wait_for_requests
import os
from pathlib import Path
import subprocess
import time

import numpy as np
import torch

from . import experiment009 as e9, experiment025 as e25, experiment033 as e33
from . import experiment036 as e36, experiment039 as e39, experiment041 as e41
from . import experiment047 as e47, experiment055_fit as e55, experiment056b as offline
from . import native, register, runner, spatial_net

OUT, RUNS = offline.OUT, offline.RUNS
PROTOCOL = OUT / "predeclared-frontier.md"
CHECKPOINT = OUT / offline.WEIGHTS
WEIGHTS_SHA = "12e64b2202aac577347a743467305eb0ba7f831b44cba01e46c6eb1a5b4d7f63"
COMPARISON = register.REGISTER / "comparison-seeds.json"
COMPARISON_SHA = "cdf86c0ab54435a52f73a34ec94577dc678da723f41038115c778c9305fe89a8"
JOBS, CAPACITY, STRIDE = 24, 112, native.WIDTH + 3
AGENT = "spatial-v18-frontier"
WIRING = "frontier-wiring.json"
SCORE_BAR = offline.CONFIG["probe"]["min_points_per_game_gain"]
TIME_BAR = offline.CONFIG["probe"]["max_seconds_per_game"]
DEEP_BAR = offline.CONFIG["probe"]["min_points_per_game_for_level_synchronous_search"]
sha, read, write = e55._sha, offline.read_json, offline.write_json


def probe_inputs() -> tuple[dict, dict, dict]:
    base = e47.stored()
    if len(base) != offline.CONFIG["probe"]["games"] or sha(COMPARISON) != COMPARISON_SHA:
        raise ValueError("Probe A or the excluded comparison set differs from the protocol")
    identity = e39.e20._identity
    states = {seed: identity(seed) for seed in base}
    if len(set(states.values())) != len(states):
        raise ValueError("Probe A contains duplicate native start states")
    exclusions = {}
    for name, seeds in (("development", e25._seeds("development")),
                        ("heldout", e25._seeds("heldout")),
                        ("comparison", e39.read_seeds(COMPARISON))):
        count = len(set(states.values()).intersection(map(identity, seeds)))
        if count:
            raise ValueError(f"Probe A overlaps {name} by {count} native start states")
        exclusions[name] = {"seeds": len(seeds), "overlap": count}
    return base, states, exclusions


def run_identity(exclusions: dict) -> dict:
    versions = runner._record_versions()
    e39.require_clean(versions)
    return {"protocol_sha256": sha(PROTOCOL), "versions": versions,
            "library": offline.library_record(), "search": e47.search_of(e47.BASE),
            "networks": e47.networks(e47.BASE), "checkpoint_sha256": WEIGHTS_SHA,
            "stored_v36_sha256": e47.BASE_GAMES_SHA256, "seed_file_sha256": sha(e36.SEEDS),
            "exclusions": exclusions, "jobs": JOBS}


def play_checked(seed: int, frontier=None, guard=None, agent=AGENT) -> dict:
    """One replay-checked game; Experiment 057 passes its frontier ``guard`` and agent name."""
    tick = time.perf_counter()
    episode = e33.checked_game(e33._frozen()[0], seed,
                               lambda: e47._game(seed, e47.BASE, frontier=frontier,
                                                 frontier_guard=guard),
                               agent="v36" if frontier is None else agent)
    episode["wall_seconds"] = time.perf_counter() - tick
    return episode


def wiring() -> dict:
    base, _, exclusions = probe_inputs()
    ids = run_identity(exclusions)
    start = time.perf_counter()
    seeds = list(base)[:28]
    with mp.Pool(28) as pool:
        played = pool.map(play_checked, seeds, chunksize=1)
    games = []
    for got in played:
        seed = got["seed"]
        want = base[seed]
        fields = [key for key, value in want["result"].items()
                  if key != "decision_seconds" and value != got["result"][key]]
        fields += [key for key in ("initial_state_hash", "stats", "format")
                   if got[key] != want[key]]
        games.append({"seed": seed, "inputs_match": got["inputs"] == want["inputs"],
                      "fields_differing": fields, "wall_seconds": got["wall_seconds"],
                      "input_frames": got["result"]["frames"],
                      "final_state_hash": got["result"]["final_state_hash"]})
    matched = sum(g["inputs_match"] and not g["fields_differing"] for g in games)
    record = {"identity": ids, "matched": matched, "games": games,
              "wall_seconds": time.perf_counter() - start}
    write(RUNS / WIRING, record)
    if matched != 28:
        raise ValueError(f"Only {matched}/28 legacy games matched; see {WIRING}")
    return record


def gpu_info(device: torch.device) -> dict:
    uuid = offline.require_idle_gpu(device)
    fields = "name,uuid,driver_version,pci.bus_id,utilization.gpu,memory.used"
    info = subprocess.check_output(["nvidia-smi", "-i", uuid, f"--query-gpu={fields}",
                                    "--format=csv,noheader,nounits"], text=True).strip()
    return dict(zip(fields.split(","), (field.strip() for field in info.split(","))))


def shared_views(rows, values) -> tuple[np.ndarray, np.ndarray]:
    return (np.frombuffer(rows, dtype=np.int32).reshape(JOBS, CAPACITY, STRIDE),
            np.frombuffer(values, dtype=np.float64).reshape(JOBS, CAPACITY))


def gpu_worker(device, rows, values, channels, stop, ready) -> None:
    """The sole owner of CUDA. All other processes send compact CPU boards."""
    tick = time.perf_counter()
    torch.set_num_threads(1)
    packed, scores = shared_views(rows, values)
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=True)
    model = spatial_net.SpatialValueNet()
    model.load_state_dict(checkpoint["state_dict"])
    model = model.eval().to(device, memory_format=torch.channels_last)
    baseline = checkpoint["baseline"].to(device, dtype=torch.float64)
    centres = e55.hl_centres().to(device, dtype=torch.float32)

    @torch.inference_mode()
    def evaluate(batch: np.ndarray) -> np.ndarray:
        compact = torch.from_numpy(batch).to(device)
        with torch.autocast("cuda", dtype=torch.float16):
            logits = model(compact)
        delta = offline.residual_values(logits, centres)
        return ((baseline[compact[:, native.WIDTH].long()] + delta) * e55.UNIT).cpu().numpy()

    for size in (64, CAPACITY):
        if not np.isfinite(evaluate(np.zeros((size, STRIDE), np.int32))).all():
            raise ValueError("Nonfinite values during GPU warm-up")
    ready.send({"warmup_seconds": time.perf_counter() - tick,
                "torch": str(torch.__version__), "cuda": torch.version.cuda,
                "precision": "FP16 forward, FP32 residual expectation"})
    index = {channel: i for i, channel in enumerate(channels)}
    while not stop.is_set():
        for channel in wait_for_requests(channels, timeout=0.5):
            slot = index[channel]
            count = channel.recv()
            scores[slot, :count] = evaluate(packed[slot, :count])
            channel.send(None)


_worker_gpu = None


def init_game_worker(rows, values, channels, next_slot) -> None:
    global _worker_gpu
    with next_slot.get_lock():
        slot = next_slot.value
        next_slot.value += 1
    packed, scores = shared_views(rows, values)
    _worker_gpu = (packed[slot], scores[slot], channels[slot])


def gpu_game(seed: int, guard=None, agent=AGENT) -> dict:
    boards, scores, channel = _worker_gpu
    calls = total_boards = 0
    wait_seconds = 0.0
    error = None

    @native.FrontierValues
    def value_batch(rows, count, values):
        nonlocal calls, total_boards, wait_seconds, error
        try:
            if not 0 < count <= CAPACITY:
                raise ValueError(f"Invalid frontier size {count}")
            tick = time.perf_counter()
            boards[:count] = np.ctypeslib.as_array(rows, (count * STRIDE,)).reshape(count, STRIDE)
            channel.send(count)
            if not channel.poll(30):
                raise TimeoutError("GPU frontier worker did not respond")
            channel.recv()
            np.ctypeslib.as_array(values, (count,))[:] = scores[:count]
            wait_seconds += time.perf_counter() - tick
            calls += 1
            total_boards += count
            return 0
        except Exception as exc:
            error = exc
            return -1

    try:
        episode = play_checked(seed, value_batch, guard, agent)
    except native.NativeError:
        if error is not None:
            raise error
        raise
    if not calls:
        raise ValueError(f"Seed {seed} played without a GPU frontier")
    return episode | {"frontier_batches": calls, "frontier_boards": total_boards,
                      "frontier_wait_seconds": wait_seconds}


def gpu_games(seeds: list[int], device: torch.device, on_game, guard=None,
              agent=AGENT) -> dict:
    """Stream verified games with at most one outstanding game per CPU process."""
    start = time.perf_counter()
    gpu = gpu_info(device)
    cpu = next(line.partition(":")[2].strip() for line in
               Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name"))
    ctx = mp.get_context("fork")
    boards = ctx.RawArray("i", JOBS * CAPACITY * STRIDE)
    values = ctx.RawArray("d", JOBS * CAPACITY)
    clients, servers = zip(*(ctx.Pipe() for _ in range(JOBS)))
    ready, signal = ctx.Pipe(duplex=False)
    stop = ctx.Event()
    worker = ctx.Process(target=gpu_worker, args=(device, boards, values, servers, stop, signal))
    worker.start()
    try:
        while not ready.poll(1):
            if not worker.is_alive() or time.perf_counter() - start > 60:
                raise RuntimeError("GPU worker failed to start")
        info = ready.recv()
        print(f"{gpu['name']} {gpu['uuid']}: ready, playing {len(seeds)} games", flush=True)
        with ProcessPoolExecutor(max_workers=JOBS, mp_context=ctx, initializer=init_game_worker,
                                 initargs=(boards, values, clients, ctx.Value("i", 0))) as pool:
            todo = iter(seeds[JOBS:])
            pending = {pool.submit(gpu_game, seed, guard, agent) for seed in seeds[:JOBS]}
            while pending:
                if not worker.is_alive():
                    raise RuntimeError("GPU worker exited while playing")
                done, pending = wait(pending, timeout=2, return_when=FIRST_COMPLETED)
                for task in done:
                    on_game(task.result())
                    seed = next(todo, None)
                    if seed is not None:
                        pending.add(pool.submit(gpu_game, seed, guard, agent))
    finally:
        stop.set()
        worker.join(timeout=5)
        if worker.is_alive():
            worker.terminate()
            worker.join()
        for channel in (*clients, *servers, ready, signal):
            channel.close()
    if worker.exitcode != 0:
        raise RuntimeError(f"GPU worker exited with status {worker.exitcode}")
    return {"gpu_before": gpu, "cpu": cpu, "cpu_threads": len(os.sched_getaffinity(0)),
            **info, "wall_seconds": time.perf_counter() - start}


def save_games(path: Path, games: list[dict]) -> str:
    temporary = path.with_suffix(".partial")
    temporary.write_bytes(gzip.compress(json.dumps(games, separators=(",", ":"),
                                                    allow_nan=False).encode(), mtime=0))
    temporary.replace(path)
    return sha(path)


def require_wiring(ids: dict) -> None:
    record = read(RUNS / WIRING)
    if record["identity"] != ids or record["matched"] != 28:
        raise ValueError("The 28-game wiring check must pass on this build and revision")


def timing() -> dict:
    base, _, exclusions = probe_inputs()
    ids = run_identity(exclusions)
    require_wiring(ids)
    offline.verify(OUT)
    if sha(CHECKPOINT) != WEIGHTS_SHA:
        raise ValueError("The retained checkpoint differs from the predeclaration")
    games = []
    seeds = [s for s in list(base)[:4] for _ in range(6)]

    def keep(game: dict) -> None:
        games.append(game)
        print(f"Pilot {len(games)}/{len(seeds)}: seed {game['seed']} "
              f"in {game['wall_seconds']:.1f} s", flush=True)

    runtime = gpu_games(seeds, torch.device("cuda:0"), keep)
    games.sort(key=lambda g: g["seed"])
    path = RUNS / "frontier-timing-games.json.gz"
    mean = float(np.mean([g["wall_seconds"] for g in games]))
    record = {"identity": ids, "runtime": runtime, "games": len(games),
              "seeds": seeds, "games_sha256": save_games(path, games),
              "mean_seconds_per_game": mean, "timing_passed": mean <= TIME_BAR}
    write(RUNS / "frontier-timing.json", record)
    return record


def summarize(games: list[dict], base: dict, states: dict) -> dict:
    if [g["seed"] for g in games] != list(base):
        raise ValueError("Expected the full ordered probe A set")
    baseline = {s: e47.stored_row(e, states[s]) for s, e in base.items()}
    rows = []
    for g in games:
        seed = g["seed"]
        check = e39.tap_check("v36", base64.b64decode(g["inputs"], validate=True))
        row = e39.game_record(g | {"tap_check": check}, states[seed], {})
        if row["initial_state_hash"] != baseline[seed]["initial_state_hash"]:
            raise ValueError(f"Seed {seed} starts in another native state than v36's")
        rows.append(row)
    paired = e41.paired(rows, baseline)
    mean = float(np.mean([g["wall_seconds"] for g in games]))
    passed = paired["score"]["mean"] >= SCORE_BAR and mean <= TIME_BAR
    return {"paired": paired, "mean_seconds_per_game": mean, "passed": passed,
            "level_synchronous_score_qualified": passed and paired["score"]["mean"] >= DEEP_BAR}


def probe() -> dict:
    base, states, exclusions = probe_inputs()
    ids = run_identity(exclusions)
    require_wiring(ids)
    timed = read(RUNS / "frontier-timing.json")
    if (timed["identity"] != ids or not timed["timing_passed"] or
            timed["games_sha256"] != sha(RUNS / "frontier-timing-games.json.gz") or
            sha(CHECKPOINT) != WEIGHTS_SHA):
        raise ValueError("A passing timing pilot on this build and checkpoint is required")
    device = torch.device("cuda:0")
    gpu_uuid = offline.require_idle_gpu(device)
    if timed["runtime"]["gpu_before"]["uuid"] != gpu_uuid:
        raise ValueError("Use the same GPU for the probe as the passing pilot")
    partial = RUNS / "frontier-probe.jsonl"
    partial.parent.mkdir(parents=True, exist_ok=True)
    done = e25._resume(partial, {"identity": ids, "gpu_uuid": gpu_uuid})
    if not done.keys() <= base.keys():
        raise ValueError("Partial run contains seeds outside probe A")
    todo = [s for s in base if s not in done]
    runtime = None
    if todo:
        with partial.open("a", encoding="utf-8") as handle:
            def keep(game: dict) -> None:
                handle.write(json.dumps(game, separators=(",", ":"), allow_nan=False) + "\n")
                handle.flush()
                done[game["seed"]] = game
                if len(done) % 25 == 0:
                    print(f"Probe A {len(done)}/{len(base)} replay-checked", flush=True)

            runtime = gpu_games(todo, device, keep)
    games = [done[s] for s in base]
    record = {"identity": ids, "runtime_last_session": runtime, "gpu_uuid": gpu_uuid,
              "games_sha256": save_games(RUNS / "frontier-probe-games.json.gz", games),
              **summarize(games, base, states)}
    write(RUNS / "frontier-probe.json", record)
    return record


def verify(out: Path) -> dict:
    base, states, _ = probe_inputs()
    verified = {}
    for stage in ("timing", "probe"):
        path = out / f"frontier-{stage}.json"
        if not path.exists():
            continue
        record = read(path)
        archive = out / f"frontier-{stage}-games.json.gz"
        if sha(archive) != record["games_sha256"]:
            raise ValueError(f"{archive} differs from the retained record")
        with gzip.open(archive, "rt", encoding="utf-8") as handle:
            games = json.load(handle)
        if stage == "probe":
            result = summarize(games, base, states)
        else:
            if sorted(g["seed"] for g in games) != sorted(s for s in list(base)[:4] for _ in range(6)):
                raise ValueError("Timing games do not match the predeclared pilot")
            mean = float(np.mean([g["wall_seconds"] for g in games]))
            if not np.isclose(mean, record["mean_seconds_per_game"], rtol=0, atol=1e-9):
                raise ValueError("Pilot mean does not match the retained timing")
            result = {"timing_passed": mean <= TIME_BAR}
        if any(record[k] != v for k, v in result.items()):
            raise ValueError(f"{path} differs from recomputed results")
        frozen = e33._frozen()[0]
        with mp.Pool(JOBS) as pool:
            problems = [p for errors in pool.starmap(e9._replay, [(g, frozen) for g in games])
                        for p in errors]
        if problems:
            raise ValueError(f"{archive}: {problems[:5]}")
        verified[stage] = len(games)
    if not verified:
        raise ValueError("No timing or probe games to verify")
    return verified


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("wiring", "time", "probe", "verify"))
    parser.add_argument("--out", type=Path, default=OUT, help="evidence directory for verify")
    args = parser.parse_args()
    result = (verify(args.out) if args.stage == "verify" else
              {"wiring": wiring, "time": timing, "probe": probe}[args.stage]())
    print(json.dumps(result, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
