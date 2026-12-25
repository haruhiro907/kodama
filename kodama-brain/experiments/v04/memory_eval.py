"""容量を大幅に超える経験で7保持方式を比較し、語彙上限到達も確認する。"""

import argparse
import json

from benchmark import RESULTS, hashes

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Action, AuthorizedText, CreatureState
from kodama.core.random import RandomStream
from kodama.memory.retrieval import RetrievalMemory, RetrievedEpisode

STRATEGIES = ["fifo", "lru", "frequency", "importance", "reservoir", "diversity", "sleep"]


def trial(seed, strategy):
    bank = RetrievalMemory(capacity=16, random=RandomStream.seeded(seed + 90000))
    random = RandomStream.seeded(seed + 100000)
    correct = 0
    curve = []
    keys = set()
    for tick in range(4096):
        context = int(random.unit() * (8 if random.unit() < 0.75 else 128))
        source = f"source_{context}"
        keys.add(source)
        target = (context + seed) % 2
        if tick >= 2048 and context < 4:
            target = 1 - target
        state = CreatureState(tick=tick)
        means = []
        for action in [Action.EAT, Action.PLAY]:
            matches = bank.retrieve(state, source, "", action)
            mass = sum(weight for weight, _ in matches)
            means.append(
                sum(weight * item.reward for weight, item in matches) / mass if mass else 0
            )
        guess = int(means[1] > means[0])
        correct += guess == target
        # 外生系列で選択と独立の経験を供給し、保持方式の差に限定する。
        action_index = int(random.unit() * 2)
        reward = 1.0 if action_index == target else -1.0
        bank.retain(
            RetrievedEpisode(
                tick=tick,
                source=source,
                goal="",
                action=[Action.EAT, Action.PLAY][action_index],
                features=state.vector(),
                outcome=[0.0] * 7,
                reward=reward,
                error=0.01,
                reliability=1,
                success=reward > 0,
            ),
            strategy,
        )
        if strategy == "sleep" and tick % 32 == 31:
            bank.consolidate()
        if tick + 1 in [1, 4, 16, 64, 256, 1024, 2048, 4096]:
            curve.append(
                dict(
                    experiences=tick + 1,
                    accuracy=correct / (tick + 1),
                    records=len(bank.records),
                    merges=bank.merges,
                    distinct=len(keys),
                )
            )
    heldout_correct = 0
    for index in range(200):
        context = index % 8
        target = (context + seed) % 2
        if context < 4:
            target = 1 - target
        means = []
        for action in [Action.EAT, Action.PLAY]:
            matches = bank.retrieve(CreatureState(tick=4096), f"source_{context}", "", action)
            mass = sum(weight for weight, _ in matches)
            means.append(
                sum(weight * item.reward for weight, item in matches) / mass if mass else 0
            )
        heldout_correct += int(means[1] > means[0]) == target
    return dict(
        seed=seed,
        strategy=strategy,
        capacity=16,
        experiences=4096,
        distinct=len(keys),
        heldout_correct=heldout_correct,
        heldout_total=200,
        accuracy=correct / 4096,
        records=len(bank.records),
        merges=bank.merges,
        curve=curve,
    )


def vocabulary(seed):
    engine = CognitiveEngine.create_research(
        CreatureConfig.seeded(
            seed, readable_ids=["book"], language_mode="ppm", vocabulary_replacement=True
        )
    )
    engine.ingest_text(AuthorizedText(source_id="book", text="こだま 森の道 花の庭 " * 30))
    initial = set(engine.language.vocabulary())
    curve = []
    for index in range(160):
        words = [
            "".join(chr(0x4E00 + (index * 40 + j * 5 + k) % 15000) for k in range(5))
            for j in range(8)
        ]
        engine.ingest_text(AuthorizedText(source_id="book", text=" ".join(words) * 3))
        if index % 20 == 19:
            curve.append(
                dict(
                    documents=index + 2,
                    candidates=len(engine.language.candidates),
                    contexts=len(engine.language.contexts),
                    retained=len(initial & set(engine.language.vocabulary())),
                )
            )
    return dict(
        seed=seed,
        initial=len(initial),
        retained=len(initial & set(engine.language.vocabulary())),
        candidates=len(engine.language.candidates),
        contexts=len(engine.language.contexts),
        documents=161,
        curve=curve,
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
    seeds = range(15000, 15020) if args.final else range(9300, 9310)
    rows = []
    vocab = []
    for seed in seeds:
        rows.extend(trial(seed, strategy) for strategy in STRATEGIES)
        vocab.append(vocabulary(seed))
        print(args.name, seed, flush=True)
    assert hashes() == frozen
    target.write_text(
        json.dumps(
            dict(
                source_hashes=frozen,
                rows=rows,
                vocabulary=vocab,
                note="finite-memory association task, not language semantics;128 possible sources with hot8; preference reversal after2048; heldout200queries; actual vocabulary stress separately",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
