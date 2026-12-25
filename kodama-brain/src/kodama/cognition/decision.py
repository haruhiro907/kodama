"""一回の意思決定の調停。目的・安全候補・TD・公開説明の対応を保持する。"""

from typing import TYPE_CHECKING

from kodama.core.contracts import ACTION_INDEX, ActionIntent, CreatureState, DecisionExplanation
from kodama.core.runtime import PendingAction
from kodama.homeostasis.dynamics import predict_effect
from kodama.safety.policy import physiological_allowed, target_for
from kodama.world_model.planner import rescore_with_planning

if TYPE_CHECKING:
    from kodama.engine import CognitiveEngine


def choose_intent(engine: "CognitiveEngine", reward_before: CreatureState) -> list[ActionIntent]:
    runtime = engine.runtime
    scores, rejected = engine._scores()
    if not engine.config.executive_policy:
        scores = engine.cognition.prepare(
            scores, engine.config, runtime.state, runtime.observation, engine.world
        )
    planning_config = engine.config
    if engine.config.adaptive_horizon:
        spread = max(
            (
                engine.world.predict(runtime.state, item.action)[1]
                for item in sorted(scores, key=lambda item: item.total, reverse=True)[:3]
            ),
            default=0.2,
        )
        horizon = engine.config.planning_horizon if spread < 0.06 else 1
        planning_config = engine.config.model_copy(update={"planning_horizon": horizon})
    engine.cognition.horizon_used = planning_config.planning_horizon
    scores = rescore_with_planning(
        scores, runtime.state, planning_config, engine.world, runtime.observation
    )
    if engine.config.executive_policy:
        selected, scores = engine.executive.choose(engine, scores, rejected)
    else:
        selected = engine.controller.choose(
            scores, runtime.state, engine.config, engine.random, runtime.last
        )
    if engine.config.goal_policy and not engine.config.executive_policy:
        engine.cognition.goals.selected(
            selected.action, runtime.state, runtime.observation.food_available
        )
    if not engine.allowed(
        selected.action, target_for(selected.action, engine.config, runtime.observation)
    ) or not physiological_allowed(selected.action, runtime.state):
        raise ValueError("最終安全検証で行動を拒否した")
    if runtime.td is not None:
        transition = runtime.td
        engine.learner.update(
            transition.action,
            transition.features,
            transition.reward,
            engine.learner.predict(ACTION_INDEX[selected.action], runtime.state.features()),
        )
        runtime.td = None
    engine.cognition.pending_source = runtime.observation.source_id or ""
    intent = engine._intent(selected.action)
    nominal = predict_effect(runtime.state, selected.action).vector()
    predicted, _ = engine.world.predict(runtime.state, selected.action)
    if engine.config.learning_gate != "legacy":
        predicted, _, _ = engine.learning_gate.predict(
            runtime.state,
            runtime.observation.source_id or "",
            selected.action,
            engine.config.learning_gate,
        )
    runtime.pending = PendingAction(
        intent=intent,
        before=runtime.state.model_copy(),
        reward_before=reward_before,
        nominal=nominal,
        predicted=predicted.vector(),
    )
    engine.memory.working = ACTION_INDEX[selected.action]
    runtime.explanation = DecisionExplanation(
        tick=runtime.state.tick,
        selected=selected.action,
        reason=(
            f"統合生理利益={selected.homeostasis:.4f}、実使用学習補正={selected.learned:.4f}、統合評価={selected.total:.4f}"
            if engine.config.executive_policy
            else f"生理的利益={selected.homeostasis:.4f}、学習価値={selected.learned:.4f}、予測不確実性罰則={selected.risk:.4f}"
        ),
        scores=scores,
        rejected=rejected,
        controller_reason=engine.controller.reason
        + (";" + engine.cognition.goals.reason if engine.config.goal_policy else ""),
    )
    return [intent.model_copy(deep=True)]
