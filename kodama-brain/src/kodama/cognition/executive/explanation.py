"""判断時の観測・尺度・競合の記録。個体自身の言語知識と分離する。"""

from pydantic import Field

from kodama.core.contracts import Action, Contract


class ExecutiveCandidate(Contract):
    action: Action
    benefit: float
    learned: float
    spontaneous: float
    memory: float
    information: float
    total: float
    uncertainty: float


class ExecutiveTrace(Contract):
    tick: int = Field(default=0, ge=0)
    observed_food: bool | None = None
    observation_reliability: float | None = Field(default=None, ge=0, le=1)
    resource_probability: float | None = Field(default=None, ge=0, le=1)
    urgent: bool = False
    trust: float = Field(default=0, ge=0, le=1)
    obedience: float = Field(default=0, ge=0, le=1)
    goal: str = ""
    goal_candidates: list[float] = Field(default_factory=list, max_length=4)
    selected: Action | None = None
    action_reason: str = "newborn_no_decision"
    candidates: list[ExecutiveCandidate] = Field(default_factory=list, max_length=14)
    excluded: list[Action] = Field(default_factory=list, max_length=14)
    instruction_id: int | None = None
    instruction_reason: str = "no_instruction"
    instruction_understanding: str = "UNKNOWN"
    instruction_execution: str = "PENDING"
