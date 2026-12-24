"""本能効果に対するオンライン残差平均と分散。未観測を既知と扱わない。"""

from dataclasses import dataclass, field
from math import sqrt

from kodama.core.contracts import ACTION_INDEX, Action, CreatureState
from kodama.homeostasis.dynamics import predict_effect


@dataclass
class TransitionModel:
    count: list[int] = field(default_factory=lambda: [0] * 14)
    mean: list[list[float]] = field(default_factory=lambda: [[0.0] * 7 for _ in range(14)])
    m2: list[list[float]] = field(default_factory=lambda: [[0.0] * 7 for _ in range(14)])

    def update(self, action: int, residual: list[float]) -> None:
        self.count[action] += 1
        observations = self.count[action]
        for index, value in enumerate(residual):
            error = value - self.mean[action][index]
            self.mean[action][index] += error / observations
            self.m2[action][index] += error * (value - self.mean[action][index])

    def correction(self, action: int) -> tuple[list[float], float]:
        observations = self.count[action]
        shrinkage = observations / (observations + 8.0)
        correction = [value * shrinkage for value in self.mean[action]]
        uncertainty = (
            (sqrt(sum(self.m2[action]) / (7 * (observations - 1))) + 0.1 / sqrt(observations + 1))
            if observations > 1
            else 0.2
        )
        return correction, uncertainty

    def predict(self, state: CreatureState, action: Action) -> tuple[CreatureState, float]:
        nominal = predict_effect(state, action)
        correction, uncertainty = self.correction(ACTION_INDEX[action])
        nominal.set_vector(
            [value + error for value, error in zip(nominal.vector(), correction, strict=True)]
        )
        return nominal, uncertainty
