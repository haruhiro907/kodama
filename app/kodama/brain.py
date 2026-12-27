"""頭脳：Utility AIで行動を選び、Q学習で褒めから学ぶ。

U(行動) = B(本能・遺伝子・願い) + 0.8 * Q(経験で学んだ価値)
"""
import random
from .constants import ACTIONS, BED, BOOK, VILLAGE

def utility(c, action, world):
    night = world.clock.is_night()
    if action == "sleep": b = 1.2 * c.fatigue + (0.9 if night else 0)
    elif action == "play": b = c.genes["playful"] * (0.7 * c.boredom + 0.15) * (0.3 if night else 1)
    elif action == "build": b = c.genes["builder"] * 0.6 * (0.25 if night else 1) + (0.3 if "塔" in c.desire else 0)
    elif action == "scatter": b = c.genes["mischievous"] * (0.5 * c.boredom + 0.15)
    elif action == "read": b = c.genes["curious"] * (0.9 if world.book_nearby else 0.03) + (0.3 if "本" in c.desire else 0)
    elif action == "gather": b = (0.55 if night else 0.15) + (0.3 if "仲良く" in c.desire else 0)
    else: b = 0.4 * c.boredom + 0.1
    return b + 0.8 * c.q.get(action, 0.0)

def choose(c, world, rng=None):
    rng = rng or random
    if rng.random() < 0.12:  # 探索：たまにランダム
        c.action = rng.choice(ACTIONS)
    else:
        c.action = max(ACTIONS, key=lambda a: utility(c, a, world))
    c.counts[c.action] = c.counts.get(c.action, 0) + 1
    c.phase = "move"
    if c.action == "sleep": c.tx, c.ty = BED[0] + (c.id % 3) * 18 - 18, BED[1]
    elif c.action == "read": c.tx, c.ty = BOOK[0] + 45, BOOK[1]
    elif c.action == "build": c.tx, c.ty = 140 + rng.randrange(10) * 22, 100 + rng.randrange(5) * 22
    elif c.action == "gather": c.tx, c.ty = VILLAGE[0] + (rng.random() - .5) * 90, VILLAGE[1] + (rng.random() - .5) * 50
    else: c.tx, c.ty = 60 + rng.random() * 360, 60 + rng.random() * 220

def act(c, world, rng=None):
    rng = rng or random
    c.phase = "act"
    if c.action == "sleep":
        c.fatigue = max(0, c.fatigue - 0.35); c.bubble = "すやすや"
    elif c.action == "read":
        if world.book_nearby:
            world.book_nearby = False; c.vocab += 14; c.bubble = "こだまは ほしを よむ"
            world.log(f"{c.name}が本を読んだ（語彙{c.vocab}）")
        else: c.bubble = "本がない…"
    elif c.action == "build":
        gx, gy = round(c.tx / 22) * 22, round(c.ty / 22) * 22
        h = sum(1 for b in world.blocks if b["x"] == gx and b["y"] == gy)
        world.blocks.append({"x": gx, "y": gy, "h": h, "color": c.color})
        c.bubble = f"積んだ（高さ{h + 1}）"
    elif c.action == "scatter":
        if world.blocks:
            world.blocks.pop(rng.randrange(len(world.blocks))); c.bubble = "崩した"
        else: c.bubble = "崩すものがない"
    elif c.action == "gather":
        c.bubble = "みんなと一緒"; c.boredom = max(0, c.boredom - 0.15)
    elif c.action == "play":
        c.boredom = max(0, c.boredom - 0.3); c.bubble = "楽しい"
    else: c.bubble = ""

def praise_build(creatures):
    """Q学習：Q ← Q + 0.2 * (報酬1 - Q)"""
    for c in creatures:
        old = c.q.get("build", 0.0)
        c.q["build"] = old + 0.2 * (1 - old)
