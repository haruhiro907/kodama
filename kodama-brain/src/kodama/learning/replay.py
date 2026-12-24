"""生涯中の有限経験だけを睡眠時に再活性化する。事前の訓練データは使わない。"""

from dataclasses import dataclass, field

from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner


@dataclass
class ReplayExperience:
    action: int
    features: list[float]
    reward: float


@dataclass
class ReplayMemory:
    records: list[ReplayExperience] = field(default_factory=list)
    updates: int = 0
    sleeps: int = 0

    def remember(self, action: int, features: list[float], reward: float) -> None:
        self.records = (self.records + [ReplayExperience(action, list(features), reward)])[-32:]

    def consolidate(self, learner: LinearLearner | DiagonalLinUCB) -> None:
        """4件の再生。古い好みの保持と反転後の干渉を実験で分けて評価する。"""
        if not self.records or isinstance(learner, LinearLearner) and learner.algorithm != "bandit":
            return
        self.sleeps += 1
        indices = sorted(
            {0, len(self.records) // 3, 2 * len(self.records) // 3, len(self.records) - 1}
        )
        for index in indices:
            record = self.records[index]
            learner.update(record.action, record.features, record.reward)
            self.updates += 1
