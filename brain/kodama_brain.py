"""
KODAMA brain prototype (Sprint 0)
=================================
Three parts, all self-made, no external LLM, zero initial knowledge:

1. Language: character n-gram counts. Starts empty; learns only from
   text it is given ("books"). Generates baby-talk fragments.
2. Action learning: contextual bandit. Q[(context, action)] starts at 0;
   praise (+1) / scolding (-1) update Q <- Q + alpha * (r - Q).
3. Decision: Utility AI. U = B(instinct) + lambda * Q(learned) - C(cost),
   with epsilon-greedy exploration (randomness).

Instinct functions are designed by developers. Personality (genes) is
drawn from a seed at birth. Knowledge and experience start at zero.
"""

import math
import random
from collections import Counter, defaultdict


# ---------------------------------------------------------------- language
class NGram:
    """Character n-gram model. Empty at birth."""

    def __init__(self, n=3):
        self.n = n
        self.counts = defaultdict(Counter)   # context -> next char counts
        self.vocab = set()
        self.total_chars = 0

    def learn(self, text: str):
        text = text.strip()
        if not text:
            return
        padded = "\x02" * (self.n - 1) + text + "\x03"
        for i in range(len(padded) - self.n + 1):
            ctx = padded[i:i + self.n - 1]
            nxt = padded[i + self.n - 1]
            self.counts[ctx][nxt] += 1
            self.vocab.add(nxt)
        self.total_chars += len(text)

    def babble(self, rng: random.Random, max_len=24) -> str:
        if not self.counts:
            return ""  # has read nothing: cannot even babble
        ctx = "\x02" * (self.n - 1)
        out = []
        for _ in range(max_len):
            options = self.counts.get(ctx)
            if not options:
                break
            chars = list(options.keys())
            weights = [options[c] for c in chars]
            nxt = rng.choices(chars, weights=weights)[0]
            if nxt == "\x03":
                break
            out.append(nxt)
            ctx = (ctx + nxt)[-(self.n - 1):] if self.n > 1 else ""
        return "".join(out)

    def stats(self):
        return {"vocab": len(self.vocab), "contexts": len(self.counts),
                "chars_read": self.total_chars}


# ------------------------------------------------------------------- brain
ACTIONS = ["sleep", "play", "tidy_icons", "scatter_icons",
           "read_book", "wander", "approach_cursor", "hide"]


class Brain:
    def __init__(self, seed=0, epsilon=0.2, alpha=0.2, lam=1.2):
        self.rng = random.Random(seed)
        self.epsilon = epsilon          # exploration rate (randomness)
        self.alpha = alpha              # learning rate
        self.lam = lam                  # weight of learned value
        self.language = NGram(n=3)
        self.q = defaultdict(float)     # (context, action) -> Q, all zero
        self.experience = 0

        # Genes: personality coefficients drawn from the seed at birth.
        self.genes = {
            "playful": self.rng.uniform(0.7, 1.4),
            "tidy": self.rng.uniform(0.7, 1.4),
            "mischievous": self.rng.uniform(0.7, 1.4),
            "curious": self.rng.uniform(0.7, 1.4),
            "timid": self.rng.uniform(0.7, 1.4),
        }
        # Internal state (homeostasis), 0..1
        self.state = {"hunger": 0.3, "fatigue": 0.2, "boredom": 0.4,
                      "trust": 0.5, "danger": 0.0}

    # --- instinct: developer-designed desire functions B and cost C ---
    def instinct(self, action, obs):
        s, g = self.state, self.genes
        if action == "sleep":
            return 1.2 * s["fatigue"]
        if action == "play":
            return g["playful"] * (0.7 * s["boredom"] + 0.15)
        if action == "tidy_icons":
            return g["tidy"] * 0.55
        if action == "scatter_icons":
            return g["mischievous"] * (0.5 * s["boredom"] + 0.15)
        if action == "read_book":
            return g["curious"] * (0.8 if obs.get("book_nearby") else 0.05)
        if action == "wander":
            return 0.4 * s["boredom"] + 0.1
        if action == "approach_cursor":
            return (0.45 * s["trust"] + 0.1) / g["timid"] if obs.get("owner_present") else 0.0
        if action == "hide":
            return 1.5 * s["danger"] + 0.3 * g["timid"] * s["danger"]
        return 0.0

    def cost(self, action, obs):
        return {"sleep": 0.0, "play": 0.1, "tidy_icons": 0.15,
                "scatter_icons": 0.1, "read_book": 0.05, "wander": 0.08,
                "approach_cursor": 0.05, "hide": 0.05}[action]

    def context(self, obs):
        """Discretized situation for the bandit (keep it small)."""
        return ("owner" if obs.get("owner_present") else "alone",
                "book" if obs.get("book_nearby") else "nobook")

    def utilities(self, obs):
        ctx = self.context(obs)
        return {a: self.instinct(a, obs)
                   + self.lam * self.q[(ctx, a)]
                   - self.cost(a, obs)
                for a in ACTIONS}

    def choose(self, obs):
        """Epsilon-greedy: explore randomly, otherwise take the best U."""
        if self.rng.random() < self.epsilon:
            return self.rng.choice(ACTIONS)
        utils = self.utilities(obs)
        return max(utils, key=utils.get)

    def reward(self, obs, action, r):
        """Praise r=+1, scolding r=-1. Only the acted pair updates."""
        ctx = self.context(obs)
        old = self.q[(ctx, action)]
        self.q[(ctx, action)] = old + self.alpha * (r - old)
        self.experience += 1
        # exploration decays as experience grows
        self.epsilon = max(0.05, 0.2 * math.exp(-self.experience / 300))

    def tick_state(self, action):
        """Internal state drifts over time and by action (growth itself
        comes from time / sleep / play / interaction, not from text)."""
        s = self.state
        s["fatigue"] = min(1.0, s["fatigue"] + 0.01)
        s["boredom"] = min(1.0, s["boredom"] + 0.015)
        s["hunger"] = min(1.0, s["hunger"] + 0.008)
        if action == "sleep":
            s["fatigue"] = max(0.0, s["fatigue"] - 0.25)
        elif action == "play":
            s["boredom"] = max(0.0, s["boredom"] - 0.2)
        elif action == "read_book":
            s["boredom"] = max(0.0, s["boredom"] - 0.1)
