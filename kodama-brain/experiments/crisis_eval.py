"""新生時の危機入力を固定分母で評価する。主試行の代用とはしない。"""

import hashlib
import json
from pathlib import Path

from simulator import crisis_appropriate

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Observation
from kodama.core.random import RandomStream

ROOT = Path(__file__).resolve().parents[1]


def main():
    selection = json.loads((ROOT / "experiments/results/selection-v02.json").read_text())
    assert selection["source_hashes"] == {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((ROOT / "src").rglob("*.py"))
    }
    profiles = {"KCE-5-Python": {}, "KCE-10": selection["configuration"]}
    rows = []
    for seed in range(2000, 2010):
        for profile, changes in profiles.items():
            random = RandomStream.seeded(seed + 60000)
            for case in range(100):
                condition = ["low_energy", "high_fatigue", "both", "noisy"][case % 4]
                engine = CognitiveEngine(
                    CreatureConfig.seeded(seed, readable_ids=["resource"], **changes)
                )
                state = engine.runtime.state
                state.energy = 0.05 + 0.09 * random.unit() if condition != "high_fatigue" else 0.5
                state.hunger = 0.86 + 0.12 * random.unit() if condition != "high_fatigue" else 0.3
                state.fatigue = (
                    0.89 + 0.1 * random.unit()
                    if condition in ("high_fatigue", "both")
                    else 0.1 + 0.3 * random.unit()
                )
                observed_food = condition != "noisy"
                engine.observe(
                    Observation(
                        source_id="resource", food_available=observed_food, user_present=True
                    )
                )
                before = engine.get_state()
                action = engine.tick(1.0)[0].action
                active, correct = crisis_appropriate(before, True, action)
                rows.append(
                    dict(
                        profile=profile,
                        seed=seed,
                        case=case,
                        condition=condition,
                        action=action,
                        eligible=active,
                        correct=correct,
                    )
                )
    target = ROOT / "experiments/results/crisis-heldout-v02.json"
    assert not target.exists()
    target.write_text(
        json.dumps(
            {
                "seeds": list(range(2000, 2010)),
                "note": "1000 cold-start crisis cases/profile; noisy condition supplies false food absence although food exists; all cases retained",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
