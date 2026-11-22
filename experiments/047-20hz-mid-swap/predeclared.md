# Experiment 047 - predeclared bar and decisions

To be committed before any 047 game (the gate is a replay, the timing run is 28 games of one
setting, not evidence). Bar text is PLAN.md step 6, written in on 2026-11-22.

## Bar

`v29` (v36 with 030's V29 at 230-319) beats `v36` when BOTH hold, on the 500 probe A seeds
paired by seed against v36's stored probe A games
(`experiments/038-level39-20hz/games/v36-A.json.gz`, sha256 pinned):

1. paired mean score gain at least +25,000 per game;
2. the 95% bootstrap interval of that paired gain has its lower end above 0;
3. the 29-38 Tetris share of lines in the arm's own games is at least 0.05 above the stored
   probe A base's own share, which is **0.5927** (13.878 Tetrises of 93.666 band lines a
   game; `experiment041.band_style` on the 500 stored probe A games, command run 2026-11-22
   12:2x). The arm therefore needs at least 0.6427. The `comparison` set's 0.5865 is a
   different set of games and is not the number to compare with.

Both parts because the format's room is mix, not survival (039): a mix gain that costs total
points is not a gain. One arm, one base, no multiplicity correction.

## Decisions fixed in advance

- Pass (all three parts): the 20 Hz record agent's mid network changes to 030's V29 and the
  record attempt follows (gate, development 500 paired +15k, held-out 1,000 with the
  interval's lower end above 0). `comparison` is played once, only if it is a record.
- Gain at least +25,000 but the share part misses, or the share part holds but the gain is
  under +25,000: fail. Recorded, not quoted as a result.
- Flat or negative: fail. The 20 Hz mid network is closed with this search, and the next
  20 Hz idea has to come from teaching (042 A/C) or something new; 30 Hz continues regardless.
- Any arm over 350 s a game: reported with the number; it does not change the bar (PLAN
  section 7's replan trigger is 350 s at 20 Hz).
- One change only: the 230-319 network. Early (032's V18), late (031b's V39'), search and
  format are v36's, unchanged, and the module pins each file's sha256.

## What this experiment cannot say

It says nothing about 30 Hz (041's `n29` failed there on probe A: the same network under a
different search). It cannot separate "this network is better" from "this network suits 035's
20 Hz search"; a pass prices the swap for the record agent only.
