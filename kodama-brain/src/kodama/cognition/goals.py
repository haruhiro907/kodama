"""目的Utilityと基本行動を分離し、目的内TDと可変長SMDPを出生後に学ぶ。"""

from dataclasses import dataclass, field

from kodama.core.contracts import ACTION_INDEX, Action, CandidateScore, CreatureState
from kodama.homeostasis.dynamics import emergency
from kodama.world_model.transition import TransitionModel

GOALS = ("nourish", "recover", "engage", "social")


def need_values(state: CreatureState) -> list[float]:
    return [max(state.hunger, 1 - state.energy), state.fatigue, state.boredom, state.loneliness]


def goal_complete(goal: str, state: CreatureState) -> bool:
    if goal == "nourish":
        return state.hunger <= 0.25 and state.energy >= 0.75
    if goal == "recover":
        return state.fatigue <= 0.25
    if goal == "engage":
        return state.boredom <= 0.25
    return state.loneliness <= 0.2


@dataclass
class GoalPlanner:
    active: str = ""
    steps: int = 0
    elapsed: float = 0.0
    discounted_reward: float = 0.0
    option_start: str = ""
    previous_key: str = ""
    previous_action: int | None = None
    last_primitive: int = 14
    plan_values: dict[str, list[float]] = field(default_factory=dict)
    option_values: dict[str, list[float]] = field(default_factory=dict)
    visits: dict[str, int] = field(default_factory=dict)
    started: int = 0
    achieved: int = 0
    failed: int = 0
    actions_to_success: list[int] = field(default_factory=list)
    option_updates: int = 0
    reason: str = ""

    def context(self, state: CreatureState, food: bool) -> str:
        return f"{int(food)}:{int(state.energy < 0.35)}:{int(state.fatigue > 0.65)}"

    def finish(self, state: CreatureState, context: str, terminal: bool = False) -> None:
        if not self.active:
            return
        success = goal_complete(self.active, state)
        self.achieved += success
        self.failed += not success
        if success:
            self.actions_to_success = (self.actions_to_success + [self.steps])[-256:]
        values = self.option_values.setdefault(self.option_start, [0.0] * 4)
        next_values = self.option_values.get(context, [0.0] * 4)
        target = self.discounted_reward + (
            0.0 if terminal else 0.9**self.elapsed * max(next_values)
        )
        index = GOALS.index(self.active)
        values[index] += 0.15 * (target - values[index])
        self.option_updates += 1
        self.active = ""
        self.previous_key = ""
        self.previous_action = None

    def prepare(
        self, scores: list[CandidateScore], state: CreatureState, food: bool, world: TransitionModel
    ) -> list[CandidateScore]:
        context = self.context(state, food)
        needs = need_values(state)
        option = self.option_values.get(context, [0.0] * 4)
        utility = [value + 0.15 * learned for value, learned in zip(needs, option, strict=True)]
        best = max(range(4), key=lambda index: utility[index])
        urgent = emergency(state)
        if urgent:
            best = 0 if state.energy < 0.2 and food else 1 if state.fatigue > 0.8 else best
        should_finish = bool(self.active) and (
            goal_complete(self.active, state)
            or self.steps >= 8
            or (
                GOALS[best] != self.active
                and (urgent or utility[best] - utility[GOALS.index(self.active)] > 0.22)
            )
        )
        if should_finish:
            self.finish(state, context)
        if not self.active:
            self.active = GOALS[best]
            self.started += 1
            self.steps = 0
            self.elapsed = 0.0
            self.discounted_reward = 0.0
            self.option_start = context
        key = f"{self.active}:{context}:{self.last_primitive}"
        plan = self.plan_values.get(key, [0.0] * 14)
        result = []
        goal_index = GOALS.index(self.active)
        for candidate in scores:
            predicted, _ = world.predict(state, candidate.action)
            improvement = needs[goal_index] - need_values(predicted)[goal_index]
            bonus = 0.45 * improvement + 0.15 * plan[ACTION_INDEX[candidate.action]]
            if self.active == "nourish" and not food and candidate.action == Action.EXPLORE:
                bonus += 0.04
            item = candidate.model_copy(deep=True)
            item.total += bonus
            item.prediction["goal_bonus"] = bonus
            result.append(item)
        self.reason = f"goal={self.active};duration={self.steps};SMDP_updates={self.option_updates}"
        return result

    def selected(self, action: Action, state: CreatureState, food: bool) -> None:
        self.previous_key = f"{self.active}:{self.context(state, food)}:{self.last_primitive}"
        self.previous_action = ACTION_INDEX[action]

    def feedback(self, state: CreatureState, food: bool, reward: float, elapsed: float) -> None:
        if self.previous_action is None or not self.active:
            return
        self.discounted_reward += 0.9**self.elapsed * reward
        self.elapsed += elapsed
        self.steps += 1
        next_key = f"{self.active}:{self.context(state, food)}:{self.previous_action}"
        done = goal_complete(self.active, state) or not state.alive
        bootstrap = 0.0 if done else max(self.plan_values.get(next_key, [0.0] * 14))
        values = self.plan_values.setdefault(self.previous_key, [0.0] * 14)
        action = self.previous_action
        values[action] += 0.15 * (reward + 0.9 * bootstrap - values[action])
        self.visits[self.previous_key] = self.visits.get(self.previous_key, 0) + 1
        self.last_primitive = action
        self.previous_action = None
        if done:
            self.finish(state, self.context(state, food), not state.alive)
