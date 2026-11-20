# Experiment 044 step 0a: our deeper search on 036 stage 2 rounds 3-5 (below 230)

Measurement only (no fit, no games). Record: [step0a.json](step0a.json). CPU, `--jobs 2` (threads calling the native library; machine has 32 CPUs, 2 used), wall 773.7 s.

## Method

* Votes per round exactly as 043: `search_pairs`, `validate_pairs`, parent and child rows by `e23._rows(e33._split(...))`. The stored choice is the child board (columns and lines): the played adjust at the reaction frame, preview known, 036's exploration 0.005 a piece below 230.
* A fixed random sample of each round's votes (numpy `default_rng(44)`); each arm runs on a prefix of it, so the deeper arms' boards are c036's too.
* Each arm: `native.net_commit` (`fn_net_commit`): one commit decision on the parent board for the stored piece, next piece unknown, flight at spawn, the child row's drought, the round's own network (`value_sweep{3,4,5}.bin`), 20 Hz, line cap 430. Arms (search arguments from experiment041's `d3` = 035's = 036's played `experiment036.search()`):

  * `c036` (calibration: 036's own setting as a commit): commit_level 18, deep2_level 18, deep2_k 4, deep3 [29, 1000, 2, 2, 2]; values by points + backup2 [4]; 2,000 boards a round.
  * `d3_18` (third unknown piece from level 18): commit_level 18, deep2_level 18, deep2_k 4, deep3 [18, 1000, 2, 2, 2]; values by points + backup3 [2, 2]; 1,000 boards a round.
  * `d3_18_r4` (third unknown piece from 18, 4 roots): commit_level 18, deep2_level 18, deep2_k 4, deep3 [18, 1000, 4, 2, 2]; values by points + backup3 [2, 2]; 400 boards a round.

* `c036` is the calibration, not a replay: below 230 (levels 18-28) 036's third piece (from 29) never fires, and the stored decision is the adjust with the preview and the reaction-frame flight state, which no single-board native entry reproduces. Its disagreement is the floor of preview + flight + exploration; the deeper arms are also compared with c036 directly (the search change alone).
* Values: on boards where an arm differs from the stored choice, both boards by the arm's own deepest evaluator, Tetrises at 18. Seconds are single-call seconds (one core each).

## Result

| round | votes | arm | boards | differ from stored | % | differ from c036 | no choice | s a board (search) | s a board (value) |
|---|---|---|---|---|---|---|---|---|---|
| 3 | 116,057 | `c036` | 2,000 | 360 | 18.00 | - | 0 | 0.048 | 0.010 |
| 3 | 116,057 | `d3_18` | 1,000 | 197 | 19.70 | 52 (5.20%) | 0 | 0.194 | 0.072 |
| 3 | 116,057 | `d3_18_r4` | 400 | 71 | 17.75 | 20 (5.00%) | 0 | 0.331 | 0.070 |
| 4 | 116,661 | `c036` | 2,000 | 332 | 16.60 | - | 0 | 0.051 | 0.011 |
| 4 | 116,661 | `d3_18` | 1,000 | 185 | 18.50 | 44 (4.40%) | 0 | 0.196 | 0.074 |
| 4 | 116,661 | `d3_18_r4` | 400 | 82 | 20.50 | 19 (4.75%) | 0 | 0.343 | 0.073 |
| 5 | 117,189 | `c036` | 2,000 | 387 | 19.35 | - | 0 | 0.056 | 0.012 |
| 5 | 117,189 | `d3_18` | 1,000 | 217 | 21.70 | 59 (5.90%) | 0 | 0.229 | 0.086 |
| 5 | 117,189 | `d3_18_r4` | 400 | 89 | 22.25 | 22 (5.50%) | 0 | 0.405 | 0.087 |

Values on the disagreeing boards (Tetrises at 18, the arm's evaluator):

| round | arm | boards | deep choice mean | stored mean | difference mean | difference sd | share deep > stored |
|---|---|---|---|---|---|---|---|
| 3 | `c036` | 360 | 45.112 | 44.980 | 0.132 | 0.229 | 100.0% |
| 3 | `d3_18` | 197 | 45.030 | 44.905 | 0.125 | 0.234 | 99.0% |
| 3 | `d3_18_r4` | 71 | 43.839 | 43.728 | 0.111 | 0.129 | 100.0% |
| 4 | `c036` | 332 | 44.836 | 44.692 | 0.144 | 0.201 | 100.0% |
| 4 | `d3_18` | 185 | 44.470 | 44.328 | 0.142 | 0.226 | 100.0% |
| 4 | `d3_18_r4` | 82 | 43.903 | 43.754 | 0.149 | 0.253 | 100.0% |
| 5 | `c036` | 387 | 45.754 | 45.619 | 0.135 | 0.207 | 99.5% |
| 5 | `d3_18` | 217 | 45.966 | 45.878 | 0.088 | 0.162 | 98.2% |
| 5 | `d3_18_r4` | 89 | 45.620 | 45.511 | 0.108 | 0.177 | 100.0% |

## Cost (ESTIMATES, from the measured seconds; 2 processes, perfect sharing assumed)

Training rows: 1,494,152 (043 step0.json played_rows 448,387 + child_rows 1,045,765).

| round | arm | full round: votes | core h | wall h | relabel: rows expected to change | search all rows core h | value changed rows core h | total wall h |
|---|---|---|---|---|---|---|---|---|
| 3 | `c036` | 116,057 | 1.55 | 0.78 | 268,947 | 20.0 | 0.7 | 10.4 |
| 3 | `d3_18` | 116,057 | 6.27 | 3.13 | 294,348 | 80.7 | 5.9 | 43.3 |
| 3 | `d3_18_r4` | 116,057 | 10.66 | 5.33 | 265,212 | 137.3 | 5.1 | 71.2 |
| 4 | `c036` | 116,661 | 1.66 | 0.83 | 248,029 | 21.2 | 0.7 | 11.0 |
| 4 | `d3_18` | 116,661 | 6.36 | 3.18 | 276,418 | 81.5 | 5.7 | 43.6 |
| 4 | `d3_18_r4` | 116,661 | 11.12 | 5.56 | 306,301 | 142.5 | 6.3 | 74.4 |
| 5 | `c036` | 117,189 | 1.84 | 0.92 | 289,118 | 23.4 | 1.0 | 12.2 |
| 5 | `d3_18` | 117,189 | 7.45 | 3.73 | 324,231 | 95.0 | 7.8 | 51.4 |
| 5 | `d3_18_r4` | 117,189 | 13.20 | 6.60 | 332,449 | 168.3 | 8.0 | 88.1 |

## Versions

* fallgorithm `f266308c1a476e010e2f36781e710b819ba02017` (clean), engine `4d467820deb842bad3a1310b24fcfe9947f80292`
* native library sha256 `67d501e301028a890c83891f1c00f973847f7f999204cf21deb3acd1d1ff7927`, ABI 29

## Command

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
PYTHONPATH=src CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 \
  BLOCK_STACK_ROOT=/home/harmon-chew/projects/code/block-stack \
  FALLGORITHM_NATIVE_LIB="$repo/.build/native/libfallgorithm_native.so" \
  "$repo/.venv/bin/python" -m block_stack_ai.experiment044 step0a --boards 2000 --deep-boards 1000 --deeper-boards 400 --jobs 2
```
## Notes (written by hand after the run)

**Boards completed:** every requested board ran in every round: `c036` 2,000, `d3_18`
1,000, `d3_18_r4` 400 a round (6,000 / 3,000 / 1,200 pooled), 0 boards with no choice.
Wall time per round was 239 / 246 / 288 s; the total was 774 s on 2 threads (12.9 min).

**Pooled over rounds 3-5** (95% Wilson intervals):

| arm | differ from stored | differ from `c036` | s a board (search) |
|---|---|---|---|
| `c036` (floor) | 1,079 / 6,000 = 17.98% [17.03, 18.98] | - | ~0.052 |
| `d3_18` | 599 / 3,000 = 19.97% [18.57, 21.44] | 155 / 3,000 = 5.17% [4.43, 6.02] | ~0.206 |
| `d3_18_r4` | 242 / 1,200 = 20.17% [17.99, 22.53] | 61 / 1,200 = 5.08% [3.98, 6.48] | ~0.36 |

* **The floor is large.** About 18% of stored choices differ from 036's own search when
  that search is run as a commit (preview unknown, flight at spawn). This floor comes
  from the preview and the reaction-frame flight state. Exploration accounts for at most
  about 0.5 points of it. It is not a search-depth effect.
* **The search change alone is about 5%.** With the third unknown piece from level 18,
  the commit choice moves on about 5.2% of boards against `c036`. Four roots instead of
  two moves it on about 5.1% (n 1,200, which cannot separate the two). Against the
  stored choice, the deeper arms are about 2 points further away than the floor.
  Deeper search does not move the commit toward the played adjust.
* **The value spread is a consistency check, not evidence.** On the boards where they
  differ, each arm values its own choice above the stored one 98-100% of the time, by
  about 0.09-0.15 Tetrises (sd 0.13-0.25). This is close to true by construction,
  because the arm maximises its own evaluator. The exceptions are boards where the
  stored placement was outside the top-k roots that the deeper backup rescored.
* **Round 5's seconds a board run about 15% higher** than rounds 3-4 for every arm
  (0.229 vs 0.194 for `d3_18`). It is the same code and network family, so this is
  probably the boards or machine load. The cost estimates use each round's own figure.
* **Cost estimates** (pooled seconds, 2 processes, perfect sharing). A full round of
  about 116.6k votes takes about 1.7 / 6.7 / 11.7 core hours (0.85 / 3.3 / 5.8 wall
  hours) for `c036` / `d3_18` / `d3_18_r4`. Searching all 1,494,152 training rows takes
  about 21 / 86 / 150 core hours (11 / 43 / 75 wall hours). Valuing the rows that change
  adds about 1 / 6-8 / 5-8 core hours. The 1,045,765 child rows are not played boards and
  have no stored choice: relabelling them means one deep value each (about 0.07-0.09 s
  for a backup3 board), about 21-25 core hours for all of them.
* **Four unknown pieces is not built.** It needs a native change: a `backup4` and a
  `set_deep4` in `native/netsearch.hpp`, an `fn_net_commit` argument, and an ABI bump
  from 29, which `experiment036.library_record` pins. Rough cost from the measured
  backup3 cost (about 0.072 s a board): one backup4 root is about 7 pieces x k 2 x
  backup3, roughly 1 s. With 2 roots plus the `d3_18` search, that is about 2.2 s a board
  (ESTIMATE). That is about 70 core hours for a round and about 900 core hours (about 19
  days wall on 2 processes) for the training rows.
