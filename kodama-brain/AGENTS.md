# KCE v0.3 開発規約

最初に docs/PROGRESS.md、docs/EXPERIMENT_REPORT.md、docs/CODE_GUIDE.md を読む。
本番はPython3.12以上。legacy/rustは削除・改変しない比較用保存物。
新生個体に研究結果・語彙・学習重みを与えない。頭脳はActionIntentだけを返す。
誕生と本人復元の仕様はdocs/NEWBORN_SPEC.md。個体IDと遺伝子は別。研究由来を本番へ移さない。
v0.3の最終6000–6609/6700/6800–6809/6900–6909は使用済み。新モデルの最終へ再使用しない。
学習値から安全マスクを解除しない。秘密を含み得るsnapshot/文字統計と公開boneを分離する。
主要コメント・docstringは日本語、識別子は英語。責務を持たない空クラスを作らない。
既存結果を上書きしない。holdoutの前に選定とsource hashを固定し、観測したholdoutで調整しない。
検証: python -m pytest、ruff check src tests examples experiments（legacy除外）、ruff format --check、mypy src。
旧API互換性とRust対照試験を保つ。未達指標・棄却案も進捗へ記録する。
mainや他人のブランチへ直接pushしない。この作業の送信先はtaisei。

v0.4: 本番0.4.0、snapshot4、旧0.1/0.2/0.3 IPC互換。新機構は既定false。推奨Eは開発で固定し、最終の負結果で変更しない。
使用済みv04最終: 12000–12019、13000–13019、13100–13119、14000–14019、15000–15019、16000–16019、17000–17009、性能18000。次版の最終/選定に再利用しない。
experiments/results/v04の大きな生結果は可逆gzip、ローカルrawを保持。既存gzipの負結果を削除しない。docs/EXPERIMENT_REPORT_v03.mdとPROGRESS_v03.mdはv03原本保存。

v0.5: 本番0.5.0、snapshot5、旧API互換を維持。実験候補bounded+Gは生活指標悪化のため既定採用しない。通常育成KCE-5と研究設定を混同しない。
使用済みv05最終: 30000–30019、31000–31019、32000–32019、33000–33019、34000–34009、35000–35009、性能36000、個体差37000–37009、追加探索38000–38009。次版の最終/選定に再利用しない。
v05診断19000–19004、開発20000–20004/20100–20104/20200–20204/20300–20304も既観測。選定manifestと元の負結果を残す。v04原本はEXPERIMENT_REPORT_v04.md/PROGRESS_v04.md。
Labはlab/の独立パッケージ。頭脳にOS/ファイル操作を持ち込まない。本人private保存、死亡ledger、誕生/復元API、観察と学習feedbackの区別を維持する。privateデータをGitへ追加しない。
追加検証: QT_QPA_PLATFORM=offscreen python -m pytest lab/tests、ruff check/format --check lab、mypy src lab/src、頭脳とLabのwheel検査。実機未検証を自動テスト通過で代用しない。
