"""056b's spatial value network for compact, settled V18 boards."""

from __future__ import annotations

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from . import features_v2, nnue
from .experiment055_fit import HL

CAP, HEIGHT, WIDTH = 430, 20, 10
CONTEXT, CHANNELS = 28, 64


def pack(boards: dict[str, np.ndarray]) -> torch.Tensor:
    """Visible column words followed by lines, drought and last piece."""
    return torch.from_numpy(np.column_stack((
        boards["columns"], boards["lines"], boards["drought"], boards["last"],
    )).astype(np.int32))


class ResidualBlock(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(CHANNELS, CHANNELS, 3, padding=1, bias=False)
        self.norm1 = nn.BatchNorm2d(CHANNELS)
        self.conv2 = nn.Conv2d(CHANNELS, CHANNELS, 3, padding=1, bias=False)
        self.norm2 = nn.BatchNorm2d(CHANNELS)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        residual = self.norm2(self.conv2(self.norm1(self.conv1(x)).relu()))
        return (x + residual).relu()


class SpatialValueNet(nn.Module):
    """Predict the distribution of residual value in level-18 Tetrises."""

    def __init__(self) -> None:
        super().__init__()
        all_lines = np.arange(CAP + 1)
        left = CAP - all_lines
        stage = np.column_stack((
            np.eye(4)[nnue.bands(all_lines)], left / CAP, features_v2.hats(left),
        )).astype(np.float32)
        self.register_buffer("stage", torch.from_numpy(stage))
        self.register_buffer("ceiling", torch.from_numpy(nnue.ceilings().astype(np.int32)))
        self.register_buffer("rows", torch.arange(HEIGHT, dtype=torch.int32).view(1, HEIGHT, 1),
                             persistent=False)
        self.register_buffer("pieces", torch.arange(7, dtype=torch.int32), persistent=False)
        self.local = nn.Conv2d(8, CHANNELS, 5, padding=2, bias=False)
        self.column = nn.Conv2d(8, CHANNELS, (HEIGHT, 1), bias=False)
        self.row = nn.Conv2d(8, CHANNELS, (1, WIDTH), bias=False)
        self.context = nn.Linear(CONTEXT, CHANNELS)
        self.residual = nn.Sequential(*(ResidualBlock() for _ in range(4)))
        self.head_conv = nn.Conv2d(CHANNELS, 4, 1)
        self.head_linear = nn.Linear(4 * HEIGHT * WIDTH, 256)
        self.line_embedding = nn.Embedding(CAP + 1, 16)
        self.line_projection = nn.Linear(256, 16)
        self.line_logits = nn.Linear(16, HL["bins"], bias=False)
        self.logits = nn.Linear(256, HL["bins"])

    def encode(self, boards: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        columns = boards[:, :WIDTH]
        lines, drought, last = boards[:, WIDTH:].unbind(1)
        lines = lines.long().clamp(0, CAP)
        y = self.rows
        filled = ((columns[:, None, :] >> (HEIGHT - 1 - y)) & 1).bool()
        height = ((y + 1) * filled).amax(dim=1)
        holes = ~filled & (y < height[:, None, :])
        walls = F.pad(height, (1, 1), value=HEIGHT)
        neighbour = torch.minimum(walls[:, :-2], walls[:, 2:])
        overhang = holes & (neighbour[:, None, :] <= y)
        stage = self.stage[lines]
        reach_ceiling = self.ceiling[stage[:, :4].argmax(1)]
        beyond_reach = (y + 1) > reach_ceiling[:, None, :]
        fill = filled.sum(dim=2, keepdim=True)
        above = y >= height[:, None, :]
        broken = (above & (fill != 9)).cumsum(dim=1)
        well = above & (y < height[:, None, :] + 4) & (broken == 0)
        shape = filled.shape
        spatial = torch.stack((
            filled, holes, overhang, (height[:, None, :] / HEIGHT).expand(shape),
            beyond_reach, (fill / WIDTH).expand(shape), well,
            (y / (HEIGHT - 1)).expand(shape),
        ), dim=1).contiguous(memory_format=torch.channels_last)
        meta = torch.cat((stage, drought[:, None].clamp(max=64) / 64,
                          drought[:, None] >= 12, last[:, None] == self.pieces,
                          stage.new_zeros((len(boards), 6))), dim=1)
        return spatial, meta, CAP - lines

    def forward(self, boards: torch.Tensor) -> torch.Tensor:
        spatial, meta, left = self.encode(boards)
        x = (self.local(spatial)
             + self.column(F.pad(spatial, (0, 0, 9, 10)))
             + self.row(F.pad(spatial, (4, 5)))
             + self.context(meta)[:, :, None, None])
        hidden = self.head_linear(self.head_conv(self.residual(x.relu())).flatten(1)).relu()
        interaction = self.line_projection(hidden) * self.line_embedding(left)
        return self.logits(hidden) + self.line_logits(interaction)
