"""遅延feedback、誤知識訂正、同じ遺伝子の後天差の補助検査。"""

from common import freeze, save
from evaluate import create, novel_episode

from kodama.core.contracts import ACTION_INDEX, Action, AuthorizedText, CreatureState
from kodama.homeostasis.dynamics import apply_effect
from kodama.social.context_grounding import ContextGrounding


def grounding_probe():
    memory = ContextGrounding()
    rows = []
    state = CreatureState(energy=0.7, hunger=0.3, fatigue=0.3)

    def experience(action, approval, delay=0, cue="synthetic-cue"):
        before = state.model_copy()
        after = before.model_copy()
        after.tick += 1
        apply_effect(after, action)
        memory.instruction(cue)
        memory.executed_action(ACTION_INDEX[action], before, after, None)
        after.tick += delay
        accepted = memory.evaluate(approval, after)
        state.tick = after.tick
        return accepted

    for _ in range(40):
        experience(Action.EAT, 1)
    for corrections in range(17):
        values, confidence, _ = memory.infer("synthetic-cue", state)
        rows.append(
            dict(
                task="revision",
                corrections=corrections,
                inferred=max(range(14), key=lambda i: values[i]),
                confidence_proxy=confidence,
            )
        )
        experience(Action.EAT, -1)
        experience(Action.PLAY, 1)
    for delay in [0, 4, 8, 9, 16]:
        rows.append(dict(task="delayed", delay=delay, accepted=experience(Action.PLAY, 1, delay)))
    for _ in range(8):
        experience(Action.REST, 1, cue="new-unseen-cue")
    values, _, _ = memory.infer("new-unseen-cue", state)
    rows.append(
        dict(
            task="new_cue",
            correct=max(range(14), key=lambda i: values[i]) == ACTION_INDEX[Action.REST],
        )
    )
    return rows


def main():
    source = freeze(True)
    rows = grounding_probe()
    for seed in range(37000, 37010):
        first, second = create(seed, "selected"), create(seed, "selected")
        assert first.config.genome == second.config.genome
        for _ in range(64):
            novel_episode(first, 0)
            novel_episode(second, 1)
        first.ingest_text(AuthorizedText(source_id="food_a", text="森の道 緑の葉 " * 20))
        second.ingest_text(AuthorizedText(source_id="food_b", text="海の波 青い水 " * 20))
        first_counts = first.runtime.diagnostics.action_counts
        second_counts = second.runtime.diagnostics.action_counts
        rows.append(
            dict(
                task="individuality",
                seed=seed,
                same_genome=True,
                vocabulary_first=len(first.language.vocabulary()),
                vocabulary_second=len(second.language.vocabulary()),
                vocabulary_overlap=len(
                    set(first.language.vocabulary()) & set(second.language.vocabulary())
                ),
                actions_l1=sum(
                    abs(a / sum(first_counts) - b / sum(second_counts))
                    for a, b in zip(first_counts, second_counts, strict=True)
                ),
                cells_first=len(first.learning_gate.cells),
                cells_second=len(second.learning_gate.cells),
            )
        )
    save(
        "final-supplement",
        rows,
        source,
        note="Grounding probe uses externally prescribed experiences and explicit approvals, not autonomous instruction understanding. Individuality uses ten independent newborn pairs with identical genes and different experiences.",
    )


if __name__ == "__main__":
    main()
