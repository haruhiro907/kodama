"""実機研究パネルと非同期ホスト。描画と1Hz認知を別々に動かす。"""

import argparse
import json
import sys
import time
from collections import deque
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from kodama_lab.overlay import ASSET, CreatureOverlay
from kodama_lab.session import PROFILES, HostSession


class Bridge(QObject):
    completed = Signal(object)


class LabWindow(QMainWindow):
    def __init__(self, args: argparse.Namespace):
        super().__init__()
        self.args = args
        self.session: HostSession | None = None
        self.pending: dict | None = None
        self.busy = False
        self.commands: deque[tuple[Callable[[], Any], str]] = deque(maxlen=16)
        self.active_future: Future[Any] | None = None
        self.active_label = ""
        self.paused = False
        self.action_start = 0.0
        self.real_start = time.monotonic()
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.bridge = Bridge()
        self.bridge.completed.connect(self.finish)
        self.overlay = CreatureOverlay()
        self.overlay.clicked.connect(self.creature_click)
        self.overlay.petted.connect(lambda: self.interact(care=0.4))
        self.overlay.dropped.connect(self.drop)
        self.setWindowTitle("KODAMA Lab · 育成と観察")
        self.resize(740, 720)
        self.setStyleSheet(
            "QMainWindow,QWidget{background:#f4f1e9;color:#243a31;font-size:13px;} QPushButton{background:#dce6d5;padding:7px;border-radius:5px;} QPlainTextEdit,QLineEdit{background:#fffdf8;border:1px solid #c8d4c2;padding:6px;} QProgressBar{border:0;background:#e0e4d8;height:12px;} QProgressBar::chunk{background:#69906a;} QTabWidget::pane{border:0;}"
        )
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        title = QLabel("KODAMA  /  LIFE OBSERVATORY")
        title.setStyleSheet("font-size:22px;font-weight:600;padding:8px;")
        layout.addWidget(title)
        self.status = QLabel("新しい個体の誕生、または本人の保存データの復元を選択してください。")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.model = QComboBox()
        self.model.addItems(list(PROFILES))
        self.model.setCurrentText(args.profile)
        row.addWidget(self.model)
        for label, callback in [
            ("新しい個体を誕生", lambda: self.start(True)),
            ("本人を復元", lambda: self.start(False)),
            ("保存", self.save),
            ("一時停止", self.pause),
            ("非表示", self.hide_creature),
            ("安全に終了", self.shutdown),
        ]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        life = QWidget()
        life_layout = QVBoxLayout(life)
        self.tabs.addTab(life, "いのち")
        self.identity = QLabel("まだ個体はいません")
        self.identity.setWordWrap(True)
        life_layout.addWidget(self.identity)
        self.bars = {}
        for key, label in [
            ("energy", "エネルギー"),
            ("hunger", "空腹"),
            ("fatigue", "疲労"),
            ("boredom", "退屈"),
            ("stress", "ストレス"),
            ("health", "健康"),
            ("trust", "信頼"),
            ("curiosity", "好奇心"),
        ]:
            line = QHBoxLayout()
            line.addWidget(QLabel(label))
            bar = QProgressBar()
            bar.setRange(0, 100)
            line.addWidget(bar)
            life_layout.addLayout(line)
            self.bars[key] = bar
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        life_layout.addWidget(self.summary)
        controls = QHBoxLayout()
        life_layout.addLayout(controls)
        for label, kw in [
            ("撫でる", dict(care=0.5)),
            ("遊びに誘う", dict(care=0.7)),
            ("褒める", dict(approval=1.0)),
            ("否定的反応", dict(approval=-1.0)),
        ]:
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, k=kw: self.interact(**k))
            controls.addWidget(button)
        self.food = QCheckBox("仮想栄養の供給（文章の読書とは独立）")
        self.food.setChecked(True)
        self.food.toggled.connect(self.set_food)
        life_layout.addWidget(self.food)
        nest_controls = QHBoxLayout()
        life_layout.addLayout(nest_controls)
        for label, callback in [
            ("巣を選択", self.pick_nest),
            ("静かに休ませる/戻す", self.rest),
            ("移動を元に戻す", self.undo_move),
        ]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            nest_controls.addWidget(button)
        tidy = QCheckBox("自分の排泄物の整理を許可")
        tidy.toggled.connect(
            lambda enabled: (
                self.submit(lambda: setattr(self.session, "allow_tidy", enabled), "tidy")
                if self.session
                else None
            )
        )
        nest_controls.addWidget(tidy)
        self.talk = QLineEdit()
        self.talk.setPlaceholderText("話しかける文字列（意味は事前登録されていません）")
        self.talk.returnPressed.connect(self.send_talk)
        life_layout.addWidget(self.talk)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText(
            "学習させたい文章を入力・貼り付け。原文は統計ログに残しません。"
        )
        self.text.setMaximumHeight(90)
        life_layout.addWidget(self.text)
        reading = QHBoxLayout()
        life_layout.addLayout(reading)
        for label, callback in [
            ("この文章を読ませる", self.read_text),
            ("ファイルを選択", self.pick_file),
            ("探索フォルダを許可", self.pick_folder),
            ("探索許可を取消", self.revoke_folder),
        ]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            reading.addWidget(button)
        self.details = {}
        for label in ["判断", "学習"]:
            text = QPlainTextEdit()
            text.setReadOnly(True)
            self.details[label] = text
            self.tabs.addTab(text, label)
        notes = QWidget()
        note_layout = QVBoxLayout(notes)
        self.tabs.addTab(notes, "観察")
        note_layout.addWidget(
            QLabel("観察分類は個体へのfeedbackとは別に記録し、学習には渡しません。")
        )
        for key, label in [
            ("natural", "自然だった"),
            ("unnatural", "不自然だった"),
            ("interesting", "面白かった"),
            ("unexpected", "予想外だった"),
            ("understanding_seemed", "理解したように見えた"),
            ("interrupted", "中断した"),
            ("stuck", "動かなくなった"),
        ]:
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, k=key: self.observe_note(k))
            note_layout.addWidget(button)
        self.tray = QSystemTrayIcon(QIcon(str(ASSET)), self)
        menu = QMenu()
        for label, callback in [
            ("観察パネル", self.show),
            ("一時停止/再開", self.pause),
            ("表示/非表示", self.hide_creature),
            ("終了", self.shutdown),
        ]:
            action = QAction(label, self)
            action.triggered.connect(callback)
            menu.addAction(action)
        self.tray.setContextMenu(menu)
        self.tray.show()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.cycle)
        self.timer.start(100)
        self.paused_at = 0.0
        self.shutting_down = False
        self.overlay.show()
        if args.new or (args.directory / "registry.json").exists():
            QTimer.singleShot(100, lambda: self.start(args.new))
        if args.smoke_seconds:
            QTimer.singleShot(int(args.smoke_seconds * 1000), self.shutdown)

    def current(self) -> HostSession:
        """誕生済みのホストだけをUI操作に渡す。"""
        if self.session is None:
            raise ValueError("個体がまだいません")
        return self.session

    def submit(self, operation: Callable[[], Any], label: str) -> bool:
        if self.shutting_down:
            return False
        if self.busy:
            if label not in ["begin", "end"] and len(self.commands) < 16:
                self.commands.append((operation, label))
                return True
            self.status.setText("処理中です。入力は保持しています。")
            return False
        self.busy = True
        future = self.worker.submit(operation)
        self.active_future, self.active_label = future, label

        def done(result):
            try:
                value = result.result()
                self.bridge.completed.emit((label, value, None))
            except Exception as error:
                self.bridge.completed.emit((label, None, type(error).__name__))

        future.add_done_callback(done)
        return True

    def start(self, new: bool) -> None:
        if self.session or self.busy:
            self.status.setText(
                "生活中の個体を上書きしません。別の保存領域で新生を作成してください。"
            )
            return
        profile = self.model.currentText()
        self.submit(
            lambda: HostSession(
                self.args.directory,
                new=new,
                profile=profile,
                seed=self.args.seed,
                domain=self.args.domain,
                short_life=self.args.short_life,
            ),
            "start",
        )

    def finish(self, result: tuple) -> None:
        label, value, error = result
        if label == "shutdown":
            QApplication.quit()
            return
        if self.shutting_down:
            return
        self.busy = False
        if error:
            self.paused = True
            self.overlay.paused = True
            self.status.setText(
                f"停止しました: {error}。保存済み個体は保持しています。再実行で本人を復元してください。"
            )
            return
        if label == "start":
            self.session = value
            self.model.setEnabled(False)
            self.food.setChecked(value.food)
            self.refresh(value.view)
        elif label == "begin":
            self.pending = value
            if value:
                self.action_start = time.monotonic()
                self.overlay.start_action(value, self.current().view)
                self.refresh(self.current().view)
        elif label == "end":
            self.pending = None
            self.refresh(value)
        elif isinstance(value, dict) and "state" in value:
            self.refresh(value)
        self.status.setText("一時停止中" if self.paused else "生活中 · 実機観測 / 原文ログなし")
        if self.commands:
            operation, label = self.commands.popleft()
            self.submit(operation, label)

    def refresh(self, view: dict) -> None:
        state = view["state"]
        cognition = view["cognition"]
        trace = view["executive"]["trace"]
        for key, bar in self.bars.items():
            bar.setValue(int(state[key] * 100))
        self.overlay.state = state
        self.overlay.emotion = view["emotion"]
        self.identity.setText(
            f"{cognition['life']['instance_id']}\n{cognition['life']['phase']} / {self.current().metadata['domain']} / {self.current().metadata['profile']} / 頭脳 {view['engine_version']}\n誕生 {self.current().metadata['born_at']} / 初期語彙 {self.current().metadata['initial']['vocabulary']} / 保存済み"
        )
        self.summary.setText(
            f"年齢 {state['age']:.0f} 仮想秒 / 実行中 {self.overlay.action} / 目的 {trace['goal'] or cognition['goal'] or '—'} / Drive {view['drive']:.4f}\n語彙 {cognition['vocabulary']} / 経験 {cognition['experience_memories']} / 学習観測 {cognition['action_learning_observations']} / 共起 {view['graph_edges']}\n頭脳ピークRSS {view['peak_rss_bytes'] / 1e6:.1f}MB / 実時間 {(time.monotonic() - self.real_start):.0f}秒 / 時間倍率 ×{self.args.speed}"
        )
        self.details["判断"].setPlainText(
            json.dumps(
                dict(explanation=view["explanation"], executive=view["executive"]),
                ensure_ascii=False,
                indent=2,
            )
        )
        self.details["学習"].setPlainText(
            json.dumps(
                dict(
                    cognition=cognition,
                    learner_norm=view["learner_norm"],
                    nominal_mse=view["nominal_mse"],
                    learned_mse=view["learned_mse"],
                    reward=view["reward"],
                    emotion=view["emotion"],
                ),
                ensure_ascii=False,
                indent=2,
            )
        )

    def cycle(self) -> None:
        if not self.session or self.busy or self.paused or self.shutting_down:
            return
        if self.pending:
            if (time.monotonic() - self.action_start) * self.args.speed >= self.pending["duration"]:
                self.submit(
                    lambda: self.current().complete(
                        rendered=self.overlay.frames > 0,
                        moved=self.overlay.moved,
                        arrived=(self.overlay.pos() - self.overlay.home).manhattanLength() <= 3,
                    ),
                    "end",
                )
        elif self.current().view["state"]["alive"]:
            self.submit(self.current().begin, "begin")

    def pause(self) -> None:
        self.paused = not self.paused
        self.overlay.paused = self.paused
        if self.paused:
            self.paused_at = time.monotonic()
        elif self.paused_at:
            self.action_start += time.monotonic() - self.paused_at
        self.status.setText(
            "一時停止中 · 年齢は進みません" if self.paused else "生活を再開しました"
        )

    def hide_creature(self) -> None:
        if self.overlay.isVisible():
            self.overlay.hide()
            if not self.paused:
                self.pause()
        else:
            self.overlay.show()

    def interact(self, **kwargs) -> None:
        if self.session:
            self.submit(lambda: self.current().interact(**kwargs), "interact")

    def creature_click(self) -> None:
        self.show()
        self.interact(care=0.1)

    def send_talk(self) -> None:
        text = self.talk.text()
        if self.session and self.submit(lambda: self.current().interact(text=text), "interact"):
            self.talk.clear()

    def read_text(self) -> None:
        if self.session:
            text = self.text.toPlainText()
            if self.submit(lambda: self.current().read_text(text), "read"):
                self.text.clear()

    def drop(self, value: str) -> None:
        if not self.session:
            return

        def read():
            text = (
                value[5:]
                if value.startswith("text:")
                else self.current().gateway.read_text(
                    Path(value), selected=True, tick=self.current().view["state"]["tick"]
                )
            )
            return self.current().read_text(text)

        self.submit(read, "read")

    def pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "明示的に読む文章", str(Path.home()), "Text (*.txt *.md *.py *.json)"
        )
        if path:
            self.drop(path)

    def pick_folder(self) -> None:
        if not self.session:
            return
        path = QFileDialog.getExistingDirectory(self, "このフォルダ直下だけを探索許可")
        if path:
            self.submit(lambda: self.current().gateway.allow_folder(Path(path)), "folder")

    def revoke_folder(self) -> None:
        if self.session:
            self.submit(lambda: setattr(self.current().gateway, "library", None), "folder")

    def pick_nest(self) -> None:
        if self.session:
            path = QFileDialog.getExistingDirectory(
                self, "専用Nestを選択（任意の既存ファイルは操作しません）"
            )
            if path:
                self.submit(lambda: self.current().select_nest(Path(path)), "nest")

    def rest(self) -> None:
        if self.session:
            self.submit(self.current().rest, "quiet")

    def undo_move(self) -> None:
        if self.session:
            self.submit(self.current().gateway.undo_move, "undo")

    def set_food(self, enabled: bool) -> None:
        if self.session:
            self.submit(lambda: setattr(self.session, "food", enabled), "food")

    def observe_note(self, category: str) -> None:
        if self.session:
            self.submit(lambda: self.current().note(category), "note")

    def save(self) -> None:
        if self.session:
            self.submit(self.current().save, "save")

    def shutdown(self) -> None:
        if self.shutting_down:
            return
        self.shutting_down = True
        self.timer.stop()
        self.overlay.timer.stop()
        self.overlay.hide()
        self.tray.hide()

        def close():
            session = self.session
            if session is None and self.active_future and self.active_label == "start":
                try:
                    session = self.active_future.result()
                except Exception:
                    pass
            if session:
                session.close()

        future = self.worker.submit(close)
        future.add_done_callback(
            lambda result: self.bridge.completed.emit(("shutdown", None, None))
        )
        self.worker.shutdown(wait=False)

    def closeEvent(self, event) -> None:
        event.ignore()
        self.hide()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--directory", type=Path, default=Path(__file__).resolve().parents[2] / ".private/live"
    )
    parser.add_argument("--new", action="store_true")
    parser.add_argument("--profile", choices=list(PROFILES), default="KCE-5")
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--domain", choices=["live", "research"], default="live")
    parser.add_argument("--short-life", action="store_true")
    parser.add_argument("--speed", type=float, choices=[1, 4, 16], default=1)
    parser.add_argument("--smoke-seconds", type=float, default=0)
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("KODAMA Lab")
    app.setQuitOnLastWindowClosed(False)
    window = LabWindow(args)
    window.show()
    # 長いイベントループの休止（OS sleep等）を検出して実時間を代謝へ加算しない。
    last = [time.monotonic()]

    def watchdog():
        current = time.monotonic()
        if current - last[0] > 5 and not window.paused:
            window.pause()
            window.status.setText("OS休止/長い停止を検出。一時停止し、経過時間は加算しません。")
        last[0] = current

    guard = QTimer()
    guard.timeout.connect(watchdog)
    guard.start(1000)
    app.aboutToQuit.connect(lambda: window.worker.shutdown(wait=True))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
