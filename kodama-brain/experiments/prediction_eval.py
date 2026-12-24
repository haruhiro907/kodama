"""学習用遷移と独立の実行系列で1/3/5段予測を比較する。"""

import json
from pathlib import Path

from kodama.core.contracts import ACTIONS, CreatureState
from kodama.core.random import RandomStream
from kodama.homeostasis.dynamics import apply_effect, metabolize, predict_effect
from kodama.world_model.transition import TransitionModel

ROOT = Path(__file__).resolve().parent


def random_state(random):
    state = CreatureState()
    state.set_vector([0.2 + 0.6 * random.unit() for _ in range(7)])
    return state


def main():
    rows = []
    for seed in range(200, 210):
        random = RandomStream.seeded(seed)
        world = TransitionModel()
        for _ in range(300):
            state = random_state(random)
            action = ACTIONS[int(random.unit() * 13)]
            nominal = predict_effect(state, action)
            actual = state.model_copy()
            apply_effect(actual, action, 0.7)
            world.update(
                ACTIONS.index(action),
                [
                    value - base
                    for value, base in zip(actual.vector(), nominal.vector(), strict=True)
                ],
            )
        for horizon in [1, 3, 5]:
            nominal_error = learned_error = 0.0
            for _ in range(100):
                actual = random_state(random)
                nominal = actual.model_copy()
                learned = actual.model_copy()
                for depth in range(horizon):
                    action = ACTIONS[int(random.unit() * 13)]
                    if depth:
                        for state in [actual, nominal, learned]:
                            metabolize(state, 1.0, 1.0)
                    apply_effect(actual, action, 0.6 + 0.2 * random.unit())
                    nominal = predict_effect(nominal, action)
                    learned, _ = world.predict(learned, action)
                nominal_error += (
                    sum(
                        (a - b) ** 2 for a, b in zip(actual.vector(), nominal.vector(), strict=True)
                    )
                    / 7
                )
                learned_error += (
                    sum(
                        (a - b) ** 2 for a, b in zip(actual.vector(), learned.vector(), strict=True)
                    )
                    / 7
                )
            rows.append(
                dict(
                    seed=seed,
                    horizon=horizon,
                    nominal_mse=nominal_error / 100,
                    learned_mse=learned_error / 100,
                )
            )
    (ROOT / "results/prediction-v02.json").write_text(
        json.dumps(
            {
                "note": "constant hidden effectiveness with independent transition samples; point forecast and variance proxy, not calibrated predictive distribution",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
