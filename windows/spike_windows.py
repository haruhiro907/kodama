"""
KODAMA Windows spike (Sprint 0 / Day 1-2 proof)
================================================
Purpose: prove on real Windows that we can have
  1. a transparent, always-on-top, full-screen layer over the normal desktop
  2. selective click-through: clicks pass to apps below EXCEPT on the creature
  3. a territory zone drawn in a corner of the desktop
  4. acceptable idle CPU for a resident app

Stdlib only (tkinter + ctypes). No pip install needed.
Run:  py spike_windows.py
Exit: double-click the creature, or press Esc while the cursor is on it.
"""

import ctypes
import math
import random
import sys
import time
import tkinter as tk
from ctypes import wintypes

if sys.platform != "win32":
    print("This spike is for Windows only.")
    raise SystemExit(1)

user32 = ctypes.windll.user32

# --- DPI awareness (so coordinates match real pixels on scaled displays) ---
try:
    # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080  # keep out of taskbar / Alt-Tab

TRANSPARENT_COLOR = "magenta"  # color key: everything painted this is see-through
CREATURE_R = 34
POLL_MS = 30


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def cursor_pos():
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


class Spike:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)          # no title bar / borders
        self.root.attributes("-topmost", True)    # always on top
        self.root.attributes("-transparentcolor", TRANSPARENT_COLOR)
        self.W = self.root.winfo_screenwidth()
        self.H = self.root.winfo_screenheight()
        self.root.geometry(f"{self.W}x{self.H}+0+0")
        self.root.configure(bg=TRANSPARENT_COLOR)

        self.canvas = tk.Canvas(self.root, width=self.W, height=self.H,
                                bg=TRANSPARENT_COLOR, highlightthickness=0)
        self.canvas.pack()

        # Territory zone: bottom-right corner (above the taskbar area)
        tw, th = 380, 280
        self.territory = (self.W - tw - 24, self.H - th - 72, self.W - 24, self.H - 72)
        x0, y0, x1, y1 = self.territory
        self.canvas.create_rectangle(x0, y0, x1, y1, outline="#3a7d44", width=3, dash=(8, 5))
        self.canvas.create_text(x0 + 10, y0 + 14, anchor="w", text="territory (nawabari)",
                                fill="#3a7d44", font=("Segoe UI", 11, "bold"))
        # a little "bed" inside the territory
        self.canvas.create_oval(x1 - 110, y1 - 60, x1 - 20, y1 - 16,
                                fill="#cfe8d2", outline="#3a7d44", width=2)
        self.canvas.create_text(x1 - 65, y1 - 38, text="bed", fill="#3a7d44",
                                font=("Segoe UI", 10))

        # Creature state
        self.x = self.W // 2
        self.y = self.H // 2
        self.angle = random.uniform(0, math.tau)
        self.speed = 2.2
        self.pause_until = 0.0
        self.praise = 0
        self.jump_until = 0.0
        self.bubble_until = 0.0

        self.body = self.canvas.create_oval(0, 0, 0, 0, fill="#7fc8a9",
                                            outline="#2f6b4f", width=3)
        self.eye_l = self.canvas.create_oval(0, 0, 0, 0, fill="#20302a", outline="")
        self.eye_r = self.canvas.create_oval(0, 0, 0, 0, fill="#20302a", outline="")
        self.bubble = self.canvas.create_text(0, 0, text="", fill="#20302a",
                                              font=("Segoe UI", 12, "bold"))
        self.hud = self.canvas.create_text(
            16, 16, anchor="nw", fill="#20302a", font=("Segoe UI", 11),
            text="KODAMA spike: click the creature / double-click to exit")

        self.root.update_idletasks()
        self.hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        self.click_through = None
        self.set_click_through(True)

        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Double-Button-1>", lambda e: self.root.destroy())
        self.root.bind("<Escape>", lambda e: self.root.destroy())

        self.frames = 0
        self.t0 = time.time()
        self.tick()

    # --- Win32 click-through toggle -------------------------------------
    def set_click_through(self, enabled: bool):
        if self.click_through == enabled:
            return
        self.click_through = enabled
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        style |= WS_EX_LAYERED | WS_EX_TOOLWINDOW
        if enabled:
            style |= WS_EX_TRANSPARENT
        else:
            style &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)

    def on_click(self, event):
        if abs(event.x - self.x) <= CREATURE_R and abs(event.y - self.y) <= CREATURE_R:
            self.praise += 1
            self.jump_until = time.time() + 0.45
            self.bubble_until = time.time() + 1.2
            self.canvas.itemconfigure(self.bubble, text=f"!  praise x{self.praise}")

    # --- main loop --------------------------------------------------------
    def tick(self):
        now = time.time()
        self.frames += 1

        # wander: mostly walk, sometimes pause, sometimes turn
        if now >= self.pause_until:
            if random.random() < 0.008:
                self.pause_until = now + random.uniform(0.6, 2.0)
            if random.random() < 0.02:
                self.angle += random.uniform(-1.2, 1.2)
            self.x += math.cos(self.angle) * self.speed
            self.y += math.sin(self.angle) * self.speed
            m = CREATURE_R + 4
            if not (m <= self.x <= self.W - m):
                self.angle = math.pi - self.angle
                self.x = min(max(self.x, m), self.W - m)
            if not (m <= self.y <= self.H - m):
                self.angle = -self.angle
                self.y = min(max(self.y, m), self.H - m)

        jump = -26 * math.sin(math.pi * max(0.0, (self.jump_until - now) / 0.45)) \
            if now < self.jump_until else 0
        r = CREATURE_R
        cx, cy = self.x, self.y + jump
        self.canvas.coords(self.body, cx - r, cy - r, cx + r, cy + r)
        self.canvas.coords(self.eye_l, cx - 14, cy - 8, cx - 6, cy)
        self.canvas.coords(self.eye_r, cx + 6, cy - 8, cx + 14, cy)
        self.canvas.coords(self.bubble, cx, cy - r - 18)
        if now > self.bubble_until:
            self.canvas.itemconfigure(self.bubble, text="")

        # selective click-through: interactive only while cursor is on creature
        mx, my = cursor_pos()
        on_creature = abs(mx - self.x) <= r + 6 and abs(my - self.y) <= r + 6
        self.set_click_through(not on_creature)
        self.canvas.itemconfigure(
            self.body, outline="#e08a00" if on_creature else "#2f6b4f",
            width=4 if on_creature else 3)

        if self.frames % 60 == 0:
            fps = self.frames / max(0.001, now - self.t0)
            self.canvas.itemconfigure(
                self.hud,
                text=f"KODAMA spike  fps~{fps:.0f}  praise x{self.praise}  "
                     f"click-through={'ON (passes to apps)' if self.click_through else 'OFF (creature clickable)'}"
                     "  / double-click creature to exit")

        self.root.after(POLL_MS, self.tick)


if __name__ == "__main__":
    Spike().root.mainloop()
