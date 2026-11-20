# Experiment 040 - predeclared bars and decisions (DRAFT)

**Draft, 2026-11-20. Not the protocol yet.** It becomes the protocol when committed with the
timing (section 3) filled in, before any probe A game of an arm. Every number below is fixed
by PLAN.md step 3 unless marked "draft choice", which the lead confirms or changes once,
before committing.

## 1. Bar (per arm)

An arm gains when BOTH hold, on 500 probe A seeds (14,200-14,699) paired by seed against
`v36`'s stored probe A games (`experiments/038-level39-20hz/games/v36-A.json.gz`, sha256
`a2309681...c93b`):

1. the paired mean score gain is at least **+15,000**;
2. the 95% bootstrap interval of that paired gain (`experiment012.paired`, 10,000
   resamples, RNG seed 12) has its **lower end above 0**.

Applied to complete 500-game sets only (`experiment040 table`; a partial set is printed with
no verdict). No multiplicity correction across arms; the guard is probe B and the record
attempt (PLAN section 5): a gaining arm is a screening result, never the record.

## 2. Gate (from the free look; rereview FIT TO COMMIT 2026-11-20 08:33)

PLAN's gate, fixed: if fewer than a third of the 176 deaths had a decision, within 4 pieces
of what the search already sees, at which another of the search's own top 8 placements kept
every next piece a place to go, `d4x` and `safe` are dropped. The free look reads the same
span from the death's side and counts pieces before the death (`GATE_PIECES` 4).

Free look (branch `HarmonChew/lw-f3d00c1ca6`, commit 42eae3d,
`experiments/040-wide-search-230-319/`), **from the free look; rereview FIT TO COMMIT 08:33**:

* danger share at 230-319 = 96,083 / 207,529 = **46.3%** (danger = max height 9 or more, or
  an I drought of 8 or more; the thresholds were not moved);
* deaths: **176 per 1,000** (102 at 230-319, 74 at 320-329);
* deaths with such a decision within 0 / 2 / 4 pieces before the death: **0 / 118 / 176 of 176** (all 7 piece
  types a reachable place; stricter two-ply version 0 / 71 / 163).

**Gate result: 176/176 (two-ply 163/176) is above a third, so `d4x` and `safe` stay in
scope.** Caveats carried from the free look: the RNG advances every frame, so "next pieces"
are the 7 types, not the stored sequence; one ply does not show a game would have lived
longer (the gate passes partly because the measure is weak); in 1 of the 176 deaths the
reach model disagreed with the engine. If the review changes these numbers, this section is
corrected before the commit; the gate verdict changes only if the count within 4 pieces falls
below 59 of 176.

## 3. Timing rule

Each arm is timed on the first 4 probe A seeds before its 500 (`experiment040 time`, one
process a game, `timing.json`). Over **350 s a game** (4-seed mean):

* `d3w` is cut to levels 34-38 (`deep3` [34, 38, 4, 4, 2]); the cut is timed on the same 4
  seeds, and if it is still over 350 s `d3w` is dropped (draft choice: PLAN does not say
  what follows a slow cut);
* `d3e` is dropped;
* `d4x` is narrowed (how is fixed when its native code is written, before its timing).

Lead decision (2026-11-20): the timing is taken at the load the 500 games run at. The 4
seeds are played 7 times each at 28 jobs (28 games at once) and the mean over those 28 game
times is compared with 350 s. PLAN's 350 s is a per-game budget at 28 jobs, and a 4-process
timing reads ~2.1-2.2x low (041: 119 s at 4 processes against 253-260 s at 28 jobs).
Fallback if the copies cannot be run: compare 2.2 x the 4-process mean with 350 s. The
timing runs only on an otherwise idle machine, after 041's runs have ended. Measured
seconds are filled in from `timing.json` when it has run:

| setting | deep3 played | 4-seed mean (s a game) | decision |
|---|---|---|---|
| base | [29, 1000, 2, 2, 2] | _to fill_ | reference |
| d3w | [29, 1000, 4, 4, 2] | _to fill_ | _full / cut / dropped_ |
| d3w cut (only if timed) | [34, 38, 4, 4, 2] | _to fill_ | |
| d3e | [18, 1000, 2, 2, 2] | _to fill_ | _kept / dropped_ |
| d4x | native, not written | - | - |
| safe | native, not written | - | - |

## 4. Combination and record attempt

* Two or more arms gain: the combined setting (every gaining arm) plays probe B
  (14,700-15,199) once. The setting for the record attempt is the best single arm or the
  combination, by total.
* Record attempt as PLAN section 5: gate, development (500; paired +15k, interval above 0),
  held-out (012's 1,000; interval's lower end above 0), against `v36`'s stored games.

## 5. Reported for every arm, whatever the bar says

From `experiment040 table` (`report`), arm and `v36` on the same seeds:

* deaths before 230 / at 230-319 / at 320-329 (and 330+, the rest);
* P(320) and P(39);
* Tetrises and singles, in all and by band (18, 19-28, 29-38, 39+);
* Tetris share of lines by band;
* points by band (paired, with 95% intervals);
* seconds a game.

`v36` on probe A, for reference (from the stored file): mean 1,934,860; deaths 7 / 44 / 38
(330+: 411); P(320) 0.898; P(39) 0.822; 62.0 Tetrises and 44.8 singles a game; Tetris share
85.7% / 80.4% / 59.3% / 2.6% by band.

## 6. Decisions fixed in advance (PLAN step 3)

* An arm gains and holds on held-out: a new 20 Hz record from search alone; play it on
  `comparison`.
* Deaths at 230-329 fall but the total does not gain: the trade is priced; stop working on
  survival at 230-319; 042 option B or C.
* `safe` gains as much as `d4x`: keep `safe`.
* `d3e` gains: depth below 29 is not exhausted; 042 option A with it in the search.
* Nothing gains: search is exhausted at this band with these networks; 042 option B, then C.
  With 037 and 038 this makes three 20 Hz experiments without a record (replan trigger 6).
