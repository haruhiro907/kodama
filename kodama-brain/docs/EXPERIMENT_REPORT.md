# v0.2 実験レポート（最終集計前）

移行回帰: 9共通列1350遷移、および使用済みv0.1最終条件70試行でPython KCE-5とRustが許容誤差1e-10以内に一致。生データはparity.json、migration-regression.json。旧結果はlegacy/rustに保存。

調整: dev-v02.jsonl 1400試行、dev-integrated-v02.jsonl 280試行、horizon-dev-v02.jsonl 90試行。選定とsource hashはselection-v02.jsonで固定。統合候補の調整側mean Drive=.14910、KCE-5=.15151。不要中断392対579（約32%減）、危機適切率70/73=95.89%。50%削減は未達。

独立文章・cue接地・異常検知・予測・学習速度の各JSONを保存済み。再適応時間の初版に窓混入バグがあったため旧ファイルを除外し、corrected版だけを使用する。最終評価・長期・性能の集計は実行終了後に追記する。未実施の結果は記載しない。
