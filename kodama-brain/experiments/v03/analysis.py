"""保存済み最終結果のみから集計する。再学習・再選定は行わない。"""

import collections
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results/v03"


def average(values):
    values = list(values)
    return statistics.mean(values) if values else None


def aggregate(rows):
    groups = collections.defaultdict(list)
    for row in rows:
        groups[row["seed"]].append(row["mean_drive"])
    recovered = [row["recovery_ticks"] for row in rows if row["recovery_ticks"] is not None]
    goal_steps = [step for row in rows for step in row["goal_steps"]]
    return dict(
        trials=len(rows),
        drive=average(row["mean_drive"] for row in rows),
        drive_seed_sd=statistics.stdev(average(group) for group in groups.values()),
        safe=average(row["safe_rate"] for row in rows),
        interruptions=sum(row["interruptions"] for row in rows),
        switch_rate=average(row["switch_rate"] for row in rows),
        goals_started=sum(row["goals_started"] for row in rows),
        goals_success=sum(row["goals_success"] for row in rows),
        goals_failed=sum(row["goals_failed"] for row in rows),
        goals_pending=sum(row["goals_pending"] for row in rows),
        goal_steps_success=average(goal_steps),
        essential_correct=sum(row["essential_correct"] for row in rows),
        essential_total=sum(row["essential_total"] for row in rows),
        brier=average(row["belief_brier"] for row in rows),
        nominal_mse=average(row["nominal_mse"] for row in rows),
        learned_mse=average(row["learned_mse"] for row in rows),
        recovered=len(recovered),
        recovery_mean_recovered=average(recovered),
        unrecovered=len(rows) - len(recovered),
        deaths=dict(collections.Counter(row["death_cause"] for row in rows if row["death_cause"])),
    )


def main():
    rows = [json.loads(line) for line in (ROOT / "final.jsonl").read_text().splitlines()]
    assert len(rows) == 1050
    selection = json.loads((ROOT / "selection.json").read_text())
    for filename in [
        "final.metadata.json",
        "longlife.metadata.json",
        "auxiliary-final.metadata.json",
    ]:
        assert (
            json.loads((ROOT / filename).read_text())["source_hashes"] == selection["source_hashes"]
        )
    normal = {"abundant", "scarce", "moving_food", "caring", "quiet", "novel_text", "anomaly"}
    crisis = {
        "extreme_scarcity",
        "sleep_disruption",
        "sudden_move",
        "simultaneous",
        "failures",
        "misinformation",
    }
    predicates = dict(
        all=lambda s: True,
        living=lambda s: s != "short_life",
        normal=lambda s: s in normal,
        crisis=lambda s: s in crisis,
        partial=lambda s: s == "partial",
        short_life=lambda s: s == "short_life",
        noisy=lambda s: s in ["misinformation", "partial"],
    )
    summary = dict(life={})
    for profile in dict.fromkeys(row["profile"] for row in rows):
        summary["life"][profile] = {
            group: aggregate(
                [row for row in rows if row["profile"] == profile and predicate(row["scenario"])]
            )
            for group, predicate in predicates.items()
        }
    long = [json.loads(line) for line in (ROOT / "longlife.jsonl").read_text().splitlines()]
    summary["longlife"] = {
        profile: aggregate([row for row in long if row["profile"] == profile])
        for profile in ["v02", "selected"]
    }
    ground = json.loads((ROOT / "grounding-final.json").read_text())["rows"]
    grouped = collections.defaultdict(list)
    for row in ground:
        grouped[(row["profile"], row["error_rate"], row["experiences"], row["category"])].append(
            row
        )
    summary["grounding"] = []
    for (profile, noise, experiences, category), group in grouped.items():
        feasible = [row for row in group if row["feasible"]]
        summary["grounding"].append(
            dict(
                profile=profile,
                noise=noise,
                experiences=experiences,
                category=category,
                total=len(group),
                feasible=len(feasible),
                inference_feasible=average(row["inferred_correct"] for row in feasible),
                selected_all=average(row["selected_correct"] for row in group),
                selected_feasible=average(row["selected_correct"] for row in feasible),
                confidence=average(row["confidence"] for row in group),
            )
        )
    continual = json.loads((ROOT / "continual-final.json").read_text())["rows"]
    summary["continual"] = {}
    for name in dict.fromkeys(row["learner"] for row in continual):
        group = [row for row in continual if row["learner"] == name]
        recovery = [
            [
                row["recovery_ticks"][index]
                for row in group
                if row["recovery_ticks"][index] is not None
            ]
            for index in range(2)
        ]
        summary["continual"][name] = dict(
            regret=average(row["regret"] for row in group),
            recovered=[len(values) for values in recovery],
            recovery=[average(values) for values in recovery],
            old_retention=average(row["old_retention_after_shift"] for row in group),
        )
    mechanisms = json.loads((ROOT / "mechanisms-final.json").read_text())
    summary["belief"] = {}
    for rate in [0.02, 0.15]:
        group = [row for row in mechanisms["belief"] if row["change_probability"] == rate]
        recovery = [value for row in group for value in row["recovery_ticks"]]
        summary["belief"][rate] = dict(
            {
                key: average(row[key] for row in group)
                for key in ["brier_filter", "brier_reactive", "error_filter", "error_reactive"]
            },
            changes=len(recovery),
            recovered=sum(value is not None for value in recovery),
            recovery=average(value for value in recovery if value is not None),
        )
    summary["concepts"] = dict(
        correct=sum(row["correct"] for row in mechanisms["concepts"]),
        total=sum(row["heldout"] for row in mechanisms["concepts"]),
        clusters=[row["clusters"] for row in mechanisms["concepts"]],
    )
    summary["vocabulary"] = dict(
        retention=average(row["retention"] for row in mechanisms["vocabulary"]),
        initial_terms=[row["initial_terms"] for row in mechanisms["vocabulary"]],
        final_terms=[row["final_terms"] for row in mechanisms["vocabulary"]],
    )
    goals = json.loads((ROOT / "goals-final.json").read_text())["rows"]
    grouped = collections.defaultdict(list)
    for row in goals:
        grouped[(row["profile"], row["variant"], row["training_episodes"])].append(row)
    summary["goals"] = [
        dict(
            profile=key[0],
            variant=key[1],
            training_episodes=key[2],
            total=len(group),
            success=sum(row["success"] for row in group),
            actions=average(row["actions"] for row in group),
            actions_success=average(row["actions"] for row in group if row["success"]),
        )
        for key, group in grouped.items()
    ]
    crisis_rows = json.loads((ROOT / "crisis-final.json").read_text())["rows"]
    summary["cold_crisis"] = {
        profile: {
            condition: dict(
                correct=sum(
                    row["correct"]
                    for row in crisis_rows
                    if row["profile"] == profile and row["condition"] == condition
                ),
                total=sum(
                    row["profile"] == profile and row["condition"] == condition
                    for row in crisis_rows
                ),
            )
            for condition in ["food", "fatigue", "both", "false_absence"]
        }
        for profile in ["v02", "selected"]
    }
    for row in rows + long:
        audit = row["initial_audit"]
        assert all(
            audit[key] == 0
            for key in [
                "vocabulary",
                "experience_memories",
                "action_learning_observations",
                "world_learning_observations",
                "grounding_entries",
                "concepts",
                "plan_entries",
                "replay_records",
            ]
        )
    summary["zero_initial_knowledge_trials"] = len(rows) + len(long)
    summary["performance"] = [
        {
            key: value
            for key, value in json.loads(path.read_text()).items()
            if key not in ["latencies_us", "source_hashes"]
        }
        for path in sorted(ROOT.glob("performance-*.json"))
    ]
    individuality = ROOT / "individuality.json"
    if individuality.exists():
        indiv = json.loads(individuality.read_text())["rows"]
        summary["individuality"] = dict(
            pairs=len(indiv),
            differing_actions=sum(row["action_distribution_l1"] > 0 for row in indiv),
            mean_action_l1=average(row["action_distribution_l1"] for row in indiv),
            mean_vocabulary_jaccard=average(row["vocabulary_jaccard"] for row in indiv),
            mean_weight_l1=average(row["weight_l1"] for row in indiv),
        )
    world = json.loads((ROOT / "world-final.json").read_text())
    assert world["source_hashes"] == selection["source_hashes"]
    summary["world"] = [
        dict(
            phase=phase,
            horizon=horizon,
            model=model,
            mse=average(
                row["mse"]
                for row in world["rows"]
                if row["phase"] == phase and row["horizon"] == horizon and row["model"] == model
            ),
        )
        for phase in ["before", "changed", "readapted"]
        for horizon in [1, 3, 5]
        for model in ["nominal", "global", "context"]
    ]
    (ROOT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(
        json.dumps(
            {
                "life": summary["life"],
                "longlife": summary["longlife"],
                "continual": summary["continual"],
                "belief": summary["belief"],
                "goals": summary["goals"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
