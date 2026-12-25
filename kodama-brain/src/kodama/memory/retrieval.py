"""有限な経験検索と保持。元文章を保持せず、鮮度・一致度・結果を利用する。"""

from dataclasses import dataclass, field
from math import exp, sqrt
from typing import Literal

from pydantic import Field

from kodama.core.contracts import Action, Contract, CreatureState
from kodama.core.random import RandomStream

MemoryStrategy = Literal[
    "fifo", "lru", "frequency", "importance", "reservoir", "diversity", "sleep"
]


class RetrievedEpisode(Contract):
    tick: int = Field(ge=0)
    source: str = Field(max_length=128)
    goal: str = Field(max_length=16)
    action: Action
    features: list[float] = Field(min_length=7, max_length=7)
    outcome: list[float] = Field(min_length=7, max_length=7)
    reward: float = Field(ge=-1, le=1)
    error: float = Field(ge=0, le=1)
    reliability: float = Field(ge=0, le=1)
    success: bool
    approval: float = Field(default=0, ge=-1, le=1)
    count: int = Field(default=1, ge=1)
    used: int = Field(default=0, ge=0)
    last_used: int = Field(default=0, ge=0)


def similarity(first: list[float], second: list[float]) -> float:
    return max(0.0, 1 - sqrt(sum((a - b) ** 2 for a, b in zip(first, second, strict=True)) / 7))


@dataclass
class RetrievalMemory:
    capacity: int = 128
    records: list[RetrievedEpisode] = field(default_factory=list)
    seen: int = 0
    discarded: int = 0
    merges: int = 0
    queries: int = 0
    hits: int = 0
    random: RandomStream = field(default_factory=lambda: RandomStream.seeded(1))

    def retain(self, item: RetrievedEpisode, strategy: MemoryStrategy) -> None:
        self.seen += 1
        if strategy == "reservoir" and len(self.records) >= self.capacity:
            index = int(self.random.unit() * self.seen)
            if index < self.capacity:
                self.records[index] = item
            self.discarded += 1
            return
        self.records.append(item)
        if len(self.records) <= self.capacity:
            return
        if strategy == "fifo":
            victim = 0
        elif strategy == "lru":
            victim = min(
                range(len(self.records)),
                key=lambda i: self.records[i].last_used or self.records[i].tick,
            )
        elif strategy == "frequency":
            victim = min(
                range(len(self.records)), key=lambda i: self.records[i].count + self.records[i].used
            )
        elif strategy == "diversity":
            victim = min(
                range(len(self.records)),
                key=lambda i: (
                    self.importance(self.records[i], item.tick)
                    + 0.5
                    * (
                        1
                        - max(
                            (
                                similarity(self.records[i].features, other.features)
                                for j, other in enumerate(self.records)
                                if i != j
                                and self.records[i].source == other.source
                                and self.records[i].action == other.action
                            ),
                            default=0.0,
                        )
                    )
                ),
            )
        else:
            victim = min(
                range(len(self.records)), key=lambda i: self.importance(self.records[i], item.tick)
            )
        self.records.pop(victim)
        self.discarded += 1

    def importance(self, item: RetrievedEpisode, tick: int) -> float:
        return (
            abs(item.reward)
            + sqrt(item.error)
            + 0.05 * min(10, item.count + item.used)
            + 0.2 * exp(-max(0, tick - item.tick) / 128)
        )

    def consolidate(self) -> None:
        merged: list[RetrievedEpisode] = []
        for item in self.records:
            prior = next(
                (
                    other
                    for other in reversed(merged)
                    if other.source == item.source
                    and other.action == item.action
                    and other.goal == item.goal
                    and other.success == item.success
                    and similarity(other.features, item.features) > 0.98
                    and abs(other.reward - item.reward) < 0.05
                ),
                None,
            )
            if prior:
                total = prior.count + item.count
                prior.outcome = [
                    (a * prior.count + b * item.count) / total
                    for a, b in zip(prior.outcome, item.outcome, strict=True)
                ]
                prior.count = total
                prior.tick = max(prior.tick, item.tick)
                self.merges += 1
            else:
                merged.append(item)
        self.records = merged

    def retrieve(
        self, state: CreatureState, source: str, goal: str, action: Action
    ) -> list[tuple[float, RetrievedEpisode]]:
        self.queries += 1
        ranked = []
        for item in self.records:
            if item.source != source or item.action != action:
                continue
            match = similarity(state.vector(), item.features)
            if match < 0.8:
                continue
            weight = (
                match
                * item.reliability
                * exp(-max(0, state.tick - item.tick) / 128)
                * (1 if item.goal == goal else 0.5)
            )
            ranked.append((weight, item))
        selected = sorted(ranked, key=lambda pair: pair[0], reverse=True)[:8]
        self.hits += bool(selected)
        for _, item in selected:
            item.used += 1
            item.last_used = state.tick
        return selected

    def correction(self, state: CreatureState, source: str, goal: str, action: Action) -> float:
        matches = self.retrieve(state, source, goal, action)
        mass = sum(weight for weight, _ in matches)
        if len(matches) < 2 or mass < 0.5:
            return 0.0
        mean = (
            sum(weight * (item.reward - 0.05 * float(not item.success)) for weight, item in matches)
            / mass
        )
        return 0.04 * max(-1.0, min(1.0, mean)) * mass / (mass + 4)
