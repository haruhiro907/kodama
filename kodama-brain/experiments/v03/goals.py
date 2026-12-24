"""共通の外部目的を全候補に採点し、獲得した計画価値を分離する。"""

import argparse
import copy
import json
from pathlib import Path

from life import BASE

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.goals import GOALS, goal_complete
from kodama.core.contracts import Action, ActionResult, CreatureState, Observation
from kodama.core.random import RandomStream

STATES = [
    dict(energy=0.3, hunger=0.75, fatigue=0.1, boredom=0.1, loneliness=0.1),
    dict(energy=0.6, hunger=0.1, fatigue=0.75, boredom=0.1, loneliness=0.1),
    dict(energy=0.7, hunger=0.15, fatigue=0.1, boredom=0.8, loneliness=0.1),
    dict(energy=0.7, hunger=0.15, fatigue=0.1, boredom=0.1, loneliness=0.8),
]


def episode(engine, goal_index, seed, max_steps=24):
    random = RandomStream.seeded(seed)
    initial = STATES[goal_index] | {
        "energy": max(0.2, STATES[goal_index]["energy"] + 0.05 * (random.unit() - 0.5))
    }
    engine.runtime.state = CreatureState(
        **initial, age=engine.runtime.state.age, tick=engine.runtime.state.tick
    )
    # 評価episodeを切り替える。学習済み価値は保持し、前の目的の保留状態だけを終了する。
    planner = engine.cognition.goals
    planner.active = ""
    planner.previous_action = None
    planner.last_primitive = 14
    actions = 0
    for _ in range(max_steps):
        engine.observe(Observation(source_id="food_a", food_available=True, user_present=True))
        for intent in engine.tick(1.0):
            if intent.action == Action.EXPORT_BONE:
                continue
            actions += 1
            success = random.unit() > 0.1
            engine.feedback(ActionResult(intent_id=intent.id, success=success, effectiveness=0.75))
        if goal_complete(GOALS[goal_index], engine.get_state()):
            return True, actions
    return False, actions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    target = Path(__file__).resolve().parents[1] / f"results/v03/{args.name}.json"
    assert not target.exists()
    rows = []
    for seed in range(6400, 6410) if args.final else range(4400, 4410):
        for profile in ["v02", "goal"]:
            config = CreatureConfig.seeded(
                seed, readable_ids=["food_a"], goal_policy=profile == "goal", **BASE
            )
            config = config.model_copy(
                update={"genome": config.genome.model_copy(update={"lifespan": 10000.0})}
            )
            engine = CognitiveEngine.create_research(config)
            previous = 0
            for experiences in [0, 4, 16, 64]:
                for index in range(previous, experiences):
                    episode(engine, index % 4, seed + index)
                for variant in (
                    ["trained", "plan-values-cleared"] if profile == "goal" else ["trained"]
                ):
                    for goal in range(4):
                        for query in range(5):
                            clone = copy.deepcopy(engine)
                            if variant == "plan-values-cleared":
                                clone.cognition.goals.plan_values = {}
                                clone.cognition.goals.option_values = {}
                            success, actions = episode(
                                clone, goal, seed + 200000 + query * 17 + goal
                            )
                            rows.append(
                                dict(
                                    seed=seed,
                                    profile=profile,
                                    variant=variant,
                                    training_episodes=experiences,
                                    goal=GOALS[goal],
                                    success=success,
                                    actions=actions,
                                )
                            )
                previous = experiences
        print(f"goals seed {seed}", flush=True)
    target.write_text(
        json.dumps(
            {
                "note": "controlled episodic physiological tasks, same external goals and24-action cap; learned plan values cleared only in research ablation",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
