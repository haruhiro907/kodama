"""KODAMA Sprint 1: core life.

Hatching (seed -> genes + appearance), internal state, aging,
hibernation save/load. Brain (n-gram + bandit + Utility AI) is in
brain.py; the Windows body is in body_windows.py.

Knowledge and experience start at zero. Instinct is developer-designed,
personality comes from the seed, randomness is exploration.
"""
import json
import math
import os
import random
import time

from .brain import Brain

# Growth stages by age in ticks (1 tick = 1 decision, a few seconds).
STAGES = [(0, "egg"), (3, "baby"), (200, "child"), (1000, "adult"),
          (5000, "elder")]

BODY_COLORS = ["#7fb069", "#f2cc8f", "#81b29a", "#e07a5f", "#a8dadc",
               "#f4a261", "#90be6d", "#f9c74f"]
ACCENT_COLORS = ["#386641", "#bc6c25", "#1d3557", "#9d0208", "#457b9d",
                 "#6a4c93", "#2a9d8f", "#e76f51"]


class Life:
    """One autonomous creature. Born knowing nothing."""

    def __init__(self, seed=None):
        self.seed = seed if seed is not None else random.randrange(10 ** 9)
        rng = random.Random(self.seed)
        # Appearance genes: same seed -> same look (reproducible).
        self.appearance = {
            "body_color": rng.choice(BODY_COLORS),
            "accent_color": rng.choice(ACCENT_COLORS),
            "size": rng.uniform(0.85, 1.2),        # body size factor
            "ear": rng.choice(["round", "pointy", "none"]),
            "pattern": rng.choice(["plain", "spots", "stripe"]),
        }
        self.brain = Brain(seed=self.seed)
        self.age_ticks = 0
        self.born_at = time.time()
        self.alive = True
        self.last_action = None
        self.feedback_count = {"praise": 0, "scold": 0}

    # ---------------------------------------------------------- growth
    @property
    def stage(self):
        name = "egg"
        for threshold, stage_name in STAGES:
            if self.age_ticks >= threshold:
                name = stage_name
        return name

    @property
    def hatched(self):
        return self.age_ticks >= 3

    # ------------------------------------------------------------ tick
    def tick(self, obs):
        """Advance one decision step. Returns the chosen action."""
        if not self.alive:
            return None
        self.age_ticks += 1
        if not self.hatched:
            self.last_action = "hatching"
            return "hatching"
        action = self.brain.choose(obs)
        self.brain.tick_state(action)
        self.last_action = action
        return action

    def praise(self, obs):
        if self.last_action and self.hatched:
            self.brain.reward(obs, self.last_action, +1.0)
            self.feedback_count["praise"] += 1
            self.brain.state["trust"] = min(
                1.0, self.brain.state["trust"] + 0.05)

    def scold(self, obs):
        if self.last_action and self.hatched:
            self.brain.reward(obs, self.last_action, -1.0)
            self.feedback_count["scold"] += 1
            self.brain.state["trust"] = max(
                0.0, self.brain.state["trust"] - 0.05)
            self.brain.state["danger"] = min(
                1.0, self.brain.state["danger"] + 0.2)

    def read(self, text):
        """Reading is a treat, not staple food: language grows only here."""
        self.brain.language.learn(text)
        return self.brain.language.babble(self.brain.rng)

    # ------------------------------------------------------ save / load
    def to_dict(self):
        b = self.brain
        return {
            "seed": self.seed,
            "appearance": self.appearance,
            "age_ticks": self.age_ticks,
            "born_at": self.born_at,
            "alive": self.alive,
            "feedback_count": self.feedback_count,
            "brain": {
                "genes": b.genes,
                "state": b.state,
                "epsilon": b.epsilon,
                "experience": b.experience,
                "q": [[list(k[0]), k[1], v] for k, v in b.q.items()],
                "language": {
                    "n": b.language.n,
                    "counts": {ctx: dict(c) for ctx, c
                               in b.language.counts.items()},
                    "total_chars": b.language.total_chars,
                },
            },
        }

    @classmethod
    def from_dict(cls, data):
        life = cls(seed=data["seed"])
        life.appearance = data["appearance"]
        life.age_ticks = data["age_ticks"]
        life.born_at = data["born_at"]
        life.alive = data["alive"]
        life.feedback_count = data["feedback_count"]
        bd = data["brain"]
        b = life.brain
        b.genes = bd["genes"]
        b.state = bd["state"]
        b.epsilon = bd["epsilon"]
        b.experience = bd["experience"]
        from collections import Counter, defaultdict
        b.q = defaultdict(float)
        for ctx, action, value in bd["q"]:
            b.q[(tuple(ctx), action)] = value
        lang = bd["language"]
        b.language.n = lang["n"]
        b.language.counts = defaultdict(Counter)
        b.language.vocab = set()
        for ctx, counter in lang["counts"].items():
            b.language.counts[ctx] = Counter(counter)
            b.language.vocab.update(counter.keys())
        b.language.total_chars = lang["total_chars"]
        return life

    def save(self, path):
        """Hibernation: write state so the creature can resume."""
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False)
        os.replace(tmp, path)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    def status(self):
        b = self.brain
        return {
            "seed": self.seed,
            "stage": self.stage,
            "age_ticks": self.age_ticks,
            "alive": self.alive,
            "state": {k: round(v, 3) for k, v in b.state.items()},
            "genes": {k: round(v, 3) for k, v in b.genes.items()},
            "epsilon": round(b.epsilon, 3),
            "experience": b.experience,
            "language": b.language.stats(),
            "feedback": self.feedback_count,
        }
