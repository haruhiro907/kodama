"""Rustと共通のSplitMix64。選択用乱数を環境乱数から分離する。"""

from dataclasses import dataclass

MASK = (1 << 64) - 1
INCREMENT = 0x9E3779B97F4A7C15


@dataclass
class RandomStream:
    state: int

    @classmethod
    def seeded(cls, seed: int) -> "RandomStream":
        return cls(seed ^ INCREMENT)

    def unit(self) -> float:
        self.state = (self.state + INCREMENT) & MASK
        mixed = self.state
        mixed = ((mixed ^ (mixed >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        mixed = ((mixed ^ (mixed >> 27)) * 0x94D049BB133111EB) & MASK
        return ((mixed ^ (mixed >> 31)) >> 11) / float(1 << 53)
