# Python公開APIとJSONプロトコル v0.2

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

Python snapshotはversion2。Rust v1の同じconfigを明示変換して復元できる。逆方向の変換は提供しない。configが異なるsnapshotや未知versionは拒否し、現在状態は保持する。新生個体への知識継承とは区別し、学習済みsnapshotを初期設定として配布しない。

骨はformat=kce.bone/version1で公開許可語だけ、メモリアルは別。許可語が0なら骨も空。privateのsaveは全文を再構成し得る文字統計を含み、公開禁止。古いsnapshotへ巻き戻すと同じIDが再出現するため、外部実行レイヤーは個体ID+intent IDの永続重複防止台帳を持つ。

## 他ブランチのUI試作

haruhiroブランチのSprint0は `Brain.choose()/reward()/tick_state()` を直接呼ぶ別の試作API。今回そのコードは変更しない。本パッケージをimportだけで置換できるとは扱わず、`examples/ui_client.py` の明示的なobserve→intent→実行→feedbackへ移行する。旧UI actionのwander/approach_cursor/hide等と本契約のmove/approach/fleeの対応は、UI担当者が実行の意味を確認して定義する。自動でOS操作へ読み替えない。
