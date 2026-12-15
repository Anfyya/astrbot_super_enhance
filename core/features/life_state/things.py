"""家里的吃的与物件（存货）：每件一个编号，从买回来、收到或做好那一刻起记下每一步，吃完了也留着。

- 编号 w1、w2……（食物 cat=food）与 p1、p2……（物件 cat=item）由程序发，只增不减，条目永远不删；
  「没了」只是最后一步（吃完了 / 用完了 / 丢了 / 坏了扔了 / 送人了 / 记错了）。
- 凡 kind 命中 food.KINDS 的条目自动归为 cat="food"；按量记的物资采取尽力扣减，同时间窗重复扣减自动吸收。
- 单条物品变化遇到无效 ID、已吃完物品、私密越权或空动作等小瑕疵时静默跳过或局部修正，不阻断世界线。
"""

from __future__ import annotations

import bisect
import copy
import datetime
import functools
import hashlib
import json
import re
import threading
from collections import Counter, OrderedDict
from pathlib import Path

from astrbot.api import logger

from ...common import jsonio
from . import weather as weather_mod
from . import weathering
from .food import (
    ACID_PICKLE_WORDS, ASH_SAND_WORDS, DEFAULT_KEEP, DEFAULT_SHIFT, DEFAULT_SPOT, DEFAULT_STATE,
    KEEPS, KINDS, LIGHT_SALT_WORDS, MONTH_TEMP, OIL_SEAL_WORDS, PROCESS_STEPS, SALT_WORDS,
    SLICE_MINUTES, SPOTS, STATES, SUGAR_PRESERVE_WORDS, VAGUE_PLACE, WEATHER_SHIFT,
    SpaceIndex, month_temp, norm_keep, norm_spot, norm_state, room_temp, simulate,
    split_keep, spots_for, weather_kind, weather_shift,
)
from .world import (
    clean_steps, clean_text, fmt_time, is_sleep as _world_is_sleep,
    parse_time, real_stop, step_finished_at, stove_active_in_entry,
)

FILE_NAME = "things.json"


def _wmap(groups: tuple[tuple[str, tuple[str, ...]], ...]) -> tuple[tuple[str, str], ...]:
    return tuple((w, tgt) for tgt, words in groups for w in words)


_WARNED_CLASH: set = set()
CAT_FOOD, CAT_ITEM, DEFAULT_KIND = "food", "item", "别的吃的"
ID_PREFIX, SEQ_KEY = {CAT_FOOD: "w", CAT_ITEM: "p"}, {CAT_FOOD: "seq", CAT_ITEM: "seq_item"}

KIND_WORDS = _wmap((
    ("茶汤鲜饮", ("茶", "饮")), ("腊肉腊肠咸鱼", ("一夜干", "鱼干", "虾干", "咸鱼", "腊")),
    ("生内脏", ("内脏", "鱼杂")), ("生鱼虾水产", ("水产", "海鲜", "鲜鱼", "活鱼", "蟹", "蛤", "螺")),
    ("生肉禽肉", ("生肉", "禽肉")), ("熟肉卤味", ("卤", "熟肉")), ("禽蛋类", ("蛋",)),
    ("鲜水豆腐", ("豆腐",)), ("豆干千张", ("豆干",)), ("鲜豆浆豆芽", ("豆芽", "豆浆")),
    ("熟汤羹粥", ("汤", "粥", "羹")), ("熟饭熟面", ("饭",)), ("干货调料粮食", ("面条",)),
    ("熟饭熟面", ("熟面",)), ("熟菜炒菜", ("炒菜", "熟菜")),
    ("腌菜酱菜泡菜", ("果酱", "糖渍", "蜜渍", "醋泡", "醋渍", "酱渍", "腌菜", "酱菜", "泡菜", "咸菜")),
    ("干货调料粮食", ("葱油", "辣油", "干货", "调料", "粮食", "罐头")),
))

START_STEPS = ("买回来", "收到", "换回来", "捡到", "做好了", "原来就有")
MID_STEPS = ("挪地方", "切开了", "用掉一部分", "开吃", "吃了一部分", "清点", "热了一下") + PROCESS_STEPS
END_STEPS = ("用完了", "吃完了", "卖了", "换出去了", "丢了", "坏了扔了", "送人了", "记错了")
USE_STEPS, STEPS = ("用掉一部分", "用完了"), START_STEPS + MID_STEPS + END_STEPS
KEEP_LEFT_STEPS = ("挪地方", "切开了", "开吃", "热了一下") + PROCESS_STEPS
STEP_WORDS = _wmap((
    ("热了一下", ("热了", "热一热", "热一下", "回锅", "复热", "烧开")), ("轻腌", ("轻腌", "暴腌", "抹盐", "撒盐", "擦盐")),
    ("重盐腌", ("重盐腌", "重盐", "盐渍")), ("糖渍", ("糖渍", "蜜渍", "做果酱", "熬果酱")),
    ("醋泡", ("醋泡", "醋渍")), ("酱渍", ("酱渍", "酱油渍", "酱油泡", "糟卤")), ("油封", ("油封", "油浸")),
    ("灰沙埋", ("灰沙埋", "埋进", "埋在")), ("炉烘", ("炉烘", "烘干", "烘着", "炉边烘", "烟管旁烘")),
    ("晒上了", ("风干", "晾干", "晒")), ("熏上了", ("熏",)), ("腌上了", ("腌",)),
    ("原来就有", ("原来", "本来", "一直有")), ("清点", ("清点", "盘点")), ("记错了", ("记错",)),
    ("用完了", ("用完", "用光")), ("吃完了", ("吃完", "吃光")), ("卖了", ("卖了", "卖出", "卖掉", "变卖", "寄卖")),
    ("换出去了", ("换出去", "换出", "换掉", "换走", "换给", "抵账")), ("换回来", ("换回来", "换回", "换来", "换到")),
    ("坏了扔了", ("坏了",)), ("丢了", ("扔", "倒掉", "丢")), ("收到", ("送来", "送的", "被送")),
    ("送人了", ("送人", "送给", "送出去")), ("买回来", ("买",)), ("捡到", ("捡到", "捡来", "捡回", "拾到", "拾回", "捞到", "捞起")),
    ("收到", ("收下", "收到", "收到了")), ("做好了", ("做好", "做了", "煮好", "烤好", "蒸好")),
    ("挪地方", ("挪", "搬", "放进", "放在", "放回", "放到", "放入", "搁", "挂", "变了样")),
    ("切开了", ("切开", "切了", "切好", "切块", "切片", "切丝", "剖开", "剥开", "削皮")),
    ("开吃", ("开吃", "开动", "开始吃", "正在吃", "开始喝", "正在喝")),
    ("用掉一部分", ("用掉", "用了")), ("吃了一部分", ("吃掉", "吃了")),
))

ITEM_START_STEPS = ("买回来", "收到", "换回来", "捡到", "开始做", "做好了", "原来就有")
ITEM_MID_STEPS = ("挪地方", "交给", "用了", "做了一截", "做好了", "变了样", "清点", "收进", "取出")
ITEM_END_STEPS = ("卖了", "换出去了", "送人了", "丢了", "坏了扔了", "用完了", "记错了")
ITEM_STEPS = tuple(dict.fromkeys(ITEM_START_STEPS + ITEM_MID_STEPS + ITEM_END_STEPS))
ITEM_STEP_WORDS = _wmap((
    ("记错了", ("记错",)), ("清点", ("清点", "盘点")), ("用完了", ("用完", "用光")), ("坏了扔了", ("坏了扔",)), ("丢了", ("扔", "丢")),
    ("卖了", ("卖了", "卖出", "卖掉", "变卖", "寄卖")), ("换出去了", ("换出去", "换出", "换掉", "换走", "换给", "抵账")),
    ("换回来", ("换回来", "换回", "换来", "换到")), ("送人了", ("送人", "送给", "送出去")), ("收到", ("送来", "送的", "赢")),
    ("原来就有", ("原来", "本来", "一直有")), ("捡到", ("捡到", "捡来", "捡回", "拾到", "拾回", "捞到", "捞起")),
    ("开始做", ("起头", "开始", "动手")), ("做好了", ("做完", "做好", "织好", "缝好", "剪好", "画好", "写好", "完工")),
    ("做了一截", ("一截", "接着", "织了", "缝了")), ("变了样", ("修", "补", "洗", "晾", "晒", "擦", "弄脏", "坏", "改")),
    ("收进", ("收进", "夹进", "装进")), ("取出", ("取出", "拿出", "拿出来")), ("挪地方", ("收起", "收好")),
    ("买回来", ("买",)), ("收到", ("收到", "收到了", "收下")), ("挪地方", ("挪", "搬", "放进", "放在", "放回", "放到", "放入", "搁", "挂", "压")),
    ("交给", ("交给", "交到", "递给", "拿给", "给了")), ("用了", ("用掉", "用了", "使用")),
))

MEASURED_KINDS = ("干货调料粮食",)
STAPLES = (
    (("淀粉", "生粉"), "克", 400, 10), (("香油", "麻油"), "毫升", 250, 3), (("酱油", "生抽", "老抽"), "毫升", 500, 10),
    (("蚝油",), "毫升", 500, 10), (("料酒", "米酒", "黄酒"), "毫升", 500, 10), (("米醋", "陈醋", "香醋", "白醋", "黑醋", "果醋", "食醋"), "毫升", 500, 10),
    (("食用油", "植物油", "花生油", "菜籽油", "玉米油", "大豆油", "橄榄油", "调和油", "色拉油", "葵花籽油", "猪油", "牛油", "米糠油", "茶油"), "毫升", 1800, 20),
    (("豆瓣",), "克", 500, 15), (("豆豉",), "克", 200, 10), (("味噌",), "克", 500, 25), (("椒盐",), "克", 100, 3), (("花椒",), "克", 100, 2),
    (("干辣椒", "辣椒粉", "辣椒面", "辣椒碎", "朝天椒", "小米椒"), "克", 100, 5), (("芝麻",), "克", 200, 10),
    (("食盐", "海盐", "精盐", "粗盐", "岩盐", "细盐", "食用盐", "井盐", "湖盐"), "克", 500, 3),
    (("白糖", "红糖", "冰糖", "绵白糖", "砂糖", "黄糖", "黑糖", "蔗糖", "蜂蜜", "麦芽糖"), "克", 500, 5),
    (("面条", "挂面", "拉面", "乌冬", "荞麦面", "手擀面", "细面", "阳春面", "意面"), "克", 1000, 200),
    (("面粉", "白面", "小麦粉", "全麦粉", "高筋粉", "中筋粉", "低筋粉", "玉米面", "粗面粉"), "克", 2500, 250), (("糯米",), "克", 2500, 200),
    (("大米", "白米", "糙米", "粳米", "籼米", "小米", "黑米", "紫米", "红米", "香米", "珍珠米", "东北米", "长粒米", "丝苗米"), "克", 5000, 250),
    (("香菇", "蘑菇"), "克", 250, 20), (("木耳",), "克", 200, 10), (("笋干",), "克", 250, 50),
    (("海带", "昆布"), "克", 250, 20), (("裙带菜",), "克", 100, 5), (("紫菜",), "克", 50, 5),
    (("茶叶", "绿茶", "红茶", "乌龙茶", "麦茶", "玄米茶", "煎茶", "焙茶", "抹茶", "花茶", "菊花茶", "普洱", "铁观音"), "克", 250, 5),
    (("萝卜干", "干萝卜", "白萝卜干"), "克", 1500, 50),
)
_OIL_EXCL = ("酱油", "生抽", "老抽", "蚝油", "香油", "麻油", "红油", "葱油", "辣油", "油辣椒", "辣椒油",
             "花椒油", "藤椒油", "奶油", "黄油", "煤油", "柴油", "机油", "油浸", "油封", "油条", "油饼", "油炸", "油泼", "油酥")
_STAPLE_TAIL_RULES = (
    ("醋", ("瓶醋", "罐醋", "壶醋", "袋醋", "醋"), ("醋拌", "醋泡", "醋渍", "糖醋", "醋溜"), ("毫升", 500, 10)),
    ("油", ("瓶油", "罐油", "桶油", "壶油", "用油", "炒菜油"), _OIL_EXCL, ("毫升", 1800, 20)),
    ("盐", ("包盐", "袋盐", "罐盐", "瓶盐", "盐"), ("椒盐", "盐烤", "咸", "盐水", "盐焗", "盐渍"), ("克", 500, 3)),
    ("糖", ("包糖", "袋糖", "罐糖", "瓶糖", "盒糖", "糖"), ("糖果", "奶糖", "喜糖", "棒棒糖", "糖水", "糖醋", "糖渍", "冰糖葫芦", "糖霜", "焦糖"), ("克", 500, 5)),
    ("面", ("袋面", "包面", "斤面", "面"), ("方便面", "泡面", "拌面", "炒面", "汤面", "干脆面"), ("克", 2500, 250)),
    ("米", ("袋米", "包米", "罐米", "斤米", "米"), ("玉米", "虾米", "米酒", "米醋", "米粉", "米线", "米糕", "米饭", "米粥", "爆米花"), ("克", 5000, 250)),
    ("茶", ("茶",), ("奶茶", "茶泡饭", "茶碗蒸", "茶叶蛋", "茶点"), ("克", 250, 5)),
)
_STAPLE_TAG_FALLBACK = {
    "edible_oil": (("干货调料粮食", DEFAULT_KIND), ("油",), _OIL_EXCL + ("芝麻油", "小磨香油", "葱油饼")),
    "sugar": (("干货调料粮食",), ("糖", "蜜"), ("糖果", "奶糖", "喜糖", "棒棒糖", "糖水", "糖醋", "糖渍")),
    "vinegar": (("干货调料粮食",), ("醋",), ("醋拌", "醋泡", "醋渍", "糖醋")),
    "soy": (("干货调料粮食",), ("酱油", "生抽", "老抽"), ("酱油渍", "酱油泡", "酱油蛋")),
    "salt": (("干货调料粮食",), ("盐",), ("椒盐", "盐烤", "咸")),
}
MEASURED_DEFAULT = {"干货调料粮食": ("克", 500, 10), "腌菜酱菜泡菜": ("克", 1000, 50)}
LOW_SHARE, LOW_USES, LOW_CAP, LOW_LEFT_SHARE = 0.15, 4, 0.3, 0.25

_CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "俩": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNITS, _LEAD_FRACTION = {"十": 10, "百": 100, "千": 1000}, {"大半": 0.7, "多半": 0.65, "小半": 0.3, "一半": 0.5, "半": 0.5}
_AMOUNT_UNITS = {
    "千克": (1000, "克"), "公斤": (1000, "克"), "kg": (1000, "克"), "克": (1, "克"), "g": (1, "克"),
    "斤": (500, "克"), "两": (50, "克"), "毫升": (1, "毫升"), "ml": (1, "毫升"), "升": (1000, "毫升"), "l": (1000, "毫升"),
    "大勺": (15, ""), "汤勺": (15, ""), "汤匙": (15, ""), "小勺": (5, ""), "茶匙": (5, ""), "小匙": (5, ""), "勺": (15, ""), "撮": (1, ""), "杯": (200, "毫升"),
}
_RANGE_SEP_RE = re.compile(r"\s*[-~～至到]\s*")
_AMOUNT_RE = re.compile(r"(大半|多半|小半|一半|半)?(\d+(?:\.\d+)?(?:\s*[-~～至到]\s*\d+(?:\.\d+)?)?|[零〇一二两俩三四五六七八九十百千]+)?\s*(千克|公斤|kg|克|g|斤|两|毫升|ml|升|l|大勺|汤勺|汤匙|小勺|茶匙|小匙|勺|撮|杯)(半)?", re.IGNORECASE)
FRACTION_WORDS = (
    ("一小包", 0.08), ("小包", 0.1), ("一小袋", 0.08), ("小袋", 0.1), ("一小把", 0.06), ("一小撮", 0.02),
    ("见底", 0.08), ("罐底", 0.08), ("袋底", 0.08), ("瓶底", 0.08), ("一点点", 0.08), ("一丁点", 0.08), ("少许", 0.08),
    ("没剩多少", 0.1), ("不多了", 0.2), ("小半", 0.3), ("多半", 0.65), ("大半", 0.7), ("一半", 0.5), ("半", 0.5),
    ("快满", 0.95), ("满", 1.0), ("没开封", 1.0), ("没拆", 1.0), ("整", 1.0),
)
_PACK_RE = re.compile(r"(\d+|[一二两三四五六七八九十])\s*(袋|罐|瓶|盒|包|坛|桶|箱|缸|壶|筐)")
_COUNT_RE = re.compile(r"(\d+(?:\.\d+)?(?:\s*[-~～至到]\s*\d+(?:\.\d+)?)?|[零〇一二两俩三四五六七八九十百]+|半)\s*(个|只|颗|粒|根|块|片|条|把|捆|棵|袋|盒|瓶|罐|碗|盘|份|张|串|枚|尾|锅|盆|杯|壶|段|截|头|瓣|包|坛|桶|板|斤|两)(半)?")
STRICT_QTY_RE = re.compile(r"^\d+(?:\.\d+)?\s*(?:千克|公斤|kg|克|g|斤|两|毫升|ml|升|l|捆|袋|份|块|根|张|页|团|段|截|片|颗|粒|个|只|条|把|盒|瓶|罐|包|桶|箱|件|床|双|碗|盘|杯|壶|枚|尾|头|瓣|串|滴|勺|本|支|册|米|厘米)$", re.IGNORECASE)
STRICT_WEIGHT_QTY_RE = re.compile(r"^\d+(?:\.\d+)?\s*(?:千克|公斤|kg|克|g|斤|两)$", re.IGNORECASE)
SHARE_WORDS, PIECE_UNITS = (("一点", 0.1),), ("个", "只", "颗", "粒", "根", "块", "片", "条", "枚", "尾", "头", "瓣", "段", "截", "张")

MAX_NAME, MAX_PLACE, MAX_LEFT, MAX_ORIGIN, MAX_QUOTE, MAX_NOTE = 30, 60, 20, 60, 80, 60
MAX_LOOK, MAX_INSIDE, MAX_ITEM_STATE, MAX_ITEM_KIND, ITEM_LIST_MAX = 120, 300, 40, 10, 60
PLACE_FIELDS, MAX_PLACE_PART, MAX_BY = ("area", "at", "detail"), 16, 4
SAME_STEP_MINUTES, SAME_NEW_MINUTES, SETTLE_DAYS, SCAN_DAYS, SEG_SAME_MINUTES, LOOKAHEAD_DAYS = 20, 45, 7, 31, 30, 45
MASTER_DONE_MINUTES = 40
MASTER_UNTOUCHED_MINUTES, MASTER_UNTOUCHED_MAX_MINUTES, SOON_AT, HURRY_AT = 30, 180, 0.5, 0.8
MASTER_PLACE_RE = re.compile(r"主人·?跟前")

CHARCOAL_WORDS, CHARCOAL_EXCLUDE = ("闷炭", "木炭", "火炭", "桴炭"), ("炭笔", "炭条", "炭画", "活性炭")
CHARCOAL_PACK_GRAMS, CHARCOAL_MEAL_GRAMS, CHARCOAL_LIGHT_GRAMS, CHARCOAL_LOW_GRAMS = 500, 200, 80, 500
CHARCOAL_WINDOW_MINUTES, CHARCOAL_AUTO_SINCE, COOK_AUTO_SINCE = 50, "2026-11-16 00:00", "2026-11-16 12:30"
WOOD_KG_PER_HOUR_HARDWOOD, WOOD_KG_PER_HOUR_KINDLING, WOOD_DEFAULT_KG_PER_USE = 1.5, 2.5, 1.5
WOOD_WINDOW_MINUTES, WOOD_MANUAL_COVER_MAX_MINUTES = 50, 240.0
WOOD_KG_PER_BUNDLE, WOOD_KG_PER_HANDFUL, WOOD_FALLBACK_INIT_KG = 10.0, 1.5, 8.0
COOK_FRY_OIL_ML, COOK_LIGHT_FRY_OIL_ML, COOK_SALT_G = 15.0, 8.0, 3.0
SAVORY_COOK_KINDS, COOK_WAYS = ("熟菜炒菜", "熟汤羹粥", "熟肉卤味"), ("boil", "fry", "steam", "roast", "cold")
HOT_MEAL_KINDS = ("熟汤羹粥", "熟菜炒菜", "熟饭熟面", "熟肉卤味", "鲜肉软点心", "馒头面包主食")
COLD_FOOD_WORDS = ("凉拌", "冷盘", "生腌", "冰镇", "沙拉")
LIGHT_COOK_WORDS = ("煎蛋", "煎鸡蛋", "荷包蛋", "煮蛋", "水煮蛋", "热茶", "姜汤", "开水", "凉白开")
SCRAP_ITEM_KINDS = ("废铜", "废铁", "废金属", "废铜铁", "废旧金属", "废零件", "旧零件")
_CONSUME_OR_COUNT_STEPS = frozenset(("用了", "用掉一部分", "吃了一部分", "清点"))
_PASSIVE_AFTER_OPEN_EAT = frozenset({"挪地方", "放回", "清点", "变了样"})
MASTER_EATABLE_KINDS = frozenset(("熟饭熟面", "熟菜炒菜", "熟汤羹粥", "茶汤鲜饮", "熟肉卤味", "鲜奶乳饮", "鲜豆浆豆芽", "馒头面包主食", "鲜肉软点心", "耐放糕饼点心", "娇嫩浆果", "普通水果"))
_MASTER_BULK_RE = re.compile(r"(?:整袋|整瓶|整罐|整箱|整桶|整坛|一大袋|一大瓶|一大罐|大袋|大瓶|大罐|一袋|一瓶|一罐|一箱|一桶)")
_BLAND_OR_SWEET_SOUP = ("白粥", "白米粥", "大米粥", "清粥", "小米粥", "糙米粥", "杂粮粥", "八宝粥", "燕麦粥", "麦片粥", "玉米粥", "黑米粥", "紫米粥", "腊八粥", "稀饭", "米汤", "地瓜粥", "番薯粥", "红薯粥", "南瓜粥", "绿豆", "红豆", "银耳", "冰糖", "红糖", "姜汤", "姜茶", "蜂蜜", "梨汤", "杏仁露", "杏仁茶", "豆浆", "米糊", "藕粉", "醪糟", "芝麻糊", "米露", "花生露", "甜酒", "甜汤", "甜粥", "糖水", "桂圆", "红枣", "莲子", "百合", "雪梨", "酒酿", "汤圆")
_SAVORY_SOUP_HINTS = ("咸", "海鲜", "鱼", "虾", "蟹", "肉", "蛋", "皮蛋", "青菜", "裙带菜", "海带", "排骨", "鸡", "辣", "酸辣", "菌", "菇", "豆腐", "味噌", "萝卜")
NAME_FILLER = set("一二两三四五六七八九十几半整个只枚块根条张片串把颗粒对双份些点段截大小新旧老的了和与及跟同还又也都在里上下中买捡翻拣到来回送收做好拿给")
_PRESERVE_DENY_NOTES = {"oil": "家里食用油不足，未形成油封", "sugar": "家里糖不足，未形成糖渍", "acid": "家里醋/酱油不足，未形成酸酱渍", "salt": "家里食盐不足，未能盐腌", "ash": "家里尚无干草木灰/干沙，未形成埋藏保鲜"}
_STATE_PRESERVE_HINT = SALT_WORDS + SUGAR_PRESERVE_WORDS + ACID_PICKLE_WORDS + OIL_SEAL_WORDS + ASH_SAND_WORDS + ("重盐", "烘", "一夜干", "开封", "开口", "开盖", "打开", "盖严", "拧紧", "密封", "封严", "漏气", "吃剩")


# ---------- 基础判定、量词与统一存量回放 ----------

_STAPLE_GUARDED = (
    (("香油", "麻油"), (), ("毫升", 250, 3), False),
    (("酱油", "生抽", "老抽"), ("酱油渍", "酱油泡", "酱油蛋"), ("毫升", 500, 10), False),
    (("花椒",), ("花椒油",), ("克", 100, 2), False),
    (("干辣椒", "辣椒粉", "辣椒面", "辣椒碎", "朝天椒", "小米椒"), ("辣椒油", "油辣椒", "辣椒酱", "辣椒炒"), ("克", 100, 5), True),
    (("芝麻",), ("芝麻糊", "芝麻饼", "芝麻糖", "芝麻酱"), ("克", 200, 10), False),
)

def _match_staple(raw_name: str, kind: str) -> tuple | None:
    if kind != "干货调料粮食" or not (name := re.sub(r"\s+", "", str(raw_name or ""))):
        return None
    for keys, bads, spec, allow_chili in _STAPLE_GUARDED:
        if not any(b in name for b in bads) and ((allow_chili and name == "辣椒") or any(k in name for k in keys)):
            return spec
    for keys, unit, pack, per in STAPLES:
        if keys not in (("花椒",), ("芝麻",)) and any(k in name for k in keys):
            return unit, pack, per
    return next((spec for ex, tails, bads, spec in _STAPLE_TAIL_RULES if not any(b in name for b in bads) and (name == ex or name.endswith(tails))), None)

def is_strict_qty(value) -> bool: return bool(STRICT_QTY_RE.fullmatch(str(value or "").strip()))
def is_strict_weight_qty(value) -> bool: return bool(STRICT_WEIGHT_QTY_RE.fullmatch(str(value or "").strip()))
def norm_cat(cat, kind="") -> str: return CAT_FOOD if (kind and (kind in KINDS or re.sub(r"\s+", "", str(kind)) in KINDS)) else (CAT_ITEM if str(cat or "") == CAT_ITEM else CAT_FOOD)
def steps_of(cat: str) -> tuple: return (ITEM_START_STEPS, ITEM_MID_STEPS, ITEM_END_STEPS) if cat == CAT_ITEM else (START_STEPS, MID_STEPS, END_STEPS)
def cat_of(item: dict) -> str: return norm_cat(item.get("cat"), item.get("kind")) if isinstance(item, dict) else CAT_FOOD
def consumption_error(item: dict, stage: dict) -> str: return ""
def _place_text(value) -> str: return "·".join(p for p in (clean_text(value.get(k), MAX_PLACE_PART) for k in PLACE_FIELDS) if p) if isinstance(value, dict) else clean_text(value, MAX_PLACE)
def _pick(value, choices, words=(), default=""): return default if not (t := re.sub(r"\s+", "", str(value or ""))) else (t if t in choices else next((tgt for w, tgt in words if w in t), default))
def norm_kind(value) -> str: return _pick(value, tuple(KINDS), KIND_WORDS, default=DEFAULT_KIND)
def norm_step(value, cat: str = CAT_FOOD) -> str: return _pick(value, ITEM_STEPS, ITEM_STEP_WORDS) if cat == CAT_ITEM else _pick(value, STEPS, STEP_WORDS)
def part_of_day(moment: datetime.datetime) -> str: return next((w for top, w in ((5, "凌晨"), (8, "早上"), (11, "上午"), (13, "中午"), (17, "下午"), (19, "傍晚"), (23, "晚上")) if moment.hour < top), "半夜")
def when_text(moment: datetime.datetime, now: datetime.datetime) -> str: return moment.strftime("%m-%d") + " " + part_of_day(moment)
def _has_neg(text: str) -> bool: return any((l := text[:m.start()].rstrip()) == "" or not l[-1].isdigit() for m in re.finditer(r"-\s*\d", text))
def _num_text(value: float) -> str: v = max(0.0, float(value)); return str(int(round(v))) if v >= 10 or v == int(v) else ("%.2f" % v).rstrip("0").rstrip(".")
def fmt_amount(value: float, unit: str) -> str: u = unit or "克"; return "%s %s%s" % (_num_text(value), u, "（%s 斤）" % _num_text(value / 500) if u == "克" and value >= 500 else "")
def quantity(value): return None if _has_neg(str(value or "")) else (c[0] if (c := _counts(value)) and c[0][1] not in ("斤", "两") else parse_amount(value))
def is_sealed(item: dict) -> bool: return False if (not isinstance(item, dict) or item.get("_opened")) else (bool(exp) if (exp := _explicit_sealed(item)) is not None else bool(item.get("inside")))

def _clamp_num(val, lo: float, hi: float, *, as_int: bool = False):
    try:
        v = int(val) if as_int else float(val)
        return (min(int(hi), v) if v > lo else None) if as_int else (round(v, 1) if lo <= v <= hi else None)
    except (TypeError, ValueError):
        return None

def container_of(item: dict) -> str:
    if not isinstance(item, dict) or cat_of(item) != CAT_ITEM:
        return ""
    for st in reversed(item.get("stages") or ()):
        if isinstance(st, dict):
            w = str(st.get("what") or "")
            if w in ITEM_END_STEPS or w in ("取出", "交给") or (w == "挪地方" and (str(st.get("place") or "").strip() or str(st.get("holder") or "").strip())):
                return ""
            if w == "收进":
                return str(st.get("into") or "").strip()
    return str(item.get("container") or "").strip()

def capacity_of(item: dict) -> int:
    if not isinstance(item, dict) or cat_of(item) != CAT_ITEM:
        return 0
    return next((v for src in (*reversed(item.get("stages") or ()), item) if isinstance(src, dict) and src.get("capacity") is not None and (v := _clamp_num(src["capacity"], 0, 200, as_int=True)) is not None), 0)

def cn_number(text) -> float | None:
    if not (text := str(text or "").strip()):
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return float(text)
    section = num = 0
    for ch in text:
        if ch in _CN_DIGITS:
            num = _CN_DIGITS[ch]
        elif ch in _CN_UNITS:
            section, num = section + (num or 1) * _CN_UNITS[ch], 0
        else:
            return None
    return float(section + num)

def _num_or_range(token: str) -> float | None:
    if not (t := str(token or "").strip()):
        return None
    parts = _RANGE_SEP_RE.split(t)
    return (float(parts[0]) + float(parts[1])) / 2.0 if len(parts) == 2 and all(re.fullmatch(r"\d+(?:\.\d+)?", p.strip()) for p in parts) else cn_number(t)

@functools.lru_cache(maxsize=4096)
def _parse_amount_str(text: str) -> tuple | None:
    if not text or _has_neg(text):
        return None
    for m in _AMOUNT_RE.finditer(text):
        lead, number, unit, tail = m.groups()
        if (unit.isascii() and (not number or not number[0].isdigit() or (m.start() > 0 and text[m.start() - 1].isascii() and text[m.start() - 1].isalpha()) or (m.end() < len(text) and text[m.end()].isascii() and text[m.end()].isalpha()))) or (unit == "两" and not number and not lead):
            continue
        if number:
            if (count := _num_or_range(number)) is None:
                continue
            count += 0.5 if tail else 0.0
        else:
            count = _LEAD_FRACTION.get(lead, 0.5) if lead else 1.0
        rate, family = _AMOUNT_UNITS.get(unit.lower()) or _AMOUNT_UNITS[unit]
        return count * rate, family
    return (float(b.group(1)), "") if (b := re.fullmatch(r"(?:约|大约|还剩|剩)?\s*(\d+(?:\.\d+)?)", text)) else None

def parse_amount(value) -> tuple | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return (float(value), "") if value >= 0 else None
    return _parse_amount_str(t) if (value not in (None, "") and (t := str(value).strip())) else None

def fraction_of(text) -> float | None:
    return None if not (t := re.sub(r"\s+", "", str(text or ""))) else next((sh for w, sh in FRACTION_WORDS if w in t), cn_number(m.group(1)) if (m := _PACK_RE.search(t)) else None)

def is_scrap(item: dict) -> bool:
    if not isinstance(item, dict) or cat_of(item) != CAT_ITEM:
        return False
    if re.sub(r"\s+", "", str(item.get("kind") or "")) in SCRAP_ITEM_KINDS:
        return True
    return next((str(s["purpose"]).strip().lower() for s in reversed(item.get("stages") or ()) if isinstance(s, dict) and str(s.get("purpose") or "").strip()), str(item.get("purpose") or "").strip().lower()) == "scrap"

def _explicit_sealed(item: dict) -> bool | None:
    if not isinstance(item, dict):
        return None
    vals = [w["sealed"] for src in (item.get("weather"), *(s.get("weather") for s in (item.get("stages") or ()) if isinstance(s, dict))) if "sealed" in (w := weathering.clean_conditions(src))]
    return vals[-1] if vals else None

def is_charcoal(item: dict) -> bool:
    if not isinstance(item, dict) or cat_of(item) != CAT_ITEM or "炭" not in (raw := str(item.get("name") or "")):
        return False
    name, kind = re.sub(r"\s+", "", raw), re.sub(r"\s+", "", str(item.get("kind") or ""))
    return not (any(ex in name for ex in CHARCOAL_EXCLUDE) or kind in ("画", "文具", "书")) and any(w in name for w in CHARCOAL_WORDS)

def staple_of(item: dict) -> tuple | None:
    item = item or {}
    if is_charcoal(item):
        return "克", CHARCOAL_PACK_GRAMS, CHARCOAL_MEAL_GRAMS
    if cat_of(item) != CAT_FOOD:
        return None
    kind, first, uo = str(item.get("kind") or ""), (item.get("stages") or [{}])[0], item.get("unit")
    if not uo and kind not in MEASURED_KINDS:
        if (got := parse_amount(first.get("amount")) or parse_amount(first.get("left"))) is None or not got[1]:
            return None
        uo = got[1]
    if not uo and first and (vals := [first.get(f) for f in ("amount", "left") if str(first.get(f) or "").strip()]) and not any(parse_amount(v) is not None or fraction_of(v) is not None for v in vals):
        return None
    unit, pack, per = _match_staple(re.sub(r"\s+", "", str(item.get("name") or "")), kind) or MEASURED_DEFAULT.get(kind) or MEASURED_DEFAULT["干货调料粮食"]
    return uo or unit, pack, per

def measure(item: dict) -> dict | None:
    if (info := staple_of(item)) is None:
        return None
    unit, pack, per_use = info
    cat, charcoal, (starts, _, ends) = cat_of(item), is_charcoal(item), steps_of(cat_of(item))
    guess = lambda v, pk: got[0] if (got := parse_amount(v)) is not None else (sh * pk if (sh := fraction_of(v)) is not None else None)
    left, rows, zero = 0.0, [], None
    for idx, st in enumerate(item.get("stages") or ()):
        w, used = st.get("what"), None
        if (idx == 0 and w in starts) or (cat == CAT_FOOD and w in starts) or w == "清点":
            amt = guess(st.get("amount"), pack)
            amt = guess(st.get("left"), pack) if amt is None else amt
            amt = (pack if w in starts else left) if amt is None else amt
            pack = max(amt, 1.0) if (w in starts and parse_amount(st.get("amount")) is not None) else pack
            left = max(0.0, amt)
        elif charcoal and idx > 0 and w in ("做好了", "变了样", "收到", "买回来", "换回来"):
            added, rest = guess(st.get("amount"), pack), guess(st.get("left"), pack)
            left = max(0.0, left + added) if (added is not None and not st.get("left")) else (max(0.0, rest) if rest is not None else left)
        elif w in ("用完了", "吃完了"):
            used, left = left, 0.0
        elif w in ends:
            left = 0.0
        elif w in ("用了", "用掉一部分", "吃了一部分"):
            if (got := parse_amount(st.get("used"))) is not None:
                used = min(max(0.0, got[0]), left)
            else:
                rest = guess(st.get("left"), pack)
                used = max(0.0, left - min(left, rest)) if rest is not None else min(per_use, left)
            left = max(0.0, left - used)
        rows.append((st, used, left))
        if left <= 0 and w not in ends:
            zero = zero or st
        elif left > 0 and (w == "清点" or (charcoal and w in ("做好了", "变了样", "收到", "买回来", "换回来"))):
            zero = None
    low_mark = CHARCOAL_LOW_GRAMS if charcoal else min(max(pack * LOW_SHARE, per_use * LOW_USES), pack * LOW_CAP)
    return {"unit": unit, "pack": pack, "per_use": per_use, "rows": rows, "left": max(0.0, left), "zero": zero, "low": 0 < left <= low_mark}

def _counts(text) -> list:
    raw, out = str(text or ""), []
    for m in _COUNT_RE.finditer(raw):
        num, unit, tail = m.groups()
        if num == "半":
            if m.start() > 0 and raw[m.start() - 1] in "小大多":
                continue
            c = 0.5
        elif (c := _num_or_range(num)) is None:
            continue
        else:
            c += 0.5 if tail else 0.0
        out.append((c, unit))
    return out

def _wood_kg(value) -> float | None:
    if (got := parse_amount(value)) is not None and got[1] == "克":
        return round(max(0.0, float(got[0])) / 1000.0, 2)
    if not (t := str(value or "").strip()):
        return None
    if m := re.search(r"(\d+(?:\.\d+)?)\s*(捆|把)", t):
        return round(max(0.0, float(m.group(1))) * (WOOD_KG_PER_BUNDLE if m.group(2) == "捆" else WOOD_KG_PER_HANDFUL), 2)
    return next((round(kg, 2) for kw, kg in (("半捆", 0.5 * WOOD_KG_PER_BUNDLE), ("一捆", WOOD_KG_PER_BUNDLE), ("一小把", WOOD_KG_PER_HANDFUL), ("一把", WOOD_KG_PER_HANDFUL)) if kw in t), None)

def _wood_qty(value):
    return (k, "公斤") if (k := _wood_kg(value)) is not None else None

def _replay_stock(item: dict, *, wood: bool):
    starts, _, ends = steps_of(cat_of(item))
    left, unit, zero, peak, est, used_map = None, ("公斤" if wood else ""), None, 0.0, False, {}
    is_cons, parse = (not wood and re.sub(r"\s+", "", str(item.get("kind") or "")) in ("燃料", "燃柴", "火柴", "蜡烛")), (_wood_qty if wood else quantity)
    for st in item.get("stages") or ():
        w, amt = st.get("what"), parse(st.get("amount")) or parse(st.get("left"))
        if w in starts or w == "清点":
            if wood and amt is None and w in starts:
                amt = parse(st.get("state")) or parse(item.get("look"))
            if amt is not None:
                left, unit, peak, est = max(0.0, amt[0]), amt[1], max(peak, max(0.0, amt[0])), False
                zero = None if left > 0 else zero
            elif wood and left is None and w in starts:
                left, peak, est = WOOD_FALLBACK_INIT_KG, max(peak, WOOD_FALLBACK_INIT_KG), True
        elif w in ends:
            if wood:
                eu = _wood_kg(st.get("used"))
                if (eu is not None and eu > 0) or (left is not None and left > 0):
                    used_map[id(st)] = round(eu if (eu is not None and eu > 0) else left, 2)
            if left is not None:
                left, zero = 0.0, st
        elif w in ("用了", "用掉一部分", "吃了一部分"):
            if left is None:
                if not wood:
                    continue
                left, peak, est = WOOD_FALLBACK_INIT_KG, max(peak, WOOD_FALLBACK_INIT_KG), True
            prev, el, eu = left, parse(st.get("left")), parse(st.get("used"))
            if el and (wood or el[1] in ("", unit)) and el[0] <= max(left, peak):
                left = max(0.0, el[0])
            elif eu and (wood or eu[1] in ("", unit)):
                left = max(0.0, round(left - max(0.0, eu[0]), 2) if wood else left - max(0.0, eu[0]))
            elif amt and (wood or amt[1] in ("", unit)) and amt[0] < left:
                left = max(0.0, amt[0])
            elif w in ("用了", "用掉一部分") and (wood or is_cons):
                step_d = WOOD_DEFAULT_KG_PER_USE if wood else {"袋": 0.25, "箱": 0.1, "盒": 0.02, "瓶": 0.05, "罐": 0.05}.get(unit, 1.0)
                left = max(0.0, round(left - step_d, 2) if wood else left - step_d)
            if wood and ((eu and eu[0] > 0) or prev > left):
                used_map[id(st)] = round(eu[0] if (eu and eu[0] > 0) else (prev - left), 2)
            zero = None if left > 0 else st
    return (left, unit, zero, est, used_map)

def _replay_wood_kg(item: dict) -> tuple[float, dict | None, bool, dict[int, float]]:
    left, _, zero, est, used_map = _replay_stock(item, wood=True)
    return (round(WOOD_FALLBACK_INIT_KG, 2), zero, True, used_map) if left is None else (round(left, 2), zero, est, used_map)

def stock(item: dict):
    if (measured := measure(item)) is not None:
        return measured
    if weathering.fuel_item(item) and not is_charcoal(item):
        left, zero, est, _ = _replay_wood_kg(item)
        return {"left": left, "unit": "公斤", "zero": zero, "per_use": WOOD_DEFAULT_KG_PER_USE, "estimated": est}
    left, unit, zero, _, _ = _replay_stock(item, wood=False)
    return {"left": left, "unit": unit, "zero": zero, "per_use": 0.0} if left is not None else None

def checked_place(value, new: bool, what: str = "") -> str:
    if value in (None, "", {}, []):
        return ""
    if isinstance(value, dict):
        parts = [clean_text(value.get(k), MAX_PLACE_PART) for k in PLACE_FIELDS]
        if not any(parts):
            return ""
        if parts[0] and parts[1]:
            return "·".join(p for p in parts if p)
        text = "·".join(p for p in parts if p)
    elif "·" in (text := clean_text(value, MAX_PLACE_PART * 2)):
        return text
    logger.debug("[super_enhance/things] %s 的地点未拆满两级：%s", what or "这一件", value)
    return "%s（%s）" % (text, VAGUE_PLACE) if new and text else text

def manual_notes(item: dict) -> tuple[str, str]:
    for st in reversed(item.get("stages") or ()):
        if isinstance(st, dict) and ((f := str(st.get("fresh_note") or "").strip()) or str(st.get("taste_note") or "").strip()):
            return f, str(st.get("taste_note") or "").strip()
    return "", ""

def is_ended(item: dict) -> dict | None:
    if not (stages := item.get("stages")):
        return None
    if (c := item.get("_ended_cache")) is not None and c[0] == len(stages):
        return c[1]
    ends = steps_of(cat_of(item))[2]
    if (hit := next((s for s in stages if s.get("what") in ends), None)) is not None:
        return hit
    if not any(s.get("what") in _CONSUME_OR_COUNT_STEPS for s in stages) and not any(v in (0, 0.0, "0") or (isinstance(v, str) and v.lstrip().startswith("0")) for v in (stages[0].get("amount"), stages[0].get("left"))):
        return None
    info = stock(item)
    return dict(info["zero"], what="用完了", _auto=True) if info is not None and info["zero"] is not None else None


# ---------- 主人吃完、份额与阶段去重 ----------

def _is_master_eatable(item: dict, last: dict) -> bool:
    if (kind := str(item.get("kind") or "").strip()) not in MASTER_EATABLE_KINDS:
        return False
    probe = "%s %s" % (item.get("name") or "", last.get("left") or "")
    return not _MASTER_BULK_RE.search(probe) and ((kind == "茶汤鲜饮" and not re.search(r"茶叶|茶饼|茶砖|\d+(?:\.\d+)?\s*(?:克|g|斤|两|公斤|kg|升|l)", probe, re.IGNORECASE)) or measure(item) is None)

def _master_open_eat_stage(stages: list) -> dict | None:
    if not stages:
        return None
    ordered = sorted(stages, key=lambda s: (str(s.get("at") or ""), int(s.get("_i", 0))))
    if str(ordered[-1].get("what") or "").strip() in END_STEPS:
        return None
    for st in reversed(ordered):
        w = str(st.get("what") or "").strip()
        if w == "开吃" and str(st.get("by") or "").strip().lower() == "master":
            return st
        if w not in _PASSIVE_AFTER_OPEN_EAT:
            return None
    return None

def _is_master_done_candidate(item: dict) -> bool:
    return cat_of(item) == CAT_FOOD and str(item.get("kind") or "").strip() in MASTER_EATABLE_KINDS and bool(s := item.get("stages")) and s[-1].get("what") not in END_STEPS

def _master_due_info(item: dict) -> tuple[datetime.datetime, dict, str] | None:
    if not _is_master_done_candidate(item):
        return None
    stages = item["stages"]
    last = stages[0] if len(stages) == 1 else max(stages, key=lambda s: (str(s.get("at") or ""), int(s.get("_i", 0))))
    open_eat = _master_open_eat_stage(stages)
    if open_eat is None or str(last.get("what") or "").strip() in END_STEPS or is_ended(item) is not None or not _is_master_eatable(item, open_eat) or (m := parse_time(last.get("at"))) is None:
        return None
    return m + datetime.timedelta(minutes=MASTER_DONE_MINUTES), last, "主人开吃 %d 分钟后没人再动，程序当主人吃完了" % MASTER_DONE_MINUTES

def _next_master_due_for(items: dict, now: datetime.datetime, candidates: set[str] | None = None) -> datetime.datetime | None:
    return min((info[0] for it in ((items[k] for k in candidates if k in items) if candidates is not None else items.values()) if (info := _master_due_info(it)) is not None and info[0] > now), default=None)

def master_done(items: dict, now: datetime.datetime, *, candidates: set[str] | None = None) -> int:
    done, to_drop = 0, []
    for tid, item in ([(k, items[k]) for k in list(candidates) if k in items] if candidates is not None else list(items.items())):
        if not _is_master_done_candidate(item) or is_ended(item) is not None:
            to_drop.append(tid)
        elif (info := _master_due_info(item)) is not None and info[0] <= now:
            due, last, note = info
            item["stages"].append({"at": fmt_time(due), "what": "吃完了", "left": "", "place": last.get("place") or "", "by": "master",
                                   "keep": last.get("keep") or "", "spot": last.get("spot") or "", "state": last.get("state") or "", "note": note, "_auto": True})
            done += 1
            to_drop.append(tid)
    if candidates is not None and to_drop:
        candidates.difference_update(to_drop)
    return done

def master_untouched_foods(items: dict, now: datetime.datetime, *, min_minutes: int = MASTER_UNTOUCHED_MINUTES, max_minutes: int = MASTER_UNTOUCHED_MAX_MINUTES) -> list[dict]:
    out = []
    for tid, item in items.items():
        if cat_of(item) != CAT_FOOD or is_ended(item) is not None or not (stages := item.get("stages")):
            continue
        last = max(stages, key=lambda s: (str(s.get("at") or ""), int(s.get("_i", 0))))
        if (MASTER_PLACE_RE.search(str(last.get("place") or "")) and _is_master_eatable(item, last) and str(last.get("what") or "").strip() not in ("开吃", "吃了一部分")
                and _master_open_eat_stage(stages) is None and (m := parse_time(last.get("at"))) is not None
                and (el := (now - m).total_seconds() / 60.0) >= min_minutes and (max_minutes <= 0 or el <= max_minutes)):
            out.append({"id": str(tid or item.get("id") or ""), "name": str(item.get("name") or "").strip() or str(tid), "at": str(last.get("at") or "").strip(), "by": str(last.get("by") or "").strip(), "minutes": int(el)})
    return sorted(out, key=lambda x: (x["at"], x["id"]))

untouched_master_foods = master_untouched_foods

def share_left(item: dict) -> float | None:
    if is_ended(item) is not None:
        return 0.0
    if cat_of(item) == CAT_FOOD and (info := measure(item)) is not None:
        full = max([info["pack"]] + [l for st, _, l in info["rows"] if st.get("what") in START_STEPS])
        return round(max(0.0, min(1.0, info["left"] / full)), 3) if full > 0 else None
    total, said, stale = "", None, False
    for st in item.get("stages") or ():
        left = str(st.get("left") or "").strip()
        if st.get("what") in START_STEPS:
            total, said, stale = left or str(st.get("amount") or ""), None, False
        elif left:
            said, stale = left, False
        elif st.get("what") in ("吃了一部分", "用掉一部分"):
            stale = True
    if stale or said is None:
        return None if stale else 1.0
    base, mine = _counts(total), _counts(said)
    if (hit := next((num / n for num, u in mine for n, bu in base if bu == u and n), None)) is not None:
        return round(max(0.0, min(1.0, hit)), 3)
    got, whole = parse_amount(said), parse_amount(total)
    if got and whole and got[1] == whole[1] and whole[0] > 0:
        return round(max(0.0, min(1.0, got[0] / whole[0])), 3)
    if not mine and (sh := next((s for w, s in FRACTION_WORDS + SHARE_WORDS if w in said), None)) is not None:
        return sh if sh <= 1 else None
    return round(few[0] * 0.1, 3) if (few := [n for n, u in mine if u in PIECE_UNITS and 0 < n <= 2]) else None

def had_before(items, name) -> dict | None: return next((x for x in items if cat_of(x) == CAT_FOOD and re.sub(r"\s+", "", str(x.get("name") or "")) == key), None) if (key := re.sub(r"\s+", "", str(name or ""))) else None
def _same_name(a, b) -> bool: a, b = re.sub(r"\s+", "", str(a or "")), re.sub(r"\s+", "", str(b or "")); return bool(a and b) and (a == b or a in b or b in a)
def close_name(a, b, kinds=()) -> bool: return _same_name(a, b) or bool(name_words(a, kinds) & name_words(b, kinds))
def clean_by(value) -> str: return ",".join(list(dict.fromkeys(t for p in (value if isinstance(value, (list, tuple)) else re.split(r"[,，、]", str(value or ""))) if (t := clean_text(p, 12))))[:MAX_BY])
def name_words(name, kinds=()) -> set:
    t = re.sub(r"[\s\W\d_]+", " ", str(name or ""))
    t = t.rsplit("的", 1)[1] if "的" in t and t.rsplit("的", 1)[1].strip() else t
    for kind in kinds:
        if len(k := re.sub(r"\s+", "", str(kind or ""))) >= 2:
            t = t.replace(k, " ")
    return {r[i:i + 2] for p in re.split("[%s]+" % re.escape("".join(sorted(NAME_FILLER))), t) for r in p.split() for i in range(len(r) - 1)}

def clean_stage(stage: dict, cat: str = CAT_FOOD) -> dict:
    plc, extra_note = _place_text(stage.get("place")), ""
    out = {"at": str(stage.get("at") or ""), "what": norm_step(stage.get("what"), cat), "left": clean_text(stage.get("left"), MAX_LEFT), "place": plc, "by": clean_by(stage.get("by"))}
    if cat == CAT_ITEM:
        out.update(state=clean_text(stage.get("state"), MAX_ITEM_STATE), holder=clean_text(stage.get("holder"), 12),
                   **({"owner": clean_text(stage["owner"], 12)} if stage.get("owner") else {}),
                   **{k: clean_text(stage[k], MAX_LEFT) for k in ("amount", "used", "purpose", "keep", "spot") if stage.get(k) not in (None, "")})
        for k, lo, hi, ai in (("capacity", 0, 200, True), ("water_capacity_l", 2.0, 500.0, False)):
            if stage.get(k) is not None and (v := _clamp_num(stage[k], lo, hi, as_int=ai)) is not None:
                out[k] = v
    else:
        out["keep"], out["spot"] = split_keep(stage.get("keep"), stage.get("spot"), plc)
        rs = clean_text(stage.get("state"), MAX_ITEM_STATE)
        out["state"] = norm_state(rs)
        if rs and rs not in STATES and any(w in rs for w in _STATE_PRESERVE_HINT) and rs not in (pn := clean_text(stage.get("note"), MAX_NOTE)):
            extra_note = clean_text((pn + "；" + rs) if pn else rs, MAX_NOTE)
        for k in ("amount", "used"):
            if isinstance(v := stage.get(k), (int, float)) and not isinstance(v, bool):
                out[k] = v
            elif str(v or "").strip():
                out[k] = clean_text(v, MAX_LEFT)
        out.update({k: clean_text(stage[k], MAX_NOTE) for k in ("fresh_note", "taste_note") if str(stage.get(k) or "").strip()})
        if (ck := str(stage.get("cook") or "").strip().lower()) in COOK_WAYS:
            out["cook"] = ck
    if cond := weathering.clean_conditions(stage.get("weather")):
        out["weather"] = cond
    if isinstance(stage.get("also_into"), list):
        out["also_into"] = [clean_text(v, 40) for v in stage["also_into"] if v]
    out.update({k: clean_text(val, MAX_NOTE) for k in ("into", "note", "recorded", "wl", "effect") if (val := (extra_note if k == "note" and extra_note else stage.get(k)))})
    if isinstance(stage.get("src"), dict):
        out["src"] = {k: clean_text(v, MAX_QUOTE if k == "quote" else 80) for k, v in stage["src"].items() if v}
    return out

def step_no(value, max_steps: int | None = None) -> int:
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return 0
    return 0 if n <= 0 else ((min(n, max_steps) if max_steps > 0 else 0) if max_steps is not None else min(n, 50))

def reached_steps(entry: dict, steps: list) -> list:
    total, done, real = len(clean_steps(entry.get("steps"))), entry.get("stop_at_step") if isinstance(entry.get("stop_at_step"), int) else len(clean_steps(entry.get("steps"))), real_stop(entry)
    return [s for s in steps if isinstance(s, dict) and (((num := (min(r, total) if (r := step_no(s.get("step"))) and not entry.get("stopped") and total > 0 else r)) and num <= done) or (not num and not real))]

def _same_window_duplicate(old: dict, new: dict, when: datetime.datetime, moment: datetime.datetime) -> bool:
    if old.get("what") != new.get("what") or abs((when - moment).total_seconds()) > SAME_STEP_MINUTES * 60 or (old.get("wl") and old.get("wl") == new.get("wl") and old.get("effect") and new.get("effect") and old["effect"] != new["effect"]):
        return False
    na = lambda v: "" if v in (None, "") else ("%.4f:%s" % q if (q := quantity(v)) is not None else re.sub(r"\s+", "", str(v)))
    if new.get("what") in ("用了", "用掉一部分", "吃了一部分", "用完了", "吃完了"):
        u1, u2, l1, l2, i1, i2 = na(old.get("used")), na(new.get("used")), na(old.get("left")), na(new.get("left")), str(old.get("into") or ""), str(new.get("into") or "")
        if l1 and l2:
            return l1 == l2
        if old.get("effect") == "#auto_charcoal" and new.get("effect") == "#auto_charcoal" and u1 and u2 and u1 != u2:
            return False
        same_actor = bool(old.get("by")) and old.get("by") == new.get("by")
        return (not u1 or not u2 or u1 == u2) and (not same_actor or not i1 or not i2 or i1 == i2)
    if old.get("by") and new.get("by") and old.get("by") != new.get("by"):
        return all(not old.get(k) or not new.get(k) or old.get(k) == new.get(k) for k in ("place", "state"))
    return all(str(old.get(k) or "") == str(new.get(k) or "") for k in ("into", "used", "place", "state", "weather"))

def insert_stage(item: dict, new: dict) -> str:
    cat, (_, mids, ends), moment = cat_of(item), steps_of(cat_of(item)), parse_time(new.get("at"))
    if new.get("what") not in mids + ends:
        return "「%s」不是已有的东西能记的一步" % new.get("what")
    if moment is None:
        return "时间不对"
    stages = item.setdefault("stages", [])
    if (cr := parse_time(item.get("created"))) is not None and moment < cr:
        return "早于它有的时候（%s）" % item.get("created")
    for old in stages:
        if old.get("wl") and old.get("wl") == new.get("wl") and old.get("effect") and old.get("effect") == new.get("effect"):
            return "重复（同一个物品变化已记录）"
        if (when := parse_time(old.get("at"))) is not None and _same_window_duplicate(old, new, when, moment):
            return "重复（%s 已经记过%s）" % (str(old.get("at"))[11:16], new["what"])
    end = is_ended(item)
    if end is not None and (parse_time(end.get("at")) or moment) <= moment and not (end.get("_auto") and (new["what"] == "清点" or (is_charcoal(item) and new["what"] in ("做好了", "变了样")))):
        return "它 %s 已经%s了" % (str(end.get("at"))[5:16], end.get("what"))
    if new["what"] in ends and any((parse_time(x.get("at")) or moment) > moment for x in stages):
        return "后面还记着别的步"
    idx = len(stages)
    while idx > 0 and (parse_time(stages[idx - 1].get("at")) or moment) > moment:
        idx -= 1
    prev = stages[idx - 1] if idx > 0 else {}
    if cat == CAT_ITEM:
        if not new.get("place") and not new.get("holder"):
            new["place"], new["holder"] = prev.get("place") or "", prev.get("holder") or ""
        new["state"] = new.get("state") or prev.get("state") or ""
    else:
        given = new.get("state")
        for k in ("place", "keep", "spot", "state"):
            new[k] = new.get(k) or prev.get(k) or ""
        if new["what"] == "热了一下" and not given and new["state"] == "没熟透":
            new["state"] = DEFAULT_STATE
    new["left"] = "" if new["what"] in ends else (new.get("left") or (prev.get("left") or "" if new["what"] in KEEP_LEFT_STEPS else ""))
    stages.insert(idx, new)
    return ""

def usable(source: dict, at: str) -> bool:
    m, cr = parse_time(at), parse_time(source.get("created"))
    return m is not None and cr is not None and cr <= m + datetime.timedelta(minutes=5) and ((ea := parse_time(end.get("at")) if (end := is_ended(source)) else None) is None or ea >= m - datetime.timedelta(minutes=10))

def find_same(items, name, what: str, lo: datetime.datetime, hi: datetime.datetime, kind: str = "", cat: str = CAT_FOOD, skip=()) -> dict | None:
    picked, blank, kb = [], (("", DEFAULT_KIND) if cat == CAT_FOOD else ("",)), re.sub(r"\s+", "", str(kind or ""))
    for item in items:
        stages = item.get("stages") or []
        if str(item.get("id")) in skip or any(isinstance(s, dict) and s.get("what") == "记错了" for s in stages):
            continue
        first, ka = stages[0] if stages else {}, re.sub(r"\s+", "", str(item.get("kind") or ""))
        same_k = ka in blank or kb in blank or ka == kb or ka in kb or kb in ka or (cat == CAT_ITEM and ((ka in weathering.STOVE_WOOD_KINDS and kb in weathering.STOVE_WOOD_KINDS) or (ka in SCRAP_ITEM_KINDS and kb in SCRAP_ITEM_KINDS)))
        if (when := parse_time(first.get("at"))) is None or not lo <= when <= hi or not same_k or (first.get("what") == "原来就有") != (what == "原来就有"):
            continue
        if _same_name(item.get("name"), name):
            return item
        if cat == CAT_ITEM and close_name(item.get("name"), name, (item.get("kind"), kind)):
            picked.append(item)
    return picked[0] if picked else None


class View(dict):
    """此刻的存货：编号 → 那件。alias：世界线另发编号 → 认的那件。"""
    def __init__(self, items: dict, alias: dict, *, shared: dict | None = None) -> None:
        super().__init__(items)
        self.alias, self._shared = dict(alias or {}), shared if isinstance(shared, dict) else {}
    @property
    def foods(self) -> list: return [v for v in self.values() if cat_of(v) == CAT_FOOD]
    @property
    def non_foods(self) -> list: return [v for v in self.values() if cat_of(v) == CAT_ITEM]
    def find(self, token) -> dict | None:
        key = self.alias.get(t := str(token or "").strip(), t)
        return self[key] if key in self else next((v for k, v in self.items() if k.lower() == key.lower()), None)


# ---------- 存货存储与统一实体物理引擎 ----------

class ThingStore:
    """存货的全部读写与物理推演。文件不存在就当作空的；只加不删。"""

    _sim_cache_max, CARRY_ALONG_HOURS = 2048, 2
    CARRIED_AREAS = ("丛雨", "亚托莉", "主人", "napcat", "napcat2", "master")

    is_sealed, is_ended, cat_of, capacity_of = staticmethod(is_sealed), staticmethod(is_ended), staticmethod(cat_of), staticmethod(capacity_of)
    is_charcoal, measure, stock, _explicit_sealed = staticmethod(is_charcoal), staticmethod(measure), staticmethod(stock), staticmethod(_explicit_sealed)

    def __init__(self, path, weather_fn=None) -> None:
        self.path, self.weather_fn, self.world, self.bots_fn = Path(path), weather_fn, None, None
        self._data, self._revision = None, 1
        self._view_cache = self._base_cache = self._seg_cache = self._fire_lit_cache = self._weather_cache = self._build_ctx = None
        self._weathering_cache, self._fresh_now_cache, self._sim_cache = OrderedDict(), OrderedDict(), OrderedDict()
        self._weathering_ckpt, self._day_seg_cache, self._lock = {}, {}, threading.RLock()

    # ---------- 读写、权限与 CRUD ----------

    def _load(self) -> dict:
        with self._lock:
            if self._data is None:
                data = {"version": 1, "seq": 0, "items": [], "settled": {}, "alias": {}}
                if isinstance(raw := jsonio.load(self.path, None), dict):
                    data.update(raw)
                for it in data.get("items") or ():
                    if isinstance(it, dict):
                        it["cat"] = norm_cat(it.get("cat"), it.get("kind"))
                self._data = data
            return self._data

    def _save(self) -> None:
        with self._lock:
            jsonio.save(self.path, self._load(), indent=1)
            self._revision += 1
            self._view_cache = self._base_cache = None

    load, save = _load, _save
    def list(self) -> list:
        with self._lock: return list(self._load().get("items") or [])
    def reset(self) -> None:
        with self._lock:
            self._data = self._view_cache = self._base_cache = self._seg_cache = None
            for c in (self._weathering_cache, self._fresh_now_cache, self._sim_cache): c.clear()
    def get(self, thing_id) -> dict | None:
        with self._lock:
            k = str(thing_id or "").strip().lower()
            return next((x for x in self._load().get("items") or () if str(x.get("id")).lower() == k), None)
    @staticmethod
    def is_secret(item: dict) -> bool: return bool((item or {}).get("secret") or (item or {}).get("secret_for"))
    @staticmethod
    def can_touch(item: dict, by: str = "", manual: bool = False) -> bool:
        if manual or not isinstance(item, dict): return True
        if sf := item.get("secret_for"):
            allowed = {str(x).strip() for x in (sf if isinstance(sf, (list, tuple, set)) else (sf,)) if str(x).strip()}
            actors = {x.strip() for x in str(by or "").split(",") if x.strip()}
            return bool(actors) and actors <= allowed
        return not bool(item.get("secret"))
    def _secret_named(self, name: str, pool=None) -> dict | None:
        if not (key := re.sub(r"\s+", "", str(name or ""))): return None
        return next((it for it in (pool if pool is not None else (self._load().get("items") or ())) if self.is_secret(it) and any(re.sub(r"\s+", "", str(x or "")) == key for x in [it.get("name"), *(it.get("secret_aliases") or ())])), None)
    def _local_items(self, items, moment):
        if self.world is None or not self.world.homes(): return list(items)
        home = self.world.home_at(moment)
        return [it for it in items if self.where_of(it, moment) in ("", home)]
    def _world_rev(self) -> int: return self.world.revision() if self.world is not None and hasattr(self.world, "revision") else 0
    def _bots_tuple(self) -> tuple:
        try: return tuple(sorted(set(self.bots_fn() if self.bots_fn else ())))
        except Exception: return ()

    def reserve_id(self, cat: str = CAT_FOOD) -> str:
        with self._lock:
            data, prefix, key = self._load(), ID_PREFIX.get(cat, "w"), SEQ_KEY.get(cat, "seq")
            used = max((int(m.group(1)) for it in (data.get("items") or ()) if (m := re.fullmatch(prefix + r"(\d+)", str(it.get("id") or "")))), default=0)
            data[key] = seq = max(int(data.get(key) or 0), used) + 1
            self._save()
            return "%s%d" % (prefix, seq)

    @classmethod
    def _build_entity(cls, tid: str, cat: str, name: str, kind, origin, sources: list, first: dict, *, recorded: str = "",
                      secret: bool = False, secret_for=None, wl: str = "", virtual: bool = False, look="", owner="", inside="", capacity=None, water_capacity_l=None) -> dict:
        if cat == CAT_FOOD:
            first["keep"], first["spot"], first["state"] = first["keep"] or DEFAULT_KEEP, first.get("spot") or DEFAULT_SPOT, first["state"] or DEFAULT_STATE
        csf = ([clean_text(x, 16) for x in secret_for if clean_text(x, 16)] if isinstance(secret_for, (list, tuple, set)) else clean_text(secret_for, 16)) if secret_for else None
        item = {"id": tid, "cat": cat, "name": name, "kind": norm_kind(kind) if cat == CAT_FOOD else clean_text(kind, MAX_ITEM_KIND),
                "origin": clean_text(origin, MAX_ORIGIN), "from": sources, "created": first["at"], "recorded": recorded or first["at"], "stages": [first],
                **({"secret": True} if secret else {}), **({"secret_for": csf} if csf else {}), **({"wl": wl} if wl else {}), **({"virtual": True} if virtual else {})}
        if cat == CAT_ITEM:
            item["look"], item["owner"] = clean_text(look, MAX_LOOK), clean_text(owner, 12)
            if str(inside or "").strip():
                item["inside"] = clean_text(inside, MAX_INSIDE)
            for key, raw, lo, hi, ai in (("capacity", capacity, 0, 200, True), ("water_capacity_l", water_capacity_l if water_capacity_l is not None else first.get("water_capacity_l"), 2.0, 500.0, False)):
                if raw is not None and str(raw).strip() != "" and (v := _clamp_num(raw, lo, hi, as_int=ai)) is not None:
                    item[key] = v
        elif (got := parse_amount(first.get("amount")) or parse_amount(first.get("left"))) is not None and got[1]:
            item["unit"] = got[1]
        return item

    def _apply_food_hooks_persisted(self, item: dict, stage: dict, *, is_first: bool) -> None:
        if cat_of(item) != CAT_FOOD or str(stage.get("at") or "") < "2026-11-16 09:00" or (isinstance(s := stage.get("src"), dict) and s.get("manual")):
            return
        items_map, shelf = {str(x.get("id")): x for x in self._load().get("items") or ()}, None
        if self.world is not None and (m := parse_time(stage["at"])) is not None:
            try:
                shelf = self._build_view(m, allow_settle=False, with_weathering=False)
                items_map.update({tid: vi for tid, vi in shelf.items() if tid not in items_map and vi.get("virtual")})
            except Exception:
                pass
        self._auto_food_staples(items_map, item, stage, is_first, at=stage["at"], by=stage.get("by", ""), ref=str(stage.get("wl") or ("rec@%s@%s" % (stage.get("at"), item.get("id")))), materialize_view=shelf)

    def _bind_container_stage(self, tid: str, stage: dict, into_cid: str, pool=None) -> str:
        if not into_cid or into_cid == tid:
            return "「收进」必须指定有效的目标容器编号"
        if self.would_cycle_container(tid, into_cid, pool):
            return "不能循环套娃收进彼此（%s ↔ %s）" % (tid, into_cid)
        if not stage.get("place") and (cont := (pool.get(into_cid) if isinstance(pool, dict) else None) or self.get(into_cid)) and isinstance(cont, dict):
            if c_plc := str(((cont.get("stages") or [{}])[-1]).get("place") or "").strip():
                stage["place"], stage["holder"] = c_plc, ""
        return ""

    def create(self, name, kind, origin, sources, stage: dict, recorded: str = "", cat: str = CAT_FOOD,
               look: str = "", owner: str = "", inside: str = "", secret: bool = False, secret_for=None, capacity=None, water_capacity_l=None):
        with self._lock:
            cat = norm_cat(cat, kind)
            name, first = clean_text(name, MAX_NAME), clean_stage(stage, cat)
            if not name:
                return None, "没写是什么"
            is_man = isinstance(s := stage.get("src"), dict) and bool(s.get("manual"))
            if (sh := self._secret_named(name)) is not None and not self.can_touch(sh, first.get("by", ""), manual=is_man):
                return None, "这是私人物品（%s），自动记录不能另建或补内容" % sh.get("id")
            if first["what"] not in steps_of(cat)[0]:
                return None, "第一步是「%s」，不知道它是哪来的" % (first["what"] or stage.get("what"))
            if (ft := parse_time(first["at"])) is None:
                return None, "时间不对"
            if cat == CAT_FOOD and first["what"] == "原来就有" and (old := had_before(self._local_items(self._load().get("items") or (), ft), name)) is not None:
                return None, "「%s」以前记过（%s），没了得去买" % (name, old.get("id"))
            item = self._build_entity(self.reserve_id(cat), cat, name, kind, origin, [str(x) for x in (sources or ()) if self.get(x)], first,
                                      recorded=recorded, secret=secret, secret_for=secret_for, look=look, owner=owner, inside=inside, capacity=capacity, water_capacity_l=water_capacity_l)
            self._load().setdefault("items", []).append(item)
            self._apply_food_hooks_persisted(item, first, is_first=True)
            self._save()
            return item, ""

    def open_item(self, item: dict, by: str, at: str) -> None:
        with self._lock:
            if (tid := str((item or {}).get("id") or "")) and (item or {}).get("inside") and is_sealed(item):
                self._load().setdefault("opened", {})[tid] = item["_opened"] = {"at": at, "by": by}; self._save()
    def set_opened(self, thing_id, opened: bool, by: str = "", at: str = "") -> None:
        with self._lock:
            tbl, tid = self._load().setdefault("opened", {}), str(thing_id or "")
            if opened: tbl[tid] = {"at": at, "by": by}
            else:
                tbl.pop(tid, None)
                if (it := self.get(tid)) is not None: it.pop("_opened", None)
            self._save()
    def seal_text(self, item: dict, label_fn=None) -> str:
        if is_sealed(item): return "封着没拆（里面写着什么，按编号看这一件才知道，一看就算拆开了）" if (item or {}).get("inside") else "封着没拆（留着等主人一起看）"
        if info := (item or {}).get("_opened"): return "%s %s拆开了" % (str(info.get("at"))[5:16], self._who(info.get("by"), label_fn))
        return "已拆开" if _explicit_sealed(item) is False else ""
    def link_source(self, dish_id, source_id) -> None:
        with self._lock:
            if (d := self.get(dish_id)) is not None and self.get(source_id) and source_id not in (srcs := d.setdefault("from", [])):
                srcs.append(source_id); self._save()

    def add_stage(self, thing_id, stage: dict) -> str:
        with self._lock:
            if (item := self.get(thing_id)) is None:
                return "没有 %s 这一件" % thing_id
            if not self.can_touch(item, stage.get("by", ""), manual=isinstance(s := stage.get("src"), dict) and bool(s.get("manual"))):
                return "%s 是私人物品，记录员 / 世界线 / 补写不能修改" % thing_id
            cat = cat_of(item)
            cleaned = clean_stage(stage, cat)
            cleaned["what"] = cleaned["what"] or _infer_what(stage, cat)
            if cat == CAT_ITEM and cleaned["what"] == "收进" and (err := self._bind_container_stage(item["id"], cleaned, str(cleaned.get("into") or "").strip())):
                return err
            if not (why := insert_stage(item, cleaned)):
                self._apply_food_hooks_persisted(item, cleaned, is_first=False)
                self._save()
            return why

    def materialize(self, item: dict, view: View) -> dict:
        with self._lock:
            if (stored := self.get(item.get("id"))) is not None:
                return stored
            for sid in item.get("from") or ():
                if (src := view.find(sid)) is not None and src.get("virtual"):
                    self.materialize(src, view)
            rec = {k: copy.deepcopy(v) for k, v in item.items() if k not in ("virtual", "stages") and not str(k).startswith("_")}
            rec["cat"] = norm_cat(rec.get("cat"), rec.get("kind"))
            strip_s = lambda st: clean_stage({k: copy.deepcopy(v) for k, v in st.items() if not str(k).startswith("_")}, rec["cat"])
            cleaned = [strip_s(st) for st in (item.get("stages") or ()) if isinstance(st, dict) and not st.get("_auto")]
            if not cleaned:
                r0 = (item.get("stages") or [{}])[0]
                cleaned = [strip_s(r0 if isinstance(r0, dict) else {})]
            rec["stages"], rec["from"] = cleaned, [x for x in rec.get("from") or () if self.get(x)]
            self._load().setdefault("items", []).append(rec)
            self._save()
            logger.info("[super_enhance/things] 聊天里说到了世界线里的 %s %s，存下来", rec.get("id"), rec.get("name"))
            return rec

    @staticmethod
    def _parse_item_cap(item: dict, key: str, raw, as_int: bool, lo: float, hi: float, e_type: str, e_rng: str) -> str:
        if raw is None: return ""
        if not (s := str(raw).strip()): item.pop(key, None); return ""
        try: v = int(s) if as_int else float(s)
        except (TypeError, ValueError): return e_type
        if v <= 0: item.pop(key, None)
        elif as_int or lo <= v <= hi: item[key] = min(int(hi), v) if as_int else round(v, 1)
        else: return e_rng
        return ""

    def update_item(self, thing_id, name=None, kind=None, origin=None, sources=None, look=None, owner=None, now: str = "", inside=None, capacity=None, water_capacity_l=None) -> str:
        with self._lock:
            if (item := self.get(thing_id)) is None: return "没有 %s 这一件" % thing_id
            if name is not None:
                if not (name := clean_text(name, MAX_NAME)): return "名字不能空"
                item["name"] = name
            if kind is not None:
                item["cat"], item["kind"] = (CAT_FOOD, norm_kind(kind)) if norm_cat(item.get("cat"), kind) == CAT_FOOD else (item.get("cat", CAT_ITEM), clean_text(kind, MAX_ITEM_KIND))
            if origin is not None: item["origin"] = clean_text(origin, MAX_ORIGIN)
            if cat_of(item) == CAT_ITEM:
                for k, v, lim in (("look", look, MAX_LOOK), ("owner", owner, 12)):
                    if v is not None: item[k] = clean_text(v, lim)
                if inside is not None:
                    if t := clean_text(inside, MAX_INSIDE): item["inside"] = t
                    else: item.pop("inside", None)
                for args in (("capacity", capacity, True, 0, 200, "容器容量要填 0 到 200 的整数", ""), ("water_capacity_l", water_capacity_l, False, 2.0, 500.0, "储水容量要填数字（升）", "储水容量要填 2 到 500 升")):
                    if err := self._parse_item_cap(item, *args): return err
            if sources is not None:
                picked = list(dict.fromkeys(f["id"] for t in sources if (f := self.get(t)) is not None and f["id"] != item["id"]))
                before, item["from"] = list(item.get("from") or ()), picked
                if cat_of(item) == CAT_FOOD: self._sync_sources(item, before, picked, now)
            self._save()
            return ""

    def _sync_sources(self, dish: dict, before: list, after: list, now: str = "") -> None:
        first = (dish.get("stages") or [{}])[0]
        for sid in after:
            if sid not in before and (src := self.get(sid)) is not None and cat_of(src) == CAT_FOOD and not any(str(x.get("into") or "") == dish["id"] for x in src.get("stages") or ()):
                insert_stage(src, clean_stage({"at": dish.get("created") or first.get("at"), "what": "用掉一部分", "by": first.get("by"), "into": dish["id"], "note": "做这盘菜时用了", "src": {"manual": "网页"}, "recorded": now}))
        for sid in before:
            if sid not in after and (src := self.get(sid)) is not None:
                stages = src.get("stages") or []
                for st in [x for x in stages[1:] if str(x.get("into") or "") == dish["id"] and isinstance(s := x.get("src"), dict) and s.get("manual")]:
                    stages.remove(st)
                    st.update(void_why=clean_text("网页上从 %s 的用料里去掉了" % dish["id"], MAX_NOTE), void_at=now)
                    src.setdefault("voided", []).append(st)

    def _pick_guarded(self, thing_id, field: str, index: int, guard: dict):
        if (item := self.get(thing_id)) is None:
            return None, None, "没有 %s 这一件" % thing_id
        rows, g = item.get(field) or [], guard or {}
        if not 0 <= index < len(rows) or str(rows[index].get("at")) != str(g.get("at")) or str(rows[index].get("what")) != str(g.get("what")):
            return None, None, "这一步已经变了，刷新一下再改"
        return item, rows, ""

    def update_stage(self, thing_id, index: int, guard: dict, fields: dict, now: str = "") -> str:
        with self._lock:
            item, stages, err = self._pick_guarded(thing_id, "stages", index, guard)
            if err:
                return err
            cat = cat_of(item)
            new = clean_stage({**stages[index], **{k: fields[k] for k in ("at", "what", "left", "amount", "used", "place", "keep", "spot", "state", "holder", "owner", "by", "into", "note", "fresh_note", "taste_note", "weather", "purpose") if fields.get(k) is not None}}, cat)
            if not new.get("into"):
                new.pop("into", None)
            elif not self.get(new["into"]) or new["into"] == item["id"]:
                return "做进了哪件：没有 %s 这一件" % new["into"]
            elif cat == CAT_ITEM and new["what"] == "收进" and (err := self._bind_container_stage(item["id"], new, new["into"])):
                return err
            starts, mids, ends = steps_of(cat)
            if new["what"] in ends:
                new["left"] = ""
            if now:
                new["edited"] = now
            trial = sorted(stages[:index] + [new] + stages[index + 1:], key=lambda x: str(x.get("at") or ""))
            for bad, msg in ((not trial, "一步都没有了"), (any(parse_time(x.get("at")) is None for x in trial), "时间不对"),
                             (trial and trial[0].get("what") not in starts, "第一步得是%s" % " / ".join(starts)),
                             (any(x.get("what") in starts and x.get("what") not in mids for x in trial[1:]), "%s只能是第一步" % " / ".join(x for x in starts if x not in mids)),
                             (any(x.get("what") in ends for x in trial[:-1]), "「没了」的那一步后面还有别的步")):
                if bad:
                    return msg
            item["stages"], item["created"] = trial, trial[0]["at"]
            if new.get("into") and new["what"] != "收进" and item["id"] not in (self.get(new["into"]).get("from") or ()):
                self.get(new["into"]).setdefault("from", []).append(item["id"])
            self._save()
            return ""

    def void_stage(self, thing_id, index: int, guard: dict, why: str = "", now: str = "") -> str:
        with self._lock:
            item, stages, err = self._pick_guarded(thing_id, "stages", index, guard)
            if err or index == 0:
                return err or "第一步（它是怎么来的）不能作废；整件都是记错的，就点「记错了」"
            st = stages.pop(index)
            st.update(void_why=clean_text(why, MAX_NOTE), void_at=now)
            item.setdefault("voided", []).append(st)
            self._save()
            return ""

    def unvoid_stage(self, thing_id, index: int, guard: dict) -> str:
        with self._lock:
            item, voided, err = self._pick_guarded(thing_id, "voided", index, guard)
            if err:
                return err
            if not (why := insert_stage(item, {k: v for k, v in voided[index].items() if k not in ("void_why", "void_at")})):
                voided.pop(index)
                self._save()
            return why

    # ---------- 世界线段提取与双轨统一回放 ----------

    def _all_segments_cached(self, flat_date: datetime.date) -> list[tuple[datetime.datetime, dict]]:
        if self.world is None:
            return []
        bots = self._bots_tuple()
        key = (flat_date.isoformat(), self._world_rev(), bots)
        if self._seg_cache is not None and self._seg_cache[0] == key:
            return self._seg_cache[1]
        bot_set, has_homes, far, today_iso, rows = set(bots), hasattr(self.world, "home_at"), datetime.datetime(9999, 12, 31, 23, 59), flat_date.isoformat(), []
        homes_sig = tuple((str(r.get("since") or ""), str(r.get("home") or "")) for r in (self.world.homes() if hasattr(self.world, "homes") else ()))
        read_entries = self.world.entries_ro if hasattr(self.world, "entries_ro") else self.world.entries
        for back in range(SCAN_DAYS, -1, -1):
            day = (flat_date - datetime.timedelta(days=back)).isoformat()
            entries = read_entries(day)
            dsig = (day, bots, homes_sig, len(entries), tuple((id(e), e.get("id"), e.get("end"), e.get("stopped")) for e in entries)) if day < today_iso else None
            if dsig is not None and (cd := self._day_seg_cache.get(dsig)) is not None:
                rows.extend(cd)
                continue
            drows: list[tuple[datetime.datetime, dict]] = []
            for e in entries:
                if bot_set and str(e.get("who")) not in bot_set:
                    continue
                ref = "%s/%s" % (day, e.get("id"))
                drows.extend((tr, seg) for seg in self.entry_segments(e, ref, far) if (tr := parse_time(seg.get("at"))) is not None)
                if (edt := parse_time(e.get("end")) if e.get("end") else None) is not None and fmt_time(edt) >= CHARCOAL_AUTO_SINCE and (not has_homes or self.world.home_at(edt) == "海边小镇"):
                    es = fmt_time(edt)
                    bf = {"at": es, "start": e.get("start") or es, "ref": ref, "by": str(e.get("who") or ""), "steps": []}
                    if (g := self._entry_charcoal_grams(e, far)) > 0:
                        drows.append((edt, {**bf, "order": fmt_time(edt + datetime.timedelta(minutes=CHARCOAL_WINDOW_MINUTES)), "key": "%s@charcoal@%s" % (ref, es), "charcoal_grams": g}))
                    if stove_active_in_entry(e) and str(e.get("stove") or "").strip().lower() == "wood":
                        sdt = parse_time(e.get("start"))
                        dur = max(15, min(240, int(round((edt - sdt).total_seconds() / 60.0)))) if (sdt is not None and edt > sdt) else 60
                        drows.append((edt, {**bf, "order": fmt_time(edt + datetime.timedelta(minutes=WOOD_WINDOW_MINUTES)), "key": "%s@wood@%s" % (ref, es), "wood_burn": dur}))
            if dsig is not None:
                if len(self._day_seg_cache) > 128:
                    self._day_seg_cache.clear()
                self._day_seg_cache[dsig] = drows
            rows.extend(drows)
        rows.sort(key=lambda p: (p[1].get("order") or p[1]["at"], 1 if (p[1].get("charcoal_grams") or p[1].get("wood_burn")) else 0, p[1]["at"], p[1]["start"], p[1]["ref"]))
        self._seg_cache = (key, rows)
        return rows

    def segments(self, now: datetime.datetime) -> list:
        flat = now.replace(tzinfo=None)
        return [s for t, s in self._all_segments_cached(flat.date()) if t <= flat] if self.world is not None else []

    @staticmethod
    def _entry_charcoal_grams(entry: dict, until: datetime.datetime) -> int:
        if not stove_active_in_entry(entry) or (edt := parse_time(entry.get("end")) if entry.get("end") else None) is None or edt > until or fmt_time(edt) < CHARCOAL_AUTO_SINCE or (stove := str(entry.get("stove") or "").strip().lower()) == "wood":
            return 0
        best = 0
        for eff in entry.get("things") or ():
            if not isinstance(eff, dict) or norm_cat(eff.get("cat"), eff.get("kind")) != CAT_FOOD or (cook := str(eff.get("cook") or "").strip().lower()) == "cold":
                continue
            what, kind = norm_step(eff.get("what"), CAT_FOOD) or ("做好了" if eff.get("new") and eff.get("from") else ""), norm_kind(eff.get("kind") or eff.get("name"))
            if what == "热了一下":
                best = max(best, CHARCOAL_LIGHT_GRAMS)
            elif what == "做好了":
                if cook in ("boil", "fry", "steam", "roast"):
                    best = max(best, CHARCOAL_LIGHT_GRAMS if (kind in ("禽蛋类", "茶汤鲜饮") and cook in ("boil", "fry")) else CHARCOAL_MEAL_GRAMS)
                elif not any(cw in (nm := str(eff.get("name") or "")) for cw in COLD_FOOD_WORDS):
                    best = max(best, CHARCOAL_LIGHT_GRAMS if (any(lw in nm for lw in LIGHT_COOK_WORDS) and kind in ("禽蛋类", "茶汤鲜饮", DEFAULT_KIND)) else (CHARCOAL_MEAL_GRAMS if kind in HOT_MEAL_KINDS else 0))
        if best > 0 or stove != "charcoal":
            return best
        sdt = parse_time(entry.get("start")) if entry.get("start") else None
        return CHARCOAL_MEAL_GRAMS if (sdt is not None and edt > sdt and (edt - sdt).total_seconds() >= 1200) else CHARCOAL_LIGHT_GRAMS

    @staticmethod
    def entry_segments(entry: dict, ref: str, until: datetime.datetime) -> list:
        groups, total_steps = {}, len(clean_steps(entry.get("steps")))
        raw = list(entry.get("things") or ()) + [dict(x, cat=x.get("cat") or CAT_ITEM) for x in (entry.get("items") or ()) if isinstance(x, dict)]
        for idx, eff in enumerate(raw):
            if not isinstance(eff, dict):
                continue
            ef = dict(eff)
            if ef.get("id") and ef.get("what") in USE_STEPS and not ef.get("into") and (tgts := [str(r["new"]) for r in raw if isinstance(r, dict) and r.get("new") and ef["id"] in (r.get("from") or ())]):
                ef["into"], ef["also_into"] = tgts[0], tgts[1:]
            rno = step_no(ef.get("step"))
            if (at := step_finished_at(entry, (min(rno, total_steps) if total_steps > 0 else 0) if (rno and not entry.get("stopped")) else rno)) is None or at > until:
                continue
            stamp = fmt_time(at)
            groups.setdefault(stamp, {"at": stamp, "start": entry.get("start") or stamp, "ref": ref, "key": ref + "@" + stamp, "by": str(entry.get("who") or ""), "steps": []})["steps"].append(dict(ef, effect=str(idx + 1)))
        return list(groups.values())

    def _apply_segment_unchecked(self, items: dict, alias: dict, seg: dict) -> None:
        at, ref, by = seg["at"], seg["ref"], seg["by"]
        if (moment := parse_time(at)) is None:
            return
        start, src, local, made, ctx = parse_time(seg.get("start")) or moment, {"entry": ref}, {}, [], self._build_ctx

        def track(tid: str, it: dict, cat: str) -> None:
            if ctx is None:
                return
            if cat == CAT_ITEM:
                if is_charcoal(it):
                    ctx["charcoal_ids"].add(tid)
                elif weathering.fuel_item(it):
                    ctx["wood_ids"].add(tid)
                    ctx["derived_wood_ver"] = -1
            elif _is_master_done_candidate(it):
                ctx["master_cands"].add(tid)

        resolve = lambda tok: key if (key := alias.get(local.get(s := str(tok or "").strip(), s), local.get(s, s))) in items else next((k for k in items if k.lower() == key.lower()), "")
        stage_of = lambda st, cat, what: clean_stage({**{k: st.get(k) for k in ("left", "place", "state", "weather", "purpose", "note", "also_into", "keep", "spot", "amount", "used")},
                                                      "at": at, "what": what, "by": by, "src": src, "wl": ref, "effect": st.get("effect"),
                                                      **({"holder": st.get("holder"), "owner": st.get("owner")} if cat == CAT_ITEM else {"cook": st.get("cook"), "fresh_note": st.get("fresh_note"), "taste_note": st.get("taste_note")})}, cat)

        for step in seg["steps"]:
            if not isinstance(step, dict) or not (tid := str(step.get("new") or "").strip()):
                continue
            cat = norm_cat(step.get("cat"), step.get("kind"))
            what, name = norm_step(step.get("what"), cat) or ("做好了" if step.get("from") else ("收到" if cat == CAT_ITEM else "买回来")), clean_text(step.get("name"), MAX_NAME)
            taken = items.get(tid) if tid not in alias else None
            if taken is not None and taken.get("wl") and taken.get("wl") != ref and name and not _same_name(taken.get("name"), name):
                other, clash = "%s~%s" % (tid, ref[5:].replace("/", "~")), (tid, ref, name)
                (logger.debug if clash in _WARNED_CLASH else logger.warning)("[super_enhance/things] 编号 %s 已经是 %s（%s），%s 的「%s」另记成 %s", tid, taken.get("name"), taken.get("wl"), ref, name, other)
                _WARNED_CLASH.add(clash)
                local[tid] = tid = other
            if tid in items or tid in alias:
                if (known := items.get(alias.get(tid, tid))) is not None and known.get("wl") == ref and known not in made:
                    made.append(known)
                continue
            if what not in steps_of(cat)[0] or not name or ((sh := self._secret_named(name, items.values())) is not None and not self.can_touch(sh, by)):
                continue
            if cat == CAT_FOOD and what == "原来就有" and (old := had_before(self._local_items(items.values(), moment), name)) is not None:
                alias[tid] = str(old["id"])
                continue
            new_own = _norm_search_owner(step.get("owner") or "")
            cands = [x for x in items.values() if cat_of(x) == cat and not (x.get("wl") and (x.get("wl") == ref or str((x.get("stages") or [{}])[0].get("by") or "") == by))
                     and not (new_own and new_own != "共用" and (oo := _norm_search_owner(self.owner_of(x))) and oo != "共用" and oo != new_own)]
            if (same := find_same(cands, name, what, start - datetime.timedelta(minutes=SEG_SAME_MINUTES), moment + datetime.timedelta(minutes=SEG_SAME_MINUTES),
                                  kind=step.get("kind") if cat == CAT_ITEM else norm_kind(step.get("kind")), cat=cat, skip={str(x.get("id")) for x in made})) is not None:
                alias[tid] = str(same["id"])
                continue
            first = stage_of(step, cat, what)
            sources = list(dict.fromkeys(sid for tok in (step.get("from") or ()) if (sid := resolve(tok)) and (s := items.get(sid)) and self.can_touch(s, by)
                                         and (any(tid in [r.get("into")] + (r.get("also_into") or []) and str(r.get("at")) <= at for r in s.get("stages") or ()) or (usable(s, at) and str(s.get("created")) <= at))))
            item = self._build_entity(tid, cat, name, step.get("kind"), step.get("origin"), sources, first, wl=ref, virtual=True,
                                      look=step.get("look"), owner=step.get("owner"), inside=step.get("inside"), capacity=step.get("capacity"), water_capacity_l=step.get("water_capacity_l"))
            items[tid] = item
            made.append(item)
            track(tid, item, cat)

        mod_foods = [(d, d["stages"][0], True) for d in made if cat_of(d) == CAT_FOOD and d.get("stages")]
        for step in seg["steps"]:
            if not isinstance(step, dict) or step.get("new") or not (tid := resolve(step.get("id"))) or not self.can_touch(target := items[tid], by):
                continue
            cat = cat_of(target)
            stage = stage_of(step, cat, step.get("what"))
            if is_charcoal(target) and stage["what"] in ("收到", "买回来", "换回来") and (stage.get("amount") or stage.get("left")):
                stage["what"] = "变了样"
            stage["what"] = stage["what"] or _infer_what(step, cat)
            if not stage["what"]:
                continue
            into = resolve(step.get("into")) or str(step.get("into") or "").strip()
            if into and into != tid and self.can_touch(items.get(into) or {}, by):
                if stage["what"] == "收进" and self._bind_container_stage(tid, stage, into, items):
                    continue
                stage["into"] = into
            if insert_stage(target, stage):
                continue
            track(tid, target, cat)
            if cat == CAT_FOOD:
                mod_foods.append((target, stage, False))
            if stage.get("into") and stage["what"] != "收进" and into in items and tid not in (items[into].get("from") or ()):
                items[into].setdefault("from", []).append(tid)

        for dish in (d for d in made if cat_of(d) == CAT_FOOD):
            for sid in dish.get("from") or ():
                if (s := items.get(sid)) is None or cat_of(s) != CAT_FOOD or not self.can_touch(s, by) or any(dish["id"] in [x.get("into")] + (x.get("also_into") or []) for x in s.get("stages") or ()):
                    continue
                if (blank := next((x for x in (s.get("stages") or ()) if x.get("wl") == ref and x.get("what") in USE_STEPS and not x.get("into")), None)) is not None:
                    blank["into"] = dish["id"]
                else:
                    insert_stage(s, clean_stage({"at": at, "what": "用掉一部分", "by": by, "into": dish["id"], "note": "做这盘菜时用了，没说用了多少", "src": src, "wl": ref}))
        if at >= "2026-11-16 09:00":
            for fi, fs, is_first in mod_foods:
                self._auto_food_staples(items, fi, fs, is_first, at=at, by=by, ref=ref, run_cook=is_first and at >= COOK_AUTO_SINCE)
        if seg.get("charcoal_grams"):
            self._auto_use_charcoal(items, at=at, grams=int(seg["charcoal_grams"]), by=by, ref=ref, start=str(seg.get("start") or ""))
        if seg.get("wood_burn"):
            self._auto_use_wood(items, at=at, by=by, ref=ref, minutes=int(seg["wood_burn"]), start=str(seg.get("start") or ""))

    # ---------- 表驱动统一自动消耗引擎（调料 / 保鲜 / 柴火 / 闷炭） ----------

    @staticmethod
    def _is_staple_tag(item: dict, tag: str, kind_name: str = "") -> bool:
        if cat_of(item) != CAT_FOOD:
            return False
        if isinstance(tags := item.get("tags"), (list, set, tuple)) and tag in tags:
            return True
        if (rule := _STAPLE_TAG_FALLBACK.get(tag)) is None or str(item.get("kind") or "") not in rule[0]:
            return False
        name = re.sub(r"\s+", "", str(item.get("name") or ""))
        return any(w in name for w in rule[1]) and not any(b in name for b in rule[2])

    _is_edible_oil = classmethod(lambda cls, it: cls._is_staple_tag(it, "edible_oil"))
    _is_sugar_staple = classmethod(lambda cls, it: cls._is_staple_tag(it, "sugar"))
    _is_vinegar_staple = classmethod(lambda cls, it: cls._is_staple_tag(it, "vinegar"))
    _is_soy_staple = classmethod(lambda cls, it: cls._is_staple_tag(it, "soy"))
    _is_salt_staple = classmethod(lambda cls, it: cls._is_staple_tag(it, "salt"))

    def _consume_pool(self, active: list, take_total: float, unit: str, *, cat: str, what: str, at: str, by: str, ref: str,
                      eff_id: str, note: str, src_tag: dict, target_id: str = "", items: dict | None = None,
                      materialize_view: View | None = None, finish_on_empty: bool = False) -> float:
        rem, taken_sum, wl_ref = float(take_total), 0.0, "" if ref.startswith("rec@") else ref
        for src_item, avail in active:
            if rem <= 1e-6:
                break
            real_item = self.materialize(src_item, materialize_view) if (src_item.get("virtual") and materialize_view is not None) else src_item
            if real_item is not src_item and items is not None and real_item.get("id"):
                items[str(real_item["id"])] = real_item
            take = min(avail, rem)
            payload = {"at": at, "what": "用完了" if (finish_on_empty and avail - take <= 1e-6) else what, "used": "%s%s" % (_num_text(take), unit),
                       "by": by, "wl": wl_ref, "effect": eff_id, "note": note, "src": dict({"entry": ref}, **src_tag), **({"into": target_id} if target_id else {})}
            if not insert_stage(real_item, clean_stage(payload, cat)):
                rem, taken_sum = rem - take, taken_sum + take
        return taken_sum

    def _collect_local_staples(self, items: dict, moment: datetime.datetime, at: str, by: str, matcher, ref: str, eff_prefix: str = "", target_id: str = ""):
        raw = [x for x in items.values() if matcher(x) and str(x.get("created") or "") <= at and self.can_touch(x, by)]
        local = self._local_items(raw, moment) if raw else []
        already, matched, has_eff, wl_ref = 0.0, False, False, "" if ref.startswith("rec@") else ref
        for src in local:
            if eff_prefix and any(st.get("effect") == eff_prefix for st in (src.get("stages") or ())):
                has_eff = matched = True
            for st, uval, _ in (measure(src) or {}).get("rows") or ():
                if target_id and str(st.get("into") or "") == target_id:
                    matched = True
                if wl_ref and st.get("wl") == wl_ref and uval:
                    already += float(uval)
                    matched = True
        active = [(s, av) for s in sorted(local, key=lambda x: (str(x.get("created") or ""), str(x.get("id") or ""))) if is_ended(s) is None and (av := float((measure(s) or {}).get("left") or 0.0)) > 0]
        return already, matched, has_eff, active, sum(av for _, av in active)

    def _auto_food_staples(self, items: dict, item: dict, stage: dict, is_first: bool, *, at: str, by: str, ref: str,
                           materialize_view: View | None = None, run_cook: bool = True) -> None:
        if (moment := parse_time(at)) is None:
            return
        what, tid = str(stage.get("what") or ""), str(item.get("id") or "")
        st_txt = " ".join(str(stage.get(k) or "") for k in ("keep", "spot", "place", "state", "note"))
        ctx_txt = st_txt + (" " + str(item.get("name") or "") if (is_first and what == "做好了") else "")
        reqs, denied = [], []
        if (not is_first) or what == "做好了":
            if what == "油封" or any(w in ctx_txt for w in OIL_SEAL_WORDS):
                reqs.append(("oil", self._is_edible_oil, 100.0, 60.0, "毫升", "油封保鲜"))
            if what == "糖渍" or any(w in ctx_txt for w in SUGAR_PRESERVE_WORDS):
                reqs.append(("sugar", self._is_sugar_staple, 120.0, 60.0, "克", "糖渍果酱"))
            if what == "酱渍" or (what != "醋泡" and any(w in ctx_txt for w in ACID_PICKLE_WORDS) and any(w in ctx_txt for w in ("酱渍", "酱油泡", "酱油渍", "酱油蛋", "糟卤")) and "醋" not in ctx_txt):
                reqs.append(("acid", self._is_soy_staple, 100.0, 60.0, "毫升", "酱油渍保鲜"))
            elif what == "醋泡" or any(w in ctx_txt for w in ACID_PICKLE_WORDS):
                reqs.append(("acid", self._is_vinegar_staple, 100.0, 60.0, "毫升", "醋泡保鲜"))
            has_sa = what in ("糖渍", "醋泡", "酱渍") or any(w in ctx_txt for w in SUGAR_PRESERVE_WORDS + ACID_PICKLE_WORDS)
            if what in ("轻腌", "重盐腌") or (what not in ("糖渍", "醋泡", "酱渍", "油封", "灰沙埋") and ((what == "腌上了" and not has_sa) or (what != "做好了" and any(w in st_txt for w in SALT_WORDS)))):
                lt = what == "轻腌" or (what != "重盐腌" and any(w in st_txt for w in LIGHT_SALT_WORDS) and "重盐" not in st_txt)
                reqs.append(("salt", self._is_salt_staple, 15.0 if lt else 60.0, 10.0 if lt else 40.0, "克", "抹盐轻腌" if lt else "重盐腌制"))
        for tag, matcher, dose, min_req, unit, label in reqs:
            eid = "#auto_preserve_%s_%s" % (tag, tid)
            already, _, has_eff, active, avail = self._collect_local_staples(items, moment, at, by, matcher, ref, eff_prefix=eid)
            if has_eff or already >= min_req:
                continue
            if avail < max(0.0, min_req - already):
                denied.append(tag)
            else:
                self._consume_pool(active, min(avail, max(0.0, dose - already)), unit, cat=CAT_FOOD, what="用掉一部分", at=at, by=by, ref=ref, eff_id=eid, note="%s自动扣料" % label, src_tag={"auto_preserve": tag}, target_id=tid, items=items, materialize_view=materialize_view)
        ash_ctx = str(stage.get("place") or "") + " " + st_txt
        if what == "灰沙埋" or any(w in ash_ctx for w in ASH_SAND_WORDS):
            need_sand, pool = ("沙" in ash_ctx and "灰" not in ash_ctx), self._local_items(items.values(), moment)
            has_mat = any(cat_of(x) == CAT_ITEM and is_ended(x) is None and any(w in str(x.get("name") or "") for w in (("沙", "细沙", "干沙") if need_sand else ("草木灰", "炉灰", "木灰", "干灰"))) for x in pool)
            if not has_mat and not need_sand:
                has_mat = any(weathering.fuel_item(x) and any(s.get("what") in ("用了", "用完了") for s in (x.get("stages") or ())) for x in pool)
                if not has_mat and self.world is not None:
                    from .world_index import get_world_index
                    c15 = moment - datetime.timedelta(days=15)
                    has_mat = any(tr.stove == "wood" and tr.source == "world" and c15 <= tr.end <= moment for tr in get_world_index(self.world, moment, window_days=15).stove_tracks)
            if not has_mat:
                denied.append("ash")
        if denied:
            sd = stage.setdefault("src", {})
            sd["preserve_denied"] = ",".join(dict.fromkeys([x for x in str(sd.get("preserve_denied") or "").split(",") if x] + denied))
            extra = "；".join(_PRESERVE_DENY_NOTES[k] for k in denied if k in _PRESERVE_DENY_NOTES)
            stage["note"] = clean_text((old_n + "；" + extra) if (old_n := str(stage.get("note") or "").strip()) else extra, MAX_NOTE)

        if not run_cook or at < COOK_AUTO_SINCE or what != "做好了" or (cook := str(stage.get("cook") or "").strip().lower()) not in ("boil", "fry", "steam", "roast"):
            return
        dkind = str(item.get("kind") or "")
        cook_reqs = [("oil", self._is_edible_oil, COOK_LIGHT_FRY_OIL_ML if dkind == "禽蛋类" else COOK_FRY_OIL_ML, "毫升", "炒煎用油自动扣减")] if cook == "fry" else []
        if dkind in SAVORY_COOK_KINDS:
            dname = re.sub(r"\s+", "", str(item.get("name") or ""))
            salted = (dkind == "熟汤羹粥" and any(w in dname for w in _BLAND_OR_SWEET_SOUP) and not any(w in dname for w in _SAVORY_SOUP_HINTS)) or any(
                (s := items.get(sid)) and (self._is_salt_staple(s) or self._is_soy_staple(s) or str(s.get("kind") or "") in ("腌菜酱菜泡菜", "腊肉腊肠咸鱼") or any(w in re.sub(r"\s+", "", str(s.get("name") or "")) for w in ("蚝油", "味噌", "豆瓣", "豆豉")))
                for sid in (item.get("from") or ()))
            if not salted:
                cook_reqs.append(("salt", self._is_salt_staple, COOK_SALT_G, "克", "做菜用盐自动扣减"))
        for tag, matcher, dose, unit, note in cook_reqs:
            eid = "#auto_cook_%s_%s" % (tag, tid)
            _, matched, _, active, avail = self._collect_local_staples(items, moment, at, by, matcher, ref, eff_prefix=eid, target_id=tid)
            if not matched and avail > 0:
                self._consume_pool(active, min(avail, dose), unit, cat=CAT_FOOD, what="用掉一部分", at=at, by=by, ref=ref, eff_id=eid, note=note, src_tag={"auto_cook": tag}, target_id=tid, items=items, materialize_view=materialize_view)

    @staticmethod
    def _subtract_time_spans(base: tuple[datetime.datetime, datetime.datetime], covers: list[tuple[datetime.datetime, datetime.datetime]]) -> list[tuple[datetime.datetime, datetime.datetime]]:
        bs, be = base
        if be <= bs:
            return []
        merged: list[tuple[datetime.datetime, datetime.datetime]] = []
        for cs, ce in sorted(covers, key=lambda x: x[0]):
            if ce > bs and cs < be:
                cs, ce = max(cs, bs), min(ce, be)
                merged[-1] = (merged[-1][0], max(merged[-1][1], ce)) if (merged and cs <= merged[-1][1]) else (merged.append((cs, ce)) or merged[-1])
        rem, cur = [], bs
        for cs, ce in merged:
            if cs > cur:
                rem.append((cur, cs))
            cur = max(cur, ce)
        return rem + ([(cur, be)] if cur < be else [])

    def _manual_stove_covers(self, stove: str, seg_s: datetime.datetime, seg_e: datetime.datetime) -> list[tuple[datetime.datetime, datetime.datetime]]:
        if self.world is None or not hasattr(self.world, "manual_stoves"):
            return []
        lo, hi, ctx = seg_s.date() - datetime.timedelta(days=1), seg_e.date(), self._build_ctx
        if ctx is not None and (ck := (stove, lo, hi)) in ctx["manual_stoves"]:
            return list(ctx["manual_stoves"][ck])
        try:
            rows = [(ms_s, ms_e) for ms in self.world.manual_stoves(lo, hi) if str(ms.get("stove") or "").strip().lower() == stove
                    and (ms_s := parse_time(ms.get("paid_start") or ms.get("start"))) is not None and (ms_e := parse_time(ms.get("end"))) is not None and ms_e > ms_s]
        except Exception:
            rows = []
        if ctx is not None:
            ctx["manual_stoves"][(stove, lo, hi)] = rows
        return list(rows)

    def _auto_use_wood(self, items: dict, at: str, by: str, ref: str, minutes: int = 60, start: str = "") -> None:
        if (seg_e := parse_time(at)) is None:
            return
        seg_s = s if (s := parse_time(start) if start else None) is not None and s < seg_e else seg_e - datetime.timedelta(minutes=max(15, min(240, int(minutes or 60))))
        ctx = self._build_ctx
        raw_wood = [items[t] for t in ctx["wood_ids"] if t in items] if ctx is not None else [x for x in items.values() if x.get("cat") == CAT_ITEM and weathering.fuel_item(x) and not is_charcoal(x)]
        if not raw_wood or not (all_wood := self._local_items(raw_wood, seg_e)):
            return
        if ctx is not None and ctx.get("derived_wood_ver") == len(raw_wood):
            derived = ctx["derived_wood_pairs"]
        else:
            derived = {(str(sid), str(w)) for c in raw_wood for sid in (c.get("from") or ()) if str(sid or "") for w in (c.get("wl"), (c.get("stages") or [{}])[0].get("wl")) if w}
            if ctx is not None:
                ctx["derived_wood_ver"], ctx["derived_wood_pairs"] = len(raw_wood), derived
        def ukg_of(w):
            if ctx is None:
                return _replay_wood_kg(w)[3]
            ck = (str(w.get("id") or ""), len(w.get("stages") or ()))
            cache = ctx["wood_used_cache"]
            val = cache.get(ck)
            if val is None:
                val = _replay_wood_kg(w)[3]
                cache[ck] = val
            return val

        def tier_of(w, dt):
            if ctx is None:
                return weathering.wood_fuel_meta(w, dt).get("tier") or "unknown"
            ck = (str(w.get("id") or ""), len(w.get("stages") or ()), fmt_time(dt))
            cache = ctx["wood_tier_cache"]
            val = cache.get(ck)
            if val is None:
                val = weathering.wood_fuel_meta(w, dt).get("tier") or "unknown"
                cache[ck] = val
            return val

        paid_min = lambda w, st, dt, um: ((u / (WOOD_KG_PER_HOUR_KINDLING if tier_of(w, dt) == "kindling" else WOOD_KG_PER_HOUR_HARDWOOD)) * 60.0 if (u := float(um.get(id(st)) or 0.0)) > 0 else 0.0)
        covered, wl_burns, rev = self._manual_stove_covers("wood", seg_s, seg_e), {}, self._world_rev()
        if (sc := getattr(self, "_wl_wood_span_cache", None)) is None or sc[0] != rev:
            sc = self._wl_wood_span_cache = (rev, {})
        span_map = sc[1]
        for wood in all_wood:
            wid, um = str(wood.get("id") or ""), None
            for st in wood.get("stages") or ():
                if st.get("what") not in ("用了", "用掉一部分", "用完了") or ((into_id := str(st.get("into") or "")) and not (isinstance(items.get(into_id), dict) and is_charcoal(items[into_id]))):
                    continue
                st_wl = str(st.get("wl") or "")
                if st_wl and wid and (wid, st_wl) in derived:
                    continue
                if ref and st_wl == ref:
                    return
                src = st.get("src") if isinstance(st.get("src"), dict) else {}
                if src.get("manual") or src.get("stove_id"):
                    continue
                if (ws := parse_time(src.get("wood_start")) if src.get("wood_start") else None) and (we := parse_time(src.get("wood_end")) if src.get("wood_end") else None) and we > ws:
                    covered.append((ws, we))
                elif st_wl:
                    if "/" in st_wl and self.world is not None and hasattr(self.world, "find"):
                        try:
                            if st_wl not in span_map:
                                dp, ep = st_wl.split("/", 1)
                                find_fn = self.world.find_ro if hasattr(self.world, "find_ro") else self.world.find
                                ent = find_fn(ep, date_text=dp)
                                es = parse_time(ent.get("start")) if isinstance(ent, dict) and str(ent.get("stove") or "").strip().lower() == "wood" else None
                                ee = parse_time(ent.get("end")) if es is not None else None
                                span_map[st_wl] = (es, ee) if (es is not None and ee is not None and ee > es) else None
                            if (cs := span_map[st_wl]) is not None:
                                um = um if um is not None else ukg_of(wood)
                                st_at = parse_time(st.get("at")) or cs[0]
                                wl_burns.setdefault(st_wl, (cs[0], cs[1], []))[2].append((st_at, paid_min(wood, st, st_at, um)))
                        except Exception:
                            pass
                elif any(k in "%s %s" % (st.get("note") or "", st.get("state") or "") for k in ("柴炉", "烧炉", "生火", "添柴", "烤火", "封火", "炉膛")) and (when := parse_time(st.get("at"))) is not None:
                    um = um if um is not None else ukg_of(wood)
                    if (pm := min(WOOD_MANUAL_COVER_MAX_MINUTES, paid_min(wood, st, when, um))) >= 1.0:
                        covered.append((when, when + datetime.timedelta(minutes=pm)))
                    elif seg_s <= when <= seg_e:
                        return
        for es, ee, burns in wl_burns.values():
            burns.sort(key=lambda r: r[0])
            base_at, cur = burns[0][0] if burns else es, None
            for st_at, pm in burns:
                if pm > 0:
                    cur = (st_at if (cur is None or st_at >= cur) else cur) + datetime.timedelta(minutes=pm)
            cs, ce = min(es, base_at), max(ee, min(cur, base_at + datetime.timedelta(minutes=WOOD_MANUAL_COVER_MAX_MINUTES))) if cur is not None else ee
            if ce > cs:
                covered.append((cs, ce))
        if (net_min := sum((e - s).total_seconds() / 60.0 for s, e in self._subtract_time_spans((seg_s, seg_e), covered))) < 1.0 or not (cands := sorted((x for x in all_wood if is_ended(x) is None and str(x.get("created") or "") <= at), key=lambda x: (str(x.get("created") or ""), str(x.get("id") or "")))):
            return
        if ctx is not None:
            wh = ctx.get("weather_helpers")
            if wh is None:
                wh = self._weather_helpers(ctx["flat"])
                ctx["weather_helpers"] = wh
            day_text, home_at = wh
            if "fire_lit_fn" not in ctx:
                ctx["fire_lit_fn"] = self._fire_lit_fn(seg_e)
            fire_lit_fn = ctx["fire_lit_fn"]
        else:
            day_text, home_at = self._weather_helpers(seg_e)
            fire_lit_fn = self._fire_lit_fn(seg_e)
        dur, remain_ratio = min(240.0, net_min), 1.0
        for wood in cands:
            if remain_ratio <= 1e-6:
                break
            if not weathering.usable_stove_wood(wood, seg_e, day_text, home_at, fire_lit_fn=fire_lit_fn) or (avail := float((stock(wood) or {}).get("left") or 0.0)) <= 0:
                continue
            need_kg = max(0.1, round((WOOD_KG_PER_HOUR_KINDLING if tier_of(wood, seg_e) == "kindling" else WOOD_KG_PER_HOUR_HARDWOOD) * (dur / 60.0) * remain_ratio, 1))
            if (taken := self._consume_pool([(wood, avail)], need_kg, "公斤", cat=CAT_ITEM, what="用了", at=at, by=by, ref=ref, eff_id="#auto_wood", note="柴炉开火烧柴自动扣减",
                                            src_tag={"auto_wood": "1", "wood_start": fmt_time(seg_s), "wood_end": fmt_time(seg_e)}, finish_on_empty=True)) > 0:
                remain_ratio = max(0.0, remain_ratio * (1.0 - taken / need_kg))

    def _auto_use_charcoal(self, items: dict, at: str, grams: int, by: str, ref: str, start: str = "") -> None:
        if (seg_e := parse_time(at)) is None or grams <= 0:
            return
        seg_s = s if (s := parse_time(start) if start else None) is not None and s < seg_e else seg_e - datetime.timedelta(minutes=30 if grams >= CHARCOAL_MEAL_GRAMS else 20)
        if covered := self._manual_stove_covers("charcoal", seg_s, seg_e):
            tm, nm = (seg_e - seg_s).total_seconds() / 60.0, sum((e - s).total_seconds() / 60.0 for s, e in self._subtract_time_spans((seg_s, seg_e), covered))
            grams = int(round(grams * min(1.0, nm / tm))) if (nm >= 1.0 and tm > 0) else 0
            if grams <= 0:
                return
        ctx = self._build_ctx
        raw = [items[t] for t in ctx["charcoal_ids"] if t in items] if ctx is not None else [x for x in items.values() if is_charcoal(x)]
        if not raw or not (pool := self._local_items(raw, seg_e)):
            return
        already_auto = 0.0
        for ch in pool:
            um = {id(s): u for s, u, _ in (measure(ch) or {}).get("rows") or ()}
            for st in ch.get("stages") or ():
                src = st.get("src") if isinstance(st.get("src"), dict) else {}
                if st.get("what") not in ("用了", "用掉一部分", "用完了") or src.get("manual") or src.get("stove_id") or (w := parse_time(st.get("at"))) is None or abs((w - seg_e).total_seconds()) > CHARCOAL_WINDOW_MINUTES * 60:
                    continue
                if st.get("effect") != "#auto_charcoal":
                    return
                already_auto += float(um.get(id(st)) or 0.0)
        if (need := max(0.0, float(grams) - already_auto)) > 0:
            active = [(ch, av) for ch in sorted((x for x in pool if is_ended(x) is None and str(x.get("created") or "") <= at), key=lambda x: (str(x.get("created") or ""), str(x.get("id") or ""))) if (av := float((measure(ch) or {}).get("left") or 0.0)) > 0]
            self._consume_pool(active, need, "克", cat=CAT_ITEM, what="用了", at=at, by=by, ref=ref, eff_id="#auto_charcoal", note="小炭炉开火做饭自动扣炭", src_tag={"auto_cook": "1"})

    # ---------- 沉盘、底座缓存与实时视图 ----------

    @staticmethod
    def _put_lru(cache: OrderedDict, key, val, limit: int = 2048) -> None:
        cache[key] = val
        while len(cache) > limit:
            cache.popitem(last=False)

    def settle(self, now: datetime.datetime) -> int:
        with self._lock:
            flat, data = now.replace(tzinfo=None), self._load()
            cutoff, settled_cur = fmt_time(flat - datetime.timedelta(days=SETTLE_DAYS)), data.get("settled") or {}
            todo = [x for x in self.segments(flat) if (x.get("order") or x["at"]) < cutoff and x["ref"] not in settled_cur and x["key"] not in settled_cur]
            if not todo:
                return 0
            staged = copy.deepcopy(data)
            settled, alias, items = staged.setdefault("settled", {}), staged.setdefault("alias", {}), {str(x.get("id")): x for x in staged.get("items") or ()}
            for seg in todo:
                if (sdt := parse_time(seg.get("order") or seg.get("at"))) is not None:
                    master_done(items, sdt)
                self._apply_segment_unchecked(items, alias, seg)
                for it in items.values():
                    it.pop("virtual", None)
                settled[seg["key"]] = fmt_time(flat)
            for it in items.values():
                if isinstance(it.get("stages"), list):
                    it["stages"] = [s for s in it["stages"] if not s.get("_auto")]
            staged.update(items=list(items.values()), alias=alias, settled={k: v for k, v in settled.items() if k[:10] >= (flat.date() - datetime.timedelta(days=SCAN_DAYS + 10)).isoformat()})
            jsonio.save(self.path, staged, indent=1)
            self._data, self._revision, self._view_cache, self._base_cache = staged, self._revision + 1, None, None
            logger.info("[super_enhance/things] 世界线里 %d 段做完满 %d 天，标的吃的沉进存货", len(todo), SETTLE_DAYS)
            return len(todo)

    def _build_base(self, flat: datetime.datetime, *, allow_settle: bool = True) -> tuple[dict, dict, str, str, str]:
        flat_str, date_iso, bots_key = fmt_time(flat), flat.date().isoformat(), self._bots_tuple()
        base_key = (date_iso, self._world_rev(), self._revision, bots_key, bool(allow_settle))
        if self._base_cache is not None and self._base_cache[0] == base_key and self._base_cache[1][0] <= flat_str < self._base_cache[1][1]:
            b_at, v_until, ci, ca, cs = self._base_cache[1]
            return ci, ca, b_at, v_until, cs
        if allow_settle:
            try:
                self.settle(flat)
            except Exception:
                logger.warning("[super_enhance/things] 沉世界线里的吃的失败", exc_info=True)
            base_key = (date_iso, self._world_rev(), self._revision, bots_key, bool(allow_settle))
        data = self._load()
        next_bounds = [fmt_time(datetime.datetime.combine(flat.date() + datetime.timedelta(days=1), datetime.time.min))]
        items, wood_ids, charcoal_ids, master_cands = {}, set(), set(), set()
        for raw in data.get("items") or ():
            if (cs := str(raw.get("created") or "")) > flat_str:
                next_bounds.append(cs)
                continue
            item = copy.deepcopy(raw)
            item.pop("_opened", None)
            tid, cat, kept = str(item.get("id")), norm_cat(item.get("cat"), item.get("kind")), []
            item["cat"] = cat
            for st in item.get("stages") or ():
                if (sa := str(st.get("at") or "")) <= flat_str:
                    st["_i"] = len(kept)
                    kept.append(st)
                else:
                    next_bounds.append(sa)
            item["stages"], items[tid] = kept, item
            if cat == CAT_ITEM:
                (charcoal_ids if is_charcoal(item) else wood_ids).add(tid) if (is_charcoal(item) or weathering.fuel_item(item)) else None
            elif _is_master_done_candidate(item):
                master_cands.add(tid)
        alias, settled = dict(data.get("alias") or {}), data.get("settled") or {}
        all_segs = self._all_segments_cached(flat.date()) if self.world is not None else ()
        active_segs = [seg for trig, seg in all_segs if trig <= flat]
        if (next_seg_dt := min((trig for trig, _ in all_segs if trig > flat), default=None)) is not None:
            next_bounds.append(fmt_time(next_seg_dt))
        if allow_settle and (uns := [str(s.get("order") or s["at"] or "") for s in active_segs if s["ref"] not in settled and s["key"] not in settled]):
            if (odt := parse_time(min(x for x in uns if x))) is not None:
                next_bounds.append(fmt_time(odt + datetime.timedelta(days=SETTLE_DAYS, minutes=1)))
        ctx = {"flat": flat, "wood_ids": wood_ids, "charcoal_ids": charcoal_ids, "master_cands": master_cands,
               "derived_wood_ver": -1, "derived_wood_pairs": set(), "manual_stoves": {}, "wood_used_cache": {}, "wood_tier_cache": {}}
        prev_ctx, self._build_ctx, applied = self._build_ctx, ctx, 0
        try:
            for seg in active_segs:
                if seg["ref"] not in settled and seg["key"] not in settled:
                    if master_cands and (sdt := parse_time(seg.get("order") or seg.get("at"))) is not None:
                        master_done(items, sdt, candidates=master_cands)
                    self._apply_segment_unchecked(items, alias, seg)
                    applied += 1
        finally:
            self._build_ctx = prev_ctx
        for tid, info in (data.get("opened") or {}).items():
            if tid in items and isinstance(info, dict):
                items[tid]["_opened"] = info
        if master_cands:
            master_done(items, flat, candidates=master_cands)
            if (nmd := _next_master_due_for(items, flat, candidates=master_cands)) is not None:
                next_bounds.append(fmt_time(nmd))
        homes = self.world.homes() if self.world is not None and hasattr(self.world, "homes") else ()
        next_bounds.extend(s for r in homes if (s := str(r.get("since") or "")) > flat_str)
        for it in items.values():
            sts = it.get("stages") or ()
            it.pop("_ended_cache", None)
            it["_ended_cache"] = (len(sts), is_ended(it))
            if homes:
                it["_where_cache"] = (len(sts), flat_str[:10], self.where_of(it, flat))
        valid_until, base_sig = min(next_bounds), f"{date_iso}|{self._world_rev()}|{self._revision}|{applied}|{len(items)}"
        self._base_cache = (base_key, (flat_str, valid_until, items, alias, base_sig))
        return items, alias, flat_str, valid_until, base_sig

    def _build_view(self, flat: datetime.datetime, *, allow_settle: bool = True, with_weathering: bool = True) -> View:
        base_items, base_alias, _, _, base_sig = self._build_base(flat, allow_settle=allow_settle)
        items = {tid: dict(it) for tid, it in base_items.items()}
        if with_weathering:
            try:
                self._weathering(items, flat, base_sig=base_sig)
            except Exception:
                logger.warning("[super_enhance/things] 算风吹日晒雨淋失败", exc_info=True)
        return View(items, dict(base_alias), shared={"base_sig": base_sig})

    def view(self, now: datetime.datetime) -> View:
        with self._lock:
            flat = now.replace(tzinfo=None)
            _, wsig = self._weathers_sig(flat, fresh=True)
            qkey = (fmt_time(flat), self._world_rev(), self._revision, wsig)
            if self._view_cache is not None and self._view_cache[0] == qkey:
                return self._view_cache[1]
            res = self._build_view(flat, allow_settle=True)
            self._view_cache = ((fmt_time(flat), self._world_rev(), self._revision, wsig), res)
            return res

    # ---------- 风化、天气与储水系统 ----------

    def _weather_helpers(self, flat: datetime.datetime):
        weathers = self._weathers_sig(flat)[0]
        known = sorted(weathers)
        pairs = [(parse_time(r.get("since")), str(r["home"])) for r in (self.world.homes() if self.world is not None and hasattr(self.world, "homes") else ())]
        day_text = lambda d: weathers[k] if (k := d.isoformat()) in weathers else (weathers[o[-1]] if (o := [x for x in known if x <= k]) else "多云")

        def home_at(m):
            if not pairs or m is None:
                return ""
            if len(pairs) == 1 or (dt := (m if isinstance(m, datetime.datetime) else parse_time(m))) is None:
                return pairs[0][1]
            dt = dt.replace(tzinfo=None)
            return next((hn for sdt, hn in reversed(pairs) if sdt is None or sdt <= dt), pairs[0][1])

        return day_text, home_at

    def _water_world_events(self, flat: datetime.datetime, here: str = "", start_dt: datetime.datetime | None = None) -> list[dict]:
        world = self.world
        if world is None or (cutoff := start_dt if start_dt is not None else (flat - datetime.timedelta(days=weathering.LOOKBACK_DAYS))) > flat:
            return []
        ckey = (here, fmt_time(flat), fmt_time(cutoff), self._world_rev())
        if (cached := getattr(self, "_water_events_cache", None)) is not None and cached[0] == ckey:
            return cached[1]
        hour_ppl: dict[datetime.datetime, set[str]] = {}
        cook_ts, wash_ts, refill_rows = [], [], []
        wash_words = ("洗衣", "搓衣", "洗被", "洗床单", "擦甲板", "大扫除", "刷锅洗碗", "洗衣服")
        has_homes, cur_day = hasattr(world, "homes") and bool(world.homes()), cutoff.date()
        read_entries = world.entries_ro if hasattr(world, "entries_ro") else world.entries
        while cur_day <= flat.date():
            for e in read_entries(cur_day.isoformat()):
                if not isinstance(e, dict) or real_stop(e) or e.get("kind") == "event" or (st_t := parse_time(e.get("start"))) is None or st_t > flat:
                    continue
                en_t = en if ((en := parse_time(e.get("end")) or st_t) is not None and en >= st_t) else st_t
                if (eff_end := min(en_t, flat)) < cutoff or (here and has_homes and world.home_at(st_t) not in ("", here)):
                    continue
                eff_s, at_home, who_id = max(st_t, cutoff), e.get("at_home"), str(e.get("who") or "bot")
                if at_home is not False and not _world_is_sleep(e) and eff_end > eff_s:
                    t = eff_s.replace(minute=0, second=0, microsecond=0)
                    while t < eff_end:
                        se = t + datetime.timedelta(hours=1)
                        if (min(se, eff_end) - max(t, eff_s)).total_seconds() >= 600:
                            hour_ppl.setdefault(t, set()).update((who_id, *(["master"] if "master" in (e.get("with") or ()) else ())))
                        t = se
                if en_t <= flat and at_home is not False and not _world_is_sleep(e):
                    if str(e.get("stove") or "") == "charcoal" or any(isinstance(th, dict) and th.get("what") == "做好了" and str(th.get("cook") or "").lower() in ("boil", "steam") for th in (e.get("things") or ())):
                        cook_ts.append(en_t)
                    if any(w in str(e.get("doing") or "") for w in wash_words):
                        wash_ts.append(en_t)
                if en_t <= flat and e.get("water") is True:
                    refill_rows.append((en_t, 20.0, "clean") if at_home is False else (en_t, 15.0, "clean" if any(w in "%s %s" % (e.get("doing") or "", e.get("result") or "") for w in weathering.WATER_BOIL_WORDS) else "raw_rain"))
            cur_day += datetime.timedelta(days=1)
        events = [{"at": ad, "kind": "consume", "liters": 0.11 if (n := len(hour_ppl[h])) <= 1 else (0.18 if n == 2 else 0.24)}
                  for h in sorted(hour_ppl) if (ad := min(h + datetime.timedelta(hours=1), flat)) >= cutoff]
        for rows, gap, fn in ((cook_ts, 3600, lambda t: {"at": t, "kind": "consume", "liters": 1.5}), (wash_ts, 5400, lambda t: {"at": t, "kind": "consume", "liters": 2.5}), (refill_rows, 2700, lambda r: {"at": r[0], "kind": "refill", "liters": r[1], "quality": r[2]})):
            last_t = None
            for r in sorted(rows, key=lambda x: x[0] if isinstance(x, tuple) else x):
                t = r[0] if isinstance(r, tuple) else r
                if last_t is None or (t - last_t).total_seconds() >= gap:
                    last_t = t
                    events.append(fn(r))
        events.sort(key=lambda ev: ev["at"])
        self._water_events_cache = (ckey, events)
        return events

    def _patch_in_container_stages(self, it: dict, items: dict) -> dict:
        if (cont := self.container_item_of(it, items)) is None or not (c_plc := str(((cont.get("stages") or [{}])[-1]).get("place") or "").strip()) or weathering.exposure_of(c_plc) in ("open", "sea"):
            return it
        raw, patched, in_box = it.get("stages") or (), None, False
        for i, st in enumerate(raw):
            if isinstance(st, dict):
                w = str(st.get("what") or "")
                in_box = True if w == "收进" else (False if w in ("取出", "交给") or (w == "挪地方" and (st.get("place") or st.get("holder"))) else in_box)
                if in_box and weathering.exposure_of(str(st.get("place") or "")) in ("open", "sea"):
                    patched = [dict(x) if isinstance(x, dict) else x for x in raw] if patched is None else patched
                    patched[i]["place"], patched[i]["holder"] = c_plc, ""
        return dict(it, stages=patched) if patched is not None else it

    def _weathering(self, items: dict, flat: datetime.datetime, *, base_sig: str = "") -> None:
        here = self.world.home_at(flat) if (self.world is not None and hasattr(self.world, "homes") and self.world.homes()) else ""
        day_text, home_at = self._weather_helpers(flat)
        fire_lit_fn, w_sig, w_rev = self._fire_lit_fn(flat), self._weathers_sig(flat)[1], self._world_rev()
        hour_tag, min_tag = flat.strftime("%Y-%m-%d %H"), fmt_time(flat)
        env_hour_sig = (base_sig, w_rev, w_sig, hour_tag) if base_sig else None

        def apply_moved(it: dict, mv: dict, *, food: bool) -> None:
            sts = it["stages"] = list(it.get("stages") or ())
            at, tail = fmt_time(mv["at"]), "进海里了" if mv["sea"] else "到角落里了"
            note = "%d 级风把它吹%s（程序按天气算的）" % (mv["wind"], tail)
            sts.append({"at": at, "what": "丢了", "left": "", "place": "海里", "by": "", "note": note, "_auto": True} if (food and mv["sea"]) else
                       {"at": at, "what": "挪地方", "place": "海里（被风吹落的）" if mv["sea"] else "%s·角落（被风吹过去的）" % str((sts[-1] if sts else {}).get("place") or "外头").split("·")[0],
                        "holder": "", "by": "", "state": "被 %d 级风吹%s" % (mv["wind"], tail), "note": note, "_auto": True})

        vessels = [(tid, it) for tid, it in items.items() if is_ended(it) is None and cat_of(it) != CAT_FOOD and (not here or self.where_of(it, flat) in ("", here)) and weathering.water_vessel_item(it)]
        vessel_ids = {tid for tid, _ in vessels}
        if vessels:
            earliest_v = min((sdt for _, it in vessels for sr in (it.get("stages") or ()) if (sdt := parse_time(sr.get("at"))) is not None), default=None)
            fkey = ("wfleet", base_sig, w_rev, w_sig, min_tag, tuple(sorted(vessel_ids)))
            if (fc := self._weathering_cache.get(fkey) if base_sig else None) is None:
                delta_fn, text_of = self._cabin_delta_fn(flat), lambda d: weather_mod.split(self._weather_fn(flat)(d))[1]
                cabin_temp_fn = lambda m, h, ot: (max(ot + 4.5, 3.5) + max(0.0, float(delta_fn(m)) if delta_fn is not None else 0.0)) if h in weathering.SEA_HOMES else float(room_temp(m, text_of, h))
                fs = weathering.simulate_water_fleet(vessels, flat, day_text, home_at, fire_lit_fn=fire_lit_fn, cabin_temp_fn=cabin_temp_fn, water_events=self._water_world_events(flat, here=here, start_dt=earliest_v))
                fc = {t: (weathering.describe(st, food=False), st.get("moved") if isinstance(st, dict) else None, st.get("water") if isinstance(st, dict) else None) for t, st in fs.items()}
                if base_sig: self._put_lru(self._weathering_cache, fkey, fc)
            for tid, it in vessels:
                if row := fc.get(tid):
                    if isinstance(row[2], dict): it["_water"] = row[2]
                    if row[0]: it["_weather"] = row[0]
                    if row[1]: apply_moved(it, row[1], food=False)
        for tid, it in items.items():
            if tid in vessel_ids or is_ended(it) is not None or (here and self.where_of(it, flat) not in ("", here)):
                continue
            food = cat_of(it) == CAT_FOOD
            hit = (self._weathering_cache.get(("h", env_hour_sig, tid)) or self._weathering_cache.get(("m", base_sig, w_rev, w_sig, min_tag, tid))) if env_hour_sig is not None else None
            if hit is not None:
                text, moved = hit
            else:
                ck = (env_hour_sig, tid, food) if env_hour_sig is not None else None
                st = weathering.simulate(self._patch_in_container_stages(it, items), flat, day_text, home_at, food=food, fire_lit_fn=fire_lit_fn, _ckpt_store=self._weathering_ckpt if ck is not None else None, _ckpt_key=ck)
                text, moved = weathering.describe(st, food=food), st.get("moved") if isinstance(st, dict) else None
                if env_hour_sig is not None:
                    stable = not moved and isinstance(st, dict) and float(st.get("wet") or 0.0) == 0.0 and "fuel_state" not in st and not text
                    self._put_lru(self._weathering_cache, ("h", env_hour_sig, tid) if stable else ("m", base_sig, w_rev, w_sig, min_tag, tid), (text, moved))
            if text:
                it["_weather"] = text
                if moved: apply_moved(it, moved, food=food)

    def water_summary(self, view: View | None, now: datetime.datetime) -> dict:
        flat = now.replace(tzinfo=None)
        view = self.view(flat) if view is None else view
        vessels, salty, frozen, tipped, outdoor = [], [], [], [], []
        clean_l = raw_rain_l = frozen_l = total_cap = has_room = 0.0
        for it in self._local_items(view.values(), flat):
            if is_ended(it) is not None or cat_of(it) == CAT_FOOD or not weathering.water_vessel_item(it) or not isinstance(wst := it.get("_water"), dict):
                continue
            row = {"id": str(it.get("id") or ""), "name": str(it.get("name") or "水桶"), "place": next((str(s["place"]) for s in reversed(it.get("stages") or [{}]) if s.get("place")), ""),
                   "cap": float(wst.get("cap") or 30.0), "liters": float(wst.get("liters") or 0.0), "quality": str(wst.get("quality") or "empty"),
                   "ice": float(wst.get("ice") or 0.0), "open_lid": bool(wst.get("open_lid")), "exposure": str(wst.get("exposure") or "inside"), "moved": wst.get("moved"), "tied": int(wst.get("tied") or 0)}
            vessels.append(row)
            total_cap += row["cap"]
            if row["moved"]:
                (salty if row["moved"].get("sea") else tipped).append(row)
                continue
            if row["exposure"] in ("open", "semi", "covered"):
                outdoor.append(row)
            if row["ice"] >= 0.25 and row["liters"] > 0.05:
                frozen.append(row)
            if row["quality"] == "salty" and row["liters"] > 0.05:
                salty.append(row)
            else:
                has_room += max(0.0, row["cap"] - row["liters"])
                if row["ice"] >= 0.7 and row["liters"] > 0.05:
                    frozen_l += row["liters"]
                elif row["quality"] == "clean":
                    clean_l += row["liters"]
                elif row["quality"] == "raw_rain":
                    raw_rain_l += row["liters"]
        usable_l, has_v = clean_l + raw_rain_l, bool(vessels)
        return {"vessels": vessels, "clean_l": round(clean_l, 1), "raw_rain_l": round(raw_rain_l, 1), "frozen_usable_l": round(frozen_l, 1),
                "usable_l": round(usable_l, 1), "total_cap_l": round(total_cap, 1), "has_room_l": round(has_room, 1),
                "salty_vessels": salty, "frozen_vessels": frozen, "tipped_vessels": tipped, "outdoor_vessels": outdoor,
                "empty_all": has_v and (usable_l + frozen_l) <= 0.5, "all_frozen": has_v and usable_l <= 0.5 and frozen_l > 0.5, "low_clean": has_v and clean_l <= 6.0}

    def water_status_text(self, view: View | None, now: datetime.datetime, *, for_step: bool = False) -> str:
        if not (s := self.water_summary(view, now))["vessels"]:
            return ""
        parts = []
        for v in s["vessels"]:
            tag = "%s（%s，在%s）" % (v["name"], v["id"], v["place"] or "船舱")
            if v["moved"]:
                parts.append("%s被%s" % (tag, "狂风刮进海里灌满海水了" if v["moved"].get("sea") else "大风吹翻滚到角落了，须先扶起挪回"))
            elif v["liters"] <= 0.05 or v["quality"] == "empty":
                parts.append("%s已经空了（没水）" % tag)
            else:
                r = v["liters"] / max(1.0, v["cap"])
                amt = "满桶" if r >= 0.85 else ("大半桶" if r >= 0.55 else ("约半桶" if r >= 0.35 else ("小半桶" if r >= 0.2 else "快见底了")))
                q = "干净淡水" if v["quality"] == "clean" else ("生雨水/混了雨水（须滤净烧开才能喝和做饭）" if v["quality"] == "raw_rain" else "发咸变浑的海风咸水（喝不得也不能做饭，只可杂用或倒掉刷净重打）")
                ice_s = "，已冻实须搬回化冻" if v["ice"] >= 0.7 else ("，桶面结了薄冰" if v["ice"] >= 0.25 else "")
                parts.append(("%s现余约 %.0f 升（%s，%s%s）" % (tag, v["liters"], amt, q, ice_s)) if for_step else ("%s里还有%s%s%s" % (tag, amt, q, ice_s)))
        tail = ("；眼下家里已经彻底没有可饮用做饭的淡水了，不能直接熬粥、煮汤或泡茶，得先啃不用水的干粮或去打水" if s["empty_all"] else
                "；眼下桶里的淡水全都冻实了，化开前暂不能直接舀水熬粥或泡茶，得先搬回船舱/炉边化冻" if s["all_frozen"] else
                "；眼下没有可直接生喝的干净淡水，生雨水必须先滤净烧开再用" if (s["clean_l"] <= 0.5 and s["raw_rain_l"] > 0.5) else
                "；干净淡水快见底了，白天找空去打水" if (s["low_clean"] and for_step) else "")
        return "家里淡水实况：" + "；".join(parts) + tail + "。"

    # ---------- 住处归属、未来与网页步骤编辑 ----------

    def where_of(self, item: dict, now: datetime.datetime) -> str:
        world = self.world
        if world is None or not hasattr(world, "home_at") or not world.homes():
            return ""
        flat_str, stages = fmt_time(now.replace(tzinfo=None)), item.get("stages") or ()
        if (wc := item.get("_where_cache")) is not None and wc[0] == len(stages) and wc[1] == flat_str[:10] and (not stages or str(stages[-1].get("at") or "") <= flat_str):
            return wc[2]
        ordered = stages if all(str(stages[i].get("at") or "") <= str(stages[i + 1].get("at") or "") for i in range(len(stages) - 1)) else sorted(stages, key=lambda s: str(s.get("at") or ""))
        last_kind, last_at = None, ""
        for st in ordered:
            if (st_at := str(st.get("at") or "")) > flat_str:
                break
            place, holder = str(st.get("place") or ""), str(st.get("holder") or "")
            if holder or place.split("·", 1)[0] in self.CARRIED_AREAS:
                if last_kind != "carried":
                    last_kind, last_at = "carried", st_at
            elif place or last_kind is None:
                last_kind, last_at = "placed", st_at
        if last_kind != "carried":
            return world.home_at(last_at) if last_kind == "placed" else ""
        if not (moves := sorted(t for m in world.moves_after(last_at) if (t := str((m.get("since") or m.get("at")) if isinstance(m, dict) else m[0] or "")) and t <= flat_str)):
            return ""
        s_dt, f_dt = parse_time(last_at), parse_time(moves[0])
        return "" if (s_dt is not None and f_dt is not None and f_dt - s_dt <= datetime.timedelta(hours=self.CARRY_ALONG_HOURS)) else world.home_at(last_at)

    def here(self, view: View, now: datetime.datetime) -> View:
        if self.world is None or not hasattr(self.world, "home_at") or not self.world.homes():
            return view
        flat = now.replace(tzinfo=None)
        home, shared = self.world.home_at(flat), getattr(view, "_shared", None)
        hkey = (home, fmt_time(flat))
        if isinstance(shared, dict) and (hit := shared.setdefault("here_cache", {}).get(hkey)) is not None:
            return hit
        keep = {k: v for k, v in view.items() if self.where_of(v, flat) in ("", home)}
        out = view if len(keep) == len(view) else View(keep, {a: k for a, k in view.alias.items() if k in keep}, shared=shared if isinstance(shared, dict) else None)
        if isinstance(shared, dict):
            shared["here_cache"][hkey] = out
        return out

    def future(self, now: datetime.datetime) -> list:
        with self._lock:
            if self.world is None:
                return []
            bots, flat, data = set(self._bots_tuple()), now.replace(tzinfo=None), self._load()
            known = {str(x.get("id")) for x in data.get("items") or ()} | {str(k) for k in (data.get("alias") or ())}
            rows, found, later = [], {}, []
            read_entries = self.world.entries_ro if hasattr(self.world, "entries_ro") else self.world.entries
            for back in (1, 0, -1):
                day = (flat.date() - datetime.timedelta(days=back)).isoformat()
                for e in read_entries(day):
                    if e.get("stopped") or (bots and str(e.get("who")) not in bots) or ((end := parse_time(e.get("end"))) is not None and end <= flat):
                        continue
                    steps = [x for x in (e.get("things") or ()) if isinstance(x, dict)] + [dict(x, cat=x.get("cat") or CAT_ITEM) for x in (e.get("items") or ()) if isinstance(x, dict)]
                    if not steps:
                        continue
                    total_steps = len(clean_steps(e.get("steps")))
                    made = {"ref": "%s/%s" % (day, e.get("id")), "date": day, "entry": str(e.get("id")), "who": str(e.get("who")),
                            "start": str(e.get("start") or ""), "end": str(e.get("end") or ""), "doing": clean_text(e.get("doing"), 60), "going": (st := parse_time(e.get("start"))) is not None and st <= flat}
                    for step in steps:
                        rno = step_no(step.get("step"))
                        if (fin := step_finished_at(e, min(rno, total_steps) if (rno and total_steps > 0) else 0)) is not None and fin <= flat:
                            continue
                        if (tid := str(step.get("new") or "").strip()) and tid not in known and tid not in found:
                            found[tid] = {"id": tid, "cat": norm_cat(step.get("cat"), step.get("kind")), "at": fmt_time(fin) if fin is not None else str(e.get("end") or e.get("start") or ""), "step": dict(step), "made": made, "later": []}
                            rows.append(found[tid])
                        elif not tid and step.get("id"):
                            later.append((str(step["id"]), made, dict(step)))
            for tid, made, step in later:
                if (row := found.get(tid)) is not None and made["start"] >= row["made"]["start"] and made["ref"] != row["made"]["ref"]:
                    row["later"].append({"made": made, "step": step})
            return rows

    def entry_steps(self, raws, old, now: datetime.datetime) -> list:
        with self._lock:
            old = [x for x in (old or ()) if isinstance(x, dict)]
            if not isinstance(raws, list):
                return [dict(x) for x in old]
            shelf, future_food = self.view(now), {r["id"] for r in self.future(now) if r["cat"] == CAT_FOOD}
            old_new, old_ids = {str(x.get("new")) for x in old if x.get("new")}, {str(x.get("id")) for x in old if x.get("id")}
            dump = lambda s: json.dumps(s, ensure_ascii=False, sort_keys=True)
            is_item = lambda s: norm_cat(s.get("cat"), s.get("kind")) == CAT_ITEM or (bool(s.get("id")) and (f := shelf.find(s.get("id"))) is not None and cat_of(f) == CAT_ITEM)
            old_items, keys, out = {dump(x) for x in old if is_item(x)}, {}, []
            for raw in raws:
                if isinstance(raw, dict) and not is_item(raw) and (k := str(raw.get("new") or "").strip()) and norm_step(raw.get("what")) in START_STEPS and clean_text(raw.get("name"), MAX_NAME) and k not in keys:
                    keys[k] = k if k in old_new else self.reserve_id(CAT_FOOD)
            resolve = lambda tok: "" if not (t := str(tok or "").strip()) else (keys[t] if t in keys else ((str(f.get("id")) if cat_of(f) == CAT_FOOD else "") if (f := shelf.find(t)) is not None else (t if t in future_food or t in old_ids or t in old_new else "")))
            for raw in raws:
                if not isinstance(raw, dict):
                    continue
                if is_item(raw):
                    out.append(dict(raw)) if dump(raw) in old_items else None
                    continue
                what, key = norm_step(raw.get("what")), str(raw.get("new") or "").strip()
                if key:
                    if key not in keys:
                        continue
                    tid = keys[key]
                    step = {"new": tid, "name": clean_text(raw.get("name"), MAX_NAME), "kind": norm_kind(raw.get("kind")), "origin": clean_text(raw.get("origin"), MAX_ORIGIN),
                            "from": [x for x in dict.fromkeys(resolve(t) for t in raw.get("from") or ()) if x and x != tid]}
                elif (tid := resolve(raw.get("id"))) and what in MID_STEPS + END_STEPS:
                    step = {"id": tid, **({"into": into} if (into := resolve(raw.get("into"))) and into != tid else {})}
                else:
                    continue
                plc = _place_text(raw.get("place"))
                keep, spot = split_keep(raw.get("keep"), raw.get("spot"), plc)
                ck = str(raw.get("cook") or "").strip().lower()
                step.update(what=what, left=clean_text(raw.get("left"), MAX_LEFT), place=plc, keep=keep, spot=spot, state=norm_state(raw.get("state")), cook=ck if ck in COOK_WAYS else "",
                            amount=clean_text(raw.get("amount"), MAX_LEFT), used=clean_text(raw.get("used"), MAX_LEFT), note=clean_text(raw.get("note"), MAX_NOTE),
                            fresh_note=clean_text(raw.get("fresh_note"), MAX_NOTE), taste_note=clean_text(raw.get("taste_note"), MAX_NOTE), step=step_no(raw.get("step")) or "",
                            **({"weather": cond} if (cond := weathering.clean_conditions(raw.get("weather"))) else {}))
                out.append({k: v for k, v in step.items() if v not in ("", None, []) or k == "left"})
            return out

    def edit_entry_step(self, entry_things, thing_id, guard: dict, fields: dict, now: datetime.datetime) -> tuple:
        with self._lock:
            old, shelf = [dict(x) for x in entry_things or () if isinstance(x, dict)], self.view(now)
            if (item := shelf.find(thing_id)) is None:
                return None, "没有 %s 这一件" % thing_id
            cat, tid = cat_of(item), str(item.get("id"))
            what = norm_step(guard.get("what"), cat)
            hits = [i for i, x in enumerate(old) if (tok := str(x.get("new") or x.get("id") or "").strip()) and (f := shelf.find(tok)) is not None and str(f.get("id")) == tid and norm_step(x.get("what"), cat) == what]
            nth = _clamp_num(guard.get("nth") or 0, -1, 9999, as_int=True) or 0
            if hits:
                idx = hits[min(nth, len(hits) - 1)]
            elif cat == CAT_FOOD and what in USE_STEPS and guard.get("into"):
                old.append({"id": tid, "what": what, "into": str(guard["into"])})
                idx = len(old) - 1
            else:
                return None, "世界线那一段里找不到这一步了，刷新一下再改"
            keys = (("what", "left", "amount", "used", "place", "keep", "spot", "state", "weather", "note", "fresh_note", "taste_note") if cat == CAT_FOOD
                    else ("what", "into", "place", "holder", "state", "owner", "weather", "amount", "used", "left", "purpose", "note"))
            target = {**old[idx], **{k: fields[k] for k in keys if fields.get(k) is not None}}
            starts, mids, ends = steps_of(cat)
            if cat == CAT_FOOD:
                if len(fixed := self.entry_steps([target], entry_things, now)) != 1:
                    return None, "这样改对不上：第一步得是%s，后面的步不能是这几种" % " / ".join(starts)
                old[idx] = fixed[0]
            else:
                target["what"] = norm_step(target.get("what"), cat)
                if target.get("new") and target["what"] not in starts:
                    return None, "第一步得是%s" % " / ".join(starts)
                if not target.get("new") and target["what"] not in mids + ends:
                    return None, "这一步得是%s" % " / ".join(dict.fromkeys(mids + ends))
                if "place" in target:
                    target["place"] = _place_text(target.get("place"))
                if "weather" in target:
                    if cond := weathering.clean_conditions(target.get("weather")):
                        target["weather"] = cond
                    else:
                        target.pop("weather", None)
                for k, lim in (("state", MAX_ITEM_STATE), ("holder", 12), ("owner", 12), ("note", MAX_NOTE)):
                    if k in target:
                        target[k] = clean_text(target.get(k), lim)
                if "into" in target:
                    if (iv := clean_text(target.get("into"), 24)) and iv != tid:
                        if target["what"] == "收进" and self.would_cycle_container(tid, iv, shelf):
                            return None, "不能循环套娃收进彼此（%s ↔ %s）" % (tid, iv)
                        target["into"] = iv
                    else:
                        target.pop("into", None)
                old[idx] = {k: v for k, v in target.items() if v not in ("", None)}
            return old, ""

    # ---------- 天气/炉火缓存、库存快照与新鲜度 ----------

    @staticmethod
    def _digest(value) -> str | None:
        try: return hashlib.sha1(json.dumps(value, ensure_ascii=False, sort_keys=True, default=repr).encode("utf-8")).hexdigest()
        except Exception: return None

    def _weathers_sig(self, now: datetime.datetime | None = None, *, fresh: bool = False) -> tuple[dict, str]:
        with self._lock:
            key = fmt_time(now) if now is not None else ""
            if not fresh and self._weather_cache is not None and self._weather_cache[0] == key: return self._weather_cache[1], self._weather_cache[2]
            try: raw = self.weather_fn() if self.weather_fn else {}
            except Exception: raw = {}
            data = raw if isinstance(raw, dict) else {}
            sig = self._digest(data) or ""
            self._weather_cache = (key, data, sig)
            return data, sig

    def _weather_fn(self, flat: datetime.datetime):
        weathers, w_sig = self._weathers_sig(flat)
        w_key = (flat.date().isoformat(), w_sig)
        if (c := getattr(self, "_weather_fn_cache", None)) is not None and c[0] == w_key: return c[1]
        known = [weathers[k] for k in sorted(weathers) if k <= flat.date().isoformat()]
        fallback, day_memo, hr_memo = known[-1] if known else "多云", {}, {}

        def weather_of(d):
            if isinstance(d, datetime.datetime):
                dd = d.date()
                hk = (dd, d.hour)
                val = hr_memo.get(hk)
                if val is None:
                    base_d = day_memo.get(dd)
                    if base_d is None:
                        base_d = str(weathers.get(dd.isoformat()) or fallback)
                        day_memo[dd] = base_d
                    val = weather_mod.hourly_text(base_d, d)
                    hr_memo[hk] = val
                return val
            val = day_memo.get(d)
            if val is None:
                val = str(weathers.get(d.isoformat()) or fallback)
                day_memo[d] = val
            return val

        self._weather_fn_cache = (w_key, weather_of)
        return weather_of

    def _fire_windows(self, flat: datetime.datetime) -> list:
        if self.world is None: return []
        from .world_index import get_world_index
        key = (flat.date().isoformat(), self._world_rev())
        if (c := getattr(self, "_fire_win_cache", None)) is not None and c[0] == key: return c[1]
        has_h = hasattr(self.world, "home_at")
        wins = [(tr.start, tr.end + datetime.timedelta(hours=4 if tr.stove == "wood" else 2)) for tr in get_world_index(self.world, flat, window_days=SCAN_DAYS + 2).stove_tracks if not has_h or self.world.home_at(tr.start) == "海边小镇"]
        self._fire_win_cache = (key, wins)
        return wins

    def inventory_snapshot(self, now: datetime.datetime, shelf=None) -> dict:
        flat = now.replace(tzinfo=None)
        shelf = self.here(self.view(flat), flat) if shelf is None else shelf
        fresh_k = {"生鱼虾水产", "生肉禽肉", "生内脏", "禽蛋类", "鲜水豆腐", "豆干千张", "娇嫩细叶菜", "耐储大叶菜", "茄果瓜豆菜", "菌菇类", "耐储根茎瓜菜"}
        snap = {"wood_kg": 0.0, "hardwood_kg": 0.0, "has_unsplit_wood": False, "charcoal_g": 0.0, "fresh_food_count": 0, "cooked_food_count": 0,
                "has_winter_gear": False, "has_thick_quilt": False, "has_stove_ash": False, "has_edible_oil": False, "has_salt": False, "spoiled_food_count": 0}
        day_text, home_at = self._weather_helpers(flat)
        fire_lit_fn = self._fire_lit_fn(flat)
        for it in self._local_items(shelf.values(), flat):
            if is_ended(it) is not None: continue
            tags, kd = set(it.get("tags") or ()), str(it.get("kind") or "")
            if cat_of(it) == CAT_FOOD:
                snap["fresh_food_count"] += kd in fresh_k
                snap["cooked_food_count"] += kd in SAVORY_COOK_KINDS
                snap["has_edible_oil"] |= self._is_edible_oil(it)
                snap["has_salt"] |= self._is_salt_staple(it)
                fr = self.fresh_now(it, flat, shelf) or {}
                snap["spoiled_food_count"] += bool(fr.get("bad") or fr.get("level") in ("坏了", "spoiled", "bad", "rotten"))
            else:
                snap["has_winter_gear"] |= "winter_coat" in tags
                snap["has_thick_quilt"] |= "thick_quilt" in tags
                snap["has_stove_ash"] |= "stove_ash" in tags
                if ("charcoal" in tags or is_charcoal(it)) and (m := measure(it)) and m.get("unit") in ("克", "g", "千克", "公斤", "kg"):
                    snap["charcoal_g"] += float(m.get("left") or 0.0) * (1000.0 if m["unit"] in ("千克", "公斤", "kg") else 1.0)
                elif "wood" in tags or weathering.fuel_item(it):
                    meta, si = weathering.wood_fuel_meta(it, flat), stock(it) or {}
                    snap["has_unsplit_wood"] |= "unsplit_wood" in tags or meta.get("tier") == "unsplit_log"
                    if (kg := float(si.get("left") or 0.0) if si.get("unit") == "公斤" else 0.0) > 0 and weathering.usable_stove_wood(it, flat, day_text, home_at, fire_lit_fn=fire_lit_fn):
                        snap["wood_kg"] += kg
                        snap["hardwood_kg"] += kg if ("hardwood" in tags or meta.get("tier") == "hardwood") else 0.0
        snap["wood_kg"], snap["hardwood_kg"], snap["charcoal_g"] = round(snap["wood_kg"], 2), round(snap["hardwood_kg"], 2), round(snap["charcoal_g"], 1)
        return snap

    def _fire_lit_fn(self, flat: datetime.datetime):
        if self.world is None or (hasattr(self.world, "home_at") and self.world.home_at(flat) != "海边小镇"): return None
        key = (flat.date().isoformat(), self._world_rev())
        if self._fire_lit_cache is not None and self._fire_lit_cache[0] == key: return self._fire_lit_cache[1]
        if not (wins := self._fire_windows(flat)):
            fn = lambda _m: False
        else:
            merged: list[tuple[datetime.datetime, datetime.datetime]] = []
            for lo, hi in sorted(wins, key=lambda x: x[0]):
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi)) if (merged and lo <= merged[-1][1]) else (merged.append((lo, hi)) or merged[-1])
            starts, ends = [a for a, _ in merged], [b for _, b in merged]
            fn = lambda m: (i := bisect.bisect_right(starts, m) - 1) >= 0 and m <= ends[i]
        self._fire_lit_cache = (key, fn)
        return fn

    def _cabin_delta_fn(self, flat: datetime.datetime):
        if self.world is None or (hasattr(self.world, "home_at") and self.world.home_at(flat) != "海边小镇"): return None
        with self._lock:
            key = (flat.date().isoformat(), self._world_rev(), self._weathers_sig(flat)[1])
            if (c := getattr(self, "_cabin_curve_cache", None)) is not None and c[0] == key: return c[1]
            raw_w = self._weather_fn(flat)
            _, eval_at = weather_mod.build_cabin_curve(self.world, flat.date() - datetime.timedelta(days=SCAN_DAYS), flat.date() + datetime.timedelta(days=2), lambda d: weather_mod.split(raw_w(d))[1], home="海边小镇")
            memo: dict[tuple, float] = {}
            def delta_of(m: datetime.datetime) -> float:
                mk = (m.year, m.month, m.day, m.hour, m.minute)
                if mk not in memo:
                    if len(memo) > 8192: memo.clear()
                    memo[mk] = eval_at(m)[0]
                return memo[mk]
            self._cabin_curve_cache = (key, delta_of)
            return delta_of

    def _eval_food_locked(self, item: dict, now: datetime.datetime, view, *, full: bool) -> dict:
        flat_min = now.replace(tzinfo=None, second=0, microsecond=0)
        shared = getattr(view, "_shared", None) if view is not None else None
        vkey = (fmt_time(flat_min), str(item.get("id") or id(item)), self._revision)
        p_cache = shared.setdefault("food_profiles", {}) if isinstance(shared, dict) else (view.__dict__.setdefault("_food_profiles", {}) if view is not None else None)
        f_cache = shared.setdefault("fresh_now", {}) if isinstance(shared, dict) else None
        put_v = lambda val: (p_cache.__setitem__(vkey, val) if (full and p_cache is not None) else (f_cache.__setitem__(vkey, val["fresh"]) if (not full and f_cache is not None) else None), val if full else val["fresh"])[1]
        if p_cache is not None and vkey in p_cache:
            return p_cache[vkey] if full else p_cache[vkey]["fresh"]
        if not full and f_cache is not None and vkey in f_cache:
            return f_cache[vkey]
        if is_ended(item):
            return put_v({"fresh": {"x": 0.0, "level": "没了", "word": KINDS.get(str(item.get("kind") or ""), KINDS[DEFAULT_KIND])[1], "bad_since": None, "hurry_at": None, "bad_at": None, "events": []}, "taste": {"rows": [], "left": None}})
        fn, tn = manual_notes(item)
        if fn or tn:
            live = str(((item.get("stages") or [{}])[-1]).get("keep") or "") == "活养着"
            return put_v({"fresh": {"x": 0.0, "level": "活养着" if live else "还新鲜", "word": "", "bad_since": None, "hurry_at": None, "bad_at": None, "events": [], "manual": True, "text": fn},
                          "taste": {"rows": [{"key": "manual", "level": 0, "text": tn, "fix": "", "danger": False}] if tn else [], "left": 1.0 if tn else None, "manual": True}})
        sim_key, stable_key = self._sim_keys(item, flat_min, view)
        for k in (sim_key, stable_key):
            if k is None:
                continue
            if not full and k in self._fresh_now_cache:
                self._fresh_now_cache.move_to_end(k)
                return put_v({"fresh": dict(self._fresh_now_cache[k]), "taste": {"rows": [], "left": None}})
            if k in self._sim_cache:
                self._sim_cache.move_to_end(k)
                hit = self._sim_cache[k]
                return put_v({"fresh": dict(hit["fresh"]), "taste": dict(hit["taste"])})
        w_of = self._weather_fn(flat_min)
        if self.world is not None and hasattr(self.world, "homes") and self.world.homes() and (wh := self.where_of(item, flat_min)) and wh != self.world.home_at(flat_min):
            tag, base_w = ("" if wh in ("", "穗织") else "%s::" % wh), w_of
            tag_cache = getattr(self, "_tagged_weather_fn_cache", None)
            if not isinstance(tag_cache, dict):
                tag_cache = self._tagged_weather_fn_cache = {}
            tkey = (id(base_w), tag)
            w_of = tag_cache.get(tkey)
            if w_of is None:
                if len(tag_cache) > 16:
                    tag_cache.clear()
                tmemo = {}

                def _tagged_w(d, _tag=tag, _bw=base_w, _tm=tmemo):
                    dk = (d.date(), d.hour) if isinstance(d, datetime.datetime) else d
                    val = _tm.get(dk)
                    if val is None:
                        val = _tag + str(_bw(d) or "").split("::", 1)[-1]
                        _tm[dk] = val
                    return val

                w_of = _tagged_w
                tag_cache[tkey] = w_of
        idx_obj = None
        if full and view is not None:
            holder = shared if isinstance(shared, dict) else view.__dict__
            if (ci := holder.get("_food_index")) is None or ci[0] != flat_min:
                ci = holder["_food_index"] = (flat_min, SpaceIndex(view.values(), flat_min))
            idx_obj = ci[1]
        hours, word = KINDS.get(str(item.get("kind") or ""), KINDS[DEFAULT_KIND])
        sim = simulate(item, hours, flat_min, w_of, index=idx_obj, quality=full, lookahead_days=LOOKAHEAD_DAYS if full else 0, fire_lit_fn=self._fire_lit_fn(flat_min), cabin_delta_fn=self._cabin_delta_fn(flat_min))
        xv = round(sim["frac"], 3)
        lvl = "活养着" if sim["alive"] else ("坏了" if sim["frac"] >= 1.0 else ("还新鲜" if xv < SOON_AT else ("还行" if xv < HURRY_AT else "快不行了")))
        fresh = {"x": xv, "level": lvl, "word": word, "bad_since": sim["bad_since"], "hurry_at": sim["hurry_at"] if full else None, "bad_at": sim["bad_at"] if full else None, "events": sim["events"]}
        taste = {"rows": sim.get("quality") or [], "left": sim.get("texture")} if (full and cat_of(item) == CAT_FOOD) else {"rows": [], "left": None}
        if sim_key is not None:
            bs = fresh.get("bad_since")
            long_bad = lvl == "坏了" and isinstance(bs, datetime.datetime) and (flat_min - bs.replace(tzinfo=None)).total_seconds() >= 10800
            lru, stored = (self._sim_cache, {"fresh": dict(fresh), "taste": dict(taste)}) if full else (self._fresh_now_cache, dict(fresh))
            self._put_lru(lru, sim_key, stored, self._sim_cache_max)
            if stable_key is not None and (long_bad or (lvl in ("还新鲜", "活养着") and xv < 0.75 and (not full or (not taste["rows"] and (fresh["bad_at"] is None or (isinstance(fresh["bad_at"], datetime.datetime) and (fresh["bad_at"] - flat_min).total_seconds() > 86400)))))):
                self._put_lru(lru, stable_key, stored, self._sim_cache_max)
        return put_v({"fresh": fresh, "taste": taste})

    def fresh_now(self, item: dict, now: datetime.datetime, view=None) -> dict:
        with self._lock: return self._eval_food_locked(item, now, view, full=False)
    def profile(self, item: dict, now: datetime.datetime, view=None) -> dict:
        with self._lock: return self._eval_food_locked(item, now, view, full=True)
    def freshness(self, item: dict, now: datetime.datetime) -> dict: return self.profile(item, now)["fresh"]
    def taste(self, item: dict, now: datetime.datetime, view=None) -> dict: return self.profile(item, now, view)["taste"]
    def quality(self, item: dict, now: datetime.datetime, view=None) -> list: return self.taste(item, now, view)["rows"]
    @staticmethod
    def taste_text(quality: list, limit: int = 4) -> str: return "；".join(r["text"] + ("（%s）" % r["fix"] if r.get("fix") and (r["level"] >= 1 or r.get("danger")) else "") for r in quality[:limit])
    def history(self, item: dict, now: datetime.datetime, view: View, label_fn=None) -> str: return self._format_history(item, now, view, label_fn)
    def item_history(self, item: dict, view: View, label_fn=None) -> str: return self._format_history(item, None, view, label_fn)
    def untouched_master_foods(self, now: datetime.datetime, *, min_minutes: int = MASTER_UNTOUCHED_MINUTES, max_minutes: int = MASTER_UNTOUCHED_MAX_MINUTES) -> list[dict]: return master_untouched_foods(self.view(now), now.replace(tzinfo=None), min_minutes=min_minutes, max_minutes=max_minutes)
    def validate_entries(self, entries: list) -> list: return []
    def check_stage(self, thing_id, stage: dict) -> str:
        with self._lock: return "没有 %s 这一件" % thing_id if (it := self.get(thing_id)) is None else insert_stage(copy.deepcopy(it), clean_stage(stage, cat_of(it)))

    def _sim_keys(self, item: dict, flat_min: datetime.datetime, view) -> tuple[tuple | None, tuple | None]:
        shared = getattr(view, "_shared", None) if view is not None else None
        if view is None:
            fires_raw = self._fire_windows(flat_min) if self.world is not None else ()
            fires = hashlib.sha1(repr(fires_raw).encode("utf-8")).hexdigest()[:12] if fires_raw else ""
            shelf, weathers = "", self._weathers_sig(flat_min)[1]
        else:
            holder = shared if isinstance(shared, dict) else view.__dict__
            if (c := holder.get("_food_env_digest")) is None or c[0] != flat_min:
                # 仅按活跃食物布局与真实炉火窗口作环境指纹，彻底避免无关世界线段改动 world_rev 时击穿全部 79 件食物缓存
                food_sig_rows = []
                for k, v in view.items():
                    if isinstance(v, dict) and cat_of(v) == CAT_FOOD and not is_ended(v):
                        sts = v.get("stages") or ()
                        lst = sts[-1] if sts else {}
                        food_sig_rows.append((str(k), len(sts), lst.get("at"), lst.get("place"), lst.get("spot"), lst.get("keep")))
                food_sig = hashlib.sha1(repr(food_sig_rows).encode("utf-8")).hexdigest()[:12]
                fires_raw = self._fire_windows(flat_min) if self.world is not None else ()
                fires_sig = hashlib.sha1(repr(fires_raw).encode("utf-8")).hexdigest()[:12] if fires_raw else ""
                c = holder["_food_env_digest"] = (flat_min, food_sig, self._weathers_sig(flat_min)[1], fires_sig)
            shelf, weathers, fires = c[1], c[2], c[3]
            if shelf is None:
                return None, None
        tid = str(item.get("id") or "")
        sts = item.get("stages") or ()
        lst = sts[-1] if sts else {}
        mine = (tid, len(sts), lst.get("at"), lst.get("keep"), lst.get("spot"), lst.get("place"), lst.get("state"), item.get("_weather") or "") if (isinstance(shared, dict) and shared.get("base_sig") and tid) else self._digest(item)
        return (None, None) if (mine is None or weathers is None or fires is None) else (("m", flat_min, mine, shelf, weathers, fires), ("s15", flat_min.replace(minute=(flat_min.minute // 15) * 15), mine, shelf, weathers, fires))

    def count_active(self, now: datetime.datetime) -> tuple[int, int]:
        flat = now.replace(tzinfo=None)
        homes = self.world.homes() if (self.world is not None and hasattr(self.world, "homes")) else ()
        here_home, fn, itn = self.world.home_at(flat) if homes else "", 0, 0
        for it in self.view(flat).values():
            if not is_ended(it) and (not homes or (self.where_of(it, flat) or "带在身上") in ("带在身上", here_home)):
                itn += cat_of(it) == CAT_ITEM
                fn += cat_of(it) != CAT_ITEM
        return fn, itn

    def fresh_text(self, item: dict, now: datetime.datetime, info: dict | None = None) -> str:
        info = info or self.freshness(item, now)
        if info.get("manual"):
            return str(info.get("text") or "放得住")
        lvl, word = info["level"], info["word"]
        if lvl == "没了":
            end = is_ended(item) or {}
            return "已经没了（%s %s）" % (str(end.get("at"))[5:16], end.get("what"))
        if lvl == "活养着":
            return "活养着"
        if lvl == "坏了":
            return "按时间算已经%s了%s" % (word, "（大约%s起）" % when_text(info["bad_since"], now) if info["bad_since"] else "")
        return "放得住" if (ba := info["bad_at"]) is None else ("还新鲜，大约能放到%s" % when_text(ba, now) if lvl == "还新鲜" else "%s，大约%s就%s了" % ("还行" if lvl == "还行" else "快不行了", when_text(ba, now), word))

    # ---------- 容器、人类可读展示与全库检索 ----------

    @staticmethod
    def _who(value, label_fn) -> str: return "、".join("主人" if t == "master" else (label_fn(t) if label_fn else "") or t for t in (x.strip() for x in str(value or "").split(",") if x.strip()))
    @staticmethod
    def keep_text(stage: dict) -> str: cover, spot = split_keep(stage.get("keep"), stage.get("spot"), stage.get("place")); return "、".join(x for x in (cover, spot if spot != DEFAULT_SPOT else "") if x)
    @staticmethod
    def owner_of(item: dict) -> str: return next((str(s["owner"]) for s in reversed(item.get("stages") or ()) if s.get("owner")), str(item.get("owner") or ""))
    @staticmethod
    def _nm_of(view: View, x) -> str: return "%s %s" % (it.get("id"), it.get("name")) if (it := view.find(x)) else str(x)
    @staticmethod
    def _gone_tail(gone: list, gone_max: int) -> str: return ("\n最近一天没了的：\n" + "\n".join("- " + b for _, b in sorted(gone, key=lambda x: x[0])[-gone_max:])) if gone else ""
    @staticmethod
    def contained_in(container_id: str, view: View) -> list[dict]: cid = str(container_id or "").strip(); return sorted((x for x in view.values() if isinstance(x, dict) and cat_of(x) == CAT_ITEM and is_ended(x) is None and container_of(x) == cid), key=lambda x: str(x.get("created") or "")) if (cid and view is not None) else []
    def _where(self, stage: dict, label_fn) -> str: p, h = str(stage.get("place") or ""), str(stage.get("holder") or ""); return "%s在%s手上" % (p + "，" if p else "", self._who(h, label_fn)) if h else p
    @staticmethod
    def progress_of(stages: list) -> dict | None:
        if not stages or stages[0].get("what") != "开始做":
            return None
        later = [x for x in stages[1:] if x.get("what") in ("做了一截", "做好了")]
        return ([x for x in later if x.get("what") == "做好了"] or later or [None])[-1]

    @staticmethod
    def left_text(item: dict) -> str:
        if (info := measure(item)) is not None:
            return "还剩 %s%s" % (fmt_amount(info["left"], info["unit"]), "，快用完了" if info["low"] else "")
        last = (item.get("stages") or [{}])[-1]
        fresh = last.get("what") in START_STEPS
        return (raw if (fresh or raw.startswith(("剩", "还剩"))) else "剩" + raw) if (raw := str(last.get("left") or "")) else ("多少没说" if fresh else "剩多少没说")

    def would_cycle_container(self, item_id: str, target_cid: str, view=None) -> bool:
        tid, cur = str(item_id or "").strip(), str(target_cid or "").strip()
        if not tid or not cur:
            return False
        seen = {tid}
        for _ in range(16):
            if cur in seen:
                return True
            seen.add(cur)
            obj = (view.get(cur) if isinstance(view, dict) else None) or self.get(cur)
            if not isinstance(obj, dict) or is_ended(obj) is not None or not (cur := container_of(obj)):
                return False
        return True

    @classmethod
    def container_item_of(cls, item: dict, view: View) -> dict | None:
        tid, cid = str((item or {}).get("id") or "").strip(), container_of(item)
        if not cid or cid == tid or view is None or (cont := view.get(cid)) is None or is_ended(cont) is not None:
            return None
        cur, seen = container_of(cont), {tid, cid}
        for _ in range(12):
            if not cur or cur in seen:
                return None if cur == tid and tid < cid else cont
            seen.add(cur)
            p = view.get(cur)
            cur = container_of(p) if isinstance(p, dict) and is_ended(p) is None else ""
        return cont

    def line(self, item: dict, now: datetime.datetime, view: View, label_fn=None) -> str:
        if cat_of(item) == CAT_ITEM:
            return self.item_line(item, view, label_fn)
        stages = item.get("stages") or [{}]
        first, last = stages[0], stages[-1]
        tags = [str(item.get("kind") or DEFAULT_KIND)] + (["用 %s 做的" % "、".join(self._nm_of(view, x) for x in item["from"])] if item.get("from") else [])
        where = "，".join(x for x in (last.get("place"), self.keep_text(last), last.get("state") if last.get("state") != DEFAULT_STATE else "") if x)
        came = "%s %s%s%s" % (str(first.get("at"))[5:16], self._who(first.get("by"), label_fn), first.get("what"), "（%s）" % item["origin"] if item.get("origin") else "")
        prof = self.profile(item, now, view)
        parts = [self.left_text(item), *([where] if where else ()), came, self.fresh_text(item, now, prof["fresh"]),
                 *(["口感：" + t] if (t := self.taste_text(prof["taste"]["rows"], 3)) else ()), *(["按天气算，此刻：%s" % item["_weather"]] if item.get("_weather") else ())]
        return "%s %s〔%s〕：%s" % (item.get("id"), item.get("name"), "；".join(tags), "｜".join(parts))

    def item_line(self, item: dict, view: View, label_fn=None, *, expand_container: str = "auto") -> str:
        stages = item.get("stages") or [{}]
        first, last, tags = stages[0], stages[-1], [str(item.get("kind") or "东西")]
        if self.is_secret(item):
            own = self.owner_of(item) or (str(item.get("secret_for")) if isinstance(item.get("secret_for"), str) else "")
            return "%s %s〔%s〕：%s" % (item.get("id"), item.get("name"), "；".join(tags), "｜".join([x for x in (str(item.get("look") or ""), self._where(last, label_fn), "归%s" % self._who(own, label_fn) if own else "") if x] + ["私人物品，内容不可见"]))
        if item.get("from"):
            tags.append("用 %s 做的" % "、".join(self._nm_of(view, x) for x in item["from"]))
        if any(x.get("what") == "做好了" for x in stages):
            tags.append("已做好")
        if weathering.fuel_item(item):
            fm = weathering.wood_fuel_meta(item)
            tags.extend(x for x in ({"hardwood": "硬木粗柴·可夹闷炭", "kindling": "细枝引火·烧完化灰", "unsplit_log": "整段原木·未劈"}.get(fm["tier"]), fm["source_label"]) if x)
        came = item.get("origin") or "%s %s%s" % (str(first.get("at"))[5:16], self._who(first.get("by"), label_fn), first.get("what"))
        owner, look, state, seal = self.owner_of(item), str(item.get("look") or ""), str(last.get("state") or ""), self.seal_text(item, label_fn)
        state = "" if (seal and re.search(r"封|拆", state)) else state
        if (made := self.progress_of(stages)) is not None:
            came += ("（起头时：%s）" % look) if look else ""
            look = "%s %s%s" % (str(made.get("at"))[5:16], made.get("what"), "：" + dn if (dn := str(made.get("state") or "").strip()) else "")
        cp = self.container_item_of(item, view)
        parts = [x for x in (look, "" if state and state in look else state, seal, ("收在 %s %s 内" % (cp.get("id"), cp.get("name"))) if cp is not None else self._where(last, label_fn), came, "归%s" % self._who(owner, label_fn) if owner else "") if x]
        cap, contained, sub_lines = capacity_of(item), self.contained_in(str(item.get("id") or ""), view) if (capacity_of(item) > 0 or view is not None) else [], []
        if cap > 0 or contained:
            brief = "、".join(f"{k}×{n}" for k, n in Counter(str(s.get("kind") or "物件") for s in contained).most_common(4))
            cap_txt, is_near = (f"{len(contained)}/{cap}件" if cap > 0 else f"{len(contained)}件"), (cap > 0 and len(contained) >= max(1, int(cap * 0.8)))
            flag = "【已满/塞不下了，须先翻拣清理】" if (cap > 0 and len(contained) >= cap) else ("（快满了）" if is_near else "")
            if not contained:
                parts.append(f"空容器（容量 {cap} 件）")
            elif expand_container == "none":
                parts.append(f"内收 {cap_txt}{flag}（{brief}；看每件原话/明细请用 look_things 查 {item.get('id')}）")
            else:
                parts.append(f"内收 {cap_txt}{flag}（{brief}）")
                if expand_container == "detail" or (expand_container == "auto" and is_near):
                    for s in contained:
                        sl = str(s.get("look") or "").strip()
                        meta = "；".join(x for x in (str(s.get("created") or "")[5:10], "私人物品，内容不可见" if self.is_secret(s) else (sl[:26] + "…" if len(sl) > 26 else sl)) if x)
                        sub_lines.append(f"    · {s.get('id')} {s.get('name')}" + (f"（{meta}）" if meta else ""))
                else:
                    sub_lines.append("    · 内含（取出/清理请认准编号）：" + "、".join(f"{s.get('id')} {s.get('name')}" + (f"({d})" if (d := str(s.get("created") or "")[5:10]) else "") for s in contained))
        if (ql := stock(item)) is not None:
            parts.append("现余 %s%s%s" % (_num_text(ql["left"]), ql["unit"], "，快用完了" if ql.get("low") else ""))
        if item.get("_weather"):
            parts.append("按天气算，此刻：%s" % item["_weather"])
        head = "%s %s〔%s〕：%s" % (item.get("id"), item.get("name"), "；".join(tags), "｜".join(parts))
        return head + "\n" + "\n".join(sub_lines) if sub_lines else head

    def _format_history(self, item: dict, now: datetime.datetime | None, view: View, label_fn=None) -> str:
        is_item = cat_of(item) == CAT_ITEM
        head = "%s %s〔%s〕" % (item.get("id"), item.get("name"), item.get("kind") or ("东西" if is_item else DEFAULT_KIND))
        if is_item and self.is_secret(item):
            last, own = (item.get("stages") or [{}])[-1], self.owner_of(item) or (str(item.get("secret_for")) if isinstance(item.get("secret_for"), str) else "")
            nb = [x for x in (self._where(last, label_fn), "归%s" % self._who(own, label_fn) if own else "") if x]
            return "\n".join([head, *(["样子：%s" % item["look"]] if item.get("look") else ()), "现在：%s" % ("｜".join(nb) or "在家里，在哪没说"), "这是%s私人物品，内容不可见。" % (("%s的" % self._who(own, label_fn)) if own else "")])
        lines, stages, seal = [head + ("：%s" % item["origin"] if item.get("origin") else "")], item.get("stages") or [], self.seal_text(item, label_fn) if is_item else ""
        if is_item:
            if item.get("look"):
                lines.append("%s：%s" % ("起头时的样子" if self.progress_of(stages) is not None else "样子", item["look"]))
            if seal:
                lines.extend([seal, *(["里面：%s" % item["inside"]] if (item.get("_opened") and item.get("inside")) else ())])
        if item.get("from"):
            lines.append("用这几件做的：%s" % "、".join(self._nm_of(view, x) for x in item["from"]))
        info = measure(item)
        counted = {id(s): (u, l) for s, u, l in (info or {}).get("rows") or ()}
        for idx, st in enumerate(stages):
            who = self._who(st.get("by"), label_fn)
            bits = [self._where(st, label_fn), st.get("state")] if is_item else (["%s %s" % ("收进了" if st.get("what") == "收进" else "做进了", self._nm_of(view, st["into"]))] if st.get("into") else [])
            if info is not None and id(st) in counted:
                u, l = counted[id(st)]
                w = st.get("what")
                bits.append("一共 %s" % fmt_amount(l, info["unit"]) if ((is_item and w in ITEM_START_STEPS and idx == 0) or (not is_item and w in START_STEPS)) else
                            ("清点出还有 %s" % fmt_amount(l, info["unit"]) if (not is_item and w == "清点") else
                             ("用了 %s，剩 %s" % (fmt_amount(u, info["unit"]), fmt_amount(l, info["unit"])) if u is not None else
                              ("现余 %s" % fmt_amount(l, info["unit"]) if (is_item and w in ("清点", "做好了", "变了样")) else ""))))
            elif not is_item and (raw := str(st.get("left") or "")):
                bits.append(raw if (st.get("what") in START_STEPS or raw.startswith(("剩", "还剩"))) else "剩" + raw)
            if is_item:
                bits.extend([*([f"归{self._who(st['owner'], label_fn)}"] if st.get("owner") else ()), *(["%s %s" % ("收进了" if st.get("what") == "收进" else "做进了", self._nm_of(view, st["into"]))] if st.get("into") else ())])
            elif st.get("what") in START_STEPS + ("挪地方", "切开了", "热了一下") + PROCESS_STEPS:
                bits.append("，".join(x for x in (st.get("place"), self.keep_text(st), st.get("state")) if x))
            if st.get("note"):
                bits.append(st["note"])
            body = "｜".join(x for x in bits if x)
            lines.append("- %s %s%s%s" % (str(st.get("at"))[5:16], st.get("what"), "（%s）" % who if who else "", "：" + body if body else ""))
        if made := [x for x in view.values() if str(item.get("id")) in (x.get("from") or ())]:
            lines.append("用它做了：%s" % "、".join("%s %s" % (x.get("id"), x.get("name")) for x in made))
        if not is_item:
            prof = self.profile(item, now, view)
            nt = self.fresh_text(item, now, prof["fresh"])
            if info is not None and not is_ended(item):
                nt = "%s｜%s（平常一次用 %s 上下）" % (self.left_text(item), nt, fmt_amount(info["per_use"], info["unit"]))
            lines.append("现在：%s%s" % (nt, "｜口感：" + t if (t := self.taste_text(prof["taste"]["rows"], 6)) else ""))
        elif (end := is_ended(item)) is not None:
            lines.append("现在：已经没了（%s %s）" % (str(end.get("at"))[5:16], end.get("what")))
        else:
            last, own, cp = (stages or [{}])[-1], self.owner_of(item), self.container_item_of(item, view)
            state = "" if (seal and re.search(r"封|拆", str(last.get("state") or ""))) else str(last.get("state") or "")
            nb = [x for x in (("收在 %s %s 内" % (cp.get("id"), cp.get("name"))) if cp is not None else self._where(last, label_fn), state, "归%s" % self._who(own, label_fn) if own else "", "按天气算，此刻：%s" % item["_weather"] if item.get("_weather") else "") if x]
            lines.append("现在：%s" % ("｜".join(nb) or "在家里，在哪没说"))
            cap, contained = capacity_of(item), self.contained_in(str(item.get("id") or ""), view)
            if cap > 0 or contained:
                lines.append("容器内收纳（%s）：" % (f"{len(contained)}/{cap} 件" if cap > 0 else f"{len(contained)} 件"))
                lines.extend(["  - %s %s〔%s%s〕%s" % (s.get("id"), s.get("name"), s.get("kind") or "东西", (" · " + sd) if (sd := str(s.get("created") or "")[5:10]) else "", "：私人物品，内容不可见" if self.is_secret(s) else (("：" + sl) if (sl := str(s.get("look") or "").strip()) else "")) for s in contained] or ["  - （眼下空着）"])
        return "\n".join(lines)

    def charcoal_summary(self, now: datetime.datetime, view: View) -> str:
        flat = now.replace(tzinfo=None)
        if self.world is not None and hasattr(self.world, "home_at") and self.world.home_at(flat) != "海边小镇":
            return ""
        total_g = sum(float((measure(it) or {}).get("left") or 0.0) for it in self._local_items(view.values(), flat) if is_charcoal(it) and is_ended(it) is None)
        amt = fmt_amount(total_g, "克")
        if total_g <= 0:
            return "【灶台闷炭已用光：现余 0 克！】没弄回新炭之前，船舱灶台的小炭炉点不着火、没法用小炭炉做热饭烧水！闷炭稀缺难得，可试着安排：① 若凑巧煮盐棚今天开锅且还没被别人领光，去挑海水添柴帮工一趟也至多换回一小捧到半小罐（约300~500克，去了也可能没开锅或已换完而扑空）；② 去坡上柴料场/集市问问有没有木炭卖（常遇断货）或碰澡堂烧水日顺手换一小把（约150~250克）；③ 点柴炉烧家里已有的硬木粗柴（标着「硬木粗柴·可夹闷炭」）尚未化灰时，专门动手拿火钳夹红炭进陶罐闷灭（约100~200克，what=\"做好了\"，from 填所烧硬柴编号；细枯枝只会成灰，绝不能夹炭）；只有真换到/买到/手动闷出时才在 items 写 new 入库并标明真实少量的 amount。"
        if total_g <= CHARCOAL_LOW_GRAMS:
            return "【灶台闷炭快见底了：现余 %s（只够小炭炉再做一两顿饭，省着点用）】小炭炉开火做饭由程序自动按顿扣炭，但炭绝不会自动增加且难得——可抽空试试：① 煮盐棚未必开锅也常早被镇民换完，若碰巧赶上缺人挑海水添柴帮工一趟至多换一小捧到半小罐（约300~500克）；② 去柴料场买炭（未必有货）或碰澡堂烧水日看还有没有余炭可换（约150~250克）；③ 点柴炉烧家里硬木粗柴未化灰时，动手拿火钳夹出红炭进陶罐闷灭（约100~200克，what=\"做好了\"，from 填所烧硬柴编号；细枯枝只会烧成灰不能夹炭）；真正办成后才在 items 里写 new 入库并标明 amount。" % amt
        return "灶台闷炭余量：现余 %s（小炭炉做饭烧水由程序自动按顿扣炭，不用手写扣炭；新换来、买来或趁柴炉烧硬木粗柴未化灰时手动拿火钳夹进陶罐闷出的炭须在 items 里写 new 入库）。" % amt

    def cooking_staple_alert(self, now: datetime.datetime, view: View) -> str:
        flat, oil_ml, salt_g = now.replace(tzinfo=None), 0.0, 0.0
        for it in self._local_items(view.values(), flat):
            if is_ended(it) is None and (left := float((measure(it) or {}).get("left") or 0.0)) > 0:
                oil_ml += left if self._is_edible_oil(it) else 0.0
                salt_g += left if self._is_salt_staple(it) else 0.0
        notes = ([('【家里食用油已用光：现余 0 毫升！】cook 严禁填 "fry"（只能选 boil 水煮/熬煮、steam 清蒸、roast 烘烤或 cold 凉拌），也做不了「油封」保鲜！须先买回或领到食用油并在 things 写 new 入库。' if oil_ml <= 0 else "【食用油快见底了：现余 %s】省着用，不够 60 毫升时做不成「油封」保鲜。" % fmt_amount(oil_ml, "毫升"))] if oil_ml <= 60 else [])
        if salt_g <= 20:
            notes.append("【家里食盐已用光：现余 0 克！】做不出盐腌保鲜，做菜也放不了盐，须先补充食盐入库。" if salt_g <= 0 else "【食盐快见底了：现余 %s】记得抽空添一点盐。" % fmt_amount(salt_g, "克"))
        return "\n".join(notes)

    def item_list(self, now: datetime.datetime, view: View, label_fn=None, gone_hours: int = 24, gone_max: int = 8, limit: int = ITEM_LIST_MAX, *, expand_containers: str = "auto") -> str:
        flat, current, gone, cids = now.replace(tzinfo=None), [], [], set()
        for it in self._local_items(view.values(), flat):
            if cat_of(it) != CAT_ITEM:
                continue
            if (end := is_ended(it)) is None:
                if capacity_of(it) > 0:
                    cids.add(str(it.get("id") or ""))
                if self.container_item_of(it, view) is None:
                    current.append(it)
            elif (w := parse_time(end.get("at"))) is not None and flat - w <= datetime.timedelta(hours=gone_hours):
                gone.append((w, "%s %s：%s %s" % (it.get("id"), it.get("name"), str(end.get("at"))[5:16], end.get("what"))))
        hidden: set[int] = set()
        if len(current) > limit:
            non_cont = [x for x in current if str(x.get("id") or "") not in cids and not self.contained_in(str(x.get("id") or ""), view)]
            hidden = {id(x) for x in sorted(non_cont, key=lambda x: str(((x.get("stages") or [{}])[-1]).get("at") or ""), reverse=True)[max(0, limit - (len(current) - len(non_cont))):]}
        groups: dict[str, list] = {}
        for it in sorted(current, key=lambda x: str(x.get("created") or "")):
            groups.setdefault(re.sub(r"\s+", "", str(it.get("kind") or "")) or str(it.get("name") or ""), []).append(it)
        nm, lines = lambda x: "%s %s" % (x.get("id"), x.get("name")), []
        for k in sorted(k for k, v in groups.items() if len(v) > 1):
            ms, older = groups[k], [x for x in groups[k] if id(x) in hidden]
            lines.append("「%s」有 %d 件，长得像，认准编号%s：" % (k, len(ms), "（%s 更早没动过，填编号能看）" % "、".join(nm(x) for x in older) if older else ""))
            lines.extend("- " + self.item_line(x, view, label_fn, expand_container=expand_containers) for x in ms if id(x) not in hidden)
        singles = sorted((v[0] for v in groups.values() if len(v) == 1), key=lambda x: str(x.get("created") or ""))
        rest, far = [x for x in singles if id(x) not in hidden], [x for x in singles if id(x) in hidden]
        if rest and lines:
            lines.append("别的：")
        lines.extend("- " + self.item_line(x, view, label_fn, expand_container=expand_containers) for x in rest)
        return ("\n".join(lines) if lines else "（家里还没记着别的东西）") + (("\n更早没动过的（只列名字，填编号能看）：" + "、".join(nm(x) for x in far)) if far else "") + self._gone_tail(gone, gone_max)

    def food_list(self, now: datetime.datetime, view: View, label_fn=None, gone_hours: int = 24, gone_max: int = 8, bad_max: int = 20) -> str:
        flat, rows, bad, gone = now.replace(tzinfo=None), [], [], []
        for it in sorted((x for x in self._local_items(view.values(), flat) if cat_of(x) == CAT_FOOD), key=lambda x: str(x.get("created") or "")):
            if (end := is_ended(it)) is None:
                (bad if self.profile(it, flat, view)["fresh"]["level"] == "坏了" else rows).append(self.line(it, flat, view, label_fn))
            elif (w := parse_time(end.get("at"))) is not None and flat - w <= datetime.timedelta(hours=gone_hours):
                gone.append((w, "%s %s：%s %s%s" % (it.get("id"), it.get("name"), str(end.get("at"))[5:16], end.get("what"), "（做进了 %s）" % self._nm_of(view, end["into"]) if end.get("into") else "")))
        text = "\n".join("- " + x for x in rows) if rows else "（家里现在没有记着的吃的）"
        if bad:
            text += "\n按时间算已经坏了、还没说扔的（共 %d 件；不可端给人吃，可在早起/做饭/饭后收尾顺手写 what=\"坏了扔了\" 倒掉）：\n" % len(bad) + "\n".join("- " + x for x in bad[-bad_max:]) + (("\n（更早的还有 %d 件，填编号能看）" % (len(bad) - bad_max)) if len(bad) > bad_max else "")
        return text + self._gone_tail(gone, gone_max)

    def search_things(self, now: datetime.datetime, view: View, *, keyword: str = "", category: str = "", owner: str = "", place: str = "", label_fn=None, limit: int = 15) -> str:
        flat = now.replace(tzinfo=None)
        kw_s, cat_s, plc_s, own_s = str(keyword or "").strip(), str(category or "").strip(), str(place or "").strip(), _norm_search_owner(owner, label_fn)
        active, spoiled = [], []
        for it in self._local_items(view.values(), flat):
            if is_ended(it) is None:
                if cat_of(it) == CAT_FOOD:
                    prof = {"fresh": self.fresh_now(it, flat, view)}
                    (spoiled if prof["fresh"]["level"] == "坏了" else active).append((it, prof))
                else:
                    active.append((it, None))
        if not any((kw_s, cat_s, own_s, plc_s)):
            bc = Counter(_search_bucket(it) for it, _ in active)
            return "屋里现存 %d 件%s。请传入 category / keyword / owner / place 查询。\n可选大类：%s" % (len(active), "（另有 %d 件已坏未扔食物）" % len(spoiled) if spoiled else "", "、".join("%s(%d)" % (b, bc[b]) for b in _SEARCH_BUCKETS if bc.get(b, 0)))
        want_sp = any(k in (kw_s + cat_s) for k in ("坏", "馊", "过期", "扔"))
        src_pool = spoiled if (want_sp and not active) else (active + spoiled if want_sp else active)
        terms = [t for t in re.split(r"[\s,，、/]+", kw_s) if t]
        hit_b = set(_SEARCH_MACRO_CATS.get(cat_s.lower()) or _SEARCH_MACRO_CATS.get(cat_s) or (b for b in _SEARCH_BUCKETS if cat_s == b or cat_s in b)) if cat_s else set()
        pool = []
        for it, prof in src_pool:
            b, st = _search_bucket(it), (it.get("stages") or [{}])[-1]
            if (hit_b and b not in hit_b) or (own_s and (io := _norm_search_owner(self.owner_of(it) or st.get("owner") or "", label_fn)) != own_s):
                continue
            io = _norm_search_owner(self.owner_of(it) or st.get("owner") or "", label_fn)
            cp, rp = self.container_item_of(it, view), str(self._where(st, label_fn) or st.get("place") or "")
            ip = ("收在 %s %s 内" % (cp.get("id"), cp.get("name"))) if cp is not None else rp
            if not plc_s or plc_s in (ip + (" " + rp if cp is not None and rp else "")):
                pool.append((it, prof, b, st, io, ip))
        if not terms:
            scored = [(10, str(st.get("at") or it.get("created") or ""), it, prof, b, st, o, p) for it, prof, b, st, o, p in pool]
        else:
            scored = []
            for it, prof, b, st, o, p in pool:
                nm, kd, lk, s_st, fl = str(it.get("name") or ""), str(it.get("kind") or ""), str(it.get("look") or ""), str(st.get("state") or ""), str((prof.get("fresh") or {}).get("level") or "") if prof else ""
                sc = sum(40 if t in nm else 25 if t in kd else 30 if (want_sp and fl == "坏了" and (t in fl or any(k in t for k in ("坏", "馊", "过期", "扔"))))
                         else 28 if (syns := tuple(dict.fromkeys(w for g in _SEARCH_SYNONYMS if any(t == x or (len(t) >= 2 and (t in x or x in t)) for x in g) for w in g if w != t))) and any(s in nm for s in syns)
                         else 18 if (syns and any(s in kd for s in syns)) else 10 if (t in lk or t in s_st) else 8 if t in p else 0 for t in terms)
                if sc > 0:
                    scored.append((sc, str(st.get("at") or it.get("created") or ""), it, prof, b, st, o, p))
            strong = [x for x in scored if x[0] >= 18]
            tb = {b for t in terms for b in (_SEARCH_MACRO_CATS.get(t, ()) + tuple(bn for bn, sp in _SEARCH_BUCKETS.items() if t == bn or any(t == k or (len(t) >= 2 and (t in k or k in t)) for k in sp["kw"])))}
            if len(strong) < 2 and tb:
                seen = {x[2].get("id") for x in scored}
                scored.extend((5, str(st.get("at") or it.get("created") or ""), it, prof, b, st, o, p) for it, prof, b, st, o, p in pool if b in tb and it.get("id") not in seen)
            elif len(strong) >= 2:
                scored = strong
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)

        def _row(it: dict, prof: dict | None, bucket: str, st: dict, o: str, p: str) -> str:
            parts = ["%s %s" % (it.get("id") or "", str(it.get("name") or "").strip())]
            if (m := measure(it)) is not None and m.get("left") is not None:
                rem = fmt_amount(m["left"], m["unit"])
            elif (s := stock(it)) is not None and s.get("left") is not None:
                su = str(s.get("unit") or "").strip()
                rem = fmt_amount(s["left"], su) if su in ("克", "毫升") else ("%s%s" % (_num_text(s["left"]), su) if su else (str(st.get("left") or "").strip() or _num_text(s["left"])))
            else:
                rem = str(st.get("left") or "").strip()
            if rem and (rc := re.sub(r"^(?:还剩|剩)\s*", "", rem)):
                parts.append("剩%s" % rc)
            if prof:
                if (fr := str((prof.get("fresh") or {}).get("level") or "").strip()) and fr not in ("放得住", "新鲜", "还新鲜"):
                    parts.append(fr)
            else:
                parts.extend(x for x in ("未拆封" if (is_sealed(it) and not it.get("_opened")) else "", "私人物品" if self.is_secret(it) else "") if x)
            if bucket == "穿戴被褥":
                lk = str(it.get("look") or "").strip()
                parts.extend(x for x in ("归%s" % o if o else "", (lk if len(lk) <= 24 else lk[:24] + "…") if lk else "") if x)
            else:
                parts.extend(x for x in ("归%s" % o if (o and o != "共用") else "", (p.split("·")[-1] if len(p) > 10 else p) if p else "") if x)
            return "｜".join(parts)

        if not scored:
            hints = ["归%s现存：%s" % (own_s, "；".join(orows[:6]))] if own_s and (orows := [_row(it, prof, _search_bucket(it), st, o, str(self._where(st, label_fn) or st.get("place") or "")) for it, prof in active if (st := (it.get("stages") or [{}])[-1]) is not None and (o := _norm_search_owner(self.owner_of(it) or st.get("owner") or "", label_fn)) == own_s]) else []
            conds = [x for x in ("词=%s" % kw_s if kw_s else "", "类=%s" % cat_s if cat_s else "", "归=%s" % own_s if own_s else "", "地=%s" % plc_s if plc_s else "") if x]
            return "屋里目前没有符合「%s」的东西。%s" % ("，".join(conds), ("\n" + "\n".join(hints)) if hints else "")
        shown = scored[:limit]
        lines = ["- " + _row(it, prof, b, st, o, p) for _, _, it, prof, b, st, o, p in shown]
        if any(b == "穿戴被褥" for _, _, _, _, b, _, _, _ in shown):
            lines.append("（穿戴被褥只列家里现存件与归属，此刻身上穿着、睡前盖什么以当前穿搭、世界线及聊天现场为准）")
        if len(scored) > limit:
            rc = Counter(rb for _, _, _, _, rb, _, _, _ in scored[limit:])
            lines.append("（另匹配 %d 件：%s；缩小词或加归属/地点可细查）" % (len(scored) - limit, "、".join("%s(%d)" % kv for kv in rc.most_common())))
        return "\n".join(lines)


# ---------- 检索大类桶与同义词表 ----------

_SEASONING_WORDS = ("油", "盐", "酱", "醋", "糖", "蚝油", "味噌", "味精", "胡椒", "花椒", "八角", "香料", "葱", "姜", "蒜", "辣椒", "料酒")
_SEARCH_BUCKETS: dict[str, dict] = {
    "现成饭菜": {"kinds": {"熟菜炒菜", "熟汤羹粥", "熟饭熟面", "熟肉卤味", "熟食"}, "kw": ("饭", "汤", "粥", "面", "炒", "炖", "煮", "烤", "蒸", "剩菜", "熟食", "晚饭", "午饭", "早饭", "现成")},
    "生鲜食材": {"kinds": {"生鱼虾水产", "生肉禽肉", "娇嫩细叶菜", "耐储根茎瓜菜", "耐储大叶菜", "茄果瓜豆菜", "普通水果", "鲜果", "鲜水豆腐", "禽蛋类", "菌菇"}, "kw": ("鱼", "虾", "蟹", "贝", "海鲜", "肉", "鸡", "蛋", "青菜", "白菜", "萝卜", "土豆", "番薯", "红薯", "南瓜", "豆腐", "食材", "生鲜", "蔬菜", "水果")},
    "油盐调料": {"kinds": {"葱姜蒜调味根茎", "调料"}, "kw": ("食用油", "盐", "酱油", "醋", "糖", "蚝油", "调料", "调味", "葱", "姜", "蒜", "味噌", "香料")},
    "米面干货": {"kinds": {"干货调料粮食", "腌菜酱菜泡菜", "腌腊咸菜", "干货", "粮食"}, "kw": ("米", "面粉", "面", "豆", "豆子", "干货", "海带", "裙带菜", "鱼干", "笋干", "罐头", "主食", "粮食", "腌菜", "咸菜")},
    "零食饮品": {"kinds": {"耐放糕饼点心", "茶汤鲜饮", "零食", "饮品", "别的吃的", "水果干"}, "kw": ("茶", "点心", "饼", "糕", "糖果", "零食", "可可", "咖啡", "饮品")},
    "穿戴被褥": {"kinds": {"衣物", "衣裳", "衬衫", "袜子", "围巾", "手套", "披肩", "被褥", "薄被", "棉被", "厚棉被", "被子", "毛毯", "铺盖", "鞋", "鞋子", "靴", "靴子", "帽", "外套", "棉衣", "睡衣", "睡裙", "泳衣"}, "kw": ("衣", "衣服", "冬衣", "棉衣", "棉袄", "外套", "衬衫", "单衣", "裙", "裤", "穿", "鞋", "靴", "袜", "围巾", "手套", "披肩", "帽", "被", "被子", "棉被", "褥", "毯", "铺盖", "泳衣")},
    "柴炭油灯": {"kinds": {"燃柴", "薪柴", "引火料", "木炭", "闷炭", "炭", "煤油", "油灯", "火柴", "燃料", "灯"}, "kw": ("柴", "柴火", "木柴", "干柴", "湿柴", "硬木", "枯枝", "炭", "闷炭", "木炭", "煤油", "灯油", "油灯", "火柴", "燃料", "生火", "炉")},
    "工具船具": {"kinds": {"工具", "木箱", "缆绳", "绳索", "渔具", "渔网", "钓具", "厨具", "餐具", "器皿", "杯子", "灯具", "刀"}, "kw": ("工具", "锤", "凿", "扳手", "钳", "刀", "斧", "绳", "缆", "网兜", "渔网", "钓竿", "吊钩", "船", "木箱", "桶", "盆", "锅", "碗", "杯", "火钳", "毛巾")},
    "废铁战利品": {"kinds": {"废铜旧铁", "废铁", "废铜", "旧金属", "旧铜件", "打捞物", "旧物", "旧机器", "旧怀表", "铁盒", "零件"}, "kw": ("废铁", "废铜", "铁皮", "铁管", "铜管", "铜扣", "金属", "战利品", "打捞", "铁盒", "零件", "上锁", "封口", "卖钱", "旧物", "收音机", "怀表")},
    "书画信纸": {"kinds": {"书", "画", "纸条", "信", "书签", "本子", "海图", "报纸", "唱片", "照片", "短句", "收价单", "杂志", "食谱", "诗", "草图"}, "kw": ("书", "画", "纸条", "信", "书签", "本子", "账本", "日记", "海图", "简图", "草图", "报纸", "杂志", "食谱", "唱片", "作业本", "笔", "诗")},
    "日用杂物": {"kinds": {"折纸"}, "kw": ("杂物", "摆件", "贝壳", "石头", "钱盒", "零碎", "折纸", "窗花", "布片")},
}
_FOOD_BUCKETS, _ITEM_BUCKETS = ("现成饭菜", "生鲜食材", "油盐调料", "米面干货", "零食饮品"), ("穿戴被褥", "柴炭油灯", "工具船具", "废铁战利品", "书画信纸", "日用杂物")
_SEARCH_MACRO_CATS: dict[str, tuple[str, ...]] = {
    "做饭": ("生鲜食材", "油盐调料", "米面干货"), "吃的": _FOOD_BUCKETS, "食物": _FOOD_BUCKETS, "food": _FOOD_BUCKETS, "foods": _FOOD_BUCKETS,
    "物品": _ITEM_BUCKETS, "东西": _ITEM_BUCKETS, "item": _ITEM_BUCKETS, "items": _ITEM_BUCKETS,
    "调料": ("油盐调料",), "干货": ("米面干货",), "主食": ("米面干货",), "燃料": ("柴炭油灯",), "柴炭": ("柴炭油灯",),
    "衣服": ("穿戴被褥",), "衣物": ("穿戴被褥",), "被子": ("穿戴被褥",), "战利品": ("废铁战利品",), "废铁": ("废铁战利品",), "废铜": ("废铁战利品",),
}
_SEARCH_SYNONYMS: tuple[tuple[str, ...], ...] = (
    ("废铁", "废铜", "铁皮", "铁管", "铜管", "旧铁", "旧金属", "弯头"), ("柴", "柴火", "木柴", "枯枝", "干柴", "湿柴", "硬木", "木料", "劈柴"),
    ("炭", "闷炭", "木炭"), ("煤油", "灯油", "油灯"), ("冬衣", "棉衣", "棉袄", "外套", "厚衣", "衣裳", "衣服", "衬衫", "单衣", "水手服"),
    ("被子", "棉被", "薄被", "被褥", "毛毯", "铺盖"), ("食用油", "炒菜油", "菜油"), ("鱼", "小海鱼", "竹荚鱼", "鲳鱼", "鲈鱼", "墨鱼", "鱼干"),
    ("书", "画册", "图鉴", "诗集", "漫画", "课本", "册子", "食谱"), ("工具", "锤", "凿", "扳手", "钳", "火钳", "斧", "刀"),
)
_SEARCH_OWNER_ALIASES = {"主人": ("主人", "master"), "亚托莉": ("亚托莉", "napcat2", "atri"), "丛雨": ("丛雨", "napcat", "murasame"), "共用": ("共用", "家里", "大家", "公用")}

def _norm_search_owner(val: str, label_fn=None) -> str:
    if not (raw := str(val or "").strip()): return ""
    if label_fn is not None:
        try: raw = str(label_fn(raw) or "").strip() or raw
        except Exception: pass
    low = raw.lower()
    return next((c for c, als in _SEARCH_OWNER_ALIASES.items() if any(a.lower() == low for a in als)), raw)

def _search_bucket(it: dict) -> str:
    kind, name, purpose = str(it.get("kind") or "").strip(), str(it.get("name") or "").strip(), str(it.get("purpose") or "").strip()
    if purpose in ("fuel", "scrap"): return "柴炭油灯" if purpose == "fuel" else "废铁战利品"
    if kind == "干货调料粮食":
        return "油盐调料" if (any(w in name for w in _SEASONING_WORDS) and not any(x in name for x in ("葱油饼", "葱油拌面", "可可"))) else "米面干货"
    if hit := next((bn for bn, sp in _SEARCH_BUCKETS.items() if kind in sp["kinds"]), ""): return hit
    return "零食饮品" if cat_of(it) == CAT_FOOD else next((b for b in ("柴炭油灯", "穿戴被褥", "废铁战利品", "工具船具", "书画信纸") if any(k in name for k in _SEARCH_BUCKETS[b]["kw"])), "日用杂物")

def _infer_what(step: dict, cat: str) -> str:
    if not isinstance(step, dict): return ""
    if cat == CAT_ITEM: return "用了" if step.get("used") else ("交给" if step.get("holder") else ("挪地方" if step.get("place") else ("变了样" if step.get("state") else "")))
    return "用掉一部分" if step.get("used") else ("清点" if step.get("amount") else ("挪地方" if (step.get("place") or step.get("keep") or step.get("spot")) else ""))
