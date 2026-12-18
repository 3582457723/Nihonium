# Nihonium Browser for ALTOS

Nihonium Browser は、QEMU で動く ALTOS 向けの日本語ブラウザです。ALTOS 側に小さな x86-64 アプリを入れ、同じ PC 上の Chromium で HTML、CSS、JavaScript を処理します。**利用中はホスト側のプログラムも起動しておいてください。**

![Nihonium Browser の新しいタブ。富士山と湖を背景に検索欄とショートカットを表示](docs/nihonium.webp)

## ホストで試す

Python 3.11 以降と、日本語を表示できるフォントが必要です。リポジトリを展開したディレクトリで実行します。

```sh
python -m venv .venv
```

Linux と macOS では `source .venv/bin/activate`、Windows PowerShell では `.\.venv\Scripts\Activate.ps1` で仮想環境を有効にします。

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python nihonium.py --preview
```

プレビューでは Tk を使って、ALTOS に送る前の画面を直接操作できます。ウィンドウのサイズは `--preview --width 640 --height 480` のように指定できます。プレビュー中は TCP サーバーを起動しません。

- Debian 系で日本語やプレビューに必要なものが不足している場合は、`fonts-noto-cjk`、`python3-tk`、`python3-venv` の有無を確認してください。プレビューにはデスクトップ環境も必要です。
- Chromium は環境変数 `NIHONIUM_CHROMIUM` が指す実行ファイル、PATH 上の `chromium` / `chromium-browser`、Playwright 付属版の順で選択します。対応するシステム版を使う場合、Chromium のダウンロードは省略できます。サンドボックスを利用できる一般ユーザーで実行してください。

## ALTOS に入れる

[ALTOS App Engine](https://github.com/Altice-kun/ALTOS-App_Engine) のソース取り込みに対応した ALTOS、Clang、LLD と QEMU が必要です。公開 SDK には OS 本体やカーネルは含まれません。

1. このリポジトリの **`NIHONIUM` フォルダー** を、ホスト上の ALTOS プロジェクトの `System Apps` にコピーします。`System Apps/NIHONIUM/app.toml` と、その隣の `main.c`、`splash.h` が必要です。
2. 上で準備した仮想環境で、Nihonium のディレクトリから `python nihonium.py` を実行します。端末は開いたままにします。
3. 別の端末で ALTOS プロジェクトに移動し、`python build.py run` を実行します。QEMU のユーザーモードネットワークから `10.0.2.2:11130` 経由でホストのループバックに接続できる設定を使います。
4. ALTOS のスタートメニューから **NIHONIUM** を開きます。実行承認が有効なら ALTOSecurity で確認し、TCP と前景描画の権限を使用できるようにします。
5. `ENTER HOST PIN` が表示されたら、ホストの端末に出た6桁を ALTOS 側に入力します。6桁目で自動接続します。PIN は接続ごとに変わり、2分間・1回限り有効です。

終了は右上のメニューから「ブラウザを終了」を選びます。ホストの待ち受けも終えるには端末で Ctrl+C を押してください。

## 操作

| 操作 | 方法 |
| --- | --- |
| 検索・移動 | アドレスバーまたは中央の検索欄に入力して Enter。ドメインのみなら HTTPS を使用 |
| タブ | ＋で追加、×で閉じる。右上の下向き矢印で一覧を表示。最大12タブ |
| ブックマーク | アドレスバーの星で登録・解除。右のしおりから一覧を表示 |
| 履歴 | 時計のボタンで直近100件を表示。リストから全消去が可能 |
| 表示と検索の設定 | 「カスタマイズ」で夕暮れ・朝霧・月夜、Google・DuckDuckGo・Bing、ショートカットを選択 |
| キー操作 | Ctrl+L でアドレスバー、Ctrl+T で新規タブ、Ctrl+W で閉じる、Ctrl+R で再読み込み、Ctrl+D でブックマーク |

小画面では一部の操作を右上のメニューにまとめます。ALTOS ではキーコードを受け取れる組み合わせだけが使えます。ゲストからの文字入力は ASCII に対応しています。日本語のページはホストのフォントで表示します。

## データと利用範囲

- ホスト上の Chromium がサイトに接続します。ブラウザ画面とサイトは別の BrowserContext で動作します。HTTPS の証明書検証と Chromium のサンドボックスを有効にしています。
- 接続先は信頼できるローカルの QEMU 環境を想定しています。待ち受けは `127.0.0.1:11130` の1セッションだけです。**ゲストとホスト間の画面・入力転送は暗号化されません。** ポートを LAN やインターネットに公開しないでください。サイトから見たネットワークの到達範囲はホストに依存します。
- ブックマーク、ショートカット、背景、検索エンジンをホストの `~/.nihonium/settings.json` に保存します。`--profile 別のファイル名.json` で分離できます。閲覧履歴と Cookie はセッションを終了すると破棄されます。履歴一覧の消去は各タブの戻る・進むや Cookie には影響しません。
- 初期版では音声転送、ファイルの送受信、拡張機能、ゲスト側の日本語 IME に対応していません。動画や動きの激しいサイトでは転送が追いつかない場合があります。Chromium 本体はリポジトリに含まれません。

## 起動しないとき

| 症状 | 確認する点 |
| --- | --- |
| HOST OFFLINE | ホストの通常起動、他の接続、ポート、ゲストの TCP 権限、QEMU のネットワークを確認して Enter で再接続 |
| PIN REJECTED | 2秒以上待って Enter を押し、新たに表示された PIN を入力。Esc で終了 |
| 描画権限に関するメッセージ | 起動元がアプリに前景ウィジェットかゲームキャンバスの権限を与えているか確認 |
| Web ページの読み込みエラー | ホストのネットワーク、時刻、信頼済み証明書、URL を確認 |

## ビルドと検証

[検証した SDK](https://github.com/Altice-kun/ALTOS-App_Engine/tree/99a23920b4fb8b8c3f29c1b925b00e68f757d4b87c8414c289d353e75c8d79c8) を隣の `ALTOS-App_Engine` ディレクトリに配置し、Clang と ld.lld を PATH に追加して実行します。

```sh
python ../ALTOS-App_Engine/tools/app_engine.py build NIHONIUM
python ../ALTOS-App_Engine/tools/app_engine.py inspect NIHONIUM/dist/NIHONIUM/APP.ELF
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Debian 13 x86-64、Python 3.12、Clang/LLD 19、Chromium 156 で確認しました。通常ビルドと SDK の System Apps 取り込みで同一の静的 ELF が生成されます。ELF を事前ビルドしていない場合、その実行テストはスキップされます。

`tests/test_elf.py` では Unicorn 上で実際の ELF を実行します。ALTOS のシステムコールをテスト用に再現し、実際の TCP 接続、PIN、キー入力、Chromium が JavaScript で描いた色の受信を検査します。**ALTOS 本体を QEMU で起動した実機相当の結合テストは未実施です。** 対応する権限、入力イベント、実行時間の制限は利用するカーネルでも確認してください。

[ホストとゲストの通信仕様](docs/protocol.md) · [Apache License 2.0](LICENSE)
