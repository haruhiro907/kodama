"""説明可能な線形Bandit/Q/SARSA。新生重みはすべて0。"""

from dataclasses import dataclass, field

FEATURE_COUNT = 10
ACTION_COUNT = 14


def clip(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


@dataclass
class LinearLearner:
    algorithm: str = "bandit"
    rate: float = 0.12
    retention: float = 1.0
    weights: list[list[float]] = field(
        default_factory=lambda: [[0.0] * FEATURE_COUNT for _ in range(ACTION_COUNT)]
    )
    visits: list[int] = field(default_factory=lambda: [0] * ACTION_COUNT)

    def predict(self, action: int, features: list[float]) -> float:
        return clip(
            sum(
                weight * value for weight, value in zip(self.weights[action], features, strict=True)
            ),
            -2.0,
            2.0,
        )

    def update(
        self,
        action: int,
        features: list[float],
        reward: float,
        bootstrap: float = 0.0,
        terminal: bool = False,
    ) -> float:
        """w_a←w_a+α clip(r+γQ'-Q) x/max(1,||x||²)。

        Banditはγ=0、Q/SARSAは呼出側が異なるQ'を与える。
        retention<1は過去の重みを減衰させ、変化への追従と忘却の交換条件を作る。
        """
        if self.algorithm == "fixed":
            return 0.0
        if self.retention < 1.0:
            self.weights = [[weight * self.retention for weight in row] for row in self.weights]
        future = 0.0 if terminal or self.algorithm == "bandit" else 0.9 * bootstrap
        target = clip(reward, -1.0, 1.0) + future
        prediction_error = clip(target - self.predict(action, features), -2.0, 2.0)
        norm = max(1.0, sum(value * value for value in features))
        self.weights[action] = [
            clip(weight + self.rate * prediction_error * value / norm, -3.0, 3.0)
            for weight, value in zip(self.weights[action], features, strict=True)
        ]
        self.visits[action] += 1
        return prediction_error
