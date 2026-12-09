# 057 · Collapse trace

Trace the two guarded pilot games that ended before 130 lines: seed 19431
(probe A position 26, 44 lines) and seed 42641 (position 14, 105 lines).
Use the retained pilot archive, the SHA-pinned `v36` episodes, the pinned
056b checkpoint, and the guard frozen at `cb33ddf`. The trace plays no new
probe positions and uses no development, held-out or comparison states. It
is diagnostic and changes no gate.

1. **Reproduce.** Replay each guarded game on the pilot's GPU,
   `GPU-952f24f9`, if it is idle. Use the unmodified production worker and
   record every frontier batch's compact boards and returned points. Require
   the archived inputs and replay result exactly. As a control, play
   seed 19431 with the native shallow value returned for every board. That
   game must reproduce the stored `v36` episode.
2. **Score every leaf.** For each recorded board, compute the native
   shallow value, the native one-unknown-piece backup `B`,
   `d = spatial − shallow`, and whether the guard admitted it
   (`B > 0` and `|d| ≤ 22,800`).
3. **Changed decisions.** For each batch `k`, replay the game with the
   recorded points everywhere except at `k`, where the native shallow value
   cancels the correction. The guard changed play at `k` if either of the
   next two batches has boards different from the recording, or if the game
   ends at a different batch. The first changed batch is expected to match
   the first input frame that differs from `v36`.
4. **Point of no return.** Follow the guarded game through batch `k`. From
   batch `k + 1`, give native shallow values so the search reverts to the
   `v36` rule. Play each such game to the end. Start with a grid of branch
   points: every 8th batch for seed 19431 and every 16th for 42641. Then
   play every batch between the last grid branch that reaches 130 lines
   and the first one that does not. Record each branch's score and lines.
   The piece sequence depends on timing, so each continuation is one
   deterministic sample.
5. **Attribution.** Trace each game's first changed batch and the changed
   batches in the final recoverable window from step 4. Record how many
   leaves the guard admitted and the `B`, `d` and `d / 4` values. Bisect for
   the smallest fraction of the admitted corrections that still changes
   play, using ten steps. Separately, suppress corrections on admitted leaves
   with `B` at or below the batch's 10th, 25th, 50th, 75th and 100th
   percentile of admitted `B`. Record which suppressions restore the
   native play.

Retain the batch summaries, branch outcomes, attribution, and provenance
(revisions, library, checkpoint and archive SHA-256). Any revised guard
gets its own predeclaration and uses fresh probe A positions from 29 on.
