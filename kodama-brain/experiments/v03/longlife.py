"""固定候補とbaselineを同じ部分観測環境で1万tick生活させる。"""

import datetime
import json
from pathlib import Path

from benchmark import hashes
from life import run_trial


def main():
    results = Path(__file__).resolve().parents[1] / "results/v03"
    selection = json.loads((results / "selection.json").read_text())
    assert hashes() == selection["source_hashes"]
    target = results / "longlife.jsonl"
    assert not target.exists()
    with target.open("x") as output:
        for seed in range(6600, 6610):
            for profile in ["v02", "selected"]:
                row = run_trial(
                    seed,
                    profile,
                    "partial",
                    10000,
                    selection["configuration"] if profile == "selected" else {},
                    True,
                )
                output.write(json.dumps(row, allow_nan=False) + "\n")
                output.flush()
            print(f"longlife seed{seed}", flush=True)
    assert hashes() == selection["source_hashes"]
    (results / "longlife.metadata.json").write_text(
        json.dumps(
            dict(
                timestamp_utc=datetime.datetime.now(datetime.UTC).isoformat(),
                source_hashes=hashes(),
                seeds=list(range(6600, 6610)),
                trials=20,
                steps=10000,
                note="new seeds; one partial-observation environment; frozen candidate, not a new selection",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
