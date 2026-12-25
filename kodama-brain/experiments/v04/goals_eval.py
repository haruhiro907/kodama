"""外部の同じ生理目的を使い、誕生直後と経験後を比較する。"""

import argparse
import copy
import json

from benchmark import RESULTS, hashes
from instructions import reset_situation
from life import BASE, PROFILES

from kodama import CognitiveEngine, CreatureConfig
from kodama.cognition.goals import GOALS, goal_complete
from kodama.core.contracts import ActionResult, CreatureState, Observation
from kodama.core.random import RandomStream

STATES = [
    dict(energy=0.3, hunger=0.75, fatigue=0.1, boredom=0.1, loneliness=0.1),
    dict(energy=0.6, hunger=0.1, fatigue=0.75, boredom=0.1, loneliness=0.1),
    dict(energy=0.7, hunger=0.15, fatigue=0.1, boredom=0.8, loneliness=0.1),
    dict(energy=0.7, hunger=0.15, fatigue=0.1, boredom=0.1, loneliness=0.8),
]


def episode(engine, goal, seed):
    random = RandomStream.seeded(seed + 400000)
    state = CreatureState(
        **STATES[goal], tick=engine.runtime.state.tick, age=engine.runtime.state.age
    )
    reset_situation(engine, state)
    for tick in range(24):
        engine.observe(Observation(source_id="food_a", food_available=True, user_present=True))
        intent = engine.tick(1.0)[0]
        engine.feedback(
            ActionResult(intent_id=intent.id, success=random.unit() > 0.1, effectiveness=0.75)
        )
        if goal_complete(GOALS[goal], engine.get_state()):
            return True, tick + 1
    return False, 24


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
    for seed in range(13100, 13120) if args.final else range(9500, 9510):
        for profile in ["v03", "E", "G", "GL"]:
            config = CreatureConfig.seeded(
                seed, readable_ids=["food_a"], **(BASE | PROFILES[profile])
            )
            config = config.model_copy(
                update={"genome": config.genome.model_copy(update={"lifespan": 100000.0})}
            )
            engine = CognitiveEngine.create_research(config)
            previous = 0
            for experiences in [0, 1, 4, 16, 64, 256]:
                for index in range(previous, experiences):
                    episode(engine, index % 4, seed + index)
                for goal in range(4):
                    for query in range(3):
                        clone = copy.deepcopy(engine)
                        success, actions = episode(clone, goal, seed + 100000 + goal * 19 + query)
                        rows.append(
                            dict(
                                seed=seed,
                                profile=profile,
                                experiences=experiences,
                                goal=GOALS[goal],
                                success=success,
                                actions=actions,
                            )
                        )
                previous = experiences
        print(args.name, seed, flush=True)
    assert hashes() == frozen
    target.write_text(
        json.dumps(
            dict(
                source_hashes=frozen,
                rows=rows,
                note="same four external goals; physical resets at episode boundary; learned parameters retained; 10%failure;24action cap",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
