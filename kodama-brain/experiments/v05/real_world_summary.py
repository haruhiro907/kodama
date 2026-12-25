"""明示したprivate個体の件数だけを匿名化し、原文・知識内容を出力しない。"""

import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path


def summarize(directory, label):
    registry = json.loads((directory / "registry.json").read_text())
    folder = directory / registry["active"]
    envelope = json.loads((folder / "latest.private.json").read_text())
    rows = [json.loads(x) for x in (folder / "events.log.jsonl").read_text().splitlines()]
    state = envelope["snapshot"]["runtime"]["state"]
    return dict(
        label=label,
        domain=envelope["metadata"]["domain"],
        initial_vocabulary=envelope["metadata"]["initial"]["vocabulary"],
        elapsed_span_seconds=(
            datetime.fromisoformat(rows[-1]["timestamp"])
            - datetime.fromisoformat(rows[0]["timestamp"])
        ).total_seconds(),
        virtual_age_seconds=state["age"],
        alive=state["alive"],
        events=dict(Counter(r["event"] for r in rows)),
        completed=sum(r["event"] == "action_end" for r in rows),
        unsuccessful=sum(r["event"] == "action_end" and not r["result"]["success"] for r in rows),
        research_origin=envelope["snapshot"]["cognition"]["life"]["origin"] == "research",
        observer_version=envelope["metadata"].get("observer_version", 0),
        note="Span includes stops/offline; not continuous lifetime. No input, path, actual creature ID or learned content exported.",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("research", type=Path)
    parser.add_argument("live", type=Path)
    args = parser.parse_args()
    result = dict(
        rows=[summarize(args.research, "research-A"), summarize(args.live, "living-A")],
        continuous_research_first_run=dict(
            wall_seconds=660,
            logged_span_seconds=658.89777,
            virtual_seconds=477,
            completed=476,
            unsuccessful=37,
            alive=True,
        ),
        native_file_reading=dict(
            confirmed_vocabulary_count=72,
            graph_edges=276,
            meaning_understanding="not_measured",
            private_material="synthetic only",
        ),
        unverified=[
            "1h",
            "6h",
            "24h",
            "Spaces",
            "Mission Control",
            "physical sleep",
            "multi-display",
            "native cross-window hit testing",
        ],
    )
    target = Path(__file__).resolve().parents[2] / "experiments/results/v05/real-world-summary.json"
    with target.open("x") as stream:
        json.dump(result, stream, indent=2)


if __name__ == "__main__":
    main()
