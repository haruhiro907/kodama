"""真値を採点器だけで使い、信念・概念・曖昧/文脈cueの範囲を測定する。"""

import argparse
import collections
import json
from pathlib import Path

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.belief import ResourceBelief
from kodama.cognition.concepts import ConceptMemory, distance
from kodama.core.contracts import ACTION_INDEX, Action, AuthorizedText, CreatureState
from kodama.core.random import RandomStream
from kodama.homeostasis.dynamics import predict_effect
from kodama.social.context_grounding import ContextGrounding


def belief_trial(seed, change_probability):
    random = RandomStream.seeded(seed + 110000)
    belief = ResourceBelief()
    truth = False
    brier_filter = brier_reactive = 0.0
    errors_filter = errors_reactive = 0
    curve = []
    changes = []
    correct_probabilities = []
    for tick in range(1000):
        if random.unit() < change_probability:
            truth = not truth
            changes.append(tick)
        signal = truth if random.unit() > 0.25 else not truth
        # ここに渡すものはsensorの出力と共通の信頼度仮定のみ。
        belief.observe(signal, tick, 0.75)
        probability = belief.probability(tick)
        assert probability is not None
        brier_filter += (probability - float(truth)) ** 2
        brier_reactive += (float(signal) - float(truth)) ** 2
        errors_filter += (probability >= 0.5) != truth
        errors_reactive += signal != truth
        correct_probabilities.append(probability if truth else 1 - probability)
        if tick % 25 == 24:
            curve.append(
                dict(
                    tick=tick + 1,
                    brier_filter=brier_filter / (tick + 1),
                    brier_reactive=brier_reactive / (tick + 1),
                )
            )
    recovery = []
    for change in changes:
        next_change = next((index for index in changes if index > change), 1000)
        recovered = next(
            (
                index - change + 3
                for index in range(change, max(change, next_change - 2))
                if min(correct_probabilities[index : index + 3]) >= 0.75
            ),
            None,
        )
        recovery.append(recovered)
    return dict(
        seed=seed,
        change_probability=change_probability,
        brier_filter=brier_filter / 1000,
        brier_reactive=brier_reactive / 1000,
        error_filter=errors_filter / 1000,
        error_reactive=errors_reactive / 1000,
        changes=len(changes),
        recovery_ticks=recovery,
        curve=curve,
    )


def concepts_trial(seed):
    random = RandomStream.seeded(seed + 120000)
    memory = ConceptMemory()
    labels = collections.defaultdict(collections.Counter)
    centers = [
        [0.25, 0, 0, 0, 0, 0, 0],
        [-0.25, 0, 0, 0, 0, 0, 0],
        [0, 0, 0.25, 0, 0, 0, 0],
        [0, 0, 0, 0, 0.25, 0, 0],
    ]
    for tick in range(200):
        label = tick % 4
        values = [value + 0.03 * (random.unit() - 0.5) for value in centers[label]]
        cluster = memory.observe(values, int(random.unit() * 14))
        labels[cluster][label] += 1
        if tick % 25 == 24:
            memory.consolidate()
    correct = 0
    for tick in range(200):
        label = tick % 4
        values = [value + 0.03 * (random.unit() - 0.5) for value in centers[label]]
        cluster = min(memory.clusters, key=lambda item: distance(item.center, values))
        predicted = labels[cluster.identifier].most_common(1)[0][0]
        correct += predicted == label
    return dict(
        seed=seed,
        training=200,
        heldout=200,
        correct=correct,
        clusters=len(memory.clusters),
        merges=memory.merges,
    )


def controlled_grounding(seed):
    memory = ContextGrounding()
    neutral = CreatureState()
    hungry = CreatureState(hunger=0.8, fatigue=0.1)
    tired = CreatureState(hunger=0.1, fatigue=0.8)
    for index in range(40):
        cases = [
            ("ambiva", Action.EAT if index % 2 else Action.PLAY, neutral),
            ("ctxiva", Action.EAT, hungry),
            ("ctxiva", Action.SLEEP, tired),
        ]
        for cue, action, before in cases:
            after = predict_effect(before, action)
            memory.instruction(cue)
            memory.executed_action(ACTION_INDEX[action], before, after, None)
            memory.evaluate(1.0, after)
    ambiguous = memory.infer("ambiva", neutral)
    predictions = [memory.infer("ctxiva", state)[0] for state in [hungry, tired]]
    return dict(
        seed=seed,
        ambiguous_entropy=ambiguous[2],
        ambiguous_confidence=ambiguous[1],
        context_correct=sum(
            values.index(max(values)) == ACTION_INDEX[action]
            for values, action in zip(predictions, [Action.EAT, Action.SLEEP], strict=True)
        ),
        context_total=2,
        note="controlled demonstration at module boundary, separate from real engine action evaluation",
    )


def vocabulary_trial(seed):
    engine = CognitiveEngine.create_research(
        CreatureConfig.seeded(
            seed, readable_ids=["book"], language_mode="ppm", vocabulary_replacement=True
        )
    )
    engine.ingest_text(AuthorizedText(source_id="book", text="こだま 森の道 花の庭 " * 30))
    initial = set(engine.language.vocabulary())
    for index in range(100):
        engine.ingest_text(
            AuthorizedText(
                source_id="book", text=f"新しい景色{index}と街を歩く。 different room {index}. " * 3
            )
        )
    final = set(engine.language.vocabulary())
    return dict(
        seed=seed,
        initial_terms=len(initial),
        retained=len(initial & final),
        retention=len(initial & final) / max(1, len(initial)),
        final_terms=len(final),
        documents=101,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    target = Path(__file__).resolve().parents[1] / f"results/v03/{args.name}.json"
    assert not target.exists()
    seeds = range(6300, 6310) if args.final else range(4300, 4310)
    result = dict(
        belief=[belief_trial(seed, rate) for seed in seeds for rate in [0.02, 0.15]],
        concepts=[concepts_trial(seed) for seed in seeds],
        grounding=[controlled_grounding(seed) for seed in seeds],
        vocabulary=[vocabulary_trial(seed) for seed in seeds],
        note="synthetic auxiliary tasks; latent truth and labels used only by scorers",
    )
    target.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
