# -*- coding: utf-8 -*-
# 唯一交付闸门（v9.17.0 · 无 hook · 流程真实性 · 创作/改写双模式 · 卡内情绪曲线 · 书级防偏七道）
# v8.3.0 架构变更：形态规则（4 红线 / P1P2P3 / 写法底线）全部降级为 DIAG 诊断，
#   不再计入 blocks、不再阻断交付。它们可被模型照着凑、会误杀真人稿与达标稿。
#   本闸门现在只强制「流程有没有真的跑」——这是机器可客观验证、模型无法靠凑句子伪造的：
#     · 3 样产物落盘（执行卡 / 正文 / 试读反馈）
#     · 执行卡含叙事架构决策表、声明执行模型 / 风格锚 / 三遍痕迹
#     · 试读反馈有真实回改（引文可回溯 + 正文 hash 变化）
#     · 基础可读性（novel_gate：非空 / 分段）
# v8.3.1 变更：骨架层四件套 + 设计层 7 份设计文件改为「仅长篇开书/宏大设定」强制。
#   单章/短篇/创意片段免除——避免"随便写段创意被迫造 11 份文件"。
#   规模由执行卡「任务规模：」声明或 CLI --grand/--short 判定，默认单章。
#   形态诊断仍随 GATE_RESULT 输出（shape_diagnostics 字段），供作者参考，不影响裁定。
import argparse
import hashlib
import io
import json
import os
import re
import difflib
import subprocess
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
QUOTE_RE = re.compile(r"[\u201c\"\u300c\u300e]([^\u201d\"\u300d\u300f]{2,})[\u201d\"\u300d\u300f]")
PLACEHOLDER = {"", "-", "--", "---", "\u2014", "\u2713", "\u65e0", "N/A", "n/a", "\u5f85\u8865", "\u7565"}


def setup_io():
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def read_text(path):
    try:
        with io.open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def run_script(name, args):
    cmd = [sys.executable, os.path.join(HERE, name)] + args
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=8)
        return p.stdout or "", p.stderr or "", p.returncode
    except Exception as e:
        return "", "[调用 %s 失败: %s]" % (name, e), 1


def json_line(output, prefix):
    lines = [ln for ln in output.splitlines() if ln.startswith(prefix)]
    if len(lines) != 1:
        return None
    try:
        return json.loads(lines[0].split(":", 1)[1].strip())
    except ValueError:
        return None


def table_rows(text, keyword):
    # 按 markdown 分隔行定位数据行，表头与 |---| 都不算
    # 修复（2026-11-17）：旧实现用「keyword in ln」找定位行，
    # 于是正文里任何一句提到「回改留痕」的话（如"下面 3 条回改留痕都是真实回改"）
    # 都会被当成表头 → 定位到错误位置 → 解析出 0 行数据 → 闸门永远判「缺真实回改」。
    # 现在只认**标题行**（# 开头的行）里含 keyword 的那一行；找不到再退回全文首个含 keyword 的行。
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("#") and keyword in s:
            start = i + 1
            break
    if start is None:
        start = next((i + 1 for i, ln in enumerate(lines) if keyword in ln), None)
    if start is None:
        return []
    raw = []
    for ln in lines[start:]:
        s = ln.strip()
        if s.startswith("## "):
            break
        if s.startswith("|"):
            raw.append(s)
    sep = next((i for i, ln in enumerate(raw)
                if all(set(c.strip()) <= set("-: ") for c in ln.strip("|").split("|"))), None)
    if sep is not None:
        raw = raw[sep + 1:]
    elif raw:
        raw = raw[1:]
    return [[c.strip() for c in ln.strip("|").split("|")] for ln in raw]


def clean_cell(s):
    m = QUOTE_RE.search(s)
    if m:
        return m.group(1).strip()
    return s.strip("\u300c\u300d\u201c\u201d\"<>\u3001 ")


def check_style_anchor(card_text, workspace):
    """风格锚字段检查（v8.2.3 新增 · 防跳过）。
    SKILL.md〈一〉第 2 步要求读风格锚。执行卡卡首必须声明本轮风格锚情况。
    「本轮无风格锚」也算通过——诚实声明即可，不许编一个。
    若工作区里实际存在风格锚文件但卡里没声明 → 进 missing（MISSING，挡交付；不进 blocks）。
    """
    import re as _re
    # 修复（2026-11-19 审核验证）：旧正则 `风格锚[：:]` 不认 `- **风格锚**：…` 粗体写法。
    # SKILL.md 自己示范的就是粗体（`- **任务规模**：长篇开书`），agent 照文档写 → 明明声明了却判
    # 「未声明」→ MISSING → 拒绝交付，且报错信息误导。现在与 check_task_scale 一致，
    # 允许 `**` / 空白 出现在字段名与冒号之间。
    m = _re.search(r"风格锚\s*\**\s*[：:]\s*\**\s*(.+)", card_text)
    if m:
        val = m.group(1).strip().strip("*").strip()
        if "无风格锚" in val or "没有风格锚" in val or val in ("无", ""):
            return True, "本轮无风格锚（已诚实声明）"
        return True, "风格锚: " + val[:60]
    # 卡里没声明 → 检查工作区里有没有实际的风格锚文件
    anchor_paths = [
        os.path.join(workspace, "编辑产物", "风格锚.md"),
        os.path.join(workspace, "编辑产物", "风格锚.txt"),
    ]
    has_anchor_file = any(os.path.isfile(p) for p in anchor_paths)
    if has_anchor_file:
        return False, "工作区存在风格锚文件但执行卡未声明本轮风格锚"
    return True, "无风格锚文件，卡内也未声明（正常）"


def check_pass_trace(card_text):
    """三遍流程痕迹检查（v8.2.3 新增 · 防跳过）。
    SKILL.md〈〇〉声明三遍流程（架构→话语→风格）为强制。
    执行卡卡首必须声明第 2 遍与第 3 遍的确认情况。
    第 1 遍由 has_arch_table() 已覆盖。
    不进 blocks，但进 missing → 裁定 MISSING（不声明即挡交付）——话语流/风格校准虽是过程判断，
    机器验不了质量，但能验「有没有声明做过」，所以按流程真实性处理（与 SKILL〈五〉卡首 4 项表一致）。
    """
    issues = []
    if "第2遍" not in card_text and "第二遍" not in card_text and "话语流" not in card_text:
        issues.append("执行卡未声明第2遍（话语流）确认")
    if "第3遍" not in card_text and "第三遍" not in card_text and "风格校准" not in card_text:
        issues.append("执行卡未声明第3遍（风格校准）确认")
    return issues


def check_model_identity(args, card_text):
    """执行模型身份检查（v8.2.3 新增 · 防跳过）。
    SKILL.md〈〇〉要求动笔前确认执行模型身份。
    通过 --model 参数传入或从执行卡读取；两者都无 → 进 missing（MISSING，挡交付）。
    """
    model = getattr(args, "model", "")
    if not model:
        # 尝试从执行卡里读
        import re as _re
        # 修复（2026-11-19 审核验证）：兼容 `- **执行模型**：xxx` 粗体写法（旧正则只认纯文本，
        # 卡里写了粗体 → 判「未声明执行模型身份」→ MISSING 拒绝交付）。
        m = _re.search(r"执行模型\s*\**\s*[：:]\s*\**\s*(.+)", card_text)
        if m:
            model = m.group(1).strip().strip("*").strip()
    if not model:
        return "none", "未声明执行模型身份（--model 参数或执行卡「执行模型：」字段）"
    return model, ""


def check_task_scale(args, card_text):
    """任务规模判定（v8.3.1 新增 · 宏大设定触发开关）。
    骨架层/设计层产物只对「长篇开书 / 宏大设定」强制；单章/短篇/创意片段免除。
    SKILL.md〈〇之前〉6 条识别清单命中任意 2 条即属宏大设定；但代码看不到用户原始
    prompt，故以执行卡的显式声明为准：
      - 执行卡含「任务规模：长篇开书 / 宏大设定 / 全书」或命中 ≥2 条识别清单特征 → grand
      - 执行卡含「任务规模：单章 / 短篇 / 创意片段」→ short
      - 无声明 → 默认 short（普通单章，不强制骨架/设计层）
    CLI 覆盖优先级最高：--grand 强制 grand，--short 强制 short。
    返回 (is_grand: bool, reason: str)。
    """
    # ① CLI 显式覆盖
    if getattr(args, "grand", False):
        return True, "CLI --grand 显式指定长篇"
    if getattr(args, "short", False):
        return False, "CLI --short 显式指定单章"

    if not card_text:
        return False, "无执行卡，默认单章（不强制骨架/设计层）"

    # ② 执行卡显式声明（最高可信）
    # 兼容执行卡里 **任务规模**：xxx 的粗体写法（** 与冒号之间可有任意标记）
    m = re.search(r"任务规模\s*\**\s*[：:]\s*\**\s*(长篇开书|宏大设定|全书|长篇|单章|短篇|创意片段|单章故事)", card_text)
    if m:
        v = m.group(1)
        if v in ("长篇开书", "宏大设定", "全书", "长篇"):
            return True, "执行卡声明任务规模=%s" % v
        return False, "执行卡声明任务规模=%s" % v

    # ③ v8.4.0 变更（2026-11-19 审核验证）：**删除启发式兜底**。
    # 旧实现无声明时扫「开书 / 卷纲 / 支线」等字样，命中 ≥2 条就判 grand → 单章卡里只要写了
    # 「承接卷纲第 3 节，开书第一章」这类正常交代，就被要求交齐 11 份产物并 BLOCK。
    # 这与 SKILL.md「识别不了默认按单章」直接相反。现在：无声明一律按单章，
    # 需要长篇强制力时由用户在卡里写「任务规模：长篇开书」或用 --grand 显式指定。
    return False, ("未声明任务规模 → 默认单章（长篇请写「任务规模：长篇开书」或加 --grand）")


def check_diagnosis_before_rewrite(args, body_path):
    """先诊断后改写检查（v8.2.3 新增 · 防跳过）。
    SKILL.md〈〇〉要求改写前先出缺陷清单。
    通过 --diagnosis 参数传入诊断文件路径；缺则进 missing（MISSING，挡交付）。
    """
    diag = getattr(args, "diagnosis", "")
    if not diag:
        return False, "改写任务未声明诊断文件（--diagnosis 参数）"
    if not os.path.isfile(diag):
        return False, "诊断文件不存在: " + diag
    return True, ""


def check_skeleton_layer(workspace):
    """故事骨架层产物检查（v8.2.6 · 强制 BLOCK）。
    SKILL.md〈四〉4.2 节：命中宏大设定触发条件时，以下四项缺一不可——
    ① 卷纲/ ② 子系统/ ③ 支线/ ④ 根目录 <总案>.md。
    任一缺失 → BLOCK，不交付。
    理由：v8.2.5 把本检查降级为 WARN 是错误设计——「完全没跑」和「跑了一半」
    都是执行不到位，agent 会自然停在最小规格。产物量级是可机器验证的属性。
    """
    missing_parts = []

    # ① 卷纲/
    juangan = os.path.join(workspace, "卷纲")
    juangan_found = os.path.isdir(juangan) and any(
        fn.endswith(".md") for fn in os.listdir(juangan)
    ) if os.path.isdir(juangan) else False
    if not juangan_found:
        missing_parts.append("卷纲/")

    # ② 子系统/
    zixi = os.path.join(workspace, "子系统")
    zixi_found = os.path.isdir(zixi) and any(
        fn.endswith(".md") for fn in os.listdir(zixi)
    ) if os.path.isdir(zixi) else False
    if not zixi_found:
        missing_parts.append("子系统/")

    # ③ 支线/
    zhixian = os.path.join(workspace, "支线")
    zhixian_found = os.path.isdir(zhixian) and any(
        fn.endswith(".md") for fn in os.listdir(zhixian)
    ) if os.path.isdir(zhixian) else False
    if not zhixian_found:
        missing_parts.append("支线/")

    # ④ 根目录 <总案>.md（文件名含「总案」即可，不限定具体文件名）
    zongan_found = False
    for fn in os.listdir(workspace):
        fp = os.path.join(workspace, fn)
        if os.path.isfile(fp) and fn.endswith(".md") and "总案" in fn:
            zongan_found = True
            break
    if not zongan_found:
        missing_parts.append("总案.md")

    if not missing_parts:
        return True, "骨架层四件套齐备（卷纲/子系统/支线/总案）"

    return False, "骨架层产物缺失: " + ", ".join(missing_parts) + \
        "。命中宏大设定触发条件时这四项缺一不可（SKILL.md〈四〉4.2），不得以「可选」绕过"


def count_table_rows(text, header_keywords=None, min_cols=3):
    """Count data rows in markdown tables whose header contains any of header_keywords.
    Returns (row_count, col_count_of_first_table)."""
    if header_keywords is None:
        header_keywords = ["章", "段", "句序", "级别", "类型", "类", "型", "维度", "编号", "项"]
    in_table = False
    rows = 0
    cols = 0
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and any(h in s for h in header_keywords) and not in_table:
            in_table = True
            cols = len([c for c in s.split("|") if c.strip()])
            continue
        if in_table and s.startswith("|"):
            if set(s) <= set("|-: "):
                continue
            rows += 1
        elif in_table and not s.startswith("|"):
            in_table = False
    return rows, cols


# ---- v8.2.8 深度检查函数（每文件 6 项可计数指标）----
# 设计原则：测实体密度与字段完整度，不测文笔。
# 禁止项检查只对「正文描述」中出现的禁止模式报警，
# 不对「禁止清单」（列出不该写的东西）中出现的词汇报警。

def _outside_prohibition(text, phrase):
    """Check if a phrase appears in a story-design context (not in an avoidance context).
    Returns True if the phrase is found in a context that describes the STORY,
    not in a context that describes what to AVOID.
    Avoidance contexts include: 验收 lines, lines with 没有/禁止/不许/不得/禁用,
    and lines in sections titled 禁止/禁用."""
    lines = text.splitlines()
    in_prohibit_section = False
    for line in lines:
        s = line.strip()
        # Track prohibition sections by heading
        if s.startswith("##") or s.startswith("###"):
            in_prohibit_section = any(kw in s for kw in ["禁止", "禁用", "不许"])
            continue
        if phrase not in s:
            continue
        # Skip if in a prohibition section
        if in_prohibit_section:
            continue
        # Skip if the line itself is an avoidance statement
        if any(kw in s for kw in ["验收", "没有", "禁止", "不许", "不得", "禁用"]):
            continue
        return True
    return False


def check_character_depth(text, fn):
    """D1-1 ~ D1-6: 人物关系图深度检查。"""
    issues = []

    # D1-1: 命名角色总数 ≥8（S≥3 / A≥3 / B≥2）
    tier_counts = {}
    for tier in ["S 级", "A 级", "B 级", "S级", "A级", "B级"]:
        idx = text.find(tier)
        if idx >= 0:
            section = text[idx:idx + 2000]
            # Count **Name** patterns in this section
            names = set(re.findall(r'\*\*(.+?)\*\*', section))
            # Also count table rows with names
            rows, _ = count_table_rows(section, header_keywords=["人物", "角色", "名称", "人物"])
            tier_counts[tier] = max(len(names), rows)
    total = sum(tier_counts.values())
    if total < 8:
        issues.append("D1-1 角色总数不足（需 ≥8 人，实际 %d）" % total)

    s_count = tier_counts.get("S 级", tier_counts.get("S级", 0))
    a_count = tier_counts.get("A 级", tier_counts.get("A级", 0))
    b_count = tier_counts.get("B 级", tier_counts.get("B级", 0))
    if s_count < 3:
        issues.append("D1-1 S 级角色不足（需 ≥3，实际 %d）" % s_count)
    if a_count < 3:
        issues.append("D1-1 A 级角色不足（需 ≥3，实际 %d）" % a_count)
    if b_count < 2:
        issues.append("D1-1 B 级角色不足（需 ≥2，实际 %d）" % b_count)

    # D1-2: 主角字段完整度 5/5（在整个文件中搜索，不限 S 级段落）
    prot_fields = ["欲望", "恐惧", "错误信念", "底线", "弧光"]
    for field in prot_fields:
        if field not in text:
            issues.append("D1-2 主角缺字段「%s】" % field)

    # D1-3: ≥5 个配角，每个有 5 字段
    supp_count = a_count + b_count
    if supp_count < 5:
        issues.append("D1-3 配角数量不足（需 ≥5，实际 %d）" % supp_count)
    for tier_key in ["A 级", "B 级", "A级", "B级"]:
        idx = text.find(tier_key)
        if idx >= 0:
            tier_section = text[idx:idx + 2000]
            for field in ["欲望", "恐惧", "错误信念", "底线", "信息差"]:
                if field not in tier_section:
                    issues.append("D1-3 %s 级缺字段「%s」" % (tier_key, field))

    # D1-4: 关系矩阵 ≥3 行 × 5 列
    rel_rows, rel_cols = count_table_rows(text, header_keywords=["关系", "角色", "人物"])
    if rel_rows < 3:
        issues.append("D1-4 关系矩阵行数不足（需 ≥3 行，实际 %d）" % rel_rows)
    if rel_cols < 5:
        issues.append("D1-4 关系矩阵列数不足（需 ≥5 列，实际 %d）" % rel_cols)

    # D1-5: 弧光可验证性——必须含「拿掉金手指后弧光仍成立」的显式验证
    if "拿掉金手指" not in text:
        issues.append("D1-5 缺「拿掉金手指后弧光仍成立」的显式验证")
    elif "仍成立" not in text and "依然成立" not in text:
        issues.append("D1-5 弧光可验证性表述不完整（缺「仍成立」判断）")

    return issues


def check_antagonist_depth(text, fn):
    """D2-1 ~ D2-5: 反派分级深度检查。"""
    issues = []

    # D2-1: S/A/B/C 四级齐全（B/C 级可合并，「B/C 级」视为 B 和 C 同时存在）
    has_S = any(p in text for p in ["S 级", "S级"])
    has_A = any(p in text for p in ["A 级", "A级"])
    has_B = any(p in text for p in ["B 级", "B级", "B/C 级", "B/C级"])
    has_C = any(p in text for p in ["C 级", "C级", "B/C 级", "B/C级"])
    for level_name, level_present in [("S", has_S), ("A", has_A), ("B", has_B), ("C", has_C)]:
        if not level_present:
            issues.append("D2-1 缺分级层级「%s 级」" % level_name)

    # D2-2: 反派/阻力总数 ≥4
    ant_count = 0
    for tier in ["S 级", "A 级", "B/C 级", "B 级", "C 级", "S级", "A级", "B/C级", "B级", "C级"]:
        idx = text.find(tier)
        if idx >= 0:
            section = text[idx:idx + 2000]
            names = set(re.findall(r'\*\*(.+?)\*\*', section))
            ant_count += len(names)
    if ant_count < 4:
        issues.append("D2-2 反派/阻力总数不足（需 ≥4，实际 %d）" % ant_count)

    # D2-3: 每个反派 6 字段
    ant_fields = ["欲望", "自认的正当性", "驳不倒", "资源", "底线", "信息差"]
    for field in ant_fields:
        if field not in text:
            issues.append("D2-3 缺反派字段「%s」" % field)

    # D2-4: ≥1 非人阻力
    nonhuman_keywords = ["非人", "系统惯性", "制度", "环境", "不作为", "惯性"]
    if not any(kw in text for kw in nonhuman_keywords):
        issues.append("D2-4 缺非人阻力（系统/制度/环境/不作为）")

    # D2-5: 禁止项——只在非禁止语境中报警
    forbidden = ["为坏而坏", "智商突然掉线", "反派自曝计划"]
    for fw in forbidden:
        if _outside_prohibition(text, fw):
            issues.append("D2-5 非禁止语境出现「%s」" % fw)

    return issues


def check_conflict_depth(text, fn):
    """D3-1 ~ D3-5: 冲突分级深度检查。"""
    issues = []

    # D3-1: 3×3 交叉矩阵 ≥7 格有内容
    # Find the cross table section (heading contains 「交叉表」)
    cross_section = ""
    idx = text.find("交叉表")
    if idx >= 0:
        cross_section = text[idx:idx + 1500]
    if not cross_section:
        issues.append("D3-1 缺交叉表")
    else:
        filled_cells = 0
        in_table = False
        for line in cross_section.splitlines():
            s = line.strip()
            if s.startswith("|") and not in_table:
                in_table = True
                continue
            if in_table and s.startswith("|"):
                if set(s) <= set("|-: "):
                    continue
                cells = [c.strip() for c in s.split("|")]
                # Count content cells (skip edge empties and "—" placeholders)
                for cell in cells:
                    if cell and cell not in ("", "—", "—", "—"):
                        filled_cells += 1
            elif in_table and not s.startswith("|"):
                in_table = False
        # Subtract row labels (one per data row) — each row has a label like 场景级/章级/卷级
        # Count data rows to subtract
        data_rows = 0
        in_table2 = False
        for line in cross_section.splitlines():
            s = line.strip()
            if s.startswith("|") and not in_table2:
                in_table2 = True
                continue
            if in_table2 and s.startswith("|"):
                if set(s) <= set("|-: "):
                    continue
                data_rows += 1
            elif in_table2 and not s.startswith("|"):
                in_table2 = False
        content_cells = filled_cells - data_rows  # subtract row labels
        if content_cells < 7:
            issues.append("D3-1 交叉矩阵内容格不足（需 ≥7，实际 %d）" % content_cells)

    # D3-2: 每格 4 字段
    conflict_fields = ["触发事件", "升压动作", "释放方式", "对应章"]
    for field in conflict_fields:
        if field not in text:
            issues.append("D3-2 缺字段「%s」" % field)

    # D3-3: 终极冲突唯一性——全文出现 2-10 次为正常（交叉表+逐章落位表+验收）
    ultimate_count = text.count("终极")
    if ultimate_count < 2:
        issues.append("D3-3 终极冲突未出现")
    if ultimate_count > 15:
        issues.append("D3-3 终极冲突出现次数过多（需 ≤15，实际 %d）" % ultimate_count)

    # D3-4: ≥3 个升级阶段——检查是否有明确的阶段标记
    stage_patterns = ["第一阶段", "第二阶段", "第三阶段", "阶段一", "阶段二", "阶段三",
                      "场景级", "章级", "卷级"]
    stage_count = sum(1 for p in stage_patterns if p in text)
    if stage_count < 3:
        issues.append("D3-4 升级阶段标记不足（需 ≥3，实际 %d）" % stage_count)

    # D3-5: 禁止项——只在非禁止语境中报警
    forbidden = ["冲突只靠误会", "升级靠新反派空降"]
    for fw in forbidden:
        if _outside_prohibition(text, fw):
            issues.append("D3-5 非禁止语境出现「%s」" % fw)

    return issues


def check_expectation_depth(text, fn):
    """D4-1 ~ D4-5: 读者期待元素深度检查。"""
    issues = []

    # D4-1: 四类齐全，每类 ≥3 条
    categories = {
        "悬念型": ["S1", "S2", "S3", "S4", "S5"],
        "爽点型": ["P1", "P2", "P3", "P4", "P5"],
        "关系型": ["R1", "R2", "R3", "R4", "R5"],
        "设定型": ["D1", "D2", "D3", "D4", "D5"],
    }
    for cat, markers in categories.items():
        count = sum(1 for m in markers if m in text)
        if count < 3:
            issues.append("D4-1 %s 不足（需 ≥3 条，实际 %d）" % (cat, count))

    # D4-2: 每条 3 字段
    exp_fields = ["埋设章", "回收章", "回收方式"]
    for field in exp_fields:
        if field not in text:
            issues.append("D4-2 缺字段「%s」" % field)

    # D4-3: 100% 有回收章——检查表头含「回收章」且表格有 ≥3 行数据
    recovery_rows, _ = count_table_rows(text, header_keywords=["回收章", "埋设章"])
    if recovery_rows < 3:
        issues.append("D4-3 含回收章的表格行数不足（需 ≥3，实际 %d）" % recovery_rows)

    # D4-4: 埋设章覆盖 ≥3 个不同章号
    chapter_numbers = set()
    for line in text.splitlines():
        matches = re.findall(r'第\s*(\d+)\s*章', line)
        for m in matches:
            chapter_numbers.add(int(m))
        if "埋设" in line or "回收" in line:
            matches = re.findall(r'(\d+)', line)
            for m in matches:
                n = int(m)
                if 1 <= n <= 99:
                    chapter_numbers.add(n)
    if len(chapter_numbers) < 3:
        issues.append("D4-4 埋设章覆盖章号不足（需 ≥3，实际 %d）" % len(chapter_numbers))

    # D4-5: 禁止项——只在非禁止语境中报警
    forbidden = ["只埋不收", "为吊胃口强行延期"]
    for fw in forbidden:
        if _outside_prohibition(text, fw):
            issues.append("D4-5 非禁止语境出现「%s」" % fw)

    return issues


def check_worldbuild_depth(text, fn):
    """D5-1 ~ D5-6: 时代世界观深度检查。"""
    issues = []

    # D5-1: 时间精度——必须有年份/纪年模式
    if not re.search(r'\d{3,4}\s*年', text) and not re.search(r'落历', text):
        issues.append("D5-1 时间精度不足（需精确到年代）")

    # D5-2: 地域精度——必须有地名
    if not re.search(r'[一-龥]{2,4}[市城]', text) and "新" not in text:
        issues.append("D5-2 地域精度不足（需精确到城市/区域）")

    # D5-3: ≥3 个社会阶层
    class_keywords = ["阶层", "阶级", "群体", "等级", "层级"]
    class_count = sum(1 for kw in class_keywords if kw in text)
    if class_count < 1:
        issues.append("D5-3 缺社会阶层描述")

    # D5-4: 可用清单——存在 ≥8 项 / 不存在 ≥4 项
    exist_items = 0
    nonexist_items = 0
    in_exist = False
    in_nonexist = False
    for line in text.splitlines():
        s = line.strip()
        if "存在" in s and "不存在" not in s:
            in_exist = True
            in_nonexist = False
            continue
        if "不存在" in s:
            in_nonexist = True
            in_exist = False
            continue
        if in_exist and (s.startswith("-") or s.startswith("*")):
            exist_items += 1
        if in_nonexist and (s.startswith("-") or s.startswith("*")):
            nonexist_items += 1
    if exist_items < 8:
        issues.append("D5-4 存在清单条目不足（需 ≥8，实际 %d）" % exist_items)
    if nonexist_items < 4:
        issues.append("D5-4 不存在清单条目不足（需 ≥4，实际 %d）" % nonexist_items)

    # D5-5: 金手指 4 字段（v8.2.10 起去掉「代价」字段——禁止代价类设计）
    gf_fields = ["门槛", "上限", "知情", "触发条件"]
    for field in gf_fields:
        if field not in text:
            issues.append("D5-5 金手指缺字段「%s」" % field)

    # D5-6: 逐章校验表 ≥3 章
    check_rows, _ = count_table_rows(text, header_keywords=["章", "实体", "物件", "是否合规"])
    if check_rows < 3:
        issues.append("D5-6 逐章校验表行数不足（需 ≥3，实际 %d）" % check_rows)

    return issues


def check_style_depth(text, fn):
    """D6-1 ~ D6-6: 文风文笔深度检查。"""
    issues = []

    # D6-1: 人称与视角明确声明
    if "第三人称" not in text and "第一人称" not in text:
        issues.append("D6-1 缺人称声明")
    if "贴身" not in text and "半贴身" not in text and "俯视" not in text:
        issues.append("D6-1 缺视角距离声明")
    if _outside_prohibition(text, "偶尔俯拍"):
        issues.append("D6-1 视角距离为模糊表述「偶尔俯拍」")

    # D6-2: ≥4 种感官通道
    senses = ["视觉", "听觉", "触觉", "嗅觉", "体感"]
    sense_count = sum(1 for s in senses if s in text)
    if sense_count < 4:
        issues.append("D6-2 感官通道不足（需 ≥4，实际 %d）" % sense_count)

    # D6-3: 轮换规则
    if "轮换" not in text and "不许同" not in text:
        issues.append("D6-3 缺轮换规则")

    # D6-4: ≥3 对允许/禁止收束配对
    allowed_endings = ["动作收束", "悬念收束", "感官收束", "对话收束"]
    forbidden_endings = ["心理收束", "总结收束", "说明收束", "环境收束"]
    allow_count = sum(1 for e in allowed_endings if e in text)
    forbid_count = sum(1 for e in forbidden_endings if e in text)
    if allow_count < 3:
        issues.append("D6-4 允许收束姿势不足（需 ≥3，实际 %d）" % allow_count)
    if forbid_count < 3:
        issues.append("D6-4 禁止收束姿势不足（需 ≥3，实际 %d）" % forbid_count)

    # D6-5: ≥10 条禁用清单
    forbid_lines = [ln for ln in text.splitlines() if "不许" in ln or "禁止" in ln or "不得" in ln]
    if len(forbid_lines) < 10:
        issues.append("D6-5 禁用清单条目不足（需 ≥10，实际 %d）" % len(forbid_lines))

    # D6-6: 逐章落位表 ≥3 章
    style_rows, _ = count_table_rows(text, header_keywords=["章", "视角", "感官", "收束"])
    if style_rows < 3:
        issues.append("D6-6 逐章落位表行数不足（需 ≥3，实际 %d）" % style_rows)

    return issues


def check_golden_depth(text, fn):
    """D7-1 ~ D7-6: 黄金三章深度检查。"""
    issues = []

    # D7-1: 每章 5 要素
    chapters = ["第 1 章", "第 2 章", "第 3 章", "第1章", "第2章", "第3章"]
    elements = ["钩子", "违反读者预期", "未决选择", "第一个闭环", "抛出的更大问题"]
    for ch in chapters:
        idx = text.find(ch)
        if idx < 0:
            continue
        section = text[idx:idx + 1500]
        for elem in elements:
            if elem not in section:
                issues.append("D7-1 %s 缺要素「%s」" % (ch, elem))

    # D7-2: 逐句表 ≥8 句
    sentence_rows, _ = count_table_rows(text, header_keywords=["句子", "干了什么", "删掉"])
    if sentence_rows < 8:
        issues.append("D7-2 逐句表行数不足（需 ≥8，实际 %d）" % sentence_rows)

    # D7-3: 逐句质量——不得有「说不清干了什么」
    bad_patterns = ["说不清干了什么", "作用不明", "可有可无"]
    for bp in bad_patterns:
        if _outside_prohibition(text, bp):
            issues.append("D7-3 逐句表含低质量行「%s」" % bp)

    # D7-4: 钩子多样性——三章钩子类型不重复
    hooks = []
    for ch in chapters:
        idx = text.find(ch)
        if idx >= 0:
            section = text[idx:idx + 1000]
            for line in section.splitlines():
                if "钩子" in line and "|" in line:
                    hooks.append(line.strip())
                    break
    if len(hooks) >= 2 and len(set(hooks)) < len(hooks):
        issues.append("D7-4 三章钩子类型重复")

    # D7-5: 前 500 字「他想」类 ≤2 处——只在逐句表中计数
    # Find the 逐句表 section
    sentence_section = ""
    idx7 = text.find("前 500 字逐句表")
    if idx7 < 0:
        idx7 = text.find("逐句表")
    if idx7 >= 0:
        sentence_section = text[idx7:idx7 + 2000]
    think_words = ["他想", "他知道", "他感到", "他觉得"]
    think_count = 0
    for tw in think_words:
        think_count += sentence_section.count(tw)
    if think_count > 2:
        issues.append("D7-5 前 500 字心理动词过多（需 ≤2，实际 %d）" % think_count)

    # D7-6: 禁止项——只在非禁止语境中报警
    forbidden = ["静态景物", "设定说明", "回忆插入"]
    for fw in forbidden:
        if _outside_prohibition(text, fw):
            issues.append("D7-6 非禁止语境出现「%s」" % fw)

    return issues


def _count_active(text, kw):
    """统计关键词在「非禁止语境」的出现次数。
    验收行里的『不得出现 X』『X 零命中』不算 X 被实际使用。
    """
    skip = ["禁止", "不许", "不得", "禁用", "零命中", "作废", "命中即 BLOCK"]
    n = 0
    for line in text.splitlines():
        s = line.strip()
        if any(x in s for x in skip):
            continue
        n += s.count(kw)
    return n


EXTENDED_SPECS = {
    # 时代世界观的 v9.2.0 扩展：经济 / 政治 / 权谋接口（D5-7~9）
    "时代世界观": {
        "any": [("经济维度 D5-7", ["货币", "物价", "稀缺", "交易", "谁付得起"], 3),
                ("政治维度 D5-8", ["决策", "执行", "合法性", "被排除"], 2)],
        "min_hits": [("权谋接口 D5-9", "信息差", 1)],
    },
    "五线总图": {
        "all_active": [("五线齐全 D8-1", ["主角表现线", "人物线", "情绪牵引线", "故事终局", "主角终局", "成长线"])],
        "any": [("三进阶 D8-3", ["主角进阶", "故事进阶", "情绪进阶"], 3),
                ("线交汇 D8-4", ["交汇", "咬合"], 1)],
        "min_rows": 15,
    },
    "爽点差异化": {
        "any": [("爽点类型 D9-1", ["打脸", "逆袭", "暴富", "身份", "护短", "收服", "揭秘", "反杀"], 4),
                ("差异说明 D9-3", ["区别", "不同"], 1)],
        "all_active": [("爽点四字段 D9-2", ["压抑", "蓄势", "释放", "围观"])],
        "all_anywhere": [("防疲劳规则 D9-5", ["同型", "替代"])],
        "min_hits": [("叠加验证 D9-4", "叠加", 2)],
        "min_rows": 4,
    },
    "势力格局": {
        "all_active": [("势力三字段 D10-2", ["筹码", "软肋", "欲望", "信息差"])],
        "any": [("类别覆盖 D10-3", ["外部", "内部", "制度", "非正式"], 2),
                ("经济政治接口 D10-5", ["货币", "权力"], 1)],
        "min_rows": 3,
    },
    "能力境界": {
        "all_active": [("境界字段 D11-1/2", ["门槛", "上限", "谁知情", "可见"])],
        "any": [("多类组合 D11-3", ["组合", "冲突", "共存"], 2)],
        "forbidden_headers": ["代价"],
        "min_rows": 4,
    },
    "任务事件": {
        "all_active": [("任务五字段 D12-2", ["发布者", "目标", "阻碍", "交付", "失败后果"])],
        "any": [("任务分类 D12-1", ["主线", "支线", "日常", "隐藏"], 3),
                ("任务链 D12-3", ["任务链", "入场券"], 1)],
        "min_rows": 4,
    },
    "打斗场面": {
        "all_active": [("打斗六字段 D13-2", ["目的", "地形", "优势", "劣势", "转折", "收束"])],
        "any": [("打斗分型 D13-1", ["近身", "器械", "群体", "追逐", "伏击"], 2),
                ("策略取胜 D13-3", ["策略", "规则", "信息差"], 1)],
        "min_hits": [("失去具体 D13-4", "失去", 1)],
        "min_rows": 3,
    },
    "角色行事": {
        "all_active": [("角色五字段 D14-2", ["欲望", "行事目的", "能力", "行事方式", "增长阶梯"])],
        "any": [("行为律 D14-3", ["行为律", "一定会"], 1)],
        "min_rows": 5,
    },
    "跨媒介改编": {
        "all_active": [("五项判据 D15-1", ["名场面", "角色辨识度", "可传播台词", "预告片式冲突", "情绪峰值节拍"])],
        "any": [("评分卡 D15-3", ["评分卡", "合计"], 1),
                ("传播单元 D15-4", ["片段", "拍"], 1)],
        "min_rows": 5,
    },
    "规划审核": {
        "all_active": [("六类问题 D16-2", ["逻辑性", "合理性", "通顺性", "漏洞", "落地卡点", "短板"])],
        "any": [("情绪缺陷 D16-4", ["情绪牵引", "修补"], 2),
                ("防跑偏 D16-5", ["跑偏", "回退"], 2),
                ("审核结论 D16-6", ["PASS", "回改", "重写"], 1)],
        "min_hits": [("情绪断点 D16-3", "断点", 3)],
        "min_rows": 16,
    },
}


def check_extended_depth(keyword, text, fn):
    """v9.2.0 新增：9 份补齐设计文件 + 时代世界观扩展的深度校验。
    只测字段完整度 / 类型密度 / 表格覆盖 / 禁止列头，不测文笔。
    """
    spec = EXTENDED_SPECS.get(keyword)
    if not spec:
        return []
    issues = []
    for label, fields in spec.get("all_active", []):
        for field in fields:
            if _count_active(text, field) == 0:
                issues.append("%s 缺字段「%s」" % (label, field))
    for label, fields in spec.get("all_anywhere", []):
        for field in fields:
            if field not in text:
                issues.append("%s 缺「%s」" % (label, field))
    for label, fields, need in spec.get("any", []):
        hit = sum(1 for f in fields if _count_active(text, f) > 0)
        if hit < need:
            issues.append("%s 不足（需 ≥%d 类，实际 %d）" % (label, need, hit))
    for label, kw, need in spec.get("min_hits", []):
        n = _count_active(text, kw)
        if n < need:
            issues.append("%s 不足（需 ≥%d 处，实际 %d）" % (label, need, n))
    min_rows = spec.get("min_rows", 0)
    if min_rows:
        rows, _ = count_table_rows(text)
        if rows < min_rows:
            issues.append("表格行数不足（需 ≥%d，实际 %d）" % (min_rows, rows))
    for term in spec.get("forbidden_headers", []):
        if re.search(r"\|\s*" + re.escape(term) + r"\s*\|", text):
            issues.append("禁止的表格列头「%s」（改用「上限」+「谁知情」）" % term)
    return issues


def check_design_layer(workspace):
    """设计层产物检查（v9.2.0 · 三层：结构性 + 深度 84 项判据（其中 73 项有机器判据，见 design-spec〈机器执行范围〉）+ 禁止/跨文件一致性）。
    SKILL.md〈四〉4.2：命中宏大设定触发条件时，编辑产物/设计/ 下必须含 16 份设计文件（v9.2.0 由 7 份补齐）。
    第一层：每份必须回答 4 个问题（定义与边界/分级/逐章落位表/验收判据）。
    第二层（v8.2.9 新增，v9.2.0/v9.10.3 扩至 84 项判据 / 73 项机器判据）：每份必须满足可计数深度指标（design-spec.md）。
    任一层不达标 → BLOCK。
    """
    design_dir = os.path.join(workspace, "编辑产物", "设计")
    required = [
        "人物关系图", "反派分级", "冲突分级",
        "读者期待元素", "时代世界观", "文风文笔", "黄金三章",
        # v9.2.0 补齐 9 份（强制层）
        "五线总图", "爽点差异化", "势力格局", "能力境界",
        "任务事件", "打斗场面", "角色行事", "跨媒介改编", "规划审核",
    ]

    if not os.path.isdir(design_dir):
        return False, "设计层目录不存在：编辑产物/设计/（16 份设计文件缺一不可）"

    missing_files = []
    missing_parts = []
    found_files = {}
    all_texts = {}

    for fn in os.listdir(design_dir):
        fp = os.path.join(design_dir, fn)
        if not (os.path.isfile(fp) and fn.endswith(".md")):
            continue
        for keyword in required:
            if keyword in fn:
                found_files[keyword] = fn
                text = read_text(fp)
                all_texts[keyword] = text
                # ① 定义与边界
                if "定义与边界" not in text:
                    missing_parts.append("%s 缺「定义与边界」" % fn)
                # ② 分级/分型/分类
                if "分级" not in text and "分型" not in text and "分类" not in text:
                    missing_parts.append("%s 缺「分级/分型/分类」" % fn)
                # ③ 逐章落位表
                has_loc_table = False
                in_table = False
                table_rows = 0
                loc_headers = ["章", "段", "句序", "级别", "类型", "类", "型", "维度", "编号", "项"]
                for line in text.splitlines():
                    s = line.strip()
                    if s.startswith("|") and any(h in s for h in loc_headers) and not in_table:
                        in_table = True
                        continue
                    if in_table and s.startswith("|"):
                        if set(s) <= set("|-: "):
                            continue
                        table_rows += 1
                    elif in_table and not s.startswith("|"):
                        in_table = False
                if table_rows < 3:
                    missing_parts.append("%s 缺「逐章落位表」（需 ≥3 行表格）" % fn)
                # ④ 验收判据
                accept_lines = [ln for ln in text.splitlines() if "验收" in ln or "✓" in ln]
                if len(accept_lines) < 3:
                    missing_parts.append("%s 缺「验收判据」（需 ≥3 条含验收或✓的行）" % fn)
                break

    for keyword in required:
        if keyword not in found_files:
            missing_files.append(keyword)

    # ---- 第二层：深度检查（v8.2.8 新增）----
    depth_checks = {
        "人物关系图": check_character_depth,
        "反派分级": check_antagonist_depth,
        "冲突分级": check_conflict_depth,
        "读者期待元素": check_expectation_depth,
        "时代世界观": check_worldbuild_depth,
        "文风文笔": check_style_depth,
        "黄金三章": check_golden_depth,
    }

    for keyword, check_fn in depth_checks.items():
        if keyword in all_texts:
            fn = found_files[keyword]
            text = all_texts[keyword]
            issues = check_fn(text, fn)
            for issue in issues:
                missing_parts.append("%s 深度不达标：%s" % (fn, issue))

    # 第二层续（v9.2.0）：新增 9 份 + 时代世界观扩展指标 D5-7~9
    for keyword, text in all_texts.items():
        fn = found_files[keyword]
        issues = check_extended_depth(keyword, text, fn)
        for issue in issues:
            missing_parts.append("%s 深度不达标：%s" % (fn, issue))

    # D1-6: 跨文件一致性——主角名和 ≥3 个配角名必须在其他设计文件中出现
    if "人物关系图" in all_texts and "反派分级" in all_texts:
        char_text = all_texts["人物关系图"]
        ant_text = all_texts["反派分级"]
        # Extract character names from 人物关系图 (both **Name** lines and table cells)
        char_names = set()
        for line in char_text.splitlines():
            s = line.strip()
            # Match **Name** at start of line
            m = re.match(r'\*\*(.+?)\*\*', s)
            if m:
                char_names.add(m.group(1))
            # Match names in table cells: | 吴庸（主角） | ... → extract 吴庸
            if s.startswith("|"):
                cells = [c.strip() for c in s.split("|")]
                for cell in cells[1:]:  # skip first empty
                    # Extract name before parenthetical: 吴庸（主角） → 吴庸
                    m2 = re.match(r'(.+?)[（(]', cell)
                    if m2:
                        name = m2.group(1).strip()
                        if len(name) >= 2 and not name.startswith("第"):
                            char_names.add(name)
                    # Also try bolded names in cells
                    m3 = re.search(r'\*\*(.+?)\*\*', cell)
                    if m3:
                        char_names.add(m3.group(1))
        if char_names:
            # Check that at least 3 character names appear in 反派分级
            overlap = sum(1 for n in char_names if n in ant_text)
            if overlap < 3:
                missing_parts.append("人物关系图-反派分级 跨文件一致性不足（需 ≥3 个共同角色，实际 %d）" % overlap)

    # D14-1 跨文件一致性（v9.2.0）：角色行事必须与人物关系图同名
    if "人物关系图" in all_texts and "角色行事" in all_texts:
        char_text = all_texts["人物关系图"]
        role_text = all_texts["角色行事"]
        char_names = set()
        for line in char_text.splitlines():
            s = line.strip()
            m = re.match(r'\*\*(.+?)\*\*', s)
            if m:
                char_names.add(m.group(1))
            if s.startswith("|"):
                for cell in [c.strip() for c in s.split("|")][1:]:
                    m2 = re.match(r'(.+?)[（(]', cell)
                    if m2 and len(m2.group(1).strip()) >= 2 and not m2.group(1).strip().startswith("第"):
                        char_names.add(m2.group(1).strip())
        overlap = sum(1 for n in char_names if n in role_text)
        if overlap < 2:
            missing_parts.append("人物关系图-角色行事 跨文件一致性不足（需 ≥2 个共同角色，实际 %d）" % overlap)

    # D10-5 / D5-9 跨文件一致性（v9.2.0）：势力格局须与时代世界观的货币/权力挂接
    if "时代世界观" in all_texts and "势力格局" in all_texts:
        world_text = all_texts["时代世界观"]
        power_text = all_texts["势力格局"]
        anchors = [k for k in ["货币", "物价", "权力", "决策"] if k in world_text and k in power_text]
        if not anchors:
            missing_parts.append("时代世界观-势力格局 经济政治接口缺失（需共用「货币/物价/权力/决策」中至少 1 项）")

    # ---- 第三层：禁止记账对账与代价类设计（v8.2.10 新增）----
    prohibition_issues = check_prohibition_design(all_texts)
    for issue in prohibition_issues:
        missing_parts.append("禁止条款命中：%s" % issue)

    if missing_files or missing_parts:
        msgs = []
        if missing_files:
            msgs.append("缺设计文件: " + ", ".join(missing_files))
        if missing_parts:
            msgs.append("设计层不合格: " + "; ".join(missing_parts[:12]))
        return False, "设计层不合格。" + " | ".join(msgs)

    return True, "设计层 16 份文件齐备（结构 4 部分 + 深度项机器校验通过 + 禁止条款零命中；未机器执行的项见 design-spec〈机器执行范围〉）"


def check_prohibition_design(all_texts):
    """v8.2.10 新增：禁止记账对账与代价类设计。
    design-spec.md 二·六 声明的禁止条款，机器验证。
    命中 → 加入 missing_parts，导致 BLOCK。
    """
    issues = []

    # 禁止 1：账 / 册 / 本 / 记 类设计工具（v9.10.0 扩：从"记账对账"扩到"账册本记"四类）
    # 只收**工具型术语**（误伤面小）；纯动词「登记 / 记录」与故事物件「人名册」
    # 不进 BLOCK——前者是正常动词，后者是剧情道具，硬查必误伤。
    # 否定语境豁免：「禁止台账」「防流水账」这类正当批评不算违规。
    accounting_terms = [
        "台账", "账本", "对账", "记账", "销账", "核销", "结转欠账",
        "登记册", "清册", "记事本", "工作日志", "流水账",
    ]
    neg_ctx = ("禁", "不要", "不用", "不许", "不得", "避免", "杜绝", "防", "别")
    for keyword, text in all_texts.items():
        for term in accounting_terms:
            hit = False
            for mt in re.finditer(re.escape(term), text):
                before = text[max(0, mt.start() - 12):mt.start()]
                if any(n in before for n in neg_ctx):
                    continue
                hit = True
                break
            if hit:
                issues.append("%s 含禁止术语「%s」（账 / 册 / 本 / 记 类设计工具，易写成流水）" % (keyword, term))

    # 禁止 2：代价类设计字段（作为金手指/能力体系的必填列）
    # 修复（2026-11-17）：旧实现直接搜「代价」 anywhere → 误伤叙事概念
    # （如「但代价是消除了选择」是正文叙述，不是设计字段）。
    # 现在只在设计字段语境命中：表格列头 / 键值对字段 / 枚举列表。
    cost_field_patterns = [
        r"\|\s*代价\s*\|",                    # 表格列：| 代价 |
        r"[|｜]\s*代价\s*[|｜]",              # 表格列（全角管道）
        r"^\s*代价\s*[：:]",                  # 键值对：代价：（行首）
        r"^[|｜][^|]*[门槛、上限、谁知情、触发条件][^|]*[|｜]\s*代价\s*[|｜]",  # 同行表格中枚举+代价
    ]
    for keyword, text in all_texts.items():
        for pat in cost_field_patterns:
            if re.search(pat, text):
                issues.append("%s 含禁止设计字段「代价」（代价类设计，匹配模式 %s）" % (keyword, pat))
                break

    # 禁止 3：验收判据中的代价要求
    for keyword, text in all_texts.items():
        if "金手指无代价" in text or "代价必须真实" in text:
            issues.append("%s 含禁止验收判据（代价类设计）" % keyword)

    return issues


def _table_under(text, keyword):
    """取「含 keyword 的标题行」之后、下一个 ## 标题之前的 markdown 表格行（丢表头分隔行）。
    找不到标题时退回全文首个含 keyword 的行。架构表与情绪曲线共用。"""
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if keyword in ln and ln.strip().startswith("#"):
            start = i + 1
            break
    if start is None:
        for i, ln in enumerate(lines):
            if keyword in ln:
                start = i + 1
                break
    if start is None:
        return []
    rows = []
    for ln in lines[start:]:
        s = ln.strip()
        if s.startswith("## "):
            break
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cells and all(set(c) <= set("-: ") for c in cells):
                continue
            rows.append(cells)
    return rows


def check_drift_guard(card_text, is_grand):
    """防跑偏工序痕迹检查（v9.9.0 · 长篇强制 MISSING · 防跳过）。

    v9.4.0–v9.8.0 把「规划依据直引行号 / 写中三问 / 跨章回读」写成流程纪律，
    但明写「不进闸门」——结果 agent 跳过照样拿 READY: PASS。本函数把其中
    **单章可见、可机器验**的三条痕迹接进 missing：跳过 → MISSING → deliver 拒交付。

    验的是「有没有留痕」，不是「痕迹写得好不好」——与 check_pass_trace 同一哲学：
    流程真实性机器可验，内容质量归子代理审核。三条痕迹：
      ① 规划依据栏：必须直引章位行号 / 卷纲红线（含定位标记），禁止「承上一章」派生式；
      ② 写中三问：三问痕迹声明，或三个问题都点名；
      ③ 三处回读：章位 / 口径与出处 / 物件与数字留痕。

    **只对长篇（grand）强制**：短篇/单章/改写模式不产这三处回读，硬查必误杀。
    跨章周期（每 5/10 章回读）单章卡看不到邻章，不在此检查，仍归 drift-guard.md 文档纪律。
    返回 issues 列表（空 = 通过）。
    """
    if not is_grand:
        return []
    issues = []

    # ① 规划依据栏：必须能指到源文件具体行 / 红线，禁止纯派生式
    m = re.search(r"规划依据\s*\**\s*[：:]\s*\**\s*(.+)", card_text)
    if not m:
        issues.append("防跑偏①：执行卡缺「规划依据」栏（长篇须直引章位行号+卷纲红线，禁写「承上一章」）")
    else:
        val = m.group(1).strip().strip("*").strip()
        # v9.10.2 修复：旧实现用 re.match 只锚行首，「总表 L118 主角初入废城，承上一章」
        # 这种把派生词缀在句中的写法能混过去（有定位词即通过）。改为全文 search，
        # 只认「承/接/延续/顺着/照/沿 + 上/前 + 章/节/卷」这类真正的派生指向，
        # 「承接卷纲第 3 节」不误伤（承接后是「卷纲」而非「上/前一章」）。
        derived = re.search(
            r"(?:承|接|延续|顺着|照|沿|续)(?:上|前)一?(?:章|节|卷)"
            r"|同上|同前|派生|照搬|参照前一?章|见上一?章|沿用上", val)
        # 定位标记：数字+（行/节/条/章/L/§/表/线），或直接点到源文件名
        has_locator = (bool(re.search(r"\d", val)) and
                       bool(re.search(r"行|节|条|章|L|§|表|线", val))) or \
                      bool(re.search(r"章位|总表|卷纲|红线|行号", val))
        if derived or not has_locator:
            issues.append("防跑偏①：「规划依据」为派生式/无定位（当前：%s）——须直引章位行号+卷纲红线" % val[:30])

    # ② 写中三问痕迹：整句声明，或三个问题都点名
    three_q = any(k in card_text for k in ("写中三问", "三问已", "三问确认", "三问："))
    named = all(k in card_text for k in ("金手指", "数字", "反应"))
    if not three_q and not named:
        issues.append("防跑偏②：执行卡缺写中三问痕迹（去掉金手指成立吗 / 数字谁数的 / 上一场写过同一反应吗）")

    # ③ 三处回读痕迹（v9.10.0：账/表/册 → 回读式；行首字段点名，避免全文误触发）
    # 旧实现是全文扫描三个词，架构表里随手写个「物件」就假通过。
    # 现要求：显式写「三处回读」整词，或三行各自行首点名。
    three_read = "三处回读" in card_text
    pts = set(re.findall(r"(?m)^\s*[-*]?\s*\**(章位|口径|物件)", card_text))
    if not three_read and len(pts) < 3:
        issues.append("防跑偏③：执行卡缺三处回读痕迹（行首写「- 章位：…」「- 口径与出处：…」「- 物件与数字：…」三行，或整行「三处回读」）")
    return issues


def check_design_finalize(card_text, is_grand):
    """设计收尾三痕迹检查（v9.12.0 · 长篇强制 MISSING · 防跳过）。

    SKILL.md〈〇之前〉〈设计收尾三步〉把规划设计的最后三步串成收尾工序：
      ① 细化与防跑偏设计（独立详细单文件 + 文风/情绪/期待/跨媒介做实 + 回退）
      ② 全量审核并修复（全 16 份逐份查 + 六类问题 + 情绪断点/缺陷 + 按建议修）
      ③ 全库梳理与清理（查前后新旧不一致 + 无用旧文件删除 + 真回执）

    这三步的产物（16 份设计 / 规划审核 / 全库对齐）本就由 check_design_layer
    与文档纪律约束，但「有没有走过这三步」此前无痕迹、可整段跳过仍拿 READY。
    本函数把**单章可见、可机器验**的三条声明痕迹接进 missing：跳过 → MISSING →
    deliver 拒交付。与 check_drift_guard 同一哲学：验「有没有留痕」，不验「写得好不好」。

    **只对长篇（grand）强制**：单章/短篇/改写不产设计层，硬查必误杀。
    返回 issues 列表（空 = 通过）。
    """
    if not is_grand:
        return []
    issues = []

    def marked(*aliases):
        """任一别名出现在卡里即视为该步留了标记（允许 ①②③ 或中文步名）。"""
        return any(a in card_text for a in aliases)

    def detailed(words):
        """点到 ≥2 个**不同**做实词才算留痕（v9.12.1 收紧）。

        v9.12.0 旧版「任一词即过」被实测可绕过：长篇卡必然写「16 份设计」
        「文风」「前后一致」这些高频词，写手只要补一句「收尾②：已做，
        16 份齐全」就骗过闸门，t36 的「光秃标记被拦」在真实卡里根本不成立。
        收紧为两件事：① 从词表里剔除卡内高频词；② 必须命中两个不同维度，
        杜绝「一个泛词走天下」。
        """
        return len({k for k in words if k in card_text}) >= 2

    # ① 细化与防跑偏：标记 + ≥2 个不同做实维度
    #    v9.12.1 去掉「文风 / 传播 / 独立详细 / 逐章落位」——风格锚与设计产物声明里必有，
    #    留着等于白送；只保留真正表示「这一步确实做过」的具体维度词。
    step1 = marked("收尾①", "细化与防跑偏", "细化与防跑偏设计", "收尾一步", "收尾第①步")
    if not step1 or not detailed(("情绪牵引", "读者期待", "跨媒介", "跨音视", "防跑偏", "回退")):
        issues.append("收尾①：执行卡缺「细化与防跑偏设计」痕迹（须声明收尾①并点到情绪牵引/读者期待/跨媒介/防跑偏/回退中至少两项）")

    # ② 全量审核并修复：标记 + ≥2 个不同审核维度 / 修复动作
    #    v9.12.1 去掉「逻辑 / 合理 / 通顺 / 16 份 / 16/16」——剧情描述与产物声明必有。
    step2 = marked("收尾②", "全量审核", "全量审核并修复", "收尾二步", "收尾第②步")
    if not step2 or not detailed(("六类", "漏洞", "卡点", "短板", "情绪断点", "情绪缺陷", "回改", "推荐建议", "逐份")):
        issues.append("收尾②：执行卡缺「全量审核并修复」痕迹（须声明收尾②并点到六类/漏洞/卡点/情绪断点/情绪缺陷/按建议回改中至少两项）")

    # ③ 全库梳理与清理：标记 + ≥2 个不同核对 / 删除动作
    #    v9.12.1 去掉别名「收尾三步」——它与工序总名「设计收尾三步」重合，
    #    写手一句总括就白送标记；去掉「一致 / 矛盾 / 清理」高频词。
    step3 = marked("收尾③", "全库梳理", "全库梳理与清理", "收尾第③步")
    if not step3 or not detailed(("删除", "旧文件", "无用", "写真回执", "前后", "新旧")):
        issues.append("收尾③：执行卡缺「全库梳理与清理」痕迹（须声明收尾③并点到前后新旧/删除无用旧文件/写真回执中至少两项）")
    return issues


def check_final_shape_trace(card_text, body, pg, is_grand):
    """定形删改痕迹检查（v9.14.0 · 长篇强制 MISSING · 防「解释/反思句没删就交付」）。

    X0 零解释句、P1 连贯反思在 prose_guard 里是 DIAG（blocks 恒 0、exit 恒 0），
    于是正文满是「替读者推因果 / 反思假设」照样 PASS——用户实测反馈：写出的正文
    解释性话 / 思考过程 / 重复表达太多。本检查**不把形态项变 BLOCK**（那是 v8.3.0
    已否决的旧路：误杀真人稿、可照词表凑），而是把「定形阶段有没有真删过」做成
    **可核验的流程痕迹**：卡里声明删后计数，机器用 prose_guard 对正文实测，
    数字不符 = 假留痕 → MISSING 拒交付。

    三条验法（只对长篇 grand 强制，单章/短篇/改写免除）：
      ① 卡里缺「定形删改：explain=N / cf=N」声明 → MISSING（跳过了定形删改）；
      ② 声明数字 ≠ 正文实测（pg 的 explain/cf）→ MISSING（手写假数、没真跑）；
      ③ 实测残留 >0 但卡里没写保留理由（带能在正文核到的原文引文）→ MISSING。
    不强制计数归零——对白内「得要才能」/ 合法滞后自纠可保留，只要如实声明并交代。
    这是判断项的程序化留痕，不是形态配额、不新增 BLOCK。
    """
    if not is_grand:
        return []
    issues = []
    decl = re.search(r"定形删改\s*\**\s*[：:][^\n]*?explain\s*[=＝]\s*(\d+)\s*[/／,，]\s*cf\s*[=＝]\s*(\d+)",
                     card_text)
    if not decl:
        issues.append("定形删改：执行卡缺「定形删改：explain=N / cf=N」声明（跳过定形删改 → 拒交付）")
        return issues
    de, dc = int(decl.group(1)), int(decl.group(2))
    ae = int((pg or {}).get("explain", 0) or 0)
    ac = int((pg or {}).get("cf", 0) or 0)
    if de != ae or dc != ac:
        issues.append("定形删改：声明 explain=%d/cf=%d ≠ 正文实测 %d/%d（假留痕或没真删 → 拒交付）"
                      % (de, dc, ae, ac))
    if ae > 0 or ac > 0:
        seg = "\n".join(card_text[decl.start():].splitlines()[:3])
        has_reason = any(k in seg for k in ("保留", "理由", "对白内", "滞后自纠", "合法", "例外", "不删"))
        quoted = [q for q in QUOTE_RE.findall(seg) if q.strip() and q in body]
        if not has_reason:
            issues.append("定形删改：正文仍有 explain=%d/cf=%d 残留，卡里未写保留理由 → 拒交付" % (ae, ac))
        elif not quoted:
            issues.append("定形删改：声明保留却无能在正文核到的原文引文（防编造理由）→ 拒交付")
    return issues


def _skill_version():
    """GATE_RESULT 的版本号从 SKILL.md frontmatter 实读，防硬编码漂移。"""
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SKILL.md")
    try:
        m = re.search(r'(?m)^version:\s*"?([0-9.]+)"?', read_text(p))
        return m.group(1) if m else "unknown"
    except OSError:
        return "unknown"


def _skeleton_fingerprint(workspace):
    """骨架层四件套（总案 / 卷纲 / 子系统 / 支线）的内容指纹，防静默换书或改终局。

    只锚骨架、不锚逐章卡与 16 份设计细则：动笔后骨架应当冻结，
    要改须显式升版 + 写变更说明 + 同步卡首声明（见 check_book_state）。
    """
    parts = []
    for sub in ("卷纲", "子系统", "支线"):
        d = os.path.join(workspace, sub)
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                fp = os.path.join(d, fn)
                if os.path.isfile(fp) and fn.endswith(".md"):
                    parts.append((sub + "/" + fn, read_text(fp)))
    if os.path.isdir(workspace):
        for fn in sorted(os.listdir(workspace)):
            fp = os.path.join(workspace, fn)
            if os.path.isfile(fp) and fn.endswith(".md") and "总案" in fn:
                parts.append((fn, read_text(fp)))
    blob = "".join(name + "\n" + txt for name, txt in parts)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


def _section(text, title):
    """取 ## <title> 到下一个 ## 之间的正文。"""
    m = re.search(r"(?m)^##\s*" + re.escape(title) + r"\s*\n(.*?)(?=^##\s|\Z)", text, re.S)
    return m.group(1) if m else ""


def _disposition(act):
    """只取「→」之后、第一个正文引文之前的处置标签。

    防引文内容污染判定：如「兑现：第1章「他说推迟也没用」」若把整条 act
    拿去搜「推迟」，会被误判成未兑现，终局时误拒交付。
    """
    m = QUOTE_RE.search(act)
    return act[:m.start()] if m else act


def check_book_state(card_text, body, workspace, qdir, is_grand):
    """书级状态校验（v9.16.0 · 长篇强制 MISSING · 防「流程齐全却整本书写跑偏」）。

    旧闸门全围绕「单章产物 + 卡首留痕」：换书、终局被改写、承诺只兑现一半、
    审计点名的问题原样保留，都能拿 READY: PASS。本检查把校验对象升到书级，
    读 `编辑产物/设计/书级状态.md`，主四道 + v9.17.0 三套共七道核验（零新增 BLOCK / 形态配额）：
      ① 版本与骨架指纹绑定：卡首声明的设计版本+指纹须与书级状态、骨架层实测一致，
         防静默换书 / 改终局 / 设计改了正文没跟着改；改骨架须显式升版并同步声明；
      ② 承诺与兑现：开幕承诺 / 卖点承诺 / 结局四层逐条须给「兑现章位 + 正文可核引文」，
         或「推迟/放弃 + 具体理由」；终局已到仍推迟 → MISSING（防 50% 兑现）；
      ③ 卷末扫描：声明「卷末已到」时，复写/高频装置数须等于 cross_chapter_scan 实测，
         防卷级复读检测根本没跑；未到卷末可写「未到卷末」免除；
      ④ 审计闭环：已交付章节的回改处置声明须覆盖该章试读反馈的回改留痕表行数，
         防「问题被点名后原样保留」；
      ⑤ 盲测回读（check_blind_read）：卷末隔离上下文只读正文四问答卷，绕开声明自证；
      ⑥ 不可变开书基线（check_book_baseline）：四行指纹、开书锚、变更决议与漂移预算；
      ⑦ 按卷排期与双向回收（check_promises_schedule）：卷标、最迟章位、伏笔回收。
    单章 / 短篇 / 改写免除。返回 issues 列表（空 = 通过）。
    """
    if not is_grand:
        return []
    issues = []
    bs_path = os.path.join(workspace, "编辑产物", "设计", "书级状态.md")
    if not os.path.isfile(bs_path) or not read_text(bs_path).strip():
        return ["书级状态：缺 编辑产物/设计/书级状态.md（书级兑现无事实源 → 拒交付）"]
    bs = read_text(bs_path)
    fp_actual = _skeleton_fingerprint(workspace)

    # ① 版本与骨架指纹绑定
    m_ver = re.search(r"(?m)^\s*[-*]?\s*设计版本\s*[：:]\s*([A-Za-z0-9._-]+)", bs)
    m_fp = re.search(r"(?m)^\s*[-*]?\s*骨架指纹\s*[：:]\s*([0-9a-fA-F]{12})", bs)
    decl = re.search(r"书级依据\s*[：:]\s*设计版本\s*([A-Za-z0-9._-]+)\s*[/／]\s*骨架指纹\s*([0-9a-fA-F]{12})", card_text)
    if not m_ver or not m_fp:
        issues.append("书级状态：「生效版本」缺设计版本或骨架指纹 → 拒交付")
    if not decl:
        issues.append("书级依据：执行卡缺「- 书级依据：设计版本 <V> / 骨架指纹 <sha12>」声明 → 拒交付")
    else:
        if m_ver and m_fp:
            if decl.group(1) != m_ver.group(1):
                issues.append("书级依据：卡声明版本 %s ≠ 书级状态 %s（版本未同步 → 拒交付）"
                              % (decl.group(1), m_ver.group(1)))
            if decl.group(2).lower() != m_fp.group(1).lower():
                issues.append("书级依据：卡声明指纹 ≠ 书级状态指纹（防手写假留痕 → 拒交付）")
            if m_fp.group(1).lower() != fp_actual:
                issues.append("书级依据：书级状态指纹 ≠ 骨架层实测 %s（骨架被静默改动、须升版并同步 → 拒交付）"
                              % fp_actual)

    # 汇总工作区全部已交付正文，供兑现引文回溯
    all_body = body
    if os.path.isdir(qdir):
        for fn in sorted(os.listdir(qdir)):
            if fn.endswith(".md") and fn.startswith("第") and "章" in fn and "试读反馈" not in fn:
                p = os.path.join(qdir, fn)
                if os.path.isfile(p):
                    all_body += "\n" + read_text(p)

    # ② 承诺与兑现
    sec = _section(bs, "承诺与兑现")
    lines = [ln.strip() for ln in sec.splitlines() if ln.strip().startswith("- ")]
    labels = ("开幕承诺", "卖点承诺", "结局四层")
    for lab in labels:
        if not any(lab in ln for ln in lines):
            issues.append("承诺与兑现：缺「%s」条目（不得只验单章、不验这本书还是不是规划那本 → 拒交付）" % lab)
    deferred = 0
    for ln in lines:
        if "→" not in ln:
            issues.append("承诺与兑现：条目须用「→」写明兑现或推迟/放弃：" + ln[:30])
            continue
        act = ln.split("→", 1)[1].strip()
        disp = _disposition(act)
        if "推迟" in disp or "放弃" in disp:
            deferred += 1
            reason = re.sub(r"^(推迟|放弃)\s*[：:]\s*", "", disp)
            if len(reason.strip()) < 4 or any(w in reason for w in ("待定", "再说", "暂无")):
                issues.append("承诺与兑现：推迟/放弃须写具体理由：" + ln[:40])
        elif "兑现" in disp or "回收" in disp:
            qs = [q.strip() for q in QUOTE_RE.findall(act) if len(q.strip()) >= 4]
            if not re.search(r"\d", act) or not qs or not any(_match(q, all_body) for q in qs):
                issues.append("承诺与兑现：声明兑现/回收却缺章位或正文可核引文：" + ln[:40])
        else:
            issues.append("承诺与兑现：处置须为「兑现 / 回收 / 推迟 / 放弃」：" + ln[:40])
    # 终局已到只认书级状态里的显式声明；不从执行卡「终章」二字猜测——
    # 规划依据里写「终章才揭示门后」是常见合法写法，旧版据此在开书第 1 章误判终局已到。
    end_reached = "终局已到" in bs
    if end_reached and deferred:
        issues.append("承诺与兑现：终局已到仍有 %d 条承诺未兑现（不许 50%% 兑现交付 → 拒交付）" % deferred)

    # ③ 卷末扫描（仅声明「卷末已到」时验实测数，未到卷末免除）
    scan_sec = _section(bs, "卷末扫描")
    if "卷末已到" in scan_sec:
        m_rep = re.search(r"复写\s*[=＝]\s*(\d+)", scan_sec)
        m_dev = re.search(r"高频装置\s*[=＝]\s*(\d+)", scan_sec)
        if not m_rep or not m_dev:
            issues.append("卷末扫描：声明卷末已到却缺「复写=N / 高频装置=M」实测数 → 拒交付")
        else:
            sout, serr, src = run_script("cross_chapter_scan.py", [qdir, "--glob", "第*章.md", "--json"])
            rep = json_line(sout, "CROSS_CHAPTER_JSON:")
            if rep is None:
                issues.append("卷末扫描：cross_chapter_scan 结果不可解析（%s）" % (str(serr).strip()[:80] or "无输出"))
            else:
                ar = len(rep.get("repeats") or [])
                ad = len(rep.get("devices") or [])
                if int(m_rep.group(1)) != ar or int(m_dev.group(1)) != ad:
                    issues.append("卷末扫描：声明 复写=%s/高频装置=%s ≠ 实测 %d/%d（未真跑扫描 → 拒交付）"
                                  % (m_rep.group(1), m_dev.group(1), ar, ad))
    elif "未到卷末" not in scan_sec:
        issues.append("卷末扫描：须声明「未到卷末」或「卷末已到 + 复写=N / 高频装置=M」→ 拒交付")

    # ④ 审计闭环：每章试读反馈的回改留痕行数须被书级状态覆盖（v9.17.0b 补「少报」漏洞）
    #    旧版只验 declared <= valid，写「回改 0 条已处置」也能 PASS，等于「问题被点名后原样保留」。
    #    现口径：回改 K 条 + 不采纳 N 条（须写具体理由）== 试读反馈实测有效行数；缺一即拒。
    audit_sec = _section(bs, "审计闭环")
    audit_lines = [ln.strip() for ln in audit_sec.splitlines() if ln.strip().startswith("- ")]
    delivered = []
    if os.path.isdir(qdir):
        for fn in sorted(os.listdir(qdir)):
            m = re.match(r"^第(\d+)章\.md$", fn)
            if not m:
                continue
            tf = os.path.join(qdir, "试读反馈-第%s章.md" % m.group(1))
            if os.path.isfile(tf):
                rows = table_rows(read_text(tf), "回改留痕")
                valid = sum(1 for r in rows if len(r) >= 5 and clean_cell(r[2]) and clean_cell(r[3])
                            and clean_cell(r[2]) != clean_cell(r[3]))
                delivered.append((m.group(1), valid))
    for ch, valid in delivered:
        hit = [ln for ln in audit_lines if re.search(r"第0*%s章" % ch, ln)]
        txt = " ".join(hit)
        m_cnt = re.search(r"回改\s*(\d+)\s*条", txt) if hit else None
        if not m_cnt:
            issues.append("审计闭环：第%s章的回改处置未写进书级状态（问题点名后原样保留 → 拒交付）" % ch)
            continue
        declared = int(m_cnt.group(1))
        m_skip = re.search(r"不采纳\s*(\d+)\s*条(?:\s*[（(]([^）)]+)[）)])?", txt)
        skipped = int(m_skip.group(1)) if m_skip else 0
        if declared > valid:
            issues.append("审计闭环：第%s章声明回改 %d 条 > 试读反馈实测 %d 条（假闭环 → 拒交付）"
                          % (ch, declared, valid))
        elif declared + skipped != valid:
            issues.append("审计闭环：第%s章声明回改 %d 条 + 不采纳 %d 条 ≠ 试读反馈实测 %d 条"
                          "（少报/漏处置或虚报不采纳 → 拒交付）" % (ch, declared, skipped, valid))
        elif skipped and (not m_skip.group(2) or len(m_skip.group(2).strip()) < 4):
            issues.append("审计闭环：第%s章不采纳 %d 条须写具体理由（「不采纳 N 条（理由：…）」）→ 拒交付"
                          % (ch, skipped))

    # v9.17.0 三套书级防偏机制（按顺序 ①盲测回读 ②不可变基线 ③按卷双向回收）
    issues.extend(check_blind_read(bs, qdir, all_body, workspace))
    issues.extend(check_book_baseline(bs, card_text, workspace))
    issues.extend(check_promises_schedule(bs, all_body, card_text))
    return issues


def _baseline_fingerprint(sec):
    """开书基线四行内容指纹：基线一旦原地改，指纹必变，须走变更决议。"""
    vals = []
    for lab in ("核心承诺", "人物弧光", "终局", "禁区"):
        m = re.search(r"(?m)^\s*[-*]?\s*" + lab + r"\s*[：:]\s*(.+)$", sec)
        if not m:
            return None
        vals.append(lab + "=" + m.group(1).strip())
    return hashlib.sha256("\n".join(vals).encode("utf-8")).hexdigest()[:12]


def check_book_baseline(bs, card_text, workspace):
    """v9.17.0 ②：不可变开书基线 + 变更决议 + 漂移预算（长篇 MISSING）。

    治「显式升版被一步步滥用，合法地把书换成另一本」：
      - 开书基线四行（核心承诺 / 人物弧光 / 终局 / 禁区）加基线指纹，指纹由四行实测重算，禁手写假指纹；
      - 禁原地改基线：已交付各章执行卡的基线指纹须等于当前指纹，或出现在变更决议的旧指纹链中；
      - 改基线必须追加变更决议（表达 / 书 + 具体改动 + 影响面 + 回改），超漂移预算或「改的是书」无全书重审 → 拒交付。
    裁决序：开书基线 > 卷纲 > 章纲 > 临场灵感。
    """
    issues = []
    sec = _section(bs, "开书基线")
    if not sec.strip():
        return ["开书基线：缺「## 开书基线」四行（核心承诺/人物弧光/终局/禁区）→ 拒交付"]
    fp_decl = re.search(r"(?m)^\s*[-*]?\s*基线指纹\s*[：:]\s*([0-9a-fA-F]{12})", sec)
    fp_origin = re.search(r"(?m)^\s*[-*]?\s*开书指纹\s*[：:]\s*([0-9a-fA-F]{12})", sec)
    fp_calc = _baseline_fingerprint(sec)
    budget = re.search(r"(?m)^\s*[-*]?\s*漂移预算\s*[：:]\s*升版\s*<=?\s*(\d+)\s*[/／]\s*改书\s*<=?\s*(\d+)", sec)
    if not fp_decl:
        issues.append("开书基线：缺「基线指纹：<sha12>」→ 拒交付")
    if not fp_origin:
        issues.append("开书基线：缺「开书指纹：<sha12>」（开书时固化、不作常规改动，防同步改卡首掩盖篡改）→ 拒交付")
    if fp_calc is None:
        issues.append("开书基线：四行（核心承诺/人物弧光/终局/禁区）不全 → 拒交付")
    elif fp_decl and fp_decl.group(1).lower() != fp_calc:
        issues.append("开书基线：声明指纹 ≠ 四行实测 %s（基线被原地改或手写假指纹 → 拒交付）" % fp_calc)
    if not budget:
        issues.append("开书基线：缺「漂移预算：升版<=N / 改书<=M」→ 拒交付")

    card_fp = re.search(r"基线指纹\s*([0-9a-fA-F]{12})", card_text)
    card_orig = re.search(r"开书指纹\s*([0-9a-fA-F]{12})", card_text)
    if not card_fp or not card_orig:
        issues.append("书级依据：执行卡缺「/ 基线指纹 <sha12> / 开书指纹 <sha12>」声明 → 拒交付")
    else:
        if fp_calc and card_fp.group(1).lower() != fp_calc:
            issues.append("书级依据：卡声明基线指纹 ≠ 开书基线实测（基线被静默改 → 拒交付）")
        if fp_origin and card_orig.group(1).lower() != fp_origin.group(1).lower():
            issues.append("书级依据：卡声明开书指纹 ≠ 书级状态开书指纹（开书锚被篡改 → 拒交付）")

    # 变更决议链：旧指纹集合用于解释「该章写于旧基线」；决议须写清改的是表达还是书、影响面、回改
    dec_sec = _section(bs, "变更决议")
    dec_lines = [ln.strip() for ln in dec_sec.splitlines() if ln.strip().startswith("- ") and "决议" in ln]
    if fp_decl and fp_origin and fp_decl.group(1).lower() != fp_origin.group(1).lower() and not dec_lines:
        issues.append("开书基线：基线指纹 ≠ 开书指纹却无变更决议（基线被改后全量同步掩盖 → 拒交付）")
    old_fps = set()
    book_changes = 0
    for ln in dec_lines:
        if not re.search(r"改的是\s*(表达|书)", ln):
            issues.append("变更决议：须写「改的是表达 / 改的是书」：" + ln[:40])
        if "改的是书" in ln:
            book_changes += 1
        if not all(k in ln for k in ("影响面", "回改")):
            issues.append("变更决议：须写「影响面」与「回改」：" + ln[:40])
        for f in re.findall(r"[0-9a-fA-F]{12}", ln):
            old_fps.add(f.lower())
    if budget:
        max_bump, max_book = int(budget.group(1)), int(budget.group(2))
        if len(dec_lines) > max_bump:
            issues.append("漂移预算：变更决议 %d 条 > 升版上限 %d（须全书重审，不许逐章放行 → 拒交付）"
                          % (len(dec_lines), max_bump))
        if book_changes > max_book:
            issues.append("漂移预算：「改的是书」%d 条 > 上限 %d（书已被换成另一本 → 拒交付）"
                          % (book_changes, max_book))
    if book_changes and "全书重审：已做" not in bs:
        issues.append("变更决议：有「改的是书」却未写「全书重审：已做」与处置 → 拒交付")

    # 已交付章卡首指纹溯源：既不等于当前基线、又不在决议旧指纹链 = 原地篡改基线
    ddir = os.path.join(workspace, "编辑产物", "设计")
    if os.path.isdir(ddir):
        for fn in sorted(os.listdir(ddir)):
            m = re.match(r"^落地执行卡-第(\d+)章\.md$", fn)
            if not m:
                continue
            ct = read_text(os.path.join(ddir, fn))
            cm = re.search(r"基线指纹\s*([0-9a-fA-F]{12})", ct)
            cm_orig = re.search(r"开书指纹\s*([0-9a-fA-F]{12})", ct)
            cur = fp_calc.lower() if fp_calc else (fp_decl.group(1).lower() if fp_decl else "")
            if not cm or not cm_orig:
                issues.append("开书基线：第%s章执行卡缺基线/开书指纹（无法溯源是否被原地改 → 拒交付）" % m.group(1))
            elif fp_origin and cm_orig.group(1).lower() != fp_origin.group(1).lower():
                issues.append("开书基线：第%s章卡首开书指纹 ≠ 书级状态开书锚（篡改 → 拒交付）" % m.group(1))
            elif cm.group(1).lower() != cur and cm.group(1).lower() not in old_fps:
                issues.append("开书基线：第%s章卡首指纹 ≠ 当前基线且不在变更决议链（基线被原地篡改 → 拒交付）"
                              % m.group(1))
    return issues


def check_blind_read(bs, qdir, all_body, workspace):
    """v9.17.0 ①：卷末/中期盲测回读（隔离上下文只读正文，不看规划）。

    绕开「声明自证」：只给只读正文的四问答卷，四问须各有正文可核引文，且答卷不得出现
    规划类词（防直接抄总纲交差）。卷末已到时强制；未到卷末可自愿做一次中期回读。
    """
    issues = []
    scan_sec = _section(bs, "卷末扫描")
    required = "卷末已到" in scan_sec
    sec = _section(bs, "盲测回读")
    if not required and ("未到卷末" in sec or not sec.strip()):
        return []
    done = [ln.strip() for ln in sec.splitlines() if ln.strip().startswith("- ") and "已回读" in ln]
    if not done:
        if required:
            issues.append("盲测回读：卷末已到却无「已回读」四问答卷（只看正文、不看规划 → 拒交付）")
        return issues
    for ln in done:
        m_path = re.search(r"报告\s*[=＝]\s*(\S+\.md)", ln)
        if not m_path:
            issues.append("盲测回读：须写「报告=<编辑产物/质检/盲测回读-卷N.md>」→ 拒交付")
            continue
        rp = m_path.group(1)
        rp = rp if os.path.isabs(rp) else os.path.join(workspace, rp)
        rp = os.path.normpath(rp)
        if not os.path.isfile(rp) or not read_text(rp).strip():
            issues.append("盲测回读：报告文件不存在或为空（%s）→ 拒交付" % m_path.group(1))
            continue
        rep = read_text(rp)
        if any(w in rep for w in ("总纲", "卷纲", "执行卡", "书级状态", "设计版本", "骨架指纹", "基线指纹")):
            issues.append("盲测回读：答卷出现规划类词（抄规划而非只读正文 → 拒交付）")
        qs = ("讲什么", "主角要什么", "核心冲突", "结局")
        for q in qs:
            if q not in rep:
                issues.append("盲测回读：答卷缺四问之「%s」→ 拒交付" % q)
        blocks = [b for b in re.split(r"(?m)^#{2,3}\s+", rep) if b.strip()]
        answered = [b for b in blocks if b.splitlines() and any(q in b.splitlines()[0] for q in qs)]
        if answered:
            for b in answered:
                qlist = [q.strip() for q in QUOTE_RE.findall(b) if len(q.strip()) >= 4]
                if not qlist or not any(_match(q, all_body) for q in qlist):
                    issues.append("盲测回读：四问之一缺正文可核引文（凭空作答 → 拒交付）")
        else:
            # 无标题分段时，逐问检查其后 120 字内是否有正文引文
            for q in qs:
                i = rep.find(q)
                seg = rep[i:i + 160] if i >= 0 else ""
                qlist = [x.strip() for x in QUOTE_RE.findall(seg) if len(x.strip()) >= 4]
                if not qlist or not any(_match(x, all_body) for x in qlist):
                    issues.append("盲测回读：四问之「%s」缺正文可核引文（凭空作答 → 拒交付）" % q)
        m_diff = re.search(r"差异\s*[=＝]\s*([^\n]+)", ln)
        if not m_diff:
            issues.append("盲测回读：须写「差异=无」或「差异=<具体> · 处置=<具体>」→ 拒交付")
        else:
            d = m_diff.group(1).strip()
            if d != "无" and ("处置" not in d or any(w in d for w in ("待定", "再说", "暂无"))):
                issues.append("盲测回读：有差异却无具体处置 → 拒交付")
    return issues


def check_promises_schedule(bs, all_body, card_text):
    """v9.17.0 ③：承诺按卷分配 + 双向回收（承诺→兑现 / 伏笔→回收）+ 最迟章位。

    治「全部承诺压到终章一句引文兑现」与「无限推迟」：每条须带卷标与最迟章位；
    兑现/回收不得超期，已交付章位越过最迟章仍未收 → 拒交付；卷末本卷条目不得推迟。
    """
    issues = []
    sec = _section(bs, "承诺与兑现")
    lines = [ln.strip() for ln in sec.splitlines() if ln.strip().startswith("- ")]
    scan_sec = _section(bs, "卷末扫描")
    volume_end = "卷末已到" in scan_sec
    end_reached = "终局已到" in bs
    cur_vol = re.search(r"卷([一二三四五六七八九十\d]+)第\d+章", card_text)
    vol_now = cur_vol.group(1) if cur_vol else ""
    # 已交付最大章位从书级状态审计闭环行读取（与正文交付集一致）
    max_ch = 0
    for ln in _section(bs, "审计闭环").splitlines():
        m = re.search(r"第(\d+)章", ln)
        if m:
            max_ch = max(max_ch, int(m.group(1)))
    has_foreshadow = False
    for ln in lines:
        if "→" not in ln:
            continue  # 缺少 → 已由 check_book_state ② 报错，不重复
        head, act = ln.split("→", 1)
        disp = _disposition(act)
        m_sch = re.search(r"｜\s*(终卷|卷[一二三四五六七八九十\d]+)\s*｜\s*最迟第(\d+)章", head)
        if not m_sch:
            issues.append("承诺与兑现：条目缺「｜卷X/终卷｜最迟第N章」排期（禁无限推迟 → 拒交付）：" + ln[:34])
            continue
        vol, due = m_sch.group(1), int(m_sch.group(2))
        if "伏笔" in head:
            has_foreshadow = True
        if "推迟" in disp or "放弃" in disp:
            if max_ch > due:
                issues.append("承诺与兑现：已写到第%d章，第%d章前须收的条目仍推迟（禁无限推迟 → 拒交付）：%s"
                              % (max_ch, due, ln[:34]))
        elif "兑现" in disp or "回收" in disp:
            m_at = re.search(r"(?:兑现|回收)\s*[：:]\s*第(\d+)章", disp)
            if not m_at:
                issues.append("承诺与兑现：声明兑现/回收却缺「第N章」：" + ln[:34])
            elif int(m_at.group(1)) > due:
                issues.append("承诺与兑现：第%s章回收 > 最迟第%d章（超期兑现 → 拒交付）" % (m_at.group(1), due))
        if volume_end and vol_now and vol == ("卷" + vol_now) and ("推迟" in disp or "放弃" in disp):
            issues.append("承诺与兑现：卷末已到，本卷条目仍推迟（不许全压终章 → 拒交付）：" + ln[:34])
        if end_reached and ("推迟" in disp or "放弃" in disp):
            issues.append("承诺与兑现：终局已到仍有条目未收（不许 50%% 兑现 → 拒交付）：" + ln[:34])
    if not has_foreshadow:
        issues.append("承诺与兑现：缺「伏笔：… → 回收：第N章「引文」」条目（双向回收不能只记承诺 → 拒交付）")
    return issues


def scan_ledger_devices(body):
    """v9.10.0 新增：账 / 册 / 本 / 记 类装置与登记动作的正文诊断（DIAG，不进闸门）。

    依据用户实测：叙事里一旦出现「翻账本 / 查名册 / 念日记 / 逐条登记」，
    写作就被拉进「逐项列举」的节奏，成段流水——一句一件事、每件等权、没有取舍。
    本函数只把这些位置挑出来供回看，**不裁定好坏、不进 blocks / missing**。
    回看时问一句：这段能不能只写「合上本子」就够？去掉列举，情节还成立吗？
    """
    hits = []
    dev = ("账本", "账册", "账簿", "名册", "清册", "登记册", "记事本",
           "笔记本", "本子", "日记", "花名册", "流水簿")
    for d in dev:
        for mt in re.finditer(d, body):
            s = body.rfind("\n", 0, mt.start()) + 1
            e = body.find("\n", mt.end())
            if e < 0:
                e = len(body)
            hits.append("%s → %s" % (d, body[s:e].strip()[:44]))
    act = ("登记在册", "逐条登记", "一条一条", "一笔一笔", "记下每一", "逐项念")
    for a in act:
        if a in body:
            hits.append("登记动作「%s」→ 易写成逐项流水，回看能否改成一次动作" % a)
    return hits[:6]


def check_emotion_curve(card_text):
    """本章情绪曲线（v8.5.0 恢复 · 结构设计字段，不是形态配额）。

    为什么恢复：v8.0.0 把它与「形态配额」一起删掉，但两者性质不同——形态配额（他字密度、
    句长方差）是表层计数，已实测对检测器无效且会逼出规整文；情绪曲线是**章节节奏设计**
    （哪里压抑、哪里释放、章末在哪断），是"想清楚再写"的产物，删掉等于放弃长篇的节奏控制。

    只验「设计与成立性」，不判优劣：
      ① 卡内有「情绪曲线」小节；
      ② ≥3 个节点，每节点写齐 位置 / 主情绪 / 强度(1–5) / 读者状态 / 钩子；
      ③ 章末节点必须落钩（章末在刀尖断，不在情绪顶点收）。
    不判：曲线好不好、强度合不合理、是否必须闭环。旧版「连续 3 章无闭环 → BLOCK」
    「连续 2 章同钩型 → BLOCK」的跨章阈值**不复用**——单章卡看不到邻章，硬查必然误杀；
    强度单调只给 WARN，供纯蓄势章自我确认。
    返回 (ok, msg, warns)。
    """
    rows = _table_under(card_text, "情绪曲线")
    if not rows:
        return False, "缺「本章情绪曲线」小节（≥3 节点；列：位置 / 主情绪 / 强度1-5 / 读者状态 / 钩子）", []
    data = []
    for r in rows:
        if len(r) < 5:
            continue
        if "位置" in r[0] and "情绪" in "".join(r):
            continue  # 表头行
        data.append(r)
    if len(data) < 3:
        if rows and len(data) == 0:
            return False, ("情绪曲线表列数不足（需 5 列：位置 / 主情绪 / 强度(1-5) / 读者状态 / 钩子）"), []
        return False, "情绪曲线只有 %d 个节点（需 ≥3：开篇 / 中段 / 章末）" % len(data), []
    warns, vals = [], []
    for i, r in enumerate(data, 1):
        pos, emo, inten, state, hook = r[0].strip(), clean_cell(r[1]), r[2], r[3], r[4]
        if not pos or not emo or emo in PLACEHOLDER:
            return False, "情绪曲线第 %d 行缺「位置」或「主情绪」" % i, warns
        m = re.search(r"[1-5]", inten)
        if not m:
            return False, "情绪曲线第 %d 行「强度」须写 1–5（当前 %r）" % (i, inten[:10]), warns
        vals.append(int(m.group(0)))
        if not state or clean_cell(state) in PLACEHOLDER:
            return False, "情绪曲线第 %d 行缺「读者状态」（读者此刻该有什么反应）" % i, warns
        if not hook or clean_cell(hook) in PLACEHOLDER:
            if i == len(data):
                return False, "情绪曲线章末节点没落钩（章末必须在刀尖断，不在情绪顶点收）", warns
            return False, "情绪曲线第 %d 行缺「钩子」（这段靠什么让人读下去）" % i, warns
    if clean_cell(data[-1][4]) in PLACEHOLDER:
        return False, "情绪曲线章末节点没落钩（章末必须在刀尖断，不在情绪顶点收）", warns
    asc = all(b >= a for a, b in zip(vals, vals[1:]))
    desc = all(b <= a for a, b in zip(vals, vals[1:]))
    if asc or desc:
        warns.append("情绪曲线强度单调（%s）：若本章是纯蓄势章可忽略，否则补一处反向起伏"
                     % "→".join(str(v) for v in vals))
    return True, "本章情绪曲线（%d 节点 %s，章末有钩）" % (len(data), "→".join(str(v) for v in vals)), warns


def has_arch_table(text):
    # v8.2.0 强制：执行卡须含「叙事架构决策表」（8 列决策表，取 narrative-pass 模板）
    # 修复（2026-11-17）：旧实现硬查「全章叙事架构决策表」，但 SKILL.md〈一〉第 1 步
    # 写的是「叙事架构决策表」——照文档写标题反而判 MISSING。
    # 现在两种标题都接受（「全章…」是模板里的写法，「叙事架构决策表」是文档里的写法）。
    # 修复（2026-11-19 审核验证）：F2 那版只查「列名是否出现」，于是**只写列名、单元格全空**
    # 的空表照样判 [OK] 含架构表 → PASS。现在要求每一列**相邻单元格有真实取舍内容**
    # （非空、非占位符），8 列里至少 6 列真的做了决策。
    if "叙事架构决策表" not in text:
        return False
    arch_cols = ["主题处理", "支线", "结局模式", "时间结构",
                 "情感策略", "人物网", "现实锚", "稀有动作"]
    rows = _table_under(text, "叙事架构决策表")
    if not rows:
        # 非表格写法（散文式决策说明）：退回列名计数，至少要求列名覆盖
        return sum(1 for c in arch_cols if c in text) >= 6
    # 修复（2026-11-26 回归验证）：旧实现取「该行除列名外的任意非空单元格」，
    # 于是竖排模板的「选项」列（如「暗示」「对照」）就被当成决策内容——
    # 8 列决策值全填「待补」的空表照样 PASS，与「至少 6 列有真实取舍」的承诺矛盾。
    # 现在只认**决策内容格**：竖排「决策/选项/本章选择」取最后一格；
    # 横排表头（一行含 ≥2 个决策列名）取数据行同列。选项文字一律不算。
    decided = 0
    for c in arch_cols:
        ok = False
        for ri, r in enumerate(rows):
            hits = [i for i, cell in enumerate(r) if c in cell]
            if not hits:
                continue
            i = hits[0]
            col_hits = sum(1 for cell in r if any(k in cell for k in arch_cols))
            if col_hits >= 2:
                # 横排表头行：决策内容在数据行的同一列
                cand = [clean_cell(rr[i]) for rr in rows[ri + 1:] if len(rr) > i]
            else:
                # 竖排决策项行：只认最后一格（本章选择），不认「选项」列
                cand = [clean_cell(r[-1])] if len(r) >= 2 else []
            if any(v and v not in PLACEHOLDER for v in cand):
                ok = True
                break
        if ok:
            decided += 1
    return decided >= 6


def _match(q, hay, threshold=0.82):
    """在 hay 里找 q：完全一致，或变长滑窗相似度 ≥ threshold。
    用于「引文能否回溯正文 / 改前能否在原文里核到」。"""
    if not q or not hay:
        return False
    if q in hay:
        return True
    if len(q) < 4:
        return False
    n = len(q)
    for ln_len in range(max(3, n - 3), n + 4):
        if ln_len > len(hay):
            continue
        for i in range(len(hay) - ln_len + 1):
            if difflib.SequenceMatcher(None, q, hay[i:i + ln_len]).ratio() >= threshold:
                return True
    return False


def validate_trial(path, body, orig_text=""):
    """试读反馈校验（v8.4.0）。

    判据：
      ① 3 个视角齐备，且**每个视角 ≥2 条**带引文的具体反馈（旧版只数总数 6 条，
         6 条全堆在视角 A、B/C 写「无」也照样 PASS —— 等于没有三视角）；
      ② 引文可回溯：每条反馈至少一处引文能在终稿（或回改留痕「改前」片段）里核到；
      ③ 回改可核：至少 1 条「改前≠改后」的回改落实。若工作区提供了原文
         （<标识>.原文.md / 原文-<标识>.md），则「改前」必须在**原文**里核到 ——
         这才是真改过的证据；没有原文时只能作自我声明，meta 里如实标注。
      ④ 不许零意见盖章。
    返回 (ok, reasons, meta)。
    """
    if not os.path.isfile(path):
        return False, ["缺 试读反馈-<标识>.md"], {}
    t = read_text(path)
    if not t.strip():
        return False, ["试读反馈为空"], {}
    reasons = []

    # ---- 按视角分段，逐条归位 ----
    views = {}
    cur = None
    in_rollback = False
    for raw in t.splitlines():
        s = raw.strip()
        if s.startswith("##"):
            m = re.match(r"##\s*视角\s*([ABCabc1-3一二三])", s)
            if m:
                cur = m.group(1).upper()
                views.setdefault(cur, [])
                in_rollback = False
            elif "回改" in s:
                cur, in_rollback = None, True
            else:
                cur, in_rollback = None, False
            continue
        if in_rollback or cur is None:
            continue
        if re.match(r"^\s*(?:\d+[.、)]|[-*])\s*\S", raw):
            views[cur].append(QUOTE_RE.findall(s))          # 编号/项目行
        elif s.startswith(">"):
            qs = QUOTE_RE.findall(s)
            if qs:
                views[cur].append(qs)                        # 引用行

    rollback_before = ""
    for r in table_rows(t, "回改留痕"):
        if len(r) >= 4:
            rollback_before += " " + clean_cell(r[2])

    def _ok(q):
        # v9.9.0 审核堵漏：引文必须 ≥4 字才算「具体反馈」。
        # 旧版 QUOTE_RE 允许 2 字引文、_match 对 ≤3 字走精确子串直接放行，
        # 结果「针脚上」「旧账」这类 2–3 字通用词凑够 6 条即可骗过试读校验（实测 PASS）。
        # 与 _match 内部 len(q)<4 的滑窗防线对齐；不误伤正常反馈（正常引文远长于 4 字）。
        if len(q) < 4:
            return False
        return _match(q, body) or _match(q, rollback_before)

    if len(views) < 3:
        reasons.append("试读视角不足 3 个（检出 %d）" % len(views))
    per_view = {}
    total_q = 0
    bad_quote = 0
    for v in sorted(views):
        good = 0
        for qs in views[v]:
            if not qs:
                continue
            if any(_ok(q) for q in qs):
                good += 1
            else:
                bad_quote += 1
        per_view[v] = good
        total_q += good
        if good < 2:
            reasons.append("视角 %s 只有 %d 条可回溯的具体反馈（每视角需 ≥2 条）" % (v, good))
    if total_q < 6:
        reasons.append("带正文引文的具体反馈合计 %d 条 < 6 条" % total_q)
    if bad_quote:
        reasons.append("有 %d 条反馈的引文无法回溯正文/回改改前片段（疑似编造）" % bad_quote)

    if len(re.findall(r"没问题|读得顺|建议保留|无需修改|整体流畅", t)) >= 4:
        reasons.append("试读零具体意见，疑似盖章")

    # ---- 回改可核 ----
    rows = table_rows(t, "回改留痕")
    real = 0
    checked_against_orig = bool(orig_text.strip())
    for r in rows:
        if len(r) < 5:
            continue
        before, after = clean_cell(r[2]), clean_cell(r[3])
        if not before or not after or before == after:
            continue
        deleted = "已删" in r[3] or "删" in r[1]
        landed = deleted or _match(after, body) or (not _match(before, body))
        if checked_against_orig:
            # 有原文：改前必须真的出现在原文里，才算「改过」，不是编一行
            if _match(before, orig_text) and landed:
                real += 1
        elif landed:
            real += 1
    if real < 1:
        reasons.append("缺可核回改（改前≠改后，且改后已落在正文或标注已删）"
                       + ("；且「改前」须能在原文中核到" if checked_against_orig else ""))

    meta = {"views": len(views), "per_view": per_view, "quoted_total": total_q,
            "rollback_rows": len(rows), "rollback_ok": real,
            "rollback_evidence": "original-compared" if checked_against_orig else "self-claimed"}
    return (not reasons), reasons, meta


def find_orig(qdir, stem, explicit=""):
    """找改写前的原文（可选）。有原文，回改与诊断引文才可核。"""
    if explicit and os.path.isfile(explicit):
        return explicit, read_text(explicit)
    cands = ["%s.原文.md" % stem, "原文-%s.md" % stem, "%s-原文.md" % stem,
             "%s.原稿.md" % stem]
    for name in cands:
        p = os.path.join(qdir, name)
        if os.path.isfile(p):
            return p, read_text(p)
    return "", ""


def validate_diagnosis(path, qdir, stem, orig_text, body):
    """改写模式的流程真实性校验（v8.4.0）。

    判据（都可机器核，不靠自我声明）：
      ① 必须有原文 —— 没有原文就没有「改写前后」，无法核实，直接拒；
      ② 诊断清单 ≥3 条带引文的缺陷条目，且**每条引文都能在原文里核到**
         （挡住"没读原文、照着模板编缺陷"）；
      ③ 至少 1 处写明改法（改法/修法/改后/替换/改为 等字样）；
      ④ 终稿确实变了：正文与原文整体相似度 < 0.98（挡住"一个字没改就交"）。
    返回 (ok, reasons, meta)。
    """
    reasons = []
    if not orig_text.strip():
        return False, ["改写模式必须提供原文（%s.原文.md 或 --orig），否则无法核对改写前后" % stem], {}
    if not path:
        for cand in ("诊断-%s.md" % stem, "%s.诊断.md" % stem, "缺陷清单-%s.md" % stem):
            p = os.path.join(qdir, cand)
            if os.path.isfile(p):
                path = p
                break
    if not path or not os.path.isfile(path):
        return False, ["缺诊断清单（--diagnosis 或 %s/诊断-%s.md）" % (qdir, stem)], {}
    t = read_text(path)
    if not t.strip():
        return False, ["诊断清单为空"], {}
    good = 0
    bad = 0
    for raw in t.splitlines():
        s = raw.strip()
        if not re.match(r"^\s*(?:\d+[.、)]|[-*])\s*\S", raw):
            continue
        qs = QUOTE_RE.findall(s)
        if not qs:
            continue
        if any(_match(q, orig_text) for q in qs):
            good += 1
        else:
            bad += 1
    if good < 3:
        reasons.append("诊断清单中「引文可在原文核到」的缺陷条目 %d 条 < 3 条" % good)
    if bad:
        reasons.append("有 %d 条缺陷引文在原文里核不到（疑似没读原文或编造）" % bad)
    if not re.search(r"改法|修法|改后|替换|改为|删去|换成", t):
        reasons.append("诊断清单未写明确改法（需含 改法/修法/改后/替换 等字样）")
    # 终稿确实变了
    ratio = difflib.SequenceMatcher(None, orig_text[:4000], body[:4000]).ratio()
    if ratio >= 0.98:
        reasons.append("终稿与原文相似度 %.3f ≥ 0.98：实质未改写" % ratio)
    meta = {"orig": os.path.basename(path), "diag_entries": good + bad,
            "diag_verified": good, "change_ratio": round(1 - ratio, 4),
            "rollback_evidence": "original-compared"}
    return (not reasons), reasons, meta


def main():
    setup_io()
    ap = argparse.ArgumentParser(description="v8.4.0 唯一交付闸门（无 hook · 跨 agent 通用）")
    ap.add_argument("file")
    ap.add_argument("--emit", default="")
    ap.add_argument("--no-write-gate", action="store_true", help="兼容参数，v8 无写回动作")
    # v8.3.1 新增：任务规模覆盖（骨架层/设计层只对长篇开书强制）
    ap.add_argument("--grand", action="store_true", help="强制按长篇开书裁定（要求骨架层+设计层）")
    ap.add_argument("--short", action="store_true", help="强制按单章裁定（免除骨架层+设计层）")
    # v8.2.3 新增 / v8.4.0 改判：流程痕迹参数（防跳过——不传或卡里没声明 → 进 missing，判 MISSING 挡交付）
    ap.add_argument("--model", default="", help="执行模型身份（如 deepseek-v4.1-flash / claude-3.5 / none）")
    ap.add_argument("--diagnosis", default="", help="改写任务的诊断文件路径（先诊断后改写）")
    # v8.4.0 新增：改写模式。去AI/改稿不产执行卡与试读，改验「诊断清单 + 原文可核」。
    ap.add_argument("--rewrite", action="store_true",
                    help="改写模式（去AI/改稿）：免执行卡/免试读，需诊断清单，回改须在原文可核")
    ap.add_argument("--orig", default="", help="原文路径（改写模式建议显式给出；不给则自动在质检目录找 <标识>.原文.md）")
    # 以下为 v7 兼容参数，一律忽略，不再参与裁定
    for name in ("mode", "project", "chapter", "genre", "origin", "hits", "stage",
                 "min-change-ratio", "no-hits"):
        ap.add_argument("--" + name, default="", nargs="?", const="")
    ap.add_argument("--audit", action="append", default=[])
    args = ap.parse_args()
    rewrite = bool(getattr(args, "rewrite", False))

    fp = os.path.abspath(args.file)
    print("=" * 64)
    print("# 交付闸门 check_all.py [%s]: %s" % (_skill_version(), fp))
    print("=" * 64)
    errors, blocks, missing = [], 0, []
    is_grand, scale_reason = False, "未判定（执行卡缺失，按单章）"
    if not os.path.isfile(fp):
        print("\u26d4 禁交付：质检稿不存在 %s" % fp)
        sys.exit(1)
    try:
        with open(fp, "rb") as f:
            raw = f.read()
        digest = hashlib.sha256(raw).hexdigest()[:12]
        body = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except (OSError, UnicodeDecodeError) as e:
        print("\u26d4 禁交付：无法读取质检稿 %s" % e)
        sys.exit(1)
    if not raw.strip():
        print("\u26d4 禁交付：质检稿为空")
        sys.exit(1)

    qdir = os.path.dirname(fp)
    workspace = os.path.dirname(os.path.dirname(qdir))
    ddir = os.path.join(workspace, "编辑产物", "设计")
    stem = os.path.splitext(os.path.basename(fp))[0]
    card = os.path.join(ddir, "\u843d\u5730\u6267\u884c\u5361-" + stem + ".md")
    trial = os.path.join(qdir, "\u8bd5\u8bfb\u53cd\u9988-" + stem + ".md")
    # v8.4.0：原文（可选，改写模式必需）—— 有原文时「回改/诊断引文」才可核，不再只靠自我声明
    orig_path, orig_text = find_orig(qdir, stem, getattr(args, "orig", "") or "")

    print("\n\u2500\u2500\u2500 \u2460 \u57fa\u7840\u68c0\u67e5 novel_gate.py \u2500\u2500\u2500")
    ng_out, ng_err, ng_rc = run_script("novel_gate.py", [fp])
    ng = json_line(ng_out, "GATE_JSON:")
    if ng is None:
        errors.append("novel_gate 结构化结果不可解析: " + (ng_err.strip()[:120] or "无输出"))
    else:
        print("  " + (ng_out.splitlines()[1] if len(ng_out.splitlines()) > 1 else ""))
        blocks += ng.get("blocks", 0)

    print("\n\u2500\u2500\u2500 \u2461 \u56db\u6761\u771f\u7ea2\u7ebf content_gate.py \u2500\u2500\u2500")
    cg_out, cg_err, cg_rc = run_script("content_gate.py", [fp])
    cg = json_line(cg_out, "CONTENT_JSON:")
    if cg is None:
        errors.append("content_gate 结构化结果不可解析: " + (cg_err.strip()[:120] or "无输出"))
    else:
        for ln in cg_out.splitlines():
            if ln.strip().startswith("\u25cf") or ln.startswith("## "):
                print("  " + ln.strip()[:200])
        blocks += cg.get("blocks", 0)

    print("\n=== ②b 去AI散文硬闸门 prose_guard.py ===")
    pg_out, pg_err, pg_rc = run_script("prose_guard.py", [fp])
    pg = json_line(pg_out, "PROSE_JSON:")
    prose_blocks = 0
    if pg is None:
        errors.append("prose_guard 结构化结果不可解析: " + (pg_err.strip()[:120] or "无输出"))
    else:
        for ln in pg_out.splitlines():
            if ln.strip().startswith("\u25cf"):
                print("  " + ln.strip()[:200])
        prose_blocks = pg.get("blocks", 0)
        blocks += prose_blocks

    print("\n=== ②c 写法底线闸门 writing_gate.py ===")
    wg_out, wg_err, wg_rc = run_script("writing_gate.py", [fp])
    wg = json_line(wg_out, "WRITING_JSON:")
    writing_blocks = 0
    if wg is None:
        errors.append("writing_gate 结构化结果不可解析: " + (wg_err.strip()[:120] or "无输出"))
    else:
        for ln in wg_out.splitlines():
            if ln.strip().startswith("\u25cf"):
                print("  " + ln.strip()[:200])
        writing_blocks = wg.get("blocks", 0)
        blocks += writing_blocks

    print("\n─── ③ 产物与流程真实性 ───")
    trial_meta = {}
    if rewrite:
        # v8.4.0：改写模式（去AI/改稿）——不产执行卡与试读，改验诊断清单，
        # 且「诊断引文」「回改改前」必须能在原文里核到（旧版改写路径被 check_all 无条件
        # 要三产物卡死，等于招牌功能无法交付）。
        print("  [模式] 改写（--rewrite）：免执行卡/免试读，改验「诊断清单 + 原文可核」")
        ok, reasons, trial_meta = validate_diagnosis(args.diagnosis, qdir, stem, orig_text, body)
        if ok:
            print("  [OK] 诊断清单（≥3 条在原稿可核的缺陷引文 + 明确改法）")
        else:
            missing.extend("诊断清单：" + r for r in reasons)
        trial_ok = ok
        is_grand, scale_reason = False, "改写模式不判任务规模（不改结构）"
        model = "n/a（改写）"
        print("  [SKIP] 执行卡 / 试读 / 骨架层 / 设计层：改写模式不要求")
    else:
        card_text = read_text(card) if os.path.isfile(card) else ""
        model = "none"  # \u9ed8\u8ba4\u503c
        # \u6267\u884c\u6a21\u578b\u8eab\u4efd\uff1a\u4ece\u53c2\u6570\u6216\u6267\u884c\u5361\u8bfb\uff0c\u4e0d\u4f9d\u8d56\u5361\u662f\u5426\u5b58\u5728
        model, model_msg = check_model_identity(args, card_text)
        if model == "none":
            missing.append("\u6267\u884c\u6a21\u578b\u8eab\u4efd\uff1a" + model_msg)
            print("  [缺] " + model_msg + "（判 MISSING：不声明执行模型 → 拒绝交付）")
        # v8.4.0：门槛 400 → 200 字符。一份填全的紧凑卡约 350–400 字，旧门槛会把它判成
        # 「缺执行卡（或内容过短）」，报错还指不到真正原因。真正的内容要求由架构表承担。
        if not card_text or len(card_text) < 200:
            missing.append("\u7f3a \u843d\u5730\u6267\u884c\u5361-" + stem + ".md\uff08\u6216\u5185\u5bb9\u8fc7\u77ed\uff09")
        else:
            if has_arch_table(card_text):
                print("  [OK] \u843d\u5730\u6267\u884c\u5361\uff08\u542b\u67b6\u6784\u8868\uff09")
            else:
                missing.append("\u843d\u5730\u6267\u884c\u5361-\u7f3a\u300c\u53d9\u4e8b\u67b6\u6784\u51b3\u7b56\u8868\u300d\uff08v8.2.0 \u5f3a\u5236\uff09")

            # v8.5.0：本章情绪曲线（卡内字段，验设计是否成立，不判优劣）
            curve_ok, curve_msg, curve_warns = check_emotion_curve(card_text)
            if curve_ok:
                print("  [OK] " + curve_msg)
            else:
                missing.append("落地执行卡-" + curve_msg)
            for w in curve_warns:
                print("  [WARN] " + w)

            # v8.2.3 \u6d41\u7a0b\u75d5\u8ff9\u68c0\u67e5\uff08\u9632\u8df3\u8fc7\uff09\u2014\u2014\u4e0d BLOCK\uff0c\u4f46\u8fdb missing \u2192 \u88c1 MISSING \u62d6\u4ea4\u4ed8\u3002
            # \u6ce8\uff1a\u65e7\u6ce8\u91ca\u5199\u300c\u53ea\u4f5c WARN\u300d\u5df2\u8fc7\u65f6\uff08v8.2.5 \u66fe\u964d\u7ea7\u3001\u968f\u540e\u53c8\u6062\u590d\u4e3a missing\uff09\uff0c
            # \u4ee5\u672c\u884c\u4e0e check_pass_trace/check_style_anchor \u7684 docstring \u4e3a\u51c6\u3002
            trace_issues = []
            sa_ok, sa_msg = check_style_anchor(card_text, workspace)
            if not sa_ok:
                trace_issues.append("\u98ce\u683c\u951a\uff1a" + sa_msg)
            else:
                print("  [OK] " + sa_msg)

            pass_issues = check_pass_trace(card_text)
            for pi in pass_issues:
                trace_issues.append("\u6d41\u7a0b\u75d5\u8ff9\uff1a" + pi)
                print("  [\u7f3a] " + pi + "\uff08\u8fdb missing \u2192 MISSING\uff0c\u62d2\u4ea4\u4ed8\uff09")

            diag_ok, diag_msg = check_diagnosis_before_rewrite(args, fp)
            if args.diagnosis and not diag_ok:
                trace_issues.append("\u8bca\u65ad\u6587\u4ef6\uff1a" + diag_msg)
                print("  [WARN] " + diag_msg)

            if trace_issues:
                missing.extend(trace_issues)

            # v8.3.1：任务规模判定 —— 骨架层/设计层只对「长篇开书/宏大设定」强制。
            # 单章/短篇/创意片段免除（用户 2026-11-19 明确要求：随便写段创意不该被迫造 11 份文件）。
            is_grand, scale_reason = check_task_scale(args, card_text)
            print("  [规模] %s → %s" % ("长篇/宏大设定" if is_grand else "单章/短篇", scale_reason))
            if is_grand:
                # 防跑偏工序痕迹（v9.9.0 · 长篇强制 MISSING，跳过→deliver 拒交付）
                drift_issues = check_drift_guard(card_text, True)
                if drift_issues:
                    missing.extend(drift_issues)
                    for di in drift_issues:
                        print("  [缺] " + di + "（判 MISSING：跳过防跑偏工序 → 拒绝交付）")
                else:
                    print("  [OK] 防跑偏三痕迹（规划依据直引 / 写中三问 / 三处回读）")

                # 设计收尾三痕迹（v9.12.0 · 长篇强制 MISSING，跳过三步→deliver 拒交付）
                finalize_issues = check_design_finalize(card_text, True)
                if finalize_issues:
                    missing.extend(finalize_issues)
                    for fi in finalize_issues:
                        print("  [缺] " + fi + "（判 MISSING：跳过设计收尾三步 → 拒绝交付）")
                else:
                    print("  [OK] 设计收尾三痕迹（①细化防跑偏 / ②全量审核修复 / ③全库梳理清理）")

                # 定形删改痕迹（v9.14.0 · 长篇强制 MISSING，跳过/假数→deliver 拒交付）
                shape_issues = check_final_shape_trace(card_text, body, pg, True)
                if shape_issues:
                    missing.extend(shape_issues)
                    for si in shape_issues:
                        print("  [缺] " + si + "（判 MISSING：定形删改未真做 → 拒绝交付）")
                else:
                    print("  [OK] 定形删改痕迹（声明计数与正文实测一致）")

                # 书级状态校验（v9.16.0 · 长篇强制 MISSING · 防整本书写跑偏）
                book_issues = check_book_state(card_text, body, workspace, qdir, True)
                if book_issues:
                    missing.extend(book_issues)
                    for bi in book_issues:
                        print("  [缺] " + bi + "（判 MISSING：书级兑现未闭环 → 拒绝交付）")
                else:
                    print("  [OK] 书级状态（版本/骨架指纹绑定 + 承诺兑现 + 卷末扫描 + 审计闭环）")

                # 骨架层产物检查（长篇强制 BLOCK）
                skeleton_ok, skeleton_msg = check_skeleton_layer(workspace)
                if not skeleton_ok:
                    blocks += 1
                    print("  [BLOCK] " + skeleton_msg)
                else:
                    print("  [OK] " + skeleton_msg)

                # 设计层产物检查（长篇强制 BLOCK）
                design_ok, design_msg = check_design_layer(workspace)
                if not design_ok:
                    blocks += 1
                    print("  [BLOCK] " + design_msg)
                else:
                    print("  [OK] " + design_msg)
            else:
                print("  [SKIP] 单章任务免除骨架层四件套 + 设计层 16 份文件（不参与裁定）")

        ok, reasons, trial_meta = validate_trial(trial, body, orig_text)
        if ok:
            print("  [OK] 试读反馈（%d 视角各 ≥2 条 + 引文可回溯 + 回改可核[%s]）"
                  % (trial_meta.get("views", 0), trial_meta.get("rollback_evidence", "")))
        else:
            missing.extend("试读反馈：" + r for r in reasons)
    trial_ok = ok
    if errors:
        verdict, code = "ERROR", 1
    elif blocks > 0:
        verdict, code = "BLOCK", 2
    elif missing:
        verdict, code = "MISSING", 3
    else:
        verdict, code = "PASS", 0

    # v8.3.0：形态计数只作诊断，随凭证输出但不参与裁定。
    shape_diagnostics = []
    if cg:
        shape_diagnostics += ["[红线] " + d for d in (cg.get("diagnostics") or cg.get("details") or [])[:8]]
    if pg:
        shape_diagnostics += ["[散文] " + d for d in (pg.get("details") or [])[:8]]
    if wg:
        # writing_gate 的 diags/warns 是整数计数，details 才可能是列表；兼容处理
        wdet = wg.get("details") or wg.get("diagnostics") or []
        if not isinstance(wdet, list):
            wdet = [str(wdet)]
        shape_diagnostics += ["[写法诊断计数 diags=%s warns=%s raw_blocks=%s]" %
                              (wg.get("diags", 0), wg.get("warns", 0), wg.get("raw_blocks", 0))]
        shape_diagnostics += ["[写法] " + str(d) for d in wdet[:6]]

    # v9.10.0：账 / 册 / 本 / 记 类装置诊断（只提示，不参与裁定）
    _ledger = scan_ledger_devices(body)
    if _ledger:
        shape_diagnostics += ["[账册装置] " + h for h in _ledger]

    result = {
        "file": fp, "sha256": digest, "stage": "final", "gate_version": _skill_version(),
        "task_scale": "grand" if is_grand else "short", "scale_reason": scale_reason,
        "mode": "rewrite" if rewrite else "create", "trial": trial_meta,
        "blocks": blocks, "redlines": (cg or {}).get("blocks", 0),
        "prose_blocks": prose_blocks,
        "writing_blocks": writing_blocks,
        "shape_diagnostics": shape_diagnostics[:24],
        "trial_ok": trial_ok, "missing": missing[:16],
        "verdict": verdict, "deliverable": (code == 0),
        "model": model if model != "none" else "",
        "ts": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
    }
    line = "GATE_RESULT: " + json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    print("\n\u2500\u2500\u2500 \u2463 \u603b\u88c1\u5b9a \u2500\u2500\u2500")
    print(line)
    print({0: "\u2705 PASS \u2014 \u6d41\u7a0b\u771f\u5b9e\u6027\u9a8c\u8bc1\u901a\u8fc7\uff08\u4ea7\u7269\u9f50\u5907\u3001\u67b6\u6784\u8868\u3001\u8bd5\u8bfb\u771f\u5b9e\u56de\u6539\uff09\uff1b\u5f62\u6001\u6307\u6807\u4ec5\u4f5c\u8bca\u65ad",
           1: "\u26d4 ERROR \u2014 \u8fd0\u884c\u9519\u8bef\uff0c\u7981\u4ea4\u4ed8",
           2: "\u26d4 BLOCK \u2014 \u57fa\u7840\u53ef\u8bfb\u6216\u9aa8\u67b6/\u8bbe\u8ba1\u5c42\u4ea7\u7269\u672a\u9f50\uff08\u6d41\u7a0b\u771f\u5b9e\u6027\u4e0d\u8fc7\uff09",
           3: "\u26d4 MISSING \u2014 \u4e09\u6837\u4ea7\u7269\u6216\u8bd5\u8bfb\u56de\u6539\u4e0d\u5408\u683c"}[code])
    if missing:
        for m in missing[:16]:
            print("   \u25cf " + m)

    if args.emit:
        out = args.emit if os.path.isabs(args.emit) else os.path.join(qdir, args.emit)
        if os.path.abspath(HERE).lower() in os.path.abspath(out).lower():
            print("[check_all] 拒绝写入 Skill 包内", file=sys.stderr)
        else:
            try:
                io.open(out, "w", encoding="utf-8").write(
                    json.dumps(result, ensure_ascii=False, indent=2))
            except OSError as e:
                print("[check_all] --emit 写入失败: %s" % e, file=sys.stderr)
    sys.exit(code)


if __name__ == "__main__":
    main()
