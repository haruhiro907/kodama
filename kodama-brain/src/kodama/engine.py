"""公開APIと認知モジュールの調停。OS・ファイル・ネットワーク操作を行わない。"""

from math import ceil, isfinite
from typing import Any

from kodama.cognition.development import CognitiveDevelopment
from kodama.cognition.executive.controller import ExecutiveController
from kodama.config import CreatureConfig
from kodama.core.contracts import (
    ACTION_INDEX,
    Action,
    ActionIntent,
    ActionResult,
    AuthorizedText,
    CreatureState,
    DecisionExplanation,
    EmotionState,
    Observation,
    UserInteraction,
)
from kodama.core.random import RandomStream
from kodama.core.runtime import Runtime
from kodama.homeostasis.dynamics import metabolize
from kodama.immune.detector import AnomalyDetector
from kodama.language.character_model import CharacterModel
from kodama.learning.context_gate import ContextLearningGate
from kodama.learning.experience import apply_feedback
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner, clip
from kodama.lifecycle.identity import LifeIdentity, LifePhase
from kodama.memory.episodic import Memory
from kodama.safety.policy import allowed
from kodama.social.grounding import SocialMemory
from kodama.utility.action_selection import ActionController
from kodama.utility.evaluator import evaluate_candidates
from kodama.world_model.adaptive import AdaptiveTransitionModel
from kodama.world_model.change_detection import ChangingTransitionModel
from kodama.world_model.transition import TransitionModel


class CognitiveEngine:
    """未学習の個体を構成し、各モジュールの公開契約をまとめる。"""

    def __init__(self, config: CreatureConfig | None = None):
        self.config = (
            CreatureConfig.model_validate(config.model_dump())
            if config
            else CreatureConfig.seeded()
        )
        self.runtime = Runtime()
        self.random = RandomStream.seeded(self.config.seed)
        algorithm = (
            "fixed"
            if self.config.model in ("kce0", "kce1")
            else "bandit"
            if self.config.model == "kce2"
            else self.config.algorithm
        )
        self.learner: LinearLearner | DiagonalLinUCB = (
            DiagonalLinUCB(retention=self.config.learning_retention)
            if algorithm == "lin_ucb"
            else LinearLearner(
                algorithm, self.config.genome.learning_rate, self.config.learning_retention
            )
        )
        self.world: TransitionModel = (
            ChangingTransitionModel()
            if self.config.change_detection
            else AdaptiveTransitionModel()
            if self.config.adaptive_world
            else TransitionModel()
        )
        self.memory = Memory(self.config.genome.memory_capacity)
        self.language = CharacterModel(
            mode=self.config.language_mode, replacement=self.config.vocabulary_replacement
        )
        self.social = SocialMemory()
        self.immune = AnomalyDetector(self.config.detector)
        self.controller = ActionController()
        self.executive = ExecutiveController()
        self.learning_gate = ContextLearningGate()
        self.executive.memory.capacity = min(256, self.config.genome.memory_capacity)
        self.executive.memory.random = RandomStream.seeded(self.config.seed ^ 0x4B434534)
        self.cognition = CognitiveDevelopment(
            LifeIdentity(
                instance_id=self.config.instance_id,
                origin=self.config.purpose,
                phase=LifePhase.RESEARCH
                if self.config.purpose == "research"
                else LifePhase.NEWBORN,
            )
        )

    @classmethod
    def initialize(cls, config: CreatureConfig) -> "CognitiveEngine":
        return cls(config)

    @classmethod
    def birth(cls, config: CreatureConfig | None = None) -> "CognitiveEngine":
        """知識・snapshotを受け取らない新生API。個体IDの一意性はホストが管理。"""
        config = config if config is not None else CreatureConfig.seeded()
        if not isinstance(config, CreatureConfig):
            raise ValueError("birthは設定だけを受け取る。snapshotはrestoreで扱う")
        if config.purpose != "production":
            raise ValueError("研究個体はcreate_researchから生成する")
        return cls(config)

    @classmethod
    def create_research(cls, config: CreatureConfig) -> "CognitiveEngine":
        values = config.model_dump()
        values["purpose"] = "research"
        return cls(CreatureConfig.model_validate(values))

    @classmethod
    def restore(
        cls,
        data: bytes,
        config: CreatureConfig,
        *,
        deceased_ids: frozenset[str] = frozenset(),
        allow_legacy: bool = False,
    ) -> "CognitiveEngine":
        from kodama.lifecycle.factory import restore_existing

        return restore_existing(data, config, deceased_ids=deceased_ids, allow_legacy=allow_legacy)

    @classmethod
    def restore_research(cls, data: bytes, config: CreatureConfig) -> "CognitiveEngine":
        from kodama.lifecycle.factory import restore_existing

        return restore_existing(data, config, research=True)

    def get_cognition(self) -> dict[str, Any]:
        return self.cognition.audit() | dict(
            vocabulary=len(self.language.vocabulary()),
            experience_memories=len(self.memory.episodes),
            action_learning_observations=sum(self.learner.visits),
            world_learning_observations=sum(self.world.count),
        )

    def get_executive(self) -> dict[str, Any]:
        """意思決定時に記録した診断を返す。cueや原文は含めない。"""
        return self.executive.public()

    def learn_bone(self, source_id: str, bone: dict[str, Any]) -> None:
        from kodama.lifecycle.inheritance import bone_as_text

        self._require_alive()
        self.ingest_text(bone_as_text(source_id, bone))

    def observe(self, observation: Observation) -> None:
        observation = Observation.model_validate(observation.model_dump())
        self._require_alive()
        if (
            observation.source_id is not None
            and observation.source_id not in self.config.readable_ids
        ):
            raise ValueError("許可されていない観測対象")
        self.cognition.life.experience()
        if self.config.belief_policy:
            self.cognition.beliefs.observe(
                observation.source_id,
                observation.food_available,
                self.runtime.state.tick,
                observation.reliability,
            )
        if isinstance(self.world, AdaptiveTransitionModel):
            self.world.context = observation.source_id or ""
        if isinstance(self.world, ChangingTransitionModel):
            self.world.tick = self.runtime.state.tick
        alert = self.immune.observe(observation.file_changes, observation.security_warning)
        self.runtime.state.fear = 0.8 if alert else self.runtime.state.fear * 0.9
        self.runtime.observation = observation.model_copy()
        self.memory.sense(
            f"alert={str(alert).lower()};user={str(observation.user_present).lower()}"
        )

    def _scores(self):
        runtime = self.runtime
        scores, rejected = evaluate_candidates(
            self.config,
            runtime.state,
            runtime.observation,
            self.learner,
            self.world,
            self.social,
            runtime.diagnostics.action_counts,
            runtime.last,
            runtime.last_ticks,
            self.immune.alert,
            bool(self.language.approved),
        )
        return scores, rejected

    def tick(self, delta_time: float) -> list[ActionIntent]:
        """時間経過→死亡判定→結果待ち→候補評価→安全なintentの順で進める。"""
        if isinstance(delta_time, bool) or not isfinite(delta_time) or not 0 <= delta_time <= 10:
            raise ValueError("delta_timeは0–10の有限秒数")
        runtime = self.runtime
        if not runtime.state.alive or delta_time == 0:
            return []
        self.cognition.life.experience()
        runtime.decision_clock = min(1.0, runtime.decision_clock + delta_time)
        reward_before = runtime.state.model_copy()
        divisions = ceil(delta_time / 0.25)
        for _ in range(divisions):
            metabolize(runtime.state, delta_time / divisions, self.config.genome.metabolism_rate)
        runtime.state.age += delta_time
        runtime.state.tick += 1
        if runtime.state.age >= self.config.genome.lifespan:
            return self._die("lifespan")
        if runtime.state.health <= 0.001:
            return self._die("health")
        if runtime.pending is not None:
            runtime.pending.elapsed += delta_time
            if runtime.pending.elapsed < 4.0:
                return []
            self.feedback(
                ActionResult(intent_id=runtime.pending.intent.id, success=False, effectiveness=0.0)
            )
            runtime.event("action_timeout", "外部実行レイヤーから4秒間応答がない")
        if runtime.decision_clock + 1e-9 < 1.0:
            return []
        runtime.decision_clock = 0.0
        from kodama.cognition.decision import choose_intent

        return choose_intent(self, reward_before)

    def feedback(self, result: ActionResult) -> None:
        self._require_alive()
        result = ActionResult.model_validate(result.model_dump())
        pending = self.runtime.pending
        # Q bootstrapは行動結果反映後の状態を用いる。候補の安全マスクは同じ関数を使う。
        next_values = []
        if isinstance(self.learner, LinearLearner) and self.learner.algorithm == "q_learning":
            from kodama.homeostasis.dynamics import apply_effect

            future = self.runtime.state.model_copy()
            if self.runtime.pending and self.runtime.pending.intent.id == result.intent_id:
                apply_effect(
                    self.runtime.state,
                    self.runtime.pending.intent.action,
                    result.effectiveness if result.success else 0.0,
                )
                candidates, _ = self._scores()
                next_values = [
                    self.learner.predict(
                        ACTION_INDEX[candidate.action], self.runtime.state.features()
                    )
                    for candidate in candidates
                ]
                self.runtime.state = future
        if (
            isinstance(self.world, AdaptiveTransitionModel)
            and pending
            and pending.intent.id == result.intent_id
        ):
            self.world.context = self.cognition.pending_source
        if isinstance(self.world, ChangingTransitionModel):
            self.world.tick = self.runtime.state.tick
        apply_feedback(
            self.runtime,
            result,
            self.config,
            self.learner,
            self.world,
            self.memory,
            self.social,
            next_values,
        )
        if isinstance(self.world, AdaptiveTransitionModel):
            self.world.context = self.runtime.observation.source_id or ""
        if pending is not None:
            if self.config.learning_gate != "legacy":
                self.learning_gate.observe(
                    self.cognition.pending_source,
                    pending.intent.action,
                    result.effectiveness,
                    result.success,
                    self.runtime.state.tick,
                )
            self.cognition.feedback(
                self.config,
                pending.before,
                self.runtime.state,
                pending.intent.action,
                result.success,
                result.effectiveness,
                self.runtime.observation,
                self.learner,
                max(1.0, pending.elapsed),
            )
            if self.config.executive_policy:
                self.executive.feedback(
                    self,
                    pending.before,
                    pending.intent.action,
                    result.success,
                    pending.predicted,
                    self.cognition.pending_source,
                )

    def interact(self, interaction: UserInteraction) -> None:
        self._require_alive()
        interaction = UserInteraction.model_validate(interaction.model_dump())
        if len(interaction.text.encode()) > 8192:
            raise ValueError("interactionが大きすぎる")
        self.cognition.life.experience()
        if self.config.executive_policy and self.config.intent_arbitration and interaction.text:
            self.executive.instructions.receive(interaction.text, self.runtime.state.tick)
        if self.config.executive_policy and interaction.approval and self.executive.memory.records:
            last_record = self.executive.memory.records[-1]
            if self.runtime.state.tick - last_record.tick <= 8:
                last_record.approval = interaction.approval
        if self.config.context_grounding:
            if interaction.approval:
                self.cognition.grounding.evaluate(interaction.approval, self.runtime.state)
            if interaction.text:
                self.cognition.grounding.instruction(interaction.text)
        last = ACTION_INDEX[self.runtime.last] if self.runtime.last else None
        trust_delta, loneliness_delta = self.social.interaction(
            interaction.text,
            interaction.approval,
            interaction.care,
            last,
            self.config.grounding_mode,
        )
        self.runtime.state.trust = clip(self.runtime.state.trust + trust_delta, 0.0, 1.0)
        self.runtime.state.loneliness = max(0.0, self.runtime.state.loneliness - loneliness_delta)
        self.runtime.event("social_update", "社会的反応と文字列の関連を更新した。cueは非公開。")

    def ingest_text(self, input: AuthorizedText) -> None:
        self._require_alive()
        input = AuthorizedText.model_validate(input.model_dump())
        if (
            input.source_id not in self.config.readable_ids
            or len(input.text.encode()) > 32768
            or any(len(term.encode()) > 128 for term in input.export_approved_terms)
        ):
            raise ValueError("未許可または容量超過の文章")
        self.cognition.life.experience()
        novelty = self.language.ingest(input.text, input.export_approved_terms)
        self.runtime.state.knowledge = len(self.language.vocabulary())
        self.runtime.state.curiosity = clip(
            0.9 * self.runtime.state.curiosity + 0.1 * novelty, 0.0, 1.0
        )
        self.runtime.event("learning", "ローカル文章の統計的関連を更新した")

    def get_state(self) -> CreatureState:
        return self.runtime.state.model_copy()

    def get_explanation(self) -> DecisionExplanation:
        return self.runtime.explanation.model_copy(deep=True)

    def get_emotion(self) -> EmotionState:
        state = self.runtime.state
        return EmotionState(
            joy=clip(state.energy * (1 - state.stress) * (1 - state.boredom), 0.0, 1.0),
            fear=state.fear,
            boredom=state.boredom,
            attachment=state.trust * (1 - state.loneliness),
            reason=f"energy={state.energy:.3f};stress={state.stress:.3f};loneliness={state.loneliness:.3f};social_count={self.social.count}",
        )

    def _intent(self, action: Action) -> ActionIntent:
        from kodama.persistence.exports import create_intent

        return create_intent(self.runtime, self.config, action, self.language, self.memory)

    def _die(self, cause: str) -> list[ActionIntent]:
        from kodama.lifecycle.death import finish_life

        self.cognition.life.phase = LifePhase.DECEASED
        if self.config.goal_policy:
            self.cognition.goals.finish(
                self.runtime.state,
                self.cognition.goals.context(
                    self.runtime.state, self.runtime.observation.food_available
                ),
                terminal=True,
            )
        return finish_life(
            self.runtime, self.learner, cause, bool(self.config.nest_ids), self._intent
        )

    def _require_alive(self) -> None:
        if not self.runtime.state.alive:
            raise ValueError("死亡した個体は行動・学習しない")

    def bone(self) -> dict[str, Any]:
        return self.language.safe_export()

    def drain_events(self):
        events = self.runtime.events
        self.runtime.events = []
        return events

    def allowed(self, action: Action, target: str | None = None) -> bool:
        return allowed(
            action,
            target,
            self.config,
            self.runtime.state,
            self.runtime.observation,
            self.immune.alert,
            bool(self.language.approved),
        )

    def save(self) -> bytes:
        from kodama.persistence.snapshot import save_snapshot

        return save_snapshot(self)

    def load(self, data: bytes) -> None:
        from kodama.persistence.snapshot import load_snapshot

        self._require_alive()
        restored = load_snapshot(data, self.config)
        self.__dict__.update(restored.__dict__)
