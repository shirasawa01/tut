#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
読み上げ用の読み（英語 → カタカナ）の表を作る。

    pip install e2k alkana wordfreq
    python3 tools/build_readings.py

出力は lexicon/readings.tsv。tut tts はこれを見て、字幕に残った英語を
カタカナに置き換えてから VOICEVOX に渡す（字幕はそのまま）。

対象の語:
  ・lexicon/ の名前（ノード・VEX関数・パラメータ）に出てくる語
  ・英語のよく使う語（wordfreq の上位）
読みは2つの道具を使い分ける。
  ・alkana（英単語→カタカナの辞書）: ふつうの語に強い（to→トゥー、
    python→パイソン、paste→ペイスト）。ただし発音寄りの表記が混ざる
    （geometry→ジオメトゥリー、vertex→ヴァーテクス）
  ・e2k（綴りからカタカナを推定するモデル）: 辞書に無い語にも読みを
    付けられ、技術用語は慣用の表記になりやすい（ジオメトリー、
    エクストルード）。短い語は外しやすい（to→トー、by→ビー）
Houdini の名前に出てくる4文字以上の語はモデル、それ以外は辞書を優先する。
辞書の発音寄りの表記（スケイル、デイタ、ロウテイト）は長音に直して使う。
外れた読みは lexicon/readings_extra.tsv に書けば上書きできる。
"""

import re
from pathlib import Path

import alkana
import e2k
from wordfreq import top_n_list

ROOT = Path(__file__).resolve().parent.parent
LEX = ROOT / "lexicon"
TOP_N = 40000
KATAKANA = re.compile(r"^[ァ-ヴー]+$")
WORD = re.compile(r"[A-Za-z]+")


def words_from_lexicon():
    out = set()
    for fn in ("houdini.tsv", "houdini_parms.tsv", "extra.tsv"):
        f = LEX / fn
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if line.startswith("#") or len(parts) < 3 or parts[0] == "kind":
                continue
            for w in WORD.findall(parts[2]):
                # PolyExtrude → poly / extrude
                for p in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", w):
                    out.add(p.lower())
                out.add(w.lower())
    return out


DIPHTHONG = [(re.compile(r"(?<=.)([ケセテネヘメレゲゼデベペ])イ"), r"\1ー"),
             (re.compile(r"(?<=.)([コソトノホモロゴゾドボポ])ウ"), r"\1ー"),
             (re.compile(r"^([ケセテネヘメレゲゼデベペ])イ(?!ー)"), r"\1ー"),
             (re.compile(r"^([コソトノホモロゴゾドボポ])ウ(?!ー)"), r"\1ー")]


def normalize_dict_reading(k):
    """辞書の発音寄りの表記を、外来語の慣用に寄せる。スケイル→スケール"""
    for pat, rep in DIPHTHONG:
        k = pat.sub(rep, k)
    return k


def main():
    tech = words_from_lexicon()
    words = set(tech)
    words |= {w for w in top_n_list("en", TOP_N) if WORD.fullmatch(w)}
    words = sorted(w for w in words if len(w) >= 2)
    c2k = e2k.C2K()
    rows, dropped = [], 0
    for w in words:
        a = alkana.get_kana(w)
        use_dict = (a and KATAKANA.match(a)
                    and (len(w) <= 3 or (w not in tech
                                         and not re.search("[ヴゥ]", a))))
        k = normalize_dict_reading(a) if use_dict else c2k(w)
        if KATAKANA.match(k or ""):
            rows.append((w, k))
        else:
            dropped += 1
    out = LEX / "readings.tsv"
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write("# 読み上げ用の読み。tools/build_readings.py が作る。手で直さない"
                "（直したい読みは readings_extra.tsv へ）。\n")
        for w, k in rows:
            f.write(f"{w}\t{k}\n")
    print(f"{out}: {len(rows)} 語（カタカナにならず捨てた {dropped} 語）")


if __name__ == "__main__":
    main()
