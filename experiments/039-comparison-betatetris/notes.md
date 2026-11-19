# Experiment 039 - notes: like-for-like comparison with BetaTetris (PLAN.md section 4; the `comparison` set was drawn at 6ac7b02 and used once per record agent per format - section 9)

Work of 2026-11-19, CPU only. No new seed was played: the only games are replays of stored
held-out record games (the gate and the 4-seed timing). `plan.md` and `predeclared.md` are
the owner's and are not written here. Code: `src/block_stack_ai/experiment039.py`
(`free-states`, `gate`, `timing`); BetaTetris's table by
[reference/derive.py](reference/derive.py); its randomiser by
[reference/gym_pieces.py](reference/gym_pieces.py). Native library `67d501e3...` (ABI 29),
engine `../block-stack` 4d46782 (clean), as recorded in each JSON.

## 0. How many start states can a new register set have? (`free_states.json`)

`python -m block_stack_ai.experiment039 free-states` (8 s). Of the 65,536 seeds, 30,720
distinct seed-erased start states exist on this engine.

| rule | start states used | free | what it means |
|---|---|---|---|
| the register's (`register.select_seeds`, SEEDS.md): no seed in any `experiments/*/seeds*.json` | 30,717 (19 files) | **3** (seeds 336/337, 17590/17591, 40234/40235) | the rule PLAN.md section 4 part 3 names ("used by no list") |
| 037's (`experiment037._identities_taken`): 029's training list, register screening + development, 012's held-out, 023's probe seeds | 22,776 | **7,944** | PLAN.md section 5's number |
| 037's, also excluding the register's confirmation set | 22,976 | 7,744 | confirmation (200) is spent (SEEDS.md) |

SEEDS.md's 803 was right when the register was drawn: the 10 seed files then held 29,917
start states, leaving 803; the register took 800 (3 left). Since then every new list
(029-036) was drawn inside already-used states, so the count is still 3.

The 7,944 are not unused. Each one is in at least one older list: 020's (7,057 of them),
024's (3,301), 022's (1,281), 021's (1,174), 018's (894), 013's (694), 012's non-held-out
part (494), 009's (397), 008's (373), the register's confirmation set (200) (a state can
be in several). These are 008-024's evaluation, development and training seeds, played by
agents long since replaced; 037's rule treated them as reusable for training, not as never
used.

So under the rule as written, **only 3 start states are free, fewer than 2,000: the
`comparison` set was not drawn** (task instruction: stop, report, do not relax the rule).
This is PLAN.md replan trigger 9 ("unused start states fall below 2,000"). Choosing what
`comparison` may reuse (for example 037's 7,944, which no agent since 024 has played) is
the owner's decision.

## 1. Format audit (no games)

Sources: ours, `src/block_stack_ai/limits.py`, `reach.py` (010), `../block-stack`
`core/src/game.cpp`, `rules.cpp`, `rng.cpp` (ruleset `classic_ntsc_double_killscreen`);
theirs, `~/projects/reference/betatetris-tablebase` (7c721f5): `src/game.h`, `src/tetris.h`,
`src/move_search.h`, `src/move_search_no_tmpl.h`, `python/evaluate.py`,
`python/tetris/tetris.h`, `python/tetris/setup.py`.

### The same in both

| item | ours | BetaTetris | 
|---|---|---|
| start | level 18, 0 lines, empty board | same (`--start-lines 0`; `GetLevelByLines`) |
| level table | 19 at 130 lines, +1 per 10 (engine `update_level`) | `lines < 130 ? 18 : lines/10 + 6`: same |
| gravity | 3 frames a row at 18, 2 at 19-28, 1 at 29+, counter reset at spawn, first drop on the 3rd/2nd/1st frame | `GetRow`/`IsDropFrame`: same frames |
| double killscreen | 2 rows a tick from level 39 | `kLevel39`: 2 rows a frame from 330 lines (level 39) |
| scoring | 40/100/300/1200 x (level after the clear + 1), uncapped | `ScoreFromLevel(post_level)`: same |
| cap | stop after the lock that makes lines >= 430; that clear scores at level 49 (up to 433 lines) | `lines_ >= kLineCap` after the clearing lock, `LINE_CAP=430`: same; their 30 Hz files have 1,983 of 5,001 Normal/high games at 430-433 |
| tap spacing | `round(60.0988/hz)`: 3 frames at 20 Hz, 2 at 30 Hz, first press on the first active frame | `Tap20Hz` <0,3,3,...>, `Tap30Hz` <0,2,2,...>: same |
| reaction | 18 frames (`round(300 x 60.0988/1000)`): commit at spawn without the preview, re-plan at frame 18 from the real state | `ADJ_DELAY=18`: initial placement without the next piece, adjust from frame max(18, end of the initial taps); at 20 Hz the initial taps (at most 5 shifts) end by frame 15, so the same |
| soft drop | none | none |
| points by band | by the level at the piece's spawn: the clear that crosses 130/230/330 counts in the lower band | transition columns hold the score after the crossing clear: same split |

Games that end at 429 lines are top-outs, not a rule: the next clear would end the game
anyway, so the 429th line is worth only that clear's points. Their 30 Hz Normal/high has
414 of 5,001 games ending at 429 (Normal/low 4,184), and 846 cap from 429; our `v39r`
held-out has 119 of 1,000 at 429.

### Differences that can move the score

| difference | ours | BetaTetris | direction (for us) | rough size | sizable without games? |
|---|---|---|---|---|---|
| randomiser | vanilla NES: the 16-bit LFSR advances every frame, so the sequence depends on the agent's timing; seed = 16-bit LFSR state, 30,720 distinct starts | TetrisGYM v5 seeded (`RNGGym`): 24-bit seed (16-bit LFSR + 8-bit counter), a fixed 4-19 LFSR steps a piece, independent of play; 5,001 seeds, the same list in all 12 files (seeds up to 16,776,181) | unknown | same piece-picking rule in both (`(state>>8 + count) & 7`, reroll on 7 or a repeat). On their 5,001 seeds x 1,100 pieces: I share 13.92%, I gaps >= 13 at 17.18 per 1,000 pieces, longest gap mean 34.5; the ideal NES chain (simulated, same size): 13.90%, 17.29, 33.4 (`reference/gym-pieces.json`). Ours on the stored held-out games: see below. Piece statistics agree; any score effect is below what these can show | **no** (only by playing both randomisers) |
| inputs: shift and rotate | separate timers: a rotation can follow a shift 1 frame later | one input slot every 3 (2) frames carries a shift and/or a rotation | for us | small; matters only for spins/tucks at 29+ | partly: count placements their rule forbids on stored boards (needs their move search built) |
| late inputs (tucks/spins) | any number of later presses (010's complete reach) | one tuck after the initial taps (`kDoubleTuckAllowed` false; the python env is built without `DOUBLE_TUCK`) | for us | small | partly, as above |
| lock in the hidden rows | allowed (NES; game over only when a locking piece overlaps) | a placement with cells above row 0 is a top-out | for us | tiny (only the last pieces of a dying game) | no |
| first piece | the engine's first-piece delay gives the first piece extra frames | none | for us | negligible (one piece a game) | yes, negligible |
| unknown-piece model | the search averages unknown pieces uniformly over 7 | the agent assumes the NES transition chain | agent, not format | - | - |

No rule difference found is worth ~20k in a known direction. The randomiser is the one
difference that **cannot be sized without games** (PLAN.md replan trigger 2 names this
case); the piece statistics above give no sign of a difference. The input differences all
favour us and are likely small; they could be bounded offline by building BetaTetris's
move search and counting how many of our stored placements it would not allow (not done).

## 2. BetaTetris's side (`reference/`)

Downloaded 2026-11-19 to `~/projects/reference/betatetris-stats-v1.0.0/` (out of git):
`short-stats.zip` 59,811,585 bytes, **sha256
`2610fbf54d301884ef7f5bee0eb2f5fe90e62a7746a579e2f5eeb22bdbebe383`**; `stats.json` sha256
`449b91cbb89f061e1f09f605a98e9b3e4068e8376868b10102c70af0ed5c09b8`. Derived with
`python3 -I reference/derive.py <zip> <stats.json> reference/` into
[reference/betatetris-18f.json](reference/betatetris-18f.json) and
[reference/betatetris-18f.md](reference/betatetris-18f.md). Each file has 5,001 games;
columns seed, score at 130 / 230 / 330 lines, final score, lines, clear history (the
history sums to the lines in every row). Each file's mean and sd (population sd) equal
`stats.json`'s to the last digit, which also fixes `stats.json`'s order: index 0-2 Normal
low/mid/high, 3-5 Aggro low/mid/high. Percentiles are numpy's linear; sd below is ddof 1.

| setting | mean | vs Normal/high | sd | p1 | p5 | p10 | p50 | p90 | p99 | lines | reach 130 | reach 230 | reach 330 | 18 | 19-28 | 29-38 | 39+ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 Hz Normal/low | 1,810,392 | -69,450 | 174,125 | 1,168,540 | 1,500,500 | 1,642,460 | 1,839,180 | 1,976,920 | 2,072,820 | 332.5 | 99.98% | 99.42% | 89.72% | 599,774 | 597,872 | 600,938 | 11,808 |
| 20 Hz Normal/mid | 1,853,662 | -26,180 | 202,426 | 1,096,120 | 1,425,020 | 1,641,720 | 1,894,860 | 2,042,760 | 2,136,540 | 328.5 | 99.96% | 99.02% | 83.50% | 612,322 | 613,062 | 620,298 | 7,979 |
| **20 Hz Normal/high** | **1,879,842** | 0 | 247,958 | 797,440 | 1,391,940 | 1,587,460 | 1,938,860 | 2,094,280 | 2,198,780 | 323.7 | 99.56% | 98.28% | 74.89% | 644,565 | 619,315 | 609,610 | 6,352 |
| 20 Hz Aggro/low | 1,714,107 | -165,735 | 504,167 | 118,940 | 496,280 | 901,360 | 1,912,880 | 2,135,820 | 2,257,660 | 291.2 | 93.28% | 85.94% | 55.71% | 650,269 | 568,973 | 490,007 | 4,857 |
| 20 Hz Aggro/mid | 1,424,522 | -455,320 | 650,895 | 49,020 | 194,560 | 376,200 | 1,589,880 | 2,123,220 | 2,267,480 | 245.3 | 82.22% | 67.21% | 33.65% | 616,995 | 468,129 | 336,773 | 2,625 |
| 20 Hz Aggro/high | 779,068 | -1,100,774 | 590,429 | 4,180 | 69,160 | 119,700 | 622,820 | 1,711,960 | 2,193,200 | 141.6 | 48.13% | 22.70% | 5.36% | 497,081 | 204,424 | 77,150 | 414 |
| 30 Hz Normal/low | 2,094,992 | -367,247 | 136,959 | 1,615,800 | 1,893,200 | 1,951,980 | 2,109,280 | 2,237,680 | 2,336,220 | 423.6 | 100.00% | 99.90% | 98.60% | 621,414 | 529,945 | 745,148 | 198,485 |
| 30 Hz Normal/mid | 2,429,033 | -33,206 | 280,080 | 1,384,540 | 1,962,360 | 2,086,020 | 2,484,460 | 2,720,800 | 2,864,840 | 409.6 | 99.96% | 99.62% | 97.04% | 630,639 | 608,372 | 772,326 | 417,695 |
| **30 Hz Normal/high** | **2,462,239** | 0 | 343,727 | 1,173,840 | 1,897,580 | 2,083,880 | 2,533,200 | 2,796,900 | 2,977,080 | 401.7 | 99.80% | 98.94% | 94.48% | 652,008 | 631,569 | 772,235 | 406,427 |
| 30 Hz Aggro/low | 2,224,121 | -238,118 | 679,645 | 152,000 | 587,320 | 1,093,700 | 2,463,560 | 2,813,900 | 3,004,060 | 361.7 | 94.72% | 88.62% | 77.22% | 660,743 | 592,693 | 653,865 | 316,820 |
| 30 Hz Aggro/mid | 1,885,780 | -576,459 | 861,601 | 68,400 | 269,800 | 510,340 | 2,176,740 | 2,797,000 | 3,013,680 | 309.2 | 86.74% | 73.95% | 56.71% | 637,944 | 516,293 | 506,459 | 225,084 |
| 30 Hz Aggro/high | 958,123 | -1,504,116 | 763,448 | 23,560 | 91,960 | 161,500 | 734,540 | 2,222,320 | 2,891,900 | 168.1 | 55.49% | 27.35% | 12.44% | 530,076 | 246,089 | 138,190 | 43,768 |

PLAN.md's claim **holds**: Normal/high has the best mean at both speeds; the nearest is
Normal/mid (-26,180 at 20 Hz, -33,206 at 30 Hz). PLAN.md's Normal/high rows (mean, median,
lines, reach 230/330, sd, p1-p99) match these files.

For reference, our record agents' stored held-out games (012's 1,000 seeds, computed the
same way; not a like-for-like comparison):

| | mean | sd | p1 | p5 | p10 | p50 | p90 | p99 | lines | reach 130 | reach 230 | reach 330 | 18 | 19-28 | 29-38 | 39+ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `v36`, 20 Hz | 1,915,044 | 239,020 | 707,432 | 1,441,743 | 1,710,414 | 1,967,400 | 2,105,130 | 2,199,272 | 325.8 | 99.7% | 98.7% | 81.1% | 655,348 | 623,097 | 631,265 | 5,334 |
| `v39r`, 30 Hz | 2,409,955 | 306,781 | 1,228,288 | 1,916,680 | 2,038,510 | 2,472,160 | 2,712,062 | 2,866,697 | 406.0 | 99.8% | 99.1% | 96.7% | 617,782 | 570,403 | 779,322 | 442,447 |

(PLAN.md's percentiles for these differ by a few hundred points, from another percentile
method; its sd is the population sd.)

## 3. Our side: the `comparison` set

Not drawn: 3 free start states (part 0). No register file was changed.

## 4. Gate and timing

**Gate (`wiring_check.json`): 56 of 56 matched.** `python -m block_stack_ai.experiment039
gate --jobs 28`, 2026-11-19 11:51-11:55 (+08): the first 28 stored held-out games of `v36`
(036's `heldout-v36.json.gz`, 20 Hz, 035's search, 036's three networks) and of `v39r`
(031's `heldout-v39r.json.gz`, 30 Hz, 027's search) re-played input for input on native
library `67d501e3...` (ABI 29), engine 4d46782. The version stamp says `dirty`: the run
was before `experiment039.py` was committed (the committed file is the one that ran).

**Timing (`timing.json`)**, `experiment039 timing --jobs 4`, 2026-11-19 11:48-11:50, load
average ~3.7 from other work at the start. There is no `comparison` set, so the 4 seeds are
the first 4 of 012's held-out set (61737, 24534, 27806, 55213): replays of stored games,
all 8 matched, no new outcome seen.

| agent | 4 processes (`timing`) | 28 processes (the gate, 28 games) | stored held-out games (`decision_seconds`, as recorded when played) | PLAN.md's figure |
|---|---|---|---|---|
| `v36`, 20 Hz | **97.6 s a game** (83-104) | 186.2 s (max 195) | 172.8 mean over 1,000 | 173 s |
| `v39r`, 30 Hz | **41.5 s a game** (41-42) | 71.9 s (max 77) | 237.8 mean over 1,000 | 238 s |

At 28 processes `v39r` now takes 72 s a game against the 238 s its stored games recorded
(3.3 times faster; PLAN.md expected the float32 network might help). The two `v36` figures
at 28 processes (186 s now, 173 s stored) are close. A `comparison` run of 2,000 games at 28 workers would
take about 2,000 x 186 / 28 = 3.7 h for `v36` and 2,000 x 72 / 28 = 1.4 h for `v39r` (PLAN.md:
3.4 h and 4.7 h).

**Our randomiser's piece statistics** (`our_pieces.py`, `our-pieces.json`; the stored
held-out games replayed on the engine, 840,885 pieces for `v36`, 1,037,728 for `v39r`):
I share 13.89% / 13.92%, repeats 4.07% / 4.00%, I gaps of 13 or more 17.12 / 17.13 per
1,000 pieces, of 20 or more 5.11 / 5.14. TetrisGYM on BetaTetris's seeds: 13.92%, 4.10%,
17.18, 5.07; the ideal chain: 13.90%, 4.03%, 17.29, 5.23. The two randomisers deal the same
piece statistics within noise; whether particular sequences favour one agent is the part
that cannot be sized without games.

## Anything that contradicts PLAN.md

1. **Section 5 / section 4 part 3: "7,944 are unused by any list" is wrong.** Under the
   register's rule (no seed file holds the start state) 3 are free. The 7,944 are free
   only under 037's narrower rule; all of them are in 008-024's lists or the spent
   confirmation set. The `comparison` set cannot be drawn as written; this is replan
   trigger 9 and needs the owner's decision on which used states may be reused.
2. **Section 4 compute: `v39r` is not 238 s a game.** On this build it is 71.9 s at 28
   processes (41.5 s at 4), so `comparison` at 30 Hz is ~1.4 h, not ~4.7 h. `v36` is 186 s
   at 28 processes (PLAN.md 173 s; ~3.7 h, not ~3.4 h).
3. Section 1: Normal/high as the best setting at both speeds, and its numbers, are
   confirmed. Section 8's question on the randomiser: the v1.0.0 files' seeds are 24-bit
   TetrisGYM seeds (up to 16,776,181), consistent with `--gym-rng`; the files themselves do
   not name the flag.
4. Section 4 part 1 lists the cap as a possible difference ("their median is 429"): the
   cap rule is the same in both; the 429s are top-outs at 429 lines in both agents' games.
5. Replan trigger 2: no rule difference of known size above ~20k was found, but the
   randomiser cannot be sized without games (the trigger's second case).

## Checks

Unit suite before the code commit (2026-11-19, CPU): 651 passed, 1 skipped (current engine,
including the 2 new `tests/test_experiment039.py` tests), 164 passed on the older engine
source. Not done: the README index row (the experiment is not finished), any game on a new
seed.

## 5. Were the 7,744 in the record agents' training? (`training_overlap.json`)

Read-only check, 2026-11-19, no game played, register rule unchanged.
`PYTHONPATH=src .venv/bin/python experiments/039-comparison-betatetris/training_overlap.py`
(10 s; script committed at 46dd639, the json's `dirty` stamp is the uncommitted json
itself). Candidates: the 7,744 start states free under 037's rule minus the register's
confirmation set (part 0), counted by start state (`experiment020._identity`).

A network has seen every game its warm-start chain was fitted on, so each list below is the
chain back to the first fit (each sweep's `sweepK.json` "from", checked in the script):

* `v36` (`036/decision.json`): early 036/stage2 sweep 2 <- sweep 1 <- 032 sweep 9 <- 032
  sweeps 1-8 <- v15; mid 036/stage3 sweep 1 <- 036/stage1 sweep 7 <- 1-6 <- 034 sweep 10 <-
  1-9 <- 033 sweep 6 <- 1-5 <- 030 sweep 8 <- 1-7 <- v15; late 031 sweep 5.
* `v39r` (030 `chosen.json`, 031 `chosen_031b.json`, `register/frozen/v15.json`): v15
  (023 sweep 15) below 230, 030 sweep 8, 031 sweep 5 (<- 1-4 <- 029/t2 sweep 8 <- 1-7 <- v15).
* v15: 023 sweep 15 <- sweeps 1-14 <- 020's `value_round0.bin`.

What each fit used (the experiments' own `training_parts` / `round_seeds`): 029-036 sweep K
fits round 0 without its first 30/40 check seeds and own rounds max(1, K-3)..K-1, so a chain
to sweep N has fitted round 0 (minus check seeds) and rounds 1..N-1, all from 029's training
list. 036 replayed no older stored games: every round was played fresh on its slice of 029's
list. 023 did replay stored games: its sweeps fit 500,000 boards of **020's round 0 games
0-17,999** (015's agent; `config.json` "base") plus its own play rounds 1-14 (sweep records'
`play_rounds`; sweeps 1-11 record only board counts, each matching one stored play round). 020's `value_round0.bin` fit the same round 0 games 0-17,999
(`fit_round0.json`; games 18,000-19,999 were its check).

| source list (fitted) | seeds | candidate states in it | in the chain of |
|---|---|---|---|
| 020 round 0 games 0-17,999 (020 `seeds.json` `train_seeds["0"][:18000]`) | 18,000 | **4,637** | both |
| 023 play rounds 1-14 (023 `seeds.json` `play_seeds`) | 28,000 | 0 | both |
| 029/t2 rounds 0-7, 030 rounds 0-7, 031 rounds 0-4 (029's training list) | 4,590 | 0 | both |
| 032 rounds 0-8, 033 0-5, 034 0-9, 036 stage 1 0-6 / stage 2 0-1 / stage 3 0 (029's list) | 7,960 | 0 | `v36` |

| | candidate states |
|---|---|
| candidates | 7,744 |
| in `v36`'s training | 4,637 |
| in `v39r`'s training | 4,637 |
| in both | 4,637 |
| in neither (**unseen by both agents**) | **3,107** |

All of the overlap is 020's round 0: 029-036's lists are 029's training list, which 037's
rule already excludes, and 023's play rounds hold no candidate state. Counting only training
games that left a board in the stored fit data (`runs/0xx-data`) gives the same numbers.
The 4,637 were seen only at the root of both chains (a fresh network fitted on 015's agent's
games, then 15 + 8-17 warm-started sweeps on other games), never by the agents' own play.

Of the 3,107 unseen: 501 are in 020's round 0 check games 18,000-19,999 and 200 are 020's dev
seeds (used for checks and choices, not fitted); by older list (a state can be in several):
020 2,420, 024 1,239, 022 1,166, 021 1,126, 018 894, 013 694, 012 (not held-out) 494, 009
397, 008 373. 3,107 is above 2,000, so the json does not list them; the script derives them.

Files: `experiments/020-value-net/seeds.json`, `fit_round0.json`,
`runs/020-data/round0/{data.json,boards.npz}`; `experiments/023-self-taught-value/
{config.json,seeds.json,sweep1-15.json}`, `runs/023-data/{base_train.npz,playR/}`;
029-034's and 036's `seeds.json` and `sweepK.json`, `runs/029-036-data/roundK.npz`;
`036/decision.json`, `031/chosen_031b.json`, `030/chosen.json`,
`register/frozen/v15.json`, `register/seeds.json`; `src/block_stack_ai/experiment020.py`,
`023`, `029`-`034`, `036` (`fit_round`, `sweep`, `training_parts`, `round_seeds`).

## 6. Run and table tooling (`play`, `table`; no new seed played)

2026-11-19, CPU only. `experiment039 play --agent {v36,v39r} --seeds FILE --jobs N --out
FILE [--limit n]` plays each listed start state once through the gate's own game (`_job`)
and appends one JSONL record a game (fields in the module docstring; no inputs stored, the
initial and final state hashes are). Re-running skips seeds already in `--out`; one
progress line per 25 games. `experiment039 table --ours FILE... --betatetris
reference/betatetris-18f.json --out FILE` computes the part-2 columns for our records
(the same definitions as `reference/derive.py`) and, against every BetaTetris setting of
the agent's speed, the difference of means with a 95% interval (10,000 resamples, RNG
seed 12). The reference file holds BetaTetris's means and standard errors, not their
games, so `experiment036.bootstrap_difference` could not be reused as is: the adapted
`bootstrap_vs_reference` resamples our games the same way and draws their mean from a
normal with their se. If the interval should resample their games too, their per-game
scores need deriving from `short-stats.zip` (not in git).

Smoke check: `play` on the first 2 of 012's held-out seeds (61737, 24534) for each agent,
`--jobs 2`, games that both agents' stored held-out records already hold, so no new seed
was played. All 4 records equal the stored games in score, lines, level, points by band
and the initial and final state hashes (`v36` 1,651,380 / 1,928,300, ~81 s a game;
`v39r` 2,596,660 / 2,413,860, ~39 s). A re-run played 0. The records were kept in the
scratch directory, not committed.

Unit suite before this commit (2026-11-19, CPU, PLAN.md section 2's two commands): 656
passed, 1 skipped (current engine, including the 5 new `tests/test_experiment039.py`
tests), 164 passed on the older engine source.

## 7. Where the early band deficit comes from (`band_deficit.json`)

Read-only, 2026-11-19, no game played. `python3 -I
experiments/039-comparison-betatetris/band_deficit.py runs/039/v39r-comparison.jsonl`
(the `comparison` run of `v39r` at 30 Hz: 2,000 games, 2,000 distinct seeds, seeds file
`cdf86c0a...`, engine 4d46782 and fallgorithm 1af49b9 both clean, every tap check passed;
records sha256 `c84d3d82...`). Means are over all 2,000 games (a game that never reaches a
band adds 0), as BetaTetris's band means are. **Checks: 0 of 2,000 rows fail** (clears
weighted 1/2/3/4 equal lines; band clears sum to the clear totals; each band's lines end at
130-133 / 230-233 / 330-333 if the game passed that threshold, else at the game's lines;
bands sum to the score; band 18's points are 19 x its clears' base values plus one base
value for the clear that crosses 130; every band's points lie within its multiplier range).

Ours (clears are mean counts a game; T/clears and T/lines are the tetris share of clears
and of lines):

| band | reach | points | lines | singles | doubles | triples | tetrises | T/clears | T/lines | points/line |
|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 100.00% | 616,799 | 131.13 | 16.23 | 4.21 | 1.01 | 25.87 | 54.7% | 78.9% | 4,704 |
| 19-28 | 99.70% | 569,116 | 99.25 | 15.49 | 4.52 | 1.02 | 17.92 | 46.0% | 72.2% | 5,734 |
| 29-38 | 98.65% | 776,695 | 98.00 | 15.68 | 4.45 | 1.36 | 17.33 | 44.6% | 70.7% | 7,926 |
| 39+ | 96.75% | 438,592 | 77.03 | 28.80 | 8.34 | 2.71 | 5.86 | 12.8% | 30.4% | 5,694 |
| overall | | 2,401,203 | 405.41 | 76.20 | 21.52 | 6.09 | 66.97 | 39.2% | 66.1% | 5,923 |

Against BetaTetris. Their file has band points, total lines and reach 130/230/330, but **no
lines per band and no clear mix**, so their band lines are only bounded from reach (a game
that passed threshold t ends the band at t..t+3 lines, one that did not ends below t), and
their points per line is band points over those bounds. "points/line part" is our lines x
(our points/line - theirs): the part of the difference that points per line accounts for,
over their bounds.

| vs | band | their points | ours - theirs | their lines (bounds) | lines diff | their points/line | points/line part |
|---|---|---|---|---|---|---|---|
| Normal/high | 18 | 652,008 | **-35,208** | 129.7-133.0 | -1.9 .. +1.4 | 4,903-5,025 | -42,183 .. -26,070 |
| Normal/high | 19-28 | 631,569 | **-62,453** | 95.7-103.2 | -4.0 .. +3.6 | 6,119-6,600 | -85,968 .. -38,183 |
| Normal/high | 29-38 | 772,235 | +4,460 | 89.1-104.1 | -6.1 .. +8.9 | 7,418-8,668 | -72,789 .. +49,722 |
| Normal/high | 39+ | 406,427 | +32,165 | 69.0-79.7 | -2.7 .. +8.1 | 5,100-5,894 | -15,409 .. +45,748 |
| Normal/high | overall | 2,462,239 | -61,036 | 401.7 | +3.7 | 6,129 | |
| Normal/mid | 18 | 630,639 | -13,840 | 129.9-133.0 | -1.9 .. +1.2 | 4,742-4,853 | -19,566 .. -4,971 |
| Normal/mid | 19-28 | 608,372 | -39,256 | 96.6-103.0 | -3.8 .. +2.7 | 5,904-6,300 | -56,148 .. -16,903 |
| Normal/mid | 29-38 | 772,326 | +4,369 | 93.2-103.3 | -5.3 .. +4.8 | 7,476-8,288 | -35,544 .. +44,109 |
| Normal/mid | 39+ | 417,695 | +20,897 | 76.7-83.4 | -6.4 .. +0.3 | 5,008-5,447 | +19,001 .. +52,784 |
| Normal/mid | overall | 2,429,033 | -27,831 | 409.6 | -4.2 | 5,931 | |

**Answer: the early deficit is points per line, not lines.** At level 18 both agents reach
130 in nearly every game (ours 100%, theirs 99.8%), so both play 130-133 lines there; our
131.1 is within 2 lines of theirs either way, worth at most ~10k at ~5,000 a line, while
the 35,208 deficit needs our 4,704 points a line against their 4,903-5,025. At level 18 a
line is worth 5,700 in a tetris and ~940 in our mix of singles, doubles and triples, so if
their non-tetris clears were like ours they put about 83-86% of their lines into tetrises
against our 78.9% (an inference: their clear mix is not in the file). At 19-28 the lines
difference is bounded to -4.0..+3.6 (both reach 230 in ~99% of games), at most ~25k, while
points per line (ours 5,734 against their 6,119-6,600; our tetris share of lines 72.2%)
accounts for 38k-86k of the 62,453. So in both early bands we play the same lines and burn
more of them in singles and doubles (16 singles and 4 doubles a game in each band). From 29
on the bounds on their lines are too wide to split the difference; our gain at 39+ comes
from reaching 330 more often (96.75% against 94.48%) rather than from scoring well there
(only 12.8% of our 39+ clears are tetrises). What the reference cannot tell us: their
lines per band, their clears by type in any band, and so whether their higher points per
line is more tetrises or the same tetrises at a different level mix within 19-28; only
their per-game clear history in `short-stats.zip` (not in git, not split by band in
`derive.py`) could answer that.

## 8. BetaTetris's clear mix by band, measured (`clear_mix.json`)

Read-only, 2026-11-19, no game played. `python3 -I
experiments/039-comparison-betatetris/clear_mix.py <short-stats.zip> --ours
30=runs/039/v39r-comparison.jsonl --ours 20=runs/039/v36-comparison.jsonl` (zip sha256
`2610fbf5...`, checked by the script). Section 7 could only bound BetaTetris's lines per
band and had to infer its clear mix; this replays every game's clear `history` (parsed as
`reference/derive.py` does: `:` then one digit 1-4 per clear) from 0 lines at level 18. A
clear's band is set by the lines before it (the band of its piece's spawn level, as our
`band_clears`), and it scores base x (level after the clear + 1), level 18 below 130 lines
and 19 + (lines - 130) // 10 from there.

**Decoding: every game decodes exactly.** Inclusion rule: a game is kept only if the replay
reproduces all five of its CSV numbers - lines, final score, and s130/s230/s330. All 12
settings at 20 and 30 Hz (normal and aggro, low/mid/high), 5,001 games each: **60,012
parsed, 60,012 included, 0 excluded.** Their band points therefore equal derive.py's
(e.g. 30 Hz Normal/high 652,008 / 631,569 / 772,235 / 406,427).

Ours: v39r's 30 Hz run (2,000 rows, records sha256 `c84d3d82...`, the file section 7 read)
and **v36's 20 Hz run read while still playing: 81 of 2,000 rows** (the bytes read hash to
`53af61ba...`; fallgorithm 5a3951c, engine 4d46782, both clean; no partial line). The 20 Hz
comparison is a progress look, not a result: its overall standard error is ~29,600 points
and the 19-28 / 29-38 band points' are ~11,500 / ~19,700.

Clears are mean counts a game; T/lines is the tetris share of lines; points/line is mean
band points over mean band lines. Means are over all games (0 for a band not reached).

### 30 Hz

| who | band | reach | points | lines | singles | doubles | triples | tetrises | T/lines | points/line |
|---|---|---|---|---|---|---|---|---|---|---|
| BT Normal/high | 18 | 100.00% | 652,008 | 131.19 | 11.94 | 2.99 | 0.82 | 27.70 | 84.5% | 4,970 |
| BT Normal/high | 19-28 | 99.80% | 631,569 | 99.37 | 11.52 | 2.45 | 0.34 | 20.48 | 82.4% | 6,356 |
| BT Normal/high | 29-38 | 98.94% | 772,235 | 96.83 | 15.81 | 4.45 | 0.89 | 17.36 | 71.7% | 7,975 |
| BT Normal/high | 39+ | 94.48% | 406,427 | 74.35 | 29.39 | 8.59 | 2.13 | 5.35 | 28.8% | 5,467 |
| BT Normal/high | overall | | 2,462,239 | 401.74 | 68.66 | 18.49 | 4.19 | 70.88 | 70.6% | 6,129 |
| BT Normal/mid | 18 | 100.00% | 630,639 | 131.32 | 13.81 | 3.72 | 1.35 | 26.51 | 80.7% | 4,802 |
| BT Normal/mid | 19-28 | 99.96% | 608,372 | 99.68 | 13.89 | 3.16 | 0.48 | 19.51 | 78.3% | 6,103 |
| BT Normal/mid | 29-38 | 99.62% | 772,326 | 98.24 | 16.32 | 4.75 | 1.11 | 17.27 | 70.3% | 7,861 |
| BT Normal/mid | 39+ | 97.04% | 417,695 | 80.31 | 32.81 | 9.59 | 2.43 | 5.26 | 26.2% | 5,201 |
| BT Normal/mid | overall | | 2,429,033 | 409.57 | 76.83 | 21.21 | 5.38 | 68.54 | 66.9% | 5,931 |
| v39r (2,000) | 18 | 100.00% | 616,799 | 131.13 | 16.23 | 4.21 | 1.01 | 25.87 | 78.9% | 4,704 |
| v39r | 19-28 | 99.70% | 569,116 | 99.25 | 15.49 | 4.52 | 1.02 | 17.92 | 72.2% | 5,734 |
| v39r | 29-38 | 98.65% | 776,695 | 98.00 | 15.68 | 4.45 | 1.36 | 17.33 | 70.7% | 7,926 |
| v39r | 39+ | 96.75% | 438,592 | 77.03 | 28.80 | 8.34 | 2.71 | 5.86 | 30.4% | 5,694 |
| v39r | overall | | 2,401,203 | 405.41 | 76.20 | 21.52 | 6.09 | 66.97 | 66.1% | 5,923 |

v39r minus BetaTetris. The points difference splits exactly into a lines part (lines diff x
their points/line) and a points-per-line part (our lines x points/line diff):

| vs | band | points | lines | T/lines | points/line | lines part | points/line part |
|---|---|---|---|---|---|---|---|
| Normal/high | 18 | -35,208 | -0.06 | -5.5 pp | -266 | -316 | **-34,892** |
| Normal/high | 19-28 | -62,453 | -0.12 | -10.2 pp | -621 | -775 | **-61,679** |
| Normal/high | 29-38 | +4,460 | +1.17 | -1.0 pp | -50 | +9,335 | -4,875 |
| Normal/high | 39+ | +32,165 | +2.68 | +1.6 pp | +227 | +14,675 | +17,491 |
| Normal/high | overall | -61,036 | +3.67 | -4.5 pp | -206 | +22,490 | -83,526 |
| Normal/mid | 18 | -13,840 | -0.20 | -1.8 pp | -98 | -946 | -12,894 |
| Normal/mid | 19-28 | -39,256 | -0.43 | -6.1 pp | -369 | -2,636 | -36,621 |
| Normal/mid | 29-38 | +4,369 | -0.25 | +0.4 pp | +64 | -1,944 | +6,313 |
| Normal/mid | 39+ | +20,897 | -3.28 | +4.2 pp | +493 | -17,063 | +37,960 |
| Normal/mid | overall | -27,831 | -4.16 | -0.9 pp | -8 | -24,654 | -3,177 |

### 20 Hz (an 81-game partial read at the time; the full 2,000 rows are section 9)

| who | band | reach | points | lines | singles | doubles | triples | tetrises | T/lines | points/line |
|---|---|---|---|---|---|---|---|---|---|---|
| BT Normal/high | 18 | 100.00% | 644,565 | 131.09 | 13.15 | 3.10 | 0.81 | 27.33 | 83.4% | 4,917 |
| BT Normal/high | 19-28 | 99.56% | 619,315 | 98.77 | 11.72 | 2.76 | 0.49 | 20.02 | 81.1% | 6,270 |
| BT Normal/high | 29-38 | 98.28% | 609,610 | 90.60 | 22.09 | 6.44 | 1.16 | 13.04 | 57.6% | 6,729 |
| BT Normal/high | 39+ | 74.89% | 6,352 | 3.20 | 2.24 | 0.39 | 0.04 | 0.02 | 1.9% | 1,984 |
| BT Normal/high | overall | | 1,879,842 | 323.66 | 49.20 | 12.70 | 2.50 | 60.39 | 74.6% | 5,808 |
| BT Normal/mid | 18 | 100.00% | 612,322 | 131.33 | 15.17 | 4.42 | 1.78 | 25.49 | 77.6% | 4,663 |
| BT Normal/mid | 19-28 | 99.96% | 613,062 | 99.38 | 12.89 | 2.88 | 0.58 | 19.75 | 79.5% | 6,169 |
| BT Normal/mid | 29-38 | 99.02% | 620,298 | 93.79 | 23.21 | 6.95 | 1.38 | 13.13 | 56.0% | 6,614 |
| BT Normal/mid | 39+ | 83.50% | 7,979 | 4.01 | 2.83 | 0.49 | 0.04 | 0.02 | 2.0% | 1,988 |
| BT Normal/mid | overall | | 1,853,662 | 328.50 | 54.10 | 14.74 | 3.79 | 58.39 | 71.1% | 5,643 |
| v36 (81 of 2,000) | 18 | 100.00% | 655,237 | 131.31 | 12.47 | 2.69 | 0.62 | 27.90 | 85.0% | 4,990 |
| v36 | 19-28 | 100.00% | 612,614 | 98.36 | 10.99 | 2.81 | 1.02 | 19.67 | 80.0% | 6,228 |
| v36 | 29-38 | 97.53% | 648,649 | 93.19 | 20.46 | 6.43 | 1.42 | 13.90 | 59.7% | 6,961 |
| v36 | 39+ | 79.01% | 3,358 | 1.88 | 1.17 | 0.33 | 0.01 | 0.00 | 0.0% | 1,789 |
| v36 | overall | | 1,919,859 | 324.73 | 45.09 | 12.27 | 3.07 | 61.47 | 75.7% | 5,912 |

| vs | band | points | lines | T/lines | points/line | lines part | points/line part |
|---|---|---|---|---|---|---|---|
| Normal/high | 18 | +10,672 | +0.22 | +1.6 pp | +73 | +1,061 | +9,611 |
| Normal/high | 19-28 | -6,700 | -0.41 | -1.1 pp | -42 | -2,575 | -4,126 |
| Normal/high | 29-38 | +39,039 | +2.59 | +2.1 pp | +232 | +17,423 | +21,616 |
| Normal/high | 39+ | -2,994 | -1.32 | -1.9 pp | -195 | -2,628 | -366 |
| Normal/high | overall | +40,017 | +1.07 | +1.1 pp | +104 | +6,217 | +33,801 |
| Normal/mid | overall | +66,197 | -3.78 | +4.6 pp | +269 | -21,309 | +87,506 |

The other eight settings (normal/low and aggro/low/mid/high at both formats) are in
`clear_mix.json` with the same fields, plus the standard error of every band's mean
points and lines.

**Answer: section 7's inference holds, now measured.** At 30 Hz against Normal/high, v39r
plays the same lines in each early band (131.13 against 131.19 at 18, 99.25 against 99.37
at 19-28; lines standard errors 0.07 / 0.17 ours, 0.05 / 0.10 theirs) and loses on points
per line: the points-per-line part is -34,892 of -35,208 at 18 and -61,679 of -62,453 at
19-28. The clear mix behind it: in 19-28 BetaTetris makes 20.48 tetrises, 11.52 singles,
2.45 doubles and 0.34 triples a game, we make 17.92 / 15.49 / 4.52 / 1.02, so 82.4% of their
lines in that band are tetrises against our 72.2%; at 18 it is 84.5% against 78.9% (section
7 inferred 83-86%). The gap closes from 29 on (70.7% against 71.7%) and reverses at 39+
(30.4% against 28.8%), where our lead is about half lines (+2.68, reaching 330 in 96.75%
of games against 94.48%) and half points per line. Normal/mid's early bands show the same
direction at about half the size. At 20 Hz the first 81 v36 games show no early-band
points-per-line deficit (85.0% / 80.0% tetris share of lines at 18 / 19-28 against
Normal/high's 83.4% / 81.1%), but 81 games are too few to say more; the full run decides.

## 9. The like-for-like comparison (`comparison`, 2,000 games each)

**What was played.** `v36` at 20 Hz and `v39r` at 30 Hz, 2,000 games each on the
`comparison` set (`experiments/register/comparison-seeds.json`, sha256 `cdf86c0a...`),
28 jobs, both detached and logged in `runs/039/` (v39r 2026-11-19 13:19, 82 min; v36
14:45, 3.65 h). Both row sets gated by `gate_comparison.py` (this directory) on the
committed seeds sha, a clean committed fallgorithm and engine, the format's tap interval
with `tap_check.passed`, and clears and band_clears each weighting back to `lines`:
**0 of 2,000 rows rejected in either set**. The runs record different fallgorithm commits
(`v36` 5a3951c, `v39r` 1af49b9) because main moved between them; engine 4d46782 and
library sha 67d501e3 are the same in both.

| format | agent | mean | sd | BetaTetris best | difference | 95% interval |
|---|---|---|---|---|---|---|
| 20 Hz / 300 ms | `v36` | 1,928,637 | 223,360 | 1,879,842 | **+48,795** | +36,860 .. +60,725 |
| 30 Hz / 300 ms | `v39r` | 2,401,203 | 329,110 | 2,462,239 | **-61,036** | -78,181 .. -44,016 |

Against every setting (difference of means, 95% hybrid bootstrap; theirs = mean plus or
minus an SE normal draw, ours = resampled rows):

| setting | 20 Hz | 30 Hz |
|---|---|---|
| normal / high | +48,795 (+36,860, +60,725) | -61,036 (-78,181, -44,016) |
| normal / mid | +74,975 (+63,724, +86,264) | -27,831 (-44,126, -11,797) |
| normal / low | +118,245 (+107,364, +129,211) | +306,211 (+291,399, +320,704) |
| aggro / low | +214,530 | +177,082 |
| aggro / mid | +504,115 | +515,423 |
| aggro / high | +1,149,569 | +1,443,080 |

**Distance to the bar** (section 1: mean +100,000, lower end above +50,000). At 20 Hz the
target mean is 1,979,842, so **51,205 points are still needed**; at 30 Hz the target is
2,562,239, so **161,036 are still needed**. Only the 20 Hz one has its lower end within
reach of the 50k floor: +48,795 (+36,860, +60,725) is 13k short on the lower end too.

**Bands** (set by the level at a piece's spawn: 18 = lines 0-129, 19-28 = 130-229,
29-38 = 230-329, 39+ = 330+; points are the mean score won inside each band):

| band | ours 20 Hz | theirs 20 Hz | diff | ours 30 Hz | theirs 30 Hz | diff |
|---|---|---|---|---|---|---|
| 18 | 654,020 | 644,565 | +9,456 | 616,799 | 652,008 | -35,208 |
| 19-28 | 622,910 | 619,315 | +3,595 | 569,116 | 631,569 | -62,453 |
| 29-38 | 646,124 | 609,610 | +36,514 | 776,695 | 772,235 | +4,460 |
| 39+ | 5,582 | 6,352 | -769 | 438,592 | 406,427 | +32,165 |
| total | 1,928,637 | 1,879,842 | +48,795 | 2,401,203 | 2,462,239 | -61,036 |

Lines and clear mix in the two bands that carry the 30 Hz loss (`clear_mix.json`, section 8):

| | lines | points a line | tetris share of lines |
|---|---|---|---|
| ours 20 Hz, band 18 | 131.04 | 4,991 | 84.9% |
| theirs 20 Hz, band 18 | 131.09 | 4,917 | 83.4% |
| ours 30 Hz, band 18 | 131.13 | 4,704 | 78.9% |
| theirs 30 Hz, band 18 | 131.19 | 4,970 | 84.5% |
| ours 20 Hz, band 19-28 | 99.83 | 6,240 | 80.2% |
| theirs 20 Hz, band 19-28 | 98.77 | 6,270 | 81.1% |
| ours 30 Hz, band 19-28 | 99.25 | 5,734 | 72.2% |
| theirs 30 Hz, band 19-28 | 99.37 | 6,356 | 82.4% |

**What it says.**

1. **At 20 Hz we are ahead of BetaTetris's best setting, not behind** - +48,795 with the
   whole interval above +36k. We lead in bands 18, 19-28 and 29-38; the only band behind
   is 39+, by 769 points on 0.9 fewer lines. No 20 Hz band is behind by more than that,
   so the 51,205 still needed cannot come from closing a deficit: it has to be won inside
   bands we already lead - more lines, or a better clear mix, everywhere.
2. **At 30 Hz the two early bands carry the loss, and it is clear quality, not lines.**
   They lose 97,661 (-35,208 and -62,453) and the two later bands give back 36,625
   (+4,460, +32,165), for the net -61,036: the loss is not only early, but early is where
   it is made. Lines are identical (131.13 against 131.19, 99.25 against 99.37); the difference is 266
   and 621 points a line. That reproduces the band-deficit worker's finding (7f4bede).
3. **Our own 20 Hz agent already plays their clear mix; our 30 Hz agent does not.** The
   two records do **not** share all three value networks, only the 320+ one: `v36`'s
   below-230 and 230-319 networks are 036's `stage2/value_sweep2` and
   `stage3/value_sweep1` (036's `decision.json`); `v39r`'s are 023's `value_sweep15`
   (frozen since 030) and 030's V29. Under 035's deeper search at 20 Hz the tetris share
   of lines is 84.9% / 80.2% at bands 18 and 19-28, level with their 83.4% / 81.1%; under
   027's shallower search at 30 Hz it is 78.9% / 72.2% against their 84.5% / 82.4%. That
   is consistent with the search `v39r` runs - 035's search has never been played at
   30 Hz - but the early and mid networks differ too, so it does not prove the search is
   the cause. 041's `v18` arm is the test.
4. **What closing that would be worth - an upper bound.** If the 30 Hz agent's points a line at band 18
   rose to our own 20 Hz agent's (4,704 -> 4,991 over 131 lines) that is about +37k; at
   19-28 (5,734 -> 6,240 over 99 lines) about +50k: ~+88k of the 161,036 still needed,
   before any gain in lines. Arithmetic on the measured rows, not a forecast, and an
   upper bound on the search alone: the two agents' early and mid networks differ.
5. **Consistency with the record sets.** `v36`'s 1,928,637 is 13,593 above its 1,915,044
   on 012's held-out seeds, and `v39r`'s 2,401,203 is 8,752 below its 2,409,955 - both
   inside the ~25k PLAN.md section 4 allows the two standard errors. No sign that the
   fresh states shift the measurement; the randomiser stays unsized (section 1: only
   playing both randomisers would size it), so a shift from it cannot be ruled out here.

**What it changed in the plan.** Steps 2 and 3 are swapped: 041 (035's search at 30 Hz)
runs next and 040 (search at 230-319 at 20 Hz) after it, because the band table puts the
30 Hz gap in points a line in the bands whose clear mix our 20 Hz agent already matches
(consistent with the search, though its networks differ too; 041's arms and its `v18`
control measure which), while no 20 Hz band shows a target-sized gap. Written into PLAN.md section 3 with the reason.
