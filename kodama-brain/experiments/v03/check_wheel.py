"""配布wheelの全entryを検査し、コード以外の知識ファイル混入を拒否する。"""

import argparse
from pathlib import Path
from zipfile import ZipFile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    wheels = list(args.directory.glob("kodama_cognitive_engine-0.3.0-*.whl"))
    assert len(wheels) == 1
    with ZipFile(wheels[0]) as archive:
        names = archive.namelist()
        for name in names:
            if name.startswith("kodama/"):
                assert name.endswith(".py"), f"package asset forbidden: {name}"
            else:
                assert ".dist-info/" in name, f"unexpected distribution path: {name}"
        assert not any(
            any(part in name for part in ["experiments/", "legacy/", "snapshot", "results/"])
            for name in names
        )
        assert "kodama/lifecycle/identity.py" in names
        source = Path(__file__).resolve().parents[2] / "src"
        expected = {
            str(path.relative_to(source)).replace("\\", "/")
            for path in (source / "kodama").rglob("*.py")
        }
        assert {name for name in names if name.startswith("kodama/")} == expected
        for name in expected:
            assert archive.read(name) == (source / name).read_bytes(), f"stale wheel source: {name}"
    print(f"PASS: {len(names)} entries, code only, no research or knowledge assets")


if __name__ == "__main__":
    main()
