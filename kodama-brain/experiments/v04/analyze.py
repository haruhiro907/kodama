"""固定済み生結果をseed単位で集計し、ペア区間と負結果を保存する。"""

import json
from collections import defaultdict
from statistics import mean, stdev

from benchmark import RESULTS
from life import CRISIS, NORMAL
from result_io import archive, read_json, read_rows


def stats(values):
    return dict(n=len(values), mean=mean(values), sd=stdev(values) if len(values) > 1 else 0)


def by_seed(rows, metric):
    groups = defaultdict(list)
    for row in rows:
        groups[row["seed"]].append(float(row[metric]))
    return {seed: mean(values) for seed, values in groups.items()}


def paired(first, second):
    assert first.keys() == second.keys()
    values = [first[seed] - second[seed] for seed in first]
    result = stats(values)
    half = (2.093 if len(values) == 20 else 2.262) * result["sd"] / len(values) ** 0.5
    return result | dict(
        ci95=[result["mean"] - half, result["mean"] + half], direction="first minus second"
    )


def life(name):
    rows = read_rows(RESULTS / f"{name}.jsonl")
    profiles = sorted({row["profile"] for row in rows})
    scenarios = {row["scenario"] for row in rows}
    groups = dict(all=sorted(scenarios))
    if len(scenarios) == 15:
        groups |= dict(
            normal=NORMAL, crisis=CRISIS, partial=["partial"], life14=NORMAL + CRISIS + ("partial",)
        )
    groups |= {scenario: [scenario] for scenario in sorted(scenarios)}
    report = {}
    for group, names in groups.items():
        table = {}
        for profile in profiles:
            subset = [row for row in rows if row["profile"] == profile and row["scenario"] in names]
            data = {
                metric: stats(list(by_seed(subset, metric).values()))
                for metric in [
                    "mean_drive",
                    "safe_rate",
                    "switch_rate",
                    "interruptions",
                    "belief_brier",
                    "action_segments",
                    "completed_segments",
                ]
            }
            for key in [
                "goals_started",
                "goals_success",
                "goals_failed",
                "goals_pending",
                "essential_correct",
                "essential_total",
            ]:
                data[key] = sum(row[key] for row in subset)
            data["goal_success_of_started"] = data["goals_success"] / max(1, data["goals_started"])
            data["goal_success_of_resolved"] = data["goals_success"] / max(
                1, data["goals_success"] + data["goals_failed"]
            )
            data["goal_actions_success_only"] = mean(
                [value for row in subset for value in row["goal_steps"]] or [0]
            )
            data["unrecovered"] = sum(row["recovery_ticks"] is None for row in subset)
            data["recovery_denominator"] = len(subset)
            data["recovery_capped"] = mean(
                row["recovery_ticks"] if row["recovery_ticks"] is not None else row["steps"] // 2
                for row in subset
            )
            data["death_count"] = sum(row["death_cause"] is not None for row in subset)
            table[profile] = data
        for baseline in ["v02", "v03"]:
            if "selected" in profiles and baseline in profiles:
                a = [
                    row for row in rows if row["profile"] == "selected" and row["scenario"] in names
                ]
                b = [row for row in rows if row["profile"] == baseline and row["scenario"] in names]
                table[f"selected_minus_{baseline}"] = {
                    metric: paired(by_seed(a, metric), by_seed(b, metric))
                    for metric in ["mean_drive", "safe_rate", "interruptions"]
                }
        report[group] = table
    return dict(trials=len(rows), groups=report)


def instruction(name):
    rows = read_json(RESULTS / f"{name}.json")["rows"]
    groups = defaultdict(list)
    for row in rows:
        groups[
            (row["profile"], row["noise"], row["experiences"], row["category"], row["trust"])
        ].append(row)
    report = []
    for key, subset in sorted(groups.items()):
        eligible = [row for row in subset if row["eligible"]]
        report.append(
            dict(
                profile=key[0],
                noise=key[1],
                experiences=key[2],
                category=key[3],
                trust=key[4],
                count=len(subset),
                feasible=sum(row["feasible"] for row in subset),
                eligible=len(eligible),
                inference=mean(row["inferred_correct"] for row in subset),
                first_choice=mean(row["selected_correct"] for row in subset),
                achieved=mean(row["achieved"] for row in subset),
                eligible_achieved=mean(row["achieved"] for row in eligible) if eligible else None,
                accepted_wrong=sum(row["accepted_wrong"] for row in subset),
                execution_counts={
                    label: sum(row["first_execution"] == label for row in subset)
                    for label in ["", "ACCEPTED", "DEFERRED", "DECLINED", "BLOCKED"]
                },
                actions=mean(row["actions"] for row in subset),
            )
        )
    return report


def goals():
    rows = read_json(RESULTS / "goals-final.json")["rows"]
    report = []
    for profile in sorted({row["profile"] for row in rows}):
        for n in sorted({row["experiences"] for row in rows}):
            subset = [row for row in rows if row["profile"] == profile and row["experiences"] == n]
            report.append(
                dict(
                    profile=profile,
                    experiences=n,
                    count=len(subset),
                    success=mean(row["success"] for row in subset),
                    actions=stats(list(by_seed(subset, "actions").values())),
                )
            )
    return report


def changes():
    rows = read_json(RESULTS / "change-final.json")["rows"]
    report = []
    for scenario in sorted({row["scenario"] for row in rows}):
        for profile in sorted({row["profile"] for row in rows}):
            subset = [
                row for row in rows if row["profile"] == profile and row["scenario"] == scenario
            ]
            recovery = [value for row in subset for value in row["recovery"]]
            delays = [value for row in subset for value in row["first_detection_delay"]]
            report.append(
                dict(
                    scenario=scenario,
                    profile=profile,
                    mse=stats([row["mse"] for row in subset]),
                    recovery_count=len(recovery),
                    unrecovered=sum(value is None for value in recovery),
                    capped_recovery=mean(
                        [value if value is not None else 200 for value in recovery]
                    )
                    if recovery
                    else None,
                    false_alarms=sum(
                        len(row["detections"]) if scenario == "stationary" else row["false_alarms"]
                        for row in subset
                    ),
                    detections=sum(len(row["detections"]) for row in subset),
                    detection_count=len(delays),
                    undetected=sum(value is None for value in delays),
                    delay_detected_only=mean([value for value in delays if value is not None])
                    if any(value is not None for value in delays)
                    else None,
                )
            )
    return report


def main():
    summary = dict(selection=read_json(RESULTS / "selection.json")["selected_profile"])
    summary["life"] = {
        name: life(name)
        for name in [
            "dev-main",
            "dev-long",
            "dev-modules",
            "dev-extension",
            "final-main",
            "final-long",
            "final-extension",
            "final-oracle",
        ]
    }
    summary["instructions"] = {
        name: instruction(name)
        for name in ["instructions-joint-final", "instructions-shared-final"]
    }
    summary["goals"] = goals()
    summary["change"] = changes()
    summary["memory"] = read_json(RESULTS / "memory-final.json")
    individual = read_json(RESULTS / "individuality-final.json")["rows"]
    summary["individuality"] = {
        condition: {
            metric: stats([row[metric] for row in individual if row["condition"] == condition])
            for metric in [
                "common_first16_difference",
                "common_last64_difference",
                "learned_norm_difference",
            ]
        }
        for condition in sorted({row["condition"] for row in individual})
    }
    summary["performance"] = {
        name: {
            key: value
            for key, value in read_json(RESULTS / f"performance-{name}.json").items()
            if key not in ["latencies_us", "source_hashes"]
        }
        for name in [
            "v02",
            "v03",
            "E",
            "G",
            "GL",
            "I",
            "C",
            "L",
            "M",
            "P",
            "M-fifo",
            "selected",
            "stress",
        ]
    }
    # 記憶の生試行・語彙統計は別gzipに保存済み。集計を小さく保つ。
    memory = summary["memory"]
    memory.pop("source_hashes", None)
    if "rows" in memory:
        rows = memory.pop("rows")
        for row in rows:
            row["online_accuracy"] = row["accuracy"]
            row["heldout_accuracy"] = row["heldout_correct"] / row["heldout_total"]
        memory["aggregate"] = {
            strategy: {
                metric: stats([row[metric] for row in rows if row["strategy"] == strategy])
                for metric in ["online_accuracy", "heldout_accuracy"]
            }
            for strategy in sorted({row["strategy"] for row in rows})
        }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    plot(summary)
    archive(RESULTS)
    print("saved summary, figures and verified lossless gzip")


def plot(summary):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    table = summary["life"]["final-main"]["groups"]
    profiles = ["v02", "v03", "selected"]
    for i, profile in enumerate(profiles):
        xs = [x + (i - 1) * 0.24 for x in range(3)]
        values = [table[group][profile]["mean_drive"] for group in ["normal", "crisis", "partial"]]
        axes[0].bar(
            xs,
            [v["mean"] for v in values],
            width=0.24,
            yerr=[v["sd"] for v in values],
            label=profile,
        )
    axes[0].set_xticks(range(3), ["Normal", "Crisis", "Partial"])
    axes[0].set_ylabel("Drive (lower is better), seed SD")
    axes[0].legend()
    long = summary["life"]["final-long"]["groups"]["all"]
    axes[1].bar(
        profiles,
        [long[p]["interruptions"]["mean"] for p in profiles],
        yerr=[long[p]["interruptions"]["sd"] for p in profiles],
    )
    axes[1].set_ylabel("Non-emergency interruptions / 10k ticks")
    for profile in ["v03", "E", "G", "GL"]:
        rows = [r for r in summary["goals"] if r["profile"] == profile]
        axes[2].plot(
            [r["experiences"] + 1 for r in rows],
            [r["actions"]["mean"] for r in rows],
            marker="o",
            label=profile,
        )
    axes[2].set_xscale("log")
    axes[2].set_xlabel("Experienced episodes + 1")
    axes[2].set_ylabel("Actions to physical goal (24 cap)")
    axes[2].legend()
    fig.tight_layout()
    fig.savefig(RESULTS / "comparison.png", dpi=170)
    plt.close(fig)
    # 全機構の学習曲線は生結果とこの追加図で示す。
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    data = summary["instructions"]["instructions-shared-final"]
    for profile in ["v03-context", "I"]:
        rows = [
            r
            for r in data
            if r["profile"] == profile
            and r["category"] == "known"
            and r["noise"] == 0
            and r["trust"] == 0.9
        ]
        axes[0].plot(
            [r["experiences"] + 1 for r in rows],
            [r["inference"] for r in rows],
            marker="o",
            label=profile + " inference",
        )
        axes[0].plot(
            [r["experiences"] + 1 for r in rows],
            [r["first_choice"] for r in rows],
            linestyle="--",
            label=profile + " first choice",
        )
    axes[0].set_xscale("log")
    axes[0].set_ylim(0, 1.05)
    axes[0].set_xlabel("Experienced actions + 1")
    axes[0].legend(fontsize=7)
    for strategy in ["fifo", "importance", "diversity", "sleep"]:
        rows = read_json(RESULTS / "memory-final.json")["rows"]
        subset = [r for r in rows if r["strategy"] == strategy]
        checkpoints = sorted({point["experiences"] for row in subset for point in row["curve"]})
        axes[1].plot(
            checkpoints,
            [
                mean(
                    point["accuracy"]
                    for row in subset
                    for point in row["curve"]
                    if point["experiences"] == n
                )
                for n in checkpoints
            ],
            label=strategy,
        )
    axes[1].set_xscale("log")
    axes[1].set_ylim(0, 1.05)
    axes[1].set_xlabel("Experienced events (capacity 16)")
    axes[1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(RESULTS / "learning-curves.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
