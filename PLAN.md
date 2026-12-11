# Fallgorithm plan

Written 2026-11-19. This is the plan the project lead follows. It replaces
[experiments/ROADMAP-after-037.md](experiments/ROADMAP-after-037.md) as the order of work;
that file, [ROADMAP-after-024.md](experiments/ROADMAP-after-024.md) and
[DIRECTION-deep-expectimax.md](experiments/DIRECTION-deep-expectimax.md) stay as background
and for the rules of evidence.

How to use it: follow the steps in order. **What to do next is in section 3, "Next steps"**
(experiments 053-058 come from `experiments/ROADMAP-next-gen.md`, renumbered).

**Working rule - lead autonomy (owner, 2026-11-19).** The lead works on its own judgement
towards the best result it can get. Research and plan calls are the lead's: it decides,
writes down what it chose and why, carries on, and tells the owner in its next report.
When a result means this plan should change - a step no longer worth running, a better
next step, a different order, a bar that no longer makes sense - the lead changes the plan
and tells the owner afterwards with the reason, rather than proposing first and waiting.
Small adjustments inside a step are made and mentioned. 012's held-out 1,000 stay untouched
for anything but measuring records. CPU work and workers are the lead's to start; questions
to the owner are rare and come only where the lead's own judgement cannot settle them.
GPUs are the lead's to use as well (owner, 2026-11-19): check `machine_status` and
`projects_status`, share the two cards with the chess leads, and never preempt a run that
is already on a card. Still the owner's, and asked for first: work expected to take over
7 days, anything irreversible, a push, and any change to what "best" means.

Owner decisions behind this plan (2026-11-19): the order in section 3; the goal is to beat
BetaTetris clearly at both 20 Hz and 30 Hz, not to match it; commit on main; push only with
the owner's OK. The same day the owner allowed GPUs and any RL that trains our own search
agent, and set the ask-first list above.

## 1. The goal and what "done" means

**The owner's goal (2026-11-21, replacing that of 2026-11-19).** "The strongest NES
Tetris agent we can build, at 20 Hz and 30 Hz." BetaTetris is "a useful yardstick, not the
target"; there is "no fixed '+100k' finish line", so neither format is ever 'done' by a
number. The route is unchanged and ours: deep expectimax with a value taught from our own
deeper search (035/036); RL is allowed only as a way to train that search agent. The hard
rule stands: no rebuilding BetaTetris (no actor-critic policy that plays with little
search), no copying StackRabbit's hand evaluation. Only the owner says when "the strongest
we can build" has been reached; the lead's job is to keep raising the record at the best
rate it can find, and to say which lever it is spending on and why.

**What each record is measured against.** The like-for-like `comparison` set (2,000 games,
step 1) against BetaTetris v1.0.0's best setting, with 95% intervals, reported every time a
record changes. The +100k / +50k figures below are a reporting yardstick now, not a finish
line: a format reading +48,795 is not 'short of done', it is the format's current record.

**The owner's goal of 2026-11-19, kept for the record.** The strongest NES Tetris agent we
can build: clearly
beat BetaTetris on its own benchmark at 20 Hz and 30 Hz, by our own route. The current
route - deep expectimax with a value taught from deeper search - is ours; keep building on
it. RL is allowed where it helps as a way to train our own search agent (search-guided
self-play / expert iteration, TD or risk-aware value targets). Hard rule: no rebuilding
BetaTetris - no policy network trained by actor-critic RL that plays with little search -
and no copying StackRabbit's hand evaluation.

End goal: an NES Tetris agent that clearly beats BetaTetris on its own benchmark format
(level 18 start, 300 ms reaction, level-39 double killscreen, 430-line cap), at 20 Hz
tapping (the owner's main format) and at 30 Hz.

The reference is BetaTetris v1.0.0's published table, 5,001 TetrisGYMv5 seeds a setting
(`https://betatetris.github.io/btpg/stats.json`, read 2026-11-19; keys `20hz_18` and
`30hz_18`, 18 frames = 300 ms; six settings each: Normal and Aggro model at low, medium and
high aggression). Its best setting by mean score is Normal / high at both speeds.

| format | BetaTetris best mean | median | lines (mean) | reach 230 | reach 330 | **old +100k mark (yardstick, not a target)** |
|---|---|---|---|---|---|---|
| 20 Hz / 300 ms | 1,879,842 | 1,938,860 | 323.7 | 98.28% | 74.89% | **~1,980,000** |
| 30 Hz / 300 ms | 2,462,239 | 2,533,200 | 401.7 | 98.94% | 94.48% | **~2,562,000** |

**Done at a format (superseded by the owner's goal of 2026-11-21).** The old bar was: on the
like-for-like comparison of step 1, our record agent's mean score at least 100,000 above
BetaTetris's best setting, the 95% interval's lower end above +50,000, at both formats.
BetaTetris remains the yardstick; the margin is no longer a finish line and only the owner
closes a format. Where each format stands on the old bar is still reported, because it is a
cheap way to say how far ahead of the reference we are.

## 2. Where the project stands

### Records

| format | agent | held-out mean (012's 1,000 seeds) | against BetaTetris's best | source |
|---|---|---|---|---|
| 20 Hz / 300 ms | `v36` | 1,915,044 | +35k held-out; **+48,795 like for like** (039) | [036 notes](experiments/036-20hz-full-reteach/notes.md) |
| 30 Hz / 300 ms | `d3v18` | 2,567,392 | +105,153 held-out; **+118,546 like for like** (95% +103,835..+132,829); past the old +100k bar (041) | [041 notes](experiments/041-30hz-deeper-search/notes.md) |

`d3v18` (041, 2026-11-20) is `v39r` with 035's search from level 18 (commit and second unknown piece from 18, k 4; third unknown piece from 29, `deep3` [29, 1000, 2, 2, 2]) and 032's V18 (`value_sweep9.bin`) below 230 lines in place of 023's v15; 030's V29 at 230-319 and 031b's V39' from 320 are unchanged. 2,580,785 on the 2,000 `comparison` games (0 rows rejected, 28 jobs, 286 s a game) and 2,567,392 on 012's 1,000 held-out seeds (paired +157,437 over `v39r`, 95% +132,633..+182,997). `v39r` stays the 30 Hz base in 039's tables and in 041's stored games.

`v36` = three value networks by line band (`036/stage2/value_sweep2.bin` below 230 lines,
`036/stage3/value_sweep1.bin` at 230-319, 031b's V39' from 320) under 035's search: commit
level 18, second unknown piece from 18 (k 4), adjust 8 x 8 to level 28, third unknown piece
from 29 (`deep3` [29, 1000, 2, 2, 2]) (`experiments/036-20hz-full-reteach/heldout.json`).
173 s a game (036 notes).

From the stored held-out games (`experiments/036-20hz-full-reteach/games/heldout-v36.json.gz`,
`experiments/031-v39-retuned-cap/games/heldout-v39r.json.gz`; computed for this plan):

| | mean | sd | p1 | p5 | p10 | p50 | p90 | p99 | lines | reach 230 | reach 330 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `v36`, 20 Hz | 1,915,044 | 238,901 | 707,740 | 1,441,840 | 1,710,420 | 1,967,760 | 2,105,040 | 2,199,200 | 325.8 | 98.7% | 81.1% |
| BetaTetris Normal/high, 20 Hz | 1,879,842 | 247,933 | 797,440 | 1,391,940 | 1,587,460 | 1,938,860 | 2,094,280 | 2,198,780 | 323.7 | 98.28% | 74.89% |
| `v39r`, 30 Hz | 2,409,955 | 306,627 | 1,228,580 | 1,916,720 | 2,038,780 | 2,472,360 | 2,711,840 | 2,866,640 | 406.0 | 99.1% | 96.7% |
| BetaTetris Normal/high, 30 Hz | 2,462,239 | 343,692 | 1,173,840 | 1,897,580 | 2,083,880 | 2,533,200 | 2,796,900 | 2,977,080 | 401.7 | 98.94% | 94.48% |

These are different seeds and a different randomiser implementation. Step 1 (039) has
now measured both like for like on 2,000 `comparison` games each: `v36` 1,928,637
(+48,795, 95% +36,860..+60,725) and `v39r` 2,401,203 (-61,036, 95% -78,181..-44,016)
([039 notes](experiments/039-comparison-betatetris/notes.md), section 9; the audit found
no rule difference worth ~20k, and left the randomiser unsized - section 8 and
trigger 2).

### Where `v36`'s points are (036 notes, "Room left"; ROADMAP-after-037 section 1)

| band | `v36` | all-Tetris ceiling | left | what limits it |
|---|---|---|---|---|
| 18 | 655k | 741k | 86k | style (Tetris share 85.1%) |
| 19-28 | 623k | 735k | 112k | style (80.4%) |
| 29-38 | 631k | 1,035k | 404k | 115 of 1,000 games die before 320 lines; Tetris share 57.9% |
| 39+ | ~5k | - | - | 4.6 lines in the 81% of games that get there |

### What the recent experiments settled

* **Search depth has paid every time** (026, 027, 035). At 20 Hz: +144.7k held-out for
  035b's `v29r20d` ([035 notes](experiments/035-20hz-search-probes/notes.md)). The 30 Hz
  record `v39r` has never had this search.
* **Re-teaching pays once, then drifts** (036: +60.2k held-out). Stage 2 never beat its
  warm start (032's V18, +75.3k on probe A) and collapsed at sweep 6 (-214.9k) with every
  check passing; stages 2 and 3 peaked at sweeps 2 and 1. Probe selection over-stated by
  ~20k (+81.7k selected, +60.2k held-out).
* **`v36` trades survival for Tetrises at 230-319.** Deaths there 28 -> 102 per 1,000,
  P(320) 96.9% -> 88.5% (036). The taller hand-over explains ~5 of the 74 extra deaths;
  two thirds are I droughts on a stack of ~13.6 rows; a death costs ~420k (1.56M against
  1.98M); winning them back is worth at most ~20-30k a game
  ([037 free look](experiments/037-longer-horizon-targets/freelook.md)).
* **Longer-horizon targets do not fix it** (037, stopped at step 0). V29's risk bias is
  0.25 Tetrises and falls only to 0.17 at lambda 1.0. V18's values are far off (clean
  early boards ~19 Tetrises low, holey ~23 high); lambda 1.0 removes 30%
  ([037 notes](experiments/037-longer-horizon-targets/notes.md)).
* **Preparing for level 39 does not pay at 20 Hz** (038, stopped at step 0). Each row of
  column-0 lead cost 10.6k-50k before 330 and returned 1.3-2.3k after; level 39 is worth
  ~10k a game at most with this agent ([038 notes](experiments/038-level39-20hz/notes.md)).
* **The edge columns are the structural limit** (007's autopsy, 038's free look): at 29-38
  under 20 Hz column 0 goes out of reach for O, S and Z at 10 rows and for everything but
  an I at 12; the death boards are a pile in the middle with the edges 6-10 rows lower
  ([038 free look](experiments/038-level39-20hz/freelook.md),
  [007 notes](experiments/007-reachable-columns/notes.md)).

### The unit tests

CI ("Unit tests") failed on every push to main from 2026-10-28 to 2026-11-14 with
collection errors (24 test modules could not be imported: the workflow installed neither
numpy/torch nor the engine and native library). Commit 367c997 (PR #28, 2026-11-16) fixed
the workflow; the two runs on main since (367c997, 04ca8fd) are green. Nothing is left to
fix. Checked locally on 04ca8fd
(2026-11-19, CPU, the two CI commands below with the main checkout's built libraries): 647
passed, 3 skipped on the current engine (~10 min) and 164 passed on the older engine source.

CI runs only on a push, and pushes now need the owner's OK, so the lead runs the suite
locally before every commit that touches `src/`, `native/` or `tests/` (~10 min):

```sh
PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider -m "not integration" --ignore=tests/test_unit.py
BLOCK_STACK_ROOT=../block-stack-legacy-8ca4158 PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider -m "not integration" tests/test_unit.py
```

## 3. The order

### Next steps (owner, 2026-11-26)

The 040-052 levers are closed, so work now follows the next-gen roadmap
([experiments/ROADMAP-next-gen.md](experiments/ROADMAP-next-gen.md)), **renumbered by one**
because 052 went to the well-feature free look. Each experiment starts with its cheap check
(a gate in `predeclared.md` committed alone, then a free look with no games). It is built only if
that check passes. One experiment at a time.

| order | experiment | roadmap section | what it is | first check |
|---|---|---|---|---|
| 1 | 054A search cache | Phase 2, Part 2A | **closed unrun 2026-11-26 on its free look** - exact per-decision caches project 1.124x (`d3v18`) and 1.097x (`v36`) against the 1.25x bar; even unbounded and free, 1.259x / 1.204x | spent: 16 profiled games (~10 min) |
| 2 | 053 wait-and-see commit | Phase 1 | **closed unrun 2026-11-26 on its [free look](experiments/053-reaction-commit/freelook.md)**. F cleared both gain bars at both formats but projected 3.208x / 2.226x time (20 / 30 Hz). C fit the 1.35x cap but gained only +8.0k / +7.5k under deeper evaluation (bar +15k) | spent: 250 stored 20 Hz games and 200 replayed 30 Hz games |
| 3 | 054B selective deepening | Phase 2, Part 2B | **closed unrun 2026-11-26 on its [free look](experiments/054-selective-search/notes.md)**. Clear commits saved 1.38% / 0.56% of deep3 calls (20 / 30 Hz), against 40% | spent: 1,500 stored decisions |
| 4 | 055 new inputs + training | Phase 3 | **closed unrun 2026-11-27 on its [offline gate](experiments/055-v2-features-and-loss/notes.md)**. V2 + HL-Gauss + ranking KL gained +1.37 pts of agreement with `d3_18` (bar +2.0, p 0.007 against 10⁻⁶) and left the risk bias at 42.5 (control 41.2, bar halved) | spent: 30,000 sibling decisions (76 min CPU) and five offline fits |
| 5 | 056a / 056b faster or bigger networks | Phase 4 | **056b probe missed the gate.** 056a closed on its offline gate. | -1,895,993 points/game at 6.8 s/game. |
| 6 | 057 guarded V18 frontier | Phase 5 first check | **closed at the score gate 2026-12-10.** 100 paired games: −18,035 points/game (95% −97,772 to +58,621, bar +15,000); survival 98 / 91 equal to the bars; 137.6 s/game. The pilot's two collapses traced to near-tie changes that re-rolled the piece sequence, not to the guard | spent: probe A positions 5–104 (100 GPU games, ~11 min) |
| 7 | 058 tablebase (stretch) | Phase 6 | value-backed clean-board tablebase. **Not started:** the roadmap starts Phase 6 only after Phases 1–5 set new records, and none did | prototype |

**The next-gen roadmap is used up without a record, 2026-12-10 (lead decision).** 053, 054A,
054B and 055 closed on their cheap checks. 056a closed offline, and 056b and 057 closed in play. 058's
own precondition (new records from Phases 1-5) is unmet, so it does not start. The re-plan is
complete in [experiments/REPLAN-2026-12.md](experiments/REPLAN-2026-12.md) (2026-12-11, agreed with
an independent Claude Fable 5.2 partner): **the joint recommendation is to stop on this route**
(`v36` at 20 Hz and `d3v18` at 30 Hz standing as final, no `058` waiver, no frame-RNG exploitation),
with two priced optional branches awaiting the owner's decision before any new experiment starts.

**057 closed at the score gate, 2026-12-10.** The
[collapse trace](experiments/057-v18-calibration/notes.md#collapse-trace) found no guard failure.
Each pilot loss followed one guard change at a native near-tie (`v36`'s own margin ≤ 390 and
≤ 821 points), and every admitted backup was above 1.15M points. The change shifted the next
spawns, so the piece sequence diverged, and `v36`'s own rule played every later move and lost.
The lead then finished the predeclared screen past the fired pilot stop
([continuation](experiments/057-v18-calibration/predeclared-continuation.md), no bar moved).
Over 100 games the result was −18,035 points/game (95% −97,772 to +58,621) against a +15,000 bar.
98 games reached 230 lines and 91 reached 320, equal to the bars, at 137.6 s/game. The 76 new
games gave −4,861 (post hoc). Capped at ±5,700 points, the spatial correction is near neutral.
[057 notes](experiments/057-v18-calibration/notes.md)

**056b offline gate passed, 2026-11-28.** The spatial V18 matched 5,228 / 6,000
teacher moves against a 5,033 bar. It gained +5.75 pp over 056a's NNUE
(95% CI +4.83..+6.65) and +5.45 pp over float32 (+4.48..+6.42). Gains
held across all three rounds and both V18 line bands. The shortlisted
frontier retains native pruning and deep leaves. All 28 `v36` wiring
games reproduced their stored inputs. [056b notes](experiments/056b-spatial-convnet/notes.md)

<!-- 056b-frontier status -->
**056b probe missed the gate, 2026-11-29.** -1,895,993 points/game vs `v36` (paired 95% -1,918,955 to -1,871,653), 6.8 s/game on 500 replay-verified pairs. [056b notes](experiments/056b-spatial-convnet/notes.md)
<!-- /056b-frontier status -->

**057 replay audit, 2026-12-01.** The CPU worker reproduced all 256 archived
GPU input frames per seed on four probe A openings. The original frontier
correction changed every opening commit. Close to top-out it raised a
zero native backup to 1,229,621 points on a board where no next piece had a
legal move. The [guarded V18 screen](experiments/057-v18-calibration/predeclared.md)
precedes multi-band retraining. [057 audit](experiments/057-v18-calibration/notes.md)

**057 guarded screen stopped, 2026-12-10.** The guard passed check 1:
native opening picks recovered, near-top-out boards filtered, and 28/28
weight-0 wiring games exact. The 24-game pilot ran at 143 s/game, but
only 22 games reached 130 lines against 24 for `v36`, which triggered
the predeclared stop. Paired −59,753 points/game (95% −309,285 to
+135,127). Two games collapsed at 44 and 105 lines. The other 22 pairs
gained +93,498 (95% +6,527 to +190,751, post hoc). No multi-band
retraining.
[057 notes](experiments/057-v18-calibration/notes.md)

**056a closed, 2026-11-27.** The CPU NNUE cleared the 1.50 µs/board speed gate.
Against 044's float32 control its V18 matched 4,883 of 6,000 teacher moves
(control 4,901, paired −0.30 pp, 95% CI −1.37..+0.78). It kept 95.58% of its
float32 choices against a 99% bar. Both sets of 28 legacy wiring replays
matched input for input. The predeclared rule stopped the experiment before
the paired probe. [056a notes](experiments/056a-avx512-nnue/notes.md)

**055 closed unrun, 2026-11-27.** The Step 3.0 gate fixed at `e3a5a76` compared the
roadmap's FeatureSet V2 (336 inputs) and Training V2 with 044's control on 044's 6,000
votes. The control reproduced exactly: 4,901, with byte-identical weights. The gate arm
(V2, residual HL-Gauss, sibling-ranking KL on 30,000 genuine `d3_18` sibling groups)
matched 4,983 (+1.37 pts, 95% +0.40..+2.33, p 0.007), short of +2.0 at p < 10⁻⁶. It also
kept the risk bias at 42.536 against 41.243, where the bar was halving it. Both bands and
all three rounds were positive. The ranking loss carried the gain (+469 matches over the
same arm without it); V2 inputs alone and HL-Gauss lost to the warm-started control.
Fable 5.2 independently re-derived every number and confirmed the verdict. Track A/B
(`V39_v2`, `V29_v2`) is not started. The ranking-loss signal is recorded for re-planning,
not queued. 056a (CPU NNUE, Phase 4A) is next; its own free look decides whether it runs.
See [notes](experiments/055-v2-features-and-loss/notes.md).

**054B closed unrun, 2026-11-26.** The gate fixed at `206401c` was tested on
1,500 decisions after verifying 700 stored replays. Clear commits retained
100% of estimated deep3 value and saved 1.38% / 0.56% of its calls (20 / 30 Hz).
Wide deep3 and selective deep4 changed 1.21% / 3.63% of critical picks at 20 Hz
and 2.83% each at 30 Hz, against 10%. After charging the full backup2 ranking
and rerank work, both policies exceeded the standing time budget. Raw records
and the audit are retained with the [report](experiments/054-selective-search/notes.md).
055 followed.

**053 closed unrun, 2026-11-26.** Under the gate fixed at `2943ce8`, steering to
the adjust-faithful pose gained an estimated +33.2k / +23.1k in dR (20 / 30 Hz) and
+29.0k / +19.5k in the deeper dD control. F passed both gain criteria and all four
line sub-bands. Its 3.208x / 2.226x projected game time exceeded the 1.35x cap. C
projected 1.058x / 1.038x, but its +20.1k / +15.3k dR shrank to +8.0k / +7.5k in
dD. Fable 5.2 independently confirmed fidelity, the timing cut and the verdict.
054B followed. See [freelook.md](experiments/053-reaction-commit/freelook.md).

**054A closed unrun, 2026-11-26 (lead decision, no games played for a bar).** The gate in
`experiments/054a-search-cache/predeclared.md` (59f5d77) asked whether exact per-decision caches
would make whole games at least 1.25x faster at both formats. Sixteen whole games on an
instrumented scratch build (8 `d3v18` on probe B, 8 `v36` on probe A, all ending on their stored
score and lines) show the search re-values the same board in 3-9% of value calls at 18-28 and
21-26% at 29+. The roadmap's transpositions mostly do not repeat, because the last piece is a
network input. The best tier set (value + reach cache) projects 1.124x and 1.097x, and an
independent review (Fable 5.2) confirmed the verdict and bounded every per-decision exact cache
at 1.259x / 1.204x even with free lookups
([freelook.md](experiments/054a-search-cache/freelook.md)). The review also measured caches kept
*across* decisions at about 1.29x / 1.25x with unbounded tables. That is outside 054A's question
and is noted there, not queued. 054B tested selective deepening in `deep3`'s 29+
commits with zero time credit from 054A.

Why 054A first: it cannot change play, it makes every later experiment cheaper, and its check
costs minutes. Roadmap numbers are its own estimates and are unverified (two of its stated
facts were checked in `experiments/audit-roadmap-next-gen/`: one was 3x high). Measure before
relying on them.

### Steps 0-11 (done)

| step | experiment | question | kind | cost |
|---|---|---|---|---|
| 0 | housekeeping | - | docs | 1 hour |
| 1 | 039 like-for-like comparison | how far are `v36` and `v39r` from BetaTetris, measured properly, and in which band? | audit + one evaluation | ~1 day; ~8 h of games |
| 2 | 041 035's search at 30 Hz | does the deeper search lift `v39r` as it lifted `v29r20`? | probe, then record attempt | ~1 day code, ~1-1.5 days games |
| 3 | 040 search at 230-319 (20 Hz) | can more search win back the 230-319 deaths without losing Tetrises? | free look, then probe | ~1.5 days code, ~0.5 day games |
| 4 | 042 chosen by 039-041 (section 6) | - | - | - |
| 5 | 046 `d3w` at 30 Hz (30 Hz, networks frozen) | is the 30 Hz search exhausted, or does the wider third unknown piece gain as the narrow one did? | probe on probe B, no new base games | ~3.5 h games, code done |
| 6 | 047 the 20 Hz mid-network swap (20 Hz, search frozen) | does 030's V29 at 230-319 beat 036's stage 3 there under 035's search? | one probe-A arm | ~1 h games |
| 7 | 048 the late-network re-teach at 30 Hz | **closed unrun 2026-11-24 on its free look** - V39' does not misprice the rising middle at 320+, so there is no value error to re-teach away (step 7 below) | free look only; no games played | spent: one free look |
| 8 | 049 038's column-0 lead bonus at 30 Hz | **closed unrun 2026-11-23 on its free look** - a lead does not convert at 30 Hz either (step 8 below) | free look only; no games played | spent: one free look |
| 9 | 050 a 39+ Tetris premium at 30 Hz | **closed unrun 2026-11-23 on its free look** - the agent declines 0.07 Tetrises a game, 92% of them above the cap (step 9 below) | free look only; no games played | spent: one free look |
| 10 | 051 the value's price of a remaining line | **closed unrun 2026-11-25 on its free look** - the slope gap is real but not identified: it is 048's level compression, and it vanishes where that bias is flat (step 10 below) | free look only; no games played | spent: one free look |
| 11 | 052 the well features at the deepest well | **closed unrun 2026-11-26 on its free look** - refitted from scratch with the six well-keyed features at the deepest well, V39' predicts 3.8% worse on held-out rows (95% -7.6%..-0.0%) and ranks no better; the net already reads the well from the cells | free look only; no games played | spent: one free look (~90 s CPU) |

Experiment numbers follow the order run, so the search experiment that
ROADMAP-after-037 called 039 is 040 here.

Step 5 was written in on 2026-11-22 (lead decision, reported as a milestone): the order after
042 is 046 (30 Hz `d3w`), then 047 (the 20 Hz mid-network swap), then 048 (the 30 Hz
late-network re-teach). 046 and 047 were ranked by expected gain per day and 046 came first:
the 30 Hz search lever is unpriced while 040's negative `d3w` was measured at 20 Hz only,
whereas 047's own analogue (041's `n29`, the same network at 230-319 under 041's search at
30 Hz) failed; 048 is priced by 036's re-teach history at +10-30k at best. The owner's goal
of 2026-11-21 (no finish line) is also why 20 Hz is open again: 20 Hz was closed on
2026-11-21 only against the old +100k bar, and 047 is inside the format we lead.

Step 8 was written in on 2026-11-22 (lead decision, reported) and **closed unrun on
2026-11-23** (lead decision, reported): after 046 closed 30 Hz search and a read-only consult
put 048's pass chance at ~10-28% for 12-15 h of work, 049 (038's column-0 lead bonus, ~2.5 h,
no training) went ahead of 048 to ask whether a lead over the well converts at 30 Hz, where
`d3v18` dies at 400-429 instead of at 330. Its free look, run first at no cost, says no: one
row of lead at 330 is worth +6,179 points (95% -3,578..+15,356) and 0.95 lines (95%
-0.451..+2.278), so the +15,000 bar needs 2.4-3.8 rows at every reading but the most generous,
while 038's only affordable arm builds 1.30 rows. Numbers and the four readings:
[experiments/049-30hz-lead-bonus/freelook.md](experiments/049-30hz-lead-bonus/freelook.md).
A hand-designed board bonus before 330 is now closed at both formats.

What 30 Hz has left: **nothing with a mechanism I can name.** 048 (the late-network
re-teach) was the last one, and its free look closed it unrun on 2026-11-24: V39' does not
overprice a rising middle at 320+ by anything the search could act on (matched-line bias
+30,707 on 2.7% of decisions against a 25% gate, and -32,229 once capped games are alone, so
the sign is survivorship). The 39+ mix had its two cheap mechanisms priced and both failed:
pre-330 board preparation (049) and a Tetris premium at 39+ (050), each closed unrun on its
free look. Neither reopens search (046) or the network swap (041). Five mechanism-class
levers at 30 Hz are now closed (040/046 search, 041/047 network swap, 048 teaching, 049 board
bonus, 050 Tetris premium), and a sixth, 051, closed unrun on 2026-11-25 (the value's price of a
remaining line: its slope gap passes the letter of its bar but is 048's level compression re-read,
step 10 below). So the next 30 Hz step is a structural choice, not a queued experiment: it goes to
the owner rather than being invented here.

**Audit of the roadmap document, 2026-11-26 (lead decision, no games played).**
`experiments/ROADMAP-next-gen.md` (6481716, 2026-11-25 17:45, the owner's git identity) plans
experiments 052-057. It is a document, not an instruction: it changes no bar, no step here and no
goal. Two of its statements bore on the *reason* I had given the owner for recommending option (a),
so both were measured on stored games before I leaned on either
([experiments/audit-roadmap-next-gen/notes.md](experiments/audit-roadmap-next-gen/notes.md)).

* Its "hidden rows are non-empty on only 0.95% of 320+ boards" is **0.32%** on 031's 500 stored
  30 Hz games (370 of 115,546 decisions), and 93.5% of those die within 5 pieces (the roadmap's
  survival number, right). The gate fixed before that run said at most 2% means my own question's
  premise is thin, so **I withdraw the sentence "the 320+ net cannot see the top of the stack"**
  from question_1a19ecd8d74ef559ac50. My error, not the roadmap's.
* Its "the hardcoded well_column is broken" is **real and measurable**: `native/board.hpp:23` fixes
  the well at column 9, while at 30 Hz the deepest well at 320+ is column 2 in 41.5% of decisions
  and column 9 in only 15.4% (mean depth 0.80 against 2.53; column 9 equal-or-deeper in 29.2%).
  At 20 Hz it is the other way round: column 9 deepest in 56.3%, mean 2.44 against 3.06. Three of
  the 18 value features (well depth f[9], well reserve f[10], the well column's height f[11]) and
  the exclusion of column 9 from holes, aggregate height, bumpiness and pits all key on it.

So option (a)'s stated case is withdrawn and replaced by a smaller one: repoint the well features at
the deepest well, priced offline on 031's cached 320+ rows before any game or any training. That is
the free look now committed as experiment 052; the owner's four-option question still stands and is
the thing that decides whether anything is built on top of it.

**052 closed unrun, 2026-11-26 (lead decision, no games played).** The free look fixed in
`experiments/052-well-column-repoint/predeclared.md` (4a8f637) refitted V39' from scratch on sweep
5's own 665,104 rows twice, three seeds each: stored column-9 features against the six well-keyed
features pointed at the deepest own well. Held-out MSE is **3.84% worse** with the repoint (95%
-7.62%..-0.03%), 6.05% worse on the rows it changes, and the 39+ commit odd loss is 20.57 against
20.27. Both gates fail
([freelook.md](experiments/052-well-column-repoint/freelook.md)). The well mismatch the audit
measured is real on the board but not a defect of the value net, which sees the 200 cells. The
audit's caveat that V39' is the 114-weight linear model was wrong (it is the 231-256-128-1
network) and is corrected in the gate. Numbering from here: the roadmap's 052-057 are 053-058.
The owner then chose to follow the roadmap, starting with 054A (section 3, "Next steps").

Step 9 was written in and closed unrun on 2026-11-23 (lead decision, reported). 050 asked
whether a search-only premium on real four-line clears from 330 lines has anything to buy,
the family of 049. 031's 500 stored 30 Hz games replayed input for input: from 330 lines a
four-line clear is reachable at 2,894 of 102,925 identified decisions (2.8%, always with an
I), the agent plays one 5.72 times a game and declines 0.07, and paying every declined one its
full 48,000-58,800 is **+4,234 a game (95% +2,705..+5,880) against the +15,000 bar** - 92% of
it from games that already reached the 430 cap, and +353 with those excluded. A ready well for
the I is not the gap either: it holds at 18.8% of decisions, flat from 320-339 to 420-439,
and the agent cashes 94.4% of I-on-a-ready-well spawns. Numbers:
[experiments/050-39plus-tetris-premium/freelook.md](experiments/050-39plus-tetris-premium/freelook.md).

Why this order. The comparison first because every later choice depends on the true gap
and on which band holds it, and it is cheap. **039 changed the rest (lead, 2026-11-19,
after the comparison ran): 041 is now second and 040 third; the experiment numbers stay
with their content, so section 6 is in run order and its headings carry the numbers.** A
band here and in 039 is set by the level at a piece's spawn: 18 = lines 0-129, 19-28 =
130-229, 29-38 = 230-329, 39+ = 330+. At 20 Hz `v36` is +48,795 (+36,860, +60,725) ahead
of BetaTetris's best setting and leads in bands 18, 19-28 and 29-38 - no 20 Hz band is
behind by more than 769 - so the 51,205 that separated it from the old +100k mark had to
be won inside bands we already lead, not from a 230-319 survival fix (the mark is a
yardstick now; the sentence prices where the next points are, and that has not changed). At 30 Hz `v39r` is 61,036 behind: bands
18 and 19-28 lose 35,208 and 62,453, the two later bands give back 36,625, and the net
loss is points a line in the two early bands (tetris share of lines 78.9% / 72.2% against
their 84.5% / 82.4%, on identical lines). Our own 20 Hz agent holds 84.9% / 80.2%, level
with them, under 035's deeper search. Caveat from the 039 docs review: the two records
share only the 320+ network (031's value_sweep5) - `v36`'s below-230 and 230-319 networks
are 036's stage2 and stage3, `v39r`'s are 023's value_sweep15 and 030's V29 - so the
clear-mix difference is consistent with the search and may be partly the networks; 041's
`v18` arm is the test that separates them. Porting 035's search is still the surest large
gain the comparison points at, and the only next step aimed at the format where we trail.
040's 230-319 question stays open - the deaths are real - but it is a survival trade 037
and 038 already found expensive, the comparison puts no target-sized gap in that band at
20 Hz, and at 30 Hz that band is one we already lead.

### Step 0 - housekeeping (no games)

* Add one line at the top of `experiments/ROADMAP-after-037.md` pointing here.
* Propose to the owner an edit of `AGENTS.md`: its "task branch and pull request" line
  contradicts the owner's rule of 2026-11-16 (commit on main, push only with the owner's
  OK), and it should name `PLAN.md`.
* Save the BetaTetris reference files under `experiments/039-.../reference/` (step 1).

## 4. Step 1 - Experiment 039: like-for-like comparison with BetaTetris

**Question.** On the same format, measured with intervals, how far is each record agent
from BetaTetris's best setting, and in which level band is the difference?

**Method.**

1. *Format audit (no games).* Compare our format (`src/block_stack_ai/limits.py`, the
   `classic_ntsc_double_killscreen` ruleset, the 430-line stop) with BetaTetris's
   (`~/projects/reference/betatetris-tablebase`: `Tap20Hz` / `Tap30Hz` tables,
   `ADJ_DELAY=18`, `LINE_CAP=430`, its scoring and level table). List every difference
   with the direction and rough size of its effect on score: tap timing (ours is one tap
   every `round(60.0988 / hz)` frames), what the reaction delay hides, when the game stops
   at the cap (our games reach up to 433 lines at 30 Hz; their median is 429), start
   level, the randomiser (their seeds are TetrisGYMv5's; ours is the engine's
   frame-advanced NES RNG).
2. *BetaTetris's side.* Download the short-form data
   (`https://share.adrien.csie.org/betatetris/short-stats.zip`, 58 MB; record its sha256;
   keep it out of git, keep the derived table in git). From the 20 Hz and 30 Hz, 18-frame
   files for all six settings: mean, sd, percentiles, lines, and points by band from the
   transition-score columns (19, 29, 39).
3. *Our side.* Draw a new register set `comparison` of 2,000 start states from the 2,406
   states no record agent was fitted on, checked on, developed on or measured on
   (`experiments/039-comparison-betatetris/unseen_pool.json`; the register's own rule
   leaves only 3 states free - see section 5), with the reuse written down in `SEEDS.md`.
   Play `v36`
   at 20 Hz and `v39r` at 30 Hz on it once each, after the gate (stored record games
   replay input for input on the build that plays). The set is used once per record agent
   per format and never for a choice.
4. *The table.* Difference of means with a 95% bootstrap interval (unpaired; 10,000
   resamples, as the repo's other intervals), the percentile table, reach 130/230/330, and
   points by band, ours against each BetaTetris setting.

**Compute.** CPU work (this step needs no card). Measured 2026-11-19 at 28 jobs (28 games each): `v36` 186.2 s a
game, `v39r` 71.9 s, so 2,000 games are ~3.69 h and ~1.43 h - the plan's earlier 173 s and
238 s are stale. Check the machine's load before starting (section 5).

**Bars.** No pass or fail: it is a measurement. Checks that must hold: the gate matches;
`v36`'s mean on the new set is within its interval of 1,915,044 (the two standard errors
add to ~9k, so a gap over ~25k is a finding in itself).

**What each result leads to.**

| result | next |
|---|---|
| formats match, or differ by under ~10k in effect | the table is the standing reference; go to step 2 |
| a format difference worth more than ~20k (either direction) | replan trigger: bring it to the owner with the cost of matching their rule (an engine or limits change means new base games) |
| `v36` on fresh seeds is already +100k (lower end +50k) | tell the owner; step 2 is skipped unless the owner wants more margin; go to step 3 (read under the 2026-11-19 bar: +100k was a finish line then, it is a yardstick now) |
| the band table shows the 20 Hz gap to the target is mostly in one band | record it; it chooses 042 (section 6) |
| `v39r` is more than ~100k behind at 30 Hz | step 3 stays third, but tell the owner: 30 Hz then needs more than the search port |

**Deliverable.** `experiments/039-.../notes.md` with the audit, the table and the files;
the README index row; the register's new set and its two uses.

## 5. Rules that hold for every step

**Process.**
* One experiment at a time. Each gets `plan.md`, a free look where one helps (no games,
  or a named handful), and `predeclared.md` committed before any game with every bar and
  rule fixed. A stopped experiment is written up with what it measured.
* Games are the lead's to start once `predeclared.md` is committed, on CPU or (from
  2026-11-19) on a GPU card that is free; irreversible steps, pushes, work expected to take
  over 7 days and any change to what "best" means come to the owner first (working rule
  above).
* Commit on main; push only with the owner's OK. (The chains of 035 and 036 pushed each
  step with `--push`; do not use it without that OK.)
* Long runs are handed over: `runs/NEXT-AGENT-0NN.md` (what is running, how to check it,
  what to do when it ends) and an expected finish time. Do not sit waiting on a run.
* New code is independently reviewed before it plays a game; a wiring check shows the base
  setting replays stored games input for input.

**Compute.**
* Two GPU cards are shared with other projects: the RTX 3090 (GPU 0) with chess-model and
  the 3090 Ti (GPU 1) with chess-qwen. GPUs are allowed (owner, 2026-11-19). Check
  `machine_status` and `projects_status` before taking one; never preempt a run that is
  already on a card; when a card frees, take it and say which. If both are busy, queue the
  GPU work behind a watch instead of waiting idle.
* The training code defaults to `--device cuda:0` (`experiment036.py`, stage command).
  Pass the device explicitly every time, and time one fit on the device a chain will use
  (036's fits took seconds on the GPU and minutes on CPU).
* Runs may take up to 28 of the 32 threads for 1-2 days. Other projects share the CPU
  (chess-qwen builds use ~16 processes; hchess serves moves on CPU). Check `uptime` and
  `nvidia-smi` (read-only) before a long run; if the load is already high, use fewer
  workers and say so in the hand-over.

**Evidence.**
* Seeds. Only 30,720 distinct start states exist; every one of the 7,944 that 037's plan
  called unused is in an 008-024 `seeds*.json` list, and only 3 states are free of every
  list. Step 1's `comparison` therefore takes 2,000 of the 2,406 states no record agent was
  fitted on, checked on, developed on or measured on, with the reuse written down. Training lists are drawn from the rest, labelled
  per experiment. Probe seeds 14,200-15,199 of 029's list are screening only (seen by 035,
  036, 038 at 20 Hz). Development (500) and 012's held-out (1,000) once per record
  attempt. `comparison` (2,000) once per new record agent per format, after it is a
  record, never for a choice. Every use goes in `experiments/register/SEEDS.md`.
* A record attempt is: gate, development (paired mean +15k or more, interval above 0),
  held-out (interval's lower end above 0), against the standing record's stored games.
  Screening results are never the record.
* The best of several probes over-states (~20k in 036); set bars with that in mind and
  never quote a selected probe figure as the result.
* One change of method per experiment, or per stage with the earlier stage frozen.
* Every target in a sweep from one value scale (034).
* When re-teaching: at most 2 sweeps a network (036), with style guards on every probe
  (section 6, A).
* Paired comparisons, 95% bootstrap intervals, 10,000 resamples.
* A free-look gate on a **rate** (points a line, share a decision) must be shown to be
  band-invariant, or it is a gate on a level: 051's gap fell from -2,956 to -460 as its band
  narrowed and its interval reached 0 exactly where the level bias flattened, which is 048's
  level compression and not a slope. Write the invariance test into the gate itself, so a
  pass cannot be claimed on a threshold whose effect changes sign across the range.

## 6. Steps 2 to 10

### Step 2 - Experiment 041: 035's search at 30 Hz

**Status: done 2026-11-20 - a new 30 Hz record on `comparison`, +118,546 over BetaTetris's best (95% +103,835..+132,829), past the old +100k mark (039). Read under the owner's 2026-11-21 goal this is a new record, not a finished format: steps 5 and 7 continue at 30 Hz, and step 6 reopens 20 Hz, which stood at +48,795 on the old bar.**

Base: `v39r` (2,409,955). Its search is 027's: deep commit and second unknown piece from
level 29 only, no third unknown piece.

**Question.** Does `v39r` score more at 30 Hz with the deeper commit and second unknown
piece from level 18 and a third unknown piece from 29, networks unchanged?

**Intermediate metric from 039 (measured on the 20 Hz agent, whose below-230 and
230-319 networks differ from `v39r`'s; only the 320+ network is shared).** Tetris share of
lines and points a line at bands 18 and 19-28: 78.9% -> toward 84.9% and 4,704 -> toward
4,991 at band 18; 72.2% -> toward 80.2% and 5,734 -> toward 6,240 at 19-28. Raising the
30 Hz mix to the 20 Hz agent's on the same lines is worth at most about +88k by arithmetic
on 039's rows - an upper bound on the search alone, because that agent's networks are not
`v39r`'s. Report those four numbers for every arm beside the score; `v18`'s numbers are
the test of how much of the mix is the network.

**Method.** 035's, at 30 Hz. No new native code is expected (the options exist since ABI
29); the code is a small experiment module, its tests and the wiring check.
* Base games: `v39r` on probe A at 30 Hz (new; 500 games).
* Arms on probe A, paired against the base: `c18_d18` (commit and second unknown piece
  from 18), `d3` (third unknown piece from 29), and `v18`: `c18_d18` with 032's V18
  (032's `value_sweep9.bin`) below 230 lines in place of the present network. (032's V18
  lost at 30 Hz by handing over taller boards, +13.3k on screening; under the deeper
  search at 20 Hz the same network was worth +75.3k on 036's probe A. This arm asks
  whether that holds at 30 Hz, for no training.)
* The six settings the experiment runs (`experiment041.SETTINGS`, 500 probe A games each):
  * `base`: `v39r` as stored (027's search, v15 / 030's V29 / 031b's V39').
  * `c18_d18`: `base` with the deep commit and second unknown piece from level 18.
  * `d3`: `c18_d18` plus a third unknown piece from level 29 (035's setting).
  * `v18`: `c18_d18` with 032's V18 below 230 lines in place of v15.
  * `n18`: `base`'s search with `v36`'s below-230 network (036 stage 2) in place of v15.
  * `n29`: `base`'s search with `v36`'s 230-319 network (036 stage 3) in place of 030's V29.
* Combined setting (every gaining arm) on probe B, once.
* Record attempt as 035b: gate, development, held-out against `v39r`'s stored games; then
  the new record on `comparison` at 30 Hz.

**Rules.** An arm gains at +15k or more with its interval above 0 (035's rule). Time each
arm on 4 seeds first; a setting over 600 s a game needs the owner's OK before a record
attempt (it would take over a day).

**Compute.** CPU. Seconds a game at 30 Hz on the float32 network are not measured yet:
measure on 4 seeds, then write the budget into `predeclared.md`. Estimate from 20 Hz
(base 173 s before the float32 network, 173 s for the full search after it): ~1 h an arm
on 500 seeds, a record attempt ~4-6 h, `comparison` ~3-5 h.

**What each result leads to.**

| result | next |
|---|---|
| a new 30 Hz record on `comparison` | tell the owner and re-price the next lever; the format is not done (goal 2026-11-21) |
| a new record short of the target | 042 option A at 30 Hz (the networks were not taught under this search), if 20 Hz is done or stuck; else by the owner's priority |
| `v18` gains on top of `c18_d18` | it joins the combined setting; it also says 30 Hz re-teaching below 230 can start from 032's V18 |
| under +15k for every arm | the search port does not transfer; replan trigger (30 Hz then needs teaching or a new idea, and the owner should choose how much to spend there) |

### Step 3 - Experiment 040: wider and selective search at 230-319 (20 Hz, networks frozen)

**Status: done 2026-11-20 - nothing gained (`d3w` -8,297, `d3e` +993, both intervals
spanning 0; 230-319 deaths 44 -> 44 / 41). Step 3's "nothing gains" row applies: `d4x`
is not built (lead decision, reported), 042 option B started. Numbers in
`experiments/040-wide-search/notes.md` and `arms.json`.

**`safe` closed 2026-11-21 by experiment 045's free look (no games).** Of 51,336 danger
decisions in 230-329 on `v36`'s 500 probe A games (45.92% of 111,794 band decisions), the
played placement leaves a piece type with no reachable place at 117; at 41 of those a
top-8 alternative keeps all 7 alive. 37 of the 41 firings are 1-2 pieces before the death
(28 at 1, 9 at 2) and only 4 are 3+ pieces early. Net **+2,783.5 points a game against the
+15,000 bar** (two-ply sense +1,276.6); the ceiling if every firing were free and saved is
+33,600, so the rule fails on timing, not on reach. 30 of the 41 firings were the search's
own top placement, so where the rule can act it is asking the search to take a placement it
already priced lower - 040's saturation again. Row "`safe` gains as much as `d4x`" cannot
happen. Numbers and definitions: `experiments/045-safe-free-look/{predeclared.md,notes.md,
free_look.json}`. No worker review (daily session cap); lead-recomputed from the json.

Base: `v36`. This is ROADMAP-after-037's section 4 with one gate added.

**Question.** 102 of 1,000 games die at 230-319 and 74 at 320-329. Can more search at
those lines win some back without giving up Tetrises?

**Free look first (no games), on `v36`'s stored held-out games:**
* the share of decisions at 230-319 that are "danger" (max height 9 or more, or an I
  drought of 8 or more); it sets what each arm costs in time. The two numbers may be moved
  once, before `predeclared.md`;
* for the 176 dying games: the last decision at which another of the search's own top 8
  placements would have kept every next piece a place to go, and how many pieces before
  the death that was.

**Gate from the free look (fixed here).** If fewer than a third of the 176 deaths had such
a decision within 4 pieces of what the search already sees, the two arms that need native
code (`d4x`, `safe`) are dropped and only the no-code arms run.

**Arms** (one change each, 500 probe A seeds 14,200-14,699, paired against `v36`'s stored
probe A games):

| arm | change | new code |
|---|---|---|
| `d3w` | third unknown piece wider: 4 roots, k 4, k2 2, from level 29 | none |
| `d3e` | third unknown piece from level 18 instead of 29, narrow | none; time it first |
| `d4x` | a fourth unknown piece, only at danger decisions at 230-329 | native |
| `safe` | no extra depth: at danger decisions a placement after which some next piece has no reachable place loses that piece's share of the value | native |

**Rules.**
* Time each arm on 4 seeds first. Over 350 s a game: `d3w` is cut to levels 34-38, `d3e`
  is dropped, `d4x` is narrowed.
* An arm gains at a paired mean of +15k or more with its interval above 0.
* Two or more gain: the combined setting plays probe B (14,700-15,199) once. The setting
  for the record attempt is the best single arm or the combination, by total.
* Report for every arm: deaths before 230 / at 230-319 / at 320-329, P(320), P(39),
  Tetrises, singles and Tetris share by band, points by band, seconds a game.

**Compute.** CPU. ~1.5 days of code and review if the native arms run, none if they are
dropped. Games: 500 x up to 350 s / 28 = up to 1.7 h an arm, ~0.5 day in all. A record
attempt (gate, 500, 1,000) ~3-5 h, then `comparison` ~3.4 h or more.

**What each result leads to.**

| result | meaning | next |
|---|---|---|
| an arm gains and holds on held-out | a new 20 Hz record from search alone | play it on `comparison`, report it, then 042 option A or the next lever |
| deaths fall but the total does not | the trade is priced: survival bought costs as many Tetrises | stop working on survival at 230-319; the room at 29-38 is the Tetris share; 042 option B or C |
| `safe` gains as much as `d4x` | the gain is knowing the exact reach, not depth | keep `safe` (cheaper); note it for training targets |
| `d3e` gains | depth below 29 is not exhausted | 042 option A with it in the search |
| nothing gains | search is exhausted at this band with these networks | 042 option B, then C |

### Step 4 - Experiment 042: chosen by what 039-041 show

**Status: closed at 20 Hz 2026-11-21; the *closure of 20 Hz* is superseded 2026-11-22 (the
owner's goal has no finish line, and steps 6-7 are written in below). Option D is
closed negative at the full fit length (see D below), so every option in this table has been
tried and closed, and 045's free look closed the last arm outside it (`safe`, PLAN step 3).
On the old bar the 20 Hz format stands at +48,795, 51,205 short of +100,000; the owner was asked which way to spend what remains (card
question_3c3d84a3ec30a94b75d7, answered "just follow your recommendations" - which ordered
045 first and then this report). Option B is closed
(2026-11-21): all three target recipes fail all
three bar parts (risk bias 34.6 / 42.2 / 30.0 against a 13.895 limit; one-piece agreement
65.6% / 29.2% / 49.5% against 86%; garbage gap -11.14 / -3.28 / -15.62 against -3.0), none
marginal, and the baseline refit reproduces 036 within seed noise. Real-outcome targets are
~98% luck at this sample (between-prefix sd 1.645 against within-prefix 11.276 Tetrises), so
V18's calibration is closed with this network and these data. Option C asked a different
question and is closed too (see C below). Numbers in
`experiments/042-v18-targets/notes.md` and `experiments/043-value-net/step0b.md`.**

Choose by this table, at the format that is further from its target unless the owner
says otherwise. Each option runs its cheap offline test first, with the bar fixed before.

| situation | option |
|---|---|
| a format's record agent changed its search or a network (040 or 041 set a record) | A at that format |
| 20 Hz record still `v36` after 040 | B, then C |
| 039's band table shows the gap to the target sits at 29-38 and 040 showed the survival trade is priced | C first (the Tetris share at 29-38 is a value question) |
| A's V18 stage fails its guards | B |
| a GPU card is free for a day or more and the value networks are the limit | D |

**A. One more re-teach cycle** (the networks play under a search they were not taught
with). One network at a time from the top down: V29 on the new games, then V18. 036's
recipe and targets, on CPU or a free GPU card. At most 2 sweeps each. Guards on every probe, a
failing sweep not eligible: games with 40 or more singles at level 18 at most the warm
start's + 3 of 500; deaths at 230-319 at most the base's + 10; the garbage-board gap (a
20-hole board against a clean one at line 0) no weaker than the warm start's, checked
before each fit. Expect +20-40k if it behaves as 036 did. Cost: 036 took ~37 h on 28
workers for three stages of 5-8 sweeps; two stages of 2 sweeps is ~10-12 h plus the
record attempt.

**B. V18's targets** (its values are compressed and wrong off its usual boards: 037).
Candidates, all fitted offline on 036's stored rounds: (1) the real outcome only for
off-policy rows (10 or more holes below 130 lines), bootstrapped elsewhere; (2) the real
outcome averaged over games sharing a board's first N pieces; (3) lambda 1.0 with three
times the epochs. Offline bar, all three parts: risk bias on a later round at most a third
of 036's recipe's; on the 3,000 fixed boards the choices agree with `v36`'s V18 at least
86% of the time; garbage-board gap at least -3.0 Tetrises (032's V18). Only a passing
candidate is taught: one stage, 2 sweeps at most, A's guards. None passes: V18's
calibration is closed with this network and these data. Cost: offline ~1 h a candidate on
CPU (037's step 0 took ~45 min on the default device; time it on CPU); a taught stage ~6 h.

**C. The network.** Offline first: a network twice as wide (231 -> 512 -> 256 -> 1) and a
single all-band network (lines as an input), fitted on one stored sweep's training set
with 036's targets. Bar: on a later round, the one-piece choice agrees with the stored
three-piece search's choice 2 points more often than the present network's. Error alone
does not count (024). Then speed: the network is ~90% of the search's time, so a passing
network plays 4 seeds; over 350 s a game it needs SIMD work on the wider layer first
(a GPU evaluator is allowed since 2026-11-19 and would lift the 350 s ceiling). Then one band taught (V29@20, 036's stage 3
recipe) against the same recipe with the present network on the same seeds.

**Status: closed 2026-11-21, width alone does not reach the bar.** `043` fitted 036's
stage-2 sweep-3 targets twice, the same 231-256-128 net (baseline, 74.14% agreement with
round 3's stored three-piece search) and a Net2Net-widened 231-512-256 net (wide, 74.56%).
On round 3 alone that is +0.42 points against a 2-point bar; step 0b then judged the same
two exports without a refit on rounds 4 and 5, paired on the same votes: +0.51 (95%
+0.38..+0.64) and +0.50 (+0.37..+0.63), each McNemar p at or below 3e-14. The gain is real
and about a quarter of what the bar asks; every interval excludes +2. Rounds 4 and 5 are
out of sample for both fits, and on round 5 the round's own player (`value_sweep5`, 74.11%)
still beats wide by 0.57 points, so widening did not close the distance to a later search.
Wide also evaluates about 2.5x slower than narrow, which matters given the network is ~90%
of the search's time. Decision rule, written before step 0b landed: a paired gain under 2
points on every round with intervals well under 0.5 points closes C on width alone; it did.
Commits `a151553` (code), `03614d1` (step 0), `6ea124f` (step 0b), `54fce27` (wording from
step 0's review). Step 0b is under an independent read-only reproduction (review worker
ses_71b5848c493ec2cecd93) - this paragraph's numbers are not independently checked until
that lands.

**The all-band half of C is not fitted and is a plan-shaped gap.** A single all-band network
(lines as an input) needs training rows with 320+ lines; 036's stages 1 and 3 both teach
230-319 and no 320+ rows exist in the stored targets. It would need 031's 30 Hz games
rescaled to one value scale (034's c) or new games at 320+, and a native change to the input
layout - not a join of stored targets. Not started; it is recorded here so a later step can
pick it up deliberately rather than by accident.

**D. GPU expert iteration** (the owner's RL permission, 2026-11-19: RL as a way to teach
our own search agent, not to replace it). The value networks are taught by our own deeper
search - search-guided self-play, TD or risk-aware value targets - fitted on a GPU card
when one is free. Offline bar first, on stored rounds: the new network's one-piece choice
agrees with the stored three-piece search's at least 2 points more often than the present
network's, and on the 3,000 fixed boards its choices match `v36`'s V18 at least 86% of the
time. Then 4 seeds for speed, then one band taught against the same recipe with the present
network on the same seeds. Hard rule: what comes out is a value for a deep search, never a
policy that plays on its own.

**Status: step 0a measured (2026-11-21), and its numbers change the bar.** `044` step 0a ran
our own deeper commit search on each round's own network, on below-230 votes of rounds 3-5
(2,000 calibration / 1,000 deep / 400 four-root boards a round; every requested board ran;
774 s on 2 CPUs; commits `6633de6`, `5973284`). The calibration arm (036's own setting as a
single-board commit) differs from the stored choice on 17.98% of boards (n 6,000) - the
preview and the reaction-frame flight state that no single-board entry reproduces, so this is
a floor, not a depth effect. The deep arm (third unknown piece from level 18) differs from the
stored choice on 19.97% (n 3,000) and from the calibration arm on 5.17% [4.43, 6.02]; four
roots instead of two moves it 5.08% [3.98, 6.48] (n 1,200, cannot separate the two). Cost:
0.206 s a board for the deep arm against 0.052 for the calibration; so a full round of 116.6k
votes is 3.3 wall h on 2 processes and searching all 1,494,152 training rows is about 86 core
hours (7-8 wall h on 12 processes). The relabel is CPU work; the fits are seconds on CPU, so
the open GPU question blocks nothing in D's offline stage.

**D's offline bar as written is unreachable, so step 0b decides on a different one (methodology
change, mine, reported).** The plan asks the new network to agree with the *stored* three-piece
search 2 points more often than the present network does. Our deep search differs from that
stored choice on 18-20% of boards, so a network taught from it can agree with the stored choice
no better than ~80%, whatever its quality. Step 0b therefore reports the plan's bar for
continuity and decides on: **the fitted network's one-piece choice agrees with `d3_18`'s own
choice at least 2 points more often than the control's does**, paired on the same votes with the
exact McNemar and paired bootstrap 043 step 0b used, control = 043's baseline refit (same fit
recipe and rows, targets = 036's stored values), so the only difference is the targets. The
plan's 86%-agreement-with-`v36` part stays as a guard that the net has not left v36's
calibration: failing it while the deciding bar passes makes the candidate marginal, not a pass.

**Step 0b (next): relabel with the deep search, refit, judge.** Relabel the 1,494,152 stage-2
training rows (rounds 0-2) with `d3_18`'s values, using each round's own network; refit V18 with
036/043's settings and seed on those targets; then the bar above on rounds 3-5. The relabel is
one detached CPU run (~7-8 wall h on 12 processes) that the lead launches with a progress watch.
A caveat to keep in view when reading it: the deep search moves only about 5% of commit choices
and its own value advantage on those boards is 0.09-0.15 Tetrises, so a near-null result would
not be a surprise; C's doubled width bought 0.42-0.51 points against the same 2-point bar.

**Status: step 0b fails at 240,000 rows (2026-11-21), and fails negative.** Run
`lw-d5e6d0273be2` (631.8 s wall, CPU, ABI 29; 036/043's fit recipe and torch seed 226; both
arms 175 steps from `stage2/value_sweep2.bin`) fits 036's stored targets against the
relabelled deep targets on the same 240,000 rows (71,955 played, 168,045 child, relabel seed
45; teacher `d3_18` with each round's own network). Pooled primary (agreement with `d3_18`'s
own choice, 6,000 votes): control 80.87%, treatment 79.67%, **-1.20 points** (95% -1.92..-0.53,
exact McNemar p 0.00111), and every round is below control (-1.70 p 0.0102, -1.35 p 0.034,
-0.55 p 0.428), so neither the 2-point margin nor the no-round-down condition holds. The
plan's stored-choice bar is also negative (-0.53 points, p 0.132). The guard passes (treatment
92.28%, control 91.11% agreement with v36's V18 on 3,000 boards; minimum 86%). Step 0a's
disagreement counts were reproduced exactly (197 / 185 / 217 boards a round) before judging.
A read-only worker re-derived every count, both bar flags, the guard and the verdict with
`experiment044`'s own paired code and confirmed the json; it could not rebuild the bootstrap
intervals exactly (the json keeps no vote order) but bounded them over 40 random orderings,
and every recorded interval falls inside. Record:
`experiments/044-deep-targets/step0b-240000.{json,md}`.

**The fit-length confound is removed and the answer is the same: D closes negative
(2026-11-21).** 240,000 rows gave two target sets only 175 steps where 036's full set gives
about 1,094, so the first run could have been under-fitting the new targets rather than the
targets being wrong. A full-set relabel (`lw-5f940cd57db2`, 18,813 s, 1,492,687 rows) wrote
`deep-targets-1494152.npz`; **1,204,237 rows (80.7%) moved by more than 0.1 Tetrises** from
036's stored values. `step0b --rows 1494152` (`lw-bf1c33c32735`, 631.6 s) then fitted both arms
at 1,093 steps and judged them on the same 6,000 votes: pooled primary **-1.38 points**
(95% -2.10..-0.60, exact McNemar p 0.00048) with every round below control (-1.30 p 0.078,
-1.70 p 0.00887, -1.15 p 0.111); secondary (the plan's stored-choice bar) -1.40 points, p
0.0002; guard passed (treatment 89.45% against control 88.00% agreement with v36's V18, min
86%). Treatment's final training loss 0.0966 against control's 0.2647, so the arm fits its
targets almost exactly - this is not an underfit. Numbers re-derived from the files by the
lead; **no independent worker review** (the daily coding-session cap refused a read-only
start), so a review is owed when sessions reopen. Record:
`experiments/044-deep-targets/step0b-1494152.{json,md}`. **D is closed negative**: teaching
V18 from our own deeper search moves it away from that search's own choices on later rounds
(same direction as 042 B, 040, 037). Step 0a's relabel cost is moot for this direction.

**Lead decision 2026-11-21, after 045 - SUPERSEDED 2026-11-22, kept for the record.** It read
"20 Hz closes at +48,795 as the format's result". The owner's goal of 2026-11-21 replaced the
+100k bar with no finish line, so no format is closed on a number, and 20 Hz continues at
step 6 (047). One structural option stays parked, not started: C's all-band half, a value net
above 320 lines. It needs training rows that do not exist yet (031's 30 Hz games rescaled
through 034 c, or new games) plus a native input-layout change, about 2 days before any game
is played, and it rests on the same width evidence that gave +0.42/+0.51/+0.50 points against
a 2-point bar. 047 is tried first because it is an hour of games and prices the same band
from a network we already have; C's all-band half stays the step to start if 047 fails and
the owner wants the 320+ net pushed.

### Step 5 - Experiment 046: the wide third unknown piece (`d3w`) at 30 Hz

**Status: FAIL, closed 2026-11-22.** Code `src/block_stack_ai/experiment046.py` (commit
a37c187, 22 tests, worker ses_5fa45c2c9aca8ee17187); plan, predeclared bar and brief in
`experiments/046-wide-search-30hz/`; numbers in that folder's [notes.md](experiments/046-wide-search-30hz/notes.md)
and `table.json`. 500 probe B games, gate 28/28 on the stored base rows: `d3w` **+8,472**
(95% -20,221 .. +37,270) against `d3v18`, both bar parts missed, at 2.48x the cost (630.4 s
a game against 254.4). Bands 18 and 19-28 identical by construction; 29-38 +4,398 (-4,556 ..
+13,290) and 39+ +4,074 (-21,991 .. +30,144) - all inside the noise. As predeclared, **30 Hz
search closes as a lever** at 30 Hz, with 041's `n18`/`n29`; the step after it is 048.

**Question.** 040 measured `d3w` (third unknown piece at the commit, four roots, k 4, k2 2,
from level 29; `deep3` [29,1000,4,4,2]) at 20 Hz only, and it lost (-8,297). At 30 Hz the
whole `d3v18` gain came from that same lever (041: `d3` +114,085, `d3v18` +204,215 on
probe B), so "wider, not deeper" is unpriced there. Does `d3w` beat `d3v18` at 30 Hz on the
same seeds?

**Method.** One change, networks unchanged (032's V18 below 230, 030's V29 at 230-319,
031b's V39' from 320). Probe B (500 seeds, `runs/041/probe_b_seeds.json`), paired by seed
against `runs/041/b_d3v18.jsonl` (500 stored `d3v18` games, mean 2,580,002) - no new base
games. The pairing licence across fallgorithm commits is the gate: 046's `d3v18` replays 28
stored probe B rows field for field through 046's own code path, on the same engine and
native library (sha256 + ABI); `play` and `table` refuse otherwise.

**Bar (predeclared, committed before any game).** Paired mean gain at least +15,000 per
game AND the 95% bootstrap interval's lower end above 0 - PLAN section 5's standing rule
(041's bar), one arm, no multiplicity correction.

**Compute.** CPU only; the GPUs stay with chess-model (pid 830615, 852015). `time` measures
`d3w` on 4 seeds x 7 copies first; from 040's `d3w`/`d3` ratio (x2.78) and 041's `d3v18`
(254.4 s a game at 28 jobs), expect about 700 s a game, about 3.5 h for the set. Over 600 s
a game the screening set still plays; only a record attempt needs the owner's OK first.

**What each result leads to (settled 2026-11-22).** The result was +8,472 with the interval
spanning 0, the middle branch: 30 Hz search closes and step 7 (048, the late-network
re-teach) is the 30 Hz step, starting from `d3v18`'s stored games. The arm is recorded and is
not quoted as a result.

### Step 6 - Experiment 047: the 20 Hz mid-network swap

**Status: predeclared and code in progress, 2026-11-22 (one probe-A arm, ~1 h of games).
Bar and decisions in `experiments/047-20hz-mid-swap/predeclared.md` (committed bef449e,
before any game), plan in that folder's `plan.md` (0abe7a4). The stored probe A base's own
29-38 Tetris share of lines is 0.5927 (measured with `experiment041.band_style` on
`experiments/038-level39-20hz/games/v36-A.json.gz`, 2026-11-22), so the arm needs 0.6427.

**Question.** `v36` and `d3v18` run the same search (commit 18, k 4, adjust 8x8 to 28,
`deep3` [29,1000,2,2,2]); only the 230-319 network differs (036 stage 3 `value_sweep1`
against 030's `value_sweep8`). 20 Hz band points put the room at 29-38: the format leads
bands 18 and 19-28 and is 22k from the 39+ ceiling. Does `v36` with 030's V29 at 230-319
score more at 20 Hz?

**Method.** One change. Probe A (500 seeds), paired against `v36`'s stored probe A games
(`experiments/038-level39-20hz/games/v36-A.json.gz`, sha256 pinned; `experiment040.stored()`
validates agent, search, format and seed list). Bar predeclared before the first game:
paired mean gain at least +25,000 per game AND the 29-38 Tetris share of lines up at least
+0.05 (the format's room is mix, not survival; both parts, because a mix gain that costs
total points is not a gain).

**Rules.** One change only: the 230-319 network is the only variable. 041's `n29` (the same
network under 041's search at 30 Hz) failed on probe A, so a fail here is a live
possibility; the arm prices the swap at 20 Hz, where the search is different.

**What each result leads to.** Pass: the 20 Hz record agent's mid network changes and the
record attempt follows (gate, development, held-out). Fail: the 20 Hz mid network is closed
with this search, and the next 20 Hz idea has to come from teaching (042 A/C) or something
new; 30 Hz continues regardless.

### Step 7 - Experiment 048: the late-network re-teach at 30 Hz

**Status: CLOSED UNRUN 2026-11-24 on its free look.** 031's 500 stored 30 Hz games were
replayed input for input (no games, no training, both GPUs were chess-model's) to ask the one
question a re-teach of V39' could answer: does V39' overprice the board shape 050's own
declines showed, a rising middle (max height of columns 3-6 >= 14) with the well in column 0?
At 115,546 decisions at 320+ (488 games reach 320, 184 at the cap): the matched-line bias of
predicted minus realised points, high middle against low at the same exact line count, is
**+30,707** (95% +21,857 .. +39,447) - the value leg passes - but high-middle boards are
**2.7%** of those decisions (3,174), not the 25% the gate required, and among the 184 games
that reach the cap the same bias is **-32,229** with a high share of 0.005. The sign reverses
once survival is conditioned away, so the +30,707 is the signature of a game about to die, not
a value error the search can act on. The threshold sweep (cuts 8/10/12/14/16/18 rows,
`freelook-sensitivity.py`) shows no cut both common enough (>= 25%) and worth >= 23,000, and
capped-only is negative at every cut. Gate fixed in `freelook.py`'s docstring before the
analysis ran: run only if the matched-line bias is >= 23,000 with a 95% interval above 0 AND
the shape is >= 25% of decisions. Numbers and bands:
[experiments/048-30hz-late-reteach/freelook.md](experiments/048-30hz-late-reteach/freelook.md),
raw output `freelook-30hz.json.gz`. No game bar was predeclared because no game runs. Commit
0974895. One side finding worth keeping: V39' under-prices 320+ boards in absolute terms
(mean plain value 228,037 against 298,040 realised, -70,003) and the shortfall shrinks as the
lines approach the cap - the staged value of remaining points, which is why any net comparison
at 320+ must be at matched line counts.

**Status before that (2026-11-22): NEXT after 047, once 046 failed** - 046 closed 30 Hz
search as a lever, so teaching was the only unmeasured 30 Hz lever left.

**Question, premise corrected 2026-11-22 (lead, before predeclaring).** This step first
said the 30 Hz networks "were taught at 20 Hz" and ordered V39' first; my commit c7dd4c2
mended only the V39' half of that and was still wrong, so it is stated in full here.

All three of `d3v18`'s networks were **taught at 30 Hz**: 033's plan, line 10 - "Everything
so far was trained and judged at 30 taps a second" - and 030's V29 (4 Nov) and 032's V18
(6 Nov) both precede 033, the 20 Hz track. V39' was taught at 30 Hz too (038's plan, line
22). So no network of `d3v18` is a 20 Hz network, and none of them is a format fix.

What none of them was taught under is **041's deeper search** - commit 18, k 4, adjust 8x8
to 28, deep3 [29,1000,2,2,2], the third unknown piece from 29 - which is the search
`d3v18` actually plays. The question is therefore one question, not three: does a network
taught by *our own deeper search* beat the one taught by 027's shallower one? 044 option D
already asked exactly that at 20 Hz for V18 and closed **negative** (-1.38 points pooled,
95% -2.10..-0.60, every round down), and 036's history prices a re-teach at +14.6k n.s.
once the imported network is credited.

**Which network, if any.** Chosen by priced room, not by provenance. At 30 Hz the 29-38 mix
is already 0.724 (against 20 Hz's 0.586) and 39+ carries the room: share 0.3305 -> 0.40 is
+65,550 on the 2,000-game mean at held band lines, -> 0.50 is +159,828
(`experiments/050-39plus-tetris-premium/share-arithmetic.py`), and 046 just closed search as
the route to it. So if step 7 ever runs, it is **V39' at 320+ under 041's search, first**, because that
is where the 30 Hz money is - not V29 and not V18, whose bands are not behind. The order
c7dd4c2 set (V29 then V18) is withdrawn for that reason, not because V39' is a 20 Hz net.

**How the step was ordered (2026-11-23, superseded).** 049 and 050 were both closed unrun by
their free looks (steps 8 and 9), which left this step's +10-20k for 12-15 h as the best 30 Hz
gain per day I could name. The free look above then showed the mechanism it would have taught
against does not exist, so it was closed instead. The method below is kept as written: it is
what the step would have done.

**Method.** 042 A's recipe at 30 Hz, one network at a time (V39' on the 320+ rows first, as
the paragraph above argues; V29 at 230-319 and V18 below 230 only if that lands), 036's
targets, at most 2 sweeps each, style guards on every probe (garbage-board
gap not weaker than the warm start's; deaths at 230-319 at most the base's +10). Training
rows from `d3v18`'s stored games (probe B and `comparison` at 30 Hz; nothing new is played
just to train). Bar predeclared before the first fit: on probe A at 30 Hz, paired gain at
least +15,000 with the interval above 0 against the same search with the warm-start network.

**Why it is third.** 036's history prices a re-teach at +10-30k at best once the imported
network is credited (stage 2 never beat 032's V18; the pure re-teach terms were +14.6k n.s.
and +38.2k with a scale fix), and 041's `n18`/`n29` show a network swap does not transfer
from 20 Hz. It runs only after the two cheaper levers are priced.

**Not in the order (closed or parked).** Level-39 preparation at 20 Hz (038: the price
before 330 is 5-25 times the return). Higher lambda alone (037). A wider adjust (035:
929 of 1,000 games identical). More than 2 re-teach sweeps (036).

### Step 8 - Experiment 049: 038's column-0 lead bonus at 30 Hz

**Status: CLOSED UNRUN 2026-11-23 on its free look.** The premise below - that a 30 Hz game
has 81 lines after 330, so a lead over the well has somewhere to go - is true about the room
and false about the conversion. The free look (031's 500 stored 30 Hz games replayed, no games
played) fitted lead at 330 against what follows: +6,179 points and +0.951 lines a row, both
intervals spanning zero on 37.9%-censored data; the four readings in
`experiments/049-30hz-lead-bonus/freelook.md` give 3,898-15,418 points a row, and the bar
needs 2.4-3.8 rows against the 1.30 rows 038's affordable arm builds. The lead does not
survive either: of 370 games alive at 330 and 400, mean lead falls +2.42 -> -0.61 rows. The
rest of this section is kept as it was written - it is what the step was going to ask, and why
it was worth pricing - but no arm is played and no `predeclared.md` is written. Commits
`f7148a8`, `9590ef0`.

**Written in 2026-11-22 (on the Fable consult's answer).** 046 closed 30 Hz search as a lever
and 048 was parked behind this step, so the 30 Hz question was whether a lead over the well
converts to lines at 39+, where these games actually die.

**Question.** 038 asked this at 20 Hz with every network frozen and no arm qualified: the cheap
arm `t315_a` built 1.30 rows of lead at 330 lines for 13.8k points lost before 330, and the
strong bonus built 2.3-2.5 rows for 50.8-114.0k, against a return of only +2.7k to +5.0k after
330 lines. A 20 Hz game that reaches 330 lines has 2.97 lines left in it, so the lead had
almost nothing to buy. At 30 Hz `d3v18` dies at 400-429 lines (163 of its 500 probe B games at
400+ lines, 113 at 420-429) and earns 496,471 points a game in band 39+ - two orders more room
after 330 than 20 Hz had. The 20 Hz no is therefore not evidence about 30 Hz, and this is the
cheap way to find out: no training, no new networks, the native lead-bonus path 038 built and
wiring-checked at `67d501e3`.

**Arms (038's own two, unchanged).** `t315_a` (bonus from 315 lines, beta 0.25) and `t300_a`
(from 300 lines, beta 0.25) - the two that stayed inside 038's cost limit at 20 Hz. The strong
betas (0.75) are not re-run: at 20 Hz they cost 3-8x the allowed price and cost 1-60 games'
worth of P(330), and nothing at 30 Hz prices them differently.

**Method.** `d3v18` (041's search, its three networks, 30 Hz), paired by seed against the
stored base `runs/041/b_d3v18.jsonl` (500 probe B games, mean 2,580,002, search commit 18,
library `67d501e3`, ABI 29 - no new base games are played). Gate first: 28 stored base games
replayed through the bonus path at beta 0, input for input. Then 28 games of one arm for the
timing, then 500 games an arm at 28 jobs. Bar predeclared before the first game
(`experiments/049-30hz-lead-bonus/predeclared.md`).

**Bar.** On the 500 probe B seeds, paired by seed against the stored base, an arm passes when
BOTH hold: paired mean gain at least +15,000 points a game, and the 95% bootstrap interval of
that gain has its lower end above 0. Guards reported, and a guard failure is a failure of the
mechanism even when the points pass: P(330) falls by at most 2 points (10 games), and deaths at
300-329 at most the base's + 10. Also reported: 39+ Tetris share of lines, points and lines by
band, deaths by 10 lines, and seconds a game (a run over 600 s a game is reported with the
number; PLAN section 7's 30 Hz trigger).

**What each outcome leads to.** Pass: preparing the well for 39+ is a live 30 Hz lever and the
next step is a predeclared record attempt with the winning arm. Fail: a hand-designed board
bonus before 330 is closed at both formats; the 30 Hz ideas still open then were teaching (048)
and the 39+ mix, which has no mechanism. Neither outcome reopens search (046) or the network
swap (041). Both of those are now closed too: teaching (048) unrun on its free look on
2026-11-24, and the 39+ mix by 049 and 050.

**Why this ran before 048 (2026-11-22).** Gain per day: 049 was ~2.5 h of games and no
training; 048 is 12-15 h at a +10-20k expectation with 044 D already negative, and its training
rows would need replays because the stored `d3v18` rows carry no boards. The free look then
took 049 out of the order at no cost, which leaves 048 as the 30 Hz step - the order the
pricing pointed to once the cheaper question had an answer.

### Step 9 - Experiment 050: a 39+ Tetris premium at 30 Hz

**Status: CLOSED UNRUN 2026-11-23 on its free look.** No `predeclared.md` was written and no
arm was played. Section 3's order paragraph has the decision and its numbers;
[experiments/050-39plus-tetris-premium/freelook.md](experiments/050-39plus-tetris-premium/freelook.md)
has the detail and the caveats. Raw output `freelook-30hz.json.gz`, regenerated by
`freelook-30hz.py` from 031's stored games.

**Question.** The 39+ mix is the largest 30 Hz room on paper: band multiplier 46.01 against
34.88 for 29-38 (least squares on band base values, 500 probe B games, fit within 54 pts),
Tetris share of lines 0.3305 against 0.724, and raising the 39+ share from 0.3305 to 0.40 is
+65,550 at held band lines (`share-arithmetic.py`, recomputed 2026-11-24; the earlier
+65,731 was written without a script behind it). 046 closed 30 Hz
search as the route to it, so the question was whether a *search-only premium on real
four-line clears from 330 lines* - added on top of `clear_reward`, never replacing it - could
move the agent into that room without a hand-shaped board bonus (the 049 family).

**Why it was priced first, not run.** It is a hand-authored departure from true points, like
049, and 049's free look killed that family for nothing. A premium's only honest channel is
that the agent declines a Tetris it could take; that is countable from stored games.

**What the free look found, in one paragraph.** From 330 lines a four-line clear is reachable
at 2,894 of 102,925 identified decisions (2.8%, and always with an I); the agent plays one
5.72 times a game and declines 0.07, i.e. 36 in 500 games. Thirty-three of the 36 are in games
that finish at the 430 cap, at 426-429 lines, and only 2 of the 316 games dying below the cap
contain a single decline. Paying every declined Tetris its own board's full 48,000-58,800 is
+4,234 a game (95% +2,705..+5,880) against the step's +15,000 bar, and +353 with the capped
games excluded. The other channel - a well ready for the I - has no gap: it holds at 18.8% of
decisions and is flat from 320-339 (0.178) to 420-439 (0.216), and the agent cashes 94.4% of
I-on-a-ready-well spawns.

**What this closes.** A Tetris premium at 39+ at 30 Hz. With 049 it also closes the whole
hand-authored board-bonus family at both formats: 038 at 20 Hz, 049 and 050 at 30 Hz. What it
does not touch: 30 Hz search (046), the network swap (041), the 20 Hz mid swap (047) and the
20 Hz levers closed in 039/047. The last open 30 Hz idea was teaching (048, step 7); its free
look closed it unrun on 2026-11-24, and 051 (the value's own price of a remaining line) closed
unrun on 2026-11-25, so **no mechanism-class lever is open at either format**.

### Step 10 - Experiment 051: the value's price of a remaining line

**Status: CLOSED UNRUN 2026-11-25 on its free look.** The gate was committed alone at `d04c32c`
(`experiments/051-value-line-slope/predeclared.md`) before any code, as 045's protocol requires;
the free look and the close are `6eb26ba`. No games, no training, no GPU. Detail, and the two
estimator errors of mine thrown away before write-up:
[experiments/051-value-line-slope/freelook.md](experiments/051-value-line-slope/freelook.md).

**Question.** 048 measured that V39' is off by a *level* at 320+. 051 asked a different question,
and had to be free-looked precisely because it looks like a rate: does the net systematically
under-price each remaining line by 2,000+ points, over and above that level bias, in a way the
search could act on? If it did, re-teaching on matched-line targets would be a new mechanism
rather than 044's already-failed one.

**The gate, and its one defect.** Primary window 320-399; gap = realised minus net points a line;
bar minus 2,000 with a 95% interval above 0; plus (b) a rank-0 flip count on 480 boards and (c) a
ceiling. The gap came out **-2,956 (95% -3,153..-2,756)** and passes its letter. It was not
believed: **a per-line rate is a rate**, so it must be band-invariant, and it is not - -2,956 at
320-399, -2,725 at 340-379, -1,856 at 360-399, -946 at 380-419, -460 at 390-419, with the
interval reaching 0 exactly where 048's drift column is smallest (+679 at 390-419). Inside a game
the line count *is* the variable that moves the level bias, so a within-game slope on lines cannot
separate a rate error from a level error. Gates (b) and (c) were therefore not measured: a rank-0
flip count on boards from the same 320-399 range would inherit the same confound.

**What the free look settled on the way.** The base was reproduced first (500 games, 488 reach
320, 184 at the cap, high-middle share 0.0275, matched-line bias +30,706.5, capped-only -32,229 -
exactly 048's own headline), so the file is known to be the one 048 used. V39' discounts its own
value by **1.549% a decision** on pairs that clear no line (n 66,848), and within a game it tracks
points earned at slope 0.130 - which is why the slope has to be *fitted* rather than read off two
decisions.

**What this closes and adds.** 051 does not reopen 048: whether the level compression is
actionable was 048's question and it stays closed on shape (2.7% of decisions) and sign reversal
(-32,229 on capped games alone). 051 rules out "V39' under-prices each remaining line by
2,000-3,000 points in an actionable way, over and above the level bias". Its lasting addition is
the evidence rule now in section 5: a free-look gate on a **rate** must be shown band-invariant,
or it is a gate on a level.


## 7. Replan triggers

When any of these happens, change the plan (or stop the step) and tell the owner afterwards with the reason and what the plan is now. Bring it to them first only if the change is irreversible, is expected to take over 7 days, needs a push, or changes what "best" means:

1. **A record is set** on `comparison` at either format (say so; the format is not done - a
   new record only re-prices the next lever. Ask the owner only if the next step would
   change what "best" means or cost over 7 days).
2. **The format audit finds a rule difference worth more than ~20k**, or one that cannot
   be sized without playing games.
3. **`v36` or `v39r` on `comparison` is more than ~25k from its held-out mean** (the
   held-out set has hosted every record attempt since 012).
4. **A step would need more GPU time than the cards can spare** (both are other projects';
   a day or two on a card when it frees is fine), or a game setting over 350 s at 20 Hz
   (600 s at 30 Hz), or a run over 2 days on 28 threads.
5. **The gate or a wiring check fails** (stored games do not replay on the current build),
   or `../block-stack` moves to a new commit.
6. **Two experiments in a row at one format end without a record** (after 037 and 038,
   040 failing at 20 Hz counts: decide whether 20 Hz effort goes to B/C or waits behind
   30 Hz, and say why).
7. **A re-teach sweep collapses** (a probe 100k or more below its warm start) or a guard
   fails on the first sweep.
8. **041's arms all gain under +15k** at 30 Hz.
9. **Unused start states fall below 2,000**, or a training plan needs more than are left.
10. **The machine is too loaded** for a run to finish within twice its estimate.
11. **BetaTetris publishes a new table or model**, or the owner supplies a different
    reference.
12. Any result that makes a later step's premise false (for example, 039's band table
    showing the 20 Hz gap is below level 29, where this plan has no step before 042).

## 8. Open questions

* **The margin - superseded (owner, 2026-11-21).** The 2026-11-19 reading ("clearly
  beaten" = +100k with the interval's lower end above +50k) is a reporting yardstick now:
  the goal is the strongest agent we can build, with BetaTetris as a yardstick and no fixed
  finish line. Section 1 has the goal in force.
* **Which BetaTetris setting is the reference.** This plan uses the best mean (Normal /
  high aggression). Its low-aggression setting has fewer early deaths (89.72% reach 330
  at 20 Hz against 74.89%); if the owner also cares about consistency, a second bar on a
  low percentile or on reach-330 should be added after 039's table exists.
* **How comparable the randomisers are.** BetaTetris's README says its Markov-style and
  real RNG averages differ within its error margin; 039's audit should confirm what the
  v1.0.0 table used.
* **Priority between formats once both have open work** (after 041). The plan's default
  is the format further from its target.
* **StackRabbit.** The goal names it too; its headline result (level 237, no line cap) is
  a different format and is not planned here.
