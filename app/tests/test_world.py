"""実行: py -m tests.test_world"""
import random, sys
sys.path.insert(0, ".")
from kodama.world import World
from kodama.brain import praise_build
from kodama.events import next_event

world = World(rng=random.Random(42))
assert len(world.creatures) == 1
assert world.creatures[0].vocab == 0
for _ in range(300):
    world.step()
print("個体数", len(world.creatures), "ブロック", len(world.blocks), "骨", len(world.bones))
print("日記", world.diary[:3])
assert 1 <= len(world.creatures) <= 6
before = world.creatures[0].q.get("build", 0)
praise_build(world.creatures)
assert world.creatures[0].q["build"] > before
ev = next_event(world, rng=random.Random(1))
print("出来事", ev.text); ev.fa()
print("ALL OK")
