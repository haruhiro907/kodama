"""独立最終の前に、事前規則だけで開発候補とソースを固定する。"""

import hashlib
import json

from benchmark import RESULTS, ROOT, hashes
from life import CRISIS, NORMAL, PROFILES
from result_io import read_rows


def average(rows, profile, metric, scenarios):
    values = [
        row[metric] for row in rows if row["profile"] == profile and row["scenario"] in scenarios
    ]
    return sum(values) / len(values)


def main():
    target = RESULTS / "selection.json"
    assert not target.exists()
    rows = read_rows(RESULTS / "dev-main.jsonl")
    long = read_rows(RESULTS / "dev-long.jsonl")
    assert len(rows) == 1500 and len(long) == 50
    assert {row["seed"] for row in rows} == set(range(9000, 9020))
    assert {row["seed"] for row in long} == set(range(9700, 9710))
    groups = dict(
        normal=NORMAL,
        crisis=CRISIS,
        partial=["partial"],
        all15=NORMAL + CRISIS + ("partial", "short_life"),
    )
    metrics = {}
    eligible = []
    for profile in ["v03", "E", "G", "GL"]:
        report = {
            name: {
                metric: average(rows, profile, metric, scenarios)
                for metric in ["mean_drive", "safe_rate"]
            }
            for name, scenarios in groups.items()
        }
        report["long_interruptions"] = average(long, profile, "interruptions", ["partial"])
        report["life14_drive"] = average(
            rows, profile, "mean_drive", NORMAL + CRISIS + ("partial",)
        )
        metrics[profile] = report
        report["eligible"] = all(
            report[group]["mean_drive"] <= metrics["v03"][group]["mean_drive"] * 1.02
            and report[group]["safe_rate"] >= metrics["v03"][group]["safe_rate"] - 0.005
            for group in groups
        )
        if report["eligible"]:
            eligible.append(profile)
    best_interruptions = min(metrics[profile]["long_interruptions"] for profile in eligible)
    tied = [
        profile
        for profile in eligible
        if metrics[profile]["long_interruptions"] <= best_interruptions * 1.02
    ]
    best_drive = min(metrics[profile]["life14_drive"] for profile in tied)
    tied = [profile for profile in tied if metrics[profile]["life14_drive"] <= best_drive * 1.01]
    winner = min(
        tied,
        key=lambda profile: (sum(value is True for value in PROFILES[profile].values()), profile),
    )
    scripts = {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((ROOT / "experiments/v04").glob("*.py"))
        if path.name != "analyze.py"
    }
    data = dict(
        selected_profile=winner,
        configuration=PROFILES[winner],
        source_hashes=hashes(),
        script_hashes=scripts,
        development_metrics=metrics,
        main_seeds=list(range(9000, 9020)),
        long_seeds=list(range(9700, 9710)),
        rule="docs/EVALUATION_PLAN_v04.md; eligibility and tie rules fixed before final; v03 also executive ablation; no holdout opened",
    )
    target.write_text(json.dumps(data, indent=2) + "\n")
    print(json.dumps(dict(winner=winner, metrics=metrics), indent=2))


if __name__ == "__main__":
    main()
