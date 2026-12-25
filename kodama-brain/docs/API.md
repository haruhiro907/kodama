# Python公開APIとJSONプロトコル v0.5

Python3.12以上、macOS/Windowsで同じ `kodama.CognitiveEngine` を使う。本番起動は `kodama-brain serve` または `python -m kodama.integration.protocol serve`。Rustは比較・参照用で、Pythonの実行には不要。

```python
from kodama import CognitiveEngine, CreatureConfig
from kodama.core.contracts import Observation, ActionResult

engine = CognitiveEngine.initialize(CreatureConfig.seeded(42))
engine.observe(Observation(user_present=True, file_changes=5.0))
for intent in engine.tick(1.0):
    # 外部の実行レイヤーが許可と対象を検査し、実行する。
    # 実行した後にだけ engine.feedback(ActionResult(...)) を呼ぶ。
    print(intent.model_dump())
```

`observe(Observation)`, `tick(float)->list[ActionIntent]`, `feedback(ActionResult)`, `interact(UserInteraction)`, `ingest_text(AuthorizedText)`、`get_state()`, `get_emotion()`, `get_explanation()`, `save()->bytes`, `load(bytes)->None` を公開。追加取得はbone()、drain_events()、runtime.memorial、language.related(word)。不正入力はValueError/Pydantic ValidationError。公開取得はコピー。呼出は直列化する。

## JSON Lines

旧v0.1の `{method,data}` と `{ok,data}`/`{ok:false,error}` を維持する。v0.2の番号と要求idは任意追加。既存action名・target_id・duration・payloadは変えない。新fieldは既定値を持つ。説明にはprediction/controller_reasonを追加した。未知fieldや無効数値はPydanticで拒否するため、以前無視されていた不明fieldに依存するクライアントは修正が必要。

```json
{"protocol_version":"0.2","id":1,"method":"get_state"}
{"protocol_version":"0.2","id":2,"method":"observe","data":{"source_id":null,"food_available":false,"user_present":true,"file_changes":5.0,"resource_load":0.2,"security_warning":false}}
{"protocol_version":"0.2","id":3,"method":"tick","data":1.0}
```

応答は同じprotocol_version/idを返す。serveはinitialize/observe/tick/feedback/interact/ingest_text/get_state/get_emotion/get_explanation/events/bone/memorial/save/load/anomalyを受け付ける。エラーは元文章や認証情報を反射しない型名中心の通知とする。1要求2MiBまで、超過時は応答してプロセスを終了する。stdoutは応答専用、ログはstderrへ分ける。クライアントの待機時間はexamples/ui_client.pyで5秒、失敗時はプロセスを閉じ、未完了actionを無条件に再実行しない。

## 許可と実行

configのreadable_ids/nest_idsはパスでないopaque ID、相互に分離する。instance_idは個体ごとに一意に指定する。seed由来IDはサンプル用。同じseedから複数個体を作る場合はIDを変える。

eat/探索は承認済みsource_id、生成/整理/排泄/骨はNest IDのみ。文章を読むのは外部ホストであり、eat成功だけでは学習は起きない。AuthorizedTextは許可ID・本文・公開許可語リスト。生理上の仮想的なエネルギー源と、本による言語学習はホスト側で分離してよい。文章を生命維持の唯一の資源とするUI契約は課さない。

ActionResultは一意なintent_id、success、0–1のeffectiveness。存在しないIDや重複は拒否する。期限は4仮想秒。tickは有限な0–10秒、最低1秒の選択間隔。大きなdtは代謝を分割するが、過去に実行しなかった行動をまとめて遡及実行しない。UI側の描画フレームと認知tickは別にする。

継続候補も各1秒intentへのackで扱い、同じactionならUIはアニメーションや目標を継続できる。頭脳はUIやOSの完了を推測して勝手にファイル効果を適用しない。実際の実行前に、ホストが許可取消、Nest位置、symlink、実行可能ファイル禁止を再検証する。

## 保存・公開の互換性

Python snapshotはversion4（v0.3は3、v0.2は2）。Rust v1の同じconfigを明示変換して復元できる。逆方向の変換は提供しない。configが異なるsnapshotや未知versionは拒否し、現在状態は保持する。新生個体への知識継承とは区別し、学習済みsnapshotを初期設定として配布しない。

骨はformat=kce.bone/version1で公開許可語だけ、メモリアルは別。許可語が0なら骨も空。privateのsaveは全文を再構成し得る文字統計を含み、公開禁止。古いsnapshotへ巻き戻すと同じIDが再出現するため、外部実行レイヤーは個体ID+intent IDの永続重複防止台帳を持つ。

## 他ブランチのUI試作

haruhiroブランチのSprint0は `Brain.choose()/reward()/tick_state()` を直接呼ぶ別の試作API。今回そのコードは変更しない。本パッケージをimportだけで置換できるとは扱わず、`examples/ui_client.py` の明示的なobserve→intent→実行→feedbackへ移行する。旧UI actionのwander/approach_cursor/hide等と本契約のmove/approach/fleeの対応は、UI担当者が実行の意味を確認して定義する。自動でOS操作へ読み替えない。

## v0.3の追加と移行

v0.3で導入した形式はsnapshot3、JSON protocol_version 0.3（現在は4/0.4）。旧0.1/0.2の要求も引き続き受け付ける。Observationに `reliability`（0–1、既定.75）を追加した。旧スコアモードはこの値を使わず、beliefを有効にした個体だけが利用する。欠測を `food_available=false` に変換せず、新しい観測がなければobserveを呼ばない。

birth(config)、create_research(config)、restore(data,config,deceased_ids=...)、restore_research(data,research_config)、learn_bone(source_id,bone)、get_cognition()を追加。仕様・初期値・本人/研究由来の境界・死亡台帳・旧形式の扱いはNEWBORN_SPEC.mdを優先する。既存loadは復元として扱い、NEWBORNへ戻らない。死亡個体へのloadは拒否する。

JSONのbirth/initializeは設定だけ、restoreは `{config,snapshot}` をdataとして受け取る。同じIPCプロセス内で既に使用したIDのbirth/initializeは拒否して経験の消去を防ぐ。get_cognitionは由来・知識量・目的成績を返す。learn_boneは `{source_id,bone}` をdataとして受け取り、誕生後の明示的な読書イベントとして扱う。研究個体生成/復元は製品IPCへ露出せずPythonの研究APIに限定する。

```python
config = CreatureConfig.seeded(42, instance_id="unique-id-from-host")
newborn = CognitiveEngine.birth(config)
# ホストがprivate保存した本人データを、通常再起動で復元する。
resumed = CognitiveEngine.restore(newborn.save(), config, deceased_ids=frozenset())
assert resumed.get_cognition()["life"]["phase"] == "RESTORED"
```

再探索のActionIntentを実行したホストは、実際に追加観測できたときだけobserveで結果を返す。reliability=.99は実際の検証済み観測に用い、真値を知る採点器の情報を通常のエージェントへ直接渡さない。ActionResultの成功だけでは資源不存在を確定できない。

## v0.4 Executive API

現在のprotocol_versionは `0.4`、snapshot versionは4。0.1/0.2/0.3要求を維持し、既存のmethod・ActionIntent・feedbackは変更しない。`get_executive()` / JSON method `get_executive` を追加した。

```json
{"protocol_version":"0.4","id":4,"method":"get_executive"}
```

返り値は判断時trace、目的遷移と成績、理解/実行を別軸にした指示状態、検索統計、学習制御の統計。traceのcandidatesは実際に使ったbenefit/learned/spontaneous/memory/information/totalを返す。許可除外、緊急、観測の信頼度、推定確率も含む。初回意思決定前のselected/資源確率は未観測のNone。元cue・本文・検索ベクトルは返さない。表示文は開発者用の固定説明で、個体が文章の意味を習得した証拠ではない。

`executive_policy` が統合入口。`goal_commitment` / `intent_arbitration` / `adaptive_learning` / `episodic_retrieval` / `active_perception` はExecutiveを必要とする。指示調停には `context_grounding=True` も必要。`change_detection` は独立。`memory_strategy` はfifo/lru/frequency/importance/reservoir/diversity/sleep。すべての新機能は既定false、保持方式の既定importanceも機能が無効なら使わない。

UIは指示の `understanding` と `execution` を両方表示する。UNKNOWNと、安全上BLOCKED、生命維持を優先したDEFERRED、低信頼によるDECLINED、実結果で確認したCOMPLETEDを混同しない。曖昧な指示の `request_clarification` はUI用状態であり、頭脳が未習得の自然文を発話する命令ではない。指示キューは4件、期限48tick。元cueはprivate snapshotのみに保持するため公開ログへsnapshotを出さない。

同じ設定のversion3本人snapshotは新しい追加状態を空で復元できる。version3に存在しない機構を復元時に黙って有効化する設定変更は拒否する。version1/2は従来どおり明示的な旧形式移行APIが必要。研究由来、個体ID、死亡台帳はNEWBORN_SPECの制約を維持する。

推奨設定は `experiments/configs/recommended-v04.json`。設定だけを読み、ホストで一意のinstance_idと承認済みID集合を設定して `birth` を呼ぶ。研究結果gzipやsnapshotを初期化へ渡さない。

## v0.5とLab

パッケージ0.5.0、保存形式5。JSON Linesの既存0.1–0.4要求とメソッドを維持する。v05のconfigはlearning_gate（legacy/fixed/bounded/shrink/uncertainty/context）、reward_mode（legacy/action_progress/goal/potential）、acquisition_separationを追加。すべて従来動作が既定。ゲートと獲得利用分離にはExecutiveが必要。ゲートの候補予測にはlearning_confidenceを追加し、effect_observedがないときは未観測。0なら観測した効果0。

KODAMA Labは別配布`kodama-lab`。ホスト私有のmonitor/create_research/restore_researchをLabプロセスにのみ追加する。製品プロトコルの研究由来を迂回してbirthするAPIは追加しない。実行台帳・timeout・個体保存・ファイル許可は頭脳の外側。手順はKODAMA_LAB.md。
