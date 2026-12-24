"""新しい認知機構のフックを集約し、旧互換モードの数値を変えない。"""

from dataclasses import dataclass, field

from kodama.cognition.belief import BeliefMemory
from kodama.cognition.concepts import ConceptMemory
from kodama.cognition.goals import GoalPlanner
from kodama.config import CreatureConfig
from kodama.core.contracts import ACTION_INDEX, Action, CandidateScore, CreatureState, Observation
from kodama.homeostasis.dynamics import calculate_drive
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner
from kodama.learning.replay import ReplayMemory
from kodama.lifecycle.identity import LifeIdentity
from kodama.social.context_grounding import ContextGrounding
from kodama.world_model.transition import TransitionModel


@dataclass
class CognitiveDevelopment:
    life: LifeIdentity
    beliefs: BeliefMemory = field(default_factory=BeliefMemory)
    goals: GoalPlanner = field(default_factory=GoalPlanner)
    grounding: ContextGrounding = field(default_factory=ContextGrounding)
    concepts: ConceptMemory = field(default_factory=ConceptMemory)
    replay: ReplayMemory = field(default_factory=ReplayMemory)
    horizon_used: int = 1
    pending_source: str = ""

    def prepare(
        self,
        scores: list[CandidateScore],
        config: CreatureConfig,
        state: CreatureState,
        observation: Observation,
        world: TransitionModel,
    ) -> list[CandidateScore]:
        if config.goal_policy:
            scores = self.goals.prepare(scores, state, observation.food_available, world)
        values, confidence, _ = (
            self.grounding.infer(self.grounding.cue, state)
            if config.context_grounding
            else ([0.0] * 14, 0.0, 0.0)
        )
        result = []
        for candidate in scores:
            item = candidate.model_copy(deep=True)
            if config.belief_policy:
                bonus = (
                    self.beliefs.exploration_bonus(
                        observation.source_id, state.tick, observation.food_available
                    )
                    if item.action == Action.EXPLORE
                    else 0.0
                )
                resource = self.beliefs.resources.get(observation.source_id or "")
                if item.action == Action.EAT and resource:
                    probability = resource.probability(state.tick)
                    bonus -= 0.08 * (1 - probability) if probability is not None else 0.0
                bonus *= min(1.0, max(0.0, (max(state.hunger, 1 - state.energy) - 0.25) / 0.35))
                item.prediction["belief_bonus"] = bonus
                item.total += bonus
            if config.context_grounding:
                bonus = (
                    0.25
                    * state.trust
                    * values[ACTION_INDEX[item.action]]
                    * (0.5 + 0.5 * confidence)
                )
                item.prediction["grounding_bonus"] = bonus
                item.total += bonus
            result.append(item)
        return result

    def feedback(
        self,
        config: CreatureConfig,
        before: CreatureState,
        after: CreatureState,
        action: Action,
        success: bool,
        effectiveness: float,
        observation: Observation,
        learner: LinearLearner | DiagonalLinUCB,
        elapsed: float,
    ) -> None:
        self.life.experience()
        index = ACTION_INDEX[action]
        reward = calculate_drive(before) - calculate_drive(after)
        if config.belief_policy and action == Action.EAT and observation.source_id:
            belief = self.beliefs.resources.get(observation.source_id)
            if belief:
                belief.outcome(success and effectiveness > 0, after.tick)
        if config.goal_policy:
            self.goals.feedback(after, observation.food_available, reward, elapsed)
        concept = None
        if config.concept_learning:
            concept = self.concepts.observe(
                [a - b for a, b in zip(after.vector(), before.vector(), strict=True)], index
            )
        if config.context_grounding:
            self.grounding.executed_action(index, before, after, concept)
        if config.sleep_replay:
            self.replay.remember(index, before.features(), reward)
            if success and action == Action.SLEEP:
                self.replay.consolidate(learner)
        if success and action == Action.SLEEP and config.concept_learning:
            self.concepts.consolidate()

    def audit(self) -> dict:
        """内容そのものを公開せず、知識量と目的・信念の診断を返す。"""
        return dict(
            life=self.life.model_dump(mode="json"),
            belief_sources=len(self.beliefs.resources),
            belief_contradictions=sum(
                item.contradictions for item in self.beliefs.resources.values()
            ),
            goal=self.goals.active,
            goals_started=self.goals.started,
            goals_achieved=self.goals.achieved,
            goals_failed=self.goals.failed,
            goal_steps=list(self.goals.actions_to_success),
            plan_entries=len(self.goals.plan_values),
            option_updates=self.goals.option_updates,
            grounding_entries=len(self.grounding.associations),
            grounding_updates=self.grounding.updates,
            concepts=len(self.concepts.clusters),
            concept_observations=self.concepts.observations,
            replay_records=len(self.replay.records),
            replay_updates=self.replay.updates,
            planning_horizon=self.horizon_used,
        )
