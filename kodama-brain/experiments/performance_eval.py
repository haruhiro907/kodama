"""独立した新プロセスで全tick標本、CPU、peak RSSを測定する。"""

import argparse
import json
import math
import platform
import resource
import time
from pathlib import Path

from simulator import action_effectiveness, environment

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import ActionResult


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=["KCE-5-Python", "KCE-10"])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    config_data = json.loads((root / "experiments/results/selection-v02.json").read_text())
    changes = config_data["configuration"] if args.profile == "KCE-10" else {}
    config = CreatureConfig.seeded(3000, readable_ids=["food_a", "food_b"], **changes)
    values = config.model_dump()
    values["genome"]["lifespan"] = 20000
    engine = CognitiveEngine(CreatureConfig.model_validate(values))
    latencies = []
    start_cpu = time.process_time()
    start_wall = time.perf_counter()
    for step in environment(3000, "sudden_move", 10000, True):
        engine.observe(step.observation)
        before = time.perf_counter_ns()
        intents = engine.tick(1.0)
        latencies.append((time.perf_counter_ns() - before) / 1000)
        for intent in intents:
            success, effect = action_effectiveness(intent.action, step, "sudden_move", True)
            engine.feedback(
                ActionResult(intent_id=intent.id, success=success, effectiveness=effect)
            )
    cpu = time.process_time() - start_cpu
    wall = time.perf_counter() - start_wall
    ordered = sorted(latencies)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOSはbyte、LinuxはKiB。専用プロセスには描画ライブラリをimportしない。
    rss_bytes = rss if platform.system() == "Darwin" else rss * 1024
    paced_cpu_start = time.process_time()
    paced_wall_start = time.perf_counter()
    for step in environment(3001, "abundant", 10):
        engine.observe(step.observation)
        for intent in engine.tick(1.0):
            engine.feedback(ActionResult(intent_id=intent.id, success=True, effectiveness=1.0))
        time.sleep(1.0)
    paced_cpu = time.process_time() - paced_cpu_start
    paced_wall = time.perf_counter() - paced_wall_start
    result = dict(
        profile=args.profile,
        platform=platform.platform(),
        python=platform.python_version(),
        samples=len(latencies),
        tick_p95_us=ordered[math.ceil(len(ordered) * 0.95) - 1],
        tick_max_us=max(ordered),
        tick_latencies_us=latencies,
        peak_rss_bytes=rss_bytes,
        batch_cpu_seconds=cpu,
        batch_wall_seconds=wall,
        paced_seconds=paced_wall,
        paced_cpu_seconds=paced_cpu,
        paced_cpu_percent=100 * paced_cpu / paced_wall,
        note="one seed, 10000 simulated ticks, then10 ticks at1Hz; typical trial only; peak RSS includes package/imports; tick latency excludes observe/feedback; CPU includes them",
    )
    target = root / f"experiments/results/performance-{args.profile}-v02.json"
    assert not target.exists()
    target.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "tick_latencies_us"}))


if __name__ == "__main__":
    main()
