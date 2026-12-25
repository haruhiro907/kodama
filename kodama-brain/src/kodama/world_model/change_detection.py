"""対象別の予測誤差を監視し、古いregimeと現在の学習を分離する。"""

from dataclasses import dataclass, field
from math import exp, sqrt

from kodama.core.contracts import ACTION_INDEX, Action, CreatureState
from kodama.homeostasis.dynamics import predict_effect
from kodama.world_model.adaptive import AdaptiveTransitionModel, ResidualCell
from kodama.world_model.transition import TransitionModel


@dataclass
class ChangeTrack:
    surprise: float = 0.0
    detections: int = 0
    last_tick: int = 0
    changed_tick: int = 0
    age: int = 0
    archived: ResidualCell | None = None


@dataclass
class ChangingTransitionModel(AdaptiveTransitionModel):
    tick: int = 0
    tracks: dict[str, ChangeTrack] = field(default_factory=dict)

    def update(self, action: int, residual: list[float]) -> None:
        TransitionModel.update(self, action, residual)
        key = f"{self.context}\x1f{action}"
        if key not in self.cells and len(self.cells) >= 128:
            oldest = min(self.tracks, key=lambda name: self.tracks[name].last_tick)
            self.cells.pop(oldest, None)
            self.tracks.pop(oldest, None)
        cell = self.cells.setdefault(key, ResidualCell())
        track = self.tracks.setdefault(key, ChangeTrack())
        error = sqrt(sum((a - b) ** 2 for a, b in zip(residual, cell.mean, strict=True)) / 7)
        if cell.count >= 4:
            track.surprise = max(0.0, track.surprise + error - 0.015)
        if track.surprise > 0.08:
            previous = track.archived
            track.archived = ResidualCell(cell.count, list(cell.mean), list(cell.variance))
            if (
                previous
                and sum((a - b) ** 2 for a, b in zip(residual, previous.mean, strict=True))
                < sum((a - b) ** 2 for a, b in zip(residual, cell.mean, strict=True)) * 0.5
            ):
                cell = ResidualCell(
                    min(previous.count, 8), list(previous.mean), list(previous.variance)
                )
            else:
                cell = ResidualCell()
            self.cells[key] = cell
            track.detections += 1
            track.changed_tick = self.tick
            track.age = 0
            track.surprise = 0.0
        rate = 1.0 if cell.count == 0 else 0.5 if track.age < 4 and track.detections else 0.15
        cell.count += 1
        for index, value in enumerate(residual):
            delta = value - cell.mean[index]
            cell.mean[index] += rate * delta
            cell.variance[index] = (1 - rate) * (cell.variance[index] + rate * delta * delta)
        track.last_tick = self.tick
        track.age += 1

    def predict(self, state: CreatureState, action: Action) -> tuple[CreatureState, float]:
        key = f"{self.context}\x1f{ACTION_INDEX[action]}"
        cell = self.cells.get(key)
        if cell is None:
            return predict_effect(state, action), 0.2
        track = self.tracks[key]
        freshness = exp(-max(0, state.tick - track.last_tick) / 128)
        shrink = cell.count / (cell.count + 4) * freshness
        nominal = predict_effect(state, action)
        nominal.set_vector(
            [a + shrink * b for a, b in zip(nominal.vector(), cell.mean, strict=True)]
        )
        return nominal, sqrt(sum(cell.variance) / 7) + 0.1 / sqrt(cell.count + 1) + 0.1 * (
            1 - freshness
        )
