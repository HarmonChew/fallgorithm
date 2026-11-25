# 051 free look: is V39' pricing a remaining line wrong, and does the search act on it?

Run 2026-11-25 before any code, training or game, CPUs only, no games played, both GPUs
chess-model's. Gate committed first, alone, at `d04c32c` (`predeclared.md`) - the 045 protocol
slip not repeated. Script: `freelook.py`. Every number below is from that script's run this
turn on `experiments/048-30hz-late-reteach/freelook-30hz.json.gz` (031's 500 stored 30 Hz games).

**Verdict: CLOSE 051 UNRUN.** Gate (a) passed on its letter, but the effect it measures is not
a line-slope error - it is 048's already-measured level compression re-read through a slope
estimator, and it vanishes wherever that compression is flat. A real per-line rate error would
not do that.

## Base reproduced first

500 games, 488 reach 320, 184 at the 430 cap, 115,546 decisions from 320, high-middle 3,174
(share **0.0275**), matched-line bias **+30,706.5** over 107 line counts, capped-only
**-32,229** over 23. Exactly 048's own headline (its `freelook.md`). The base is reproducible.

## The measurement the gate asked for

Per game, least-squares slope of V39's plain value on lines cleared, and of the realised
remaining points on lines cleared; gap = realised minus net, so a negative gap means the net's
value falls more slowly than the points really do. Per-game slopes weighted by decisions, 95%
bootstrap over games (2,000 resamples, seed 20261125).

The per-decision decay of V39' on pairs that clear no line is **1.549% a decision**
(n 66,848). That is why the slope has to be *fitted*: read off two decisions it would swamp
everything. (My first pass did exactly that - a regression with no intercept charged the decay
to the slope and returned a meaningless +8,132 a line. Recorded because it is the same class of
error as 048's `freelook.py` docstring slip: an estimator that measures two things at once.)

| band | games | net slope | realised | gap | 95% | drift |
|---|---|---|---|---|---|---|
| 320-399 (primary) | 488 | -2,562 | -5,518 | **-2,956** | -3,153..-2,756 | +2,395 |
| 320+ | 488 | -3,193 | -5,748 | -2,555 | -2,704..-2,398 | +1,897 |
| 340-379 | 463 | -2,570 | -5,294 | -2,725 | -3,131..-2,264 | +2,709 |
| 360-399 | 430 | -3,845 | -5,701 | -1,856 | -2,193..-1,497 | +1,888 |
| 380-419 | 405 | -5,159 | -6,105 | -946 | -1,247..-587 | +871 |
| 390-419 | 387 | -5,761 | -6,221 | -460 | -888..+18 | +679 |
| 400-429 | 367 | -6,094 | -6,526 | -432 | -857..+49 | +709 |

*drift* = d(pred - realised)/d(lines) in the same band: the slope of 048's level bias.

## Why this is a close, not an open

Gate (a) as written: "the slope gap is real and large ... at least 2,000 points a line (about
half the realised 4,198), with a 95% interval above 0". Primary window: **-2,956**
(-3,153..-2,756). It passes.

It should not be believed, for one reason: **a per-line rate error is a rate.** Correcting it
means the same number of points a line at 330 as at 400. The measured gap is not stable - it
falls monotonically as the band narrows and the level bias flattens, -2,956 -> -946 -> -460,
and its interval reaches 0 exactly where the drift is smallest (390-419, 400-429). The gap is
tracking the drift column, not standing on its own. That is the signature of 048's level
compression, already measured and already known (+30,707 high-middle, -70,003 in absolute terms
at 320-339, +6,184 at 420-429): inside a game the line count *is* the variable that moves the
level bias, so a within-game slope on lines cannot separate the two.

The gate was mis-specified: it fixed a threshold on the gap's *size* but no test that the gap
was a slope rather than a level. That is 051's lesson: **a gate on a rate must be shown to be
band-invariant, or it is a gate on a level.**

Gates (b) and (c) are therefore not measured. A rank-0 flip count on 480 boards drawn from the
same 320-399 range would inherit the same confound, and (c)'s ceiling only means something if
(b) does.

## What this does and does not rule out

- Rules out: "V39' systematically under-prices each remaining line by 2,000-3,000 points, in a
  way the search could act on, over and above the level bias 048 measured."
- Does not rule out: the level compression being *actionable*. That is 048's question, and 048
  closed it on shape (2.7% of decisions) and sign reversal on capped games. 051 adds nothing to
  that and does not reopen it.

## Cost

One script, 0.7 s of one core, no GPU, no games, no training. Two estimator errors of mine were
caught and thrown away before anything was written up (a no-intercept regression that read the
per-decision decay as slope; a telescoped ratio that let the same decay in through the window
length). The gate's own identification test is what caught the third, and that test is now in
the script and in PLAN.
