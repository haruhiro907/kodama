"""実行: py -m tests.test_appearance （pytest でも実行可）"""
from dataclasses import FrozenInstanceError

from kodama.appearance import APPEARANCE_SEED_MAX, APPEARANCE_SEED_MIN, generate_appearance


def test_same_appearance_seed_is_reproducible():
    for seed in (42, 2027):
        a = generate_appearance(seed)
        b = generate_appearance(seed)
        assert a == b, "同じ appearance_seed で同じ容姿にならない"
        assert a.to_dict() == b.to_dict()
        assert a.appearance_seed == seed


def test_appearance_seed_boundaries():
    for seed in (APPEARANCE_SEED_MIN, APPEARANCE_SEED_MAX):
        a = generate_appearance(seed)
        b = generate_appearance(seed)
        assert a == b
        assert a.appearance_seed == seed


def test_invalid_appearance_seed_rejected():
    for bad_value in (-1, APPEARANCE_SEED_MAX + 1):
        try:
            generate_appearance(bad_value)
        except ValueError:
            pass
        else:
            raise AssertionError(f"範囲外の appearance_seed が通った: {bad_value}")

    for bad_type in (True, False, 42.0, "42", None):
        try:
            generate_appearance(bad_type)  # type: ignore[arg-type]
        except TypeError:
            pass
        else:
            raise AssertionError(f"不正な型の appearance_seed が通った: {bad_type!r}")


def test_appearance_invariants_and_variety():
    looks = set()
    for seed in range(200):
        app = generate_appearance(seed)
        assert app.accent_color != app.body_color
        assert 0.8 <= app.size <= 1.25
        assert 0.02 <= app.wobble <= 0.10
        assert 0.8 <= app.eye_gap <= 1.3
        looks.add((app.shape, app.ear, app.eye, app.pattern, app.body_color))
    assert len(looks) > 100

    sample = generate_appearance(42)
    try:
        sample.shape = "other"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("Appearance が変更できてしまった")


if __name__ == "__main__":
    test_same_appearance_seed_is_reproducible()
    print("seed42:", generate_appearance(42).to_dict())
    test_appearance_seed_boundaries()
    test_invalid_appearance_seed_rejected()
    test_appearance_invariants_and_variety()
    print("ALL OK")
