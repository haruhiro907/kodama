"""未学習・効果ゼロ・文脈分離・訂正・保存の境界を検証する。"""

import json

import pytest

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Action, ActionResult, Observation
from kodama.learning.context_gate import ContextLearningGate


def config(**changes):
    return CreatureConfig.seeded(
        501, readable_ids=["food"], executive_policy=True, learning_gate="context", **changes
    )


def test_research_acquisition_does_not_supply_newborn_gate():
    research = CognitiveEngine.create_research(config())
    for _ in range(12):
        research.observe(Observation(source_id="food", food_available=True))
        intent = research.tick(1)[0]
        research.feedback(ActionResult(intent_id=intent.id, success=False, effectiveness=0))
    assert research.learning_gate.cells
    newborn = CognitiveEngine.birth(config())
    assert newborn.learning_gate.cells == {}
    assert newborn.learning_gate.observations == 0
    assert newborn.get_cognition()["vocabulary"] == 0
    assert not any(newborn.learner.visits)
    assert not newborn.cognition.goals.option_values
    with pytest.raises(ValueError):
        CognitiveEngine.restore(research.save(), newborn.config)


def test_zero_effect_is_observed_knowledge_not_unknown_and_contexts_do_not_mix():
    engine = CognitiveEngine.birth(config())
    state = engine.get_state()
    gate = engine.learning_gate
    assert gate.predict(state, "food", Action.EAT, "context")[2] is None
    for tick in range(24):
        gate.observe("food", Action.EAT, 0, False, tick)
    state.tick = 24
    predicted, confidence, mean = gate.predict(state, "food", Action.EAT, "context")
    assert mean == 0 and confidence > 0.5
    assert predicted.energy - state.energy < 0.15
    assert gate.predict(state, "other", Action.EAT, "context")[2] is None


def test_wrong_high_confidence_knowledge_revises_after_real_change():
    gate = ContextLearningGate()
    for tick in range(40):
        gate.observe("food", Action.SLEEP, 0, False, tick)
    for tick in range(40, 52):
        gate.observe("food", Action.SLEEP, 1, True, tick)
    cell = next(iter(gate.cells.values()))
    assert cell.mean > 0.9 and cell.revisions >= 1
    assert cell.count == 52


def test_restore_retains_gate_and_identical_future():
    engine = CognitiveEngine.birth(config())
    engine.observe(Observation(source_id="food", food_available=True))
    intent = engine.tick(1)[0]
    engine.feedback(ActionResult(intent_id=intent.id, success=False))
    clone = CognitiveEngine.restore(engine.save(), engine.config)
    assert clone.learning_gate == engine.learning_gate
    assert clone.tick(1) == engine.tick(1)


@pytest.mark.parametrize("mutation", ["newborn", "source", "nan", "count", "tick", "size"])
def test_gate_snapshot_validation_rejects_invalid_knowledge(mutation):
    engine = CognitiveEngine.birth(config())
    payload = json.loads(engine.save())
    cell = dict(count=1, mean=0.0, variance=0.0, error=0.0, success=0.0, last_tick=0, revisions=0)
    payload["learning_gate"] = dict(cells={"food\x1f0": cell}, observations=1)
    if mutation != "newborn":
        payload["cognition"]["life"]["phase"] = "LIVING"
        payload["cognition"]["life"]["experience_events"] = 1
    if mutation == "source":
        payload["learning_gate"]["cells"] = {"unauthorized\x1f0": cell}
    elif mutation == "nan":
        cell["mean"] = float("nan")
    elif mutation == "count":
        cell["count"] = 5
    elif mutation == "tick":
        cell["last_tick"] = 1
    elif mutation == "size":
        payload["learning_gate"]["cells"] = {f"source{i}\x1f0": cell for i in range(129)}
    with pytest.raises(ValueError):
        CognitiveEngine.restore(json.dumps(payload).encode(), engine.config)


@pytest.mark.parametrize("mode", ["legacy", "action_progress", "goal", "potential"])
def test_reward_modes_do_not_release_safety_mask(mode):
    engine = CognitiveEngine.birth(config(reward_mode=mode))
    engine.runtime.state.energy = 0.1
    engine.runtime.state.hunger = 0.9
    engine.observe(Observation(source_id="food", food_available=True))
    for _ in range(4):
        intent = engine.tick(1)[0]
        assert intent.action in [
            Action.EAT,
            Action.SLEEP,
            Action.REST,
            Action.RETURN_NEST,
            Action.REPORT,
        ]
        engine.feedback(ActionResult(intent_id=intent.id, success=False))
