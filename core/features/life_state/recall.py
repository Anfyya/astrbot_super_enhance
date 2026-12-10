"""回想（recall 工具）：按具体日期+时间段或关键词翻查本人的世界线记录与细节。"""

import datetime
import re

from ...common import timeutil
from .world import WorldStore, event_text_at, is_event, parse_time, visible_to

WEEKDAYS_CN = timeutil.WEEKDAYS_CN
MAX_ROWS = 12
SAME_TIME_MAX = 3
ROW_LIMIT = 120


def parse_day(text, today: datetime.date):
    text = re.sub(r"\s+", "", str(text or ""))
    if not text:
        return None
    m = re.fullmatch(r"(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})[日号]?", text)
    if m:
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return False
    m = re.fullmatch(r"(\d{1,2})[-/.月](\d{1,2})[日号]?", text)
    if m:
        month, dom = int(m.group(1)), int(m.group(2))
        if month == 2 and dom == 29:
            for year in range(today.year, 0, -1):
                try:
                    cand = datetime.date(year, 2, 29)
                    if cand <= today:
                        return cand
                except ValueError:
                    continue
            return False
        try:
            day = datetime.date(today.year, month, dom)
        except ValueError:
            return False
        return day if day <= today else day.replace(year=today.year - 1)
    return False


def _clock(text: str, pm: bool = False):
    m = re.fullmatch(r"(\d{1,2})[:：](\d{2})", text)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
    else:
        m = re.fullmatch(r"(\d{1,2})点(半|(\d{1,2})分?)?", text)
        if not m:
            return None
        hour, minute = int(m.group(1)), (30 if m.group(2) == "半" else int(m.group(3) or 0))
    if pm and hour < 12:
        hour += 12
    return (hour * 60 + minute) if (0 <= hour <= 24 and 0 <= minute < 60) else None


def parse_span(text):
    text = re.sub(r"\s+", "", str(text or ""))
    if not text:
        return None
    pm = text.startswith(("下午", "晚上", "傍晚"))
    body = re.sub(r"^(凌晨|半夜|清早|早上|上午|中午|下午|傍晚|晚上|夜里)", "", text)
    if not body:
        return False
    parts = re.split(r"[-~～—–到至]", body)
    if len(parts) == 2:
        a, b = _clock(parts[0], pm), _clock(parts[1], pm)
        return (a, b) if (a is not None and b is not None and b > a) else False
    a = _clock(body, pm)
    return (a, a) if a is not None else False


def _minutes(moment: datetime.datetime, day: datetime.date) -> int:
    return int((moment - datetime.datetime.combine(day, datetime.time())).total_seconds() // 60)


def _span_text(item: dict, day: datetime.date) -> str:
    return timeutil.span_text(item.get("start"), item.get("end"), ongoing="" if is_event(item) else " 起")


def _who(item: dict, viewer: str, label) -> str:
    who = str(item.get("who") or "")
    return "你" if who == viewer else ("主人" if who == "master" else (label(who) or who))


def _text(item: dict, level: str, now: datetime.datetime, full: bool = False) -> str:
    text = event_text_at(item, now, detail=level == "detail", full=full)
    return text + ("（闲着）" if item.get("idle") else ("（睡觉）" if item.get("sleep") is True else ""))


def _clip(text: str, limit: int = ROW_LIMIT) -> str:
    s = str(text or "").strip()
    return s if len(s) <= limit else s[:limit] + "…"


def _available_days(world: WorldStore, today: datetime.date) -> list:
    out = []
    for path in world.dir.glob("*.json"):
        try:
            d = datetime.date.fromisoformat(path.stem)
            if d <= today:
                out.append(d)
        except ValueError:
            continue
    return sorted(out, reverse=True)


def search(world: WorldStore, viewer: str, label, now: datetime.datetime, keyword: str = "", date: str = "", time: str = "") -> str:
    now = now.replace(tzinfo=None)
    today = now.date()
    day = parse_day(date, today)
    if day is False:
        return f"报错：日期「{date}」不合法。不接受今天/昨天等相对说法，请写具体日期如 {today.isoformat()} 或 {today.strftime('%m-%d')}。"
    span = parse_span(time)
    if span is False:
        return f"报错：时间段「{time}」不合法。请写具体时间段或钟点如 19:00-21:00 或 19:30。"
    terms = [x for x in re.split(r"[\s,，、/]+", str(keyword or "")) if x]
    if (day is not None) != (span is not None) or (not terms and (day is None or span is None)):
        return f"报错：查询范围不明确。请同时写明具体日期（如 {today.isoformat()}）和具体时间段（如 19:00-21:00）。"
    avail = _available_days(world, today)
    if day and day not in avail:
        return f"{day.isoformat()} 那天的世界线已经没有了（只留最近几天的）。"
    rows, total = [], 0
    for one in ([day] if day else avail):
        hits = []
        day_end = datetime.datetime.combine(one + datetime.timedelta(days=1), datetime.time())
        for item in world.entries(one.isoformat(), viewer):
            if str(item.get("who") or "") != viewer:
                continue
            level = visible_to(item, viewer)
            start = parse_time(item.get("start"))
            if level == "none" or start is None or start > now:
                continue
            if span is not None:
                end = (parse_time(item.get("end")) or start) if item.get("end") else (start if is_event(item) else max(start, min(now, day_end)))
                a, b = _minutes(start, one), _minutes(end, one)
                if not (a <= span[1] and max(a, b) >= span[0]):
                    continue
            if terms and not all(t in _text(item, level, now, full=True) for t in terms):
                continue
            hits.append(f"- {one.isoformat()[5:]}#{item.get('id')} {_span_text(item, one)} {_who(item, viewer, label)}：{_clip(_text(item, level, now))}")
        total += len(hits)
        if total > MAX_ROWS:
            return f"报错：范围太大（超过 {MAX_ROWS} 条），未返回任何条目。请把时间段缩窄或加上日期与关键词后重试。"
        if hits:
            rows.append(f"{one.isoformat()}（{WEEKDAYS_CN[one.weekday()]}）")
            rows.extend(hits)
    if not total:
        q = "、".join(x for x in (f"「{keyword}」" if terms else "", day.isoformat() if day else "", time if span else "") if x)
        return f"世界线里没翻到{q}。"
    return "\n".join([f"翻到 {total} 条：", *rows, "要看某一条当时准确的世界线，用 entry 填它的编号。"])


def _parse_ref(ref: str, today: datetime.date, date: str = ""):
    m = re.fullmatch(r"(?:(.+?)#)?(e\d+)", re.sub(r"\s+", "", str(ref or "")))
    if not m or not (m.group(1) or date):
        return None, ""
    day = parse_day(m.group(1) or date, today)
    return (day if isinstance(day, datetime.date) else None), m.group(2)


def detail(world: WorldStore, viewer: str, label, now: datetime.datetime, ref: str, date: str = "") -> str:
    now = now.replace(tzinfo=None)
    day, entry_id = _parse_ref(ref, now.date(), date)
    if day is None:
        return f"没认出编号「{ref}」：照搜出来的写，比如 10-15#e40。"
    item = next((x for x in world.entries(day.isoformat(), "") if str(x.get("id")) == entry_id), None)
    if item is None:
        return f"{day.isoformat()} 那天没有 {entry_id} 这一条。"
    who, level = str(item.get("who") or ""), visible_to(item, viewer)
    if who != viewer or level == "none":
        return "这一条你看不到。"
    start = parse_time(item.get("start"))
    end = parse_time(item.get("end")) if item.get("end") else None
    if start is None or start > now:
        return "这一条尚未发生。"
    lines = [f"当时的世界线：{day.isoformat()}（{WEEKDAYS_CN[day.weekday()]}）{_span_text(item, day)}"]
    withs = ["主人" if x == "master" else (label(x) or x) for x in (item.get("with") or ()) if x != viewer]
    quote = f"（原话：{item['src_quote']}）" if (level == "detail" and item.get("src_quote") and (is_event(item) or (end is not None and end <= now)) and not item.get("_fact_error")) else ""
    with_tag = f"（和{'、'.join(withs)}一起）" if withs else ""
    lines.append(f"{_who(item, viewer, label)}：{_text(item, level, now, full=True)}{with_tag}{quote}")

    if who and who != "master":
        check_days = {day - datetime.timedelta(days=1), day, day + datetime.timedelta(days=1)} | ({end.date(), end.date() + datetime.timedelta(days=1)} if end else set())
        seen_k, own = set(), []
        for d in sorted(check_days):
            for x in world.entries(d.isoformat(), who):
                k = (str(x.get("id") or ""), str(x.get("start") or ""))
                if not is_event(x) and k not in seen_k:
                    seen_k.add(k)
                    own.append(x)
        own.sort(key=lambda x: str(x.get("start") or ""))
        ids, key = [f"{x.get('id')}{x.get('start')}" for x in own], f"{item.get('id')}{item.get('start')}"
        if key in ids:
            idx = ids.index(key)
            for word, other in (("前一件", own[idx - 1] if idx > 0 else None), ("后一件", own[idx + 1] if idx + 1 < len(own) else None)):
                if other and (parse_time(other.get("start")) or now) <= now:
                    seen = visible_to(other, viewer)
                    if seen != "none":
                        lines.append(f"{_who(item, viewer, label)}{word}：{_span_text(other, datetime.date.fromisoformat(str(other.get('start'))[:10]))} {_clip(_text(other, seen, now))}")

    hi = start if is_event(item) else (max(end, start) if end else max(now, start))
    seen_ev, events = set(), []
    for one in sorted({day - datetime.timedelta(days=1), day, day + datetime.timedelta(days=1), hi.date()}):
        for x in world.entries(one.isoformat(), viewer):
            k = (str(x.get("id") or ""), str(x.get("start") or ""))
            if str(x.get("who") or "") != viewer or not is_event(x) or k in seen_ev or (k == (str(item.get("id") or ""), str(item.get("start") or ""))):
                continue
            seen_ev.add(k)
            seen = visible_to(x, viewer)
            a = parse_time(x.get("start"))
            if seen != "none" and a and a <= now and start <= a <= hi:
                events.append(f"{_span_text(x, day)} {_who(x, viewer, label)}：{_clip(_text(x, seen, now))}")
    if events:
        lines.append("这段时间里顺带的事：")
        lines.extend("- " + x for x in events[:SAME_TIME_MAX * 2])
    return "\n".join(lines)
