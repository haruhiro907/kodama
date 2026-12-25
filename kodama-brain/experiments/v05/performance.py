"""頭脳のみの別プロセスで1万tickのP95/RSSを保存する。"""

import argparse
import platform
import resource
import statistics

from common import PROFILES, freeze, save
from life import run_trial


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=["v02", "v03", "E", "selected"])
    args = parser.parse_args()
    source = freeze(True)
    trial = run_trial(36000, args.profile, "partial", 10000, PROFILES[args.profile], True, True)
    latencies = sorted(trial.pop("latencies_us"))
    save(
        "performance-" + args.profile,
        [
            dict(
                profile=args.profile,
                calls=len(latencies),
                median_us=statistics.median(latencies),
                p95_us=latencies[int(len(latencies) * 0.95) - 1],
                max_us=max(latencies),
                peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6,
                platform=platform.platform(),
                trial=trial,
            )
        ],
        source,
    )


if __name__ == "__main__":
    main()
