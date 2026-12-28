"""容姿生成：seedから個体差のある見た目パラメータを作る。

親・子・共同生活は想定しない（1体が主線）。
同じseedなら同じ容姿になるので、保存・再現・検証ができる。
seedを渡さなければランダムなseedを1つ決めて返す。
"""
import random
from dataclasses import asdict, dataclass

BODY_COLORS = ["#f2cc8f", "#f4a261", "#a8dadc", "#b7e4c7", "#ffc8dd", "#cdb4db", "#ffe5b4", "#90e0a8"]
ACCENT_COLORS = ["#386641", "#1d3557", "#9d0208", "#5a189a", "#0077b6", "#bc6c25", "#22223b"]
SHAPES = ["round", "tall", "wide", "drop"]      # 形
EARS = ["none", "round", "pointy", "antenna"]   # 耳・触角
EYES = ["dot", "big", "sleepy", "star"]         # 目
PATTERNS = ["plain", "spots", "stripe", "belly"]  # 模様


@dataclass(frozen=True)
class Appearance:
    seed: int
    body_color: str
    accent_color: str
    shape: str
    ear: str
    eye: str
    pattern: str
    size: float        # 0.8〜1.25倍
    wobble: float      # ぷるぷるの強さ 0.02〜0.10
    eye_gap: float     # 目の間隔の倍率

    def to_dict(self):
        return asdict(self)


def generate_appearance(seed=None):
    """seed（省略時はランダム）から Appearance を1つ作る。"""
    if seed is None:
        seed = random.randrange(1_000_000_000)
    rng = random.Random(seed)  # seed専用の乱数。全体の乱数を汚さない
    body = rng.choice(BODY_COLORS)
    accent = rng.choice([c for c in ACCENT_COLORS if c != body])
    return Appearance(
        seed=seed,
        body_color=body,
        accent_color=accent,
        shape=rng.choice(SHAPES),
        ear=rng.choice(EARS),
        eye=rng.choice(EYES),
        pattern=rng.choice(PATTERNS),
        size=round(rng.uniform(0.8, 1.25), 3),
        wobble=round(rng.uniform(0.02, 0.10), 3),
        eye_gap=round(rng.uniform(0.8, 1.3), 3),
    )
