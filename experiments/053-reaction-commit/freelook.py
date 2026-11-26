"""053 free look: would a commit steered to a frame-18 pose that waits for the preview gain
+15k a game? (predeclared.md, 2943ce8)

    # 0. the 30 Hz inputs (d3v18 on the first 200 probe B seeds, checked against 041's rows)
    PYTHONPATH=src .venv/bin/python experiments/053-reaction-commit/play30.py --jobs 20
    # 1. the scratch library (freelook.cpp appended to a copy of native/c_api.cpp)
    sh experiments/053-reaction-commit/build.sh
    # 2. per-decision records, one process a game
    PYTHONPATH=src .venv/bin/python experiments/053-reaction-commit/freelook.py run --jobs 14
    # 3. the gate
    PYTHONPATH=src .venv/bin/python experiments/053-reaction-commit/freelook.py report --limit20 250

Decisions go to runs/053/dec/<format>-<seed>.jsonl (freelook.cpp's fields).
"""

from __future__ import annotations

import argparse
import base64
import ctypes as C
import json
import re
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LIB = ROOT / "runs" / "053" / "build" / "libfallgorithm_native.so"
DEC = ROOT / "runs" / "053" / "dec"
GAMES30 = ROOT / "runs" / "053" / "d3v18-B.jsonl"
SCOPE = 230
BAR = 15_000.0
COST_BAR = 1.35
RESAMPLES = 10_000
SUBBANDS = ((0, 65), (65, 130), (130, 180), (180, 230))
STRATA = ((0, 8), (8, 12), (12, 99))
MISSING_POSE_VALUE = re.compile(r'("(?:U_cur|U_F|U_C|U1_cur|U1_C)":)nan(?=,)')


def _formats() -> dict[str, dict]:
    from block_stack_ai import experiment013 as e13, experiment031 as e31, experiment033 as e33
    from block_stack_ai import experiment036eval as e36eval, experiment041 as e41
    f20, f30 = e33._frozen()[0], e31._frozen()[0]
    return {
        "20hz": {"agent": "v36", "frozen": f20, "net": ROOT / e36eval.v36()["early"],
                 "limits": e13._limits(f20)},
        "30hz": {"agent": "d3v18", "frozen": f30, "net": e41.network_paths("d3v18")["early"],
                 "limits": e13._limits(f30)},
    }


def games(fmt: str, limit: int | None = None) -> list[tuple[int, str]]:
    """(seed, base64 inputs) of the format's games, in seed-list order."""
    if fmt == "20hz":
        from block_stack_ai import experiment040 as e40
        stored = e40.stored()  # pinned sha, v36's networks and search, probe A in order
        out = [(s, e["inputs"]) for s, e in stored.items()]
    else:
        from play30 import seeds, stored

        rows = [json.loads(l) for l in GAMES30.read_text().splitlines()]
        order = seeds()
        by = {r["seed"]: r for r in rows}
        if len(rows) != len(order) or by.keys() != set(order):
            raise ValueError("expected one 30 Hz replay for each of the first 200 probe B seeds")
        reference = stored()
        for seed, row in by.items():
            if not row["matches_stored"] or any(
                row[key] != reference[seed][key] for key in ("score", "lines", "final_state_hash")
            ):
                raise ValueError(f"30 Hz seed {seed} differs from its stored result (fidelity check 3)")
        out = [(s, by[s]["inputs"]) for s in order]
    return out[:limit] if limit else out


def _job(job: tuple[str, int, str]) -> tuple[str, int, float]:
    fmt, seed, b64 = job
    f = _formats()[fmt]
    from block_stack_ai import experiment036 as e36
    search = e36.search()
    lib = C.CDLL(str(LIB))
    fn = lib.fn_rc053
    fn.restype = C.c_int
    net = f["net"].read_bytes()
    inputs = base64.b64decode(b64)
    g = f["frozen"]["game"]
    path = DEC / f"{fmt}-{seed}.jsonl"
    tmp = path.with_suffix(".tmp")
    tick = time.perf_counter()
    status = fn(net, len(net), g["ruleset"].encode(), g["mode"].encode(), g["start_level"],
                g["height"], seed, f["frozen"]["line_cap"], f["limits"].tap_interval,
                f["limits"].reaction_frames, search["adjust_k"], search["deep2_k"], SCOPE,
                (C.c_uint8 * len(inputs)).from_buffer_copy(inputs), len(inputs),
                str(tmp).encode())
    if status:
        raise RuntimeError(f"fn_rc053 {fmt} {seed}: {status}")
    tmp.rename(path)
    return fmt, seed, time.perf_counter() - tick


def run(jobs: int, formats: list[str], limit: int | None) -> None:
    from block_stack_ai import experiment041 as e41
    if e41.search_of("d3v18") != __import__("block_stack_ai.experiment036", fromlist=["x"]).search():
        raise ValueError("d3v18's and v36's searches differ; pass each its own")
    DEC.mkdir(parents=True, exist_ok=True)
    todo = [(fmt, s, b) for fmt in formats for s, b in games(fmt, limit)
            if not (DEC / f"{fmt}-{s}.jsonl").exists()]
    with Pool(jobs) as pool:
        for fmt, seed, sec in pool.imap_unordered(_job, todo):
            print(fmt, seed, f"{sec:.1f}s", flush=True)


# ---------------------------------------------------------------- report

def _load(fmt: str, seeds: list[int]) -> list[list[dict]]:
    # The original scratch build printed C's lowercase nan for an absent pose.
    # Preserve the original records and decode those missing values as JSON null.
    return [[json.loads(MISSING_POSE_VALUE.sub(r'\1null', line))
             for line in (DEC / f"{fmt}-{s}.jsonl").read_text().splitlines()]
            for s in seeds]


def _boot(per_game: np.ndarray) -> tuple[float, float, float]:
    rng = np.random.default_rng(53)
    n = len(per_game)
    idx = rng.integers(0, n, size=(RESAMPLES, n))
    means = per_game[idx].mean(axis=1)
    return float(per_game.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def _ci(x: np.ndarray) -> dict:
    m, lo, hi = _boot(x)
    return {"mean": m, "lo": lo, "hi": hi}


def base_calls_per_game(agent: str) -> float:
    prof = json.loads((ROOT / "experiments" / "054a-search-cache" / "freelook.json").read_text())
    fmt = prof["formats"][agent]
    total = sum(c["decisions"] * c["value_calls_per_decision"] for c in fmt["by_band"].values())
    return total / fmt["games"]


def fidelity_checks(decs: list[list[dict]]) -> dict:
    allrows = [r for g in decs for r in g]
    terminal_topouts = sum(
        1 for g in decs if g and not g[-1]["cur_found"] and g[-1]["check"] == -1
        and not any(g[-1][key] for key in ("adjusted", "poses", "placements", "locks18"))
    )
    return {
        "decisions": len(allrows),
        "games": len(decs),
        "cur_not_found": sum(1 for r in allrows if not r["cur_found"]),
        "cur_not_found_with_next_spawn": sum(
            not r["cur_found"] for game in decs for r in game[:-1]
        ),
        "terminal_topouts_without_legal_pose": terminal_topouts,
        "unmapped": sum(r["unmapped"] for r in allrows),
        "adjusted": sum(r["adjusted"] for r in allrows),
        "pick_checked": sum(1 for r in allrows if r["check"] >= 0),
        "pick_mismatch": sum(1 for r in allrows if r["check"] == 0),
    }


def summarise(agent: str, decs: list[list[dict]], checks: dict) -> dict:
    allrows = [r for g in decs for r in g]
    good = [[r for r in g if r["cur_found"]] for g in decs]
    out: dict = {"agent": agent, "checks": checks}
    for ch in ("F", "C"):
        dR = [np.array([r[f"U_{ch}"] - r["U_cur"] for r in g]) for g in good]
        dD = [np.array([r[f"dD_{ch}"] for r in g]) for g in good]
        per_R = np.array([x.sum() for x in dR])
        per_D = np.array([x.sum() for x in dD])
        sub = {}
        for lo, hi in SUBBANDS:
            sub[f"{lo}-{hi - 1}"] = _ci(np.array([sum(r[f"U_{ch}"] - r["U_cur"] for r in g
                                                       if lo <= r["lines"] < hi) for g in good]))
        sub["130-229"] = _ci(np.array([sum(r[f"U_{ch}"] - r["U_cur"] for r in g
                                           if 130 <= r["lines"] < 230) for g in good]))
        subD = {f"{lo}-{hi - 1}": _ci(np.array([sum(r[f"dD_{ch}"] for r in g if lo <= r["lines"] < hi)
                                                for g in good])) for lo, hi in SUBBANDS}
        strata = {}
        for lo, hi in STRATA:
            rows = [r for g in good for r in g if lo <= r["max_height"] < hi]
            strata[f"h{lo}-{hi - 1}"] = {
                "decisions": len(rows),
                "mean_dR": round(float(np.mean([r[f"U_{ch}"] - r["U_cur"] for r in rows])), 2) if rows else None,
                "mean_dD": round(float(np.mean([r[f"dD_{ch}"] for r in rows])), 2) if rows else None}
        flat = [r for g in good for r in g]
        moved = [r for r in flat if not r[f"cur_is_{ch}"]]
        out[ch] = {
            "per_game_dR": _ci(per_R), "per_game_dD": _ci(per_D),
            "subbands_dR": sub, "subbands_dD": subD, "strata": strata,
            "share_decisions_moved": round(len(moved) / len(flat), 4),
            "share_dR_positive": round(sum(r[f"U_{ch}"] > r["U_cur"] for r in flat) / len(flat), 4),
            "mean_differing_previews_when_moved": round(float(np.mean([r[f"differ_{ch}"] for r in moved])), 3) if moved else 0,
            "chosen_is_pre18_lock": sum(1 for r in moved if r[f"z{ch}"]["lock"]),
            "mean_reach_cur_when_moved": round(float(np.mean([r["cur"]["reach"] for r in moved])), 2) if moved else None,
            "mean_reach_chosen_when_moved": round(float(np.mean([r[f"z{ch}"]["reach"] for r in moved])), 2) if moved else None,
            "mean_abs_dx_from_spawn_cur": round(float(np.mean([abs(r["cur"]["x"] - 5) for r in moved])), 2) if moved else None,
            "mean_abs_dx_from_spawn_chosen": round(float(np.mean([abs(r[f"z{ch}"]["x"] - 5) for r in moved])), 2) if moved else None,
        }
        if ch == "F":
            out[ch]["ties_with_cur"] = sum(r["ties_F"] for r in flat)
    # taps (the frame-18 pose facts)
    taps = {"last_pre18_tap": {}, "taps_pre18": {}, "taps_post18": {}}
    for r in allrows:
        for key, val in (("last_pre18_tap", r["last_tap"]), ("taps_pre18", r["taps_pre"]),
                         ("taps_post18", min(r["taps_post"], 6))):
            taps[key][str(val)] = taps[key].get(str(val), 0) + 1
    for label, field in (("cur", "cur"), ("F", "zF"), ("C", "zC")):
        waits = {}
        locks = 0
        for r in allrows:
            if not r["cur_found"]:
                continue
            pose = r[field]
            if pose["lock"]:
                locks += 1
            else:
                w = f'{pose["shift"]},{pose["rotate"]}'
                waits[w] = waits.get(w, 0) + 1
        taps[f"{label}_waits_at_18"] = waits
        taps[f"{label}_is_pre18_lock"] = locks
    out["taps"] = taps
    # cost
    games_n = len(decs)
    calls_c = sum(r["calls_p1"] for r in allrows) / games_n
    calls_f = sum(r["calls_f"] for r in allrows) / games_n
    base = base_calls_per_game(agent)
    projected = {"C": 1 + calls_c / base, "F": 1 + calls_f / base}
    out["cost"] = {
        "base_value_calls_per_game_054a": round(base),
        "extra_calls_per_game_C": round(calls_c), "extra_calls_per_game_F": round(calls_f),
        "projected_time_C": round(projected["C"], 3),
        "projected_time_F": round(projected["F"], 3),
        "mean_extra_calls_per_decision_C": round(calls_c * games_n / len(allrows)),
        "mean_extra_calls_per_decision_F": round(calls_f * games_n / len(allrows)),
        "mean_reach_runs_per_decision": round(float(np.mean([r["reach_runs"] for r in allrows])), 1),
        "mean_poses_per_decision": round(float(np.mean([r["poses"] for r in allrows])), 1),
        "mean_placements_per_decision": round(float(np.mean([r["placements"] for r in allrows])), 1),
        "seconds_per_decision_C": round(float(np.mean([r["sec_p1"] for r in allrows])), 4),
        "seconds_per_decision_F": round(float(np.mean([r["sec_f"] for r in allrows])), 4),
        "seconds_per_decision_D": round(float(np.mean([r["sec_d"] for r in allrows])), 4),
    }
    # gate per chooser
    for ch in ("F", "C"):
        o = out[ch]
        sb = [o["subbands_dR"][f"{lo}-{hi - 1}"]["lo"] > 0 for lo, hi in SUBBANDS]
        o["gate"] = {
            "1_dR": o["per_game_dR"]["mean"] >= BAR and o["per_game_dR"]["lo"] > 0,
            "2_dD": o["per_game_dD"]["mean"] >= BAR and o["per_game_dD"]["lo"] > 0,
            "3_bands": sum(sb) >= 3 and o["subbands_dR"]["130-229"]["lo"] > 0,
            "4_cost": projected[ch] <= COST_BAR,
        }
        o["gate"]["pass"] = all(o["gate"].values())
    return out


def report(limit20: int | None) -> dict:
    result: dict = {"predeclared": "2943ce8", "bar": BAR, "cost_bar": COST_BAR, "formats": {}}
    records = {}
    for fmt, agent in (("20hz", "v36"), ("30hz", "d3v18")):
        seeds = [s for s, _ in games(fmt, limit20 if fmt == "20hz" else None)]
        decs = _load(fmt, seeds)
        if any(not game or any(row["seed"] != seed for row in game) for seed, game in zip(seeds, decs)):
            raise ValueError(f"{fmt}: empty decision file or inconsistent seed")
        checks = fidelity_checks(decs)
        records[fmt] = decs
        result["formats"][fmt] = {"agent": agent, "checks": checks}
    fid_ok = all(
        c["pick_mismatch"] == c["cur_not_found_with_next_spawn"] == c["unmapped"] == 0
        and c["cur_not_found"] == c["terminal_topouts_without_legal_pose"]
        and c["adjusted"] == c["pick_checked"]
        for c in (f["checks"] for f in result["formats"].values())
    )
    result["fidelity_ok"] = fid_ok
    if fid_ok:
        for fmt, f in result["formats"].items():
            result["formats"][fmt] = summarise(f["agent"], records[fmt], f["checks"])
    result["build"] = fid_ok and any(f[ch]["gate"]["pass"] for f in result["formats"].values() for ch in ("F", "C"))
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--jobs", type=int, default=20)
    r.add_argument("--formats", default="20hz,30hz")
    r.add_argument("--limit", type=int, default=None)
    p = sub.add_parser("report")
    p.add_argument("--limit20", type=int, default=None)
    p.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.jobs, a.formats.split(","), a.limit)
    else:
        res = report(a.limit20)
        text = json.dumps(res, indent=1)
        if a.out:
            Path(a.out).write_text(text + "\n")
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
