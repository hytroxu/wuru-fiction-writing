# -*- coding: utf-8 -*-
"""纯统计工具（v8.0.0 起不参与裁定）。

只输出作者可能想看的数字，不判达标、不判红线、不输出 verdict。
"""
import io
import json
import os
import re
import statistics
import sys

CJK = re.compile(r"[\u4e00-\u9fff]")
SENT_END = re.compile(r"[。！？!?；;]+")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python count_metrics.py <正文.md>")
        sys.exit(1)
    with io.open(args[0], "r", encoding="utf-8-sig") as f:
        text = f.read()
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    sents = [s.strip() for s in SENT_END.split(text) if CJK.findall(s)]
    sl = [len(CJK.findall(s)) for s in sents] or [0]
    pl = [len(CJK.findall(p)) for p in paras] or [0]
    chars = "".join(CJK.findall(text))
    d = {"file": os.path.abspath(args[0]), "hanzi": len(chars),
         "paras": len(paras), "sents": len(sents),
         "sent_len_mean": round(statistics.mean(sl), 1),
         "sent_len_cv": round(statistics.pstdev(sl) / max(statistics.mean(sl), 1), 3),
         "para_len_max": max(pl), "para_len_min": min(pl),
         "char_variety": round(len(set(chars)) / max(len(chars), 1), 3),
         # v9.10.5：补「」『』。此前只认 “ ” 与 " "，中文角引号写成的台词一律计 0，
         # 与 content_gate 的 QUOTE_RE（认「」）口径相反，两脚本对同一段正文给出矛盾结论。
         "quotes": len(re.findall(r"[“\"「『][^”\"」』]{2,}[”\"」』]", text))}
    print("METRICS_JSON: " + json.dumps(d, ensure_ascii=False, separators=(",", ":")))
    print("（以上仅为参考数字，v8.0.0 不作任何判据）")
    sys.exit(0)


if __name__ == "__main__":
    main()
