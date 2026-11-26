"""Experiment 055 step 3.0: the sibling Q-values (predeclared.md section 5) and the entry
point for the fit (``experiment055_fit``).

``siblings`` samples 10,000 eligible played rows from each of 036 stage 2's rounds 0-2,
and for each decision (044's relabel definition) values every legal root at the spawn as
``clear_reward + backup3`` under the round's own teacher network, with every section 5
check. It writes ``runs/055/siblings.npz`` and ``siblings.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from . import experiment023 as e23, experiment033 as e33, experiment036 as e36
from . import experiment044 as e44
from . import native, runner

RUNS = runner.PROJECT_ROOT / "runs" / "055"
PER_ROUND = 10_000
SEED_BASE = 55_000
PILOT = 600
PILOT_MAX_MINUTES = 90.0
CUT_UNIT = 3_000
PROGRESS_EVERY = 1_000
TIE_TOL = 1e-6  # Tetrises, value join
MIN_CASCADE_SHARE = 0.995

SHAS = {
    "runs/036-data/stage2/targets3.npz":
        "929b37dfaa24dcbd4475c66a303556a79079a1524b766dcf7d3dd907cca175c9",
    "experiments/044-deep-targets/deep-targets-1494152.npz":
        "ce02ffe0cb0e0504d6b11ac3274b44744dbd1c6352a3f37bcdeae5b82a8cbbd5",
    "runs/036-data/stage2/round0.npz":
        "f9a318155916600502b5543082638352c1ebabf0015682fc702129355a50c272",
    "runs/036-data/stage2/round1.npz":
        "8f0379489f9ee63458d8b792fa46dee7e2151eb9ae70cfa187dc9647dbd697c8",
    "runs/036-data/stage2/round2.npz":
        "1ea2b7395d1dfb73860bdb695cfaa8ea6d3321c78d8f394fafad5462f2a886e9",
    "experiments/032-v18-search-taught/value_sweep9.bin":
        "33fc13e7ce19e9e7c0a666fff7fb2571f2df0d540d2a951b900cdb62f9ca36ef",
    "experiments/036-20hz-full-reteach/stage2/value_sweep1.bin":
        "74790606cf9648c639af01a63c400a4a4d9719a5c67740ade0ea2f40cdf2edd1",
    "experiments/036-20hz-full-reteach/stage2/value_sweep2.bin":
        "ee9162c2de132cf7574e4181270ae7f49c9e00ea1bfa01eaa4402b27d409d580",
}
NATIVE_SHA = "67d501e301028a890c83891f1c00f973847f7f999204cf21deb3acd1d1ff7927"


# ---------------------------------------------------------------- pure helpers

def interleave(per_round: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Round-interleaved order: round 0, 1, 2 (those that still have rows), then the next
    index. Returns (rounds, the entries) in processing order."""
    longest = max(len(x) for x in per_round)
    rounds, entries = [], []
    for i in range(longest):
        for k, x in enumerate(per_round):
            if i < len(x):
                rounds.append(k)
                entries.append(x[i])
    return np.array(rounds, np.int8), np.array(entries, np.int64)


def shortlist(stage1: np.ndarray, keep: int = 4) -> np.ndarray:
    """Stage 1: roots by points + backup, stable-sorted descending, the first ``keep``."""
    return np.argsort(-np.asarray(stage1), kind="stable")[:keep]


def narrow(order: np.ndarray, stage2: np.ndarray, keep: int = 2) -> np.ndarray:
    """Stage 2: the shortlist re-sorted (stable, descending) by points + backup2."""
    return order[np.argsort(-np.asarray(stage2), kind="stable")][:keep]


def winner(order: np.ndarray, stage3: np.ndarray) -> int:
    """Stage 3: the first of the highest points + backup3 (``stage3`` indexed by root)."""
    best = int(order[0])
    for i in order[1:]:
        if stage3[i] > stage3[best]:
            best = int(i)
    return best


def tie_in_max(q: np.ndarray) -> bool:
    return int(np.count_nonzero(q == q.max())) > 1


def sha_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- inputs and sample

def check_inputs() -> dict[str, str]:
    found = {}
    for rel, want in SHAS.items():
        got = sha_of(runner.PROJECT_ROOT / rel)
        if got != want:
            raise ValueError(f"P1: {rel} sha256 {got} is not the predeclared {want}")
        found[rel] = got
    lib = native.library_path()
    got = sha_of(Path(lib))
    if got != NATIVE_SHA:
        raise ValueError(f"P1: native library {lib} sha256 {got} is not {NATIVE_SHA}")
    found["native"] = got
    for k in e44.TRAIN_ROUNDS:
        if e44.relabel_network(k) not in SHAS:
            raise ValueError(f"round {k}'s teacher {e44.relabel_network(k)} is not pinned")
    return found


def sample() -> dict[str, Any]:
    """The cache, the deep record, the eligible rows and the 30,000 decisions in order."""
    rec = e23._load_npz(e44.OUT / "deep-targets-1494152.npz")
    parts, built, cache = e44._training_set()
    below = [p["lines"] < e36.MID_FROM for p in parts]
    origin, local = e44.played_origin(below)
    played = np.flatnonzero(built["kind"] == 0)
    if not np.array_equal(played, np.arange(len(played))) or len(played) != len(origin):
        raise ValueError("P2: the cache's played rows are not its first rows, in origin order")
    stacked = np.concatenate([e23._rows(e33._split(p, b)) for p, b in zip(parts, below)])
    if not np.array_equal(e44._cache_rows(built, played), stacked):
        raise ValueError("P2: the cache's played rows are not the parts' below-230 boards")
    rows, _, _ = e44.join_targets(built["goal"], built["kind"], rec)  # P2: kinds, stored
    if len(rows) != 1_492_687:
        raise ValueError(f"P2: {len(rows):,} joined rows, not 1,492,687")
    is_played = np.asarray(rec["kind"]) == 0
    if not np.array_equal(np.asarray(rec["round"])[is_played], origin[rows[is_played]]):
        raise ValueError("P2: a played row's npz round is not played_origin's")
    pos_of = np.full(len(built["kind"]), -1, np.int64)
    pos_of[rows] = np.arange(len(rows))
    eligible = []
    for k, part in enumerate(parts):
        mine = np.flatnonzero(origin == k)
        r = local[mine]
        ok = r + 1 < len(part["game"])
        nxt = np.minimum(r + 1, len(part["game"]) - 1)
        ok &= part["game"][nxt] == part["game"][r]
        ok &= part["last"][nxt] >= 0
        eligible.append(mine[ok])
    drawn = [e[np.random.default_rng(SEED_BASE + k).permutation(len(e))[:PER_ROUND]]
             for k, e in enumerate(eligible)]
    if any(len(d) != PER_ROUND for d in drawn):
        raise ValueError("P2: fewer than 10,000 eligible rows in a round")
    rounds, order = interleave(drawn)
    return {"rec": rec, "parts": parts, "built": built, "cache": cache, "origin": origin,
            "local": local, "pos_of": pos_of, "eligible": [len(e) for e in eligible],
            "rounds": rounds, "order": order}


# ---------------------------------------------------------------- one decision

def run_decision(net: bytes, row: np.ndarray, following: np.ndarray, arm: dict[str, Any]
                 ) -> dict[str, Any]:
    tick = time.perf_counter()
    cfg = e33._config()
    w = native.WIDTH
    last, drought, lines = int(following[w + 3]), int(following[w + 2]), int(row[w])
    piece = native.PIECES[last]
    common = dict(line_cap=cfg["line_cap"], start_level=cfg["start_level"],
                  double_killscreen=cfg["double_killscreen"],
                  tap_interval=cfg["tap_interval"])
    level = native.level_for_lines(lines, cfg["start_level"])
    period, rows = native.gravity(level, native.DOUBLE_KILLSCREEN)
    columns = tuple(int(c) << 2 for c in row[:w])
    roots = native.reachable(columns, piece, native.Flight(), period=period, rows=rows,
                             interval=cfg["tap_interval"])
    n = len(roots)
    commit = e44._commit(net, row, piece, drought, arm)
    out: dict[str, Any] = {"piece": last, "drought": drought, "lines": lines, "n": n,
                           "commit": commit}
    if n == 0:
        out |= {"roots": np.zeros((0, 3), np.int16), "child": np.zeros((0, w), np.int32),
                "after": np.zeros(0, np.int16), "cleared": np.zeros(0, np.int8),
                "reward": np.zeros(0), "backup": np.zeros(0), "q": np.zeros(0),
                "cascade": None, "seconds": time.perf_counter() - tick}
        return out
    kids, points, cleared = [], [], []
    for (o, x, y, _) in roots:
        board, cl = native.settle(columns, piece, o, x, y)
        kids.append(e44._settled_row(board, lines + cl, drought, last))
        points.append(native.clear_reward(cl, lines + cl, cfg["start_level"]))
        cleared.append(cl)
    kids, points = np.stack(kids), np.array(points)
    kb = kids.tobytes()
    s1 = np.array(native.backup_values(net, kb, **common)[0]) + points
    order = shortlist(s1)
    s2 = np.array(native.backup2_values(net, kids[order].tobytes(), k=arm["deep2_k"],
                                        **common)) + points[order]
    two = narrow(order, s2)
    b3 = np.array(native.backup3_values(net, kb, k=arm["deep3"][3], k2=arm["deep3"][4],
                                        **common))
    s3 = b3 + points
    best = winner(two, s3)
    unit = e36.TETRIS_18
    out |= {"roots": np.array([r[:3] for r in roots], np.int16), "child": kids[:, :w],
            "after": kids[:, w].astype(np.int16), "cleared": np.array(cleared, np.int8),
            "reward": points / unit, "backup": (s1 - points) / unit, "q": s3 / unit,
            "cascade": best, "short4": order, "seconds": time.perf_counter() - tick}
    return out


# ---------------------------------------------------------------- the run

def siblings(jobs: int, limit: int | None = None, out: Path = RUNS) -> dict[str, Any]:
    if jobs < 1:
        raise ValueError("jobs must be at least 1")
    started = time.monotonic()
    created_at = datetime.now(timezone.utc).isoformat()
    library, versions = e36.library_record(), runner._record_versions()
    shas = check_inputs()
    arm = e44.arms()[e44.TEACHER]
    s = sample()
    print(f"inputs and sample ready ({time.monotonic() - started:.0f} s); eligible by round "
          f"{s['eligible']}", flush=True)
    order, rounds = s["order"], s["rounds"]
    total = len(order) if limit is None else min(limit, len(order))
    nets = {k: e36._path(e44.relabel_network(k)).read_bytes() for k in e44.TRAIN_ROUNDS}
    parts, local = s["parts"], s["local"]
    rows = e44._cache_rows(s["built"], order)
    w = native.WIDTH
    following = []
    for i, k in zip(order, rounds):
        part, r = parts[k], int(local[i])
        following.append(e23._rows(e33._split(part, np.array([r + 1])))[0])
    results: list[dict[str, Any]] = []
    pilot_record: dict[str, Any] = {}

    def chunk(a: int, b: int, pool: ThreadPoolExecutor) -> None:
        results.extend(pool.map(run_decision, [nets[int(k)] for k in rounds[a:b]],
                                rows[a:b], following[a:b], [arm] * (b - a)))

    clock = time.monotonic()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pilot = min(PILOT, total)
        chunk(0, pilot, pool)
        wall = time.monotonic() - clock
        projected = wall / pilot * len(order) / 60.0
        pilot_record = {"decisions": pilot, "wall_seconds": round(wall, 1),
                        "projected_minutes_all_30000": round(projected, 1), "jobs": jobs,
                        "limit_minutes": PILOT_MAX_MINUTES}
        if limit is None and projected > PILOT_MAX_MINUTES:
            fit = int(PILOT_MAX_MINUTES / projected * len(order)) // CUT_UNIT * CUT_UNIT
            total = max(fit, pilot)
            pilot_record["cut_to"] = total
        else:
            pilot_record["cut_to"] = None
        print(f"pilot {pilot} decisions in {wall:.0f} s: projects {projected:.1f} min for "
              f"{len(order):,}; cut {pilot_record['cut_to']}; running {total:,}", flush=True)
        for a in range(pilot, total, PROGRESS_EVERY):
            b = min(a + PROGRESS_EVERY, total)
            chunk(a, b, pool)
            done = time.monotonic() - clock
            print(f"{b:,} / {total:,} decisions, {done:.0f} s, about "
                  f"{done / b * (total - b):.0f} s left", flush=True)
    search_wall = time.monotonic() - clock
    return finish(s, results, total, rounds, order, jobs, search_wall, pilot_record, library,
                  versions, shas, created_at, started, out, limit is not None)


def finish(s: dict[str, Any], results: list[dict[str, Any]], total: int, rounds: np.ndarray,
           order: np.ndarray, jobs: int, search_wall: float, pilot: dict[str, Any],
           library: dict[str, Any], versions: dict[str, Any], shas: dict[str, str],
           created_at: str, started: float, out: Path, smoke: bool) -> dict[str, Any]:
    rounds, order = rounds[:total], order[:total]
    unit = e36.TETRIS_18
    counts = np.array([r["n"] for r in results], np.int64)
    offsets = np.concatenate([[0], np.cumsum(counts)])
    cat = lambda key, shape=(): (np.concatenate([r[key] for r in results]) if offsets[-1]
                                 else np.zeros((0,) + shape))
    commit_idx = np.full(total, -1, np.int64)
    cascade_idx = np.full(total, -1, np.int64)
    q_commit = np.full(total, np.nan)
    argmax_idx = np.full(total, -1, np.int64)
    argmax_in_short = np.zeros(total, bool)
    better_exists = np.zeros(total, bool)
    tie = np.zeros(total, bool)
    for d, r in enumerate(results):
        if r["n"] == 0:
            continue
        keys = [tuple(int(v) for v in x) for x in r["roots"]]
        if r["commit"] is not None and tuple(r["commit"]) in keys:
            commit_idx[d] = keys.index(tuple(r["commit"]))
            q_commit[d] = r["q"][commit_idx[d]]
        cascade_idx[d] = r["cascade"]
        a = int(np.argmax(r["q"]))
        argmax_idx[d] = a
        argmax_in_short[d] = a in set(int(i) for i in r["short4"])
        better_exists[d] = bool(commit_idx[d] >= 0 and r["q"].max() > q_commit[d])
        tie[d] = tie_in_max(r["q"])
    has_commit = np.array([r["commit"] is not None for r in results])
    commit_in_roots = commit_idx >= 0
    cascade_eq = (cascade_idx == commit_idx) & commit_in_roots
    pos = s["pos_of"][order]
    assert (pos >= 0).all(), "a sampled decision is not a joined fitting row"
    rec = s["rec"]
    method = np.asarray(rec["method"])[pos]
    deep = np.asarray(rec["deep"], np.float64)[pos]
    diff = q_commit - deep
    searched = method == e44.SEARCHED
    joined = searched & np.isfinite(diff) & (np.abs(diff) <= TIE_TOL)
    fewer = counts < 2
    mism = np.flatnonzero(~cascade_eq & (counts > 0))
    n_dec = total
    summary: dict[str, Any] = {
        "experiment": "055 step 3.0 sibling Q-values", "created_at": created_at,
        "smoke": smoke, "decisions": n_dec, "jobs": jobs, "library": library,
        "versions": versions, "input_shas": shas,
        "eligible_by_round": s["eligible"], "pilot": pilot,
        "by_round": {str(k): int(np.count_nonzero(rounds == k)) for k in e44.TRAIN_ROUNDS},
        "roots": {"mean": float(counts.mean()), "min": int(counts.min()),
                  "max": int(counts.max()), "total": int(counts.sum())},
        "P6": {
            "cascade_equals_commit": int(cascade_eq.sum()),
            "cascade_equals_commit_share": float(cascade_eq.mean()),
            "cascade_share_required": MIN_CASCADE_SHARE,
            "cascade_share_ok": bool(cascade_eq.mean() >= MIN_CASCADE_SHARE),
            "mismatches": [
                {"decision": int(d), "cache_row": int(order[d]), "round": int(rounds[d]),
                 "cascade": results[d]["roots"][cascade_idx[d]].tolist(),
                 "commit": None if results[d]["commit"] is None
                 else list(results[d]["commit"])} for d in mism],
            "commit_none": int(np.count_nonzero(~has_commit)),
            "commit_not_in_roots": int(np.count_nonzero(has_commit & ~commit_in_roots)),
            "searched_decisions": int(searched.sum()),
            "value_join_ok": int(joined.sum()),
            "value_join_share_of_searched": float(joined.sum() / max(1, searched.sum())),
            "value_join_ok_all": bool(searched.sum() == joined.sum()),
            "value_join_max_abs_diff": float(np.nanmax(np.abs(diff[searched]))
                                             if searched.any() else float("nan")),
            "value_join_failures": [int(d) for d in np.flatnonzero(searched & ~joined)],
            "method_counts": {e44.METHODS[c][:24]: int(np.count_nonzero(method == c))
                              for c in e44.METHODS},
            "fewer_than_2_roots": int(fewer.sum()),
            "zero_roots": int(np.count_nonzero(counts == 0)),
            "argmax_differs_from_commit": int(np.count_nonzero(
                (argmax_idx != commit_idx) & (counts > 0))),
            "argmax_differs_share": float(np.count_nonzero(
                (argmax_idx != commit_idx) & (counts > 0)) / n_dec),
            "better_root_than_commit_share": float(better_exists.mean()),
            "argmax_outside_shortlist_share": float(np.count_nonzero(
                ~argmax_in_short & (counts > 0)) / n_dec),
            "exact_tie_in_max_share": float(tie.mean()),
        },
        "seconds_per_decision": {"mean": float(np.mean([r["seconds"] for r in results])),
                                 "max": float(np.max([r["seconds"] for r in results]))},
        "search_wall_seconds": round(search_wall, 1),
    }
    out.mkdir(parents=True, exist_ok=True)
    name = "siblings-smoke" if smoke else "siblings"
    path = out / f"{name}.npz"
    partial = path.with_name(path.stem + ".partial.npz")
    np.savez(
        partial, cache_row=order, round=rounds,
        piece=np.array([r["piece"] for r in results], np.int8),
        drought=np.array([r["drought"] for r in results], np.int32),
        lines=np.array([r["lines"] for r in results], np.int32),
        n_roots=counts, offsets=offsets, root=cat("roots", (3,)).astype(np.int16),
        child=cat("child", (native.WIDTH,)).astype(np.int32),
        lines_after=cat("after").astype(np.int16), cleared=cat("cleared").astype(np.int8),
        reward=cat("reward"), backup=cat("backup"), q=cat("q"),
        commit_idx=commit_idx, cascade_idx=cascade_idx, cascade_equals_commit=cascade_eq,
        commit_in_roots=commit_in_roots, q_commit=q_commit, deep044=deep, diff_vs_044=diff,
        method044=method, argmax_idx=argmax_idx, argmax_differs=(argmax_idx != commit_idx),
        argmax_in_shortlist=argmax_in_short, tie_in_max=tie,
        seconds=np.array([r["seconds"] for r in results]),
        unit=np.array("Tetrises at level 18; child drought = decision drought, last = piece"))
    partial.replace(path)
    summary["path"] = str(path)
    summary["sha256"] = sha_of(path)
    summary["seconds"] = round(time.monotonic() - started, 1)
    (out / f"{name}.json").write_text(json.dumps(summary, indent=2) + "\n")
    p6 = summary["P6"]
    print(f"wrote {path} sha {summary['sha256'][:16]}; cascade==commit "
          f"{p6['cascade_equals_commit']}/{n_dec}; value join {p6['value_join_ok']}/"
          f"{p6['searched_decisions']}; <2 roots {p6['fewer_than_2_roots']}", flush=True)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    s = commands.add_parser("siblings", help="the 30,000-decision sibling Q sample")
    s.add_argument("--jobs", type=int, required=True)
    s.add_argument("--limit", type=int, default=None, help=argparse.SUPPRESS)
    r = commands.add_parser("run", help="preconditions, the five fits and the gate")
    r.add_argument("--jobs", type=int, required=True)
    args = parser.parse_args(argv)
    if args.command == "siblings":
        siblings(args.jobs, args.limit)
        return 0
    from . import experiment055_fit
    return experiment055_fit.main_run(args.jobs)


if __name__ == "__main__":
    raise SystemExit(main())
