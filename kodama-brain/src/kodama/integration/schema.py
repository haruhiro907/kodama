"""公開型のJSON Schemaをコードから生成する。"""

from typing import Any

from pydantic import create_model

from kodama.cognition.executive.explanation import ExecutiveTrace
from kodama.config import CreatureConfig, Genome
from kodama.core.contracts import (
    ActionIntent,
    ActionResult,
    AuthorizedText,
    CreatureState,
    DecisionExplanation,
    EmotionState,
    EngineEvent,
    Memorial,
    Observation,
    UserInteraction,
)
from kodama.lifecycle.identity import LifeIdentity


def contract_schema() -> dict:
    types = (
        ExecutiveTrace,
        LifeIdentity,
        CreatureConfig,
        Genome,
        CreatureState,
        Observation,
        ActionIntent,
        ActionResult,
        UserInteraction,
        EmotionState,
        DecisionExplanation,
        AuthorizedText,
        EngineEvent,
        Memorial,
    )
    definitions: dict[str, Any] = {model.__name__: (model, ...) for model in types}
    contract = create_model("KCEContract", **definitions)
    schema = contract.model_json_schema()
    schema["$id"] = "https://kodama.local/schemas/kce-v0.4.json"
    return schema
