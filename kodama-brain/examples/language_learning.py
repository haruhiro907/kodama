"""許可済み文章だけから学ぶ例。統計生成の結果は非公開扱いにする。"""

from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import AuthorizedText

engine = CognitiveEngine(CreatureConfig.seeded(5, readable_ids=["book"]))
assert engine.get_state().knowledge == 0
engine.ingest_text(
    AuthorizedText(source_id="book", text="庭のこだまは休む。庭のこだまは遊ぶ。庭のこだまは眠る。")
)
print("candidate_count:", engine.get_state().knowledge)
print("public_bone:", engine.bone())
# engine.language.generate(...)は元文章を再構成し得る。勝手に公開しない。
