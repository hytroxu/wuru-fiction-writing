# -*- coding: utf-8 -*-
"""设计兑现闸门（v8.0.0 已停用）。

v7.x 的逐句表对齐、情绪曲线、伏笔台账、评分卡、遮名测试等配额校验全部作废。
本文件保留只为兼容旧命令，恒输出 PASS，不参与任何裁定。
"""
import json
import os
import sys

fp = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else ""
print("# 设计兑现闸门 continuity_gate.py：v8.0.0 已停用，不作裁定")
result = {"file": fp, "blocks": 0, "details": [], "verdict": "PASS",
          "note": "v8.0.0 配额校验已全部删除"}
print("CONTINUITY_JSON: " + json.dumps(result, ensure_ascii=False, separators=(",", ":")))
sys.exit(0)
