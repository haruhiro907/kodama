"""文字列→実行→評価の時間順を管理する。手動の命令辞書を持たない。"""

from dataclasses import dataclass, field
from math import log, sqrt

from kodama.learning.linear import clip


@dataclass
class SocialMemory:
    count: int = 0
    value: float = 0.0
    cue: str = ""
    associations: dict[str, list[float]] = field(default_factory=dict)
    observations: dict[str, int] = field(default_factory=dict)
    pending_cue: str = ""
    executed_cue: str = ""
    executed_action: int | None = None

    def on_action(self, action: int) -> None:
        self.executed_cue = self.pending_cue
        self.executed_action = action
        self.pending_cue = ""

    def interaction(
        self, text: str, approval: float, care: float, last_action: int | None, mode: str
    ) -> tuple[float, float]:
        self.count += 1
        rate = 0.08 / (1 + self.count / 20.0)
        self.value = clip(self.value + rate * (approval - self.value), -1.0, 1.0)
        if mode == "legacy":
            self.cue = text[:32]
            if self.cue and last_action is not None:
                self._associate(self.cue, last_action, rate * approval)
        else:
            # 空の評価メッセージは直前に実行したcueへの評価。新cueは次の行動にだけ結び付く。
            if approval and self.executed_cue and self.executed_action is not None:
                delta = 0.15 * approval if mode == "reward" else 0.1
                self._associate(self.executed_cue, self.executed_action, delta)
                self.executed_cue = ""
            if text:
                self.cue = text[:32]
                self.pending_cue = self.cue
        return rate * (0.6 * approval + 0.4 * care), 0.1 * care

    def _associate(self, cue: str, action: int, delta: float) -> None:
        if cue in self.associations or len(self.associations) < 128:
            values = self.associations.setdefault(cue, [0.0] * 14)
            values[action] = clip(values[action] + delta, -1.0, 1.0)
            self.observations[cue] = self.observations.get(cue, 0) + 1

    def values(self, mode: str) -> tuple[list[float], float]:
        if self.cue in self.associations:
            count = self.observations.get(self.cue, 0)
            return self.associations[self.cue], 1 / sqrt(count + 1)
        if mode == "legacy" or not self.cue:
            return [0.0] * 14, 1.0

        # 文字bigramのJaccardで表層の類似性だけを移す。意味的な一般化とは呼ばない。
        def grams(text: str) -> set[str]:
            return {text[index : index + 2] for index in range(max(1, len(text) - 1))}

        query = grams(self.cue)
        weighted = [0.0] * 14
        total = 0.0
        for cue, values in self.associations.items():
            known = grams(cue)
            similarity = len(query & known) / max(1, len(query | known))
            if similarity >= 0.4:
                total += similarity
                weighted = [
                    value + similarity * known_value
                    for value, known_value in zip(weighted, values, strict=True)
                ]
        return ([value / total for value in weighted] if total else weighted), 1 / (1 + total)

    def entropy(self, mode: str) -> float:
        values, _ = self.values(mode)
        positive = [max(0.0, value) for value in values]
        total = sum(positive)
        return (
            -sum(value / total * log(value / total) for value in positive if value > 0)
            if total
            else log(14)
        )
