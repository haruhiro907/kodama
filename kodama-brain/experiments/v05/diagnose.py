"""v04の獲得固定診断と、誕生から独立した学習の対照を保存する。"""


# ruff: noqa: E402

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v04"))
from goals_eval import episode
from life import BASE, PROFILES

from kodama import CognitiveEngine, CreatureConfig
from kodama.learning.lin_ucb import DiagonalLinUCB

FACTORS = {
    "E": {},
    "no_action_value": {},
    "no_ucb_bonus": {},
    "no_goal_values": {},
    "no_world": dict(use_world_model=False),
    "no_exploration": dict(exploration=0),
    "no_curiosity": dict(use_curiosity=False),
    "no_continuation": dict(controller="legacy", hysteresis=0),
    "no_replay": dict(sleep_replay=False),
    "slow_learning": {},
    "fast_forgetting": dict(learning_retention=0.95),
    "bounded_v04": dict(adaptive_learning=True),
    "commitment": dict(goal_commitment=True),
    "no_value_world": dict(use_world_model=False),
}


def alter(engine, name):
    engine.config = engine.config.model_copy(update=FACTORS[name])
    if name in ["no_action_value", "no_value_world"]:
        engine.learner.reward_sum = [[0.0] * 10 for _ in range(14)]
        engine.learner.update = lambda *args, **kwargs: 0.0
    if name == "no_ucb_bonus":
        engine.learner.confidence = 0
    if name == "no_goal_values":
        engine.cognition.goals.plan_values.clear()
        engine.cognition.goals.option_values.clear()
    if name == "slow_learning":
        # LinUCBにはGenome.learning_rateが適用されないことを対照で確認する。
        engine.config = engine.config.model_copy(
            update={"genome": engine.config.genome.model_copy(update={"learning_rate": 0.01})}
        )
    if isinstance(engine.learner, DiagonalLinUCB):
        engine.learner.retention = engine.config.learning_retention


def measure(engine, seed):
    results = [episode(copy.deepcopy(engine), goal, seed + 100000 + goal * 19) for goal in range(4)]
    return dict(actions=sum(x[1] for x in results) / 4, success=sum(x[0] for x in results) / 4)


def main():
    target = ROOT / "experiments/results/v05/diagnosis.json"
    assert not target.exists()
    hashes = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((ROOT / "src").rglob("*.py"))
    }
    rows = []
    for seed in range(19000, 19005):
        config = CreatureConfig.seeded(
            seed, readable_ids=["food_a"], purpose="research", **(BASE | PROFILES["E"])
        )
        config = config.model_copy(
            update={"genome": config.genome.model_copy(update={"lifespan": 1e6})}
        )
        acquired = CognitiveEngine.create_research(config)
        for index in range(256):
            episode(acquired, index % 4, seed + index)
        for factor in FACTORS:
            common = copy.deepcopy(acquired)
            alter(common, factor)
            rows.append(
                dict(seed=seed, factor=factor, design="shared_acquired", **measure(common, seed))
            )
            independent = CognitiveEngine.create_research(config)
            alter(independent, factor)
            newborn = measure(independent, seed)
            for index in range(256):
                episode(independent, index % 4, seed + index)
            rows.append(
                dict(
                    seed=seed,
                    factor=factor,
                    design="independent_birth",
                    newborn=newborn,
                    **measure(independent, seed),
                )
            )
        print("diagnosis", seed, flush=True)
    target.write_text(
        json.dumps(
            dict(
                source_hashes=hashes,
                rows=rows,
                limitations="five development seeds; no causal percentage; E does not use GoalPlanner values; reward and credit alternatives evaluated separately",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
