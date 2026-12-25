"""ActionResultを一度だけ学習へ反映する。生理更新と予測誤差の対応を保つ。"""

from kodama.cognition.goals import GOALS, goal_complete, need_values
from kodama.config import CreatureConfig
from kodama.core.contracts import ACTION_INDEX, Action, ActionResult
from kodama.core.runtime import Runtime, TDTransition
from kodama.homeostasis.dynamics import apply_effect, calculate_drive
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner, clip
from kodama.memory.episodic import Episode, Memory
from kodama.social.grounding import SocialMemory
from kodama.world_model.transition import TransitionModel


def apply_feedback(
    runtime: Runtime,
    result: ActionResult,
    config: CreatureConfig,
    learner: LinearLearner | DiagonalLinUCB,
    world: TransitionModel,
    memory: Memory,
    social: SocialMemory,
    next_values: list[float],
) -> None:
    pending = runtime.pending
    if pending is None or pending.intent.id != result.intent_id:
        runtime.diagnostics.feedback_rejected += 1
        raise ValueError("未知または重複した実行結果")
    runtime.pending = None
    action = pending.intent.action
    index = ACTION_INDEX[action]
    apply_effect(runtime.state, action, result.effectiveness if result.success else 0.0)
    reward = clip(
        calculate_drive(pending.reward_before) - calculate_drive(runtime.state), -1.0, 1.0
    )
    if config.reward_mode != "legacy":
        progress = calculate_drive(pending.before, config.drive) - calculate_drive(
            runtime.state, config.drive
        )
        if config.reward_mode == "action_progress":
            reward = clip(progress - 0.008, -1, 1)
        elif config.reward_mode == "potential":
            # Phi=-Drive, r'=r+gamma*Phi(s')-Phi(s)。割引0.9とコードの対応。
            reward = clip(
                -0.008
                + calculate_drive(pending.before, config.drive)
                - 0.9 * calculate_drive(runtime.state, config.drive),
                -1,
                1,
            )
        else:
            goal = max(range(4), key=lambda i: need_values(pending.before)[i])
            completed = goal_complete(GOALS[goal], runtime.state) and not goal_complete(
                GOALS[goal], pending.before
            )
            reward = clip(progress + 0.1 * completed - 0.008, -1, 1)
    actual = runtime.state.vector()
    residual = [value - predicted for value, predicted in zip(actual, pending.nominal, strict=True)]
    diagnostics = runtime.diagnostics
    diagnostics.nominal_mse += sum(
        (value - predicted) ** 2 / 7
        for value, predicted in zip(actual, pending.nominal, strict=True)
    )
    diagnostics.learned_mse += sum(
        (value - predicted) ** 2 / 7
        for value, predicted in zip(actual, pending.predicted, strict=True)
    )
    world.update(index, residual)
    if isinstance(learner, LinearLearner) and learner.algorithm == "sarsa":
        runtime.td = TDTransition(action=index, features=pending.before.features(), reward=reward)
    else:
        bootstrap = (
            max(next_values, default=0.0)
            if isinstance(learner, LinearLearner) and learner.algorithm == "q_learning"
            else 0.0
        )
        learner.update(index, pending.before.features(), reward, bootstrap)
    if result.success and action == Action.SLEEP and config.consolidate_during_sleep:
        memory.consolidate(True)
        runtime.event("sleep", "エピソード記憶を整理した")
    memory.remember(
        Episode(
            runtime.state.tick, index, reward, 1 / (1 + diagnostics.action_counts[index]) ** 0.5
        )
    )
    runtime.state.memory_load = memory.load_ratio()
    if runtime.last is not None and runtime.last != action:
        diagnostics.switches += 1
    runtime.last = action
    runtime.last_ticks[index] = runtime.state.tick
    diagnostics.completed += 1
    diagnostics.action_counts[index] += 1
    diagnostics.reward += reward
    memory.working = None
    social.on_action(index)
