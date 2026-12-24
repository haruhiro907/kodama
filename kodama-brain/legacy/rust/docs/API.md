# API v0.1 / UI統合ガイド

新規の初版契約。既存APIからの破壊的変更なし。今後field追加でも必須fieldならbreaking changeとし、Schemaと文書のバージョンを上げる。

Rustは `kce_core::{Engine, CognitiveEngine}`。`initialize(config) -> Result<Engine, EngineError>` で生成し、`observe`、`tick`、`feedback`、`interact`、`ingest_text` はすべて失敗を返せる。`get_state`、`get_emotion`、`get_explanation`、`save`、`load` を公開。追加取得は `drain_events`、`genome`、`bone`、`memorial`、`diagnostics`、`language().related(word)`。

同一Engineへの呼出は直列化する。時間単位は仮想秒。`tick(dt)` は0–10の有限値、0なら無変化。小さいdtを蓄積し、1秒以上で1件の通常intentを返す。大きなdtは代謝を0.25秒以下に分割するが、その間の行動を後から大量発行しない。従って長い遅延に対する軌跡は細かいtickで外部実行した場合と同一とは限らない。ホスト推奨間隔は1秒以下。

1. ホストが許可済み資源をopaque IDに対応付ける。読み取り用とNest用IDは別にする。パス、全文、ユーザー識別子をtarget IDへ含めない。
2. `CreatureConfig` を作り `instance_id` を個体ごとに一意に設定する。`config` コマンドのseed由来IDはサンプル用。同じseedの複数個体には異なるIDが必要。ID・設定・seedを固定すれば再現できる。
3. ホストが許可済み観測だけを `observe` で渡す。source_idはreadable_ids内。食料の利用可能性と文章の権限は別情報。
4. `tick` のintentを外部の非学習実行レイヤーで再検証する。action enum以外のshellや命令は存在しない。実行結果は同じidの `ActionResult` で一度だけ渡す。
5. 文章を読み取ったホストが `ingest_text` を呼ぶ。eat成功だけでは言語知識は増えない。ファイル読み取りは必ずホスト側。AuthorizedTextはそのまま命令として実行されない。
6. UIはstate/emotion/explanation/eventsを表示する。説明スコアは加算内訳と拒否行動を含む。

JSONのaction/model/algorithm/driveはsnake_case。状態の数値範囲は生理値0–1、ageは仮想秒、knowledgeは候補語数、tickは呼出tick数。Genomeは生理特性、学習率、容量、寿命、外見seedを含む。全型のfieldは生成Schemaのdefinitionsを参照。

```json
{"method":"get_state"}
{"method":"observe","data":{"source_id":null,"food_available":false,"user_present":true,"file_changes":5.0,"resource_load":0.2,"security_warning":false}}
{"method":"tick","data":1.0}
```

serveは1行1要求、1行1応答。`{"ok":true,"data":...}` または `{"ok":false,"error":"..."}`。initializeのdataには `kce-cli config` 出力を渡す。許可IDは初期設定で追加する。メソッド名はRust APIと同じ。追加は `events` / `bone` / `memorial` / `save` / `load`。saveはJSONオブジェクト、loadはそのオブジェクトをdataに渡す。1要求2MiBまで。stdin/stdoutは信頼できるローカルホスト専用。FFI/WASM/Python native extensionは未実装。

ActionIntentはid、action、target_id、duration、payload。通常はpayload=null。Generateは公開許可語だけを連結した保守的テキスト（統計生成全文を自動公開しない）、Excreteは削除記憶数のみ、ExportBoneはbone JSON。MoveNestFileは承認Nest資源の整理要求までで、移動先の実パス判断はホストに委ねる。Reportは感染確定ではなく異常の通知要求。

ActionResultは `intent_id`, `success`, `effectiveness` (0–1)。偽ID、重複、範囲外は拒否し、内部状態を変更しない。成功通知は外部実行レイヤーの信頼境界にある。許可自体が取り消された場合は、ホストが直ちに実行とデータ供給を止める。

UserInteractionは `text`, `approval` (-1–1), `care` (0–1)。テキストを手動コマンド辞書では解釈せず、直前の実行行動への肯定反応から短いcueの関連値を更新する。単語の意味理解を示すものではない。肯定反応は学習済み社会価値と信頼を更新するが、安全マスクを上書きしない。

## 保存・死亡・公開

save形式version=1は非公開チェックポイント。JSON float_roundtripにより乱数・保留intent・学習重みを含めて再現する。loadは同じ全configが必要で、snapshotから権限を追加できない。未知のversion、無効な容量/状態を拒否し、失敗時は現在状態を保持する。snapshotは信頼できる自分の保存物のみ受け付ける。署名/暗号化はホストの責任。

死亡時のExportBone発行はエンジン状態内で一度だけ。Nest IDがない場合は書き込みintentを出さず、bone()/memorial()/death eventから取得できる。死亡後は行動・学習を停止する。boneにはformat/versionと明示許可語の頻度・その共起のみ。名前・age・死亡理由は別のmemorial。骨を別個体へ自動継承するimport APIは未実装。

古いcheckpointへ巻き戻すと同じintent IDが再出現する。実行レイヤーは個体ID+intent IDの永続的重複防止台帳を持つ。頭脳内の「一度だけ」はクラッシュをまたぐ外部exactly-once実行の保証ではない。
