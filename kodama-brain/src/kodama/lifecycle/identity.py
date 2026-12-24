"""誕生・本人復元・研究由来・死亡を区別する。永続死亡台帳はホストが所有する。"""

from enum import StrEnum
from typing import Literal

from pydantic import Field

from kodama.core.contracts import Contract


class LifePhase(StrEnum):
    NEWBORN = "NEWBORN"
    LIVING = "LIVING"
    RESTORED = "RESTORED"
    RESEARCH = "RESEARCH"
    DECEASED = "DECEASED"


class LifeIdentity(Contract):
    instance_id: str
    origin: Literal["production", "research"] = "production"
    phase: LifePhase = LifePhase.NEWBORN
    experience_events: int = Field(default=0, ge=0, le=10**12)
    legacy_origin_unverified: bool = False
    restored_from_snapshot: bool = False

    def experience(self) -> None:
        """RESTOREDは出自の表示として保持。RESEARCHは本番へ昇格しない。"""
        if self.phase == LifePhase.DECEASED:
            raise ValueError("死亡個体は経験を獲得できない")
        self.experience_events += 1
        if self.phase == LifePhase.NEWBORN:
            self.phase = LifePhase.LIVING

    def restored(self, alive: bool) -> None:
        self.restored_from_snapshot = True
        self.phase = (
            LifePhase.DECEASED
            if not alive
            else (LifePhase.RESEARCH if self.origin == "research" else LifePhase.RESTORED)
        )
