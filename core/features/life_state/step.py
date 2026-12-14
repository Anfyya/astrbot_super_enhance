"""补写：安排两人接下来做什么，一段一段往前接。

- 每段事都有开始和（预计）结束。手上那段快做完时（提前 step_lead_minutes 分钟）补写下一段；
  记录员记了一段没定结束的（她在聊天里说开始做什么），也马上补写给它定个做完的时刻；
  中间断了（重启、出错）就从断的地方补到此刻之后。
- 一起要写的几位在同一次调用里写，在一起的时段对得上；快到点的人顺带一起写，省调用。
- 睡觉也是一段（从入睡写到第二天起床）；有钟点的约定要提前留出路上的时间。
- 程序校验：首尾相接、第一段从给定时刻开始、最后一段的结束晚于此刻；不许出现主人。
- 补写不撤规矩，规矩只由记录员撤。
- 有该主人拿主意的（做给主人吃的怎么做、要不要一起去哪儿），补写在输出里填 ask_master：程序让她借主动对话问主人那一句，
  补写停在这儿等回话（ASK_WAIT_SECONDS）；主人回了，把回话交给模型照着重写一遍；没回，就用第一次写的（她自己拿主意）。
"""

import asyncio
import copy
import datetime
import math
import re
import time

from astrbot.api import logger

from ...common import jsonio, llm, timeutil

from .models import bot_of_umo, profile_umo_for_bot
from .recorder import norm_time
from .facts import fact_batch
from .decisions import (DECISION_TOPICS, DECISION_TOPIC_LABELS, GLOBAL_DAILY_ASK_LIMIT,
                        format_decision_line, normalize_decision_topic, topic_ask_limit)
from .scenarios import get_scenario, localize
from .scenarios.seaside import STEP_LIFECYCLE_RULES
from .world_index import get_world_index
from .money import AUTONOMOUS_SELL_LIMIT, SEASIDE_PRICE_GUIDE, fmt_yuan, normalize_step_money_list, validate_step_segments_money
from .things import (CAT_FOOD, CAT_ITEM, END_STEPS, ITEM_END_STEPS, ITEM_MID_STEPS, ITEM_START_STEPS, KEEPS, KINDS, MEASURED_KINDS, MID_STEPS,
                     SPOTS, START_STEPS, _same_name, capacity_of, cat_of, checked_place, container_of, had_before, is_charcoal, is_ended, is_sealed,
                     is_strict_qty, is_strict_weight_qty, norm_kind, norm_state, parse_amount, spots_for, staple_of, norm_step, split_keep, step_no,
                     MAX_INSIDE)
from . import weather as weather_mod
from . import weathering
from . import smell as smell_mod
from . import tide as tide_mod
from . import supply as supply_mod
from .view import ALLOW_STEP_MASTER_ACTING, blade_step_stage_note, roll_atri_mishap_step
from .menu import meal_slots, meals_text
from .variety import (
    DRAWN_ORIGIN_KINDS,
    FrameArchive,
    FrameStore,
    V2_ACTION_ORIGIN_KINDS,
    V2_IDLE_ORIGIN_KINDS,
    build_live_context,
    check_accident_wx_at,
    check_item_wx_at,
    default_frames,
    draw_window,
    format_wx_window_hint,
    index_frames,
    init_day_seed,
)
from .world import (MAX_MSG_PURPOSE, WorldStore, clean_flag, clean_text, doing_text, event_text_at, fmt_time, is_event, is_sleep, mood_text,
                    parse_steps, parse_time, progress_of, real_stop, result_text, steps_text, why_text)

SYSTEM_PROMPT = llm.SYSTEM_PROMPT

# 几点到几点算晚上（补写只给晚上的随机小事、不给意外）
NIGHT_FROM = 18
NIGHT_UNTIL = 6
# 一段最长多久（睡觉除外）
MAX_SEGMENT_HOURS = 4
# 闲着一段最长多久（分钟）：歇够了补写接着想下一件事（最长 3 小时，支持内嵌顺手小步）
MAX_IDLE_MINUTES = 180
# 睡觉那段最长多久
MAX_SLEEP_HOURS = 14
# 快到点的几位在多少分钟内要接着写的，顺带一起写
BATCH_MINUTES = 15
# 这次补写顺带上别人：她排好的到这次要写到的时刻之前就排完、至少还空这么多分钟，就从她排完的地方接着一起写
JOIN_ROOM_MINUTES = 30
# 补写失败后隔多久再试（秒）
RETRY_SECONDS = 180
# 一次最多往后写这么多小时（从给定时刻和现在里晚的那个算起；睡觉那段不受限）
HORIZON_HOURS = 2
MIN_HORIZON_HOURS = 1
MAX_HORIZON_HOURS = 12
# 一次最多写几段（2h 默认 14 段；手动选择更长时长时按 _max_segments 自动放宽）
MAX_SEGMENTS = 14
# 结构化字段校验未通过时最多打回重试几次（不兜底瞎猜，让模型按报错补齐合法字段）
MAX_VALIDATE_RETRIES = 3
# 往后多远之内的空档要补（撤掉的段留下的）
FILL_LOOK_HOURS = 24
# 补写上下文中回看的历史世界线滚动窗口（小时）：砍掉昨天整天流水账回声室，跨零点自动带入昨晚窗口内条目
HISTORY_WINDOW_HOURS = 6
# 补空档时最后剩下不到这么多分钟，就把最后一段拉长接上，不再为它调一次模型
FILL_STRETCH_MINUTES = 30
# 网页上刚改过世界线，补写等这么久再看（秒）
MANUAL_HOLD_SECONDS = 180
# 她们自己的打算挂了这么多天没动（从记下、或上回补写推过它算起），补写这次要排一件事把它往前推或了结
STALE_INTENT_DAYS = 3
# 补写要问主人（ask_master）：等她那句问话真发出去最多多久（主动消息要现场生成）、
# 问出去以后等主人回话多久（2026-11-06 按要求定 120 秒，什么时候都问）、主人回了以后再等多久把连发的几句收齐、多久看一次（秒）
ASK_SEND_SECONDS = 240
ASK_WAIT_SECONDS = 120
ASK_SETTLE_SECONDS = 15
ASK_POLL_SECONDS = 3
# 当场问话等不到确认发出时，这条请示多久以后才允许定时巡检再问（免得那条问话晚到、巡检又补发一遍）
ASK_RETRY_MINUTES = 10

STEP_SYSTEM_TEMPLATE = """{base_system}

角色（key = 平台 id）：
{roster}

角色设定：
{personas}

{home_static}

规则：

1. 只写下方「这次要你写的」列出的人。按时间顺序首尾相接、不重叠，末段结束时间须晚于「现在」，不超过「本次截止时刻」（睡觉段除外，可写到次日自然醒）。地点须接续上一段终点，跨远距离中间写路途段，不许瞬移或停在半路。
2. **一段 = 一件有目的的事或一段闲着；分步按真实耗时写，不注水**：
   - `doing` 写这段做什么，`result` 写做事段最终结果（`闲着`/`睡觉` 填 `""`）；`steps` 拆 1~5 步，每步带真实 `minutes`（总和即段长）；同地 1~5 分钟顺手小动作并入相邻段的一步，不单开段。
   - 时长参考：「短事·5~10分钟」3~12 分钟收工；「大活」单段 ≥45 分钟（可 1.5~3.5 小时，允许饭后用 `continue:前段事` 干透）；未标短事插曲 ≥15 分钟；做完即翻篇，不单开收尾段或重复盘算明天。
3. **`state` 三选一**：`做事` / `闲着`（最长 180 分钟，可含 `steps` 穿插小动作，`result=""`，`money=[]`；不改任何状态的 30+ 分钟日常直接写 `闲着`。入夜、陪主人或当下没非干不可的活时，直接排 1~2 段 60~150 分钟的长闲着很自然，不必为了显得忙碌硬切 20 分钟碎段，闲着一样可以发有趣的 `send_msg`） / `睡觉`。
4. **`at_home` / `meal`**：人在宿舍/船屋（含甲板/院子）`at_home=true`，外出或路上 `false`；仅正在吃正餐/夜宵 `meal=true`。
5. **作息底线**：亚托莉（仿生人）与丛雨（刀灵）无需先于主人睡死；**只要主人醒着，除非有生效中生病/养伤卧床约束、主人亲口让先睡，或下方「本轮人工注意事项」明确某角色此刻状态异常极易犯困打盹，否则不排 `state="睡觉"`**。**主人夜间（22:00～次日 06:00）睡下后，除紧急事或主人交代守夜外，两人均应尽快收尾直接排 `state="睡觉"` 一口气睡到次日 06:30～08:00 自然醒**（不受本次 2 小时截止时刻限制，严禁半夜三四点爬起来干家务或通宵折腾）；夜间睡觉 `place` 三选一「船屋·船舱地铺 / 船屋·船舱吊床 / 船屋·船舱砖炕」，写清盖哪床现存被褥（吊床限 1 人、砖炕限 2 人含主人、地铺限 2 人；白天异常犯困小睡可就地靠壁/趴桌/地铺打盹）。亚托莉写纸质日志统一在 `18:00` 后写一次。
6. **约定与打算**：有钟点的约定提前留足路途赶到；`training` 填 `"#编号"`、`intent` 填 `"i编号"`；「现在就去」立刻排首位；「就在今天」当天推进，未定具体时刻须用 `ask_master` 抛具体时刻问主人，严禁自作主张定出发点或拖明天；「挂了几天了」的打算在 `intent_moves` 写明推进或了结。
7. {master_acting_rule}
8. **约束与事态最高优先**：严格守住生效中约束（不钻空子、不私自给受罚者松绑、不把严令脑补成玩笑、不自愈发烧受伤约束、不编超出设定的超自然能力）。
9. **双人与隐身**：`with` 互写且起止与共同事实（菜名/数量/内容）完全一致；丛雨一般人看不见，独行时不与陌生人互动、不独自跑集市/公共取水点/外人零工，买东西放钱自取。
10. **主动开口 `send_msg`**：早安（醒来第一段，两人各自发）、晚安（睡觉段 `msg_at="start"`）、叫主人吃饭（做好/开饭二选一，两人各自发）、出远门/带新鲜收获、好玩插曲/干完要紧活/22:00 后主人未睡时积极标 `send_msg=true`（平淡杂务填 `false`；同一件事已填 `ask_master` 不重复标）。**严禁因为 `with` 含 `"master"` 或此刻同在船屋/一起出门就不发消息（QQ 主动消息就是主人看见现场互动的唯一窗口，只要有好玩插曲、熟人打听、刀中互动或进展照样积极标 `send_msg=true`）**。主人睡觉时照常按实情标，程序会攒到他醒后再说。
11. **溯源 `from` 必填 & 鼓励贴地气的自由发挥**：填候选短编号（`T1`/`G1`/`I1`/`F1`/`A1`，同人同轮不重复用）或 `routine` / `intent` / `promise` / `rule` / `training` / `continue:前段事` / `self`。**只要严守当下真实世界观、现有家底、物理规则与角色能力（绝不凭空造不存在的物件或违和超能力，例如亚托莉飞天、丛雨开火车、修船屋没有的电器），完全鼓励用 `from="self"` 结合此刻天气潮汐、船舱实况（气味/收纳/温度等）、手边旧物、角色性格与人际关系自由编排新鲜、好玩、有生活气的小插曲和互动**（闲聊讲旧事、临时起意的小点子、发掘身边小玩意、观察海面/天气/过往渔船、跟同伴玩新花样等）；**严禁偷懒反复重复刚做过的微家务（如反复压帆布、盖桶、擦炉、挪柴），也别刚做完/收好又翻出来“再核一遍/在心里过一遍”，更别为了凑 `send_msg` 硬编出舱杂活；深夜非急事不出舱折腾甲板杂物**。
12. **心情 `mood` & 穿搭 `outfit`（标准套装、不叠穿、`outfit_tag` 必填对齐）**：每段写 `mood`（心情+真实具体由头，随事自然起伏）；写 `outfit` 与必填 `outfit_tag`（`default` / `winter_coat` / `pajama` / `pink_kimono` / `home_shirt` / `swimsuit` 六选一，必须与 `outfit` 一致）：
    - **丛雨**：冬装（`winter_coat`）`"藏青色米白绒领全扣高领厚棉衣，深灰竖纹针织打底裤，米白毛线袜配深棕色平底冬靴"`；常服（`default`）`"黑色和服披肩配绀紫色和服抹胸常服，光脚穿深棕色绑腿木屐"`；粉白常服（`pink_kimono`）`"粉白色和式常服配浅金大蝴蝶结腰带，白色过膝袜与红鞋"`；睡衣（`pajama`）`"浅蓝色绣球彩虹纹和式睡衣配粉红腰带大蝴蝶结，光着脚"`。
    - **亚托莉**（有实体时）：冬装（`winter_coat`）`"藏青色全扣高领厚棉衣，深灰竖纹针织打底裤，米白毛线袜配深棕色平底冬靴"`；常服（`default`）`"奶白色水手领长袖连衣裙，屋里光脚/出门白短袜配棕色乐福鞋"`；居家装（`home_shirt`）`"宽松奶白色旧衬衫配深灰居家短裤，光着脚"`；下水泳衣（`swimsuit`）`"深藏青色连体泳衣，光着脚"`；睡衣（`pajama`）`"奶白色蕾丝花边吊带睡裙配荷叶边灯笼短裤，光着脚"`（无实体入刀期 `outfit` 与 `outfit_tag` 均留 `""`）。
    - **穿搭铁律**：严守真实衣橱、归属与换衣连贯（不凭空丢冬靴、不穿两双鞋、不凭空造冬衣厚被、睡前早起须有换衣步骤）；**冬装严禁把厚棉衣叠罩在和服/水手服/睡衣外面，更严禁穿厚棉衣配木屐或外出光脚**（穿冬装须整套配打底裤、毛线袜与冬靴，仅脱靴上炕/洗漱换衣时例外）。丛雨移动平时飘着。亚托莉若处于下方掷骰生效态，本轮每段非睡觉、非纯发呆的「做事」段严格按末尾「亚托莉本轮逐件干活掷骰」顺序逐件执行（不受「在练的事」豁免）：标「搞砸」的段按掷骰要求实打实写失控与损坏善后并记进 items/things，绝不圆成完好无损；标「稳住」的段照常完成。不管成败，下次照旧认真干活。
13. **当家权限与餐饮铁律**：
    - 丛雨与亚托莉不吃不饿，不自己打卡三餐或乱买食材；午/晚饭（10:00–12:00、16:00–19:00）及自钓自捞鱼虾须先 `ask_master(kind="decision", topic="meal")` 带具体菜名问主人，主人点头才买料下锅。
    - A 类自主：港内浅水开放点打捞、扛现存废金属卖钱（单笔 ≤ `{sell_limit}` 元）。
    - B 类必先 `ask_master(kind="decision")` 等船长拍板：买厚冬衣/厚棉被/大件修船、接外人打捞委托、进封闭沉船/内舱深潜、开小潜艇、拆封口旧物/上锁铁盒、寄卖或单笔卖货超 `{sell_limit}` 元。拍板前本轮严禁擅自做完。
14. **吃的东西 `things` & 日用物品 `items`**：
    - 动食物填 `things`（用掉/吃完/挪地方/热了一下/轻腌/重盐腌/糖渍/醋泡/酱渍/油封/灰沙埋/晒上了/炉烘/熏上了/丢了/坏了扔了；新食物 `new: "n1"`，做好了必填 `cook: boil|fry|steam|roast|cold`，无食用油禁 `fry`/`油封`；吃饭必记消耗；新菜填 `from` 必同步消耗原料；端主人跟前 `place={{"area":"主人","at":"跟前","detail":""}}`；馊坏或反复熬咸剩菜写 `坏了扔了` 不给主人吃；按量调料用阿拉伯数字+单位）。
    - 动日用品填 `items`（`what`: 挪地方/交给/用了/清点/做了一截/做好了/变了样/收进/取出/卖了/换出去了/送人了/丢了/坏了扔了/用完了；新物件 `new: "x1"`；写字/画画在 `look` 写原话；封口件写 `weather:{{"sealed":true}}` 及可选 `inside`；容器满容 `N>=CAP` 严禁硬塞，须先清理再收；拼装旧料填 `from` 必同步消耗旧件；炉柴 `kind` 填 `燃柴/薪柴/引火料`、`amount` 写 `公斤`、`weather` 标 `fuel_source`/`fuel_size`/`fuel_state`；闷炭按 `克`；严禁把钱建为 `items`）。
    - 炉火 `stove`（`""` / `"charcoal"` / `"wood"`）：无炭禁 `charcoal`，无柴禁 `wood`；闷炭稀缺不自动产出，自家柴炉仅烧 `split` 硬木粗柴且同段手动夹炭闷灭才能产出 100~200g；`lamp`/`kerosene`/`water` 按实情填布尔值。
    - `kind` 可选：{kinds}；`keep`：{keeps}；`spot`：{spots}；`place` 拆 `{{"area":"...","at":"...","detail":""}}`；每条写 `step`（1 起）。
15. **用钱 `money`（人民币，全为家里共用钱）**：四账户 `master`（未经主人允许严禁动）、`tin_box`（船舱铁盒 `p157`，`at_home=false` 严禁隔空扣）、`napcat2`、`napcat`（丛雨不独自花收钱）。买回新物须同步 `spend`/`debt_add` 或以物易物；`earn` 必填 `reason`（`work`≤50 / `salvage`超50须intent≤250 / `sell`自主≤`{sell_limit}`须同步消耗库存 `id`）。
16. **被打断收尾 `stopped_results`**：对上方未交代的打断段逐条写清后续，与本次排段一致。
{money_guide}
{world_notes}
**`ask_master` 必填规范**：`who`、口语 `question`、`kind="decision"`、`topic` 六选一（`meal`/`winter_gear`/`salvage_order`/`sealed_loot`/`dive_outing`/`other`）、`at` 必填 `"YYYY-MM-DD HH:MM"`（去外面问完回船屋再商量则填回屋时刻，绝不剧透）。本轮填了 `ask_master` 的事严禁同时在本轮做完。不要输出 `intentions`。

### 每个 segment 必填字段（缺失或错枚举直接打回）
`start`, `end`, `place`, `doing`, `steps`（做事 1~5 步带 `minutes`；睡觉 `[]`）, `result`（做事非空；闲着/睡觉 `""`）, `state`（`做事|闲着|睡觉`）, `at_home`, `meal`, `stove`（`""|charcoal|wood`）, `lamp`, `kerosene`, `water`, `send_msg`, `msg_at`（`""|start|end`）, `msg_purpose`, `msg_kind`（可选 `routine|casual`）, `public`, `with`, `training`, `intent`, `from`, `mood`, `outfit`, `outfit_tag`（`default|winter_coat|pajama|pink_kimono|home_shirt|swimsuit`，与 `outfit` 对齐）, `things`, `items`, `money`。

输出 JSON 示例：
{{
  "end_current": {{"napcat": "2026-10-12 08:25"}},
  "ask_master": {{"who": "", "question": "", "kind": "", "topic": "", "at": ""}},
  "stopped_results": {{}},
  "intent_moves": {{}},
  "segments": {{
    "napcat": [{{"start": "2026-10-12 08:00", "end": "2026-10-12 08:25", "place": "船屋·船舱灶台边", "doing": "生起小炭炉熬一锅咸鱼粥", "steps": [{{"text": "淘米下锅添水，引燃小炭炉", "minutes": 10}}, {{"text": "切碎咸鱼干下锅慢熬", "minutes": 10}}, {{"text": "盖好锅盖温在灶上，擦净案板", "minutes": 5}}], "result": "熬好了一锅咸鱼粥温在灶上", "state": "做事", "at_home": true, "meal": false, "stove": "charcoal", "lamp": false, "kerosene": false, "water": false, "send_msg": false, "msg_at": "", "msg_purpose": "", "public": "在船舱灶台边熬粥", "with": [], "training": "", "intent": "", "from": "routine", "mood": "早起闻着热粥香气，心里踏实安稳", "outfit": "黑色和服薄披肩配绀紫抹胸常服与木屐", "outfit_tag": "default", "things": [{{"id": "w1", "what": "用掉一部分", "used": "150克", "left": "2850克", "into": "n1", "step": 1}}, {{"new": "n1", "name": "咸鱼粥", "kind": "熟汤羹粥", "what": "做好了", "cook": "boil", "from": ["w1"], "left": "一锅", "place": {{"area": "船舱", "at": "灶上", "detail": "锅里"}}, "keep": "罩着放", "spot": "灶上温着", "step": 2}}], "items": [], "money": []}}],
    "napcat2": []
  }}
}}
{lifecycle_rules}
"""


# 溯源的种类（网页按这个显示）
ORIGIN_LABELS = {
    "twist": "插曲", "night_twist": "晚上的插曲", "together": "两人一起", "accident": "意外",
    "foiled": "临时变卦",
    "pastime": "消遣", "idle": "闲着的样子", "night_idle": "晚上闲着的样子",
    "intent": "打算", "promise": "约定", "rule": "规矩", "training": "在练", "routine": "作息",
    "continue": "接着前面", "self": "自己想的", "unmatched": "说是抽到的、对不上", "": "没写",
}
ORIGIN_ENUMS = {
    "intent": "intent", "打算": "intent",
    "promise": "promise", "约定": "promise",
    "rule": "rule", "规矩": "rule", "约束": "rule",
    "training": "training", "在练": "training",
    "routine": "routine", "作息": "routine",
    "self": "self", "自己想的": "self",
}


def _squash(text) -> str:
    """比对用：去掉空白和标点。"""
    return "".join(ch for ch in str(text or "") if ch.isalnum())


def origin_of(value, bot: str, seed, intent: str = "", training: str = "", frames: list[dict] | None = None, pools_data=None, cand_map: dict | None = None) -> dict:
    """纯结构化溯源核对：优先候选短编号（T1/G1/I1/A1/F1），其次固定来源枚举，最后精确原句匹配。"""
    text = clean_text(value, 120)
    if intent:
        return {"kind": "intent", "text": intent}
    if training:
        return {"kind": "training", "text": training}
    if not text:
        return {"kind": "", "text": ""}

    def _hit(m: dict) -> dict:
        out = {"kind": str(m.get("kind") or "frame"), "text": str(m.get("text") or "")}
        if m.get("frame_id"):
            out["frame"] = str(m["frame_id"])
        if m.get("item_id"):
            out["item"] = str(m["item_id"])
        return out

    code = text.strip().strip("[]【】()（）").upper()
    if isinstance(cand_map, dict) and code in cand_map:
        return _hit(cand_map[code])
    low = text.strip().lower()
    if low in ORIGIN_ENUMS:
        return {"kind": ORIGIN_ENUMS[low], "text": text}
    probe = _squash(text)
    for word, kind in ORIGIN_ENUMS.items():
        if word not in ("intent", "promise", "rule", "training", "routine", "self") and probe.startswith(word):
            return {"kind": kind, "text": text}
    if low.startswith(("continue:", "continue：")):
        return {"kind": "continue", "text": text.split(":", 1)[-1].split("：", 1)[-1].strip() or text}
    if text.startswith("接着"):
        return {"kind": "continue", "text": text[2:].lstrip("：:").strip() or text}
    if isinstance(cand_map, dict) and probe:
        for meta in cand_map.values():
            if isinstance(meta, dict) and meta.get("text") and _squash(meta["text"]) == probe:
                return _hit(meta)
    acc_txt = str((seed if isinstance(seed, dict) else {}).get("accident") or "").strip()
    if acc_txt and probe and _squash(acc_txt) == probe:
        return {"kind": "accident", "text": acc_txt}
    f_list = frames if isinstance(frames, list) else (pools_data if isinstance(pools_data, list) else default_frames())
    if probe and isinstance(f_list, list):
        for fr in f_list:
            if not isinstance(fr, dict):
                continue
            fid, cat = str(fr.get("id") or ""), str(fr.get("category") or "")
            for it in fr.get("items") or ():
                if isinstance(it, dict) and it.get("text") and _squash(it["text"]) == probe:
                    return {"kind": "idle" if cat == "idle" else ("together" if it.get("mode") == "together" else "frame"), "text": str(it["text"]), "frame": fid, "item": str(it.get("id") or "")}
    return {"kind": "unmatched", "text": text}


def stale_days(item: dict, today: datetime.date) -> int:
    """她们自己的打算挂了几天没动（从记下、或上回补写推过它那天算起），到 STALE_INTENT_DAYS 才算挂太久；
    不到、主人的、定了今天以后哪天做的、当天刚答应现在就去的，返回 0（跨天未做的 now_at 照常计入过期）。"""
    if str(item.get("who") or "") == "master":
        return 0
    now_at = parse_time(item.get("now_at"))
    if now_at is not None and now_at.date() >= today:
        return 0
    if str(item.get("date") or "")[:10] >= today.isoformat():
        return 0
    since = parse_time(item.get("pushed")) or parse_time(item.get("created"))
    if since is None:
        return 0
    days = (today - since.date()).days
    return days if days >= STALE_INTENT_DAYS else 0


STATE_WORDS = {"做事": "do", "do": "do", "闲着": "idle", "idle": "idle", "睡觉": "sleep", "sleep": "sleep"}


def state_of(raw: dict) -> str:
    """补写给的 state（做事 / 闲着 / 睡觉）→ do / idle / sleep。没给就看老字段 idle，再没有就按 doing 的字认睡觉。"""
    state = STATE_WORDS.get(str(raw.get("state") or "").strip().lower())
    if state:
        return state
    if raw.get("idle") is True or str(raw.get("idle")).strip().lower() == "true":
        return "idle"
    return "sleep" if is_sleep({"doing": raw.get("doing")}) else "do"


def _trigger_time_of(entry: dict) -> datetime.datetime | None:
    if not isinstance(entry, dict) or not entry.get("send_msg"):
        return None
    if str(entry.get("msg_at") or "") == "start":
        return parse_time(entry.get("start"))
    return parse_time(entry.get("end")) or parse_time(entry.get("start"))


MSG_KINDS = ("routine", "casual")
_MSG_KIND_RANK = {"casual": 1, "routine": 2}
_ROUTINE_PURPOSE_WORDS = ("早安", "早上好", "晚安", "睡了", "先睡了", "歇下了", "吃饭", "开饭", "早饭", "午饭", "晚饭", "夜宵", "出门", "回来", "到家", "回船屋", "回宿舍")


def _infer_msg_kind(raw: dict, *, prev_entry: dict | None = None, origin_mood_states=None) -> str:
    """规范 msg_kind（routine / casual），缺省按结构化字段轻量推断。"""
    explicit = str((raw or {}).get("msg_kind") or "").strip().lower()
    if explicit in MSG_KINDS:
        return explicit
    sleepy = bool(raw.get("sleep")) or is_sleep(raw) or state_of(raw) == "sleep"
    purpose = str(raw.get("msg_purpose") or "").strip()
    if sleepy or bool(clean_flag(raw.get("meal"))) or any(w in purpose for w in _ROUTINE_PURPOSE_WORDS):
        return "routine"
    prev_home = True if prev_entry is None else (clean_flag(prev_entry.get("at_home")) is not False)
    if clean_flag(raw.get("at_home")) is False and prev_home and str(raw.get("msg_at") or "").strip().lower() == "start":
        return "routine"
    return "casual"


def _normalize_proactive_fields(raw: dict, prev_entry: dict | None = None, *, origin_mood_states=None) -> dict:
    """规整单段 send_msg / msg_at / msg_purpose / msg_kind。"""
    if not isinstance(raw, dict) or not clean_flag(raw.get("send_msg")):
        if isinstance(raw, dict):
            raw.update({"send_msg": False, "msg_at": "", "msg_purpose": "", "msg_kind": ""})
            return raw
        return {"send_msg": False, "msg_at": "", "msg_purpose": "", "msg_kind": ""}
    purpose = clean_text(raw.get("msg_purpose"), MAX_MSG_PURPOSE) or clean_text(raw.get("doing") or raw.get("result"), MAX_MSG_PURPOSE)
    if not purpose:
        raw.update({"send_msg": False, "msg_at": "", "msg_purpose": "", "msg_kind": ""})
        return raw
    msg_at = str(raw.get("msg_at") or "").strip().lower()
    sleepy = bool(raw.get("sleep")) or is_sleep(raw) or state_of(raw) == "sleep"
    if sleepy:
        msg_at = "end" if any(w in purpose for w in ("早安", "早上好", "醒了", "起床")) else "start"
    elif msg_at not in ("start", "end"):
        prev_home = True if prev_entry is None else (clean_flag(prev_entry.get("at_home")) is not False)
        if (clean_flag(raw.get("at_home")) is False and prev_home) or any(w in purpose for w in ("早安", "早上好")) or (bool(clean_flag(raw.get("meal"))) and any(w in purpose for w in ("吃饭", "开饭", "做好了", "端上"))):
            msg_at = "start"
        else:
            msg_at = "end"
    raw.update({"send_msg": True, "msg_at": msg_at, "msg_purpose": purpose, "msg_kind": _infer_msg_kind(raw, prev_entry=prev_entry)})
    return raw


def _sanitize_proactive_nodes(entries: list) -> list:
    """同角色相邻主动消息 ≤10 分钟合并。"""
    prev_msg, prev_t = None, None
    for item in entries or ():
        if not isinstance(item, dict) or not item.get("send_msg"):
            continue
        cur_t = _trigger_time_of(item)
        if prev_msg is not None and prev_t is not None and cur_t is not None and abs((cur_t - prev_t).total_seconds()) <= 600:
            p1, p2 = str(prev_msg.get("msg_purpose") or "").strip(), str(item.get("msg_purpose") or "").strip()
            if p2 and _squash(p2) not in _squash(p1):
                prev_msg["msg_purpose"] = clean_text(p2 if _squash(p1) in _squash(p2) else f"{p1}；{p2}", MAX_MSG_PURPOSE)
            if _MSG_KIND_RANK.get(str(item.get("msg_kind") or "").lower(), 0) > _MSG_KIND_RANK.get(str(prev_msg.get("msg_kind") or "").lower(), 0):
                prev_msg["msg_kind"] = str(item.get("msg_kind") or "").lower()
            item.update({"send_msg": False, "msg_at": "", "msg_purpose": "", "msg_kind": ""})
            continue
        prev_msg, prev_t = item, cur_t
    return entries


def _dedup_joint_proactive(written_by_bot: dict, now: datetime.datetime | None = None, world: WorldStore | None = None) -> None:
    """双人同行非关键同话题撞车去重（早晚安/叫吃饭/不同话题均保留双发）。"""
    flat = (now or datetime.datetime.now()).replace(tzinfo=None)
    pool: dict[str, list[dict]] = {}
    seen_ids: set[tuple[str, str]] = set()
    for bot, rows in (written_by_bot or {}).items():
        for row in rows or ():
            if isinstance(row, dict) and row.get("send_msg"):
                pool.setdefault(str(bot), []).append(row)
                if row.get("id"):
                    seen_ids.add((str(row.get("start") or "")[:10], str(row.get("id"))))
    if world is not None:
        for back in (0, -1):
            day = (flat.date() - datetime.timedelta(days=back)).isoformat()
            for item in world.entries(day):
                who = str(item.get("who") or "")
                key = (day, str(item.get("id") or ""))
                if who and who != "master" and item.get("send_msg") and not real_stop(item) and key not in seen_ids:
                    trig = _trigger_time_of(item)
                    if trig is not None and trig >= flat - datetime.timedelta(minutes=5):
                        pool.setdefault(who, []).append(item)
                        seen_ids.add(key)
    _greet = ("早安", "早上好", "晚安", "睡了", "先睡了", "歇下了")
    _meal_w = ("吃饭", "开饭", "早饭", "午饭", "晚饭", "夜宵", "饭好了", "端上桌", "盛好了")
    _out_w = ("出门", "去码头", "去镇上", "去集市", "回来", "回船屋", "回宿舍", "到家")
    bots = sorted(pool)
    for i, ba in enumerate(bots):
        for bb in bots[i + 1:]:
            for a in pool[ba]:
                ta = _trigger_time_of(a) if a.get("send_msg") else None
                if ta is None:
                    continue
                for b in pool[bb]:
                    tb = _trigger_time_of(b) if b.get("send_msg") else None
                    if tb is None or abs((ta - tb).total_seconds()) > 480:
                        continue
                    pa, pb = str(a.get("msg_purpose") or ""), str(b.get("msg_purpose") or "")
                    if any(w in pa or w in pb for w in _greet) or bool(a.get("meal")) or bool(b.get("meal")) or any(w in pa or w in pb for w in _meal_w):
                        continue
                    together = bb in (a.get("with") or ()) or ba in (b.get("with") or ())
                    same_topic = bool(_squash(pa)) and _squash(pa) == _squash(pb)
                    if (not together and not same_topic) or (not same_topic and not ((a.get("at_home") is False or any(w in pa for w in _out_w)) and (b.get("at_home") is False or any(w in pb for w in _out_w)))):
                        continue
                    al = any(w in str(a.get("doing") or "") for w in ("做饭", "煮", "煎", "熬", "炒", "掌勺", "端"))
                    bl = any(w in str(b.get("doing") or "") for w in ("做饭", "煮", "煎", "熬", "炒", "掌勺", "端"))
                    loser = b if (al and not bl) else (a if (bl and not al) else (b if (ta.date().toordinal() + ta.hour) % 2 == 0 else a))
                    loser.update({"send_msg": False, "msg_at": "", "msg_purpose": ""})
                    if world is not None and loser.get("id") and loser.get("start"):
                        world.update(str(loser["start"])[:10], str(loser["id"]), send_msg=False, msg_at="", msg_purpose="")


WEATHER_RULE = ('天气是程序按钟点算好的，补写、记录员、聊天时的她、家里东西的样子用的都是这一份：排出门、晾晒、收东西、在外头干活，照着几点下雨、几点起风写，不要跟它对不上（这时候在下大雨，就别写在甲板上晒太阳）。「家里的吃的」「家里的东西」里写着「按天气算，此刻：……」的（淋湿了、生锈了、受潮了、被风吹走了），是程序照天气算出来的现在的样子；她们动手处理了（晾干、擦干、除锈、洗干净、收进来、下水捞回来），照常给那件写一步，state 写成处理后的样子（例如「晾干了」「锈擦掉了」），程序从那一步起重新算；吹进海里、捞不回来的就别写她还在用。')


class LifeStep:
    """补写。"""

    def __init__(self, context, cfg, world: WorldStore, raw_log,
                 seed_log, label_fn, now_fn, abilities_txt=None) -> None:
        self.context = context
        self.cfg = cfg
        self.world = world
        self.raw_log = raw_log
        self.seed_log = seed_log
        self.label = label_fn
        self._now = now_fn
        self.abilities_txt = abilities_txt
        self.running = False
        self._run_cache: dict = {}
        self._last_window_seed: dict | None = None
        self._offered_by_day: dict = {}
        self._mood_guard_start: dict | None = None
        self._last_apply_aborted_by_mood: bool = False
        self._last_apply_aborted_by_world: bool = False
        self._mood_abort_streak: int = 0
        self._mood_abort_at: datetime.datetime | None = None
        self._run_lock: asyncio.Lock | None = None
        self._run_lock_loop = None
        # 补写当场问着、还在等确认发出的请示编号：定时巡检跳过它们（2026-12-11：d192 被两边各发一遍）
        self._asking_ids: set[str] = set()

    @staticmethod
    def _resolve_horizon_hours(horizon_hours=None) -> float:
        if horizon_hours is None or horizon_hours == "":
            return float(HORIZON_HOURS)
        try:
            val = float(horizon_hours)
        except (TypeError, ValueError):
            return float(HORIZON_HOURS)
        if not math.isfinite(val) or val <= 0:
            return float(HORIZON_HOURS)
        return max(float(MIN_HORIZON_HOURS), min(float(MAX_HORIZON_HOURS), val))

    def _horizon_hours(self) -> float:
        val = getattr(self, "_active_horizon_hours", None)
        if val is None or val <= 0:
            return float(HORIZON_HOURS)
        return float(val)

    def _max_segments(self) -> int:
        hh = self._horizon_hours()
        if hh <= HORIZON_HOURS:
            return MAX_SEGMENTS
        return min(36, max(MAX_SEGMENTS, int(math.ceil(hh * 5))))

    def _get_run_lock(self) -> asyncio.Lock:
        """按当前事件循环惰性获取互斥锁，防止网页手动触发与后台 _step_task 并发重入。"""
        try:
            cur_loop = asyncio.get_running_loop()
        except RuntimeError:
            cur_loop = None
        if self._run_lock is None or self._run_lock_loop is not cur_loop:
            self._run_lock = asyncio.Lock()
            self._run_lock_loop = cur_loop
        return self._run_lock

    def _tasks_world_fingerprint(self, tasks: dict, flat: datetime.datetime) -> dict:
        """对本次待排程各 bot 的段、打算、约束及主人睡眠/外出拍轻量指纹，防覆盖脏盘。"""
        fp: dict = {}
        days = sorted({(flat.date() + datetime.timedelta(days=d)).isoformat() for d in (-1, 0, 1)})
        for bot, info in (tasks or {}).items():
            anchor = info.get("start")
            cur_obj = info.get("cur") if isinstance(info.get("cur"), dict) else self.world.current(bot, flat)
            if isinstance(cur_obj, dict) and parse_time(cur_obj.get("start")):
                cs = parse_time(cur_obj["start"])
                anchor = cs if not isinstance(anchor, datetime.datetime) else min(anchor, cs)
            cutoff = (anchor - datetime.timedelta(minutes=1)) if isinstance(anchor, datetime.datetime) else None
            fp[bot] = tuple(
                (d, str(it.get("id") or ""), str(it.get("start") or ""), str(it.get("end") or ""), bool(it.get("stopped")), str(it.get("source") or ""))
                for d in days for it in self.world.entries(d, bot)
                if not is_event(it) and (cutoff is None or (parse_time(it.get("start")) or flat) >= cutoff)
            )
        watch_who = set(tasks.keys()) | {"master", ""}
        fp["__intentions__"] = tuple(sorted(
            (str(it.get("id") or ""), str(it.get("who") or ""), str(it.get("now_at") or ""), str(it.get("text") or ""), str(it.get("date") or ""), str(it.get("window") or ""), tuple(str(x) for x in (it.get("with") or ())))
            for it in (self.world.intentions() or ()) if isinstance(it, dict) and str(it.get("who") or "") in watch_who
        ))
        fp["__constraints__"] = tuple(sorted(
            (str(c.get("id") or ""), str(c.get("who") or ""), str(c.get("text") or ""), str(c.get("until_time") or ""))
            for c in (self.world.constraints(active_only=True, scene=self.home) or ()) if isinstance(c, dict) and str(c.get("who") or "") in watch_who
        ))
        sit = self.world.active_situation()
        fp["__situation__"] = (True, str(sit.get("summary") or "")) if sit else (False, "")
        m_sleeping = self.world.is_master_sleeping(flat, getattr(self, "companionship", None))
        try:
            mw = self.world.master_where(flat)
        except Exception:
            mw = None
        fp["__master_state__"] = (m_sleeping, get_scenario(self.home).zones.is_outside_place(mw.get("place"), at_home=mw.get("at_home")) if isinstance(mw, dict) else False)
        return fp

    def _commit_pending_resolved_decision(self, moment: datetime.datetime) -> None:
        """仅在 apply 真正成功落盘后，才将 ask_master 收到回话的请示标为 resolved/rejected，杜绝竞态丢单。"""
        info = getattr(self, "_pending_resolved_decision", None)
        self._pending_resolved_decision = None
        if not info:
            return
        dec_id, is_approved, choice_txt = info
        companion = getattr(self, "companionship", None)
        if companion is None or not dec_id:
            return
        for row in companion._data().get("decisions") or []:
            if row.get("id") == dec_id:
                row["status"] = "resolved" if is_approved else "rejected"
                row["choice"] = choice_txt
                row["resolved_at"] = fmt_time(self._now().replace(tzinfo=None) if callable(getattr(self, "_now", None)) else moment)
                row["fast_replied"] = True
                companion._save()
                break

    def _cancel_deferred_decision_on_abort(self) -> None:
        """补写因世界线变动放弃时，同步作废本轮暂存未发的定时 idea 请示。"""
        info = getattr(self, "_deferred_decision", None)
        self._deferred_decision = None
        if not info:
            return
        dec_id = info[0] if isinstance(info, (tuple, list)) and info else ""
        companion = getattr(self, "companionship", None)
        if companion is not None and dec_id:
            companion.safe("cancel_decision", dec_id, "补写在途世界线已变化，放弃过期排程")

    def _frames(self) -> list[dict]:
        fstore = getattr(self, "frame_store", None) or getattr(self, "pool_store", None)
        if fstore is not None:
            try:
                res = fstore.load()
                if isinstance(res, list):
                    return res
            except Exception:
                pass
        w = getattr(self, "world", None)
        if w is not None and getattr(w, "root", None) is not None:
            try:
                return FrameStore(w.root / "frames.json").load()
            except Exception:
                pass
        return default_frames()

    def _pools(self) -> list[dict]:
        return self._frames()

    def _archive(self) -> FrameArchive | None:
        arc = getattr(self, "frame_archive", None)
        if arc is not None:
            return arc
        w = getattr(self, "world", None)
        if w is not None and getattr(w, "root", None) is not None:
            try:
                arc = FrameArchive(w.root / "frame_archive.json")
                self.frame_archive = arc
                return arc
            except Exception:
                return None
        return None

    def _offered_for(self, date_text: str) -> dict:
        cur = getattr(self, "_offered_by_day", None)
        if not isinstance(cur, dict) or cur.get("date") != date_text:
            cur = {"date": date_text, "counts": {}}
            self._offered_by_day = cur
        return cur["counts"]

    def _note_offered(self, date_text: str, win_seed: dict) -> None:
        counts = self._offered_for(date_text)
        for key in ("frames", "idles"):
            val = win_seed.get(key)
            if not isinstance(val, dict):
                continue
            for bot, items in val.items():
                bucket = counts.setdefault(bot, {})
                for row in items or []:
                    iid = str(row.get("item_id") or "") if isinstance(row, dict) else str(row or "")
                    if iid:
                        bucket[iid] = int(bucket.get(iid) or 0) + 1
        tog = win_seed.get("together") or []
        if tog:
            tb = counts.setdefault("__together__", {})
            for row in tog:
                iid = str(row.get("item_id") or "") if isinstance(row, dict) else str(row or "")
                if iid:
                    tb[iid] = int(tb.get(iid) or 0) + 1

    def _draw_window_for(self, tasks: dict, now: datetime.datetime, labels: dict) -> tuple[dict | None, bool]:
        flat = now.replace(tzinfo=None)
        date_text = flat.date().isoformat()
        seeds_all = {}
        if self.seed_log is not None:
            try:
                seeds_all = self.seed_log.load() or {}
            except Exception:
                seeds_all = {}
        seed = seeds_all.get(date_text) if isinstance(seeds_all.get(date_text), dict) else None
        if seed is None and self.seed_log is not None:
            try:
                seed = init_day_seed(date_text, labels=labels, history=seeds_all, home=self.home)
                self.seed_log.save(date_text, seed)
                seeds_all = self.seed_log.load() or seeds_all
            except Exception:
                logger.warning("[super_enhance/step] 补建今日初始天象失败", exc_info=True)
        win_start = min((x["start"] for x in tasks.values() if x.get("start")), default=None) or flat
        win_end = max(win_start, flat) + datetime.timedelta(hours=self._horizon_hours())
        night = win_start.hour >= NIGHT_FROM or win_start.hour < NIGHT_UNTIL
        frames_data = self._frames()
        arc = self._archive()
        store = getattr(self, "things", None)
        shelf = None
        if store is not None:
            try:
                shelf = self._shelf_at(self._things_moment(tasks, flat))
            except Exception:
                shelf = None
        ctx = build_live_context(
            start=win_start,
            end=win_end,
            home=self.home,
            weather_of=self._weather_text_of(),
            tone=str((seed or {}).get("tone") or ""),
            world=self.world,
            store=store,
            shelf=shelf,
            money=getattr(self, "money", None),
            companion=getattr(self, "companionship", None),
            labels=labels,
            frames=frames_data,
            archive=arc,
        )
        win_seed = draw_window(
            date_text,
            start=win_start,
            labels=labels,
            frames=frames_data,
            seed=seed,
            history=seeds_all,
            world=self.world,
            archive=arc,
            ctx=ctx,
            offered=self._offered_for(date_text),
            home=self.home,
            night=night,
        )
        self._last_live_ctx = ctx
        self._last_window_seed = win_seed
        self._note_offered(date_text, win_seed)
        return win_seed, night

    # ---------- 配置 ----------

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("world_enabled", True))

    @property
    def lead_minutes(self) -> float:
        """手上那段做完前多少分钟补写下一段。"""
        try:
            value = float(self.cfg.get("step_lead_minutes", 5) or 5)
        except Exception:
            value = 5.0
        return max(1.0, min(value, 30.0))

    @property
    def window_hours(self) -> float:
        """断了很久时最多往回补多少小时。"""
        try:
            value = float(self.cfg.get("step_window_hours", 3) or 3)
        except Exception:
            value = 3.0
        return max(0.5, min(value, 12.0))

    @property
    def timeout(self) -> float:
        return self._timeout

    def _cache(self) -> dict:
        """这一次补写里只算一次的东西（种子、存货），run() 开头和拿到模型回复后各清一次。"""
        if not isinstance(self.__dict__.get("_run_cache"), dict):
            self._run_cache = {}
        return self._run_cache

    def _seed_for(self, date_text: str):
        cache = self._cache()
        if "seeds" not in cache:
            try:
                cache["seeds"] = (self.seed_log.load() or {}) if self.seed_log is not None else {}
            except Exception:
                cache["seeds"] = {}
        return cache["seeds"].get(date_text)

    def _shelf_at(self, moment: datetime.datetime):
        cache = self._cache()
        key = fmt_time(moment)
        shelves = cache.setdefault("shelves", {})
        if key not in shelves:
            store = getattr(self, "things", None)
            # 只给此刻住的这一处的和带在身上的（住处换过以后，另一处的东西补写看不到、也标不上）
            shelves[key] = store.here(store.view(moment), moment) if store is not None else None
        return shelves[key]

    @property
    def home(self) -> str:
        """她们现在住的地方（地点锚点，免得补写按人设跑回旧场景）。"""
        try:
            value = str(self.cfg.get("world_home") or "").strip()
        except Exception:
            value = ""
        return value or "穗织"

    def _arrived_line(self, now) -> str:
        """「她们现在住的地方」后面接一句：哪天搬来的、来了第几天（没换过住处就空）。"""
        try:
            text = self.world.arrived_text(self.home, now.replace(tzinfo=None))
        except Exception:
            logger.warning("[super_enhance/step] 搬来几天没拼上", exc_info=True)
            return ""
        return ("\n- " + text) if text else ""

    @property
    def world_notes(self) -> str:
        """配置里写的故事固定事实，一行一条。"""
        text = str(self.cfg.get("world_notes") or "").strip()
        lines = [x.strip().lstrip("-• ").strip() for x in text.splitlines() if x.strip()]
        if not lines:
            return ""
        return "12. 故事里的固定事实（照着写，不要写出和它冲突的事）：\n" + "\n".join("   - " + x for x in lines)

    @property
    def step_notes(self) -> str:
        """网页「世界线」页里填的补写注意事项，一行一条；只有补写的提示词会带。"""
        text = ""
        try:
            data = jsonio.load(self.world.root / "step_notes.json", {})
            text = str((data or {}).get("text") or "").strip()
        except Exception:
            text = ""
        lines = [x.strip().lstrip("-• ").strip() for x in text.splitlines() if x.strip()]
        if not lines:
            return ""
        return "【本轮人工注意事项（最高优先级，务必严格照做并落实到对应角色的 segments 中）】：\n" + "\n".join("- " + x for x in lines)

    def _weather_text_of(self):
        return weather_mod.make_weather_lookup(self.seed_log, self.home)

    def _weather_block(self, start: datetime.datetime, now: datetime.datetime) -> str:
        """这次要写的那段时间按钟点的天气 + 要提前防着的。"""
        start = min(start, now).replace(tzinfo=None)
        flat = now.replace(tzinfo=None)
        until = max(start, flat) + datetime.timedelta(hours=self._horizon_hours() + 1)
        text_of = self._weather_text_of()
        home = self.home
        lines = ["\n- 按钟点的天气（%s 到 %s）：" % (start.strftime("%H:%M"), until.strftime("%m-%d %H:%M")),
                 weather_mod.timeline_text(start, until, text_of, home)]
        try:
            th_start = weather_mod.cabin_temp_info(start, self.world, text_of, home)
            if home == "海边小镇":
                sea_t = weather_mod.sea_temp(start, home)
                sea_note = "；海湾水温约 %.1f℃（港湾不封冻）" % sea_t if sea_t is not None else ""
                lines.append(
                    "- 起步时刻（%s）船屋内外实时温度：屋外/甲板约 %.1f℃（体感 %.1f℃）%s；船舱内——%s（铁桶柴炉刚点时炉边先热，约半小时后砖炕烟道渐暖、连烧一两小时炕面暖透而角落仍微凉；停火后舱内空气与远角先凉，砖炕蓄热能留温数小时再缓降至无火室温 %.1f℃；小炭炉只做饭不通炕道）。"
                    % (start.strftime("%H:%M"), th_start["outdoor"], th_start["feels"], sea_note, th_start["zones_desc"], th_start["base_cabin"])
                )
                store = getattr(self, "things", None)
                if store is not None:
                    shelf_s = self._shelf_at(start)
                    smell_line = smell_mod.cabin_smell_text(start, store, shelf_s, self.world, home, temp_info=th_start)
                    if smell_line:
                        lines.append("- 起步时刻（%s）船舱气味：%s" % (start.strftime("%H:%M"), smell_line))
                    clutter_line = smell_mod.cabin_clutter_text(start, store, shelf_s, home)
                    if clutter_line:
                        lines.append("- 起步时刻（%s）船舱收纳实况：%s" % (start.strftime("%H:%M"), clutter_line))
                    water_line = store.water_status_text(shelf_s, start, for_step=True)
                    if water_line:
                        lines.append("- 起步时刻（%s）%s" % (start.strftime("%H:%M"), water_line))
                tide_line = tide_mod.tide_step_text(start, until, home, weather_of=text_of)
                if tide_line:
                    lines.append("- " + tide_line)
            else:
                lines.append(
                    "- 起步时刻（%s）内外实时温度：屋外约 %.1f℃（体感 %.1f℃），屋里约 %.1f℃。"
                    % (start.strftime("%H:%M"), th_start["outdoor"], th_start["feels"], th_start["cabin"])
                )
        except Exception:
            logger.warning("[super_enhance/step] 船舱实时温度没拼上", exc_info=True)
        warns = weather_mod.warnings(flat, until + datetime.timedelta(hours=3), text_of, home)
        if warns:
            lines.append("- 未来几小时显著天气变化（纯客观气象参考；仅当存货清单里确有物件摆在露天受影响时才去处理，严禁凭空变出甲板水桶或晾衣去收）：\n" + "\n".join("  - " + x for x in warns))
        lines.append("- " + WEATHER_RULE)
        try:
            power = supply_mod.step_text(start, until, text_of, home, world=self.world)
        except Exception:
            logger.warning("[super_enhance/step] 电和补给没拼上", exc_info=True)
            power = ""
        if power:
            lines.append(power)
        return "\n".join(lines)

    @staticmethod
    def _build_candidate_catalog(seed: dict, labels: dict, night: bool = False) -> dict[str, dict]:
        """为本轮框架/双人/闲着/意外/转折候选分配唯一短编号（T1/G1/I1/A1/F1）。"""
        if not isinstance(seed, dict):
            return {}
        catalog: dict[str, dict] = {}

        def _pack(c: dict, kind: str, bot: str = "", category: str = "") -> dict:
            return {
                "kind": str(c.get("kind") or kind), "text": str(c["text"]), "bot": bot,
                "frame_id": str(c.get("frame_id") or ""), "frame_name": str(c.get("frame_name") or ""),
                "item_id": str(c.get("item_id") or ""), "category": category or str(c.get("category") or ""),
                "short": bool(c.get("short")), "big": bool(c.get("big")), "wx_hint": str(c.get("wx_hint") or ""),
                "when": str(c.get("when") or ""), "link": str(c.get("link") or ""),
                "tags": list(c.get("tags") or ()), "progress_notes": list(c.get("progress_notes") or ()),
            }

        t_i = g_i = i_i = 0
        for bot, items in (seed.get("frames") if isinstance(seed.get("frames"), dict) else {}).items():
            if bot and bot not in labels:
                continue
            for c in items or ():
                if isinstance(c, dict) and c.get("text"):
                    t_i += 1
                    catalog[f"T{t_i}"] = _pack(c, "frame", str(bot or ""))
        for c in seed.get("together") or ():
            if isinstance(c, dict) and c.get("text"):
                g_i += 1
                catalog[f"G{g_i}"] = _pack(c, "together")
        i_kind = "night_idle" if night else "idle"
        for bot, items in (seed.get("idles") if isinstance(seed.get("idles"), dict) else {}).items():
            if bot not in labels:
                continue
            for c in items or ():
                if isinstance(c, dict) and c.get("text"):
                    i_i += 1
                    catalog[f"I{i_i}"] = _pack(c, i_kind, str(bot), "idle")
        if seed.get("accident") and not night:
            catalog["A1"] = {"kind": "accident", "text": str(seed["accident"]), "bot": "", "frame_id": "", "item_id": ""}
        for f_i, fi in enumerate((x for x in (seed.get("foiled") or ()) if isinstance(x, dict) and x.get("want")), 1):
            catalog[f"F{f_i}"] = {"kind": "foiled", "text": str(fi["want"]), "bot": str(fi.get("bot") or ""), "frame_id": str(fi.get("frame_id") or ""), "frame_name": str(fi.get("frame_name") or ""), "item_id": str(fi.get("item_id") or "")}
        return catalog

    @classmethod
    def _seed_text(
        cls,
        seed: dict,
        labels: dict,
        night: bool = False,
        cand_map: dict | None = None,
        frames_data: list[dict] | None = None,
        pools_data=None,
        situation: dict | None = None,
    ) -> str:
        """当天随机起点与 V2 框架候选（含短编号 [T1]/[G1]/[I1]/[A1]/[F1] 及历史进度）。"""
        if cand_map is None:
            cand_map = cls._build_candidate_catalog(seed, labels, night)

        def _fmt(code: str, m: dict) -> list[str]:
            tags = []
            if m.get("big"):
                tags.append("大活·单段≥45分钟可至3~4小时，可跨段 continue")
            elif m.get("short"):
                tags.append("短事·5~10分钟、1~2步写完")
            for k in ("when", "wx_hint"):
                v = str(m.get(k) or "").strip()
                if v:
                    tags.append(v)
            ftag = f"【{m['frame_name']}】" if str(m.get("frame_name") or "").strip() else ""
            stag = f"（{'；'.join(tags)}）" if tags else ""
            res = [f"[{code}]{ftag}{stag} {m.get('text') or ''}"]
            if m.get("progress_notes"):
                res.append("    ↳ 此前记录：" + " ｜ ".join(m["progress_notes"]) + "（接着推进或换新玩法，严禁原样重演）")
            return res

        lines = ["今天的情况（采用候选时 from 直接填短编号如 \"T1\"/\"G1\"/\"I1\"）："]
        if seed.get("weather"):
            lines.append(f"- 天气：{seed['weather']}")
        if seed.get("tone"):
            lines.append(f"- 基调：{seed['tone']}")
        moods = seed.get("moods") or {}
        if moods:
            lines.append("- 起床心情底色（随事变；写起因时照实写人/事/日期，不写「昨晚/昨天」）：" + "；".join(f"{labels.get(b) or b}：{m}" for b, m in moods.items()))

        names = [n for n in labels.values() if n]
        suppress_pool = bool(situation and situation.get("active") and str(situation.get("summary") or "").strip())
        if suppress_pool:
            st = str(situation.get("since") or "")[5:16]
            lines.append(f"- **【当前重大事态{f'（{st} 起）' if st else ''}】：{situation['summary']}**——本轮暂停冲突的日常随机插曲、豁免强采纳；推进主线之余，完全允许并鼓励在当下处境与真实家底内用 `from=\"self\"` 自由发挥新鲜有趣的生活小插曲和角色互动，没急事时也可安心写长段 `闲着`。")
        elif len(names) >= 2:
            lines.append(f"- {'和'.join(names)}平时感情很好，不无故闹别扭；若聊天/世界线真有未翻篇矛盾，顺着真实情绪写并跳过「两人一起」玩闹候选。")

        if not suppress_pool:
            action_lines: list[str] = []
            for bot, lbl in labels.items():
                bc = [(c, m) for c, m in (cand_map or {}).items() if c.startswith("T") and m.get("bot") == bot]
                if bc:
                    action_lines.append(f"  - {lbl}：")
                    for c, m in bc:
                        action_lines.extend("    " + s for s in _fmt(c, m))
            tc = [(c, m) for c, m in (cand_map or {}).items() if c.startswith("G")]
            if tc:
                action_lines.append("  - 两人一起：")
                for c, m in tc:
                    action_lines.extend("    " + s for s in _fmt(c, m))
            when_lbl = "今晚" if night else "眼下"
            if action_lines:
                lines.append(
                    f"- {when_lbl}优先采纳的活动候选（from 填短编号）：\n" + "\n".join(action_lines) + "\n"
                    "  采纳：上方候选是新鲜点子库，挑对胃口的排优先（续演要紧事用 `continue:事`，没急事直接写长段 `闲着`，也可按当下处境用 `self` 自由发挥贴地气的新鲜小插曲，只禁反复压帆布/擦炉这类空转水家务）。标了气象时段的须排在对应时段内；细节按真实库存微调，不凭空造物。"
                )
            else:
                lines.append(f"- {when_lbl}暂无额外活动候选（冷却或门禁中）：顺着日常/打算或自然闲着即可。")

            idle_rows = []
            for bot, lbl in labels.items():
                ic = [(c, m) for c, m in (cand_map or {}).items() if c.startswith("I") and m.get("bot") == bot]
                if ic:
                    idle_rows.append(f"{lbl}：" + "；".join(f"[{c}]{'（' + m['wx_hint'] + '）' if m.get('wx_hint') else ''} {m.get('text') or ''}" for c, m in ic))
            if idle_rows:
                lines.append(f"- {'今晚' if night else '今天'}闲着的样子（state=\"闲着\" 时 from 填 I 编号）：\n" + "\n".join("  - " + r for r in idle_rows))

        if seed.get("accident") and not night and not suppress_pool:
            lines.append(f"- 今天意外：[A1] {seed['accident']}（今天未写过则挑合适时段写入，from=\"A1\"，当天收场）。")
        foiled = [x for x in (seed.get("foiled") or ()) if isinstance(x, dict) and x.get("want") and x.get("why")]
        if foiled:
            lines.append("- 本轮临时小转折（可选，from=\"F编号\"，改干别的按真实家底自定）：\n" + "\n".join(
                f"  - [F{i}] {labels.get(str(x.get('bot') or '')) or x.get('bot') or '她们'}：原本想「{x['want']}」，结果{x['why']}便改干别的。"
                for i, x in enumerate(foiled, 1)
            ))
        meals = meals_text(seed.get("meals"))
        if meals:
            lines.append(meals)
        return "\n".join(lines)

    def training_id(self, value, bot: str) -> str:
        """只认在练的事的编号（或能对上的名字）；对不上就空，免得往里塞一句描述。"""
        recorder = getattr(self, "recorder", None)
        if recorder is not None:
            return recorder.training_id(value, bot)
        text = str(value or "").strip().lstrip("#＃").strip()
        return text if text.isdigit() else ""

    @staticmethod
    def _claim(keys: dict, key: str, name: str, bot: str, reserve) -> str:
        """新的一件的临时代号换成编号：这一次里同一个代号、名字也对得上的是同一件（两个人一起做的那盘菜）；
        同一个代号名字对不上（模型给两件都写了 x1），是另一件，另发一个号，这个人后面的段里这个代号指它。"""
        names = keys.setdefault(("names",), {})
        mine = (bot, key)
        if mine in keys and names.get(keys[mine]) is not None and _same_name(names[keys[mine]], name):
            return keys[mine]
        if key in keys and _same_name(names.get(keys[key]), name):
            keys[mine] = keys[key]
            return keys[key]
        new_id = reserve()
        if key in keys:
            logger.warning("[super_enhance/world] 补写给「%s」和「%s」写了同一个临时代号 %s，「%s」另发编号 %s",
                           names.get(keys[key]), name, key, name, new_id)
        else:
            keys[key] = new_id
        keys[mine] = new_id
        names[new_id] = name
        return new_id

    @staticmethod
    def _resolver(keys: dict, shelf, bot: str, cat: str = ""):
        """补写写的 id / from / into 认成编号：先认这一次里她自己发的临时代号，再认别人的，最后在清单里找；
        cat 给了（东西）就只认那一类的。认不出返回空串。"""
        def resolve(token) -> str:
            text = str(token or "").strip()
            if (bot, text) in keys:
                return keys[(bot, text)]
            if text in keys:
                return keys[text]
            item = shelf.find(text)
            if not item or (cat and str(item.get("cat") or "") != cat):
                return ""
            return str(item.get("id"))
        return resolve

    def _entity_steps(self, raws, keys: dict, shelf, bot: str = "", *, cat: str = CAT_FOOD, seg_place: str = "") -> list:
        """统一规整补写段的食物（things）与日用品（items）变动步骤：临时代号转程序编号，对不上的单步跳过。"""
        store = getattr(self, "things", None)
        if store is None or shelf is None or not isinstance(raws, list):
            return []
        is_item = cat == CAT_ITEM
        start_steps = ITEM_START_STEPS if is_item else START_STEPS
        valid_old = (ITEM_MID_STEPS + ITEM_END_STEPS) if is_item else (MID_STEPS + END_STEPS)
        reserve = (lambda: store.reserve_id(CAT_ITEM)) if is_item else store.reserve_id
        resolve = self._resolver(keys, shelf, bot, CAT_ITEM if is_item else "")

        for raw in raws:
            if not isinstance(raw, dict):
                continue
            key, name = str(raw.get("new") or "").strip(), clean_text(raw.get("name"), 30)
            w = norm_step(raw.get("what"), cat if is_item else "")
            if key and name and w in start_steps:
                if not is_item and w == "原来就有" and (norm_kind(raw.get("kind")) not in MEASURED_KINDS or had_before(shelf.values(), name) is not None):
                    continue
                self._claim(keys, key, name, bot, reserve)

        out = []
        for raw in raws:
            if not isinstance(raw, dict):
                continue
            what = norm_step(raw.get("what"), cat if is_item else "")
            key = str(raw.get("new") or "").strip()
            if key:
                name = clean_text(raw.get("name"), 30)
                if what not in start_steps or not name:
                    continue
                if not is_item:
                    kind = norm_kind(raw.get("kind"))
                    if what == "原来就有" and (kind not in MEASURED_KINDS or had_before(shelf.values(), name) is not None):
                        continue
                    step = {"new": self._claim(keys, key, name, bot, reserve), "name": name, "kind": kind, "origin": clean_text(raw.get("origin"), 60)}
                else:
                    origin = clean_text(raw.get("origin"), 60) or (clean_text(seg_place, 60) if what == "捡到" and seg_place else "")
                    step = {"new": self._claim(keys, key, name, bot, reserve), "cat": CAT_ITEM, "name": name, "kind": clean_text(raw.get("kind"), 10),
                            "look": clean_text(raw.get("look"), 60), "owner": clean_text(raw.get("owner"), 12), "inside": clean_text(raw.get("inside"), MAX_INSIDE), "origin": origin}
                    if raw.get("water_capacity_l") is not None:
                        try:
                            wcap = float(raw.get("water_capacity_l"))
                            if 2.0 <= wcap <= 500.0:
                                step["water_capacity_l"] = round(wcap, 1)
                        except (TypeError, ValueError):
                            pass
                step["from"] = [x for x in dict.fromkeys(resolve(t) for t in raw.get("from") or ()) if x]
            else:
                tid = resolve(raw.get("id"))
                if not tid or what not in valid_old:
                    continue
                step = {"id": tid}
                if is_item and raw.get("owner"):
                    step["owner"] = clean_text(raw.get("owner"), 12)
                into = resolve(raw.get("into"))
                if into and into != tid:
                    step["into"] = into
            try:
                place = checked_place(raw.get("place"), bool(key), raw.get("name") or step.get("id"))
            except Exception:
                place = ""
            if is_item:
                step.update({"what": what, "place": place, "holder": clean_text(raw.get("holder"), 12), "state": clean_text(raw.get("state"), 40), "step": step_no(raw.get("step")) or ""})
                for f in ("amount", "used", "left", "keep", "spot", "purpose"):
                    if raw.get(f) not in (None, ""):
                        step[f] = clean_text(raw[f], 30)
                conds = weathering.clean_conditions(raw.get("weather"))
                if conds:
                    step["weather"] = conds
                out.append({k: v for k, v in step.items() if v not in ("", None, [])})
            else:
                keep, spot = split_keep(raw.get("keep"), raw.get("spot"), place)
                cook = str(raw.get("cook") or "").strip().lower()
                step.update({"what": what, "left": clean_text(raw.get("left"), 20), "place": place, "keep": keep, "spot": spot,
                             "state": norm_state(raw.get("state")), "cook": cook if cook in ("boil", "fry", "steam", "roast", "cold") else "",
                             "amount": clean_text(raw.get("amount"), 20), "used": clean_text(raw.get("used"), 20), "step": step_no(raw.get("step")) or ""})
                out.append({k: v for k, v in step.items() if v not in ("", None, []) or k == "left"})
        return out

    def _thing_steps(self, raws, keys: dict, shelf, bot: str = "") -> list:
        return self._entity_steps(raws, keys, shelf, bot, cat=CAT_FOOD)

    def _item_steps(self, raws, keys: dict, shelf, bot: str = "", seg_place: str = "") -> list:
        return self._entity_steps(raws, keys, shelf, bot, cat=CAT_ITEM, seg_place=seg_place)

    def _intention_line(self, item: dict, today: datetime.date | None = None) -> str:
        """补写看到的一条打算：编号（谁，和主人一起，哪天 几点，挂了几天）：内容。"""
        who = str(item.get("who") or "")
        tags = [self.label(who) or who]
        if "master" in (item.get("with") or []):
            tags.append("和主人一起")
        when = " ".join(x for x in (str(item.get("date") or "")[5:], str(item.get("window") or "")) if x)
        if when:
            tags.append(when)
        if item.get("now_at"):
            tags.append("现在就去，%s 刚答应的" % timeutil.day_hm(item.get("now_at")))
        elif today is not None and str(item.get("who") or "") != "master":
            d_txt = str(item.get("date") or "")[:10]
            if d_txt == today.isoformat():
                tags.append("就在今天，还没做，到合适时辰务必排进 segments 办掉")
            elif d_txt and d_txt < today.isoformat():
                tags.append("原定 %s 已过期还没做，尽快补办或问主人要不要改期" % d_txt[5:])
        days = stale_days(item, today) if today is not None else 0
        if days:
            tags.append("从 %s 挂到现在 %d 天了，这次要往前推或了结（见第 12 条）" % (
                timeutil.day_hm(item.get("pushed") or item.get("created")), days))
        # 怎么说起的（记录员写在 why 里）补写要看，聊天那边不给她看
        return "- %s（%s）：%s%s" % (item.get("id"), "，".join(tags), item.get("text"), why_text(item))

    def _intent_with_master(self, intent_id: str) -> bool:
        if not intent_id:
            return False
        for item in self.world.intentions():
            if str(item.get("id")) == str(intent_id):
                return str(item.get("who") or "") == "master" or "master" in (item.get("with") or [])
        return False

    def intent_id(self, value, bot: str, with_bots: list[str] | None = None) -> str:
        """认她自己名下的打算编号；若本段与同伴同行（with 含该打算归属人）或该打算的 with 含自己，也认同伴名下那条打算编号。"""
        text = str(value or "").strip().lower()
        if not text:
            return ""
        peers = {str(x) for x in (with_bots or []) if x}
        for item in self.world.intentions():
            if str(item.get("id") or "").lower() != text:
                continue
            owner = str(item.get("who") or "")
            item_with = {str(x) for x in (item.get("with") or []) if x}
            if owner == bot or owner in peers or bot in item_with:
                return str(item.get("id"))
        return ""

    @property
    def _timeout(self) -> float:
        try:
            return float(self.cfg.get("world_llm_timeout", 120) or 120)
        except Exception:
            return 120.0

    def _resolve_provider(self):
        return llm.resolve_provider(self.context, str(self.cfg.get("llm_provider_id") or "").strip())

    # ---------- 什么时候跑 ----------


    # ---------- 什么时候补写 ----------

    def need(self, bot: str, now: datetime.datetime, ahead_minutes: float = 0.0):
        """这个人现在要不要补写；要的话返回 {mode, start, cur}，不要返回 None。

        - open：手上那段（多半是记录员记的）没定结束，要先给它定个做完的时刻；
        - next：手上那段快做完了（提前 lead 分钟，ahead_minutes 用来把快到点的人顺带进来）；
        - gap：此刻什么都没在做（断了），从断的地方补起；
        - fill：后面排好的段中间空了一截（记录员或手动撤掉了几段），把这截补上，正好接上后面那段。
        """
        flat = now.replace(tzinfo=None)
        cur = self.world.current(bot, flat)
        if cur is not None:
            end = parse_time(cur.get("end")) if cur.get("end") else None
            if end is None:
                return {"mode": "open", "start": None, "cur": cur}
            if self.world.next_after(bot, end) is not None:
                hole = self._hole(bot, end, flat, ahead_minutes)
                if hole is None and self._now_waiting(bot):
                    # 手上那段后面接着记录员记的（比如往回走）：她刚答应的事从排完的地方马上接着排
                    front = self._frontier(bot, flat)
                    if front is not None:
                        return {"mode": "after", "start": front[0], "cur": front[1]}
                return hole
            lead = datetime.timedelta(minutes=self.lead_minutes + ahead_minutes)
            # 她刚答应现在就去做的事还没排：不等手上那段快做完，马上接着排
            if flat >= end - lead or self._now_waiting(bot):
                return {"mode": "next", "start": end, "cur": cur}
            return None
        floor = flat - datetime.timedelta(hours=self.window_hours)
        last = self.world.last_activity(bot, flat)
        start = floor
        if last is not None:
            moment = parse_time(last.get("end")) or parse_time(last.get("start"))
            if moment is not None and floor < moment <= flat:
                start = moment
        later = self.world.next_after(bot, flat)
        later_start = parse_time(later.get("start")) if later is not None else None
        if later_start is not None and later_start > flat:
            # 此刻断着、后面还排着：补到后面那段开始为止
            return {"mode": "fill", "start": start, "until": later_start, "cur": None, "next": later}
        return {"mode": "gap", "start": start, "cur": None}

    def _now_waiting(self, bot: str) -> bool:
        """她有一条「现在就去」的打算，世界线上还没有段挂着它，而且记下它以后补写还没跑过：要马上补写。
        补写跑过一次就不再催（排没排进去都不催），免得一直重跑。"""
        done = parse_time(self.world.last_step())
        for item in self.world.intentions(bot):
            at = parse_time(item.get("now_at"))
            if at is None:
                continue
            created = parse_time(item.get("created")) or at
            if done is not None and done >= created:
                continue
            days = sorted({at.date().isoformat(), (at.date() + datetime.timedelta(days=1)).isoformat()})
            if not any(str(x.get("intent") or "") == str(item.get("id")) for day in days for x in self.world.entries(day, bot)):
                return True
        return False

    def hole_at(self, bot: str, after: datetime.datetime, flat: datetime.datetime):
        """after 之后排好的段中间第一个空档：(空档开始, 空档后面那段)；没有返回 None。"""
        return self.world.first_hole(bot, after, flat + datetime.timedelta(hours=FILL_LOOK_HOURS))

    def _hole(self, bot: str, after: datetime.datetime, flat: datetime.datetime, ahead_minutes: float = 0.0):
        # 空档和平常接着往下写一样：快到它开始的时候才补，不提前几个小时写
        hole = self.hole_at(bot, after, flat)
        if hole is None:
            return None
        start, later = hole
        if flat < start - datetime.timedelta(minutes=self.lead_minutes + ahead_minutes):
            return None
        return {"mode": "fill", "start": start, "until": parse_time(later.get("start")), "cur": None, "next": later}

    def next_due(self, now: datetime.datetime):
        """下一次补写大概什么时候（给网页看）；已经该补了就返回此刻。"""
        flat = now.replace(tzinfo=None)
        best = None
        for bot in self.raw_log.enabled_bots():
            if self.need(bot, flat) is not None:
                return flat
            cur = self.world.current(bot, flat)
            end = parse_time(cur.get("end")) if cur is not None and cur.get("end") else None
            if end is None:
                continue
            if self.world.next_after(bot, end) is not None:
                hole = self.hole_at(bot, end, flat)
                if hole is not None:
                    end = hole[0]
                else:
                    front = self._frontier(bot, flat)
                    if front is None:
                        continue
                    end = front[0]
            moment = end - datetime.timedelta(minutes=self.lead_minutes)
            if best is None or moment < best:
                best = moment
        return best

    def due(self, now: datetime.datetime) -> bool:
        if not self.enabled or self.running:
            return False
        flat = now.replace(tzinfo=None)
        touched = parse_time(self.world.manual_at())
        if touched is not None and 0 <= (flat - touched).total_seconds() < MANUAL_HOLD_SECONDS:
            return False
        failed = parse_time(self.world.last_step_attempt())
        done = parse_time(self.world.last_step())
        if failed is not None and (done is None or failed > done):
            if (flat - failed).total_seconds() < RETRY_SECONDS:
                return False
        return any(self.need(bot, flat) is not None for bot in self.raw_log.enabled_bots())


    # ---------- 提示词 ----------

    async def _persona_text(self, bot: str = "") -> str:
        manager = getattr(self.context, "persona_manager", None)
        if manager is None:
            return ""
        persona_id = ""  # 补写用这个机器人自己的人格（11-07 以前面板上能另指定一个，一直空着）
        try:
            persona = None
            if persona_id:
                persona = await manager.get_persona(persona_id)
                if persona is None:
                    logger.warning("[super_enhance/life] 配置的人格 %s 不存在，回退到机器人人格", persona_id)
            if persona is None:
                try:
                    persona = await manager.get_default_persona_v3(profile_umo_for_bot(bot) or None)
                except TypeError:
                    persona = await manager.get_default_persona_v3()
        except Exception as e:
            logger.warning("[super_enhance/life] 读取人格失败：%s", e)
            return ""
        if persona is None:
            return ""
        if isinstance(persona, dict):
            return str(persona.get("system_prompt") or persona.get("prompt") or "")
        return str(getattr(persona, "system_prompt", None) or getattr(persona, "prompt", "") or "")

    def _with_abilities(self, bot: str, persona: str) -> str:
        """人设后面接上「后来学会的」：人设是最初的样子，能力清单是后来的变化。"""
        if self.abilities is None:
            return persona
        try:
            text = self.abilities.render(bot)
        except Exception:
            logger.warning("[super_enhance/life] 读取能力清单失败", exc_info=True)
            return persona
        if not text:
            return persona
        return (
            (persona or "（未配置人格）")
            + "\n\n【后来的变化】下面是她在主人的训练下后来学会、或长期改变的事；"
            "和上面设定冲突时以这里为准：\n"
            + text
        )

    async def _personas(self, bots: list) -> str:
        from .view import compact_hoori_map
        blocks = []
        for bot in bots:
            raw_persona = await self._persona_text(bot)
            if raw_persona and self.home == "海边小镇":
                raw_persona = compact_hoori_map(raw_persona)
            text = self._with_abilities(bot, raw_persona)
            blocks.append("### key = %s\n%s" % (bot, text or "（未配置人格）"))
        return "\n\n".join(blocks)


    def _routine_block(self, bots: list, now: datetime.datetime) -> str:
        """不再注入固定的精确起床/入睡分钟和三餐死时段，仅保留今日已吃正餐防重吃摘要。"""
        meal_done = self._today_meals_summary(bots, now.replace(tzinfo=None))
        return meal_done.strip() if meal_done else ""

    @staticmethod
    def _meal_slot_of(dt: datetime.datetime) -> str:
        hm = dt.hour * 60 + dt.minute
        if hm >= 21 * 60 + 30 or hm < 4 * 60:
            return "夜宵"
        if hm < 10 * 60 + 30:
            return "早饭"
        if hm < 15 * 60 + 30:
            return "午饭"
        return "晚饭"

    def _today_meals_by_bot(self, bots: list, flat: datetime.datetime) -> dict[str, list[tuple[str, datetime.datetime, datetime.datetime, str]]]:
        """统计今日各 bot 已发生/已排好的正餐（meal=True 且非 real_stop）。"""
        today = flat.date().isoformat()
        res: dict[str, list[tuple[str, datetime.datetime, datetime.datetime, str]]] = {}
        for bot in bots:
            rows = []
            for item in self.world.entries(today, bot):
                if is_event(item) or real_stop(item) or item.get("meal") is not True:
                    continue
                st = parse_time(item.get("start"))
                if st is None:
                    continue
                en = parse_time(item.get("end")) or st
                rows.append((self._meal_slot_of(st), st, en, clean_text(item.get("doing"), 30)))
            rows.sort(key=lambda x: x[1])
            if rows:
                res[bot] = rows
        return res

    def _today_meals_summary(self, bots: list, flat: datetime.datetime) -> str:
        by_bot = self._today_meals_by_bot(bots, flat)
        if not by_bot:
            return ""
        parts = []
        for bot in bots:
            rows = by_bot.get(bot)
            if not rows:
                continue
            desc = "、".join("%s(%s–%s)" % (slot, fmt_time(st)[11:16], fmt_time(en)[11:16]) for slot, st, en, _ in rows)
            parts.append("%s：%s" % (self.label(bot) or bot, desc))
        if not parts:
            return ""
        return (
            "- 今日已吃/已排正餐（已吃过的正餐严禁重吃！若主人后来才醒或另点菜，只给主人做/陪坐，她们自己不再标 meal=true 重吃第二顿）："
            + "；".join(parts)
        )


    def _promise_lines(self, now: datetime.datetime) -> list:
        book = getattr(self, "promises", None)
        if book is None:
            return []
        today = now.date().isoformat()
        tomorrow = (now.date() + datetime.timedelta(days=1)).isoformat()
        out = []
        try:
            for item in book.items():
                if str(item.get("status")) != "open" or str(item.get("date") or "") not in (today, tomorrow):
                    continue
                names = "、".join(self.label(b) or b for b in (item.get("bots") or []))
                out.append("- %s %s %s：%s%s" % (
                    item.get("date"), item.get("time") or "（没定钟点）", names, item.get("what"),
                    "（和%s）" % item["with"] if item.get("with") else "",
                ))
        except Exception:
            pass
        return out

    def _apply_stop_results(self, raw, date_text: str) -> None:
        """补写给被打断的事写的「后来怎么样了」：存进那段的 stop_result，给她看成「（结果：……）」。"""
        if not isinstance(raw, dict):
            return
        entries = {str(x.get("id")): x for x in self.world.entries(date_text)}
        for entry_id, text in raw.items():
            entry = entries.get(str(entry_id).strip())
            text = clean_text(text, 80)
            if entry is None or not text or not real_stop(entry) or entry.get("stop_result"):
                continue
            self.world.update(date_text, str(entry.get("id")), stop_result=text)
            logger.info("[super_enhance/world] 被打断的 %s「%s」后来：%s", entry.get("id"), clean_text(entry.get("doing"), 20), text)

    def _intent_moves(self, raw, tasks: dict, flat: datetime.datetime) -> dict:
        """补写给挂太久的打算写的「后来怎样」：只认这次要写的人、标着挂太久的那几条。
        返回 {编号: {"done": bool, "text", "date", "window"}}；落库在 _apply_intent_moves（段排完以后）。"""
        if not isinstance(raw, dict):
            return {}
        stale = {str(x.get("id")): x for x in self.world.intentions()
                 if str(x.get("who")) in tasks and stale_days(x, flat.date())}
        out = {}
        for key, move in raw.items():
            item = stale.get(str(key).strip().lower()) or stale.get(str(key).strip())
            if item is None or not isinstance(move, dict):
                continue
            done = move.get("done") is True or str(move.get("done")).strip().lower() == "true"
            day = str(move.get("date") or "").strip()[:10]
            out[str(item.get("id"))] = {"done": done, "text": clean_text(move.get("text"), 300),
                                        "date": day if len(day) == 10 and day[4] == "-" else "",
                                        "window": clean_text(move.get("window"), 60)}
        return out

    def _apply_intent_moves(self, moves: dict, written: dict, flat: datetime.datetime) -> None:
        """挂太久的打算落库：做完 / 放下了的，有段挂着它就等那段做完照常撤（proactive 里），没段挂着就现在撤；
        往前推了的改写内容、记下这次推过（pushed），从这天起重新算挂了几天。
        没写 intent_moves、可这次有段挂着它的，也算推过，免得下回又催。"""
        carried = {str(x.get("intent")) for rows in written.values() for x in rows if x.get("intent")}
        for intent_id, move in moves.items():
            if move["done"]:
                if intent_id not in carried and self.world.drop_intention(intent_id):
                    logger.info("[super_enhance/world] 补写了结了挂太久的打算 %s，撤掉", intent_id)
                elif intent_id in carried:
                    self.world.update_intention(intent_id, {"pushed": fmt_time(flat)})
                continue
            patch = {"pushed": fmt_time(flat)}
            if move["text"]:
                patch["text"] = move["text"]
            if move["window"]:
                patch["window"] = move["window"]
            if move["date"]:
                patch["date"] = move["date"]
            self.world.update_intention(intent_id, patch)
            logger.info("[super_enhance/world] 补写把挂太久的打算 %s 往前推了：%s", intent_id, move["text"] or "（内容没改）")
        for item in self.world.intentions():
            if str(item.get("id")) in carried and str(item.get("id")) not in moves and stale_days(item, flat.date()):
                self.world.update_intention(str(item.get("id")), {"pushed": fmt_time(flat)})

    @staticmethod
    def _things_moment(tasks: dict | None, flat: datetime.datetime) -> datetime.datetime:
        """回补过去时从最早的补写起点取库存；提前预排未来（start > flat）时推进到最晚接续起点，
        让前序已排好但尚未到点的收钱/入库/出锅先落地，避免跨批重复记账或误扣已用完生料。"""
        starts = [
            x.get("start").replace(tzinfo=None)
            for x in (tasks or {}).values()
            if isinstance(x, dict) and isinstance(x.get("start"), datetime.datetime)
        ]
        if not starts:
            return flat
        future_starts = [s for s in starts if s > flat]
        if future_starts:
            return max(future_starts)
        return min([flat] + starts)

    def _history_blocks(
        self,
        bots: list,
        flat: datetime.datetime,
        date_offsets: tuple[int, ...] = (1, 0),
        detail_cutoff: datetime.datetime | None = None,
        since_dt: datetime.datetime | None = None,
    ) -> list[str]:
        from .view import _clip_tail, merge_close
        if getattr(self, "things", None) is not None:
            self.things.view(flat)
        cutoff = detail_cutoff if detail_cutoff is not None else (flat - datetime.timedelta(hours=3, minutes=30))
        win_start = since_dt.replace(tzinfo=None) if isinstance(since_dt, datetime.datetime) else None
        if win_start is not None:
            day_span = max(0, (flat.date() - win_start.date()).days)
            offsets: tuple[int, ...] = tuple(range(day_span, -1, -1))
        else:
            offsets = date_offsets

        def _in_window(st: datetime.datetime | None, ended: datetime.datetime | None) -> bool:
            if st is None or st > flat:
                return False
            if win_start is None:
                return True
            if ended is not None:
                return ended > win_start
            return st >= win_start

        blocks = []
        for off in offsets:
            dt_str = (flat.date() - datetime.timedelta(days=off)).isoformat()
            lines = []
            for bot in bots:
                raw_es = [
                    x for x in self.world.entries(dt_str, bot)
                    if _in_window(
                        parse_time(x.get("start")),
                        parse_time(x.get("end") or x.get("_eff_end")) if (x.get("end") or x.get("_eff_end")) else None,
                    )
                ]
                entries = merge_close(raw_es) if (win_start is None and off >= 1) else raw_es
                for idx_e, item in enumerate(entries):
                    if is_event(item):
                        desc = item.get("doing") or item.get("place") or ""
                        clip_evt = (win_start is None and off >= 1) or ((parse_time(item.get("start")) or flat) <= cutoff)
                        lines.append(f"- {self.label(bot) or bot} {timeutil.day_hm(item.get('start'))}（顺带的事）{_clip_tail(desc, 64) if clip_evt else desc}")
                        continue
                    eff_end = item.get("end") or item.get("_eff_end") or ""
                    ended = parse_time(eff_end) if eff_end else None
                    is_old = (win_start is None and off >= 1) or (ended is not None and ended <= cutoff)
                    if is_old and item.get("idle") and not item.get("asked"):
                        continue
                    if win_start is None and off >= 1 and not is_sleep(item) and not item.get("asked"):
                        orig_k = str((item.get("origin") if isinstance(item.get("origin"), dict) else {}).get("kind") or "")
                        nxt_cont = idx_e + 1 < len(entries) and isinstance(entries[idx_e + 1].get("origin"), dict) and str(entries[idx_e + 1]["origin"].get("kind") or "") == "continue"
                        keep_imp = bool(item.get("things") or item.get("items") or item.get("money") or item.get("intent") or item.get("training") or orig_k in ("accident", "mood") or "master" in [str(x) for x in (item.get("with") or ())] or item.get("send_msg") or nxt_cont)
                        if orig_k in DRAWN_ORIGIN_KINDS and not keep_imp:
                            continue
                    body = event_text_at(item, flat)
                    if is_old:
                        body = _clip_tail(body, 96)
                    m_txt = mood_text(item) if ((not is_old) and ended is not None and ended <= flat) else ""
                    lines.append(f"- {self.label(bot) or bot} {timeutil.span_text(item.get('start'), eff_end, date_prefix=off == 0, ongoing='~…')} {body}{m_txt}")
            for item in self.world.entries(dt_str, "master"):
                m_st = parse_time(item.get("start"))
                m_end = parse_time(item.get("end")) if item.get("end") else None
                if _in_window(m_st, m_end):
                    ds = item.get("doing") or ""
                    lines.append(f"- 主人 {timeutil.day_hm(item.get('start'))} {item.get('place') or ''}（{self._master_with_tag(item, ds)}{ds}）")
            if lines:
                if win_start is not None:
                    hdr = f"【{dt_str} 最近 {HISTORY_WINDOW_HOURS} 小时已经发生的】" if off == 0 else f"【{dt_str} {win_start.strftime('%H:%M')} 起（最近 {HISTORY_WINDOW_HOURS} 小时内）】"
                else:
                    hdr = f"【{dt_str} 已经发生的（仅作连续性承接，今晚按今晚处境排）】" if off > 0 else f"【{dt_str} 已经发生的】"
                blocks.append(hdr + "\n" + "\n".join(lines))
        return blocks

    def _master_with_tag(self, item: dict, text: str = "") -> str:
        if str(item.get("who") or "") != "master":
            return ""
        partners = list(dict.fromkeys(self.label(str(x).strip()) or str(x).strip() for x in (item.get("with") or ()) if str(x or "").strip() not in ("", "master")))
        body = str(text or "")
        return f"与{'、'.join(partners)}：" if (partners and not all(nm in body for nm in partners)) else ""

    def _today_proactive_block(self, now_or_bots, flat: datetime.datetime | None = None) -> str:
        """今天 04:00 起已发过的主动消息（含主人是否已回）+ 已排待发节点。"""
        if flat is None:
            flat = (now_or_bots if isinstance(now_or_bots, datetime.datetime) else self._now()).replace(tzinfo=None)
            bots = list(self.raw_log.enabled_bots()) if self.raw_log is not None else []
        else:
            bots, flat = list(now_or_bots or ()), flat.replace(tzinfo=None)
        anchor_day = flat.date() - datetime.timedelta(days=1) if flat.hour < 4 else flat.date()
        cutoff = datetime.datetime.combine(anchor_day, datetime.time(4, 0))
        tz = self._now().tzinfo or timeutil.timezone(self.cfg, self.context, "Asia/Shanghai")
        cutoff_ts = cutoff.replace(tzinfo=tz).timestamp() if tz else cutoff.timestamp()
        sent_lines, upcoming_lines = [], []
        if self.raw_log is not None:
            by_umo: dict[str, list[dict]] = {}
            for day in sorted({anchor_day.isoformat(), flat.date().isoformat()}):
                try:
                    for row in self.raw_log.read_day(day) or ():
                        if isinstance(row, dict) and row.get("umo"):
                            by_umo.setdefault(str(row["umo"]), []).append(row)
                except Exception:
                    continue
            hits = []
            for umo, rows in by_umo.items():
                bot = bot_of_umo(umo)
                if bot not in bots:
                    continue
                rows.sort(key=lambda x: float(x.get("ts") or 0))
                for idx, row in enumerate(rows):
                    ts = float(row.get("ts") or 0)
                    if ts < cutoff_ts or row.get("role") != "assistant" or row.get("src") != "proactive":
                        continue
                    nxt_p = next((float(r.get("ts") or 0) for r in rows[idx + 1:] if r.get("role") == "assistant" and r.get("src") == "proactive"), float("inf"))
                    replied = any(r.get("role") == "user" and ts < float(r.get("ts") or 0) <= nxt_p for r in rows[idx + 1:])
                    hm = str(row.get("time") or "")[-5:] or datetime.datetime.fromtimestamp(ts, tz).strftime("%H:%M")
                    hits.append((ts, f"- {self.label(bot) or bot} {hm}：「{clean_text(row.get('text'), 70)}」（{'主人已回' if replied else '主人未回'}）"))
            sent_lines = [line for _, line in sorted(hits, key=lambda x: x[0])[-16:]]
        for bot in bots:
            fired = self.world.fired_msgs(bot) if hasattr(self.world, "fired_msgs") else set()
            for off in (0, 1):
                day = (flat.date() + datetime.timedelta(days=off)).isoformat()
                for item in self.world.entries(day, bot):
                    if not item.get("send_msg") or real_stop(item):
                        continue
                    at_tag = str(item.get("msg_at") or "end")
                    if f"{day}/{item.get('id')}:{at_tag}" in fired:
                        continue
                    trig = _trigger_time_of(item)
                    if trig is not None and trig >= flat - datetime.timedelta(minutes=5):
                        upcoming_lines.append(f"- [已排待发] {self.label(bot) or bot} {timeutil.day_hm(fmt_time(trig))}（{'段头' if at_tag == 'start' else '段尾'}）：{clean_text(item.get('msg_purpose') or item.get('doing'), 80)}")
        if not sent_lines and not upcoming_lines:
            return "今天已发过的主动消息：今天 04:00 以来还没主动发过消息。"
        return "\n".join(["今天已发过的主动消息（避免重复说同一件事；连发多条未回则少发非固定节点）：", *sent_lines, *upcoming_lines])

    def _context_blocks_split(self, bots: list, now: datetime.datetime, tasks: dict | None = None) -> tuple[str, str]:
        """按动静分层返回（慢变库存与打算, 最近 6 小时历史与即时现场），稳命中前缀缓存。"""
        flat = now.replace(tzinfo=None)
        ref_moment = self._things_moment(tasks, flat)
        detail_cutoff = ref_moment - datetime.timedelta(hours=3, minutes=30)
        history_since = flat - datetime.timedelta(hours=HISTORY_WINDOW_HOURS)
        slow: list[str] = []
        live: list[str] = []

        constraints = self.world.constraints(active_only=True, scene=self.home)
        if constraints:
            slow.append("生效中的约束：\n" + "\n".join(f"- {x.get('id')}（{x.get('who')}，{x.get('since')} 起）：{x.get('text')}" for x in constraints))

        store, shelf, living_nudges = getattr(self, "things", None), None, ""
        if store is not None:
            try:
                when = "此刻" if ref_moment <= flat else f"到 {timeutil.day_hm(ref_moment)}"
                shelf = self._shelf_at(ref_moment)
                slow.append(f"家里的吃的（{when}；每件前面是编号）：\n" + store.food_list(ref_moment, shelf, self.label))
                slow.append(f"家里的东西（吃的以外，{when}；每件前面是编号）：\n" + store.item_list(ref_moment, shelf, self.label))
                for fn in ("charcoal_summary", "cooking_staple_alert"):
                    line = getattr(store, fn)(ref_moment, shelf) if hasattr(store, fn) else ""
                    if line:
                        slow.append(line)
                living_nudges = self._seaside_living_nudges(tasks, flat, shelf)
            except Exception:
                logger.warning("[super_enhance/world] 补写算家里的吃的失败", exc_info=True)

        money_book = getattr(self, "money", None)
        if money_book is not None and self.home == "海边小镇":
            try:
                money_book.archive_settled(flat, self.world)
                slow.append(money_book.step_block(ref_moment, self.world))
            except Exception:
                logger.warning("[super_enhance/money] 补写拼账面失败", exc_info=True)

        promises = self._promise_lines(flat)
        if promises:
            slow.append("还没做的约定：\n" + "\n".join(promises))
        book = getattr(self, "trainings", None)
        if book is not None:
            try:
                for it in book.items():
                    if str(it.get("status")) == "open":
                        slow.append(f"在练的事 #{it.get('id')}（{it.get('bot')}）：{it.get('what')}；段里在练它就把 training 填成 #{it.get('id')}")
            except Exception:
                pass
        intentions = [x for x in self.world.intentions() if str(x.get("who")) != "master"]
        if intentions:
            slow.append("各自的打算：\n" + "\n".join(self._intention_line(x, flat.date()) for x in intentions))
        plans = self.world.intentions("master")
        if plans:
            slow.append("主人说过他要做的事（和她们一起/要她们做的照着排，未说定先 ask_master）：\n" + "\n".join(
                f"- {str(x.get('date') or '')[5:] or '日子没说'} {x.get('window') or ''}：{x.get('text')}{why_text(x)}" for x in plans
            ))

        companion = getattr(self, "companionship", None)
        today_text = flat.date().isoformat()
        if companion is not None:
            pend_decs = companion.safe("pending_decisions", flat, default=[]) or []
            if pend_decs:
                slow.append("【待当家主人拍板（同 topic 未回前保持挂起，不同 topic 互不阻塞）】：\n" + "\n".join(
                    format_decision_line(d, label_fn=self.label) for d in pend_decs
                ))
            for fn, title, verb, lim in (
                ("recent_resolved_decisions", "【近期主人已拍板定准的事（照办，勿重问）】", "已定", 4),
                ("recent_cancelled_decisions", "【近期主人已说算了/不做的事（勿执行勿重问）】", "已取消", 4),
            ):
                rows = companion.safe(fn, flat, default=[]) or []
                if rows:
                    slow.append(f"{title}：\n" + "\n".join(
                        "- %s（%s，%s%s）：%s → %s：%s" % (
                            d.get("id"), self.label(d.get("bot")) or d.get("bot"),
                            d.get("resolved_at") or d.get("created") or "",
                            f"，对应打算 {d['intent']}" if d.get("intent") else "",
                            clean_text(d.get("question"), 100), verb, clean_text(d.get("choice"), 100),
                        )
                        for d in rows[-lim:]
                    ))
            lapsed = companion.safe("recent_lapsed_decisions", flat, default=[]) or []
            if lapsed:
                slow.append("【超 24 小时未回的旧请示（不阻塞他题，但未准许前仍勿擅自拍板）】：\n" + "\n".join(
                    f"- {d.get('id')} [{normalize_decision_topic(d.get('topic'))}]：{clean_text(d.get('question'), 100)}" for d in lapsed[-3:]
                ))

        if living_nudges:
            live.append(living_nudges)
        if companion is not None:
            seen_owner: set[str] = set()
            for bot in bots:
                oline = companion.safe("owner_state_text", bot, flat, default="")
                inc = bool(oline and oline not in seen_owner)
                if oline:
                    seen_owner.add(oline)
                txt = companion.safe("render", bot, flat, include_owner_state=inc, default="")
                if txt:
                    live.append(f"{self.label(bot) or bot}：\n{txt}")

        live.extend(self._history_blocks(bots, flat, detail_cutoff=detail_cutoff, since_dt=history_since))
        pt = self._today_proactive_block(bots, flat)
        if pt:
            live.append(pt)
        stops = [
            f"- {it.get('id')} {self.label(b) or b} {timeutil.span_text(it.get('start'), it.get('end'), date_prefix=True)} {doing_text(it)}"
            for b in bots for it in self.world.entries(today_text, b)
            if (parse_time(it.get("end")) or datetime.datetime.max) <= flat and real_stop(it) and not it.get("stop_result")
        ]
        if stops:
            live.append("被打断、还没交代后来怎么样的事（最前面是编号）：\n" + "\n".join(stops))

        now_lines = []
        for bot in bots:
            cur = self.world.current(bot, flat)
            if cur is None:
                now_lines.append(f"- {self.label(bot) or bot}：这会儿没有记录")
                continue
            pct = None if cur.get("idle") else progress_of(cur, flat)
            desc = f"{cur.get('place') or ''} {cur.get('doing') or ''}（{'闲着' if cur.get('idle') else '睡着'}）" if (cur.get("idle") or is_sleep(cur)) else (event_text_at(cur, flat) or f"{cur.get('place') or ''} {cur.get('doing') or ''}")
            end_tag = f"，预计 {timeutil.day_hm(cur.get('end'))} 做完" if cur.get("end") else "，还没定什么时候做完"
            pct_tag = f"，做了 {pct}%" if pct is not None else ""
            now_lines.append(f"- {self.label(bot) or bot}：{desc.strip()}（{timeutil.day_hm(cur.get('start'))} 起{end_tag}{pct_tag}）")
        live.append("她们此刻手上的事：\n" + "\n".join(now_lines))

        planned = []
        for bot in bots:
            info = (tasks or {}).get(bot)
            if info is not None and info.get("mode") != "after":
                continue
            upto = info["start"] if info is not None else None
            for off in (0, 1):
                for it in self.world.entries((flat.date() + datetime.timedelta(days=off)).isoformat(), bot):
                    st = parse_time(it.get("start"))
                    if st is None or st <= flat or is_event(it) or (upto is not None and st >= upto):
                        continue
                    en = parse_time(it.get("end")) or flat
                    wtag = f"（和{'、'.join('主人' if x == 'master' else (self.label(x) or x) for x in it['with'])}）" if it.get("with") else ""
                    planned.append(f"- {self.label(bot) or bot} {timeutil.span_text(it.get('start'), it.get('end'), date_prefix=True, ongoing='~…')} {it.get('place') or ''} {event_text_at(it, en)}{wtag}{self._entry_ops_brief(it)}")
        if planned:
            live.append("已经排好、这次不改的：\n" + "\n".join(planned))

        # 主人动向与睡眠提醒
        trail = [x for back in (1, 0) for x in self.world.master_trail((flat.date() - datetime.timedelta(days=back)).isoformat()) if not real_stop(x) and (parse_time(x.get("start")) or datetime.datetime.max) <= flat]
        try:
            m_where = self.world.master_where(flat)
        except Exception:
            m_where = None
        master_latest = m_where if m_where is not None else (trail[-1] if trail else None)
        master_sleeping = self.world.is_master_sleeping(flat, companion)
        where = next((x for x in reversed(trail) if str(x.get("place") or "").strip() and not x.get("synthetic")), None)
        sleep_room, table_spot = ("船舱", "船舱矮桌") if self.home == "海边小镇" else ("卧房", "堂屋矮桌")
        sleep_tail = ""
        if master_sleeping:
            loc_src = master_latest if (isinstance(master_latest, dict) and str(master_latest.get("place") or "").strip()) else where
            loc_place = str((loc_src or {}).get("place") or "").strip()
            if loc_place and get_scenario(self.home).zones.is_outside_place(loc_place, at_home=(loc_src or {}).get("at_home")):
                sleep_tail = f"\n【主人正在{loc_place}歇着/睡着】未醒前严禁 with 写 master、严禁当成已回{sleep_room}。"
            else:
                sleep_tail = f"\n【主人正在{sleep_room}睡觉】未醒前严禁 with 写 master、严禁在舱内/头顶甲板弄大动静；两人外出须留字条在{table_spot}。"
        if master_latest:
            if master_latest.get("synthetic"):
                live.append(f"主人最近动向（仅参考，勿改写）：{str(master_latest.get('start'))[5:16]} 回到{master_latest.get('place') or '住处'}（随她们到家推定）；之后未再说过在哪{sleep_tail}")
            else:
                owner = str(master_latest.get("who") or "")
                dc = clean_text(master_latest.get("doing"), 80) if master_latest.get("doing") else ""
                wt = self._master_with_tag(master_latest, dc) if owner == "master" else ""
                tail_w = f"；最后说到他在：{str(where.get('start'))[5:16]} {where.get('place')}" if where else f"；{(flat.date() - datetime.timedelta(days=1)).isoformat()[5:]} 以来未说过在哪"
                live.append(f"主人最近动向（仅参考，勿改写）：{str(master_latest.get('start'))[5:16]} {f'和{self.label(owner) or owner}一起，' if owner != 'master' else ''}{master_latest.get('place') or ''}{'，' + wt + dc if (wt or dc) else ''}{tail_w}{sleep_tail}")
        elif sleep_tail:
            live.append("主人最近动向（仅参考，勿改写）：" + sleep_tail.lstrip("\n"))

        # 当家人参与提示
        if companion is not None and not master_sleeping and 8 <= flat.hour <= 22:
            pend_topics = {normalize_decision_topic(d.get("topic")) for d in (companion.safe("pending_decisions", flat, default=[]) or ())}
            asked_by = {t: int(companion.safe("today_ask_count", flat, topic=t, default=0) or 0) for t in DECISION_TOPICS}
            total_asked = sum(asked_by.values())
            if total_asked < GLOBAL_DAILY_ASK_LIMIT:
                lctx = getattr(self, "_last_live_ctx", None) or {}
                sealed_cnt = int(lctx["sealed_loot_count"]) if "sealed_loot_count" in lctx else (
                    sum(1 for it in store._local_items(shelf.values(), ref_moment) if is_ended(it) is None and cat_of(it) == CAT_ITEM and is_sealed(it))
                    if (store is not None and shelf is not None) else 0
                )
                cand_tags = {str(tg) for cm in (getattr(self, "_last_cand_map", None) or {}).values() if isinstance(cm, dict) for tg in (cm.get("tags") or ()) if tg}
                days_salv = lctx.get("days_since_salvage")
                dive_ok = bool(lctx.get("has_weather") and int(lctx.get("max_wind") or 0) <= 4 and int(lctx.get("max_fog") or 0) < 2 and float(lctx.get("max_rain") or 0.0) < 8.0 and (lctx.get("sea_temp") is None or float(lctx["sea_temp"]) >= 4.0) and 6 <= flat.hour < 18)
                hints = []
                if not lctx.get("has_winter_gear") and "winter_gear" not in pend_topics and asked_by["winter_gear"] < topic_ask_limit("winter_gear"):
                    hints.append("`winter_gear`「置办过冬大件打听到了行情」")
                if "captain_salvage_order" in cand_tags and "salvage_order" not in pend_topics and asked_by["salvage_order"] < topic_ask_limit("salvage_order"):
                    hints.append("`salvage_order`「接外人打捞单/超限卖货」")
                if ("captain_dive_outing" in cand_tags or (days_salv is not None and float(days_salv) >= 3 and dive_ok)) and "dive_outing" not in pend_topics and asked_by["dive_outing"] < topic_ask_limit("dive_outing"):
                    hints.append("`dive_outing`「开小潜艇/约深潜出海」")
                if sealed_cnt > 0 and "sealed_loot" not in pend_topics and asked_by["sealed_loot"] < topic_ask_limit("sealed_loot"):
                    hints.append(f"`sealed_loot`「有 {sealed_cnt} 件封口旧物待喊主人一起拆」")
                if flat.hour in (10, 11, 16, 17) and "meal" not in pend_topics and asked_by["meal"] < topic_ask_limit("meal"):
                    slot_now = "午饭" if flat.hour in (10, 11) else "晚饭"
                    meals_now = self._today_meals_by_bot(bots, flat)
                    both_ate = bool(bots) and all(any(sl == slot_now for sl, *_ in meals_now.get(b, ())) for b in bots)
                    decs_done = (companion.safe("recent_resolved_decisions", flat, default=[]) or []) + (companion.safe("recent_cancelled_decisions", flat, default=[]) or [])
                    slot_decided = any(normalize_decision_topic(d.get("topic")) == "meal" and str(d.get("resolved_at") or d.get("created") or "")[:10] == today_text and self._idea_meal_slot(d, parse_time(d.get("asked_at") or d.get("created")) or flat)[1] == slot_now for d in decs_done)
                    if not both_ate and not slot_decided:
                        dseed = self._seed_for(today_text) if self.seed_log is not None else None
                        dishes = (((dseed or {}).get("meals") or {}).get("menu") or {}).get(slot_now) if isinstance(dseed, dict) else None
                        dstr = f"带着今日菜单【{'、'.join(str(x) for x in dishes if x)}】" if dishes else ""
                        hints.append(f"`meal`「快到{slot_now}点了，想{dstr}问主人吃不吃」")
                if hints:
                    bnote = f"（挂起未回：{('、'.join(sorted(pend_topics)))}，勿重问）" if pend_topics else ""
                    live.append(f"【当家人参与提示】主人醒着，今日已请示 {total_asked}/{GLOBAL_DAILY_ASK_LIMIT} 次{bnote}——若遇到新事：{'、'.join(hints)}，可填顶层 ask_master(kind=\"decision\", topic=...)，已定过主意的勿重问。")
        return "\n\n".join(slow), "\n\n".join(live)

    def _context_block(self, bots: list, now: datetime.datetime, tasks: dict | None = None) -> str:
        slow, live = self._context_blocks_split(bots, now, tasks)
        return "\n\n".join(x for x in (slow, live) if x)

    def _task_block(self, tasks: dict) -> str:
        lines = []
        for bot, info in tasks.items():
            name = "%s（%s）" % (self.label(bot) or bot, bot)
            cur = info.get("cur") or {}
            if info["mode"] == "open":
                lines.append(
                    "- %s：手上「%s」（%s 起）还没定什么时候做完。先在 end_current 里给它定一个做完的时刻"
                    "（不早于此刻之后五分钟），再从那个时刻往下写。%s"
                    % (name, clean_text(cur.get("doing") or cur.get("place"), 60), timeutil.day_hm(cur.get("start")),
                       self._where(cur))
                )
            elif info["mode"] == "fill":
                later = info.get("next") or {}
                place = clean_text(later.get("place") or "", 40)
                lines.append(
                    "- %s：%s 到 %s 这一截空着（原来排的撤掉了），把它补上：从 %s 开始写，最后一段在 %s 结束，"
                    "接上后面已经排好的「%s」（%s 起%s，这段不改）。%s"
                    % (name, timeutil.day_hm(info["start"]), timeutil.day_hm(info["until"]), fmt_time(info["start"]),
                       fmt_time(info["until"]), clean_text(later.get("doing") or later.get("place"), 60),
                       timeutil.day_hm(info["until"]), "，在%s" % place if place else "",
                       self._where(self.world.last_activity(bot, info["start"] - datetime.timedelta(minutes=1)), "空着之前那段"))
                )
            elif info["mode"] == "after":
                lines.append(
                    "- %s：已经排到 %s（最后一段「%s」），从 %s 开始往下写；在那之前排好的不改。%s"
                    % (name, timeutil.day_hm(info["start"]), clean_text(cur.get("doing") or cur.get("place"), 60),
                       fmt_time(info["start"]), self._where(cur))
                )
            elif info["mode"] == "next":
                lines.append(
                    "- %s：手上「%s」%s 做完，从 %s 开始往下写。%s"
                    % (name, clean_text(cur.get("doing") or cur.get("place"), 60),
                       timeutil.day_hm(info["start"]), fmt_time(info["start"]), self._where(cur))
                )
            else:
                last = self.world.last_activity(bot, info["start"])
                lines.append(
                    "- %s：%s 之后没有记录。从 %s 开始写（已经过去的那部分照常补上），一直写到此刻之后。%s"
                    % (name, fmt_time(info["start"]), fmt_time(info["start"]), self._where(last))
                )
        return "\n".join(lines)

    def _master_task_line(self, tasks: dict, flat: datetime.datetime) -> str:
        """ALLOW_STEP_MASTER_ACTING 开启且主人清醒时，给出 segments.master 的衔接起点与落点提示。"""
        starts = [x["start"] for x in tasks.values() if isinstance(x, dict) and x.get("start")]
        base_start = min(starts) if starts else flat
        if isinstance(base_start, datetime.datetime) and base_start.tzinfo is not None:
            base_start = base_start.replace(tzinfo=None)
        m_start = base_start
        front = self._frontier("master", flat)
        if front is not None:
            edge, last = front
            if edge is not None and edge > m_start:
                m_start = edge
            where_txt = f"上一段（{clean_text(last.get('doing') or last.get('place'), 40)}）结束时在：{clean_text(last.get('place'), 30) or '船屋·船舱'}。"
        else:
            last = self.world.last_activity("master", m_start)
            if last is not None:
                en = parse_time(last.get("end")) if last.get("end") else None
                if en is not None and en > m_start:
                    m_start = en
                where_txt = f"上一条记录在：{clean_text(last.get('place'), 30) or '船屋·船舱'}。"
            else:
                where_txt = ""
        return (
            "- 主人（key = master，清醒可排）：在 `segments.master` 从 %s 开始往后排清醒时的自然活动段（写到本次截止时刻左右，与女孩 `with` 含 `master` 的段起止对齐；严禁排睡觉，不填 `send_msg`/`outfit`/`mood`/`things`/`items`/`money`）。%s"
            % (fmt_time(m_start), where_txt)
        )

    @staticmethod
    def _entry_ops_brief(entry: dict) -> str:
        """把前序段已落盘的 things/money 变动拼成短摘要，防止跨批续写重复入库或重复记账。"""
        if not isinstance(entry, dict):
            return ""
        parts = []
        th = [t for t in (entry.get("things") or []) if isinstance(t, dict)]
        if th:
            t_desc = []
            for t in th[:5]:
                w = str(t.get("what") or "").strip()
                tgt = str(t.get("new") or t.get("id") or "").strip()
                nm = str(t.get("name") or "").strip()
                lbl = f"{tgt} {nm}".strip() if (tgt and nm) else (nm or tgt)
                if w or lbl:
                    t_desc.append(f"{w}{lbl}")
            if t_desc:
                parts.append("已记物品变动：" + "、".join(t_desc))
        mn = [m for m in (entry.get("money") or []) if isinstance(m, dict)]
        if mn:
            m_desc = []
            for m in mn[:4]:
                k = str(m.get("kind") or "").strip()
                amt = m.get("amount")
                cp = str(m.get("counterparty") or "").strip()
                m_desc.append(f"{k} ¥{amt}{('(' + cp + ')') if cp else ''}")
            if m_desc:
                parts.append("已记账：" + "、".join(m_desc))
        return "（" + "；".join(parts) + "——严禁后续段重复记账或重复入库）" if parts else ""

    def _where(self, entry, what: str = "那段") -> str:
        """接着写时交代她上一段结束时的样子：在哪、穿搭、结果与已记账/入库（第一段从这儿接上，绝不藏前段结局与穿搭）；没有那段就空。"""
        if not entry or is_event(entry):
            return ""
        moment = self._now().replace(tzinfo=None)
        ended = parse_time(entry.get("end"))
        worn = clean_text(entry.get("outfit") or "", 100)
        if not worn:
            from .view import current_outfit_of
            e_who = str(entry.get("who") or "")
            worn = current_outfit_of(self.world, e_who, self.label(e_who) or e_who, ended or moment)
        worn_part = "（当时身上穿的：%s；未换衣请原样延续，勿凭空丢靴或变光脚）" % worn if worn else ""
        ops_part = self._entry_ops_brief(entry)
        if ended is None:
            return "%s截至此刻：%s%s%s。" % (what, event_text_at(entry, moment), worn_part, ops_part)
        out = "%s结束时她在：%s" % (what, clean_text(entry.get("place") or "", 40) or "（没写地方）")
        if entry.get("at_home") is False:
            out += "，人不在宿舍"
        out += worn_part
        if real_stop(entry):
            stopped = clean_text(entry.get("stop_result") or "", 60)
            return out + ("（停下时：%s）" % stopped if stopped else "") + ops_part + "。"
        if ended > moment:
            planned_res = clean_text(entry.get("result") or "", 80)
            res_part = "（该段已排好结果：%s；从这里接着往下写，勿重复做这件收尾）" % planned_res if planned_res else ""
            return out + res_part + ops_part + "。"
        return out + result_text(entry) + ops_part + "。"

    async def build_system_prompt(self, bots: list[str] | None = None) -> str:
        """构造全静态的补写 system_prompt（人设、地图、规则、规范、示例、常识），不含任何会随轮次变动的时刻。"""
        all_bots = list(bots if bots is not None else self.raw_log.enabled_bots())
        roster = "\n".join(
            "- key = %s（%s）" % (bot, self.label(bot) or bot) for bot in all_bots
        )
        home_static = (
            "她们现在住的地方：\n"
            "- 她们住在【%s】。写出来的地点和活动都在%s这一带，具体去哪儿，从上面人设里这一带的地图里挑。\n"
            "- 人设里写的其它地方（比如从前待过的镇子）只是背景，人现在不在那儿，不要写成此刻发生的事。"
            % (self.home, self.home)
        )
        master_acting_rule = (
            "**临时放开编排清醒主人（睡眠绝对禁区）**：**只要下方显示主人此刻醒着**，请在 `segments` 里同时输出 `\"master\"` 列表，正儿八经为主人排清醒时的自然活动段（如在船舱矮桌画 2.0 蓝图、翻旧海图、灯下擦刀、背着丛雨丸去集市买菜遇熟人打听亚托莉去哪了、陪丛雨出海看料等），起止与女孩 `with` 含 `\"master\"` 的段对齐，让主人栏也有完整时间线；`\"master\"` 段只需填 `start`、`end`、`place`、`doing`、`steps`（可选）、`result`（可选）、`state`（**仅限 `\"做事\"` 或 `\"闲着\"`，严禁排 `\"睡觉\"`**）、`at_home`、`meal`、`public`、`with`（同行女孩 key，如 `[\"napcat2\"]`），不填 `send_msg`/`outfit`/`mood`/`things`/`items`/`money`/`stove`/`lamp`/`from`。带主人出门回程路途段必须把主人和同行女孩都写回船屋；"
            "**【绝对死底线】只要下方显示主人此刻正在睡觉（快捷指令睡下），严禁输出 `segments.master`（留空 `[]`），严禁编排主人醒来、起床、出门、买菜、说话或任何清醒互动，女孩 `with` 严禁填 `\"master\"`——主人起床和入睡只能由主人本人触发！**做给主人的饭端过去或温灶上即交代完毕，她们不偷吃、不反复重热。"
            if ALLOW_STEP_MASTER_ACTING else
            "**绝不替主人演戏**：不生成主人条目（勿输出 `segments.master`），严禁在 `doing`/`steps`/`result`/`mood` 里把主人动作、进食、回应写成既定事实。想叫主人吃饭、分享趣事、商量事只写她做好准备，把开口交给 `send_msg: true` 或 `ask_master`。主人在家且未到约好钟点时严禁擅自写 `at_home=false` 且 `with` 含 `\"master\"`；带主人出门回程路途段必须把 `\"master\"` 写进 `with` 带回来（到家后不再捎）。做给主人的饭端过去或温灶上即交代完毕，她们不偷吃、不反复重热。"
        )
        return localize(STEP_SYSTEM_TEMPLATE.format(
            base_system=SYSTEM_PROMPT,
            roster=roster,
            personas=await self._personas(all_bots),
            home_static=home_static,
            master_acting_rule=master_acting_rule,
            world_notes=self.world_notes,
            money_guide=("   " + SEASIDE_PRICE_GUIDE.replace("\n", "\n   ") if self.home == "海边小镇" else ""),
            sell_limit=int(AUTONOMOUS_SELL_LIMIT),
            kinds=" / ".join(KINDS),
            keeps=" / ".join(KEEPS),
            spots=" / ".join(spots_for(self.home)),
            lifecycle_rules=STEP_LIFECYCLE_RULES.strip(),
        ), self.home)

    async def build_prompt(self, tasks: dict, now: datetime.datetime) -> str:
        """构造补写 user prompt，严格按「天级稳定 → 慢变/库存 → 实时动态 → 当前时刻与任务」排序。"""
        bots = list(self.raw_log.enabled_bots())
        labels = {bot: (self.label(bot) or bot) for bot in bots}
        win_seed, night = self._draw_window_for(tasks, now, labels)
        self._last_cand_map = self._build_candidate_catalog(win_seed, labels, night) if win_seed else {}
        active_sit = self.world.active_situation()
        seed_text = self._seed_text(
            win_seed, labels, night, cand_map=self._last_cand_map, frames_data=self._frames(),
            situation=active_sit,
        ) if win_seed else ""
        weather_text = ""
        try:
            weather_text = self._weather_block(
                min((x["start"] for x in tasks.values() if x.get("start")), default=None) or now, now
            ).strip()
        except Exception:
            logger.warning("[super_enhance/step] 天气时间线没拼上", exc_info=True)
        arrived = self._arrived_line(now).strip().lstrip("- ").strip()
        routine = self._routine_block(bots, now)
        slow_ctx, live_ctx = self._context_blocks_split(bots, now, tasks)
        horizon = fmt_time(max(min(x["start"] or now for x in tasks.values()), now) + datetime.timedelta(hours=self._horizon_hours()))
        flat_now = now.replace(tzinfo=None)
        master_sleeping_now = self.world.is_master_sleeping(flat_now, getattr(self, "companionship", None))
        is_late_night = flat_now.hour >= 22 or flat_now.hour < 6
        notes_block = self.step_notes
        stage_note = blade_step_stage_note(flat_now)
        merged_notes = "\n\n".join(x for x in (notes_block, stage_note) if x)
        notes_part = ("\n\n" + merged_notes) if merged_notes else ""
        mishap_line = (
            ""
            if (master_sleeping_now and is_late_night)
            else (roll_atri_mishap_step() if any(labels.get(b) == "亚托莉" for b in tasks) else "")
        )
        mishap_part = ("\n\n" + mishap_line) if mishap_line else ""
        if master_sleeping_now and is_late_night:
            horizon_note = (
                "规则 1 中的「现在」与「本次截止时刻」均以此处为准；主人此刻已睡下且正值深夜，"
                "未睡的角色请尽快结束手头收尾，直接排 state=\"睡觉\" 一口气睡到次日 06:30～08:00 自然醒"
                "（睡觉段不受本次截止时刻限制），严禁半夜三四点起床或在舱内/甲板干重活折腾"
            )
        else:
            horizon_note = (
                "规则 1 中的「现在」与「本次截止时刻」均以此处为准；「本次最多写到」只是滚动排程的分批切片边界，"
                "到点后程序会自动接着排下一批，绝不要求你在本次截止前把今晚收尾睡下！主人还没睡时通常不擅自排睡觉"
                "（但若下方人工注意事项明确某角色白天状态异常易困打盹，可照常排 state=\"睡觉\" 小睡），其余写完日常活动或闲着到截止时刻自然停笔即可"
            )
        task_text = self._task_block(tasks)
        if ALLOW_STEP_MASTER_ACTING and not master_sleeping_now:
            m_line = self._master_task_line(tasks, flat_now)
            if m_line:
                task_text = task_text + "\n" + m_line
        tail_turn = (
            "现在是 %s。本次最多写到 %s 左右（%s），下面这几位角色接下来做什么，由你来安排。%s%s\n\n这次要你写的：\n%s"
            % (fmt_time(now), horizon, horizon_note, notes_part, mishap_part, task_text)
        )
        blocks = [
            arrived,
            routine,
            slow_ctx,
            seed_text,
            weather_text,
            live_ctx,
            tail_turn,
        ]
        return localize("\n\n".join(x for x in blocks if x), self.home)


    # ---------- 执行 ----------

    def _frontier(self, bot: str, flat: datetime.datetime):
        """她排好的段一直接到哪儿：(排完的时刻, 最后那段)。手上那段没定结束、此刻没在做事、
        或者后面断了一截又排着的（那是 fill 的事），返回 None。"""
        cur = self.world.current(bot, flat)
        if cur is None or not cur.get("end"):
            return None
        edge, last = parse_time(cur.get("end")), cur
        while edge is not None:
            later = self.world.next_after(bot, edge)
            if later is None:
                return edge, last
            start = parse_time(later.get("start"))
            if start is None or start > edge + datetime.timedelta(minutes=2) or not later.get("end"):
                return None
            if str(later.get("id")) == str(last.get("id")):
                # 防自环：拿回来的还是同一段，就当排到头了
                return edge, last
            edge, last = parse_time(later.get("end")), later
        return None

    def tasks_for(self, now: datetime.datetime, force: bool = False) -> dict:
        """这次要写的人：该补的，加上 BATCH_MINUTES 分钟内也要补的（一起写省一次调用）；
        再加上排好的段在这次要写到的时刻之前就排完的人，从她排完的地方接着写（mode=after），
        这样两个人后面的事是一起排出来的，不会一个已经排出去两小时、另一个只能绕着她排。"""
        bots = list(self.raw_log.enabled_bots())
        tasks = {}
        for bot in bots:
            info = self.need(bot, now)
            if info is not None:
                tasks[bot] = info
        if not tasks and not force:
            return {}
        for bot in bots:
            if bot in tasks:
                continue
            info = self.need(bot, now, ahead_minutes=BATCH_MINUTES)
            if info is not None:
                tasks[bot] = info
        flat = now.replace(tzinfo=None)
        if not tasks and force:
            # 手动补写且当前每人均无紧迫缺口：先找所有人的最早续写点（优先空洞，其次排程前沿），
            # 按该最早起点推 HORIZON_HOURS 窗口，避免把已排到明早睡觉结束的同伴强行拽进本次窗口
            candidates = {}
            for bot in bots:
                front = self._frontier(bot, flat)
                if front is not None:
                    edge, last = front
                    candidates[bot] = {"mode": "after", "start": edge, "cur": last}
                    continue
                cur = self.world.current(bot, flat)
                after = parse_time(cur.get("end")) if cur is not None and cur.get("end") else flat
                hole = self.hole_at(bot, after, flat)
                if hole is not None:
                    h_start, later = hole
                    candidates[bot] = {
                        "mode": "fill",
                        "start": h_start,
                        "until": parse_time(later.get("start")),
                        "cur": None,
                        "next": later,
                    }
            if not candidates:
                return {}
            earliest = min(x["start"] for x in candidates.values() if x.get("start"))
            reach = max(earliest, flat) + datetime.timedelta(hours=self._horizon_hours())
            for bot, info in candidates.items():
                st = info.get("start")
                if st is not None and (st <= earliest + datetime.timedelta(minutes=BATCH_MINUTES) or st <= reach - datetime.timedelta(minutes=JOIN_ROOM_MINUTES)):
                    tasks[bot] = info
            return tasks
        starts = [x["start"] for x in tasks.values() if x.get("start")]
        reach = max(min(starts) if starts else flat, flat) + datetime.timedelta(hours=self._horizon_hours())
        for bot in bots:
            if bot in tasks:
                continue
            front = self._frontier(bot, flat)
            if front is not None:
                edge, last = front
                # 仅顺带排程前沿落在本次窗口内的同伴；绝不因 force=True 把已排到明早的同伴强行跨天拉入
                if flat < edge <= reach - datetime.timedelta(minutes=JOIN_ROOM_MINUTES):
                    tasks[bot] = {"mode": "after", "start": edge, "cur": last}
                continue
            # 中间有被撤出的空洞会阻断 _frontier；另一人排程已跨越洞口时，把洞纳入本次补写避免死锁
            cur = self.world.current(bot, flat)
            after = parse_time(cur.get("end")) if cur is not None and cur.get("end") else flat
            hole = self.hole_at(bot, after, flat)
            if hole is not None:
                h_start, later = hole
                if h_start <= reach - datetime.timedelta(minutes=JOIN_ROOM_MINUTES):
                    tasks[bot] = {
                        "mode": "fill",
                        "start": h_start,
                        "until": parse_time(later.get("start")),
                        "cur": None,
                        "next": later,
                    }
        return tasks

    def _save_thought(self, moment: datetime.datetime, thought: str, ok: bool, note: str = "") -> None:
        """把这次补写的思考存档（网页「世界线」页可看），保留最近 8 次。"""
        try:
            path = self.world.root / "step_thoughts.json"
            items = []
            if path.exists():
                data = jsonio.load(path, [])
                if isinstance(data, list):
                    items = data
            items.append({
                "at": fmt_time(moment),
                "ok": bool(ok),
                "note": str(note or "")[:120],
                "thought": str(thought or "")[:8000],
            })
            jsonio.save(path, items[-8:], indent=1)
        except Exception:
            logger.warning("[super_enhance/world] 补写思考存档失败", exc_info=True)

    async def _validate_with_retries(
        self,
        prompt: str,
        raw_text: str,
        thought: str,
        tasks: dict,
        moment: datetime.datetime,
        log_prefix: str = "补写",
        *,
        master_replied: bool = False,
        system_prompt: str = SYSTEM_PROMPT,
        world_fp: dict | None = None,
    ) -> tuple[dict | None, str, str, list[str]]:
        """对模型返回的 JSON 执行纯结构化字段校验；不兜底瞎猜，有缺失或违规字段时把报错逐条发回模型重试（最多 MAX_VALIDATE_RETRIES 次）。
        若挂起/重试期间世界线、打算或约束已变动（world_fp 不一致），立即熔断中止，绝不拿旧 prompt 硬修落库。"""
        cur_text, cur_thought = raw_text, thought
        if world_fp is not None and self._tasks_world_fingerprint(tasks, moment) != world_fp:
            logger.info("[super_enhance/world] %s首次返回前世界线/打算已变动，立即作废过期稿等待重排", log_prefix)
            self._last_apply_aborted_by_world = True
            return None, cur_text, cur_thought, ["在途世界线或打算已变动"]
        data = llm.extract_json(cur_text)
        if not isinstance(data, dict):
            hard_errs, soft_warns = ["返回内容不是合法的 JSON 对象"], []
        else:
            hard_errs, soft_warns = self.validate_payload_split(data, tasks, moment, master_replied=master_replied)
        errors = hard_errs + soft_warns
        for retry_idx in range(1, MAX_VALIDATE_RETRIES + 1):
            if not errors:
                return data, cur_text, cur_thought, []
            if world_fp is not None and self._tasks_world_fingerprint(tasks, moment) != world_fp:
                logger.info("[super_enhance/world] %s校验重试前世界线/打算已变动，立即作废过期稿等待重排", log_prefix)
                self._last_apply_aborted_by_world = True
                return None, cur_text, cur_thought, ["在途世界线或打算已变动"]
            err_block = "\n".join(f"- {err}" for err in errors[:16])
            logger.warning(
                "[super_enhance/world] %s结构化校验未通过（第 %d/%d 次打回重写）：%s",
                log_prefix, retry_idx, MAX_VALIDATE_RETRIES, "；".join(errors[:6]),
            )
            fix_prompt = (
                prompt
                + "\n\n你上一次的输出：\n"
                + str(cur_text or "").strip()
                + "\n\n【结构化字段校验未通过，请严格逐条修正下面所有报错，并重新输出完整合法的 JSON（未报错的段保留并补齐必填字段，不要省略）】：\n"
                + err_block
            )
            cur_text, cur_thought = await llm.text_chat(
                self.context,
                fix_prompt,
                provider_id=str(self.cfg.get("llm_provider_id") or "").strip(),
                timeout=self.timeout,
                session_id="super_enhance_lifestep",
                system_prompt=system_prompt,
                attempts=2,
                log_label=f"{log_prefix}校验重试{retry_idx}",
            )
            self._run_cache = {}
            if world_fp is not None and self._tasks_world_fingerprint(tasks, moment) != world_fp:
                logger.info("[super_enhance/world] %s校验重试%d返回后世界线/打算已变动，立即作废过期稿等待重排", log_prefix, retry_idx)
                self._last_apply_aborted_by_world = True
                return None, cur_text, cur_thought, ["在途世界线或打算已变动"]
            data = llm.extract_json(cur_text)
            if not isinstance(data, dict):
                hard_errs, soft_warns = ["返回内容不是合法的 JSON 对象"], []
            else:
                hard_errs, soft_warns = self.validate_payload_split(data, tasks, moment, master_replied=master_replied)
            # 从第 1 次重试返回起（retry_idx >= 1），剥离软风格告警仅保留硬错误，避免循环打回整包报废
            if not hard_errs and soft_warns:
                logger.info(
                    "[super_enhance/world] %s第 %d 次重试硬校验已全部通过，放行 %d 条软告警：%s",
                    log_prefix, retry_idx, len(soft_warns), "；".join(soft_warns[:3]),
                )
                return data, cur_text, cur_thought, []
            errors = hard_errs
        return (data if not errors else None), cur_text, cur_thought, errors

    def _get_idea_flush_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        locks = getattr(self, "_idea_flush_locks", None)
        if locks is None:
            locks = {}
            self._idea_flush_locks = locks
        lock = locks.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            locks[loop] = lock
        return lock

    def _idea_meal_slot(self, dec: dict, ref_dt: datetime.datetime | None) -> tuple[str, str]:
        """判断一条 meal 请示指向哪一天、哪一餐（(YYYY-MM-DD, 早饭|午饭|晚饭|夜宵)）；明确问明天时返回次日。"""
        q = str(dec.get("question") or "")
        base_day = ref_dt.date() if ref_dt is not None else None
        if base_day is None:
            raw_d = str(dec.get("bound_date") or dec.get("created") or "")[:10]
            try:
                base_day = datetime.date.fromisoformat(raw_d)
            except Exception:
                return "", ""
        target_day = base_day + datetime.timedelta(days=1) if any(w in q for w in ("明天", "明早", "明晚", "明日")) else base_day
        if any(w in q for w in ("早饭", "早餐", "明早")):
            slot = "早饭"
        elif any(w in q for w in ("午饭", "午餐", "中午")):
            slot = "午饭"
        elif any(w in q for w in ("晚饭", "晚餐", "晚上", "今晚", "明晚")):
            slot = "晚饭"
        elif "夜宵" in q:
            slot = "夜宵"
        elif ref_dt is not None:
            slot = self._meal_slot_of(ref_dt)
        else:
            slot = ""
        return target_day.isoformat(), slot

    def _meal_slot_already_started(self, day_text: str, slot: str, moment: datetime.datetime) -> bool:
        """检查 day_text 当天对应餐次是否已有任一角色已开饭/吃完（start <= moment 且 meal=True 且未 real_stop）。"""
        if not day_text or not slot or self.world is None:
            return False
        for item in self.world.entries(day_text):
            if is_event(item) or real_stop(item) or item.get("meal") is not True:
                continue
            st = parse_time(item.get("start"))
            if st is None or st > moment:
                continue
            if self._meal_slot_of(st) == slot:
                return True
        return False

    async def _flush_idea_decisions(self, moment: datetime.datetime) -> None:
        """检查暂存的 idea 请示：先作废绑定段已撤排/打断、同餐次已开饭或已错过时效的过期单；到点（moment >= ask_after）且主人醒着时发出。"""
        async with self._get_idea_flush_lock():
            await self._flush_idea_decisions_locked(moment)

    async def _flush_idea_decisions_locked(self, moment: datetime.datetime) -> None:
        companion = getattr(self, "companionship", None)
        planner = getattr(self, "planner", None)
        if companion is None:
            return
        pend = companion.safe("pending_decisions", moment, default=[]) or []
        alive_ideas = []
        asking = getattr(self, "_asking_ids", None) or set()
        for dec in pend:
            if dec.get("status") != "idea":
                continue
            dec_id = str(dec.get("id") or "")
            if dec_id in asking:
                # 补写正当场问着这条、在等它发出去：不作废、不重发
                continue
            bot = str(dec.get("bot") or "")
            topic = normalize_decision_topic(dec.get("topic"))
            b_date = str(dec.get("bound_date") or "").strip()
            b_eid = str(dec.get("bound_entry_id") or "").strip()
            bound_hit = None
            if b_date and b_eid:
                bound_hit = next((x for x in self.world.entries(b_date, bot) if str(x.get("id") or "") == b_eid), None)
                if bound_hit is None or real_stop(bound_hit):
                    companion.safe("cancel_decision", dec_id, "绑定世界线段已撤排或打断")
                    logger.info("[super_enhance/world] 定时请示 %s 绑定的 %s/%s 已撤排或打断，自动作废", dec_id, b_date, b_eid)
                    continue

            ask_after_s = str(dec.get("ask_after") or "").strip()
            ask_after_dt = parse_time(ask_after_s) if ask_after_s else None
            created_dt = parse_time(dec.get("created"))
            ref_dt = ask_after_dt or created_dt

            # 1) meal 请示：对应餐次已开饭/吃完，或错过 ask_after 超过 45 分钟，直接作废，绝不在饭后再问
            if topic == "meal":
                meal_day, meal_slot = self._idea_meal_slot(dec, ref_dt)
                if meal_day and meal_slot and self._meal_slot_already_started(meal_day, meal_slot, moment):
                    companion.safe("cancel_decision", dec_id, f"{meal_day} {meal_slot}已开饭，过时作废")
                    logger.info("[super_enhance/world] 饭食请示 %s 对应 %s %s 已开饭，自动作废", dec_id, meal_day, meal_slot)
                    continue
                if meal_day and meal_day < moment.date().isoformat():
                    companion.safe("cancel_decision", dec_id, "饭食请示已跨日，过时作废")
                    logger.info("[super_enhance/world] 饭食请示 %s 已跨日（目标 %s），自动作废", dec_id, meal_day)
                    continue
                if ask_after_dt is not None and (moment - ask_after_dt).total_seconds() > 45 * 60:
                    companion.safe("cancel_decision", dec_id, "已错过定时请示窗口，过时作废")
                    logger.info("[super_enhance/world] 饭食定时请示 %s 已错过 %s 超过 45 分钟，自动作废", dec_id, ask_after_s)
                    continue
            elif ask_after_dt is not None and (moment - ask_after_dt).total_seconds() > 120 * 60:
                bound_end = parse_time(bound_hit.get("end")) if isinstance(bound_hit, dict) else None
                if bound_end is None or moment >= bound_end:
                    companion.safe("cancel_decision", dec_id, "已错过定时请示窗口，过时作废")
                    logger.info("[super_enhance/world] 定时请示 %s 已错过 %s 超过 120 分钟，自动作废", dec_id, ask_after_s)
                    continue

            alive_ideas.append(dec)
        if planner is None or not planner.enabled:
            return
        if not (8 <= moment.hour <= 22) or companion.safe("resting", moment, default=False):
            return
        if int(companion.safe("today_ask_count", moment, default=0) or 0) >= GLOBAL_DAILY_ASK_LIMIT:
            return
        pending_topics = {
            normalize_decision_topic(d.get("topic"))
            for d in pend
            if d.get("status") == "pending"
        }
        for dec in alive_ideas:
            ask_after_s = str(dec.get("ask_after") or "").strip()
            if ask_after_s:
                ask_after_dt = parse_time(ask_after_s)
                if ask_after_dt is not None and moment < ask_after_dt:
                    continue
            topic = normalize_decision_topic(dec.get("topic"))
            if topic in pending_topics:
                continue
            if int(companion.safe("today_ask_count", moment, topic=topic, default=0) or 0) >= topic_ask_limit(topic):
                continue
            bot = str(dec.get("bot") or "")
            q = str(dec.get("question") or "")
            dec_id = str(dec.get("id") or "")
            if bot and q and dec_id and await planner.ask_now(bot, q, invitation_id=dec_id):
                companion.safe("mark_decision_asked", dec_id, moment)
                logger.info("[super_enhance/world] 到点发出暂存的待拍板请示 %s [%s]：%s", dec_id, topic, q[:40])
                break

    async def run(
        self,
        now: datetime.datetime | None = None,
        force: bool = False,
        horizon_hours: float | None = None,
    ) -> bool:
        lock = self._get_run_lock()
        if lock.locked() or self.running:
            logger.info("[super_enhance/world] 补写已在运行中，跳过并发重入（force=%s）", force)
            return False
        async with lock:
            return await self._run_locked(now=now, force=force, horizon_hours=horizon_hours)

    async def _run_locked(
        self,
        now: datetime.datetime | None = None,
        force: bool = False,
        horizon_hours: float | None = None,
    ) -> bool:
        # 世界线里的时间都是不带时区的本地时间，这里统一成一样的口径
        moment = (now or self._now()).replace(tzinfo=None)
        self._active_horizon_hours = self._resolve_horizon_hours(horizon_hours)
        self._run_cache = {}
        try:
            await self._flush_idea_decisions(moment)
            tasks = self.tasks_for(moment, force=force)
            if not tasks:
                return False
            provider = self._resolve_provider()
            if provider is None:
                self.world.note_error("step", "没有可用的模型")
                self.world.set_last_step_attempt(fmt_time(moment))
                return False
            self.running = True
            self._last_apply_aborted_by_world = False
            world_fp_start = self._tasks_world_fingerprint(tasks, moment)
            system_prompt = await self.build_system_prompt()
            prompt = await self.build_prompt(tasks, moment)
            text, thought = await llm.text_chat(
                self.context,
                prompt,
                provider_id=str(self.cfg.get("llm_provider_id") or "").strip(),
                timeout=self.timeout,
                session_id="super_enhance_lifestep",
                system_prompt=system_prompt,
                attempts=2,
                log_label="补写",
            )
            # 等模型的这几分钟里网页可能改过种子、存货，或记录员改了打算/世界线：落库前做指纹防脏盘与纯结构化强校验
            self._run_cache = {}
            data, text, thought, val_errors = await self._validate_with_retries(
                prompt, text, thought, tasks, moment, "补写",
                system_prompt=system_prompt, world_fp=world_fp_start,
            )
            if self._last_apply_aborted_by_world:
                return False
            if data is None:
                err_msg = "连续 %d 次重试仍未通过结构化校验：%s" % (MAX_VALIDATE_RETRIES, "；".join(val_errors[:3]))
                self._save_thought(moment, thought, False, err_msg)
                self.world.note_error("step", err_msg[:180])
                self.world.set_last_step_attempt(fmt_time(moment))
                return False
            self._save_thought(moment, thought, True)
            # 进入 _ask_master 前先复核世界线，避免在途被记录员/手动修改后发出过期问话；
            # 不再因在途主人情绪评分波动而整包放弃补写排程
            if self._tasks_world_fingerprint(tasks, moment) != world_fp_start:
                logger.info("[super_enhance/world] 补写在途目标角色世界线已变动，放弃过期排程等待下轮重排")
                self._last_apply_aborted_by_world = True
                return False
            self._deferred_decision = None
            self._pending_resolved_decision = None
            self._last_ask_approved = False
            data, text = await self._ask_master(data, prompt, text, tasks, moment, system_prompt=system_prompt)
            written, missed = self.apply(
                data, tasks, moment,
                master_replied=bool(getattr(self, "_last_ask_approved", False)),
                world_fp=world_fp_start,
            )
            if self._last_apply_aborted_by_world:
                self._pending_resolved_decision = None
                return False
            self._commit_pending_resolved_decision(moment)
            self._bind_deferred_decision(written)
            total_written = sum(len(x) for x in written.values())
            if missed and total_written == 0:
                self.world.note_error("step", "%s 没写到此刻之后" % "、".join(missed))
                self.world.set_last_step_attempt(fmt_time(moment))
                logger.warning(
                    "[super_enhance/world] 补写没写全（%s），过 %d 秒再补", "、".join(missed), RETRY_SECONDS,
                )
                return False
            self.world.set_last_step(fmt_time(moment))
            self.world.clear_error("step")
            h_note = (
                "（%.4g 小时）" % self._horizon_hours()
                if self._horizon_hours() != float(HORIZON_HOURS)
                else ""
            )
            logger.info("[super_enhance/world] 补写%s写了 %d 段：%s%s", h_note, total_written, "；".join(
                "%s %s" % (("主人" if bot == "master" else (self.label(bot) or bot)), "、".join(
                    "%s–%s %s" % (str(x.get("start"))[11:16], str(x.get("end"))[11:16], clean_text(x.get("doing"), 16))
                    for x in rows))
                for bot, rows in written.items() if rows),
                "（%s 剩余空档下轮继续）" % "、".join(missed) if missed else "")
            return True
        except Exception as e:
            logger.error("[super_enhance/world] 补写失败：%s", e)
            self.world.note_error("step", "%s: %s" % (type(e).__name__, e))
            self.world.set_last_step_attempt(fmt_time(moment))
            return False
        finally:
            self.running = False
            self._active_horizon_hours = float(HORIZON_HOURS)
            self._run_cache = {}
            self._last_window_seed = None
            self._last_live_ctx = None
            self._last_cand_map = None
            self._deferred_decision = None
            self._pending_resolved_decision = None

    def _bind_deferred_decision(self, written: dict) -> None:
        """将延迟到未来时刻才发的 ask_master 绑定到本次刚落盘的对应世界线段上。"""
        info = getattr(self, "_deferred_decision", None)
        self._deferred_decision = None
        if not info:
            return
        dec_id, who, ask_at = info
        companion = getattr(self, "companionship", None)
        if companion is None or not dec_id:
            return
        rows = list((written or {}).get(who) or [])
        if not rows:
            return
        chosen = None
        for r in rows:
            st = parse_time(r.get("start"))
            en = parse_time(r.get("end"))
            if st is not None and en is not None and st <= ask_at <= en:
                chosen = r
                break
        if chosen is None:
            chosen = min(
                rows,
                key=lambda r: abs(((parse_time(r.get("start")) or ask_at) - ask_at).total_seconds()),
            )
        eid = str(chosen.get("id") or "").strip()
        b_date = str(chosen.get("start") or "")[:10]
        if eid and len(b_date) == 10:
            companion.safe("bind_decision_entry", dec_id, b_date, eid)
            logger.info("[super_enhance/world] 定时请示 %s 已绑定世界线段 %s/%s（将在 %s 到点发出）",
                        dec_id, b_date, eid, fmt_time(ask_at)[11:16])

    async def _ask_master(self, data: dict, prompt: str, text: str, tasks: dict, moment: datetime.datetime | None = None, *, system_prompt: str = SYSTEM_PROMPT):
        """补写填了 ask_master：登记当家待拍板事项（d 编号）。
        若 ask_master.at 在当下（<= now + 10 分钟），立刻发 QQ 并等 90 秒秒回重写；
        若 at 在未来（> now + 10 分钟），暂存为定时 idea 并绑定对应世界线段，真正到点才发（中途撤排自动取消），绝不提前剧透。"""
        ask = data.get("ask_master")
        question = clean_text(ask.get("question"), 160) if isinstance(ask, dict) else ""
        if not question:
            return data, text
        bots = list(self.raw_log.enabled_bots())
        who = str(ask.get("who") or "").strip()
        if who not in bots:
            who = next((bot for bot in tasks if bot in bots), bots[0] if bots else "")
        planner = getattr(self, "planner", None)
        companion = getattr(self, "companionship", None)
        now = self._now().replace(tzinfo=None)
        date_text = (moment or now).replace(tzinfo=None).date().isoformat()
        ask_at_raw = str(ask.get("at") or "").strip() if isinstance(ask, dict) else ""
        ask_at = parse_time(norm_time(ask_at_raw, date_text)) if ask_at_raw else None
        starts = [x.get("start") for x in tasks.values() if isinstance(x.get("start"), datetime.datetime)]
        when = ask_at or (max(now, min(starts)) if starts else now)
        is_future_ask = ask_at is not None and ask_at > now + datetime.timedelta(minutes=10)
        is_resting = bool(companion is not None and companion.safe("resting", now, default=False))

        # decision（请当家主人拍板）：按 topic 分栏登记；未来时刻或主人睡着时先存为 idea，当下且醒着时立即发消息
        topic = normalize_decision_topic(ask.get("topic") if isinstance(ask, dict) else "")
        dec = companion.safe(
            "open_decision",
            bot=who,
            topic=topic,
            question=question,
            now=when,
            sent=False,
            ask_after=fmt_time(ask_at) if is_future_ask else "",
        ) if companion is not None else None
        dec_id = str((dec or {}).get("id") or "")
        if is_future_ask:
            if dec_id:
                self._deferred_decision = (dec_id, who, ask_at)
            logger.info("[super_enhance/world] 请示 %s 排在未来 %s（%s），先暂存为定时 idea 到点再发，绝不提前剧透",
                        dec_id, fmt_time(ask_at)[11:16], question[:50])
            return data, text
        if is_resting:
            logger.info("[super_enhance/world] 主人正在休息，待拍板事项 %s（%s）先挂起等醒后再问", dec_id, question[:50])
            return data, text

        targets = planner._targets(who) if planner is not None and planner.enabled and who else []
        if not targets:
            logger.info("[super_enhance/world] 补写登记待拍板事项 %s「%s」，主动对话未开，留待聊天中请示", dec_id, question[:50])
            return data, text
        umo = targets[0]
        since = time.time()
        # 从排问话到确认发出这段时间，这条还是 idea：登记成「正在问」，定时巡检（每 30 秒）不许再发一遍
        asking = getattr(self, "_asking_ids", None)
        if asking is None:
            asking = self._asking_ids = set()
        if dec_id:
            asking.add(dec_id)
        try:
            if not await planner.ask_now(who, question, invitation_id=dec_id):
                return data, text
            asked = await self._wait_asked(umo, since)
            if asked is None:
                # 问话可能还在路上：推后 ASK_RETRY_MINUTES 再交给巡检；真发出去时主动对话那边会把它标成已问
                retry_at = fmt_time(self._now().replace(tzinfo=None) + datetime.timedelta(minutes=ASK_RETRY_MINUTES))
                if companion is not None and dec_id:
                    companion.safe("set_ask_after", dec_id, retry_at)
                logger.info(
                    "[super_enhance/world] %s 请示 %s 未在等待窗内确认发出，暂不标为 asked（保留 idea 状态，不占配额；%s 前不再重问）",
                    self.label(who) or who, dec_id, retry_at[11:16],
                )
                return data, text
        finally:
            if dec_id:
                asking.discard(dec_id)
        if companion is not None and dec_id:
            companion.safe("mark_decision_asked", dec_id, self._now().replace(tzinfo=None))
        replies = await self._wait_replies(umo, float(asked.get("ts") or since))
        name = self.label(who) or who
        if not replies:
            logger.info("[super_enhance/world] %s 已向主人发出请示 %s「%s」，主人暂未回话，保持挂起等主人发话（绝不擅自替主人做主）",
                        name, dec_id, clean_text(asked.get("text"), 60))
            return data, text
        said = "；".join("%s「%s」" % (x.get("time") or "", clean_text(x.get("text"), 200)) for x in replies)
        note = (
            "%s %s 向当家主人请示了：「%s」。主人刚才回了：%s。\n"
            "【严禁把反问、追问或拒绝曲解成同意！】请先如实判断主人这句回话的态度，在顶层 JSON 必填字段 `\"master_reply_verdict\"`（严格三选一）：\n"
            "- `\"approved\"`：主人明确同意、拍板准许或定下怎么买/怎么干；照主人定下的话重新写出执行后的整份 JSON，`ask_master` 留空；\n"
            "- `\"rejected\"`：主人明确拒绝、否决、叫停或改期（如不行/别买/太贵了/先不去）；照不买/不办重新写出改后的整份 JSON，`ask_master` 留空；\n"
            "- `\"pending\"`：主人只是反问、追问情况（如「你还有多少钱」「什么时候」「怎么回事」）或还没给准话；保持待拍板，勿擅自执行原请示事项。"
            % (name, asked.get("time") or "", clean_text(asked.get("text"), 200), said)
        )
        logger.info("[super_enhance/world] 收到主人 90s 内回话，交由补写判定态度：%s", said[:120])
        retry = prompt + "\n\n你上一次的输出：\n" + str(text or "").strip() + "\n\n" + note
        try:
            again, again_thought = await llm.text_chat(
                self.context, retry, provider_id=str(self.cfg.get("llm_provider_id") or "").strip(),
                timeout=self.timeout, session_id="super_enhance_lifestep", system_prompt=system_prompt,
                attempts=2, log_label="补写判定主人回话并重写",
            )
        except Exception as e:
            logger.warning("[super_enhance/world] 补写判定主人回话失败，保持请示挂起交由记录员接续：%s", e)
            return data, text
        parsed_again = llm.extract_json(again)
        verdict = str((parsed_again or {}).get("master_reply_verdict") or "").strip().lower() if isinstance(parsed_again, dict) else ""
        if verdict not in ("approved", "rejected"):
            logger.info(
                "[super_enhance/world] 主人回话「%s」判定为 %s（反问/未拍板），保持请示 %s 挂起，绝不擅自执行",
                said[:80], verdict or "pending", dec_id,
            )
            return data, text
        self._run_cache = {}
        val_moment = moment or self._now().replace(tzinfo=None)
        is_approved = verdict == "approved"
        fixed, again, _t, errs = await self._validate_with_retries(
            retry, again, again_thought, tasks, val_moment,
            "回话重写(准许)" if is_approved else "回话重写(否决)",
            master_replied=is_approved, system_prompt=system_prompt,
        )
        if fixed is None:
            logger.warning("[super_enhance/world] 补写照主人回话重写未通过结构化校验（%s），保持请示挂起交由记录员接续", "；".join(errs[:3]))
            return data, text
        if companion is not None and dec_id:
            # 暂存待结案信息，等 apply 真正成功落盘后再写 resolved/rejected，防止在途竞态放弃落盘导致永久吞单
            self._pending_resolved_decision = (dec_id, is_approved, said[:200])
        if is_approved:
            self._last_ask_approved = True
        return fixed, again

    def _raw_after(self, umo: str, after_ts: float, role: str) -> list:
        """原始记录里这个会话 after_ts 之后的消息（只看那天和今天）。"""
        tz = self._now().tzinfo
        days = sorted({datetime.datetime.fromtimestamp(after_ts, tz).date().isoformat(),
                       datetime.datetime.fromtimestamp(time.time(), tz).date().isoformat()})
        out = []
        for day in days:
            for item in self.raw_log.read_day(day):
                if str(item.get("umo") or "") == str(umo) and item.get("role") == role and float(item.get("ts") or 0) > after_ts:
                    out.append(item)
        return sorted(out, key=lambda x: float(x.get("ts") or 0))

    async def _wait_asked(self, umo: str, since: float):
        """等她那句问话发出去（主动对话发出的，原始记录里标着 proactive）：返回那一条；等不到返回 None。"""
        deadline = since + ASK_SEND_SECONDS
        while time.time() < deadline:
            sent = [x for x in self._raw_after(umo, since, "assistant") if x.get("src") == "proactive"]
            if sent:
                return sent[0]
            await asyncio.sleep(ASK_POLL_SECONDS)
        return None

    async def _wait_replies(self, umo: str, asked_ts: float) -> list:
        """她问出去以后等主人回话 ASK_WAIT_SECONDS 秒；回了就再等 ASK_SETTLE_SECONDS 秒把连发的几句收齐。"""
        deadline = asked_ts + ASK_WAIT_SECONDS
        while True:
            replies = self._raw_after(umo, asked_ts, "user")
            now_ts = time.time()
            if replies:
                last = float(replies[-1].get("ts") or now_ts)
                if now_ts >= min(last + ASK_SETTLE_SECONDS, deadline + ASK_SETTLE_SECONDS):
                    return replies
            elif now_ts >= deadline:
                return []
            await asyncio.sleep(ASK_POLL_SECONDS)

    def _limit(self, start: datetime.datetime, end, sleepy: bool) -> datetime.datetime:
        """结束时间缺了、早于开始、或长得离谱时规整一下（睡觉那段放宽到 MAX_SLEEP_HOURS）。"""
        cap = datetime.timedelta(hours=MAX_SLEEP_HOURS if sleepy else MAX_SEGMENT_HOURS)
        if end is None or end <= start:
            return start + datetime.timedelta(minutes=45)
        return min(end, start + cap)

    def _resolve_open_end(
        self,
        bot: str,
        info: dict,
        end_current: dict,
        raw_list: list,
        date_text: str,
        flat: datetime.datetime,
    ) -> tuple[datetime.datetime, bool]:
        """统一计算 open 模式下当前开口段的结束时刻（validate_payload 与 _apply 共用）。
        按 cur_start 封顶，但绝不截到当前时刻 flat 之前（至少延续到 floor = flat + 5 分钟，
        消除超 4 小时开口段被截到 now 之前导致 world.current(bot, now) is None 的时间真空）。"""
        cur = info.get("cur") if isinstance(info.get("cur"), dict) else {}
        cur_start = parse_time(cur.get("start")) or flat
        end = parse_time(norm_time(end_current.get(bot), date_text)) if end_current.get(bot) else None
        if end is None and raw_list and isinstance(raw_list[0], dict):
            end = parse_time(norm_time(raw_list[0].get("start"), date_text))
        has_end = end is not None
        floor = flat + datetime.timedelta(minutes=5)
        if end is None or end < floor:
            end = floor
        capped = self._limit(cur_start, end, is_sleep(cur))
        resolved = max(capped, floor)
        if resolved <= cur_start:
            resolved = cur_start + datetime.timedelta(minutes=1)
        return resolved, has_end

    def _collect_timed_master_info(
        self, date_text: str
    ) -> tuple[set[str], list[int], list[datetime.datetime]]:
        """提取当天（date 为空或等于 date_text）带具体钟点、或刚答应此刻立刻出发（now_at）的主人相关打算，
        严格过滤非当天或过期日期的打算，避免拿无关打算放行今天带主人出门。"""
        timed_ids: set[str] = set()
        timed_minutes: list[int] = []
        now_master_dts: list[datetime.datetime] = []
        try:
            target_day = datetime.date.fromisoformat(date_text[:10])
        except ValueError:
            target_day = None
        for it in (self.world.intentions() or []):
            is_master_rel = str(it.get("who") or "") == "master" or "master" in (it.get("with") or [])
            if not is_master_rel:
                continue
            now_dt = parse_time(it.get("now_at"))
            if now_dt is not None:
                same_day = now_dt.date().isoformat() == date_text[:10]
                cross_midnight = (
                    target_day is not None
                    and now_dt.date() == target_day - datetime.timedelta(days=1)
                    and now_dt.hour >= 22
                )
                if same_day or cross_midnight:
                    if it.get("id"):
                        timed_ids.add(str(it["id"]))
                    now_master_dts.append(now_dt)
            it_date = str(it.get("date") or "").strip()[:10]
            if it_date and it_date != date_text:
                continue
            win_txt = str(it.get("window") or "").strip()
            has_clock = bool(re.search(r"\d{1,2}:\d{2}|\d{1,2}\s*点|[一二两三四五六七八九十]+点", win_txt))
            if has_clock:
                if it.get("id"):
                    timed_ids.add(str(it["id"]))
                for hm in re.findall(r"(\d{1,2}):(\d{2})", win_txt):
                    timed_minutes.append(int(hm[0]) * 60 + int(hm[1]))
        book = getattr(self, "promises", None)
        if book is not None:
            try:
                for pr in (book.items() or []):
                    if str(pr.get("status") or "") != "open" or str(pr.get("date") or "") != date_text:
                        continue
                    pt = str(pr.get("time") or "").strip()
                    m_hm = re.search(r"(\d{1,2}):(\d{2})", pt)
                    if m_hm:
                        timed_minutes.append(int(m_hm.group(1)) * 60 + int(m_hm.group(2)))
            except Exception:
                pass
        return timed_ids, timed_minutes, now_master_dts

    @staticmethod
    def _normalize_proactive_fields(raw: dict, prev_entry: dict | None = None) -> dict:
        return _normalize_proactive_fields(raw, prev_entry=prev_entry)

    @staticmethod
    def _sanitize_proactive_nodes(entries: list) -> list:
        return _sanitize_proactive_nodes(entries)

    def _validate_with_symmetry(self, kept_by_bot: dict) -> list[str]:
        """校验两人合做（with 填了另一位 bot）时，对方在对应时段也必须有互写 with 的对应段。"""
        bots = set(self.raw_log.enabled_bots())
        errors = []
        batch_windows = {
            p_bot: (p_kept[0][2], p_kept[-1][3])
            for p_bot, (p_kept, _, _) in kept_by_bot.items()
            if p_kept
        }
        for bot, (bot_kept, _, _) in kept_by_bot.items():
            who_lbl = self.label(bot) or bot
            for idx, raw, seg_start, seg_end, _st_code in bot_kept:
                partners = [str(x) for x in (raw.get("with") or []) if str(x) in bots and str(x) != bot]
                has_master = "master" in [str(x) for x in (raw.get("with") or [])]
                for partner in partners:
                    p_lbl = self.label(partner) or partner
                    matched = False
                    master_mismatch = False
                    if partner in kept_by_bot:
                        for _p_idx, p_raw, p_start, p_end, _ in kept_by_bot[partner][0]:
                            p_with = [str(x) for x in (p_raw.get("with") or [])]
                            if p_start == seg_start and p_end == seg_end and bot in p_with:
                                matched = True
                                if has_master != ("master" in p_with):
                                    master_mismatch = True
                                break
                    if master_mismatch:
                        errors.append(
                            f"{who_lbl}第{idx}段（{fmt_time(seg_start)[11:16]}–{fmt_time(seg_end)[11:16]}）与 {p_lbl} 同行，"
                            f"但两边 with 里是否含 \"master\" 不一致；同行的两段须保持一致（都在场就都写 master，都不在场就都不写）"
                        )
                    if not matched:
                        win = batch_windows.get(partner)
                        if win is None or seg_end <= win[0] or seg_start >= win[1]:
                            for day in sorted({seg_start.date().isoformat(), seg_end.date().isoformat()}):
                                for item in self.world.entries(day, partner):
                                    if is_event(item) or bot not in [str(x) for x in (item.get("with") or [])]:
                                        continue
                                    es = parse_time(item.get("start"))
                                    ee = parse_time(item.get("end")) if item.get("end") else None
                                    if es is not None and es <= seg_start and (ee is None or ee >= seg_end):
                                        matched = True
                                        break
                                if matched:
                                    break
                    if not matched:
                        errors.append(
                            f"{who_lbl}第{idx}段（{fmt_time(seg_start)[11:16]}–{fmt_time(seg_end)[11:16]}）"
                            f"with 写了 {p_lbl}，但 {p_lbl} 名下该时段没有互写 with 的对应段；"
                            f"两人一起做的事须两边各写一段且起止一致，否则 with 勿填 {p_lbl}"
                        )
        return errors

    def _dedup_joint_proactive(self, written_by_bot: dict, now: datetime.datetime | None = None) -> None:
        _dedup_joint_proactive(written_by_bot, now=now, world=self.world)

    def validate_payload(self, data: dict, tasks: dict, now: datetime.datetime, *, master_replied: bool = False) -> list[str]:
        """纯结构化字段与库存一致性校验（兼容入口：合并返回硬错误 + 软告警）。"""
        hard, soft = self.validate_payload_split(data, tasks, now, master_replied=master_replied)
        return hard + soft

    def validate_payload_split(self, data: dict, tasks: dict, now: datetime.datetime, *, master_replied: bool = False) -> tuple[list[str], list[str]]:
        """委托 plan_rules.validate_plan 做纯结构化字段与物理硬不变量校验。"""
        from .plan_rules import validate_plan
        return validate_plan(self, data, tasks, now, master_replied=master_replied)

    def apply(
        self,
        data: dict,
        tasks: dict,
        now: datetime.datetime,
        *,
        master_replied: bool = False,
        world_fp: dict | None = None,
    ):
        self._last_apply_aborted_by_world = False
        if world_fp is not None:
            flat_now = now.replace(tzinfo=None)
            if self._tasks_world_fingerprint(tasks, flat_now) != world_fp:
                self._last_apply_aborted_by_world = True
                self._cancel_deferred_decision_on_abort()
                logger.info("[super_enhance/world] 补写落盘前目标角色世界线已被改写，放弃过期排程等待重排")
                return {}, []
        with fact_batch(self):
            return self._apply(data, tasks, now, master_replied=master_replied)

    @staticmethod
    def _make_idle_gap(bot: str, start: datetime.datetime, end: datetime.datetime, ref: dict, created: datetime.datetime) -> dict:
        at_home = ref.get("at_home")
        return {
            "who": bot, "kind": "activity", "start": fmt_time(start), "end": fmt_time(end),
            "place": ref.get("place") or "", "doing": "在屋里安静歇着" if at_home else "在原地歇了一会儿",
            "steps": None, "result": "", "idle": True, "sleep": False, "state": "闲着",
            "stove": ref.get("stove") if at_home is True else "", "at_home": at_home, "meal": False,
            "lamp": False, "kerosene": False, "water": False, "send_msg": False, "msg_at": "",
            "msg_purpose": "", "msg_kind": "", "public": "", "with": [], "training": "", "intent": "",
            "from": "self", "origin": {"kind": "self", "text": ""}, "mood": str(ref.get("mood") or "").strip(),
            "outfit": str(ref.get("outfit") or "").strip(), "things": [], "money": [],
            "seen_by": [bot], "source": "step", "created": fmt_time(created),
        }

    def _apply(self, data: dict, tasks: dict, now: datetime.datetime, *, master_replied: bool = False):
        """落库（按已通过校验的结构化字段落盘），返回（每人写入的段，未写到此刻之后的人）。"""
        flat = now.replace(tzinfo=None)
        date_text = flat.date().isoformat()
        self._apply_stop_results(data.get("stopped_results"), date_text)
        moves = self._intent_moves(data.get("intent_moves"), tasks, flat)
        segments = data.get("segments") if isinstance(data.get("segments"), dict) else {}
        end_current = data.get("end_current") if isinstance(data.get("end_current"), dict) else {}
        bots = list(self.raw_log.enabled_bots())
        day_seed = self._seed_for(date_text) if self.seed_log is not None else None
        win_seed = getattr(self, "_last_window_seed", None)
        cand_map = getattr(self, "_last_cand_map", None)
        seed = win_seed if isinstance(win_seed, dict) else (day_seed if isinstance(day_seed, dict) else {})
        frames_data = self._frames()
        _, item_by_id_apply, _ = index_frames(frames_data)
        store = getattr(self, "things", None)
        try:
            shelf = self._shelf_at(self._things_moment(tasks, flat)) if store is not None else None
        except Exception:
            logger.warning("[super_enhance/world] 补写算家里的吃的失败", exc_info=True)
            shelf = None
        companion = getattr(self, "companionship", None)
        master_sleeping = self.world.is_master_sleeping(flat, companion)
        try:
            m_where = self.world.master_where(flat)
        except Exception:
            m_where = None
        master_outside = get_scenario(self.home).zones.is_outside_place(m_where.get("place"), at_home=m_where.get("at_home")) if m_where is not None else False
        timed_ids, timed_mins, now_dts = self._collect_timed_master_info(date_text)

        ask_raw = data.get("ask_master") if isinstance(data.get("ask_master"), dict) else {}
        ask_q = clean_text(ask_raw.get("question"), 160) if ask_raw else ""
        ask_who = str(ask_raw.get("who") or "").strip() if ask_q else ""
        if ask_q and ask_who not in bots:
            ask_who = next((b for b in tasks if b in bots), bots[0] if bots else "")
        ask_at_dt = parse_time(norm_time(str(ask_raw.get("at") or "").strip(), date_text)) if (ask_q and str(ask_raw.get("at") or "").strip()) else None

        # 1. 按 MAX_SEGMENTS / horizon / until 截断并修补小缝隙
        kept_plans: dict[str, tuple[list, datetime.datetime, datetime.datetime | None]] = {}
        for bot, info in tasks.items():
            start = info["start"]
            if info["mode"] == "open":
                cur = info["cur"]
                cur_start = parse_time(cur.get("start")) or flat
                end, _ = self._resolve_open_end(bot, info, end_current, segments.get(bot) if isinstance(segments.get(bot), list) else [], date_text, flat)
                self.world.update(self.world.date_of(cur.get("id"), bot, flat) or cur_start.date().isoformat(), cur.get("id"), end=fmt_time(end))
                start = end
            items = sorted((x for x in (segments.get(bot) or ()) if isinstance(x, dict)), key=lambda x: str(norm_time(x.get("start"), date_text) or ""))
            cursor = start
            horizon = max(start, flat) + datetime.timedelta(hours=self._horizon_hours())
            until = info.get("until") if info["mode"] == "fill" else None
            max_segs = self._max_segments()
            bot_plan = []
            for raw in items[:max_segs]:
                state = state_of(raw)
                idle, sleep = state == "idle", state == "sleep"
                raw_start = parse_time(norm_time(raw.get("start"), date_text)) if raw.get("start") else None
                if raw_start is not None and raw_start > cursor:
                    gap_end = min(raw_start, until) if until is not None else raw_start
                    gap_mins = (gap_end - cursor).total_seconds() / 60.0
                    if bot_plan and 0 < gap_mins <= 15 and not bot_plan[-1][5]:
                        p_raw, p_st, _p_en, p_st_c, p_id, p_sl, p_t, p_ps = bot_plan[-1]
                        if p_ps and isinstance(p_ps[-1], dict) and isinstance(p_ps[-1].get("minutes"), (int, float)):
                            p_ps[-1] = dict(p_ps[-1], minutes=int(p_ps[-1]["minutes"]) + int(round(gap_mins)))
                        bot_plan[-1] = (p_raw, p_st, gap_end, p_st_c, p_id, p_sl, p_t, p_ps)
                        cursor = gap_end
                    elif bot_plan and 15 < gap_mins <= MAX_IDLE_MINUTES:
                        gap_raw = self._make_idle_gap(bot, cursor, gap_end, bot_plan[-1][0], flat)
                        bot_plan.append((gap_raw, cursor, gap_end, "idle", True, False, [], []))
                        cursor = raw_start
                    else:
                        cursor = raw_start
                if (not sleep and cursor >= horizon and cursor > flat) or (until is not None and cursor >= until):
                    break
                seg_end = parse_time(norm_time(raw.get("end"), date_text)) if raw.get("end") else None
                if seg_end is not None and seg_end <= cursor:
                    later = seg_end + datetime.timedelta(days=1)
                    seg_end = later if later > cursor else None
                _texts, minutes = parse_steps(raw.get("steps"))
                parsed_steps = [{"text": t, "minutes": m} for t, m in zip(_texts, minutes)] if minutes else list(_texts)
                if minutes and state in ("do", "idle"):
                    seg_end = cursor + datetime.timedelta(minutes=sum(minutes))
                seg_end = self._limit(cursor, seg_end, sleep)
                if idle:
                    seg_end = min(seg_end, cursor + datetime.timedelta(minutes=MAX_IDLE_MINUTES))
                if until is not None:
                    seg_end = min(seg_end, until)
                bot_plan.append((raw, cursor, seg_end, state, idle, sleep, _texts, parsed_steps))
                cursor = seg_end
            kept_plans[bot] = (bot_plan, cursor, until)

        # 2. 为保留段预占新物品 ID
        thing_keys, item_keys = {}, {}
        if store is not None and shelf is not None:
            for bot, (bp, _, _) in kept_plans.items():
                for raw, _, _, state, _, _, _, _ in bp:
                    if state not in ("do", "idle"):
                        continue
                    for eff in raw.get("things") or ():
                        if isinstance(eff, dict) and eff.get("new") and eff.get("name"):
                            w = norm_step(eff.get("what"))
                            if w in START_STEPS and not (w == "原来就有" and (norm_kind(eff.get("kind")) not in MEASURED_KINDS or had_before(shelf.values(), clean_text(eff["name"], 30)) is not None)):
                                self._claim(thing_keys, str(eff["new"]).strip(), clean_text(eff["name"], 30), bot, store.reserve_id)
                    for eff in raw.get("items") or ():
                        if isinstance(eff, dict) and eff.get("new") and eff.get("name") and norm_step(eff.get("what"), CAT_ITEM) in ITEM_START_STEPS:
                            self._claim(item_keys, str(eff["new"]).strip(), clean_text(eff["name"], 30), bot, lambda: store.reserve_id(CAT_ITEM))

        # 3. 组装条目与 master 归属判定
        def _has_prior_master_out(before_dt: datetime.datetime) -> bool:
            return any(
                o_start < before_dt and o_raw.get("at_home") is False and "master" in [str(x) for x in (o_raw.get("with") or ())]
                for _, (op, _, _) in kept_plans.items() for o_raw, o_start, *_ in op
            )

        staged_by_bot: dict[str, tuple[list[dict], list[dict], datetime.datetime, datetime.datetime | None]] = {}
        for bot, (bot_plan, final_cursor, until) in kept_plans.items():
            staged_entries, staged_meta = [], []
            for raw, seg_start, seg_end, state, idle, sleep, _texts, parsed_steps in bot_plan:
                raw_with = [str(x) for x in (raw.get("with") or ())]
                with_list = [x for x in raw_with if x in bots and x != bot]
                raw_intent = str(raw.get("intent") or "").strip()
                intent = "" if idle else self.intent_id(raw.get("intent"), bot, raw_with)
                if intent in moves and not moves[intent]["done"]:
                    intent = ""
                training = self.training_id(raw.get("training"), bot)
                prev = staged_entries[-1] if staged_entries else self.world.latest_for(bot, seg_start)
                prev_m = bool(prev) and "master" in (prev.get("with") or ()) and not prev.get("sleep")
                origin_val = origin_of(raw.get("from"), bot, seed, intent=intent, training=training, frames=frames_data, cand_map=cand_map)
                seg_min = seg_start.hour * 60 + seg_start.minute
                near_t = any(abs(seg_min - tm) <= 20 for tm in timed_mins) or any(-600 <= (seg_start - ndt).total_seconds() <= 3600 for ndt in now_dts)
                prior_out = _has_prior_master_out(seg_start)
                allow_home_m = not (master_outside and not master_replied and not prior_out)
                seg_m_sleep = bool(master_sleeping) if ALLOW_STEP_MASTER_ACTING else bool(master_sleeping and not (6 <= seg_start.hour < 22 and (seg_start - flat).total_seconds() >= 7200))
                if not seg_m_sleep and not sleep and "master" in raw_with:
                    if ALLOW_STEP_MASTER_ACTING:
                        with_list.append("master")
                    elif not idle:
                        base_ok = bool(master_replied or intent in timed_ids or raw_intent in timed_ids or near_t or prior_out or self._intent_with_master(intent) or origin_val.get("kind") == "promise")
                        keep_m = (base_ok or master_outside or bool(prev_m and prev.get("at_home") is False)) if raw.get("at_home") is False else bool(allow_home_m and (base_ok or prev_m or (raw.get("meal") is True and raw.get("at_home") is True and not master_outside)))
                        if keep_m:
                            with_list.append("master")

                it_row = item_by_id_apply.get(str(origin_val.get("item") or "")) if isinstance(origin_val, dict) else None
                msg_copy = {k: raw.get(k) for k in ("send_msg", "msg_at", "msg_purpose", "msg_kind", "doing", "result", "state", "at_home", "meal")}
                msg_copy.update({"sleep": sleep, "idle": idle})
                _normalize_proactive_fields(msg_copy, prev_entry=prev, origin_mood_states=(it_row.get("mood_states") if isinstance(it_row, dict) else None))

                things_list = (self._thing_steps(raw.get("things"), thing_keys, shelf, bot) + self._item_steps(raw.get("items"), item_keys, shelf, bot, seg_place=str(raw.get("place") or ""))) if state in ("do", "idle") else []
                money_list = normalize_step_money_list(raw.get("money")) if state == "do" else []
                for eff in things_list + money_list:
                    if not _texts:
                        eff.pop("step", None)
                    else:
                        rno = step_no(eff.get("step"))
                        eff["step"] = (1 if str(eff.get("step") or "").strip() in ("0",) or str(eff.get("step") or "").strip().startswith("-") else len(_texts)) if rno <= 0 else max(1, min(rno, len(_texts)))

                rst = str(raw.get("stove") or "").strip().lower()
                stove_val = rst if (rst in ("charcoal", "wood") and raw.get("at_home") is not False and self.home == "海边小镇") else ""
                entry = {
                    "who": bot, "kind": "activity", "start": fmt_time(seg_start), "end": fmt_time(seg_end),
                    "place": raw.get("place"), "doing": raw.get("doing"),
                    "steps": None if (state == "sleep" or (idle and not parsed_steps) or raw.get("steps") is None) else parsed_steps,
                    "result": None if state != "do" else raw.get("result"),
                    "idle": idle, "sleep": sleep, "stove": stove_val, "importance": raw.get("importance"),
                    "send_msg": msg_copy["send_msg"], "msg_at": msg_copy["msg_at"], "msg_purpose": msg_copy["msg_purpose"], "msg_kind": msg_copy["msg_kind"],
                    "at_home": raw.get("at_home"), "meal": raw.get("meal"),
                    **({"lamp": True} if raw.get("lamp") in (True, "true") and not sleep else {}),
                    **({"kerosene": True} if raw.get("kerosene") in (True, "true") else {}),
                    **({"water": True} if raw.get("water") in (True, "true") and not sleep else {}),
                    "mood": str(raw.get("mood") or "").strip(), "outfit": clean_text(raw.get("outfit") or "", 100),
                    **({"outfit_tag": clean_text(raw.get("outfit_tag"), 20)} if clean_text(raw.get("outfit_tag"), 20) else {}),
                    "public": raw.get("public"), "with": with_list, "training": training, "intent": intent,
                    "origin": origin_val, "things": things_list, **({"money": money_list} if money_list else {}),
                    "seen_by": [bot] + with_list, "source": "step", "created": fmt_time(flat),
                }
                staged_entries.append(entry)
                staged_meta.append({"raw_with": raw_with, "seg_m_sleep": seg_m_sleep, "allow_home_m": allow_home_m})
            staged_by_bot[bot] = (staged_entries, staged_meta, final_cursor, until)

        # 4. 双人同行对称同步 master
        for _ in range(max(1, len(staged_by_bot))):
            synced = False
            for bot, (entries, metas, _, _) in staged_by_bot.items():
                for entry, meta in zip(entries, metas):
                    if "master" in entry["with"] or "master" not in meta["raw_with"] or meta["seg_m_sleep"] or entry.get("idle") or entry.get("sleep") or (entry.get("at_home") is not False and not meta["allow_home_m"]):
                        continue
                    has_p = False
                    for p in entry["with"]:
                        if p not in bots or p == bot:
                            continue
                        if p in staged_by_bot:
                            has_p = any(pe["start"] == entry["start"] and pe["end"] == entry["end"] and bot in pe["with"] and "master" in pe["with"] for pe in staged_by_bot[p][0])
                        else:
                            ss, se = parse_time(entry["start"]), parse_time(entry["end"])
                            if ss and se:
                                has_p = any(
                                    not is_event(it) and bot in [str(x) for x in (it.get("with") or ())] and "master" in [str(x) for x in (it.get("with") or ())]
                                    and (parse_time(it.get("start")) or datetime.datetime.max) <= ss and ((parse_time(it.get("end")) if it.get("end") else datetime.datetime.max) >= se)
                                    for d_txt in sorted({ss.date().isoformat(), se.date().isoformat()}) for it in self.world.entries(d_txt, p)
                                )
                        if has_p:
                            break
                    if has_p:
                        entry["with"].append("master")
                        if "master" not in entry["seen_by"]:
                            entry["seen_by"].append("master")
                        synced = True
            if not synced:
                break

        # 5. 主动消息去重并落库
        written, missed = {}, []
        for bot, (staged_entries, _, final_cursor, until) in staged_by_bot.items():
            _sanitize_proactive_nodes(staged_entries)
            if ask_q and ask_who == bot and ask_at_dt is not None:
                for entry in staged_entries:
                    trig = _trigger_time_of(entry) if entry.get("send_msg") else None
                    if trig is not None and abs((trig - ask_at_dt).total_seconds()) <= 600:
                        entry.update({"send_msg": False, "msg_at": "", "msg_purpose": "", "msg_kind": ""})
            rows, last_ok_end = [], tasks[bot]["start"]
            for entry in staged_entries:
                ss = parse_time(entry["start"])
                rec = self.world.add_entry(ss.date().isoformat(), entry)
                if rec is None:
                    break
                if entry.get("send_msg") and entry.get("msg_kind"):
                    self.world.patch_entry(ss.date().isoformat(), rec.get("id"), msg_kind=entry["msg_kind"])
                rows.append(rec)
                last_ok_end = parse_time(rec.get("end")) or last_ok_end
            cursor = last_ok_end if rows else tasks[bot]["start"]
            if until is not None and rows and cursor < until <= cursor + datetime.timedelta(minutes=FILL_STRETCH_MINUTES):
                last = rows[-1]
                last_s = parse_time(last.get("start"))
                if (last.get("idle") and last_s and (until - last_s).total_seconds() <= MAX_IDLE_MINUTES * 60) or (not last.get("sleep") and (until - cursor).total_seconds() <= 900):
                    self.world.update(str(last.get("start"))[:10], last.get("id"), end=fmt_time(until))
                    last["end"] = fmt_time(until)
                    cursor = until
                else:
                    pad_rec = self.world.add_entry(cursor.date().isoformat(), self._make_idle_gap(bot, cursor, until, last, flat))
                    if pad_rec is not None:
                        rows.append(pad_rec)
                        cursor = until
            written[bot] = rows
            if (until is None and cursor <= flat) or (until is not None and not rows):
                missed.append(self.label(bot) or bot)
        # 6. 可选主人清醒轨（segments.master）：仅 ALLOW_STEP_MASTER_ACTING=True 且主人未睡时落盘，绝不覆盖 manual/chat
        if ALLOW_STEP_MASTER_ACTING and not master_sleeping and isinstance(segments.get("master"), list) and segments["master"]:
            starts_all = [x["start"] for x in tasks.values() if isinstance(x, dict) and x.get("start")]
            m_base = min(starts_all) if starts_all else flat
            if isinstance(m_base, datetime.datetime) and m_base.tzinfo is not None:
                m_base = m_base.replace(tzinfo=None)
            m_horizon = max(m_base, flat) + datetime.timedelta(hours=self._horizon_hours())
            m_items = sorted(
                (x for x in segments["master"] if isinstance(x, dict)),
                key=lambda x: str(norm_time(x.get("start"), date_text) or ""),
            )
            m_rows = []
            m_cursor = m_base
            for raw in m_items[: self._max_segments()]:
                st_c = state_of(raw)
                if st_c == "sleep":
                    continue
                idle_m = st_c == "idle"
                seg_start = parse_time(norm_time(raw.get("start"), date_text)) if raw.get("start") else m_cursor
                if seg_start is None:
                    continue
                if seg_start < m_cursor:
                    seg_start = m_cursor
                if seg_start >= m_horizon and seg_start > flat:
                    break
                seg_end = parse_time(norm_time(raw.get("end"), date_text)) if raw.get("end") else None
                if seg_end is not None and seg_end <= seg_start:
                    later = seg_end + datetime.timedelta(days=1)
                    seg_end = later if later > seg_start else None
                _m_texts, m_mins = parse_steps(raw.get("steps"))
                m_steps = [{"text": t, "minutes": m} for t, m in zip(_m_texts, m_mins)] if m_mins else list(_m_texts)
                if m_mins and st_c in ("do", "idle"):
                    seg_end = seg_start + datetime.timedelta(minutes=sum(m_mins))
                seg_end = self._limit(seg_start, seg_end, False)
                if idle_m:
                    seg_end = min(seg_end, seg_start + datetime.timedelta(minutes=MAX_IDLE_MINUTES))
                if seg_end <= seg_start:
                    continue
                # 绝不与已有明确区间或未结束睡眠段重叠；无 end 的清醒前段自动收口到新段起点
                overlap = False
                open_to_close: list[tuple[str, str]] = []
                for d_txt in sorted({
                    (seg_start.date() - datetime.timedelta(days=1)).isoformat(),
                    seg_start.date().isoformat(),
                    seg_end.date().isoformat(),
                }):
                    for ex in self.world.entries(d_txt, "master"):
                        if is_event(ex) or real_stop(ex):
                            continue
                        es = parse_time(ex.get("start"))
                        if es is None:
                            continue
                        if ex.get("end"):
                            ee = parse_time(ex.get("end"))
                            if ee is not None and es < seg_end and ee > seg_start:
                                overlap = True
                                break
                        elif is_sleep(ex):
                            # 快捷指令未结束睡眠段，死锁绝不覆盖
                            if es < seg_end:
                                overlap = True
                                break
                        else:
                            # 无 end 的普通清醒段：早于新段起点则自动收口到 seg_start，否则算碰撞跳过
                            if es < seg_start:
                                if ex.get("id"):
                                    open_to_close.append((d_txt, str(ex["id"])))
                            elif es < seg_end:
                                overlap = True
                                break
                    if overlap:
                        break
                if overlap:
                    m_cursor = max(m_cursor, seg_end)
                    continue
                for od, oid in open_to_close:
                    self.world.update(od, oid, end=fmt_time(seg_start))
                raw_with_m = [str(x) for x in (raw.get("with") or ())]
                m_with = [x for x in raw_with_m if x in bots]
                m_entry = {
                    "who": "master", "kind": "activity",
                    "start": fmt_time(seg_start), "end": fmt_time(seg_end),
                    "place": raw.get("place") or "", "doing": raw.get("doing") or "",
                    "steps": None if ((idle_m and not m_steps) or raw.get("steps") is None) else m_steps,
                    "result": None if st_c != "do" else raw.get("result"),
                    "idle": idle_m, "sleep": False,
                    "send_msg": False, "msg_at": "", "msg_purpose": "", "msg_kind": "",
                    "at_home": raw.get("at_home"), "meal": bool(raw.get("meal")),
                    "public": raw.get("public") or "",
                    "with": m_with,
                    "seen_by": ["master"] + m_with,
                    "source": "step", "created": fmt_time(flat),
                }
                rec = self.world.add_entry(seg_start.date().isoformat(), m_entry)
                if rec is not None:
                    m_rows.append(rec)
                m_cursor = seg_end
            if m_rows:
                written["master"] = m_rows

        _dedup_joint_proactive(written, now=flat, world=self.world)
        self._apply_intent_moves(moves, written, flat)
        self._record_used_origins(date_text, written, frames_data, foiled=(win_seed or {}).get("foiled"))
        return written, missed

    def _live_inventory_state(self, tasks: dict | None, flat: datetime.datetime, shelf) -> dict:
        """提取实时燃料、油量、补给船未领与煤油灯余量，供纯结构化校验与环境感知使用。"""
        ctx = getattr(self, "_last_live_ctx", None)
        win_start = min((x["start"] for x in (tasks or {}).values() if isinstance(x, dict) and x.get("start")), default=None) or flat
        if not isinstance(ctx, dict) or not ctx.get("has_inventory"):
            lbl_map = (
                {b: (self.label(b) or b) for b in (self.raw_log.enabled_bots() or ())}
                if self.raw_log is not None else None
            )
            ctx = build_live_context(
                start=win_start,
                end=max(win_start, flat) + datetime.timedelta(hours=self._horizon_hours()),
                home=self.home,
                weather_of=self._weather_text_of(),
                world=self.world,
                store=getattr(self, "things", None),
                shelf=shelf,
                money=getattr(self, "money", None),
                companion=getattr(self, "companionship", None),
                labels=lbl_map,
                frames=self._frames(),
                archive=self._archive(),
            )
        lamp_ok = True
        if self.home == "海边小镇":
            try:
                ll = supply_mod.lamp_left(win_start, self.world, self._weather_text_of(), self.home)
                if ll is not None and ll <= 0.05:
                    lamp_ok = False
            except Exception:
                pass
        return {
            "charcoal_g": float(ctx.get("charcoal_g") or 0.0) if ctx.get("has_inventory") else 999.0,
            "wood_kg": float(ctx.get("wood_kg") or 0.0) if ctx.get("has_inventory") else 40.0,
            "hardwood_kg": float(ctx.get("hardwood_kg") or 0.0) if ctx.get("has_inventory") else 20.0,
            "oil_ml": float(ctx.get("oil_ml") or 0.0) if ctx.get("has_inventory") else None,
            "ship_unpicked": bool(ctx.get("ship_unpicked")),
            "lamp_ok": lamp_ok,
            "ctx": ctx,
        }

    def _recent_wood_sources(self, win_start: datetime.datetime, days: int = 5) -> list[str]:
        """按结构化 items.weather.fuel_source 查最近几次新弄回炉柴的来源（用于轮换避重）。"""
        out: list[str] = []
        for back in range(days, -1, -1):
            d_str = (win_start.date() - datetime.timedelta(days=back)).isoformat()
            for e in self.world.entries(d_str):
                if real_stop(e):
                    continue
                en_t = parse_time(e.get("start")) or parse_time(e.get("end"))
                if en_t is None or en_t > win_start:
                    continue
                for eff in (e.get("things") or []) + (e.get("items") or []):
                    if not isinstance(eff, dict) or not (eff.get("new") or str(eff.get("what") or "") in ITEM_START_STEPS):
                        continue
                    kd = clean_text(eff.get("kind"), 10)
                    purp = str(eff.get("purpose") or "").strip()
                    if kd not in weathering.STOVE_WOOD_KINDS and purp != "fuel":
                        continue
                    src = weathering.clean_conditions(eff.get("weather")).get("fuel_source")
                    if src:
                        out.append(src)
        return out

    def _seaside_living_nudges(self, tasks: dict | None, flat: datetime.datetime, shelf) -> str:
        """委托当前住处场景包（scenarios/seaside.py）生成船居实况催办。"""
        pack = get_scenario(self.home)
        if not callable(pack.nudge_builder):
            return ""
        win_start = min((x["start"] for x in (tasks or {}).values() if isinstance(x, dict) and x.get("start")), default=None) or flat
        inv = self._live_inventory_state(tasks, flat, shelf)
        ctx = inv["ctx"]
        store = getattr(self, "things", None)
        inv_snap = store.inventory_snapshot(win_start, shelf) if (store is not None and hasattr(store, "inventory_snapshot")) else {}
        recent_sources = self._recent_wood_sources(win_start)
        last_src = recent_sources[-1] if recent_sources else ""
        inv_merged = {
            **inv,
            "fresh_food_count": inv_snap.get("fresh_food_count", 0),
            "cooked_food_count": inv_snap.get("cooked_food_count", 0),
            "last_wood_label": weathering.FUEL_SOURCE_LABELS.get(last_src, last_src) if last_src else "",
        }
        text_of = self._weather_text_of()
        th_win = weather_mod.cabin_temp_info(win_start, self.world, text_of, self.home)
        wsum = store.water_summary(shelf, win_start) if (store is not None and shelf is not None and hasattr(store, "water_summary")) else None
        f5 = {}
        if wsum and wsum.get("outdoor_vessels"):
            r_min_t, r_max_w, r_max_r, r_max_l = float(ctx.get("min_temp") or 18.0), float(ctx.get("max_wind") or 0.0), float(ctx.get("max_rain") or 0.0), float(ctx.get("max_liquid_rain") or 0.0)
            cur_h = win_start.replace(minute=0, second=0, microsecond=0)
            end_h = win_start + datetime.timedelta(hours=5)
            while cur_h < end_h:
                hh = weather_mod.day_hours(cur_h.date().isoformat(), text_of(cur_h.date()), self.home)[cur_h.hour]
                r_min_t = min(r_min_t, float(hh.get("temp", r_min_t)))
                r_max_w = max(r_max_w, float(hh.get("wind", 0)))
                rm = float(hh.get("rain", 0.0))
                r_max_r = max(r_max_r, rm)
                if not hh.get("snow"):
                    r_max_l = max(r_max_l, rm)
                cur_h += datetime.timedelta(hours=1)
            f5 = {"min_temp": r_min_t, "max_wind": r_max_w, "max_rain": r_max_r, "max_liquid_rain": r_max_l}
        ll = supply_mod.lamp_left(win_start, self.world, text_of, self.home)
        tin_yuan = ctx.get("tin_box_yuan")
        has_earn_48h = False
        money_book = getattr(self, "money", None)
        if money_book is not None:
            try:
                snap_m = money_book.snapshot(win_start, self.world)
                bal = ((snap_m.get("accounts") or {}).get("tin_box") or {}).get("balance")
                if bal is not None:
                    tin_yuan = float(bal)
                c48 = win_start - datetime.timedelta(hours=48)
                has_earn_48h = any(
                    isinstance(r, dict) and r.get("kind") == "earn"
                    and str(r.get("reason") or "").lower() in ("work", "salvage", "sell")
                    and (parse_time(r.get("at")) or datetime.datetime.min) >= c48
                    for r in (snap_m.get("records") or [])
                )
            except Exception:
                pass
        return pack.nudge_builder(
            win_start=win_start,
            horizon_hours=self._horizon_hours(),
            ctx=ctx,
            inv=inv_merged,
            cabin_temp=th_win,
            water_summary=wsum,
            world_index=get_world_index(self.world, win_start, window_days=4),
            lamp_left_hours=ll,
            tin_box_yuan=tin_yuan,
            has_earn_48h=has_earn_48h,
            autonomous_sell_limit=AUTONOMOUS_SELL_LIMIT,
            weather_future_5h=f5,
        )

    def _record_used_origins(
        self,
        default_date: str,
        written: dict,
        frames_data: list[dict] | None = None,
        foiled: list | None = None,
    ) -> None:
        if self.seed_log is None or not written:
            return
        by_day: dict[str, dict[str, list]] = {}
        for bot, rows in (written or {}).items():
            for row in rows or []:
                if not isinstance(row, dict) or real_stop(row):
                    continue
                d_str = str(row.get("start") or "")[:10] or default_date
                by_day.setdefault(d_str, {}).setdefault(bot, []).append(row)
        arc = self._archive()
        for d_str, day_written in by_day.items():
            try:
                day_foiled = foiled if d_str == default_date else None
                self.seed_log.record_used(
                    d_str, day_written, frames=frames_data, foiled=day_foiled, archive=arc,
                )
            except Exception:
                logger.warning("[super_enhance/step] 记录当日已采用活动与归档失败", exc_info=True)
