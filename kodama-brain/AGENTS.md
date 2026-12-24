# KCE v0.2 開発規約

最初に docs/PROGRESS.md、docs/EXPERIMENT_REPORT.md、docs/CODE_GUIDE.md を読む。
本番はPython3.12以上。legacy/rustは削除・改変しない比較用保存物。
新生個体に研究結果・語彙・学習重みを与えない。頭脳はActionIntentだけを返す。
学習値から安全マスクを解除しない。秘密を含み得るsnapshot/文字統計と公開boneを分離する。
主要コメント・docstringは日本語、識別子は英語。責務を持たない空クラスを作らない。
既存結果を上書きしない。holdoutの前に選定とsource hashを固定し、観測したholdoutで調整しない。
検証: python -m pytest、ruff check src tests examples experiments（legacy除外）、ruff format --check、mypy src。
旧API互換性とRust対照試験を保つ。未達指標・棄却案も進捗へ記録する。
mainや他人のブランチへ直接pushしない。この作業の送信先はtaisei。
