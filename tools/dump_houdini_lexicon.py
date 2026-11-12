# -*- coding: utf-8 -*-
"""
Houdini から、ノード名・VEX関数・パラメータのラベルを書き出す。

Houdini の版が変わったときに一度だけ実行する。

    hython tools/dump_houdini_lexicon.py lexicon/raw/<版>
    python3 tools/build_lexicon.py lexicon/raw/<版>

Houdini の Python Shell から動かすなら:

    exec(open("tools/dump_houdini_lexicon.py").read()); dump("lexicon/raw/<版>")

読むのは型の定義だけで、開いているシーンには触れない。
全部で1分ほどかかり、そのあいだ Houdini の画面は固まる。
"""

import json
import os
import re
import subprocess
import sys
import time

import hou

# パラメータのラベルを集める種類。VOP と DOP の内部データは量が多いわりに
# 話に出てこないので外す。
PARM_CATEGORIES = ("Sop", "Object", "Dop", "Lop", "Top", "Cop", "Cop2",
                   "Driver", "Chop")


def _clean(s):
    return re.sub(r"[\t\r\n]+", " ", str(s)).strip()


def _walk(templates, acc):
    for pt in templates:
        try:
            label = _clean(pt.label())
            folder = isinstance(pt, hou.FolderParmTemplate)
            if label:
                acc.append(("folder" if folder else "parm",
                            _clean(pt.name()), label))
            if folder:
                _walk(pt.parmTemplates(), acc)
        except Exception:
            pass


def dump_nodes(out_dir):
    rows = []
    for catname, cat in sorted(hou.nodeTypeCategories().items()):
        for name, nt in sorted(cat.nodeTypes().items()):
            try:
                rows.append("\t".join([
                    catname, _clean(name), _clean(nt.description()),
                    "1" if nt.hidden() else "0",
                    "1" if nt.deprecated() else "0"]))
            except Exception:
                pass
    with open(os.path.join(out_dir, "nodes.tsv"), "w",
              encoding="utf-8", newline="\n") as f:
        f.write("category\tname\tlabel\thidden\tdeprecated\n")
        f.write("\n".join(rows) + "\n")
    return len(rows)


def dump_vex(out_dir):
    """vcc -X <context> の出力から、関数とグローバル変数の名前を拾う。"""
    vcc = os.path.join(hou.getenv("HFS"), "bin", "vcc")
    ctxs = subprocess.run([vcc, "--list-context"], capture_output=True,
                          text=True, timeout=30).stdout.split()
    funcs, gvars = {}, {}
    sig = re.compile(r"^\s+[A-Za-z0-9_\[\] ]+?\s+([A-Za-z_][A-Za-z0-9_]*)\(")
    gv = re.compile(r"^\s+\([^)]*\)\s+\S+\s+([A-Za-z_][A-Za-z0-9_]*)\s*$")
    for c in ctxs:
        try:
            txt = subprocess.run([vcc, "-X", c], capture_output=True,
                                 text=True, timeout=60).stdout
        except Exception:
            continue
        sect = None
        for line in txt.splitlines():
            if line and not line[0].isspace():
                sect = line.strip().rstrip(":")
                continue
            if sect == "Functions":
                m = sig.match(line)
                if m:
                    funcs.setdefault(m.group(1), set()).add(c)
            elif sect == "Global Variables":
                m = gv.match(line)
                if m:
                    gvars.setdefault(m.group(1), set()).add(c)
    for fn, table in (("vex_functions.tsv", funcs), ("vex_globals.tsv", gvars)):
        with open(os.path.join(out_dir, fn), "w",
                  encoding="utf-8", newline="\n") as f:
            f.write("name\tcontexts\n")
            for k in sorted(table):
                f.write(k + "\t" + ",".join(sorted(table[k])) + "\n")
    return ctxs, len(funcs), len(gvars)


def dump_parms(out_dir, catname):
    cat = hou.nodeTypeCategories()[catname]
    labels = {}
    for name, nt in sorted(cat.nodeTypes().items()):
        if nt.hidden() or nt.deprecated():
            continue
        acc = []
        try:
            _walk(nt.parmTemplateGroup().entries(), acc)
        except Exception:
            pass
        for kind, pname, label in acc:
            rec = labels.setdefault((kind, label), [0, name, pname])
            rec[0] += 1
    with open(os.path.join(out_dir, "parms_%s.tsv" % catname), "w",
              encoding="utf-8", newline="\n") as f:
        f.write("kind\tlabel\tnode_types\texample_type\texample_parm\n")
        for (kind, label), (cnt, name, pname) in sorted(
                labels.items(), key=lambda kv: (-kv[1][0], kv[0][1])):
            f.write("%s\t%s\t%d\t%s\t%s\n" % (kind, label, cnt, name, pname))
    return len(labels)


def dump(out_dir):
    out_dir = os.path.expanduser(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    n_nodes = dump_nodes(out_dir)
    ctxs, n_funcs, n_globals = dump_vex(out_dir)
    for catname in PARM_CATEGORIES:
        dump_parms(out_dir, catname)
    meta = {"houdini_version": hou.applicationVersionString(),
            "dumped": time.strftime("%Y-%m-%d"),
            "node_types": n_nodes, "vex_functions": n_funcs,
            "vex_globals": n_globals, "contexts": ctxs}
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print("%s: %d node types, %d VEX functions (%.0f s)"
          % (out_dir, n_nodes, n_funcs, time.time() - t0))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    dump(sys.argv[1])
