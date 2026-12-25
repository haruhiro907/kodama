# 数式・ハイパーパラメータ・制約

## 恒常性

`homeostasis/dynamics.py`: D(s)=Σw_i |s_i-target_i|^p。quadraticはp=2、nonlinearはp=3。urgentはenergy/hunger/fatigueの危険域に追加二乗罰則。trust/age/knowledge/memory_loadは回帰対象に含めない。

HomeostaticBenefit=D(s)-D(predicted_state)。行動学習のrewardは代謝前から結果反映後までのD差を[-1,1]にclipする。累積D差は望遠和になるため、性能指標の主軸は時間平均Driveにする。

## 線形学習

`learning/linear.py`: Q(s,a)=clip(w_a·x,-2,2)。xはbiasとenergy/hunger/fatigue/boredom/loneliness/stress/trust/fear/memory_loadの10特徴。`w_a += α clip(r+γQ'-Q,-2,2) x/max(1,||x||²)`、重みは[-3,3]。α=.12、γ=.9。Banditはγ=0。Qは安全候補の最大Q'、SARSAは実際に次に選んだ行動のQ'で遅延更新。死亡時はbootstrap=0。

ρ<1のretentionは重み減衰で、再適応を速める可能性と忘却の不利益がある。`learning/lin_ucb.py`は対角Aによる近似LinUCB。Aii=ρ(Aii-1)+1+x_i²、b_i=ρ b_i+r x_i。平均値とα_ucb sqrt(Σx_i²/Aii)を分ける。一般の完全行列LinUCBと等価ではない。Thompson/SARSA(λ)/Dyna-Qは未実装。

## Utilityと継続

`utility/evaluator.py`: 生理利益 + .18×学習値 + count探索 + .025×性格 + 社会値 - cost - risk。探索bonus=.05×遺伝的curiosity/sqrt(行動回数+1)。ε=.04のランダム探索は安全域でのみ使用。どちらも危険行動の許可にはならない。

`utility/action_selection.py`: legacy hysteresis=.025を維持し、adaptive、minimum duration、completion、options、switch costを比較。完了条件は全モデル共通。緊急時は継続を解除する。options候補は内部状態に基づく継続と終了であり、食料探索→接近→食事を完全に学習した階層SMDPではない。実行レイヤーとのackは各intentで受ける。

## 世界モデル

`world_model/transition.py`: Welfordによる行動別残差平均・M2。平均はn/(n+8)で縮小、不確実性は残差標準偏差+.1/sqrt(n+1)。未観測は.2。`planner.py`はbeam幅3で1/3/5段を比較し、.9の割引と不確実性罰則を加える。点予測は確率校正をしていない。

## 言語と接地

`language/character_model.py`: legacyは各文脈のcountと下位確率を( count + 2×下位確率 )/(total+2)で補間。PPM-C候補はdistinct数によるescapeとexclusionを用いる。未知Unicode scalarへの確率質量を残す。文字集合すら未観測のとき生成は空。

候補語は頻出2–5文字、共起は文書内。`knowledge_graph.py`はPPMI=max(0,log2(Cij ΣC/(Ci Cj)))と頻度ベースの最短経路分割。これはUnigram LMのEM学習、意味理解、事実抽出ではない。SVD/分散表現は未実装。

`social/grounding.py`: 未知cueを保留し、実行された行動に関連付け、後から来たapprovalで更新する。1回の実行に対する評価は一度だけ消費。表層bigram Jaccardによる類似cue転移、不確実性、関連分布のentropyを返す。legacyは旧Rustの直前行動への共起方式を保持する。定型の開発者説明は学習言語から生成せず数値から組み立てる。

## 容量・安全

記憶128件、感覚8件、文脈4096件、遷移総数32768、候補2048件、共起4096辺、公開許可語256件、cue128件。候補入替を有効にすると低頻度の未許可候補256件を除き新規獲得枠を空ける。文脈全体の高度な忘却・意味的圧縮は未実装。

安全マスクは独立した決定論的処理。報酬連打や探索値は許可集合を変えない。生成intentは公開許可語だけ。snapshotと私的な統計生成は秘密を再構成し得るため非公開。

## v0.3: 逐次信念

`cognition/belief.py`: 対象ごとの資源確率pを保持し、初観測前はNone。経過dtで事前確率を `p_prior=.5+(p-.5)exp(-dt/12)` に戻す。観測zの正しさqは報告reliabilityと結果からの校正を混ぜた値（既定は.75、.5–.99に制限）。`p_new=p_prior P(z|food)/(p_prior P(z|food)+(1-p_prior)P(z|no-food))`。矛盾を数え、陰性観測なのに履歴が存在を支持する場合の安全な再探索へ加点。失敗結果は不存在の断定ではなく確信の低下。正確な再探索の結果はホストが明示的な高reliability観測として返す。実際の真値を直接読み込まない。

これは軽量な二値filterで、完全なPOMDPのbelief探索や校正保証ではない。急変時には古い信念が誤りを長引かせる。強い食料無しマスクと緊急時の探索禁止は維持しているため、完全な誤観測耐性を主張しない。

## v0.3: 目的、基本行動、SMDP

`cognition/goals.py`: 本能の欲求ベクトル `[max(hunger,1-energy), fatigue, boredom, loneliness]` から目的を選ぶ。目的達成・8行動上限・大きな競合欲求・緊急時に終了する。基本行動のスコアに `.45×目的欲求の予測改善 + .15×目的内Q` を加える。目的内Qのcontextは目的/観測された食料/energy・fatigue区分/直前の基本行動で、決め打ちした行動列はない。

目的内TD: `Q(g,c,a) += .15[r + .9 max Q(g,c',a') - Q(g,c,a)]`、達成/死亡時はbootstrap=0。可変長option終了時: `Q_option(c,g) += .15[Σ(.9^t r_t) + .9^τ max Q_option(c',g') - Q_option(c,g)]`。τは実行結果を受けた経過秒数。出生時の両辞書は空であり、ゼロ訪問と学習済みゼロ価値は区別する。目的・終了条件は本能で、組合せの価値だけを学習する。学習した計画価値の寄与は独立の研究ablationで評価する。

## v0.3: 文脈接地と概念

`social/context_grounding.py`: cue/空腹・疲労の文脈/実際の行動/delta/後続approvalを一回対応させる。`association += .2(approval-association)` と行動別回数を保持し、少数経験の関連を縮小する。未知のcueは表層bigram Jaccard≥.4の場合だけ転移し、既知文脈に重み1、異なる文脈に.1。positive関連の分布entropyと証拠量から信頼度を算出する。これは校正済み意味確率ではない。有限128関連、概念リンク32件/関連。内部stateの変化と概念IDを保持し、骨へ自動公開しない。

`cognition/concepts.py`: 7生理値の経験deltaを最近傍prototypeへ逐次割当て。距離>.12なら上限32まで別clusterを形成し、既存中心は `center += max(.02,1/n)(delta-center)`。睡眠時に距離<.035の一組を併合し、最大64の別名を保持する。分類名や語の意味を事前登録せず、行動共起とdeltaだけを記録する。経験の統計的な分割であり、人間の概念理解を立証するものではない。

## v0.3: 生涯学習と適応世界モデル

`learning/replay.py`: 本人生涯の直近32経験から、睡眠時に最大4件を再生する。Bandit/対角LinUCBを対象とし、訪問順序に依存するQ/SARSAへは適用しない。旧好みを保持する利点と反転後の干渉を別々に測る。外部からの研究用記憶は初期化に使わない。

`world_model/adaptive.py`: 対象ID×actionごとの経験残差cellを上限128で保持。既知の生理効果は既存dynamicsに残す。cell平均を初回1、以後η=.15のEMAで更新し、分散は `(1-η)(var+η error²)`。予測補正はn/(n+4)で縮小。未観測cellは補正0/不確実性.2。結果は実行時の対象へ結び付け、新しく観測した別対象へ誤って反映しない。

`cognition/decision.py`: adaptive_horizonが有効なら上位3候補の不確実性が全て.06未満のときだけ設定された3/5段へ拡張し、それ以外は1段。経験のある候補だけを長く予測する。計算量と実Driveの利益は別に評価する。長い計画を既定で有利としない。

## v0.4の数式と実装

`cognition/executive/controller.py` の `GOAL_FOCUS_WEIGHT=.45`, `UTILITY_SCALE=1.45` により、`B=(D(s)-D(pred(s,a))+.45*(need_g(s)-need_g(pred(s,a))))/1.45`。`U=B+L+(curiosity+personality-cost-risk)/1.45+retrieval+information`。旧social項は再加算しない。目的の生理対応は本能だが、cueとの対応は誕生後のContextGroundingのみ。行動価値・世界残差・検索経験も誕生時には空。

L有効時の有界補正、Cの変化点検出、Mの検索、Pの情報価値はEXECUTIVE_CONTROLLER.mdと各同名ソースに対応する。Lのnは行動ごとの訪問数、error_emaは実結果と予測の差の二乗EMA。CのRMS残差誤差は `sqrt(mean((residual-cell.mean)^2))`、CUSUMは `max(0,previous+error-.015)`、4経験以降に.08を超えると更新率を一時的に.5へ上げ、その後.15へ戻す。検出後も古い環境を一つ保存して再帰を比較する。n/(n+4)と時間減衰を使う予測は、固定EMAより必ず優れるものではない。

Iの確信度は正の推定上位2値の相対marginと、文字bigram Jaccard≥.4の経験量から `margin*n/(n+4)`。margin<.25はAMBIGUOUS、確信度≥.5はUNDERSTOOD。これは統計的な関連性の指標で、校正済みの意味理解確率ではない。原cueの手動正解表を実行時に持たない。研究の正解表は外部採点だけで使用する。

## v0.5の効果ゲートと報酬対照

`ContextLearningGate`の未知セルは存在せず、本能の効果係数1を使う。実行結果のy=success?effectiveness:0を、初回1、その後0.2のEMAで更新する。既観測4回以上で|y-mean|>0.6なら0.5で訂正する。平均、EMA分散、予測二乗誤差、成功EMA、最終tick、訂正回数を保持。mean=0は既知の失敗効果であり未知ではない。

係数は`1+c*(mean-1)`、cはfixed=.5、bounded=1、shrink=n/(n+4)、uncertainty=shrink/(1+4*variance)、context=uncertainty*2^(-age/1024)/(1+error)。cは利用量の代理値であり校正確率ではない。係数は[0,1]、Executiveの学習残差は[-.5,.5]で有界。本能利益Iと効果予測利益Pから`U=I+clip(P-I,-.5,.5)+spontaneous`を作る。world/Qを二重加算しない。実行効果がホストから観測されない環境への一般化は未検証。

reward_modeの対照は従来の代謝前後Drive差、行動直前/直後Drive差-.008、目的完了を初めて横切ったときの+.1、`-.008+Drive(before)-.9*Drive(after)`。最後はPhi=-Driveのpotential項を含むが、clipと有限エピソード・再初期化のため最適方策不変性を主張しない。高Driveで停滞しても正のshape報酬になる場合があり既定採用しない。外部approvalは接地/社会評価へ渡し、生命報酬と同一視しない。LinUCBにはGenome.learning_rateが作用しない。長期creditは既存Q/SARSA/SMDPとの診断に限り、新しい大規模learnerを足していない。
