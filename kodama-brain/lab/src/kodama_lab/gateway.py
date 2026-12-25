"""明示選択した範囲だけを読む。秘密候補・リンク・原文ログを拒否する。"""

import json
import os
import re
import stat
from contextlib import contextmanager
from pathlib import Path

MAX_BYTES = 32768
EXTENSIONS = {".txt", ".md", ".py", ".json"}
DENIED = {
    "mail",
    "messages",
    "chats",
    "cookies",
    "login data",
    "keychains",
    "library",
    "system",
    "credentials",
    "secrets",
    "id_rsa",
    "id_ed25519",
    "node_modules",
    ".git",
}


@contextmanager
def held_parent(path: Path):
    """各祖先をNOFOLLOWで開き、検査後のリンク差替えを辿らない。macOS専用。"""
    path = path.absolute()
    if ".." in path.parts:
        raise ValueError("親ディレクトリ参照を拒否する")
    fd = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd, path.name
    finally:
        os.close(fd)


def safe_parts(path: Path) -> None:
    for part in path.parts:
        lower = part.lower()
        if (
            lower in DENIED
            or lower.startswith(".")
            or any(
                word in lower
                for word in ["password", "credential", "secret", "token", "private_key"]
            )
        ):
            raise ValueError("秘密またはシステム領域候補は読まない")


class FileGateway:
    def __init__(self, nest: Path):
        if nest.is_symlink():
            raise ValueError("Nestのリンクは拒否する")
        self.nest = nest.absolute()
        self.nest.mkdir(parents=True, exist_ok=True)
        with held_parent(self.nest / "probe"):
            pass
        self.library: Path | None = None
        self.reads = 0
        self.last_read_tick = -60
        self.scanned = 0
        self.generated: set[str] = set()
        self.moves: list[tuple[str, str]] = []

    def allow_folder(self, path: Path) -> None:
        safe_parts(path)
        if any(p.is_symlink() for p in [path, *path.parents]):
            raise ValueError("探索フォルダリンクは拒否する")
        with held_parent(path / "probe"):
            pass
        self.library = path.absolute()
        self.scanned = 0

    def read_text(self, path: Path, *, selected: bool, tick: int) -> str:
        safe_parts(path)
        if any(p.is_symlink() for p in [path, *path.parents]):
            raise ValueError("リンクを辿る読書は禁止")
        resolved = path.absolute()
        if not selected and (self.library is None or not resolved.is_relative_to(self.library)):
            raise ValueError("許可フォルダ外")
        if resolved.suffix.lower() not in EXTENSIONS or self.reads >= 1000:
            raise ValueError("対象形式または読書回数の上限")
        if not selected and tick - self.last_read_tick < 60:
            raise ValueError("自律読書の頻度上限")
        with held_parent(resolved) as (parent, name):
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise ValueError("大きすぎる文章")
            raw = os.read(fd, MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("読書中に容量上限を超えた")
        finally:
            os.close(fd)
        text = raw.decode("utf-8")
        upper = text.upper()
        if (
            any(
                marker in upper
                for marker in ["PRIVATE KEY", "BEGIN CERTIFICATE", "SSH-RSA", "AWS_ACCESS_KEY"]
            )
            or re.search(
                r"(?i)[\"']?(?:api[_-]?key|access[_-]?token|password|secret|authorization)[\"']?\s*[:=]",
                text,
            )
            or any(
                word in upper
                for word in ['"ACCESS_TOKEN"', '"PASSWORD"', "API_KEY=", "AWS_SECRET", "BEARER "]
            )
        ):
            raise ValueError("認証情報らしい本文は学習しない")
        self.reads += 1
        self.last_read_tick = tick
        return text

    def explore(self, tick: int) -> str | None:
        if self.library is None or tick - self.last_read_tick < 60:
            return None
        # 再帰走査せず、最大256件の明示フォルダ直下だけを扱う。
        entries = []
        for index, path in enumerate(self.library.iterdir()):
            if index >= 256:
                break
            if path.suffix.lower() in EXTENSIONS and not path.is_symlink():
                entries.append(path)
        if not entries:
            return None
        path = sorted(entries)[self.scanned % len(entries)]
        self.scanned += 1
        return self.read_text(path, selected=False, tick=tick)

    def artifact(self, name: str, payload: dict) -> None:
        if not name.replace("-", "").replace(".", "").isalnum() or self.nest.is_symlink():
            raise ValueError("不正な生成先")
        path = self.nest / name
        with held_parent(path) as (parent, name):
            fd = os.open(
                name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent
            )
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=True, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        self.generated.add(name)

    def tidy_one(self) -> bool:
        """この起動中に自分で生成した排泄物だけをNest内で可逆移動する。"""
        names = sorted(name for name in self.generated if name.endswith(".poop"))
        if not names:
            return False
        name = names[0]
        organized = self.nest / "organized"
        organized.mkdir(exist_ok=True)
        with held_parent(self.nest / name) as (source_fd, source_name):
            with held_parent(organized / name) as (target_fd, target_name):
                info = os.stat(source_name, dir_fd=source_fd, follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("生成物が差し替えられた")
                os.link(
                    source_name,
                    target_name,
                    src_dir_fd=source_fd,
                    dst_dir_fd=target_fd,
                    follow_symlinks=False,
                )
                os.unlink(source_name, dir_fd=source_fd)
        self.generated.remove(name)
        self.moves.append((name, "organized/" + name))
        return True

    def undo_move(self) -> bool:
        """移動先が残っているときだけ元へ戻す。既存ファイルは上書きしない。"""
        if not self.moves:
            return False
        original, moved = self.moves[-1]
        with held_parent(self.nest / moved) as (source_fd, source_name):
            with held_parent(self.nest / original) as (target_fd, target_name):
                info = os.stat(source_name, dir_fd=source_fd, follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("移動物が差し替えられた")
                os.link(
                    source_name,
                    target_name,
                    src_dir_fd=source_fd,
                    dst_dir_fd=target_fd,
                    follow_symlinks=False,
                )
                os.unlink(source_name, dir_fd=source_fd)
        self.moves.pop()
        self.generated.add(original)
        return True
