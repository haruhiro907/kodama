"""新しいseed・由来と凍結ソースを共通管理する。"""
# ruff: noqa: E402

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v04"))
from life import BASE as BASE
from life import PROFILES as OLD_PROFILES

RESULTS = ROOT / "experiments/results/v05"
PROFILES = {
    "v02": {},
    "v03": OLD_PROFILES["v03"],
    "E": OLD_PROFILES["E"],
    "fixed_utility": OLD_PROFILES["E"]
    | dict(algorithm="fixed", use_world_model=False, sleep_replay=False, goal_commitment=True),
}
for mode in ["fixed", "bounded", "shrink", "uncertainty", "context"]:
    PROFILES[mode] = OLD_PROFILES["E"] | dict(learning_gate=mode, goal_commitment=True)


def hashes():
    return {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((ROOT / "src").rglob("*.py"))
    }


def freeze(final):
    source = hashes()
    if final:
        selection = json.loads((RESULTS / "selection.json").read_text())
        assert source == selection["source_hashes"], "最終前固定と実装が不一致"
        PROFILES["selected"] = selection["configuration"]
        for name, digest in selection["script_hashes"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    return source


def save(name, rows, source, **details):
    assert hashes() == source, "評価中に頭脳が変更された"
    with (RESULTS / f"{name}.json").open("x") as stream:
        json.dump(
            dict(source_hashes=source, rows=rows, **details), stream, indent=2, allow_nan=False
        )
        stream.write("\n")
