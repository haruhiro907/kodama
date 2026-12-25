"""進捗で終了を判定し、緊急割込み後に必要な目的だけを再開する。"""

from dataclasses import dataclass, field
from typing import Literal

from pydantic import Field

from kodama.cognition.goals import GOALS, need_values
from kodama.core.contracts import Action, Contract, CreatureState
from kodama.homeostasis.dynamics import emergency
from kodama.utility.action_selection import completed

GoalPhase = Literal["PROPOSED", "ACTIVE", "COMPLETED", "FAILED", "SUSPENDED", "ABANDONED"]
GOAL_ACTIONS = dict(
    zip(GOALS, [Action.EAT, Action.SLEEP, Action.PLAY, Action.APPROACH], strict=True)
)
ACTION_GOALS = {action: goal for goal, action in GOAL_ACTIONS.items()}


class GoalRecord(Contract):
    name: str = Field(pattern=r"^(nourish|recover|engage|social)$")
    phase: GoalPhase = "PROPOSED"
    started: int = Field(ge=0)
    initial_need: float = Field(ge=0, le=1)
    last_need: float = Field(ge=0, le=1)
    steps: int = Field(default=0, ge=0)
    progress: float = Field(default=0, ge=-1, le=1)
    failures: int = Field(default=0, ge=0)


def finished(goal: str, state: CreatureState) -> bool:
    return completed(GOAL_ACTIONS[goal], state)


def primitive_need(action: Action, state: CreatureState) -> float:
    """実行した基本行動の物理的な進捗。指示語の意味を定義するものではない。"""
    if action == Action.EAT:
        return max(state.hunger, 1 - state.energy)
    if action in (Action.SLEEP, Action.REST, Action.RETURN_NEST):
        return max(state.fatigue, 1 - state.energy)
    if action in (Action.PLAY, Action.EXPLORE, Action.MOVE):
        return state.boredom
    if action == Action.APPROACH:
        return state.loneliness
    return 0.0


@dataclass
class GoalCommitment:
    current: GoalRecord | None = None
    suspended: list[GoalRecord] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    started: int = 0
    achieved: int = 0
    resumed: int = 0
    abandoned: int = 0
    switches: int = 0
    successes_steps: list[int] = field(default_factory=list)

    def transition(self, goal: GoalRecord, phase: GoalPhase, tick: int, reason: str) -> None:
        goal.phase = phase
        self.events = (self.events + [dict(tick=tick, goal=goal.name, phase=phase, reason=reason)])[
            -32:
        ]

    def prepare(self, state: CreatureState, committed: bool, requested: str | None = None) -> str:
        needs = need_values(state)
        best = GOALS[max(range(4), key=lambda i: needs[i])]
        urgent = emergency(state)
        if urgent:
            best = "nourish" if state.energy < 0.15 or state.hunger > 0.88 else "recover"
        goal = self.current
        if goal and finished(goal.name, state):
            self.transition(goal, "COMPLETED", state.tick, "physical_completion")
            self.achieved += 1
            self.successes_steps = (self.successes_steps + [goal.steps])[-256:]
            self.current = None
        elif goal and urgent and goal.name != best:
            self.transition(goal, "SUSPENDED", state.tick, "physiological_emergency")
            self.suspended = (self.suspended + [goal])[-4:]
            self.current = None
        elif goal and (not committed or goal.failures >= 3 or requested and requested != goal.name):
            self.transition(
                goal,
                "FAILED" if goal.failures >= 3 else "ABANDONED",
                state.tick,
                "repeated_failure" if goal.failures >= 3 else "reconsidered_or_instruction",
            )
            self.abandoned += 1
            self.current = None
        if not urgent and self.current is None:
            while self.suspended:
                prior = self.suspended.pop()
                if (
                    not finished(prior.name, state)
                    and needs[GOALS.index(prior.name)] > 0.35
                    and (requested is None or requested == prior.name)
                ):
                    self.current = prior
                    self.transition(prior, "ACTIVE", state.tick, "resume_relevant_goal")
                    self.resumed += 1
                    break
                self.transition(prior, "ABANDONED", state.tick, "no_longer_needed")
                self.abandoned += 1
        if self.current and committed and not urgent:
            index = GOALS.index(self.current.name)
            # 別欲求が危険域へ近づいたら、進行中でも再評価する。
            if needs[GOALS.index(best)] > 0.78 and needs[GOALS.index(best)] - needs[index] > 0.25:
                self.transition(self.current, "SUSPENDED", state.tick, "competing_need")
                self.suspended = (self.suspended + [self.current])[-4:]
                self.current = None
        if self.current is None:
            name = requested if requested and not urgent else best
            need = needs[GOALS.index(name)]
            self.current = GoalRecord(
                name=name, started=state.tick, initial_need=need, last_need=need
            )
            self.transition(self.current, "PROPOSED", state.tick, "needs_or_understood_instruction")
            self.transition(self.current, "ACTIVE", state.tick, "adopted")
            self.started += 1
            self.switches += 1
        return self.current.name

    def feedback(self, state: CreatureState, success: bool) -> None:
        if self.current:
            goal = self.current
            need = need_values(state)[GOALS.index(goal.name)]
            goal.progress = goal.last_need - need
            goal.last_need = need
            goal.steps += 1
            goal.failures = 0 if success else goal.failures + 1
