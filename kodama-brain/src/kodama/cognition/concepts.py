"""経験した7生理値の変化から有限なprototypeを形成・併合する。"""

from dataclasses import dataclass, field
from math import sqrt


def distance(first: list[float], second: list[float]) -> float:
    return sqrt(sum((a - b) ** 2 for a, b in zip(first, second, strict=True)))


@dataclass
class Concept:
    identifier: int
    center: list[float]
    observations: int = 1
    actions: list[int] = field(default_factory=lambda: [0] * 14)


@dataclass
class ConceptMemory:
    clusters: list[Concept] = field(default_factory=list)
    next_identifier: int = 0
    observations: int = 0
    merges: int = 0
    aliases: dict[str, int] = field(default_factory=dict)

    def observe(self, outcome: list[float], action: int) -> int:
        self.observations += 1
        nearest = (
            min(self.clusters, key=lambda item: distance(item.center, outcome))
            if self.clusters
            else None
        )
        # 遠い経験を別clusterとして分割。生まれた時点では中心もラベルもない。
        if nearest is None or (
            distance(nearest.center, outcome) > 0.12 and len(self.clusters) < 32
        ):
            nearest = Concept(self.next_identifier, list(outcome))
            self.next_identifier += 1
            self.clusters.append(nearest)
        else:
            nearest.observations += 1
            rate = max(0.02, 1 / nearest.observations)
            nearest.center = [
                old + rate * (new - old) for old, new in zip(nearest.center, outcome, strict=True)
            ]
        nearest.actions[action] += 1
        return nearest.identifier

    def consolidate(self) -> None:
        """近い経験prototypeを統合する。IDの別名を残し、言語関連を捏造しない。"""
        for first in list(self.clusters):
            for second in list(self.clusters):
                if (
                    first.identifier >= second.identifier
                    or distance(first.center, second.center) >= 0.035
                ):
                    continue
                total = first.observations + second.observations
                first.center = [
                    (a * first.observations + b * second.observations) / total
                    for a, b in zip(first.center, second.center, strict=True)
                ]
                first.observations = total
                first.actions = [a + b for a, b in zip(first.actions, second.actions, strict=True)]
                self.aliases[str(second.identifier)] = first.identifier
                self.aliases = dict(list(self.aliases.items())[-64:])
                self.clusters.remove(second)
                self.merges += 1
                return
