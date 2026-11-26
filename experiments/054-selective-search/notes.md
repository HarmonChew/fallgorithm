# 054B selective deepening closed unrun

Skipping deep3 on clear commits preserved the full estimated value in each
format, but saved too few calls to fund either reranker. Both candidates
missed the top-pick and cost gates. The fixed protocol is in
[predeclared.md](predeclared.md), committed at `206401c`.

## Gate

Each cost ratio below compares the projected selective policy with standing
29+ commit costs on the same boards. It includes scoring every root with
backup2 to get the margin. Savings are weighted by the eligible population
in each band. The estimate leaves the rest of the game at its standing cost.

| Format | Value retained vs 99% bar | Backup3 calls saved vs 40% bar | Deep3 leaf calls saved before overhead | Clear commits skipping deep3 out of 500 |
|---|---:|---:|---:|---:|
| 20 Hz `v36` | 100% | 1.38% | 1.28% | 24 |
| 30 Hz `d3v18` | 100% | 0.56% | 0.57% | 3 |

| Format and target band | Candidate | Changed top pick vs 10% bar | Estimated pts per critical decision [95% CI] | Positive target sub-bands | Leaf calls | Search CPU time |
|---|---|---:|---:|---:|---:|---:|
| 20 Hz 29–38 | Wide deep3 | 3/248 (1.21%) | +2.5 [−2.6, +10.4] | 1/2 | 7.53× | 7.57× |
| 20 Hz 29–38 | Selective deep4 | 9/248 (3.63%) | +1.1 [−17.9, +14.9] | 1/2 | 11.22× | 11.55× |
| 30 Hz 39+ | Wide deep3 | 7/247 (2.83%) | +31.0 [+5.4, +64.4] | 2/2 | 4.53× | 4.45× |
| 30 Hz 39+ | Selective deep4 | 7/247 (2.83%) | +23.6 [+5.0, +49.4] | 2/2 | 6.27× | 6.23× |

At 20 Hz the critical-board means for wide deep3 were +7.5 and −2.1 pts
at 230–279 and 280–329 lines. Selective deep4 gave +10.7 and −7.7. At
30 Hz the means were +21.5 and +41.5 for wide deep3 at 330–379 and 380+
lines, and +12.4 and +36.1 for selective deep4. These deltas use the same
backup4 control for all picks on the standing trajectories. They estimate
placement value in network points.

## Margin, danger and band

The margin is the all-root backup2 gap in level-18 Tetrises. At 20 Hz
29–38, 150 of 250 decisions had a gap below 0.25, and 99 met the danger
rule. At 30 Hz 39+, those counts were 126 and 86. Every target-band flip
for either reranker occurred below 0.25. The 20 Hz target had 2 clear
decisions and the 30 Hz target had 3. The wider part of the margin
distribution still included dangerous boards.

The full report gives flip counts, paired mean gains with 10,000
source-game bootstrap draws, leaf calls and thread CPU time for each
format, band, sub-band, margin and danger split, including the
margin-by-danger cells. [Result data](result.json)

Each row compares the arms on all 250 boards in that format and band.
The candidate cells give flips, mean estimated
gain in points per decision, and mean total leaf calls in thousands.
The policy ratios above apply the declared skip and rerank rules.

| Format | Level band | Standing leaf calls, thousands | All-root backup2 | Wide deep3 | Selective deep4 |
|---|---|---:|---:|---:|---:|
| 20 Hz | 18–28 | 22.8 | 0 / 0 / 116.7 | 14 / +138 / 723.3 | 18 / +152 / 1,076.2 |
| 20 Hz | 29–38 | 87.5 | 14 / −28 / 108.1 | 3 / +2 / 685.9 | 9 / +1 / 1,025.3 |
| 20 Hz | 39+ | 47.4 | 30 / −563 / 42.3 | 27 / +501 / 336.7 | 27 / +245 / 495.4 |
| 30 Hz | 18–28 | 22.8 | 0 / 0 / 113.1 | 11 / +27 / 723.1 | 15 / +25 / 1,076.3 |
| 30 Hz | 29–38 | 90.0 | 12 / −72 / 114.8 | 3 / 0 / 710.8 | 7 / +7 / 1,058.9 |
| 30 Hz | 39+ | 82.9 | 9 / −21 / 91.2 | 7 / +31 / 635.0 | 7 / +23 / 960.2 |

Backup2 scores outside the standing shortlist alone cost 86.3k leaf calls
per target-band commit at 20 Hz and 70.9k at 30 Hz. The 100% retention
result describes the few clear commits picked by the fixed margin and
danger rules. A margin based on the standing shortlist was outside this
gate. The off-by-default implementation, 28-game wiring checks, and
paired probes were conditional on a passing arm.

## Fidelity and reproduction

| Format | Stored streams matching final score, lines and hash | Eligible commits at 18–28 / 29–38 / 39+ | Zero-root spawns excluded | Sampled standing picks and input prefixes matched |
|---|---:|---:|---:|---:|
| 20 Hz | 500/500 | 295,217 / 116,541 / 9,071 | 486 | 750/750 |
| 30 Hz | 200/200 | 118,288 / 48,558 / 43,140 | 106 | 750/750 |

The audit replayed the source population again, reproduced the exact
sample order, then independently recomputed the group counts, score
deltas, intervals, search costs and gate arithmetic from all 1,500
decision rows. The scorer ran at clean Fallgorithm `b30dbb0` and clean
Block Stack `4d46782`, on 16 CPU workers. It used a scratch build of the
native search. Before scoring, `b30dbb0` corrected the replay reader to
use the outcome fields nested in the 20 Hz record.

The targeted test files `test_native.py` and `test_experiment{039,040,040_free_look,041,041eval,046}.py`
passed 107 unit checks and 10 native integration checks on the current
engine. A broader unit run was stopped after the targeted checks
completed, with 263 checks passed at interruption. The legacy checkout
attempt lacked a matching loaded binding and native library.

The raw decisions, source references and exact recovered 30 Hz inputs
are retained with the metadata. Temporary builds and logs are under the
ignored `runs/054b/`. [Records](records/) · [Producer and network identities](records/metadata.json)

From the project root, rerun the report and its audit on the retained rows:

```sh
experiment=experiments/054-selective-search
OPENBLAS_NUM_THREADS=1 .venv/bin/python "$experiment/report.py" --records "$experiment/records"
OPENBLAS_NUM_THREADS=1 .venv/bin/python "$experiment/audit.py" --records "$experiment/records"
```

For a full reconstruction, run the scratch build and evaluator first. The
audit's `--replay-jobs 12` repeats the source replay and sample checks.

```sh
experiment=experiments/054-selective-search
sh "$experiment/build.sh"
.venv/bin/python "$experiment/freelook.py" --jobs 16
OPENBLAS_NUM_THREADS=1 .venv/bin/python "$experiment/report.py"
OPENBLAS_NUM_THREADS=1 .venv/bin/python "$experiment/audit.py" --replay-jobs 12
```
