# Python本番アーキテクチャ v0.5

```mermaid
flowchart TD
 UI[外部UI/許可管理] --> P[JSON Lines / Pydantic検証]
 P --> E[CognitiveEngine: 調停]
 E --> H[既知代謝/恒常性/寿命]
 H --> S[独立した安全候補マスク]
 S --> V[Utilityの内訳]
 L[ゼロ初期化Bandit/Q/SARSA/LinUCB] --> V
 W[残差世界モデル/任意の短期計画] --> V
 M[記憶/個性/社会的接地] --> V
 V --> C[継続/完了/緊急中断]
 C --> I[ActionIntent/説明]
 I --> UI
 UI -->|ID付き実行結果| R[効果/予測誤差/経験更新]
 R --> L
 R --> W
 R --> M
```

`engine.py`は調停のみ。アルゴリズムの数式と更新は各モジュールに分離する。型検証は外部境界と復元時に行い、内部の既知代謝は一時的に0–1外へ変化してからclampする。get_state/get_explanationはコピーを返し、表示用データを変更しても本体を変えない。

本能と遺伝子は宣言した初期条件。言語contexts/候補/共起と行動重み、世界残差、社会関連は空/ゼロ。グローバル可変状態、外部LLM、学習済みTokenizer、ネットワークはない。OS操作は外側。CLIのみ標準入出力を使う。UIサブプロセス例はexamplesに置く。

`controller='legacy'`とKCE-5はRust参照と共通入力で検証する互換モード。KCE-6以降の名称は研究候補であり、数字が高いほど優秀という意味ではない。機構を独立に切替可能にしてablationを行う。min-durationやplanningの採否は実測に従う。

世界モデルは行動別の平均残差を縮小して加える。文脈条件付きモデルや校正済み確率分布ではない。3/5段beamは既知代謝と残差を反復する軽量な候補。毎段の行動可能性を再確認するが、未来の食料位置やユーザー反応は既知として与えない。未知の外生変化を予知できない。

Pythonへの移行では、Rustと一致させる互換アルゴリズムと、改善候補を混ぜない。v0.2で保存形式をversion2へ変更し、現行はversion5。旧v1は明示変換。version2からRustへ逆変換は提供しない。JSONの既存要求field・action名は保つ。

## v0.3の認知階層と由来

```mermaid
flowchart TD
  Host[UI・許可された観測・永続死亡台帳] --> Birth[birth または restore]
  Birth --> Identity[個体ID・production/research由来]
  Host --> Observation[観測値とreliability]
  Observation --> Belief[対象別信念・時間減衰・矛盾]
  Internal[内部状態と欲求] --> Goal[目的Utility・目的終了条件]
  Goal --> Plan[目的内TD・SMDP option価値]
  Belief --> Candidate[既存の許可候補だけを評価]
  Plan --> Candidate
  Cue[未知文字列] --> Grounding[文脈・行動結果・後続の評価]
  Grounding --> Candidate
  World[本能効果 + 対象別の学習残差] --> Candidate
  Candidate --> Intent[ActionIntent]
  Intent --> Host
  Host --> Result[実行結果]
  Result --> Learning[行動学習・目的学習・記憶]
  Result --> Concept[経験deltaのprototype]
  Learning --> Sleep[睡眠時の有限経験再生]
  Learning --> World
```

belief/goal/context grounding/concept/replay/adaptive worldは別々に有効化する。v0.2互換のスコアは既存evaluatorに残し、新しい加算項はcognition/development.pyで調停する。安全候補を新機構で追加しない。食料なしの観測はbeliefだけでeat許可へ変更せず、許される範囲で探索し、ホストの新たな観測を待つ。

誕生と復元の責務はNEWBORN_SPEC.md、数式はALGORITHMS.md、採用/棄却は実験レポートを参照する。個体IDと遺伝子は独立であり、同じ遺伝子でも全学習状態は個別に構築する。

## v0.4: Executiveの任意挿入

```mermaid
flowchart LR
 A[既存観測・生理・安全候補] --> E[Executive Controller]
 G[目的状態と継続] --> E
 I[経験済みcue・指示調停] --> E
 L[学習量・予測不確実性] --> E
 M[有限検索記憶] --> E
 P[実観測に基づく情報価値] --> E
 E --> S[独立した最終安全検証]
 S --> O[ActionIntent]
 O --> H[外部ホストの実行・追加観測]
 H --> F[実結果と経験更新]
 F --> G
 F --> L
 F --> M
 E --> T[判断時の構造化trace]
```

本番63ファイル。Executiveを無効にすると既存のv03/KCE5経路を維持する。推奨Eはv03の信念・対象別世界モデル・睡眠再生にExecutiveを加えた構成。目的継続などは個別の比較用機能として実装し、実証されなかった組合せは推奨にしない。新しいOS/ファイル権限、実行器、ネットワーク機能を頭脳へ追加していない。

## v0.5: 実行効果の学習と研究身体

`learning/context_gate.py`は未知のsource×actionセルを誕生後のActionResultから作り、平均効果を既知生理効果へ掛けて別状態にも適用する。クリッピングされた7次元残差の直接転用と、既知Drive利益に重複するQの加算を、この実験系列では使わない。Executiveの本能利益と実使用残差を分離し、既存の強制安全マスクを最後にも検査する。旧方式はlegacyのまま残す。snapshot5が本人のセルを保存する。

LabのQt描画/交流/EnvironmentObserver/FileGateway/LifeStoreは`lab/`の独立パッケージで、頭脳にはOS・ファイル・GUI依存を追加しない。JSON Linesの子プロセスと単一workerで接続する。private知識と匿名統計・公開boneを分離し、実際の描画/移動/許可ファイル操作の完了だけfeedbackする。正式製品UIとウィンドウ管理の責務は共有しない。
