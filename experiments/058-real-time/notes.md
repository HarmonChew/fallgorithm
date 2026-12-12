# Experiment 058 - the record agents with the clock running (notes)

Asked by the owner (2026-12-12) after looking at Block Stack Arena's Live AI, which stops
the board ("THINKING...") whenever the search has not finished. The benchmark (008) also
stops the clock while the agent searches. The 300 ms reaction limits *information* (the
new preview may not be used before frame 18); thinking time is free. Question: how do the
record agents play when the clock keeps running and every search costs real time?

## Method

`native/realtime.cpp` plays block-stack-arena's LiveAgent (`wasm/ai.cpp`: BasicAgent
without exploration, NetSearcher at the record search) with a frame clock:

- One search at a time. Each costs `ceil(cpu_ms * slow * 60.0988 / 1000)` frames
  (at least 1), from the search's thread CPU time on this machine.
- **Commit** (preview unknown) starts as soon as the previous piece's plan is final, so
  it usually runs while that piece is still falling. If it is not ready by the spawn,
  the piece gets no input until it is.
- **Adjust** (preview known) starts at the reaction frame, or when the commit lands if
  that is later. The commit plan keeps playing until the adjust is ready.
- If the piece locks while a search is running, that search is dropped.
- A plan ready at frame R is searched from the state at R. This assumes the agent knows
  its own search time in advance; the frames charged are those of the same search run
  at its start.

Arms: `running:18` keeps the benchmark's information rule. `running:0` lets the adjust
use the preview from the spawn, so the reaction is the thinking time. Each runs at native
speed (`slow` 1) and at browser speed (`slow` 3.6). Each arm plays the first 20
development seeds and is paired by seed with the stored paused-clock record games.

**Browser factor.** The WebAssembly build (`node tools/ai-parity.ts` in block-stack-arena)
took 300.5 ms a decision for v36 seed 61737 and 329.4 ms for d3v18 seed 10636. Native
took 87.6 and 87.1 ms on the same games, so the ratio is 3.4x and 3.8x; 3.6 was used.
Both WebAssembly games still matched native exactly.

**Parity.** With `--clock paused`, the driver replays the stored games exactly:

- d3v18 seed 16420: 1,344,700, 241 lines.
- v36 seed 30370: 984,020, 191 lines, and the input FNV `8684371accff6d6f` matches the
  stored inputs.

The machine was shared during the runs (load average 13-25 on 32 cores). Thread CPU time
excludes waiting for a core, but not cache or SMT contention.

## Result

Paired with the paused record games on the same 20 seeds (95% bootstrap interval):

| arm | d3v18 (30 Hz) mean | vs paused | v36 (20 Hz) mean | vs paused |
|---|---|---|---|---|
| paused (record) | 2,582,094 | - | 1,964,985 | - |
| running, preview at 18, native | 2,402,048 | -180,046 (-366,802..-1,673), 6/14 | 1,886,475 | -78,510 (-217,036..+67,377), 7/13 |
| running, preview at spawn, native | 2,399,836 | -182,258 (-348,086..-10,812), 7/13 | 2,043,373 | +78,388 (-9,267..+175,788), 14/6 |
| running, preview at 18, browser 3.6x | 1,222,140 | -1,359,954 (-1,449,124..-1,265,827), 0/20 | 1,224,360 | -740,625 (-834,910..-640,379), 0/20 |
| running, preview at spawn, browser 3.6x | 1,304,271 | -1,277,823 (-1,378,988..-1,164,470), 0/20 | 1,305,225 | -659,760 (-741,251..-561,050), 1/19 |

Each pair of counts is games higher/lower than paused. Mean lines: paused 420 / 326;
native arms 378-387 / 323-333; browser arms 229-233 for both agents. Full numbers,
including per-band search time, late commits and adjust timing, are in `result.json`.
The rows are in `games/`.

## What it says

- **Native speed: the agents still play near their level.** The commit search, the
  expensive one, almost always finishes while the previous piece falls. Late commits
  are 0-0.3% of pieces at levels 18-28 and 4% at 29-38, costing 2-6 idle frames each.
  The 20-game differences run from -180k to +78k, and no interval is narrow enough to
  say more. The d3v18 losses just exclude 0. The two d3v18 arms lose about the same
  even though one adjusts almost instantly, which suggests that game-to-game spread
  (d3v18 collapses late in some games) dominates at 20 games. Two effects are real
  in the band data:
  - Under the benchmark rule, the adjust lands about 2 frames later than frame 18.
  - At 29-38 the adjust is almost never applied (0.1% of pieces; 10-11% are dropped
    because the piece locks first). Experiment 017 measured 12.6% of pieces still
    falling at frame 18 in the paused game.
- **Reaction as thinking time is fast.** Without the 18-frame rule, the adjust (which
  has the preview, so it is cheap) lands 1-3 frames after the spawn at native speed,
  i.e. about 20-50 ms. That is far quicker than the benchmark's 300 ms. The
  expensive thinking happens ahead of the piece, during the previous one.
- **Browser speed: the record search cannot keep up at level 29.** At 3.6x, searches at
  level 29+ average 620-840 ms (native 172-234 ms x 3.6), against a piece cycle of about half a second.
  59-70% of level-29 commits are late (about 8 idle frames each), and at 18-28 up to
  35%. Every game dies within a few pieces of level 29: about 230 lines, 188-206
  level-29+ pieces over 20 games, against roughly 4,500-5,000 at native speed. This
  is why the Live AI stops the board. With the clock running, the record search
  would top out at level 29 in the browser.

## Limits

- 20 seeds per arm: enough for the browser result, not enough to size the native-speed
  effect.
- The agent is assumed to know each search's time in advance (a real one would have to
  estimate it). No search is cut short at a deadline (no anytime search), and nothing
  was retuned for real time; all arms use the 300 ms networks and search unchanged.
- CPU time on this shared machine; the browser factor comes from two games in Node on
  the same machine, not a browser on other hardware.

## Next, if wanted

A real-time Live AI mode in the arena would need a search that fits the piece cycle at
29+ in WebAssembly. Options include the REAL-TIME depth from 29, a deadline-bounded
deep3, or a worker pool. Measuring which keeps the most score is a follow-up; it was
not run here.
