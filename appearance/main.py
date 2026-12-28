"""容姿生成デモ：ランダムな個体を12体並べて見る。実行: py main.py"""
import random
import time
import tkinter as tk

from kodama.appearance import generate_appearance
from kodama.draw import draw_creature

COLS, ROWS, CELL = 4, 3, 150


class Demo:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("KODAMA 容姿生成デモ")
        self.canvas = tk.Canvas(self.root, width=COLS * CELL, height=ROWS * CELL + 40, bg="#20242c")
        self.canvas.pack()
        tk.Button(self.root, text="別の12体を見る", command=self.regenerate).pack(pady=6)
        self.apps = []
        self.regenerate()
        self.tick()

    def regenerate(self):
        # デモ表示用の仮seedは呼び出し側で決めて渡す（本番では Genome.appearance_seed を渡す）
        self.apps = [generate_appearance(random.randrange(1_000_000_000)) for _ in range(COLS * ROWS)]

    def tick(self):
        self.canvas.delete("all")
        t = time.time()
        for i, app in enumerate(self.apps):
            cx = (i % COLS) * CELL + CELL // 2
            cy = (i // COLS) * CELL + CELL // 2
            draw_creature(self.canvas, cx, cy, app, t=t + i)
            self.canvas.create_text(
                cx, cy + 58, text=f"appearance_seed {app.appearance_seed}", fill="#ffffff", font=("", 9)
            )
        self.root.after(50, self.tick)


if __name__ == "__main__":
    Demo().root.mainloop()
