"""公開骨は誕生後の許可された文字学習として読む。重みや経験をコピーしない。"""

from typing import Annotated, Literal

from pydantic import Field

from kodama.core.contracts import AuthorizedText, Contract

PositiveCount = Annotated[int, Field(ge=1, le=10**12)]


class PublicBone(Contract):
    format: Literal["kce.bone"]
    version: Literal[1]
    relation_kind: Literal["cooccurrence_not_fact"]
    vocabulary: dict[str, PositiveCount] = Field(max_length=256)
    edges: dict[str, PositiveCount] = Field(max_length=4096)


def bone_as_text(source_id: str, bone: dict) -> AuthorizedText:
    parsed = PublicBone.model_validate(bone)
    if any(not 2 <= len(word) <= 32 or len(word.encode()) > 128 for word in parsed.vocabulary):
        raise ValueError("骨の語彙長が不正")
    if any(
        "\x1f" not in key or any(word not in parsed.vocabulary for word in key.split("\x1f"))
        for key in parsed.edges
    ):
        raise ValueError("骨の関連に未知語が含まれる")
    # 元の頻度・確信度を真理として移さない。新しい一回の読書経験へ変換する。
    text = "。".join(parsed.vocabulary)
    return AuthorizedText(source_id=source_id, text=text)
