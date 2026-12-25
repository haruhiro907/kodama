"""研究からの混入、本人再起動、死亡、同一遺伝子の後天差を独立に検証する。"""

import json
from pathlib import Path

import pytest

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Action, ActionResult, AuthorizedText, Observation, UserInteraction
from kodama.lifecycle.identity import LifePhase

ADVANCED = dict(
    goal_policy=True,
    belief_policy=True,
    context_grounding=True,
    concept_learning=True,
    sleep_replay=True,
    adaptive_world=True,
    language_mode="ppm",
    grounding_mode="reward",
)


def config(seed=77, **changes):
    return CreatureConfig.seeded(
        seed, readable_ids=["food"], nest_ids=["nest"], **ADVANCED, **changes
    )


def live(engine, steps=20, text="研究のみの単語を獲得する。"):
    engine.ingest_text(AuthorizedText(source_id="food", text=text * 8))
    for _ in range(steps):
        engine.interact(UserInteraction(text="untrained-cue"))
        engine.observe(Observation(source_id="food", food_available=True, user_present=True))
        for intent in engine.tick(1.0):
            if intent.action != Action.EXPORT_BONE:
                engine.feedback(ActionResult(intent_id=intent.id, success=True))
                engine.interact(UserInteraction(approval=1.0))


def assert_newborn(engine):
    assert engine.get_cognition()["life"]["phase"] == "NEWBORN"
    assert engine.get_state().knowledge == 0
    assert engine.language.vocabulary() == {}
    assert engine.language.contexts == {}
    assert engine.memory.episodes == [] and engine.memory.sensory == []
    assert engine.social.associations == {}
    assert all(count == 0 for count in engine.learner.visits)
    assert all(count == 0 for count in engine.world.count)
    if hasattr(engine.learner, "weights"):
        assert all(value == 0 for row in engine.learner.weights for value in row)
    assert engine.world.cells == {}
    audit = engine.get_cognition()
    assert all(
        audit[key] == 0
        for key in [
            "belief_sources",
            "plan_entries",
            "option_updates",
            "grounding_entries",
            "concepts",
            "replay_records",
        ]
    )
    assert engine.cognition.grounding.infer("unknown", engine.get_state()) == (
        [0.0] * 14,
        0.0,
        pytest.approx(2.6390573296),
    )


@pytest.mark.parametrize("algorithm", ["bandit", "q_learning", "sarsa", "lin_ucb"])
def test_research_never_supplies_initial_knowledge(algorithm):
    research = CognitiveEngine.create_research(config(algorithm=algorithm))
    live(research)
    assert research.cognition.life.phase == LifePhase.RESEARCH
    assert research.language.vocabulary()
    assert any(research.world.count)
    assert research.memory.episodes
    assert research.cognition.grounding.associations
    newborn = CognitiveEngine.birth(config(algorithm=algorithm))
    assert_newborn(newborn)
    with pytest.raises(ValueError):
        newborn.load(research.save())
    with pytest.raises(ValueError):
        CognitiveEngine.restore(research.save(), newborn.config)
    with pytest.raises(ValueError):
        CognitiveEngine.birth(research.save())
    restored = CognitiveEngine.restore_research(research.save(), research.config)
    assert restored.cognition.life.phase == LifePhase.RESEARCH
    assert restored.language.contexts == research.language.contexts


def test_restart_preserves_own_lifetime_including_pending():
    original = CognitiveEngine.birth(config())
    live(original, 8)
    original.interact(UserInteraction(text="restart-cue"))
    pending = original.tick(1.0)
    restored = CognitiveEngine.restore(original.save(), original.config)
    assert restored.cognition.life.phase == LifePhase.RESTORED
    assert restored.cognition.life.experience_events == original.cognition.life.experience_events
    assert restored.world.cells == original.world.cells
    assert restored.cognition.grounding == original.cognition.grounding
    assert restored.learner == original.learner
    for intent in pending:
        result = ActionResult(intent_id=intent.id, success=True, effectiveness=0.7)
        original.feedback(result)
        restored.feedback(result)
    for _ in range(40):
        first = original.tick(1.0)
        second = restored.tick(1.0)
        assert first == second
        for intent in first:
            result = ActionResult(intent_id=intent.id, success=True, effectiveness=0.7)
            original.feedback(result)
            restored.feedback(result)
    assert original.world == restored.world
    assert original.cognition.goals == restored.cognition.goals


def test_individual_mutable_learning_is_never_shared():
    first = CognitiveEngine.birth(config(instance_id="one"))
    second = CognitiveEngine.birth(config(instance_id="two"))
    assert first.config.genome == second.config.genome
    live(first, 12)
    assert_newborn(second)
    with pytest.raises(ValueError):
        second.load(first.save())


def test_dead_is_absorbing_and_host_tombstone_rejects_old_checkpoint():
    settings = config()
    settings = settings.model_copy(
        update={"genome": settings.genome.model_copy(update={"lifespan": 2.0})}
    )
    engine = CognitiveEngine.birth(settings)
    alive = engine.save()
    engine.tick(1.0)
    engine.tick(1.0)
    assert engine.cognition.life.phase == LifePhase.DECEASED
    with pytest.raises(ValueError):
        engine.load(alive)
    with pytest.raises(ValueError):
        CognitiveEngine.restore(alive, settings, deceased_ids=frozenset([settings.instance_id]))
    restored = CognitiveEngine.restore(engine.save(), settings)
    assert not restored.get_state().alive
    assert restored.tick(1.0) == []
    with pytest.raises(ValueError):
        restored.ingest_text(AuthorizedText(source_id="food", text="restore"))


def test_same_genome_different_experience_forms_different_knowledge():
    first = CognitiveEngine.birth(config(instance_id="first"))
    second = CognitiveEngine.birth(config(instance_id="second"))
    live(first, 40, "庭で花を観察する。")
    live(second, 40, "A different room and table. ")
    assert first.config.genome == second.config.genome
    assert first.language.contexts != second.language.contexts
    # 同一遺伝子・同一乱数から異なる行動結果を経験させる。
    for _ in range(100):
        for engine, success in [(first, True), (second, False)]:
            engine.observe(Observation(source_id="food", food_available=True, user_present=True))
            for intent in engine.tick(1.0):
                engine.feedback(
                    ActionResult(
                        intent_id=intent.id, success=True, effectiveness=1.0 if success else 0.4
                    )
                )
    assert first.learner.weights != second.learner.weights
    assert first.runtime.diagnostics.action_counts != second.runtime.diagnostics.action_counts


@pytest.mark.parametrize(
    "field", ["life", "belief", "goals", "grounding", "concepts", "replay", "world"]
)
def test_v03_invalid_restore_is_atomic(field):
    engine = CognitiveEngine.birth(config())
    live(engine, 2)
    before = engine.save()
    data = json.loads(before)
    if field == "life":
        data["cognition"]["life"]["origin"] = "research"
    if field == "belief":
        data["cognition"]["beliefs"]["resources"]["food"]["positive"] = -1
    if field == "goals":
        data["cognition"]["goals"]["plan_values"]["bad"] = [1.0]
    if field == "grounding":
        data["cognition"]["grounding"]["associations"]["bad"] = {}
    if field == "concepts":
        data["cognition"]["concepts"]["clusters"][0]["center"] = []
    if field == "replay":
        data["cognition"]["replay"]["records"][0]["features"] = []
    if field == "world":
        next(iter(data["world"]["cells"].values()))["mean"] = []
    with pytest.raises(ValueError):
        engine.load(json.dumps(data).encode())
    assert before == engine.save()


def test_source_distribution_has_no_learned_assets():
    root = Path(__file__).resolve().parents[1] / "src/kodama"
    forbidden = {
        ".json",
        ".jsonl",
        ".npz",
        ".npy",
        ".pkl",
        ".pickle",
        ".pt",
        ".pth",
        ".bin",
        ".safetensors",
    }
    assert not [path for path in root.rglob("*") if path.suffix in forbidden]


def test_host_example_restart_uses_existing_individual(tmp_path):
    import subprocess
    import sys

    script = Path(__file__).resolve().parents[1] / "examples/persistent_life.py"

    def run(*options):
        result = subprocess.run(
            [sys.executable, str(script), "--directory", str(tmp_path), *options],
            capture_output=True,
            check=True,
            timeout=10,
        )
        return json.loads(result.stdout)

    first = run("--new", "--steps", "8")
    second = run("--steps", "2")
    assert first["cognition"]["life"]["instance_id"] == second["cognition"]["life"]["instance_id"]
    assert first["state"]["age"] == 8 and second["state"]["age"] == 10
    assert second["cognition"]["life"]["phase"] == "RESTORED"
    assert (
        second["cognition"]["life"]["experience_events"]
        > first["cognition"]["life"]["experience_events"]
    )
    third = run("--new", "--steps", "0")
    assert third["cognition"]["life"]["instance_id"] != second["cognition"]["life"]["instance_id"]
    assert third["state"]["age"] == 0
    assert third["cognition"]["life"]["phase"] == "NEWBORN"


def test_bone_is_explicit_learning_after_birth_never_initial_knowledge():
    original = CognitiveEngine.create_research(config())
    original.ingest_text(
        AuthorizedText(
            source_id="food",
            text="こだまの森。こだまの森。こだまの森。",
            export_approved_terms=["こだま"],
        )
    )
    engine = CognitiveEngine.birth(config(instance_id="inheritor"))
    assert_newborn(engine)
    engine.learn_bone("food", original.bone())
    assert engine.cognition.life.phase == LifePhase.LIVING
    assert engine.language.contexts
    assert not any(engine.learner.visits) and not any(engine.world.count)
    assert engine.bone()["vocabulary"] == {}  # 新しい公開同意を自動付与しない。
    with pytest.raises(ValueError):
        engine.learn_bone("outside", original.bone())


def test_cannot_label_existing_knowledge_as_newborn():
    engine = CognitiveEngine.birth(config())
    live(engine, 3)
    data = json.loads(engine.save())
    data["cognition"]["life"]["phase"] = "NEWBORN"
    data["cognition"]["life"]["experience_events"] = 0
    with pytest.raises(ValueError):
        engine.load(json.dumps(data).encode())


def test_protocol_reinitialization_cannot_erase_existing_lifetime():
    from kodama.integration.protocol import Protocol
    from kodama.persistence.snapshot import jsonable

    protocol = Protocol()
    assert protocol.request({"method": "tick", "data": 1.0})["ok"]
    before = protocol.engine.save()
    response = protocol.request({"method": "initialize", "data": jsonable(protocol.engine.config)})
    assert not response["ok"]
    assert before == protocol.engine.save()


def test_package_version_matches_current_release():
    import kodama

    assert kodama.__version__ == "0.5.0"


@pytest.mark.parametrize("hidden", ["weights", "world", "grounding"])
def test_newborn_snapshot_cannot_hide_values_behind_zero_visit_count(hidden):
    engine = CognitiveEngine.birth(config())
    data = json.loads(engine.save())
    if hidden == "weights":
        data["learner"]["weights"][0][0] = 0.4
    if hidden == "world":
        data["world"]["mean"][0][0] = 0.2
    if hidden == "grounding":
        data["social"]["associations"]["hidden"] = [0.1] * 14
    with pytest.raises(ValueError):
        engine.load(json.dumps(data).encode())
