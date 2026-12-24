"""EWMA・移動窓・online-z。異常を感染判定とは呼ばない。"""

from dataclasses import dataclass, field
from math import sqrt


@dataclass
class AnomalyDetector:
    method: str = "ewma"
    count: int = 0
    mean: float = 0.0
    variance: float = 1.0
    score: float = 0.0
    alert: bool = False
    window: list[float] = field(default_factory=list)
    threshold: float = 4.0
    warmup: int = 20

    def observe(self, value: float, explicit: bool = False) -> bool:
        """更新前のz値で判定し、疑わしい観測で正常基準を汚染しない。"""
        if self.method == "window" and len(self.window) >= self.warmup:
            center = sum(self.window) / len(self.window)
            spread = sum((sample - center) ** 2 for sample in self.window) / (len(self.window) - 1)
        else:
            center = self.mean
            spread = (
                self.variance if self.method == "ewma" else self.variance / max(1, self.count - 1)
            )
        self.score = (
            abs(value - center) / sqrt(max(spread, 1.0)) if self.count >= self.warmup else 0.0
        )
        self.alert = explicit or self.score > self.threshold
        if not self.alert:
            error = value - self.mean
            if self.method == "ewma":
                if self.count == 0:
                    self.mean, self.variance = value, 1.0
                else:
                    self.mean += 0.08 * error
                    self.variance = 0.92 * (self.variance + 0.08 * error * error)
            elif self.method == "online_z":
                self.mean += error / (self.count + 1)
                self.variance += error * (value - self.mean)
            else:
                self.window = (self.window + [value])[-40:]
            self.count += 1
        return self.alert
