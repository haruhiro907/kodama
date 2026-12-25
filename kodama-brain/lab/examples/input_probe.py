"""人工ウィンドウだけで透過・身体クリック・入力フォーカスを実機検査する。"""

import sys

from kodama_lab.overlay import CreatureOverlay
from PySide6.QtCore import QPoint, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton, QWidget

app = QApplication(sys.argv[:1])
panel = QWidget()
panel.setWindowTitle("KODAMA Lab · Input Probe")
panel.setFixedSize(400, 340)
panel.move(250, 250)
status = QLabel("background=0 / body=0", panel)
status.setGeometry(20, 12, 360, 50)
button = QPushButton("Background", panel)
button.setGeometry(100, 80, 112, 112)
field = QLineEdit(panel)
field.setPlaceholderText("Focus probe: type ASCII")
field.setGeometry(60, 220, 280, 35)
counts = [0, 0]


def record(index):
    counts[index] += 1
    status.setText(f"background={counts[0]} / body={counts[1]}")
    if "body_status" in globals():
        body_status.setText(f"body={counts[1]}")


button.clicked.connect(lambda: record(0))
overlay = CreatureOverlay()
overlay.timer.stop()
overlay.move(panel.mapToGlobal(QPoint(100, 80)))
overlay.clicked.connect(lambda: record(1))
overlay.clicked.connect(panel.show)
hide_button = QPushButton("Hide probe panel", panel)
hide_button.setGeometry(100, 285, 200, 40)
hide_button.clicked.connect(panel.hide)
body_status = QLabel("", overlay)
body_status.setGeometry(0, 0, 112, 15)
panel.show()
overlay.show()
QTimer.singleShot(180000, app.quit)
sys.exit(app.exec())
