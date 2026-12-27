"""世界：個体・ブロック・骨・日記を持ち、時間を進める。"""
import math, random
from .constants import MAX_CREATURES
from .creature import Creature
from .brain import choose, act
from .time_of_day import Clock

class World:
    def __init__(self, rng=None):
        self.rng = rng or random
        Creature._next_id = 1
        self.creatures = [Creature(rng=self.rng)]
        self.blocks = []; self.bones = []; self.diary = []
        self.tick = 0; self.book_nearby = False; self.clock = Clock()
        choose(self.creatures[0], self, self.rng)
        self.log(f"あおが生まれた（{self.clock.phase()}）")

    def log(self, text):
        self.diary.insert(0, text); self.diary = self.diary[:6]

    def step(self):
        self.tick += 1
        born = []
        alive = []
        for c in self.creatures:
            if c.age > c.life:
                self.bones.append({"x": c.x, "y": c.y, "name": c.name})
                self.log(f"{c.name}（第{c.gen}世代）が骨になった。語彙{c.vocab}を残した")
            else:
                alive.append(c)
        self.creatures = alive
        night = self.clock.is_night()
        for c in self.creatures:
            c.age += 1
            c.fatigue = min(1, c.fatigue + (0.03 if night else 0.012))
            c.boredom = min(1, c.boredom + 0.02)
            c.energy += 0.015 if night else 0.045
            if c.phase == "move":
                dx, dy = c.tx - c.x, c.ty - c.y
                d = math.hypot(dx, dy)
                if d > 4:  # 目標へ歩く（描画側でも滑らかに動く）
                    step = min(30, d); c.x += dx / d * step; c.y += dy / d * step
                if math.hypot(c.tx - c.x, c.ty - c.y) < 8:
                    act(c, self, self.rng)
            else:
                if c.energy > 1 and len(self.creatures) + len(born) < MAX_CREATURES and c.age > 30:
                    c.energy = 0
                    child = Creature(parent=c, rng=self.rng); born.append(child)
                    c.bubble = "分裂した"
                    self.log(f"{c.name}が分裂して{child.name}（第{child.gen}世代）が生まれた。願いは「{child.desire}」")
                    choose(child, self, self.rng)
                choose(c, self, self.rng)
        self.creatures += born
