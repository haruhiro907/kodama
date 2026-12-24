"""未使用seedのholdoutは選定を固定した後に一度だけ実行する。"""

import argparse
import datetime
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

try:
    import resource
except ImportError:
    resource = None
from simulator import SCENARIOS, run_trial

from kodama import CreatureConfig

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {
    "KCE-0": dict(model="kce0"),
    "KCE-5-Python": dict(model="kce5"),
    "KCE-6-adaptive": dict(model="kce6", controller="adaptive"),
    "KCE-6-minimum": dict(model="kce6", controller="minimum_duration"),
    "KCE-6-completion": dict(model="kce6", controller="completion"),
    "KCE-6-options": dict(model="kce6", controller="options"),
    "KCE-6-switch-cost": dict(model="kce6", controller="switch_cost"),
    "KCE-7-recency": dict(model="kce7", learning_retention=0.995),
    "KCE-7-LinUCB": dict(model="kce7", algorithm="lin_ucb", learning_retention=0.995),
    "KCE-8-h3": dict(model="kce8", planning_horizon=3),
    "KCE-8-h5": dict(model="kce8", planning_horizon=5),
    "KCE-10-completion": dict(
        model="kce10",
        algorithm="lin_ucb",
        learning_retention=0.995,
        controller="completion",
        language_mode="ppm",
        grounding_mode="reward",
        vocabulary_replacement=True,
        detector="online_z",
    ),
    "KCE-10-options": dict(
        model="kce10",
        algorithm="lin_ucb",
        learning_retention=0.995,
        controller="options",
        language_mode="ppm",
        grounding_mode="reward",
        vocabulary_replacement=True,
        detector="online_z",
    ),
    "KCE-9": dict(
        model="kce9", language_mode="ppm", grounding_mode="reward", vocabulary_replacement=True
    ),
}


def hashes():
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((ROOT / "src").rglob("*.py"))
    }


def verify_frozen_sources(expected):
    """評価後の型注釈だけの修正を監査記録と照合。認知機構変更は受理しない。"""
    current = hashes()
    if expected == current:
        return
    audit_path = ROOT / "experiments/results/post-evaluation-typecheck.json"
    assert audit_path.exists(), "source changed after freeze"
    audit = json.loads(audit_path.read_text())
    accepted = dict(expected)
    for change in [audit, audit["additional_serialization_fix"]]:
        assert accepted[change["file"]] == change["evaluated_sha256"]
        accepted[change["file"]] = change["released_sha256"]
    assert accepted == current, "source changed beyond documented type annotations"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--split", choices=["screen", "dev", "final"], default="screen")
    parser.add_argument("--steps", type=int, default=400)
    parser.add_argument("--profiles", nargs="*")
    parser.add_argument("--scenarios", nargs="*")
    args = parser.parse_args()
    target = ROOT / f"experiments/results/{args.name}.jsonl"
    if target.exists():
        raise SystemExit("existing result; choose another name")
    selected = args.profiles or list(PROFILES)
    if args.split == "final":
        selection = json.loads((ROOT / "experiments/results/selection-v02.json").read_text())
        verify_frozen_sources(selection["source_hashes"])
        PROFILES["KCE-10"] = selection["configuration"]
        for name, changes in {
            "KCE-10-no-controller": {"controller": "legacy"},
            "KCE-10-no-learning": {"algorithm": "fixed"},
            "KCE-10-no-world": {"use_world_model": False},
            "KCE-10-no-curiosity": {"use_curiosity": False},
            "KCE-10-no-consolidation": {"consolidate_during_sleep": False},
        }.items():
            PROFILES[name] = {**selection["configuration"], **changes}
    seeds = (
        range(200, 202)
        if args.split == "screen"
        else range(200, 210)
        if args.split == "dev"
        else range(1000, 1010)
    )
    scenarios = args.scenarios or list(SCENARIOS)
    source_hashes = hashes()
    start = time.perf_counter()
    count = 0
    with target.open("w") as output:
        for seed in seeds:
            for profile in selected:
                for scenario in scenarios:
                    config = CreatureConfig.seeded(seed, **PROFILES[profile])
                    row = run_trial(config, scenario, args.steps, args.split == "final", profile)
                    output.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + "\n")
                    output.flush()
                    count += 1
            print(f"{args.name}: seed {seed} complete ({count} trials)", flush=True)
    usage = resource.getrusage(resource.RUSAGE_SELF) if resource else None
    assert source_hashes == hashes(), "source changed during run"
    meta = dict(
        timestamp_utc=datetime.datetime.now(datetime.UTC).isoformat(),
        python=sys.version,
        platform=platform.platform(),
        source_hashes=source_hashes,
        steps=args.steps,
        seeds=list(seeds),
        scenarios=scenarios,
        profiles=selected,
        trials=count,
        wall_s=time.perf_counter() - start,
        user_s=usage.ru_utime if usage else None,
        system_s=usage.ru_stime if usage else None,
        peak_rss_bytes=(usage.ru_maxrss if sys.platform == "darwin" else usage.ru_maxrss * 1024)
        if usage
        else None,
    )
    target.with_suffix(".metadata.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
