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
