"""公開許可された人工文のみを使う短いライフサイクルの実演。"""

import json

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Action, ActionResult, AuthorizedText, Observation
from kodama.persistence.snapshot import jsonable


def demo() -> None:
    config = CreatureConfig.seeded(7, readable_ids=["book"], nest_ids=["nest"])
    config = config.model_copy(
        update={"genome": config.genome.model_copy(update={"lifespan": 12.0})}
    )
    engine = CognitiveEngine(config)
    engine.ingest_text(
        AuthorizedText(
            source_id="book",
            text="森のこだま。森のこだま。森のこだま。",
            export_approved_terms=["こだま"],
        )
    )
    for _ in range(14):
        if engine.get_state().alive:
            engine.observe(Observation(source_id="book", food_available=True, user_present=True))
        for intent in engine.tick(1.0):
            print(json.dumps(jsonable(intent), ensure_ascii=False))
            if intent.action != Action.EXPORT_BONE:
                engine.feedback(ActionResult(intent_id=intent.id, success=True))
    print(
        json.dumps(
            {
                "state": jsonable(engine.get_state()),
                "bone": engine.bone(),
                "memorial": jsonable(engine.runtime.memorial),
            },
            ensure_ascii=False,
        )
    )
