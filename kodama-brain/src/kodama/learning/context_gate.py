"""実行結果から効果係数を学び、本能の有界残差として利用する。"""

from dataclasses import dataclass, field
from math import isfinite

from kodama.core.contracts import ACTION_INDEX, Action, CreatureState
from kodama.homeostasis.dynamics import apply_effect


@dataclass
class EffectEvidence:
    count: int = 0
    mean: float = 0.0
    variance: float = 0.0
    error: float = 0.0
    success: float = 0.0
    last_tick: int = 0
    revisions: int = 0

    def observe(self, effect: float, success: bool, tick: int) -> None:
        """EMAは変化後も更新。確信度は校正確率ではなく利用量の代理値。"""
        error = effect - self.mean
        changed = self.count >= 4 and abs(error) > 0.6
        rate = 1.0 if self.count == 0 else 0.5 if changed else 0.2
        self.revisions += changed
        self.count += 1
        self.mean += rate * error
        self.variance = (1 - rate) * (self.variance + rate * error * error)
        self.error += rate * (error * error - self.error)
        self.success += rate * (float(success) - self.success)
        self.last_tick = tick


@dataclass
class ContextLearningGate:
    cells: dict[str, EffectEvidence] = field(default_factory=dict)
    observations: int = 0

    def key(self, source: str, action: Action) -> str:
        return f"{source}\x1f{ACTION_INDEX[action]}"

    def observe(self, source: str, action: Action, effect: float, success: bool, tick: int) -> None:
        key = self.key(source, action)
        if key not in self.cells and len(self.cells) >= 128:
            del self.cells[min(self.cells, key=lambda k: self.cells[k].last_tick)]
        self.cells.setdefault(key, EffectEvidence()).observe(
            effect if success else 0, success, tick
        )
        self.observations += 1

    def predict(self, state: CreatureState, source: str, action: Action, mode: str):
        """未観測はNone。本能の係数1と観測値0を区別して補間する。"""
        cell = self.cells.get(self.key(source, action))
        prediction = state.model_copy()
        if cell is None:
            apply_effect(prediction, action)
            return prediction, 0.0, None
        support = cell.count / (cell.count + 4)
        uncertainty = 1 / (1 + 4 * cell.variance)
        freshness = 2 ** (-max(0, state.tick - cell.last_tick) / 1024)
        confidence = {
            "fixed": 0.5,
            "bounded": 1.0,
            "shrink": support,
            "uncertainty": support * uncertainty,
            "context": support * uncertainty * freshness / (1 + cell.error),
        }[mode]
        # 失敗を「知らない」と混同しない。成功率0も有益な反証である。
        factor = 1 + confidence * (cell.mean - 1)
        apply_effect(prediction, action, max(0, min(1, factor)))
        return prediction, confidence, cell.mean

    def validate(self, sources: frozenset[str], tick: int, newborn: bool) -> None:
        if len(self.cells) > 128 or not 0 <= self.observations <= 10**12:
            raise ValueError("学習ゲート容量/回数")
        if newborn and (self.cells or self.observations):
            raise ValueError("新生に学習済みゲート")
        for key, cell in self.cells.items():
            parts = key.split("\x1f")
            if (
                len(parts) != 2
                or parts[0] not in sources | {""}
                or parts[1] not in {str(i) for i in range(14)}
            ):
                raise ValueError("学習ゲート対象")
            if (
                not 1 <= cell.count <= self.observations
                or not 0 <= cell.last_tick <= tick
                or not 0 <= cell.revisions <= cell.count
                or any(
                    not isfinite(v) or not 0 <= v <= 1
                    for v in [cell.mean, cell.variance, cell.error, cell.success]
                )
            ):
                raise ValueError("学習ゲート数値")
