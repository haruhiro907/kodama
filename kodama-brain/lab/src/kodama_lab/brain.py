"""Lab専用の研究APIと集約監視。製品IPCの契約を変更しない。"""

import json
import resource
import sys
import time
from typing import Any

from kodama import CognitiveEngine, CreatureConfig, __version__
from kodama.homeostasis.dynamics import calculate_drive
from kodama.integration.protocol import MAX_REQUEST_BYTES, Protocol
from kodama.persistence.snapshot import jsonable


class LabProtocol(Protocol):
    def request(self, request: dict) -> dict:
        method = request.get("method")
        if method not in ["create_research", "restore_research", "monitor"]:
            return super().request(request)
        try:
            result: Any
            data = request.get("data")
            if method == "create_research":
                config = CreatureConfig.model_validate(data)
                if config.instance_id in self.used_ids or config.instance_id in self.deceased_ids:
                    raise ValueError("再誕生拒否")
                self.engine = CognitiveEngine.create_research(config)
                self.used_ids.add(config.instance_id)
                result = self.engine.get_state()
            elif method == "restore_research":
                if not isinstance(data, dict):
                    raise ValueError("復元データが必要")
                config = CreatureConfig.model_validate(data["config"])
                self.engine = CognitiveEngine.restore_research(
                    json.dumps(data["snapshot"]).encode(), config
                )
                self.used_ids.add(config.instance_id)
                result = self.engine.get_state()
            else:
                engine = self.engine
                result = dict(
                    engine_version=__version__,
                    state=engine.get_state(),
                    emotion=engine.get_emotion(),
                    cognition=engine.get_cognition(),
                    executive=engine.get_executive(),
                    explanation=engine.get_explanation(),
                    drive=calculate_drive(engine.get_state(), engine.config.drive),
                    reward=engine.runtime.diagnostics.reward,
                    completed=engine.runtime.diagnostics.completed,
                    nominal_mse=engine.runtime.diagnostics.nominal_mse
                    / max(1, engine.runtime.diagnostics.completed),
                    learned_mse=engine.runtime.diagnostics.learned_mse
                    / max(1, engine.runtime.diagnostics.completed),
                    learner_norm=sum(
                        abs(v)
                        for row in (
                            engine.learner.reward_sum
                            if hasattr(engine.learner, "reward_sum")
                            else engine.learner.weights
                        )
                        for v in row
                    ),
                    graph_nodes=len(engine.language.vocabulary()),
                    graph_edges=len(engine.language.edges),
                    peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    cpu_seconds=time.process_time(),
                )
            return dict(
                ok=True,
                data=jsonable(result),
                id=request.get("id"),
                protocol_version=request.get("protocol_version"),
            )
        except (ValueError, KeyError, TypeError):
            return dict(ok=False, error="Lab request rejected", id=request.get("id"))


def main() -> None:
    protocol = LabProtocol()
    while line := sys.stdin.buffer.readline(MAX_REQUEST_BYTES + 1):
        if len(line) > MAX_REQUEST_BYTES:
            break
        try:
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError("requestはobject")
            response = protocol.request(request)
        except (ValueError, TypeError, KeyError):
            response = dict(ok=False, error="Lab invalid request")
        print(json.dumps(response, ensure_ascii=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
