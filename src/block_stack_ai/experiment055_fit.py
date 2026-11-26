"""Experiment 055 step 3.0: the five fits, the votes, the calibration and the gate
(experiments/055-v2-features-and-loss/predeclared.md sections 3-9).

    python -m block_stack_ai.experiment055 run --jobs 24        # the real run
    python -m block_stack_ai.experiment055_fit --smoke --jobs 4 # plumbing only, tiny fits

``main_run`` stops on any precondition failure (P1-P6) before a gate is read. The pure
arithmetic (HL-Gauss, the ranking KL, McNemar, the bootstrap, the gate) is at the top so
the tests and ``report.py`` can check it without data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch

from . import experiment020 as e20, experiment023 as e23, experiment033 as e33
from . import experiment034 as e34, experiment036 as e36, experiment037 as e37
from . import experiment042 as e42, experiment043 as e43, experiment044 as e44
from . import features_v2 as fv2, native, runner

OUT = runner.PROJECT_ROOT / "experiments" / "055-v2-features-and-loss"
RUNS = runner.PROJECT_ROOT / "runs" / "055"
UNIT = float(e36.TETRIS_18)
LEGACY_CTRL, V2_MSE, V2_HL, V2_RANK, LEGACY_SCRATCH = (
    "legacy_ctrl", "feat_v2_mse", "feat_v2_hlgauss", "feat_v2_rank", "legacy_scratch")
ARMS = (LEGACY_CTRL, V2_MSE, V2_HL, V2_RANK, LEGACY_SCRATCH)
GATE_ARM = V2_RANK
VOTE_ROUNDS = (3, 4, 5)
BANDS = (("0-129", 0, 130), ("130-229", 130, 230))

F2 = {"seed": 226, "lr": 1e-3, "batch": 4096, "epochs": 8, "threads": 8,
      "hidden": 256, "hidden2": 128}
CONTROL_THREADS = 2
HL = {"lo": -30.0, "hi": 15.0, "bins": 51, "sigma_ratio": 0.75}
RANK = {"tau": 0.20, "alpha": 2.0, "groups_per_step": 64}
BOOTSTRAP = {"resamples": 10_000, "seed": 55, "chunk": 1000}
GATE = {"pooled_points": 2, "p_max": 1e-6, "bias_share": 0.5, "gap_min": -3.0}
FIT_ROWS = 1_492_687
P4_WANT = {"pooled": 4901, "rounds": {"3": 1636, "4": 1662, "5": 1603}}
STEP0A_DIFFERS = {"3": 197, "4": 185, "5": 217}
BOUNDARY = 229  # B[L] for L >= 230 is B[229]

# section 1: path -> sha256 (a trailing "..." in the spec is a prefix)
INPUTS: dict[str, str] = {
    "runs/036-data/stage2/targets3.npz":
        "929b37dfaa24dcbd4475c66a303556a79079a1524b766dcf7d3dd907cca175c9",
    "experiments/044-deep-targets/deep-targets-1494152.npz":
        "ce02ffe0cb0e0504d6b11ac3274b44744dbd1c6352a3f37bcdeae5b82a8cbbd5",
    "runs/036-data/stage2/round0.npz": "f9a31815",
    "runs/036-data/stage2/round1.npz": "8f037948",
    "runs/036-data/stage2/round2.npz": "1ea2b739",
    "runs/036-data/stage2/round3.npz":
        "344a8d0903e3087711bab31396f8898891ee4d33075eca97ae335744f9872820",
    "runs/036-data/stage2/round4.npz":
        "ae66240d1a018a9db507394a137f7416e9b4499d0f8cc8f9a63c8349c86e3d81",
    "runs/036-data/stage2/round5.npz":
        "7573866ff2067d4c95393d48a91fd110a7591e28468e66dccd81b5fd2d1cd73b",
    "experiments/044-deep-targets/step0a.json":
        "7f897ab53da6b10b1e09756a447d612e93640d0477b94953e3197aae9992551e",
    "experiments/044-deep-targets/step0b-1494152.json":
        "0edfeca90ec0e78cee0cfd0b6c921576d67bd40431eaa64b96952002efaf90b0",
    "experiments/044-deep-targets/step0b-1494152-control.bin":
        "315e358fd0b320865547929605075fc274e19304d451e8a062ccdbfa44bd89c4",
    "experiments/023-self-taught-value/config.json":
        "8e111aa563a0fa67ccf5c0ae73cda20f27b8ac7d53a253a6545ec242eb0b23f8",
    ".build/native/libfallgorithm_native.so":
        "67d501e301028a890c83891f1c00f973847f7f999204cf21deb3acd1d1ff7927",
    "experiments/032-v18-search-taught/value_sweep9.bin":
        "33fc13e7ce19e9e7c0a666fff7fb2571f2df0d540d2a951b900cdb62f9ca36ef",
    "experiments/036-20hz-full-reteach/stage2/value_sweep1.bin":
        "74790606cf9648c639af01a63c400a4a4d9719a5c67740ade0ea2f40cdf2edd1",
    "experiments/036-20hz-full-reteach/stage2/value_sweep2.bin":
        "ee9162c2de132cf7574e4181270ae7f49c9e00ea1bfa01eaa4402b27d409d580",
    "experiments/036-20hz-full-reteach/stage2/value_sweep3.bin":
        "942cde29ca9fe281c2b6e6a6d133971807dfad61c987b33aefe969757006fc2b",
    "experiments/036-20hz-full-reteach/stage2/value_sweep4.bin":
        "7f7310ecb4b5082d8f4072999289b48e6180e2f392306ea88772b0394a35da78",
    "experiments/036-20hz-full-reteach/stage2/value_sweep5.bin":
        "5da7ab4775a38abc8818275a50902b137c44a66bd0062ff74dfc80030fe4e13b",
}


class PreconditionError(RuntimeError):
    """A precondition (P1-P6) failed: the gate is not evaluated."""


# ================================================================ pure arithmetic

def hl_edges() -> torch.Tensor:
    return torch.linspace(HL["lo"], HL["hi"], HL["bins"] + 1, dtype=torch.float64)


def hl_centres() -> torch.Tensor:
    e = hl_edges()
    return (e[:-1] + e[1:]) / 2


def hl_probs(y: torch.Tensor) -> torch.Tensor:
    """HL-Gauss target probabilities ``(n, 51)``: ``y`` clipped to the support, normal CDF
    differences over the bin edges (sigma = 0.75 bin widths), renormalised to sum 1."""
    edges = hl_edges()
    width = (HL["hi"] - HL["lo"]) / HL["bins"]
    sigma = HL["sigma_ratio"] * width
    y = y.double().clamp(HL["lo"], HL["hi"])
    cdf = 0.5 * (1 + torch.erf((edges[None, :] - y[:, None]) / (sigma * math.sqrt(2))))
    p = cdf[:, 1:] - cdf[:, :-1]
    return p / p.sum(dim=1, keepdim=True)


def hl_readout(logits: torch.Tensor) -> torch.Tensor:
    """The value: sum_k softmax(logits)_k * centre_k."""
    return torch.softmax(logits.float(), dim=-1) @ hl_centres().float()


def hl_loss(logits: torch.Tensor, probs: torch.Tensor) -> torch.Tensor:
    """Cross-entropy of the logits against the target probabilities, mean over rows."""
    return -(probs.float() * torch.log_softmax(logits.float(), dim=-1)).sum(dim=-1).mean()


def ranking_kl(student: torch.Tensor, teacher: torch.Tensor, mask: torch.Tensor,
               tau: float = RANK["tau"]) -> torch.Tensor:
    """mean over groups of KL(softmax(teacher / tau) || softmax(student / tau)), the
    softmax over the unmasked entries of each row of ``(groups, roots)`` scores."""
    big = -1e9  # finite, so a masked entry adds 0 * finite and no NaN gradient
    log_t = torch.log_softmax((teacher / tau).masked_fill(~mask, big), dim=1)
    log_s = torch.log_softmax((student / tau).masked_fill(~mask, big), dim=1)
    terms = torch.where(mask, log_t.exp() * (log_t - log_s), torch.zeros_like(log_t))
    return terms.sum(dim=1).mean()


def mcnemar_exact(b: int, c: int) -> float:
    return e43.mcnemar_exact(b, c)


def bootstrap_interval(control: np.ndarray, arm: np.ndarray, rng: np.random.Generator,
                       resamples: int = BOOTSTRAP["resamples"],
                       chunk: int = BOOTSTRAP["chunk"]) -> list[float]:
    """95% percentile interval, in percentage points, of mean(arm) - mean(control) over
    ``resamples`` resamples of the votes with replacement (both resampled together). Each
    chunk of ``chunk`` resamples is one ``rng.integers(0, n, (size, n))`` draw."""
    diff = np.asarray(arm, np.int8) - np.asarray(control, np.int8)
    n = len(diff)
    if n == 0:
        return [float("nan"), float("nan")]
    means = np.empty(resamples)
    for start in range(0, resamples, chunk):
        size = min(chunk, resamples - start)
        means[start:start + size] = 100 * diff[rng.integers(0, n, (size, n))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return [float(low), float(high)]


def paired(control: np.ndarray, arm: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    control, arm = np.asarray(control, bool), np.asarray(arm, bool)
    votes = len(control)
    only_arm = int(np.count_nonzero(arm & ~control))
    only_control = int(np.count_nonzero(control & ~arm))
    c, t = int(control.sum()), int(arm.sum())
    return {"votes": votes, "control_matching": c, "arm_matching": t,
            "control_agreement": c / votes if votes else None,
            "arm_agreement": t / votes if votes else None,
            "arm_only": only_arm, "control_only": only_control,
            "gain_matches": t - c, "gain_points": 100 * (t - c) / votes if votes else None,
            "mcnemar_exact_p": mcnemar_exact(only_arm, only_control),
            "bootstrap_95_points": bootstrap_interval(control, arm, rng)}


def compare(control: np.ndarray, arm: np.ndarray, rounds: np.ndarray,
            parent_lines: np.ndarray) -> dict[str, Any]:
    """An arm against the control on the same votes: pooled, rounds 3-5, then the line
    bands, from ONE ``default_rng(55)`` drawn in exactly that order."""
    rng = np.random.default_rng(BOOTSTRAP["seed"])
    out: dict[str, Any] = {"pooled": paired(control, arm, rng), "by_round": {}, "by_band": {}}
    for r in VOTE_ROUNDS:
        keep = rounds == r
        out["by_round"][str(r)] = paired(control[keep], arm[keep], rng)
    for name, lo, hi in BANDS:
        keep = (parent_lines >= lo) & (parent_lines < hi)
        out["by_band"][name] = paired(control[keep], arm[keep], rng)
    return out


def gate_evaluate(stats: dict[str, Any], bias_arm: float, bias_control: float, gap_arm: float
                  ) -> dict[str, Any]:
    """Section 9. Gate 1: pooled gain at least 2 points (exact integers: 100 * (t - c)
    >= 2 * votes), exact McNemar p < 1e-6, a positive gain (more matches) in each of
    rounds 3-5. Gate 2: |bias| at most half the control's, garbage gap >= -3.000.
    Gate 3: a positive gain in both bands."""
    pooled = stats["pooled"]
    margin = e44.margin_met(pooled["control_matching"], pooled["arm_matching"],
                            pooled["votes"], GATE["pooled_points"])
    p_ok = pooled["mcnemar_exact_p"] < GATE["p_max"]
    rounds_ok = {k: v["gain_matches"] > 0 for k, v in stats["by_round"].items()}
    g1 = margin and p_ok and len(rounds_ok) == len(VOTE_ROUNDS) and all(rounds_ok.values())
    bias_ok = abs(bias_arm) <= GATE["bias_share"] * abs(bias_control)
    gap_ok = gap_arm >= GATE["gap_min"]
    bands_ok = {k: v["gain_matches"] > 0 for k, v in stats["by_band"].items()}
    g3 = len(bands_ok) == len(BANDS) and all(bands_ok.values())
    g2 = bias_ok and gap_ok
    return {"gate1_agreement": {"passed": bool(g1), "pooled_gain_at_least_2_points": bool(margin),
                                "mcnemar_below_1e-6": bool(p_ok),
                                "each_round_positive": rounds_ok},
            "gate2_calibration": {"passed": bool(g2), "risk_bias_within_half": bool(bias_ok),
                                  "garbage_gap_at_least_minus_3": bool(gap_ok)},
            "gate3_bands": {"passed": bool(g3), "each_band_positive": bands_ok},
            "passed": bool(g1 and g2 and g3), "verdict": "pass" if g1 and g2 and g3 else "fail"}


def baseline_table(goal: np.ndarray, lines: np.ndarray) -> np.ndarray:
    """``B[L]`` (L = 0..229): the mean stored target over the rows with ``lines == L``."""
    lines = np.asarray(lines).astype(np.int64)
    if lines.max() > BOUNDARY or lines.min() < 0:
        raise ValueError("a fitting row at or above 230 lines (or below 0)")
    sums = np.bincount(lines, np.asarray(goal, np.float64), BOUNDARY + 1)
    counts = np.bincount(lines, minlength=BOUNDARY + 1)
    if (counts == 0).any():
        raise ValueError("a line count below 230 has no fitting row")
    return sums / counts


def baseline_at(table: np.ndarray, lines: np.ndarray) -> np.ndarray:
    return table[np.minimum(np.asarray(lines).astype(np.int64), BOUNDARY)]


def garbage_gap_values(values: np.ndarray, d: dict[str, np.ndarray]) -> float:
    """``experiment037.garbage_gap``'s definition from precomputed values."""
    holes, gaps = d["features"][:, 0], []
    for s in range(0, 130, 10):
        step = (d["lines"] >= s) & (d["lines"] < s + 10)
        bad, clean = step & (holes >= 10), step & (holes == 0)
        if bad.any() and clean.any():
            gaps.append(values[bad].mean() - values[clean].mean())
    return round(float(np.mean(gaps)), 3)


def risk_bias_values(values: np.ndarray, d: dict[str, np.ndarray]) -> dict[str, Any]:
    """``experiment037.evaluate("V18", ...)``'s risk bias from precomputed values."""
    error = values - (d["final"] - d["score"]) / UNIT
    holes = d["features"][:, 0]
    risky, safe = holes >= 10, holes == 0
    return {"boards": int(len(error)), "risky_boards": int(risky.sum()),
            "safe_boards": int(safe.sum()),
            "mean_error_risky": round(float(error[risky].mean()), 3),
            "mean_error_safe": round(float(error[safe].mean()), 3),
            "risk_bias": round(float(error[risky].mean() - error[safe].mean()), 3),
            "rms": round(float(np.sqrt((error ** 2).mean())), 3)}


# ================================================================ V2 network and fit

class V2Net(torch.nn.Module):
    """336 -> 256 -> 128 -> out (1, or 51 HL-Gauss logits), inputs standardised by the
    fitting rows' mean and standard deviation (buffers)."""

    def __init__(self, mean: torch.Tensor, std: torch.Tensor, out: int):
        super().__init__()
        self.register_buffer("mean", mean)
        self.register_buffer("std", std)
        self.layers = torch.nn.Sequential(
            torch.nn.Linear(fv2.DIM, F2["hidden"]), torch.nn.ReLU(),
            torch.nn.Linear(F2["hidden"], F2["hidden2"]), torch.nn.ReLU(),
            torch.nn.Linear(F2["hidden2"], out))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers((x - self.mean) / self.std)

    def delta(self, x: torch.Tensor) -> torch.Tensor:
        out = self(x)
        return out.squeeze(1) if out.shape[1] == 1 else hl_readout(out)


def standardisation(X: np.ndarray) -> tuple[torch.Tensor, torch.Tensor]:
    """Per-input mean and population standard deviation over all rows (float64
    accumulation); a standard deviation below 1e-6 becomes 1."""
    n = len(X)
    s1, s2 = np.zeros(X.shape[1]), np.zeros(X.shape[1])
    for a in range(0, n, 200_000):
        c = X[a:a + 200_000].astype(np.float64)
        s1 += c.sum(0)
        s2 += (c * c).sum(0)
    mean = s1 / n
    std = np.sqrt(np.maximum(s2 / n - mean ** 2, 0.0))
    std = np.where(std < 1e-6, 1.0, std)
    return torch.tensor(mean, dtype=torch.float32), torch.tensor(std, dtype=torch.float32)


def predict_delta(model: V2Net, X: np.ndarray, batch: int = 65_536) -> np.ndarray:
    model.eval()
    with torch.no_grad():
        return np.concatenate([model.delta(torch.from_numpy(X[a:a + batch])).numpy()
                               for a in range(0, len(X), batch)]) if len(X) else np.zeros(0)


class Siblings:
    """The usable (two or more roots) sibling groups, flattened, with their V2 features."""

    def __init__(self, path: Path):
        d = np.load(path)
        n_roots = d["n_roots"]
        usable = n_roots >= 2
        offsets = d["offsets"]
        keep = np.concatenate([np.arange(offsets[i], offsets[i + 1])
                               for i in np.flatnonzero(usable)]) if usable.any() else \
            np.zeros(0, np.int64)
        counts = n_roots[usable]
        self.groups = int(usable.sum())
        self.decisions = int(len(n_roots))
        self.roots = int(counts.sum())
        self.offsets = np.concatenate([[0], np.cumsum(counts)])
        self.max_roots = int(counts.max()) if len(counts) else 0
        rep = lambda a: np.repeat(a[usable], counts)  # noqa: E731
        child = d["child"][keep].astype(np.uint32)
        lines = d["lines_after"][keep].astype(np.int64)
        drought, piece = rep(d["drought"]), rep(d["piece"])
        self.reward = d["reward"][keep]
        self.q = d["q"][keep]
        self.lines = lines
        tick = time.monotonic()
        self.X = fv2.features(child, lines, drought, piece)
        self.feature_seconds = time.monotonic() - tick
        pad = self.offsets[:-1, None] + np.arange(self.max_roots)[None, :]
        self.pad = np.where(pad < self.offsets[1:, None], pad, -1).astype(np.int64)
        self.child_columns, self.drought, self.piece = child, drought, piece


def fit_v2(arm: str, X: torch.Tensor, resid: torch.Tensor, B: np.ndarray, mean: torch.Tensor,
           std: torch.Tensor, sibs: Siblings | None, steps: int | None = None,
           threads: int = F2["threads"]) -> tuple[V2Net, list[dict[str, Any]]]:
    """F2: torch seed 226 immediately before the model, default init, Adam with a one-cycle
    schedule at peak 1e-3, batches of 4,096 rows by ``torch.randint``, 8 epochs, the final
    weights. ``feat_v2_rank`` adds 64 sibling groups a step (also by ``torch.randint``)."""
    torch.set_num_threads(threads)
    out = 1 if arm == V2_MSE else HL["bins"]
    torch.manual_seed(F2["seed"])
    model = V2Net(mean, std, out)
    n = len(X)
    steps = steps or F2["epochs"] * n // F2["batch"]
    opt = torch.optim.Adam(model.parameters(), lr=F2["lr"])
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, F2["lr"], total_steps=steps)
    if arm == V2_RANK:
        assert sibs is not None and sibs.groups > 0
        sib_x = torch.from_numpy(sibs.X)
        pad = torch.from_numpy(sibs.pad)
        sib_q = torch.from_numpy(sibs.q.astype(np.float32))
        sib_r = torch.from_numpy(sibs.reward.astype(np.float32))
        sib_b = torch.from_numpy(baseline_at(B, sibs.lines).astype(np.float32))
    log, tick = [], time.time()
    model.train()
    every = max(1, steps // 8)
    for step in range(steps):
        idx = torch.randint(n, (F2["batch"],))
        xb, yb = X[idx], resid[idx]
        if arm == V2_RANK:
            g = torch.randint(sibs.groups, (RANK["groups_per_step"],))
            at = pad[g]
            mask = at >= 0
            flat = at[mask]
            out_all = model(torch.cat([xb, sib_x[flat]]))
            value_out, sib_out = out_all[:len(xb)], out_all[len(xb):]
        else:
            value_out = model(xb)
        if arm == V2_MSE:
            loss_value = torch.nn.functional.mse_loss(value_out.squeeze(1), yb)
        else:
            loss_value = hl_loss(value_out, hl_probs(yb))
        loss = loss_value
        loss_rank = None
        if arm == V2_RANK:
            delta = hl_readout(sib_out)
            score = torch.zeros(mask.shape)
            score[mask] = sib_r[flat] + sib_b[flat] + delta
            teacher = torch.zeros(mask.shape)
            teacher[mask] = sib_q[flat]
            loss_rank = ranking_kl(score, teacher, mask)
            loss = loss_value + RANK["alpha"] * loss_rank
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        sched.step()
        if (step + 1) % every == 0 or step + 1 == steps:
            log.append({"step": step + 1, "loss": round(loss.item(), 5),
                        "value_loss": round(loss_value.item(), 5),
                        "rank_loss": None if loss_rank is None else round(loss_rank.item(), 5),
                        "seconds": round(time.time() - tick, 1)})
            print(arm, log[-1], file=sys.stderr, flush=True)
    model.eval()
    return model, log


def fit_legacy_scratch(boards: dict[str, np.ndarray], goal: np.ndarray, steps: int | None,
                       threads: int) -> tuple[e20.ValueNet, list[dict[str, Any]]]:
    """F2 on the legacy 231 inputs, absolute target, MSE. The normalisation is 020's
    from-scratch rule (a 200,000-row sample; cells and one-hots are not normalised),
    drawn with its own generator seeded 226 so that the global seed is set immediately
    before the model; default init (no output-bias fill)."""
    torch.set_num_threads(threads)
    cap = e33._config()["line_cap"]
    if steps is not None:  # smoke only: the first steps * 4,096 rows, one epoch
        keep = np.arange(steps * F2["batch"])
        boards, goal = e33._split(boards, keep), goal[keep]
    train = e23._tensors(boards, goal, "cpu")
    n = len(train["lines"])
    gen = torch.Generator().manual_seed(F2["seed"])
    sample = e20._batch_inputs(train, torch.randint(n, (200_000,), generator=gen), cap)
    mean, std = sample.mean(0), sample.std(0)
    binary = torch.ones(e20.INPUTS, dtype=torch.bool)
    at = e20.CELLS + native.BOARD_FEATURES
    binary[e20.CELLS:at] = False
    binary[at + 4:at + 6] = False
    mean = torch.where(binary, torch.zeros_like(mean), mean)
    std = torch.where(binary | (std < 1e-6), torch.ones_like(std), std)
    torch.manual_seed(F2["seed"])
    model = e20.ValueNet(F2["hidden"], F2["hidden2"], mean, std)
    settings = {"batch": F2["batch"], "lr": F2["lr"],
                "epochs": F2["epochs"] if steps is None else 1}
    log = e23._fit(model, train, settings, cap)
    return model, log


# ================================================================ native and Python one-piece paths

TAP = e36.TAP_INTERVAL


def _common() -> dict[str, Any]:
    cfg = e33._config()
    return {"line_cap": cfg["line_cap"], "start_level": cfg["start_level"]}


def next_drought(drought: np.ndarray, piece: np.ndarray) -> np.ndarray:
    """native/search.hpp ``next_drought``: 0 after an I (piece 0), else drought + 1."""
    return np.where(piece == 0, 0, drought + 1)


def enumerate_children(parents: np.ndarray, pieces: np.ndarray, droughts: np.ndarray
                       ) -> dict[str, np.ndarray]:
    """Every reachable placement of ``pieces[i]`` on ``parents[i]`` (dump-layout rows;
    native reach at the parent's level, ``Flight()`` spawn, tap interval 3, in the
    native order), settled: the child's visible columns, lines after, clear reward in
    points, drought (``droughts[i]``) and last (the piece). ``offsets`` delimit decisions."""
    w = native.WIDTH
    start_level = e33._config()["start_level"]
    cols, lines, reward, counts = [], [], [], []
    for row, piece in zip(parents, pieces):
        before = int(row[w])
        level = native.level_for_lines(before, start_level)
        period, rows = native.gravity(level, native.DOUBLE_KILLSCREEN)
        columns = tuple(int(c) << 2 for c in row[:w])
        found = native.reachable(columns, native.PIECES[int(piece)], native.Flight(),
                                 period=period, rows=rows, interval=TAP)
        counts.append(len(found))
        for orientation, x, y, _ in found:
            board, cleared = native.settle(columns, native.PIECES[int(piece)], orientation, x, y)
            cols.append([c >> 2 for c in board])
            lines.append(before + cleared)
            reward.append(native.clear_reward(cleared, before + cleared, start_level))
    counts = np.array(counts, np.int64)
    offsets = np.concatenate([[0], np.cumsum(counts)])
    return {"columns": np.array(cols, np.uint32).reshape(-1, w),
            "lines": np.array(lines, np.int64), "reward": np.array(reward, np.float64),
            "drought": np.repeat(np.asarray(droughts, np.int64), counts),
            "last": np.repeat(np.asarray(pieces, np.int64), counts), "offsets": offsets}


def first_max(offsets: np.ndarray, score: np.ndarray) -> np.ndarray:
    """Per decision the index (into ``score``) of the first maximum, -1 with no root."""
    out = np.full(len(offsets) - 1, -1, np.int64)
    for i in range(len(out)):
        a, b = offsets[i], offsets[i + 1]
        if b > a:
            out[i] = a + int(np.argmax(score[a:b]))
    return out


def legacy_scores(net: bytes, e: dict[str, np.ndarray]) -> np.ndarray:
    """Points: clear reward + the legacy network's value (native), as native's backup."""
    rows = np.zeros((len(e["lines"]), native.DUMP_STRIDE), np.int32)
    rows[:, :native.WIDTH] = e["columns"]
    rows[:, native.WIDTH] = e["lines"]
    rows[:, native.WIDTH + 2] = e["drought"]
    rows[:, native.WIDTH + 3] = e["last"]
    values = np.array(native.net_values(net, rows.tobytes(), **_common()))
    return e["reward"] + values


def v2_scores(model: V2Net, B: np.ndarray, e: dict[str, np.ndarray], X: np.ndarray | None = None
              ) -> np.ndarray:
    """Tetrises: clear reward + V = B[lines] + the network's delta (float32 torch)."""
    if X is None:
        X = fv2.features(e["columns"], e["lines"], e["drought"], e["last"])
    value = baseline_at(B, e["lines"]) + predict_delta(model, X).astype(np.float64)
    return e["reward"] / UNIT + value


def chosen_boards(e: dict[str, np.ndarray], pick: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The picked child's columns and lines per decision (lines -1: no placement)."""
    cols = np.zeros((len(pick), native.WIDTH), np.uint32)
    lines = np.full(len(pick), -1, np.int64)
    ok = pick >= 0
    cols[ok] = e["columns"][pick[ok]]
    lines[ok] = e["lines"][pick[ok]]
    return cols, lines


def board_match(cols: np.ndarray, lines: np.ndarray, want_cols: np.ndarray,
                want_lines: np.ndarray) -> np.ndarray:
    return (lines >= 0) & (lines == want_lines) & (cols == want_cols).all(axis=1)


# ================================================================ inputs and preconditions

def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def check_inputs() -> dict[str, Any]:
    """P1: every pinned sha (a short value is a prefix, as the spec lists the rounds)."""
    found, bad = {}, []
    for rel, want in INPUTS.items():
        path = runner.PROJECT_ROOT / rel
        got = _sha(path)
        found[rel] = got
        if not got.startswith(want):
            bad.append(f"{rel}: {got} is not {want}")
    if bad:
        raise PreconditionError("P1: " + "; ".join(bad))
    return {"all_match": True, "sha256": found}


def load_fitting_data() -> dict[str, Any]:
    """P2: ``join_targets`` on every row and the npz round of every played row against
    ``played_origin``."""
    rec = e23._load_npz(e44.OUT / "deep-targets-1494152.npz")
    parts, built, cache = e44._training_set()
    below = [p["lines"] < e36.MID_FROM for p in parts]
    origin, _ = e44.played_origin(below)
    played = np.flatnonzero(built["kind"] == 0)
    if not np.array_equal(played, np.arange(len(played))) or len(played) != len(origin):
        raise PreconditionError("P2: the cache's played rows are not its first rows")
    rows, goal, _ = e44.join_targets(built["goal"], built["kind"], rec)
    if len(rows) != FIT_ROWS:
        raise PreconditionError(f"P2: {len(rows):,} joined rows, not {FIT_ROWS:,}")
    kind = np.asarray(rec["kind"])
    if not np.array_equal(np.sort(rows), np.flatnonzero(built["kind"] < 2)):
        raise PreconditionError("P2: the rows are not every kind 0 and 1 row of the cache")
    is_played = kind == 0
    if not np.array_equal(np.asarray(rec["round"])[is_played], origin[rows[is_played]]):
        raise PreconditionError("P2: a played row's npz round is not played_origin's")
    boards = e33._split({k: built[k] for k in e23.KEYS}, rows)
    del parts
    return {"boards": boards, "goal": goal, "rows": rows, "cache": cache,
            "kind": kind, "round": np.asarray(rec["round"]),
            "check": {"join_targets": "passed", "rows": int(len(rows)),
                      "played": int(is_played.sum()), "children": int((~is_played).sum()),
                      "played_round_equals_played_origin": True}}


# ---------------------------------------------------------------- votes (P3)

def _deep_cache_key(index: int, arm: dict[str, Any]) -> str:
    return json.dumps({"round": _sha(e36._round_path(e44.STAGE, index)),
                       "net": _sha(e36._path(e43.round_player(index))),
                       "native": _sha(Path(native.library_path())), "arm": arm,
                       "boards": e44.BOARDS, "seed": e44.SAMPLE_SEED}, sort_keys=True)


def round_votes(index: int, arm: dict[str, Any], jobs: int, cache: Path | None) -> dict[str, Any]:
    """``experiment044.round_votes`` with the d3_18 choices cached to ``cache`` (an npz
    with its key). The cache is re-verified on every use: its key must match, its parent
    rows must equal the freshly rebuilt ones, and step0a.json's first-1,000 differing
    counts and first differing rows must be reproduced from the cached choices."""
    d = e23._load_npz(e36._round_path(e44.STAGE, index))
    parent, child, _ = e43.search_pairs(d)
    ok = e43.validate_pairs(d, parent, child)
    order = e44.sample_votes(ok, e44.BOARDS)
    parent_rows = e23._rows(e33._split(d, parent[order]))
    child_rows = e23._rows(e33._split(d, child[order]))
    w = native.WIDTH
    key = _deep_cache_key(index, arm)
    deep_cols = deep_lines = None
    from_cache = False
    if cache is not None and cache.is_file():
        with np.load(cache) as z:
            name = f"r{index}"
            if f"{name}_key" in z.files and str(z[f"{name}_key"]) == key and np.array_equal(
                    z[f"{name}_parent"], parent[order]):
                deep_cols, deep_lines = z[f"{name}_cols"], z[f"{name}_lines"]
                from_cache = True
    clock = time.monotonic()
    if deep_cols is None:
        net = e36._path(e43.round_player(index)).read_bytes()

        def deep_board(pair: tuple[np.ndarray, np.ndarray]) -> tuple[np.ndarray, int]:
            p, c = pair
            piece = native.PIECES[int(c[w + 3])]
            choice = e44._commit(net, p, piece, int(c[w + 2]), arm)
            if choice is None:
                return np.zeros(w, np.uint32), -1
            board, cleared = native.settle(tuple(int(x) << 2 for x in p[:w]), piece, *choice)
            return np.array([x >> 2 for x in board], np.uint32), int(p[w]) + cleared

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            found = list(pool.map(deep_board, zip(parent_rows, child_rows)))
        deep_cols = np.stack([f[0] for f in found])
        deep_lines = np.array([f[1] for f in found], np.int64)
    seconds = time.monotonic() - clock
    stored_cols = child_rows[:, :w].astype(np.uint32)
    stored_lines = child_rows[:, w].astype(np.int64)
    differs = ~board_match(deep_cols, deep_lines, stored_cols, stored_lines)
    differs |= deep_lines < 0
    record = e36._load(e44.OUT / "step0a.json")["rounds"][str(index)]
    want = record["arms"][e44.TEACHER]["disagreement_with_stored"]["count"]
    got = int(differs[:e44.DEEP_BOARDS].sum())
    first = [int(parent[order][i]) for i in range(min(e44.DEEP_BOARDS, len(order)))
             if differs[i]][:50]
    if got != want or first != record["first_differing_parent_rows"][e44.TEACHER]:
        raise PreconditionError(f"P3: round {index}: d3_18 differs from stored on {got} of "
                                f"the first {e44.DEEP_BOARDS} boards, step0a.json has {want}")
    no_choice = int((deep_lines < 0).sum())
    if cache is not None and not from_cache:
        existing = {}
        if cache.is_file():
            with np.load(cache) as z:
                existing = {k: z[k] for k in z.files}
        name = f"r{index}"
        existing |= {f"{name}_key": np.array(key), f"{name}_parent": parent[order],
                     f"{name}_cols": deep_cols, f"{name}_lines": deep_lines,
                     f"{name}_selfcheck": np.array(json.dumps(
                         {"first": e44.DEEP_BOARDS, "d3_18_differs": got, "step0a": want}))}
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_name(cache.stem + ".partial.npz")
        np.savez(tmp, **existing)
        tmp.replace(cache)
    return {"parent_rows": parent_rows, "child_rows": child_rows, "parent_cache": parent[order],
            "deep_cols": deep_cols, "deep_lines": deep_lines, "stored_cols": stored_cols,
            "stored_lines": stored_lines, "votes_in_round": int(ok.sum()), "boards": len(order),
            "no_d3_18_choice": no_choice, "from_cache": from_cache, "d3_18_seconds": round(seconds, 1),
            "d3_18_differs_from_stored": int(differs.sum()),
            "self_check": {"boards": e44.DEEP_BOARDS, "d3_18_differs": got, "step0a": want,
                           "expected_in_spec": STEP0A_DIFFERS[str(index)], "passed": True}}


def all_votes(jobs: int, cache: Path | None) -> dict[str, Any]:
    arm = e44.arms()[e44.TEACHER]
    step0b = e36._load(e44.OUT / "step0b-1494152.json")
    per = {}
    for index in VOTE_ROUNDS:
        per[index] = round_votes(index, arm, jobs, cache)
        if per[index]["self_check"]["d3_18_differs"] != STEP0A_DIFFERS[str(index)]:
            raise PreconditionError(f"P3: round {index} self-check differs from the spec's "
                                    f"{STEP0A_DIFFERS[str(index)]}")
        want = step0b["rounds"][str(index)]["d3_18_differs_from_stored"]
        if per[index]["no_d3_18_choice"] != 0 or per[index]["d3_18_differs_from_stored"] != want:
            raise PreconditionError(
                f"P3: round {index}: no_d3_18_choice {per[index]['no_d3_18_choice']} (want 0), "
                f"d3_18 differs from stored on {per[index]['d3_18_differs_from_stored']} of "
                f"{per[index]['boards']} votes, step0b-1494152.json has {want}")
        print(f"round {index}: votes ready ({'cache' if per[index]['from_cache'] else 'computed'}, "
              f"d3_18 {per[index]['d3_18_seconds']} s)", flush=True)
    cat = lambda k: np.concatenate([per[i][k] for i in VOTE_ROUNDS])  # noqa: E731
    out = {k: cat(k) for k in ("parent_rows", "child_rows", "parent_cache", "deep_cols",
                               "deep_lines", "stored_cols", "stored_lines")}
    out["round"] = np.concatenate([np.full(len(per[i]["parent_rows"]), i, np.int8)
                                   for i in VOTE_ROUNDS])
    out["per_round"] = {str(i): {k: v for k, v in per[i].items() if not isinstance(v, np.ndarray)}
                        for i in VOTE_ROUNDS}
    return out


# ---------------------------------------------------------------- one arm on the votes

def native_choices_hits(weights: Path, votes: dict[str, Any]) -> dict[str, np.ndarray]:
    """044's official legacy path: ``experiment042.one_piece_choices`` and ``vote_hits``,
    per round (the native call is on each round's parent rows)."""
    w = native.WIDTH
    cols, lines, primary, secondary = [], [], [], []
    for r in VOTE_ROUNDS:
        keep = votes["round"] == r
        rows = {"parent_rows": votes["parent_rows"][keep], "child_rows": votes["child_rows"][keep],
                "deep": [(tuple(int(x) for x in c), int(l)) if l >= 0 else None
                         for c, l in zip(votes["deep_cols"][keep], votes["deep_lines"][keep])],
                "stored": [(tuple(int(x) for x in c), int(l))
                           for c, l in zip(votes["stored_cols"][keep],
                                           votes["stored_lines"][keep])]}
        choices = e42.one_piece_choices(weights, rows["parent_rows"])
        p, s = e44.vote_hits(choices, rows)
        pieces = rows["child_rows"][:, w + 3].astype(int)
        pick = choices[np.arange(len(pieces)), pieces]
        cols.append(pick[:, :w].astype(np.uint32))
        lines.append(pick[:, w].astype(np.int64))
        primary.append(p)
        secondary.append(s)
    return {"cols": np.concatenate(cols), "lines": np.concatenate(lines),
            "primary": np.concatenate(primary), "secondary": np.concatenate(secondary)}


def hits_from_python(votes: dict[str, Any], e: dict[str, np.ndarray], score: np.ndarray
                     ) -> dict[str, np.ndarray]:
    pick = first_max(e["offsets"], score)
    cols, lines = chosen_boards(e, pick)
    return {"cols": cols, "lines": lines,
            "primary": board_match(cols, lines, votes["deep_cols"], votes["deep_lines"]),
            "secondary": board_match(cols, lines, votes["stored_cols"], votes["stored_lines"])}


def p4_record(hits: dict[str, np.ndarray], votes: dict[str, Any]) -> dict[str, Any]:
    per = {str(r): int(hits["primary"][votes["round"] == r].sum()) for r in VOTE_ROUNDS}
    pooled = int(hits["primary"].sum())
    return {"pooled": pooled, "rounds": per, "want": P4_WANT, "votes": int(len(hits["primary"])),
            "passed": pooled == P4_WANT["pooled"] and per == P4_WANT["rounds"]}


# ---------------------------------------------------------------- calibration and guard

def calibration_boards() -> dict[str, np.ndarray]:
    return e37.garbage_boards()


def legacy_values(net: bytes, d: dict[str, np.ndarray]) -> np.ndarray:
    """Tetrises, native."""
    return np.array(native.net_values(net, e23._rows(d).tobytes(), **_common())) / UNIT


def calibrate(values: np.ndarray, d: dict[str, np.ndarray]) -> dict[str, Any]:
    return risk_bias_values(values, d) | {"garbage_gap": garbage_gap_values(values, d)}


def guard_choices(model_scores, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The Python one-piece choice of every (board, piece) pair of ``rows``: the picked
    child's columns and lines, ``(n, 7, ...)``, lines -1 where the piece has no placement.
    The child drought is ``next_drought`` of the board's (native backup's convention)."""
    w = native.WIDTH
    n = len(rows)
    parents = np.repeat(rows, 7, axis=0)
    pieces = np.tile(np.arange(7), n)
    droughts = next_drought(parents[:, w + 2].astype(np.int64), pieces)
    e = enumerate_children(parents, pieces, droughts)
    pick = first_max(e["offsets"], model_scores(e))
    cols, lines = chosen_boards(e, pick)
    return cols.reshape(n, 7, w), lines.reshape(n, 7)


def guard_agreement(reference: np.ndarray, cols: np.ndarray, lines: np.ndarray) -> dict[str, Any]:
    """044's guard on columns and lines: matches among the legal (board, piece) choices."""
    w = native.WIDTH
    ref_lines = reference[:, :, w]
    valid = ref_lines >= 0
    if not np.array_equal(valid, lines >= 0):
        raise ValueError("one-piece choices disagree on which board/piece pairs are legal")
    same = valid & (lines == ref_lines) & (cols == reference[:, :, :w]).all(axis=2)
    return {"boards": int(len(reference)), "matching_choices": int(same.sum()),
            "legal_choices": int(valid.sum()), "agreement": float(same.sum() / valid.sum())}


# ---------------------------------------------------------------- the run

def plain(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    if isinstance(x, np.ndarray):
        return plain(x.tolist())
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, Path):
        return str(x)
    return x


def p6_from_arrays(npz: Path, rec: dict[str, Any], smoke: bool) -> dict[str, Any]:
    """P6 recomputed from the sibling npz itself: the cascade equals ``net_commit`` on at
    least 99.5% of decisions, the commit's Q joins 044's deep value within 1e-6 on every
    method-0 (searched) decision, and the decision count is 30,000 (10,000 a round) unless
    the pilot recorded a cut."""
    d = np.load(npz)
    n = len(d["cache_row"])
    eq = d["cascade_equals_commit"]
    share = float(eq.mean())
    searched = d["method044"] == e44.SEARCHED
    diff = d["q_commit"] - d["deep044"]
    joined = searched & np.isfinite(diff) & (np.abs(diff) <= 1e-6)
    cut = rec["pilot"].get("cut_to")
    if smoke:
        want = n
    elif cut is None:
        want = 30_000
        per = {int(k): int((d["round"] == k).sum()) for k in (0, 1, 2)}
        if per != {0: 10_000, 1: 10_000, 2: 10_000}:
            raise PreconditionError(f"P6: decisions by round {per}, not 10,000 each")
    else:
        want = int(cut)
    problems = []
    if n != want or n != rec["decisions"]:
        problems.append(f"{n} decisions, want {want} (record {rec['decisions']})")
    if share < 0.995:
        problems.append(f"cascade equals commit on {share:.4f}")
    if int(joined.sum()) != int(searched.sum()):
        problems.append(f"value join {int(joined.sum())}/{int(searched.sum())}")
    if problems:
        raise PreconditionError("P6 (recomputed from the npz): " + "; ".join(problems))
    return {"decisions": n, "cascade_equals_commit_share": share,
            "value_join_ok": int(joined.sum()), "searched_decisions": int(searched.sum()),
            "by_round": {str(k): int((d["round"] == k).sum()) for k in (0, 1, 2)},
            "pilot_cut": cut}


def read_siblings_record(npz: Path, record: Path, smoke: bool) -> dict[str, Any]:
    """P6 from the sibling run's own record, after checking the npz's sha against it."""
    if not npz.is_file() or not record.is_file():
        raise PreconditionError(f"P6: {npz} or {record} is missing")
    rec = json.loads(record.read_text())
    got = _sha(npz)
    if got != rec["sha256"]:
        raise PreconditionError(f"P6: {npz} sha {got} is not its record's {rec['sha256']}")
    if bool(rec["smoke"]) != smoke:
        raise PreconditionError(f"P6: the sibling record's smoke flag is {rec['smoke']}")
    p6 = rec["P6"]
    ok = bool(p6["cascade_share_ok"]) and bool(p6["value_join_ok_all"])
    if not ok:
        raise PreconditionError(f"P6: cascade {p6['cascade_equals_commit_share']:.4f}, value join "
                                f"{p6['value_join_ok']}/{p6['searched_decisions']}")
    direct = p6_from_arrays(npz, rec, smoke)
    return {"passed": True, "sha256": got, "decisions": rec["decisions"],
            "cascade_equals_commit": p6["cascade_equals_commit"],
            "cascade_share": p6["cascade_equals_commit_share"],
            "mismatches": p6["mismatches"], "value_join_ok": p6["value_join_ok"],
            "searched_decisions": p6["searched_decisions"],
            "fewer_than_2_roots": p6["fewer_than_2_roots"], "pilot": rec["pilot"],
            "argmax_differs_share": p6["argmax_differs_share"],
            "exact_tie_in_max_share": p6["exact_tie_in_max_share"],
            "sibling_smoke_flag": rec["smoke"], "recomputed_from_npz": direct}


def main_run(jobs: int, smoke: bool = False, smoke_steps: int = 20,
             f2_threads: int = F2["threads"]) -> int:
    started = time.monotonic()
    created_at = datetime.now(timezone.utc).isoformat()
    out = RUNS / "smoke" if smoke else OUT
    out.mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    steps = smoke_steps if smoke else None
    timings: dict[str, float] = {}
    result: dict[str, Any] = {
        "experiment": OUT.name, "created_at": created_at, "smoke": smoke, "jobs": jobs,
        "device": "cpu", "torch": torch.__version__, "numpy": np.__version__,
        "library": e36.library_record(), "versions": runner._record_versions(),
        "settings": {"F2": F2, "control_threads": CONTROL_THREADS, "hl_gauss": HL,
                     "ranking": RANK, "bootstrap": BOOTSTRAP, "gate": GATE,
                     "smoke_steps": steps},
        "unit": "Tetrises at level 18 (22,800 points)"}

    def stamp(name: str, since: float) -> None:
        timings[name] = round(time.monotonic() - since, 1)
        print(f"[{name}] {timings[name]} s", flush=True)

    pre: dict[str, Any] = {}
    result["preconditions"] = pre
    tick = time.monotonic()
    pre["P1"] = check_inputs()
    stamp("P1 shas", tick)
    if e33._config()["tap_interval"] != TAP or TAP != 3:
        raise PreconditionError("the tap interval is not 3")

    tick = time.monotonic()
    data = load_fitting_data()
    pre["P2"] = data["check"] | {"passed": True}
    boards, goal = data["boards"], data["goal"]
    B = baseline_table(goal, boards["lines"])
    counts = np.bincount(boards["lines"].astype(np.int64), minlength=BOUNDARY + 1)
    result["baseline"] = {"B": B, "min_rows_per_line_count": int(counts.min()),
                          "mean_target": float(goal.mean())}
    stamp("load data + P2", tick)

    tick = time.monotonic()
    votes = all_votes(jobs, RUNS / "votes-d3_18.npz")
    pre["P3"] = {"passed": True, "rounds": votes["per_round"], "votes": int(len(votes["round"])),
                 "no_d3_18_choice": int((votes["deep_lines"] < 0).sum()),
                 "cache": str(RUNS / "votes-d3_18.npz"),
                 "cache_sha256": _sha(RUNS / "votes-d3_18.npz")}
    stamp("votes (P3)", tick)
    n_votes = len(votes["round"])
    parent_lines = votes["parent_rows"][:, native.WIDTH].astype(np.int64)

    tick = time.monotonic()
    pieces = votes["child_rows"][:, native.WIDTH + 3].astype(np.int64)
    droughts = votes["child_rows"][:, native.WIDTH + 2].astype(np.int64)
    children = enumerate_children(votes["parent_rows"], pieces, droughts)
    stamp("enumerate vote children", tick)
    result["vote_children"] = {"roots_total": int(len(children["lines"])),
                               "roots_mean": float(np.diff(children["offsets"]).mean())}

    # ---- legacy_ctrl: 044's control exactly
    tick = time.monotonic()
    previous = e36._path(e37.V36_EARLY)
    settings = e36._load(e23.CONFIG)["fit"]
    seed = settings["torch_seed"] + 100 * e43.STAGE + e43.SWEEP
    cap = e33._config()["line_cap"]
    ctrl_path = out / "legacy_ctrl.bin"
    torch.set_num_threads(CONTROL_THREADS)
    torch.manual_seed(seed)
    ctrl_model = e20.read_export(previous)
    ctrl_log = e23._fit(ctrl_model, e23._tensors(boards, goal, "cpu"), settings, cap)
    ctrl_sha = e20.export(ctrl_model, ctrl_path)
    fits: dict[str, Any] = {LEGACY_CTRL: {
        "settings": settings, "torch_seed": seed, "threads": CONTROL_THREADS,
        "steps": settings["epochs"] * len(goal) // settings["batch"], "training_log": ctrl_log,
        "weights": {"path": str(ctrl_path), "sha256": ctrl_sha},
        "sha_equals_044_control": ctrl_sha == INPUTS[
            "experiments/044-deep-targets/step0b-1494152-control.bin"],
        "native_check": e43.native_check(ctrl_model, ctrl_path, e23._rows(boards)[:1000]),
        "seconds": round(time.monotonic() - tick, 1)}}
    result["fits"] = fits
    stamp("fit legacy_ctrl", tick)

    tick = time.monotonic()
    ctrl_native = native_choices_hits(ctrl_path, votes)
    p4 = p4_record(ctrl_native, votes)
    pre["P4"] = p4
    stamp("legacy_ctrl native votes", tick)
    if not p4["passed"]:
        _dump_partial(result, out)
        raise PreconditionError(f"P4: control {p4['pooled']} {p4['rounds']}, want {P4_WANT}")

    tick = time.monotonic()
    ctrl_net = ctrl_path.read_bytes()
    py_ctrl = hits_from_python(votes, children, legacy_scores(ctrl_net, children))
    same = (py_ctrl["lines"] == ctrl_native["lines"]) & \
        (py_ctrl["cols"] == ctrl_native["cols"]).all(axis=1)
    pre["P5"] = {"python_equals_native": int(same.sum()), "votes": n_votes,
                 "passed": bool(same.all()),
                 "child_drought": "the vote child row's drought (native backup: "
                                 "next_drought of the parent's)",
                 "child_drought_equals_next_drought": int(np.count_nonzero(
                     droughts == next_drought(votes["parent_rows"][:, native.WIDTH + 2]
                                              .astype(np.int64), pieces)))}
    stamp("P5 python path", tick)
    if not pre["P5"]["passed"]:
        _dump_partial(result, out)
        raise PreconditionError(f"P5: Python path equals native on {int(same.sum())}/{n_votes}")

    tick = time.monotonic()
    sib_npz = RUNS / ("siblings-smoke.npz" if smoke else "siblings.npz")
    pre["P6"] = read_siblings_record(sib_npz, sib_npz.with_suffix(".json"), smoke)
    stamp("P6", tick)
    print("preconditions P1-P6 passed", flush=True)

    # ---- V2 features
    tick = time.monotonic()
    ceiling = fv2.ceiling_table()
    result["reach_ceiling"] = {"levels": list(fv2.LEVELS), "table": fv2.ceiling_record(),
                               "literal_table_is_all_18": bool((fv2.literal_ceiling_table() == 18).all())}
    X = fv2.features(boards["columns"], boards["lines"], boards["drought"], boards["last"],
                     ceiling)
    stamp("V2 features (fitting rows)", tick)
    result["v2_features"] = {**fv2.describe(), "fitting_rows": int(len(X)),
                             "feature_seconds_fitting_rows": timings["V2 features (fitting rows)"]}
    tick = time.monotonic()
    mean, std = standardisation(X)
    stamp("standardisation", tick)
    tick = time.monotonic()
    sibs = Siblings(sib_npz)
    stamp("sibling features", tick)
    result["siblings"] = {"decisions": sibs.decisions, "usable_groups": sibs.groups,
                          "usable_roots": sibs.roots, "max_roots": sibs.max_roots,
                          "tau": RANK["tau"], "alpha": RANK["alpha"]}
    tick = time.monotonic()
    child_X = fv2.features(children["columns"], children["lines"], children["drought"],
                           children["last"], ceiling)
    test = calibration_boards()
    test_X = fv2.features(test["columns"], test["lines"], test["drought"], test["last"], ceiling)
    stamp("V2 features (votes children, calibration)", tick)
    X_t = torch.from_numpy(X)
    resid = torch.from_numpy((goal - baseline_at(B, boards["lines"])).astype(np.float32))

    # ---- reference one-piece choices for the guard (v36's V18, native)
    fixed = e42.choice_rows(e23._load_npz(e36._round_path(e44.STAGE, 0)))
    reference = e42.one_piece_choices(previous, fixed)

    # ---- the arms
    arm_hits: dict[str, dict[str, np.ndarray]] = {LEGACY_CTRL: ctrl_native}
    calibration: dict[str, Any] = {}
    guard: dict[str, Any] = {}
    cross: dict[str, Any] = {}
    v2_models: dict[str, V2Net] = {}
    weights: dict[str, Any] = {LEGACY_CTRL: {"path": str(ctrl_path), "sha256": ctrl_sha}}

    def evaluate_legacy(name: str, path: Path, model: e20.ValueNet) -> None:
        net = path.read_bytes()
        t = time.monotonic()
        py = hits_from_python(votes, children, legacy_scores(net, children))
        if name != LEGACY_CTRL:
            nat = native_choices_hits(path, votes)
            cross[name] = {"python_equals_native": int(((py["lines"] == nat["lines"]) &
                                                        (py["cols"] == nat["cols"]).all(1)).sum()),
                           "votes": n_votes}
            arm_hits[name] = py
        timings[f"votes {name}"] = round(time.monotonic() - t, 1)
        t = time.monotonic()
        v_native = legacy_values(net, test)
        v_torch = e34._values(path, test)
        calibration[name] = calibrate(v_native, test) | {
            "native_vs_torch_max_abs_difference": float(np.max(np.abs(v_native - v_torch))),
            "garbage_gap_experiment037": e37.garbage_gap(path, test),
            "risk_bias_experiment037": e37.evaluate("V18", model, test, "cpu")["risk_bias"]}
        timings[f"calibration {name}"] = round(time.monotonic() - t, 1)
        t = time.monotonic()
        if name == LEGACY_CTRL:
            g = e42.choice_agreement(reference, e42.one_piece_choices(path, fixed))
            guard[name] = g | {"method": "experiment042.choice_agreement (native)"}
        else:
            cols, lines = guard_choices(lambda e: legacy_scores(net, e) , fixed)
            guard[name] = guard_agreement(reference, cols, lines) | {"method": "python path"}
        timings[f"guard {name}"] = round(time.monotonic() - t, 1)

    tick = time.monotonic()
    evaluate_legacy(LEGACY_CTRL, ctrl_path, ctrl_model)
    stamp("evaluate legacy_ctrl", tick)

    for arm in (V2_MSE, V2_HL, V2_RANK):
        tick = time.monotonic()
        model, log = fit_v2(arm, X_t, resid, B, mean, std, sibs if arm == V2_RANK else None,
                            steps, f2_threads)
        fit_seconds = time.monotonic() - tick
        v2_models[arm] = model
        path = out / f"{arm}.pt"
        torch.save({"state_dict": model.state_dict(), "B": torch.tensor(B), "mean": mean,
                    "std": std, "arm": arm, "outputs": 1 if arm == V2_MSE else HL["bins"],
                    "hl_gauss": HL, "ranking": RANK if arm == V2_RANK else None,
                    "feature_dim": fv2.DIM, "reach_ceiling": torch.from_numpy(ceiling)}, path)
        steps_done = steps or F2["epochs"] * len(goal) // F2["batch"]
        fits[arm] = {"settings": F2, "steps": steps_done, "training_log": log,
                     "seconds": round(fit_seconds, 1),
                     "seconds_per_step": round(fit_seconds / steps_done, 4),
                     "weights": {"path": str(path), "sha256": _sha(path)}}
        weights[arm] = fits[arm]["weights"]
        stamp(f"fit {arm}", tick)
        tick = time.monotonic()
        arm_hits[arm] = hits_from_python(votes, children, v2_scores(model, B, children, child_X))
        timings[f"votes {arm}"] = round(time.monotonic() - tick, 1)
        tick = time.monotonic()
        vals = baseline_at(B, test["lines"]) + predict_delta(model, test_X).astype(np.float64)
        calibration[arm] = calibrate(vals, test)
        timings[f"calibration {arm}"] = round(time.monotonic() - tick, 1)
        tick = time.monotonic()
        cols, lines = guard_choices(lambda e, m=model: v2_scores(m, B, e), fixed)
        guard[arm] = guard_agreement(reference, cols, lines) | {"method": "python path"}
        timings[f"guard {arm}"] = round(time.monotonic() - tick, 1)

    tick = time.monotonic()
    scratch, log = fit_legacy_scratch(boards, goal, steps, f2_threads)
    scratch_path = out / "legacy_scratch.bin"
    sha = e20.export(scratch, scratch_path)
    steps_done = steps or F2["epochs"] * len(goal) // F2["batch"]
    fits[LEGACY_SCRATCH] = {"settings": F2, "steps": steps_done, "training_log": log,
                            "seconds": round(time.monotonic() - tick, 1),
                            "weights": {"path": str(scratch_path), "sha256": sha},
                            "native_check": e43.native_check(scratch, scratch_path,
                                                             e23._rows(boards)[:1000])}
    weights[LEGACY_SCRATCH] = fits[LEGACY_SCRATCH]["weights"]
    stamp("fit legacy_scratch", tick)
    tick = time.monotonic()
    evaluate_legacy(LEGACY_SCRATCH, scratch_path, scratch)
    stamp("evaluate legacy_scratch", tick)

    # ---- statistics and the gate
    tick = time.monotonic()
    stats: dict[str, Any] = {}
    for kind in ("primary", "secondary"):
        stats[kind] = {arm: compare(arm_hits[LEGACY_CTRL][kind], arm_hits[arm][kind],
                                    votes["round"], parent_lines)
                       for arm in ARMS[1:]}
    agreement = {arm: {"primary": int(arm_hits[arm]["primary"].sum()),
                       "secondary": int(arm_hits[arm]["secondary"].sum()), "votes": n_votes}
                 for arm in ARMS}
    gate = gate_evaluate(stats["primary"][GATE_ARM],
                         calibration[GATE_ARM]["risk_bias"],
                         calibration[LEGACY_CTRL]["risk_bias"],
                         calibration[GATE_ARM]["garbage_gap"])
    gate["gate_arm"] = GATE_ARM
    gate["control_risk_bias"] = calibration[LEGACY_CTRL]["risk_bias"]
    gate["arm_risk_bias"] = calibration[GATE_ARM]["risk_bias"]
    gate["arm_garbage_gap"] = calibration[GATE_ARM]["garbage_gap"]
    stamp("statistics", tick)

    votes_path = out / "votes.npz"
    save = {"round": votes["round"], "parent_cache": votes["parent_cache"],
            "parent_lines": parent_lines, "piece": pieces,
            "deep_cols": votes["deep_cols"], "deep_lines": votes["deep_lines"],
            "stored_cols": votes["stored_cols"], "stored_lines": votes["stored_lines"]}
    for arm in ARMS:
        save[f"{arm}_cols"] = arm_hits[arm]["cols"]
        save[f"{arm}_lines"] = arm_hits[arm]["lines"]
        save[f"{arm}_primary"] = arm_hits[arm]["primary"]
        save[f"{arm}_secondary"] = arm_hits[arm]["secondary"]
    save["python_legacy_ctrl_cols"], save["python_legacy_ctrl_lines"] = py_ctrl["cols"], py_ctrl["lines"]
    np.savez_compressed(votes_path, **save)

    result |= {
        "arms": list(ARMS), "gate_arm": GATE_ARM, "agreement": agreement,
        "stats": stats, "calibration": calibration, "guard": guard, "gate": gate,
        "verdict": gate["verdict"], "python_vs_native": cross, "weights": weights,
        "votes_file": {"path": str(votes_path), "sha256": _sha(votes_path)},
        "timings_seconds": timings, "wall_seconds": round(time.monotonic() - started, 1),
        "guard_note": "044's guard, reported only: agreement with v36's V18 on 042's 3,000 "
                      "fixed boards (columns and lines)"}
    path = out / "result.json"
    path.write_text(json.dumps(plain(result), indent=1) + "\n", encoding="utf-8")
    print(f"verdict {gate['verdict']}; wrote {path}", flush=True)
    return 0


def _dump_partial(result: dict[str, Any], out: Path) -> None:
    path = out / "result-stopped.json"
    path.write_text(json.dumps(plain(result), indent=1) + "\n", encoding="utf-8")
    print(f"precondition failed; partial record at {path}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--jobs", type=int, required=True)
    parser.add_argument("--smoke", action="store_true",
                        help="tiny fits, siblings-smoke.npz, outputs to runs/055/smoke/")
    parser.add_argument("--smoke-steps", type=int, default=20)
    parser.add_argument("--f2-threads", type=int, default=F2["threads"])
    args = parser.parse_args(argv)
    return main_run(args.jobs, args.smoke, args.smoke_steps, args.f2_threads)


if __name__ == "__main__":
    raise SystemExit(main())
