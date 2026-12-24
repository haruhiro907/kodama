"""1/3/5段の短期beam計画。既知代謝を含め、不確実性には保守的な罰則。"""

from kodama.config import CreatureConfig
from kodama.core.contracts import CandidateScore, CreatureState, Observation
from kodama.homeostasis.dynamics import calculate_drive, metabolize
from kodama.safety.policy import physiological_allowed
from kodama.world_model.transition import TransitionModel


def rescore_with_planning(
    scores: list[CandidateScore],
    state: CreatureState,
    config: CreatureConfig,
    world: TransitionModel,
    observation: Observation,
) -> list[CandidateScore]:
    """最初の行動ごとに最小の将来Driveを探索。beam幅3で組合せ爆発を抑える。"""
    if config.planning_horizon == 1:
        return scores
    rescored = []
    for candidate in scores:
        predicted, uncertainty = world.predict(state, candidate.action)
        frontier = [(calculate_drive(predicted), predicted)]
        for depth in range(1, config.planning_horizon):
            expanded = []
            for accumulated, previous in frontier:
                drifted = previous.model_copy()
                metabolize(drifted, 1.0, config.genome.metabolism_rate)
                for possible in scores:
                    if not physiological_allowed(possible.action, drifted):
                        continue
                    future, spread = world.predict(drifted, possible.action)
                    cost = accumulated + (0.9**depth) * (calculate_drive(future) + 0.02 * spread)
                    expanded.append((cost, future))
            frontier = sorted(expanded, key=lambda pair: pair[0])[:3] or frontier
        best_cost = min(item[0] for item in frontier) / config.planning_horizon
        benefit = calculate_drive(state) - best_cost - 0.02 * uncertainty
        updated = candidate.model_copy()
        updated.total += benefit - candidate.homeostasis
        updated.homeostasis = benefit
        rescored.append(updated)
    return rescored
