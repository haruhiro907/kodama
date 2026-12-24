"""UIとの公開契約。旧JSONのfield名を維持し、不正数値を境界で拒否する。"""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

Unit = Annotated[float, Field(ge=0, le=1, strict=True)]
Nonnegative = Annotated[float, Field(ge=0, strict=True)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Action(StrEnum):
    MOVE = "move"
    EXPLORE = "explore"
    EAT = "eat"
    SLEEP = "sleep"
    PLAY = "play"
    APPROACH = "approach"
    FLEE = "flee"
    RETURN_NEST = "return_nest"
    MOVE_NEST_FILE = "move_nest_file"
    GENERATE = "generate"
    EXCRETE = "excrete"
    REPORT = "report"
    REST = "rest"
    EXPORT_BONE = "export_bone"


ACTIONS = tuple(Action)
ACTION_INDEX = {action: index for index, action in enumerate(ACTIONS)}
PHYSIOLOGY = ("energy", "hunger", "fatigue", "boredom", "loneliness", "stress", "health")


class CreatureState(Contract):
    energy: Unit = 0.8
    hunger: Unit = 0.2
    fatigue: Unit = 0.15
    boredom: Unit = 0.25
    curiosity: Unit = 0.5
    loneliness: Unit = 0.2
    stress: Unit = 0.05
    health: Unit = 1.0
    trust: Unit = 0.5
    fear: Unit = 0.0
    age: Nonnegative = 0.0
    knowledge: int = Field(default=0, ge=0)
    memory_load: Unit = 0.0
    alive: bool = True
    tick: int = Field(default=0, ge=0)

    def vector(self) -> list[float]:
        return [getattr(self, field) for field in PHYSIOLOGY]

    def set_vector(self, values: list[float]) -> None:
        for field, value in zip(PHYSIOLOGY, values, strict=True):
            setattr(self, field, max(0.0, min(1.0, value)))

    def features(self) -> list[float]:
        return [
            1.0,
            self.energy,
            self.hunger,
            self.fatigue,
            self.boredom,
            self.loneliness,
            self.stress,
            self.trust,
            self.fear,
            self.memory_load,
        ]

    def safe(self) -> bool:
        return (
            self.alive
            and self.energy >= 0.15
            and self.hunger <= 0.85
            and self.fatigue <= 0.85
            and self.health >= 0.4
        )


class Observation(Contract):
    source_id: str | None = None
    food_available: bool = False
    reliability: Unit = 0.75
    user_present: bool = False
    file_changes: float = Field(default=0.0, ge=0, le=1e9)
    resource_load: Unit = 0.0
    security_warning: bool = False


class ActionIntent(Contract):
    id: str = Field(max_length=180)
    action: Action
    target_id: str | None = None
    duration: float = Field(default=1.0, gt=0, le=10)
    payload: dict[str, Any] | None = None


class ActionResult(Contract):
    intent_id: str
    success: bool
    effectiveness: Unit = 1.0


class UserInteraction(Contract):
    text: str = Field(default="", max_length=8192)
    approval: float = Field(default=0.0, ge=-1, le=1)
    care: Unit = 0.0


class AuthorizedText(Contract):
    source_id: str
    text: str = Field(max_length=32768)
    export_approved_terms: list[str] = Field(default_factory=list, max_length=256)


class EmotionState(Contract):
    joy: Unit
    fear: Unit
    boredom: Unit
    attachment: Unit
    reason: str


class CandidateScore(Contract):
    action: Action
    homeostasis: float
    learned: float
    curiosity: float
    personality: float
    social: float
    cost: float
    risk: float
    total: float
    prediction: dict[str, float] = Field(default_factory=dict)


class DecisionExplanation(Contract):
    tick: int = 0
    selected: Action | None = None
    reason: str = "新生個体。経験はまだない。"
    scores: list[CandidateScore] = Field(default_factory=list)
    rejected: list[Action] = Field(default_factory=list)
    controller_reason: str = ""


class EngineEvent(Contract):
    tick: int
    kind: str
    detail: str


class Memorial(Contract):
    version: int = 1
    age: float
    cause: str
    tick: int
