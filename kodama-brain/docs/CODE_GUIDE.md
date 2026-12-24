# コードの読み方

最初に `examples/basic_life.py`、`core/contracts.py`、`engine.py` の順で読む。新生設定は `config.py`、数式の対応はALGORITHMS.mdにある。

| ファイル | 責務 |
|---|---|
| engine.py | observe/tick/feedback/interact/ingest_textの調停 |
| config.py | 不変の遺伝子、実験スイッチ、許可ID |
| core/contracts.py | 公開型・有限値検証・Action列挙 |
| core/runtime.py | 未完了intent、遅延TD、説明、診断、死亡状態 |
| core/random.py | Rust共通のSplitMix64 |
| homeostasis/dynamics.py | 既知代謝、効果、Drive、緊急判定 |
| safety/policy.py | 権限候補と緊急時の行動制約 |
| utility/evaluator.py | Utilityの全加算項と非選択候補 |
| utility/action_selection.py | 継続、完了、中断の候補と共通指標 |
| learning/linear.py | Bandit/Q/SARSAの更新式 |
| learning/lin_ucb.py | 対角LinUCBと不確実性 |
| learning/experience.py | 成功結果と生理/予測誤差/経験の対応 |
| world_model/transition.py | 残差予測とオンライン分散 |
| world_model/planner.py | 任意の短いホライズン計画 |
| memory/episodic.py | 感覚・作業・エピソードと睡眠整理 |
| language/character_model.py | 文字統計、候補、共起、私的生成、公開骨 |
| language/knowledge_graph.py | PPMIと統計的な候補分割 |
| social/grounding.py | cueの時間順、関連更新、信頼への反応量 |
| immune/detector.py | 本番EWMA/window/online-z |
| persistence/snapshot.py | JSON保存、旧Rust変換、原子的復元 |
| integration/protocol.py | バージョン付きJSON Lines |
| examples/ui_client.py | UI側のサブプロセス・timeout・応答ID照合 |

## 処理順

observeで検証済み観測と異常スコアを更新する。tickで代謝と年齢を進め、死亡と保留結果を確認し、許可された候補だけを評価する。継続判定を通過したintentをUIへ返す。feedbackは一致するIDを一度だけ消費し、実際の効果、reward、残差、行動学習、記憶を更新する。interactの文字列は意味辞書で解釈せず、実行経験と後続評価で関連付ける。sleepは記憶整理、死は骨と別memorialを一度だけ出す。

## 変更方法

新しい行動を追加する場合、ActionとACTIONSの順序、既知効果、安全対象、特徴/行動数、完了条件、Schema、snapshot次元、UIの実行許可を一緒に更新する。既存snapshotの行動添字を変えるため破壊的変更としてversionを上げる。文字列をshellに渡す行動は作らない。

学習器は `predict(action,features)` と `update(action,features,reward,bootstrap,terminal)` を実装する。値域と初期ゼロ/未観測を明示し、engineの選択、snapshot型、単体テストへ登録する。深層ネットを足す前にBanditと比較する。相互作用が分からない複数の改良を一度に既定へ入れない。

ハイパーパラメータはCreatureConfig/Genomeと各数式の名前付き定数を確認する。学習率を上げると追従と分散の両方が上がり、retentionを下げると忘却が速まる。hysteresisを上げるだけではDriveが悪化したという旧負結果がlegacy/rustにある。

## 実行

```sh
cd kodama-brain
python3.12 -m venv .venv
source .venv/bin/activate
# Windows: py -3.12 -m venv .venv
# 続いて .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev]'
python -m pytest
ruff check src tests examples experiments
ruff format --check src tests examples experiments
mypy src
kodama-brain demo
python examples/ui_client.py
```

研究比較は `python experiments/benchmark.py 新しい結果名 --split dev --steps 400 --profiles KCE-5-Python KCE-6-completion`。既存の結果名は拒否される。`experiments/benchmarks/parity.py RustCLIのパス` で数値許容1e-10の共通入力比較。旧Rustは `cargo build --release --manifest-path legacy/rust/Cargo.toml` で再構築できる。研究用の文章・重みをsrcへコピーしない。

実際の最終評価は先にEVALUATION_PLAN.mdとselection-v02.jsonを固定してから行う。観測済みのseedは次の改良の最終評価に使わない。UI統合はAPI.mdの手順とexamples/ui_client.pyを参照する。実行するのは安全なホストであり、頭脳はintentを返すだけ。


## 今回の結果を確認する

`python experiments/analyze_v02.py` は保存済み1540試行からsummary-v02.json/CSVと図を再生成する。生試行は再実行しない。seedごとの標準偏差と全条件の集計を出す。描画キャッシュの書込先が必要なら `MPLCONFIGDIR` を書込可能な一時フォルダへ設定する。

個別実験の入口はlanguage_eval.py（独立文の経験数曲線）、grounding_eval.py（cue評価前後）、adaptation_eval.py（好み反転）、prediction_eval.py（1/3/5段MSE）、immune_eval.py（本番検知器）、crisis_eval.py（新生危機）、performance_eval.py（別プロセスCPU/RSS/P95）。保存済みの生データは上書きしない。新しい生実験は別の結果名・別の未使用seedを選び、固定出力名の個別スクリプトはコピーして出力先を新規名へ変更する。parityは既存結果と一致するかを照合し、不一致時は上書きせず停止する。

最終source hashからの差分はpost-evaluation-typecheck.jsonに記載した型注釈とデモのJSON escapingのみ。benchmark.pyのverify_frozen_sourcesがこの明示的な差分だけを受理する。それ以外を変えたモデルは新たな評価計画・選定・未使用holdoutを用意する。
