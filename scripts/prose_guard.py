# -*- coding: utf-8 -*-
# 散文形态诊断器（v8.3.0 · 由 BLOCK 闸门降级为 DIAG 诊断）
# 降级依据（2026-11-19 跨模型审核）：P1/P2/P3 是从混元优化会话测试稿提取的形态正则，
#   - 实测把 deepseek 达标样本（good_sample_qiyoupu 70%+）判 BLOCK×3、真人 100% 稿判 BLOCK×4；
#   - 形态正则可被模型照着凑（塞「拿不准」、删破折号即过），凑出来的稿子更规整、更像 AI；
#   - 与 skill 自身「形态旋钮不是判据」的实验结论冲突。
#   故：一律不再阻断交付，只输出诊断计数供写作时参考。强制层收敛到「流程真实性」。
# 保留三种形态计数 + 替读者推理句，均为 DIAG：
#   1) 连贯反思 / 反事实假设句（cf）
#   2) 文艺破折号 ——（dash）/ 省略号（ellipsis）
#   3) 人味认知噪音（noise）/ 替读者推理句（explain）
# 输出 PROSE_JSON 一行 + 可读 ● 行；blocks 恒为 0，exit 恒 0（诊断不阻断）。
# 兼容：旧字段 blocks/cf/dash/... 全部保留，调用方无需改解析；新增 mode="DIAG"。
import io
import json
import re
import sys

# 连贯反思 / 反事实假设句（朱雀强指纹，单句即可腰斩人工率）
# 修复（2026-11-17）：
#  - 「准说/准会」改为必须落在反事实语境（前面 10 字内有 要是/如果/假如/照…说 等），
#    否则「苗一准说」这类「人名+说」的对话标签会被误杀（回归样本 good_sample_qiyoupu.txt 实测命中）。
#  - 「约莫/估摸/没准」从本表移除：它们是普通不确定标记，同时出现在 NOISE（P3）表里，
#    agent 为满足 P3 而写的合法噪音会被 P1 反手拦下（两张表自相矛盾）。
CF = [
    r"要是.{0,12}(就|准|会|也|该)", r"如果.{0,12}(就|准|会)", r"假若.{0,8}(就|那么)",
    r"假如.{0,8}(就|那么)", r"假设.{0,8}(就|那么)",
    r"想(她|他|它|自己).{0,10}(也|那样|这么|当年)", r"我妈要是", r"他要是", r"她要是",
    r"(?:要是|如果|假如|假若|照这么看|这么说)[^。！？\n]{0,10}(?:准说|准会|准是)",
    r"想必",
    r"好像.{0,12}(知道|觉得|明白|在想)", r"仿佛.{0,10}(明白|知道|看见)",
    r"念头", r"心里想", r"暗想", r"思忖",
    r"忽然想起.{0,12}(也|当年|那时候)", r"忽地想起.{0,12}(也|当年|那时候)",
]
# 干净人味认知噪音（名字滞后自纠 / 个人离题 / 不确定标记）—— v9 推到 100% 的杠杆
# 修复（2026-11-17）：补合法滞后自纠的同义写法（起初/先…才看清/看错/弄错/想岔），
# 旧表只认「后来才知道」「先只当」两种固定词面，语义等价的正常表达被误判为「噪音为零」。
NOISE = [
    r"后来才知道", r"先只当", r"顺嘴提一嘴", r"不相干", r"记不清", r"记错了", r"记差了",
    r"大概", r"好像是", r"估摸", r"约莫", r"没准", r"也记不得", r"说不好", r"拿不准",
    r"歪打正着", r"凑合", r"将将",
    # 2026-11-17 再补：合法的不确定标记同义写法（旧表只认"记不清/说不好"）
    r"想不起", r"想不记", r"想不起來", r"记不起", r"想不起来", r"没印象",
    r"不知道.{0,6}(干什么|做什么|干啥的)", r"说不上来", r"搞不清", r"闹不清",
    r"起初(?:只当|以为|看成|看错|就)", r"起初看", r"开始(?:只当|以为)",
    r"(?:走近|凑近|上前|低头|抬头)[^。！？\n]{0,10}才(?:看清|看出|看清了|看明白)",
    r"(?:才|才)看(?:清|出)来", r"看错了", r"弄错了", r"认错了", r"想岔了", r"记岔了",
    # 2026-11-18 补：事件内认知中断（不触碰前史，兼容 withholding）。
    # 实测矛盾：P3 逼 agent 写「记不清上辈子…」这类直接告知前史的句子，
    # 而事件层审计要求删掉它。这一类中断来自**当前动作本身**，不交代任何身世：
    # 数到一半停住 / 报数改口 / 拿不准某痕迹归属 / 够不着 / 认不出具体是谁。
    r"数到.{0,8}(?:停|乱|断|记不)", r"报了个.{0,6}(?:停住|改口|又改)",
    r"改了口", r"数不清", r"数不出来", r"报到一半",
    r"拿不准.{0,16}(?:是|谁|哪个)", r"分不清.{0,10}(?:是|谁|哪个)",
    r"够不着", r"够不到", r"没够着",
]
CF = [re.compile(p) for p in CF]
NOISE = [re.compile(p) for p in NOISE]

# 替读者推理（v8.2.13 新增 · 唯一被数据支持的人工率杠杆）
# 依据 2026-11-18 实测：v8.2.12 那轮得人工 24.5%（前五轮恒 0）。
# 逐条比对发现，agent 稿与我的对照稿（15.98%）的关键差异不是 E1-E4 更全
# （E2/E4 反而更弱），而是**解释句**：agent 稿全篇零解释句，我的稿有一处
# 「补这块席子的人得跪着，手从底下伸上去才缝成这样」——作者跳出来替读者下结论。
# 事件层正样本《方》同样零解释句：只给物理状态，不说因果。
#
# 判据只抓「叙述者替读者推理」的固定句式，不碰人物对话里的「得/要/才能」
# （那是人物在说话，是合法内容）。
EXPLAIN = [
    # 「……的人得/要/才能……才……」：作者推出前人动机
    r"[^。！？\n“”]{0,14}的人(?:得|要|只能|才会|才能)[^。！？\n]{0,24}才",
    # 「这是……的意思/说明/意味着」：给动作下定义
    r"这是[^。！？\n]{0,16}(?:的意思|说明|意味着)",
    r"(?:这|那)(?:就是|便是)[^。！？\n]{0,18}(?:的意思|的意思)",
    # 「原来/正是/其实」+ 认知动词：点破
    r"原来[^。！？\n]{0,14}(?:是|就是)", r"其实[^。！？\n]{0,12}(?:是|就是)",
    # 「他不知道…但他知道」这类替读者区分
    # 修复（2026-11-18）：**整条删除**。实测误杀第1章正文——
    # 「他不知道optima是什么，但他知道那道题」是**人物的认知对照**（不知A但知B），
    # 属人设核心信息，不是作者替读者推理。判据无法区分这两者，故不判。
    # 「原来/其实是」「X 的人得…才…」两类已能覆盖真正的替读者推理句。
    # 「才明白/才意识到」在叙述句（非对话）。
    # 修复（2026-11-18）：**排除「才(知道)」**——「后来我才知道…」是叙事时间推进，
    # 也是 P3 认可的滞后自纠（good_sample_soul 实测人工 100% 用了这句）。
    # 原规则把它当顿悟 → 误杀正样本。只留「才明白/才意识到」这类认知顿悟。
    r"(?:才|这才)(?:明白|意识到)[^。！？\n]{0,18}[。！？]",
]
EXPLAIN = [re.compile(p) for p in EXPLAIN]


def setup_io():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def load_body(path):
    try:
        with io.open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            t = f.read()
    except OSError:
        return ""
    # 去掉 markdown 标题行与 yaml frontmatter，只留散文正文。
    # 修复（2026-11-17）：旧实现把「任何以 --- 开头的行」当 frontmatter 起点，
    # 一旦正文里出现 markdown 分隔线（中文网文分场景极常见），
    # 其后全部内容被丢弃 → P1/P2/P3 对后半篇完全不检测（fail-open）。
    # 现在：只有「文件第一行就是 ---」且能找到配对结束行时，才当 frontmatter。
    lines = t.splitlines()
    if lines and lines[0].strip() == "---":
        end = None
        for i, ln in enumerate(lines[1:], 1):
            if ln.strip() == "---":
                end = i
                break
        if end is not None:
            lines = lines[end + 1:]
    out = [ln for ln in lines if not ln.strip().startswith("#")]
    return "\n".join(out)


def first_examples(text, patterns, k=2):
    hits = []
    for p in patterns:
        for m in p.finditer(text):
            seg = text[max(0, m.start() - 6): m.end() + 6]
            seg = re.sub(r"\s+", "", seg)
            if seg and seg not in hits:
                hits.append(seg)
            if len(hits) >= k:
                return hits
    return hits


def main():
    setup_io()
    if len(sys.argv) < 2:
        print("PROSE_JSON: " + json.dumps({"blocks": 1, "error": "no file"},
                                          ensure_ascii=False))
        return 2
    fp = sys.argv[1]
    body = load_body(fp)
    if not body.strip():
        print("PROSE_JSON: " + json.dumps({"blocks": 1, "error": "empty"},
                                          ensure_ascii=False))
        return 2

    dash = body.count("——")
    ellipsis = body.count("……") + body.count("...")
    cf = sum(len(p.findall(body)) for p in CF)
    noise = sum(len(p.findall(body)) for p in NOISE)
    explain = sum(len(p.findall(body)) for p in EXPLAIN)

    # v8.3.0：形态计数全部降级为 DIAG 诊断，不再计入 blocks、不再阻断交付。
    details = []
    if cf >= 1:
        ex = first_examples(body, CF)
        details.append("连贯反思/反事实假设句 ×%d：%s"
                       % (cf, "、".join("「%s」" % e for e in ex)))
    if explain >= 1:
        ex = first_examples(body, EXPLAIN)
        details.append("替读者推理/点破句 ×%d：%s"
                       % (explain, "、".join("「%s」" % e for e in ex)))
    if dash >= 2:
        details.append("文艺破折号 —— ×%d" % dash)
    if ellipsis >= 3:
        details.append("省略号 …… ×%d" % ellipsis)
    if noise == 0:
        details.append("人味认知噪音为零（无名字自纠/离题/不确定）")

    for d in details:
        print("○ [DIAG] " + d)
    result = {
        "mode": "DIAG",
        "blocks": 0,
        "cf": cf, "dash": dash, "ellipsis": ellipsis, "noise": noise,
        "explain": explain,
        "details": details,
    }
    print("PROSE_JSON: " + json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
