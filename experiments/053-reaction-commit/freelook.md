# 053 free look: the frame-18 pose has value, but neither chooser clears the gate

Run on 2026-11-26 against the gate fixed in [predeclared.md](predeclared.md) at
`2943ce8`. Measurements are in [freelook.json](freelook.json).

**Short answer.** The adjust-faithful chooser F gains an estimated **+29.0k points/game at
20 Hz and +19.5k at 30 Hz** under the deeper evaluation, with positive line sub-bands at both
formats. Its projected game time is **3.208x / 2.226x** against the 1.35x cap. The cheap chooser
C fits the cost cap, but its deeper gains fall to **+8.0k / +7.5k** against the +15k bar.
**053 closes unrun. 054B (selective deepening) is next.**

## Setup and timing cut

- **20 Hz:** replayed `v36`'s 500 pinned probe A games from
  `experiments/038-level39-20hz/games/v36-A.json.gz` with 036's early network.
  The report uses the first 250 games in the stored seed order.
- **30 Hz:** replayed the first 200 probe B games of `d3v18` with 032's early network.
  [play30.py](play30.py) recovered their input masks and checked all 200 against 041's
  stored results. Both formats use 300 ms reaction and 035's search settings below 230 lines
  (levels 18–28). Each score estimate sums paired decision deltas along the baseline's trajectory.
- **Scratch build:** [build.sh](build.sh) appended [freelook.cpp](freelook.cpp) to a copy of
  `native/c_api.cpp` and counted `value()` calls in the copy of `native/netsearch.hpp`.
  Fallgorithm was at `2943ce8` with the experiment files uncommitted. Block Stack was clean at
  `4d467820deb842bad3a1310b24fcfe9947f80292`. The build and raw decision records are under
  `runs/053/`. The work consisted of baseline replays and offline estimates.
- **Timing only:** at 14 jobs, the first 20 completions in `run20.log` averaged 629.87 s
  each. Projecting 500 games gave **6.249 h** (16:02 to 22:16:55 SGT), which triggered
  `--limit20 250` before opening gain data. The first 20 in `run30.log` averaged 416.45 s,
  projecting **1.653 h** for 200 games (play30 finished at 16:55:29 SGT, projected end
  18:34:39). Both runs had finished with all 700 files and zero temporary files.

```sh
PYTHONPATH=src .venv/bin/python experiments/053-reaction-commit/freelook.py report --limit20 250 --out experiments/053-reaction-commit/freelook.json
```

## Fidelity before gains

| Format | Games | Rows | Stored legal poses found | Actual adjusts matched | Unmapped placements |
|---|---:|---:|---:|---:|---:|
| 20 Hz | 250 | 147,821 | 147,817 | 142,394 / 142,394 | 0 |
| 30 Hz | 200 | 118,289 | 118,288 | 114,790 / 114,790 | 0 |

All 450 selected streams replayed to their stored score, lines and final state hash on
the native engine. The five remaining rows are terminal top-outs with zero legal poses.
The scratch writer emitted lowercase `nan` for their absent values. The report decodes
those fields as null and excludes the rows from the gain sums.

The writer checks the adjusted lock by the resulting visible board. A follow-up replay
found 75 (20 Hz) and 50 (30 Hz) adjusted locks whose resulting board could come from
more than one placement. The free-look model and native adjust both picked the actual
orientation, column and row in all 125 cases. The 8,921 stored legal pre-reaction locks
each matched a unique enumerated lock by board and coordinates. The 85 targeted unit
and native integration checks passed.

## The gate

Means and percentile 95% intervals are in thousands of points per game, from 10,000
bootstrap resamples of whole games with seed 53. F chooses by the adjust's expected value.
C chooses by the cheaper best-preview rank. Both choices are valued by the adjust
(`dR`) and checked one unknown piece deeper (`dD`) when picks differ.

| Format | Chooser | dR [95% CI] | dD [95% CI] | Positive dR bands (and 130–229 combined) | Projected time | Failed criterion |
|---|---|---:|---:|---|---:|---|
| 20 Hz | F | +33.20 [32.09, 34.42] | +29.04 [27.71, 30.55] | 4/4, yes | 3.208x | Cost |
| 20 Hz | C | +20.08 [16.03, 23.22] | +8.01 [1.21, 13.29] | 4/4, yes | 1.058x | dD |
| 30 Hz | F | +23.14 [22.17, 24.14] | +19.49 [18.56, 20.45] | 4/4, yes | 2.226x | Cost |
| 30 Hz | C | +15.31 [14.00, 16.50] | +7.51 [5.85, 8.98] | 4/4, yes | 1.038x | dD |

The deeper control exposed the selection bias most clearly for C. The original evaluation
was about 2.5x its deeper result at 20 Hz and 2x at 30 Hz. F retained 87% and 84% of its
original gain. These are offline estimates on baseline boards. The realized gain would
require a whole-game probe.

### Sub-bands and stack height

Mean dR per game and 95% interval, in thousands of points.

| Spawn lines | 20 Hz F | 20 Hz C | 30 Hz F | 30 Hz C |
|---|---:|---:|---:|---:|
| 0–64 | 5.45 [4.98, 5.97] | 3.45 [2.57, 4.12] | 3.21 [2.83, 3.62] | 1.52 [0.67, 2.22] |
| 65–129 | 5.54 [4.74, 6.60] | 2.96 [2.22, 3.61] | 3.09 [2.60, 3.64] | 1.72 [1.30, 2.20] |
| 130–179 | 9.62 [9.23, 10.03] | 5.28 [2.00, 7.42] | 7.31 [6.84, 7.82] | 5.60 [5.17, 6.06] |
| 180–229 | 12.60 [12.00, 13.20] | 8.39 [7.38, 9.29] | 9.54 [8.99, 10.09] | 6.46 [5.89, 7.04] |
| **130–229** | **22.22 [21.48, 22.99]** | **13.67 [10.07, 16.28]** | **16.85 [16.11, 17.60]** | **12.06 [11.33, 12.79]** |

Mean dR / dD in points per decision, by maximum column height.

| Format | Height | Decisions | F dR / dD | C dR / dD |
|---|---|---:|---:|---:|
| 20 Hz | < 8 | 54,546 | +33.87 / +30.36 | +31.83 / +26.93 |
| 20 Hz | 8–11 | 67,275 | +58.52 / +50.62 | +48.89 / +35.45 |
| 20 Hz | ≥ 12 | 25,996 | +96.77 / +84.52 | −0.26 / −71.26 |
| 30 Hz | < 8 | 43,963 | +17.16 / +15.00 | +16.57 / +14.24 |
| 30 Hz | 8–11 | 55,649 | +40.56 / +35.26 | +33.72 / +24.17 |
| 30 Hz | ≥ 12 | 18,676 | +86.59 / +68.34 | +24.46 / −25.10 |

Most of F's estimated gain comes at levels 19–28. Its deeper gain per decision rises with
stack height. C's deeper result turns negative on the tallest stacks at both formats.

The review found that the deeper loss is concentrated in C's switches to a lock before
the reaction frame. On the selected sample, 520 such decisions at 20 Hz account for
−10.06k dD per game and 305 at 30 Hz account for −3.61k. In a post hoc calculation,
setting those deltas to zero gives +18.06k [16.92, 19.18] at 20 Hz and
+11.13k [9.95, 12.25] at 30 Hz. These are arithmetic diagnostics. The fixed gate uses
the actual C choices, including the early locks.

## What the poses look like

In the pre-gate sample of `v36`, 5,928 of 5,931 pieces finished their initial taps by frame
12 (including pieces with no initial tap), and 4,688 (79%) had no tap at or after frame 18.
The larger report repeats the pattern. A tap here is a frame carrying a shift or rotation.

| Stored walk | 20 Hz | 30 Hz |
|---|---:|---:|
| No tap before frame 18 | 6,590 | 5,425 |
| Last pre-reaction tap, or no tap, by frame 12 / 8 respectively | 147,718 / 147,821 | 118,272 / 118,289 |
| No tap at or after frame 18 | 117,045 (79.2%) | 91,312 (77.2%) |
| Both waits 0 in live frame-18 poses | 142,393 / 142,394 | 114,790 / 114,790 |
| Locks before frame 18 | 5,423 | 3,498 |

| Format / chooser | Different pose | Positive dR | Mean reach, stored → chosen¹ | Mean distance from spawn column, stored → chosen¹ | Chosen early locks (changed poses) |
|---|---:|---:|---:|---:|---:|
| 20 Hz F | 87.44% | 14.21% | 17.12 → 18.71 | 2.42 → 2.99 | 4,853 (19) |
| 20 Hz C | 88.06% | 13.03% | 17.01 → 18.63 | 2.43 → 2.97 | 4,789 (520) |
| 30 Hz F | 88.36% | 9.25% | 19.17 → 20.47 | 2.42 → 3.30 | 3,083 (12) |
| 30 Hz C | 88.97% | 8.51% | 19.06 → 20.39 | 2.42 → 3.28 | 2,935 (305) |

¹ Among changed poses. F ties the stored score in 108,234 changed poses at 20 Hz and
93,576 at 30 Hz. The first-pose tie rule explains much of the movement. Even among moved
poses F changes the pick for only 0.388 / 0.259 of seven previews on average (C 0.457 /
0.315). The chosen poses keep slightly more placements reachable and sit farther from
column 5 on average. Both waits are zero in all of C's live poses. F has three exceptions
at 20 Hz and two at 30 Hz. The enumeration records endpoints and waits. Several walks
can land at the same pose, leaving the chosen tap counts, last tap frames and taps held
back undefined in this run.
For an early lock the valuation uses the same current-preview pairing as the adjust, an
approximation fixed in the gate.

## Cost

| Format | Base calls/game, 054A | Chooser | Extra calls/decision | Extra calls/game | Projected time |
|---|---:|---|---:|---:|---:|
| 20 Hz | 39.07M | F | 145,904 | 86.27M | 3.208x |
| 20 Hz | 39.07M | C | 3,855 | 2.28M | 1.058x |
| 30 Hz | 60.51M | F | 125,466 | 74.21M | 2.226x |
| 30 Hz | 60.51M | C | 3,889 | 2.30M | 1.038x |

For each format the baseline is the sum of decision counts times calls per decision across
all 054A bands and decision kinds, divided by its eight games. The projection is 1 plus
extra chooser calls per game divided by that baseline. The deeper control's calls are
excluded and the original commit's cost stays in the baseline, as fixed in the gate. The
search enumerated about 177 poses per decision at 20 Hz and 82 at 30 Hz. Cost is a
value-call projection, with 054A attributing 94.6% / 96.0% of game time to `value()`.

## Independent review

Fable 5.2 reviewed the fixed gate, source and raw records without seeing the
coordinator's report or conclusion. It independently recomputed the bootstrap,
line-sub-band checks and value-call projection. Its first pass used the driver's
20-job default. Recomputing from the first 20 completions at the handoff's actual
14 jobs confirmed the cut to 250 games and reproduced all four primary gate rows.
The verdict also held on the full 500-game 20 Hz set.

The reviewer confirmed the drought updates, reward and value grouping, both stable
top-eight rankings, tie order, fallback pick and deeper control against
`native/netsearch.hpp`. The 18-frame loop preserves `ReachSearch::run`'s live states
and locks. The review confirmed that the absent-pose rows are terminal top-outs
and identified the concentration of C's deeper loss in its early-lock choices.
**Independent verdict: F passes criteria 1–3 and fails cost at both formats.
C passes criteria 1, 3 and 4 and fails the deeper gain criterion at both formats.**
