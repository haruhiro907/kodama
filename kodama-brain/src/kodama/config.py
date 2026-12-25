"""遺伝子・本能・実験条件を定義する。学習済み知識は設定に含めない。"""

from typing import Literal

from pydantic import ConfigDict, Field, model_validator

from kodama.core.contracts import Contract, Unit
from kodama.core.random import RandomStream


class Genome(Contract):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    curiosity: Unit
    playfulness: Unit
    sociability: Unit
    obedience: Unit
    bravery: Unit
    caution: Unit
    laziness: Unit
    intelligence_potential: Unit
    learning_rate: Unit = 0.12
    adaptability: Unit
    memory_capacity: int = Field(default=128, ge=1, le=4096)
    metabolism_rate: float = Field(ge=0.1, le=3)
    lifespan: float = Field(default=2000.0, ge=1, le=1e9)
    appearance_seed: int = Field(ge=0, le=2**64 - 1)

    @classmethod
    def seeded(cls, seed: int) -> "Genome":
        random = RandomStream.seeded(seed)
        traits = {
            name: 0.2 + 0.6 * random.unit()
            for name in (
                "curiosity",
                "playfulness",
                "sociability",
                "obedience",
                "bravery",
                "caution",
                "laziness",
                "intelligence_potential",
                "adaptability",
            )
        }
        return cls.model_validate(
            {
                **traits,
                "metabolism_rate": 0.8 + (0.2 + 0.6 * random.unit()) * 0.4,
                "appearance_seed": seed,
            }
        )


class CreatureConfig(Contract):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    instance_id: str = Field(default="kodama-0000000000000001", pattern=r"^[A-Za-z0-9_-]{1,128}$")
    seed: int = Field(default=1, ge=0, le=2**64 - 1)
    model: Literal[
        "kce0", "kce1", "kce2", "kce3", "kce4", "kce5", "kce6", "kce7", "kce8", "kce9", "kce10"
    ] = "kce5"
    algorithm: Literal["fixed", "bandit", "q_learning", "sarsa", "lin_ucb"] = "bandit"
    drive: Literal["quadratic", "nonlinear", "urgent"] = "quadratic"
    genome: Genome = Field(default_factory=lambda: Genome.seeded(1))
    readable_ids: frozenset[str] = Field(default_factory=frozenset, max_length=256)
    nest_ids: frozenset[str] = Field(default_factory=frozenset, max_length=256)
    exploration: Unit = 0.04
    hysteresis: float = Field(default=0.025, ge=0, le=0.5)
    consolidate_during_sleep: bool = True
    controller: Literal[
        "legacy", "adaptive", "minimum_duration", "completion", "options", "switch_cost"
    ] = "legacy"
    minimum_duration: int = Field(default=2, ge=1, le=8)
    planning_horizon: Literal[1, 3, 5] = 1
    learning_retention: float = Field(default=1.0, gt=0, le=1)
    detector: Literal["ewma", "window", "online_z"] = "ewma"
    language_mode: Literal["legacy", "ppm"] = "legacy"
    grounding_mode: Literal["legacy", "reward", "cooccurrence"] = "legacy"
    purpose: Literal["production", "research"] = "production"
    goal_policy: bool = False
    belief_policy: bool = False
    context_grounding: bool = False
    concept_learning: bool = False
    sleep_replay: bool = False
    adaptive_world: bool = False
    adaptive_horizon: bool = False
    vocabulary_replacement: bool = False
    use_world_model: bool = True
    use_curiosity: bool = True
    executive_policy: bool = False
    goal_commitment: bool = False
    intent_arbitration: bool = False
    change_detection: bool = False
    adaptive_learning: bool = False
    episodic_retrieval: bool = False
    active_perception: bool = False
    learning_gate: Literal["legacy", "fixed", "bounded", "shrink", "uncertainty", "context"] = (
        "legacy"
    )
    reward_mode: Literal["legacy", "action_progress", "goal", "potential"] = "legacy"
    acquisition_separation: bool = False
    memory_strategy: Literal[
        "fifo", "lru", "frequency", "importance", "reservoir", "diversity", "sleep"
    ] = "importance"

    @model_validator(mode="after")
    def validate_authorization(self) -> "CreatureConfig":
        if (
            self.goal_commitment
            or self.intent_arbitration
            or self.adaptive_learning
            or self.episodic_retrieval
            or self.active_perception
            or self.learning_gate != "legacy"
            or self.acquisition_separation
        ) and not self.executive_policy:
            raise ValueError("v0.4調停機構にはExecutiveを有効にする")
        if self.intent_arbitration and not self.context_grounding:
            raise ValueError("指示仲裁には経験に基づく文脈接地が必要")
        if self.acquisition_separation and not self.intent_arbitration:
            raise ValueError("獲得利用分離には指示仲裁を有効にする")
        if self.readable_ids & self.nest_ids:
            raise ValueError("読み取りIDとNest IDは分離する")
        for target in self.readable_ids | self.nest_ids:
            if not target or len(target) > 128 or "/" in target or "\\" in target or target == "..":
                raise ValueError("対象にはパスではなくopaque IDを使う")
        return self

    @classmethod
    def seeded(cls, seed: int = 1, **changes: object) -> "CreatureConfig":
        values = {"instance_id": f"kodama-{seed:016x}", "seed": seed, "genome": Genome.seeded(seed)}
        values.update(changes)
        return cls.model_validate(values)
