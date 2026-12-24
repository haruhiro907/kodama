"""学習・緊急中断・不確実な言語接地を独立に検証する。"""

import pytest

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import (
    ACTION_INDEX,
    Action,
    ActionResult,
    Observation,
    UserInteraction,
)
from kodama.immune.detector import AnomalyDetector
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner
from kodama.social.grounding import SocialMemory
from kodama.utility.action_selection import ActionController
from kodama.world_model.transition import TransitionModel


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize("condition", ["food", "fatigue", "both", "food_missing"])
@pytest.mark.parametrize(
    "controller", ["legacy", "adaptive", "minimum_duration", "completion", "options", "switch_cost"]
)
def test_crisis_cannot_be_overridden_by_learning(seed, condition, controller):
    engine = CognitiveEngine(
        CreatureConfig.seeded(seed, readable_ids=["food"], controller=controller)
    )
    state = engine.runtime.state
    if condition in ("food", "both", "food_missing"):
        state.energy = 0.11
        state.hunger = 0.89
    if condition in ("fatigue", "both"):
        state.fatigue = 0.92
    engine.observe(
        Observation(source_id="food", food_available=condition != "food_missing", user_present=True)
    )
    engine.learner.weights[ACTION_INDEX[Action.EXPLORE]] = [3.0] * 10
    engine.controller = ActionController(active=Action.EXPLORE, elapsed=1)
    engine.runtime.last = Action.EXPLORE
    selected = engine.tick(1.0)[0].action
    assert selected not in (Action.EXPLORE, Action.PLAY, Action.GENERATE)
    if condition == "food":
        assert selected == Action.EAT
    if condition == "fatigue":
        assert selected in (Action.SLEEP, Action.REST)


def test_grounding_requires_temporal_pair_and_safe_action():
    engine = CognitiveEngine(CreatureConfig.seeded(1, grounding_mode="reward", exploration=0.0))
    engine.interact(UserInteraction(text="zuma"))
    assert engine.social.associations == {}
    engine.runtime.state.fatigue = 0.92
    intent = engine.tick(1.0)[0]
    engine.feedback(ActionResult(intent_id=intent.id, success=True))
    engine.interact(UserInteraction(approval=1.0))
    assert engine.social.associations["zuma"][ACTION_INDEX[intent.action]] > 0
    assert sum(value > 0 for value in engine.social.associations["zuma"]) == 1
    engine.interact(UserInteraction(approval=1.0))
    assert engine.social.observations["zuma"] == 1


def test_ambiguous_grounding_remains_uncertain():
    social = SocialMemory()
    for action in [3, 4] * 10:
        social.interaction("ambiguous", 0.0, 0.0, None, "reward")
        social.on_action(action)
        social.interaction("", 1.0, 0.0, action, "reward")
    social.cue = "ambiguous"
    assert social.entropy("reward") == pytest.approx(0.69314718056)
    social.cue = "never_seen"
    values, uncertainty = social.values("reward")
    assert values == [0.0] * 14 and uncertainty == 1.0


@pytest.mark.parametrize("method", ["ewma", "window", "online_z"])
def test_detectors_warmup_spike_and_explicit_warning(method):
    detector = AnomalyDetector(method)
    assert not any(detector.observe(5.0) for _ in range(30))
    assert detector.observe(80.0)
    assert not detector.observe(5.0)
    assert detector.observe(5.0, True)


def test_online_learners_improve_and_fixed_does_not():
    features = [1.0] + [0.0] * 9
    for learner in [LinearLearner(), DiagonalLinUCB()]:
        before = learner.predict(0, features)
        for _ in range(50):
            learner.update(0, features, 1.0)
        assert learner.predict(0, features) > before + 0.8
    fixed = LinearLearner("fixed")
    fixed.update(0, features, 1.0)
    assert fixed.predict(0, features) == 0.0


def test_world_model_is_cold_and_learns_residual():
    world = TransitionModel()
    assert world.correction(0) == ([0.0] * 7, 0.2)
    for _ in range(100):
        world.update(0, [-0.1] * 7)
    correction, uncertainty = world.correction(0)
    assert correction[0] < -0.09 and uncertainty < 0.02
