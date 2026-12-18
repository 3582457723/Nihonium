# ALTOS への移植状況

## 実行経路

1. `main.c` が ALTOS の前面ウィジェットを取得します。利用できない場合は 160×120 のゲームキャンバスを試します。ホームの描画とヘルプ表示に通信は発生しません。
2. `http.h` が Chromium の `url::ParseStandardUrl` と `url::ParsePort` の結果を検査します。IPv4 アドレスが指定された場合は DNS を省略します。`main.c` が ALTOS の DNS と TCP 呼び出しを使い、指定先との間で GET リクエストと応答を直接送受信します。
3. チャンク転送は Chromium の `net::HttpChunkedDecoder` に渡します。ヘッダー、受信サイズ、タイムアウト、リダイレクトは Nihonium が処理します。TLS の代替として平文 HTTP で再試行する処理はありません。
4. `document.h` が Blink の `HTMLTokenizer` と文字参照パーサーを呼び出します。Blink のタグ状態遷移を使い、スクリプトやスタイルの内容を表示から除きます。文字とリンクの配置は Nihonium の簡易処理です。HTML のツリー構築処理や Blink の描画パイプラインは含みません。
5. `display.h` が同梱フォントで 4 行ずつ画素を生成します。ウィジェットへの転送はカーネルが許可する画素数以下に分割します。履歴はアプリ終了時に消えます。

## 現在の上限

| 項目 | 対応範囲 |
| --- | --- |
| 画面 | XRGB8888、160×120 以上。使用領域の上限は 1920×1200 |
| URL | ASCII 383 バイトまで。HTTP、IPv4 または DNS 名。ユーザー名・パスワード付き URL は拒否 |
| 応答 | HTTP/1.0、HTTP/1.1。ヘッダー 8 KiB、本文 32 KiB。圧縮は未対応 |
| 表示 | UTF-8、最大 19,000 文字または 1,536 行。フォント外の字形は代替表示 |
| リンク | 1 文書 32 件まで。絶対 URL と一般的な相対パスに対応。ページ内ジャンプは未対応 |
| 履歴と転送 | 履歴 12 件、転送 4 回まで。戻る・進むでは再取得 |
| 待機 | DNS は 6 秒、TCP は接続開始から 15 秒まで。待機中は Esc で中断 |

## 検証記録

[ALTOS App Engine](https://github.com/Altice-kun/ALTOS-App_Engine) のコミット `99a23920b4fb8b8c3f29c1b925b00e68f757d4b87c8414c289d353e75c8d79c8` と Debian Clang / LLD 19.1.7 を使用しました。

- `app_engine.py inspect` の結果は静的 x86-64 ELF、156,840 バイトです。`readelf -lW` で確認した読み込み領域は実行用 39 ページとデータ用 77 ページです。動的リンカーの指定はありません。
- `export-source` で書き出したフォルダーを SDK の `source_system_apps.build_folder` で再ビルドし、通常ビルドとバイト単位で同一になることを確認しました。
- `tests/test_native.py` の 13 件では、起動時の無通信、画面出力、キー・ポインター操作、DNS、分割送受信、文字参照、HTTP 転送、HTTPS の拒否、不正応答、リンクと履歴などを確認しました。ループバック試験では TCP の入出力だけを実ソケットに接続します。
- 実際のカーネル、ランチャーの権限付与、仮想 NIC、実機の入力イベントは未検証です。画面例はアプリがテスト中に出力した画素から作成しています。

文字参照全 2,231 件の照合と、混合入力 4,000 件の簡易検査も行えます。次は Linux 開発環境で実行する補助テストです。

```sh
g++ -std=c++17 -I NIHONIUM -O1 -g -fsanitize=address,undefined \
  -fno-omit-frame-pointer tests/parser.cpp -o parser-test
./parser-test
```

## Chromium 全体を起動するために残っている作業

公開 SDK の [ELF 検証処理](https://github.com/Altice-kun/ALTOS-App_Engine/blob/main/tools/build_alt_app.py) は、静的 x86-64 の実行ファイルを 512 KiB 以下、読み込みセグメントを合計 120 ページ（480 KiB）以下に制限しています。これは実行時の全メモリの上限ではありません。比較用に調べた Linux 版 Chromium の実行ファイルは約 316 MiB で、Linux の動的リンカーとシステム API を使います。SDK の検査値だけを変えても起動できません。

次の段階には ALTOS のカーネル、ELF ローダー、プロセス管理、ビルド手順、起動可能なテスト環境が必要です。

1. カーネルと SDK 両方で実行イメージのマッピング、仮想アドレス予約、ページ保護、スレッドとスタックの要件を確認し、実行権限と書き込み権限を分離したまま大きなイメージに対応する。
2. GN と Clang の ALTOS 用ターゲット、C/C++ ランタイム、Chromium の `base` に必要なファイル、時刻、同期、メモリ、タスク実行機能を揃える。
3. プロセス生成、ハンドルの受け渡し、共有メモリ、IPC と権限分離を検証し、Mojo とレンダラーの隔離を実装する。
4. Ozone の描画面と入力を ALTOS に接続する。Skia、フォント、ICU、Blink の DOM と CSS、V8、Chromium のネットワーク処理と証明書検証を統合する。
5. ALTOS 上で外部の描画プロセスを使わずに起動し、オフライン文書、HTTPS 接続と証明書エラー、JavaScript、複数プロセス間の分離を検証する。
