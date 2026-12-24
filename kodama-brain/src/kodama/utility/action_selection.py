"""継続・完了・中断を値評価から分離する。共通完了条件で不要中断を計測。"""

from dataclasses import dataclass

from kodama.config import CreatureConfig
from kodama.core.contracts import Action, CandidateScore, CreatureState
from kodama.core.random import RandomStream
from kodama.homeostasis.dynamics import emergency


def completed(action: Action, state: CreatureState) -> bool:
    if action == Action.EAT:
        return state.hunger <= 0.15 and state.energy >= 0.85
    if action == Action.SLEEP:
        return state.fatigue <= 0.15 and state.energy >= 0.85
    if action in (Action.REST, Action.RETURN_NEST):
        return state.fatigue <= 0.3 and state.energy >= 0.8
    if action in (Action.PLAY, Action.EXPLORE, Action.MOVE):
        return state.boredom <= 0.25
    if action == Action.APPROACH:
        return state.loneliness <= 0.2
    return True


@dataclass
class ActionController:
    active: Action | None = None
    elapsed: int = 0
    unnecessary_interruptions: int = 0
    reason: str = ""

    def choose(
        self,
        scores: list[CandidateScore],
        state: CreatureState,
        config: CreatureConfig,
        random: RandomStream,
        last: Action | None,
    ) -> CandidateScore:
        # Rustのmax_byと同じく、完全な同点なら後の候補を選ぶ。
        best = max(enumerate(scores), key=lambda pair: (pair[1].total, pair[0]))[1]
        previous = next((candidate for candidate in scores if candidate.action == last), None)
        self.reason = "最大utility"
        urgent = emergency(state)
        margin = config.hysteresis
        if config.controller == "adaptive":
            # 前行動の生理的利益が負になれば惰性を弱める。
            margin *= max(0.0, min(1.0, (previous.homeostasis if previous else 0.0) / 0.05))
        if previous and previous.total + margin >= best.total:
            best = previous
            self.reason = "ヒステリシス内のため継続"
        if (
            previous
            and not urgent
            and config.controller in ("minimum_duration", "completion", "options")
        ):
            needs_more = not completed(previous.action, state)
            inside_minimum = self.elapsed < config.minimum_duration
            hold = config.controller == "minimum_duration" and inside_minimum
            hold |= config.controller == "completion" and needs_more and previous.homeostasis > 0.0
            hold |= (
                config.controller == "options"
                and needs_more
                and inside_minimum
                and previous.homeostasis > 0.0
                and best.total - previous.total < 0.15
            )
            if hold:
                best = previous
                self.reason = "完了条件と最小継続期間を優先"
        # 緊急時は継続条件を解除。安全マスクで残った候補から必ず再選択する。
        if urgent and config.controller != "legacy":
            best = max(enumerate(scores), key=lambda pair: (pair[1].total, pair[0]))[1]
            self.reason = "生理的緊急事態のため継続を中断"
        elif state.safe() and random.unit() < config.exploration:
            index = min(int(random.unit() * len(scores)), len(scores) - 1)
            best = scores[index]
            self.reason = "有界なランダム探索"
        if self.active is not None and self.active != best.action:
            if not urgent and not completed(self.active, state):
                self.unnecessary_interruptions += 1
            self.elapsed = 0
        self.active = best.action
        self.elapsed += 1
        return best
