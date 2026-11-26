import math
import types

import numpy as np
import pytest
import torch

from block_stack_ai import experiment055_fit as e55f, native


# ---------------------------------------------------------------- HL-Gauss

def test_hl_probs_sum_to_one_and_mean_is_the_target_in_the_interior():
    y = torch.tensor([-12.3, -3.0, 0.0, 0.37, 7.9, 12.0], dtype=torch.float64)
    p = e55f.hl_probs(y)
    assert p.shape == (6, 51)
    assert torch.allclose(p.sum(1), torch.ones(6, dtype=torch.float64))
    mean = p @ e55f.hl_centres()
    assert torch.allclose(mean, y, atol=2e-3)


def test_hl_support_and_clipping():
    e = e55f.hl_edges()
    assert len(e) == 52 and e[0] == -30 and e[-1] == 15
    assert (e[1] - e[0]).item() == pytest.approx(45 / 51)
    c = e55f.hl_centres()
    assert c[0].item() == pytest.approx(-30 + 45 / 102)
    p = e55f.hl_probs(torch.tensor([-100.0, -30.0, 50.0, 15.0], dtype=torch.float64))
    assert torch.allclose(p[0], p[1]) and torch.allclose(p[2], p[3])  # clipped to the support
    assert torch.allclose(p.sum(1), torch.ones(4, dtype=torch.float64))
    assert -30 < (p[0] @ c).item() < -28.5  # renormalised mass pulled inside the edge


def test_hl_readout_and_loss():
    logits = torch.full((2, 51), -20.0)
    logits[0, 10] = 20.0
    logits[1] = 0.0
    read = e55f.hl_readout(logits)
    assert read[0].item() == pytest.approx(e55f.hl_centres()[10].item(), abs=1e-3)
    assert read[1].item() == pytest.approx(e55f.hl_centres().mean().item(), abs=1e-4)
    # cross-entropy is minimised, at the target's entropy, by logits = log p
    p = e55f.hl_probs(torch.tensor([1.5, -4.0], dtype=torch.float64))
    entropy = -torch.special.xlogy(p, p).sum(1).mean().item()
    assert e55f.hl_loss(p.clamp_min(1e-30).float().log(), p).item() == pytest.approx(entropy, abs=1e-4)
    assert e55f.hl_loss(torch.zeros(2, 51), p).item() > entropy


# ---------------------------------------------------------------- ranking KL

def test_ranking_kl_zero_when_prediction_is_the_teacher():
    t = torch.tensor([[0.3, 1.2, -0.4, 0.0], [2.0, 2.1, 0.0, 0.0]])
    mask = torch.tensor([[True, True, True, True], [True, True, False, False]])
    assert e55f.ranking_kl(t.clone(), t, mask).item() == pytest.approx(0, abs=1e-7)
    # a constant shift of the scores is the same softmax
    assert e55f.ranking_kl(t + 5, t, mask).item() == pytest.approx(0, abs=1e-5)


def test_ranking_kl_hand_case_and_padding_ignored():
    tau = e55f.RANK["tau"]
    teacher = torch.tensor([[tau * math.log(3), 0.0, 123.0]])  # p* = [3/4, 1/4]
    student = torch.tensor([[0.0, 0.0, -77.0]])  # p^ = [1/2, 1/2]
    mask = torch.tensor([[True, True, False]])
    want = 0.75 * math.log(1.5) + 0.25 * math.log(0.5)
    got = e55f.ranking_kl(student, teacher, mask)
    assert got.item() == pytest.approx(want, abs=1e-6)
    student = student.clone().requires_grad_()
    e55f.ranking_kl(student, teacher, mask).backward()
    assert torch.isfinite(student.grad).all() and student.grad[0, 2] == 0


# ---------------------------------------------------------------- statistics

def test_mcnemar_exact():
    assert e55f.mcnemar_exact(0, 0) == 1.0
    assert e55f.mcnemar_exact(10, 0) == pytest.approx(2 * 0.5 ** 10)
    assert e55f.mcnemar_exact(7, 7) == 1.0
    assert e55f.mcnemar_exact(1, 3) == pytest.approx(2 * (1 + 4) / 16)


def test_bootstrap_is_deterministic_and_bounded():
    rng = np.random.default_rng(1)
    control = rng.random(300) < 0.7
    arm = control ^ (rng.random(300) < 0.1)
    a = e55f.bootstrap_interval(control, arm, np.random.default_rng(55), resamples=500, chunk=100)
    b = e55f.bootstrap_interval(control, arm, np.random.default_rng(55), resamples=500, chunk=100)
    assert a == b and a[0] <= a[1]
    d = 100 * (arm.mean() - control.mean())
    assert a[0] <= d <= a[1]
    # all-better and unchanged
    ones = np.ones(50, bool)
    assert e55f.bootstrap_interval(~ones, ones, np.random.default_rng(55), 200, 50) == [100.0, 100.0]
    assert e55f.bootstrap_interval(ones, ones, np.random.default_rng(55), 200, 50) == [0.0, 0.0]


def test_chunking_does_not_change_the_draws():
    rng = np.random.default_rng(2)
    control, arm = rng.random(80) < 0.5, rng.random(80) < 0.6
    small = e55f.bootstrap_interval(control, arm, np.random.default_rng(55), 1000, 100)
    large = e55f.bootstrap_interval(control, arm, np.random.default_rng(55), 1000, 1000)
    assert small == large


def votes_fixture():
    rounds = np.repeat([3, 4, 5], 40).astype(np.int8)
    lines = np.tile(np.r_[np.full(20, 10), np.full(20, 150)], 3)
    rng = np.random.default_rng(5)
    control = rng.random(120) < 0.6
    arm = control | (rng.random(120) < 0.2)
    return control, arm, rounds, lines


def test_compare_draw_order_and_counts(monkeypatch):
    control, arm, rounds, lines = votes_fixture()
    monkeypatch.setattr(e55f, "BOOTSTRAP", {"resamples": 400, "seed": 55, "chunk": 100})
    # defaults bound at definition time: pass through the module's functions explicitly
    calls = []
    original = e55f.bootstrap_interval

    def spy(c, a, r, resamples=400, chunk=100):
        calls.append(len(c))
        return original(c, a, r, resamples, chunk)

    monkeypatch.setattr(e55f, "bootstrap_interval", spy)
    found = e55f.compare(control, arm, rounds, lines)
    assert calls == [120, 40, 40, 40, 60, 60]  # pooled, rounds 3 4 5, bands 0-129 130-229
    p = found["pooled"]
    assert p["control_matching"] == control.sum() and p["arm_matching"] == arm.sum()
    assert p["arm_only"] == int((arm & ~control).sum()) and p["control_only"] == 0
    assert p["gain_matches"] == arm.sum() - control.sum()
    assert found["by_band"]["0-129"]["votes"] == 60
    assert sum(v["votes"] for v in found["by_round"].values()) == 120
    # the pooled interval is the first draw of default_rng(55)
    rng = np.random.default_rng(55)
    assert p["bootstrap_95_points"] == original(control, arm, rng, 400, 100)


# ---------------------------------------------------------------- the gate

def stats_of(votes=6000, control=4901, arm=5021, p=1e-9, rounds=(10, 10, 10), bands=(15, 15)):
    return {"pooled": {"votes": votes, "control_matching": control, "arm_matching": arm,
                       "mcnemar_exact_p": p},
            "by_round": {str(r): {"gain_matches": g} for r, g in zip((3, 4, 5), rounds)},
            "by_band": {n: {"gain_matches": g} for n, g in zip(("0-129", "130-229"), bands)}}


def gate(stats, bias_arm=0.1, bias_ctrl=0.5, gap=-1.0):
    return e55f.gate_evaluate(stats, bias_arm, bias_ctrl, gap)


def test_gate_passes_with_exactly_120_more_matches():
    g = gate(stats_of(arm=4901 + 120))
    assert g["passed"] and g["verdict"] == "pass"
    assert g["gate1_agreement"]["pooled_gain_at_least_2_points"]


def test_gate_fails_at_119_matches():
    g = gate(stats_of(arm=4901 + 119))
    assert not g["gate1_agreement"]["pooled_gain_at_least_2_points"]
    assert g["verdict"] == "fail"


def test_gate_p_threshold_is_strict():
    assert not gate(stats_of(p=1e-6))["passed"]
    assert gate(stats_of(p=0.99e-6))["passed"]


def test_gate_zero_gain_round_or_band_fails():
    assert not gate(stats_of(rounds=(10, 0, 10)))["gate1_agreement"]["each_round_positive"]["4"]
    assert not gate(stats_of(rounds=(10, 0, 10)))["passed"]
    assert not gate(stats_of(rounds=(10, -1, 20)))["passed"]
    assert not gate(stats_of(bands=(0, 30)))["gate3_bands"]["passed"]
    assert not gate(stats_of(bands=(30, 0)))["passed"]
    assert gate(stats_of(bands=(1, 1)))["passed"]


def test_gate_calibration_edges():
    # |bias| exactly half the control's passes; just over fails; garbage gap -3.000 passes
    assert gate(stats_of(), bias_arm=0.25, bias_ctrl=0.5)["passed"]
    assert gate(stats_of(), bias_arm=-0.25, bias_ctrl=0.5)["passed"]
    assert not gate(stats_of(), bias_arm=0.251, bias_ctrl=0.5)["passed"]
    assert gate(stats_of(), gap=-3.0)["passed"]
    assert not gate(stats_of(), gap=-3.001)["passed"]
    assert not gate(stats_of(), gap=-3.001)["gate2_calibration"]["garbage_gap_at_least_minus_3"]


def test_gate_margin_uses_votes():
    # 2 points of 1,000 votes is 20 matches
    assert gate(stats_of(votes=1000, control=800, arm=820))["passed"]
    assert not gate(stats_of(votes=1000, control=800, arm=819))["passed"]


# ---------------------------------------------------------------- baseline and calibration values

def test_baseline_table_is_the_mean_per_line_count_and_extends():
    lines = np.repeat(np.arange(230), 2)
    goal = np.stack([np.arange(230), np.arange(230) + 2.0], 1).ravel()
    B = e55f.baseline_table(goal, lines)
    assert B.shape == (230,) and np.allclose(B, np.arange(230) + 1.0)
    assert e55f.baseline_at(B, np.array([0, 229, 230, 400])).tolist() == [1.0, 230.0, 230.0, 230.0]
    with pytest.raises(ValueError):
        e55f.baseline_table(goal[:-2], lines[:-2])  # line count 229 has no row
    with pytest.raises(ValueError):
        e55f.baseline_table(np.zeros(2), np.array([0, 230]))


def test_risk_bias_and_gap_definitions():
    n = 60
    lines = np.repeat([5, 15, 25, 35, 45, 55], 10)
    holes = np.tile([0, 0, 0, 10, 12, 3, 0, 0, 11, 0], 6)
    d = {"lines": lines, "features": np.stack([holes, holes], 1),
         "final": np.full(n, 22800 * 10.0), "score": np.full(n, 22800 * 4.0)}
    value = np.where(holes >= 10, 5.0, 8.0)  # actual remaining is 6 Tetrises
    r = e55f.risk_bias_values(value, d)
    assert r["mean_error_risky"] == -1.0 and r["mean_error_safe"] == 2.0 and r["risk_bias"] == -3.0
    assert e55f.garbage_gap_values(value, d) == -3.0
    r = e55f.risk_bias_values(value + 0.0004 * holes, d)  # rounding to 3 decimals
    assert r["risk_bias"] == round(r["risk_bias"], 3)


# ---------------------------------------------------------------- the Python one-piece path

@pytest.fixture
def native_or_skip():
    try:
        native.load()
    except Exception as error:  # noqa: BLE001
        pytest.skip(f"native library unavailable: {error}")


def test_next_drought_and_first_max():
    assert e55f.next_drought(np.array([3, 3, 9]), np.array([0, 4, 6])).tolist() == [0, 4, 10]
    off = np.array([0, 3, 3, 5])
    score = np.array([1.0, 3.0, 3.0, 2.0, 2.0])
    assert e55f.first_max(off, score).tolist() == [1, -1, 3]


def test_board_match_requires_a_placement():
    cols = np.array([[1] * 10, [2] * 10], np.uint32)
    lines = np.array([5, -1])
    assert e55f.board_match(cols, lines, cols, np.array([5, -1])).tolist() == [True, False]
    assert e55f.board_match(cols, lines, cols[::-1], np.array([5, 5])).tolist() == [False, False]


def test_enumerate_children_matches_native_reach(native_or_skip):
    w = native.WIDTH
    row = np.zeros((1, native.DUMP_STRIDE), np.int32)
    row[0, w] = 135  # level 19
    e = e55f.enumerate_children(row, np.array([3]), np.array([7]))  # an O piece
    found = native.reachable((0,) * w, "O", native.Flight(),
                             period=native.gravity(19, native.DOUBLE_KILLSCREEN)[0],
                             rows=native.gravity(19, native.DOUBLE_KILLSCREEN)[1], interval=3)
    assert len(e["lines"]) == len(found) == e["offsets"][1] > 0
    assert set(e["drought"]) == {7} and set(e["last"]) == {3} and set(e["lines"]) == {135}
    assert e["columns"].shape == (len(found), w) and e["columns"].max() < 2 ** 20


# ---------------------------------------------------------------- the V2 fit plumbing

def tiny_siblings(n_groups=6, x=None):
    rng = np.random.default_rng(0)
    counts = rng.integers(2, 6, n_groups)
    offsets = np.concatenate([[0], np.cumsum(counts)])
    total = int(offsets[-1])
    pad = offsets[:-1, None] + np.arange(counts.max())[None, :]
    pad = np.where(pad < offsets[1:, None], pad, -1)
    return types.SimpleNamespace(
        groups=n_groups, X=rng.normal(size=(total, 336)).astype(np.float32), pad=pad,
        q=rng.normal(size=total), reward=rng.random(total), lines=rng.integers(0, 200, total))


@pytest.mark.parametrize("arm", [e55f.V2_MSE, e55f.V2_HL, e55f.V2_RANK])
def test_fit_v2_runs_and_is_deterministic(arm):
    rng = np.random.default_rng(1)
    X = rng.normal(size=(5000, 336)).astype(np.float32)
    resid = torch.from_numpy(rng.normal(size=5000).astype(np.float32))
    B = np.linspace(5, 0, 230)
    mean, std = e55f.standardisation(X)
    assert mean.shape == (336,) and (std > 0).all()
    sibs = tiny_siblings()
    a, log = e55f.fit_v2(arm, torch.from_numpy(X), resid, B, mean, std, sibs, steps=4, threads=1)
    b, _ = e55f.fit_v2(arm, torch.from_numpy(X), resid, B, mean, std, sibs, steps=4, threads=1)
    assert np.array_equal(e55f.predict_delta(a, X[:50]), e55f.predict_delta(b, X[:50]))
    assert log[-1]["step"] == 4 and np.isfinite(log[-1]["loss"])
    assert (log[-1]["rank_loss"] is not None) == (arm == e55f.V2_RANK)
    assert e55f.predict_delta(a, X[:7]).shape == (7,)


def test_standardisation_replaces_constant_inputs():
    X = np.zeros((10, 336), np.float32)
    X[:, 0] = np.arange(10)
    mean, std = e55f.standardisation(X)
    assert mean[0].item() == pytest.approx(4.5) and std[0].item() == pytest.approx(np.arange(10).std())
    assert (std[1:] == 1).all()


# ---------------------------------------------------------------- P6 from the npz

def sibling_npz(tmp_path, n=30, eq_bad=0, join_bad=0, rounds=None):
    rounds = np.repeat([0, 1, 2], n // 3) if rounds is None else rounds
    eq = np.ones(n, bool)
    eq[:eq_bad] = False
    q = np.zeros(n)
    q[:join_bad] = 1e-3
    path = tmp_path / "s.npz"
    np.savez(path, cache_row=np.arange(n), round=rounds, cascade_equals_commit=eq,
             method044=np.zeros(n, np.int8), q_commit=q, deep044=np.zeros(n))
    return path


def test_p6_from_arrays_passes_and_fails(tmp_path):
    rec = {"decisions": 30, "pilot": {"cut_to": None}}
    got = e55f.p6_from_arrays(sibling_npz(tmp_path), rec, smoke=True)
    assert got["value_join_ok"] == 30 and got["cascade_equals_commit_share"] == 1.0
    with pytest.raises(e55f.PreconditionError):  # 10% cascade mismatches
        e55f.p6_from_arrays(sibling_npz(tmp_path, eq_bad=3), rec, smoke=True)
    with pytest.raises(e55f.PreconditionError):  # one value-join failure
        e55f.p6_from_arrays(sibling_npz(tmp_path, join_bad=1), rec, smoke=True)
    with pytest.raises(e55f.PreconditionError):  # a real run needs 30,000 decisions
        e55f.p6_from_arrays(sibling_npz(tmp_path), rec, smoke=False)
    with pytest.raises(e55f.PreconditionError):  # record disagrees with the arrays
        e55f.p6_from_arrays(sibling_npz(tmp_path), rec | {"decisions": 29}, smoke=True)
    cut = {"decisions": 30, "pilot": {"cut_to": 30}}
    assert e55f.p6_from_arrays(sibling_npz(tmp_path), cut, smoke=False)["decisions"] == 30


def test_pinned_round_shas_are_full():
    for r in range(3, 6):
        assert len(e55f.INPUTS[f"runs/036-data/stage2/round{r}.npz"]) == 64
