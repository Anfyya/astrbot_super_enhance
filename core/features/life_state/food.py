"""吃的怎么放、放在哪、坏得多快、口感怎么变（2026-10-22）。

放法拆成两栏（一步里各写一样，空着的照上一步）：
- 怎么放（keep）：收着放 / 罩着放 / 敞着放 / 泡在水里 / 挂着通风 / 活养着——管干得快不快、招不招虫、串不串味；
- 放在哪（spot）：屋里 / 阴凉处 / 舱底阴凉处 / 海水/冷水镇着 / 船舷海里活养 / 地窖 / 井里 / 冰箱 / 冻着 / 屋外 / 太阳底下 / 灶上温着——管多冷多热。
没写放在哪的，先看放法那栏是不是其实写的放在哪（老数据的「冰箱里」这种），再看地点里有没有「舱底」「海里活养」「井里」「冰箱」「檐下」这种字，
都没有算屋里。

坏得多快 = 按温度（20 度 = 1，每高 10 度快 2.5 倍；热着放 55 度以上几乎不坏）× 怎么放的倍数（看东西：豆腐泡水坏得慢，
生肉泡水反而快）× 整的 / 切开了 / 碰伤了 × 加工（腌着、晒着、熏着都慢下来）。腌、晒、熏按温度、天气走进度，走完了能放多久
跟着变（轻腌/暴腌即刻抑菌延命，晒 8～12 个太阳小时成一夜干，晒透按咸鱼干/淡鱼干算）；熟食回锅烧开（热了一下）在未腐败前可杀菌回拨新鲜度。
"""

import datetime
import functools
import math
import re

from .world import parse_time

SLICE_MINUTES = 30

# ---------- 食物大类（与 things.KINDS 共享同一份定义） ----------

KINDS = {
    # 肉禽蛋水产
    "生内脏": (10, "发腥变质"),
    "生鱼虾水产": (12, "发臭"),
    "生肉禽肉": (16, "发臭"),
    "熟肉卤味": (30, "变味发黏"),
    "禽蛋类": (500, "坏掉散黄"),
    "腊肉腊肠咸鱼": (1440, "受潮哈喇"),
    # 豆制与乳品
    "鲜奶乳饮": (12, "发酸结块"),
    "鲜豆浆豆芽": (14, "发酸发黑"),
    "鲜水豆腐": (26, "发酸发黏"),
    "豆干千张": (48, "发酸发黏"),
    "奶酪黄油": (240, "发霉变味"),
    # 蔬菜菌菇
    "娇嫩细叶菜": (40, "蔫黄腐烂"),
    "耐储大叶菜": (96, "脱水蔫黄"),
    "茄果瓜豆菜": (120, "软烂长斑"),
    "菌菇类": (72, "发黏变软"),
    "耐储根茎瓜菜": (400, "发软烂掉"),
    "葱姜蒜调味根茎": (720, "干瘪长毛"),
    # 水果类
    "娇嫩浆果": (36, "发软长霉"),
    "普通水果": (72, "发软烂掉"),
    "耐放硬果": (300, "变质烂掉"),
    # 主食与面点
    "熟饭熟面": (18, "馊掉"),
    "生湿面皮面团": (24, "发酸粘连"),
    "馒头面包主食": (48, "发硬长霉"),
    "鲜肉软点心": (24, "变味发馊"),
    "耐放糕饼点心": (72, "发硬长霉"),
    # 菜肴汤饮副食
    "熟菜炒菜": (20, "馊掉"),
    "熟汤羹粥": (18, "馊掉"),
    "茶汤鲜饮": (16, "变馊发酸"),
    "腌菜酱菜泡菜": (720, "长白膜变质"),
    "坚果炒货": (1440, "哈喇受潮"),
    "干货调料粮食": (8760, "受潮生虫"),
    "别的吃的": (48, "坏掉"),
}

# ---------- 怎么放、放在哪 ----------

KEEPS = ("收着放", "罩着放", "敞着放", "泡在水里", "挂着通风", "活养着")
DEFAULT_KEEP = "收着放"
SPOTS = (
    "屋里", "阴凉处", "舱底阴凉处", "海水/冷水镇着", "船舷海里活养",
    "地窖", "井里", "冰箱", "冻着", "屋外", "太阳底下", "灶上温着",
)
# 海边船居没有电冰箱，船上也没有地窖、水井；改用舱底阴凉处（吃水线以下铁船底恒温凉爽）、海水/冷水镇着、船舷海里活养。
# 老数据里写着旧 spot 的照旧认，不改、不挪。
NO_FRIDGE_HOMES = ("海边小镇",)
NO_FRIDGE_SPOTS = ("冰箱", "冻着", "地窖", "井里")
SEASIDE_ONLY_SPOTS = ("舱底阴凉处", "海水/冷水镇着", "船舷海里活养")


def spots_for(home: str) -> tuple:
    if str(home or "").strip() in NO_FRIDGE_HOMES:
        return tuple(s for s in SPOTS if s not in NO_FRIDGE_SPOTS)
    return tuple(s for s in SPOTS if s not in SEASIDE_ONLY_SPOTS)


DEFAULT_SPOT = "屋里"
# 没熟透：中间还生着（煎、煮的时候火候不到），吃了要闹肚子，回锅煎透煮透（热了一下）就好；生着的坏得也快些
STATES = {"整的": 1.0, "切开了": 1.5, "碰伤了": 1.3, "没熟透": 1.3}
DEFAULT_STATE = "整的"
# 怎么放：按顺序认，先认细的（「盖布」是罩着，「盖上」是收着，「活养」「网兜」先于「吊」）
KEEP_WORDS = (
    ("活养", "活养着"), ("网兜", "活养着"), ("竹篓", "活养着"), ("蟹笼", "活养着"),
    ("盖布", "罩着放"), ("纱罩", "罩着放"), ("罩", "罩着放"),
    ("密封", "收着放"), ("拧紧", "收着放"), ("铁桶", "收着放"), ("玻璃瓶", "收着放"),
    ("盖", "收着放"), ("扣", "收着放"), ("装", "收着放"), ("罐", "收着放"), ("盒", "收着放"),
    ("袋", "收着放"), ("包好", "收着放"), ("保鲜膜", "收着放"), ("柜", "收着放"), ("收", "收着放"),
    ("挂", "挂着通风"), ("吊", "挂着通风"), ("通风", "挂着通风"),
    ("泡", "泡在水里"), ("浸", "泡在水里"), ("水盆", "泡在水里"),
    ("敞", "敞着放"), ("摊", "敞着放"), ("晾", "敞着放"),
    ("活", "活养着"), ("养", "活养着"),
)
# 放在哪：放法那栏或「放在哪」那栏里的说法
SPOT_WORDS = (
    ("海里活养", "船舷海里活养"), ("海水活养", "船舷海里活养"), ("船舷海里", "船舷海里活养"),
    ("吊在海里", "船舷海里活养"), ("吊在船舷", "船舷海里活养"), ("网兜", "船舷海里活养"),
    ("竹篓", "船舷海里活养"), ("蟹笼", "船舷海里活养"),
    ("海水/冷水镇着", "海水/冷水镇着"), ("海水镇", "海水/冷水镇着"), ("冷水镇", "海水/冷水镇着"),
    ("凉水镇", "海水/冷水镇着"), ("水镇", "海水/冷水镇着"), ("冷水盆", "海水/冷水镇着"),
    ("海水桶", "海水/冷水镇着"), ("浸在海水", "海水/冷水镇着"), ("海水", "海水/冷水镇着"),
    ("舱底阴凉处", "舱底阴凉处"), ("舱底", "舱底阴凉处"), ("船底", "舱底阴凉处"),
    ("底舱", "舱底阴凉处"), ("吃水线", "舱底阴凉处"),
    ("冷冻", "冻着"), ("冻", "冻着"), ("冰箱", "冰箱"), ("冷藏", "冰箱"),
    ("地窖", "地窖"), ("窖", "地窖"), ("井里", "井里"), ("井水", "井里"), ("吊在井", "井里"),
    ("阴凉", "阴凉处"), ("背阴", "阴凉处"), ("井边", "阴凉处"),
    ("温着", "灶上温着"), ("温在", "灶上温着"), ("焖在锅", "灶上温着"), ("保温", "灶上温着"), ("灶上温", "灶上温着"),
    ("太阳", "太阳底下"), ("晒", "太阳底下"),
    ("屋外", "屋外"), ("院子", "屋外"), ("院里", "屋外"), ("檐下", "屋外"), ("门外", "屋外"), ("外头", "屋外"), ("甲板", "屋外"),
    ("屋里", "屋里"), ("室温", "屋里"), ("常温", "屋里"), ("船舱", "屋里"),
)
# 地点里的字只认这些明确的（「灶房」「灶台」只是地方，不算温着）
PLACE_SPOT_WORDS = (
    ("海里活养", "船舷海里活养"), ("海水活养", "船舷海里活养"), ("船舷海里", "船舷海里活养"),
    ("吊在海里", "船舷海里活养"), ("网兜", "船舷海里活养"), ("竹篓", "船舷海里活养"), ("蟹笼", "船舷海里活养"),
    ("海水镇", "海水/冷水镇着"), ("冷水镇", "海水/冷水镇着"), ("凉水镇", "海水/冷水镇着"),
    ("冷水盆", "海水/冷水镇着"), ("海水桶", "海水/冷水镇着"), ("海水", "海水/冷水镇着"),
    ("舱底", "舱底阴凉处"), ("船底", "舱底阴凉处"), ("底舱", "舱底阴凉处"), ("吃水线", "舱底阴凉处"),
    ("冰箱", "冰箱"), ("冷冻", "冻着"), ("冰柜", "冻着"), ("地窖", "地窖"), ("窖里", "地窖"),
    ("井里", "井里"), ("井水", "井里"), ("吊在井", "井里"), ("井边", "阴凉处"), ("背阴", "阴凉处"), ("阴凉", "阴凉处"),
    ("院子", "屋外"), ("院里", "屋外"), ("檐下", "屋外"), ("屋外", "屋外"), ("门外", "屋外"), ("甲板", "屋外"),
    ("船舱", "屋里"), ("屋里", "屋里"), ("屋内", "屋里"), ("里屋", "屋里"), ("储物舱", "屋里"),
    ("灶房", "屋里"), ("灶台", "屋里"), ("矮桌", "屋里"), ("柴炉", "屋里"), ("炭炉", "屋里"), ("火炉", "屋里"),
    ("柜格", "屋里"), ("木柜", "屋里"), ("书桌", "屋里"), ("餐桌", "屋里"),
)
# 「切开了」之外：剥了皮、削了皮、去了皮也是切开了（露着面）；摔了、压了、磕了是碰伤了
STATE_WORDS = (("没熟", "没熟透"), ("夹生", "没熟透"), ("不熟", "没熟透"), ("半生", "没熟透"),
               ("没煎透", "没熟透"), ("没煮透", "没熟透"), ("没烤透", "没熟透"), ("没蒸透", "没熟透"),
               ("碰伤", "碰伤了"), ("磕", "碰伤了"), ("摔", "碰伤了"), ("压坏", "碰伤了"), ("压烂", "碰伤了"),
               ("切", "切开了"), ("剥", "切开了"), ("削", "切开了"), ("去皮", "切开了"), ("剖", "切开了"), ("开封", "切开了"),
               ("整", "整的"))
SALT_WORDS = ("抹盐", "盐腌", "暴腌", "轻腌", "盐渍", "撒盐", "擦盐", "腌着", "抹了盐", "撒了盐", "腌上")
LIGHT_SALT_WORDS = ("抹盐", "暴腌", "轻腌", "撒盐", "擦盐", "抹了盐", "撒了盐")
SUGAR_PRESERVE_WORDS = ("果酱", "糖渍", "蜜渍", "糖水罐头", "糖腌", "蜜饯", "果脯")
ACID_PICKLE_WORDS = ("醋泡", "醋渍", "酸泡", "泡醋", "酱渍", "酱油泡", "酱油渍", "糟卤", "酸萝卜", "醋海带", "醋泡鱼", "酱油蛋")
OIL_SEAL_WORDS = ("油封", "油浸", "熟油封", "淋油封", "猪油封", "鱼油封")
ASH_SAND_WORDS = ("草木灰", "炉灰", "干灰", "木灰", "干沙", "细沙", "沙土埋", "灰埋", "埋在灰", "埋进灰", "埋在沙", "埋进沙")
STOVE_DRY_WORDS = ("柴炉", "炉边", "炉旁", "炭炉边", "烟管", "火炉边", "烘着", "烘干", "烘鱼", "烤干")
SUGAR_PRESERVE_LIFE = 1080.0   # 果酱/糖渍蜜渍高渗透压抑菌，常温密封可放约 45 天
ACID_PICKLE_LIFE = 336.0       # 醋泡鱼/酱油渍蛋等酸度高盐抑菌，常温可放约 14 天
ACID_VEG_LIFE = 720.0          # 醋泡萝卜/海带/糖蒜等素菜酸渍，常温可放约 30 天
OIL_SEAL_LIFE = 540.0          # 熟油油封隔绝空气（油浸小鱼干/菌菇/肉酱/葱油），常温可放约 22 天
ASH_SAND_LIFE = 2160.0         # 冷却干草木灰/干沙埋藏鲜蛋、生姜、番薯萝卜，常温可放约 90 天
SEALED_CONTAINER_WORDS = ("铁桶", "密封", "拧紧", "玻璃瓶", "玻璃罐", "铁罐", "瓷罐", "封口", "未开封", "没开封", "没拆")


def _clean(value) -> str:
    return re.sub(r"\s+", "", str(value or ""))


def _match(text: str, words) -> str:
    for word, target in words:
        if word in text:
            return target
    return ""


def norm_keep(value) -> str:
    """怎么放 → 固定的几样；认不出的空着（照上一步）。"""
    text = _clean(value)
    if not text:
        return ""
    if text in KEEPS:
        return text
    return _match(text, KEEP_WORDS) or next((k for k in KEEPS if text in k or k in text), "")


def norm_spot(value) -> str:
    """放在哪 → 固定的几样；认不出的空着。"""
    text = _clean(value)
    if not text:
        return ""
    if text in SPOTS:
        return text
    return _match(text, SPOT_WORDS) or next((k for k in SPOTS if text in k or k in text), "")


def norm_state(value) -> str:
    text = _clean(value)
    if not text:
        return ""
    if text in STATES:
        return text
    # 先剥离「未开封/没开封/未拆封/没拆封」等否定词，避免被 ("开封", "切开了") 误判为已切开
    cleaned = re.sub(r"(?:未|没|还没)(?:开封|拆封|打开|开盖)", "", text)
    if not cleaned:
        return DEFAULT_STATE
    return _match(cleaned, STATE_WORDS)


def split_keep(keep, spot="", place="") -> tuple:
    """一步写的放法 → (怎么放, 放在哪)：放在哪没写的，先看放法那栏里有没有放在哪的字（「收着放在阴凉处」「冰箱里」），
    再看地点里有没有明确的字（「舱底」「海里活养」「井里」「院子」）；都没有的空着（照上一步，最早一步算屋里）。"""
    cover = norm_keep(keep)
    where = norm_spot(spot)
    if not where:
        where = _match(_clean(keep), SPOT_WORDS)
    if not where:
        where = _match(_clean(place), PLACE_SPOT_WORDS)
    if where == "船舷海里活养" and cover in ("", "挂着通风", "泡在水里"):
        cover = "活养着"
    return cover, where


# ---------- 温度 ----------

# 穗织是山里的温泉镇：各月平均气温（摄氏度），按月中取值、日子之间线性插
MONTH_TEMP = (2, 3, 7, 12, 17, 21, 25, 26, 22, 15, 9, 4)
# 海边小镇：偏北山湾冷海港曲线（1~2 月寒夜探 -10℃，白天最高守住 ≥+3℃ 化冻不封港）
SEA_MONTH_TEMP = (-1.5, -1.0, 4.0, 9.5, 14.5, 18.5, 22.5, 24.5, 19.5, 12.5, 4.5, 0.5)
TEMP_BY_HOME = {"海边小镇": SEA_MONTH_TEMP}
HOME_TAG = "::"


def split_home(text) -> tuple:
    """「海边小镇::阴天」→ ("海边小镇", "阴天")；没带住处的 → ("", 原文)。"""
    value = str(text or "")
    if HOME_TAG in value:
        home, rest = value.split(HOME_TAG, 1)
        return home, rest
    return "", value


def _table_of(weather_text, moment: datetime.datetime | None = None) -> tuple:
    home = split_home(weather_text)[0]
    return TEMP_BY_HOME.get(home, MONTH_TEMP)
# 天气（daily_seeds 里抽的那几种）→（比平常高几度，屋里一天里上下差几度）；按顺序认，先认细的
WEATHER_SHIFT = (
    ("台风", -2, 1.5), ("冷雨", -3, 1.5), ("连着下雨", -2, 1.5), ("海上起雾", -1, 2),
    ("晴热", 4, 4), ("闷热", 5, 2.5), ("回暖", 3, 4), ("暖阳", 2, 4), ("晴冷", -1, 4),
    ("大风降温", -5, 3), ("寒风", -3, 3), ("降温", -4, 3),
    ("大雪", -3, 1.5), ("雨夹雪", -2, 1.5), ("小雪", -2, 1.5), ("暴雨", -2, 1.5), ("雷阵雨", -1, 2), ("春雨", -1, 1.5),
    ("小雨", -2, 1.5), ("雨", -2, 1.5), ("起雾", -1, 2.5), ("阴天微凉", -2, 2), ("阴", -1, 2),
    ("凉风", -1, 2.5), ("起风", -1, 2.5), ("大风", -2, 3), ("多云", 0, 2.5), ("晴", 1, 4),
)
DEFAULT_SHIFT = (0, 2.5)
# 屋外比屋里一天里起伏大这么多倍（没有墙挡着）
OUTDOOR_SWING = 1.6
# 太阳底下（白天、没下雨没阴天）比屋外高几度
SUN_BONUS = 10.0
# 灶上温着：头几个小时热着（几乎不坏），再往后余温变温乎（最容易坏），灶凉了照屋里
WARM_HOT_HOURS = 2.0
WARM_END_HOURS = 4.0
HOT_TEMP = 65.0
LUKEWARM_TEMP = 38.0


_TRANSITION_RE = re.compile(r"昨天是「([^」]+)」，今天慢慢转成「([^」]+)」")
_EXPOSURE_FN = None


def _get_exposure_of():
    global _EXPOSURE_FN
    if _EXPOSURE_FN is None:
        from .weathering import exposure_of as _fn
        _EXPOSURE_FN = _fn
    return _EXPOSURE_FN


def weather_kind(text) -> str:
    """天气原文 → 当天实际的天气：「昨天是「X」，今天慢慢转成「Y」」取 Y，「和昨天差不多（昨天是「X」）」取 X。"""
    return _weather_kind(str(text or ""))


@functools.lru_cache(maxsize=1024)
def _weather_kind(text: str) -> str:
    text = split_home(text)[1]
    # 存货模拟按钟点给的天气：「当天原文|这个钟头的一句」（weather.hourly_text），认这个钟头的
    if "|" in text:
        return text.split("|", 1)[1]
    # 模拟每半小时一片都要认一次当天天气，原文就那几句：认过的记住
    m = re.search(r"转成「([^」]+)」", text)
    if m:
        return m.group(1)
    m = re.search(r"「([^」]+)」", text)
    return m.group(1) if m else text


def _shift_for_kind(kind: str) -> tuple:
    for key, shift, amp in WEATHER_SHIFT:
        if key in kind:
            return shift, amp
    return DEFAULT_SHIFT


@functools.lru_cache(maxsize=1024)
def _weather_shift_str(text: str) -> tuple:
    # 冷热按当天那句天气算（「晴热」「大风降温」），钟头那句不管冷热
    kind = _weather_kind(text.split("|", 1)[0])
    return _shift_for_kind(kind)


def weather_shift(text) -> tuple:
    return _weather_shift_str(str(text or ""))


@functools.lru_cache(maxsize=512)
def _transition_pair(raw: str) -> tuple | None:
    m = _TRANSITION_RE.search(raw)
    if not m:
        return None
    s0, a0 = _shift_for_kind(m.group(1))
    s1, a1 = _shift_for_kind(m.group(2))
    return (s0, a0, s1, a1)


def weather_shift_at(moment: datetime.datetime, text) -> tuple:
    """按时刻平滑过渡跨日转天气的温度偏移：00:00 承接昨天，00:00~12:00 按余弦曲线平滑转到今天。"""
    s = str(text or "")
    raw = split_home(s)[1].split("|", 1)[0]
    pair = _transition_pair(raw)
    if pair is None:
        return _weather_shift_str(s)
    s0, a0, s1, a1 = pair
    if s0 == s1 and a0 == a1:
        return s1, a1
    h = moment.hour + moment.minute / 60.0
    if h <= 0.0:
        frac = 0.0
    elif h >= 12.0:
        frac = 1.0
    else:
        frac = 0.5 - 0.5 * math.cos(math.pi * (h / 12.0))
    return s0 + (s1 - s0) * frac, a0 + (a1 - a0) * frac


@functools.lru_cache(maxsize=1024)
def _wet_weather_str(text: str) -> bool:
    kind = _weather_kind(text)
    return "雨" in kind or "雪" in kind


def wet_weather(text) -> bool:
    return _wet_weather_str(str(text or ""))


@functools.lru_cache(maxsize=1024)
def _sunny_str(text: str) -> bool:
    kind = _weather_kind(text)
    return not ("雨" in kind or "雪" in kind or "阴" in kind or "雾" in kind)


def sunny(text) -> bool:
    """有太阳：没下雨下雪、不是阴天起雾。"""
    return _sunny_str(str(text or ""))


def month_temp(moment: datetime.datetime, table: tuple | None = None) -> float:
    """这一天的平均气温：各月按月中取值，日子之间线性插。table 不给用穗织的 MONTH_TEMP。"""
    temps = table or MONTH_TEMP
    mid = datetime.datetime(moment.year, moment.month, 15)
    if moment >= mid:
        month2 = moment.month % 12 + 1
        other = datetime.datetime(moment.year + (moment.month == 12), month2, 15)
        lo, hi, frac = temps[moment.month - 1], temps[month2 - 1], (moment - mid) / (other - mid)
    else:
        month0 = (moment.month - 2) % 12 + 1
        other = datetime.datetime(moment.year - (moment.month == 1), month0, 15)
        lo, hi, frac = temps[month0 - 1], temps[moment.month - 1], (moment - other) / (mid - other)
    return lo + (hi - lo) * frac


def _swing(moment: datetime.datetime) -> float:
    hour = moment.hour + moment.minute / 60.0
    return math.sin(2 * math.pi * (hour - 8) / 24)


def _compute_room_temp(moment: datetime.datetime, weather_text) -> float:
    home = split_home(weather_text)[0]
    shift, amp = weather_shift_at(moment, weather_text)
    raw = month_temp(moment, _table_of(weather_text, moment)) + shift + amp * _swing(moment)
    if home == "海边小镇":
        # 船屋浮在不结冰的港湾海水上且有木舱遮挡，未生火时舱内最低约 3.5℃，水缸蔬菜不结冰
        return max(raw, 3.5)
    return raw


def _compute_outdoor_temp(moment: datetime.datetime, weather_text) -> float:
    home = split_home(weather_text)[0]
    shift, amp = weather_shift_at(moment, weather_text)
    sw = _swing(moment)
    if home == "海边小镇":
        base = month_temp(moment, SEA_MONTH_TEMP) + shift
        amp_out = amp * OUTDOOR_SWING
        # 隆冬晴冷/寒风夜山坡陆风辐射降温探底 -10℃，同时保证每天下午最高温必 ≥ +3.5℃（白天化冻、港湾与龙头绝不冻毁）
        peak = base + amp_out
        if sw >= 0 and peak < 3.5:
            return base + amp_out * sw + (3.5 - peak) * sw
        if sw < 0 and base <= -2.5:
            return max(-10.0, base + (amp_out + 0.7) * sw)
        return max(-10.0, base + amp_out * sw)
    return month_temp(moment, _table_of(weather_text, moment)) + shift + amp * OUTDOOR_SWING * sw


def room_temp(moment: datetime.datetime, weather_text) -> float:
    """屋里这一刻的气温：当天平均 + 天气 + 一天里的起伏（下午两点最暖、凌晨两点最凉）。"""
    if isinstance(weather_text, str):
        return _room_temp(moment, weather_text)
    return _compute_room_temp(moment, weather_text)


def outdoor_temp(moment: datetime.datetime, weather_text) -> float:
    """屋外背阴处：跟屋里一样的平均，起伏大（夜里更冷、白天更暖）；冬天夜里会冻上。"""
    if isinstance(weather_text, str):
        return _outdoor_temp(moment, weather_text)
    return _compute_outdoor_temp(moment, weather_text)


# 模拟往后推的那段从「此刻」起每半小时一片，所有吃的走的是同一套时刻：同一时刻、同一天气的气温记住（纯函数）
@functools.lru_cache(maxsize=32768)
def _room_temp(moment: datetime.datetime, weather_text: str) -> float:
    return _compute_room_temp(moment, weather_text)


@functools.lru_cache(maxsize=32768)
def _outdoor_temp(moment: datetime.datetime, weather_text: str) -> float:
    return _compute_outdoor_temp(moment, weather_text)


def daytime(moment: datetime.datetime) -> bool:
    return 8 <= moment.hour < 17


@functools.lru_cache(maxsize=65536)
def _spot_temp_cached(spot: str, moment: datetime.datetime, weather_text: str) -> float:
    if spot == "冰箱":
        return 4.0
    if spot == "冻着":
        return -18.0
    if spot == "地窖":
        return 10.0 + (month_temp(moment, _table_of(weather_text, moment)) - 15.0) * 0.15
    if spot == "井里":
        return 14.0 + (month_temp(moment, _table_of(weather_text, moment)) - 15.0) * 0.1
    if spot == "舱底阴凉处":
        base = max(4.0, 12.0 + (month_temp(moment, _table_of(weather_text, moment)) - 14.5) * 0.45)
        return max(4.0, min(_room_temp(moment, weather_text) - 1.5, base))
    if spot in ("海水/冷水镇着", "船舷海里活养"):
        if split_home(weather_text)[0] == "海边小镇":
            try:
                from . import weather as _wmod
                st_val = _wmod.sea_temp(moment, "海边小镇")
                if st_val is not None:
                    return float(st_val)
            except Exception:
                pass
        base = max(4.2, 12.5 + (month_temp(moment, _table_of(weather_text, moment)) - 14.5) * 0.5)
        return max(4.2, min(_room_temp(moment, weather_text) - 1.5, base))
    if spot == "屋外":
        return _outdoor_temp(moment, weather_text)
    if spot == "太阳底下":
        temp = _outdoor_temp(moment, weather_text)
        return temp + SUN_BONUS if daytime(moment) and _sunny_str(weather_text) else temp
    temp = _room_temp(moment, weather_text)
    if spot == "阴凉处":
        if split_home(weather_text)[0] == "海边小镇":
            return max(3.0, temp - 2.5)
        return temp - 3.0
    return temp


def spot_temp(spot: str, moment: datetime.datetime, weather_text, warm_hours=None) -> float:
    """放在哪 → 这一刻多少度。舱底贴吃水线以下铁船底恒温凉爽（冬季不低于 4℃）；海水/冷水镇着接近不封冻的表层海水温度。"""
    if spot == "灶上温着" and warm_hours is not None:
        if warm_hours < WARM_HOT_HOURS:
            return HOT_TEMP
        if warm_hours < WARM_END_HOURS:
            return LUKEWARM_TEMP
    if isinstance(weather_text, str):
        return _spot_temp_cached(spot, moment, weather_text)
    if spot == "冰箱":
        return 4.0
    if spot == "冻着":
        return -18.0
    if spot == "地窖":
        return 10.0 + (month_temp(moment, _table_of(weather_text, moment)) - 15.0) * 0.15
    if spot == "井里":
        return 14.0 + (month_temp(moment, _table_of(weather_text, moment)) - 15.0) * 0.1
    if spot == "舱底阴凉处":
        base = max(4.0, 12.0 + (month_temp(moment, _table_of(weather_text, moment)) - 14.5) * 0.45)
        return max(4.0, min(room_temp(moment, weather_text) - 1.5, base))
    if spot in ("海水/冷水镇着", "船舷海里活养"):
        if split_home(weather_text)[0] == "海边小镇":
            try:
                from . import weather as _wmod
                st_val = _wmod.sea_temp(moment, "海边小镇")
                if st_val is not None:
                    return float(st_val)
            except Exception:
                pass
        base = max(4.2, 12.5 + (month_temp(moment, _table_of(weather_text, moment)) - 14.5) * 0.5)
        return max(4.2, min(room_temp(moment, weather_text) - 1.5, base))
    if spot == "屋外":
        return outdoor_temp(moment, weather_text)
    if spot == "太阳底下":
        temp = outdoor_temp(moment, weather_text)
        return temp + SUN_BONUS if daytime(moment) and sunny(weather_text) else temp
    temp = room_temp(moment, weather_text)
    if spot == "阴凉处":
        if split_home(weather_text)[0] == "海边小镇":
            return max(3.0, temp - 2.5)
        return temp - 4.0
    return temp


def heat_rate(temp: float) -> float:
    """这个温度下坏得多快：20 度 = 1，每高 10 度乘 2.5；55 度以上热着放几乎不坏；零下结冻微生物基本休眠。"""
    if temp >= 55:
        return 0.05
    if temp <= -10.0:
        return 0.0005
    if temp <= -2.0:
        return 0.005
    if temp <= 0.0:
        return 0.04
    return 2.5 ** ((temp - 20.0) / 10.0)


def q10(temp: float, base: float, lo: float = -5.0, hi: float = 45.0) -> float:
    """每高 10 度快 base 倍（口感那些用，比坏得慢的平缓些）。"""
    return base ** ((min(max(temp, lo), hi) - 20.0) / 10.0)


# ---------- 吃的分类（和 things.KINDS 的名字对上） ----------

VEG_LEAFY = ("娇嫩细叶菜", "耐储大叶菜")
VEG = VEG_LEAFY + ("茄果瓜豆菜", "菌菇类", "耐储根茎瓜菜", "葱姜蒜调味根茎")
FRUIT = ("娇嫩浆果", "普通水果", "耐放硬果")
PRODUCE = VEG + FRUIT
RAW_MEAT = ("生内脏", "生鱼虾水产", "生肉禽肉")
# 住在海边潮：敞开或未密封的干货、炒货、点心、腊货返潮更快；密封罐、拧紧铁桶、未开封罐头或收着放免除此惩罚
HUMID_HOMES = ("海边小镇",)
HUMID_KINDS = ("干货调料粮食", "坚果炒货", "耐放糕饼点心", "腊肉腊肠咸鱼")
HUMID_FACTOR = 1.5
HUMID_SUMMER = 2.0
COOKED = ("熟菜炒菜", "熟汤羹粥", "熟饭熟面", "熟肉卤味")
STARCH = ("熟饭熟面", "馒头面包主食", "鲜肉软点心")  # 会回生发硬的
SOY = ("鲜水豆腐", "豆干千张", "鲜豆浆豆芽")
# 泡在水里：这些泡着好（豆腐、豆芽、切开的根茎、菜根插水里），这些泡了反而坏得快（生肉、熟食泡水），干货泡在水里是泡发
SOAK_GOOD = SOY + VEG + ("普通水果",)
SOAK_BAD = RAW_MEAT + COOKED + ("馒头面包主食", "鲜肉软点心", "耐放糕饼点心")
SOAK_SWELL = ("干货调料粮食", "坚果炒货")
SWELL_LIFE = 36.0  # 泡发了的干货：跟鲜货差不多，一天半就得吃
# 挂着通风：腊货、干货、葱姜蒜、根茎挂着好；嫩叶菜、浆果、水果、熟食一吹就蔫
HANG_GOOD = ("腊肉腊肠咸鱼", "干货调料粮食", "葱姜蒜调味根茎", "耐储根茎瓜菜", "耐放硬果")
HANG_BAD = ("娇嫩细叶菜", "娇嫩浆果", "普通水果") + COOKED
# 活养着：屋里死水盆养 72h；装网兜/竹篓吊在船舷流动海里活养可活 10～14 天（取 12 天 = 288h）
LIVE_LIMIT = {"生鱼虾水产": 72.0}
SEA_LIVE_LIMIT = 288.0
LIVE_DEFAULT = 240.0
LIVE_THIN_HOURS = 48.0
SEA_LIVE_THIN_HOURS = 192.0
SEA_LIVE_WORDS = ("海里", "海水", "船舷", "网兜", "竹篓", "蟹笼", "码头")


def is_sea_live(spot: str, place: str) -> bool:
    if spot == "船舷海里活养":
        return True
    text = _clean(place)
    return any(w in text for w in SEA_LIVE_WORDS)


def live_limit_of(kind: str, spot: str = "", place: str = "") -> float:
    if kind == "生鱼虾水产" and is_sea_live(spot, place):
        return SEA_LIVE_LIMIT
    return LIVE_LIMIT.get(kind, LIVE_DEFAULT)


# 凉吃的：这么凉以下算镇着（井水/海水十五六度），这么暖以上慢慢变温
CHILL_AT = 16.5
WARM_AT = 20.0
TEXTURE_HURT = {
    "dry": 0.5, "cut_dry": 0.25, "soggy": 0.5, "weep": 0.45, "mush": 0.55, "cool": 0.3, "chill": 0.3, "melt": 0.7,
    "reheat": 0.45, "burn": 0.45, "refreeze": 0.5, "frozen_bad": 0.7, "thawed": 0.1, "chill_inj": 0.5, "stale": 0.35,
    "rancid": 0.7, "aroma": 0.4, "egg": 0.25, "ripen": 0.6, "veg_age": 0.4, "yellow": 0.35, "sprout": 0.4,
    "green": 1.0, "bitter": 0.5, "brown": 0.3, "bruise": 0.35, "absorb": 0.45, "drip": 0.5, "live": 0.4, "rain": 0.3,
    "raw": 0.6,
}
TEXTURE_SOME = 0.3


def cover_rate(keep: str, kind: str) -> float:
    """怎么放 → 坏得快慢的倍数（看东西）。"""
    if keep == "罩着放":
        return 1.1
    if keep == "敞着放":
        return 1.25
    if keep == "泡在水里":
        return 0.7 if kind in SOAK_GOOD else (1.3 if kind in SOAK_BAD else 1.0)
    if keep == "挂着通风":
        return 0.6 if kind in HANG_GOOD else (1.2 if kind in HANG_BAD else 0.9)
    return 1.0


# ---------- 加工：结构化保鲜工艺动作 ----------

PROCESS_STEPS = ("腌上了", "轻腌", "重盐腌", "糖渍", "醋泡", "酱渍", "油封", "灰沙埋", "晒上了", "炉烘", "熏上了")
SALT_SLOW = 0.35
SALT_SLOW_MEAT = 0.30
LIGHT_SALT_SLOW_MEAT = 0.50
LIGHT_SALT_LIFE = 72.0       # 鲜鱼肉抹盐轻腌即刻抑菌，常温可放 2.5～3 天（深秋阴凉处 3～4 天）
OVERNIGHT_DRY_NEED = 9.0     # 盐腌水产晒 8～12 个太阳小时（取 9h）即成「一夜干/半干咸鱼」
OVERNIGHT_DRY_LIFE = 240.0   # 一夜干/半干咸鱼阴凉通风可放约 10 天
SALT_SLOW_PRODUCE = 0.25
SMOKE_SLOW = 0.5   # 熏着的时候
DRY_SLOW = 0.6     # 晒干到头时慢这么多（晒到一半慢一半）


def salt_need(kind: str) -> float:
    """重盐腌多少个钟头（20 度）算彻底腌透。"""
    if kind == "生鱼虾水产":
        return 72.0
    if kind in RAW_MEAT:
        return 96.0
    if kind in PRODUCE + SOY + ("禽蛋类",):
        return 72.0
    return 48.0


def salt_life(kind: str, base: float) -> float:
    """腌透了能放多久：菜、豆腐、蛋按咸菜、咸蛋，肉鱼按咸肉咸鱼。"""
    if kind in RAW_MEAT + ("熟肉卤味",):
        return 1440.0
    if kind in PRODUCE + SOY + ("禽蛋类",):
        return 720.0
    return max(base * 4, 240.0)


def dry_need(kind: str, salted: bool) -> float:
    """晒多少（大太阳底下晒一个钟头算 1）算彻底晒成鱼干/肉干。
    抹过盐的咸鱼渗透脱水更快、抑菌防臭，所需日照短于淡鱼干。"""
    if kind == "生鱼虾水产":
        return 18.0 if salted else 28.0
    if kind in RAW_MEAT:
        return 36.0 if salted else 60.0
    return 30.0


def dry_life(kind: str, base: float, salted: bool) -> float:
    """彻底晒干后的保质期（小时）：咸鱼干/咸肉干盐分+低水分双重抑菌，比淡晒鱼干更耐放（>= 2160h）。"""
    if kind in RAW_MEAT:
        return 2880.0 if salted else 1800.0
    if kind in PRODUCE:
        return 4320.0
    return max(base * 6, 720.0)


def smoke_need(kind: str) -> float:
    """熏多少个钟头算熏好：肉挂灶头熏一天半，鱼大半天，豆干、蛋几个钟头。"""
    if kind == "生鱼虾水产":
        return 18.0
    if kind in RAW_MEAT:
        return 36.0
    if kind in SOY:
        return 4.0
    if kind == "禽蛋类":
        return 3.0
    if kind == "熟肉卤味":
        return 6.0
    return 12.0


def smoke_life(kind: str, base: float, salted: bool) -> float:
    if kind in RAW_MEAT:
        return 2880.0 if salted else 720.0
    if kind in SOY + ("禽蛋类", "熟肉卤味"):
        return 240.0
    return max(base * 3, 240.0)


def _wind_of(kind: str) -> int:
    m = re.search(r"(\d+)级风", str(kind or ""))
    return int(m.group(1)) if m else 2


def dry_rate(
    spot: str, keep: str, moment: datetime.datetime, weather_text, place: str = "", extra_text: str = "",
    fire_lit: bool = True, stove_drying: bool = False,
) -> float:
    """这一刻晒干了多少：大太阳底下一个钟头算 1，阴天、多云少些，夜里海风通风也能慢慢收干；
    阴雨/海雾天挂在室内柴炉边或烟管旁（what="炉烘" 或炉旁烘干），仅当炉火真点着（含余温）时快速脱水（0.85/h），冷炉子按普通室内算；露天淋雨返潮。"""
    stove_ctx = _clean(place + " " + extra_text)
    if stove_drying or (any(w in stove_ctx for w in STOVE_DRY_WORDS) and spot not in ("太阳底下", "屋外")):
        return 0.85 if fire_lit else 0.05
    kind = weather_kind(weather_text)
    exposed = spot in ("太阳底下", "屋外") and keep != "收着放"
    if exposed and wet_weather(weather_text):
        return -1.0
    if spot == "太阳底下":
        gust = 1 + 0.06 * _wind_of(kind)
        if not daytime(moment):
            return 0.25 * gust
        if any(w in kind for w in ("晴热", "暖阳", "回暖", "晴")) and sunny(weather_text):
            return 1.3 * gust
        return (0.65 if any(w in kind for w in ("多云", "阴", "雾")) else 1.0) * gust
    if spot == "屋外" or keep == "挂着通风":
        return 0.4 * (0.3 if "雾" in kind else 1.0) * (1 + 0.1 * _wind_of(kind))
    if spot == "灶上温着":
        return 0.55 if fire_lit else 0.12
    return 0.08 if keep in ("敞着放", "罩着放") else 0.02


# ---------- 口感：每种毛病哪些东西会、门槛多少 ----------

def _has(name: str, words) -> bool:
    return any(w in name for w in words)


LEAFY_DISH = ("青菜", "菠菜", "白菜", "油麦", "生菜", "空心菜", "菜心", "芥兰", "豆苗", "茼蒿", "苋菜", "上海青",
              "鸡毛菜", "油菜", "西兰花", "菜花")
MEAT_WORDS = ("肉", "排骨", "鸡", "鸭", "鹅", "猪", "牛", "羊", "五花", "蹄", "红烧", "东坡", "肘", "腊")
SOUP_WORDS = ("汤", "粥", "羹", "奶", "豆浆", "糊")
NOODLE_WORDS = ("面", "粉", "米线", "馄饨", "抄手", "云吞", "饺子", "汤圆", "疙瘩", "乌冬")
CRISP_FRIED = ("炸", "酥", "春卷", "油条", "天妇罗", "锅巴", "煎饺", "脆皮", "麻花", "炸鸡")
CRISP_SNACK = ("饼干", "薯片", "仙贝", "米饼", "锅巴", "爆米花", "麻花", "脆", "酥饼", "瓜子", "花生", "炒豆")
STICKY_RICE = ("年糕", "粽子", "糯米", "团子", "麻糬", "糍粑", "汤圆", "饭团", "寿司", "大福")
SPICE_WORDS = ("花椒", "八角", "桂皮", "胡椒", "孜然", "香叶", "咖喱", "辣椒面", "辣椒粉", "五香", "十三香", "茴香",
               "草果", "丁香", "肉桂", "山奈")
GROUND_SPICE = ("椒盐", "胡椒粉", "花椒粉", "辣椒面", "辣椒粉", "五香粉", "十三香", "孜然粉", "咖喱粉", "现磨")
HERB_CUT = ("葱花", "香菜末", "蒜末", "姜末", "葱末", "蒜泥", "姜丝", "葱段", "香葱")
COOKED_EGG = ("咸蛋", "皮蛋", "松花", "卤蛋", "茶叶蛋", "煎蛋", "荷包蛋", "蛋羹", "熟蛋", "煮蛋", "炒蛋", "溏心")
STEW_WORDS = ("卤", "炖", "红烧", "焖", "咖喱", "酱", "烧肉", "东坡", "糖醋", "叉烧", "回锅", "扣肉", "煨")
QUICK_MARINATE = ("凉拌", "拌", "腌黄瓜", "醋泡")
AGED_WORDS = ("陈皮", "普洱", "老茶", "黄酒", "火腿", "腊肉", "腊肠", "香肠", "咸肉")
HOT_COOK = ("红烧", "炖", "焖", "烧", "煮", "蒸", "炒", "热")
COLD_TREATS = ("冰淇淋", "冰激凌", "雪糕", "冰棍", "冰棒", "冰块", "刨冰", "冰沙")
CHILL_FOODS = ("西瓜", "哈密瓜", "甜瓜", "凉茶", "酸梅汤", "绿豆汤", "冰粉", "凉粉", "果冻", "汽水", "啤酒", "冷面", "凉面",
               "豆花", "仙草", "双皮奶", "布丁", "凉皮")
RIPEN = (
    (("香蕉",), (48, 120, 200), "做成香蕉饼"),
    (("猕猴桃", "奇异果"), (96, 240, 400), "打成汁、做果酱"),
    (("芒果",), (72, 168, 260), "打成汁、做冰沙"),
    (("柿子",), (96, 240, 400), "做柿饼、打成泥"),
    (("油桃", "水蜜桃", "桃"), (48, 120, 200), "做果酱"),
    (("梨",), (96, 240, 400), "煮梨水"),
    (("番茄", "西红柿"), (72, 192, 300), "做番茄炒蛋、熬汤"),
    (("牛油果",), (72, 144, 220), "捣成泥"),
    (("李子", "杏"), (48, 120, 200), "做果酱"),
    (("木瓜",), (72, 168, 260), "炖汤"),
    (("哈密瓜", "甜瓜"), (72, 192, 300), "赶紧吃掉"),
    (("无花果",), (24, 60, 100), "做果酱"),
    (("枇杷",), (48, 120, 180), "熬枇杷膏"),
    (("苹果",), (336, 800, 1600), "削皮炖水"),
)
THICK_SKIN = ("香蕉", "橘", "橙", "柚", "柑", "西瓜", "南瓜", "冬瓜", "椰子", "菠萝", "榴莲", "哈密瓜")
RIPE_WORD = {"番茄": "红透了", "西红柿": "红透了", "柿子": "软透了，正甜"}
VEG_AGE = (
    (("玉米",), (12, 36), ("没那么甜了", "不甜了，嚼着发粉")),
    (("豌豆", "甜豆", "荷兰豆", "毛豆"), (12, 36), ("有点老了", "老了，不甜了")),
    (("竹笋", "春笋", "冬笋", "笋"), (10, 30), ("有点老了", "老了，嚼着柴")),
    (("豆角", "四季豆", "扁豆", "豇豆"), (48, 110), ("有点老了", "老了，筋多")),
    (("芦笋",), (24, 72), ("有点老了", "老了，发柴")),
    (("秋葵",), (24, 60), ("有点老了", "老了，嚼不动")),
    (("茭白",), (36, 90), ("有点老了", "老了，发糠")),
)
SWEETEN = ((("红薯", "地瓜"), 120, "放了几天，更甜了"), (("南瓜",), 240, "放了一阵，更甜更面了"))
YELLOW_NAMES = ((("西兰花", "菜花"), (48, 110), "花球有点发黄", "花球黄了"),
                (("黄瓜",), (96, 200), "有点发黄", "发黄了"),
                (("香菜", "葱", "芹菜", "韭菜", "蒜苗"), (48, 120), "叶子有点发黄", "叶子黄了"))
YELLOW_KINDS = {"娇嫩细叶菜": (30, 72), "耐储大叶菜": (96, 220), "鲜豆浆豆芽": (24, 60)}
SPROUT = (
    (("土豆", "马铃薯", "洋芋"), (336, 672), "冒了点芽，挖掉芽眼还能吃", "芽长多了，芽和发绿的地方有毒，别吃了", True),
    (("洋葱",), (504, 1080), "冒了点芽", "芽长出来了，芯子发空", False),
    (("大蒜", "蒜头"), (504, 1080), "冒了点芽", "芽长出来了，蒜瓣发空", False),
    (("生姜", "老姜", "姜"), (504, 960), "冒芽了，姜冒芽还能吃", "芽长多了，姜发干", False),
    (("红薯", "地瓜"), (480, 960), "冒了点芽", "芽长多了，口感变柴", False),
    (("芋头",), (480, 960), "冒了点芽", "芽长多了，口感变差", False),
)
POTATO = ("土豆", "马铃薯", "洋芋")
CHILL_INJURY = (
    (("香蕉",), 6.0, "皮冻得有点发黑", "皮全黑了，里面发软"),
    (("芒果", "菠萝", "木瓜", "牛油果"), 5.0, "冻得有点没味", "冻伤了，发软没味"),
    (("番茄", "西红柿"), 3.0, "冻得有点发面没味", "冻得发面，没番茄味了"),
    (("黄瓜", "茄子", "青椒", "苦瓜", "西葫芦"), 3.0, "冻得起了点水泡", "冻得发软起水泡"),
    (("红薯", "地瓜", "芋头"), 3.5, "冻得有点发硬心", "冻坏了，心发硬"),
    (("土豆", "马铃薯", "洋芋"), 1.5, "冻得有点发甜", "冻得发甜，一炒就发黑"),
)
BROWN_NAMES = ("苹果", "梨", "土豆", "马铃薯", "藕", "茄子", "牛油果", "香蕉", "桃", "山药", "芋头", "红薯", "地瓜", "蘑菇", "生菜")
BITTER_CARROT = ("胡萝卜", "红萝卜")
BITTER_LETTUCE = ("生菜", "莴苣", "油麦菜", "莴笋")
ODOR_WORDS = (
    (("榴莲", "臭豆腐", "咸鱼", "鱼干", "虾酱", "腐乳", "韭菜", "蒜泥", "大蒜", "咖喱", "泡菜", "酸菜", "咸菜", "腌菜"), 1.0),
    (("洋葱", "葱", "香菜", "蒜", "卤", "熏", "鱼", "芝士", "奶酪"), 0.8),
    (("虾", "蟹", "海鲜", "生蚝", "腊肉", "腊肠", "姜", "辣椒酱", "豆瓣"), 0.6),
    (("酱", "芹菜"), 0.4),
)
ODOR_KINDS = {"生鱼虾水产": 0.8, "腌菜酱菜泡菜": 0.9, "熟肉卤味": 0.6, "腊肉腊肠咸鱼": 0.7, "葱姜蒜调味根茎": 0.8}
ABSORB_KINDS = {"鲜水豆腐": 1.0, "豆干千张": 0.6, "熟饭熟面": 0.9, "馒头面包主食": 0.9, "鲜肉软点心": 0.7,
                "耐放糕饼点心": 0.8, "鲜奶乳饮": 0.9, "奶酪黄油": 1.0, "禽蛋类": 0.4, "普通水果": 0.15, "娇嫩浆果": 0.3,
                "熟菜炒菜": 0.4, "熟汤羹粥": 0.5, "茶汤鲜饮": 0.6}
ODOR_COVER = {"收着放": 0.15, "罩着放": 0.9, "敞着放": 1.0, "挂着通风": 0.8, "泡在水里": 0.6, "活养着": 0.3}
ETHYLENE = ((("苹果", "香蕉"), 1.0), (("梨", "桃", "牛油果"), 0.8), (("番茄", "西红柿", "哈密瓜", "甜瓜"), 0.7),
            (("芒果", "李子", "杏", "柿子", "无花果"), 0.6))
READY_KINDS = ("熟菜炒菜", "熟肉卤味", "熟饭熟面", "熟汤羹粥", "普通水果", "娇嫩浆果", "馒头面包主食", "耐放糕饼点心",
               "鲜肉软点心", "奶酪黄油", "鲜奶乳饮")
FREEZE_BAD_KINDS = ("娇嫩细叶菜", "耐储大叶菜", "茄果瓜豆菜", "娇嫩浆果", "普通水果", "鲜奶乳饮", "禽蛋类", "鲜水豆腐")
NO_BURN_KINDS = ("干货调料粮食", "坚果炒货", "腌菜酱菜泡菜")
REFREEZE_KINDS = RAW_MEAT + COOKED + ("鲜肉软点心", "馒头面包主食")
DRY_TABLE = {
    "娇嫩细叶菜": (5, 14, "叶子有点蔫", "叶子蔫了", "泡会儿冷水能缓过来些"),
    "耐储大叶菜": (18, 48, "叶子有点蔫", "叶子蔫了", "泡会儿冷水能缓过来些"),
    "菌菇类": (24, 60, "有点发干", "干瘪发皱了", ""),
    "茄果瓜豆菜": (36, 96, "皮有点皱", "皱巴巴的，不水灵了", ""),
    "葱姜蒜调味根茎": (72, 200, "有点干瘪", "干瘪了", ""),
    "娇嫩浆果": (12, 30, "有点发蔫", "蔫了，皱巴巴的", ""),
    "普通水果": (48, 120, "皮有点皱", "皱皮发蔫了", ""),
    "耐放硬果": (120, 300, "皮有点皱", "皱皮了", ""),
    "熟菜炒菜": (4, 12, "面上有点发干", "面上干了一层", "加点水热一热"),
    "熟肉卤味": (6, 18, "切面有点发干", "发干发硬了", "回锅加点汤"),
    "馒头面包主食": (8, 24, "有点发干", "干巴巴的", "蒸一蒸能软回来"),
    "鲜肉软点心": (6, 18, "皮有点发干", "皮干了", "蒸一蒸能软回来"),
    "耐放糕饼点心": (36, 96, "有点发干", "干巴巴的", ""),
    "奶酪黄油": (48, 150, "边上有点发干", "边上干硬了", "切掉边上那层"),
    "鲜水豆腐": (8, 24, "面上有点发干", "发干起皮了", "泡进清水里"),
    "豆干千张": (24, 72, "有点发干", "干硬了", ""),
}
SPOT_DRY = {
    "冰箱": 1.4, "地窖": 0.4, "井里": 0.2, "阴凉处": 0.85, "舱底阴凉处": 0.65,
    "海水/冷水镇着": 0.3, "船舷海里活养": 0.0, "屋外": 1.3, "太阳底下": 2.0, "灶上温着": 1.5,
}
COVER_DRY = {"收着放": 0.3, "罩着放": 0.85, "敞着放": 1.0, "挂着通风": 1.6, "活养着": 0.0}
SPOT_SOGGY = {
    "冰箱": 1.6, "地窖": 2.0, "井里": 3.0, "舱底阴凉处": 1.3, "海水/冷水镇着": 2.0,
    "船舷海里活养": 2.5, "屋外": 1.3, "灶上温着": 1.5, "太阳底下": 0.6, "冻着": 0.2,
}
COVER_SOGGY = {"收着放": 0.12, "罩着放": 0.8, "敞着放": 1.0, "挂着通风": 0.4, "活养着": 1.0}


def _base_profile(name, kind) -> dict:
    """基础变坏方式：发干、出水、受潮、串味、回锅等。"""
    name = _clean(name)
    p: dict = {}
    if kind in DRY_TABLE and not (kind in FRUIT + ("茄果瓜豆菜",) and _has(name, THICK_SKIN)):
        h1, h2, t1, t2, fix = DRY_TABLE[kind]
        p["dry"] = {"h": (h1, h2), "text": (t1, t2), "fix": fix,
                    "soak_ok": kind in VEG + FRUIT + SOY}
    if kind == "耐储根茎瓜菜":
        p["cut_dry"] = {"h": (6, 18), "text": ("切口有点发干", "切口干了"), "fix": ""}
    cooked_like = kind in COOKED + ("耐放糕饼点心", "别的吃的", "鲜肉软点心")
    if cooked_like and _has(name, CRISP_FRIED):
        p["soggy"] = {"h": (1.0, 4.0), "text": ("有点回软了", "软塌塌的，不脆了"), "fix": "回锅炸一下或者烤一烤能复脆",
                      "reset": True, "fried": True}
    elif _has(name, CRISP_SNACK) or kind == "坚果炒货":
        p["soggy"] = {"h": (18, 60), "text": ("有点受潮，不太脆了", "受潮发软了"), "fix": "烤一烤能缓回来",
                      "reset": True, "fried": False}
    elif kind == "干货调料粮食" and (name.endswith(("盐", "糖")) or _has(name, ("白糖", "红糖", "砂糖", "冰糖", "糖粉"))):
        p["soggy"] = {"h": (168, 600), "text": ("有点结块", "结成块了"), "fix": "敲散就行", "reset": False, "fried": False,
                      "hurt": 0.15}
    if _has(name, ("凉拌", "拍黄瓜", "沙拉", "凉菜")) or (kind in COOKED and "拌" in name and not _has(name, NOODLE_WORDS)):
        p["weep"] = {"h": (1.0, 4.0), "text": ("有点出汤了", "出了一盘汤，软塌塌的"), "fix": "倒掉汤凑合吃"}
    elif kind == "熟菜炒菜" and _has(name, LEAFY_DISH):
        p["weep"] = {"h": (3, 10), "text": ("有点出水", "出水发软了"), "fix": ""}
    elif kind == "鲜水豆腐":
        p["weep"] = {"h": (24, 60), "text": ("有点出水变老", "出水变老了"), "fix": "", "tofu": True}
    elif kind in ("普通水果", "娇嫩浆果", "茄果瓜豆菜") and _has(name, ("瓜", "桃", "梨", "番茄", "西红柿", "草莓", "芒果", "菠萝")):
        p["weep"] = {"h": (4, 12), "text": ("切口有点出水", "出了不少汁水，软了"), "fix": "", "cut": True}
    if kind in COOKED + ("鲜肉软点心",) and _has(name, NOODLE_WORDS) and "面包" not in name:
        if "汤" in name or kind == "熟汤羹粥":
            p["mush"] = {"h": (0.25, 0.8), "text": ("有点坨了", "坨成一碗了，面都泡涨了"), "fix": "加点汤热一热勉强能吃", "reset": False}
        else:
            p["mush"] = {"h": (1.0, 3.0), "text": ("有点坨了", "坨成一团了"), "fix": "过一下热水能散开些", "reset": False}
    elif kind in COOKED and _has(name, ("粥", "糊")):
        p["mush"] = {"h": (1.5, 6.0), "text": ("变稠了", "稠成一坨了"), "fix": "加点水热一热就行", "reset": True}
    elif _has(name, ("泡饭",)):
        p["mush"] = {"h": (0.3, 1.0), "text": ("饭泡涨了", "泡成一碗糊了"), "fix": "", "reset": False}
    hot = kind in ("熟菜炒菜", "熟汤羹粥", "熟饭熟面", "鲜肉软点心") or (kind == "熟肉卤味" and _has(name, HOT_COOK)) \
        or (kind == "茶汤鲜饮" and not _has(name, CHILL_FOODS + ("凉", "冰")))
    if hot and not _has(name, ("凉拌", "凉菜", "沙拉") + CHILL_FOODS):
        extra = ""
        if _has(name, MEAT_WORDS) and kind != "熟汤羹粥":
            extra = "，油都凝住了"
        elif _has(name, SOUP_WORDS):
            extra = "，面上结了层皮"
        p["cool"] = {"h": (1.0, 2.5), "text": ("放温乎了", "凉透了" + extra), "fix": "热一热就行"}
    if _has(name, COLD_TREATS):
        p["melt"] = {"h": (0.15, 0.5), "text": ("开始化了", "化成水了"), "fix": "赶紧放回冻着"}
    elif _has(name, CHILL_FOODS):
        p["chill"] = {"h": (0.4, 1.2), "text": ("没那么凉了", "变温了，不冰了"), "fix": "放到冷水或阴凉处再镇一镇"}
    if kind in COOKED + ("鲜肉软点心",):
        if _has(name, LEAFY_DISH):
            texts = ("回锅两回，有点发黄", "热了太多回，菜都黄烂了")
        elif _has(name, CRISP_FRIED):
            texts = ("越热越硬", "热了太多回，又硬又油")
        elif _has(name, SOUP_WORDS):
            texts = ("热了几回，有点熬咸了", "熬了太多回，又咸又浓")
        elif _has(name, MEAT_WORDS):
            texts = ("回锅两回，肉有点柴", "热了太多回，肉都柴了")
        else:
            texts = ("回锅两回，没那么好吃了", "热了太多回，没什么味了")
        p["reheat"] = {"text": texts}
    if kind not in NO_BURN_KINDS and not _has(name, COLD_TREATS):
        p["burn"] = {"h": (336, 1080), "text": ("冻久了，表面有点发干发白", "冻伤了，表面干柴发白"), "fix": ""}
    if kind in REFREEZE_KINDS:
        p["refreeze"] = {"text": ("化过又冻，口感差了点", "化了又冻好几回，又柴又出水")}
    watery = "weep" in p and not p["weep"].get("tofu")
    if kind in FREEZE_BAD_KINDS or (kind == "熟菜炒菜" and _has(name, LEAFY_DISH)) or watery:
        if kind == "鲜水豆腐":
            p["frozen_bad"] = {"text": "冻成冻豆腐了，一个个小孔，炖汤正好", "neutral": True, "hurt": 0.0}
        elif kind == "鲜奶乳饮":
            p["frozen_bad"] = {"text": "冻过了，化开会分层"}
        elif kind == "禽蛋类":
            p["frozen_bad"] = {"text": "冻裂了"}
        else:
            p["frozen_bad"] = {"text": "冻上了，化开就软烂出水"}
    if kind in RAW_MEAT:
        p["thawed"] = {"text": "化开了，出了点血水"}
    return p


def _produce_profile(name, kind, p: dict, fresh: bool) -> None:
    """生鲜再叠成熟度、发芽、发黄、碰伤等按名字识别的变化。"""
    for words, below, t1, t2 in CHILL_INJURY if fresh else ():
        if _has(name, words):
            p["chill_inj"] = {"h": (12, 48), "below": below, "text": (t1, t2), "fix": ""}
            break
    if kind in STARCH + ("耐放糕饼点心",):
        if _has(name, STICKY_RICE):
            p["stale"] = {"h": (6, 16), "text": ("有点发硬", "硬邦邦的，得蒸软了再吃"), "fix": "蒸一蒸就软"}
        elif kind == "熟饭熟面" and "饭" in name:
            p["stale"] = {"h": (5, 14), "text": ("有点发硬", "硬了，得热一热"), "fix": "热一热，或者炒成炒饭"}
        elif kind == "馒头面包主食":
            p["stale"] = {"h": (10, 30), "text": ("皮有点干硬", "发硬了"), "fix": "蒸一蒸就软"}
        elif kind == "鲜肉软点心":
            p["stale"] = {"h": (8, 20), "text": ("有点发硬", "皮硬了"), "fix": "蒸一蒸就软"}
    if kind == "坚果炒货":
        p["rancid"] = {"h": (720, 2000), "text": ("有点油哈喇味了", "哈喇味重了")}
    elif kind == "干货调料粮食" and "油" in name and not _has(name, ("酱油", "蚝油")):
        p["rancid"] = {"h": (1440, 3600), "text": ("有点油哈喇味了", "哈喇味重了")}
    elif _has(name, CRISP_FRIED) and kind in COOKED + ("耐放糕饼点心", "别的吃的"):
        p["rancid"] = {"h": (30, 80), "text": ("有点油哈喇味了", "哈喇味重了")}
    elif _has(name, ("饼干", "薯片")):
        p["rancid"] = {"h": (600, 1500), "text": ("有点油哈喇味了", "哈喇味重了")}
    elif kind == "腊肉腊肠咸鱼":
        p["rancid"] = {"h": (800, 1300), "text": ("有点油哈喇味了", "哈喇味重了")}
    if _has(name, GROUND_SPICE):
        p["aroma"] = {"h": (168, 720), "text": ("香味淡了点", "放久了，不怎么香了"), "cut": False}
    elif _has(name, SPICE_WORDS):
        p["aroma"] = {"h": (1440, 4320), "text": ("香味淡了点", "放久了，不怎么香了"), "cut": False}
    elif kind == "干货调料粮食" and "茶" in name:
        p["aroma"] = {"h": (720, 2880), "text": ("香味淡了点", "放久了，不怎么香了"), "cut": False}
    elif "咖啡" in name:
        p["aroma"] = {"h": (360, 1440), "text": ("香味淡了点", "放久了，不怎么香了"), "cut": False}
    elif _has(name, HERB_CUT):
        p["aroma"] = {"h": (3, 10), "text": ("香味淡了点", "不香了，蔫巴巴的"), "cut": True}
    if kind == "禽蛋类" and not _has(name, COOKED_EGG):
        p["egg"] = {"h": (168, 480), "text": ("放了几天，蛋清有点稀", "放久了，蛋清稀得散开")}
    for words, hours, fix in RIPEN if fresh else ():
        if _has(name, words):
            word = next((v for k, v in RIPE_WORD.items() if k in name), "熟透了，正甜")
            if "苹果" in name:
                p["ripen"] = {"h": hours, "ripe": "", "text": ("有点发面", "面得没口感了"), "fix": fix}
            else:
                p["ripen"] = {"h": hours, "ripe": word, "text": ("有点熟过头，软了", "熟过头了，软烂发黑"), "fix": fix}
            break
    for words, hours, texts in VEG_AGE if fresh else ():
        if _has(name, words):
            p["veg_age"] = {"h": hours, "text": texts}
            break
    for words, hours, text in SWEETEN if fresh else ():
        if _has(name, words):
            p["sweeten"] = {"h": hours, "text": text}
            break
    for words, hours, t1, t2 in YELLOW_NAMES if fresh else ():
        if _has(name, words):
            p["yellow"] = {"h": hours, "text": (t1, t2)}
            break
    else:
        if kind in YELLOW_KINDS:
            p["yellow"] = {"h": YELLOW_KINDS[kind], "text": ("有点发黄", "发黄了")}
    for words, hours, t1, t2, danger in SPROUT if fresh else ():
        if _has(name, words):
            p["sprout"] = {"h": hours, "text": (t1, t2), "danger": danger, "hurt": 1.0 if danger else TEXTURE_HURT["sprout"]}
            break
    if fresh and _has(name, POTATO):
        p["green"] = {"h": (8, 30), "text": ("皮有点发绿，削厚点", "发绿了，有毒，别吃了")}
    if fresh and _has(name, BITTER_CARROT):
        p["bitter"] = {"h": (24, 72), "text": ("有点发苦", "发苦了"), "carrot": True}
    elif fresh and _has(name, BITTER_LETTUCE):
        p["bitter"] = {"h": (72, 150), "text": ("有点发苦", "发苦了"), "carrot": False}
    if fresh and _has(name, BROWN_NAMES):
        p["brown"] = {"h": (0.4, 2.0), "text": ("切口有点发黄", "切口发黑了"), "fix": "泡清水、挤点柠檬能防"}
    if kind in PRODUCE:
        p["bruise"] = {"h": (6, 24), "text": ("碰伤的地方有点发黑", "碰伤的地方发黑发软了"), "fix": "挖掉那块"}
    sens = 0.0 if _has(name, THICK_SKIN) else ABSORB_KINDS.get(kind, 0.0)
    if sens and odor_of(name, kind)[0] < 0.5:
        p["absorb"] = {"h": (2.0, 6.0), "sens": sens}
    if kind in READY_KINDS:
        p["drip"] = {"h": (1.0, 1.0)}
    if _has(name, STEW_WORDS) and kind in COOKED:
        p["marinate"] = {"h": 6.0, "text": "隔了一阵，更入味了"}
    elif _has(name, QUICK_MARINATE):
        p["marinate"] = {"h": 0.3, "until": 1.5, "text": "拌好一会儿，入味了"}
    if _has(name, AGED_WORDS) or kind == "腊肉腊肠咸鱼":
        p["aged"] = {"h": 720.0, "text": "放了一阵，越放越香"}


def profile(name, kind) -> dict:
    """这件吃的会有哪几种口感变化、各自的门槛和说法（按名字、分类定，跟放法无关）。"""
    name = _clean(name)
    p = _base_profile(name, kind)
    _produce_profile(name, kind, p, kind in PRODUCE or kind == "别的吃的")
    return p


def odor_of(name, kind) -> tuple:
    """这件东西的气味有多冲（0～1）、拿什么叫它（串了谁的味）。"""
    name = _clean(name)
    strength = ODOR_KINDS.get(kind, 0.0)
    for words, value in ODOR_WORDS:
        if _has(name, words):
            strength = max(strength, value)
            break
    return strength, name[:6]


def ethylene_of(name) -> float:
    name = _clean(name)
    for words, value in ETHYLENE:
        if _has(name, words):
            return value
    return 0.0


# ---------- 东西之间：按「放在哪 + 地点」归堆 ----------

ENCLOSED = ("柜", "橱", "罐", "缸", "盒", "坛", "箱", "笼", "篓", "舱底")
VAGUE_PLACE = "没说清放哪"


def space_key(spot: str, place: str) -> str:
    """同一堆的才互相影响：冰箱、冻着、地窖、井里、舱底阴凉处、船舷海里活养各算一堆；别的按同样冷热 + 同一个地点。"""
    if spot in ("冰箱", "冻着", "地窖", "井里", "舱底阴凉处", "船舷海里活养"):
        return spot
    text = _clean(place)
    if not text or VAGUE_PLACE in text:
        return ""
    return "%s|%s" % (spot or DEFAULT_SPOT, text)


def space_closeness(key: str) -> float:
    """这一堆有多闷（串味多容易）：冰箱最闷，柜子、罐子里其次，船舷海里活养和屋外几乎不串。"""
    if key == "冰箱":
        return 1.3
    if key == "冻着":
        return 0.3
    if key in ("地窖", "舱底阴凉处"):
        return 0.9
    if key == "井里":
        return 0.6
    if key == "船舷海里活养":
        return 0.1
    spot, _, place = key.partition("|")
    if spot in ("屋外", "太阳底下", "船舷海里活养"):
        return 0.2
    if spot == "海水/冷水镇着":
        return 0.4
    return 1.2 if any(w in place for w in ENCLOSED) else 0.6


class SpaceIndex:
    """此刻存货里每件吃的、每一步待在哪一堆、待了多久（东西之间的影响用）。heat：做好了 / 热了一下的时刻（冒热气）。"""

    def __init__(self, items, now: datetime.datetime, kind_hours=None) -> None:
        self.rows: dict = {}
        flat = now.replace(tzinfo=None)
        for item in items:
            if str(item.get("cat") or "food") != "food" and str(item.get("kind") or "") not in KINDS:
                continue
            stages = [x for x in item.get("stages") or [] if parse_time(x.get("at")) is not None]
            if not stages:
                continue
            name, kind = str(item.get("name") or ""), str(item.get("kind") or "")
            odor, label = odor_of(name, kind)
            info = {"id": str(item.get("id")), "name": name, "kind": kind, "odor": odor, "label": label,
                    "ethylene": ethylene_of(name), "raw": kind in RAW_MEAT, "heat": []}
            cover, spot, state, place = DEFAULT_KEEP, DEFAULT_SPOT, DEFAULT_STATE, ""
            for i, stage in enumerate(stages):
                start = parse_time(stage.get("at"))
                what = str(stage.get("what") or "")
                if what in ("吃完了", "用完了", "卖了", "换出去了", "丢了", "坏了扔了", "送人了", "记错了"):
                    break
                if (i == 0 and what == "做好了") or what == "热了一下":
                    info["heat"].append(start)
                c, s = split_keep(stage.get("keep"), stage.get("spot"), stage.get("place"))
                cover, spot = c or cover, s or spot
                place = str(stage.get("place") or "") or place
                end = parse_time(stages[i + 1].get("at")) if i + 1 < len(stages) else flat
                key = space_key(spot, place)
                if key and end > start:
                    self.rows.setdefault(key, []).append((start, end, cover, info))

    def at(self, key: str, moment: datetime.datetime, me: str) -> list:
        """这一刻跟它在同一堆里的别的东西：[(怎么放, 那件的信息)]。"""
        if not key:
            return []
        return [(cover, info) for start, end, cover, info in self.rows.get(key, ())
                if start <= moment < end and info["id"] != me]


def _hot(info: dict, moment: datetime.datetime) -> bool:
    return any(0 <= (moment - t).total_seconds() < 1800 for t in info["heat"])


def _degree(value: float, h1: float, h2: float) -> float:
    """攒的数 → 到了「很」那一档的几成：没到「有点」是 0，到「有点」是 TEXTURE_SOME，接着走到「很」是 1，过了「很」就是 1。"""
    if value < h1:
        return 0.0
    if value >= h2:
        return 1.0
    return TEXTURE_SOME + (1.0 - TEXTURE_SOME) * (value - h1) / (h2 - h1)


# ---------- 一件吃的从有了起往后推 ----------

END_WHATS = ("吃完了", "用完了", "卖了", "换出去了", "丢了", "坏了扔了", "送人了", "记错了")


class Sim:
    """一件吃的的时间线：apply（每一步）+ run（推到某个时刻）；坏到几成（frac）、口感攒的数（acc）都在这里。"""

    def __init__(
        self, item: dict, life: float, weather_of, index: SpaceIndex | None = None,
        quality: bool = False, fire_lit_fn=None, cabin_delta_fn=None,
    ) -> None:
        self.item = item
        self.id = str(item.get("id"))
        self.name = str(item.get("name") or "")
        self.kind = str(item.get("kind") or "")
        self.base_life = float(life)
        self.life = float(life)
        self.fire_lit_fn = fire_lit_fn
        self.cabin_delta_fn = cabin_delta_fn
        first_stage = (item.get("stages") or [{}])[0] if item.get("stages") else {}
        first_denied = {
            x.strip()
            for x in str(((first_stage.get("src") or {}) if isinstance(first_stage, dict) else {}).get("preserve_denied") or "").split(",")
            if x.strip()
        }
        init_text = " ".join(str(item.get(k) or "") for k in ("name", "look", "origin"))
        if _has(self.name, ("一夜干", "半干咸鱼")) and self.kind in ("生鱼虾水产", "腊肉腊肠咸鱼") and "salt" not in first_denied:
            self.life = max(self.life, OVERNIGHT_DRY_LIFE)
        if _has(init_text, SUGAR_PRESERVE_WORDS) and "sugar" not in first_denied:
            self.life = max(self.life, SUGAR_PRESERVE_LIFE)
        if _has(init_text, ACID_PICKLE_WORDS) and "acid" not in first_denied:
            self.life = max(self.life, ACID_VEG_LIFE if self.kind in PRODUCE + ("干货调料粮食", "腌菜酱菜泡菜") else ACID_PICKLE_LIFE)
        if _has(init_text, OIL_SEAL_WORDS) and "oil" not in first_denied:
            self.life = max(self.life, OIL_SEAL_LIFE)
        self.weather_of = weather_of
        self.index = index
        self.quality = quality
        self.p = profile(self.name, self.kind) if quality else {}
        self.frac = 0.0
        self.bad_since = None
        self.cover, self.spot, self.state, self.place = DEFAULT_KEEP, DEFAULT_SPOT, DEFAULT_STATE, ""
        self.container_text = init_text
        self.sealed_active = self._text_mentions_sealed(init_text) and not self._text_mentions_unsealed(init_text)
        self.last_stage_text = ""
        self.heat_at = None
        self.reheats = 0
        self.warm_start = None
        self.salted = self.salt_done = False
        self.light_salt = False
        self.salt_prog = 0.0
        self.sugar_preserved = _has(init_text, SUGAR_PRESERVE_WORDS) and "sugar" not in first_denied
        self.acid_pickled = _has(init_text, ACID_PICKLE_WORDS) and "acid" not in first_denied
        self.oil_sealed = _has(init_text, OIL_SEAL_WORDS) and "oil" not in first_denied
        self.ash_buried = False
        self._pre_ash_life = self.life
        self.drying = self.dry_done = False
        self.stove_drying = False
        self.half_dry_done = False
        self.dry_prog = 0.0
        self.rain_wet = 0.0
        self.smoking = self.smoke_done = False
        self.smoke_prog = 0.0
        self.live_hours = 0.0
        self.frozen = self.was_frozen = False
        self.refreezes = 0
        self.thaw_hours = 0.0
        self.frozen_bad = 0.0
        self.chilled = 0.0
        self.last_temp = None
        self.acc: dict = {}
        self.odor_from: dict = {}
        self.events: list = []  # 加工做完这种：(时刻, 说法)

    def _activate_salt(self, light: bool = False) -> None:
        """鲜鱼肉抹盐/盐腌：只要尚未臭透（frac < 1.0），盐分即刻抑菌脱水，回拨临界腐败度并将保鲜期延至 2.5～3 天以上。"""
        was_salted = self.salted or self.salt_done
        self.salted = True
        if light and not was_salted:
            self.light_salt = True
        elif not light:
            self.light_salt = False
        if not was_salted and self.frac < 1.0:
            self.frac = min(self.frac, max(0.15, self.frac * 0.45))
            if self.kind in RAW_MEAT:
                self.life = max(self.life, LIGHT_SALT_LIFE)
            elif self.kind in PRODUCE + SOY:
                self.life = max(self.life, 96.0)

    @staticmethod
    def _text_mentions_sealed(text: str) -> bool:
        cleaned = re.sub(r"(?:没|未|不)(?:盖严|拧紧|密封|封严|封好|封紧|封口)", "", str(text or ""))
        return _has(cleaned, SEALED_CONTAINER_WORDS)

    @staticmethod
    def _text_mentions_unsealed(text: str) -> bool:
        cleaned = re.sub(r"(?:未|没|还没)(?:开封|拆封|打开|开盖)", "", str(text or ""))
        return _has(cleaned, ("开封", "拆封", "开了封", "开了盖", "开盖", "倒在盘", "倒进盘", "倒出", "摆在盘", "敞口", "敞着", "没盖严", "未盖严", "没拧紧", "未拧紧", "未密封", "没封严"))

    def _is_tight_sealed(self) -> bool:
        if self.cover == "敞着放":
            return False
        if self.sealed_active:
            return True
        if "罐头" in self.container_text and self.state != "切开了" and not self._text_mentions_unsealed(self.last_stage_text):
            return True
        return False

    def _is_sealed_container(self) -> bool:
        """密封罐、拧紧铁桶、玻璃瓶、未开封罐头或明确收着放：免除海边空气潮湿加速腐败惩罚。"""
        if self.cover == "收着放":
            return True
        return self._is_tight_sealed()

    def _is_live_kept(self) -> bool:
        return self.cover == "活养着" or (self.spot == "船舷海里活养" and self.kind == "生鱼虾水产" and self.state == DEFAULT_STATE)

    # ---- 每一步 ----

    def apply(self, stage: dict, moment: datetime.datetime, first: bool = False) -> None:
        what = str(stage.get("what") or "")
        cover, spot = split_keep(stage.get("keep"), stage.get("spot"), stage.get("place"))
        prev_spot = self.spot
        if cover:
            self.cover = cover
        elif what == "晒上了" and self.cover == DEFAULT_KEEP:
            # 晾晒省略放法时默认露天敞着晾，暴雨会淋湿且后续翻面不会误中止晾晒
            self.cover = "敞着放"
        elif what == "炉烘" and self.cover == DEFAULT_KEEP:
            self.cover = "挂着通风"
        self.spot = spot or self.spot
        self.state = norm_state(stage.get("state")) or self.state
        self.place = str(stage.get("place") or "") or self.place
        stage_text = " ".join(str(stage.get(k) or "") for k in ("keep", "spot", "place", "state", "note"))
        self.last_stage_text = stage_text
        if stage_text.strip():
            self.container_text = (self.container_text + " " + stage_text).strip()
        w_meta = stage.get("weather") if isinstance(stage.get("weather"), dict) else {}
        if self.cover == "敞着放" or w_meta.get("sealed") is False:
            self.sealed_active = False
        elif w_meta.get("sealed") is True or self._text_mentions_sealed(stage_text):
            if not self._text_mentions_unsealed(stage_text) or any(w in stage_text for w in ("拧紧", "盖严", "重新密封", "封严", "封好")):
                self.sealed_active = True
            else:
                self.sealed_active = False
        elif self._text_mentions_unsealed(stage_text) or what in ("切开了", "打开了"):
            self.sealed_active = False
        denied = {
            x.strip()
            for x in str(((stage.get("src") or {}) if isinstance(stage.get("src"), dict) else {}).get("preserve_denied") or "").split(",")
            if x.strip()
        }
        full_step_ctx = stage_text + (" " + self.name if first else "")
        if self.spot == "船舷海里活养" and not cover and self.kind == "生鱼虾水产" and self.state == DEFAULT_STATE:
            self.cover = "活养着"
        # 1) 糖渍 / 果酱（结构化 what == "糖渍" 优先，兼容老文本，且须未因缺糖被拒）
        if (what == "糖渍" or _has(full_step_ctx, SUGAR_PRESERVE_WORDS)) and "sugar" not in denied:
            if not self.sugar_preserved and self.frac < 0.9:
                self.frac = min(self.frac, max(0.10, self.frac * 0.35))
            self.sugar_preserved = True
            self.life = max(self.life, SUGAR_PRESERVE_LIFE)
        # 2) 醋泡 / 酱渍（结构化 what == "醋泡"/"酱渍" 优先，兼容老文本，且须未因缺醋/缺酱油被拒）
        if (what in ("醋泡", "酱渍") or _has(full_step_ctx, ACID_PICKLE_WORDS)) and "acid" not in denied:
            if not self.acid_pickled and self.frac < 0.9:
                self.frac = min(self.frac, max(0.12, self.frac * 0.40))
            self.acid_pickled = True
            target_life = ACID_VEG_LIFE if self.kind in PRODUCE + ("干货调料粮食", "腌菜酱菜泡菜") else ACID_PICKLE_LIFE
            self.life = max(self.life, target_life)
        # 3) 熟油油封（结构化 what == "油封" 优先，已从词表移除葱油/辣油防误伤，且须家中真有食用油）
        if (what == "油封" or _has(full_step_ctx, OIL_SEAL_WORDS)) and "oil" not in denied:
            if not self.oil_sealed and self.frac < 0.85:
                self.frac = min(self.frac, max(0.10, self.frac * 0.35))
            self.oil_sealed = True
            self.life = max(self.life, OIL_SEAL_LIFE)
        # 4) 柴炉冷却草木灰 / 干沙埋藏（结构化 what == "灰沙埋" 优先，兼容老文本，须未因无灰/无沙被拒）
        if (what == "灰沙埋" or _has(self.place + " " + stage_text, ASH_SAND_WORDS)) and "ash" not in denied:
            if not self.ash_buried:
                self._pre_ash_life = self.life
            self.ash_buried = True
            if self.kind in ("禽蛋类", "耐储根茎瓜菜", "葱姜蒜调味根茎"):
                self.life = max(self.life, ASH_SAND_LIFE)
        elif what == "挪地方" and stage.get("place") and not _has(str(stage.get("place") or ""), ASH_SAND_WORDS):
            if self.ash_buried:
                self.ash_buried = False
                # 离开草木灰/干沙时按当前仍在生效的其他保鲜工艺重算寿命，绝不擦除埋藏期间叠加的盐腌/油封/糖渍/晒干等效果
                recalc = max(self.base_life, self._pre_ash_life)
                if self.sugar_preserved:
                    recalc = max(recalc, SUGAR_PRESERVE_LIFE)
                if self.acid_pickled:
                    recalc = max(recalc, ACID_VEG_LIFE if self.kind in PRODUCE + ("干货调料粮食", "腌菜酱菜泡菜") else ACID_PICKLE_LIFE)
                if self.oil_sealed:
                    recalc = max(recalc, OIL_SEAL_LIFE)
                if self.salted:
                    if self.kind in RAW_MEAT:
                        recalc = max(recalc, LIGHT_SALT_LIFE)
                    elif self.kind in PRODUCE + SOY:
                        recalc = max(recalc, 96.0)
                if self.salt_done:
                    recalc = max(recalc, salt_life(self.kind, self.base_life))
                salted_flag = self.salted or self.salt_done
                if self.half_dry_done:
                    recalc = max(recalc, OVERNIGHT_DRY_LIFE)
                if self.dry_done:
                    recalc = max(recalc, dry_life(self.kind, self.base_life, salted_flag))
                if self.smoke_done:
                    recalc = max(recalc, smoke_life(self.kind, self.base_life, salted_flag))
                self.life = recalc
        heated = (first and what == "做好了") or what == "热了一下"
        if heated:
            if what == "热了一下":
                self.reheats += 1
                if self.state == "没熟透":
                    self.state = DEFAULT_STATE  # 回锅煎透、煮透了
                # 仅熟食类回锅烧滚才适度抑菌：尚未明显变质（frac < 0.55）最多回拨到 0.25；临界酸败菜（0.55~0.85）绝不跌破 0.55 起死回生
                is_cooked_dish = self.kind in COOKED + ("馒头面包主食", "鲜肉软点心")
                if is_cooked_dish and self.reheats <= 2:
                    if self.frac < 0.55:
                        self.frac = min(self.frac, max(0.25, self.frac - 0.20))
                    elif self.frac < 0.85:
                        self.frac = min(self.frac, max(0.55, self.frac * 0.92))
                # 热一热：凉了的热回来、发硬的饭软回来、回软的炸物复脆、稠了的粥加水
                for key in ("cool", "stale"):
                    self.acc[key] = 0.0
                for key in ("soggy", "mush"):
                    if self.p.get(key, {}).get("reset"):
                        self.acc[key] = 0.0
            self.heat_at = moment
        if self.spot == "灶上温着" and (prev_spot != "灶上温着" or heated or first):
            self.warm_start = moment
        salt_hint = what != "做好了" and _has(full_step_ctx, SALT_WORDS)
        if "salt" not in denied:
            if what == "轻腌":
                self._activate_salt(light=True)
            elif what == "重盐腌":
                self._activate_salt(light=False)
            elif what == "腌上了" and not (_has(full_step_ctx, SUGAR_PRESERVE_WORDS) or _has(full_step_ctx, ACID_PICKLE_WORDS)):
                self._activate_salt(light=_has(stage_text, LIGHT_SALT_WORDS) and "重盐" not in stage_text)
            elif salt_hint and what not in ("糖渍", "醋泡", "酱渍", "油封", "灰沙埋"):
                self._activate_salt(light=True)
        # 5) 晴天晾晒 或 柴炉边烘干（先判是否已收进封闭容器/非烘干位，避免 note 里沾「炉边/烘干」继续无限烘干）
        _CLOSED_BOX_WORDS = ("木盒", "铁盒", "铁罐", "玻璃瓶", "陶罐", "密封罐", "收纳盒", "袋里", "罐里", "盒里", "柜里", "柜格", "抽屉", "坛子")
        _STOP_DRY_VERBS = ("取下", "收进", "收好", "装进", "装入", "放进", "收起来", "移入", "盖好")
        place_in_box = _has(self.place, _CLOSED_BOX_WORDS) and not _has(self.place, STOVE_DRY_WORDS + ("太阳", "甲板", "晾", "晒"))
        note_put_away = _has(stage_text, _STOP_DRY_VERBS) and (_has(self.place + " " + stage_text, _CLOSED_BOX_WORDS) or self.cover in ("收着放", "罩着放"))
        in_closed_storage = (
            what not in ("炉烘", "晒上了")
            and (
                self.spot in ("舱底阴凉处", "冰箱", "冻着", "地窖", "井里", "海水/冷水镇着", "船舷海里活养", "阴凉处")
                or self.cover in ("收着放", "泡在水里", "活养着")
                or place_in_box
                or note_put_away
                or (what == "挪地方" and not _has(self.place + " " + stage_text, STOVE_DRY_WORDS + ("太阳", "甲板", "晾", "晒")))
            )
        )
        if in_closed_storage:
            if not first and (self.drying or self.stove_drying):
                self.drying = False
                self.stove_drying = False
            if (place_in_box or note_put_away) and self.cover == "挂着通风":
                self.cover = "收着放"
        else:
            stove_drying_hint = what == "炉烘" or (
                what != "做好了" and _has(stage_text, ("烘鱼", "烘干", "炉边烘", "柴炉边烘", "烟管旁烘", "挂在炉边"))
            )
            sun_drying_hint = what == "晒上了" or (
                what != "做好了" and _has(stage_text, ("晒上", "晾晒", "晒鱼", "一夜干")) and self.spot in ("太阳底下", "屋外")
            )
            if stove_drying_hint or sun_drying_hint:
                self.drying = True
                self.stove_drying = (what == "炉烘") or (
                    _has(self.place + " " + stage_text, STOVE_DRY_WORDS) and self.spot not in ("太阳底下", "屋外")
                )
        if what == "熏上了":
            self.smoking = True
        elif not first:
            self.smoking = False  # 熏到下一步（取下来了）为止
        if self.cover == "泡在水里" and self.p.get("dry", {}).get("soak_ok"):
            pass  # 蔫了的泡进水里慢慢缓回来（在 run 里算）

    # ---- 推到某个时刻 ----

    def temp_at(self, moment: datetime.datetime, weather) -> float:
        warm = (moment - self.warm_start).total_seconds() / 3600.0 if self.warm_start is not None else None
        t = spot_temp(self.spot, moment, weather, warm)
        if self.spot == "屋里":
            if self.cabin_delta_fn is not None:
                return min(22.5, t + max(0.0, float(self.cabin_delta_fn(moment))))
            if self.fire_lit_fn is not None and self.fire_lit_fn(moment):
                return max(t, 15.0)
        elif self.spot == "阴凉处" and self.cabin_delta_fn is not None:
            return min(15.0, t + 0.4 * max(0.0, float(self.cabin_delta_fn(moment))))
        return t

    def spoil_rate(self, temp: float) -> float:
        if self._is_live_kept():
            if self.live_hours < live_limit_of(self.kind, self.spot, self.place):
                return 0.0
        rate = heat_rate(temp) * cover_rate(self.cover, self.kind) * STATES.get(self.state, 1.0)
        if self.cover == "泡在水里" and self.kind in SOAK_SWELL:
            rate *= self.base_life / SWELL_LIFE  # 泡发了：跟鲜货一样快
        if self.salted and not self.salt_done:
            if self.kind in RAW_MEAT:
                rate *= LIGHT_SALT_SLOW_MEAT if self.light_salt else SALT_SLOW_MEAT
            elif self.kind in PRODUCE + SOY:
                rate *= SALT_SLOW_PRODUCE
            else:
                rate *= SALT_SLOW
        if self.drying and not self.dry_done:
            rate *= 1.0 - DRY_SLOW * min(self.dry_prog / dry_need(self.kind, self.salted or self.salt_done), 1.0)
        if self.smoking and not self.smoke_done:
            rate *= SMOKE_SLOW
        if self.oil_sealed:
            rate *= 0.45
        if self.sugar_preserved:
            rate *= 0.50
        if self.acid_pickled:
            rate *= 0.55
        if self.ash_buried and self.kind in ("禽蛋类", "耐储根茎瓜菜", "葱姜蒜调味根茎"):
            rate *= 0.40
        if self.rain_wet > 0 and not self.dry_done:
            rate *= 1.3
        return rate

    def _exposure(self) -> str:
        key = (self.place, self.spot, self.cover)
        cached = getattr(self, "_exp_cache", None)
        if cached is not None and cached[0] == key:
            return cached[1]
        val = _get_exposure_of()(self.place, self.spot, self.cover, food=True)
        self._exp_cache = (key, val)
        return val

    def rain_ruins(self, weather) -> bool:
        """露天没盖着，这个钟头下着小雨以上（1 毫米/小时以上）。"""
        if not isinstance(weather, str) or self.cover in ("收着放", "泡在水里", "活养着"):
            return False
        if self._exposure() != "open":
            return False
        kind = _weather_kind(weather)
        return "小雨" in kind or "中雨" in kind or "大雨" in kind or "暴雨" in kind

    def weather_factor(self, moment: datetime.datetime, weather) -> float:
        """天气让它坏得更快：露天没盖着淋了雨（熟菜淋了雨就不能吃了）；海边敞放的干货炒货点心返潮（密封或收着放免除）。"""
        factor = 1.0
        if isinstance(weather, str):
            if self.cover not in ("收着放", "泡在水里", "活养着") and _wet_weather_str(weather):
                where = self._exposure()
                if where == "open":
                    factor *= 6.0 if self.kind in COOKED else 2.0
                elif where == "semi":
                    factor *= 3.0 if self.kind in COOKED else 1.0
            if (self.kind in HUMID_KINDS and self.spot not in ("冰箱", "冻着")
                    and split_home(weather)[0] in HUMID_HOMES and not self._is_sealed_container()):
                factor *= HUMID_SUMMER if moment.month in (6, 7, 8, 9) else HUMID_FACTOR
        return factor

    def run(self, until: datetime.datetime, quality_until: datetime.datetime | None = None, stop_bad: bool = False) -> None:
        """从上一次推到的地方推到 until；quality_until 以前的片才攒口感（往后推只为算还能放到几点）。"""
        cur = getattr(self, "_cur", None)
        if cur is None or cur >= until:
            return
        step = datetime.timedelta(minutes=SLICE_MINUTES)
        half = step / 2
        slice_dt = SLICE_MINUTES / 60.0
        weather_of = self.weather_of
        temp_at = self.temp_at
        spoil_rate = self.spoil_rate
        weather_factor = self.weather_factor
        is_cooked = self.kind in COOKED
        live_kept = self._is_live_kept()
        do_quality = bool(self.quality)
        while cur < until:
            nxt = cur + step
            if nxt <= until:
                mid = cur + half
                dt = slice_dt
            else:
                nxt = until
                mid = cur + (nxt - cur) / 2
                dt = (nxt - cur).total_seconds() / 3600.0
            weather = weather_of(mid)
            temp = temp_at(mid, weather)
            if (self.salted and not self.salt_done and not self.light_salt) or (self.drying and not self.dry_done) or (self.smoking and not self.smoke_done):
                self._process(mid, dt, temp, weather)
            self.frac += spoil_rate(temp) * weather_factor(mid, weather) * dt / self.life
            if is_cooked and self.rain_ruins(weather):
                self.frac = max(self.frac, 1.0)  # 熟菜露天没盖着淋了一阵雨：泡了雨水，不能吃了
            if self.bad_since is None and self.frac >= 1.0:
                self.bad_since = nxt
            if live_kept:
                self.live_hours += dt
            self._freeze(temp, dt)
            self.last_temp = temp
            if do_quality and (quality_until is None or mid <= quality_until):
                self._taste(mid, dt, temp, weather)
            cur = nxt
            if stop_bad and self.frac >= 1.0:
                break
        self._cur = cur

    def start(self, moment: datetime.datetime) -> None:
        self._cur = moment

    def _process(self, moment, dt, temp, weather) -> None:
        if self.salted and not self.salt_done and not self.light_salt:
            if temp > -2:
                self.salt_prog += dt * q10(temp, 1.5, -2, 35)
            if self.salt_prog >= salt_need(self.kind):
                self.salt_done = True
                self.life = max(self.life, salt_life(self.kind, self.base_life))
                self.events.append((moment, "腌好了"))
        fire_lit = True if self.fire_lit_fn is None else bool(self.fire_lit_fn(moment))
        if self.drying and not self.dry_done:
            rate = dry_rate(
                self.spot, self.cover, moment, weather, place=self.place, extra_text=self.last_stage_text,
                fire_lit=fire_lit, stove_drying=self.stove_drying,
            )
            self.dry_prog = max(0.0, self.dry_prog + rate * dt)
            if rate < 0:
                self.rain_wet += dt
            elif rate > 0.3:
                self.rain_wet = max(0.0, self.rain_wet - dt)
            salted_flag = self.salted or self.salt_done
            if (self.kind == "生鱼虾水产" and salted_flag and not self.half_dry_done
                    and self.dry_prog >= OVERNIGHT_DRY_NEED):
                self.half_dry_done = True
                self.life = max(self.life, OVERNIGHT_DRY_LIFE)
                if self.frac < 1.0:
                    self.frac = min(self.frac, max(0.10, self.frac * 0.5))
                self.events.append((moment, "晒成一夜干了"))
            if self.dry_prog >= dry_need(self.kind, salted_flag):
                self.dry_done = True
                self.life = max(self.life, dry_life(self.kind, self.base_life, salted_flag))
                self.events.append((moment, "晒干了"))
        if self.smoking and not self.smoke_done and fire_lit:
            self.smoke_prog += dt
            if self.smoke_prog >= smoke_need(self.kind):
                self.smoke_done = True
                self.life = max(self.life, smoke_life(self.kind, self.base_life, self.salted or self.salt_done))
                self.events.append((moment, "熏好了"))

    def _freeze(self, temp, dt) -> None:
        frozen = temp <= -2
        if frozen and not self.frozen:
            if self.was_frozen and self.thaw_hours >= 1.0:
                self.refreezes += 1
            self.frozen = self.was_frozen = True
        elif not frozen and self.frozen:
            self.frozen = False
            self.thaw_hours = 0.0
        if self.was_frozen and not self.frozen:
            self.thaw_hours += dt
        if frozen and "frozen_bad" in self.p:
            self.frozen_bad += dt

    def _add(self, key: str, value: float, floor: float = 0.0) -> None:
        self.acc[key] = max(floor, self.acc.get(key, 0.0) + value)

    def _taste_context(self, moment, weather, p: dict, temp):
        """本步需要的环境：冻没冻、潮不潮、旁边有什么、催熟气多强。"""
        cover, spot = self.cover, self.spot
        frozen = temp <= -2
        wet = wet_weather(weather) or "雾" in weather_kind(weather)
        near = []
        if self.index is not None and any(k in p for k in ("absorb", "drip", "soggy", "ripen", "yellow", "bitter")):
            near = self.index.at(space_key(spot, self.place), moment, self.id)
        eth = 0.0
        for n_cover, info in near:
            if info["ethylene"]:
                eth += info["ethylene"] * (0.4 if "收着放" in (n_cover, cover) else 1.0) * (0.5 if spot == "冰箱" else 1.0)
        eth = min(eth, 2.0)
        return frozen, wet, near, eth

    def _taste(self, moment, dt, temp, weather) -> None:
        p, cover, spot, state = self.p, self.cover, self.spot, self.state
        frozen, wet, near, eth = self._taste_context(moment, weather, p, temp)
        if "dry" in p and not frozen and not self.oil_sealed and not self.ash_buried:
            if cover == "泡在水里":
                rate = 0.0
                if p["dry"]["soak_ok"]:
                    have = self.acc.get("dry", 0.0)
                    floor = p["dry"]["h"][0] if have > 2 * p["dry"]["h"][1] else 0.0
                    self.acc["dry"] = max(floor, have * 0.5 ** (dt / 0.5))
            else:
                rate = q10(temp, 1.5) * COVER_DRY.get(cover, 1.0) * SPOT_DRY.get(spot, 1.0)
                rate *= 0.75 if wet else (1.2 if sunny(weather) else 1.0)
                rate *= 1.6 if state == "切开了" else 1.0
            self._add("dry", rate * dt)
        if "cut_dry" in p and state == "切开了" and not frozen and cover != "泡在水里":
            self._add("cut_dry", q10(temp, 1.5) * COVER_DRY.get(cover, 1.0) * SPOT_DRY.get(spot, 1.0) * dt)
        if "soggy" in p:
            if cover == "泡在水里":
                rate = 20.0
            else:
                tight = self._is_tight_sealed()
                c_soggy = 0.03 if tight else COVER_SOGGY.get(cover, 1.0)
                rate = c_soggy * SPOT_SOGGY.get(spot, 1.0)
                rate *= 1.6 if wet and not tight else (0.85 if sunny(weather) else 1.0)
                moist = any(n_cover != "收着放" and (n_cover == "泡在水里" or _hot(info, moment)) for n_cover, info in near)
                if moist and cover != "收着放" and not tight:
                    rate *= 1.6
                since = self._since_heat(moment)
                if cover == "收着放" and p["soggy"].get("fried") and since is not None and since < 0.5:
                    rate = 2.5  # 热着就扣上盖子：水汽闷回去
            self._add("soggy", rate * dt)
        if "weep" in p and not frozen and (not p["weep"].get("cut") or state == "切开了"):
            rate = q10(temp, 1.4, -2, 40) * (0.3 if p["weep"].get("tofu") and cover == "泡在水里" else 1.0)
            self._add("weep", rate * (0.9 if cover == "收着放" else 1.0) * dt)
        if "mush" in p and not frozen:
            self._add("mush", (0.6 if spot == "冰箱" else 1.0) * dt)
        if "cool" in p and self.heat_at is not None:
            if spot == "灶上温着" and self.warm_start is not None:
                warm = (moment - self.warm_start).total_seconds() / 3600.0
                rate = 0.0 if warm < WARM_HOT_HOURS else (0.5 if warm < WARM_END_HOURS else 1.67)
            else:
                rate = 1.67 * (0.67 if cover == "收着放" else 1.0)
                rate *= {
                    "冰箱": 4.0, "冻着": 6.0, "井里": 3.0, "海水/冷水镇着": 2.8,
                    "地窖": 1.5, "舱底阴凉处": 1.4, "阴凉处": 1.2,
                }.get(spot, 1.0)
                if temp < 10 and spot in ("屋里", "屋外", "太阳底下"):
                    rate *= 1.4
            self._add("cool", rate * dt)
        if "chill" in p:
            if temp <= CHILL_AT:
                self.chilled += dt
                self._add("chill", -2.0 * dt)
            elif temp > WARM_AT and self.chilled >= 1.0:
                self._add("chill", q10(temp, 1.5) * dt)
                if self.acc.get("chill", 0.0) >= p["chill"]["h"][1]:
                    self.chilled = 0.0
        if "melt" in p:
            if temp > -2:
                self._add("melt", max(0.3, q10(temp, 1.6)) * dt)
            elif self.acc.get("melt", 0.0) >= p["melt"]["h"][1]:
                self.acc["refrozen_treat"] = 1.0
                self.acc["melt"] = 0.0
            else:
                self._add("melt", -dt)
        if "burn" in p and temp <= -10:
            self._add("burn", (0.3 if cover == "收着放" else 1.0) * dt)
        if "chill_inj" in p and not frozen and temp < p["chill_inj"]["below"]:
            self._add("chill_inj", (0.6 if temp <= p["chill_inj"]["below"] - 2.0 else 0.25) * dt)
        if "stale" in p:
            self._add("stale", _stale_rate(temp) * (0.8 if cover == "收着放" else (1.1 if cover == "敞着放" else 1.0)) * dt)
        if "rancid" in p:
            rate = q10(temp, 2.0) if temp > -2 else 0.05
            rate *= {"收着放": 0.6, "罩着放": 0.9, "敞着放": 1.2}.get(cover, 1.0)
            if spot == "太阳底下" and daytime(moment) and sunny(weather):
                rate *= 2.0
            self._add("rancid", rate * dt)
        if "aroma" in p:
            rate = q10(temp, 1.5, -5, 40) if temp > -2 else 0.1
            rate *= {"收着放": 0.6 if p["aroma"]["cut"] else 0.3, "罩着放": 0.9, "敞着放": 1.5, "挂着通风": 1.3}.get(cover, 1.0)
            if spot == "太阳底下":
                rate *= 2.0
            self._add("aroma", rate * dt)
        if "egg" in p and not frozen:
            self._add("egg", q10(temp, 2.0, -2, 40) * dt)
        if "ripen" in p and not frozen:
            rate = q10(temp, 2.2, -2, 40) * (0.15 if temp < 5 else 1.0) * (1.0 + eth * 0.9)
            self._add("ripen", rate * (1.25 if cover == "收着放" else 1.0) * dt)
        if "veg_age" in p and not frozen:
            self._add("veg_age", q10(temp, 2.0, -2, 40) * dt)
        if "sweeten" in p and 8 <= temp <= 30:
            self._add("sweeten", dt)
        if "yellow" in p and not frozen:
            rate = q10(temp, 2.5, -2, 40) * (1.5 if spot == "太阳底下" else 1.0) * (1.0 + eth)
            self._add("yellow", rate * (0.8 if cover == "泡在水里" else 1.0) * dt)
        if "sprout" in p and not frozen:
            self._add("sprout", _sprout_rate(temp) * (1.3 if spot == "太阳底下" else 1.0) * dt)
        if "green" in p:
            if spot == "太阳底下":
                light = 1.0 if daytime(moment) and sunny(weather) else 0.1
            elif spot == "屋外":
                light = 0.5 if daytime(moment) else 0.0
            elif spot in ("屋里", "阴凉处", "灶上温着"):
                light = {"敞着放": 0.15, "罩着放": 0.1, "挂着通风": 0.15}.get(cover, 0.0) * (1.0 if daytime(moment) else 0.0)
            else:
                light = 0.0
            self._add("green", light * dt)
        if "bitter" in p and not frozen:
            if p["bitter"]["carrot"]:
                rate = eth * q10(temp, 1.5, -2, 40)
            else:
                rate = q10(temp, 2.0, -2, 40) * (1.0 + eth)
            self._add("bitter", rate * dt)
        if "brown" in p and state == "切开了" and not frozen:
            rate = 0.0 if cover == "泡在水里" else (0.5 if cover == "收着放" else 1.0)
            self._add("brown", rate * (0.6 if spot == "冰箱" else 1.0) * q10(temp, 1.3, -2, 40) * dt)
        if "bruise" in p and state == "碰伤了" and not frozen:
            self._add("bruise", q10(temp, 1.6, -2, 40) * dt)
        if "absorb" in p and not frozen and cover != "活养着":
            close = space_closeness(space_key(spot, self.place))
            mine = ODOR_COVER.get(cover, 1.0) * (3.0 if state == "切开了" and self.kind in FRUIT else 1.0)
            for n_cover, info in near:
                if info["odor"] <= 0 or n_cover == "活养着":
                    continue
                part = info["odor"] * ODOR_COVER.get(n_cover, 1.0) * mine * close * p["absorb"]["sens"] * dt
                if part > 0:
                    self._add("absorb", part)
                    self.odor_from[info["label"]] = self.odor_from.get(info["label"], 0.0) + part
        if "drip" in p and cover != "收着放" and not frozen:
            if any(info["raw"] and n_cover != "收着放" for n_cover, info in near):
                self._add("drip", dt)
        if "marinate" in p and temp > 0:
            self._add("marinate", dt)
        if "aged" in p:
            self._add("aged", dt)

    def _since_heat(self, moment) -> float | None:
        return (moment - self.heat_at).total_seconds() / 3600.0 if self.heat_at is not None else None

    # ---- 说出来 ----

    def report(self, now: datetime.datetime) -> list:
        """此刻的口感：[{key, level, text, fix, danger}]。level：2 很、1 有点、0 只是变了、-1 变好了。"""
        out = []
        p, acc = self.p, self.acc

        def leveled(key, h, texts, fix="", danger=False):
            value = acc.get(key, 0.0)
            if value >= h[1]:
                out.append({"key": key, "level": 2, "text": texts[1], "fix": fix, "danger": danger})
            elif value >= h[0]:
                out.append({"key": key, "level": 1, "text": texts[0], "fix": fix, "danger": False})

        for key in ("dry", "cut_dry", "soggy", "weep", "mush", "chill_inj", "rancid", "aroma", "egg", "veg_age",
                    "yellow", "bitter", "brown", "bruise"):
            if key in p:
                leveled(key, p[key]["h"], p[key]["text"], p[key].get("fix", ""))
        if "cool" in p and self.heat_at is not None:
            since = self._since_heat(now)
            if since is not None and since < 0.25 and acc.get("cool", 0.0) < 0.4:
                text = "刚热好，正热乎" if self.reheats else "刚出锅，正热乎"
                out.append({"key": "cool", "level": -1, "text": text, "fix": "", "danger": False})
            else:
                leveled("cool", p["cool"]["h"], p["cool"]["text"], p["cool"]["fix"])
        if "chill" in p:
            cold_now = self.spot in ("冰箱", "井里", "冻着", "海水/冷水镇着", "舱底阴凉处") or (
                self.last_temp is not None and self.last_temp <= 10
            )
            if self.chilled >= 1.0 and acc.get("chill", 0.0) < p["chill"]["h"][0] and cold_now:
                if self.spot == "井里":
                    text = "在井里镇得冰凉"
                elif self.spot == "海水/冷水镇着":
                    text = "用冷水镇得正凉"
                else:
                    text = "镇得正凉"
                out.append({"key": "chill", "level": -1, "text": text, "fix": "", "danger": False})
            else:
                leveled("chill", p["chill"]["h"], p["chill"]["text"], p["chill"]["fix"])
        if "melt" in p:
            if acc.get("refrozen_treat"):
                out.append({"key": "melt", "level": 2, "text": "化过又冻上，成了冰疙瘩", "fix": "", "danger": False})
            else:
                leveled("melt", p["melt"]["h"], p["melt"]["text"], p["melt"]["fix"])
        if "reheat" in p and self.reheats >= 2:
            level = 2 if self.reheats >= 3 else 1
            out.append({"key": "reheat", "level": level, "text": p["reheat"]["text"][level - 1], "fix": "", "danger": False})
        if "burn" in p:
            leveled("burn", p["burn"]["h"], p["burn"]["text"])
        if "refreeze" in p and self.refreezes:
            level = 2 if self.refreezes >= 2 else 1
            out.append({"key": "refreeze", "level": level, "text": p["refreeze"]["text"][level - 1], "fix": "", "danger": False})
        if "frozen_bad" in p and self.frozen_bad >= 1.0:
            neutral = p["frozen_bad"].get("neutral")
            text = p["frozen_bad"]["text"]
            if not self.frozen and not neutral and text == "冻上了，化开就软烂出水":
                text = "冻过化开了，软塌塌出水"
            out.append({"key": "frozen_bad", "level": 0 if neutral else 2, "text": text, "fix": "", "danger": False})
        elif "thawed" in p and self.was_frozen and not self.frozen and self.thaw_hours >= 0.5:
            out.append({"key": "thawed", "level": 1, "text": p["thawed"]["text"], "fix": "", "danger": False})
        if "stale" in p:
            leveled("stale", p["stale"]["h"], p["stale"]["text"], p["stale"]["fix"])
        if "ripen" in p:
            value, (t1, t2, t3) = acc.get("ripen", 0.0), p["ripen"]["h"]
            if value >= t3:
                out.append({"key": "ripen", "level": 2, "text": p["ripen"]["text"][1], "fix": p["ripen"]["fix"] + "还行", "danger": False})
            elif value >= t2:
                out.append({"key": "ripen", "level": 1, "text": p["ripen"]["text"][0], "fix": p["ripen"]["fix"], "danger": False})
            elif value >= t1 and p["ripen"]["ripe"]:
                out.append({"key": "ripen", "level": -1, "text": p["ripen"]["ripe"], "fix": "", "danger": False})
        if "sweeten" in p and acc.get("sweeten", 0.0) >= p["sweeten"]["h"]:
            out.append({"key": "sweeten", "level": -1, "text": p["sweeten"]["text"], "fix": "", "danger": False})
        if "sprout" in p:
            leveled("sprout", p["sprout"]["h"], p["sprout"]["text"], danger=p["sprout"]["danger"])
        if "green" in p:
            leveled("green", p["green"]["h"], p["green"]["text"], danger=True)
        if "absorb" in p and acc.get("absorb", 0.0) >= p["absorb"]["h"][0]:
            source = max(self.odor_from.items(), key=lambda x: x[1])[0] if self.odor_from else "别的东西"
            if acc["absorb"] >= p["absorb"]["h"][1]:
                out.append({"key": "absorb", "level": 2, "text": "串了一股%s味" % source,
                            "fix": "拿来做红烧、麻辣这种重口的菜还能吃", "danger": False})
            else:
                out.append({"key": "absorb", "level": 1, "text": "有点串了%s的味" % source, "fix": "", "danger": False})
        if "drip" in p and acc.get("drip", 0.0) >= p["drip"]["h"][0]:
            out.append({"key": "drip", "level": 1, "text": "跟没包好的生肉放一块，小心沾了生肉汁",
                        "fix": "吃前热透", "danger": True})
        if "marinate" in p:
            value = acc.get("marinate", 0.0)
            until = p["marinate"].get("until")
            if value >= p["marinate"]["h"] and (until is None or value < until):
                out.append({"key": "marinate", "level": -1, "text": p["marinate"]["text"], "fix": "", "danger": False})
        if "aged" in p and acc.get("aged", 0.0) >= p["aged"]["h"]:
            out.append({"key": "aged", "level": -1, "text": p["aged"]["text"], "fix": "", "danger": False})
        if self._is_live_kept():
            sea_live = self.kind == "生鱼虾水产" and is_sea_live(self.spot, self.place)
            limit = SEA_LIVE_LIMIT if sea_live else LIVE_LIMIT.get(self.kind, LIVE_DEFAULT)
            thin = SEA_LIVE_THIN_HOURS if sea_live else LIVE_THIN_HOURS
            if self.live_hours >= limit:
                out.append({"key": "live", "level": 2, "text": "养太久，养死了", "fix": "", "danger": False})
            elif self.live_hours >= thin:
                msg = "在海里活养了好些天，稍微瘦了点" if sea_live else "养了两天多，有点瘦了"
                out.append({"key": "live", "level": 1, "text": msg, "fix": "", "danger": False})
        if self.state == "没熟透":
            out.append({"key": "raw", "level": 2, "text": "中间没熟透，吃了要闹肚子", "fix": "回锅煎透、煮透再吃", "danger": True})
        out.extend(self.process_report())
        order = {2: 0, 1: 1, 0: 2, -1: 3}
        out.sort(key=lambda x: (0 if x["danger"] else 1, order.get(x["level"], 9)))
        return out

    def process_report(self) -> list:
        """腌、晒、熏到哪了。"""
        out = []
        if self.salted:
            if self.salt_done:
                out.append({"key": "salt", "level": 0, "text": "腌好了", "fix": "", "danger": False})
            elif self.light_salt:
                out.append({"key": "salt", "level": -1, "text": "抹盐轻腌着，紧实入味", "fix": "", "danger": False})
            else:
                share = min(self.salt_prog / salt_need(self.kind), 0.99)
                out.append({"key": "salt", "level": 0, "text": "腌着呢，还没腌透（%d 成）" % max(1, int(share * 10)), "fix": "", "danger": False})
        if self.drying:
            if self.dry_done:
                out.append({"key": "dry_proc", "level": 0, "text": "晒干了", "fix": "", "danger": False})
            elif self.half_dry_done:
                out.append({"key": "dry_proc", "level": -1, "text": "晒成一夜干（半干咸鱼）", "fix": "", "danger": False})
                if self.rain_wet > 0:
                    out.append({"key": "rain", "level": 1, "text": "淋过雨，返潮了", "fix": "收进屋里，天晴了再晒", "danger": False})
            else:
                share = min(self.dry_prog / dry_need(self.kind, self.salted or self.salt_done), 0.99)
                out.append({"key": "dry_proc", "level": 0, "text": "晒到%d成干" % int(share * 10) if share >= 0.1 else "刚晒上",
                            "fix": "", "danger": False})
                if self.rain_wet > 0:
                    out.append({"key": "rain", "level": 1, "text": "淋过雨，返潮了", "fix": "收进屋里，天晴了再晒", "danger": False})
        if self.smoke_done:
            out.append({"key": "smoke", "level": -1, "text": "熏好了，带着烟熏香", "fix": "", "danger": False})
        elif self.smoking:
            share = min(self.smoke_prog / smoke_need(self.kind), 0.99)
            out.append({"key": "smoke", "level": 0, "text": "熏着呢（%d 成）" % max(1, int(share * 10)), "fix": "", "danger": False})
        return out

    TEXTURE_ACC = ("dry", "cut_dry", "soggy", "weep", "mush", "chill_inj", "rancid", "aroma", "egg", "veg_age", "yellow",
                   "bitter", "brown", "bruise", "cool", "chill", "melt", "burn", "stale", "sprout", "green", "absorb")
    TEXTURE_LEVELED = ("reheat", "refreeze", "frozen_bad", "thawed", "live", "rain", "drip", "raw")

    def texture(self, rows: list) -> float:
        """口感还剩几成（0～1）：rows 是 report 的结果。这会儿变好了的那样（正热乎、镇得正凉、一夜干）不扣，熟到正好不扣。"""
        p, acc = self.p, self.acc
        shown = {r["key"]: r["level"] for r in rows}
        left = 1.0

        def take(key, degree):
            nonlocal left
            hurt = p.get(key, {}).get("hurt", TEXTURE_HURT.get(key, 0.5))
            left *= 1.0 - min(1.0, hurt * degree)

        for key in self.TEXTURE_ACC:
            if key not in p or shown.get(key, 0) < 0:
                continue
            if key == "melt" and acc.get("refrozen_treat"):
                take(key, 1.0)
                continue
            h1, h2 = p[key]["h"]
            take(key, _degree(acc.get(key, 0.0), h1, h2))
        if "ripen" in p:
            _t1, t2, t3 = p["ripen"]["h"]
            take("ripen", _degree(acc.get("ripen", 0.0), t2, t3))
        for key in self.TEXTURE_LEVELED:
            level = shown.get(key, 0)
            if level > 0:
                take(key, 1.0 if level >= 2 or key == "drip" else 0.5)
        return max(0.0, min(1.0, left))


def _stale_rate(temp: float) -> float:
    """淀粉回生：冷藏（0～8 度）最快，屋里中等，热着、冻着都不回生。"""
    if temp >= 55 or temp <= -5:
        return 0.0
    if temp <= 0:
        return 3.0 * (temp + 5) / 5.0
    if temp <= 8:
        return 3.0
    if temp <= 20:
        return 3.0 - 2.0 * (temp - 8) / 12.0
    if temp <= 35:
        return 1.0 - 0.5 * (temp - 20) / 15.0
    return 0.5 * (55 - temp) / 20.0


def _sprout_rate(temp: float) -> float:
    """发芽：五度以下几乎不长，越暖越快（地窖、冰箱里放得住）。"""
    if temp < 5:
        return 0.05
    if temp < 10:
        return 0.3
    if temp < 15:
        return 0.7
    return q10(temp, 1.5, 15, 40)


class SimResult(dict):
    """既支持字典下标 sim['frac']，也支持属性访问 sim.frac。"""

    def __getattr__(self, key: str):
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc


def simulate(item: dict, life, now=None, weather_of=None, index: SpaceIndex | None = None,
             quality: bool = False, lookahead_days: int = 45, fire_lit_fn=None, cabin_delta_fn=None) -> SimResult:
    """一件吃的从有了起推到现在（没了就到没了那一刻），再照最后一步的放法往后推，算到几点「快不行了」、几点坏。
    兼容两种调用签名：
    - simulate(item, life_hours, now_dt, weather_of, ...)
    - simulate(item, now_dt, weather_of, ...)  （自动按 KINDS[item['kind']] 取基础寿命）
    返回 SimResult({frac, bad_since, hurry_at, bad_at, life, events, quality, texture, alive})。"""
    if isinstance(life, datetime.datetime):
        weather_of = now
        now = life
        life = KINDS.get(str((item or {}).get("kind") or ""), KINDS["别的吃的"])[0]
    if weather_of is None:
        weather_of = lambda _d: "多云"
    flat = now.replace(tzinfo=None)
    stages = [x for x in item.get("stages") or [] if parse_time(x.get("at")) is not None]
    sim = Sim(item, life, weather_of, index, quality, fire_lit_fn=fire_lit_fn, cabin_delta_fn=cabin_delta_fn)
    end = next((x for x in stages if x.get("what") in END_WHATS), None)
    end_at = parse_time(end.get("at")) if end else None
    stop = min(flat, end_at) if end_at else flat
    stop_early = (not quality) and (int(lookahead_days or 0) <= 0)
    started = False
    for i, stage in enumerate(stages):
        if stage.get("what") in END_WHATS:
            break
        moment = parse_time(stage.get("at"))
        if moment > stop:
            break
        if not started:
            sim.start(moment)
            started = True
        else:
            sim.run(moment, stop_bad=stop_early)
            if stop_early and sim.frac >= 1.0:
                break
        sim.apply(stage, moment, first=(i == 0))
    if started and not (stop_early and sim.frac >= 1.0):
        sim.run(stop, stop_bad=stop_early)
    alive_limit = live_limit_of(sim.kind, sim.spot, sim.place)
    out = SimResult({
        "frac": sim.frac, "bad_since": sim.bad_since, "hurry_at": None, "bad_at": None, "life": sim.life,
        "events": list(sim.events), "cover": sim.cover, "spot": sim.spot,
        "alive": sim._is_live_kept() and sim.live_hours < alive_limit,
    })
    if quality and started:
        out["quality"] = sim.report(stop)
        out["texture"] = round(sim.texture(out["quality"]), 3)
    elif quality:
        out["quality"] = []
        out["texture"] = 1.0
    if (end_at is not None and end_at <= flat) or not started or sim.frac >= 1.0 or int(lookahead_days or 0) <= 0:
        return out
    hurry = 0.8
    sim.quality = False
    # 数学精确剪枝（0 误差）：非加工进行中、非活养着、非露天淋雨风险时，
    # 1) 冰箱/冻着恒温环境按严格线性闭式解 O(1) 推算 hurry_at 与 bad_at；
    # 2) 极耐放食材（如盐/干货/调料/罐头等）按物理最高温 40℃ × 最大湿度因子计算未来 lookahead_days 的绝对上界，
    #    若连 0.8（快不行了）都不可能触及，则 hurry_at 与 bad_at 必为 None，跳过 2160 步空转。
    can_fast = (
        not (sim.salted and not sim.salt_done and not sim.light_salt)
        and not (sim.drying and not sim.dry_done)
        and not (sim.smoking and not sim.smoke_done)
        and not sim._is_live_kept()
        and sim.spot != "灶上温着"
    )
    if can_fast:
        exp_val = sim._exposure()
        no_rain_risk = (sim.cover in ("收着放", "泡在水里", "活养着")) or (exp_val == "inside")
        if no_rain_risk and sim.spot in ("冰箱", "冻着"):
            const_t = 4.0 if sim.spot == "冰箱" else -18.0
            step_delta = sim.spoil_rate(const_t) * (SLICE_MINUTES / 60.0) / sim.life
            max_steps = (lookahead_days * 24 * 60) // SLICE_MINUTES
            if step_delta > 0:
                if sim.frac < hurry:
                    h_steps = math.ceil((hurry - sim.frac) / step_delta - 1e-12)
                    if 1 <= h_steps <= max_steps:
                        out["hurry_at"] = flat + datetime.timedelta(minutes=h_steps * SLICE_MINUTES)
                else:
                    out["hurry_at"] = flat + datetime.timedelta(minutes=SLICE_MINUTES)
                b_steps = math.ceil((1.0 - sim.frac) / step_delta - 1e-12)
                if 1 <= b_steps <= max_steps:
                    out["bad_at"] = flat + datetime.timedelta(minutes=b_steps * SLICE_MINUTES)
            return out
        if no_rain_risk and sim.frac < hurry and sim.spot not in ("屋外", "太阳底下"):
            # 保守物理上界：取 40℃（远高于室内/舱底/地窖/海水温度上限）与最大潮湿倍率 HUMID_SUMMER
            max_wf = HUMID_SUMMER if (sim.kind in HUMID_KINDS and not sim._is_sealed_container()) else 1.0
            upper_delta = sim.spoil_rate(40.0) * max_wf * (lookahead_days * 24.0) / sim.life
            if sim.frac + upper_delta < hurry - 1e-4:
                return out
    limit = flat + datetime.timedelta(days=lookahead_days)
    step = datetime.timedelta(minutes=SLICE_MINUTES)
    half = step / 2
    slice_dt = SLICE_MINUTES / 60.0
    cur = flat
    weather_of_fn = sim.weather_of
    temp_at_fn = sim.temp_at
    spoil_rate_fn = sim.spoil_rate
    weather_factor_fn = sim.weather_factor
    is_cooked = sim.kind in COOKED
    live_kept = sim._is_live_kept()
    while cur < limit:
        nxt = cur + step
        mid = cur + half
        weather = weather_of_fn(mid)
        temp = temp_at_fn(mid, weather)
        if (sim.salted and not sim.salt_done and not sim.light_salt) or (sim.drying and not sim.dry_done) or (sim.smoking and not sim.smoke_done):
            sim._process(mid, slice_dt, temp, weather)
        sim.frac += spoil_rate_fn(temp) * weather_factor_fn(mid, weather) * slice_dt / sim.life
        if is_cooked and sim.rain_ruins(weather):
            sim.frac = max(sim.frac, 1.0)
        if sim.bad_since is None and sim.frac >= 1.0:
            sim.bad_since = nxt
        if live_kept:
            sim.live_hours += slice_dt
        sim._freeze(temp, slice_dt)
        sim.last_temp = temp
        if out["hurry_at"] is None and sim.frac >= hurry:
            out["hurry_at"] = nxt
        if sim.frac >= 1.0:
            out["bad_at"] = nxt
            break
        cur = nxt
    sim._cur = cur
    return out
