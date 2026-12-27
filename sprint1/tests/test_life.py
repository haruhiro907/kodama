"""Sprint 1 checks: run with  py -m tests.test_life  (from kodama-sprint1/)"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kodama.life import Life

OBS = {"owner_present": True, "book_nearby": True}


def main():
    # 1. Same seed -> same appearance and genes (reproducible individual)
    a, b = Life(seed=42), Life(seed=42)
    assert a.appearance == b.appearance
    assert a.brain.genes == b.brain.genes
    c = Life(seed=7)
    print("seed42 appearance:", a.appearance)
    print("seed7  appearance:", c.appearance)

    # 2. Born knowing nothing
    assert a.brain.language.stats()["vocab"] == 0
    assert all(v == 0 for v in a.brain.q.values())

    # 3. Hatching, then autonomous actions
    actions = [a.tick(OBS) for _ in range(30)]
    print("first actions:", actions[:10])
    assert actions[0] == "hatching" and a.hatched

    # 4. Praise raises Q for the acted pair
    before = a.brain.q[(a.brain.context(OBS), a.last_action)]
    a.praise(OBS)
    after = a.brain.q[(a.brain.context(OBS), a.last_action)]
    print(f"Q {before:.3f} -> {after:.3f} after praise")
    assert after > before

    # 5. Reading grows vocabulary from zero; babble uses only read text
    babble = a.read("こだまは ほしを よむ。こだまは うたを うたう。")
    print("vocab after reading:", a.brain.language.stats(), "babble:", babble)
    assert a.brain.language.stats()["vocab"] > 0

    # 6. Hibernation save/load round-trip
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "life.json")
        a.save(path)
        loaded = Life.load(path)
    assert loaded.seed == a.seed
    assert loaded.age_ticks == a.age_ticks
    assert loaded.brain.language.stats() == a.brain.language.stats()
    print("status:", a.status())
    print("ALL OK")


if __name__ == "__main__":
    main()
