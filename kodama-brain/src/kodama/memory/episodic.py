"""有限の感覚・作業・エピソード記憶。重要度による忘却と睡眠統合を担当。"""

from dataclasses import dataclass, field
from math import log1p


@dataclass
class Episode:
    tick: int
    action: int
    reward: float
    novelty: float
    count: int = 1


@dataclass
class Memory:
    capacity: int = 128
    sensory: list[str] = field(default_factory=list)
    working: int | None = None
    episodes: list[Episode] = field(default_factory=list)
    discarded: int = 0

    def sense(self, description: str) -> None:
        self.sensory = (self.sensory + [description[:128]])[-8:]

    def remember(self, episode: Episode) -> None:
        self.episodes.append(episode)
        self.consolidate(False)

    def consolidate(self, sleep: bool) -> None:
        """頻度・新規性・報酬・経過時間から保持対象を選ぶ。原文は保存しない。"""
        if sleep:
            merged: list[Episode] = []
            for episode in self.episodes:
                previous = merged[-1] if merged else None
                if (
                    previous
                    and previous.action == episode.action
                    and abs(previous.reward - episode.reward) < 0.02
                ):
                    previous.reward = (
                        previous.reward * previous.count + episode.reward * episode.count
                    ) / (previous.count + episode.count)
                    previous.count += episode.count
                    previous.tick = episode.tick
                    self.discarded += 1
                else:
                    merged.append(episode)
            self.episodes = merged
        while len(self.episodes) > self.capacity:
            current_tick = self.episodes[-1].tick

            def importance(episode: Episode, current_tick: int = current_tick) -> float:
                return (
                    abs(episode.reward)
                    + episode.novelty
                    + 0.1 * log1p(episode.count)
                    + 1 / (1 + max(0, current_tick - episode.tick))
                )

            weakest = min(
                range(len(self.episodes)), key=lambda index: importance(self.episodes[index])
            )
            self.episodes.pop(weakest)
            self.discarded += 1

    def load_ratio(self) -> float:
        return len(self.episodes) / self.capacity
