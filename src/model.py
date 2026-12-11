"""The MLP of the main study (manuscript Section 4.5): layers of 64 and 32 units with
ReLU and a two-unit output, on a clip's precomputed combined vector. The sizes are kept
from the preliminary study. The SVM and Random Forest come from scikit-learn (see
``training.py``); the learned selector's network is in ``selector_mil.py``."""

from torch import nn


class EngagementMLP(nn.Module):
    def __init__(self, input_dim):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64), nn.ReLU(),
            nn.Linear(64, 32), nn.ReLU(),
            nn.Linear(32, 2),
        )

    def forward(self, x):
        return self.net(x)
