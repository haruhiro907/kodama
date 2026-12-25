"""認知協調の境界、未学習、緊急割込、実際の説明と保存復元を検証する。"""

import copy
import json

import pytest

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.executive.arbitration import interpret
from kodama.cognition.executive.commitment import GoalCommitment
from kodama.core.contracts import (
    ACTION_INDEX,
    Action,
    ActionResult,
    CreatureState,
    Observation,
    UserInteraction,
)
from kodama.homeostasis.dynamics import predict_effect
from kodama.memory.retrieval import RetrievalMemory, RetrievedEpisode
from kodama.social.context_grounding import ContextGrounding
from kodama.world_model.change_detection import ChangingTransitionModel

FEATURES = dict(
    executive_policy=True,
    goal_commitment=True,
    intent_arbitration=True,
    change_detection=True,
    adaptive_learning=True,
    episodic_retrieval=True,
    active_perception=True,
    belief_policy=True,
    context_grounding=True,
)


def create(**changes):
    return CognitiveEngine.birth(
        CreatureConfig.seeded(83, readable_ids=["food"], **(FEATURES | changes))
    )


def advance(engine, steps=8):
    for _ in range(steps):
        engine.observe(Observation(source_id="food", food_available=True, user_present=True))
        for intent in engine.tick(1.0):
            engine.feedback(ActionResult(intent_id=intent.id, success=True))


@pytest.mark.parametrize("algorithm", ["bandit", "q_learning", "sarsa", "lin_ucb"])
def test_new_executive_is_empty_and_separate_from_research(algorithm):
    first = create(algorithm=algorithm)
    research = CognitiveEngine.create_research(first.config)
    research.interact(UserInteraction(text="private-cue"))
    advance(research)
    second = create(algorithm=algorithm)
    assert not second.executive.memory.records
    assert not second.executive.instructions.queue
    assert second.executive.learning.observations == 0
    assert second.executive.goals.current is None
    assert second.world.tracks == {}
    assert second.cognition.grounding.associations == {}
    assert second.get_cognition()["vocabulary"] == 0
    with pytest.raises(ValueError):
        CognitiveEngine.restore(research.save(), second.config)


@pytest.mark.parametrize(
    "field", ["learning", "memory", "goal", "instruction", "trace", "hidden_error"]
)
def test_newborn_cannot_hide_new_learned_state(field):
    engine = create()
    data = json.loads(engine.save())
    if field == "learning":
        data["executive"]["learning"]["observations"] = 1
    elif field == "memory":
        data["executive"]["memory"]["seen"] = 1
    elif field == "goal":
        data["executive"]["goals"]["started"] = 1
    elif field == "instruction":
        data["executive"]["instructions"]["sequence"] = 1
    elif field == "trace":
        data["executive"]["trace"]["selected"] = "eat"
    else:
        data["executive"]["learning"]["error_ema"] = 0.1
    before = engine.save()
    with pytest.raises(ValueError):
        engine.load(json.dumps(data).encode())
    assert engine.save() == before


def test_executive_restore_keeps_exact_future_including_pending():
    engine = create()
    advance(engine, 12)
    pending = engine.tick(1.0)
    clone = CognitiveEngine.restore(engine.save(), engine.config)
    for intent in pending:
        result = ActionResult(intent_id=intent.id, success=True, effectiveness=0.8)
        engine.feedback(result)
        clone.feedback(result)
    for _ in range(30):
        first, second = engine.tick(1.0), clone.tick(1.0)
        assert first == second
        assert engine.get_executive() == clone.get_executive()
        for intent in first:
            result = ActionResult(intent_id=intent.id, success=True, effectiveness=0.7)
            engine.feedback(result)
            clone.feedback(result)
    assert engine.world == clone.world
    assert engine.executive.memory.records == clone.executive.memory.records


def test_goal_suspends_and_resumes_only_if_still_needed():
    goals = GoalCommitment()
    state = CreatureState(boredom=0.85)
    assert goals.prepare(state, True) == "engage"
    crisis = CreatureState(energy=0.1, hunger=0.95, boredom=0.8)
    assert goals.prepare(crisis, True) == "nourish"
    assert goals.suspended[0].name == "engage"
    recovered = CreatureState(energy=0.95, hunger=0.05, boredom=0.8)
    assert goals.prepare(recovered, True) == "engage"
    assert goals.resumed == 1
    assert any(event["phase"] == "SUSPENDED" for event in goals.events)
    goals.prepare(CreatureState(energy=0.1, hunger=0.95, boredom=0.8), True)
    goals.prepare(CreatureState(energy=0.95, hunger=0.05, boredom=0.1), True)
    assert goals.suspended == []
    assert goals.abandoned >= 1


@pytest.mark.parametrize("action", [Action.EAT, Action.SLEEP, Action.PLAY, Action.APPROACH])
def test_understood_instruction_uses_learned_association_and_actual_completion(action):
    engine = create()
    state = CreatureState(
        energy=0.9, hunger=0.15, fatigue=0.1, boredom=0.8, loneliness=0.8, trust=0.95
    )
    if action == Action.EAT:
        state.hunger = 0.6
    if action == Action.SLEEP:
        state.fatigue = 0.65
    cue = "unseen-symbol-now-experienced"
    # これは公開学習機構への実行と事後評価。出生状態へ正解を登録しない。
    for _ in range(16):
        engine.cognition.grounding.instruction(cue)
        engine.cognition.grounding.executed_action(
            ACTION_INDEX[action], state, predict_effect(state, action), None
        )
        engine.cognition.grounding.evaluate(1.0, state)
    engine.runtime.state = state
    engine.interact(UserInteraction(text=cue))
    engine.observe(Observation(source_id="food", food_available=True, user_present=True))
    intent = engine.tick(1.0)[0]
    assert intent.action == action
    request = engine.executive.instructions.queue[-1]
    assert request.understanding == "UNDERSTOOD" and request.execution == "ACCEPTED"
    engine.feedback(ActionResult(intent_id=intent.id, success=True))
    if action == Action.PLAY:
        assert request.execution == "ACCEPTED"  # 一回選ぶだけで目的達成ではない。
        next_intent = engine.tick(1.0)[0]
        assert next_intent.action == Action.PLAY
        engine.feedback(ActionResult(intent_id=next_intent.id, success=True))
        assert request.execution == "COMPLETED"


def test_unknown_and_ambiguous_instruction_are_not_misinterpreted_by_mask():
    engine = create()
    engine.interact(UserInteraction(text="private-never-learned"))
    advance(engine, 1)
    item = engine.executive.instructions.queue[-1]
    assert item.understanding == "UNKNOWN" and item.execution == "DEFERRED"
    state = CreatureState()
    memory = ContextGrounding()
    for index in range(40):
        action = Action.EAT if index % 2 else Action.PLAY
        memory.instruction("ambiguous")
        memory.executed_action(ACTION_INDEX[action], state, predict_effect(state, action), None)
        memory.evaluate(1.0, state)
    assert interpret(memory, "ambiguous", state)[2] == "AMBIGUOUS"
    assert "private-never-learned" not in json.dumps(engine.get_executive())
    assert engine.bone()["vocabulary"] == {}


@pytest.mark.parametrize(
    "energy,hunger,fatigue", [(0.05, 0.95, 0.1), (0.8, 0.1, 0.95), (0.05, 0.95, 0.95)]
)
def test_emergency_never_obeys_unsafe_play_instruction(energy, hunger, fatigue):
    engine = create()
    state = CreatureState(energy=energy, hunger=hunger, fatigue=fatigue, trust=1)
    for _ in range(30):
        engine.cognition.grounding.instruction("cue")
        engine.cognition.grounding.executed_action(
            ACTION_INDEX[Action.PLAY], state, predict_effect(state, Action.PLAY), None
        )
        engine.cognition.grounding.evaluate(1.0, state)
    engine.runtime.state = state
    engine.interact(UserInteraction(text="cue"))
    advance(engine, 1)
    assert engine.runtime.last in [Action.EAT, Action.SLEEP, Action.REST, Action.RETURN_NEST]
    assert engine.executive.instructions.queue[-1].execution == "DEFERRED"
    assert engine.executive.trace.urgent


def test_explanation_is_frozen_actual_selection_and_public_copy():
    engine = create()
    advance(engine, 2)
    explanation = engine.get_executive()
    assert explanation["trace"]["selected"] == engine.runtime.last
    assert explanation["trace"]["selected"] not in explanation["trace"]["excluded"]
    frozen = copy.deepcopy(explanation["trace"])
    engine.runtime.state.hunger = 0.95
    assert engine.get_executive()["trace"] == frozen
    explanation["goal_events"][0]["reason"] = "tamper"
    assert engine.get_executive()["goal_events"][0]["reason"] != "tamper"


def test_change_detection_empty_birth_and_reverse_adaptation():
    world = ChangingTransitionModel(context="food")
    for index in range(30):
        world.tick = index
        world.update(2, [-0.1] * 7)
    key = "food\x1f2"
    assert world.tracks[key].detections == 0
    for index in range(30, 42):
        world.tick = index
        world.update(2, [0.1] * 7)
    assert world.tracks[key].detections >= 1
    assert world.tracks[key].archived is not None
    assert world.cells[key].mean[0] > 0.08


@pytest.mark.parametrize(
    "strategy", ["fifo", "lru", "frequency", "importance", "reservoir", "diversity", "sleep"]
)
def test_memory_capacity_and_retrieval_are_bounded(strategy):
    memory = RetrievalMemory(capacity=4)
    for tick in range(40):
        memory.retain(
            RetrievedEpisode(
                tick=tick,
                source="food",
                goal="nourish",
                action=Action.EAT,
                features=[0.5] * 7,
                outcome=[0.1] * 7,
                reward=0.1,
                error=0.01,
                reliability=0.9,
                success=True,
            ),
            strategy,
        )
        if strategy == "sleep":
            memory.consolidate()
        assert len(memory.records) <= 4
    found = memory.retrieve(CreatureState(tick=40), "food", "nourish", Action.EAT)
    assert len(found) <= 4
    assert not memory.retrieve(CreatureState(tick=40), "other", "nourish", Action.EAT)
    assert memory.seen == 40


def test_unknown_and_infeasible_stay_distinct_and_queue_expires():
    engine = create()
    state = CreatureState(trust=0.95)
    for _ in range(20):
        engine.cognition.grounding.instruction("experienced")
        engine.cognition.grounding.executed_action(
            ACTION_INDEX[Action.EAT], state, predict_effect(state, Action.EAT), None
        )
        engine.cognition.grounding.evaluate(1, state)
    engine.interact(UserInteraction(text="experienced"))
    engine.observe(Observation(source_id="food", food_available=False))
    engine.tick(1.0)
    assert engine.executive.instructions.queue[-1].understanding == "UNDERSTOOD"
    assert engine.executive.instructions.queue[-1].execution == "BLOCKED"
    for index in range(10):
        engine.executive.instructions.receive(f"unknown{index}", engine.runtime.state.tick)
    assert len(engine.executive.instructions.queue) == 4
    engine.runtime.state.tick += 49
    engine.executive.instructions.consider(
        engine.cognition.grounding, engine.runtime.state, engine.config, set()
    )
    assert all(item.execution == "DECLINED" for item in engine.executive.instructions.queue)


def test_independent_final_safety_guard_rejects_bad_controller_output():
    from kodama.core.contracts import CandidateScore

    engine = create()
    forbidden = CandidateScore(
        action=Action.EXPORT_BONE,
        homeostasis=0,
        learned=100,
        curiosity=0,
        personality=0,
        social=0,
        cost=0,
        risk=0,
        total=100,
    )
    engine.executive.choose = lambda *args: (forbidden, [forbidden])
    with pytest.raises(ValueError):
        engine.tick(1.0)
    assert engine.runtime.pending is None


def test_old_v03_record_restores_without_fabricating_new_knowledge():
    engine = CognitiveEngine.birth(CreatureConfig.seeded(1))
    advance_without_source = engine.tick(1.0)
    for intent in advance_without_source:
        engine.feedback(ActionResult(intent_id=intent.id, success=True))
    data = json.loads(engine.save())
    data["version"] = 3
    del data["executive"]
    restored = CognitiveEngine.restore(json.dumps(data).encode(), engine.config)
    assert restored.runtime.state == engine.runtime.state
    assert restored.executive.learning.observations == 0
    assert restored.executive.memory.records == []


@pytest.mark.parametrize(
    "path", [["learning", "error_ema"], ["memory", "capacity"], ["instructions", "sequence"]]
)
def test_malformed_executive_restore_does_not_partially_apply(path):
    engine = create()
    advance(engine)
    before = engine.save()
    data = json.loads(before)
    data["executive"][path[0]][path[1]] = -1
    with pytest.raises(ValueError):
        engine.load(json.dumps(data).encode())
    assert before == engine.save()
