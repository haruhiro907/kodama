# 認知アーキテクチャ

```mermaid
flowchart LR
  Host[許可と実行を管理する外部ホスト] -->|Observation / AuthorizedText| P[Perception]
  P --> S[内部状態 / Homeostasis / Metabolism]
  S --> U[Motivation / Utility / Personality / Emotion]
  M[Memory / Social learning / Language] --> U
  W[WorldModel / Online learner / Curiosity] --> U
  U --> G[独立した候補マスク Safety]
  G --> I[ActionIntent + Explanation]
  I --> Host
  Host -->|ActionResult ID照合| F[効果更新 / 報酬 / 学習]
  F --> S
  F --> M
  F --> W
```

実装では候補マスクをutility計算前に適用する。巨大な学習値でマスクを解除できない。内部生理への本能効果は既知モデル、実行結果に基づく残差平均・分散は学習モデルとして別管理する。

- `kce-core/types.rs`: バージョン付き共通契約。`lib.rs`: Perception、動機、個性、社会性、説明、感情、Lifecycle、Safetyと統合ループ。`dynamics.rs`: HomeostasisとMetabolism。`immune.rs`: 事前更新スコアのEWMA検出。
- `kce-learning`: ゼロ初期重みの線形Bandit・Q・SARSA、行動別残差のオンライン平均/分散。特徴はbiasと生理状態。Qは許可候補の最大値、SARSAは実際に次回選ばれた行動で遅延更新。終端bootstrapは0。
- `kce-language`: Unicode文字による0–4文字文脈補間（PPM-inspired、厳密なPPM実装ではない）、頻出2–5文字候補、文書内共起、関連候補取得、生成。誕生直後は文字集合自体が空なので生成は空文字。知識ゼロから無意味な文字を出すための人工アルファベットは与えない。
- `kce-memory`: sensory 8件、working 1件、有限episodic memory、報酬/新規性/頻度/経過時間による優先忘却、睡眠時の近接類似記録統合。semanticはlanguage、proceduralはlearner、socialはcoreで保存する。
- `kce-simulator`: OSを使用しない合成環境と実行結果の生成。環境乱数は個体の選択用乱数と分離。
- `kce-cli`: デモ、JSON Lines操作、Schema出力、Rust本体を呼ぶ比較実験。CLIだけがstdin/stdoutを操作し、保存先を選ぶ責任は呼出側にある。

## 設計判断

二乗driveの対象はenergy/hunger/fatigue/boredom/loneliness/stress/health。trustは社会経験、ageは時間加算、knowledgeは学習済み候補数、memory_loadは容量比で更新し、目標への回帰を行わない。好奇心の内部量と探索bonusは分離する。

世界モデルは事前効果への縮小付き残差補正であり、未知効果をゼロから既知と扱わない。観測数が少ないときの不確実性を加算する。生理の緊急制約を適用した上でutilityを評価する。選択間隔は最低1シミュレーション秒。未完了intentは再発行せず、4秒で失敗として学習する。

固定ifを使うのは代謝・寿命・安全マスク・構造上の限界である。通常の選択は連続utilityと学習値による。遺伝子は固定し、経験に由来する重み・信頼・接地候補は別に保存する。外見はseed提供のみ。

初版では個性・動機・感情・社会性は独立crateではなく統合ループ内の交換可能な計算区画である。すべての遺伝子を行動式へ接続したわけではない。多段計画・意味理解・現実PC防衛を完成したとは扱わない。

語彙候補2048件・文脈4096件・共起4096辺などを上限としている。上限後は既存統計の更新を優先し、未知語彙の継続的な入替は未実装。この制約を無制限の知識成長と解釈しない。saveが16MiBを超えるような最悪の文字分布は今回測定していないため、容量飽和時の復元可能性は追加試験が必要。
