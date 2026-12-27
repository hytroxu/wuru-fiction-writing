# -*- coding: utf-8 -*-
"""基础可读性检查（v8.0.0）。

不再做任何形态配额判定。只拦：空稿、非 UTF-8、无段落、引号不配对。
其余统计（句长、段长、对话占比等）仅供作者参考，不进裁定。
"""
import json
import os
import re
import sys

CJK = re.compile(r"[\u4e00-\u9fff]")


def setup_io():
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main():
    setup_io()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python novel_gate.py <正文.md>")
        sys.exit(1)
    fp = os.path.abspath(args[0])
    try:
        with open(fp, "rb") as f:
            raw = f.read()
        # Windows 下文本写盘会产生 CRLF；直接 decode 会保留，导致 split("\n\n") 分段失效
        text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except (OSError, UnicodeDecodeError) as e:
        print("NOVEL_ERROR: %s" % e)
        sys.exit(1)
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    hanzi = len(CJK.findall(text))
    blocks, warns = [], []
    if not text.strip() or hanzi < 30:
        blocks.append("空稿或正文过短（汉字 %d）" % hanzi)
    if len(paras) < 2:
        blocks.append("无有效段落分段")
    if text.count("“") != text.count("”"):
        warns.append("中文引号数不配对（请人工核对）")
    print("# 基础检查 novel_gate.py (v8.0.0): %s" % fp)
    print("段落 %d ｜ 汉字 %d ｜ 最长段 %d" %
          (len(paras), hanzi, max([len(CJK.findall(p)) for p in paras] or [0])))
    for w in warns:
        print("  ○ " + w + "（提示，不作判据）")
    result = {"file": fp, "hanzi": hanzi, "paras": len(paras),
              "blocks": len(blocks), "warns": len(warns),
              "verdict": "BLOCK" if blocks else "PASS"}
    print("GATE_JSON: " + json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    sys.exit(2 if blocks else 0)


if __name__ == "__main__":
    main()
