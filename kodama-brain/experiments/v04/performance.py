"""別プロセスの通常/容量圧力条件で全tick P95とプロセスRSSを測る。"""

import argparse
import json
import math
import platform
import resource
import time
from time import perf_counter_ns

from benchmark import RESULTS, hashes
from life import BASE, PROFILES, run_trial

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import (
    ActionResult,
    AuthorizedText,
    CreatureState,
    Observation,
    UserInteraction,
)


def stress(seed):
    config = CreatureConfig.seeded(
        seed,
        readable_ids=["food_a"],
        **(
            BASE
            | PROFILES["GL"]
            | dict(
                intent_arbitration=True,
                context_grounding=True,
                concept_learning=True,
                change_detection=True,
                episodic_retrieval=True,
                active_perception=True,
                memory_strategy="fifo",
            )
        ),
    )
    config = config.model_copy(
        update={
            "genome": config.genome.model_copy(
                update={"memory_capacity": 256, "lifespan": 100000.0}
            )
        }
    )
    engine = CognitiveEngine.create_research(config)
    assert engine.get_cognition()["vocabulary"] == 0 and not engine.executive.memory.records
    for index in range(512):
        engine.runtime.state = CreatureState(
            hunger=0.6,
            energy=0.5,
            boredom=0.5,
            trust=0.95,
            tick=engine.runtime.state.tick,
            age=engine.runtime.state.age,
        )
        engine.observe(Observation(source_id="food_a", food_available=True, user_present=True))
        engine.interact(UserInteraction(text=f"cue_{index % 128:04}"))
        intent = engine.tick(1.0)[0]
        engine.feedback(ActionResult(intent_id=intent.id, success=True, effectiveness=0.8))
        engine.interact(UserInteraction(approval=1))
        if index % 4 == 0:
            text = " ".join(
                "".join(chr(0x4E00 + (index * 40 + j * 5 + k) % 15000) for k in range(5))
                for j in range(8)
            )
            engine.ingest_text(AuthorizedText(source_id="food_a", text=text * 3))
    latencies = []
    for _ in range(10000):
        engine.observe(Observation(source_id="food_a", food_available=True, user_present=True))
        started = perf_counter_ns()
        intents = engine.tick(1.0)
        latencies.append((perf_counter_ns() - started) / 1000)
        for intent in intents:
            engine.feedback(ActionResult(intent_id=intent.id, success=True, effectiveness=0.85))
    return latencies, dict(
        grounding_entries=len(engine.cognition.grounding.associations),
        memory_records=len(engine.executive.memory.records),
        contexts=len(engine.language.contexts),
        candidates=len(engine.language.candidates),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile")
    args = parser.parse_args()
    target = RESULTS / f"performance-{args.profile}.json"
    assert not target.exists()
    selection = json.loads((RESULTS / "selection.json").read_text())
    assert hashes() == selection["source_hashes"]
    started_cpu = time.process_time()
    started_wall = time.perf_counter()
    if args.profile == "stress":
        latencies, audit = stress(18000)
    else:
        changes = (
            selection["configuration"] if args.profile == "selected" else PROFILES[args.profile]
        )
        row = run_trial(18000, args.profile, "abundant", 10000, changes, True, True)
        latencies = row["latencies_us"]
        audit = row["final_audit"]
    ordered = sorted(latencies)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    data = dict(
        profile=args.profile,
        samples=len(ordered),
        tick_p95_us=ordered[math.ceil(0.95 * len(ordered)) - 1],
        tick_max_us=max(ordered),
        peak_rss_bytes=rss if platform.system() == "Darwin" else rss * 1024,
        cpu_seconds=time.process_time() - started_cpu,
        wall_seconds=time.perf_counter() - started_wall,
        latencies_us=latencies,
        audit=audit,
        source_hashes=hashes(),
        python=platform.python_version(),
        platform=platform.platform(),
        note="fresh process; observe/feedback and serialization excluded from tick, included in total CPU; stress setup included in CPU/RSS, stress tick contains populated tables; one run per profile",
    )
    assert hashes() == selection["source_hashes"]
    target.write_text(json.dumps(data, indent=2) + "\n")
    print(
        json.dumps(
            {
                key: value
                for key, value in data.items()
                if key not in ["latencies_us", "source_hashes", "audit"]
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
