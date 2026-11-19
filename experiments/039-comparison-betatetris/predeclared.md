# Experiment 039 - predeclared protocol

Written from `plan.md` (version 1) before any comparison game. Not edited after the first
comparison game starts. Owner's go-ahead for 039: 2026-11-19 ("You may start 039 now").
The pool `comparison` is taken from is the owner's call of 2026-11-19 (the states no record
agent was fitted on, checked on, developed on or measured on, reuse written down); the draw
rule inside that pool is the lead's, fixed here and in `draw_comparison.py` before any game,
under the owner's autonomy rule of the same day.

## The set

`experiments/register/comparison-seeds.json`, sha256
`cdf86c0ab54435a52f73a34ec94577dc678da723f41038115c778c9305fe89a8`, 2,000 seeds, each a
different start state. Draw (fixed in `draw_comparison.py` before any game): all 2,406
clean states of `unseen_pool.json`; one representative seed per state (the smallest); ordered by
`SHA256("fallgorithm-register/comparison/v1/<seed>")`; the first 2,000. 406 states are left
over and are not played. No state is added, dropped or replaced after a game.

No probe exclusion is made: every int list in 035's and 036's `seeds.json` - training
rounds, probes A and B - is disjoint from the 2,406 states, and the draw asserts it
(`probe_states_in_pool: 0`). 14,200-15,199 are positions in 029's training list, not seed
values; the first version of the draw read them as seed values and removed 41 unrelated
states, which the read-only review of 2026-11-19 caught.

The set is played once by `v36` at 20 Hz and once by `v39r` at 30 Hz. It is never used to
choose anything: no arm, network or setting is selected on it, and its result is not a
promotion criterion.

## The agents and the format

| agent | format | agent as it stands |
|---|---|---|
| `v36` | 20 Hz, 300 ms | 036's three value networks by line band (`stage2/value_sweep2.bin` below 230, `stage3/value_sweep1.bin` at 230-319, 031b's V39' from 320) under 035's search (commit from 18, second piece from 18 k 4, adjust 8x8 to 28, third piece from 29) |
| `v39r` | 30 Hz, 300 ms | 031b's V39' under 027's search (commit and second unknown piece from 29 only) |

Nothing about either agent changes between the gate and the last game. Format: the frozen
`classic_ntsc_double_killscreen` setup (start level 18, 430-line cap, 300 ms reaction), tap
spacing `round(60.0988 / hz)` frames (3 frames at 20 Hz, 2 at 30 Hz). BetaTetris's side is
`reference/`'s v1.0.0 18-frame table (`20hz_18`, `30hz_18`), all six settings; its best by
mean is Normal/high (20 Hz 1,879,842; 30 Hz 2,462,239).

## Order, jobs, hand-over

1. Gate on the library that plays: 56 of 56 stored held-out games replay input for input.
   A mismatch stops everything here.
2. `v39r`, 2,000 games, 28 jobs -> ~1.43 h.
3. `v36`, 2,000 games, 28 jobs -> ~3.69 h.

Sequential, not concurrent (28 of the 32 threads; chess-qwen and hchess share the CPU). Both
runs are detached, one game per start state, JSONL that resumes from the last complete game,
one row per game with the seed, score, lines, seconds and the library sha and engine commit.
Expected finish of the two together: ~5.1 h from the start, from the measured timings
(186.2 s and 71.9 s a game at 28 jobs).

## Measurement

Per agent: mean, sd, percentiles 1/5/10/50/90/99, mean lines, reach 130 / 230 / 330, points
by band (18, 19-28, 29-38, 39+ from the transition-score columns), Tetris share by band,
seconds a game.

Against each BetaTetris setting at that speed: difference of means (ours minus theirs) with
a 95% bootstrap interval, unpaired, 10,000 resamples, RNG seed 12. Our side is resampled per
game; BetaTetris's side is drawn from a normal around its mean with its standard error,
because the derived table has no per-game scores. The hybrid is stated wherever the interval
appears.

## Checks that must hold

1. Gate: 56 of 56, on the library that plays.
2. Every game is a register-checked game and its tap spacing is verified.
3. `v36`'s mean on `comparison` is within its interval of 1,915,044. The two standard errors
   add to ~9k; a gap over ~25k means the set measures something different from 012's
   held-out and is reported as such before any comparison is quoted.
4. `v39r`'s mean is within its interval of its 30 Hz held-out figure (2,410k, the register's
   record for it); the same ~25k rule applies. 3 and 4 are PLAN.md section 7's trigger 3.

## Not a bar

There is no pass or fail: this is a measurement. Its result goes into PLAN.md section 4's
table, and PLAN.md section 7's triggers decide what happens next (a format difference over
~20k, 20 Hz already done, the band that holds the gap, 30 Hz more than ~100k behind).
