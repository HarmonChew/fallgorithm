# Experiment 039 - like-for-like comparison with BetaTetris

Plan, version 1, 2026-11-19. This is PLAN.md's section 4, step 1, with the numbers filled
in from what the lead measured before this file was written. No game of the comparison has
been played yet. `predeclared.md` is written from this file and is not edited afterwards.

## Question

On the same format, measured with intervals, how far is each record agent from BetaTetris's
best setting, and in which level band is the difference?

## What is already done (no comparison game played)

| part | result | file |
|---|---|---|
| format audit | no rule difference worth ~20k; differences are the randomiser implementation (sizable only by playing both sides), input/tuck timing (small, for us) and the hidden-row lock (tiny); start level, level table, gravity, scoring, double killscreen, the 430 cap, tap spacing and the 18-frame reaction match | `notes.md` section 1 |
| BetaTetris side | v1.0.0 18-frame table, all six settings at 20 Hz and 30 Hz: mean, sd, percentiles, lines, reach, points by band; `short-stats.zip` sha256 recorded, the zip kept out of git | `reference/` |
| free start states | 3 free under the register's rule, 7,944 under 037's | `free_states.json` |
| training overlap | of the 7,744 candidates, 4,637 were fitted by both `v36` and `v39r`, 3,107 by neither | `training_overlap.json` |
| clean pool | 2,406 of the 3,107 were also never checked, never developed on and not in 012's held-out | `unseen_pool.json` |
| gate | 56 of 56 stored held-out games (the first 28 of each agent) replay input for input at 28 jobs | `wiring_check.json` |
| timing | at 28 jobs a game: `v36` 186.2 s, `v39r` 71.9 s (means of 28 games); at 4 jobs 97.6 s and 41.5 s | `wiring_check.json`, `timing.json` |

## The comparison set

PLAN.md section 4 asked for 2,000 fresh states "from the 7,944 no list uses". That premise
was wrong: the 7,944 are free only of the handful of lists 037's rule names, and under the
register's own rule (no seed in any `experiments/*/seeds*.json` has that start state) only 3
start states are free. Replan trigger 9; the owner decided on 2026-11-19: take the
2,000 from the 2,406 clean states, with the reuse written down.

`draw_comparison.py` draws it, outcome-blind, before any game: all 2,406 clean states; one
representative seed per state (the smallest that yields it); ordered by
`SHA256("fallgorithm-register/comparison/v1/<seed>")`; the first 2,000. 406 states are left over,
unused. No probe exclusion is needed: every seed list in 035's and 036's `seeds.json`
(training rounds, probes A and B) is disjoint from the 2,406 and the draw asserts it,
because 14,200-15,199 are positions in 029's list, not seed values - the read-only review of
2026-11-19 caught the first version's reading. The set is filed as `experiments/register/comparison-seeds.json`
(sha256 `cdf86c0a...`) and registered in `SEEDS.md`. It is played once per record agent per format, never for a choice.

## The runs

| agent | format | games | jobs | expected (from the timings above) |
|---|---|---|---|---|
| `v39r` | 30 Hz / 300 ms | 2,000 | 28 | 2,000 x 71.9 s / 28 = 1.43 h |
| `v36` | 20 Hz / 300 ms | 2,000 | 28 | 2,000 x 186.2 s / 28 = 3.69 h |

The two runs are sequential, not concurrent, to stay within 28 of the 32 threads; `v39r`
first because it is the fast one. Total ~5.1 h at 28 jobs, measured not assumed, against
PLAN.md's ~8 h of games. Both are launched detached by the lead with a progress watch each,
write JSONL that resumes from the last complete game, and record the library sha and engine
commit per game. No GPU.

## The table

* Difference of means, ours minus each BetaTetris setting, with a 95% bootstrap interval
  (unpaired, 10,000 resamples): our side resampled per game, BetaTetris's side from its mean
  and standard error, since the derived table has no per-game scores.
* Percentiles (1, 5, 10, 50, 90, 99), mean, sd, lines, reach 130/230/330, points by band
  (18, 19-28, 29-38, 39+), Tetris share by band, seconds a game.

## Checks and what each result leads to

No pass or fail: it is a measurement. Checks that must hold before the table is quoted:

1. The gate matches on the library that plays (56 of 56; re-run if the library changes).
2. `v36`'s mean on `comparison` is within its interval of 1,915,044 - the two standard
   errors add to ~9k, so a gap over ~25k is a finding in itself, not noise.
3. Every game is a register-checked game with the 20 Hz / 30 Hz tap spacing verified.

PLAN.md section 4's table then applies: formats matching (or under ~10k of effect) makes
this table the standing reference; a format difference worth over ~20k is a replan trigger;
a `v36` mean already +100k (lower end +50k) means 20 Hz is done; a band holding most of the
gap chooses 042; `v39r` more than ~100k behind at 30 Hz goes to the owner.

## Deliverable

`notes.md` with the audit, the table and the files; the README index row; `comparison` and
its two uses in `SEEDS.md`.
