"""既に観測済みのv0.1最終系列は移行回帰用だけに使用する。"""

import json
from pathlib import Path

from simulator import NORMAL, run_trial

from kodama import CreatureConfig

ROOT = Path(__file__).resolve().parents[1]


def main():
    legacy = [
        json.loads(line)
        for line in (ROOT / "legacy/rust/experiments/results/final.jsonl").read_text().splitlines()
    ]
    references = {
        (row["seed"], row["scenario"]): row
        for row in legacy
        if row["model"] == "Kce5/Bandit" and row["drive"] == "Quadratic"
    }
    rows = []
    for seed in range(100, 110):
        for scenario in NORMAL:
            current = run_trial(CreatureConfig.seeded(seed), scenario, 400, True, "KCE-5-Python")
            reference = references[seed, scenario]
            differences = {
                metric: abs(current[metric] - reference[metric])
                for metric in [
                    "mean_drive",
                    "safe_rate",
                    "switch_rate",
                    "nominal_mse",
                    "learned_mse",
                ]
            }
            assert all(value < 1e-10 for value in differences.values()), (
                seed,
                scenario,
                differences,
            )
            rows.append(dict(seed=seed, scenario=scenario, differences=differences))
    (ROOT / "experiments/results/migration-regression.json").write_text(
        json.dumps(
            {
                "rows": rows,
                "note": "old observed holdout used exclusively for compatibility regression; not new model selection",
            },
            indent=2,
        )
        + "\n"
    )
    print("Migration regression PASS:", len(rows), "paired full-life trials")


if __name__ == "__main__":
    main()
