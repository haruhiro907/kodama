"""保存済み独立評価をseed単位で集約する。最終を見て選定を変更しない。"""

import gzip
import json
import random
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS = Path(__file__).resolve().parents[2] / "experiments/results/v05"


def read(name):
    path = RESULTS / (name + ".json")
    return json.loads(
        path.read_bytes()
        if path.exists()
        else gzip.decompress(path.with_suffix(".json.gz").read_bytes())
    )


def mean(rows, metric):
    values = [r[metric] for r in rows if r[metric] is not None]
    return statistics.mean(values) if values else None


def interval(values):
    rng = random.Random(52705)
    samples = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(5000))
    return [samples[125], samples[4874]]


def aggregate(rows, profiles, metric, select=lambda r: True):
    return {p: mean([r for r in rows if r["profile"] == p and select(r)], metric) for p in profiles}


def main():
    profiles = ["E", "fixed_utility", "selected"]
    goals, novel = read("final-goals")["rows"], read("final-novel")["rows"]
    life, long = read("final-life")["rows"], read("final-long")["rows"]
    language, memory = read("final-language")["rows"], read("final-memory")["rows"]
    summary = dict(
        selection=read("selection")["selected_profile"],
        goals={},
        novel={},
        life={},
        language={},
        memory={},
    )
    for task, rows in [("goals", goals), ("novel", novel)]:
        for p in profiles:
            summary[task][p] = {
                e: {
                    m: mean([r for r in rows if r["profile"] == p and r["experiences"] == e], m)
                    for m in ["actions", "success", "actual_feedback", "recovery_episodes"]
                }
                for e in [0, 4, 16, 64, 128, 256]
            }
    seeds = sorted({r["seed"] for r in goals})
    deltas = [
        mean(
            [
                r
                for r in goals
                if r["profile"] == "selected" and r["seed"] == s and r["experiences"] == 256
            ],
            "actions",
        )
        - mean(
            [
                r
                for r in goals
                if r["profile"] == "selected" and r["seed"] == s and r["experiences"] == 0
            ],
            "actions",
        )
        for s in seeds
    ]
    summary["own_learning_actions_delta"] = dict(
        mean=statistics.mean(deltas), ci95=interval(deltas), seeds=len(seeds)
    )
    for p in ["v02", "v03", "E", "selected"]:
        subset = [r for r in life if r["profile"] == p and r["scenario"] != "short_life"]
        summary["life"][p] = {
            m: mean(subset, m)
            for m in ["mean_drive", "safe_rate", "interruptions", "learned_mse", "nominal_mse"]
        }
        summary["life"][p]["long_interruptions"] = mean(
            [r for r in long if r["profile"] == p], "interruptions"
        )
        summary["life"][p]["goal_success_rate"] = sum(r["goals_success"] for r in subset) / max(
            1, sum(r["goals_success"] + r["goals_failed"] for r in subset)
        )
    diff = [
        mean(
            [
                r
                for r in life
                if r["seed"] == s and r["profile"] == "selected" and r["scenario"] != "short_life"
            ],
            "mean_drive",
        )
        - mean(
            [
                r
                for r in life
                if r["seed"] == s and r["profile"] == "E" and r["scenario"] != "short_life"
            ],
            "mean_drive",
        )
        for s in sorted({r["seed"] for r in life})
    ]
    summary["life_drive_delta"] = dict(mean=statistics.mean(diff), ci95=interval(diff))
    for p in ["v03-context", "I", "separated"]:
        summary["language"][p] = {}
        for design in ["joint", "shared"]:
            summary["language"][p][design] = {}
            for noise in [0, 0.2]:
                values = [
                    r
                    for r in language
                    if r["profile"] == p
                    and r["design"] == design
                    and r["noise"] == noise
                    and r["experiences"] == 256
                ]
                report = {}
                for category in ["known", "similar", "unknown", "ambiguous", "conflict", "no-cue"]:
                    group = [r for r in values if r["category"] == category]
                    report[category] = dict(
                        understanding=mean([r for r in group if r["feasible"]], "inferred_correct"),
                        selection=mean(group, "selected_correct"),
                        wrong_acceptance=mean(group, "accepted_wrong"),
                        n=len(group),
                    )
                summary["language"][p][design][noise] = report
    for strategy in dict.fromkeys(r["strategy"] for r in memory):
        group = [r for r in memory if r["strategy"] == strategy]
        summary["memory"][strategy] = {
            m: mean(group, m) for m in ["accuracy", "post_change_accuracy", "recovery"]
        }
    summary["zero_initial_audits"] = dict(
        trials=len(life) + len(long),
        passed=all(
            r["initial_audit"]["vocabulary"] == 0
            and r["initial_audit"]["experience_memories"] == 0
            and r["initial_audit"]["action_learning_observations"] == 0
            for r in life + long
        ),
    )
    for p in ["v02", "v03", "E", "selected"]:
        summary.setdefault("performance", {})[p] = read("performance-" + p)["rows"][0]
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), layout="constrained")
    for ax, task, rows in zip(
        axes,
        ["Goals: lower is better", "Unfamiliar effects: lower is better"],
        [goals, novel],
        strict=True,
    ):
        for p, color in zip(profiles, ["#b99b61", "#88938a", "#33694e"], strict=True):
            points = [0, 4, 16, 64, 128, 256]
            ax.plot(
                points,
                [
                    mean(
                        [r for r in rows if r["profile"] == p and r["experiences"] == e], "actions"
                    )
                    for e in points
                ],
                marker="o",
                label=p,
                color=color,
            )
        ax.set_xscale("symlog", linthresh=4)
        ax.set_xlabel("Pretraining episodes (online feedback continues during queries)")
        ax.set_ylabel("Actions per goal, failures capped at 24")
        ax.set_title(task)
        ax.grid(alpha=0.2)
        ax.legend()
    axes[1].axvline(128, ls="--", color="#777777", alpha=0.5)
    fig.savefig(RESULTS / "learning-curves.png", dpi=180)
    print(
        json.dumps(
            {
                k: summary[k]
                for k in [
                    "own_learning_actions_delta",
                    "life",
                    "life_drive_delta",
                    "zero_initial_audits",
                ]
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
