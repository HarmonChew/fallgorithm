# Fallgorithm Next-Generation Implementation Plan (Experiments 053–058)

> **Renumbered 2026-11-26.** This roadmap was written numbering its phases 052-057. Experiment 052 went to the well-feature free look (`experiments/052-well-column-repoint/`, closed unrun), so every number here is shifted by one: **Phase 1 = 053, Phase 2 = 054 (2A cache = 054A, 2B selective deepening = 054B), Phase 3 = 055, Phase 4 = 056 (4A = 056a, 4B = 056b), Phase 5 = 057, Phase 6 = 058.** Nothing else in the text changed. The order of work is in PLAN.md section 3, "Next steps"; it runs 054A before 053.

> **Purpose:** A self-contained, engineering-ready technical plan for advancing Fallgorithm beyond `d3v18` (30 Hz) and `v36` (20 Hz). It replaces piecemeal tuning of the 2026-10-31 dense MLP with six structural upgrades — all strictly inside the project's **deep expectimax + learned value function** architecture, ordered so that high-leverage CPU-only phases execute immediately while GPUs are occupied by `chess-model`.

---

## 0. Current Baseline, Constraints, and Non-Negotiable Rules

### Standing Records & Pinned Baselines (Repo `HEAD`: `aa3d480`, ABI `29`)

| Format | Record Agent | `comparison` (2,000 games) | vs BetaTetris Normal/high | `012` Held-Out (1,000) | Mean Lines | Cap Rate / P(330) | Game Time (28 jobs) |
|---|---|---:|---:|---:|---:|---:|---:|
| **30 Hz / 300 ms** | `d3v18` | **2,580,785** | **+118,546** (`+103,835..+132,829`) | 2,567,392 | 413.2 | 43.6% cap / 98.0% P(330) | ~286 s |
| **20 Hz / 300 ms** | `v36` | **1,928,637** | **+48,795** (`+36,860..+60,725`) | 1,915,044 | 327.1 | — / 81.1% P(330) | ~186 s |

**Band breakdown & where the real headroom lives** (`runs/041eval/table_goal.json`, [039 notes.md](039-comparison-betatetris/notes.md)):

| Band | 30 Hz `d3v18` (T%) | 30 Hz BT Best (T%) | 20 Hz `v36` (T%) | 20 Hz BT Best (T%) | Primary Unexploited Opportunity |
|---|---:|---:|---:|---:|---|
| **18** (`0–129`) | 654,248 (84.6%) | 652,008 (84.5%) | 654,020 (84.9%) | 644,565 (83.4%) | Frame-18 adjust-aware commit; spatial net / clean tablebase |
| **19–28** (`130–229`) | 631,807 (**81.1%**) | 631,569 (**82.4%**) | 622,910 (**80.2%**) | 619,315 (**81.1%**) | **Only band where BT beats both agents in T%** — reaction-aware commit |
| **29–38** (`230–329`) | 800,820 (72.5%) | 772,235 (71.7%) | 646,124 (58.6%) | 609,610 (57.6%) | **20 Hz main bottleneck:** 176/1,000 deaths, right-well col-0 trap (404k below ceiling) |
| **39+** (`330–430`) | 493,910 (33.0%) | 406,427 (28.8%) | 5,582 (5.3%) | 6,352 (1.9%) | **30 Hz main bottleneck:** col-2 well vs broken col-9 features + exploration-poisoned `V39'` (+65k–160k room) |

**Pinned network weights** (`src/block_stack_ai/experiment041.py`):
- `d3v18` (30 Hz): early `032/value_sweep9.bin` (`33fc13e7...`), mid `030/value_sweep8.bin` (`6d6883a4...`), late `031/value_sweep5.bin` (`7c18dacf...`).
- `v36` (20 Hz): early `036/stage2/value_sweep2.bin` (`ee9162c2...`), mid `036/stage3/value_sweep1.bin` (`43dc7d40...`), late `031/value_sweep5.bin` (`7c18dacf...`).

### Hardware & Compute Reality
- **CPU:** AMD Ryzen 9 9950X (16 cores / 32 threads) with full **`avx512f`, `avx512bw`, `avx512vl`, `avx512_vnni`, `avx512_bf16`, `avx512_vpopcntdq`, `bmi2`**. Use up to 24–28 threads (check `uptime` first).
- **GPUs:** RTX 3090 (24 GB, GPU 0) + RTX 3090 Ti (24 GB, GPU 1). Both are shared with chess projects; check `nvidia-smi` before taking a card and **never preempt a running job**. Phases 1, 2, 3 (offline/CPU fits), and 4A run **100% on CPU**.

### Hard Rules & Engineering Invariants
1. **Algorithmic boundary (`../PLAN.md` §1):** Deep expectimax with a learned value function (RL is permitted *only* to train/improve the search agent). **No** actor-critic policy network replacing search; **no** copying StackRabbit's hand-built evaluation.
2. **Predeclaration before code/games (`../PLAN.md` §5):** Every experiment (`053`–`058`) commits `experiments/0NN-.../predeclared.md` (with exact gates, metrics, stop rules, and band-invariance tests for any rate gate) **in its own commit BEFORE writing/running the evaluation script or playing games**.
3. **Bit-exact backward compatibility:** Never mutate existing `ValueNetwork` (`net_magic = 0x30323046`, 231 inputs) or break existing `fn_*` entry points in `native/c_api.cpp`. Put every new feature set, search mode, or neural architecture behind **additive entry points / new magic headers** and bump `abi_version` cleanly (`29 → 30 → …`). Every native build must pass a **28/28 input-for-input stored-game gate** on `v36` and `v39r`/`d3v18` with new options turned off.
4. **Save frame inputs on all new record/probe runs:** Unlike `041`'s JSONL rows (which dropped `inputs`), store compressed base64 `inputs` on every probe B, development, and held-out run so future free looks can replay the *actual* record agent instead of falling back to `v39r`.
5. **Seed hygiene ([register/SEEDS.md](register/SEEDS.md)):**
   - **Never** train, tune, or select on `development` (500), `012 held-out` (1,000), or `comparison` (2,000).
   - Screening/probes: reuse `035` probe A (`14,200–14,699`, 500 seeds) and probe B (`14,700–15,199`, 500 seeds) for paired comparisons against stored bases.
   - New training seeds: first consume the **1,476 unused reserved seeds** in `029`'s list (`18,400–19,199`, `20,400–20,999`, `21,000–21,075`), then draw labelled training pools from the ~22k non-register start states strictly disjoint from `{development, held-out, comparison, probe A, probe B}` and record every draw in `experiments/register/SEEDS.md`.
6. **Do NOT revisit closed dead-ends:** Do **not** build "rows above 20" (hidden rows are non-empty on only 0.95% of 320+ boards and 95% of those die within 5 pieces), do **not** run uniform `d3w`/`d3e`, hand-designed pre-330 bonuses / 39+ Tetris premiums, or plain width-doubled flat MLPs without spatial features/ranking loss.
7. **Unit-test & clean-tree gates before every commit:**
   ```sh
   .venv/bin/python scripts/build_native.py
   PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider -m "not integration" --ignore=tests/test_unit.py
   BLOCK_STACK_ROOT=../block-stack-legacy-8ca4158 PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider -m "not integration" tests/test_unit.py
   ```
   Commit on `main`; **do not push** without explicit owner approval.

---

## 1. High-Level Architecture & Phase Roadmap

```mermaid
flowchart TD
    P1["Phase 1 (053): Frame-18 Reaction-Aware Commit Search<br/>CPU only · Pure search · Targets 18 and 19-28"]
    P2["Phase 2 (054): Transposition / L1 Cache + Selective Deepening<br/>CPU only · 2x+ speedup + margin-gated deep3/deep4"]
    P3["Phase 3 (055): Well-Agnostic Features V2 + Clean Training V2<br/>CPU/GPU · Fixes col-9 trap, 1% explore bias, and MSE ranking"]
    P4A["Phase 4A (056a): Quantized AVX-512 VNNI NNUE<br/>CPU fast · Runs while GPUs are busy"]
    P4B["Phase 4B (056b): Spatial 20x1/1x10 ConvNet + Two-Tier/GPU Search<br/>Needs free RTX 3090"]
    P5["Phase 5 (057): Unified Clean TreeStrap Iteration + All-Band Test<br/>Both 30 Hz and 20 Hz record attempts"]
    P6["Phase 6 (058, Stretch): Clean-Board Expectimax Tablebase + Value Boundary<br/>Long-term ceiling push"]

    P1 --> P2
    P2 --> P3
    P3 --> P4A
    P3 --> P4B
    P4A --> P5
    P4B --> P5
    P5 --> P6
```

**Why this exact order:**
1. **Phase 1 (`053`)** needs zero training and targets the single band (`19–28`) where BetaTetris currently outperforms both records in Tetris efficiency.
2. **Phase 2 (`054`)** speeds up the C++ search engine and replaces uniform-depth waste with margin-based deepening — paying compound dividends on every subsequent training round and evaluation.
3. **Phase 3 (`055`)** fixes the root defects in features and value learning (broken `well_column = 9` at 39+, right-well local optimum at 20 Hz 29–38, exploration-poisoned `lambda`-returns, and scalar-MSE sibling-ranking degradation) *before* investing in heavier neural architectures.
4. **Phase 4 (`056`)** introduces genuine spatial representation at fast inference speeds (AVX-512 NNUE on CPU immediately; Spatial ConvNet once a GPU is free).
5. **Phase 5 (`057`)** combines all validated upgrades into a clean multi-generation TreeStrap cycle across both formats, and **Phase 6 (`058`)** pushes the theoretical ceiling via a value-backed clean-board tablebase.

---

## 2. Phase 1 (Experiment 053): Frame-18 Reaction-Aware Commit Expectimax

### Problem Statement & Mechanism
In `native/agent.hpp`, at spawn (`frame == 0`, preview unknown) the agent runs `decide(game, false)` to choose a **final lock placement** `(orientation, x, y)` and immediately walks toward it on frames `0..17`. At `frame == 18`, the preview appears and `decide(game, true)` re-plans from whatever mid-flight pose the piece happened to reach.

At **level 19–28** (`2 frames/row`), 18 frames = 9 rows of drop (`y = 9`), leaving only **1–4 taps** before lock on a normal stack. Committing hard left/right at frame 0 forfeits the value of seeing the preview at frame 18. The true Bellman optimal action for frames `0..17` is over **reachable frame-18 intermediate states** $z_{18} = (\text{orientation}, x, y_{18}, \text{shift\_wait}, \text{rotate\_wait})$ (plus any placements that must lock before frame 18 on tall stacks):

$$U(z_{18}) = \sum_{p=0}^{6} P_{\text{NES}}(p \mid p_{\text{cur}}) \max_{a \in A(z_{18})} Q_{\text{known}}(s, a, p)$$

where $A(z_{18}) \subseteq A_{\text{all}}$ is the subset of final placements reachable from $z_{18}$ starting at frame 18, and $Q_{\text{known}}(s, a, p)$ is the preview-known value of playing placement $a$ when the revealed next piece is $p$.

**Critical algorithmic insight (why this is nearly free computationally):**
Do **NOT** evaluate the neural net separately for each candidate $z_{18}$:
1. Compute $Q_{\text{known}}(s, a, p)$ **once** for each final placement $a \in A_{\text{all}}$ (~20–30 placements) and each $p \in \{0..6\}$. That is literally the *same* work as the `backup` loop `deep_commit` already runs.
2. For each reachable $z_{18}$, compute its reachable lock bitmask $A(z_{18})$ via `ReachSearch` (cheap integer bitboard BFS, 4% of total runtime).
3. Compute $U(z_{18})$ as a tiny inner loop taking the max of precomputed $Q_{\text{known}}[a, p]$ over $a \in A(z_{18})$ — microseconds per decision.

### Step 1.0 — Free Look (No Games, ~2–4 CPU Hours)
1. **Commit `experiments/053-reaction-commit/predeclared.md` first** (alone, before writing `freelook.py`).
2. **Data:**
   - 20 Hz: replay `experiments/038-level39-20hz/games/v36-A.json.gz` (500 probe A games of `v36`, bands `18` and `19–28`).
   - 30 Hz: replay 200 probe A games of `d3v18` (dump `inputs` via `experiment041` on probe A seeds `14,200–14,399` if not stored — never tune on `development`).
3. **Measurement:** At every spawn with `lines < 230` (levels `18` and `19–28`):
   - Enumerate all reachable frame-18 poses $z_{18}$ (pruning dominated states: at identical `(orientation, x, y)`, `(shift=s1, rot=r1)` strictly dominates `(s2, r2)` if `s1 <= s2 && r1 <= r2`).
   - Include pre-frame-18 locks as singleton subsets $A(z) = \{a\}$.
   - Compute $Q_{\text{known}}[a, p]$ using exact `best_preview` (and on top-4 placements per $p$, `backup` to match `deep2` depth).
   - Compare $U(z_{18}^*)$ vs $U(z_{18}^{\text{current}})$, where $z_{18}^{\text{current}}$ is the pose `d3v18`/`v36`'s current commit path actually reaches at frame 18.
   - Measure **both** per-game summed expected gain $\sum \Delta U$ AND **band-invariance** across sub-bands (`lines 0–64`, `65–129`, `130–179`, `180–229`) and stack-height strata (`max_h < 8`, `8–11`, `>= 12`).
4. **Predeclared Gate:** Proceed to full C++ implementation if at either 20 Hz or 30 Hz:
   - Mean summed $\sum \Delta U \ge +15,000$ pts/game (95% bootstrap lower bound $> 0$ over games), **AND**
   - $\Delta U > 0$ (lower bound $> 0$) in at least 3 of 4 line sub-bands (specifically positive in `19–28`), **AND**
   - Estimated decision runtime overhead $\le 1.35\times$ base.

### Step 1.1 — Native C++ Implementation (ABI `30`)
**Files to edit/add:**
- `native/reach.hpp`:
  - Add `struct FramePose { int orientation, x, y, shift, rotate, frame, bit; bool locked; int lock_index; };`
  - Add `void run_to_frame(const Columns& columns, int piece, const Flight& flight, int period, int rows, int interval, int stop_frame, std::vector<FramePose>& out_poses)`: runs the exact frame loop of `ReachSearch::run` for `frame < stop_frame`, recording any placements that lock before `stop_frame` plus all distinct non-dominated live `(orientation, x, y, shift, rotate)` states at `frame == stop_frame` (recording `layers_` so `masks_to_pose(pose, out_masks)` walks back the exact `0..stop_frame-1` input sequence).
  - Verify with a dedicated unit test that executing `out_masks` on `blocks::Game` for `stop_frame` ticks lands at the exact `(orientation, x, y, shift_wait, rotate_wait)` of `pose`.
- `native/netsearch.hpp`:
  - Add `void set_reaction_commit(int max_level, int reaction_frames, int q_depth_k)` (default `max_level = -1` = off).
  - Add `bool reaction_commit(const Position& position, Choice& choice)`:
    1. Run full `root_.run(...)` to get all `N` final lock placements $A_{\text{all}}$.
    2. Compute `Q[a][p]` (`N × 7`) using `best_preview` (plus optional `backup` rescoring of top-`q_depth_k` `(a, p)` pairs when `level >= deep2_level_`).
    3. Call `root_f18_.run_to_frame(..., reaction_frames_, poses)` to get all candidate frame-18 poses (plus pre-frame-18 locks).
    4. For each live pose $z$, run `ply_.run(columns, piece, flight_of(z), ..., record=false)` and map each resulting lock `(o, x, y)` into index `a` in `A_all`. Compute `U(z) = sum_p nes_odds(piece, p) * max_{a in A(z)} Q[a][p]`.
    5. Pick `z* = argmax U(z)` (deterministic tie-break: prefer the pose matching standard commit's target, else insertion order). Walk back `masks` via `root_f18_.masks_to_pose(z*, choice.masks)` and set `choice.found = true`.
- `native/agent.hpp`:
  - No breaking changes: at `frame == 0`, `decide(game, false)` returns the exact `0..17` masks leading to `z*`; at `frame == 18`, `decide(game, true)` runs `adjust` from the engine's exact live state. (If `z*` was a pre-frame-18 lock, the piece locks naturally before `frame == 18`.)
- `native/c_api.cpp` & `src/block_stack_ai/native.py`:
  - Bump `abi_version` from `29` to `30`.
  - Add an extensible options struct `SearchConfigV2` passed to `fn_game_v2(...)` so future phases (2, 3, 4) do not keep extending flat parameter lists.
  - All existing `fn_*` entry points remain byte-for-byte compatible.

### Step 1.2 — Verification, Screening & Record Attempt
1. **Unit tests (`tests/test_experiment053.py`):**
   - Frame-18 pose landing parity against `blocks::Game` across 50 random boards (20 Hz & 30 Hz, levels 18 & 25).
   - Dominance pruning correctness (pruned poses never beat their dominator).
   - Constructed board test: a board where `I` wants col 9 and `O` wants col 1 — verify `reaction_commit` holds center at frame 18 instead of committing to col 9.
2. **Stored-game gate:** 28/28 input-for-input match for `v36` (20 Hz) and `v39r`/`d3v18` (30 Hz) with `reaction_commit_max_level = -1`.
3. **Timing (4 seeds × 4 processes):** Confirm ≤ 350 s/game (20 Hz) and ≤ 600 s/game (30 Hz).
4. **Probes (500 seeds each, paired by seed):**
   - Arms: `rc19` (levels 19–28 only) and `rc18` (levels 18–28), at both 20 Hz (probe A) and 30 Hz (probe B).
   - Bar: paired mean ≥ `+15,000` pts/game AND 95% bootstrap CI lower bound `> 0`, with band `19–28` Tetris share rising.
   - If passing, run standard record attempt (`gate → development (500) → held-out (1,000) → comparison (2,000)`), **saving compressed `inputs`**.

---

## 3. Phase 2 (Experiment 054): Transposition / Layer-1 Caching + Selective Margin-Based Deepening

### Problem Statement & Mechanism
Per [035 batched-evaluator.md](035-20hz-search-probes/batched-evaluator.md), **93.5%** of search time is board evaluation (`86.4%` `net.cpp`/`net_layer2.cpp`, `7.1%` `value.hpp` features) and `4.0%` is `reach.hpp`. `NetSearcher` currently has **zero caching** across transpositions (piece `A` then `B` reaching the same settled board as `B` then `A`, or repeated boards across roots in `backup2`/`backup3`), and runs **uniform `deep3` on 100% of decisions at 29+** regardless of margin.

### Part 2A — Exact Caching (Bit-Exact Speedup, Zero Accuracy Loss)

#### Step 2A.0 — Profiling Free Look (~15 min CPU)
Instrument a scratch bench on 200 decisions (50 each from bands `18`, `19–28`, `29–38`, `39+`) from stored games and measure exact hit rates & memory footprint for three per-decision direct-mapped caches (cleared at the start of each `NetSearcher::search()`):
1. **Full value cache (`ValCache`, 65,536 slots ≈ 3 MB):** key = `(columns[0..9], lines, drought, last, net_id)` → `double value`.
2. **Columns-only cache (`ColCache`, 4,096–16,384 slots):** key = `columns[0..9]` → caches **both** the 18 `double features[18]` AND the `float h_cells[256]` partial layer-1 sum from `start(net, columns, h)`. Even when `(lines, drought, last)` differ across branches, the board `columns` repeats heavily; `net_forward` then only adds the cached features + 4 scalars and calls `net_finish`.
3. **Internal reach cache (`ReachCache`, 4,096 slots):** key = `(columns[0..9], piece, speed_key)` for `record == false` calls (`ply_`, `ply2_`, `ply3_`) → compact vector of `(o, x, y)`.

**Predeclared Gate (2A):** Implement in `native/netsearch.hpp` (using fast 64-bit SplitMix/WyHash over the 10 `uint32_t` columns + exact key equality check on hit) every cache tier whose combined speedup yields **≥ 1.25× end-to-end game speedup** while passing **28/28 bit-for-bit identical replay parity** on both `v36` and `d3v18`.

### Part 2B — Selective Margin-Based Deepening & Budget Reallocation

#### Step 2B.0 — Margin-Flip Free Look (~2 h CPU)
Commit `experiments/054-selective-search/predeclared.md` first. On 500 sampled decisions per band (`18–28`, `29–38`, `39+`):
1. Compute `backup2` scores for all roots $r_0, r_1, \dots$ and measure the gap $g = r_0 - r_1$ (in level-18 Tetrises).
2. Run wide `deep3` (`roots=6, k=4, k2=3`) and selective `deep4` (`roots=2, k=2, k2=2, k3=2`) on the same boards.
3. Tabulate **flip rate & expected value gain** bucketed by margin $g \in [0, 0.25), [0.25, 0.5), [0.5, 1.0), [1.0, 2.0), [2.0, \infty)$ and by danger (`max_height >= 10` or `drought >= 8`).
4. **Gate:** Proceed only if (a) skipping `deep3` when $g > g_{\text{skip}}$ retains ≥ 99% of `deep3`'s value while saving ≥ 40% of `deep3` calls, AND (b) spending that saved budget on wider `deep3` (`roots=4..6, k=4, k2=3`) or `deep4` strictly on tight-margin/danger boards changes rank-0 on ≥ 10% of those critical boards with positive expected gain across sub-bands.

#### Step 2B.1 — Implementation & Arms
In `native/netsearch.hpp` (configured via `SearchConfigV2`):
- **Dynamic root pruning:** in `deep2_commit`, include every root `r` whose `backup2` score is within `margin_3` of `rescored_[0]` (clamped to `[min_roots, max_roots]`; if only 1 root is within `margin_3`, skip `backup3` completely).
- **Selective `backup4`:** add `backup4(columns, lines, drought, last, ..., k, k2, k3)` triggered ONLY when `level >= deep4_from_level` and `(max_height >= deep4_min_h || drought >= deep4_min_drought || top2_gap < deep4_margin)`.
- **Selective `deep2_adjust`:** in `deep_adjust`, when the top-2 `(current, preview)` pairs are within `adjust_margin`, rescore the top 2–3 pairs using `backup2` (`k = 2`) instead of `backup`.
- **Probe arms (500 seeds paired, keeping game time ≤ standing record):**
  - `sel_d3w`: margin-gated wide `deep3` (`max_roots=6, k=4, k2=3`, skip when gap > threshold).
  - `sel_d4`: margin-gated `deep3` + selective `deep4` on danger/close decisions (20 Hz 29–38 and 30 Hz 39+).
  - `sel_adj2`: selective `deep2_adjust` at 18–28.
- Standard promotion bar: paired mean ≥ `+15,000` pts/game, 95% CI lower bound `> 0`, game time ≤ 350 s (20 Hz) / ≤ 600 s (30 Hz).

---

## 4. Phase 3 (Experiment 055): Well-Agnostic Spatial Features + Clean Off-Policy Ranking/Distributional Training

**This is the highest-impact ML phase of the plan.** It directly fixes all four root causes behind the stagnation of `036` stage 2, `037`, `042 B`, `044 D`, `048`, and `051`:
1. **Broken hardcoded right-well features** (`well_column = 9` in `native/board.hpp` / `native/value.hpp`) that actively fight the agent's real **column-2 well** at 30 Hz 39+ and trap 20 Hz 29–38 in a suboptimal column-9 well.
2. **Trajectory-poisoning exploration** (`EXPLORE = 0.01` rolled through uncut `lambda = 0.95` returns in `experiment031.py` / `experiment023.py`), which caused `V39'`'s `-167k` level compression at 320–339.
3. **Macro `lines_left` variance drowning out decision margins** (0–110 Tetrises range vs 0.05–0.5 Tetris sibling margins, causing `044 D`'s training MSE to drop 3× while move agreement got *worse*).
4. **Scalar MSE collapse on bimodal death cliffs** (`-420k` early death vs 430-line cap).

### Part 3A — `FeatureSet V2` (Well-Agnostic, Spatial & Reach-Aware)

Create a new header `native/features_v2.hpp` (plus exact Python twin `src/block_stack_ai/features_v2.py` checked to `1e-6` on 10,000 random boards in `tests/test_features_v2.py`). **Do not alter `native/value.hpp`'s 18 legacy features.**

**Exact input specification (`NET_V2_INPUTS = 336`):**

| Group | Dim | Definition | Why It Fixes a Measured Defect |
|---|---:|---|---|
| Visible cells | 200 | 20×10 binary grid (`columns[c] >> hidden_rows`) | Full visible board |
| Per-column geometry | 60 | For each `c ∈ 0..9`: `height[c]`, `holes[c]`, `hole_depth[c]`, `col_trans[c]`, `well_depth_at[c]` (`max(0, min(h_L, h_R) - h[c])`, walls = 20), `well_reserve_at[c]` (`0..4`: rows cleared if vertical `I` drops at `c`) | Exposes column-2 wells (39+), column-0 wells (20 Hz), and column-9 wells (18–28) symmetrically with zero right-well bias |
| Surface diffs | 18 | For `c ∈ 0..8`: signed `clamp(h[c+1]-h[c], -4, 4)` and `|h[c+1]-h[c]|` | Lets even an MLP read local surface roughness & wells directly |
| Well-agnostic globals | 16 | `total_holes`, `hole_rows`, `total_hole_depth`, `agg_height_all`, `agg_height_ex_best_well`, `bumpiness_ex_best_well`, `max_height`, `mid_max_height` (`cols 3..6`), `row_trans`, `best_well_depth`, `best_well_reserve`, `pits_ex_best_well` (columns ≥3 below both neighbors, **excluding the deepest well column, NOT col 9**), `count_9_filled_rows`, `count_8_filled_rows`, `checkerboard_parity` (`sum (-1)^(r+c) cell[r,c]`), `overhang_cells` (empty cells with a filled cell above in same col AND open horizontally) | Stops `pits` and `bumpiness` from penalizing the real well; exposes parity & tuck/overhang geometry |
| Best-well column one-hot | 10 | One-hot of `argmax_c well_depth_at[c]` (all-zero if `best_well_depth < 2`) | Tells the net explicitly where the active well sits |
| Speed-aware reach deficit | 10 | For each `c ∈ 0..9`: `max(0, h[c] - reach_ceiling(c, period, rows, interval))` where `reach_ceiling` is a precomputed O(1) lookup table of max flat-stack height reachable by non-`I` pieces (`min` of `J/L/S/T/Z`) at that `(period, rows, interval)` | Directly encodes the exact 20 Hz col-0 (`h=9`) and 30 Hz Lv39 (`h=6–7` on edges vs `14` in center) physics cliff |
| Game context & stage | 22 | Speed band one-hot (4), `lines_left / 100` (1), piecewise-linear triangular basis over `lines_left` at knots `{0, 5, 10, 20, 40, 70, 110, 200, 300, 430}` (8), `drought / 10` (1), `drought >= 12` indicator (1), `last` piece one-hot (7) | Removes linear extrapolation errors near the 430-line cap (especially `420–429`) |

### Part 3B — Clean Value Representation & Training Objective (`Training V2`)

1. **Residual-over-par value parameterization:**
   Store a 431-float lookup table `float baseline[431]` inside the new `.bin` format (`net_v2_magic = 0x32563046`), holding the smooth expected remaining value (in level-18 Tetrises) of a clean game at `lines ∈ [0..430]`, computed once from un-explored games of the base agent.
   $$V_\theta(s) = \text{baseline}[\min(\text{lines}, 430)] + \Delta V_\theta(s)$$
   - Every target shifts by subtracting `baseline[lines]`, shrinking target range from `[0, 115]` Tetrises to roughly `[-25, +10]` Tetrises.
   - At inference time in C++, `net_v2_forward` adds `net.baseline[lines]` to the output (1 array lookup, zero overhead).

2. **Off-policy clean data collection (`fn_dump_tree_game`, ABI `31`):**
   - **Fix 1 — Record exploration flags and cut `lambda`-returns:** Add `uint8_t explored` to `BoardSample`. In `lambda_returns_clean(backup, data, lam)`, whenever step `t+1` is exploratory (`explored[t+1] == True`), **cut the eligibility trace** so no earlier state bootstraps through an exploratory move:
     ```python
     if last:
         out[t] = (1 - lam) * backup[t] + lam * (final[t] - points[t])
     elif data["explored"][t + 1]:
         out[t] = backup[t]
     else:
         out[t] = (1 - lam) * backup[t] + lam * (step + following)
     ```
     Additionally, replace uniform random suicide exploration with **controlled top-3 Boltzmann noise** ($\tau = 0.3$ Tetrises) on 2% of decisions, while still cutting the trace at every non-greedy step.
   - **Fix 2 — Dump sibling decision trees for ranking distillation:** On a deterministic stride (every 4th decision, plus 100% of decisions where `top1 - top2 < 0.5` Tetrises or `max_height >= 10`), record the decision group: all legal afterstates $s'_1, \dots, s'_m$ reachable at that decision (or top-12 by 1-ply `V`), each with its `clear_reward` $r_i$ and its **frozen teacher deep-search value** $Q^*_i = r_i + \text{backup2/3}(s'_i)$.

3. **Composite Loss Function (Distributional Value + Sibling-Ranking KL):**
   - **HL-Gauss Distributional Value Loss ($\mathcal{L}_{\text{val}}$):** Discretize $\Delta V \in [-30, +15]$ Tetrises into $K = 51$ bins (width $\approx 0.9$ Tetrises) with Gaussian target smoothing $\sigma = 0.75 \times \text{bin\_width}$ (Farebrother et al., 2024). Predict logits $\ell(s) \in \mathbb{R}^{51}$, train with cross-entropy against the HL-Gauss target distribution; define scalar $\Delta V_\theta(s) = \sum_{k=1}^{51} \text{softmax}(\ell(s))_k \cdot c_k$. (Computing the 51-element softmax + dot product in C++ takes ~50 ns, < 1% of forward time.)
   - **Sibling-Ranking ListNet KL Loss ($\mathcal{L}_{\text{rank}}$):** For each sampled decision group $g = \{(s'_{g,i}, r_{g,i}, Q^*_{g,i})\}_{i=1}^{m_g}$:
     $$p^*_{g,i} = \text{softmax}_i\!\left(\frac{Q^*_{g,i}}{\tau}\right), \qquad \hat{p}_{g,i} = \text{softmax}_i\!\left(\frac{r_{g,i} + V_\theta(s'_{g,i})}{\tau}\right)$$
     $$\mathcal{L}_{\text{rank}} = \text{mean}_g \; \text{KL}\!\left(p^*_g \,\|\, \hat{p}_g\right), \quad \tau = 0.20 \text{ Tetrises (~4,560 pts)}$$
   - **Total Loss:** $\mathcal{L} = \mathcal{L}_{\text{val}} + \alpha \, \mathcal{L}_{\text{rank}}$ (start with $\alpha = 2.0$, ablate $\alpha \in \{0.0, 1.0, 2.0, 4.0\}$ on offline validation rounds).

### Step 3.0 — Offline Proof-of-Concept Gate (Before Any New Games, ~1–2 h CPU)
Commit `experiments/055-v2-features-and-loss/predeclared.md` first.
Test `FeatureSet V2` + `Training V2` **offline on `044`'s exact cached dataset** (`runs/036-data/stage2/` rounds 0–2 + `experiments/044-deep-targets/deep-targets-1494152.npz`, evaluated on rounds 3–5's 6,000 votes — the exact benchmark where `044 D` scored **-1.38 pp** and `043` wide scored **+0.50 pp**):
- **Ablation matrix (all same 336-256-128 size first to isolate representation + loss from capacity):**
  1. `legacy_ctrl`: existing 231 inputs, scalar MSE (reproduces `044` control: `81.68%`).
  2. `feat_v2_mse`: `FeatureSet V2` (336 inputs), residual baseline, scalar MSE.
  3. `feat_v2_hlgauss`: `FeatureSet V2`, residual baseline, HL-Gauss value loss.
  4. `feat_v2_rank`: `FeatureSet V2`, residual baseline, HL-Gauss + Sibling-Ranking KL ($\mathcal{L}_{\text{rank}}$ on `d3_18` sibling Q-values).
- **Predeclared Offline Gate (ALL three must pass to advance to live games):**
  1. **Decision agreement:** `feat_v2_rank` beats `legacy_ctrl` in 1-ply agreement with `d3_18`'s choice by **≥ +2.0 percentage points** pooled over rounds 3–5 (exact McNemar $p < 10^{-6}$, **every round positive**).
  2. **Calibration (`042` bar):** risk bias (holey vs clean) reduced by ≥ 50% vs `legacy_ctrl`, AND garbage-board gap ≥ `-3.0` Tetrises.
  3. **Band invariance:** positive agreement gain in both `0–129` and `130–229` sub-bands.

### Step 3.1 — Track A: 30 Hz Late Network (`V39_v2`, 320+ Lines)

> **Format priority (owner decision):** Run Track A (30 Hz `39+`) first as a clean, ~2–3 day zero-handover live validation of `FeatureSet V2` + `Training V2` (nothing below 320 moves, and two concrete defects — broken `col 9` features on a `col 2` well plus `-167k` exploration bias — are already isolated there), then immediately put primary effort into Track B (20 Hz `29–38`, the main format with the larger strategic gap to close).

1. **Round 0 data:** Play 600 clean `d3v18` games on unused training seeds (`18,400–18,999`, saving `inputs` + dumping 320+ boards + sibling Q-trees with `backup2` k=4 and `backup3` on tight margins). Compute `baseline[320..430]` from clean round-0 games.
2. **Train `V39_v2` from scratch** (no warm start from `V39'`) with `FeatureSet V2` + `Training V2` (HL-Gauss + sibling-KL + off-policy clean `lambda = 0.95` returns).
3. **2-sweep cap:** sweep 1 on round 0; play 300 own-round games (top-3 Boltzmann exploration 2% with trace-cutting) for sweep 2.
4. **Offline check before probe:** Verify band-invariant calibration across `320–339`, `340–359`, `360–379`, `380–399`, `400–429` (bias within ±15k everywhere, no `-167k` cliff).
5. **Probe B (500 seeds paired against `d3v18`):** Bar ≥ `+15,000` pts/game, 95% CI `> 0`. Record attempt if passing (`dev → held-out → comparison`).

### Step 3.2 — Track B: 20 Hz Mid Network (`V29_v2`, 230–319 Lines) — Breaking the Right-Well Trap
1. **Multi-well round-0 data collection (~3 h CPU):**
   - Generate diverse initial well states at 230–319 by playing 400 round-0 games at 20 Hz where **half** play from standard `v36` and **half** use a temporary 10-line seeding bias at lines `220–230` (leaving `col 0` or `col 2` open) *strictly during round-0 board collection* so the training set contains **clean left-well, center-well, and right-well boards** all valued by the exact same true-points expectimax (`backup2`/`backup3`). *(Note: never use horizontal board mirroring at inference time — NES piece shapes and spawn `x=5` are asymmetric.)*
2. **Train `V29_v2` from scratch** (no `015` right-well warm start) using `FeatureSet V2` (`well_reserve_at[0..9]` + `reach_ceiling[0..9]`) + `Training V2` (with exact true-scale handover at 320 using `V39_v2` at 20 Hz).
3. **2-sweep TreeStrap:** Let expectimax + `V29_v2` freely choose whichever well column maximizes true expected points. Track mean column heights `[h0..h9]` and deaths at 230–329 on every sweep.
4. **Probe A (500 seeds paired against `v36`):** Bar ≥ `+20,000` pts/game, 95% CI `> 0`, deaths at 230–319 ≤ base. If `V29_v2` shifts to left/col-2 well, follow immediately with **Track C (`V18_v2`, 0–229 lines)** so the 230-line handover aligns naturally.

---

## 5. Phase 4 (Experiment 056): Next-Gen Spatial Neural Architectures (CPU NNUE + GPU ConvNet)

Once `FeatureSet V2` and `Training V2` are proven in Phase 3, replace the flat dense MLP with architectures that have **spatial inductive bias** without blowing up search time.

### Path 4A (CPU-Native — Runs Immediately Even While GPUs Are Busy): Quantized AVX-512 VNNI NNUE (`net_nnue.cpp`)

The Ryzen 9 9950X supports `avx512_vnni` (`_mm512_dpbusd_epi32`), executing **64 int8×uint8→int32 MACs per clock cycle per core**.

#### Architecture (`NNUE-V1`, magic `0x45554E4E`)
- **Sparse Spatial Input Layer (~650–800 binary/sparse features, ~100–140 active per board):**
  - 200 visible cells (`row × col`).
  - Per-column height bucket (`10 × 21 = 210`).
  - Adjacent column diff `(c, clamp(h[c+1]-h[c], -4, 4))` (`9 × 9 = 81`).
  - Per-column well-reserve one-hot `(c, 0..4)` (`10 × 5 = 50`).
  - Per-column hole-count bucket `(c, 0..4+)` (`10 × 5 = 50`).
  - Row fill-count indicators (`9-filled`, `8-filled`, `empty` per row = 60) + reach-deficit buckets (`10 × 4 = 40`) + dense context features (32 dense floats: drought, stage basis, last piece, band).
- **Accumulator & Layers:**
  - `L1` (sparse → `512` `int16_t` accumulator): add `w1[feat]` for each active sparse feature (~120 AVX-512 `vpaddw` adds ≈ ~150 ns) + dense feature projection → **Clipped ReLU (`clamp(0, 127)`)** quantized to `uint8_t[512]`.
  - `L2` (`512 → 64`, `int8_t` weights): `vpdpbusd` (~150 ns).
  - `L3` (`64 → 64`, `int8_t` weights): (~40 ns).
  - `Out` (`64 → 1` scalar or `64 → 51` HL-Gauss expectation, float32): (~30 ns) + `baseline[lines]`.
- **Target throughput:** **≤ 0.8–1.5 µs / board** on one 9950X core (vs `3.7 µs` today for `231→256→128` float32) — **2.5–4× faster AND 2× wider with rich spatial features.**

#### Implementation & QAT Recipe
1. **PyTorch QAT module** (`src/block_stack_ai/nnue.py`): exact parity with C++ `native/nnue_features.hpp`, straight-through estimator for `ClippedReLU(0, 1)` scaled by `127`, weight clipping `[-127/64, 127/64]`, trained with `Training V2` (HL-Gauss + sibling-KL + AdamW + cosine decay). Export verifies `max |cpp_val - torch_val| < 2e-3` Tetrises on 2,000 boards.
2. **C++ translation unit** (`native/net_nnue.cpp`, compiled with `-O3 -march=native -mavx512f -mavx512bw -mavx512vnni`, with clean scalar fallback `#ifndef __AVX512VNNI__`).
3. **Offline gate before games:**
   - Microbenchmark ≤ 1.5 µs/board on 9950X.
   - Beats Phase 3's float32 `FeatureSet V2` MLP on held-out sibling-agreement by **≥ +1.0 pp** (or ties it at **≥ 2× faster** game time, enabling deeper Phase 2 selective search).

---

### Path 4B (When a GPU Card Frees): Spatial Row-Column ConvNet + Two-Tier / GPU-Batched Search

#### Architecture (`SpatialValueNet` — value-only, NO policy head replacing search)
- **Input Tensor** `(B, 8, 20, 10)` + metadata `(B, 28)`:
  - Channels: (0) filled cells, (1) covered hole mask, (2) open overhang/tuck mask, (3) normalized column height plane, (4) speed-aware reachability mask, (5) row fill ratio plane, (6) vertical-`I` clearable well cells, (7) row coordinate ramp (`r / 19`).
- **Backbone:**
  - **Parallel Spatial Stem:**
    $$\text{stem}(X) = \text{Conv}_{5\times5}(X) + \text{Conv}_{20\times1}(X) + \text{Conv}_{1\times10}(X) + \text{Linear}(\text{meta})_{[:, :, 1, 1]}$$
  - **4–6 Residual ConvBlocks** (`channels = 64` or `96`, `3×3` conv + GroupNorm/BatchNorm + SiLU/ReLU).
  - **Value Head:** `Conv1×1(C → 4)` → Flatten (`800`) → `Linear(800 → 256)` → ReLU → low-rank `lines_left` modulation (16-dim basis over `lines ∈ 0..430`) + **51-bin HL-Gauss head** (trained with `Training V2`).

#### Fast Integration Into Deep Expectimax (Two Stages)
1. **Stage 1 — Two-Tier Expectimax (or Offline Teacher Distillation):**
   - Keep Phase 4A's **AVX-512 NNUE** at deep leaves and for candidate pruning.
   - Evaluate ONLY the **top frontier nodes** (~175–400 boards/decision) in **one batched FP16 GPU call** via a shared-memory GPU worker across all 24 CPU game processes — OR use the ConvNet strictly offline as a super-strong teacher whose sibling-Q values distill into the CPU AVX-512 NNUE via sibling-KL loss (zero GPU needed at play time).
2. **Stage 2 — Level-Synchronous GPU Expectimax (Only if Stage 1 clears a +20k probe bar and a GPU is free for eval):**
   - Refactor `NetSearcher` into breadth-first level queues (as designed in [035 batched-evaluator.md](035-20hz-search-probes/batched-evaluator.md): 2–6 batched forwards per decision, uploading compact `10×uint32 + meta` words and building channels on GPU).
   - Gate: offline sibling-agreement ≥ `+2.5 pp` over Phase 4A NNUE, and paired 500-game probe ≥ `+15,000` pts/game at ≤ 350 s / 600 s per game.

---

## 6. Phase 5 (Experiment 057): Unified Clean TreeStrap / Expert-Iteration Cycle + All-Band Ablation

Once the winning search (Phases 1–2) and winning architecture + loss (Phases 3–4) are validated:

1. **Multi-band coordinated TreeStrap (2–3 generations max per band, top-down `39+ → 29–38 → 18–28`):**
   - Play **1,000 clean training games** per round (disjoint training seeds, saving `inputs`, 2% top-3 Boltzmann exploration with strict trace-cutting, plus sibling-Q dumps on 25% of decisions + 100% of close-margin/danger decisions).
   - **Automatic per-sweep guards** (a failing sweep is rejected before probing):
     - Garbage-board gap (20-hole vs clean at line 0) ≥ warm start.
     - Band-invariant calibration bias within `±15k` across every 20-line sub-band.
     - Held-out sibling-agreement strictly improving or within `-0.3 pp` of previous best.
     - Probe A style guards: level-18 singles ≤ base + 3 games over 40; P(230) ≥ 99.0%; P(320) not collapsing.
2. **Clean All-Band Unified Network Ablation (The *right* version of 043 C):**
   - With well-agnostic features, `lines_left` piecewise/EvDev conditioning, and NNUE/ConvNet capacity, train **one single all-band network (lines 0–430)** across all bands simultaneously and compare head-to-head on probe A/B against the 3-network stitched agent (eliminating the artificial value cliffs at lines `230` and `320`).
   - Keep whichever wins on paired probe B, then run full **record attempts** at **both 30 Hz and 20 Hz** (`gate → development (500) → held-out (1,000) → comparison (2,000)`).

---

## 7. Phase 6 (Experiment 058, Stretch Goal): Clean-Board Backward Expectimax Tablebase Backed by Our Value Net

Only start Phase 6 after Phases 1–5 have landed new records and if targeting theoretical optimality (**2.65M–2.75M+ at 30 Hz** and **2.00M+ at 20 Hz**).

1. Collect a **compact clean-board set** $S_{\text{clean}}$ (~20M–100M distinct 0-hole, max-height ≤ 12 boards — ~500 MB–2.5 GB packed) from fast NNUE self-play games per format.
2. Run **exact backward expectimax** from `lines = 429` down to `0` (`0..329` at 20 Hz / `0..379` at 30 Hz), **evaluating every boundary edge `s' ∉ S_clean` with our Phase 4/5 value net $V_\theta(s')$** instead of assuming instant top-out (`V = 0`, which is BetaTetris Tablebase's main weakness).
3. At play time, query the tablebase on clean boards (O(1) lookup, effectively infinite-depth exact expectimax) and seamlessly fall back to Phase 2/4 online expectimax search on dirty/digging/late-killscreen boards.

---

## 8. Master Execution Schedule, File Map & Verification Matrix

### File-by-File Map of Planned Changes

| Phase | New / Modified C++ Files | New / Modified Python Files | Experiment Folder & Tests |
|---|---|---|---|
| **1 (053)** | `native/reach.hpp`, `native/netsearch.hpp`, `native/c_api.cpp` (ABI 30 + `SearchConfigV2`) | `src/block_stack_ai/native.py`, `experiment053.py`, `experiment053eval.py` | `experiments/053-reaction-commit/`, `tests/test_experiment053.py` |
| **2 (054)** | `native/netsearch.hpp` (caches + margin deepening + `backup4`), `native/c_api.cpp` | `src/block_stack_ai/native.py`, `experiment054.py` | `experiments/054-selective-search/`, `tests/test_experiment054.py` |
| **3 (055)** | `native/features_v2.hpp`, `native/net_v2.hpp`, `native/net_v2.cpp`, `native/CMakeLists.txt`, `native/agent.hpp` (`explored` flag), `native/c_api.cpp` (ABI 31) | `features_v2.py`, `train_v2.py`, `experiment055.py`, `experiment055eval.py` | `experiments/055-v2-features-and-loss/`, `tests/test_features_v2.py`, `tests/test_experiment055.py` |
| **4A (056a)** | `native/nnue_features.hpp`, `native/net_nnue.hpp`, `native/net_nnue.cpp` (AVX-512 VNNI), `native/CMakeLists.txt`, `native/c_api.cpp` (ABI 32) | `nnue.py`, `experiment056a.py` | `experiments/056a-avx512-nnue/`, `tests/test_nnue.py` |
| **4B (056b)** | `native/batch_eval.hpp` (level-sync / two-tier IPC hook), `native/netsearch.hpp` | `spatial_net.py`, `gpu_eval_server.py`, `experiment056b.py` | `experiments/056b-spatial-convnet/`, `tests/test_spatial_net.py` |
| **5 (057)** | None (uses ABI 32+) | `experiment057.py`, `experiment057eval.py` | `experiments/057-clean-treestrap/`, `tests/test_experiment057.py` |
| **6 (058)** | `native/tablebase/` (separate CMake target) | `experiment058.py` | `experiments/058-value-tablebase/` |

### Summary of Compute Budgets, Gates & Stop Rules

| Phase | Free Look / Offline Gate Cost | Full Run Cost | Compute | Predeclared Go/No-Go Gate | Expected Upside |
|---|---|---|---|---|---|
| **1 (053)** | 2–4 h CPU | 1–1.5 d code + ~8 h games | CPU only | $\sum \Delta U \ge +15\text{k}$/game (CI > 0, band-invariant) → probe ≥ `+15k` | `+15k to +40k` (both formats, 18–28) |
| **2 (054)** | 2 h CPU | 1 d code + ~6 h games | CPU only | Cache ≥ `1.25×` bit-exact speedup; selective search ≥ `+15k` at ≤ base game time | `1.5–2.5×` speed + `+15k to +35k` |
| **3 (055)** | 2 h CPU (on 044 cache) | 2 d code + 1–2 d CPU/GPU | CPU (or free GPU) | Offline ≥ `+2.0 pp` sibling agreement + calibration pass → probe ≥ `+15k` (30 Hz) / `+20k` (20 Hz) | `+40k–80k` (30 Hz 39+) & `+40k–100k` (20 Hz 29–38) |
| **4A (056a)** | 2 h CPU | 2–3 d code + 1 d train/probe | CPU only (AVX-512) | ≤ `1.5 µs`/board + beats/ties Phase 3 offline at ≥ 2× speed → probe ≥ `+15k` | `2–4×` faster + `+20k to +50k` |
| **4B (056b)** | 4 h GPU | 3 d code + 1–2 d GPU train | Needs 1 free 3090 | Offline ≥ `+2.5 pp` over 4A NNUE → probe ≥ `+15k` | `+30k to +70k` (esp. digging & 39+) |
| **5 (057)** | Per-sweep auto guards | 2–3 d games + train | CPU + optional GPU | Record rule: dev ≥ `+15k` & CI > 0, held-out CI > 0, then `comparison` | Consolidates gains across all bands |
| **6 (058)** | 10M-board prototype (1 d) | 3–5 d build + eval | CPU + SSD + GPU | Prototype clean-band gain ≥ `+20k` at 18–36 | Ceiling push (`2.65M+` / `2.0M+`) |

### Key Risks & Mitigations
- **Bit-exact replay breakage when modifying `native/`:** Keep all legacy `fn_*` and `ValueNetwork` paths untouched; isolate new SIMD/quantized kernels in dedicated `.cpp` translation units (`net_v2.cpp`, `net_nnue.cpp`); run a mandatory 28/28 stored-game gate on `v36` and `d3v18` after every native build.
- **Over-optimizing on probe A/B seeds:** Strictly isolate `development` (500), `012 held-out` (1,000), and `comparison` (2,000); cap sweeps at 2–3 per network; require predeclared offline agreement + calibration checks before probing.
- **Left-well seeding at 20 Hz hurting 18–28 transition:** Test `V29_v2` first on 230–319 from `v36`'s natural handover (testing whether flexible well switching at 230 works), and only retrain `V18_v2` for full-game left-well play if `V29_v2` proves left/col-2 well dominates at 29–38.
- **QAT / NNUE quantization drift:** Unit-test `max |cpp - torch| < 2e-3` Tetrises on 2,000 real boards across all bands and verify move-agreement parity against float32 QAT weights before playing games.
- **CPU/GPU contention:** Phases 1, 2, 3, and 4A require zero GPU; every long CPU run checks `uptime` first and uses `nice -n 10` / adaptive `--jobs` (20–28 threads), writing resumable JSONL outputs and `runs/NEXT-AGENT-0NN.md` handovers.

---

## 9. Immediate Kickoff Checklist for the Next Agent

1. Confirm clean repo (`git status`) and run the two baseline unit-test commands from Section 0.
2. Create `experiments/053-reaction-commit/predeclared.md` with the exact Step 1.0 gate and commit it **alone** before writing any script.
3. Run the Step 1.0 Frame-18 reaction-commit free look (20 Hz `v36-A.json.gz` + 200 30 Hz `d3v18` probe A games with saved `inputs`), and in parallel run Step 2A.0's 15-minute transposition/layer-1 cache hit-rate profiler.
4. Report both free-look tables; implement whichever clears its gate first (ideally Phase 2A exact caching + Phase 1 reaction-commit together in ABI 30 `SearchConfigV2` so the native library rebuilds once), then move directly into Phase 3 (`FeatureSet V2` + `Training V2` offline proof on `044`'s cached 1.49M rows).
