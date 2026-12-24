"""同一遺伝子・初期乱数の個体に異なる経験を与え、後天差を保存する。"""

import json
from pathlib import Path

from benchmark import hashes
from life import BASE

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import ActionResult, AuthorizedText, Observation


def main():
    root = Path(__file__).resolve().parents[1] / "results/v03"
    target = root / "individuality.json"
    assert not target.exists()
    selection = json.loads((root / "selection.json").read_text())
    assert hashes() == selection["source_hashes"]
    rows = []
    for seed in range(6800, 6810):
        engines = []
        audits = []
        for label, text, effect in [
            ("garden", "庭で花を観察する。", 1.0),
            ("room", "A different room and table. ", 0.4),
        ]:
            engine = CognitiveEngine.create_research(
                CreatureConfig.seeded(
                    seed,
                    instance_id=f"{seed}-{label}",
                    readable_ids=["food"],
                    nest_ids=["nest"],
                    **(BASE | selection["configuration"]),
                )
            )
            audits.append(engine.get_cognition())
            for tick in range(500):
                if tick % 25 == 0:
                    engine.ingest_text(AuthorizedText(source_id="food", text=text * 8))
                engine.observe(
                    Observation(source_id="food", food_available=True, user_present=True)
                )
                for intent in engine.tick(1.0):
                    engine.feedback(
                        ActionResult(intent_id=intent.id, success=True, effectiveness=effect)
                    )
            engines.append(engine)
        first, second = engines
        assert first.config.genome == second.config.genome
        counts = [item.runtime.diagnostics.action_counts for item in engines]
        vocab = [set(item.language.vocabulary()) for item in engines]
        rows.append(
            dict(
                seed=seed,
                same_genome=True,
                initial_audits=audits,
                action_counts=counts,
                action_distribution_l1=sum(
                    abs(a / sum(counts[0]) - b / sum(counts[1]))
                    for a, b in zip(*counts, strict=True)
                ),
                vocabulary_sizes=[len(item) for item in vocab],
                vocabulary_jaccard=len(vocab[0] & vocab[1]) / max(1, len(vocab[0] | vocab[1])),
                weight_l1=sum(
                    abs(a - b)
                    for row_a, row_b in zip(
                        [
                            [b / a for a, b in zip(precision, rewards, strict=True)]
                            for precision, rewards in zip(
                                first.learner.precision, first.learner.reward_sum, strict=True
                            )
                        ],
                        [
                            [b / a for a, b in zip(precision, rewards, strict=True)]
                            for precision, rewards in zip(
                                second.learner.precision, second.learner.reward_sum, strict=True
                            )
                        ],
                        strict=True,
                    )
                    for a, b in zip(row_a, row_b, strict=True)
                ),
                final_audits=[item.get_cognition() for item in engines],
            )
        )
    assert hashes() == selection["source_hashes"]
    target.write_text(
        json.dumps(
            dict(
                source_hashes=hashes(),
                rows=rows,
                note="500ticks; paired identical genome and initial RNG; texts and action effectiveness differ; no claim of human personality",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
