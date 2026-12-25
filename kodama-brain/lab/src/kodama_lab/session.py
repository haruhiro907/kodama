"""実行台帳と実際の身体完了を照合する。UIから学習値を書き換えない。"""

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

from kodama import CreatureConfig
from kodama_lab.client import BrainClient
from kodama_lab.gateway import FileGateway
from kodama_lab.storage import LifeStore, now

PROFILES: dict[str, dict[str, Any]] = {
    "KCE-5": {},
    "v02": dict(
        model="kce10",
        algorithm="lin_ucb",
        controller="completion",
        learning_retention=0.995,
        language_mode="ppm",
        grounding_mode="reward",
        vocabulary_replacement=True,
        detector="online_z",
    ),
}
PROFILES["v03"] = PROFILES["v02"] | dict(
    goal_policy=True, belief_policy=True, adaptive_world=True, sleep_replay=True
)
PROFILES["v04-E"] = PROFILES["v03"] | dict(executive_policy=True)
PROFILES["v05"] = PROFILES["v04-E"] | dict(learning_gate="bounded", goal_commitment=True)


class HostSession:
    def __init__(
        self,
        directory: Path,
        *,
        new: bool,
        profile: str = "KCE-5",
        seed: int = 2027,
        domain: str = "live",
        short_life: bool = False,
    ):
        if short_life and domain != "research":
            raise ValueError("短寿命実験は研究領域で誕生させる")
        self.store = LifeStore(directory)
        self.client = BrainClient()
        self.closed = False
        self.pending: dict[str, Any] | None = None
        self.food = True
        self.observation_id = 0
        self.previous_nest: set[str] = set()
        self.quiet = False
        self.allow_tidy = False
        self.last_user_tick = 0
        self.gateway = FileGateway(self.store.directory / "Nest")
        try:
            if new:
                if self.store.registry["active"]:
                    raise ValueError("既存個体を上書きしない。新生には別の保存領域を指定する")
                instance = "lab-" + uuid.uuid4().hex
                self.store.select(instance)
                config = CreatureConfig.seeded(
                    seed,
                    instance_id=instance,
                    readable_ids=["food", "manual", "library"],
                    nest_ids=["nest"],
                    purpose="research" if domain == "research" else "production",
                    **PROFILES[profile],
                )
                config = config.model_copy(
                    update={
                        "genome": config.genome.model_copy(
                            update={"lifespan": 90.0 if short_life else 2592000.0}
                        )
                    }
                )
                self.config = config.model_dump(mode="json")
                self.client.request(
                    "create_research" if domain == "research" else "birth", self.config
                )
                self.metadata = dict(
                    domain=domain,
                    profile=profile,
                    born_at=now(),
                    initial=self.client.request("get_cognition"),
                    food=True,
                    observer_notes=0,
                    observer_version=1,
                )
            else:
                instance = self.store.registry["active"]
                if not instance:
                    raise ValueError("新生は明示的な「誕生」操作が必要")
                self.store.select(instance)
                envelope = self.store.restore()
                self.metadata = envelope["metadata"]
                if self.metadata["domain"] != domain:
                    raise ValueError("研究/育成領域の不一致")
                self.config = envelope["snapshot"]["config"]
                self.client.request(
                    "restore_research" if domain == "research" else "restore",
                    dict(config=self.config, snapshot=envelope["snapshot"]),
                )
                self.food = self.metadata.get("food", True)
                if self.metadata.get("nest"):
                    self.gateway = FileGateway(Path(self.metadata["nest"]))
                pending = envelope["snapshot"]["runtime"]["pending"]
                if pending and envelope["snapshot"]["runtime"]["state"]["alive"]:
                    # 身体を無条件に再実行しない。確定済み結果だけ再送する。
                    assert self.store.folder is not None
                    ledger_path = self.store.folder / "action.private.json"
                    if ledger_path.is_symlink():
                        raise ValueError("台帳リンク拒否")
                    ledger = json.loads(ledger_path.read_bytes()) if ledger_path.exists() else {}
                    intent = pending["intent"]
                    result = (
                        ledger.get("result")
                        if ledger.get("intent", {}).get("id") == intent["id"]
                        and ledger.get("status") == "completed"
                        else dict(intent_id=intent["id"], success=False, effectiveness=0.0)
                    )
                    if not isinstance(result, dict):
                        result = dict(intent_id=intent["id"], success=False, effectiveness=0.0)
                    self.client.request("feedback", result)
                    self.log(
                        "recovered_pending",
                        dict(action_id=intent["id"], verified=result["success"]),
                    )
            self.config_hash = hashlib.sha256(
                json.dumps(self.config, sort_keys=True).encode()
            ).hexdigest()
            self.previous_nest = {
                path.name
                for path in self.gateway.nest.iterdir()
                if path.suffix not in [".poop", ".bone"]
            }
            self.view = self.client.request("monitor")
            self.last_user_tick = self.view["state"]["tick"] - 60 if not new else 0
            self.save()
            self.log(
                "birth" if new else "restore",
                dict(initial_knowledge=self.metadata["initial"]["vocabulary"]),
            )
        except Exception:
            self.client.close()
            self.store.close()
            raise

    def log(self, event: str, details: dict[str, Any]) -> None:
        self.store.log(
            event,
            dict(
                engine_version=self.view["engine_version"] if hasattr(self, "view") else "unknown",
                config_hash=getattr(self, "config_hash", ""),
                observation_id=self.observation_id,
                **details,
            ),
        )

    def save(self) -> None:
        self.metadata["food"] = self.food
        self.metadata["nest"] = str(self.gateway.nest)
        self.store.save(self.client.request("save"), self.metadata)

    def begin(self) -> dict[str, Any] | None:
        if self.pending or not self.view["state"]["alive"]:
            return None
        current_nest = {
            path.name
            for path in self.gateway.nest.iterdir()
            if path.suffix not in [".poop", ".bone"]
        }
        # 旧研究個体の観測分布を暗黙変更しない。新生だけ差分観測を採用する。
        changes = (
            len(current_nest ^ self.previous_nest)
            if self.metadata.get("observer_version") == 1
            else sum(1 for _ in self.gateway.nest.iterdir())
        )
        self.previous_nest = current_nest
        self.observation_id += 1
        self.client.request(
            "observe",
            dict(
                source_id="food",
                food_available=self.food,
                user_present=not self.quiet
                and self.view["state"]["tick"] - self.last_user_tick < 60,
                reliability=0.99,
                file_changes=float(changes),
            ),
        )
        intents = self.client.request("tick", 1.0)
        self.view = self.client.request("monitor")
        self.save()
        if not intents:
            return None
        self.pending = intents[0]
        self.store.ledger(self.pending, "started")
        self.log(
            "action_start",
            dict(
                action_id=self.pending["id"],
                action=self.pending["action"],
                goal_id=self.view["executive"]["trace"]["goal"],
                state=self.view["state"],
                reason=self.view["explanation"]["controller_reason"],
            ),
        )
        return self.pending

    def complete(
        self, *, rendered: bool, moved: bool = False, arrived: bool = False
    ) -> dict[str, Any]:
        intent = self.pending
        if intent is None:
            raise ValueError("未完了行動なし")
        action = intent["action"]
        success = rendered
        try:
            if action == "eat":
                success &= intent["target_id"] in self.config["readable_ids"] and self.food
            if action == "explore":
                success &= intent["target_id"] in self.config["readable_ids"] and moved
            if action == "explore" and success:
                text = self.gateway.explore(self.view["state"]["tick"])
                if text:
                    self.client.request("ingest_text", dict(source_id="library", text=text))
            if action in ["move", "approach", "flee"]:
                success &= moved
            if action == "return_nest":
                success &= arrived
            if action == "move_nest_file":
                success &= self.allow_tidy and self.gateway.tidy_one()
            if action == "generate":
                success = False  # 私的な生成文を公開ファイルへ書き出さない。
            if action in ["excrete", "export_bone"] and success:
                if intent["target_id"] not in self.config["nest_ids"]:
                    raise ValueError("Nest権限なし")
                payload = (
                    intent.get("payload")
                    if action == "export_bone"
                    else dict(kind="metabolic_waste", version=1)
                )
                if action == "export_bone":
                    # 頭脳の公開許可語のみを含むbone()契約を再取得して照合。
                    payload = self.client.request("bone")
                if not isinstance(payload, dict):
                    raise ValueError("生成物はobject")
                self.gateway.artifact(
                    intent["id"] + (".bone" if action == "export_bone" else ".poop"), payload
                )
        except (OSError, ValueError, UnicodeError):
            success = False
        result = dict(
            intent_id=intent["id"], success=bool(success), effectiveness=1.0 if success else 0.0
        )
        self.store.ledger(intent, "completed", result)
        # 死亡のboneは通常行動のpendingではない。
        if action != "export_bone":
            self.client.request("feedback", result)
        self.pending = None
        previous = self.view
        self.view = self.client.request("monitor")
        self.log(
            "action_end",
            dict(
                action_id=intent["id"],
                action=action,
                result=result,
                reward_delta=self.view["reward"] - previous["reward"],
                state=self.view["state"],
                prediction_error=self.view["learned_mse"],
                knowledge=self.view["cognition"],
                interruption_reason=self.view["explanation"]["controller_reason"],
            ),
        )
        self.save()
        return self.view

    def interact(self, text: str = "", approval: float = 0.0, care: float = 0.0) -> dict[str, Any]:
        self.last_user_tick = self.view["state"]["tick"]
        self.client.request("interact", dict(text=text, approval=approval, care=care))
        self.view = self.client.request("monitor")
        self.log(
            "interaction",
            dict(has_text=bool(text), text_characters=len(text), approval=approval, care=care),
        )
        self.save()
        return self.view

    def read_text(self, text: str) -> dict[str, Any]:
        if not 0 < len(text) <= 32768:
            raise ValueError("文章は1–32768文字")
        self.last_user_tick = self.view["state"]["tick"]
        self.client.request("ingest_text", dict(source_id="manual", text=text))
        self.view = self.client.request("monitor")
        self.log("reading", dict(characters=len(text), knowledge=self.view["cognition"]))
        self.save()
        return self.view

    def note(self, category: str) -> None:
        if category not in [
            "natural",
            "unnatural",
            "interesting",
            "unexpected",
            "understanding_seemed",
            "interrupted",
            "stuck",
        ]:
            raise ValueError("未知の観察分類")
        self.log(
            "observer_note",
            dict(
                category=category,
                action_id=self.pending["id"] if self.pending else None,
                state=self.view["state"],
                reason=self.view["explanation"]["controller_reason"],
            ),
        )
        self.metadata["observer_notes"] += 1
        # 観察記録からinteract/feedbackは呼ばない。

    def select_nest(self, path: Path) -> None:
        self.gateway = FileGateway(path)
        self.allow_tidy = False
        self.save()

    def rest(self) -> None:
        """静かな観測環境にする。SLEEPの選択や文字列の意味は強制しない。"""
        self.quiet = not self.quiet
        self.log("quiet_environment", dict(enabled=self.quiet))

    def close(self) -> None:
        if not self.closed:
            try:
                self.save()
            finally:
                self.client.close()
                self.store.close()
                self.closed = True
