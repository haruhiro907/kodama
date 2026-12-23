"""
KODAMA brain demo: measure learning before/after (for the finals demo).
Run: py demo_sim.py
"""
import random
from collections import Counter

from kodama_brain import Brain

BOOK = """
こだまは でんし の もり に すんで います。
あさ おきて、ひるね して、よる は ほし を みます。
アイコン を ならべる の が すき です。
ほん を よむ と、ことば が ふえます。
あるく、とぶ、あそぶ、ねむる。
きょう も デスクトップ は へいわ です。
""" * 6


def selection_rates(brain, obs, trials=2000, seed=123):
    """How often each action is chosen in a fixed situation (epsilon=0)."""
    saved_eps = brain.epsilon
    brain.epsilon = 0.1  # keep exploration on for measurement
    counts = Counter()
    rng_state = brain.rng.getstate()
    brain.rng.seed(seed)
    for _ in range(trials):
        # jitter internal state a little so it is not a single point
        brain.state["boredom"] = brain.rng.random()
        brain.state["fatigue"] = brain.rng.random()
        counts[brain.choose(obs)] += 1
    brain.rng.setstate(rng_state)
    brain.epsilon = saved_eps
    return {a: counts.get(a, 0) / trials for a in
            ["tidy_icons", "scatter_icons", "play", "sleep", "wander"]}


def main():
    brain = Brain(seed=42)
    obs = {"owner_present": True, "book_nearby": False}
    print("genes:", {k: round(v, 2) for k, v in brain.genes.items()})
    print("language at birth:", brain.language.stats(),
          "babble:", repr(brain.language.babble(brain.rng)))

    before = selection_rates(brain, obs)
    print("\n--- before learning (owner present) ---")
    for a, r in before.items():
        print(f"  {a:15s} {r:.1%}")

    # Owner praises tidying, scolds scattering, 60 rounds of experience.
    for _ in range(30):
        action = brain.choose(obs)
        brain.tick_state(action)
        if action == "tidy_icons":
            brain.reward(obs, action, +1)
        elif action == "scatter_icons":
            brain.reward(obs, action, -1)
        else:
            brain.reward(obs, action, 0)

    after = selection_rates(brain, obs)
    print("\n--- after 30 experiences (praise tidy / scold scatter) ---")
    for a, r in after.items():
        print(f"  {a:15s} {r:.1%}  (was {before[a]:.1%})")
    print("epsilon now:", round(brain.epsilon, 3))

    # Language: read a book, then babble.
    brain.language.learn(BOOK)
    print("\nlanguage after reading:", brain.language.stats())
    for _ in range(5):
        print("  babble:", brain.language.babble(brain.rng))


if __name__ == "__main__":
    main()
