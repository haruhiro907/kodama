"""
KODAMA Sprint 1 demo (Windows)
==============================
An amoeba-like artificial life form walks on a transparent desktop
layer. It chooses actions by itself (Utility AI + Q learning), learns
words only from books it reads (character n-gram), and its internal
state is visualised live: state bars, action scores, and a history
graph that updates every second.

Run:  py main.py
  - left-click creature  : praise (+1)
  - right-click creature : scold  (-1)
  - B (cursor on creature): place a book (it may choose to read)
  - S (cursor on creature): save (hibernate) to life_save.json
  - double-click creature: exit (auto-saves)

If life_save.json exists, the same individual resumes.
Delete it to be born again with a new seed.
"""
import ctypes
import math
import os
import random
import sys
import time
import tkinter as tk
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kodama.life import Life
from kodama.brain import ACTIONS

if sys.platform != "win32":
    print("This demo is for Windows only.")
    raise SystemExit(1)

user32 = ctypes.windll.user32
try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
TRANSPARENT_COLOR = "magenta"
HERE = os.path.dirname(os.path.abspath(__file__))
SAVE_PATH = os.path.join(HERE, "life_save.json")
BOOK_PATH = os.path.join(HERE, "book.txt")


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def cursor_pos():
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


class App:
    def __init__(self):
        if os.path.exists(SAVE_PATH):
            self.life = Life.load(SAVE_PATH)
        else:
            self.life = Life()
        self.R = int(34 * self.life.appearance["size"])

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", TRANSPARENT_COLOR)
        self.W = self.root.winfo_screenwidth()
        self.H = self.root.winfo_screenheight()
        self.root.geometry(f"{self.W}x{self.H}+0+0")
        self.root.configure(bg=TRANSPARENT_COLOR)
        self.canvas = tk.Canvas(self.root, width=self.W, height=self.H,
                                bg=TRANSPARENT_COLOR, highlightthickness=0)
        self.canvas.pack()

        # --- territory (bottom-right): the land it is given ---
        tw, th = 460, 320
        self.territory = (self.W - tw - 24, self.H - th - 72,
                          self.W - 24, self.H - 72)
        x0, y0, x1, y1 = self.territory
        self.canvas.create_rectangle(x0, y0, x1, y1, outline="#3a7d44",
                                     width=3, dash=(8, 5))
        self.canvas.create_text(x0 + 10, y0 + 14, anchor="w",
                                text="なわばり", fill="#3a7d44",
                                font=("Segoe UI", 11, "bold"))
        self.bed = (x1 - 65, y1 - 38)
        self.canvas.create_oval(x1 - 110, y1 - 60, x1 - 20, y1 - 16,
                                fill="#cfe8d2", outline="#3a7d44", width=2)
        self.canvas.create_text(*self.bed, text="寝床", fill="#3a7d44",
                                font=("Segoe UI", 10))
        self.book_pos = (x0 + 60, y1 - 45)
        self.canvas.create_rectangle(
            self.book_pos[0] - 22, self.book_pos[1] - 16,
            self.book_pos[0] + 22, self.book_pos[1] + 16,
            fill="#f2d492", outline="#8a6d2f", width=2)
        self.canvas.create_text(*self.book_pos, text="本", fill="#8a6d2f",
                                font=("Segoe UI", 10, "bold"))
        self.icons = []
        for i in range(6):
            ix, iy = x0 + 40 + i * 34, y0 + 55
            rect = self.canvas.create_rectangle(
                ix - 12, iy - 12, ix + 12, iy + 12,
                fill="#bcd7f0", outline="#4a6b8a", width=2)
            self.icons.append([rect, ix, iy])

        # --- creature state ---
        self.x, self.y = self.W // 2, self.H // 2
        self.tx, self.ty = self.x, self.y
        self.action = "wander"
        self.action_until = 0.0
        self.book_nearby = False
        self.bubble_until = 0.0
        self.feedback = ""
        self.history = deque(maxlen=120)   # (fatigue, boredom, trust)

        # --- amoeba body: a wobbling blob polygon + nucleus + eyes ---
        ap = self.life.appearance
        self.body = self.canvas.create_polygon(
            0, 0, 1, 0, 1, 1, smooth=True,
            fill=ap["body_color"], outline=ap["accent_color"], width=3)
        self.nucleus = self.canvas.create_oval(
            0, 0, 0, 0, fill=ap["accent_color"], outline="")
        self.eye_l = self.canvas.create_oval(0, 0, 0, 0, fill="#20302a",
                                             outline="")
        self.eye_r = self.canvas.create_oval(0, 0, 0, 0, fill="#20302a",
                                             outline="")
        self.bubble = self.canvas.create_text(
            0, 0, text="", fill="#20302a", font=("Segoe UI", 12, "bold"))

        # --- visualisation panel (top-left) ---
        self.panel_items = []
        self.panel_bg = self.canvas.create_rectangle(
            12, 12, 392, 330, fill="#ffffff", outline="#3a7d44", width=2)
        self.panel_text = self.canvas.create_text(
            22, 20, anchor="nw", fill="#20302a",
            font=("Consolas", 10), text="")
        self.bar_bg = {}
        self.bar_fg = {}
        for i, key in enumerate(["fatigue", "boredom", "trust", "danger"]):
            by = 118 + i * 20
            self.canvas.create_text(22, by + 6, anchor="w", text=key,
                                    fill="#20302a", font=("Consolas", 10))
            self.bar_bg[key] = self.canvas.create_rectangle(
                92, by, 252, by + 12, fill="#e8e8e8", outline="#999999")
            self.bar_fg[key] = self.canvas.create_rectangle(
                92, by, 92, by + 12, fill="#3a7d44", outline="")
        self.graph_bg = self.canvas.create_rectangle(
            22, 208, 382, 318, fill="#fafafa", outline="#999999")
        self.graph_lines = {
            "fatigue": self.canvas.create_line(0, 0, 1, 1, fill="#e07a5f",
                                               width=2),
            "boredom": self.canvas.create_line(0, 0, 1, 1, fill="#457b9d",
                                               width=2),
            "trust": self.canvas.create_line(0, 0, 1, 1, fill="#3a7d44",
                                             width=2),
        }
        self.canvas.create_text(
            22, 200, anchor="w", text="履歴グラフ（1秒ごと）疲労／退屈／信頼",
            fill="#20302a", font=("Consolas", 9))

        self.root.update_idletasks()
        self.hwnd = user32.GetParent(self.root.winfo_id()) \
            or self.root.winfo_id()
        self.click_through = None
        self.set_click_through(True)

        self.canvas.bind("<Button-1>", lambda e: self.praise())
        self.canvas.bind("<Button-3>", lambda e: self.scold())
        self.canvas.bind("<Double-Button-1>", lambda e: self.exit())
        self.root.bind("<Escape>", lambda e: self.exit())
        self.root.bind("b", lambda e: self.place_book())
        self.root.bind("B", lambda e: self.place_book())
        self.root.bind("s", lambda e: self.save())
        self.root.bind("S", lambda e: self.save())

        self.last_sample = 0.0
        self.tick()

    # ------------------------------------------------------------ utils
    def set_click_through(self, enabled):
        if self.click_through == enabled:
            return
        self.click_through = enabled
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        style |= WS_EX_LAYERED | WS_EX_TOOLWINDOW
        style = style | WS_EX_TRANSPARENT if enabled \
            else style & ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)

    def obs(self):
        mx, my = cursor_pos()
        return {"owner_present": abs(mx - self.x) < 500
                and abs(my - self.y) < 500,
                "book_nearby": self.book_nearby}

    def praise(self):
        self.life.praise(self.obs())
        self.feedback = "褒めた +1"
        self.show_bubble("!", 1.0)

    def scold(self):
        self.life.scold(self.obs())
        self.feedback = "注意した -1"
        self.show_bubble("...", 1.0)

    def place_book(self):
        self.book_nearby = True
        self.feedback = "本を置いた"

    def save(self):
        self.life.save(SAVE_PATH)
        self.feedback = "保存した（冬眠）"

    def exit(self):
        self.life.save(SAVE_PATH)
        self.root.destroy()

    def show_bubble(self, text, seconds):
        self.canvas.itemconfigure(self.bubble, text=text)
        self.bubble_until = time.time() + seconds

    # ----------------------------------------------------------- action
    def start_action(self, action):
        self.action = action
        self.action_until = time.time() + random.uniform(2.5, 4.5)
        x0, y0, x1, y1 = self.territory
        if action == "sleep":
            self.tx, self.ty = self.bed
        elif action == "read_book":
            self.tx, self.ty = self.book_pos[0] + 55, self.book_pos[1]
            if self.book_nearby:
                if os.path.exists(BOOK_PATH):
                    with open(BOOK_PATH, encoding="utf-8") as f:
                        babble = self.life.read(f.read())
                    if babble:
                        self.show_bubble(babble[:28], 2.5)
                self.book_nearby = False
        elif action in ("tidy_icons", "scatter_icons"):
            self.tx, self.ty = (x0 + x1) // 2, y0 + 110
            for i, icon in enumerate(self.icons):
                if action == "tidy_icons":
                    icon[1], icon[2] = x0 + 40 + i * 34, y0 + 55
                else:
                    icon[1] = random.randint(x0 + 30, x1 - 30)
                    icon[2] = random.randint(y0 + 40, y1 - 90)
                self.canvas.coords(icon[0], icon[1] - 12, icon[2] - 12,
                                   icon[1] + 12, icon[2] + 12)
        elif action == "approach_cursor":
            mx, my = cursor_pos()
            self.tx, self.ty = mx + 70, my + 40
        elif action == "hide":
            self.tx, self.ty = x0 + 45, y1 - 45
        elif action == "play":
            self.tx = random.randint(120, self.W - 120)
            self.ty = random.randint(120, self.H - 160)
        else:  # wander / hatching
            self.tx = random.randint(100, self.W - 100)
            self.ty = random.randint(100, self.H - 140)

    # -------------------------------------------------------------- viz
    def update_panel(self):
        life, brain = self.life, self.life.brain
        s = brain.state
        utils = brain.utilities(self.obs())
        best = max(utils, key=utils.get)
        lines = [
            f"個体シード={life.seed} 段階={life.stage} "
            f"年齢={life.age_ticks}",
            f"今の行動={self.action}  探索率={brain.epsilon:.2f}  "
            f"経験={brain.experience}",
            f"語彙={brain.language.stats()['vocab']}  "
            f"読んだ文字={brain.language.stats()['chars_read']}  "
            f"{self.feedback}",
            "クリック=褒める 右クリック=注意 B=本 S=保存",
            "",
            "行動スコア U=本能+λ×Q−コスト:",
        ]
        for a in ACTIONS:
            mark = "*" if a == best else " "
            lines.append(f"{mark}{a:<16} U={utils[a]:+.2f} "
                         f"Q={brain.q[(brain.context(self.obs()), a)]:+.2f}")
        self.canvas.itemconfigure(self.panel_text, text="\n".join(lines))
        for key in ["fatigue", "boredom", "trust", "danger"]:
            by = self.canvas.coords(self.bar_bg[key])[1]
            self.canvas.coords(self.bar_fg[key], 92, by,
                               92 + 160 * max(0.0, min(1.0, s[key])),
                               by + 12)
        # history graph
        if len(self.history) >= 2:
            gx0, gy0, gx1, gy1 = 22, 208, 382, 318
            for idx, key in enumerate(["fatigue", "boredom", "trust"]):
                pts = []
                n = len(self.history)
                for i, sample in enumerate(self.history):
                    px = gx0 + (gx1 - gx0) * i / max(1, n - 1)
                    py = gy1 - (gy1 - gy0) * sample[idx]
                    pts.extend([px, py])
                self.canvas.coords(self.graph_lines[key], *pts)

    # ------------------------------------------------------------- tick
    def tick(self):
        now = time.time()
        if now >= self.action_until:
            self.start_action(self.life.tick(self.obs()))
        if now - self.last_sample >= 1.0:   # sample history every second
            self.last_sample = now
            s = self.life.brain.state
            self.history.append((s["fatigue"], s["boredom"], s["trust"]))
            self.update_panel()

        dx, dy = self.tx - self.x, self.ty - self.y
        dist = math.hypot(dx, dy)
        speed = 5.0 if self.action == "play" else 3.2
        if dist > 4:
            self.x += dx / dist * min(speed, dist)
            self.y += dy / dist * min(speed, dist)
        hop = -10 * abs(math.sin(now * 6)) \
            if self.action == "play" and dist > 4 else 0
        cx, cy = self.x, self.y + hop

        # amoeba blob: radius wobbles per direction and time
        pts = []
        for i in range(14):
            ang = 2 * math.pi * i / 14
            wobble = 1.0 + 0.16 * math.sin(now * 3.0 + i * 1.7) \
                + 0.08 * math.sin(now * 5.3 + i * 0.6)
            r = self.R * wobble
            pts.extend([cx + r * math.cos(ang), cy + r * 0.88 * math.sin(ang)])
        self.canvas.coords(self.body, *pts)
        nr = self.R * 0.32
        self.canvas.coords(self.nucleus, cx - nr, cy - nr, cx + nr, cy + nr)
        closed = self.action == "sleep" and dist <= 6
        self.canvas.coords(self.eye_l, cx - 14, cy - 16, cx - 6,
                           cy - 14 if closed else cy - 8)
        self.canvas.coords(self.eye_r, cx + 6, cy - 16, cx + 14,
                           cy - 14 if closed else cy - 8)
        self.canvas.coords(self.bubble, cx, cy - self.R - 22)
        if self.action == "sleep" and dist <= 6:
            self.canvas.itemconfigure(self.bubble, text="すやすや")
        elif now > self.bubble_until:
            self.canvas.itemconfigure(self.bubble, text="")

        mx, my = cursor_pos()
        on = abs(mx - self.x) <= self.R + 6 and abs(my - self.y) <= self.R + 6
        self.set_click_through(not on)
        self.root.after(30, self.tick)


if __name__ == "__main__":
    App().root.mainloop()
