"""Small deterministic CPU networks. Inputs include a weekly return sequence."""

import torch
from torch import nn

from models.core import RandomWalk


class SequenceNet(nn.Module):
    def __init__(self, kind, width):
        super().__init__()
        self.kind = kind
        if kind == "lstm":
            self.sequence = nn.LSTM(1, 8, batch_first=True)
        else:
            self.sequence = nn.Sequential(
                nn.ConstantPad1d((2, 0), 0),
                nn.Conv1d(1, 8, 3),
                nn.ReLU(),
                nn.ConstantPad1d((4, 0), 0),
                nn.Conv1d(8, 8, 3, dilation=2),
                nn.ReLU(),
            )
        self.head = nn.Sequential(nn.Linear(8 + width - 8, 8), nn.ReLU(), nn.Linear(8, 1))

    def forward(self, x):
        seq = x[:, :8]
        if self.kind == "lstm":
            hidden = self.sequence(seq.unsqueeze(-1))[0][:, -1]
        else:
            hidden = self.sequence(seq.unsqueeze(1))[:, :, -1]
        return self.head(torch.cat([hidden, x[:, 8:]], dim=1)).ravel()


class ResidualNet(nn.Module):
    """Generic N-BEATS blocks with learned backcast and direct horizon forecast."""

    def __init__(self, width):
        super().__init__()
        self.blocks = nn.ModuleList(
            nn.Sequential(nn.Linear(width, 24), nn.ReLU(), nn.Linear(24, width + 1)) for _ in range(2)
        )

    def forward(self, x):
        forecast = 0.0
        for block in self.blocks:
            z = block(x)
            forecast = forecast + z[:, -1]
            x = x - z[:, :-1]
        return forecast


class LSTM(RandomWalk):
    kind = "lstm"

    def fit(self, fold):
        super().fit(fold)
        torch.manual_seed(42)
        torch.set_num_threads(1)
        width = fold.x.shape[1]
        self.net = ResidualNet(width) if self.kind == "nbeats" else SequenceNet(self.kind, width)
        opt = torch.optim.AdamW(self.net.parameters(), lr=0.012)
        x = torch.tensor(fold.x, dtype=torch.float32)
        y = torch.tensor(fold.y, dtype=torch.float32)
        for _ in range(10):
            opt.zero_grad()
            loss = nn.functional.smooth_l1_loss(self.net(x), y, beta=0.1)
            loss.backward()
            opt.step()
        return self

    def predict(self):
        with torch.no_grad():
            return float(self.net(torch.tensor(self.fold.now[None, :], dtype=torch.float32))[0])


class TCN(LSTM):
    kind = "tcn"


class NBEATS(LSTM):
    kind = "nbeats"
