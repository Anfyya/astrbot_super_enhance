"""主人作息观测、延后提醒与当家拍板事项（d 编号）。

替代原 companionship.py (2,647L) + mood_judge.py (1,520L)：
- 彻底移除自动主人情绪打分（Decisions API / mood_judge / master_mood 注入）与已停用的相处近况 notes；
- 聚焦三件真正生效的事：主人快捷指令睡眠/位置状态、延后提醒 notices、当家待拍板事项 decisions。
"""

from __future__ import annotations

import datetime
from typing import Any

from astrbot.api import logger

from .facts import fact_batch
from .models import bot_of_umo
from .scenarios.seaside import LIVING_NOTE
from .world import clean_text, fmt_time, parse_time

RECORDER_NOTE = (
    "【共同生活与当家拍板记录】\n"
    "主动消息里她向主人请示拿主意的问题（下面列出的待拍板 d 编号），结合主人本批原话接续；"
    "请在输出 JSON 里放入 \"companionship\" 对象（没有相关内容的字段可省略）：\n"
    "\"companionship\": {\n"
    "  \"owner\": {\"place\": \"明确地点或空\", \"quote\": \"主人本批原话\"},\n"
    "  \"decisions\": [{\"id\": \"已有 d 编号\", \"choice\": \"主人拍板定下的具体做法/买哪样/接不接\", "
    "\"quote\": \"主人本批拍板原话\", \"status\": \"resolved/deferred/cancelled\", "
    "\"with_master\": false, \"date\": \"明确日期或空\", \"window\": \"明确时间段或空\", \"now\": false}]\n"
    "}\n"
    "说明：\n"
    "- 主人睡眠与清醒状态由快捷指令独立维护，不要根据聊天猜测；仅在主人明确交代位置时记录 owner.place。\n"
    "- decisions：主人明确回话拿主意就填 resolved（哪怕简短如“衣服吧”“先买被子”），quote 照抄主人原话完整片段；"
    "陪她一起办填 with_master=true，立刻去办填 now=true；说“等会再说”填 deferred；说“都别买/算了”填 cancelled；没提到该 d 编号就别动它。\n"
    "- 已有 d 事项的回应只写在这里，不要再给同一件事重复写 intentions。"
)

DECISION_TOPICS = ("meal", "winter_gear", "salvage_order", "sealed_loot", "dive_outing", "other")
DECISION_TOPIC_LABELS = {
    "meal": "伙食",
    "winter_gear": "过冬置办",
    "salvage_order": "打捞接单",
    "sealed_loot": "封口旧物",
    "dive_outing": "出海深潜",
    "other": "其他",
}
DECISION_LAPSE_HOURS = 24.0
MEAL_DECISION_LAPSE_HOURS = 3.0
GLOBAL_DAILY_ASK_LIMIT = 4
TOPIC_DAILY_ASK_LIMITS = {
    "meal": 2,
    "winter_gear": 1,
    "salvage_order": 1,
    "sealed_loot": 1,
    "dive_outing": 1,
    "other": 1,
}
MAX_NOTICES = 40
MAX_DECISIONS = 80


def normalize_decision_topic(value: Any) -> str:
    topic = str(value or "").strip().lower()
    return topic if topic in DECISION_TOPICS else "other"


def topic_ask_limit(topic: Any) -> int:
    return int(TOPIC_DAILY_ASK_LIMITS.get(normalize_decision_topic(topic), 1))


def format_decision_line(dec: dict[str, Any], label_fn=None) -> str:
    lbl = DECISION_TOPIC_LABELS.get(normalize_decision_topic(dec.get("topic")), "其他")
    who = str(label_fn(dec.get("bot")) if callable(label_fn) else (dec.get("bot") or ""))
    q = clean_text(dec.get("question"), 140)
    return f"[{dec.get('id') or ''}]（{lbl}/{who}问）：{q}"


def _flat(now: datetime.datetime | None) -> datetime.datetime:
    if now is None:
        return datetime.datetime.now()
    return now.replace(tzinfo=None)


class DecisionStore:
    """挂在 world_state.json['companionship'] 下的极简状态管理器。"""

    def __init__(self, world, cfg=None, raw_log=None, label_fn=None) -> None:
        self.world = world
        self.cfg = cfg
        self.raw_log = raw_log
        self.label_fn = label_fn or (lambda who: str(who or ""))
        self._cancelled_queue: list[dict[str, Any]] = []

    def _label(self, who: str) -> str:
        return str(self.label_fn(who) or who or "")

    def _bucket(self) -> dict[str, Any]:
        st = self.world._load_state()
        b = st.get("companionship")
        if not isinstance(b, dict):
            b = {}
            st["companionship"] = b
        b.setdefault("owner", {"state": "unknown", "place": "", "at": "", "source": ""})
        b.setdefault("decisions", [])
        b.setdefault("notices", [])
        b.setdefault("seq", 0)
        return b

    def _save(self) -> None:
        self.world._save_state()

    def safe(self, method: str, *args, default=None, **kwargs):
        fn = getattr(self, method, None)
        if not callable(fn):
            return default
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            logger.warning("[super_enhance/decisions] %s 失败：%s", method, e)
            return default

    # ---------- 主人作息与地点 ----------

    def owner_state(self, now: datetime.datetime | None = None, bot: str = "") -> dict[str, Any]:
        with self.world._lock:
            owner = dict(self._bucket().get("owner") or {})
        state = str(owner.get("state") or "unknown")
        if state not in ("awake", "asleep", "resting", "unknown"):
            state = "unknown"
        return {
            "state": state,
            "place": str(owner.get("place") or ""),
            "at": str(owner.get("at") or ""),
            "source": str(owner.get("source") or ""),
        }

    def resting(self, now: datetime.datetime | None = None) -> bool:
        return self.owner_state(now).get("state") in ("asleep", "resting")

    def set_sleep_state(self, state: str, now: datetime.datetime | None = None) -> dict[str, Any]:
        norm = "asleep" if str(state or "").strip().lower() in ("asleep", "resting", "sleep") else "awake"
        moment = _flat(now or self.world.now_local())
        with self.world._lock:
            b = self._bucket()
            owner = b.setdefault("owner", {})
            owner["state"] = norm
            owner["at"] = fmt_time(moment)
            owner["source"] = "webhook"
            self._save()
            return dict(owner)

    def set_owner_place(self, place: str, now: datetime.datetime | None = None, *, quote: str = "") -> None:
        p = clean_text(place, 60)
        if not p:
            return
        moment = _flat(now or self.world.now_local())
        with self.world._lock:
            b = self._bucket()
            owner = b.setdefault("owner", {})
            owner["place"] = p
            owner["place_at"] = fmt_time(moment)
            if quote:
                owner["quote"] = clean_text(quote, 120)
            self._save()

    def apply_refresh(self, now: datetime.datetime | None, bots=()) -> None:
        self._expire_decisions(now)

    def record_master_wake(self, now: datetime.datetime | None = None, greeted_bots=()) -> None:
        moment = _flat(now or self.world.now_local())
        with self.world._lock:
            b = self._bucket()
            b["last_wake_at"] = fmt_time(moment)
            b["last_wake_greeted"] = [str(x) for x in (greeted_bots or ())]
            self._save()

    def owner_state_text(self, bot: str, now: datetime.datetime | None = None) -> str:
        cur = self.owner_state(now, bot)
        parts: list[str] = []
        if cur["state"] in ("asleep", "resting"):
            parts.append("主人此刻在睡觉/休息（别大声吵醒他，有事记着等醒了再说）")
        elif cur["state"] == "awake":
            parts.append("主人此刻醒着")
        if cur["place"]:
            parts.append(f"最近交代的位置：{cur['place']}")
        return "；".join(parts)

    # ---------- 延后提醒 notices ----------

    def defer_notice(self, bot: str, text_or_meta: Any, now_or_text: Any = None, maybe_now: Any = None) -> None:
        moment = _flat(maybe_now if isinstance(maybe_now, datetime.datetime) else (
            now_or_text if isinstance(now_or_text, datetime.datetime) else self.world.now_local()
        ))
        if isinstance(text_or_meta, dict):
            text = clean_text(text_or_meta.get("purpose") or text_or_meta.get("text") or "", 140)
            kind = str(text_or_meta.get("kind") or "notice")
        elif isinstance(now_or_text, str):
            kind = str(text_or_meta or "notice")
            text = clean_text(now_or_text, 140)
        else:
            kind = "notice"
            text = clean_text(text_or_meta, 140)
        if not bot or not text:
            return
        with self.world._lock:
            b = self._bucket()
            notices: list[dict[str, Any]] = b["notices"]
            if any(n.get("bot") == bot and n.get("text") == text for n in notices[-10:]):
                return
            notices.append({
                "bot": str(bot),
                "kind": kind,
                "text": text,
                "ts": moment.timestamp(),
                "at": fmt_time(moment),
            })
            if len(notices) > MAX_NOTICES:
                del notices[:-MAX_NOTICES]
            self._save()

    def update_notice(self, bot: str, ts: Any, text: str) -> bool:
        t = clean_text(text, 140)
        if not t:
            return False
        with self.world._lock:
            for n in self._bucket()["notices"]:
                if n.get("bot") == bot and (str(n.get("ts")) == str(ts) or str(n.get("at")) == str(ts)):
                    n["text"] = t
                    self._save()
                    return True
        return False

    def delete_notice(self, bot: str, ts: Any = None, text: str | None = None) -> bool:
        with self.world._lock:
            notices = self._bucket()["notices"]
            kept = []
            removed = False
            for n in notices:
                match_bot = (not bot) or n.get("bot") == bot
                match_ts = ts is not None and (str(n.get("ts")) == str(ts) or str(n.get("at")) == str(ts))
                match_txt = text is not None and n.get("text") == text
                if match_bot and (match_ts or match_txt):
                    removed = True
                    continue
                kept.append(n)
            if removed:
                self._bucket()["notices"] = kept
                self._save()
            return removed

    # ---------- 当家待拍板 decisions (d 编号) ----------

    def _expire_decisions(self, now: datetime.datetime | None = None) -> bool:
        moment = _flat(now or self.world.now_local())
        changed = False
        with self.world._lock:
            for d in self._bucket()["decisions"]:
                if d.get("status") != "pending":
                    continue
                ref = parse_time(d.get("asked_at") or d.get("created"))
                if ref is None:
                    continue
                limit_h = MEAL_DECISION_LAPSE_HOURS if d.get("topic") == "meal" else DECISION_LAPSE_HOURS
                if (moment - ref).total_seconds() >= limit_h * 3600.0:
                    d["status"] = "lapsed"
                    d["closed_at"] = fmt_time(moment)
                    d["close_reason"] = "超时未复自动作废"
                    changed = True
            if changed:
                self._save()
        return changed

    def open_decision(
        self,
        *,
        bot: str,
        topic: str,
        question: str,
        now: datetime.datetime | None = None,
        sent: bool = True,
        ask_after: str = "",
        bound_date: str = "",
        bound_entry_id: str = "",
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        moment = _flat(now or self.world.now_local())
        norm_topic = normalize_decision_topic(topic)
        q = clean_text(question, 220)
        init_status = "pending" if sent else "idea"
        with self.world._lock:
            b = self._bucket()
            # 同主题、同问题已有挂起/待发项则复用
            for d in b["decisions"]:
                if d.get("status") in ("pending", "idea") and d.get("topic") == norm_topic and d.get("question") == q:
                    return dict(d)
            b["seq"] = int(b.get("seq") or 0) + 1
            rec: dict[str, Any] = {
                "id": f"d{b['seq']}",
                "bot": str(bot or ""),
                "topic": norm_topic,
                "question": q,
                "status": init_status,
                "choice": "",
                "quote": "",
                "created": fmt_time(moment),
                "asked_at": fmt_time(moment) if sent else "",
                "ask_after": str(ask_after or ""),
                "closed_at": "",
                "close_reason": "",
                "bound_date": str(bound_date or ""),
                "bound_entry_id": str(bound_entry_id or ""),
                "with_master": False,
                "plan_date": "",
                "plan_window": "",
                "now": False,
            }
            if isinstance(extra, dict):
                for k, v in extra.items():
                    if k not in rec:
                        rec[k] = v
            b["decisions"].append(rec)
            if len(b["decisions"]) > MAX_DECISIONS:
                # 只裁最早已关闭的
                closed = [i for i, x in enumerate(b["decisions"]) if x.get("status") not in ("pending", "idea")]
                for idx in reversed(closed[: len(b["decisions"]) - MAX_DECISIONS]):
                    b["decisions"].pop(idx)
            self._save()
            return dict(rec)

    def bind_decision_entry(self, dec_id: str, bound_date: str, bound_entry_id: str) -> None:
        with self.world._lock:
            for d in self._bucket()["decisions"]:
                if d.get("id") == dec_id:
                    d["bound_date"] = str(bound_date or "")
                    d["bound_entry_id"] = str(bound_entry_id or "")
                    self._save()
                    return

    def rebind_decision_entry(self, old_date: str, old_entry_id: str, new_date: str, new_entry_id: str) -> None:
        with self.world._lock:
            changed = False
            for d in self._bucket()["decisions"]:
                if d.get("bound_date") == old_date and d.get("bound_entry_id") == old_entry_id:
                    d["bound_date"] = str(new_date or "")
                    d["bound_entry_id"] = str(new_entry_id or "")
                    changed = True
            if changed:
                self._save()

    def mark_decision_asked(self, dec_id: str, now: datetime.datetime) -> None:
        moment = _flat(now)
        with self.world._lock:
            for d in self._bucket()["decisions"]:
                if d.get("id") == dec_id:
                    if d.get("status") == "idea":
                        d["status"] = "pending"
                    d["asked_at"] = fmt_time(moment)
                    self._save()
                    return

    def set_ask_after(self, dec_id: str, ask_after: str) -> bool:
        """把还没问出去（idea）的请示推到 ask_after 以后再交给定时巡检。"""
        with self.world._lock:
            for d in self._bucket()["decisions"]:
                if d.get("id") == dec_id and d.get("status") == "idea":
                    d["ask_after"] = str(ask_after or "")
                    self._save()
                    return True
        return False

    def cancel_decision(self, dec_id: str, reason: str = "") -> None:
        moment = _flat(self.world.now_local())
        with self.world._lock:
            for d in self._bucket()["decisions"]:
                if d.get("id") == dec_id and d.get("status") in ("pending", "idea"):
                    d["status"] = "cancelled"
                    d["closed_at"] = fmt_time(moment)
                    d["close_reason"] = clean_text(reason, 80)
                    self._cancelled_queue.append(dict(d))
                    self._save()
                    return

    def pending_decisions(
        self,
        now: datetime.datetime | None = None,
        *,
        bot: str = "",
        topic: str = "",
        include_idea: bool = True,
    ) -> list[dict[str, Any]]:
        self._expire_decisions(now)
        allowed = ("pending", "idea") if include_idea else ("pending",)
        with self.world._lock:
            out = []
            for d in self._bucket()["decisions"]:
                if d.get("status") not in allowed:
                    continue
                if bot and d.get("bot") != bot:
                    continue
                if topic and d.get("topic") != normalize_decision_topic(topic):
                    continue
                out.append(dict(d))
            return out

    def _recent_by_status(self, status: str, now: datetime.datetime | None, *, hours: float, bot: str = "") -> list[dict[str, Any]]:
        moment = _flat(now or self.world.now_local())
        cutoff = moment - datetime.timedelta(hours=float(hours))
        with self.world._lock:
            out = []
            for d in self._bucket()["decisions"]:
                if d.get("status") != status:
                    continue
                if bot and d.get("bot") != bot:
                    continue
                t = parse_time(d.get("closed_at") or d.get("created"))
                if t is not None and t >= cutoff:
                    out.append(dict(d))
            return out

    def recent_lapsed_decisions(self, now: datetime.datetime | None = None, *, hours: float = 24.0, bot: str = "") -> list[dict[str, Any]]:
        self._expire_decisions(now)
        return self._recent_by_status("lapsed", now, hours=hours, bot=bot)

    def recent_resolved_decisions(self, now: datetime.datetime | None = None, *, hours: float = 36.0, bot: str = "") -> list[dict[str, Any]]:
        return self._recent_by_status("resolved", now, hours=hours, bot=bot)

    def recent_cancelled_decisions(self, now: datetime.datetime | None = None, *, hours: float = 24.0, bot: str = "") -> list[dict[str, Any]]:
        return self._recent_by_status("cancelled", now, hours=hours, bot=bot)

    def pop_cancelled_decisions(self) -> list[dict[str, Any]]:
        with self.world._lock:
            items = list(self._cancelled_queue)
            self._cancelled_queue.clear()
            return items

    def today_ask_count(self, now: datetime.datetime, topic: str = "") -> int:
        day = _flat(now).date().isoformat()
        norm_t = normalize_decision_topic(topic) if topic else ""
        with self.world._lock:
            cnt = 0
            for d in self._bucket()["decisions"]:
                if d.get("status") == "idea":
                    continue
                ref = str(d.get("asked_at") or d.get("created") or "")
                if ref[:10] != day:
                    continue
                if norm_t and d.get("topic") != norm_t:
                    continue
                cnt += 1
            return cnt

    def update_decision(self, dec_id: str, *, status=None, choice=None, question=None, now=None) -> bool:
        moment = _flat(now or self.world.now_local())
        with self.world._lock:
            for d in self._bucket()["decisions"]:
                if d.get("id") != dec_id:
                    continue
                if status in ("pending", "resolved", "deferred", "cancelled", "lapsed"):
                    d["status"] = status
                    if status != "pending":
                        d["closed_at"] = fmt_time(moment)
                if choice is not None:
                    d["choice"] = clean_text(choice, 200)
                if question is not None:
                    d["question"] = clean_text(question, 220)
                self._save()
                return True
        return False

    def delete_decision(self, dec_id: str) -> bool:
        with self.world._lock:
            decs = self._bucket()["decisions"]
            kept = [d for d in decs if d.get("id") != dec_id]
            if len(kept) == len(decs):
                return False
            self._bucket()["decisions"] = kept
            self._save()
            return True

    # ---------- 记录员回写拍板 ----------

    def apply_record(self, umo: str, raw: dict[str, Any] | None, items=None, now: datetime.datetime | None = None) -> list[dict[str, Any]]:
        """把记录员解析出的 companionship.owner / decisions 落盘，返回新 resolved 的拍板列表（供转打算）。"""
        if not isinstance(raw, dict):
            return []
        moment = _flat(now or self.world.now_local())
        bot = bot_of_umo(umo)
        owner_raw = raw.get("owner")
        if isinstance(owner_raw, dict) and owner_raw.get("place"):
            self.set_owner_place(owner_raw.get("place"), moment, quote=str(owner_raw.get("quote") or ""))
        resolved_out: list[dict[str, Any]] = []
        decs_raw = raw.get("decisions")
        if not isinstance(decs_raw, list):
            return resolved_out
        with self.world._lock:
            decs = self._bucket()["decisions"]
            changed = False
            for item in decs_raw:
                if not isinstance(item, dict):
                    continue
                did = str(item.get("id") or "").strip()
                status = str(item.get("status") or "").strip().lower()
                if not did or status not in ("resolved", "deferred", "cancelled"):
                    continue
                target = next((d for d in decs if d.get("id") == did), None)
                if target is None or target.get("status") not in ("pending", "deferred"):
                    continue
                target["status"] = status
                target["choice"] = clean_text(item.get("choice") or target.get("choice") or "", 200)
                target["quote"] = clean_text(item.get("quote") or "", 160)
                target["with_master"] = bool(item.get("with_master"))
                target["plan_date"] = str(item.get("date") or "").strip()
                target["plan_window"] = str(item.get("window") or "").strip()
                target["now"] = bool(item.get("now"))
                if bot and not target.get("bot"):
                    target["bot"] = bot
                if status in ("resolved", "cancelled"):
                    target["closed_at"] = fmt_time(moment)
                if status == "cancelled":
                    self._cancelled_queue.append(dict(target))
                if status == "resolved":
                    resolved_out.append(dict(target))
                changed = True
            if changed:
                self._save()
        return resolved_out

    def bind_plan(self, plan: dict[str, Any], record: dict[str, Any]) -> None:
        if isinstance(plan, dict) and isinstance(record, dict) and record.get("id"):
            plan["decision_id"] = str(record["id"])

    # ---------- 渲染（给补写 / 记录员 / 聊天 / WebUI） ----------

    def render(self, bot: str, now: datetime.datetime | None = None, *, recorder: bool = False, include_owner_state: bool = True, **_) -> str:
        moment = _flat(now or self.world.now_local())
        lines: list[str] = []
        if include_owner_state:
            os_txt = self.owner_state_text(bot, moment)
            if os_txt:
                lines.append(f"- 主人此刻：{os_txt}")
        pending = self.pending_decisions(moment, include_idea=False)
        if pending:
            lines.append("- 待主人拍板事项（没收到回话前保持挂起，别擅自替主人定）：")
            for d in pending:
                lbl = DECISION_TOPIC_LABELS.get(d.get("topic", "other"), "其他")
                who = self._label(d.get("bot", ""))
                lines.append(f"  - [{d['id']}]（{lbl}/{who}问）：{d['question']}")
        if not recorder:
            resolved = self.recent_resolved_decisions(moment, hours=24.0)
            if resolved:
                lines.append("- 主人近期刚拍板定下的事：")
                for d in resolved[-6:]:
                    lines.append(f"  - [{d['id']}] {d['question']} → 主人定下：{d.get('choice') or d.get('quote')}")
        return "\n".join(lines)

    def panel_view(self, now: datetime.datetime | None = None, *, bots=()) -> dict[str, Any]:
        moment = _flat(now or self.world.now_local())
        self._expire_decisions(moment)
        with self.world._lock:
            b = self._bucket()
            decs = [dict(d) for d in b["decisions"]]
            notices = [dict(n) for n in b["notices"]]
        return {
            "owner": self.owner_state(moment),
            "pending_decisions": [d for d in decs if d.get("status") in ("pending", "idea")],
            "recent_decisions": decs[-20:],
            "notices": notices[-20:],
            "today_asks": self.today_ask_count(moment),
            "daily_limit": GLOBAL_DAILY_ASK_LIMIT,
        }


# 保留对外类别名以防旧代码引用
Companionship = DecisionStore
