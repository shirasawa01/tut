# tut

動画を入手して、日本語字幕と吹き替えを付けるまでを一本で扱うスクリプト。

```
入手      tut get <URL> [-n NAME]     Bilibili / YouTube / その他
          tut merge <NAME>            分割された動画を1本にまとめる
字幕      tut subs <NAME>             公式字幕、無ければWhisperで文字起こし
          tut prep <NAME>             1エントリ＝1文に整形
          tut translate <NAME>        日本語化
          tut check <NAME>            日本語字幕に残った英語を洗い出す
吹き替え  tut tts <NAME>              VOICEVOXで行ごとに音声化
          tut fit <NAME>              尺に収まらない行を洗い出す
          tut assemble <NAME>         1本の音声トラックに組む
          tut mux <NAME>              動画の音声を差し替える
まとめて  tut run <NAME>              未完了の段階を順に、判断が要る手前で停止
確認      tut ls / info <NAME> / voices / config
```

ほかに `fetch`（get + merge）、`series`（プレイリストを1話ずつ別コースに）、
`fix`（置換表の当て直し）、`bench`（翻訳モデルの比較）、`init` がある。
詳細は `tut <コマンド> --help`。

### 訳し残しの検査

`tut check` は `subs/ja.srt` に残った英語のうち、用語集（`glossary.txt`）に無いものを
`work/untranslated.txt` に書き出す。`translate` の最後にも自動で走る。
変数（`@P`）、関数呼び出し、略語（VEX, SOP）、1文字の名前は数えない。

- 残したい語（ノード名など）は `glossary.txt` に足すと、次から数えなくなる。
- `tut bench` の「英語残り」列は同じ検査の結果で、指示やモデルを数十行で比べるときの物差しになる。

### 翻訳の指示（`translate_style`）

| 値 | 内容 |
| --- | --- |
| `legacy`（既定） | 従来どおり。用語集の指示と語をそのまま並べる |
| `strict` | 語を「名前は英語のまま / 概念語はカタカナ / それ以外は訳す」の3つに分けさせる |

`strict` は、訳すべき語（default behavior など）まで英語で残るのを防ぐためのもの。

- **名前**（ノード・パラメータ・関数・UIの文言・コード）は英語のまま。カタカナにもしない（Scatter、Copy to Points）。
  用語集の語のうち、その動画の英語字幕に実際に出てくるものだけを指示に載せる。
- **概念語**はカタカナ。既定は attribute, point, vertex, primitive, geometry, node, parameter, mesh, polygon, viewport。
  `glossary.txt` に `edge = エッジ` と書けば足せる。`node = -` で外せる。
- **それ以外**は日本語に訳す。

同じ抜粋を両方の指示で訳して比べる:

```sh
tut bench <NAME> --models gpt-5.6-terra,gpt-6.1-terra --styles legacy,strict
tut config --set translate_style=strict      # 決めたら
```

## リポジトリの中身

| ファイル | 役割 |
| --- | --- |
| `tut` | 本体。Python標準ライブラリだけで動く単一ファイル |
| `tut.cmd` | Windows用の起動ラッパー |

## セットアップ（マシンごとに1回）

### Mac

```sh
git clone https://github.com/shirasawa01/tut ~/src/tut
echo 'export PATH="$HOME/src/tut:$PATH"' >> ~/.zshrc    # 新しいターミナルから有効
```

### Windows

```bat
git clone https://github.com/shirasawa01/tut %USERPROFILE%\src\tut
```

クローンしたフォルダをユーザー環境変数の `PATH` に追加する。
`tut.cmd` が `python tut ...` を呼ぶので、`tut ls` のように使える。

### 外部ツール

| 段階 | 必要なもの |
| --- | --- |
| 全体 | Python 3.8以上、ffmpeg / ffprobe |
| get | `pip install -U "yt-dlp[default,curl-cffi]"` |
| subs | whisper.cpp と ggml モデル（`ggml-large-v3-turbo.bin` など） |
| translate | Node.js 20以上、[chatgpt-subtitle-translator](https://github.com/Cerlancism/chatgpt-subtitle-translator)（`.env` にAPIキー） |
| tts | VOICEVOX（起動しておく） |

## 設定はマシンごとに持つ

パスがWindowsとMacで違うので、設定ファイルはリポジトリに入れていない。
それぞれのマシンで一度だけ設定する。

```sh
tut config --set base=<動画の保存先>
tut config --set whisper_bin=<whisper-cli のパス>      # PATHにあれば不要
tut config --set whisper_model=<ggmlモデルのパス>
tut config --set translator=<chatgpt-subtitle-translator のフォルダ>
tut config                                             # 現在の値を確認
```

優先順位は 環境変数 > `~/.tut.json` > 既定値。

Gitで同期されないもの:

- `~/.tut.json` — 設定
- `~/.tut_glossary.txt` / `~/.tut_fixes.tsv` — 全コース共通の用語集と置換表
- `~/.tut-prices.json` — `bench` 用の単価表
- `<base>/` 以下のコース（動画・字幕・音声）

## 2台で使うときの流れ

```sh
git pull                 # 作業を始める前に
# ... tut を編集 ...
git add -A && git commit -m "変更内容" && git push
```
