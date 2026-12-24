"""Utilityの各加算項を返す。安全制約はスコアではなく候補除外として適用。"""

from math import sqrt

from kodama.config import CreatureConfig
from kodama.core.contracts import (
    ACTION_INDEX,
    ACTIONS,
    Action,
    CandidateScore,
    CreatureState,
    Observation,
)
from kodama.homeostasis.dynamics import calculate_drive, predict_effect
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner
from kodama.safety.policy import allowed, physiological_allowed, target_for
from kodama.social.grounding import SocialMemory
from kodama.world_model.transition import TransitionModel


def evaluate_candidates(
    config: CreatureConfig,
    state: CreatureState,
    observation: Observation,
    learner: LinearLearner | DiagonalLinUCB,
    world: TransitionModel,
    social_memory: SocialMemory,
    action_counts: list[int],
    last: Action | None,
    last_ticks: list[int],
    alert: bool,
    approved: bool,
) -> tuple[list[CandidateScore], list[Action]]:
    scores = []
    rejected = []
    genome = config.genome
    grounded, _ = social_memory.values(config.grounding_mode)
    for action in ACTIONS:
        permitted = allowed(
            action,
            target_for(action, config, observation),
            config,
            state,
            observation,
            alert,
            approved,
        )
        if (
            action == Action.EXPORT_BONE
            or not permitted
            or not physiological_allowed(action, state)
        ):
            rejected.append(action)
            continue
        index = ACTION_INDEX[action]
        nominal = predict_effect(state, action)
        prediction, uncertainty = world.predict(state, action)
        use_world = config.use_world_model and config.model not in ("kce0", "kce1", "kce2", "kce3")
        adjusted = prediction if use_world else nominal
        if config.model == "kce0":
            homeostasis = {
                Action.EAT: 0.75 * state.hunger,
                Action.SLEEP: 0.75 * state.fatigue,
                Action.PLAY: 0.5 * state.boredom,
                Action.APPROACH: 0.4 * state.loneliness,
                Action.REST: 0.2 * (1 - state.energy),
            }.get(action, 0.02)
        else:
            homeostasis = calculate_drive(state, config.drive) - calculate_drive(
                adjusted, config.drive
            )
        learned = (
            0.18 * learner.predict(index, state.features())
            if config.model not in ("kce0", "kce1")
            else 0.0
        )
        if isinstance(learner, DiagonalLinUCB):
            learned += 0.18 * learner.uncertainty(index, state.features())
        curiosity = (
            0.05 * genome.curiosity / sqrt(action_counts[index] + 1)
            if config.use_curiosity
            and config.model in ("kce5", "kce6", "kce7", "kce8", "kce9", "kce10")
            and action in (Action.EAT, Action.PLAY, Action.EXPLORE)
            else 0.0
        )
        personality = 0.025 * {
            Action.EXPLORE: genome.curiosity,
            Action.PLAY: genome.playfulness,
            Action.APPROACH: genome.sociability,
            Action.REST: genome.laziness,
            Action.SLEEP: genome.laziness,
        }.get(action, 0.0)
        grounding_weight = 0.04 if config.grounding_mode == "legacy" else 0.2
        social = grounding_weight * state.trust * genome.obedience * grounded[index]
        if action == Action.APPROACH:
            social += 0.03 * social_memory.value
        cooldown = 0.03 if max(0, state.tick - last_ticks[index]) <= 2 and last != action else 0.0
        cost = cooldown + (0.008 if last == action else 0.0)
        if config.controller == "switch_cost" and last is not None and last != action:
            cost += 0.04
        risk = (0.02 * uncertainty if use_world else 0.0) + (
            -2.0 if action == Action.REPORT else 0.0
        )
        total = homeostasis + learned + curiosity + personality + social - cost - risk
        differences = {
            field: getattr(adjusted, field) - getattr(state, field)
            for field in ("energy", "hunger", "fatigue")
        }
        scores.append(
            CandidateScore(
                action=action,
                homeostasis=homeostasis,
                learned=learned,
                curiosity=curiosity,
                personality=personality,
                social=social,
                cost=cost,
                risk=risk,
                total=total,
                prediction=differences,
            )
        )
    return scores, rejected
