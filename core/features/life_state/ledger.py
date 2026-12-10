"""三本小账：能力清单（abilities.json）/ 约定（promises.json）/ 在练的事（trainings.json）。"""

import datetime
import math
import re
import threading
from pathlib import Path

from ...common import jsonio, timeutil

MAX_ABILITIES = 40
MAX_ABILITY_LEN = 120
MAX_PROMISE_LEN = 120
MAX_TRAINING_HOURS = 80.0
TRAINING_KEEP_DAYS = 30
PROMISE_KEEP_DAYS = 14

_TZ = timeutil.zone()


def set_timezone(tz) -> None:
    global _TZ
    if tz is not None:
        _TZ = tz if hasattr(tz, "utcoffset") else timeutil.zone(str(tz))


def _now_text() -> str:
    return timeutil.fmt_time(timeutil.now(_TZ))


def _clean(text, limit: int) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def _norm(text: str) -> str:
    return re.sub(r"[\s，。,.!！?？、；;：:「」『』\"'（）()]+", "", str(text or ""))


def _date(text) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(str(text or "").strip())
    except Exception:
        return None


def _strip_id(item_id) -> str:
    return str(item_id or "").strip().lstrip("#＃")


class _JsonBook:
    """单文件 JSON 基类：懒加载、原子保存与通用列表 CRUD。"""

    def __init__(self, path: Path, blank: dict) -> None:
        self.path = Path(path)
        self._blank = blank
        self._data: dict | None = None
        self._lock = threading.RLock()

    def _load(self) -> dict:
        with self._lock:
            if self._data is None:
                self._data = jsonio.load_object(self.path, self._blank, merge=True)
            return self._data

    def _save(self) -> None:
        with self._lock:
            jsonio.save(self.path, self._load(), indent=2)

    def _next_id(self) -> int:
        with self._lock:
            data = self._load()
            try:
                val = int(data.get("next_id") or 1)
            except Exception:
                val = 1
            data["next_id"] = val + 1
            return val

    def items(self) -> list[dict]:
        raw = self._load().setdefault("items", [])
        return [x for x in raw if isinstance(x, dict)]

    def get(self, item_id: str) -> dict | None:
        wanted = _strip_id(item_id)
        return next((x for x in self.items() if str(x.get("id")) == wanted), None)

    def delete(self, item_id: str) -> bool:
        wanted = _strip_id(item_id)
        rows = self.items()
        kept = [x for x in rows if str(x.get("id")) != wanted]
        if len(kept) == len(rows):
            return False
        self._load()["items"] = kept
        self._save()
        return True


class AbilityBook(_JsonBook):
    """每个角色一份「后来学会的能力 / 长期变化」清单。"""

    def __init__(self, path: Path) -> None:
        super().__init__(path, {"version": 1, "next_id": 1, "bots": {}})

    def entries(self, bot: str) -> list[dict]:
        items = self._load().setdefault("bots", {}).get(str(bot))
        return [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []

    def add(self, bot: str, text: str, source: str, since: str = "") -> tuple[dict, bool]:
        bot, text = str(bot or "").strip(), _clean(text, MAX_ABILITY_LEN)
        if not bot:
            raise ValueError("不知道是哪个角色")
        if not text:
            raise ValueError("内容是空的")
        items, key = self.entries(bot), _norm(text)
        for it in items:
            if _norm(it.get("text")) == key:
                return it, False
        if len(items) >= MAX_ABILITIES:
            raise ValueError(f"能力清单已满（{MAX_ABILITIES} 条），请先合并或删掉旧的")
        item = {"id": str(self._next_id()), "text": text, "since": _clean(since, 10) or timeutil.now(_TZ).date().isoformat(), "source": source, "updated": _now_text()}
        items.append(item)
        self._load()["bots"][bot] = items
        self._save()
        return item, True

    def get(self, bot: str, item_id: str) -> dict | None:  # type: ignore[override]
        wanted = _strip_id(item_id)
        return next((x for x in self.entries(bot) if str(x.get("id")) == wanted), None)

    def update(self, bot: str, item_id: str, text: str, since: str = "", source: str = "") -> dict:
        text = _clean(text, MAX_ABILITY_LEN)
        if not text:
            raise ValueError("内容是空的")
        item = self.get(bot, item_id)
        if item is None:
            raise ValueError("找不到这一条")
        item["text"] = text
        if since:
            item["since"] = _clean(since, 10)
        if source:
            item["source"] = source
        item["updated"] = _now_text()
        self._save()
        return item

    def delete(self, bot: str, item_id: str) -> bool:  # type: ignore[override]
        wanted = _strip_id(item_id)
        items = self.entries(bot)
        kept = [x for x in items if str(x.get("id")) != wanted]
        if len(kept) == len(items):
            return False
        self._load()["bots"][str(bot)] = kept
        self._save()
        return True

    def render(self, bot: str) -> str:
        out = []
        for it in self.entries(bot):
            since = str(it.get("since") or "").strip()
            out.append(f"- #{it.get('id')} {it.get('text')}" + (f"（{since} 起）" if since else ""))
        return "\n".join(out)


def promise_with_for(item: dict, bot: str, label_fn) -> str:
    """约定里的「和谁」换成 bot 自己的视角。"""
    with_text, by = str(item.get("with") or "").strip(), str(item.get("by") or "").strip()
    if not bot or not by or bot == by:
        return with_text
    names = []
    for other in item.get("bots") or ():
        if other == bot:
            continue
        try:
            names.append(str(label_fn(other)) if label_fn else str(other))
        except Exception:
            names.append(str(other))
    if "主人" in with_text:
        names.append("主人")
    return "、".join(dict.fromkeys(n for n in names if n))


class PromiseBook(_JsonBook):
    """对话里答应下来的事。"""

    def __init__(self, path: Path) -> None:
        super().__init__(path, {"version": 1, "next_id": 1, "items": []})

    def add(self, bots: list[str], date_text: str, time_text: str, what: str, with_text: str, by: str, source: str) -> dict:
        what = _clean(what, MAX_PROMISE_LEN)
        if not what:
            raise ValueError("约定内容是空的")
        if _date(date_text) is None:
            raise ValueError(f"日期不对：{date_text}")
        key = (_norm(what), date_text, time_text)
        for it in self.items():
            if it.get("status") == "open" and (_norm(it.get("what")), it.get("date"), it.get("time")) == key:
                it["bots"] = sorted(set(it.get("bots") or ()) | set(bots))
                self._save()
                return it
        item = {"id": str(self._next_id()), "bots": sorted(set(b for b in bots if b)), "date": date_text, "time": time_text, "what": what, "with": _clean(with_text, 40), "status": "open", "by": by, "source": source, "created": _now_text()}
        self._load()["items"].append(item)
        self._save()
        return item

    def set_status(self, item_id: str, status: str, note: str = "") -> dict:
        item = self.get(item_id)
        if item is None:
            raise ValueError(f"找不到约定 #{_strip_id(item_id)}")
        item["status"] = status
        if note:
            item["note"] = _clean(note, 80)
        item["updated"] = _now_text()
        self._save()
        return item

    def open_for(self, bot: str, start: str, days: int = 7) -> list[dict]:
        first = _date(start)
        if first is None:
            return []
        last = first + datetime.timedelta(days=max(1, days) - 1)
        out = [it for it in self.items() if it.get("status") == "open" and bot in (it.get("bots") or ()) and (_date(it.get("date")) is not None) and first <= _date(it.get("date")) <= last]
        out.sort(key=lambda x: (x.get("date") or "", x.get("time") or "99:99"))
        return out

    def prune(self, today: str) -> int:
        first = _date(today)
        if first is None:
            return 0
        cutoff = first - datetime.timedelta(days=PROMISE_KEEP_DAYS)
        rows = self.items()
        kept = [x for x in rows if (_date(x.get("date")) or first) >= cutoff]
        if len(kept) < len(rows):
            self._load()["items"] = kept
            self._save()
        return len(rows) - len(kept)


def parse_hours(value, field: str = "时长") -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field}要写成非负小时数：{value}")
    if isinstance(value, (int, float)):
        val = float(value)
        if not math.isfinite(val) or val < 0:
            raise ValueError(f"{field}不能为负数或无效数字：{value}")
        return val
    text = str(value if value is not None else "").strip()
    if not text:
        return 0.0
    low = text.lower()
    if re.search(r"(?:^|[\s:：=])-\s*\d", text) or text.startswith(("负", "−")) or low in ("nan", "inf", "+inf", "-inf", "infinity", "+infinity", "-infinity"):
        raise ValueError(f"{field}不能为负数或无效数字：{text}")
    if "天" in text and "小时" not in text and "分" not in text:
        raise ValueError(f"{field}要写成小时数，不要写天数：{text}")
    hm = re.search(r"(\d+(?:\.\d+)?)\s*(?:个)?小时\s*(\d+(?:\.\d+)?)\s*分(?:钟)?", text)
    if hm:
        return float(hm.group(1)) + float(hm.group(2)) / 60.0
    if "半小时" in text or "半个小时" in text:
        pre = re.search(r"(\d+(?:\.\d+)?)\s*个?半(?:个)?小时", text)
        return (float(pre.group(1)) + 0.5) if pre else 0.5
    m = re.search(r"\d+(?:\.\d+)?", text)
    if not m:
        raise ValueError(f"{field}要写成小时数，例如 12：{text}")
    hours = float(m.group(0))
    if not math.isfinite(hours):
        raise ValueError(f"{field}不能为无效数字：{text}")
    if ("分钟" in text or "分" in text or re.search(r"\bmins?\b", low)) and "小时" not in text and "时辰" not in text:
        return hours / 60.0
    return hours * 2 if "时辰" in text else hours


def parse_id_list(value) -> list[str]:
    if isinstance(value, (list, tuple)):
        value = ",".join(str(x) for x in value)
    return list(dict.fromkeys(re.findall(r"\d+", str(value or ""))))


class TrainingBook(_JsonBook):
    """在练的事：status = open / done / cancelled。"""

    def __init__(self, path: Path) -> None:
        super().__init__(path, {"version": 1, "next_id": 1, "items": []})

    def open_for(self, bot: str) -> list[dict]:
        return [x for x in self.items() if x.get("bot") == bot and x.get("status") == "open"]

    def for_bot(self, bot: str) -> list[dict]:
        return [x for x in self.items() if x.get("bot") == bot]

    @staticmethod
    def _check_hours(value: float, field: str, low: float) -> float:
        if value < low or value > MAX_TRAINING_HOURS:
            raise ValueError(f"{field}要在 {low:g} 到 {MAX_TRAINING_HOURS:g} 小时之间：{value:g}")
        return round(value, 2)

    def add(self, bot: str, what: str, standard: str, need_hours: float, *, arrangement: str = "", base_hours: float = 0.0, ability_after: str = "", replaces=None, source: str = "tool", created: str = "") -> dict:
        bot, what = str(bot or "").strip(), _clean(what, 60)
        if not bot or not what:
            raise ValueError("不知道是哪个角色" if not bot else "练什么没写")
        key = _norm(what)
        for it in self.open_for(bot):
            if _norm(it.get("what")) == key:
                raise ValueError(f"这件事已经在练了（#{it.get('id')}），要改用修改")
        item = {
            "id": str(self._next_id()), "bot": bot, "what": what, "standard": _clean(standard, 120),
            "arrangement": _clean(arrangement, 120), "need_hours": self._check_hours(float(need_hours or 0), "要练多久", 0.5),
            "base_hours": self._check_hours(float(base_hours or 0), "已经练了多久", 0.0), "log": {},
            "ability_after": _clean(ability_after, MAX_ABILITY_LEN), "replaces": parse_id_list(replaces),
            "status": "open", "source": source, "created": created or _now_text(), "updated": _now_text(),
        }
        self._load()["items"].append(item)
        self._save()
        return item

    def update(self, item_id: str, **fields) -> dict:
        item = self.get(item_id)
        if item is None:
            raise ValueError(f"找不到在练的事 #{_strip_id(item_id)}")
        for name, limit in (("what", 60), ("standard", 120), ("arrangement", 120), ("ability_after", MAX_ABILITY_LEN)):
            if fields.get(name) is not None:
                val = _clean(fields[name], limit)
                if name == "what" and not val:
                    raise ValueError("练什么不能空")
                item[name] = val
        if fields.get("need_hours") is not None:
            item["need_hours"] = self._check_hours(float(fields["need_hours"]), "要练多久", 0.5)
        if fields.get("base_hours") is not None:
            item["base_hours"] = self._check_hours(float(fields["base_hours"]), "已经练了多久", 0.0)
        if fields.get("replaces") is not None:
            item["replaces"] = parse_id_list(fields["replaces"])
        item["updated"] = _now_text()
        self._save()
        return item

    def set_status(self, item_id: str, status: str, when: str = "", note: str = "") -> dict:
        item = self.get(item_id)
        if item is None:
            raise ValueError(f"找不到在练的事 #{_strip_id(item_id)}")
        item["status"] = status
        if status == "done":
            item["completed_at"] = when or _now_text()
        else:
            item.pop("completed_at", None)
            item.pop("ability_id", None)
        if note:
            item["note"] = _clean(note, 80)
        item["updated"] = _now_text()
        self._save()
        return item

    def set_log(self, item: dict, log: dict) -> None:
        if item.get("log") != log:
            item["log"] = log
            self._save()

    def mark(self, item: dict, **fields) -> None:
        item.update(fields)
        self._save()

    def prune(self, today: str) -> int:
        first = _date(today)
        if first is None:
            return 0
        cutoff = first - datetime.timedelta(days=TRAINING_KEEP_DAYS)
        rows = self.items()
        kept = [x for x in rows if x.get("status") == "open" or (_date(str(x.get("completed_at") or x.get("updated") or "")[:10]) or first) >= cutoff]
        if len(kept) < len(rows):
            self._load()["items"] = kept
            self._save()
        return len(rows) - len(kept)
