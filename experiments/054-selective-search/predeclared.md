# 054B selective deepening

Can skipping the standing agents' third unknown piece on clear commits pay for
wider or deeper search on close or dangerous commits? 054A provided no budget
credit. This gate precedes evaluator code and play.

## Stored games and sample

- 20 Hz uses all 500 ordered probe A input streams of `v36` in
  `experiments/038-level39-20hz/games/v36-A.json.gz` (SHA-256
  `a23096817be65b4ec76e08848e484c815591aab001cf461578b6f5b4f039c93b`).
  Use 036's three frozen networks and search.
- 30 Hz uses the first 200 probe B seeds in `runs/041/probe_b_seeds.json`
  (SHA-256 `1025098a5c12f5c80c31451c41c1016f541fec2da0a6107dd991f8c101931533`).
  The `d3v18` inputs are the recovered streams from 053 in
  `runs/053/d3v18-B.jsonl` (SHA-256
  `9fdd40891513f65eb1cf7cbff924314ed34af6b7b83838e8baa43eb602fabf63`).
  Cross-check the seed, score, lines and final hash against
  `runs/041/b_d3v18.jsonl` (SHA-256
  `a0d79335f1350d8a2fa528281c1faef600036996282faf7217ddeeb9cc9528d2`).
  Use 041's frozen networks and search. Keep a compressed copy of the
  recovered inputs and a compact reference for the selected source games.
- Both formats start at 18 with 300 ms reaction and the original line cap.
  Replay the masks, collecting the preview-blind commit at each active spawn
  with a reachable lock. Mirror the native agent's drought updates at spawn
  and at frame 18. Exclude zero-root spawns; keep one-root spawns.
- Take 250 per format per level band (500 per band, 1,500 total). Within each
  format and band, sort by the SHA-256 of the ASCII string
  `054B/<tap_hz>/<seed>/<piece_count>`, breaking ties by stored game order
  then frame index (ascending). Take the first 250. Report population counts
  and sample counts. Weight cross-band totals within each format by the
  eligible population count in each band divided by 250.
- Check every input stream's final score, lines and state hash. On sampled
  decisions also compare the reconstructed standing commit with the native
  search for that position, and its input masks with the stored commit prefix
  through the earlier of frame 18 or that piece's lock. A fidelity discrepancy
  must be resolved before interpreting the gate.

## Comparisons

Use the commit's network for every root and descendant on that decision.
Keep the native reach, clear reward, drought, piece odds and line cap. Rebuild
the standing leader with the native first-ply shortlist and deepening schedule.
Rank all legal roots by immediate points plus `backup2` (the standing
`deep2_k` below each root). Resolve equal scores in the one-ply ranking order,
which itself is stable in reach order. Record the top-two gap in units of
22,800 points. Use buckets [0, 0.25), [0.25, 0.5), [0.5, 1), [1, 2), [2, +∞).
A sole root has infinite gap. Danger means max column height ≥ 10 or current
drought ≥ 8. Clear means gap > 1.0 and no danger. The other decisions are
critical. For sub-band checks use spawn lines 0–129 / 130–229, 230–279 /
280–329, and 330–334 / 335+ at 20 Hz or 330–379 / 380+ at 30 Hz.

Compare the standing pick, the all-root backup2 leader, wide deep3
(top 6 roots by backup2, k=4, k2=3), and selective deep4 (top 2 roots by
backup2, k=2, k2=2, k3=2). For deep4, each ply before the last keeps the
configured number of placements per next piece ranked by immediate reward
plus net value, then backs up the best with the existing NES odds and
zero for pieces with no legal placement. Ties retain the earlier candidate.
If only one root can be picked, skip ranking it again.

Report changes in orientation/column/row, paired estimated gain in points per
decision, and the deterministic call counts and thread CPU times, grouped by
format, band, margin and danger. Score all picks with a common extra control
of immediate points plus backup4 at k=3, k2=2, k3=2, on each picked root.
The control cannot choose a root. A positive delta is an estimate on the
standing trajectory, not a realized score gain. Use 10,000 paired bootstrap
resamples of source games, seed 54, for the estimated gain intervals.

## Fixed gate

For each format, test the savings on the standing deep3 bands (29–38 and
39+). Before level 29 the standing commits spend zero on deep3 and supply
zero credit. The value retention of skipping on clear decisions is
`1 - sum_w(D3(standing) - D3(backup2 pick)) / sum_w(abs(D3(standing)))`.
Score both picks by the same standing `backup3` widths plus immediate
points, including when the shallow pick is outside the standing shortlist.
Use only clear decisions that would run standing deep3. A zero denominator
passes retention only if total loss is ≤ 0. An empty skip set fails savings.

Retention must be ≥ 99%. Calls saved must be ≥ 40% of all standing root
backup3 invocations on the standing deep3 bands. Also report the share of
standing deep3 leaf value calls saved before overhead. Record each root
backup call and each leaf `value()` invocation (including cap returns).
Measure the cost of the shared standing search, the extra backup2 scores
outside the standing shortlist, and each reranker separately. Common control
scores and validation are offline costs.

The deployed policy would use the all-root margin at 29+, skip on clear
decisions, and run the candidate on critical decisions in the target band
(29–38 at 20 Hz, 39+ at 30 Hz). Other critical decisions keep the standing
search. Report both rerankers on all sampled boards. A candidate passes in
its target band if it changes the standing top pick on ≥ 10% of critical
decisions and the common-control mean gain is strictly positive in both
target sub-bands. Both sub-bands must have observations. Check the savings
and value gate on the same split as the cost calculation. Passing also
requires that the total population-weighted measured leaf calls and thread
CPU time across the standing deep3 bands, including the extra backup2
scores and replacement reranks, do not exceed standing totals. Leave the
rest of each game unchanged in that projection. This is the offline budget
screen; the wall-time guard below is binding for games.

## Conditional probe

Only a candidate that passes all criteria for its format can play. If both
pass in a format, choose the one with higher common-control mean gain on
target critical decisions (wide deep3 breaks a tie). Implement it off by
default. Require 28/28 exact stored-input reproductions with the option off
at each format, using the first 28 source seeds at each, plus native
integration and relevant unit checks. Review the code before new play.
Use 500 paired probe seeds (20 Hz probe A, 30 Hz probe B) and record exact
frame masks for both arms. Before starting the 500, time both arms on the
first four paired seeds with seven copies each at 28 jobs. Require mean
time ≤ the paired standing arm and ≤ 350 s/game at 20 Hz or 600 s/game at
30 Hz. Use the same worker count and machine for the two probe arms and
enforce both caps again on the full measured means. The probe bar is paired
mean ≥ +15,000 points/game, 95% paired bootstrap lower bound > 0 (10,000
resamples, seed 54), and both time caps met. Record the result and stop.

If neither format has a passing candidate, close 054B unrun, keep the
measurements and evaluator, and mark 055 next in PLAN.md.
