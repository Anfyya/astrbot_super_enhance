"""在练的事：进度累计（按世界线标了 training 的时段合并去重）与练成结案。"""

import datetime
from pathlib import Path

from astrbot.api import logger

from . import loop, raw_log
from .ledger import parse_id_list
from .world import is_event, parse_time

TRAINING_NOTICE_HOURS = 48
LOOKBACK_DAYS = 30


def _merge_spans(spans: list[tuple[int, int]] | None) -> list[tuple[int, int]]:
    valid = sorted((int(a), int(b)) for a, b in (spans or ()) if b > a)
    if not valid:
        return []
    merged = [valid[0]]
    for a, b in valid[1:]:
        if a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def _world_has_day(world, date_text: str) -> bool:
    if world is None:
        return False
    key = str(date_text).strip()
    path = world._day_path(key) if callable(getattr(world, "_day_path", None)) else (Path(world.dir) / f"{key}.json" if getattr(world, "dir", None) else None)
    if path is None:
        return True
    try:
        if path.exists():
            return True
    except Exception:
        pass
    cached = (getattr(world, "_days", None) or {}).get(key)
    return isinstance(cached, dict) and bool(cached.get("entries"))


def minutes_between(spans: list[tuple[int, int]], low: int, high: int) -> int:
    return sum(max(0, min(b, high) - max(a, low)) for a, b in _merge_spans(spans))


def crossing_minute(spans: list[tuple[int, int]], low: int, need: float) -> int | None:
    left = need
    for a, b in _merge_spans(spans):
        a = max(a, low)
        if b <= a:
            continue
        if b - a >= left:
            return int(a + max(0.0, left))
        left -= b - a
    return None


def created_at(item: dict, tz) -> datetime.datetime | None:
    try:
        return datetime.datetime.strptime(str(item.get("created") or "")[:16], "%Y-%m-%d %H:%M").replace(tzinfo=tz)
    except Exception:
        return None


def fmt_hours(minutes: float) -> str:
    return ("%.1f" % round(max(0.0, minutes) / 60.0, 1)).rstrip("0").rstrip(".")


class Progress:
    def __init__(self) -> None:
        self.log: dict[str, int] = {}
        self.done_minutes = 0.0
        self.need_minutes = 0.0
        self.today_planned = 0
        self.eta: datetime.datetime | None = None
        self.crossed: datetime.datetime | None = None

    @property
    def left_minutes(self) -> float:
        return max(0.0, self.need_minutes - self.done_minutes)

    def to_dict(self) -> dict:
        return {
            "done_hours": fmt_hours(self.done_minutes), "need_hours": fmt_hours(self.need_minutes),
            "left_hours": fmt_hours(self.left_minutes), "today_left_hours": fmt_hours(self.today_planned),
            "eta": self.eta.strftime("%Y-%m-%d %H:%M") if self.eta else "",
            "percent": int(min(100, 100 * self.done_minutes / self.need_minutes)) if self.need_minutes else 0,
        }


def compute(item: dict, now: datetime.datetime, spans_fn) -> Progress:
    prog = Progress()
    try:
        prog.need_minutes, base = float(item.get("need_hours") or 0) * 60, float(item.get("base_hours") or 0) * 60
    except Exception:
        prog.need_minutes, base = 0.0, 0.0
    start = created_at(item, now.tzinfo) or now
    today = now.date()
    log = {str(k): int(v) for k, v in (item.get("log") or {}).items() if str(k) < today.isoformat()}
    day = max(start.date(), today - datetime.timedelta(days=LOOKBACK_DAYS))
    while day < today:
        ds = day.isoformat()
        spans = spans_fn(ds)
        if spans is not None:
            log[ds] = minutes_between(_merge_spans(spans), start.hour * 60 + start.minute if day == start.date() else 0, 1440)
        day += datetime.timedelta(days=1)
    prog.log = log
    before_today = base + sum(log.values())
    today_spans = spans_fn(today.isoformat())
    spans = [] if start.date() > today else (_merge_spans(today_spans) if today_spans is not None else [])
    low = start.hour * 60 + start.minute if start.date() == today else 0
    now_m = now.hour * 60 + now.minute
    prog.done_minutes = before_today + minutes_between(spans, low, now_m)
    prog.today_planned = minutes_between(spans, max(low, now_m), 1440)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if prog.need_minutes <= 0:
        return prog
    if before_today >= prog.need_minutes:
        prog.crossed = max(start, midnight)
        return prog
    minute = crossing_minute(spans, low, prog.need_minutes - before_today)
    if minute is not None:
        moment = midnight + datetime.timedelta(minutes=minute)
        if minute <= now_m:
            prog.crossed = moment
        else:
            prog.eta = moment
    return prog


def training_progress(service, item: dict, now: datetime.datetime | None = None):
    moment = now or service._now()
    bot, tid, today_str = str(item.get("bot")), str(item.get("id")), moment.date().isoformat()
    return compute(item, moment, lambda ds: None if (ds < today_str and not _world_has_day(getattr(service, "world", None), ds)) else service._training_spans(bot, tid, ds))


def _training_spans(service, bot: str, tid: str, date_text: str) -> list:
    spans, want, flat_now = [], str(tid).lstrip("#＃"), service._now().replace(tzinfo=None)
    for item in service.world.entries(date_text, bot):
        if is_event(item) or (isinstance(item.get("stop_at_step"), int) and item["stop_at_step"] <= 0):
            continue
        if str(item.get("training") or "").strip().lstrip("#＃") != want:
            continue
        start = parse_time(item.get("start"))
        if start is None:
            continue
        end = parse_time(item.get("end"))
        if end is None:
            if start.date() == flat_now.date():
                end = flat_now
            elif start.date() < flat_now.date():
                end = start.replace(hour=23, minute=59)
            else:
                continue
        lo, hi = start.hour * 60 + start.minute, (end.hour * 60 + end.minute) if end.date() == start.date() else 1440
        if hi > lo:
            spans.append((lo, hi))
    return _merge_spans(spans)


async def settle_trainings(service, bot: str) -> list[dict]:
    if not service.training_enabled:
        return []
    now, done = service._now(), []
    for item in list(service.trainings.open_for(bot)):
        try:
            prog = service.training_progress(item, now)
            service.trainings.set_log(item, prog.log)
            if prog.crossed is not None:
                service._finish_training(bot, item, prog.crossed, "练够了时长")
                done.append(item)
        except Exception:
            logger.warning("[super_enhance/life] 结算在练的事 #%s 失败", item.get("id"), exc_info=True)
    return done


def _finish_training(service, bot: str, item: dict, when: datetime.datetime, how: str) -> str:
    when_text = when.strftime("%Y-%m-%d %H:%M")
    service.trainings.set_status(item["id"], "done", when_text, how)
    std = f"：{item['standard']}" if item.get("standard") else ""
    text = str(item.get("ability_after") or "").strip() or f"已练成{item.get('what')}{std}"
    since, ability_id = when.date().isoformat(), ""
    try:
        olds = [x for x in parse_id_list(item.get("replaces")) if service.abilities.get(bot, x)]
        if olds:
            service.abilities.update(bot, olds[0], text, since, source="training")
            ability_id = olds[0]
            for extra in olds[1:]:
                service.abilities.delete(bot, extra)
        else:
            added, _ = service.abilities.add(bot, text, "training", since)
            ability_id = str(added.get("id"))
    except Exception:
        logger.error("[super_enhance/life] [%s] 练成 #%s 写能力清单失败", bot, item.get("id"), exc_info=True)
    service.trainings.mark(item, ability_id=ability_id)
    logger.info("[super_enhance/life] [%s] 在练的事 #%s 练成（%s，%s）：%s → 能力清单 #%s", bot, item.get("id"), when_text, how, item.get("what"), ability_id or "?")
    return ability_id


def _master_targets(service, bot: str) -> list[str]:
    try:
        return service.planner._targets(bot)
    except Exception:
        return []


def _told_master(service, bot: str, since: datetime.datetime) -> bool:
    stamp = since.timestamp()
    for umo in service._master_targets(bot):
        for row in raw_log.recent_messages(service, umo):
            try:
                if row.get("role") == "assistant" and float(row.get("ts") or 0) >= stamp:
                    return True
            except Exception:
                continue
    return False


def _training_text(service, bot: str, now: datetime.datetime) -> str:
    if not service.training_enabled:
        return ""
    blocks, lines, fresh = [], [], []
    for item in service.trainings.open_for(bot):
        prog = service.training_progress(item, now)
        parts = [f"#{item.get('id')} {item.get('what')}"]
        if item.get("standard"):
            parts.append(f"练成的标准：{item['standard']}")
        if item.get("arrangement"):
            parts.append(f"怎么练：{item['arrangement']}")
        parts.append(f"一共要练约 {fmt_hours(prog.need_minutes)} 小时，已经练了 {fmt_hours(prog.done_minutes)} 小时，还差 {fmt_hours(prog.left_minutes)} 小时")
        lines.append("- " + "｜".join(parts))
    if lines:
        blocks.append("【在练的事】还没练成的本事。练了多久按世界线里真去练了的时段算，够数那一刻就算练成，练成后自动记进「后来学会的」：\n" + "\n".join(lines))
    for item in service.trainings.for_bot(bot):
        if item.get("status") != "done" or not item.get("completed_at"):
            continue
        try:
            moment = datetime.datetime.strptime(item["completed_at"][:16], "%Y-%m-%d %H:%M").replace(tzinfo=now.tzinfo)
        except Exception:
            continue
        if moment <= now and now - moment <= datetime.timedelta(hours=TRAINING_NOTICE_HOURS) and not service._told_master(bot, moment):
            std = f"，标准是：{item['standard']}" if item.get("standard") else ""
            fresh.append(f"- {item.get('what')}：{moment.strftime('%m-%d %H:%M')} 练成了{std}（已记进「后来学会的」）；练成以后你还没跟主人说过话。")
    if fresh:
        blocks.append("【刚练成】\n" + "\n".join(fresh))
    return "\n".join(blocks)


async def training_finished(service, bot: str, tid: str) -> bool:
    await service.settle_trainings(bot)
    item = service.trainings.get(tid)
    return item is not None and item.get("status") == "done"


async def _resync_today(service, bot: str) -> None:
    await loop.sync_live_jobs(service, service._today())
