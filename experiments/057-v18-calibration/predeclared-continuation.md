# 057 · Finishing the guarded screen

The [guarded screen](predeclared.md) stopped at its 24-game pilot. The
guarded agent reached 130 lines in 22 games, against 24 for the paired
`v36` control. The [collapse trace](notes.md#collapse-trace) found no guard
failure behind either loss. Each game turned on one guard change at a
native near-tie on a healthy board, which changed the piece sequence.
`v36`'s own rule played every later move and lost. The trace cannot say
how often that happens, so the lead decided to finish the predeclared
screen and measure it. This overrides the pilot stop after it fired.
No bar or candidate setting changes.

## Candidate and games

- Same candidate: the guard limit stays 22,800 points and the weight
  stays 1/4. Use checkpoint `12e64b22…7f63`, `v36`'s search and networks,
  native ABI 32, and the production worker in FP16. Run on the pilot's
  card, `GPU-952f24f9`, idle at start, with 24 CPU game workers.
- Before any games, rerun check 1 at the new revision and require the same
  result as before.
- Play probe A positions 29–104 (one-indexed; seeds `53709` to `58315`),
  76 games in stored order, one game per seed. Pair each with the
  SHA-pinned `v36` archive. No early stop.
- The 24 retained pilot games (positions 5–28, archive SHA-256
  `bc8222e9…6e79`) count unchanged. The final set is the original 100.

## Gates, unchanged, over all 100 games

- Paired mean gain of at least +15,000 points/game.
- Paired 95% interval above zero (10,000 percentile bootstrap resamples,
  seed 12).
- At least 98 games reach 230 lines and at least 91 reach 320, equal to
  the paired control's counts on these 100 seeds.
- Mean of at most 350 s/game over all 100 games, including GPU waits and
  replay validation.

The pilot reached 230 lines in 22 games, against 23 for the control. To
meet the 230 bar, all 76 remaining games must reach 230 lines; `v36`
reached it in 75 of them. Replay every game and retain its inputs, score,
lines, state hashes and timing. A pass is a screen pass reached after
overriding the pilot stop, and earns only the scoped record plan in the
original protocol. A failure closes 057 at the gate it misses.
