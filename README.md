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

- ノード名・VEX関数・パラメータ名は `lexicon/` で判定するので、用語集に足さなくてよい。
- それ以外で残したい語があれば `glossary.txt` に足すと、次から数えなくなる。
- `tut bench` の「英語残り」列は同じ検査の結果で、指示やモデルを数十行で比べるときの物差しになる。

### 翻訳の指示（`translate_style`）

| 値 | 内容 |
| --- | --- |
| `legacy`（既定） | 従来どおり。用語集の指示と語をそのまま並べる |
| `strict` | 語を「名前は英語のまま / 概念語はカタカナ / それ以外は訳す」の3つに分けさせる |

`strict` は、訳すべき語（default behavior など）まで英語で残るのを防ぐためのもの。

- **名前**（ノード・パラメータ・関数・UIの文言・コード）は英語のまま。カタカナにもしない（Scatter、Copy to Points）。
  `lexicon/` と用語集の名前のうち、その動画の英語字幕に実際に出てくるものだけを指示に載せる。
- **概念語**はカタカナ。既定は attribute, point, vertex, primitive, geometry, node, parameter, mesh, polygon, viewport。
  `glossary.txt` に `edge = エッジ` と書けば足せる。`node = -` で外せる。
- **それ以外**は日本語に訳す。

同じ抜粋を両方の指示で訳して比べる:

```sh
tut bench <NAME> --models gpt-5.6-terra,gpt-6.1-terra --styles legacy,strict
tut config --set translate_style=strict      # 決めたら
```

### Houdini の語彙（`lexicon/`）

どれが名前（ノード・VEX関数・パラメータ）かは、Houdini 本体から書き出した一覧で判定する。
用語集を手で育てる必要はない。

| ファイル | 中身 |
| --- | --- |
| `lexicon/houdini.tsv` | ノードのラベルとVEX関数 |
| `lexicon/houdini_parms.tsv` | パラメータとタブのラベル |
| `lexicon/extra.tsv` | Houdini からは書き出せない名前（製品名、画面の部品、よく使うアトリビュート、VEX の構文と型） |
| `lexicon/raw/<版>/` | Houdini から書き出したままの一覧 |

使われる場所は2つ。

- `strict` の指示に載せる「この動画に出てくる名前」を、英語字幕から自動で拾う。
- `tut check` と `bench` の「英語残り」で、名前として残っている語を訳し残しに数えない。

名前の多くはふつうの英単語でもある（Merge、Sort、fit）。出てきただけでは名前とみなさず、
ふつうの英単語でない語を含む（Attribute Wrangle、chramp）、3語以上（Copy to Points）、
直後に node / function / parameter が続く、などの手がかりがあるときだけ拾う。

VEX の構文（for、while、foreach、if）と型（int、float、vector、string）は Houdini から
書き出せないので `extra.tsv` に書いてある。コードの綴りどおり小文字で、直後に
loop / statement / value / variable（ループ / 文 / 値 / 変数 / 型）などが続くときだけ名前とみなす
（`for loop`、`forループ`、`float値`）。

- 構文は、指示と `check` の両方で使う。
- 型は `check` だけで使う。string や vector は「文字列」「ベクトル」の意味でも話されるので、
  指示に「残す語」として載せると、概念として話している文まで英語で残させてしまう。
  ただし int、vector2、matrix3 のように、ふつうの英単語でない型は指示にも載る。
- 大文字の String や Array は名前とみなさない。日本語の字幕に大文字で残っていたら、
  たいてい「文字列」「配列」と訳すべきところ。

Houdini の版が変わったら作り直す:

```sh
hython tools/dump_houdini_lexicon.py lexicon/raw/<版>
pip install wordfreq
python3 tools/build_lexicon.py lexicon/raw/<版>
```

### 読み上げ（英語 → カタカナ）

字幕に残した英語（Scatter、Attribute Wrangle）は、VOICEVOX に渡す前にカタカナに置き換える。
字幕はそのまま。英単語の前後で間が空くのを防ぐ。

```sh
tut readings <NAME>     # VOICEVOX を使わずに、読み上げる文を work/spoken.txt で確かめる
tut tts <NAME>          # 置き換えた文で合成する（--no-readings で従来どおり）
```

- 読みの表は `lexicon/readings.tsv`（自動生成、約4万語）と `lexicon/readings_extra.tsv`（手で直した読み。VEX→ベックス など）。
- 読みが分からない語は英語のまま渡し、`work/readings_missing.txt` に並べる。
- 読みを直すなら `work/readings.tsv`（そのコースだけ）か `~/.tut_readings.tsv`（全体）に `英語<TAB>カタカナ` で書く。直した行だけ作り直される。
- 大文字3文字以下の略語（PDG、UV）は、表に無ければ1文字ずつ読む。

読みの表を作り直す: `pip install e2k alkana wordfreq && python3 tools/build_readings.py`

### 形式を揃える（`get`）

yt-dlp は指定しないと AV1 を最優先で選ぶ。配っているコーデックはパートごとに違うので、
同じコースの中で AV1 と H.264 が混ざり、結合できなくなる。`get` は `-S vcodec:h264`
（設定 `get_format_sort`）を渡して H.264 に揃え、最後に取れた形式を表示する。

- 途中まで取ったコースの続きは、既にあるパートのコーデックと解像度に合わせる。
- H.264 が上位の解像度に無いサイトでは解像度が下がる（YouTube の 4K は 1080p になる）。
  解像度を優先するなら `tut get <URL> --format "bv*+ba"` のように指定する（`-S` は付かない）。
- Bilibili の URL には `Range: bytes=0-` のヘッダーを付ける（動画サーバーの片方が、無いと 567 で断るため。設定 `get_bili_range`、0 で付けない）。
- 数字の根拠は `docs/notes.md`。

### 結合の検算（`merge` / `mux`）

無劣化結合（`-c copy`）は、先頭パートの形式をそのままヘッダに書く。パートごとに
コーデックや時間単位が違うと、**尺は合うのに映像が途中から出なくなる**。
尺の検算だけでは通ってしまうので、次の2つを見る。

- 結合前に、全パートの `codec_name` / 解像度 / `time_base` を突き合わせる。
  揃っていなければ、少数派を多数派に合わせるコマンドを出して止まる。
  時間単位だけの違いなら `-c copy` で詰め直すだけなので一瞬で終わる。
  fps の違いは止めない。ヘッダの fps は表示用で、再生のタイミングは各フレームが
  持つ時刻が決めるため、時間単位が同じなら 25fps と 30fps を混ぜても尺・
  フレーム数・デコードはすべて正しい（実測で確認）。知らせるだけにしてある。
- 結合後に、尺の 10 / 35 / 60 / 85% の位置でフレームを1枚デコードしてみる。
  画が出てこなければ、出力を `<名前>.broken.mp4` に退避して止まる
  （残すと「完成済み」と誤認され、壊れたまま次の段階へ進んでしまう）。

`mux` は、動画が「ある」だけでなく長さが取れるかも見る。結合を途中で止めると
`moov` を書く前に終わるので、サイズはあるのに一切読めないファイルが残る。

`subs` も、`work/audio16k.wav` を使い回す前に動画と長さを突き合わせる。
音声の抽出中に中断すると短い wav が残り、そのぶんだけの字幕ができて
正常終了してしまうため。

## リポジトリの中身

| ファイル | 役割 |
| --- | --- |
| `tut` | 本体。Python標準ライブラリだけで動く単一ファイル |
| `tut.cmd` | Windows用の起動ラッパー |
| `lexicon/` | Houdini の語彙（上記） |
| `tools/` | 語彙を書き出す・まとめるスクリプト |
| `docs/notes.md` | 設定値の根拠（実測の数字）と、詰まったときの対処表 |

## セットアップ（マシンごとに1回）

### Mac

```sh
git clone https://github.com/shirasawa01/tut ~/src/tut
echo 'export PATH="$HOME/src/tut:$PATH"' >> ~/.zshrc    # 新しいターミナルから有効
```

### Windows

PowerShell で:

```powershell
git clone https://github.com/shirasawa01/tut $HOME\src\tut
```

クローンしたフォルダ（`C:\Users\<名前>\src\tut`）をユーザー環境変数の `Path` に追加する。
`tut.cmd` が `python tut ...` を呼ぶので、`tut ls` のように使える。

- 以前の `bin\tut.py` と `bin\tut.cmd` が残っていると、`Path` の順番しだいで古い方が動く。
  改名するか消しておく。`where.exe tut` で、どれが使われるか確かめられる。
- `tut.cmd` は ASCII だけで書く（日本語を入れると cmd.exe が文字化けする）。
  中で `PYTHONUTF8=1` を立てて、日本語のファイル名や出力が化けないようにしている。

### 外部ツール

| 段階 | 必要なもの |
| --- | --- |
| 全体 | Python 3.8以上、ffmpeg / ffprobe |
| get | `pip install -U "yt-dlp[default,curl-cffi]"` |
| subs | whisper.cpp と ggml モデル（`ggml-large-v3-turbo.bin` など） |
| translate | Node.js 20以上、[chatgpt-subtitle-translator](https://github.com/Cerlancism/chatgpt-subtitle-translator)（`.env` にAPIキー） |
| tts | VOICEVOX（起動しておく） |

## フォルダの構成

コースは `<シリーズ>/<コース>` の2階層に揃える。

```
Tutorials/
  Entagma/
    glossary.txt        ← シリーズ全体に効く用語集（任意）
    VEX101/
    Rendering101/
  HipFlask/
    GE03/
  VEXforAlgorithmicDesign/
    E04/
```

用語集・置換表・読みはシリーズのフォルダに置くと、その下の全コースに効く。

並べ替えや改名は `tut mv` で行う。動画と吹き替えのファイル名はフォルダ名から
決まっているので、フォルダだけ手で改名すると tut が見つけられなくなる。

```sh
tut mv VEX101 Entagma/VEX101 --dry-run
tut mv VEX101 Entagma/VEX101
```

`tts` などが動いている最中のコースは動かさない。

## 容量を空ける

出来上がりの `out/<名>.ja-dub.mp4` には映像も入っている。吹き替えが済んだら、
取得したままの `parts/`、結合済みの `<名>.mp4`、音声の中間ファイル
（`audio/lines/`、`audio/ja.wav`、`work/audio16k.wav`）は要らない。
`tut slim` がそれだけを消す。字幕・用語集・訳・`manifest.json` は残る。

```sh
tut slim
tut slim VEXforAlgorithmicDesign
tut slim HipFlask/GE05 --yes
```

何も付けなければ一覧と空く容量を出すだけで、消さない。消すのは `--yes` のとき。
`out/` の動画が読めて、尺が元動画と合うコースだけが対象になる。
消したコースは `work/slimmed.json` が目印になり、`tut run` は再取得しない。
読みを直して `tts` をやり直す予定なら `--keep-audio`（変わらない行の音声は使い回せる）。
作り直すときは `tut get <URL> -n <名前>` で取り直す（目印は外れる）。

Mac と Windows で同じ構成にしておくと、コースのフォルダ（または `subs/` だけ）を
もう一方の同じ場所に置けば続きから進められる。動画はそれぞれのマシンで `tut get` し直せばよい。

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
