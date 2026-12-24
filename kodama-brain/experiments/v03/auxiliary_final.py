"""固定済みコードだけで独立した補助holdoutを一度ずつ実行する。"""

import datetime
import json
import subprocess
import sys
from pathlib import Path

from benchmark import hashes


def main():
    directory = Path(__file__).resolve().parent
    results = directory.parent / "results/v03"
    selection = json.loads((results / "selection.json").read_text())
    assert hashes() == selection["source_hashes"]
    target = results / "auxiliary-final.metadata.json"
    assert not target.exists()
    for script, name in [
        ("continual.py", "continual-final"),
        ("mechanisms.py", "mechanisms-final"),
        ("grounding.py", "grounding-final"),
        ("goals.py", "goals-final"),
    ]:
        subprocess.run([sys.executable, str(directory / script), name, "--final"], check=True)
    assert hashes() == selection["source_hashes"]
    target.write_text(
        json.dumps(
            dict(
                timestamp_utc=datetime.datetime.now(datetime.UTC).isoformat(),
                source_hashes=hashes(),
                note="independent auxiliary holdouts6100/6200/6300/6400; no tuning on these results",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
