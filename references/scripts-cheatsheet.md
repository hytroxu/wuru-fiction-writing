# 命令速查（v8.4.0 · 无 hook · 任何 agent 通用）

> **v8.4.0**：宿主 hook 与 `deai_guard.py` 已整体删除。交付强制**只有一个入口**：`deliver.py`。
> 不需要 WorkBuddy、不需要任何宿主能力——凡能跑 Python 3.7+ 的 agent / AI 都走同一条命令。

## 唯一交付入口

```bash
# 创作模式（写新章）：执行卡 + 正文 + 试读反馈
python "<SKILL_DIR>/scripts/deliver.py" "<WORKSPACE>/编辑产物/质检/第N章.md"

# 改写模式（去AI / 改稿）：原文 + 正文 + 诊断清单，免执行卡与试读
python "<SKILL_DIR>/scripts/deliver.py" "<WORKSPACE>/编辑产物/质检/第N章.md" --rewrite
#   可选：--orig 原文.md   --diagnosis 诊断.md   --json
```

只有输出 `READY: PASS`（退出码 0）才允许把正文交给用户。
`NOT READY`（2）时按 `●` 逐条修，闸门会把具体原因以 `闸门原因：…` 一并打出。

退出码：`0=PASS / 2=NOT READY / 1=用法或系统错误`。

## 看细节：单独跑闸门

```bash
python "<SKILL_DIR>/scripts/check_all.py" "<WORKSPACE>/编辑产物/质检/第N章.md"
python "<SKILL_DIR>/scripts/check_all.py" "<正文.md>" --rewrite
python "<SKILL_DIR>/scripts/check_all.py" "<正文.md>" --short   # 强制按单章（免骨架/设计层）
python "<SKILL_DIR>/scripts/check_all.py" "<正文.md>" --grand   # 强制按长篇（要骨架/设计层）
```

退出码：`0=PASS / 2=BLOCK（基础可读或长篇骨架/设计层未齐）/ 3=MISSING（产物或试读不达标）/ 1=ERROR`。

> 形态诊断（4 红线 / P1·P2·P3 / 写法底线）自 v8.3.0 起全是 DIAG：`prose_guard.py`、
> `content_gate.py`、`writing_gate.py` 的 `blocks` 恒为 0，命中只写进 `GATE_RESULT.shape_diagnostics`。

## 用户侧独立验收（不看 agent 的凭证，自己判）

```bash
python "<SKILL_DIR>/scripts/audit_delivery.py" "<正文.md>"
```

`AUDIT: PASS` 代表「三闸门都真跑出结构化结果、无 BLOCK / 疑点、无过程外泄」，**仍不证明流程真的跑过**——那要靠 `deliver.py` 的落盘产物。

退出码三档：`0=PASS / 1=FAIL / 2=WARN`。`WARN` 包含「三个闸门没真正跑出来」（缺失 / 崩溃 / 超时 / 无结构化输出）——旧版这种情况会报「三闸门 blocks=0」并按 PASS 退出 0，属谎报通过，已修。

## 单项诊断（写作时自查用，都不裁定）

```bash
python "<SKILL_DIR>/scripts/novel_gate.py"    "<正文.md>"   # 基础可读（唯一会 BLOCK 的形态项）
python "<SKILL_DIR>/scripts/content_gate.py"  "<正文.md>"   # 4 条红线（DIAG）
python "<SKILL_DIR>/scripts/prose_guard.py"   "<正文.md>"   # P1/P2/P3 散文形态（DIAG）
python "<SKILL_DIR>/scripts/writing_gate.py"  "<正文.md>"   # 写法底线（DIAG）
python "<SKILL_DIR>/scripts/verify_output.py" --gate "<正文.md>"   # 输出契约（只看叙述，不误杀对白）

# v9.4.0 新增：跨章扫描（输入是章节目录，多章一起扫；只诊断不裁定）
# 目录用送验稿所在处（与闸门同一批稿）；若另有 正文/ 归档副本，扫哪个都要说明范围
python "<SKILL_DIR>/scripts/cross_chapter_scan.py" "<WORKSPACE>/编辑产物/质检" --glob '第*章.md' --min 8
python "<SKILL_DIR>/scripts/cross_chapter_scan.py" "<WORKSPACE>/编辑产物/质检" --glob '第*章.md' --json
#   输出三类诊断：① 跨章逐字复写（去标点滑窗 >=N 字）② 高频装置复用 ③ 开篇/收尾形状同构
#   范围要说清（相邻 or 全卷）；命中只是线索、须回原文核对；不进闸门。
```

## 回归测试（改脚本后必跑）

```bash
python "<SKILL_DIR>/scripts/regress.py"      # 零依赖、自建临时工作区，逐项打印结果
python "<SKILL_DIR>/scripts/regress.py" -v   # 附每项的详细结论（默认也打印）
```

改完脚本**不需要同步任何基线**（已无 hook、无 sha256 基线校验）；只要 `regress.py` 全绿即可。
回归覆盖基线交付、裸写拦截、空稿 fail-closed、形态降级为 DIAG、缺曲线 / 章末无钩 /
架构表空表拦截、长篇骨架强制、改写模式、交付凭证与哈希绑定、防跑偏三痕迹（t15–t19）、
试读引文长度、行首点名判据、账册术语 BLOCK / 装置 DIAG、**t25 长篇补齐后必须 PASS**（防闸门死锁）、
t26 句中派生、（t27）产物路径五路口径（含主名不一致）、**t28 设计规格 84 项与「未机器执行清单」逐项对齐**、
**t29 文档抄录点与代码逐字一致**（DIAG 18 词 / 长篇触发 4 词 / 试读落盘规则；触发词按枚举 token 精确比对；文档不得用「脚本名:行号」引用本库代码——行号必随改码漂移）、**t30 count_metrics 三种引号都计 quotes**（「」/“”/""，与 content_gate 同口径）、**t31 活/参考层文档里的命令行开关必须有实装**（只认参数定义处，防用例 docstring 自我污染）、**t32 闸门崩溃不得报 PASS**（三闸门全抛异常时 `audit_delivery` 必须报「N/3 未真正执行」、退出码非 0）、**t33 设计收尾三步成文且挂靠真实产物**（SKILL〈设计收尾三步〉三步齐全 + 挂靠文件存在 + 主文第二步 D16 编号在案；防「说了工序没落文件」）、**t34–t37 设计收尾三痕迹进闸门**（t34 长篇缺痕→MISSING 拒交付 / t35 补齐过 / t36 光秃标记被拦（真实卡含高频词基座）/ t37 短篇免除；v9.12.0 起跳过三步拿不到 READY）、**t38 高频词不得冒充做实**（16 份/传播/前后一致/总括句都拦；v9.12.1 收紧词表后每步须点到至少两项不同维度，防写个标记配一个泛词蒙混）、**t39 三条改稿禁令成文**（对白引号内不加句号且问号保留 / 物件旧痕不写 / 否定静态收尾改正面动作在 SKILL〈写法底线〉在案，且 `fiction-writing-fundamentals` 的对白句号冲突口径已校正；v9.13.0 用户改稿实测）、**t40 定形删改痕迹**（声明数须等于 `prose_guard` 正文实测——缺声明 / 假数字 / 残留无理由被拦，真数+可核引文放行，短篇免除；v9.14.0）、**t41 定形删改格式与验法成文**（SKILL + 卡首模板）、**t42 五条收束口径成文 + 防过矫正边界**（呼吸/对白/身体细节/心理/煽情，含不推翻碎句腔、不设句长配额、不全篇只有体感、情绪直陈不设次数，及禁令②「指节发白」归类校正；v9.15.0）、**t43–t46 书级状态防整本书跑偏**（t43 骨架指纹锁总案/卷纲：静默改终局拒交付、显式升版同步放行；t44 承诺兑现假引文与终局仍推迟拒交付、真兑现放行；t45 卷末扫描数与 cross_chapter_scan 实测比对 + 审计闭环覆盖核验；t46 书级状态在 SKILL/卡首/防跑偏成文 + 单章免除；v9.16.0）、**t47 终局已到只认书级状态显式标记**（卡首提「终章」不误判）、**t48 全程不断链文档核对**（创建/更新时机 + 主流程 7 步表 + 产物目录树 + 冲突旧口径消除）、**t49 打包排除 .bak/.tmp + 磁盘无备份残留**（v9.16.1）、**t50 盲测回读**（卷末隔离上下文只读正文四问答卷：缺报告 / 抄规划词 / 四问无正文可核引文拒交付，合格放行）、**t51 开书基线不可原地改**（基线指纹 ≠ 开书时固化的开书指纹却无变更决议拒交付；追加决议 + 指纹同步放行）、**t52 漂移预算与改书重审**（超升版预算 /「改的是书」无全书重审拒交付，有重审放行）、**t53 按卷排期 + 双向回收 + 最迟章位**（缺排期 / 缺伏笔回收 / 超期兑现 / 过最迟章仍推迟拒交付）、**t54 三套防偏机制 + 裁决序成文**（SKILL / 卡首 / 防跑偏 / SSOT，单章免除；v9.17.0）、**t55 处置判定防引文污染 + 同日冲突口径消除 + 边界如实标注**（兑现引文含「推迟」不得误判未兑现；drift-guard 两处旧口径与 SKILL 第 7 步七块对齐；版本横幅实读与 missing 16 条；本地声明式锚天花板在案；v9.17.0a）、**t56 审计闭环少报/漏处置拒交付**（`回改 K 条 + 不采纳 N 条（理由）` 须等于试读反馈回改留痕表有效行数，少报/虚报/不采纳无理由一律 MISSING；v9.17.0b）、**t57 路径/闭环/设计份数口径全库一致**（与〈四〉4.2 机器口径对齐，AUDIT: PASS 说明含三闸门真执行，check_design_layer docstring 16 份与代码一致；v9.17.0b）。
封版前须跑 `python scripts/prose_guard.py <正文>` 取 `explain`/`cf` 实测数写进卡首；长篇缺声明或数字对不上 → MISSING，光写一行字过不了。

## 打包前结构自检（v9.6.1 · v9.7.0 修自嵌套）

```bash
python "<SKILL_DIR>/scripts/pack.py"                  # 只校验：层级 / 缓存 / 垃圾文件
python "<SKILL_DIR>/scripts/pack.py" --out ../x.zip   # 校验通过后打包（自动排除 __pycache__ 与 *.zip）
```

Skill 包只接受**两级目录**（根 / 二级目录 / 文件）。`scripts/tests/xxx.py`、`scripts/__pycache__/*.pyc`
都算三级，会让上传直接解析失败。发布前跑一次，看到 `PACK: OK` 再传。

> **v9.7.0 修的坑**：`--out` 指到 skill 目录内时，旧版会在写入过程中把**正在生成的 zip 再收进包**，
> 无限自嵌套（实测产出 1.19 GB 坏包，解压报 BadZipFile）。现在输出文件自身与所有 `*.zip` 一律跳过；
> 打包完 `ls -lh` 看一眼大小，正常应是几百 KB，不是 GB 级。

## 目录约定

```
编辑产物/
├── 设计/落地执行卡-第N章.md
├── 质检/第N章.md
├── 质检/第N章.原文.md      ← 改写模式的基准（创作模式可选）
├── 质检/诊断-第N章.md      ← 改写模式的缺陷清单
├── 质检/试读反馈-第N章.md
└── 风格锚.md               ← 可选，用户提供
```

> 路径推导写死在 `deliver.py` / `check_all.py` 里（与 `SKILL.md`〈四〉4.2 机器口径一致）：
> **执行卡固定 `<WORKSPACE>/编辑产物/设计/落地执行卡-<同名>.md`**（这两层不可省）；
> 正文**推荐** `<WORKSPACE>/编辑产物/质检/第N章.md`，也可放 `<WORKSPACE>/<一级目录>/第N章.md`（工作区 = 正文所在目录再上推两级）；
> **试读反馈必须与正文同目录、同名主名**（`试读反馈-<同名>.md`），骨架层四件套从工作区根读。
> 放错位置 = 产物缺失 = NOT READY。

## 已删除（不要再找）

- `deai_guard.py`（hook 层）：v8.4.0 删除。
- `UserPromptSubmit` / `Stop` 两条宿主 hook 与 `settings.local.json` 的 `deaiGuardBaseline`：v8.4.0 移除。
- `--mode create|deai`、`--project`、`--chapter`、`--genre`、`--origin`、`--hits`、`--stage`（这些参数从未注册，传了被丢弃）：
  v8.0.0 起不再需要（`--rewrite` 取代 `--mode deai`）。
- `continuity_gate.py`：v7 遗留，不在执行链内，不参与任何裁定。
- **`count_metrics.py` 没有删除**：仍在 `scripts/` 里，仍可 `python scripts/count_metrics.py <正文.md>` 出十项统计。它不进裁定链（`check_all.py` 不调它），数字只供人工比对；它把所有 `--` 参数直接丢弃，`--voices` / `--dupes` / `--style` / `--target-chars` / `--cast` 一律无效。
