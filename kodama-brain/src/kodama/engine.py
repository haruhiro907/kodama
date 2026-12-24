"""公開APIと認知モジュールの調停。OS・ファイル・ネットワーク操作を行わない。"""

from math import ceil, isfinite
from typing import Any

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
from kodama.core.runtime import PendingAction, Runtime
from kodama.homeostasis.dynamics import metabolize, predict_effect
from kodama.immune.detector import AnomalyDetector
from kodama.language.character_model import CharacterModel
from kodama.learning.experience import apply_feedback
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner, clip
from kodama.memory.episodic import Memory
from kodama.safety.policy import allowed
from kodama.social.grounding import SocialMemory
from kodama.utility.action_selection import ActionController
from kodama.utility.evaluator import evaluate_candidates
from kodama.world_model.planner import rescore_with_planning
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
        self.world = TransitionModel()
        self.memory = Memory(self.config.genome.memory_capacity)
        self.language = CharacterModel(
            mode=self.config.language_mode, replacement=self.config.vocabulary_replacement
        )
        self.social = SocialMemory()
        self.immune = AnomalyDetector(self.config.detector)
        self.controller = ActionController()

    @classmethod
    def initialize(cls, config: CreatureConfig) -> "CognitiveEngine":
        return cls(config)

    def observe(self, observation: Observation) -> None:
        observation = Observation.model_validate(observation.model_dump())
        self._require_alive()
        if (
            observation.source_id is not None
            and observation.source_id not in self.config.readable_ids
        ):
            raise ValueError("許可されていない観測対象")
        alert = self.immune.observe(observation.file_changes, observation.security_warning)
        self.runtime.state.fear = 0.8 if alert else self.runtime.state.fear * 0.9
        self.runtime.observation = observation.model_copy()
        self.memory.sense(
            f"alert={str(alert).lower()};user={str(observation.user_present).lower()}"
        )

    def _scores(self):
        runtime = self.runtime
        return evaluate_candidates(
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

    def tick(self, delta_time: float) -> list[ActionIntent]:
        """時間経過→死亡判定→結果待ち→候補評価→安全なintentの順で進める。"""
        if isinstance(delta_time, bool) or not isfinite(delta_time) or not 0 <= delta_time <= 10:
            raise ValueError("delta_timeは0–10の有限秒数")
        runtime = self.runtime
        if not runtime.state.alive or delta_time == 0:
            return []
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
        scores, rejected = self._scores()
        scores = rescore_with_planning(
            scores, runtime.state, self.config, self.world, runtime.observation
        )
        selected = self.controller.choose(
            scores, runtime.state, self.config, self.random, runtime.last
        )
        if runtime.td is not None:
            transition = runtime.td
            self.learner.update(
                transition.action,
                transition.features,
                transition.reward,
                self.learner.predict(ACTION_INDEX[selected.action], runtime.state.features()),
            )
            runtime.td = None
        intent = self._intent(selected.action)
        nominal = predict_effect(runtime.state, selected.action).vector()
        predicted, _ = self.world.predict(runtime.state, selected.action)
        runtime.pending = PendingAction(
            intent=intent,
            before=runtime.state.model_copy(),
            reward_before=reward_before,
            nominal=nominal,
            predicted=predicted.vector(),
        )
        self.memory.working = ACTION_INDEX[selected.action]
        runtime.explanation = DecisionExplanation(
            tick=runtime.state.tick,
            selected=selected.action,
            reason=f"生理的利益={selected.homeostasis:.4f}、学習価値={selected.learned:.4f}、予測不確実性罰則={selected.risk:.4f}",
            scores=scores,
            rejected=rejected,
            controller_reason=self.controller.reason,
        )
        return [intent.model_copy(deep=True)]

    def feedback(self, result: ActionResult) -> None:
        result = ActionResult.model_validate(result.model_dump())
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

    def interact(self, interaction: UserInteraction) -> None:
        self._require_alive()
        interaction = UserInteraction.model_validate(interaction.model_dump())
        if len(interaction.text.encode()) > 8192:
            raise ValueError("interactionが大きすぎる")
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

        restored = load_snapshot(data, self.config)
        self.__dict__.update(restored.__dict__)
