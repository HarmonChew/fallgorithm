"""Experiment 044 (PLAN.md step 4 option D), step 0a: what our own deeper search says about
the below-230 boards of 036 stage 2 rounds 3-5, and what it costs. Measurement only: no
fit, no games, no GPU, no native change.

    python -m block_stack_ai.experiment044 step0a [--boards N] [--deep-boards N]
        [--deeper-boards N] [--jobs {1,2}]
    python -m block_stack_ai.experiment044 relabel --rows N [--seed 45] [--jobs J]
    python -m block_stack_ai.experiment044 step0b --rows N [--jobs {1,2}]

Step 0b (``relabel``, ``step0b``; protocol in predeclared.md) is at the end of this file.

The votes are 043's: ``experiment043.search_pairs`` and ``validate_pairs`` on each round's
stored rows, the parent and child rows through ``experiment023._rows(experiment033._split)``.
The stored choice is the board the played search left (the child row: columns and lines).

Every arm is one call of the native single-board commit search
(``native.net_commit`` -> ``fn_net_commit``: NetSearcher with ``set_deep(commit_level, 0,
0)``, ``set_deep2``, ``set_deep3``; the next piece NOT known; the flight state at the spawn)
on the parent board, for the piece the stored search placed (the child's ``last``), with
the agent's drought at that commit (the child row's drought, which counts that piece), the
round's own network (``experiment043.round_player``), 20 Hz (tap interval 3), line cap 430,
start level 18, double killscreen. ``ARMS`` (search arguments from experiment041's ``d3``
setting, which is 035's search and must equal ``experiment036.search()``, the setting 036's
rounds were played with):

* ``c036``, the calibration: 036's own setting as a commit (deep commit and second unknown
  piece k 4 from level 18; third unknown piece [29, 1000, 2 roots, k 2, k2 2], which never
  fires below 230 lines, levels 18-28). It is NOT a replay of the stored decision: the
  played placement is the adjust at the reaction frame (preview known, ``adjust_k`` 8 to
  level 28, reachable from the flight state of that frame), and the stored rows carry
  neither that flight state nor a single-board entry point for it. Its disagreement with
  the stored choice is the floor that the preview, the flight state and 036's exploration
  (0.5% of pieces below 230) set before any change of search;
* ``d3_18``: c036 with the third unknown piece from level 18 ([18, 1000, 2, 2, 2]);
* ``d3_18_r4``: d3_18 with 4 roots for the third piece instead of 2 (a larger commit
  budget; four unknown pieces has no native entry and is not built here).

Each arm runs on a prefix of one fixed random sample of a round's validated votes
(``SAMPLE_SEED``): ``--boards`` for c036, ``--deep-boards`` for d3_18, ``--deeper-boards``
for d3_18_r4, so every deeper arm's boards are also c036's. On a board where an arm's
choice differs from the stored one, both boards are valued with the arm's deepest
evaluator (points of the clear + backup2 k 4 for c036, + backup3 k 2 k2 2 for the d3 arms,
``fn_backup2_values`` / ``fn_backup3_values``), in Tetrises at level 18. Seconds are
single-call seconds (one core each; ``--jobs`` threads call the library at once).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch

from . import experiment020 as e20, experiment023 as e23, experiment033 as e33
from . import experiment036 as e36
from . import experiment037 as e37, experiment041 as e41, experiment042 as e42
from . import experiment043 as e43
from . import native, runner

OUT = runner.PROJECT_ROOT / "experiments" / "044-deep-targets"
STAGE, ROUNDS = 2, (3, 4, 5)
SAMPLE_SEED = 44
BOARDS, DEEP_BOARDS, DEEPER_BOARDS = 2000, 1000, 400
# 043 step0.json: the sweep-3 training set, 448,387 played rows + 1,045,765 child rows
TRAINING_ROWS = 448_387 + 1_045_765
EXPLORE_BELOW_230 = e36.EXPLORE  # 036's per-piece random placement below 230 lines
CALIBRATION = "c036"
ARM_ORDER = ("c036", "d3_18", "d3_18_r4")
SAMPLE_OPTION = {"c036": "boards", "d3_18": "deep_boards", "d3_18_r4": "deeper_boards"}


def arms() -> dict[str, dict[str, Any]]:
    """Each arm's commit search (fn_net_commit's arguments) and value evaluator, built from
    experiment041's ``d3`` setting, which must be the search 036 played."""
    base = e41.search_of("d3")
    played = e36.search()
    keys = ("commit_level", "deep2_level", "deep2_k", "deep3")
    if {k: base[k] for k in keys} != {k: played[k] for k in keys}:
        raise ValueError(f"experiment041's d3 search {base} is not 036's {played}")
    commit = {k: base[k] for k in ("commit_level", "deep2_level", "deep2_k")}
    d3 = list(base["deep3"])
    d3_18 = [18] + d3[1:]
    d3_18_r4 = d3_18[:2] + [4] + d3_18[3:]
    return {
        "c036": commit | {"deep3": d3, "evaluator": ["backup2", base["deep2_k"]],
                          "role": "calibration: 036's own setting as a commit"},
        "d3_18": commit | {"deep3": d3_18, "evaluator": ["backup3", d3_18[3], d3_18[4]],
                           "role": "third unknown piece from level 18"},
        "d3_18_r4": commit | {"deep3": d3_18_r4,
                              "evaluator": ["backup3", d3_18_r4[3], d3_18_r4[4]],
                              "role": "third unknown piece from 18, 4 roots"},
    }


# ---------------------------------------------------------------- pure arithmetic

def sample_votes(ok: np.ndarray, n: int, seed: int = SAMPLE_SEED) -> np.ndarray:
    """Indices into the pairs of ``n`` validated votes drawn without replacement (all of
    them if fewer), in draw order, so a prefix of the result is itself a random sample."""
    valid = np.flatnonzero(ok)
    rng = np.random.default_rng(seed)
    return valid[rng.permutation(len(valid))[:min(n, len(valid))]]


def disagreement(differs: np.ndarray) -> dict[str, Any]:
    boards = int(len(differs))
    count = int(np.count_nonzero(differs))
    return {"boards": boards, "count": count,
            "percent": 100 * count / boards if boards else None}


def value_spread(deep: np.ndarray, stored: np.ndarray) -> dict[str, Any]:
    """The deep search's value of its own choice against its value of the stored choice,
    in Tetrises at 18: means, the difference's mean and sd (n - 1), and the share of boards
    where the deep choice is valued higher."""
    deep, stored = np.asarray(deep, float), np.asarray(stored, float)
    n = len(deep)
    if n == 0:
        return {"boards": 0, "deep_mean": None, "stored_mean": None, "difference_mean": None,
                "difference_sd": None, "share_deep_higher": None}
    diff = deep - stored
    return {"boards": n, "deep_mean": float(deep.mean()), "stored_mean": float(stored.mean()),
            "difference_mean": float(diff.mean()),
            "difference_sd": float(diff.std(ddof=1)) if n > 1 else None,
            "share_deep_higher": float(np.count_nonzero(diff > 0) / n)}


def extrapolate(seconds_per_board: float, boards: int, processes: int) -> dict[str, Any]:
    """An ESTIMATE: ``boards`` searches at the measured single-call seconds, as core hours
    and as wall hours on ``processes`` processes (perfect sharing assumed)."""
    core = seconds_per_board * boards / 3600
    return {"estimate": True, "boards": int(boards), "core_hours": core,
            "processes": processes, "wall_hours": core / processes}


def relabel_cost(search_seconds: float, value_seconds: float | None, rate_percent: float,
                 rows: int, processes: int) -> dict[str, Any]:
    """An ESTIMATE for the training rows: every row must be searched to find the ones the
    deep search disagrees on; at the observed rate those rows then need their deep value
    (one board each, at ``value_seconds`` a board)."""
    changed = rows * rate_percent / 100
    search = extrapolate(search_seconds, rows, processes)
    value = None if value_seconds is None else extrapolate(value_seconds, round(changed),
                                                           processes)
    total = search["core_hours"] + (value["core_hours"] if value else 0.0)
    return {"estimate": True, "rows": rows, "rate_percent": rate_percent,
            "rows_expected_to_change": changed, "search_all_rows": search,
            "value_changed_rows": value, "core_hours": total,
            "wall_hours": total / processes}


# ---------------------------------------------------------------- native calls

def _settled_row(columns: tuple[int, ...], lines: int, drought: int, last: int) -> np.ndarray:
    """A settled board (native columns, 2 hidden rows) in the dump row layout (columns,
    lines, score 0, drought, last; the features are not read by the backups)."""
    row = np.zeros(native.DUMP_STRIDE, np.int32)
    row[:native.WIDTH] = [c >> 2 for c in columns]
    row[native.WIDTH:native.WIDTH + 4] = [lines, 0, drought, last]
    return row


def _values(net: bytes, rows: np.ndarray, evaluator: list[Any]) -> list[float]:
    cfg = e33._config()
    common = {"line_cap": cfg["line_cap"], "start_level": cfg["start_level"],
              "double_killscreen": cfg["double_killscreen"],
              "tap_interval": cfg["tap_interval"]}
    if evaluator[0] == "backup2":
        return native.backup2_values(net, rows.tobytes(), k=evaluator[1], **common)
    return native.backup3_values(net, rows.tobytes(), k=evaluator[1], k2=evaluator[2],
                                 **common)


def board_job(net: bytes, parent_row: np.ndarray, child_row: np.ndarray,
              arm_list: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """Every arm's commit on one board, compared with the stored choice; the values of
    both choices where they differ. Returns per arm: same, deep board, seconds."""
    cfg = e33._config()
    w = native.WIDTH
    lines, drought, last = int(parent_row[w]), int(child_row[w + 2]), int(child_row[w + 3])
    piece = native.PIECES[last]
    columns = tuple(int(c) << 2 for c in parent_row[:w])
    stored = (tuple(int(c) << 2 for c in child_row[:w]), int(child_row[w]) - lines)
    out = {}
    for name, arm in arm_list:
        tick = time.perf_counter()
        choice = native.net_commit(
            net, parent_row.tobytes(), piece, drought, line_cap=cfg["line_cap"],
            start_level=cfg["start_level"], double_killscreen=cfg["double_killscreen"],
            tap_interval=cfg["tap_interval"], commit_level=arm["commit_level"],
            deep2_level=arm["deep2_level"], deep2_k=arm["deep2_k"], deep3=tuple(arm["deep3"]))
        search_seconds = time.perf_counter() - tick
        found = None if choice is None else native.settle(columns, piece, *choice)
        record: dict[str, Any] = {"search_seconds": search_seconds, "none": choice is None,
                                  "choice": choice, "board": found, "same": found == stored}
        if not record["same"] and found is not None:
            tick = time.perf_counter()
            rows = np.stack([_settled_row(found[0], lines + found[1], drought, last),
                             child_row.astype(np.int32)])
            values = _values(net, rows, arm["evaluator"])
            start = cfg["start_level"]
            record["deep_value"] = (native.clear_reward(found[1], lines + found[1], start)
                                    + values[0]) / e36.TETRIS_18
            record["stored_value"] = (native.clear_reward(stored[1], lines + stored[1], start)
                                      + values[1]) / e36.TETRIS_18
            record["value_seconds"] = time.perf_counter() - tick
        out[name] = record
    return out


# ---------------------------------------------------------------- the record

def arm_summary(results: list[dict[str, Any]], name: str, votes: int,
                processes: int) -> dict[str, Any]:
    """One arm on one round from its per-board results (only boards it ran on)."""
    mine = [r[name] for r in results if name in r]
    differs = np.array([not m["same"] for m in mine], bool)
    valued = [m for m in mine if "deep_value" in m]
    search_seconds = float(sum(m["search_seconds"] for m in mine))
    value_seconds = float(sum(m["value_seconds"] for m in valued))
    per_board = search_seconds / len(mine) if mine else math.nan
    # two boards are valued per differing board
    per_value_board = value_seconds / (2 * len(valued)) if valued else None
    rate = disagreement(differs)
    return {"disagreement_with_stored": rate,
            "no_choice": int(sum(m["none"] for m in mine)),
            "values_on_disagreements": value_spread(
                np.array([m["deep_value"] for m in valued]),
                np.array([m["stored_value"] for m in valued])),
            "search_seconds_total": search_seconds,
            "search_seconds_per_board": per_board,
            "value_seconds_total": value_seconds,
            "value_seconds_per_board": per_value_board,
            "full_round": extrapolate(per_board, votes, processes),
            "relabel_training_rows": relabel_cost(per_board, per_value_board,
                                                  rate["percent"] or 0.0, TRAINING_ROWS,
                                                  processes)}


def versus_calibration(results: list[dict[str, Any]], name: str) -> dict[str, Any]:
    """An arm's choice against c036's on the boards both ran on (no preview, no flight
    state, no exploration between them: the search change alone)."""
    both = [r for r in results if name in r and CALIBRATION in r]
    differs = np.array([r[name]["board"] != r[CALIBRATION]["board"] for r in both], bool)
    return disagreement(differs)


def run_round(index: int, sizes: dict[str, int], arm_specs: dict[str, dict[str, Any]],
              jobs: int) -> dict[str, Any]:
    started = time.monotonic()
    path = e36._round_path(STAGE, index)
    d = e23._load_npz(path)
    parent, child, counts = e43.search_pairs(d)
    clock = time.monotonic()
    ok = e43.validate_pairs(d, parent, child)
    reconstruction = counts | {"failed_reach_check": int(np.count_nonzero(~ok)),
                               "failed_rows": [int(i) for i in parent[~ok][:50]],
                               "votes": int(ok.sum()),
                               "seconds": round(time.monotonic() - clock, 1)}
    order = sample_votes(ok, max(sizes.values()))
    parent_rows = e23._rows(e33._split(d, parent[order]))
    child_rows = e23._rows(e33._split(d, child[order]))
    if not np.array_equal(child_rows[:, native.WIDTH + 3], d["last"][child[order]]):
        raise RuntimeError("the child rows' last piece is not the stored piece")
    player = e36._path(e43.round_player(index))
    net = player.read_bytes()
    jobs_list = [[(n, arm_specs[n]) for n in ARM_ORDER if i < sizes[n]]
                 for i in range(len(order))]
    clock = time.monotonic()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(board_job, [net] * len(order), parent_rows, child_rows,
                                jobs_list))
    wall = time.monotonic() - clock
    votes = reconstruction["votes"]
    summary = {n: arm_summary(results, n, votes, jobs) for n in ARM_ORDER}
    for n in ARM_ORDER:
        if n != CALIBRATION:
            summary[n]["disagreement_with_c036"] = versus_calibration(results, n)
    differing = {n: [int(parent[order][i]) for i, r in enumerate(results)
                     if n in r and not r[n]["same"]][:50] for n in ARM_ORDER}
    return {"path": str(path.relative_to(runner.PROJECT_ROOT)), "sha256": e36._sha(path),
            "network": {"path": e43.round_player(index), "sha256": e36._sha(player)},
            "reconstruction": reconstruction, "sample_seed": SAMPLE_SEED,
            "boards": {n: sizes[n] for n in ARM_ORDER},
            "arms": summary, "first_differing_parent_rows": differing,
            "search_wall_seconds": round(wall, 1),
            "seconds": round(time.monotonic() - started, 1)}


def step0a(boards: int, deep_boards: int, deeper_boards: int, jobs: int,
           rounds: tuple[int, ...] = ROUNDS, out: Path = OUT) -> dict[str, Any]:
    if jobs not in (1, 2):
        raise ValueError("jobs must be 1 or 2")
    sizes = {"c036": boards, "d3_18": min(deep_boards, boards),
             "d3_18_r4": min(deeper_boards, deep_boards, boards)}
    tick = time.monotonic()
    created_at = datetime.now(timezone.utc).isoformat()
    library = e36.library_record()
    versions = runner._record_versions()
    specs = arms()
    found = {}
    for index in rounds:
        found[str(index)] = run_round(index, sizes, specs, jobs)
        r = found[str(index)]
        print(f"round {index}: " + ", ".join(
            f"{n} {r['arms'][n]['disagreement_with_stored']['percent']:.1f}% of "
            f"{r['arms'][n]['disagreement_with_stored']['boards']} "
            f"({r['arms'][n]['search_seconds_per_board']:.3f} s a board)"
            for n in ARM_ORDER) + f"; wall {r['seconds']} s", flush=True)
    report = {
        "experiment": out.name, "step": "0a", "created_at": created_at, "device": "cpu",
        "jobs": jobs, "cpu_count_machine": os.cpu_count(), "library": library,
        "versions": versions,
        "purpose": "our own deeper commit search on 036 stage 2 rounds 3-5's below-230 "
                   "boards against each round's stored choice: disagreement, values, cost; "
                   "no fit, no games",
        "native_call": "native.net_commit -> fn_net_commit (single board, next piece not "
                       "known, flight at spawn); values by native.backup2_values / "
                       "backup3_values plus native.clear_reward",
        "search_source": {"experiment041_d3": e41.search_of("d3"),
                          "experiment036_played": e36.search()},
        "stored_choice": "the child row of each vote: the placement the played search "
                         "made, i.e. the adjust at the reaction frame with the preview "
                         f"known, with 036's exploration {EXPLORE_BELOW_230} a piece below "
                         "230 lines",
        "arms": specs, "boards": sizes, "training_rows": TRAINING_ROWS,
        "training_rows_source": "043 step0.json played_rows 448,387 + child_rows 1,045,765",
        "estimates": "every full_round and relabel_training_rows figure is an ESTIMATE from "
                     "the measured single-call seconds, assuming perfect sharing over the "
                     "processes",
        "rounds_run": list(rounds), "rounds": found, "seconds": round(time.monotonic() - tick, 1)}
    e36._write(out / "step0a.json", report)
    (out / "step0a.md").write_text(step0a_markdown(report), encoding="utf-8")
    return report


# ---------------------------------------------------------------- the markdown

def _f(x: float | None, spec: str = ".2f") -> str:
    return "-" if x is None else format(x, spec)


def step0a_markdown(report: dict[str, Any]) -> str:
    arms_ = report["arms"]
    v = report["versions"]
    lines = [
        "# Experiment 044 step 0a: our deeper search on 036 stage 2 rounds 3-5 (below 230)",
        "",
        "Measurement only (no fit, no games). Record: [step0a.json](step0a.json). CPU, "
        f"`--jobs {report['jobs']}` (threads calling the native library; machine has "
        f"{report['cpu_count_machine']} CPUs, {report['jobs']} used), wall "
        f"{report['seconds']} s.",
        "",
        "## Method",
        "",
        "* Votes per round exactly as 043: `search_pairs`, `validate_pairs`, parent and "
        "child rows by `e23._rows(e33._split(...))`. The stored choice is the child board "
        "(columns and lines): the played adjust at the reaction frame, preview known, "
        f"036's exploration {EXPLORE_BELOW_230} a piece below 230.",
        f"* A fixed random sample of each round's votes (numpy `default_rng({SAMPLE_SEED})`"
        "); each arm runs on a prefix of it, so the deeper arms' boards are c036's too.",
        "* Each arm: `native.net_commit` (`fn_net_commit`): one commit decision on the "
        "parent board for the stored piece, next piece unknown, flight at spawn, the "
        "child row's drought, the round's own network (`value_sweep{3,4,5}.bin`), 20 Hz, "
        "line cap 430. Arms (search arguments from experiment041's `d3` = 035's = 036's "
        "played `experiment036.search()`):",
        ""]
    for name in ARM_ORDER:
        a = arms_[name]
        lines.append(f"  * `{name}` ({a['role']}): commit_level {a['commit_level']}, "
                     f"deep2_level {a['deep2_level']}, deep2_k {a['deep2_k']}, deep3 "
                     f"{a['deep3']}; values by points + {a['evaluator'][0]} "
                     f"{a['evaluator'][1:]}; {report['boards'][name]:,} boards a round.")
    lines += [
        "",
        "* `c036` is the calibration, not a replay: below 230 (levels 18-28) 036's third "
        "piece (from 29) never fires, and the stored decision is the adjust with the "
        "preview and the reaction-frame flight state, which no single-board native entry "
        "reproduces. Its disagreement is the floor of preview + flight + exploration; "
        "the deeper arms are also compared with c036 directly (the search change alone).",
        "* Values: on boards where an arm differs from the stored choice, both boards by "
        "the arm's own deepest evaluator, Tetrises at 18. Seconds are single-call seconds "
        "(one core each).",
        "",
        "## Result",
        "",
        "| round | votes | arm | boards | differ from stored | % | differ from c036 | "
        "no choice | s a board (search) | s a board (value) |",
        "|---" * 10 + "|"]
    for index, r in report["rounds"].items():
        for name in ARM_ORDER:
            a = r["arms"][name]
            dis = a["disagreement_with_stored"]
            vc = a.get("disagreement_with_c036")
            lines.append(
                f"| {index} | {r['reconstruction']['votes']:,} | `{name}` | {dis['boards']:,} "
                f"| {dis['count']:,} | {_f(dis['percent'])} | "
                + ("-" if vc is None else f"{vc['count']:,} ({_f(vc['percent'])}%)")
                + f" | {a['no_choice']} | {a['search_seconds_per_board']:.3f} | "
                f"{_f(a['value_seconds_per_board'], '.3f')} |")
    lines += ["", "Values on the disagreeing boards (Tetrises at 18, the arm's evaluator):",
              "", "| round | arm | boards | deep choice mean | stored mean | difference mean "
              "| difference sd | share deep > stored |", "|---" * 8 + "|"]
    for index, r in report["rounds"].items():
        for name in ARM_ORDER:
            s = r["arms"][name]["values_on_disagreements"]
            lines.append(f"| {index} | `{name}` | {s['boards']:,} | {_f(s['deep_mean'], '.3f')} "
                         f"| {_f(s['stored_mean'], '.3f')} | {_f(s['difference_mean'], '.3f')} "
                         f"| {_f(s['difference_sd'], '.3f')} | "
                         f"{_f(None if s['share_deep_higher'] is None else 100 * s['share_deep_higher'], '.1f')}% |")
    lines += ["", f"## Cost (ESTIMATES, from the measured seconds; {report['jobs']} processes, "
              "perfect sharing assumed)", "",
              f"Training rows: {report['training_rows']:,} "
              f"({report['training_rows_source']}).", "",
              "| round | arm | full round: votes | core h | wall h | relabel: rows expected "
              "to change | search all rows core h | value changed rows core h | total wall h |",
              "|---" * 9 + "|"]
    for index, r in report["rounds"].items():
        for name in ARM_ORDER:
            a = r["arms"][name]
            fr, rl = a["full_round"], a["relabel_training_rows"]
            val = rl["value_changed_rows"]
            lines.append(f"| {index} | `{name}` | {fr['boards']:,} | {fr['core_hours']:.2f} | "
                         f"{fr['wall_hours']:.2f} | {rl['rows_expected_to_change']:,.0f} | "
                         f"{rl['search_all_rows']['core_hours']:.1f} | "
                         f"{_f(None if val is None else val['core_hours'], '.1f')} | "
                         f"{rl['wall_hours']:.1f} |")
    lines += ["", "## Versions", "",
              f"* fallgorithm `{v['fallgorithm']['commit']}` "
              f"({'dirty' if v['fallgorithm']['dirty'] else 'clean'}), engine "
              f"`{v['engine']['commit']}`",
              f"* native library sha256 `{report['library']['sha256']}`, ABI "
              f"{report['library']['abi_version']}",
              "", "## Command", "", "```sh",
              "repo=/home/harmon-chew/projects/code/fallgorithm",
              "PYTHONPATH=src CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 \\",
              "  BLOCK_STACK_ROOT=/home/harmon-chew/projects/code/block-stack \\",
              "  FALLGORITHM_NATIVE_LIB=\"$repo/.build/native/libfallgorithm_native.so\" \\",
              "  \"$repo/.venv/bin/python\" -m block_stack_ai.experiment044 step0a "
              f"--boards {report['boards']['c036']} --deep-boards {report['boards']['d3_18']} "
              f"--deeper-boards {report['boards']['d3_18_r4']} --jobs {report['jobs']}"
              + ("" if report["rounds_run"] == list(ROUNDS) else
                 " --rounds " + " ".join(map(str, report["rounds_run"]))),
              "```", ""]
    return "\n".join(lines)


# ================================================================ step 0b: relabel, fit, judge
#
# relabel: a seeded uniform sample of 036 stage 2 sweep 3's below-230 training rows (rounds
# 0-2: played rows, kind 0, and children below 230, kind 1; the target cache built by 036,
# loaded through experiment042.training_targets, never rebuilt), each relabelled by d3_18
# with the network that played its round. step0b: two fits on the same sampled rows, one
# seed, 036's settings (control: 036's stored targets; treatment: the deep values), judged
# paired on step 0a's 2,000-board sample of rounds 3-5's votes.

TRAIN_ROUNDS = (0, 1, 2)
RELABEL_SEED = 45
TEACHER = "d3_18"
PROGRESS_EVERY = 5000
CHANGED_TETRISES = 0.1
PRIMARY_MARGIN_POINTS = SECONDARY_MARGIN_POINTS = 2
GUARD_AGREEMENT = 0.86  # experiment042.AGREEMENT_MIN: one-piece choices vs v36's V18
# relabel method codes, per row
SEARCHED, OWN_BACKUP3, NO_PLACEMENT = 0, 1, 2
METHODS = {SEARCHED: "played row: d3_18 commit for the game's next piece, points + backup3 "
                     "of the chosen child",
           OWN_BACKUP3: "the row's own backup3 (child rows; played rows that end their game)",
           NO_PLACEMENT: "played row whose next piece has no reachable placement: own backup3"}


def relabel_network(index: int) -> str:
    """The below-230 network that played 036 stage 2 round ``index`` (0-2 only): round 0
    by stage 2's warm start (stage 1's agent, its below-230 network 032's V18 sweep 9,
    ``warm_start.json``), rounds 1 and 2 by sweeps 1 and 2."""
    if index not in TRAIN_ROUNDS:
        raise ValueError(f"round {index} is not a training round of sweep 3 (0-2 only)")
    return e36.weights_rel(STAGE, index)


def played_origin(below: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """For the played rows in the cache's order (each part's below-230 rows, parts in round
    order): each row's round and its row index within its part."""
    rounds = np.concatenate([np.full(int(b.sum()), k, np.int8) for k, b in enumerate(below)])
    local = np.concatenate([np.flatnonzero(b) for b in below])
    return rounds, local


def child_origin(kid_lines: list[np.ndarray], split: int) -> tuple[np.ndarray, np.ndarray]:
    """The children's rounds in the cache's order: all parts' children below ``split``
    (kind 1, part order kept), then those at ``split`` or more (kind 2)."""
    rounds = np.concatenate([np.full(len(x), k, np.int8) for k, x in enumerate(kid_lines)])
    lines = np.concatenate(kid_lines)
    return rounds[lines < split], rounds[lines >= split]


def row_rounds(kind: np.ndarray, played: np.ndarray, low: np.ndarray,
               high: np.ndarray) -> np.ndarray:
    """Every cache row's round, checked against the cache's own kind layout."""
    want = np.concatenate([np.zeros(len(played), np.int8), np.ones(len(low), np.int8),
                           np.full(len(high), 2, np.int8)])
    if not np.array_equal(kind, want):
        raise ValueError("the reconstructed rows do not match the cache's kind layout")
    return np.concatenate([played, low, high])


def sample_rows(kind: np.ndarray, rounds: np.ndarray, n: int,
                seed: int = RELABEL_SEED) -> np.ndarray:
    """``n`` cache rows drawn uniformly without replacement (all if fewer) from the played
    rows and the children below 230 of rounds 0-2, in draw order. The children at 230 or
    more (kind 2) are V29's hand-over band, not V18's targets, and are never drawn."""
    if np.any(~np.isin(rounds, TRAIN_ROUNDS)):
        raise ValueError("a row outside rounds 0-2: the target set must be sweep 3's")
    eligible = np.flatnonzero(kind < 2)
    rng = np.random.default_rng(seed)
    return eligible[rng.permutation(len(eligible))[:min(n, len(eligible))]]


def _cache_rows(built: dict[str, np.ndarray], keep: np.ndarray) -> np.ndarray:
    """Cache rows in the dump row layout (the board keys only; the cache's hand-over arrays
    are not row-aligned)."""
    return e23._rows({k: built[k][keep] for k in e23.KEYS})


def _training_set() -> tuple[list[dict[str, np.ndarray]], dict[str, np.ndarray], Path]:
    parts = e37.step0_parts("V18")
    built, cache = e42.training_targets(parts, e36._path(e37.V36_EARLY))
    if cache is None:
        raise ValueError("036 stage 2 sweep 3's target cache is missing: not rebuilt here")
    return parts, built, cache


def reconstruct_rounds(parts: list[dict[str, np.ndarray]], built: dict[str, np.ndarray],
                       jobs: int) -> tuple[np.ndarray, np.ndarray]:
    """Each cache row's round, and each played row's index in its part, by redoing 036's
    child draw (``experiment042.CHILD_SEED``, ``CHILD_SHARE``) and one-piece children under
    v36's V18 (the network the cache was built with), every reconstructed board checked
    equal to the cache's."""
    split = e36.MID_FROM
    below = [p["lines"] < split for p in parts]
    played_rounds, local = played_origin(below)
    played = built["kind"] == 0
    stacked = np.concatenate([e23._rows(e33._split(p, b)) for p, b in zip(parts, below)])
    if not np.array_equal(_cache_rows(built, played), stacked):
        raise ValueError("the cache's played rows are not the parts' below-230 boards")
    rng = np.random.default_rng(e42.CHILD_SEED)
    picked = [e23._rows(e33._split(p, b))[rng.random(int(b.sum())) < e36.CHILD_SHARE]
              for p, b in zip(parts, below)]
    previous = e36._path(e37.V36_EARLY)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        found = list(pool.map(lambda r: e42.one_piece_choices(previous, r), picked))
    kids = [k.reshape(-1, native.DUMP_STRIDE) for k in found]
    kids = [k[k[:, native.WIDTH] >= 0] for k in kids]
    every = e23._rows(e23._boards(np.concatenate(kids)))
    low = every[:, native.WIDTH] < split
    cached = _cache_rows(built, ~played)
    if not np.array_equal(np.concatenate([every[low], every[~low]]), cached):
        raise ValueError("the reconstructed children are not the cache's child rows")
    rounds = row_rounds(built["kind"], played_rounds,
                        *child_origin([k[:, native.WIDTH] for k in kids], split))
    return rounds, np.concatenate([local, np.full(int((~played).sum()), -1)])


def _commit(net: bytes, row: np.ndarray, piece: str, drought: int,
            arm: dict[str, Any]) -> tuple[int, int, int] | None:
    cfg = e33._config()
    return native.net_commit(
        net, row.tobytes(), piece, drought, line_cap=cfg["line_cap"],
        start_level=cfg["start_level"], double_killscreen=cfg["double_killscreen"],
        tap_interval=cfg["tap_interval"], commit_level=arm["commit_level"],
        deep2_level=arm["deep2_level"], deep2_k=arm["deep2_k"], deep3=tuple(arm["deep3"]))


def relabel_job(net: bytes, row: np.ndarray, following: np.ndarray | None,
                arm: dict[str, Any]) -> dict[str, Any]:
    """One row's deep value in Tetrises at 18. A played row with a next board in its game
    (``following``): d3_18's commit for the piece the game placed next (that board's
    ``last``, with its drought) and the chosen child's clear points + backup3; whether the
    choice is the board the game went on to. Otherwise the row's own backup3."""
    tick = time.perf_counter()
    w = native.WIDTH
    cfg = e33._config()
    out: dict[str, Any] = {"same_as_played": False}
    choice = None
    if following is not None:
        last, drought, lines = int(following[w + 3]), int(following[w + 2]), int(row[w])
        piece = native.PIECES[last]
        choice = _commit(net, row, piece, drought, arm)
        if choice is not None:
            columns = tuple(int(c) << 2 for c in row[:w])
            board, cleared = native.settle(columns, piece, *choice)
            played = (tuple(int(c) << 2 for c in following[:w]), int(following[w]) - lines)
            out["same_as_played"] = (board, cleared) == played
            child = _settled_row(board, lines + cleared, drought, last)
            points = native.clear_reward(cleared, lines + cleared, cfg["start_level"])
            backup = _values(net, child[None], arm["evaluator"])[0]
            out |= {"method": SEARCHED, "points": points / e36.TETRIS_18,
                    "backup3": backup / e36.TETRIS_18}
    if following is None or choice is None:
        backup = _values(net, row.astype(np.int32)[None], arm["evaluator"])[0]
        out |= {"method": OWN_BACKUP3 if following is None else NO_PLACEMENT, "points": 0.0,
                "backup3": backup / e36.TETRIS_18}
    out["deep"] = out["points"] + out["backup3"]
    out["seconds"] = time.perf_counter() - tick
    return out


def relabel(n: int, seed: int, jobs: int, out: Path = OUT) -> dict[str, Any]:
    if jobs < 1:
        raise ValueError("jobs must be at least 1")
    tick = time.monotonic()
    created_at = datetime.now(timezone.utc).isoformat()
    library = e36.library_record()
    versions = runner._record_versions()
    arm = arms()[TEACHER]
    parts, built, cache = _training_set()
    rounds, local = reconstruct_rounds(parts, built, jobs)
    print(f"rows reconstructed ({len(rounds):,}; {time.monotonic() - tick:.0f} s)", flush=True)
    sample = sample_rows(built["kind"], rounds, n, seed)
    rows = _cache_rows(built, sample)
    kind, where = built["kind"][sample], rounds[sample]
    following: list[np.ndarray | None] = []
    for i, k in zip(sample, kind):
        if k != 0:
            following.append(None)
            continue
        part, r = parts[rounds[i]], int(local[i])
        nxt = r + 1 < len(part["game"]) and part["game"][r + 1] == part["game"][r]
        following.append(e23._rows(e33._split(part, np.array([r + 1])))[0]
                         if nxt and part["last"][r + 1] >= 0 else None)
    nets = {k: e36._path(relabel_network(k)).read_bytes() for k in TRAIN_ROUNDS}
    results: list[dict[str, Any]] = []
    clock = time.monotonic()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for start in range(0, len(sample), PROGRESS_EVERY):
            stop = min(start + PROGRESS_EVERY, len(sample))
            results += pool.map(relabel_job, [nets[int(k)] for k in where[start:stop]],
                                rows[start:stop], following[start:stop],
                                [arm] * (stop - start))
            done = time.monotonic() - clock
            print(f"{stop:,} / {len(sample):,} rows, {done:.0f} s, about "
                  f"{done / stop * (len(sample) - stop):.0f} s left", flush=True)
    wall = time.monotonic() - clock
    deep = np.array([r["deep"] for r in results])
    stored = built["goal"][sample].astype(np.float64)
    seconds = np.array([r["seconds"] for r in results])
    method = np.array([r["method"] for r in results], np.int8)
    changed = np.abs(deep - stored) > CHANGED_TETRISES
    by_kind = {}
    for name, k in (("played", 0), ("child", 1)):
        m = kind == k
        by_kind[name] = {
            "rows": int(m.sum()),
            "seconds_per_row": float(seconds[m].mean()) if m.any() else None,
            "changed_over_0.1": int(np.count_nonzero(changed & m)),
            "methods": {METHODS[c]: int(np.count_nonzero(m & (method == c))) for c in METHODS},
            "deep_choice_same_as_played": int(sum(r["same_as_played"] for r, x in
                                                  zip(results, m) if x)),
            "mean_deep": float(deep[m].mean()) if m.any() else None,
            "mean_stored": float(stored[m].mean()) if m.any() else None,
            "by_round": {str(j): int(np.count_nonzero(m & (where == j))) for j in TRAIN_ROUNDS}}
    meta = {
        "experiment": out.name, "step": "0b relabel", "created_at": created_at,
        "device": "cpu", "jobs": jobs, "library": library, "versions": versions,
        "seed": seed, "rows_requested": n, "rows": int(len(sample)), "teacher": TEACHER,
        "arm": arm, "target_cache": {
            "path": os.path.relpath(cache, runner.PROJECT_ROOT), "sha256": e36._sha(cache)},
        "networks": {str(k): {"path": relabel_network(k),
                              "sha256": e36._sha(e36._path(relabel_network(k)))}
                     for k in TRAIN_ROUNDS},
        "unit": "Tetrises at level 18", "methods": {str(k): v for k, v in METHODS.items()},
        "stored": "036's cached target (built['goal']): played rows lambda 0.95 returns of "
                  "backup2 k 4 under v36's V18, children below 230 backup2 k 4",
        "by_kind": by_kind, "changed_over_0.1": int(changed.sum()),
        "search_wall_seconds": round(wall, 1), "seconds": round(time.monotonic() - tick, 1)}
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"deep-targets-{n}.npz"
    partial = path.with_name(path.stem + ".partial.npz")
    np.savez(partial, rows=sample, kind=kind, round=where, deep=deep, stored=stored,
             points=np.array([r["points"] for r in results]),
             backup3=np.array([r["backup3"] for r in results]), method=method,
             same_as_played=np.array([r["same_as_played"] for r in results]),
             seconds=seconds, meta=np.array(json.dumps(meta)))
    partial.replace(path)
    meta["path"] = str(path)
    return meta


# ---------------------------------------------------------------- step 0b's statistics

def join_targets(goal: np.ndarray, kind: np.ndarray,
                 record: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The sampled rows' (indices, control targets, treatment targets): control the cache's
    stored target, treatment the deep value, after checking the record's stored values and
    kinds are the cache's at those rows (so the record belongs to this cache)."""
    rows = np.asarray(record["rows"])
    if len(np.unique(rows)) != len(rows):
        raise ValueError("a row is sampled twice")
    if not np.array_equal(np.asarray(record["kind"]), kind[rows]):
        raise ValueError("the record's kinds are not the cache's")
    if not np.allclose(np.asarray(record["stored"]), goal[rows].astype(np.float64),
                       rtol=0, atol=1e-6):
        raise ValueError("the record's stored values are not the cache's targets")
    deep = np.asarray(record["deep"], np.float64)
    if not np.all(np.isfinite(deep)):
        raise ValueError("a deep value is not finite")
    return rows, goal[rows].astype(np.float64), deep


def paired_arms(control: np.ndarray, treatment: np.ndarray) -> dict[str, Any]:
    """control vs treatment on the same votes: counts, discordant pairs, exact McNemar,
    2,000-resample paired bootstrap (043's) of the difference in points."""
    control, treatment = np.asarray(control, bool), np.asarray(treatment, bool)
    if len(control) != len(treatment):
        raise ValueError("a paired test needs the same votes")
    b = int(np.count_nonzero(treatment & ~control))
    c = int(np.count_nonzero(control & ~treatment))
    votes = len(control)
    low, high = e43.paired_bootstrap(control, treatment)
    difference = int(treatment.sum()) - int(control.sum())
    return {"votes": votes, "control_matching": int(control.sum()),
            "treatment_matching": int(treatment.sum()),
            "control_agreement": float(control.mean()) if votes else None,
            "treatment_agreement": float(treatment.mean()) if votes else None,
            "treatment_only": b, "control_only": c,
            "difference_points": 100 * difference / votes if votes else None,
            "mcnemar_exact_p": e43.mcnemar_exact(b, c),
            "bootstrap_95_points": [low, high],
            "bootstrap": {"resamples": e43.BOOTSTRAP_RESAMPLES, "seed": e43.BOOTSTRAP_SEED}}


def margin_met(control_matching: int, treatment_matching: int, votes: int,
               points: int) -> bool:
    """treatment at least ``points`` percentage points above control, exact counts."""
    return 100 * (treatment_matching - control_matching) >= points * votes


def primary_bar(per_round: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The deciding bar: pooled over the rounds' votes treatment >= control + 2 points
    (agreement with d3_18's own choice), and no round with treatment below control."""
    votes = sum(r["votes"] for r in per_round.values())
    c = sum(r["control_matching"] for r in per_round.values())
    t = sum(r["treatment_matching"] for r in per_round.values())
    pooled = margin_met(c, t, votes, PRIMARY_MARGIN_POINTS)
    below = [k for k, r in per_round.items() if r["treatment_matching"] < r["control_matching"]]
    return {"votes": votes, "control_matching": c, "treatment_matching": t,
            "difference_points": 100 * (t - c) / votes if votes else None,
            "pooled_margin_met": pooled, "rounds_below_control": below,
            "passed": pooled and not below}


def secondary_bar(per_round: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The plan's bar, reported: pooled agreement with the stored choice 2 points up."""
    votes = sum(r["votes"] for r in per_round.values())
    c = sum(r["control_matching"] for r in per_round.values())
    t = sum(r["treatment_matching"] for r in per_round.values())
    return {"votes": votes, "difference_points": 100 * (t - c) / votes if votes else None,
            "passed": margin_met(c, t, votes, SECONDARY_MARGIN_POINTS)}


def verdict(primary_passed: bool, guard_passed: bool) -> str:
    if not primary_passed:
        return "fail"
    return "pass" if guard_passed else "marginal"


# ---------------------------------------------------------------- step 0b's run

def round_votes(index: int, arm: dict[str, Any], jobs: int) -> dict[str, Any]:
    """Step 0a's sample of round ``index``'s votes (SAMPLE_SEED, the first BOARDS validated
    votes in draw order) with d3_18's choice recomputed under the round's own network
    (step0a.json keeps only the first 50 differing rows, not per-board choices); the first
    DEEP_BOARDS are checked against step0a.json's d3_18 counts."""
    d = e23._load_npz(e36._round_path(STAGE, index))
    parent, child, _ = e43.search_pairs(d)
    ok = e43.validate_pairs(d, parent, child)
    order = sample_votes(ok, BOARDS)
    parent_rows = e23._rows(e33._split(d, parent[order]))
    child_rows = e23._rows(e33._split(d, child[order]))
    net = e36._path(e43.round_player(index)).read_bytes()
    w = native.WIDTH

    def deep_board(pair: tuple[np.ndarray, np.ndarray]) -> tuple[tuple[int, ...], int] | None:
        p, c = pair
        piece = native.PIECES[int(c[w + 3])]
        choice = _commit(net, p, piece, int(c[w + 2]), arm)
        if choice is None:
            return None
        board, cleared = native.settle(tuple(int(x) << 2 for x in p[:w]), piece, *choice)
        return tuple(x >> 2 for x in board), int(p[w]) + cleared

    clock = time.monotonic()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        deep = list(pool.map(deep_board, zip(parent_rows, child_rows)))
    seconds = time.monotonic() - clock
    stored = [(tuple(int(x) for x in c[:w]), int(c[w])) for c in child_rows]
    differs = [b != s for b, s in zip(deep, stored)]
    record = e36._load(OUT / "step0a.json")["rounds"][str(index)]
    want = record["arms"][TEACHER]["disagreement_with_stored"]["count"]
    got = int(sum(differs[:DEEP_BOARDS]))
    drawn = parent[order]
    first = [int(drawn[i]) for i in range(min(DEEP_BOARDS, len(drawn)))
             if differs[i]][:50]
    if got != want or first != record["first_differing_parent_rows"][TEACHER]:
        raise RuntimeError(f"round {index}: d3_18 differs from stored on {got} of the first "
                           f"{DEEP_BOARDS} boards, step0a.json has {want}")
    return {"parent_rows": parent_rows, "child_rows": child_rows, "deep": deep,
            "stored": stored, "votes": int(ok.sum()), "boards": len(order),
            "no_choice": int(sum(b is None for b in deep)),
            "d3_18_differs_from_stored": int(sum(differs)),
            "self_check": {"boards": DEEP_BOARDS, "d3_18_differs": got, "step0a": want,
                           "passed": True},
            "d3_18_seconds": round(seconds, 1)}


def vote_hits(choices: np.ndarray, votes: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """Per vote: the network's one-piece choice for the placed piece equals d3_18's board
    (primary) and equals the stored board (secondary); no d3_18 choice never matches."""
    w = native.WIDTH
    pieces = votes["child_rows"][:, w + 3].astype(int)
    pick = choices[np.arange(len(pieces)), pieces]
    mine = [(tuple(int(x) for x in p[:w]), int(p[w])) if p[w] >= 0 else None for p in pick]
    primary = np.array([m is not None and m == d for m, d in zip(mine, votes["deep"])])
    secondary = np.array([m is not None and m == s for m, s in zip(mine, votes["stored"])])
    return primary, secondary


def step0b(n: int, jobs: int, out: Path = OUT, targets: Path | None = None) -> dict[str, Any]:
    if jobs not in (1, 2):
        raise ValueError("jobs must be 1 or 2")
    tick = time.monotonic()
    created_at = datetime.now(timezone.utc).isoformat()
    library = e36.library_record()
    versions = runner._record_versions()
    torch.set_num_threads(jobs)
    arm = arms()[TEACHER]
    source = targets or out / f"deep-targets-{n}.npz"
    record = e23._load_npz(source)
    meta = json.loads(str(record["meta"]))
    parts, built, cache = _training_set()
    del parts
    if meta["target_cache"]["sha256"] != e36._sha(cache):
        raise ValueError(f"{source} was relabelled from another target cache")
    rows, control_goal, treatment_goal = join_targets(built["goal"], built["kind"], record)
    boards = e33._split({k: built[k] for k in e23.KEYS}, rows)
    previous = e36._path(e37.V36_EARLY)
    settings = e36._load(e23.CONFIG)["fit"]
    seed = settings["torch_seed"] + 100 * e43.STAGE + e43.SWEEP
    # 036's settings; only a smoke sample under one batch caps the batch (no step else)
    fit = settings | ({"batch": len(rows)} if len(rows) < settings["batch"] else {})
    cap = e33._config()["line_cap"]
    out.mkdir(parents=True, exist_ok=True)
    weights, fits = {}, {}
    for name, goal in (("control", control_goal), ("treatment", treatment_goal)):
        clock = time.monotonic()
        torch.manual_seed(seed)
        model = e20.read_export(previous)
        log = e23._fit(model, e23._tensors(boards, goal, "cpu"), fit, cap)
        weights[name] = out / f"step0b-{n}-{name}.bin"
        fits[name] = {"weights": {"path": str(weights[name]),
                                  "sha256": e20.export(model, weights[name])},
                      "native_check": e43.native_check(model, weights[name],
                                                       e23._rows(boards)[:1000]),
                      "training_log": log, "seconds": round(time.monotonic() - clock, 1)}
        print(f"{name}: fitted in {fits[name]['seconds']} s", flush=True)

    rounds: dict[str, dict[str, Any]] = {}
    hits: dict[str, dict[str, np.ndarray]] = {"primary_control": {}, "primary_treatment": {},
                                              "secondary_control": {},
                                              "secondary_treatment": {}}
    for index in ROUNDS:
        clock = time.monotonic()
        votes = round_votes(index, arm, jobs)
        for name in ("control", "treatment"):
            choices = e42.one_piece_choices(weights[name], votes["parent_rows"])
            primary, secondary = vote_hits(choices, votes)
            hits[f"primary_{name}"][str(index)] = primary
            hits[f"secondary_{name}"][str(index)] = secondary
        k = str(index)
        rounds[k] = {
            "votes_in_round": votes["votes"], "boards": votes["boards"],
            "no_d3_18_choice": votes["no_choice"],
            "d3_18_differs_from_stored": votes["d3_18_differs_from_stored"],
            "self_check_step0a": votes["self_check"], "d3_18_seconds": votes["d3_18_seconds"],
            "primary": paired_arms(hits["primary_control"][k], hits["primary_treatment"][k]),
            "secondary": paired_arms(hits["secondary_control"][k],
                                     hits["secondary_treatment"][k]),
            "seconds": round(time.monotonic() - clock, 1)}
        print(f"round {index}: primary {rounds[k]['primary']['difference_points']:+.2f} pts, "
              f"secondary {rounds[k]['secondary']['difference_points']:+.2f} pts, "
              f"{rounds[k]['seconds']} s", flush=True)

    def pooled(kind: str) -> dict[str, Any]:
        return paired_arms(np.concatenate(list(hits[f"{kind}_control"].values())),
                           np.concatenate(list(hits[f"{kind}_treatment"].values())))

    fixed = e42.choice_rows(e23._load_npz(e36._round_path(STAGE, 0)))
    reference = e42.one_piece_choices(previous, fixed)
    guard = {name: e42.choice_agreement(reference, e42.one_piece_choices(weights[name], fixed))
             for name in ("control", "treatment")}
    guard_passed = guard["treatment"]["agreement"] >= GUARD_AGREEMENT
    primary = primary_bar({k: r["primary"] for k, r in rounds.items()})
    report = {
        "experiment": out.name, "step": "0b", "created_at": created_at, "device": "cpu",
        "jobs": jobs, "library": library, "versions": versions, "torch": torch.__version__,
        "targets": {"path": str(source), "sha256": e36._sha(source), "rows": int(len(rows)),
                    "played_rows": int(np.count_nonzero(built["kind"][rows] == 0)),
                    "child_rows": int(np.count_nonzero(built["kind"][rows] == 1)),
                    "relabel": {k: meta[k] for k in ("seed", "teacher", "networks",
                                                     "target_cache")}},
        "warm_start": {"path": e37.V36_EARLY, "sha256": e36._sha(previous)},
        "fit_settings": fit, "fit_settings_036": settings, "torch_seed": seed,
        "steps": fit["epochs"] * len(rows) // fit["batch"], "fits": fits,
        "votes": {"rounds": list(ROUNDS), "sample_seed": SAMPLE_SEED, "boards": BOARDS,
                  "d3_18": "recomputed (step0a.json keeps no per-board choices), checked "
                           "against step0a.json's first 1,000 boards a round"},
        "rounds": rounds,
        "pooled": {"primary": pooled("primary"), "secondary": pooled("secondary")},
        "bars": {"primary": primary | {"margin_points": PRIMARY_MARGIN_POINTS},
                 "secondary": secondary_bar({k: r["secondary"] for k, r in rounds.items()})
                              | {"margin_points": SECONDARY_MARGIN_POINTS,
                                 "deciding": False},
                 "guard": {"agreement_min": GUARD_AGREEMENT, "v36_V18": guard,
                           "passed": guard_passed}},
        "verdict": verdict(primary["passed"], guard_passed),
        "seconds": round(time.monotonic() - tick, 1)}
    e36._write(out / f"step0b-{n}.json", report)
    return report


def step0b_table(report: dict[str, Any]) -> str:
    lines = ["| round | votes | measure | control | treatment | treatment-only | control-only "
             "| diff (pts) | McNemar p | 95% CI (pts) |", "|---" * 10 + "|"]
    for index, r in list(report["rounds"].items()) + [("pooled", report["pooled"])]:
        for measure in ("primary", "secondary"):
            p = r[measure]
            low, high = p["bootstrap_95_points"]
            lines.append(f"| {index} | {p['votes']:,} | {measure} | "
                         f"{100 * p['control_agreement']:.2f}% | "
                         f"{100 * p['treatment_agreement']:.2f}% | {p['treatment_only']:,} | "
                         f"{p['control_only']:,} | {p['difference_points']:+.2f} | "
                         f"{p['mcnemar_exact_p']:.3g} | [{low:+.2f}, {high:+.2f}] |")
    g = report["bars"]["guard"]["v36_V18"]
    lines.append(f"\nguard (v36 V18, 3,000 boards): control "
                 f"{100 * g['control']['agreement']:.2f}%, treatment "
                 f"{100 * g['treatment']['agreement']:.2f}%; verdict {report['verdict']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    a = commands.add_parser("step0a", help="deeper search vs the stored choice, and its cost")
    a.add_argument("--boards", type=int, default=BOARDS, help="c036 boards a round")
    a.add_argument("--deep-boards", type=int, default=DEEP_BOARDS, help="d3_18 boards a round")
    a.add_argument("--deeper-boards", type=int, default=DEEPER_BOARDS,
                   help="d3_18_r4 boards a round")
    a.add_argument("--jobs", type=int, choices=(1, 2), default=2)
    a.add_argument("--rounds", type=int, nargs="+", default=list(ROUNDS))
    a.add_argument("--out", type=Path, default=OUT, help="directory for step0a.json/.md")
    r = commands.add_parser("relabel", help="d3_18 values for a seeded sample of sweep 3's "
                            "below-230 training rows (rounds 0-2)")
    r.add_argument("--rows", type=int, required=True)
    r.add_argument("--seed", type=int, default=RELABEL_SEED)
    r.add_argument("--jobs", type=int, default=2,
                   help="threads calling the native library (one core each)")
    r.add_argument("--out", type=Path, default=OUT)
    b = commands.add_parser("step0b", help="fit control and treatment on the relabelled rows "
                            "and judge them paired on rounds 3-5")
    b.add_argument("--rows", type=int, required=True)
    b.add_argument("--jobs", type=int, choices=(1, 2), default=2)
    b.add_argument("--out", type=Path, default=OUT)
    b.add_argument("--targets", type=Path, default=None,
                   help="the relabel record (default OUT/deep-targets-<rows>.npz)")
    args = parser.parse_args(argv)
    if args.command == "relabel":
        found = relabel(args.rows, args.seed, args.jobs, args.out)
        kinds = found["by_kind"]
        print(f"rows {found['rows']:,} (played {kinds['played']['rows']:,}, child "
              f"{kinds['child']['rows']:,}); seconds {found['seconds']}; rows changed by "
              f"more than 0.1 Tetrises {found['changed_over_0.1']:,} (played "
              f"{kinds['played']['changed_over_0.1']:,}, child "
              f"{kinds['child']['changed_over_0.1']:,}); s a row played "
              f"{kinds['played']['seconds_per_row']}, child {kinds['child']['seconds_per_row']}"
              f"; wrote {found['path']}")
        return 0
    if args.command == "step0b":
        report = step0b(args.rows, args.jobs, args.out, args.targets)
        print(step0b_table(report))
        print(f"wall {report['seconds']} s; wrote {args.out / f'step0b-{args.rows}.json'}")
        return 0
    report = step0a(args.boards, args.deep_boards, args.deeper_boards, args.jobs,
                    tuple(args.rounds), args.out)
    print(f"wall {report['seconds']} s; wrote {args.out / 'step0a.json'} and step0a.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
