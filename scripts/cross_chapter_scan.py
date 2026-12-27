# -*- coding: utf-8 -*-
"""跨章复写 / 高频装置扫描器（v9.4.0 · DIAG 诊断工具，不进交付闸门）。

依据：8 个项目约 700 章去 AI 实做记录的一致结论——
  「同一个身体动作、同一句安慰、同一个口头禅会跨章反复回来，读者读到第三次出戏；
    单章看不出来，必须脚本全量扫，范围不说清的数字都是假数字。」

只做诊断、不裁定、不写文件、不阻断交付（blocks 恒 0，exit 恒 0）：
  - ① 逐字复写：去标点只比汉字，滑动窗口，报 >=N 字（默认 8）的公共子串；
  - ② 高频装置：统计一组常见"节奏点动作/口头禅"的跨章出现，标出跨章复用的装置；
  - ③ 形状同构：抽出每章开篇首句 / 结尾末句，供人工抄在一起比对是否同型。

用法：
  python cross_chapter_scan.py <正文目录或通配符父目录> [--min 8] [--json]
  例：python cross_chapter_scan.py 正文/第一卷
      python cross_chapter_scan.py 编辑产物/质检 --glob '第*章.md'

说明：
  - 输入是「一个目录下的多个章节文件」，按文件名自然排序；
  - 专有名词（公司全名/法条/地址）命中属正常，人工判定放行；
  - 一切数字是诊断线索，须回原文核对；本脚本不判断"改没改到位"。
"""
import io
import json
import os
import re
import sys
from collections import defaultdict

CJK = re.compile(r"[\u4e00-\u9fff]")

# 高频"节奏点装置"候选（诊断提示，不是判据、不是配额）。
# 来自多个项目实测抓到的跨章复用动作——命中只提示"这几章在同一节奏点做同一件事"。
DEVICES = [
    "看了一眼", "停了一下", "停住", "回头", "走到门口", "没接", "没答",
    "静了几秒", "没再问", "想了想", "数到一半", "重新数", "报了个", "改了口",
    "把手", "手在裤子上蹭", "摸出", "塞进兜里", "折成四折",
    "按了一下", "敲了两下", "站着没动", "往里带半步", "抬起眼", "低下了头",
]


def setup_io():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def hanzi_only(text):
    """去标题行、去 markdown 标记，只留汉字串（用于逐字比对）。"""
    lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("#") or s.startswith("---"):
            continue
        lines.append("".join(CJK.findall(s)))
    return "".join(lines)


def first_last_sentence(text):
    """抽开篇首句 / 结尾末句（按句号问号叹号分，取含汉字的第一句与最后一句）。"""
    body = "\n".join(ln.strip() for ln in text.splitlines()
                     if ln.strip() and not ln.strip().startswith("#"))
    parts = [p.strip() for p in re.split(r"[。！？!?]", body) if CJK.findall(p)]
    first = parts[0] if parts else ""
    last = parts[-1] if parts else ""
    return (first[:60], last[:60])


def substrings(s, n):
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def load_chapters(directory, pattern):
    if not os.path.isdir(directory):
        return []
    files = [os.path.join(directory, f) for f in os.listdir(directory)
             if f.endswith(".md") and fn_match(f, pattern)]
    files.sort()
    out = []
    for fp in files:
        try:
            with io.open(fp, "r", encoding="utf-8-sig", errors="replace") as fh:
                t = fh.read()
        except OSError:
            continue
        out.append((os.path.basename(fp), t, hanzi_only(t)))
    return out


def fn_match(name, pattern):
    import fnmatch
    return fnmatch.fnmatch(name, pattern) if pattern else True


def scan(chapters, min_len):
    report = {"blocks": 0, "mode": "DIAG", "chapters": len(chapters),
              "min_substring": min_len, "repeats": [], "devices": [], "shapes": []}

    # ① 逐字复写：两两最长公共子串（用哈希集合求交，取最长）。
    seen = {}  # substr -> first chapter label
    for label, _t, hz in chapters:
        subs = substrings(hz, min_len)
        for sub in subs:
            if sub in seen and seen[sub] != label:
                prev = seen[sub]
                # 只记录每个 (prev,label) 对里最长的一条，避免爆炸
                rec = None
                for r in report["repeats"]:
                    if r["a"] == prev and r["b"] == label:
                        rec = r
                        break
                if rec is None:
                    rec = {"a": prev, "b": label, "sample": sub, "len": len(sub), "count": 1}
                    report["repeats"].append(rec)
                else:
                    rec["count"] += 1
                    if len(sub) > rec["len"]:
                        rec["sample"], rec["len"] = sub, len(sub)
            else:
                seen.setdefault(sub, label)
    report["repeats"].sort(key=lambda r: -r["len"])
    report["repeats"] = report["repeats"][:40]

    # ② 高频装置：每章出现次数 + 出现在几章
    dev_chapters = defaultdict(set)
    dev_total = defaultdict(int)
    for label, text, _hz in chapters:
        for d in DEVICES:
            c = text.count(d)
            if c:
                dev_total[d] += c
                dev_chapters[d].add(label)
    for d in sorted(DEVICES, key=lambda x: -len(dev_chapters[x])):
        nc = len(dev_chapters[d])
        if nc >= 2 and dev_total[d] >= 2:
            report["devices"].append({"device": d, "total": dev_total[d],
                                      "chapters": nc,
                                      "where": sorted(dev_chapters[d])})

    # ③ 形状同构：开篇/收尾，供人工抄在一起看
    for label, text, _hz in chapters:
        first, last = first_last_sentence(text)
        report["shapes"].append({"chapter": label, "open": first, "close": last})

    return report


def show(report):
    print("CROSS_CHAPTER_JSON: " + json.dumps(report, ensure_ascii=False, separators=(",", ":")))
    print("\n[跨章扫描 · DIAG 诊断，不裁定、不阻断交付]")
    print("章节数：%d ｜ 复写窗口：>=%d 字" % (report["chapters"], report["min_substring"]))
    if report["repeats"]:
        print("\n① 逐字复写（跨章公共子串，按长度排序，专有名词可人工放行）：")
        for r in report["repeats"][:15]:
            print("   · %d字 %s ↔ %s：%s" % (r["len"], r["a"], r["b"], r["sample"]))
    else:
        print("\n① 逐字复写：无 >=%d 字跨章重合" % report["min_substring"])
    if report["devices"]:
        print("\n② 高频装置（跨章复用的节奏点动作，命中提示『换装置』）：")
        for d in report["devices"][:15]:
            print("   · %s：共 %d 次 / %d 章" % (d["device"], d["total"], d["chapters"]))
    else:
        print("\n② 高频装置：无明显跨章复用")
    print("\n③ 形状（开篇首句 / 结尾末句，抄在一起看是否同型）：")
    for s in report["shapes"]:
        print("   · %s" % s["chapter"])
        print("     开：%s" % s["open"])
        print("     收：%s" % s["close"])
    print("\n注意：以上均为诊断线索，须回原文核对；本脚本不判断『改没改到位』，不进闸门。")


def main():
    setup_io()
    argv = sys.argv[1:]
    as_json = "--json" in argv
    min_len, pattern = 8, ""
    positional = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            i += 1
            continue
        if a == "--min" and i + 1 < len(argv):
            min_len = int(argv[i + 1]); i += 2; continue
        if a == "--glob" and i + 1 < len(argv):
            pattern = argv[i + 1]; i += 2; continue
        positional.append(a); i += 1
    if not positional:
        print("用法: python cross_chapter_scan.py <章节目录> [--min 8] [--glob '第*章.md'] [--json]")
        return 1
    chapters = load_chapters(positional[0], pattern)
    if not chapters:
        print("CROSS_CHAPTER_JSON: " + json.dumps(
            {"blocks": 0, "mode": "DIAG", "error": "no chapters found",
             "directory": positional[0]}, ensure_ascii=False))
        print("未在目录找到章节 .md 文件：%s" % positional[0])
        return 0
    report = scan(chapters, min_len)
    if as_json:
        print("CROSS_CHAPTER_JSON: " + json.dumps(report, ensure_ascii=False, separators=(",", ":")))
    else:
        show(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
