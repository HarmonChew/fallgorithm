# 056b · Shortlisted V18 frontier

The offline gate passed. Use the retained `spatial-v18.pt` from `6ad783b`
(SHA-256 `12e64b2202aac577347a743467305eb0ba7f831b44cba01e46c6eb1a5b4d7f63`).
This is one 20 Hz / 300 ms arm based on `v36`. Keep its engine, reach,
reward, NES piece odds, pruning widths, three float32 networks and handovers.

## Search

- Commit, below 230 lines. Native one-unknown backup ranks current-piece
  placements and retains the usual four roots. For each of those roots and
  each possible first unknown piece, retain its usual four placements by
  clear points + native value. Their afterstates form the frontier (up to
  112). Keep the native second-unknown backup for each shortlisted afterstate.
- Adjust, below 230 lines. Native value ranks the two-piece pairs, retaining
  the usual eight current placements and eight preview placements per current
  placement. The retained preview afterstates form the frontier (up to 64).
  Keep the native unknown-piece backup for each shortlisted pair.
- At each frontier afterstate add `V_spatial - V_v36` to its native backed-up
  score, in points. This substitutes the spatial board value at that depth
  and retains the change from the deeper native backup. Recompute the same
  maxima and chance averages in the original stable order. Use native float32
  for all pruning and deeper leaves. Both the parent decision and the
  corrected afterstate must be below 230 lines. A crossed boundary keeps the
  original score. Preserve the native empty-branch and tie rules.
- Send one compact batch per nonempty decision frontier to one GPU inference
  process shared by the CPU game processes. Use FP16 convolution and linear
  inference, FP32 HL-Gauss expectation, the retained residual baseline and
  BatchNorm running statistics. Reuse the checkpoint's board encoder.

## Games and gates

- Re-run the first 28 `v36` probe A games with the frontier disabled on the
  new build. Require exact frame masks and matching replay outcome and
  counters. The 500-game comparison uses the SHA-pinned stored `v36` probe A
  episodes used by 047. Check the full seed order and native start states for
  duplicates and overlap with development, 012 held-out and comparison.
- Timing pilot: the first four probe A seeds, six copies each, through 24
  CPU game processes sharing one initially idle GPU. Record hardware,
  revisions, weights, measured per-game wall times, and wall time for the
  whole batch. The gate uses mean per-game wall time from game creation
  through native search and input replay checks, including GPU transfers and
  waits. Model load and warm-up are recorded separately. Repeat copies count
  only toward timing. A mean above 350 s/game closes the arm before the probe.
- After a timing pass, play the 500 probe A seeds once each on the same
  runtime configuration and pair with the stored `v36` episodes. Save the
  executed inputs and replay each through the native engine. Report mean
  score difference, paired 95% bootstrap percentile interval (the existing
  012/041 method), and mean end-to-end seconds per game. Pass requires
  at least +15,000 points/game and at most 350 s/game. Eligibility for
  level-synchronous GPU search requires a passing probe, at least +20,000
  points/game and an available GPU. These are screening games.
