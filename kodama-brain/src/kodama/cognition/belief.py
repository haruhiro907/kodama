"""観測だけから資源の信念を推定する。真値・未観測IDは受け取らない。"""

from dataclasses import dataclass, field
from math import exp


@dataclass
class ResourceBelief:
    positive: float = 0.0
    negative: float = 0.0
    observations: int = 0
    last_tick: int = 0
    contradictions: int = 0
    reliable: float = 3.0
    unreliable: float = 1.0
    last_signal: bool = False
    posterior: float | None = None

    def probability(self, tick: int) -> float | None:
        if self.posterior is None:
            return None
        return 0.5 + (self.posterior - 0.5) * exp(-max(0, tick - self.last_tick) / 12)

    def confidence(self, tick: int) -> float:
        mass = (self.positive + self.negative) * exp(-max(0, tick - self.last_tick) / 30)
        return mass / (mass + 2)

    def observe(self, signal: bool, tick: int, reliability: float = 0.75) -> None:
        previous = self.probability(tick)
        if previous is not None and (
            (previous > 0.65 and not signal) or (previous < 0.35 and signal)
        ):
            self.contradictions += 1
        prior = 0.5 if previous is None else previous
        calibration = self.reliable / (self.reliable + self.unreliable)
        accuracy = reliability if reliability >= 0.99 else 0.8 * reliability + 0.2 * calibration
        accuracy = max(0.5, min(0.99, accuracy))
        likelihood = accuracy if signal else 1 - accuracy
        self.posterior = (
            prior * likelihood / max(1e-12, prior * likelihood + (1 - prior) * (1 - likelihood))
        )
        decay = exp(-max(0, tick - self.last_tick) / 30)
        self.positive = min(64.0, self.positive * decay + reliability * float(signal))
        self.negative = min(64.0, self.negative * decay + reliability * float(not signal))
        self.last_tick = tick
        self.last_signal = signal
        self.observations += 1

    def outcome(self, food_confirmed: bool, tick: int) -> None:
        """実行ホストのeat結果で訂正。失敗原因を食料不足と断定しない弱い証拠。"""
        if self.last_signal == food_confirmed:
            self.reliable = min(64.0, self.reliable + 1)
        else:
            self.unreliable = min(64.0, self.unreliable + 1)
            self.contradictions += 1
        if food_confirmed:
            self.observe(True, tick, 0.99)
            self.positive = min(64.0, self.positive + 2)
        else:
            # 失敗は食料不存在の証明ではないため、確信だけを弱める。
            self.posterior = 0.5 if self.posterior is None else 0.5 + 0.5 * (self.posterior - 0.5)
            self.negative = min(64.0, self.negative + 0.5)
            self.last_tick = tick


@dataclass
class BeliefMemory:
    resources: dict[str, ResourceBelief] = field(default_factory=dict)

    def observe(
        self, source: str | None, available: bool, tick: int, reliability: float = 0.75
    ) -> None:
        if source is not None:
            if source not in self.resources and len(self.resources) >= 256:
                oldest = min(self.resources, key=lambda key: self.resources[key].last_tick)
                del self.resources[oldest]
            self.resources.setdefault(source, ResourceBelief()).observe(
                available, tick, reliability
            )

    def exploration_bonus(self, source: str | None, tick: int, available: bool) -> float:
        belief = self.resources.get(source or "")
        if belief is None or available:
            return 0.0
        probability = belief.probability(tick)
        # 否定観測と既知の資源履歴が矛盾する場合だけ再探索を促す。
        # 資源のない環境を無限に再探索する固定bonusは採用しない。
        return 0.12 * max(0.0, (probability or 0.5) - 0.5)
