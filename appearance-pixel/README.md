# KODAMA ドット絵容姿 試作

appearance_seed から体・耳・目・口のパーツを選んで重ねる試作です。
同じ seed では必ず同じ容姿になります。しずく型は耳なし・触角のみです。

実行: `py main.py 42`（Pillow が必要: `py -m pip install Pillow`）
seed を省略するとランダムに決まります。

## 動かす

```
git pull
cd appearance-pixel
py -m pip install Pillow
py overlay_demo.py 42
```

左クリック=ほめる / 右クリック=しかる / B=本を置く / ダブルクリック=終了
