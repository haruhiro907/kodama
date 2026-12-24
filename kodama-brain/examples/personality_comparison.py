"""異なる遺伝情報の新生個体へ同じ観測を与える。"""

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import ActionResult, Observation

for seed in (1, 2, 3):
    engine = CognitiveEngine(CreatureConfig.seeded(seed, readable_ids=["resource"]))
    actions = []
    for _ in range(30):
        engine.observe(Observation(source_id="resource", food_available=True, user_present=True))
        for intent in engine.tick(1.0):
            actions.append(intent.action.value)
            engine.feedback(ActionResult(intent_id=intent.id, success=True))
    print(seed, actions)
