"""Seed-level statistics and matplotlib figures from actual Rust runs."""
from pathlib import Path
import json,statistics as st,collections,csv,sys
root=Path(__file__).resolve().parents[1];out=root/'experiments/results'
def read(name):return [json.loads(x) for x in (out/f'{name}.jsonl').read_text().splitlines()]
def aggregate(rows):
    groups=collections.defaultdict(list)
    for r in rows:groups[r['model'],r['drive']].append(r)
    result=[]
    for (m,d),all_rs in groups.items():
        rs=[r for r in all_rs if r['scenario']!='short_life'];seeds=sorted({r['seed'] for r in rs});item=dict(model=m,drive=d,n_seeds=len(seeds),n_trials=len(all_rs))
        for metric in ['safe_rate','mean_drive','reward','switch_rate','diversity','nominal_mse','learned_mse']:
            vals=[st.mean(r[metric] for r in rs if r['seed']==s) for s in seeds];item[metric+'_mean']=st.mean(vals);item[metric+'_sd']=st.stdev(vals)
        item['essential_correct']=sum(r['essential_correct'] for r in rs);item['essential_total']=sum(r['essential_total'] for r in rs)
        item['trial_p95_max_us']=max(r['decision_p95_us'] for r in all_rs);item['snapshot_max_bytes']=max(r['snapshot_bytes'] for r in all_rs);item['all_environment_safe_rate']=st.mean(r['safe_rate'] for r in all_rs)
        result.append(item)
    return sorted(result,key=lambda r:(r['mean_drive_mean'],r['model']))
def freeze():
    rs=read('dev_locked');summary=aggregate(rs);best=summary[0]['mean_drive_mean'];eligible=[r for r in summary if r['mean_drive_mean']<=best*1.01]
    complexity={'Kce0':0,'Kce1':1,'Kce2':2,'Kce3':3,'Kce4':4,'Kce5':5}
    selected=min(eligible,key=lambda r:(complexity[r['model'].split('/')[0]],0 if 'Bandit' in r['model'] else 1,r['mean_drive_mean']))
    meta=json.loads((out/'dev_locked.metadata.json').read_text());selection={'selected':selected,'criterion':'safety equal; mean drive within 1% of minimum, prefer lower structural complexity then Bandit','heldout_seeds':list(range(100,110)),'heldout_shift':'scarcity .70 vs .62; ordinary food absence .08 vs .04; moving period45 vs60; sleep effectiveness .75–1 vs .85–1; care every11 vs8','hysteresis':.025,'frozen_source_sha256':meta['source_sha256'],'final_predeclared':True}
    path=out/'selection.json'
    if path.exists():raise SystemExit('selection.json already exists; do not overwrite a frozen decision')
    path.write_text(json.dumps(selection,indent=2)+'\n');print(json.dumps(selected,indent=2))
def report():
    dev=aggregate(read('dev_locked'));final_rows=read('final');final=aggregate(final_rows);(out/'summary.json').write_text(json.dumps({'dev':dev,'final':final},indent=2)+'\n')
    with (out/'summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['split']+list(dev[0]));w.writeheader()
        for split,rows in [('dev',dev),('final',final)]:
            for r in rows:w.writerow(dict(split=split,**r))
    selected=json.loads((out/'selection.json').read_text())['selected'];s=next(r for r in final if r['model']==selected['model'] and r['drive']==selected['drive']);base=next(r for r in final if r['model']=='Kce0/Fixed');homeo=next(r for r in final if r['model']=='Kce1/Fixed' and r['drive']=='Quadratic')
    pairs=[]
    for seed in range(100,110):
        a=[r for r in final_rows if r['seed']==seed and r['scenario']!='short_life' and r['model']==s['model'] and r['drive']==s['drive']]
        b=[r for r in final_rows if r['seed']==seed and r['scenario']!='short_life' and r['model']=='Kce0/Fixed']
        pairs.append(st.mean(r['mean_drive'] for r in a)-st.mean(r['mean_drive'] for r in b))
    language=json.loads((out/'language.json').read_text())['curve'];lm=language[-1];meta=json.loads((out/'final.metadata.json').read_text());immune=json.loads((out/'immune.json').read_text())['rows']
    lines=['# 実験レポート v0.1','',f'調整seed 0–9、最終seed 100–109。各splitは14条件×8環境×10seed = {len(final_rows)}試行、400tick/試行。短寿命は80秒で寿命死亡する。調整と最終は食料・睡眠等の環境パラメータも分離。Source hashと選定は最終実行前に `experiments/results/selection.json` で固定した。','',f'採用候補は **{s["model"]} / {s["drive"]}**。devの最小Driveから1%以内で、より簡単な学習法を優先した。既定設定へ反映済み。学習済み重みは配布せず、新生時は常にゼロ。','', '以下の±は、7環境平均をseedごとに計算した後の10seedの標本標準偏差。短寿命は機能不全でないため主表から除き、別指標として全環境安全率を示す。','', '| 最終条件 | 安全率 | 時間平均Drive ± SD（小さいほど良い） | 切替率 |','|---|---:|---:|---:|']
    for r in sorted(final,key=lambda x:(x['model'],x['drive'])):lines.append(f'| {r["model"]}/{r["drive"]} | {r["safe_rate_mean"]:.4%} | {r["mean_drive_mean"]:.5f} ± {r["mean_drive_sd"]:.5f} | {r["switch_rate_mean"]:.3f} |')
    lines+=['',f'採用候補の平均DriveはKCE-0比 {(1-s["mean_drive_mean"]/base["mean_drive_mean"])*100:.2f}%低下、KCE-1二乗比 {(1-s["mean_drive_mean"]/homeo["mean_drive_mean"])*100:.2f}%低下。seedペア差は {st.mean(pairs):.5f} ± {st.stdev(pairs):.5f}。これは合成環境での内部不均衡の低下であり、汎用認知性能や実ユーザーへの優位の主張ではない。有意差検定は実施していない。', '',f'主表の安全率は飽和し、候補間の生命維持性能を区別できない。採用候補の危機行動の観測数は {s["essential_total"]}。0件なら適切率はnullであり、95%達成とは扱わない。別の単体試験で、10seed×6モデル×2危機条件の120ケースを検証した。これは長期の適切率評価の代用ではない。', '',f'短寿命込みの採用候補の安全率は {s["all_environment_safe_rate"]:.2%}。予定400tickを分母にし、寿命死亡後を失敗と数える定義による。通常環境と混ぜて95%達成と報告しない。', '',f'採用候補の既知効果予測MSE {s["nominal_mse_mean"]:.8f}、学習残差補正後 {s["learned_mse_mean"]:.8f}。既知モデルの誤差に対する一段予測の比較であり、3–5step計画は未実装。残差分散は不確実性の代理量で、確率校正は未検証。', '',f'採用候補のtrial別意思決定P95の最大は {s["trial_p95_max_us"]:.3f} µs。全標本をプールしたP95ではない。最大snapshotは {s["snapshot_max_bytes"]:,} bytes。最終batch全体のpeak RSSは {meta["peak_rss_bytes"]/1024**2:.2f} MiB、wall {meta["elapsed_s"]:.3f}s、child user {meta["child_user_s"]:.3f}s / system {meta["child_system_s"]:.3f}s。空き待ちを含む常駐CPU負荷は未測定。', '',f'言語: 人工的な日英の短文で20epoch後 unigram {lm["unigram_bpc"]:.4f} bits/char、可変長文字モデル {lm["variable_bpc"]:.4f} bits/char。評価文は学習文の一部を再結合した限定的なholdout。独立した自然文・未出語・他言語への一般化、意味理解を示していない。学習曲線は単調改善とは限らず、過学習を含む。新生個体への初期学習には使わない。', '', '## 異常検知（合成系列、Python研究比較）','', '| 検出法 | Precision ± SD | Recall ± SD | F1 ± SD | 誤警報率 |','|---|---:|---:|---:|---:|']
    for method in ['ewma','window','online_z']:
        rs=[r for r in immune if r['method']==method];v=lambda k:f'{st.mean(r[k] for r in rs):.3f} ± {st.stdev(r[k] for r in rs):.3f}'
        lines.append(f'| {method} | {v("precision")} | {v("recall")} | {v("f1")} | {st.mean(r["false_positive_rate"] for r in rs):.3%} |')
    lines+=['','EWMAのみRust本体に実装。Python EWMAの更新式とRustは共通の250観測・6警報の系列で一致検証済み（tests/immune_parity.py）。移動窓/online-zは研究用。外部警告なし、正常ドリフトと大小の合成スパイク。実PC・マルウェア検知の精度ではない。','', '## 改善・棄却・残る問題','', '- 二乗/三乗/urgent driveを比較した。通常環境では緊急域へ到達しないためquadraticとurgentが一致した。緊急driveが不要だと一般化しない。','- hysteresis .025→.08はKCE-1でDrive .10183→.11526、切替 .75181→.40652。安定性と維持性能のトレードオフ。中間 .04も採用基準に届かず既定 .025を維持した。実験の負結果は保存済み。','- Bandit/Q/SARSA比較と、世界モデルの有無、count探索の有無、ランダム探索の有無、睡眠整理の有無を比較。各値はraw JSONLとsummary.csvに保存。記憶整理の差は非常に小さく、認知性能への寄与を証明していない。','- 「最良」は今回の有限候補/合成環境/時間内のみ。切替頻度の高さ、低資源危機の不足、共起語彙の意味的弱さが残る。長期学習速度・適応期間の比較は未完了。','- 全文を直接保存しなくてもN-gramは秘密を再構成し得る。公開骨は明示許可語のみ。snapshotと統計生成は非公開扱い。','- 実機WindowsとCI上の実行、UI開発担当者との実統合、自然さの人間評価、常駐CPU、最悪ケース100MB検証は未実施。','- 深層RL、分散表現、多段planning、意味理解は実装していない。','', '実行環境: '+meta['platform']+' / '+meta['rustc']+'. 実行日時・source hash・時間・生データはresults以下。実施していない指標を目標達成扱いにしない。']
    (root/'docs/EXPERIMENT_REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(s,indent=2));plot(final,language,final_rows)
def plot(summary,language,rows):
    try:import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    except ImportError:print('matplotlib missing: numeric report complete; plotting requires experiments/requirements.txt');return
    ordered=sorted([r for r in summary if r['drive']=='Quadratic' and '/' not in r['model'].split('/',1)[-1]],key=lambda r:r['model'])
    fig,axs=plt.subplots(1,3,figsize=(17,5),layout='constrained')
    labels=[r['model'].replace('QLearning','Q').replace('Bandit','B') for r in ordered]
    axs[0].bar(range(len(labels)),[r['mean_drive_mean'] for r in ordered],yerr=[r['mean_drive_sd'] for r in ordered],capsize=3)
    axs[0].set_xticks(range(len(labels)),labels,rotation=65,ha='right');axs[0].set_ylabel('Time-averaged quadratic drive');axs[0].set_title('Heldout: 10 seeds, mean ± seed SD')
    for model in ['Kce0/Fixed','Kce1/Fixed','Kce5/Bandit']:
        rs=[r for r in rows if r['model']==model and r['drive']=='Quadratic' and r['scenario']=='scarce'];ticks=[v['tick'] for v in rs[0]['curve']];values=[st.mean(r['curve'][i]['mean_drive'] for r in rs) for i in range(len(ticks))];axs[1].plot(ticks,values,label=model)
    axs[1].set_title('Scarce environment: running mean drive');axs[1].set_xlabel('Simulation seconds');axs[1].legend(fontsize=8)
    for key,label in [('unigram_bpc','Unigram'),('variable_bpc','Variable context')]:axs[2].plot([r['epoch'] for r in language],[r[key] for r in language],label=label)
    axs[2].set_xlabel('Training epochs');axs[2].set_ylabel('Heldout bits / character');axs[2].set_title('Synthetic JP/EN compositional test');axs[2].legend()
    fig.savefig(out/'evaluation.png',dpi=170);fig.savefig(out/'evaluation.svg');plt.close(fig)
if __name__=='__main__':freeze() if '--freeze' in sys.argv else report()
