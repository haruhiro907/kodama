"""独立最終の前に選定条件・ソース・評価器を固定する。"""

import hashlib
import json
import statistics

from common import BASE, PROFILES, RESULTS, ROOT, hashes

from kodama import CreatureConfig


def main():
    assert not (RESULTS / "selection.json").exists()
    goals = json.loads((RESULTS / "dev2-goals.json").read_text())["rows"]
    novel = json.loads((RESULTS / "dev2-novel.json").read_text())["rows"]
    life = json.loads((RESULTS / "dev-life.json").read_text())["rows"]

    def average(rows, profile, metric, experiences=None):
        return statistics.mean(
            r[metric]
            for r in rows
            if r["profile"] == profile and (experiences is None or r["experiences"] == experiences)
        )

    eligible = []
    metrics = {}
    for profile in ["bounded", "shrink", "uncertainty", "context"]:
        newborn = average(goals, profile, "actions", 0)
        trained = average(goals, profile, "actions", 256)
        drive = average(life, profile, "mean_drive")
        safe = average(life, profile, "safe_rate")
        success = average(novel, profile, "success", 256)
        valid = (
            trained <= newborn
            and success >= average(novel, "fixed_utility", "success", 256)
            and drive <= average(life, "E", "mean_drive") * 1.02
            and safe >= average(life, "E", "safe_rate") - 0.005
        )
        metrics[profile] = dict(
            newborn_actions=newborn,
            trained_actions=trained,
            drive=drive,
            safe_rate=safe,
            novel_success=success,
            eligible=valid,
        )
        if valid:
            eligible.append(profile)
    complexity = {"bounded": 0, "shrink": 1, "uncertainty": 2, "context": 3}
    winner = (
        min(
            eligible,
            key=lambda p: (
                -metrics[p]["novel_success"],
                metrics[p]["trained_actions"],
                complexity[p],
            ),
        )
        if eligible
        else "E"
    )
    scripts = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((ROOT / "experiments/v05").glob("*.py"))
        if p.name not in ["select_candidate.py", "analyze.py", "real_world_summary.py"]
    }
    # 呼び出す旧評価器も固定する。旧データとseedを再利用するものではない。
    for p in sorted((ROOT / "experiments/v04").glob("*.py")):
        scripts[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    for p in [ROOT / "experiments/simulator.py", ROOT / "experiments/v03/grounding.py"]:
        scripts[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    data = dict(
        selected_profile=winner,
        configuration=PROFILES[winner],
        source_hashes=hashes(),
        script_hashes=scripts,
        development_metrics=metrics,
        rule="docs/EVALUATION_PLAN_v05.md; endpoint256 eligibility; novel success, goal actions, simplicity; no final opened",
        limitations="Early learning can deteriorate even for endpoint-eligible candidates. Selection is not an all-lifetime guarantee.",
    )
    with (RESULTS / "selection.json").open("x") as stream:
        json.dump(data, stream, indent=2)
    with (ROOT / "experiments/configs/recommended-v05.json").open("x") as stream:
        json.dump(
            CreatureConfig.seeded(
                1, purpose="research", **(BASE | data["configuration"])
            ).model_dump(mode="json"),
            stream,
            indent=2,
        )
    print(json.dumps(dict(winner=winner, metrics=metrics), indent=2))


if __name__ == "__main__":
    main()
