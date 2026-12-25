"""本人のprivate保存、死亡台帳、未完了行動をホスト側で管理する。"""

import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kodama_lab.gateway import held_parent


def now() -> str:
    return datetime.now(UTC).isoformat()


def atomic_json(path: Path, value: Any) -> None:
    if path.is_symlink():
        raise ValueError("保存先リンクは使用できない")
    encoded = json.dumps(value, ensure_ascii=True, allow_nan=False).encode()
    fd, name = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    with os.fdopen(fd, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(name, path)
    if os.name == "posix":
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


class LifeStore:
    def __init__(self, directory: Path):
        if directory.is_symlink():
            raise ValueError("保存領域リンクは拒否する")
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with held_parent(self.directory / ".lock") as (parent, name):
            lock_fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        self.lock = os.fdopen(lock_fd, "a+b")
        if os.name != "posix":
            self.lock.close()
            raise RuntimeError("Labホストは現在macOS専用。頭脳はWindowsにも対応")
        import fcntl

        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.registry = self.read("registry.json", dict(active=None, deceased=[]))
        self.folder: Path | None = None
        self.instance = ""

    def read(self, name: str, default: Any = None) -> Any:
        path = self.directory / name
        if path.is_symlink():
            raise ValueError("保存ファイルリンクは拒否する")
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default

    def select(self, instance: str) -> None:
        if not instance.startswith("lab-") or not instance[4:].isalnum():
            raise ValueError("不正な個体ID")
        folder = self.directory / instance
        if folder.is_symlink():
            raise ValueError("個体領域リンクは拒否する")
        folder.mkdir(exist_ok=True, mode=0o700)
        self.instance, self.folder = instance, folder

    def save(self, snapshot: dict[str, Any], metadata: dict[str, Any]) -> None:
        assert self.folder is not None
        if not snapshot["runtime"]["state"]["alive"]:
            if self.instance not in self.registry["deceased"]:
                self.registry["deceased"].append(self.instance)
                atomic_json(self.directory / "registry.json", self.registry)
        raw = json.dumps(snapshot, sort_keys=True, ensure_ascii=True, allow_nan=False).encode()
        envelope = dict(
            format="kodama.lab.life",
            version=1,
            sha256=hashlib.sha256(raw).hexdigest(),
            snapshot=snapshot,
            metadata=metadata,
            metadata_sha256=hashlib.sha256(
                json.dumps(metadata, sort_keys=True, ensure_ascii=True, allow_nan=False).encode()
            ).hexdigest(),
        )
        latest = self.folder / "latest.private.json"
        if latest.exists():
            # 破損時も黙って古い個体へ巻き戻さない。previousは手動調査用。
            if latest.is_symlink():
                raise ValueError("保存リンク拒否")
            atomic_json(self.folder / "previous.private.json", json.loads(latest.read_bytes()))
        atomic_json(latest, envelope)
        self.registry["active"] = self.instance
        atomic_json(self.directory / "registry.json", self.registry)

    def restore(self) -> dict[str, Any]:
        assert self.folder is not None
        latest = self.folder / "latest.private.json"
        if latest.is_symlink():
            raise ValueError("保存リンク拒否")
        data = json.loads(latest.read_bytes())
        if data.get("format") != "kodama.lab.life" or data.get("version") != 1:
            raise ValueError("未知の保存形式")
        raw = json.dumps(
            data["snapshot"], sort_keys=True, ensure_ascii=True, allow_nan=False
        ).encode()
        if hashlib.sha256(raw).hexdigest() != data["sha256"]:
            raise ValueError("保存破損。自動再誕生・巻戻しを行わない")
        metadata_hash = hashlib.sha256(
            json.dumps(
                data["metadata"], sort_keys=True, ensure_ascii=True, allow_nan=False
            ).encode()
        ).hexdigest()
        if data.get("metadata_sha256", metadata_hash) != metadata_hash:
            raise ValueError("個体メタデータの破損")
        if data["snapshot"]["config"]["instance_id"] != self.instance:
            raise ValueError("本人ID不一致")
        if (
            self.instance in self.registry["deceased"]
            and data["snapshot"]["runtime"]["state"]["alive"]
        ):
            raise ValueError("死亡台帳にある個体を復活できない")
        return data

    def ledger(
        self, intent: dict[str, Any], status: str, result: dict[str, Any] | None = None
    ) -> None:
        assert self.folder is not None
        atomic_json(
            self.folder / "action.private.json", dict(intent=intent, status=status, result=result)
        )

    def log(self, event: str, details: dict[str, Any]) -> None:
        assert self.folder is not None
        path = self.folder / "events.log.jsonl"
        if path.is_symlink():
            raise ValueError("ログリンク拒否")
        with held_parent(path) as (parent, name):
            fd = os.open(
                name, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600, dir_fd=parent
            )
        with os.fdopen(fd, "a", encoding="utf-8") as stream:
            stream.write(
                json.dumps(
                    dict(timestamp=now(), creature_id=self.instance, event=event, **details),
                    ensure_ascii=True,
                    allow_nan=False,
                )
                + "\n"
            )

    def close(self) -> None:
        self.lock.close()
