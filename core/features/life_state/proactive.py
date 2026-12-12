"""世界线主动对话调度器（Trigger → GatePipeline → PromptBuilder）。"""

from __future__ import annotations

import asyncio
import datetime
import math
import random
import time
from dataclasses import dataclass
from typing import Any

from astrbot.api import logger

from ...common import timeutil
from .ledger import promise_with_for
from .models import bot_of_umo, clock_to_minute, format_datetime
from .scenarios import get_scenario
from .world import fmt_time, is_event, is_sleep, parse_time, real_stop

JOB_PREFIX, DEFAULT_TZ = "超级增强·主动对话", "Asia/Shanghai"
CRON_SYSTEM_MARK = "You are an autonomous proactive agent."
QUIET_SECONDS, ASKED_QUIET_SECONDS = 90, 60
SIBLING_GAP_SECONDS, SIBLING_RECENT_SECONDS = 210, 1800
NODE_WINDOW_SECONDS, MIN_DELAY_SECONDS, MERGE_SECONDS = 600, 30, 120
MAX_POSTPONES, TIMELY_STALE_MINUTES, DONE_SKIP_MINUTES = 72, 25, 12
DAY_START_HOUR, SENT_TODAY_LIMIT, SENT_TEXT_LEN = 4, 20, 80
IDLE_POKE_DAY, IDLE_POKE_NIGHT = (3600, 5400), (2700, 4500)
MSG_KINDS = ("routine", "casual")
_META_KEYS = ("minute", "purpose", "entry_key", "msg_at", "msg_kind", "promise", "training", "done", "question", "extra", "food_ids")


@dataclass(frozen=True)
class Kind:
    rank: int
    label: str
    casual: bool = False
    timely: bool = False
    must_send: bool = False


KINDS: dict[str, Kind] = {
    "question": Kind(6, "补写要问主人", must_send=True),
    "asked": Kind(5, "接下的事做完"),
    "given": Kind(5, "给主人的东西弄好了", must_send=True),
    "intent": Kind(5, "打算做完", must_send=True),
    "training": Kind(4, "练成", must_send=True),
    "manual": Kind(4, "手动触发"),
    "promise": Kind(3, "约定", must_send=True),
    "wake_greet": Kind(2, "醒来招呼", timely=True),
    "food_untouched": Kind(2, "饭菜未动", timely=True),
    "segment": Kind(1, "日常主动", casual=True, timely=True),
    "idle_poke": Kind(0, "空闲随口聊", casual=True, timely=True),
}
KIND_RANK = {k: v.rank for k, v in KINDS.items()}
KIND_LABEL = {k: v.label for k, v in KINDS.items()}
CASUAL_KINDS = tuple(k for k, v in KINDS.items() if v.casual)
TIMELY_KINDS = tuple(k for k, v in KINDS.items() if v.timely)
MUST_SEND = tuple(k for k, v in KINDS.items() if v.must_send)


def _job_date(name: str) -> str:
    for p in str(name or "").split():
        if len(p) == 10 and p[4] == "-" and p[7] == "-":
            try:
                datetime.date.fromisoformat(p)
                return p
            except ValueError:
                pass
    return ""


def is_proactive_event(event) -> bool:
    try:
        job = event.get_extra("cron_job")
    except Exception:
        job = None
    return isinstance(job, dict) and str(job.get("name") or "").startswith(JOB_PREFIX)


def clean_line(text: Any, limit: int) -> str:
    v = " ".join(str(text or "").split())
    return v if len(v) <= limit else v[:limit] + "…"


def infer_msg_kind(item_or_meta: dict | None) -> str:
    """优先读结构化 msg_kind，空时按 kind 与极简兜底归类。"""
    d = item_or_meta if isinstance(item_or_meta, dict) else {}
    if (mk := str(d.get("msg_kind") or "").strip().lower()) in MSG_KINDS:
        return mk
    kind = str(d.get("kind") or "").strip()
    if kind in ("wake_greet", "food_untouched", "promise", "asked", "given", "intent", "training", "question"):
        return "routine"
    if kind == "idle_poke":
        return "casual"
    purpose = str(d.get("purpose") or d.get("msg_purpose") or "").strip()
    return "routine" if any(w in purpose for w in ("早安", "晚安", "开饭", "吃饭", "出门", "回来", "到家")) else "casual"


def gives_to_master(item: dict) -> bool:
    if not isinstance(item, dict) or str(item.get("src_umo") or "").strip():
        return False
    return any(str((one or {}).get("place") or "").startswith("主人") for k in ("things", "items") for one in (item.get(k) if isinstance(item.get(k), list) else ()))


async def notify_done(planner, world, bots: list[str], now: datetime.datetime) -> None:
    if planner is not None and planner.enabled:
        await planner.notify_done(now, bots=bots, world=world)


def _parse_iso(text: Any, tz) -> datetime.datetime | None:
    try:
        v = datetime.datetime.fromisoformat(str(text))
        return v if v.tzinfo is not None else v.replace(tzinfo=tz)
    except Exception:
        return None


class _JobView:
    def __init__(self, job, payload: dict, *, inflight_token=None) -> None:
        self._job, self.payload, self._inflight_token = job, payload, inflight_token

    def __getattr__(self, name: str):
        return getattr(self._job, name)


class ProactivePlanner:
    """三段式主动消息规划器：Trigger → GatePipeline → PromptBuilder。"""

    def __init__(self, context, cfg) -> None:
        self.context, self.cfg = context, cfg
        self.promises = self.label_fn = self.training_done_fn = None
        self.recent_fn = self.activity_fn = self.sent_fn = None
        self.world = self.things = self.raw_log = self.bots_fn = self.companionship = None
        self._gate_cron = self._loop = None
        self._master_locks: dict[str, asyncio.Lock] = {}
        self._inflight: dict[str, set[object]] = {}
        self._last_dispatched_ts: dict[str, float] = {}
        self._dropped_entry_keys: dict[str, set[str]] = {}
        self._active_world_now: dict[str, datetime.datetime] = {}
        self._bg_tasks: set[asyncio.Task] = set()

    def _capture_loop(self) -> None:
        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            pass

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("enabled", False)) and bool(self.cfg.get("proactive_enable", True))

    @property
    def timezone(self):
        return timeutil.timezone(self.cfg, getattr(self, "context", None), DEFAULT_TZ)

    def _cron(self): return getattr(self.context, "cron_manager", None)

    def _local_now(self, now: datetime.datetime | None = None) -> datetime.datetime:
        return timeutil.now(self.timezone) if now is None else (now.astimezone(self.timezone) if now.tzinfo else now.replace(tzinfo=self.timezone))

    def _home_zones(self, store, flat: datetime.datetime):
        home = (str(self.cfg.get("world_home") or "").strip() if hasattr(self.cfg, "get") else "") or (str(store.home_at(flat) or "").strip() if store is not None and hasattr(store, "home_at") else "")
        return home, get_scenario(home).zones

    def _master_sleeping(self, now: datetime.datetime, store=None) -> bool:
        w = store or self.world
        if w is not None and hasattr(w, "is_master_sleeping"):
            return bool(w.is_master_sleeping(now, self.companionship))
        return bool(self.companionship and self.companionship.safe("resting", now, default=False))

    def _default_bots(self) -> list[str]:
        if callable(self.bots_fn):
            return list(self.bots_fn() or [])
        return list(dict.fromkeys(b for k in ("session_list", "proactive_targets") for x in (self.cfg.get(k) or []) if (b := bot_of_umo(str(x or "").strip()))))

    def _targets(self, bot: str) -> list[str]:
        for key in ("proactive_targets", "session_list"):
            if (out := list(dict.fromkeys(t for x in (self.cfg.get(key) or []) if ":" in (t := str(x or "").strip()) and bot_of_umo(t) == bot))):
                return out
        return []

    targets_of = _targets

    def _master_chats(self, target: str) -> list[str]:
        tail = target.split(":", 1)[1] if ":" in target else target
        return list(dict.fromkeys(([target] if target else []) + [t for k in ("proactive_targets", "session_list") for x in (self.cfg.get(k) or []) if ":" in (t := str(x or "").strip()) and t.split(":", 1)[1] == tail]))

    def _deferred_notices(self, bot: str, now: datetime.datetime) -> list[dict[str, Any]]:
        pv = self.companionship.safe("panel_view", now, default=None) if self.companionship is not None else None
        return [n for n in ((pv.get("notices") if isinstance(pv, dict) else None) or ()) if isinstance(n, dict) and n.get("bot") == bot and n.get("text")]

    async def _delete_job(self, cron, job_id: str) -> bool:
        try:
            await cron.delete_job(job_id)
            return True
        except Exception:
            return False

    async def cleanup_stale(self, keep_date: str) -> int:
        self._capture_loop()
        if (cron := self._cron()) is None:
            return 0
        removed = 0
        for job in await self._list_jobs(cron):
            dp = _job_date(str(getattr(job, "name", "") or ""))
            if dp and dp != str(keep_date):
                removed += int(await self._delete_job(cron, job.job_id))
        return removed

    async def _list_jobs(self, cron, *, bot: str = "", date_text: str = "", target: str = "", exclude: str = "") -> list:
        try:
            jobs = await cron.list_jobs("active_agent") or []
        except Exception:
            return []
        return [
            j for j in jobs
            if (not exclude or str(getattr(j, "job_id", "") or "") != exclude)
            and str(getattr(j, "name", "") or "").startswith(JOB_PREFIX)
            and (not date_text or _job_date(str(getattr(j, "name", "") or "")) == str(date_text))
            and (not bot or bot_of_umo(str((getattr(j, "payload", None) or {}).get("session") or "")) == bot)
            and (not target or str((getattr(j, "payload", None) or {}).get("session") or "") == target)
        ]

    async def _add_job(self, cron, meta: dict, target: str, at: datetime.datetime, *, payload: dict | None = None, description: str | None = None) -> bool:
        body = {**(payload or {"session": target, "note": self.build_note(meta, at, target=target)}), **self._meta_payload(meta)}
        try:
            await cron.add_active_job(name=f"{JOB_PREFIX} {meta['date']} {at.strftime('%H:%M')} {target}", cron_expression=None, payload=body, description=description or f"{meta['kind']}｜{target}", timezone=str(self.timezone), run_once=True, run_at=at)
            return True
        except Exception as e:
            logger.warning("[super_enhance/life] 建立主动对话任务失败：%s", e)
            return False

    async def _enqueue(self, bot: str, kind: str, at: datetime.datetime, *, targets: list[str] | None = None, **extra) -> int:
        cron, t_list = self._cron(), (targets if targets is not None else self._targets(bot))
        if cron is None or not t_list:
            return 0
        self.install_gate()
        meta = {"kind": kind, "bot": bot, "date": at.date().isoformat(), "minute": at.hour * 60 + at.minute, "postponed": 0, **extra}
        return sum([int(await self._add_job(cron, meta, t, at)) for t in t_list])

    @staticmethod
    def _meta_payload(meta: dict) -> dict:
        out: dict[str, Any] = {"se_kind": meta.get("kind") or "segment", "se_bot": meta.get("bot") or "", "se_date": meta.get("date") or "", "se_postponed": int(meta.get("postponed") or 0)}
        for k in _META_KEYS:
            if (v := meta.get(k)) not in (None, "", []):
                out[f"se_{k}"] = list(v) if k == "food_ids" else v
        return out

    def _meta_of(self, job, payload: dict) -> dict:
        name, target = str(getattr(job, "name", "") or ""), str(payload.get("session") or "")
        kind = str(payload.get("se_kind") or str(getattr(job, "description", "") or "").split("｜", 1)[0]).strip()
        kind = kind if kind in KIND_RANK else "segment"
        bot, date_text = str(payload.get("se_bot") or bot_of_umo(target)), str(payload.get("se_date") or _job_date(name))
        try:
            minute = int(payload.get("se_minute"))
        except Exception:
            tail = name.split(date_text, 1)[-1].split() if date_text else []
            minute = clock_to_minute(tail[0]) if tail else None
        promise = payload.get("se_promise") if isinstance(payload.get("se_promise"), dict) else None
        if kind == "promise" and promise is None and minute is not None:
            promise = next(({"what": str(it.get("what") or ""), "with": promise_with_for(it, bot, self.label_fn)} for m, it in self._promise_slots(bot, date_text) if m == minute), None)
        mk = str(payload.get("se_msg_kind") or "").strip().lower()
        return {
            "kind": kind, "bot": bot, "date": date_text, "minute": minute, "postponed": int(payload.get("se_postponed") or 0),
            "purpose": str(payload.get("se_purpose") or "").strip(), "entry_key": str(payload.get("se_entry_key") or "").strip(),
            "msg_at": str(payload.get("se_msg_at") or "").strip(), "msg_kind": mk if mk in MSG_KINDS else "",
            "promise": promise, "job_id": str(getattr(job, "job_id", "") or ""), "extra": str(payload.get("se_extra") or "").strip(),
            **{k: payload.get(f"se_{k}") if isinstance(payload.get(f"se_{k}"), dict) else None for k in ("training", "done", "question")},
            "food_ids": [str(x) for x in (payload.get("se_food_ids") or ()) if str(x)] if isinstance(payload.get("se_food_ids"), list) else [],
        }

    def _promise_slots(self, bot: str, date_text: str) -> list[tuple[int, dict]]:
        try:
            return [(m, it) for it in (self.promises.open_for(bot, date_text, days=1) if self.promises else ()) if (m := clock_to_minute(it.get("time"))) is not None]
        except Exception:
            return []

    # ---------- Trigger 层：5 类触发 + 定时约定 + 手动触发 + 撤排联动 ----------

    async def fire_now(self, bot: str, extra: str = "") -> str:
        if not self.enabled:
            return "主动对话没开（life_state.proactive_enable）"
        if self._cron() is None:
            return "cron 不可用"
        if not (targets := self._targets(bot)):
            return "没配这个机器人的目标会话"
        ok = await self._enqueue(bot, "manual", timeutil.now(self.timezone) + datetime.timedelta(seconds=3), targets=targets[:1], purpose="这会儿闲下来想找主人说句话", extra=str(extra or "").strip())
        return "已排：几秒后发出" if ok else "排任务失败（看日志）"

    async def ask_now(self, bot: str, question: str, invitation_id: str = "") -> bool:
        if not self.enabled or not (targets := self._targets(bot)):
            return False
        return bool(await self._enqueue(bot, "question", timeutil.now(self.timezone) + datetime.timedelta(seconds=3), targets=targets[:1], question={"text": str(question or ""), "invitation_id": invitation_id}))

    async def sync_live(self, bot: str, date_text: str, now: datetime.datetime | None = None) -> int:
        cron, targets = self._cron(), self._targets(bot)
        if not self.enabled or not targets or cron is None:
            return 0
        local_now, day = self._local_now(now), datetime.date.fromisoformat(str(date_text))
        wanted = self._promise_slots(bot, date_text)
        wanted_mins, have = {m for m, _ in wanted}, set()
        for job in await self._list_jobs(cron, bot=bot, date_text=date_text):
            meta = self._meta_of(job, dict(getattr(job, "payload", None) or {}))
            if meta["kind"] == "training" or (meta["kind"] == "promise" and meta.get("minute") not in wanted_mins):
                await self._delete_job(cron, job.job_id)
            else:
                have.add((meta["kind"], meta.get("minute")))
        created = 0
        for minute, item in wanted:
            at = datetime.datetime.combine(day, datetime.time(0, 0), tzinfo=self.timezone) + datetime.timedelta(minutes=minute)
            if ("promise", minute) not in have and at > local_now:
                created += await self._enqueue(bot, "promise", at, targets=targets, date=date_text, minute=minute, promise={"what": str(item.get("what") or ""), "with": promise_with_for(item, bot, self.label_fn)})
        return created

    async def schedule_segment_msg(self, bot: str, entry: dict, *, node: str = "end", purpose: str = "", kind: str = "segment", msg_kind: str = "", now: datetime.datetime | None = None, delay_seconds: int | None = None) -> int:
        cron, targets = self._cron(), self._targets(bot)
        if not self.enabled or not targets or cron is None:
            return 0
        real_now = timeutil.now(self.timezone)
        local_now = max(self._local_now(now), real_now)
        p_txt = clean_line(purpose or entry.get("msg_purpose") or entry.get("doing") or "", 140)
        norm_mk = infer_msg_kind({"kind": kind, "msg_kind": msg_kind or entry.get("msg_kind"), "purpose": p_txt})
        if delay_seconds is None:
            delay_seconds = random.randint(60, 150) if (node == "start" and "早安" in p_txt) else (random.randint(20, 55) if node == "start" else random.randint(15, 40))
        at = (local_now + datetime.timedelta(seconds=max(1, int(delay_seconds)))).replace(microsecond=0)
        s_raw, eid = str(entry.get("start") or "").strip(), str(entry.get("id") or "").strip()
        entry_key = f"{s_raw[:10] if len(s_raw) >= 10 else at.date().isoformat()}/{eid}" if eid else ""
        if entry_key and bot in self._dropped_entry_keys:
            self._dropped_entry_keys[bot].difference_update({entry_key, eid})
        picked = []
        for target in targets:
            jobs = [] if kind in ("asked", "intent", "given") else await self._list_jobs(cron, target=target)
            if not any(
                ((om := self._meta_of(j, p := dict(getattr(j, "payload", None) or {}))).get("entry_key") == entry_key and bool(entry_key))
                or (om["kind"] == "promise" and (ra := _parse_iso(p.get("run_at"), self.timezone)) is not None and abs((ra - at).total_seconds()) <= DONE_SKIP_MINUTES * 60)
                for j in jobs if (ra0 := _parse_iso((getattr(j, "payload", None) or {}).get("run_at"), self.timezone)) is None or (real_now - ra0).total_seconds() <= 60
            ):
                picked.append(target)
        return await self._enqueue(bot, kind, at, targets=picked, purpose=p_txt, entry_key=entry_key, msg_at=node, msg_kind=norm_mk, done={k: str(entry.get(k) or "") for k in ("doing", "result", "place", "start", "end")})

    async def notify_done(self, now: datetime.datetime | None = None, *, bots: list[str] | None = None, world=None) -> int:
        self._capture_loop()
        store = world or self.world
        if not self.enabled or store is None:
            return 0
        local_now = self._local_now(now)
        flat, bot_list = local_now.replace(tzinfo=None), (list(bots) if bots is not None else self._default_bots())
        _home, zones = self._home_zones(store, flat)
        sleeping, scheduled, tomorrow = self._master_sleeping(local_now, store), 0, (flat.date() + datetime.timedelta(days=1)).isoformat()

        async def dispatch(bot: str, item: dict, node: str, key: str, kind: str, purpose: str, mk: str, prev_out, cur_out) -> int:
            store.mark_msg_fired(bot, key)
            if sleeping:
                transit = node == "start" and prev_out is not None and cur_out is not None and prev_out != cur_out
                if not (kind == "segment" and mk == "routine" and (transit or any(w in purpose for w in ("早安", "晚安")))) and self.companionship is not None:
                    self.companionship.safe("defer_notice", bot, kind, purpose, local_now)
                return 0
            try:
                return await self.schedule_segment_msg(bot, item, node=node, purpose=purpose, kind=kind, msg_kind=mk, now=local_now)
            except Exception:
                logger.warning("[super_enhance/life] 排 %s 节点主动对话失败", node, exc_info=True)
                return 0

        for bot in bot_list:
            fired, items, prev_valid = set(store.fired_msgs(bot)), store.activities(bot, flat), None
            tmr_acts = [x for x in store.entries(tomorrow, bot) if not is_event(x)]
            for idx, item in enumerate(items):
                if is_event(item):
                    continue
                start, end = parse_time(item.get("start")), (parse_time(item.get("end")) if item.get("end") else None)
                if real_stop(item):
                    if start and start <= flat and (end is None or end > start) and (item.get("at_home") is not None or str(item.get("place") or "").strip()):
                        prev_valid = item
                    continue
                if not (eid := str(item.get("id") or "").strip()):
                    prev_valid = item
                    continue
                s_raw = str(item.get("start") or "").strip()
                day = s_raw[:10] if len(s_raw) >= 10 else flat.date().isoformat()
                cur_out = zones.classify(str(item.get("place") or ""), at_home=item.get("at_home")) in ("away", "route")
                prev_out = zones.classify(str(prev_valid.get("place") or ""), at_home=prev_valid.get("at_home")) in ("away", "route") if prev_valid else None
                if start and start <= flat and (flat - start).total_seconds() <= NODE_WINDOW_SECONDS and (end is None or flat < end) and item.get("send_msg") and item.get("msg_at") == "start":
                    if (sk := f"{day}/{eid}:start") not in fired:
                        fired.add(sk)
                        scheduled += await dispatch(bot, item, "start", sk, "segment", clean_line(item.get("msg_purpose") or item.get("doing") or "", 140), infer_msg_kind(item), prev_out, cur_out)
                prev_valid = item
                if start is None or end is None or end > flat:
                    continue
                iid = str(item.get("intent") or "").strip()
                intent_done = bool(iid and not any(str(o.get("intent") or "") == iid and not real_stop(o) and (not o.get("end") or (parse_time(o.get("end")) or flat) > flat) for o in (list(items[idx + 1 :]) + tmr_acts)) and store.drop_intention(iid))
                if (flat - end).total_seconds() > NODE_WINDOW_SECONDS:
                    continue
                doing, res = clean_line(item.get("doing") or item.get("place") or "", 60), clean_line(item.get("result") or "", 60)
                ek_kind, ek_purpose = (
                    ("asked", f"你刚把主人交代的「{doing}」弄完了" + (f"（{res}）" if res else "")) if item.get("asked")
                    else ("segment", clean_line(item.get("msg_purpose") or doing, 140)) if (item.get("send_msg") and item.get("msg_at") == "end")
                    else ("given", f"你刚给主人弄好了一样东西（{doing}）") if gives_to_master(item)
                    else ("intent", f"刚才一直盘算的那件事弄好了：{doing}") if intent_done else ("", "")
                )
                if ek_kind and (ek := f"{day}/{eid}:end") not in fired:
                    fired.add(ek)
                    scheduled += await dispatch(bot, item, "end", ek, ek_kind, ek_purpose, infer_msg_kind({"kind": ek_kind, "msg_kind": item.get("msg_kind"), "purpose": ek_purpose}), prev_out, cur_out)
            if store.done_mark(bot) != (ft := fmt_time(flat)):
                store.set_done_mark(bot, ft)

        scheduled += await self.notify_untouched_master_food(local_now, bots=bot_list, world=store, things=self.things)
        scheduled += await self.schedule_idle_poke(local_now, bots=bot_list, world=store)
        return scheduled

    async def notify_untouched_master_food(self, now: datetime.datetime | None = None, *, bots: list[str] | None = None, world=None, things=None) -> int:
        store, ts, local_now = (world or self.world), (things or self.things), self._local_now(now)
        if not self.enabled or store is None or ts is None or self._cron() is None or not hasattr(ts, "untouched_master_foods") or self._master_sleeping(local_now, store):
            return 0
        try:
            untouched = ts.untouched_master_foods(local_now) or []
        except Exception:
            return 0
        if not untouched:
            return 0
        flat = local_now.replace(tzinfo=None)
        _home, zones = self._home_zones(store, flat)
        total = 0
        for idx, bot in enumerate(list(bots) if bots is not None else self._default_bots()):
            ref = (store.current(bot, flat) or store.last_activity(bot, flat)) if self._targets(bot) else None
            if ref is None or is_sleep(ref) or not zones.is_home_interior(str(ref.get("place") or ""), at_home=ref.get("at_home")):
                continue
            fired = set(store.fired_msgs(bot))
            if not (fresh := [f for f in untouched if f"untouched_food:{f['id']}:{f['at']}" not in fired]):
                continue
            names = "、".join(dict.fromkeys(str(f["name"]) for f in fresh if f.get("name")))
            max_mins = max(int(f.get("minutes") or 30) for f in fresh)
            if (c := await self._enqueue(bot, "food_untouched", (local_now + datetime.timedelta(seconds=15 + idx * 10)).replace(microsecond=0), msg_kind="routine", purpose=f"摆在主人跟前的「{names}」已经放了约 {max_mins} 分钟，主人还没有动。", food_ids=[str(f["id"]) for f in fresh if f.get("id")])):
                for f in fresh:
                    store.mark_msg_fired(bot, f"untouched_food:{f['id']}:{f['at']}")
                total += c
        return total

    async def schedule_idle_poke(self, now: datetime.datetime | None = None, *, bots: list[str] | None = None, world=None) -> int:
        store, cron, local_now = (world or self.world), self._cron(), self._local_now(now)
        if not self.enabled or store is None or cron is None or self._master_sleeping(local_now, store):
            return 0
        flat = local_now.replace(tzinfo=None)
        all_targets = [(b, t) for b in (list(bots) if bots is not None else self._default_bots()) for t in self._targets(b)]
        if not all_targets:
            return 0
        for _b, t in all_targets:
            if any((ra := _parse_iso((getattr(j, "payload", None) or {}).get("run_at"), self.timezone)) is None or (local_now - ra).total_seconds() <= 60 for j in await self._list_jobs(cron, target=t)):
                return 0
        now_ts, day_str, last_ts, bot_ts = local_now.timestamp(), local_now.date().isoformat(), 0.0, {}
        for bot, target in all_targets:
            v = max(float(((self._chat(target).get("last") or {}).get("ts")) or 0.0), float(self._last_dispatched_ts.get(target) or 0.0))
            last_ts, bot_ts[bot] = max(last_ts, v), max(bot_ts.get(bot, 0.0), v)
        late = local_now.hour >= 22 or local_now.hour < 5
        lo, hi = IDLE_POKE_NIGHT if late else IDLE_POKE_DAY
        seed = sum((i + 1) * ord(c) for i, c in enumerate(f"{day_str}:{int(last_ts // 600)}"))
        if last_ts <= 0 or now_ts - last_ts < lo + (seed % max(1, hi - lo)):
            return 0
        _home, zones = self._home_zones(store, flat)
        cands = [(bot_ts.get(b, 0.0), b, t, ref) for b, t in all_targets if (ref := store.current(b, flat) or store.last_activity(b, flat)) is not None and not is_sleep(ref) and (ref.get("idle") or zones.classify(str(ref.get("place") or ""), at_home=ref.get("at_home")) not in ("away", "route"))]
        if not cands:
            return 0
        _, bot, target, ref = min(cands, key=lambda x: x[0])
        if (poke_key := f"idle_poke:{day_str}:{int(last_ts)}") in set(store.fired_msgs(bot)):
            return 0
        doing, place, mood = clean_line(ref.get("doing") or "", 48), clean_line(ref.get("place") or "", 28), clean_line(ref.get("mood") or "", 40)
        bits = [x for x in (f"你这会儿在{place}（{doing}）" if (place and doing) else (f"你这会儿正{doing}" if doing else ""), f"心情：{mood}" if mood else "") if x]
        prefix, mins = (("；".join(bits) + "。") if bits else ""), max(1, int(round((now_ts - last_ts) / 60.0)))
        purpose = f"{prefix}现在已经 {local_now.strftime('%H:%M')} 了，主人还没睡，也差不多 {mins} 分钟没搭话了——自然开口陪他聊两句" if late else f"{prefix}已经差不多 {mins} 分钟没跟主人搭话了——顺着眼下的心情随便戳他一句"
        if await self._enqueue(bot, "idle_poke", (local_now + datetime.timedelta(seconds=random.randint(25, 65))).replace(microsecond=0), targets=[target], purpose=purpose, msg_kind="casual"):
            store.mark_msg_fired(bot, poke_key)
            return 1
        return 0

    async def on_master_wake(self, now: datetime.datetime | None = None) -> int:
        if not self.enabled or self.world is None or self._cron() is None:
            return 0
        local_now = self._local_now(now)
        flat = local_now.replace(tzinfo=None)
        home, zones = self._home_zones(self.world, flat)
        cands = [b for b in self._default_bots() if self._targets(b) and (ref := self.world.current(b, flat) or self.world.last_activity(b, flat)) is not None and not is_sleep(ref) and zones.classify(str(ref.get("place") or ""), at_home=ref.get("at_home")) not in ("away", "route")]
        if not cands:
            if self.companionship is not None:
                self.companionship.safe("record_master_wake", local_now, ())
            return 0
        today, parity = flat.date().isoformat(), flat.date().toordinal() % len(cands)
        ordered = [b for _i, b in sorted(enumerate(cands), key=lambda p: (0 if self._deferred_notices(p[1], local_now) else 1, 0 if any(x.get("meal") for x in self.world.entries(today, p[1])) else 1, (p[0] - parity) % len(cands)))]
        purpose = f"主人刚睡醒起床了（你在{'船屋' if home == '海边小镇' else '屋'}里看见他起来），跟他说声早安或自然招呼一声；若有睡着时攒着的事或留着的饭菜顺嘴提一句"
        created, offset = 0, 0
        for bot in ordered:
            offset += random.randint(45, 75)
            created += await self._enqueue(bot, "wake_greet", (local_now + datetime.timedelta(seconds=offset)).replace(microsecond=0), purpose=purpose, msg_kind="routine")
        if self.companionship is not None:
            self.companionship.safe("record_master_wake", local_now, ordered)
        return created

    def on_entries_dropped(self, who: str, entry_keys: set[str] | list[str]) -> None:
        bot, keys = str(who or "").strip(), {str(k).strip() for k in (entry_keys or ()) if str(k).strip()}
        if not bot or not keys or bot == "master":
            return
        for k in keys:
            self._dropped_entry_keys.setdefault(bot, set()).update({k, k.split("/", 1)[-1]})
        if self.world is not None:
            for fk in list(self.world.fired_msgs(bot)):
                base = fk.rsplit(":", 1)[0]
                if fk in keys or base in keys or base.split("/", 1)[-1] in keys:
                    self.world.unmark_msg_fired(bot, fk)
        if self._cron() is None:
            return
        try:
            task = asyncio.get_running_loop().create_task(self._delete_dropped_jobs(bot, keys))
            self._bg_tasks.add(task)
            task.add_done_callback(self._bg_tasks.discard)
        except RuntimeError:
            if self._loop is not None and self._loop.is_running():
                asyncio.run_coroutine_threadsafe(self._delete_dropped_jobs(bot, keys), self._loop)

    async def _delete_dropped_jobs(self, bot: str, keys: set[str]) -> int:
        if (cron := self._cron()) is None:
            return 0
        return sum([int(await self._delete_job(cron, j.job_id)) for j in await self._list_jobs(cron, bot=bot) if (ek := str((getattr(j, "payload", None) or {}).get("se_entry_key") or "").strip()) and (ek in keys or ek.split("/", 1)[-1] in keys)])

    # ---------- GatePipeline 层：开火闸门、跨号互斥与错峰顺延 ----------

    def install_gate(self) -> bool:
        self._capture_loop()
        cron = self._cron()
        cur = getattr(cron, "_run_active_agent_job", None) if cron is not None else None
        if cur is None:
            return False
        if getattr(cur, "_se_planner", None) is self:
            return True
        orig = getattr(cur, "_se_orig", None) or cur
        async def gated(job, *args, **kwargs):
            return await self._gated_run(orig, job, args, kwargs)
        gated._se_orig, gated._se_planner = orig, self
        cron._run_active_agent_job = gated
        self._gate_cron = cron
        return True

    def uninstall_gate(self) -> None:
        cron, self._gate_cron = self._gate_cron, None
        cur = getattr(cron, "_run_active_agent_job", None) if cron is not None else None
        if getattr(cur, "_se_planner", None) is not self:
            return
        orig = cur._se_orig
        cron.__dict__.pop("_run_active_agent_job", None) if getattr(orig, "__self__", None) is cron else setattr(cron, "_run_active_agent_job", orig)

    def _master_lock(self, target: str) -> asyncio.Lock:
        return self._master_locks.setdefault(target.split(":", 1)[1] if ":" in target else target, asyncio.Lock())

    def _entry_still_valid(self, bot: str, entry_key: str) -> bool:
        if not entry_key:
            return True
        dropped = self._dropped_entry_keys.get(bot, set())
        if entry_key in dropped or entry_key.split("/", 1)[-1] in dropped:
            return False
        if self.world is None or "/" not in entry_key:
            return True
        day, eid = entry_key.split("/", 1)
        try:
            found = next((x for x in self.world.entries(day, bot) if str(x.get("id") or "") == eid), None)
            return found is not None and not real_stop(found)
        except Exception:
            return True

    def _stale(self, meta: dict, at_ts: float) -> bool:
        if meta.get("kind") not in TIMELY_KINDS or not isinstance(meta.get("minute"), int):
            return False
        try:
            planned = datetime.datetime.combine(datetime.date.fromisoformat(str(meta.get("date") or "")), datetime.time(), tzinfo=self.timezone) + datetime.timedelta(minutes=meta["minute"])
            return at_ts - planned.timestamp() > TIMELY_STALE_MINUTES * 60
        except ValueError:
            return False

    async def _gated_run(self, orig, job, args, kwargs):
        if not str(getattr(job, "name", "") or "").startswith(JOB_PREFIX):
            return await orig(job, *args, **kwargs)
        try:
            run = await self._before_fire(job)
        except Exception:
            logger.error("[super_enhance/life] 主动对话闸门异常，按原样执行", exc_info=True)
            run = job
        if run is None:
            return None
        target, started = str((getattr(run, "payload", None) or {}).get("session") or ""), time.time()
        try:
            return await orig(run, *args, **kwargs)
        finally:
            self._after_fire(run, target, started)

    def _activity_snapshot(self, bot: str, target: str, now_ts: float, quiet: int) -> tuple[float | None, float]:
        busy_latest, sib_latest = 0.0, 0.0
        for umo in self._master_chats(target):
            is_sib = bot_of_umo(umo) not in ("", bot)
            if umo in self._inflight:
                return now_ts, (now_ts if is_sib else sib_latest)
            items = self._raw_items(umo, now_ts)
            try:
                last = float(self.activity_fn(umo) or 0.0) if self.activity_fn else 0.0
            except Exception:
                last = 0.0
            if umo != target and last > 0 and items and items[-1].get("src") == "proactive" and abs(last - float(items[-1].get("ts") or 0.0)) <= 2.0:
                last = max((float(m.get("ts") or 0.0) for m in items if m.get("src") != "proactive"), default=0.0)
            if last <= now_ts + 120:
                busy_latest = max(busy_latest, min(last, now_ts))
            if is_sib:
                cand = max(float(self._last_dispatched_ts.get(umo) or 0.0), float(self.sent_fn(umo) or 0.0) if self.sent_fn else 0.0)
                for msg in reversed(items):
                    if msg.get("src") == "proactive":
                        cand = max(cand, float(msg.get("ts") or 0.0))
                        break
                if cand <= now_ts + 120:
                    sib_latest = max(sib_latest, min(cand, now_ts))
        return (busy_latest if (busy_latest and now_ts - busy_latest < quiet) else None), sib_latest

    async def _before_fire(self, job):
        payload = dict(getattr(job, "payload", None) or {})
        target = str(payload.get("session") or "").strip()
        if not target or not self.enabled:
            return job
        meta, cron = self._meta_of(job, payload), self._cron()
        async with self._master_lock(target):
            if (db := getattr(cron, "db", None)) is not None and (jid := getattr(job, "job_id", None)) and await db.get_cron_job(jid) is None:
                return None
            if meta.get("entry_key") and not self._entry_still_valid(meta["bot"], meta["entry_key"]):
                return None
            now, now_ts = timeutil.now(self.timezone), time.time()
            if meta["kind"] == "food_untouched":
                if self._master_sleeping(now):
                    return None
                if meta.get("food_ids") and self.things is not None:
                    still = {str(f["id"]) for f in (self.things.untouched_master_foods(now, min_minutes=0, max_minutes=0) or ())}
                    if not any(fid in still for fid in meta["food_ids"]):
                        return None
            if self._stale(meta, now_ts):
                return None
            quiet = ASKED_QUIET_SECONDS if meta["kind"] in ("asked", "intent") else QUIET_SECONDS
            busy_since, sib_ts = self._activity_snapshot(meta["bot"], target, now_ts, quiet)
            busy_since = None if meta["kind"] in ("manual", "question") else busy_since
            sib_ts = 0.0 if meta["kind"] in ("manual", "question", "promise") else sib_ts
            sib_at = (now_ts + max(60.0, SIBLING_GAP_SECONDS - max(0.0, now_ts - sib_ts)) + random.randint(25, 80)) if (sib_ts > 0 and now_ts - sib_ts < SIBLING_GAP_SECONDS) else 0.0
            if busy_since is not None or sib_at > 0:
                at_ts = max(busy_since + quiet, now_ts + MIN_DELAY_SECONDS, sib_at) if busy_since is not None else sib_at
                if self._stale(meta, at_ts) or meta["postponed"] >= MAX_POSTPONES or cron is None:
                    return None
                await self._postpone(cron, job, payload, meta, at_ts, busy_since if busy_since is not None else sib_ts, reason="" if busy_since is not None else "另一号刚发过主动消息，错峰顺延")
                return None
            if meta["kind"] == "training" and self.training_done_fn is not None and not await self.training_done_fn(meta["bot"], str((meta.get("training") or {}).get("id") or "")):
                return None
            tok = object()
            self._inflight.setdefault(target, set()).add(tok)
            self._last_dispatched_ts[target] = now_ts
        try:
            now_local = timeutil.now(self.timezone)
            anchor = self._resolve_world_now(meta, now_local)
            if anchor is not None and meta.get("job_id"):
                self._active_world_now[str(meta["job_id"])] = anchor
            payload["note"] = self.build_note(meta, now_local, self._chat(target), target=target)
            return _JobView(job, payload, inflight_token=tok)
        except BaseException:
            if meta.get("job_id"):
                self._active_world_now.pop(str(meta["job_id"]), None)
            if (b := self._inflight.get(target)) is not None:
                b.discard(tok)
                if not b:
                    self._inflight.pop(target, None)
            raise

    def _resolve_world_now(self, meta: dict, now_local: datetime.datetime) -> datetime.datetime | None:
        """段尾主动消息（msg_at='end' / entry_key 以 ':end' 结尾）触发时，若当前时钟已跨入下一段，
        将注入世界线的视角锚点钉回原段 end - 1 秒，避免把下一段提前泄露成「你现在」与段尾串台。"""
        if self.world is None:
            return None
        entry_key = str(meta.get("entry_key") or "").strip()
        msg_at = str(meta.get("msg_at") or "").strip().lower()
        if msg_at != "end" and not entry_key.endswith(":end"):
            return None
        if "/" not in entry_key:
            return None
        day_part, rest = entry_key.split("/", 1)
        eid = rest.split(":", 1)[0].strip()
        bot = str(meta.get("bot") or "").strip()
        if not day_part or not eid or not bot:
            return None
        entry = next((e for e in (self.world.entries(day_part, bot) or ()) if str(e.get("id") or "") == eid), None)
        if not isinstance(entry, dict) or not entry.get("end"):
            return None
        end_dt = parse_time(entry.get("end"))
        start_dt = parse_time(entry.get("start"))
        if end_dt is None:
            return None
        now_flat = now_local.replace(tzinfo=None)
        if now_flat < end_dt or (now_flat - end_dt).total_seconds() > 45 * 60:
            return None
        anchor_flat = end_dt - datetime.timedelta(seconds=1)
        if start_dt is not None and anchor_flat < start_dt:
            anchor_flat = start_dt
        return anchor_flat.replace(tzinfo=self.timezone)

    def world_now_for_event(self, event) -> datetime.datetime | None:
        """给 service.on_cron_request 取出当前正在执行的主动任务专属世界线时间锚点（段尾锚定原段末尾，其余 None）。"""
        if not is_proactive_event(event):
            return None
        job_id = str((event.get_extra("cron_job") or {}).get("id") or "").strip()
        return self._active_world_now.get(job_id) if job_id else None

    def _after_fire(self, run, target: str, started: float) -> None:
        jid = str(getattr(run, "job_id", "") or "").strip()
        if jid:
            self._active_world_now.pop(jid, None)
        if (b := self._inflight.get(target)) is not None:
            b.discard(getattr(run, "_inflight_token", None))
            if not b:
                self._inflight.pop(target, None)
        try:
            meta = self._meta_of(run, dict(getattr(run, "payload", None) or {}))
            sent, now_local = (float(self.sent_fn(target) or 0.0) if self.sent_fn else 0.0), timeutil.now(self.timezone)
            if sent >= started:
                self._last_dispatched_ts[target] = sent
                for n in self._deferred_notices(meta["bot"], now_local):
                    self.companionship.safe("delete_notice", meta["bot"], ts=n.get("ts") or n.get("at"))
                # 请示问话真发出去了：就地把这条请示标成已问，免得补写等确认超时后又被定时巡检补发一遍
                if meta["kind"] == "question" and self.companionship is not None and (inv := str((meta.get("question") or {}).get("invitation_id") or "").strip()):
                    self.companionship.safe("mark_decision_asked", inv, now_local)
            else:
                self._last_dispatched_ts[target] = sent if sent > 0 else self._last_dispatched_ts.pop(target, 0.0)
                if sent <= 0:
                    self._last_dispatched_ts.pop(target, None)
                if self.companionship is not None and self._master_sleeping(now_local):
                    self.companionship.safe("defer_notice", meta["bot"], meta, now_local)
        except Exception:
            logger.debug("[super_enhance/life] 记录主动对话结果失败", exc_info=True)

    async def _postpone(self, cron, job, payload: dict, meta: dict, at_ts: float, busy_since: float, reason: str = "") -> None:
        tz, target = self.timezone, str(payload.get("session") or "")
        at = datetime.datetime.fromtimestamp(math.ceil(at_ts), tz)
        rkey = lambda m: (KIND_RANK.get(m.get("kind"), 0), -(m["minute"] if isinstance(m.get("minute"), int) else 10**6), m.get("job_id") or "")
        for other in await self._list_jobs(cron, target=target, exclude=meta["job_id"]):
            op = dict(getattr(other, "payload", None) or {})
            if (ra := _parse_iso(op.get("run_at"), tz)) is None or ra.timestamp() > at_ts + MERGE_SECONDS:
                continue
            if rkey(self._meta_of(other, op)) > rkey(meta):
                return
            await self._delete_job(cron, other.job_id)
        meta = dict(meta, postponed=meta["postponed"] + 1)
        await self._add_job(cron, meta, target, at, payload={**{k: v for k, v in payload.items() if k != "run_at"}, **self._meta_payload(meta)}, description=getattr(job, "description", None))
        logger.info("[super_enhance/life] [%s] 主动对话（%s）：%s到 %s", meta["bot"], KIND_LABEL.get(meta["kind"], meta["kind"]), reason or f"{datetime.datetime.fromtimestamp(busy_since, tz).strftime('%H:%M')} 刚聊过，顺延", at.strftime("%H:%M:%S"))

    # ---------- PromptBuilder 层：上下文提取与提示词拼装 ----------

    def prepare_request(self, event, req) -> bool:
        if req is None or not is_proactive_event(event):
            return False
        if (note := str((event.get_extra("cron_job") or {}).get("note") or "").strip()):
            req.prompt = note
        if (idx := str(getattr(req, "system_prompt", "") or "").find(CRON_SYSTEM_MARK)) >= 0:
            req.system_prompt = str(req.system_prompt)[:idx].rstrip()
        return True

    def _raw_items(self, target: str, now_ts: float | None = None) -> list[dict]:
        if self.recent_fn is not None:
            try:
                return list(self.recent_fn(target) or [])
            except Exception:
                return []
        if self.raw_log is None:
            return []
        try:
            ref_ts = now_ts if now_ts is not None else time.time()
            since_ts, since_dt = ref_ts - 86400, datetime.datetime.fromtimestamp(ref_ts - 86400, self.timezone)
            if hasattr(self.raw_log, "read_day"):
                out, cur, end_d = [], since_dt.date(), datetime.datetime.fromtimestamp(ref_ts, self.timezone).date()
                while cur <= end_d:
                    out.extend(m for m in (self.raw_log.read_day(cur.isoformat()) or []) if str(m.get("umo") or "") == target and float(m.get("ts") or 0.0) >= since_ts)
                    cur += datetime.timedelta(days=1)
                return sorted(out, key=lambda x: float(x.get("ts") or 0.0))
            if hasattr(self.raw_log, "read_since"):
                return [m for m in (self.raw_log.read_since(since_dt) or []) if str(m.get("umo") or "") == target]
        except Exception:
            pass
        return []

    def _chat(self, target: str) -> dict:
        items = self._raw_items(target)
        idx = next((i for i in range(len(items) - 1, -1, -1) if items[i].get("role") == "user"), -1)
        return {"last": items[-1] if items else None, "last_user": items[idx] if idx >= 0 else None, "unreplied": [m for m in items[idx + 1 :] if m.get("src") == "proactive"], "items": items}

    def _recent_sibling_proactive_line(self, bot: str, target: str, now: datetime.datetime) -> str:
        if not (target := target or (self._targets(bot)[0] if self._targets(bot) else "")):
            return ""
        now_ts, best = self._local_now(now).timestamp(), (0.0, None, "")
        for umo in self._master_chats(target):
            if (sib := bot_of_umo(umo)) in ("", bot):
                continue
            for msg in reversed(self._raw_items(umo, now_ts)):
                if msg.get("src") == "proactive":
                    if 0 <= now_ts - (mts := float(msg.get("ts") or 0.0)) <= SIBLING_RECENT_SECONDS and mts > best[0]:
                        best = (mts, msg, sib)
                    break
        if best[1] is None:
            return ""
        sib_lbl = (self.label_fn(best[2]) if callable(self.label_fn) else "") or best[2]
        return f"顺带一提：{max(1, int(round((now_ts - best[0]) / 60.0)))} 分钟前（{datetime.datetime.fromtimestamp(best[0], self.timezone).strftime('%H:%M')}）{sib_lbl}刚给主人发过消息：「{clean_line(best[1].get('text'), 100)}」。同样的情况不用再重复报一遍；你只按自己的性子说你自己想说的那句就行。"

    def _purpose_line(self, meta: dict, chat: dict | None, floor: datetime.datetime) -> str:
        kind = meta.get("kind") or "segment"
        if kind == "question":
            return f"你想问主人一件事：{(meta.get('question') or {}).get('text') or ''}（用你自己的话自然问出去，别替他答；若是邀请，问完可以先做自己的事，没回复前不算同意）"
        if kind == "promise":
            p = meta.get("promise") or {}
            return f"你答应过的约定到点了：{p.get('what') or ''}{('（和' + str(p['with']).strip() + '）') if str(p.get('with') or '').strip() else ''}（记得主动提起，除非主人后来定的规矩不许这会儿找他）"
        if kind == "training":
            t = meta.get("training") or {}
            return f"你刚把在练的「{t.get('what') or ''}」练够了{('（标准：%s）' % t['standard']) if t.get('standard') else ''}，这是练成后头一回找主人"
        if (purpose := str(meta.get("purpose") or "").strip()):
            lu = (chat or {}).get("last_user")
            return purpose + ("（你们今天已经说过话了，不用再专门道早安，顺着之前的话自然说就好）" if ("早安" in purpose and lu and float(lu.get("ts") or 0.0) >= floor.timestamp()) else "")
        if (done := meta.get("done") or {}).get("doing"):
            return f"{done['doing']}{('（结果：%s）' % done['result']) if done.get('result') else ''}"
        return "这会儿闲下来想找主人说句话"

    def build_note(self, meta: dict, now: datetime.datetime, chat: dict | None = None, target: str = "") -> str:
        kind, bot, local_now = (meta.get("kind") or "segment"), str(meta.get("bot") or ""), self._local_now(now)
        floor = local_now.replace(hour=DAY_START_HOUR, minute=0, second=0, microsecond=0)
        floor = floor - datetime.timedelta(days=1) if local_now < floor else floor
        lines = [f"【主动发消息】现在是 {format_datetime(local_now)}。这一轮主人还没开口，是你自己这会儿想找他说句话：", f"起因：{self._purpose_line(meta, chat, floor)}"]
        if self._master_sleeping(local_now):
            lines.append("主人这会儿还在睡觉：你确实有事想跟他说，但也要照顾着他在休息；发不发、怎么说、说什么由你自己拿主意。")
        if (bits := [f"{str(n.get('at') or '')[11:16]} {clean_line(n.get('text'), 80)}".strip() for n in self._deferred_notices(bot, local_now)[-3:] if n.get("text")]):
            lines.append("另外，之前主人睡觉期间有件事已经发生了、当时没吵他（%s）。注意这是之前发生并已结束的事，顺口可当稍早的小见闻带一句，不顺口不必硬提。" % "；".join(bits))
        if (sib := self._recent_sibling_proactive_line(bot, target, local_now)):
            lines.append(sib)
        if (sent := [(datetime.datetime.fromtimestamp(float(it.get("ts")), self.timezone), clean_line(it.get("text"), SENT_TEXT_LEN)) for it in ((chat or {}).get("items") or []) if it.get("src") == "proactive" and float(it.get("ts") or 0.0) >= floor.timestamp()][-SENT_TODAY_LIMIT:]):
            lines.extend(["你今天主动发过的话："] + [f"- {timeutil.day_hm(m)} {t}" for m, t in sent])
        if (extra := str(self.cfg.get("proactive_extra_requirements") or "").strip()):
            lines.append(f"额外要求：{extra}")
        if (once := str(meta.get("extra") or "").strip()):
            lines.append(f"这一条的额外要求：{once}")
        lines.append("")
        if kind == "question":
            lines.append("调用 send_message_to_user 把这句问出去（必须发，不要调用 stay_silent；发出后本轮自动结束，不会重复外发）。")
        else:
            lines.append("开口感觉：像同屋里随口搭话一样自然起头，别写成工作进度播报；紧扣上面「起因」这一件事聊开，留个话头让主人好接话；若顺着世界线里和主人一起做的事开口，自然把具体场景和物件带出来（别光甩「擦得真仔细」「改窄了」「别翻」这类无头代词，让主人一眼听懂你们在哪、在干什么）。")
            lines.append("如果眼下正好撞见有画面感的东西真想给主人看一眼，可以先用 show_view 看满意再用 send_view 一起发；平时随口说话不用勉强发图。")
            lines.append("调用 send_message_to_user 把话发给主人（不要调用 stay_silent；发出后本轮自动结束，不会重复外发，除非主人后来定的规矩明确不许这会儿找他）。" if kind in MUST_SEND else "默认就调用 send_message_to_user 顺口把话发给主人（发出后本轮自动结束，不会重复外发）；只有在几分钟内刚把完全同一件事聊透了、或主人刚明确说过别打扰时，才不调工具直接回一句「暂不发」结束（不要调 stay_silent）。")
        return "\n".join(lines)
