"""appearance_seed ごとの容姿を暗色・明色の背景で並べて確認用 PNG を出力するスクリプト。

実行例（appearance/ ディレクトリで）:
    python3 preview_sheet.py
    python3 preview_sheet.py --out preview.png
    python3 preview_sheet.py --seeds 1 2 42 2027 --theme dark
"""

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPen

from kodama.appearance import generate_appearance
from kodama.qt_draw import OVERLAY_SIZE, draw_creature_qt

DEFAULT_SEEDS = [1, 2, 3, 4, 5, 7, 9, 11, 14, 17, 42, 2027]

COLS = 4
CELL_W = 160
CELL_H = 152
PAD_X = 24
PAD_TOP = 44
PAD_BOTTOM = 20
SCALE = 2  # 高解像度でくっきり確認できるよう 2 倍でラスタライズ

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "label": "Dark background (#20242c)",
        "bg": "#20242c",
        "frame": "#39414f",
        "text": "#e6edf3",
        "sub": "#9aa6b8",
    },
    "light": {
        "label": "Light background (#f4f1e9 · KODAMA Lab)",
        "bg": "#f4f1e9",
        "frame": "#cfd6c9",
        "text": "#243a31",
        "sub": "#5b6e64",
    },
}


def _draw_section(
    painter: QPainter,
    seeds: list[int],
    theme_name: str,
    y_offset: int,
    width: int,
) -> int:
    """1テーマ分（暗色 or 明色）のグリッドを描き、セクション高さを返す。"""
    theme = THEMES[theme_name]
    rows = (len(seeds) + COLS - 1) // COLS
    height = PAD_TOP + rows * CELL_H + PAD_BOTTOM

    painter.fillRect(0, y_offset, width, height, QColor(theme["bg"]))

    title_font = QFont("Sans Serif", 12)
    title_font.setBold(True)
    painter.setFont(title_font)
    painter.setPen(QColor(theme["text"]))
    painter.drawText(
        QRectF(PAD_X, y_offset + 12, width - PAD_X * 2, 24),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        f"{theme['label']}  —  112x112 frame",
    )

    label_font = QFont("Sans Serif", 9)
    label_font.setBold(False)
    frame_pen = QPen(QColor(theme["frame"]), 1.0, Qt.PenStyle.DashLine)

    for idx, seed in enumerate(seeds):
        col = idx % COLS
        row = idx // COLS
        cell_x = PAD_X + col * CELL_W
        cell_y = y_offset + PAD_TOP + row * CELL_H

        box_x = cell_x + (CELL_W - OVERLAY_SIZE) / 2.0
        box_y = cell_y + 4.0
        painter.setPen(frame_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(box_x, box_y, OVERLAY_SIZE, OVERLAY_SIZE), 6, 6)

        app = generate_appearance(seed)
        draw_creature_qt(
            painter,
            box_x + OVERLAY_SIZE / 2.0,
            box_y + OVERLAY_SIZE / 2.0,
            app,
            t=0.0,
        )

        painter.setFont(label_font)
        painter.setPen(QColor(theme["text"]))
        painter.drawText(
            QRectF(cell_x, box_y + OVERLAY_SIZE + 4, CELL_W, 20),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            f"appearance_seed: {seed}",
        )

    return height


def render_preview(seeds: list[int], theme: str, output_path: Path) -> None:
    """指定された seeds と theme で確認用 PNG を保存する。"""
    theme_names = ["dark", "light"] if theme == "both" else [theme]
    rows = (len(seeds) + COLS - 1) // COLS
    width = PAD_X * 2 + COLS * CELL_W
    section_height = PAD_TOP + rows * CELL_H + PAD_BOTTOM
    total_height = section_height * len(theme_names)

    image = QImage(width * SCALE, total_height * SCALE, QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(float(SCALE))
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    y_offset = 0
    for name in theme_names:
        y_offset += _draw_section(painter, seeds, name, y_offset, width)

    painter.end()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(output_path)):
        raise RuntimeError(f"画像の保存に失敗しました: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="容姿確認用の PNG 一覧を生成する")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("preview_sheet.png"),
        help="出力 PNG パス（既定: preview_sheet.png）",
    )
    parser.add_argument(
        "--theme",
        choices=("both", "dark", "light"),
        default="both",
        help="背景テーマ（既定: both で上下に暗色・明色を描画）",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=DEFAULT_SEEDS,
        help="表示する appearance_seed の一覧",
    )
    args = parser.parse_args()

    _app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    render_preview(args.seeds, args.theme, args.out)
    print(f"Saved: {args.out.resolve()} ({len(args.seeds)} creatures, theme={args.theme})")


if __name__ == "__main__":
    main()
