"""経験したcueだけを解釈し、理解と実行の状態を別軸で保持する。"""

from dataclasses import dataclass, field
from typing import Literal

from pydantic import Field

from kodama.config import CreatureConfig
from kodama.core.contracts import ACTIONS, Action, Contract, CreatureState
from kodama.homeostasis.dynamics import emergency
from kodama.social.context_grounding import ContextGrounding, character_grams, physiological_context
from kodama.utility.action_selection import completed


class Instruction(Contract):
    identifier: int = Field(ge=1)
    cue: str = Field(max_length=64)
    tick: int = Field(ge=0)
    understanding: Literal["UNKNOWN", "AMBIGUOUS", "UNDERSTOOD"] = "UNKNOWN"
    execution: Literal["PENDING", "ACCEPTED", "DEFERRED", "DECLINED", "BLOCKED", "COMPLETED"] = (
        "PENDING"
    )
    target: Action | None = None
    confidence: float = Field(default=0, ge=0, le=1)
    reason: str = "unobserved"
    attempts: int = Field(default=0, ge=0)


def interpret(
    memory: ContextGrounding, text: str, state: CreatureState
) -> tuple[Action | None, float, Literal["UNKNOWN", "AMBIGUOUS", "UNDERSTOOD"]]:
    values, _, _ = memory.infer(text, state)
    positive = sorted(enumerate(values), key=lambda pair: pair[1], reverse=True)
    top = positive[0][1]
    if top <= 0:
        return None, 0.0, "UNKNOWN"
    margin = max(0.0, (top - max(0.0, positive[1][1])) / top)
    if margin < 0.25:
        return None, 0.0, "AMBIGUOUS"
    count = 0.0
    context = physiological_context(state)
    grams = character_grams(text)
    for key, item in memory.associations.items():
        known_context, cue = key.split("\x1f", 1)
        known = character_grams(cue)
        similarity = 1.0 if cue == text else len(grams & known) / max(1, len(grams | known))
        if similarity >= 0.4:
            count += (
                item.visits[positive[0][0]] * similarity * (1 if context == known_context else 0.1)
            )
    confidence = margin * count / (count + 4)
    return ACTIONS[positive[0][0]], confidence, "UNDERSTOOD" if confidence >= 0.5 else "AMBIGUOUS"


@dataclass
class IntentArbitrator:
    queue: list[Instruction] = field(default_factory=list)
    sequence: int = 0
    completed: int = 0
    replaced: int = 0

    def receive(self, text: str, tick: int) -> None:
        self.sequence += 1
        if len(self.queue) >= 4:
            self.replaced += 1
        self.queue = (
            self.queue + [Instruction(identifier=self.sequence, cue=text[:64], tick=tick)]
        )[-4:]

    def consider(
        self,
        memory: ContextGrounding,
        state: CreatureState,
        config: CreatureConfig,
        permitted: set[Action],
    ) -> Instruction | None:
        for item in self.queue:
            if item.execution in ["DECLINED", "BLOCKED", "COMPLETED"]:
                continue
            if state.tick - item.tick > 48:
                item.execution = "DECLINED"
                item.reason = "expired"
                continue
            item.target, item.confidence, item.understanding = interpret(memory, item.cue, state)
            if item.understanding != "UNDERSTOOD":
                item.execution = "DEFERRED"
                item.reason = (
                    "request_clarification"
                    if item.understanding == "AMBIGUOUS"
                    else "no_acquired_association"
                )
                continue
            if item.target not in permitted:
                item.execution = "DEFERRED" if emergency(state) else "BLOCKED"
                item.reason = (
                    "physiological_conflict" if emergency(state) else "safety_or_feasibility"
                )
                continue
            if emergency(state):
                item.execution = "DEFERRED"
                item.reason = "life_maintenance_first"
                continue
            cooperation = 0.65 * state.trust + 0.35 * config.genome.obedience
            if cooperation < 0.55:
                item.execution = "DECLINED"
                item.reason = "trust_and_individual_preference"
                continue
            if max(state.hunger, state.fatigue, 1 - state.energy) > 0.78:
                item.execution = "DEFERRED"
                item.reason = "urgent_need_approaching"
                continue
            item.execution = "ACCEPTED"
            item.reason = "experienced_confident_feasible_cooperation"
            return item
        return None

    def feedback(self, action: Action, state: CreatureState, success: bool) -> None:
        for item in self.queue:
            if item.execution == "ACCEPTED" and item.target == action:
                item.attempts += 1
                if success and completed(action, state):
                    item.execution = "COMPLETED"
                    item.reason = "observed_physical_completion"
                    self.completed += 1
                elif item.attempts >= 8 and not success:
                    item.execution = "DECLINED"
                    item.reason = "repeated_execution_failure"
                break

    def public(self) -> list[dict]:
        return [item.model_dump(exclude={"cue"}) for item in self.queue]
