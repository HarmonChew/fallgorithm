"""Experiment 057: the guarded V18 frontier screen at 20 Hz / 300 ms.

Stages (``experiments/057-v18-calibration/predeclared.md``):

* ``check``: recompute the guard on the retained audit rows, replay the four traced
  openings through the guarded native path with the production worker on CPU, and play
  056b's 28 wiring seeds with the guarded path at weight 0, which must equal ``v36``.
* ``run``: the 24-game timing and survival pilot, then the rest of the 100 probe A games,
  on one idle GPU, paired with the SHA-pinned ``v36`` archive.
* ``finish``: after the fired pilot stop, positions 29-104 with the retained pilot games
  counted unchanged (``predeclared-continuation.md``), on the pilot's GPU.
* ``verify``: recompute the gates from the retained archive and replay every game.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import importlib
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time

import numpy as np
import torch

from . import experiment009 as e9, experiment012 as e12, experiment025 as e25
from . import experiment033 as e33
from . import experiment039 as e39, experiment041 as e41, experiment047 as e47
from . import experiment055_fit as e55, experiment056b as offline
from . import experiment056b_frontier as f56, native, runner
from .pieces import PIECES

OUT = runner.PROJECT_ROOT / "experiments" / "057-v18-calibration"
RUNS = runner.PROJECT_ROOT / "runs" / "057"
PROTOCOL = OUT / "predeclared.md"
CONTINUATION = OUT / "predeclared-continuation.md"
PILOT_ARCHIVE = OUT / "pilot-games.json.gz"
PILOT_SHA = "bc8222e9c7209bb4b4017d336a07ece807178053cb1339c36bd8977d115b6e79"
AUDIT = OUT / "result.json"
AGENT = "guarded-v18-frontier"
LIMIT, WEIGHT = 22_800.0, 0.25
GUARD = (LIMIT, WEIGHT)
POSITIONS = slice(4, 104)  # probe A positions 5-104, one-indexed
FIRST_SEED, LAST_SEED = 4658, 58315
PILOT, PILOT_LINES, PILOT_TRAIL = 24, 130, 2
SCORE_BAR, TIME_BAR = 15_000.0, 350.0
REACH_BARS = {230: 98, 320: 91}
WIRING_SEEDS, OPENING_FRAMES = 28, 18
sha, read, write = e55._sha, offline.read_json, offline.write_json


def seeds() -> tuple[list[int], dict, dict, dict]:
    base, states, exclusions = f56.probe_inputs()
    chosen = list(base)[POSITIONS]
    if len(chosen) != 100 or (chosen[0], chosen[-1]) != (FIRST_SEED, LAST_SEED):
        raise ValueError("Probe A positions 5-104 differ from the protocol")
    return chosen, base, states, exclusions


def run_identity(exclusions: dict) -> dict:
    return f56.run_identity(exclusions) | {"protocol_sha256": sha(PROTOCOL),
                                           "frontier_protocol_sha256": sha(f56.PROTOCOL),
                                           "audit_sha256": sha(AUDIT),
                                           "guard": {"limit": LIMIT, "weight": WEIGHT}}


# ---------------------------------------------------------------- check 1

def guarded(backup: np.ndarray, difference: np.ndarray) -> np.ndarray:
    """The predeclared guard: backup + weight x difference where backup > 0 and the
    difference is at most the limit, the backup elsewhere."""
    keep = (backup > 0) & (np.abs(difference) <= LIMIT)
    return backup + np.where(keep, WEIGHT * difference, 0.0)


def formula_check(audit: dict) -> dict:
    openings, near = [], []
    for game in audit["games"]:
        opening = game["opening"]
        backup = np.array(opening["native_backup_points"])
        difference = np.array(game["worker_points"]) - np.array(game["native_prior_points"])
        odds = np.array([native.nes_odds(opening["piece"], n) for n in PIECES])
        roots = guarded(backup, difference).reshape(4, 7, 4).max(axis=2) @ odds
        admitted = int(((backup > 0) & (np.abs(difference) <= LIMIT)).sum())
        openings.append({"seed": game["seed"], "native_pick": opening["native_pick"],
                         "guarded_pick": int(roots.argmax()),
                         "guarded_root_points": roots.tolist(), "admitted": admitted})
        for board in game["near_topout"]:
            d = board["spatial_points"] - board["native_points"]
            near.append({"seed": game["seed"], "frame": board["frame"],
                         "filtered": not (board["native_backup_points"] > 0 and abs(d) <= LIMIT)})
    return {"openings": openings, "near_topout": near,
            "opening_afterstates_admitted": sum(o["admitted"] for o in openings),
            "native_picks_recovered": sum(o["native_pick"] == o["guarded_pick"] for o in openings),
            "near_topout_filtered": sum(n["filtered"] for n in near)}


def load_audit_module():
    """The retained audit script, importable by name so its spawned worker can unpickle."""
    if str(OUT) not in sys.path:
        sys.path.insert(0, str(OUT))
    return importlib.import_module("audit")


def native_openings(audit: dict, stored: dict) -> list[dict]:
    """The guarded native game's first 256 frames with the production worker on CPU."""
    module = load_audit_module()
    found = []
    with module.worker(torch.device("cpu")) as evaluate:
        for game in audit["games"]:
            seed, record = game["seed"], []
            play = native.late_hybrid_game

            def guarded_play(*args, **kwargs):
                return play(*args, **(kwargs | {"frontier_guard": GUARD}))

            with module.patch.object(native, "late_hybrid_game", side_effect=guarded_play):
                inputs = module.prefix(seed, lambda c, _i: evaluate(c), record)  # raw masks
            v36 = base64.b64decode(stored[seed]["inputs"])[:module.FRAMES]
            first_points = record[0][1]
            found.append({
                "seed": seed, "frames": len(inputs),
                "first_difference_from_v36": module.first_difference(inputs, v36[:len(inputs)]),
                "opening_matches_v36": (len(inputs) >= OPENING_FRAMES and
                                        inputs[:OPENING_FRAMES] == v36[:OPENING_FRAMES]),
                "first_batch_boards": len(first_points),
                "first_batch_points_match_audit":
                    np.array_equal(first_points, np.array(game["worker_points"])),
                "first_batch_rows_match_audit":
                    np.array_equal(record[0][0], np.array(game["compact_opening_boards"]))})
    return found


def wiring_game(seed: int) -> dict:
    @native.FrontierValues
    def zero(rows, count, values):
        np.ctypeslib.as_array(values, (count,))[:] = 0.0
        return 0

    return f56.play_checked(seed, zero, (LIMIT, 0.0), AGENT + "-weight-0")


def check() -> dict:
    chosen, base, _, exclusions = seeds()
    ids = run_identity(exclusions)
    audit = read(AUDIT)
    formula = formula_check(audit)
    openings = native_openings(audit, base)
    start = time.perf_counter()
    with mp.Pool(WIRING_SEEDS) as pool:
        played = pool.map(wiring_game, list(base)[:WIRING_SEEDS], chunksize=1)
    games = []
    for got in played:
        want = base[got["seed"]]
        fields = [k for k, v in want["result"].items()
                  if k != "decision_seconds" and v != got["result"][k]]
        fields += [k for k in ("initial_state_hash", "stats", "format") if got[k] != want[k]]
        games.append({"seed": got["seed"], "inputs_match": got["inputs"] == want["inputs"],
                      "fields_differing": fields, "wall_seconds": got["wall_seconds"],
                      "final_state_hash": got["result"]["final_state_hash"]})
    matched = sum(g["inputs_match"] and not g["fields_differing"] for g in games)
    passed = (formula["native_picks_recovered"] == 4 and
              formula["near_topout_filtered"] == 16 and
              formula["opening_afterstates_admitted"] == 448 and
              all(o["opening_matches_v36"] and o["first_batch_points_match_audit"] and
                  o["first_batch_rows_match_audit"] for o in openings) and
              matched == WIRING_SEEDS)
    record = {"identity": ids, "formula": formula, "native_openings": openings,
              "wiring": {"matched": matched, "games": games,
                         "wall_seconds": time.perf_counter() - start},
              "passed": passed}
    write(RUNS / "check.json", record)
    if not passed:
        raise ValueError("Check 1 failed; see runs/057/check.json")
    return record


# ---------------------------------------------------------------- the paired screen

def rows_of(games: list[dict], states: dict) -> list[dict]:
    rows = []
    for g in games:
        tap = e39.tap_check("v36", base64.b64decode(g["inputs"], validate=True))
        rows.append(e39.game_record(g | {"tap_check": tap}, states[g["seed"]], {}))
    return rows


def reach(rows, lines: int) -> int:
    return sum(r["lines"] >= lines for r in rows)


def pilot_gate(games: list[dict], base: dict, states: dict) -> dict:
    rows = rows_of(games, states)
    control = [e47.stored_row(base[r["seed"]], states[r["seed"]]) for r in rows]
    mean = float(np.mean([g["wall_seconds"] for g in games]))
    reached, control_reached = reach(rows, PILOT_LINES), reach(control, PILOT_LINES)
    return {"games": len(games), "mean_seconds_per_game": mean,
            "reach_130": reached, "control_reach_130": control_reached,
            "passed": mean <= TIME_BAR and control_reached - reached < PILOT_TRAIL}


def summarize(games: list[dict], chosen: list[int], base: dict, states: dict) -> dict:
    if [g["seed"] for g in games] != chosen:
        raise ValueError("Expected probe A positions 5-104 in stored order")
    rows = rows_of(games, states)
    baseline = {s: e47.stored_row(base[s], states[s]) for s in chosen}
    for row in rows:
        if row["initial_state_hash"] != baseline[row["seed"]]["initial_state_hash"]:
            raise ValueError(f"Seed {row['seed']} starts in another native state than v36's")
    paired = e41.paired(rows, baseline)
    control = list(baseline.values())
    survival = {str(n): {"candidate": reach(rows, n), "control": reach(control, n),
                         "bar": bar} for n, bar in REACH_BARS.items()}
    mean = float(np.mean([g["wall_seconds"] for g in games]))
    score = paired["score"]
    gates = {"score": score["mean"] >= SCORE_BAR,
             "interval": e12.success(score),
             "survival": all(v["candidate"] >= v["bar"] for v in survival.values()),
             "time": mean <= TIME_BAR}
    return {"paired": paired, "survival": survival, "mean_seconds_per_game": mean,
            "candidate_mean_score": float(np.mean([r["score"] for r in rows])),
            "control_mean_score": float(np.mean([r["score"] for r in control])),
            "gates": gates, "passed": all(gates.values())}


def run() -> dict:
    chosen, base, states, exclusions = seeds()
    ids = run_identity(exclusions)
    checked = read(RUNS / "check.json")
    if checked["identity"] != ids or not checked["passed"]:
        raise ValueError("Check 1 must pass on this build and revision first")
    if sha(f56.CHECKPOINT) != f56.WEIGHTS_SHA:
        raise ValueError("The retained checkpoint differs from the predeclaration")
    device = torch.device("cuda:0")
    gpu_uuid = offline.require_idle_gpu(device)
    partial = RUNS / "games.jsonl"
    partial.parent.mkdir(parents=True, exist_ok=True)
    done = e25._resume(partial, {"identity": ids, "gpu_uuid": gpu_uuid})
    runtimes = []
    with partial.open("a", encoding="utf-8") as handle:
        def keep(game: dict) -> None:
            handle.write(json.dumps(game, separators=(",", ":"), allow_nan=False) + "\n")
            handle.flush()
            done[game["seed"]] = game
            print(f"{len(done)}/100: seed {game['seed']} {game['result']['score']:,} points, "
                  f"{game['result']['lines']} lines, {game['wall_seconds']:.1f} s", flush=True)

        pilot = [s for s in chosen[:PILOT] if s not in done]
        if pilot:
            runtimes.append(f56.gpu_games(pilot, device, keep, GUARD, AGENT))
        pilot_games = [done[s] for s in chosen[:PILOT]]
        gate = pilot_gate(pilot_games, base, states)
        write(RUNS / "pilot.json", {"identity": ids, "gpu_uuid": gpu_uuid, **gate,
                                    "games_sha256": f56.save_games(RUNS / "pilot-games.json.gz",
                                                                   pilot_games)})
        if not gate["passed"]:
            return {"stopped_at": "pilot", **gate}
        rest = [s for s in chosen[PILOT:] if s not in done]
        if rest:
            runtimes.append(f56.gpu_games(rest, device, keep, GUARD, AGENT))
    games = [done[s] for s in chosen]
    record = {"identity": ids, "gpu_uuid": gpu_uuid, "runtimes_last_session": runtimes,
              "pilot": gate, "games_sha256": f56.save_games(RUNS / "games.json.gz", games),
              **summarize(games, chosen, base, states)}
    write(RUNS / "screen.json", record)
    return record


def finish() -> dict:
    """Positions 29-104 after the fired pilot stop, with the 24 retained pilot games
    counted unchanged (``predeclared-continuation.md``)."""
    chosen, base, states, exclusions = seeds()
    checked_ids = run_identity(exclusions)
    ids = checked_ids | {"continuation_protocol_sha256": sha(CONTINUATION)}
    checked = read(RUNS / "check.json")
    if checked["identity"] != checked_ids or not checked["passed"]:
        raise ValueError("Check 1 must pass on this build and revision first")
    if sha(f56.CHECKPOINT) != f56.WEIGHTS_SHA:
        raise ValueError("The retained checkpoint differs from the predeclaration")
    pilot = read(OUT / "pilot.json")
    if sha(PILOT_ARCHIVE) != pilot["games_sha256"] or pilot["games_sha256"] != PILOT_SHA:
        raise ValueError("The retained pilot archive differs from the predeclaration")
    with gzip.open(PILOT_ARCHIVE, "rt", encoding="utf-8") as handle:
        pilot_games = json.load(handle)
    if [g["seed"] for g in pilot_games] != chosen[:PILOT]:
        raise ValueError("The pilot games are not probe A positions 5-28 in order")
    device = torch.device("cuda:0")
    gpu_uuid = offline.require_idle_gpu(device)
    if gpu_uuid != pilot["gpu_uuid"]:
        raise ValueError("Use the pilot's GPU")
    partial = RUNS / "continuation.jsonl"
    partial.parent.mkdir(parents=True, exist_ok=True)
    done = e25._resume(partial, {"identity": ids, "gpu_uuid": gpu_uuid})
    if not done.keys() <= set(chosen[PILOT:]):
        raise ValueError("The partial run holds seeds outside positions 29-104")
    rest = [s for s in chosen[PILOT:] if s not in done]
    runtime = None
    if rest:
        with partial.open("a", encoding="utf-8") as handle:
            def keep(game: dict) -> None:
                handle.write(json.dumps(game, separators=(",", ":"), allow_nan=False) + "\n")
                handle.flush()
                done[game["seed"]] = game
                print(f"{PILOT + len(done)}/100: seed {game['seed']} "
                      f"{game['result']['score']:,} points, {game['result']['lines']} lines, "
                      f"{game['wall_seconds']:.1f} s", flush=True)

            runtime = f56.gpu_games(rest, device, keep, GUARD, AGENT)
    games = pilot_games + [done[s] for s in chosen[PILOT:]]
    record = {"identity": ids, "pilot_identity": pilot["identity"], "gpu_uuid": gpu_uuid,
              "runtime_last_session": runtime,
              "pilot": {k: pilot[k] for k in ("games", "mean_seconds_per_game", "reach_130",
                                              "control_reach_130", "passed", "games_sha256")},
              "games_sha256": f56.save_games(RUNS / "games.json.gz", games),
              **summarize(games, chosen, base, states)}
    write(RUNS / "screen.json", record)
    return record


def verify(out: Path) -> dict:
    chosen, base, states, _ = seeds()
    found = {}
    screen = out / "screen.json"
    archive = out / "games.json.gz"
    if screen.exists():
        record = read(screen)
        if sha(archive) != record["games_sha256"]:
            raise ValueError(f"{archive} differs from the retained record")
        with gzip.open(archive, "rt", encoding="utf-8") as handle:
            games = json.load(handle)
        result = summarize(games, chosen, base, states)
        if any(record[k] != v for k, v in result.items()):
            raise ValueError(f"{screen} differs from recomputed results")
    else:
        record = read(out / "pilot.json")
        with gzip.open(out / "pilot-games.json.gz", "rt", encoding="utf-8") as handle:
            games = json.load(handle)
        result = pilot_gate(games, base, states)
        if any(record[k] != v for k, v in result.items()):
            raise ValueError("The pilot record differs from recomputed results")
    frozen = e33._frozen()[0]
    with mp.Pool(f56.JOBS) as pool:
        problems = [p for errors in pool.starmap(e9._replay, [(g, frozen) for g in games])
                    for p in errors]
    if problems:
        raise ValueError(f"{archive}: {problems[:5]}")
    found["replayed"] = len(games)
    found["passed"] = result["passed"]
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("check", "run", "finish", "verify"))
    parser.add_argument("--out", type=Path, default=OUT, help="evidence directory for verify")
    args = parser.parse_args()
    stages = {"check": check, "run": run, "finish": finish}
    result = verify(args.out) if args.stage == "verify" else stages[args.stage]()
    print(json.dumps(result, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
