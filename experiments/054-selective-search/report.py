"""Validate the native decision records and summarize the predeclared gate."""

from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import mean

import numpy as np

from freelook import BANDS, RUN, SAMPLE_SIZE, SELECTORS, band, jsonl, sha

MARGINS = ((0.25, "0–0.25"), (0.5, "0.25–0.5"), (1.0, "0.5–1"),
           (2.0, "1–2"), (float("inf"), "2+"))
RERANKERS = ("wide_d3", "selective_d4")
ALTERNATIVES = SELECTORS[1:]
TARGET = {"20": BANDS[1], "30": BANDS[2]}


def subbands(hz: str, label: str) -> tuple[tuple[int, int, str], ...]:
    if label == BANDS[0]:
        return (0, 130, "0–129"), (130, 230, "130–229")
    if label == BANDS[1]:
        return (230, 280, "230–279"), (280, 330, "280–329")
    split = 335 if hz == "20" else 380
    return (330, split, f"330–{split - 1}"), (split, 1 << 30, f"{split}+")


def validated_rows(directory: Path) -> tuple[list[dict], dict]:
    metadata = json.loads((directory / "metadata.json").read_text())
    raw = gzip.decompress((directory / "decisions.jsonl.gz").read_bytes())
    if sha(raw) != metadata["decision_rows_sha256"]:
        raise ValueError("decision row digest changed")
    rows = jsonl(raw)
    counts = Counter()
    source = {hz: {r["seed"]: i for i, r in enumerate(m["verified_replays"])}
              for hz, m in metadata["fidelity"].items()}
    last = {}
    for r in rows:
        hz = str(r["hz"])
        spawn = r["spawn"]
        label = band(spawn[17])
        key = (hz, label)
        counts[key] += 1
        expected_hash = sha(f"054B/{hz}/{r['seed']}/{spawn[19]}".encode("ascii"))
        sort_key = expected_hash, source[hz][r["seed"]], spawn[20]
        if r["sample_key"] != expected_hash or (key in last and sort_key <= last[key]):
            raise ValueError(f"sample order mismatch: {r['seed']} {spawn[19]}")
        last[key] = sort_key
        settings = metadata["formats"][hz]["settings"]
        roots = r["roots"]
        n = len(roots)
        if (n != spawn[22] or n == 0 or len(bytes.fromhex(r["prefix"])) != spawn[21]
                or not 1 <= spawn[21] <= 18
                or len({tuple(p[:3]) for p in roots}) != n
                or sorted((p[3] for p in roots), reverse=True) != [p[3] for p in roots]):
            raise ValueError(f"invalid root set: {r['seed']} {spawn[19]}")

        ranked = sorted(range(n), key=lambda i: -roots[i][4])
        native_ranked = sorted(range(min(settings["deep2_k"], n)), key=lambda i: -roots[i][4])
        lo, hi, count, _, _ = settings["deep3"]
        base_count = min(count, len(native_ranked)) if lo <= spawn[17] <= hi and n > 1 else 0
        full = {"standing_d3": native_ranked[:base_count],
                "wide_d3": ranked[:6] if n > 1 else [],
                "selective_d4": ranked[:2] if n > 1 else []}
        seen_picks = {"backup2": ranked[0]}
        for i, (field, expected_order) in enumerate(full.items(), 5):
            if (len(expected_order) != r["root_calls"][field]
                    or {j for j, p in enumerate(roots) if p[i] is not None} != set(expected_order)):
                raise ValueError(f"wrong candidate shortlist in {field}")
            pick = max(expected_order, key=lambda j: roots[j][i]) if expected_order else (
                native_ranked[0] if field == "standing_d3" else ranked[0])
            seen_picks["standing" if field == "standing_d3" else field] = pick
        if seen_picks != r["picks"] or {j for j, p in enumerate(roots) if p[8] is not None} != set(
            seen_picks.values()
        ):
            raise ValueError("top pick or control coverage differs from raw root scores")
        skip = {j for j, p in enumerate(roots) if p[9] is not None}
        if skip != ({ranked[0]} if base_count else set()):
            raise ValueError("wrong retention score coverage")

        cost = r["cost"]
        standing_leaves = sum(cost[stage]["value_calls"]
                              for stage in ("first", "standing_b2", "standing_d3"))
        if standing_leaves != cost["native_standing"]["value_calls"]:
            raise ValueError("standing reconstruction's leaf calls differ from native search")

        gap = (roots[ranked[0]][4] - roots[ranked[1]][4]) / 22_800 if n > 1 else float("inf")
        # Visible engine row 0 is bit 2. The lowest occupied bit is the tallest cell.
        height = 23 - min(((col & -col).bit_length() for col in spawn[:10] if col), default=23)
        danger = height >= 10 or spawn[16] >= 8
        base = seen_picks["standing"]
        r.update({
            "format": hz, "band": label, "lines": spawn[18],
            "margin": next((name for ceiling, name in MARGINS if gap < ceiling), "2+"),
            "danger": danger, "clear": gap > 1 and not danger,
            "gain": {k: roots[seen_picks[k]][8] - roots[base][8] for k in ALTERNATIVES},
            "flip": {k: seen_picks[k] != base for k in ALTERNATIVES},
            "standing_value": roots[base][5], "skip_value": roots[ranked[0]][9],
        })
    for hz in TARGET:
        for label in BANDS:
            if counts[(hz, label)] != SAMPLE_SIZE:
                raise ValueError(f"wrong sample size for {hz} Hz {label}")
    if len(rows) != SAMPLE_SIZE * len(TARGET) * len(BANDS):
        raise ValueError("unexpected sample rows")
    return rows, metadata


class Summary:
    def __init__(self, games: list[dict]):
        self.seeds = {r["seed"]: j for j, r in enumerate(games)}
        n = len(games)
        # Each bootstrap resamples entire source games, including those without a sampled
        # decision in the given cell. Reuse the draws for all comparisons of the format.
        self.draws = np.random.default_rng(54).multinomial(n, np.full(n, 1 / n), size=10_000)

    def metrics(self, rows: list[dict]) -> dict:
        if not rows:
            return {"n": 0}
        n = len(rows)
        seeds = [self.seeds[r["seed"]] for r in rows]
        cluster_sizes = np.bincount(seeds, minlength=len(self.seeds))
        sampled_n = self.draws @ cluster_sizes
        paired = {}
        for arm in ALTERNATIVES:
            deltas = [r["gain"][arm] for r in rows]
            sums = np.bincount(seeds, weights=deltas, minlength=len(self.seeds))
            sampled = (self.draws @ sums)[sampled_n > 0] / sampled_n[sampled_n > 0]
            paired[arm] = {"flips": sum(r["flip"][arm] for r in rows),
                           "mean_gain_pts": mean(deltas),
                           "ci95_gain_pts": np.percentile(sampled, [2.5, 97.5]).tolist()}
        stages = {
            "standing": ("first", "standing_b2", "standing_d3"),
            "backup2": ("first", "standing_b2", "extra_b2"),
            **{k: ("first", "standing_b2", "extra_b2", k) for k in RERANKERS},
        }
        costs = {
            arm: {key: mean(sum(r["cost"][stage][key] for stage in group) for r in rows)
                  for key in ("value_calls", "thread_ns")}
            for arm, group in stages.items()
        }
        return {"n": n, "critical": sum(not r["clear"] for r in rows), "choices": paired,
                "mean_search_cost": costs,
                "mean_extra_backup2_calls": mean(r["cost"]["extra_b2"]["value_calls"] for r in rows)}


def qualify(rows: list[dict], hz: str, population: dict[str, int], summary: Summary) -> dict:
    active = [r for r in rows if r["band"] != BANDS[0]]
    clear = [r for r in active if r["clear"] and r["root_calls"]["standing_d3"]]
    target = [r for r in rows if r["band"] == TARGET[hz] and not r["clear"]]

    def weighted(r: dict) -> float:
        return population[r["band"]] / SAMPLE_SIZE

    def total(group: list[dict], get) -> float:
        return sum(weighted(r) * get(r) for r in group)

    lost = total(clear, lambda r: r["standing_value"] - r["skip_value"])
    norm = total(clear, lambda r: abs(r["standing_value"]))
    retention = (1 - lost / norm) if norm else None
    base_calls = total(active, lambda r: r["root_calls"]["standing_d3"])
    calls_saved = total(clear, lambda r: r["root_calls"]["standing_d3"])
    base_leaves = total(active, lambda r: r["cost"]["standing_d3"]["value_calls"])
    leaves_saved = total(clear, lambda r: r["cost"]["standing_d3"]["value_calls"])
    retention_ok = retention >= 0.99 if retention is not None else lost <= 0
    save_ok = base_calls > 0 and calls_saved / base_calls >= 0.40

    target_metrics = summary.metrics(target)
    parts = {name: summary.metrics([r for r in target if lo <= r["lines"] < hi])
             for lo, hi, name in subbands(hz, TARGET[hz])}
    options = {}
    for arm in RERANKERS:
        costs = {}
        for key in ("value_calls", "thread_ns"):
            def standing(r):
                return sum(r["cost"][stage][key] for stage in ("first", "standing_b2", "standing_d3"))

            def candidate(r):
                common = sum(r["cost"][stage][key] for stage in ("first", "standing_b2", "extra_b2"))
                if r["clear"]:
                    return common
                rerank = arm if r["band"] == TARGET[hz] else "standing_d3"
                return common + r["cost"][rerank][key]

            base, replacement = total(active, standing), total(active, candidate)
            costs[key] = {"standing": base, "candidate": replacement, "ratio": replacement / base}
        flip_rate = target_metrics["choices"][arm]["flips"] / len(target) if target else None
        checks = {
            "retention": retention_ok,
            "save_calls": save_ok,
            "critical_flips": flip_rate is not None and flip_rate >= 0.10,
            "positive_in_each_target_subband": all(
                part["n"] > 0 and part["choices"][arm]["mean_gain_pts"] > 0
                for part in parts.values()),
            "within_leaf_calls": costs["value_calls"]["ratio"] <= 1,
            "within_search_time": costs["thread_ns"]["ratio"] <= 1,
        }
        options[arm] = {"critical_flip_rate": flip_rate, "weighted_cost": costs,
                        "checks": checks, "passes": all(checks.values())}
    passing = [k for k in RERANKERS if options[k]["passes"]]
    chosen = max(passing, key=lambda k: target_metrics["choices"][k]["mean_gain_pts"]) if passing else None
    return {"active_samples": len(active), "clear_skips": len(clear), "retention": retention,
            "weighted_retention_loss_pts": lost, "weighted_retention_reference_pts": norm,
            "saved_backup3_share": calls_saved / base_calls if base_calls else None,
            "saved_value_call_share_before_overhead": leaves_saved / base_leaves if base_leaves else None,
            "target_band": TARGET[hz], "target_critical": target_metrics,
            "target_critical_subbands": parts, "arms": options, "passing_arm": chosen}


def report(path: Path) -> dict:
    rows, meta = validated_rows(path)
    results = {}
    for hz in TARGET:
        source = meta["fidelity"][hz]
        format_rows = [r for r in rows if r["format"] == hz]
        summary = Summary(source["verified_replays"])
        groups = {}
        for label in BANDS:
            selected = [r for r in format_rows if r["band"] == label]
            margins = {name: [r for r in selected if r["margin"] == name] for _, name in MARGINS}
            levels = {name: [r for r in selected if lo <= r["lines"] < hi]
                      for lo, hi, name in subbands(hz, label)}
            groups[label] = {
                "all": summary.metrics(selected),
                "subbands": {k: summary.metrics(group) for k, group in levels.items()},
                "danger": {k: summary.metrics([r for r in selected if r["danger"] == d])
                           for k, d in (("safe", False), ("danger", True))},
                "margins": {k: summary.metrics(group) for k, group in margins.items()},
                "margin_by_danger": {k: {
                    name: summary.metrics([r for r in group if r["danger"] == d])
                    for name, d in (("safe", False), ("danger", True))}
                    for k, group in margins.items()},
            }
        results[hz] = {"replayed_games": len(source["verified_replays"]),
                       "zero_root_spawns": sum(r["zero_root_spawns"] for r in source["verified_replays"]),
                       "standing_choice_and_prefix_matches": len(format_rows),
                       "population": source["population"], "breakdown": groups,
                       "gate": qualify(format_rows, hz, source["population"], summary)}
    return {"predeclaration": meta["predeclaration"], "fallgorithm": meta["fallgorithm"],
            "block_stack": meta["block_stack"], "decision_rows_sha256": meta["decision_rows_sha256"],
            "formats": results,
            "verdict": "probe" if any(r["gate"]["passing_arm"] for r in results.values()) else "closed unrun"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, default=RUN)
    parser.add_argument("--out", type=Path, default=RUN / "result.json")
    args = parser.parse_args()
    result = report(args.records)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
