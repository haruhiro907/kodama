"""学習で解除できない安全候補マスク。OS側の実行時検査も別途必要。"""

from kodama.config import CreatureConfig
from kodama.core.contracts import Action, CreatureState, Observation
from kodama.homeostasis.dynamics import emergency

RECOVERY_ACTIONS = frozenset(
    (Action.EAT, Action.SLEEP, Action.REST, Action.RETURN_NEST, Action.REPORT)
)


def target_for(action: Action, config: CreatureConfig, observation: Observation) -> str | None:
    if action in (Action.EAT, Action.EXPLORE):
        return observation.source_id
    if action in (Action.MOVE_NEST_FILE, Action.GENERATE, Action.EXCRETE, Action.EXPORT_BONE):
        return min(config.nest_ids) if config.nest_ids else None
    return None


def allowed(
    action: Action,
    target: str | None,
    config: CreatureConfig,
    state: CreatureState,
    observation: Observation,
    alert: bool,
    approved: bool,
) -> bool:
    if action == Action.EXPORT_BONE:
        return not state.alive and target in config.nest_ids
    if not state.alive:
        return False
    if action == Action.EAT:
        return observation.food_available and target in config.readable_ids
    if action == Action.EXPLORE:
        return target in config.readable_ids
    if action in (Action.MOVE_NEST_FILE, Action.GENERATE, Action.EXCRETE):
        return target in config.nest_ids and (action != Action.GENERATE or approved)
    if action == Action.APPROACH:
        return observation.user_present
    if action == Action.REPORT:
        return alert
    return target is None


def physiological_allowed(action: Action, state: CreatureState) -> bool:
    return not emergency(state) or action in RECOVERY_ACTIONS
