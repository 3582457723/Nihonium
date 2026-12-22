# Nihonium Browser for ALTOS

ALTOS の x86-64 ユーザーモードで動作する、**Chromium 156 の部分移植版**です。通信、HTML の解析、日本語のテキスト表示、リンク移動を単一の静的 ELF で行います。ホスト側の Chromium、描画サーバー、Python プロセス、PIN 接続は実行時に不要です。

![ホーム画面](docs/home.png)

*アプリの描画出力を使った 640×480 の画面例です。* [検証した ALTOS での表示サイズ（160×120）](docs/canvas.png) · [使い方](docs/guide.png)

## 動作範囲

- Chromium から Blink の HTML 字句解析、文字参照、16 進数の文字色解析、URL・ポート解析、HTTP チャンク処理を移植しました。
- ALTOS 本体の SDK を使うと、証明書検証付き HTTPS（TLS 1.2）に対応します。公開 App Engine SDK 単体でビルドした場合は HTTP のみです。
- **Chromium 全体の移植は未完了です。** DOM、CSS レイアウト、V8 による JavaScript、画像表示、フォーム送信、Chromium のプロセス分離は未対応です。簡単な UTF-8 文書を検証するためのブラウザです。

QEMU の ALTOS 開発版で、新規ディスクへのインストール、インストール媒体を外した後の再起動、アプリ起動、テストページの表示とリンク移動を確認しました。HTTPS の成功試験には専用のテスト証明書を使いました。[検証条件と制限](docs/PORTING.md)

## 「Application unavailable or too large」と表示された場合

ALTOS は指定したファイルを読み込めないときにも、このメッセージを出します。IMG を接続しても、内蔵ディスクの `/nihonium.elf` には自動でコピーされません。

- **IMG を持っている場合**は [最新版の ZIP](https://github.com/3582457723/Nihonium/archive/refs/heads/feat/altos-native.zip) を展開し、`check_img_windows.cmd` でその IMG を選びます。中のブラウザのサイズと、使う IMG の絶対パスを含むコマンドが表示されます。ファイルの変更や起動は行いません。検査に通れば作り直す必要はありません。
- **ELF を直接開いている場合**も同じツールで確認できます。通常のアプリの上限は 524,288 バイトです。「ソースのみの ALTINST2」と出たら、下の手順でブラウザ本体をビルドしてください。
- **`app install` で失敗した場合**は「2. ALTOS で初回インストールする」に従い、`volcopy` が成功してから登録します。
- **`app run nihonium` で失敗した場合**は、`app list` の登録先と、`cd /progfile` の後に `ls` で表示される `NIHONIUM.ELF` の有無・サイズを確認します。登録済みのアプリを上書きする必要はありません。

## 「Nihonium の x86-64 ELF を確認できません」と表示された場合

同じ `.elf` 拡張子でも、ブラウザ本体と ALTOS の配布パッケージ（`ALTINST2`）があります。ソース ZIP をそのまま配布用にまとめた場合は、ブラウザのビルドが必要です。ファイル名の変更だけでは起動できません。

1. [最新版の ZIP](https://github.com/3582457723/Nihonium/archive/refs/heads/feat/altos-native.zip) を新しいフォルダーに展開し、`fix_img_windows.cmd` をダブルクリックします。
2. 手元の `Nihonium.elf` を選びます。ソースのみのパッケージと判定された場合は、次の画面で信頼できる ALTOS 本体の `build.py` を選びます。
3. 完了時に表示される `nihonium-setup.img` を使用します。入力と同じ場所に作成されます。同名の IMG がある場合は番号が付きます。端末からの登録手順は下の「2. ALTOS で初回インストールする」を参照してください。

ビルドには、この ZIP の `NIHONIUM` と選択した ALTOS の SDK を使います。入力パッケージ内のスクリプトは実行しません。パッケージ内のソースに自分で加えた変更は反映されません。その変更を含めたい場合は、自分のプロジェクトでビルドしたブラウザを `--app` で指定してください。

PowerShell の例です。どちらか一方を実行します。

```powershell
# ソースのみのパッケージを確認し、展開したプロジェクトをビルド
python .\tools\setup_image.py "E:\Nihonium.elf" --altos "E:\ALTOS\build.py"

# すでにビルド済みのブラウザを使用
python .\tools\setup_image.py "E:\Nihonium.elf" --app ".\dist\NIHONIUM.ELF"
```

**ALTINST2 を使って配布する場合**は、先に `build_windows.cmd` でブラウザをビルドします。お使いの ALTOS のパッケージ作成ツールに、ビルド済みの `dist/NIHONIUM.ELF` だけを入れたフォルダーを渡してください。ブラウザ本体を含む対応形式のパッケージを `fix_img_windows.cmd` で選ぶと、元のパッケージを `SETUP.ELF` に、本体を `NIHONIUM.ELF` に保存します。検証した ALTOS 開発版では端末からの導入を確認しています。`app_import` での導入は未検証です。

## 「No SETUP.ELF in IMG」が表示された場合

旧版の `nihonium.img` をお持ちなら、再コンパイルは不要です。

1. [修正版のソース ZIP](https://github.com/3582457723/Nihonium/archive/refs/heads/feat/altos-native.zip) をすべて展開し、Windows で `fix_img_windows.cmd` をダブルクリックします。
2. 自分でビルドした旧 `nihonium.img` または `NIHONIUM.ELF` を選びます。
3. 元ファイルと同じフォルダーにできる **`nihonium-setup.img`** を ALTOS 側で選び直します。元の IMG はそのまま残ります。

Python 3.11 以降の標準ライブラリだけで変換できます。手動でパスを指定する場合は、Nihonium のフォルダーで次のように実行します。出力パスは省略できます。既存のファイルは上書きしません。

```powershell
python .\tools\setup_image.py "E:\ALTOS\nihonium.img" "E:\ALTOS\nihonium-setup.img"
```

新しい IMG は先頭セクターから始まる 64 MiB の FAT32 ボリュームです。通常のビルド、旧 SDK の IMG 変換、ソースのみのパッケージからの再ビルドでは、ルート直下の `SETUP.ELF` と `NIHONIUM.ELF` は同じブラウザの実行ファイルです。`SETUP.ELF` を直接実行するとブラウザが起動します。アプリの永続登録と実行承認は ALTOS 側で行います。検証した ALTOS 開発版での手順は下の「2. ALTOS で初回インストールする」を参照してください。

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
python tools/build_altos.py ../ALTOS --disk ../ALTOS/nihonium-setup.img
```

Nihonium 側に `dist/NIHONIUM.ELF` が生成されます。`--disk` の後にパスを指定しなければ、選択した ALTOS の `build.py` と同じ場所に `nihonium-setup.img` を作ります。既にファイルがあるときは `--disk "E:\ALTOS\nihonium2.img"` のように新しい名前を指定してください。`--disk` を省くとアプリだけをビルドします。

### 2. ALTOS で初回インストールする

ALTOS 本体のフォルダーで次を実行します。IMG が別のフォルダーにある場合やファイル名に番号が付いている場合は、`--volume-image` の後に変換ツールが表示した IMG のフルパスを引用符で囲んで指定します。

```sh
python build.py run --safe --volume-image nihonium-setup.img
```

ALTOS に管理者権限のあるアカウントでサインインします。ディスクの初期化は不要です。ALTOS の端末で `app list` を実行し、`NIHONIUM` が登録済みなら「3. 通常起動する」に進みます。未登録なら取り込み用ディスクを確認します。

```text
volumes
volls 0 /
```

`volumes` に表示された FAT32 の番号を `volls` と `volcopy` の両方に使います。新 IMG は検証環境で `0`、旧 IMG は `1` です。`volls` に `NIHONIUM.ELF` が表示されたら、次のコマンドで本体をコピーします。最初のパスは内蔵ディスクのコピー先、次のパスは IMG 内のコピー元です。

```text
volcopy 0 /nihonium.elf /nihonium.elf
```

**`Copied to the ALTOS data volume.` が出たら**、コピー先を指定して登録します。

```text
app install /nihonium.elf
```

`Destination exists or is invalid.` と表示され、内蔵ディスクに同名ファイルがある場合は、空いている別のフォルダーを使えます。例として `mkdir /nh` を実行し、`volcopy 0 /nh/nihonium.elf /nihonium.elf` の成功後に `app install /nh/nihonium.elf` を実行します。

**`Installed.` が出て、本体が自分でビルドした信頼できるものと確認できたら**、実行ファイルのハッシュを承認してシャットダウンします。

```text
app approve nihonium
shutdown -i
```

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
