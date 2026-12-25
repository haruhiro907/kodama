"""ヘッドレスQtで描画と窓属性を検査。実機のクリック透過の代替ではない。"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kodama_lab.overlay import CreatureOverlay
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication


def test_overlay_has_alpha_mask_without_focus_or_fullscreen_input_window():
    app = QApplication.instance() or QApplication([])
    overlay = CreatureOverlay()
    try:
        assert not overlay.pixmap.isNull()
        assert overlay.windowFlags() & Qt.WindowType.FramelessWindowHint
        assert overlay.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
        assert overlay.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        assert overlay.focusPolicy() == Qt.FocusPolicy.NoFocus
        assert overlay.width() == 112
        assert not overlay.mask().isEmpty()
        assert not overlay.mask().contains(overlay.rect().topLeft())
        for action in ["idle", "move", "sleep", "eat", "play"]:
            overlay.action = action
            assert not overlay.grab().isNull()
        overlay.state = dict(alive=False)
        assert not overlay.grab().isNull()
        assert app is not None
    finally:
        overlay.timer.stop()
        overlay.close()
