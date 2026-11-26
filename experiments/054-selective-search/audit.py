"""Recompute the report's gate and group counts, deltas and costs from raw records."""

from __future__ import annotations

import argparse
import gzip
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from numpy.testing import assert_allclose

from freelook import RUN, experiment040, jsonl, sample, sources30


def audit(path: Path, report_path: Path, replay_workers: int) -> None:
    raw = jsonl(gzip.decompress((path / "decisions.jsonl.gz").read_bytes()))
    metadata = json.loads((path / "metadata.json").read_text())
    report = json.loads(report_path.read_text())
    if replay_workers:
        games = {
            20: [e | e["result"] for e in experiment040.stored().values()],
            30: sources30(),
        }
        with Pool(replay_workers) as pool:
            jobs, info = sample(pool, games)
        assert {str(k): v for k, v in info.items()} == metadata["fidelity"]
        actual = [(r["hz"], r["seed"], r["sample_key"], r["spawn"], r["prefix"]) for r in raw]
        assert actual == [(hz, seed, k, row.tolist(), prefix.hex())
                          for hz, seed, k, row, prefix in jobs]

    for hz in (20, 30):
        data = [r for r in raw if r["hz"] == hz]
        result = report["formats"][str(hz)]
        assert len(data) == result["standing_choice_and_prefix_matches"] == 750
        assert result["replayed_games"] == len(metadata["fidelity"][str(hz)]["verified_replays"])
        lines = np.array([r["spawn"][18] for r in data])
        drought = np.array([r["spawn"][16] for r in data])
        heights = np.array([next((22 - bit for bit in range(2, 22)
                                  if any(c & (1 << bit) for c in r["spawn"][:10])), 0)
                            for r in data])
        danger = (heights >= 10) | (drought >= 8)
        ranked = [sorted((p[4] for p in r["roots"]), reverse=True) for r in data]
        gap = np.array([(values[0] - values[1]) / 22800 if len(values) > 1 else np.inf
                        for values in ranked])
        clear = (gap > 1.0) & ~danger
        buckets = np.digitize(gap, [0.25, 0.5, 1.0, 2.0])
        bands = np.digitize(lines, [230, 330])

        names = list(data[0]["picks"])
        picks = np.array([[r["picks"][arm] for arm in names] for r in data])
        control = np.array([[r["roots"][j][8] for j in order] for r, order in zip(data, picks)])
        flips = picks != picks[:, :1]
        gains = control - control[:, :1]
        stages = ["first", "standing_b2", "standing_d3", "extra_b2", "wide_d3", "selective_d4"]
        source = metadata["fidelity"][str(hz)]["verified_replays"]
        seed_index = {g["seed"]: i for i, g in enumerate(source)}
        indicator = np.eye(len(source))[[seed_index[r["seed"]] for r in data]]
        draws = np.random.default_rng(54).multinomial(
            len(source), [1 / len(source)] * len(source), 10_000)
        units = ["value_calls", "thread_ns"]
        cost = np.array([[[r["cost"][stage][unit] for unit in units] for stage in stages]
                         for r in data])
        arm_cost = np.stack([cost[:, indices].sum(axis=1) for indices in
                             ([0, 1, 2], [0, 1, 3], [0, 1, 3, 4], [0, 1, 3, 5])], axis=1)

        def check_cell(mask, cell):
            assert cell["n"] == mask.sum()
            if not cell["n"]:
                return
            assert cell["critical"] == (~clear & mask).sum()
            # Form cluster totals in a matrix, independently of report.py's bincounts.
            count_and_deltas = np.column_stack((np.ones(mask.sum()), gains[mask, 1:]))
            bootstrap = draws @ (indicator[mask].T @ count_and_deltas)
            nonempty = bootstrap[bootstrap[:, 0] > 0]
            intervals = np.percentile(nonempty[:, 1:] / nonempty[:, :1], [2.5, 97.5], axis=0)
            for i, arm in enumerate(names):
                for j, unit in enumerate(units):
                    assert_allclose(cell["mean_search_cost"][arm][unit], arm_cost[mask, i, j].mean())
                if i:
                    assert cell["choices"][arm]["flips"] == flips[mask, i].sum()
                    assert_allclose(cell["choices"][arm]["mean_gain_pts"], gains[mask, i].mean(),
                                    rtol=1e-10, atol=1e-10)
                    assert_allclose(cell["choices"][arm]["ci95_gain_pts"], intervals[:, i - 1],
                                    rtol=1e-10, atol=1e-10)

        labels = ("18–28", "29–38", "39+")
        for i, label in enumerate(labels):
            in_band = bands == i
            part = result["breakdown"][label]
            check_cell(in_band, part["all"])
            for name, cell in part["subbands"].items():
                lo, _, hi = name.partition("–")
                sel = lines >= int(lo.rstrip("+"))
                if hi:
                    sel &= lines <= int(hi)
                check_cell(in_band & sel, cell)
            check_cell(in_band & danger, part["danger"]["danger"])
            check_cell(in_band & ~danger, part["danger"]["safe"])
            for j, bucket in enumerate(("0–0.25", "0.25–0.5", "0.5–1", "1–2", "2+")):
                mask = in_band & (buckets == j)
                check_cell(mask, part["margins"][bucket])
                check_cell(mask & danger, part["margin_by_danger"][bucket]["danger"])
                check_cell(mask & ~danger, part["margin_by_danger"][bucket]["safe"])

        gate = result["gate"]
        weights = np.array([result["population"][labels[i]] / 250 for i in bands])
        deep3_calls = np.array([r["root_calls"]["standing_d3"] for r in data])
        removed = clear & (deep3_calls > 0)
        assert gate["active_samples"] == (bands > 0).sum()
        assert gate["clear_skips"] == removed.sum()
        saved = weights[removed] @ deep3_calls[removed] / (weights @ deep3_calls)
        assert_allclose(gate["saved_backup3_share"], saved)
        deep3_leaves = cost[:, 2, 0]
        assert_allclose(gate["saved_value_call_share_before_overhead"],
                        (weights[removed] @ deep3_leaves[removed]) / (weights @ deep3_leaves))
        removed_values = np.array([(r["roots"][r["picks"]["standing"]][5],
                                    r["roots"][r["picks"]["backup2"]][9])
                                   for r, included in zip(data, removed) if included])
        retention_ok = True
        if len(removed_values):
            w = weights[removed]
            loss = w @ (removed_values[:, 0] - removed_values[:, 1])
            reference = w @ np.abs(removed_values[:, 0])
            assert_allclose(gate["weighted_retention_loss_pts"], loss)
            assert_allclose(gate["weighted_retention_reference_pts"], reference)
            if reference:
                retention_ok = (1 - loss / reference) >= 0.99
                assert_allclose(gate["retention"], 1 - loss / reference)
            else:
                retention_ok = loss <= 0

        target = (bands == (1 if hz == 20 else 2)) & ~clear
        check_cell(target, gate["target_critical"])
        split = 280 if hz == 20 else 380
        parts = gate["target_critical_subbands"]
        check_cell(target & (lines < split), next(iter(parts.values())))
        check_cell(target & (lines >= split), list(parts.values())[1])
        for i, arm in enumerate(names[2:], 2):
            checks = gate["arms"][arm]["checks"]
            assert checks["retention"] == retention_ok
            assert checks["save_calls"] == (saved >= 0.40)
            if np.any(target):
                rate = flips[target, i].mean()
                assert_allclose(gate["arms"][arm]["critical_flip_rate"], rate)
                assert checks["critical_flips"] == (rate >= 0.10)
            assert checks["positive_in_each_target_subband"] == all(
                m.any() and gains[m, i].mean() > 0
                for m in (target & (lines < split), target & (lines >= split)))
            active = bands > 0
            common = arm_cost[:, 1]
            rerank = np.where(target[:, None], cost[:, i + 2], cost[:, 2])
            replacement = common + rerank * (~clear[:, None])
            for j, unit in enumerate(units):
                standing_total = weights[active] @ arm_cost[active, 0, j]
                replacement_total = weights[active] @ replacement[active, j]
                expected = gate["arms"][arm]["weighted_cost"][unit]
                assert_allclose(
                    [expected["standing"], expected["candidate"], expected["ratio"]],
                    [standing_total, replacement_total, replacement_total / standing_total])
                flag = "within_leaf_calls" if j == 0 else "within_search_time"
                assert checks[flag] == (replacement_total <= standing_total)
            assert gate["arms"][arm]["passes"] == all(checks.values())

    expected = "probe" if any(fmt["gate"]["passing_arm"] for fmt in report["formats"].values()) else "closed unrun"
    assert report["verdict"] == expected
    print("Audited all 1,500 raw decisions against group metrics and gate arithmetic.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, default=RUN)
    parser.add_argument("--result", type=Path, default=RUN / "result.json")
    parser.add_argument("--replay-jobs", type=int, default=0)
    args = parser.parse_args()
    RUN.mkdir(parents=True, exist_ok=True)
    audit(args.records, args.result, args.replay_jobs)
