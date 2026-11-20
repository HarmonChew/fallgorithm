"""Experiment 044 (PLAN.md step 4 option D), step 0a: what our own deeper search says about
the below-230 boards of 036 stage 2 rounds 3-5, and what it costs. Measurement only: no
fit, no games, no GPU, no native change.

    python -m block_stack_ai.experiment044 step0a [--boards N] [--deep-boards N]
        [--deeper-boards N] [--jobs {1,2}]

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
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from . import experiment023 as e23, experiment033 as e33, experiment036 as e36
from . import experiment041 as e41, experiment043 as e43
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
    args = parser.parse_args(argv)
    report = step0a(args.boards, args.deep_boards, args.deeper_boards, args.jobs,
                    tuple(args.rounds), args.out)
    print(f"wall {report['seconds']} s; wrote {args.out / 'step0a.json'} and step0a.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
