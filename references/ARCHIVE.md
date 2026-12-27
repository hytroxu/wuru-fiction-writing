# 归档索引（v8.0.0 建立 · 2026-11-16 三层重构更新 · 2026-11-26 补 story 层）

> **2026-11-16 更新（以此为准）**：原「一律归档失效」已拆成**三层**，不要再把它们混为一谈：
>
> | 层 | 含义 | 是否进闸门 |
> |---|---|---|
> | 生效层 | `SKILL.md`（含〈〇之前·故事骨架层〉〈一之一·审稿流程〉）+ `execution-card-spec.md` + `style-anchor.md` + `trial-read.md` + `redlines.md` + `subagent-review.md` + `scripts-cheatsheet.md` + `human-vs-ai.md` + `deai-contract.md` + `craft-from-corpus.md` + `design-spec.md` | **唯一强制判据是 `deliver.py` 的流程真实性校验**（产物/架构表/试读/回改可核）。四条红线与 P1/P2/P3 自 v8.3.0 起为 **DIAG 诊断**，不再裁定 |
> | **参考层** | 创作工艺可用（判断方法、正反例、诊断维度、步骤）；**数值配额/阈值/审计表/必交产物清单作废** | **不进闸门、不作 BLOCK 判据** |
> | ~~归档层~~ | v7 的数值配额与审计 machinery。**v9.10.7 已整体移出包**，仍在用的工艺并入了执行链内文件（去向见下） | 已不存在 |
>
> 参考层文件顶部有「参考层（2026-11-16 恢复）」+「正文措辞警报」横幅；
> 正文中残留的「强制/必须/BLOCK/配额」均为 v7.x 存档措辞，**不是现行判据**。

## 参考层（工艺可用、配额作废）

- `case-notes.md`、`checklists.md`、`craft-playbook.md`、`craft-tools.md`
- `design-detail-spec.md`、`dialogue-craft.md`、`editing-boundary.md`
- `fiction-writing-fundamentals.md`、`four-lens-review.md`、`genre-mode-cards.md`
- `output-templates.md`、`polyphonic-depth.md`、`proofreading.md`、`reader-pull.md`
- `revision-methods.md`、`rewrite-patterns.md`、`scene-style-packs.md`
- `webnovel-anatomy.md`、`webnovel-commerce.md`、`webnovel-review.md`

> `subagent-review.md`（四维度审核卡）与 `design-spec.md`（16 份设计文件规范 · v9.2.0 补齐 9 份）已在生效层，见上表；
> `SKILL.md`〈七〉与 README「生效的资料」以同一份清单为准。
- `intrigue-system.md`（权谋系统设计法 · 2026-11-16 新增，从万象归处蓝图提炼，不绑题材）
- `deai-field-manual.md`（v9.4.0 新增 · 8 个项目约 700 章去 AI 实做共识工艺：诊断链 / 双岗隔离 / 复审新伤 / 跨章扫描 / 账核对 / 减法后注入 / 假改识别）——工艺可用，**数值与评分表作废、不进闸门**。它在 `SKILL.md`〈七〉执行链内被引用为审核工艺来源，但本身不产生判据。
  **v9.7.0 新增〈附〉用户项目实测校准**（《诸界归位》1–10 章 · 人工率 100%）：单一诊断轴「意义 vs 物理过程」/ 章级动作清单 / 指标不达标的分诊与补实体戏 / 五条机制 / 代价边界 / 两个真实误报。附中数值属该项目 `check_style.py` 配置，**不移植**。
- `right-wrong-paths.md`（v9.5.0 新增 · 两份带实测/盲测的正误路径总结：错误黑名单 A–L / 正确动作白名单 / 两条铁律）——**工艺与流程纪律可用**（一次成型封版后禁整章重写、事实与文风分轮已写入 `SKILL.md` 主流程），
  **一切数值区间作废、不进闸门**。两份资料在句长/对白上互相矛盾，本身即「形态数值不是杠杆」的实证。它在 `SKILL.md`〈七〉执行链内被引用，但不产生判据。
- `drift-guard.md`（v9.8.0 新增 · 四份独立防跑偏复盘，十余项目上千章；共同结论：跑偏不是句子问题，核心动作是回读）——
  三种判据 / 禁止派生式依据 / 写中三问 / 四层红线 / **跨章周期工序** / 变更管制 / 停止条件 / 回退 SOP / 写入层纪律。
  **v9.9.0：其中三条单章可验痕迹已进闸门**——规划依据直引行号（禁派生式）/ 写中三问 / 每章三处回读，
  长篇缺任一 → MISSING 拒交付（`check_all.py:check_drift_guard`，短篇/改写免除）；其余（每 5/10/卷/书级回读、三种判据、四层红线等）仍是参考层、不进闸门。
  **v9.10.0：三处回读由「填表登记」改为「回来答一句」**，闸门判据同步改为行首字段点名；
  全库产物与术语不再用「账 / 册 / 本 / 记」（目录 `编辑产物/`）。
  项目专属红线词、装置上次数、密度与重合阈值、组织冷静期制度**一律不移植**；频率仅作长篇建议节奏。

## 已移除（v9.10.7 · 原 v7 归档层 6 份）

> 这 6 份是 v7 的数值配额 / 审计矩阵，v8 起就不再产生判据。v9.10.7 按「删了还成立吗」逐份核对后**整份移出包**——
> 仍在被引用的工艺先并入活文件，再删源文件，包内不再有归档层。

| 原文件 | 移出前的实际作用 | 工艺去向 |
|---|---|---|
| `creation-constitution.md` | 创作铁律十四条 + 必交产物矩阵 | 铁律并入 `SKILL.md`〈写法底线〉与〈启动协议〉；禁用细节词表本就在 `content_gate.py` 红线 4 与 [redlines.md](redlines.md) |
| `execution-cards.md` | 卡 A–G 全套配额，其中**卡 E 单章十格**是唯一独有内容 | 十格 + 第 11 格 + 立体附页已收编进 [execution-card-spec.md](execution-card-spec.md)〈单章骨架十格〉 |
| `longform-engineering.md` | G0–G7 门 + 落地率审计 | G 门已废；人物弧光 / 六重阻力已并入 `SKILL.md`〈〇之前〉骨架层 |
| `master-plan.md` | 顶层流程图纸 | 流程顺序以 `SKILL.md`〈一〉为准 |
| `master-structures.md` | 量化体检十项 + 结局型模板 | 结局类型见 [webnovel-anatomy.md](webnovel-anatomy.md) §一 |
| `polyhedral-structure.md` | 织网图五面、金手指四问 / 五问 | 四问 / 五问见 [output-templates.md](output-templates.md) 概念提案模板；织网层见 [polyphonic-depth.md](polyphonic-depth.md) §四 |

## story/ 故事策略层（8 份 · 2026-11-26 v9.0.0 整合）

> 从 `qiaomu-novel-generator`（MIT）整合，回答「写什么故事」；与 `quai/`（怎么写得像人）分工。
> **整层为参考层**：只在〈〇之前·故事骨架层〉按需取用，**不进闸门、不作 BLOCK/MISSING 判据**；
> 其中所有数量（引擎 2–4、桥段 3–6、来源 3–6）是选项菜单，不是配额。
> 写前访谈**不得覆盖唤醒词「去AI」的静默直出契约**；去 AI 走〈〇〉+`quai/`，不走乔木词面禁令。

| 文件 | 作用 |
|---|---|
| `story/INDEX.md` | 层索引 + 与伍入主流程的桥接规则（**先读这份**） |
| `story/story-engines.md` | 情绪承诺 / 高压关系 / 22 核心引擎 / 冲突场 / 升级梯 / 钩子库 |
| `story/classic-beats.md` | 经典桥段卡 + 作者信号→技法转译（版权边界有效） |
| `story/prewrite-interview.md` | 选项式写前访谈（仅用户要方向时启用） |
| `story/source-research-remix.md` | 联网研究→抽象重构卡 |
| `story/technique-matrix.md` | 技法引擎矩阵 |
| `story/genre-rubric.md` | 读者承诺分类（题材取值以 `genre-mode-cards.md` 为准） |
| `story/quality-checklist.md` | 构思层自查（正文级质量归伍入试读+子代理审计） |

未迁入：乔木的 `anti-ai-language.md`（与 v8.3.0 已降级的形态规则重复）与 `output-contract.md`（与伍入输出契约冲突）。

## 其他

`lexicon.json` 只保留红线 4 的禁用物件词表；题材档、对话标记等其他字段已停用。
`CHANGELOG.md`、`RESEARCH-LOG.md` 为演进与实测记录，不是判据。

---

## quai/ 层（8 份 · 全部在执行链内 · v9.10.7 清出素材库）

> **此前整层无索引 = 孤儿层**：执行模型读到 `quai/` 里的文件，不知道哪些是现行判据。
> v9.10.7 起 `quai/` 只剩 8 份，**全部是 SKILL.md〈七〉明确列出的执行链文件，没有素材库**。
> 原 17 份素材（新闻体 / 技术文章 / 工单 / 发布说明 / 角色声纹等）与小说写作无关，且长期无人调用，已整批移出。

### quai 生效层（8 份 · SKILL.md〈七〉明确列出，执行链内）

| 文件 | 作用 |
|---|---|
| `quai/fusion-guide.md` | 三遍流程映射、模型指纹使用方式 |
| `quai/narrative-pass.md` | 第 1 遍：叙事架构 7 组决策 + 架构表模板 |
| `quai/discourse-pass.md` | 第 2 遍：QUD / 中段 choke point / 段落参差 / 开场 |
| `quai/style-pass.md` | 第 3 遍：表层语法形状 + restore + 节奏 |
| `quai/zh.md` | 中文校准（HC3、hunt/restore 形状、白名单） |
| `quai/human-noise.md` | v9.3.0：第 3 遍散文指纹工艺（碎句腔 + 人味噪音），对应子代理 2A 回改项 H1；机器 P1/P2/P3 仍 DIAG |
| `quai/rubric.md` | 30 项诊断量规（先诊断后改写） |
| `quai/model-fingerprints.md` | 各前沿模型叙事层指纹（动笔前确认执行模型身份） |

> 原「quai 素材层 17 份」已于 v9.10.7 移出（`constitution` / `voice-skills` / `tw-journalism` / `nyaneko` / `phrases-zh` 等），
> 它们各自是新闻体、技术文章、客户工单、陪伴式写作等场景的专项规范，与小说写作判据无关。
