"""ActionIntentの公開payloadだけを組み立てる。私的統計生成を自動公開しない。"""

from kodama.config import CreatureConfig
from kodama.core.contracts import Action, ActionIntent
from kodama.core.runtime import Runtime
from kodama.language.character_model import CharacterModel
from kodama.memory.episodic import Memory
from kodama.safety.policy import target_for


def create_intent(
    runtime: Runtime,
    config: CreatureConfig,
    action: Action,
    language: CharacterModel,
    memory: Memory,
) -> ActionIntent:
    runtime.sequence += 1
    payload = None
    if action == Action.EXPORT_BONE:
        payload = language.safe_export()
    elif action == Action.EXCRETE:
        payload = dict(format="kce.poop", version=1, discarded_records=memory.discarded)
    elif action == Action.GENERATE:
        payload = dict(
            format="kce.safe_text", version=1, text=" ".join(sorted(language.approved)[:12])
        )
    return ActionIntent(
        id=f"{config.instance_id}-{runtime.sequence:016x}",
        action=action,
        target_id=target_for(action, config, runtime.observation),
        duration=1.0,
        payload=payload,
    )
