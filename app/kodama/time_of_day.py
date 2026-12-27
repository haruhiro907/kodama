"""現実の時刻との昼夜連動。"""
from datetime import datetime

class Clock:
    def __init__(self):
        self.hour_offset = 0  # デモ用に時間を進める分

    def hour(self):
        now = datetime.now()
        return (now.hour + now.minute / 60 + self.hour_offset) % 24

    def is_night(self):
        h = self.hour()
        return h >= 19 or h < 6

    def phase(self):
        h = self.hour()
        if 6 <= h < 11: return "朝"
        if 11 <= h < 16: return "昼"
        if 16 <= h < 19: return "夕方"
        return "夜"

    def advance(self, hours=3):
        self.hour_offset = (self.hour_offset + hours) % 24
