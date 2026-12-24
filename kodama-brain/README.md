# KODAMA Cognitive Engine v0.3

Python 3.12以上で動く、CPU・完全ローカルの認知エンジン。知識ゼロの個体が、観測・行動結果・読書・ユーザーの反応から生涯にわたり学びます。外部LLMや学習済みモデルを使わず、頭脳はActionIntentを返します。

```sh
python -m pip install -e '.[dev]'
python -m pytest
kodama-brain demo
python examples/ui_client.py
```

誕生と復元を別APIにしました。語彙・経験・行動価値・環境モデル・接地は誕生時に空で、研究個体の保存物を本番個体に読み込めません。未知はNoneや観測回数0で区別します。

```python
from kodama import CognitiveEngine, CreatureConfig

config = CreatureConfig.seeded(7, instance_id="my-unique-life")
creature = CognitiveEngine.birth(config)
checkpoint = creature.save()  # ホストが本人のprivateデータとして保存する
creature = CognitiveEngine.restore(checkpoint, config)
```

通常再起動で新生個体を作らないホスト実装は `examples/persistent_life.py` です。`--new` のときだけ別IDの新生を作ります。死亡台帳の永続化もホストが担当します。

```sh
python examples/persistent_life.py --directory ./private-life --new --steps 8
python examples/persistent_life.py --directory ./private-life --steps 2
```

目的選択と基本行動、可変長SMDP学習、観測信念、文脈接地、有限概念、対象別世界モデル、睡眠時再生を追加しました。既存APIの挙動を保つため、追加機構は既定falseです。調整で選定した構成は `experiments/configs/recommended-v03.json`。設定と遺伝子だけを含み、学習済みデータは含みません。利用時はホストで個体IDと許可対象を設定してください。

独立最終1,050試行では、選定構成の14生活環境平均Driveがv0.2 KCE-10から5.03%改善しました。一方、中断回数は増加し、長期の部分観測で課題が残ります。文脈接地は人工cueの推定を改善しましたが、実際の指示追従は約20%で、汎用の意味理解を示していません。

- [未学習状態・誕生と復元の仕様](docs/NEWBORN_SPEC.md)
- [実測レポートと限界](docs/EXPERIMENT_REPORT.md) / [進捗](docs/PROGRESS.md)
- [コードの読み方](docs/CODE_GUIDE.md) / [数式](docs/ALGORITHMS.md)
- [公開API・UI接続](docs/API.md) / [v0.3 Schema](schemas/kce-v0.3.schema.json)
- [設計](docs/ARCHITECTURE.md) / [安全境界](docs/SECURITY.md)
- [評価計画](docs/EVALUATION_PLAN_v03.md) / [v0.2保存レポート](docs/EXPERIMENT_REPORT_v02.md)

本番は `src/kodama/`、実行時依存はPydanticのみ。研究用依存は `[dev]` と `requirements-dev-v03.lock` に分離しています。Rustの起動は不要で、旧実装と結果は `legacy/rust/` に保存しています。Python346テスト、macOS/WindowsのCI、Rust1,350遷移対照、配布wheelへの研究データ混入検査を維持します。

```sh
ruff check src tests examples experiments
ruff format --check src tests examples experiments
mypy src
python experiments/benchmarks/parity.py legacy/rust/target/release/kce-cli
python experiments/v03/analysis.py
```

使用済み最終seedを新モデルの最終評価に再利用しません。保存済み結果の集計は再実行できます。新しい研究は別の結果名・未使用seedを割り当て、最終前に設定とソースhashを固定してください。
