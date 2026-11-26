#!/usr/bin/env python3
"""Re-derive Experiment 055's agreement statistics and gate from ``votes.npz`` alone and
check them against ``result.json`` (predeclared.md section 10).

    python experiments/055-v2-features-and-loss/report.py [DIRECTORY]

DIRECTORY (default: this file's directory) must hold ``votes.npz`` and ``result.json``.
Only numpy and the standard library are used: nothing is imported from the experiment's
code. Exit status 0 when every number matches, 1 on any mismatch.

What is recomputed from the per-vote boards: every arm's primary (agrees with d3_18) and
secondary (agrees with the stored choice) match flags, the counts, the discordant pairs,
the exact McNemar p, the 95% paired bootstrap (10,000 resamples, ``default_rng(55)``
drawn pooled, rounds 3, 4, 5, then the 0-129 and 130-229 bands, in chunks of 1,000
resamples), the control reproduction (P4) and gate 1 and gate 3. Gate 2 (calibration) is
checked from the recorded risk biases and garbage gap, which need the 6,000 votes' boards
and the calibration round and so cannot be re-derived from ``votes.npz``.
"""

from __future__ import annotations

import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

ARMS = ("legacy_ctrl", "feat_v2_mse", "feat_v2_hlgauss", "feat_v2_rank", "legacy_scratch")
CONTROL, GATE_ARM = ARMS[0], "feat_v2_rank"
ROUNDS = (3, 4, 5)
BANDS = (("0-129", 0, 130), ("130-229", 130, 230))
RESAMPLES, SEED, CHUNK = 10_000, 55, 1000
P4 = {"pooled": 4901, "rounds": {"3": 1636, "4": 1662, "5": 1603}}
problems: list[str] = []


def check(name: str, got, want, tolerance: float = 0.0) -> None:
    if isinstance(got, float) or isinstance(want, float):
        ok = (got is not None and want is not None
              and math.isclose(got, want, rel_tol=tolerance, abs_tol=tolerance))
    else:
        ok = got == want
    if not ok:
        problems.append(f"{name}: recomputed {got!r}, result.json {want!r}")


def mcnemar_exact(b: int, c: int) -> float:
    n, k = b + c, min(b, c)
    if n == 0:
        return 1.0
    tail = Fraction(sum(math.comb(n, i) for i in range(k + 1)), 2 ** n)
    return float(min(Fraction(1), 2 * tail))


def bootstrap(control: np.ndarray, arm: np.ndarray, rng: np.random.Generator) -> list[float]:
    diff = arm.astype(np.int8) - control.astype(np.int8)
    n = len(diff)
    means = np.empty(RESAMPLES)
    for start in range(0, RESAMPLES, CHUNK):
        size = min(CHUNK, RESAMPLES - start)
        means[start:start + size] = 100 * diff[rng.integers(0, n, (size, n))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return [float(low), float(high)]


def paired(control: np.ndarray, arm: np.ndarray, rng: np.random.Generator) -> dict:
    only_arm = int(np.count_nonzero(arm & ~control))
    only_control = int(np.count_nonzero(control & ~arm))
    return {"votes": int(len(control)), "control_matching": int(control.sum()),
            "arm_matching": int(arm.sum()), "arm_only": only_arm, "control_only": only_control,
            "gain_matches": int(arm.sum()) - int(control.sum()),
            "mcnemar_exact_p": mcnemar_exact(only_arm, only_control),
            "bootstrap_95_points": bootstrap(control, arm, rng)}


def compare(control: np.ndarray, arm: np.ndarray, rounds: np.ndarray,
            lines: np.ndarray) -> dict:
    rng = np.random.default_rng(SEED)
    out = {"pooled": paired(control, arm, rng), "by_round": {}, "by_band": {}}
    for r in ROUNDS:
        keep = rounds == r
        out["by_round"][str(r)] = paired(control[keep], arm[keep], rng)
    for name, lo, hi in BANDS:
        keep = (lines >= lo) & (lines < hi)
        out["by_band"][name] = paired(control[keep], arm[keep], rng)
    return out


def matches(cols, lines, want_cols, want_lines) -> np.ndarray:
    return (lines >= 0) & (lines == want_lines) & (cols == want_cols).all(axis=1)


def check_paired(prefix: str, got: dict, want: dict) -> None:
    for key in ("votes", "control_matching", "arm_matching", "arm_only", "control_only",
                "gain_matches"):
        check(f"{prefix}.{key}", got[key], want[key])
    check(f"{prefix}.mcnemar_exact_p", got["mcnemar_exact_p"], want["mcnemar_exact_p"], 1e-12)
    for i in (0, 1):
        check(f"{prefix}.bootstrap_95_points[{i}]", got["bootstrap_95_points"][i],
              want["bootstrap_95_points"][i], 1e-9)


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent
    result = json.loads((root / "result.json").read_text())
    import hashlib
    want_sha = result["votes_file"]["sha256"]
    got_sha = hashlib.sha256((root / "votes.npz").read_bytes()).hexdigest()
    check("votes.npz sha256", got_sha, want_sha)
    votes = np.load(root / "votes.npz")
    rounds, lines = votes["round"], votes["parent_lines"]
    n = len(rounds)
    check("votes total", n, 6000)
    for r in ROUNDS:
        check(f"votes in round {r}", int((rounds == r).sum()), 2000)
    if problems:
        for line in problems:
            print("  " + line, file=sys.stderr)
        return 1
    check("votes", n, result["preconditions"]["P3"]["votes"])
    flags = {}
    for arm in ARMS:
        cols, ln = votes[f"{arm}_cols"], votes[f"{arm}_lines"]
        primary = matches(cols, ln, votes["deep_cols"], votes["deep_lines"])
        secondary = matches(cols, ln, votes["stored_cols"], votes["stored_lines"])
        if not np.array_equal(primary, votes[f"{arm}_primary"]):
            problems.append(f"{arm}: stored primary flags differ from the boards")
        if not np.array_equal(secondary, votes[f"{arm}_secondary"]):
            problems.append(f"{arm}: stored secondary flags differ from the boards")
        flags[arm] = {"primary": primary, "secondary": secondary}
        check(f"{arm}.agreement.primary", int(primary.sum()), result["agreement"][arm]["primary"])
        check(f"{arm}.agreement.secondary", int(secondary.sum()),
              result["agreement"][arm]["secondary"])

    # P4: the control reproduces 044
    pooled = int(flags[CONTROL]["primary"].sum())
    per = {str(r): int(flags[CONTROL]["primary"][rounds == r].sum()) for r in ROUNDS}
    check("P4.pooled", pooled, P4["pooled"])
    check("P4.rounds", per, P4["rounds"])
    check("P4.recorded_passed", result["preconditions"]["P4"]["passed"], True)

    stats = {}
    for kind in ("primary", "secondary"):
        stats[kind] = {}
        for arm in ARMS[1:]:
            found = compare(flags[CONTROL][kind], flags[arm][kind], rounds, lines)
            stats[kind][arm] = found
            want = result["stats"][kind][arm]
            check_paired(f"{kind}.{arm}.pooled", found["pooled"], want["pooled"])
            for r in ROUNDS:
                check_paired(f"{kind}.{arm}.round{r}", found["by_round"][str(r)],
                             want["by_round"][str(r)])
            for name, _, _ in BANDS:
                check_paired(f"{kind}.{arm}.band{name}", found["by_band"][name],
                             want["by_band"][name])

    s = stats["primary"][GATE_ARM]
    p = s["pooled"]
    margin = 100 * (p["arm_matching"] - p["control_matching"]) >= 2 * p["votes"]
    g1 = (margin and p["mcnemar_exact_p"] < 1e-6
          and all(v["gain_matches"] > 0 for v in s["by_round"].values())
          and len(s["by_round"]) == 3)
    g3 = all(v["gain_matches"] > 0 for v in s["by_band"].values()) and len(s["by_band"]) == 2
    calibration = result["calibration"]
    bias_arm = calibration[GATE_ARM]["risk_bias"]
    bias_control = calibration[CONTROL]["risk_bias"]
    gap = calibration[GATE_ARM]["garbage_gap"]
    g2 = abs(bias_arm) <= 0.5 * abs(bias_control) and gap >= -3.0
    gate = result["gate"]
    check("gate1", g1, gate["gate1_agreement"]["passed"])
    check("gate2", g2, gate["gate2_calibration"]["passed"])
    check("gate3", g3, gate["gate3_bands"]["passed"])
    check("gate.passed", bool(g1 and g2 and g3), gate["passed"])
    check("verdict", "pass" if g1 and g2 and g3 else "fail", result["verdict"])

    print(f"{GATE_ARM} vs {CONTROL}: {p['arm_matching']} vs {p['control_matching']} of {p['votes']} "
          f"({p['gain_matches']:+d}), discordant {p['arm_only']}/{p['control_only']}, "
          f"McNemar p {p['mcnemar_exact_p']:.3g}, 95% {p['bootstrap_95_points']}")
    print(f"gate 1 {g1}, gate 2 {g2}, gate 3 {g3}: {'pass' if g1 and g2 and g3 else 'fail'}")
    if problems:
        print(f"{len(problems)} MISMATCHES", file=sys.stderr)
        for line in problems:
            print("  " + line, file=sys.stderr)
        return 1
    print("every recomputed number matches result.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
