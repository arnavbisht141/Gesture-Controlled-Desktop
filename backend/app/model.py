import torch
import torch.nn as nn


class GestureClassifier(nn.Module):
    def __init__(self, input_size=63, num_classes=5):
        super(GestureClassifier, self).__init__()

        self.network = nn.Sequential(
            nn.Linear(input_size, 128),
            nn.ReLU(),
            nn.Dropout(0.3),

            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(0.3),

            nn.Linear(64, num_classes)
        )

    def forward(self, x):
        return self.network(x)
