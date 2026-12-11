## Abstract

<div class="tldr">
<strong>Fallgorithm</strong> plays classic NES Tetris under human limits (20 or 30 taps a second, 300 ms reaction time, level 18 start, the level-39 double killscreen, a 430-line cap). It plays by search, not by a policy: an exact, frame-by-frame reachability search finds every placement the controller can make. A pruned expectimax over up to three unknown pieces then picks a move, and three small value networks, taught by backing up the agent's own search, score the leaves. On 2,000 start states per format that no record agent had seen, it beats the best setting of BetaTetris v1.0.0 by <strong>+118,546 points a game at 30 Hz</strong> (95% <span class="ci">+103,835..+132,829</span>) and by <strong>+48,795 at 20 Hz</strong> (95% <span class="ci">+36,860..+60,725</span>). It runs on one CPU core with no GPU at play time.
</div>

<div class="metric-strip">
  <div class="metric-card">
    <div class="metric-value">+118,546</div>
    <div class="metric-label">vs BetaTetris Normal/high at 30 Hz<br>(2,580,785 mean, 2,000 games)</div>
  </div>
  <div class="metric-card">
    <div class="metric-value">+48,795</div>
    <div class="metric-label">vs BetaTetris Normal/high at 20 Hz<br>(1,928,637 mean, 2,000 games)</div>
  </div>
  <div class="metric-card">
    <div class="metric-value">3 × 370 KB</div>
    <div class="metric-label">float32 value networks, CPU only<br>(~3 core-min a game at 20 Hz, ~5 at 30 Hz)</div>
  </div>
  <div class="metric-card">
    <div class="metric-value">43.6%</div>
    <div class="metric-label">of 30 Hz games reach the 430-line cap<br>(98.0% reach level 39)</div>
  </div>
</div>

Fallgorithm is a research project that set out to build the strongest NES Tetris agent it could. It works under the same human-like rules as BetaTetris's public benchmark, and it follows a third route: neither BetaTetris's large reinforcement-learned policy network nor StackRabbit's hand-tuned evaluation, but deep exact search guided by a value that the search teaches itself. Development stopped in December 2026 with two standing records, `v36` at 20 Hz and `d3v18` at 30 Hz. The 58 numbered experiments behind them (000–057), successes and failures alike, are kept in the [experiment records](https://github.com/HarmonChew/fallgorithm/tree/main/experiments).

## Motivation

Classic Tetris at level 18 and beyond is a game of limited hands. A piece can only reach a column if the player can tap it there before gravity locks it in place. At level 29 gravity drops a piece one row every frame, and from level 39 (330 lines, in the double-killscreen ruleset) it drops two. Whether a placement is legal therefore depends on tap speed and reaction time, not just on the board. BetaTetris's published benchmark fixes those limits so agents can be compared fairly:

- **Tapping:** at most one press of a kind every 3 frames (20 Hz) or 2 frames (30 Hz, the NES ceiling, since a tap needs a release frame).
- **Reaction:** 300 ms (18 frames). The agent must commit to a plan at the spawn without seeing the next piece, and can only re-plan once the preview is "seen" at frame 18.
- **Game:** level 18 start, NTSC timing, double gravity from level 39, and a stop at 430 lines.

The two best-known strong agents take opposite routes. BetaTetris's network was trained by reinforcement learning on large compute and plays with little search. StackRabbit hand-engineers an evaluation function. Fallgorithm's rule was to do neither: **an online, exact expectimax over the moves the limits actually allow, with a small learned value at the leaves, taught by backing up the agent's own search**. The question was how far that route goes.

## Game Demo

These are real games, replayed frame by frame from the agent's own controller input on the [Block Stack](https://github.com/HarmonChew/block-stack) engine it played on (commit `4d46782`). Each replay ends on the stored final score and state hash. The last pair is one held-out start state played by the 30 Hz record before `d3v18` (`v39r`, Experiment 031b) and by `d3v18` itself. The NES randomiser follows the player's timing, so the pieces soon differ. They clear almost the same lines (431 against 432), and `d3v18` scores +156,380 more: +217k before level 29 (51 Tetrises against 41) and +114k at 29–38, giving back 175k at 39+.

<div id="replay-root" class="replay"></div>

To watch the record agents play live, and change their tap speed, reaction time and search depth mid-game, open **Live AI** in [Block Stack Arena](https://github.com/HarmonChew/block-stack-web). It runs the same search and networks compiled to WebAssembly, and replays the native record games exactly at the record settings.

## Method

<figure class="method-fig" id="fig-arch">
  <img src="static/images/architecture.svg" alt="Fallgorithm's search and value pipeline">
  <figcaption><strong>Figure 1.</strong> One decision. Complete reachability lists every placement the limits allow, with the inputs that reach it. The commit decision at the spawn searches one to three unknown pieces deep. The adjust decision at the reaction frame uses the real preview. Leaves are valued by the network for the game's line band, and each network is taught by backing up the agent's own search on boards from its own games.</figcaption>
</figure>

### Complete input-limited reachability

A placement is legal only if a frame-exact sequence of presses gets the piece there before it locks. The rules for that sequence are separate shift and rotation timers at the format's tap interval, gravity on the NES schedule, and two rows a tick from level 39. Fallgorithm runs a breadth-first search over piece poses, frame by frame, and keeps every reachable final placement together with the per-frame input masks that produce it, late tucks and spins included (Experiments 010–011). Ported to C++, it plays the Python reference's games input for input, 133× faster. Every search above it works on these exact placements, so the agent never plans a move it cannot execute.

### Expectimax under a 300 ms reaction

Each piece gets two decisions, mirroring the human limit:

- **Commit (at the spawn, preview unknown).** Each placement is valued by an expectimax over the next unknown piece, weighted by the NES randomiser's piece odds given the last piece. From level 18 the best 4 are then re-scored two unknown pieces deep, and from level 29 the best 2 of those are re-scored three unknown pieces deep (Experiments 026, 027, 035).
- **Adjust (at frame 18, preview known).** Up to level 28, the best 8 current placements, each paired with the preview's best 8, are re-scored with one more unknown piece. The agent switches target if the preview changes its mind.

Search depth paid each time it was added on the way to the record agents: +236k for an expectimax commit from level 29 with a deeper adjust (026), +61k for two unknown pieces from level 29 (027), +145k at 20 Hz for 035's deeper search (two unknown pieces from level 18, three from 29; 035b), and +157k at 30 Hz for that search plus a re-taught V18 (041; the search alone was +114k on its probe). Beyond that it was flat (040, 046).

### Three value networks, one per line band

A leaf's value is the points its clears earn, plus a learned estimate of the points the rest of the game will score from the board left behind. Each estimate is a small multilayer perceptron with 231 inputs (the 200 visible cells, 18 board features, the speed band, lines left to the cap, the I-piece drought and the last piece), two hidden layers of 256 and 128, and float32 weights of about 370 KB. It runs on the CPU with no GPU. Different parts of the game want different play, so each record agent uses three networks by line count: **V18** below 230 lines (levels 18–28), **V29** at 230–319 (levels 29–37), and **V39′** from 320 lines (level 38) to the cap. The two record agents share V39′ but have their own V18 and V29. The mid network carries its format's style: `v36`'s V29 played at 30 Hz loses 149k a game (041), and the 30 Hz V29 at 20 Hz loses 241k (047).

### Teaching the value with the agent's own search

Each network is taught by search in a TreeStrap-style loop. The record agent plays games, with a little exploration. Every board in that band (and some of its children) is backed up by a two-unknown-piece search using the current network, the backups along each game are blended into λ-returns, the network is refitted to those targets, and the loop repeats for a few sweeps (Experiments 023, 029–036). The teacher is shallower than the record agents' own search from level 29. One rule turned out to be essential: **every target in a sweep must come from one value scale**. Mixing an old network's scale with a new one at a band hand-over left a cliff that broke play (Experiment 034).

A new network or search is promoted only through a fixed, predeclared ladder: a 500-seed probe, then the register's 500 development seeds (paired gain of at least +15,000 with a 95% interval above zero), then **Experiment 012's 1,000 held-out seeds**, kept untouched for anything but measuring records.

## Results

### Progression

<figure class="chart-fig" id="chart-progression">
  <figcaption><strong>Figure 2.</strong> Mean score of each record agent at its promotion, from the first agent measured under the benchmark limits (008, a hand evaluation at 0.41M) to the final records. 008–010 were measured on Experiment 008's 300 seeds and everything from 012 on Experiment 012's 1,000 held-out seeds. The dashed lines are BetaTetris v1.0.0's best setting (Normal/high) at each speed, on its own 5,001 seeds. Hover a point for its change and source file.</figcaption>
</figure>

The 30 Hz line climbs in three phases. The first is engineering: native search, tuned weights and rollouts (008–017, 0.41M → 1.80M). The second adds learned values and deeper expectimax (025–027, → 2.13M). The third is search-taught networks per band and the deeper search from level 18 (029–041, → 2.57M). The 20 Hz agent started in Experiment 033 as the 30 Hz record played at 20 Hz (1.49M) with its V29 re-taught under 20 Hz reach (1.71M), and reached 1.92M with 035's deeper search and its own re-taught networks (035b, 036).

### Like-for-like comparison with BetaTetris

To keep the comparison off every seed used for choices, Experiment 039 drew a new **`comparison` set of 2,000 start states** that no record agent was ever fitted, checked or measured on. Each record agent played it once on its own format, with every game gated row by row. Experiment 041 repeated it for `d3v18`. BetaTetris's side is its published v1.0.0 table: 5,001 games per setting, 12 settings. Intervals resample our games and draw their mean from its standard error (10,000 resamples).

| Format | Agent | Mean | Lines | vs BetaTetris Normal/high | 95% interval |
|---|---|---:|---:|---:|---|
| 20 Hz | `v36` | **1,928,637** | 327.1 | **+48,795** (1,879,842) | +36,860..+60,725 |
| 30 Hz | `d3v18` | **2,580,785** | 413.2 | **+118,546** (2,462,239) | +103,835..+132,829 |

Both formats use 300 ms reactions. On survival, 83.1% of `v36`'s games reach 330 lines (level 39), against 74.9% for BetaTetris Normal/high (its safer Normal/low setting survives more often, 89.7%, but scores 118,245 less a game than `v36`). At 30 Hz, 98.0% of `d3v18`'s games reach 330 against 94.5%, and 43.6% reach the 430-line cap against 39.7%.

Both agents also beat every other BetaTetris setting at their speed: Normal/mid by +74,975 (20 Hz) and +151,752 (30 Hz), and every Aggro setting by more. On Experiment 012's held-out seeds the records are **1,915,044** (`v36`) and **2,567,392** (`d3v18`).

<figure class="chart-fig" id="chart-bands">
  <figcaption><strong>Figure 3.</strong> Where the points are. Mean points per game scored in each level band, and the share of lines cleared as Tetrises, for each record agent against BetaTetris Normal/high at the same speed. BetaTetris's band split comes from replaying its 60,012 stored game histories (Experiment 039, <code>clear_mix.json</code>).</figcaption>
</figure>

At **20 Hz**, `v36` is level with BetaTetris before level 29 (+9,456 at 18, +3,595 at 19–28). It wins at 29–38 by +36,514, from both survival and points per line: 83.1% of its games reach 330 lines against 74.9%. Both agents' Tetris shares land within about 1.5 points of each other in every band below 39 (84.9% vs 83.4%, 80.2% vs 81.1%, 58.6% vs 57.6%). Our reading: two very different methods meeting there suggests both are near what 20 Hz reach allows. Level 39 is nearly a wall at 20 Hz for both.

At **30 Hz**, `d3v18` matches BetaTetris at 18 and 19–28 and pulls ahead late: +28,585 at 29–38 and **+87,483 at 39+**, where it keeps a 33.0% Tetris share against 28.8%.

<figure class="chart-fig" id="chart-percentiles">
  <figcaption><strong>Figure 4.</strong> The whole distribution: final score at the 1st, 5th, 10th, 50th, 90th and 99th percentiles for each record agent against BetaTetris's three Normal settings. Toggle the format.</figcaption>
</figure>

The gain is not a few lucky games. At 30 Hz `d3v18`'s median (2,634,140) is above BetaTetris Normal/high's (2,533,200), and its 1st percentile (1,788,483) is far above theirs (1,173,840). At 20 Hz the medians are 1,976,850 against 1,938,860, and `v36`'s bad tail is better too (p1 1,144,989 against 797,440).

### Why development stopped

<figure class="chart-fig" id="chart-closed">
  <figcaption><strong>Figure 5.</strong> Experiments after the records, each measured against the standing record agent in points a game, with its 95% interval where one was reported. None cleared the +15,000 bar (dashed). The shaded band is roughly what a 500-game development screen can resolve (half-widths of about ±22k at 20 Hz and ±29k at 30 Hz). The projected effect (045) and off-scale losses (047, 056b) are marked.</figcaption>
</figure>

Neither record moved after 2026-11-20 across 18 more experiments (042–057; 19 counting 040). Wider or deeper search around the current networks was flat (040: −8,297 and +993; 046: +8,472). Cheaper or faster search was not cheap enough to fund more depth (054A, 054B, 056a). New inputs, losses and a spatial network missed their offline or in-play gates (055, 056b, 057). The December 2026 re-plan, written with an independent second agent, put every remaining low-cost lever at about **+8k to +25k a game, around 1% of the score**. That is at or below what the certification ladder can resolve: a real +15k effect fails the 500-seed development step more often than it passes. The project closed there, with both records standing.

## What Didn't Work

The experiment log keeps every failure. These shaped the method most.

<div class="finding-grid">
  <div class="finding-card"><strong>Re-teaching pays once, then drifts.</strong> Experiment 036's re-taught networks set the 20 Hz record (+60.2k held-out), but its V18 stage never beat its warm start and collapsed at sweep 6 (−214.9k on its probe) with every offline check passing. From then on a network got at most two sweeps, with style guards, and sweeps were judged by play, not by fit.</div>
  <div class="finding-card"><strong>Two value scales in one sweep break play.</strong> Re-teaching V29 at 20 Hz against the true hand-over value dipped to −191k on its probe (034). Boards were on one scale and their children on the old network's inflated one, leaving a 13.7-Tetris cliff at 320 lines. That became the rule: one scale per sweep.</div>
  <div class="finding-card"><strong>Real outcomes are mostly luck.</strong> About 98% of the variance in a game's real outcome after a board is piece-sequence luck (042), so training on real returns needs about 47 games per prefix for a signal-to-noise ratio of 1 (042B data, CONSULT-next-20hz). Search-backed targets were the only usable teacher.</div>
  <div class="finding-card"><strong>Better fit, worse moves.</strong> Relabelling targets with a deeper search let the network fit its targets about 2.7× more closely, yet agreement with the deeper search's own move choices fell by 1.38 points (044). Lower loss was not a better agent.</div>
  <div class="finding-card"><strong>More search around the same networks is flat.</strong> Wider third-piece search (040 −8,297, 046 +8,472), a third piece from level 18 (040 +993), and selective or cached deepening (054A, 054B) all stayed inside noise or failed their cost bars.</div>
  <div class="finding-card"><strong>Hand-authored nudges cost more than they return.</strong> A column-0 lead bonus for level 39 cost 10.6k–50k a row before 330 lines for ~2k after (038). A 39+ Tetris premium, a line-slope correction and a deepest-well input repoint found no lever (the repoint worsened fit by 3.84%; 050–052).</div>
  <div class="finding-card"><strong>Offline wins can be traps in play.</strong> A spatial ConvNet V18 beat the flat network by +5.45 points of move agreement offline, then played −1.90M a game (056b). Its value head had a +647k floor at line 0, enough to value a dead board above zero. Clamped to a narrow guarded band, it was neutral (057: −18,035, interval −97,772..+58,621).</div>
  <div class="finding-card"><strong>Two levers ruled out on purpose.</strong> A clean-board tablebase (058) was declined: it adds depth where depth already tested flat, and stitches two value scales. Manipulating the NES randomiser through input timing was ruled out as against the spirit of the game, even though input timing does shift the piece sequence on this engine.</div>
</div>

## Format Audit and Limitations

Experiment 039 audited the format against BetaTetris's source before any comparison game. They agree on the start, the level table, gravity frames, double gravity at level 39, scoring, the 430-line cap, tap spacing, the 18-frame reaction and the absence of soft drop. The differences found:

- **Randomiser (unsized).** Fallgorithm plays the vanilla NES randomiser, whose 16-bit LFSR advances every frame, so the sequence depends on the agent's timing. BetaTetris uses TetrisGYM v5's seeded randomiser, independent of play. Both use the same piece-picking rule, and piece statistics agree: I-piece share 13.92% on their seeds against 13.90% for the ideal NES chain, with matching drought frequencies. But the score effect of the difference cannot be measured without playing both randomisers, which was not done.
- **Inputs (in our favour, small).** Our shifts and rotations have separate timers, and complete reachability allows any number of late tucks and spins. BetaTetris allows one tuck after the initial taps. These matter only for spins and tucks at level 29 and beyond. They could be bounded offline by building BetaTetris's move search, which was not done.
- **Locks in the hidden rows** are legal for us (as on the NES) and a top-out for BetaTetris. Our first piece gets the engine's first-piece delay. Both are tiny.

No difference was found worth ~20k in a known direction. Our sides are measured on 2,000 games each, against BetaTetris's 5,001. Records were certified only on Experiment 012's held-out seeds, kept untouched for that purpose.

## Reproducibility

Everything here is generated from the repository. `scripts/build_whitepaper_data.py` rebuilds `docs/static/data/` from the experiment records, the local `runs/` files of the two `comparison` runs (not committed; the CSVs below are their retained copy) and Block Stack Arena's recordings. It recomputes every chart number and both intervals, and stops if a record mean or either headline gain differs from the experiment notes; Figure 5's rows are transcribed from the notes. `docs/static/js/check-games.mjs` replays every demo game and checks its final score, lines, frame count and state hash. Per-game results of both `comparison` runs are downloadable: [`comparison-20hz.csv`](static/data/comparison-20hz.csv) (`v36`) and [`comparison-30hz.csv`](static/data/comparison-30hz.csv) (`d3v18`).

```sh
# build the native library against Block Stack at the record engine, 4d46782
git -C ../block-stack checkout 4d46782
.venv/bin/python scripts/build_native.py
# re-play stored held-out games input for input (each gate rewrites its committed JSON)
PYTHONPATH=src .venv/bin/python -m block_stack_ai.experiment039 gate --jobs 28      # 28 v36 + 28 v39r games
PYTHONPATH=src .venv/bin/python -m block_stack_ai.experiment041eval gate --jobs 28  # 28 v39r, d3v18's base
# d3v18's held-out games store no inputs; it is replay-checked through its demo game below
# rebuild this page's data (needs the local runs/) and check the demo games
.venv/bin/python scripts/build_whitepaper_data.py
node docs/static/js/check-games.mjs
# serve the page
python3 -m http.server -d docs 8000
```

```bibtex
@misc{chew2026fallgorithm,
  title  = {Fallgorithm: Exact Input-Limited Search with Search-Taught Values for NES Tetris},
  author = {Chew, Harmon},
  year   = {2026},
  month  = {December},
  note   = {Technical whitepaper},
  url    = {https://github.com/HarmonChew/fallgorithm}
}
```
