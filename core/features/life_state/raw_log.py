"""原始消息副本：按自然日保存目标机器人的私聊消息（供记录员与主动消息读取）。"""

import datetime
import json
import time
import uuid
from collections import OrderedDict
from pathlib import Path

from astrbot.api import logger
from astrbot.core.platform.message_session import MessageSession
from astrbot.core.platform.message_type import MessageType

from ...common import history_io, timeutil
from ...common.bots import BotRegistry, platform_of
from ...common.text import clean_message, text_of, time_of
from .proactive import is_proactive_event

FOLDER_NAME = "raw_messages"
KEEP_DAYS = 2
KEEP_ALL = True
MAX_KEEP_DAYS = 7
DUP_SECONDS = 120
DAY_CACHE_MAX = 14
DEFAULT_TZ = "Asia/Shanghai"
ELSEWHERE_GAP_MINUTES = 30
ELSEWHERE_RECENT_MINUTES = 180
TURN_ID_KEY = "se_raw_turn_id"
SKIP_RECORDER_KEY = "se_skip_recorder"


def _same_msg(item: dict, role: str, umo: str, head: str, ts: float) -> bool:
    if not isinstance(item, dict) or item.get("role") != role or str(item.get("text") or "")[:60] != head:
        return False
    if item.get("umo") and str(item.get("umo")) != umo:
        return False
    try:
        return abs(float(item.get("ts") or 0) - ts) <= DUP_SECONDS
    except Exception:
        return False


class RawMessageLog:
    """按天滚动的原始消息副本。"""

    def __init__(self, context, cfg, data_dir: Path) -> None:
        self.context = context
        self.cfg = cfg
        self.bots = BotRegistry(cfg)
        self.folder = Path(data_dir) / FOLDER_NAME
        self._day_cache: OrderedDict[str, tuple[int, list[dict]]] = OrderedDict()
        self.keep_from_fn = None
        self.on_record = None

    @property
    def enabled(self) -> bool:
        return True

    def _tz(self):
        return timeutil.timezone(self.cfg, self.context, DEFAULT_TZ)

    def target_sessions(self) -> list[str]:
        return self.bots.target_sessions()

    def enabled_bots(self) -> list[str]:
        return self.bots.enabled_bots()

    def is_target(self, umo: str) -> bool:
        return self.bots.is_target(umo)

    def record(self, umo: str, role: str, text: str, when=None, src: str = "", interaction=None, *, turn: str = "", skip_recorder: bool = False) -> bool:
        if ":GroupMessage:" in str(umo or "") or role not in ("user", "assistant"):
            return False
        body = (text or "").strip()
        if not body or not self.is_target(umo):
            return False
        moment = when or datetime.datetime.now(self._tz())
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=self._tz())
        day = moment.strftime("%Y-%m-%d")
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self.folder / f"{day}.jsonl"
            if self._has_close(path, role, str(umo), body, moment.timestamp()):
                return False
            item = {"date": day, "time": moment.strftime("%H:%M"), "ts": moment.timestamp(), "role": role, "text": body, "umo": str(umo)}
            if src:
                item["src"] = str(src)
            if isinstance(interaction, dict) and interaction:
                item["interaction"] = dict(interaction)
            if turn:
                item["turn"] = str(turn)
            if skip_recorder:
                item["skip_recorder"] = True
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")
            self._day_cache.pop(day, None)
            self.cleanup()
            if self.on_record is not None and not skip_recorder:
                try:
                    self.on_record(item)
                except Exception:
                    logger.warning("[super_enhance/life] on_record 回调异常", exc_info=True)
            return True
        except Exception as e:
            logger.error("[super_enhance/raw_log] 写入失败：%s", e)
            return False

    def mark_turn_skip_recorder(self, umo: str, turn: str, when=None) -> int:
        """把同会话、同轮已写入的原始消息原地标为 skip_recorder=True，使记录员整轮跳过。"""
        target_umo, target_turn = str(umo or "").strip(), str(turn or "").strip()
        if not target_umo or not target_turn or not self.is_target(target_umo):
            return 0
        moment = when or datetime.datetime.now(self._tz())
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=self._tz())
        days = (moment.date().isoformat(), (moment.date() - datetime.timedelta(days=1)).isoformat())
        marked = 0
        for day in days:
            path = self.folder / f"{day}.jsonl"
            if not path.exists():
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except Exception as e:
                logger.error("[super_enhance/raw_log] 读取 %s 失败：%s", path.name, e)
                continue
            out, changed = [], False
            for line in lines:
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    out.append(line)
                    continue
                if isinstance(obj, dict) and str(obj.get("umo") or "") == target_umo and str(obj.get("turn") or "") == target_turn:
                    if not obj.get("skip_recorder"):
                        obj["skip_recorder"] = True
                        marked += 1
                        changed = True
                out.append(json.dumps(obj, ensure_ascii=False))
            if changed:
                try:
                    path.write_text(("\n".join(out) + "\n") if out else "", encoding="utf-8")
                    self._day_cache.pop(day, None)
                except Exception as e:
                    logger.error("[super_enhance/raw_log] 写回 %s 失败：%s", path.name, e)
        return marked

    @staticmethod
    def _has_close(path: Path, role: str, umo: str, text: str, ts: float) -> bool:
        if not path.exists():
            return False
        head = text[:60]
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except Exception:
                    continue
                if _same_msg(item, role, umo, head, ts):
                    return True
        except Exception:
            return False
        return False

    def forget(self, umo: str, role: str, text: str, when) -> int:
        body = (text or "").strip()
        if not body or when is None:
            return 0
        if when.tzinfo is None:
            when = when.replace(tzinfo=self._tz())
        path = self.folder / f"{when.strftime('%Y-%m-%d')}.jsonl"
        if not path.exists():
            return 0
        head, ts = body[:60], when.timestamp()
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except Exception as e:
            logger.error("[super_enhance/raw_log] 读取 %s 失败：%s", path.name, e)
            return 0
        kept, removed = [], 0
        for line in lines:
            try:
                item = json.loads(line) if line.strip() else None
            except Exception:
                item = None
            if item is not None and _same_msg(item, role, str(umo), head, ts):
                removed += 1
                continue
            kept.append(line)
        if removed:
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text("".join(line + "\n" for line in kept), encoding="utf-8")
            tmp.replace(path)
            self._day_cache.pop(path.stem, None)
        return removed

    def cleanup(self) -> None:
        if KEEP_ALL or not self.folder.exists():
            return
        try:
            today = datetime.datetime.now(self._tz()).date()
            keep = {(today - datetime.timedelta(days=i)).isoformat() for i in range(KEEP_DAYS)}
            old = [p for p in self.folder.glob("*.jsonl") if p.stem not in keep]
            if not old:
                return
            need = ""
            if self.keep_from_fn is not None:
                try:
                    need = str(self.keep_from_fn() or "")
                except Exception:
                    pass
            floor = (today - datetime.timedelta(days=MAX_KEEP_DAYS - 1)).isoformat()
            for p in old:
                if need and p.stem >= need and p.stem >= floor:
                    continue
                p.unlink()
                self._day_cache.pop(p.stem, None)
        except Exception as e:
            logger.warning("[super_enhance/raw_log] 清理旧文件失败：%s", e)

    def read_day(self, date_text: str) -> list[dict]:
        key = str(date_text)
        path = self.folder / f"{key}.jsonl"
        if not path.exists():
            self._day_cache.pop(key, None)
            return []
        try:
            ver = path.stat().st_mtime_ns
        except Exception:
            ver = 0
        cached = self._day_cache.get(key)
        if cached is not None and cached[0] == ver:
            self._day_cache.move_to_end(key)
            return list(cached[1])
        items: list[dict] = []
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        items.append(obj)
                except Exception:
                    continue
        except Exception as e:
            logger.error("[super_enhance/raw_log] 读取 %s 失败：%s", key, e)
            return []
        items.sort(key=lambda x: x.get("ts") or 0)
        self._day_cache[key] = (ver, items)
        self._day_cache.move_to_end(key)
        while len(self._day_cache) > DAY_CACHE_MAX:
            self._day_cache.popitem(last=False)
        return list(items)

    async def backfill(self) -> int:
        total = 0
        for umo in self.target_sessions():
            try:
                total += await self._backfill_one(umo)
            except Exception as e:
                logger.warning("[super_enhance/raw_log] 回补 %s 失败：%s", umo, e)
        if total:
            logger.info("[super_enhance/raw_log] 启动回补 %d 条原始消息", total)
        self.cleanup()
        return total

    async def _backfill_one(self, umo: str) -> int:
        conv_mgr = getattr(self.context, "conversation_manager", None)
        if conv_mgr is None:
            return 0
        _, conv, history = await history_io.load(conv_mgr, umo)
        if conv is None:
            return 0
        count = 0
        for msg in history:
            role = msg.get("role") if isinstance(msg, dict) else None
            if role not in ("user", "assistant"):
                continue
            raw = text_of(msg)
            when = time_of(raw)
            body = clean_message(role, raw) if when is not None else ""
            if body and self.record(umo, role, body, when):
                count += 1
        return count


def _touch(service, umo: str) -> None:
    if umo and ":GroupMessage:" not in str(umo):
        service._activity[str(umo)] = time.time()


def recent_messages(service, umo: str) -> list[dict]:
    today = service._now().date()
    items = [
        it for day in (today - datetime.timedelta(days=1), today)
        for it in service.raw_log.read_day(day.isoformat())
        if str(it.get("umo") or "") == str(umo)
    ]
    items.sort(key=lambda x: x.get("ts") or 0)
    return items


def last_activity(service, umo: str) -> float:
    best, now = service._activity.get(str(umo), 0.0), time.time()
    for it in recent_messages(service, umo):
        try:
            ts = float(it.get("ts") or 0.0)
        except Exception:
            continue
        if ts <= now + 120:
            best = max(best, ts)
    return best


def master_chats_elsewhere(service, bot: str, now: datetime.datetime) -> list[tuple[str, float, float]]:
    now_ts, out = now.timestamp(), []
    for umo in service.raw_log.target_sessions():
        other = platform_of(umo)
        if not other or other == platform_of(bot):
            continue
        said = []
        for it in recent_messages(service, umo):
            try:
                ts = float(it.get("ts") or 0.0)
            except Exception:
                continue
            if it.get("role") == "user" and 0 < ts <= now_ts:
                said.append(ts)
        if not said:
            continue
        last = first = said[-1]
        for ts in reversed(said[:-1]):
            if first - ts > ELSEWHERE_GAP_MINUTES * 60:
                break
            first = ts
        if now_ts - last <= ELSEWHERE_RECENT_MINUTES * 60:
            out = [x for x in out if x[0] != other or x[2] > last]
            if not any(x[0] == other for x in out):
                out.append((other, first, last))
    return out


def _turn_id(event) -> str:
    if event is None or not hasattr(event, "get_extra"):
        return ""
    tid = str(event.get_extra(TURN_ID_KEY) or "").strip()
    if not tid and hasattr(event, "set_extra"):
        tid = uuid.uuid4().hex[:12]
        event.set_extra(TURN_ID_KEY, tid)
    return tid


def _is_skip_recorder(event) -> bool:
    return bool(event is not None and hasattr(event, "get_extra") and event.get_extra(SKIP_RECORDER_KEY))


def mark_turn_skip_recorder(service, event) -> int:
    """标记本轮调用了画面呈现/发图工具，整轮消息（含本轮已写入的前置消息）对记录员屏蔽。"""
    if event is None:
        return 0
    if hasattr(event, "set_extra"):
        event.set_extra(SKIP_RECORDER_KEY, True)
    tid = _turn_id(event)
    umo = str(getattr(event, "unified_msg_origin", "") or "")
    if service is None or not getattr(service, "raw_log", None) or not umo or not tid:
        return 0
    try:
        return service.raw_log.mark_turn_skip_recorder(umo, tid, when=service._now())
    except Exception:
        logger.debug("[super_enhance/life] 标记生图轮屏蔽记录员失败", exc_info=True)
        return 0


def record_incoming(service, event) -> None:
    _touch(service, getattr(event, "unified_msg_origin", ""))
    try:
        service.raw_log.record(
            str(getattr(event, "unified_msg_origin", "") or ""),
            "user",
            (event.get_message_str() or "").strip(),
            when=service._now(),
            turn=_turn_id(event),
            skip_recorder=_is_skip_recorder(event),
        )
    except Exception:
        logger.debug("[super_enhance/life] 记录用户消息失败", exc_info=True)


def record_reply(service, event) -> None:
    try:
        result = event.get_result()
    except Exception:
        result = None
    if result is None:
        return
    texts = [c.text.strip() for c in (getattr(result, "chain", None) or ()) if isinstance(getattr(c, "text", None), str) and c.text.strip()]
    if not texts:
        return
    _touch(service, getattr(event, "unified_msg_origin", ""))
    try:
        service.raw_log.record(
            event.unified_msg_origin,
            "assistant",
            "\n".join(texts),
            when=service._now(),
            turn=_turn_id(event),
            skip_recorder=_is_skip_recorder(event),
        )
    except Exception:
        logger.debug("[super_enhance/life] 记录回复失败", exc_info=True)


def record_tool_message(service, event, tool, tool_args, tool_result=None) -> None:
    if getattr(tool, "name", "") != "send_message_to_user":
        return
    if getattr(tool_result, "isError", False) or (isinstance(tool_result, dict) and tool_result.get("isError")):
        return
    content = (tool_result.get("content", []) if isinstance(tool_result, dict) else getattr(tool_result, "content", [])) or ()
    res_txt = tool_result if isinstance(tool_result, str) else "\n".join(str(p.get("text", "") if isinstance(p, dict) else getattr(p, "text", "")) for p in content)
    if "Message sent to session " not in str(res_txt):
        return
    args = tool_args or {}
    msgs = args.get("messages")
    texts = [str(it.get("text") or "").strip() for it in msgs if isinstance(it, dict) and str(it.get("text") or "").strip()] if isinstance(msgs, list) else []
    if not texts:
        return
    event_umo = str(getattr(event, "unified_msg_origin", "") or "")
    umo = event_umo
    session = args.get("session")
    if isinstance(session, str) and session.strip():
        val = session.strip()
        if ":" in val:
            umo = val
        else:
            try:
                cur = MessageSession.from_str(umo)
                umo = str(MessageSession(platform_name=cur.platform_name, message_type=MessageType.FRIEND_MESSAGE, session_id=val))
            except Exception:
                pass
    _touch(service, umo)
    src = ""
    if is_proactive_event(event) and umo == event_umo:
        src = "proactive"
        service._proactive_sent[umo] = time.time()
    same_session = (umo == event_umo)
    try:
        q = (event.get_extra("cron_payload") or {}).get("se_question") or {}
        interaction = {"invitation_id": q["invitation_id"]} if isinstance(q, dict) and q.get("invitation_id") else None
        service.raw_log.record(
            umo,
            "assistant",
            "\n".join(texts),
            when=service._now(),
            src=src,
            interaction=interaction,
            turn=_turn_id(event) if same_session else "",
            skip_recorder=_is_skip_recorder(event) if same_session else False,
        )
    except Exception:
        logger.debug("[super_enhance/life] 记录主动消息失败", exc_info=True)
