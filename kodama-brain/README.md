# KODAMA Cognitive Engine v0.5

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

v0.4はExecutive Controller、目的の中断・再開、指示の理解/実行の分離、有界な学習利用、変化検出、有限検索記憶、能動知覚を追加しました。追加機構は既定falseです。開発比較から選んだ構成Eは `experiments/configs/recommended-v04.json`。設定と遺伝子だけを含み、ホストが一意の個体IDと許可対象を設定して誕生させます。

独立20seed主比較と10seed×1万tickの長期評価を実施しました。長期の非緊急中断はv0.3の平均177.9回から103.2回へ減りましたが、v0.2の37.9回には届きません。通常Driveと生活全体の目的達成率は改善を実証できていません。共同指示学習や複雑な記憶方式にも負結果があり、すべてを推奨へ有効化していません。条件・区間・未回復件数はレポートを参照してください。

- [未学習状態・誕生と復元の仕様](docs/NEWBORN_SPEC.md)
- [実測レポートと限界](docs/EXPERIMENT_REPORT.md) / [進捗](docs/PROGRESS.md)
- [コードの読み方](docs/CODE_GUIDE.md) / [数式](docs/ALGORITHMS.md)
- [公開API・UI接続](docs/API.md) / [v0.4 Schema](schemas/kce-v0.4.schema.json)
- [設計](docs/ARCHITECTURE.md) / [安全境界](docs/SECURITY.md)
- [v0.4評価計画](docs/EVALUATION_PLAN_v04.md) / [Executive設計](docs/EXECUTIVE_CONTROLLER.md) / [v0.3保存レポート](docs/EXPERIMENT_REPORT_v03.md)

本番は `src/kodama/`、実行時依存はPydanticのみ。研究用依存は `[dev]` と `requirements-dev-v04.lock` に分離しています。Rustの起動は不要で、旧実装と結果は `legacy/rust/` に保存しています。Python381テスト、macOS/WindowsのCI、Rust1,350遷移対照、配布wheelへの研究データ混入検査を維持します。

```sh
ruff check src tests examples experiments
ruff format --check src tests examples experiments
mypy src
python experiments/benchmarks/parity.py legacy/rust/target/release/kce-cli
python experiments/v04/analyze.py
```

使用済み最終seedを新モデルの最終評価に再利用しません。保存済み結果の集計は再実行できます。新しい研究は別の結果名・未使用seedを割り当て、最終前に設定とソースhashを固定してください。

## v0.5とKODAMA Lab

macOS研究ホストを起動するには`./script/build_and_run.sh`。初回は「新しい個体を誕生」、次回は本人を自動復元します。頭脳とUIは別プロセスで、PySide6はLabだけの追加依存です。研究snapshotを新しい育成個体へ持ち込みません。[育成手順](docs/KODAMA_LAB.md)と[実機の確認範囲](docs/REAL_WORLD_EXPERIMENT.md)を参照してください。

v05候補は256経験後の目的行動数を3.475→3.200回へ改善しましたが、生活Driveと長期中断は悪化しました。総合推奨へ昇格せずKCE-5既定を維持します。`recommended-v05.json`とLabのv05は実験候補です。[実験レポート](docs/EXPERIMENT_REPORT.md)には負の結果も掲載しています。
