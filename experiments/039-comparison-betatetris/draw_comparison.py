"""Draw the `comparison` set: 2,000 start states for the like-for-like comparison with
BetaTetris (PLAN.md section 4 step 3). No game is played.

    PYTHONPATH=src .venv/bin/python experiments/039-comparison-betatetris/draw_comparison.py

The register's own rule (SEEDS.md) has only 3 start states free, so the owner chose
(2026-11-19) to draw `comparison` from the pool of states no record agent was fitted on,
checked on, measured on or probed on (unseen_pool.py, this folder). The draw rule, fixed
before any game:

1. Pool: the 2,406 clean states (unseen_pool.py), all of them. Every int list in 035's
   and 036's seeds.json (training rounds and probes A/B) is shown to be disjoint from the
   pool before the draw: 14,200-15,199 are positions in 029's training list, not seed
   values, so those states were never candidates. The read-only review of 19 Nov caught the
   first version's exclusion of `range(14200, 15200)` as seed values (41 unrelated states).
2. One representative seed per state: the smallest seed whose start state it is (states
   alias; a state played through any alias is the same state).
3. Order the representatives by SHA256("fallgorithm-register/comparison/v1/<seed>") and
   take the first 2,000. The register's hashing idiom over seed values; no outcome looked
   at, and the order cannot follow the seed numbers.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LABEL = "fallgorithm-register/comparison/v1/{}"
OUT = ROOT / "experiments" / "register" / "comparison-seeds.json"
SIZE = 2000

# importing training_overlap rewrites its own result file with the current commit; keep the
# published record as it is, so this draw changes nothing but the set it writes.
record = HERE / "training_overlap.json"
before = record.read_bytes() if record.exists() else None

spec = importlib.util.spec_from_file_location("training_overlap", HERE / "training_overlap.py")
mod = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(mod)
if before is not None:
    record.write_bytes(before)

states, unseen, identity = mod.states, mod.unseen, mod.identity
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))  # noqa: E731

check020 = states(mod.check_only["020 round 0 games 18,000-19,999 (fit check / 023 base_check)"])
dev020 = states(load("experiments/020-value-net/seeds.json")["dev_seeds"])
held012 = states(load("experiments/012-native-cem/seeds.json")["heldout_seeds"])

def int_lists(d):
    for v in d.values():
        if isinstance(v, list) and v and isinstance(v[0], int):
            yield v
        elif isinstance(v, dict):
            yield from int_lists(v)


# 14,200-15,199 are positions in 029's training list, not seed values, so the states to
# keep out are whatever the 035/036 lists actually name: training rounds and probes A/B.
# (The first version excluded ranges(14200, 15200) as seed values - 41 unrelated states -
# and the read-only review of 19 Nov caught it.)
probe = set()
for f in ("experiments/035-20hz-search-probes/seeds.json",
          "experiments/036-20hz-full-reteach/seeds.json"):
    for v in int_lists(load(f)):
        probe |= states(v)

clean = unseen - ((unseen & check020) | (unseen & dev020) | (unseen & held012))
pool = clean
assert not (clean & probe), "%d probe/training states are in the pool" % len(clean & probe)
rep = {}
for s in range(1 << 16):
    st = identity[s]
    if st in pool and st not in rep:
        rep[st] = s
assert len(rep) == len(pool), (len(rep), len(pool))

order = sorted(rep.values(), key=lambda s: hashlib.sha256(LABEL.format(s).encode()).hexdigest())
chosen = order[:SIZE]
chosen_states = {identity[s] for s in chosen}
left_over = sorted(order[SIZE:])

assert len(chosen_states) == SIZE
assert chosen_states <= pool and not (chosen_states & probe)
assert not (chosen_states & check020) and not (chosen_states & dev020)
assert not (chosen_states & held012)
assert not chosen_states & (set(identity) - unseen), "a fitted state got in"

result = {
    "set": "comparison",
    "label": LABEL,
    "unit": "start states (seed-erased native initial states, experiment020._identity)",
    "size": SIZE,
    "drawn": "2026-11-19",
    "rule": ("2,406 states = the clean pool (unseen_pool.py: never fitted on, never "
             "checked, never developed on, not in 012's held-out; no 035/036/038 probe state "
             "is among them, so no probe exclusion is made); one representative seed per "
             "state (the smallest); ordered by SHA256('fallgorithm-register/comparison/v1/"
             "<seed>'); first 2,000. No game outcome looked at."),
    "why_not_the_register_rule": ("the register's draw (SEEDS.md) leaves 3 start states free "
                                  "of every experiments/*/seeds*.json list; the owner chose "
                                  "this pool of never-fitted, never-checked, never-probed "
                                  "states on 2026-11-19, with the reuse written down"),
    "pool": {"clean_pool_2406": len(clean),
             "probe_states_removed": 0,
             "probe_states_in_pool": len(clean & probe),
             "draw_pool": len(pool),
             "left_over": len(left_over)},
    "overlap_check": {"fitted_states": 0, "check_states": 0, "dev_states": 0,
                      "heldout_012_states": 0, "probe_states": 0},
    "use": "one game per record agent per format; never for a choice (PLAN.md section 5)",
    "seeds": chosen,
    "left_over_seeds": left_over,
}
OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k not in ("seeds", "left_over_seeds")},
                 indent=1))
print("first 10 seeds:", chosen[:10])
print("sha256 of the file:", hashlib.sha256(OUT.read_bytes()).hexdigest())
