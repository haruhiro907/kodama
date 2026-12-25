# KODAMA Lab

正式製品UIから分離したmacOS用研究ホスト。頭脳は別Pythonプロセス、画面・ファイル・保存はLabだけが扱う。頭脳本体へPySide6を依存追加しない。

## 起動

リポジトリの`kodama-brain`で実行する。

```sh
./script/build_and_run.sh
```

初回はパネルで「新しい個体を誕生」を押す。次回から同じ保存領域の本人を自動復元する。初期語彙・経験・接地・環境モデルは0/未観測。保存領域は既定`lab/.private/live`。新生APIはsnapshotを受け取らない。生活中の個体を上書きする誕生ボタンは拒否する。

最初から人工Nestを使う短い研究実験は以下。新しい結果名を使い、個体保存をGitへ入れない。

```sh
../.venv/bin/python -m kodama_lab.app --directory /private/tmp/kodama-my-study --domain research --new --smoke-seconds 660
```

`--profile KCE-5|v02|v03|v04-E|v05`は誕生時だけ選択できる。v05が追加されている場合も実験候補であり既定KCE-5と区別する。復元時には本人の保存設定を使い、指定profileで学習アルゴリズムを変更しない。`--short-life`は研究領域専用90仮想秒、通常は30日。`--speed 4`/`16`は仮想時間の加速で、実時間による長期育成の証拠にはしない。

## 育てる

生命体は112px角の小さな透明Tool窓でデスクトップ上へ表示される。32論理pxの固定絵を96pxへnearest拡大する。歩く/寝る/食べる/遊ぶ/表情/死亡は頭脳の現在行動・状態に対応する。身体以外を大きな全画面ウィンドウで覆わない。

メニューバーからパネルを開く。パネルを閉じても生活は続く。「一時停止」は年齢も止める。「非表示」は同時に停止する。再表示後の再開は明示操作。終了は「安全に終了」。OS sleep等の長いイベント停止を検出すると停止し、経過時間の追いつき代謝は行わない。終了・offline中の年齢は増やさない。

撫でる/遊びに誘う/褒める/否定的反応/話しかけるはUserInteraction。食事はObservationで仮想栄養の有無を伝え、EATの実行結果だけが栄養効果を返す。「休ませる」は静かな環境を観測する操作で、SLEEPを強制せず、「寝て」の意味も登録しない。読書と栄養は独立している。

入力・貼付・ファイル選択・ドラッグ＆ドロップで文章を読ませる。任意の探索は既定無効。「探索フォルダを許可」で選んだ直下最大256件、txt/md/py/json、各32KiB、最大1000回/起動、自律読書60仮想秒間隔。再起動すると探索許可と整理許可を失効する。選択範囲を越えるリンク・親リンク・特殊ファイル・秘密候補を拒否し、読書の文字列をコードとして実行しない。秘密検査はヒューリスティックなので専用の非機密教材フォルダを使う。

巣は専用フォルダを選択可能。排泄物は固定schemaの無機密JSON、骨は公開承認語だけのbone契約。私的な生成文の書出しは未対応として失敗を返す。整理を明示許可した場合のみ、この起動中に自分が生成した排泄物を`organized/`へ可逆移動する。元に戻す操作があり、他人の既存ファイルは動かさない。再起動後もファイルは残り、必要ならFinderでNest内の元位置へ戻せる。恒久削除・shell・外部インターネット・他アプリの内容取得はしない。

## 観察と保存

判断タブに候補Utility・本能利益・実使用学習残差・予測・棄却理由を表示。v05ゲートの候補は`prediction.learning_confidence`と、観測済みなら`effect_observed`を表示する。未観測はキーが存在せず、値0の経験と区別する。確信度は校正確率ではない。

観察の「自然だった」「理解したように見えた」等はカテゴリ記録だけで、学習feedbackへ流さない。意味理解の測定結果として扱わない。ログは時刻・個体ID・config hash・観測ID・行動ID・開始/完了・実結果・reward差・状態・件数のみ。入力原文、探索パス、語彙内容を統計ログへ残さない。

private snapshotには文字統計を含む本人の知識が残る。0600、原子的置換、checksum、latest/previous、プロセスロックを使う。前版は調査用であり破損時に黙って巻き戻さない。死亡はledgerを先に永続化し、古い生存checkpointで復活できない。未完了行動は完了済み台帳にある結果のみ再送し、証拠がなければ失敗とする。IPCが3秒停止すれば成功を捏造せずホストを停止する。

暗号化・バックアップ・OSユーザー間隔離を提供する製品版ではない。private領域と学習済みsnapshotはGit・配布wheelへ含めない。

## 技術選定と実機確認の範囲

PySide6を採用。Qt公式はmacOSの半透明窓にFramelessWindowHintが必要とする。[QWidget](https://doc.qt.io/qt-6/qwidget.html)、[Qt window flags](https://doc.qt.io/qtforpython-6/PySide6/QtCore/Qt.html)に基づき、透過背景・alpha mask・常時前面・フォーカス非取得・非活性時Tool表示を設定した。権限要求は実装しない。自動テストは窓属性とmaskを検査するが、実機のクリック透過保証ではない。

実機でパネル、固定sprite、同一個体の復元、一時停止、読書入力、終了を観測した。Space/Mission Control、物理sleep復帰、複数ディスプレイ、背後アプリへのクリック透過とフォーカス非干渉は未検証。特にQtのmacOSのmask挙動を実機で追加確認する。不能が分かった段階でPyObjC/AppKitの公開NSWindow APIを比較する。[Apple collectionBehavior](https://developer.apple.com/documentation/appkit/nswindow/collectionbehavior-swift.struct)によるSpace所属は別機能で、現在はユーザーがSpaceを作成・割当する。自動切替は行わない。

## 開発検証

```sh
./script/build_and_run.sh --verify
../.venv/bin/mypy src lab/src
../.venv/bin/ruff check src tests examples experiments lab
```

`--debug`はPython fault handler、`--logs`/`--telemetry`は通常起動と同じprivate統計ログを使用する。録画や外部送信を追加しない。Run経路は本人をkillせず、重複起動は保存ロックで拒否する。
