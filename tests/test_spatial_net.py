import numpy as np
import torch

from block_stack_ai import experiment055_fit as e55, spatial_net
from block_stack_ai.experiment056b import batch_loss


def test_spatial_planes_follow_visible_native_board_coordinates():
    columns = np.zeros((2, 10), dtype=np.uint32)
    columns[0, 1] = 1 << 18  # floor hole under a block, open from the side
    columns[1, :9] = 1 << 19  # floor row with a well on the right
    rows = spatial_net.pack({"columns": columns, "lines": np.array([0, 230]),
                             "drought": np.array([12, 70]), "last": np.array([-1, 6])})
    spatial, meta, left = spatial_net.SpatialValueNet().encode(rows)
    assert spatial.shape == (2, 8, 20, 10)
    assert spatial[0, 0, 1, 1] == 1
    assert spatial[0, 1, 0, 1] == spatial[0, 2, 0, 1] == 1
    assert spatial[0, 3, 19, 1] == 0.1
    assert spatial[0, 4, 14, 0] == 0 and spatial[0, 4, 15, 0] == 1
    assert spatial[1, 5, 0, 9] == 0.9
    assert spatial[1, 6].sum() == 1 and spatial[1, 6, 0, 9] == 1
    assert spatial[1, 7, 19, 0] == 1
    assert left.tolist() == [430, 200]
    assert meta.shape == (2, 28)
    assert meta[0, :4].tolist() == [1, 0, 0, 0]
    assert meta[1, :4].tolist() == [0, 0, 1, 0]
    assert meta[0, 15:].sum() == 0 and meta[1, 21] == 1
    assert meta[1, 13:15].tolist() == [1, 1]


def test_value_and_sibling_loss_backpropagate_through_spatial_model():
    model = spatial_net.SpatialValueNet()
    boards = torch.zeros((4, 13), dtype=torch.int32)
    boards[:, 10] = torch.arange(4)
    mask = torch.tensor([[True, True, False]])
    target = e55.hl_probs(torch.tensor([-1.0, 1.0]))
    centres = e55.hl_centres().float()
    loss, value_loss, rank_loss = batch_loss(model, boards[:2], target, boards[2:],
                                             mask, torch.tensor([[1.0, 2.0, 0.0]]),
                                             torch.zeros(2), centres)
    loss.backward()
    assert value_loss.isfinite() and rank_loss.isfinite()
    for layer in (model.column, model.row, model.head_conv, model.line_embedding):
        assert layer.weight.grad is not None
        assert torch.isfinite(layer.weight.grad).all()
        assert layer.weight.grad.abs().sum() > 0
