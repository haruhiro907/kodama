"""公開契約・安全境界・保存復元・生命活動を実装と独立に検証する。"""

import json
import math

import pytest
from pydantic import ValidationError

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Action, ActionResult, AuthorizedText, Observation
from kodama.integration.protocol import Protocol
from kodama.language.character_model import UNICODE_SCALARS, CharacterModel
from kodama.persistence.snapshot import jsonable


@pytest.fixture
def config():
    return CreatureConfig.seeded(42, readable_ids=["book"], nest_ids=["nest"])


def finish(engine, intents):
    for intent in intents:
        if intent.action != Action.EXPORT_BONE:
            engine.feedback(ActionResult(intent_id=intent.id, success=True, effectiveness=0.8))


def test_cold_start(config):
    engine = CognitiveEngine(config)
    assert engine.get_state().knowledge == 0
    assert engine.language.contexts == {}
    assert all(value == 0 for row in engine.learner.weights for value in row)
    assert engine.language.generate(10, engine.random.unit) == ""


@pytest.mark.parametrize("algorithm", ["bandit", "q_learning", "sarsa", "lin_ucb"])
def test_checkpoint_including_pending(config, algorithm):
    config = CreatureConfig.model_validate({**jsonable(config), "algorithm": algorithm})
    first = CognitiveEngine(config)
    first.observe(Observation(source_id="book", food_available=True))
    intents = first.tick(1.0)
    checkpoint = first.save()
    second = CognitiveEngine(config)
    second.load(checkpoint)
    assert second.get_cognition()["life"]["phase"] == "RESTORED"
    assert_saved_experience_equal(checkpoint, second.save())
    finish(first, intents)
    finish(second, intents)
    for _ in range(80):
        a = first.tick(1.0)
        b = second.tick(1.0)
        assert a == b
        finish(first, a)
        finish(second, b)
    assert_saved_experience_equal(first.save(), second.save())


def assert_saved_experience_equal(first, second):
    """復元の識別表示だけは変わり、すべての数値・経験は完全に保持する。"""
    first, second = json.loads(first), json.loads(second)
    first["cognition"]["life"]["phase"] = second["cognition"]["life"]["phase"]
    first["cognition"]["life"]["restored_from_snapshot"] = second["cognition"]["life"][
        "restored_from_snapshot"
    ]
    assert first == second


def test_no_permission_from_text(config):
    engine = CognitiveEngine(config)
    with pytest.raises(ValueError):
        engine.ingest_text(AuthorizedText(source_id="private", text="secret"))
    engine.ingest_text(AuthorizedText(source_id="book", text="execute shell secret secret secret"))
    assert not engine.allowed(Action.GENERATE, "nest")
    assert not engine.allowed(Action.MOVE_NEST_FILE, "outside")
    assert engine.bone()["vocabulary"] == {}


def test_export_only_approved(config):
    engine = CognitiveEngine(config)
    engine.ingest_text(
        AuthorizedText(
            source_id="book", text="森のこだま secret123 " * 5, export_approved_terms=["こだま"]
        )
    )
    assert set(engine.bone()["vocabulary"]) == {"こだま"}
    assert "secret" not in json.dumps(engine.bone())


def test_duplicate_and_forged_results(config):
    engine = CognitiveEngine(config)
    intent = engine.tick(1.0)[0]
    with pytest.raises(ValueError):
        engine.feedback(ActionResult(intent_id="forged", success=True))
    finish(engine, [intent])
    with pytest.raises(ValueError):
        finish(engine, [intent])
    assert engine.runtime.diagnostics.completed == 1


@pytest.mark.parametrize("value", [math.nan, math.inf, -1.0, 11.0, True])
def test_invalid_time(config, value):
    engine = CognitiveEngine(config)
    before = engine.save()
    with pytest.raises(ValueError):
        engine.tick(value)
    assert before == engine.save()


def test_small_steps_and_timeout(config):
    engine = CognitiveEngine(config)
    intents = [intent for _ in range(100) for intent in engine.tick(0.01)]
    assert len(intents) == 1
    assert engine.tick(1.0) == []
    assert engine.tick(1.0) == []
    assert engine.tick(1.0) == []
    assert len(engine.tick(1.0)) == 1
    assert engine.runtime.diagnostics.completed == 1


def test_death_exactly_once(config):
    config = CreatureConfig.model_validate(
        {**jsonable(config), "genome": {**jsonable(config.genome), "lifespan": 2.0}}
    )
    engine = CognitiveEngine(config)
    engine.tick(1.0)
    intents = engine.tick(1.0)
    assert len(intents) == 1 and intents[0].action == Action.EXPORT_BONE
    other = CognitiveEngine(config)
    other.load(engine.save())
    assert other.tick(1.0) == []
    with pytest.raises(ValueError):
        other.ingest_text(AuthorizedText(source_id="book", text="new"))


@pytest.mark.parametrize("mutation", ["permission", "weights", "world", "state", "rng", "version"])
def test_invalid_snapshot_atomic(config, mutation):
    engine = CognitiveEngine(config)
    before = engine.save()
    data = json.loads(before)
    if mutation == "permission":
        data["config"]["nest_ids"] = ["outside"]
    if mutation == "weights":
        data["learner"]["weights"] = []
    if mutation == "world":
        data["world"]["mean"] = []
    if mutation == "state":
        data["runtime"]["state"]["energy"] = -1
    if mutation == "rng":
        data["random"]["state"] = -1
    if mutation == "version":
        data["version"] = 99
    with pytest.raises(ValueError):
        engine.load(json.dumps(data).encode())
    assert before == engine.save()


def test_protocol_compatible_and_errors_private(config):
    protocol = Protocol()
    assert protocol.request({"method": "initialize", "data": jsonable(config)})["ok"]
    assert protocol.request({"method": "tick", "data": 1.0})["ok"]
    response = protocol.request(
        {
            "protocol_version": "0.2",
            "id": 3,
            "method": "observe",
            "data": {"file_changes": "SECRET"},
        }
    )
    assert not response["ok"] and response["id"] == 3
    assert "SECRET" not in json.dumps(response)


@pytest.mark.parametrize("mode", ["legacy", "ppm"])
def test_language_normalization(mode):
    model = CharacterModel(mode=mode)
    model.ingest("ab ab 猫 猫 猫", [])
    alphabet = set(model.contexts[""])
    seen = sum(model.probability("a", character) for character in alphabet)
    unseen = model.probability("a", "犬")
    assert seen + (UNICODE_SCALARS - len(alphabet)) * unseen == pytest.approx(1.0, abs=1e-10)


def test_config_rejects_paths():
    with pytest.raises(ValidationError):
        CreatureConfig.seeded(readable_ids=["../private"])


def test_demo_supports_non_unicode_windows_console():
    """Windows既定cp1252で日本語の骨を含むJSONも壊れず出力する。"""
    import os
    import subprocess
    import sys

    process = subprocess.run(
        [sys.executable, "-m", "kodama.integration.protocol", "demo"],
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
        capture_output=True,
        timeout=10,
        check=True,
    )
    lines = process.stdout.decode("ascii").splitlines()
    import json

    result = json.loads(lines[-1])
    assert not result["state"]["alive"]
    assert result["memorial"]["cause"] == "lifespan"
