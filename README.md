# Nihonium Browser for ALTOS

ALTOS の x86-64 ユーザーモードで動作する、**Chromium 156 の部分移植版**です。通信、HTML の解析、日本語のテキスト表示、リンク移動を単一の静的 ELF で行います。ホスト側の Chromium、描画サーバー、Python プロセス、PIN 接続は実行時に不要です。

![ホーム画面](docs/home.png)

*アプリの描画出力を使った 640×480 の画面例です。* [検証した ALTOS での表示サイズ（160×120）](docs/canvas.png) · [使い方](docs/guide.png)

## 動作範囲

- Chromium から Blink の HTML 字句解析、文字参照、16 進数の文字色解析、URL・ポート解析、HTTP チャンク処理を移植しました。
- ALTOS 本体の SDK を使うと、証明書検証付き HTTPS（TLS 1.2）に対応します。公開 App Engine SDK 単体でビルドした場合は HTTP のみです。
- **Chromium 全体の移植は未完了です。** DOM、CSS レイアウト、V8 による JavaScript、画像表示、フォーム送信、Chromium のプロセス分離は未対応です。簡単な UTF-8 文書を検証するためのブラウザです。

QEMU の ALTOS 開発版で、新規ディスクへのインストール、インストール媒体を外した後の再起動、アプリ起動、テストページの表示とリンク移動を確認しました。HTTPS の成功試験には専用のテスト証明書を使いました。[検証条件と制限](docs/PORTING.md)

## HTTPS 版をインストールする

[Nihonium のソース ZIP](https://github.com/3582457723/Nihonium/archive/refs/heads/feat/altos-native.zip) と、信頼できる ALTOS 本体のソース一式をそれぞれ展開してください。ALTOS 側では次のファイルが同じルートから見える必要があります。フォルダーの名前は自由です。

```text
ALTOS/
├── build.py
├── tools/
│   ├── build_alt_app.py
│   └── app-sdk/tls/tls.h
├── kernel/
└── third_party/
```

必要な開発ツールは Python 3.11 以降、Clang、Clang++、LLD、llvm-ar です。Windows で LLVM が PATH にない場合は、選択した ALTOS の `build/downloads/llvm-mingw-*/bin` も確認します。起動試験には QEMU と対応するカーネル・UEFI 起動ファイルが必要です。

### 1. ブラウザとインストール媒体を作る

**Windows では Nihonium の `build_windows.cmd` をダブルクリック**し、展開した ALTOS 本体の `build.py` を選択します。コマンドから同じ操作をする場合は Nihonium のルートで実行します。

```powershell
python .\tools\build_altos.py --pick --disk
```

ファイル選択画面が使えない場合は、実際の展開先を直接指定できます。次は ALTOS の `build.py` が `E:\ALTOS\build.py` にある場合の例です。

```powershell
python .\tools\build_altos.py "E:\ALTOS\build.py" --disk
```

**パスの確認だけを行う場合**は `--check` を追加してください。`tls.h` が見つからない場合は、エラーに表示された場所と実際の展開先を照合します。RAR はすべて展開してください。公開 App Engine SDK 単体には HTTPS 用のファイルが含まれていません。

Linux などで ALTOS と Nihonium のフォルダーが隣にある場合は、これまでと同じ書式も使えます。相対パスはコマンドを実行した場所が基準です。

```sh
python tools/build_altos.py ../ALTOS --disk ../ALTOS/nihonium.img
```

Nihonium 側に `dist/NIHONIUM.ELF` が生成されます。`--disk` の後にパスを指定しなければ、選択した ALTOS の `build.py` と同じ場所に `nihonium.img` を作ります。既にファイルがあるときは `--disk "E:\ALTOS\nihonium2.img"` のように新しい名前を指定してください。`--disk` を省くとアプリだけをビルドします。

### 2. ALTOS で初回インストールする

ビルド完了時に表示される `python` コマンドを実行します。次は `build.py` と `nihonium.img` がある ALTOS 本体のフォルダーで実行する例です。

```sh
python build.py run --safe --volume-image nihonium.img
```

ALTOS に管理者権限のあるアカウントでサインインします。既存データを残す場合はディスクを初期化しないでください。次のコマンドは ALTOS の端末で実行します。

```text
volls 1 /
volcopy 1 /nihonium.elf /nihonium.elf
app install /nihonium.elf
app approve nihonium
shutdown -i
```

最初の一覧で `NIHONIUM.ELF` を確認してください。取り込みディスクの番号が違う場合は `volcopy` の番号も合わせます。`app approve` は自分でビルドしたファイルのハッシュを承認する操作です。既に同名アプリがある場合、この新規インストール手順では置き換えません。

### 3. 通常起動する

ALTOS 本体のディレクトリで `python build.py run` を実行します。取り込み用ディスクはもう必要ありません。デスクトップのターミナルで次を実行します。

```text
app run nihonium
```

Nihonium は ALTOS 内の `/PROGFILE/NIHONIUM.ELF` から起動します。確認した ALTOS 開発版では、ホストの `System Apps` へのコピーだけではスタートメニューに登録されません。

## 操作

ホームの「使い方」と「移植状況」はオフラインで開けます。Web ページを開くときは `https://` または `http://` を含む URL を入力してください。HTTPS はドメイン名が必要です。HTTP は暗号化されません。検証用の環境で使い、個人情報や認証情報を入力しないでください。

| 操作 | キー |
| --- | --- |
| アドレスを入力 | `/` または `Ctrl+L` |
| 次のリンクを選択 | `N`。アプリにキーが渡る環境では `Tab` も使用可能 |
| URL や選択したリンクを開く | `Enter` |
| スクロール | ↑ ↓、`k` `j`、ホイール、`Space` |
| 戻る、進む | ← → |
| ホーム、再読み込み、使い方 | `H`、`R`、`?` |
| 入力を取り消す | `Esc` |
| 終了 | 入力欄の外で `Q` または `Esc` |

## 公開 SDK だけで HTTP 版をビルドする

```sh
git clone --depth=1 https://github.com/Altice-kun/ALTOS-App_Engine.git ../ALTOS-App_Engine
python ../ALTOS-App_Engine/tools/app_engine.py build NIHONIUM
python ../ALTOS-App_Engine/tools/app_engine.py inspect NIHONIUM/dist/NIHONIUM/APP.ELF
```

[実装とテスト手順](docs/PORTING.md) · [上流ソースとライセンス](docs/THIRD_PARTY.md)

Nihonium 独自のコードは [Apache License 2.0](LICENSE) の下で提供します。取り込んだコードやフォント、ビルド時にリンクするライブラリにはそれぞれの利用条件が適用されます。ALTOS 本体とその SDK は同梱していません。
