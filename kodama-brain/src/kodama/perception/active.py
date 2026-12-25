"""真値を参照せず、高品質観測優先と限定的な再確認を評価する。"""

from math import log

from kodama.cognition.belief import BeliefMemory
from kodama.core.contracts import CreatureState, Observation


def resource_estimate(
    memory: BeliefMemory, observation: Observation, tick: int
) -> tuple[float | None, float]:
    belief = memory.resources.get(observation.source_id or "")
    if observation.reliability >= 0.99:
        return float(observation.food_available), 1.0
    if belief is None:
        return None, 0.0
    calibration = belief.reliable / (belief.reliable + belief.unreliable)
    if calibration > 0.9 and belief.observations >= 8:
        return float(observation.food_available), calibration
    return belief.probability(tick), belief.confidence(tick)


def information_value(
    memory: BeliefMemory, observation: Observation, state: CreatureState
) -> float:
    belief = memory.resources.get(observation.source_id or "")
    if belief is None or observation.reliability >= 0.99 or observation.food_available:
        return 0.0
    probability, _ = resource_estimate(memory, observation, state.tick)
    if probability is None or belief.positive < 0.5:
        return 0.0
    p = max(0.001, min(0.999, probability))
    entropy = -p * log(p) - (1 - p) * log(1 - p)
    need = max(state.hunger, 1 - state.energy)
    # 情報を得る実行コストを差し引き、確認する利益のない探索を避ける。
    return max(0.0, 0.12 * need * entropy - 0.025) if need > 0.4 else 0.0
