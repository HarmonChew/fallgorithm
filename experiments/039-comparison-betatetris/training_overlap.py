"""How many of the 7,744 candidate start states (037's rule minus the register's
confirmation set, free_states.json) were in the training games of the networks the record
agents play with. No game is played. Run from the repo root:

    PYTHONPATH=src .venv/bin/python experiments/039-comparison-betatetris/training_overlap.py

Lineage (each sweep's ``sweepK.json`` "from" field; each fit is warm-started from the one
before, so a network has seen every fit's training games back to 020's round 0):

* v36 early  036/stage2 sweep 2 <- stage2 sweep 1 <- 032 sweep 9 <- 032 sweeps 1-8 <- v15
* v36 mid    036/stage3 sweep 1 <- 036/stage1 sweep 7 <- sweeps 1-6 <- 034 sweep 10 <- 1-9
             <- 033 sweep 6 <- 1-5 <- 030 sweep 8 <- 1-7 <- v15
* late (both) 031 sweep 5 <- 1-4 <- 029/t2 sweep 8 <- 1-7 <- v15
* v39r       v15 (023 sweep 15, register/frozen/v15.json), 030 sweep 8, 031 sweep 5
* v15        023 sweep 15 <- 023 sweeps 1-14 <- 020's value_round0.bin

Fit data per sweep K (``training_parts`` / ``_training_parts`` in experiment029-036): round 0
without its first CHECK_SEEDS seeds, plus own rounds max(1, K-3) .. K-1; so the chain up to
sweep N has fitted round 0 (minus check seeds) and rounds 1 .. N-1. 023's sweeps fit 020's
round 0 games 0-17,999 (``base_train``) and its own play rounds (each sweep record's
``play_rounds``, or for sweeps 1-11 its play board counts). 020's value_round0 fit round 0
games 0-17,999 (fit_round0.json ``train_games``; the last 10% were its check). Seeds are counted by start state
(``experiment020._identity``).
"""
import json
import sys
from pathlib import Path

import numpy as np

from block_stack_ai import experiment020 as e20, experiment029 as e29, experiment030 as e30
from block_stack_ai import experiment031 as e31, experiment032 as e32, experiment033 as e33
from block_stack_ai import experiment025 as e25, experiment034 as e34, experiment036 as e36
from block_stack_ai import register, runner

ROOT = runner.PROJECT_ROOT
OUT = ROOT / "experiments" / "039-comparison-betatetris"
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))  # noqa: E731
identity = [e20._identity(s) for s in range(1 << 16)]


def states(seeds):
    return {identity[s] for s in seeds}


def npz_seeds(path, drop=()):
    with np.load(ROOT / path) as d:
        return set(np.unique(d["seed"]).tolist()) - set(drop)


# ---------------------------------------------------------------- source lists
sources, boarded, check_only = {}, {}, {}

# 020's round 0 (015's agent): value_round0.bin and 023's base_train both fit games 0-17,999
r0 = load("runs/020-data/round0/data.json")["games"]
fit020 = load("experiments/020-value-net/fit_round0.json")["data"]
assert fit020["directory"] == "runs/020-data/round0" and fit020["train_games"] == 18000
assert [g["seed"] for g in r0] == load("experiments/020-value-net/seeds.json")["train_seeds"]["0"]
sources["020 round 0 games 0-17,999 (020 seeds.json train_seeds['0'][:18000])"] = \
    [g["seed"] for g in r0[:18000]]
check_only["020 round 0 games 18,000-19,999 (fit check / 023 base_check)"] = \
    [g["seed"] for g in r0[18000:]]
with np.load(ROOT / "runs/020-data/round0/boards.npz") as d:
    boarded[next(iter(sources))] = {r0[i]["seed"] for i in np.unique(d["game"]).tolist()
                                    if i < 18000}
with np.load(ROOT / "runs/023-data/base_train.npz") as d:
    assert {r0[i]["seed"] for i in np.unique(d["game"]).tolist()} <= \
        set(sources[next(iter(sources))])

# 023's play rounds fitted by sweeps 1-15 (sweep records' play_rounds)
seeds023 = load("experiments/023-self-taught-value/seeds.json")["play_seeds"]
# sweeps 1-11 record their play rounds only as board counts ("boards"["play"]); each count
# is matched to the one stored play round of that size
sizes = {}
for path in (ROOT / "runs/023-data").glob("play*/boards.npz"):
    with np.load(path) as d:
        sizes.setdefault(len(d["game"]), []).append(int(path.parent.name[4:]))
rounds023 = set()
for k in range(1, 16):
    record = load(f"experiments/023-self-taught-value/sweep{k}.json")
    found = [sizes[n] for n in record["boards"].get("play", [])]
    assert all(len(f) == 1 for f in found), k
    found = [f[0] for f in found]
    if "play_rounds" in record:
        assert found == [int(r[4:]) for r in record["play_rounds"]], k
    rounds023 |= set(found)
rounds023 = sorted(rounds023)
assert rounds023 == list(range(1, 15))
for r in rounds023:
    sources[f"023 play round {r} (023 seeds.json play_seeds['{r}'])"] = seeds023[str(r)]
    games = load(f"runs/023-data/play{r}/data.json")["games"]
    assert [g["seed"] for g in games] == seeds023[str(r)]
    with np.load(ROOT / f"runs/023-data/play{r}/boards.npz") as d:
        boarded[f"023 play round {r} (023 seeds.json play_seeds['{r}'])"] = \
            {games[i]["seed"] for i in np.unique(d["game"]).tolist()}


def chain(name, round_seeds, check, last, npz):
    """Round 0 minus its first ``check`` seeds and rounds 1..last-1; ``boarded``: those
    seeds with at least one board in the stored round file (a game can leave no board in
    the network's band, e.g. a death before it)."""
    zero = round_seeds(0)
    key = f"{name} round 0 minus first {check} check seeds"
    sources[key], boarded[key] = zero[check:], npz_seeds(npz(0), zero[:check])
    check_only[f"{name} round 0 check seeds"] = zero[:check]
    for k in range(1, last):
        sources[f"{name} round {k}"] = round_seeds(k)
        boarded[f"{name} round {k}"] = npz_seeds(npz(k))
    for k in [key] + [f"{name} round {k}" for k in range(1, last)]:
        assert boarded[k] <= set(sources[k]), k


chain("029/t2 (to sweep 8)", e29.round_seeds, e29.CHECK_SEEDS, 8,
      lambda k: "runs/029-data/round0.npz" if k == 0 else f"runs/029-data/t2/round{k}.npz")
chain("030 (to sweep 8)", e30.round_seeds, e30.CHECK_SEEDS, 8, lambda k: f"runs/030-data/round{k}.npz")
chain("031 (to sweep 5)", e31.round_seeds, e31.CHECK_SEEDS, 5, lambda k: f"runs/031-data/round{k}.npz")
chain("032 (to sweep 9)", e32.round_seeds, e32.CHECK_SEEDS, 9, lambda k: f"runs/032-data/round{k}.npz")
chain("033 (to sweep 6)", e33.round_seeds, e33.CHECK_SEEDS, 6, lambda k: f"runs/033-data/round{k}.npz")
chain("034 (to sweep 10)", e34.round_seeds, e34.CHECK_SEEDS, 10, lambda k: f"runs/034-data/round{k}.npz")
for stage, last in ((1, 7), (2, 2), (3, 1)):
    chain(f"036 stage {stage} (to sweep {last})", lambda k, s=stage: e36.round_seeds(s, k),
          e36.CHECK_SEEDS, last, lambda k, s=stage: f"runs/036-data/stage{s}/round{k}.npz")

# the warm-start chains, checked against the sweep records
for path, want in (("experiments/036-20hz-full-reteach/stage2/sweep1.json",
                     "experiments/032-v18-search-taught/value_sweep9.bin"),
                   ("experiments/036-20hz-full-reteach/stage3/sweep1.json",
                     "experiments/036-20hz-full-reteach/stage1/value_sweep7.bin"),
                   ("experiments/036-20hz-full-reteach/stage1/sweep1.json",
                     "experiments/034-v29-20hz-true-handover/value_sweep10.bin"),
                   ("experiments/034-v29-20hz-true-handover/sweep1.json",
                     "experiments/033-v29-20hz/value_sweep6.bin"),
                   ("experiments/033-v29-20hz/sweep1.json",
                     "experiments/030-v29-search-taught/value_sweep8.bin"),
                   ("experiments/030-v29-search-taught/sweep1.json",
                     "experiments/023-self-taught-value/value_sweep15.bin"),
                   ("experiments/032-v18-search-taught/sweep1.json",
                     "experiments/023-self-taught-value/value_sweep15.bin"),
                   ("experiments/031-v39-retuned-cap/sweep1.json",
                     "experiments/029-v39-search-taught/t2/value_sweep8.bin"),
                   ("experiments/029-v39-search-taught/t2/sweep1.json",
                     "experiments/023-self-taught-value/value_sweep15.bin"),
                   ("experiments/023-self-taught-value/sweep1.json",
                     "experiments/020-value-net/value_round0.bin")):
    assert load(path)["from"]["path"] == want, path
agent = load("experiments/036-20hz-full-reteach/decision.json")["agent"]
assert (agent["early"], agent["mid"], agent["late"]) == (
    "experiments/036-20hz-full-reteach/stage2/value_sweep2.bin",
    "experiments/036-20hz-full-reteach/stage3/value_sweep1.bin",
    "experiments/031-v39-retuned-cap/value_sweep5.bin")
assert load("experiments/031-v39-retuned-cap/chosen_031b.json")["chosen"]["weights"] == \
    "experiments/031-v39-retuned-cap/value_sweep5.bin"
assert load("experiments/030-v29-search-taught/chosen.json")["chosen"]["weights"] == \
    "experiments/030-v29-search-taught/value_sweep8.bin"
assert load("experiments/register/frozen/v15.json")["weights"]["path"] == \
    "experiments/023-self-taught-value/value_sweep15.bin"

# v39r: v15 (020, 023), 030's V29, 031's V39' (029/t2); v36 adds 032 and 036 stage 2 (early)
# and 033, 034, 036 stages 1 and 3 (mid, whose chain also runs through 030)
lists = {"v36": list(sources),
         "v39r": [k for k in sources if k.startswith(("020", "023", "029", "030", "031"))]}

# ---------------------------------------------------------------- candidates
free = load("experiments/039-comparison-betatetris/free_states.json")
sets = load("experiments/register/seeds.json")["sets"]
narrow = states(e29._seeds()["training_seeds"]) | states(sets["screening"]) | \
    states(sets["development"]) | states(e25._seeds("heldout")) | \
    states(load("experiments/023-self-taught-value/seeds.json")["probe_seeds"])
candidates = set(identity) - narrow - states(sets["confirmation"])
assert len(candidates) == free["rule_037"]["free_also_excluding_register_confirmation"] == 7744

seen = {a: candidates & states([s for k in v for s in sources[k]]) for a, v in lists.items()}
seen_b = {a: candidates & states([s for k in v for s in boarded[k]]) for a, v in lists.items()}
unseen = candidates - seen["v36"] - seen["v39r"]
by_source = {k: {"seeds": len(v), "candidate_states": len(candidates & states(v)),
                 "seeds_with_boards": len(boarded[k]),
                 "candidate_states_with_boards": len(candidates & states(boarded[k])),
                 "in_lineage_of": [a for a in lists if k in lists[a]]}
             for k, v in sources.items()}
check = {k: {"seeds": len(v), "candidate_states": len(candidates & states(v))}
         for k, v in check_only.items()}
dev020 = load("experiments/020-value-net/seeds.json")["dev_seeds"]
unseen_seeds = sorted(s for s in range(1 << 16) if identity[s] in unseen)
result = {
    "question": "of the 7,744 candidate start states (rule_037 minus the register's "
                "confirmation set), how many are in the training games of the networks v36 "
                "and v39r play with, through their warm-start chains",
    "unit": "start states (seed-erased native initial states, experiment020._identity)",
    "agents": {"v36": ["experiments/036-20hz-full-reteach/stage2/value_sweep2.bin",
                       "experiments/036-20hz-full-reteach/stage3/value_sweep1.bin",
                       "experiments/031-v39-retuned-cap/value_sweep5.bin"],
               "v39r": ["experiments/023-self-taught-value/value_sweep15.bin",
                        "experiments/030-v29-search-taught/value_sweep8.bin",
                        "experiments/031-v39-retuned-cap/value_sweep5.bin"]},
    "candidates": len(candidates),
    "in_v36_training": len(seen["v36"]),
    "in_v39r_training": len(seen["v39r"]),
    "in_both": len(seen["v36"] & seen["v39r"]),
    "in_v36_only": len(seen["v36"] - seen["v39r"]),
    "in_v39r_only": len(seen["v39r"] - seen["v36"]),
    "in_neither": len(unseen),
    "counted_from_boards_in_the_stored_fit_data": {
        "note": "the same, counting only training games that left at least one board in "
                "the stored round files (runs/0xx-data)",
        "in_v36_training": len(seen_b["v36"]), "in_v39r_training": len(seen_b["v39r"]),
        "in_both": len(seen_b["v36"] & seen_b["v39r"]),
        "in_neither": len(candidates - seen_b["v36"] - seen_b["v39r"])},
    "source_lists": {"v36": lists["v36"], "v39r": lists["v39r"]},
    "by_source_list": by_source,
    "candidates_only_via_020_round0": len(candidates & states(sources[next(iter(sources))])
                                          - states([s for k in list(sources)[1:]
                                                    for s in sources[k]])),
    "not_fitted_but_used_for_checks": check,
    "020_dev_seeds_candidate_states (used for 020/023 dev checks, not fitted)":
        len(candidates & states(dev020)),
    "data_crosscheck": "every source list's seeds with boards in the stored runs/0xx-data "
                       "files are within the list; 023's base_train games are within 020 "
                       "round 0 games 0-17,999; 020's round 0 and 023's play rounds' "
                       "data.json seeds equal their seeds.json lists",
    "unseen_candidate_states": len(unseen),
    "unseen_also_in_020_round0_check_games_not_fitted": len(unseen & states(
        check_only["020 round 0 games 18,000-19,999 (fit check / 023 base_check)"])),
    "unseen_also_in_020_dev_seeds_not_fitted": len(unseen & states(dev020)),
    "unseen_by_seed_file (a state can be in several)": {
        f: n for f in register.used_seeds()[0]
        if (n := len(unseen & states(register._ints(load(f)))))},
    "unseen_candidate_seeds": unseen_seeds if len(unseen) < 2000 else None,
    "files": ["experiments/020-value-net/seeds.json", "experiments/020-value-net/fit_round0.json",
              "runs/020-data/round0/data.json", "experiments/023-self-taught-value/config.json",
              "experiments/023-self-taught-value/seeds.json",
              "experiments/023-self-taught-value/sweep1-15.json", "runs/023-data/",
              "experiments/029-036 seeds.json and sweepK.json", "runs/029-036-data/roundK.npz",
              "experiments/036-20hz-full-reteach/decision.json",
              "experiments/031-v39-retuned-cap/chosen_031b.json",
              "experiments/030-v29-search-taught/chosen.json",
              "experiments/register/frozen/v15.json", "experiments/register/seeds.json",
              "src/block_stack_ai/experiment020/023/029-034/036.py (training_parts, round_seeds)"],
    "versions": runner._record_versions(),
}
(OUT / "training_overlap.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in result.items()
                  if k not in ("by_source_list", "unseen_candidate_seeds", "files", "versions",
                               "source_lists")}, indent=1))
for k, v in by_source.items():
    if v["candidate_states"]:
        print(k, v)
