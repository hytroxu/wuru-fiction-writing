# -*- coding: utf-8 -*-
"""
跨 agent 通用的输出契约自检（v1.0）

用途：判定一次生成是否遵守 skill 的「流程执行、过程不外显」契约。
边界：**不判朱雀分数、不判「像不像人」**；只判流程产物是否漏进正文。
闸门结果只作参考报告，不作为「有没有执行」的证据——已知会误杀达标稿。

用法：
  python verify_output.py <文本文件>          # 详细报告（给用户排查用）
  python verify_output.py --gate <文本文件>   # 输出前自检：只打印 VERIFY: PASS/FAIL
退出码：0 = 契约通过；1 = 契约失败；2 = 用法/文件错误。
"""
import os, re, sys, json, subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))

# 明确的流程产物 / 元评论外泄 —— 命中即 FAIL
HARD = [
    (r"GATE_RESULT", "闸门结果外泄"),
    (r"CONTENT_JSON|PROSE_JSON|GATE_JSON", "脚本 JSON 外泄"),
    (r"落地执行卡|全章叙事架构决策表", "执行卡外泄"),
    (r"段卡|台词表|物件状态表|回退表", "段卡／附表外泄"),
    (r"试读反馈|回改留痕", "试读回改外泄"),
    (r"===\s*正文开始|===\s*正文结束", "正文标记外泄"),
    (r"\bWait\b", "英文自检语外泄"),
    (r"\bblocks\s*[:=]\s*\d", "闸门计数字段外泄"),
]

# v8.4.0（2026-11-19 审核验证）：以下中文词是**歧义词**——在叙述里是过程外泄，
# 在角色对白里是正常内容（科幻「系统自检」、人物说「改一下参数」）。
# 旧实现一律按 HARD 拦，导致合法正文被判契约失败、无法交付且只能改掉正常句子。
# 现在：只在**引号外**（叙述/括注）命中才判 HARD；引号内的对白不拦。
HARD_WORDS = [
    (r"修一下|改一下|见下|见上", "中文自检语（契约严禁）"),
    (r"自检|自查|复核一下", "自检声明（契约严禁）"),
]

QUOTE_SPAN = re.compile(r"\u201c[^\u201d]*\u201d|\u300c[^\u300d]*\u300d|\u300e[^\u300f]*\u300f|\"[^\"]*\"")


def mask_dialogue(t):
    """把引号内对白替换成等长占位符，位置与长度不变，便于只查叙述部分。"""
    return QUOTE_SPAN.sub(lambda m: "\u25cb" * len(m.group(0)), t)
# 可能误伤正文对话，只报 WARN
SOFT = [
    (r"^#{1,3}\s", "Markdown 标题"),
    (r"人工\s*\d+\s*%|AI率|疑似AI|严重AI", "检测分数字样"),
]


def han(t):
    return len(re.findall(r"[\u4e00-\u9fff]", t))


def main():
    args = [a for a in sys.argv[1:] if a not in ("--gate", "-g")]
    gate_mode = "--gate" in sys.argv[1:] or "-g" in sys.argv[1:]
    if not args:
        print("用法: python verify_output.py [--gate] <文本文件>")
        return 2
    p = args[0]
    if not os.path.isfile(p):
        print("文件不存在:", p)
        return 2
    t = open(p, encoding="utf-8", errors="replace").read()
    hard = [(lab, m.group(0)) for pat, lab in HARD for m in re.finditer(pat, t, re.M)]
    masked = mask_dialogue(t)
    hard += [(lab, m.group(0)) for pat, lab in HARD_WORDS for m in re.finditer(pat, masked, re.M)]
    soft = [(lab, m.group(0)) for pat, lab in SOFT for m in re.finditer(pat, t, re.M)]

    if gate_mode:
        print("VERIFY:", "FAIL" if hard else "PASS",
              ("hard=%d" % len(hard)) if hard else "")
        return 1 if hard else 0

    print("=== 输出契约自检（不判分数）===")
    print("文件: %s | 汉字 %d | 段 %d" % (
        os.path.basename(p), han(t), len([x for x in t.split("\n\n") if x.strip()])))
    print("HARD 命中:", len(hard))
    for lab, seg in hard[:12]:
        print("  [FAIL] %s -> %s" % (lab, seg[:44]))
    print("SOFT 命中:", len(soft))
    for lab, seg in soft[:12]:
        print("  [WARN] %s -> %s" % (lab, seg[:44]))

    print("--- 闸门参考（不作执行与否的证据）---")
    for name, prefix in (("content_gate.py", "CONTENT_JSON:"),
                         ("prose_guard.py", "PROSE_JSON:")):
        r = subprocess.run([sys.executable, os.path.join(ROOT, name), p],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        lines = [x for x in (r.stdout or "").splitlines() if x.startswith(prefix)]
        g = {}
        if lines:
            try:
                g = json.loads(lines[0].split(": ", 1)[1])
            except Exception:
                pass
        print("  %-17s blocks=%s" % (name, g.get("blocks")))

    verdict = "FAIL" if hard else "PASS"
    print("VERDICT:", verdict, "|", "流程产物外泄，建议重跑" if hard else "输出形态符合契约")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
