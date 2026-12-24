"""未知cueの学習後に実際の候補utilityが変わるか、独立状態で評価する。"""

import json
from pathlib import Path

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import ACTION_INDEX, Action, Observation
from kodama.core.random import RandomStream

ROOT = Path(__file__).resolve().parent


def main():
    rows = []
    for seed in range(200, 210):
        before = CognitiveEngine(
            CreatureConfig.seeded(
                seed, readable_ids=["food"], grounding_mode="reward", exploration=0.0
            )
        )
        after = CognitiveEngine(before.config)
        for cue, action in [("zuma", Action.SLEEP), ("piko", Action.PLAY)]:
            for _ in range(12):
                after.social.interaction(cue, 0.0, 0.0, None, "reward")
                after.social.on_action(ACTION_INDEX[action])
                after.social.interaction("", 1.0, 0.0, ACTION_INDEX[action], "reward")
        random = RandomStream.seeded(seed + 45000)
        correct_before = correct_after = 0
        total = 0
        shift = 0.0
        for _ in range(100):
            state = [0.3 + 0.5 * random.unit() for _ in range(7)]
            state[6] = 1.0
            for cue, target in [("zuma", Action.SLEEP), ("piko", Action.PLAY)]:
                scores = []
                for engine in [before, after]:
                    engine.runtime.state.set_vector(state)
                    engine.observe(
                        Observation(source_id="food", food_available=True, user_present=True)
                    )
                    engine.social.cue = cue
                    candidates, _ = engine._scores()
                    chosen = max(enumerate(candidates), key=lambda item: (item[1].total, item[0]))[
                        1
                    ]
                    scores.append(
                        (
                            chosen.action,
                            next(
                                candidate.social
                                for candidate in candidates
                                if candidate.action == target
                            ),
                        )
                    )
                correct_before += scores[0][0] == target
                correct_after += scores[1][0] == target
                shift += scores[1][1] - scores[0][1]
                total += 1
        rows.append(
            dict(
                seed=seed,
                queries=total,
                correct_before=correct_before,
                correct_after=correct_after,
                target_utility_shift=shift / total,
            )
        )
    (ROOT / "results/grounding-v02.json").write_text(
        json.dumps(
            {
                "task": "trained meaningless cue/action pairs; test on100 independently generated physiological states per seed; module grounding plus real engine utility, not a conversational task",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
