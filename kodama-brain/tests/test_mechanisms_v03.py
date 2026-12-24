"""信念・SMDP・文脈接地・概念・残差追従を既知の小問題で検証する。"""

import math

import pytest

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.belief import BeliefMemory, ResourceBelief
from kodama.cognition.concepts import ConceptMemory
from kodama.cognition.goals import GoalPlanner
from kodama.core.contracts import ACTION_INDEX, Action, ActionResult, CreatureState, Observation
from kodama.homeostasis.dynamics import predict_effect
from kodama.social.context_grounding import ContextGrounding
from kodama.world_model.adaptive import AdaptiveTransitionModel
from kodama.world_model.transition import TransitionModel


def test_unknown_is_not_zero_and_time_decay_removes_confidence():
    belief = ResourceBelief()
    assert belief.probability(0) is None
    assert belief.confidence(0) == 0
    for tick in range(20):
        belief.observe(True, tick)
    confident = belief.probability(20)
    assert confident > 0.8
    belief.observe(False, 20)
    assert belief.contradictions > 0
    assert belief.probability(20) > 0.5
    assert belief.probability(10000) == pytest.approx(0.5)
    assert belief.confidence(10000) == pytest.approx(0, abs=1e-12)
    for tick in range(30, 80):
        belief.outcome(False, tick)
    assert belief.probability(80) <= 0.51
    for tick in range(80, 100):
        belief.observe(False, tick)
    assert belief.probability(100) < 0.4


def test_beliefs_do_not_know_unobserved_source():
    memory = BeliefMemory()
    assert memory.resources == {}
    memory.observe("first", True, 0)
    assert "second" not in memory.resources
    assert memory.exploration_bonus("second", 0, False) == 0


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize("condition", ["food", "fatigue", "both", "missing"])
def test_advanced_learning_never_overrides_safety(seed, condition):
    engine = CognitiveEngine.birth(
        CreatureConfig.seeded(
            seed,
            readable_ids=["food"],
            goal_policy=True,
            belief_policy=True,
            context_grounding=True,
            concept_learning=True,
        )
    )
    state = engine.runtime.state
    if condition != "fatigue":
        state.energy = 0.1
        state.hunger = 0.9
    if condition in ("fatigue", "both"):
        state.fatigue = 0.95
    engine.observe(Observation(source_id="food", food_available=condition != "missing"))
    selected = engine.tick(1.0)[0]
    assert selected.action not in (Action.EXPLORE, Action.PLAY, Action.GENERATE)
    assert engine.allowed(selected.action, selected.target_id)


def test_smdp_terminates_with_discounted_experienced_duration():
    from kodama.core.contracts import CandidateScore

    planner = GoalPlanner()
    before = CreatureState(hunger=0.9, energy=0.5)
    score = CandidateScore(
        action=Action.EAT,
        homeostasis=0,
        learned=0,
        curiosity=0,
        personality=0,
        social=0,
        cost=0,
        risk=0,
        total=0,
    )
    planner.prepare([score], before, True, TransitionModel())
    assert planner.active == "nourish"
    assert planner.option_values == {} and planner.plan_values == {}
    planner.selected(Action.EAT, before, True)
    planner.feedback(CreatureState(hunger=0.1, energy=0.95), True, 0.2, 3.0)
    assert planner.achieved == 1 and planner.option_updates == 1
    assert planner.active == "" and planner.actions_to_success == [1]
    assert next(iter(planner.option_values.values()))[0] == pytest.approx(0.03)


def teach(memory, cue, action, state, approval=1.0, repeats=20):
    for tick in range(repeats):
        before = state.model_copy(update={"tick": tick})
        after = predict_effect(before, action)
        after.tick = tick + 1
        memory.instruction(cue)
        memory.executed_action(ACTION_INDEX[action], before, after, None)
        assert memory.evaluate(approval, after)


def test_context_changes_learned_referent_and_single_rating_is_consumed():
    memory = ContextGrounding()
    hungry = CreatureState(hunger=0.7, fatigue=0.1)
    tired = CreatureState(hunger=0.1, fatigue=0.7)
    teach(memory, "mora", Action.EAT, hungry)
    teach(memory, "mora", Action.SLEEP, tired)
    first, confidence, _ = memory.infer("mora", hungry)
    second, _, _ = memory.infer("mora", tired)
    assert first.index(max(first)) == ACTION_INDEX[Action.EAT]
    assert second.index(max(second)) == ACTION_INDEX[Action.SLEEP]
    assert confidence > 0
    assert not memory.evaluate(1.0, tired)
    assert memory.updates == 40
    assert not memory.infer("unrelated", hungry)[1]


def test_similar_ambiguous_and_incorrect_feedback_are_distinct():
    memory = ContextGrounding()
    state = CreatureState()
    teach(memory, "kalo", Action.PLAY, state)
    similar = memory.infer("kalox", state)
    assert similar[0][ACTION_INDEX[Action.PLAY]] > 0
    teach(memory, "sume", Action.EAT, state)
    teach(memory, "sume", Action.SLEEP, state)
    assert memory.infer("sume", state)[2] > memory.infer("kalo", state)[2]
    teach(memory, "kalo", Action.PLAY, state, approval=-1.0, repeats=1)
    assert memory.infer("kalo", state)[0][ACTION_INDEX[Action.PLAY]] > 0
    teach(memory, "kalo", Action.PLAY, state, approval=-1.0, repeats=30)
    assert memory.infer("kalo", state)[0][ACTION_INDEX[Action.PLAY]] < 0
    assert memory.infer("unseen", state)[2] == pytest.approx(math.log(14))


def test_concepts_start_empty_and_discover_experience_clusters():
    concepts = ConceptMemory()
    assert not concepts.clusters
    first = concepts.observe([0.2, 0, 0, 0, 0, 0, 0], 0)
    second = concepts.observe([-0.2, 0, 0, 0, 0, 0, 0], 1)
    assert first != second
    assert concepts.observe([0.21, 0, 0, 0, 0, 0, 0], 0) == first
    assert len(concepts.clusters) == 2


def test_contextual_world_tracks_changed_effect_without_initial_residual():
    world = AdaptiveTransitionModel(context="first")
    state = CreatureState(energy=0.4, hunger=0.6)
    nominal = predict_effect(state, Action.EAT)
    predicted, uncertainty = world.predict(state, Action.EAT)
    assert predicted == nominal and uncertainty == 0.2 and not world.cells
    action = ACTION_INDEX[Action.EAT]
    for _ in range(30):
        world.update(action, [0.1] * 7)
    positive, _ = world.predict(state, Action.EAT)
    world.context = "second"
    assert world.predict(state, Action.EAT)[0] == nominal
    world.context = "first"
    for _ in range(30):
        world.update(action, [-0.1] * 7)
    negative, _ = world.predict(state, Action.EAT)
    assert positive.energy > nominal.energy > negative.energy


def test_unknown_world_never_causes_long_horizon_planning():
    engine = CognitiveEngine.birth(
        CreatureConfig.seeded(adaptive_world=True, adaptive_horizon=True, planning_horizon=5)
    )
    engine.tick(1.0)
    assert engine.get_cognition()["planning_horizon"] == 1


def test_feedback_uses_source_at_execution_not_latest_observation():
    engine = CognitiveEngine.birth(
        CreatureConfig.seeded(readable_ids=["a", "b"], adaptive_world=True, exploration=0.0)
    )
    engine.observe(Observation(source_id="a", food_available=True))
    intent = engine.tick(1.0)[0]
    engine.observe(Observation(source_id="b", food_available=True))
    engine.feedback(ActionResult(intent_id=intent.id, success=True))
    assert any(key.startswith("a\x1f") for key in engine.world.cells)
    assert not any(key.startswith("b\x1f") for key in engine.world.cells)
