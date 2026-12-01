# 057 · Guarded V18 frontier screen

At 20 Hz / 300 ms, does the retained 056b spatial model improve `v36`
when its influence is limited to boards where its value is close to the
native V18 value? The replay audit found that the original correction
could turn a zero native continuation into a million-point estimate.

## One candidate

Use `v36` and the exact 056b checkpoint, frontier shortlists, precision,
piece odds, reach, reward and tie order pinned by the [056b protocol](../056b-spatial-convnet/predeclared-frontier.md).
At both commit and adjust below 230 lines, let `B` be the native
one-unknown-piece backup of the frontier afterstate, in points, excluding
any clear reward from reaching that afterstate. Let `d` be the spatial
value minus the native shallow value, also in points.

- For `B > 0` and `abs(d) <= 22,800`, add `d / 4` to the existing
  backed-up score. The maximum change per board is 5,700 points.
- Use the original backed-up score at every other node, including a
  nonpositive backup or an afterstate at or above 230 lines. Use the
  standing 056b behavior for empty branches and inference errors.

The limit is one level-18 Tetris. It admits all 448 observed opening
afterstates and filters all 16 observed near-top-out boards. The quarter
weight limits how much the spatial estimate can overturn an existing
search margin. Freeze the two constants before any candidate games.

## Checks and paired game gate

1. Recompute the audit from the frozen records and confirm the guarded
   formula recovers the native choices on the four traced opening commits.
   Verify point parity and tie order through the game's native path.
   With correction disabled, require exact stored `v36` inputs and replay
   results on 056b's original 28 wiring seeds.
2. Run on one initially idle GPU, with at most 24 CPU workers. Use probe A
   positions 5–104 in stored order (one-indexed, from seed `4658` through
   `58315`), one game per seed, paired with the SHA-pinned `v36` archive.
   Use the first 24 distinct games as a timing and survival pilot and count
   them in the final 100. Stop if the pilot exceeds 350 seconds per game
   or reaches 130 lines in more than one fewer game than `v36` did on the
   same 24 seeds. Include GPU waits and replay validation in game time.
3. Replay every candidate game and retain its frame inputs, score,
   line total, state hashes, and timing. Require a paired mean gain of
   at least 15,000 points/game, a paired 95% interval above zero (10,000
   percentile bootstrap resamples, seed 12), at least 98 games reaching
   230 lines and 91 reaching 320 lines (the paired control counts), and
   a mean of at most 350 seconds/game. Record and stop on a failed gate.

Probe A is screening evidence. Leave development, 012 held-out and
comparison states for a separate record attempt. A passing V18 screen
earns a scoped record plan before any multi-band training.
