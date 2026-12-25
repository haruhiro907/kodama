"""新しい認知制御の容量・数値・由来を復元の確定前に検査する。"""

from dataclasses import asdict
from math import isfinite
from typing import TYPE_CHECKING

from kodama.world_model.change_detection import ChangingTransitionModel

if TYPE_CHECKING:
    from kodama.engine import CognitiveEngine


def validate_executive(engine: "CognitiveEngine") -> None:
    executive = engine.executive
    memory = executive.memory
    goals = executive.goals
    instructions = executive.instructions

    def finite(value):
        if isinstance(value, float):
            return isfinite(value)
        if isinstance(value, dict):
            return all(finite(item) for item in value.values())
        if isinstance(value, (list, tuple)):
            return all(finite(item) for item in value)
        return True

    if not finite(asdict(executive)):
        raise ValueError("不正なExecutive数値")
    if (
        memory.capacity != min(256, engine.config.genome.memory_capacity)
        or len(memory.records) > memory.capacity
        or memory.seen < len(memory.records)
        or not 0 <= memory.random.state < 2**64
    ):
        raise ValueError("不正な検索記憶容量")
    counters = [
        memory.seen,
        memory.discarded,
        memory.merges,
        memory.queries,
        memory.hits,
        goals.started,
        goals.achieved,
        goals.resumed,
        goals.abandoned,
        goals.switches,
        instructions.sequence,
        instructions.completed,
        instructions.replaced,
        executive.learning.observations,
    ]
    if any(not isinstance(value, int) or not 0 <= value <= 10**12 for value in counters):
        raise ValueError("不正な認知経験回数")
    if (
        not 0 <= executive.learning.error_ema <= 1
        or not 0 <= executive.learning.last_error <= 1
        or abs(executive.last_progress) > 10
        or abs(executive.primitive_progress) > 1
    ):
        raise ValueError("不正な学習制御")
    if (
        len(goals.suspended) > 4
        or len(goals.events) > 32
        or len(goals.successes_steps) > 256
        or len(instructions.queue) > 4
    ):
        raise ValueError("認知状態の容量超過")
    if executive.trace.tick > engine.runtime.state.tick:
        raise ValueError("未来の説明")
    for item in memory.records:
        if (
            item.source not in engine.config.readable_ids | {""}
            or item.goal not in ["", "nourish", "recover", "engage", "social"]
            or any(not isfinite(value) or abs(value) > 1 for value in item.features + item.outcome)
            or item.tick > engine.runtime.state.tick
        ):
            raise ValueError("不正な検索経験")
    if len({item.identifier for item in instructions.queue}) != len(instructions.queue) or any(
        item.identifier > instructions.sequence or item.tick > engine.runtime.state.tick
        for item in instructions.queue
    ):
        raise ValueError("不正な指示履歴")
    if engine.cognition.life.phase == "NEWBORN" and (
        any(counters)
        or goals.current
        or goals.suspended
        or goals.events
        or goals.successes_steps
        or instructions.queue
        or memory.records
        or executive.learning.error_ema
        or executive.learning.last_error
        or executive.last_progress
        or executive.primitive_progress
        or executive.trace.selected
        or executive.trace.candidates
        or executive.trace.tick
    ):
        raise ValueError("新生へ認知経験を混入できない")
    if isinstance(engine.world, ChangingTransitionModel):
        world = engine.world
        if (
            not finite(asdict(world))
            or set(world.tracks) != set(world.cells)
            or world.tick < 0
            or world.tick > engine.runtime.state.tick
        ):
            raise ValueError("不正な変化検出の対象/時刻")
        for track in world.tracks.values():
            if (
                track.surprise < 0
                or track.detections < 0
                or track.last_tick < 0
                or track.age < 0
                or track.changed_tick < 0
                or track.last_tick > engine.runtime.state.tick
            ):
                raise ValueError("不正な変化検出統計")
            if track.archived and (
                track.archived.count < 0
                or len(track.archived.mean) != 7
                or len(track.archived.variance) != 7
                or any(abs(value) > 1 for value in track.archived.mean)
                or any(not 0 <= value <= 1 for value in track.archived.variance)
            ):
                raise ValueError("不正な旧環境の残差")
        if engine.cognition.life.phase == "NEWBORN" and world.tracks:
            raise ValueError("新生へ変化履歴を混入できない")
