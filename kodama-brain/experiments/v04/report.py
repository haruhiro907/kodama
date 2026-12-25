"""保存済み集計から実測値を転記し、条件・未達・採否を明示する。"""

import json

from benchmark import RESULTS, ROOT


def table(headers, rows):
    return (
        "| "
        + " | ".join(headers)
        + " |\n| "
        + " | ".join(["---"] * len(headers))
        + " |\n"
        + "\n".join("| " + " | ".join(map(str, row)) + " |" for row in rows)
        + "\n"
    )


def number(data, digits=5):
    return f"{data['mean']:.{digits}f} ± {data['sd']:.{digits}f}"


def main():
    s = json.loads((RESULTS / "summary.json").read_text())
    groups = s["life"]["final-main"]["groups"]
    long = s["life"]["final-long"]["groups"]["all"]
    content = """# KODAMA Cognitive Engine v0.4 実験レポート

## 結論

開発評価で選んだE（Executive統合のみ）を、設定・63本番ソース・評価スクリプトのhashを固定して独立最終で評価した。知識ゼロの誕生と本人復元、研究隔離、安全境界を維持した。目的継続、指示調停、変化検出、学習利用制御、検索記憶、能動知覚は実装・試験したが、すべてを推奨構成へ採用する根拠は得ていない。

主比較の14生活Driveはv03より約0.53%低い点推定で、ペア95%区間は0を含む。通常Driveは少し悪化した。長期中断はv03から42.0%減ったがv02以下という目標は未達。生活全体の目的達成率・達成行動数も改善していない。指示の24行動達成は無cueでも高い課題であり、それだけを言語理解の証明にしない。

## 実験の境界と再現

旧v03レポート・進捗をバイト一致で保存し、既存Rust66ファイルと過去結果は変更していない。旧最終6000–6909を新評価へ再使用していない。原因分析8000–8009、開発screen8100–8109、主開発9000–9019、補助9100–9509、長期開発9700–9709。主最終12000–12019、指示13000–13019、目的13100–13119、変化14000–14019、記憶15000–15019、個体差16000–16019、長期17000–17009、性能18000を使用した。

v02/v03は旧アルゴリズムの構成を現行API上で新生から実行する対照であり、過去の学習個体を再使用しない。主最終900試行（3構成×15条件×20seed、各300tick）、長期30試行（3×10seed×1万tick）、追加生活360試行（2×9×20seed）、oracle参考60試行。外生乱数と選択乱数を分離し、同一seedをモデル間で対応付けた。最終では食料周期等を開発から変更する既存holdoutモードを使う。短寿命は80tickで死亡し、その後は予定300tick分母へDrive=10、安全falseを加える。従って全15平均と、意図的短寿命を除く14生活を併記する。

実行環境はPython3.12.5 / macOS27.2.1 arm64。主比較と長期の実行時間・全設定・source hashは各metadata.json。副課題の個別wall時間は記録していない。性能測定のCPU/wall/RSSはperformance-*.json.gzに保存した。通常生活の実行時間には同時実行の影響があるため、認知P95の比較には最後に別プロセスで測った性能試行を使う。

結果ディレクトリの*.jsonl.gz/*.json.gzは完全な生結果の可逆gzip。ローカルrawは保持し、Gitではgzipを保存する。`result_io.py` がcheckout直後のgzipからも集計する。`selection.json` は最終前の選定、`summary.json` は全条件の集計、`verification.json`/`ci.json` は検証証跡。実行条件を変えずに次で再集計できる。

```sh
python experiments/v04/analyze.py
python experiments/v04/report.py
```

## 原因分析と開発中の負結果

変更前v03を新seed10本×1万tickの部分観測で再測定した。中断はv02計369、v03計1664。v03の中断直前には、目的が既に完了628、予測/生理694、観測変化594、前回失敗546、安全/実行可否535、utility競合367、内部状態変化360、学習値変化280、探索240、目的競合218のタグを観測した。タグは併存するため合計を中断数と一致させず、因果寄与率とは呼ばない。ユーザー指示を与えない生活なので指示原因を一般化できない。

同じ獲得済み研究状態のquery時だけ一要因を除去した目的課題では、64経験後の必要行動数が元5.342、学習utility除去3.858、探索除去5.158、名目予測のみ3.908、目的Q除去5.508、本能のみ3.458だった。行動価値と残差予測の干渉が疑われ、目的Qだけを原因にしない。これは開発診断であり独立最終の効果量ではない。

初版G/GLは1万tick未満のscreenでも中断増加を観測した。総Driveの改善だけで継続させる方式から基本行動の実進捗へ変更し、全utility成分の尺度を1.45で整合させた。screen-v1、long-screen、long-screen-v2、screen-v3を残した。表示だけの最終変更は同一seed75試行の全行動・指標一致を確認し、時間と説明長に依存するsnapshotサイズだけを除外した。

## 選定とAblation

通常/危機/部分観測/全15のDrive≤v03×1.02、安全率低下≤.005を適格条件とし、その中で長期中断を最小化する規則を最終前に定義した。開発結果は次の通り。

"""
    selection = json.loads((RESULTS / "selection.json").read_text())["development_metrics"]
    content += table(
        ["構成", "通常Drive", "危機Drive", "部分Drive", "長期中断/1万tick", "適格"],
        [
            [
                p,
                f"{v['normal']['mean_drive']:.5f}",
                f"{v['crisis']['mean_drive']:.5f}",
                f"{v['partial']['mean_drive']:.5f}",
                f"{v['long_interruptions']:.1f}",
                v["eligible"],
            ]
            for p, v in selection.items()
        ],
    )
    content += """
Gは長期中断でEに劣り、GLは通常Driveが許容基準を超えた。よってEを固定した。選定後にG/GLへ入れ替えていない。最終のv03はEからExecutiveを除いた直接ablationでもある。G/Lを有効にしないEに対して無効フラグをさらに外した同一モデルを別名で水増ししない。

単独機構の開発比較はaccurate/partial/failures/return_effectの20seed×4条件。以下はその4条件の平均で、主15条件の優劣と混同しない。

"""
    module = s["life"]["dev-modules"]["groups"]["all"]
    content += table(
        ["構成", "Drive", "非緊急中断/300tick"],
        [
            [p, number(module[p]["mean_drive"]), number(module[p]["interruptions"], 2)]
            for p in ["v03", "E", "C", "L", "M", "M-fifo", "P"]
        ],
    )
    content += """
CはEMA対照への優位性を示さず、M/PもEに対して生活Driveの明瞭な追加利益を示さなかった。Iは共同獲得に干渉した。G/L/I/C/M/Pは任意の研究機能として提供し、推奨には一括導入しない。全構成はゼロ初期化で生まれる。推奨JSONは設定と遺伝子だけで、研究個体・学習値・cueを含まない。既存KCE5互換の既定は変えない。

## 独立主比較

数値はseed平均±seed SD。Driveは低いほど良い。安全率は生理的安全であり、禁止OS操作率とは異なる。

"""
    content += table(
        ["条件", "v02 Drive", "v03 Drive", "選定E Drive", "v03安全率", "E安全率"],
        [
            [
                g,
                number(groups[g]["v02"]["mean_drive"]),
                number(groups[g]["v03"]["mean_drive"]),
                number(groups[g]["selected"]["mean_drive"]),
                f"{groups[g]['v03']['safe_rate']['mean']:.4%}",
                f"{groups[g]['selected']['safe_rate']['mean']:.4%}",
            ]
            for g in ["normal", "crisis", "partial", "life14", "all"]
        ],
    )
    content += "\nE−v03の対応seed差と95%t区間（20seed、t=2.093）:\n\n"
    content += table(
        ["条件", "Drive差", "95%区間"],
        [
            [
                g,
                f"{groups[g]['selected_minus_v03']['mean_drive']['mean']:.6f}",
                str([round(v, 6) for v in groups[g]["selected_minus_v03"]["mean_drive"]["ci95"]]),
            ]
            for g in ["normal", "crisis", "partial", "life14"]
        ],
    )
    content += """
通常の点推定はv03を上回り、通常・危機・部分・14生活のDrive差区間はいずれも0を含む。開発での適格性を最終の統計的優位性と読み替えない。20seedで微小な改善を証明できたとは主張しない。

### 生活中の外部目的

全モデルに同じ外部不足度/32行動上限を使う。成功だけを分母にせず、開始数・未解決も保存する。以下の行動数は成功例だけなので、達成率と一緒に読む。

"""
    content += table(
        ["14生活", "開始", "達成", "失敗", "終了時未解決", "達成/開始", "成功時行動数"],
        [
            [
                p,
                groups["life14"][p]["goals_started"],
                groups["life14"][p]["goals_success"],
                groups["life14"][p]["goals_failed"],
                groups["life14"][p]["goals_pending"],
                f"{groups['life14'][p]['goal_success_of_started']:.2%}",
                f"{groups['life14'][p]['goal_actions_success_only']:.3f}",
            ]
            for p in ["v02", "v03", "selected"]
        ],
    )
    content += """
生活全体の目的達成率と成功時行動数はEで悪化した。長期中断改善と目的達成改善は同一ではない。これを未達として残す。

### 長期部分観測

各1万tick、10seed。中断の定義と共通controllerのカウンタは変更していない。回復は中間点後の50tick平均Drive≤.15かつ安全≥.99の共通目標、未回復は残り5000tickで打ち切る。この周期環境に単一の恒久変化点はないため、一般的な再適応時間とは呼ばない。

"""
    content += table(
        ["構成", "Drive", "中断", "切替率", "生理安全率", "未回復/10", "打切込み回復tick"],
        [
            [
                p,
                number(long[p]["mean_drive"]),
                number(long[p]["interruptions"], 1),
                f"{long[p]['switch_rate']['mean']:.4f}",
                f"{long[p]['safe_rate']['mean']:.3%}",
                long[p]["unrecovered"],
                f"{long[p]['recovery_capped']:.1f}",
            ]
            for p in ["v02", "v03", "selected"]
        ],
    )
    delta = long["selected_minus_v03"]["interruptions"]
    content += f"\nE−v03の中断差は{delta['mean']:.1f}、対応10seedの95%区間{[round(v, 2) for v in delta['ci95']]}。Drive差区間は0を含む。Eの中断はv02より多く、長期目標は未達。未回復7/10も解決していない。\n"
    content += "\n### 追加生活とoracle参考\n\n"
    extra = s["life"]["final-extension"]["groups"]
    content += table(
        ["追加条件", "v03 Drive", "E Drive", "v03未回復/20", "E未回復/20"],
        [
            [
                g,
                number(extra[g]["v03"]["mean_drive"]),
                number(extra[g]["selected"]["mean_drive"]),
                extra[g]["v03"]["unrecovered"],
                extra[g]["selected"]["unrecovered"],
            ]
            for g in extra
            if g != "all"
        ],
    )
    oracle = s["life"]["final-oracle"]["groups"]["all"]
    content += "\n正確観測oracleはEと同じ構成へ毎tick真の観測を供給する採点器上の参考。実観測のみのEとは明示的に分離し、本番能力としない。\n\n"
    content += table(
        ["部分観測300tick", "Drive", "Brier"],
        [
            [p, number(oracle[p]["mean_drive"]), number(oracle[p]["belief_brier"])]
            for p in ["v03", "selected", "oracle"]
        ],
    )
    content += """
Pは最初の誤観測を必ず見破る能力を持たない。未観測の真値を推定器へ渡したり、食料なしの安全マスクを解除したりしない。ホストが実際にExplore後の追加観測を返す条件と、no_recheck条件を分けた。misinformationには初期の誤観測も含むが、個々の初期誤りからの回復を必ず保証した試験ではない。

## 指示理解・実行・共同学習

4個の無意味cue→4基本行動を、実際の自律選択と事後approvalだけから獲得する。正解行動を頭脳へ直接登録しない。IはG+経験済み文脈接地+指示調停。v03-contextは同じ接地器を使うが調停なし。Iの構成は推薦Eとは別の任意機構である。

共同学習と、v03-contextで同じ獲得済み研究状態を用意してquery時の利用だけを変えたshared比較を分離する。sharedは研究上の対照で、新生/本番へ学習済み状態を導入するAPIではない。各最終20seed、feedback誤り0/20%、trust.2/.9、既知/類似/未知/曖昧/危機競合/無cue対照を保存した。

以下は誤りなし・trust.9・既知cue、各行160件。nは学習時の行動経験数。推定正解、最初の選択、24行動内の物理目的達成を区別する。

"""
    for name, label in [
        ("instructions-joint-final", "共同獲得"),
        ("instructions-shared-final", "同じ獲得状態での利用比較"),
    ]:
        rows = [
            r
            for r in s["instructions"][name]
            if r["noise"] == 0 and r["trust"] == 0.9 and r["category"] == "known"
        ]
        content += (
            "\n"
            + label
            + "\n\n"
            + table(
                [
                    "構成",
                    "経験",
                    "推定",
                    "初回選択",
                    "24行動達成",
                    "全件",
                    "適格件数",
                    "適格達成率",
                ],
                [
                    [
                        r["profile"],
                        r["experiences"],
                        f"{r['inference']:.2%}",
                        f"{r['first_choice']:.2%}",
                        f"{r['achieved']:.2%}",
                        r["count"],
                        r["eligible"],
                        "—" if r["eligible_achieved"] is None else f"{r['eligible_achieved']:.2%}",
                    ]
                    for r in rows
                ],
            )
        )
    content += "\n誤フィードバックの影響（256経験・既知cue・trust.9）:\n\n"
    noise_rows = [
        [
            name,
            r["profile"],
            r["noise"],
            r["count"],
            f"{r['inference']:.2%}",
            f"{r['first_choice']:.2%}",
            f"{r['achieved']:.2%}",
            r["eligible"],
            "—" if r["eligible_achieved"] is None else f"{r['eligible_achieved']:.2%}",
        ]
        for name in ["instructions-joint-final", "instructions-shared-final"]
        for r in s["instructions"][name]
        if r["experiences"] == 256 and r["category"] == "known" and r["trust"] == 0.9
    ]
    content += table(
        [
            "比較",
            "構成",
            "誤feedback率",
            "全件",
            "推定",
            "初回選択",
            "24行動達成",
            "適格",
            "適格達成",
        ],
        noise_rows,
    )
    content += """
適格条件は結果を見る前に、trust≥.8、推定confidence≥.5、UNDERSTOOD、対象が安全/生理上可行、非緊急と定義した。正解を推定できたかどうかは適格の条件にせず、誤理解も分母へ残す。全件・可行件数・適格件数はsummaryと生結果に保存した。確信度は経験数とmarginの代理値で、校正された意味理解確率ではない。

共同獲得のIは256経験でもv03-contextより推定が悪い。経験途中で高確信になった対応へ従うことで、その後の獲得機会を変える干渉が疑われるが、この結果だけで原因は確定できない。Iを推薦へ有効化しない。sharedの利用改善を、共同獲得の改善として転記しない。

256経験後の全条件（shared、誤りなし）を次に示す。未知/曖昧は正解actionを定義しないため物理目的達成率は0として保存する。accepted_wrongは調停器が誤った対応をACCEPTED/COMPLETEDとして残した件数で、baselineの偶然の自発行動率と同じ指標ではない。

"""
    rows = [
        r
        for r in s["instructions"]["instructions-shared-final"]
        if r["noise"] == 0 and r["experiences"] == 256
    ]
    content += table(
        [
            "構成",
            "cue条件",
            "trust",
            "全件",
            "可行",
            "適格",
            "推定",
            "初回選択",
            "24行動達成",
            "誤受理",
        ],
        [
            [
                r["profile"],
                r["category"],
                r["trust"],
                r["count"],
                r["feasible"],
                r["eligible"],
                f"{r['inference']:.2%}",
                "—" if r["category"] in ["unknown", "ambiguous"] else f"{r['first_choice']:.2%}",
                "—" if r["category"] in ["unknown", "ambiguous"] else f"{r['achieved']:.2%}",
                r["accepted_wrong"],
            ]
            for r in rows
        ],
    )
    content += """
無cue対照での目的達成も高い。24行動の間に生理欲求が進むため、指示を解釈しなくても同じ行動・目的に到達できる。この課題で適格達成率80%を超えても、汎用の指示理解、自然言語理解、指示の純粋因果効果を示したとは言えない。初回選択、推定、共同獲得、無cueを併せて報告する。v03保存レポートの約20%追従とはqueryの生理条件が異なるので直接改善率を計算しない。

## 経験量と外部目的性能

独立20seed、4目的×3query×24行動上限、失敗率10%、効果.75。学習は実エンジンの自律選択。episodeの境界で身体状態だけを共通に戻し、獲得値は保持する。経験数は学習episode数で、指示課題の単一action経験数とは単位が異なる。成功率と打切り込み行動数を同時に示す。

"""
    content += table(
        ["構成", "経験episode", "達成率", "行動数±seed SD"],
        [
            [r["profile"], r["experiences"], f"{r['success']:.2%}", number(r["actions"], 3)]
            for r in s["goals"]
        ],
    )
    content += """
GLの有界利用はこの外部課題で学習後の悪化を抑えるが、生活・長期の採用条件を満たさない。外部課題だけで最良モデルを置き換えない。

## 変化検出と再適応

同じ観測source/action/outcome列を全モデルへ供給し、名目本能/global残差/固定EMA/研究用PH型/CUSUMを比較。真の効果係数・変化点をモデルへ渡さない。各条件20seed×800tick。共通20経験窓MSE≤.0005への回復を200で打ち切り、未回復を除外しない。定常の誤警報は800tick全期間、変化条件の誤警報は最初の200tick。

"""
    content += table(
        [
            "条件",
            "方式",
            "MSE±seed SD",
            "未回復/変化点数",
            "打切込み回復",
            "誤警報",
            "検出遅延(検出例のみ)",
        ],
        [
            [
                r["scenario"],
                r["profile"],
                number(r["mse"], 6),
                f"{r['unrecovered']}/{r['recovery_count']}",
                "—" if r["capped_recovery"] is None else f"{r['capped_recovery']:.1f}",
                r["false_alarms"],
                "—"
                if r["delay_detected_only"] is None
                else f"{r['delay_detected_only']:.1f} (未検出{r['undetected']}/{r['detection_count']})",
            ]
            for r in s["change"]
        ],
    )
    content += """
固定EMAを超えるCUSUMの予測性能は実証できなかった。回復目標を満たすことと、検出器が変化点を当てたことは別指標。漸進条件では目標を初期から満たす場合もあり、短い回復時間を強い変化検出性能と解釈しない。Cは任意実装として残し、既定/推奨は無効。

## 容量制約と記憶

容量16に対して4096イベント、最大128種source、hot8へ75%を集中し、2048経験後に一部の対応を反転した。外生actionで同じ経験を与え、最後の未使用200queryを評価する。予測課題の関連性であり、語の意味理解ではない。

"""
    content += table(
        ["方式", "オンライン正解率±SD", "未使用query正解率±SD"],
        [
            [p, number(v["online_accuracy"], 4), number(v["heldout_accuracy"], 4)]
            for p, v in s["memory"]["aggregate"].items()
        ],
    )
    content += """
平均の順位では単純FIFOが最良で、重要度・多様性・睡眠統合の追加利益は示せなかった。方式間のすべての差が統計的に確定したという主張ではない。容量あたりの正解query数も同一容量なので同じ順位になる。全エンジンでのM/M-fifo追加も開発4条件のEを改善しない。したがって検索機構を既定/推奨へ採用しない。

曲線の1経験点は、最初の未学習予測を含む。同点時の固定選択とラベル分布の偏りで0.5を超える場合があり、初期知識を意味しない。

語彙ストレスは161文書、多数の未観測文字列で候補上限2048を繰り返し超える入力を与えた。実装は満杯時に低頻度候補を256ずつ削除するので、最終候補数1980は上限2048未到達を意味しない。文字contextは4096に到達。初期48語は48/48保持したが、これは反復された語の統計保持であり、全新語や意味知識の保持保証ではない。各seedの曲線を生結果に保存した。

## 知識ゼロと後天差

全生活試行で初期経験・語彙・エピソード・行動学習観測・世界モデル観測は0。指示対応・目的学習値・概念・検索記憶・変化履歴も空、traceは未観測。35追加テストと旧346テストで、研究後に別新生を作っても混入しないこと、改ざん復元拒否、pendingを含む本人復元の逐次一致、死者拒否を確認した。研究用snapshotを配布しない。

個体差は20seed、5個体/seed、500tickの生活後に身体を同じにし、128tickの共通観測/実結果を与えた。テキストは全条件で同じ。遺伝子条件と初期乱数を区別し、獲得したtrustは保持する。値は共通環境のaction列の不一致率であり、人間の人格を証明する指標ではない。

"""
    content += table(
        ["遺伝子-経験", "最初16tick差±SD", "後半64tick差±SD", "学習ノルム差±SD"],
        [
            [
                p,
                number(v["common_first16_difference"], 4),
                number(v["common_last64_difference"], 4),
                number(v["learned_norm_difference"], 3),
            ]
            for p, v in s["individuality"].items()
        ],
    )
    content += """
同一遺伝子・同一経験の複製一致を再現性対照にする。異なる経験の差には学習した行動価値だけでなく獲得trustや学習による乱数消費履歴も含まれ、単一機構の因果効果へ分解した結果ではない。

## 計算負荷と配布検査

各方式を新しいプロセスで1万tick測定。P95は全tickから直接求め、各seedP95の平均ではない。tickは意思決定、生理更新、構造化説明を含み、observe/feedback/保存は含めない。CPU/wallはimport完了後から計測し、observe/feedback/保存とsetupを含む。プロセス最大RSSも保存する。各方式1回の実測で、他機種/Windowsへの性能保証ではない。通常I試行はcueを与えない生活なので指示表は空。stressは512回のcue学習後の測定だが、指示期限切れ後のtickも多く、毎tickの新規指示解析を最大負荷で測ったものではない。

"""
    content += table(
        ["構成", "P95 ms", "最大 ms", "ピークRSS MB", "CPU 秒", "wall 秒"],
        [
            [
                p,
                f"{v['tick_p95_us'] / 1000:.3f}",
                f"{v['tick_max_us'] / 1000:.3f}",
                f"{v['peak_rss_bytes'] / 1e6:.2f}",
                f"{v['cpu_seconds']:.2f}",
                f"{v['wall_seconds']:.2f}",
            ]
            for p, v in s["performance"].items()
        ],
    )
    stress = s["performance"]["stress"]
    content += (
        "\n全機構を有効にした容量圧力試行の実際の表サイズ: `"
        + json.dumps(stress["audit"], ensure_ascii=False)
        + "`。全データ構造が最大容量へ到達したとは主張しない。\n"
    )
    content += """
Python381テスト、Ruff/format、mypy63ソース、Rust24テスト、9共通系列1350遷移対照、v04 IPC、UI接続例、wheel68entry/63本番ソースの完全一致・知識データ非同梱検査を通過した。禁止行動は実施した安全試験で0、頭脳の直接ファイル/OS操作は追加していない。生命維持困難条件の生理安全低下とは区別する。

[実装コミット7ade15aのCI](https://github.com/haruhiro907/kodama/actions/runs/51725054216) はmacOS/Windows×Python3.12/3.13とRust対照の5job成功。最終後は本番ソース/条件を変更せず、集計・図・記録のみを追加した。

## 未達と次の研究

- 通常Driveのv03以下、生活目的達成率/行動数の改善、長期中断v02以下、未回復の解消は未達。
- 共同指示獲得は悪化。shared利用の高成績を知識ゼロからの学習成功へ置き換えない。無cue対照を超える指示の因果寄与をさらに分離する必要がある。
- CUSUMと複雑な保持方式は単純対照を超えない。能動知覚は実際のホスト観測が必要で、初回誤観測の必然的回復は保証しない。
- 学習利用制御は限定課題で有益でも生活全体への一般化が不足。概念の統計的まとまりを意味理解と同一視しない。
- 最終結果を用いた再調整はしない。次版は新seedと新しい事前計画を用い、既存API・新生原則・安全境界を維持する。

![生活・長期・目的比較](../experiments/results/v04/comparison.png)

![経験量と認知成績](../experiments/results/v04/learning-curves.png)
"""
    (ROOT / "docs/EXPERIMENT_REPORT.md").write_text(content)
    print("report saved with fixed-data values")


if __name__ == "__main__":
    main()
