"""容姿生成：頭脳の Genome.appearance_seed から個体差のある見た目パラメータを作る。

親・子・共同生活は想定しない（1体が主線）。
頭脳パッケージの外に置き、appearance_seed（整数）だけを受け取る。
同じ appearance_seed なら再起動・復元しても同じ容姿になる。
"""
import random
from dataclasses import asdict, dataclass

APPEARANCE_SEED_MIN = 0
APPEARANCE_SEED_MAX = 2**64 - 1

BODY_COLORS = ["#f2cc8f", "#f4a261", "#a8dadc", "#b7e4c7", "#ffc8dd", "#cdb4db", "#ffe5b4", "#90e0a8"]
ACCENT_COLORS = ["#386641", "#1d3557", "#9d0208", "#5a189a", "#0077b6", "#bc6c25", "#22223b"]
SHAPES = ["round", "tall", "wide", "drop"]      # 形
EARS = ["none", "round", "pointy", "antenna"]   # 耳・触角
EYES = ["dot", "big", "sleepy", "star"]         # 目
PATTERNS = ["plain", "spots", "stripe", "belly"]  # 模様


@dataclass(frozen=True)
class Appearance:
    appearance_seed: int
    body_color: str
    accent_color: str
    shape: str
    ear: str
    eye: str
    pattern: str
    size: float        # 0.8〜1.25倍
    wobble: float      # ぷるぷるの強さ 0.02〜0.10
    eye_gap: float     # 目の間隔の倍率

    def to_dict(self) -> dict:
        return asdict(self)


def validate_appearance_seed(appearance_seed: int) -> int:
    """Genome.appearance_seed と同じ制約（0〜2**64-1の整数）を検査する。"""
    # Pythonでは bool が int のサブクラスなので明示的に除外する
    if isinstance(appearance_seed, bool) or not isinstance(appearance_seed, int):
        raise TypeError("appearance_seed は bool 以外の int である必要があります")
    if not (APPEARANCE_SEED_MIN <= appearance_seed <= APPEARANCE_SEED_MAX):
        raise ValueError(
            f"appearance_seed は {APPEARANCE_SEED_MIN}〜{APPEARANCE_SEED_MAX} の範囲である必要があります"
        )
    return appearance_seed


def generate_appearance(appearance_seed: int) -> Appearance:
    """appearance_seed から Appearance を決定的に1つ作る。"""
    seed = validate_appearance_seed(appearance_seed)
    rng = random.Random(seed)  # seed専用の乱数。全体の乱数を汚さない
    body = rng.choice(BODY_COLORS)
    accent = rng.choice([c for c in ACCENT_COLORS if c != body])
    return Appearance(
        appearance_seed=seed,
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
