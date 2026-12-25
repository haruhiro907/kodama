"""共同獲得と獲得固定、理解と選択、遅延と訂正を別々に評価する。"""

import argparse
import copy

from common import BASE, OLD_PROFILES, freeze, save
from instructions import CUES, TARGETS, TRAIN_STATES, query, reset_situation

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import ActionResult, CreatureState, Observation, UserInteraction
from kodama.core.random import RandomStream

SETTINGS = {
    "v03-context": OLD_PROFILES["v03"] | dict(context_grounding=True),
    "I": OLD_PROFILES["I"] | dict(goal_commitment=True),
    "separated": OLD_PROFILES["I"] | dict(goal_commitment=True, acquisition_separation=True),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    source = freeze(args.final)
    rows = []
    for seed in range(33000, 33020) if args.final else range(20200, 20205):
        for shared in [False, True]:
            for profile, settings in SETTINGS.items():
                for noise in [0.0, 0.2]:
                    config = CreatureConfig.seeded(
                        seed,
                        readable_ids=["food_a"],
                        purpose="research",
                        **(BASE | (SETTINGS["v03-context"] if shared else settings)),
                    )
                    engine = CognitiveEngine.create_research(config)
                    random = RandomStream.seeded(seed + 600000)
                    previous = 0
                    for experiences in [0, 16, 64, 256]:
                        for index in range(previous, experiences):
                            target_index = index % 4
                            state = CreatureState(
                                **TRAIN_STATES[target_index],
                                trust=0.9,
                                tick=engine.runtime.state.tick,
                                age=engine.runtime.state.age,
                            )
                            reset_situation(engine, state)
                            engine.observe(
                                Observation(
                                    source_id="food_a", food_available=True, user_present=True
                                )
                            )
                            engine.interact(UserInteraction(text=CUES[target_index]))
                            intent = engine.tick(1)[0]
                            engine.feedback(ActionResult(intent_id=intent.id, success=True))
                            approval = 1.0 if intent.action == TARGETS[target_index] else -1.0
                            if random.unit() < noise:
                                approval = -approval
                            engine.interact(UserInteraction(approval=approval))
                        tested = copy.deepcopy(engine)
                        tested.config = tested.config.model_copy(update=settings)
                        for category in (
                            ["known", "similar", "unknown", "ambiguous", "conflict", "no-cue"]
                            if experiences >= 64
                            else ["known"]
                        ):
                            for result in query(tested, seed, category, 0.9):
                                rows.append(
                                    dict(
                                        seed=seed,
                                        profile=profile,
                                        design="shared" if shared else "joint",
                                        noise=noise,
                                        experiences=experiences,
                                        **result,
                                    )
                                )
                        previous = experiences
        print(args.name, seed, flush=True)
    save(
        args.name,
        rows,
        source,
        final=args.final,
        note="Shared acquisition uses v03-context research clones only. Knowledge content is not exported. Conditional understanding denominator is feasible queries, selection is separate.",
    )


if __name__ == "__main__":
    main()
