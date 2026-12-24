"""v0.3の選定と未使用holdoutを分離し、生結果は上書きしない。"""

import argparse
import datetime
import hashlib
import json
import platform
import time
from pathlib import Path

from life import PROFILES, SCENARIOS, run_trial

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments/results/v03"


def hashes():
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((ROOT / "src").rglob("*.py"))
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--split", choices=["screen", "dev", "final"], default="dev")
    parser.add_argument("--profiles", nargs="+", default=list(PROFILES))
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--scenarios", nargs="+", default=list(SCENARIOS))
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    target = RESULTS / f"{args.name}.jsonl"
    assert not target.exists(), "use a new result name"
    frozen = hashes()
    if args.split == "final":
        selection = json.loads((RESULTS / "selection.json").read_text())
        assert selection["source_hashes"] == frozen
        PROFILES["selected"] = selection["configuration"]
        for name, flag in [
            ("no-goal", "goal_policy"),
            ("no-belief", "belief_policy"),
            ("no-grounding", "context_grounding"),
            ("no-concept", "concept_learning"),
            ("no-world", "adaptive_world"),
            ("no-replay", "sleep_replay"),
        ]:
            PROFILES[name] = selection["configuration"] | {flag: False}
    seeds = (
        range(4000, 4002)
        if args.split == "screen"
        else range(4000, 4010)
        if args.split == "dev"
        else range(6000, 6010)
    )
    started = time.perf_counter()
    count = 0
    with target.open("x", encoding="utf-8") as output:
        for seed in seeds:
            for profile in args.profiles:
                for scenario in args.scenarios:
                    row = run_trial(
                        seed,
                        profile,
                        scenario,
                        args.steps,
                        PROFILES[profile],
                        args.split == "final",
                    )
                    output.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + "\n")
                    output.flush()
                    count += 1
            print(f"{args.name}: seed {seed} complete ({count})", flush=True)
    assert hashes() == frozen, "source changed during evaluation"
    (RESULTS / f"{args.name}.metadata.json").write_text(
        json.dumps(
            dict(
                timestamp_utc=datetime.datetime.now(datetime.UTC).isoformat(),
                python=platform.python_version(),
                platform=platform.platform(),
                trials=count,
                source_hashes=frozen,
                steps=args.steps,
                seeds=list(seeds),
                profiles=args.profiles,
                scenarios=args.scenarios,
                elapsed_seconds=time.perf_counter() - started,
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
