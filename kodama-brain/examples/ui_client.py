"""外部UI側の接続例。OS実行は含めず、タイムアウトと応答IDを検証する。"""

from __future__ import annotations

import json
import queue
import subprocess
import sys
import threading
from typing import Any


class BrainClient:
    def __init__(self, timeout: float = 5.0):
        self.timeout = timeout
        self.sequence = 0
        self.responses: queue.Queue[str | None] = queue.Queue()
        self.process = subprocess.Popen(
            [sys.executable, "-m", "kodama.integration.protocol", "serve"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )

        def read_responses():
            try:
                for line in self.process.stdout:
                    self.responses.put(line)
            finally:
                self.responses.put(None)

        self.reader = threading.Thread(target=read_responses, daemon=True)
        self.reader.start()

    def request(self, method: str, data: Any = None) -> Any:
        # このclientは直列呼出専用。UI側で同時要求を送る場合は自分で多重化する。
        self.sequence += 1
        request = {"protocol_version": "0.2", "id": self.sequence, "method": method, "data": data}
        self.process.stdin.write(json.dumps(request, ensure_ascii=True) + "\n")
        self.process.stdin.flush()
        try:
            line = self.responses.get(timeout=self.timeout)
        except queue.Empty as error:
            self.close()
            raise TimeoutError("brain response timed out; do not retry actions blindly") from error
        if line is None:
            raise RuntimeError("brain process exited")
        response = json.loads(line)
        if response.get("id") != self.sequence:
            raise RuntimeError("response ID mismatch")
        if not response["ok"]:
            raise ValueError(response["error"])
        return response["data"]

    def close(self) -> None:
        if self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                self.process.wait(timeout=2)


if __name__ == "__main__":
    from kodama import CreatureConfig
    from kodama.persistence.snapshot import jsonable

    client = BrainClient()
    try:
        client.request("initialize", jsonable(CreatureConfig.seeded(2)))
        intents = client.request("tick", 1.0)
        # 本物のUIではintentを承認・実行した後にのみfeedbackする。
        print(
            json.dumps(
                {"intent_requests_only": intents, "state": client.request("get_state")},
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        client.close()
