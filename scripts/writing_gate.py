# -*- coding: utf-8 -*-
# 写法底线闸门（v8.2.2 · 第二版实测修正）
# 把 SKILL.md〈启动协议·写法底线〉里 5 条此前无机器判据的写法底线接进执行链：
#   1) 魂穿视角   2) 禁止白描   3) 开篇钩子   4) 禁止同义反复   5) 情绪牵引
# 由 check_all.py 调用，输出 WRITING_JSON 一行 + 可读 ●(BLOCK) / ▲(WARN) / ○(DIAG) 行。
#
# 设计原则（来自 2026-11-17 执行链审计）：
#   - 判据必须区分「是否干活」而非纯词面——命中词但有人物成分/承接 → 放行。
#   - 只有 SKILL.md 明确声明过阈值的判据才进 BLOCK；文档未声明阈值的一律降级为 WARN/DIAG。
#   - 诚实边界：本脚本能证伪「明显没跑」，不能证明「真的写好了」。
#     检测不到的写法（如钩子是否真的钩住读者）如实标注为 DIAG，不假装拦住了。
#   - 第二版修正（2026-11-17）：初版对达标样本（找回本我）误报严重——
#     ① 贴身感知检测过严（要求身体部位词，漏掉「板子是凉的」）；
#     ② 情绪检测只认情绪词不认身体反应（SKILL.md 说情绪落在身体反应上）；
#     ③ 同义反复把「柜台后面」这类位置词当内容词重复。
import io
import json
import re
import sys
import difflib

# =====================================================================
# 词表
# =====================================================================

# —— 强体感词（独立出现即算身体感受，无需身体部位语境）——
# 这些词在中文小说里几乎只用来描述身体感受
STRONG_SENSATION = [
    "发麻", "发凉", "发烫", "发酸", "发软", "发僵", "发潮", "发干",
    "发冷", "发热", "出汗", "流汗", "冒汗", "出汗了", "流汗了",
    "喉咙发干", "喉咙发紧", "喉咙发痒", "喉咙发堵", "喉咙发干",
    "手心出汗", "手心发潮", "手心发凉", "手心发汗",
    "脚底板发酸", "脚底板发软", "脚底板发麻",
    "后脖颈发凉", "后脖颈发麻", "后脖颈发酸",
    "膝盖发软", "膝盖发酸", "膝盖发麻",
    "头发懵", "头发沉", "头发晕",
    "皮肉在跳", "皮肉跳", "肌肉跳", "筋在跳",
    "指尖发麻", "指尖发凉", "指尖发烫",
    "手发凉", "手发麻", "手发软", "手发烫", "手发酸",
    "脚发凉", "脚发麻", "脚发软", "脚发酸",
    "牙发酸", "牙发软", "嘴发干", "嘴发麻",
    "耳朵发沉", "耳朵发闷",
    "心发凉", "心发空", "心发慌", "心发沉", "心发堵",
    "头发麻", "头发木", "头发沉",
    "凉", "冰", "冷", "热", "烫", "潮", "湿", "汗", "干",
    "疼", "痛", "痒", "酸", "僵", "软", "硬", "黏", "涩", "糙", "木", "硌",
]

# —— 中体感词（需要身体部位语境才算）——
MEDIUM_SENSATION = [
    "麻", "压", "按", "捏", "握", "抓", "拍", "打", "蹭", "擦",
    "抖", "甩", "推", "拉", "拽", "抽", "挤", "戳", "刺", "扎",
    "揉", "搓", "掐", "拧", "掐",
]

# —— 身体部位词（出现在体感语境里才算）——
BODY_PARTS = [
    "掌心", "指尖", "手腕", "脖子", "喉咙", "膝盖", "脚底", "脚底板",
    "后脖颈", "皮肉", "骨头", "手心", "手背", "指头", "胳膊", "腿",
    "腰", "背", "脸", "眼", "嘴", "牙", "舌", "鼻", "耳", "眉", "额",
    "皮肤", "肌肉", "血管", "神经", "脉", "筋", "关节",
    "手", "脚", "头", "脸", "脖子",
]

# —— 视角泄露词（魂穿：贴身视角，不写「他想／他知道／他感到／他觉得」）——
# SKILL.md 声明：前 500 字里这些词超过 2 处 = 跳戏风险
PERSPECTIVE_LEAKAGE = [
    "他想", "他知道", "他感到", "他觉得", "他以为",
    "他察觉", "他意识到", "他明白", "他懂得", "他理解",
    "他体会", "他感受", "他回想", "他回忆", "他记起",
    "他想起", "他想道", "他暗想", "他思忖",
    "她想", "她知道", "她感到", "她觉得", "她以为",
    "她察觉", "她意识到", "她明白", "她懂得", "她理解",
    "我想要", "我知道", "我感到", "我觉得", "我以为",
    "我察觉", "我意识到", "我明白", "我懂得", "我理解",
]

# —— 旁观/俯拍视角标记（魂穿：贴身视角优先）——
DETACHED_MARKERS = [
    "从上面看", "从上往下", "俯视", "俯看", "远远地",
    "在旁边", "隔着", "从远处", "望过去", "看过去", "扫过去",
    "从窗外", "从门外", "从墙外", "从隔壁",
]

# —— 情绪的因（每段至少一处）——
# SKILL.md：人物在怕什么／急什么／想要什么／被什么卡住
EMOTION_CAUSE = [
    "怕", "害怕", "惧", "慌", "慌张", "惊", "惊慌", "惊惧",
    "急", "着急", "焦急", "急着",
    "卡住", "卡", "堵", "受阻", "动不了", "动不得",
    "不敢", "不想", "不能", "不会", "不许",
    "想逃", "想走", "想躲", "想跑", "想溜",
    "忍", "憋", "忍住", "憋着", "硬撑", "硬扛", "硬忍",
    "沉", "沉重", "堵得慌", "闷", "闷得慌",
    "酸", "酸痛", "酸软", "酸麻",
    "抖", "发抖", "颤抖", "打颤",
    "麻", "发麻",
    "干", "发干", "口干",
    "软", "发软", "腿软", "手脚发软",
    "凉", "发凉", "心凉", "手脚发凉",
    "烫", "发烫", "灼", "灼人",
    "重", "沉重", "心重",
    "累", "疲惫", "乏", "乏了",
    "饿", "饥", "饥肠",
    "渴", "口渴", "喉干",
    "腻", "恶心", "反胃",
    "堵", "胸口堵", "心里堵",
    "慌", "心慌", "慌神",
    "乱", "心乱", "慌乱",
    "稳", "坐稳", "站稳", "扶稳", "踩实",
    "硬", "硬着", "硬撑",
    "憋", "憋气", "憋闷",
    "涩", "发涩", "干涩",
    "木", "发木", "木了",
    "刺", "刺痛", "扎心",
    "凉", "冰", "冷", "热", "烫",
    "疼", "痛", "痒",
    "僵", "软", "硬", "黏",
    # 身体反应即情绪落地（SKILL.md：情绪要落在身体反应上）
    "膝盖发软", "膝盖酸", "喉咙发干", "喉咙发紧",
    "手心出汗", "手心发潮", "皮肉在跳", "皮肉跳",
    "后脖颈发凉", "脚底板发酸", "指尖发麻",
    "手发麻", "手发软", "脚发凉", "嘴发干",
    "头发懵", "头发沉", "心发凉", "心发慌",
    "发麻", "发凉", "发烫", "发酸", "发软", "发僵", "发潮", "发干",
    "发冷", "发热", "出汗", "流汗", "冒汗",
]

# —— 开篇禁令（禁开篇清单）——
# 天气铺陈 / 世界观序章 / 梦境 / 回忆 >500 字 / 主角醒来 / 全员出场介绍 / 物件陈列
OPENING_BAN_PATTERNS = [
    # 主角醒来
    r"睁开[眼目].{0,4}(?:。|！|？|\n)",
    r"醒来.{0,4}(?:。|！|？|\n)",
    r"睁眼一看",
    r"翻身.{0,6}(?:起来|起床|坐起)",
    r"起床.{0,4}(?:。|！|？|\n)",
    # 天气铺陈
    r"(?:天气|外面|天上|空中).{0,10}(?:下着|刮着|飘着|下|刮|飘)",
    r"(?:太阳|月亮|星星|风|雨|雪|云|雾|雷|电).{0,10}(?:很|特别|十分).{0,6}(?:大|高|低|冷|热|亮)",
    r"天[刚还都].{0,6}(?:亮|黑|蒙蒙)",
    r"(?:外面|外头|窗外).{0,10}(?:下着|刮着|飘着)",
    r"(?:晴|阴|雨|雪|雾|霾).{0,6}(?:天|日|夜)",
    # 梦境
    r"(?:梦见|梦里|梦中).{0,10}(?:他|她|我|谁|什么|看见|听到)",
    r"(?:在|从).{0,4}梦里.{0,10}(?:他|她|我|看见|听到)",
    # 世界观序章
    r"(?:在这个世界|话说|却说|单表|且说|闲话|表的是|说的是).{0,20}(?:。|，)",
    r"(?:这是一|这是).{0,20}(?:个|座|间|张).{0,20}(?:世界|地方|城市|国家|时代)",
]

# —— 纯流程流水检测（动作与情绪交替：纯流程流水要打断）——
PURE_PROCESS_PATTERN = re.compile(
    r"(?:走过去|走过来|伸手|伸出手|按下去|按上来|推过去|推过来|"
    r"拿起来|放下去|捡起来|捡起|拾起|抓起|握紧|松开|"
    r"打收据|开单子|开发票|盖章|签字|刷卡|扫码|交钱|付钱|找钱|数钱|"
    r"递过去|递过来|接过来|接过去|传过去|传过来|送过去|送过来)"
)

# —— 伪精确数字（禁止白描：伪精确数字属此类）——
FAKE_PRECISE_PATTERN = re.compile(
    r"一[排张条只个扇面].{0,8}\d.{0,6}(?:坐|放|有|站|排|摆|叠|摞|插|挂|贴|画|写)"
    r"|\d.{0,6}(?:个|只|张|条|把|柄|面|块|片).{0,6}(?:坐了|放了|站了|排了|摆了|叠了|摞了)"
    r"|\d.{0,4}个人.{0,6}(?:坐了|站了|放了)"
)

# —— 位置词（不计入内容词重复检测）——
# 第二版修正：set("abc") 创建的是字符集 {'a','b','c'}，不是字符串集。
# 必须用逗号分隔的字符串再 split，或直接用列表。
LOCATION_WORDS = set(
    "柜台后面,柜台前,柜台里,柜台下,门口,窗外,门外,墙里,墙外,街上,巷口,屋里,屋里,外头,"
    "桌子上,地上,地下,墙上,天花板,地板,柜台面,玻璃上,板上,手上,脚上,腿上,身上,脸上,"
    "衣服上,口袋里,兜里,抽屉里,盒子里面,盒子外头,纸上,上班,纸上,黑板,上班级,教室里,"
    "走廊上,台阶上,柜台,讲台,黑板,教室,走廊,巷子,铺子,柜台,店,家里,屋,院子,"
    "手,脚,腿,膝,腰,背,脖,喉,嘴,牙,舌,鼻,眼,眉,额,脸,皮肉,骨,掌心,指尖,"
    "手腕,胳膊,指头,脚底,后脖颈,手心,手背".split(",")
)


# =====================================================================
# 工具函数
# =====================================================================

def setup_io():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def load_body(path):
    """去掉 markdown 标题行与 yaml frontmatter，只留散文正文。"""
    try:
        with io.open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            t = f.read()
    except OSError:
        return ""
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


def split_sentences(text):
    """按中文句末标点切分句子，返回非空句子列表。
    第二版修正：过滤纯标点/引号行（如对话的 closing quote 独占一行），
    避免把「"」当成一句导致身体感受句被挤出前 5 句。"""
    raw = re.split(r"(?<=[。！？\n])", text)
    out = []
    for s in raw:
        s = s.strip()
        if not s:
            continue
        # 过滤纯标点/引号行：去掉所有标点、引号、空白后为空 → 跳过
        # 修复（2026-11-17 审计 F2）：原正则里 `-` 在字符类中间会创建 Unicode 范围
        # （— 到 ，= U+2014→U+FF0C），把几乎全部常用汉字都匹配掉了 →
        # 所有句子被误删，split_sentences 只剩末尾几行。现在 `-` 放字符类末尾（字面量）。
        stripped = re.sub(
            r"[\s""''""''《》〈〉「」『』【】（）()<>…—，。！？：；、"
            r"\u201c\u201d\u2018\u2019\u300c\u300d\u300e\u300f\u3010\u3011\u3014\u3015\u3016\u3017"
            r"\u3001\u3002\uff0c\uff01\uff1f\uff1b\uff1a-]",
            "", s)
        if not stripped:
            continue
        out.append(s)
    return out


def first_paragraphs(text, n=1):
    """返回前 n 个段落（以空行分隔）。"""
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    return paras[:n]


def has_body_sensation(sentences, k=5):
    """前 k 句里是否有身体感受（触觉/麻/凉/汗/喉咙发干等）。
    第二版修正：强体感词独立出现即算，不要求身体部位语境。"""
    for s in sentences[:k]:
        # 强体感词（固定搭配 + 单字体感词）
        for w in STRONG_SENSATION:
            if w in s:
                return True
        # 中体感词需要身体部位语境
        for w in MEDIUM_SENSATION:
            if w in s:
                idx = s.find(w)
                ctx = s[max(0, idx - 8): idx + len(w) + 8]
                if any(b in ctx for b in BODY_PARTS):
                    return True
    return False


def has_character_action(sentences, k=3):
    """前 k 句里是否有人物动作（用于物件陈列判定）。"""
    action_verbs = [
        "按", "推", "拉", "拿", "握", "抓", "捏", "拍", "打", "摸",
        "走", "跑", "站", "坐", "蹲", "跪", "迈", "跨", "踩", "踏",
        "抬", "低", "转", "回", "抬头", "低头", "探", "伸",
        "说", "念", "讲", "问", "答", "喊", "叫", "笑", "哭", "骂",
        "看", "望", "瞧", "盯", "瞄", "扫", "瞥", "窥",
        "动", "晃", "抖", "震", "摇", "摆", "翻", "冲", "挤", "钻",
        "穿", "脱", "戴", "摘", "系", "解", "扣", "掀", "揭", "盖",
        "开", "关", "锁", "拧", "压", "搓", "揉",
        "捡", "拾", "抓", "捞", "掏", "摸", "探", "捅",
        "折", "叠", "塞", "装", "收", "取", "放", "搁", "摆",
        "擦", "抹", "扫", "冲", "洗", "刷", "吹", "晒",
        "吃", "喝", "嚼", "吞", "咽", "啃", "咬",
        "等", "排", "叫", "应",
    ]
    for s in sentences[:k]:
        for v in action_verbs:
            if v in s:
                if any(p in s for p in ["他", "她", "我", "你", "人", "手", "脚", "腿", "眼", "嘴", "头", "脸"]):
                    return True
    return False


def is_object_display_paragraph(para):
    """判定一个段落是否为物件陈列（只有物件与状态，无人物动作）。"""
    if not para:
        return False
    if len(para) < 20:
        return False
    if has_character_action([para]):
        return False
    if re.search(r"[""\u201c\u201d\u300c\u300d\u300e\u300f]", para):
        return False
    obj_nouns = ["灯", "桌", "椅", "凳", "板", "纸", "本", "笔", "瓶", "杯", "碗",
                 "盘", "锅", "壶", "缸", "桶", "盒", "箱", "包", "袋", "扣",
                 "牌", "表", "钟", "镜", "帘", "窗", "门", "墙", "地", "缝",
                 "角", "边", "沿", "口", "底", "面", "层", "根", "条", "块",
                 "灰", "尘", "印", "痕", "渍", "斑", "毛", "锈", "裂", "断",
                 "色", "材质", "形状", "大小", "位置", "地方", "角落"]
    obj_count = sum(1 for n in obj_nouns if n in para)
    total_words = max(1, len(re.findall(r"[\u4e00-\u9fff]", para)))
    return obj_count >= 3 and obj_count / total_words > 0.15


def adjacent_similarity(sentences, i, j):
    """计算相邻两句的相似度（去掉标点）。"""
    if i >= len(sentences) or j >= len(sentences):
        return 0.0
    a = re.sub(r"[^\u4e00-\u9fff]", "", sentences[i])
    b = re.sub(r"[^\u4e00-\u9fff]", "", sentences[j])
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def extract_content_words(text):
    """提取内容词（2-4字名词/动词），排除位置词、代词、虚词。"""
    stop = set("的在了是我不你他她这那有没也都就才又再还很更最将被把对从和与或但而所以因为所以之者其以")
    words = re.findall(r"[\u4e00-\u9fff]{2,4}", text)
    result = []
    for w in words:
        if w in stop:
            continue
        if w in LOCATION_WORDS:
            continue
        if len(w) < 2:
            continue
        result.append(w)
    return result


# =====================================================================
# 五条写法底线检测
# =====================================================================

def check_soul_enter(first500, sentences):
    """1) 魂穿视角：贴身感知优先，不写「他想/他知道」，俯拍须在 3 句内降落。"""
    blocks = 0
    warns = 0
    diags = 0
    details = []

    # 1a. 视角泄露词计数（SKILL.md 声明：前 500 字 > 2 处 = 跳戏风险）
    leakage_count = 0
    for p in PERSPECTIVE_LEAKAGE:
        leakage_count += first500.count(p)
    if leakage_count > 2:
        blocks += 1
        details.append("魂穿·视角泄露：前500字「他想/他知道/他感到/他觉得」类共 %d 处（>2 处=跳戏风险）"
                       % leakage_count)
    elif leakage_count == 2:
        warns += 1
        details.append("魂穿·视角泄露：前500字共 2 处（达到上限，建议改为身体反应）")
    elif leakage_count == 1:
        diags += 1
        details.append("魂穿·视角泄露：前500字共 1 处（允许，贴身视角优先）")
    else:
        diags += 1
        details.append("魂穿·视角泄露：前500字 0 处（✓ 贴身视角）")

    # 1b. 旁观/俯拍视角标记
    detached = 0
    for m in DETACHED_MARKERS:
        detached += first500.count(m)
    if detached > 0:
        warns += 1
        details.append("魂穿·旁观标记：前500字出现 %d 处俯瞰/旁观视角标记（贴身视角优先）" % detached)
    else:
        diags += 1
        details.append("魂穿·旁观标记：0 处（✓）")

    # 1c. 身体感受是否在场（前 5 句）
    # 第二版修正：强体感词独立出现即算，不再要求身体部位语境
    if not has_body_sensation(sentences, k=5):
        warns += 1
        details.append("魂穿·贴身感知缺失：前 5 句未检出身体感受"
                       "——进入场景第一个细节应是角色的身体感受（触觉 > 嗅觉 > 视觉 > 听觉）")
    else:
        diags += 1
        details.append("魂穿·贴身感知：前 5 句已检出身体感受（✓）")

    return blocks, warns, diags, details


def check_no_inventory(first3_sentences, body):
    """2) 禁止白描：物件必须为角色干活，不许静态陈列。"""
    blocks = 0
    warns = 0
    diags = 0
    details = []

    # 2a. 开篇物件陈列（前三句纯物件无动作）
    first_para = first_paragraphs(body, 1)
    if first_para and is_object_display_paragraph(first_para[0]):
        blocks += 1
        details.append("白描·开篇物件陈列：第一段只写物件与状态、无人物动作"
                       "（禁开篇清单之一：物件陈列）")
    else:
        diags += 1
        details.append("白描·开篇非陈列：第一段有人物动作或对话（✓）")

    # 2b. 伪精确数字
    fake = FAKE_PRECISE_PATTERN.findall(body)
    if fake:
        warns += 1
        details.append("白描·伪精确数字：%d 处（如「一排六个坐了五个」类，禁）：%s"
                       % (len(fake), "、".join("「%s」" % f for f in fake[:3])))

    # 2c. 纯物件状态句（只提示不拦）
    obj_only = 0
    for s in body.split("\n"):
        s = s.strip()
        if not s or len(s) < 10:
            continue
        has_person = any(p in s for p in ["他", "她", "我", "你", "人", "手", "脚", "腿", "眼", "嘴", "头", "脸", "皮肉"])
        has_state = any(w in s for w in ["角", "痕", "印", "斑", "渍", "灰", "毛", "软了", "翘", "卷", "折过", "浅印", "茶渍", "磨亮"])
        if has_state and not has_person:
            obj_only += 1
    if obj_only > 0:
        diags += 1
        details.append("白描·纯物件状态句：%d 处（疑白描，第3遍风格校准时顺手删）" % obj_only)

    return blocks, warns, diags, details


def check_opening_hook(first3_sentences, first_para, body):
    """3) 开篇钩子：切入点四选一 / 开篇三句钩 / 三锚齐备 / 禁开篇清单。"""
    blocks = 0
    warns = 0
    diags = 0
    details = []

    opening_text = "\n".join(first3_sentences) if first3_sentences else ""

    # 3a. 禁开篇清单命中（BLOCK——SKILL.md 明确声明的硬规则）
    ban_hits = []
    for pat in OPENING_BAN_PATTERNS:
        m = re.search(pat, opening_text)
        if m:
            ban_hits.append(m.group(0)[:30])
    if ban_hits:
        blocks += 1
        details.append("开篇·禁开篇清单命中：%d 处（%s）——开篇必须从「事情正在发生」进入"
                       % (len(ban_hits), "、".join("「%s」" % h for h in ban_hits)))
    else:
        diags += 1
        details.append("开篇·禁开篇清单：未命中（✓）")

    # 3b. 开篇三句钩（DIAG——语义判断，机器只能给结构信号）
    # 第二版修正：三句钩是叙事结构，不是字面前三句。机器只给结构信号，不裁定。
    if len(first3_sentences) >= 3:
        s1, s2, s3 = first3_sentences[0], first3_sentences[1], first3_sentences[2]
        s1_has_action = has_character_action([s1])
        s2_has_number = bool(re.search(r"\d", s2))
        s3_has_tension = bool(re.search(r"(?:但|却|可|不过|然而|就是|不是|别|不|没|谁|什么|哪|怎么|为什么)", s3))
        hook_score = sum([s1_has_action, s2_has_number, s3_has_tension])
        if hook_score >= 2:
            diags += 1
            details.append("开篇·三句钩：结构信号 %d/3（第1句有人做事=%s / 第2句有数字=%s / 第3句有矛盾=%s）"
                           % (hook_score, s1_has_action, s2_has_number, s3_has_tension))
        else:
            diags += 1
            details.append("开篇·三句钩：结构信号 %d/3（DIAG——三句钩是叙事结构，需人工判断）"
                           % hook_score)
    else:
        diags += 1
        details.append("开篇·三句钩：正文不足 3 句，无法评估（DIAG）")

    # 3c. 三锚（DIAG——需要语义理解）
    diags += 1
    details.append("开篇·三锚：欲望/视角/得失三锚需人工判断（DIAG，机器不裁定）")

    # 3d. 切入点四选一（DIAG）
    diags += 1
    details.append("开篇·切入点：危机进行中/反差时刻/悬念一问/身份错位 四选一需人工判断（DIAG）")

    return blocks, warns, diags, details


def check_no_tautology(first500, sentences):
    """4) 禁止同义反复：同一信息只说一次，相邻两句不表达同一件事。"""
    blocks = 0
    warns = 0
    diags = 0
    details = []

    # 4a. 相邻句子相似度（WARN——太高可能是同义反复，但也可能是自然重复）
    high_sim = []
    for i in range(len(sentences) - 1):
        sim = adjacent_similarity(sentences, i, i + 1)
        if sim > 0.75:
            high_sim.append((i, sim, sentences[i][:40], sentences[i + 1][:40]))
    if high_sim:
        high_sim.sort(key=lambda x: -x[1])
        # 只报告最高的 2 条
        warns += 1
        details.append("同义反复·相邻句相似度：%d 对 >0.75，最高「%s」「%s」相似度 %.2f"
                       % (len(high_sim), high_sim[0][2], high_sim[0][3], high_sim[0][1]))
    else:
        diags += 1
        details.append("同义反复·相邻句相似度：无 >0.75 的对（✓）")

    # 4b. 同一内容词在前500字重复（WARN——排除位置词，要求 2+ 次）
    # 修复（2026-11-17 审计 F2）：SKILL.md 写「前 500 字里同一信息不许出现两次」，
    # 原实现要求 ≥3 次才报，漏掉了 2 次的情况。现在改为 ≥2 次。
    content_words = extract_content_words(first500)
    seen = {}
    for w in content_words:
        seen[w] = seen.get(w, 0) + 1
    dupes = [w for w, c in seen.items() if c >= 2]
    if dupes:
        warns += 1
        details.append("同义反复·内容词重复：%d 个内容词在前500字出现 ≥2 次（%s）"
                       "——同一信息不许换个说法说第二遍"
                       % (len(dupes), "、".join(dupes[:5])))
    else:
        diags += 1
        details.append("同义反复·内容词重复：无 ≥2 次的重复（✓）")

    return blocks, warns, diags, details


def check_emotional_pull(body):
    """5) 情绪牵引：每段至少一处情绪的因，落在身体反应上，动作与情绪交替。"""
    blocks = 0
    warns = 0
    diags = 0
    details = []

    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    if not paragraphs:
        return 0, 0, 0, ["情绪牵引：正文为空"]

    # 5a. 每段是否有情绪的因（含身体反应——SKILL.md：情绪要落在身体反应上）
    # 第二版修正：身体反应词也算情绪证据（膝抖/手停/喉咙发干/按不平）
    no_emotion_paras = []
    for i, p in enumerate(paragraphs):
        has_emotion = any(w in p for w in EMOTION_CAUSE)
        if not has_emotion:
            no_emotion_paras.append((i, p[:50]))
    if no_emotion_paras:
        # 计算短段落（<15字）——这些可能是过渡段，不算缺情绪
        significant_missing = [(i, prev) for i, prev in no_emotion_paras
                               if len(paragraphs[i]) >= 15]
        if significant_missing:
            warns += 1
            details.append("情绪牵引·缺情绪的因：%d/%d 段（≥15字）未检出情绪词或身体反应"
                           % (len(significant_missing), len(paragraphs)))
            for idx, preview in significant_missing[:3]:
                diags += 1
                details.append("  段 %d：「%s…」" % (idx + 1, preview))
        else:
            diags += 1
            details.append("情绪牵引·短段落过渡：%d 段 <15 字无情绪词（正常过渡段，DIAG）"
                           % len(no_emotion_paras))
    else:
        diags += 1
        details.append("情绪牵引·每段情绪的因：%d 段全部检出（✓）" % len(paragraphs))

    # 5b. 抽象情绪表述（DIAG——「他很紧张」应改为身体反应）
    abstract_emotion = re.findall(r"(?:他|她|我|很|非常|特别|十分).{0,10}(?:紧张|难过|伤心|高兴|开心|兴奋|激动|愤怒|生气|失望|绝望|痛苦|焦虑|恐惧|害怕|悲伤|忧郁|苦闷|烦闷|憋屈|委屈)", body)
    if abstract_emotion:
        diags += 1
        details.append("情绪牵引·抽象情绪表述：%d 处（如「他很紧张」——应改为身体反应：手停/喉咙发干/膝抖）"
                       % len(abstract_emotion))

    # 5c. 纯流程流水（DIAG）
    pure_process = PURE_PROCESS_PATTERN.findall(body)
    if pure_process:
        diags += 1
        details.append("情绪牵引·纯流程流水：%d 处连续动作词（走过去→伸手→按下去→打收据 类）"
                       "——动作与情绪应交替推进" % len(pure_process))

    return blocks, warns, diags, details


# =====================================================================
# 主入口
# =====================================================================

def grade_detail(det):
    """逐条目判定等级（修复 F2：原实现是 per-check 赋级，同一 check 内的 WARN/DIAG
    被一起提升为 BLOCK。现在每条 detail 独立判定。）
    返回：2=BLOCK, 1=WARN, 0=DIAG
    """
    # ● BLOCK —— SKILL.md 明确声明阈值/禁令的硬规则
    if "禁开篇清单命中" in det:
        return 2
    if "视角泄露" in det and ">2 处" in det:
        return 2
    if "开篇物件陈列" in det:
        return 2
    if "伪精确数字" in det and "禁" in det:
        return 2
    # ▲ WARN —— 结构信号，需人工判断
    if "视角泄露" in det and ("共 2 处" in det or "共 1 处" in det):
        return 1
    if "旁观标记" in det and "0 处" not in det:
        return 1
    if "贴身感知缺失" in det:
        return 1
    if "同义反复" in det and ("相似度" in det or "内容词重复" in det):
        return 1
    if "缺情绪的因" in det:
        return 1
    # ○ DIAG —— 语义判断，机器不裁定
    return 0


def main():
    try:
        return _main_inner()
    except Exception as e:
        # F5 修复：fail-closed。任何未捕获异常 → 判 BLOCK，不静默放行。
        print("● 写法闸门内部异常（fail-closed）: %s" % e, file=sys.stderr)
        print("WRITING_JSON: " + json.dumps({"blocks": 1, "error": str(e)[:200]},
                                            ensure_ascii=False))
        return 2


def _main_inner():
    setup_io()
    if len(sys.argv) < 2:
        print("WRITING_JSON: " + json.dumps({"blocks": 1, "error": "no file"},
                                            ensure_ascii=False))
        return 2
    fp = sys.argv[1]
    body = load_body(fp)
    if not body.strip():
        print("WRITING_JSON: " + json.dumps({"blocks": 1, "error": "empty"},
                                            ensure_ascii=False))
        return 2

    first500 = body[:500]
    sentences = split_sentences(body)
    first3 = sentences[:3]

    checks = [
        ("魂穿视角", check_soul_enter(first500, sentences)),
        ("禁止白描", check_no_inventory(first3, body)),
        ("开篇钩子", check_opening_hook(first3, first_paragraphs(body, 1), body)),
        ("禁止同义反复", check_no_tautology(first500, sentences)),
        ("情绪牵引", check_emotional_pull(body)),
    ]

    # 逐条目判定等级（修复 F2：不再用 check 函数的 b/w/d 统一赋级）
    all_items = []  # (grade, detail)
    check_stats = {}
    for name, (_b, _w, _d, dets) in checks:
        items = [(grade_detail(det), det) for det in dets]
        all_items.extend(items)
        check_stats[name] = {
            "blocks": sum(1 for g, _ in items if g == 2),
            "warns": sum(1 for g, _ in items if g == 1),
            "diags": sum(1 for g, _ in items if g == 0),
        }

    raw_blocks = sum(1 for g, _ in all_items if g == 2)
    warns = sum(1 for g, _ in all_items if g == 1)
    diags = sum(1 for g, _ in all_items if g == 0)

    # v8.3.0：写法底线 BLOCK 降级为 DIAG，不再阻断交付。
    # 依据：禁开篇清单（主角醒来/天气/物件陈列）等是词面形态，可被规避、会误杀合法写法。
    # 强制层收敛到流程真实性；写法信号只作诊断提示。
    blocks = 0

    result = {
        "mode": "DIAG",
        "blocks": blocks, "raw_blocks": raw_blocks, "warns": warns, "diags": diags,
        "checks": check_stats,
    }

    # 输出可读行：全部降级为 ○ DIAG / ▲ WARN（逐条目独立判定）
    for g, det in all_items:
        if g == 2:
            print("○ [DIAG·原BLOCK] " + det)
        elif g == 1:
            print("▲ " + det)
        else:
            print("○ " + det)

    print("WRITING_JSON: " + json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())