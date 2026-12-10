"""海边小镇船屋场景包：集中管理地点分区、提示词本地化、起居常识与船居实况催办。"""

from __future__ import annotations

import datetime
import math
from typing import Any

from . import PlaceZone, ScenarioPack, register

SEASIDE_HOME = "海边小镇"

SEASIDE_ZONES = PlaceZone(
    indoor_tokens=(
        "船舱", "船屋", "砖炕", "火炕", "矮桌", "灶台", "灶边", "柴炉", "炭炉",
        "床铺", "地铺", "吊床", "储物舱", "舱底", "舱门", "舷窗", "书架", "衣箱",
    ),
    deck_tokens=("甲板", "船头", "船尾", "船顶", "船篷", "船舷", "棚下", "柴架", "晾晒架"),
    outdoor_home_tokens=("栈桥", "船屋旁", "船边"),
    route_tokens=("路上", "往船屋", "回船屋", "走回", "快艇", "划船", "小船", "下船", "上岸"),
)

SEASIDE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("at_home 是这段她人在不在宿舍（屋里、院子、廊下、门口、后头小屋都算 true；出了宿舍去别处、走在路上都算 false）",
     "at_home 是这段她人在不在家（家是主人住的船屋：船舱里、甲板上、船头船尾都算 true；在打捞船上干活、下了船去码头和镇上、下水、走在路上都算 false）"),
    ("在宿舍里换个屋子不用单写", "在船屋上从船舱到甲板不用单写"),
    ("不在宿舍的写那个地方，例如「镇外梯田的农家灶房」", "不在船屋上的写那个地方，例如「打捞船的船舱」「码头的晒鱼场」"),
    ("（矮桌、柜格、案上、灶上、水盆、书架、窗台……）", "（矮桌、案板、灶上、水盆、舷窗台、吊篮……）"),
    ('{"area": "堂屋", "at": "矮桌", "detail": "桌角"}', '{"area": "船舱", "at": "矮桌", "detail": "桌角"}'),
    ('{"area": "灶房", "at": "案上", "detail": "竹筛里"}', '{"area": "船舱灶台边", "at": "案板", "detail": "竹筛里"}'),
    ('{"area": "灶房", "at": "柜格", "detail": ""}', '{"area": "船舱灶台边", "at": "灶台", "detail": ""}'),
    ('{"area": "卧房", "at": "针线笸箩", "detail": ""}', '{"area": "船舱床铺边", "at": "针线笸箩", "detail": ""}'),
    ('{"area": "堂屋", "at": "书架", "detail": "第二格"}', '{"area": "船舱", "at": "矮桌", "detail": "抽屉"}'),
    ('{"area": "灶房", "at": "水盆", "detail": ""}', '{"area": "船舱灶台边", "at": "水盆", "detail": ""}'),
    ('{"area": "灶房", "at": "灶台", "detail": "锅里"}', '{"area": "船舱灶台边", "at": "灶上", "detail": "锅里"}'),
    ('{"area": "卧房", "at": "矮桌", "detail": ""}', '{"area": "船舱", "at": "矮桌", "detail": ""}'),
    ("剩菜盖好搁灶上或柜格，点心、糖搁堂屋柜里或盒子里，米面调料在灶房柜格",
     "剩菜盖好搁灶上，点心、糖搁船舱盒子里，米面调料搁在船舱灶台边，晒的鱼干挂在甲板上"),
    ("摆在桌上大家一起吃的、留给主人温着还没端过去的，area 照常写屋子",
     "摆在桌上大家一起吃的、留给主人温着还没端过去的，area 照常写船舱"),
    ("（人在外面、还没回宿舍）", "（人在外面、还没回船屋）"),
    ("「从温泉街往宿舍走，回去给主人做饭」", "「从集市往船屋走，回去给主人做饭」"),
    ("说好在社务所等，后来人已经回了宿舍", "说好在打捞船上等，后来人已经回了船屋"),
    ("晚饭后跟主人去温泉街夜市，挨个摊子逛一圈、跟着他挤一回人堆",
     "晚饭后跟主人去码头看补给船卸货，挨个货摊看一圈、跟着他挤一回人堆"),
    ("比如逛夜市逛到一半换个摊子", "比如在集市逛到一半换个摊子"),
    ("在足汤先擦干脚、穿好鞋", "在海里先游回岸边、拧干衣裳"),
    ("坐着摩天轮得等它转完下来（丛雨能穿墙、能飘，可以直接飘下来；亚托莉不行）",
     "划着船在海上得先把船划回码头（丛雨能飘，可以直接飘回来；亚托莉不行）"),
    ("晚饭后陪她去夜市", "晚饭后陪她去海萤湾"),
    ("「10-17 晚上逛夜市时主人问她钱是哪来的", "「那天晚上在集市上主人问她钱是哪来的"),
    ("陪主人进山看红叶", "陪主人去海萤湾看海水发光"),
    ("「要不要去后山」", "「要不要去海鸥岩」"),
    ('"text": "练成收放之前不许出藏经阁", "public": "在藏经阁闭关练功"',
     '"text": "天黑以后不许一个人去防波堤尽头", "public": "在船屋上待着"'),
    ('例如"在藏经阁闭关练功"、"出门吃饭了"', '例如"在打捞船上干活"、"出门吃饭了"'),
    ('"text": "去鹈茅学院上课", "why"', '"text": "去上课", "why"'),
    ("主人在商店街豆腐店买的", "主人在集市上买的"),
    ("，人不在宿舍", "，人不在船屋上"),
    ("离开宿舍往外走那一段", "离开船屋往外走那一段"),
    ("只在院子廊下走动或门口几步路丢个东西不算正式出门", "只在自家甲板船头走动或下船几步路丢个垃圾不算正式出门"),
    ("从外头回到宿舍时", "从外头回到船屋时"),
    ("在宿舍卧房睡觉", "在船舱睡觉"),
    ("卧房床铺边", "船舱床铺边"),
    ("留张字条压在堂屋矮桌上", "留张字条压在船舱矮桌上"),
    ("你刚出了宿舍", "你刚下了船屋"),
    ("你刚回到宿舍", "你刚回到船屋"),
)

LIVING_NOTE = (
    "共同生活与当家分工：主人是这条船屋与打捞所真正的当家人（船长），丛雨外人看不见、无法独自对外交易，亚托莉是打下手的机器人搭档。\n"
    "家里动用攒下的钱置办大件（如买过冬厚衣、换厚棉被、修船屋大设施）、接镇上人的正经打捞委托单、拆看捞上来的上锁铁盒或封口旧物，都必须等主人拿主意拍板，绝不越俎代庖替主人定完干完。\n"
    "发出去请主人拿主意的事（待拍板事项 d 编号）在主人明确回话前一直保持挂起等待：没回复绝不等于“默认同意她自己看着办”，等待期间只做生火、打水、看船、简单糊口等日常维持，等主人一句话发下来再推进。\n"
    "知道主人在附近或醒着时，遇上做饭吃什么、钱先花在哪、新鲜发现，自然去问主人或拉主人一起；主人明确休息时，考虑声音与留饭保温，待问的事先记下等他醒后再问。"
)

LIFECYCLE_RULES = (
    "日常起居与物品自然常识：\n"
    "- 当家分工硬边界：主人管大头钱袋、定大件采买与打捞接单；丛雨外人看不见无法独自对外办事，亚托莉打下手。"
    "钱（人民币）分主人钱包、船舱矮桌抽屉公用铁盒（p157）与各自零花；出门采买先从铁盒拿钱，回来余钱放回铁盒；没经主人点头不买厚冬衣/厚棉被等大件，不私接深水委托，上锁铁盒与封口旧物留等主人拆看；主人没点菜时她俩自己熬粥烤薯简单糊口。\n"
    "- 做饭与燃料：stove（charcoal 小炭炉扣闷炭 / wood 柴炉扣干柴 / 空）、cook（fry 煎炒须有食用油）；闷炭稀缺，须烧粗硬木专门闷灭或去煮盐棚帮工换/柴料场买，不自动产炭。\n"
    "- 保鲜与剩菜：活水产吊海里活养；盐/糖/醋/酱/油封须真有耗材；炉烘烟熏须同段开火；灰沙埋蛋薯须备草木灰或干沙；馊坏剩菜扔掉重做，给睡着主人留饭保温。\n"
    "- 厨余与用水：湿厨余白天顺路倒去高地垃圾棚，鱼内脏可作诱饵；淡水桶炊饮、杂用盆洗漱，无洗涤剂海水直接船尾泼海，仅重油污与排泄污物入带盖污水桶送高地。"
)

STEP_LIFECYCLE_RULES = (
    "日常起居与物品自然常识：\n"
    "- 柴炉区分细枝引火（枯落枝、刨花，烧完化灰不出炭）与粗硬木劈柴（清倒树、菜地老果枝、船坞厚实木边角、柴料场硬柴，可耐烧留红炭）；微潮树枝鞋袜可炉边烘干，未劈整段原木须劈开再进炉；灰沙埋鲜蛋姜薯须家里备有炉灰或干沙。\n"
    "- 零碎厨余先集中收好、白天上岸顺路倒去高地垃圾棚，不拿旧报纸包汤水湿垃圾，也不必半夜专程跑山坡；鱼内脏、虾壳、烂果可留作捕蟹笼诱饵或钓鱼饵。\n"
    "- 用水按自然常识区分饮用炊事淡水桶与洗漱杂用盆即可：不含化学洗涤剂的海水搓衣水、冲海盐泥沙水、擦甲板水直接在船尾泼回海里，淘米水可留着洗油碗或浇坡地菜畦，仅重油污与排泄污物进带盖污水桶送高地卫生点。"
)

CHAT_LIFECYCLE = (
    "物品与日常：聊起做过、买过、吃过的事顺着已经发生的日常与家里现存的东西说，尚未到时刻的安排不算已经做完；"
    "钱（人民币）分主人大头钱包、船舱抽屉公用铁盒与各自零花，没经主人点头不能动他的大钱，买东西花钱照真实账面和物价说；"
    "船屋小炭炉烧闷炭做饭烧水，闷炭金贵稀缺、绝非源源不断（煮盐棚并非天天开锅且余炭常早被别人换光，碰巧赶上帮工一回也顶多换一小捧约300~500克；自家柴炉烧枯枝灰多炭少几乎闷不出炭，仅偶烧硬木能夹出一两小块；只留作做饭烧水，不拿来干烧暖屋），"
    "活水产可吊船舷海里活养，起居随手自然，不必向主人报库存数字或背规则。"
)

_FRESH_FOOD_KINDS = frozenset({
    "生鱼虾水产", "生肉禽肉", "生内脏", "禽蛋类", "鲜水豆腐", "豆干千张",
    "娇嫩细叶菜", "耐储大叶菜", "茄果瓜豆菜", "菌菇类", "耐储根茎瓜菜",
})
_COOKED_FOOD_KINDS = frozenset({"熟菜炒菜", "熟汤羹粥", "熟肉卤味"})


def build_seaside_nudges(
    *,
    win_start: datetime.datetime,
    horizon_hours: float,
    ctx: dict[str, Any],
    inv: dict[str, Any],
    cabin_temp: dict[str, Any],
    water_summary: dict[str, Any] | None,
    world_index: Any,
    lamp_left_hours: float | None,
    tin_box_yuan: float | None,
    has_earn_48h: bool,
    autonomous_sell_limit: float = 50.0,
    weather_future_5h: dict[str, float] | None = None,
) -> str:
    """数据驱动生成船居实况催办（替代原 step.py 317 行过程式 _seaside_living_nudges）。"""
    win_end = win_start + datetime.timedelta(hours=max(1.0, float(horizon_hours)))
    hours_spanned = {(win_start + datetime.timedelta(hours=h)).hour for h in range(int(math.ceil(horizon_hours)) + 1)}
    is_daytime = bool(hours_spanned & set(range(7, 19)))
    nudges: list[str] = []

    recent_wood = world_index.has_stove_within(win_start, hours=4.0, stove="wood") if world_index else False
    wood_count_30h = world_index.count_stove_within(win_start, hours=30.0, stove="wood") if world_index else 0
    fetched_water_36h = world_index.has_water_fetch_within(win_start, hours=36.0) if world_index else False

    # 1. 柴炉取暖、补柴安全线（30kg）与闷炭安全线（500g）
    if ctx.get("has_weather"):
        min_temp = float(ctx["min_temp"]) if ctx.get("min_temp") is not None else 18.0
        max_rain = float(ctx.get("max_rain") or 0.0)
        evening = win_start.hour >= 17 or win_end.hour >= 18 or win_start.hour < 6
        freezing = min_temp <= 6.0
        chilly = freezing or min_temp <= 13.5 or (evening and min_temp <= 15.5) or (max_rain >= 0.3 and min_temp <= 16.0)
        cabin_cool = cabin_temp.get("mode") != "burning" and float(cabin_temp.get("delta") or 0.0) < 2.5

        rot = f"（上一回刚用过「{inv['last_wood_label']}」，这次换条门路）" if inv.get("last_wood_label") else ""
        hw = "（家里缺能闷炭的硬木粗柴 `fuel_size=\"split\"`，优先弄硬木劈柴/船坞实木边角）" if inv.get("hardwood_kg", 0) <= 0 else ""
        wood_ways = (
            f"换着路子弄柴{rot}{hw}：①接清倒树/剪老果木短工(`pruning`/`split`)；"
            "②船坞帮老船匠换硬木船料边角(`workshop`/`split`)或刨花(`kindling`)；"
            "③柴料场买或换干硬柴/湿原木(`supplier`/`split`/`log`)；"
            "④灯塔/观景台/信号塔山路拾枯枝(`land_deadwood`)；"
            "⑤退潮漂流物湾高潮线拾晒透干陆枝(`drift_unknown`)"
        )

        wood_kg = float(inv.get("wood_kg") or 0.0)
        charcoal_g = float(inv.get("charcoal_g") or 0.0)
        if freezing:
            if cabin_cool and not recent_wood:
                if wood_kg > 0:
                    nudges.append(
                        f"- 严寒生炉过冬：屋外约 {min_temp:.0f}℃、船舱约 {cabin_temp['cabin']:.0f}℃（{cabin_temp.get('stove_desc', '')}），"
                        "顺着冷意抱干柴生旺柴炉暖舱（段上必填 \"stove\": \"wood\"），睡前压火留余温。"
                    )
                else:
                    bed = "被褥" if ctx.get("has_thick_quilt") else "薄被和旧毛毯"
                    nudges.append(
                        f"- 严寒断柴转折：屋外约 {min_temp:.0f}℃、干柴烧空了——白天无大雨大雪就{wood_ways}（ops 写 new 入库公斤数）再生炉；夜深裹紧{bed}，明早先弄柴。"
                    )
            if not ctx.get("has_winter_gear") and 8 <= win_start.hour <= 16 and max_rain < 1.0:
                nudges.append(
                    "- 单衣过冬与请示当家人：天冷且船屋缺厚冬衣和厚棉被——未经主人点头绝不擅买大件！白天先去打听价钱，用 ask_master(kind=\"decision\", topic=\"winter_gear\") 报主人拍板。"
                )
        elif chilly and cabin_cool and not recent_wood:
            if wood_kg > 0:
                nudges.append(
                    f"- 天凉生炉暖舱：船舱返潮发冷（最低约 {min_temp:.0f}℃），坐着觉冷时起身生柴炉暖舱（必填 \"stove\": \"wood\"），睡前压火。"
                )
            else:
                nudges.append(
                    f"- 天凉缺柴转折：船舱发冷（约 {min_temp:.0f}℃）且干柴烧空——白天无大雨就{wood_ways}（ops 写 new 入库），夜深多裹铺盖明早弄柴。"
                )

        if 7 <= win_start.hour <= 16 and max_rain < 2.5:
            if (chilly or min_temp <= 15.0) and 0 < wood_kg < 30.0:
                unsplit = "屋里已堆着未劈原木，可直接花大半天劈成硬木劈柴；" if ctx.get("has_unsplit_wood") else ""
                nudges.append(
                    f"- 提前囤满过冬大柴垛（安全线 30kg）：可用干柴仅余 {wood_kg:.1f}kg，{unsplit}趁白天没大雨集中囤足 80~150kg 过冬硬柴（{wood_ways}）。"
                )
            if 0 < charcoal_g < 500.0:
                nudges.append(
                    f"- 提前备足闷炭（安全线 500g）：灶台闷炭仅余 {charcoal_g:.0f}g，白天可去煮盐棚帮工换炭、柴料场问买，或烧硬木粗柴未化灰时夹红炭闷存（到手再写 new 入库）。"
                )

    if wood_count_30h >= 2 and not ctx.get("has_stove_ash"):
        nudges.append("- 炉膛积灰：这两天烧过几回柴炉、家里还没存干灰，生火前或白天可顺手清炉膛筛存草木灰。")

    # 2. 正餐前菜篮断鲜
    if inv.get("fresh_food_count", 0) == 0 and inv.get("cooked_food_count", 0) < 2 and bool(hours_spanned & {9, 10, 11, 15, 16, 17}):
        nudges.append(
            "- 菜篮无鲜菜：除米面干货调料外已无鲜鱼鲜菜鲜蛋——主人没点头吃之前别擅自花钱买菜或提前下锅；点头后排亚托莉出门去集市买菜（at_home=false，不排丛雨独自去集市）或退潮去礁石滩撬海货/钓鱼。"
        )

    # 3. 储水桶物理实况闭环
    max_rain_w = float(ctx.get("max_rain") or 0.0)
    max_liq_w = float(ctx["max_liquid_rain"]) if ctx.get("max_liquid_rain") is not None else max_rain_w
    max_wind_w = float(ctx.get("max_wind") or 0.0)
    if water_summary and water_summary.get("vessels"):
        f5 = weather_future_5h or {}
        r_min_t = float(f5.get("min_temp", ctx.get("min_temp") or 18.0))
        r_max_w = float(f5.get("max_wind", max_wind_w))
        r_max_r = float(f5.get("max_rain", max_rain_w))
        r_max_l = float(f5.get("max_liquid_rain", max_liq_w))
        for ov in water_summary.get("outdoor_vessels") or []:
            risks: list[str] = []
            freeze_pt = -2.0 if ov.get("quality") == "salty" else -0.5
            if ov.get("liters", 0) > 0.05 and r_min_t <= freeze_pt:
                risks.append("气温将跌破冰点，露天桶会结冰")
            if ov.get("open_lid") and r_max_w >= 6.0 and (ov.get("liters", 0) > 0.05 or r_max_r >= 0.3):
                risks.append("风力≥6级，敞口会灌咸浪沫毁水")
            elif ov.get("open_lid") and ov.get("quality") == "clean" and r_max_l >= 0.3:
                risks.append("要下雨，敞口干净水会混进生雨水降级，须盖严或拎回舱")
            elif ov.get("open_lid") and ov.get("quality") == "clean" and r_max_r >= 0.3:
                risks.append("要落雪，敞口干净水会落雪结冰碴，须盖严或拎回舱")
            eff_w = 12 if ov.get("liters", 0) >= 8.0 else 8
            if r_max_w >= eff_w + int(ov.get("tied") or 0) + (2 if ov.get("exposure") == "semi" else 0):
                risks.append(f"风力达 {int(r_max_w)} 级有吹翻吹走风险")
            if risks:
                nudges.append(f"- 露天水桶实况：{ov['name']}({ov['id']}，在{ov.get('place') or '甲板'})——{'；'.join(risks)}；要防护写挪地方或盖严。")
        for tv in water_summary.get("tipped_vessels") or []:
            nudges.append(f"- 水桶吹翻：{tv['name']}({tv['id']})被风吹翻，须先扶起挪回才能装水。")
        for sv in water_summary.get("salty_vessels") or []:
            if (sv.get("moved") or {}).get("sea"):
                nudges.append(f"- 水桶落海：{sv['name']}({sv['id']})被刮进海里，捞回涮净重打前没法用。")
            else:
                nudges.append(f"- 咸水污染：{sv['name']}({sv['id']})灌了咸浪沫（煮沸去不了盐），只能杂用或倒掉刷净重打。")
        for fv in water_summary.get("frozen_vessels") or []:
            if float(fv.get("ice") or 0) >= 0.7:
                nudges.append(f"- 水桶冻实：{fv['name']}({fv['id']})冻厚没法舀，须搬回炉边化冻。")

        if water_summary.get("empty_all"):
            if is_daytime:
                rain_tip = "或把空桶放甲板敞口接雨水再滤净烧开" if (max_liq_w >= 0.3 and max_wind_w < 6.0) else ""
                nudges.append(f"- 淡水彻底耗空：严禁凭空熬粥煮汤泡茶！先吃干粮，白天排亚托莉出门去蓄水塔/老井/车站打水（at_home=false, water=true）{rain_tip}。")
            else:
                nudges.append("- 夜间淡水已空：今夜严禁凭空熬粥煮汤泡茶，先吃干粮，明早头一件事打水。")
        elif water_summary.get("all_frozen"):
            nudges.append(f"- 淡水全冻实（约 {water_summary.get('frozen_usable_l', 0):.0f}L）：化冻前严禁凭空煮汤熬粥，先搬回炉边化冻。")
        elif float(water_summary.get("clean_l") or 0) <= 0.5 and float(water_summary.get("raw_rain_l") or 0) > 0.5:
            nudges.append(f"- 仅剩生雨水（约 {water_summary['raw_rain_l']:.0f}L）：不能生喝，须沉淀滤净并烧开后饮用做饭。")
        elif water_summary.get("low_clean") and is_daytime:
            rain_tip = "或用空桶去甲板接雨水再烧开" if (max_liq_w >= 0.3 and max_wind_w < 6.0) else "（大风天别敞口接咸雨水）"
            nudges.append(f"- 淡水快见底（仅余约 {water_summary.get('clean_l', 0):.0f}L 干净水）：白天排亚托莉出门打水补满（water=true）{rain_tip}。")
    elif not fetched_water_36h and is_daytime:
        if max_liq_w >= 0.3 and max_wind_w < 6.0:
            nudges.append("- 淡水见底逢雨：近两天没补淡水且风小落雨，可放空桶甲板接雨滤净烧开（water=true）。")
        else:
            nudges.append("- 淡水见底：近两天没打水，白天排亚托莉拎桶去蓄水塔/老井/车站打水回来（at_home=false, water=true）。")

    # 4. 煤油灯见底
    if (win_start.hour >= 18 or win_end.hour >= 19 or win_start.hour < 5) and lamp_left_hours is not None and 0.05 < lamp_left_hours <= 4.0:
        nudges.append("- 油灯见底：煤油灯油壶快见底（只够省着点一晚），细活早点收手吹灯，靠炉火微光聊天。")

    # 5. 公用铁盒余钱偏紧（<30 元且 48h 无进账）
    if is_daytime and tin_box_yuan is not None and float(tin_box_yuan) < 30.0 and not has_earn_48h:
        nudges.append(
            f"- 铁盒余钱偏紧（仅余约 {tin_box_yuan:.0f} 元且近两天无进账）：白天可浅水打捞废铜、扛废金属去收购站卖钱（≤{int(autonomous_sell_limit)}元自主）或接零活。"
        )

    if not nudges:
        return ""
    return "船居实况与待办转折（按眼下真实现况触发，挑合时宜的自然融进段落动作与心情里，别写成机械汇报）：\n" + "\n".join(nudges)


SEASIDE_PACK = register(ScenarioPack(
    home=SEASIDE_HOME,
    zones=SEASIDE_ZONES,
    word_replacements=SEASIDE_REPLACEMENTS,
    lifecycle_rules=LIFECYCLE_RULES,
    step_lifecycle_rules=STEP_LIFECYCLE_RULES,
    chat_lifecycle_note=CHAT_LIFECYCLE,
    living_note=LIVING_NOTE,
    has_tide=True,
    has_supply_ship=True,
    has_lamp_oil=True,
    has_heat_map=True,
    cold_snap_dates={"start": "2026-11-17"},
    nudge_builder=build_seaside_nudges,
))
