# Python本番アーキテクチャ v0.2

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

Pythonへの移行では、Rustと一致させる互換アルゴリズムと、改善候補を混ぜない。保存形式はversion2へ変更し、旧v1は明示変換。version2からRustへ逆変換は提供しない。JSONの既存要求field・action名は保つ。
