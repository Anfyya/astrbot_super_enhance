"""画面呈现：show_view 调图像生成模型（默认 AstrBot 里的 gemini/gemini-3.1-flash-image）生成一幅画面，先放进她的上下文给她看；
她看过觉得好，再用 send_view 发给对方，不满意就重新呈现。

这个模型只认提示词、参考图和分辨率，不思考：
- 用 AstrBot 里配好的那个模型源（OpenAI 格式）发一条用户消息（提示词 + 参考图），分辨率放在 size（宽x高）；
- 中转（gcli2api 的 antigravity 路由）把 size 换成最接近的比例（1:1、2:3、3:2、3:4、4:3、4:5、5:4、9:16、16:9、21:9）
  和 1K / 2K / 4K 档（最长边不超过 1280 / 2560 / 更大），系统提示、工具、思考都不往上游带；
  参考图只认 base64 的 data URI（http 链接会被跳过），出来的图夹在回复里：![…](data:image/jpeg;base64,…)。
- 参考图：主人这条消息里的图、他回复的那条里的图；都没有就用他在这个会话里半小时内发过的最近几张。也能拿她上一次画的那张接着改。
- 人物参考图（2026-11-02）：画面里有亚托莉 / 丛雨时，她把名字填进 characters，程序带上那个人的官方立绘
  （插件数据目录 images/refs/<名字>.png，不进公开仓库），提示词前面写明第几张是谁，prompt 里只写名字、动作、场景，不写长相。
  起因：只写名字时模型记不准亚托莉的长相（实测画成粉发、蓝发，问它她是蓝眼睛短发），只带官方立绘、不写长相两张都画对了。
- 出来的图有的中转夹在回复正文里（us-gemini），有的放在 message.images 里、正文为空（tw-gemini），两种都认。
- 备用模型（2026-11-02）：主模型报错、超时、没给图，就按 fallback_provider_ids 的顺序换下一个接着画，
  一共等 timeout 秒（AstrBot 调一个工具 120 秒就掐断）。后面还有备用的，这一个最多等到只剩 RESERVE 秒，留给下一个。

呈现好的画面怎么给她看：chat 接口的工具消息里不能带图，所以工具只回文字；图缩成一张小预览挂在这一轮的事件上，
她下一次向模型要回复之前（包 ToolLoopAgentRunner._iter_llm_responses_with_fallback），作为一条用户消息放进这一轮的上下文，
那一步要完回复就拿掉——AstrBot 回完话会把 run_context.messages 原样存回会话，几百 KB 的 base64 不能进存档。
原图存在插件数据目录 images/，编号 img1、img2……（images/index.json）；send_view 按编号发原图，用 base64（NapCat 在别的容器里，读不到这边的文件）。

聊天记录里的图之后每轮都给她看（2026-10-24）：history_transcript.recent_images 挑出最近几张（她用 send_view 发出去的、
主人发来的），attach_images 放进本轮那条用户消息的副本里，只改发给模型的那一份、存档不动。
她发的用这里存的小图：呈现的时候就存成 <原图名>.view.jpg，以前呈现过的第一次用到时补上；主人发的用 AstrBot 存在历史里的那份。
"""

import asyncio
import base64
import io
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

try:
    import httpx
except Exception:  # pragma: no cover
    httpx = None

from astrbot.api import logger
from astrbot.api.event import MessageChain

from ..common import jsonio, llm, timeutil
from ..common.bots import platform_of
from ..common.patching import PatchSet

SIZE_RE = re.compile(r"^\s*(\d{2,5})\s*[xX*×]\s*(\d{2,5})\s*$")
RATIO_RE = re.compile(r"^\s*(\d{1,2})\s*[:：]\s*(\d{1,2})\s*$")
_MD_ALT = r"(?:[^\[\]\r\n]|\[[^\[\]\r\n]*\])*"
DATA_IMAGE = re.compile(
    r"!\[" + _MD_ALT + r"\]\(\s*data:(image/[\w.+-]+);base64,([A-Za-z0-9+/=\s]+?)\s*\)",
    re.IGNORECASE,
)
RAW_DATA_IMAGE = re.compile(r"data:(image/[\w.+-]+);base64,([A-Za-z0-9+/=]+)", re.IGNORECASE)
URL_IMAGE = re.compile(r"!\[" + _MD_ALT + r"\]\(\s*<?(https?://[^)\s>]+)>?(?:\s+[^)]*)?\s*\)", re.IGNORECASE)
BARE_URL_IMAGE = re.compile(r"^https?://\S+$", re.IGNORECASE)
ANY_IMAGE = re.compile(r"!\[" + _MD_ALT + r"\]\([^)]*\)")
MAX_URL_IMAGES = 4
MAX_DOWNLOAD_BYTES = 32 * 1024 * 1024
ID_RE = re.compile(r"img\d+", re.IGNORECASE)
SENT_VIEW_RE = re.compile(r"\b(img\d+)\s*已经?发给", re.IGNORECASE)
SENT_KEEP_SECONDS = 30 * 60  # 主人发过的图，半小时内还算「刚发的」
SENT_MAX = 4  # 每个会话记最近几张
REF_MAX = 4  # 一次最多带几张参考图
RESERVE = 30  # 后面还有备用模型时，给它留的秒数（1K 图约 20 秒）
REFS_DIR = "refs"  # 人物官方立绘：images/refs/<名字>.png
CHARACTER_ALIASES = {  # 她填的名字 → 立绘文件名（不含扩展名）
    "亚托莉": "亚托莉", "亚托利": "亚托莉", "atri": "亚托莉", "アトリ": "亚托莉",
    "丛雨": "丛雨", "从雨": "丛雨", "murasame": "丛雨", "ムラサメ": "丛雨",
}
PREVIEW_SIDE = 768  # 给她看的预览最长边
EXT = {"image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png", "image/webp": "webp"}
EXTRA_KEY = "super_enhance_drawn"  # 这一轮画好、还没给她看的图（挂在事件上，不会串到别的轮次）
TURN_LAST_KEY = "super_enhance_turn_last_image"  # 仅本轮内最近呈现的画面编号（跨轮次自动清空，禁止沿用上一轮的图）
TARGET = "_iter_llm_responses_with_fallback"
VIEW_SUFFIX = ".view.jpg"  # 回看用的小图：<原图名去掉扩展名>.view.jpg
MAX_IMAGE_SIDE = 1024  # 锁定 1K：最长边超过 1024 时按比例缩到 1024 以下
DEFAULT_IMAGE_SIZE = "1024x640"  # 未填尺寸时默认 16:10 1K


def clean_size(text) -> str:
    """分辨率写成 宽x高；1K（1024）以下原样保留，超过 1024 按原比例缩到最长边 1024；比例写成 16:10 按 1K 换算。"""
    raw = str(text or "").strip()
    m = SIZE_RE.match(raw)
    if m:
        w, h = int(m.group(1)), int(m.group(2))
        if not (64 <= w <= 8192 and 64 <= h <= 8192):
            return ""
        top = max(w, h)
        if top > MAX_IMAGE_SIDE:
            scale = MAX_IMAGE_SIDE / top
            w = max(64, round(w * scale))
            h = max(64, round(h * scale))
        return "%dx%d" % (w, h)
    m = RATIO_RE.match(raw)
    if m and int(m.group(1)) and int(m.group(2)):
        a, b = int(m.group(1)), int(m.group(2))
        scale = MAX_IMAGE_SIDE / max(a, b)
        return "%dx%d" % (max(64, round(a * scale)), max(64, round(b * scale)))
    return ""


def mime_of(data: bytes) -> str:
    """认图片格式；GIF 之类模型不认的返回空（不带）。"""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


def preview_of(data: bytes) -> tuple[str, str, str]:
    """给她看的小图：(mime, base64, 原图宽x高)。缩不了就用原图。"""
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        dims = "%dx%d" % img.size
        img = img.convert("RGB")
        img.thumbnail((PREVIEW_SIDE, PREVIEW_SIDE))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=85)
        return "image/jpeg", base64.b64encode(out.getvalue()).decode(), dims
    except Exception:
        logger.warning("[super_enhance/image] 缩预览失败，给她看原图", exc_info=True)
        return mime_of(data) or "image/jpeg", base64.b64encode(data).decode(), ""


class ImageGenFeature:
    def __init__(self, context, config, data_dir: Path, is_bot=None) -> None:
        self.context = context
        self.config = config
        self.dir = Path(data_dir) / "images"
        self.is_bot = is_bot or (lambda sender: False)
        self.outfit_fn = None  # 可选回调：char_name -> (立绘档位 '冬装'|'睡衣'|'常服', 当前实时穿搭文案)，与聊天注入同源
        self._sent: dict[str, tuple[float, list]] = {}  # 会话 → (什么时候发的, 主人发的图)
        self._views: dict[str, tuple[str, str]] = {}  # 编号 → 回看用的小图 (mime, base64)
        self._recalled: tuple = ()  # 上次回看带了哪几张（变了才记日志）
        self._images_api_pids: set[str] = set()  # 记住只认 /v1/images/* 的源，下次不先走 chat
        self._index_lock = threading.Lock()  # 串行保护 index.json 读-改-写（协程与网页线程共用）
        self.patches = PatchSet()

    def _now(self):
        return timeutil.now(timeutil.timezone(self.config, self.context))

    @property
    def enabled(self) -> bool:
        return bool(self.config.get("enabled", True))

    @property
    def provider_id(self) -> str:
        return str(self.config.get("provider_id") or "gemini/gemini-3.1-flash-image").strip()

    @property
    def provider_ids(self) -> list[str]:
        """主模型在前，备用的按填的顺序，去重。"""
        extra = self.config.get("fallback_provider_ids") or []
        if isinstance(extra, str):
            extra = re.split(r"[,，\s]+", extra)
        out = []
        for pid in [self.provider_id] + list(extra):
            pid = str(pid or "").strip()
            if pid and pid not in out:
                out.append(pid)
        return out

    @property
    def timeout(self) -> int:
        try:
            return max(20, min(int(self.config.get("timeout", 100)), 600))
        except Exception:
            return 100

    # ---------- 主人发的图 ----------

    @staticmethod
    def images_of(event) -> list:
        """这条消息里的图，连同它回复的那条里的图。"""
        try:
            chain = list(event.message_obj.message or [])
        except Exception:
            return []
        out = []
        for comp in chain:
            name = type(comp).__name__
            if name == "Image":
                out.append(comp)
            elif name == "Reply":
                out.extend(x for x in (getattr(comp, "chain", None) or []) if type(x).__name__ == "Image")
        return out

    def note_incoming(self, event) -> None:
        """主人发了图：记下来，过会儿让她照着画、照着改时用。"""
        try:
            if self.is_bot(str(event.get_sender_id()).strip()):
                return
            images = self.images_of(event)
            if images:
                self._sent[str(event.unified_msg_origin)] = (time.time(), images[-SENT_MAX:])
        except Exception:
            logger.debug("[super_enhance/image] 记主人发的图失败", exc_info=True)

    @staticmethod
    async def _encode(comp) -> tuple[str, str] | None:
        try:
            data = base64.b64decode(await asyncio.wait_for(comp.convert_to_base64(), timeout=30))
        except Exception:
            logger.warning("[super_enhance/image] 参考图读不出来，跳过", exc_info=True)
            return None
        mime = mime_of(data)
        return (mime, base64.b64encode(data).decode()) if mime else None

    # ---------- 画过的图（编号、存档） ----------

    def _load_index(self) -> dict:
        try:
            data = jsonio.load(self.dir / "index.json", {})
            if isinstance(data, dict) and isinstance(data.get("items"), dict):
                return data
        except Exception:
            pass
        return {"seq": 0, "items": {}}

    def _save_index(self, index: dict) -> None:
        path = self.dir / "index.json"
        jsonio.save(path, index, indent=1)

    @staticmethod
    def _latest(index: dict, bot: str) -> str:
        mine = [k for k, v in index["items"].items() if v.get("bot") == bot and not v.get("deleted")]
        return max(mine, key=lambda k: int(k[3:])) if mine else ""

    async def _refs(self, event, umo: str, bot: str, use_sent: bool, use_last: bool, notes: list) -> list:
        """要带给模型的参考图：[(mime, base64)]。"""
        refs = []
        if use_sent:
            images = self.images_of(event)
            if not images:
                when, kept = self._sent.get(umo, (0.0, []))
                images = kept if time.time() - when <= SENT_KEEP_SECONDS else []
            for comp in images[-REF_MAX:]:
                got = await self._encode(comp)
                if got:
                    refs.append(got)
            if not refs:
                notes.append("主人最近没发图（或者图读不出来），没带参考图")
        if use_last:
            turn_last = str(event.get_extra(TURN_LAST_KEY) or "").strip() if event is not None and hasattr(event, "get_extra") else ""
            index = self._load_index() if turn_last else {}
            item = (index.get("items") or {}).get(turn_last) if turn_last else None
            path = (
                self.dir / str(item.get("file") or "")
                if isinstance(item, dict) and item.get("bot") == bot and not item.get("deleted") and item.get("file")
                else None
            )
            data = path.read_bytes() if path is not None and path.exists() else b""
            if mime_of(data):
                refs.append((mime_of(data), base64.b64encode(data).decode()))
            else:
                notes.append("本轮还没有呈现过画面（跨轮次不允许沿用上一轮的图），已改为不带上一张图重新呈现")
        return refs

    def _character_refs(self, characters, notes: list) -> tuple[list, list]:
        """她填的人物 → ([(名字, mime, base64, variant, worn)], 认不出的名字)。

        按角色此刻世界线穿搭（与聊天注入同源）自动选择立绘：
        - ``冬装`` → ``<名字>_冬装.{png,jpg,webp}``
        - ``睡衣`` → ``<名字>_睡衣.{png,jpg,webp}``
        - ``粉白常服`` → ``<名字>_粉白常服.{png,jpg,webp}``
        - 否则或无对应立绘时回退 ``<名字>.{png,jpg,webp}``（常服）。
        """
        names = characters if isinstance(characters, list) else re.split(r"[,，、/\s]+", str(characters or ""))
        out, seen, missing = [], set(), []
        for raw in names:
            raw = str(raw or "").strip()
            if not raw:
                continue
            name = CHARACTER_ALIASES.get(raw.lower(), raw)
            if name in seen:
                continue
            seen.add(name)
            want_variant, worn = "常服", ""
            if self.outfit_fn is not None:
                try:
                    got_v, worn = self.outfit_fn(name)
                    if got_v is True:
                        want_variant = "冬装"
                    elif isinstance(got_v, str) and got_v in ("冬装", "睡衣", "粉白常服", "居家装", "泳衣", "常服"):
                        want_variant = got_v
                except Exception:
                    want_variant, worn = "常服", ""
            path = None
            variant = "常服"
            if want_variant in ("冬装", "睡衣", "粉白常服", "居家装", "泳衣"):
                path = next(
                    (p for p in (self.dir / REFS_DIR / (name + "_" + want_variant + ext) for ext in (".png", ".jpg", ".webp")) if p.exists()),
                    None,
                )
                if path is not None:
                    variant = want_variant
            if path is None:
                path = next(
                    (p for p in (self.dir / REFS_DIR / (name + ext) for ext in (".png", ".jpg", ".webp")) if p.exists()),
                    None,
                )
            data = path.read_bytes() if path else b""
            if mime_of(data):
                out.append((name, mime_of(data), base64.b64encode(data).decode(), variant, str(worn or "").strip()))
            else:
                missing.append(raw)
        if missing:
            have = sorted({v for v in CHARACTER_ALIASES.values() if any((self.dir / REFS_DIR / (v + e)).exists() for e in (".png", ".jpg", ".webp"))})
            notes.append("没有「%s」的立绘，现在有的：%s" % ("、".join(missing), "、".join(have) or "没有"))
        return out[:REF_MAX], missing

    @staticmethod
    def _lead(chars: list, others: int) -> str:
        """写在 prompt 前面：第几张参考图是谁，并附带与聊天注入同源的此刻实时穿搭。"""
        if not chars:
            return ""
        parts = []
        outfits = []
        for i, item in enumerate(chars):
            name = item[0]
            variant = item[3] if len(item) > 3 else "常服"
            worn = item[4] if len(item) > 4 else ""
            if variant == "冬装":
                if name == "丛雨":
                    parts.append("第%d张参考图是「%s」的冬装立绘（藏青色绒领全扣高领厚棉衣、深灰竖纹针织打底裤、米白毛线袜边与棕冬靴；棉衣前襟严实扣好，不敞怀露内搭）" % (i + 1, name))
                else:
                    parts.append("第%d张参考图是「%s」的冬装立绘（全扣高领藏青厚棉衣、深灰针织打底裤与毛线袜冬靴；棉衣前襟严实扣好）" % (i + 1, name))
            elif variant == "睡衣":
                if name == "丛雨":
                    parts.append("第%d张参考图是「%s」的睡衣立绘（浅蓝色绣球彩虹纹宽袖和式睡衣，传统右衽，腰前系粉红色宽腰带大蝴蝶结，光着脚）" % (i + 1, name))
                else:
                    parts.append("第%d张参考图是「%s」的睡衣立绘（奶白微偏奶黄的蕾丝花边吊带睡裙，胸前小黑蝴蝶结，下身配白色蓬松荷叶边灯笼短裤）" % (i + 1, name))
            elif variant == "粉白常服":
                parts.append("第%d张参考图是「%s」的粉白和式常服立绘（紫色大缎带高单马尾、白底花边肩披、樱花粉宽袖、浅金大蝴蝶结腰带、白粉百褶裙、白色过膝袜与红鞋）" % (i + 1, name))
            elif variant == "居家装":
                parts.append("第%d张参考图是「%s」的居家旧衬衫立绘（宽松奶白色旧棉布长袖衬衫、深灰色居家短裤、光着脚）" % (i + 1, name))
            elif variant == "泳衣":
                parts.append("第%d张参考图是「%s」的下水泳衣立绘（简约深藏青色细白边日式连体泳衣，不带任何潜水器械，光着脚）" % (i + 1, name))
            else:
                parts.append("第%d张参考图是「%s」的官方立绘" % (i + 1, name))
            if worn and variant not in ("冬装", "睡衣", "居家装", "泳衣"):
                outfits.append("「%s」此刻穿着：%s" % (name, worn))
        text = "；".join(parts) + "。画里的%s照着立绘画（脸、发型、发色、瞳色、身材都严格照图）" % (
            "、".join("「%s」" % item[0] for item in chars))
        if outfits:
            text += "；" + "；".join(outfits) + "（务必与参考图及此刻穿着一致，下面正文另指定换装时才按正文换）。"
        else:
            text += "，平时穿的衣服照图，下面另说了穿什么就换成那身。"
        if others:
            text += "后面的参考图是要照着画或者接着改的画面。"
        return text + "\n\n"

    @staticmethod
    def images_in(message) -> list:
        """回复里的图：[(mime, base64)]。正文里夹的 data URI（含嵌套方括号 markdown / 裸 data URI）、多模态列表和 message.images 都认。"""
        raw_content = getattr(message, "content", None)
        found = []
        if isinstance(raw_content, list):
            parts = []
            for part in raw_content:
                if isinstance(part, dict):
                    if part.get("type") == "text":
                        parts.append(str(part.get("text") or ""))
                    elif part.get("type") == "image_url":
                        u = part.get("image_url")
                        u = u.get("url") if isinstance(u, dict) else u
                        m = re.match(r"data:(image/[\w.+-]+);base64,([A-Za-z0-9+/=\s]+)$", str(u or "").strip(), re.IGNORECASE)
                        if m:
                            found.append((m.group(1).lower(), re.sub(r"\s+", "", m.group(2))))
                elif isinstance(part, str):
                    parts.append(part)
            text = "\n".join(parts)
        else:
            text = str(raw_content or "")
        md_found = [(m.group(1).lower(), re.sub(r"\s+", "", m.group(2))) for m in DATA_IMAGE.finditer(text)]
        if md_found:
            found.extend(md_found)
        else:
            found.extend((m.group(1).lower(), m.group(2)) for m in RAW_DATA_IMAGE.finditer(text))
        extra = getattr(message, "images", None) or (getattr(message, "model_extra", None) or {}).get("images") or []
        for item in extra if isinstance(extra, list) else []:
            url = item.get("image_url") if isinstance(item, dict) else getattr(item, "image_url", None)
            url = url.get("url") if isinstance(url, dict) else (getattr(url, "url", None) or url)
            m = re.match(r"data:(image/[\w.+-]+);base64,([A-Za-z0-9+/=\s]+)$", str(url or "").strip(), re.IGNORECASE)
            if m:
                found.append((m.group(1).lower(), re.sub(r"\s+", "", m.group(2))))
        return found

    @staticmethod
    def image_urls_in(message) -> list[str]:
        """回复里的 HTTP(S) 图片链接：覆盖正文 markdown 图片、整段裸图片链接、多模态 image_url 及 message.images。"""
        urls: list[str] = []
        seen: set[str] = set()

        def _add(raw_url) -> None:
            u = str(raw_url or "").strip()
            if u.startswith("<") and u.endswith(">"):
                u = u[1:-1].strip()
            if not re.match(r"^https?://\S+$", u, re.IGNORECASE):
                return
            if u not in seen and len(urls) < MAX_URL_IMAGES:
                seen.add(u)
                urls.append(u)

        raw_content = getattr(message, "content", None)
        parts: list[str] = []
        if isinstance(raw_content, list):
            for part in raw_content:
                if isinstance(part, dict):
                    ptype = part.get("type")
                    if ptype == "text":
                        parts.append(str(part.get("text") or ""))
                    elif ptype == "image_url":
                        u = part.get("image_url")
                        u = u.get("url") if isinstance(u, dict) else u
                        _add(u)
                elif isinstance(part, str):
                    parts.append(part)
        elif raw_content:
            parts.append(str(raw_content))

        text = "\n".join(parts)
        for m in URL_IMAGE.finditer(text):
            _add(m.group(1))
        stripped = text.strip()
        if not urls and stripped and BARE_URL_IMAGE.match(stripped):
            _add(stripped)

        extra = getattr(message, "images", None) or (getattr(message, "model_extra", None) or {}).get("images") or []
        for item in extra if isinstance(extra, list) else []:
            if isinstance(item, str):
                _add(item)
                continue
            url = item.get("image_url") if isinstance(item, dict) else getattr(item, "image_url", None)
            if url is None:
                url = item.get("url") if isinstance(item, dict) else getattr(item, "url", None)
            url = url.get("url") if isinstance(url, dict) else (getattr(url, "url", None) or url)
            _add(url)
        return urls

    @staticmethod
    def _same_origin(url: str, base_url) -> bool:
        try:
            a = urlparse(str(url or ""))
            b = urlparse(str(base_url or ""))
            return bool(a.scheme and a.netloc and a.scheme.lower() == b.scheme.lower() and a.netloc.lower() == b.netloc.lower())
        except Exception:
            return False

    async def _download_image_url(self, url: str, client, timeout: float,
                                  fmt_mime: str = "") -> tuple[tuple[str, str] | None, str]:
        """下载 HTTP(S) 图片链接并校验二进制图片魔数；默认不带上游 API Key，仅同源 401/403 时回退使用 client._client。"""
        dl_timeout = max(5.0, min(30.0, float(timeout or 20.0)))

        async def _fetch(http_client) -> tuple[int, bytes, str, str]:
            async with http_client.stream("GET", url, timeout=dl_timeout, follow_redirects=True) as r:
                ctype = str(r.headers.get("content-type") or "").split(";")[0].strip().lower()
                clen = str(r.headers.get("content-length") or "").strip()
                if clen.isdigit() and int(clen) > MAX_DOWNLOAD_BYTES:
                    return r.status_code, b"", ctype, "图片体积超过上限（>%dMB）" % (MAX_DOWNLOAD_BYTES // (1024 * 1024))
                buf = bytearray()
                async for chunk in r.aiter_bytes():
                    buf.extend(chunk)
                    if len(buf) > MAX_DOWNLOAD_BYTES:
                        return r.status_code, b"", ctype, "图片体积超过上限（>%dMB）" % (MAX_DOWNLOAD_BYTES // (1024 * 1024))
                return r.status_code, bytes(buf), ctype, ""

        try:
            if httpx is not None:
                async with httpx.AsyncClient(follow_redirects=True) as clean_http:
                    status, data, ctype, size_err = await asyncio.wait_for(_fetch(clean_http), timeout=dl_timeout + 2.0)
                if status in (401, 403) and hasattr(client, "_client") and self._same_origin(url, getattr(client, "base_url", "")):
                    status, data, ctype, size_err = await asyncio.wait_for(_fetch(client._client), timeout=dl_timeout + 2.0)
            elif hasattr(client, "_client"):
                status, data, ctype, size_err = await asyncio.wait_for(_fetch(client._client), timeout=dl_timeout + 2.0)
            else:
                return None, "缺少 httpx 客户端，无法拉取图片链接"
        except Exception as e:
            return None, "下载图片链接失败（%s）" % (str(e)[:80] or type(e).__name__)

        if size_err:
            return None, size_err
        if status != 200 or not data:
            return None, "下载图片链接失败（HTTP %s）" % status
        mime = mime_of(data)
        if not mime:
            return None, "链接内容不是有效图片（content-type=%s，%d 字节）" % (ctype or "未知", len(data))
        return (mime or fmt_mime, base64.b64encode(data).decode()), ""

    # ---------- 工具 ----------

    @staticmethod
    def _images_size_enum(want: str) -> str:
        """只有上游拒绝自定义 宽x高 时才退回 OpenAI 固定枚举（保持横/竖/方，优先不超 1K）。"""
        if not want:
            return ""
        if want in ("512x512", "1024x1024", "1536x1024", "1024x1536", "auto"):
            return want
        m = SIZE_RE.match(want)
        if not m:
            return ""
        w, h = int(m.group(1)), int(m.group(2))
        if w > h:
            return "1536x1024"
        if h > w:
            return "1024x1536"
        return "1024x1024"

    @staticmethod
    def _needs_images_api(err: Exception) -> bool:
        """接口明确报错「只支持 /v1/images/generations 或 /v1/images/edits」时自动切换。"""
        msg = str(err or "").lower()
        return "/v1/images/generations" in msg or "/v1/images/edits" in msg

    async def _extract_images_response(self, resp, client, left: float) -> list:
        out = []
        fmt = str(getattr(resp, "output_format", "") or "").lower()
        fmt_mime = {"png": "image/png", "jpeg": "image/jpeg", "jpg": "image/jpeg", "webp": "image/webp"}.get(fmt, "")
        for item in getattr(resp, "data", None) or []:
            b64 = re.sub(r"\s+", "", str(getattr(item, "b64_json", "") or ""))
            if b64:
                try:
                    raw = base64.b64decode(b64[:64] + "====")
                except Exception:
                    raw = b""
                mime = mime_of(raw) or fmt_mime or "image/png"
                out.append((mime, b64))
                continue
            url = str(getattr(item, "url", "") or "").strip()
            m = re.match(r"data:(image/[\w.+-]+);base64,([A-Za-z0-9+/=\s]+)$", url)
            if m:
                out.append((m.group(1).lower(), re.sub(r"\s+", "", m.group(2))))
                continue
            if url.lower().startswith(("http://", "https://")):
                item_img, err = await self._download_image_url(url, client, left, fmt_mime=fmt_mime)
                if item_img is not None:
                    out.append(item_img)
                elif err:
                    logger.warning("[super_enhance/image] Images API 图片链接拉取失败（%s）：%s", url[:120], err)
        return out

    @staticmethod
    def _extra_body_of(provider) -> dict:
        """读取 AstrBot 提供商配置的 custom_extra_body（例如 reasoning_effort），原样透传给上游。"""
        cfg = getattr(provider, "provider_config", None) or {}
        raw = cfg.get("custom_extra_body") if isinstance(cfg, dict) else None
        return dict(raw) if isinstance(raw, dict) and raw else {}

    @staticmethod
    def _usage_dict(resp) -> dict:
        u = getattr(resp, "usage", None)
        if not u:
            return {}
        if hasattr(u, "model_dump"):
            return u.model_dump(exclude_none=True)
        if isinstance(u, dict):
            return {k: v for k, v in u.items() if v is not None}
        return {"raw": str(u)}

    @staticmethod
    def _rejects_param(err: Exception, names) -> bool:
        msg = str(err or "").lower()
        return ("unknown" in msg or "extra inputs" in msg or "unrecognized" in msg or "invalid" in msg or "supported" in msg) and any(
            str(k).lower() in msg for k in names if k
        )

    async def _ask_chat(self, client, model: str, prompt_text: str, refs: list, want: str, left: float,
                        extra_body: dict) -> tuple[list, str, dict, list[str]]:
        content = [{"type": "text", "text": prompt_text}] + [
            {"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (mime, b64)}} for mime, b64 in refs
        ]
        kwargs = {"model": model, "messages": [{"role": "user", "content": content}],
                  "stream": False, "timeout": left}
        eb = dict(extra_body)
        if want:
            eb["size"] = want
        if eb:
            kwargs["extra_body"] = eb
        t_req = time.time()
        resp = await asyncio.wait_for(client.chat.completions.create(**kwargs), timeout=left)
        message = resp.choices[0].message
        found = self.images_in(message)
        dl_errs: list[str] = []
        if not found:
            urls = self.image_urls_in(message)
            for u in urls:
                rem = max(5.0, min(30.0, left - (time.time() - t_req)))
                got, err = await self._download_image_url(u, client, rem)
                if got is not None:
                    found.append(got)
                elif err:
                    dl_errs.append(err)
                    logger.warning("[super_enhance/image] Chat 接口图片链接拉取失败（%s）：%s", u[:120], err)
        return found, str(message.content or ""), self._usage_dict(resp), dl_errs

    async def _call_images(self, client, model: str, prompt_text: str, refs: list, img_size: str,
                           quality: str, left: float, extra_body: dict) -> tuple[list, str, dict]:
        kwargs = {"model": model, "prompt": prompt_text, "timeout": left}
        if img_size:
            kwargs["size"] = img_size
        if quality:
            kwargs["quality"] = quality
        if extra_body:
            kwargs["extra_body"] = dict(extra_body)
        if refs:
            files = []
            for i, (mime, b64) in enumerate(refs):
                try:
                    raw = base64.b64decode(b64)
                except Exception:
                    logger.warning("[super_enhance/image] 参考图 %d base64 无效，跳过", i + 1)
                    continue
                if raw:
                    files.append(("ref_%d.%s" % (i + 1, EXT.get(mime, "png")), raw, mime))
            if files:
                kwargs["image"] = files if len(files) > 1 else files[0]
                resp = await asyncio.wait_for(client.images.edit(**kwargs), timeout=left)
            else:
                resp = await asyncio.wait_for(client.images.generate(**kwargs), timeout=left)
        else:
            resp = await asyncio.wait_for(client.images.generate(**kwargs), timeout=left)
        return await self._extract_images_response(resp, client, left), "", self._usage_dict(resp)

    async def _ask_images_compat(self, bot: str, pid: str, client, model: str, prompt_text: str, refs: list,
                                 want: str, began: float, left: float, extra_body: dict) -> tuple[list, str, dict, dict]:
        """调用 /v1/images/*：默认传 quality='medium'（2.6 另默认传 complexity='low'）与锁定后的 宽x高，仅在上游拒收时降级重试。"""
        eb = dict(extra_body)
        quality = str(eb.pop("quality", "") or "medium")
        if "2.6" in str(model or "").lower() and "complexity" not in eb:
            eb["complexity"] = "low"
        img_size = want
        deadline = min(began + self.timeout, time.time() + max(0.0, float(left)))
        for _ in range(4):
            rem = deadline - time.time()
            if rem <= 1.0:
                raise asyncio.TimeoutError("Images API 剩余超时不足")
            try:
                found, text, usage = await self._call_images(client, model, prompt_text, refs, img_size, quality, rem, eb)
                sent = {**eb, **({"quality": quality} if quality else {})}
                return found, text, usage, sent
            except Exception as ie:
                enum_size = self._images_size_enum(img_size)
                if img_size and enum_size and img_size != enum_size and self._rejects_param(ie, ("size",)):
                    logger.warning("[super_enhance/image] [%s] %s 不认自定义 size=%s，退回标准枚举 %s 重试", bot, pid, img_size, enum_size)
                    img_size = enum_size
                    continue
                if quality and self._rejects_param(ie, ("quality",)):
                    logger.warning("[super_enhance/image] [%s] %s 不认 quality=%s，去掉重试", bot, pid, quality)
                    quality = ""
                    continue
                rejected = [k for k in list(eb) if str(k).lower() in str(ie or "").lower()]
                if rejected and self._rejects_param(ie, rejected):
                    for k in rejected:
                        eb.pop(k, None)
                    logger.warning("[super_enhance/image] [%s] %s 的 /v1/images/* 不支持附加参数 %s，去掉重试", bot, pid, rejected)
                    continue
                if eb and self._rejects_param(ie, eb.keys()):
                    logger.warning("[super_enhance/image] [%s] %s 的 /v1/images/* 不支持附加参数 %s，去掉重试", bot, pid, eb)
                    eb = {}
                    continue
                raise
        raise RuntimeError("Images API 重试次数耗尽")

    async def _ask(self, bot: str, prompt_text: str, refs: list, want: str, began: float) -> tuple[list, str, list, dict, dict]:
        """按主模型、备用模型的顺序要图，要到就停。返回 (图, 哪个模型呈现的, 失败原因, usage, extra_body)。"""
        why = []
        ids = self.provider_ids
        for n, pid in enumerate(ids):
            total_left = self.timeout - (time.time() - began)
            if total_left < 10:
                why.append("没时间试 %s 了" % "、".join(ids[n:]))
                break
            has_fallback = n < len(ids) - 1
            left = min(total_left, max(10.0, total_left - RESERVE)) if has_fallback else total_left
            model_deadline = time.time() + left
            provider = llm.resolve_provider(self.context, pid, fallback=False)
            client = getattr(provider, "client", None)
            if client is None:
                why.append("找不到图像模型 %s（或者它不是 OpenAI 格式的源）" % pid)
                continue
            model = provider.get_model()
            extra_body = self._extra_body_of(provider)
            sent_extra = dict(extra_body)
            t0 = time.time()
            dl_errs: list[str] = []
            try:
                if pid in self._images_api_pids:
                    found, text, usage, sent_extra = await self._ask_images_compat(
                        bot, pid, client, model, prompt_text, refs, want, began, left, extra_body
                    )
                else:
                    try:
                        found, text, usage, dl_errs = await self._ask_chat(client, model, prompt_text, refs, want, left, extra_body)
                    except Exception as e:
                        if self._needs_images_api(e) and hasattr(client, "images"):
                            self._images_api_pids.add(pid)
                            rem = model_deadline - time.time()
                            if rem <= 1.0:
                                raise asyncio.TimeoutError("切换 Images API 时剩余时间不足") from e
                            logger.info("[super_enhance/image] [%s] %s 只支持 /v1/images/*，改用 Images API 重试", bot, pid)
                            found, text, usage, sent_extra = await self._ask_images_compat(
                                bot, pid, client, model, prompt_text, refs, want, began, rem, extra_body
                            )
                        else:
                            raise
            except Exception as e:
                logger.warning("[super_enhance/image] [%s] %s 画面呈现失败（%.0f 秒）：%s", bot, pid, time.time() - t0, e)
                timed_out = isinstance(e, asyncio.TimeoutError) or "timeout" in type(e).__name__.lower()
                why.append("%s 等了 %d 秒还没出图" % (pid, time.time() - t0) if timed_out else "%s 出错了（%s）" % (pid, str(e)[:80]))
                continue
            if found:
                if n:
                    logger.info("[super_enhance/image] [%s] 主模型没呈现出来，用备用的 %s 呈现好了", bot, pid)
                return found, pid, why, usage, sent_extra
            said = " ".join(ANY_IMAGE.sub("", text).split())[:120]
            detail = said or (("图片链接拉取失败：" + "；".join(dl_errs[:2])) if dl_errs else "（空）")
            logger.info("[super_enhance/image] [%s] %s 没给图（usage=%s）：%s", bot, pid, usage or "none", detail)
            if dl_errs:
                why.append("%s 返回了图片链接但拉取失败（%s）" % (pid, dl_errs[0]))
            elif URL_IMAGE.search(text):
                why.append("%s 给的是图片链接但未能拉取" % pid)
            else:
                why.append("%s 没给图%s" % (pid, "，它说：%s" % said if said else "（多半是提示词被拦了）"))
        return [], "", why, {}, {}

    async def draw(self, event, prompt: str, size: str = "", use_sent: bool = False, use_last: bool = False,
                   characters="") -> str:
        """呈现一幅画面，存起来、挂在这一轮的事件上等着给她看；不发。返回给模型看的结果（只写事实）。"""
        if not self.enabled:
            return "画面呈现没开。"
        prompt = str(prompt or "").strip()
        if not prompt:
            return "没呈现：prompt 要写清楚要呈现什么。"
        umo = str(getattr(event, "unified_msg_origin", "") or "")
        bot = platform_of(umo) or "bot"
        notes = []
        want = clean_size(size)
        if str(size or "").strip() and not want:
            notes.append("分辨率「%s」没看懂，按默认 1K（%s）" % (str(size).strip(), DEFAULT_IMAGE_SIZE))
        if not want:
            want = DEFAULT_IMAGE_SIZE
        chars, _ = self._character_refs(characters, notes)
        limit = max(0, REF_MAX - len(chars))
        other_refs = await self._refs(event, umo, bot, use_sent, use_last, notes)
        refs = other_refs[-limit:] if limit > 0 else []
        refs = [(item[1], item[2]) for item in chars] + refs
        prompt_text = self._lead(chars, len(refs) - len(chars)) + prompt
        began = time.time()
        found, used, why, usage, sent_extra = await self._ask(bot, prompt_text, refs, want, began)
        if not found:
            return "没呈现出来：%s。请直接简短说一声这会儿呈不出来就行，严禁自己用文字口述画面或「现场播报」代替图片，也别报错误码。" % "；".join(why)
        prepared = []
        for mime, b64 in found:
            try:
                data = base64.b64decode(b64)
            except Exception:
                logger.warning("[super_enhance/image] [%s] 返回的图片 base64 解码失败，跳过", bot, exc_info=True)
                continue
            if not data:
                continue
            view_mime, view_b64, dims = await asyncio.to_thread(preview_of, data)
            prepared.append((mime, data, view_mime, view_b64, dims))
        if not prepared:
            return "没呈现出来：模型返回的图片数据损坏。请直接简短说一声这会儿呈不出来就行，严禁自己用文字口述画面或「现场播报」代替图片，也别报错误码。"
        umo = str(getattr(event, "unified_msg_origin", "") or "")
        stamp = self._now()
        ids, sizes, to_send = [], [], []
        with self._index_lock:
            index = self._load_index()
            self.dir.mkdir(parents=True, exist_ok=True)
            for mime, data, view_mime, view_b64, dims in prepared:
                index["seq"] = int(index.get("seq") or 0) + 1
                image_id = "img%d" % index["seq"]
                name = "%s_%s_%s.%s" % (bot, stamp.strftime("%Y%m%d_%H%M%S"), image_id, EXT.get(mime, "jpg"))
                (self.dir / name).write_bytes(data)
                self._keep_view(image_id, name, view_mime, view_b64)
                item_meta = {
                    "bot": bot, "file": name, "prompt": prompt[:300], "size": dims,
                    "characters": [("%s(%s)" % (item[0], item[3]) if len(item) > 3 and item[3] != "常服" else item[0]) for item in chars],
                    "model": used,
                    "at": stamp.strftime("%Y-%m-%d %H:%M"),
                    "sent": [],
                }
                if usage:
                    item_meta["usage"] = usage
                if sent_extra:
                    item_meta["extra_body"] = sent_extra
                index["items"][image_id] = item_meta
                ids.append(image_id)
                sizes.append(dims or "?")
                to_send.append((image_id, data))
            self._save_index(index)
        if hasattr(event, "set_extra") and ids:
            event.set_extra(TURN_LAST_KEY, ids[-1])
        sent_ids, send_errs = [], []
        for image_id, raw_bytes in to_send:
            try:
                await self.context.send_message(umo, MessageChain().base64_image(base64.b64encode(raw_bytes).decode()))
                sent_ids.append(image_id)
            except Exception as e:
                logger.warning("[super_enhance/image] [%s] %s 呈现后直发失败：%s", bot, image_id, e, exc_info=True)
                send_errs.append("%s（%s）" % (image_id, str(e)[:80]))
        if sent_ids:
            sent_at = self._now().strftime("%Y-%m-%d %H:%M")
            with self._index_lock:
                fresh_index = self._load_index()
                for image_id in sent_ids:
                    fresh_item = fresh_index["items"].get(image_id)
                    if isinstance(fresh_item, dict):
                        fresh_item.setdefault("sent", []).append(sent_at)
                self._save_index(fresh_index)
        extra_note = ("，透传=%s" % sent_extra) if sent_extra else ""
        usage_note = ("，usage=%s" % usage) if usage else "，usage=未返回"
        logger.info("[super_enhance/image] [%s] 呈现并直发了 %s（%s，%s，参考图 %d 张，%.0f 秒%s%s）：%s", bot, "、".join(sent_ids or ids),
                    "、".join(sizes), used, len(refs), time.time() - began, extra_note, usage_note, prompt[:40])
        if not sent_ids:
            return "没发出去：%s。请直接简短说一声这会儿发不出来就行，严禁自己用文字口述画面或「现场播报」代替图片，也别报错误码。" % "；".join(send_errs)
        return ("%s 已经发给对方了（%s）。请直接向主人指引或描述画面里的东西（例如「喏，挂在横梁上就是这样」「端上桌啦，快趁热吃」），"
                "严禁交代制作过程，严禁说「我画的」「我拍的」「刚洗出来的照片」，也别重复再发第二张%s。") % (
            "、".join(sent_ids), "、".join(sizes), "；" + "；".join(notes) if notes else "")

    async def send(self, event, image_id: str = "") -> str:
        """把呈现好的画面（原图）发到当前会话。"""
        if not self.enabled:
            return "画面呈现没开。"
        umo = str(getattr(event, "unified_msg_origin", "") or "")
        bot = platform_of(umo) or "bot"
        hit = ID_RE.search(str(image_id or ""))
        with self._index_lock:
            index = self._load_index()
            key = hit.group(0).lower() if hit else self._latest(index, bot)
            item = index["items"].get(key) if key else None
            if item is None:
                return "没发：%s。" % ("没有 %s 这张画面" % key if key else "你还没呈现过画面")
            if item.get("bot") != bot:
                return "没发：%s 不是你画的。" % key
            if item.get("deleted"):
                return "没发：%s 已经删掉了。" % key
            path = self.dir / str(item.get("file") or "")
            if not path.exists():
                return "没发：%s 的图文件找不到了。" % key
            raw_bytes = path.read_bytes()
        try:
            await self.context.send_message(umo, MessageChain().base64_image(base64.b64encode(raw_bytes).decode()))
        except Exception as e:
            logger.warning("[super_enhance/image] [%s] %s 没发出去：%s", bot, key, e, exc_info=True)
            return "没发出去（%s）。" % str(e)[:80]
        sent_at = self._now().strftime("%Y-%m-%d %H:%M")
        with self._index_lock:
            fresh_index = self._load_index()
            fresh_item = fresh_index["items"].get(key)
            if isinstance(fresh_item, dict):
                fresh_item.setdefault("sent", []).append(sent_at)
                self._save_index(fresh_index)
        logger.info("[super_enhance/image] [%s] 发了 %s", bot, key)
        return ("%s 已经发给对方了。请直接向主人指引或描述画面里的东西（例如「喏，挂在横梁上就是这样」「端上桌啦，快趁热吃」），"
                "严禁交代制作过程，严禁说「我画的」「我拍的」「刚洗出来的照片」。") % key

    # ---------- 发过的图之后给她回看 ----------

    def _view_path(self, file_name: str) -> Path:
        return self.dir / (Path(str(file_name)).stem + VIEW_SUFFIX)

    def _keep_view(self, image_id: str, file_name: str, mime: str, b64: str) -> None:
        """回看用的小图记下来：放进内存，缩好的 JPEG 再存成文件。"""
        self._views[image_id] = (mime, b64)
        while len(self._views) > 32:
            self._views.pop(next(iter(self._views)))
        if mime != "image/jpeg":
            return
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            self._view_path(file_name).write_bytes(base64.b64decode(b64))
        except Exception:
            logger.warning("[super_enhance/image] %s 回看用的小图没存下来", image_id, exc_info=True)

    def _recall_view(self, image_id: str, item: dict):
        """回看用的小图 (mime, base64)：内存里有就用，再看存着的小图文件，都没有就从原图缩一张存下来；图没了、删了就 None。"""
        if item.get("deleted"):
            return None
        if image_id in self._views:
            return self._views[image_id]
        name = str(item.get("file") or "")
        try:
            view = self._view_path(name)
            if name and view.exists():
                got = ("image/jpeg", base64.b64encode(view.read_bytes()).decode())
                self._views[image_id] = got
                return got
            path = self.dir / name
            if not name or not path.exists():
                return None
            mime, b64, _dims = preview_of(path.read_bytes())
        except Exception:
            logger.warning("[super_enhance/image] %s 读不出来，回看不带它", image_id, exc_info=True)
            return None
        self._keep_view(image_id, name, mime, b64)
        return mime, b64

    def view_uri(self, image_id: str) -> str:
        """这张图回看用的小图写成 data URI（网页上下文页显示用）；没有这张、删了就空。"""
        image_id = str(image_id or "").lower()
        item = self._load_index()["items"].get(image_id)
        view = self._recall_view(image_id, item) if isinstance(item, dict) else None
        return "data:%s;base64,%s" % view if view else ""

    def is_deleted(self, image_id: str) -> bool:
        item = self._load_index()["items"].get(str(image_id or "").lower())
        return bool(isinstance(item, dict) and item.get("deleted"))

    def _retire(self, item: dict, stamp: str) -> list[str]:
        """这张的原图和小图挪进 images/old/（文件名后面加上时间），不真删；返回挪过去的文件名。"""
        moved = []
        old = self.dir / "old"
        name = str(item.get("file") or "")
        for path in (self.dir / name, self._view_path(name)) if name else ():
            if path.exists():
                old.mkdir(parents=True, exist_ok=True)
                target = old / ("%s.%s%s" % (path.stem, stamp, path.suffix))
                path.replace(target)
                moved.append(target.name)
        return moved

    def replace_image(self, image_id: str, data_uri: str) -> str:
        """网页上把她画的这张换成别的图：原图、小图挪进 old/ 留着，新的存成这个编号的原图（最长边不超过 2560 的 JPEG）
        和小图；之后网页显示、给她回看的都是新的（QQ 上已经发出去的那张撤不回）。成了返回空，不成返回原因。"""
        image_id = str(image_id or "").lower()
        with self._index_lock:
            if not isinstance(self._load_index()["items"].get(image_id), dict):
                return "没有 %s 这张图" % image_id
        match = re.match(r"^data:image/[\w.+-]+;base64,([A-Za-z0-9+/=\s]+)$", str(data_uri or ""))
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(base64.b64decode(re.sub(r"\s+", "", match.group(1))))) if match else None
            if img is None:
                return "%s：传上来的不是图片" % image_id
            img = img.convert("RGB")
            img.thumbnail((2560, 2560))
            out = io.BytesIO()
            img.save(out, "JPEG", quality=90)
            data = out.getvalue()
            mime, b64, dims = preview_of(data)
        except Exception:
            logger.warning("[super_enhance/image] %s 换图读不出来", image_id, exc_info=True)
            return "%s：传上来的图读不出来" % image_id
        stamp = self._now().strftime("%Y%m%d%H%M%S")
        with self._index_lock:
            index = self._load_index()
            item = index["items"].get(image_id)
            if not isinstance(item, dict):
                return "没有 %s 这张图" % image_id
            moved = self._retire(item, stamp)
            name = "%s.jpg" % Path(str(item.get("file") or image_id)).stem
            self.dir.mkdir(parents=True, exist_ok=True)
            (self.dir / name).write_bytes(data)
            self._views.pop(image_id, None)
            self._keep_view(image_id, name, mime, b64)
            item.update(file=name, size=dims or item.get("size"))
            item.pop("deleted", None)
            item.setdefault("edits", []).append({"at": stamp, "what": "换了一张", "old": moved})
            self._save_index(index)
        logger.info("[super_enhance/image] 网页上换了 %s（原来的挪进 old/：%s）", image_id, "、".join(moved) or "没有")
        return ""

    def delete_image(self, image_id: str) -> str:
        """网页上删掉她画的这张：原图、小图挪进 old/ 留着，编号记成删了；之后网页不显示、不给她回看、也发不了。"""
        image_id = str(image_id or "").lower()
        stamp = self._now().strftime("%Y%m%d%H%M%S")
        with self._index_lock:
            index = self._load_index()
            item = index["items"].get(image_id)
            if not isinstance(item, dict):
                return "没有 %s 这张图" % image_id
            moved = self._retire(item, stamp)
            self._views.pop(image_id, None)
            item["deleted"] = stamp
            item.setdefault("edits", []).append({"at": stamp, "what": "删了", "old": moved})
            self._save_index(index)
        logger.info("[super_enhance/image] 网页上删了 %s（挪进 old/：%s）", image_id, "、".join(moved) or "没有")
        return ""

    def attach_images(self, message, images: list, other: str = "主人"):
        """聊天记录里的图（history_transcript.recent_images 挑好的，按先后）放进本轮那条用户消息的副本里给她看：
        她呈现后发出去的用这里存的小图（画面呈现关了就不带），消息里存着的（主人发来的、网页上放的）用历史里那份。
        原消息不动（AstrBot 存回会话的是原来那条，存档里不会多出图）；一张都带不上就原样返回。"""
        if not images:
            return message
        saved = self._load_index()["items"] if any(x.get("id") for x in images) else {}
        rows = []  # (说明, data URI, 编号)
        for item in images:
            when = " %s " % item["stamp"] if item.get("stamp") else ""
            if item.get("id"):
                image_id = str(item["id"])
                view = self._recall_view(image_id, saved[image_id]) if self.enabled and isinstance(saved.get(image_id), dict) else None
                if view:
                    rows.append(("%s（你%s发给%s的）：" % (image_id, when, other), "data:%s;base64,%s" % view, image_id))
                continue
            nth = "，第 %d 张" % item["nth"] if int(item.get("count") or 1) > 1 else ""
            if item.get("mine"):
                rows.append(("（你%s发给%s的图%s）：" % (when, other, nth), item["url"], None))
            else:
                rows.append(("（%s%s发来的图%s）：" % (other, when, nth), item["url"], None))
        if not rows:
            return message
        head = "（上面聊天记录里的图，按先后放在这儿给你看；你发过的%s都已经看过了，不用再发一遍）" % other
        if isinstance(message, dict):
            parts = [{"type": "text", "text": head}]
            for text, url, _image_id in rows:
                parts += [{"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": url}}]
            content = message.get("content")
            base = list(content) if isinstance(content, list) else [{"type": "text", "text": str(content or "")}]
            shown = dict(message, content=base + parts)
        else:
            from astrbot.core.agent.message import ImageURLPart, TextPart

            parts = [TextPart(text=head)]
            for text, url, image_id in rows:
                parts += [TextPart(text=text), ImageURLPart(image_url=ImageURLPart.ImageURL(url=url, id=image_id))]
            content = getattr(message, "content", None)
            base = list(content) if isinstance(content, list) else [TextPart(text=str(content or ""))]
            shown = message.model_copy(update={"content": base + parts})
        names = tuple(image_id or text.strip("（）：") for text, _url, image_id in rows)
        if names != self._recalled:
            self._recalled = names
            logger.info("[super_enhance/image] 聊天记录里的图带给她看：%s", "、".join(names))
        return shown

    # ---------- 呈现好的画面放进她的上下文 ----------

    @staticmethod
    def _event_of(runner):
        return getattr(getattr(getattr(runner, "run_context", None), "context", None), "event", None)

    @staticmethod
    def _view_message(drawn: list):
        from astrbot.core.agent.message import ImageURLPart, Message, TextPart

        ids = "、".join(x["id"] for x in drawn)
        parts = [TextPart(text="（这是你刚呈现的画面：%s。只有你看得到，主人还没看到；满意就用 send_view 发给他，"
                               "不满意就重新呈现。）" % ids)]
        for item in drawn:
            parts.append(TextPart(text="%s：" % item["id"]))
            parts.append(ImageURLPart(image_url=ImageURLPart.ImageURL(
                url="data:%s;base64,%s" % (item["mime"], item["b64"]), id=item["id"])))
        return Message(role="user", content=parts)

    def take_view(self, runner):
        """这一轮有画好、还没给她看的图：放进上下文，返回放进去的那条（要完回复后拿掉）。"""
        event = self._event_of(runner)
        drawn = event.get_extra(EXTRA_KEY) if event is not None and hasattr(event, "get_extra") else None
        if not drawn:
            return None
        event.set_extra(EXTRA_KEY, [])
        messages = getattr(getattr(runner, "run_context", None), "messages", None)
        if not isinstance(messages, list):
            return None
        message = self._view_message(drawn)
        messages.append(message)
        return message

    @staticmethod
    def drop_view(runner, message) -> None:
        messages = getattr(getattr(runner, "run_context", None), "messages", None)
        if isinstance(messages, list):
            for pos in range(len(messages) - 1, -1, -1):
                if messages[pos] is message:
                    del messages[pos]
                    break

    def _tool_sent_ids(self, message) -> list[str]:
        role = message.get("role") if isinstance(message, dict) else getattr(message, "role", None)
        if role != "tool":
            return []
        content = message.get("content") if isinstance(message, dict) else getattr(message, "content", None)
        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            parts = []
            for part in content:
                if isinstance(part, dict):
                    if part.get("type") == "text":
                        parts.append(str(part.get("text") or ""))
                elif getattr(part, "type", None) == "text":
                    parts.append(str(getattr(part, "text", "") or ""))
            text = "\n".join(parts)
        else:
            text = str(content or "")
        return [m.group(1).lower() for m in SENT_VIEW_RE.finditer(text)]

    def inject_sent_views(self, contexts: list) -> list:
        """未启用 history_transcript 时，在原生多轮历史的请求副本里原位带回已 send_view 发出的小图（.view.jpg）。
        不改原消息、不写进存档、不限时间窗口；图留在它原本诞生的历史位置以保持 KV 缓存稳定，且网页换图/删图实时生效。"""
        if not self.enabled or not isinstance(contexts, list) or not contexts:
            return contexts
        group_ids: dict[int, list[str]] = {}
        last_group_for_id: dict[str, int] = {}
        n = len(contexts)
        i = 0
        while i < n:
            role = contexts[i].get("role") if isinstance(contexts[i], dict) else getattr(contexts[i], "role", None)
            if role != "tool":
                i += 1
                continue
            j = i
            found: list[str] = []
            while j < n:
                rj = contexts[j].get("role") if isinstance(contexts[j], dict) else getattr(contexts[j], "role", None)
                if rj != "tool":
                    break
                for image_id in self._tool_sent_ids(contexts[j]):
                    if image_id not in found:
                        found.append(image_id)
                j += 1
            if found:
                end_idx = j - 1
                group_ids[end_idx] = found
                for image_id in found:
                    last_group_for_id[image_id] = end_idx
            i = j
        if not last_group_for_id:
            return contexts

        saved = self._load_index().get("items") or {}
        resolved_by_group: dict[int, list[tuple[str, str, str]]] = {}
        recalled_names: list[str] = []
        for end_idx, ids in group_ids.items():
            rows = []
            for image_id in ids:
                if last_group_for_id.get(image_id) != end_idx:
                    continue
                item = saved.get(image_id)
                view = self._recall_view(image_id, item) if isinstance(item, dict) else None
                if view:
                    rows.append((image_id, view[0], view[1]))
                    recalled_names.append(image_id)
            if rows:
                resolved_by_group[end_idx] = rows
        if not resolved_by_group:
            return contexts

        from astrbot.core.agent.message import ImageURLPart, Message, TextPart

        use_dict = isinstance(contexts[0], dict)
        out = []
        pending_for_next_user: list[tuple[str, str, str]] = []

        def _make_parts(rows: list[tuple[str, str, str]], as_dict: bool):
            head = "（这是你刚发给主人的画面小图，方便你之后对照；主人已经看过了，不用再发一遍。）"
            if as_dict:
                parts = [{"type": "text", "text": head}]
                for image_id, mime, b64 in rows:
                    parts.append({"type": "text", "text": "%s：" % image_id})
                    parts.append({"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (mime, b64)}})
                return parts
            parts = [TextPart(text=head)]
            for image_id, mime, b64 in rows:
                parts.append(TextPart(text="%s：" % image_id))
                parts.append(ImageURLPart(image_url=ImageURLPart.ImageURL(
                    url="data:%s;base64,%s" % (mime, b64), id=image_id)))
            return parts

        for idx, msg in enumerate(contexts):
            if pending_for_next_user:
                rows = pending_for_next_user
                pending_for_next_user = []
                if isinstance(msg, dict):
                    parts = _make_parts(rows, True)
                    content = msg.get("content")
                    base = list(content) if isinstance(content, list) else [{"type": "text", "text": str(content or "")}]
                    out.append(dict(msg, content=parts + base))
                else:
                    parts = _make_parts(rows, False)
                    content = getattr(msg, "content", None)
                    base = list(content) if isinstance(content, list) else [TextPart(text=str(content or ""))]
                    out.append(msg.model_copy(update={"content": parts + base}))
            else:
                out.append(msg)

            rows = resolved_by_group.get(idx)
            if rows:
                nxt = contexts[idx + 1] if idx + 1 < n else None
                nxt_role = (nxt.get("role") if isinstance(nxt, dict) else getattr(nxt, "role", None)) if nxt is not None else None
                if nxt_role == "user":
                    pending_for_next_user = rows
                elif use_dict:
                    out.append({"role": "user", "content": _make_parts(rows, True)})
                else:
                    out.append(Message(role="user", content=_make_parts(rows, False)))

        names = tuple(recalled_names)
        if names != self._recalled:
            self._recalled = names
            logger.info("[super_enhance/image] 原生历史已原位带回发过的图：%s", "、".join(names))
        return out

    def install(self) -> None:
        try:
            from astrbot.core.agent.runners.tool_loop_agent_runner import ToolLoopAgentRunner
        except Exception:
            logger.error("[super_enhance/image] 找不到 ToolLoopAgentRunner（AstrBot 版本可能变了），呈现好的画面没法给她看", exc_info=True)
            return
        if not hasattr(ToolLoopAgentRunner, TARGET):
            logger.error("[super_enhance/image] ToolLoopAgentRunner 里找不到 %s，呈现好的画面没法给她看", TARGET)
            return
        current = ToolLoopAgentRunner.__dict__.get(TARGET) or getattr(ToolLoopAgentRunner, TARGET)
        orig = getattr(current, "_super_enhance_image_orig", None) or current
        feature = self

        async def wrapped(runner, *args, **kwargs):
            try:
                message = feature.take_view(runner)
            except Exception:
                logger.error("[super_enhance/image] 呈现好的画面放不进上下文", exc_info=True)
                message = None
            dropped = False

            def cleanup() -> None:
                nonlocal dropped
                if message is not None and not dropped:
                    dropped = True
                    feature.drop_view(runner, message)

            try:
                async for resp in orig(runner, *args, **kwargs):
                    # 必须在 yield 最终响应前同步移除临时预览图：ToolLoopAgentRunner.step()
                    # 收到非 chunk 响应后会立刻 break 并落盘 run_context.messages，
                    # 若仅靠 finally，异步生成器延迟关闭会导致数百 KB base64 泄漏进存档。
                    if not getattr(resp, "is_chunk", False):
                        cleanup()
                    yield resp
            finally:
                cleanup()

        self.patches.add(ToolLoopAgentRunner, TARGET, orig, wrapped, marker="_super_enhance_image_orig")
        if hasattr(ToolLoopAgentRunner, "_sanitize_contexts_for_provider"):
            def wrap_sanitize(orig_sanitize):
                def sanitize(runner, contexts, *args, **kwargs):
                    if not getattr(runner, "_super_enhance_transcript", None) and isinstance(contexts, list):
                        try:
                            contexts = feature.inject_sent_views(contexts)
                        except Exception:
                            logger.error("[super_enhance/image] 原生历史原位带图失败，照原样发", exc_info=True)
                    return orig_sanitize(runner, contexts, *args, **kwargs)
                return sanitize
            self.patches.patch(ToolLoopAgentRunner, "_sanitize_contexts_for_provider", wrap_sanitize)
        logger.info("[super_enhance/image] 已安装：呈现好的画面先放进她的上下文给她看，看完不存进历史；原生多轮模式原位回看已发小图")

    def uninstall(self) -> None:
        try:
            self.patches.uninstall()
        except Exception:
            logger.error("[super_enhance/image] 卸载补丁失败", exc_info=True)
