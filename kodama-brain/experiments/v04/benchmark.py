"""主比較と長期を別結果へ保存し、最終前後でソースと選定を検証する。"""

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

from life import PROFILES, SCENARIOS, run_trial

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments/results/v04"


def hashes():
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((ROOT / "src").rglob("*.py"))
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument(
        "--split", choices=["screen", "dev", "final", "long-dev", "long-final"], default="dev"
    )
    parser.add_argument("--profiles", nargs="+", default=list(PROFILES))
    parser.add_argument("--scenarios", nargs="+", default=list(SCENARIOS))
    parser.add_argument("--steps", type=int, default=300)
    args = parser.parse_args()
    target = RESULTS / f"{args.name}.jsonl"
    assert not target.exists()
    final = "final" in args.split
    frozen = hashes()
    if final:
        selection = json.loads((RESULTS / "selection.json").read_text())
        assert selection["source_hashes"] == frozen
        PROFILES["selected"] = selection["configuration"]
        for name, flag in [
            ("no-commitment", "goal_commitment"),
            ("no-learning-control", "adaptive_learning"),
            ("no-change", "change_detection"),
            ("no-memory", "episodic_retrieval"),
            ("no-perception", "active_perception"),
            ("no-intent", "intent_arbitration"),
        ]:
            PROFILES[name] = selection["configuration"] | {flag: False}
    seeds = (
        range(8100, 8104)
        if args.split == "screen"
        else range(9000, 9020)
        if args.split == "dev"
        else range(12000, 12020)
        if args.split == "final"
        else range(9700, 9710)
        if args.split == "long-dev"
        else range(17000, 17010)
    )
    started = time.perf_counter()
    trials = 0
    with target.open("x") as stream:
        for seed in seeds:
            for profile in args.profiles:
                for scenario in args.scenarios:
                    row = run_trial(seed, profile, scenario, args.steps, PROFILES[profile], final)
                    stream.write(json.dumps(row, allow_nan=False) + "\n")
                    stream.flush()
                    trials += 1
            print(args.name, seed, trials, flush=True)
    assert hashes() == frozen, "source changed"
    (RESULTS / f"{args.name}.metadata.json").write_text(
        json.dumps(
            dict(
                source_hashes=frozen,
                seeds=list(seeds),
                steps=args.steps,
                profiles=args.profiles,
                scenarios=args.scenarios,
                trials=trials,
                elapsed_seconds=time.perf_counter() - started,
                python=platform.python_version(),
                platform=platform.platform(),
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
