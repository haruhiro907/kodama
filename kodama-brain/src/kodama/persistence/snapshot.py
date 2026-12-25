"""非公開JSONチェックポイント。pickleを使わず、検証後にのみ状態を置換する。"""

import json
from dataclasses import asdict, is_dataclass
from math import isfinite
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, TypeAdapter

from kodama.cognition.development import CognitiveDevelopment
from kodama.cognition.executive.controller import ExecutiveController
from kodama.config import CreatureConfig
from kodama.core.random import RandomStream
from kodama.core.runtime import Runtime
from kodama.immune.detector import AnomalyDetector
from kodama.language.character_model import CharacterModel
from kodama.learning.context_gate import ContextLearningGate
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner
from kodama.memory.episodic import Memory
from kodama.social.grounding import SocialMemory
from kodama.utility.action_selection import ActionController
from kodama.world_model.adaptive import AdaptiveTransitionModel
from kodama.world_model.change_detection import ChangingTransitionModel
from kodama.world_model.transition import TransitionModel

if TYPE_CHECKING:
    from kodama.engine import CognitiveEngine

MAX_SNAPSHOT_BYTES = 16 * 1024 * 1024


def jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return jsonable(value.model_dump(mode="python"))
    if is_dataclass(value) and not isinstance(value, type):
        return jsonable(asdict(value))
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    return value


def save_snapshot(engine: "CognitiveEngine") -> bytes:
    snapshot = {
        "version": 5,
        "learning_gate": engine.learning_gate,
        "executive": engine.executive,
        "cognition": engine.cognition,
        "config": engine.config,
        "runtime": engine.runtime,
        "random": engine.random,
        "learner": engine.learner,
        "world": engine.world,
        "memory": engine.memory,
        "language": engine.language,
        "social": engine.social,
        "immune": engine.immune,
        "controller": engine.controller,
    }
    encoded = json.dumps(
        jsonable(snapshot),
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    if len(encoded) > MAX_SNAPSHOT_BYTES:
        raise ValueError("snapshot容量が16MiBを超えた")
    return encoded


def _legacy_snapshot(source: dict[str, Any]) -> dict[str, Any]:
    """v0.1の同一configの復元のみ対応。新生個体への知識継承とは別。"""
    runtime_keys = (
        "state",
        "observation",
        "pending",
        "td",
        "sequence",
        "decision_clock",
        "last",
        "last_ticks",
        "explanation",
        "events",
        "memorial",
        "death_emitted",
        "diagnostics",
    )
    return {
        "version": 2,
        "config": source["config"],
        "runtime": {key: source[key] for key in runtime_keys},
        "random": source["rng"],
        "learner": source["learner"],
        "world": source["world"],
        "memory": source["memory"],
        "language": source["language"],
        "immune": source["immune"],
        "controller": {"active": source["last"]},
        "social": {
            "count": source["social_count"],
            "value": source["social_value"],
            "cue": source["cue"],
            "associations": source["grounding"],
        },
    }


def load_snapshot(data: bytes, config: CreatureConfig) -> "CognitiveEngine":
    from kodama.engine import CognitiveEngine

    if len(data) > MAX_SNAPSHOT_BYTES:
        raise ValueError("snapshot容量が16MiBを超えた")

    def invalid_constant(value: str):
        raise ValueError("非有限数値を含むsnapshot")

    source = json.loads(data, parse_constant=invalid_constant)
    if not isinstance(source, dict):
        raise ValueError("snapshotはobjectであること")
    if source.get("version") == 1:
        source = _legacy_snapshot(source)
    if (
        source.get("version") not in (2, 3, 4, 5)
        or CreatureConfig.model_validate(source["config"]) != config
    ):
        raise ValueError("snapshotのversion/config不一致。権限をimportできない")
    restored = CognitiveEngine(config)
    restored.runtime = Runtime.model_validate(source["runtime"])
    restored.random = TypeAdapter(RandomStream).validate_python(source["random"])
    if config.algorithm == "lin_ucb":
        restored.learner = TypeAdapter(DiagonalLinUCB).validate_python(source["learner"])
    else:
        restored.learner = TypeAdapter(LinearLearner).validate_python(source["learner"])
    restored.world = TypeAdapter(
        ChangingTransitionModel
        if config.change_detection
        else AdaptiveTransitionModel
        if config.adaptive_world
        else TransitionModel
    ).validate_python(source["world"])
    restored.memory = TypeAdapter(Memory).validate_python(source["memory"])
    restored.language = TypeAdapter(CharacterModel).validate_python(source["language"])
    restored.social = TypeAdapter(SocialMemory).validate_python(source["social"])
    restored.immune = TypeAdapter(AnomalyDetector).validate_python(source["immune"])
    restored.controller = TypeAdapter(ActionController).validate_python(source["controller"])
    if source.get("version") in (3, 4, 5):
        restored.cognition = TypeAdapter(CognitiveDevelopment).validate_python(source["cognition"])
    else:
        if config.purpose == "research":
            raise ValueError("由来のない旧snapshotを研究個体へ暗黙変換できない")
        restored.cognition.life.legacy_origin_unverified = True
        restored.cognition.life.restored(restored.runtime.state.alive)
    if source.get("version") in (4, 5):
        restored.executive = TypeAdapter(ExecutiveController).validate_python(source["executive"])
    elif config.executive_policy or config.change_detection:
        raise ValueError("v0.4機構は旧snapshotへ暗黙追加できない")
    if source.get("version") == 5:
        restored.learning_gate = TypeAdapter(ContextLearningGate).validate_python(
            source["learning_gate"]
        )
    elif (
        config.learning_gate != "legacy"
        or config.reward_mode != "legacy"
        or config.acquisition_separation
    ):
        raise ValueError("v0.5機構を旧個体へ暗黙追加できない")
    restored.learning_gate.validate(
        config.readable_ids, restored.runtime.state.tick, restored.cognition.life.phase == "NEWBORN"
    )
    from kodama.persistence.development_validation import validate_development

    validate_components(restored)
    validate_development(restored)
    from kodama.persistence.executive_validation import validate_executive

    validate_executive(restored)
    restored.cognition.life.restored(restored.runtime.state.alive)
    return restored


def validate_components(engine: "CognitiveEngine") -> None:
    """次のtickで参照する添字と全容量を検証し、不正データを部分反映しない。"""

    def matrix(values: list[list[float]], rows: int, columns: int, bound: float) -> bool:
        return len(values) == rows and all(
            len(row) == columns and all(isfinite(value) and abs(value) <= bound for value in row)
            for row in values
        )

    learner = engine.learner
    world = engine.world
    memory = engine.memory
    language = engine.language
    if isinstance(learner, LinearLearner):
        if not matrix(learner.weights, 14, 10, 3.0):
            raise ValueError("不正な行動重み")
        effective = (
            "fixed"
            if engine.config.model in ("kce0", "kce1")
            else "bandit"
            if engine.config.model == "kce2"
            else engine.config.algorithm
        )
        if (
            learner.algorithm != effective
            or learner.rate != engine.config.genome.learning_rate
            or learner.retention != engine.config.learning_retention
        ):
            raise ValueError("learnerの設定不一致")
    elif (
        not matrix(learner.precision, 14, 10, 1e12)
        or not matrix(learner.reward_sum, 14, 10, 1e12)
        or any(value < 1 for row in learner.precision for value in row)
    ):
        raise ValueError("不正なLinUCB状態")
    if (
        len(learner.visits) != 14
        or len(world.count) != 14
        or not matrix(world.mean, 14, 7, 1.0)
        or not matrix(world.m2, 14, 7, 1e12)
    ):
        raise ValueError("不正な世界モデルの次元")
    if (
        memory.capacity != engine.config.genome.memory_capacity
        or len(memory.episodes) > memory.capacity
        or len(memory.sensory) > 8
        or memory.working is not None
        and not 0 <= memory.working < 14
        or any(not 0 <= episode.action < 14 for episode in memory.episodes)
    ):
        raise ValueError("不正な記憶状態")
    if not 0 <= engine.random.state < 2**64:
        raise ValueError("不正な乱数状態")
    if (
        language.order != 4
        or len(language.contexts) > 4096
        or sum(len(counts) for counts in language.contexts.values()) > 32768
        or len(language.candidates) > 2048
        or len(language.edges) > 4096
        or len(language.approved) > 256
    ):
        raise ValueError("言語統計の容量超過")
    if any(
        len(context) > 4
        or len(counts) > 256
        or any(len(character) != 1 or count < 0 for character, count in counts.items())
        for context, counts in language.contexts.items()
    ):
        raise ValueError("不正な文字統計")
    if (
        any(len(word) > 5 or count < 0 for word, count in language.candidates.items())
        or any("\x1f" not in edge for edge in language.edges)
        or any(not 2 <= len(word) <= 32 for word in language.approved)
    ):
        raise ValueError("不正な語彙・関連")
    if len(engine.social.associations) > 128 or any(
        len(values) != 14 or any(not isfinite(value) or abs(value) > 1 for value in values)
        for values in engine.social.associations.values()
    ):
        raise ValueError("不正な接地記憶")
    if (
        len(engine.immune.window) > 40
        or engine.immune.method != engine.config.detector
        or language.mode != engine.config.language_mode
        or language.replacement != engine.config.vocabulary_replacement
    ):
        raise ValueError("認知モジュールの設定不一致")
    counters = (
        learner.visits + world.count + [memory.discarded, engine.social.count, engine.immune.count]
    )
    if any(count < 0 or count > 10**12 for count in counters):
        raise ValueError("不正な経験回数")
    if any(
        episode.count < 1 or not isfinite(episode.reward) or not isfinite(episode.novelty)
        for episode in memory.episodes
    ):
        raise ValueError("不正な記憶の頻度・報酬")
    if (
        engine.immune.threshold != 4.0
        or engine.immune.warmup != 20
        or engine.immune.variance < 0
        or not all(
            isfinite(value)
            for value in [engine.immune.mean, engine.immune.variance, engine.immune.score]
            + engine.immune.window
        )
    ):
        raise ValueError("不正な検出器状態")
    if learner.retention != engine.config.learning_retention:
        raise ValueError("学習減衰率の不一致")
    if any(not isfinite(value) or value < 0 for row in world.m2 for value in row):
        raise ValueError("不正な残差分散")
    pending = engine.runtime.pending
    if pending and not engine.allowed(pending.intent.action, pending.intent.target_id):
        raise ValueError("許可されていない保留行動")
