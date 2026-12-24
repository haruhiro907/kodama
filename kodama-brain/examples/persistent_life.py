"""ホスト側だけが保存/死亡台帳を管理する例。頭脳モジュールはファイルを触らない。"""

import argparse
import json
import uuid
from pathlib import Path

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Action, ActionResult, Observation


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=True, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--new", action="store_true", help="明示的に別IDの個体を誕生させる")
    parser.add_argument("--steps", type=int, default=1)
    args = parser.parse_args()
    if not 0 <= args.steps <= 10000:
        raise ValueError("stepsは0–10000")
    directory = args.directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    registry_path = directory / "registry.json"
    registry = (
        json.loads(registry_path.read_text(encoding="utf-8"))
        if registry_path.exists()
        else {"active": None, "deceased": []}
    )
    if args.new or registry["active"] is None:
        config = CreatureConfig.seeded(
            instance_id="kodama-" + uuid.uuid4().hex, readable_ids=["food"], nest_ids=["nest"]
        )
        engine = CognitiveEngine.birth(config)
        registry["active"] = config.instance_id
    else:
        instance = registry["active"]
        if (
            not isinstance(instance, str)
            or not instance.startswith("kodama-")
            or not instance[7:].isalnum()
        ):
            raise ValueError("不正なホスト台帳ID")
        path = directory / f"{instance}.private.json"
        data = path.read_bytes()
        config = CreatureConfig.model_validate(json.loads(data)["config"])
        if config.instance_id != instance:
            raise ValueError("台帳とsnapshotの個体ID不一致")
        if instance in registry["deceased"]:
            # 死亡記録は表示だけ可能。生存checkpointへ巻き戻さない。
            if json.loads(data)["runtime"]["state"]["alive"]:
                raise ValueError("死亡個体の生存checkpointは復元しない")
            engine = CognitiveEngine.restore(data, config)
        else:
            engine = CognitiveEngine.restore(
                data, config, deceased_ids=frozenset(registry["deceased"])
            )
    for _ in range(args.steps):
        if not engine.get_state().alive:
            break
        engine.observe(Observation(source_id="food", food_available=True, user_present=True))
        for intent in engine.tick(1.0):
            if intent.action != Action.EXPORT_BONE:
                engine.feedback(ActionResult(intent_id=intent.id, success=True))
        if not engine.get_state().alive and config.instance_id not in registry["deceased"]:
            registry["deceased"].append(config.instance_id)
            # 死亡台帳を先に永続化し、途中停止でも生存側へ戻らない。
            atomic_json(registry_path, registry)
        atomic_json(directory / f"{config.instance_id}.private.json", json.loads(engine.save()))
        atomic_json(registry_path, registry)
    if not (directory / f"{config.instance_id}.private.json").exists():
        atomic_json(directory / f"{config.instance_id}.private.json", json.loads(engine.save()))
        atomic_json(registry_path, registry)
    print(
        json.dumps(
            {"cognition": engine.get_cognition(), "state": engine.get_state().model_dump()},
            ensure_ascii=True,
        )
    )


if __name__ == "__main__":
    main()
