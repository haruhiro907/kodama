# v0.2 開発進捗

## 実装済み

Python3.12パッケージ、共通Pydantic型、既存JSON APIと任意のversion/id、stdin/stdout bridge、外部UI側timeout例。恒常性、代謝、個性、感情、信頼、有限記憶、睡眠整理、死亡・公開骨・private snapshot。線形Bandit/Q/SARSA、対角LinUCB、retention、一段残差世界モデル、1/3/5段beam候補。文字統計、PPM-C escape/exclusion候補、候補語・共起、PPMI、頻度による分割、時間順を保持したcue接地。EWMA/window/online-zを本番で切替可能。

## 検証済み（最終評価前）

272 Pythonテスト。9共通入力列・1350遷移でRust/Pythonのaction/state/score/weights/world/rngが1e-10以内。旧Rust v1 snapshotの復元。旧v0.1の使用済み最終条件70試行でKCE-5のDrive/安全率/切替/予測MSEが一致。使用済みseed100–109は新モデル選定には使っていない。

## 採用・棄却

調整200–209で14環境×10seed×10条件=1400試行、統合2候補280試行、horizon比較90試行。Driveと安全率を保つ候補の中から、LinUCB+completion+新言語/接地+online-zの統合候補を選定。継続時間の固定と切替コストはDrive悪化のため棄却。5段計画は精度/行動利益と速度の理由で既定にしない。不要中断の50%削減は調整側で未達（統合候補は約32%減）。

再適応時間の初版集計に変化前窓が入る不具合を発見。旧adaptation-v02.jsonを保存し、分析対象から除外してadaptation-v02-corrected.jsonを再計測。両者を混同しない。whole-engineのrecovery_ticksはモデル自身の終盤水準を基準にした参考指標であり、候補間の再適応優位を断定する指標には用いない。

## 進行中

1万tickの長期評価、固定source/選定に対する未使用seed1000–1009・変更環境での最終評価、1000ケース/モデルの新生危機入力評価、PythonのCPU/RSS/P95測定、CI実行。完了後の測定と結論は追記する。

## 未実装・継続研究

完全なSMDP/Options学習、食料探索→接近→摂食の学習階層、Thompson Sampling/SARSA(λ)/Dyna-Q、校正済み確率世界モデル、SVD/オンライン分散表現、意味理解、骨import、言語統計全体の忘却、実ユーザー自然さ評価、実UI担当者とのOS統合。すべての遺伝子の効果が接続済みではない。Windows実機・常駐CPU・最悪メモリは未検証。

次回はこの記録とEXPERIMENT_REPORT.md、selection-v02.jsonを読む。最終に使ったseedを新モデルの最終に再利用しない。Rust保存物を改変しない。
