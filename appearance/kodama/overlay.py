"""Lab の CreatureOverlay を QPainter 容姿描画へ置き換える試作。

元の kodama_lab/overlay.py と同じ公開インターフェース・行動アニメーション・
alpha マスク同期を維持しつつ、固定 PNG の代わりに appearance_seed 由来の姿を描く。
頭脳パッケージには依存せず、appearance_seed（整数）だけを受け取る。
"""

import math
import time
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QApplication, QWidget

from kodama.appearance import Appearance, generate_appearance
from kodama.qt_draw import OVERLAY_SIZE, draw_creature_qt

MOVING = {"move", "explore", "approach", "flee", "return_nest"}


def _load_fallback_pixmap(asset: Path | None) -> QPixmap:
    """未誕生時やフォールバック用の固定 PNG を読み込む（任意）。"""
    if asset is None or not asset.exists():
        return QPixmap()
    pixmap = (
        QPixmap(str(asset))
        .scaled(
            32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation
        )
        .scaled(
            96, 96, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation
        )
    )
    pixmap.setDevicePixelRatio(1.0)
    return pixmap


class CreatureOverlay(QWidget):
    """appearance_seed の容姿を透明オーバーレイ窓に描画する試作ウィジェット。"""

    clicked = Signal()
    petted = Signal()
    dropped = Signal(str)

    def __init__(
        self,
        appearance_seed: int | None = None,
        fallback_asset: Path | None = None,
    ):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setWindowTitle("KODAMA Lab · Creature")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setFixedSize(OVERLAY_SIZE, OVERLAY_SIZE)

        # 固定 PNG は削除せず、未誕生時・フォールバック用として任意で受け取る
        self.pixmap = _load_fallback_pixmap(fallback_asset)
        self.appearance: Appearance | None = (
            generate_appearance(appearance_seed) if appearance_seed is not None else None
        )

        self.action = "idle"
        self.state: dict = {}
        self.emotion: dict = {}
        self.paused = False
        self.frames = 0
        self.moved = False
        self.start = time.monotonic()
        self.last_pet = 0.0

        primary = QApplication.primaryScreen()
        if primary is not None:
            screen = primary.availableGeometry()
            self.home = QPoint(screen.right() - 220, screen.bottom() - 180)
        else:
            self.home = QPoint(0, 0)
        self.move(self.home)

        self._sync_mask(self._render_frame())

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(33)

    def set_appearance_seed(self, appearance_seed: int) -> None:
        """誕生・復元のタイミングで頭脳から受け取った appearance_seed を適用する。"""
        self.appearance = generate_appearance(appearance_seed)
        self._sync_mask(self._render_frame())
        self.update()

    def start_action(self, intent: dict, view: dict) -> None:
        """頭脳の ActionIntent と表示状態を受け取って新しい行動を開始する。"""
        self.action = intent["action"]
        self.state = view["state"]
        self.emotion = view["emotion"]
        self.frames = 0
        self.moved = False
        self.start = time.monotonic()

    def animate(self) -> None:
        if not self.paused and self.isVisible():
            if self.action in MOVING and self.state.get("alive", True):
                current_screen = self.screen()
                if current_screen is not None:
                    screen = current_screen.availableGeometry()
                    if self.action == "return_nest":
                        dx = max(-3, min(3, self.home.x() - self.x()))
                        dy = max(-3, min(3, self.home.y() - self.y()))
                    else:
                        direction = 1 if (int(self.start) % 2) else -1
                        dx = direction * (4 if self.action == "flee" else 2)
                        dy = 0
                    x = max(screen.left(), min(screen.right() - self.width(), self.x() + dx))
                    y = max(screen.top(), min(screen.bottom() - self.height(), self.y() + dy))
                    self.moved |= (x, y) != (self.x(), self.y())
                    self.move(x, y)
            self.update()

    def _apply_action_transform(self, painter: QPainter, phase: float) -> None:
        """行動・状態・感情に応じた位置・回転・拡縮・不透明度を適用する。"""
        center = OVERLAY_SIZE / 2.0
        bounce = 0 if self.paused else int(math.sin(phase) * (3 if self.action == "play" else 1))
        painter.translate(center, center + bounce)
        if not self.state.get("alive", True):
            painter.rotate(90)
            painter.setOpacity(0.4)
        elif self.action == "sleep":
            painter.rotate(-18)
            painter.scale(1.0, 0.78)
        elif self.action == "eat":
            painter.scale(1.0 + math.sin(phase) * 0.04, 1.0)
        elif self.action == "play":
            painter.rotate(math.sin(phase) * 12)
        elif self.emotion.get("fear", 0) > 0.5:
            painter.translate(int(math.sin(phase * 3) * 2), 0)
        elif self.state.get("fatigue", 0) > 0.75:
            painter.scale(1.0, 0.88)
        elif self.emotion.get("joy", 0) > 0.6:
            painter.translate(0, -abs(math.sin(phase)) * 3)

    def _draw_action_decorations(self, painter: QPainter) -> None:
        """行動に応じた小さな添え物（えさ・眠りの z）を描く。"""
        if self.action == "eat":
            painter.fillRect(78, 80, 12, 6, QColor("#d6af68"))
        if self.action == "sleep":
            painter.setPen(QColor("#729b87"))
            painter.drawText(78, 25, "z")

    def _render_frame(self) -> QPixmap:
        """現在の容姿と行動状態で 1 フレーム分の透明 QPixmap を描画して返す。"""
        frame = QPixmap(self.size())
        frame.fill(Qt.GlobalColor.transparent)
        painter = QPainter(frame)
        elapsed = 0.0 if self.paused else time.monotonic() - self.start
        phase = elapsed * 6.0

        painter.save()
        self._apply_action_transform(painter, phase)
        if self.appearance is not None:
            draw_creature_qt(painter, 0.0, 0.0, self.appearance, t=elapsed)
        elif not self.pixmap.isNull():
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
            painter.drawPixmap(-48, -48, self.pixmap)
        painter.restore()

        self._draw_action_decorations(painter)
        painter.end()
        return frame

    def _sync_mask(self, frame: QPixmap) -> None:
        """動く輪郭と入力領域（クリック透過マスク）を同期する。"""
        region = QRegion(frame.mask())
        if region != self.mask():
            self.setMask(region)

    def paintEvent(self, event) -> None:
        frame = self._render_frame()
        self._sync_mask(frame)
        display = QPainter(self)
        display.drawPixmap(0, 0, frame)
        display.end()
        self.frames += 1

    def mousePressEvent(self, event) -> None:
        self.clicked.emit()

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() and time.monotonic() - self.last_pet > 1:
            self.last_pet = time.monotonic()
            self.petted.emit()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls()[:1]:
                if url.isLocalFile():
                    self.dropped.emit(url.toLocalFile())
        elif event.mimeData().hasText():
            self.dropped.emit("text:" + event.mimeData().text())
