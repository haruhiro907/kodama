# KODAMA Cognitive Engine v0.1

完全ローカル・CPU専用のRust研究MVP。新生個体は空の言語統計とゼロの学習重みで開始する。頭脳にはファイル・OS・ネットワーク操作のコードを含めず、外側にActionIntentを返す。

```sh
cargo test --workspace --locked
cargo run --release -p kce-cli -- demo
cargo run --release -p kce-cli -- serve
```

依存を取得済みなら `--offline` でビルド可能。実行中のインターネット接続は不要。Rust 1.88以上。実行バイナリはmacOSで `target/release/kce-cli`、Windowsで `target/release/kce-cli.exe`。

- [進捗・未実装](docs/PROGRESS.md)
- [実測評価・採用判断](docs/EXPERIMENT_REPORT.md)
- [UI向けAPI・統合ガイド](docs/API.md)
- [共通JSON Schema](schemas/kce-v0.1.schema.json)
- [設計](docs/ARCHITECTURE.md) / [安全境界](docs/SECURITY.md)
- [指標の定義](docs/MODEL_SPEC.md) / [計画](docs/DEVELOPMENT_PLAN.md)
- [発表シナリオ](docs/TECHNICAL_PRESENTATION.md)

CLIは検証用のstdin/stdout JSON Linesブリッジ。HTTPサーバーやOS実行レイヤーは含まない。`config` で新生設定、`schema` でRust契約からSchemaを生成できる。モデルの性能は合成環境でのみ検証されており、意味理解やPCの感染検知を示すものではない。

```sh
cargo build --release --locked
python3 experiments/run_benchmark.py my_dev dev 400
python3 experiments/immune_benchmark.py
# グラフのみ任意の研究依存 matplotlib が必要
python3 experiments/analyze.py
```

研究用コーパスはCLIのlanguageコマンドでのみ生成する人工文。ライブラリや新生設定には学習済み重み・文字頻度・語彙を持ち込まない。
