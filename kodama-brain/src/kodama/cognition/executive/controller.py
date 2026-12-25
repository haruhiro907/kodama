"""候補の尺度を整え、進行目的・指示・学習の競合を小さな責務へ分担する。"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from kodama.cognition.executive.arbitration import IntentArbitrator
from kodama.cognition.executive.commitment import ACTION_GOALS, GoalCommitment, primitive_need
from kodama.cognition.executive.explanation import ExecutiveCandidate, ExecutiveTrace
from kodama.cognition.goals import GOALS, need_values
from kodama.core.contracts import ACTION_INDEX, Action, CandidateScore, CreatureState
from kodama.homeostasis.dynamics import calculate_drive, emergency, predict_effect
from kodama.learning.adaptive_control import LearningControl
from kodama.memory.retrieval import RetrievalMemory, RetrievedEpisode
from kodama.perception.active import information_value, resource_estimate
from kodama.utility.action_selection import completed

if TYPE_CHECKING:
    from kodama.engine import CognitiveEngine

GOAL_FOCUS_WEIGHT = 0.45
UTILITY_SCALE = 1.0 + GOAL_FOCUS_WEIGHT


@dataclass
class ExecutiveController:
    goals: GoalCommitment = field(default_factory=GoalCommitment)
    instructions: IntentArbitrator = field(default_factory=IntentArbitrator)
    learning: LearningControl = field(default_factory=LearningControl)
    memory: RetrievalMemory = field(default_factory=RetrievalMemory)
    trace: ExecutiveTrace = field(default_factory=ExecutiveTrace)
    last_progress: float = 0.0
    primitive_progress: float = 0.0

    def choose(
        self, engine: "CognitiveEngine", scores: list[CandidateScore], excluded: list[Action]
    ) -> tuple[CandidateScore, list[CandidateScore]]:
        state = engine.runtime.state
        config = engine.config
        observation = engine.runtime.observation
        permitted = {item.action for item in scores}
        request = (
            self.instructions.consider(engine.cognition.grounding, state, config, permitted)
            if config.intent_arbitration
            else None
        )
        if config.acquisition_separation and request and request.identifier % 4 == 0:
            request.execution = "DEFERRED"
            request.reason = "safe_acquisition_opportunity"
            request = None
        requested = ACTION_GOALS.get(request.target) if request and request.target else None
        goal = self.goals.prepare(state, config.goal_commitment, requested)
        goal_index = GOALS.index(goal)
        needs = need_values(state)
        candidates = []
        adjusted = []
        for item in scores:
            nominal = predict_effect(state, item.action)
            predicted, uncertainty = engine.world.predict(state, item.action)
            if not config.use_world_model:
                predicted = nominal.model_copy()
            if config.adaptive_learning:
                # 推定残差が大きい/未経験のときは本能予測を壊さない。
                weight = max(0.0, min(0.75, 1 - 4 * uncertainty))
                predicted.set_vector(
                    [
                        a + weight * (b - a)
                        for a, b in zip(nominal.vector(), predicted.vector(), strict=True)
                    ]
                )
                homeostasis = calculate_drive(state, config.drive) - calculate_drive(
                    predicted, config.drive
                )
            else:
                homeostasis = item.homeostasis
            gate_confidence = 0.0
            gate_mean = None
            if config.learning_gate != "legacy":
                # Qは既知の生理利益と重複するので、この比較系では効果残差だけを利用する。
                predicted, gate_confidence, gate_mean = engine.learning_gate.predict(
                    state, observation.source_id or "", item.action, config.learning_gate
                )
                homeostasis = calculate_drive(state, config.drive) - calculate_drive(
                    predicted, config.drive
                )
            improvement = needs[goal_index] - need_values(predicted)[goal_index]
            benefit = (homeostasis + GOAL_FOCUS_WEIGHT * improvement) / UTILITY_SCALE
            learned = item.learned / UTILITY_SCALE
            if config.adaptive_learning:
                learned = self.learning.residual(
                    engine.learner.predict(ACTION_INDEX[item.action], state.features()),
                    engine.learner.visits[ACTION_INDEX[item.action]],
                )
            if config.learning_gate != "legacy":
                nominal_benefit = (
                    calculate_drive(state, config.drive)
                    - calculate_drive(nominal, config.drive)
                    + GOAL_FOCUS_WEIGHT * (needs[goal_index] - need_values(nominal)[goal_index])
                ) / UTILITY_SCALE
                learned = max(-0.5, min(0.5, benefit - nominal_benefit))
                benefit = nominal_benefit
            spontaneous = (
                item.curiosity + item.personality - item.cost - item.risk
            ) / UTILITY_SCALE
            memory = (
                self.memory.correction(state, observation.source_id or "", goal, item.action)
                if config.episodic_retrieval
                else 0.0
            )
            information = (
                information_value(engine.cognition.beliefs, observation, state)
                if config.active_perception and item.action == Action.EXPLORE
                else 0.0
            )
            total = benefit + learned + spontaneous + memory + information
            candidates.append(
                ExecutiveCandidate(
                    action=item.action,
                    benefit=benefit,
                    learned=learned,
                    spontaneous=spontaneous,
                    memory=memory,
                    information=information,
                    total=total,
                    uncertainty=uncertainty,
                )
            )
            clone = item.model_copy(deep=True)
            clone.homeostasis = benefit
            clone.learned = learned
            clone.social = 0.0
            clone.total = total
            clone.prediction.update(
                executive_benefit=benefit,
                executive_learned=learned,
                executive_memory=memory,
                executive_information=information,
            )
            if config.learning_gate != "legacy":
                clone.prediction.update(
                    learning_confidence=gate_confidence,
                    energy=predicted.energy - state.energy,
                    hunger=predicted.hunger - state.hunger,
                    fatigue=predicted.fatigue - state.fatigue,
                )
                if gate_mean is not None:
                    clone.prediction["effect_observed"] = gate_mean
            adjusted.append(clone)
        selected = max(enumerate(adjusted), key=lambda pair: (pair[1].total, pair[0]))[1]
        reason = "integrated_bounded_utility"
        if not config.goal_commitment and request is None:
            selected = engine.controller.choose(
                adjusted, state, config, engine.random, engine.runtime.last
            )
            reason = engine.controller.reason
        else:
            previous = next(
                (item for item in adjusted if item.action == engine.controller.active), None
            )
            # 固定時間ではなく、実際の進捗と次の物理利益で継続する。
            if (
                previous
                and self.primitive_progress > 0
                and not completed(previous.action, state)
                and not emergency(state)
                and previous.homeostasis > 0
                and self.goals.current
                and self.goals.current.failures == 0
            ):
                selected = previous
                reason = "continue_observed_progress"
            elif state.safe() and engine.random.unit() < config.exploration:
                # 有効な進行行動を壊さない場面だけ、有限候補内を探索する。
                selected = adjusted[
                    min(int(engine.random.unit() * len(adjusted)), len(adjusted) - 1)
                ]
                reason = "boundary_exploration"
            if emergency(state):
                selected = max(enumerate(adjusted), key=lambda pair: (pair[1].total, pair[0]))[1]
                reason = "emergency_override"
            if request and request.target in permitted and not emergency(state):
                selected = next(item for item in adjusted if item.action == request.target)
                reason = "accepted_experienced_instruction"
            active = engine.controller.active
            if active is not None and active != selected.action:
                if not emergency(state) and not completed(active, state):
                    engine.controller.unnecessary_interruptions += 1
                engine.controller.elapsed = 0
            engine.controller.active = selected.action
            engine.controller.elapsed += 1
            engine.controller.reason = reason
        probability, _ = resource_estimate(engine.cognition.beliefs, observation, state.tick)
        self.trace = ExecutiveTrace(
            tick=state.tick,
            observed_food=observation.food_available,
            observation_reliability=observation.reliability,
            resource_probability=probability,
            urgent=emergency(state),
            trust=state.trust,
            obedience=config.genome.obedience,
            goal=goal,
            goal_candidates=needs,
            selected=selected.action,
            action_reason=reason,
            candidates=candidates,
            excluded=excluded,
            instruction_id=request.identifier if request else None,
            instruction_reason=request.reason
            if request
            else self.instructions.queue[-1].reason
            if self.instructions.queue
            else "no_instruction",
            instruction_understanding=request.understanding
            if request
            else self.instructions.queue[-1].understanding
            if self.instructions.queue
            else "UNKNOWN",
            instruction_execution=request.execution
            if request
            else self.instructions.queue[-1].execution
            if self.instructions.queue
            else "PENDING",
        )
        return selected, adjusted

    def feedback(
        self,
        engine: "CognitiveEngine",
        before: CreatureState,
        action: Action,
        success: bool,
        predicted: list[float],
        source: str,
    ) -> None:
        after = engine.runtime.state
        self.last_progress = calculate_drive(before) - calculate_drive(after)
        self.primitive_progress = primitive_need(action, before) - primitive_need(action, after)
        self.goals.feedback(after, success)
        self.instructions.feedback(action, after, success)
        error = sum((a - b) ** 2 for a, b in zip(after.vector(), predicted, strict=True)) / 7
        self.learning.observe(error)
        if engine.config.episodic_retrieval:
            goal = self.goals.current.name if self.goals.current else ""
            self.memory.retain(
                RetrievedEpisode(
                    tick=after.tick,
                    source=source,
                    goal=goal,
                    action=action,
                    features=before.vector(),
                    outcome=[a - b for a, b in zip(after.vector(), before.vector(), strict=True)],
                    reward=max(-1, min(1, self.last_progress)),
                    error=min(1, error),
                    reliability=engine.runtime.observation.reliability,
                    success=success,
                ),
                engine.config.memory_strategy,
            )
            if success and action == Action.SLEEP and engine.config.memory_strategy == "sleep":
                self.memory.consolidate()

    def public(self) -> dict:
        return dict(
            trace=self.trace.model_dump(mode="json"),
            goal=self.goals.current.model_dump() if self.goals.current else None,
            suspended_goals=[item.model_dump() for item in self.goals.suspended],
            goal_events=[dict(item) for item in self.goals.events],
            goals_started=self.goals.started,
            goals_achieved=self.goals.achieved,
            goals_resumed=self.goals.resumed,
            instructions=self.instructions.public(),
            instruction_completed=self.instructions.completed,
            memory_records=len(self.memory.records),
            memory_seen=self.memory.seen,
            memory_merges=self.memory.merges,
            retrieval_queries=self.memory.queries,
            retrieval_hits=self.memory.hits,
            learning_observations=self.learning.observations,
        )
