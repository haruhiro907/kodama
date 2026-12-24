"""v0.3の学習容量・次元・由来を復元前に検証する。"""

from math import isfinite
from typing import TYPE_CHECKING

from kodama.lifecycle.identity import LifePhase
from kodama.world_model.adaptive import AdaptiveTransitionModel

if TYPE_CHECKING:
    from kodama.engine import CognitiveEngine


def validate_development(engine: "CognitiveEngine") -> None:
    cognition = engine.cognition
    life = cognition.life
    if life.instance_id != engine.config.instance_id or life.origin != engine.config.purpose:
        raise ValueError("個体または研究由来が不一致")
    if (life.phase == LifePhase.DECEASED) == engine.runtime.state.alive:
        raise ValueError("死亡状態が不一致")
    if life.origin == "research" and life.phase not in (LifePhase.RESEARCH, LifePhase.DECEASED):
        raise ValueError("研究由来を本番へ昇格できない")
    non_neutral_values = False
    if life.phase == LifePhase.NEWBORN:
        learner = engine.learner
        non_neutral_values = any(
            value != 0
            for name in ("weights", "reward_sum")
            for row in getattr(learner, name, [])
            for value in row
        )
        non_neutral_values |= any(
            value != 1 for row in getattr(learner, "precision", []) for value in row
        )
        non_neutral_values |= any(
            value != 0
            for rows in (engine.world.mean, engine.world.m2)
            for row in rows
            for value in row
        )
    if life.phase == LifePhase.NEWBORN and (
        non_neutral_values
        or life.restored_from_snapshot
        or life.experience_events
        or engine.runtime.state.tick
        or engine.language.contexts
        or engine.language.candidates
        or engine.language.approved
        or engine.language.edges
        or engine.memory.episodes
        or engine.memory.sensory
        or any(engine.learner.visits)
        or any(engine.world.count)
        or engine.social.associations
        or cognition.beliefs.resources
        or cognition.goals.plan_values
        or cognition.goals.option_values
        or cognition.grounding.associations
        or cognition.concepts.clusters
        or cognition.replay.records
        or isinstance(engine.world, AdaptiveTransitionModel)
        and engine.world.cells
    ):
        raise ValueError("新生と経験状態が不一致")

    def vector(values, length, bound):
        return len(values) == length and all(
            isfinite(value) and abs(value) <= bound for value in values
        )

    belief = cognition.beliefs
    if len(belief.resources) > 256 or not set(belief.resources) <= engine.config.readable_ids:
        raise ValueError("不正な信念対象")
    for item in belief.resources.values():
        if (
            not all(
                isfinite(value) and 0 <= value <= 64
                for value in (item.positive, item.negative, item.reliable, item.unreliable)
            )
            or item.reliable + item.unreliable <= 0
            or item.observations < 0
            or item.last_tick < 0
            or item.posterior is not None
            and not 0 <= item.posterior <= 1
        ):
            raise ValueError("不正な信念証拠")
    if cognition.pending_source and cognition.pending_source not in engine.config.readable_ids:
        raise ValueError("不正な実行時観測対象")
    goals = cognition.goals
    if (
        goals.active not in ("", "nourish", "recover", "engage", "social")
        or len(goals.plan_values) > 1024
        or len(goals.option_values) > 8
        or len(goals.actions_to_success) > 256
        or len(goals.visits) > 1024
        or not 0 <= goals.last_primitive <= 14
        or any(
            not isfinite(value) or value < 0
            for value in [
                goals.steps,
                goals.elapsed,
                goals.started,
                goals.achieved,
                goals.failed,
                goals.option_updates,
            ]
        )
        or not isfinite(goals.discounted_reward)
        or abs(goals.discounted_reward) > 100
        or any(count < 0 for count in goals.visits.values())
    ):
        raise ValueError("不正な目的記憶")
    if any(not vector(row, 14, 100) for row in goals.plan_values.values()) or any(
        not vector(row, 4, 100) for row in goals.option_values.values()
    ):
        raise ValueError("不正な目的価値")
    if goals.previous_action is not None and not 0 <= goals.previous_action < 14:
        raise ValueError("不正な基本行動添字")
    grounded = cognition.grounding
    if len(grounded.associations) > 128 or len(grounded.cue) > 64 or len(grounded.pending_cue) > 64:
        raise ValueError("接地容量超過")
    for key, record in grounded.associations.items():
        if (
            "\x1f" not in key
            or len(key) > 70
            or not vector(record.evidence, 14, 1)
            or len(record.visits) != 14
            or any(count < 0 for count in record.visits)
            or len(record.outcomes) != 14
            or any(not vector(row, 7, 1) for row in record.outcomes)
            or len(record.concepts) > 128
        ):
            raise ValueError("不正な文脈接地")
    if grounded.executed and (
        not 0 <= grounded.executed.action < 14 or not vector(grounded.executed.outcome, 7, 1)
    ):
        raise ValueError("不正な接地対象")
    concepts = cognition.concepts
    if (
        len(concepts.clusters) > 32
        or len(concepts.aliases) > 64
        or any(
            not vector(item.center, 7, 1)
            or item.observations < 1
            or len(item.actions) != 14
            or any(count < 0 for count in item.actions)
            for item in concepts.clusters
        )
    ):
        raise ValueError("不正な概念prototype")
    if len(cognition.replay.records) > 32 or any(
        not 0 <= item.action < 14
        or not vector(item.features, 10, 1)
        or not isfinite(item.reward)
        or abs(item.reward) > 1
        for item in cognition.replay.records
    ):
        raise ValueError("不正な再活性化経験")
    if isinstance(engine.world, AdaptiveTransitionModel):
        if engine.world.context and engine.world.context not in engine.config.readable_ids:
            raise ValueError("不正な世界モデル対象")
        if len(engine.world.cells) > 128 or any(
            len(key) > 132
            or "\x1f" not in key
            or key.split("\x1f")[0] not in engine.config.readable_ids | {""}
            or item.count < 0
            or not vector(item.mean, 7, 1)
            or not vector(item.variance, 7, 1)
            or any(value < 0 for value in item.variance)
            for key, item in engine.world.cells.items()
        ):
            raise ValueError("不正な文脈世界モデル")
