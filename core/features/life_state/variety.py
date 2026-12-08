"""世界线 V2 活世界引擎：双层「框架 + 子项」抽签、确定性因果维护与位置进度现算。

核心设计（经 Opus 5.5 + 4cmed 双轮复审定稿）：
1. 配置与运行态彻底分离：
   - ``frames.json``（``FrameStore``）只存用户自定义框架配置；未改时走代码默认，恢复默认绝不丢进度；
   - 近 30 天的地点冷却与位置/手艺进度直接从世界线（``world/*.json``）现算；
   - ``frame_archive.json``（``FrameArchive``）为独立引擎只写小文件，仅保存一次性子项退休表、
     维护锚点与 30 天世界线删盘前的归档摘要/因果累计。
2. 两层独立概率与冷却：
   - 外层 Frame：1~2 天短硬冷 + 软恢复 + 近 14 天次数除权；外层概率完全不受子项数量影响；
   - 内层 Item：10~25 天长硬冷或 ``once=True`` 一次性退休；
   - 默认全家跨日夜全局共享冷却（仅少数个人谋生框架按人算）。
3. 确定性因果维护：
   - 锚点取该维护子项上次成功落盘（未 ``real_stop``）的结束时间，绝不依赖自由文本状态词；
   - 柴炉时长跨全员合并区间求并集、打捞按「趟（间隔>3h）」算且排除卖废铜、
     恶劣天气按「场（间隔≥12h）」聚类、冬衣磨损校验 ``outfit`` 实穿。
"""

from __future__ import annotations

import collections
import copy
import datetime
import random
import re
import threading
from pathlib import Path

from ...common import jsonio
from .frames_data import (
    CABIN_BOUND_WORDS,
    CATEGORY_LABELS,
    CAUSAL_LABELS,
    DEFAULT_FRAMES_RAW,
    DRAWN_ORIGIN_KINDS,
    FRAME_CATEGORIES,
    LEGACY_TEXT_TO_ITEM,
    LINK_LABELS,
    MODE_LABELS,
    MOOD_STATE_CODES,
    TIME_SLOT_LABELS,
    TWIST_PEOPLE,
    V2_ACTION_ORIGIN_KINDS,
    V2_IDLE_ORIGIN_KINDS,
    WX_LABELS,
)
from .menu import draw_meals

# ---------------------------------------------------------------- 天气 / 基调 / 心情 / 意外

WEATHER_BY_SEASON = {
    "spring": ("晴", "多云", "春雨绵绵", "起风", "阴天", "回暖的大晴天"),
    "summer": ("晴热", "闷热", "雷阵雨", "午后暴雨", "多云", "傍晚起了凉风"),
    "autumn": ("秋高气爽的晴天", "多云", "小雨", "清早起雾", "大风降温", "阴天微凉"),
    "winter": ("晴冷", "阴天", "小雪", "大雪", "寒风", "雨夹雪", "冬日暖阳"),
}
SEA_WEATHER_BY_SEASON = {
    "spring": ("晴", "多云", "春雨绵绵", "海上起雾", "起风", "阴天"),
    "summer": ("晴热", "闷热", "雷阵雨", "午后暴雨", "海上起雾", "傍晚起了凉风"),
    "autumn": ("秋高气爽的晴天", "多云", "连着下雨", "大风降温", "台风过境，风大雨大", "海上起雾", "阴天微凉"),
    "winter": ("晴冷", "阴天", "寒风", "海上起雾", "冷雨", "雨夹雪", "小雪", "大雪", "冬日暖阳"),
}
WEATHER_BY_HOME = {"海边小镇": SEA_WEATHER_BY_SEASON}

TONES = (
    "悠闲", "忙碌", "外出多", "宅家多", "热闹", "安静",
    "懒散", "充实紧凑", "随性（想到哪做到哪）", "一心扑在一件事上",
    "见了很多人", "温馨", "有点折腾", "按部就班",
)

MOODS = (
    "元气满满", "懒洋洋的", "有点小得意", "心情很好，看什么都顺眼",
    "有点闷闷不乐（为一件小事，什么事你定）", "心不在焉、老走神", "好奇心旺盛", "有点怀旧",
    "干劲十足", "有点小脾气", "想一个人安静待会儿", "兴奋，在期待着什么",
    "有点犯迷糊", "多愁善感", "特别黏人", "有点害羞",
    "心血来潮想搞点新花样", "平静满足",
)

ACCIDENTS = (
    "镇上停电了大半天，原本的打算全得改",
    "走着走着迷了路，绕了好大一圈才回来",
    "捡到一只走失或受伤的小动物，得照顾它、帮它找主人",
    "有样要紧的东西不见了，翻遍了也找不到，最后在意想不到的地方找到",
    "不小心闯了个小祸（弄坏或弄脏了别人的东西），得去道歉、想办法弥补",
    "镇上来了个奇怪的陌生人，惹得大家议论纷纷",
    "被卷进一场邻里小纠纷，帮着劝和",
    "撞见一件让人发毛的怪事（怪声、怪影），最后弄清是虚惊一场",
    "常走的路或桥坏了，只能绕远路，计划全乱",
    "有人急匆匆跑来求助，耽误了大半天",
    "原定的事临时取消，突然空出一大段时间",
    "被人误会了一件事，费了好一番口舌才解释清楚",
    "两人在外面走散了，互相找了好半天",
    "收到一个意想不到的好消息",
    "在不常去的地方发现一样被人藏起来的东西",
    "住处有东西出了毛病（门锁卡住、水管坏了之类），折腾了半天",
    "船屋有东西出了毛病（舱门卡住、舱板松了之类），折腾了半天",
    "风浪骤起或大雾封港，船出不去、原本要去的地方去不成了，计划全乱",
)
ACCIDENT_WHERE = {
    "镇上停电了大半天，原本的打算全得改": "穗织",
    "住处有东西出了毛病（门锁卡住、水管坏了之类），折腾了半天": "穗织",
    "常走的路或桥坏了，只能绕远路，计划全乱": "穗织",
    "船屋有东西出了毛病（舱门卡住、舱板松了之类），折腾了半天": "海边小镇",
    "风浪骤起或大雾封港，船出不去、原本要去的地方去不成了，计划全乱": "海边小镇",
}
ACCIDENT_WX = {
    "风浪骤起或大雾封港，船出不去、原本要去的地方去不成了，计划全乱": "bad_wx",
    "走着走着迷了路，绕了好大一圈才回来": "outdoor_ok",
    "两人在外面走散了，互相找了好半天": "outdoor_ok",
}

# 抽签与冷却常量
WINDOW_FRAME_PICK = 2
WINDOW_TOGETHER_PICK = 1
WINDOW_IDLE_PICK = 2
WINDOW_ACCIDENT_CHANCE = 0.03
FOIL_WINDOW_CHANCE = 0.25
MAX_FOILED_PER_DAY = 1
ACCIDENT_LOOKBACK = 30
SEED_KEEP_DAYS = 40
WEATHER_KEEP = 0.5
HISTORY_LOOKBACK_DAYS = 30
FRESH_BONUS_DAYS = 14
FRESH_BONUS_MULT = 2.0
MAX_ITEM_MULTIPLIER = 3.0
FRAME_WEIGHT_MAX = 5.0
FRAME_TEXT_MAX = 120
FRAME_NAME_MAX = 24
FRAME_ID_MAX = 40
ITEM_ID_MAX = 60

# 确定性因果阈值
CAUSAL_SEA_WORK_TRIPS = 2
CAUSAL_BAD_WEATHER_STORMS = 2
CAUSAL_STOVE_HOURS = 36.0
CAUSAL_ROUGH_OUTINGS = 3

_BANISH_POOL_RE = re.compile(r"(?:不许|不准)(?:再)?(?:回|进|靠近|露面)|(?:已被|被)(?:赶出|驱逐)")
_WINTER_COAT_WORDS = ("棉袄", "棉衣", "大衣", "厚衣", "冬衣", "厚外套", "绒衣", "毛衣", "棉袍")
_SEA_PLACE_WORDS = ("水下旧街", "打捞船", "海底隧道", "沉没", "水下", "小潜艇", "旧街水下", "近海", "打捞区", "海湾")
_ROUGH_OUTING_KEYWORDS = ("劈柴", "倒树", "圆木", "柴料场", "废楼", "二三楼", "礁石滩", "小礁岛", "漂流物小湾")

_WX_SHORT_TAG = {
    "sunny": "晴朗少云",
    "dry": "无中大雨",
    "calm": "风平无雾",
    "dive": "适合下水",
    "sub": "适合出潜",
    "rain": "小雨",
    "mid_rain": "中雨",
    "heavy_rain": "大雨/暴雨",
    "pre_storm": "暴雨将至前",
    "light_snow": "零星小雪",
    "sleet": "雨夹雪",
    "snow": "下雪",
    "heavy_snow": "大雪/厚雪",
    "light_fog": "薄雾",
    "heavy_fog": "浓雾",
    "fog_clear": "雾散转清",
    "fog": "起雾",
    "wind": "5~6级风",
    "strong_wind": "6~7级大风",
    "gale": "狂风",
    "cold": "天寒",
    "freeze": "冰点严寒",
    "winter_sun": "冬日暖阳",
    "hot": "炎热",
    "hot_sun": "烈日",
    "hot_muggy": "雷雨前闷热",
    "after_storm": "风雨刚过放晴",
}

_FOIL_DISCOVER_TEXT = {
    "wx_calm_bad": "到船边一看海面风浪发浑（或起了海雾），不便乘船或下水",
    "wx_dive_bad": "到船边一看外头风浪偏大或海雾正浓，不便下水",
    "wx_dive_murky": "探身往水里一望，刚下过雨海水还浑着看不清，改天再来",
    "wx_sub_bad": "到港边一看风浪太大，小潜艇不好出港下潜",
    "wx_sunny_rain": "探头看海面阴云压过来、眼看要落雨",
    "wx_sunny_cloud": "到甲板一看天色阴沉返潮、没日头晒不透",
    "wx_sunny_wind": "探头见外头风浪太大、不便出去折腾",
    "wx_dry_rain": "探头见外头落起雨、不便久待",
}


# ---------------------------------------------------------------- 基础清洗与数据结构

def _clean_id(value: str, limit: int) -> str:
    raw = re.sub(r"[^a-zA-Z0-9_\-]", "_", str(value or "").strip())
    return raw.strip("_")[:limit]


def _clean_weight(value) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError("权重要填数字")
    if not 0.0 <= n <= FRAME_WEIGHT_MAX:
        raise ValueError("权重要在 0 到 %g 之间" % FRAME_WEIGHT_MAX)
    return round(n, 2)


def _clean_people_w(raw) -> dict[str, float]:
    if isinstance(raw, (int, float)):
        val = _clean_weight(raw)
        return {name: val for name in TWIST_PEOPLE}
    if not isinstance(raw, dict):
        return {name: 0.0 for name in TWIST_PEOPLE}
    return {name: _clean_weight(raw.get(name, 0.0)) for name in TWIST_PEOPLE}


def _clean_int(value, lo: int, hi: int, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError("天数要填整数")
    return max(lo, min(hi, n))


def _clean_temp(value, lo: float = -30.0, hi: float = 45.0, label: str = "最低气温") -> float | None:
    if value is None or value == "":
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError("%s要填数字" % label)
    if not lo <= n <= hi:
        raise ValueError("%s要在 %g 到 %g 之间" % (label, lo, hi))
    return round(n, 1)


def _clean_mood_states(value) -> list[str]:
    if not value:
        return []
    raw = [value] if isinstance(value, str) else list(value)
    out: list[str] = []
    for x in raw:
        code = str(x or "").strip()
        if code and code in MOOD_STATE_CODES and code not in out:
            out.append(code)
    return out


def default_frames() -> list[dict]:
    return copy.deepcopy(list(DEFAULT_FRAMES_RAW))


def clean_item(raw: dict, fallback_id: str = "") -> dict:
    if not isinstance(raw, dict):
        raise ValueError("子项格式不对")
    text = re.sub(r"\s+", " ", str(raw.get("text") or "")).strip()
    if not text:
        raise ValueError("子项内容不能空")
    if len(text) > FRAME_TEXT_MAX:
        raise ValueError("子项内容太长（最多 %d 字）" % FRAME_TEXT_MAX)
    iid = _clean_id(raw.get("id") or fallback_id, ITEM_ID_MAX)
    if not iid:
        raise ValueError("子项缺少有效 id")
    w = _clean_people_w(raw.get("w"))
    if not any(w.values()):
        raise ValueError("至少给一个人大于 0 的权重")
    mode = str(raw.get("mode") or "solo").strip()
    if mode not in MODE_LABELS:
        mode = "solo"
    time_slot = str(raw.get("time_slot") or "any").strip()
    if time_slot not in TIME_SLOT_LABELS:
        time_slot = "any"
    once = bool(raw.get("once"))
    hard_cool = 999 if once else _clean_int(raw.get("hard_cool"), 0, 999, 12)
    full_cool = 999 if once else max(hard_cool, _clean_int(raw.get("full_cool"), 0, 999, 24))
    wx = str(raw.get("wx") or "").strip()
    if wx not in WX_LABELS:
        raise ValueError("天气条件不支持：%s" % wx)
    link = str(raw.get("link") or "").strip()
    if link not in LINK_LABELS:
        raise ValueError("联动条件不支持：%s" % link)
    causal = str(raw.get("causal") or "").strip()
    if causal not in CAUSAL_LABELS:
        raise ValueError("因果条件不支持：%s" % causal)
    big = bool(raw.get("big"))
    short = bool(raw.get("short")) and not big
    cb = raw.get("cabin_bound")
    # 若前端未显式锁定 cabin_bound（或为 None），按新文本关键词自动推算；显式传 bool 时按用户设置
    cabin_bound = bool(cb) if isinstance(cb, bool) else any(k in text for k in CABIN_BOUND_WORDS)
    tags = [str(t).strip() for t in (raw.get("tags") or []) if str(t).strip()]
    sh = raw.get("shared")
    return {
        "id": iid,
        "text": text,
        "w": w,
        "mode": mode,
        "time_slot": time_slot,
        "hard_cool": hard_cool,
        "full_cool": full_cool,
        "once": once,
        "wx": wx,
        "link": link,
        "causal": causal,
        "outdoor": bool(raw.get("outdoor")),
        "short": short,
        "big": big,
        "low_tide": bool(raw.get("low_tide")),
        "min_temp": _clean_temp(raw.get("min_temp")),
        "min_water": _clean_temp(raw.get("min_water"), lo=-5.0, hi=40.0, label="最低水温"),
        "when": re.sub(r"\s+", " ", str(raw.get("when") or "")).strip()[:24],
        "playful": max(0, min(2, _clean_int(raw.get("playful"), 0, 2, 0))),
        "cabin_bound": cabin_bound,
        "tags": list(dict.fromkeys(tags)),
        "mood_states": _clean_mood_states(raw.get("mood_states")),
        "shared": (bool(sh) if sh is not None else None),
    }


def clean_frame(raw: dict, *, strict: bool = False) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("框架格式不对")
    fid = _clean_id(raw.get("id"), FRAME_ID_MAX)
    if not fid:
        raise ValueError("框架缺少有效 id")
    name = re.sub(r"\s+", " ", str(raw.get("name") or "")).strip()[:FRAME_NAME_MAX]
    if not name:
        raise ValueError("框架名称不能空")
    cat = str(raw.get("category") or "cabin").strip()
    if cat not in CATEGORY_LABELS:
        cat = "cabin"
    w = _clean_people_w(raw.get("w"))
    if not any(w.values()):
        raise ValueError("框架至少给一个人大于 0 的权重")
    hard_cool = _clean_int(raw.get("hard_cool"), 0, 90, 2)
    full_cool = max(hard_cool, _clean_int(raw.get("full_cool"), 0, 120, 10))
    kws = [re.sub(r"\s+", "", str(k)) for k in (raw.get("place_keywords") or []) if str(k).strip()]
    items_raw = raw.get("items") or []
    items: list[dict] = []
    seen_iids: set[str] = set()
    for idx, it in enumerate(items_raw):
        try:
            ci = clean_item(it, fallback_id=f"{fid}_{idx + 1}")
        except ValueError as exc:
            if strict:
                lbl = str((it or {}).get("id") or f"#{idx + 1}") if isinstance(it, dict) else f"#{idx + 1}"
                raise ValueError(f"框架「{name}」子项 {lbl}：{exc}") from exc
            continue
        if ci["id"] in seen_iids:
            continue
        seen_iids.add(ci["id"])
        items.append(ci)
    return {
        "id": fid,
        "name": name,
        "category": cat,
        "home": re.sub(r"\s+", "", str(raw.get("home") or ""))[:16],
        "w": w,
        "hard_cool": hard_cool,
        "full_cool": full_cool,
        "shared": bool(raw.get("shared", True)),
        "place_keywords": list(dict.fromkeys(k for k in kws if k)),
        "track_progress": bool(raw.get("track_progress")),
        "foilable": bool(raw.get("foilable")),
        "no_quota": bool(raw.get("no_quota")),
        "items": items,
    }


def normalize_frames(data) -> list[dict]:
    """加载 frames.json 并按 id 合并代码新增默认框架/子项（不复活用户删掉的默认项）。"""
    defaults = default_frames()
    if not isinstance(data, dict) or not isinstance(data.get("frames"), list):
        return defaults
    dismissed_frames = set(str(x) for x in (data.get("_dismissed_frames") or []) if x)
    dismissed_items = set(str(x) for x in (data.get("_dismissed_items") or []) if x)
    seen_default_frames = set(str(x) for x in (data.get("_seen_frames") or []) if x)
    seen_default_items = set(str(x) for x in (data.get("_seen_items") or []) if x)

    out: list[dict] = []
    by_id: dict[str, dict] = {}
    all_iids: set[str] = set()
    for row in data["frames"]:
        try:
            cf = clean_frame(row)
        except ValueError:
            continue
        if cf["id"] in by_id:
            continue
        uniq_items = []
        for it in cf["items"]:
            if it["id"] not in all_iids:
                all_iids.add(it["id"])
                uniq_items.append(it)
        cf["items"] = uniq_items
        by_id[cf["id"]] = cf
        out.append(cf)

    # 合并代码版本中新增的默认框架与子项
    for df in defaults:
        fid = df["id"]
        if fid not in by_id:
            if fid not in dismissed_frames and fid not in seen_default_frames:
                fresh_f = copy.deepcopy(df)
                fresh_f["items"] = [it for it in fresh_f["items"] if it["id"] not in all_iids]
                for it in fresh_f["items"]:
                    all_iids.add(it["id"])
                by_id[fid] = fresh_f
                out.append(fresh_f)
            continue
        cur_f = by_id[fid]
        for dit in df["items"]:
            iid = dit["id"]
            if iid not in all_iids and iid not in dismissed_items and iid not in seen_default_items:
                all_iids.add(iid)
                cur_f["items"].append(copy.deepcopy(dit))
    return out


def index_frames(frames: list[dict]) -> tuple[dict[str, dict], dict[str, dict], dict[str, dict]]:
    """返回 (frame_by_id, item_by_id, item_to_frame)。"""
    f_map: dict[str, dict] = {}
    i_map: dict[str, dict] = {}
    i2f: dict[str, dict] = {}
    for fr in frames or ():
        if not isinstance(fr, dict) or not fr.get("id"):
            continue
        f_map[fr["id"]] = fr
        for it in fr.get("items") or ():
            if isinstance(it, dict) and it.get("id"):
                i_map[it["id"]] = it
                i2f[it["id"]] = fr
    return f_map, i_map, i2f


def text_to_item_map(frames: list[dict]) -> dict[str, tuple[str, str]]:
    """原文 -> (frame_id, item_id) 映射（含 LEGACY_TEXT_TO_ITEM 显式映射）。"""
    out = dict(LEGACY_TEXT_TO_ITEM)
    for fr in frames or ():
        fid = str(fr.get("id") or "")
        for it in fr.get("items") or ():
            txt = str(it.get("text") or "").strip()
            iid = str(it.get("id") or "")
            if txt and fid and iid:
                out[txt] = (fid, iid)
    return out


# ---------------------------------------------------------------- 两个极简存储：配置 vs 归档

class FrameStore:
    """框架配置存储（``frames.json``，仅网页修改后才落盘；恢复默认直接删文件不丢进度）。"""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self._cache: tuple[int, list[dict]] | None = None
        self._lock = threading.RLock()

    def custom(self) -> bool:
        with self._lock:
            return self.path.exists()

    def load(self) -> list[dict]:
        with self._lock:
            if not self.path.exists():
                self._cache = None
                return default_frames()
            ver = self.path.stat().st_mtime_ns
            if self._cache is not None and self._cache[0] == ver:
                return copy.deepcopy(self._cache[1])
            try:
                raw = jsonio.load(self.path, {})
                frames = normalize_frames(raw)
            except Exception:
                return default_frames()
            self._cache = (ver, frames)
            return copy.deepcopy(frames)

    def save(self, frames: list[dict]) -> None:
        with self._lock:
            defs = default_frames()
            def_fids = {f["id"] for f in defs}
            def_iids = {it["id"] for f in defs for it in f["items"]}
            cleaned = [clean_frame(f, strict=True) for f in frames]
            cur_fids = {f["id"] for f in cleaned}
            cur_iids = {it["id"] for f in cleaned for it in f["items"]}
            payload = {
                "version": 2,
                "frames": cleaned,
                "_seen_frames": sorted(def_fids),
                "_seen_items": sorted(def_iids),
                "_dismissed_frames": sorted(def_fids - cur_fids),
                "_dismissed_items": sorted(def_iids - cur_iids),
            }
            jsonio.save(self.path, payload, indent=1)
            self._cache = (self.path.stat().st_mtime_ns, cleaned)

    def reset(self) -> None:
        with self._lock:
            if self.path.exists():
                self.path.unlink()
            self._cache = None


class FrameArchive:
    """独立引擎只写小状态（``frame_archive.json``）：存一次性退休、维护锚点与 30 天外归档摘要。"""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self._cache: tuple[int, dict] | None = None
        self._lock = threading.RLock()

    @staticmethod
    def _blank() -> dict:
        return {
            "version": 1,
            "done_items": {},
            "last_maint_at": {},
            "archived_notes": {},
            "archived_item_notes": {},
            "archived_days": [],
            "archived_storm_days": [],
            "archived_causal": {
                "sea_work_trips": {},
                "bad_weather_storms": {},
                "stove_hours": {},
                "rough_outing_by_bot": {},
            },
        }

    def load(self) -> dict:
        with self._lock:
            if not self.path.exists():
                self._cache = None
                return self._blank()
            ver = self.path.stat().st_mtime_ns
            if self._cache is not None and self._cache[0] == ver:
                return copy.deepcopy(self._cache[1])
            raw = jsonio.load(self.path, {})
            out = self._blank()
            if isinstance(raw, dict):
                if isinstance(raw.get("done_items"), dict):
                    out["done_items"] = dict(raw["done_items"])
                if isinstance(raw.get("last_maint_at"), dict):
                    out["last_maint_at"] = dict(raw["last_maint_at"])
                if isinstance(raw.get("archived_notes"), dict):
                    out["archived_notes"] = {
                        str(k): list(v) for k, v in raw["archived_notes"].items() if isinstance(v, list)
                    }
                if isinstance(raw.get("archived_item_notes"), dict):
                    out["archived_item_notes"] = {
                        str(k): list(v) for k, v in raw["archived_item_notes"].items() if isinstance(v, list)
                    }
                if isinstance(raw.get("archived_days"), list):
                    out["archived_days"] = sorted({str(x)[:10] for x in raw["archived_days"] if x})
                if isinstance(raw.get("archived_storm_days"), list):
                    out["archived_storm_days"] = sorted({str(x)[:10] for x in raw["archived_storm_days"] if x})
                if isinstance(raw.get("archived_causal"), dict):
                    for ck in out["archived_causal"]:
                        val = raw["archived_causal"].get(ck)
                        if isinstance(val, dict):
                            out["archived_causal"][ck] = copy.deepcopy(val)
            self._cache = (ver, out)
            return copy.deepcopy(out)

    def _save(self, data: dict) -> None:
        with self._lock:
            jsonio.save(self.path, data, indent=1)
            self._cache = (self.path.stat().st_mtime_ns, copy.deepcopy(data))

    def mark_done_item(self, item_id: str, date_text: str, by: str = "", note: str = "") -> bool:
        iid = str(item_id or "").strip()
        if not iid:
            return False
        with self._lock:
            data = self.load()
            if iid in data["done_items"]:
                return False
            data["done_items"][iid] = {
                "date": str(date_text or "")[:10],
                "by": str(by or ""),
                "note": str(note or "")[:80],
            }
            self._save(data)
            return True

    def unmark_done_item(self, item_id: str) -> bool:
        iid = str(item_id or "").strip()
        with self._lock:
            data = self.load()
            if iid not in data["done_items"]:
                return False
            data["done_items"].pop(iid, None)
            self._save(data)
            return True

    def mark_maint_done(self, item_id: str, at_text: str) -> bool:
        iid = str(item_id or "").strip()
        at = str(at_text or "").strip()[:16]
        if not iid or not at:
            return False
        with self._lock:
            data = self.load()
            prev = str(data["last_maint_at"].get(iid) or "")
            if prev and prev >= at:
                return False
            data["last_maint_at"][iid] = at
            self._save(data)
            return True

    def add_archived_note(self, frame_id: str, entry: dict, limit: int = 6) -> None:
        fid = str(frame_id or "").strip()
        if not fid or not isinstance(entry, dict):
            return
        with self._lock:
            data = self.load()
            lst = list(data["archived_notes"].get(fid) or [])
            sig = (entry.get("date"), entry.get("text"))
            if not any((x.get("date"), x.get("text")) == sig for x in lst if isinstance(x, dict)):
                lst.append({
                    "date": str(entry.get("date") or "")[:10],
                    "who": str(entry.get("who") or ""),
                    "text": str(entry.get("text") or "")[:80],
                })
                lst.sort(key=lambda x: str(x.get("date") or ""))
                data["archived_notes"][fid] = lst[-limit:]
                self._save(data)

    def archive_days(
        self,
        world,
        dates: list[str],
        frames: list[dict],
        labels: dict | None = None,
        weather_of=None,
        home: str = "",
    ) -> int:
        """在 world.prune() 删除旧世界线文件前，将待删日期的摘要、一次性退休与因果计数归档。"""
        if world is None or not dates:
            return 0
        f_map, i_map, _ = index_frames(frames)
        t2i = text_to_item_map(frames)
        lbl = labels or {}
        with self._lock:
            data = self.load()
            changed = False
            done_days = set(data.get("archived_days") or ())
            storm_days = set(data.get("archived_storm_days") or ())
            for d_str in sorted(set(str(d)[:10] for d in dates if d)):
                entries = [e for e in (world.entries(d_str) or []) if isinstance(e, dict)]
                already_done = d_str in done_days
                if weather_of is not None and home and d_str not in storm_days:
                    storm_days.add(d_str)
                    changed = True
                    if _day_had_bad_weather(d_str, weather_of, home):
                        data["archived_causal"]["bad_weather_storms"][d_str] = 1
                if already_done:
                    continue
                done_days.add(d_str)
                changed = True
                if not entries:
                    continue
                # 1) 归档一次性项、维护锚点与地点摘要
                day_notes = _extract_day_notes(entries, d_str, frames, f_map, i_map, t2i, lbl)
                for fid, nlist in day_notes.items():
                    if not (f_map.get(fid) or {}).get("track_progress"):
                        continue
                    cur = list(data["archived_notes"].get(fid) or [])
                    for one in nlist:
                        sig = (one["date"], one["text"])
                        if not any((x.get("date"), x.get("text")) == sig for x in cur if isinstance(x, dict)):
                            cur.append(one)
                            changed = True
                    cur.sort(key=lambda x: str(x.get("date") or ""))
                    data["archived_notes"][fid] = cur[-6:]
                    for one in nlist:
                        oiid = str(one.get("item_id") or "").strip()
                        if oiid and "track_skill" in ((i_map.get(oiid) or {}).get("tags") or ()):
                            icur = list(data["archived_item_notes"].get(oiid) or [])
                            sig = (one["date"], one["text"])
                            if not any((x.get("date"), x.get("text")) == sig for x in icur if isinstance(x, dict)):
                                icur.append(one)
                                changed = True
                            icur.sort(key=lambda x: str(x.get("date") or ""))
                            data["archived_item_notes"][oiid] = icur[-4:]
                for e in entries:
                    if str(e.get("who") or "") == "master":
                        continue
                    from .world import real_stop as _real_stop
                    if _real_stop(e):
                        continue
                    fid, iid = _resolve_entry_frame_item(e, t2i)
                    if iid and iid in i_map:
                        it = i_map[iid]
                        if it.get("once") and iid not in data["done_items"]:
                            data["done_items"][iid] = {
                                "date": d_str,
                                "by": str(e.get("who") or ""),
                                "note": _format_entry_snippet(e)[:80],
                            }
                            changed = True
                        if it.get("causal"):
                            end_t = str(e.get("end") or e.get("start") or "")[:16]
                            if end_t and end_t > str(data["last_maint_at"].get(iid) or ""):
                                data["last_maint_at"][iid] = end_t
                                changed = True
                            who_id = str(e.get("who") or "").strip()
                            if end_t and who_id:
                                who_key = f"{iid}::{who_id}"
                                if end_t > str(data["last_maint_at"].get(who_key) or ""):
                                    data["last_maint_at"][who_key] = end_t
                                    changed = True
                # 2) 归档当日因果累计（柴炉并集时长、出海打捞趟数、穿冬衣粗活次数、大风大雨场次）
                st_h = _day_stove_union_hours(entries, d_str)
                if st_h > 0:
                    data["archived_causal"]["stove_hours"][d_str] = round(st_h, 2)
                    changed = True
                trips = _day_sea_trips(entries, i_map, t2i)
                if trips > 0:
                    data["archived_causal"]["sea_work_trips"][d_str] = trips
                    changed = True
                rough_map = _day_rough_outings(entries, i_map, t2i)
                for b_id, cnt in rough_map.items():
                    if cnt > 0:
                        b_dict = data["archived_causal"]["rough_outing_by_bot"].setdefault(b_id, {})
                        b_dict[d_str] = cnt
                        changed = True
            if changed:
                data["archived_days"] = sorted(done_days)
                data["archived_storm_days"] = sorted(storm_days)
                self._save(data)
            return 1 if changed else 0


# ---------------------------------------------------------------- 世界线现算引擎（进度 / 冷却 / 因果）

def _resolve_entry_frame_item(entry: dict, t2i: dict[str, tuple[str, str]]) -> tuple[str, str]:
    orig = entry.get("origin")
    if not isinstance(orig, dict):
        return "", ""
    fid = str(orig.get("frame") or "").strip()
    iid = str(orig.get("item") or "").strip()
    if fid and iid:
        return fid, iid
    txt = str(orig.get("text") or "").strip()
    if txt and txt in t2i:
        return t2i[txt]
    return fid, iid


def _match_place_frame(place_text: str, frames: list[dict]) -> str:
    """只匹配结构化 place 字段，绝不扫 doing 正文。"""
    plc = str(place_text or "").strip()
    if not plc:
        return ""
    for fr in frames or ():
        for kw in fr.get("place_keywords") or ():
            if kw and kw in plc:
                return str(fr["id"])
    return ""


def _format_entry_snippet(entry: dict, tail_entry: dict | None = None) -> str:
    """拼接 doing → result，去重前缀截断 ≤60 字；无 result 自动退回 doing。"""
    doing = re.sub(r"\s+", " ", str(entry.get("doing") or "")).strip()
    res_src = tail_entry if tail_entry is not None else entry
    res = re.sub(r"\s+", " ", str(res_src.get("result") or "")).strip()
    if not doing:
        out = res
    elif not res or res in doing or doing in res:
        out = res if len(res) >= len(doing) else doing
    elif len(res) <= 10 and any(w in res for w in ("回船屋", "回舱", "回去", "收好")):
        out = doing
    else:
        out = f"{doing} → {res}"
    return out if len(out) <= 60 else out[:59] + "…"


def _minutes_of_hhmm(dt_text: str, date_text: str) -> int | None:
    s = str(dt_text or "").strip()
    if len(s) < 16 or s[:10] != date_text:
        return None
    try:
        return int(s[11:13]) * 60 + int(s[14:16])
    except Exception:
        return None


def _extract_day_notes(
    entries: list[dict],
    date_text: str,
    frames: list[dict],
    f_map: dict[str, dict],
    i_map: dict[str, dict],
    t2i: dict[str, tuple[str, str]],
    labels: dict,
    now_dt: datetime.datetime | None = None,
) -> dict[str, list[dict]]:
    """提取单日各框架的进度摘要（过滤 real_stop、未来未结束预排段、串接同地点 continue 尾段、合并双人同行）。"""
    from .world import is_event as _is_event, parse_time as _parse_time, real_stop as _real_stop

    now_flat = now_dt.replace(tzinfo=None) if now_dt is not None else None
    is_today = now_flat is not None and date_text == now_flat.strftime("%Y-%m-%d")

    def _is_future_or_unfinished(ent: dict) -> bool:
        if not is_today or now_flat is None:
            return False
        st_t = _parse_time(ent.get("start"))
        if st_t is not None and st_t > now_flat:
            return True
        en_t = _parse_time(ent.get("end"))
        if en_t is not None and en_t > now_flat:
            return True
        return False

    by_bot: dict[str, list[dict]] = collections.defaultdict(list)
    for e in entries:
        who = str(e.get("who") or "")
        if who == "master" or _is_event(e) or _real_stop(e) or e.get("sleep") or e.get("idle"):
            continue
        if _is_future_or_unfinished(e):
            continue
        by_bot[who].append(e)
    for lst in by_bot.values():
        lst.sort(key=lambda x: str(x.get("start") or ""))

    raw_recs: list[tuple[str, str, int, int, str, str]] = []  # (fid, iid, st_m, en_m, who_lbl, snippet)
    for bot, lst in by_bot.items():
        w_lbl = str(labels.get(bot) or bot)
        for idx, e in enumerate(lst):
            orig = e.get("origin") if isinstance(e.get("origin"), dict) else {}
            okind = str(orig.get("kind") or "")
            if okind == "routine":
                continue
            fid, iid = _resolve_entry_frame_item(e, t2i)
            if not fid:
                fid = _match_place_frame(e.get("place"), frames)
            if not fid:
                continue
            # 串接紧邻同地点的 continue 尾段
            tail = None
            cur_plc = str(e.get("place") or "")
            for nxt in lst[idx + 1:]:
                n_orig = nxt.get("origin") if isinstance(nxt.get("origin"), dict) else {}
                if str(n_orig.get("kind") or "") != "continue":
                    break
                n_fid = _match_place_frame(nxt.get("place"), frames)
                if n_fid and n_fid != fid:
                    break
                if not n_fid and cur_plc and str(nxt.get("place") or "") != cur_plc:
                    break
                tail = nxt
            st_m = _minutes_of_hhmm(e.get("start"), date_text) or 0
            en_m = _minutes_of_hhmm((tail or e).get("end"), date_text) or (st_m + 30)
            snippet = _format_entry_snippet(e, tail)
            if snippet:
                raw_recs.append((fid, iid, st_m, en_m, w_lbl, snippet))

    # 按 (frame_id, 重叠时段) 合并双人同行记录
    grouped: dict[str, list[dict]] = collections.defaultdict(list)
    for fid, iid, st_m, en_m, w_lbl, snippet in sorted(raw_recs, key=lambda x: x[2]):
        merged = False
        for prev in grouped[fid]:
            if st_m <= prev["_en"] + 15 and en_m >= prev["_st"] - 15:
                if w_lbl not in prev["_whos"]:
                    prev["_whos"].append(w_lbl)
                if len(snippet) > len(prev["text"]):
                    prev["text"] = snippet
                if iid and not prev.get("item_id"):
                    prev["item_id"] = iid
                prev["_st"] = min(prev["_st"], st_m)
                prev["_en"] = max(prev["_en"], en_m)
                merged = True
                break
        if not merged:
            grouped[fid].append({
                "date": date_text,
                "who": w_lbl,
                "_whos": [w_lbl],
                "item_id": iid,
                "text": snippet,
                "_st": st_m,
                "_en": en_m,
            })

    out: dict[str, list[dict]] = {}
    for fid, rows in grouped.items():
        clean_rows = []
        for r in rows:
            clean_rows.append({
                "date": r["date"],
                "who": "、".join(r["_whos"]),
                "item_id": r.get("item_id") or "",
                "text": r["text"],
            })
        out[fid] = clean_rows
    return out


def _merge_minute_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    valid = sorted((int(a), int(b)) for a, b in spans if b > a)
    if not valid:
        return []
    out = [valid[0]]
    for a, b in valid[1:]:
        pa, pb = out[-1]
        if a <= pb:
            out[-1] = (pa, max(pb, b))
        else:
            out.append((a, b))
    return out


def _day_stove_union_hours(
    entries: list[dict],
    date_text: str,
    after_dt: datetime.datetime | None = None,
    before_dt: datetime.datetime | None = None,
) -> float:
    """单日柴炉燃烧并集时长（跨全员合并重叠分钟，防双倍计时；支持 before_dt 截断今日未来预排段）。"""
    from .world import is_event as _is_event, parse_time as _parse_time, real_stop as _real_stop

    spans: list[tuple[int, int]] = []
    for e in entries:
        if _is_event(e) or _real_stop(e):
            continue
        if str(e.get("stove") or "").strip() != "wood":
            continue
        st = _parse_time(e.get("start"))
        en = _parse_time(e.get("end"))
        if st is None or en is None or en <= st:
            continue
        if before_dt is not None:
            if st >= before_dt:
                continue
            en = min(en, before_dt)
            if en <= st:
                continue
        if after_dt is not None:
            if en <= after_dt:
                continue
            st = max(st, after_dt)
        if st.date().isoformat() != date_text:
            continue
        lo = st.hour * 60 + st.minute
        hi = (en.hour * 60 + en.minute) if en.date() == st.date() else 1440
        if hi > lo:
            spans.append((lo, hi))
    total_min = sum(b - a for a, b in _merge_minute_spans(spans))
    return total_min / 60.0


def _is_sea_work_entry(entry: dict, i_map: dict[str, dict], t2i: dict[str, tuple[str, str]]) -> bool:
    """判定该段是否属于真实出海/下水打捞作业（兼容 intent 打捞，严格排除单纯卖废铜）。"""
    from .world import is_event as _is_event, real_stop as _real_stop

    if str(entry.get("who") or "") == "master" or _is_event(entry) or _real_stop(entry):
        return False
    _fid, iid = _resolve_entry_frame_item(entry, t2i)
    if iid and iid in i_map:
        tags = i_map[iid].get("tags") or ()
        if "sea_work" in tags:
            return True
    plc = str(entry.get("place") or "")
    doing = str(entry.get("doing") or "")
    # 排除单纯卖废铜
    if "收购站" in plc or ("卖" in doing and "下水" not in doing and "潜" not in doing):
        return False
    if any(w in plc for w in _SEA_PLACE_WORDS) and any(k in doing for k in ("潜", "下水", "打捞", "拉网", "摸回", "扫透", "出船")):
        return True
    return False


def _day_sea_trips(
    entries: list[dict],
    i_map: dict[str, dict],
    t2i: dict[str, tuple[str, str]],
    after_dt: datetime.datetime | None = None,
    before_dt: datetime.datetime | None = None,
) -> int:
    """按「趟（相邻段间隔 >3h 算新趟）」统计单日出海/下水打捞趟数（支持 before_dt 截断未来预排段）。"""
    from .world import parse_time as _parse_time

    times: list[tuple[datetime.datetime, datetime.datetime]] = []
    for e in entries:
        if not _is_sea_work_entry(e, i_map, t2i):
            continue
        st = _parse_time(e.get("start"))
        en = _parse_time(e.get("end")) or st
        if st is None:
            continue
        if before_dt is not None and en is not None and en > before_dt:
            continue
        if after_dt is not None and en is not None and en <= after_dt:
            continue
        times.append((st, en or st))
    if not times:
        return 0
    times.sort(key=lambda x: x[0])
    trips = 1
    last_end = times[0][1]
    for st, en in times[1:]:
        if (st - last_end).total_seconds() > 3 * 3600:
            trips += 1
        last_end = max(last_end, en)
    return trips


def _day_rough_outings(
    entries: list[dict],
    i_map: dict[str, dict],
    t2i: dict[str, tuple[str, str]],
    after_dt: datetime.datetime | None = None,
    after_by_bot: dict[str, datetime.datetime | None] | None = None,
    before_dt: datetime.datetime | None = None,
) -> dict[str, int]:
    """按人统计实穿冬衣干劈柴/废楼/礁石粗活次数（严格校验 outfit 穿着冬衣，支持按角色独立锚点与 before_dt 截断）。"""
    from .world import is_event as _is_event, parse_time as _parse_time, real_stop as _real_stop

    counts: dict[str, int] = collections.Counter()
    seen_trip: dict[str, datetime.datetime] = {}
    ordered = sorted(entries, key=lambda x: str(x.get("start") or ""))
    has_per_bot = isinstance(after_by_bot, dict) and bool(after_by_bot)
    for e in ordered:
        who = str(e.get("who") or "")
        if who == "master" or _is_event(e) or _real_stop(e):
            continue
        st = _parse_time(e.get("start"))
        en = _parse_time(e.get("end")) or st
        if st is None:
            continue
        if before_dt is not None and en is not None and en > before_dt:
            continue
        # 只要已有按角色独立锚点，未命中角色的锚点为 None，绝不回退到另一人的全局补衣时间
        bot_anchor = after_by_bot.get(who) if has_per_bot else after_dt
        if bot_anchor is not None and en is not None and en <= bot_anchor:
            continue
        outfit = str(e.get("outfit") or "")
        if not any(w in outfit for w in _WINTER_COAT_WORDS):
            continue
        _fid, iid = _resolve_entry_frame_item(e, t2i)
        is_rough = False
        if iid and iid in i_map and "rough_outing" in (i_map[iid].get("tags") or ()):
            is_rough = True
        else:
            plc = str(e.get("place") or "")
            doing = str(e.get("doing") or "")
            if any(k in plc or k in doing for k in _ROUGH_OUTING_KEYWORDS):
                is_rough = True
        if not is_rough:
            continue
        prev_t = seen_trip.get(who)
        if prev_t is None or (st - prev_t).total_seconds() > 3 * 3600:
            counts[who] += 1
        seen_trip[who] = max(en or st, prev_t or st)
    return dict(counts)


def _day_had_bad_weather(date_text: str, weather_of, home: str) -> bool:
    """判断单日是否存在 7 级以上大风或中大雨/暴雪。"""
    try:
        from . import weather as weather_mod
        day = datetime.date.fromisoformat(date_text)
        wtxt = weather_of(day) if callable(weather_of) else str(weather_of or "")
        hours = weather_mod.day_hours(date_text, wtxt, home)
        for h in hours:
            wind = int(h.get("wind") or 0)
            rain = float(h.get("rain") or 0.0)
            snow = bool(h.get("snow"))
            if wind >= 7 or (not snow and rain >= 2.5) or (snow and rain >= 2.0):
                return True
    except Exception:
        pass
    return False


def _count_bad_weather_storms(
    flat_now: datetime.datetime,
    after_dt: datetime.datetime | None,
    weather_of,
    home: str,
    archived_storms: dict[str, int] | None = None,
) -> int:
    """按「间隔 ≥12h 无达标恶劣天气才算新一场」聚类统计大风/中大雨/暴雪场次。"""
    if weather_of is None:
        return 0
    try:
        from . import weather as weather_mod
    except Exception:
        return 0
    today = flat_now.date()
    start_day = today - datetime.timedelta(days=HISTORY_LOOKBACK_DAYS)
    if after_dt is not None:
        start_day = max(start_day, after_dt.date())
    storms = 0
    # 归档中更早（< start_day 且 > after_dt）的场次
    if archived_storms:
        after_s = after_dt.date().isoformat() if after_dt is not None else ""
        cut_s = start_day.isoformat()
        for d_s, cnt in archived_storms.items():
            if d_s < cut_s and (not after_s or d_s > after_s):
                storms += int(cnt or 0)

    bad_hours: list[datetime.datetime] = []
    cur = start_day
    while cur <= today:
        d_str = cur.isoformat()
        try:
            wtxt = weather_of(cur) if callable(weather_of) else str(weather_of or "")
            hours = weather_mod.day_hours(d_str, wtxt, home)
        except Exception:
            hours = ()
        for hr, h in enumerate(hours):
            dt = datetime.datetime(cur.year, cur.month, cur.day, hr)
            if dt > flat_now:
                break
            if after_dt is not None and dt <= after_dt:
                continue
            wind = int(h.get("wind") or 0)
            rain = float(h.get("rain") or 0.0)
            snow = bool(h.get("snow"))
            if wind >= 7 or (not snow and rain >= 2.5) or (snow and rain >= 2.0):
                bad_hours.append(dt)
        cur += datetime.timedelta(days=1)

    if bad_hours:
        storms += 1
        last_dt = bad_hours[0]
        for dt in bad_hours[1:]:
            if (dt - last_dt).total_seconds() >= 12 * 3600:
                storms += 1
            last_dt = dt
    return storms


def scan_world_history(
    world,
    frames: list[dict],
    date_text: str,
    labels: dict | None = None,
    archive: FrameArchive | None = None,
    lookback_days: int = HISTORY_LOOKBACK_DAYS,
    now_dt: datetime.datetime | None = None,
    weather_of=None,
    home: str = "",
) -> dict:
    """一次扫描近 30 天世界线，产出双层冷却、位置/手艺进度摘要、维护锚点与当日已发生记录。"""
    from .world import is_event as _is_event, parse_time as _parse_time, real_stop as _real_stop

    f_map, i_map, _ = index_frames(frames)
    t2i = text_to_item_map(frames)
    lbl = labels or {}
    arc_data = archive.load() if archive is not None else FrameArchive._blank()

    try:
        today = datetime.date.fromisoformat(str(date_text)[:10])
    except Exception:
        today = datetime.date.today()

    # 若磁盘上留有超过 lookback_days 的更早历史日文件且尚未归档，自动沉淀进 frame_archive.json，
    # 确保无论 world_keep_days 设为多少，超过 30 天的一次性剧情、手艺笔记与因果基线永不复活或失忆；
    # 若本次传入了 weather_of/home 且先前归档漏了风暴记录，也会自动补齐 bad_weather_storms
    if world is not None and archive is not None and getattr(world, "root", None) is not None:
        try:
            cut_str = (today - datetime.timedelta(days=lookback_days)).isoformat()
            w_dir = Path(world.root) / "world"
            if w_dir.exists():
                already = set(arc_data.get("archived_days") or ())
                storm_done = set(arc_data.get("archived_storm_days") or ())
                want_storm = weather_of is not None and bool(home)
                older_to_arc = [
                    p.stem for p in sorted(w_dir.glob("*.json"))
                    if len(p.stem) == 10 and p.stem < cut_str and (
                        p.stem not in already or (want_storm and p.stem not in storm_done)
                    )
                ]
                if older_to_arc:
                    archive.archive_days(world, older_to_arc, frames, labels=lbl, weather_of=weather_of, home=home)
                    arc_data = archive.load()
        except Exception:
            pass

    frame_days_all: dict[str, set[int]] = collections.defaultdict(set)
    frame_days_bot: dict[tuple[str, str], set[int]] = collections.defaultdict(set)
    item_days_all: dict[str, set[int]] = collections.defaultdict(set)
    item_days_bot: dict[tuple[str, str], set[int]] = collections.defaultdict(set)
    frame_notes: dict[str, list[dict]] = collections.defaultdict(list)
    item_notes: dict[str, list[dict]] = collections.defaultdict(list)
    maint_last_at: dict[str, datetime.datetime] = {}
    today_used: dict[str, list[dict]] = collections.defaultdict(list)
    seen_today_key: set[tuple[str, str, str]] = set()
    done_items: set[str] = set(arc_data.get("done_items", {}).keys())

    # 预填 archive 里的维护锚点与历史归档笔记
    for mid, at_s in (arc_data.get("last_maint_at") or {}).items():
        dt = _parse_time(at_s)
        if dt is not None:
            maint_last_at[mid] = dt
    for fid, nlist in (arc_data.get("archived_notes") or {}).items():
        for one in nlist:
            if isinstance(one, dict) and one.get("text"):
                frame_notes[fid].append(dict(one))
                if one.get("item_id"):
                    item_notes[str(one["item_id"])].append(dict(one))
    for iid_arc, nlist in (arc_data.get("archived_item_notes") or {}).items():
        for one in nlist:
            if isinstance(one, dict) and one.get("text"):
                item_notes[iid_arc].append(dict(one))

    now_flat = now_dt.replace(tzinfo=None) if now_dt is not None else None
    sleep_fallback_hour = 5

    def _day_morning_sleep_starts(day_entries: list[dict]) -> tuple[dict[str, datetime.datetime], datetime.datetime | None]:
        """提取该自然日凌晨/早间（00:00–09:00 开始、时长 >=2h）各角色大睡入睡时刻及全屋最早入睡时刻。"""
        by_who: dict[str, datetime.datetime] = {}
        earliest_all: datetime.datetime | None = None
        for row in day_entries:
            w = str(row.get("who") or "")
            if w == "master" or _is_event(row) or _real_stop(row):
                continue
            if not (row.get("sleep") or str(row.get("state") or "") == "睡觉"):
                continue
            s_t = _parse_time(row.get("start"))
            e_t = _parse_time(row.get("end"))
            if s_t is None or s_t.hour >= 9:
                continue
            if e_t is not None and (e_t - s_t).total_seconds() < 2 * 3600:
                continue
            if w and (w not in by_who or s_t < by_who[w]):
                by_who[w] = s_t
            if earliest_all is None or s_t < earliest_all:
                earliest_all = s_t
        return by_who, earliest_all

    def _entry_wake_shift(st_t: datetime.datetime | None, who: str, by_who: dict, earliest_all: datetime.datetime | None) -> int:
        """凌晨入睡前的活动归回上一个清醒日（shift=1）；整晚无睡段则兜底按 05:00 切日。"""
        if st_t is None or st_t.hour >= 9:
            return 0
        s_start = by_who.get(who) or earliest_all
        if s_start is not None:
            return 1 if st_t < s_start else 0
        return 1 if st_t.hour < sleep_fallback_hour else 0

    now_shift = 0
    if world is not None and now_flat is not None and now_flat.hour < 9:
        today_entries_for_now = [e for e in (world.entries(today.isoformat()) or []) if isinstance(e, dict)]
        now_by_who, now_earliest = _day_morning_sleep_starts(today_entries_for_now)
        if now_earliest is not None:
            now_shift = 1 if now_flat < now_earliest else 0
        elif now_flat.hour < sleep_fallback_hour:
            now_shift = 1

    if world is not None:
        for back in range(lookback_days, -1, -1):
            d_str = (today - datetime.timedelta(days=back)).isoformat()
            entries = [e for e in (world.entries(d_str) or []) if isinstance(e, dict)]
            if not entries:
                continue
            sleep_by_who, sleep_earliest = _day_morning_sleep_starts(entries)
            # 1) 进度摘要（按天提取合并双人与串接 continue；当天严格过滤未结束的未来预排段，杜绝聊天剧透）
            d_notes = _extract_day_notes(entries, d_str, frames, f_map, i_map, t2i, lbl, now_dt=now_flat if back == 0 else None)
            for fid, rows in d_notes.items():
                for r in rows:
                    frame_notes[fid].append(r)
                    if r.get("item_id"):
                        item_notes[r["item_id"]].append(r)

            # 2) 冷却天数（按睡觉切清醒日）、一次性项、维护锚点、今日已发生
            for e in entries:
                who = str(e.get("who") or "")
                if who == "master" or _is_event(e) or _real_stop(e):
                    continue
                st_t = _parse_time(e.get("start"))
                en_t = _parse_time(e.get("end")) or st_t
                if now_flat is not None and back == 0:
                    if st_t is not None and st_t > now_flat:
                        continue
                e_shift = _entry_wake_shift(st_t, who, sleep_by_who, sleep_earliest)
                eff_back = max(0, (back + e_shift) - now_shift)
                is_finished = (back > 0) or (now_flat is None) or (en_t is None) or (en_t <= now_flat)
                orig = e.get("origin") if isinstance(e.get("origin"), dict) else {}
                okind = str(orig.get("kind") or "")
                fid, iid = _resolve_entry_frame_item(e, t2i)

                # self / intent / continue：只看 place 字段匹配地点框架，绝不扫 doing，排除 routine
                if not fid and okind not in ("routine", "sleep") and not e.get("sleep") and not e.get("idle"):
                    fid = _match_place_frame(e.get("place"), frames)

                if fid:
                    frame_days_all[fid].add(eff_back)
                    frame_days_bot[(who, fid)].add(eff_back)
                    for peer in (e.get("with") or ()):
                        if peer and peer != "master":
                            frame_days_bot[(str(peer), fid)].add(eff_back)

                if iid:
                    item_days_all[iid].add(eff_back)
                    item_days_bot[(who, iid)].add(eff_back)
                    for peer in (e.get("with") or ()):
                        if peer and peer != "master":
                            item_days_bot[(str(peer), iid)].add(eff_back)
                    it_meta = i_map.get(iid)
                    if it_meta and is_finished:
                        if it_meta.get("once"):
                            done_items.add(iid)
                        if it_meta.get("causal"):
                            if en_t is not None and (iid not in maint_last_at or en_t > maint_last_at[iid]):
                                maint_last_at[iid] = en_t
                            # 兼容按角色独立维护锚点（如补冬衣按角色各计各的）
                            if en_t is not None and who:
                                who_key = f"{iid}::{who}"
                                if who_key not in maint_last_at or en_t > maint_last_at[who_key]:
                                    maint_last_at[who_key] = en_t

                if eff_back == 0 and (fid or iid) and okind in DRAWN_ORIGIN_KINDS:
                    tk = (who, fid, iid or str(orig.get("text") or ""))
                    if tk not in seen_today_key:
                        seen_today_key.add(tk)
                        fr_obj = f_map.get(fid) or {}
                        it_obj = i_map.get(iid) or {}
                        is_night_seg = bool(st_t is not None and (st_t.hour >= 18 or st_t.hour < sleep_fallback_hour))
                        today_used[who].append({
                            "frame_id": fid,
                            "frame_name": fr_obj.get("name") or fid,
                            "item_id": iid,
                            "text": it_obj.get("text") or str(orig.get("text") or ""),
                            "kind": okind,
                            "night": is_night_seg,
                        })

    # 裁剪每个框架/子项笔记保留最新去重 6 条
    def _dedup_notes(rows: list[dict], limit: int = 6) -> list[dict]:
        seen: set[tuple[str, str]] = set()
        out_r = []
        for r in sorted(rows, key=lambda x: str(x.get("date") or "")):
            k = (str(r.get("date") or ""), str(r.get("text") or ""))
            if k not in seen:
                seen.add(k)
                out_r.append(r)
        return out_r[-limit:]

    return {
        "frame_days_all": frame_days_all,
        "frame_days_bot": frame_days_bot,
        "item_days_all": item_days_all,
        "item_days_bot": item_days_bot,
        "frame_notes": {k: _dedup_notes(v) for k, v in frame_notes.items()},
        "item_notes": {k: _dedup_notes(v) for k, v in item_notes.items()},
        "maint_last_at": maint_last_at,
        "done_items": done_items,
        "today_used": dict(today_used),
        "archive_data": arc_data,
    }


_CHAT_PROG_CACHE: collections.OrderedDict = collections.OrderedDict()
_CHAT_PROG_LOCK = threading.Lock()


def chat_progress_summary(
    world,
    frames: list[dict],
    date_text: str,
    labels: dict | None = None,
    archive: FrameArchive | None = None,
    max_lines: int = 10,
    now_dt: datetime.datetime | None = None,
) -> str:
    """给聊天 view.py 慢变块常驻注入的精简进度摘要（地点与手艺均衡配额，附线程安全缓存避免每轮重扫 31 天）。"""
    world_rev = world.revision() if (world is not None and hasattr(world, "revision")) else 0
    arc_ver = 0
    if archive is not None and getattr(archive, "path", None) is not None:
        try:
            arc_ver = archive.path.stat().st_mtime_ns if archive.path.exists() else 0
        except Exception:
            arc_ver = 0
    # 只要世界线版本、今日已结束段边界与框架追踪配置不变，进度摘要完全一致
    now_flat = now_dt.replace(tzinfo=None) if now_dt is not None else None
    today_done_cnt = 0
    if world is not None and now_flat is not None:
        from .world import parse_time as _parse_time
        for _e in (world.entries(str(date_text)[:10]) or ()):
            if not isinstance(_e, dict):
                continue
            _en = _parse_time(_e.get("end")) or _parse_time(_e.get("start"))
            if _en is not None and _en <= now_flat:
                today_done_cnt += 1
    frames_sig = tuple(
        (
            str(fr.get("id") or ""),
            str(fr.get("name") or ""),
            str(fr.get("category") or ""),
            bool(fr.get("track_progress")),
            tuple(
                str(it.get("id") or "")
                for it in (fr.get("items") or ())
                if isinstance(it, dict) and "track_skill" in (it.get("tags") or ())
            ),
        )
        for fr in (frames or ())
        if isinstance(fr, dict)
    )
    cache_key = (id(world), world_rev, arc_ver, str(date_text)[:10], today_done_cnt, int(max_lines), frames_sig)
    if world is not None:
        with _CHAT_PROG_LOCK:
            if cache_key in _CHAT_PROG_CACHE:
                _CHAT_PROG_CACHE.move_to_end(cache_key)
                return _CHAT_PROG_CACHE[cache_key]

    hist = scan_world_history(world, frames, date_text, labels=labels, archive=archive, now_dt=now_dt)
    f_notes = hist["frame_notes"]
    i_notes = hist["item_notes"]

    place_rows: list[tuple[str, str]] = []
    skill_by_frame: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for fr in frames or ():
        if not fr.get("track_progress"):
            continue
        fid = fr["id"]
        if fr.get("category") == "place":
            rows = f_notes.get(fid) or []
            if rows:
                last = rows[-1]
                dt_full = str(last.get("date") or "")
                d_s = dt_full[5:]
                txt = str(last.get("text") or "")[:44]
                place_rows.append((dt_full, f"- {fr['name']}：{d_s} {last.get('who') or ''}，{txt}"))
        else:
            for it in fr.get("items") or ():
                if "track_skill" not in (it.get("tags") or ()):
                    continue
                rows = i_notes.get(it["id"]) or []
                if rows:
                    last = rows[-1]
                    dt_full = str(last.get("date") or "")
                    d_s = dt_full[5:]
                    txt = str(last.get("text") or "")[:44]
                    skill_by_frame[fid].append((dt_full, f"- {fr['name']}：{d_s} {last.get('who') or ''}，{txt}"))

    place_rows.sort(key=lambda x: x[0], reverse=True)
    # 手艺/互教类按框架轮转（最新优先），确保 cabin_craft（绳结/方言）与 teach_each_other 均有露面名额，绝不饿死
    for lst in skill_by_frame.values():
        lst.sort(key=lambda x: x[0], reverse=True)
    skill_rows: list[tuple[str, str]] = []
    ordered_sfids = sorted(skill_by_frame.keys(), key=lambda k: skill_by_frame[k][0][0], reverse=True)
    idx_map = {k: 0 for k in ordered_sfids}
    while ordered_sfids:
        progressed = False
        for sfid in list(ordered_sfids):
            pos = idx_map[sfid]
            if pos < len(skill_by_frame[sfid]):
                skill_rows.append(skill_by_frame[sfid][pos])
                idx_map[sfid] = pos + 1
                progressed = True
        if not progressed:
            break

    # 均衡配额：默认 10 行中给手艺保底最多 4 行、地点最多 6 行，任一侧不足时由另一侧补齐
    skill_quota = min(len(skill_rows), max(1, max_lines * 4 // 10))
    place_quota = min(len(place_rows), max_lines - skill_quota)
    if place_quota + skill_quota < max_lines:
        rem = max_lines - (place_quota + skill_quota)
        if len(skill_rows) > skill_quota:
            add_s = min(rem, len(skill_rows) - skill_quota)
            skill_quota += add_s
            rem -= add_s
        if rem > 0 and len(place_rows) > place_quota:
            place_quota += min(rem, len(place_rows) - place_quota)

    lines = [row for _, row in place_rows[:place_quota]] + [row for _, row in skill_rows[:skill_quota]]
    result = (
        "【各地点与手艺近况】（去过的地方与学过的手艺最新进展，主人问起可直接对上号）\n" + "\n".join(lines[:max_lines])
        if lines else ""
    )
    if world is not None:
        with _CHAT_PROG_LOCK:
            _CHAT_PROG_CACHE[cache_key] = result
            while len(_CHAT_PROG_CACHE) > 24:
                _CHAT_PROG_CACHE.popitem(last=False)
    return result


# ---------------------------------------------------------------- 气象、库存与因果实时上下文

def _hours_with_dt(start: datetime.datetime, end: datetime.datetime, weather_of, home: str) -> list[tuple[datetime.datetime, dict]]:
    from . import weather as weather_mod

    flat_a = start.replace(tzinfo=None)
    flat_b = max(end.replace(tzinfo=None), flat_a + datetime.timedelta(hours=1))
    cur = flat_a.replace(minute=0, second=0, microsecond=0)
    out: list[tuple[datetime.datetime, dict]] = []
    cache: dict[str, tuple] = {}
    while cur < flat_b or not out:
        day_str = cur.date().isoformat()
        if day_str not in cache:
            wtxt = weather_of(cur.date()) if callable(weather_of) else str(weather_of or "多云")
            cache[day_str] = weather_mod.day_hours(day_str, wtxt, home)
        out.append((cur, cache[day_str][cur.hour]))
        cur += datetime.timedelta(hours=1)
    return out


def build_live_context(
    *,
    start: datetime.datetime,
    end: datetime.datetime | None = None,
    home: str = "",
    weather_of=None,
    tone: str = "",
    world=None,
    store=None,
    shelf=None,
    money=None,
    companion=None,
    labels: dict | None = None,
    frames: list[dict] | None = None,
    archive: FrameArchive | None = None,
) -> dict:
    """采集当下补写窗口 [start, end] 的真实天气、海水温度、库存、钱匣、情绪与按件确定性因果累计。"""
    flat_start = start.replace(tzinfo=None)
    flat_end = (end.replace(tzinfo=None) if end is not None else flat_start + datetime.timedelta(hours=3))
    if flat_end <= flat_start:
        flat_end = flat_start + datetime.timedelta(hours=2)

    sea_t = None
    try:
        from . import weather as weather_mod
        sea_t = weather_mod.sea_temp(flat_start, str(home or "").strip())
    except Exception:
        sea_t = None

    has_tide = False
    has_low_tide = False
    is_spring_tide = False
    try:
        from . import tide as tide_mod
        t_info = tide_mod.tide_info(flat_start, str(home or "").strip())
        if t_info is not None:
            has_tide = True
            has_low_tide = tide_mod.has_low_tide_in_window(flat_start, flat_end, str(home or "").strip())
            is_spring_tide = bool(t_info.get("is_spring"))
    except Exception:
        pass

    ctx: dict = {
        "start": flat_start,
        "end": flat_end,
        "home": str(home or "").strip(),
        "tone": str(tone or "").strip(),
        "is_daytime": 6 <= flat_start.hour < 18,
        "sea_temp": sea_t,
        "has_tide": has_tide,
        "has_low_tide": has_low_tide,
        "is_spring_tide": is_spring_tide,
        "has_weather": False,
        "has_inventory": False,
        "has_supply": False,
    }

    if weather_of is not None:
        try:
            full_start = flat_start - datetime.timedelta(hours=24)
            full_end = flat_end + datetime.timedelta(hours=2)
            all_pairs = _hours_with_dt(full_start, full_end, weather_of, ctx["home"])
            win_pairs = [(dt, h) for dt, h in all_pairs if dt + datetime.timedelta(hours=1) > flat_start and dt < flat_end]
            if not win_pairs:
                win_pairs = _hours_with_dt(flat_start, flat_end, weather_of, ctx["home"])
            win_hours = [h for _dt, h in win_pairs]
            ahead_hours = [h for dt, h in all_pairs if dt + datetime.timedelta(hours=1) > flat_start and dt < full_end] or win_hours
            past_hours = [h for dt, h in all_pairs if dt >= full_start and dt < flat_start.replace(minute=0, second=0, microsecond=0)]
            recent_4h_cut = flat_start - datetime.timedelta(hours=4)
            recent_4h = [h for dt, h in all_pairs if dt >= recent_4h_cut.replace(minute=0, second=0, microsecond=0) and dt < flat_start.replace(minute=0, second=0, microsecond=0)]

            win_hour_ctxs: list[dict] = []
            for h_dt, h in win_pairs:
                span_a = max(flat_start, h_dt)
                span_b = min(flat_end, h_dt + datetime.timedelta(hours=1))
                if span_b <= span_a:
                    continue
                h_past_24 = [ph for pdt, ph in all_pairs if h_dt - datetime.timedelta(hours=24) <= pdt < h_dt]
                h_recent_4 = [ph for pdt, ph in all_pairs if h_dt - datetime.timedelta(hours=4) <= pdt < h_dt]
                h_ahead_2 = [ph for pdt, ph in all_pairs if h_dt <= pdt < h_dt + datetime.timedelta(hours=3)] or [h]
                h_rain = float(h.get("rain") or 0.0)
                h_snow = bool(h.get("snow"))
                h_snow_mm = h_rain if h_snow else 0.0
                h_snow_acc = sum(float(ph.get("rain") or 0.0) for ph in h_past_24 if ph.get("snow")) + h_snow_mm
                h_mid_rain_cnt = sum(1 for ph in h_past_24 if float(ph.get("rain") or 0.0) >= 2.5 and not ph.get("snow"))
                h_temp = float(h["temp"]) if h.get("temp") is not None else 18.0
                h_low_tide = False
                if has_tide:
                    try:
                        from . import tide as _tide_mod
                        h_low_tide = _tide_mod.has_low_tide_in_window(span_a, span_b, str(home or "").strip())
                    except Exception:
                        h_low_tide = False
                win_hour_ctxs.append({
                    "dt": span_a,
                    "end_dt": span_b,
                    "hour": h_dt.hour,
                    "has_weather": True,
                    "has_tide": has_tide,
                    "has_low_tide": h_low_tide,
                    "max_rain": h_rain,
                    "soon_rain": max(float(ph.get("rain") or 0.0) for ph in h_ahead_2),
                    "max_liquid_rain": 0.0 if h_snow else h_rain,
                    "soon_liquid_rain": max((float(ph.get("rain") or 0.0) for ph in h_ahead_2 if not ph.get("snow")), default=0.0),
                    "has_snow": h_snow,
                    "max_snow_mm": h_snow_mm,
                    "snow_accum": round(h_snow_acc, 2),
                    "max_wind": int(h.get("wind") or 0),
                    "max_fog": int(h.get("fog") or 0),
                    "recent_fog": max((int(ph.get("fog") or 0) for ph in h_recent_4), default=0),
                    "avg_cloud": float(h.get("cloud") or 0.0),
                    "min_temp": h_temp,
                    "max_temp": h_temp,
                    "is_morning": 5 <= h_dt.hour <= 10,
                    "is_daytime": 6 <= h_dt.hour <= 17,
                    "rained_recently": any(float(ph.get("rain") or 0.0) >= 0.5 for ph in h_past_24),
                    "storm_passed": (
                        any((float(ph.get("rain") or 0.0) >= 8.0 and not ph.get("snow")) or int(ph.get("wind") or 0) >= 7 for ph in h_past_24)
                        or h_mid_rain_cnt >= 3
                    ),
                })

            win_snow_mm = [float(h.get("rain") or 0.0) for h in win_hours if h.get("snow")]
            past_snow_mm = sum(float(h.get("rain") or 0.0) for h in past_hours if h.get("snow")) + sum(win_snow_mm)
            mid_rain_hours = sum(1 for h in past_hours if float(h.get("rain") or 0.0) >= 2.5 and not h.get("snow"))
            ctx.update({
                "has_weather": True,
                "win_hour_ctxs": win_hour_ctxs,
                "max_rain": max(float(h.get("rain") or 0.0) for h in win_hours),
                "soon_rain": max(float(h.get("rain") or 0.0) for h in ahead_hours),
                "max_liquid_rain": max((float(h.get("rain") or 0.0) for h in win_hours if not h.get("snow")), default=0.0),
                "soon_liquid_rain": max((float(h.get("rain") or 0.0) for h in ahead_hours if not h.get("snow")), default=0.0),
                "has_snow": any(bool(h.get("snow")) for h in win_hours),
                "max_snow_mm": max(win_snow_mm, default=0.0),
                "snow_accum": round(past_snow_mm, 2),
                "max_wind": max(int(h.get("wind") or 0) for h in win_hours),
                "max_fog": max(int(h.get("fog") or 0) for h in win_hours),
                "recent_fog": max((int(h.get("fog") or 0) for h in recent_4h), default=0),
                "avg_cloud": sum(float(h.get("cloud") or 0.0) for h in win_hours) / max(1, len(win_hours)),
                "min_temp": min(float(h["temp"]) if h.get("temp") is not None else 18.0 for h in win_hours),
                "max_temp": max(float(h["temp"]) if h.get("temp") is not None else 18.0 for h in win_hours),
                "is_morning": 5 <= flat_start.hour <= 10,
                "is_daytime": 6 <= flat_start.hour <= 17,
                "rained_recently": any(float(h.get("rain") or 0.0) >= 0.5 for h in past_hours),
                "storm_passed": (
                    any((float(h.get("rain") or 0.0) >= 8.0 and not h.get("snow")) or int(h.get("wind") or 0) >= 7 for h in past_hours)
                    or mid_rain_hours >= 3
                ),
            })
        except Exception:
            pass

    if ctx["home"] == "海边小镇" and weather_of is not None:
        try:
            from . import supply as supply_mod
            st = supply_mod.state(flat_start, weather_of, ctx["home"])
            picked = supply_mod.picked_up(flat_start, world, weather_of, ctx["home"]) if world is not None else None
            lamp_h = supply_mod.lamp_left(flat_start, world, weather_of, ctx["home"]) if world is not None else None
            ctx.update({
                "has_supply": True,
                "ship_recent": int(st.get("since", 99)) <= 1,
                "ship_unpicked": picked is False,
                "lamp_hours": lamp_h,
                "town_power": bool(st.get("power")),
                "power_hours": tuple(getattr(supply_mod, "POWER_HOURS", (18, 21))),
            })
        except Exception:
            pass

    if world is not None:
        try:
            banished_names: set[str] = set()
            lbl_map = labels if isinstance(labels, dict) else {}
            for c in (world.constraints(active_only=True, scene=ctx["home"]) or []):
                ct = str(c.get("text") or "")
                m = _BANISH_POOL_RE.search(ct)
                if not m:
                    continue
                prefix = ct[max(0, m.start() - 6):m.start()]
                if any(cond in prefix for cond in ("否则", "不然", "要不然", "否则就")):
                    continue
                c_who = str(c.get("who") or "").strip()
                if not c_who:
                    banished_names.update(str(v) for v in lbl_map.values() if v)
                else:
                    banished_names.add(c_who)
                    if lbl_map.get(c_who):
                        banished_names.add(str(lbl_map[c_who]))
            if banished_names:
                ctx["banished_bots"] = banished_names
        except Exception:
            pass

    # 存货检查（含存活渔网/柴炉/冬衣动态特征定位，绝不写死 pXXX 编号）
    has_own_net = False
    has_wood_stove_item = False
    has_winter_coat_by_person: dict[str, bool] = {}
    outdoor_metal_rusted = False

    if store is not None:
        try:
            from . import things as things_mod
            from . import weathering

            if shelf is None:
                shelf = store.here(store.view(flat_start), flat_start)
            local_vals = store._local_items(shelf.values(), flat_start)
            charcoal_g = wood_kg = hardwood_kg = kindling_kg = 0.0
            has_unsplit_wood = False
            oil_ml = salt_g = sugar_g = vinegar_ml = soy_ml = 0.0
            has_egg_or_root = has_wet_laundry = has_winter_coat = has_thick_quilt = False
            scrap_stock = sealed_loot_count = spoiled_food_count = cabin_item_count = 0
            day_text_fn = weather_of if weather_of is not None else (lambda _d: "多云")
            home_at_fn = world.home_at if world is not None else (lambda _m: ctx["home"])
            fire_lit_fn = store._fire_lit_fn(flat_start) if hasattr(store, "_fire_lit_fn") else None

            for item in local_vals:
                if things_mod.is_ended(item) is not None:
                    continue
                nm = str(item.get("name") or "")
                kd = str(item.get("kind") or "")
                if things_mod.cat_of(item) == things_mod.CAT_ITEM:
                    if "渔网" in nm or "网兜" in nm:
                        has_own_net = True
                    if "柴炉" in nm:
                        has_wood_stove_item = True
                    if things_mod.is_sealed(item):
                        sealed_loot_count += 1
                    if things_mod.is_scrap(item):
                        sc_info = things_mod.stock(item)
                        if sc_info is None or float(sc_info.get("left") or 0.0) > 0:
                            scrap_stock += 1
                    if not things_mod.is_charcoal(item) and not weathering.fuel_item(item):
                        _plc_now = str(((item.get("stages") or [{}])[-1]).get("place") or "")
                        if "身上" not in _plc_now:
                            cabin_item_count += 1
                    # 检查 weathering 现算的露天金属起锈（仅看非废铁的现役工具/打捞具）
                    if any(w in nm for w in ("打捞", "滑轮", "撬棍", "工具", "铁钩")) and not things_mod.is_scrap(item):
                        w_txt = str(item.get("_weather") or "")
                        if "锈" in w_txt:
                            outdoor_metal_rusted = True
                if things_mod.is_charcoal(item):
                    info = things_mod.measure(item)
                    charcoal_g += float((info or {}).get("left") or 0.0)
                    continue
                if weathering.usable_stove_wood(item, flat_start, day_text_fn, home_at_fn, fire_lit_fn=fire_lit_fn):
                    st_info = things_mod.stock(item)
                    qty = float(st_info.get("left") or 0.0) if st_info is not None else 8.0
                    wood_kg += qty
                    if weathering.is_charcoal_wood(item, flat_start):
                        hardwood_kg += qty
                    else:
                        kindling_kg += qty
                    continue
                if things_mod.cat_of(item) == things_mod.CAT_ITEM and (
                    weathering.fuel_item(item) or kd in ("燃柴", "薪柴", "漂流木料")
                ):
                    if weathering.wood_fuel_meta(item, flat_start).get("tier") == "unsplit_log":
                        has_unsplit_wood = True
                if things_mod.cat_of(item) == things_mod.CAT_FOOD:
                    try:
                        if store.profile(item, flat_start, shelf)["fresh"]["level"] == "坏了":
                            spoiled_food_count += 1
                    except Exception:
                        pass
                    info = things_mod.measure(item)
                    left_val = float((info or {}).get("left") or 0.0)
                    if store._is_edible_oil(item):
                        oil_ml += left_val
                    elif store._is_salt_staple(item):
                        salt_g += left_val
                    elif store._is_sugar_staple(item):
                        sugar_g += left_val
                    elif store._is_vinegar_staple(item):
                        vinegar_ml += left_val
                    elif store._is_soy_staple(item):
                        soy_ml += left_val
                    if kd == "禽蛋类" or any(w in nm for w in ("鸡蛋", "鸭蛋", "姜", "生姜", "番薯", "地瓜", "萝卜")):
                        has_egg_or_root = True
                else:
                    if kd in _WINTER_COAT_WORDS or any(w in nm for w in _WINTER_COAT_WORDS):
                        id_to_name = {"napcat": "丛雨", "napcat2": "亚托莉"}
                        if isinstance(labels, dict):
                            for _bk, _bn in labels.items():
                                if _bk and _bn:
                                    id_to_name[str(_bk)] = str(_bn)
                        raw_own = str(store.owner_of(item) if hasattr(store, "owner_of") else (item.get("owner") or "")).strip()
                        own_name = id_to_name.get(raw_own, raw_own)
                        # 明确归属主人的冬衣不计入角色自有冬衣
                        if own_name not in ("master", "主人"):
                            has_winter_coat = True
                            if own_name in TWIST_PEOPLE:
                                has_winter_coat_by_person[own_name] = True
                            elif own_name in ("", "共用"):
                                matched_any = False
                                for pname in TWIST_PEOPLE:
                                    if pname in nm:
                                        has_winter_coat_by_person[pname] = True
                                        matched_any = True
                                if not matched_any:
                                    for pname in TWIST_PEOPLE:
                                        has_winter_coat_by_person[pname] = True
                            else:
                                for pname in TWIST_PEOPLE:
                                    if pname in nm:
                                        has_winter_coat_by_person[pname] = True
                    if kd in ("棉被", "厚被") or any(w in nm for w in ("棉被", "厚被", "厚棉被")):
                        has_thick_quilt = True
                    last_st = (item.get("stages") or [{}])[-1]
                    st_txt = str(last_st.get("state") or "") + str(item.get("_weather") or "")
                    if ("衣" in nm or "衣" in kd) and any(w in st_txt for w in ("湿", "潮", "晾", "未干")):
                        has_wet_laundry = True

            has_water_room = True
            if hasattr(store, "water_summary"):
                wsum_v = store.water_summary(shelf, flat_start)
                if wsum_v.get("vessels"):
                    has_water_room = float(wsum_v.get("has_room_l") or 0.0) >= 5.0
            ctx.update({
                "has_inventory": True,
                "charcoal_g": charcoal_g,
                "wood_kg": round(wood_kg, 2),
                "hardwood_kg": round(hardwood_kg, 2),
                "kindling_kg": round(kindling_kg, 2),
                "has_unsplit_wood": has_unsplit_wood,
                "oil_ml": oil_ml,
                "salt_g": salt_g,
                "sugar_g": sugar_g,
                "vinegar_ml": vinegar_ml,
                "soy_ml": soy_ml,
                "low_oil": oil_ml <= 40.0,
                "low_salt": salt_g <= 30.0,
                "low_vinegar": vinegar_ml <= 50.0,
                "has_egg_or_root": has_egg_or_root,
                "has_wet_laundry": has_wet_laundry,
                "has_winter_coat": has_winter_coat,
                "has_thick_quilt": has_thick_quilt,
                "has_winter_gear": has_winter_coat and has_thick_quilt,
                "scrap_stock": scrap_stock,
                "sealed_loot_count": sealed_loot_count,
                "spoiled_food_count": spoiled_food_count,
                "cabin_item_count": cabin_item_count,
                "has_own_net": has_own_net,
                "has_wood_stove_item": has_wood_stove_item,
                "has_winter_coat_by_person": has_winter_coat_by_person,
                "outdoor_metal_rusted": outdoor_metal_rusted,
                "has_water_room": has_water_room,
            })
        except Exception:
            pass

    # 主人清醒状态 & 船长出海深潜打算
    master_sleeping = False
    has_captain_intent = False
    if world is not None:
        try:
            from .world import is_sleep as _is_sleep
            m_cur = world.current("master", flat_start)
            if m_cur is not None and _is_sleep(m_cur):
                master_sleeping = True
        except Exception:
            pass
    if companion is not None:
        try:
            if companion.safe("resting", flat_start, default=False):
                master_sleeping = True
        except Exception:
            pass
    if world is not None and companion is not None:
        try:
            active_ids = {str(p.get("id") or "") for p in (world.intentions() or []) if p.get("id")}
            for dec in (companion._data().get("decisions") or []):
                if (
                    dec.get("status") == "resolved"
                    and dec.get("topic") in ("salvage_order", "dive_outing")
                    and dec.get("intent")
                    and str(dec["intent"]) in active_ids
                ):
                    has_captain_intent = True
                    break
        except Exception:
            pass
    ctx["master_awake"] = not master_sleeping
    ctx["has_captain_intent"] = has_captain_intent

    # 钱匣余额
    if money is None and world is not None and getattr(world, "root", None) is not None:
        try:
            money_path = Path(world.root) / "money.json"
            if money_path.exists():
                from .money import MoneyBook
                money = MoneyBook(money_path)
        except Exception:
            money = None
    if money is not None:
        try:
            snap = money.snapshot(flat_start, world)
            tin_acc = (snap.get("accounts") or {}).get("tin_box") or {}
            if tin_acc.get("balance") is not None:
                ctx["tin_box_yuan"] = float(tin_acc["balance"])
        except Exception:
            pass

    # 确定性因果累计与距上次真实打捞天数（严格排除 sell 卖废铜）
    f_list = frames if frames is not None else default_frames()
    _, i_map, _ = index_frames(f_list)
    t2i = text_to_item_map(f_list)
    hist = scan_world_history(
        world, f_list, flat_start.date().isoformat(),
        labels=labels, archive=archive, now_dt=flat_start,
        weather_of=weather_of, home=ctx["home"],
    )
    maint_at = hist["maint_last_at"]
    arc_causal = hist["archive_data"].get("archived_causal") or {}

    net_anchor = maint_at.get("maint_mend_own_net")
    gear_anchor = maint_at.get("maint_salvage_gear")
    cabin_anchor = maint_at.get("maint_tarpaulin_seams")
    stove_anchor = maint_at.get("maint_chimney_ash")
    coat_anchor_global = maint_at.get("maint_mend_coat")
    coat_anchor_by_bot: dict[str, datetime.datetime | None] = {}
    for _mk, _mv in maint_at.items():
        if _mk.startswith("maint_mend_coat::"):
            coat_anchor_by_bot[_mk.split("::", 1)[1]] = _mv

    net_trips = 0
    gear_trips = 0
    stove_hours = 0.0
    rough_by_bot: dict[str, int] = collections.Counter()
    latest_salvage_date: datetime.date | None = None

    today_d = flat_start.date()
    scanned_disk_days: set[str] = set()

    if world is not None:
        for back in range(HISTORY_LOOKBACK_DAYS, -1, -1):
            d_obj = today_d - datetime.timedelta(days=back)
            d_str = d_obj.isoformat()
            entries = [e for e in (world.entries(d_str) or []) if isinstance(e, dict)]
            if not entries:
                continue
            scanned_disk_days.add(d_str)
            day_before = flat_start if back == 0 else None
            net_trips += _day_sea_trips(entries, i_map, t2i, after_dt=net_anchor, before_dt=day_before)
            gear_trips += _day_sea_trips(entries, i_map, t2i, after_dt=gear_anchor, before_dt=day_before)
            if _day_sea_trips(entries, i_map, t2i, after_dt=None, before_dt=day_before) > 0:
                latest_salvage_date = d_obj
            stove_hours += _day_stove_union_hours(entries, d_str, after_dt=stove_anchor, before_dt=day_before)
            r_map = _day_rough_outings(
                entries, i_map, t2i, after_dt=coat_anchor_global, after_by_bot=coat_anchor_by_bot, before_dt=day_before
            )
            for b_id, c_val in r_map.items():
                rough_by_bot[b_id] += c_val

    # 补加已删盘归档的因果累计（凡不在本次磁盘扫描集内的归档日一律补入，避免 world_keep_days < 30 时产生统计黑洞）
    for d_s, cnt in (arc_causal.get("sea_work_trips") or {}).items():
        if d_s in scanned_disk_days:
            continue
        if net_anchor is None or d_s > net_anchor.date().isoformat():
            net_trips += int(cnt or 0)
        if gear_anchor is None or d_s > gear_anchor.date().isoformat():
            gear_trips += int(cnt or 0)
    for d_s, hrs in (arc_causal.get("stove_hours") or {}).items():
        if d_s not in scanned_disk_days and (stove_anchor is None or d_s > stove_anchor.date().isoformat()):
            stove_hours += float(hrs or 0.0)
    for b_id, d_map in (arc_causal.get("rough_outing_by_bot") or {}).items():
        if isinstance(d_map, dict):
            b_anc = coat_anchor_by_bot.get(b_id) if coat_anchor_by_bot else coat_anchor_global
            for d_s, cnt in d_map.items():
                if d_s not in scanned_disk_days and (b_anc is None or d_s > b_anc.date().isoformat()):
                    rough_by_bot[b_id] += int(cnt or 0)
    sea_trips = max(net_trips, gear_trips)

    bad_storms = _count_bad_weather_storms(
        flat_start, cabin_anchor, weather_of, ctx["home"],
        archived_storms=arc_causal.get("bad_weather_storms"),
    )

    # 将 rough_by_bot 也按中文名索引一份，供 _eval_gates 按角色名查
    rough_by_name: dict[str, int] = collections.Counter()
    lbl_map = labels if isinstance(labels, dict) else {}
    for b_id, c_val in rough_by_bot.items():
        rough_by_name[b_id] += c_val
        if lbl_map.get(b_id):
            rough_by_name[str(lbl_map[b_id])] += c_val

    clutter_info: dict = {}
    if store is not None:
        try:
            from . import smell as smell_mod
            clutter_info = smell_mod.cabin_clutter_info(flat_start, store, shelf, str(home or ""))
        except Exception:
            clutter_info = {}
    ctx["clutter_info"] = clutter_info

    ctx["causal_counts"] = {
        "sea_work_trips": sea_trips,
        "net_work_trips": net_trips,
        "gear_work_trips": gear_trips,
        "bad_weather_storms": bad_storms,
        "stove_hours": round(stove_hours, 2),
        "rough_outing_by_name": dict(rough_by_name),
        "clutter": {
            "needs_declutter": bool(clutter_info.get("needs_declutter")),
            "overloaded": bool(clutter_info.get("overloaded")),
            "full_containers": list(clutter_info.get("full_containers") or ()),
            "loose_notes": int(clutter_info.get("loose_notes") or 0),
            "loose_drawings": int(clutter_info.get("loose_drawings") or 0),
            "surface_count": int(clutter_info.get("surface_count") or 0),
        },
    }
    if latest_salvage_date is not None:
        ctx["days_since_salvage"] = max(0, (today_d - latest_salvage_date).days)
    elif world is not None:
        ctx["days_since_salvage"] = 99
    else:
        ctx["days_since_salvage"] = None

    # 主人情绪状态视图
    mood_by_bot: dict[str, dict] = {}
    mood_views: dict[str, dict] = {}
    if companion is not None:
        try:
            bot_labels = dict(lbl_map)
            known_bots = list(bot_labels.keys())
            raw_mm = companion.safe("get_master_mood", flat_start, default=None)
            if isinstance(raw_mm, dict) and isinstance(raw_mm.get("per_bot"), dict):
                for b_id in raw_mm["per_bot"].keys():
                    bid = str(b_id or "").strip()
                    if bid and bid not in known_bots:
                        known_bots.append(bid)
            if world is not None and hasattr(world, "known_bots"):
                for b_id in (world.known_bots() or ()):
                    bid = str(b_id or "").strip()
                    if bid and bid not in known_bots:
                        known_bots.append(bid)
            label_fn = getattr(companion, "label", None)
            for bid in known_bots:
                if not bot_labels.get(bid):
                    try:
                        bot_labels[bid] = str(label_fn(bid) or "").strip() if callable(label_fn) else bid
                    except Exception:
                        bot_labels[bid] = bid
            for bid in known_bots:
                mv = companion.safe("mood_view_for", bid, flat_start, bots=known_bots, default=None)
                if not isinstance(mv, dict):
                    continue
                b_name = bot_labels.get(bid) or bid
                mood_views[bid] = mv
                mood_views[b_name] = mv
                mood_by_bot[b_name] = mv
        except Exception:
            pass
    ctx["master_mood_by_bot"] = mood_by_bot
    ctx["master_mood_views"] = mood_views
    ctx["_hist"] = hist
    return ctx


# ---------------------------------------------------------------- 气象门禁与二次复核

def _item_has_wx_constraint(item: dict) -> bool:
    if not isinstance(item, dict):
        return False
    return bool(item.get("wx") or item.get("outdoor") or item.get("min_temp") is not None or item.get("link") == "laundry")


def _eval_wx_only(item: dict, wx_ctx: dict) -> tuple[list[tuple[str, str, str]], float, list[str]]:
    wx = str(item.get("wx") or "")
    outdoor = bool(item.get("outdoor"))
    min_temp_req = item.get("min_temp")
    gates: list[tuple[str, str, str]] = []
    notes: list[str] = []
    mult = 1.0

    max_rain = float(wx_ctx.get("max_rain") or 0.0)
    soon_rain = float(wx_ctx.get("soon_rain") or 0.0)
    max_liquid_rain = float(wx_ctx["max_liquid_rain"]) if wx_ctx.get("max_liquid_rain") is not None else (0.0 if wx_ctx.get("has_snow") else max_rain)
    soon_liquid_rain = float(wx_ctx["soon_liquid_rain"]) if wx_ctx.get("soon_liquid_rain") is not None else (0.0 if wx_ctx.get("has_snow") else soon_rain)
    has_snow = bool(wx_ctx.get("has_snow"))
    max_snow_mm = float(wx_ctx.get("max_snow_mm") if wx_ctx.get("max_snow_mm") is not None else (max_rain if has_snow else 0.0))
    snow_accum = float(wx_ctx.get("snow_accum") if wx_ctx.get("snow_accum") is not None else max_snow_mm)
    max_wind = int(wx_ctx.get("max_wind") or 0)
    max_fog = int(wx_ctx.get("max_fog") or 0)
    recent_fog = int(wx_ctx.get("recent_fog") or 0)
    avg_cloud = float(wx_ctx.get("avg_cloud") or 1.0)
    min_temp = float(wx_ctx["min_temp"]) if wx_ctx.get("min_temp") is not None else 18.0
    max_temp = float(wx_ctx["max_temp"]) if wx_ctx.get("max_temp") is not None else min_temp
    is_morning = bool(wx_ctx.get("is_morning", True))
    is_daytime = bool(wx_ctx.get("is_daytime", True))

    if min_temp_req is not None and min_temp < float(min_temp_req):
        gates.append(("temp_cold", "hard", "天寒水冷不宜下水或露甲板吹冷风"))
    if item.get("link") == "laundry" and min_temp < 3.0:
        gates.append(("temp_freeze_laundry", "hard", "天寒近冰点，甲板晾衣会冻硬"))
    if "water_collect" in (item.get("tags") or ()) and max_wind >= 6:
        gates.append(("wind_salty_rain", "hard", "海风≥6级会卷咸浪沫进桶，不宜接雨水"))

    if wx == "sunny":
        if soon_rain >= 0.05:
            gates.append(("wx_sunny_rain", "discover", "正在下雨或将下雨"))
        elif avg_cloud > 1.05:
            gates.append(("wx_sunny_cloud", "discover", "天阴无日头/月色"))
        elif max_wind > 5:
            gates.append(("wx_sunny_wind", "discover", "风浪偏大"))
    elif wx == "dry":
        if soon_liquid_rain >= 2.5:
            gates.append(("wx_dry_rain", "discover", "正在下中大雨或将下大雨"))
    elif wx == "calm":
        if max_rain >= 1.0 or max_wind > 4 or max_fog > 1:
            gates.append(("wx_calm_bad", "discover", "风浪或海雾不适下水"))
    elif wx == "dive":
        if max_wind > 4 or max_fog >= 2:
            gates.append(("wx_dive_bad", "discover", "风浪或海雾不适下水"))
    elif wx == "sub":
        if max_wind > 5:
            gates.append(("wx_sub_bad", "discover", "风浪过大，小潜艇不便出港"))
    elif wx == "rain":
        if not (1.0 <= max_liquid_rain < 8.0):
            gates.append(("wx_need_rain", "hard", "此刻未下小雨/中雨"))
        else:
            mult *= 1.3
            notes.append("正逢小雨 ×1.3")
    elif wx == "mid_rain":
        if not (2.5 <= max_liquid_rain < 8.0):
            gates.append(("wx_need_mid_rain", "hard", "此刻未下中雨"))
        else:
            mult *= 1.5
            notes.append("正逢中雨 ×1.5")
    elif wx == "heavy_rain":
        if max_liquid_rain < 8.0:
            gates.append(("wx_need_heavy_rain", "hard", "此刻未下大雨/暴雨"))
        else:
            mult *= 1.8
            notes.append("暴雨抢险 ×1.8")
    elif wx == "pre_storm":
        if not (soon_liquid_rain >= 8.0 and max_liquid_rain < 2.5):
            gates.append(("wx_need_pre_storm", "hard", "此刻并非暴雨将至前"))
        else:
            mult *= 1.8
            notes.append("暴雨前抢收 ×1.8")
    elif wx == "light_snow":
        if not (has_snow and 0.1 <= max_snow_mm < 1.2 and snow_accum < 3.0):
            gates.append(("wx_need_light_snow", "hard", "此刻并非零星小雪"))
        else:
            mult *= 1.3
            notes.append("正飘小雪 ×1.3")
    elif wx == "sleet":
        if not (has_snow and min_temp >= -0.5):
            gates.append(("wx_need_sleet", "hard", "此刻并非近冰点雨夹雪"))
        else:
            mult *= 1.5
            notes.append("雨夹雪湿滑 ×1.5")
    elif wx == "snow":
        if not (has_snow and (max_snow_mm >= 0.8 or snow_accum >= 2.5)):
            gates.append(("wx_need_snow", "hard", "此刻雪量不足以成薄雪"))
        else:
            mult *= 1.5
            notes.append("正逢下雪 ×1.5")
    elif wx == "heavy_snow":
        if not (has_snow and (max_snow_mm >= 2.0 or snow_accum >= 5.0)):
            gates.append(("wx_need_heavy_snow", "hard", "此刻未下大雪或积雪未厚"))
        else:
            mult *= 1.8
            notes.append("大雪积厚 ×1.8")
    elif wx == "light_fog":
        if max_fog != 1:
            gates.append(("wx_need_light_fog", "hard", "此刻并非薄雾"))
        else:
            mult *= 1.3
            notes.append("正逢薄雾 ×1.3")
    elif wx == "heavy_fog":
        if max_fog < 2:
            gates.append(("wx_need_heavy_fog", "hard", "此刻未起浓雾/大雾"))
        else:
            mult *= 1.5
            notes.append("正逢浓雾 ×1.5")
    elif wx == "fog_clear":
        if not (recent_fog >= 1 and max_fog <= 1 and max_rain < 0.2 and is_daytime):
            gates.append(("wx_need_fog_clear", "hard", "此刻并非白天散雾转清窗"))
        else:
            mult *= 1.5
            notes.append("雾散转清 ×1.5")
    elif wx == "fog":
        if max_fog < 1:
            gates.append(("wx_need_fog", "hard", "此刻没起雾"))
        else:
            mult *= 1.3
            notes.append("正逢起雾 ×1.3")
    elif wx == "wind":
        if not (5 <= max_wind <= 6):
            gates.append(("wx_need_wind", "hard", "此刻并非5~6级有风浪"))
        else:
            mult *= 1.2
            notes.append("正起风浪 ×1.2")
    elif wx == "strong_wind":
        if not (6 <= max_wind <= 7):
            gates.append(("wx_need_strong_wind", "hard", "此刻并非6~7级大风大浪"))
        else:
            mult *= 1.4
            notes.append("大风大浪 ×1.4")
    elif wx == "gale":
        if max_wind < 8:
            gates.append(("wx_need_gale", "hard", "此刻未起狂风/台风"))
        else:
            mult *= 1.8
            notes.append("狂风戒备 ×1.8")
    elif wx == "cold":
        if min_temp > 3.5:
            gates.append(("wx_need_cold", "hard", "此刻未到天寒温度"))
        else:
            mult *= 1.3
            notes.append("天寒保暖 ×1.3")
    elif wx == "freeze":
        if min_temp > 0.0:
            gates.append(("wx_need_freeze", "hard", "此刻未到冰点结冰温度"))
        elif item.get("id") == "wx_freeze_sea_smoke" and not is_morning:
            gates.append(("wx_need_morning_freeze", "hard", "海浩仅出现在严寒清晨"))
        else:
            mult *= 1.6
            notes.append("冰点霜冻 ×1.6")
    elif wx == "winter_sun":
        if not (min_temp <= 12.0 and avg_cloud <= 1.05 and soon_rain < 0.05 and max_wind <= 4):
            gates.append(("wx_need_winter_sun", "hard", "此刻并非冬日无风暖阳"))
        else:
            mult *= 1.4
            notes.append("冬日暖阳 ×1.4")
    elif wx == "hot":
        if max_temp < 28.0:
            gates.append(("wx_need_hot", "hard", "此刻未到酷暑温度"))
        else:
            mult *= 1.5
            notes.append("酷暑消暑 ×1.5")
    elif wx == "hot_sun":
        if not (max_temp >= 28.0 and avg_cloud <= 1.2 and soon_rain < 0.2):
            gates.append(("wx_need_hot_sun", "hard", "此刻并非酷暑烈日暴晒"))
        else:
            mult *= 1.5
            notes.append("酷暑烈日 ×1.5")
    elif wx == "hot_muggy":
        if not (max_temp >= 26.0 and soon_liquid_rain >= 2.5 and max_liquid_rain < 2.5):
            gates.append(("wx_need_hot_muggy", "hard", "此刻并非雷阵雨前闷热"))
        else:
            mult *= 1.7
            notes.append("雷雨前闷热 ×1.7")
    elif wx == "after_storm":
        if not (wx_ctx.get("storm_passed") and max_rain < 0.5 and max_wind <= 5 and avg_cloud <= 1.2):
            gates.append(("wx_need_after_storm", "hard", "并非明显风雨刚过放晴窗"))
        else:
            mult *= 1.6
            notes.append("风雨刚过黄金捡漏 ×1.6")

    if outdoor and wx not in ("rain", "mid_rain", "heavy_rain", "wind", "strong_wind", "gale", "light_snow", "sleet", "snow", "heavy_snow") and (max_wind >= 8 or max_rain >= 8.0):
        gates.append(("storm", "hard", "狂风暴雨不宜常规外出"))
    return gates, mult, notes


def wx_valid_spans(item: dict, ctx: dict | None) -> list[tuple[datetime.datetime, datetime.datetime]] | None:
    if not isinstance(ctx, dict) or not ctx.get("has_weather"):
        return None
    hour_ctxs = ctx.get("win_hour_ctxs")
    if not hour_ctxs or not isinstance(hour_ctxs, list):
        return None
    need_tide = bool(item.get("low_tide") and ctx.get("has_tide"))
    if not _item_has_wx_constraint(item) and not need_tide:
        return None
    spans: list[tuple[datetime.datetime, datetime.datetime]] = []
    for h_ctx in hour_ctxs:
        if need_tide and not h_ctx.get("has_low_tide"):
            continue
        h_gates, _m, _n = _eval_wx_only(item, h_ctx)
        if not h_gates:
            a, b = h_ctx["dt"], h_ctx["end_dt"]
            if spans and spans[-1][1] >= a:
                spans[-1] = (spans[-1][0], max(spans[-1][1], b))
            else:
                spans.append((a, b))
    return spans


def _fmt_span_pair(a: datetime.datetime, b: datetime.datetime) -> str:
    end_s = "24:00" if (b.date() != a.date() and b.hour == 0 and b.minute == 0) else b.strftime("%H:%M")
    return f"{a.strftime('%H:%M')}–{end_s}"


def format_wx_window_hint(item: dict, ctx: dict | None) -> str:
    spans = wx_valid_spans(item, ctx)
    if not spans or not isinstance(ctx, dict):
        return ""
    hour_ctxs = ctx.get("win_hour_ctxs") or []
    if not hour_ctxs:
        return ""
    win_total_sec = sum(max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds()) for hc in hour_ctxs)
    valid_sec = sum(max(0.0, (b - a).total_seconds()) for a, b in spans)
    if win_total_sec > 0 and valid_sec >= win_total_sec - 60:
        return ""
    blocked_codes = set()
    for hc in hour_ctxs:
        hg, _m, _n = _eval_wx_only(item, hc)
        for code, _k, _msg in hg:
            blocked_codes.add(code)
    wx = str(item.get("wx") or "")
    if blocked_codes and blocked_codes <= {"temp_cold", "temp_freeze_laundry"}:
        tag = "气温合适"
    elif blocked_codes and not any(c.startswith("wx_") for c in blocked_codes):
        tag = "天气合适"
    else:
        tag = _WX_SHORT_TAG.get(wx) or "天气合适"
    return f"仅 {'、'.join(_fmt_span_pair(a, b) for a, b in spans)} {tag}时可用"


def check_item_wx_at(
    item: dict,
    *,
    start: datetime.datetime,
    end: datetime.datetime,
    home: str,
    weather_of,
) -> str:
    if not isinstance(item, dict) or weather_of is None:
        return ""
    if not _item_has_wx_constraint(item):
        return ""
    flat_a = start.replace(tzinfo=None)
    flat_b = end.replace(tzinfo=None)
    if flat_b <= flat_a:
        flat_b = flat_a + datetime.timedelta(minutes=10)
    seg_ctx = build_live_context(start=flat_a, end=flat_b, home=home, weather_of=weather_of)
    hour_ctxs = seg_ctx.get("win_hour_ctxs") or []
    if not hour_ctxs:
        return ""
    total_sec = max(1.0, (flat_b - flat_a).total_seconds())
    ok_sec = 0.0
    first_reason = ""
    first_bad_dt = flat_a + (flat_b - flat_a) / 2
    for h_ctx in hour_ctxs:
        h_gates, _m, _n = _eval_wx_only(item, h_ctx)
        dur = max(0.0, (h_ctx["end_dt"] - h_ctx["dt"]).total_seconds())
        if not h_gates:
            ok_sec += dur
        elif not first_reason:
            first_reason = next((msg for _c, _k, msg in h_gates if msg), "")
            first_bad_dt = h_ctx["dt"]
    if ok_sec >= min(600.0, total_sec * 0.35) and ok_sec > 0:
        return ""
    from . import weather as weather_mod
    try:
        actual = weather_mod.sky_wind_text(first_bad_dt, weather_of, home)
    except Exception:
        actual = ""
    wx_lbl = _WX_SHORT_TAG.get(str(item.get("wx") or "")) or "气象"
    span_s = _fmt_span_pair(flat_a, flat_b)
    if actual:
        return f"在 {span_s} 大部分时段实际天气为「{actual}」，不满足「{wx_lbl}」条件（{first_reason or '天气不符'}）"
    return f"在 {span_s} 不满足「{wx_lbl}」条件（{first_reason or '天气不符'}）"


def _accident_allowed(acc: str, home: str, ctx: dict | None) -> bool:
    if home and ACCIDENT_WHERE.get(acc, home) != home:
        return False
    rule = ACCIDENT_WX.get(acc, "")
    if not rule or not ctx or not ctx.get("has_weather"):
        return True
    if rule == "bad_wx":
        return (
            int(ctx.get("max_wind") or 0) >= 6
            or int(ctx.get("max_fog") or 0) >= 2
            or float(ctx.get("max_rain") or 0.0) >= 8.0
        )
    if rule == "outdoor_ok":
        return int(ctx.get("max_wind") or 0) < 8 and float(ctx.get("max_rain") or 0.0) < 8.0
    return True


def check_accident_wx_at(
    acc_text: str,
    *,
    start: datetime.datetime,
    end: datetime.datetime,
    home: str,
    weather_of,
) -> str:
    if not acc_text or weather_of is None:
        return ""
    rule = ACCIDENT_WX.get(acc_text, "")
    if not rule:
        return ""
    flat_a = start.replace(tzinfo=None)
    flat_b = end.replace(tzinfo=None)
    if flat_b <= flat_a:
        flat_b = flat_a + datetime.timedelta(minutes=10)
    seg_ctx = build_live_context(start=flat_a, end=flat_b, home=home, weather_of=weather_of)
    if _accident_allowed(acc_text, home, seg_ctx):
        return ""
    from . import weather as weather_mod
    try:
        actual = weather_mod.sky_wind_text(flat_a, weather_of, home)
    except Exception:
        actual = ""
    span_s = _fmt_span_pair(flat_a, flat_b)
    if rule == "bad_wx":
        return f"在 {span_s} 实际天气为「{actual}」，并未起大风/浓雾/大雨，不能写封港意外"
    return f"在 {span_s} 实际天气为「{actual}」，狂风暴雨不宜发生该户外意外"


# ---------------------------------------------------------------- 双层门禁评估与抽签核心

def _mood_views_for_eval(name: str, ctx: dict | None) -> list[dict]:
    if not isinstance(ctx, dict):
        return []
    by_bot = ctx.get("master_mood_by_bot")
    views = ctx.get("master_mood_views")
    if name:
        mv = (by_bot or {}).get(name) if isinstance(by_bot, dict) else None
        if mv is None and isinstance(views, dict):
            mv = views.get(name)
        return [mv] if isinstance(mv, dict) else []
    out: list[dict] = []
    seen: set[int] = set()
    for src in (by_bot, views):
        if isinstance(src, dict):
            for mv in src.values():
                if isinstance(mv, dict) and id(mv) not in seen:
                    seen.add(id(mv))
                    out.append(mv)
    return out


def _base_w(w_obj, name: str) -> float:
    if isinstance(w_obj, dict):
        if name in TWIST_PEOPLE:
            return float(w_obj.get(name) or 0.0)
        return max((float(v or 0.0) for v in w_obj.values()), default=0.0)
    return float(w_obj or 0.0)


def _time_slot_ok(slot: str, st_dt: datetime.datetime | None, night: bool) -> bool:
    if not slot or slot == "any":
        return True
    if slot == "day":
        return not night
    if slot == "night":
        return night
    if slot == "late":
        if not night:
            return False
        if isinstance(st_dt, datetime.datetime):
            return st_dt.hour >= 22 or st_dt.hour < 6
        return True
    return True


def _eval_item_gates(
    frame: dict,
    item: dict,
    name: str,
    home: str,
    ctx: dict | None,
    *,
    night: bool,
    for_together: bool = False,
) -> tuple[float, float, list[tuple[str, str, str]], list[str]]:
    """评估单个子项在当前环境下的门禁与实时权重，返回 (base, live, gates, notes)。"""
    f_home = str(frame.get("home") or "")
    if home and f_home and f_home != home:
        return 0.0, 0.0, [("where", "hard", "不在当前住处")], []

    mode = str(item.get("mode") or "solo")
    if for_together:
        if mode == "solo":
            return 0.0, 0.0, [("mode", "hard", "仅单人")], []
    else:
        if mode == "together":
            return 0.0, 0.0, [("mode", "hard", "仅双人一起")], []

    raw_w = _base_w(item.get("w"), "" if for_together else name)
    if raw_w <= 0:
        return 0.0, 0.0, [("weight", "hard", "")], []

    st_dt = (ctx or {}).get("start") if isinstance(ctx, dict) else None
    if not _time_slot_ok(str(item.get("time_slot") or "any"), st_dt, night):
        return raw_w, 0.0, [("time_slot", "hard", "不在合适时段内")], []

    base = float(raw_w)
    mood_states = list(item.get("mood_states") or ())
    if not ctx:
        if mood_states:
            return base, 0.0, [("mood_state", "hard", "仅在主人特定情绪阶段触发")], []
        return base, base, [], []

    gates: list[tuple[str, str, str]] = []
    notes: list[str] = []
    max_mult_cap = MAX_ITEM_MULTIPLIER
    tags = set(item.get("tags") or ())
    link = str(item.get("link") or "")
    causal = str(item.get("causal") or "")
    outdoor = bool(item.get("outdoor"))
    playful = int(item.get("playful") or 0)
    is_idle = frame.get("category") == "idle"

    # ① 镇上发电门禁
    if "town_power" in tags and ctx.get("has_supply"):
        if ctx.get("town_power") is False:
            return base, 0.0, [("no_town_power", "hard", "今晚镇上不发电，坡顶无路灯")], []
        en_dt = ctx.get("end") or st_dt
        p_from, p_to = ctx.get("power_hours") or (18, 21)
        if isinstance(st_dt, datetime.datetime) and isinstance(en_dt, datetime.datetime):
            p_start = st_dt.replace(hour=int(p_from), minute=0, second=0, microsecond=0)
            p_end = st_dt.replace(hour=int(p_to), minute=0, second=0, microsecond=0)
            if en_dt <= p_start or st_dt >= p_end:
                return base, 0.0, [("outside_power_hours", "hard", "不在镇上发电时段内")], []

    # ② 禁回船屋门禁（覆盖单人与双人池：任一成员受禁回船屋约束时，双人也不准回船舱内干活/玩耍）
    banished = ctx.get("banished_bots")
    if banished and item.get("cabin_bound"):
        if name and name in banished:
            return base, 0.0, [("banished_no_cabin", "hard", "当前受禁回船屋约束，暂停船舱内候选")], []
        if for_together and any(p in banished for p in TWIST_PEOPLE):
            return base, 0.0, [("banished_no_cabin", "hard", "同伴受禁回船屋约束，暂停船舱内双人候选")], []

    # ③ 主人情绪专属 & 屏蔽玩乐
    mv_list = _mood_views_for_eval("" if for_together else name, ctx)
    mood_mult = 1.0
    if mood_states:
        matched = ""
        for mv in mv_list:
            c = str(mv.get("code") or "").strip()
            if c and c in mood_states:
                matched = c
                break
        if not matched:
            return base, 0.0, [("mood_state", "hard", "仅在主人特定情绪阶段触发")], []
        if matched.endswith("_out") and ctx.get("master_awake") is False:
            return base, 0.0, [("mood_out_sleeping", "hard", "主人已睡下")], []
        if matched == "happy":
            mood_mult *= 2.0
            notes.append("主人顺心专属 ×2.0")
        else:
            mood_mult *= 3.5
            max_mult_cap = max(max_mult_cap, 4.0)
            notes.append(f"命中主人情绪({matched}) ×3.5")
    elif mv_list:
        block_playful = any(bool(mv.get("block_playful_pool")) for mv in mv_list)
        if block_playful:
            if for_together and str(item.get("wx") or "") != "gale":
                gates.append(("mood_block_together", "hard", "主人情绪不佳，暂停双人常规娱乐"))
            elif is_idle and outdoor:
                gates.append(("mood_block_idle", "hard", "主人情绪不佳，暂停户外发呆"))
            elif playful >= 1:
                gates.append(("mood_block_playful", "hard", "主人情绪不佳，暂停玩乐外出"))
            elif not is_idle and frame.get("category") not in ("weather", "maintenance"):
                mood_mult *= 0.25
                notes.append("主人情绪不佳压低杂务 ×0.25")
        else:
            has_l1 = any(int(mv.get("level") or 0) == 1 for mv in mv_list)
            if has_l1 and playful >= 2:
                mood_mult *= 0.25
                notes.append("主人微凉压低高调玩乐 ×0.25")

    # ④ 确定性因果门禁
    if causal:
        cc = ctx.get("causal_counts") or {}
        if causal == "sea_work":
            net_trips = int(cc.get("net_work_trips") if cc.get("net_work_trips") is not None else (cc.get("sea_work_trips") or 0))
            gear_trips = int(cc.get("gear_work_trips") if cc.get("gear_work_trips") is not None else (cc.get("sea_work_trips") or 0))
            rusted = bool(ctx.get("outdoor_metal_rusted"))
            if item.get("id") == "maint_mend_own_net":
                if ctx.get("has_inventory") and not ctx.get("has_own_net"):
                    gates.append(("no_own_net", "hard", "家里眼下没有现存自家渔网"))
                elif net_trips < CAUSAL_SEA_WORK_TRIPS:
                    gates.append(("causal_sea_work", "hard", f"上次补网后仅出海 {net_trips}/{CAUSAL_SEA_WORK_TRIPS} 趟，渔网完好"))
            else:
                if gear_trips < CAUSAL_SEA_WORK_TRIPS and not rusted:
                    gates.append(("causal_sea_work", "hard", f"上次保养后仅出海 {gear_trips}/{CAUSAL_SEA_WORK_TRIPS} 趟且无起锈"))
        elif causal == "bad_weather":
            storms = int(cc.get("bad_weather_storms") or 0)
            if storms < CAUSAL_BAD_WEATHER_STORMS:
                gates.append(("causal_bad_wx", "hard", f"上次检修后仅经历 {storms}/{CAUSAL_BAD_WEATHER_STORMS} 场大风大雨"))
        elif causal == "heavy_stove":
            hrs = float(cc.get("stove_hours") or 0.0)
            if ctx.get("has_inventory") and not ctx.get("has_wood_stove_item"):
                gates.append(("no_stove", "hard", "家里没有铁桶柴炉"))
            elif hrs < CAUSAL_STOVE_HOURS:
                gates.append(("causal_stove", "hard", f"上次清灰后柴炉累计烧 {hrs:.1f}/{CAUSAL_STOVE_HOURS:.0f} 小时"))
        elif causal == "rough_outing":
            r_map = cc.get("rough_outing_by_name") or {}
            cnt = int(r_map.get(name) or 0)
            coats = ctx.get("has_winter_coat_by_person") or {}
            has_own_coat = bool(coats.get(name)) if name else bool(ctx.get("has_winter_coat"))
            if ctx.get("has_inventory") and not has_own_coat:
                gates.append(("no_coat", "hard", "眼下没有现存冬衣可补"))
            elif cnt < CAUSAL_ROUGH_OUTINGS:
                gates.append(("causal_rough", "hard", f"上次缝补后实穿冬衣粗活 {cnt}/{CAUSAL_ROUGH_OUTINGS} 次"))
        elif causal == "cleanup":
            if ctx.get("has_inventory"):
                spoiled = int(ctx.get("spoiled_food_count") or 0)
                clutter = int(ctx.get("cabin_item_count") or 0)
                if spoiled == 0 and clutter < 55:
                    gates.append(("causal_clean", "hard", "船舱干净无坏食物"))
        elif causal == "clutter":
            cl = ctx.get("clutter_info") or {}
            if not cl.get("needs_declutter"):
                gates.append(("causal_clutter_ok", "hard", "船舱明面整洁且收纳容器未满"))
            else:
                mood_mult *= 2.4 if cl.get("overloaded") else 1.6
                notes.append("容器已满/过挤 ×2.4" if cl.get("overloaded") else "容器快满/略挤 ×1.6")

    # ⑤ 水温与逐小时天气/潮汐交集
    min_water_req = item.get("min_water")
    sea_temp = ctx.get("sea_temp")
    if min_water_req is not None and sea_temp is not None and float(sea_temp) < float(min_water_req):
        gates.append(("water_cold", "hard", "海水太冷不宜下水"))

    mult = mood_mult
    if ctx.get("has_weather"):
        hour_ctxs = ctx.get("win_hour_ctxs")
        need_tide_intersect = bool(item.get("low_tide") and ctx.get("has_tide"))
        if isinstance(hour_ctxs, list) and hour_ctxs and (_item_has_wx_constraint(item) or need_tide_intersect):
            win_total_sec = sum(max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds()) for hc in hour_ctxs)
            min_valid_sec = min(1800.0, win_total_sec * 0.5) if win_total_sec > 0 else 0.0
            valid_sec = wx_only_valid_sec = 0.0
            best_mult = 1.0
            best_notes: list[str] = []
            first_hour_gates: list[tuple[str, str, str]] = []
            for hc in hour_ctxs:
                hg, hm, hn = _eval_wx_only(item, hc)
                dur = max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds())
                if not hg:
                    wx_only_valid_sec += dur
                    if (not need_tide_intersect) or hc.get("has_low_tide"):
                        valid_sec += dur
                        if hm >= best_mult:
                            best_mult = hm
                            best_notes = hn
                elif not first_hour_gates:
                    first_hour_gates = hg
            if valid_sec >= min_valid_sec and valid_sec > 0:
                mult *= best_mult
                notes.extend(best_notes)
            elif need_tide_intersect and ctx.get("has_low_tide") and wx_only_valid_sec > 0:
                gates.append(("low_tide_wx_mismatch", "hard", "退潮低位时段与合适天气窗口没有重叠"))
            else:
                wg, _wm, _wn = _eval_wx_only(item, ctx)
                gates.extend(wg or first_hour_gates)
        else:
            wg, wm, wn = _eval_wx_only(item, ctx)
            gates.extend(wg)
            mult *= wm
            notes.extend(wn)

    if "water_collect" in (item.get("tags") or ()) and ctx.get("has_water_room") is False:
        gates.append(("water_vessels_full", "hard", "家里储水桶已满，无空桶可接雨水"))

    # ⑥ 库存/金钱/船长联动
    if ctx.get("has_inventory"):
        wood_kg = float(ctx.get("wood_kg") or 0.0)
        if link == "wood_stove":
            mt = float(ctx["min_temp"]) if ctx.get("min_temp") is not None else 15.0
            if wood_kg <= 0:
                gates.append(("no_wood", "hard", "家里没干柴烧柴炉"))
            elif ctx.get("has_weather") and mt > 17.5 and float(ctx.get("max_rain") or 0.0) < 0.2:
                gates.append(("warm_no_stove", "hard", "天暖无雨未点柴炉"))
            elif ctx.get("has_weather"):
                if mt <= 0.0:
                    mult *= 1.6
                    notes.append("严寒围炉 ×1.6")
                elif mt <= 6.0:
                    mult *= 1.35
                    notes.append("天寒围炉 ×1.35")
        elif link == "get_wood":
            hard_kg = float(ctx.get("hardwood_kg") or 0.0)
            is_big_wood = bool(item.get("big"))
            if wood_kg >= 100.0:
                gates.append(("wood_full", "hard", "柴垛满满(≥100公斤)，无需弄柴"))
            elif wood_kg >= 50.0:
                mult *= 0.1
                notes.append("柴垛充足 ×0.1")
            elif wood_kg >= 30.0:
                if not is_big_wood:
                    mult *= 0.4
                    notes.append("干柴尚够 ×0.4")
            elif wood_kg < 15.0:
                mult *= 2.8
                notes.append("干柴告急 ×2.8")
                if is_big_wood:
                    mult *= 1.5
            else:
                mult *= 1.8
                notes.append("干柴偏少 ×1.8")
            if hard_kg <= 0 and wood_kg < 60.0:
                mult *= 1.3
                notes.append("缺硬木 ×1.3")
        elif link == "split_wood":
            if not ctx.get("has_unsplit_wood"):
                gates.append(("no_unsplit_wood", "hard", "眼下没有未劈的大木头"))
            else:
                mult *= 2.4 if wood_kg < 30.0 else 1.3
                notes.append("有未劈原木")
        elif link == "get_charcoal":
            char_g = float(ctx.get("charcoal_g") or 0.0)
            if char_g < 250.0:
                mult *= 2.8
                notes.append("闷炭告急 ×2.8")
            elif char_g < 500.0:
                mult *= 1.8
                notes.append("闷炭偏少 ×1.8")
            elif char_g >= 1000.0:
                mult *= 0.35
                notes.append("闷炭充足 ×0.35")
        elif link == "laundry":
            if ctx.get("has_wet_laundry"):
                gates.append(("wet_laundry", "hard", "还有湿衣晾着"))

    if link == "salvage":
        tin_val = ctx.get("tin_box_yuan")
        if tin_val is not None:
            if float(tin_val) < 25.0:
                mult *= 2.0
                notes.append("铁盒紧缺 ×2.0")
            elif float(tin_val) < 50.0:
                mult *= 1.4
                notes.append("铁盒偏紧 ×1.4")
        ds = ctx.get("days_since_salvage")
        if ds is not None and float(ds) >= 3.0:
            mult *= 1.3
            notes.append("多日未打捞 ×1.3")
    elif link == "scrap_sell":
        if float(ctx.get("scrap_stock") or 0.0) <= 0:
            gates.append(("no_scrap", "hard", "家里没有可卖的废铜废铁"))
    elif link == "captain_salvage":
        if not ctx.get("is_daytime", True):
            gates.append(("need_daytime", "hard", "夜间不出船深潜"))
        elif not ctx.get("master_awake"):
            gates.append(("need_master_awake", "hard", "主人休息中"))
        elif not ctx.get("has_captain_intent"):
            gates.append(("need_captain_intent", "hard", "暂无船长约好的出海深潜打算"))
        else:
            mult *= 3.0
            notes.append("船长已拍板出船 ×3.0")
    elif link == "cleanup":
        spoiled = int(ctx.get("spoiled_food_count") or 0)
        clutter = int(ctx.get("cabin_item_count") or 0)
        if spoiled >= 2:
            mult *= 2.2
            notes.append(f"坏食物{spoiled}件 ×2.2")
        elif spoiled >= 1:
            mult *= 1.5
            notes.append("有坏食物 ×1.5")
        elif clutter >= 70:
            mult *= 1.4
            notes.append("杂物偏多 ×1.4")

    if item.get("low_tide") and ctx.get("has_tide"):
        if not ctx.get("has_low_tide"):
            gates.append(("not_low_tide", "hard", "当前未落入退潮窗口"))
        else:
            mult *= 1.8 if ctx.get("is_spring_tide") else 1.4
            notes.append("正逢退潮")

    if gates:
        return base, 0.0, gates, notes

    tone = str(ctx.get("tone") or "")
    if tone in ("宅家多", "懒散", "安静"):
        mult *= 0.55 if outdoor else 1.2
    elif tone == "外出多" and outdoor:
        mult *= 1.3

    live = min(base * mult, float(raw_w) * max_mult_cap)
    return base, live, [], notes


def _days_info(days_set: set[int] | None) -> tuple[int | None, int]:
    """返回 (最近一次距今天数, 近 14 天内发生次数)。"""
    if not days_set:
        return None, 0
    return min(days_set), sum(1 for d in days_set if d <= 14)


def _cool_curve(days_ago: int | None, hard_cool: int, full_cool: int, *, is_item: bool = False) -> tuple[float, bool]:
    """返回 (冷却系数, 是否被硬冷剔除)。
    全部采用纯概率降权软冷却（绝不硬清零导致 0 候选）：
    - hard_cool<=0：不压权（1.0）；
    - days_ago<=0（同清醒日刚做过）：极低权重（大类 0.0005 / 具体子项 0.0001），新鲜项高出 2000~10000 倍；
    - 0 < days_ago < hard_cool：按进度温和压权（大类 0.005~0.03 / 具体子项 0.0005~0.005），平时优先新鲜项、枯竭时不断流；
    - hard_cool <= days_ago < full_cool：线性恢复 0.12~1.0；
    - days_ago >= full_cool：满权 1.0。
    """
    if days_ago is None or hard_cool <= 0:
        return 1.0, False
    if days_ago <= 0:
        return (0.0001 if is_item else 0.0005), False
    if days_ago < hard_cool:
        ratio = days_ago / float(hard_cool)
        if is_item:
            return round(0.0005 + 0.0045 * (ratio ** 2), 6), False
        return round(0.005 + 0.025 * (ratio ** 2), 5), False
    if days_ago >= full_cool or full_cool <= hard_cool:
        return 1.0, False
    return max(0.12, (days_ago - hard_cool) / float(full_cool - hard_cool)), False


def _weighted_pick_one(rows: list[tuple[dict, float]], rng: random.Random) -> dict | None:
    tot = sum(w for _, w in rows if w > 0)
    if tot <= 0:
        return None
    pt = rng.random() * tot
    for obj, w in rows:
        if w <= 0:
            continue
        pt -= w
        if pt <= 0:
            return obj
    return rows[-1][0]


def _evaluate_frame_candidates(
    frames: list[dict],
    bot: str,
    name: str,
    home: str,
    ctx: dict | None,
    hist: dict,
    *,
    night: bool,
    for_together: bool = False,
    categories: set[str] | None = None,
    exclude_frames: set[str] | None = None,
    exclude_items: set[str] | None = None,
    offered: dict[str, int] | None = None,
) -> list[tuple[dict, float, list[tuple[dict, float]]]]:
    """计算所有可用框架及其内部可用子项：[(frame, frame_eff_w, [(item, item_eff_w), ...])]。"""
    done_items = hist.get("done_items") or set()
    f_days_all = hist.get("frame_days_all") or {}
    f_days_bot = hist.get("frame_days_bot") or {}
    i_days_all = hist.get("item_days_all") or {}
    i_days_bot = hist.get("item_days_bot") or {}

    out: list[tuple[dict, float, list[tuple[dict, float]]]] = []
    for fr in frames or ():
        fid = fr["id"]
        if categories is not None and fr.get("category") not in categories:
            continue
        if exclude_frames and fid in exclude_frames:
            continue
        f_home = str(fr.get("home") or "")
        if home and f_home and f_home != home:
            continue
        fw = _base_w(fr.get("w"), "" if for_together else name)
        if fw <= 0:
            continue

        # 外层框架冷却（纯概率降权，不再硬清零封死；同清醒日全家已用过压到极低权重）
        f_hc = int(fr.get("hard_cool") or 0)
        f_sh = bool(fr.get("shared", True)) or for_together
        f_dset = f_days_all.get(fid) if f_sh else f_days_bot.get((bot, fid))
        f_ago, f_cnt14 = _days_info(f_dset)
        f_cool, _f_hard_blocked = _cool_curve(f_ago, f_hc, int(fr.get("full_cool") or 1))
        if f_hc >= 1 and not f_sh:
            f_ago_all, _ = _days_info(f_days_all.get(fid))
            if f_ago_all == 0:
                f_cool = min(f_cool, 0.0005)

        # 内层子项筛选与计权（非 idle 类的具体子项默认全家共享长软冷却，极低权重防重抽但绝不清空池子）
        live_items: list[tuple[dict, float]] = []
        max_item_boost = 1.0
        for it in fr.get("items") or ():
            iid = it["id"]
            if exclude_items and iid in exclude_items:
                continue
            if it.get("once") and iid in done_items:
                continue
            base_i, live_i, gates, _notes = _eval_item_gates(
                fr, it, name, home, ctx, night=night, for_together=for_together
            )
            if gates or live_i <= 0:
                continue
            i_sh = bool(it["shared"]) if it.get("shared") is not None else (True if fr.get("category") != "idle" else f_sh)
            i_dset = i_days_all.get(iid) if i_sh else i_days_bot.get((bot, iid))
            i_ago, _i_cnt14 = _days_info(i_dset)
            i_cool, _i_hard_blocked = _cool_curve(i_ago, int(it.get("hard_cool") or 0), int(it.get("full_cool") or 1), is_item=True)
            # 闲着池当天同一人已用过重度降权（避免重复，不够时也不变空）
            if fr.get("category") == "idle" and i_ago == 0:
                i_cool = min(i_cool, 0.0005)
            n_off = int((offered or {}).get(iid) or 0)
            off_decay = (0.45 ** n_off) if n_off > 0 else 1.0
            i_fresh = 1.5 if (i_ago is None or i_ago >= FRESH_BONUS_DAYS) else 1.0
            live_items.append((it, live_i * i_cool * off_decay * i_fresh))
            if base_i > 0:
                max_item_boost = max(max_item_boost, min(3.0, live_i / base_i))

        if not live_items:
            continue

        # 外层权重：完全不受子项数量影响！叠加 14 天次数除权 + 新鲜加成 + 内部紧急联动透传
        fatigue = 1.0 / (1.0 + 0.4 * f_cnt14)
        f_fresh = FRESH_BONUS_MULT if (f_ago is None or f_ago >= FRESH_BONUS_DAYS) else 1.0
        if fr.get("category") in ("idle", "mood", "weather"):
            f_fresh = 1.0
        eff_fw = fw * f_cool * fatigue * f_fresh * max_item_boost
        # 若双人池命中的是常规框架中极少数 mode="any" 子项（非纯双人框架），按可用占比温和折算，防止单条大活抢锁整框挤压单人日常
        if for_together:
            all_items = fr.get("items") or ()
            if len(all_items) > 1 and all(str(x.get("mode") or "") == "any" for x, _w in live_items):
                ratio = len(live_items) / float(len(all_items))
                if ratio < 0.5:
                    eff_fw *= max(0.25, ratio)
        out.append((fr, eff_fw, live_items))
    return out


def _pick_foil_frame(
    frames: list[dict],
    bot: str,
    name: str,
    home: str,
    ctx: dict | None,
    hist: dict,
    *,
    night: bool,
    rng: random.Random,
    exclude_frames: set[str],
) -> dict | None:
    """框架层软受阻转折（想去某处探头发现下雨/风大临时作罢）。"""
    if not ctx or night:
        return None
    cands: list[tuple[dict, float]] = []
    f_days_all = hist.get("frame_days_all") or {}
    for fr in frames or ():
        fid = fr["id"]
        if not fr.get("foilable") or fid in exclude_frames:
            continue
        f_home = str(fr.get("home") or "")
        if home and f_home and f_home != home:
            continue
        fw = _base_w(fr.get("w"), name)
        if fw <= 0:
            continue
        f_ago, _ = _days_info(f_days_all.get(fid))
        if f_ago is not None and f_ago <= 3:
            continue
        # 找一条仅因 discover 软受阻（零 hard 门禁）的户外子项
        for it in fr.get("items") or ():
            if it.get("mode") == "together" or not it.get("outdoor"):
                continue
            _b, _l, gates, _n = _eval_item_gates(fr, it, name, home, ctx, night=night, for_together=False)
            if gates and all(gk == "discover" for _c, gk, _m in gates):
                code = gates[0][0]
                why = _FOIL_DISCOVER_TEXT.get(code)
                if why:
                    cands.append(({
                        "bot": bot,
                        "frame_id": fid,
                        "frame_name": fr["name"],
                        "item_id": it["id"],
                        "want": it["text"],
                        "why": why,
                    }, fw))
                    break
    return _weighted_pick_one(cands, rng)


def _pack_candidate(fr: dict, it: dict, kind: str, ctx: dict | None, hist: dict) -> dict:
    fid = fr["id"]
    iid = it["id"]
    # 按需附带该框架（或带 track_skill 的该子项）最近 2~3 条历史进度
    if "track_skill" in (it.get("tags") or ()):
        notes = (hist.get("item_notes") or {}).get(iid) or []
    elif fr.get("track_progress"):
        notes = (hist.get("frame_notes") or {}).get(fid) or []
    else:
        notes = []
    prog_lines = [
        f"{str(n.get('date') or '')[5:]} {n.get('who') or ''}：{n.get('text') or ''}"
        for n in notes[-2:]
        if n.get("text")
    ]
    return {
        "frame_id": fid,
        "frame_name": fr["name"],
        "category": fr.get("category") or "",
        "item_id": iid,
        "text": it["text"],
        "kind": kind,
        "mode": it.get("mode") or "solo",
        "short": bool(it.get("short")),
        "big": bool(it.get("big")),
        "wx": str(it.get("wx") or ""),
        "wx_hint": format_wx_window_hint(it, ctx),
        "when": str(it.get("when") or ""),
        "link": str(it.get("link") or ""),
        "tags": list(it.get("tags") or ()),
        "mood_states": list(it.get("mood_states") or ()),
        "progress_notes": prog_lines,
    }


def _used_history_values(history: dict, date_text: str, field: str, lookback: int, world=None) -> set[str]:
    out: set[str] = set()
    try:
        day = datetime.date.fromisoformat(str(date_text)[:10])
    except Exception:
        return out
    for n in range(lookback + 1):
        d = (day - datetime.timedelta(days=n)).isoformat()
        rec = (history or {}).get(d)
        if isinstance(rec, dict) and rec.get(field):
            out.add(str(rec[field]))
        if world is not None:
            for e in (world.entries(d) or ()):
                orig = e.get("origin") if isinstance(e, dict) else None
                if isinstance(orig, dict) and orig.get("kind") == field and orig.get("text"):
                    out.add(str(orig["text"]))
    return out


def draw_window(
    date_text: str,
    *,
    start: datetime.datetime,
    labels: dict,
    frames: list[dict] | None = None,
    seed: dict | None = None,
    history: dict | None = None,
    world=None,
    archive: FrameArchive | None = None,
    ctx: dict | None = None,
    offered: dict | None = None,
    rng: random.Random | None = None,
    home: str = "",
    night: bool = False,
    allow_foil: bool = True,
) -> dict:
    """按当前 2 小时窗口即时执行双层抽签（外层框架 → 内层子项），同窗防撞车，不够不硬凑。"""
    f_list = frames if frames is not None else default_frames()
    history = history or {}
    base_seed = dict(seed or {})
    rng = rng or random.Random(f"v2:{date_text}:{start.strftime('%H%M')}")
    hist = (ctx or {}).get("_hist") if isinstance(ctx, dict) else None
    if hist is None:
        hist = scan_world_history(world, f_list, date_text, labels=labels, archive=archive, now_dt=start)

    regular_cats = {"place", "livelihood", "interaction", "cabin", "maintenance", "hoori"}
    used_frames_win: set[str] = set()
    used_items_win: set[str] = set()

    # 1) 双人一起（白天与晚上各最多 1 次；同半天已经发生过双人框架则本窗跳过）
    had_together_slot = any(
        row.get("kind") == "together" and bool(row.get("night")) == bool(night)
        for rows in (hist.get("today_used") or {}).values()
        for row in rows
    )
    together_cands: list[dict] = []
    if not had_together_slot:
        tog_pool = _evaluate_frame_candidates(
            f_list, "", "", home, ctx, hist,
            night=night, for_together=True,
            categories=regular_cats | {"mood", "weather"},
            offered=(offered or {}).get("__together__"),
        )
        if tog_pool:
            picked_fr = _weighted_pick_one([(fr, fw) for fr, fw, _ in tog_pool], rng)
            if picked_fr is not None:
                it_rows = next(rows for fr, _fw, rows in tog_pool if fr["id"] == picked_fr["id"])
                picked_it = _weighted_pick_one(it_rows, rng)
                if picked_it is not None:
                    together_cands.append(_pack_candidate(picked_fr, picked_it, "together", ctx, hist))
                    used_frames_win.add(picked_fr["id"])
                    used_items_win.add(picked_it["id"])

    # 2) 按角色抽常规框架（每人 1~2 个）+ 情绪专属 + 极端气象 + 闲着
    per_bot_frames: dict[str, list[dict]] = {}
    per_bot_idles: dict[str, list[dict]] = {}
    window_foiled: list[dict] = []

    foiled_today_frames: set[str] = set()
    for f_row in (base_seed.get("foiled") or ()):
        if isinstance(f_row, dict):
            fid = str(f_row.get("frame_id") or f_row.get("group") or "")
            if fid:
                foiled_today_frames.add(fid)
    foiled_budget = max(0, MAX_FOILED_PER_DAY - len(foiled_today_frames))

    bot_order = list(labels.items())
    if len(bot_order) > 1 and rng.random() < 0.5:
        bot_order.reverse()

    for bot, name in bot_order:
        off_bot = (offered or {}).get(bot) or {}
        chosen_list: list[dict] = []

        # 2a) 主人情绪专属（命中时优先给 1 个，不占常规名额）
        mood_pool = _evaluate_frame_candidates(
            f_list, bot, name, home, ctx, hist,
            night=night, for_together=False, categories={"mood"},
            exclude_items=used_items_win, offered=off_bot,
        )
        if mood_pool:
            m_fr, _mw, m_items = mood_pool[0]
            m_it = _weighted_pick_one(m_items, rng)
            if m_it is not None:
                chosen_list.append(_pack_candidate(m_fr, m_it, "frame", ctx, hist))
                used_items_win.add(m_it["id"])

        # 2b) 极端气象（命中时额外给 1 个，不占常规名额）
        wx_pool = _evaluate_frame_candidates(
            f_list, bot, name, home, ctx, hist,
            night=night, for_together=False, categories={"weather"},
            exclude_frames=used_frames_win, exclude_items=used_items_win, offered=off_bot,
        )
        if wx_pool and rng.random() < 0.65:
            w_fr, _ww, w_items = wx_pool[0]
            w_it = _weighted_pick_one(w_items, rng)
            if w_it is not None:
                chosen_list.append(_pack_candidate(w_fr, w_it, "frame", ctx, hist))
                used_frames_win.add(w_fr["id"])
                used_items_win.add(w_it["id"])

        # 2c) 常规框架（每窗 1~2 个，绝不退回整池撞车，不够就少给，可为 0）
        reg_pool = _evaluate_frame_candidates(
            f_list, bot, name, home, ctx, hist,
            night=night, for_together=False, categories=regular_cats,
            exclude_frames=used_frames_win, exclude_items=used_items_win, offered=off_bot,
        )
        # 按可用新鲜框架数温和缩放，确保小池子不硬塞
        target_n = min(WINDOW_FRAME_PICK, len(reg_pool))
        if len(reg_pool) <= 2:
            target_n = min(1, len(reg_pool))
        left_pool = list(reg_pool)
        for _ in range(target_n):
            if not left_pool:
                break
            p_fr = _weighted_pick_one([(fr, fw) for fr, fw, _ in left_pool], rng)
            if p_fr is None:
                break
            it_rows = next(rows for fr, _fw, rows in left_pool if fr["id"] == p_fr["id"])
            p_it = _weighted_pick_one(it_rows, rng)
            left_pool = [row for row in left_pool if row[0]["id"] != p_fr["id"]]
            if p_it is not None:
                chosen_list.append(_pack_candidate(p_fr, p_it, "frame", ctx, hist))
                used_frames_win.add(p_fr["id"])
                used_items_win.add(p_it["id"])

        per_bot_frames[bot] = chosen_list

        # 2d) 软受阻转折 foiled（框架层，每天最多 1 次）
        if allow_foil and foiled_budget > 0 and rng.random() < FOIL_WINDOW_CHANCE:
            f_pick = _pick_foil_frame(
                f_list, bot, name, home, ctx, hist,
                night=night, rng=rng, exclude_frames=used_frames_win | foiled_today_frames,
            )
            if f_pick is not None:
                window_foiled.append(f_pick)
                foiled_today_frames.add(f_pick["frame_id"])
                foiled_budget -= 1

        # 2e) 闲着（当天本人已用过的自动排除，同窗同伴防撞车，不够不硬凑）
        idle_pool = _evaluate_frame_candidates(
            f_list, bot, name, home, ctx, hist,
            night=night, for_together=False, categories={"idle"},
            exclude_items=used_items_win, offered=off_bot,
        )
        idles_chosen: list[dict] = []
        if idle_pool:
            i_fr = idle_pool[0][0]
            rem_items = list(idle_pool[0][2])
            ikind = "night_idle" if night else "idle"
            for _ in range(min(WINDOW_IDLE_PICK, len(rem_items))):
                p_it = _weighted_pick_one(rem_items, rng)
                if p_it is None:
                    break
                idles_chosen.append(_pack_candidate(i_fr, p_it, ikind, ctx, hist))
                used_items_win.add(p_it["id"])
                rem_items = [(x, w) for x, w in rem_items if x["id"] != p_it["id"]]
        per_bot_idles[bot] = idles_chosen

    # 3) 意外事件（仅白天，且近 3 天无 cabin_mishap 时才抽，防重叠）
    accident = ""
    had_accident_today = bool(base_seed.get("accident"))
    if world is not None and not had_accident_today:
        for e in (world.entries(date_text) or ()):
            orig = e.get("origin") if isinstance(e, dict) else None
            if isinstance(orig, dict) and orig.get("kind") == "accident":
                had_accident_today = True
                break
    mishap_ago, _ = _days_info((hist.get("frame_days_all") or {}).get("cabin_mishap"))
    if not night and not had_accident_today and (mishap_ago is None or mishap_ago >= 3):
        if rng.random() < WINDOW_ACCIDENT_CHANCE:
            here_acc = [a for a in ACCIDENTS if _accident_allowed(a, home, ctx)]
            used_acc = _used_history_values(history, date_text, "accident", ACCIDENT_LOOKBACK, world=world)
            fresh_acc = [a for a in here_acc if a not in used_acc] or here_acc
            if fresh_acc:
                accident = rng.choice(fresh_acc)

    return {
        "version": 2,
        "weather": base_seed.get("weather") or "",
        "tone": base_seed.get("tone") or (ctx or {}).get("tone") or "",
        "moods": dict(base_seed.get("moods") or {}),
        "meals": base_seed.get("meals"),
        "frames": per_bot_frames,
        "together": together_cands,
        "idles": per_bot_idles,
        "accident": accident,
        "foiled": window_foiled,
    }


# ---------------------------------------------------------------- 网页概率模拟与详情视图

def pool_outlook(
    frames: list[dict],
    history: dict,
    date_text: str,
    labels: dict,
    sims: int = 240,
    home: str = "",
    ctx: dict | None = None,
    world=None,
    night_ctx: dict | None = None,
    archive: FrameArchive | None = None,
) -> dict:
    """给网页「插曲与框架」页用的实时权重、综合概率、位置进度与今日已发生（全部从世界线现算）。"""
    f_list = frames if frames is not None else default_frames()
    day = datetime.date.fromisoformat(str(date_text)[:10])
    now_dt = (ctx or {}).get("start") if isinstance(ctx, dict) and isinstance(ctx.get("start"), datetime.datetime) else datetime.datetime.combine(day, datetime.time(12, 0))
    day_ctx = ctx
    if night_ctx is None:
        night_ctx = ctx
    hist = scan_world_history(world, f_list, str(date_text), labels=labels, archive=archive, now_dt=now_dt)
    if isinstance(day_ctx, dict):
        day_ctx = dict(day_ctx, _hist=hist)
    if isinstance(night_ctx, dict):
        night_ctx = dict(night_ctx, _hist=hist)

    seed_today = history.get(str(date_text)) if isinstance((history or {}).get(str(date_text)), dict) else {}
    rng = random.Random(f"outlook_v2:{date_text}:{now_dt.strftime('%H')}")
    n_sims = max(1, int(sims))

    frame_hits = {bot: collections.Counter() for bot in labels}
    item_hits = {bot: collections.Counter() for bot in labels}

    day_dt = now_dt.replace(hour=12 if now_dt.hour >= 18 else now_dt.hour)
    night_dt = now_dt.replace(hour=20)
    for _ in range(n_sims):
        w_day = draw_window(
            str(date_text), start=day_dt, labels=labels, frames=f_list,
            seed=seed_today, history=history, world=world, archive=archive,
            ctx=day_ctx, rng=rng, home=home, night=False, allow_foil=False,
        )
        w_night = draw_window(
            str(date_text), start=night_dt, labels=labels, frames=f_list,
            seed=seed_today, history=history, world=world, archive=archive,
            ctx=night_ctx, rng=rng, home=home, night=True, allow_foil=False,
        )
        for w_res in (w_day, w_night):
            for tog in w_res.get("together") or ():
                for bot in labels:
                    frame_hits[bot][tog["frame_id"]] += 1
                    item_hits[bot][tog["item_id"]] += 1
            for bot in labels:
                for row in (w_res.get("frames") or {}).get(bot) or ():
                    frame_hits[bot][row["frame_id"]] += 1
                    item_hits[bot][row["item_id"]] += 1
                for row in (w_res.get("idles") or {}).get(bot) or ():
                    frame_hits[bot][row["frame_id"]] += 1
                    item_hits[bot][row["item_id"]] += 1

    done_items = hist["done_items"]
    f_days_all = hist["frame_days_all"]
    f_days_bot = hist["frame_days_bot"]
    i_days_all = hist["item_days_all"]
    i_days_bot = hist["item_days_bot"]
    f_notes = hist["frame_notes"]
    today_used = hist["today_used"]

    bots_out: dict[str, dict] = {}
    for bot, name in labels.items():
        frame_rows: list[dict] = []
        for fr in f_list:
            fid = fr["id"]
            f_hc = int(fr.get("hard_cool") or 0)
            f_sh = bool(fr.get("shared", True))
            f_dset = f_days_all.get(fid) if f_sh else f_days_bot.get((bot, fid))
            f_ago, f_cnt14 = _days_info(f_dset)
            f_cool, f_hard = _cool_curve(f_ago, f_hc, int(fr.get("full_cool") or 1))
            if f_hc >= 1 and not f_sh:
                f_ago_all, _ = _days_info(f_days_all.get(fid))
                if f_ago_all == 0:
                    f_cool = min(f_cool, 0.0005)
            fatigue = 1.0 / (1.0 + 0.4 * f_cnt14)
            f_base = _base_w(fr.get("w"), name)

            items_view: list[dict] = []
            max_item_boost = 1.0
            for it in fr.get("items") or ():
                iid = it["id"]
                slot = str(it.get("time_slot") or "any")
                use_night = slot in ("night", "late")
                eval_ctx = night_ctx if use_night else day_ctx
                for_tog = it.get("mode") == "together"
                b_w, l_w, gates, notes = _eval_item_gates(
                    fr, it, name, home, eval_ctx, night=use_night, for_together=for_tog
                )
                i_sh = bool(it["shared"]) if it.get("shared") is not None else (True if fr.get("category") != "idle" else f_sh)
                i_dset = i_days_all.get(iid) if i_sh else i_days_bot.get((bot, iid))
                i_ago, _ = _days_info(i_dset)
                i_cool, i_hard = _cool_curve(i_ago, int(it.get("hard_cool") or 0), int(it.get("full_cool") or 1), is_item=True)
                i_fresh = 1.5 if (i_ago is None or i_ago >= FRESH_BONUS_DAYS) else 1.0
                retired = bool(it.get("once") and iid in done_items)
                blocked = ""
                if retired:
                    blocked = "一次性已触发并退休"
                elif gates:
                    blocked = next((m for _c, _k, m in gates if m), "门禁拦截")
                elif i_hard:
                    blocked = f"子项硬冷中（距上次 {i_ago} 天 / 硬冷 {it.get('hard_cool')} 天）"
                if not blocked and b_w > 0:
                    max_item_boost = max(max_item_boost, min(3.0, l_w / b_w))
                items_view.append({
                    "id": iid,
                    "base": round(b_w, 3),
                    "now": round(0.0 if blocked else l_w * i_cool * i_fresh, 3),
                    "cool": round(i_cool, 3),
                    "days": i_ago,
                    "retired": retired,
                    "blocked": blocked,
                    "boost": "；".join(notes),
                    "chance": round(item_hits[bot][iid] / float(n_sims), 4),
                })

            f_fresh = FRESH_BONUS_MULT if (f_ago is None or f_ago >= FRESH_BONUS_DAYS) else 1.0
            if fr.get("category") in ("idle", "mood", "weather"):
                f_fresh = 1.0
            frame_rows.append({
                "id": fid,
                "base": round(f_base, 3),
                "cool": round(f_cool, 3),
                "fatigue": round(fatigue, 3),
                "now": round(0.0 if f_hard else f_base * f_cool * fatigue * f_fresh * max_item_boost, 3),
                "days": f_ago,
                "cnt14": f_cnt14,
                "hard_blocked": f_hard,
                "chance": round(min(1.0, frame_hits[bot][fid] / float(n_sims)), 4),
                "notes": f_notes.get(fid) or [],
                "items": items_view,
            })

        bots_out[bot] = {
            "frames": frame_rows,
            "today": today_used.get(bot) or [],
        }

    return {
        "date": str(date_text),
        "sims": n_sims,
        "bots": bots_out,
        "causal_counts": (day_ctx or {}).get("causal_counts") or {},
        "causal_thresholds": {
            "sea_work_trips": CAUSAL_SEA_WORK_TRIPS,
            "bad_weather_storms": CAUSAL_BAD_WEATHER_STORMS,
            "stove_hours": CAUSAL_STOVE_HOURS,
            "rough_outings": CAUSAL_ROUGH_OUTINGS,
        },
    }


# ---------------------------------------------------------------- 日级天象底色与 SeedLog

def _season(month: int, date_text: str = "", home: str = "") -> str:
    if str(home or "").strip() == "海边小镇" and str(date_text)[:10] >= "2026-11-17" and month == 11:
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    if month in (9, 10, 11):
        return "autumn"
    return "winter"


def _weather(date_text: str, prev_weather: str, rng: random.Random, home: str = "") -> str:
    from . import weather as weather_mod

    if str(date_text)[:10] == "2026-11-17" and str(home or "").strip() == "海边小镇":
        return "北风寒潮南下，一夜间急转成「寒风」"
    try:
        month = int(str(date_text)[5:7])
    except Exception:
        month = 1
    choices = WEATHER_BY_HOME.get(str(home or "").strip(), WEATHER_BY_SEASON)[_season(month, date_text, home)]
    raw_prev = str(prev_weather or "").strip()
    if not raw_prev:
        return rng.choice(choices)
    prev = weather_mod.day_kinds(raw_prev)[0]
    if rng.random() < WEATHER_KEEP:
        return "和昨天差不多（昨天是「%s」），可以有点小起伏" % prev
    pool = [w for w in choices if w not in prev and prev not in w] or list(choices)
    return "昨天是「%s」，今天慢慢转成「%s」（顺着昨天自然变过来，别一下子跳过去）" % (
        prev,
        rng.choice(pool),
    )


def init_day_seed(
    date_text: str,
    labels: dict | None = None,
    history: dict | None = None,
    prev_weather: str = "",
    rng: random.Random | None = None,
    meals_rng: random.Random | None = None,
    home: str = "",
) -> dict:
    """每日 0 点仅初始化天象底色（天气、基调、起床心情、三餐参考）；不预抽插曲。"""
    rng = rng or random.Random()
    history = history or {}
    labels = labels or {}
    prev_day = ""
    try:
        prev_day = (datetime.date.fromisoformat(str(date_text)[:10]) - datetime.timedelta(days=1)).isoformat()
    except Exception:
        pass
    prev_rec = history.get(prev_day) if isinstance(history.get(prev_day), dict) else {}
    prev_tone = str(prev_rec.get("tone") or "")
    tone_pool = [t for t in TONES if t != prev_tone] or list(TONES)
    return {
        "weather": _weather(date_text, prev_weather, rng, home=home),
        "tone": rng.choice(tone_pool),
        "moods": {bot: rng.choice(MOODS) for bot in labels},
        "meals": draw_meals(date_text, history, meals_rng or random.Random(rng.randrange(1 << 63)), home=home),
        "accident": "",
        "foiled": [],
    }


class SeedLog:
    """每日天象与当日 accident/foiled 记录（``daily_seeds.json``；保留历史旧字段不删）。"""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self._cache: tuple[int, dict] | None = None

    def load(self) -> dict:
        if not self.path.exists():
            self._cache = None
            return {}
        version = self.path.stat().st_mtime_ns
        if self._cache is not None and self._cache[0] == version:
            return self._cache[1]
        data = jsonio.load(self.path, {}, strict=True)
        data = data if isinstance(data, dict) else {}
        self._cache = (version, data)
        return data

    def save(self, date_text: str, seed: dict) -> None:
        data = self.load()
        old = data.get(date_text) if isinstance(data.get(date_text), dict) else {}
        record = dict(old)
        record.update(seed)
        record["moods"] = {**(old.get("moods") or {}), **(seed.get("moods") or {})}
        data[date_text] = record
        data = {day: data[day] for day in sorted(data)[-SEED_KEEP_DAYS:]}
        jsonio.save(self.path, data, indent=1)
        self._cache = (self.path.stat().st_mtime_ns, data)

    def record_used(
        self,
        date_text: str,
        written_by_bot: dict,
        frames: list[dict] | None = None,
        foiled: list | None = None,
        archive: FrameArchive | None = None,
    ) -> bool:
        """把本轮真正落盘的 accident/foiled 记入 daily_seeds.json，并将一次性项与维护锚点写进 FrameArchive。"""
        data = self.load()
        cur = data.get(date_text)
        if not isinstance(cur, dict):
            cur = {}
        record = copy.deepcopy(cur)
        changed = False
        f_list = frames if frames is not None else default_frames()
        _f_map, i_map, _ = index_frames(f_list)
        t2i = text_to_item_map(f_list)

        used_foiled_frames: set[tuple[str, str]] = set()
        for bot, entries in (written_by_bot or {}).items():
            for e in entries or ():
                if not isinstance(e, dict):
                    continue
                orig = e.get("origin")
                if not isinstance(orig, dict):
                    continue
                okind = str(orig.get("kind") or "")
                otext = str(orig.get("text") or "").strip()
                fid, iid = _resolve_entry_frame_item(e, t2i)
                if okind == "accident" and otext and not record.get("accident"):
                    record["accident"] = otext
                    changed = True
                elif okind == "foiled" and fid:
                    used_foiled_frames.add((str(bot), fid))
                # 注：30 天内一次性退休与维护锚点一律从真实已结束且未 real_stop 的世界线实时现算，
                # 严禁在预排落盘瞬间提前写死进 frame_archive.json，避免未来段被聊天打断后永久不回滚。

        if foiled:
            f_rows = [x for x in (record.get("foiled") or []) if isinstance(x, dict)]
            seen_fids = {str(x.get("frame_id") or x.get("group") or "") for x in f_rows}
            for f_item in foiled:
                if not isinstance(f_item, dict):
                    continue
                f_bot = str(f_item.get("bot") or "")
                f_fid = str(f_item.get("frame_id") or "")
                if not f_fid or (f_bot, f_fid) not in used_foiled_frames:
                    continue
                if f_fid not in seen_fids:
                    f_rows.append({
                        "bot": f_bot,
                        "frame_id": f_fid,
                        "frame_name": str(f_item.get("frame_name") or ""),
                        "item_id": str(f_item.get("item_id") or ""),
                        "want": str(f_item.get("want") or ""),
                        "why": str(f_item.get("why") or ""),
                    })
                    seen_fids.add(f_fid)
                    changed = True
            record["foiled"] = f_rows

        if changed:
            data[date_text] = record
            data = {day: data[day] for day in sorted(data)[-SEED_KEEP_DAYS:]}
            jsonio.save(self.path, data, indent=1)
            self._cache = (self.path.stat().st_mtime_ns, data)
        return changed
