"""調整データだけで事前基準に従い選定し、コードhashを固定する。"""

import datetime
import hashlib
import json
import statistics
from pathlib import Path

from benchmark import hashes
from life import BASE, NORMAL, PROFILES

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments/results/v03"


def main():
    target = RESULTS / "selection.json"
    assert not target.exists(), "selection already frozen"
    refined = [
        json.loads(line) for line in (RESULTS / "dev-refined.jsonl").read_text().splitlines()
    ]
    confirm = [
        json.loads(line) for line in (RESULTS / "dev-confirm.jsonl").read_text().splitlines()
    ]
    assert len(refined) == 1650 and len(confirm) == 450
    # 由来表示/品質修正後にも、意思決定の数値は共通条件で不変。
    original = {(r["profile"], r["seed"], r["scenario"]): r for r in refined}
    for row in confirm:
        if row["profile"] == "minimal":
            continue
        old = original[row["profile"], row["seed"], row["scenario"]]
        for metric in [
            "mean_drive",
            "safe_rate",
            "interruptions",
            "action_counts",
            "goals_success",
            "goals_started",
        ]:
            assert old[metric] == row[metric], metric
    profiles = {
        name: [r for r in refined if r["profile"] == name]
        for name in PROFILES
        if name not in ["minimal", "grounding"]
    }
    for name in ["v02", "integrated", "minimal"]:
        profiles[name] = [r for r in confirm if r["profile"] == name]
    baseline = profiles["v02"]
    baseline_drive = statistics.mean(r["mean_drive"] for r in baseline)
    baseline_safe = statistics.mean(r["safe_rate"] for r in baseline if r["scenario"] in NORMAL)
    scores = []
    for name, rows in profiles.items():
        if not rows:
            continue
        drive = statistics.mean(r["mean_drive"] for r in rows)
        normal_safe = statistics.mean(r["safe_rate"] for r in rows if r["scenario"] in NORMAL)
        noisy_drive = statistics.mean(
            r["mean_drive"] for r in rows if r["scenario"] in ["misinformation", "partial"]
        )
        scores.append(
            dict(
                profile=name,
                drive=drive,
                normal_safe=normal_safe,
                noisy_drive=noisy_drive,
                complexity=sum(bool(value) for value in PROFILES[name].values()),
                eligible=name != "oracle"
                and normal_safe >= baseline_safe - 0.005
                and drive <= baseline_drive * 1.02,
            )
        )
    chosen = min(
        (row for row in scores if row["eligible"]),
        key=lambda row: (round(row["noisy_drive"], 12), row["complexity"]),
    )
    result = dict(
        timestamp_utc=datetime.datetime.now(datetime.UTC).isoformat(),
        profile=chosen["profile"],
        criterion="normal safety within0.005; all15-scenario Drive<=baseline*1.02; minimize misinformation/partial Drive; simpler configuration breaks exact ties",
        configuration=PROFILES[chosen["profile"]],
        base=BASE,
        candidates=scores,
        source_hashes=hashes(),
        experiment_hashes={
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted((ROOT / "experiments/v03").glob("*.py"))
        },
        final_seeds=list(range(6000, 6010)),
        note="context grounding and concepts remain optional; minimal exactly matches integrated physiology/actions on150 dev trials; research weights never exported",
    )
    target.write_text(json.dumps(result, indent=2) + "\n")
    from kodama import CreatureConfig
    from kodama.persistence.snapshot import jsonable

    config = CreatureConfig.seeded(1, **(BASE | result["configuration"]))
    (ROOT / "experiments/configs/recommended-v03.json").write_text(
        json.dumps(jsonable(config), indent=2) + "\n"
    )
    print(json.dumps(chosen))


if __name__ == "__main__":
    main()
