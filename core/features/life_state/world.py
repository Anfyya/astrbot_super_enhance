"""世界线存储（V3 重写）：三个人共用的权威时间轴、约束、打算、作息与事务原语。

设计原则：
- 写入方优先级：manual > chat > step；
- 睡觉不打断（除 manual）；
- 声明式字段表驱动（零重复字段手写同步）；
- 提供统一的 iter_entries / prune_planned / is_master_sleeping / set_master_sleep 原语；
- 热路径零历史旧格式文本猜词兼容（老数据由 migrate_v3.py 一次性迁移）。
"""

from __future__ import annotations

import copy
import datetime
import functools
import hashlib
import random
import re
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable

from astrbot.api import logger

from ...common import jsonio, timeutil

FOLDER = "world"
STATE_NAME = "world_state.json"
ROUTINE_NAME = "routine.json"
_DATE_TEXT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

SOURCE_RANK = {"step": 1, "chat": 2, "manual": 3}
DEFAULT_KEEP_DAYS = 30
HOLE_MINUTES = 2

MAX_PLACE = 60
MAX_DOING = 240
MAX_PUBLIC = 90
MAX_TEXT = 200
MAX_INTENTION_TEXT = 400
MAX_DAY_ENTRIES = 400
MAX_STOP_WHY = 80
MAX_STEP = 80
MAX_RESULT = 80
MAX_MOOD = 60
MAX_MSG_PURPOSE = 140
MAX_FIRED_MSGS = 200
TIME_FMT = timeutil.TIME_FMT

DEFAULT_ROUTINE = {
    "wake": "07:30",
    "sleep": "23:00",
    "jitter_minutes": 25,
    "meals": {"breakfast": "08:00", "lunch": "12:15", "dinner": "18:30"},
}


# ---------- 基础文本与时间工具 ----------

def clean_text(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


@functools.lru_cache(maxsize=8192)
def _parse_time_text(text: str) -> datetime.datetime | None:
    return timeutil.parse_time(text)


def parse_time(value: Any) -> datetime.datetime | None:
    if isinstance(value, str):
        return _parse_time_text(value)
    return timeutil.parse_time(value)


def fmt_time(moment: datetime.datetime) -> str:
    return timeutil.fmt_time(moment)


def clock_text(moment: datetime.datetime) -> str:
    return timeutil.hm(moment)


def is_event(entry: dict | None) -> bool:
    return str((entry or {}).get("kind") or "") == "event"


def is_sleep(entry: dict | None) -> bool:
    """结构化睡觉标记（V3 热路径纯读布尔 sleep 字段）。"""
    return bool((entry or {}).get("sleep") is True)


def real_stop(entry: dict | None) -> bool:
    """真正做到一半被打断停下（有 stopped 且不是自然收尾）。"""
    return bool((entry or {}).get("stopped"))


def stove_active_in_entry(entry: dict | None, *, include_stopped: bool = False) -> str:
    if not isinstance(entry, dict):
        return ""
    if not include_stopped and real_stop(entry):
        return ""
    s = str(entry.get("stove") or "").strip().lower()
    return s if s in ("wood", "charcoal") else ""


def clean_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def clean_importance(value: Any) -> int:
    try:
        return max(0, min(3, int(value)))
    except (TypeError, ValueError):
        return 0


def clean_steps(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for item in raw:
        if isinstance(item, dict):
            t = clean_text(item.get("text") or item.get("doing"), MAX_STEP)
        else:
            t = clean_text(item, MAX_STEP)
        if t:
            out.append(t)
    return out


def parse_steps(raw: Any) -> tuple[list[str], list[int]]:
    if not isinstance(raw, list):
        return [], []
    texts: list[str] = []
    mins: list[int] = []
    for item in raw:
        if isinstance(item, dict):
            t = clean_text(item.get("text") or item.get("doing"), MAX_STEP)
            try:
                m = int(item.get("minutes") or 0)
            except (TypeError, ValueError):
                m = 0
            if t:
                texts.append(t)
                mins.append(max(1, m) if m > 0 else 0)
        else:
            t = clean_text(item, MAX_STEP)
            if t:
                texts.append(t)
    if texts and len(mins) == len(texts) and all(m > 0 for m in mins):
        return texts, mins
    return texts, []


def step_minutes(entry: dict | None) -> list[int]:
    if not isinstance(entry, dict):
        return []
    steps = clean_steps(entry.get("steps"))
    raw = entry.get("step_minutes")
    if not steps or not isinstance(raw, list) or len(raw) != len(steps):
        return []
    out: list[int] = []
    for x in raw:
        try:
            v = int(x)
        except (TypeError, ValueError):
            return []
        if v <= 0:
            return []
        out.append(v)
    return out


def step_finished_at(entry: dict | None, number: int = 0) -> datetime.datetime | None:
    if not isinstance(entry, dict):
        return None
    start, end = parse_time(entry.get("start")), parse_time(entry.get("end"))
    if start is None:
        return None
    if is_event(entry):
        return start
    if not number:
        return end if not real_stop(entry) else None
    texts, minutes = parse_steps(entry.get("steps"))
    minutes = minutes or step_minutes(entry)
    if entry.get("stopped"):
        completed = entry.get("stop_at_step")
        if isinstance(completed, int) and number > completed:
            return None
        pt, pm = parse_steps(entry.get("steps_planned"))
        if pt and pm:
            texts, minutes = pt, pm
    elif minutes and end is not None:
        total = (end - start).total_seconds() / 60
        if sum(minutes[:-1]) < total:
            minutes = minutes[:-1] + [total - sum(minutes[:-1])]
    if not 1 <= number <= len(texts):
        return None
    if minutes:
        finish = start + datetime.timedelta(minutes=sum(minutes[:number]))
        if entry.get("stopped") and end is not None and finish > end:
            completed = entry.get("stop_at_step")
            if isinstance(completed, int) and number <= completed:
                return end
            if completed is None:
                prev_end = start + datetime.timedelta(minutes=sum(minutes[:number - 1]))
                if prev_end < end and ((end - prev_end).total_seconds() / 60.0) / max(float(minutes[number - 1]), 1.0) >= 0.75:
                    return end
    elif end is not None and not entry.get("stopped"):
        finish = start + (end - start) * number / len(texts)
    else:
        return None
    return finish if end is None or finish <= end else None


def fit_steps(item: dict) -> bool:
    """按条目起止时间调整分步分钟数（保留 steps_planned 供拉长复原）。"""
    start = parse_time(item.get("start"))
    end = parse_time(item.get("end")) if item.get("end") else None
    if start is None or end is None or end <= start:
        return False
    planned = item.get("steps_planned")
    if isinstance(planned, list) and planned:
        texts, mins = parse_steps(planned)
    else:
        texts, mins = clean_steps(item.get("steps")), step_minutes(item)
    if not texts or not mins:
        return False
    total = max(1, int(round((end - start).total_seconds() / 60)))
    if total >= sum(mins):
        new_texts, new_mins = list(texts), mins[:-1] + [mins[-1] + total - sum(mins)]
    else:
        new_texts, new_mins, left = [], [], total
        for text, value in zip(texts, mins):
            if left <= 0:
                break
            new_texts.append(text)
            new_mins.append(min(value, left))
            left -= value
    if new_texts == clean_steps(item.get("steps")) and new_mins == step_minutes(item):
        return False
    if not (isinstance(planned, list) and planned):
        item["steps_planned"] = [{"text": t, "minutes": m} for t, m in zip(texts, mins)]
    item["steps"], item["step_minutes"] = new_texts, new_mins
    return True


def progress_of(entry: dict | None, now: datetime.datetime) -> int | None:
    start = parse_time((entry or {}).get("start"))
    end = parse_time((entry or {}).get("end")) if (entry or {}).get("end") else None
    if start is None or end is None or end <= start:
        return None
    moment = now.replace(tzinfo=None)
    done = (moment - start).total_seconds() / (end - start).total_seconds()
    return max(0, min(100, int(round(done * 100))))


def step_index(entry: dict | None, pct: int | None) -> int:
    steps = clean_steps((entry or {}).get("steps"))
    if not steps or pct is None:
        return -1
    mins = step_minutes(entry)
    if mins:
        total = sum(mins)
        cur = total * max(0, min(100, pct)) / 100.0
        acc = 0.0
        for idx, m in enumerate(mins):
            acc += m
            if cur <= acc or idx == len(mins) - 1:
                return idx
    return min(len(steps) - 1, max(0, int(len(steps) * max(0, min(99, pct)) / 100)))


def clean_origin(value: Any) -> dict[str, str] | None:
    if not isinstance(value, dict):
        return None
    out = {"kind": str(value.get("kind") or "")[:20], "text": clean_text(value.get("text"), 120)}
    frame_id = str(value.get("frame") or "").strip()[:40]
    item_id = str(value.get("item") or "").strip()[:60]
    if frame_id:
        out["frame"] = frame_id
    if item_id:
        out["item"] = item_id
    return out


def public_of(entry: dict | None) -> str:
    return clean_text((entry or {}).get("public"), MAX_PUBLIC)


def detail_of(entry: dict | None) -> str:
    return clean_text((entry or {}).get("doing"), MAX_DOING)


def stop_note(entry: dict | None) -> str:
    if not real_stop(entry):
        return ""
    why = clean_text((entry or {}).get("stop_why"), MAX_STOP_WHY)
    res = clean_text((entry or {}).get("stop_result"), MAX_RESULT)
    parts = [x for x in (why, res) if x]
    return f"（做到一半停下：{'；'.join(parts)}）" if parts else "（做到一半停下）"


def doing_text(entry: dict | None) -> str:
    base = detail_of(entry)
    note = stop_note(entry)
    return f"{base}{note}" if note else base


def result_text(entry: dict | None) -> str:
    if real_stop(entry):
        return ""
    val = clean_text((entry or {}).get("result"), MAX_RESULT)
    return f"（结果：{val}）" if val else ""


def mood_text(entry: dict | None) -> str:
    val = clean_text((entry or {}).get("mood"), MAX_MOOD)
    return f"（心情：{val}）" if val else ""


def plan_text(entry: dict | None) -> str:
    return clean_text((entry or {}).get("text"), MAX_INTENTION_TEXT)


def why_text(entry: dict | None) -> str:
    return clean_text((entry or {}).get("why"), MAX_TEXT)


def steps_text(entry: dict | None, pct: int | None = None) -> str:
    steps = clean_steps((entry or {}).get("steps"))
    if not steps:
        return ""
    idx = step_index(entry, pct) if pct is not None else -1
    if idx < 0:
        return " → ".join(steps)
    parts = [f"【{s}】" if i == idx else s for i, s in enumerate(steps)]
    return " → ".join(parts)


def staged_of(entry: dict | None, now: datetime.datetime) -> str:
    pct = progress_of(entry, now)
    st = steps_text(entry, pct)
    return f"{doing_text(entry)}（进度：{st}）" if st else doing_text(entry)


def event_text_at(entry: dict | None, now: datetime.datetime) -> str:
    return f"{str((entry or {}).get('start') or '')[11:16]} {doing_text(entry)}".strip()


def wind_up(entry: dict, moment: datetime.datetime, *, why: str = "", by: str = "", result: str = "") -> dict:
    """把进行中的条目在 moment 处收尾截断（若停在中间且未到原定 end 则标 stopped）。"""
    flat = moment.replace(tzinfo=None)
    orig_end = parse_time(entry.get("end")) if entry.get("end") else None
    entry["end"] = fmt_time(flat)
    if orig_end is None or flat < orig_end - datetime.timedelta(minutes=2):
        entry["stopped"] = True
        if why:
            entry["stop_why"] = clean_text(why, MAX_STOP_WHY)
        if by:
            entry["stop_by"] = str(by)
        if result:
            entry["stop_result"] = clean_text(result, MAX_RESULT)
        steps = clean_steps(entry.get("steps"))
        if steps:
            pct = progress_of(entry, flat)
            idx = step_index(entry, pct) if pct is not None else -1
            if idx >= 0:
                entry["stop_at_step"] = idx
    fit_steps(entry)
    return entry


def visible_to(entry: dict, viewer: str) -> str:
    who = str(entry.get("who") or "")
    if viewer and viewer == who:
        return "detail"
    if viewer and viewer in [str(x) for x in (entry.get("seen_by") or [])]:
        return "detail"
    if public_of(entry):
        return "public"
    return "none"


def _rule_key(text: Any) -> str:
    return re.sub(r"[\s，。,.!！?？、；;：:「」『』\"'（）()]+", "", str(text or ""))


def same_thing(a: Any, b: Any) -> bool:
    ka, kb = _rule_key(a), _rule_key(b)
    if not ka or not kb:
        return False
    return ka == kb or (min(len(ka), len(kb)) >= 4 and (ka in kb or kb in ka))


def _norm_str_list(val: Any) -> list[str]:
    if not isinstance(val, list):
        return []
    out: list[str] = []
    for x in val:
        s = str(x or "").strip()
        if s and s not in out:
            out.append(s)
    return out


# 声明式条目字段清洗表（单一真源，_entry_record 与 update_entry 共用）
def _normalize_entry_fields(raw: dict[str, Any], *, now_str: str = "", existing: dict[str, Any] | None = None) -> dict[str, Any]:
    base = dict(existing) if existing else {}
    def pick(k, default=None):
        return raw[k] if k in raw else base.get(k, default)

    kind = "event" if str(pick("kind", "activity") or "") == "event" else "activity"
    who = str(pick("who", "") or "").strip()
    with_list = [x for x in _norm_str_list(pick("with", [])) if x != who]
    seen_raw = _norm_str_list(pick("seen_by", []))
    seen_by = list(dict.fromkeys(([who] if who else []) + with_list + seen_raw))

    steps_raw = pick("steps", [])
    steps_txt, parsed_mins = parse_steps(steps_raw)
    explicit_mins = pick("step_minutes", [])
    if isinstance(explicit_mins, list) and len(explicit_mins) == len(steps_txt) and all(isinstance(x, (int, float)) and x > 0 for x in explicit_mins):
        mins = [int(x) for x in explicit_mins]
    else:
        mins = parsed_mins

    stove_val = str(pick("stove", "") or "").strip().lower()
    if stove_val not in ("wood", "charcoal"):
        stove_val = ""
    cook_val = str(pick("cook", "") or "").strip().lower()
    if cook_val not in ("fry", "boil", "steam", "roast", "raw", "bake", "stew"):
        cook_val = ""

    # V3 唯一实体动作数组：只认 things（历史 items 已由 migrate_v3.py 一次性迁完）
    things_ops = list(pick("things", []) or [])

    rec: dict[str, Any] = {
        "id": str(pick("id", "") or ""),
        "who": who,
        "kind": kind,
        "start": str(pick("start", "") or "").strip(),
        "end": "" if kind == "event" else str(pick("end", "") or "").strip(),
        "place": clean_text(pick("place", ""), MAX_PLACE),
        "doing": clean_text(pick("doing", ""), MAX_DOING),
        "public": clean_text(pick("public", ""), MAX_PUBLIC),
        "with": with_list,
        "training": str(pick("training", "") or "").strip()[:40],
        "seen_by": seen_by,
        "source": str(pick("source", "step") or "step"),
        "src_umo": str(pick("src_umo", "") or ""),
        "src_quote": clean_text(pick("src_quote", ""), 160),
        "steps": steps_txt,
        "step_minutes": mins,
        "steps_planned": pick("steps_planned", None),
        "idle": clean_flag(pick("idle", False)),
        "importance": clean_importance(pick("importance", 0)),
        "send_msg": clean_flag(pick("send_msg", False)),
        "msg_at": str(pick("msg_at", "") or "").strip(),
        "msg_purpose": clean_text(pick("msg_purpose", ""), MAX_MSG_PURPOSE),
        "msg_kind": str(pick("msg_kind", "") or "").strip()[:24],
        "at_home": pick("at_home", None) if isinstance(pick("at_home", None), bool) else None,
        "meal": clean_flag(pick("meal", False)),
        "result": clean_text(pick("result", ""), MAX_RESULT),
        "mood": clean_text(pick("mood", ""), MAX_MOOD),
        "outfit": clean_text(pick("outfit", ""), 120),
        "outfit_tag": str(pick("outfit_tag", "") or "").strip()[:24],
        "asked": clean_flag(pick("asked", False)),
        "intent": str(pick("intent", "") or "").strip()[:40],
        "stopped": clean_flag(pick("stopped", False)),
        "stop_why": clean_text(pick("stop_why", ""), MAX_STOP_WHY),
        "stop_by": str(pick("stop_by", "") or "").strip()[:24],
        "stop_result": clean_text(pick("stop_result", ""), MAX_RESULT),
        "sleep": True if pick("sleep", None) is True else (False if pick("sleep", None) is False else None),
        "origin": clean_origin(pick("origin", None)),
        "things": things_ops,
        "stove": stove_val,
        "cook": cook_val,
        "lamp": clean_flag(pick("lamp", False)),
        "kerosene": clean_flag(pick("kerosene", False)),
        "water": clean_flag(pick("water", False)),
        "created": str(pick("created", now_str) or now_str),
    }
    # 保留可选扩展字段（如 pos / stop_at_step / money_ops）
    for extra_k in ("pos", "stop_at_step", "money_ops", "fuel_kg", "fuel_source", "fuel_size"):
        if extra_k in raw and raw[extra_k] is not None:
            rec[extra_k] = raw[extra_k]
        elif existing and extra_k in existing and existing[extra_k] is not None:
            rec[extra_k] = existing[extra_k]
    # 补写写在段上的收支（money.py 只认 entry["money"] 记账）：显式给了就用给的（[] 即清空），没给沿用原段；
    # 2026-12-11 补：V3 字段表漏了它，12-10 起补写的收支落库时被整条丢掉、改段时也会被抹掉
    if "money" in raw or (existing and "money" in existing):
        money_raw = raw.get("money") if "money" in raw else existing.get("money")
        if isinstance(money_raw, list):
            rec["money"] = [dict(x) for x in money_raw if isinstance(x, dict)]
    return rec


class WorldStore:
    """世界线权威存储（线程安全 + 事务缓冲 + 单一主人作息/撤排原语）。"""

    def __init__(self, data_dir: Path) -> None:
        self.root = Path(data_dir)
        self.dir = self.root / FOLDER
        self.tz = None
        self._lock = threading.RLock()
        self._state: dict[str, Any] | None = None
        self._routine: dict[str, Any] | None = None
        self._days: dict[str, dict[str, Any]] = {}
        self._defer_depth = 0
        self._dirty_days: set[str] = set()
        self._state_dirty = False
        self._revision = 1
        self._fact_errors: dict[str, Any] = {}
        self._drop_buffer_stack: list[list[dict[str, set[str]]]] = []
        self.on_drop: Callable[[str, set[str]], None] | None = None

    # ---------- 事务与回调缓冲 ----------

    def push_drop_buffer(self) -> None:
        with self._lock:
            self._drop_buffer_stack.append([])

    def pop_drop_buffer(self, *, commit: bool) -> None:
        to_dispatch: list[dict[str, set[str]]] = []
        with self._lock:
            if not self._drop_buffer_stack:
                return
            buf = self._drop_buffer_stack.pop()
            if commit and buf:
                if self._drop_buffer_stack:
                    self._drop_buffer_stack[-1].extend(buf)
                else:
                    to_dispatch = buf
        if to_dispatch:
            merged: dict[str, set[str]] = {}
            for item in to_dispatch:
                for who, keys in item.items():
                    merged.setdefault(who, set()).update(keys)
            self._dispatch_drop(merged)

    def _fire_drop(self, who: str, entry_ids: set[str]) -> None:
        clean_keys = {str(k) for k in entry_ids if k}
        if not who or not clean_keys:
            return
        with self._lock:
            if self._drop_buffer_stack:
                self._drop_buffer_stack[-1].append({str(who): clean_keys})
                return
        self._dispatch_drop({str(who): clean_keys})

    def _dispatch_drop(self, clean_map: dict[str, set[str]]) -> None:
        cb = getattr(self, "on_drop", None)
        if not callable(cb):
            return
        for who, keys in clean_map.items():
            if who and keys:
                try:
                    cb(str(who), set(keys))
                except Exception as e:
                    logger.warning("[super_enhance/world] on_drop(%s) 异常：%s", who, e)

    @contextmanager
    def day_transaction(self):
        with self._lock:
            self._defer_depth += 1
            self.push_drop_buffer()
            ok = False
            try:
                yield
                ok = True
            finally:
                self._defer_depth -= 1
                if ok and self._defer_depth == 0:
                    self._flush_dirty()
                self.pop_drop_buffer(commit=ok)

    def _flush_dirty(self) -> None:
        for day in list(self._dirty_days):
            doc = self._days.get(day)
            if doc is not None:
                self.dir.mkdir(parents=True, exist_ok=True)
                jsonio.save(self.dir / f"{day}.json", doc, indent=2)
        self._dirty_days.clear()
        if self._state_dirty and self._state is not None:
            jsonio.save(self.root / STATE_NAME, self._state, indent=2)
            self._state_dirty = False

    def _bump(self) -> None:
        self._revision += 1

    def revision(self) -> int:
        with self._lock:
            return self._revision

    def now_local(self) -> datetime.datetime:
        return datetime.datetime.now(self.tz) if self.tz is not None else datetime.datetime.now()

    # ---------- 底层文件读写 ----------

    def _load_state(self) -> dict[str, Any]:
        with self._lock:
            if self._state is None:
                raw = jsonio.load(self.root / STATE_NAME, {})
                st = dict(raw) if isinstance(raw, dict) else {}
                st.setdefault("version", 3)
                st.setdefault("constraints", [])
                st.setdefault("intentions", [])
                st.setdefault("cursors", {})
                st.setdefault("fired_msgs", {})
                st.setdefault("errors", {})
                st.setdefault("done_marks", {})
                st.setdefault("homes", [])
                st.setdefault("manual_stoves", [])
                st.setdefault("next_c", 1)
                st.setdefault("intention_seq", 1)
                st.setdefault("manual_stove_seq", 1)
                self._state = st
            return self._state

    def _save_state(self) -> None:
        with self._lock:
            self._bump()
            if self._defer_depth > 0:
                self._state_dirty = True
            elif self._state is not None:
                jsonio.save(self.root / STATE_NAME, self._state, indent=2)

    def _load_day(self, date_text: str) -> dict[str, Any]:
        day = str(date_text or "").strip()
        if not _DATE_TEXT_RE.match(day):
            return {"version": 3, "date": day, "next_id": 1, "entries": []}
        with self._lock:
            if day not in self._days:
                path = self.dir / f"{day}.json"
                raw = jsonio.load(path, None) if path.exists() else None
                if isinstance(raw, dict) and isinstance(raw.get("entries"), list):
                    self._days[day] = raw
                else:
                    self._days[day] = {"version": 3, "date": day, "next_id": 1, "entries": []}
            return self._days[day]

    def _save_day(self, date_text: str) -> None:
        day = str(date_text or "").strip()
        with self._lock:
            self._bump()
            doc = self._days.get(day)
            if doc is None:
                return
            if len(doc["entries"]) > MAX_DAY_ENTRIES:
                logger.warning("[super_enhance/world] %s 条目数超过 %d，裁剪最早条目", day, MAX_DAY_ENTRIES)
                doc["entries"] = doc["entries"][-MAX_DAY_ENTRIES:]
            if self._defer_depth > 0:
                self._dirty_days.add(day)
            else:
                self.dir.mkdir(parents=True, exist_ok=True)
                jsonio.save(self.dir / f"{day}.json", doc, indent=2)

    # ---------- 住处变迁 ----------

    def homes(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(x) for x in (self._load_state().get("homes") or []) if isinstance(x, dict)]

    def home_at(self, when: Any) -> str:
        t = parse_time(when) if not isinstance(when, datetime.datetime) else when
        flat = t.replace(tzinfo=None) if t is not None else self.now_local().replace(tzinfo=None)
        chosen = ""
        for h in sorted(self.homes(), key=lambda x: str(x.get("since") or "")):
            st = parse_time(h.get("since"))
            if st is None or st <= flat:
                chosen = str(h.get("home") or "")
        return chosen

    def moves_after(self, when: Any) -> list[dict[str, Any]]:
        t = parse_time(when) if not isinstance(when, datetime.datetime) else when
        flat = t.replace(tzinfo=None) if t is not None else None
        out = []
        for h in self.homes():
            st = parse_time(h.get("since"))
            if flat is None or (st is not None and st > flat):
                out.append(h)
        return out

    def note_home(self, home: str, since: datetime.datetime | str | None = None, note: str = "") -> None:
        name = str(home or "").strip()
        if not name:
            return
        with self._lock:
            st = self._load_state()
            hs = st.setdefault("homes", [])
            if hs and str(hs[-1].get("home") or "") == name:
                return
            at = since if isinstance(since, str) else fmt_time((since or self.now_local()).replace(tzinfo=None))
            hs.append({"home": name, "since": at, "note": clean_text(note, 120)})
            self._save_state()

    def arrived_day_tag(self, home: str, day: datetime.date) -> str:
        for h in reversed(self.homes()):
            if str(h.get("home") or "") == home:
                st = parse_time(h.get("since"))
                if st is not None:
                    diff = (day - st.date()).days + 1
                    if diff >= 1:
                        return f"来{home}第 {diff} 天"
        return ""

    def arrived_static_text(self, home: str, now: datetime.datetime | None = None) -> str:
        for h in reversed(self.homes()):
            if str(h.get("home") or "") == home:
                since = str(h.get("since") or "")[:10]
                return f"自 {since} 起住在{home}" if since else f"住在{home}"
        return f"住在{home}" if home else ""

    def arrived_text(self, home: str, now: datetime.datetime | None = None) -> str:
        flat = (now or self.now_local()).replace(tzinfo=None)
        tag = self.arrived_day_tag(home, flat.date())
        return tag or self.arrived_static_text(home, flat)

    # ---------- 手动炉火记录 ----------

    def manual_stoves(self, start_day: datetime.date | None = None, end_day: datetime.date | None = None) -> list[dict[str, Any]]:
        with self._lock:
            items = [dict(x) for x in (self._load_state().get("manual_stoves") or []) if isinstance(x, dict)]
        if start_day is None and end_day is None:
            return items
        out = []
        for x in items:
            st = parse_time(x.get("start"))
            en = parse_time(x.get("end")) or st
            if st is None:
                continue
            if start_day and en.date() < start_day:
                continue
            if end_day and st.date() > end_day:
                continue
            out.append(x)
        return out

    def add_manual_stove(
        self,
        stove: str,
        start: datetime.datetime,
        end: datetime.datetime,
        *,
        fuel_kg: float = 0.0,
        note: str = "",
        by: str = "web",
        paid_start: datetime.datetime | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            st = self._load_state()
            seq = int(st.get("manual_stove_seq") or 1)
            st["manual_stove_seq"] = seq + 1
            rec = {
                "id": f"ms{seq}",
                "stove": str(stove or "wood").strip().lower(),
                "start": fmt_time(start.replace(tzinfo=None)),
                "end": fmt_time(end.replace(tzinfo=None)),
                "fuel_kg": round(float(fuel_kg or 0.0), 3),
                "note": clean_text(note, 100),
                "by": str(by or "web"),
            }
            if paid_start is not None:
                rec["paid_start"] = fmt_time(paid_start.replace(tzinfo=None))
            st.setdefault("manual_stoves", []).append(rec)
            if len(st["manual_stoves"]) > 120:
                st["manual_stoves"] = st["manual_stoves"][-120:]
            self._save_state()
            return dict(rec)

    def extend_manual_stove(
        self,
        rec_id: str,
        new_end: datetime.datetime,
        *,
        add_fuel_kg: float = 0.0,
        note: str = "",
    ) -> dict[str, Any] | None:
        with self._lock:
            for rec in self._load_state().get("manual_stoves") or []:
                if rec.get("id") == rec_id:
                    rec["end"] = fmt_time(new_end.replace(tzinfo=None))
                    if add_fuel_kg > 0:
                        rec["fuel_kg"] = round(float(rec.get("fuel_kg") or 0.0) + float(add_fuel_kg), 3)
                    if note:
                        rec["note"] = clean_text(note, 100)
                    self._save_state()
                    return dict(rec)
        return None

    def stop_manual_stove(self, rec_id: str, at: datetime.datetime) -> dict[str, Any] | None:
        with self._lock:
            for rec in self._load_state().get("manual_stoves") or []:
                if rec.get("id") == rec_id:
                    rec["end"] = fmt_time(at.replace(tzinfo=None))
                    self._save_state()
                    return dict(rec)
        return None

    # ---------- 条目读写与统一原语 ----------

    def entries(self, date_text: str, who: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            raw = self._load_day(date_text).get("entries") or []
            if not who:
                return [copy.deepcopy(x) for x in raw]
            return [copy.deepcopy(x) for x in raw if x.get("who") == who]

    def entries_ro(self, date_text: str, who: str | None = None) -> tuple[dict[str, Any], ...]:
        """只读零拷贝条目视图（严禁调用方原地修改返回字典或嵌套字段）。"""
        with self._lock:
            raw = self._load_day(date_text).get("entries") or ()
            if not who:
                return tuple(raw)
            return tuple(x for x in raw if x.get("who") == who)

    def iter_entries(
        self,
        days: list[str] | tuple[str, ...],
        *,
        who: str | None = None,
        source: str | None = None,
        kind: str | None = None,
        include_stopped: bool = True,
    ) -> list[tuple[str, dict[str, Any]]]:
        """统一多日查询原语：替代各模块 10+ 处重复的多日循环。"""
        out: list[tuple[str, dict[str, Any]]] = []
        for day in days:
            for e in self.entries(day, who):
                if source is not None and e.get("source") != source:
                    continue
                if kind is not None and e.get("kind") != kind:
                    continue
                if not include_stopped and real_stop(e):
                    continue
                out.append((day, e))
        return out

    def find(self, entry_id: str, date_text: str = "") -> dict[str, Any] | None:
        hit = self.find_ro(entry_id, date_text)
        return copy.deepcopy(hit) if hit is not None else None

    def find_ro(self, entry_id: str, date_text: str = "") -> dict[str, Any] | None:
        """只读零拷贝单条查找（严禁调用方原地修改返回字典）。"""
        a, b = str(entry_id or "").strip(), str(date_text or "").strip()
        if len(a) == 10 and a[4:5] == "-" and a[7:8] == "-" and b and not (len(b) == 10 and b[4:5] == "-"):
            date_text, entry_id = a, b
        else:
            entry_id, date_text = a, b
        if not entry_id:
            return None
        with self._lock:
            days = [date_text] if date_text else sorted((p.stem for p in self.dir.glob("*.json")), reverse=True)[:14]
            for d in days:
                for x in self._load_day(d).get("entries") or ():
                    if x.get("id") == entry_id:
                        return x
        return None

    def date_of(self, entry_id: str, who: str, now: datetime.datetime) -> str:
        flat = now.replace(tzinfo=None)
        for delta in (0, -1, 1):
            day = (flat.date() + datetime.timedelta(days=delta)).isoformat()
            for e in self.entries(day, who):
                if e.get("id") == entry_id:
                    return day
        return ""

    def add_entry(self, date_text: str, entry: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            doc = self._load_day(date_text)
            eid = str(entry.get("id") or "").strip()
            if not eid:
                nid = int(doc.get("next_id") or 1)
                eid = f"e{nid}"
                doc["next_id"] = nid + 1
            now_str = fmt_time(self.now_local().replace(tzinfo=None))
            rec = _normalize_entry_fields(dict(entry, id=eid), now_str=now_str)
            doc["entries"].append(rec)
            doc["entries"].sort(key=lambda x: (str(x.get("start") or ""), str(x.get("id") or "")))
            self._save_day(date_text)
            return copy.deepcopy(rec)

    def update(self, date_text: str, entry_id: str, **fields) -> dict[str, Any] | None:
        return self.update_entry(date_text, entry_id, fields)

    def patch_entry(self, date_text: str, entry_id: str, **fields) -> dict[str, Any] | None:
        return self.update_entry(date_text, entry_id, fields)

    def update_entry(self, date_text: str, entry_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            doc = self._load_day(date_text)
            for idx, cur in enumerate(doc["entries"]):
                if cur.get("id") == entry_id:
                    merged = _normalize_entry_fields(fields, now_str=str(cur.get("created") or ""), existing=cur)
                    merged["id"] = entry_id
                    if "end" in fields or "start" in fields:
                        fit_steps(merged)
                    doc["entries"][idx] = merged
                    doc["entries"].sort(key=lambda x: (str(x.get("start") or ""), str(x.get("id") or "")))
                    self._save_day(date_text)
                    return copy.deepcopy(merged)
        return None

    def manual_update(self, date_text: str, entry_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        patch = dict(fields, source="manual")
        with self.day_transaction():
            res = self.update_entry(date_text, entry_id, patch)
            if res is not None:
                self.note_manual()
            return res

    def delete_entry(self, date_text: str, entry_id: str) -> bool:
        with self._lock:
            doc = self._load_day(date_text)
            for idx, cur in enumerate(doc["entries"]):
                if cur.get("id") == entry_id:
                    who = str(cur.get("who") or "")
                    doc["entries"].pop(idx)
                    self._save_day(date_text)
                    self._fire_drop(who, {entry_id})
                    return True
        return False

    def prune_planned(
        self,
        who: str,
        since: datetime.datetime,
        *,
        predicate: Callable[[dict[str, Any]], bool] | None = None,
        keep_ids: set[str] | None = None,
        days: list[str] | None = None,
        sources: tuple[str, ...] = ("step",),
    ) -> list[dict[str, Any]]:
        """统一事务性撤排原语：按条件清理 who 在 since 之后的计划段，并自动触发 on_drop。"""
        flat = since.replace(tzinfo=None)
        target_days = days or [
            (flat.date() + datetime.timedelta(days=d)).isoformat() for d in (0, 1)
        ]
        keep = set(keep_ids or ())
        removed: list[dict[str, Any]] = []
        dropped_ids: set[str] = set()
        with self._lock:
            for day in target_days:
                doc = self._load_day(day)
                new_list = []
                changed = False
                for e in doc["entries"]:
                    if e.get("who") != who or e.get("id") in keep:
                        new_list.append(e)
                        continue
                    if e.get("source") not in sources:
                        new_list.append(e)
                        continue
                    st = parse_time(e.get("start"))
                    if st is None or st < flat:
                        new_list.append(e)
                        continue
                    if predicate is not None and not predicate(e):
                        new_list.append(e)
                        continue
                    removed.append(copy.deepcopy(e))
                    if e.get("id"):
                        dropped_ids.add(str(e["id"]))
                    changed = True
                if changed:
                    doc["entries"] = new_list
                    self._save_day(day)
        if dropped_ids:
            self._fire_drop(who, dropped_ids)
        return removed

    def clear_planned(self, who: str, after: datetime.datetime, *, include_chat: bool = False) -> list[dict[str, Any]]:
        srcs = ("step", "chat") if include_chat else ("step",)
        return self.prune_planned(who, after, sources=srcs)

    def interrupt(
        self,
        who: str,
        at: datetime.datetime,
        *,
        why: str = "",
        by: str = "",
        result: str = "",
        force_sleep: bool = False,
    ) -> dict[str, Any] | None:
        """在 at 截断 who 当前进行中的活动段（睡觉默认不打断）。"""
        flat = at.replace(tzinfo=None)
        cur = self.current(who, flat)
        if cur is None:
            return None
        if is_sleep(cur) and not force_sleep:
            return None
        day = self.date_of(cur["id"], who, flat) or flat.date().isoformat()
        with self._lock:
            doc = self._load_day(day)
            for idx, e in enumerate(doc["entries"]):
                if e.get("id") == cur["id"]:
                    wind_up(e, flat, why=why, by=by, result=result)
                    doc["entries"][idx] = e
                    self._save_day(day)
                    return copy.deepcopy(e)
        return None

    def remove_partner(self, date_text: str, entry_id: str, partner: str) -> bool:
        with self._lock:
            doc = self._load_day(date_text)
            for e in doc["entries"]:
                if e.get("id") == entry_id:
                    w = [x for x in (e.get("with") or []) if x != partner]
                    if len(w) != len(e.get("with") or []):
                        e["with"] = w
                        self._save_day(date_text)
                        return True
        return False

    # ---------- 时间轴查询与主人权威落点 / 唯一睡眠真值源 ----------

    def activities(self, who: str, now: datetime.datetime, *, back_days: int = 1) -> list[dict[str, Any]]:
        flat = now.replace(tzinfo=None)
        out: list[dict[str, Any]] = []
        for back in range(back_days, -1, -1):
            day = (flat.date() - datetime.timedelta(days=back)).isoformat()
            out.extend(e for e in self.entries(day, who) if not is_event(e))
        out.sort(key=lambda x: str(x.get("start") or ""))
        return out

    def current(self, who: str, now: datetime.datetime) -> dict[str, Any] | None:
        flat = now.replace(tzinfo=None)
        best = None
        for e in self.activities(who, flat, back_days=1):
            st = parse_time(e.get("start"))
            if st is None or st > flat:
                continue
            en = parse_time(e.get("end")) if e.get("end") else None
            best = e if (en is None or en > flat) else None
        return best

    def sleep_at(self, who: str, now: datetime.datetime) -> dict[str, Any] | None:
        cur = self.current(who, now)
        return cur if (cur is not None and is_sleep(cur)) else None

    def is_master_sleeping(self, now: datetime.datetime | None = None, companion=None) -> bool:
        """全库唯一「主人是否在睡觉」真值源（终结原 7 份口径分裂）。"""
        flat = (now or self.now_local()).replace(tzinfo=None)
        if companion is not None and hasattr(companion, "resting"):
            st = companion.owner_state(flat).get("state")
            if st in ("asleep", "resting"):
                return True
            if st == "awake":
                return False
        cur = self.current("master", flat)
        return bool(cur is not None and is_sleep(cur))

    def set_master_sleep(self, target: str, now: datetime.datetime | None = None, *, home: str = "") -> dict[str, Any]:
        """统一同步主人睡眠/清醒世界线段（替代 service.py 194 行四重扫描）。"""
        flat = (now or self.now_local()).replace(tzinfo=None)
        want_sleep = str(target or "").strip().lower() in ("asleep", "resting", "sleep")
        cur_sleep = self.sleep_at("master", flat)
        prev = "asleep" if cur_sleep is not None else "awake"
        changed = False
        if want_sleep and cur_sleep is None:
            place = "船屋·船舱砖炕" if (home or self.home_at(flat)) == "海边小镇" else "卧房"
            self.add_entry(flat.date().isoformat(), {
                "who": "master",
                "kind": "activity",
                "start": fmt_time(flat),
                "end": "",
                "place": place,
                "doing": "睡下了",
                "public": "在睡觉",
                "at_home": True,
                "sleep": True,
                "source": "manual",
            })
            changed = True
        elif not want_sleep and cur_sleep is not None:
            day = self.date_of(cur_sleep["id"], "master", flat) or flat.date().isoformat()
            self.update_entry(day, cur_sleep["id"], {"end": fmt_time(flat)})
            changed = True
        return {"ok": True, "previous": prev, "state": "asleep" if want_sleep else "awake", "resting": want_sleep, "changed": changed, "at": fmt_time(flat)}

    def last_activity(self, who: str, now: datetime.datetime, *, back_days: int = 2) -> dict[str, Any] | None:
        flat = now.replace(tzinfo=None)
        best = None
        for e in self.activities(who, flat, back_days=back_days):
            st = parse_time(e.get("start"))
            if st is not None and st <= flat:
                best = e
        return best

    def latest_for(self, who: str, now: datetime.datetime) -> dict[str, Any] | None:
        return self.current(who, now) or self.last_activity(who, now)

    def next_after(self, who: str, now: datetime.datetime) -> dict[str, Any] | None:
        flat = now.replace(tzinfo=None)
        items = self.activities(who, flat, back_days=1) + [
            x for x in self.entries((flat.date() + datetime.timedelta(days=1)).isoformat(), who) if not is_event(x)
        ]
        items.sort(key=lambda x: str(x.get("start") or ""))
        for e in items:
            st = parse_time(e.get("start"))
            if st is None or st < flat - datetime.timedelta(minutes=1):
                continue
            en = parse_time(e.get("end")) if e.get("end") else None
            if en is not None and en <= flat:
                continue
            return e
        return None

    def first_hole(self, who: str, after: datetime.datetime, until: datetime.datetime):
        flat = after.replace(tzinfo=None)
        items = self.activities(who, flat, back_days=1) + [
            x for x in self.entries((flat.date() + datetime.timedelta(days=1)).isoformat(), who) if not is_event(x)
        ]
        items.sort(key=lambda x: str(x.get("start") or ""))
        edge = flat
        for item in items:
            start = parse_time(item.get("start"))
            if start is None:
                continue
            end = parse_time(item.get("end")) if item.get("end") else None
            if end is not None and end <= edge:
                continue
            if start > until:
                break
            if start > edge + datetime.timedelta(minutes=HOLE_MINUTES):
                return edge, item
            if end is None:
                return None
            edge = max(edge, end)
        return None

    def master_trail(self, date_text: str) -> list[dict[str, Any]]:
        out = []
        for e in self.entries(date_text):
            if e.get("who") == "master" or "master" in (e.get("with") or []):
                out.append(e)
        out.sort(key=lambda x: str(x.get("start") or ""))
        return out

    def master_where(self, now: datetime.datetime) -> dict[str, Any] | None:
        flat = now.replace(tzinfo=None) if isinstance(now, datetime.datetime) else now
        master_cur = self.current("master", flat)
        if master_cur is not None and is_sleep(master_cur) and not master_cur.get("end"):
            return master_cur
        trail = []
        for back in (1, 0):
            day = (flat.date() - datetime.timedelta(days=back)).isoformat()
            trail.extend(
                x for x in self.master_trail(day)
                if not real_stop(x) and (parse_time(x.get("start")) or flat + datetime.timedelta(days=1)) <= flat
            )
        trail.sort(key=lambda x: str(x.get("start") or ""))
        if trail:
            latest = trail[-1]
            end_t = parse_time(latest.get("end")) if latest.get("end") else None
            finished = end_t is not None and end_t <= flat
            if finished and str(latest.get("who") or "") != "master" and latest.get("at_home") is False:
                partners = [str(latest.get("who") or "")] + [str(x) for x in (latest.get("with") or [])]
                for bot in [b for b in partners if b and b != "master"]:
                    for seg in self.activities(bot, flat):
                        seg_s = parse_time(seg.get("start"))
                        if seg_s is None or seg_s < end_t or real_stop(seg):
                            continue
                        if seg_s <= flat and seg.get("at_home") is True:
                            home = self.home_at(flat) or ""
                            place = "船屋·船舱" if home == "海边小镇" else "宿舍"
                            return {
                                "id": f"master_home_{latest.get('id') or ''}",
                                "who": "master",
                                "kind": "event",
                                "start": latest.get("end") or latest.get("start"),
                                "end": "",
                                "place": place,
                                "doing": "回到了住处",
                                "at_home": True,
                                "source": "derived",
                            }
                        break
            return latest
        return self.last_activity("master", flat, back_days=3)

    # ---------- 约束、打算、游标、事态、标记 ----------

    def done_mark(self, who: str) -> str:
        return str((self._load_state().get("done_marks") or {}).get(who) or "")

    def set_done_mark(self, who: str, mark: str) -> None:
        with self._lock:
            self._load_state().setdefault("done_marks", {})[who] = str(mark or "")
            self._save_state()

    def fired_msgs(self, who: str) -> list[str]:
        return list((self._load_state().get("fired_msgs") or {}).get(who) or [])

    def mark_msg_fired(self, who: str, key: str) -> None:
        with self._lock:
            arr = self._load_state().setdefault("fired_msgs", {}).setdefault(who, [])
            if key not in arr:
                arr.append(str(key))
                if len(arr) > MAX_FIRED_MSGS:
                    del arr[:-MAX_FIRED_MSGS]
                self._save_state()

    def unmark_msg_fired(self, who: str, key: str) -> None:
        with self._lock:
            arr = (self._load_state().get("fired_msgs") or {}).get(who)
            if isinstance(arr, list) and key in arr:
                arr.remove(key)
                self._save_state()

    def constraints(self, who: str | None = None, *, active_only: bool = True, scene: str = "") -> list[dict[str, Any]]:
        items = self._load_state().get("constraints") or []
        sc = str(scene or "").strip()
        out = []
        for c in items:
            if not isinstance(c, dict):
                continue
            if active_only and c.get("lifted"):
                continue
            if who is not None and c.get("who") not in (who, "all", ""):
                continue
            if sc and c.get("scene") and c.get("scene") != sc:
                continue
            out.append(copy.deepcopy(c))
        return out

    def same_constraint(self, who: str, text: str) -> dict[str, Any] | None:
        key = _rule_key(text)
        if not key:
            return None
        for c in self.constraints(who, active_only=True):
            if _rule_key(c.get("text")) == key:
                return c
        return None

    def add_constraint(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            st = self._load_state()
            who = str(data.get("who") or "").strip()
            text = clean_text(data.get("text"), MAX_TEXT)
            dup = self.same_constraint(who, text)
            if dup is not None:
                return dup
            cid = f"c{int(st.get('next_c') or 1)}"
            st["next_c"] = int(st.get("next_c") or 1) + 1
            rec = {
                "id": cid,
                "who": who,
                "text": text,
                "why": clean_text(data.get("why"), MAX_TEXT),
                "public": clean_text(data.get("public"), MAX_PUBLIC),
                "place": clean_text(data.get("place"), MAX_PLACE),
                "until": clean_text(data.get("until"), 80),
                "until_time": str(data.get("until_time") or "").strip(),
                "scene": str(data.get("scene") or "").strip(),
                "source": str(data.get("source") or "chat").strip(),
                "created": fmt_time(self.now_local().replace(tzinfo=None)),
                "lifted": False,
                "lifted_at": "",
                "lifted_why": "",
            }
            st.setdefault("constraints", []).append(rec)
            self._save_state()
            return copy.deepcopy(rec)

    def update_constraint(self, cid: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            for c in self._load_state().get("constraints") or []:
                if c.get("id") == cid:
                    for k, v in fields.items():
                        if k != "id":
                            c[k] = v
                    self._save_state()
                    return copy.deepcopy(c)
        return None

    def lift_constraint(self, cid: str, why: str = "") -> bool:
        with self._lock:
            for c in self._load_state().get("constraints") or []:
                if c.get("id") == cid and not c.get("lifted"):
                    c["lifted"] = True
                    c["lifted_at"] = fmt_time(self.now_local().replace(tzinfo=None))
                    c["lifted_why"] = clean_text(why, 100)
                    self._save_state()
                    return True
        return False

    def intentions(self, who: str | None = None, *, active_only: bool = True) -> list[dict[str, Any]]:
        items = self._load_state().get("intentions") or []
        out = []
        for x in items:
            if not isinstance(x, dict):
                continue
            if active_only and x.get("done"):
                continue
            if who is not None and x.get("who") != who:
                continue
            out.append(copy.deepcopy(x))
        return out

    def set_intention(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            st = self._load_state()
            iid = str(data.get("id") or "").strip()
            if not iid:
                seq = int(st.get("intention_seq") or 1)
                iid = f"i{seq}"
                st["intention_seq"] = seq + 1
            rec = {
                "id": iid,
                "who": str(data.get("who") or "").strip(),
                "text": clean_text(data.get("text"), MAX_INTENTION_TEXT),
                "why": clean_text(data.get("why"), MAX_TEXT),
                "date": str(data.get("date") or "").strip(),
                "window": str(data.get("window") or "").strip(),
                "place": clean_text(data.get("place"), MAX_PLACE),
                "with": _norm_str_list(data.get("with", [])),
                "now": clean_flag(data.get("now", False)),
                "done": False,
                "decision_id": str(data.get("decision_id") or "").strip(),
                "created": fmt_time(self.now_local().replace(tzinfo=None)),
            }
            st.setdefault("intentions", []).append(rec)
            self._save_state()
            return copy.deepcopy(rec)

    def update_intention(self, iid: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            for x in self._load_state().get("intentions") or []:
                if x.get("id") == iid:
                    for k, v in fields.items():
                        if k != "id":
                            x[k] = v
                    self._save_state()
                    return copy.deepcopy(x)
        return None

    def drop_intention(self, iid: str) -> bool:
        with self._lock:
            arr = self._load_state().get("intentions") or []
            kept = [x for x in arr if x.get("id") != iid]
            if len(kept) == len(arr):
                return False
            self._load_state()["intentions"] = kept
            self._save_state()
            return True

    def clear_intention(self, iid: str) -> bool:
        return self.drop_intention(iid)

    def tick(self, now: datetime.datetime) -> int:
        """清理过期约束（until_time 已过）与过旧已完成打算。"""
        flat = now.replace(tzinfo=None)
        changed = 0
        with self._lock:
            st = self._load_state()
            for c in st.get("constraints") or []:
                if not c.get("lifted") and c.get("until_time"):
                    ut = parse_time(c["until_time"])
                    if ut is not None and ut <= flat:
                        c["lifted"] = True
                        c["lifted_at"] = fmt_time(flat)
                        c["lifted_why"] = "到期自动解除"
                        changed += 1
            if changed:
                self._save_state()
        return changed

    def cursor(self, umo: str) -> dict:
        cur = (self._load_state().get("cursors") or {}).get(str(umo)) or {}
        return {"ts": float(cur.get("ts") or 0.0), "hash": str(cur.get("hash") or "")}

    def set_cursor(self, umo: str, ts: float, text_hash: str = "") -> None:
        with self._lock:
            self._load_state().setdefault("cursors", {})[str(umo)] = {
                "ts": float(ts),
                "hash": str(text_hash or ""),
            }
            self._save_state()

    def last_step(self) -> str:
        return str(self._load_state().get("last_step") or "")

    def set_last_step(self, at: str) -> None:
        with self._lock:
            self._load_state()["last_step"] = str(at or "")
            self._save_state()

    def last_review(self) -> str:
        return str(self._load_state().get("last_review") or "")

    def set_last_review(self, day: str) -> None:
        with self._lock:
            self._load_state()["last_review"] = str(day or "")
            self._save_state()

    def last_step_attempt(self) -> str:
        return str(self._load_state().get("last_step_attempt") or "")

    def set_last_step_attempt(self, at: str) -> None:
        with self._lock:
            self._load_state()["last_step_attempt"] = str(at or "")
            self._save_state()

    def note_manual(self) -> None:
        with self._lock:
            self._load_state()["manual_at"] = fmt_time(self.now_local().replace(tzinfo=None))
            self._save_state()

    def manual_at(self) -> str:
        return str(self._load_state().get("manual_at") or "")

    def note_error(self, key: str, msg: str) -> None:
        with self._lock:
            self._load_state().setdefault("errors", {})[str(key)] = {
                "msg": clean_text(msg, 300),
                "at": fmt_time(self.now_local().replace(tzinfo=None)),
            }
            self._save_state()

    def clear_error(self, key: str | None = None) -> None:
        with self._lock:
            errs = self._load_state().setdefault("errors", {})
            if key is None:
                errs.clear()
            else:
                errs.pop(str(key), None)
            self._save_state()

    def errors(self) -> dict[str, Any]:
        return copy.deepcopy(self._load_state().get("errors") or {})

    # ---------- 重大事态 ----------

    def active_situation(self) -> dict[str, Any] | None:
        sit = self._load_state().get("situation")
        if isinstance(sit, dict) and sit.get("active"):
            return copy.deepcopy(sit)
        return None

    def set_situation(self, summary: str, *, source: str = "chat", now: datetime.datetime | None = None) -> dict[str, Any]:
        at = fmt_time((now or self.now_local()).replace(tzinfo=None))
        with self._lock:
            prev = self._load_state().get("situation") or {}
            sit = {
                "active": True,
                "summary": clean_text(summary, 300),
                "since": str(prev.get("since") or at) if prev.get("active") else at,
                "updated": at,
                "source": str(source or "chat"),
                "cleared_at": "",
                "clear_reason": "",
            }
            self._load_state()["situation"] = sit
            self._save_state()
            return copy.deepcopy(sit)

    def clear_situation(self, reason: str = "", *, now: datetime.datetime | None = None) -> None:
        at = fmt_time((now or self.now_local()).replace(tzinfo=None))
        with self._lock:
            sit = dict(self._load_state().get("situation") or {})
            sit["active"] = False
            sit["cleared_at"] = at
            sit["clear_reason"] = clean_text(reason, 120)
            self._load_state()["situation"] = sit
            self._save_state()

    # ---------- 作息骨架 routine.json ----------

    def _load_routine(self) -> dict[str, Any]:
        with self._lock:
            if self._routine is None:
                raw = jsonio.load(self.root / ROUTINE_NAME, {})
                self._routine = dict(raw) if isinstance(raw, dict) else {}
            return self._routine

    def _routine_bots(self) -> dict[str, Any]:
        r = self._load_routine()
        bots = r.get("bots")
        if not isinstance(bots, dict):
            bots = {}
            r["bots"] = bots
        return bots

    def all_routine(self) -> dict[str, Any]:
        return copy.deepcopy(self._load_routine())

    def routine(self, who: str) -> dict[str, Any]:
        raw = self._routine_bots().get(who)
        out = copy.deepcopy(DEFAULT_ROUTINE)
        if isinstance(raw, dict):
            out.update(raw)
        return out

    def known_bots(self) -> list[str]:
        return [k for k in self._routine_bots().keys() if k and not k.startswith("_")]

    def set_routine(self, who: str, data: dict[str, Any]) -> None:
        with self._lock:
            self._routine_bots()[who] = copy.deepcopy(data)
            jsonio.save(self.root / ROUTINE_NAME, self._load_routine(), indent=2)

    def day_plan(self, who: str, date_text: str) -> dict[str, str]:
        """确定性带抖动的当日起床/入睡与三餐时刻（同一人同一天结果恒定）。"""
        r = self.routine(who)
        jitter = int(r.get("jitter_minutes") or 20)
        seed_int = int(hashlib.md5(f"{who}:{date_text}".encode("utf-8")).hexdigest()[:8], 16)
        rng = random.Random(seed_int)

        def shift(hm: str) -> str:
            m = timeutil.clock_to_minute(hm)
            if m is None:
                return hm
            dm = rng.randint(-jitter, jitter) if jitter > 0 else 0
            return timeutil.minute_to_clock(max(0, min(23 * 60 + 59, m + dm)))

        meals = r.get("meals") if isinstance(r.get("meals"), dict) else DEFAULT_ROUTINE["meals"]
        return {
            "wake": shift(str(r.get("wake") or "07:30")),
            "sleep": shift(str(r.get("sleep") or "23:00")),
            "breakfast": shift(str(meals.get("breakfast") or "08:00")),
            "lunch": shift(str(meals.get("lunch") or "12:15")),
            "dinner": shift(str(meals.get("dinner") or "18:30")),
        }

    # ---------- 滚动清理 ----------

    def prune(self, keep_days: int = DEFAULT_KEEP_DAYS, *, now: datetime.datetime | None = None, before_delete=None) -> int:
        flat = (now or self.now_local()).replace(tzinfo=None)
        cutoff = (flat.date() - datetime.timedelta(days=max(1, int(keep_days)))).isoformat()
        removed = 0
        if not self.dir.exists():
            return 0
        for p in sorted(self.dir.glob("*.json")):
            day = p.stem
            if not _DATE_TEXT_RE.match(day) or day >= cutoff:
                continue
            if callable(before_delete):
                try:
                    before_delete(day, self.entries(day))
                except Exception as e:
                    logger.warning("[super_enhance/world] prune before_delete(%s) 失败：%s", day, e)
            with self._lock:
                self._days.pop(day, None)
            try:
                p.unlink()
                removed += 1
            except OSError:
                pass
        return removed
