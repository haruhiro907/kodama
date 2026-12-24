"""固定ソースの対象別予測を独立遷移と環境反転の前後で測る。"""

import json
import sys
from pathlib import Path

from benchmark import hashes

sys.path.append(str(Path(__file__).resolve().parents[1]))
from prediction_eval import random_state

from kodama.core.contracts import ACTIONS
from kodama.core.random import RandomStream
from kodama.homeostasis.dynamics import apply_effect, metabolize, predict_effect
from kodama.world_model.adaptive import AdaptiveTransitionModel
from kodama.world_model.transition import TransitionModel


def main():
    root = Path(__file__).resolve().parents[1] / "results/v03"
    target = root / "world-final.json"
    assert not target.exists()
    selection = json.loads((root / "selection.json").read_text())
    assert hashes() == selection["source_hashes"]
    rows = []
    for seed in range(6900, 6910):
        training = RandomStream.seeded(seed)
        models = {"global": TransitionModel(), "context": AdaptiveTransitionModel()}
        for phase, updates, effects in [
            ("before", 400, [0.5, 0.9]),
            ("changed", 0, [0.9, 0.5]),
            ("readapted", 80, [0.9, 0.5]),
        ]:
            for index in range(updates):
                source = index % 2
                state = random_state(training)
                action = ACTIONS[int(training.unit() * 13)]
                nominal = predict_effect(state, action)
                actual = state.model_copy()
                apply_effect(actual, action, effects[source])
                residual = [a - b for a, b in zip(actual.vector(), nominal.vector(), strict=True)]
                for model in models.values():
                    if isinstance(model, AdaptiveTransitionModel):
                        model.context = str(source)
                    model.update(ACTIONS.index(action), residual)
            for horizon in [1, 3, 5]:
                for name in ["nominal", "global", "context"]:
                    query = RandomStream.seeded(seed + 100000 + horizon)
                    error = 0.0
                    for index in range(100):
                        source = index % 2
                        actual = random_state(query)
                        predicted = actual.model_copy()
                        for depth in range(horizon):
                            action = ACTIONS[int(query.unit() * 13)]
                            if depth:
                                metabolize(actual, 1.0, 1.0)
                                metabolize(predicted, 1.0, 1.0)
                            apply_effect(
                                actual, action, effects[source] + 0.04 * (query.unit() - 0.5)
                            )
                            if name == "nominal":
                                predicted = predict_effect(predicted, action)
                            else:
                                model = models[name]
                                if isinstance(model, AdaptiveTransitionModel):
                                    model.context = str(source)
                                predicted, _ = model.predict(predicted, action)
                        error += (
                            sum(
                                (a - b) ** 2
                                for a, b in zip(actual.vector(), predicted.vector(), strict=True)
                            )
                            / 7
                        )
                    rows.append(
                        dict(seed=seed, phase=phase, horizon=horizon, model=name, mse=error / 100)
                    )
    assert hashes() == selection["source_hashes"]
    target.write_text(
        json.dumps(
            dict(
                source_hashes=hashes(),
                rows=rows,
                note="two permitted source IDs, hidden effects .5/.9 reverse; 400 train then80 adaptation; same heldout queries across models; no trained data shipped; fixed-horizon forecast, separate from adaptive planning policy",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
