"""stdin/stdout JSON Lines境界。v0.1の要求形を維持しv0.2番号を追加可能。"""

import argparse
import json
import sys
from typing import Any

from kodama.config import CreatureConfig
from kodama.core.contracts import ActionResult, AuthorizedText, Observation, UserInteraction
from kodama.engine import CognitiveEngine
from kodama.persistence.snapshot import jsonable

PROTOCOL_VERSION = "0.2"
MAX_REQUEST_BYTES = 2 * 1024 * 1024


class Protocol:
    def __init__(self):
        self.engine = CognitiveEngine()

    def request(self, request: dict[str, Any]) -> dict[str, Any]:
        """旧{method,data}は受理。version付き要求には同じversionとidを返す。"""
        try:
            if request.get("protocol_version", PROTOCOL_VERSION) not in ("0.1", "0.2"):
                raise ValueError("未対応のprotocol_version")
            method = request["method"]
            argument: Any = request.get("data")
            result: Any
            engine = self.engine
            if method == "initialize":
                self.engine = CognitiveEngine(CreatureConfig.model_validate(argument))
                result = self.engine.get_state()
            elif method == "observe":
                engine.observe(Observation.model_validate(argument))
                result = None
            elif method == "tick":
                result = engine.tick(argument)
            elif method == "feedback":
                engine.feedback(ActionResult.model_validate(argument))
                result = None
            elif method == "interact":
                engine.interact(UserInteraction.model_validate(argument))
                result = None
            elif method == "ingest_text":
                engine.ingest_text(AuthorizedText.model_validate(argument))
                result = None
            elif method in ("get_state", "get_emotion", "get_explanation", "bone"):
                result = getattr(engine, method)()
            elif method == "events":
                result = engine.drain_events()
            elif method == "memorial":
                result = engine.runtime.memorial
            elif method == "save":
                result = json.loads(engine.save())
            elif method == "load":
                engine.load(json.dumps(argument, allow_nan=False).encode())
                result = None
            elif method == "anomaly":
                result = {
                    "alert": engine.immune.alert,
                    "score": engine.immune.score,
                    "method": engine.immune.method,
                    "reason": "観測の正常基準からの偏差。感染確定ではない。",
                }
            else:
                raise ValueError("未知のmethod")
            response = {"ok": True, "data": jsonable(result)}
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as error:
            # Pydanticの詳細エラーは入力原文を含む。IPCのerrorから秘密を反射しない。
            response = {
                "ok": False,
                "error": type(error).__name__ + ": invalid request or engine state",
            }
        if "protocol_version" in request:
            response["protocol_version"] = request["protocol_version"]
        if "id" in request:
            response["id"] = request["id"]
        return response


def serve() -> None:
    protocol = Protocol()
    while True:
        line = sys.stdin.buffer.readline(MAX_REQUEST_BYTES + 1)
        if not line:
            break
        if len(line) > MAX_REQUEST_BYTES:
            print(json.dumps({"ok": False, "error": "request too large"}), flush=True)
            return
        try:
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError("object required")
            response = protocol.request(request)
        except (ValueError, UnicodeError, RecursionError):
            response = {"ok": False, "error": "invalid JSON request"}
        print(json.dumps(response, ensure_ascii=True, allow_nan=False), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=("serve", "config", "schema", "demo"), nargs="?", default="serve"
    )
    args = parser.parse_args()
    if args.command == "serve":
        serve()
    elif args.command == "config":
        print(json.dumps(jsonable(CreatureConfig.seeded()), indent=2))
    elif args.command == "schema":
        from kodama.integration.schema import contract_schema

        print(json.dumps(contract_schema(), indent=2))
    else:
        from kodama.integration.demo import demo

        demo()


if __name__ == "__main__":
    main()
