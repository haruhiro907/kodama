"""v03の学習後悪化を同じ経験からの一要因除去で調べる。"""
# ruff: noqa: E402

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "experiments/v03"))
from goals import episode
from life import BASE

from kodama import CognitiveEngine, CreatureConfig
from kodama.world_model.transition import TransitionModel


def main():
    target = ROOT / "experiments/results/v04/interference.json"
    assert not target.exists()
    rows = []
    for seed in range(8100, 8110):
        config = CreatureConfig.seeded(seed, readable_ids=["food_a"], goal_policy=True, **BASE)
        config = config.model_copy(
            update={"genome": config.genome.model_copy(update={"lifespan": 100000.0})}
        )
        engine = CognitiveEngine.create_research(config)
        previous = 0
        for experiences in [0, 16, 64]:
            for index in range(previous, experiences):
                episode(engine, index % 4, seed + index)
            for variant in [
                "original",
                "no-learned-utility",
                "no-exploration",
                "nominal-world",
                "no-plan-values",
                "innate-only",
            ]:
                for goal in range(4):
                    for query in range(3):
                        clone = copy.deepcopy(engine)
                        changes = {}
                        if variant in ["no-learned-utility", "innate-only"]:
                            clone.learner.predict = lambda *args: 0.0
                            clone.learner.uncertainty = lambda *args: 0.0
                        if variant in ["no-exploration", "innate-only"]:
                            changes["exploration"] = 0
                            changes["use_curiosity"] = False
                        if variant in ["nominal-world", "innate-only"]:
                            changes["use_world_model"] = False
                            clone.world = TransitionModel()
                        if variant in ["no-plan-values", "innate-only"]:
                            clone.cognition.goals.plan_values = {}
                            clone.cognition.goals.option_values = {}
                        clone.config = clone.config.model_copy(update=changes)
                        success, actions = episode(clone, goal, seed + 200000 + query * 17 + goal)
                        rows.append(
                            dict(
                                seed=seed,
                                experiences=experiences,
                                variant=variant,
                                goal=goal,
                                success=success,
                                actions=actions,
                            )
                        )
            previous = experiences
        print(seed, flush=True)
    target.write_text(
        json.dumps(
            dict(
                rows=rows,
                note="paired removal at query only; training experience identical; neither forbidden research data nor hand-labeled cue enters production",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
