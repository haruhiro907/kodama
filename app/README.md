# KODAMA 最新デモ（Python版・全部入り）

実行: `py main.py`　テスト: `py -m tests.test_world`

## ファイル構成（読む順番）
1. `kodama/constants.py` … 名前・色・願い・場所
2. `kodama/creature.py` … 個体（遺伝子・願い・系譜）
3. `kodama/brain.py` … Utility AI `U = B + 0.8Q` とQ学習
4. `kodama/world.py` … 時間を進める（分裂・死・骨）
5. `kodama/events.py` … 願いと選択の出来事
6. `kodama/time_of_day.py` … 現実の時刻との昼夜連動
7. `main.py` … tkinterで描画とボタン

## 入っている機能
分裂（最大6体）、ブロック積み、昼夜連動、村の広場、名前・系譜・骨、
本を読む、建てるのを褒める（Q学習）、願いと選択、日記
