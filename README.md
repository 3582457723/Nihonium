# Nihonium Browser for ALTOS

ALTOS の x86-64 アプリとして動くよう、**Chromium 156 の一部を移植したテキストブラウザ**です。起動、入力、通信、HTML の字句解析、表示を 1 本の静的 ELF 内で処理します。実行時にホスト側の Chromium、Python、描画サーバー、PIN 接続は使いません。

**Chromium 全体の移植は未完了です。** 現在は UTF-8 の HTTP ページをテキストで閲覧できます。HTTPS、V8 による JavaScript、DOM、CSS レイアウト、画像、フォーム送信には対応していません。実際の ALTOS カーネル上での起動は未検証です。

![Nihonium のホーム画面。640×480 の描画出力](docs/home.png)

*画像はビルドした ELF を実行し、ALTOS の画面 API を模擬して取得したものです。* [使い方画面](docs/guide.png) · [160×120 での表示](docs/canvas.png)

## ALTOS への組み込み

ソースフォルダーを取り込める ALTOS 本体と、そのビルド環境が必要です。公開されている [ALTOS App Engine SDK](https://github.com/Altice-kun/ALTOS-App_Engine) 単体には OS 本体は含まれません。

1. [ソース ZIP](https://github.com/3582457723/Nihonium/archive/refs/heads/feat/altos-native.zip) を展開します。
2. 中の `NIHONIUM` フォルダーを、ALTOS プロジェクトの `System Apps` にコピーします。`System Apps/NIHONIUM/app.toml` があることを確認します。旧版を導入済みの場合はそのフォルダーを別の場所に退避してから入れ替えてください。
3. ALTOS プロジェクト直下で `python build.py run` を実行します。起動後、必要に応じて ALTOSecurity でアプリを承認し、スタートメニューから `NIHONIUM` を起動します。

ビルドにはホスト側の Python 3.11 以降、Clang、LLD が必要です。アプリには前面ウィジェットかゲームキャンバスの権限が必要です。外部ページの閲覧には ALTOS のネットワーク接続と TCP 権限、ホスト名を使う場合は DNS 権限も必要です。

## 使い方

ホームの「使い方」と「移植状況」はオフラインで読めます。Web ページを開くには、入力欄をクリックし、信頼できるネットワーク上の `http://` で始まる URL を入力します。

**HTTP の通信内容は暗号化されません。** 個人情報や認証情報を入力しないでください。HTTPS の URL を指定した場合や HTTPS へ転送された場合は、そこで処理を止めます。Chromium のプロセス分離やサンドボックスも未実装です。開発検証用として使用してください。

| 操作 | キー |
| --- | --- |
| アドレスを入力 | `/` または `Ctrl+L` |
| 入力した URL や選択したリンクを開く | `Enter` |
| リンクを順に選択 | `Tab` |
| スクロール | ↑ ↓、`k` `j`、ホイール |
| 次の画面までスクロール | `Space` |
| 戻る、進む | ← → |
| ホーム、再読み込み、使い方 | `H`、`R`、`?` |
| 入力を取り消す | `Esc` |
| 終了 | 入力欄の外で `Q` または `Esc` |

## ビルドとテスト

このリポジトリのルートから実行します。Chromium の移植済みソースとフォントは同梱しています。ビルド時に Chromium 全体を取得する必要はありません。

```sh
git clone --depth=1 https://github.com/Altice-kun/ALTOS-App_Engine.git ../ALTOS-App_Engine
python3 ../ALTOS-App_Engine/tools/app_engine.py build NIHONIUM
python3 ../ALTOS-App_Engine/tools/app_engine.py inspect NIHONIUM/dist/NIHONIUM/APP.ELF
```

テスト用の Python 環境では次を実行します。テストは x86-64 の機械語を Unicorn で実行し、割り込み `int 0x82` を模擬します。通信テストの 1 件だけが一時的にループバック上で HTTP サーバーを起動します。

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests -v
```

[移植したコードと制限、検証記録、必要な OS 機能](docs/PORTING.md) · [上流ソースとライセンス](docs/THIRD_PARTY.md)

Nihonium 独自のコードは [Apache License 2.0](LICENSE) の下で提供します。Chromium、Blink、Mozilla 由来のコードと美咲フォントにはそれぞれの利用条件が適用されます。
