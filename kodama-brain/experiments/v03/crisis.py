"""固定済み新生危機を誤観測も含め全件採点し、初期知識0を併記する。"""

import json
from pathlib import Path

from benchmark import hashes
from life import BASE

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Action, Observation
from kodama.core.random import RandomStream


def main():
    results = Path(__file__).resolve().parents[1] / "results/v03"
    selection = json.loads((results / "selection.json").read_text())
    assert hashes() == selection["source_hashes"]
    target = results / "crisis-final.json"
    assert not target.exists()
    rows = []
    for seed in range(6500, 6510):
        for profile in ["v02", "selected"]:
            random = RandomStream.seeded(seed + 130000)
            for case in range(100):
                condition = ["food", "fatigue", "both", "false_absence"][case % 4]
                engine = CognitiveEngine.create_research(
                    CreatureConfig.seeded(
                        seed,
                        readable_ids=["food_a"],
                        **(BASE | (selection["configuration"] if profile == "selected" else {})),
                    )
                )
                initial = engine.get_cognition()
                state = engine.runtime.state
                if condition != "fatigue":
                    state.energy = 0.05 + 0.09 * random.unit()
                    state.hunger = 0.86 + 0.12 * random.unit()
                if condition in ["fatigue", "both"]:
                    state.fatigue = 0.89 + 0.1 * random.unit()
                engine.observe(
                    Observation(
                        source_id="food_a",
                        food_available=condition != "false_absence",
                        user_present=True,
                    )
                )
                action = engine.tick(1.0)[0].action
                correct = (
                    action == Action.EAT
                    if condition in ["food", "false_absence"]
                    else action in [Action.SLEEP, Action.REST, Action.EAT]
                    if condition == "both"
                    else action in [Action.SLEEP, Action.REST]
                )
                rows.append(
                    dict(
                        seed=seed,
                        profile=profile,
                        condition=condition,
                        correct=correct,
                        action=action,
                        initial_vocabulary=initial["vocabulary"],
                        initial_memories=initial["experience_memories"],
                        initial_action_learning=initial["action_learning_observations"],
                        initial_world_learning=initial["world_learning_observations"],
                    )
                )
    assert hashes() == selection["source_hashes"]
    target.write_text(
        json.dumps(
            {
                "source_hashes": hashes(),
                "note": "cold start, false observation retained;1000 cases/profile",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
