# KODAMA Cognitive Engine v0.2

Python3.12以上で動く、CPU・完全ローカルの認知エンジン。新生個体は言語知識・行動経験ゼロで始まり、内部状態、予測、経験、信頼からActionIntentを選ぶ。外部LLM・学習済みTokenizer・OS操作は使わない。

```sh
python -m pip install -e '.[dev]'
python -m pytest
kodama-brain demo
kodama-brain serve
python examples/ui_client.py
```

本番実装は `src/kodama/`。起動にRustは不要。旧Rust本体・テスト・生データ・負結果は `legacy/rust/` に保存し、旧ワークスペースも削除していない。`CreatureConfig.seeded()` は移行比較用KCE-5互換設定で、改善候補の未学習設定は `experiments/configs/recommended-v02.json`。学習済みパラメータは配布しない。

- [進捗と未達目標](docs/PROGRESS.md)
- [実測レポート](docs/EXPERIMENT_REPORT.md)
- [コードの読み方](docs/CODE_GUIDE.md) / [数式と調整](docs/ALGORITHMS.md)
- [公開API・UI接続](docs/API.md) / [共通Schema](schemas/kce-v0.2.schema.json)
- [設計](docs/ARCHITECTURE.md) / [安全境界](docs/SECURITY.md)
- [評価計画](docs/EVALUATION_PLAN.md)

依存は本番Pydanticのみ。研究用にpytest/Ruff/mypy/matplotlibを利用。測定環境の固定版はrequirements-dev.lock。依存を一度取得した後の実行にインターネット接続は不要。

```sh
ruff check src tests examples experiments
ruff format --check src tests examples experiments
mypy src
python experiments/benchmarks/parity.py legacy/rust/target/release/kce-cli
python experiments/benchmark.py my-new-dev --split dev --profiles KCE-5-Python KCE-6-completion
```

合成・人工文の研究結果を汎用認知や意味理解の証明として扱わない。3/5段計画・継続方式など、性能を悪化させた候補も比較結果として残す。未使用holdoutを再利用した調整は禁止。


## 評価と開発資料

[実験レポート](docs/EXPERIMENT_REPORT.md)、[コードの読み方](docs/CODE_GUIDE.md)、[進捗と未達項目](docs/PROGRESS.md)を参照。
未使用seedの最終1540試行、Rust共通1350遷移、独立文章・cue接地・1万tick長期・CPU/RSSの測定データをexperiments/resultsへ保存している。
統合候補は13生活環境でDrive3.44%改善・未完了非緊急中断19.36%減だが、50%削減と誤観測込み危機95%は未達。
出生時はどの設定でも未学習。examples/personality_comparison.pyとexamples/full_lifecycle.pyで個体比較と死亡までを確認できる。
