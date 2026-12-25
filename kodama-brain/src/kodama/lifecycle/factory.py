"""新生は設定だけ、復元は本人のprivate snapshotだけを受け取る。"""

import json
from typing import TYPE_CHECKING

from kodama.config import CreatureConfig

if TYPE_CHECKING:
    from kodama.engine import CognitiveEngine


def restore_existing(
    data: bytes,
    config: CreatureConfig,
    *,
    research: bool = False,
    deceased_ids: frozenset[str] = frozenset(),
    allow_legacy: bool = False,
) -> "CognitiveEngine":
    from kodama.persistence.snapshot import MAX_SNAPSHOT_BYTES, load_snapshot

    if len(data) > MAX_SNAPSHOT_BYTES or config.instance_id in deceased_ids:
        raise ValueError("容量超過または死亡台帳に登録済みの個体")
    source = json.loads(data)
    if not isinstance(source, dict) or (
        source.get("version") not in (3, 4, 5) and not allow_legacy
    ):
        raise ValueError("由来のあるv3 snapshotが必要。旧版は明示的な移行のみ")
    origin = "research" if research else "production"
    if config.purpose != origin:
        raise ValueError("研究個体と本番個体の復元経路が異なる")
    restored = load_snapshot(data, config)
    if restored.cognition.life.origin != origin:
        raise ValueError("研究由来の知識を本番に復元できない")
    return restored
