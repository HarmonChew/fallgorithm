# Experiment 040 - notes

## 2026-11-20 - code for the arms (no games played)

Written on branch `HarmonChew/lw-9757e9558a` from main e7007b8, while a 30 Hz comparison run
owned the CPU and the shared native library. No game was played, the native library was not
built or touched, `../block-stack` was not used, and the timing was not run.

### Implemented

* `src/block_stack_ai/experiment040.py`, in 041's shape (settings registry, rows of
  `experiment039.game_record`, clean-tree requirement, a 28-game gate, paired table with
  041's bar):
  * the registry of all four arms (`ARMS`, `SETTINGS`, `PLAYABLE`; `arms` prints it);
  * `d3w` and `d3e` playable, mapped onto the existing native option
    (`NetSearcher::set_deep3` through `native.late_hybrid_game(deep3=...)`, ABI 29; no new
    native code): `d3w` [29, 1000, 4, 4, 2] (cut [34, 38, 4, 4, 2]), `d3e` [18, 1000, 2, 2, 2];
    every other argument is `v36`'s, checked in the tests against `experiment036._game`'s call;
  * `d4x` and `safe` declared and refusing: resolving them (`search_of`, `play`, a row file
    naming them) raises `NativeCodeRequired` with the native change each needs;
  * `check` (the gate: `base` replays the first 28 stored probe A `v36` games through the
    module's own game and row, inputs and row fields, `wiring_check.json`);
  * `time` (base, `d3w`, `d3e` on the first 4 probe A seeds, the 350 s rule, `timing.json`;
    `d3w`'s cut is timed only if the full one is slow). **Written, not run.**
  * `play` (needs `timing.json`, the gate matched on this library and engine, a clean tree;
    resumable) and `table` (pairs each arm's rows with the stored base by seed, applies the
    bar to complete sets, and writes PLAN's report list: deaths by band, P(320), P(39),
    Tetrises, singles, Tetris share and points by band, seconds a game).
* `tests/test_experiment040.py`, 13 tests, all passing in this worktree
  (`PYTHONPATH=src ~/projects/code/fallgorithm/.venv/bin/python -m pytest -q
  tests/test_experiment040.py`, ~26 s; this worktree has no venv of its own): the four
  settings resolve; `d3w`/`d3e` reach the native game with only `deep3` changed from
  `v36`'s arguments; `d4x`/`safe` refuse in `search_of`, `play`, the CLI and `check_rows`;
  the timing rule; `play` refuses without `timing.json` and resolves the cut; a row file built
  from the stored `v36` games passes the row schema, `check_rows`, the gate check and the
  table (bar on a complete set, none on a partial one), and the refusals for mixed runs,
  unknown seeds, moved start states and a missing or mismatched gate. The tests use neither
  the engine nor the native library.
* `plan.md` (question, arms table from PLAN, base reference from the stored games, the free
  look's summary) and `predeclared.md` as a **draft** (bars, timing rule with its open
  choice, the gate numbers labelled "from the free look; independent review pending").

### Not implemented, and why it waits

* **`d4x`** (a fourth unknown piece, only at danger decisions at 230-329) and **`safe`** (at
  danger decisions, a placement after which some next piece has no reachable place loses
  that piece's share of the value). Both need C++ in `native/netsearch.hpp` and a new C entry
  point in `native/c_api.cpp`: a danger test in the search (max height 9 or more, or an I
  drought of 8 or more, at 230-329 lines), and either a `backup4` gated on it or a
  reachability penalty over the 7 next pieces. That means rebuilding the shared
  `libfallgorithm_native.so`, which the running 30 Hz comparison uses; it was off limits for
  this task. The free look's gate keeps both in scope (176/176 deaths had a one-ply save
  within 4 pieces; review pending), so they are next, not dropped.
* The free look itself lives on another branch (`HarmonChew/lw-f3d00c1ca6`, commit 42eae3d,
  folder `experiments/040-wide-search-230-319/`) and was only read. This folder and that one
  are the same experiment; joining them is left to review.
* Probe B (for a combined setting) has no stored `v36` base here; `table` pairs only against
  the stored probe A games. A combined run needs `v36`'s probe B games (036's
  `stage3-sweep1-B`, under `runs/036/`, not in the repository) copied in and checked first.

### Left before the arms play

1. The 30 Hz comparison run ends and its owner frees the CPU and the library.
2. Independent review of `experiment040.py` (PLAN section 5: new code is reviewed before it
   plays) and of the free look's numbers; correct `predeclared.md` section 2 if they move.
3. On the library the arms will use (`FALLGORITHM_NATIVE_LIB` to the shared build, or a
   local build in this checkout): `experiment040 check --jobs 28` must match 28/28.
4. `experiment040 time` (4 processes, a few minutes); fill section 3 of `predeclared.md`,
   settle the open timing choice (literal 350 s on the 4-process mean, or 2.2x it), commit
   `predeclared.md`.
5. `experiment040 play --setting d3w --jobs 28` and `--setting d3e` (if not dropped), each
   ~500 x up to 350 s / 28 = up to ~1.7 h; then `experiment040 table --rows runs/040/d3w.jsonl
   runs/040/d3e.jsonl --out experiments/040-wide-search/arms.json`.
6. In parallel or after: the `d4x` and `safe` native code, its review, a wiring check that
   each with its change off replays `v36`, their timing, their 500 games each.

## Arms result (2026-11-20, run lw-5b7eea1e7121, both arms 500 probe A seeds)

Neither arm gains. `experiment040 table --rows runs/040/d3w.jsonl runs/040/d3e.jsonl`
on main a8ffe40 (engine 4d46782, library 67d501e3 abi 29, clean):
`arms.json` is the unchanged tool output.

| arm | mean | paired vs `v36` | 95% | wins/losses/ties | s a game | bar |
|---|---|---|---|---|---|---|
| `d3w` [29,1000,4,4,2] | 1,926,562 | -8,297 | -22,911..+6,632 | 216/261/23 | 382.3 | FAIL |
| `d3e` [18,1000,2,2,2] | 1,935,852 | +993 | -23,696..+25,966 | 248/252/0 | 372.6 | FAIL |
| `v36` (stored) | 1,934,860 | - | - | - | - | - |

Deaths: `v36` 44 at 230-319 and 38 at 320-329; `d3w` 44 / 39; `d3e` 41 / 34.
P(39) 0.822 / 0.820 / 0.838. Tetrises 61.97 / 61.74 / 61.96 a game.
By band: at 29-38 `d3w` -8,869 (95% -23,374..+5,951), `d3e` -1,484 (95% -20,696..+18,025);
at 39+ +572 and -69; bands 18 and 19-28 unmoved by construction (`d3w`) or by +3,125 /
-580 (`d3e`, both intervals spanning 0). Lines 0.04 / 0.94 a game, intervals spanning 0.
Tetris share of lines 0.503 / 0.505 against 0.507.

Reading. The arms bought no survival: the 230-319 deaths move 44 -> 44 (wider) and 44 -> 41
(deeper, interval covering 0) and the games end a tenth of a level later. The totals are
flat, so the trade the plan feared did not happen either. What did happen is that this band
is saturated for these networks: a wider root set (4 roots, k 4) and a deep look from
level 18 both leave the corpus where `v36` had it, 6.5 h of CPU later. That is PLAN step 3's
"nothing gains" row: search is exhausted at this band with these networks -> 042 option B,
then C.

Lead change to step 3 (made now, reported): `d4x` and `safe` are not built. They are more of
the same kind of search at the same band (`d4x` a fourth unknown piece at danger decisions,
`safe` a reach penalty there), and the two playable arms - the wider root set and the deep
look from 18 - just showed that extra search at 230-319 with these networks buys nothing.
Spending ~1.5 days of native code and a shared-library rebuild on that premise, after the
free look's own caveat that its gate passes partly because the measure is weak, is not
worth it. The gate kept them in scope when it was written; the arms have now answered the
question the gate was only a proxy for.
