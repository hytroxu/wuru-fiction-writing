# 伍入小说写作（Wuru Fiction Writing）

![license](https://img.shields.io/badge/license-MIT-green.svg)
![version](https://img.shields.io/badge/version-9.17.0-blue.svg)
![stars](https://img.shields.io/github/stars/hytroxu/wuru-fiction-writing.svg)
![forks](https://img.shields.io/github/forks/hytroxu/wuru-fiction-writing.svg)

> **把"太AI了"变成"像人写的"——一个本地运行、无需 API Key 的中文小说写作技能。**

从零写小说、去AI味、改稿、审稿、评稿，一个技能包全包。本地 Python 3.7+ 即可跑，不联网、不依赖任何模型 API。

---

## 30 秒上手

```bash
# 1. 把技能目录放进任意支持 skill 的 agent（Cursor / Claude Code / DeepSeek / 本地 agent 均可）
git clone https://github.com/hytroxu/wuru-fiction-writing.git

# 2. 在你的 agent 里对 SKILL.md 说：
#    「帮我把下面这段 AI 文去AI味，只输出干净正文」
#    agent 会按流程执行，最后跑 deliver.py
python <SKILL_DIR>/scripts/deliver.py <WORKSPACE>/编辑产物/质检/第N章.md

# 3. 看到 READY: PASS，就是交付了
```

| 需求 | 怎么说 | 走哪条流程 |
|------|--------|-----------|
| 从零写小说 | 「帮我写一章，题材是……」 | 六步写新章流程 |
| 去AI味 / 修改 | 「这段太AI了，说人话」 | `--rewrite` 改写流程 |
| 故事策略 | 「这个剧情怎么设计」 | 故事策略（story/） |
| 审稿 / 评稿 | 「帮我审稿，指出问题」 | 文学批评流程 |

---

## 这是什么

一个本地运行的写作技能包。它不是"帮你写几段漂亮文字"，而是**把写作流程管起来**：拆方法、落执行卡、逐段写、三视角试读、独立审计，最后只有通过交付闸门才交稿。

核心理念：**强制层 = 流程真实性**。形态规则（明喻公式、否定排比、句长配额等）全部降级为 DIAG 诊断——因为它们会误杀真人稿、还会被模型照着凑，凑出来更规整更像 AI。真正强制的是"流程有没有真的跑起来"。

## 它能做什么

- **从零写作**：写小说、网文章节、短篇，从开篇钩子到成稿，有完整流程兜底。
- **修改 / 去AI味**：把"太AI了、说人话"的稿件改写成自然人写的正文。不是换词，是按真人写作的分布重写。
- **故事策略**：剧情设计、经典桥段重构、写前访谈，帮你把"想写什么"想清楚再动笔。
- **审稿 / 评稿**：对已有稿件做文学批评与审稿意见，指出问题在哪、为什么、怎么改。

## 触发词

去AI、去AI味、AI味重、太AI了、说人话、小说评审、审稿意见、文学批评、修改稿件、修订小说、帮我写、写一章、网文体检、短篇小说、开篇钩子、经典桥段、桥段重构、剧情引擎、先搜、参考作品、模仿风格。

收到唤醒词「去AI」时，会静默执行完整流程，只输出一段干净正文。

## 13 个脚本各做什么

技能包的 `scripts/` 下有 13 个脚本，各司其职：

- **`deliver.py`** — 唯一交付入口，汇总所有闸门，只有 `READY: PASS` 才能交付。
- **`check_all.py`** — 全量检查（`--grand` 长篇 / `--short` 单章 / `--rewrite` 改写）。
- **`novel_gate.py`** — 基础可读（空稿 / 无段落 / 非 UTF-8），**唯一会 BLOCK 的形态项**。
- **`content_gate.py`** — 认知标记 + 真红线（明喻公式 / 否定排比 / 整句复写 / 物件特写），DIAG 诊断。
- **`prose_guard.py`** — 散文指纹（人味认知噪音：名字自纠 / 离题 / 不确定），DIAG 诊断。
- **`writing_gate.py`** — 魂穿视角 / 开篇钩 / 白描 / 同义反复 / 情绪牵引，DIAG 诊断。
- **`count_metrics.py`** — 纯统计（汉字 / 段落 / 句 / 句长 / 字种 / 引号），只作参考不作判据。
- **`cross_chapter_scan.py`** — 跨章扫描（逐字复写 / 高频装置 / 开篇收尾形状同构），DIAG 诊断。
- **`audit_delivery.py`** — 用户侧独立验收。
- **`pack.py`** — 打包结构自检（两级目录合规）。
- **`regress.py`** — 回归测试（58 项关键不变量）。
- **`verify_output.py`** — 输出校验。
- **`continuity_gate.py`** — 已停用（v8.0.0 配额校验全部删除）。

## 六步流程（写新章）

1. 做逐段执行卡（`references/execution-card-spec.md`）：架构决策表 + 逐段指令 + 本章情绪曲线
2. 读风格锚：用户自己写的真实文字；没有就明说，不编
3. 只看当前段卡，逐段写正文
4. 3 视角试读：每视角 ≥2 条带引文反馈，至少 1 条改前≠改后的回改
5. 落盘 + 隔离上下文子代理四维度审计；非 PASS 内部改到 PASS
6. 跑交付闸门，只有 `READY: PASS` 才交稿

```bash
python "<SKILL_DIR>/scripts/deliver.py" "<WORKSPACE>/编辑产物/质检/第N章.md"
```

改写 / 去AI走另一条（免执行卡与试读，要原文 + 诊断清单）：

```bash
python "<SKILL_DIR>/scripts/deliver.py" "<WORKSPACE>/编辑产物/质检/第N章.md" --rewrite
```

## 交付闸门会拦什么

实测：不合规的稿子会被拦下并列出具体缺失项，例如：

```
NOT READY — 禁止交付，须先修复以下问题：
  ● 缺产物：落地执行卡-第1章.md
  ● 缺产物：试读反馈-第1章.md
  ● 闸门字段 verdict='BLOCK'（应为 'PASS'）
  ...
```

跳过流程直接写正文 → 必然 NOT READY。老实跑完 → READY PASS。凭证只认脚本跑出来的，手写 `GATE_RESULT` 不被采信。

## 目录结构

```
wuru-fiction-writing/
├── SKILL.md              # 写作主流程
├── README.md              # 本文件
├── references/           # 44 个参考文件：去AI契约、rubric、风格规则、防跑偏、正误路径、设计规格等
├── quai/                 # 8 个语言层校准文件（含 human-noise 散文指纹工艺）
├── story/                # 8 个故事策略文件（剧情引擎、桥段重构、写前访谈）
└── scripts/              # 13 个脚本：交付闸门、全量检查、跨章扫描、回归测试等
```

## 交付前检查清单

跑 `deliver.py` 前，把这几项对一遍，缺一项闸门就会拦：

- **执行卡**：必须有「叙事架构决策表」（markdown 表格，8 列至少填 6 列）+ 本章情绪曲线（≥3 节点，章末落钩）+ 卡首 4 项声明（执行模型 / 风格锚 / 第 2 遍 / 第 3 遍）。
- **试读反馈**：3 个视角（目标读者 / 非目标读者 / 编辑），每个视角 ≥2 条带正文引文的反馈；引文必须能在正文里找到。
- **回改留痕**：表格形式（# | 反馈 | 改前片段 | 改后片段 | 依据/改了什么），改后片段要落在正文或标注已删。
- **正文**：汉字 ≥30、至少 2 个段落（`novel_gate.py` 会拦空稿 / 过短 / 单段）。

## 常见问题

- **要 API Key 吗？** 不要。本地 Python 3.7+，不联网、不调模型 API。
- **支持哪些 agent？** 任何能读 `SKILL.md` 并执行脚本的 agent 都能用：Cursor、Claude Code、DeepSeek、本地脚本 agent 等。
- **能换风格锚吗？** 能。用你自己写的真实文字当风格锚，效果最好；skill 不会替你编风格。
- **能只去AI不改内容吗？** 能，走 `--rewrite` 流程，保留你的剧情与人物，只重写语言分布。

## 诚实边界

**不保证 AI 检测器分数。** 检测器测的是模型输出分布，规则改不了根。
能改善的只有：用你自己的真实文字当风格锚，和写完真的读一遍并回改。
内容质量的最终判断归读者与作者，不归脚本。