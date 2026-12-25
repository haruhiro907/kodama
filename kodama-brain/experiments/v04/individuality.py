"""遺伝子×経験の4条件と、共通評価環境に残る後天差を測定する。"""

import argparse
import copy
import json

from benchmark import RESULTS, hashes
from instructions import reset_situation
from life import BASE, PROFILES

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import (
    ActionResult,
    AuthorizedText,
    CreatureState,
    Observation,
    UserInteraction,
)
from kodama.core.random import RandomStream


def life(seed, genes, environment, configuration):
    config = CreatureConfig.seeded(
        seed,
        instance_id=f"life_{seed}_{genes}_{environment}",
        readable_ids=["food_a"],
        **(BASE | configuration),
    )
    config = config.model_copy(
        update={
            "genome": CreatureConfig.seeded(genes).genome.model_copy(update={"lifespan": 100000.0})
        }
    )
    engine = CognitiveEngine.create_research(config)
    initial = engine.get_cognition()
    random = RandomStream.seeded(seed + 800000)
    for tick in range(500):
        signal = random.unit() > (0.05 if environment == 0 else 0.45)
        engine.observe(Observation(source_id="food_a", food_available=signal, user_present=True))
        if tick % 25 == 0:
            engine.ingest_text(AuthorizedText(source_id="food_a", text="同じ森の道を歩く。" * 8))
            engine.interact(
                UserInteraction(
                    care=0.8 if environment == 0 else 0, approval=0.7 if environment == 0 else -0.4
                )
            )
        for intent in engine.tick(1.0):
            engine.feedback(
                ActionResult(
                    intent_id=intent.id,
                    success=True,
                    effectiveness=1.0 if environment == 0 else 0.5,
                )
            )
    training_actions = list(engine.runtime.diagnostics.action_counts)
    training_trust = engine.get_state().trust
    # 生理を同じにしてから、独立した共通の観測/結果列で128tickを比較。
    clone = copy.deepcopy(engine)
    reset_situation(
        clone,
        CreatureState(
            tick=engine.runtime.state.tick, age=engine.runtime.state.age, trust=training_trust
        ),
    )
    actions = []
    for _tick in range(128):
        clone.observe(Observation(source_id="food_a", food_available=True, user_present=True))
        intent = clone.tick(1.0)[0]
        actions.append(intent.action)
        clone.feedback(ActionResult(intent_id=intent.id, success=True, effectiveness=0.85))
    weights = engine.learner.reward_sum
    return dict(
        initial=initial,
        training_actions=training_actions,
        training_trust=training_trust,
        common_actions=actions,
        learned_norm=sum(abs(v) for row in weights for v in row),
        known_terms=len(engine.language.vocabulary()),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    target = RESULTS / f"{args.name}.json"
    assert not target.exists()
    frozen = hashes()
    configuration = PROFILES["G"]
    if args.final:
        selection = json.loads((RESULTS / "selection.json").read_text())
        assert frozen == selection["source_hashes"]
        configuration = selection["configuration"]
    rows = []
    for seed in range(16000, 16020) if args.final else range(9400, 9410):
        cases = {
            key: life(seed, genes, environment, configuration)
            for key, genes, environment in [
                ("base", seed, 0),
                ("same-same", seed, 0),
                ("same-different", seed, 1),
                ("different-same", seed + 100, 0),
                ("different-different", seed + 100, 1),
            ]
        }
        baseline = cases["base"]
        for label in ["same-same", "same-different", "different-same", "different-different"]:
            other = cases[label]
            rows.append(
                dict(
                    seed=seed,
                    condition=label,
                    first=baseline,
                    second=other,
                    common_first16_difference=sum(
                        a != b
                        for a, b in zip(
                            baseline["common_actions"][:16],
                            other["common_actions"][:16],
                            strict=True,
                        )
                    )
                    / 16,
                    common_last64_difference=sum(
                        a != b
                        for a, b in zip(
                            baseline["common_actions"][64:],
                            other["common_actions"][64:],
                            strict=True,
                        )
                    )
                    / 64,
                    learned_norm_difference=abs(baseline["learned_norm"] - other["learned_norm"]),
                )
            )
        print(args.name, seed, flush=True)
    assert hashes() == frozen
    target.write_text(
        json.dumps(
            dict(
                source_hashes=frozen,
                configuration=configuration,
                rows=rows,
                note="same text in every environment; same initial RNG held across genes; common physical reset and observations after500ticks; trust retained as acquired state; behavior difference not proof of human personality",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
