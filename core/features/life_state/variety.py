"""日程防重复：相似度、反复出现的时段、每日随机变化。

阈值是拿真实日程量出来的（2026-09-22~10-01）：正常的两天之间相似度 ≤0.21，
照抄的几天在 0.37~0.52。整天超过 ``DAY_TOO_SIMILAR`` 就要求重写；
单个时段和别的日子某段相似度超过 ``SLOT_REPEAT`` 就列进「最近反复出现」。

每天的随机起点（天气、基调、小插曲、手边的消遣、各人心情、偶尔的意外）记在 ``daily_seeds.json``，
之后几天抽的时候避开：插曲和消遣按「隔了几天没抽到」打折（刚抽过的很难再抽到，越久没抽到越容易），
说的是同一回事的几条（翻旧物、修东西、唱歌……）算一条；基调不连着两天一样，意外 30 天内不重样。
心情不避：心情凭性格，有人就是天天开心，两个人同一天心情一样也正常。
"""

import collections
import copy
import datetime
import random
import re
import threading
from pathlib import Path

from ...common import jsonio
from .menu import draw_meals

WEATHER_BY_SEASON = {
    "spring": ("晴", "多云", "春雨绵绵", "起风", "阴天", "回暖的大晴天"),
    "summer": ("晴热", "闷热", "雷阵雨", "午后暴雨", "多云", "傍晚起了凉风"),
    "autumn": ("秋高气爽的晴天", "多云", "小雨", "清早起雾", "大风降温", "阴天微凉"),
    "winter": ("晴冷", "阴天", "小雪", "大雪", "寒风", "雨夹雪", "冬日暖阳"),
}
# 海边小镇的天气（偏北山湾海港：海港不封冻，但 11 月中下旬寒潮骤冷入冬，1~2 月寒夜探零下十度、白天回升至 3 度以上化冻）
SEA_WEATHER_BY_SEASON = {
    "spring": ("晴", "多云", "春雨绵绵", "海上起雾", "起风", "阴天"),
    "summer": ("晴热", "闷热", "雷阵雨", "午后暴雨", "海上起雾", "傍晚起了凉风"),
    "autumn": ("秋高气爽的晴天", "多云", "连着下雨", "大风降温", "台风过境，风大雨大", "海上起雾", "阴天微凉"),
    "winter": ("晴冷", "阴天", "寒风", "海上起雾", "冷雨", "雨夹雪", "小雪", "大雪", "冬日暖阳"),
}
WEATHER_BY_HOME = {"海边小镇": SEA_WEATHER_BY_SEASON}

# 插曲池：一份池子，每条直接附带结构化权重、桶、组、地域、天气、联动与温度下限（1 是一般；0 = 不给她）。
# 严禁编造无库存支撑的以物易物/凭空变废铁换钱/私接委托收打捞费（卖废金属须真消耗库存、接外人打捞单须先 ask_master 等船长拍板）/机器人机械刻板梗（如关节保养油、夜视、航海日志等）。
TWIST_PEOPLE = ("丛雨", "亚托莉")


def _clean_mood_states(value) -> list[str]:
    if not value:
        return []
    raw = [value] if isinstance(value, str) else list(value)
    out: list[str] = []
    for item in raw:
        code = str(item or "").strip()
        if code and code in MOOD_STATE_CODES and code not in out:
            out.append(code)
    return out


MOOD_STATE_CODES = frozenset((
    "happy",
    *(f"{lvl}_{rel}" for lvl in ("1u", "1d", "2u", "2d", "3") for rel in ("self", "other", "both", "out")),
))


def _e(
    text: str,
    congyu: float,
    atri: float,
    *,
    group: str = "",
    bucket: str = "",
    where: str = "",
    wx: str = "",
    link: str = "",
    outdoor: bool = False,
    short: bool = False,
    big: bool = False,
    low_tide: bool = False,
    min_temp: float | None = None,
    min_water: float | None = None,
    when: str = "",
    late_night: bool = False,
    mood_states: tuple[str, ...] | list[str] | str = (),
) -> dict:
    return {
        "text": text,
        "w": {"丛雨": float(congyu), "亚托莉": float(atri)},
        "group": group,
        "bucket": bucket,
        "where": where,
        "wx": wx,
        "link": link,
        "outdoor": bool(outdoor),
        "short": bool(short) and not bool(big),
        "big": bool(big),
        "low_tide": bool(low_tide),
        "min_temp": min_temp,
        "min_water": min_water,
        "when": when,
        "late_night": bool(late_night),
        "mood_states": _clean_mood_states(mood_states),
    }


def _t(
    text: str,
    w: float,
    *,
    group: str = "",
    bucket: str = "",
    where: str = "",
    wx: str = "",
    link: str = "",
    outdoor: bool = False,
    short: bool = False,
    big: bool = False,
    low_tide: bool = False,
    min_temp: float | None = None,
    min_water: float | None = None,
    when: str = "",
    mood_states: tuple[str, ...] | list[str] | str = (),
) -> dict:
    return {
        "text": text,
        "w": float(w),
        "group": group,
        "bucket": bucket,
        "where": where,
        "wx": wx,
        "link": link,
        "outdoor": bool(outdoor),
        "short": bool(short) and not bool(big),
        "big": bool(big),
        "low_tide": bool(low_tide),
        "min_temp": min_temp,
        "min_water": min_water,
        "when": when,
        "mood_states": _clean_mood_states(mood_states),
    }


_DEFAULT_POOLS_RAW: dict[str, tuple[dict, ...]] = {
    "twists": (
        # ---------- 通用 ----------
        _e("悄悄给主人准备一样小惊喜", 0.75, 0.75, group="惊喜", bucket="心绪人情"),
        _e("给主人写一张小纸条或留言", 0.75, 0.75, group="写纸条", bucket="心绪人情", short=True),
        _e("一件小事让她想起了主人", 0.75, 0.75, bucket="心绪人情", short=True),
        _e("被一件小事逗得很开心", 0.6, 0.6, group="好笑", bucket="心绪人情", short=True),
        _e("给对方悄悄准备了一样小东西", 0.5, 0.5, group="惊喜", bucket="心绪人情"),
        _e("做饭时手忙脚乱，出了点小岔子", 0.6, 0.9, group="出岔子", bucket="手边静心"),
        _e("发现一个平时没注意过的角落或小路", 0.5, 0.5, bucket="出门走走", wx="dry", outdoor=True),
        _e("一只猫或一只鸟老在身边转，跟着它走了一段", 0.7, 0.7, bucket="观察闲逛", wx="dry", outdoor=True),
        _e("早起看日出，或者傍晚追着晚霞走", 0.5, 0.5, bucket="观察闲逛", wx="sunny", outdoor=True),
        _e("想学一首新歌，哼了一整天", 0.5, 0.5, group="唱歌", bucket="心绪人情"),
        _e("心血来潮换个发型或换身打扮", 0.35, 0.35, bucket="心绪人情", short=True),
        _e("做了个奇怪的梦，一整天都在琢磨", 0.25, 0.4, bucket="心绪人情", short=True),
        _e("学做一道顺手的新菜，认真尝了好几遍味道", 0.4, 0.6, bucket="手边静心", when="三餐做饭的时候"),
        _e("看别人做一件事，跟着学了几手", 0.4, 0.4, group="学本事", bucket="观察闲逛", wx="dry", outdoor=True),
        _e("被人夸了一句「高性能」，得意了好一阵", 0, 0.65, bucket="心绪人情", wx="dry", outdoor=True, short=True),
        _e("被人认错了，或者自己认错了人", 0, 0.4, bucket="观察闲逛", wx="dry", outdoor=True, short=True),
        _e("哼起以前的童谣（《通行了》之类）", 0.5, 0, group="唱歌", bucket="心绪人情", short=True),
        _e("想起五百年前的一件旧事", 0.5, 0, group="旧事", bucket="心绪人情", short=True),

        # ---------- 穗织专属 ----------
        _e("有熟人来串门，或在路上碰见，站着聊了一会儿", 0, 1.5, where="穗织", bucket="心绪人情"),
        _e("学到了一点新知识或新技巧", 0.5, 0.5, where="穗织", bucket="手边静心"),
        _e("镇上有店铺推出新东西或搞活动", 0.8, 0.8, group="热闹", bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("天气变化打乱了原本的打算", 0.4, 0.4, group="天气", bucket="天候应对", where="穗织"),
        _e("翻到旧物，想起以前的事", 0.8, 0.8, group="旧物", bucket="心绪人情", where="穗织"),
        _e("在河边待了好久，看水、看鱼或打水漂", 0.8, 0.8, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("去温泉街逛了一圈，看了看新鲜东西", 0.8, 0.8, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("把一样坏了的旧东西拆开修，修了半天", 0.3, 0.4, group="修东西", bucket="船舶整备", where="穗织"),
        _e("在书店或图书室翻到一本好书", 0.7, 0.7, group="看书", bucket="手边静心", where="穗织", wx="dry", outdoor=True),
        _e("洗了一大堆衣服，把被子抱出去晒", 0.5, 0.7, bucket="船舶整备", where="穗织", wx="sunny", outdoor=True),
        _e("听唱片听得入了神，跟着学唱", 0.2, 0.3, group="唱歌", bucket="手边静心", where="穗织"),
        _e("去比平时远一点的地方走走", 0.3, 0.3, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("熟人手把手教她一样家务（做菜、缝补之类）", 0, 0.6, group="学本事", bucket="手边静心", where="穗织"),
        _e("把收藏的小物件擦亮，重新分类摆放", 0.3, 0.6, group="旧物", bucket="船舶整备", where="穗织"),
        _e("收到一封信、一个包裹或一个口信", 0, 0.5, bucket="心绪人情", where="穗织"),
        _e("镇上有人捎来一个口信", 0, 0.5, bucket="心绪人情", where="穗织"),
        _e("听镇上的老人讲以前的故事", 0.3, 0.5, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("跟熟人聊起一件藏在心里的事", 0, 0.4, group="聊心事", bucket="心绪人情", where="穗织"),
        _e("去鹈茅学院转了转，看学生上课", 0.4, 0.3, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("去照相馆看照片，或者拿相机拍了几张", 0.2, 0.4, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("动手做了个小手工（布偶、草编、黏土小摆件、书签之类）", 0.4, 0.6, bucket="手边静心", where="穗织"),
        _e("在院子里踢毽子或拍皮球，玩了一阵", 0.4, 0.3, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("在神社里转了一圈，看看手水舍、绘马和御神木", 1.2, 0.3, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("跟芳乃或茉子说了一会儿话", 1.2, 0.3, bucket="心绪人情", where="穗织"),
        _e("把丛雨丸擦了一遍，顺手比划了几下", 1.0, 0, bucket="手边静心", where="穗织"),
        _e("在高处望着整个镇子发呆", 0.8, 0.4, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("对一样现代的东西（电器、游戏机、学校里的设备）好奇，研究了半天", 0.8, 0, bucket="手边静心", where="穗织"),
        _e("惦记着田心屋的芭菲或布丁，绕过去看了一眼", 0.8, 0, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("在神社后山的竹林里走了走", 0.7, 0.4, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("偷看绘马上别人写的愿望，看得入了神", 0.6, 0.2, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("被一阵怪声或晃动的影子吓了一跳，结果是风吹竹林", 0.6, 0.2, group="怪声", bucket="心绪人情", where="穗织"),
        _e("神社里来的游客做了件好笑的事，没人看得见她，她在旁边看了半天", 0.6, 0, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("在商店街的橱窗前看中一样东西，惦记了一路", 0.5, 0, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("去圣域那边看看御神体，静静待了一会儿", 0.5, 0, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("看巫女在神乐殿练舞，跟着比划", 0.5, 0.3, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("在朝武家的温泉边待着，泉水的灵力舒服得不想动", 0.5, 0, bucket="心绪人情", where="穗织"),
        _e("听人讲了个怪谈，吓得一整天绕着暗处走", 0.4, 0.2, bucket="心绪人情", where="穗织"),
        _e("穿墙抄近路，结果绕迷了方向", 0.4, 0, bucket="出门走走", where="穗织"),
        _e("去神社求签或许个愿", 0, 0.4, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("在商店街的旧货铺或钟表铺逛了逛，看了一排旧玩意儿", 0, 0.7, group="旧物", bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),
        _e("镇上的小孩拉着她一起念书、写作业", 0, 0.5, bucket="心绪人情", where="穗织"),
        _e("在河边看了好久的水，想起了海", 0, 0.5, bucket="心绪人情", where="穗织", wx="dry", outdoor=True),
        _e("外地来的游客问路，顺手带了一段路", 0, 0.5, bucket="观察闲逛", where="穗织", wx="dry", outdoor=True),

        # ---------- 海边小镇：探索与有事可干的出门玩（去干望发呆） ----------
        _e("趁退潮走上小礁岛或礁石滩，翻石头找小蟹海螺，顺便比赛谁先找着怪模样的贝壳海玻璃", 0.7, 0.7, group="赶海", bucket="水域探索", where="海边小镇", wx="dry", outdoor=True, low_tide=True),
        _e("坐小船从旧街上头过，趴在船边指认水底下的红绿灯、旧招牌和露出来的屋檐", 0.6, 0.7, group="划船看海", bucket="水域探索", where="海边小镇", wx="calm", outdoor=True, min_temp=5.0),
        _e("去半沉学校的音乐教室试按受潮旧钢琴，居然还能按出几个怪调子，干脆顺着拼出一小段曲子", 0.7, 0.7, group="半沉学校", bucket="出门走走", where="海边小镇", wx="dry", outdoor=True),
        _e("爬上半沉学校的屋顶天台或空教室探险，在旧黑板和课桌角落翻出前人留下的粉笔涂鸦", 0.65, 0.65, group="半沉学校", bucket="出门走走", where="海边小镇", wx="dry", outdoor=True),
        _e("去灯塔下守塔人的旧石屋翻值班日志，读到一段镇子还没沉时的旧事，记着回来讲给主人听", 0.7, 0.7, group="登高看海", bucket="出门走走", where="海边小镇", wx="dry", outdoor=True),
        _e("划船钻进露出水面的旧大楼或搁浅旧船里探险，翻出一处没进过的隔间记下怪模怪样的陈设", 0.6, 0.7, group="旧大楼", bucket="水域探索", where="海边小镇", wx="calm", outdoor=True, min_temp=5.0),
        _e("去海里半截鸟居那边转悠，觉得水底下还留着丝很淡的旧灵气，在鸟居旁看浪花拍过石柱", 0.85, 0.5, group="海上鸟居", bucket="水域探索", where="海边小镇", wx="dry", outdoor=True),
        _e("爬上高架锈电车或山顶旧信号塔平台，发现了前人留在墙上的涂鸦与旧字条，揣摩了半天", 0.65, 0.65, bucket="出门走走", where="海边小镇", wx="dry", outdoor=True),
        _e("顺着木梯爬上半淹商店街二楼走廊逛旧铺子，顺便听杂货铺摇收音机放大陆广播记新鲜事", 0.7, 0.7, bucket="出门走走", where="海边小镇", wx="dry", outdoor=True),
        _e("划船靠近海鸥岩，满岩的海鸥呼啦一下全飞了起来，顺手绕岩礁探了探水深", 0.55, 0.65, group="划船看海", bucket="水域探索", where="海边小镇", wx="calm", outdoor=True, min_temp=5.0),

        # ---------- 海边小镇：打捞所、赚钱、船长拍板钩子与镇上互动 ----------
        _e("有人到打捞船问行情，想托船长捞一样沉在旧城区或港湾里的物件，记下位置和出价等船长定接不接、几点出船", 0, 0.9, group="打捞所", bucket="镇上谋生", where="海边小镇", wx="dry", link="salvage"),
        _e("有人在码头急着找打捞所，刚有东西掉进港边水里想趁涨潮前捞上来，记下原委和报酬立刻找船长拿主意", 0, 0.85, group="打捞所·急单", bucket="镇上谋生", where="海边小镇", wx="dry", link="salvage"),
        _e("飘去半沉旧街或沉屋上空转了一圈，瞧见退潮后新露出一处没翻过的旧铺子或铁箱，赶紧回船屋拉船长和亚托莉定夺", 1.0, 0, group="丛雨探路", bucket="水域探索", where="海边小镇", wx="dry", outdoor=True, link="salvage", low_tide=True),
        _e("蹲在码头布告板和鱼摊边听来一条带报酬的打捞或清物消息，记牢地方和价钱回去告诉船长和亚托莉", 0.9, 0, group="丛雨探路·布告", bucket="镇上谋生", where="海边小镇", wx="dry", outdoor=True, link="salvage"),
        _e("退潮后拎着铁桶在浅滩旧街边沿翻找回几截还算厚实的废铜铁件，放回仓棚攒着过秤换钱", 0, 0.75, group="浅滩捡废", bucket="水域探索", where="海边小镇", wx="dry", outdoor=True, link="salvage", low_tide=True),
        _e("仓棚里攒了不少废铜废铁，先估个份量回来问船长是今天就扛去收购站过秤换钱，还是再攒攒", 0.3, 0.95, group="卖废铜", bucket="镇上谋生", where="海边小镇", wx="dry", outdoor=True, link="scrap_sell"),
        _e("飘去半淹旧楼没泡水的干二三楼和高地废弃旧屋探路，瞅瞅里头有没有干爽可用的旧棉被、厚窗帘布或旧器物，记准屋号回来告诉船长和亚托莉", 0.9, 0, group="废楼拾荒", bucket="水域探索", where="海边小镇", wx="dry", outdoor=True, link="salvage"),
        _e("去半淹旧街未泡水的干二三楼或高地废弃旧屋翻找旧物，挑些受潮不大的旧毛毯、厚布帘或日用铁器扛回船屋拍灰晒透修补着用", 0, 0.9, group="废楼拾荒", bucket="水域探索", where="海边小镇", wx="dry", outdoor=True, link="salvage"),
        _e("挑几件水下捞回的耐泡铜铁件、旧工具或厚玻璃瓶，拎去半淹商店街旧衣铺或镇民处以物易物，换点厚布、旧冬衣或家里缺的日用品", 0, 0.85, group="以物易物", bucket="镇上谋生", where="海边小镇", wx="dry", outdoor=True, link="scrap_sell"),
        _e("帮码头渔民理渔网或卸货，或者帮镇上铺子修坏掉的旧手电和老收音机开关，当场挣回一点手艺零钱", 0, 0.75, group="帮工", bucket="镇上谋生", where="海边小镇", wx="dry", outdoor=True),
        _e("镇上有人问路搭话，或顺手帮照看一小会儿摊子与小猫小狗，闹出点好玩的小插曲", 0, 0.75, bucket="观察闲逛", where="海边小镇", wx="dry", outdoor=True),
        _e("码头有船靠岸卸货，顺路去布告板翻了翻新贴出的寻物启事和换物纸条", 0.6, 0.7, group="码头见闻", bucket="观察闲逛", where="海边小镇", wx="dry", outdoor=True),
        _e("在船坞外头看老船匠补船底、敲木钉，顺便打听打捞船修补的门道", 0, 0.6, bucket="观察闲逛", where="海边小镇", wx="dry", outdoor=True),
        _e("在煮盐棚边看人熬海水、听码头的人聊大陆消息，记了一耳朵真假难辨的传闻", 0.55, 0.6, group="码头见闻", bucket="观察闲逛", where="海边小镇", wx="dry", outdoor=True),
        _e("赶上公共澡堂烧水的日子，去泡了个热乎乎的澡", 0, 0.45, bucket="出门走走", where="海边小镇", wx="dry", outdoor=True),
        _e("去集市摊头看鲜鱼和菜价，顺便打听今天有没有便宜收摊货", 0, 0.4, group="逛集市", bucket="镇上谋生", where="海边小镇", wx="dry", outdoor=True),
        _e("丛雨仗着没人看得见，在集市热吃食摊和镇民闲聊堆里听来一肚子趣事，憋着一路回来讲给主人听", 0.95, 0, group="码头见闻", bucket="观察闲逛", where="海边小镇", wx="dry", outdoor=True),
        _e("海上起了白茫茫的大雾，总觉得雾里有什么东西在动，缩在船舱避风处不敢往窗外看", 0.9, 0, group="怪声", bucket="天候应对", where="海边小镇", wx="heavy_fog"),
        _e("海上起大雾出不了船，码头边的渔民聚在棚子底下补网闲聊，凑过去听了一耳朵", 0.5, 0.7, group="码头见闻", bucket="观察闲逛", where="海边小镇", wx="heavy_fog", outdoor=True),
        _e("去码头布告板接了一张镇民家屋后倒树或风断枝清理短工，帮着锯断劈开后分走几十公斤硬木劈柴", 0, 0.65, group="弄柴·清树", bucket="镇上谋生", where="海边小镇", wx="dry", link="get_wood", outdoor=True),
        _e("去坡上菜地帮菜农清理老果木修剪下来的硬枝和旧木架，顺手扛回十几公斤硬木柴码在仓棚", 0, 0.6, group="弄柴·菜地", bucket="镇上谋生", where="海边小镇", wx="dry", link="get_wood", outdoor=True),
        _e("去船坞帮老船匠打下手修旧木件，顺手学了一手修船木工窍门还换回十几公斤干硬木边料", 0, 0.7, group="弄柴·船坞", bucket="镇上谋生", where="海边小镇", wx="dry", link="get_wood", outdoor=True),
        _e("走上山丘灯塔和旧观景台那边的山路散步，顺路拾几公斤风刮落的干松枝与硬木断枝带回引火", 0.55, 0.45, group="弄柴·山路", bucket="出门走走", where="海边小镇", wx="dry", link="get_wood", outdoor=True),
        _e("去坡上柴料场挑二三十公斤便宜半湿硬木柴或带湿原段，拉回仓棚劈开码在通风干燥架上晾着", 0, 0.5, group="弄柴·柴场", bucket="镇上谋生", where="海边小镇", wx="dry", link="get_wood", outdoor=True),
        _e("退潮后去漂流物小湾高潮线以上拾雨水冲刷晒透的干陆枝，或挑根结实浮木带去船坞换干硬木柴", 0, 0.55, group="弄柴·岸边", bucket="水域探索", where="海边小镇", wx="dry", link="get_wood", outdoor=True, min_temp=4.0, low_tide=True),

        # ---------- 海边小镇：重头大活（big=True，可干半天~一整天，中间正常吃饭歇息后接着干透） ----------
        _e("趁好天去坡上柴料场、船坞或林边拉回百来公斤大圆木和粗硬木，花大半天锯劈并码满棚下大柴垛", 0, 0.9, group="囤柴大活", bucket="船舶整备", where="海边小镇", wx="dry", link="get_wood", outdoor=True, big=True),
        _e("趁白天把船屋和仓棚里堆着的未劈大圆木一口气锯断劈成硬木柴垛码满棚下，顺手烧炉夹炭", 0.3, 0.85, group="劈柴大活", bucket="船舶整备", where="海边小镇", wx="dry", link="split_wood", outdoor=True, big=True),
        _e("去煮盐棚扎扎实实帮大半天大工挑海水添柴，一口气换回一大罐闷炭和工钱扛回船屋", 0, 0.85, group="帮工换炭", bucket="镇上谋生", where="海边小镇", wx="dry", link="get_charcoal", outdoor=True, big=True),
        _e("划小船把沉没旧街或半沉大楼一整片仔细扫透打捞，满载废铜铁件和旧物拖回仓棚分类归置", 0, 0.85, group="下水打捞", bucket="水域探索", where="海边小镇", wx="dive", link="salvage", outdoor=True, min_water=4.0, big=True),
        _e("花大半天把仓棚攒的废铜废铁全拆解捆好过秤卖钱，顺路把家里米面油盐和耐放菜一次买齐", 0, 0.85, group="卖废铜", bucket="镇上谋生", where="海边小镇", wx="dry", link="scrap_sell", outdoor=True, big=True),
        _e("趁无风大晴天把船屋里外彻底大扫除，全套铺盖海图衣物搬上甲板洗晒透、储物舱仓棚全归置", 0.55, 0.75, group="全屋大扫除", bucket="船舶整备", where="海边小镇", wx="sunny", link="cleanup", outdoor=True, min_temp=3.0, big=True),
        _e("把船舱矮桌、灶台和储物舱彻底翻一遍，倒掉放馊变质的剩菜坏食，把空脏竹筐、旧传单、烂报纸和用不上的破烂分拣扔掉或归置利索", 0.5, 0.75, group="清屋倒垃圾", bucket="船舶整备", where="海边小镇", link="cleanup"),
        _e("花大半天给船屋和打捞船集中检修过冬：塞紧漏风板缝、加固船篷帆布、绞盘除锈上油并做木工修补", 0.35, 0.8, group="船屋检修", bucket="船舶整备", where="海边小镇", wx="dry", outdoor=True, big=True),
        _e("趁便宜鲜货多，花大半天集中剖洗腌渍一大批海鱼晒成鱼干熏鱼，或腌满一大坛过冬咸菜存好", 0.5, 0.75, group="囤粮晒腌", bucket="船舶整备", where="海边小镇", wx="dry", outdoor=True, big=True),
        _e("去船坞或码头接大半天重头短工，帮老船匠修大木船或帮渔民集中补网卸货，挣笔大工钱或换批硬木料", 0, 0.8, group="大短工", bucket="镇上谋生", where="海边小镇", wx="dry", link="get_wood", outdoor=True, big=True),

        # ---------- 海边小镇：全气象分档专属事件（小雨/中雨/暴雨/雨前 · 轻雪/雨夹雪/小雪/大雪 · 有风/大风/狂风 · 薄雾/浓雾/散雾 · 天冷/结冰 · 酷暑/烈日/闷热 · 雨后放晴） ----------
        _e("下了一场雨，把船上能接水的桶盆都摆出来接雨水，看雨点落进水里", 0.6, 0.6, group="存雨水", bucket="天候应对", where="海边小镇", wx="rain", short=True),
        _e("外头下着细密小雨，打着伞去码头布告板和杂货铺顺路逛了一圈，顺便打听新鲜菜价", 0, 0.65, group="小雨闲逛", bucket="出门走走", where="海边小镇", wx="rain", outdoor=True),
        _e("扛着中雨冲去打捞船和仓棚压紧帆布、把舱底积水舀干，顺手确认系船缆绳没松", 0.4, 0.85, group="中雨巡船", bucket="天候应对", where="海边小镇", wx="mid_rain", outdoor=True),
        _e("顶着中雨躲进杂货铺或船坞檐下避雨，顺便蹭听大陆广播或帮老船匠递木料搭把手", 0, 0.85, group="躲雨见闻", bucket="观察闲逛", where="海边小镇", wx="mid_rain", outdoor=True),
        _e("冒着中雨跑到码头棚子底下找躲雨渔民闲聊，顺便打听雨停后哪片水域好摸货", 0, 0.85, group="躲雨见闻", bucket="镇上谋生", where="海边小镇", wx="mid_rain", outdoor=True, link="salvage"),
        _e("仗着魂魄体淋不着凉，雨幕里飘去半沉学校或半淹商店街走廊听雨敲铁皮顶、顺手探路", 0.95, 0, group="雨中探路", bucket="出门走走", where="海边小镇", wx="mid_rain", outdoor=True),
        _e("暴雨涨潮浪砸码头，十万火急冒雨冲去打捞船和仓棚抢绑松脱缆绳、抢收差点滑下海的废铁工具", 0.5, 1.0, group="暴雨抢险", bucket="天候应对", where="海边小镇", wx="heavy_rain", outdoor=True),
        _e("暴雨里码头或镇上有人急喊船缆快断、货要泡水，顶着大雨冲出去救场，完事挣回工钱或热食谢礼", 0, 0.95, group="暴雨救场", bucket="镇上谋生", where="海边小镇", wx="heavy_rain", outdoor=True),
        _e("大雨把旧城和上游的木料或封口旧箱冲进港湾浅滩，冒雨在防波堤盯准落点或先抢拽回仓棚等船长拍板", 0.7, 0.95, group="暴雨抢货", bucket="水域探索", where="海边小镇", wx="heavy_rain", outdoor=True, link="salvage"),
        _e("暴雨砸得铁皮舱顶震天响，边拿盆接漏水点检查舱缝、边借炉火拆摆白天摸回来的旧零件", 0.8, 0.8, group="暴雨守舱", bucket="天候应对", where="海边小镇", wx="heavy_rain"),
        _e("雷声炸响闪电照亮半沉旧城剪影，平时威风的丛雨反倒怕大雷缩回船舱往炕边和主人身边躲", 0.95, 0.4, group="雷雨怕雷", bucket="心绪人情", where="海边小镇", wx="heavy_rain"),
        _e("暴雨前天色骤黑海鸟贴水乱飞，赶在雨砸下来前冲去晒鱼场帮渔民抢收鱼干，对方塞了几条鱼干或零钱致谢", 0, 0.95, group="雨前抢收", bucket="镇上谋生", where="海边小镇", wx="pre_storm", outdoor=True),
        _e("天上零星飘起小雪花，伸手到舱门外接了几片看它在掌心一点点化掉", 0.8, 0.7, group="轻雪接雪", bucket="观察闲逛", where="海边小镇", wx="light_snow", short=True),
        _e("外头飘着零星小雪，把舱门和仓棚防潮帘拉严实，顺手检查露天摆的东西别受潮", 0.45, 0.75, group="轻雪护物", bucket="船舶整备", where="海边小镇", wx="light_snow", short=True),
        _e("雨夹雪冻得铁皮甲板直打滑，赶紧抓把炉灰撒上防滑、把系船缆绳上的冰碴敲干净", 0.55, 0.85, group="除冰防滑", bucket="天候应对", where="海边小镇", wx="sleet", outdoor=True, short=True),
        _e("雨夹雪把甲板和码头木板淋得湿滑，拎着扫帚把船舷边半化不化的雪泥扫进海里", 0.4, 0.8, group="清雪泥", bucket="天候应对", where="海边小镇", wx="sleet", outdoor=True, short=True),
        _e("外头飘起雪花，半沉旧城屋顶盖了一层薄白，跑上甲板踩脚印、捏小雪球玩得不亦乐乎", 0.9, 0.85, group="玩雪", bucket="出门走走", where="海边小镇", wx="snow", outdoor=True),
        _e("雪天甲板或高地坡道印了一串小猫和野鸟脚印，顺着一路摸过去发现了平时没注意的避风角落", 0.8, 0.8, group="追雪印", bucket="出门走走", where="海边小镇", wx="snow", outdoor=True),
        _e("雪天飘出去绕着落白的海港和海上鸟居看了一圈，回来趁记着样子给主人画一张雪海画", 0.95, 0.5, group="雪景画", bucket="出门走走", where="海边小镇", wx="snow", outdoor=True),
        _e("积雪压沉仓棚和船篷帆布，拿长竹竿把顶上厚雪扑簌簌捅下来，差点落自己一头雪沫", 0.7, 0.85, group="扫棚雪", bucket="天候应对", where="海边小镇", wx="heavy_snow", outdoor=True, short=True),
        _e("海风吹得晾衣绳和船旗哗哗响，跑上甲板把松掉的绳结重新系紧，顺便看远处翻起的白浪头", 0.65, 0.65, group="轻风巡甲板", bucket="船舶整备", where="海边小镇", wx="wind", outdoor=True, short=True),
        _e("岸边风浪偏大出不了小船，站在高处防波堤看浪花拍礁石、顺便挑下次退潮好摸货的湾口", 0.55, 0.7, group="观浪探湾", bucket="观察闲逛", where="海边小镇", wx="wind", outdoor=True),
        _e("浪大起来，把甲板上没收的绳索水桶一样样收进舱里", 0.6, 0.6, group="天气", bucket="天候应对", where="海边小镇", wx="strong_wind", short=True),
        _e("趁大风大浪刚把海底杂物拍上高潮线，顶着风去漂流物小湾抢拣最新鲜的海漂木料与铁件", 0.5, 0.85, group="大风捡漂", bucket="水域探索", where="海边小镇", wx="strong_wind", outdoor=True, link="salvage"),
        _e("风浪大补给船靠不了岸，码头布告板和杂货铺前聚了一堆人嘀咕行情，顺手记下缺什么货回去找船长商量精打细算", 0.5, 0.8, group="风浪停航", bucket="镇上谋生", where="海边小镇", wx="strong_wind", outdoor=True),
        _e("大风刮得人站不稳，反倒乘着海风在船篷上空飘得歪歪扭扭玩上瘾，差点撞上桅杆", 0.9, 0, group="乘风玩", bucket="出门走走", where="海边小镇", wx="strong_wind", outdoor=True),
        _e("狂风掀巨浪扑上防波堤，十万火急和码头渔民一起拉双缆把船屋与打捞船捆死防撞堤", 0, 1.0, group="台风固船", bucket="天候应对", where="海边小镇", wx="gale", outdoor=True),
        _e("台风或狂风稍歇的空当，十万火急探出舱门巡一圈船壳与仓棚铁皮顶有没有被掀开", 0.7, 0.95, group="台风巡检", bucket="天候应对", where="海边小镇", wx="gale", outdoor=True, short=True),
        _e("海面浮着一层淡薄海雾，远处的灯塔和半沉旧城轮廓隐隐约约，靠在船栏边看了好一阵", 0.7, 0.6, group="薄雾望海", bucket="观察闲逛", where="海边小镇", wx="light_fog", short=True),
        _e("薄雾罩着海港，码头边湿漉漉的空气清凉，顺着海堤溜达了一圈听渔民吆喝", 0.55, 0.65, group="薄雾走堤", bucket="出门走走", where="海边小镇", wx="light_fog", outdoor=True),
        _e("浓雾锁港看不清码头桩位，有渔船靠岸迷了向，提着煤油风灯站在堤头把船引回岸挣了谢礼", 0, 0.95, group="雾港引航", bucket="镇上谋生", where="海边小镇", wx="heavy_fog", outdoor=True),
        _e("白茫茫大雾里飘出去想探旧街，结果转了两圈彻底迷向、稀里糊涂绕回自家船尾闹了笑话", 0.95, 0, group="雾中迷路", bucket="出门走走", where="海边小镇", wx="heavy_fog", outdoor=True),
        _e("日头一升大雾忽然散开，泡在海里的旧城区和摩天轮像从云里浮出来一样，赶紧记下样子回来讲给主人听", 0.8, 0.8, group="雾散浮城", bucket="观察闲逛", where="海边小镇", wx="fog_clear", outdoor=True),
        _e("浓雾里听见看不见船影的远方汽笛和沉闷钟声，隔着舷窗紧张巴巴猜了半天是什么船", 0.75, 0.7, group="雾港听声", bucket="观察闲逛", where="海边小镇", wx="heavy_fog", short=True),
        _e("清早铁皮甲板和栏杆结满白霜踩着咯吱响，舀一瓢温水浇化冻住的门栓和水桶盖", 0.7, 0.8, group="化霜冻", bucket="天候应对", where="海边小镇", wx="freeze", short=True),
        _e("严寒清晨海面腾起一片白茫茫的“海浩”水汽像仙境一样，看呆了赶紧拉人过来看这难得奇景", 0.9, 0.75, group="冬晨海浩", bucket="观察闲逛", where="海边小镇", wx="freeze", outdoor=True),
        _e("寒潮冷得直哈气，绕去煮盐棚或公共澡堂外头蹭热气，顺手搭把手换点热乎吃食或打听镇上消息", 0, 0.85, group="寒潮蹭暖", bucket="镇上谋生", where="海边小镇", wx="cold", outdoor=True),
        _e("天寒退潮后浅滩小水洼边沿结了薄冰，蹲在礁石边把薄冰一块块踩碎玩，顺手翻翻石缝", 0.8, 0.8, group="严寒踩冰", bucket="水域探索", where="海边小镇", wx="freeze", outdoor=True, low_tide=True),
        _e("冷得直哈白气，把番薯埋进柴炉热灰里，缩在烧烫的砖炕边等焦香味飘出来跟主人分着吃", 0.8, 0.8, group="严寒烘薯", bucket="天候应对", where="海边小镇", wx="cold", link="wood_stove"),
        _e("连冻几天难得撞上无风大太阳，把受潮卷边的旧海图、作业本和下水换洗衣裳全摊上甲板晒透，顺便鼓动船长趁好日头出船", 0.75, 0.85, group="暖阳晒物", bucket="船舶整备", where="海边小镇", wx="winter_sun", outdoor=True),
        _e("大热天闷得发晕，扑通跳进船边海水里降温，顺手朝甲板泼水打起水仗", 0.7, 0.95, group="酷暑戏水", bucket="水域探索", where="海边小镇", wx="hot", outdoor=True),
        _e("日头毒得晃眼，躲到船篷阴凉处或高架桥洞底下吹穿堂风，拿冷水罐镇瓜果解暑", 0.8, 0.8, group="酷暑乘凉", bucket="出门走走", where="海边小镇", wx="hot_sun", outdoor=True),
        _e("雷阵雨前又闷又热、鱼群全浮出水面换气，赶紧抓起网兜或鱼竿趁机到船边捞一票", 0.7, 0.85, group="闷热捞鱼", bucket="水域探索", where="海边小镇", wx="hot_muggy", outdoor=True),
        _e("暴雨大风刚停放晴，抢在镇民前头冲去漂流物小湾扫头茬货，翻找刚冲上岸的好木料或旧铁箱回来给船长看", 0.7, 1.0, group="雨后扫滩", bucket="水域探索", where="海边小镇", wx="after_storm", outdoor=True, link="salvage"),
        _e("风雨刚过海面挂起彩虹，去退潮旧街瞧见泥沙冲开后新露出的旧铺子角落，赶紧回船屋拉船长和同伴定夺", 1.0, 0.6, group="雨后探新", bucket="水域探索", where="海边小镇", wx="after_storm", outdoor=True, link="salvage", low_tide=True),
        _e("在打捞船上擦洗吊钩工具、盘好船用缆绳并清点网兜吊篮，把船收拾利索随时待命", 0, 0.6, group="收拾打捞船", bucket="船舶整备", where="海边小镇", wx="dry", outdoor=True),
        _e("外头风浪大没法下海，窝在船舱里给打捞船的铁滑轮、撬棍和扳手上油除锈", 0, 0.6, group="收拾打捞船", bucket="船舶整备", where="海边小镇", wx="wind"),
        _e("拎着空油壶去坡上杂货铺打回一壶煤油，顺手带了一小盒火柴", 0, 0.45, group="伺候油灯", bucket="镇上谋生", where="海边小镇", wx="dry", outdoor=True),
        _e("攒了几天的换洗衣裳拿淡水和海水省着用洗净，晾在背风有日头的地方", 0.25, 0.4, group="洗衣裳", bucket="船舶整备", where="海边小镇", wx="sunny", link="laundry", outdoor=True, min_temp=3.0),
        _e("赶上大晴天，把船舱里的被褥铺盖抱到甲板上晒得蓬松暖和", 0.5, 0.6, group="晒铺盖", bucket="船舶整备", where="海边小镇", wx="sunny", outdoor=True, min_temp=4.0),

        # ---------- 海边小镇：水下探索与浅水打捞（仅亚托莉下水；sea_temp 冬季下限 4.0°C） ----------
        _e("潜到沉了的水族馆，钻进当年的海底隧道，隔着玻璃看外头游来游去的鱼", 0, 0.75, group="水下玩", bucket="水域探索", where="海边小镇", wx="dive", outdoor=True, min_water=4.0),
        _e("潜到水下的游乐园，看长满藤壶的旋转木马在蓝绿的水光里静静立着", 0, 0.7, group="水下玩", bucket="水域探索", where="海边小镇", wx="dive", outdoor=True, min_water=4.0),
        _e("潜到水下的钟楼边，轻轻碰了一下铜钟外沿，听沉闷的声响在水里荡开", 0, 0.65, group="水下玩", bucket="水域探索", where="海边小镇", wx="dive", outdoor=True, min_water=4.0),
        _e("换好下水衣钻进浅海蚀洞，看顶上漏下来的光束在水底晃动", 0, 0.7, group="水下玩", bucket="水域探索", where="海边小镇", wx="dive", outdoor=True, min_water=4.0),
        _e("潜到沉了的邮局门口，看一排铁皮信箱里头钻出几只寄居蟹", 0, 0.65, group="水下溜达", bucket="水域探索", where="海边小镇", wx="dive", outdoor=True, min_water=4.0),
        _e("潜到海底沙地和海葵礁石区，找埋在沙里只露两只眼睛的比目鱼、逗海葵缩成一团", 0, 0.7, group="水下玩", bucket="水域探索", where="海边小镇", wx="dive", outdoor=True, min_water=4.0),
        _e("潜到水下旧街或沉没铺子外沿，摸回几段厚实铜管与旧金属件放回仓棚，顺便记下里头还有大件等船长定要不要出船拉", 0, 0.95, group="下水打捞", bucket="水域探索", where="海边小镇", wx="dive", outdoor=True, min_water=4.0, link="salvage"),
        _e("潜到沉了的旧超市、车站或渔具仓外沿，捞回一批废铜缆线、铅坠或未开封旧铁盒带回船屋给船长瞧", 0, 0.9, group="下水打捞", bucket="水域探索", where="海边小镇", wx="dive", outdoor=True, min_water=4.0, link="salvage"),
        _e("去港边检修系留的小潜艇舱盖与电量，看看海况顺便盘算拉船长挑个点开出去探一趟深水区", 0, 0.75, group="小潜艇", bucket="水域探索", where="海边小镇", wx="sub", outdoor=True, link="salvage"),

        # ---------- 主人情绪专属插曲（仅命中 mood_states 时放行，平时硬拦截绝不污染日常） ----------
        # 1u_self：刚踩小雷，急刹车收手改细节
        _e("意识到刚才说话冲撞或毛手毛脚惹主人皱眉，立刻停下惹烦的小动作，乖乖把欠妥的地方收拾顺手", 1.2, 0.3, group="收手改细节", bucket="心绪人情", short=True, mood_states=("1u_self",)),
        _e("察觉主人刚才语气微凉，马上收起较劲和碎念，把惹他嫌烦的细节逐样改妥帖，动作放轻不再添乱", 0.3, 1.2, group="收手改细节", bucket="心绪人情", short=True, mood_states=("1u_self",)),
        # 2u_self：刚发火，聚焦具体祸事当场止损 + 复盘 + 找主人说清
        _e("翻开随身本子逐条复盘惹主人生气那件事错在哪一步，先动手把烂摊子收拾好，再盘算怎么实打实补救", 0, 1.4, group="复盘止损", bucket="心绪人情", mood_states=("2u_self",)),
        _e("连飘都懒得飘，落地抱膝坐炕边把刚才惹祸的来龙去脉从头捋明白，想清自己错在哪便起身先动手补救", 1.4, 0, group="复盘止损", bucket="心绪人情", mood_states=("2u_self",)),
        _e("围绕惹主人生气的那件具体事当场止损，老老实实把闯下的窟窿补上、把弄乱惹烦的摊子拾掇利索", 1.0, 1.0, group="当场止损", bucket="心绪人情", mood_states=("2u_self",)),
        _e("把错处和补救打算理清楚后，鼓起勇气主动找主人把话说开，不躲着也不含糊糊弄", 1.1, 1.1, group="认错沟通", bucket="心绪人情", short=True, mood_states=("2u_self",)),
        # 3_self：严重冷战/关系危机，坐不住地深层破冰
        _e("心里真慌了连寻常活都静不下心，在屋里来回踱步、看着旧物想起主人平时的好，反复琢磨根子上的毛病", 1.2, 1.2, group="深层反思", bucket="心绪人情", mood_states=("3_self",)),
        _e("坐在矮桌边认认真真给主人写一张短纸条压在显眼处，把想明白的错处和以后具体怎么改一字一句写清楚", 1.1, 1.1, group="留纸条破冰", bucket="心绪人情", mood_states=("3_self",)),
        _e("实在坐不住也不想再这么僵着，鼓起勇气主动找主人摊开说句掏心窝的话，诚诚恳恳求个把话说开的机会", 1.2, 1.2, group="主动破冰", bucket="心绪人情", short=True, mood_states=("3_self",)),
        # 2d_self：冷战刚松动，小心翼翼重建信任
        _e("见主人总算松口肯搭理，凡事关主人的活干得格外仔细，拿不准的先问一声绝不自作主张，把说好的改变做出来", 1.1, 1.2, group="重建信任", bucket="心绪人情", mood_states=("2d_self",)),
        _e("悄悄把先前惹祸那块收拾得妥妥帖帖，留心主人的反应，试探着把做好的成果拿给主人过目", 1.1, 1.0, group="递成果试探", bucket="心绪人情", mood_states=("2d_self",)),
        # 1d_self：消气余波，暗自松口气殷勤升温
        _e("暗自长舒一口气，干起活来格外麻利殷勤，顺手给主人沏杯热茶或拾掇一道合口小菜端过去", 1.0, 1.2, group="松气殷勤", bucket="心绪人情", mood_states=("1d_self",)),
        _e("心里一块石头落了地，眉眼舒展开来，趁着气氛回暖乖乖把屋里打理妥当、找个自然话头陪主人说说话", 1.2, 0.9, group="回暖亲近", bucket="心绪人情", mood_states=("1d_self",)),
        # other：室友挨训/松动（仅 peer_aware=True 时触发）
        _e("见室友刚挨了主人训情绪低落，悄悄递杯温水帮她把错处点透、一起想对症补救的法子，顺手替她顶上家务", 1.1, 1.1, group="帮室友复盘", bucket="心绪人情", mood_states=("1u_other", "2u_other", "3_other")),
        _e("瞧出屋里刚松动些许，顺手张罗一顿热乎饭菜或找件要大家一起搭手的小事，自然给室友和主人搭个说话台阶", 1.1, 1.1, group="搭台阶缓和", bucket="心绪人情", mood_states=("2d_other", "1d_other")),
        # both：两人一块挨训后的单人侧兜底（含夜间）
        _e("拉着同伴在屋里小声复盘两人一块闯的祸，各自把分内那块窟窿补齐，商量好别推诿、诚诚恳恳跟主人认错", 1.1, 1.1, group="同心补过", bucket="心绪人情", mood_states=("1u_both", "2u_both", "3_both", "2d_both", "1d_both")),
        # out：主人在外头受气/累了（绝不瞎认错，视季节/在不在家体贴陪护备茶水，不硬写烧柴炉端热汤）
        _e("知道主人是在外头受了委屈累着了，气鼓鼓替主人抱不平，放轻动静把屋里拾掇清静、他在家就安安静静守近旁陪着，不在就等他回来", 1.3, 0.4, group="外头受气陪护", bucket="心绪人情", mood_states=("1u_out", "2u_out", "3_out", "2d_out", "1d_out")),
        _e("知道主人外头烦心累坏了，悄悄备好顺口茶水或合季节的清淡吃食，把家务活全包圆，他在家醒着就温和陪着歇口气", 0.4, 1.3, group="外头受气暖胃", bucket="心绪人情", mood_states=("1u_out", "2u_out", "3_out", "2d_out", "1d_out")),
        # happy：主人顺心开心（-1）
        _e("见主人今天顺心高兴，挑家里现有好食材多费点心思加一道拿手小菜或点心助兴，趁气氛正好图个乐呵", 1.0, 1.2, group="开心助兴", bucket="心绪人情", mood_states=("happy",)),
        _e("趁主人兴致高心情好，把最近刚拾掇好的小玩意或新鲜见闻拿出来讨句夸，凑上去热闹地说说话", 1.2, 1.0, group="顺心讨夸", bucket="心绪人情", short=True, mood_states=("happy",)),
    ),
    "together": (
        # ---------- 主人情绪专属双人项（仅两人同处冲突时放行） ----------
        _t("两人一块挨训后正经坐矮桌边把祸事摊开复盘，各自认清错处，分工把烂摊子补实再一起找主人把话说开", 1.4, group="共同复盘", bucket="心绪人情", mood_states=("1u_both", "2u_both", "3_both")),

        # ---------- 通用 ----------
        _t("两人玩一个自创的小游戏或比一场小比赛", 0.8, group="游戏", bucket="手边静心"),
        _t("两人互相教对方一样拿手的小本事", 0.5, group="学本事", bucket="心绪人情"),
        _t("一个人教另一个人一样小技巧", 0.4, group="学本事", bucket="心绪人情"),
        _t("两人比了一场耐性或眼力，谁也不服谁", 0.5, group="游戏", bucket="心绪人情"),

        # ---------- 穗织 ----------
        _t("两人一起去商店街逛一逛", 0.8, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _t("两人一起去温泉街或河边走走", 0.8, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _t("两人一起照料院子里的花草", 0.5, group="花草", bucket="船舶整备", where="穗织", wx="dry", outdoor=True),
        _t("两人一起帮神社扫了半天落叶", 0.4, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _t("两人一起大扫除，把屋子里外收拾一遍", 0.25, bucket="船舶整备", where="穗织"),
        _t("两人一起洗衣服、晒被子", 0.5, bucket="船舶整备", where="穗织", wx="sunny", outdoor=True),

        # ---------- 海边小镇 ----------
        _t("跟船长一起开打捞船或小潜艇出海深潜打捞", 1.2, group="深潜打捞", bucket="水域探索", where="海边小镇", wx="dive", link="captain_salvage", outdoor=True, min_water=4.0, big=True),
        _t("两人结伴拉回一批大圆木和粗硬木，花大半天齐心锯劈、把棚下过冬大柴垛码得满满当当", 0.9, group="囤柴大活", bucket="船舶整备", where="海边小镇", wx="dry", link="get_wood", outdoor=True, big=True),
        _t("趁好天气带上干粮水壶远足野餐一整天，把山丘灯塔、旧信号塔、海鸥岩或海上鸟居一路逛透", 0.75, group="一整天远足", bucket="出门走走", where="海边小镇", wx="sunny", outdoor=True, min_temp=5.0, big=True),
        _t("两人一起去打捞船清点船缆、试绞盘和吊钩，顺手商量下一趟拉船长去哪片沉屋探探", 0.85, group="收拾打捞船", bucket="船舶整备", where="海边小镇", wx="dry", outdoor=True),
        _t("退潮时两人结伴下浅滩或礁石滩，一边抓小蟹海螺一边比谁翻出的废铁或怪石头多", 0.9, group="赶海", bucket="水域探索", where="海边小镇", wx="dry", outdoor=True, low_tide=True),
        _t("两人划小船逛水下旧街或海上鸟居，一个掌桨一个趴船边指认水底下的旧招牌和红绿灯", 0.85, group="划船看海", bucket="水域探索", where="海边小镇", wx="calm", outdoor=True, min_temp=5.0),
        _t("两人去半沉学校或灯塔小石屋一起探险，回来一人一句讲给主人听", 0.8, group="半沉学校", bucket="出门走走", where="海边小镇", wx="dry", outdoor=True),
        _t("两人把仓棚里攒的废铁铜件分拣捆好，估出斤两后一块回船屋问船长什么时候拿去卖", 0.8, group="卖废铜", bucket="镇上谋生", where="海边小镇", wx="dry", outdoor=True, link="scrap_sell"),
        _t("两人结伴去半淹废楼没泡水的干二三楼探荒，丛雨飘上高窗探路、亚托莉搭梯搬运，淘些受潮不大的旧棉被、厚布帘或旧器物回来晒补", 0.9, group="废楼拾荒", bucket="水域探索", where="海边小镇", wx="dry", outdoor=True, link="salvage"),
        _t("两人在矮桌上拿贝壳石子自创棋局、翻花绳或比眼力，输的给赢的端水或夸一句", 0.8, group="游戏", bucket="手边静心", where="海边小镇"),
        _t("两人凑在一起对着旧海图圈下一处想去的地方，写好小纸条等主人拍板", 0.75, group="旧海图", bucket="心绪人情", where="海边小镇"),
        _t("外头刮风下雨出不了门，两人窝在船舱里守着铁桶柴炉烤火讲怪谈、聊以前的事", 0.7, bucket="天候应对", where="海边小镇", wx="mid_rain", link="wood_stove"),
        _t("暴雨砸得舱顶噼啪响，两人一边守着柴炉烘湿衣查渗水、一边摊开海图圈定雨停后拉船长抢头茬的路线", 0.9, group="暴雨守舱", bucket="天候应对", where="海边小镇", wx="heavy_rain", link="wood_stove"),
        _t("海上起了大风浪，两人一起把甲板上的桶盆绳索抢收进舱，再把舱门栓牢", 0.7, group="天气", bucket="天候应对", where="海边小镇", wx="strong_wind", short=True),
        _t("狂风大浪扑上码头，两人十万火急冲出去合力拉紧船屋与打捞船缆绳、把仓棚帆布压石块绑牢", 0.95, group="台风固船", bucket="天候应对", where="海边小镇", wx="gale", outdoor=True),
        _t("外头大雪落满甲板，两人跑上甲板堆了个歪歪扭扭的小雪人、互扔雪球闹得满身雪沫", 0.95, group="玩雪", bucket="出门走走", where="海边小镇", wx="heavy_snow", outdoor=True),
        _t("风雨刚停放晴，两人拎着大网兜结伴冲去漂流物小湾和礁石滩抢捡头茬冲上岸的好货", 0.95, group="雨后扫滩", bucket="水域探索", where="海边小镇", wx="after_storm", outdoor=True, link="salvage"),
        _t("酷暑天热得直冒汗，两人一个泡水里一个蹲船舷打水仗，闹累了再一块躲船篷底下吹风", 0.9, group="酷暑戏水", bucket="水域探索", where="海边小镇", wx="hot", outdoor=True),
        _t("晚上围着铁桶柴炉边烤暖手脚边轮流讲怪谈或瞎编水下旧城的奇闻，讲到一半互相吓唬拆台", 0.85, group="围炉夜话", bucket="心绪人情", where="海边小镇", link="wood_stove"),
        _t("在矮桌油灯下翻出白天攒的小零碎或贝壳玻璃片，两人商量着挑顺眼的拼成小挂件或摆件", 0.8, group="摆弄旧零碎", bucket="手边静心", where="海边小镇"),
        _t("晚上闲着无聊，两人在矮桌上拿旧作业本和彩笔玩你画我猜或接龙画怪鱼，画歪了笑作一团", 0.85, group="画画比试", bucket="心绪人情", where="海边小镇"),
    ),
    "night_twists": (
        # ---------- 通用（均改为单人视角起念，去翻本子/发呆/补小事凑数） ----------
        _e("晚上抬头看星星或月亮看了很久", 0.5, 0.7, bucket="观察闲逛", wx="sunny"),
        _e("给身上的衣裳添了两针线脚，把磨松的纽扣或开线处补牢", 0.35, 0.45, group="修东西", bucket="手边静心", short=True),
        _e("睡前给主人写一张小纸条或留言", 0.6, 0.6, group="写纸条", bucket="心绪人情", short=True, late_night=True),

        # ---------- 穗织夜晚 ----------
        _e("夜里风吹得竹林沙沙响，疑神疑鬼不敢一个人待着", 0.6, 0, group="怪声", bucket="天候应对", where="穗织"),
        _e("独自去神社高处赏月，想了好多事", 0.9, 0, bucket="观察闲逛", where="穗织", wx="sunny", outdoor=True),
        _e("在神社里轻轻巡了一圈夜", 0.5, 0, bucket="出门走走", where="穗织", wx="dry", outdoor=True),
        _e("哼着童谣打发长夜", 0.5, 0, group="唱歌", bucket="心绪人情", where="穗织"),
        _e("放张唱片听，跟着哼两句老调子", 0.25, 0.3, group="唱歌", bucket="手边静心", where="穗织"),
        _e("夜里在院子附近听见一点动静，探头看了一眼才安心", 0.4, 0.4, group="怪声", bucket="观察闲逛", where="穗织"),

        # ---------- 海边小镇夜晚（去翻账本/看黑海，留真有事可干的晚间事件 + 短事标记） ----------
        _e("夜里有人提着灯到码头或打捞船边急问明早能不能下水帮捞掉海里的物件，记下地方和出价等船长拍板", 0, 0.7, group="打捞所·夜单", bucket="镇上谋生", where="海边小镇", wx="dry"),
        _e("就着油灯摊开旧海图，拿铅笔圈出明天想拉船长一起去探的一两处水下旧屋或新路线", 0.65, 0.85, group="旧海图", bucket="手边静心", where="海边小镇"),
        _e("油灯下摆弄白天摸回来的旧小物件或废零件，琢磨能不能修好或拼成好玩的小东西", 0.55, 0.75, group="摆弄旧零碎", bucket="手边静心", where="海边小镇"),
        _e("就着油灯拧开旧收音机调频道，居然撞上一段大陆深夜电台节目或老歌，听得入了神", 0.65, 0.75, group="听夜播", bucket="手边静心", where="海边小镇"),
        _e("晚上在矮桌上拿彩笔比赛画想象中的深海怪鱼或水下旧城，画完互相挑刺笑成一团", 0.8, 0.75, group="画画比试", bucket="手边静心", where="海边小镇"),
        _e("夜里捻小油灯讲五百年前或海上的怪谈，反倒把自己吓着往炕边缩", 0.85, 0.5, group="怪声", bucket="心绪人情", where="海边小镇"),
        _e("夜里海面浮着一层薄雾，港口灯标晕出一圈朦胧光晕，伏在舷窗边看了好一阵", 0.65, 0.6, group="薄雾望海", bucket="观察闲逛", where="海边小镇", wx="light_fog", short=True),
        _e("夜里浓雾锁港，水面上飘来旧城钟楼被风吹响的闷声，竖着耳朵听了半天不敢开窗", 0.85, 0.5, group="怪声", bucket="天候应对", where="海边小镇", wx="heavy_fog", short=True),
        _e("夜里暴雨砸得铁皮舱顶砰砰响，披衣打手电探头查看系船缆绳和舱顶有没有渗水", 0.65, 0.85, group="暴雨守舱", bucket="天候应对", where="海边小镇", wx="heavy_rain", short=True),
        _e("夜里飘起小雪，隔着舷窗看雪花借着码头微光悄悄落在船篷和海面上", 0.8, 0.8, group="玩雪", bucket="观察闲逛", where="海边小镇", wx="light_snow"),
        _e("严寒夜里把柴炉压出暖意，躲在烧烫的砖炕被窝里听船外寒风呼啸、小声聊以前的趣事", 0.8, 0.8, group="严寒烘薯", bucket="心绪人情", where="海边小镇", wx="cold", link="wood_stove"),
        _e("夏夜闷热睡不着，拖着凉席到甲板上吹海风、比赛数天上的星星和海面渔火", 0.8, 0.8, group="酷暑乘凉", bucket="观察闲逛", where="海边小镇", wx="hot", outdoor=True),
        _e("夜里退大潮露出平时看不见的旧街屋顶，或岸边泛出幽蓝海萤，趴在舷窗边看了好一阵", 0.6, 0.6, group="夜潮海萤", bucket="观察闲逛", where="海边小镇", wx="sunny"),
        _e("夜里听见船底下有大鱼蹭过船板的咕咚声，悄悄伏在舷边打探了好半天", 0.6, 0.6, group="大鱼蹭船", bucket="观察闲逛", where="海边小镇", wx="dry", short=True),
        _e("睡前拿热水泡暖冻凉的手脚，浑身暖和过来再钻进被窝", 0.55, 0.6, group="睡前泡脚", bucket="心绪人情", where="海边小镇", short=True),
        _e("把明早下水要换的轻便衣裳和干毛巾提前叠放在顺手的位置", 0, 0.5, group="备下水衣", bucket="船舶整备", where="海边小镇", short=True),
        _e("借着炉火或油灯影子在舱壁上玩手影戏，比谁捏的狐狸、大鱼和海怪更像，闹到互相拆台", 0.75, 0.75, group="手影戏", bucket="心绪人情", where="海边小镇"),
        _e("拿彩笔和旧作业本给对方画夜间肖像，一个嫌画得太圆、一个嫌画得太凶，当场互掐笑成一团", 0.75, 0.75, group="画画比试", bucket="手边静心", where="海边小镇"),
        _e("夜里突然馋起镇上买不到的大陆甜食（芭菲、草莓蛋糕之类），越聊越馋干脆画在纸上过眼瘾", 0.8, 0.65, group="夜聊馋嘴", bucket="心绪人情", where="海边小镇"),
        _e("熄灯躺下睡不着，窝在被窝里小声聊起以前刚遇见主人那阵的糗事，说着说着先笑出声", 0.75, 0.75, group="被窝夜话", bucket="心绪人情", where="海边小镇"),
        _e("夜里有只野猫或海鸟跳上铁皮船篷顶哒哒走来走去，探头一看反被它居高临下瞪了一眼", 0.75, 0.7, group="篷顶来客", bucket="观察闲逛", where="海边小镇", short=True),
        _e("远海驶过一艘亮着暖黄灯火的大船，远远拉了一声沉闷长汽笛，伏在舷窗边猜它开往大陆哪座港口", 0.65, 0.7, group="夜船汽笛", bucket="观察闲逛", where="海边小镇", short=True),
        _e("镇上坡顶今晚难得放柴油发电，远处几盏路灯突然刷地亮起来，甚至顺风飘来半首模糊的大陆老歌", 0.7, 0.7, group="镇上亮灯", bucket="观察闲逛", where="海边小镇", short=True),
        _e("睡前悄悄给明天想拉船长去探的水下旧街起怪外号（像「蟹大王老巢」），标在旧海图边准备逗主人笑", 0.7, 0.75, group="旧海图", bucket="手边静心", where="海边小镇", short=True),
        _e("夜里退大潮后防波堤石缝里噼啪作响，打眼一瞧是一群小蟹趁黑爬上来抢地盘，看热闹看了半天", 0.65, 0.7, group="夜潮海萤", bucket="水域探索", where="海边小镇", wx="dry", low_tide=True, short=True),
        _e("晴夜海面平得像镜子，满天星斗倒映在水面上，伏在舷边连水底下沉城的黑影都隐隐看得见", 0.7, 0.7, group="星海倒影", bucket="观察闲逛", where="海边小镇", wx="sunny"),
        _e("夜里细雨敲得铁皮船顶像打鼓，靠在舷窗边看码头灯光在水洼里晃成一团，顺着雨声哼起旧调子", 0.75, 0.65, group="雨夜听顶", bucket="心绪人情", where="海边小镇", wx="rain"),
        _e("中雨夜里远海忽然亮起一道白亮闪电，一瞬把水里半沉旧城和摩天轮照得清清楚楚，吓得往炕边一缩", 0.9, 0.5, group="雷雨怕雷", bucket="天候应对", where="海边小镇", wx="mid_rain", short=True),
        _e("夜里大风把一件沾满海藻的怪漂流物「哐当」拍上甲板，趁风歇探头先拽回舱角，打算明早给主人瞧", 0.55, 0.8, group="大风漂物", bucket="天候应对", where="海边小镇", wx="strong_wind", short=True),
        _e("狂风巨浪把船屋晃得直打摆子，夜里不敢睡沉，隔阵子探头确认缆绳没松、顺便互相壮胆熬过风头", 0.65, 0.9, group="台风守夜", bucket="天候应对", where="海边小镇", wx="gale"),
        _e("夜里大雪压沉船篷「噗通」滑进海里一大团，吓了一跳探头出去看，满海面浮着还没化透的白雪沫", 0.85, 0.75, group="雪落海面", bucket="观察闲逛", where="海边小镇", wx="snow", short=True),
        _e("寒潮冰点夜里炕头烧得暖烘烘，借着铁桶柴炉透出的红火光暖脚丫，缩在被窝边聊起从前过冬的旧事", 0.85, 0.7, group="围炉夜话", bucket="心绪人情", where="海边小镇", wx="freeze", link="wood_stove", late_night=True),
        _e("守着烧旺的铁桶柴炉，拿炉沿烘热几条小鱼干或干粮当夜里零嘴，顺便煨一壶热水慢慢喝", 0.8, 0.85, group="围炉零嘴", bucket="心绪人情", where="海边小镇", link="wood_stove"),
        _e("就着油灯把白天淘回或捞上来的铜铁小零件一件件擦去锈迹、试着上油拧松卡死的螺丝", 0.55, 0.85, group="摆弄旧零碎", bucket="手边静心", where="海边小镇"),
        _e("在船舱矮桌边翻出旧麻绳和补网梭，慢悠悠补几道渔网破口、顺手练几种新学的船员绳结", 0.7, 0.8, group="补网绳结", bucket="手边静心", where="海边小镇"),
        _e("窝在柴炉旁翻看补给船捎来的大陆旧报纸或旧图鉴，挑稀奇的段落念出来消磨晚上", 0.75, 0.8, group="看书", bucket="手边静心", where="海边小镇"),
        _e("在油灯下把矮桌抽屉里攒的旧纸片、贝壳、小徽章和玻璃珠倒出来重新挑拣归置，顺手回味每件哪儿捡的", 0.75, 0.75, group="摆弄旧零碎", bucket="手边静心", where="海边小镇"),
        _e("夜里船舱风缝漏冷气，找来旧布条或纸捻顺着舷窗和门缝仔仔细细塞严实，顺手把油灯灯芯剪齐", 0.65, 0.8, group="修东西", bucket="船舶整备", where="海边小镇"),
        _e("夜里听见外头浪拍码头，坐在炉边一边烤火一边替明天的打捞或集市采买列一张歪歪扭扭的小清单", 0.65, 0.8, group="旧海图", bucket="手边静心", where="海边小镇"),
        _e("夜里闲得发慌，趁炉火暖和在舱里玩起叠贝壳或抛接小石子的小把戏，跟自己较劲非要创个新纪录", 0.8, 0.75, group="游戏", bucket="心绪人情", where="海边小镇"),
    ),
    "pastimes": (
        # ---------- 通用（不产出新东西、不凭空吃库存零食） ----------
        _e("练一样拿手或不拿手的小本事", 1.0, 0.7, group="练本事", bucket="手边静心"),
        _e("靠着打个盹", 0.8, 0.4, bucket="心绪人情"),
        _e("玩单手翻花绳，换着花样挑出新结法，举着看半天", 0.5, 0.4, group="绳结", bucket="手边静心"),
        _e("练习编绳结，把同一段绳翻来覆去换着法子打结", 0.5, 0.5, group="绳结", bucket="手边静心"),
        _e("坐着听风听浪，跟着节拍轻声哼曲子", 0.4, 0.35, group="唱歌", bucket="心绪人情"),

        # ---------- 穗织手边消遣 ----------
        _e("看书，看到哪算哪", 1.0, 1.2, group="看书", bucket="手边静心", where="穗织"),
        _e("泡一壶茶，坐着慢慢喝", 0.5, 0.4, bucket="心绪人情", where="穗织"),
        _e("翻一本画册或图鉴，一页页慢慢看", 0.8, 0.6, bucket="手边静心", where="穗织"),
        _e("练字，一张纸写满了再换一张", 0.8, 0.5, bucket="手边静心", where="穗织"),
        _e("看漫画", 0.7, 0.5, bucket="手边静心", where="穗织"),
        _e("剥个橘子或一把瓜子，慢慢吃", 0.7, 0.5, bucket="心绪人情", where="穗织"),
        _e("画画：院子、屋檐、窗外看见的东西", 0.5, 0.7, bucket="手边静心", where="穗织"),
        _e("拼一副拼图，拼到哪算哪", 0.5, 0.7, bucket="手边静心", where="穗织"),
        _e("翻食谱，琢磨下回做什么菜", 0.3, 0.7, bucket="手边静心", where="穗织"),
        _e("织点东西（围巾、手套、袜子），一针一针慢慢来", 0.5, 0.6, bucket="手边静心", where="穗织"),
        _e("折纸", 0.6, 0.6, bucket="手边静心", where="穗织"),
        _e("照料院子里的盆栽，浇水、掐黄叶", 0.6, 0.6, group="花草", bucket="船舶整备", where="穗织"),
        _e("解谜题、填字游戏", 0.4, 0.6, bucket="手边静心", where="穗织"),
        _e("剪纸，剪个窗花或小动物", 0.5, 0.5, bucket="手边静心", where="穗织"),
        _e("玩九连环或孔明锁", 0.4, 0.5, bucket="手边静心", where="穗织"),
        _e("写日记", 0.3, 0.5, bucket="手边静心", where="穗织"),
        _e("看一份报纸，挑感兴趣的读", 0.3, 0.5, bucket="手边静心", where="穗织"),
        _e("一个人摆将棋棋谱，琢磨下一步", 0.6, 0.4, bucket="手边静心", where="穗织"),
        _e("背和歌，对着歌牌念上句猜下句", 0.6, 0.4, bucket="手边静心", where="穗织"),
        _e("做针线，绣个小花样", 0.5, 0.4, bucket="手边静心", where="穗织"),
        _e("读诗集，挑喜欢的句子抄下来", 0.4, 0.4, group="看书", bucket="手边静心", where="穗织"),
        _e("一个人玩纸牌接龙", 0.4, 0.4, bucket="手边静心", where="穗织"),
        _e("把想说的话写成小诗或短句", 0.4, 0.3, bucket="手边静心", where="穗织"),

        # ---------- 海边小镇：严格锚定船屋固有物件（海图合并去重、去擦小刀与默数拍子） ----------
        _e("用彩笔在旧作业本空白页上画窗户外面看见的海、海鸟或船", 0.6, 0.7, group="画画", bucket="手边静心", where="海边小镇"),
        _e("摊开祖母留下的旧海图，对着窗外认旧街水道并拿铅笔在边角标出浅水礁石", 0.45, 0.65, group="旧海图", bucket="手边静心", where="海边小镇"),
        _e("在旧作业本背面练字，慢慢写满一页边角", 0.45, 0.35, group="练字", bucket="手边静心", where="海边小镇"),
        _e("拿捡来的小木块或贝壳试着磨或串个小挂件送主人", 0.6, 0.65, group="小手工", bucket="手边静心", where="海边小镇"),
        _e("翻旧报纸或旧传单认大陆的新鲜词，琢磨现在外头是什么样", 0.55, 0.6, group="旧报纸", bucket="手边静心", where="海边小镇"),
        _e("缝补磨破或松了线脚的随身衣物", 0.25, 0.3, group="修东西", bucket="船舶整备", where="海边小镇"),
        _e("抱着旧钓竿试了试轮座和竿梢的松紧，把松掉的细绳重新绕牢", 0, 0.45, group="钓鱼", bucket="船舶整备", where="海边小镇"),
        _e("坐在甲板边放一竿空线垂到海里看鱼绕着游，钓不钓得上都随它", 0.45, 0.5, group="钓鱼", bucket="观察闲逛", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("翻看旧日志本或作业本前面写过的几页，对照着看这段日子的变化", 0.35, 0.4, group="旧物", bucket="手边静心", where="海边小镇"),
        _e("翻出旧报纸角落的填字谜、数独或脑筋急转弯，拿铅笔死磕琢磨，解不出来就较劲嘟囔半天", 0.55, 0.7, group="解旧谜题", bucket="手边静心", where="海边小镇"),
        _e("拿贝壳和小石子在矮桌上画棋盘，一个人左右手互搏下五子棋，还一本正经给自己记胜负分", 0.65, 0.65, group="自弈棋局", bucket="手边静心", where="海边小镇"),
        _e("用废纸片折一整支迷你纸船和纸潜艇舰队，在旧海图上排开阵势推演下次出海路线", 0.65, 0.7, group="折纸舰队", bucket="手边静心", where="海边小镇"),
        _e("挑几枚扁平贝壳或光滑小木片，拿那七支彩笔在上面画怪表情、小鱼或迷你护身符图案", 0.65, 0.65, group="小手工", bucket="手边静心", where="海边小镇"),
        _e("模仿大陆广播里播音员的腔调，捧着旧报纸挑一段旧闻一本正经地小声试读，念顺口了自己先偷乐", 0.55, 0.65, group="学播音腔", bucket="心绪人情", where="海边小镇"),
        _e("在旧作业本空白页上凭记忆画「穗织神社」和「海边船屋」对照小连环画，边画边补旁白", 0.75, 0.35, group="画画", bucket="手边静心", where="海边小镇"),
        _e("在旧传单背面模仿旧时代店铺招牌字，煞有介事地给自家打捞所设计新牌匾和宣传标语", 0.5, 0.7, group="设计招牌", bucket="手边静心", where="海边小镇"),
        _e("凭记忆默写旧时代流行歌或老童谣的词，忘词的地方自己胡编两句押韵的顺口溜硬接上去", 0.7, 0.55, group="填词哼歌", bucket="心绪人情", where="海边小镇"),
        _e("趁屋里没人注意，对着圆舷窗反光偷偷练习威风凛凛的「大人气势」表情，练完自己先憋不住笑", 0.75, 0, group="练威风脸", bucket="心绪人情", where="海边小镇"),
        _e("拿旧作业本给船屋里捞回来的旧东西编「高性能打捞所藏品图鉴」，挨个写上煞有介事的星级评语", 0, 0.75, group="编藏品录", bucket="手边静心", where="海边小镇"),
        _e("外头下着雨，听着雨点砸铁皮舱顶的节奏，拿手指敲矮桌跟着雨声即兴打拍子哼小曲", 0.65, 0.6, group="敲雨打拍", bucket="心绪人情", where="海边小镇", wx="rain"),
        _e("外头起风浪把船身晃得一起一伏，趁船晃在矮桌上叠贝壳和小木块平衡塔，赌船晃几下才塌", 0.65, 0.65, group="船晃叠塔", bucket="手边静心", where="海边小镇", wx="wind"),
        _e("外头飘雪时凑近起雾的圆舷窗哈一口白气，拿指尖在雾气上画小船和大鱼连环画看它慢慢化掉", 0.75, 0.7, group="雪窗画画", bucket="观察闲逛", where="海边小镇", wx="light_snow"),
        _e("天冷缩在铁桶柴炉暖气边，拿废纸边角剪出小雪花和小鱼窗花，比划着贴在舷窗角上装点船舱", 0.7, 0.65, group="炉边剪纸", bucket="手边静心", where="海边小镇", wx="cold", link="wood_stove"),
    ),
    "idles": (
        # ---------- 通用 ----------
        _e("靠在窗边，看外面", 0.8, 0.8, bucket="窗边望海"),
        _e("坐在矮桌边，什么也不干", 0.8, 0.8, bucket="船舱歇息"),
        _e("坐着听外头的动静", 0.5, 0.5, bucket="船舱歇息"),
        _e("趴在桌上歇一会儿", 0.5, 0.6, bucket="船舱歇息"),
        _e("浮在半空慢悠悠打转", 0.8, 0, bucket="船舱歇息"),

        # ---------- 穗织 ----------
        _e("在廊下坐着，看院子", 1.0, 1.0, bucket="甲板看海", where="穗织"),
        _e("在屋里躺一会儿", 0.6, 0.8, bucket="船舱歇息", where="穗织"),
        _e("在院子里站着吹吹风", 0.7, 0.6, bucket="甲板看海", where="穗织", wx="dry", outdoor=True),
        _e("坐在门口的台阶上，看路上的人", 0.5, 0.7, bucket="甲板看海", where="穗织", wx="dry", outdoor=True),
        _e("坐在廊下晃着腿，看天上的云", 1.0, 0.8, bucket="甲板看海", where="穗织"),
        _e("倚着院门框，看外头的路", 0.7, 0.6, bucket="甲板看海", where="穗织"),
        _e("在堂屋席子上抱着膝盖坐着", 0.6, 0.7, bucket="船舱歇息", where="穗织"),
        _e("坐在檐下的台阶上晒太阳", 0.8, 0.8, bucket="甲板看海", where="穗织", wx="sunny", outdoor=True),
        _e("趴在窗台上，下巴搁在手背上", 0.6, 0.6, bucket="窗边望海", where="穗织"),
        _e("在院子里慢慢转了几圈", 0.6, 0.5, bucket="甲板看海", where="穗织", wx="dry", outdoor=True),
        _e("坐在楼梯最下面一级发呆", 0.4, 0.6, bucket="船舱歇息", where="穗织"),
        _e("靠着廊柱站着，什么也不想", 0.6, 0.5, bucket="甲板看海", where="穗织"),
        _e("在廊下躺平，看檐角", 0.7, 0.4, bucket="甲板看海", where="穗织"),
        _e("盘腿坐在堂屋正中，望着门口", 0.5, 0.5, bucket="船舱歇息", where="穗织"),
        _e("蹲在院子角落看地上的蚂蚁搬东西", 0.5, 0.6, bucket="甲板看海", where="穗织", wx="dry", outdoor=True),
        _e("坐在灶房门槛上歇着", 0.3, 0.6, bucket="船舱歇息", where="穗织"),
        _e("坐在廊下，数院子里的竹子", 0.5, 0.5, bucket="甲板看海", where="穗织"),

        # ---------- 海边小镇（区分甲板、窗边、舱内防寒） ----------
        _e("坐在甲板上，看海", 0.8, 0.8, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("坐在码头边上晃着腿，看船进进出出", 0.7, 0.7, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("趴在船栏上，看水里的小鱼游来游去", 0.7, 0.8, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("在船舱避风的角落里躺一会儿", 0.6, 0.7, bucket="船舱歇息", where="海边小镇"),
        _e("坐在船头，吹海风", 0.7, 0.6, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=8.0),
        _e("躺在甲板上，看天上的云", 0.6, 0.5, bucket="甲板看海", where="海边小镇", wx="sunny", outdoor=True, min_temp=10.0),
        _e("浮在船篷顶上，望着海面", 0.8, 0, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True),
        _e("坐在甲板上，望着远处泡在海里的旧城区", 0.3, 0.3, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("坐在码头边，看人修船补网", 0.5, 0.6, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("坐在船舷上，看潮水把海草推来推去", 0.6, 0.6, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("靠着舱壁打盹，被船一晃晃醒", 0.6, 0.6, bucket="船舱歇息", where="海边小镇"),
        _e("蹲在甲板上，看船篷的影子一点点挪", 0.5, 0.5, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("缩在船舱里拢着衣襟，隔着圆舷窗看外头灰蒙蒙的海面", 0.7, 0.6, bucket="窗边望海", where="海边小镇"),
        _e("坐在铁桶柴炉边的小矮凳上，伸手烤着余温发呆", 0.7, 0.7, group="烘潮气", bucket="炉边守夜", where="海边小镇", link="wood_stove"),
        _e("盘腿坐在砖炕上，听船身随着暗涌一下一下轻轻摇晃", 0.6, 0.6, bucket="船舱歇息", where="海边小镇"),
        _e("飘在船舱半空贴着顶梁，暖烘烘的不想下来", 0.7, 0, bucket="炉边守夜", where="海边小镇"),
        _e("窝在横梁挂着的吊床里轻轻一晃一晃，什么也不想地打发时间", 0.7, 0.7, bucket="船舱歇息", where="海边小镇"),
        _e("盘腿坐在烤得温热的砖炕上，把下巴搁在膝盖上，听船底水波咕噜咕噜拍着铁壳", 0.7, 0.65, bucket="船舱歇息", where="海边小镇"),
        _e("趴在书桌边，顺着圆舷窗透进来的一块光斑看灰尘在半空慢悠悠打转", 0.65, 0.65, bucket="窗边望海", where="海边小镇", wx="sunny"),
        _e("外头落着雨，缩在船舱里听雨点噼里啪啦敲打铁皮船顶，听得眼皮直发沉", 0.75, 0.7, bucket="船舱歇息", where="海边小镇", wx="rain"),
        _e("外头风浪正大，裹着被角窝在砖炕里，由着船屋像大摇篮似的一起一伏地晃", 0.7, 0.7, bucket="船舱歇息", where="海边小镇", wx="wind"),
        _e("海面起着白雾，伏在圆舷窗前眯眼盯着雾里若隐若现的灯塔尖尖走神", 0.7, 0.65, bucket="窗边望海", where="海边小镇", wx="fog"),
        _e("外头飘着雪，靠在窗边看雪花斜斜掠过防波堤、一落进黑蓝海水里就不见影", 0.75, 0.7, bucket="窗边望海", where="海边小镇", wx="snow"),
        _e("趁冬日无风出太阳，搬张小凳坐在甲板背风向阳处眯着眼晒暖，连手指头都晒热乎了", 0.75, 0.7, bucket="甲板看海", where="海边小镇", wx="winter_sun", outdoor=True),
    ),
    "night_idles": (
        # ---------- 通用 ----------
        _e("在灯底下坐着，什么也不干", 0.8, 0.8, bucket="炉边守夜"),
        _e("躺在被褥上歇着，还没睡", 0.6, 0.7, bucket="船舱歇息"),
        _e("靠在窗边，看外头的夜色", 0.6, 0.6, bucket="窗边望海"),
        _e("坐着听外头夜里的动静", 0.6, 0.6, bucket="船舱歇息"),
        _e("趴在矮桌上歇一会儿", 0.5, 0.6, bucket="船舱歇息"),
        _e("坐在被褥边，还不想躺下", 0.6, 0.6, bucket="船舱歇息"),
        _e("坐在被褥边抱着膝盖发呆", 0.6, 0.6, bucket="船舱歇息"),
        _e("闭着眼歇着，把白天的事过一遍", 0.3, 0.6, bucket="船舱歇息"),
        _e("趴在被褥上，脸埋在枕头里", 0.5, 0.5, bucket="船舱歇息"),

        # ---------- 穗织 ----------
        _e("坐在廊下，吹一会儿夜风", 0.5, 0.5, bucket="甲板看海", where="穗织"),
        _e("坐在廊下，看院子里的月光", 0.7, 0.6, bucket="甲板看海", where="穗织", wx="sunny"),
        _e("靠着门框，听隔壁屋的动静", 0.5, 0.5, bucket="船舱歇息", where="穗织"),
        _e("在堂屋席子上躺着，看房梁", 0.5, 0.5, bucket="船舱歇息", where="穗织"),
        _e("浮在窗边，看镇上的灯一盏盏熄掉", 0.7, 0, bucket="窗边望海", where="穗织"),
        _e("在院子里站一会儿，吸几口凉气", 0.5, 0.5, bucket="甲板看海", where="穗织", wx="dry", outdoor=True),
        _e("坐在廊下，听远处的虫叫", 0.6, 0.6, bucket="甲板看海", where="穗织"),

        # ---------- 海边小镇 ----------
        _e("坐在甲板上，听浪声", 0.6, 0.6, bucket="甲板看海", where="海边小镇", wx="dry", outdoor=True, min_temp=5.0),
        _e("靠在舷窗边，看月光落在海面上", 0.7, 0.7, bucket="窗边望海", where="海边小镇", wx="sunny"),
        _e("躺在砖炕上，听船底下的水声", 0.7, 0.7, bucket="船舱歇息", where="海边小镇"),
        _e("隔着窗玻璃望着外头黑漆漆的海面发呆", 0.6, 0.6, bucket="窗边望海", where="海边小镇", wx="dry"),
        _e("浮在船篷顶上，看满天的星星", 0.8, 0, bucket="甲板看海", where="海边小镇", wx="sunny", outdoor=True),
        _e("躺在砖炕上，听风把舱外篷布吹得一鼓一鼓", 0.6, 0.6, bucket="船舱歇息", where="海边小镇"),
        _e("趴在舷窗上，看远处旧城区黑沉沉的影子", 0.4, 0.4, bucket="窗边望海", where="海边小镇"),
        _e("裹着毯子或被角在舱口探头，看海面上偶尔一闪的渔火", 0.6, 0.5, bucket="窗边望海", where="海边小镇", wx="dry"),
        _e("把被子拉到下巴底下，听外头海风擦过桅杆的呼呼声", 0.7, 0.6, bucket="船舱歇息", where="海边小镇"),
        _e("守着一豆调得很小的油灯火苗，看影子在舱壁上轻轻晃", 0.6, 0.6, bucket="炉边守夜", where="海边小镇"),
        _e("窝在横梁挂着的吊床里裹着薄毯轻轻荡着，听外头海浪一下一下拍防波堤", 0.65, 0.65, bucket="船舱歇息", where="海边小镇"),
        _e("靠在暖烘烘的砖炕头，趁铁桶柴炉还留着一点暗红余火，盯着炉门缝里透出的微光放空", 0.75, 0.75, bucket="炉边守夜", where="海边小镇", link="wood_stove"),
        _e("借着窗外防波堤尽头和远处港口的零星微光，侧躺在砖炕上什么也不干地发一会儿呆", 0.65, 0.65, bucket="窗边望海", where="海边小镇"),
        _e("浮在船舱半空贴着温热的屋顶横梁慢悠悠转半圈，往下瞅一眼静悄悄的船舱", 0.75, 0, bucket="炉边守夜", where="海边小镇"),
        _e("听着夜雨一阵紧一阵松地砸在铁皮船篷上，缩在暖和被窝里眨着眼数雨声发困", 0.8, 0.75, bucket="船舱歇息", where="海边小镇", wx="rain"),
        _e("夜里风大船身吱呀轻晃，把被角掖紧贴着炕壁躺着，听风从烟管口呜呜掠过去", 0.75, 0.75, bucket="船舱歇息", where="海边小镇", wx="wind"),
        _e("夜里落着细雪，靠在圆舷窗边看码头微光映出飘飘扬扬的雪影，安静得连浪声都闷了半拍", 0.8, 0.75, bucket="窗边望海", where="海边小镇", wx="snow"),
        _e("夜里海雾漫过防波堤，窗外白茫茫一片什么也看不清，抱膝坐在炕边安安静静听雾里的水声", 0.75, 0.7, bucket="窗边望海", where="海边小镇", wx="fog"),
    ),
}


# 说的是同一回事的几条：冷却按组算（抽到其中一条，同组的一起打折），在一个池子里合起来也只算一条的分量。
# 这是默认值：网页上改池子时每条自己带组（pools.json 里的 group）。这里另外列着以前池子里的老说法，
# 只用来认出以前每天抽到的记录
GROUPS: dict[str, tuple[str, ...]] = {}
for _pool_rows in _DEFAULT_POOLS_RAW.values():
    for _row in _pool_rows:
        _grp = _row.get("group") or ""
        if _grp:
            GROUPS.setdefault(_grp, ())
            if _row["text"] not in GROUPS[_grp]:
                GROUPS[_grp] = (*GROUPS[_grp], _row["text"])

LEGACY_GROUPS = {
    "旧物": (
        "给收藏的小物件重新分类、摆放", "在商店街淘到一样有意思的小玩意儿",
        "收拾出一堆用不上的东西，打算送人", "去旧零件铺或废铁堆淘一样旧时代的小东西",
        "在商店街的旧货铺或钟表铺淘到一样旧时代的小东西（机械表、发条玩具之类）",
        "把白天得来的小东西擦干净收好",
        "夜里翻到自己收着的小本子，看起以前记下的事",
    ),
    "绳结": (
        "翻花绳",
        "玩单手翻花绳，翻出个新花样就举起来给对方看",
        "坐在甲板背风处补理旧鱼线和网绳，偶尔抬头看一会儿海",
    ),
    "看书": ("安安静静待着：看书、发呆", "安安静静看书或发呆", "安安静静宅着：看书、发呆或睡午觉"),
    "花草": ("种点花草，或照料院子里的盆栽",),
    "游戏": ("玩一个游戏或比一场小比赛", "两人在家玩个游戏或比一场小比赛"),
    "练本事": ("认真练一样拿手或不拿手的本事", "练一样拿手或不拿手的本事"),
    "唱歌": ("哼起以前的童谣（《通行了》之类）", "放张唱片听，或跟着学两句"),
    "修东西": (
        "船上一块松了的木板、一截磨毛的缆绳得修补",
        "常用的某样东西坏了，得想办法修或换",
        "缝补一件衣服，或修补一样旧用品",
        "一个人动手修东西，另一个在旁边看着出主意",
        "拿家里松脱的锅柄或旧灯具去船坞边的修理铺，找老船匠修配好",
        "缝补磨破的衣裳",
        "坐在甲板上补渔网，补着补着看一会儿海",
    ),
    "学本事": (
        "教镇上的人一样本事，对方拿自家的东西来谢她",
        "把自己会的一样本事教给别人",
        "两人互相教对方一样本事",
        "一个人教另一个人一样东西",
        "镇上有人喊她帮忙修东西或搬重东西，完事给了几个钱或一点吃的",
        "镇上有人喊她帮忙修东西或搬重东西",
        "替镇上的人跑腿送东西，挣了几个跑腿钱",
        "替镇上的人跑腿送东西",
        "帮人照看小孩、小动物或店面，人家回来塞给她一点吃的",
        "帮人照看小孩、小动物或店面",
    ),
    "赶海": (
        "退潮了，下到浅滩翻石头、捡冲上来的旧东西",
        "去漂流物小湾转了一圈，在冲上来的东西里翻了半天",
        "两人一起退潮时下到浅滩，翻石头、捡冲上来的东西",
        "退潮时去礁石上撬牡蛎、捡海螺，装了小半篮当晚上的菜",
        "两人一起退潮时去礁石上撬牡蛎、捡海螺",
        "趁退潮风小，两人一起提着小桶去防波堤背风处刮礁石上的野生紫菜",
        "码头上有人补网，凑过去帮着挑网眼里的海草",
        "帮码头上补网的人挑网眼里的海草，换回一小串鱼干",
        "帮人在坡上的菜地里拔草、收菜",
        "帮人在坡上的菜地里拔草、收菜，分到一篮菜",
        "去坡上的诊所拿药，顺手帮老医生把药箱搬进屋",
        "去坡上的诊所拿药，顺手帮老医生把药箱搬进屋，老医生多给了两包常用药",
    ),
    "水下溜达": (
        "潜下去路过泡在海里的游泳池，在出发台上站了一会儿",
        "在水下溜达时碰见一座淹掉的小公园，秋千链子上缠着海草",
        "潜到海草林里，看鱼在海草间钻来钻去",
        "潜到沉了的邮局，看见一排还锁着的铁皮信箱",
        "潜到沉了的邮局，拉开一个没锁的信箱，里头住着几只寄居蟹",
        "潜到海里的鸟居底下，顺着参道两边的石灯笼一路游过去",
        "潜进半沉学校泡在水里的体育馆，篮球架底下有鱼在转圈",
    ),
    "水下玩": (
        "潜到沉了的水族馆，钻进当年的海底隧道，隔着玻璃看外头游来游去的鱼",
        "潜到水下的游乐园，骑上长着藤壶的旋转木马坐了一会儿",
        "潜到沉了的电影院，在座位上坐下，看银幕烂成的布条在水里飘",
        "潜到水下的钟楼，轻轻敲了一下铜钟，听钟声在水里闷闷地传开",
        "在礁石海葵区碰了碰海葵，看它一下缩起来，又数了数礁石上的海星",
        "仰面躺在海底沙地上，看海面的光一晃一晃的",
        "换好下水衣空身钻进海蚀洞，看顶上漏下来的那束光照在洞底",
        "钻进水下旧街那节沉了的电车，坐在座位上拉了拉在水里晃的吊环",
        "在水下的小公园坐上秋千，推一下，座板在水里慢悠悠晃半下就停了",
        "站在沉了的游泳池跳台上往前一扑，慢慢飘落到池底的泳道线上",
    ),
    "下水打捞": (
        "潜到沉了的图书馆，在一排排书架之间找还能看的书",
        "潜到水下的旧街，在沉没的房子之间转，摸回来一样旧时代的小东西",
        "潜到沉了的超市，在倒了的货架之间翻埋在泥里的罐头",
        "有人到打捞船上来问行情，想托船长去沉了的旧公寓捞一只上了锁的小铁箱，她记下口信等主人定接不接",
        "有人来打捞船找船长接单：想去沉了的旧公寓捞一只上了锁的小铁箱，她先记下位置和报酬等主人拍板",
        "经船长拍板接下委托后，下潜去沉了的旧公寓捞上那只上了锁的小铁箱交与船长核验",
    ),
    "打捞所": (
        "有人到打捞船上来问价，讲了半天打捞费",
        "经船长拍板接单并把捞上来的东西交到失主手上后，收下讲好的打捞费",
        "点着油灯，把这几天打捞所记下的来客问询和已获主人准许的进出账记一记",
        "夜里有人提着灯找到船屋，想托船长明早下水捞一样掉进海里的东西，她记下原委等主人拿主意",
    ),
    "海上鸟居": (
        "划船去海里的鸟居那边，在半截立在水里的鸟居底下待了一会儿",
        "在海里那座半截鸟居顶上坐了一阵，觉得水底下还留着一点很淡的灵气",
    ),
    "洗衣裳": (
        "攒了几天的衣服拿海水搓干净，最后用接的雨水过一遍，晾在甲板上",
        "两人一起拿海水搓洗攒下的衣裳，再用接的雨水过一遍，晾满甲板",
    ),
    "烘潮气": (
        "天冷返潮，把铁桶柴炉烧旺，在炉旁拉根细绳把微潮的厚衣裳和毛巾烘得干爽暖和",
        "天冷返潮，把铁桶柴炉烧旺，在炉旁拉根细绳把微潮的衣裳、鞋袜和毛巾烘得干爽暖和",
    ),
    "缩在船舱里拢着衣襟，隔着圆舷窗看外头灰蒙蒙的海面": (
        "缩在船舱里裹着外套，隔着圆舷窗看外头灰蒙蒙的海面",
    ),
    "裹着毯子或被角在舱口探头，看海面上偶尔一闪的渔火": (
        "裹着薄被坐在甲板上，看海面上偶尔一闪的渔火",
    ),
    "躺在铺上，听风把舱外篷布吹得一鼓一鼓": (
        "躺在黑里，听船篷被风吹得一鼓一鼓",
    ),
}

_DEFAULT_GROUP = {
    row["text"]: row["group"]
    for rows in _DEFAULT_POOLS_RAW.values()
    for row in rows
    if row.get("group")
}
_DEFAULT_BUCKET = {
    row["text"]: row["bucket"]
    for rows in _DEFAULT_POOLS_RAW.values()
    for row in rows
    if row.get("bucket")
}
_LEGACY_GROUP = {text: name for name, items in LEGACY_GROUPS.items() for text in items}


def cool_key(text: str, groups: dict | None = None) -> str:
    """冷却按什么算：在组里的按组，不在的按它自己。groups 是这次用的池子里每条的组（``group_map``）。"""
    text = str(text)
    if groups is not None and text in groups:
        return groups[text] or text
    return _DEFAULT_GROUP.get(text) or _LEGACY_GROUP.get(text) or text


def cool_factor(days, table: dict | None = None) -> float:
    """隔了 days 天没抽到时的折扣；None 是很久没抽到。table 不给就按插曲那套；
    表里没有的天数按 1，过了 7 天每天再加一点，最多 COOL_MAX。"""
    if days is None:
        return COOL_MAX
    days = max(1, int(days))
    table = table or COOLDOWN
    if days in table:
        return table[days]
    return min(COOL_MAX, 1.0 + COOL_BONUS_PER_DAY * max(0, days - 7))


# ---------- 池子的数据：代码里这份是默认值，网页改过就存 pools.json ----------
POOL_KINDS = ("twists", "night_twists", "together", "pastimes", "idles", "night_idles")
POOL_LABELS = {"twists": "白天的插曲", "night_twists": "晚上的插曲", "together": "两人一起", "pastimes": "手边的消遣",
               "idles": "白天闲着的样子", "night_idles": "晚上闲着的样子"}
POOL_TEXT_MAX = 80
POOL_GROUP_MAX = 12
POOL_BUCKET_MAX = 12
POOL_WEIGHT_MAX = 5.0
POOL_WHEN_MAX = 20
POOL_WHERE_MAX = 12
DEFAULT_WHEN = {
    row["text"]: row["when"]
    for rows in _DEFAULT_POOLS_RAW.values()
    for row in rows
    if row.get("when")
}
DEFAULT_WHERE = {
    row["text"]: row["where"]
    for rows in _DEFAULT_POOLS_RAW.values()
    for row in rows
    if row.get("where")
}


WX_LABELS = {
    "": "不限天气",
    "sunny": "需晴好/晴夜",
    "dry": "需无中大雨（毛毛雨/小雨/普通海风不拦）",
    "calm": "需风平浪静（划船/水面）",
    "dive": "需水下作业海况（风≤4级、无浓雾）",
    "sub": "需潜艇出港海况（风≤5级，雾不拦）",
    "rain": "需下小雨/中雨（1~7.9mm，不含纯雪）",
    "mid_rain": "需下中雨（2.5~7.9mm）",
    "heavy_rain": "需下大雨/暴雨（≥8mm）",
    "pre_storm": "需暴雨将至前（当前未大雨、2小时内将下暴雨）",
    "light_snow": "需零星小雪（刚飘雪未积厚）",
    "sleet": "需雨夹雪/湿雪结冰（近冰点）",
    "snow": "需下小雪/薄积雪",
    "heavy_snow": "需下大雪/厚积雪（≥2mm/h 或累计≥5mm）",
    "light_fog": "需薄雾（轻雾）",
    "heavy_fog": "需浓雾/大雾",
    "fog_clear": "需白天刚起过雾、正在散雾",
    "fog": "需起雾（薄雾/浓雾均可）",
    "wind": "需有风浪（5~6级）",
    "strong_wind": "需大风大浪（6~7级）",
    "gale": "需狂风/台风（≥8级）",
    "cold": "需天寒（≤3.5℃）",
    "freeze": "需结冰霜冻（≤0℃）",
    "winter_sun": "需冬日暖阳（≤12℃且晴朗微风无雨）",
    "hot": "需酷暑/大热天（≥28℃）",
    "hot_sun": "需酷暑烈日暴晒（≥28℃且晴朗无雨）",
    "hot_muggy": "需雷阵雨前闷热（≥26℃且将下中大雨）",
    "after_storm": "需明显风雨刚过后放晴",
}
LINK_LABELS = {
    "": "无特殊联动",
    "wood_stove": "烧柴炉时（有干柴且天凉/阴雨）",
    "get_wood": "干柴低于30公斤安全线时提权（满50公斤大幅降权、满100公斤停排）",
    "split_wood": "家里有未劈原木/大木头时触发（缺柴提权）",
    "get_charcoal": "闷炭低于500克安全线时提权（满1000克降权）",
    "laundry": "近36h未洗衣且无湿衣时",
    "salvage": "缺零钱或距上次打捞≥3天时提高权重",
    "scrap_sell": "家里有废铜/废铁待卖库存时",
    "captain_salvage": "有船长同意的出海打捞打算、主人醒着且白天时",
    "cleanup": "屋里坏食物或积压旧杂物较多时提权（干净无坏菜时降权）",
}
_SALVAGE_GROUPS = frozenset(("下水打捞", "浅滩捡废", "深潜打捞", "废楼拾荒"))
# 此次重构新增默认条目白名单：合并自定义 pools.json 时只补入白名单新条，不复活用户主动删掉的旧默认条
_NEW_DEFAULT_TEXTS = frozenset((
    "飘去半淹旧楼没泡水的干二三楼和高地废弃旧屋探路，瞅瞅里头有没有干爽可用的旧棉被、厚窗帘布或旧器物，记准屋号回来告诉船长和亚托莉",
    "去半淹旧街未泡水的干二三楼或高地废弃旧屋翻找旧物，挑些受潮不大的旧毛毯、厚布帘或日用铁器扛回船屋拍灰晒透修补着用",
    "挑几件水下捞回的耐泡铜铁件、旧工具或厚玻璃瓶，拎去半淹商店街旧衣铺或镇民处以物易物，换点厚布、旧冬衣或家里缺的日用品",
    "两人结伴去半淹废楼没泡水的干二三楼探荒，丛雨飘上高窗探路、亚托莉搭梯搬运，淘些受潮不大的旧棉被、厚布帘或旧器物回来晒补",
    "有人到打捞船问行情，想托船长捞一样沉在旧城区或港湾里的物件，记下位置和出价等船长定接不接、几点出船",
    "有人在码头急着找打捞所，刚有东西掉进港边水里想趁涨潮前捞上来，记下原委和报酬立刻找船长拿主意",
    "飘去半沉旧街或沉屋上空转了一圈，瞧见退潮后新露出一处没翻过的旧铺子或铁箱，赶紧回船屋拉船长和亚托莉定夺",
    "蹲在码头布告板和鱼摊边听来一条带报酬的打捞或清物消息，记牢地方和价钱回去告诉船长和亚托莉",
    "仓棚里攒了不少废铜废铁，先估个份量回来问船长是今天就扛去收购站过秤换钱，还是再攒攒",
    "潜到水下旧街或沉没铺子外沿，摸回几段厚实铜管与旧金属件放回仓棚，顺便记下里头还有大件等船长定要不要出船拉",
    "潜到沉了的旧超市、车站或渔具仓外沿，捞回一批废铜缆线、铅坠或未开封旧铁盒带回船屋给船长瞧",
    "去港边检修系留的小潜艇舱盖与电量，看看海况顺便盘算拉船长挑个点开出去探一趟深水区",
    "跟船长一起开打捞船或小潜艇出海深潜打捞",
    "趁好天去坡上柴料场、船坞或林边拉回百来公斤大圆木和粗硬木，花大半天锯劈并码满棚下大柴垛",
    "趁白天把船屋和仓棚里堆着的未劈大圆木一口气锯断劈成硬木柴垛码满棚下，顺手烧炉夹炭",
    "去煮盐棚扎扎实实帮大半天大工挑海水添柴，一口气换回一大罐闷炭和工钱扛回船屋",
    "划小船把沉没旧街或半沉大楼一整片仔细扫透打捞，满载废铜铁件和旧物拖回仓棚分类归置",
    "花大半天把仓棚攒的废铜废铁全拆解捆好过秤卖钱，顺路把家里米面油盐和耐放菜一次买齐",
    "趁无风大晴天把船屋里外彻底大扫除，全套铺盖海图衣物搬上甲板洗晒透、储物舱仓棚全归置",
    "把船舱矮桌、灶台和储物舱彻底翻一遍，倒掉放馊变质的剩菜坏食，把空脏竹筐、旧传单、烂报纸和用不上的破烂分拣扔掉或归置利索",
    "花大半天给船屋和打捞船集中检修过冬：塞紧漏风板缝、加固船篷帆布、绞盘除锈上油并做木工修补",
    "趁便宜鲜货多，花大半天集中剖洗腌渍一大批海鱼晒成鱼干熏鱼，或腌满一大坛过冬咸菜存好",
    "去船坞或码头接大半天重头短工，帮老船匠修大木船或帮渔民集中补网卸货，挣笔大工钱或换批硬木料",
    "两人结伴拉回一批大圆木和粗硬木，花大半天齐心锯劈、把棚下过冬大柴垛码得满满当当",
    "趁好天气带上干粮水壶远足野餐一整天，把山丘灯塔、旧信号塔、海鸥岩或海上鸟居一路逛透",
    "外头下着细密小雨，打着伞去码头布告板和杂货铺顺路逛了一圈，顺便打听新鲜菜价",
    "天上零星飘起小雪花，伸手到舱门外接了几片看它在掌心一点点化掉",
    "外头飘着零星小雪，把舱门和仓棚防潮帘拉严实，顺手检查露天摆的东西别受潮",
    "雨夹雪把甲板和码头木板淋得湿滑，拎着扫帚把船舷边半化不化的雪泥扫进海里",
    "海风吹得晾衣绳和船旗哗哗响，跑上甲板把松掉的绳结重新系紧，顺便看远处翻起的白浪头",
    "岸边风浪偏大出不了小船，站在高处防波堤看浪花拍礁石、顺便挑下次退潮好摸货的湾口",
    "海面浮着一层淡薄海雾，远处的灯塔和半沉旧城轮廓隐隐约约，靠在船栏边看了好一阵",
    "薄雾罩着海港，码头边湿漉漉的空气清凉，顺着海堤溜达了一圈听渔民吆喝",
    "夜里海面浮着一层薄雾，港口灯标晕出一圈朦胧光晕，伏在舷窗边看了好一阵",
    "意识到刚才说话冲撞或毛手毛脚惹主人皱眉，立刻停下惹烦的小动作，乖乖把欠妥的地方收拾顺手",
    "察觉主人刚才语气微凉，马上收起较劲和碎念，把惹他嫌烦的细节逐样改妥帖，动作放轻不再添乱",
    "翻开随身本子逐条复盘惹主人生气那件事错在哪一步，先动手把烂摊子收拾好，再盘算怎么实打实补救",
    "连飘都懒得飘，落地抱膝坐炕边把刚才惹祸的来龙去脉从头捋明白，想清自己错在哪便起身先动手补救",
    "围绕惹主人生气的那件具体事当场止损，老老实实把闯下的窟窿补上、把弄乱惹烦的摊子拾掇利索",
    "把错处和补救打算理清楚后，鼓起勇气主动找主人把话说开，不躲着也不含糊糊弄",
    "心里真慌了连寻常活都静不下心，在屋里来回踱步、看着旧物想起主人平时的好，反复琢磨根子上的毛病",
    "坐在矮桌边认认真真给主人写一张短纸条压在显眼处，把想明白的错处和以后具体怎么改一字一句写清楚",
    "实在坐不住也不想再这么僵着，鼓起勇气主动找主人摊开说句掏心窝的话，诚诚恳恳求个把话说开的机会",
    "见主人总算松口肯搭理，凡事关主人的活干得格外仔细，拿不准的先问一声绝不自作主张，把说好的改变做出来",
    "悄悄把先前惹祸那块收拾得妥妥帖帖，留心主人的反应，试探着把做好的成果拿给主人过目",
    "暗自长舒一口气，干起活来格外麻利殷勤，顺手给主人沏杯热茶或拾掇一道合口小菜端过去",
    "心里一块石头落了地，眉眼舒展开来，趁着气氛回暖乖乖把屋里打理妥当、找个自然话头陪主人说说话",
    "见室友刚挨了主人训情绪低落，悄悄递杯温水帮她把错处点透、一起想对症补救的法子，顺手替她顶上家务",
    "瞧出屋里刚松动些许，顺手张罗一顿热乎饭菜或找件要大家一起搭手的小事，自然给室友和主人搭个说话台阶",
    "拉着同伴在屋里小声复盘两人一块闯的祸，各自把分内那块窟窿补齐，商量好别推诿、诚诚恳恳跟主人认错",
    "两人一块挨训后正经坐矮桌边把祸事摊开复盘，各自认清错处，分工把烂摊子补实再一起找主人把话说开",
    "知道主人是在外头受了委屈累着了，气鼓鼓替主人抱不平，放轻动静把屋里拾掇清静、他在家就安安静静守近旁陪着，不在就等他回来",
    "知道主人外头烦心累坏了，悄悄备好顺口茶水或合季节的清淡吃食，把家务活全包圆，他在家醒着就温和陪着歇口气",
    "见主人今天顺心高兴，挑家里现有好食材多费点心思加一道拿手小菜或点心助兴，趁气氛正好图个乐呵",
    "趁主人兴致高心情好，把最近刚拾掇好的小玩意或新鲜见闻拿出来讨句夸，凑上去热闹地说说话",
    "借着炉火或油灯影子在舱壁上玩手影戏，比谁捏的狐狸、大鱼和海怪更像，闹到互相拆台",
    "拿彩笔和旧作业本给对方画夜间肖像，一个嫌画得太圆、一个嫌画得太凶，当场互掐笑成一团",
    "夜里突然馋起镇上买不到的大陆甜食（芭菲、草莓蛋糕之类），越聊越馋干脆画在纸上过眼瘾",
    "熄灯躺下睡不着，窝在被窝里小声聊起以前刚遇见主人那阵的糗事，说着说着先笑出声",
    "夜里有只野猫或海鸟跳上铁皮船篷顶哒哒走来走去，探头一看反被它居高临下瞪了一眼",
    "远海驶过一艘亮着暖黄灯火的大船，远远拉了一声沉闷长汽笛，伏在舷窗边猜它开往大陆哪座港口",
    "镇上坡顶今晚难得放柴油发电，远处几盏路灯突然刷地亮起来，甚至顺风飘来半首模糊的大陆老歌",
    "睡前悄悄给明天想拉船长去探的水下旧街起怪外号（像「蟹大王老巢」），标在旧海图边准备逗主人笑",
    "夜里退大潮后防波堤石缝里噼啪作响，打眼一瞧是一群小蟹趁黑爬上来抢地盘，看热闹看了半天",
    "晴夜海面平得像镜子，满天星斗倒映在水面上，伏在舷边连水底下沉城的黑影都隐隐看得见",
    "夜里细雨敲得铁皮船顶像打鼓，靠在舷窗边看码头灯光在水洼里晃成一团，顺着雨声哼起旧调子",
    "中雨夜里远海忽然亮起一道白亮闪电，一瞬把水里半沉旧城和摩天轮照得清清楚楚，吓得往炕边一缩",
    "夜里大风把一件沾满海藻的怪漂流物「哐当」拍上甲板，趁风歇探头先拽回舱角，打算明早给主人瞧",
    "狂风巨浪把船屋晃得直打摆子，夜里不敢睡沉，隔阵子探头确认缆绳没松、顺便互相壮胆熬过风头",
    "夜里大雪压沉船篷「噗通」滑进海里一大团，吓了一跳探头出去看，满海面浮着还没化透的白雪沫",
    "寒潮冰点夜里炕头烧得暖烘烘，借着铁桶柴炉透出的红火光暖脚丫，缩在被窝边聊起从前过冬的旧事",
    "翻出旧报纸角落的填字谜、数独或脑筋急转弯，拿铅笔死磕琢磨，解不出来就较劲嘟囔半天",
    "拿贝壳和小石子在矮桌上画棋盘，一个人左右手互搏下五子棋，还一本正经给自己记胜负分",
    "用废纸片折一整支迷你纸船和纸潜艇舰队，在旧海图上排开阵势推演下次出海路线",
    "挑几枚扁平贝壳或光滑小木片，拿那七支彩笔在上面画怪表情、小鱼或迷你护身符图案",
    "模仿大陆广播里播音员的腔调，捧着旧报纸挑一段旧闻一本正经地小声试读，念顺口了自己先偷乐",
    "在旧作业本空白页上凭记忆画「穗织神社」和「海边船屋」对照小连环画，边画边补旁白",
    "在旧传单背面模仿旧时代店铺招牌字，煞有介事地给自家打捞所设计新牌匾和宣传标语",
    "凭记忆默写旧时代流行歌或老童谣的词，忘词的地方自己胡编两句押韵的顺口溜硬接上去",
    "趁屋里没人注意，对着圆舷窗反光偷偷练习威风凛凛的「大人气势」表情，练完自己先憋不住笑",
    "拿旧作业本给船屋里捞回来的旧东西编「高性能打捞所藏品图鉴」，挨个写上煞有介事的星级评语",
    "外头下着雨，听着雨点砸铁皮舱顶的节奏，拿手指敲矮桌跟着雨声即兴打拍子哼小曲",
    "外头起风浪把船身晃得一起一伏，趁船晃在矮桌上叠贝壳和小木块平衡塔，赌船晃几下才塌",
    "外头飘雪时凑近起雾的圆舷窗哈一口白气，拿指尖在雾气上画小船和大鱼连环画看它慢慢化掉",
    "天冷缩在铁桶柴炉暖气边，拿废纸边角剪出小雪花和小鱼窗花，比划着贴在舷窗角上装点船舱",
    "窝在横梁挂着的吊床里轻轻一晃一晃，什么也不想地打发时间",
    "盘腿坐在烤得温热的砖炕上，把下巴搁在膝盖上，听船底水波咕噜咕噜拍着铁壳",
    "趴在书桌边，顺着圆舷窗透进来的一块光斑看灰尘在半空慢悠悠打转",
    "外头落着雨，缩在船舱里听雨点噼里啪啦敲打铁皮船顶，听得眼皮直发沉",
    "外头风浪正大，裹着被角窝在砖炕里，由着船屋像大摇篮似的一起一伏地晃",
    "海面起着白雾，伏在圆舷窗前眯眼盯着雾里若隐若现的灯塔尖尖走神",
    "外头飘着雪，靠在窗边看雪花斜斜掠过防波堤、一落进黑蓝海水里就不见影",
    "趁冬日无风出太阳，搬张小凳坐在甲板背风向阳处眯着眼晒暖，连手指头都晒热乎了",
    "窝在横梁挂着的吊床里裹着薄毯轻轻荡着，听外头海浪一下一下拍防波堤",
    "靠在暖烘烘的砖炕头，趁铁桶柴炉还留着一点暗红余火，盯着炉门缝里透出的微光放空",
    "借着窗外防波堤尽头和远处港口的零星微光，侧躺在砖炕上什么也不干地发一会儿呆",
    "浮在船舱半空贴着温热的屋顶横梁慢悠悠转半圈，往下瞅一眼静悄悄的船舱",
    "听着夜雨一阵紧一阵松地砸在铁皮船篷上，缩在暖和被窝里眨着眼数雨声发困",
    "夜里风大船身吱呀轻晃，把被角掖紧贴着炕壁躺着，听风从烟管口呜呜掠过去",
    "夜里落着细雪，靠在圆舷窗边看码头微光映出飘飘扬扬的雪影，安静得连浪声都闷了半拍",
    "夜里海雾漫过防波堤，窗外白茫茫一片什么也看不清，抱膝坐在炕边安安静静听雾里的水声",
    "晚上围着铁桶柴炉边烤暖手脚边轮流讲怪谈或瞎编水下旧城的奇闻，讲到一半互相吓唬拆台",
    "在矮桌油灯下翻出白天攒的小零碎或贝壳玻璃片，两人商量着挑顺眼的拼成小挂件或摆件",
    "晚上闲着无聊，两人在矮桌上拿旧作业本和彩笔玩你画我猜或接龙画怪鱼，画歪了笑作一团",
    "守着烧旺的铁桶柴炉，拿炉沿烘热几条小鱼干或干粮当夜里零嘴，顺便煨一壶热水慢慢喝",
    "就着油灯把白天淘回或捞上来的铜铁小零件一件件擦去锈迹、试着上油拧松卡死的螺丝",
    "在船舱矮桌边翻出旧麻绳和补网梭，慢悠悠补几道渔网破口、顺手练几种新学的船员绳结",
    "窝在柴炉旁翻看补给船捎来的大陆旧报纸或旧图鉴，挑稀奇的段落念出来消磨晚上",
    "在油灯下把矮桌抽屉里攒的旧纸片、贝壳、小徽章和玻璃珠倒出来重新挑拣归置，顺手回味每件哪儿捡的",
    "夜里船舱风缝漏冷气，找来旧布条或纸捻顺着舷窗和门缝仔仔细细塞严实，顺手把油灯灯芯剪齐",
    "夜里听见外头浪拍码头，坐在炉边一边烤火一边替明天的打捞或集市采买列一张歪歪扭扭的小清单",
    "夜里闲得发慌，趁炉火暖和在舱里玩起叠贝壳或抛接小石子的小把戏，跟自己较劲非要创个新纪录",
))
# 临睡/被窝专属条目：仅 22:00 之后（或凌晨 <06:00）才入池，防止 18:00–21:59 提前催睡
_LATE_NIGHT_TEXTS = frozenset((
    "睡前给主人写一张小纸条或留言",
    "睡前拿热水泡暖冻凉的手脚，浑身暖和过来再钻进被窝",
    "熄灯躺下睡不着，窝在被窝里小声聊起以前刚遇见主人那阵的糗事，说着说着先笑出声",
    "睡前悄悄给明天想拉船长去探的水下旧街起怪外号（像「蟹大王老巢」），标在旧海图边准备逗主人笑",
    "严寒夜里把柴炉压出暖意，躲在烧烫的砖炕被窝里听船外寒风呼啸、小声聊以前的趣事",
    "寒潮冰点夜里炕头烧得暖烘烘，借着铁桶柴炉透出的红火光暖脚丫，缩在被窝边聊起从前过冬的旧事",
    "躺在被褥上歇着，还没睡",
    "坐在被褥边，还不想躺下",
    "坐在被褥边抱着膝盖发呆",
    "趴在被褥上，脸埋在枕头里",
    "躺在砖炕上，听船底下的水声",
    "躺在砖炕上，听风把舱外篷布吹得一鼓一鼓",
    "把被子拉到下巴底下，听外头海风擦过桅杆的呼呼声",
    "借着窗外防波堤尽头和远处港口的零星微光，侧躺在砖炕上什么也不干地发一会儿呆",
    "听着夜雨一阵紧一阵松地砸在铁皮船篷上，缩在暖和被窝里眨着眼数雨声发困",
    "夜里风大船身吱呀轻晃，把被角掖紧贴着炕壁躺着，听风从烟管口呜呜掠过去",
))
_CABIN_BOUND_WORDS = ("砖炕", "地铺", "吊床", "铁桶柴炉", "柴炉", "舷窗", "船篷", "船舱", "矮桌", "船屋", "桅杆")
_BANISH_POOL_RE = re.compile(r"(?:不许|不准)(?:再)?(?:回|进|靠近|露面)|(?:已被|被)(?:赶出|驱逐)")
_OBSOLETE_LINKS = frozenset((
    "ship_day", "charcoal", "charcoal_stove", "kerosene", "winter_gear",
    "firewood", "use_charcoal", "rainwater", "restock", "barter_item",
    "ash", "preserve_jam", "preserve_pickle", "fish_dry", "fish_stove",
))

# 家务与单件旧物组：船屋一家人共享冷却（一人昨天刚洗过衣裳或晒过铺盖，另一人今天不再紧接着重做）
SHARED_GROUPS = frozenset((
    "洗衣裳", "晒铺盖", "存雨水", "修东西", "摆弄旧零碎",
    "伺候油灯", "船屋防风", "烘潮气", "盘家当", "收拾打捞船", "打捞所",
    "清屋倒垃圾", "全屋大扫除",
    "听夜播", "打捞所·夜单", "大鱼蹭船", "画画比试", "旧海图", "旧报纸",
    "怪声", "夜潮海萤", "手影戏", "夜聊馋嘴", "被窝夜话", "篷顶来客",
    "夜船汽笛", "镇上亮灯", "大风漂物", "解旧谜题", "学播音腔", "设计招牌", "练字",
    "严寒烘薯", "围炉夜话",
))

_BUILTIN_META: dict[str, dict] = {}
for _pool_kind, _rows in _DEFAULT_POOLS_RAW.items():
    for _row in _rows:
        _BUILTIN_META[_row["text"]] = {
            "group": _row.get("group") or "",
            "bucket": _row.get("bucket") or "",
            "when": _row.get("when") or "",
            "where": _row.get("where") or "",
            "wx": _row.get("wx") or "",
            "link": _row.get("link") or "",
            "work": False,
            "outdoor": bool(_row.get("outdoor")),
            "short": bool(_row.get("short")) and not bool(_row.get("big")),
            "big": bool(_row.get("big")),
            "low_tide": bool(_row.get("low_tide")),
            "min_temp": _row.get("min_temp"),
            "min_water": _row.get("min_water"),
            "late_night": bool(_row.get("late_night")) or (_row["text"] in _LATE_NIGHT_TEXTS),
            "mood_states": list(_row.get("mood_states") or ()),
        }


def _default_meta(text: str) -> dict:
    info = _BUILTIN_META.get(str(text))
    if info:
        out = dict(info)
        out["mood_states"] = list(info.get("mood_states") or ())
        return out
    return {
        "group": "",
        "bucket": "",
        "when": "",
        "where": "",
        "wx": "",
        "link": "",
        "work": False,
        "outdoor": False,
        "short": False,
        "big": False,
        "low_tide": False,
        "min_temp": None,
        "min_water": None,
        "mood_states": [],
    }


def default_pools() -> dict:
    return {
        kind: [
            {
                "text": row["text"],
                "w": dict(row["w"]) if isinstance(row["w"], dict) else float(row["w"]),
                "group": row.get("group") or "",
                "bucket": row.get("bucket") or "",
                "when": row.get("when") or "",
                "where": row.get("where") or "",
                "wx": row.get("wx") or "",
                "link": row.get("link") or "",
                "work": False,
                "outdoor": bool(row.get("outdoor")),
                "short": bool(row.get("short")) and not bool(row.get("big")),
                "big": bool(row.get("big")),
                "low_tide": bool(row.get("low_tide")),
                "min_temp": row.get("min_temp"),
                "min_water": row.get("min_water"),
                "mood_states": list(row.get("mood_states") or ()),
            }
            for row in _DEFAULT_POOLS_RAW[kind]
        ]
        for kind in POOL_KINDS
    }


def _weight(value) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("权重要填数字")
    if not 0 <= number <= POOL_WEIGHT_MAX:
        raise ValueError("权重要在 0 到 %g 之间" % POOL_WEIGHT_MAX)
    return round(number, 2)


def _clean_min_temp(value, *, label: str = "最低气温", lo: float = -30.0, hi: float = 45.0):
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("%s要填数字" % label)
    if not lo <= number <= hi:
        raise ValueError("%s要在 %g 到 %g 之间" % (label, lo, hi))
    return round(number, 1)


def clean_pool_item(kind: str, item: dict) -> dict:
    """校验网页或磁盘提交的一条；未传新结构化字段时按默认元数据回填。"""
    if kind not in POOL_KINDS:
        raise ValueError("没有这个池子：%s" % kind)
    if not isinstance(item, dict):
        raise ValueError("格式不对")
    text = re.sub(r"\s+", " ", str(item.get("text") or "")).strip()
    if not text:
        raise ValueError("内容不能空")
    if len(text) > POOL_TEXT_MAX:
        raise ValueError("内容太长（最多 %d 字）" % POOL_TEXT_MAX)
    group = re.sub(r"\s+", "", str(item.get("group") or ""))
    if len(group) > POOL_GROUP_MAX:
        raise ValueError("组名太长（最多 %d 字）" % POOL_GROUP_MAX)
    raw = item.get("w")
    if kind == "together":
        weight = _weight(raw.get("") if isinstance(raw, dict) else raw)
    else:
        raw = raw if isinstance(raw, dict) else {}
        weight = {name: _weight(raw.get(name, 0)) for name in TWIST_PEOPLE}
        if not any(weight.values()):
            raise ValueError("至少给一个人一个大于 0 的权重")
    if kind == "together" and weight <= 0:
        raise ValueError("权重要大于 0")
    when = re.sub(r"\s+", " ", str(item.get("when") or "")).strip()
    if len(when) > POOL_WHEN_MAX:
        raise ValueError("「什么时候」太长（最多 %d 字）" % POOL_WHEN_MAX)
    where = re.sub(r"\s+", "", str(item.get("where") or ""))
    if len(where) > POOL_WHERE_MAX:
        raise ValueError("「在哪」太长（最多 %d 字）" % POOL_WHERE_MAX)
    defaults = _default_meta(text)
    bucket_val = item.get("bucket") if "bucket" in item and item.get("bucket") is not None else defaults["bucket"]
    bucket = re.sub(r"\s+", "", str(bucket_val or ""))
    if len(bucket) > POOL_BUCKET_MAX:
        raise ValueError("大类桶名太长（最多 %d 字）" % POOL_BUCKET_MAX)
    wx = str(item.get("wx") if "wx" in item and item.get("wx") is not None else defaults["wx"]).strip()
    if wx not in WX_LABELS:
        raise ValueError("天气条件不支持：%s" % wx)
    raw_link = str(item.get("link") if "link" in item and item.get("link") is not None else defaults["link"]).strip()
    link = "" if raw_link in _OBSOLETE_LINKS else raw_link
    if link not in LINK_LABELS:
        raise ValueError("联动条件不支持：%s" % link)
    work = bool(item["work"]) if "work" in item and item.get("work") is not None else bool(defaults["work"])
    outdoor = bool(item["outdoor"]) if "outdoor" in item and item.get("outdoor") is not None else bool(defaults["outdoor"])
    big = bool(item["big"]) if "big" in item and item.get("big") is not None else bool(defaults["big"])
    short = (bool(item["short"]) if "short" in item and item.get("short") is not None else bool(defaults["short"])) and not big
    low_tide = bool(item["low_tide"]) if "low_tide" in item and item.get("low_tide") is not None else bool(defaults.get("low_tide"))
    min_temp = _clean_min_temp(item["min_temp"] if "min_temp" in item else defaults["min_temp"])
    min_water = _clean_min_temp(
        item["min_water"] if "min_water" in item else defaults["min_water"],
        label="最低水温", lo=-5.0, hi=40.0,
    )
    late_night = bool(item["late_night"]) if "late_night" in item and item.get("late_night") is not None else (
        bool(defaults.get("late_night")) or (text in _LATE_NIGHT_TEXTS)
    )
    if "mood_states" in item and item.get("mood_states") is not None:
        mood_states = _clean_mood_states(item.get("mood_states"))
    elif "mood_state" in item and item.get("mood_state") is not None:
        mood_states = _clean_mood_states(item.get("mood_state"))
    else:
        mood_states = _clean_mood_states(defaults.get("mood_states"))
    return {
        "text": text,
        "w": weight,
        "group": group,
        "bucket": bucket,
        "when": when,
        "where": where,
        "wx": wx,
        "link": link,
        "work": work,
        "outdoor": outdoor,
        "short": short,
        "big": big,
        "low_tide": low_tide,
        "min_temp": min_temp,
        "min_water": min_water,
        "late_night": late_night,
        "mood_states": mood_states,
    }


_FORCE_ZERO_CONGYU_TEXTS = frozenset({
    "在船坞外头看老船匠补船底、敲木钉，顺便打听打捞船修补的门道",
    "去码头布告板接了一张镇民家屋后倒树或风断枝清理短工，帮着锯断劈开后分走几十公斤硬木劈柴",
    "去坡上菜地帮菜农清理老果木修剪下来的硬枝和旧木架，顺手扛回十几公斤硬木柴码在仓棚",
    "去船坞帮老船匠打下手修旧木件，顺手学了一手修船木工窍门还换回十几公斤干硬木边料",
    "去坡上柴料场挑二三十公斤便宜半湿硬木柴或带湿原段，拉回仓棚劈开码在通风干燥架上晾着",
    "退潮后去漂流物小湾高潮线以上拾雨水冲刷晒透的干陆枝，或挑根结实浮木带去船坞换干硬木柴",
    "趁好天去坡上柴料场、船坞或林边拉回百来公斤大圆木和粗硬木，花大半天锯劈并码满棚下大柴垛",
    "去煮盐棚扎扎实实帮大半天大工挑海水添柴，一口气换回一大罐闷炭和工钱扛回船屋",
    "花大半天把仓棚攒的废铜废铁全拆解捆好过秤卖钱，顺路把家里米面油盐和耐放菜一次买齐",
    "去船坞或码头接大半天重头短工，帮老船匠修大木船或帮渔民集中补网卸货，挣笔大工钱或换批硬木料",
    "外头下着细密小雨，打着伞去码头布告板和杂货铺顺路逛了一圈，顺便打听新鲜菜价",
    "冒着中雨跑到码头棚子底下找躲雨渔民闲聊，顺便打听雨停后哪片水域好摸货",
})


def normalize_pools(data, *, merge_new_defaults: bool = False) -> dict:
    """读进来的池子：哪个池子缺了或坏了就用默认的那份；单条坏了就跳过。merge_new_defaults=True 时仅补入尚未见过的 _NEW_DEFAULT_TEXTS 白名单新条并同步灵体丛雨禁用外人条目置零。"""
    out = default_pools()
    if not isinstance(data, dict):
        return out
    seen_defaults: set[str] = set()
    for meta_key in ("_seen_defaults", "_dismissed_defaults"):
        raw_meta = data.get(meta_key)
        if isinstance(raw_meta, (list, tuple, set)):
            seen_defaults.update(str(x) for x in raw_meta if x)
    congyu_zero_done: set[str] = set()
    raw_cz = data.get("_congyu_zero_done")
    if isinstance(raw_cz, (list, tuple, set)):
        congyu_zero_done.update(str(x) for x in raw_cz if x)
    defaults_by_kind = {kind: list(out[kind]) for kind in POOL_KINDS}
    all_texts: set[str] = set()
    custom_kinds: set[str] = set()
    for kind in POOL_KINDS:
        rows = data.get(kind)
        if not isinstance(rows, list):
            for d_item in out[kind]:
                all_texts.add(d_item["text"])
            continue
        custom_kinds.add(kind)
        clean, seen = [], set()
        for row in rows:
            try:
                item = clean_pool_item(kind, row)
            except ValueError:
                continue
            # 仅在首次迁移（未记录进 _congyu_zero_done）时把旧配置中 12 条外人条目丛雨默认清零；
            # 一旦用户在网页手动修改并保存过，则完全尊重用户修改不再强行清零
            if (
                merge_new_defaults
                and item["text"] in _FORCE_ZERO_CONGYU_TEXTS
                and item["text"] not in congyu_zero_done
                and isinstance(item.get("w"), dict)
            ):
                if float(item["w"].get("丛雨") or 0) > 0:
                    item["w"] = dict(item["w"], 丛雨=0.0)
            if item["text"] not in seen:
                seen.add(item["text"])
                all_texts.add(item["text"])
                clean.append(item)
        out[kind] = clean
    if merge_new_defaults:
        for kind in POOL_KINDS:
            if kind not in custom_kinds:
                continue
            clean = out[kind]
            seen = {item["text"] for item in clean}
            for d_item in defaults_by_kind[kind]:
                t = d_item["text"]
                if t in _NEW_DEFAULT_TEXTS and t not in seen_defaults and t not in seen and t not in all_texts:
                    seen.add(t)
                    all_texts.add(t)
                    clean.append(d_item)
    return out


def when_map(pools: dict) -> dict:
    """池子里写了「什么时候」的那几条：{原文: 什么时候}。"""
    return {item["text"]: item["when"] for kind in POOL_KINDS for item in pools.get(kind) or [] if item.get("when")}


def with_when(text: str, when: dict) -> str:
    """插曲给补写看的样子：带上什么时候做（没写就原样）。"""
    return "%s（%s）" % (text, when[text]) if when.get(text) else text


def group_map(pools: dict) -> dict:
    """池子里每条的组：{原文: 组名（没有就空）}。"""
    return {item["text"]: item.get("group") or "" for kind in POOL_KINDS for item in pools.get(kind) or []}


def bucket_map(pools: dict) -> dict:
    """池子里每条的大类桶：{原文: 桶名（没有就空）}。"""
    return {item["text"]: item.get("bucket") or "" for kind in POOL_KINDS for item in pools.get(kind) or []}


def short_set(pools: dict | None = None) -> set[str]:
    """池子里标为短事（5~15分钟、1~2步写完）的条目集合。"""
    src = pools if pools is not None else default_pools()
    return {item["text"] for kind in POOL_KINDS for item in (src.get(kind) or []) if item.get("short") and not item.get("big")}


def big_set(pools: dict | None = None) -> set[str]:
    """池子里标为大活（可干半天~一整天、允许跨多段接着干透）的条目集合。"""
    src = pools if pools is not None else default_pools()
    return {item["text"] for kind in POOL_KINDS for item in (src.get(kind) or []) if item.get("big")}


def _base_weight(item: dict, name: str) -> float:
    w = item.get("w")
    if isinstance(w, dict):
        return float((w.get(name) if name in TWIST_PEOPLE else max(list(w.values()) or [0])) or 0)
    return float(w or 0)


def _is_work(item: dict) -> bool:
    return bool(item.get("work"))


def _hours_with_dt(start: datetime.datetime, end: datetime.datetime, weather_of, home: str) -> list[tuple[datetime.datetime, dict]]:
    from . import weather as weather_mod

    flat_a = start.replace(tzinfo=None)
    flat_b = max(end.replace(tzinfo=None), flat_a + datetime.timedelta(hours=1))
    cur = flat_a.replace(minute=0, second=0, microsecond=0)
    out: list[tuple[datetime.datetime, dict]] = []
    cache: dict[str, tuple] = {}
    while cur < flat_b or not out:
        day_str = cur.date().isoformat()
        if day_str not in cache:
            wtxt = weather_of(cur.date()) if callable(weather_of) else str(weather_of or "多云")
            cache[day_str] = weather_mod.day_hours(day_str, wtxt, home)
        out.append((cur, cache[day_str][cur.hour]))
        cur += datetime.timedelta(hours=1)
    return out


def _hours_slice(start: datetime.datetime, end: datetime.datetime, weather_of, home: str) -> list[dict]:
    return [h for _dt, h in _hours_with_dt(start, end, weather_of, home)]


def build_live_context(
    *,
    start: datetime.datetime,
    end: datetime.datetime | None = None,
    home: str = "",
    weather_of=None,
    tone: str = "",
    world=None,
    store=None,
    shelf=None,
    money=None,
    companion=None,
    labels: dict | None = None,
) -> dict:
    """采集当下补写窗口 [start, end] 的真实天气、海水温度、库存、账面、补给船与洗衣状态，供即时抽签联动。"""
    flat_start = start.replace(tzinfo=None)
    flat_end = (end.replace(tzinfo=None) if end is not None else flat_start + datetime.timedelta(hours=3))
    if flat_end <= flat_start:
        flat_end = flat_start + datetime.timedelta(hours=2)

    sea_t = None
    try:
        from . import weather as weather_mod
        sea_t = weather_mod.sea_temp(flat_start, str(home or "").strip())
    except Exception:
        sea_t = None

    has_tide = False
    has_low_tide = False
    is_spring_tide = False
    try:
        from . import tide as tide_mod
        t_info = tide_mod.tide_info(flat_start, str(home or "").strip())
        if t_info is not None:
            has_tide = True
            has_low_tide = tide_mod.has_low_tide_in_window(flat_start, flat_end, str(home or "").strip())
            is_spring_tide = bool(t_info.get("is_spring"))
    except Exception:
        pass

    ctx: dict = {
        "start": flat_start,
        "end": flat_end,
        "home": str(home or "").strip(),
        "tone": str(tone or "").strip(),
        "is_daytime": 6 <= flat_start.hour < 18,
        "sea_temp": sea_t,
        "has_tide": has_tide,
        "has_low_tide": has_low_tide,
        "is_spring_tide": is_spring_tide,
        "has_weather": False,
        "has_inventory": False,
        "has_supply": False,
    }

    if weather_of is not None:
        try:
            full_start = flat_start - datetime.timedelta(hours=24)
            full_end = flat_end + datetime.timedelta(hours=2)
            all_pairs = _hours_with_dt(full_start, full_end, weather_of, ctx["home"])
            win_pairs = [(dt, h) for dt, h in all_pairs if dt + datetime.timedelta(hours=1) > flat_start and dt < flat_end]
            if not win_pairs:
                win_pairs = _hours_with_dt(flat_start, flat_end, weather_of, ctx["home"])
            win_hours = [h for _dt, h in win_pairs]
            ahead_hours = [h for dt, h in all_pairs if dt + datetime.timedelta(hours=1) > flat_start and dt < full_end] or win_hours
            past_hours = [h for dt, h in all_pairs if dt >= full_start and dt < flat_start.replace(minute=0, second=0, microsecond=0)]
            recent_4h_cut = flat_start - datetime.timedelta(hours=4)
            recent_4h = [h for dt, h in all_pairs if dt >= recent_4h_cut.replace(minute=0, second=0, microsecond=0) and dt < flat_start.replace(minute=0, second=0, microsecond=0)]

            # 逐小时构建精确单小时上下文，用于跨变天窗口时区分每个钟头的真实气象档位
            win_hour_ctxs: list[dict] = []
            for h_dt, h in win_pairs:
                span_a = max(flat_start, h_dt)
                span_b = min(flat_end, h_dt + datetime.timedelta(hours=1))
                if span_b <= span_a:
                    continue
                h_past_24 = [ph for pdt, ph in all_pairs if h_dt - datetime.timedelta(hours=24) <= pdt < h_dt]
                h_recent_4 = [ph for pdt, ph in all_pairs if h_dt - datetime.timedelta(hours=4) <= pdt < h_dt]
                h_ahead_2 = [ph for pdt, ph in all_pairs if h_dt <= pdt < h_dt + datetime.timedelta(hours=3)] or [h]
                h_rain = float(h.get("rain") or 0.0)
                h_snow = bool(h.get("snow"))
                h_snow_mm = h_rain if h_snow else 0.0
                h_snow_acc = sum(float(ph.get("rain") or 0.0) for ph in h_past_24 if ph.get("snow")) + h_snow_mm
                h_mid_rain_cnt = sum(1 for ph in h_past_24 if float(ph.get("rain") or 0.0) >= 2.5 and not ph.get("snow"))
                h_temp = float(h["temp"]) if h.get("temp") is not None else 18.0
                h_low_tide = False
                if has_tide:
                    try:
                        from . import tide as _tide_mod
                        h_low_tide = _tide_mod.has_low_tide_in_window(span_a, span_b, str(home or "").strip())
                    except Exception:
                        h_low_tide = False
                win_hour_ctxs.append({
                    "dt": span_a,
                    "end_dt": span_b,
                    "hour": h_dt.hour,
                    "has_weather": True,
                    "has_tide": has_tide,
                    "has_low_tide": h_low_tide,
                    "max_rain": h_rain,
                    "soon_rain": max(float(ph.get("rain") or 0.0) for ph in h_ahead_2),
                    "max_liquid_rain": 0.0 if h_snow else h_rain,
                    "soon_liquid_rain": max((float(ph.get("rain") or 0.0) for ph in h_ahead_2 if not ph.get("snow")), default=0.0),
                    "has_snow": h_snow,
                    "max_snow_mm": h_snow_mm,
                    "snow_accum": round(h_snow_acc, 2),
                    "max_wind": int(h.get("wind") or 0),
                    "max_fog": int(h.get("fog") or 0),
                    "recent_fog": max((int(ph.get("fog") or 0) for ph in h_recent_4), default=0),
                    "avg_cloud": float(h.get("cloud") or 0.0),
                    "min_temp": h_temp,
                    "max_temp": h_temp,
                    "is_morning": 5 <= h_dt.hour <= 10,
                    "is_daytime": 6 <= h_dt.hour <= 17,
                    "rained_recently": any(float(ph.get("rain") or 0.0) >= 0.5 for ph in h_past_24),
                    "storm_passed": (
                        any((float(ph.get("rain") or 0.0) >= 8.0 and not ph.get("snow")) or int(ph.get("wind") or 0) >= 7 for ph in h_past_24)
                        or h_mid_rain_cnt >= 3
                    ),
                })

            win_snow_mm = [float(h.get("rain") or 0.0) for h in win_hours if h.get("snow")]
            past_snow_mm = sum(float(h.get("rain") or 0.0) for h in past_hours if h.get("snow")) + sum(win_snow_mm)
            mid_rain_hours = sum(1 for h in past_hours if float(h.get("rain") or 0.0) >= 2.5 and not h.get("snow"))
            ctx.update({
                "has_weather": True,
                "win_hour_ctxs": win_hour_ctxs,
                "max_rain": max(float(h.get("rain") or 0.0) for h in win_hours),
                "soon_rain": max(float(h.get("rain") or 0.0) for h in ahead_hours),
                "max_liquid_rain": max((float(h.get("rain") or 0.0) for h in win_hours if not h.get("snow")), default=0.0),
                "soon_liquid_rain": max((float(h.get("rain") or 0.0) for h in ahead_hours if not h.get("snow")), default=0.0),
                "has_snow": any(bool(h.get("snow")) for h in win_hours),
                "max_snow_mm": max(win_snow_mm, default=0.0),
                "snow_accum": round(past_snow_mm, 2),
                "max_wind": max(int(h.get("wind") or 0) for h in win_hours),
                "max_fog": max(int(h.get("fog") or 0) for h in win_hours),
                "recent_fog": max((int(h.get("fog") or 0) for h in recent_4h), default=0),
                "avg_cloud": sum(float(h.get("cloud") or 0.0) for h in win_hours) / max(1, len(win_hours)),
                "min_temp": min(float(h["temp"]) if h.get("temp") is not None else 18.0 for h in win_hours),
                "max_temp": max(float(h["temp"]) if h.get("temp") is not None else 18.0 for h in win_hours),
                "is_morning": 5 <= flat_start.hour <= 10,
                "is_daytime": 6 <= flat_start.hour <= 17,
                "rained_recently": any(float(h.get("rain") or 0.0) >= 0.5 for h in past_hours),
                "storm_passed": (
                    any((float(h.get("rain") or 0.0) >= 8.0 and not h.get("snow")) or int(h.get("wind") or 0) >= 7 for h in past_hours)
                    or mid_rain_hours >= 3
                ),
            })
        except Exception:
            pass

    if ctx["home"] == "海边小镇" and weather_of is not None:
        try:
            from . import supply as supply_mod

            st = supply_mod.state(flat_start, weather_of, ctx["home"])
            picked = supply_mod.picked_up(flat_start, world, weather_of, ctx["home"]) if world is not None else None
            lamp_h = supply_mod.lamp_left(flat_start, world, weather_of, ctx["home"]) if world is not None else None
            ctx.update({
                "has_supply": True,
                "ship_recent": int(st.get("since", 99)) <= 1,
                "ship_unpicked": picked is False,
                "lamp_hours": lamp_h,
                "town_power": bool(st.get("power")),
                "power_hours": tuple(getattr(supply_mod, "POWER_HOURS", (18, 21))),
            })
        except Exception:
            pass

    if world is not None:
        try:
            banished_names: set[str] = set()
            lbl_map = labels if isinstance(labels, dict) else {}
            for c in (world.constraints(active_only=True, scene=ctx["home"]) or []):
                ct = str(c.get("text") or "")
                m = _BANISH_POOL_RE.search(ct)
                if not m:
                    continue
                prefix = ct[max(0, m.start() - 6):m.start()]
                if any(cond in prefix for cond in ("否则", "不然", "要不然", "否则就")):
                    continue
                c_who = str(c.get("who") or "").strip()
                if not c_who:
                    banished_names.update(str(v) for v in lbl_map.values() if v)
                else:
                    banished_names.add(c_who)
                    if lbl_map.get(c_who):
                        banished_names.add(str(lbl_map[c_who]))
            if banished_names:
                ctx["banished_bots"] = banished_names
        except Exception:
            pass

    if store is not None:
        try:
            from . import things as things_mod
            from . import weathering

            if shelf is None:
                shelf = store.here(store.view(flat_start), flat_start)
            local_vals = store._local_items(shelf.values(), flat_start)
            charcoal_g = 0.0
            wood_kg = 0.0
            hardwood_kg = 0.0
            kindling_kg = 0.0
            has_unsplit_wood = False
            oil_ml = 0.0
            salt_g = 0.0
            sugar_g = 0.0
            vinegar_ml = 0.0
            soy_ml = 0.0
            has_egg_or_root = False
            has_wet_laundry = False
            has_winter_coat = False
            has_thick_quilt = False
            scrap_stock = 0
            sealed_loot_count = 0
            spoiled_food_count = 0
            cabin_item_count = 0
            day_text_fn = weather_of if weather_of is not None else (lambda _d: "多云")
            home_at_fn = world.home_at if world is not None else (lambda _m: ctx["home"])
            fire_lit_fn = store._fire_lit_fn(flat_start) if hasattr(store, "_fire_lit_fn") else None

            for item in local_vals:
                if things_mod.is_ended(item) is not None:
                    continue
                if things_mod.cat_of(item) == things_mod.CAT_ITEM:
                    if things_mod.is_sealed(item):
                        sealed_loot_count += 1
                    if things_mod.is_scrap(item):
                        sc_info = things_mod.stock(item)
                        if sc_info is None or float(sc_info.get("left") or 0.0) > 0:
                            scrap_stock += 1
                    if not things_mod.is_charcoal(item) and not weathering.fuel_item(item):
                        _plc_now = str(((item.get("stages") or [{}])[-1]).get("place") or "")
                        if "身上" not in _plc_now:
                            cabin_item_count += 1
                if things_mod.is_charcoal(item):
                    info = things_mod.measure(item)
                    charcoal_g += float((info or {}).get("left") or 0.0)
                    continue
                if weathering.usable_stove_wood(item, flat_start, day_text_fn, home_at_fn, fire_lit_fn=fire_lit_fn):
                    st_info = things_mod.stock(item)
                    qty = float(st_info.get("left") or 0.0) if st_info is not None else 8.0
                    wood_kg += qty
                    if weathering.is_charcoal_wood(item, flat_start):
                        hardwood_kg += qty
                    else:
                        kindling_kg += qty
                    continue
                if things_mod.cat_of(item) == things_mod.CAT_ITEM and (
                    weathering.fuel_item(item) or str(item.get("kind") or "") in ("燃柴", "薪柴", "漂流木料")
                ):
                    if weathering.wood_fuel_meta(item, flat_start).get("tier") == "unsplit_log":
                        has_unsplit_wood = True
                if things_mod.cat_of(item) == things_mod.CAT_FOOD:
                    try:
                        if store.profile(item, flat_start, shelf)["fresh"]["level"] == "坏了":
                            spoiled_food_count += 1
                    except Exception:
                        pass
                    info = things_mod.measure(item)
                    left_val = float((info or {}).get("left") or 0.0)
                    if store._is_edible_oil(item):
                        oil_ml += left_val
                    elif store._is_salt_staple(item):
                        salt_g += left_val
                    elif store._is_sugar_staple(item):
                        sugar_g += left_val
                    elif store._is_vinegar_staple(item):
                        vinegar_ml += left_val
                    elif store._is_soy_staple(item):
                        soy_ml += left_val
                    nm = str(item.get("name") or "")
                    kd = str(item.get("kind") or "")
                    if kd == "禽蛋类" or any(w in nm for w in ("鸡蛋", "鸭蛋", "姜", "生姜", "番薯", "地瓜", "萝卜")):
                        has_egg_or_root = True
                else:
                    nm = str(item.get("name") or "")
                    kd = str(item.get("kind") or "")
                    if kd in ("棉袄", "棉衣", "大衣", "厚衣", "冬衣", "夹克", "毛衣", "棉袍") or any(
                        w in nm for w in ("棉袄", "棉衣", "大衣", "厚衣", "冬衣", "厚外套", "绒衣", "毛衣")
                    ):
                        has_winter_coat = True
                    if kd in ("棉被", "厚被") or any(w in nm for w in ("棉被", "厚被", "厚棉被")):
                        has_thick_quilt = True
                    last_st = (item.get("stages") or [{}])[-1]
                    st_txt = str(last_st.get("state") or "") + str(item.get("_weather") or "")
                    if ("衣" in nm or "衣" in kd) and any(w in st_txt for w in ("湿", "潮", "晾", "未干")):
                        has_wet_laundry = True

            if not has_wet_laundry and world is not None:
                from .world import parse_time as _parse_time, real_stop as _real_stop

                cutoff = flat_start - datetime.timedelta(hours=36)
                for back in (0, 1, 2):
                    d_str = (flat_start.date() - datetime.timedelta(days=back)).isoformat()
                    for e in world.entries(d_str):
                        if _real_stop(e):
                            continue
                        en_t = _parse_time(e.get("end")) or _parse_time(e.get("start"))
                        if en_t is None or not cutoff <= en_t <= flat_start:
                            continue
                        orig_t = str((e.get("origin") or {}).get("text") or "")
                        if cool_key(orig_t) == "洗衣裳":
                            has_wet_laundry = True
                            break

            items_map = {str(x.get("id")): x for x in local_vals if x.get("id")}
            has_ash = store._has_ash_or_sand(items_map, flat_start, need_sand=False)
            ctx.update({
                "has_inventory": True,
                "charcoal_g": charcoal_g,
                "wood_kg": round(wood_kg, 2),
                "hardwood_kg": round(hardwood_kg, 2),
                "kindling_kg": round(kindling_kg, 2),
                "has_unsplit_wood": has_unsplit_wood,
                "oil_ml": oil_ml,
                "salt_g": salt_g,
                "sugar_g": sugar_g,
                "vinegar_ml": vinegar_ml,
                "soy_ml": soy_ml,
                "low_oil": oil_ml <= 40.0,
                "low_salt": salt_g <= 30.0,
                "low_vinegar": vinegar_ml <= 50.0,
                "has_stove_ash": has_ash,
                "has_egg_or_root": has_egg_or_root,
                "has_wet_laundry": has_wet_laundry,
                "has_winter_coat": has_winter_coat,
                "has_thick_quilt": has_thick_quilt,
                "has_winter_gear": has_winter_coat and has_thick_quilt,
                "scrap_stock": scrap_stock,
                "sealed_loot_count": sealed_loot_count,
                "spoiled_food_count": spoiled_food_count,
                "cabin_item_count": cabin_item_count,
            })
        except Exception:
            pass

    # 主人清醒状态 & 船长出海深潜打算（纯结构化，供 together 池门禁）
    master_sleeping = False
    has_captain_intent = False
    if world is not None:
        try:
            from .world import is_sleep as _is_sleep
            m_cur = world.current("master", flat_start)
            if m_cur is not None and _is_sleep(m_cur):
                master_sleeping = True
        except Exception:
            pass
    if companion is not None:
        try:
            if companion.safe("resting", flat_start, default=False):
                master_sleeping = True
        except Exception:
            pass
    # 仅认 topic ∈ {salvage_order, dive_outing}、已由主人拍板(resolved)且对应 intent 仍有效
    if world is not None and companion is not None:
        try:
            active_ids = {str(p.get("id") or "") for p in (world.intentions() or []) if p.get("id")}
            for dec in (companion._data().get("decisions") or []):
                if (
                    dec.get("status") == "resolved"
                    and dec.get("topic") in ("salvage_order", "dive_outing")
                    and dec.get("intent")
                    and str(dec["intent"]) in active_ids
                ):
                    has_captain_intent = True
                    break
        except Exception:
            pass
    ctx["master_awake"] = not master_sleeping
    ctx["has_captain_intent"] = has_captain_intent

    # 钱匣余额（tin_box_yuan，缺失保持 None 绝不静默兜底 0.0）与距上次打捞/卖废铜天数（近 7 天，纯结构化）
    if money is None and world is not None and getattr(world, "root", None) is not None:
        try:
            money_path = Path(world.root) / "money.json"
            if money_path.exists():
                from .money import MoneyBook
                money = MoneyBook(money_path)
        except Exception:
            money = None
    snap = None
    if money is not None:
        try:
            snap = money.snapshot(flat_start, world)
            tin_acc = (snap.get("accounts") or {}).get("tin_box") or {}
            bal = tin_acc.get("balance")
            if bal is not None:
                ctx["tin_box_yuan"] = float(bal)
        except Exception:
            snap = None

    latest_salvage: datetime.datetime | None = None
    if world is not None:
        try:
            from .world import parse_time as _parse_time, real_stop as _real_stop
            for back in range(0, 8):
                d_str = (flat_start.date() - datetime.timedelta(days=back)).isoformat()
                for e in world.entries(d_str):
                    if _real_stop(e):
                        continue
                    en_t = _parse_time(e.get("end")) or _parse_time(e.get("start"))
                    if en_t is None or en_t > flat_start:
                        continue
                    orig = e.get("origin")
                    if isinstance(orig, dict) and orig.get("kind") != "foiled":
                        o_grp = str(orig.get("group") or "") or cool_key(str(orig.get("text") or ""))
                        if o_grp in _SALVAGE_GROUPS:
                            if latest_salvage is None or en_t > latest_salvage:
                                latest_salvage = en_t
                    for op in (e.get("money") or []):
                        if isinstance(op, dict) and str(op.get("kind") or "").lower() == "earn" and str(op.get("reason") or "").lower() in ("salvage", "sell"):
                            op_t = _parse_time(op.get("at")) or en_t
                            if op_t <= flat_start and (latest_salvage is None or op_t > latest_salvage):
                                latest_salvage = op_t
        except Exception:
            pass
    if isinstance(snap, dict):
        try:
            from .world import parse_time as _parse_time
            for rec in snap.get("records") or []:
                if not isinstance(rec, dict) or rec.get("kind") != "earn":
                    continue
                if str(rec.get("reason") or "").lower() not in ("salvage", "sell"):
                    continue
                r_t = _parse_time(rec.get("at"))
                if r_t is not None and r_t <= flat_start and (latest_salvage is None or r_t > latest_salvage):
                    latest_salvage = r_t
        except Exception:
            pass
    if latest_salvage is not None:
        ctx["days_since_salvage"] = max(0, (flat_start.date() - latest_salvage.date()).days)
    elif world is not None or money is not None:
        ctx["days_since_salvage"] = 99
    else:
        ctx["days_since_salvage"] = None

    # 主人情绪状态视图：按中文角色名与 bot id 双键索引，供 _eval_gates 与双人 together 池精准查表
    mood_by_bot: dict[str, dict] = {}
    mood_views: dict[str, dict] = {}
    if companion is not None:
        try:
            bot_labels: dict[str, str] = {}
            if isinstance(labels, dict):
                for b_id, b_name in labels.items():
                    bid = str(b_id or "").strip()
                    if bid:
                        bot_labels[bid] = str(b_name or "").strip()
            known_bots: list[str] = list(bot_labels.keys())
            raw_mm = companion.safe("get_master_mood", flat_start, default=None)
            if isinstance(raw_mm, dict) and isinstance(raw_mm.get("per_bot"), dict):
                for b_id in raw_mm["per_bot"].keys():
                    bid = str(b_id or "").strip()
                    if bid and bid not in known_bots:
                        known_bots.append(bid)
            raw_log = getattr(companion, "raw_log", None)
            if raw_log is not None:
                if hasattr(raw_log, "enabled_bots"):
                    for b_id in (raw_log.enabled_bots() or ()):
                        bid = str(b_id or "").strip()
                        if bid and bid not in known_bots:
                            known_bots.append(bid)
                if hasattr(raw_log, "target_sessions"):
                    from .models import bot_of_umo as _bot_of_umo
                    for umo in (raw_log.target_sessions() or ()):
                        bid = _bot_of_umo(str(umo or "").strip())
                        if bid and bid not in known_bots:
                            known_bots.append(bid)
            if world is not None and hasattr(world, "known_bots"):
                for b_id in (world.known_bots() or ()):
                    bid = str(b_id or "").strip()
                    if bid and bid not in known_bots:
                        known_bots.append(bid)
            label_fn = getattr(companion, "label", None)
            for bid in known_bots:
                if not bot_labels.get(bid):
                    lbl = ""
                    if callable(label_fn):
                        try:
                            lbl = str(label_fn(bid) or "").strip()
                        except Exception:
                            lbl = ""
                    bot_labels[bid] = lbl or bid
            for bid in known_bots:
                mv = companion.safe("mood_view_for", bid, flat_start, bots=known_bots, default=None)
                if not isinstance(mv, dict):
                    continue
                b_name = bot_labels.get(bid) or bid
                mood_views[bid] = mv
                mood_views[b_name] = mv
                mood_by_bot[b_name] = mv
        except Exception:
            pass
    ctx["master_mood_by_bot"] = mood_by_bot
    ctx["master_mood_views"] = mood_views

    return ctx


_WX_SHORT_TAG = {
    "sunny": "晴朗少云",
    "dry": "无中大雨",
    "calm": "风平无雾",
    "dive": "适合下水",
    "sub": "适合出潜",
    "rain": "小雨",
    "mid_rain": "中雨",
    "heavy_rain": "大雨/暴雨",
    "pre_storm": "暴雨将至前",
    "light_snow": "零星小雪",
    "sleet": "雨夹雪",
    "snow": "下雪",
    "heavy_snow": "大雪/厚雪",
    "light_fog": "薄雾",
    "heavy_fog": "浓雾",
    "fog_clear": "雾散转清",
    "fog": "起雾",
    "wind": "5~6级风",
    "strong_wind": "6~7级大风",
    "gale": "狂风",
    "cold": "天寒",
    "freeze": "冰点严寒",
    "winter_sun": "冬日暖阳",
    "hot": "炎热",
    "hot_sun": "烈日",
    "hot_muggy": "雷雨前闷热",
    "after_storm": "风雨刚过放晴",
}


def _item_has_wx_constraint(item: dict, grp: str = "") -> bool:
    if not isinstance(item, dict):
        return False
    text = str(item.get("text") or "")
    grp = grp or str(item.get("group") or "") or _DEFAULT_GROUP.get(text, "")
    return bool(item.get("wx") or item.get("outdoor") or item.get("min_temp") is not None or grp == "洗衣裳")


def _eval_wx_only(item: dict, grp: str, wx_ctx: dict) -> tuple[list[tuple[str, str, str]], float, list[str]]:
    """纯气象门禁判定（单小时或整窗汇总共用，单一事实来源）。"""
    wx = str(item.get("wx") or "")
    outdoor = bool(item.get("outdoor"))
    min_temp_req = item.get("min_temp")
    gates: list[tuple[str, str, str]] = []
    notes: list[str] = []
    mult = 1.0

    max_rain = float(wx_ctx.get("max_rain") or 0.0)
    soon_rain = float(wx_ctx.get("soon_rain") or 0.0)
    max_liquid_rain = float(wx_ctx["max_liquid_rain"]) if wx_ctx.get("max_liquid_rain") is not None else (0.0 if wx_ctx.get("has_snow") else max_rain)
    soon_liquid_rain = float(wx_ctx["soon_liquid_rain"]) if wx_ctx.get("soon_liquid_rain") is not None else (0.0 if wx_ctx.get("has_snow") else soon_rain)
    has_snow = bool(wx_ctx.get("has_snow"))
    max_snow_mm = float(wx_ctx.get("max_snow_mm") if wx_ctx.get("max_snow_mm") is not None else (max_rain if has_snow else 0.0))
    snow_accum = float(wx_ctx.get("snow_accum") if wx_ctx.get("snow_accum") is not None else max_snow_mm)
    max_wind = int(wx_ctx.get("max_wind") or 0)
    max_fog = int(wx_ctx.get("max_fog") or 0)
    recent_fog = int(wx_ctx.get("recent_fog") or 0)
    avg_cloud = float(wx_ctx.get("avg_cloud") or 1.0)
    min_temp = float(wx_ctx["min_temp"]) if wx_ctx.get("min_temp") is not None else 18.0
    max_temp = float(wx_ctx["max_temp"]) if wx_ctx.get("max_temp") is not None else min_temp
    is_morning = bool(wx_ctx.get("is_morning", True))
    is_daytime = bool(wx_ctx.get("is_daytime", True))

    if min_temp_req is not None and min_temp < float(min_temp_req):
        gates.append(("temp_cold", "hard", "天寒水冷不宜下水或露甲板吹冷风"))
    if grp == "洗衣裳" and min_temp < 3.0:
        gates.append(("temp_freeze_laundry", "hard", "天寒近冰点，甲板晾衣会冻硬"))

    if wx == "sunny":
        if soon_rain >= 0.05:
            gates.append(("wx_sunny_rain", "discover", "正在下雨或将下雨"))
        elif avg_cloud > 1.05:
            gates.append(("wx_sunny_cloud", "discover", "天阴无日头/月色"))
        elif max_wind > 5:
            gates.append(("wx_sunny_wind", "discover", "风浪偏大"))
    elif wx == "dry":
        if soon_liquid_rain >= 2.5:
            gates.append(("wx_dry_rain", "discover", "正在下中大雨或将下大雨"))
    elif wx == "calm":
        if max_rain >= 1.0 or max_wind > 4 or max_fog > 1:
            gates.append(("wx_calm_bad", "discover", "风浪或海雾不适下水"))
    elif wx == "dive":
        if max_wind > 4 or max_fog >= 2:
            gates.append(("wx_dive_bad", "discover", "风浪或海雾不适下水"))
        elif grp == "水下溜达" and wx_ctx.get("rained_recently"):
            gates.append(("wx_dive_murky", "discover", "刚下过雨海水发浑，水下看不清"))
    elif wx == "sub":
        if max_wind > 5:
            gates.append(("wx_sub_bad", "discover", "风浪过大，小潜艇不便出港"))
    elif wx == "rain":
        if not (1.0 <= max_liquid_rain < 8.0):
            gates.append(("wx_need_rain", "hard", "此刻未下小雨/中雨"))
        else:
            mult *= 1.3
            notes.append("正逢小雨 ×1.3")
    elif wx == "mid_rain":
        if not (2.5 <= max_liquid_rain < 8.0):
            gates.append(("wx_need_mid_rain", "hard", "此刻未下中雨"))
        else:
            mult *= 1.5
            notes.append("正逢中雨 ×1.5")
    elif wx == "heavy_rain":
        if max_liquid_rain < 8.0:
            gates.append(("wx_need_heavy_rain", "hard", "此刻未下大雨/暴雨"))
        else:
            mult *= 1.8
            notes.append("暴雨抢险 ×1.8")
    elif wx == "pre_storm":
        if not (soon_liquid_rain >= 8.0 and max_liquid_rain < 2.5):
            gates.append(("wx_need_pre_storm", "hard", "此刻并非暴雨将至前"))
        else:
            mult *= 1.8
            notes.append("暴雨前抢收 ×1.8")
    elif wx == "light_snow":
        if not (has_snow and 0.1 <= max_snow_mm < 1.2 and snow_accum < 3.0):
            gates.append(("wx_need_light_snow", "hard", "此刻并非零星小雪"))
        else:
            mult *= 1.3
            notes.append("正飘小雪 ×1.3")
    elif wx == "sleet":
        if not (has_snow and min_temp >= -0.5):
            gates.append(("wx_need_sleet", "hard", "此刻并非近冰点雨夹雪"))
        else:
            mult *= 1.5
            notes.append("雨夹雪湿滑 ×1.5")
    elif wx == "snow":
        if not (has_snow and (max_snow_mm >= 0.8 or snow_accum >= 2.5)):
            gates.append(("wx_need_snow", "hard", "此刻雪量不足以成薄雪"))
        else:
            mult *= 1.5
            notes.append("正逢下雪 ×1.5")
    elif wx == "heavy_snow":
        if not (has_snow and (max_snow_mm >= 2.0 or snow_accum >= 5.0)):
            gates.append(("wx_need_heavy_snow", "hard", "此刻未下大雪或积雪未厚"))
        else:
            mult *= 1.8
            notes.append("大雪积厚 ×1.8")
    elif wx == "light_fog":
        if max_fog != 1:
            gates.append(("wx_need_light_fog", "hard", "此刻并非薄雾"))
        else:
            mult *= 1.3
            notes.append("正逢薄雾 ×1.3")
    elif wx == "heavy_fog":
        if max_fog < 2:
            gates.append(("wx_need_heavy_fog", "hard", "此刻未起浓雾/大雾"))
        else:
            mult *= 1.5
            notes.append("正逢浓雾 ×1.5")
    elif wx == "fog_clear":
        if not (recent_fog >= 1 and max_fog <= 1 and max_rain < 0.2 and is_daytime):
            gates.append(("wx_need_fog_clear", "hard", "此刻并非白天散雾转清窗"))
        else:
            mult *= 1.5
            notes.append("雾散转清 ×1.5")
    elif wx == "fog":
        if max_fog < 1:
            gates.append(("wx_need_fog", "hard", "此刻没起雾"))
        else:
            mult *= 1.3
            notes.append("正逢起雾 ×1.3")
    elif wx == "wind":
        if not (5 <= max_wind <= 6):
            gates.append(("wx_need_wind", "hard", "此刻并非5~6级有风浪"))
        else:
            mult *= 1.2
            notes.append("正起风浪 ×1.2")
    elif wx == "strong_wind":
        if not (6 <= max_wind <= 7):
            gates.append(("wx_need_strong_wind", "hard", "此刻并非6~7级大风大浪"))
        else:
            mult *= 1.4
            notes.append("大风大浪 ×1.4")
    elif wx == "gale":
        if max_wind < 8:
            gates.append(("wx_need_gale", "hard", "此刻未起狂风/台风"))
        else:
            mult *= 1.8
            notes.append("狂风戒备 ×1.8")
    elif wx == "cold":
        if min_temp > 3.5:
            gates.append(("wx_need_cold", "hard", "此刻未到天寒温度"))
        else:
            mult *= 1.3
            notes.append("天寒保暖 ×1.3")
    elif wx == "freeze":
        if min_temp > 0.0:
            gates.append(("wx_need_freeze", "hard", "此刻未到冰点结冰温度"))
        elif grp == "冬晨海浩" and not is_morning:
            gates.append(("wx_need_morning_freeze", "hard", "海浩仅出现在严寒清晨"))
        else:
            mult *= 1.6
            notes.append("冰点霜冻 ×1.6")
    elif wx == "winter_sun":
        if not (min_temp <= 12.0 and avg_cloud <= 1.05 and soon_rain < 0.05 and max_wind <= 4):
            gates.append(("wx_need_winter_sun", "hard", "此刻并非冬日无风暖阳"))
        else:
            mult *= 1.4
            notes.append("冬日暖阳 ×1.4")
    elif wx == "hot":
        if max_temp < 28.0:
            gates.append(("wx_need_hot", "hard", "此刻未到酷暑温度"))
        else:
            mult *= 1.5
            notes.append("酷暑消暑 ×1.5")
    elif wx == "hot_sun":
        if not (max_temp >= 28.0 and avg_cloud <= 1.2 and soon_rain < 0.2):
            gates.append(("wx_need_hot_sun", "hard", "此刻并非酷暑烈日暴晒"))
        else:
            mult *= 1.5
            notes.append("酷暑烈日 ×1.5")
    elif wx == "hot_muggy":
        if not (max_temp >= 26.0 and soon_liquid_rain >= 2.5 and max_liquid_rain < 2.5):
            gates.append(("wx_need_hot_muggy", "hard", "此刻并非雷阵雨前闷热"))
        else:
            mult *= 1.7
            notes.append("雷雨前闷热 ×1.7")
    elif wx == "after_storm":
        if not (wx_ctx.get("storm_passed") and max_rain < 0.5 and max_wind <= 5 and avg_cloud <= 1.2):
            gates.append(("wx_need_after_storm", "hard", "并非明显风雨刚过放晴窗"))
        else:
            mult *= 1.6
            notes.append("风雨刚过黄金捡漏 ×1.6")

    if outdoor and wx not in ("rain", "mid_rain", "heavy_rain", "wind", "strong_wind", "gale", "light_snow", "sleet", "snow", "heavy_snow") and (max_wind >= 8 or max_rain >= 8.0):
        gates.append(("storm", "hard", "狂风暴雨不宜常规外出"))
    return gates, mult, notes


def wx_valid_spans(item: dict, ctx: dict | None) -> list[tuple[datetime.datetime, datetime.datetime]] | None:
    """计算条目在当前窗口 ctx['win_hour_ctxs'] 中真正满足气象（含低潮交集）门禁的合并时段 [(start, end), ...]。"""
    if not isinstance(ctx, dict) or not ctx.get("has_weather"):
        return None
    hour_ctxs = ctx.get("win_hour_ctxs")
    if not hour_ctxs or not isinstance(hour_ctxs, list):
        return None
    text = str(item.get("text") or "")
    grp = str(item.get("group") or "") or _DEFAULT_GROUP.get(text, "")
    need_tide = bool(item.get("low_tide") and ctx.get("has_tide"))
    if not _item_has_wx_constraint(item, grp) and not need_tide:
        return None
    spans: list[tuple[datetime.datetime, datetime.datetime]] = []
    for h_ctx in hour_ctxs:
        if need_tide and not h_ctx.get("has_low_tide"):
            continue
        h_gates, _m, _n = _eval_wx_only(item, grp, h_ctx)
        if not h_gates:
            a = h_ctx["dt"]
            b = h_ctx["end_dt"]
            if spans and spans[-1][1] >= a:
                spans[-1] = (spans[-1][0], max(spans[-1][1], b))
            else:
                spans.append((a, b))
    return spans


def _fmt_span_pair(a: datetime.datetime, b: datetime.datetime) -> str:
    end_s = "24:00" if (b.date() != a.date() and b.hour == 0 and b.minute == 0) else b.strftime("%H:%M")
    return f"{a.strftime('%H:%M')}–{end_s}"


def format_wx_window_hint(item: dict, ctx: dict | None) -> str:
    """当带气象条件的候选只在窗口内的部分时段有效时，生成给人/模型看的精确时段标注；整窗都有效则返回空串。"""
    spans = wx_valid_spans(item, ctx)
    if not spans or not isinstance(ctx, dict):
        return ""
    hour_ctxs = ctx.get("win_hour_ctxs") or []
    if not hour_ctxs:
        return ""
    win_total_sec = sum(max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds()) for hc in hour_ctxs)
    valid_sec = sum(max(0.0, (b - a).total_seconds()) for a, b in spans)
    if win_total_sec > 0 and valid_sec >= win_total_sec - 60:
        return ""
    text = str(item.get("text") or "")
    grp = str(item.get("group") or "") or _DEFAULT_GROUP.get(text, "")
    blocked_codes = set()
    for hc in hour_ctxs:
        hg, _m, _n = _eval_wx_only(item, grp, hc)
        for code, _k, _msg in hg:
            blocked_codes.add(code)
    wx = str(item.get("wx") or "")
    if blocked_codes and blocked_codes <= {"temp_cold", "temp_freeze_laundry"}:
        tag = "气温合适"
    elif blocked_codes and not any(c.startswith("wx_") for c in blocked_codes):
        tag = "天气合适"
    else:
        tag = _WX_SHORT_TAG.get(wx) or "天气合适"
    span_str = "、".join(_fmt_span_pair(a, b) for a, b in spans)
    return f"仅 {span_str} {tag}时可用"


def check_item_wx_at(
    item: dict,
    *,
    start: datetime.datetime,
    end: datetime.datetime,
    home: str,
    weather_of,
) -> str:
    """落盘前按实际排出的 [start, end] 二次复核气象门禁；通过返回空串，违规则返回清晰报错原因。"""
    if not isinstance(item, dict) or weather_of is None:
        return ""
    text = str(item.get("text") or "")
    grp = str(item.get("group") or "") or _DEFAULT_GROUP.get(text, "")
    if not _item_has_wx_constraint(item, grp):
        return ""
    flat_a = start.replace(tzinfo=None)
    flat_b = end.replace(tzinfo=None)
    if flat_b <= flat_a:
        flat_b = flat_a + datetime.timedelta(minutes=10)
    seg_ctx = build_live_context(start=flat_a, end=flat_b, home=home, weather_of=weather_of)
    hour_ctxs = seg_ctx.get("win_hour_ctxs") or []
    if not hour_ctxs:
        return ""
    total_sec = max(1.0, (flat_b - flat_a).total_seconds())
    ok_sec = 0.0
    first_reason = ""
    first_bad_dt = flat_a + (flat_b - flat_a) / 2
    for h_ctx in hour_ctxs:
        h_gates, _m, _n = _eval_wx_only(item, grp, h_ctx)
        dur = max(0.0, (h_ctx["end_dt"] - h_ctx["dt"]).total_seconds())
        if not h_gates:
            ok_sec += dur
        elif not first_reason:
            first_reason = next((msg for _c, _k, msg in h_gates if msg), "")
            first_bad_dt = h_ctx["dt"]
    # 有效时长需至少达到 10 分钟或占整段 35%（取较小值），防止靠跨整点蹭 2 分钟边角蒙混过关
    min_need = min(600.0, total_sec * 0.35)
    if ok_sec >= min_need and ok_sec > 0:
        return ""
    from . import weather as weather_mod
    try:
        actual = weather_mod.sky_wind_text(first_bad_dt, weather_of, home)
    except Exception:
        actual = ""
    wx_lbl = _WX_SHORT_TAG.get(str(item.get("wx") or "")) or "气象"
    span_s = _fmt_span_pair(flat_a, flat_b)
    if actual:
        return f"在 {span_s} 大部分时段实际天气为「{actual}」，不满足「{wx_lbl}」条件（{first_reason or '天气不符'}）"
    return f"在 {span_s} 不满足「{wx_lbl}」条件（{first_reason or '天气不符'}）"


def check_accident_wx_at(
    acc_text: str,
    *,
    start: datetime.datetime,
    end: datetime.datetime,
    home: str,
    weather_of,
) -> str:
    """落盘前复核意外条目在 [start, end] 是否满足其天气要求（如风浪大雾封港）。"""
    if not acc_text or weather_of is None:
        return ""
    rule = ACCIDENT_WX.get(acc_text, "")
    if not rule:
        return ""
    flat_a = start.replace(tzinfo=None)
    flat_b = end.replace(tzinfo=None)
    if flat_b <= flat_a:
        flat_b = flat_a + datetime.timedelta(minutes=10)
    seg_ctx = build_live_context(start=flat_a, end=flat_b, home=home, weather_of=weather_of)
    if _accident_allowed(acc_text, home, seg_ctx):
        return ""
    from . import weather as weather_mod
    try:
        actual = weather_mod.sky_wind_text(flat_a, weather_of, home)
    except Exception:
        actual = ""
    span_s = _fmt_span_pair(flat_a, flat_b)
    if rule == "bad_wx":
        return f"在 {span_s} 实际天气为「{actual}」，并未起大风/浓雾/大雨，不能写封港意外"
    return f"在 {span_s} 实际天气为「{actual}」，狂风暴雨不宜发生该户外意外"


_IDLE_BUCKETS = frozenset(("窗边望海", "船舱歇息", "甲板看海", "炉边守夜"))
_ESSENTIAL_MOOD_LINKS = frozenset(("wood_stove", "get_wood", "split_wood", "get_charcoal", "cleanup"))
_URGENT_WX_CODES = frozenset((
    "heavy_rain", "mid_rain", "gale", "strong_wind", "heavy_snow", "sleet", "freeze", "cold", "pre_storm",
))
_PLAYFUL_MOOD_GROUPS = frozenset((
    "画画比试", "游戏", "唱歌", "好笑", "惊喜", "钓鱼", "绳结", "小手工", "听夜播",
    "玩雪", "酷暑戏水", "酷暑乘凉", "逛集市", "半沉学校", "赶海", "划船看海",
    "水下玩", "水下溜达", "海上鸟居", "登高看海", "旧大楼", "小雨闲逛", "薄雾走堤",
    "追雪印", "雪景画", "乘风玩", "雾中迷路", "冬晨海浩", "严寒踩冰", "轻雪接雪",
    "一整天远足", "怪声", "雷雨怕雷", "严寒烘薯",
    "手影戏", "夜聊馋嘴", "被窝夜话", "自弈棋局", "折纸舰队", "学播音腔",
    "设计招牌", "填词哼歌", "练威风脸", "船晃叠塔", "雪窗画画", "敲雨打拍",
    "画画", "炉边剪纸", "星海倒影", "雨夜听顶", "雪落海面", "围炉夜话",
))
_HIGH_ENERGY_PLAYFUL_GROUPS = frozenset((
    "画画比试", "游戏", "好笑", "玩雪", "酷暑戏水", "一整天远足",
    "水下玩", "水下溜达", "赶海", "划船看海", "半沉学校", "旧大楼",
    "手影戏", "被窝夜话", "船晃叠塔", "夜聊馋嘴",
))
_QUIET_PASTIME_HINTS = ("练字", "旧日志本", "缝补", "旧海图")


def _item_mood_states(item: dict) -> list[str]:
    if not isinstance(item, dict):
        return []
    if item.get("mood_states"):
        return _clean_mood_states(item.get("mood_states"))
    if item.get("mood_state"):
        return _clean_mood_states(item.get("mood_state"))
    return []


def _mood_views_for_eval(name: str, ctx: dict | None) -> list[dict]:
    """根据当前评估对象（中文名或双人空串）从 ctx 取出对应情绪视图列表。"""
    if not isinstance(ctx, dict):
        return []
    by_bot = ctx.get("master_mood_by_bot")
    views = ctx.get("master_mood_views")
    if name:
        mv = None
        if isinstance(by_bot, dict):
            mv = by_bot.get(name)
        if mv is None and isinstance(views, dict):
            mv = views.get(name)
        return [mv] if isinstance(mv, dict) else []
    # 双人 together（name == ""）：同时查所有人的情绪视图并按对象 id 去重
    out: list[dict] = []
    seen_ids: set[int] = set()
    for src in (by_bot, views):
        if isinstance(src, dict):
            for mv in src.values():
                if isinstance(mv, dict) and id(mv) not in seen_ids:
                    seen_ids.add(id(mv))
                    out.append(mv)
    return out


def _is_mood_essential(item: dict, bucket: str, link: str) -> bool:
    if link in _ESSENTIAL_MOOD_LINKS:
        return True
    wx = str(item.get("wx") or "")
    return bucket == "天候应对" and wx in _URGENT_WX_CODES


def _is_playful_for_mood(item: dict, bucket: str, grp: str, link: str, outdoor: bool, text: str) -> bool:
    if bucket in ("出门走走", "观察闲逛"):
        return True
    if bucket == "水域探索" and link != "salvage":
        return True
    if grp in _PLAYFUL_MOOD_GROUPS:
        return True
    if outdoor and link not in (_ESSENTIAL_MOOD_LINKS | {"salvage", "scrap_sell"}):
        return True
    if bucket in ("手边静心", "心绪人情") and grp not in ("修东西", "旧海图"):
        if not any(k in text for k in _QUIET_PASTIME_HINTS):
            return True
    return False


def _eval_gates(
    item: dict,
    name: str,
    home: str = "",
    ctx: dict | None = None,
) -> tuple[float, float, list[tuple[str, str, str]], list[str]]:
    """评估单条在当前环境下的权重与结构化门禁，返回 (base, live, gates, notes)。
    gates 每项为 (code, kind, message)，kind ∈ {"hard", "discover"}：
    - hard：地域/权重/温度/风浪禁区/天象前提不成立等硬门禁，绝不允许触发 foiled 转折；
    - discover：温度/前提已达标，仅因当窗阴云/阵雨/风浪微超标而适合『探头撞见后临时作罢』的软受阻。"""
    where = str(item.get("where") or "")
    if home and where and where != home:
        return 0.0, 0.0, [("where", "hard", "")], []
    raw_w = _base_weight(item, name)
    if raw_w <= 0:
        return 0.0, 0.0, [("weight", "hard", "")], []

    base = float(raw_w) * (HOME_BOOST if home and where == home else 1.0)
    base = min(base, float(raw_w) * MAX_ITEM_MULTIPLIER)
    mood_states = _item_mood_states(item)
    if not ctx:
        if mood_states:
            return base, 0.0, [("mood_state", "hard", "仅在主人特定情绪阶段触发")], []
        return base, base, [], []

    text = str(item.get("text") or "")
    grp = str(item.get("group") or "") or _DEFAULT_GROUP.get(text, "")
    bucket = str(item.get("bucket") or "") or _DEFAULT_BUCKET.get(text, "")
    link = str(item.get("link") or "")
    outdoor = bool(item.get("outdoor"))
    min_water_req = item.get("min_water")
    gates: list[tuple[str, str, str]] = []
    notes: list[str] = []
    max_mult_cap = MAX_ITEM_MULTIPLIER

    # ① 临睡专属门禁（22:00 之后或凌晨 <06:00 才触发，防止 18:00–21:59 提前催睡）
    if bool(item.get("late_night")) or text in _LATE_NIGHT_TEXTS:
        st_dt = ctx.get("start")
        if isinstance(st_dt, datetime.datetime) and not (st_dt.hour >= 22 or st_dt.hour < 6):
            return base, 0.0, [("late_night_only", "hard", "临睡专属，22:00 之后才触发")], []

    # ② 镇上柴油发电亮灯门禁（停电夜或非发电时段拦截）
    if grp == "镇上亮灯" or "柴油发电" in text:
        if ctx.get("has_supply"):
            if ctx.get("town_power") is False:
                return base, 0.0, [("no_town_power", "hard", "今晚镇上不发电，坡顶无路灯")], []
            st_dt = ctx.get("start")
            en_dt = ctx.get("end") or st_dt
            p_from, p_to = ctx.get("power_hours") or (18, 21)
            if isinstance(st_dt, datetime.datetime) and isinstance(en_dt, datetime.datetime):
                p_start = st_dt.replace(hour=int(p_from), minute=0, second=0, microsecond=0)
                p_end = st_dt.replace(hour=int(p_to), minute=0, second=0, microsecond=0)
                if en_dt <= p_start or st_dt >= p_end:
                    return base, 0.0, [("outside_power_hours", "hard", "不在镇上发电时段内")], []

    # ③ 受驱逐/禁回船屋约束的角色不抽船舱内设施绑定项
    banished_bots = ctx.get("banished_bots")
    if banished_bots and name and name in banished_bots:
        if any(w in text for w in _CABIN_BOUND_WORDS):
            return base, 0.0, [("banished_no_cabin", "hard", "当前受禁回船屋约束，暂停船舱内候选")], []

    # ④ 主人情绪专属插曲门禁 & 常规娱乐池抑制
    is_together_item = not isinstance(item.get("w"), dict)
    mv_list = _mood_views_for_eval("" if is_together_item else name, ctx)
    mood_mult = 1.0
    if mood_states:
        matched_code = ""
        for mv in mv_list:
            c = str(mv.get("code") or "").strip()
            if c and c in mood_states:
                matched_code = c
                break
        if not matched_code:
            return base, 0.0, [("mood_state", "hard", "仅在主人特定情绪阶段触发")], []
        if matched_code.endswith("_out") and ctx.get("master_awake") is False:
            return base, 0.0, [("mood_out_sleeping", "hard", "主人已睡下，暂停陪护暖胃类外头受气插曲")], []
        if matched_code == "happy":
            mood_mult *= 2.0
            notes.append("主人顺心开心专属 ×2.0")
        else:
            mood_mult *= 3.5
            max_mult_cap = max(max_mult_cap, 4.0)
            notes.append(f"命中主人情绪({matched_code}) ×3.5")
    elif mv_list:
        block_playful = any(bool(mv.get("block_playful_pool")) for mv in mv_list)
        if block_playful:
            if is_together_item:
                if str(item.get("wx") or "") != "gale":
                    gates.append(("mood_block_together", "hard", "主人情绪不佳，暂停双人常规娱乐"))
            elif bucket in _IDLE_BUCKETS:
                gates.append(("mood_block_idle", "hard", "主人情绪不佳，暂停日常闲着发呆"))
            elif not _is_mood_essential(item, bucket, link):
                if _is_playful_for_mood(item, bucket, grp, link, outdoor, text):
                    gates.append(("mood_block_playful", "hard", "主人情绪不佳，暂停娱乐外出与闲玩"))
                else:
                    mood_mult *= 0.2
                    notes.append("主人情绪不佳，压低常规杂务 ×0.2")
        else:
            has_level1 = any(int(mv.get("level") or 0) == 1 for mv in mv_list)
            if has_level1 and bucket not in _IDLE_BUCKETS and not _is_mood_essential(item, bucket, link):
                if (
                    (outdoor and bucket in ("出门走走", "观察闲逛", "水域探索") and link != "salvage")
                    or grp in _HIGH_ENERGY_PLAYFUL_GROUPS
                ):
                    mood_mult *= 0.25
                    notes.append("主人微凉/余波，压低高调外出玩乐 ×0.25")

    # 海边小镇 sea_temp 冬季下限 4.0°C，min_water=4.0 允许亚托莉冬季下水并在更冷覆盖场景下提供结构化拦截
    sea_temp = ctx.get("sea_temp")
    if min_water_req is not None and sea_temp is not None and float(sea_temp) < float(min_water_req):
        gates.append(("water_cold", "hard", "海水太冷不宜下水"))

    mult = mood_mult
    if ctx.get("has_weather"):
        hour_ctxs = ctx.get("win_hour_ctxs")
        need_tide_intersect = bool(item.get("low_tide") and ctx.get("has_tide"))
        if isinstance(hour_ctxs, list) and hour_ctxs and (_item_has_wx_constraint(item, grp) or need_tide_intersect):
            win_total_sec = sum(max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds()) for hc in hour_ctxs)
            min_valid_sec = min(1800.0, win_total_sec * 0.5) if win_total_sec > 0 else 0.0
            valid_sec = 0.0
            wx_only_valid_sec = 0.0
            best_mult = 1.0
            best_notes: list[str] = []
            first_hour_gates: list[tuple[str, str, str]] = []
            for hc in hour_ctxs:
                hg, hm, hn = _eval_wx_only(item, grp, hc)
                dur = max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds())
                if not hg:
                    wx_only_valid_sec += dur
                    if (not need_tide_intersect) or hc.get("has_low_tide"):
                        valid_sec += dur
                        if hm >= best_mult:
                            best_mult = hm
                            best_notes = hn
                elif not first_hour_gates:
                    first_hour_gates = hg
            if valid_sec >= min_valid_sec and valid_sec > 0:
                mult *= best_mult
                notes.extend(best_notes)
            elif need_tide_intersect and ctx.get("has_low_tide") and wx_only_valid_sec > 0:
                gates.append(("low_tide_wx_mismatch", "hard", "退潮低位时段与合适天气窗口没有重叠"))
            else:
                wg, _wm, _wn = _eval_wx_only(item, grp, ctx)
                gates.extend(wg or first_hour_gates)
        else:
            wg, wm, wn = _eval_wx_only(item, grp, ctx)
            gates.extend(wg)
            mult *= wm
            notes.extend(wn)

    if ctx.get("has_inventory"):
        wood_kg = float(ctx.get("wood_kg") or 0.0)
        if link == "wood_stove":
            mt_val = ctx.get("min_temp")
            mt = float(mt_val) if mt_val is not None else 15.0
            if wood_kg <= 0:
                gates.append(("no_wood", "hard", "家里没干柴烧柴炉"))
            elif ctx.get("has_weather") and mt > 17.5 and float(ctx.get("max_rain") or 0.0) < 0.2:
                gates.append(("warm_no_stove", "hard", "天暖无雨未点柴炉"))
            elif ctx.get("has_weather"):
                if mt <= 0.0:
                    mult *= 1.8
                    notes.append("严寒围炉 ×1.8")
                elif mt <= 6.0:
                    mult *= 1.5
                    notes.append("天寒围炉 ×1.5")
                elif mt <= 11.0:
                    mult *= 1.25
                    notes.append("天凉围炉 ×1.25")
        elif link == "get_wood":
            hard_kg = float(ctx.get("hardwood_kg") or 0.0)
            is_big_wood = bool(item.get("big"))
            if wood_kg >= 100.0:
                gates.append(("wood_full", "hard", "柴垛满满(≥100公斤)，够烧十来天无需弄柴"))
            elif wood_kg >= 50.0:
                mult *= 0.08
                notes.append("柴垛充足(≥50公斤) ×0.08")
            elif wood_kg >= 30.0:
                if not is_big_wood:
                    mult *= 0.35
                    notes.append("干柴尚够(≥30公斤)减少零散捡柴 ×0.35")
            elif wood_kg < 15.0:
                mult *= 3.0
                notes.append("干柴告急(<15公斤) ×3.0")
                if is_big_wood:
                    mult *= 1.6
                    notes.append("优先囤柴大活 ×1.6")
            else:
                mult *= 2.0
                notes.append("干柴低于30公斤安全线 ×2.0")
                if is_big_wood:
                    mult *= 1.5
                    notes.append("优先囤柴大活 ×1.5")
            if hard_kg <= 0 and wood_kg < 60.0:
                mult *= 1.35
                notes.append("缺硬木粗柴 ×1.35")
        elif link == "split_wood":
            if not ctx.get("has_unsplit_wood"):
                gates.append(("no_unsplit_wood", "hard", "家里眼下没有未劈的大木头/原木"))
            else:
                hard_kg = float(ctx.get("hardwood_kg") or 0.0)
                if wood_kg < 30.0 or hard_kg <= 0:
                    mult *= 2.8
                    notes.append("急需劈现存大木头备硬柴 ×2.8")
                else:
                    mult *= 1.3
                    notes.append("有未劈原木待整理 ×1.3")
        elif link == "get_charcoal":
            char_g = float(ctx.get("charcoal_g") or 0.0)
            if char_g < 250.0:
                mult *= 3.0
                notes.append("闷炭告急(<250g) ×3.0")
            elif char_g < 500.0:
                mult *= 2.0
                notes.append("闷炭低于500g安全线 ×2.0")
            elif char_g >= 1000.0:
                mult *= 0.35
                notes.append("闷炭充足(≥1000g) ×0.35")
        elif link == "laundry":
            if ctx.get("has_wet_laundry"):
                gates.append(("wet_laundry", "hard", "刚洗过或还有湿衣晾着"))

    if link == "salvage":
        tin_val = ctx.get("tin_box_yuan")
        if tin_val is not None:
            t_yuan = float(tin_val)
            if t_yuan < 25.0:
                mult *= 2.0
                notes.append("铁盒紧缺 ×2.0")
            elif t_yuan < 50.0:
                mult *= 1.5
                notes.append("铁盒偏紧 ×1.5")
        days_salv = ctx.get("days_since_salvage")
        if days_salv is not None and float(days_salv) >= 3.0:
            mult *= 1.3
            notes.append("多日未打捞 ×1.3")
    elif link == "scrap_sell":
        if float(ctx.get("scrap_stock") or 0.0) <= 0:
            gates.append(("no_scrap", "hard", "家里没有可卖的废铜废铁库存"))
    elif link == "captain_salvage":
        if not ctx.get("is_daytime", True):
            gates.append(("need_daytime", "hard", "夜间不出船深潜"))
        elif not ctx.get("master_awake"):
            gates.append(("need_master_awake", "hard", "主人休息中，无法同行出船"))
        elif not ctx.get("has_captain_intent"):
            gates.append(("need_captain_intent", "hard", "暂无船长约好的出海深潜打算"))
        else:
            mult *= 3.0
            notes.append("船长已拍板出船 ×3.0")
    elif link == "cleanup":
        spoiled = int(ctx.get("spoiled_food_count") or 0)
        clutter = int(ctx.get("cabin_item_count") or 0)
        if spoiled >= 4:
            mult *= 3.0
            notes.append(f"屋里积压{spoiled}件坏食物 ×3.0")
        elif spoiled >= 2:
            mult *= 2.0
            notes.append(f"屋里有{spoiled}件坏食物待倒 ×2.0")
        elif spoiled >= 1:
            mult *= 1.4
            notes.append(f"屋里有{spoiled}件坏食物 ×1.4")
        if clutter >= 70:
            mult *= 1.5
            notes.append(f"屋里杂物偏多({clutter}件) ×1.5")
        elif spoiled == 0 and clutter < 35:
            mult *= 0.4
            notes.append("屋里整洁无坏菜 ×0.4")

    if item.get("low_tide") and ctx.get("has_tide"):
        if not ctx.get("has_low_tide"):
            gates.append(("not_low_tide", "hard", "当前时段未落入退潮低位浅滩窗口"))
        elif ctx.get("is_spring_tide"):
            mult *= 2.0
            notes.append("正逢大潮退潮窗口 ×2.0")
        else:
            mult *= 1.5
            notes.append("正逢退潮窗口 ×1.5")

    if gates:
        return base, 0.0, gates, notes

    tone = str(ctx.get("tone") or "")
    if tone in ("宅家多", "懒散", "安静"):
        mult *= 0.5 if outdoor else 1.25
    elif tone == "外出多":
        if outdoor:
            mult *= 1.35

    live = min(base * mult, float(raw_w) * max_mult_cap)
    return base, live, [], notes


def eval_item(
    item: dict,
    name: str,
    home: str = "",
    ctx: dict | None = None,
    *,
    work: bool = True,
) -> tuple[float, float, str, str]:
    """评估单条在当前环境下的权重，返回 (有效基础权重 base, 当前环境权重 live, 拦截原因 blocked, 联动说明 boost_note)。"""
    base, live, gates, notes = _eval_gates(item, name, home, ctx)
    if gates:
        blocked = next((msg for _c, _k, msg in gates if msg), "")
        return base, 0.0, blocked, ""
    return base, live, "", "；".join(notes)


def rows_for(items: list, name: str, home: str = "", work: bool = True, ctx: dict | None = None) -> list:
    """池子里这个人的当前可用候选 [(原文, 权重)]，被地域、角色权重或实时天气/库存门禁拦截的返回空。"""
    out = []
    for item in items or []:
        _base, live, gates, _notes = _eval_gates(item, name, home, ctx)
        if not gates and live > 0:
            out.append((item["text"], live))
    return out


_FOIL_DRY_GROUPS = frozenset((
    "晒铺盖", "洗衣裳", "礁岛", "赶海", "钓鱼", "旧大楼", "海上鸟居", "登高看海", "半沉学校", "收拾打捞船", "浅滩捡废", "卖废铜",
))
_FOIL_DISCOVER_TEXT = {
    "wx_calm_bad": "到船边一看海面风浪发浑（或起了海雾），不便乘船或下水",
    "wx_dive_bad": "到船边一看外头风浪偏大或海雾正浓，不便下水",
    "wx_dive_murky": "探身往水里一望，刚下过雨海水还浑着看不清，改天再来",
    "wx_sub_bad": "到港边一看风浪太大，小潜艇不好出港下潜",
    "wx_sunny_rain": "探头看海面阴云压过来、眼看要落雨",
    "wx_sunny_cloud": "到甲板一看天色阴沉返潮、没日头晒不透",
    "wx_sunny_wind": "探头见外头风浪太大、摆出去怕被吹乱打湿",
    "wx_dry_rain": "探头见外头落起雨、不便久待",
}
FOIL_WINDOW_CHANCE = 0.25
MAX_FOILED_PER_DAY = 1


def foil_reason(item: dict, ctx: dict | None, groups: dict | None = None, *, name: str = "", home: str = "") -> str:
    """仅当该条所有未通过门禁均为 discover（软受阻）且无任何 hard 门禁（如寒冬禁入、狂风暴雨）时，返回受阻原因。"""
    if not ctx or not isinstance(item, dict):
        return ""
    text = str(item.get("text") or "")
    grp = str(item.get("group") or "") or cool_key(text, groups)
    _base, _live, gates, _notes = _eval_gates(item, name, home, ctx)
    if not gates or any(kind != "discover" for _code, kind, _msg in gates):
        return ""
    code = gates[0][0]
    if code in ("wx_calm_bad", "wx_dive_bad", "wx_dive_murky", "wx_sub_bad"):
        return _FOIL_DISCOVER_TEXT[code]
    if code in ("wx_sunny_rain", "wx_sunny_cloud", "wx_sunny_wind", "wx_dry_rain"):
        if grp in _FOIL_DRY_GROUPS:
            return _FOIL_DISCOVER_TEXT[code]
    return ""


def foil_rows_for(
    items: list,
    name: str,
    home: str = "",
    work: bool = True,
    ctx: dict | None = None,
    groups: dict | None = None,
) -> dict[str, tuple[float, str]]:
    """返回当前被软受阻（零 hard 门禁）且适合写成『起念撞墙→临时作罢』的候选：{原文: (原始权重, 受阻原因)}。"""
    out: dict[str, tuple[float, str]] = {}
    if not ctx:
        return out
    for item in items or []:
        raw_w = _base_weight(item, name)
        if raw_w <= 0:
            continue
        why = foil_reason(item, ctx, groups, name=name, home=home)
        if why:
            out[item["text"]] = (float(raw_w), why)
    return out


class PoolStore:
    """插曲 / 消遣池（``pools.json``）。没有这个文件就用代码里的默认值。"""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self._cache: tuple[int, dict] | None = None
        self._lock = threading.RLock()

    def custom(self) -> bool:
        with self._lock:
            return self.path.exists()

    def load(self) -> dict:
        with self._lock:
            if not self.path.exists():
                self._cache = None
                return default_pools()
            version = self.path.stat().st_mtime_ns
            if self._cache is not None and self._cache[0] == version:
                return copy.deepcopy(self._cache[1])
            try:
                data = normalize_pools(jsonio.load(self.path, {}), merge_new_defaults=True)
            except Exception:
                return default_pools()
            self._cache = (version, data)
            return copy.deepcopy(data)

    def save(self, pools: dict) -> None:
        with self._lock:
            prev_seen: set[str] = set()
            if self.path.exists():
                try:
                    old_raw = jsonio.load(self.path, {})
                    if isinstance(old_raw, dict):
                        for meta_key in ("_seen_defaults", "_dismissed_defaults"):
                            vals = old_raw.get(meta_key)
                            if isinstance(vals, (list, tuple, set)):
                                prev_seen.update(str(x) for x in vals if x)
                except Exception:
                    pass
            data = {kind: list(pools.get(kind) or []) for kind in POOL_KINDS}
            data["_seen_defaults"] = sorted(prev_seen | set(_NEW_DEFAULT_TEXTS))
            data["_congyu_zero_done"] = sorted(set(_FORCE_ZERO_CONGYU_TEXTS))
            jsonio.save(self.path, data, indent=1)
            normed = normalize_pools(data, merge_new_defaults=True)
            self._cache = (self.path.stat().st_mtime_ns, normed)

    def reset(self) -> None:
        with self._lock:
            if self.path.exists():
                self.path.unlink()
            self._cache = None


TONES = (
    "悠闲", "忙碌", "外出多", "宅家多", "热闹", "安静",
    "懒散", "充实紧凑", "随性（想到哪做到哪）", "一心扑在一件事上",
    "见了很多人", "温馨", "有点折腾", "按部就班",
)

# 心情每位角色各抽一个，每天随便抽，可以连着一样、两个人也可以一样
MOODS = (
    "元气满满", "懒洋洋的", "有点小得意", "心情很好，看什么都顺眼",
    "有点闷闷不乐（为一件小事，什么事你定）", "心不在焉、老走神", "好奇心旺盛", "有点怀旧",
    "干劲十足", "有点小脾气", "想一个人安静待会儿", "兴奋，在期待着什么",
    "有点犯迷糊", "多愁善感", "特别黏人", "有点害羞",
    "心血来潮想搞点新花样", "平静满足",
)

# 意外：难得碰上一回，比小插曲动静大，但当天能收场
ACCIDENTS = (
    "镇上停电了大半天，原本的打算全得改",
    "走着走着迷了路，绕了好大一圈才回来",
    "捡到一只走失或受伤的小动物，得照顾它、帮它找主人",
    "有样要紧的东西不见了，翻遍了也找不到，最后在意想不到的地方找到",
    "不小心闯了个小祸（弄坏或弄脏了别人的东西），得去道歉、想办法弥补",
    "镇上来了个奇怪的陌生人，惹得大家议论纷纷",
    "被卷进一场邻里小纠纷，帮着劝和",
    "撞见一件让人发毛的怪事（怪声、怪影），最后弄清是虚惊一场",
    "常走的路或桥坏了，只能绕远路，计划全乱",
    "有人急匆匆跑来求助，耽误了大半天",
    "原定的事临时取消，突然空出一大段时间",
    "被人误会了一件事，费了好一番口舌才解释清楚",
    "两人在外面走散了，互相找了好半天",
    "收到一个意想不到的好消息",
    "在不常去的地方发现一样被人藏起来的东西",
    "住处有东西出了毛病（门锁卡住、水管坏了之类），折腾了半天",
    "船屋有东西出了毛病（舱门卡住、舱板松了之类），折腾了半天",
    "风浪骤起或大雾封港，船出不去、原本要去的地方去不成了，计划全乱",
)
ACCIDENT_WHERE = {
    "镇上停电了大半天，原本的打算全得改": "穗织",
    "住处有东西出了毛病（门锁卡住、水管坏了之类），折腾了半天": "穗织",
    "常走的路或桥坏了，只能绕远路，计划全乱": "穗织",
    "船屋有东西出了毛病（舱门卡住、舱板松了之类），折腾了半天": "海边小镇",
    "风浪骤起或大雾封港，船出不去、原本要去的地方去不成了，计划全乱": "海边小镇",
}
ACCIDENT_WX = {
    "风浪骤起或大雾封港，船出不去、原本要去的地方去不成了，计划全乱": "bad_wx",
    "走着走着迷了路，绕了好大一圈才回来": "outdoor_ok",
    "两人在外面走散了，互相找了好半天": "outdoor_ok",
}

ACCIDENT_CHANCE = 0.1  # 全天约十天一回
WINDOW_ACCIDENT_CHANCE = 0.03  # 按补写窗口抽时单窗概率（白天约 3~4 窗 ≈ 10%/天）
# 旧全天口径常量保留兼容；实际按窗即时抽签用 WINDOW_PICKS
DAY_PICK = 2
NIGHT_PICK = 3
TOGETHER_PICK = 1
PASTIME_PICK = 2
IDLE_PICK = 2
NIGHT_IDLE_PICK = 2
POOL_PICKS = {
    "twists": DAY_PICK,
    "night_twists": NIGHT_PICK,
    "together": TOGETHER_PICK,
    "pastimes": PASTIME_PICK,
    "idles": IDLE_PICK,
    "night_idles": NIGHT_IDLE_PICK,
}
COOLDOWN = {1: 0.03, 2: 0.1, 3: 0.25, 4: 0.45, 5: 0.65, 6: 0.85, 7: 1.0}
HOME_BOOST = 1.5
MAX_ITEM_MULTIPLIER = 3.0
WORK_TEXTS: frozenset[str] = frozenset()
COOL_BONUS_PER_DAY = 0.03
COOL_MAX = 1.3
PASTIME_COOLDOWN = {1: 0.04, 2: 0.12, 3: 0.28, 4: 0.48, 5: 0.7, 6: 0.88, 7: 1.0}
COOL_LOOKBACK = 17
ACCIDENT_LOOKBACK = 30
SEED_KEEP_DAYS = 40
WEATHER_KEEP = 0.5
ORIGIN_POOL_KINDS = ("twist", "night_twist", "together", "pastime", "idle", "night_idle", "foiled")


def _season(month: int, date_text: str = "", home: str = "") -> str:
    if str(home or "").strip() == "海边小镇" and str(date_text)[:10] >= "2026-11-17" and month == 11:
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    if month in (9, 10, 11):
        return "autumn"
    return "winter"


def _days_back(date_text: str, days: int) -> list[str]:
    try:
        day = datetime.date.fromisoformat(str(date_text))
    except Exception:
        return [str(date_text)]
    return [(day - datetime.timedelta(days=n)).isoformat() for n in range(days + 1)]


def _pick_cooled(
    pool,
    seen: dict,
    count: int,
    rng: random.Random,
    groups: dict | None = None,
    table: dict | None = None,
    offered: dict | None = None,
    exclude_keys: set | None = None,
    buckets: dict | None = None,
) -> list:
    """从 (原文, 权重) 池里按「权重 / sqrt(组大小) × 冷却折扣 × 同日未采用衰减 × 跨桶多样性」不放回抽 count 个。"""
    if exclude_keys:
        filtered = [row for row in pool if cool_key(row[0], groups) not in exclude_keys]
        left = list(filtered if len(filtered) >= count else pool)
    else:
        left = list(pool)
    out = []
    used_buckets: set[str] = set()
    for _ in range(min(count, len(left))):
        keys = [cool_key(t, groups) for t, _w in left]
        size = collections.Counter(keys)
        weights = []
        for (t, w), k in zip(left, keys):
            n_off = int((offered or {}).get(t) or 0)
            off_decay = (0.4 ** n_off) if n_off > 0 else 1.0
            b_name = (buckets or {}).get(t) or _DEFAULT_BUCKET.get(t) or ""
            bucket_decay = 0.25 if (b_name and b_name in used_buckets) else 1.0
            weights.append((w / (size[k] ** 0.5)) * cool_factor(seen.get(k), table) * off_decay * bucket_decay)
        total_w = sum(weights)
        if total_w <= 0:
            break
        point = rng.random() * total_w
        index = len(left) - 1
        for i, weight in enumerate(weights):
            point -= weight
            if point <= 0:
                index = i
                break
        text = left.pop(index)[0]
        out.append(text)
        seen[cool_key(text, groups)] = 0
        b_picked = (buckets or {}).get(text) or _DEFAULT_BUCKET.get(text) or ""
        if b_picked:
            used_buckets.add(b_picked)
    return out


def drawn_days(
    history: dict,
    date_text: str,
    bot: str,
    groups: dict | None = None,
    exact: bool = False,
    world=None,
) -> dict:
    """每个人每样东西最近一次实际发生（或老记录抽中）是几天前：{cool_key: 天数}。
    给了 world 时优先读取世界线真实落盘的 origin（没发生的不白吃 7 天冷却），且 SHARED_GROUPS 全家共享冷却。"""
    from .world import real_stop as _real_stop

    out: dict = {}
    for back, day in enumerate(_days_back(date_text, COOL_LOOKBACK)):
        used_world = False
        if world is not None:
            entries = world.entries(day)
            if entries:
                used_world = True
                for e in entries:
                    if str(e.get("who")) == "master" or _real_stop(e):
                        continue
                    orig = e.get("origin")
                    if not isinstance(orig, dict) or orig.get("kind") not in ORIGIN_POOL_KINDS:
                        continue
                    text = str(orig.get("text") or "").strip()
                    if not text:
                        continue
                    ck = cool_key(text, groups)
                    mine = (
                        str(e.get("who")) == str(bot)
                        or bot in (e.get("with") or [])
                        or orig.get("kind") == "together"
                        or (not exact and ck in SHARED_GROUPS)
                    )
                    if mine:
                        out.setdefault(text if exact else ck, back)
        if used_world and day >= "2026-11-16":
            continue
        record = (history or {}).get(day)
        if not isinstance(record, dict):
            continue
        for key in ("twists", "night_twists", "together", "pastimes", "idles", "night_idles"):
            value = record.get(key)
            if isinstance(value, dict):
                own_items = value.get(bot) or []
                for text in own_items if isinstance(own_items, list) else []:
                    out.setdefault(str(text) if exact else cool_key(text, groups), back)
                if not exact:
                    for other_bot, other_items in value.items():
                        if other_bot == bot or not isinstance(other_items, list):
                            continue
                        for text in other_items:
                            ck = cool_key(text, groups)
                            if ck in SHARED_GROUPS:
                                out.setdefault(ck, back)
            elif isinstance(value, list):
                for text in value:
                    out.setdefault(str(text) if exact else cool_key(text, groups), back)
    return out


def last_drawn(history: dict, date_text: str, bot: str, groups: dict | None = None, world=None) -> dict:
    """抽签冷却表：隔了几天没发生（当天的按隔 1 天打折）。"""
    return {key: max(days, 1) for key, days in drawn_days(history, date_text, bot, groups, world=world).items()}


def twists_of(seed: dict, night: bool = False) -> tuple[dict, list]:
    """插曲提取：({机器人: [...]}, [两人一起的])。"""
    value = (seed or {}).get("night_twists" if night else "twists")
    together = list((seed or {}).get("together") or [])
    return ({bot: list(items or []) for bot, items in value.items()} if isinstance(value, dict) else {}), together


def _pick(pool, used: set, count: int, rng: random.Random, weights: dict | None = None) -> list:
    fresh = [x for x in pool if x not in used]
    left = list(fresh if len(fresh) >= count else pool)
    if not left:
        return []
    if not weights:
        return rng.sample(left, min(count, len(left)))
    out = []
    for _ in range(min(count, len(left))):
        point = rng.random() * sum(weights.get(x, 1.0) for x in left)
        for item in left:
            point -= weights.get(item, 1.0)
            if point <= 0:
                break
        out.append(item)
        left.remove(item)
    return out


def _weather(date_text: str, prev_weather: str, rng: random.Random, home: str = "") -> str:
    from . import weather as weather_mod

    if str(date_text)[:10] == "2026-11-17" and str(home or "").strip() == "海边小镇":
        return "北风寒潮南下，一夜间急转成「寒风」"
    try:
        month = int(str(date_text)[5:7])
    except Exception:
        month = 1
    choices = WEATHER_BY_HOME.get(str(home or "").strip(), WEATHER_BY_SEASON)[_season(month, date_text, home)]
    raw_prev = str(prev_weather or "").strip()
    if not raw_prev:
        return rng.choice(choices)
    prev = weather_mod.day_kinds(raw_prev)[0]
    if rng.random() < WEATHER_KEEP:
        return "和昨天差不多（昨天是「%s」），可以有点小起伏" % prev
    pool = [w for w in choices if w not in prev and prev not in w] or list(choices)
    return "昨天是「%s」，今天慢慢转成「%s」（顺着昨天自然变过来，别一下子跳过去）" % (
        prev,
        rng.choice(pool),
    )


def _accident_allowed(acc: str, home: str, ctx: dict | None) -> bool:
    if home and ACCIDENT_WHERE.get(acc, home) != home:
        return False
    rule = ACCIDENT_WX.get(acc, "")
    if not rule or not ctx or not ctx.get("has_weather"):
        return rule != "bad_wx"
    max_wind = int(ctx.get("max_wind") or 0)
    max_fog = int(ctx.get("max_fog") or 0)
    max_rain = float(ctx.get("max_rain") or 0.0)
    if rule == "bad_wx":
        return max_wind >= 6 or max_fog >= 2 or max_rain >= 8.0
    if rule == "outdoor_ok":
        return max_wind < 8 and max_rain < 8.0
    return True


def _used_history_values(history: dict, date_text: str, key: str, days: int, world=None) -> set:
    out: set = set()
    for day in _days_back(date_text, days):
        record = (history or {}).get(day)
        if isinstance(record, dict):
            value = record.get(key)
            if isinstance(value, list):
                out.update(x for x in value if x)
            elif value:
                out.add(value)
        if key == "accident" and world is not None:
            for e in world.entries(day):
                orig = e.get("origin")
                if isinstance(orig, dict) and orig.get("kind") == "accident" and orig.get("text"):
                    out.add(str(orig["text"]))
    return out


def init_day_seed(
    date_text: str,
    *,
    labels: dict | None = None,
    history: dict | None = None,
    prev_weather: str = "",
    rng: random.Random | None = None,
    meals_rng: random.Random | None = None,
    home: str = "",
) -> dict:
    """0 点只定全天客观天象、起床底色心情、基调与三餐参考；插曲/消遣/闲置留到每轮补写按实时处境现抽。"""
    rng = rng or random.Random()
    history = history or {}
    labels = labels or {}
    if not prev_weather:
        try:
            yday = (datetime.date.fromisoformat(str(date_text)) - datetime.timedelta(days=1)).isoformat()
            prev_weather = str(((history.get(yday) or {}).get("weather")) or "")
        except Exception:
            prev_weather = ""
    moods = {bot: rng.choice(MOODS) for bot in labels}
    used_tones = _used_history_values(history, date_text, "tone", 1)
    return {
        "weather": _weather(date_text, prev_weather, rng, home),
        "tone": _pick(TONES, used_tones, 1, rng)[0],
        "twists": {bot: [] for bot in labels},
        "night_twists": {bot: [] for bot in labels},
        "together": [],
        "pastimes": {bot: [] for bot in labels},
        "idles": {bot: [] for bot in labels},
        "night_idles": {bot: [] for bot in labels},
        "moods": moods,
        "accident": "",
        "foiled": [],
        "when": {},
        "meals": draw_meals(date_text, history, meals_rng or random.Random(), home),
    }


def draw_window(
    date_text: str,
    *,
    start: datetime.datetime,
    end: datetime.datetime | None = None,
    labels: dict | None = None,
    pools: dict | None = None,
    seed: dict | None = None,
    history: dict | None = None,
    world=None,
    ctx: dict | None = None,
    offered: dict | None = None,
    rng: random.Random | None = None,
    home: str = "",
    night: bool | None = None,
    allow_foil: bool = True,
    _precomputed: dict | None = None,
) -> dict:
    """每次补写当下窗口 [start, end] 时即时现抽：结合实时天气、库存、补给船、双人避让、真实世界线冷却与受阻转折。"""
    from .world import real_stop as _real_stop

    rng = rng or random.Random()
    history = history or {}
    labels = labels or {}
    pre = _precomputed if isinstance(_precomputed, dict) else None
    if pre is not None:
        pools = pre["pools"]
        groups = pre["groups"]
        buckets = pre["buckets"]
    else:
        pools = normalize_pools(pools) if pools is not None else default_pools()
        groups = group_map(pools)
        buckets = bucket_map(pools)
    base_seed = dict(seed) if isinstance(seed, dict) else {}
    flat_start = start.replace(tzinfo=None)
    if night is None:
        night = flat_start.hour >= 18 or flat_start.hour < 6

    if pre is not None:
        seen = {bot: dict(d) for bot, d in pre["seen"].items()}
        ago_today = pre["ago_today"]
    else:
        seen = {bot: last_drawn(history, date_text, bot, groups, world=world) for bot in labels}
        ago_today = {bot: drawn_days(history, date_text, bot, groups, world=world) for bot in labels}

    foiled_today = [x for x in (base_seed.get("foiled") or []) if isinstance(x, dict)]
    foiled_groups_today: set[str] = {
        str(x.get("group") or cool_key(x.get("want") or "", groups))
        for x in foiled_today if x.get("want") or x.get("group")
    }
    window_foiled: list[dict] = []
    foil_window_enabled = bool(allow_foil and len(foiled_today) < MAX_FOILED_PER_DAY and rng.random() < FOIL_WINDOW_CHANCE)

    # 检查今天是否已经发生过两人一起的插曲或意外
    if pre is not None:
        had_together_today = bool(pre["had_together_today"])
        had_accident_today = bool(pre["had_accident_today"])
    else:
        had_together_today = False
        had_accident_today = False
        if world is not None:
            for e in world.entries(date_text):
                if _real_stop(e):
                    continue
                orig = e.get("origin")
                if isinstance(orig, dict):
                    if orig.get("kind") == "together":
                        had_together_today = True
                    elif orig.get("kind") == "accident":
                        had_accident_today = True
        if base_seed.get("together"):
            had_together_today = True

    pre_rows = pre.get("rows_cache") if pre is not None else None

    def _rows(cache_key, pool_items, who_name: str, use_work: bool):
        if pre_rows is not None and cache_key in pre_rows:
            return pre_rows[cache_key]
        res = rows_for(pool_items, who_name, home, work=use_work, ctx=ctx)
        if pre_rows is not None:
            pre_rows[cache_key] = res
        return res

    together: list[str] = []
    all_mvs = _mood_views_for_eval("", ctx)
    both_mood_active = any(str(mv.get("code") or "") in ("1u_both", "2u_both", "3_both") for mv in all_mvs)
    if len(labels) >= 2:
        if not night and (not had_together_today or both_mood_active):
            both: dict = {}
            for bot in labels:
                for k, d in seen[bot].items():
                    both[k] = min(d, both.get(k, d))
            cand_tog = _rows(("together_day", id(ctx)), pools["together"], "", True)
            together = _pick_cooled(
                cand_tog, both, TOGETHER_PICK, rng, groups,
                offered=(offered or {}).get("together"), buckets=buckets,
            )
            for bot in labels:
                for t in together:
                    seen[bot][cool_key(t, groups)] = 0
        elif night:
            # 夜间放开室内静态双人候选（outdoor=False），让晚饭后也有伴可玩
            banished_any = bool((ctx or {}).get("banished_bots"))
            if not banished_any:
                both = {}
                for bot in labels:
                    for k, d in seen[bot].items():
                        both[k] = min(d, both.get(k, d))
                indoor_tog_pool = pre["indoor_tog_pool"] if pre is not None else [
                    r for r in pools["together"] if isinstance(r, dict) and not r.get("outdoor")
                ]
                cand_tog = _rows(("together_night", id(ctx)), indoor_tog_pool, "", True)
                together = _pick_cooled(
                    cand_tog, both, TOGETHER_PICK, rng, groups,
                    offered=(offered or {}).get("together"), buckets=buckets,
                )
                for bot in labels:
                    for t in together:
                        seen[bot][cool_key(t, groups)] = 0

    def _draw_slot(
        pool_items: list,
        bot: str,
        name: str,
        count: int,
        use_work: bool,
        local_seen: dict,
        off_bot: dict | None,
        shared_keys: set,
        table: dict | None = None,
        can_foil: bool = False,
        cache_tag: str = "",
    ) -> list[str]:
        avail = _rows((cache_tag, bot, name, use_work, id(ctx)), pool_items, name, use_work) if cache_tag else rows_for(pool_items, name, home, work=use_work, ctx=ctx)
        picked = _pick_cooled(
            avail, local_seen, count, rng, groups, table,
            offered=off_bot, exclude_keys=shared_keys, buckets=buckets,
        )
        if can_foil and foil_window_enabled and not window_foiled:
            raw_foil = foil_rows_for(pool_items, name, home, work=use_work, ctx=ctx, groups=groups)
            eligible_foil = {}
            for t, (fw, why) in raw_foil.items():
                ck = cool_key(t, groups)
                if ck in foiled_groups_today or ck in shared_keys:
                    continue
                if ago_today.get(bot, {}).get(ck) == 0:
                    continue
                eligible_foil[t] = (fw, why)
            if eligible_foil:
                foil_pick = _pick_cooled(
                    [(t, fw) for t, (fw, _w) in eligible_foil.items()],
                    dict(local_seen), 1, rng, groups, table, offered=off_bot, exclude_keys=shared_keys, buckets=buckets,
                )
                if foil_pick:
                    ft = foil_pick[0]
                    ck = cool_key(ft, groups)
                    window_foiled.append({
                        "bot": bot,
                        "want": ft,
                        "why": eligible_foil[ft][1],
                        "group": ck,
                    })
                    foiled_groups_today.add(ck)
                    shared_keys.add(ck)
        return picked

    twists, night_twists, pastimes, idles, night_idles = {}, {}, {}, {}, {}
    # 交替轮转先抽顺序，确保长期两人在共享冷却/同窗避让上完全公平
    bot_items = list(labels.items())
    if len(bot_items) >= 2 and (flat_start.toordinal() + flat_start.hour) % 2 == 1:
        bot_items = list(reversed(bot_items))

    shared_window_keys: set[str] = {cool_key(t, groups) for t in together}
    for bot, name in bot_items:
        local_seen = dict(seen[bot])
        for sk in shared_window_keys:
            local_seen[sk] = 0
        off_bot = (offered or {}).get(bot) if isinstance(offered, dict) else None
        bot_mvs = _mood_views_for_eval(name, ctx) or _mood_views_for_eval(bot, ctx)
        ban_pastime_idle = any(bool(mv.get("block_playful_pool")) for mv in bot_mvs)
        if night:
            twists[bot] = []
            has_mood_code = any(str(mv.get("code") or "").strip() for mv in bot_mvs)
            night_pool = pools["night_twists"]
            if has_mood_code:
                night_texts = {x.get("text") for x in night_pool if isinstance(x, dict)}
                extra_mood_rows = [
                    x for x in (pools.get("twists") or [])
                    if isinstance(x, dict) and _item_mood_states(x) and not x.get("outdoor") and x.get("text") not in night_texts
                ]
                if extra_mood_rows:
                    night_pool = list(night_pool) + extra_mood_rows
            night_twists[bot] = _draw_slot(
                night_pool, bot, name, NIGHT_PICK, False, local_seen, off_bot, shared_window_keys,
                can_foil=True, cache_tag=("night_twists_m" if has_mood_code else "night_twists"),
            )
            idles[bot] = []
            night_idle_pool = (
                [r for r in pools["night_idles"] if isinstance(r, dict) and not r.get("outdoor")]
                if ban_pastime_idle else pools["night_idles"]
            )
            night_idles[bot] = _pick_cooled(
                _rows(("night_idles_b" if ban_pastime_idle else "night_idles", bot, name, True, id(ctx)), night_idle_pool, name, True),
                local_seen, NIGHT_IDLE_PICK, rng, groups, PASTIME_COOLDOWN,
                offered=off_bot, exclude_keys=shared_window_keys, buckets=buckets,
            )
            if ban_pastime_idle and not night_idles[bot]:
                night_idles[bot] = ["在船舱里安安静静坐着歇神，听船外风声"]
        else:
            twists[bot] = _draw_slot(
                pools["twists"], bot, name, DAY_PICK, True, local_seen, off_bot, shared_window_keys,
                can_foil=True, cache_tag="twists",
            )
            night_twists[bot] = []
            day_idle_pool = (
                [r for r in pools["idles"] if isinstance(r, dict) and not r.get("outdoor")]
                if ban_pastime_idle else pools["idles"]
            )
            idles[bot] = _pick_cooled(
                _rows(("idles_b" if ban_pastime_idle else "idles", bot, name, True, id(ctx)), day_idle_pool, name, True),
                local_seen, IDLE_PICK, rng, groups, PASTIME_COOLDOWN,
                offered=off_bot, exclude_keys=shared_window_keys, buckets=buckets,
            )
            if ban_pastime_idle and not idles[bot]:
                idles[bot] = ["在船舱里安安静静坐着歇神，等缓过劲来"]
            night_idles[bot] = []
        pastimes[bot] = [] if ban_pastime_idle else _draw_slot(
            pools["pastimes"], bot, name, PASTIME_PICK, False, local_seen, off_bot, shared_window_keys,
            table=PASTIME_COOLDOWN, can_foil=False, cache_tag="pastimes",
        )
        # 同窗双人避让：前一人刚抽到的条目/同组，后一人同窗不再撞车
        for picked_list in (twists[bot], night_twists[bot], pastimes[bot], idles[bot], night_idles[bot]):
            for t in picked_list:
                shared_window_keys.add(cool_key(t, groups))

    accident = ""
    if not night and not had_accident_today:
        existing_acc = str(base_seed.get("accident") or "").strip()
        if existing_acc and _accident_allowed(existing_acc, home, ctx):
            accident = existing_acc
        elif rng.random() < WINDOW_ACCIDENT_CHANCE:
            if pre is not None and "here_acc" in pre:
                here_acc = pre["here_acc"]
                used_acc = pre["used_acc"]
            else:
                here_acc = [a for a in ACCIDENTS if _accident_allowed(a, home, ctx)]
                used_acc = _used_history_values(history, date_text, "accident", ACCIDENT_LOOKBACK, world=world)
                if pre is not None:
                    pre["here_acc"] = here_acc
                    pre["used_acc"] = used_acc
            picked_acc = _pick(here_acc, used_acc, 1, rng)
            accident = picked_acc[0] if picked_acc else ""

    all_when = pre["all_when"] if pre is not None else when_map(pools)
    picked_texts: set[str] = set()
    for items in (*twists.values(), *night_twists.values(), *pastimes.values(), *idles.values(), *night_idles.values(), together):
        picked_texts.update(items)
    wx_hints: dict[str, str] = {}
    if isinstance(ctx, dict) and ctx.get("win_hour_ctxs"):
        if pre is not None and "item_by_text" in pre:
            item_by_text = pre["item_by_text"]
            for t in picked_texts:
                item = item_by_text.get(t)
                if item is not None:
                    hint = format_wx_window_hint(item, ctx)
                    if hint:
                        wx_hints[t] = hint
        else:
            for kind in POOL_KINDS:
                for item in pools.get(kind) or []:
                    t = item.get("text") or ""
                    if t in picked_texts and t not in wx_hints:
                        hint = format_wx_window_hint(item, ctx)
                        if hint:
                            wx_hints[t] = hint
    return {
        "weather": base_seed.get("weather") or "",
        "tone": base_seed.get("tone") or (ctx or {}).get("tone") or "",
        "moods": dict(base_seed.get("moods") or {}),
        "meals": base_seed.get("meals"),
        "twists": twists,
        "night_twists": night_twists,
        "together": together,
        "pastimes": pastimes,
        "idles": idles,
        "night_idles": night_idles,
        "accident": accident,
        "foiled": window_foiled,
        "wx_hints": wx_hints,
        "when": {
            t: w for t, w in all_when.items()
            if t in picked_texts and any(t in items for items in (*twists.values(), *night_twists.values(), together))
        },
    }


def draw_seed(
    date_text: str,
    labels: dict | None = None,
    history: dict | None = None,
    prev_weather: str = "",
    rng: random.Random | None = None,
    pools: dict | None = None,
    meals_rng: random.Random | None = None,
    home: str = "",
    ctx: dict | None = None,
    world=None,
) -> dict:
    """兼容接口：一口气生成天气 + 当窗候选（供测试或无实时世界线时调用）。"""
    rng = rng or random.Random()
    history = history or {}
    labels = labels or {}
    base = init_day_seed(
        date_text, labels=labels, history=history, prev_weather=prev_weather,
        rng=rng, meals_rng=meals_rng, home=home,
    )
    if ctx is None and base.get("weather"):
        day_dt = datetime.datetime.fromisoformat(str(date_text)[:10]).replace(hour=10)
        ctx = build_live_context(start=day_dt, end=day_dt + datetime.timedelta(hours=4), home=home,
                                 weather_of=lambda _d: base["weather"], tone=base["tone"], world=world)
    day_win = draw_window(
        date_text, start=datetime.datetime.fromisoformat(str(date_text)[:10]).replace(hour=10),
        labels=labels, pools=pools, seed=base, history=history, world=world, ctx=ctx, rng=rng, home=home, night=False,
    )
    night_dt = datetime.datetime.fromisoformat(str(date_text)[:10]).replace(hour=20)
    night_ctx = build_live_context(start=night_dt, end=night_dt + datetime.timedelta(hours=3), home=home,
                                   weather_of=lambda _d: base["weather"], tone=base["tone"], world=world) if base.get("weather") else ctx
    night_win = draw_window(
        date_text, start=night_dt, labels=labels, pools=pools, seed=base, history=history,
        world=world, ctx=night_ctx, rng=rng, home=home, night=True,
    )
    all_when = when_map(normalize_pools(pools) if pools is not None else default_pools())
    twists = day_win["twists"]
    night_twists = night_win["night_twists"]
    together = day_win["together"]
    return {
        **base,
        "twists": twists,
        "night_twists": night_twists,
        "together": together,
        "pastimes": day_win["pastimes"],
        "idles": day_win["idles"],
        "night_idles": night_win["night_idles"],
        "accident": day_win["accident"],
        "foiled": list(day_win.get("foiled") or []) + list(night_win.get("foiled") or []),
        "when": {
            t: w for t, w in all_when.items()
            if any(t in items for items in (*twists.values(), *night_twists.values(), together))
        },
    }


def pool_outlook(
    pools: dict,
    history: dict,
    date_text: str,
    labels: dict,
    sims: int = 400,
    home: str = "",
    ctx: dict | None = None,
    world=None,
    night_ctx: dict | None = None,
) -> dict:
    """给网页看的实时权重与下一轮抽中概率：结合此刻真实天气、库存、补给船与真实世界线冷却。"""
    pools = normalize_pools(pools)
    groups = group_map(pools)
    buckets = bucket_map(pools)
    all_when = when_map(pools)
    day = datetime.date.fromisoformat(str(date_text))
    nxt = (day + datetime.timedelta(days=1)).isoformat()
    history = history or {}
    now_dt = (ctx or {}).get("start") if isinstance(ctx, dict) and isinstance(ctx.get("start"), datetime.datetime) else datetime.datetime.combine(day, datetime.time(12, 0))
    day_ctx = ctx
    if night_ctx is None:
        night_ctx = ctx

    counts = {bot: {kind: collections.Counter() for kind in POOL_KINDS} for bot in labels}
    rng = random.Random("pool_outlook:" + str(date_text) + ":" + now_dt.strftime("%H"))
    seed_today = history.get(str(date_text)) if isinstance(history.get(str(date_text)), dict) else {}

    from .world import real_stop as _real_stop

    seen = {bot: last_drawn(history, str(date_text), bot, groups, world=world) for bot in labels}
    ago = {bot: drawn_days(history, str(date_text), bot, groups, world=world) for bot in labels}
    had_together_today = bool(seed_today.get("together"))
    had_accident_today = False
    if world is not None:
        for e in world.entries(str(date_text)):
            if _real_stop(e):
                continue
            orig = e.get("origin")
            if isinstance(orig, dict):
                if orig.get("kind") == "together":
                    had_together_today = True
                elif orig.get("kind") == "accident":
                    had_accident_today = True
    item_by_text: dict[str, dict] = {}
    for kind in POOL_KINDS:
        for item in pools.get(kind) or []:
            t = item.get("text") or ""
            if t and t not in item_by_text:
                item_by_text[t] = item
    pre = {
        "pools": pools,
        "groups": groups,
        "buckets": buckets,
        "all_when": all_when,
        "seen": seen,
        "ago_today": ago,
        "had_together_today": had_together_today,
        "had_accident_today": had_accident_today,
        "indoor_tog_pool": [r for r in pools["together"] if isinstance(r, dict) and not r.get("outdoor")],
        "item_by_text": item_by_text,
        "rows_cache": {},
    }

    day_start_dt = now_dt.replace(hour=12 if now_dt.hour >= 18 else now_dt.hour)
    night_start_dt = now_dt.replace(hour=20)
    for _ in range(max(1, int(sims))):
        w_day = draw_window(
            str(date_text), start=day_start_dt,
            labels=labels, pools=pools, seed=seed_today, history=history, world=world, ctx=day_ctx, rng=rng, home=home,
            night=False, allow_foil=False, _precomputed=pre,
        )
        w_night = draw_window(
            str(date_text), start=night_start_dt,
            labels=labels, pools=pools, seed=seed_today, history=history, world=world, ctx=night_ctx, rng=rng, home=home,
            night=True, allow_foil=False, _precomputed=pre,
        )
        for bot in labels:
            counts[bot]["twists"].update(w_day["twists"].get(bot) or [])
            counts[bot]["pastimes"].update(w_day["pastimes"].get(bot) or [])
            counts[bot]["idles"].update(w_day["idles"].get(bot) or [])
            counts[bot]["night_twists"].update(w_night["night_twists"].get(bot) or [])
            counts[bot]["night_idles"].update(w_night["night_idles"].get(bot) or [])
            counts[bot]["together"].update(w_day["together"])

    both: dict = {}
    for bot in labels:
        for key, days in seen[bot].items():
            both[key] = min(days, both.get(key, days))
    own = {bot: drawn_days(history, date_text, bot, exact=True, world=world) for bot in labels}
    record = seed_today
    out = {}
    for bot, name in labels.items():
        rows_by_kind, today = {}, {}
        for kind in POOL_KINDS:
            shared = kind == "together"
            who = "" if shared else name
            use_work = kind not in ("pastimes", "night_twists")
            cur_ctx = night_ctx if kind in ("night_twists", "night_idles") else day_ctx
            live = rows_for(pools[kind], who, home, work=use_work, ctx=cur_ctx)
            size = collections.Counter(cool_key(t, groups) for t, _w in live)
            cool = both if shared else seen[bot]
            table = PASTIME_COOLDOWN if kind in ("pastimes", "idles", "night_idles") else None
            rows = []
            for i, item in enumerate(pools[kind]):
                text = item["text"]
                key = cool_key(text, groups)
                base, live_w, gates, notes = _eval_gates(item, who, home, cur_ctx)
                blocked = next((msg for _c, _k, msg in gates if msg), "") if gates else ""
                boost_note = "；".join(notes)
                factor = cool_factor(cool.get(key), table) if base > 0 else 0.0
                now_w = 0.0 if gates else (live_w * factor)
                eff_factor = (now_w / base) if base > 0 else 0.0
                days = [ago[b].get(key) for b in labels] if shared or key in SHARED_GROUPS else [ago[bot].get(key)]
                days = [d for d in days if d is not None]
                mine = [own[b].get(text) for b in labels] if shared else [own[bot].get(text)]
                mine = [d for d in mine if d is not None]
                rows.append({
                    "i": i,
                    "base": round(base, 3),
                    "factor": round(eff_factor, 3),
                    "cool": round(factor, 3),
                    "now": round(now_w, 3),
                    "blocked": blocked,
                    "boost": boost_note,
                    "split": size.get(key, 0) if now_w > 0 else 0,
                    "days": min(days) if days else None,
                    "own": bool(days) and bool(mine) and min(mine) == min(days),
                    "chance": round(counts[bot][kind][text] / max(1, int(sims)), 4),
                })
            rows_by_kind[kind] = rows
            value = record.get(kind)
            if isinstance(value, dict):
                today[kind] = list(value.get(bot) or [])
            else:
                today[kind] = list(value) if isinstance(value, list) else []
        out[bot] = {"rows": rows_by_kind, "today": today}
    return {"date": nxt, "sims": int(sims), "bots": out}


class SeedLog:
    """每日天象与当日实际发生过的插曲记录（``daily_seeds.json``）。"""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self._cache: tuple[int, dict] | None = None

    def load(self) -> dict:
        if not self.path.exists():
            self._cache = None
            return {}
        version = self.path.stat().st_mtime_ns
        if self._cache is not None and self._cache[0] == version:
            return self._cache[1]
        data = jsonio.load(self.path, {}, strict=True)
        data = data if isinstance(data, dict) else {}
        self._cache = (version, data)
        return data

    def save(self, date_text: str, seed: dict) -> None:
        data = self.load()
        old = data.get(date_text) if isinstance(data.get(date_text), dict) else {}
        record = dict(seed)
        record["moods"] = {**(old.get("moods") or {}), **(seed.get("moods") or {})}
        data[date_text] = record
        data = {day: data[day] for day in sorted(data)[-SEED_KEEP_DAYS:]}
        jsonio.save(self.path, data, indent=1)
        self._cache = (self.path.stat().st_mtime_ns, data)

    def record_used(
        self,
        date_text: str,
        written_by_bot: dict,
        pools: dict | None = None,
        foiled: list | None = None,
    ) -> bool:
        """把本轮补写实际落盘采用的插曲/消遣/闲置/意外及受阻转折追加记入当天 daily_seeds.json。"""
        data = self.load()
        cur = data.get(date_text)
        if not isinstance(cur, dict):
            return False
        record = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v) for k, v in cur.items()}
        changed = False
        kind_map = {
            "twist": "twists",
            "night_twist": "night_twists",
            "pastime": "pastimes",
            "idle": "idles",
            "night_idle": "night_idles",
        }
        norm_p = normalize_pools(pools) if pools is not None else default_pools()
        all_when = when_map(norm_p)
        groups = group_map(norm_p)
        when_dict = dict(record.get("when") or {})
        for bot, entries in (written_by_bot or {}).items():
            for e in entries or []:
                orig = e.get("origin") if isinstance(e, dict) else None
                if not isinstance(orig, dict):
                    continue
                okind = str(orig.get("kind") or "")
                otext = str(orig.get("text") or "").strip()
                if not otext:
                    continue
                if okind == "together":
                    lst = list(record.get("together") or [])
                    if otext not in lst:
                        lst.append(otext)
                        record["together"] = lst
                        if otext in all_when:
                            when_dict[otext] = all_when[otext]
                        changed = True
                elif okind == "accident":
                    if not record.get("accident"):
                        record["accident"] = otext
                        changed = True
                elif okind in kind_map:
                    field = kind_map[okind]
                    bucket = dict(record.get(field) or {}) if isinstance(record.get(field), dict) else {}
                    lst = list(bucket.get(bot) or [])
                    if otext not in lst:
                        lst.append(otext)
                        bucket[bot] = lst
                        record[field] = bucket
                        if otext in all_when:
                            when_dict[otext] = all_when[otext]
                        changed = True
        if foiled:
            f_list = [x for x in (record.get("foiled") or []) if isinstance(x, dict)]
            seen_grps = {str(x.get("group") or cool_key(x.get("want") or "", groups)) for x in f_list}
            used_foiled_by_bot = {
                b: {
                    str((e.get("origin") or {}).get("text") or "").strip()
                    for e in (entries or [])
                    if isinstance(e, dict) and isinstance(e.get("origin"), dict) and e["origin"].get("kind") == "foiled"
                }
                for b, entries in (written_by_bot or {}).items()
            }
            for f_item in foiled:
                if not isinstance(f_item, dict):
                    continue
                f_bot = str(f_item.get("bot") or "")
                want_txt = str(f_item.get("want") or "")
                if f_bot and want_txt not in used_foiled_by_bot.get(f_bot, set()):
                    continue
                grp = str(f_item.get("group") or cool_key(want_txt, groups))
                if grp and grp not in seen_grps:
                    f_list.append({
                        "bot": f_bot,
                        "want": want_txt,
                        "why": str(f_item.get("why") or ""),
                        "group": grp,
                    })
                    seen_grps.add(grp)
                    changed = True
            record["foiled"] = f_list
        if changed:
            record["when"] = when_dict
            data[date_text] = record
            data = {day: data[day] for day in sorted(data)[-SEED_KEEP_DAYS:]}
            jsonio.save(self.path, data, indent=1)
            self._cache = (self.path.stat().st_mtime_ns, data)
        return changed
