# Experiment 041 - predeclared bar and decisions

Committed before any 041 game. Written after timing.json (4 seeds a setting) and
before the first 500-game set.

## Bar

An arm beats base when BOTH hold, on 500 probe A seeds paired by seed:

1. mean score gain over base is at least +15,000;
2. the 95% bootstrap interval of that paired gain has its lower end above 0.

Five arms are tested against one base; there is no multiplicity correction inside this
set. The guard is a second set instead: a surviving arm replays on probe B (fresh 500)
under the same bar before any record attempt, so a probe-A fluctuation has to happen twice.

Secondary but reported whatever the score says: tetris share of lines and points per line
at bands 18 and 19-28 (039's baseline at 30 Hz: 78.9% / 72.2% and 4,704 / 5,734; their
84.5% / 82.4% and 4,970 / 6,356). A mix that moves while the score does not is a lead for
042, not a result on its own.

## Decisions fixed in advance

- A search arm (c18_d18, d3) passes: the 30 Hz early-band loss is the search; it goes to
  probe B and then, if it holds, to a record attempt on 012's held-out 1,000 at 30 Hz.
  040 (20 Hz, 230-329) moves further back or shrinks to its no-code arms, since 039 shows
  we already lead 230-329 at 30 Hz.
- A network arm (n18, n29) passes: the loss is the early/mid network; 042 turns to
  re-teaching those networks at 30 Hz (PLAN section 5, options A/B), with the same paired
  gain bar on probe A.
- Only the mix moves, no arm passes: the mix gap is not bought by either change at 500
  games; 040 shrinks to its no-code arms and 042's network route takes the mix numbers as
  its target.
- Nothing moves at all: the 30 Hz deficit needs a different lever than depth and networks.
  042 opens with option A (re-teach) against the mix numbers, and I say so in the next
  report rather than running more arms of this shape.
- v18 passes alone: read as 035's search plus 032's V18 together; c18_d18 is in the same
  table, so the separation is already visible.
- Any arm over 600 s a game in a real 500-game set: stop that arm and ask the owner before
  using it in a record attempt. (4-seed timings are all far below this.)

## What this experiment cannot say

It cannot say whether BetaTetris's own setting choice is fair to us (039's open point on
their low-aggression setting), and it does not touch the randomiser difference or the
comparison set - those stay 039's.
