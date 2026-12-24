"""既知の生理効果と、観測対象別に出生後に獲得する残差を分離する。"""

from dataclasses import dataclass, field
from math import sqrt

from kodama.core.contracts import Action, CreatureState
from kodama.homeostasis.dynamics import predict_effect
from kodama.world_model.transition import TransitionModel


@dataclass
class ResidualCell:
    count: int = 0
    mean: list[float] = field(default_factory=lambda: [0.0] * 7)
    variance: list[float] = field(default_factory=lambda: [0.0] * 7)

    def update(self, values: list[float]) -> None:
        self.count += 1
        rate = 1.0 if self.count == 1 else 0.15
        for index, value in enumerate(values):
            error = value - self.mean[index]
            self.mean[index] += rate * error
            self.variance[index] = (1 - rate) * (self.variance[index] + rate * error * error)


@dataclass
class AdaptiveTransitionModel(TransitionModel):
    context: str = ""
    cells: dict[str, ResidualCell] = field(default_factory=dict)

    def update(self, action: int, residual: list[float]) -> None:
        super().update(action, residual)
        key = f"{self.context}\x1f{action}"
        if key not in self.cells and len(self.cells) >= 128:
            del self.cells[next(iter(self.cells))]
        self.cells.setdefault(key, ResidualCell()).update(residual)

    def predict(self, state: CreatureState, action: Action) -> tuple[CreatureState, float]:
        from kodama.core.contracts import ACTION_INDEX

        nominal = predict_effect(state, action)
        cell = self.cells.get(f"{self.context}\x1f{ACTION_INDEX[action]}")
        if cell is None:
            return nominal, 0.2
        shrink = cell.count / (cell.count + 4)
        nominal.set_vector(
            [
                value + shrink * error
                for value, error in zip(nominal.vector(), cell.mean, strict=True)
            ]
        )
        uncertainty = sqrt(sum(cell.variance) / 7) + 0.1 / sqrt(cell.count + 1)
        return nominal, uncertainty
