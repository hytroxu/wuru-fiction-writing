# -*- coding: utf-8 -*-
"""
跨 agent 通用交付闸门（v2.0 · 不依赖宿主 hook、不依赖任何宿主能力）

为什么是脚本而不是 hook：
  hook 只在特定宿主（WorkBuddy）生效，打包给别的 agent / 别的 AI 后完全消失；
  而且 hook 在对话层拦人，本身也不是"写作"该有的行为。本脚本把「输出前自检」升级成
  「完整交付验证」：任何 agent（Claude / GPT / DeepSeek / 本地模型 / 人肉操作）都能跑，
  只要跑不过，就不许把正文交给用户。

一次调用同时验证：
  ① 产物齐备
     - 创作模式（默认）：落地执行卡 + 正文 + 试读反馈
     - 改写模式（--rewrite）：原文 + 正文 + 诊断清单（不需要执行卡/试读）
  ② check_all.py 全链 PASS（基础可读 / 红线 / 散文 / 写法 / 架构表 / 试读 / 规模）
  ③ 输出契约 verify_output.py 无过程外泄（只查叙述，不误杀对白）
  ④ 稿件 sha256 与闸门绑定（闸门对当前正文重算，不认手写 GATE_RESULT）

全部通过才输出 READY: PASS —— agent 只有拿到这个才允许交付正文。

已知边界（诚实声明）：
- 每次对**当前正文**重跑闸门，所以「改正文→重跑」是合法流程、会 PASS；
  它防的是「跳过流程」与「手写凭证冒充」，不防「改完再走一遍流程」。
- 「回改是否真发生过」：创作模式有原文时才可核（GATE_RESULT.trial.rollback_evidence
  = original-compared），无原文时只是自我声明（self-claimed），请把它当警示。
- 把另一章的整套产物复制改名仍可 PASS。这属于蓄意造假，本脚本不检测，
  靠用户侧 audit_delivery.py 与内容审读取证。

用法：
  python deliver.py <正文文件>                 # 创作模式
  python deliver.py <正文文件> --rewrite       # 改写 / 去AI 模式
      可选：--diagnosis <诊断清单.md>  --orig <原文.md>  --json

退出码：0 = READY PASS（可交付）；2 = NOT READY（禁止交付）；1 = 用法/系统错误。
设计原则：fail-closed。任何环节异常、不可解析、缺产物 → NOT READY。
"""
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def setup_io():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def sha12(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:12]
    except OSError:
        return ""


def run(script, args):
    try:
        p = subprocess.run([sys.executable, os.path.join(ROOT, script)] + args,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
        return p, p.stdout or "", p.stderr or ""
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "", str(e)


def parse_json_line(out, prefix):
    for ln in (out or "").splitlines():
        if ln.startswith(prefix):
            try:
                return json.loads(ln.split(":", 1)[1].strip())
            except (ValueError, IndexError):
                return None
    return None


def verify(body_path, rewrite=False, diagnosis="", orig=""):
    problems = []
    evidence = {}

    if not os.path.isfile(body_path):
        return False, ["正文文件不存在：" + body_path], evidence

    fp = os.path.abspath(body_path)
    digest = sha12(fp)
    evidence["body_sha256_12"] = digest
    evidence["mode"] = "rewrite" if rewrite else "create"

    qdir = os.path.dirname(fp)
    workspace = os.path.dirname(os.path.dirname(qdir))
    stem = os.path.splitext(os.path.basename(fp))[0]

    # ---- ① 产物齐备（路径推导与 check_all.py 完全一致）----
    if not rewrite:
        ddir = os.path.join(workspace, "编辑产物", "设计")
        card = os.path.join(ddir, "落地执行卡-" + stem + ".md")
        trial = os.path.join(qdir, "试读反馈-" + stem + ".md")
        evidence["card"] = os.path.basename(card) if os.path.isfile(card) else None
        evidence["trial"] = os.path.basename(trial) if os.path.isfile(trial) else None
        if not os.path.isfile(card):
            problems.append("缺产物：落地执行卡-%s.md" % stem)
        if not os.path.isfile(trial):
            problems.append("缺产物：试读反馈-%s.md" % stem)
    else:
        cands = ["%s.原文.md" % stem, "原文-%s.md" % stem, "%s-原文.md" % stem, "%s.原稿.md" % stem]
        found = orig if orig and os.path.isfile(orig) else next(
            (os.path.join(qdir, c) for c in cands if os.path.isfile(os.path.join(qdir, c))), "")
        evidence["orig"] = os.path.basename(found) if found else None
        if not found:
            problems.append("改写模式缺原文：需 %s.原文.md（或 --orig）" % stem)
        if not diagnosis:
            auto = [os.path.join(qdir, n) for n in
                    ("诊断-%s.md" % stem, "%s.诊断.md" % stem, "缺陷清单-%s.md" % stem)]
            diagnosis = next((p for p in auto if os.path.isfile(p)), "")
        evidence["diagnosis"] = (os.path.basename(diagnosis)
                                 if diagnosis and os.path.isfile(diagnosis) else None)
        if not diagnosis or not os.path.isfile(diagnosis):
            problems.append("改写模式缺诊断清单：诊断-%s.md（或 --diagnosis）" % stem)

    # ---- ② 交付闸门 check_all.py 全链 ----
    gate_args = [fp, "--no-write-gate"]
    if rewrite:
        gate_args.append("--rewrite")
    if diagnosis:
        gate_args += ["--diagnosis", diagnosis]
    if orig:
        gate_args += ["--orig", orig]
    gate_proc, out, err = run("check_all.py", gate_args)
    if gate_proc is None:
        problems.append("交付闸门无法启动：" + err)
        gate = None
    else:
        gate = parse_json_line(out, "GATE_RESULT:")
        evidence["gate"] = gate
        if gate is None:
            problems.append("GATE_RESULT 无法解析（闸门退出码 %s）" % gate_proc.returncode)
        else:
            expected = [("verdict", "PASS"), ("deliverable", True), ("blocks", 0),
                        ("trial_ok", True), ("sha256", digest), ("file", fp)]
            if rewrite:
                expected.append(("mode", "rewrite"))
            for k, v in expected:
                if gate.get(k) != v:
                    problems.append("闸门字段 %s=%r（应为 %r）" % (k, gate.get(k), v))
            # 把闸门给出的具体原因带出来，否则 agent 只知道"不对"，不知道改哪里
            for m in (gate.get("missing") or [])[:6]:
                problems.append("闸门原因：" + str(m))

    # ---- ③ 输出契约：只查过程外泄（复用 verify_output 的实现）----
    vo_proc, vo_out, vo_err = run("verify_output.py", ["--gate", fp])
    if vo_proc is None or "VERIFY: PASS" not in vo_out:
        problems.append("输出契约失败：过程字样漏进正文（或叙述里出现自检语）")
        evidence["contract"] = "FAIL"
    else:
        evidence["contract"] = "PASS"

    return (not problems), problems, evidence


def main():
    setup_io()
    argv = sys.argv[1:]
    as_json = "--json" in argv
    rewrite = "--rewrite" in argv
    files, opts = [], {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--rewrite", "--json"):
            i += 1
            continue
        if a in ("--diagnosis", "--orig") and i + 1 < len(argv):
            opts[a] = argv[i + 1]
            i += 2
            continue
        files.append(a)
        i += 1

    if not files:
        print("用法: python deliver.py <正文文件> [--rewrite] [--diagnosis 诊断.md] [--orig 原文.md] [--json]")
        return 1

    ok, problems, evidence = verify(files[0], rewrite,
                                    opts.get("--diagnosis", ""), opts.get("--orig", ""))

    if as_json:
        print(json.dumps({"ready": ok, "problems": problems, "evidence": evidence},
                         ensure_ascii=False))
    else:
        if ok:
            mode = "改写" if rewrite else "创作"
            print("READY: PASS — [%s模式] 产物齐备 / 闸门全绿 / 输出契约干净 / 稿件哈希已绑定" % mode)
            # v9.10.0：账册 / 名册 / 本子 / 日记类装置提示（只提示，不影响 READY）
            _diag = [str(d) for d in ((evidence.get("gate") or {}).get("shape_diagnostics") or [])
                     if str(d).startswith("[账册装置]")]
            if _diag:
                print("提示（不影响交付）：正文有账册式装置，容易写成逐项流水——回看能否只写一个动作：")
                for d in _diag[:4]:
                    print("  · " + d.replace("[账册装置] ", ""))
        else:
            print("NOT READY — 禁止交付，须先修复以下问题：")
            for p in problems:
                print("  ● " + p)
            print("提示：本脚本不需要 hook，任何 agent 都能跑；跳过流程直接写正文 → 此处必然 NOT READY。")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
