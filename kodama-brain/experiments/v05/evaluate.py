"""外部目的と未知の効果を実行経験から学ぶ。真値は環境側だけが持つ。"""
# ruff: noqa: E402

import argparse
import copy

from common import BASE, PROFILES, freeze, save
from goals_eval import STATES, episode
from instructions import reset_situation

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.goals import GOALS, goal_complete
from kodama.core.contracts import Action, ActionResult, CreatureState, Observation


def create(seed, profile, reward="legacy"):
    config = CreatureConfig.seeded(
        seed,
        purpose="research",
        readable_ids=["food_a", "food_b"],
        **(BASE | PROFILES[profile] | dict(reward_mode=reward)),
    )
    config = config.model_copy(
        update={"genome": config.genome.model_copy(update={"lifespan": 1e7})}
    )
    return CognitiveEngine.create_research(config)


def novel_episode(engine, index, reverse=False):
    goal = 1 if index % 2 == 0 else 2
    source = "food_a" if goal == 1 else "food_b"
    reset_situation(
        engine,
        CreatureState(**STATES[goal], tick=engine.runtime.state.tick, age=engine.runtime.state.age),
    )
    failed = 0
    for step in range(24):
        engine.observe(Observation(source_id=source, food_available=True, user_present=True))
        intent = engine.tick(1.0)[0]
        ineffective = (goal == 1 and intent.action == Action.SLEEP) or (
            goal == 2 and intent.action == Action.PLAY
        )
        if reverse:
            ineffective = (goal == 1 and intent.action in [Action.REST, Action.RETURN_NEST]) or (
                goal == 2 and intent.action == Action.EXPLORE
            )
        effect = 0.0 if ineffective else 0.85
        engine.feedback(ActionResult(intent_id=intent.id, success=effect > 0, effectiveness=effect))
        failed += effect == 0
        if goal_complete(GOALS[goal], engine.get_state()):
            return dict(success=True, actions=step + 1, failed_actions=failed)
    return dict(success=False, actions=24, failed_actions=failed)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--task", choices=["goals", "novel", "reward"], default="goals")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    source = freeze(args.final)
    seeds = range(30000, 30020) if args.task != "novel" else range(31000, 31020)
    if not args.final:
        seeds = range(20000, 20005)
    profiles = (
        ["E", "fixed_utility", "selected"]
        if args.final
        else ["E", "fixed_utility", "fixed", "bounded", "shrink", "uncertainty", "context"]
    )
    rewards = (
        ["legacy", "action_progress", "goal", "potential"] if args.task == "reward" else ["legacy"]
    )
    if args.task == "reward":
        profiles = ["E"]
    rows = []
    for seed in seeds:
        for profile in profiles:
            for reward in rewards:
                engine = create(seed, profile, reward)
                previous = 0
                history = []
                for experiences in [0, 4, 16, 64, 128, 256]:
                    for index in range(previous, experiences):
                        if args.task == "novel":
                            history.append(novel_episode(engine, index, index >= 128))
                        else:
                            episode(engine, index % 4, seed + index)
                    for goal in range(4 if args.task != "novel" else 2):
                        clone = copy.deepcopy(engine)
                        result = (
                            novel_episode(clone, goal, experiences > 128)
                            if args.task == "novel"
                            else dict(
                                zip(
                                    ["success", "actions"],
                                    episode(clone, goal, seed + 100000 + goal * 19),
                                    strict=True,
                                )
                            )
                        )
                        rows.append(
                            dict(
                                seed=seed,
                                profile=profile,
                                reward=reward,
                                experiences=experiences,
                                actual_feedback=engine.runtime.diagnostics.completed,
                                recovery_episodes=next(
                                    (
                                        j + 16 - 128
                                        for j in range(128, len(history) - 15)
                                        if sum(r["success"] for r in history[j : j + 16]) >= 12
                                    ),
                                    None,
                                ),
                                goal=goal,
                                **result,
                            )
                        )
                    previous = experiences
        print(args.name, seed, flush=True)
    save(args.name, rows, source, task=args.task, final=args.final)


if __name__ == "__main__":
    main()
