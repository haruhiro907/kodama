"""誕生後の誤差と訪問数に基づく有界な残差利用。事前学習重みを持たない。"""

from dataclasses import dataclass
from math import sqrt


@dataclass
class LearningControl:
    observations: int = 0
    error_ema: float = 0.0
    last_error: float = 0.0

    def observe(self, error: float) -> None:
        self.observations += 1
        self.last_error = error
        rate = 1.0 if self.observations == 1 else 0.1
        self.error_ema += rate * (error - self.error_ema)

    def residual(self, value: float, visits: int) -> float:
        # サンプルの少ない値と誤差の大きい時期の学習干渉を抑える。
        confidence = visits / (visits + 16)
        stability = 1 / (1 + 10 * sqrt(max(0, self.error_ema)))
        return 0.04 * confidence * stability * max(-1.0, min(1.0, value))
