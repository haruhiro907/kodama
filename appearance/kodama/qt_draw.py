"""容姿パラメータを PySide6 の QPainter で描く試作モジュール。

描画だけを担当し、ウィンドウ管理・タイマー・行動ロジック・overlay組み込みは持たない。
すべての部品は原点 (0, 0) を中心としたローカル座標で描き、
draw_creature_qt が呼び出し元の (cx, cy) へ平行移動して描く。
"""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF

from kodama.appearance import Appearance

# Lab の overlay 窓サイズ（112x112）に合わせて、どの回転角でも見切れない基準半径にする。
# 最大条件: size=1.25, wobble=0.10, shape="tall", ear="pointy"（または "antenna"）
# 中心からの最大距離 ≒ 1.792 * (base_radius * 1.25) ≒ 44.8px（輪郭線を含めても約46px）
# 112x112 の中心(56, 56)から bounce(±3px) と joy(-3px) が重なっても残り約50px以内に収まる。
OVERLAY_SIZE = 112
DEFAULT_BASE_RADIUS = 20.0

_SHAPE_RATIOS: dict[str, tuple[float, float]] = {
    "round": (1.00, 1.00),
    "tall": (0.82, 1.15),
    "wide": (1.18, 0.85),
    "drop": (0.95, 1.05),
}
_DARK_INK = QColor("#222222")
_WHITE = QColor("#ffffff")


def _compute_body_radii(app: Appearance, t: float, base_radius: float) -> tuple[float, float, float]:
    """大きさ・形・ぷるぷる(時間 t)から (基準半径 r, 横半径 rx, 縦半径 ry) を求める。"""
    r = base_radius * app.size
    wob = 1.0 + app.wobble * math.sin(t * 4.0)
    sx, sy = _SHAPE_RATIOS.get(app.shape, (1.00, 1.00))
    rx = r * sx * wob
    ry = r * sy / wob
    return r, rx, ry


def _build_body_path(shape: str, rx: float, ry: float) -> QPainterPath:
    """体の輪郭パスを原点 (0, 0) 中心で作る。"""
    path = QPainterPath()
    if shape == "drop":
        # 上側 (-sin(a) > 0) をすぼませたしずく形
        steps = 36
        for i in range(steps):
            angle = i / steps * 2.0 * math.pi
            taper = 1.0 - 0.28 * max(0.0, -math.sin(angle))
            x = rx * taper * math.cos(angle)
            y = ry * math.sin(angle)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
    else:
        path.addEllipse(QRectF(-rx, -ry, rx * 2.0, ry * 2.0))
    return path


def _draw_ears(painter: QPainter, app: Appearance, r: float, rx: float, ry: float) -> None:
    """耳・触角を体の後ろに描く。大きさは体に比例させて回転時もはみ出さないようにする。"""
    accent = QColor(app.accent_color)
    painter.save()
    if app.ear == "round":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(accent))
        ear_r = r * 0.24
        for side in (-1.0, 1.0):
            ex = side * rx * 0.72
            ey = -ry * 0.88
            painter.drawEllipse(QPointF(ex, ey), ear_r, ear_r)
    elif app.ear == "pointy":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(accent))
        for side in (-1.0, 1.0):
            poly = QPolygonF(
                [
                    QPointF(side * rx * 0.78, -ry * 0.70),
                    QPointF(side * rx * 0.40, -ry * 0.92),
                    QPointF(side * rx * 0.82, -ry * 1.32),
                ]
            )
            painter.drawPolygon(poly)
    elif app.ear == "antenna":
        stem_pen = QPen(accent, max(1.5, r * 0.09))
        stem_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(stem_pen)
        tip_x = r * 0.24
        tip_y = -ry - r * 0.36
        painter.drawLine(QPointF(0.0, -ry * 0.95), QPointF(tip_x, tip_y))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(accent))
        ball_r = r * 0.11
        painter.drawEllipse(QPointF(tip_x, tip_y), ball_r, ball_r)
    painter.restore()


def _draw_body(
    painter: QPainter, app: Appearance, body_path: QPainterPath, r: float
) -> None:
    """体の塗りと輪郭線を描く。"""
    painter.save()
    outline = QPen(QColor(app.accent_color), max(1.5, r * 0.06))
    outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(outline)
    painter.setBrush(QBrush(QColor(app.body_color)))
    painter.drawPath(body_path)
    painter.restore()


def _draw_pattern(
    painter: QPainter,
    app: Appearance,
    body_path: QPainterPath,
    r: float,
    rx: float,
    ry: float,
) -> None:
    """模様を体の輪郭でクリップして描く（輪郭の外にはみ出さない）。"""
    if app.pattern == "plain":
        return
    accent = QColor(app.accent_color)
    painter.save()
    painter.setClipPath(body_path)
    if app.pattern == "spots":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(accent))
        for dx, dy, ratio in ((-0.45, -0.30, 0.18), (0.50, 0.15, 0.15), (-0.15, 0.50, 0.12)):
            spot_r = r * ratio
            painter.drawEllipse(QPointF(dx * rx, dy * ry), spot_r, spot_r)
    elif app.pattern == "stripe":
        stripe_pen = QPen(accent, max(2.0, r * 0.16))
        stripe_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(stripe_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        arc_rect = QRectF(-rx * 0.96, -ry * 0.96, rx * 1.92, ry * 1.92)
        # Qt の角度は 1/16 度単位（0°=3時方向、反時計回りが正）
        painter.drawArc(arc_rect, 200 * 16, 140 * 16)
    elif app.pattern == "belly":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(_WHITE))
        belly_rect = QRectF(-rx * 0.55, ry * 0.05, rx * 1.10, ry * 0.85)
        painter.drawEllipse(belly_rect)
    painter.restore()


def _star_polygon(cx: float, cy: float, outer_r: float, inner_r: float) -> QPolygonF:
    """OSフォント差が出ないよう、星形の目を多角形として作る。"""
    points = []
    for i in range(10):
        angle = -math.pi / 2.0 + i * (math.pi / 5.0)
        radius = outer_r if i % 2 == 0 else inner_r
        points.append(QPointF(cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return QPolygonF(points)


def _draw_eyes(painter: QPainter, app: Appearance, r: float, rx: float, ry: float) -> None:
    """目の形と間隔を描き分ける。"""
    gap = rx * 0.38 * app.eye_gap
    ey = -ry * 0.12
    accent = QColor(app.accent_color)
    painter.save()
    for side in (-1.0, 1.0):
        ex = side * gap
        if app.eye == "dot":
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(_DARK_INK))
            dot_r = max(1.5, r * 0.10)
            painter.drawEllipse(QPointF(ex, ey), dot_r, dot_r)
        elif app.eye == "big":
            painter.setPen(QPen(_DARK_INK, max(1.0, r * 0.04)))
            painter.setBrush(QBrush(_WHITE))
            painter.drawEllipse(QPointF(ex, ey), r * 0.21, r * 0.24)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(_DARK_INK))
            pupil_r = max(1.5, r * 0.10)
            painter.drawEllipse(QPointF(ex, ey), pupil_r, pupil_r)
        elif app.eye == "sleepy":
            lid_pen = QPen(_DARK_INK, max(1.5, r * 0.06))
            lid_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(lid_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            eye_w = r * 0.36
            eye_h = r * 0.26
            painter.drawArc(QRectF(ex - eye_w / 2.0, ey - eye_h / 2.0, eye_w, eye_h), 200 * 16, 140 * 16)
        elif app.eye == "star":
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(accent))
            painter.drawPolygon(_star_polygon(ex, ey, r * 0.22, r * 0.10))
    painter.restore()


def _draw_mouth(painter: QPainter, r: float, ry: float) -> None:
    """口（小さな弧）を描く。"""
    painter.save()
    mouth_pen = QPen(_DARK_INK, max(1.5, r * 0.06))
    mouth_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(mouth_pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    mouth_w = r * 0.42
    mouth_h = r * 0.26
    mouth_rect = QRectF(-mouth_w / 2.0, ry * 0.12, mouth_w, mouth_h)
    painter.drawArc(mouth_rect, 200 * 16, 140 * 16)
    painter.restore()


def draw_creature_qt(
    painter: QPainter,
    cx: float,
    cy: float,
    app: Appearance,
    t: float = 0.0,
    base_radius: float = DEFAULT_BASE_RADIUS,
) -> None:
    """中心 (cx, cy) に容姿パラメータ app の1体を QPainter で描く。

    t は経過時間（ぷるぷる用）。base_radius の既定値は 112x112 枠内で
    どの回転角でも見切れないよう調整してある。
    """
    r, rx, ry = _compute_body_radii(app, t, base_radius)
    body_path = _build_body_path(app.shape, rx, ry)

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.translate(cx, cy)
    _draw_ears(painter, app, r, rx, ry)
    _draw_body(painter, app, body_path, r)
    _draw_pattern(painter, app, body_path, r, rx, ry)
    _draw_eyes(painter, app, r, rx, ry)
    _draw_mouth(painter, r, ry)
    painter.restore()
