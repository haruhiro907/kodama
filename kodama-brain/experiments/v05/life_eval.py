"""旧15生活条件を新seedで再比較。既存結果を上書きしない。"""

import argparse

from common import PROFILES, freeze, save
from life import SCENARIOS, run_trial


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--long", action="store_true")
    args = parser.parse_args()
    source = freeze(args.final)
    seeds = range(35000, 35010) if args.long else range(32000, 32020)
    if not args.final:
        seeds = range(20100, 20105)
    profiles = (
        ["v02", "v03", "E", "selected"]
        if args.final
        else ["E", "bounded", "shrink", "uncertainty", "context"]
    )
    rows = []
    for seed in seeds:
        for profile in profiles:
            for scenario in ["partial"] if args.long else SCENARIOS:
                rows.append(
                    run_trial(
                        seed,
                        profile,
                        scenario,
                        10000 if args.long else 400,
                        PROFILES[profile],
                        args.final,
                    )
                )
        print(args.name, seed, flush=True)
    save(args.name, rows, source, final=args.final, long=args.long)


if __name__ == "__main__":
    main()
