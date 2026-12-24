# 進捗

研究MVPを実装。実験レポートを最終集計中。

実装済み: Rust workspace 6crate、共通型とSchema、未学習初期化、代謝/寿命/感情/個性、独立安全マスク、Utility、Bandit/Q/SARSA、残差世界モデル、有限記憶と睡眠整理、文字N-gramと候補語/共起、信頼とcue関連、EWMA異常通知、公開許可語のみの骨、死亡一度処理、保存復元、JSON Lines bridge、8環境simulatorと10seed比較、macOS/Windows CI定義。

未実装: 多段planning、真の意味理解、オンライン分散表現、語彙PMI・クラスタリング、言語統計の高度な忘却/圧縮、骨import、OS/UI実行レイヤー、FFI/WASM、実ユーザーの自然さ評価、実機Windows検証、常駐CPU計測。

採用棄却: hysteresis .08/.04 は切替を減らしたが、事前に定めたdrive悪化と切替改善条件を満たさず棄却。既定 .025。JSON float_roundtripでcheckpoint再現性を修正。小dtの過剰行動を1秒ゲートで防止。

最良モデル・最終測定・次の課題は集計後にこのファイルに追記する。目標値を実績として記録しない。

## 最終評価を保存した時点

- 現在の採用候補: KCE-5候補 / Bandit / quadratic drive / hysteresis .025 / epsilon .04。ここでのKCE-5はcount探索と既存の有限記憶を組み合わせた段階的実装であり、要求中の高度な記憶モデルを全実装したものではない。
- 調整/最終各1120試行、14条件×8環境×10seed、400tick。最終前にselection.jsonで選定とsource hashを固定。
- 最終の採用候補: 通常7環境の安全率100%、平均Drive 0.09645 ± 0.00616。KCE-0の0.14026比31.23%低下、KCE-1比7.75%低下。短寿命込み安全率90%。危機行動の観測は1件で95%目標の達成判定には不足。
- 予測MSE: 既知モデル .00005844 → 残差補正 .00003055。多段計画は保留。
- 言語: 限定された人工日英holdoutでunigram4.6092→可変文脈0.6176 bits/char（20epoch）。意味理解・自然文での一般化は未検証。
- 性能: 採用候補のtrial別P95最大3.042µs、batch peak RSS3.62MiB。最悪条件、常駐CPUは未検証。
- 検証: Rust24テスト、JSON IPC統合、Rust/Python EWMA250観測一致。cargo clippyで警告なし。macOSローカルのみ。Windows/macOS CIは定義であり未実行。
- 安全試験: 未許可テキスト・対象、偽/重複feedback、権限を増やすsnapshot、不正数値、微小dtによる過剰行動を検証。試験範囲で禁止行動0件。一般証明や実行ホストの安全性保証とは別。
- 保存復元: 未完了intentを含むbytes一致と120stepの同一将来入力で一致。死亡の一度処理と復元も検証。
- 既知の制約: 全遺伝子の動作接続、言語知識の長期忘却、語彙の更新枠が飽和した後の新規獲得、記憶圧縮の認知性能への効果、長期適応速度は不十分。語彙・共起は意味理解ではない。
- 次の研究: 長い食料欠乏を含む未使用の危機系列と1万tick以上の適応試験、切替頻度と維持性能の両立、言語統計の上限到達後の忘却/入替、自然文での独立評価、immuneのonline-z候補の独立holdout。既存のfinal seed100–109を調整用に再利用しない。

生データ/メタデータ/グラフ: experiments/results。APIはdocs/API.md、評価詳細はdocs/EXPERIMENT_REPORT.md。checkpointと研究成果の配布を混同しない。
