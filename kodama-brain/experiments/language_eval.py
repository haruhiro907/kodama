"""独立に書いた日英文・未知語を含む評価。実験コーパスを新生個体へ配布しない。"""

import json
import math
from pathlib import Path

from kodama.language.character_model import CharacterModel
from kodama.language.knowledge_graph import positive_pmi, segment_by_frequency
from kodama.social.grounding import SocialMemory

ROOT = Path(__file__).resolve().parent
TRAIN = [
    "朝の庭で小さな鳥が水を飲む。木の下で子どもが本を読む。",
    "雨の日は部屋で休む。晴れた日は庭で遊ぶ。夕方には家に帰る。",
    "赤い花と白い花が風にゆれる。猫は窓のそばで眠る。",
    "台所で母がパンを焼く。机の上には新しい本と古い地図がある。",
    "川の水がゆっくり流れる。森の道を歩くと遠くの山が見える。",
    "The small bird drinks water in the garden. A child reads a book under a tree.",
    "On rainy days we rest at home. On sunny days we play outside and return in the evening.",
    "Red flowers and white flowers move in the wind. The cat sleeps near the window.",
    "A parent makes bread in the kitchen. A new book and an old map are on the table.",
    "The river flows slowly. From the forest path we can see a distant mountain.",
]
HELDOUT = [
    "昨日は駅で友人を待ち、夜の電車で港へ向かった。",
    "風の強い朝、庭の椅子から一枚の地図が飛んだ。",
    "眠っていた猫が目を開けると、白い花の上に蝶がいた。",
    "新しい自転車を買ったので、週末に川沿いを走りたい。",
    "氷点下の観測所で研究者が気圧計を点検した。",
    "Yesterday a friend waited at the station before taking the evening train to the harbor.",
    "A sudden gust lifted a map from a chair in the quiet garden.",
    "When the sleeping cat opened its eyes, a butterfly was resting on a white flower.",
    "After buying a bicycle, I planned to ride beside the river at the weekend.",
    "The technician calibrated a quantum sensor at the polar observatory.",
]


def fixed_probability(model: CharacterModel, history: str, character: str) -> float:
    counts = model.contexts.get(history[-2:])
    if not counts:
        return model.probability("", character, True)
    prior = model.probability("", character, True)
    return (counts.get(character, 0) + 2 * prior) / (sum(counts.values()) + 2)


def main():
    models = {
        "unigram": CharacterModel(),
        "fixed_3gram": CharacterModel(),
        "variable": CharacterModel(),
        "ppm_c": CharacterModel(mode="ppm"),
    }
    curve = []
    for documents in [0, 1, 3, 5, 10, 20]:
        for model in models.values():
            model.contexts.clear()
            model.candidates.clear()
            model.edges.clear()
            model.trained_chars = 0
            for index in range(documents):
                model.ingest(TRAIN[index % len(TRAIN)], [])
        for name, model in models.items():
            per_document = []
            for text in HELDOUT:
                if name == "fixed_3gram":
                    entropy = sum(
                        -math.log2(fixed_probability(model, text[:index], character))
                        for index, character in enumerate(text)
                    ) / len(text)
                else:
                    entropy = model.cross_entropy(text, name == "unigram")
                per_document.append(entropy)
            curve.append(
                dict(
                    training_documents=documents,
                    model=name,
                    mean_bpc=sum(per_document) / len(per_document),
                    document_bpc=per_document,
                )
            )
    # 無意味なcueを受け取った後に行動を実行し、評価を受ける。文字列の意味は登録しない。
    grounding = []
    for mode in ["cooccurrence", "reward"]:
        memory = SocialMemory()
        memory.cue = "zuma"
        before = memory.values(mode)[0]
        for _ in range(20):
            memory.interaction("zuma", 0.0, 0.0, None, mode)
            memory.on_action(3)
            memory.interaction("", 1.0, 0.0, 3, mode)
            memory.interaction("piko", 0.0, 0.0, None, mode)
            memory.on_action(4)
            memory.interaction("", 1.0, 0.0, 4, mode)
        for cue in ["zuma", "zuma!", "piko", "unknown"]:
            memory.cue = cue
            values, uncertainty = memory.values(mode)
            grounding.append(
                dict(
                    mode=mode,
                    cue=cue,
                    values=values,
                    uncertainty=uncertainty,
                    entropy=memory.entropy(mode),
                )
            )
        assert before == [0.0] * 14
    graph = models["variable"]
    output = dict(
        training=TRAIN,
        heldout=HELDOUT,
        curve=curve,
        grounding=grounding,
        ppmi_edges=len(positive_pmi(graph.edges)),
        example_segmentation=segment_by_frequency("庭の小さな鳥", graph.vocabulary()),
        note="New original research-only sentences; narrow independent-document test, not a natural corpus or semantic comprehension result",
    )
    (ROOT / "results/language-v02.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    )
    print("Language and grounding benchmark saved")


if __name__ == "__main__":
    main()
