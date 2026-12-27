"""出来事：願いと選択。選ぶと関係と日記が変わる。"""
import random

class Event:
    def __init__(self, text, a, b, fa, fb):
        self.text, self.a, self.b, self.fa, self.fb = text, a, b, fa, fb

def next_event(world, rng=None):
    rng = rng or random
    if not world.creatures:
        return None
    kind = rng.randrange(3)
    if kind == 0:
        c = rng.choice(world.creatures)
        return Event(f"{c.name}が言った。「{c.desire}。でも、ひとりじゃ無理かも」", "手伝う", "見守る",
            lambda: (setattr(c, "mood", c.mood + 2), setattr(c, "bubble", "ありがとう"),
                     world.log(f"{c.name}の願いを手伝った")),
            lambda: (setattr(c, "mood", c.mood - 1), setattr(c, "bubble", "…自分でやる"),
                     world.log(f"{c.name}を見守った。決意した顔になった")))
    if kind == 1 and len(world.creatures) >= 2:
        c, d = world.creatures[0], world.creatures[1]
        def mediate():
            c.rel[d.name] = 1; d.rel[c.name] = 1
            world.log(f"仲裁した。{c.name}と{d.name}は仲直りした")
        def ignore():
            c.rel[d.name] = -1; d.rel[c.name] = -1
            world.log(f"放っておいた。{c.name}と{d.name}の間に溝ができた")
        return Event(f"{c.name}と{d.name}が、ブロックの取り合いで喧嘩している",
                     "仲裁する", "放っておく", mediate, ignore)
    c = rng.choice(world.creatures)
    return Event(f"夜、{c.name}が土地の端で光る石を見つけた", "村に持ち帰らせる", "秘密にさせる",
        lambda: world.log(f"{c.name}が光る石を村に持ち帰った"),
        lambda: (setattr(c, "bubble", "秘密だよ"), world.log(f"{c.name}は石を隠した")))
