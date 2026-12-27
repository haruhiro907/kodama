"""KODAMA 最新デモ（Python版・全部入り）

実行: py main.py
分裂・ブロック・昼夜連動・村・名前/系譜/骨・本・褒める・願いと選択・日記
"""
import math, time, tkinter as tk
from kodama.world import World
from kodama.events import next_event
from kodama.brain import praise_build
from kodama.constants import LABEL, BED, BOOK, VILLAGE

world = World()
event = next_event(world)

root = tk.Tk(); root.title("KODAMA")
canvas = tk.Canvas(root, width=480, height=340, bg="#16213e"); canvas.pack()
event_label = tk.Label(root, text="", wraplength=460); event_label.pack()
info = tk.Label(root, text="", justify="left", anchor="w"); info.pack(fill="x")

def refresh_event():
    event_label.config(text=event.text if event else "")
    btn_a.config(text=event.a if event else ""); btn_b.config(text=event.b if event else "")

def choose_event(which):
    global event
    if event:
        (event.fa if which == "a" else event.fb)()
    event = next_event(world); refresh_event(); panel()

btn_a = tk.Button(root, command=lambda: choose_event("a")); btn_a.pack(side="left")
btn_b = tk.Button(root, command=lambda: choose_event("b")); btn_b.pack(side="left")
tk.Button(root, text="本を置く", command=lambda: setattr(world, "book_nearby", True)).pack(side="left")
tk.Button(root, text="建てるのを褒める", command=lambda: praise_build(world.creatures)).pack(side="left")
def advance():
    world.clock.advance(3); world.log(f"時間を進めた：{world.clock.phase()}"); panel()
tk.Button(root, text="時間を進める", command=advance).pack(side="left")

def panel():
    max_h = max([b["h"] + 1 for b in world.blocks], default=0)
    h = world.clock.hour()
    lines = [f"時刻 {int(h)}:{int((h % 1) * 60):02d}（{world.clock.phase()}） 個体数={len(world.creatures)}/6 骨={len(world.bones)}",
             f"ブロック={len(world.blocks)}個 一番高い塔={max_h}段", ""]
    for c in world.creatures:
        top = "・".join(f"{LABEL[a]}{n}回" for a, n in sorted(c.counts.items(), key=lambda kv: -kv[1])[:2])
        lines.append(f"{c.name}（第{c.gen}世代{'・' + c.parent + 'の子' if c.parent else '・始祖'}）今は「{LABEL[c.action]}」")
        lines.append(f"　願い：{c.desire}　{top}　語彙{c.vocab}")
    if world.bones:
        lines.append("骨：" + "、".join(b["name"] for b in world.bones))
    lines += ["", "日記"] + world.diary
    info.config(text="\n".join(lines))

def bg():
    h = world.clock.hour()
    return "#87b5d6" if 6 <= h < 16 else "#e8a87c" if 16 <= h < 19 else "#16213e"

start = time.time()
def frame():
    t = time.time() - start
    canvas.delete("all"); canvas.config(bg=bg())
    canvas.create_rectangle(15, 15, 465, 325, outline="white", dash=(8, 5))
    canvas.create_text(22, 32, text=f"なわばり（{world.clock.phase()}）", anchor="w", fill="white")
    canvas.create_oval(VILLAGE[0]-70, VILLAGE[1]-34, VILLAGE[0]+70, VILLAGE[1]+34, outline="white")
    canvas.create_text(VILLAGE[0], VILLAGE[1], text="村の広場", fill="white")
    for b in sorted(world.blocks, key=lambda b: b["y"]):
        y = b["y"] - b["h"] * 10
        canvas.create_rectangle(b["x"]-10, y-10, b["x"]+10, y+10, fill=b["color"], outline="white")
    for b in world.bones:
        canvas.create_text(b["x"], b["y"], text="🦴", fill="white")
        canvas.create_text(b["x"], b["y"]+16, text=b["name"], fill="white", font=("", 9))
    canvas.create_oval(BED[0]-48, BED[1]-22, BED[0]+48, BED[1]+22, fill="#2a4a3a", outline="white")
    canvas.create_text(BED[0], BED[1], text="寝床", fill="white")
    canvas.create_rectangle(BOOK[0]-22, BOOK[1]-16, BOOK[0]+22, BOOK[1]+16,
                            fill="#f2d492" if world.book_nearby else "#444444", outline="white")
    canvas.create_text(BOOK[0], BOOK[1], text="本（ある）" if world.book_nearby else "本（ない）", fill="white")
    for c in world.creatures:
        dx, dy = c.tx - c.x, c.ty - c.y; d = math.hypot(dx, dy)
        if c.phase == "move" and d > 4:
            step = min(2.2, d); c.x += dx / d * step; c.y += dy / d * step
        r = 20 + min(10, c.age * 0.1); pts = []
        for i in range(13):
            ang = 2 * math.pi * i / 12; w = 1 + 0.16 * math.sin(t * 3 + i * 1.7 + c.id)
            pts += [c.x + r * w * math.cos(ang), c.y + r * 0.88 * w * math.sin(ang)]
        canvas.create_polygon(pts, fill=c.color, outline="white", width=2)
        canvas.create_text(c.x, c.y - r - 8, text=f"{c.name} {LABEL[c.action]}", fill="white")
        if c.bubble:
            canvas.create_text(c.x, c.y + r + 14, text=c.bubble, fill="white")
    root.after(33, frame)

def tick():
    world.step(); panel(); root.after(900, tick)

refresh_event(); panel(); frame(); tick()
root.mainloop()
