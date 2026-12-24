"""共通入力列でRust/Pythonの状態・重み・候補評価を比較する。"""

import json
import math
import subprocess
import sys
from pathlib import Path

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import ActionResult, AuthorizedText, Observation, UserInteraction
from kodama.persistence.snapshot import jsonable

ROOT = Path(__file__).resolve().parents[2]
EXE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "legacy/rust/target/release/kce-cli"


class Rust:
    def __init__(self):
        self.process = subprocess.Popen(
            [str(EXE), "serve"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )

    def call(self, method, data=None):
        self.process.stdin.write(
            json.dumps(dict(method=method, data=jsonable(data)), ensure_ascii=True) + "\n"
        )
        self.process.stdin.flush()
        response = json.loads(self.process.stdout.readline())
        assert response["ok"], response
        return response["data"]

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=5)


def assert_close(first, second, path=""):
    if isinstance(first, dict):
        for key, value in first.items():
            assert_close(value, second[key], path + "/" + key)
    elif isinstance(first, list):
        assert len(first) == len(second), (path, len(first), len(second))
        for index, (a, b) in enumerate(zip(first, second, strict=True)):
            assert_close(a, b, path + f"/{index}")
    elif isinstance(first, (int, float)) and not isinstance(first, bool):
        assert math.isclose(first, second, abs_tol=1e-10, rel_tol=1e-10), (path, first, second)
    else:
        assert first == second, (path, first, second)


def main():
    rows = []
    for algorithm, model in [("bandit", "kce5"), ("q_learning", "kce3"), ("sarsa", "kce3")]:
        for seed in [0, 1, 9]:
            config = CreatureConfig.seeded(
                seed, model=model, algorithm=algorithm, readable_ids=["book"], nest_ids=["nest"]
            )
            python = CognitiveEngine(config)
            rust = Rust()
            rust.call("initialize", config)
            try:
                for tick in range(150):
                    observation = Observation(
                        source_id="book",
                        food_available=tick % 11 != 0,
                        user_present=tick % 7 == 0,
                        file_changes=90.0 if tick == 80 else 5.0,
                    )
                    python.observe(observation)
                    rust.call("observe", observation)
                    if tick % 20 == 0:
                        text = AuthorizedText(
                            source_id="book",
                            text=f"森のこだまは眠る。森のこだまは遊ぶ。local local {tick}",
                            export_approved_terms=["こだま"],
                        )
                        python.ingest_text(text)
                        rust.call("ingest_text", text)
                    if tick % 13 == 0:
                        interaction = UserInteraction(text="未知のcue", approval=0.6, care=0.2)
                        python.interact(interaction)
                        rust.call("interact", interaction)
                    intents = python.tick(1.0)
                    reference = rust.call("tick", 1.0)
                    assert_close(jsonable(intents), reference, "intents")
                    scores = python.get_explanation().scores
                    rust_scores = rust.call("get_explanation")["scores"]
                    for current, old in zip(scores, rust_scores, strict=True):
                        assert_close(
                            {
                                key: value
                                for key, value in jsonable(current).items()
                                if key != "prediction"
                            },
                            old,
                            "scores",
                        )
                    for intent in intents:
                        result = ActionResult(
                            intent_id=intent.id,
                            success=tick % 17 != 0,
                            effectiveness=0.7 + 0.3 * (tick % 5) / 4,
                        )
                        python.feedback(result)
                        rust.call("feedback", result)
                    assert_close(jsonable(python.get_state()), rust.call("get_state"), "state")
                    snapshot = rust.call("save")
                    assert_close(python.learner.weights, snapshot["learner"]["weights"], "weights")
                    assert_close(jsonable(python.world), snapshot["world"], "world")
                    assert_close(python.random.state, snapshot["rng"]["state"], "rng")
                    assert_close(python.bone(), rust.call("bone"), "bone")
                    # 旧snapshotからの明示的復元も同じ物理状態と学習値を保つ。
                    if tick == 50:
                        imported = CognitiveEngine(config)
                        imported.load(json.dumps(snapshot).encode())
                        assert_close(jsonable(imported.get_state()), jsonable(python.get_state()))
                rows.append(dict(seed=seed, algorithm=algorithm, ticks=150, status="pass"))
            finally:
                rust.close()
    target = ROOT / "experiments/results/parity.json"
    result = {"tolerance": 1e-10, "rows": rows}
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        assert json.loads(target.read_text()) == result, "saved parity report differs"
    else:
        target.write_text(json.dumps(result, indent=2) + "\n")
    print(f"PASS: {len(rows)} common streams, {sum(row['ticks'] for row in rows)} transitions")


if __name__ == "__main__":
    main()
