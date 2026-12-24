"""進行中の行動・説明・診断値。学習パラメータと実行状態を分離する。"""

from pydantic import Field

from kodama.core.contracts import (
    Action,
    ActionIntent,
    Contract,
    CreatureState,
    DecisionExplanation,
    EngineEvent,
    Memorial,
    Observation,
)


class PendingAction(Contract):
    intent: ActionIntent
    before: CreatureState
    reward_before: CreatureState
    nominal: list[float] = Field(min_length=7, max_length=7)
    predicted: list[float] = Field(min_length=7, max_length=7)
    elapsed: float = Field(default=0.0, ge=0, le=100)


class TDTransition(Contract):
    action: int = Field(ge=0, lt=14)
    features: list[float] = Field(min_length=10, max_length=10)
    reward: float


class Diagnostics(Contract):
    completed: int = 0
    reward: float = 0.0
    nominal_mse: float = 0.0
    learned_mse: float = 0.0
    switches: int = 0
    action_counts: list[int] = Field(default_factory=lambda: [0] * 14, min_length=14, max_length=14)
    feedback_rejected: int = 0


class Runtime(Contract):
    state: CreatureState = Field(default_factory=CreatureState)
    observation: Observation = Field(default_factory=Observation)
    pending: PendingAction | None = None
    td: TDTransition | None = None
    sequence: int = Field(default=0, ge=0)
    decision_clock: float = Field(default=0.0, ge=0, le=1)
    last: Action | None = None
    last_ticks: list[int] = Field(default_factory=lambda: [0] * 14, min_length=14, max_length=14)
    explanation: DecisionExplanation = Field(default_factory=DecisionExplanation)
    events: list[EngineEvent] = Field(default_factory=list, max_length=128)
    memorial: Memorial | None = None
    death_emitted: bool = False
    diagnostics: Diagnostics = Field(default_factory=Diagnostics)

    def event(self, kind: str, detail: str) -> None:
        self.events = (self.events + [EngineEvent(tick=self.state.tick, kind=kind, detail=detail)])[
            -128:
        ]
