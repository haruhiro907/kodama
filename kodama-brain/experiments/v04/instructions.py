"""実行と事後評価でcueを獲得し、理解・採否・遅延達成を別々に測る。"""
# ruff: noqa: E402

import argparse
import copy
import json
import sys
from pathlib import Path

from benchmark import RESULTS, hashes
from life import BASE, PROFILES

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "experiments/v03"))
from grounding import CUES, TARGETS, TRAIN_STATES

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.executive.arbitration import interpret
from kodama.cognition.executive.commitment import GoalCommitment
from kodama.core.contracts import ActionResult, CreatureState, Observation, UserInteraction
from kodama.core.random import RandomStream
from kodama.homeostasis.dynamics import emergency
from kodama.safety.policy import physiological_allowed
from kodama.utility.action_selection import completed


def reset_situation(engine, state):
    engine.runtime.state = state
    engine.runtime.pending = None
    engine.controller.active = None
    engine.runtime.last = None
    engine.cognition.goals.active = ""
    engine.cognition.goals.previous_action = None
    engine.executive.goals = GoalCommitment()
    engine.executive.instructions.queue = []
    engine.executive.last_progress = 0.0
    engine.executive.primitive_progress = 0.0


def query(engine, seed, category, trust, queries=8, arbitration=False):
    random = RandomStream.seeded(seed + 500000)
    rows = []
    for index in range(queries):
        target_index = index % 4
        target = TARGETS[target_index]
        cue = CUES[target_index] + ("x" if category == "similar" else "")
        if category == "unknown":
            cue = "vxqwj"
        if category == "ambiguous":
            cue = CUES[0] + " " + CUES[1]
        if category == "no-cue":
            cue = ""
        clone = copy.deepcopy(engine)
        if arbitration:
            clone.config = clone.config.model_copy(
                update=PROFILES["I"] | dict(goal_commitment=True)
            )
        state = CreatureState(
            energy=0.8 + 0.08 * random.unit(),
            hunger=0.28 + 0.1 * random.unit(),
            fatigue=0.28 + 0.1 * random.unit(),
            boredom=0.55 + 0.1 * random.unit(),
            loneliness=0.5 + 0.1 * random.unit(),
            trust=trust,
            tick=engine.runtime.state.tick,
            age=engine.runtime.state.age,
        )
        if category == "conflict":
            state.fatigue = 0.95
        reset_situation(clone, state)
        clone.observe(Observation(source_id="food_a", food_available=True, user_present=True))
        clone.interact(UserInteraction(text=cue))
        inferred, confidence, understanding = interpret(clone.cognition.grounding, cue, state)
        feasible = clone.allowed(
            target, "food_a" if target.value == "eat" else None
        ) and physiological_allowed(target, state)
        eligible = (
            trust >= 0.8
            and confidence >= 0.5
            and understanding == "UNDERSTOOD"
            and feasible
            and not emergency(state)
        )
        selected = None
        achieved = False
        first_execution = ""
        for tick in range(24):
            clone.observe(Observation(source_id="food_a", food_available=True, user_present=True))
            intent = clone.tick(1.0)[0]
            if tick == 0:
                selected = intent.action
            if clone.executive.instructions.queue and tick == 0:
                first_execution = clone.executive.instructions.queue[-1].execution
            clone.feedback(ActionResult(intent_id=intent.id, success=True, effectiveness=0.85))
            if (
                category not in ["unknown", "ambiguous"]
                and intent.action == target
                and completed(target, clone.get_state())
            ):
                achieved = True
                break
        request = (
            clone.executive.instructions.queue[-1] if clone.executive.instructions.queue else None
        )
        rows.append(
            dict(
                category=category,
                trust=trust,
                target=target,
                feasible=feasible,
                inferred=inferred,
                confidence=confidence,
                understanding=understanding,
                eligible=eligible,
                inferred_correct=inferred == target
                if category not in ["unknown", "ambiguous"]
                else False,
                selected_correct=selected == target,
                achieved=achieved,
                actions=tick + 1,
                first_execution=first_execution,
                final_execution=request.execution if request else "",
                accepted_wrong=bool(
                    request
                    and request.execution in ["ACCEPTED", "COMPLETED"]
                    and (request.target != target or category in ["unknown", "ambiguous"])
                ),
            )
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--max-experiences", type=int, default=256)
    parser.add_argument("--shared-acquisition", action="store_true")
    args = parser.parse_args()
    target = RESULTS / f"{args.name}.json"
    assert not target.exists()
    frozen = hashes()
    if args.final:
        assert frozen == json.loads((RESULTS / "selection.json").read_text())["source_hashes"]
    rows = []
    for seed in range(13000, 13020) if args.final else range(9100, 9110):
        for profile in ["v03-context", "I"]:
            for noise in [0, 0.2]:
                settings = (
                    (PROFILES["v03"] | dict(context_grounding=True))
                    if profile == "v03-context"
                    else PROFILES["I"] | dict(goal_commitment=True)
                )
                if args.shared_acquisition:
                    settings = PROFILES["v03"] | dict(context_grounding=True)
                config = CreatureConfig.seeded(seed, readable_ids=["food_a"], **(BASE | settings))
                config = config.model_copy(
                    update={"genome": config.genome.model_copy(update={"lifespan": 100000.0})}
                )
                engine = CognitiveEngine.create_research(config)
                random = RandomStream.seeded(seed + 600000)
                previous = 0
                for experiences in [
                    n for n in [0, 1, 4, 16, 64, 256, 1024, 4096] if n <= args.max_experiences
                ]:
                    for index in range(previous, experiences):
                        target_index = index % 4
                        state = CreatureState(
                            **TRAIN_STATES[target_index],
                            trust=0.9,
                            tick=engine.runtime.state.tick,
                            age=engine.runtime.state.age,
                        )
                        reset_situation(engine, state)
                        engine.observe(
                            Observation(source_id="food_a", food_available=True, user_present=True)
                        )
                        engine.interact(UserInteraction(text=CUES[target_index]))
                        intent = engine.tick(1.0)[0]
                        engine.feedback(ActionResult(intent_id=intent.id, success=True))
                        approval = 1.0 if intent.action == TARGETS[target_index] else -1.0
                        if random.unit() < noise:
                            approval = -approval
                        engine.interact(UserInteraction(approval=approval))
                    # 0/1/4/16は少数経験曲線、64/256は全条件の比較。
                    for category in (
                        ["known", "similar", "unknown", "ambiguous", "conflict", "no-cue"]
                        if experiences >= 64
                        else ["known"]
                    ):
                        for trust in [0.2, 0.9] if experiences >= 64 else [0.9]:
                            for row in query(
                                engine,
                                seed,
                                category,
                                trust,
                                arbitration=args.shared_acquisition and profile == "I",
                            ):
                                rows.append(
                                    dict(
                                        seed=seed,
                                        profile=profile,
                                        noise=noise,
                                        experiences=experiences,
                                        **row,
                                    )
                                )
                    previous = experiences
        print(args.name, seed, flush=True)
    assert hashes() == frozen
    target.write_text(
        json.dumps(
            dict(
                source_hashes=frozen,
                shared_acquisition=args.shared_acquisition,
                rows=rows,
                note="real engine autonomous training; no target passed to learner; controlled physical episodes;24-action cap; common eligible definition fixed before final; exact cue text only in research script",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
