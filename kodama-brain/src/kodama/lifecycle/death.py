"""死亡と終端学習の一度処理。外部ファイルのexactly-once実行はホストが担当。"""

from collections.abc import Callable

from kodama.core.contracts import Action, ActionIntent, Memorial
from kodama.core.runtime import Runtime
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner


def finish_life(
    runtime: Runtime,
    learner: LinearLearner | DiagonalLinUCB,
    cause: str,
    nest_authorized: bool,
    create_intent: Callable[[Action], ActionIntent],
) -> list[ActionIntent]:
    runtime.state.alive = False
    runtime.pending = None
    if runtime.td:
        transition = runtime.td
        learner.update(transition.action, transition.features, transition.reward, terminal=True)
        runtime.td = None
    if runtime.memorial is None:
        runtime.memorial = Memorial(age=runtime.state.age, cause=cause, tick=runtime.state.tick)
        runtime.event("death", cause)
    if runtime.death_emitted:
        return []
    runtime.death_emitted = True
    return [create_intent(Action.EXPORT_BONE)] if nest_authorized else []
