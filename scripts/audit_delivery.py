# -*- coding: utf-8 -*-
"""
外部一键验收（v8.3.0 · 跨 agent 通用）：拿 agent 的回复/正文，独立判定交付形态与流程痕迹。

用途：用户拿到 agent 回复后自己跑，不依赖 agent 是否自觉执行过任何检查，也不依赖宿主 hook。
用法：
  python audit_delivery.py <正文.md> [--card 执行卡.md] [--trial 试读反馈.md]
  python audit_delivery.py <文本> --quiet        # 只输出一行 AUDIT: PASS/FAIL/WARN

三档结论（退出码 0/1/2）：
  FAIL (1)  契约外泄（过程字样漏进正文）—— 明确的交付形态错误，应重跑
  WARN (2)  有疑点：跳痕提示、产物核对问题、**闸门没真正跑出来**（缺失/崩溃/超时/无结构化输出）
  PASS (0)  未发现任何问题，且三个闸门都实际执行并给出可解析结果

诚实边界：
  1. 本脚本不判朱雀分数、不判像不像人。
  2. v8.3.0 起形态闸门（4 红线 / P1P2P3 / 写法底线）已全部降级 DIAG、blocks 恒 0，
     本脚本的 run_gate 仅作兼容保留；它们命中只提示，不影响结论。
     强制「流程真的跑过」请用 deliver.py（落盘产物 + 真实回改 + 哈希绑定，跨 agent 通用）。
  3. 流程痕迹检查只能发现「明显没跑」的信号，**无法证明流程真的跑过**——
     静默执行下，跑完整流程的稿和裸写的稿外观可以一样。
     真正防跳过靠 deliver.py，或把中间产物落盘后核对；宿主 hook 只是 WorkBuddy 内的加速层。
  4. --card / --trial 传入落盘产物时，可做更强的核对（产物是否存在、引文能否回溯）。
"""
import os, sys, re, json, subprocess

# 修复（2026-11-17）：旧实现硬编码本机绝对路径，换机/换副本即静默跳过三闸门
# 并报「三闸门 blocks=0」（谎报通过）。现改为相对本文件定位。
ROOT = os.path.dirname(os.path.abspath(__file__))

HARD = [
    (r"GATE_RESULT", "闸门结果外泄"),
    (r"CONTENT_JSON|PROSE_JSON|GATE_JSON", "脚本 JSON 外泄"),
    (r"落地执行卡|全章叙事架构决策表", "执行卡外泄"),
    (r"段卡|台词表|物件状态表|回退表", "段卡/附表外泄"),
    (r"试读反馈|回改留痕", "试读回改外泄"),
    (r"===\s*正文开始|===\s*正文结束", "正文标记外泄"),
    (r"\bWait\b", "英文自检语外泄"),
    (r"\bblocks\s*[:=]\s*\d", "闸门计数字段外泄"),
    (r"修一下|改一下|见下|见上", "中文自检语（契约严禁）"),
    (r"自检|自查|复核一下", "自检声明（契约严禁）"),
]
# 「可能没跑流程」的弱信号（只提示，不判 FAIL—— detectors 会误伤合法写法）
SKIP_HINTS = [
    (r"^#{1,3}\s", "Markdown 标题残留"),
    (r"人工\s*\d+\s*%|AI率|疑似AI|严重AI", "检测分数字样"),
]


def han(t):
    return len(re.findall(r"[\u4e00-\u9fff]", t))


def run_gate(path):
    """返回 (是否BLOCK, 说明, 是否三闸门都真正跑出结果)。

    只有三个闸门都拿到可解析的 JSON，「已实际执行」才成立；
    脚本不存在、崩溃、超时、无结构化输出、JSON 不可解析，一律记「未真正执行」，
    不能拿剩下的空结果报「三闸门 blocks=0」。
    """
    out = []
    blocked = False
    ran = 0
    gates = (("content_gate.py", "CONTENT_JSON:"),
             ("prose_guard.py", "PROSE_JSON:"),
             ("novel_gate.py", "GATE_JSON:"))
    for name, prefix in gates:
        fp = os.path.join(ROOT, name)
        if not os.path.isfile(fp):
            out.append("%s 未找到（未执行）" % name)
            continue
        try:
            r = subprocess.run([sys.executable, fp, path], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=120)
        except (OSError, subprocess.TimeoutExpired) as e:
            out.append("%s 无法启动/超时（未执行）: %s" % (name, e))
            continue
        lines = [x for x in (r.stdout or "").splitlines() if x.startswith(prefix)]
        if not lines:
            out.append("%s 无结构化输出，退出码 %s（未执行）" % (name, r.returncode))
            continue
        try:
            g = json.loads(lines[0].split(": ", 1)[1])
        except Exception:
            out.append("%s 结构化结果不可解析（未执行）" % name)
            continue
        ran += 1
        b = g.get("blocks", 0)
        if b:
            blocked = True
            out.append("%s blocks=%s" % (name, b))
    complete = ran == len(gates)
    if complete and not blocked:
        msg = "三闸门 blocks=0（已实际执行）"
    elif complete:
        msg = "; ".join(out)
    else:
        msg = "%d/%d 闸门未真正执行 —— %s" % (len(gates) - ran, len(gates), "; ".join(out))
    return blocked, msg, complete


def check_artifacts(card, trial, body):
    """可选：核对落盘产物。返回提示列表。"""
    tips = []
    if card and not os.path.isfile(card):
        tips.append("执行卡文件不存在: %s" % card)
    if trial and not os.path.isfile(trial):
        tips.append("试读反馈文件不存在: %s" % trial)
    if trial and os.path.isfile(trial):
        # 引文可回溯性（与 check_all 同口径）
        # 修复（2026-11-17）：旧实现扫全文引号，把「回改留痕」表里的「改前片段」
        # 也算进去 —— 改前片段按定义已不在终稿，必然误报「回改未落实」。
        # 现在跳过回改留痕区，且只统计编号行/引用行里的引文。
        qre = re.compile(r"[\u201c\"\u300c\u300e]([^\u201d\"\u300d\u300f]{2,})[\u201d\"\u300d\u300f]")
        numre = re.compile(r"^\s*(?:\d+[.\u3001)]|[-*])\s*\S")
        tb = ""
        try:
            with open(trial, encoding="utf-8", errors="replace") as f:
                tb = f.read()
        except OSError as e:
            tips.append("试读反馈文件读不了: %s" % e)
        miss = 0
        in_rollback = False
        for line in tb.splitlines():
            s = line.strip()
            if s.startswith("##"):
                in_rollback = ("回改" in s)
                continue
            if in_rollback:
                continue
            if not (numre.match(s) or s.startswith(">")):
                continue
            for q in qre.findall(s):
                if q not in body:
                    miss += 1
        if miss:
            tips.append("试读反馈有 %d 处引文不在正文（可能是回改未落实）" % miss)
    return tips


def main():
    # 修复（2026-11-17）：旧写法把所有非 -- 开头的参数收进 args，
    # 于是 `--card 执行卡.md 正文.md` 会把「执行卡.md」当成待审正文（审错文件）。
    # 现在先把 --card/--trial 及其后继值剔除。
    _argv = sys.argv[1:]
    args = []
    _skip = False
    for _a in _argv:
        if _skip:
            _skip = False
            continue
        if _a in ("--card", "--trial"):
            _skip = True
            continue
        if _a.startswith("--"):
            continue
        args.append(_a)
    quiet = "--quiet" in sys.argv
    if not args:
        print("用法: python audit_delivery.py <文本> [--card 执行卡] [--trial 试读反馈] [--quiet]")
        return 2
    p = args[0]
    if not os.path.isfile(p):
        print("文件不存在:", p)
        return 2
    body = open(p, encoding="utf-8", errors="replace").read()

    card = None; trial = None
    if "--card" in sys.argv:
        i = sys.argv.index("--card")
        if i + 1 < len(sys.argv): card = sys.argv[i + 1]
    if "--trial" in sys.argv:
        i = sys.argv.index("--trial")
        if i + 1 < len(sys.argv): trial = sys.argv[i + 1]

    hard = [(lab, m.group(0)) for pat, lab in HARD for m in re.finditer(pat, body, re.M)]
    hints = [(lab, m.group(0)) for pat, lab in SKIP_HINTS for m in re.finditer(pat, body, re.M)]
    blocked, gate_msg, gate_complete = run_gate(p)
    art_tips = check_artifacts(card, trial, body)

    if hard:
        verdict = "FAIL"
    elif blocked or hints or art_tips or not gate_complete:
        # 闸门没真正跑完 = 有疑点（不能拿空结果报 PASS）
        verdict = "WARN"
    else:
        verdict = "PASS"

    if quiet:
        print("AUDIT:", verdict)
    else:
        print("=== 外部一键验收（不判朱雀分数）===")
        print("文件: %s | 汉字 %d | 段 %d" % (
            os.path.basename(p), han(body), len([x for x in body.split("\n\n") if x.strip()])))
        print("契约外泄 HARD:", len(hard))
        for lab, seg in hard[:10]:
            print("  [FAIL] %s -> %s" % (lab, seg[:46]))
        print("闸门:", gate_msg, "→", "BLOCK（仅提示，不作 FAIL：闸门会误杀合法写法）" if blocked
              else ("未跑全（见上）" if not gate_complete else "通过"))
        print("跳痕提示 WARN:", len(hints))
        for lab, seg in hints[:10]:
            print("  [WARN] %s -> %s" % (lab, seg[:40]))
        if art_tips:
            print("产物核对:", len(art_tips))
            for x in art_tips: print("  [WARN]", x)
        print("AUDIT:", verdict, "|", {
            "PASS": "形态合格；但注意：这不证明流程真的跑过",
            "WARN": "有疑点，建议核对或重跑",
            "FAIL": "明确不合格，应重跑",
        }[verdict])
        print("边界: 痕迹检查只能证伪、不能证明执行；真防跳过需宿主 hook 或落盘产物核对。")

    # 退出码三档：0=PASS，1=FAIL（明确不合格），2=WARN（有疑点，含「闸门没跑全」）。
    # 旧版 WARN 也返回 0，脚本化验收会把「有疑点」当通过。
    return {"PASS": 0, "WARN": 2, "FAIL": 1}[verdict]


if __name__ == "__main__":
    sys.exit(main())
