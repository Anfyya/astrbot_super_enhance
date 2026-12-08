"""插件页面 API：上下文查看器（查看 / 编辑 / 删除模型真实上下文）。

页面文件在同插件的 ``pages/context/`` 下，由 AstrBot 官方「插件页面」机制加载。
所有读写都走 ``context.conversation_manager``，不直接动 sqlite，改完即时生效。
"""

from __future__ import annotations

import asyncio
import base64
import copy
import datetime
import hashlib
import inspect
import io
import json
import math
import random
import re
import time
from collections import OrderedDict
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from astrbot.api import logger

from .common import history_io, jsonio, live, text as text_utils
from .common.patching import PatchSet
from .common.text import clean_message, text_of, time_of
from .features.life_state import loop as life_loop

try:  # AstrBot 面板为插件页面提供的 quart 兼容层
    from quart import request  # type: ignore
except Exception:  # pragma: no cover - 理论上不会发生
    request = None  # type: ignore[assignment]

PLUGIN_NAME = "astrbot_plugin_super_enhance"
PAGE_API_PREFIX = f"/{PLUGIN_NAME}/ctx"

_ROUTE_SPECS = (
    ("settings", "settings_view", ("GET",), "设置：网页上的设置项（分组、说明、现值）"),
    ("settings/edit", "settings_edit", ("POST",), "设置：保存网页上的设置项"),
    ("pools", "pools_view", ("GET",), "插曲与消遣池：每条的权重、组、最近抽到"),
    ("pools/edit", "pools_edit", ("POST",), "插曲与消遣池：增删改、挪池子、恢复默认"),
    ("world", "world_view", ("GET",), "世界线：某天的条目 / 约束 / 打算 / 骨架 / 状态"),
    ("world/edit", "world_edit", ("POST",), "世界线：条目 / 约束 / 打算 / 骨架的增删改"),
    ("things", "things_view", ("GET",), "家里的吃的：此刻现算的每一件、每一步、新鲜度"),
    ("things/edit", "things_edit", ("POST",), "家里的吃的：加一件、加一步、改、作废（什么都不真删）"),
    ("world/run", "world_run", ("POST",), "世界线：手动跑一次记录员或幕间补写"),
    ("manual_send", "manual_send", ("POST",), "手动以 bot 身份发一条消息（运维）"),
    ("fire_proactive", "fire_proactive", ("POST",), "立刻发一条主动消息"),
    ("boot", "boot", ("GET",), "上下文页面：首屏一次取完"),
    ("side", "side_view", ("GET",), "上下文页面：侧栏那几项的小字（不打开那一页也显示个数）"),
    ("pulse", "pulse", ("GET",), "上下文页面：低成本轮询"),
    ("stream", "stream", ("GET",), "上下文页面：实时推送（SSE，写了数据就推一条）"),
    ("pic", "get_picture", ("GET",), "上下文页面：按需读取历史图片"),
    ("conversations", "list_conversations", ("GET",), "上下文页面：会话列表"),
    ("history", "get_history", ("GET",), "上下文页面：某个会话的历史"),
    ("delete", "delete_items", ("POST",), "上下文页面：删除历史条目"),
    ("edit", "edit_item", ("POST",), "上下文页面：编辑条目正文 / 思考链"),
    ("drawn", "edit_drawn", ("POST",), "上下文页面：她画的图换一张 / 删掉"),
    ("append", "append_item", ("POST",), "上下文页面：新增条目（消息 / toolcall）"),
    ("clear_think", "clear_think", ("POST",), "上下文页面：一键清空整段对话的思考链"),
    ("undo", "undo_last", ("POST",), "上下文页面：撤销上一次删除"),
    ("requests", "list_requests", ("GET",), "上下文页面：真实请求快照列表"),
    ("request_tools", "request_tools", ("GET",), "上下文页面：请求里的工具定义"),
    ("request", "get_request", ("GET",), "上下文页面：某一份真实请求快照"),
    ("ledger", "get_ledger", ("GET",), "上下文页面：能力清单 / 在练的事 / 约定"),
    ("ledger/edit", "edit_ledger", ("POST",), "上下文页面：编辑能力清单 / 约定"),
    ("money", "money_view", ("GET",), "上下文页面：船屋钱匣与账本流水"),
    ("money/edit", "money_edit", ("POST",), "上下文页面：手动调账 / 增删流水 / 管欠账"),
    ("heat", "heat_view", ("GET",), "上下文页面：家里热源分布、温区温度与燃料余量"),
    ("heat/action", "heat_action", ("POST",), "上下文页面：手动点火 / 添料续烧 / 提前熄火（实扣库存）"),
    ("master_mood", "master_mood_api", ("GET", "POST"), "上下文页面：主人情绪状态查看与手调"),
)

_MAX_BACKUP_FILES = 30
_PIC_CACHE_MAX = 200
_SAFE_CID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_BACKUP_STAMP_RE = re.compile(r"^(\d{8}-\d{6})(?:_(\d{3,6}))?(?:_(\d+))?$")
# 实时推送：没动静时隔这么久发一条心跳（网页按它判断连接还活着）。EdgeOne 空闲约 15 秒就掐断，8 秒更稳
LIVE_PING_SECONDS = 8
# 一批写入（记录员一次会存好几份文件）攒这么久合成一条再推
LIVE_BATCH_SECONDS = 0.3
# AstrBot 数据库里写会话的方法：包一层，写完喊一声
_CONV_WRITES = ("create_conversation", "update_conversation", "delete_conversation", "delete_conversations_by_user_id")
# 她画的图在网页上的取图编号：drawn:img2（ctx/pic 按这个现取小图）
DRAWN_PIC_PREFIX = "drawn:"
_POOL_SIMS = 400  # 插曲与消遣页：「明天抽中」按这么多次模拟算
_DEFAULT_PAGE_SIZE = 200
# 网页给消息放的图：不超过这么大、最长边也不超过 _IMAGE_SIDE 的原样存，不然缩成最长边 _IMAGE_SIDE 的 JPEG
_IMAGE_SIDE = 1280
_IMAGE_KEEP_BYTES = 400 * 1024
_IMAGES_PER_ITEM = 8
_DATA_URI_RE = re.compile(r"^data:(image/[\w.+-]+);base64,([A-Za-z0-9+/=\s]+)$")
# AstrBot 存主人发的图时顺带写的一段字（「[Image 1: original path …]」）；网页改了这条的图就去掉，对不上了
_IMAGE_NOTE_RE = re.compile(r"^\s*\[Image \d+: original path [^\]]*\]\s*$")

def _ok(data: Any = None) -> dict[str, Any]:
    return {"status": "ok", "data": data}


def _err(message: Any) -> dict[str, Any]:
    return {"status": "error", "message": str(message)}


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _validate_iso_date(value: Any) -> str:
    """严格校验 YYYY-MM-DD 格式日期，防止路径穿越或非标准日期。"""
    text = str(value or "").strip()
    if len(text) != 10 or text[4:5] != "-" or text[7:8] != "-":
        raise ValueError("日期格式必须为 YYYY-MM-DD：%s" % text)
    try:
        parsed = datetime.date.fromisoformat(text)
    except Exception:
        raise ValueError("日期不合法：%s" % text)
    if parsed.isoformat() != text:
        raise ValueError("日期格式必须为 YYYY-MM-DD：%s" % text)
    return text


def _validate_safe_cid(cid: Any) -> str:
    """校验会话 cid 仅包含安全文件名字符，拒绝路径分隔符、.. 与通配符。"""
    text = str(cid or "").strip()
    if not text or ".." in text or not _SAFE_CID_RE.fullmatch(text):
        raise ValueError("cid 格式非法")
    return text


def _call_with_optional_kwargs(fn, *args, **kwargs):
    """按目标函数签名安全传入可选关键字参数（如 world / now），兼容新旧签名。"""
    try:
        sig = inspect.signature(fn)
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
        if not has_varkw:
            kwargs = {k: v for k, v in kwargs.items() if k in sig.parameters}
    except (TypeError, ValueError):
        pass
    return fn(*args, **kwargs)


def _history_of(raw: Any) -> list[dict]:
    """把 conv.history（字符串或列表）统一成 list[dict]。"""
    return history_io.history_of(raw)


def _text_parts(item: dict) -> tuple[list[str], list[str], int]:
    """返回 (正文段落, 思考链段落, 图片数量)。"""
    texts: list[str] = []
    thinks: list[str] = []
    images = 0
    content = item.get("content")
    if isinstance(content, str):
        if content:
            texts.append(content)
    elif isinstance(content, list):
        for part in content:
            if not isinstance(part, dict):
                if part is not None:
                    texts.append(str(part))
                continue
            ptype = str(part.get("type") or "text").lower()
            if ptype in ("text", "plain"):
                value = part.get("text")
                if isinstance(value, str) and value:
                    texts.append(value)
            elif ptype in ("think", "thinking", "reasoning"):
                value = part.get("think") or part.get("text") or part.get("reasoning")
                if isinstance(value, str) and value:
                    thinks.append(value)
            elif ptype in ("image_url", "image"):
                images += 1
    if isinstance(item.get("reasoning_content"), str) and item["reasoning_content"]:
        thinks.append(item["reasoning_content"])
    return texts, thinks, images


def _picture_id(url: str) -> str:
    """一张图的编号：按内容算，同一张图换个时候算还是这个号（重启后也认得回来）。"""
    return "pic_" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:20]


def _item_sig(item: Any) -> str:
    """一条历史的签名（网页拿它认最后一条变没变）。"""
    return hashlib.sha1(json.dumps(item, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _last_sig(history: list) -> str:
    return _item_sig(history[-1]) if history else ""


def _mtime_ns(path: Path) -> int:
    """文件改动时间（纳秒），拿不到就 0：网页缓存和轮询按它认数据文件变没变。"""
    try:
        return path.stat().st_mtime_ns
    except Exception:
        return 0


def _pictures(item: dict) -> list[str]:
    """这条里存着的图（AstrBot 存在历史里的 data URI），网页直接拿来显示。"""
    out = []
    content = item.get("content")
    for part in content if isinstance(content, list) else []:
        if isinstance(part, dict) and str(part.get("type") or "").lower() == "image_url":
            image = part.get("image_url")
            url = image.get("url") if isinstance(image, dict) else image
            if isinstance(url, str) and url.startswith("data:image/"):
                out.append(url)
    return out


def _shrink_image(url: str) -> str | None:
    """网页传上来的一张图：只认 data:image/…;base64；不大就原样，太大缩成最长边 _IMAGE_SIDE 的 JPEG。认不出就 None。"""
    match = _DATA_URI_RE.match(str(url or ""))
    if not match:
        return None
    try:
        data = base64.b64decode(re.sub(r"\s+", "", match.group(2)))
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        return None
    mime = match.group(1).lower()
    if len(data) <= _IMAGE_KEEP_BYTES and max(img.size) <= _IMAGE_SIDE and mime in ("image/jpeg", "image/png", "image/webp"):
        return "data:%s;base64,%s" % (mime, base64.b64encode(data).decode())
    img = img.convert("RGB")
    img.thumbnail((_IMAGE_SIDE, _IMAGE_SIDE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()


def _apply_images(item: dict, images: list[str]) -> bool:
    """把这条的图换成 images（按先后）：正文、思考、时间戳不动，图放在最后；图有变动时去掉 AstrBot 那段「[Image N: …]」。"""
    if _pictures(item) == images:
        return False
    content = item.get("content")
    if content is None:
        parts = []
    elif isinstance(content, str):
        parts = [{"type": "text", "text": content}] if content else []
    elif isinstance(content, list):
        parts = [
            part for part in content
            if not (isinstance(part, dict) and str(part.get("type") or "").lower() in ("image_url", "image"))
            and not (isinstance(part, dict) and str(part.get("type") or "text").lower() in ("text", "plain")
                     and _IMAGE_NOTE_RE.match(str(part.get("text") or "")))
        ]
    else:
        return False
    item["content"] = parts + [{"type": "image_url", "image_url": {"url": url}} for url in images] or [{"type": "text", "text": ""}]
    return True


def _stamp_of(text: str) -> str:
    stamp = text_utils.compact_stamp(text)
    if stamp:
        return stamp
    hit = text_utils.PRE_STAMP_PARTS_RE.match(str(text or ""))
    return "%s-%s %s:%s" % hit.groups() if hit else ""


def _estimate_tokens(history: list[dict]) -> int:
    """与 /compact、/usage 同一套估算口径，只统计正文+思考链。"""
    chunks: list[str] = []
    for item in history:
        texts, thinks, _ = _text_parts(item)
        chunks.extend(texts)
        chunks.extend(thinks)
        calls = item.get("tool_calls")
        if calls:
            try:
                chunks.append(json.dumps(calls, ensure_ascii=False))
            except Exception:
                chunks.append(str(calls))
    try:
        from astrbot.core.agent.context.token_counter import EstimateTokenCounter

        counter = EstimateTokenCounter()
        return sum(counter._estimate_tokens(chunk) for chunk in chunks)  # noqa: SLF001
    except Exception:
        return sum(max(1, len(chunk) // 2) for chunk in chunks)


def _prune_orphans(history: list[dict]) -> tuple[int, list[dict]]:
    """清理悬空的 tool 调用/结果，避免删完以后上游报错。

    返回 (额外丢弃的条目数, 新历史)。
    """
    dropped = 0
    call_ids: set[str] = set()
    for item in history:
        for call in item.get("tool_calls") or []:
            if isinstance(call, dict) and call.get("id"):
                call_ids.add(str(call["id"]))

    step1: list[dict] = []
    for item in history:
        if str(item.get("role") or "") == "tool":
            tool_id = str(item.get("tool_call_id") or "")
            if tool_id and tool_id not in call_ids:
                dropped += 1
                continue
        step1.append(item)

    result_ids = {
        str(item.get("tool_call_id"))
        for item in step1
        if str(item.get("role") or "") == "tool" and item.get("tool_call_id")
    }
    out: list[dict] = []
    for item in step1:
        calls = item.get("tool_calls")
        if isinstance(calls, list) and calls:
            kept = [
                call
                for call in calls
                if isinstance(call, dict)
                and (not call.get("id") or str(call["id"]) in result_ids)
            ]
            if len(kept) != len(calls):
                dropped += len(calls) - len(kept)
                new_item = dict(item)
                if kept:
                    new_item["tool_calls"] = kept
                else:
                    new_item.pop("tool_calls", None)
                    texts, thinks, _ = _text_parts(new_item)
                    if not texts and not thinks:
                        dropped += 1
                        continue
                out.append(new_item)
                continue
        out.append(item)
    return dropped, out


def _apply_text(item: dict, new_text: str) -> bool:
    """替换条目正文（保留 think / 图片 / tool_calls）。"""
    content = item.get("content")
    if content is None:
        item["content"] = [{"type": "text", "text": new_text}]
        return True
    if isinstance(content, str):
        item["content"] = new_text
        return True
    if isinstance(content, list):
        rebuilt: list[Any] = []
        placed = False
        for part in content:
            if isinstance(part, dict) and str(part.get("type") or "").lower() in (
                "text",
                "plain",
            ):
                if not placed:
                    rebuilt.append({"type": "text", "text": new_text})
                    placed = True
                continue
            rebuilt.append(part)
        if not placed:
            rebuilt.insert(0, {"type": "text", "text": new_text})
        item["content"] = rebuilt
        return True
    return False


_THINK_TYPES = ("think", "thinking", "reasoning")


def _think_key(part: dict) -> str:
    for key in ("think", "reasoning", "text"):
        if key in part:
            return key
    return "think"


def _apply_think(item: dict, new_think: str) -> bool:
    """替换条目思考链（留空 = 删掉思考链）。

    改了就丢掉那份 ``encrypted``：它是旧思考的服务商签名，留着会**盖过**刚写的文字
    （Responses 接口优先用签名，明文只是兜底）。丢掉之后 deepseek 这类模型会按明文
    重新当成 reasoning 发出去，别的模型则直接不带这段思考。
    """
    changed = False
    content = item.get("content")
    if isinstance(content, list):
        rebuilt: list[Any] = []
        placed = False
        found = False
        for part in content:
            if isinstance(part, dict) and str(part.get("type") or "").lower() in _THINK_TYPES:
                found = True
                if placed:  # 多余的 think 片段合并掉
                    changed = True
                    continue
                placed = True
                key = _think_key(part)
                current = str(part.get(key) or "")
                if not new_think:  # 清空 = 删掉这段思考
                    changed = True
                    continue
                if current == new_think:
                    # 一个字没改：原样留着（**签名也留着**，别白丢）
                    rebuilt.append(part)
                    continue
                rebuilt.append({"type": part.get("type") or "think", key: new_think})
                changed = True
                continue
            rebuilt.append(part)
        if not found and new_think:
            # 原本没有思考链，现在是给这条补一段
            rebuilt.insert(0, {"type": "think", "think": new_think})
            changed = True
        if changed:
            item["content"] = rebuilt
    elif isinstance(content, (str, type(None))) and new_think and not isinstance(item.get("reasoning_content"), str):
        parts: list[Any] = [{"type": "think", "think": new_think}]
        if isinstance(content, str):
            parts.append({"type": "text", "text": content})
        item["content"] = parts
        changed = True
    if isinstance(item.get("reasoning_content"), str):
        if item.get("reasoning_content") != new_think:
            item["reasoning_content"] = new_think
            changed = True
    return changed


def _new_tool_call_id() -> str:
    return "call_ui_%d_%d" % (int(time.time()), random.randint(1000, 9999))


def _open_tool_calls(history: list[dict]) -> list[dict]:
    """还没配到 tool 回包的 tool_call（顺序按出现先后）。"""
    pending: dict[str, str] = {}
    for item in history:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        if role == "assistant":
            for call in item.get("tool_calls") or []:
                if isinstance(call, dict) and call.get("id"):
                    fn = call.get("function") or {}
                    pending[str(call["id"])] = str(fn.get("name") or "")
        elif role == "tool":
            pending.pop(str(item.get("tool_call_id") or ""), None)
    return [{"id": key, "name": value} for key, value in pending.items()]


class ContextPageApi:
    """面板「上下文」页面用的后端接口。"""

    def __init__(self, plugin) -> None:
        self.plugin = plugin
        self.context = plugin.context
        self.data_dir = self._resolve_data_dir()
        self.backup_dir = self.data_dir / "context_backups"
        self._pic_cache: OrderedDict[str, str] = OrderedDict()
        self._pulse_cache = {}
        self._token_cache = {}
        self._pool_cache: tuple[Any, dict] | None = None
        self._pool_lock = asyncio.Lock()
        self._things_cache: tuple[Any, dict] | None = None
        self._things_lock = asyncio.Lock()
        self._world_cache: OrderedDict[str, tuple[Any, dict]] = OrderedDict()
        self._heat_cache: tuple[Any, dict] | None = None
        self._heat_lock = asyncio.Lock()
        self._side_cache: tuple[Any, dict] | None = None
        self._money_cache: tuple[Any, dict] | None = None
        self._req_cache: OrderedDict[str, dict] = OrderedDict()
        self._req_tools_cache: OrderedDict[str, list] = OrderedDict()
        self._sched_job: dict[str, Any] | None = None
        self._runs: dict[str, asyncio.Task] = {}
        self._live_patches = PatchSet()

    def _ensure_lock(self, attr: str) -> asyncio.Lock:
        lock = getattr(self, attr, None)
        if lock is None:
            lock = asyncio.Lock()
            setattr(self, attr, lock)
        return lock

    def _invalidate_view_caches(self, *names: str) -> None:
        for name in names:
            if name == "world":
                wc = getattr(self, "_world_cache", None)
                if isinstance(wc, dict):
                    wc.clear()
            elif name == "things":
                self._things_cache = None
            elif name == "heat":
                self._heat_cache = None
            elif name == "side":
                self._side_cache = None
            elif name == "money":
                self._money_cache = None
            elif name == "pools":
                self._pool_cache = None

    # ------------------------------------------------------------------ 基础
    @staticmethod
    def _resolve_data_dir() -> Path:
        try:
            from astrbot.core.star.star_tools import StarTools

            return Path(StarTools.get_data_dir(PLUGIN_NAME))
        except Exception:
            return Path("data") / PLUGIN_NAME

    def _ensure_pic_cache(self) -> OrderedDict[str, str]:
        cache = getattr(self, "_pic_cache", None)
        if not isinstance(cache, OrderedDict):
            cache = OrderedDict(cache.items() if isinstance(cache, dict) else ())
            while len(cache) > _PIC_CACHE_MAX:
                cache.popitem(last=False)
            self._pic_cache = cache
        return cache

    def _picture_refs(self, urls: list[str]) -> list[dict]:
        cache = self._ensure_pic_cache()
        out = []
        for url in urls:
            text = str(url or "")
            if not text:
                continue
            pic_id = _picture_id(text)
            cache[pic_id] = text
            cache.move_to_end(pic_id)
            while len(cache) > _PIC_CACHE_MAX:
                cache.popitem(last=False)
            mime = "image/*"
            if text.startswith("data:") and ";" in text:
                mime = text[5:text.index(";")]
            out.append({"id": pic_id, "type": mime, "size": len(text)})
        return out

    async def get_picture(self):
        args = request.args if request is not None else {}
        pic_id = str(args.get("id") or "").strip()
        cache = self._ensure_pic_cache()
        url = cache.get(pic_id, "")
        if url:
            cache.move_to_end(pic_id)
        if not url and pic_id.startswith(DRAWN_PIC_PREFIX):
            # 她画的图：按编号现取存着的小图（不进缓存，换过图下次取的就是新的）
            drawer = getattr(self.plugin, "image_gen", None)
            image_id = pic_id[len(DRAWN_PIC_PREFIX):]
            if drawer is not None and not drawer.is_deleted(image_id):
                url = drawer.view_uri(image_id) or ""
        if not url:
            return _err("图片不存在，刷新页面后重试")
        return _ok({"id": pic_id, "url": url})

    @property
    def manager(self):
        return self.context.conversation_manager

    def _conversation_stats(self, conv, history: list[dict]) -> dict[str, int]:
        """按会话 ``updated_at`` 缓存网页用的字数与 token 估算。

        页面列表和第一页历史会同时用到这组数；历史没变就不该把整段再扫一遍。
        ``__new__`` 构造的旧测试没有走到 ``__init__``，所以这里兼容懒初始化。
        """
        if not hasattr(self, "_token_cache"):
            self._token_cache = {}
        cid = str(getattr(conv, "cid", "") or "")
        key = (_as_int(getattr(conv, "updated_at", 0)), _as_int(getattr(conv, "token_usage", 0)), len(history))
        cached = self._token_cache.get(cid)
        if cached is not None and cached[0] == key:
            return cached[1]
        texts_chars = 0
        thinks_chars = 0
        for item in history:
            texts, thinks, _ = _text_parts(item)
            texts_chars += sum(len(text) for text in texts)
            thinks_chars += sum(len(think) for think in thinks)
        stats = {
            "text_chars": texts_chars,
            "think_chars": thinks_chars,
            "estimate_tokens": _estimate_tokens(history),
        }
        self._token_cache[cid] = (key, stats)
        return stats

    def _list_stats(self, conv) -> tuple[int, dict[str, int]]:
        """会话列表里一个会话的（条数, 字数与 token 估算）。

        历史原文（JSON 字符串）跟上次一字不差、updated_at / token_usage 也没变，就用上次解析出的结果，
        不再整段 json 解析：原文一样解析出来就一样，条数和统计都不会变，所以 _conversation_stats
        的缓存键（updated_at、token_usage、条数）照旧成立。认「一字不差」用长度 + 字符串哈希；
        原文不是字符串、或者对不上，就照原来的样子解析再算。
        """
        if not hasattr(self, "_list_cache"):
            self._list_cache = {}
        raw = getattr(conv, "history", None)
        cid = str(getattr(conv, "cid", "") or "")
        mark = None
        if isinstance(raw, str):
            mark = (len(raw), hash(raw), _as_int(getattr(conv, "updated_at", 0)), _as_int(getattr(conv, "token_usage", 0)))
            cached = self._list_cache.get(cid)
            if cached is not None and cached[0] == mark:
                return cached[1], cached[2]
        history = _history_of(raw)
        stats = self._conversation_stats(conv, history)
        if mark is not None:
            self._list_cache[cid] = (mark, len(history), stats)
        return len(history), stats

    # ---------- 世界线 ----------

    @staticmethod
    def _world_label(life, who: str) -> str:
        if str(who) == "master":
            return "主人"
        try:
            return life.bots.label_for(who) or str(who)
        except Exception:
            return str(who)

    async def world_view(self):
        """世界线：某天的条目 + 约束 + 打算 + 骨架 + 运行状态。"""
        from .features.life_state.world import doing_text, real_stop

        try:
            date_text = ""
            if request is not None:
                date_text = str(request.args.get("date") or "").strip()
            life = self.plugin.life
            world = life.world
            if not date_text:
                date_text = life._today()
            date_text = _validate_iso_date(date_text)
            now = life._now().replace(tzinfo=None)
            running = sorted(what for what, task in self._runs.items() if not task.done())
            store = getattr(life, "things", None)
            companion = getattr(life, "companionship", None)
            world_rev = world.revision() if hasattr(world, "revision") else 0
            comp_path = getattr(companion, "path", None) if companion is not None else None
            wkey = (
                date_text,
                life._today(),
                now.strftime("%Y-%m-%d %H:%M"),
                world_rev,
                _mtime_ns(world.root / "world_state.json") if hasattr(world, "root") else 0,
                _mtime_ns(store.path) if (store is not None and hasattr(store, "path")) else 0,
                _mtime_ns(life.data_dir / "daily_seeds.json"),
                _mtime_ns(life.data_dir / "step_notes.json"),
                _mtime_ns(life.data_dir / "step_thoughts.json"),
                _mtime_ns(Path(comp_path)) if comp_path else 0,
                tuple(running),
            )
            wcache = getattr(self, "_world_cache", None)
            if not isinstance(wcache, OrderedDict):
                wcache = OrderedDict()
                self._world_cache = wcache
            hit = wcache.get(date_text)
            if hit is not None and hit[0] == wkey:
                wcache.move_to_end(date_text)
                payload = dict(hit[1])
                payload["now"] = now.strftime("%Y-%m-%d %H:%M:%S")
                return _ok(payload)

            base = datetime.date.fromisoformat(date_text)
            days = []
            for offset in (0,):
                day = (base - datetime.timedelta(days=offset)).isoformat()
                rows = []
                for item in world.entries(day, ""):
                    row = dict(item)
                    row["who_label"] = self._world_label(life, item.get("who"))
                    # 给模型看的那句（停下的段写成「做到……先放下了，因为……（结果：……）」），网页照它显示
                    row["doing_shown"] = doing_text(item)
                    row["stop_shown"] = real_stop(item)
                    rows.append(row)
                days.append({"date": day, "entries": rows})
            constraints = []
            # 已解除的也给：网页把它们收进「已解除的 N 条」
            for item in world.constraints(active_only=False):
                row = dict(item)
                row["who_label"] = self._world_label(life, item.get("who"))
                constraints.append(row)
            bots = life.enabled_bots()
            # 记录员每个会话处理到哪条消息了（本地时间）
            cursors = {}
            for umo, cur in (world._load_state().get("cursors") or {}).items():
                try:
                    cursors[umo] = datetime.datetime.fromtimestamp(
                        float(cur.get("ts") or 0), life.timezone
                    ).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    cursors[umo] = ""
            dates = sorted(
                (p.stem for p in world.dir.glob("*.json")), reverse=True
            ) if world.dir.exists() else []
            try:
                next_step = life.life_step.next_due(now)
            except Exception:
                next_step = None
            current = {}
            for bot in bots:
                cur = world.current(bot, now)
                if cur is not None:
                    current[bot] = str(cur.get("id") or "")
            # 段里标的吃的（补写写的 things）：编号 → 名字，网页上显示成「用掉一部分 w3 嫩豆腐」
            thing_names = {}
            if store is not None:
                try:
                    # 此刻现算的（存下来的 + 世界线里做完的段标的）、另发编号认成已有那件的、往后的段要做出来的
                    shelf = await asyncio.to_thread(store.view, now)
                    thing_names = {key: str(item.get("name") or "") for key, item in shelf.items()}
                    for old_id, real in shelf.alias.items():
                        if real in thing_names:
                            thing_names[old_id] = thing_names[real]
                    for row in store.future(now):
                        thing_names.setdefault(row["id"], str(row["step"].get("name") or ""))
                except Exception:
                    logger.warning("[super_enhance/ctx] 世界线页算吃的名字失败", exc_info=True)
                try:
                    # 上面没算到的（比如已经用完的）再从存下来的那份补名字，不覆盖
                    for thing in store._load().get("items") or []:
                        if thing.get("id") and not thing_names.get(str(thing["id"])):
                            thing_names[str(thing["id"])] = str(thing.get("name") or "")
                except Exception:
                    logger.warning("[super_enhance/ctx] 读取存货名称失败", exc_info=True)
            for day in days:
                for row in day.get("entries") or []:
                    for step in row.get("things") or []:
                        key = str(step.get("id") or step.get("new") or "")
                        if key and step.get("name") and not thing_names.get(key):
                            thing_names[key] = str(step.get("name"))
            result = {
                "date": date_text,
                "today": life._today(),
                "now": now.strftime("%Y-%m-%d %H:%M:%S"),
                "thing_names": thing_names,
                "current": current,
                "dates": dates,
                "days": days,
                "constraints": constraints,
                "intentions": [
                    {**item, "who_label": self._world_label(life, item.get("who"))}
                    for item in world.intentions()
                ],
                "routine": world.all_routine(),
                # 这天 0 点抽的（起床时的心情、插曲、消遣、闲着时、意外、饭……），网页「这天抽的」照它显示
                "seed": self._day_seed(life, date_text),
                "step_notes": life.step_notes_text(),
                "step_thoughts": life.step_thoughts(),
                "day_plan": {bot: world.day_plan(bot, date_text) for bot in bots},
                "bots": [
                    {"key": bot, "label": self._world_label(life, bot)} for bot in bots
                ],
                "companionship": (
                    companion.safe("panel_view", life._now(), bots=bots, default=None)
                    if companion is not None
                    else None
                ) or {"scene": "", "notes": [], "decisions": [], "notices": []},
                "master_mood": self._master_mood_summary(life, life._now()),
                "status": {
                    "mode": "live",
                    "last_step": world.last_step(),
                    "next_step": next_step.strftime("%Y-%m-%d %H:%M") if next_step else "",
                    "last_step_attempt": world.last_step_attempt(),
                    "last_review": world.last_review(),
                    "cursors": cursors,
                    "errors": world.errors(),
                    "running": running,
                },
            }
            wcache[date_text] = (wkey, result)
            wcache.move_to_end(date_text)
            while len(wcache) > 8:
                wcache.popitem(last=False)
            return _ok(result)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取世界线失败", exc_info=True)
            return _err(exc)

    @staticmethod
    def _day_seed(life, date_text: str) -> dict:
        """这天 0 点抽的那份（daily_seeds.json）原样给，再加上按钟点算的天气（hourly，跟聊天、补写算的是同一份）。
        这天没抽过返回空。"""
        try:
            from .features.life_state import weather as weather_mod

            seeds = life.seed_log.load() or {}
            seed = seeds.get(date_text)
            if not isinstance(seed, dict):
                return {}
            out = dict(seed)
            known = sorted(k for k, v in seeds.items() if isinstance(v, dict) and v.get("weather"))

            def weather_of(day):
                older = [k for k in known if k <= day.isoformat()]
                return str(seeds[older[-1]]["weather"]) if older else "多云"

            home = str(life.cfg.get("world_home") or "").strip() or "穗织"
            start = datetime.datetime.fromisoformat(date_text)
            out["weather_day"] = weather_mod.split(seed.get("weather"))[1]
            out["hourly"] = [
                {"from": a.strftime("%H:%M"), "to": "24:00" if b.date() != start.date() else b.strftime("%H:%M"), "text": t}
                for a, b, t in weather_mod.segments(start, start + datetime.timedelta(days=1), weather_of, home)
            ]
            # V2：补充当天世界线实际已发生的框架活动与双人一起活动（实时现算，解决 V2 停写旧 twists 后右栏空白）
            try:
                from .features.life_state import variety as variety_mod
                from .features.life_state.world import is_event as _is_event, parse_time as _parse_time, real_stop as _real_stop
                world = getattr(life, "world", None)
                if world is not None:
                    fstore = getattr(life, "frame_store", None) or variety_mod.FrameStore(Path(life.data_dir) / "frames.json")
                    frames = fstore.load()
                    f_map, i_map, _ = variety_mod.index_frames(frames)
                    t2i = variety_mod.text_to_item_map(frames)
                    now_flat = life._now().replace(tzinfo=None)
                    is_today = date_text == now_flat.date().isoformat()
                    by_bot: dict[str, list[str]] = {}
                    tog_list: list[str] = []
                    seen_b: set[tuple[str, str]] = set()
                    seen_t: set[str] = set()
                    for e in (world.entries(date_text) or ()):
                        if not isinstance(e, dict) or _is_event(e) or _real_stop(e):
                            continue
                        who = str(e.get("who") or "")
                        if not who or who == "master":
                            continue
                        if is_today:
                            st_t = _parse_time(e.get("start"))
                            if st_t is not None and st_t > now_flat:
                                continue
                        orig = e.get("origin") if isinstance(e.get("origin"), dict) else {}
                        okind = str(orig.get("kind") or "")
                        if okind not in variety_mod.DRAWN_ORIGIN_KINDS:
                            continue
                        fid, iid = variety_mod._resolve_entry_frame_item(e, t2i)
                        fr_nm = str((f_map.get(fid) or {}).get("name") or "")
                        it_txt = str((i_map.get(iid) or {}).get("text") or orig.get("text") or "").strip()
                        if not it_txt:
                            continue
                        label_txt = f"【{fr_nm}】{it_txt}" if fr_nm else it_txt
                        if okind == "together":
                            if label_txt not in seen_t:
                                seen_t.add(label_txt)
                                tog_list.append(label_txt)
                        else:
                            if (who, label_txt) not in seen_b:
                                seen_b.add((who, label_txt))
                                by_bot.setdefault(who, []).append(label_txt)
                    if by_bot:
                        out["today_frames"] = by_bot
                    if tog_list:
                        out["today_together"] = tog_list
            except Exception:
                pass
            return out
        except Exception:
            logger.warning("[super_enhance/ctx] 世界线页读这天抽的失败", exc_info=True)
            return {}

    @staticmethod
    def _entry_things(life, raws, old) -> list:
        """网页给世界线一段的「家里的吃的」：交给 ThingStore.entry_steps 规整（发编号、对编号）；吃的没加载就原样留着原来的。"""
        store = getattr(life, "things", None)
        if store is None:
            return [dict(x) for x in old or [] if isinstance(x, dict)]
        return store.entry_steps(raws, old, life._now().replace(tzinfo=None))

    async def world_edit(self):
        """世界线：条目 / 约束 / 打算 / 骨架的增删改。"""
        try:
            body = await request.get_json() or {}
        except Exception:
            body = {}
        try:
            life = self.plugin.life
            world = life.world
            kind = str(body.get("kind") or "")
            action = str(body.get("action") or "add")
            raw_date = body.get("date")
            date_text = str(raw_date).strip() if raw_date is not None and str(raw_date).strip() != "" else life._today()
            try:
                date_text = _validate_iso_date(date_text)
            except ValueError as exc:
                return _err(exc)
            ok = False
            from .features.life_state.recorder import norm_time

            for key in ("start", "end"):
                if body.get(key):
                    body[key] = norm_time(body.get(key), date_text) or None
            if kind == "entry" and action != "delete" and body.get("start"):
                # 条目按开始时间所在的那天存
                date_text = str(body["start"])[:10] if action == "add" else date_text
                try:
                    date_text = _validate_iso_date(date_text)
                except ValueError as exc:
                    return _err(exc)
            if kind == "entry":
                if action == "delete":
                    ok = world.delete_entry(date_text, str(body.get("id") or ""))
                    world.note_manual()
                elif action == "update":
                    fields = {}
                    for key in (
                        "place", "doing", "public", "start", "end", "training", "steps",
                        "importance", "send_msg", "msg_at", "msg_purpose", "result", "mood", "water",
                    ):
                        if body.get(key) is not None:
                            fields[key] = body.get(key)
                    if isinstance(body.get("things"), list):
                        # 这段标的吃的：网页上能改、能加（用掉 / 吃了家里有的，做好 / 买回来新的）；东西只能删
                        old = next((x for x in world.entries(date_text, "") if str(x.get("id")) == str(body.get("id") or "")), None)
                        fields["things"] = self._entry_things(life, body["things"], (old or {}).get("things") or [])
                    # 改完算手动，撞上的前后条目让开
                    ok = bool(
                        world.update(date_text, str(body.get("id") or ""), mode="manual", **fields)
                    )
                else:
                    things = self._entry_things(life, body.get("things"), []) if isinstance(body.get("things"), list) else []
                    ok = bool(world.add_entry(date_text, {
                        "who": body.get("who"),
                        "start": body.get("start"),
                        "end": body.get("end") or "",
                        "place": body.get("place"),
                        "doing": body.get("doing"),
                        "steps": body.get("steps") or [],
                        "importance": body.get("importance"),
                        "send_msg": bool(body.get("send_msg")),
                        "msg_at": body.get("msg_at") or "",
                        "msg_purpose": body.get("msg_purpose") or "",
                        "result": body.get("result"),
                        "mood": body.get("mood") or "",
                        "public": body.get("public"),
                        "with": body.get("with") or [],
                        "training": body.get("training"),
                        "seen_by": body.get("seen_by") or [],
                        "things": things,
                        **({"water": True} if body.get("water") is True else {}),
                        "source": "manual",
                    }))
                    world.note_manual()
            elif kind == "constraint":
                cid = str(body.get("id") or "")
                scene_val = str(body.get("scene") if body.get("scene") is not None else (life.cfg.get("world_home") or "")).strip()
                if action == "delete":
                    ok = world.lift_constraint(cid, note="面板手动解除")
                elif action == "reopen":
                    ok = bool(world.update_constraint(cid, status="active"))
                elif action == "update":
                    fields = {}
                    for key in ("text", "public", "until", "until_time", "status", "scene"):
                        if body.get(key) is not None:
                            fields[key] = body.get(key)
                    if fields.get("until_time"):
                        fields["until_time"] = norm_time(fields["until_time"], life._today())
                    ok = bool(world.update_constraint(cid, **fields))
                else:
                    until_time = norm_time(body.get("until_time"), life._today()) if body.get("until_time") else ""
                    ok = bool(world.add_constraint({
                        "who": body.get("who"),
                        "text": body.get("text"),
                        "public": body.get("public"),
                        "until": body.get("until"),
                        "until_time": until_time,
                        "since": life._now().strftime("%Y-%m-%d %H:%M"),
                        "scene": scene_val,
                        "source": "manual",
                    }))
            elif kind == "intention":
                who = str(body.get("who") or "")
                iid = str(body.get("id") or "")
                if action == "delete":
                    if iid:
                        ok = world.drop_intention(iid)
                    else:
                        world.clear_intention(who)
                        ok = True
                elif iid:
                    ok = world.update_intention(
                        iid, text=body.get("text"), window=body.get("window"), why=body.get("why")
                    )
                else:
                    ok = bool(
                        world.set_intention(
                            who, body.get("text") or "", body.get("window") or "", "manual",
                            why=body.get("why") or "",
                        )
                    )
            elif kind == "step_notes":
                ok = life.set_step_notes(str(body.get("text") or ""))
            elif kind == "routine":
                data = body.get("data")
                if isinstance(data, dict):
                    world.set_routine(str(body.get("who") or ""), data)
                    ok = True
            elif kind == "comp_note":
                comp = getattr(life, "companionship", None)
                if comp is not None:
                    nid = str(body.get("id") or "")
                    if action == "delete":
                        ok = comp.delete_note(nid)
                    elif action == "update":
                        ok = comp.update_note(
                            nid,
                            text=body.get("text") if body.get("text") is not None else None,
                            scope=body.get("scope") if body.get("scope") is not None else None,
                        )
                    else:
                        ok = bool(comp.add_note(
                            str(body.get("who") or ""),
                            str(body.get("text") or ""),
                            scope=str(body.get("scope") or "lasting"),
                            now=life._now(),
                        ))
                    if ok:
                        world.note_manual()
            elif kind == "comp_decision":
                comp = getattr(life, "companionship", None)
                if comp is not None:
                    did = str(body.get("id") or "")
                    if action == "delete":
                        ok = comp.delete_decision(did)
                    elif action == "cancel":
                        ok = comp.update_decision(
                            did,
                            status="cancelled",
                            choice=body.get("choice") if body.get("choice") is not None else "面板手动取消",
                            now=life._now(),
                        )
                    elif action == "update":
                        ok = comp.update_decision(
                            did,
                            status=body.get("status") if body.get("status") is not None else None,
                            choice=body.get("choice") if body.get("choice") is not None else None,
                            question=body.get("question") if body.get("question") is not None else None,
                            now=life._now(),
                        )
                    if ok:
                        world.note_manual()
            elif kind == "comp_notice":
                comp = getattr(life, "companionship", None)
                if comp is not None:
                    who = str(body.get("who") or "")
                    if action == "delete":
                        ok = comp.delete_notice(who, ts=body.get("ts"), text=body.get("text"))
                    elif action == "update":
                        ok = comp.update_notice(who, body.get("ts"), str(body.get("text") or ""))
                    if ok:
                        world.note_manual()
            if ok:
                self._invalidate_view_caches("world", "things", "heat", "side")
            return _ok({"ok": bool(ok)})
        except Exception as exc:
            logger.error("[super_enhance/ctx] 世界线编辑失败", exc_info=True)
            return _err(exc)

    async def world_run(self):
        """世界线：手动跑一次记录员 / 幕间补写 / 约束复核。在后台跑、马上返回（补写要好几分钟，等着会被 CDN 掐断），
        跑完从实时推送发一条 run 带上结果；正在跑的写在世界线状态的 running 里。"""
        try:
            body = await request.get_json() or {}
        except Exception:
            body = {}
        what = str(body.get("what") or "recorder")
        if what not in ("recorder", "step", "review"):
            return _err("不认识的 what：%s" % what)
        hours = None
        if what == "step" and body.get("hours") is not None and body.get("hours") != "":
            try:
                hours = float(body.get("hours"))
            except (TypeError, ValueError):
                return _err("补写时长格式不对：%s" % body.get("hours"))
            if hours < 1 or hours > 12:
                return _err("补写时长须在 1~12 小时之间")
        task = self._runs.get(what)
        if task is not None and not task.done():
            return _ok({"started": False, "running": True})
        self._runs[what] = asyncio.create_task(self._world_run(what, hours=hours))
        return _ok({"started": True, **({"hours": hours} if hours is not None else {})})

    async def _world_run(self, what: str, hours: float | None = None) -> None:
        life = self.plugin.life
        result: dict[str, Any] = {"what": what}
        if what == "step" and hours is not None:
            result["hours"] = hours
        try:
            now = life._now()
            if what == "step":
                # 手动：没写到下一段的人都接着往下写；支持网页选择补写时长（默认 2h）
                result["ok"] = bool(await life.life_step.run(now, force=True, horizon_hours=hours))
            elif what == "review":
                result["lifted"] = await life.recorder.review_constraints(now)
                life.world.set_last_review(now.date().isoformat())
                life.world.clear_error("review")
                result["ok"] = True
            else:
                result["ok"] = bool(await life.recorder.run_all(now))
            result["errors"] = life.world.errors()
        except Exception as exc:
            logger.error("[super_enhance/ctx] 世界线手动运行失败", exc_info=True)
            result.update({"ok": False, "error": str(exc)})
        live.notify("run", result)

    async def manual_send(self):
        """手动以 bot 身份发一条消息到指定会话（运维用）。"""
        try:
            body = await request.get_json() or {}
        except Exception:
            body = {}
        umo = str(body.get("umo") or "").strip()
        text = str(body.get("text") or "").strip()
        if not umo or not text:
            return _err(ValueError("umo 和 text 都不能为空"))
        try:
            from astrbot.core.message.components import Plain
            from astrbot.core.message.message_event_result import MessageChain

            chain = MessageChain(chain=[Plain(text)])
            await self.plugin.context.send_message(umo, chain)
            logger.info("[super_enhance/ctx] 手动发送到 %s：%s", umo, text[:80])
            return _ok({"sent": True})
        except Exception as exc:
            logger.error("[super_enhance/ctx] 手动发送失败", exc_info=True)
            return _err(exc)

    async def fire_proactive(self):
        """网页：立刻让她发一条主动消息（当前机器人）。"""
        try:
            body = await request.get_json() or {}
        except Exception:
            body = {}
        bot = str(body.get("bot") or "").strip()
        if not bot:
            return _err(ValueError("缺少 bot"))
        try:
            msg = await self.plugin.life.planner.fire_now(bot)
            logger.info("[super_enhance/ctx] 手动主动消息（%s）：%s", bot, msg)
            return _ok({"message": msg})
        except Exception as exc:
            logger.error("[super_enhance/ctx] 手动主动消息失败", exc_info=True)
            return _err(exc)

    # ---------- 家里的吃的 ----------

    @staticmethod
    def _thing_who(life, value) -> str:
        """谁：编号换成名字；几个人一起的用顿号连起来。"""
        names = []
        for text in str(value or "").split(","):
            text = text.strip()
            if not text:
                continue
            try:
                names.append("主人" if text == "master" else life.bots.label_for(text) or text)
            except Exception:
                names.append(text)
        return "、".join(names)

    def _things_future(self, life, store, shelf, now) -> list:
        """「未来」：世界线里还没做完的段要添的（要买回来、要做好的……），编号是先发好的；那段做完才进存货。
        每件带哪一段添的（谁、几点到几点、在做什么）、之后几段排好的去向；用料写名字（家里有的、或者也在「未来」里的）。"""
        rows = store.future(now)
        names = {key: str(item.get("name") or "") for key, item in shelf.items()}
        names.update({r["id"]: str(r["step"].get("name") or "") for r in rows})

        def made_of(info: dict) -> dict:
            return dict(info, who_label=self._world_label(life, info.get("who")))

        out = []
        for row in rows:
            step = row["step"]
            item = {k: step.get(k) or "" for k in ("what", "name", "kind", "origin", "left", "amount", "place", "keep", "spot", "state",
                                                    "look", "owner", "holder")}
            item.update({
                "id": row["id"],
                "cat": row["cat"],
                "from": [{"id": x, "name": names.get(x, "")} for x in step.get("from") or []],
                "made": made_of(row["made"]),
                "later": [dict({k: x["step"].get(k) or "" for k in ("what", "left", "used", "amount", "place", "keep", "spot", "state", "holder")},
                               made=made_of(x["made"])) for x in row["later"]],
            })
            if item["owner"]:
                item["owner_label"] = self._thing_who(life, item["owner"])
            out.append(item)
        out.sort(key=lambda x: (x["made"]["end"] or x["made"]["start"], x["id"]))
        return out

    @staticmethod
    def _entry_ref(life, ref: str, tid: str):
        """ref = 日期/编号 → (日期, 那一段)；ref 认不出或没给编号时日期是 ""。"""
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})/(.+)", ref)
        if not m or not tid:
            return "", None
        date_text, entry_id = m.group(1), m.group(2)
        return date_text, life.world.find(entry_id, date_text=date_text)

    @classmethod
    def _plan_update(cls, life, store, ref: str, tid: str, fields: dict, now) -> str:
        """改「未来」里的一件：找到世界线那一段（ref = 日期/编号）里添它的那一步，改完整段交给 entry_steps 规整，
        照网页手改存（manual_update：那段算手动，补写、记录员不再动它）。返回不收的原因。"""
        date_text, entry = cls._entry_ref(life, ref, tid)
        if not date_text:
            return "找不到世界线里那一段"
        if entry is None:
            return "世界线里那一段已经不在了"
        steps = [dict(x) for x in entry.get("things") or [] if isinstance(x, dict)]
        target = next((x for x in steps if str(x.get("new") or "") == tid), None)
        if target is None:
            return "世界线那一段里已经没有 %s 了" % tid
        for key in ("what", "name", "kind", "origin", "from", "left", "amount", "place", "keep", "spot", "state"):
            if key in fields and fields[key] is not None:
                target[key] = fields[key]
        if not str(target.get("name") or "").strip():
            return "名字不能空"
        new_steps = store.entry_steps(steps, entry.get("things") or [], now)
        if not any(str(x.get("new") or "") == tid for x in new_steps):
            return "这样改对不上（比如怎么来的不是买回来、收到、做好了）"
        return "" if life.world.update(date_text, str(entry.get("id")), mode="manual", things=new_steps) else "没存上：世界线那一段改不动"

    @classmethod
    def _wl_stage_update(cls, life, store, ref: str, tid: str, guard, fields, now) -> str:
        """改世界线那一段里标的某一步（家里的吃的、东西「每一步」里改）：ThingStore.edit_entry_step 认出那一步改好，
        照网页手改存（manual_update：那段算手动，补写、记录员不再动它）。返回不收的原因。"""
        date_text, entry = cls._entry_ref(life, ref, tid)
        if not date_text:
            return "找不到世界线里那一段"
        if entry is None:
            return "世界线里那一段已经不在了"
        steps, why = store.edit_entry_step(entry.get("things") or [], tid, guard if isinstance(guard, dict) else {},
                                           fields if isinstance(fields, dict) else {}, now)
        if why:
            return why
        return "" if life.world.update(date_text, str(entry.get("id")), mode="manual", things=steps) else "没存上：世界线那一段改不动"

    async def things_view(self):
        """家里的吃的：此刻现算的每一件（存下来的 + 世界线里做完的段标的），每一步、新鲜度、用料和用它做的；
        按量记的另给现算的剩多少。objects 是吃的以外的东西：每一步在哪、谁手上、什么样、归谁。"""
        life = getattr(self.plugin, "life", None)
        if life is None or getattr(life, "things", None) is None:
            return _err("家里的吃的没加载")
        try:
            from .features.life_state import things as things_mod

            store = life.things
            now = life._now().replace(tzinfo=None, second=0, microsecond=0)

            def _cache_key() -> tuple:
                world_stamp = tuple(
                    sorted((path.name, _mtime_ns(path)) for path in life.world.dir.glob("*.json"))
                ) if life.world.dir.exists() else ()
                # 物理切片步长 30 分钟，缓存按 15 分钟分桶（任何数据文件变动 mtime 变化都会立即失效），避免每 60 秒无意义重算 90 天老干货
                bucket = "%s:%02d" % (now.strftime("%Y-%m-%d %H"), (now.minute // 15) * 15)
                return (
                    bucket,
                    _mtime_ns(store.path),
                    _mtime_ns(life.data_dir / "daily_seeds.json"),
                    _mtime_ns(life.world.root / "world_state.json"),
                    world_stamp,
                )

            key = _cache_key()
            cached = getattr(self, "_things_cache", None)
            if cached is not None and cached[0] == key:
                return _ok(cached[1])

            async with self._things_lock:
                # 二次检查缓存，并发请求单飞防击穿
                key = _cache_key()
                cached = getattr(self, "_things_cache", None)
                if cached is not None and cached[0] == key:
                    return _ok(cached[1])

                def _build() -> dict:
                    shelf = store.view(now)
                    # 在哪一处（分两处以后才有）：where 空 = 带在身上，跟着人走；没记过住处变更时 homes 空，网页不显示这一组
                    home_rows = life.world.homes() if hasattr(life.world, "homes") else []
                    here_home = life.world.home_at(now) if home_rows else ""

                    def where_text(item: dict) -> str:
                        if not home_rows:
                            return ""
                        return store.where_of(item, now) or "带在身上"

                    def name_of(tid) -> dict:
                        found = shelf.find(tid)
                        return {"id": str(found.get("id")) if found else str(tid), "name": str(found.get("name") or "") if found else ""}

                    counted = {}  # 按量记的那几件：每一步现算的用了多少、之后剩多少（网页上显示 left_shown）

                    def stage_row(stage: dict) -> dict:
                        row = {k: stage.get(k) for k in ("at", "what", "left", "amount", "used", "place", "keep", "spot", "state", "holder", "owner",
                                                          "by", "note", "wl", "src", "recorded", "edited", "void_why", "void_at",
                                                          "fresh_note", "taste_note")}
                        row["by_label"] = self._thing_who(life, stage.get("by"))
                        row["idx"] = stage.get("_i")
                        if stage.get("into"):
                            row["into"] = name_of(stage["into"])
                        for k2 in ("holder", "owner"):
                            if stage.get(k2):
                                row[k2 + "_label"] = self._thing_who(life, stage.get(k2))
                        if id(stage) in counted:
                            used, left, unit = counted[id(stage)]
                            if stage.get("what") in things_mod.START_STEPS:
                                row["left_shown"] = "一共 " + things_mod.fmt_amount(left, unit)
                            elif stage.get("what") == "清点":
                                row["left_shown"] = "清点出还有 " + things_mod.fmt_amount(left, unit)
                            elif used is not None:
                                row["left_shown"] = "用了 %s，剩 %s" % (things_mod.fmt_amount(used, unit), things_mod.fmt_amount(left, unit))
                        return row

                    # 「用它做的」：先扫一遍记下每个编号被哪几件当成用料（按 shelf 原先后），别每一件都把整个 shelf 再扫一遍。
                    # from 不全是字符串列表的（理论上没有）就照原来的写法每件现扫，结果一样
                    made_by: dict = {}
                    plain_from = True
                    for x in shelf.values():
                        sources = x.get("from") or []
                        if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
                            plain_from = False
                            break
                        for s in dict.fromkeys(sources):
                            made_by.setdefault(s, []).append(x)

                    def made_list(item: dict) -> list:
                        if not plain_from:
                            return [name_of(x.get("id")) for x in shelf.values() if str(item.get("id")) in (x.get("from") or [])]
                        return [name_of(x.get("id")) for x in made_by.get(str(item.get("id")), ())]

                    items, objects = [], []
                    for item in shelf.values():
                        if things_mod.cat_of(item) == things_mod.CAT_ITEM:
                            objects.append(item)
                            continue
                        info = things_mod.measure(item)
                        for stage, used, left in (info or {}).get("rows") or []:
                            counted[id(stage)] = (used, left, info["unit"])
                        stored = store.get(item.get("id"))
                        profile = store.profile(item, now, shelf)
                        fresh = profile["fresh"]
                        stages = item.get("stages") or []
                        last = stages[-1] if stages else {}
                        keep, spot = things_mod.split_keep(last.get("keep"), last.get("spot"), last.get("place"))
                        end = things_mod.is_ended(item)
                        share = things_mod.share_left(item)  # 还剩一开始的几成（余量条）；说不准是 None
                        taste = profile["taste"]
                        items.append({
                            "id": item.get("id"),
                            "name": item.get("name"),
                            "kind": item.get("kind"),
                            "where": where_text(item),
                            "origin": item.get("origin") or "",
                            "created": item.get("created"),
                            "virtual": bool(item.get("virtual")),
                            "wl": item.get("wl") or "",
                            "from": [name_of(x) for x in item.get("from") or []],
                            "made": made_list(item),
                            "stages": [stage_row(x) for x in stages],
                            "voided": [dict(stage_row(x), vidx=i) for i, x in enumerate((stored or {}).get("voided") or [])],
                            "ended": stage_row(end) if end else None,
                            "left": things_mod.ThingStore.left_text(item),
                            "share": share,
                            # 余量不多（排到前面）：按量记的看快用完了，别的看剩到一开始的几成以下
                            "low": bool(info["low"]) if info else (share is not None and 0 < share <= things_mod.LOW_LEFT_SHARE),
                            "place": last.get("place") or "",
                            "keep": keep or "",
                            "spot": spot or things_mod.DEFAULT_SPOT,
                            "state": last.get("state") or "",
                            # 口感（蔫了、串味、凉了、熟过头……）：[{key, level, text, fix, danger}]，毛病在前、变好了的在后；
                            # texture 是口感还剩几成（0～1，口感条），没了的是 None
                            "quality": taste["rows"],
                            "texture": taste["left"],
                            "fresh": {
                                "level": fresh["level"], "x": fresh["x"], "word": fresh["word"],
                                "text": store.fresh_text(item, now, fresh),
                                "bad_since": things_mod.fmt_time(fresh["bad_since"]) if fresh["bad_since"] else "",
                                "hurry_at": things_mod.fmt_time(fresh["hurry_at"]) if fresh["hurry_at"] else "",
                                "bad_at": things_mod.fmt_time(fresh["bad_at"]) if fresh["bad_at"] else "",
                            },
                            "measured": {"unit": info["unit"], "pack": info["pack"], "per_use": info["per_use"], "left": info["left"],
                                         "low": info["low"], "per_use_text": things_mod.fmt_amount(info["per_use"], info["unit"])} if info else None,
                        })
                    items.sort(key=lambda x: str(x.get("created") or ""))
                    # 吃的以外的东西：每一步在哪、谁手上、什么样、归谁；同一种（kind 一样）有几件
                    kinds_count = {}
                    for item in objects:
                        if things_mod.is_ended(item) is None:
                            kinds_count[str(item.get("kind") or "")] = kinds_count.get(str(item.get("kind") or ""), 0) + 1
                    # 单遍预构建容器->子件索引（O(N) 避免全表 O(N^2) 扫描）
                    children_by_cont: dict[str, list[dict]] = {}
                    for item in objects:
                        if things_mod.is_ended(item) is not None:
                            continue
                        cp = store.container_item_of(item, shelf)
                        if cp is not None and cp.get("id"):
                            children_by_cont.setdefault(str(cp["id"]), []).append(item)
                    for lst in children_by_cont.values():
                        lst.sort(key=lambda x: str(x.get("created") or ""))
                    obj_rows = []
                    for item in objects:
                        stored = store.get(item.get("id"))
                        stages = item.get("stages") or []
                        last = stages[-1] if stages else {}
                        end = things_mod.is_ended(item)
                        owner = store.owner_of(item)
                        cont_parent = store.container_item_of(item, shelf) if end is None else None
                        cap = things_mod.capacity_of(item)
                        contained_items = children_by_cont.get(str(item.get("id") or ""), []) if end is None else []
                        raw_water = item.get("_water") if isinstance(item.get("_water"), dict) else None
                        water_out = None
                        if raw_water is not None:
                            mv_w = raw_water.get("moved")
                            water_out = {
                                "cap": raw_water.get("cap"),
                                "liters": raw_water.get("liters"),
                                "quality": raw_water.get("quality"),
                                "ice": raw_water.get("ice"),
                                "ice_from": raw_water["ice_from"].strftime("%Y-%m-%d %H:%M") if hasattr(raw_water.get("ice_from"), "strftime") else (raw_water.get("ice_from") or ""),
                                "open_lid": bool(raw_water.get("open_lid")),
                                "exposure": raw_water.get("exposure") or "",
                                "moved": ({"at": mv_w["at"].strftime("%Y-%m-%d %H:%M") if hasattr(mv_w.get("at"), "strftime") else str(mv_w.get("at") or ""), "wind": mv_w.get("wind"), "sea": bool(mv_w.get("sea"))} if isinstance(mv_w, dict) else None),
                            }
                        obj_rows.append({
                            "id": item.get("id"),
                            "name": item.get("name"),
                            "kind": item.get("kind") or "",
                            "where": where_text(item),
                            "look": item.get("look") or "",
                            "inside": item.get("inside") or "",
                            "opened": item.get("_opened") or None,
                            "secret": store.is_secret(item),
                            "weather": item.get("_weather") or "",
                            "water_capacity_l": item.get("water_capacity_l"),
                            "water": water_out,
                            "owner": owner,
                            "owner_label": self._thing_who(life, owner) if owner else "",
                            "origin": item.get("origin") or "",
                            "note": item.get("note") or "",
                            "created": item.get("created"),
                            "virtual": bool(item.get("virtual")),
                            "wl": item.get("wl") or "",
                            "from": [name_of(x) for x in item.get("from") or []],
                            "made": made_list(item),
                            "stages": [stage_row(x) for x in stages],
                            "voided": [dict(stage_row(x), vidx=i) for i, x in enumerate((stored or {}).get("voided") or [])],
                            "ended": stage_row(end) if end else None,
                            "place": last.get("place") or "",
                            "holder": last.get("holder") or "",
                            "holder_label": self._thing_who(life, last.get("holder")) if last.get("holder") else "",
                            "state": last.get("state") or "",
                            "same": kinds_count.get(str(item.get("kind") or ""), 0),
                            "capacity": cap,
                            "container": str(cont_parent.get("id") or "") if cont_parent is not None else "",
                            "container_name": str(cont_parent.get("name") or "") if cont_parent is not None else "",
                            "contained": [
                                {
                                    "id": str(sub.get("id") or ""),
                                    "name": str(sub.get("name") or ""),
                                    "kind": str(sub.get("kind") or ""),
                                    "look": str(sub.get("look") or "")[:90],
                                    "created": str(sub.get("created") or "")[5:10],
                                }
                                for sub in contained_items
                            ],
                        })
                    obj_rows.sort(key=lambda x: str(x.get("created") or ""))
                    future = self._things_future(life, store, shelf, now)
                    bots = list(life.enabled_bots() or [])
                    w_sum_raw = store.water_summary(shelf, now) if hasattr(store, "water_summary") else None
                    w_sum_out = None
                    if isinstance(w_sum_raw, dict) and w_sum_raw.get("vessels"):
                        w_sum_out = {
                            "clean_l": w_sum_raw.get("clean_l"),
                            "raw_rain_l": w_sum_raw.get("raw_rain_l"),
                            "frozen_usable_l": w_sum_raw.get("frozen_usable_l"),
                            "usable_l": w_sum_raw.get("usable_l"),
                            "total_cap_l": w_sum_raw.get("total_cap_l"),
                            "empty_all": bool(w_sum_raw.get("empty_all")),
                            "all_frozen": bool(w_sum_raw.get("all_frozen")),
                            "low_clean": bool(w_sum_raw.get("low_clean")),
                        }
                    return {
                        "now": now.strftime("%Y-%m-%d %H:%M:%S"),
                        "home": here_home,
                        "homes": list(dict.fromkeys(str(r["home"]) for r in home_rows)),
                        "items": items,
                        "future": future,
                        "water_summary": w_sum_out,
                        "kinds": [{"key": k, "hours": v[0], "word": v[1]} for k, v in things_mod.KINDS.items()],
                        "keeps": list(things_mod.KEEPS),
                        "spots": list(things_mod.SPOTS),
                        "states": list(things_mod.STATES),
                        "steps": {"start": list(things_mod.START_STEPS), "mid": list(things_mod.MID_STEPS), "end": list(things_mod.END_STEPS)},
                        "objects": obj_rows,
                        "item_steps": {"start": list(things_mod.ITEM_START_STEPS), "mid": list(things_mod.ITEM_MID_STEPS),
                                       "end": list(things_mod.ITEM_END_STEPS)},
                        "measured_kinds": list(things_mod.MEASURED_KINDS),
                        "people": [{"key": b, "label": self._thing_who(life, b)} for b in bots] + [{"key": "master", "label": "主人"}],
                        "settle_days": things_mod.SETTLE_DAYS,
                    }

                data = await asyncio.to_thread(_build)
                self._things_cache = (key, data)
                return _ok(data)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取家里的吃的失败", exc_info=True)
            return _err(exc)

    async def things_edit(self):
        """家里的吃的和别的东西（网页手动）：add 新的一件（cat=item 是吃的以外的东西）/ stage 加一步 / update_item 改名字类别来历用料
        （东西另有样子、归谁）/ update_stage 改某一步 / void_stage 作废某一步 / unvoid_stage 恢复 / void_item 整件记错了 /
        keep 把世界线里现算的存下来 / plan_update 改「未来」里的一件 / wl_stage 改世界线那一段里标的某一步 /
        seal 封着的东西改拆没拆（opened true / false）。
        编号由程序发、改不了；什么都不真删。"""
        life = getattr(self.plugin, "life", None)
        if life is None or getattr(life, "things", None) is None:
            return _err("家里的吃的没加载")
        try:
            body = await request.get_json() or {}
        except Exception:
            body = {}
        try:
            from .features.life_state import things as things_mod
            from .features.life_state.recorder import norm_time

            store = life.things
            now = life._now().replace(tzinfo=None)
            stamp = now.strftime("%Y-%m-%d %H:%M")
            today = now.date().isoformat()
            shelf = store.view(now)
            action = str(body.get("action") or "")
            src = {"manual": "网页"}

            def keep(token) -> str:
                """编号 → 存下来的那件的编号（世界线里现算的先存下来）。"""
                found = shelf.find(token)
                if found is None:
                    return ""
                if found.get("virtual"):
                    store.materialize(found, shelf)
                return str(found.get("id"))

            def stage_of(raw: dict) -> tuple:
                raw = raw if isinstance(raw, dict) else {}
                at = norm_time(raw.get("at"), today) if raw.get("at") else stamp
                if not at:
                    return None, "时间写成 2026-10-18 08:30 或 08:30"
                if things_mod.parse_time(at) > now + datetime.timedelta(minutes=5):
                    return None, "不能晚于现在"
                stage = {"at": at, "src": src, "recorded": stamp}
                for key in ("what", "left", "amount", "used", "place", "keep", "spot", "state", "holder", "owner", "by", "note",
                            "fresh_note", "taste_note", "weather", "purpose"):
                    if raw.get(key) is not None:
                        stage[key] = raw.get(key)
                return stage, ""

            why, tid = "", str(body.get("id") or "")
            if action == "add":
                stage, why = stage_of(body.get("stage"))
                if not why:
                    sources = [x for x in (keep(t) for t in body.get("from") or []) if x]
                    cat = things_mod.CAT_ITEM if body.get("cat") == things_mod.CAT_ITEM else things_mod.CAT_FOOD
                    item, why = store.create(body.get("name"), body.get("kind"), body.get("origin"), sources, stage, stamp,
                                             cat=cat, look=body.get("look") or "", owner=body.get("owner") or "",
                                             inside=body.get("inside") or "", capacity=body.get("capacity"),
                                             water_capacity_l=body.get("water_capacity_l"))
                    if item is not None:
                        tid = item["id"]
                        # 网页上加的菜：用料各补一步用掉（东西用什么做的只是来历，不补）
                        for sid in (item.get("from") or []) if cat == things_mod.CAT_FOOD else []:
                            store.add_stage(sid, {"at": item["created"], "what": "用掉一部分", "into": tid, "by": stage.get("by"),
                                                  "note": "做这盘菜时用了", "src": src, "recorded": stamp})
            elif action == "stage":
                stage, why = stage_of(body.get("stage"))
                if not why:
                    tid = keep(tid)
                    raw = body.get("stage") or {}
                    into = keep(raw.get("into")) if raw.get("into") else ""
                    if not tid:
                        why = "没有这一件"
                    else:
                        if into and into != tid:
                            stage["into"] = into
                            # what=="收进" 未填 place 时自动承接目标容器位置，避免继承原露天位置
                            if stage.get("what") == "收进" and not stage.get("place"):
                                c_obj = shelf.find(into)
                                if c_obj is not None:
                                    c_sts = c_obj.get("stages") or []
                                    c_plc = str((c_sts[-1] if c_sts else {}).get("place") or "").strip()
                                    if c_plc:
                                        stage["place"] = c_plc
                                        stage["holder"] = ""
                        why = store.add_stage(tid, stage)
                        # 收进容器不是制作原料，绝不把被收纳物写入容器的 from 材料表
                        if not why and stage.get("into") and stage.get("what") != "收进":
                            store.link_source(into, tid)
            elif action == "update_item":
                tid = keep(tid)
                sources = None
                if isinstance(body.get("from"), list):
                    sources = [x for x in (keep(t) for t in body["from"]) if x]
                why = store.update_item(tid, name=body.get("name"), kind=body.get("kind"), origin=body.get("origin"),
                                        sources=sources, look=body.get("look"), owner=body.get("owner"), now=stamp,
                                        inside=body.get("inside"), capacity=body.get("capacity"),
                                        water_capacity_l=body.get("water_capacity_l")) if tid else "没有这一件"
            elif action == "update_stage":
                fields = dict(body.get("fields") or {})
                if fields.get("at"):
                    fields["at"] = norm_time(fields["at"], today)
                    if not fields["at"]:
                        why = "时间写成 2026-10-18 08:30 或 08:30"
                    elif things_mod.parse_time(fields["at"]) > now + datetime.timedelta(minutes=5):
                        why = "不能晚于现在"
                if fields.get("into"):
                    fields["into"] = keep(fields["into"]) or str(fields["into"])
                    if fields.get("what") == "收进" and not fields.get("place"):
                        c_obj = shelf.find(fields["into"])
                        if c_obj is not None:
                            c_sts = c_obj.get("stages") or []
                            c_plc = str((c_sts[-1] if c_sts else {}).get("place") or "").strip()
                            if c_plc:
                                fields["place"] = c_plc
                                fields["holder"] = ""
                if not why:
                    why = store.update_stage(tid, _as_int(body.get("index"), -1), body.get("guard") or {}, fields, stamp)
            elif action == "seal":
                # 封着的东西：网页上改回没拆（opened=false）或标成拆开了；按编号记，世界线里现算的那件也不用先存下来
                if shelf.find(tid) is None:
                    why = "没有这一件"
                else:
                    store.set_opened(str(shelf.find(tid).get("id")), bool(body.get("opened")), by=str(body.get("by") or ""), at=stamp)
            elif action == "void_stage":
                why = store.void_stage(tid, _as_int(body.get("index"), -1), body.get("guard") or {}, str(body.get("why") or ""), stamp)
            elif action == "unvoid_stage":
                why = store.unvoid_stage(tid, _as_int(body.get("index"), -1), body.get("guard") or {})
            elif action == "void_item":
                tid = keep(tid)
                why = store.add_stage(tid, {"at": stamp, "what": "记错了", "note": str(body.get("why") or "网页上标的"),
                                            "src": src, "recorded": stamp}) if tid else "没有这一件"
            elif action == "keep":
                tid = keep(tid)
                why = "" if tid else "没有这一件"
            elif action == "plan_update":
                why = self._plan_update(life, store, str(body.get("ref") or ""), tid, body.get("fields") or {}, now)
            elif action == "wl_stage":
                why = self._wl_stage_update(life, store, str(body.get("ref") or ""), tid, body.get("guard"), body.get("fields"), now)
            else:
                why = "不支持的操作：%s" % action
            if why:
                return _ok({"ok": False, "why": why, "id": tid})
            self._invalidate_view_caches("things", "world", "heat", "side")
            logger.info("[super_enhance/ctx] 家里的吃的（网页）%s %s", action, tid)
            return _ok({"ok": True, "id": tid})
        except Exception as exc:
            logger.error("[super_enhance/ctx] 改家里的吃的失败", exc_info=True)
            return _err(exc)

    # ---------- 活动框架与子项池（V2 双层引擎） ----------

    async def pools_view(self):
        """活动框架与子项：框架配置（编辑用）+ 每人分开看的双层权重、冷却、位置进度笔记、下轮抽中概率与今日已发生。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        try:
            from .features.life_state import variety

            today = life._today()
            now_flat = life._now().replace(tzinfo=None)
            bots = [{"id": bot, "label": life.bots.label_for(bot) or bot} for bot in life.enabled_bots() or []]
            labels = {b["id"]: b["label"] for b in bots}
            companion = getattr(life, "companionship", None)
            money = getattr(life, "money", None)
            things_path = getattr(getattr(life, "things", None), "path", None)
            money_path = getattr(money, "path", None)
            if money_path is None and getattr(life, "data_dir", None) is not None:
                money_path = Path(life.data_dir) / "money.json"
            money_mtime = _mtime_ns(Path(money_path)) if money_path else 0
            world_rev = life.world.revision() if hasattr(life.world, "revision") else 0
            life_mood_rev = (
                life.mood_revision()
                if callable(getattr(life, "mood_revision", None))
                else getattr(life, "mood_revision", 0)
            )
            comp_mood_rev = (
                companion.mood_revision()
                if callable(getattr(companion, "mood_revision", None))
                else getattr(companion, "mood_revision", 0)
            ) if companion is not None else 0
            mood_rev = (life_mood_rev, comp_mood_rev)
            fstore = life.frame_store
            farc = life.frame_archive
            key = (
                today,
                now_flat.hour,
                _POOL_SIMS,
                tuple((b["id"], b["label"]) for b in bots),
                _mtime_ns(fstore.path),
                _mtime_ns(farc.path),
                _mtime_ns(life.seed_log.path),
                _mtime_ns(things_path) if things_path else 0,
                money_mtime,
                world_rev,
                mood_rev,
                life.life_step.home,
            )
            cached = getattr(self, "_pool_cache", None)
            if cached is not None and cached[0] == key:
                return _ok(cached[1])
            async with self._ensure_lock("_pool_lock"):
                cached = getattr(self, "_pool_cache", None)
                if cached is None or cached[0] != key:
                    frames = fstore.load()
                    history = life.seed_log.load() or {}
                    seed_today = history.get(today) if isinstance(history.get(today), dict) else {}
                    tone_today = str(seed_today.get("tone") or "")
                    weather_fn = life.life_step._weather_text_of()
                    home_name = life.life_step.home
                    ctx = await asyncio.to_thread(
                        variety.build_live_context,
                        start=now_flat,
                        end=now_flat + datetime.timedelta(hours=3),
                        home=home_name,
                        weather_of=weather_fn,
                        tone=tone_today,
                        world=life.world,
                        store=getattr(life, "things", None),
                        companion=companion,
                        money=money,
                        labels=labels,
                        frames=frames,
                        archive=farc,
                    )
                    if now_flat.hour < 18:
                        night_start = now_flat.replace(hour=20, minute=0)
                        night_ctx = await asyncio.to_thread(
                            variety.build_live_context,
                            start=night_start,
                            end=night_start + datetime.timedelta(hours=3),
                            home=home_name,
                            weather_of=weather_fn,
                            tone=tone_today,
                            world=life.world,
                            store=getattr(life, "things", None),
                            companion=companion,
                            money=money,
                            labels=labels,
                            frames=frames,
                            archive=farc,
                        )
                    else:
                        night_ctx = ctx
                    outlook = await asyncio.to_thread(
                        variety.pool_outlook,
                        frames,
                        history,
                        today,
                        labels,
                        _POOL_SIMS,
                        home_name,
                        ctx,
                        life.world,
                        night_ctx,
                        farc,
                    )
                    data = {
                        "version": 2,
                        "today": today,
                        "next": outlook["date"],
                        "sims": outlook["sims"],
                        "custom": fstore.custom(),
                        "people": list(variety.TWIST_PEOPLE),
                        "bots": bots,
                        "categories": [
                            {"id": cid, "label": clbl}
                            for cid, clbl in variety.FRAME_CATEGORIES
                        ],
                        "wx_labels": dict(variety.WX_LABELS),
                        "link_labels": dict(variety.LINK_LABELS),
                        "causal_labels": dict(variety.CAUSAL_LABELS),
                        "time_slot_labels": dict(variety.TIME_SLOT_LABELS),
                        "mode_labels": dict(variety.MODE_LABELS),
                        "frames": frames,
                        "view": outlook["bots"],
                        "causal_counts": outlook.get("causal_counts") or {},
                        "causal_thresholds": outlook.get("causal_thresholds") or {},
                    }
                    self._pool_cache = (key, data)
            cached = getattr(self, "_pool_cache", None)
            return _ok(cached[1] if cached is not None else {})
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取活动框架池失败", exc_info=True)
            return _err(exc)

    def _settings_data(self) -> dict:
        store = getattr(self.plugin, "web_settings", None)
        if store is None:
            raise RuntimeError("网页设置没装上")
        data = store.view()
        life = self.plugin.life
        # 台词按角色分开编辑要用的角色名
        data["bots"] = [{"key": bot, "label": life.bots.label_for(bot) or bot} for bot in life.enabled_bots() or []]
        return data

    async def settings_view(self):
        """网页「设置」页：分组、每项的说明、现值和默认值。"""
        try:
            return _ok(self._settings_data())
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取设置失败", exc_info=True)
            return _err(exc)

    async def settings_edit(self):
        """保存网页「设置」：changes = [{"section", "key", "value"}]，有一项不合法就一项都不存。"""
        payload = await request.get_json(silent=True) or {}
        try:
            store = getattr(self.plugin, "web_settings", None)
            if store is None:
                return _err("网页设置没装上")
            count = store.save(payload.get("changes") if isinstance(payload, dict) else None)
            logger.info("[super_enhance/ctx] 网页设置改了 %d 项", count)
            return _ok(self._settings_data())
        except ValueError as exc:
            return _err(exc)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 保存设置失败", exc_info=True)
            return _err(exc)

    async def pools_edit(self):
        """V2 框架与子项编辑：reset / toggle_retired / add_frame / update_frame / delete_frame / add_item / update_item / delete_item。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        try:
            import uuid
            from .features.life_state import variety

            action = str(payload.get("action") or "").strip()
            store = life.frame_store
            archive = life.frame_archive

            if action == "reset":
                store.reset()
                self._invalidate_view_caches("pools", "side")
                live.notify("pools")
                logger.info("[super_enhance/ctx] 活动框架池恢复默认（保留世界线与归档进度）")
                return _ok({"reset": True})

            if action == "toggle_retired":
                iid = str(payload.get("item_id") or "").strip()
                if not iid:
                    raise ValueError("缺少 item_id")
                retired = bool(payload.get("retired"))
                if retired:
                    archive.mark_done_item(iid, life._today(), by="网页手动", note="网页手动标为已完结")
                else:
                    archive.unmark_done_item(iid)
                self._invalidate_view_caches("pools", "side")
                live.notify("pools")
                logger.info("[super_enhance/ctx] 一次性子项 %s -> retired=%s", iid, retired)
                return _ok({"item_id": iid, "retired": retired})

            frames = store.load()

            def _find_frame(fid: str) -> tuple[int, dict]:
                for idx, fr in enumerate(frames):
                    if fr["id"] == fid:
                        return idx, fr
                raise ValueError("找不到这个框架：%s" % fid)

            if action == "add_frame":
                raw = dict(payload.get("frame") or {})
                fid = str(raw.get("id") or "").strip()
                existing_fids = {f["id"] for f in frames}
                if not fid or fid in existing_fids:
                    fid = "custom_f_" + uuid.uuid4().hex[:8]
                raw["id"] = fid
                raw.setdefault("home", life.life_step.home)
                cleaned = variety.clean_frame(raw)
                frames.append(cleaned)
                store.save(frames)
                self._invalidate_view_caches("pools", "side")
                live.notify("pools")
                logger.info("[super_enhance/ctx] 新增活动框架：%s（%s）", cleaned["name"], cleaned["id"])
                return _ok({"frame": cleaned})

            if action == "update_frame":
                fid = str(payload.get("frame_id") or "").strip()
                f_idx, old_f = _find_frame(fid)
                raw = dict(old_f)
                patch = payload.get("frame") if isinstance(payload.get("frame"), dict) else {}
                for k in ("name", "category", "w", "hard_cool", "full_cool", "shared", "track_progress", "foilable", "place_keywords", "home"):
                    if k in patch:
                        raw[k] = patch[k]
                raw["id"] = fid
                raw["items"] = old_f.get("items") or []
                cleaned = variety.clean_frame(raw)
                frames[f_idx] = cleaned
                store.save(frames)
                self._invalidate_view_caches("pools", "side")
                live.notify("pools")
                logger.info("[super_enhance/ctx] 修改活动框架：%s（%s）", cleaned["name"], cleaned["id"])
                return _ok({"frame": cleaned})

            if action == "delete_frame":
                fid = str(payload.get("frame_id") or "").strip()
                f_idx, old_f = _find_frame(fid)
                frames.pop(f_idx)
                store.save(frames)
                self._invalidate_view_caches("pools", "side")
                live.notify("pools")
                logger.info("[super_enhance/ctx] 删除活动框架：%s（%s）", old_f["name"], fid)
                return _ok({"frame_id": fid})

            if action == "add_item":
                fid = str(payload.get("frame_id") or "").strip()
                _f_idx, fr = _find_frame(fid)
                raw_it = dict(payload.get("item") or {})
                all_iids = {it["id"] for f in frames for it in f.get("items") or ()}
                iid = str(raw_it.get("id") or "").strip()
                if not iid or iid in all_iids:
                    iid = f"{fid}_{uuid.uuid4().hex[:6]}"
                raw_it["id"] = iid
                item = variety.clean_item(raw_it, fallback_id=iid)
                if any(x["text"] == item["text"] for x in fr.get("items") or ()):
                    raise ValueError("这个框架里已经有相同内容了")
                fr.setdefault("items", []).append(item)
                store.save(frames)
                self._invalidate_view_caches("pools", "side")
                live.notify("pools")
                logger.info("[super_enhance/ctx] 框架「%s」新增子项：%s", fr["name"], item["text"])
                return _ok({"frame_id": fid, "item": item})

            if action == "update_item":
                fid = str(payload.get("frame_id") or "").strip()
                iid = str(payload.get("item_id") or "").strip()
                _f_idx, fr = _find_frame(fid)
                items = fr.get("items") or []
                i_idx = next((idx for idx, x in enumerate(items) if x["id"] == iid), -1)
                if i_idx < 0:
                    raise ValueError("找不到这个子项：%s" % iid)
                merged = dict(items[i_idx])
                patch = payload.get("item") if isinstance(payload.get("item"), dict) else {}
                for k, v in patch.items():
                    if k != "id":
                        merged[k] = v
                # 改了文本且前端未显式传 cabin_bound 时，结合框架类别与新文本重算，既不卡死旧值也不丢海边室内保护
                if "text" in patch and "cabin_bound" not in patch:
                    if (
                        str(fr.get("home") or "") == "海边小镇"
                        and str(fr.get("category") or "") in ("cabin", "interaction", "maintenance", "idle", "weather")
                        and not bool(merged.get("outdoor"))
                    ):
                        merged["cabin_bound"] = True
                    else:
                        merged.pop("cabin_bound", None)
                merged["id"] = iid
                item = variety.clean_item(merged, fallback_id=iid)
                if any(idx != i_idx and x["text"] == item["text"] for idx, x in enumerate(items)):
                    raise ValueError("这个框架里已经有相同内容了")
                items[i_idx] = item
                store.save(frames)
                self._invalidate_view_caches("pools", "side")
                live.notify("pools")
                logger.info("[super_enhance/ctx] 框架「%s」修改子项：%s", fr["name"], item["text"])
                return _ok({"frame_id": fid, "item": item})

            if action == "delete_item":
                fid = str(payload.get("frame_id") or "").strip()
                iid = str(payload.get("item_id") or "").strip()
                _f_idx, fr = _find_frame(fid)
                items = fr.get("items") or []
                i_idx = next((idx for idx, x in enumerate(items) if x["id"] == iid), -1)
                if i_idx < 0:
                    raise ValueError("找不到这个子项：%s" % iid)
                removed = items.pop(i_idx)
                store.save(frames)
                self._invalidate_view_caches("pools", "side")
                live.notify("pools")
                logger.info("[super_enhance/ctx] 框架「%s」删除子项：%s", fr["name"], removed["text"])
                return _ok({"frame_id": fid, "item_id": iid})

            raise ValueError("不支持的操作：%s" % action)
        except ValueError as exc:
            return _err(exc)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 改活动框架池失败", exc_info=True)
            return _err(exc)

    def register_routes(self) -> None:
        register = self.context.register_web_api
        for route, handler, methods, description in _ROUTE_SPECS:
            register(
                f"{PAGE_API_PREFIX}/{route}",
                getattr(self, handler),
                list(methods),
                description,
            )
        logger.info("[super_enhance/ctx] 上下文页面 API 已注册（%d 个）", len(_ROUTE_SPECS))
        try:
            self._install_live()
        except Exception:
            logger.error("[super_enhance/ctx] 实时推送没装上，网页照旧轮询", exc_info=True)
    # -------------------------------------------------------------- 读写底层
    async def _load(self, cid: str):
        conv = await self.manager.get_conversation("", cid)
        if conv is None:
            raise ValueError("会话不存在（cid=%s）" % cid)
        return conv, _history_of(conv.history)

    async def _save(self, conv, history: list[dict]) -> int:
        tokens = _estimate_tokens(history)
        await self.manager.update_conversation(
            conv.user_id,
            conv.cid,
            history=history,
            token_usage=tokens,
        )
        if hasattr(self, "_token_cache"):
            self._token_cache.pop(str(conv.cid), None)
        return tokens

    def _backup(self, cid: str, history: list[dict]) -> str:
        try:
            cid = _validate_safe_cid(cid)
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            now_dt = datetime.datetime.now()
            stamp = now_dt.strftime("%Y%m%d-%H%M%S")
            ms = now_dt.microsecond // 1000
            seq = 0
            while True:
                suffix = f"_{seq:02d}" if seq else ""
                name = f"{cid}__{stamp}_{ms:03d}{suffix}.json"
                path = self.backup_dir / name
                if not path.exists():
                    break
                seq += 1
            path.write_text(
                json.dumps(history, ensure_ascii=False), encoding="utf-8"
            )
            self._prune_backups(cid)
            return name
        except Exception:
            logger.error("[super_enhance/ctx] 备份失败", exc_info=True)
            return ""

    @staticmethod
    def _backup_sort_key(cid: str, path: Path) -> tuple[int, str, int, int, str]:
        prefix = f"{cid}__"
        tail = path.stem[len(prefix):] if path.stem.startswith(prefix) else path.stem
        match = _BACKUP_STAMP_RE.fullmatch(tail)
        if not match:
            return (0, "", 0, 0, path.name)
        sec = match.group(1)
        sub_raw = match.group(2) or ""
        sub_us = int(sub_raw.ljust(6, "0")) if sub_raw else 0
        seq = int(match.group(3)) if match.group(3) else 0
        return (1, sec, sub_us, seq, path.name)

    def _backups_of(self, cid: str) -> list[Path]:
        try:
            cid = _validate_safe_cid(cid)
        except ValueError:
            return []
        if not self.backup_dir.is_dir():
            return []
        prefix = f"{cid}__"
        files = [
            p for p in self.backup_dir.iterdir()
            if p.is_file() and p.name.startswith(prefix) and p.name.endswith(".json")
        ]
        return sorted(files, key=lambda p: self._backup_sort_key(cid, p))

    def _prune_backups(self, cid: str) -> None:
        files = self._backups_of(cid)
        for path in files[:-_MAX_BACKUP_FILES]:
            try:
                path.unlink()
            except Exception:
                logger.warning("[super_enhance/ctx] 清理旧备份失败: %s", path)

    def _limit_tokens(self, umo: str) -> int:
        limit = 0
        try:
            provider = self.context.get_using_provider(umo)
            if provider is not None:
                limit = int(
                    provider.provider_config.get("max_context_tokens", 0) or 0
                )
        except Exception:
            limit = 0
        if limit <= 0:
            try:
                cfg = self.context.get_config(umo=umo)
                limit = int(
                    cfg.get("agent_runner", {})
                    .get("config", {})
                    .get("compression", {})
                    .get("fallback_max_tokens", 128000)
                )
            except Exception:
                limit = 128000
        return limit

    @staticmethod
    def _conv_sig_of(convs) -> str:
        parts = []
        for c in sorted(convs, key=lambda x: str(getattr(x, "cid", ""))):
            raw = getattr(c, "history", None)
            raw_len = len(raw) if isinstance(raw, str) else ""
            parts.append(
                "%s:%s:%s:%s"
                % (
                    getattr(c, "cid", ""),
                    _as_int(getattr(c, "updated_at", 0)),
                    _as_int(getattr(c, "token_usage", 0)),
                    raw_len,
                )
            )
        return "|".join(parts)

    async def boot(self):
        """首屏一次取回会话、机器人、第一页历史和轻量侧栏小字（严禁修改模块全局 request）。"""
        try:
            conv_resp = await self.list_conversations()
            if conv_resp.get("status") != "ok":
                return conv_resp
            conv_data = conv_resp.get("data") or {}
            conversations = conv_data.get("conversations") or []
            history = None
            if conversations:
                hist_resp = await self.get_history(cid=conversations[0]["cid"], limit=200)
                if hist_resp.get("status") == "ok":
                    history = hist_resp.get("data")
            life = self.plugin.life
            bots = [{"id": b, "label": life.bots.label_for(b)} for b in life.enabled_bots()]
            master_mood = self._master_mood_summary(life, life._now())
            side_data = None
            try:
                side_resp = await self.side_view()
                if side_resp.get("status") == "ok":
                    side_data = side_resp.get("data")
            except Exception:
                side_data = None
            return _ok({
                "conversations": conversations,
                "conv_sig": conv_data.get("conv_sig", ""),
                "history": history,
                "bots": bots,
                "master_mood": master_mood,
                "side": side_data,
            })
        except Exception as exc:
            logger.error("[super_enhance/ctx] 首屏读取失败", exc_info=True)
            return _err(exc)

    async def side_view(self):
        """侧栏那几项的小字：世界线、家里的吃的和东西（极速轻量计数，绝不重算食物新鲜度模拟）、能力与约定、插曲与消遣（总条数）。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        try:
            now = life._now()
            now_flat = now.replace(tzinfo=None, second=0, microsecond=0)
            store = getattr(life, "things", None)
            money = getattr(life, "money", None)
            companion = getattr(life, "companionship", None)
            world_rev = life.world.revision() if hasattr(life.world, "revision") else 0
            skey = (
                now_flat.strftime("%Y-%m-%d %H:%M"),
                world_rev,
                _mtime_ns(store.path) if (store is not None and hasattr(store, "path")) else 0,
                _mtime_ns(life.frame_store.path) if hasattr(life, "frame_store") else 0,
                _mtime_ns(life.frame_archive.path) if hasattr(life, "frame_archive") else 0,
                _mtime_ns(money.path) if (money is not None and hasattr(money, "path")) else 0,
                _mtime_ns(life.data_dir / "abilities.json"),
                _mtime_ns(life.data_dir / "promises.json"),
                _mtime_ns(life.data_dir / "trainings.json"),
                _mtime_ns(life.data_dir / "daily_seeds.json"),
                _mtime_ns(Path(companion.path)) if (companion is not None and getattr(companion, "path", None)) else 0,
            )
            cached = getattr(self, "_side_cache", None)
            if cached is not None and cached[0] == skey:
                return _ok(cached[1])

            def _build_side() -> dict[str, Any]:
                out: dict[str, Any] = {}
                try:
                    out["world"] = {"mode": "live", "last_step": life.world.last_step()}
                except Exception:
                    logger.warning("[super_enhance/ctx] 侧栏：世界线状态没取到", exc_info=True)
                if store is not None:
                    try:
                        if hasattr(store, "count_active"):
                            fn, on = store.count_active(now_flat)
                        else:
                            shelf = store.view(now_flat)
                            fn = sum(1 for x in shelf.values() if not x.get("ended"))
                            on = 0
                        out["food"] = {"n": fn}
                        out["items"] = {"n": on}
                    except Exception:
                        logger.warning("[super_enhance/ctx] 侧栏：存货件数没取到", exc_info=True)
                try:
                    today = life._today()
                    bots_list = list(life.enabled_bots() or [])
                    out["ledger"] = {
                        "abilities": sum(len(life.abilities.entries(b) or []) for b in bots_list),
                        "promises": sum(
                            1 for x in (life.promises.items() or [])
                            if x.get("status") == "open" and str(x.get("date") or "") >= today
                        ),
                        "trainings": sum(
                            1 for x in (life.trainings.items() or [])
                            if x.get("status") == "open"
                        ),
                    }
                except Exception:
                    logger.warning("[super_enhance/ctx] 侧栏：能力与约定计数没取到", exc_info=True)
                try:
                    frames = life.frame_store.load()
                    out["pools"] = {
                        "n": sum(len(f.get("items") or []) for f in frames),
                        "frames": len(frames),
                    }
                except Exception:
                    logger.warning("[super_enhance/ctx] 侧栏：活动框架条数没取到", exc_info=True)
                if money is not None:
                    try:
                        from .features.life_state.money import round_yuan
                        msnap = money.snapshot(now, life.world)
                        out["money"] = {
                            "accounts": {k: round_yuan(v.get("balance")) for k, v in msnap["accounts"].items()},
                            "open_debts": sum(1 for d in msnap["debts"] if d.get("status") == "open"),
                        }
                    except Exception:
                        logger.warning("[super_enhance/ctx] 侧栏：钱匣状态没取到", exc_info=True)
                try:
                    from .features.life_state.heat import heat_side_summary
                    out["heat"] = heat_side_summary(life, now)
                except Exception:
                    logger.warning("[super_enhance/ctx] 侧栏：家里热源状态没取到", exc_info=True)
                try:
                    out["master_mood"] = self._master_mood_summary(life, now)
                except Exception:
                    logger.warning("[super_enhance/ctx] 侧栏：主人情绪状态没取到", exc_info=True)
                return out

            data = await asyncio.to_thread(_build_side)
            self._side_cache = (skey, data)
            return _ok(data)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 侧栏读取失败", exc_info=True)
            return _err(exc)

    async def pulse(self):
        args = request.args if request is not None else {}
        cid = str(args.get("cid") or "").strip()
        if not cid:
            return _err("缺少 cid")
        conv = await self.manager.get_conversation("", cid)
        if conv is None:
            return _err("会话不存在")
        if not hasattr(self, "_pulse_cache"):
            self._pulse_cache = {}
        raw = getattr(conv, "history", None)
        raw_mark = (len(raw), hash(raw)) if isinstance(raw, str) else None
        key = (int(conv.updated_at or 0), _as_int(conv.token_usage), raw_mark)
        life = self.plugin.life
        data_dir = life.data_dir
        today = life._today()
        versions = {
            "world": _mtime_ns(data_dir / "world" / (today + ".json")),
            "state": _mtime_ns(data_dir / "world_state.json"),
            "things": _mtime_ns(data_dir / "things.json"),
            "pools": max(_mtime_ns(data_dir / "frames.json"), _mtime_ns(data_dir / "frame_archive.json")),
            "seeds": _mtime_ns(data_dir / "daily_seeds.json"),
            "money": _mtime_ns(data_dir / "money.json"),
            "requests": _mtime_ns(data_dir / "request_snapshots" / "index.json"),
        }
        convs = await self.manager.get_conversations()
        conv_sig = self._conv_sig_of(convs)
        conversations_changed = getattr(self, "_conv_sig", None) != conv_sig
        self._conv_sig = conv_sig
        old = self._pulse_cache.get(cid)
        if old is not None and raw_mark is not None and old.get("key") == key:
            return _ok({
                "total": old["total"],
                "last": old["last"],
                "versions": versions,
                "changed": False,
                "conv_sig": conv_sig,
                "conversations_changed": conversations_changed,
            })
        history = _history_of(raw)
        last = history[-1] if history else None
        sig = ""
        if last is not None:
            sig = _item_sig(last)
        state = {
            "key": key,
            "total": len(history),
            "last": {"i": len(history) - 1, "sig": sig} if last is not None else None,
        }
        if raw_mark is not None:
            self._pulse_cache[cid] = state
        return _ok({
            "total": state["total"],
            "last": state["last"],
            "versions": versions,
            "changed": True,
            "conv_sig": conv_sig,
            "conversations_changed": conversations_changed,
        })

    async def stream(self):
        """实时推送（SSE）：挂着等 live 的通知，来一批推一条 {topics, runs}；没动静时每 LIVE_PING_SECONDS 秒发一条 ping。
        连上先发一条 hello，网页收到了才算连上（中间的 CDN 要是把推送攒着不发，网页收不到就照旧轮询）。"""
        from starlette.responses import StreamingResponse

        def frame(event: str, data: Any) -> str:
            return "event: %s\ndata: %s\n\n" % (event, json.dumps(data, ensure_ascii=False, default=str))

        async def events():
            queue = live.listen()
            logger.info("[super_enhance/ctx] 网页实时推送连上了（现在 %d 个）", len(live._queues))
            try:
                yield "retry: 3000\n\n" + frame("hello", {})
                while True:
                    try:
                        first = await asyncio.wait_for(queue.get(), timeout=LIVE_PING_SECONDS)
                    except asyncio.TimeoutError:
                        yield frame("ping", {})
                        continue
                    await asyncio.sleep(LIVE_BATCH_SECONDS)
                    batch = [first]
                    while not queue.empty():
                        batch.append(queue.get_nowait())
                    topics, runs = set(), []
                    for topic, payload in batch:
                        if topic == "run":
                            runs.append(payload)
                        else:
                            topics.add(topic)
                    yield frame("change", {"topics": sorted(topics), "runs": runs})
            finally:
                live.stop(queue)
                logger.info("[super_enhance/ctx] 网页实时推送断开（还剩 %d 个）", len(live._queues))

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
        )

    def _install_live(self) -> None:
        """实时推送的两头：记下事件循环和数据目录（数据文件存完 jsonio 会喊），再包住数据库里写会话的几个方法。"""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = asyncio.get_event_loop()
        live.bind(loop, self.data_dir)
        db = getattr(self.manager, "db", None)
        if db is None:
            logger.warning("[super_enhance/ctx] 找不到会话数据库，会话变化不推送")
            return

        def wrap(orig):
            async def wrapper(*args, **kwargs):
                result = await orig(*args, **kwargs)
                live.notify("conv")
                return result
            return wrapper

        for name in _CONV_WRITES:
            if hasattr(type(db), name):
                self._live_patches.patch(type(db), name, wrap, marker="_super_enhance_live_orig")

    def close(self) -> None:
        """插件停用时撤掉包在数据库上的那几层，后台还在跑的手动补写也停掉。"""
        self._live_patches.uninstall()
        for task in self._runs.values():
            if not task.done():
                task.cancel()

    # ------------------------------------------------------------------ 路由
    async def list_conversations(self):
        try:
            convs = await self.manager.get_conversations()
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取会话列表失败", exc_info=True)
            return _err(exc)

        items = []
        for conv in convs:
            count, stats = self._list_stats(conv)
            texts_chars = stats["text_chars"]
            thinks_chars = stats["think_chars"]
            items.append(
                {
                    "cid": conv.cid,
                    "umo": conv.user_id,
                    "platform": conv.platform_id,
                    "persona_id": conv.persona_id or "",
                    "title": conv.title or "",
                    "items": count,
                    "chars": texts_chars + thinks_chars,
                    "text_chars": texts_chars,
                    "think_chars": thinks_chars,
                    "token_usage": _as_int(conv.token_usage),
                    "estimate_tokens": stats["estimate_tokens"],
                    "updated_at": _as_int(conv.updated_at),
                }
            )
        items.sort(key=lambda x: x["updated_at"], reverse=True)
        return _ok({"conversations": items, "conv_sig": self._conv_sig_of(convs)})

    @staticmethod
    def _tool_names(history: list[dict]) -> dict[str, str]:
        names = {}
        for item in history:
            for call in item.get("tool_calls") or []:
                if isinstance(call, dict) and call.get("id"):
                    names[str(call["id"])] = str((call.get("function") or {}).get("name") or "")
        return names

    def _history_row(self, item: dict, index: int, tool_names: dict[str, str], drawer):
        texts, thinks, images = _text_parts(item)
        pictures = _pictures(item)
        calls = []
        for call in item.get("tool_calls") or []:
            if not isinstance(call, dict):
                continue
            fn = call.get("function") or {}
            calls.append(
                {
                    "id": str(call.get("id") or ""),
                    "name": str(fn.get("name") or ""),
                    "arguments": str(fn.get("arguments") or ""),
                }
            )
        text = "\n".join(texts)
        reason = "\n".join(thinks)
        tool_id = str(item.get("tool_call_id") or "")
        drawn = []
        if (
            drawer is not None
            and tool_names.get(tool_id) in ("show_view", "draw_image")
            and (text.startswith("画面已就绪：") or text.startswith("画好了："))
        ):
            # 画面的原图不在历史里（存成文件了）：呈现好的那条回包下面按编号显示存着的小图，换图、删图走 ctx/drawn
            for image_id in dict.fromkeys(re.findall(r"img\d+", text.split("。", 1)[0])):
                if drawer.is_deleted(image_id):
                    drawn.append({"id": image_id, "deleted": True})
                else:
                    drawn.append({"id": image_id, "pic": DRAWN_PIC_PREFIX + image_id})
        content = item.get("content")
        if isinstance(content, str):
            editable = True
        elif isinstance(content, list):
            editable = any(
                isinstance(part, dict)
                and str(part.get("type") or "").lower() in ("text", "plain")
                for part in content
            )
        else:
            editable = False
        return {
                "i": index,
                "role": str(item.get("role") or ""),
                "text": text,
                "think": reason,
                "think_editable": bool(reason)
                or isinstance(item.get("reasoning_content"), str)
                or str(item.get("role") or "") == "assistant",
                "images": images,
                "pictures": self._picture_refs(pictures),
                "drawn": drawn,
                "tool_calls": calls,
                "tool_call_id": tool_id,
                "tool_name": tool_names.get(tool_id, ""),
                "stamp": _stamp_of(text) or _stamp_of(reason),
                "chars": len(text) + len(reason),
                "editable": editable,
        }

    def _mood_judge_quota(self) -> dict | None:
        """返回决策模型情绪裁判的本地配额快照（不含敏感 URL）。"""
        life = getattr(self.plugin, "life", None)
        judge = getattr(life, "mood_judge", None) if life is not None else None
        if judge is None or not hasattr(judge, "quota_status"):
            return None
        try:
            return judge.quota_status()
        except Exception:
            return None

    def _attach_mood_judges(self, umo: str, items: list[dict]) -> None:
        """为上下文页的每条用户消息匹配对应的情绪裁判记录（仅按同会话+同日分钟窗+正文对齐）。"""
        life = getattr(self.plugin, "life", None)
        judge = getattr(life, "mood_judge", None) if life is not None else None
        if judge is None or not hasattr(judge, "recent_logs") or not umo or not items:
            return
        try:
            logs = judge.recent_logs(umo)
        except Exception:
            return
        if not logs:
            return

        def _norm_msg(raw: str) -> str:
            s = text_utils.strip_stamps(str(raw or ""))
            s = text_utils.strip_inline_system(s)
            return re.sub(r"\s+", "", s)

        def _mmdd_hm_to_mins(stamp: str) -> tuple[str, int] | None:
            m = re.match(r"^(\d{2}-\d{2})\s+(\d{2}):(\d{2})$", str(stamp or "").strip())
            if not m:
                return None
            return m.group(1), int(m.group(2)) * 60 + int(m.group(3))

        prepared: list[tuple[dict, tuple[str, int] | None, list[tuple[str, str]]]] = []
        for rec in logs:
            at_full = str(rec.get("at") or "")
            at_key = _mmdd_hm_to_mins(at_full[5:16]) if len(at_full) >= 16 else None
            msg_pairs: list[tuple[str, str]] = []
            for m in rec.get("messages") or []:
                if not isinstance(m, dict):
                    continue
                nm = _norm_msg(str(m.get("text") or ""))
                if nm:
                    msg_pairs.append((nm, str(m.get("time") or "").strip()))
            if msg_pairs:
                prepared.append((rec, at_key, msg_pairs))
        if not prepared:
            return

        for row in items:
            if row.get("role") != "user":
                continue
            body_norm = _norm_msg(str(row.get("text") or ""))
            if not body_norm:
                continue
            row_key = _mmdd_hm_to_mins(str(row.get("stamp") or ""))
            best_rec = None
            best_diff = 999999
            for rec, at_key, msg_pairs in reversed(prepared):
                text_hit = False
                msg_hm = ""
                for nm, m_time in msg_pairs:
                    if body_norm == nm or (len(nm) >= 12 and body_norm.startswith(nm[:60])) or (len(body_norm) >= 12 and nm.startswith(body_norm[:60])):
                        text_hit = True
                        msg_hm = m_time
                        break
                if not text_hit:
                    continue
                if row_key is not None and at_key is not None:
                    # 允许跨午夜 ±4 分钟与常规 ±5 分钟窗口
                    if row_key[0] == at_key[0]:
                        diff = abs(at_key[1] - row_key[1])
                        if msg_hm and len(msg_hm) == 5 and msg_hm[2] == ":":
                            try:
                                m_min = int(msg_hm[:2]) * 60 + int(msg_hm[3:5])
                                diff = min(diff, abs(m_min - row_key[1]))
                            except ValueError:
                                pass
                    else:
                        diff = 9999
                    if diff > 5:
                        continue
                else:
                    diff = 0
                if diff < best_diff:
                    best_diff = diff
                    best_rec = rec
                    if diff == 0:
                        break
            if best_rec is not None:
                row["mood_judge"] = {
                    "at": str(best_rec.get("at") or ""),
                    "engine": str(best_rec.get("engine") or "decisions"),
                    "model": str(best_rec.get("model") or ""),
                    "elapsed": best_rec.get("elapsed"),
                    "bot_label": str(best_rec.get("bot_label") or ""),
                    "peer_label": str(best_rec.get("peer_label") or ""),
                    "cur_self": int(best_rec.get("cur_self") or 0),
                    "cur_peer": int(best_rec.get("cur_peer") or 0),
                    "self_new": best_rec.get("self_new"),
                    "peer_new": best_rec.get("peer_new"),
                    "metrics": best_rec.get("metrics") or {},
                    "reason": str(best_rec.get("reason") or ""),
                    "batch_size": len(best_rec.get("messages") or []),
                }

    async def get_history(self, *, cid: str | None = None, limit: int | None = None, end: int | None = None):
        args = request.args if request is not None else {}
        if cid is None:
            cid = str(args.get("cid") or "").strip()
        else:
            cid = str(cid or "").strip()
        if not cid:
            return _err("缺少 cid")
        if limit is None:
            try:
                limit = int(args.get("limit") or _DEFAULT_PAGE_SIZE)
            except Exception:
                limit = _DEFAULT_PAGE_SIZE
        limit = max(1, min(2000, int(limit)))
        if end is None:
            try:
                end = int(args.get("end") or 0)
            except Exception:
                end = 0
        else:
            end = int(end or 0)

        try:
            conv, history = await self._load(cid)
        except Exception as exc:
            return _err(exc)

        total = len(history)
        end = total if end <= 0 or end > total else end
        start = max(0, end - limit)
        tool_names = self._tool_names(history)

        drawer = getattr(self.plugin, "image_gen", None)
        items = [self._history_row(history[index], index, tool_names, drawer) for index in range(start, end)]
        self._attach_mood_judges(str(conv.user_id or ""), items)
        return _ok(
            {
                "cid": cid,
                "umo": conv.user_id,
                "platform": conv.platform_id,
                "persona_id": conv.persona_id or "",
                "total": total,
                "start": start,
                "end": end,
                "has_more": start > 0,
                "estimate_tokens": self._conversation_stats(conv, history)["estimate_tokens"],
                "token_usage": _as_int(conv.token_usage),
                "last_sig": _last_sig(history),
                "content_max": self._limit_tokens(conv.user_id),
                "open_tool_calls": _open_tool_calls(history),
                "mood_judge_quota": self._mood_judge_quota(),
                "items": items,
            }
        )

    async def delete_items(self):
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        cid = str(payload.get("cid") or "").strip()
        raw_indexes = payload.get("indexes") or []
        if not cid:
            return _err("缺少 cid")
        indexes: set[int] = set()
        for value in raw_indexes:
            try:
                indexes.add(int(value))
            except Exception:
                return _err("序号格式错误: %r" % (value,))
        if not indexes:
            return _err("没有选中任何条目")

        async with history_io.hold_lock(cid):
            try:
                conv, history = await self._load(cid)
            except Exception as exc:
                return _err(exc)
            total = len(history)
            bad = sorted(i for i in indexes if i < 0 or i >= total)
            if bad:
                return _err("序号越界: %s" % bad)

            backup = self._backup(cid, history)
            kept = [item for idx, item in enumerate(history) if idx not in indexes]
            extra, kept = _prune_orphans(kept)
            try:
                tokens = await self._save(conv, kept)
            except Exception as exc:
                logger.error("[super_enhance/ctx] 删除写回失败", exc_info=True)
                return _err(exc)
        forgot = self._forget_raw(conv, [history[i] for i in sorted(indexes)])
        logger.info(
            "[super_enhance/ctx] 删除 %d 条（连带 %d），%s 现存 %d 条；原始消息副本跟着删 %d 条",
            len(indexes),
            extra,
            cid,
            len(kept),
            forgot,
        )
        return _ok(
            {
                "removed": len(indexes),
                "removed_extra": extra,
                "total": len(kept),
                "estimate_tokens": tokens,
                "token_usage": tokens,
                "last_sig": _last_sig(kept),
                "open_tool_calls": _open_tool_calls(kept),
                "backup": backup,
            }
        )

    def _forget_raw(self, conv, removed: list) -> int:
        """网页上删掉的消息，原始消息副本里同一条也删掉。

        主动对话列「你今天主动发过的话」、算主人回没回，读的是副本不是历史（2026-10-22：删了还被她看见）。
        """
        life = getattr(self.plugin, "life", None)
        raw_log = getattr(life, "raw_log", None)
        if raw_log is None:
            return 0
        umo = str(getattr(conv, "user_id", "") or "")
        count = 0
        for message in removed:
            role = message.get("role") if isinstance(message, dict) else None
            if role not in ("user", "assistant"):
                continue
            raw = text_of(message)
            try:
                count += raw_log.forget(umo, role, clean_message(role, raw), time_of(raw))
            except Exception:
                logger.warning("[super_enhance/ctx] 原始消息副本跟着删失败", exc_info=True)
        return count

    async def edit_item(self):
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        cid = str(payload.get("cid") or "").strip()
        if not cid:
            return _err("缺少 cid")
        try:
            index = int(payload.get("index"))
        except Exception:
            return _err("缺少序号")
        text = payload.get("text")
        think = payload.get("think")
        images = payload.get("images")  # 这条最后要留下的图（data URI，按先后）；不给就不动图
        has_text = isinstance(text, str)
        has_think = isinstance(think, str)
        has_images = isinstance(images, list)
        if not has_text and not has_think and not has_images:
            return _err("缺少正文、思考链或图片")
        if has_images and len(images) > _IMAGES_PER_ITEM:
            return _err("一条最多放 %d 张图" % _IMAGES_PER_ITEM)

        async with history_io.hold_lock(cid):
            try:
                conv, history = await self._load(cid)
            except Exception as exc:
                return _err(exc)
            if index < 0 or index >= len(history):
                return _err("序号越界: %d" % index)

            item = dict(history[index])
            if has_images:
                if str(item.get("role") or "") not in ("user", "assistant"):
                    return _err("只有主人和她的消息能放图")
                # 留着的图网页只传编号，按这条自己存着的图认回来；新加的才是 data URI
                own = {_picture_id(url): url for url in _pictures(item)}
                kept = []
                for raw in images:
                    ref = str((raw.get("id") if isinstance(raw, dict) else raw) or "")
                    url = own.get(ref) or _shrink_image(ref)
                    if url is None:
                        return _err("有一张图认不出来（只认 jpg / png / webp 这类图片），刷新页面再改")
                    kept.append(url)
                images = kept
            changed = False
            if has_text:
                changed = _apply_text(item, text) or changed
            if has_think:
                changed = _apply_think(item, think) or changed
            if has_images:
                changed = _apply_images(item, images) or changed
            if not changed:
                return _err("这条没有可改的内容")

            self._backup(cid, history)
            history[index] = item
            try:
                tokens = await self._save(conv, history)
            except Exception as exc:
                logger.error("[super_enhance/ctx] 编辑写回失败", exc_info=True)
                return _err(exc)
        logger.info(
            "[super_enhance/ctx] 编辑第 %d 条（正文=%s 思考链=%s 图=%s），%s",
            index,
            has_text,
            has_think,
            len(images) if has_images else "不动",
            cid,
        )
        drawer = getattr(self.plugin, "image_gen", None)
        return _ok(
            {
                "index": index,
                "chars": len(text or "") + len(think or ""),
                "estimate_tokens": tokens,
                "token_usage": tokens,
                "total": len(history),
                "last_sig": _last_sig(history),
                "open_tool_calls": _open_tool_calls(history),
                "item": self._history_row(item, index, self._tool_names(history), drawer),
            }
        )

    async def edit_drawn(self):
        """她画的图（按编号，存在图片文件夹里）：changes = [{"id": "img3", "image": data URI} 换一张 / {"id", "delete": true} 删掉]。"""
        payload = await request.get_json(silent=True) or {}
        changes = payload.get("changes") if isinstance(payload, dict) else None
        if not isinstance(changes, list) or not changes:
            return _err("缺少要改的图")
        drawer = getattr(self.plugin, "image_gen", None)
        if drawer is None:
            return _err("画图没装上")
        done, failed = [], []
        for change in changes:
            image_id = str((change or {}).get("id") or "").strip().lower() if isinstance(change, dict) else ""
            if not re.fullmatch(r"img\d+", image_id):
                failed.append("编号不对：%s" % image_id)
                continue
            if change.get("delete"):
                why = drawer.delete_image(image_id)
            else:
                why = drawer.replace_image(image_id, str(change.get("image") or ""))
            (failed if why else done).append(why or image_id)
        if failed and not done:
            return _err("；".join(failed))
        return _ok({"done": done, "failed": failed})

    async def clear_think(self):
        """删思考链：给了 indexes 只删这几条的，没给就删整段对话的（先备份，能用「撤销」退回）。"""
        payload = await request.get_json(silent=True) or {}
        cid = str((payload or {}).get("cid") or "").strip() if isinstance(payload, dict) else ""
        if not cid:
            return _err("缺少 cid")
        async with history_io.hold_lock(cid):
            try:
                conv, history = await self._load(cid)
            except Exception as exc:
                return _err(exc)
            wanted = None
            if isinstance(payload.get("indexes"), list):
                wanted = {_as_int(x, -1) for x in payload["indexes"]}
                if not wanted or any(i < 0 or i >= len(history) for i in wanted):
                    return _err("序号越界，刷新一下再试")
            cleared = 0
            new_history = []
            for pos, raw in enumerate(history):
                item = dict(raw)
                if (wanted is None or pos in wanted) and _apply_think(item, ""):
                    cleared += 1
                    # 只剩思考的条目删完会变空：带 tool_calls 的置 None，其余留一段空正文
                    if isinstance(item.get("content"), list) and not item["content"]:
                        item["content"] = None if item.get("tool_calls") else [{"type": "text", "text": ""}]
                new_history.append(item)
            if not cleared:
                return _err("选中的条目里没有思考链" if wanted is not None else "这段对话里没有思考链")
            self._backup(cid, history)
            try:
                tokens = await self._save(conv, new_history)
            except Exception as exc:
                logger.error("[super_enhance/ctx] 清空思考链写回失败", exc_info=True)
                return _err(exc)
        logger.info("[super_enhance/ctx] 清空思考链：%d 条，%s", cleared, cid)
        return _ok({"cleared": cleared, "estimate_tokens": tokens})

    # ------------------------------------------------------------ 新增条目
    async def append_item(self):
        """往历史里加一条：普通消息 / 带头思考的 assistant / toolcall（可连回包一起）。"""
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        cid = str(payload.get("cid") or "").strip()
        if not cid:
            return _err("缺少 cid")
        role = str(payload.get("role") or "user").strip().lower()
        if role not in ("user", "assistant", "tool"):
            return _err("角色只能是 user / assistant / tool")
        text = str(payload.get("text") or "")
        think = str(payload.get("think") or "")
        calls = payload.get("tool_calls") or []
        if not isinstance(calls, list):
            return _err("tool_calls 格式错误")
        tool_output = str(payload.get("tool_output") or "")
        tool_call_id = str(payload.get("tool_call_id") or "").strip()
        try:
            after = int(payload.get("after", -1))
        except Exception:
            after = -1

        async with history_io.hold_lock(cid):
            try:
                conv, history = await self._load(cid)
            except Exception as exc:
                return _err(exc)
            total = len(history)
            if after < -1 or after >= total:
                return _err("插入位置越界: %d" % after)

            # 现有还没配对的 tool_call（给 role=tool 用）
            open_ids = _open_tool_calls(history)

            new_items: list[dict] = []
            if role == "user":
                if not text:
                    return _err("user 消息得有正文")
                new_items.append({"role": "user", "content": [{"type": "text", "text": text}]})
            elif role == "assistant":
                content: list[dict] = []
                if think:
                    content.append({"type": "think", "think": think})
                if text:
                    content.append({"type": "text", "text": text})
                item: dict = {"role": "assistant", "content": content}
                made_calls = []
                for raw in calls[:1]:
                    if not isinstance(raw, dict):
                        continue
                    name = str(raw.get("name") or "").strip()
                    if not name:
                        continue
                    call_id = str(raw.get("id") or "").strip() or _new_tool_call_id()
                    made_calls.append(
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": str(raw.get("arguments") or "{}"),
                            },
                        }
                    )
                if made_calls:
                    item["tool_calls"] = made_calls
                if not content and not made_calls:
                    return _err("assistant 消息得有点内容")
                new_items.append(item)
                for call in made_calls:
                    if tool_output:
                        new_items.append(
                            {
                                "role": "tool",
                                "tool_call_id": call["id"],
                                "content": [{"type": "text", "text": tool_output}],
                            }
                        )
            else:  # tool
                if not text:
                    return _err("tool 回包得有正文")
                if not tool_call_id:
                    if len(open_ids) == 1:
                        tool_call_id = open_ids[0]["id"]
                    elif not open_ids:
                        return _err("没有等待回包的 toolcall，先加一条 assistant 的 toolcall")
                    else:
                        return _err("有好几个等待回包的 toolcall，得指定配哪一个")
                if tool_call_id not in {x["id"] for x in open_ids}:
                    return _err("tool_call_id 找不到对应的 toolcall：%s" % tool_call_id)
                new_items.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call_id,
                        "content": [{"type": "text", "text": text}],
                    }
                )

            backup = self._backup(cid, history)
            pos = total if after < 0 else after + 1
            merged = history[:pos] + new_items + history[pos:]
            try:
                tokens = await self._save(conv, merged)
            except Exception as exc:
                logger.error("[super_enhance/ctx] 新增写回失败", exc_info=True)
                return _err(exc)
        logger.info(
            "[super_enhance/ctx] 新增 %d 条（%s）到第 %d 条后，%s 现存 %d 条",
            len(new_items),
            role,
            pos - 1,
            cid,
            len(merged),
        )
        tool_names = self._tool_names(merged)
        drawer = getattr(self.plugin, "image_gen", None)
        return _ok(
            {
                "added": len(new_items),
                "role": role,
                "start": pos,
                "total": len(merged),
                "estimate_tokens": tokens,
                "token_usage": tokens,
                "last_sig": _last_sig(merged),
                "open_tool_calls": _open_tool_calls(merged),
                "items": [
                    self._history_row(row, pos + offset, tool_names, drawer)
                    for offset, row in enumerate(new_items)
                ],
                "backup": backup,
            }
        )

    async def undo_last(self):
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        cid = str(payload.get("cid") or "").strip()
        if not cid:
            return _err("缺少 cid")
        try:
            cid = _validate_safe_cid(cid)
        except ValueError as exc:
            return _err(exc)
        async with history_io.hold_lock(cid):
            try:
                conv, _ = await self._load(cid)
            except Exception as exc:
                return _err(exc)
            files = self._backups_of(cid)
            if not files:
                return _err("没有可撤销的备份")
            path = files[-1]
            try:
                history = _history_of(path.read_text(encoding="utf-8"))
            except Exception as exc:
                return _err("备份读取失败: %s" % exc)
            try:
                tokens = await self._save(conv, history)
            except Exception as exc:
                logger.error("[super_enhance/ctx] 撤销写回失败", exc_info=True)
                return _err(exc)
            try:
                path.unlink()
            except Exception:
                logger.warning("[super_enhance/ctx] 删除已用备份失败: %s", path)
        logger.info("[super_enhance/ctx] 撤销删除，%s 恢复 %d 条", cid, len(history))
        return _ok(
            {
                "total": len(history),
                "estimate_tokens": tokens,
                "remaining_undo": len(self._backups_of(cid)),
            }
        )

    # -------------------------------------------------------- 真实请求快照
    def _snapshot_store(self):
        feature = getattr(self.plugin, "snapshot", None)
        if feature is None:
            return None
        if not bool(getattr(feature, "enabled", True)):
            return None
        return getattr(feature, "store", None)

    async def list_requests(self):
        args = request.args if request is not None else {}
        umo = str(args.get("umo") or "").strip()
        try:
            limit = int(args.get("limit") or 30)
        except Exception:
            limit = 30
        store = self._snapshot_store()
        if store is None:
            return _ok({"items": [], "disabled": True})
        try:
            items = await asyncio.to_thread(store.list, umo, limit)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取快照列表失败", exc_info=True)
            return _err(exc)
        path = self.data_dir / "request_snapshots" / "index.json"
        version = path.stat().st_mtime_ns if path.exists() else 0
        return _ok({"items": items, "disabled": False, "version": version})

    async def request_tools(self):
        """只回一份快照里的工具定义；页面不再为了工具列表读整份请求快照。"""
        args = request.args if request is not None else {}
        rid = str(args.get("id") or "").strip()
        umo = str(args.get("umo") or "").strip()
        store = self._snapshot_store()
        if store is None:
            return _ok({"id": "", "tools": [], "disabled": True})
        try:
            if not rid:
                if not umo:
                    return _err("缺少 umo")
                items = await asyncio.to_thread(store.list, umo, 1)
                if not items:
                    return _ok({"id": "", "tools": [], "disabled": False})
                rid = str((items[0] or {}).get("id") or "")
            tcache = getattr(self, "_req_tools_cache", None)
            if not isinstance(tcache, OrderedDict):
                tcache = OrderedDict()
                self._req_tools_cache = tcache
            if rid in tcache:
                tcache.move_to_end(rid)
                return _ok({"id": rid, "tools": tcache[rid], "disabled": False})
            rcache = getattr(self, "_req_cache", None)
            if isinstance(rcache, OrderedDict) and rid in rcache:
                tools = rcache[rid].get("tools")
                tools_list = tools if isinstance(tools, list) else []
                tcache[rid] = tools_list
                tcache.move_to_end(rid)
                return _ok({"id": rid, "tools": tools_list, "disabled": False})
            data = await asyncio.to_thread(store.load, rid)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取工具列表失败", exc_info=True)
            return _err(exc)
        if data is None:
            return _ok({"id": rid, "tools": [], "disabled": False})
        tools = data.get("tools") if isinstance(data, dict) else []
        tools_list = tools if isinstance(tools, list) else []
        tcache[rid] = tools_list
        tcache.move_to_end(rid)
        while len(tcache) > 32:
            tcache.popitem(last=False)
        return _ok({"id": rid, "tools": tools_list, "disabled": False})

    async def get_request(self):
        args = request.args if request is not None else {}
        rid = str(args.get("id") or "").strip()
        if not rid:
            return _err("缺少快照 id")
        store = self._snapshot_store()
        if store is None:
            return _err("真实请求快照未启用")
        rcache = getattr(self, "_req_cache", None)
        if not isinstance(rcache, OrderedDict):
            rcache = OrderedDict()
            self._req_cache = rcache
        if rid in rcache:
            rcache.move_to_end(rid)
            return _ok(rcache[rid])
        try:
            data = await asyncio.to_thread(store.load, rid)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取快照失败", exc_info=True)
            return _err(exc)
        if data is None:
            return _err("快照不存在或已被清理（只保留最近 200 份）")
        out = dict(data)
        out.pop("contexts", None)
        rcache[rid] = out
        rcache.move_to_end(rid)
        while len(rcache) > 32:
            rcache.popitem(last=False)
        return _ok(out)

    # ------------------------------------------------------------ 能力与约定
    async def get_ledger(self):
        """能力清单（每个角色一份）+ 在练的事 + 最近的约定（事件账本已停用，保留空列表兼容）。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        try:
            today = life._today()
            bots = []
            for bot in life.enabled_bots() or []:
                bots.append(
                    {
                        "id": bot,
                        "label": life.bots.label_for(bot),
                        "abilities": life.abilities.entries(bot),
                    }
                )
            promises = sorted(
                life.promises.items(),
                key=lambda x: (x.get("date") or "", x.get("time") or "99:99"),
            )
            trainings = []
            for bot in life.enabled_bots() or []:
                await life.settle_trainings(bot)
            for item in life.trainings.items():
                row = dict(item)
                row["label"] = life.bots.label_for(item.get("bot"))
                try:
                    row["progress"] = life.training_progress(item).to_dict()
                except Exception:
                    row["progress"] = {}
                trainings.append(row)
            trainings.sort(key=lambda x: (x.get("status") != "open", -int(str(x.get("id") or 0) or 0)))
            events_book = getattr(life, "events", None)
            events = list(events_book.items()) if events_book is not None and callable(getattr(events_book, "items", None)) else []
            return _ok(
                {
                    "today": today,
                    "abilities_enabled": bool(life.abilities_enabled),
                    "promise_enabled": bool(life.promise_enabled),
                    "training_enabled": bool(life.training_enabled),
                    "bots": bots,
                    "promises": promises,
                    "trainings": trainings,
                    "events": events,
                }
            )
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取能力与约定失败", exc_info=True)
            return _err(exc)

    async def edit_ledger(self):
        """kind=ability：add / update / delete；kind=promise：done / cancel / reopen / delete。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        kind = str(payload.get("kind") or "").strip()
        action = str(payload.get("action") or "").strip()
        try:
            if kind == "ability":
                bot = str(payload.get("bot") or "").strip()
                if not bot:
                    raise ValueError("缺少 bot")
                if action == "add":
                    item, created = life.abilities.add(
                        bot, payload.get("text"), "web", str(payload.get("since") or "")
                    )
                    if not created:
                        raise ValueError("这一条已经有了")
                elif action == "update":
                    item = life.abilities.update(
                        bot,
                        str(payload.get("id") or ""),
                        payload.get("text"),
                        str(payload.get("since") or ""),
                    )
                elif action == "delete":
                    if not life.abilities.delete(bot, str(payload.get("id") or "")):
                        raise ValueError("找不到这一条")
                    item = None
                else:
                    raise ValueError("不支持的操作：%s" % action)
            elif kind == "promise":
                pid = str(payload.get("id") or "")
                if action == "delete":
                    before = life.promises.get(pid)
                    if not life.promises.delete(pid):
                        raise ValueError("找不到这条约定")
                    item = None
                    await self._resync_promise_day(life, before)
                elif action in ("done", "cancel", "reopen"):
                    status = {"done": "done", "cancel": "cancelled", "reopen": "open"}[action]
                    item = life.promises.set_status(pid, status)
                    # 今天的约定状态变了：重排相关角色今天的主动对话
                    await self._resync_promise_day(life, item)
                else:
                    raise ValueError("不支持的操作：%s" % action)
            elif kind == "training":
                item = await self._edit_training(life, action, payload)
            else:
                raise ValueError("kind 只能是 ability / promise / training")
        except Exception as exc:
            return _err(exc)
        self._invalidate_view_caches("side")
        logger.info(
            "[super_enhance/ctx] web 编辑%s：%s",
            {"ability": "能力清单", "promise": "约定", "training": "在练的事"}.get(kind, kind),
            action,
        )
        return _ok({"item": item})

    @staticmethod
    async def _edit_training(life, action: str, payload: dict):
        """在练的事：add / update / done / cancel / reopen / delete。"""
        from .features.life_state.ledger import parse_hours

        def hours(key: str, label: str):
            raw = payload.get(key)
            if raw is None or str(raw).strip() == "":
                return None
            val = parse_hours(raw, label)
            if val is None:
                raise ValueError("%s格式不对：%s" % (label, raw))
            return val

        tid = str(payload.get("id") or "")
        if action == "add":
            bot = str(payload.get("bot") or "").strip()
            if not bot:
                raise ValueError("缺少 bot")
            need = hours("need_hours", "要练多久")
            if not need:
                raise ValueError("要练多久没填")
            item = life.trainings.add(
                bot,
                payload.get("what"),
                payload.get("standard") or "",
                need,
                arrangement=payload.get("arrangement") or "",
                base_hours=hours("base_hours", "已经练了多久") or 0.0,
                ability_after=payload.get("ability_after") or "",
                replaces=payload.get("replaces") or "",
                source="web",
                created=life._now().strftime("%Y-%m-%d %H:%M"),
            )
        else:
            item = life.trainings.get(tid)
            if item is None:
                raise ValueError("找不到这一条")
            if action == "update":
                item = life.trainings.update(
                    tid,
                    what=payload.get("what"),
                    standard=payload.get("standard"),
                    arrangement=payload.get("arrangement"),
                    need_hours=hours("need_hours", "要练多久"),
                    base_hours=hours("base_hours", "已经练了多久"),
                    ability_after=payload.get("ability_after"),
                    replaces=payload.get("replaces"),
                )
            elif action == "done":
                if item.get("status") != "open":
                    raise ValueError("这件事已经不在练了")
                life._finish_training(item.get("bot"), item, life._now(), "网页标的练成")
            elif action == "cancel":
                life.trainings.set_status(tid, "cancelled", note="网页取消")
            elif action == "reopen":
                # 能力清单里已经写上的那条不动，要撤就在能力清单里删
                life.trainings.set_status(tid, "open")
            elif action == "delete":
                if not life.trainings.delete(tid):
                    raise ValueError("找不到这一条")
                item = {"bot": item.get("bot")}
            else:
                raise ValueError("不支持的操作：%s" % action)
        bot = str((item or {}).get("bot") or payload.get("bot") or "")
        if bot:
            await life.settle_trainings(bot)
            await life._resync_today(bot)
        return item

    @staticmethod
    async def _resync_promise_day(life, item) -> None:
        if not isinstance(item, dict) or item.get("date") != life._today():
            return
        await life_loop.sync_live_jobs(life, item["date"])

    async def money_view(self):
        """钱匣与账本：分账户余额、挂账/待收、全部收支流水。"""
        life = getattr(self.plugin, "life", None)
        if life is None or getattr(life, "money", None) is None:
            return _err("金钱账本未加载")
        try:
            from .features.life_state.money import ACCOUNT_ORDER, KIND_LABELS, fmt_yuan
            now = life._now()
            today = life._today()
            world_rev = life.world.revision() if hasattr(life.world, "revision") else 0
            mpath = getattr(life.money, "path", None)
            mkey = (
                today,
                now.strftime("%Y-%m-%d %H:%M"),
                world_rev,
                _mtime_ns(Path(mpath)) if mpath else 0,
                str(life.cfg.get("world_home") or ""),
            )
            cached = getattr(self, "_money_cache", None)
            if cached is not None and cached[0] == mkey:
                return _ok(cached[1])
            # archive_settled 内部持 MoneyBook._lock 且仅当确有归档变更时才落盘并由 jsonio.save 触发 live 通知，绝不无锁覆写 _data
            life.money.archive_settled(now, life.world)
            snap = life.money.snapshot(now, life.world)
            accs = snap["accounts"]
            acc_labels = {k: str((accs.get(k) or {}).get("label") or k) for k in ACCOUNT_ORDER}
            account_rows = []
            for k in ACCOUNT_ORDER:
                if k in accs:
                    row = dict(accs[k])
                    row["id"] = k
                    row["balance_text"] = fmt_yuan(row.get("balance"))
                    account_rows.append(row)
            who_name = lambda w: "主人" if w == "master" else (life.bots.label_for(w) or w)
            records = []
            for r in reversed(snap["records"]):
                item = dict(r)
                item["kind_label"] = KIND_LABELS.get(r.get("kind"), r.get("kind") or "")
                item["account_label"] = acc_labels.get(r.get("account") or "", r.get("account") or "")
                item["from_label"] = acc_labels.get(r.get("from_account") or "", r.get("from_account") or "")
                item["to_label"] = acc_labels.get(r.get("to_account") or "", r.get("to_account") or "")
                item["who_label"] = who_name(r.get("who") or "") if r.get("who") else ""
                item["amount_text"] = fmt_yuan(r.get("amount"))
                if r.get("after_balance") is not None:
                    item["after_balance_text"] = fmt_yuan(r.get("after_balance"))
                if r.get("from_after") is not None:
                    item["from_after_text"] = fmt_yuan(r.get("from_after"))
                if r.get("to_after") is not None:
                    item["to_after_text"] = fmt_yuan(r.get("to_after"))
                records.append(item)
            data = {
                "today": today,
                "home": str(life.cfg.get("world_home") or ""),
                "total_cash": snap["total_cash"],
                "home_and_girls_cash": snap["home_and_girls_cash"],
                "accounts": account_rows,
                "debts": snap["debts"],
                "records": records,
            }
            mkey2 = (
                today,
                now.strftime("%Y-%m-%d %H:%M"),
                world_rev,
                _mtime_ns(Path(mpath)) if mpath else 0,
                str(life.cfg.get("world_home") or ""),
            )
            self._money_cache = (mkey2, data)
            return _ok(data)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取钱匣与账本失败", exc_info=True)
            return _err(exc)

    async def money_edit(self):
        """手动调账 / 记流水 / 删流水 / 管欠账。"""
        life = getattr(self.plugin, "life", None)
        if life is None or getattr(life, "money", None) is None:
            return _err("金钱账本未加载")
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        action = str(payload.get("action") or "").strip()
        now = life._now()
        try:
            if action == "set_balance":
                raw_bal = payload.get("balance")
                if raw_bal is None or isinstance(raw_bal, bool) or (isinstance(raw_bal, str) and not raw_bal.strip()):
                    return _err("账户余额不能为空")
                try:
                    bal = float(raw_bal)
                except (TypeError, ValueError):
                    return _err("账户余额必须是合法数字")
                if not math.isfinite(bal) or bal < 0:
                    return _err("账户余额必须是非负有限数字")
                res = _call_with_optional_kwargs(
                    life.money.set_balance_to,
                    payload.get("account"),
                    bal,
                    now=now,
                    note=str(payload.get("note") or ""),
                    world=life.world,
                )
            elif action == "edit_account":
                res = life.money.edit_account_meta(
                    payload.get("account"),
                    label=payload.get("label"),
                    place=payload.get("place"),
                    note=payload.get("note"),
                )
            elif action == "add_record":
                res = life.money.add_web_record(payload, now=now)
            elif action == "delete_record":
                ok = _call_with_optional_kwargs(
                    life.money.delete_record,
                    payload.get("id"),
                    revert_balance=bool(payload.get("revert", True)),
                    now=now,
                    world=life.world,
                )
                if not ok:
                    raise ValueError("找不到这一笔流水")
                res = {"deleted": payload.get("id")}
            elif action == "add_debt":
                res = life.money.add_debt(payload, now=now)
            elif action == "update_debt":
                res = _call_with_optional_kwargs(
                    life.money.update_debt,
                    str(payload.get("id") or ""),
                    payload,
                    now=now,
                    world=life.world,
                )
            elif action == "settle_debt":
                raw_amt = payload.get("amount")
                if raw_amt is None or (isinstance(raw_amt, str) and not raw_amt.strip()):
                    amt = None
                elif isinstance(raw_amt, bool):
                    return _err("结算金额必须是大于 0 的有限数字")
                else:
                    try:
                        amt = float(raw_amt)
                    except (TypeError, ValueError):
                        return _err("结算金额必须是合法数字")
                    if not math.isfinite(amt) or amt <= 0:
                        return _err("结算金额必须大于 0（留空表示全额结清）")
                res = _call_with_optional_kwargs(
                    life.money.settle_debt,
                    str(payload.get("id") or ""),
                    account=str(payload.get("account") or ""),
                    amount=amt,
                    now=now,
                    what=str(payload.get("what") or ""),
                    world=life.world,
                )
            elif action == "delete_debt":
                if not _call_with_optional_kwargs(
                    life.money.delete_debt,
                    str(payload.get("id") or ""),
                    now=now,
                    world=life.world,
                ):
                    raise ValueError("找不到这一条欠账")
                res = {"deleted": payload.get("id")}
            else:
                raise ValueError("不支持的操作：%s" % action)
        except Exception as exc:
            return _err(exc)
        self._invalidate_view_caches("money", "side")
        logger.info("[super_enhance/ctx] web 编辑钱匣账本：%s", action)
        return _ok(res)

    async def heat_view(self):
        """家里热源分布与各区域实时温度、燃料库存、温度曲线与近期生火记录。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        try:
            from .features.life_state.heat import heat_snapshot
            now = life._now()
            store = getattr(life, "things", None)

            def _hkey() -> tuple:
                world_rev = life.world.revision() if hasattr(life.world, "revision") else 0
                return (
                    now.replace(tzinfo=None).strftime("%Y-%m-%d %H:%M"),
                    world_rev,
                    _mtime_ns(store.path) if (store is not None and hasattr(store, "path")) else 0,
                    _mtime_ns(life.data_dir / "daily_seeds.json"),
                    str(life.cfg.get("world_home") or ""),
                )

            hkey = _hkey()
            cached = getattr(self, "_heat_cache", None)
            if cached is not None and cached[0] == hkey:
                return _ok(cached[1])
            async with self._ensure_lock("_heat_lock"):
                hkey = _hkey()
                cached = getattr(self, "_heat_cache", None)
                if cached is not None and cached[0] == hkey:
                    return _ok(cached[1])
                data = await asyncio.to_thread(heat_snapshot, life, now)
                self._heat_cache = (hkey, data)
                return _ok(data)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取家里热源分布失败", exc_info=True)
            return _err(exc)

    async def heat_action(self):
        """网页手动点火 / 添料续烧 / 提前熄火（严格扣减真实干柴或闷炭库存）。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        try:
            from .features.life_state.heat import heat_action as run_heat_action, heat_snapshot
            now = life._now()
            res = await asyncio.to_thread(run_heat_action, life, payload, now)
            self._invalidate_view_caches("things", "heat", "side", "world")
            if isinstance(res, dict):
                res["snapshot"] = await asyncio.to_thread(heat_snapshot, life, now)
            return _ok(res)
        except Exception as exc:
            return _err(exc)

    # ---------- 主人情绪 ----------

    def _master_mood_summary(self, life, now=None) -> dict[str, Any]:
        """读取主人情绪状态摘要，用于侧栏/世界线胶囊展示与手调表单回填；缺失或未升级时安全兜底。"""
        bots: list[str] = []
        try:
            bots = [str(b) for b in (life.enabled_bots() or []) if b]
        except Exception:
            bots = []

        def _empty_owner() -> dict[str, Any]:
            return {
                "level": 0,
                "phase": "",
                "peak": 0,
                "reason": "",
                "updated_at": "",
                "source": "",
            }

        def _empty_bot(bot_id: str) -> dict[str, Any]:
            return {
                "label": self._world_label(life, bot_id),
                "level": 0,
                "phase": "",
                "peak": 0,
                "reason": "",
                "peer_aware": False,
                "updated_at": "",
                "code": "",
            }

        fallback: dict[str, Any] = {
            "owner": _empty_owner(),
            "per_bot": {b: _empty_bot(b) for b in bots},
            "incidents": {},
            "bots": [{"key": b, "label": self._world_label(life, b)} for b in bots],
        }
        if life is None:
            return fallback
        companion = getattr(life, "companionship", None)
        if companion is None or not hasattr(companion, "render_master_mood_summary"):
            return fallback
        try:
            moment = now or life._now()
            raw = companion.safe("render_master_mood_summary", moment, bots=bots, default=None)
            if not isinstance(raw, dict):
                return fallback
            owner_raw = raw.get("owner") if isinstance(raw.get("owner"), dict) else {}
            owner = {**_empty_owner(), **owner_raw}
            owner["level"] = max(-1, min(3, _as_int(owner.get("level"), 0)))
            owner["peak"] = max(0, min(3, _as_int(owner.get("peak"), 0)))
            owner["phase"] = str(owner.get("phase") or "")
            owner["reason"] = str(owner.get("reason") or "")
            owner["updated_at"] = str(owner.get("updated_at") or "")
            owner["source"] = str(owner.get("source") or "")

            per_bot_in = raw.get("per_bot") if isinstance(raw.get("per_bot"), dict) else {}
            ordered_bots = list(bots)
            for k in per_bot_in.keys():
                ks = str(k)
                if ks and ks not in ordered_bots:
                    ordered_bots.append(ks)
            per_bot: dict[str, dict[str, Any]] = {}
            for b in ordered_bots:
                item = per_bot_in.get(b) if isinstance(per_bot_in.get(b), dict) else {}
                row = {**_empty_bot(b), **item}
                row["label"] = str(row.get("label") or self._world_label(life, b))
                row["level"] = max(0, min(3, _as_int(row.get("level"), 0)))
                row["peak"] = max(0, min(3, _as_int(row.get("peak"), 0)))
                row["phase"] = str(row.get("phase") or "")
                row["reason"] = str(row.get("reason") or "")
                row["peer_aware"] = bool(row.get("peer_aware"))
                row["updated_at"] = str(row.get("updated_at") or "")
                row["code"] = str(row.get("code") or "")
                per_bot[b] = row

            incidents = raw.get("incidents") if isinstance(raw.get("incidents"), dict) else {}
            return {
                "owner": owner,
                "per_bot": per_bot,
                "incidents": incidents,
                "bots": [{"key": b, "label": per_bot[b]["label"]} for b in ordered_bots],
            }
        except Exception:
            logger.warning("[super_enhance/ctx] 读取主人情绪摘要失败", exc_info=True)
            return fallback

    async def master_mood_api(self):
        """统一分发 GET / POST /ctx/master_mood，避免同路径重复注册冲突。"""
        method = str(getattr(request, "method", "GET") or "GET").upper()
        if method == "POST":
            return await self.master_mood_edit()
        return await self.master_mood_view()

    async def master_mood_view(self):
        """GET /ctx/master_mood：返回最新主人情绪状态摘要。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        try:
            return _ok(self._master_mood_summary(life, life._now()))
        except Exception as exc:
            logger.error("[super_enhance/ctx] 读取主人情绪状态失败", exc_info=True)
            return _err(exc)

    async def master_mood_edit(self):
        """POST /ctx/master_mood：支持一键清零（action=reset）或按对象手调，并按需触发重排与 SSE 广播。"""
        life = getattr(self.plugin, "life", None)
        if life is None:
            return _err("动态生活状态未加载")
        companion = getattr(life, "companionship", None)
        if companion is None or not hasattr(companion, "set_master_mood_manual"):
            return _err("主人情绪状态机未就绪")
        payload = await request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return _err("请求体格式错误")
        try:
            now = life._now()
            bots = [str(b) for b in (life.enabled_bots() or []) if b]
            before_summary = self._master_mood_summary(life, now)
            all_bots = list(dict.fromkeys(bots + list((before_summary.get("per_bot") or {}).keys())))
            before_views = {
                b: (companion.safe("mood_view_for", b, now, bots=all_bots, default={}) or {})
                for b in all_bots
            }

            action = str(payload.get("action") or "").strip().lower()
            lock_minutes = max(0, min(1440, _as_int(payload.get("lock_minutes"), 10)))
            owner_level: int | None = None
            owner_reason: str | None = None
            per_bot: dict[str, dict[str, Any]] | None = None

            if action == "reset":
                owner_level = 0
                owner_reason = ""
                per_bot = {
                    b: {"level": 0, "reason": "", "peer_aware": False}
                    for b in all_bots
                }
            else:
                owner_raw = payload.get("owner")
                if isinstance(owner_raw, dict):
                    if "level" in owner_raw and owner_raw.get("level") is not None:
                        owner_level = max(-1, min(3, _as_int(owner_raw.get("level"), 0)))
                    if "reason" in owner_raw and owner_raw.get("reason") is not None:
                        owner_reason = str(owner_raw.get("reason") or "").strip()
                else:
                    if "owner_level" in payload and payload.get("owner_level") is not None:
                        owner_level = max(-1, min(3, _as_int(payload.get("owner_level"), 0)))
                    if "owner_reason" in payload and payload.get("owner_reason") is not None:
                        owner_reason = str(payload.get("owner_reason") or "").strip()

                per_bot_raw = payload.get("per_bot")
                if isinstance(per_bot_raw, dict):
                    per_bot = {}
                    for b_key, item in per_bot_raw.items():
                        if not isinstance(item, dict):
                            continue
                        entry: dict[str, Any] = {}
                        if "level" in item and item.get("level") is not None:
                            entry["level"] = max(0, min(3, _as_int(item.get("level"), 0)))
                        if "reason" in item and item.get("reason") is not None:
                            entry["reason"] = str(item.get("reason") or "").strip()
                        if "peer_aware" in item and item.get("peer_aware") is not None:
                            entry["peer_aware"] = bool(item.get("peer_aware"))
                        if entry:
                            per_bot[str(b_key)] = entry

            raw_res = companion.set_master_mood_manual(
                owner_level=owner_level,
                owner_reason=owner_reason,
                per_bot=per_bot,
                now=now,
                lock_minutes=lock_minutes,
            )

            after_views = {
                b: (companion.safe("mood_view_for", b, now, bots=all_bots, default={}) or {})
                for b in all_bots
            }
            transition: dict[str, Any] | None = None
            if isinstance(raw_res, dict) and isinstance(raw_res.get("transition"), dict):
                transition = dict(raw_res["transition"])
            elif isinstance(raw_res, dict) and ("need_replan" in raw_res or "need_interrupt" in raw_res):
                transition = dict(raw_res)
            else:
                need_interrupt = False
                need_replan = False
                affected: list[str] = []
                max_prev = 0
                max_new = 0
                for b in all_bots:
                    bv = before_views.get(b) or {}
                    av = after_views.get(b) or {}
                    old_lvl = _as_int(bv.get("level"), 0)
                    new_lvl = _as_int(av.get("level"), 0)
                    old_self = _as_int(bv.get("self_level"), 0)
                    new_self = _as_int(av.get("self_level"), 0)
                    old_code = str(bv.get("code") or "")
                    new_code = str(av.get("code") or "")
                    max_prev = max(max_prev, old_lvl)
                    max_new = max(max_new, new_lvl)
                    if (old_self < 2 and new_self >= 2) or (old_lvl < 2 and new_lvl >= 2):
                        need_interrupt = True
                        need_replan = True
                        affected.append(b)
                    elif old_code != new_code or old_lvl != new_lvl:
                        if (old_lvl >= 2) != (new_lvl >= 2) or (old_lvl > 0) != (new_lvl > 0) or bv.get("phase") != av.get("phase"):
                            need_replan = True
                            affected.append(b)
                if need_interrupt or need_replan:
                    transition = {
                        "changed": True,
                        "need_interrupt": need_interrupt,
                        "need_replan": need_replan,
                        "affected_bots": affected,
                        "prev_level": max_prev,
                        "new_level": max_new,
                        "source": "manual",
                    }

            if transition and (transition.get("need_interrupt") or transition.get("need_replan")):
                handler = getattr(life, "handle_mood_transition", None)
                if callable(handler):
                    try:
                        ret = handler(transition, now)
                        if inspect.isawaitable(ret):
                            await ret
                    except Exception:
                        logger.warning("[super_enhance/ctx] 手调主人情绪触发重排回调失败", exc_info=True)

            self._invalidate_view_caches("world", "side", "pools")
            live.notify("world")
            live.notify("master_mood")
            summary = self._master_mood_summary(life, now)
            logger.info(
                "[super_enhance/ctx] 网页%s主人情绪：owner=%s per_bot=%s",
                "清零" if action == "reset" else "手调",
                (summary.get("owner") or {}).get("level"),
                {k: v.get("level") for k, v in (summary.get("per_bot") or {}).items()},
            )
            return _ok(summary)
        except Exception as exc:
            logger.error("[super_enhance/ctx] 手调主人情绪失败", exc_info=True)
            return _err(exc)
