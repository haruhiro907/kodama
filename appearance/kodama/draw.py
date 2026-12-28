"""容姿パラメータをtkinter Canvasに描く。OS非依存（Windows/Mac共通）。"""
import math


def draw_creature(canvas, cx, cy, app, t=0.0, base=34):
    """中心(cx, cy)に1体描く。tは時間（ぷるぷる用）。"""
    r = base * app.size
    wob = 1 + app.wobble * math.sin(t * 4)
    rx, ry = r, r
    if app.shape == "tall":
        rx, ry = r * 0.82, r * 1.15
    elif app.shape == "wide":
        rx, ry = r * 1.18, r * 0.85
    elif app.shape == "drop":
        rx, ry = r * 0.95, r * 1.05
    rx *= wob
    ry /= wob

    # 耳・触角（体の後ろに先に描く）
    if app.ear == "round":
        for s in (-1, 1):
            canvas.create_oval(cx + s * rx * 0.75 - 9, cy - ry - 6, cx + s * rx * 0.75 + 9, cy - ry + 12,
                               fill=app.accent_color, outline="")
    elif app.ear == "pointy":
        for s in (-1, 1):
            canvas.create_polygon(cx + s * rx * 0.8, cy - ry * 0.75, cx + s * rx * 0.45, cy - ry * 0.95,
                                  cx + s * rx * 0.85, cy - ry * 1.35, fill=app.accent_color, outline="")
    elif app.ear == "antenna":
        canvas.create_line(cx, cy - ry, cx + 8, cy - ry - 18, fill=app.accent_color, width=3)
        canvas.create_oval(cx + 3, cy - ry - 26, cx + 13, cy - ry - 16, fill=app.accent_color, outline="")

    # 体（dropは上がすぼまる多角形、それ以外は楕円）
    if app.shape == "drop":
        pts = []
        for i in range(24):
            a = i / 24 * 2 * math.pi
            k = 1 - 0.28 * max(0, -math.sin(a))
            pts += [cx + rx * k * math.cos(a), cy + ry * math.sin(a)]
        canvas.create_polygon(pts, fill=app.body_color, outline=app.accent_color, width=2)
    else:
        canvas.create_oval(cx - rx, cy - ry, cx + rx, cy + ry,
                           fill=app.body_color, outline=app.accent_color, width=2)

    # 模様
    if app.pattern == "spots":
        for dx, dy, s in ((-0.45, -0.3, 6), (0.5, 0.15, 5), (-0.15, 0.5, 4)):
            canvas.create_oval(cx + dx * rx - s, cy + dy * ry - s, cx + dx * rx + s, cy + dy * ry + s,
                               fill=app.accent_color, outline="")
    elif app.pattern == "stripe":
        canvas.create_arc(cx - rx, cy - ry, cx + rx, cy + ry, start=200, extent=140,
                          style="arc", outline=app.accent_color, width=5)
    elif app.pattern == "belly":
        canvas.create_oval(cx - rx * 0.55, cy + ry * 0.05, cx + rx * 0.55, cy + ry * 0.9,
                           fill="#ffffff", outline="")

    # 目
    gap = rx * 0.38 * app.eye_gap
    ey = cy - ry * 0.12
    for s in (-1, 1):
        ex = cx + s * gap
        if app.eye == "dot":
            canvas.create_oval(ex - 3, ey - 3, ex + 3, ey + 3, fill="#222222", outline="")
        elif app.eye == "big":
            canvas.create_oval(ex - 7, ey - 8, ex + 7, ey + 8, fill="#ffffff", outline="#222222")
            canvas.create_oval(ex - 3, ey - 3, ex + 3, ey + 3, fill="#222222", outline="")
        elif app.eye == "sleepy":
            canvas.create_arc(ex - 6, ey - 4, ex + 6, ey + 6, start=200, extent=140,
                              style="arc", outline="#222222", width=2)
        elif app.eye == "star":
            canvas.create_text(ex, ey, text="★", fill=app.accent_color, font=("", 13, "bold"))

    # 口
    canvas.create_arc(cx - 7, cy + ry * 0.12, cx + 7, cy + ry * 0.38, start=200, extent=140,
                      style="arc", outline="#222222", width=2)
