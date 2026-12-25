# v0.5 新生個体・本人復元・研究由来の仕様

## 初期状態の保証

`CognitiveEngine.birth(config)` は設定だけを受け取り、snapshotや骨を引数に取らない。設定のunknown fieldを拒否し、重みや語彙の設定項目は存在しない。`CognitiveEngine(config)` / `initialize(config)` も互換入口として新しい状態を構築する。研究を行う場合は `create_research(config)` を使用する。

| モジュール | 誕生直後 |
|---|---|
| 行動学習 | 重み0、訪問回数0。LinUCBの対角precision=1は正則化の中立事前値で、観測数は0 |
| 言語 | 文字統計、候補語、語彙、共起、公開許可集合が空。生成文字列も空 |
| 記憶 | 感覚・エピソード・再生記憶が空 |
| 接地 | 旧関連・文脈関連・保留cue・実行記録が空 |
| 世界モデル | action別count0、mean/M2=0。対象別cellも空。不確実性.2 |
| 信念 | 対象辞書が空。未観測対象はprobability=None、confidence=0 |
| 目的学習 | activeなし、plan/option価値辞書・訪問数が空 |
| 概念 | prototypeと別名が空 |
| v0.5効果ゲート | cellsが空、observations=0。未観測のmeanはNone。実際に観測した効果0と区別 |
| 個体由来 | origin=production、phase=NEWBORN、experience_events=0 |

本能の既知生理効果、目標状態、行動定義、安全制約、遺伝子、学習率、探索率、観測信頼度の中立な事前規則は許可する。値0を「観測して0だった」とは扱わず、count/辞書存在/Noneで未観測を区別する。設定選定の結果は学習ハイパーパラメータだけであり、研究個体の重み等は含めない。

## 状態と由来

`get_cognition()` は生データを公開せず知識量・由来を返す。NEWBORNは観測、正の時間経過、文章、interaction、feedbackのいずれかでLIVINGになる。RESTOREDは本人復元という由来の表示を保持する。研究はRESEARCHのまま学習し、死亡時のみDECEASEDへ移る。死亡後もorigin=researchは保持する。RESEARCHからRESTORED/productionへ自動昇格しない。`restored_from_snapshot` は研究を含め復元した履歴を別に表す。

| API | 用途 | 条件 |
|---|---|---|
| birth(config) | 本番の新生 | config.purpose=production、初期知識なし |
| create_research(config) | 研究用の新生 | purposeをresearchに固定し、別の状態を構成 |
| restore(data, config, deceased_ids=...) | 生涯データを持つ本人の再開 | 同一ID・同一config・production由来のv3 |
| restore_research(data, research_config) | 研究実験の継続 | research由来のv3 |
| load(data) | 旧互換の同一個体復元 | 同一config。死亡済みの受信個体は拒否 |
| learn_bone(source_id, bone) | 誕生後の明示的な読書学習 | 読取許可ID、検証された公開骨、受信個体が生存 |

骨の頻度や重みをそのままコピーせず、公開語を新しい一回の文字学習入力に変換する。行動価値/世界モデル/接地は移さない。再公開許可は自動で与えない。骨の共起を事実とみなさない。

## 再起動と死亡

通常の再起動では `birth` を呼ばず、ホストが本人のprivate snapshotと死亡台帳を読み、`restore` を呼ぶ。`examples/persistent_life.py` がそのホスト側実装例である。`--new` のときだけUUIDによる別IDを発行し、既存個体を上書きしない。頭脳のsrc/kodama自体はファイルを開かない。`serve`はIPC境界であり、永続保存はUI/ホストの責任である。

```sh
python examples/persistent_life.py --directory /path/to/private-life --new --steps 8
python examples/persistent_life.py --directory /path/to/private-life --steps 2
```

同じ個体の年齢は8→10となり、語彙・学習値・未完了intent・乱数・新しい認知状態が保持される。`--new --steps 0`は別IDの未学習個体を作る。個体IDは遺伝子とは別であり、同一遺伝子の個体にもホストが異なるIDを与える。

死亡は同じengine上で吸収状態。死んだengineへの生存checkpointのloadは拒否する。死亡snapshotの復元は死者の記録表示に限り、tick/観測/学習/feedbackでは復活しない。ホストは死亡台帳をsnapshotより先に永続化し、`restore(..., deceased_ids=...)`へ渡して古い生存checkpointへの巻戻しを拒否する。例のホストはこの順序を採用する。

頭脳には永続ファイルへのアクセス権がないため、別プロセスで新しいengineを作り、死亡台帳を意図的に渡さず古いsnapshotを与える不正なホストを単独では識別できない。死亡禁止の実運用には改ざんされないホスト台帳が必要。snapshotは署名/暗号化された証明書ではなく、本人の信頼済みローカルデータである。研究由来の手動書換えを暗号学的に検出する仕組みは提供しない。

## 旧snapshotと互換性

現行形式はversion4。version3は同じ設定の本人データを追加状態なしで移行する。version1/2には由来情報がないため、通常restoreでは拒否し、明示的な `allow_legacy=True` か既存load経路だけで移行する。`legacy_origin_unverified=True` と表示し、本人と出所をホストが確認する。旧研究用データを本番へ持ち込んではならない。移行を新生と呼ばない。旧Rustへ逆変換するAPIは提供しない。

## 自動検査

`tests/test_newborn_v03.py` は研究個体の学習後に新生を生成し、全知識量0、研究復元経路の拒否、個体間でのmutable状態の非共有、再起動と未完了行動の保持、同じ遺伝子での異なる語彙/行動価値、死亡巻戻し、明示的な骨読書を検査する。`tests/test_mechanisms_v03.py` は未知と0、矛盾、時間減衰、目的終了とSMDP更新、文脈/曖昧/類似/誤評価、未学習の世界モデルを検査する。配布wheelの検査は研究データやsnapshotを禁止する。

## v0.4の追加状態

snapshotはversion4。新生はExecutiveの目的・中断スタック・遷移・指示キュー・検索経験を空、学習誤差と訪問回数を0、判断traceを未観測で生成する。Cの対象別変化履歴と旧レジーム残差も空。保持方式・容量・学習係数などのアルゴリズム設定と独立した乱数初期値だけを許可する。新生の誤差EMAを0と置くのは誤差を既知ゼロと認識したことではなく、observations=0で未経験と区別するためである。

復元はTypeAdapter/Pydantic検証に加え、有限数、時刻、source権限、指示ID、経験回数、遺伝子に対応する容量、配列次元を検査してから確定する。NEWBORNを名乗る保存物へ、目的・指示・trace・記憶・誤差の隠し状態を混入すると拒否する。拒否時は元個体を変更しない。研究から本番への復元、異なる個体IDへの読み込み、DECEASEDの復活は従来どおり拒否する。

新規35テストには新機構をすべて有効にした知識ゼロ、研究後の別新生、pending actionを含む再起動の逐次一致、version3移行、改ざん拒否と原子性、公開説明/骨へのcue非流出を含む。旧346テストも維持する。配布wheel検査は全entryを列挙し、現行63ソースとのバイト一致と、知識ファイル・研究結果・snapshotの非同梱を確認する。

## v0.5とLabの個体管理

保存はsnapshot5。v3/v4の本人を同じ設定のまま復元できるが、旧個体にv05ゲート・報酬規則・獲得利用分離を暗黙に追加しない。新規設定の既定はlegacy/legacy/false。v05のcellはsource×actionごとに実行結果でのみ生成し、未観測係数1は既知生理本能であって学習済み環境知識ではない。回数・分散・誤差・成功EMA・鮮度・訂正回数は本人のprivate保存にだけ含める。セル数128、許可source、有限値、count、時刻とNEWBORNの空状態を復元前に検証する。

Labもbirth/restore/create_research/restore_researchを別経路で使う。liveとresearchの保存領域・由来を照合し、既存領域に--newを指定しても上書きしない。短寿命90秒はresearch限定。通常育成30日。元の個体を消さず別領域で新生を誕生させる。研究のsnapshotや文章統計はパッケージとGitへ入れない。初回は誕生操作、通常起動は自動本人復元。ファイルの探索許可・整理許可は再起動で失効する。

GUIでの静かな環境・世話・栄養供給は外部イベントであり、信頼・感情・学習値の直接書換えではない。観察カテゴリは学習イベントに含めない。停止・offline時間は年齢に加算しない。死亡ledgerをsnapshotより先に保存し、古い生存snapshotの復活を拒否する。死亡した研究個体も新生へ転用しない。通常のsnapshot保存は過去経験を保持し、アプリのコード更新を「新しい命」と扱わない。
