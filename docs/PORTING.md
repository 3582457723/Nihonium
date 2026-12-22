# ALTOS への移植状況

## ALTOS 内で動く部分

1. `main.c` が前面ウィジェットを要求します。利用できない場合や小さい場合は 160×120 のゲームキャンバスを使います。ホーム、使い方、移植状況の表示に通信は発生しません。
2. `http.h` が Chromium の `url::ParseStandardUrl` と `url::ParsePort` の結果を検査し、ALTOS の DNS と TCP で接続します。平文 HTTP で IPv4 アドレスを指定すると DNS を省略します。
3. HTTPS 版は ALTOS のアプリ用 TLS ライブラリを静的にリンクします。TLS 1.2 の証明書チェーン、有効期間、ホスト名を検証します。ALTOS から信頼できる時刻や乱数を取得できない場合は通信を中止します。TLS エラー後の平文での再試行と、HTTPS から HTTP への自動転送は禁止しています。HTTP のリンクを手動で開くことはできます。
4. チャンク転送は Chromium の `net::HttpChunkedDecoder` で復号します。Nihonium がヘッダー、サイズ、タイムアウト、リダイレクトを処理します。
5. `document.h` が Blink の `HTMLTokenizer` と文字参照パーサーを呼び出します。`color.h` は一部のタグで `style="color:#257048"` などの指定を読み、Blink の 16 進数解析を使います。対応する桁数は 3、4、6、8 です。透明度は白背景に合成し、文書あたり標準色を含む 32 色まで使えます。
6. Nihonium が行の折り返し、見出し、リンク、文字の配置を決め、`display.h` が同梱フォントで描画します。受信・解析用領域と描画用領域を共用しています。履歴は終了時に破棄します。

## 上限

| 項目 | ALTOS 本体 SDK 版 | 公開 App Engine SDK 版 |
| --- | --- | --- |
| 通信 | HTTP、HTTPS | HTTP |
| 最大文字数・行数 | 4,096 文字、512 行 | 19,000 文字、1,536 行 |
| リンク数 | 16 件 | 32 件 |
| フォント | 3,651 字。JIS 第 1 水準を中心に収録 | 7,171 字 |
| 検証時の ELF | 319,656 バイト | 161,896 バイト |
| ロード時のページ数 | 実行用 78、データ用 40 | 実行用 40、データ用 50 |

- URL は ASCII 383 バイトまでです。HTTPS では DNS 名が必要です。ユーザー名とパスワード付きの URL は拒否します。一般的な相対リンクに対応し、ページ内ジャンプは未対応です。
- HTTP/1.0、HTTP/1.1 の GET に対応します。ヘッダーは 8 KiB、本文は 32 KiB までです。HTTPS ではチャンクの区切りやヘッダーを含む復号済み応答全体も 40 KiB に制限します。gzip などの圧縮には対応していません。
- 表示対象は UTF-8 の HTML とプレーンテキストです。フォントにない文字は代替表示します。長い文書やトークンは上限で打ち切ります。
- 履歴は 12 件、リダイレクトは 4 回までです。戻る・進むでは再取得します。DNS は 6 秒、TCP は接続開始から 15 秒を上限とし、待機中は Esc で中断できます。
- 検証した開発版では 160×120 の画面を ALTOS が拡大します。大きいウィジェットを利用できる環境では最大 1920×1200 の範囲を描画します。README の画像はテスト時のアプリの描画出力です。

## 検証記録

Clang / LLD 19.1.7、QEMU 10.0.13、x86-64 の ALTOS 開発版、[公開 App Engine SDK](https://github.com/Altice-kun/ALTOS-App_Engine/tree/99a23920b4fb8b8c3f29c1b925b00e68f757d4b87c8414c289d353e75c8d79c8) を使用しました。両ビルドとも静的 ELF です。ELF のサイズはツールチェーンやルート証明書の構成で変わります。

| 試験 | 結果 |
| --- | --- |
| ALTOS カーネルと通常の HTTPS 対応 ELF | 空のテストディスクへ導入、承認、電源断、取り込みディスクなしの起動、アプリ起動、仮想 NIC 経由の HTTP 取得とリンク移動に成功 |
| ALTOS カーネルとテスト専用 ELF | 一時的なテスト CA で署名した隔離環境の HTTPS サイトに接続。色付きテキストとリンクを表示し、N と Enter で次の日本語ページを取得 |
| 公開サイト | QEMU のユーザーネットワークで `https://example.com/` への TCP 接続に失敗。外部サイトへの HTTPS 接続と実機の動作は未確認 |
| TLS の異常系 | CPU エミュレーター上でホスト名不一致、信頼されていない CA、期限切れ、時刻や乱数の取得失敗、HTTP への自動転送の拒否を確認 |
| 公開 SDK 版 | 15 件の自動テストに合格。起動時の無通信、キー・ポインター、分割受信、リンク、文字色、履歴、ループバック HTTP など |

SDK の選択、展開漏れ、既存の取り込みディスクの保護、Windows 同梱 LLVM の探索も、別途 7 件の自動テストで確認します。Windows 固有の処理はテスト用のディレクトリと模擬入力を使っています。

### 取り込み用 IMG

`tools/setup_image.py` はパーティションテーブルを付けず、セクター 0 から FAT32 を書き出します。ルートの `SETUP.ELF` と `NIHONIUM.ELF` には独立した領域を割り当て、生成後に両ファイルを読み戻して、それぞれの書き込み元と照合します。旧 SDK が作った 65 MiB の MBR 付き IMG からは、ルートの `NIHONIUM.ELF` だけを取り出して新しい IMG を生成します。一般のディスクイメージや他のファイルを変換する機能はありません。

旧 IMG を変換した結果と同じビルドから直接生成した IMG が一致しました。`fsck.fat -n` と `mdir`、`mtype` でも検査しました。`tools/setup_image.py --check` は IMG または ELF を読み取り、サイズと必要な操作を表示します。IMG の形式、旧版からの変換、上書き防止、異常時の処理、読み取り専用の診断には 7 件のテストがあります。

QEMU の ALTOS では、初期状態で IMG を接続し、`volls 0 /` に本体が見えていても、内蔵ディスクにコピーする前の `app install /nihonium.elf` と `runelf /nihonium.elf` はともに `Application unavailable or too large` になることを確認しました。通常版は `NIHONIUM.ELF` を `/nihonium.elf`、テスト版は同一内容の `SETUP.ELF` を `/nh/nihonium.elf` にコピーし、どちらも `app install` 後の登録先が `/PROGFILE/NIHONIUM.ELF` であることを確認します。検証した開発版には `SETUP.ELF` を自動検出する画面がなく、その画面での処理は未確認です。

### ALTINST2 の判定と復旧

- 通常の ELF は 512 KiB までです。ELF64、x86-64、実行可能セグメント内の開始位置、読み込み範囲、ブラウザ固有の文字列を確認します。インストール時には ALTOS のローダーが改めて ELF を検査します。
- `ALTINST2` は通常アプリとは別に扱います。現時点では `NIHONIUM` 用の単一パートの `ALTSTRM2` 形式を最大 16 MiB まで読み取ります。マニフェストとデータの SHA-256、項目の範囲、重複、ファイル名を検査します。これらの検査で配布元の身元は保証できません。自分で作成したファイルを使ってください。
- ブラウザ本体が一つ入っていれば元のパッケージをそのまま保存し、通常の ELF も個別に取り出します。この経路はテスト用のデータで検証しています。ソースだけを含む場合は `--altos` で指定した SDK とローカルの Nihonium ソースから一時フォルダーにビルドするか、`--app` で指定した本体を使用します。元のパッケージは上書きしません。
- ソースのみのパッケージ、実行ファイル入りのパッケージ、検査に失敗した入力の処理などに 6 件の追加テストがあります。

### 再現方法

[導入手順](../README.md) の両ビルドを済ませ、リポジトリのルートで実行します。テスト用に Python の仮想環境、OpenSSL、QEMU が必要です。以下では ALTOS 本体のソースを隣の `ALTOS` に配置します。

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests -q
python3 tests/check_tls.py ../ALTOS
python3 tests/check_qemu.py ../ALTOS --release
python3 tests/check_qemu.py ../ALTOS
```

- `check_tls.py` は Unicorn で ELF を実行し、ALTOS のシステムコールを模擬します。テスト用の証明書は一時ディレクトリで作成します。通常版がテスト用 CA を拒否することも確認します。
- `check_qemu.py` は ALTOS 本体の `OVMF.fd`、`iso` 内のカーネルと EFI ファイル、`tests` 内のネットワークとログイン用モジュールを使います。インストールと承認は使い捨ての空のディスクで行います。`--release` は通常版の HTTP 試験、指定なしではテスト専用 ELF での HTTPS 試験です。どちらも隔離したテストサイトへのリクエストを確認します。`--captures ディレクトリ名` で画面を保存でき、`--roms ディレクトリ名` で QEMU の ROM の場所を指定できます。
- テストサイトは通信相手としてのみ動作します。ブラウザ内の TLS 処理、HTML 解析や画面生成はゲスト内の ELF が行います。テスト用 CA は通常版にも OS にも追加しません。

文字参照全 2,231 件と混合入力 4,000 件の検査には次のコマンドを使います。

```sh
g++ -std=c++17 -I NIHONIUM -O1 -g -fsanitize=address,undefined \
  -fno-omit-frame-pointer tests/parser.cpp -o parser-test
./parser-test
```

## Chromium 全体の移植に必要な作業

検証した ALTOS の通常アプリは静的 x86-64 ELF で、ファイルの上限は 512 KiB です。1 プロセス 128 ページのうちスタックに 8 ページを使い、読み込みセグメントには最大 120 ページ（480 KiB）を使えます。[公開 SDK の ELF 検査](https://github.com/Altice-kun/ALTOS-App_Engine/blob/99a23920b4fb8b8c3f29c1b925b00e68f757d4b87c8414c289d353e75c8d79c8/tools/build_alt_app.py) とカーネルの両方に制限があります。HTTPS 版はロード時点で 118 ページを使い、スタックを含めると残りは 2 ページです。今回カーネルは変更していません。

Chromium 全体に必要な作業には、より大きい実行ファイルと仮想メモリに対応するローダー、GN と Clang の ALTOS ターゲット、C/C++ ランタイム、Chromium の `base` 層の移植があります。さらにプロセス生成、共有メモリ、Mojo の IPC と権限分離、Ozone の描画と入力、Skia、ICU、Blink の DOM と CSS レイアウト、V8、Chromium のネットワーク処理を統合する必要があります。現在のアプリは JavaScript を実行せず、画像表示やフォーム送信には対応していません。
