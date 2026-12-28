"""ドット絵容姿を透明窓で動かす試作（Windows想定、tkinter）。
実行: py overlay_demo.py [seed]
左クリック=ほめる / 右クリック=しかる / B=本を置く / ダブルクリック=終了
"""
import random, sys, math, time
import tkinter as tk
from PIL import Image
from main import build, choose_parts

seed = int(sys.argv[1]) if len(sys.argv) > 1 else random.randrange(2**31)
print("appearance_seed:", seed, choose_parts(seed))
img = build(seed).resize((128, 128), Image.NEAREST)
# 半透明ピクセルを不透明/透明に寄せて、透明色のにじみを防ぐ
a = img.getchannel("A").point(lambda v: 255 if v > 128 else 0)
img.putalpha(a)
bg = Image.new("RGBA", img.size, (255, 0, 255, 255))
bg.alpha_composite(img)
bg.convert("RGB").save("_overlay.png")

root = tk.Tk()
root.attributes("-topmost", True)
root.overrideredirect(True)
try:
    root.attributes("-transparentcolor", "magenta")
except tk.TclError:
    pass
root.configure(bg="magenta")
W, H = root.winfo_screenwidth(), root.winfo_screenheight()
SIZE = 160
x, y, vx = W // 2, H - 260, 2
root.geometry(f"{SIZE}x{SIZE}+{x}+{y}")
canvas = tk.Canvas(root, width=SIZE, height=SIZE, bg="magenta", highlightthickness=0)
canvas.pack()
photo = tk.PhotoImage(file="_overlay.png")
state, until = "wander", 0
item = canvas.create_image(SIZE // 2, SIZE // 2 + 10, image=photo)
label = canvas.create_text(SIZE // 2, 12, text="", fill="white", font=("", 11, "bold"))

def set_state(s, sec, msg=""):
    global state, until
    state, until = s, time.time() + sec
    canvas.itemconfig(label, text=msg)

def tick():
    global x, vx, state
    t = time.time()
    if t > until and state != "wander":
        state = "wander"; canvas.itemconfig(label, text="")
    if state == "wander":
        x += vx
        if x > W - SIZE - 10 or x < 10: vx *= -1
    bob = math.sin(t * 6) * 3
    yy = y + bob - (abs(math.sin(t * 8)) * 22 if state == "play" else 0)
    root.geometry(f"{SIZE}x{SIZE}+{int(x)}+{int(yy)}")
    root.after(33, tick)

canvas.bind("<Button-1>", lambda e: set_state("play", 2, "うれしい！"))
canvas.bind("<Button-3>", lambda e: set_state("sleep", 3, "しょんぼり…"))
canvas.bind("<Double-Button-1>", lambda e: root.destroy())
root.bind("b", lambda e: set_state("play", 2, "ほしをよむ…"))
tick()
root.mainloop()
