import numpy as np
import pytest
import torch

from block_stack_ai import native, nnue


def sample_boards():
    rng = np.random.default_rng(56)
    boards = {
        "columns": rng.integers(0, 1 << 20, (96, 10), dtype=np.uint32),
        "lines": np.resize([0, 129, 130, 229, 230, 329, 330, 430, 433], 96),
        "drought": np.resize([0, 11, 12, 32, 63, 64, 100], 96),
        "last": np.resize(np.arange(-1, 7), 96),
    }
    boards["columns"][0] = 0
    boards["columns"][1] = (1 << 20) - 1
    boards["columns"][2] = [(1 << 20) - 1] * 9 + [0]
    return boards


def test_nnue_feature_edges():
    x = nnue.features(sample_boards())
    assert x[0, :200].sum() == 0
    assert x[1, :nnue.SPARSE].sum() == 249
    assert x[2, 491 + 5 * 9 + 4] == 1  # Four clearable rows in the right well.
    assert x[0, nnue.SPARSE + 15:nnue.SPARSE + 22].sum() == 0
    assert x[3, nnue.SPARSE + 13] == 64  # 32 * 127 / 64 rounds up.
    assert x[3, nnue.SPARSE + 14] == 127
    assert x[6, nnue.SPARSE + 3] == 127  # 330 belongs to the 39+ band.


def test_quantized_export_matches_torch_and_scalar():
    torch.manual_seed(56)
    model = nnue.Nnue().eval()
    baseline = np.linspace(80, 0, nnue.CAP + 1, dtype=np.float32)
    boards = sample_boards()
    rows = nnue.board_rows(boards)
    net = nnue.export(model, baseline)
    expected_features = nnue.features(boards)
    expected = nnue.values(model, baseline, expected_features, boards["lines"], quantized=True)
    simulated, exported_features = nnue.native_values(net, rows, read_features=True)
    scalar, _ = nnue.native_values(net, rows, scalar=True)
    np.testing.assert_array_equal(exported_features, expected_features)
    np.testing.assert_array_equal(scalar, simulated)
    np.testing.assert_allclose(simulated, expected, rtol=0, atol=0.002)


def test_nnue_rejects_unknown_weights_and_invalid_board():
    net = nnue.export(nnue.Nnue(), np.zeros(nnue.CAP + 1))
    rows = nnue.board_rows(sample_boards())
    with pytest.raises(native.NativeError):
        nnue.native_values(net[:-1], rows)
    rows[0, 0] = 1 << 20
    with pytest.raises(native.NativeError):
        nnue.native_values(net, rows)
