"""実行: py -m tests.test_appearance"""
from kodama.appearance import generate_appearance

a = generate_appearance(42)
b = generate_appearance(42)
assert a == b, "同じseedで同じ容姿にならない"
print("seed42:", a.to_dict())

seeds = {generate_appearance().seed for _ in range(100)}
assert len(seeds) > 90, "ランダムseedが偏っている"

looks = {(x.shape, x.ear, x.eye, x.pattern, x.body_color) for x in map(generate_appearance, range(200))}
print("200体中の見た目の組み合わせ:", len(looks))
assert len(looks) > 100
print("ALL OK")
