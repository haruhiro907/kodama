"""対角近似LinUCB。探索の不確実性と有界報酬平均を明示的に分ける。"""

from dataclasses import dataclass, field
from math import sqrt

from kodama.learning.linear import ACTION_COUNT, FEATURE_COUNT, clip


@dataclass
class DiagonalLinUCB:
    confidence: float = 0.15
    retention: float = 1.0
    precision: list[list[float]] = field(
        default_factory=lambda: [[1.0] * FEATURE_COUNT for _ in range(ACTION_COUNT)]
    )
    reward_sum: list[list[float]] = field(
        default_factory=lambda: [[0.0] * FEATURE_COUNT for _ in range(ACTION_COUNT)]
    )
    visits: list[int] = field(default_factory=lambda: [0] * ACTION_COUNT)

    def predict(self, action: int, features: list[float]) -> float:
        return clip(
            sum(
                total / precision * feature
                for total, precision, feature in zip(
                    self.reward_sum[action], self.precision[action], features, strict=True
                )
            ),
            -2.0,
            2.0,
        )

    def uncertainty(self, action: int, features: list[float]) -> float:
        return self.confidence * sqrt(
            sum(
                value * value / precision
                for value, precision in zip(features, self.precision[action], strict=True)
            )
        )

    def update(
        self,
        action: int,
        features: list[float],
        reward: float,
        bootstrap: float = 0.0,
        terminal: bool = False,
    ) -> float:
        """A_ii←ρA_ii+(1-ρ)+x_i², b_i←ρb_i+r x_i。対角近似でCPU負荷を抑える。"""
        error = reward - self.predict(action, features)
        for index, value in enumerate(features):
            self.precision[action][index] = (
                1.0 + self.retention * (self.precision[action][index] - 1.0) + value * value
            )
            self.reward_sum[action][index] = (
                self.retention * self.reward_sum[action][index] + clip(reward, -1.0, 1.0) * value
            )
        self.visits[action] += 1
        return error
