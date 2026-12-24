"""保存済みの全試行をseed単位で集計し、再選定せず報告する。"""

import collections
import csv
import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from simulator import CRISIS, NORMAL

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments/results"


def aggregate(rows):
    seeds = sorted({r["seed"] for r in rows})
    result = {"trials": len(rows), "seeds": seeds}
    for metric in [
        "mean_drive",
        "safe_rate",
        "switch_rate",
        "unnecessary_interruptions",
        "survived",
        "nominal_mse",
        "learned_mse",
    ]:
        values = [statistics.mean(r[metric] for r in rows if r["seed"] == seed) for seed in seeds]
        result[metric] = {
            "mean": statistics.mean(values),
            "seed_sd": statistics.stdev(values) if len(values) > 1 else 0,
        }
    for metric in [
        "essential_total",
        "essential_correct",
        "observable_total",
        "observable_correct",
        "unnecessary_interruptions",
    ]:
        result[metric + "_sum"] = sum(r[metric] for r in rows)
    result["essential_accuracy"] = (
        result["essential_correct_sum"] / result["essential_total_sum"]
        if result["essential_total_sum"]
        else None
    )
    result["observable_accuracy"] = (
        result["observable_correct_sum"] / result["observable_total_sum"]
        if result["observable_total_sum"]
        else None
    )
    result["deaths"] = dict(collections.Counter(r["death_cause"] for r in rows if r["death_cause"]))
    return result


def main():
    meta = json.loads((RESULTS / "final-v02.metadata.json").read_text())
    rows = [json.loads(line) for line in (RESULTS / "final-v02.jsonl").read_text().splitlines()]
    assert len(rows) == 1540 and meta["trials"] == 1540
    groups = {
        "all": None,
        "normal": NORMAL,
        "crisis": CRISIS,
        "short_life": ["short_life"],
        "non_lifespan": NORMAL + CRISIS,
    }
    summary = {}
    for name, scenarios in groups.items():
        summary[name] = {}
        for profile in dict.fromkeys(r["profile"] for r in rows):
            selected = [
                r
                for r in rows
                if r["profile"] == profile and (scenarios is None or r["scenario"] in scenarios)
            ]
            summary[name][profile] = aggregate(selected)
    base = summary["non_lifespan"]["KCE-5-Python"]
    candidate = summary["non_lifespan"]["KCE-10"]
    summary["comparison"] = {
        "drive_relative_change": candidate["mean_drive"]["mean"] / base["mean_drive"]["mean"] - 1,
        "interruptions_relative_reduction": 1
        - candidate["unnecessary_interruptions_sum"] / base["unnecessary_interruptions_sum"],
    }
    long_rows = [
        json.loads(line) for line in (RESULTS / "long-life-v02.jsonl").read_text().splitlines()
    ]
    summary["long_life"] = {
        p: aggregate([r for r in long_rows if r["profile"] == p])
        for p in ["KCE-5-Python", "KCE-10-completion"]
    }
    (RESULTS / "summary-v02.json").write_text(json.dumps(summary, indent=2) + "\n")
    with (RESULTS / "summary-v02.csv").open("w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "group",
                "profile",
                "trials",
                "drive_mean",
                "drive_seed_sd",
                "safe_rate",
                "interruptions",
                "essential_correct",
                "essential_total",
                "switch_rate",
            ]
        )
        for group in groups:
            for profile, result in summary[group].items():
                writer.writerow(
                    [
                        group,
                        profile,
                        result["trials"],
                        result["mean_drive"]["mean"],
                        result["mean_drive"]["seed_sd"],
                        result["safe_rate"]["mean"],
                        result["unnecessary_interruptions_sum"],
                        result["essential_correct_sum"],
                        result["essential_total_sum"],
                        result["switch_rate"]["mean"],
                    ]
                )
    figure, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    profiles = ["KCE-0", "KCE-5-Python", "KCE-6-completion", "KCE-7-LinUCB", "KCE-9", "KCE-10"]
    ax = axes[0, 0]
    data = summary["non_lifespan"]
    ax.bar(
        profiles,
        [data[p]["mean_drive"]["mean"] for p in profiles],
        yerr=[data[p]["mean_drive"]["seed_sd"] for p in profiles],
        color=["#aaa"] + ["#528dbd"] * 4 + ["#35966d"],
    )
    ax.set_title("Holdout drive (13 non-lifespan scenarios)")
    ax.set_ylabel("Mean drive +/- seed SD")
    ax.tick_params(axis="x", rotation=25)
    ax = axes[0, 1]
    ps = ["KCE-5-Python", "KCE-10"]
    ax.bar(ps, [data[p]["unnecessary_interruptions_sum"] for p in ps], color=["#528dbd", "#35966d"])
    ax.set_title("Nonurgent unfinished-goal interruptions")
    ax.set_ylabel("Count across130 trials/model")
    ax = axes[1, 0]
    language = json.loads((RESULTS / "language-v02.json").read_text())["curve"]
    for model in ["unigram", "fixed_3gram", "variable", "ppm_c"]:
        values = [r for r in language if r["model"] == model]
        ax.plot(
            [r["training_documents"] for r in values],
            [r["mean_bpc"] for r in values],
            marker="o",
            label=model,
        )
    ax.set_title("Independent original Japanese/English texts")
    ax.set_xlabel("Training document presentations")
    ax.set_ylabel("bits/char (document mean)")
    ax.legend(fontsize=8)
    ax = axes[1, 1]
    adapt = json.loads((RESULTS / "adaptation-v02-corrected.json").read_text())["rows"]
    for model in ["fixed", "bandit", "recency", "lin_ucb"]:
        values = [r for r in adapt if r["learner"] == model]
        ax.plot(
            [25 + 50 * i for i in range(20)],
            [statistics.mean(r["learning_curve"][i] for r in values) for i in range(20)],
            label=model,
        )
    ax.axvline(500, color="gray", linestyle="--")
    ax.set_title("Preference reversal toy task (10 seeds)")
    ax.set_xlabel("Experience")
    ax.set_ylabel("Mean reward /50 experiences")
    ax.legend(fontsize=8)
    figure.savefig(RESULTS / "evaluation-v02.png", dpi=170)
    figure.savefig(RESULTS / "evaluation-v02.svg")
    print(json.dumps(summary["comparison"]))
    for group in groups:
        print(group)
        for profile, result in summary[group].items():
            print(
                profile,
                round(result["mean_drive"]["mean"], 6),
                round(result["mean_drive"]["seed_sd"], 6),
                round(result["safe_rate"]["mean"], 6),
                result["unnecessary_interruptions_sum"],
                f"{result['essential_correct_sum']}/{result['essential_total_sum']}",
                result["deaths"],
            )


if __name__ == "__main__":
    main()
