"""Lab配布に研究snapshot・privateログ・知識データを含めない。"""

import sys
from pathlib import Path
from zipfile import ZipFile

wheels = list(Path(sys.argv[1]).glob("kodama_lab-0.5.0-*.whl"))
assert len(wheels) == 1
with ZipFile(wheels[0]) as archive:
    names = archive.namelist()
    assert "kodama_lab/assets/kodama.png" in names
    for name in names:
        if name.startswith("kodama_lab/"):
            assert name.endswith(".py") or name == "kodama_lab/assets/kodama.png"
        else:
            assert ".dist-info/" in name
        assert not any(word in name for word in [".private", "snapshot", "results/", ".jsonl"])
print("PASS: Lab code and original appearance only; no learned data")
