# 049 free look: does a lead over the well convert at 30 Hz?

Run 2026-11-23 before any arm was played. 031's 500 stored 30 Hz development games
(`experiments/031-v39-retuned-cap/games/development-v39r.json.gz`, mean 2,418,981, 486 reach
330) replayed input for input through `freelook-30hz.py`; no games played, both GPUs were
chess-model's. Replay reproduces the stored result (episode 0: 2,363,260 / 433 lines).
Raw output: `freelook-30hz.json.gz`.

## Why this ran first

049's premise (PLAN step 8) is 038's no at 20 Hz. That no was priced by a lead with almost
nothing to buy: a 20 Hz game reaching 330 lines had 2.97 lines left in it. At 30 Hz `d3v18`
has about 81. The plan concluded the 20 Hz no is not evidence about 30 Hz and priced the
lever at about 2.5 h of games. This free look prices it for nothing first, as 038 itself did
at 20 Hz.

## What the stored games say

| | 30 Hz (`v39r`) |
|---|---|
| games reaching 330 | 486 of 500 |
| mean lines after 330 | 80.91 (median 99, censored at the 430 cap) |
| mean points after 330 | 460,637 |
| points per line at 39+ | 5,693 |
| mean lead at 330 | +2.34 rows |
| Tetris share of lines at 39+ | 0.307 |

Lead is 038's measure: column 0's height minus the mean of columns 1-9.

## What a row of lead is worth at 30 Hz

Fitted on the 486 games reaching 330, lead at 330 against points after 330. Four readings,
because the fitted slope is correlational and 37.9% of the 330 games are censored at the cap:

| reading | points a row | net, `t315_a` (1.30 rows, 13.8k) | net, `t300_a` (2.40 rows, 50.8k) |
|---|---|---|---|
| A all 486 games, correlational (+6,179, 95% -3,578..+15,356) | 6,179 | -5,768 | -35,971 |
| B dying games only (302), correlational (+15,418, 95% +3,329..+27,006) | 15,418 | +6,244 | -13,796 |
| C 038's causal conversion (0.685 lines a row, measured with the arms at 20 Hz) x 5,693 a line | 3,898 | -8,733 | -41,446 |
| D 038's causal points a row (2,308 at 20 Hz) rescaled by 30 Hz's 3.27x points a line | 7,540 | -3,998 | -32,703 |

The bar is a paired +15,000 a game. It needs 2.4 rows at reading A, 3.8 at C, 2.0 at D, 1.0 at
B. 038's cheap arm builds 1.30 rows and its strong arm 2.4: `t315_a` is short of the bar on
every reading but B, and B is the reading the causal experiment contradicts (038's arms built
lead on purpose and cleared 0.685 lines a row, not 2). Both arms score negative on A, C and D.
Even a free bonus, with the 13.8k-50.8k cost removed, would reach the bar at 2.5 rows on
readings A, B and D (+15.4k / +38.5k / +18.9k) but not on C (+9.7k), and 038's arms did not
build 2.5 rows inside the cost limit; the bonus is not free, so the 13.8k-50.8k comes back out.

Points a line after 330 is 5,693 at 30 Hz against 1,742 at 20 Hz (3.27x), so the room 049 was
written on is really there - 80.91 lines and 460,637 points after 330 - but a row of lead is
worth about a tenth of a line at 038's causal rate: a 2.5-row lead is 3.1% of the 81 lines
that follow.

## By 400 the lead is gone

Of the 370 games alive at both 330 and 400, mean lead falls **+2.42 -> -0.61 rows** (mean
change -3.03). Column 0's depth against its two neighbours falls with it, +1.28 rows at 330 to
+0.72 at 400, and the share of boards with column 0 four or more rows below both neighbours
drops 8.2% -> 1.1%. So the board a bonus would have prepared does not survive the 70 lines in
which `v39r`'s deaths are concentrated: the lead is spent before the lines that matter.

Those deaths do not look like well failures either. Of the 316 games that die before the cap,
186 die at 400-429 lines; on those final boards column 0 is **3.06 rows shorter** than columns
1-2 and the stack is a mountain peaking in the middle (mean heights 5.2 7.1 9.5 15.8 19.1 19.4
18.9 17.1 12.5 8.2 across columns 0-9), with a column at 2 rows or less in 39.8% of them
(47.8% at 3 or less; the lowest column is 0 in 106 of 186). A low column under a 19-row middle
is not a well the agent can Tetris into - the rows it would clear are already blocked - so the
open column at those deaths is a corpse, not an opportunity: at 19-20 rows of middle stack
there is no room to fill it row by row either.

## Decision: 049 is not run

Lead does not pay for itself at 30 Hz. The bar needs 2.4-3.8 rows at 30 Hz's conversion (1.0
only on the censoring-only reading), the one arm inside 038's cost limit builds 1.30, and the
strong arm's 2.4 rows cost 50.8k and are negative at every reading. The premise that made 049
worth 2.5 h - "30 Hz games have 81 lines left, so the lead has somewhere to go" - is true about
the room and false about the conversion: the room is there and a lead does not buy it.

What this does not touch: 30 Hz search (046), 30 Hz network swap (041's `n18`/`n29`) and the
20 Hz mid swap (047) stay closed. A hand-designed board bonus before 330 is now closed at both
formats (038 at 20 Hz, this at 30 Hz). The open 30 Hz ideas are teaching (048) and the 39+ mix,
which has no mechanism yet.

`freelook-analyse.py` prints every figure above from `freelook-30hz.json.gz`, including the
bootstrap intervals (seed 20261123, 4,000 resamples) and the four readings.

## Caveats

* Correlational, not causal, and 37.9% of the 330 games hit the 430 cap, which truncates the
  conversion for the games that did best. Reading B (dying games only) removes the censoring
  and is the most generous to 049; it is also the most confounded, since among dying games a
  bigger lead goes with a shorter stack. 038's arms are the causal evidence and they say 0.685
  lines a row at 20 Hz.
* The games are `v39r`'s (031's stored 30 Hz development set, mean 2,418,981, 184 of 500 at
  cap), not `d3v18`'s (mean 2,580,002, 228 of 500 at cap on probe B). `d3v18` is stronger and
  dies less, so its boards differ; only a causal arm could overturn this, not a better base.
* The 13.8k and 50.8k costs are 20 Hz figures and a 30 Hz game is more expensive, so the cost
  paid before 330 is if anything larger.
* 038's causal line is measured under the 20 Hz V39' on 20 Hz boards; it is imported here as
  the conversion that trades lead for lines, not the points.
