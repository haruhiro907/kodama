"""
KODAMA integrated prototype (Windows)
=====================================
Brain (n-gram + contextual bandit + Utility AI) driving a creature
on a transparent desktop layer with selective click-through.

Run:  py main.py
  - left-click creature  : praise (+1 for its current action)
  - right-click creature : scold  (-1 for its current action)
  - double-click creature: exit
  - press B while cursor is on the creature: place a book (it may read)
The creature chooses actions by itself. Human input is stimulus/reward,
not commands.
"""
import ctypes
import math
import os
import random
import sys
import time
import tkinter as tk

from kodama_brain import Brain

if sys.platform != "win32":
    print("This prototype is for Windows only.")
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
R = 34
HERE = os.path.dirname(os.path.abspath(__file__))


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def cursor_pos():
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


class App:
    def __init__(self):
        self.brain = Brain(seed=42)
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

        # territory (bottom-right) with bed, book spot, fake icons
        tw, th = 420, 300
        self.territory = (self.W - tw - 24, self.H - th - 72, self.W - 24, self.H - 72)
        x0, y0, x1, y1 = self.territory
        self.canvas.create_rectangle(x0, y0, x1, y1, outline="#3a7d44", width=3, dash=(8, 5))
        self.canvas.create_text(x0 + 10, y0 + 14, anchor="w", text="territory",
                                fill="#3a7d44", font=("Segoe UI", 11, "bold"))
        self.bed = (x1 - 65, y1 - 38)
        self.canvas.create_oval(x1 - 110, y1 - 60, x1 - 20, y1 - 16,
                                fill="#cfe8d2", outline="#3a7d44", width=2)
        self.canvas.create_text(*self.bed, text="bed", fill="#3a7d44", font=("Segoe UI", 10))
        self.book_pos = (x0 + 60, y1 - 45)
        self.book_id = self.canvas.create_rectangle(
            self.book_pos[0] - 22, self.book_pos[1] - 16,
            self.book_pos[0] + 22, self.book_pos[1] + 16,
            fill="#f2d492", outline="#8a6d2f", width=2)
        self.canvas.create_text(*self.book_pos, text="book", fill="#8a6d2f",
                                font=("Segoe UI", 10, "bold"))
        # fake icons inside territory (tidy = line up, scatter = spread)
        self.icons = []
        for i in range(6):
            ix, iy = x0 + 40 + i * 34, y0 + 55
            rect = self.canvas.create_rectangle(ix - 12, iy - 12, ix + 12, iy + 12,
                                                fill="#bcd7f0", outline="#4a6b8a", width=2)
            self.icons.append([rect, ix, iy])

        self.x, self.y = self.W // 2, self.H // 2
        self.tx, self.ty = self.x, self.y
        self.action = "wander"
        self.action_until = 0.0
        self.book_nearby = False
        self.bubble_until = 0.0
        self.feedback = ""

        self.body = self.canvas.create_oval(0, 0, 0, 0, fill="#7fc8a9",
                                            outline="#2f6b4f", width=3)
        self.eye_l = self.canvas.create_oval(0, 0, 0, 0, fill="#20302a", outline="")
        self.eye_r = self.canvas.create_oval(0, 0, 0, 0, fill="#20302a", outline="")
        self.bubble = self.canvas.create_text(0, 0, text="", fill="#20302a",
                                              font=("Segoe UI", 12, "bold"))
        self.hud = self.canvas.create_text(16, 16, anchor="nw", fill="#20302a",
                                           font=("Segoe UI", 11), text="")

        self.root.update_idletasks()
        self.hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        self.click_through = None
        self.set_click_through(True)

        self.canvas.bind("<Button-1>", lambda e: self.feedback_reward(+1))
        self.canvas.bind("<Button-3>", lambda e: self.feedback_reward(-1))
        self.canvas.bind("<Double-Button-1>", lambda e: self.root.destroy())
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        self.root.bind("b", lambda e: self.place_book())
        self.root.bind("B", lambda e: self.place_book())

        self.tick()

    def set_click_through(self, enabled):
        if self.click_through == enabled:
            return
        self.click_through = enabled
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        style |= WS_EX_LAYERED | WS_EX_TOOLWINDOW
        style = style | WS_EX_TRANSPARENT if enabled else style & ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)

    def obs(self):
        mx, my = cursor_pos()
        return {"owner_present": abs(mx - self.x) < 500 and abs(my - self.y) < 500,
                "book_nearby": self.book_nearby}

    def feedback_reward(self, r):
        self.brain.reward(self.obs(), self.action, r)
        self.feedback = "praise +1" if r > 0 else "scold -1"
        self.bubble_until = time.time() + 1.0
        self.canvas.itemconfigure(self.bubble, text="!" if r > 0 else "...")

    def place_book(self):
        self.book_nearby = True
        self.feedback = "book placed"

    def start_action(self, action):
        self.action = action
        self.action_until = time.time() + random.uniform(2.5, 4.5)
        x0, y0, x1, y1 = self.territory
        if action == "sleep":
            self.tx, self.ty = self.bed
        elif action == "read_book":
            self.tx, self.ty = self.book_pos[0] + 55, self.book_pos[1]
            if self.book_nearby:
                path = os.path.join(HERE, "book.txt")
                if os.path.exists(path):
                    with open(path, encoding="utf-8") as f:
                        self.brain.language.learn(f.read())
                self.book_nearby = False
                babble = self.brain.language.babble(self.brain.rng)
                if babble:
                    self.canvas.itemconfigure(self.bubble, text=babble[:28])
                    self.bubble_until = time.time() + 2.5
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
        else:  # wander
            self.tx = random.randint(100, self.W - 100)
            self.ty = random.randint(100, self.H - 140)
        self.brain.tick_state(action)

    def tick(self):
        now = time.time()
        if now >= self.action_until:
            self.start_action(self.brain.choose(self.obs()))

        # move toward target
        dx, dy = self.tx - self.x, self.ty - self.y
        dist = math.hypot(dx, dy)
        speed = 5.0 if self.action == "play" else 3.2
        if dist > 4:
            self.x += dx / dist * min(speed, dist)
            self.y += dy / dist * min(speed, dist)
        hop = -10 * abs(math.sin(now * 6)) if self.action == "play" and dist > 4 else 0
        cx, cy = self.x, self.y + hop
        self.canvas.coords(self.body, cx - R, cy - R, cx + R, cy + R)
        closed = self.action == "sleep" and dist <= 6
        self.canvas.coords(self.eye_l, cx - 14, cy - 4, cx - 6, cy - 2 if closed else cy + 4)
        self.canvas.coords(self.eye_r, cx + 6, cy - 4, cx + 14, cy - 2 if closed else cy + 4)
        self.canvas.coords(self.bubble, cx, cy - R - 18)
        if self.action == "sleep" and dist <= 6:
            self.canvas.itemconfigure(self.bubble, text="Zzz")
        elif now > self.bubble_until:
            self.canvas.itemconfigure(self.bubble, text="")

        mx, my = cursor_pos()
        on = abs(mx - self.x) <= R + 6 and abs(my - self.y) <= R + 6
        self.set_click_through(not on)
        self.canvas.itemconfigure(self.body, outline="#e08a00" if on else "#2f6b4f",
                                  width=4 if on else 3)
        s = self.brain.state
        self.canvas.itemconfigure(
            self.hud,
            text=f"KODAMA  action={self.action}  fatigue={s['fatigue']:.2f} "
                 f"boredom={s['boredom']:.2f}  eps={self.brain.epsilon:.2f}  "
                 f"vocab={self.brain.language.stats()['vocab']}  {self.feedback}\n"
                 "click=praise / right-click=scold / B=place book / double-click=exit")
        self.root.after(30, self.tick)


if __name__ == "__main__":
    App().root.mainloop()
