# 051 predeclared: is the value's price of a remaining line wrong, and does the search act on it?

Written 2026-11-25 **before any code, any training and any game.** This file is the gate; it is
committed on its own so the bar predates the run (the 045 protocol slip, not repeated).

## The mechanism 048's free look left on the table

048 closed the *shape* question (does V39' misprice a rising middle?) and left a *slope*
question it did not ask. Measured this turn from 048's own stored output
(`experiments/048-30hz-late-reteach/freelook-30hz.json.gz`, 500 games, 115,546 decisions at
320+), scoring 320-399 boards before the cap warps them:

- V39' predicted remaining points fall **-1,802.1 a line** (n 87,031 decisions); the realised
  remaining points of the same decisions fall **-4,197.6 a line**.
- Among the 184 games that reach the 430 cap: **-1,777.6** against **-5,638.1** a line
  (n 35,953).

So the net may be pricing a remaining line at about two-fifths of what it is worth. 048 could
not see this: every one of its comparisons was matched on exact line count. Neither could 044
(targets from our own deeper search: a target-quality change, no slope correction), 036 (the
same recipe again), 042 B (V18's calibration, a different network and band) or 043 (capacity).
This is a mechanism none of the closed levers tested.

## Why the realised slope above is not yet evidence

It is survivorship: "remaining points" is conditioned on the game reaching the cap, and the
games alive at 340 that are counted are the ones that went on to survive. The clean measure is
**within one game and between two of its own decisions**: the points it actually earned between
decision i and decision j, against the drop in the net's value over the same stretch. Points
earned are a realised fact of that game; no later survival enters. That is measurement 1.

## What is measured (free look; no games, no training, CPUs only)

Reproduce 048's output first: 500 games, 488 reach 320, 184 at the cap, 3,174 high-middle
decisions (share 0.0275), matched-line bias +30,706.5 (95% +21,857..+39,447), capped-only
-32,229. If any of these move, stop: the base is not reproducible and nothing else is readable.

1. **Has slope, no survivorship.** For every consecutive pair of decisions in a game, the
   points earned between them and the net's value drop over the same stretch, both per line
   cleared. Segments with no line cleared measure the per-decision discount separately
   (0.99160 of remaining value, from 90,068 such segments, measured this turn) so it is not
   mistaken for the slope. Reported as points per line, paired by game, 95% bootstrap over games.
2. **Does the search act on it?** On 480 stored 320+ boards (240 at 39+ and 240 at 29-38, taken
   in seed order from 031's games), our own commit search ranks the same placements under the
   present V39' and under a V39' whose line slope is corrected to the measured realised one.
   Reported as the share of boards where rank 0 changes, and the mean points difference of the
   two rank-0 placements, priced at the game's own band multiplier.
3. **The ceiling, per game.** What the mix would be worth if every 39+ decision were made with
   the corrected slope: the share of those decisions where rank 0 changes and the corrected
   choice is a clear, times the band multiplier. This is the number that has to clear a bar.

## The gate, fixed here

**OPEN 051 (a re-teach with line-scaled targets, not a code bonus) if all three hold:**

- **(a) the slope gap is real and large:** within-game points per line exceed the net's value
  drop per line by at least **2,000 points a line** (about half the realised 4,198, so it cannot
  be the per-decision discount or noise), with a 95% interval above 0;
- **(b) the search acts on it:** rank 0 changes on at least **15%** of the 480 boards;
- **(c) it is worth the work:** the per-game ceiling of (3) is at least **+15,000 points**,
  the same bar 048/049/050 used.

**CLOSE 051 UNRUN otherwise**, and then the honest answer to the owner is that active
development has nothing left with a mechanism behind it: the records stand as the deliverable.

The implementing step, if it opens, is 042 A's recipe with targets rescaled so the slope is
right - not a hand-authored bonus term added to the net in native code. A hard-coded
"remaining lines x points" term is the 049/050 family and stays closed even if (a)-(c) pass.

Cost: one free look, CPU only, no GPU. 048's aggregation over the 500 stored games took 73 s of
one core this turn; the search arm of (2) is 960 searches at ~0.05 s a board.

Owner of the run: the lead. Bar fixed before any code exists.
