"""补给船船期、镇上柴油发电与船屋唯一煤油灯（V3 重写：复用 WorldIndex 单次扫盘）。"""

from __future__ import annotations

import datetime
import hashlib
import random

from . import weather as weather_mod
from .world_index import get_world_index

ANCHOR = datetime.date(2026, 11, 1)
GAP_DAYS = (3, 5)
ARRIVE_HOURS = (9, 11)
DELAY_WIND = 7
GALE_WIND = 8
MAX_DELAY = 3
DIESEL_NIGHTS = 3
KEROSENE_NIGHTS = 6
POWER_HOURS = (18, 21)

LAMP_OIL = True
LAMP_HOURS = 20
LAMP_CAP = 30
LAMP_NIGHT = 4
LAMP_SINCE = datetime.datetime(2026, 11, 6, 21, 0)
STORE_KEROSENE_HOURS = 8
STORE_KEROSENE_TWIST = "拎着空油壶去坡上杂货铺打回一壶煤油，顺手带了一小盒火柴"
EXTRAS_SINCE = datetime.date(2026, 11, 10)
NOTHING_SPECIAL = "没什么特别的，领了配给就回"

RATION_STAPLE = (("米", 1.0), ("面", 0.8), ("米和面", 0.6), ("番薯干", 0.4), ("粗面粉", 0.4))
RATION_EXTRA = (
    ("鱼罐头", 0.8), ("肉罐头", 0.6), ("水果罐头", 0.3), ("豆子", 0.7), ("盐", 0.5), ("糖", 0.4), ("食用油", 0.6),
    ("酱油", 0.4), ("压缩饼干", 0.4), ("奶粉", 0.2), ("茶叶", 0.3), ("咸菜", 0.4), ("挂面", 0.4),
    ("常用药", 0.4), ("肥皂", 0.4), ("火柴", 0.5), ("蜡烛", 0.4), ("针线", 0.2), ("几节电池", 0.15), ("菜种", 0.25),
)
RATION_EXTRA_PICK = (2, 3)

SHIP_EVENTS = (
    ("有一户人家今天随船搬去大陆，码头上有人送行", 0.08), ("大陆的登记员随船来，挨家问还有谁打算搬走", 0.08),
    ("有人随船回岛收拾泡了水的老屋，要待到下趟船再走", 0.25), ("巡诊的医生跟船来，坡上诊所今天排起了队", 0.5),
    ("收旧货的贩子跟船来，在码头边收打捞上来的东西", 0.5), ("捎来一摞大陆的旧报纸，码头上有人围着看", 0.5),
    ("这趟带了几筐新鲜菜果，一靠岸就被分光了", 0.4), ("卸下来一箱给岛上学校的旧课本和铅笔，几个孩子围着不肯走", 0.4),
    ("卸下来几包大陆的旧衣裳，码头上的人挑挑拣拣", 0.35), ("杂货铺等了好久的收音机零件这趟到了，老板当场就拆开看", 0.25),
    ("大陆来了个量水位的人，在码头和高地上钉刻度桩、记数", 0.3), ("船上下来个大陆的摄影师，扛着相机到处拍泡在水里的旧城区", 0.2),
    ("跟船来探亲的一家人下了船，带着孩子在码头上张望，傍晚前跟船回去", 0.3),
    ("船顺路捎回一个在外海船坏了、漂了两天的渔民，码头上的人都松了口气", 0.2), ("捎来一封写着主人名字的信", 0.2),
    ("船上的人说起大陆那边的消息，哪样东西涨价、哪条航线停了，说得七零八落", 0.5),
    ("码头上有人拿鱼干跟船员换大陆的糖和茶叶", 0.4), ("有人托船员给大陆的亲戚捎一包晒好的鱼干", 0.35),
    ("有人在码头上等一封迟迟没来的信，又白等了一趟", 0.3), ("船员换下一筐旧缆绳和破帆布，堆在码头上，谁要谁拿", 0.4),
    ("码头边临时摆了几个小摊，船员把大陆带来的零碎拿出来换东西", 0.3), ("海上起了浪，卸货卸得慢，排队排了好久", 0.4),
    ("卸货的人手不够，码头上的人都搭了把手，船员给帮忙的每人塞了一小包糖", 0.4),
    ("卸货时一箱罐头摔了，摔瘪的那几罐当场分给了帮忙卸货的人", 0.3), (NOTHING_SPECIAL, 1.2),
)
SHIP_TWO_EVENTS = 0.25

LAMP_LOOK = (
    "船屋里只有唯一一盏煤油灯，平时搁在矮桌上（一人提走外用时，舱内另一人就没有煤油灯可用）；"
    "柴炉或小炭炉烧旺时的炉火微光足够围炉吃饭、喝汤、闲聊，只有做针线、读书写字、修精细零件等细活或夜里提灯出门时才需点煤油灯；"
    "亚托莉有夜视眼，独自夜行、起夜或摸黑理东西无需提走船屋唯一的煤油灯；煤油金贵，一般睡前就吹灭"
)


def _rng(*parts) -> random.Random:
    seed = hashlib.sha256("|".join(str(x) for x in parts).encode("utf-8")).hexdigest()
    return random.Random(int(seed[:16], 16))


def _pick(rng: random.Random, rows, n: int, skip=()) -> list[str]:
    pool = [r for r in rows if r[0] not in skip]
    out: list[str] = []
    while pool and len(out) < n:
        x = rng.random() * sum(w for _, w in pool)
        idx = 0
        for idx, (_, weight) in enumerate(pool):
            x -= weight
            if x <= 0:
                break
        out.append(pool.pop(idx)[0])
    return out


def ship_extras(planned: datetime.date, prev_events=()) -> dict:
    if planned < EXTRAS_SINCE:
        return {"ration": "米面、罐头和一桶煤油", "events": []}
    rng = _rng("ship-extras", planned.isoformat())
    goods = ["一桶煤油"] + _pick(rng, RATION_STAPLE, 1) + _pick(rng, RATION_EXTRA, rng.randint(*RATION_EXTRA_PICK))
    skip = [e for e in prev_events if e != NOTHING_SPECIAL]
    events = _pick(rng, SHIP_EVENTS, 2 if rng.random() < SHIP_TWO_EVENTS else 1, skip)
    if NOTHING_SPECIAL in events and len(events) > 1:
        events = [e for e in events if e != NOTHING_SPECIAL]
    return {"ration": "、".join(goods), "events": events}


def _events_text(ship: dict) -> str:
    return "；".join(ship.get("events") or [NOTHING_SPECIAL])


def ships(until: datetime.date, today: datetime.date, text_of, home: str) -> list[dict]:
    out: list[dict] = []
    planned = ANCHOR
    prev_events: list[str] = []
    while planned <= until:
        rng = _rng("ship", planned.isoformat())
        hour = rng.randint(*ARRIVE_HOURS)
        day, delayed = planned, []
        if planned != ANCHOR:
            while day <= today and len(delayed) < 14:
                wind = weather_mod.day_hours(day.isoformat(), text_of(day), home)[hour]["wind"]
                if wind < (DELAY_WIND if len(delayed) < MAX_DELAY else GALE_WIND):
                    break
                delayed.append((day, wind))
                day += datetime.timedelta(days=1)
        extras = ship_extras(planned, prev_events)
        prev_events = extras["events"]
        out.append({"planned": planned, "day": day, "hour": hour, "delayed": delayed, "sure": day <= today, **extras})
        planned = day + datetime.timedelta(days=rng.randint(*GAP_DAYS))
    return out


def _at(ship: dict) -> datetime.datetime:
    return datetime.datetime.combine(ship["day"], datetime.time(ship["hour"]))


def state(moment: datetime.datetime, text_of, home: str) -> dict:
    flat = moment.replace(tzinfo=None)
    today = flat.date()
    rows = ships(today + datetime.timedelta(days=8), today, text_of, home)
    past = [s for s in rows if s["sure"] and _at(s) <= flat]
    future = [s for s in rows if not (s["sure"] and _at(s) <= flat)]
    evening = today - datetime.timedelta(days=1) if flat.hour < 6 else today
    tonight = [s for s in rows if s["sure"] and s["day"] <= evening]
    since = (evening - tonight[-1]["day"]).days if tonight else 99
    return {
        "last": past[-1] if past else None,
        "next": future[0] if future else None,
        "evening": evening,
        "since": since,
        "power": since < DIESEL_NIGHTS,
        "kerosene": since < KEROSENE_NIGHTS,
        "power_now": since < DIESEL_NIGHTS and POWER_HOURS[0] <= flat.hour < POWER_HOURS[1],
    }


def _pickup_in_span(pickups: list[datetime.datetime], start: datetime.datetime, end: datetime.datetime, *, include_end: bool) -> datetime.datetime | None:
    for ts in pickups:
        if ts >= start and (ts <= end if include_end else ts < end):
            return ts
    return None


def _store_refills_in_span(refills: list[datetime.datetime], start: datetime.datetime, end: datetime.datetime, *, include_end: bool) -> list[datetime.datetime]:
    out: list[datetime.datetime] = []
    for ts in refills:
        if ts >= start and (ts <= end if include_end else ts < end):
            if out and (ts - out[-1]).total_seconds() <= 30 * 60:
                continue
            out.append(ts)
    return out


def lamp_left(moment: datetime.datetime, world, text_of, home: str) -> float | None:
    """复用 WorldIndex 算此刻剩余煤油小时数（含补给船整桶与杂货铺小壶）。"""
    if not LAMP_OIL or world is None or home not in weather_mod.SEA_HOMES:
        return None
    flat = moment.replace(tzinfo=None)
    arrivals = [_at(s) for s in ships(flat.date(), flat.date(), text_of, home) if s["sure"] and _at(s) <= flat]
    if not arrivals:
        return None
    win_days = max(35, (flat.date() - ANCHOR).days + 2)
    idx = get_world_index(world, flat, window_days=win_days)
    left = 0.0
    last_i = len(arrivals) - 1
    for i, (a, b) in enumerate(zip(arrivals, arrivals[1:] + [flat])):
        is_last = i == last_i
        events: list[tuple[datetime.datetime, float]] = []
        got = a if a < LAMP_SINCE else _pickup_in_span(idx.kerosene_pickups, a, b, include_end=is_last)
        if got is not None:
            events.append((got, float(LAMP_HOURS)))
        for st_ts in _store_refills_in_span(idx.store_kerosene_refills, a, b, include_end=is_last):
            events.append((st_ts, float(STORE_KEROSENE_HOURS)))
        events.sort(key=lambda x: x[0])
        cur = a
        for ev_ts, add_h in events:
            if ev_ts > cur:
                left = max(left - idx.union_lamp_hours(cur, ev_ts), 0.0)
                cur = ev_ts
            left = min(left + add_h, float(LAMP_CAP))
        if b > cur:
            left = max(left - idx.union_lamp_hours(cur, b), 0.0)
    return left


def picked_up(moment: datetime.datetime, world, text_of, home: str) -> bool | None:
    if not LAMP_OIL or world is None or home not in weather_mod.SEA_HOMES:
        return None
    flat = moment.replace(tzinfo=None)
    arrivals = [_at(s) for s in ships(flat.date(), flat.date(), text_of, home) if s["sure"] and _at(s) <= flat]
    if not arrivals:
        return None
    if arrivals[-1] < LAMP_SINCE:
        return True
    idx = get_world_index(world, flat, window_days=max(10, (flat.date() - arrivals[-1].date()).days + 2))
    return _pickup_in_span(idx.kerosene_pickups, arrivals[-1], flat, include_end=True) is not None


def _oil_amount(left: float) -> str:
    share = left / LAMP_HOURS
    for thr, word in ((1.15, "还有一桶多"), (0.85, "还有差不多一桶"), (0.6, "还剩大半桶"), (0.4, "还剩半桶"), (0.15, "还剩小半桶")):
        if share >= thr:
            return word
    return "只剩个桶底了" if left > 0.05 else ""


def _lamp_line(left: float, for_step: bool) -> str:
    if left <= 0.05:
        return "家里的煤油点完了，天黑以后只剩一截蜡烛头，比油灯还暗、点不了多久，省着点、早点睡；等补给船来了去领，或去坡上杂货铺打一壶煤油"
    line = "家里的煤油" + _oil_amount(left)
    if not for_step:
        return line + ("，省着点" if left < 2 else "")
    nights = left / LAMP_NIGHT
    rough = "一晚都不到" if nights < 1 else ("一晚多" if nights < 2 else ("两三晚" if nights < 3.5 else ("四五晚" if nights < 5.5 else "六晚往上")))
    return f"{line}（一桶够点二十来个钟头；一晚点四个钟头的话，这些够{rough}）"


def _md(day: datetime.date) -> str:
    return day.strftime("%m-%d")


def _next_text(st: dict, today: datetime.date) -> str:
    nxt = st["next"]
    if nxt is None:
        return ""
    if nxt["delayed"] and nxt["planned"] <= today:
        day, wind = nxt["delayed"][-1]
        base = f"补给船原定 {_md(nxt['planned'])} 到，{_md(day)} 那个钟点海上 {wind} 级风，没来"
        return f"{base}，改到今天 {nxt['hour']:02d}:00 前后靠码头" if nxt["day"] == today else f"{base}，往后推了"
    if nxt["day"] == today:
        return f"补给船今天 {nxt['hour']:02d}:00 前后靠码头"
    return f"下一趟补给船预计 {_md(nxt['day'])} 上午到（海上风大会晚一两天）"


def _tonight(st: dict, left=None) -> list[str]:
    lines = [
        f"今晚镇上的发电机 {POWER_HOURS[0]:02d}:00–{POWER_HOURS[1]:02d}:00 发电，坡上几盏路灯和诊所、杂货铺亮灯；船屋不通电，照旧点煤油灯"
        if st["power"] else "上一趟送来的柴油用完了，今晚镇上不发电，整晚漆黑"
    ]
    if left is not None:
        lines.extend([LAMP_LOOK, _lamp_line(left, True)])
    else:
        lines.append("家里的煤油还够点今晚的灯" if st["kerosene"] else "家里的煤油见底了，天黑以后只剩一截蜡烛头，省着点，或者早点睡；等补给船来了去领")
    return lines


def step_text(start: datetime.datetime, until: datetime.datetime, text_of, home: str, world=None) -> str:
    if home not in weather_mod.SEA_HOMES:
        return ""
    start, until = start.replace(tzinfo=None), until.replace(tzinfo=None)
    st = state(start, text_of, home)
    left = lamp_left(start, world, text_of, home)
    lines = ["\n- 镇上的电和补给（程序按补给船的日子算的，照这个写）："]
    if st["last"]:
        lines.append(f"  - 上一趟补给船 {_md(st['last']['day'])} 来的")
    upcoming = st["next"]
    if upcoming and upcoming["sure"] and start <= _at(upcoming) <= until:
        ker_hint = "；家里那份里有一桶煤油，领回来的那段写 \"kerosene\": true（这桶煤油不用写进 things，程序另外算）" if left is not None else ""
        lines.append(
            f"  - 补给船 {_md(upcoming['day'])} {upcoming['hour']:02d}:00 前后靠码头，送柴油和各家的配给。这一趟家里那份是：{upcoming['ration']}（照这个写，别另添）。"
            f"码头上这趟：{_events_text(upcoming)}。要去码头把家里那份领回来：不领，往后几天就没煤油点灯，吃的也接不上{ker_hint}"
        )
        after = state(_at(upcoming), text_of, home)
        later = lamp_left(_at(upcoming), world, text_of, home)
        if later is not None and _at(upcoming) >= LAMP_SINCE:
            later = min(later + LAMP_HOURS, LAMP_CAP)
        lines.append("  - 船到了、家里那份领回来以后：" + "；".join(_tonight(after, later)))
    else:
        nxt_txt = _next_text(st, start.date())
        if nxt_txt:
            lines.append("  - " + nxt_txt)
        if st["last"] and st["last"]["day"] == start.date():
            got = picked_up(start, world, text_of, home)
            if got is None:
                lines.append(f"  - 今天这一趟家里那份（{st['last']['ration']}）要去码头领回来；世界线里已经领过了就不用再去")
            elif not got:
                lines.append(
                    f"  - 今天这一趟家里那份（{st['last']['ration']}）还没去码头领：不领，往后几天就没煤油点灯；"
                    f"领回来的那段写 \"kerosene\": true；码头上这趟：{_events_text(st['last'])}"
                )
        lines.append("  - " + "；".join(_tonight(st, left)))
    if left is not None:
        lines.append(
            "  - 天黑以后只要点着这盏煤油灯（不论在船舱做细活还是提灯外出），那段都写 \"lamp\": true（两人在同一盏灯下各自都写）；"
            "靠炉火微光闲聊、亚托莉凭夜视眼摸黑行事或睡着了都不写 lamp；唯一煤油灯被一人提走时另一人舱内无灯可用；煤油点完了别再写"
        )
    return "\n".join(lines)


def chat_text(moment: datetime.datetime, text_of, home: str, world=None) -> str:
    if home not in weather_mod.SEA_HOMES:
        return ""
    flat = moment.replace(tzinfo=None)
    st = state(flat, text_of, home)
    bits: list[str] = []
    if st["power_now"]:
        bits.append(f"镇上这会儿有电（发电机 {POWER_HOURS[0]:02d}:00–{POWER_HOURS[1]:02d}:00），船屋不通电")
    elif st["power"] and 6 <= flat.hour < POWER_HOURS[0]:
        bits.append(f"镇上平时没电，今晚 {POWER_HOURS[0]:02d}:00–{POWER_HOURS[1]:02d}:00 发电机会发电")
    elif st["power"]:
        bits.append(f"镇上的发电机 {POWER_HOURS[1]:02d}:00 停了，这会儿没电")
    else:
        bits.append("柴油用完了，镇上今晚不发电")
    left = lamp_left(flat, world, text_of, home)
    if left is not None:
        bits.append("船屋里只有唯一一盏煤油灯（炉火微光够吃饭闲聊，细活才点灯；亚托莉有夜视眼无需提灯夜行）")
        bits.append(_lamp_line(left, False))
    else:
        bits.append("家里煤油还够点今晚的灯" if st["kerosene"] else "家里煤油见底了，晚上只剩一截蜡烛头")
    nxt_txt = _next_text(st, flat.date())
    if st["last"] and st["last"]["day"] == flat.date():
        nxt_txt = f"补给船今天 {st['last']['hour']:02d}:00 前后已经靠了码头"
        if st["last"].get("events") and st["last"]["events"] != [NOTHING_SPECIAL]:
            nxt_txt += f"（码头上这趟：{_events_text(st['last'])}）"
        if picked_up(flat, world, text_of, home) is False:
            nxt_txt += f"，家里那份（{st['last']['ration']}）还没去领"
    if nxt_txt:
        bits.append(nxt_txt)
    return f"镇上的电和补给：{'；'.join(bits)}。"
