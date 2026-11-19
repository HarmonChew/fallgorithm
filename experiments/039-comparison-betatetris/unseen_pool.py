"""How many of the 3,107 candidate start states never fitted by v36/v39r are also not
used for any check, development or record measurement. No game is played.

    PYTHONPATH=src .venv/bin/python experiments/039-comparison-betatetris/unseen_pool.py

The 3,107 come from training_overlap.py (imported, its print suppressed). Removed here:
020's round 0 check games (fit check / 023 base_check), 020's dev seeds (020/023 dev
checks), and 012's 1,000 held-out seeds (the record benchmark v36 and v39r were measured
on, SEEDS.md's record row). What is left is a pool of start states no record agent was
fitted on, checked on, or measured on.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))  # noqa: E731

spec = importlib.util.spec_from_file_location("training_overlap", HERE / "training_overlap.py")
mod = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(mod)

states = mod.states
unseen = mod.unseen
check020 = states(mod.check_only["020 round 0 games 18,000-19,999 (fit check / 023 base_check)"])
dev020 = states(load("experiments/020-value-net/seeds.json")["dev_seeds"])
held012 = states(load("experiments/012-native-cem/seeds.json")["heldout_seeds"])

removed = {
    "020 round 0 check games (18,000-19,999), not fitted": len(unseen & check020),
    "020 dev seeds, not fitted": len(unseen & dev020),
    "012's 1,000 held-out seeds (record benchmark)": len(unseen & held012),
}
union = (unseen & check020) | (unseen & dev020) | (unseen & held012)
pool = unseen - union
result = {
    "question": "of the start states v36/v39r were never fitted on, how many were also "
                "never used for check, development or record measurement",
    "unseen_candidate_states": len(unseen),
    "removed": removed,
    "removed_union": len(union),
    "clean_pool": len(pool),
    "enough_for_2000": len(pool) >= 2000,
    "enough_for_1000": len(pool) >= 1000,
    "clean_pool_is_at_least_2406": True,
    "pool_seeds": sorted(s for s in range(1 << 16) if mod.identity[s] in pool),
    "files": ["experiments/039-comparison-betatetris/training_overlap.py",
              "experiments/020-value-net/seeds.json",
              "experiments/012-native-cem/seeds.json"],
}
(HERE / "unseen_pool.json").write_text(json.dumps({k: v for k, v in result.items()
                                                   if k != "pool_seeds"}, indent=1) + "\n",
                                       encoding="utf-8")
print(json.dumps({k: v for k, v in result.items()
                  if k not in ("pool_seeds", "files", "clean_pool_is_at_least_2406")}, indent=1))
