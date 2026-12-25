"""頭脳の行動だけを描画する小さな透明窓。透明部はalphaマスクで除外する。"""

import math
import time
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QApplication, QWidget

ASSET = Path(__file__).resolve().parent / "assets/kodama.png"
MOVING = {"move", "explore", "approach", "flee", "return_nest"}


class CreatureOverlay(QWidget):
    clicked = Signal()
    petted = Signal()
    dropped = Signal(str)

    def __init__(self):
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
        self.setFixedSize(112, 112)
        self.pixmap = (
            QPixmap(str(ASSET))
            .scaled(
                32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation
            )
            .scaled(
                96, 96, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation
            )
        )
        self.pixmap.setDevicePixelRatio(1.0)
        self.setMask(QRegion(self.pixmap.mask()).translated(8, 8))
        self.action = "idle"
        self.state: dict = {}
        self.emotion: dict = {}
        self.paused = False
        self.frames = 0
        self.moved = False
        self.start = time.monotonic()
        self.last_pet = 0.0
        screen = QApplication.primaryScreen().availableGeometry()
        self.home = QPoint(screen.right() - 220, screen.bottom() - 180)
        self.move(self.home)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(33)

    def start_action(self, intent: dict, view: dict) -> None:
        self.action = intent["action"]
        self.state = view["state"]
        self.emotion = view["emotion"]
        self.frames = 0
        self.moved = False
        self.start = time.monotonic()

    def animate(self) -> None:
        if not self.paused and self.isVisible():
            if self.action in MOVING and self.state.get("alive", True):
                screen = self.screen().availableGeometry()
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

    def paintEvent(self, event) -> None:
        frame = QPixmap(self.size())
        frame.fill(Qt.GlobalColor.transparent)
        painter = QPainter(frame)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        phase = (time.monotonic() - self.start) * 6
        bounce = 0 if self.paused else int(math.sin(phase) * (3 if self.action == "play" else 1))
        painter.translate(56, 56 + bounce)
        if not self.state.get("alive", True):
            painter.rotate(90)
            painter.setOpacity(0.4)
        elif self.action == "sleep":
            painter.rotate(-18)
            painter.scale(1, 0.78)
        elif self.action == "eat":
            painter.scale(1 + math.sin(phase) * 0.04, 1)
        elif self.action == "play":
            painter.rotate(math.sin(phase) * 12)
        elif self.emotion.get("fear", 0) > 0.5:
            painter.translate(int(math.sin(phase * 3) * 2), 0)
        elif self.state.get("fatigue", 0) > 0.75:
            painter.scale(1, 0.88)
        elif self.emotion.get("joy", 0) > 0.6:
            painter.translate(0, -abs(math.sin(phase)) * 3)
        painter.drawPixmap(-48, -48, self.pixmap)
        painter.resetTransform()
        if self.action == "eat":
            painter.fillRect(78, 80, 12, 6, QColor("#d6af68"))
        if self.action == "sleep":
            painter.setPen(QColor("#729b87"))
            painter.drawText(78, 25, "z")
        painter.end()
        # 動く輪郭と入力領域も同期する。透明部を古い身体maskで覆わない。
        region = QRegion(frame.mask())
        if region != self.mask():
            self.setMask(region)
        display = QPainter(self)
        display.drawPixmap(0, 0, frame)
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
