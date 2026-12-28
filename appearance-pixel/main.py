"""appearance_seed からドット絵パーツを選んで組み立てる試作。
実行: py main.py [seed]
seed を省略するとランダム。同じ seed では必ず同じ容姿になる。
"""
import random, sys
from pathlib import Path
from PIL import Image

ASSETS = Path(__file__).parent / "assets"
BODIES = ["round", "tall", "wide", "drop"]
EARS = ["round", "pointy", "droopy", "antenna", None]  # None = 耳なし
EYES = ["big", "dot", "sleepy", "star"]
MOUTHS = ["small", "smile", "yawn"]

def choose_parts(appearance_seed: int) -> dict:
    rng = random.Random(appearance_seed)
    body = rng.choice(BODIES)
    # しずく型は耳が浮くため、耳なし・触角のみ
    ear = rng.choice([None, "antenna"]) if body == "drop" else rng.choice(EARS)
    return {"body": body, "ear": ear, "eye": rng.choice(EYES), "mouth": rng.choice(MOUTHS)}

def build(appearance_seed: int) -> Image.Image:
    parts = choose_parts(appearance_seed)
    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    order = []
    if parts["ear"]: order.append(f"ear_{parts['ear']}")
    order += [f"body_{parts['body']}", f"eye_{parts['eye']}", f"mouth_{parts['mouth']}", "mouth_cheek"]
    for name in order:
        canvas.alpha_composite(Image.open(ASSETS / f"{name}.png"))
    return canvas

if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else random.randrange(2**31)
    print("appearance_seed:", seed, choose_parts(seed))
    out = Path(__file__).parent / f"kodama_{seed}.png"
    build(seed).save(out)
    print("saved:", out)
