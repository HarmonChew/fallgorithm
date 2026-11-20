# 043 option C · step 0 result (run lw-4369ae116ca8, 21 Nov 05:23-05:28, CPU --jobs 2, 281.3 s)

Bar (fixed in predeclared.md): on 036 stage 2 round 3's stored search choices, `wide` must
agree with the search at least 2 points more often than `baseline`; nothing else gates.

**Failed, by a lot; but the direction is consistently away from the bar's sign.**

| arm | shape | votes | matching | agreement | fit s |
|---|---|---|---|---|---|
| baseline | 231-256-128-1 | 116,057 | 86,049 | 74.14% | 10.9 |
| wide | 231-512-256-1 | 116,057 | 86,532 | 74.56% | 26.6 |
| v36's V18 (context) | - | 116,057 | 85,304 | 73.50% | - |
| round 3's own player, value_sweep3 | - | 116,057 | 86,460 | 74.50% | - |

`100 x (86,532 - 86,049) = 48,300` against `2 x 116,057 = 232,114`: wide is **0.42 points**
above baseline, not 2. My own paired-free arithmetic on these counts: +483 votes,
unpaired 95% interval +0.061..+0.771 points (z 2.30) - it differs from zero, so the sign is
real, but the size is a fifth of the bar. Wide is 72 votes above the round-3 player.

Context parts, 042's bar, wide against baseline: risk bias 41.80 vs 41.69 (limit 13.895,
fail), one-piece agreement with v36's V18 87.46% vs 88.3% (>= 86%, pass), garbage gap
-3.791 vs -3.902 (>= -3.0, fail). Also failed before: nothing moves it.

Reconstruction: 116,260 rows, 200 games, 116,067 boards below 230, 7 last boards dropped,
116,060 pairs, 3 fail the reach check (rows 48,577, 88,919, 88,922), 116,057 votes. Native
read-back of both exports within 3.8e-5 Tetrises; headers 231/512/256 and 231/256/128.

## What this does and does not say

* It says: at v36's V18's start, with 036's stage-2 sweep-3 targets and 3 epochs, doubling
  the width is worth +0.42 points of agreement with the stored search, on one round.
* It does not say width is useless: round 3 was played by `value_sweep3`, a network near
  the narrow baseline's strength on this metric (74.50% against v36's V18 73.50%), so this
  single round is the friendliest kind of test for the narrow net's own habits.
* Review caveat (ses_83b32a594d86cec5ea90, a151553): widen()'s 1% noise moves the start by
  up to ~1.42 Tetrises, so plan.md's "widened function-preservingly" describes the start
  before the noise. Disclosure only; the fit is 3 epochs.
