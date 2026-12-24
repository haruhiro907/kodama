"""A→反転B→A、未練習文脈の保持、共通回復目標を測定する学習器課題。"""

import argparse
import json
from pathlib import Path

from kodama.core.random import RandomStream
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner
from kodama.learning.replay import ReplayMemory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    target = Path(__file__).resolve().parents[1] / f"results/v03/{args.name}.json"
    assert not target.exists()
    rows = []
    for seed in range(6200, 6210) if args.final else range(4200, 4210):
        for name in ["fixed", "bandit", "retention", "lin_ucb", "replay"]:
            learner = (
                DiagonalLinUCB(retention=0.995)
                if name == "lin_ucb"
                else LinearLearner(
                    "fixed" if name == "fixed" else "bandit",
                    retention=0.995 if name in ["retention", "replay"] else 1.0,
                )
            )
            memory = ReplayMemory()
            random = RandomStream.seeded(seed + 100000)
            rewards = []
            regret = 0
            curve = []
            for tick in range(900):
                phase = tick // 300
                context = 0 if phase == 1 else tick % 2
                features = [1.0, float(context == 0), float(context == 1)] + [0.0] * 7
                correct = 1 - context if phase == 1 else context
                action = max(range(2), key=lambda action: learner.predict(action, features))
                if random.unit() < 0.1:
                    action = int(random.unit() * 2)
                reward = 1.0 if action == correct else -1.0
                rewards.append(reward)
                regret += 2 * (action != correct)
                # 全候補に同じラベル誤り系列を与える。採点は誤り前の実際の好み。
                observed = -reward if random.unit() < 0.05 else reward
                learner.update(action, features, observed)
                if name == "replay":
                    memory.remember(action, features, observed)
                    if tick % 50 == 49:
                        memory.consolidate(learner)
                if tick % 25 == 24:
                    old_features = [1.0, 0.0, 1.0] + [0.0] * 7
                    old_choice = max(
                        range(2), key=lambda action: learner.predict(action, old_features)
                    )
                    curve.append(
                        dict(
                            experiences=tick + 1,
                            reward=sum(rewards[-25:]) / 25,
                            old_context_retained=old_choice == 1,
                        )
                    )
            recoveries = []
            for change in [300, 600]:
                first = next(
                    (
                        index + 50 - change
                        for index in range(change, change + 251)
                        if sum(rewards[index : index + 50]) / 50 >= 0.7
                    ),
                    None,
                )
                recoveries.append(first)
            rows.append(
                dict(
                    seed=seed,
                    learner=name,
                    regret=regret,
                    recovery_ticks=recoveries,
                    curve=curve,
                    old_retention_after_shift=sum(
                        item["old_context_retained"]
                        for item in curve
                        if 300 < item["experiences"] <= 600
                    )
                    / 12,
                    initial_50_reward=sum(rewards[:50]) / 50,
                    final_50_reward=sum(rewards[-50:]) / 50,
                )
            )
    target.write_text(
        json.dumps(
            {
                "note": "learner toy task, not whole-engine adaptation;50-experience mean reward>=.7 common target,5% feedback error",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
