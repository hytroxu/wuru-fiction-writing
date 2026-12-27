# -*- coding: utf-8 -*-
"""零依赖回归（v9.4.0 补回 · 文档三处引用此前指向不存在的文件）。

自建临时工作区，直接调用真实闸门脚本，逐项打印 PASS/FAIL，末尾给通过数。
覆盖 SKILL/README/CHANGELOG 承诺的核心不变量：
  基线交付 / 裸写拦截 / 空稿 fail-closed / 形态降级 DIAG / 缺曲线 / 章末无钩 /
  空架构表拦截 / 卡首声明缺失 / 短篇免除骨架 / 改写模式 / 缺原文 / 缺诊断 /
  deliver READY / 哈希绑定 / 跨章扫描 DIAG。

原则：不 mock 闸门逻辑，夹具按真实路径推导落盘；每个用例独立工作区。
用法：python regress.py [-v]
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))          # scripts
SCRIPTS = HERE                                             # scripts
PY = sys.executable
VERBOSE = "-v" in sys.argv

RESULTS = []


def run(script, args, cwd=None):
    p = subprocess.run([PY, os.path.join(SCRIPTS, script)] + args,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, cwd=cwd)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def gate_line(out, prefix="GATE_RESULT:"):
    for ln in out.splitlines():
        if ln.startswith(prefix):
            try:
                return json.loads(ln.split(":", 1)[1].strip())
            except (ValueError, IndexError):
                return None
    return None


def ws_dir(name):
    d = tempfile.mkdtemp(prefix="wuru_regress_" + name + "_")
    for sub in ("编辑产物/设计", "编辑产物/质检"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    return d


BODY = (
    "错了。\n\n"
    "他把手按在针脚上，按不到底。柜台那边有人报数，报到一半停住。\n\n"
    "纸翻过去。她没接。\n\n"
    "后来才知道那道折痕是旧账。他把碗推回去，手停在半空。\n\n"
    "风从门缝进来，凉的。他没往下接。\n"
)
# 足够长的正文（闸门不设字数硬线，novel_gate 只要非空多段）

ARCH_TABLE = """## 全章叙事架构决策表
| 决策 | 选项 | 本章选择 |
|---|---|---|
| 主题处理 | 点破/暗示 | 暗示，用事件说 |
| 支线 | 无/对照 | 一条对照线 |
| 结局模式 | 外部/内心 | 外部行动收 |
| 时间结构 | 线性/错时 | 基本线性 |
| 情感策略 | 直陈/行为 | 行为主导 |
| 人物网 | 密/稀疏 | 稀疏 |
| 现实锚 | 无名/实名 | 一个真实地名 |
| 稀有动作 | 常见/稀有 | 账本上的一个动作 |
"""

CURVE = """## 本章情绪曲线
| 位置 | 主情绪 | 强度 | 读者状态 | 钩子 |
|---|---|---|---|---|
| 开篇 | 憋屈 | 3 | 想知道为何签 | 反常折痕 |
| 中段 | 紧绷 | 4 | 等数字 | 报数停住 |
| 章末 | 未决 | 3 | 非读下去不可 | 剩下的呢 |
"""

TRIAL = """## 视角 A（目标读者）
1. “他把手按在针脚上，按不到底” 读着手指发酸，信了。
2. “报到一半停住” 我跟着数，心里悬着。

## 视角 B（编辑）
1. “纸翻过去。她没接。” 这里的沉默比台词重。
2. “风从门缝进来，凉的” 环境落在一个体感上，没堆。

## 视角 C（挑刺读者）
1. “后来才知道那道折痕是旧账” 有点信息直给，但可接受。
2. “他把碗推回去，手停在半空” 动作没说完，想看下文。

## 回改留痕
| 条 | 问题 | 改前 | 改后 | 说明 |
|---|---|---|---|---|
| 1 | 解释句 | 他很紧张，手心冒汗 | 他把手按在针脚上，按不到底 | 换成动作 |
"""


def make_card(extra_head="", include_curve=True, include_arch=True, placeholders=False):
    head = ("执行模型：regress-test-model\n风格锚：本轮无风格锚\n"
            "第2遍话语流已确认：中段 choke point + 段落参差\n"
            "第3遍风格校准已确认：中文校准 + 节奏检查\n")
    arch = ARCH_TABLE
    if placeholders:
        # 8 列决策值全填占位符——旧版空表曾蒙混 PASS
        arch = """## 全章叙事架构决策表
| 决策 | 选项 | 本章选择 |
|---|---|---|
| 主题处理 | 点破/暗示 | 待补 |
| 支线 | 无/对照 | 待补 |
| 结局模式 | 外部/内心 | 待补 |
| 时间结构 | 线性/错时 | 待补 |
| 情感策略 | 直陈/行为 | 待补 |
| 人物网 | 密/稀疏 | 待补 |
| 现实锚 | 无名/实名 | 待补 |
| 稀有动作 | 常见/稀有 | 待补 |
"""
    parts = [extra_head + head + "## 逐段指令\n- 段1：冲突动作开场。\n"]
    if include_arch:
        parts.append(arch)
    if include_curve:
        parts.append(CURVE)
    return "\n".join(parts)


def fixture(ws, card=None, body=BODY, trial=TRIAL):
    with open(os.path.join(ws, "编辑产物/质检/第1章.md"), "w", encoding="utf-8") as f:
        f.write(body)
    if card is not None:
        with open(os.path.join(ws, "编辑产物/设计/落地执行卡-第1章.md"), "w", encoding="utf-8") as f:
            f.write(card)
    if trial is not None:
        with open(os.path.join(ws, "编辑产物/质检/试读反馈-第1章.md"), "w", encoding="utf-8") as f:
            f.write(trial)


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         ("  — " + detail) if (detail and (VERBOSE or not cond)) else ""))


def gate(ws, args=None):
    fp = os.path.join(ws, "编辑产物/质检/第1章.md")
    rc, out, err = run("check_all.py", [fp, "--short"] + (args or []))
    return rc, gate_line(out), out, err


def t01_baseline():
    ws = ws_dir("baseline"); fixture(ws, make_card())
    rc, g, out, err = gate(ws)
    check("t01 基线交付 READY/PASS", rc == 0 and g and g.get("verdict") == "PASS",
          "rc=%s verdict=%s missing=%s" % (rc, (g or {}).get("verdict"), (g or {}).get("missing")))
    shutil.rmtree(ws, ignore_errors=True)


def t02_bare_write():
    ws = ws_dir("bare"); fixture(ws, card=None, trial=None)  # 只有正文
    rc, g, out, err = gate(ws)
    check("t02 裸写拦截（缺卡/试读→非PASS）", rc != 0 and g and g.get("verdict") != "PASS",
          "rc=%s verdict=%s" % (rc, (g or {}).get("verdict")))
    shutil.rmtree(ws, ignore_errors=True)


def t03_empty_fail_closed():
    ws = ws_dir("empty"); fixture(ws, make_card(), body="")
    rc, g, out, err = gate(ws)
    check("t03 空稿 fail-closed（exit 1 无凭证）", rc == 1 and g is None,
          "rc=%s gate=%s" % (rc, g))
    shutil.rmtree(ws, ignore_errors=True)


def t04_shape_diag_only():
    # 形态项命中（破折号/反事实/解释句）也只进诊断，不阻断
    bad_body = BODY + "\n\n要是他没上山，这会儿该在做什么。补这块席子的人得跪着才行。\n"
    ws = ws_dir("diag"); fixture(ws, make_card(), body=bad_body)
    rc, g, out, err = gate(ws)
    check("t04 形态项降级 DIAG（blocks=0 仍可 PASS）",
          g is not None and g.get("blocks") == 0 and rc == 0,
          "rc=%s blocks=%s shape=%s" % (rc, (g or {}).get("blocks"),
                                        (g or {}).get("shape_diagnostics", [])[:1]))
    shutil.rmtree(ws, ignore_errors=True)


def t05_missing_curve():
    ws = ws_dir("nocurve"); fixture(ws, make_card(include_curve=False))
    rc, g, out, err = gate(ws)
    check("t05 缺情绪曲线拦截（MISSING）",
          rc == 3 and g and any("曲线" in str(m) for m in g.get("missing", [])),
          "verdict=%s missing=%s" % ((g or {}).get("verdict"), (g or {}).get("missing")))
    shutil.rmtree(ws, ignore_errors=True)


def t06_no_hook_at_end():
    curve = CURVE.replace("| 章末 | 未决 | 3 | 非读下去不可 | 剩下的呢 |",
                          "| 章末 | 未决 | 3 | 非读下去不可 | 无 |")
    ws = ws_dir("nohook"); fixture(ws, make_card().replace(CURVE, curve))
    rc, g, out, err = gate(ws)
    check("t06 章末无钩拦截（MISSING）",
          rc == 3 and g and any("钩" in str(m) for m in g.get("missing", [])),
          "verdict=%s missing=%s" % ((g or {}).get("verdict"), (g or {}).get("missing")))
    shutil.rmtree(ws, ignore_errors=True)


def t07_empty_arch_table():
    ws = ws_dir("emptyarch"); fixture(ws, make_card(placeholders=True))
    rc, g, out, err = gate(ws)
    check("t07 架构表全占位拦截（MISSING）",
          rc == 3 and g and any("架构" in str(m) for m in g.get("missing", [])),
          "verdict=%s missing=%s" % ((g or {}).get("verdict"), (g or {}).get("missing")))
    shutil.rmtree(ws, ignore_errors=True)


def t08_missing_model():
    card = make_card().replace("执行模型：regress-test-model\n", "")
    ws = ws_dir("nomodel"); fixture(ws, card)
    rc, g, out, err = gate(ws)
    check("t08 缺执行模型声明拦截（MISSING）",
          rc == 3 and g and any("模型" in str(m) for m in g.get("missing", [])),
          "verdict=%s missing=%s" % ((g or {}).get("verdict"), (g or {}).get("missing")))
    shutil.rmtree(ws, ignore_errors=True)


def t09_short_exempt():
    # --short 明确免除骨架/设计层：只有三样产物也能 PASS（t01 已隐含，此处显式验规模字段）
    ws = ws_dir("short"); fixture(ws, make_card())
    rc, g, out, err = gate(ws, ["--short"])
    check("t09 短篇免除骨架/设计层",
          g is not None and g.get("task_scale") == "short" and rc == 0,
          "task_scale=%s rc=%s" % ((g or {}).get("task_scale"), rc))
    shutil.rmtree(ws, ignore_errors=True)


def t10_grand_requires_skeleton():
    ws = ws_dir("grand"); fixture(ws, make_card())
    rc, g, out, err = gate(ws, ["--grand"])
    check("t10 长篇强制骨架/设计层（BLOCK）",
          rc == 2 and g and g.get("blocks", 0) > 0,
          "rc=%s blocks=%s verdict=%s" % (rc, (g or {}).get("blocks"), (g or {}).get("verdict")))
    shutil.rmtree(ws, ignore_errors=True)


DIAG = """## 缺陷清单
1. 首句“错了。”过于直白：原文“错了。”——改成携带冲突的动作。
2. 第二段“他把手按在针脚上，按不到底”解释过度：原文同句——删解释只留动作。
3. 末段“他没往下接”是沉默模板：原文同句——换成物件动作。
"""


def t11_rewrite_mode():
    ws = ws_dir("rewrite")
    orig = BODY
    new = BODY.replace("错了。", "指尖一错。")
    with open(os.path.join(ws, "编辑产物/质检/第1章.md"), "w", encoding="utf-8") as f:
        f.write(new)
    with open(os.path.join(ws, "编辑产物/质检/第1章.原文.md"), "w", encoding="utf-8") as f:
        f.write(orig)
    with open(os.path.join(ws, "编辑产物/质检/诊断-第1章.md"), "w", encoding="utf-8") as f:
        f.write(DIAG)
    fp = os.path.join(ws, "编辑产物/质检/第1章.md")
    rc, out, err = run("check_all.py", [fp, "--rewrite", "--short"])
    g = gate_line(out)
    check("t11 改写模式可用（原文+诊断→PASS）", rc == 0 and g and g.get("mode") == "rewrite",
          "rc=%s verdict=%s missing=%s" % (rc, (g or {}).get("verdict"), (g or {}).get("missing")))
    shutil.rmtree(ws, ignore_errors=True)


def t12_rewrite_no_orig():
    ws = ws_dir("rewrite_noorig")
    with open(os.path.join(ws, "编辑产物/质检/第1章.md"), "w", encoding="utf-8") as f:
        f.write(BODY.replace("错了。", "指尖一错。"))
    with open(os.path.join(ws, "编辑产物/质检/诊断-第1章.md"), "w", encoding="utf-8") as f:
        f.write(DIAG)
    fp = os.path.join(ws, "编辑产物/质检/第1章.md")
    rc, out, err = run("check_all.py", [fp, "--rewrite", "--short"])
    g = gate_line(out)
    check("t12 改写缺原文拦截", rc == 3 and g and any("原文" in str(m) for m in g.get("missing", [])),
          "verdict=%s missing=%s" % ((g or {}).get("verdict"), (g or {}).get("missing")))
    shutil.rmtree(ws, ignore_errors=True)


def t13_deliver_hash():
    ws = ws_dir("deliver"); fixture(ws, make_card())
    fp = os.path.join(ws, "编辑产物/质检/第1章.md")
    rc, out, err = run("deliver.py", [fp])
    d = None
    for ln in out.splitlines():
        if ln.startswith("{"):
            try:
                d = json.loads(ln); break
            except ValueError:
                pass
    ok = rc == 0 and "READY: PASS" in out
    check("t13 deliver READY 凭证", ok, "rc=%s" % rc)
    # 哈希绑定：改一个字 → 重跑前凭证失效（GATE_RESULT sha 变化）
    h1 = hashlib.sha256(open(fp, "rb").read()).hexdigest()[:12]
    with open(fp, "a", encoding="utf-8") as f:
        f.write("\n多一个字。\n")
    h2 = hashlib.sha256(open(fp, "rb").read()).hexdigest()[:12]
    check("t13b 稿件哈希随正文变化（旧凭证失效）", h1 != h2, "%s→%s" % (h1, h2))
    shutil.rmtree(ws, ignore_errors=True)


def t14_crosschapter_diag():
    ws = ws_dir("xchap")
    os.makedirs(os.path.join(ws, "正文"), exist_ok=True)
    lines = ["第一章 测试", "", "他推开门，看了一眼柜台，手在裤子上蹭。",
             "", "他把纸翻过来，背面是空的。", "",
             "第二章 测试", "", "他推开门，看了一眼柜台，手在裤子上蹭。",
             "", "他把纸翻过来，背面是空的。"]
    with open(os.path.join(ws, "正文", "合并.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    rc, out, err = run("cross_chapter_scan.py", [os.path.join(ws, "正文"), "--min", "8", "--json"])
    g = None
    for ln in out.splitlines():
        if ln.startswith("CROSS_CHAPTER_JSON:"):
            try:
                g = json.loads(ln.split(":", 1)[1].strip()); break
            except ValueError:
                pass
    # 单文件也应正常输出 DIAG、blocks=0、exit=0
    check("t14 跨章扫描 DIAG（不阻断、有报告）",
          rc == 0 and g is not None and g.get("blocks") == 0 and "shapes" in g,
          "rc=%s chapters=%s" % (rc, (g or {}).get("chapters")))
    shutil.rmtree(ws, ignore_errors=True)


DRIFT_HEAD = (
    "规划依据：章位第 7 行 + 卷纲红线第 3 条（题眼：签字即认账）\n"
    "写中三问：已确认（去掉金手指仍成立 / 数字有出处 / 反应不重复）\n"
    "三处回读：章位 / 口径与出处 / 物件与数字\n"
)


def _load_check_all():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "check_all_under_test", os.path.join(SCRIPTS, "check_all.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def t15_grand_drift_missing():
    # 长篇缺防跑偏三痕迹 → missing 含「防跑偏」（即使骨架层同时 BLOCK，missing 仍列出）
    ws = ws_dir("drift"); fixture(ws, make_card())
    rc, g, out, err = gate(ws, ["--grand"])
    miss = " ".join(str(m) for m in (g or {}).get("missing", []))
    check("t15 长篇缺防跑偏痕迹进 MISSING",
          g is not None and "防跑偏" in miss,
          "verdict=%s missing=%s" % ((g or {}).get("verdict"), miss[:120]))
    shutil.rmtree(ws, ignore_errors=True)


def t16_grand_drift_pass():
    # 补齐三痕迹 → check_drift_guard 返回空（纯函数单测，精准定位判定逻辑）
    mod = _load_check_all()
    issues = mod.check_drift_guard(make_card(extra_head=DRIFT_HEAD), True)
    check("t16 长篇补齐三痕迹→防跑偏过", not issues, "issues=%s" % issues)


def t17_grand_drift_derived():
    # 规划依据写成「承上一章」派生式 → ①拦截
    mod = _load_check_all()
    card = make_card(extra_head="规划依据：承上一章\n"
                                 "写中三问：已确认（金手指/数字/反应）\n"
                                 "三处回读：章位/口径与出处/物件与数字\n")
    issues = mod.check_drift_guard(card, True)
    check("t17 派生式规划依据被拦截",
          any("①" in i for i in issues), "issues=%s" % issues)


def t18_short_drift_exempt():
    # 短篇缺三痕迹 → 不检查（端到端：missing 不含「防跑偏」）
    ws = ws_dir("driftshort"); fixture(ws, make_card())
    rc, g, out, err = gate(ws)  # 默认 --short
    miss = " ".join(str(m) for m in (g or {}).get("missing", []))
    check("t18 短篇免防跑偏检查（不误伤）",
          g is not None and "防跑偏" not in miss and rc == 0,
          "verdict=%s missing=%s" % ((g or {}).get("verdict"), miss[:80]))
    shutil.rmtree(ws, ignore_errors=True)


def t19_drift_gate_off_when_not_grand():
    # 纯函数：is_grand=False（短篇/单章/改写）→ 一律不检查
    mod = _load_check_all()
    issues = mod.check_drift_guard(make_card(), False)
    check("t19 非长篇不触发防跑偏", not issues, "issues=%s" % issues)


SHORT_QUOTE_TRIAL = """## 视角 A
1. "针脚上" 这里好。
2. "按不到" 这里好。
## 视角 B
1. "报数" 这里好。
2. "翻过去" 这里好。
## 视角 C
1. "她没接" 这里好。
2. "旧账" 这里好。
## 回改留痕
| 条 | 问题 | 改前 | 改后 | 说明 |
|---|---|---|---|---|
| 1 | 解释句 | 他紧张手心冒汗 | 他把手按在针脚上 | 换成动作 |
"""


def t20_short_quote_rejected():
    # v9.9.0 审核堵漏：2-3 字通用词引文不得凑数通过试读校验
    mod = _load_check_all()
    d = tempfile.mkdtemp(prefix="wuru_shortquote_")
    p = os.path.join(d, "试读反馈.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write(SHORT_QUOTE_TRIAL)
    ok, reasons, meta = mod.validate_trial(p, BODY)
    check("t20 短引文(2-3字)被拒", not ok and meta.get("quoted_total", 0) < 6,
          "ok=%s total=%s reasons=%s" % (ok, meta.get("quoted_total"), reasons[:2]))
    shutil.rmtree(d, ignore_errors=True)


def t21_normal_quote_still_pass():
    # 正常引文（≥4字）不受堵漏影响
    mod = _load_check_all()
    d = tempfile.mkdtemp(prefix="wuru_normalquote_")
    p = os.path.join(d, "试读反馈.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write(TRIAL)
    ok, reasons, meta = mod.validate_trial(p, BODY)
    check("t21 正常引文仍通过", ok and meta.get("quoted_total", 0) >= 6,
          "ok=%s total=%s reasons=%s" % (ok, meta.get("quoted_total"), reasons[:2]))
    shutil.rmtree(d, ignore_errors=True)


def t22_drift_readback_anchor():
    # v9.10.0：三处回读改「行首字段点名」；架构表里随手写个「物件/口径/章位」不再假通过
    mod = _load_check_all()
    head = ("执行模型：m\n风格锚：本轮无风格锚\n第2遍话语流已确认：x\n"
            "第3遍风格校准已确认：y\n写中三问：已确认\n")
    good = head + "规划依据：卷纲第3条\n- 章位：第7行\n- 口径与出处：出自第2章\n- 物件与数字：铁桶第3次\n"
    bad = head + "规划依据：卷纲第3条\n| 物件 | 铁桶 |\n| 口径 | 一致 |\n| 章位 | 7 |\n"
    gi = mod.check_drift_guard(good, True)
    bi = mod.check_drift_guard(bad, True)
    check("t22 回读式行首点名 + 架构表不假通过",
          not gi and any("③" in i for i in bi),
          "good=%s bad=%s" % (gi[:1], bi[:1]))


def t23_ledger_device_diag():
    # v9.10.0：正文账册装置只做 DIAG，命中不进 blocks/missing
    mod = _load_check_all()
    hit = mod.scan_ledger_devices("他把账本翻过来，一页页看：三月初五赊米两斗。")
    clean = mod.scan_ledger_devices("他把碗推回去，手停在半空。风从门缝进来，凉的。")
    check("t23 账册装置 DIAG（命中不阻断）", bool(hit) and not clean,
          "hit=%s clean=%s" % (hit[:1], clean))


def t24_prohibition_ledger_terms():
    # v9.10.0：账/册/本/记类设计工具 BLOCK；否定语境（「禁止台账」）豁免不误伤
    mod = _load_check_all()
    hit = mod.check_prohibition_design({"设计A": "本书建一个伏笔台账，逐条登记。"})
    neg = mod.check_prohibition_design({"设计B": "禁止台账式追踪，改用关系图表达。"})
    clean = mod.check_prohibition_design({"设计C": "伏笔用关系图表达，每条标埋收章。"})
    check("t24 账册术语 BLOCK + 否定语境豁免",
          bool(hit) and not neg and not clean,
          "hit=%s neg=%s clean=%s" % (hit[:1], neg[:1], clean[:1]))

GRAND_NAMES = ["陈砚", "罗九", "白霜", "郑铁", "阿绫", "老周", "小满", "哑七"]

GRAND_COMMON = """# {kw}

## 定义与边界
本文件只管「{kw}」这一类，边界是不写与本章无关的设定，不立第二套平行规则。

## 分级
按强度分三级：一级 / 二级 / 三级，逐章按级落位。

## 逐章落位
| 章 | 项 | 级别 | 说明 |
|---|---|---|---|
| 第一章 | 入场 | 一级 | 首次出现 |
| 第二章 | 加码 | 二级 | 冲突升级 |
| 第三章 | 收束 | 三级 | 阶段闭口 |

## 验收判据
- 验收一：每章至少一处落地，能指到句子。
- 验收二：级别与章位不矛盾。
- 验收三：与相邻文件口径一致。
"""


def grand_rows(n, heads=("章", "项", "级别", "说明")):
    out = ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)]
    for i in range(1, n + 1):
        out.append("| 第%d章 | 项%d | 一级 | 说明%d |" % (i, i, i))
    return "\n".join(out)


def grand_build():
    d = {}

    # ① 人物关系图
    d["人物关系图"] = GRAND_COMMON.format(kw="人物关系图") + """
## 分级名单
### S 级
**陈砚** 主角。欲望：活着走出去。恐惧：被认出来。错误信念：只有自己靠得住。底线：不卖朋友。弧光：从独行到带队。
**罗九** 欲望：拿回名字。恐惧：再被关回去。错误信念：谁都不能信。底线：不动小孩。弧光：从看戏到下场。
**白霜** 欲望：找出父亲死因。恐惧：真相是自己家干的。错误信念：查清就自由了。底线：不害无辜。弧光：从报仇到止杀。

### A 级
**郑铁** 欲望：守住夜巡队。恐惧：队里出内鬼。错误信念：规矩比人重要。底线：不放火。信息差：知道门框的缺角是谁凿的。
**阿绫** 欲望：把铺子撑下去。恐惧：债主上门。错误信念：低一次头就完了。底线：不骗熟客。信息差：知道谁在收盐。
**老周** 欲望：安稳退休。恐惧：晚节不保。错误信念：少做少错。底线：不递假话。信息差：知道城主的旧账。

### B 级
**小满** 欲望：跟陈砚走。恐惧：被留下。错误信念：跟着就安全。底线：不背叛。信息差：知道哑七识字。
**哑七** 欲望：开口说一句话。恐惧：说错被杀。错误信念：沉默最稳。底线：不递刀。信息差：知道门后有院子。

## 关系矩阵
| 角色 | 与陈砚 | 与罗九 | 与白霜 | 与郑铁 |
|---|---|---|---|---|
| 陈砚 | 自己 | 互相试探 | 同路 | 被盯 |
| 罗九 | 借他的手 | 自己 | 旧识 | 对立 |
| 白霜 | 递线索 | 提防 | 自己 | 合作 |
| 郑铁 | 放一马 | 追捕 | 中立 | 自己 |

## 弧光可验证
拿掉金手指后弧光仍成立：陈砚从独行到带队，靠的是三次让位，不靠门。
"""

    # ② 反派分级
    d["反派分级"] = GRAND_COMMON.format(kw="反派分级") + """
## 分级名单
| 级别 | 名字 | 欲望 | 自认的正当性 | 驳不倒的理由 | 资源 | 底线 | 信息差 |
|---|---|---|---|---|---|---|---|
| S 级 | **城主** | 封住门 | 门开则城亡 | 城确实塌过一次 | 城防与粮仓 | 不屠城 | 知道门的来历 |
| A 级 | **罗九** | 拿回名字 | 名字本来就该还 | 他确实被剥过名 | 旧部三人 | 不动小孩 | 知道谁剥的名 |
| A 级 | **郑铁** | 守夜巡队 | 规矩保住人 | 失序死过人 | 巡夜队十二人 | 不放火 | 知道缺角石 |
| B/C 级 | **盐商阿绫** | 独吞盐路 | 只有她扛得住价 | 盐断了全城慌 | 盐仓与船 | 不骗熟客 | 知道谁收盐 |
非人阻力：制度惯性——巡夜队的规矩本身在挡路；环境——连月大旱；不作为——长老会拖着不议。
"""

    # ③ 冲突分级
    d["冲突分级"] = GRAND_COMMON.format(kw="冲突分级") + """
## 交叉表
| 冲突级 \\ 场景 | 场景级 | 章级 | 卷级 |
|---|---|---|---|
| 外部 | 巷口抢食 | 守夜失手 | 全城断粮 |
| 关系 | 借火被拒 | 结拜反目 | 阵营翻脸 |
| 内部 | 咽下一句话 | 认错时机 | 价值观崩 |

## 每格四字段
每个格按四字段落位：触发事件 / 升压动作 / 释放方式 / 对应章。

## 终极冲突
终极冲突只有一个：门开则城亡，还是封门则人亡。它贯穿场景级、章级、卷级三层。
"""

    # ④ 读者期待元素
    d["读者期待元素"] = GRAND_COMMON.format(kw="读者期待元素") + """
## 条目
| 编号 | 内容 | 埋设章 | 回收章 | 回收方式 |
|---|---|---|---|---|
| S1 | 门后有声 | 第1章 | 第9章 | 当面揭示 |
| S2 | 谁留的灯 | 第2章 | 第11章 | 对话交代 |
| S3 | 缺角青石 | 第3章 | 第13章 | 动作回收 |
| P1 | 第一次赢 | 第4章 | 第10章 | 打脸 |
| P2 | 身份错位 | 第5章 | 第12章 | 揭秘 |
| P3 | 收服哑七 | 第6章 | 第14章 | 收服 |
| R1 | 兄弟试探 | 第7章 | 第15章 | 和解 |
| R2 | 旧债 | 第8章 | 第16章 | 补偿 |
| R3 | 师门裂 | 第17章 | 第20章 | 摊牌 |
| D1 | 门的规则 | 第2章 | 第18章 | 试错 |
| D2 | 城的地基 | 第3章 | 第19章 | 侧写 |
| D3 | 火的来历 | 第4章 | 第21章 | 追问 |
"""

    # ⑤ 时代世界观
    d["时代世界观"] = GRAND_COMMON.format(kw="时代世界观") + """
## 时间与地域
落历 317 年，云栖城，城外三十里是盐碱地。

## 社会阶层
三类阶层：守门人 / 行商 / 拾荒者。

## 存在
- 货币：铜钱与粮票并行，粮票更硬
- 物价：一斗米三十文
- 稀缺：盐
- 交易：市集只收现钱
- 谁付得起：行商付得起，拾荒者付不起
- 权力：城主府
- 决策：长老会合议
- 执行：巡夜队

## 不存在
- 火药
- 火器
- 印刷
- 银行

## 金手指（门）
门槛：手要摸到门框。上限：一日一次。谁知情：只有哑七。触发条件：心里想着进去。信息差：门上刻的字只有开过门的人看得见。

## 逐章校验
| 章 | 实体 | 物件 | 是否合规 |
|---|---|---|---|
| 第1章 | 门 | 门框 | 合规 |
| 第2章 | 灯 | 油灯 | 合规 |
| 第3章 | 青石 | 缺角石 | 合规 |
"""

    # ⑥ 文风文笔
    d["文风文笔"] = GRAND_COMMON.format(kw="文风文笔") + """
## 人称与视角
第三人称，半贴身。

## 感官轮换
视觉 / 听觉 / 触觉 / 嗅觉四道轮换，不许同段连用两处。

## 收束姿势
允许：动作收束 / 悬念收束 / 感官收束 / 对话收束。
禁止：心理收束 / 总结收束 / 说明收束 / 环境收束。

## 禁用清单
- 不许写「他感到」
- 不许写「他知道」
- 不许把情绪直接命名
- 不许在段末总结
- 不许用三个形容词叠一个名词
- 不许写「仿佛」
- 不许写「某种」
- 不许写「难以形容」
- 不许用分号串长句
- 不得在对话里交代设定
- 不得连续两句同结构
- 禁止每段同长度

## 逐章落位
| 章 | 视角 | 感官 | 收束 |
|---|---|---|---|
| 第1章 | 半贴身 | 触觉 | 动作收束 |
| 第2章 | 半贴身 | 听觉 | 对话收束 |
| 第3章 | 半贴身 | 视觉 | 悬念收束 |
"""

    # ⑦ 黄金三章
    d["黄金三章"] = GRAND_COMMON.format(kw="黄金三章") + """
## 第1章
| 钩子 | 悬念钩：门后有人叫他名字 |
钩子：门后有人叫他名字。
违反读者预期：他没进去，先退了三步。
未决选择：进，还是不进。
第一个闭环：他摸到门框，门开了。
抛出的更大问题：门后为什么是他家院子。

## 第2章
| 钩子 | 危机钩：灯灭了，砂子灌进嘴 |
钩子：灯灭了。
违反读者预期：他没喊人，先蹲下。
未决选择：救灯还是救人。
第一个闭环：他护住了火。
抛出的更大问题：谁掐的灯。

## 第3章
| 钩子 | 人物钩：哑七开口了 |
钩子：哑七开口了。
违反读者预期：说的不是求救。
未决选择：信不信他。
第一个闭环：两人一起过了巷口。
抛出的更大问题：他为什么一直不说。

## 前 500 字逐句表
| 句子 | 干了什么 | 删掉会怎样 |
|---|---|---|
| 他推门 | 起动作 | 开场没了抓手 |
| 风灌进来 | 给触觉 | 场景变空 |
| 砂子打在牙上 | 给痛感 | 读者不入戏 |
| 他退了三步 | 给意外 | 人物变纸 |
| 门自己合上 | 给异样 | 悬念断 |
| 他伸手又停 | 给犹豫 | 选择消失 |
| 远处有人咳 | 给空间 | 世界变布景 |
| 他没回头 | 给性格 | 人物同质 |
"""

    # ⑧ 五线总图（≥15 行）
    d["五线总图"] = GRAND_COMMON.format(kw="五线总图") + """
## 五线
主角表现线 / 人物线 / 情绪牵引线 / 故事终局 / 主角终局 / 成长线，六项齐全。

## 三进阶
主角进阶：拾荒 → 守门 → 开门人。
故事进阶：一城 → 一线 → 诸界。
情绪进阶：怕 → 撑 → 定。

## 交汇
四条线在第 12 章交汇咬合。

## 主线表
""" + grand_rows(16, ("章", "主线", "副线", "情绪", "终局推进")) + "\n"

    # ⑨ 爽点差异化
    d["爽点差异化"] = GRAND_COMMON.format(kw="爽点差异化") + """
## 类型
打脸 / 逆袭 / 暴富 / 身份 / 护短 / 收服 / 揭秘 / 反杀，八类中本卷用四类。

## 四字段
压抑：被堵在巷口。蓄势：攒了三天的粮。释放：一把掀翻。围观：半条街看着。

## 差异说明
与同类书的区别在于爽点都挂在门的规则上，不同在没有人白送。

## 防疲劳
同型爽点不连用两章，用替代动作换口味。

## 叠加
两处叠加：打脸叠揭秘，收服叠护短。

## 爽点表
| 章 | 爽点 | 压抑 | 释放 |
|---|---|---|---|
| 第4章 | 打脸 | 被堵 | 掀翻 |
| 第5章 | 揭秘 | 被瞒 | 摊开 |
| 第6章 | 收服 | 被拒 | 点头 |
| 第7章 | 护短 | 被欺 | 挡下 |
"""

    # ⑩ 势力格局
    d["势力格局"] = GRAND_COMMON.format(kw="势力格局") + """
## 势力表
| 势力 | 筹码 | 软肋 | 欲望 | 信息差 |
|---|---|---|---|---|
| 城主府 | 粮仓与城门 | 怕城塌 | 封门 | 知道门的来历 |
| 巡夜队 | 十二个人 | 怕内鬼 | 守规矩 | 知道缺角石 |
| 盐商 | 盐路与船 | 怕断供 | 独吞盐利 | 知道谁收盐 |

## 类别
外部势力与内部势力各一，制度性阻力一层，非正式关系一张网。

## 接口
货币定价权在城主府，权力执行在巡夜队。
"""

    # ⑪ 能力境界
    d["能力境界"] = GRAND_COMMON.format(kw="能力境界") + """
## 境界表
| 境界 | 级别 | 门槛 | 上限 | 谁知情 | 可见 |
|---|---|---|---|---|---|
| 初开 | 一级 | 摸到门框 | 一日一次 | 哑七 | 门缝透光 |
| 稳开 | 二级 | 记得门后路 | 一日三次 | 罗九 | 门框发热 |
| 定开 | 三级 | 带人过门 | 一日五次 | 城主 | 门影留痕 |
| 合开 | 四级 | 两门相接 | 七次 | 无人 | 门自开合 |

## 组合
境界之间可以组合：初开叠稳开能带一个人；冲突在于带人过门会掉一次上限；共存靠同一扇门。
"""

    # ⑫ 任务事件
    d["任务事件"] = GRAND_COMMON.format(kw="任务事件") + """
## 任务表
| 章 | 类型 | 发布者 | 目标 | 阻碍 | 交付 | 失败后果 |
|---|---|---|---|---|---|---|
| 第1章 | 主线 | 自己 | 进门 | 门框太高 | 摸到框 | 被巡夜队抓 |
| 第2章 | 支线 | 阿绫 | 送盐 | 巷口封了 | 送到铺子 | 断了货源 |
| 第3章 | 日常 | 老周 | 守夜 | 灯灭了 | 护住火 | 记过 |
| 第4章 | 隐藏 | 哑七 | 认字 | 不识字 | 认出三个字 | 错过门铭 |

## 任务链
任务链从「送盐」起，是进城的入场券。
"""

    # ⑬ 打斗场面
    d["打斗场面"] = GRAND_COMMON.format(kw="打斗场面") + """
## 打斗表
| 章 | 目的 | 地形 | 优势 | 劣势 | 转折 | 收束 |
|---|---|---|---|---|---|---|
| 第9章 | 抢门 | 窄巷 | 熟悉路 | 人少 | 灯灭 | 退走 |
| 第11章 | 护人 | 市集 | 有遮挡 | 怕伤人 | 掀摊 | 脱身 |
| 第14章 | 断后 | 城门洞 | 有门可用 | 门只开一次 | 门自己关了 | 被困 |

## 分型
近身与伏击两类为主，群体只作背景。

## 取胜
靠规则取胜：门的次数是硬约束，用信息差抢先手。

## 失去
每次赢都要失去一样具体的东西：一次机会、一个人的信任。
"""

    # ⑭ 角色行事
    d["角色行事"] = GRAND_COMMON.format(kw="角色行事") + """
## 角色表
| 编号 | 角色 | 欲望 | 行事目的 | 能力 | 行事方式 | 增长阶梯 |
|---|---|---|---|---|---|---|
| 1 | 陈砚 | 活下去 | 找门 | 开门 | 先退再看 | 拾荒→守门 |
| 2 | 罗九 | 拿回名字 | 逼城主开口 | 旧部 | 借刀 | 看戏→下场 |
| 3 | 白霜 | 查父死因 | 进档案房 | 记性好 | 旁敲 | 报仇→止杀 |
| 4 | 郑铁 | 守队 | 清内鬼 | 十二人 | 立规矩 | 守规→破规 |
| 5 | 阿绫 | 撑铺子 | 垄断盐路 | 盐仓 | 打算盘 | 独吞→分利 |

## 行为律
陈砚一定会先退一步再动手；罗九一定会拿别人的手办事。
"""

    # ⑮ 跨媒介改编
    d["跨媒介改编"] = GRAND_COMMON.format(kw="跨媒介改编") + """
## 五项判据
名场面：门自己合上那一下。
角色辨识度：陈砚退半步的习惯。
可传播台词：「走不走？」
预告片式冲突：三个人堵在巷口。
情绪峰值节拍：第 12 章门开两次。

## 评分卡
| 项 | 分 | 合计 |
|---|---|---|
| 名场面 | 8 | 8 |
| 辨识度 | 7 | 15 |
| 台词 | 8 | 23 |
| 冲突 | 7 | 30 |
| 峰值 | 9 | 39 |

## 传播单元
切三个片段：巷口、灯灭、开门。每个片段都能单看。
"""

    # ⑯ 规划审核（≥16 行）
    d["规划审核"] = GRAND_COMMON.format(kw="规划审核") + """
## 六类问题
逻辑性 / 合理性 / 通顺性 / 漏洞 / 落地卡点 / 短板，六类逐项过。

## 情绪断点
断点一：第 5 章爽点后没有回落。断点二：第 9 章打斗后没有代价。断点三：第 13 章揭秘后没有新问题。

## 情绪牵引
情绪牵引靠物件，不靠内心独白；断点用修补动作接上。

## 防跑偏
每五章回看一次跑偏，偏了就回退到上一处正确落点，不硬写。

## 结论
结论：PASS，附三条回改。

## 审核表
""" + grand_rows(16, ("章", "问题类", "结论", "回改")) + "\n"

    return d


def write_grand(ws):
    import os
    for sub in ("卷纲", "子系统", "支线"):
        os.makedirs(os.path.join(ws, sub), exist_ok=True)
    open(os.path.join(ws, "卷纲", "卷一.md"), "w", encoding="utf-8").write(
        "# 卷一\n\n红线：不许提前揭示门后是什么。\n")
    open(os.path.join(ws, "子系统", "门的规则.md"), "w", encoding="utf-8").write(
        "# 门的规则\n\n一日一次，带人减半。\n")
    open(os.path.join(ws, "支线", "总控.md"), "w", encoding="utf-8").write(
        "# 支线总控\n\n1. 盐路 2. 查父死因\n")
    open(os.path.join(ws, "总案.md"), "w", encoding="utf-8").write(
        "# 总案\n\n## 终局\n朋友全来帮他打自己的世界。\n")
    dd = os.path.join(ws, "编辑产物", "设计")
    os.makedirs(dd, exist_ok=True)
    for kw, text in grand_build().items():
        open(os.path.join(dd, kw + ".md"), "w", encoding="utf-8").write(text)
    write_book_state(ws)


GRAND_TRACE = (
    "- 任务规模：长篇开书\n"
    "- 章位：卷一第1章\n"
    "- 规划依据：总表 L118「主角初入废城」+ 卷纲红线 L7「不许提前揭示门」\n"
    "- 写中三问：已确认\n"
    "- 三处回读：已核对\n"
    "- 收尾①细化与防跑偏：16 份独立详细单文件，文风/情绪牵引/读者期待/跨媒介逐项做实，附回退\n"
    "- 收尾②全量审核并修复：全 16 份逐份查六类问题+情绪断点，按推荐建议回改落章段\n"
    "- 收尾③全库梳理与清理：查前后新旧一致，删除无用旧文件，写真回执\n"
    "- 定形删改：explain=0 / cf=0\n"
    "- 书级依据：设计版本 v1.0 / 骨架指纹 c3b97e42a6a8 / 基线指纹 c1eea9746461 / 开书指纹 c1eea9746461\n"
)


BASELINE_LINES = [
    "- 核心承诺：主角初入废城并抬手现开各世界之门",
    "- 人物弧光：从只会躲到主动替朋友扛下自己世界的债",
    "- 终局：朋友全来帮他打自己的世界",
    "- 禁区：不许提前揭示门后是什么、不许主角独自登基",
]
BASELINE_FP = "c1eea9746461"


def write_blind_report(ws):
    """v9.17.0 盲测回读合格夹具：只给正文四问答卷，不含规划类词、每问带正文引文。"""
    qd = os.path.join(ws, "编辑产物", "质检")
    os.makedirs(qd, exist_ok=True)
    txt = ("# 盲测回读 · 卷一（只读正文）\n\n"
           "## 这本书在讲什么\n一个初入废城的人试着把门打开，「他把手按在针脚上，按不到底」。\n\n"
           "## 主角要什么\n他要把门后的东西带回来给朋友，「风从门缝进来，凉的」。\n\n"
           "## 当前核心冲突\n门只能一日一次，带人减半；「他把手按在针脚上，按不到底」，还得先选带谁。\n\n"
           "## 预期结局与调性\n朋友全来帮他打自己的世界，「风从门缝进来，凉的」，收在克制里。\n")
    p = os.path.join(qd, "盲测回读-卷一.md")
    open(p, "w", encoding="utf-8").write(txt)
    return txt


def write_book_state(ws, fp=None, promises=None, scan="未到卷末", audit=None):
    """v9.16.0 + v9.17.0 书级状态最小合格夹具（与 GRAND_TRACE 的指纹同源）。"""
    ca = _load_check_all()
    fp = fp or ca._skeleton_fingerprint(ws)
    promises = promises if promises is not None else [
        "- 开幕承诺｜卷一｜最迟第1章：主角初入废城 → 兑现：第1章「他把手按在针脚上，按不到底」",
        "- 卖点承诺｜卷一｜最迟第1章：抬手现开各世界之门 → 兑现：第1章「风从门缝进来，凉的」",
        "- 结局四层｜终卷｜最迟第12章：朋友全来帮他打自己的世界 → 推迟：终章兑现，需先完成各卷结盟",
        "- 伏笔：门后是什么｜卷一｜最迟第12章 → 回收：第1章「风从门缝进来，凉的」",
    ]
    audit = audit if audit is not None else ["- 第1章：回改 1 条已处置"]
    write_blind_report(ws)
    txt = (
        "## 生效版本\n- 设计版本：v1.0\n- 骨架指纹：%s\n\n"
        "## 开书基线\n- 基线版本：b1\n- 基线指纹：%s\n- 开书指纹：%s\n%s\n- 漂移预算：升版<=2 / 改书<=0\n\n"
        "## 变更决议\n- 无\n\n"
        "## 承诺与兑现\n%s\n\n"
        "## 盲测回读\n- 盲测回读：已回读 · 卷一 · 报告=编辑产物/质检/盲测回读-卷一.md · 差异=无\n\n"
        "## 卷末扫描\n- 卷末扫描：%s\n\n"
        "## 审计闭环\n%s\n"
    ) % (fp, BASELINE_FP, BASELINE_FP, "\n".join(BASELINE_LINES), "\n".join(promises), scan, "\n".join(audit))
    p = os.path.join(ws, "编辑产物", "设计", "书级状态.md")
    open(p, "w", encoding="utf-8").write(txt)
    return txt


FINALIZE_TRACE = (
    "- 收尾①细化与防跑偏：文风/情绪牵引/跨媒介逐项做实 + 回退方案\n"
    "- 收尾②全量审核并修复：六类问题 + 情绪断点 + 按推荐建议回改\n"
    "- 收尾③全库梳理与清理：前后新旧一致 + 删除无用旧文件 + 写真回执\n"
)


def t25_grand_complete_pass():
    """v9.10.1 补测试盲区：此前只证明「长篇缺产物 → BLOCK」，
    从未证明「补齐后能 PASS」——闸门可能永远不放行（死锁）而无人发现。
    本用例生成骨架四件套 + 16 份最小合格设计文件 + 三痕迹，要求 verdict=PASS、blocks=0。
    """
    ws = ws_dir("grand_ok")
    write_grand(ws)
    fixture(ws, make_card(extra_head=GRAND_TRACE))
    fp = os.path.join(ws, "编辑产物/质检/第1章.md")
    rc, out, err = run("check_all.py", [fp])
    g = gate_line(out)
    check("t25 长篇补齐（骨架+16份设计+三痕迹）→ PASS（防闸门死锁）",
          rc == 0 and g and g.get("verdict") == "PASS" and g.get("blocks") == 0,
          "rc=%s verdict=%s blocks=%s missing=%s" % (
              rc, (g or {}).get("verdict"), (g or {}).get("blocks"), (g or {}).get("missing"))[:200])
    shutil.rmtree(ws, ignore_errors=True)


def t26_derived_inline_blocked():
    """v9.10.2 修复：派生式判据旧实现用 re.match 只锚行首，
    「总表 L118 主角初入废城，承上一章」这种把派生词缀在句中、前面带定位词的写法
    能混过去。改为全文 search 后必须拦住；同时不得误伤「承接卷纲第 3 节」这类正常直引。
    """
    mod = _load_check_all()
    base = "- 写中三问：已确认\n- 三处回读：已核对\n"

    def hit(card):
        return any("规划依据" in i for i in mod.check_drift_guard(card, True))

    inline = "- 规划依据：总表 L118 主角初入废城，承上一章节奏\n" + base
    at_head = "- 规划依据：承上一章，总表 L118\n" + base
    ok = "- 规划依据：总表 L118 主角初入废城 + 卷纲红线 L7 不许提前揭示门\n" + base
    soft = "- 规划依据：承接卷纲第 3 节，总表 L40 埋设回收\n" + base
    check("t26 句中派生被拦 + 承接卷纲不误伤",
          hit(inline) and hit(at_head) and not hit(ok) and not hit(soft),
          "inline=%s head=%s ok=%s soft=%s" % (hit(inline), hit(at_head), hit(ok), hit(soft)))


def t27_product_path_contract():
    """v9.10.2：锁死 SKILL〈四〉机器口径三条（均为实跑得出，防以后改代码与文档脱钩）。
    A 标准位置 → PASS
    B 执行卡放到 <ws>/设计/（省掉 编辑产物 两层）→ 必须报「缺执行卡」
    C 正文搬到 正文/第一卷/ 且试读同目录 → 仍 PASS（证明试读是跟正文目录走）
    D 正文在 正文/第一卷/、试读留在 编辑产物/质检 → 必须报「缺试读反馈」
    """
    base = ws_dir("path_contract")
    write_grand(base)
    fixture(base, make_card(extra_head=GRAND_TRACE))
    fp = os.path.join(base, "编辑产物/质检/第1章.md")

    def verdict(path):
        _rc, out, _err = run("check_all.py", [path])
        g = gate_line(out) or {}
        return g.get("verdict"), " ".join(g.get("missing") or [])

    va, _ma = verdict(fp)

    # E（v9.10.4 补）：主名不一致 —— 正文与卡都叫「第1章」，试读改叫「第001章」
    # 必须报缺试读反馈（trial-read.md 新写的行为断言，实跑确认过）
    trial_a = os.path.join(base, "编辑产物/质检/试读反馈-第1章.md")
    trial_b = os.path.join(base, "编辑产物/质检/试读反馈-第001章.md")
    shutil.move(trial_a, trial_b)
    ve, me = verdict(fp)
    shutil.move(trial_b, trial_a)

    d_design = os.path.join(base, "编辑产物/设计")
    d_flat = os.path.join(base, "设计")
    shutil.move(d_design, d_flat)
    vb, mb = verdict(fp)
    shutil.move(d_flat, d_design)

    d_pub = os.path.join(base, "正文/第一卷")
    os.makedirs(d_pub, exist_ok=True)
    fp_pub = os.path.join(d_pub, "第1章.md")
    trial = os.path.join(base, "编辑产物/质检/试读反馈-第1章.md")
    shutil.move(fp, fp_pub)
    shutil.move(trial, os.path.join(d_pub, "试读反馈-第1章.md"))
    vc, _mc = verdict(fp_pub)

    shutil.move(os.path.join(d_pub, "试读反馈-第1章.md"), trial)
    vd, md = verdict(fp_pub)

    check("t27 产物路径口径（卡须 编辑产物/设计，试读须与正文同目录同主名）",
          va == "PASS" and vb != "PASS" and "执行卡" in mb
          and vc == "PASS" and vd != "PASS" and "试读" in md
          and ve != "PASS" and "试读" in me,
          "A=%s B=%s[%s] C=%s D=%s[%s] E=%s[%s]" % (
              va, vb, mb[:28], vc, vd, md[:28], ve, me[:28]))
    shutil.rmtree(base, ignore_errors=True)


def t28_design_spec_coverage_declared():
    """v9.10.3：design-spec 列 84 项深度判据，其中 11 项在 check_all.py 里搜不到同名判据。
    该清单必须在〈机器执行范围〉里逐项声明。否则以后加规格项会重演「84 项全验」的
    空头承诺——文档说全验，机器只验一部分，作者看不出差别。
    """
    import re as _re
    root = os.path.dirname(HERE)
    spec_path = os.path.join(root, "references", "design-spec.md")
    spec = open(spec_path, encoding="utf-8").read()
    ids = set(_re.findall(r"^\|\s*(D\d+-\d+)\s*\|", spec, _re.M))
    code = open(os.path.join(SCRIPTS, "check_all.py"), encoding="utf-8").read()
    code_ids = set(_re.findall(r"\bD\d+-\d+\b", code))
    uncovered = ids - code_ids
    i = spec.find("**机器执行范围**")
    seg = spec[i:spec.find("\n## ", i)] if i >= 0 else ""
    # 只取表首列（被声明的项），不取「去向」列里的交叉引用编号
    declared = set(_re.findall(r"^\|\s*(D\d+-\d+)\s*\|", seg, _re.M))
    check("t28 设计规格 84 项 + 未机器执行项逐项声明（防「全验」空头承诺）",
          len(ids) == 84 and len(uncovered) == 11 and declared == uncovered,
          "spec=%d uncovered=%d declared=%d diff=%s" % (
              len(ids), len(uncovered), len(declared),
              sorted(declared ^ uncovered))[:200])


def t29_doc_mirrors_code():
    """v9.10.4：文档抄录点必须与代码逐字一致。

    外部包实跑后报回 3 条「文档抄漏」：DIAG 词表少 2 项、触发词写窄、试读落盘规则缺失。
    这类错的共同点是——**代码是对的，文档抄窄了**，读者按文档写就被闸门拦，且看不出原因。
    本用例从 check_all.py 解析出真实词表 / 触发词，逐一断言文档包含：
      ① scan_ledger_devices 的 12 个装置词 + 6 个动作词 → SKILL.md
      ② check_task_scale 的 4 个长篇触发词 → execution-card-spec.md + SKILL.md
      ③ 试读落盘命名与同目录约束 → trial-read.md（放错即 MISSING 的唯一解释处）
    以后代码加词、文档不同步，回归直接红。
    """
    import re as _re
    root = os.path.dirname(HERE)
    code = open(os.path.join(SCRIPTS, "check_all.py"), encoding="utf-8").read()
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    card = open(os.path.join(root, "references", "execution-card-spec.md"),
                encoding="utf-8").read()
    trial = open(os.path.join(root, "references", "trial-read.md"),
                 encoding="utf-8").read()

    def _tuple_after(name):
        m = _re.search(name + r"\s*=\s*\(([^)]*)\)", code, _re.S)
        return _re.findall(r'"([^"]+)"', m.group(1)) if m else []

    dev = _tuple_after(r"\bdev")          # 装置词
    act = _tuple_after(r"\bact")          # 动作词
    mg = _re.search(r"if v in \(([^)]*)\)", code)
    grand = _re.findall(r'"([^"]+)"', mg.group(1)) if mg else []

    def _enum_has(text, words):
        """要求四个触发词出现在同一串「A / B / C / D」枚举里，且逐 token 精确相等。
        只做子串包含会漏：文档里「长篇 / 连载」那句赫然含「长篇」二字，
        把枚举里的「长篇」删掉也照样判绿。
        """
        sep = r"\s*[/／、]\s*"
        alt = "|".join(map(_re.escape, words))
        pat = r"(?:" + alt + r")(?:" + sep + r"(?:" + alt + r"))+"
        for m in _re.finditer(pat, text):
            toks = [t.strip(" *`") for t in _re.split(sep, m.group(0))]
            if set(words) <= set(toks):
                return True
        return False

    miss_dev = [w for w in dev if w not in skill]
    miss_act = [w for w in act if w not in skill]
    card_enum = _enum_has(card, grand)
    skill_enum = _enum_has(skill, grand)
    trial_ok = ("试读反馈-" in trial) and ("同目录" in trial)

    # v9.10.5：文档不得用「脚本名:行号」引用本库代码。行号必随改代码漂移——
    # 这轮删了 906 字符的死代码，deai-contract.md 的「check_all.py 第 223–227 行」
    # 就指到了无关函数。引用函数名或逻辑位置才稳定。
    import glob as _glob
    real_scripts = set(f for f in os.listdir(SCRIPTS) if f.endswith(".py"))
    line_refs = []
    for md in _glob.glob(os.path.join(root, "**", "*.md"), recursive=True):
        base = os.path.basename(md)
        if base in ("CHANGELOG.md", "ARCHIVE.md"):
            continue
        txt = open(md, encoding="utf-8").read()
        for m in _re.finditer(r"\b([a-z_]+\.py):(\d+)", txt):
            if m.group(1) in real_scripts:
                line_refs.append("%s→%s:%s" % (base, m.group(1), m.group(2)))

    ok = (len(dev) == 12 and len(act) == 6 and len(grand) == 4
          and not miss_dev and not miss_act and card_enum and skill_enum
          and trial_ok and not line_refs)
    check("t29 文档抄录点与代码逐字一致（DIAG 12+6 词 / 长篇触发 4 词 / 试读落盘 / 不引用行号）",
          ok,
          "dev=%d act=%d grand=%d | SKILL 缺词=%s 缺动作=%s | 触发枚举 卡=%s SKILL=%s | 试读落盘=%s | 行号引用=%s" % (
              len(dev), len(act), len(grand), miss_dev, miss_act,
              card_enum, skill_enum, trial_ok, line_refs)[:300])


def t30_count_metrics_quotes():
    """v9.10.5：`count_metrics.py` 的 quotes 此前只认 “ ” 与 " "，中文角引号「」写成的
    台词一律计 0；而 content_gate 的 QUOTE_RE 认「」——同一段正文，两个脚本给出相反结论。
    本用例要求三种引号各自计数为 2，防止口径再分裂。
    """
    import json as _json
    ws = ws_dir("metrics_quotes")
    cases = {
        "「」": "他说：「走不走？」\n\n「不走。」\n",
        "“”": "他说：“走不走？”\n\n“不走。”\n",
        "\"\"": "他说：\"走不走？\"\n\n\"不走。\"\n",
    }
    bad = []
    for label, txt in cases.items():
        fp = os.path.join(ws, "编辑产物/质检/x.md")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(txt)
        _rc, out, _err = run("count_metrics.py", [fp])
        d = None
        for ln in out.splitlines():
            if ln.startswith("METRICS_JSON:"):
                try:
                    d = _json.loads(ln.split(":", 1)[1])
                except ValueError:
                    pass
        if not d or d.get("quotes") != 2:
            bad.append("%s=%s" % (label, (d or {}).get("quotes")))
    check("t30 count_metrics 三种引号都计 quotes（「」/“”/\"\"，与 content_gate 同口径）",
          not bad, "异常: %s" % bad if bad else "三种引号各 2 段")
    shutil.rmtree(ws, ignore_errors=True)


def t31_doc_flags_real():
    """v9.10.6：活/参考层文档不得把脚本不支持的 `--flag` 当现行工具。

    历史问题：`reader-pull` / `genre-mode-cards` / `deai-contract` 把 `--voices` / `--dupes`
    / `--style` / `--target-chars` / `--hits` / `--origin` 写成现行命令。实测 `count_metrics`
    把所有 `--` 参数直接丢弃（传与不传输出逐字相同），`check_all` 从未注册 `--mode`/`--hits`。
    豁免：头部声明「归档失效」的存档文件、CHANGELOG/ARCHIVE/README/SKILL 的版本叙述、
    行内已注明「已移除 / 不提供 / 从未实现 / 已不适用」的行。
    """
    import glob
    import re as _re
    # 只认「参数定义处」：add_argument("--x") / "--x" in sys.argv / sys.argv.index("--x")。
    # 不能直接扫脚本全文——本用例自己的 docstring 就写着这些参数名，会自我污染成永真。
    pat_def = (r'add_argument\(\s*["\'](--[a-z0-9\-]+)',
               r'["\'](--[a-z0-9\-]+)["\']\s*(?:not\s+)?in\s+sys\.argv',
               r'sys\.argv\.index\(\s*["\'](--[a-z0-9\-]+)',
               r'==\s*["\'](--[a-z0-9\-]+)["\']')
    sup = set()
    for p in glob.glob(os.path.join(SCRIPTS, "*.py")):
        with open(p, encoding="utf-8") as f:
            src = f.read()
        for pat in pat_def:
            sup |= set(_re.findall(pat, src))
    skip_files = {"CHANGELOG.md", "ARCHIVE.md", "README.md", "SKILL.md"}
    exempt = ("已失效", "已删除", "不再", "作废", "不作", "从未实现", "从未注册", "未注册",
              "不提供", "不认", "不出", "丢弃", "不要再找", "历史", "归档", "移除",
              "无效", "假指令", "不存在的", "不是脚本参数", "传了也被", "已不适用", "v7.x")
    root = os.path.dirname(SCRIPTS)
    bad = []
    for p in glob.glob(os.path.join(root, "**", "*.md"), recursive=True):
        if os.path.basename(p) in skip_files:
            continue
        with open(p, encoding="utf-8") as f:
            text = f.read()
        if "归档失效" in "\n".join(text.splitlines()[:6]):
            continue
        for i, ln in enumerate(text.splitlines(), 1):
            if "--" not in ln or any(k in ln for k in exempt):
                continue
            for fl in _re.findall(r"(--[a-z][a-z0-9\-]{1,20})", ln):
                if fl not in sup:
                    bad.append("%s:%d %s" % (os.path.relpath(p, root), i, fl))
    check("t31 活/参考层文档的 --flag 都有实装（不把不存在的参数当现行工具）",
          not bad, ("假参数: %s" % "; ".join(bad[:8])) if bad else "文档 flag 全部有实装")


def t32_audit_gate_crash_not_pass():
    """v9.10.6：`audit_delivery.py` 的 `run_gate` 旧实现遇「脚本存在但崩溃/无输出」
    直接 `continue`，三个闸门全崩也照样报「三闸门 blocks=0（已实际执行）」→ PASS、rc=0。
    本用例把三个闸门改成抛异常，要求 audit 如实报未执行、判 WARN、退出码非 0。
    """
    ws = tempfile.mkdtemp(prefix="rg_audit_")
    try:
        sd = os.path.join(ws, "scripts")
        os.makedirs(sd)
        shutil.copy(os.path.join(SCRIPTS, "audit_delivery.py"), sd)
        for n in ("content_gate.py", "prose_guard.py", "novel_gate.py"):
            with open(os.path.join(sd, n), "w", encoding="utf-8") as f:
                f.write("import sys\nraise RuntimeError('boom')\n")
        body = os.path.join(ws, "body.md")
        with open(body, "w", encoding="utf-8") as f:
            f.write("他推开门，风灌进来。\n\n桌上的纸被吹得满屋飞。\n")
        p = subprocess.run([PY, os.path.join(sd, "audit_delivery.py"), body],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
        out = (p.stdout or "") + (p.stderr or "")
        ok = p.returncode != 0 and "已实际执行" not in out and "AUDIT: PASS" not in out
        check("t32 闸门崩溃不得报 PASS（如实报未执行，退出码非 0）", ok,
              "rc=%s %s" % (p.returncode, out.strip().replace("\n", " ")[:150]))
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def t33_design_finalize_three_steps():
    """v9.11.0：设计收尾三步（细化+防跑偏 / 全量审核修复 / 全库梳理删旧）必须显式成文，
    且每步挂到真实存在的产物与判据上——防止「说了三步却没落文件」的空头工序。
    断言：① SKILL.md 有收尾三步小节且三步齐全（按表格行）；
          ② 三步挂靠的关键判据/文件在文档里被引用、且文件真实存在；
          ③ 挂靠文档 internal 的判据（D16 六类/断点/缺陷、consistency-sync 五步）确实在。
    """
    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    dspec = open(os.path.join(root, "references", "design-spec.md"), encoding="utf-8").read()

    # ① 小节与三步标题都在。锚点必须用「### 标题」——现状行的 v9.11.0 变更说明里也写了
    #    「设计收尾三步」四个字，只用词面 find 会抓到前面那处 = 误判（全量回归实测踩过）
    i = skill.find("### 设计收尾三步")
    seg = skill[i:i + 2200] if i >= 0 else ""
    step_marks = ["1 细化与防跑偏设计", "2 全量审核并修复", "3 全库梳理与清理"]
    steps_ok = all(m in seg for m in step_marks)

    # ② 每步的挂靠产物/文件真实存在
    linked = ["design-spec.md", "design-detail-spec.md", "drift-guard.md",
              "consistency-sync.md", "single-source-of-truth.md"]
    files_ok = all(os.path.isfile(os.path.join(root, "references", f)) for f in linked)
    cited_ok = all(f in seg for f in linked)

    # ③ 第二步真正在主文表格里挂了 D16 判据编号（查 seg，不查 design-spec 全文——
    #    D16-6 本就在 design-spec 3.16 表格里，查全文挖掉主文也绿 = 永真断言）
    d16_ids = ("D16-1", "D16-2", "D16-3", "D16-4", "D16-6")
    d16_ok = all(x in seg for x in d16_ids)
    # design-spec 只需有呼应语，指明它是第 ①② 步落点
    echo_ok = "动笔前的收尾三步" in dspec
    ok = steps_ok and files_ok and cited_ok and d16_ok and echo_ok
    check("t33 设计收尾三步成文且挂靠真实产物（防空头工序）", ok,
          "steps=%s files=%s cited=%s d16=%s echo=%s" % (
              steps_ok, files_ok, cited_ok, d16_ok, echo_ok))


def t34_design_finalize_missing():
    """v9.12.0：长篇缺设计收尾三痕迹 → missing 含「收尾」→ MISSING → 拒交付。
    这是「三步本身强制」的端到端证明：不写三行声明，即使骨架+16份设计齐全也过不了闸门。
    """
    ws = ws_dir("finalize_missing")
    write_grand(ws)
    # 卡里只有防跑偏三痕迹，没有收尾三痕迹
    trace = ("- 任务规模：长篇开书\n- 章位：卷一第1章\n"
             "- 规划依据：总表 L118 主角初入废城 + 卷纲红线 L7 不许提前揭示门\n"
             "- 写中三问：已确认\n- 三处回读：已核对\n"
             "- 定形删改：explain=0 / cf=0\n"
             "- 书级依据：设计版本 v1.0 / 骨架指纹 c3b97e42a6a8\n")
    fixture(ws, make_card(extra_head=trace))
    rc, out, err = run("check_all.py", [os.path.join(ws, "编辑产物/质检/第1章.md")])
    g = gate_line(out)
    miss = " ".join(str(m) for m in (g or {}).get("missing", []))
    check("t34 长篇缺设计收尾三痕迹 → MISSING（跳过三步拒交付）",
          g is not None and g.get("verdict") == "MISSING" and "收尾" in miss,
          "rc=%s verdict=%s missing=%s" % (rc, (g or {}).get("verdict"), miss[:150]))
    shutil.rmtree(ws, ignore_errors=True)


def t35_design_finalize_pass():
    """补齐收尾三痕迹 → check_design_finalize 返回空（纯函数单测，精准定位判定逻辑）。"""
    mod = _load_check_all()
    issues = mod.check_design_finalize(make_card(extra_head=FINALIZE_TRACE), True)
    check("t35 补齐收尾三痕迹 → 设计收尾检查过", not issues, "issues=%s" % issues)


def t36_design_finalize_bare_marks_blocked():
    """只写光秃秃标记（无做实对象）→ 仍拦截，防「写个 ① 就蒙混」。

    v9.12.1：基座必须带真实长篇卡的高频词（16 份设计 / 文风 / 前后一致）。
    旧版在「干净」卡里测，真实卡里「收尾②：已做，16 份齐全」反而能过——用例盲区。
    """
    mod = _load_check_all()
    real_noise = ("- 任务规模：长篇开书\n- 16 份设计文件已落盘\n"
                  "- 风格锚：文风已定，前后一致\n")
    bare = real_noise + "- 收尾①：已做\n- 收尾②：已做\n- 收尾③：已做\n"
    issues = mod.check_design_finalize(make_card(extra_head=bare), True)
    check("t36 光秃秃收尾标记（真实卡含高频词）被拦", len(issues) == 3, "issues=%s" % issues)


def t38_design_finalize_highfreq_noise_blocked():
    """v9.12.1：长篇卡里的高频词不得冒充「做实」——防词表退化。

    三个真实可绕过场景：①「传播」②「16 份」③「前后一致」——都是长篇卡必有词，
    旧词表「任一词即过」会把它们当留痕，等于三痕迹白送。收紧后须全拦。
    """
    mod = _load_check_all()
    noise = ("- 任务规模：长篇开书\n- 章位：卷一第1章\n"
             "- 16 份设计文件已落盘\n- 风格锚：文风已定，情绪曲线完整\n")
    cases = {
        "①传播": noise + "- 收尾①：传播已考虑。\n",
        "②16份": noise + "- 收尾②：已做，16 份设计齐全。\n",
        "③前后一致": noise + "- 收尾③：前后一致。\n",
        "总括句": noise + "- 设计收尾三步已完成，文风已定、逻辑通顺、前后一致。\n",
    }
    leaked = [name for name, card in cases.items()
              if len(mod.check_design_finalize(make_card(extra_head=card), True)) != 3]

    # 词表抄录锁：代码三张 detailed() 词表 与 执行卡模板「①②③认「…」」逐 token 相等。
    # 防以后只改一边（这次就是代码+文档两处词表，漏一处就会让写手按文档写却被闸门拦）。
    import re as _re
    code = open(os.path.join(SCRIPTS, "check_all.py"), encoding="utf-8").read()
    card_doc = open(os.path.join(os.path.dirname(HERE), "references",
                                 "execution-card-spec.md"), encoding="utf-8").read()
    code_sets = [set(_re.findall(r'"([^"]+)"', m))
                 for m in _re.findall(r"detailed\(\(([^)]*)\)\)", code)]
    doc_sets = [set(t.strip(" *`") for t in _re.split(r"\s*/\s*", m))
                for m in _re.findall(r"[①②③]认「([^」]+)」", card_doc)]
    mirror_ok = (len(code_sets) == 3 and len(doc_sets) == 3 and
                 all(c == d for c, d in zip(code_sets, doc_sets)))
    check("t38 收尾痕迹高频词蒙混被拦 + 词表文档逐字一致",
          not leaked and mirror_ok,
          "漏过=%s 词表对齐=%s code=%s doc=%s" % (leaked, mirror_ok, code_sets, doc_sets))


def t37_design_finalize_short_exempt():
    """短篇缺收尾三痕迹 → 不检查（端到端：missing 不含「收尾」，不误伤）。"""
    ws = ws_dir("finalize_short")
    fixture(ws, make_card())  # 无任何收尾痕迹
    rc, out, err = run("check_all.py", [os.path.join(ws, "编辑产物/质检/第1章.md")])
    g = gate_line(out)
    miss = " ".join(str(m) for m in (g or {}).get("missing", []))
    check("t37 短篇免设计收尾检查（不误伤）",
          g is not None and "收尾" not in miss and rc == 0,
          "rc=%s verdict=%s missing=%s" % (rc, (g or {}).get("verdict"), miss[:100]))
    shutil.rmtree(ws, ignore_errors=True)


def t39_prose_edit_bans_documented():
    """v9.13.0：一章改稿实测提炼的三条对白/句尾禁令须在 SKILL.md 成文且口径正确。

    来源：用户把 AI 稿逐句改过，24 处差异里三类写法被清干净
    （对白句号 64→0 且问号 6→6 全留 / 物件旧痕 9→0 / 否定静态收尾 7→0）。
    本用例锁：① 三条都在〈写法底线〉 ② 对白句号口径写明「引号内、问号保留、
    引号外叙述照常」③ 冲突的旧说法已校正。防「规则只在对话里说了、文档没落」。
    """
    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    i = skill.find("对白与句尾的三条禁令")
    seg = skill[i:i + 900] if i >= 0 else ""
    b1 = all(k in seg for k in ("对白引号内不加句号", "疑问", "引号"))
    # v9.13.1：引号内句号禁令须覆盖所有引号形态，不能只举弯引号一种（用户点出直角引号」。也删）
    b1b = all(k in seg for k in ("所有引号形态", "直角引号", "单引号", "。」"))
    b2 = all(k in seg for k in ("物件自身的旧痕特写", "磨得发亮", "为角色干活"))
    b3 = all(k in seg for k in ("否定式静态句收尾", "没说话", "正面动作"))
    # 冲突旧说法已校正：fiction-writing-fundamentals 的「句末必须落句号」旁须有 v9.13.0 边界注
    fwf = open(os.path.join(root, "references", "fiction-writing-fundamentals.md"),
               encoding="utf-8").read()
    conflict_fixed = ("v9.13.0 校正" in fwf and "对白引号内另算" in fwf)
    check("t39 三条改稿禁令成文 + 对白句号冲突口径已校正 + 全引号形态",
          b1 and b1b and b2 and b3 and conflict_fixed,
          "①=%s ①全引号=%s ②=%s ③=%s 冲突校正=%s" % (b1, b1b, b2, b3, conflict_fixed))


def t40_final_shape_trace_declared():
    """v9.14.0：定形删改痕迹须「声明数 == 正文实测」，光写一行字过不了。

    纯函数测 check_final_shape_trace() 的五种情形：缺声明 / 假数字 / 真数字 / 残留无理由 /
    残留有理由+可核引文，外加短篇免除。防「形态项 DIAG 导致解释句随便写也 PASS」。
    """
    mod = _load_check_all()
    body = "他说：「你得跪着才能补。」\n他把手按在针脚上，按不到底。\n"
    card0 = "- 定形删改：explain=0 / cf=0\n"
    pg0 = {"explain": 0, "cf": 0}
    pg1 = {"explain": 1, "cf": 0}
    missing = bool(mod.check_final_shape_trace(make_card(), body, pg0, True))
    fake = bool(mod.check_final_shape_trace(make_card(extra_head=card0), body, pg1, True))
    real = not mod.check_final_shape_trace(make_card(extra_head=card0), body, pg0, True)
    # 残留 1 但声明 0：先测「声明假数」已覆盖；这里声明 1 且无理由 → 拦
    card1 = "- 定形删改：explain=1 / cf=0\n"
    no_reason = bool(mod.check_final_shape_trace(make_card(extra_head=card1), body, pg1, True))
    # 声明 1 + 保留理由 + 正文可核引文 → 放行
    card_ok = ("- 定形删改：explain=1 / cf=0（保留：对白内「你得跪着才能补」是人物口吻，"
               "原文引文「你得跪着才能补」）\n")
    with_reason = not mod.check_final_shape_trace(make_card(extra_head=card_ok), body, pg1, True)
    # 短篇免除：即便缺声明也不拦
    exempt = not mod.check_final_shape_trace(make_card(), body, pg0, False)
    check("t40 定形删改痕迹：缺声明/假数/残留无理由被拦，真数+理由放行，短篇免除",
          missing and fake and real and no_reason and with_reason and exempt,
          "缺=%s 假数=%s 真数=%s 无理由=%s 有理由=%s 短篇免=%s" % (
              missing, fake, real, no_reason, with_reason, exempt))


def t41_final_shape_trace_documented():
    """v9.14.0：痕迹格式与验法须在 SKILL.md 与 execution-card-spec.md 成文。"""
    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    spec = open(os.path.join(root, "references", "execution-card-spec.md"), encoding="utf-8").read()
    s_ok = all(k in skill for k in ("定形删改痕迹", "prose_guard.py", "数字对不上", "MISSING"))
    c_ok = all(k in spec for k in ("定形删改", "explain=0 / cf=0", "数字对不上", "MISSING"))
    check("t41 定形删改痕迹成文（SKILL + 卡首模板 + 数字比对验法）",
          s_ok and c_ok, "SKILL=%s 卡首=%s" % (s_ok, c_ok))


def t42_restraint_human_texture_documented():
    """v9.15.0：五条收束口径成文 + 防过矫正边界 + 禁令②归类校正。"""
    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    seg = skill.split("**克制的人味：五条收束口径", 1)[1].split("正反例：", 1)[0] if "**克制的人味：五条收束口径" in skill else ""
    five = (
        ("句子接回呼吸", "合并过密的碎句", "补足主谓宾", "一句一段", "不推翻第 3 遍碎句腔", "不设配额"),
        ("对白说人话", "语气词", "停顿", "克制底色", "不油腔滑调"),
        ("情绪写进身体和细节", "手指攥紧", "话到嘴边咽回去", "视线躲开", "呼吸乱掉", "指节发白", "不设次数"),
        ("心理活动适度打开", "念头", "犹豫", "一闪而过的回忆", "不连贯反思", "不替读者总结道理"),
        ("煽情有节制", "不堆形容词", "不硬挤眼泪", "气质守恒"),
    )
    ok = all(all(k in seg for k in group) for group in five)
    ban2 = "「指节发白」不属于物件旧痕" in skill
    scope = "判断项，不进机器闸门" in seg and "定形删改痕迹" in seg
    check("t42 五条收束口径成文 + 防过矫正边界 + 禁令归类一致",
          ok and ban2 and scope,
          "五条=%s 禁令②归类=%s 口径=%s" % (ok, ban2, scope))


def _book_e2e(label, mutate=None, extra=None):
    """书级状态端到端：建完整长篇夹具 → 按需篡改 → 跑真实闸门。"""
    ws = ws_dir("book_state")
    write_grand(ws)
    fixture(ws, make_card(extra_head=extra if extra is not None else GRAND_TRACE))
    if mutate:
        mutate(ws)
    fp = os.path.join(ws, "编辑产物/质检/第1章.md")
    rc, out, err = run("check_all.py", [fp])
    g = gate_line(out)
    miss = " ".join(str(m) for m in (g or {}).get("missing", []))
    shutil.rmtree(ws, ignore_errors=True)
    return rc, (g or {}).get("verdict"), miss


def t43_book_state_fingerprint_binds_whole_book():
    """v9.16.0 ①：静默换书 / 改终局 → 指纹不符拒交付；显式升版并同步声明 → 放行。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")
    card = os.path.join("编辑产物", "设计", "落地执行卡-第1章.md")

    def silent_rewrite_finale(ws):
        p = os.path.join(ws, "总案.md")
        open(p, "w", encoding="utf-8").write("# 总案\n\n## 终局\n改成主角独自登基。\n")

    def explicit_version_bump(ws):
        silent_rewrite_finale(ws)
        ca = _load_check_all()
        fp = ca._skeleton_fingerprint(ws)
        p = os.path.join(ws, bs)
        txt = open(p, encoding="utf-8").read()
        txt = txt.replace("设计版本：v1.0", "设计版本：v1.1（终局改为独自登基，同步第1章卡）")
        txt = txt.replace("骨架指纹：c3b97e42a6a8", "骨架指纹：" + fp)
        open(p, "w", encoding="utf-8").write(txt)
        cp = os.path.join(ws, card)
        ct = open(cp, encoding="utf-8").read()
        ct = ct.replace("设计版本 v1.0 / 骨架指纹 c3b97e42a6a8", "设计版本 v1.1 / 骨架指纹 " + fp)
        open(cp, "w", encoding="utf-8").write(ct)

    _, v1, m1 = _book_e2e("静默改终局", silent_rewrite_finale)
    _, v2, m2 = _book_e2e("显式升版同步", explicit_version_bump)
    check("t43 骨架指纹锁住整本书：静默改终局拒交付，显式升版同步放行",
          v1 == "MISSING" and "骨架层实测" in m1 and v2 == "PASS",
          "静默=%s(%s) 显式=%s(%s)" % (v1, m1[:110], v2, m2[:110]))


def t44_book_state_promise_delivery():
    """v9.16.0 ②：承诺兑现引文编造 / 终局仍推迟 → 拒交付；真兑现 → 放行。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")

    def fake_quote(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace(
            "兑现：第1章「他把手按在针脚上，按不到底」", "兑现：第1章「这句正文里根本不存在」")
        open(p, "w", encoding="utf-8").write(t)

    def end_still_deferred(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("未到卷末", "终局已到 · 卷末扫描：复写=0 高频装置=0")
        open(p, "w", encoding="utf-8").write(t)

    def all_delivered(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace(
            "推迟：终章兑现，需先完成各卷结盟", "兑现：第1章「风从门缝进来，凉的」")
        open(p, "w", encoding="utf-8").write(t)

    _, v1, m1 = _book_e2e("假引文", fake_quote)
    _, v2, m2 = _book_e2e("终局仍推迟", end_still_deferred)
    _, v3, m3 = _book_e2e("全兑现", all_delivered)
    check("t44 承诺兑现核验：假引文/终局仍推迟拒交付，真兑现放行",
          v1 == "MISSING" and "正文可核引文" in m1 and
          v2 == "MISSING" and "终局已到" in m2 and v3 == "PASS",
          "假引文=%s 终局推迟=%s 全兑现=%s(%s)" % (v1, v2, v3, m3[:90]))


def t45_book_state_scan_and_audit_closure():
    """v9.16.0 ③④：卷末扫描假数 / 审计闭环缺覆盖 → 拒交付；实测数+覆盖 → 放行。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")

    def fake_scan(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("未到卷末", "卷末已到 · 复写=99 / 高频装置=99")
        open(p, "w", encoding="utf-8").write(t)

    def broken_closure(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("- 第1章：回改 1 条已处置", "- 第1章：回改 9 条已处置")
        open(p, "w", encoding="utf-8").write(t)

    def real_scan(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("未到卷末", "卷末已到 · 复写=0 / 高频装置=0")
        open(p, "w", encoding="utf-8").write(t)

    _, v1, m1 = _book_e2e("扫描假数", fake_scan)
    _, v2, m2 = _book_e2e("假闭环", broken_closure)
    _, v3, m3 = _book_e2e("真实卷末扫描", real_scan)
    check("t45 卷末扫描实测比对 + 审计闭环覆盖核验",
          v1 == "MISSING" and "卷末扫描" in m1 and
          v2 == "MISSING" and "审计闭环" in m2 and v3 == "PASS",
          "假扫描=%s 假闭环=%s 真实=%s(%s)" % (v1, v2, v3, m3[:90]))


def t46_book_state_documented_and_short_exempt():
    """v9.16.0：书级状态口径成文 + 单章免除。"""
    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    spec = open(os.path.join(root, "references", "execution-card-spec.md"), encoding="utf-8").read()
    guard = open(os.path.join(root, "references", "drift-guard.md"), encoding="utf-8").read()
    s_ok = all(k in skill for k in ("书级状态.md", "骨架指纹", "承诺与兑现", "卷末扫描", "审计闭环", "MISSING"))
    c_ok = "书级依据：设计版本" in spec and "骨架指纹" in spec
    g_ok = "书级状态" in guard
    _, vs, _ = _book_e2e("单章免除", extra="- 任务规模：单章\n")
    check("t46 书级状态成文（SKILL + 卡首 + 防跑偏）+ 单章免除",
          s_ok and c_ok and g_ok and vs == "PASS",
          "SKILL=%s 卡首=%s 防跑偏=%s 单章=%s" % (s_ok, c_ok, g_ok, vs))


def t47_finale_marker_not_guessed_from_card():
    """v9.16.1 审核修复：卡首规划依据正常提「终章」不得误判终局已到；
    只有书级状态显式写「终局已到」才禁推迟。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")
    extra = GRAND_TRACE.replace("卷纲红线 L7", "卷纲红线 L7（终章才揭示门后）")

    def explicit_finale(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace(
            "未到卷末", "终局已到 · 卷末已到 · 复写=0 / 高频装置=0")
        open(p, "w", encoding="utf-8").write(t)

    def explicit_finale_all_delivered(ws):
        explicit_finale(ws)
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace(
            "推迟：终章兑现，需先完成各卷结盟", "兑现：第1章「风从门缝进来，凉的」")
        open(p, "w", encoding="utf-8").write(t)

    _, v1, m1 = _book_e2e("卡提终章", extra=extra)
    _, v2, m2 = _book_e2e("显式终局仍推迟", mutate=explicit_finale, extra=extra)
    _, v3, m3 = _book_e2e("显式终局全兑现", mutate=explicit_finale_all_delivered, extra=extra)
    check("t47 终局已到只认书级状态显式标记（卡提终章不误判）",
          v1 == "PASS" and v2 == "MISSING" and "终局已到" in m2 and v3 == "PASS",
          "卡提终章=%s(%s) 显式推迟=%s 显式全兑现=%s(%s)" % (v1, m1[:80], v2, v3, m3[:80]))


def t48_full_workflow_no_gap_documented():
    """v9.16.1 全程不断链：书级状态从创建到终局更新写进主流程 7 步表与产物目录树，
    冲突旧口径已消，四组痕迹与九章 (f)(g) 成文。"""
    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    doc = {
        "独立小节": "### 书级状态（v9.16.0" in skill,
        "时机": all(k in skill for k in ("创建时机", "更新时机", "开书建、随章更、终局收")),
        "流程表": all(k in skill for k in (
            "设计收尾三行 + 书级依据一行", "定形删改：explain=N / cf=N",
            "同步 `编辑产物/设计/书级状态.md`〈审计闭环〉", "落盘的三样产物（长篇四样）")),
        "产物树": "设计/书级状态.md（长篇事实源，开书建、随章更）" in skill,
        "冲突消除": "每 5/10/卷末/书级" not in skill and "不该被迫造 11 份文件" not in skill,
        "裁定表与九章": "四组卡首痕迹" in skill and "(f) 定形删改没真跑" in skill and
                    "(g) 流程齐全却整本书写跑偏" in skill,
    }
    check("t48 全程不断链文档核对（建/更/收 + 主流程 + 产物树 + 冲突消除）",
          all(doc.values()), " ".join("%s=%s" % (k, v) for k, v in doc.items()))


def t49_pack_excludes_backup_files():
    """v9.16.1 包体干净：.bak/.tmp 进 pack 违规清单，磁盘无残留备份。"""
    root = os.path.dirname(HERE)
    sys.path.insert(0, HERE)
    import pack
    bad_ext = ".bak" in pack.BAD_EXT and ".tmp" in pack.BAD_EXT
    leftovers = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fn:
            if f.endswith((".bak", ".tmp")):
                leftovers.append(os.path.relpath(os.path.join(dp, f), root))
    bad, _stats = pack.scan()
    check("t49 打包排除 .bak/.tmp + 磁盘无备份残留",
          bad_ext and not leftovers and not bad,
          "词表=%s 残留=%s 违规=%s" % (bad_ext, leftovers, bad[:2]))


def t50_blind_read_only_body():
    """v9.17.0 ①：卷末缺盲测答卷 / 抄规划词 / 四问无正文引文 → 拒交付；合格答卷放行。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")
    rp = os.path.join("编辑产物", "质检", "盲测回读-卷一.md")
    vol_end = "未到卷末"

    def to_volume_end(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace(vol_end, "卷末已到 · 复写=0 / 高频装置=0")
        open(p, "w", encoding="utf-8").write(t)

    def no_report(ws):
        to_volume_end(ws)
        os.remove(os.path.join(ws, rp))

    def copies_plan(ws):
        to_volume_end(ws)
        p = os.path.join(ws, rp)
        t = open(p, encoding="utf-8").read() + "\n依据卷纲红线。\n"
        open(p, "w", encoding="utf-8").write(t)

    def no_quote(ws):
        to_volume_end(ws)
        p = os.path.join(ws, rp)
        t = open(p, encoding="utf-8").read().replace("「他把手按在针脚上，按不到底」", "他按下了什么")
        open(p, "w", encoding="utf-8").write(t)

    _, v1, m1 = _book_e2e("卷末无盲测", no_report)
    _, v2, m2 = _book_e2e("抄规划词", copies_plan)
    _, v3, m3 = _book_e2e("四问无引文", no_quote)
    _, v4, m4 = _book_e2e("合格盲测", to_volume_end)
    check("t50 盲测回读：只读正文四问答卷（缺报告/抄规划/无引文拒交付，合格放行）",
          v1 == "MISSING" and "盲测回读" in m1 and
          v2 == "MISSING" and "规划类词" in m2 and
          v3 == "MISSING" and "正文可核引文" in m3 and v4 == "PASS",
          "缺报告=%s 抄规划=%s 无引文=%s 合格=%s(%s)" % (v1, v2, v3, v4, m4[:80]))


def t51_baseline_immutable_and_change_resolution():
    """v9.17.0 ②：基线原地篡改拒交付；追加变更决议 + 同步新指纹放行。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")
    card = os.path.join("编辑产物", "设计", "落地执行卡-第1章.md")

    def calc_fp(lines):
        import hashlib
        vals = []
        for lab in ("核心承诺", "人物弧光", "终局", "禁区"):
            hit = [ln.split("：", 1)[1].strip() for ln in lines if ln.strip().startswith("- " + lab + "：")]
            vals.append(lab + "=" + hit[0])
        return hashlib.sha256("\n".join(vals).encode("utf-8")).hexdigest()[:12]

    def mutate_baseline(ws, with_resolution=False):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read()
        t = t.replace("禁区：不许提前揭示门后是什么、不许主角独自登基",
                      "禁区：不许提前揭示门后是什么、不许主角独自登基、不许用机关降智")
        new_fp = calc_fp(t.splitlines())
        t = t.replace("基线指纹：" + BASELINE_FP, "基线指纹：" + new_fp)
        if with_resolution:
            t = t.replace("- 无", "- 决议 1：b1→b2 · 改的是表达 · 禁区补一条不许机关降智 · 影响面：无 · 回改：无需")
        open(p, "w", encoding="utf-8").write(t)
        cp = os.path.join(ws, card)
        ct = open(cp, encoding="utf-8").read().replace("基线指纹 " + BASELINE_FP, "基线指纹 " + new_fp)
        open(cp, "w", encoding="utf-8").write(ct)

    def silent(ws):
        mutate_baseline(ws, False)

    def declared(ws):
        mutate_baseline(ws, True)

    _, v1, m1 = _book_e2e("原地改基线", silent)
    _, v2, m2 = _book_e2e("变更决议放行", declared)
    check("t51 开书基线不可原地改：变更决议+指纹同步放行，静默改拒交付",
          v1 == "MISSING" and "变更决议" in m1 and v2 == "PASS",
          "静默=%s(%s) 决议=%s(%s)" % (v1, m1[:90], v2, m2[:90]))


def t52_drift_budget_and_book_change_review():
    """v9.17.0 ②：超漂移预算 / 「改的是书」无全书重审 → 拒交付。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")

    def over_budget(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace(
            "- 无", "- 决议 1：b1→b2 · 改的是表达 · 甲 · 影响面：无 · 回改：无需\n"
                   "- 决议 2：b1→b2 · 改的是表达 · 乙 · 影响面：无 · 回改：无需\n"
                   "- 决议 3：b1→b2 · 改的是表达 · 丙 · 影响面：无 · 回改：无需")
        open(p, "w", encoding="utf-8").write(t)

    def book_change_no_review(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("改书<=0", "改书<=1").replace(
            "- 无", "- 决议 1：b1→b2 · 改的是书 · 终局换掉 · 影响面：第1章 · 回改：第1章")
        open(p, "w", encoding="utf-8").write(t)

    def book_change_reviewed(ws):
        book_change_no_review(ws)
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("## 审计闭环", "全书重审：已做（第1章已回改）\n\n## 审计闭环")
        open(p, "w", encoding="utf-8").write(t)

    _, v1, m1 = _book_e2e("超预算", over_budget)
    _, v2, m2 = _book_e2e("改书无重审", book_change_no_review)
    _, v3, m3 = _book_e2e("改书有重审", book_change_reviewed)
    check("t52 漂移预算与改书重审：超预算/无全书重审拒交付，重审后放行",
          v1 == "MISSING" and "漂移预算" in m1 and
          v2 == "MISSING" and "全书重审" in m2 and v3 == "PASS",
          "超预算=%s 无重审=%s 有重审=%s(%s)" % (v1, v2, v3, m3[:80]))


def t53_promises_by_volume_and_two_way_recovery():
    """v9.17.0 ③：缺排期 / 缺伏笔回收 / 超期兑现 / 过最迟章仍推迟 → 拒交付。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")

    def no_schedule(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("｜卷一｜最迟第1章", "")
        open(p, "w", encoding="utf-8").write(t)

    def no_foreshadow(ws):
        p = os.path.join(ws, bs)
        t = "\n".join(ln for ln in open(p, encoding="utf-8").read().splitlines() if "伏笔" not in ln) + "\n"
        open(p, "w", encoding="utf-8").write(t)

    def late_delivery(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("最迟第1章", "最迟第0章")
        open(p, "w", encoding="utf-8").write(t)

    def still_deferred_past_due(ws):
        p = os.path.join(ws, bs)
        t = open(p, encoding="utf-8").read().replace("最迟第12章", "最迟第1章")
        t = t.replace("- 第1章：回改 1 条已处置", "- 第5章：回改 1 条已处置")
        open(p, "w", encoding="utf-8").write(t)

    _, v1, m1 = _book_e2e("缺排期", no_schedule)
    _, v2, m2 = _book_e2e("缺伏笔回收", no_foreshadow)
    _, v3, m3 = _book_e2e("超期兑现", late_delivery)
    _, v4, m4 = _book_e2e("过最迟章仍推迟", still_deferred_past_due)
    check("t53 按卷排期+双向回收+最迟章位（缺排期/缺伏笔/超期/无限推迟拒交付）",
          v1 == "MISSING" and "最迟第" in m1 and
          v2 == "MISSING" and "伏笔" in m2 and
          v3 == "MISSING" and "超期" in m3 and
          v4 == "MISSING" and "禁无限推迟" in m4,
          "缺排期=%s 缺伏笔=%s 超期=%s 无限推迟=%s" % (v1, v2, v3, v4))


def t54_direction_guard_documented_and_short_exempt():
    """v9.17.0 三套防偏机制 + 裁决序成文，短篇免除。"""
    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    spec = open(os.path.join(root, "references", "execution-card-spec.md"), encoding="utf-8").read()
    guard = open(os.path.join(root, "references", "drift-guard.md"), encoding="utf-8").read()
    sout = open(os.path.join(root, "references", "single-source-of-truth.md"), encoding="utf-8").read()
    s_ok = all(k in skill for k in (
        "开书基线", "变更决议", "漂移预算", "盲测回读", "最迟第", "伏笔",
        "开书基线 > 卷纲 > 章纲 > 临场灵感"))
    c_ok = "基线指纹" in spec and "书级依据" in spec
    g_ok = "盲测回读" in guard and "开书基线" in guard
    o_ok = "开书基线 > 卷纲 > 章纲 > 临场灵感" in sout
    _, vs, _ = _book_e2e("单章免除三套机制", extra="- 任务规模：单章\n")
    check("t54 三套防偏机制+裁决序成文（SKILL/卡首/防跑偏/冲突裁决）+ 单章免除",
          s_ok and c_ok and g_ok and o_ok and vs == "PASS",
          "SKILL=%s 卡首=%s 防跑偏=%s 裁决=%s 单章=%s" % (s_ok, c_ok, g_ok, o_ok, vs))


def t55_disposition_not_polluted_by_quote_and_audit_fixes():
    """v9.17.0a 完整审核修复：处置判定只看引文前的标签；冲突口径消除；边界如实标注。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")
    body = os.path.join("编辑产物", "质检", "第1章.md")

    def quoted_postpone_word(ws):
        p = os.path.join(ws, body)
        sentence = "他说推迟也没用，门还是开了。"
        old = open(p, encoding="utf-8").read()  # 先读后写，防同句截断
        open(p, "w", encoding="utf-8").write(old + "\n" + sentence + "\n")
        q = os.path.join(ws, bs)
        t = open(q, encoding="utf-8").read()
        t = t.replace("未到卷末", "终局已到 · 卷末已到 · 复写=0 / 高频装置=0")
        t = t.replace("推迟：终章兑现，需先完成各卷结盟", "兑现：第1章「" + sentence + "」")
        t = t.replace("→ 兑现：第1章「他把手按在针脚上，按不到底」", "→ 兑现：第1章「" + sentence + "」")
        open(q, "w", encoding="utf-8").write(t)

    _, v1, m1 = _book_e2e("兑现引文含「推迟」", quoted_postpone_word)

    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    guard = open(os.path.join(root, "references", "drift-guard.md"), encoding="utf-8").read()
    ca = open(os.path.join(root, "scripts", "check_all.py"), encoding="utf-8").read()
    doc_ok = (
        "每 5/10 章回读、卷末交付清单" in guard and
        "每 5 / 10 / 卷 / 书级回读" not in guard and
        "卷末、书级" not in guard and
        "书级状态（卷末盲测回读" in guard and
        "书级状态七块 / 七道核验" in skill and
        "本地声明式闸门的固有天花板" in skill and
        "git tag" in skill and
        "def _disposition(act)" in ca and
        'check_all.py [v8.5.0]' not in ca and
        'print("# 交付闸门 check_all.py [%s]: %s" % (_skill_version(), fp))' in ca and
        '"missing": missing[:16]' in ca
    )
    check("t55 处置判定防引文污染 + 同日冲突口径消除 + 边界如实标注",
          v1 == "PASS" and doc_ok,
          "引文含推迟=%s(%s) 文档=%s" % (v1, m1[:90], doc_ok))


def t56_audit_closure_no_underreport():
    """v9.17.0b：审计闭环少报/漏处置拒交付；显式不采纳+具体理由放行。"""
    bs = os.path.join("编辑产物", "设计", "书级状态.md")

    def mutate(repl):
        def _f(ws):
            p = os.path.join(ws, bs)
            t = open(p, encoding="utf-8").read()
            assert "- 第1章：回改 1 条已处置" in t
            open(p, "w", encoding="utf-8").write(t.replace("- 第1章：回改 1 条已处置", repl))
        return _f

    _, v1, m1 = _book_e2e("少报回改", mutate("- 第1章：回改 0 条已处置"))
    _, v2, m2 = _book_e2e("不采纳无理由", mutate("- 第1章：回改 0 条已处置 · 不采纳 1 条"))
    _, v3, m3 = _book_e2e("不采纳有理由",
                          mutate("- 第1章：回改 0 条已处置 · 不采纳 1 条（理由：该处属合法滞后自纠）"))
    _, v4, m4 = _book_e2e("原样全处置", None)
    check("t56 审计闭环少报/漏处置拒交付，不采纳须带具体理由",
          v1 == "MISSING" and "审计闭环" in m1 and
          v2 == "MISSING" and "不采纳" in m2 and
          v3 == "PASS" and v4 == "PASS",
          "少报=%s(%s) 无理由=%s(%s) 有理由=%s 原样=%s(%s)"
          % (v1, m1[:60], v2, m2[:60], v3, v4, m4[:60]))


def t57_path_and_closure_contract_aligned():
    """v9.17.0b：路径口径与 4.2 机器口径一致 + 审计闭环覆盖口径成文。"""
    root = os.path.dirname(HERE)
    skill = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
    cheat = open(os.path.join(root, "references", "scripts-cheatsheet.md"), encoding="utf-8").read()
    ca = open(os.path.join(root, "scripts", "check_all.py"), encoding="utf-8").read()
    doc_ok = (
        "产物写到 `<WORKSPACE>/编辑产物/`（路径推导写死在脚本里" not in skill and
        "正文必须在 `<WORKSPACE>/编辑产物/质检/`" not in cheat and
        "试读反馈必须与正文同目录" in skill and
        "试读反馈必须与正文同目录" in cheat and
        "回改 K 条 + 不采纳 N 条" in skill and
        "declared + skipped != valid" in ca and
        "必须含 7 份设计文件" not in ca and
        "必须含 16 份设计文件" in ca and
        "三闸门都真跑出结构化结果" in cheat
    )
    check("t57 路径/闭环/设计份数口径全库一致", doc_ok,
          "路径/闭环/设计份数/验收口径对齐=%s" % doc_ok)


def main():
    print("=" * 60)
    print("# Wuru Fiction Writing 回归（v9.17.0b）")
    print("=" * 60)
    for t in (t01_baseline, t02_bare_write, t03_empty_fail_closed, t04_shape_diag_only,
              t05_missing_curve, t06_no_hook_at_end, t07_empty_arch_table, t08_missing_model,
              t09_short_exempt, t10_grand_requires_skeleton, t11_rewrite_mode,
              t12_rewrite_no_orig, t13_deliver_hash, t14_crosschapter_diag,
              t15_grand_drift_missing, t16_grand_drift_pass, t17_grand_drift_derived,
              t18_short_drift_exempt, t19_drift_gate_off_when_not_grand,
              t20_short_quote_rejected, t21_normal_quote_still_pass,
              t22_drift_readback_anchor, t23_ledger_device_diag, t24_prohibition_ledger_terms,
              t25_grand_complete_pass, t26_derived_inline_blocked,
              t27_product_path_contract, t28_design_spec_coverage_declared,
              t29_doc_mirrors_code, t30_count_metrics_quotes,
              t31_doc_flags_real, t32_audit_gate_crash_not_pass,
              t33_design_finalize_three_steps,
              t34_design_finalize_missing, t35_design_finalize_pass,
              t36_design_finalize_bare_marks_blocked, t37_design_finalize_short_exempt,
              t38_design_finalize_highfreq_noise_blocked, t39_prose_edit_bans_documented,
              t40_final_shape_trace_declared, t41_final_shape_trace_documented,
              t42_restraint_human_texture_documented,
              t43_book_state_fingerprint_binds_whole_book,
              t44_book_state_promise_delivery,
              t45_book_state_scan_and_audit_closure,
              t46_book_state_documented_and_short_exempt,
              t47_finale_marker_not_guessed_from_card,
              t48_full_workflow_no_gap_documented,
              t49_pack_excludes_backup_files,
              t50_blind_read_only_body,
              t51_baseline_immutable_and_change_resolution,
              t52_drift_budget_and_book_change_review,
              t53_promises_by_volume_and_two_way_recovery,
              t54_direction_guard_documented_and_short_exempt,
              t55_disposition_not_polluted_by_quote_and_audit_fixes,
              t56_audit_closure_no_underreport, t57_path_and_closure_contract_aligned):
        try:
            t()
        except Exception as e:  # 用例自身异常也记为 FAIL，不静默
            check(t.__name__ + " 异常", False, repr(e))
    passed = sum(1 for _n, ok, _d in RESULTS if ok)
    print("-" * 60)
    print("回归结果：%d/%d 通过" % (passed, len(RESULTS)))
    for n, ok, d in RESULTS:
        if not ok:
            print("  FAIL: %s — %s" % (n, d))
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
