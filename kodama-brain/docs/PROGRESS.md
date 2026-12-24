# v0.2 開発進捗

## 実装済み

Python3.12パッケージ、共通Pydantic型、既存JSON APIと任意のversion/id、stdin/stdout bridge、外部UI側timeout例。恒常性、代謝、個性、感情、信頼、有限記憶、睡眠整理、死亡・公開骨・private snapshot。線形Bandit/Q/SARSA、対角LinUCB、retention、一段残差世界モデル、1/3/5段beam候補。文字統計、PPM-C escape/exclusion候補、候補語・共起、PPMI、頻度による分割、時間順を保持したcue接地。EWMA/window/online-zを本番で切替可能。

## 検証済み（最終評価前）

273 Pythonテスト。9共通入力列・1350遷移でRust/Pythonのaction/state/score/weights/world/rngが1e-10以内。旧Rust v1 snapshotの復元。旧v0.1の使用済み最終条件70試行でKCE-5のDrive/安全率/切替/予測MSEが一致。使用済みseed100–109は新モデル選定には使っていない。

## 採用・棄却

調整200–209で14環境×10seed×10条件=1400試行、統合2候補280試行、horizon比較90試行。Driveと安全率を保つ候補の中から、LinUCB+completion+新言語/接地+online-zの統合候補を選定。継続時間の固定と切替コストはDrive悪化のため棄却。5段計画は精度/行動利益と速度の理由で既定にしない。不要中断の50%削減は調整側で未達（統合候補は約32%減）。

再適応時間の初版集計に変化前窓が入る不具合を発見。旧adaptation-v02.jsonを保存し、分析対象から除外してadaptation-v02-corrected.jsonを再計測。両者を混同しない。whole-engineのrecovery_ticksはモデル自身の終盤水準を基準にした参考指標であり、候補間の再適応優位を断定する指標には用いない。

## 最終評価・長期・性能（完了）

最終seed1000–1009で11モデル×14環境=1540試行。調整と異なる環境設定を使用し、選定候補を最終で変更していない。通常7＋危機6の13環境でKCE-5 Drive .167133→KCE-10 .161379（3.44%改善）、中断661→533（19.36%減）。全14環境ではDrive .727822→.722438、中断664→535。通常Driveだけは.097164→.097391と僅かに悪化。不要中断50%減は未達。全切替率も改善していない。

追加新生危機は各1000件、両モデルとも正観測750/750・誤観測0/250・全体75%。生活側の危機60/63=95.24%だけで包括的95%達成としない。健康死亡0、意図した短寿命死亡は10例/モデル。

1万tick×20試行は全て完走。1環境の調整seedでKCE-10中断39.59%減。独立専用プロセスの全1万tick標本でKCE-10 P95 .344125ms、peak RSS34.88MB、CPU4.056秒。10秒1Hz観測ではCPU .0557%。最大容量・実UI・長時間常駐の保証ではない。

独立自作文章PPM-C9.7161bits/char対可変長11.3612。人工cue課題21.35→25.55%。retention単体の好み反転回復51.4経験対Bandit64.1、LinUCB133.2であり、統合モデルが最速とは言えない。ablationでcuriosity/consolidationのDrive寄与は一様に良くなかった。詳細と全分母はEXPERIMENT_REPORT.md、summary-v02.json/CSV、生データ、図に保存。

## 検証とGitHub連携

ローカル273テスト、Ruff check/format、mypy39ファイル、1350遷移のRust対照、別プロセスUI例を通過。Rust保存物はmanifestの全hashが一致。

初回821d418をtaiseiへpush。macOS Python3.12/3.13の全CI成功、Windows両版は273件目を追加する前の272テストと静的検査に成功したが、デモのcp1252出力で失敗。Rustは24テスト・build・1350遷移比較を通過したが結果フォルダ未作成で最後の保存に失敗。JSON ASCII escaping、保存先作成/既存結果不変の照合へ修正。Windows文字コードの回帰テストを追加。修正版a113cbeのCIはmacOS/Windows × Python3.12/3.13の4ジョブとRust対照の計5ジョブすべて成功。各Pythonジョブ273テスト、Ruff/mypy、寿命デモ、UI別プロセス例を通過。Rust24テスト・release build・共通1350遷移も成功。結果のジョブ一覧はexperiments/results/ci-v02.json。

最終評価後のソース差分はIPCの型注釈とデモのJSON表記のみ。post-evaluation-typecheck.jsonにhash/diffを記録。認知機構と選定設定は据え置き。使用済みholdoutを調整に再利用していない。

## 未実装・継続研究

完全なSMDP/Options学習、食料探索→接近→摂食の学習階層、Thompson Sampling/SARSA(λ)/Dyna-Q、校正済み確率世界モデル、SVD/オンライン分散表現、意味理解、骨import、言語統計全体の忘却、実ユーザー自然さ評価、実UI担当者とのOS統合。すべての遺伝子の効果が接続済みではない。Windows実機・常駐CPU・最悪メモリは未検証。

次回はこの記録とEXPERIMENT_REPORT.md、selection-v02.jsonを読む。最終に使ったseedを新モデルの最終に再利用しない。Rust保存物を改変しない。

配布wheelをローカルで構築し、39ソースモジュールを収録し実験データ/legacy/testsを含まないことを確認。最後の追記は資料と検証記録のみ。次の研究課題はEXPERIMENT_REPORT.md末尾に列挙。
