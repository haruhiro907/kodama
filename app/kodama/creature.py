"""個体：遺伝子・願い・系譜を持つ。"""
import random
from .constants import NAMES, COLORS, DESIRES

class Creature:
    _next_id = 1

    def __init__(self, parent=None, rng=None):
        rng = rng or random
        self.id = Creature._next_id; Creature._next_id += 1
        self.name = NAMES[(self.id - 1) % len(NAMES)]
        self.color = COLORS[(self.id - 1) % len(COLORS)]
        # 遺伝子：親から少しずれて受け継ぐ（突然変異）
        self.genes = {}
        for key in ("playful", "builder", "mischievous", "curious"):
            if parent:
                self.genes[key] = max(0.3, min(1.8, parent.genes[key] + (rng.random() - 0.5) * 0.35))
            else:
                self.genes[key] = 1.0
        # 願い：半分の確率で親の願いを受け継ぐ
        if parent and rng.random() < 0.5:
            self.desire = parent.desire
        else:
            self.desire = rng.choice(DESIRES)
        self.gen = parent.gen + 1 if parent else 1
        self.parent = parent.name if parent else None
        self.x, self.y = (parent.x, parent.y) if parent else (240, 170)
        self.tx, self.ty = 240, 170
        self.action = "wander"; self.phase = "move"
        self.age = 0; self.energy = 0.0; self.life = 260 + rng.random() * 180
        self.vocab = int(parent.vocab * 0.3) if parent else 0
        self.fatigue = 0.2; self.boredom = 0.4; self.mood = 0
        self.q = {}; self.counts = {}; self.rel = {}
        self.bubble = ""
