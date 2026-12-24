"""最終集計を再計算せず、共有用PNG/SVGへ描画する。"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1] / "results/v03"


def main():
    data = json.loads((ROOT / "summary.json").read_text())
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), layout="constrained")
    colors = ["#708090", "#128f76"]
    profiles = ["v02", "selected"]
    labels = ["v0.2 baseline", "v0.3 frozen candidate"]
    ax = axes[0, 0]
    for offset, profile, color, label in zip([-0.18, 0.18], profiles, colors, labels, strict=True):
        groups = ["normal", "crisis", "partial"]
        ax.bar(
            [i + offset for i in range(3)],
            [data["life"][profile][g]["drive"] for g in groups],
            width=0.36,
            color=color,
            label=label,
            yerr=[data["life"][profile][g]["drive_seed_sd"] for g in groups],
            capsize=3,
        )
    ax.set(
        xticks=range(3),
        xticklabels=["Normal (7)", "Crisis (6)", "Partial (1)"],
        ylabel="Drive (lower is better)",
        title="Held-out life: mean +/- seed SD",
    )
    ax.legend(fontsize=8)
    ax = axes[0, 1]
    for profile, color, label in zip(profiles, colors, labels, strict=True):
        rows = [
            r
            for r in data["goals"]
            if r["profile"] == ("goal" if profile == "selected" else "v02")
            and r["variant"] == "trained"
        ]
        ax.plot(
            [r["training_episodes"] for r in rows],
            [r["actions"] for r in rows],
            "o-",
            label=label if profile == "v02" else "Goal module only",
            color=color,
        )
    rows = [r for r in data["goals"] if r["variant"] == "plan-values-cleared"]
    ax.plot(
        [r["training_episodes"] for r in rows],
        [r["actions"] for r in rows],
        "s--",
        color="#bf8231",
        label="Goal values cleared",
    )
    ax.set(
        xlabel="Training episodes",
        ylabel="Actions (failures capped at 24)",
        title="Controlled goals: experience can hurt",
    )
    ax.legend(fontsize=8)
    ax = axes[1, 0]
    for profile, color in zip(["v02", "context"], colors, strict=True):
        rows = [
            r
            for r in data["grounding"]
            if r["profile"] == profile and r["noise"] == 0 and r["category"] == "known"
        ]
        ax.plot(
            [r["experiences"] for r in rows],
            [r["inference_feasible"] for r in rows],
            "o-",
            color=color,
            label=profile + " inference",
        )
        ax.plot(
            [r["experiences"] for r in rows],
            [r["selected_all"] for r in rows],
            "s--",
            color=color,
            label=profile + " action choice",
        )
    ax.set(
        xlabel="Training episodes",
        ylabel="Rate",
        ylim=(0, 1),
        title="Grounding: inference vs actual action",
    )
    ax.legend(fontsize=8)
    ax = axes[1, 1]
    for offset, profile, color, label in zip([-0.18, 0.18], profiles, colors, labels, strict=True):
        ax.bar(
            [offset, 1 + offset],
            [
                data["life"][profile]["living"]["interruptions"] / 140,
                data["longlife"][profile]["interruptions"] / 10,
            ],
            width=0.36,
            color=color,
            label=label,
        )
    ax.set(
        xticks=[0, 1],
        xticklabels=["300-tick, 14 environments", "10000-tick, partial only"],
        ylabel="Interruptions per trial",
        title="Interruptions increased (different workloads)",
    )
    fig.suptitle(
        "KODAMA v0.3 - frozen holdout results\nSynthetic tasks; no claim of general semantic understanding",
        fontsize=14,
    )
    fig.savefig(ROOT / "evaluation-v03.png", dpi=180)
    fig.savefig(ROOT / "evaluation-v03.svg")
    svg = ROOT / "evaluation-v03.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")


if __name__ == "__main__":
    main()
