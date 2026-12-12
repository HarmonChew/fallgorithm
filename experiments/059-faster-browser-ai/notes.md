# Experiment 059 - a faster browser AI: fast maths (A) and threads (B) (notes)

Asked by the owner (2026-12-12) after 058: with the clock running, the shipped browser
build (WebAssembly, about 3x native) dies at level 29 in every game. Two ideas were tested:

- **A, fast maths:** the network's first layer in `wasm/ai_net.cpp` used software
  `std::fma` (musl) per element, to be bit-exact with native's hardware fused
  multiply-add. A1 computes it in double (exact product, one double rounding); A2 uses
  an unfused float multiply-add that the compiler vectorizes.
- **B, threads:** the commit search's independent parts run on a pool of threads, each
  with its own searcher, under Emscripten pthreads (Web Workers in a browser). The
  parts are: the root placements' backup, the deep2 roots × next piece, and the deep3
  roots × next piece. Results are combined in the original order, so values are
  unchanged.

Code: block-stack-arena branch `test/faster-live-ai`. It touches `ai/netsearch.hpp`
(pool hooks, `backup2_term`/`backup3_term`), `wasm/ai.cpp` (`ThreadPool`,
`ai_threads`), `wasm/ai_net.cpp` (`AI_NET_MODE` 0/1/2), `wasm/build-ai.sh` (`AI_FLAGS`,
`AI_OUT`) and `tools/ai-bench.ts`. Builds were made with emscripten/emsdk:4.0.15; the
threaded ones add `-pthread -sPTHREAD_POOL_SIZE=8`. Timing ran in Node on this machine
(32 cores, shared; load average 5-12 during timing).

## Timing (`timing/`)

Two record games: d3v18 seed 10636 and v36 seed 61737. The table gives ms per decision
at level 29-38, the d3v18 game's whole-game seconds, and whether both games ended as
native did (score, lines, final hash):

| build | ms (d3v18 / v36) | game s | exact |
|---|---|---|---|
| shipped (`std::fma`, the refactored search, no pool) | 584 / 569 | 348 | yes |
| A1 double | 353 / 341 | 210 | yes |
| A2 float | 304 / 290 | 182 | yes |
| B, 8 threads | 140 / 127 | 121 | yes |
| A2 + B, 2 threads | 232 / - | 140 | yes |
| A2 + B, 4 threads | 121 / - | 83 | yes |
| A2 + B, 8 threads | 90 / 90 | 71 | yes |

A2 also replayed the first 6 development seeds of each agent exactly (12/12 scores equal
to the stored record games; `timing/a2-exact-*.jsonl`). That is 14 games with identical
moves, but A2's network values are not proven bit-exact; a rare difference could
change a move somewhere.

The 8-thread builds averaged about 3.2 busy cores: the reach enumeration, sorting and
the adjust stay serial.

**Calibration.** The shipped build and native played the same two games side by side
(`native-*.json`, `base2-*.json`). The wasm/native ratio was 2.9-3.2 for d3v18 and
3.2-3.5 for v36 by band. This is lower than 058's 3.6, which was measured on a busier
machine.

## Clock-running games

058's driver (`native/realtime.cpp`, now taking one speed factor per band) played the
benchmark information rule (preview from frame 18), clock running, 20 development
seeds. Each search was charged that build's measured wasm/native ratio per band (18,
19-28, 29-38, 39+), and each game was paired with the stored paused record game:

| build (factors) | d3v18 mean | vs paused | v36 mean | vs paused |
|---|---|---|---|---|
| paused record | 2,582,094 | - | 1,964,985 | - |
| shipped (3.2, 3.1, 2.9, 3.0 / 3.5, 3.5, 3.2, 3.0) | 1,287,659 | -1,294,435 (-1,392,049..-1,179,672), 0/20 | 1,270,111 | -694,874 (-771,379..-605,846), 0/20 |
| A2 (1.85, 1.57, 1.55, 1.56 / 2.02, 1.78, 1.67, 1.56) | 2,249,233 | -332,861 (-575,255..-114,382), 4/16 | 1,680,737 | -284,248 (-420,248..-125,027), 2/18 |
| B 8 threads (1.69, 1.56, 0.71, 0.69 / 1.72, 1.71, 0.73, 0.69) | 2,623,549 | +41,455 (-73,107..+164,131), 9/11 | 1,898,528 | -66,457 (-168,252..+56,829), 7/13 |
| A2 + B 4 threads (0.96, 0.90, 0.62, 0.61) | 2,563,701 | -18,393 (-153,413..+108,193), 12/8 | - | - |
| A2 + B 8 threads (0.94, 0.81, 0.46, 0.48 / 0.98, 0.95, 0.52, 0.48) | 2,604,788 | +22,694 (-116,654..+157,094), 11/9 | 1,976,699 | +11,714 (-80,340..+110,939), 10/9 |

The intervals are 95% paired bootstrap intervals; counts are games higher/lower than
paused.

Late commits at level 29-38:

| build | d3v18 | v36 |
|---|---|---|
| shipped | 64% | 52% |
| A2 | 5.6% | 8.4% |
| B | 0.8% | 1.0% |
| A2 + B | 0% | 0% |

Full numbers are in `result.json`; the rows are in `games/`.

## What it says

- **The shipped build's slowness was mostly the exact-match arithmetic.** Removing the
  software `fma` (A2) makes the browser search 1.9x faster. On 14 games it changed no
  moves. On its own, A2 is not enough with the clock running: it gets past level 29
  but still loses 280-330k a game, with 5-8% of level-29 commits late.
- **Threads close the gap.** B alone (8 threads, exact arithmetic) or A2 + B (4 or 8
  threads) brings level-29+ searches under native single-thread time. The record
  agents then play at their record level with the clock running: every such arm is
  within noise of paused, and none is significantly worse. B keeps exact parity with
  native.
- With A2 + B, a 30 Hz Live AI could run in real time without pausing, on a machine
  with a few free cores.

## Limits

- Timing is Node on a 32-core server. A browser on a typical 4-8 core laptop will
  differ; the thread gain depends on free cores (2 threads gave 1.3x, 4 gave 2.5x on
  top of A2).
- Threads in a browser need SharedArrayBuffer, so the page must be cross-origin
  isolated: `Cross-Origin-Opener-Policy: same-origin` and
  `Cross-Origin-Embedder-Policy: require-corp` from nginx and the Vite dev server.
  Neither is set yet, and nothing was tried in a real browser.
- The clock-running games are 058's simulation (one search at a time, known search
  time, factors from two timing games), not the wasm build playing against a real
  clock.
- 20 seeds per arm.
