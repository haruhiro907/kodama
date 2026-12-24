"""OS操作をせず、仮想的な行動結果だけで生活を進める。"""

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import ActionResult, Observation

engine = CognitiveEngine(CreatureConfig.seeded(4, readable_ids=["resource"]))
for _ in range(30):
    engine.observe(Observation(source_id="resource", food_available=True, user_present=True))
    for intent in engine.tick(1.0):
        engine.feedback(ActionResult(intent_id=intent.id, success=True))
print(engine.get_state().model_dump_json(indent=2))
