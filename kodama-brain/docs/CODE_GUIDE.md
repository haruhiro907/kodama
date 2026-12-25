# コードの読み方

最初に `NEWBORN_SPEC.md`、`examples/basic_life.py`、`core/contracts.py`、`engine.py` の順で読む。新生設定は `config.py`、数式の対応はALGORITHMS.mdにある。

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


## v0.2の保存済み結果を確認する

`python experiments/analyze_v02.py` は保存済み1540試行からsummary-v02.json/CSVと図を再生成する。生試行は再実行しない。seedごとの標準偏差と全条件の集計を出す。描画キャッシュの書込先が必要なら `MPLCONFIGDIR` を書込可能な一時フォルダへ設定する。

個別実験の入口はlanguage_eval.py（独立文の経験数曲線）、grounding_eval.py（cue評価前後）、adaptation_eval.py（好み反転）、prediction_eval.py（1/3/5段MSE）、immune_eval.py（本番検知器）、crisis_eval.py（新生危機）、performance_eval.py（別プロセスCPU/RSS/P95）。保存済みの生データは上書きしない。新しい生実験は別の結果名・別の未使用seedを選び、固定出力名の個別スクリプトはコピーして出力先を新規名へ変更する。parityは既存結果と一致するかを照合し、不一致時は上書きせず停止する。

最終source hashからの差分はpost-evaluation-typecheck.jsonに記載した型注釈とデモのJSON escapingのみ。benchmark.pyのverify_frozen_sourcesがこの明示的な差分だけを受理する。それ以外を変えたモデルは新たな評価計画・選定・未使用holdoutを用意する。

## v0.3を読む順序

まずNEWBORN_SPEC.mdとtests/test_newborn_v03.pyで「初期知識なし」と復元の境界を確認する。次にcognition/decision.py、development.py、goals.py、belief.py、social/context_grounding.pyの順に読む。engine.pyはAPI/時間/結果の調停で、具体的な目的選択と実行説明はdecision.pyに分けた。

| 追加ファイル | 責務 |
|---|---|
| lifecycle/identity.py | 5状態と研究由来、経験イベント数 |
| lifecycle/factory.py | 本人/研究復元、旧形式の明示移行、死亡台帳照合 |
| lifecycle/inheritance.py | 公開骨を出生後の文字学習に変換 |
| cognition/development.py | 独立スイッチと学習後フック・知識量監査 |
| cognition/decision.py | 一回の選択、TD、intent、全候補の説明 |
| cognition/goals.py | 目的選択、終了、目的内TD、SMDP |
| cognition/belief.py | 観測reliability、矛盾、時間減衰、再探索価値 |
| social/context_grounding.py | 文脈と結果を持つcue関連・信頼度 |
| cognition/concepts.py | 生理deltaのオンラインprototype |
| learning/replay.py | 本人の有限記憶の睡眠再生 |
| world_model/adaptive.py | 対象別EMA残差と不確実性 |
| persistence/development_validation.py | 新snapshotの由来・次元・容量の検証 |
| examples/persistent_life.py | UI/ホスト側の本人再開と死亡台帳。頭脳と分離 |

`purpose` はproduction/research、`goal_policy`/`belief_policy`/`context_grounding`/`concept_learning`/`sleep_replay`/`adaptive_world`/`adaptive_horizon` は独立スイッチ。既存呼出の挙動を維持するため、CreatureConfigの追加スイッチは既定false。採用候補の未学習設定だけをexperiments/configsへ保存する。

研究の入口はexperiments/v03/benchmark.py。結果名は毎回新規にし、最終seedはselection.jsonとソースhashを固定した後だけ使う。grounding.pyは可行候補内の指示推定と実選択を分け、goals.pyは共通外部目的と計画価値の除去、continual.pyはA→B→A、mechanisms.pyはbelief/概念/語彙保持、check_wheel.pyは配布知識混入を検証する。比較目的で研究個体の状態を制御する操作を、製品の知識初期化へ転用しない。

## v0.3の保存済み評価を読む

`experiments/results/v03/selection.json` が調整だけで固定した設定と52ソースhash。`final.jsonl` は独立1,050試行、`longlife.jsonl` は20試行×1万tick。`analysis.py` は生結果を読みsummary.jsonを再生成し、`plots.py`はPNG/SVGを生成する。`auxiliary_final.py`は接地/生涯/概念/目的の独立評価を一度だけ実行する入口。crisis.pyは新生の誤観測込み危機、individuality.pyは同一遺伝子での後天差、world.pyは1/3/5段の対象別予測と環境反転を評価する。performance.pyは各候補を別のプロセスで測る。

生結果の上書きを拒否するので、通常は `python experiments/v03/analysis.py` だけで集計を確認する。最終データを見て新しいモデルを調整せず、新研究には別の開発seedと未使用の最終seedを登録する。ソース固定後に作成した追加解析スクリプトはモデル選定に使っていない。

```sh
python experiments/v03/analysis.py
MPLCONFIGDIR=/tmp/kce-v03-mpl python experiments/v03/plots.py
python -m pip wheel --no-deps --wheel-dir dist .
python experiments/v03/check_wheel.py dist
```

## v0.4を読む順番

1. `cognition/decision.py` のExecutive分岐と最終安全検証。
2. `cognition/executive/controller.py` の尺度整合と実使用trace。
3. `commitment.py` の目的状態遷移、`arbitration.py` の理解と実行の分離。
4. `learning/adaptive_control.py` / `world_model/change_detection.py` / `memory/retrieval.py` / `perception/active.py` の任意機構。
5. `persistence/executive_validation.py` と `tests/test_executive_v04.py` の誕生・本人復元・改ざん・安全保証。
6. `experiments/v04/select_candidate.py` の最終前固定、各比較、`analyze.py` のseed集計。

`experiments/results/v04/selection.json` は開発だけで選んだ設定とsource/script hashes。生結果はgzipを解凍して読める。`result_io.py` はローカルrawがなくてもgzipから解析する。負結果screen-v1/long-screen-v2/screen-v3も保存する。コードを変更した後に既存最終seedを新しい最終評価として再使用しない。

## v0.5と実機ホスト

`learning/context_gate.py`が効果の獲得/利用/訂正、`learning/experience.py`が報酬対照。`tests/test_adaptive_v05.py`は未知対0、独立個体、知識混入、復元、訂正と安全を検査する。旧コードと旧結果は残す。v05独立評価は`experiments/v05/`、凍結設定はresults/v05/selection.json。目的曲線は評価中もオンライン更新を続けるので、横軸は事前学習エピソード数であり総feedback回数ではない。

Labはapp（非同期UI）、overlay（描画/実移動）、session（ActionIntent照合）、client/brain（IPC）、gateway（許可I/O）、storage（private保存/死亡台帳）へ分ける。`./script/build_and_run.sh`が唯一の通常起動経路。研究用PySide6は`lab/pyproject.toml`だけに置く。macOS CIにLab11テストと型検査を追加し、Windowsは頭脳の互換CIを保つ。
