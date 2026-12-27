# -*- coding: utf-8 -*-
"""认知标记 + 真红线检测（v8.1.0 · 恢复人机区别十诫的机械可判部分）。

v8.0.0 把「形态配额」和「人机区别十诫」一起删了，导致 AI 检测器判回 100%。
本版只恢复十诫里**机械可判的认知标记**（禁忌红线词 / 心理直陈 / 解释句式），
密度项（了着过、的地）只作诊断输出、不作 BLOCK。

**永久不检测**：句长、段长、方差、碎片句数、长句占比、形容词/他字密度、
标点统一度、方言词种类、字种比、对话占比、景物词——这些配额会把文本逼成新的规整模板。
来源与理由见 references/human-vs-ai.md。
"""
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LEXICON = os.path.join(os.path.dirname(HERE), "references", "lexicon.json")

FALLBACK_DETAILS = [
    "边角卷起来", "卷了边", "边角翘起", "边上翘起来", "翘起一角", "翘了起来",
    "杯口缺了一块", "缺了一块", "缺角", "豁口", "缺了口",
    "点出两个灰点", "两个灰点", "灰点", "压出一道浅印", "一道浅印", "浅印",
    "看页脚折过的角", "折过的角", "页脚折过", "起毛", "磨亮", "磨破",
    "细小的划痕", "一道浅痕", "浅痕", "边角发黄", "微微泛白", "落了点灰",
    "几道旧印子", "旧印子", "茶渍结在杯壁", "杯壁上有褐色的茶渍",
]

SIMILE_OPEN = ("仿佛", "如同", "好像", "恰似", "宛若", "像是")
SIMILE_CLOSE = ("一般", "似的", "一样", "般")
NEG_PAIRS = (("不是", "而是"), ("不仅", "反而"), ("不只", "反倒"),
             ("既不", "也不"), ("并非", "而是"), ("不光", "反倒"))
SENT_END = re.compile(r"[。！？!?；;]+")
CJK = re.compile(r"[\u4e00-\u9fff]")
QUOTE_RE = re.compile(r"[“\"「『]([^”\"」』]{2,})[”\"」』]")

# ---- v8.1.0：十诫认知标记（机械可判部分）----
# 禁忌红线词：心理直陈 / 顿悟式解释，命中即报（v8.3.0 起为 DIAG，不阻断交付）
MIND_REDLINES = (
    "忽然觉得", "突然意识到", "心中一动", "原来如此", "不由得感到",
    "他忽然明白", "她忽然明白", "下意识觉得", "仿佛整个世界",
    "突然明白", "这才意识到", "终于明白", "豁然开朗",
)
# 解释句式 / 替代动作：命中即报（v8.3.0 起 DIAG）
EXPLAIN_REDLINES = (
    "他决定", "她决定", "决定要", "决定去", "决定离开", "决定先",
    "原来是这样", "原来……", "用沉默抗议", "用沉默表达",
)
# 心理直陈标记（对话后接内心）：高置信词，命中即报（v8.3.0 起 DIAG）
MIND_TELL = ("他想道", "她想道", "他心想", "她心想", "心里暗想", "心中暗想")
# 诊断项（不 BLOCK）：解释性连词
CONNECT = ("因为", "所以", "因此", "于是", "由此可见", "总而言之")
# 诊断阈值（只报数，不裁定）
TENSE_HINT = 10.0    # 了/着/过 每百字
PARTICLE_HINT = 13.0  # 的/地 每百字


def setup_io():
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def load_details():
    try:
        with io.open(LEXICON, "r", encoding="utf-8") as f:
            d = json.load(f)
        words = d["common"]["banned_details"]
        if isinstance(words, list) and words:
            return words
    except Exception as e:
        print("[content_gate] 词库加载失败，退回内置表: %s" % e, file=sys.stderr)
    return FALLBACK_DETAILS


def only_cjk(s):
    return "".join(CJK.findall(s))


def check_simile(text):
    """红线 1：同句配对的书面明喻公式。口语土比方（布也怕疼）不算。"""
    r = []
    for sent in SENT_END.split(text):
        for o in SIMILE_OPEN:
            if o not in sent:
                continue
            tail = sent.split(o, 1)[1]
            for c in SIMILE_CLOSE:
                if c in tail:
                    r.append(("BLOCK", "红线1 明喻公式：%s…%s —— 改用具体动作/物件/体感"
                              % (o, c)))
                    break
            break
    return r[:3]


def check_neg_pair(text):
    """红线 2：否定排比。单句「不是花纹。」不含而/反而，不拦。"""
    r = []
    for sent in SENT_END.split(text):
        for a, b in NEG_PAIRS:
            if a in sent and b in sent:
                r.append(("BLOCK", "红线2 否定排比「%s…%s…」——拆成短陈述句" % (a, b)))
                break
    return r[:3]


def check_repeat(text, paras):
    """红线 3：整句完全复写、整段复写、相邻段近似复写。

    v8.1.0：先按换行分段再切句。旧版直接对全文 split，遇到「结尾开口」
    （破折号/省略号收尾，不以句号结束）会把上一段末句与下一段首句粘成一句，
    导致重复句检测失效——实测注入「针穿了，又搁下…」两遍仍返回 PASS。
    """
    import difflib
    r = []
    sents = []
    for line in text.splitlines():
        sents.extend(only_cjk(s) for s in SENT_END.split(line))
    seen, dup = {}, []
    for s in sents:
        if len(s) < 12:
            continue
        seen[s] = seen.get(s, 0) + 1
        if seen[s] == 2:
            dup.append(s[:20])
    if dup:
        r.append(("BLOCK", "红线3 整句复写 %d 处：%s" % (len(dup), "、".join(dup[:3]))))
    norm = [only_cjk(p) for p in paras if len(only_cjk(p)) >= 20]
    pseen, pdup = set(), []
    for p in norm:
        if p in pseen:
            pdup.append(p[:20])
        pseen.add(p)
    if pdup:
        r.append(("BLOCK", "红线3 整段复写 %d 处" % len(pdup)))
    for i in range(len(norm) - 1):
        if difflib.SequenceMatcher(None, norm[i], norm[i + 1]).ratio() > 0.88:
            r.append(("BLOCK", "红线3 相邻两段近似复写（第%d/%d段）" % (i + 1, i + 2)))
            break
    return r[:3]


def check_useless_details(text, details, diags=None):
    """红线 4：物件自身旧痕的装饰性特写。

    修复（2026-11-17，两轮）：
    ① 第一版是**纯词面子串匹配**（`x in text`），完全不看这个物件有没有为人物干活
       —— 而红线4 的原意正是「物件必须为角色干活」。结果：在干活的物件也被拦。
    ② 第二版改成「句子里有动作词就放行」，又太松：把"折"列进动作词后，
       「纸角折过，折痕那里已经软了」这种纯物件陈列句照样放行（用户实测指出）。
    现在改为**分句级 + 人物成分**判定：
       · 先把正文切成句，再把每句按逗号切成小分句；
       · 命中特写词的小分句里，若有**人物成分**（人称代词 / 人物身体部位 / 人物动作）→ 放行；
       · 若该小分句通篇只有物件与它的状态（没有人物）→ 判 BLOCK。
       判据只用硬信号，不设阈值、不做数值统计、不进配额。
    """
    # 人物成分：人称代词 / 身体部位 / 人物动作（须与人称同句出现才算）
    PERSON = (
        "他", "她", "我", "你", "阿弃", "咱",
        "手", "指", "掌心", "拇指", "喉", "眼", "肩", "脚", "腿", "腰", "胸", "背",
        "脸", "头", "身", "心", "掌", "腕", "膝", "肚",
    )
    sents = [s for s in re.split(r"[。！？!?\n；;]+", text) if s.strip()]
    hits = []
    for s_idx, s in enumerate(sents):
        next_sent = sents[s_idx + 1] if s_idx + 1 < len(sents) else ""
        clauses = [c for c in re.split(r"[，、；]+", s) if c.strip()]
        # 2026-11-17 追加：**小分句**级判「纯物件状态句」——
        # 「纸角折过，折痕那里已经软了」这种分句里通篇只有物件与状态、没有任何人物成分，
        # 是纯白描（词表外的旧痕词也逃不掉这层，所以**独立于红线4 词表**运行）。
        # 判为**诊断不裁定**：红线4 是词表制，未声明的判据不进 BLOCK（见 SKILL.md〈二〉纪律）。
        for idx, c in enumerate(clauses):
            if len(re.findall(r"[\u4e00-\u9fff]", c)) < 6:
                continue
            if any(p in c for p in PERSON):
                continue
            if not any(k in c for k in ("角", "痕", "印", "斑", "渍", "灰", "毛", "绣", "漆", "锈",
                                        "发白", "发黄", "泛白", "软了", "翘")):
                continue
            # 该物件特写是否被**后一小句的人物动作**承接（他压住它／他捏皱了它…）？
            # 承接 → 物件在干活 → 放行；不承接 → 纯陈列 → 提示。
            tail = "".join(clauses[idx + 1:]) + next_sent
            if any(p in tail for p in PERSON):
                continue
            diags.append("纯物件状态句（无人物成分，疑白描）：%s" % c.strip()[:40])
        found = [x for x in details if x in s]
        if not found:
            continue
        for c in clauses:
            sub = [x for x in details if x in c]
            if not sub:
                continue
            if any(p in c for p in PERSON):
                continue          # 该小分句有人物成分 → 物件在干活 → 放行
            hits.extend(sub)
    if hits:
        uniq = []
        for h in hits:
            if h not in uniq:
                uniq.append(h)
        return [("BLOCK", "红线4 无用物件特写：%s（物件必须为角色干活：绑身体感受/心境/事件/回勾，"
                         "只做静态陈列即删）" % "、".join(uniq[:5]))]
    return []


def check_cognitive_marks(text):
    """十诫认知标记：心理直陈/顿悟解释/替代动作。

    修复（2026-11-17）：原实现「出现即 BLOCK」，但 SKILL.md〈二〉明写
    「参与裁定的只有 4 条红线 + P1/P2/P3」，这第 5 类从未在文档声明过，
    且「他决定」「忽然明白」是任何中文小说的日常词 → 正常写法被拦、
    agent 还不知道边界在哪（会为躲词而写怪句）。
    现在降级为「诊断不裁定」：只在文末提示，不进 blocks，不影响交付。
    """
    r = []
    for w in MIND_REDLINES + EXPLAIN_REDLINES + MIND_TELL:
        if w in text:
            r.append(("DIAG", "十诫柒/玖 认知标记「%s」——只写动作，删掉解释或心理" % w))
    return r[:8]


def cognitive_diagnosis(text):
    """只报数、不裁定：了着过 / 的地密度、解释性连词数。"""
    hz = len(only_cjk(text))
    if hz < 80:
        return {}
    tense = (text.count("了") + text.count("着") + text.count("过")) / hz * 100
    part = (text.count("的") + text.count("地")) / hz * 100
    conn = sum(text.count(w) for w in CONNECT)
    return {
        "tense_per_100": round(tense, 2),
        "particle_per_100": round(part, 2),
        "connectives": conn,
        "tense_hint": "了/着/过 %.2f%%/百字（提示线 %.0f%%）——核十诫壹" % (tense, TENSE_HINT)
                      if tense > TENSE_HINT else "",
        "particle_hint": "的/地 %.2f%%/百字（提示线 %.0f%%）——核十诫贰" % (part, PARTICLE_HINT)
                         if part > PARTICLE_HINT else "",
        "connective_hint": "解释性连词 %d 处——核十诫柒" % conn if conn >= 3 else "",
    }


def main():
    setup_io()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python content_gate.py <正文.md>")
        sys.exit(1)
    fp = os.path.abspath(args[0])
    try:
        with io.open(fp, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        print("CONTENT_ERROR: %s" % e)
        sys.exit(1)
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    blocks = []
    diags = []
    for fn in (lambda: check_simile(text),
               lambda: check_neg_pair(text),
               lambda: check_repeat(text, paras),
               lambda: check_useless_details(text, load_details(), diags),
               lambda: check_cognitive_marks(text)):
        try:
            for level, msg in fn():
                if level == "BLOCK":
                    blocks.append(msg)
                else:
                    diags.append(msg)
        except Exception as e:
            blocks.append("content_gate 检测异常（fail-closed）: %s" % e)
    diag = cognitive_diagnosis(text)
    print("# 认知标记 + 真红线 content_gate.py (v8.1.0): %s" % fp)
    print("汉字 %d ｜ 段落 %d" % (len(only_cjk(text)), len(paras)))
    if diag:
        print("诊断（不裁定）：了着过 %.2f%%/百字 ｜ 的地 %.2f%%/百字 ｜ 解释连词 %d"
              % (diag["tense_per_100"], diag["particle_per_100"], diag["connectives"]))
        for k in ("tense_hint", "particle_hint", "connective_hint"):
            if diag.get(k):
                print("  ○ " + diag[k])
    if blocks:
        # v9.10.5：标签同步 v8.3.0 的降级口径。旧标题打 BLOCK 计数标题，
        # 而同一份结果的 CONTENT_JSON 是 "mode":"DIAG","blocks":0 —— 控制台说拦了、
        # 机器说没拦，作者据此以为要重写。现与 writing_gate 的「[DIAG·原BLOCK]」对齐。
        print("\n## 红线命中（%d 项 · 诊断形态，不阻断交付）" % len(blocks))
        for m in blocks:
            print("  ● " + m)
    else:
        print("\n## 认知标记与红线全部清零")
    if diags:
        print("\n## 诊断（不裁定 · 不影响交付）")
        for m in diags:
            print("  ○ " + m)
    # v8.3.0：4 条真红线由 BLOCK 降级为 DIAG 诊断形态，不再阻断交付。
    # 依据：真人 100% 稿实测被 content_gate BLOCK×3；红线是词面形态正则，可被照着凑、
    # 会误杀合法写法。强制层收敛到流程真实性，红线只作写作提示。
    diags = list(blocks) + diags
    blocks = []
    result = {"file": fp, "mode": "DIAG", "blocks": 0, "details": [],
              "diagnosis": diag, "diagnostics": diags[:16],
              "verdict": "DIAG"}
    print("CONTENT_JSON: " + json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    sys.exit(0)


if __name__ == "__main__":
    main()
