"""生結果を失わずgzip保存し、checkout後も同じ解析を可能にする。"""

import gzip
import json
from pathlib import Path


def read_json(path: Path):
    text = (
        path.read_text()
        if path.exists()
        else gzip.decompress(Path(str(path) + ".gz").read_bytes()).decode()
    )
    return json.loads(text)


def read_rows(path: Path):
    text = (
        path.read_text()
        if path.exists()
        else gzip.decompress(Path(str(path) + ".gz").read_bytes()).decode()
    )
    return [json.loads(line) for line in text.splitlines()]


def archive(directory: Path):
    for path in sorted(directory.iterdir()):
        if path.suffix not in [".json", ".jsonl"] or path.stat().st_size < 200000:
            continue
        target = Path(str(path) + ".gz")
        raw = path.read_bytes()
        if not target.exists():
            target.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
        assert gzip.decompress(target.read_bytes()) == raw
