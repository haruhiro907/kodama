"""ヘッドレス Qt（offscreen）で容姿描画の再現性と overlay 試作を検証する。

注意:
- 実機（Windows / Mac）のクリック透過・見た目確認の代替ではない。
- Lab の test_overlay.py にある pixmap 検査の扱い（案A/B/C）は未決定のため、
  ここでは「未指定時は空」「fallback_asset 指定時は使用」という試作仕様だけを検査する。
"""

import math
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from kodama.appearance import EARS, EYES, PATTERNS, SHAPES, Appearance, generate_appearance
from kodama.overlay import CreatureOverlay
from kodama.qt_draw import OVERLAY_SIZE, draw_creature_qt


def _get_app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _render_appearance(app: Appearance, *, t: float = 0.0, angle: float = 0.0) -> QImage:
    image = QImage(OVERLAY_SIZE, OVERLAY_SIZE, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    if angle:
        center = OVERLAY_SIZE / 2.0
        painter.translate(center, center)
        painter.rotate(angle)
        draw_creature_qt(painter, 0.0, 0.0, app, t=t)
    else:
        draw_creature_qt(painter, OVERLAY_SIZE / 2.0, OVERLAY_SIZE / 2.0, app, t=t)
    painter.end()
    return image


def _edge_has_visible_pixel(image: QImage) -> bool:
    last = OVERLAY_SIZE - 1
    for i in range(OVERLAY_SIZE):
        if (
            image.pixelColor(i, 0).alpha() > 0
            or image.pixelColor(i, last).alpha() > 0
            or image.pixelColor(0, i).alpha() > 0
            or image.pixelColor(last, i).alpha() > 0
        ):
            return True
    return False


def test_same_appearance_seed_renders_identical_image():
    _get_app()
    for seed in (42, 2027):
        for angle in (0.0, -18.0, 90.0):
            img_a = _render_appearance(generate_appearance(seed), t=0.25, angle=angle)
            img_b = _render_appearance(generate_appearance(seed), t=0.25, angle=angle)
            assert img_a == img_b, f"seed={seed}, angle={angle} で描画結果が一致しない"


def test_different_appearance_seeds_render_distinct_images():
    _get_app()
    samples = [_render_appearance(generate_appearance(seed)) for seed in (1, 42, 2027)]
    assert samples[0] != samples[1]
    assert samples[1] != samples[2]


def test_all_parts_fit_inside_overlay_bounds_under_rotation():
    _get_app()
    # sin(t * 4) が +1 / -1 になる時刻で最大のぷるぷる変形を検査する
    extreme_times = (math.pi / 8.0, 3.0 * math.pi / 8.0)
    angles = (0.0, -18.0, 12.0, 45.0, 90.0)
    for shape in SHAPES:
        for ear in EARS:
            for eye in EYES:
                for pattern in PATTERNS:
                    app = Appearance(
                        appearance_seed=0,
                        body_color="#f4a261",
                        accent_color="#386641",
                        shape=shape,
                        ear=ear,
                        eye=eye,
                        pattern=pattern,
                        size=1.25,
                        wobble=0.10,
                        eye_gap=1.3,
                    )
                    for t in extreme_times:
                        for angle in angles:
                            img = _render_appearance(app, t=t, angle=angle)
                            assert not _edge_has_visible_pixel(img), (
                                f"枠外へはみ出した: {shape=} {ear=} {eye=} {pattern=} "
                                f"{t=:.3f} {angle=}"
                            )


def test_overlay_window_attributes_and_alpha_mask():
    _get_app()
    overlay = CreatureOverlay(appearance_seed=42)
    try:
        assert overlay.appearance == generate_appearance(42)
        assert overlay.windowFlags() & Qt.WindowType.FramelessWindowHint
        assert overlay.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
        assert overlay.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        assert overlay.focusPolicy() == Qt.FocusPolicy.NoFocus
        assert overlay.width() == OVERLAY_SIZE
        assert overlay.height() == OVERLAY_SIZE
        assert not overlay.mask().isEmpty()
        assert not overlay.mask().contains(overlay.rect().topLeft())

        for action in (
            "idle",
            "move",
            "sleep",
            "eat",
            "play",
            "approach",
            "flee",
            "return_nest",
        ):
            overlay.action = action
            overlay.state = {"alive": True}
            overlay.emotion = {}
            assert not overlay.grab().isNull()
            assert not overlay.mask().isEmpty()

        overlay.action = "idle"
        overlay.emotion = {"fear": 0.8}
        assert not overlay.grab().isNull()
        overlay.emotion = {"joy": 0.8}
        assert not overlay.grab().isNull()
        overlay.emotion = {}
        overlay.state = {"alive": True, "fatigue": 0.9}
        assert not overlay.grab().isNull()

        overlay.state = {"alive": False}
        assert not overlay.grab().isNull()
        assert not overlay.mask().isEmpty()
    finally:
        overlay.timer.stop()
        overlay.close()


def test_overlay_restore_with_same_seed_matches_pixels():
    _get_app()
    first = CreatureOverlay(appearance_seed=2027)
    restored = CreatureOverlay()
    try:
        first.paused = True
        restored.paused = True
        restored.set_appearance_seed(2027)
        assert first.appearance == restored.appearance
        assert first._render_frame().toImage() == restored._render_frame().toImage()
    finally:
        first.timer.stop()
        first.close()
        restored.timer.stop()
        restored.close()


def test_overlay_without_seed_or_fallback_is_empty():
    _get_app()
    overlay = CreatureOverlay()
    try:
        assert overlay.appearance is None
        assert overlay.pixmap.isNull()
        assert overlay.mask().isEmpty()
    finally:
        overlay.timer.stop()
        overlay.close()


def test_overlay_uses_optional_fallback_png_until_seed_set(tmp_path: Path):
    _get_app()
    png_path = tmp_path / "fallback.png"
    sample = QImage(32, 32, QImage.Format.Format_ARGB32_Premultiplied)
    sample.fill(Qt.GlobalColor.transparent)
    painter = QPainter(sample)
    painter.fillRect(8, 8, 16, 16, QColor("#729b87"))
    painter.end()
    assert sample.save(str(png_path))

    overlay = CreatureOverlay(fallback_asset=png_path)
    try:
        overlay.paused = True
        assert overlay.appearance is None
        assert not overlay.pixmap.isNull()
        assert not overlay.mask().isEmpty()
        fallback_frame = overlay._render_frame().toImage()

        overlay.set_appearance_seed(42)
        assert overlay.appearance == generate_appearance(42)
        generated_frame = overlay._render_frame().toImage()
        assert generated_frame != fallback_frame
        assert not overlay.mask().isEmpty()
    finally:
        overlay.timer.stop()
        overlay.close()
