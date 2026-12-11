# -*- coding: utf-8 -*-
"""S4 self-check for paper03_CN (standard library only; does not replace check_tex.py).

Usage: py paper03_CN_selfcheck.py [tex]
Covers: banned terms, placeholder residue, label/ref/cite consistency,
abstract length, per-section length share, prose numbers absent from tables/captions.
"""
import os
import re
import sys
from collections import Counter, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "paper03_CN_AI-Modify-26-12-02.tex")
BIBS = ["reference-base.bib", "reference-suggested.bib"]

# term -> regex of allowed contexts (matched against a 12-char window around the hit)
BANNED = OrderedDict([
    ("首次", None), ("填补空白", None), ("据我们所知", None),
    ("状态欺骗", None), ("状态造假", None),
    ("互证机制", None), ("协同验证", None), ("交叉验证", r"多源数据交叉验证"),
    ("沉默归责", None), ("静默检测", None),
    ("联合", r"联合界"), ("融合", None), ("一体化", None),
    ("对手设备", None), ("邻居设备", None), ("伙伴设备", None),
    ("见证图", None), ("耦合图", None), ("见证者组", None), ("证人集", None),
    ("最小割", None), ("串谋规模", None),
    ("盲区", None), ("死角", None),
    ("令牌", None), ("根密钥", None), ("锚点", None),
    ("超时窗", None), ("等待期", None),
    ("白盒", None), ("全知", None),
    ("按需探测", None),
])
PLACEHOLDER = re.compile(r"TODO|\\todo|XXX|\?\?|待填|待补|\[ref_(insert|check)")
CJK = re.compile(r"[\u4e00-\u9fff]")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def strip_comments(t):
    return "\n".join(re.sub(r"(?<!\\)%.*", "", ln) for ln in t.split("\n"))


def body_of(t):
    a, b = t.find("\\begin{abstract}"), t.find("\\end{document}")
    return t[a:b] if a >= 0 else t


def line_of(t, pos):
    return t.count("\n", 0, pos) + 1


def main():
    raw = read(TEX)
    t = strip_comments(raw)
    body = body_of(t)
    off = t.find(body)
    fails = 0

    print("== 1. 禁用词 ==")
    hits = 0
    for term, allow in BANNED.items():
        for m in re.finditer(re.escape(term), body):
            win = body[max(0, m.start() - 6): m.end() + 6]
            if allow and re.search(allow, win):
                continue
            hits += 1
            print("  L%d  %s  …%s…" % (line_of(t, off + m.start()), term, win.replace("\n", " ")))
    print("  命中 %d 处" % hits)
    fails += hits

    print("== 2. 占位符与未消解标记（含注释） ==")
    ph = [(line_of(raw, m.start()), m.group(0)) for m in PLACEHOLDER.finditer(body_of(raw))]
    ph = [(l + line_of(raw, raw.find(body_of(raw))) - 1, g) for l, g in ph]
    for l, g in ph:
        print("  L%d  %s" % (l, g))
    print("  命中 %d 处" % len(ph))
    fails += len(ph)

    print("== 3. 标签、引用与文献 ==")
    labels = re.findall(r"\\label\{([^}]+)\}", t)
    refs = set()
    for m in re.finditer(r"\\(?:ref|eqref|autoref|cref|Cref)\{([^}]+)\}", t):
        refs |= {k.strip() for k in m.group(1).split(",")}
    dup = [k for k, c in Counter(labels).items() if c > 1]
    orphan = sorted(set(labels) - refs)
    undef = sorted(refs - set(labels))
    print("  标签 %d 个；重复 %s；未被引用 %s；引用了未定义 %s" % (len(labels), dup or "无", orphan or "无", undef or "无"))
    fails += len(dup) + len(undef)
    cites = set()
    for m in re.finditer(r"\\cite[pt]?\*?\{([^}]+)\}", body):
        cites |= {k.strip() for k in m.group(1).split(",")}
    keys = set()
    for b in BIBS:
        p = os.path.join(HERE, b)
        if os.path.exists(p):
            keys |= set(re.findall(r"@\w+\{([^,\s]+),", read(p)))
    missing = sorted(cites - keys)
    print("  被引条目 %d 条；bib 中缺失 %s" % (len(cites), missing or "无"))
    fails += len(missing)

    print("== 4. 摘要字数 ==")
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S)
    ab = m.group(1) if m else ""
    print("  汉字 %d，含数学与西文的总字符 %d" % (len(CJK.findall(ab)), len(re.sub(r"\s", "", ab))))

    print("== 5. 各章篇幅占比（汉字） ==")
    secs = [(mm.start(), mm.group(1)) for mm in re.finditer(r"\\section\{([^}]+)\}", body)]
    total = len(CJK.findall(body))
    for i, (s, name) in enumerate(secs):
        e = secs[i + 1][0] if i + 1 < len(secs) else len(body)
        n = len(CJK.findall(body[s:e]))
        print("  %-12s %5d  %4.1f%%" % (name, n, 100.0 * n / total))

    print("== 6. 正文数字未见于任何表格或图注（供人工核对，非失败项） ==")
    floats = r"\\begin\{(table\*?|figure\*?)\}.*?\\end\{\1\}"
    tabtext = " ".join(mm.group(0) for mm in re.finditer(floats, body, re.S))
    prose = re.sub(floats, " ", body, flags=re.S)
    num = re.compile(r"(?<![\w.{])(\d+(?:\.\d+)?)(?![\w}])")
    tabnums = set(num.findall(tabtext.replace("\\,", "").replace("{,}", "")))
    seen = OrderedDict()
    for mm in num.finditer(prose.replace("\\,", "").replace("{,}", "")):
        v = mm.group(1)
        if "." in v and v not in tabnums and v not in seen:
            seen[v] = 1
    print("  %d 个小数仅见于正文：%s" % (len(seen), ", ".join(seen)))

    print("== 结论：%s（失败项 %d） ==" % ("通过" if fails == 0 else "未通过", fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
