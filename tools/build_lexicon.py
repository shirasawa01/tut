#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Houdini から書き出した一覧（lexicon/raw/<版>/）を、tut が読む形にまとめる。

    pip install wordfreq
    python3 tools/build_lexicon.py lexicon/raw/22.0.368

出力は lexicon/houdini.tsv（ノード名とVEX関数）と
lexicon/houdini_parms.tsv（パラメータとタブのラベル）。
列は 種類 / ふつうの英単語か / 名前。

「ふつうの英単語か」は、その名前が英語の会話にも普通に出てくる語だけで
できているかどうか（Merge、Sort、fit、Add Point）。こういう名前は、原文に
出てきただけでは名前と決められないので、tut は手がかり（大文字始まり、
直後の node / function など）があるときだけ名前として扱う。
英単語の頻度表は実行時には要らない。ここで判定して結果だけを書き出す。
"""

import csv
import json
import re
import sys
from pathlib import Path

from wordfreq import zipf_frequency

# この頻度以上なら「ふつうの英単語」。
#   merge 3.8 / scatter 3.4 / subdivide 2.3 / interpolate 2.0  → ふつう
#   remap 1.9 / resample 1.5 / lerp 1.1 / chramp 0             → 固有
# 3.0 で切ると specular、interpolate、subdivide、visualize のような
# 技術寄りの一般語が「固有の名前」になり、動詞まで英語で残ってしまう。
COMMON_ZIPF = 2.0

# 頻度では一般語に見えるが、Houdini の文脈では名前でしかない語。
ALWAYS_DISTINCT = {"wrangle", "vellum", "pyro", "voronoi", "houdini",
                   "karma", "mantra", "solaris", "kinefx", "nurbs", "bezier"}

# 話に出てくる種類だけ。Data（DOPの内部データ）や Shop は外す。
CATEGORIES = ("Sop", "Dop", "Lop", "Top", "Cop", "Cop2", "Chop",
              "Object", "Driver", "Vop")

WORD_RE = re.compile(r"[A-Za-z0-9]+")


def is_common_word(w):
    if len(w) <= 2:
        return True                 # to, of, by, at
    if w.isupper() or any(c.isdigit() for c in w):
        return False                # VDB, APEX, UV, 2D
    if re.search(r"[a-z][A-Z]", w):
        return False                # PolyExtrude, HeightField
    if w.lower() in ALWAYS_DISTINCT:
        return False
    return zipf_frequency(w.lower(), "en") >= COMMON_ZIPF


def is_common(term):
    return all(is_common_word(w) for w in WORD_RE.findall(term))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    raw = Path(sys.argv[1])
    root = Path(__file__).resolve().parent.parent
    meta = json.loads((raw / "meta.json").read_text(encoding="utf-8"))

    rows = {}       # 小文字の名前 → (種類, 名前)

    with (raw / "nodes.tsv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if (r["category"] not in CATEGORIES
                    or r["hidden"] == "1" or r["deprecated"] == "1"):
                continue
            label = re.sub(r"\s*\([^)]*\)\s*$", "", r["label"]).strip()  # (Beta)
            if not WORD_RE.search(label):
                continue
            rows.setdefault(("node", label.lower()), ("node", label))

    with (raw / "vex_functions.tsv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            name = r["name"]
            if name.startswith("_") or len(name) < 2:
                continue
            rows.setdefault(("vex", name.lower()), ("vex", name))

    out = root / "lexicon" / "houdini.tsv"
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(f"# Houdini {meta['houdini_version']} から書き出した名前の一覧"
                f"（{meta['dumped']}）。\n")
        f.write("# tools/build_lexicon.py が作る。手で直さない"
                "（足したい語は extra.tsv へ）。\n")
        f.write("kind\tcommon\tterm\n")
        for kind, term in sorted(rows.values(), key=lambda x: (x[0], x[1].lower())):
            f.write(f"{kind}\t{1 if is_common(term) else 0}\t{term}\n")

    # パラメータとタブのラベル。Cusp Angle、Uniform Scale、Group Type など。
    # ほとんどがふつうの英単語なので、tut は大文字始まりか、直後に
    # parameter と続くときだけ名前として扱う。common は常に 1。
    parms = {}
    for f in sorted(raw.glob("parms_*.tsv")):
        with f.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
                label = r["label"].strip()
                words = WORD_RE.findall(label)
                if (not 1 <= len(words) <= 5
                        or not re.fullmatch(r"[A-Za-z0-9 \-/&.']+", label)
                        or not any(c.isalpha() for c in label)
                        or ("node", label.lower()) in rows):
                    continue
                parms.setdefault(label.lower(), label)
    pout = root / "lexicon" / "houdini_parms.tsv"
    with pout.open("w", encoding="utf-8", newline="\n") as f:
        f.write(f"# Houdini {meta['houdini_version']} のパラメータとタブのラベル"
                f"（{meta['dumped']}）。\n")
        f.write("# tools/build_lexicon.py が作る。手で直さない。\n")
        f.write("kind\tcommon\tterm\n")
        for label in sorted(parms.values(), key=str.lower):
            f.write(f"parm\t1\t{label}\n")
    print(f"{pout}: {len(parms)} 件")

    n = {}
    for kind, term in rows.values():
        key = (kind, "common" if is_common(term) else "distinct")
        n[key] = n.get(key, 0) + 1
    print(f"{out}: {len(rows)} 件")
    for k in sorted(n):
        print(f"  {k[0]:<5} {k[1]:<8} {n[k]}")


if __name__ == "__main__":
    main()
