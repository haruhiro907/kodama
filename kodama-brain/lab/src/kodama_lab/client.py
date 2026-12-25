"""直列JSON Lines。時間切れ後はプロセスを止め、架空の成功を作らない。"""

import json
import queue
import subprocess
import sys
import threading
from typing import Any


class BrainClient:
    def __init__(self, timeout: float = 3.0):
        self.timeout = timeout
        self.sequence = 0
        self.responses: queue.Queue[str | None] = queue.Queue(maxsize=4)
        self.process = subprocess.Popen(
            [sys.executable, "-m", "kodama_lab.brain"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self._lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self) -> None:
        assert self.process.stdout is not None
        try:
            for line in self.process.stdout:
                if len(line) > 24 * 1024 * 1024:
                    break
                self.responses.put(line)
        finally:
            self.responses.put(None)

    def request(self, method: str, data: Any = None) -> Any:
        with self._lock:
            self.sequence += 1
            assert self.process.stdin is not None
            request = dict(protocol_version="0.4", id=self.sequence, method=method, data=data)
            try:
                self.process.stdin.write(
                    json.dumps(request, ensure_ascii=True, allow_nan=False) + "\n"
                )
                self.process.stdin.flush()
                line = self.responses.get(timeout=self.timeout)
                if line is None:
                    raise RuntimeError("頭脳プロセスが終了した")
                response = json.loads(line)
                if response.get("id") != self.sequence or not response.get("ok"):
                    raise RuntimeError("IPC応答の不一致または拒否")
                return response["data"]
            except (queue.Empty, BrokenPipeError) as error:
                self.close()
                raise TimeoutError("頭脳の応答停止。自動再実行せず停止した") from error

    def close(self) -> None:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
