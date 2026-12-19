# 上流ソースと利用条件

## Chromium と Blink

[Chromium 156.0.8078.79](https://github.com/chromium/chromium/tree/a21ce95c24ce3964416f09ae1862f53f319eb4d0) のリビジョン `a21ce95c24ce3964416f09ae1862f53f319eb4d0` を使用しました。[Chromium のライセンス](CHROMIUM-LICENSE) と各ファイル冒頭の著作権表示・利用条件を参照してください。

- [Blink の HTML パーサー](https://github.com/chromium/chromium/tree/a21ce95c24ce3964416f09ae1862f53f319eb4d0/third_party/blink/renderer/core/html/parser) のトークナイザー、入力前処理、文字参照の解析・検索と表を `NIHONIUM/blink/` へ移植しました。標準コンテナや ICU の代わりに範囲を限定した型を使い、文字参照表は上流の CSV から生成します。元の BSD 系の通知を該当ファイルに保持しています。
- [Blink の色解析](https://github.com/chromium/chromium/blob/a21ce95c24ce3964416f09ae1862f53f319eb4d0/third_party/blink/renderer/platform/graphics/color.cc) の `ParseHexColorInternal` を `NIHONIUM/blink/hex_color.inc` に移植しました。入力のビューと色の格納形式を ALTOS 用に置き換えています。Apple の著作権表示と条件は同ファイルにあります。
- [HTTP chunked decoder](https://github.com/chromium/chromium/blob/a21ce95c24ce3964416f09ae1862f53f319eb4d0/net/http/http_chunked_decoder.cc) のヘッダーと実装から `NIHONIUM/net/http_chunked_decoder.inc` を生成しました。ログ出力を省き、固定長行バッファーとスパン互換の型に接続しました。
- [Mozilla 由来の URL パーサー](https://github.com/chromium/chromium/blob/a21ce95c24ce3964416f09ae1862f53f319eb4d0/url/third_party/mozilla/url_parse.cc) と `url/url_parse_internal.h` から標準 URL とポート解析に使う部分を抽出し、文字列ビューなどの依存を置換しました。Mozilla 由来の部分には [MPL 1.1](MPL-1.1.txt) が適用されます。変更内容と日付は [変更後のソース](../NIHONIUM/net/url_parse.inc) の冒頭に記載しています。

## HTTPS 版でリンクするライブラリ

HTTPS 版はビルド時に利用者の ALTOS 本体の SDK を参照します。SDK のソース、ライブラリ、証明書束はこのリポジトリに同梱していません。検証環境では [BearSSL](https://www.bearssl.org/)（MIT）、[Mozilla mozpkix](https://github.com/mozilla-firefox/firefox/tree/711b4fbdad9b47b470b8fc10a910437679d458f2/security/nss/lib/mozpkix)（MPL 2.0）のホスト名検証、[Mozilla 由来のルート証明書](https://curl.se/docs/caextract.html) を使用しました。生成した ELF や取り込みディスクを再配布する際は、ALTOS SDK とリンク済みライブラリ、ルート証明書それぞれの配布条件とソース提供義務を確認してください。

## フォント

[美咲ゴシック](https://littlelimit.net/misaki.htm) の [BDF 版 2021-05-05](https://littlelimit.net/arc/misaki/misaki_bdf_2021-05-05.zip) を 8×8 のビットマップに変換し、`NIHONIUM/misaki.inc` に収録しています。[著作権表示と配布条件](MISAKI.txt) を参照してください。

## 移植ファイルの再生成

通常のアプリビルドには不要です。上記リビジョンの Chromium ソースとフォントの ZIP を使い、リポジトリのルートで実行します。各スクリプトは入力の SHA-256 を検査します。

```sh
python3 tools/import_blink.py /path/to/chromium/src
python3 tools/import_net.py /path/to/chromium/src
python3 tools/import_font.py /path/to/misaki_bdf_2021-05-05.zip
git diff -- NIHONIUM
```

バイナリを再配布する場合は、各ソースの著作権表示、条件と免責事項を配布資料にも含め、MPL の対象ソースの入手方法を明記してください。
