"""学習速度・好み反転・忘却の比較。個体への初期パラメータ転用は禁止。"""

import json
from pathlib import Path

from kodama.core.random import RandomStream
from kodama.learning.lin_ucb import DiagonalLinUCB
from kodama.learning.linear import LinearLearner

ROOT = Path(__file__).resolve().parent


def main():
    rows = []
    for seed in range(200, 210):
        for name in ["fixed", "bandit", "recency", "lin_ucb", "sarsa"]:
            learner = (
                DiagonalLinUCB(retention=0.98)
                if name == "lin_ucb"
                else LinearLearner(
                    "fixed" if name == "fixed" else "sarsa" if name == "sarsa" else "bandit",
                    retention=0.98 if name == "recency" else 1.0,
                )
            )
            random = RandomStream.seeded(seed)
            features = [1.0] + [0.0] * 9
            rewards = []
            regret = 0.0
            first_recovery = None
            for tick in range(1000):
                values = [learner.predict(action, features) for action in range(2)]
                if isinstance(learner, DiagonalLinUCB):
                    values = [
                        value + learner.uncertainty(action, features)
                        for action, value in enumerate(values)
                    ]
                action = (
                    int(random.unit() * 2)
                    if random.unit() < 0.1
                    else max(range(2), key=lambda action: values[action])
                )
                preferred = 0 if tick < 500 else 1
                reward = 1.0 if action == preferred else -1.0
                regret += 1 - reward
                rewards.append(reward)
                learner.update(action, features, reward, bootstrap=0.0)
                if (
                    tick >= 549
                    and len(rewards) >= 50
                    and sum(rewards[-50:]) / 50 >= 0.7
                    and first_recovery is None
                ):
                    first_recovery = tick - 500
            rows.append(
                dict(
                    seed=seed,
                    learner=name,
                    initial_50_reward=sum(rewards[:50]) / 50,
                    end_first_phase_reward=sum(rewards[450:500]) / 50,
                    post_shift_50_reward=sum(rewards[500:550]) / 50,
                    final_reward=sum(rewards[-50:]) / 50,
                    recovery_ticks=first_recovery,
                    cumulative_regret=regret,
                    learning_curve=[
                        sum(rewards[index : index + 50]) / 50 for index in range(0, 1000, 50)
                    ],
                )
            )
    (ROOT / "results/adaptation-v02-corrected.json").write_text(
        json.dumps(
            {
                "task": "two simulated user preferences, reversal at500, .1 exploration; bandit reward benchmark, not whole-engine adaptation",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
