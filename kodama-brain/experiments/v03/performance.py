"""一つの候補を新しいプロセスで測り、全tickのP95とCPU/RSSを保存する。"""

import argparse
import json
import math
import platform
import resource
import time
from pathlib import Path

from benchmark import hashes
from life import PROFILES, run_trial


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile")
    args = parser.parse_args()
    results = Path(__file__).resolve().parents[1] / "results/v03"
    selection = json.loads((results / "selection.json").read_text())
    assert hashes() == selection["source_hashes"]
    target = results / f"performance-{args.profile}.json"
    assert not target.exists()
    changes = selection["configuration"] if args.profile == "selected" else PROFILES[args.profile]
    started_cpu = time.process_time()
    started = time.perf_counter()
    row = run_trial(6700, args.profile, "abundant", 10000, changes, True, True)
    cpu = time.process_time() - started_cpu
    wall = time.perf_counter() - started
    ordered = sorted(row["latencies_us"])
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = dict(
        profile=args.profile,
        samples=len(ordered),
        tick_p95_us=ordered[math.ceil(len(ordered) * 0.95) - 1],
        tick_max_us=max(ordered),
        peak_rss_bytes=rss if platform.system() == "Darwin" else rss * 1024,
        cpu_seconds=cpu,
        wall_seconds=wall,
        latencies_us=row["latencies_us"],
        platform=platform.platform(),
        python=platform.python_version(),
        source_hashes=hashes(),
        configuration=changes,
        note="new process;10000ticks;CPU includes simulator/observe/feedback/save; tick latency excludes observe/feedback; no plotting imports; typical workload, not maximum learned state",
    )
    assert hashes() == selection["source_hashes"]
    target.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                key: value
                for key, value in result.items()
                if key not in ["latencies_us", "source_hashes"]
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
