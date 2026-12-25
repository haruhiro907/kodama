"""定常・突然・漸進・復帰で同じ予測列を比較し、未回復も保存する。"""

import argparse
import json
from math import sqrt

from benchmark import RESULTS, hashes

from kodama.core.contracts import ACTION_INDEX, Action, CreatureState
from kodama.core.random import RandomStream
from kodama.homeostasis.dynamics import apply_effect, predict_effect
from kodama.world_model.adaptive import AdaptiveTransitionModel
from kodama.world_model.change_detection import ChangingTransitionModel
from kodama.world_model.transition import TransitionModel


class PageHinkleyWorld(AdaptiveTransitionModel):
    """研究用対照。同じcell表現でPH型の誤差増加を監視する。"""

    def __init__(self):
        super().__init__()
        self.monitors = {}
        self.detections = 0

    def update(self, action, residual):
        key = f"{self.context}\x1f{action}"
        cell = self.cells.get(key)
        error = (
            sqrt(sum((a - b) ** 2 for a, b in zip(residual, cell.mean, strict=True)) / 7)
            if cell
            else 0
        )
        count, mean, cumulative, minimum = self.monitors.get(key, (0, 0, 0, 0))
        count += 1
        mean += (error - mean) / count
        cumulative += error - mean - 0.005
        minimum = min(minimum, cumulative)
        if count >= 8 and cumulative - minimum > 0.06:
            self.cells.pop(key, None)
            self.detections += 1
            count, mean, cumulative, minimum = 0, 0, 0, 0
        self.monitors[key] = (count, mean, cumulative, minimum)
        super().update(action, residual)


def trial(seed, scenario, profile):
    model = (
        ChangingTransitionModel()
        if profile == "cusum"
        else PageHinkleyWorld()
        if profile == "page_hinkley"
        else AdaptiveTransitionModel()
        if profile == "ema"
        else TransitionModel()
    )
    random = RandomStream.seeded(seed + 700000)
    errors = []
    detected = []
    previous = 0
    for tick in range(800):
        source = tick % 2
        action = [Action.EAT, Action.SLEEP, Action.PLAY, Action.APPROACH][(tick // 2) % 4]
        state = CreatureState(tick=tick)
        state.set_vector([0.35 + 0.3 * random.unit() for _ in range(7)])
        effect = 0.5 if source == 0 else 0.9
        if scenario == "abrupt" and tick >= 400 or scenario == "return" and 200 <= tick < 600:
            effect = 1.4 - effect
        if scenario == "gradual":
            fraction = max(0, min(1, (tick - 200) / 400))
            effect += fraction * (0.4 if source == 0 else -0.4)
        effect += 0.04 * (random.unit() - 0.5)
        if isinstance(model, AdaptiveTransitionModel):
            model.context = str(source)
        if isinstance(model, ChangingTransitionModel):
            model.tick = tick
        predicted = (
            predict_effect(state, action)
            if profile == "nominal"
            else model.predict(state, action)[0]
        )
        actual = state.model_copy()
        apply_effect(actual, action, effect)
        errors.append(
            sum((a - b) ** 2 for a, b in zip(actual.vector(), predicted.vector(), strict=True)) / 7
        )
        nominal = predict_effect(state, action)
        residual = [a - b for a, b in zip(actual.vector(), nominal.vector(), strict=True)]
        model.update(ACTION_INDEX[action], residual)
        count = (
            sum(track.detections for track in model.tracks.values())
            if isinstance(model, ChangingTransitionModel)
            else model.detections
            if isinstance(model, PageHinkleyWorld)
            else 0
        )
        if count > previous:
            detected.append(tick)
        previous = count
    changes = (
        [400]
        if scenario == "abrupt"
        else [200, 600]
        if scenario == "return"
        else [200]
        if scenario == "gradual"
        else []
    )
    recovery = []
    for change in changes:
        recovered = next(
            (
                index + 20 - change
                for index in range(change, min(781, change + 181))
                if sum(errors[index : index + 20]) / 20 <= 0.0005
            ),
            None,
        )
        recovery.append(recovered)
    return dict(
        seed=seed,
        scenario=scenario,
        profile=profile,
        mse=sum(errors) / 800,
        stationary_mse=sum(errors[100:200]) / 100,
        post_change_mse=sum(errors[400:450]) / 50,
        recovery=recovery,
        capped_recovery=[value if value is not None else 200 for value in recovery],
        false_alarms=sum(index < 200 for index in detected),
        detections=detected,
        first_detection_delay=[
            next((index - change for index in detected if change <= index < change + 200), None)
            for change in changes
        ],
        errors=errors,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    target = RESULTS / f"{args.name}.json"
    assert not target.exists()
    frozen = hashes()
    if args.final:
        assert frozen == json.loads((RESULTS / "selection.json").read_text())["source_hashes"]
    rows = []
    for seed in range(14000, 14020) if args.final else range(9200, 9210):
        for scenario in ["stationary", "abrupt", "gradual", "return"]:
            for profile in ["nominal", "global", "ema", "page_hinkley", "cusum"]:
                rows.append(trial(seed, scenario, profile))
        print(args.name, seed, flush=True)
    assert hashes() == frozen
    target.write_text(
        json.dumps(
            dict(
                source_hashes=frozen,
                rows=rows,
                note="same observed source/action/outcome; latent effectiveness never passed to models; common20sample MSE<=.0005;200cap and unrecovered count required; no change-point oracle in detector",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
