# 050 free look: is there a 39+ Tetris the agent declines?

Run 2026-11-23 before any arm was written. 031's 500 stored 30 Hz development games
(`experiments/031-v39-retuned-cap/games/development-v39r.json.gz`; mean 2,418,981 points,
407.05 lines, 486 reach 330, 184 at the 430 cap) replayed input for input through
`freelook-30hz.py`; no games played, no net, no ranking, both GPUs were chess-model's.
Raw output: `freelook-30hz.json.gz` (500 games, 103,411 decision rows).

A *decision* is one piece's spawn with 330+ lines already cleared. Reachable placements are
the search's own reach at the 30 Hz tap interval (2 frames) with the level's gravity rows
(`native.reachable`, `native.settle`); a placement is a four-line clear when `settle` reports
4 rows. The played placement is the reachable option whose settled visible board equals the
board at the next spawn.

## Why this ran first

The 39+ mix is the only 30 Hz room left that is worth real points on paper. Band
multipliers (4-column least squares of a game's score on its four bands' *base values*, a
clear worth 40/100/300/1200 for 1/2/3/4 rows; on these 500 games the fit reproduces the mean
to 54 pts, residual sd 11,566) put 30 Hz's 39+ at **46.01** against 34.88 for 29-38; Tetris
share of lines in 39+ is 0.3305 against 0.724 in 29-38. Raising the 39+ share at held band
lines is **+65,550** to 0.40 and **+159,828** to 0.50 on the 2,000-game mean
(`share-arithmetic.py`, run this turn on `runs/041/b_d3v18.jsonl`). 046 closed 30 Hz search as the route to it, and search
bonuses are the family 049 already lost. So the question is whether a *Tetris-specific*
premium has anything to buy. This free look prices it with no games.

## What the games say

Of 102,925 decisions where the played placement is identified:

| | count | share | a game |
|---|---|---|---|
| a four-line clear reachable at the spawn | 2,894 | 2.81% | 5.79 |
| a four-line clear actually played | 2,858 | 98.76% of the reachable | 5.72 |
| reachable and **declined** | 36 | 1.24% of the reachable | 0.07 |

Every one of the 2,894 reachable Tetrises needs an I: an I is the piece at all of them and at
none of the other 100,031 decisions. The declines are therefore I pieces, and what the agent
plays instead is a 0-row clear (30) or a 1-row clear (6).

**The 36 declines are almost all above the cap.** They sit at 426-429 lines (6 at 426, 19 at
427, 8 at 428, 3 at 429) in 29 games, and 33 of the 36 are in games that finish at 430-433
(27 of the 29 games capped). Of the 316 games that die below the cap, only 2 contain a single
declined Tetris; the ceiling for those two is 353 points a game over all 500. So the declines
are not a death-avoidance failure - they are what a game looks like in its last four lines
before the cap, where a Tetris no longer changes the outcome.

**Paying every declined Tetris in full is +4,234 points a game** (mean reward at those boards
58,800; bootstrap over games, seed 20261124, 4,000 resamples: 95% +2,705..+5,880). With the
capped games excluded it is +353. The bar for a 39+ premium was +15,000 a game; this is 28% of
it, and it prices no survival at all - it assumes the agent can put the I in the well at no
cost to the board it leaves.

## The second channel has no gap either

If the valued move were "have a well ready when the I comes", that readiness is already
there: a board one I away from a four-line clear occurs at 19,471 of 103,411 decisions
(18.8%), flat across the band (0.178 at 320-339, 0.171, 0.183, 0.196, 0.198, 0.216 at
420-439 - it does not decay as the game gets deeper). When an I does spawn on such a board the
agent plays the Tetris 2,858 times of 3,027 (94.4%). There is no readiness gap for a premium
to close.

## Decision: 050 is closed unrun

The 39+ Tetris premium is a hand-authored departure from true points - `native/value.hpp`'s
`clear_reward` already pays a level-39 Tetris its full 48,000 (1200 x (level+1)), so any
premium is added on top of an already-complete score. Its only channel buys 4,234 a game
against a 15,000 bar, 92% of that from games that have already reached the cap, and 353 when
the capped games are excluded. The other channel has nothing to close. This is the same family
as 049's column-0 bonus: the room is real on paper and the agent already takes it.

No `predeclared.md` is written; no arm is played. `freelook-30hz.py` regenerates the raw file:

```sh
PYTHONPATH=src .venv/bin/python experiments/050-39plus-tetris-premium/freelook-30hz.py out.json.gz
```

## Caveats

* The games are `v39r`'s (031's stored set), not `d3v18`'s (500 probe B, mean 2,580,002, 228 at
  cap). `d3v18` reaches the cap more often, so its share of declines above the cap is if
  anything larger, which makes the ceiling smaller, not larger.
* "Reachable" is the search's own reach at the tap interval, so a placement played later in
  the piece's life after a rotation the reach does not model would be counted as declined.
  The played-placement identification covers 102,925 of 103,411 decisions; the 486 it misses
  are game-final pieces.
* The ceiling values each declined Tetris at its own board's full clear reward and ignores the
  board it leaves. It is an upper bound on the premium, not an estimate of a run.
