# Fallgorithm: Close-Out Plan

Written 2026-12-11 after the owner's decision to stop active AI development on Fallgorithm ([experiments/REPLAN-2026-12.md](experiments/REPLAN-2026-12.md)).

**Final standing records (frozen):**
- **20 Hz / 300 ms:** `v36` — **1,915,044** held-out (`012`, 1,000 seeds); **1,928,637** on `comparison` (2,000 seeds), **+48,795** (95% `+36,860..+60,725`) vs BetaTetris Normal/high ([036 notes](experiments/036-20hz-full-reteach/notes.md), [039 notes](experiments/039-comparison-betatetris/notes.md)).
- **30 Hz / 300 ms:** `d3v18` — **2,567,392** held-out (`012`, 1,000 seeds); **2,580,785** on `comparison` (2,000 seeds), **+118,546** (95% `+103,835..+132,829`) vs BetaTetris Normal/high ([041 notes](experiments/041-30hz-deeper-search/notes.md)).

This plan closes Fallgorithm cleanly in the style of `../chess-model/PLAN-close.md` and `../chess-model-public/`: first updating Block Stack Web (`../block-stack-arena`) with both refreshed record bots and a live browser AI with on-the-go tap speed and reaction time controls, then publishing an interactive technical whitepaper in `docs/`, then archiving and verifying the repository. **No step runs until the owner approves this plan.**

---

## 0. Short Version

| Step | What | Repo | Est. Time | Verification / Gate |
|---|---|---|---|---|
| **1A. Refresh Web Bots** | Upgrade `Master` (20 Hz, Lv 18) → `v36` and `Fallgorithm` (30 Hz, Lv 18) → `d3v18` recordings (100 seeds each) | `../block-stack-arena` | ~1–2 h (~25 min CPU) | `npm run verify` (1,000/1,000 WASM hash parity), `npm test`, `npm run build` |
| **1B. Live AI Mode (WASM)** | Compile `fallgorithm/native/` to a WASM Web Worker + bundle 5 `.bin` nets (~1.8 MB); add Live AI screen with on-the-go tap speed, reaction time, depth, and network controls | `../block-stack-arena` | ~1–2 d | WASM-vs-native parity on `v36` & `d3v18`; mid-game slider tests; `npm test` + `npm run build` + browser check |
| **2. Interactive Whitepaper** | Build `docs/` static whitepaper (`index.html`, `content.md`, `static/{css,js,images,data}`) with embedded WASM replay demo, architecture SVG, 4 interactive charts, negative results, and per-game CSVs | `fallgorithm` (`docs/`) | ~1–2 d | All numbers generated from verified repo JSONs/JSONLs; independent number audit; browser visual check |
| **3. Repo Close-Out & Hygiene** | Retain `041` comparison table out of `runs/`, rewrite `README.md` top summary, mark `PLAN.md` CLOSED, finish `experiments/README.md` index (`040–057`), add `REPRODUCE.md` + `SHA256SUMS` | `fallgorithm` | ~2–4 h | Both non-integration pytest suites + 28/28 `v36` & `d3v18` parity gates pass |
| **4. Release & Hosting (Owner Gate)** | Push `block-stack-arena` (Coolify deploy), push `fallgorithm`, publish `docs/` whitepaper (GitHub Pages / clean public repo like `chess-model-public`) | Both / optional public repo | ~1–2 h | Explicit owner OK before any push, deploy, or public repo creation |

Total estimated work: **~3–5 days** (CPU only; no GPU training, no new research experiments).

---

## 1. Scope & Frozen Decisions

- **Closed (no further AI experiments):** Active research ends with `v36` and `d3v18`. Both optional branches in [experiments/REPLAN-2026-12.md](experiments/REPLAN-2026-12.md) (Branch 1 stacked `053R` + clean `V39'`; Branch 2 Spatial-RL reset) stay documented as parked notes only.
- **Explicitly excluded:** No Experiment `058` tablebase; no frame-advanced RNG manipulation.
- **Retained untouched:** All five pinned final network `.bin` files, `012`'s held-out seeds, `comparison` seeds, and all existing `experiments/000..057` records remain intact.
- **Pushes and deploys:** Every commit lands locally on `main` first; pushing to remote, triggering Coolify, or creating a public mirror waits for explicit owner approval (Step 4).

---

## 2. Step 1: Update Block Stack Web (`../block-stack-arena`)

### Step 1A — Refresh Recorded VS AI Bots (~1–2 hours)

`../block-stack-arena/engine/` already vendors Block Stack at commit `4d46782` ([VENDORED.md](../block-stack-arena/engine/VENDORED.md)), the exact engine commit `v36` and `d3v18` ran on, so the existing WASM game engine (`src/engine/arena.mjs`) needs no rebuild for Step 1A.

1. **Update `../block-stack-arena/tools/make_bots.py`:**
   - Bump `FALLGORITHM_COMMIT` to `fallgorithm`'s pinned record-clean commit (keeping `ENGINE_COMMIT = "4d46782"`).
   - Upgrade **Master** (`20 Hz / 300 ms`, level 18) from Experiment `012` to **`v36`** (035's search + `036/stage2/value_sweep2.bin`, `036/stage3/value_sweep1.bin`, `031/value_sweep5.bin`), keeping level 9 on Experiment `012`.
   - Upgrade **Fallgorithm** (`30 Hz / 300 ms`, level 18) from Experiment `030` `v29` to **`d3v18`** (041's search + `032/value_sweep9.bin`, `030/value_sweep8.bin`, `031/value_sweep5.bin`), keeping level 9 on Experiment `012`.
   - Update bot blurbs and `agents` metadata in `make_bots.py` and `../block-stack-arena/README.md` so the UI honestly labels `v36` (20 Hz record) and `d3v18` (30 Hz record).
   - Keep `Rookie`, `Club Player`, `Pro`, and all level-9 recordings unchanged so the difficulty ladder stays smooth.
2. **Record the 200 upgraded games (100 `v36`, 100 `d3v18`)** on `block-stack-arena`'s fixed 100-seed list (`~10 min` for `v36` + `~15 min` for `d3v18` on 28 CPU threads), regenerate `public/bots/index.json` and `public/bots/stats.json`.
3. **Verify:**
   - `npm run verify`: all 1,000 bot games replay hash-for-hash in `arena.mjs`.
   - `npm test` and `npm run build`: all pass cleanly.

### Step 1B — Add Live AI Mode With On-the-Go Tap Speed & Reaction Time (~1–2 days)

#### Architecture (100% client-side, static hosting preserved)
- **Zero backend required:** All C++ files needed for `v36` and `d3v18` (`native/board.hpp`, `reach.hpp`, `value.hpp`, `net.hpp`, `net.cpp`, `net_layer2.cpp`, `netsearch.hpp`, `agent.hpp`) are standard portable C++20 with zero x86 intrinsics.
- **Dedicated WASM AI build (`../block-stack-arena/wasm/ai.cpp` + `wasm/build-ai.sh`):**
  - Compiled with Emscripten (`emscripten/emsdk:4.0.15`, matching `wasm/build.sh`) using `-std=c++20 -O3 -msimd128 -fno-fast-math -ffp-contract=off` into a standalone ES module (`src/engine/ai.mjs`), leaving `src/engine/arena.mjs` untouched.
  - Exposes a minimal C API over a `blocks::Game` + `LiveAgent`:
    - `ai_create(start_level, seed, line_cap)` / `ai_destroy(ctx)`
    - `ai_load_net(ctx, slot, ptr, size)` — loads the 5 float32 networks (`v36` early/mid, `d3v18` early/mid, shared `V39'`, 362 KB each = **1.8 MB raw / ~1.3 MB gzipped** in `public/ai/`, lazy-loaded only when the user opens Live AI).
    - `ai_set_config(ctx, tap_interval, reaction_frames, depth_tier, net_set)` — stages new limits and applies them cleanly at the **next piece spawn** (so an in-flight piece never breaks mid-flight shift/rotate wait timers or misses its reaction frame).
    - `ai_step_piece_decision(...)` / `ai_tick(ctx)` — computes commit/adjust masks and advances frames, returning the `arena_view`-compatible board bytes plus telemetry (`last_decision_ms`, `eval_points`, `drought`, `active_interval`, `active_reaction`, `pending_change`).
- **Web Worker (`src/ai-worker.ts`):**
  - Runs `ai.mjs` off the main thread so the browser UI, sliders, pause, and animations never stutter—even during a ~350–620 ms `3-ply` killscreen calculation.
  - Uses **piece-by-piece live stepping** (no multi-piece lookahead buffer), so changing tap speed, reaction time, depth, or network set mid-game takes effect on the **very next piece**.

#### Exact Controls & Valid NES Limits
Per [src/block_stack_ai/limits.py](src/block_stack_ai/limits.py), NES tapping requires a release frame between fresh presses (`tap_interval = max(2, round(60.0988 / tap_hz))`), making **30 Hz (`interval = 2`) the true NES tapping ceiling**:

| Control | Options / Range | Live Behaviour |
|---|---|---|
| **Tap Speed** | Discrete valid NES intervals: `6 Hz (10f)`, `7.5 Hz (8f)`, `10 Hz (6f)`, `12 Hz (5f)`, `15 Hz (4f)`, `20 Hz (3f, v36)`, `30 Hz (2f, d3v18 max)` | Applied at next piece spawn; `ReachSearch` immediately recomputes exact legal placements for the new interval |
| **Reaction Time** | `0 ms (0f, instant)` to `700 ms (42f)` in 50 ms / 3-frame steps (`300 ms / 18f` marked as benchmark) | Applied at next piece spawn (`0 ms` runs full preview-known search at spawn; `>0 ms` commits blind and adjusts at frame `reaction_frames`) |
| **Search Depth** | **1-ply Fast** (~20–30 ms, mobile-safe), **2-ply Real-time** (~90–150 ms, smooth 60 fps through Lv 39+), **3-ply Record** (exact `v36`/`d3v18` `deep3`; smooth at 18–28, shows live `THINKING` / ms readout if a 29+ piece takes >300 ms) | Applied at next piece spawn |
| **Brain (Networks)** | **Auto** (`≤ 22 Hz → v36`, `> 22 Hz → d3v18`), or manual **v36 (20 Hz)** / **d3v18 (30 Hz)** | Applied at next piece spawn; shows an honest small note when playing outside trained `20/30 Hz, 300 ms` benchmark settings |
| **Session Controls** | Start level (`0–29`, default `18`), Line cap (`430` benchmark / `Endless`), Seed / New Game, Pause (`P`), Playback speed (`1× / 2× / 4×`) | Live playback controls; ranked VS AI modes stay untouched on verified recordings |

#### UI Integration & Verification
- Add a fourth main-menu button **`LIVE AI`** (`index.html`, `src/main.ts`, `src/live-ai.ts`, `src/style.css`), matching Block Stack Arena's NES-framed style (`DESIGN.md`, `PRODUCT.md`), keyboard/gamepad/touch support, and `prefers-reduced-motion`.
- **Verification gates:**
  1. **WASM-vs-native parity test:** Run `ai.mjs` in Node on 3 seeds each for `v36` (20 Hz / 300 ms / 3-ply) and `d3v18` (30 Hz / 300 ms / 3-ply) and verify score/lines/moves match native (documenting any tiny float rounding difference if `-msimd128` changes summation order; keep `-fno-fast-math -ffp-contract=off` for exactness).
  2. **Dynamic mid-game change test:** Unit/Node test stepping a game while changing `tap_interval` (30 → 10 → 20 Hz), `reaction_frames` (18 → 0 → 30), `depth_tier` (3 → 1 → 2), and `net_set` mid-piece, asserting zero crashes, zero illegal taps, and clean switch on the next spawn.
  3. **Browser smoke & performance check:** Open in browser (`npm run dev`), measure actual ms/decision across 1-ply / 2-ply / 3-ply at Lv 18, 29, and 39, confirm sliders update live on the next piece, and run `npm test`, `npm run verify`, and `npm run build`.

---

## 3. Step 2: Interactive Technical Whitepaper (`docs/`)

Modelled directly on `../chess-model/docs/` and `../chess-model-public/docs/` (clean academic static page: `index.html` + `content.md` rendered via `marked.js`, Bulma + custom CSS, table-of-contents sidebar, interactive charts, embedded replay demo, and downloadable CSV records — serveable directly via GitHub Pages from `docs/` or locally via `python -m http.server 8000 --directory docs`).

### File Layout (`fallgorithm/docs/`)
- `docs/index.html` — Header, title, author, quick-jump buttons (`Results`, `Game Demo`, `Method`, `Negative Results`, `Play Live`), TOC, footer.
- `docs/content.md` — Full whitepaper narrative and tables.
- `docs/static/css/index.css` — Typography, metric strip, finding cards, replay frame, chart layout (matching `chess-model/docs/static/css/index.css` aesthetic).
- `docs/static/js/render.js` — Markdown loader + TOC generator.
- `docs/static/js/charts.js` — Four interactive SVG charts built from `docs/static/data/*.json` / `*.csv`.
- `docs/static/js/replay.js` — Interactive Block Stack replay player powered by `arena.mjs` (copied/built from the same `4d46782` engine).
- `docs/static/images/architecture.svg` — Clean diagram of the reachability BFS + 3-ply expectimax + 3-band value network + TreeStrap training loop.
- `docs/static/data/`:
  - `games.json` — 4–6 curated real games (with exact seed, metadata, band jump frames, and base64 gzipped inputs):
    1. `d3v18` 30 Hz showcase (high-score / 3.0M+ cap game with 39+ column-2 Tetrises).
    2. `v36` 20 Hz showcase (2.1M+ game clearing through 29–38).
    3. `v36` 20 Hz level 29–38 killscreen autopsy (showing the col-0 reach cliff and I-drought survival challenge).
    4. `d3v18` vs earlier `v39r` / `012` contrast (showing how deeper commit/adjust lifted 18–28 Tetris efficiency).
  - `comparison-20hz.csv` & `comparison-30hz.csv` — Per-game results of the 2,000-game `comparison` benchmarks (`v36` and `d3v18`, derived from `runs/039/v36-comparison.jsonl` and `runs/041eval/comparison-d3v18.jsonl`).
  - `summary.json` — Verified aggregate metrics for all charts (generated by a single reproducible script `scripts/build_whitepaper_data.py` directly from committed experiment JSONs and `runs/` archives — zero hand-typed chart data).

### Sections of `docs/content.md`
1. **Abstract, TL;DR & 4-Card Metric Strip:**
   - `+118,546` vs BetaTetris at 30 Hz (`2,580,785` on 2,000 `comparison` games)
   - `+48,795` vs BetaTetris at 20 Hz (`1,928,637` on 2,000 `comparison` games)
   - `362 KB × 3` CPU float32 MLPs (no GPU at play time; 186 s / 286 s per game on 1 core)
   - `43.6%` 430-line cap rate at 30 Hz (`98.0%` reach level 39; `81.1%` at 20 Hz)
2. **Motivation:** Classic NES Tetris under human-like limits (20/30 Hz tapping, 300 ms reaction, level-39 double killscreen, 430-line cap); contrasting our third route (online exact expectimax + small search-taught value networks) against BetaTetris (large-scale RL policy CNN / 3.5B tablebase) and StackRabbit (hand-engineered evaluation).
3. **Interactive Game Demo:** Play/pause, `1× / 2× / 4× / 8×` speed, instant jump buttons (`Lv 18`, `Lv 19`, `Lv 29`, `Lv 39`), live clear-mix / Tetris % / drought HUD, plus a link to play or watch live in Block Stack Arena.
4. **Method (`architecture.svg`):**
   - Complete input-limited reachability search (`reach.hpp` / `010`–`011`, 133× C++ speedup).
   - 3-ply NES expectimax (`commit` blind → `adjust` at frame 18, `deep2` from Lv 18, `deep3` from Lv 29).
   - Three line-banded value networks (`V18`, `V29`, `V39'`, 231 → 256 → 128 → 1 float32, 362 KB each).
   - TreeStrap search-taught value iteration and single-value-scale discipline (`029`–`036`).
5. **Results & Four Interactive Charts:**
   - **Figure 2 — Progression curve (`008 → 041`):** 30 Hz (`0.41M → 2.58M`) and 20 Hz (`1.49M → 1.93M`) milestones vs BetaTetris Normal/high.
   - **Figure 3 — Band-by-band comparison (`039` / `041`):** Points and Tetris share across `18`, `19–28`, `29–38`, `39+` for both 20 Hz and 30 Hz against BetaTetris.
   - **Figure 4 — Score distribution percentiles (`p1`–`p99`):** `v36` and `d3v18` vs BetaTetris Normal low/mid/high.
   - **Figure 5 — Diminishing returns & certification wall (`040–057`):** 18 consecutive closed experiments, why remaining levers sit around ~1% of score (below `±17k–30k` certification resolution), and why we stopped.
   - Complete benchmark summary table (`008` through `041`, plus `042–057` summary).
6. **What Didn't Work (Structured Negative-Results Cards):**
   - TreeStrap drift & sweep-6 collapse (`036` stage 2: `-214.9k` with every check passing).
   - Real-outcome variance (`042B`: 98% piece-sequence luck, needing ~47 games/prefix for SNR 1).
   - Deeper-search relabelling regression (`044`: `-1.38 pp`, training MSE fell 3× while move choices worsened).
   - Search & cache saturation (`040`, `045`, `046`, `054A`, `054B`).
   - Hand-authored bonuses & well repoint (`038`, `049`, `050`, `052`: deepest-well repoint hurt MSE by `3.84%`).
   - Offline-proxy trap & spatial-net dead-board floor (`056b`: `+5.45 pp` offline → `-1.90M` in play due to `+647k` HL-Gauss floor; `057`: neutral when clamped to `±5,700`).
   - Why we declined a clean-board tablebase (`058`) and ruled out frame-RNG exploitation.
7. **Format Audit, Limitations & Reproducibility:** Exact ruleset parity table from `039`, explicit note on the unsized RNG difference (`NES LFSR` vs `TetrisGYM v5`) and minor input-model differences favouring us, plus reproduction commands and BibTeX citation.

### Whitepaper Verification Gate
- Every number in `content.md`, `charts.js`, and `summary.json` is cross-checked against committed experiment notes/JSONs (independent read-only audit, zero unverified claims).
- Every demo game in `docs/static/data/games.json` replays hash-for-hash through `arena.mjs`.
- Served locally and checked visually in the browser (desktop + narrow viewport, all 4 charts and replay demo working with zero console errors).

---

## 4. Step 3: Repository Close-Out & Archival Hygiene (`fallgorithm`)

1. **Preserve unretained `041` record summaries out of gitignored `runs/`:**
   - Copy `runs/041eval/table_goal.json` into `experiments/041-30hz-deeper-search/table_goal.json` (and verify its numbers match `041/notes.md` and `PLAN.md`).
   - Generate `SHA256SUMS` at repo root covering all five final network `.bin` files (`036/stage2/value_sweep2.bin`, `036/stage3/value_sweep1.bin`, `032/value_sweep9.bin`, `030/value_sweep8.bin`, `031/value_sweep5.bin`).
2. **Write `REPRODUCE.md`** (matching `chess-model-public/REPRODUCE.md`): exact Python 3.12 / CMake / sibling `block-stack` (`4d46782`) setup, native library build, SHA-256 weight check, 28-game `v36`/`d3v18` parity checks, watching a recorded game, and running held-out / `comparison` evaluations.
3. **Update top-level documentation:**
   - **`README.md`:** Rewrite the top with a crisp **Final Summary** (records table, links to the whitepaper `docs/`, Block Stack Arena, `REPRODUCE.md`, and `experiments/REPLAN-2026-12.md`, plus quick commands to watch or verify `v36` and `d3v18`), keeping the legacy `000–011` reference below or neatly folded under historical setup.
   - **`PLAN.md`:** Add a dated top banner and §3 update marking the project **CLOSED (owner decision, 2026-12-11)** with final records and parked follow-ups pointing to `experiments/REPLAN-2026-12.md` and `PLAN-close.md`.
   - **`experiments/README.md`:** Complete the index table for `040` through `057` plus `REPLAN-2026-12` (currently stops at `039`).
4. **Final verification suite:**
   - Run both standing non-integration pytest commands from `PLAN.md` §2 (current engine + `BLOCK_STACK_ROOT=../block-stack-legacy-8ca4158`).
   - Run the 28-game `v36` and `d3v18` stored-game parity checks.
   - Confirm clean `git status` (never committing `GOAL.local.md` or `runs/`).

---

## 5. Step 4: Public Release & Hosting Prep (Owner Approval Gate)

Nothing below runs without explicit owner approval after Steps 1–3 are committed and verified locally:

1. **Push `block-stack-arena` (`main`)** so Coolify deploys the upgraded `v36`/`d3v18` bots and Live AI mode.
2. **Push `fallgorithm` (`main`)** (including `REPLAN-2026-12.md`, `PLAN-close.md`, `docs/`, updated `README.md`/`PLAN.md`, and `experiments/041-30hz-deeper-search/table_goal.json`).
3. **Publish the whitepaper (`docs/`), mirroring `chess-model-public`:**
   - **Option A (clean public mirror repo, like `chess-model-public` → `glance.harmonchew.dev`):** Create a clean public release repo containing the minimal inference/eval code, the 5 final `.bin` weights (1.8 MB total), `LICENSE`, `CITATION.cff`, `NOTICE.md`, `REPRODUCE.md`, `SHA256SUMS`, and `docs/` served via GitHub Pages (with a `CNAME` subdomain if desired), linked directly to Block Stack Arena.
   - **Option B (direct GitHub Pages from `fallgorithm/docs/`):** Enable GitHub Pages directly on `fallgorithm`'s `main:/docs` without maintaining a separate mirror repo.

---

## 6. Decisions to Confirm Before Executing

1. **Plan approval:** Does the scope and order above (Step 1A → 1B → 2 → 3 → 4) look right, or do you want anything added/cut before I commit `PLAN-close.md` and start Step 1A?
2. **Whitepaper publishing (for Step 4):** Prefer **Option A** (separate clean public repo like `chess-model-public` + custom subdomain) or **Option B** (GitHub Pages directly on `fallgorithm/docs/`)? And what live URL should the whitepaper link to for Block Stack Arena?
