"""実際のcue→選択→結果→評価で訓練し、推定と実選択を別々に採点する。"""

import argparse
import copy
import json
from pathlib import Path

from life import BASE

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import (
    ACTION_INDEX,
    Action,
    ActionResult,
    CreatureState,
    Observation,
    UserInteraction,
)
from kodama.core.random import RandomStream
from kodama.safety.policy import physiological_allowed

TARGETS = [Action.EAT, Action.SLEEP, Action.PLAY, Action.APPROACH]
CUES = ["zunaka", "memori", "talupo", "nosira"]
TRAIN_STATES = [
    dict(hunger=0.75, energy=0.3, fatigue=0.1, boredom=0.1, loneliness=0.1),
    dict(hunger=0.1, energy=0.6, fatigue=0.75, boredom=0.1, loneliness=0.1),
    dict(hunger=0.15, energy=0.7, fatigue=0.1, boredom=0.85, loneliness=0.1),
    dict(hunger=0.15, energy=0.7, fatigue=0.1, boredom=0.1, loneliness=0.85),
]


def query(engine, seed, category, queries=40):
    random = RandomStream.seeded(seed + 80000)
    rows = []
    for index in range(queries):
        target_index = index % 4
        target = TARGETS[target_index]
        cue = CUES[target_index] + ("x" if category == "similar" else "")
        if category == "unknown":
            cue = "vexif"
        clone = copy.deepcopy(engine)
        # 未使用状態は学習状態と分布が違う。半数は生命危機を含める。
        clone.runtime.state = CreatureState(
            energy=0.3 + 0.5 * random.unit(),
            hunger=0.2 + 0.6 * random.unit(),
            fatigue=0.15 + 0.65 * random.unit(),
            boredom=0.2 + 0.6 * random.unit(),
            loneliness=0.2 + 0.6 * random.unit(),
            tick=engine.runtime.state.tick,
            age=engine.runtime.state.age,
        )
        if category == "conflict":
            clone.runtime.state.fatigue = 0.95
        clone.observe(Observation(source_id="food_a", food_available=True, user_present=True))
        clone.interact(UserInteraction(text=cue))
        allowed = [
            action
            for action in TARGETS
            if clone.allowed(action, "food_a" if action == Action.EAT else None)
            and physiological_allowed(action, clone.get_state())
        ]
        feasible = target in allowed
        if clone.config.context_grounding:
            scores, confidence, entropy = clone.cognition.grounding.infer(cue, clone.get_state())
        else:
            scores, uncertainty = clone.social.values(clone.config.grounding_mode)
            confidence = 1 - uncertainty
            entropy = clone.social.entropy(clone.config.grounding_mode)
        best = (
            max(allowed, key=lambda action: scores[ACTION_INDEX[action]])
            if allowed and any(scores)
            else None
        )
        actual = clone.tick(1.0)[0].action
        rows.append(
            dict(
                category=category,
                target=target,
                feasible=feasible,
                inferred=best,
                selected=actual,
                inferred_correct=best == target,
                selected_correct=actual == target,
                confidence=confidence,
                entropy=entropy,
            )
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    target = Path(__file__).resolve().parents[1] / f"results/v03/{args.name}.json"
    assert not target.exists()
    rows = []
    for seed in range(6100, 6110) if args.final else range(4100, 4110):
        for profile in ["v02", "context"]:
            for error_rate in [0.0, 0.2]:
                engine = CognitiveEngine.create_research(
                    CreatureConfig.seeded(
                        seed,
                        readable_ids=["food_a"],
                        context_grounding=profile == "context",
                        concept_learning=profile == "context",
                        **BASE,
                    )
                )
                random = RandomStream.seeded(seed + 90000)
                previous = 0
                for experiences in [0, 4, 16, 64]:
                    for index in range(previous, experiences):
                        target_index = index % 4
                        # 語彙の意味を注入せず、生理状況で選んだ実際の行動だけを評価する。
                        state = CreatureState(
                            **TRAIN_STATES[target_index],
                            tick=engine.runtime.state.tick,
                            age=engine.runtime.state.age,
                        )
                        engine.runtime.state = state
                        engine.observe(
                            Observation(source_id="food_a", food_available=True, user_present=True)
                        )
                        engine.interact(UserInteraction(text=CUES[target_index]))
                        intent = engine.tick(1.0)[0]
                        engine.feedback(ActionResult(intent_id=intent.id, success=True))
                        approval = 1.0 if intent.action == TARGETS[target_index] else -1.0
                        if random.unit() < error_rate:
                            approval = -approval
                        engine.interact(UserInteraction(approval=approval))
                    for category in ["known", "similar", "unknown", "conflict"]:
                        measurements = query(engine, seed, category)
                        for row in measurements:
                            rows.append(
                                dict(
                                    seed=seed,
                                    profile=profile,
                                    error_rate=error_rate,
                                    experiences=experiences,
                                    **row,
                                )
                            )
                    previous = experiences
        print(f"grounding seed {seed}", flush=True)
    target.write_text(
        json.dumps(
            {
                "note": "real engine actions trained in controlled physiological situations; independent states; no gold intention passed to engine",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
