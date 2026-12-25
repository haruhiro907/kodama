"""変更前v03を新seedで追跡する。タグは観測相関であり因果の証明ではない。"""
# ruff: noqa: E402

import collections
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "experiments/v03"))
from life import run_trial

from kodama import CognitiveEngine
from kodama.cognition.goals import goal_complete, need_values
from kodama.homeostasis.dynamics import emergency
from kodama.utility.action_selection import completed


def main():
    target = ROOT / "experiments/results/v04/diagnosis.json"
    assert not target.exists()
    events = []
    original = CognitiveEngine.create_research.__func__

    def create(cls, config):
        engine = original(cls, config)
        choose = engine.controller.choose
        feedback = engine.feedback
        previous = {}

        def record(scores, state, settings, random, last):
            active = engine.controller.active
            before_goal = engine.cognition.goals.active
            chosen = choose(scores, state, settings, random, last)
            observation = engine.runtime.observation
            if (
                active
                and active != chosen.action
                and not emergency(state)
                and not completed(active, state)
            ):
                tags = []
                if "探索" in engine.controller.reason:
                    tags.append("exploration")
                if previous.get("goal") != before_goal:
                    tags.append("goal_competition")
                if previous.get("food") != observation.food_available:
                    tags.append("observation_change")
                if previous.get("success") is False:
                    tags.append("previous_failure")
                if active not in [item.action for item in scores]:
                    tags.append("safety_or_feasibility")
                if before_goal and goal_complete(before_goal, state):
                    tags.append("goal_already_complete")
                if (
                    max(
                        abs(a - b)
                        for a, b in zip(
                            previous.get("needs", need_values(state)),
                            need_values(state),
                            strict=True,
                        )
                    )
                    > 0.15
                ):
                    tags.append("internal_change")
                old = previous.get("scores", {})
                current = {item.action.value: item for item in scores}
                if active.value in current and active.value in old:
                    if abs(current[active.value].learned - old[active.value][0]) > 0.005:
                        tags.append("learned_value_change")
                    if abs(current[active.value].homeostasis - old[active.value][1]) > 0.02:
                        tags.append("prediction_or_physiology")
                events.append(
                    dict(
                        seed=settings.seed,
                        profile="v03" if settings.goal_policy else "v02",
                        tick=state.tick,
                        previous=active.value,
                        chosen=chosen.action.value,
                        goal=before_goal,
                        reason=engine.controller.reason,
                        tags=tags or ["utility_competition"],
                        active_goal_complete=goal_complete(before_goal, state)
                        if before_goal
                        else False,
                    )
                )
            previous.update(
                goal=before_goal,
                food=observation.food_available,
                needs=need_values(state),
                scores={item.action.value: [item.learned, item.homeostasis] for item in scores},
            )
            return chosen

        def result(value):
            previous["success"] = value.success
            return feedback(value)

        engine.controller.choose = record
        engine.feedback = result
        return engine

    CognitiveEngine.create_research = classmethod(create)
    rows = []
    for seed in range(8000, 8010):
        for profile in ["v02", "minimal"]:
            rows.append(run_trial(seed, profile, "partial", 10000, holdout=True))
        print(seed, flush=True)
    target.write_text(
        json.dumps(
            dict(
                source_hashes={
                    str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted((ROOT / "src").rglob("*.py"))
                },
                rows=rows,
                events=events,
                tags={
                    profile: dict(
                        collections.Counter(
                            tag
                            for item in events
                            if item["profile"] == profile
                            for tag in item["tags"]
                        )
                    )
                    for profile in ["v02", "v03"]
                },
                note="multi-label observed antecedents; no causal attribution; no user instruction in this workload",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
