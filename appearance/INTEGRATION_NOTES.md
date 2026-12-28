# KODAMA Lab 接続メモ（容姿生成 `appearance/`）

このメモは、`haruhiro` ブランチで試作した容姿生成・`QPainter` 描画を `taisei` ブランチの `kodama-brain/lab/` へ接続するときの確認資料です。**決定済みの事実**と**提案（相方確認待ち）**を分けて記載します。

## 確認済みの事実・決定事項

- 頭脳側 `Genome`（`taisei-brain/src/kodama/config.py`）に `appearance_seed: int`（`0`〜`2**64 - 1`）があり、`Genome.seeded(seed)` では `appearance_seed = seed`。
- 頭脳パッケージに OS・描画・ファイル操作を持ち込まない。容姿生成は頭脳の外に置き、`appearance_seed` だけを受け取る。
- 既存の実験結果・`legacy` は改変しない。
- `appearance/` の構成:
  - `kodama/appearance.py` — `generate_appearance(appearance_seed: int) -> Appearance`（標準ライブラリのみ）
  - `kodama/qt_draw.py` — `draw_creature_qt(painter, cx, cy, app, t=0.0, base_radius=20.0)`（112×112枠で全回転角に収まる基準半径）
  - `kodama/overlay.py` — Lab の `CreatureOverlay` と同APIの試作（行動変形・`QRegion` alpha マスク同期・任意の `fallback_asset`）
  - `tests/test_appearance.py` — 再現性・境界値・不正値拒否・多様性のテスト
  - `tests/test_overlay_qt.py` — ヘッドレス Qt（`QT_QPA_PLATFORM=offscreen`）での描画再現性・枠内収まり・窓属性・復元一致・フォールバックテスト
- ヘッドレス Qt テストは **Windows / Mac 実機でのクリック透過・見た目確認の代替ではない**。

## Lab 側への最小接続イメージ

`taisei-brain/lab/src/kodama_lab/` へ組み込む際の接続点は 2 箇所だけです。

1. `overlay.py`: 本試作の `CreatureOverlay` へ差し替える（`fallback_asset` をどう渡すかは下の未決定項目を確認）。
2. `app.py` の `LabWindow.finish`（`label == "start"` の分岐）で、誕生・復元直後に1行追加する:

```python
if label == "start":
    self.session = value
    self.model.setEnabled(False)
    self.food.setChecked(value.food)
    # 誕生時も復元時も self.config["genome"]["appearance_seed"] に同じ値が入る
    self.overlay.set_appearance_seed(value.config["genome"]["appearance_seed"])
    self.refresh(value.view)
```

`HostSession`（`lab/src/kodama_lab/session.py`）は既に誕生時・復元時とも `self.config` を保持しているため、頭脳 API・IPC プロトコル・保存形式の変更は不要です。

## 提案・相方確認待ち（未決定）

### 1. `lab/tests/test_overlay.py` の `assert not overlay.pixmap.isNull()` の扱い

以下の 3 案は **いずれも未決定** です。相方（泰正さん）と確認して決めます。

- **案A（フォールバックPNGで互換維持）**: Lab 側では `CreatureOverlay(fallback_asset=ASSET)` で初期化する。未誕生時は固定PNGが `self.pixmap` に入るため既存テストがそのまま通り、誕生/復元後に `set_appearance_seed(...)` で `QPainter` 描画へ切り替える。
- **案B（テストを描画契約に合わせて更新）**: `overlay.pixmap` 検査を外し、`overlay.appearance is not None` / `not overlay.mask().isEmpty()` / `not overlay.grab().isNull()` を検査する。
- **案C（`QPainter` の基準フレームを `self.pixmap` にもキャッシュ）**: 既存テストの互換性を保つ。ただし毎回 `wobble` や行動変形を描く設計では二重管理になりやすい点に注意。

### 2. モジュール統合の置き場所

- `appearance/` を独立パッケージとして `kodama-lab` の依存に追加するか、必要なファイル（`appearance.py` / `qt_draw.py`）を `kodama_lab` 配下へ取り込むか。
- 固定PNG（`assets/kodama.png`）はトレイアイコン・フォールバック用に残す前提だが、最終的な扱いを確認。

### 3. 将来の仕様確認

- `appearance_seed` を今後も `Genome.seeded(seed)` の `seed` と同値にするか、別seedにするか（表示側は受け取った整数をそのまま使うのでどちらでも対応可能）。
- 乱数方式は当面 `random.Random(appearance_seed)` の流用。将来 Python バージョン間・他言語間での完全一致が必要になったらハッシュベース（例: `sha256`）へ切り替える案。
