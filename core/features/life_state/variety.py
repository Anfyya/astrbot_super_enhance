"""世界线 V3 活世界引擎：双层「框架 + 子项」抽签、确定性因果维护与位置进度现算。"""

from __future__ import annotations

import collections, copy, datetime, random, re, threading
from pathlib import Path
from ...common import jsonio
from .frames_data import (
    CABIN_BOUND_WORDS, CATEGORY_LABELS, CAUSAL_LABELS, DEFAULT_FRAMES_RAW, DRAWN_ORIGIN_KINDS,
    FRAME_CATEGORIES, LINK_LABELS, MODE_LABELS, MOOD_STATE_CODES, TIME_SLOT_LABELS,
    TWIST_PEOPLE, V2_ACTION_ORIGIN_KINDS, V2_IDLE_ORIGIN_KINDS, WX_LABELS,
)
from .menu import draw_meals
from .scenarios import get_scenario
from .world import is_event, is_sleep, parse_time, real_stop
from .world_index import _union_hours, get_world_index

WEATHER_BY_SEASON = {"spring": ("晴", "多云", "春雨绵绵", "起风", "阴天", "回暖的大晴天"), "summer": ("晴热", "闷热", "雷阵雨", "午后暴雨", "多云", "傍晚起了凉风"), "autumn": ("秋高气爽的晴天", "多云", "小雨", "清早起雾", "大风降温", "阴天微凉"), "winter": ("晴冷", "阴天", "小雪", "大雪", "寒风", "雨夹雪", "冬日暖阳")}
SEA_WEATHER_BY_SEASON = {"spring": ("晴", "多云", "春雨绵绵", "海上起雾", "起风", "阴天"), "summer": ("晴热", "闷热", "雷阵雨", "午后暴雨", "海上起雾", "傍晚起了凉风"), "autumn": ("秋高气爽的晴天", "多云", "连着下雨", "大风降温", "台风过境，风大雨大", "海上起雾", "阴天微凉"), "winter": ("晴冷", "阴天", "寒风", "海上起雾", "冷雨", "雨夹雪", "小雪", "大雪", "冬日暖阳")}
WEATHER_BY_HOME = {"海边小镇": SEA_WEATHER_BY_SEASON}
TONES = ("悠闲", "忙碌", "外出多", "宅家多", "热闹", "安静", "懒散", "充实紧凑", "随性（想到哪做到哪）", "一心扑在一件事上", "见了很多人", "温馨", "有点折腾", "按部就班")
MOODS = ("元气满满", "懒洋洋的", "有点小得意", "心情很好，看什么都顺眼", "有点闷闷不乐（为一件小事，什么事你定）", "心不在焉、老走神", "好奇心旺盛", "有点怀旧", "干劲十足", "有点小脾气", "想一个人安静待会儿", "兴奋，在期待着什么", "有点犯迷糊", "多愁善感", "特别黏人", "有点害羞", "心血来潮想搞点新花样", "平静满足")
# (意外文本, 限定住处或空, 天气要求或空) — 单一真源派生 ACCIDENTS / ACCIDENT_WHERE / ACCIDENT_WX
_ACCIDENT_SPECS = (
    ("镇上停电了大半天，原本的打算全得改", "穗织", ""),
    ("走着走着迷了路，绕了好大一圈才回来", "", "outdoor_ok"),
    ("捡到一只走失或受伤的小动物，得照顾它、帮它找主人", "", ""),
    ("有样要紧的东西不见了，翻遍了也找不到，最后在意想不到的地方找到", "", ""),
    ("不小心闯了个小祸（弄坏或弄脏了别人的东西），得去道歉、想办法弥补", "", ""),
    ("镇上来了个奇怪的陌生人，惹得大家议论纷纷", "", ""),
    ("被卷进一场邻里小纠纷，帮着劝和", "", ""),
    ("撞见一件让人发毛的怪事（怪声、怪影），最后弄清是虚惊一场", "", ""),
    ("常走的路或桥坏了，只能绕远路，计划全乱", "穗织", ""),
    ("有人急匆匆跑来求助，耽误了大半天", "", ""),
    ("原定的事临时取消，突然空出一大段时间", "", ""),
    ("被人误会了一件事，费了好一番口舌才解释清楚", "", ""),
    ("两人在外面走散了，互相找了好半天", "", "outdoor_ok"),
    ("收到一个意想不到的好消息", "", ""),
    ("在不常去的地方发现一样被人藏起来的东西", "", ""),
    ("住处有东西出了毛病（门锁卡住、水管坏了之类），折腾了半天", "穗织", ""),
    ("船屋有东西出了毛病（舱门卡住、舱板松了之类），折腾了半天", "海边小镇", ""),
    ("风浪骤起或大雾封港，船出不去、原本要去的地方去不成了，计划全乱", "海边小镇", "bad_wx"),
)
ACCIDENTS = tuple(t for t, _, _ in _ACCIDENT_SPECS)
ACCIDENT_WHERE = {t: w for t, w, _ in _ACCIDENT_SPECS if w}
ACCIDENT_WX = {t: wx for t, _, wx in _ACCIDENT_SPECS if wx}

WINDOW_FRAME_PICK, WINDOW_TOGETHER_PICK, WINDOW_IDLE_PICK = 2, 1, 2
WINDOW_ACCIDENT_CHANCE, FOIL_WINDOW_CHANCE, MAX_FOILED_PER_DAY = 0.03, 0.25, 1
ACCIDENT_LOOKBACK, SEED_KEEP_DAYS, WEATHER_KEEP, HISTORY_LOOKBACK_DAYS = 30, 40, 0.5, 30
FRESH_BONUS_DAYS, FRESH_BONUS_MULT, MAX_ITEM_MULTIPLIER = 14, 2.0, 3.0
FRAME_WEIGHT_MAX, FRAME_TEXT_MAX, FRAME_NAME_MAX, FRAME_ID_MAX, ITEM_ID_MAX = 5.0, 120, 24, 40, 60
CAUSAL_SEA_WORK_TRIPS, CAUSAL_BAD_WEATHER_STORMS, CAUSAL_STOVE_HOURS, CAUSAL_ROUGH_OUTINGS = 2, 2, 36.0, 3

_BANISH_POOL_RE = re.compile(r"(?:不许|不准)(?:再)?(?:回|进|靠近|露面)|(?:已被|被)(?:赶出|驱逐)")
_WINTER_COAT_WORDS = ("棉袄", "棉衣", "大衣", "厚衣", "冬衣", "厚外套", "绒衣", "毛衣", "棉袍")
_SEA_PLACE_WORDS = ("水下旧街", "打捞船", "海底隧道", "沉没", "水下", "小潜艇", "旧街水下", "近海", "打捞区", "海湾")
_ROUGH_OUTING_KEYWORDS = ("劈柴", "倒树", "圆木", "柴料场", "废楼", "二三楼", "礁石滩", "小礁岛", "漂流物小湾")
_BAD_WX_EXEMPT = frozenset(("rain", "mid_rain", "heavy_rain", "wind", "strong_wind", "gale", "light_snow", "sleet", "snow", "heavy_snow"))
_WX_SHORT_TAG = {
    "sunny": "晴朗少云", "dry": "无中大雨", "calm": "风平无雾", "dive": "适合下水", "sub": "适合出潜",
    "rain": "小雨", "mid_rain": "中雨", "heavy_rain": "大雨/暴雨", "pre_storm": "暴雨将至前",
    "light_snow": "零星小雪", "sleet": "雨夹雪", "snow": "下雪", "heavy_snow": "大雪/厚雪",
    "light_fog": "薄雾", "heavy_fog": "浓雾", "fog_clear": "雾散转清", "fog": "起雾",
    "wind": "5~6级风", "strong_wind": "6~7级大风", "gale": "狂风", "cold": "天寒", "freeze": "冰点严寒",
    "winter_sun": "冬日暖阳", "hot": "炎热", "hot_sun": "烈日", "hot_muggy": "雷雨前闷热", "after_storm": "风雨刚过放晴",
}
_FOIL_DISCOVER_TEXT = {
    "wx_calm_bad": "到船边一看海面风浪发浑（或起了海雾），不便乘船或下水", "wx_dive_bad": "到船边一看外头风浪偏大或海雾正浓，不便下水",
    "wx_dive_murky": "探身往水里一望，刚下过雨海水还浑着看不清，改天再来", "wx_sub_bad": "到港边一看风浪太大，小潜艇不好出港下潜",
    "wx_sunny_rain": "探头看海面阴云压过来、眼看要落雨", "wx_sunny_cloud": "到甲板一看天色阴沉返潮、没日头晒不透",
    "wx_sunny_wind": "探头见外头风浪太大、不便出去折腾", "wx_dry_rain": "探头见外头落起雨、不便久待",
}

# 声明式气象规则字典：wx -> (predicate(w), fail_code, gate_kind, fail_msg, mult, note)
WX_RULES: dict[str, tuple] = {
    "dry":         (lambda w: w["soon_liquid_rain"] < 2.5, "wx_dry_rain", "discover", "正在下中大雨或将下大雨", 1.0, ""),
    "calm":        (lambda w: w["max_rain"] < 1.0 and w["max_wind"] <= 4 and w["max_fog"] <= 1, "wx_calm_bad", "discover", "风浪或海雾不适下水", 1.0, ""),
    "dive":        (lambda w: w["max_wind"] <= 4 and w["max_fog"] < 2, "wx_dive_bad", "discover", "风浪或海雾不适下水", 1.0, ""),
    "sub":         (lambda w: w["max_wind"] <= 5, "wx_sub_bad", "discover", "风浪过大，小潜艇不便出港", 1.0, ""),
    "rain":        (lambda w: 1.0 <= w["max_liquid_rain"] < 8.0, "wx_need_rain", "hard", "此刻未下小雨/中雨", 1.3, "正逢小雨 ×1.3"),
    "mid_rain":    (lambda w: 2.5 <= w["max_liquid_rain"] < 8.0, "wx_need_mid_rain", "hard", "此刻未下中雨", 1.5, "正逢中雨 ×1.5"),
    "heavy_rain":  (lambda w: w["max_liquid_rain"] >= 8.0, "wx_need_heavy_rain", "hard", "此刻未下大雨/暴雨", 1.8, "暴雨抢险 ×1.8"),
    "pre_storm":   (lambda w: w["soon_liquid_rain"] >= 8.0 and w["max_liquid_rain"] < 2.5, "wx_need_pre_storm", "hard", "此刻并非暴雨将至前", 1.8, "暴雨前抢收 ×1.8"),
    "light_snow":  (lambda w: w["has_snow"] and 0.1 <= w["max_snow_mm"] < 1.2 and w["snow_accum"] < 3.0, "wx_need_light_snow", "hard", "此刻并非零星小雪", 1.3, "正飘小雪 ×1.3"),
    "sleet":       (lambda w: w["has_snow"] and w["min_temp"] >= -0.5, "wx_need_sleet", "hard", "此刻并非近冰点雨夹雪", 1.5, "雨夹雪湿滑 ×1.5"),
    "snow":        (lambda w: w["has_snow"] and (w["max_snow_mm"] >= 0.8 or w["snow_accum"] >= 2.5), "wx_need_snow", "hard", "此刻雪量不足以成薄雪", 1.5, "正逢下雪 ×1.5"),
    "heavy_snow":  (lambda w: w["has_snow"] and (w["max_snow_mm"] >= 2.0 or w["snow_accum"] >= 5.0), "wx_need_heavy_snow", "hard", "此刻未下大雪或积雪未厚", 1.8, "大雪积厚 ×1.8"),
    "light_fog":   (lambda w: w["max_fog"] == 1, "wx_need_light_fog", "hard", "此刻并非薄雾", 1.3, "正逢薄雾 ×1.3"),
    "heavy_fog":   (lambda w: w["max_fog"] >= 2, "wx_need_heavy_fog", "hard", "此刻未起浓雾/大雾", 1.5, "正逢浓雾 ×1.5"),
    "fog_clear":   (lambda w: w["recent_fog"] >= 1 and w["max_fog"] <= 1 and w["max_rain"] < 0.2 and w["is_daytime"], "wx_need_fog_clear", "hard", "此刻并非白天散雾转清窗", 1.5, "雾散转清 ×1.5"),
    "fog":         (lambda w: w["max_fog"] >= 1, "wx_need_fog", "hard", "此刻没起雾", 1.3, "正逢起雾 ×1.3"),
    "wind":        (lambda w: 5 <= w["max_wind"] <= 6, "wx_need_wind", "hard", "此刻并非5~6级有风浪", 1.2, "正起风浪 ×1.2"),
    "strong_wind": (lambda w: 6 <= w["max_wind"] <= 7, "wx_need_strong_wind", "hard", "此刻并非6~7级大风大浪", 1.4, "大风大浪 ×1.4"),
    "gale":        (lambda w: w["max_wind"] >= 8, "wx_need_gale", "hard", "此刻未起狂风/台风", 1.8, "狂风戒备 ×1.8"),
    "cold":        (lambda w: w["min_temp"] <= 3.5, "wx_need_cold", "hard", "此刻未到天寒温度", 1.3, "天寒保暖 ×1.3"),
    "freeze":      (lambda w: w["min_temp"] <= 0.0, "wx_need_freeze", "hard", "此刻未到冰点结冰温度", 1.6, "冰点霜冻 ×1.6"),
    "winter_sun":  (lambda w: w["min_temp"] <= 12.0 and w["avg_cloud"] <= 1.05 and w["soon_rain"] < 0.05 and w["max_wind"] <= 4, "wx_need_winter_sun", "hard", "此刻并非冬日无风暖阳", 1.4, "冬日暖阳 ×1.4"),
    "hot":         (lambda w: w["max_temp"] >= 28.0, "wx_need_hot", "hard", "此刻未到酷暑温度", 1.5, "酷暑消暑 ×1.5"),
    "hot_sun":     (lambda w: w["max_temp"] >= 28.0 and w["avg_cloud"] <= 1.2 and w["soon_rain"] < 0.2, "wx_need_hot_sun", "hard", "此刻并非酷暑烈日暴晒", 1.5, "酷暑烈日 ×1.5"),
    "hot_muggy":   (lambda w: w["max_temp"] >= 26.0 and w["soon_liquid_rain"] >= 2.5 and w["max_liquid_rain"] < 2.5, "wx_need_hot_muggy", "hard", "此刻并非雷阵雨前闷热", 1.7, "雷雨前闷热 ×1.7"),
    "after_storm": (lambda w: bool(w["storm_passed"]) and w["max_rain"] < 0.5 and w["max_wind"] <= 5 and w["avg_cloud"] <= 1.2, "wx_need_after_storm", "hard", "并非明显风雨刚过放晴窗", 1.6, "风雨刚过黄金捡漏 ×1.6"),
}
_SUNNY_CHECKS = ((lambda w: w["soon_rain"] >= 0.05, "wx_sunny_rain", "正在下雨或将下雨"), (lambda w: w["avg_cloud"] > 1.05, "wx_sunny_cloud", "天阴无日头/月色"), (lambda w: w["max_wind"] > 5, "wx_sunny_wind", "风浪偏大"))
_STOVE_BANDS = ((0.0001, 1.6, "严寒围炉 ×1.6"), (6.0001, 1.35, "天寒围炉 ×1.35"))
_CHARCOAL_BANDS = ((250.0, 2.8, "闷炭告急 ×2.8"), (500.0, 1.8, "闷炭偏少 ×1.8"))
_TIN_BANDS = ((25.0, 2.0, "铁盒紧缺 ×2.0"), (50.0, 1.4, "铁盒偏紧 ×1.4"))


# ---------------------------------------------------------------- 基础清洗、索引与存储
def _safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default
def _clean_id(val: str, limit: int) -> str:
    return re.sub(r"[^a-zA-Z0-9_\-]", "_", str(val or "").strip()).strip("_")[:limit]
def _clean_num(val, lo: float, hi: float, label: str, *, as_int: bool = False, default=None):
    if val is None or val == "":
        return default
    try:
        n = int(val) if as_int else float(val)
    except (TypeError, ValueError):
        raise ValueError(f"{label}要填{'整数' if as_int else '数字'}")
    if as_int:
        return max(int(lo), min(int(hi), n))
    if not lo <= n <= hi:
        raise ValueError(f"{label}要在 {lo:g} 到 {hi:g} 之间")
    return round(n, 2 if label == "权重" else 1)
def _clean_people_w(raw) -> dict[str, float]:
    if isinstance(raw, (int, float)):
        return dict.fromkeys(TWIST_PEOPLE, _clean_num(raw, 0.0, FRAME_WEIGHT_MAX, "权重"))
    return {name: _clean_num((raw or {}).get(name, 0.0), 0.0, FRAME_WEIGHT_MAX, "权重") for name in TWIST_PEOPLE} if isinstance(raw, dict) else dict.fromkeys(TWIST_PEOPLE, 0.0)
def default_frames() -> list[dict]:
    return copy.deepcopy(list(DEFAULT_FRAMES_RAW))

def clean_item(raw: dict, fallback_id: str = "") -> dict:
    if not isinstance(raw, dict) or not (text := re.sub(r"\s+", " ", str(raw.get("text") or "")).strip()) or len(text) > FRAME_TEXT_MAX:
        raise ValueError(f"子项格式不对或内容超长（1~{FRAME_TEXT_MAX} 字）")
    iid, w = _clean_id(raw.get("id") or fallback_id, ITEM_ID_MAX), _clean_people_w(raw.get("w"))
    if not iid or not any(w.values()):
        raise ValueError("子项缺少有效 id 或大于 0 的权重")
    wx, link, causal = (str(raw.get(k) or "").strip() for k in ("wx", "link", "causal"))
    for val, tbl, lbl in ((wx, WX_LABELS, "天气"), (link, LINK_LABELS, "联动"), (causal, CAUSAL_LABELS, "因果")):
        if val not in tbl:
            raise ValueError(f"{lbl}条件不支持：{val}")
    once, big, cb = bool(raw.get("once")), bool(raw.get("big")), raw.get("cabin_bound")
    hc = 999 if once else _clean_num(raw.get("hard_cool"), 0, 999, "天数", as_int=True, default=12)
    ms = [raw["mood_states"]] if isinstance(raw.get("mood_states"), str) else list(raw.get("mood_states") or ())
    return {
        "id": iid, "text": text, "w": w, "once": once, "wx": wx, "link": link, "causal": causal,
        "mode": m if (m := str(raw.get("mode") or "solo").strip()) in MODE_LABELS else "solo",
        "time_slot": ts if (ts := str(raw.get("time_slot") or "any").strip()) in TIME_SLOT_LABELS else "any",
        "hard_cool": hc, "full_cool": 999 if once else max(hc, _clean_num(raw.get("full_cool"), 0, 999, "天数", as_int=True, default=24)),
        "outdoor": bool(raw.get("outdoor")), "short": bool(raw.get("short")) and not big, "big": big, "low_tide": bool(raw.get("low_tide")),
        "min_temp": _clean_num(raw.get("min_temp"), -30.0, 45.0, "最低气温"), "min_water": _clean_num(raw.get("min_water"), -5.0, 40.0, "最低水温"),
        "when": re.sub(r"\s+", " ", str(raw.get("when") or "")).strip()[:24],
        "playful": _clean_num(raw.get("playful"), 0, 2, "玩乐度", as_int=True, default=0),
        "cabin_bound": bool(cb) if isinstance(cb, bool) else any(k in text for k in CABIN_BOUND_WORDS),
        "tags": list(dict.fromkeys(str(t).strip() for t in (raw.get("tags") or ()) if str(t).strip())),
        "mood_states": list(dict.fromkeys(str(x).strip() for x in ms if str(x or "").strip() in MOOD_STATE_CODES)),
        "shared": (bool(raw["shared"]) if raw.get("shared") is not None else None),
    }

def clean_frame(raw: dict, *, strict: bool = False) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("框架格式不对")
    fid, name, w = _clean_id(raw.get("id"), FRAME_ID_MAX), re.sub(r"\s+", " ", str(raw.get("name") or "")).strip()[:FRAME_NAME_MAX], _clean_people_w(raw.get("w"))
    if not fid or not name or not any(w.values()):
        raise ValueError("框架缺少有效 id、名称或权重")
    hc, items, seen = _clean_num(raw.get("hard_cool"), 0, 90, "天数", as_int=True, default=2), [], set()
    for idx, it in enumerate(raw.get("items") or ()):
        try:
            ci = clean_item(it, fallback_id=f"{fid}_{idx + 1}")
        except ValueError as exc:
            if strict:
                raise ValueError(f"框架「{name}」子项 {str((it or {}).get('id') or f'#{idx + 1}') if isinstance(it, dict) else f'#{idx + 1}'}：{exc}") from exc
            continue
        if ci["id"] not in seen and not seen.add(ci["id"]):
            items.append(ci)
    cat = str(raw.get("category") or "cabin").strip()
    return {
        "id": fid, "name": name, "category": cat if cat in CATEGORY_LABELS else "cabin",
        "home": re.sub(r"\s+", "", str(raw.get("home") or ""))[:16], "w": w, "hard_cool": hc,
        "full_cool": max(hc, _clean_num(raw.get("full_cool"), 0, 120, "天数", as_int=True, default=10)),
        "shared": bool(raw.get("shared", True)),
        "place_keywords": list(dict.fromkeys(re.sub(r"\s+", "", str(k)) for k in (raw.get("place_keywords") or ()) if str(k).strip())),
        "track_progress": bool(raw.get("track_progress")), "foilable": bool(raw.get("foilable")), "no_quota": bool(raw.get("no_quota")), "items": items,
    }

def normalize_frames(data) -> list[dict]:
    defaults = default_frames()
    if not isinstance(data, dict) or not isinstance(data.get("frames"), list):
        return defaults
    skip_f = {str(x) for x in (data.get("_dismissed_frames") or ()) + (data.get("_seen_frames") or ()) if x}
    skip_i = {str(x) for x in (data.get("_dismissed_items") or ()) + (data.get("_seen_items") or ()) if x}
    out, by_id, seen_i = [], {}, set()
    for row in data["frames"]:
        if (cf := _safe(lambda r=row: clean_frame(r))) and cf["id"] not in by_id:
            cf["items"] = [it for it in cf["items"] if it["id"] not in seen_i and not seen_i.add(it["id"])]
            by_id[cf["id"]] = cf
            out.append(cf)
    for df in defaults:
        if (fid := df["id"]) not in by_id:
            if fid not in skip_f:
                fresh = {**copy.deepcopy(df), "items": [copy.deepcopy(it) for it in df["items"] if it["id"] not in seen_i and not seen_i.add(it["id"])]}
                by_id[fid] = fresh
                out.append(fresh)
        else:
            by_id[fid]["items"].extend(copy.deepcopy(dit) for dit in df["items"] if dit["id"] not in seen_i and dit["id"] not in skip_i and not seen_i.add(dit["id"]))
    return out

def index_frames(frames: list[dict]) -> tuple[dict[str, dict], dict[str, dict], dict[str, dict]]:
    f_map = {fr["id"]: fr for fr in (frames or ()) if isinstance(fr, dict) and fr.get("id")}
    i_map = {it["id"]: it for fr in f_map.values() for it in (fr.get("items") or ()) if isinstance(it, dict) and it.get("id")}
    i2f = {it["id"]: fr for fr in f_map.values() for it in (fr.get("items") or ()) if isinstance(it, dict) and it.get("id")}
    return f_map, i_map, i2f

def text_to_item_map(frames: list[dict]) -> dict[str, tuple[str, str]]:
    return {str(it["text"]).strip(): (str(fr["id"]), str(it["id"])) for fr in (frames or ()) if fr.get("id") for it in (fr.get("items") or ()) if it.get("id") and str(it.get("text") or "").strip()}

def _merge_notes(existing: list | None, incoming: list[dict], limit: int) -> tuple[list[dict], bool]:
    cur = [x for x in (existing or ()) if isinstance(x, dict)]
    seen = {(x.get("date"), x.get("text")) for x in cur}
    added = [one for one in incoming if (sig := (one.get("date"), one.get("text"))) not in seen and not seen.add(sig)]
    cur.extend(added)
    cur.sort(key=lambda x: str(x.get("date") or ""))
    return cur[-limit:], bool(added)

class _MtimeJsonStore:
    def __init__(self, path) -> None:
        self.path, self._cache, self._lock = Path(path), None, threading.RLock()

    def _read_cached(self, parse_fn, fallback_fn, *, copy_out: bool = True):
        with self._lock:
            if not self.path.exists():
                self._cache = None
                return fallback_fn()
            ver = self.path.stat().st_mtime_ns
            if self._cache is None or self._cache[0] != ver:
                self._cache = (ver, parse_fn(self.path))
            return copy.deepcopy(self._cache[1]) if copy_out else self._cache[1]

    def _write_cached(self, payload, cache_val=None) -> None:
        with self._lock:
            jsonio.save(self.path, payload, indent=1)
            self._cache = (self.path.stat().st_mtime_ns, copy.deepcopy(payload if cache_val is None else cache_val))

class FrameStore(_MtimeJsonStore):
    def custom(self) -> bool:
        with self._lock:
            return self.path.exists()

    def load(self) -> list[dict]:
        return self._read_cached(lambda p: _safe(lambda: normalize_frames(jsonio.load(p, {})), default_frames()), default_frames)

    def save(self, frames: list[dict]) -> None:
        with self._lock:
            defs, cleaned = default_frames(), [clean_frame(f, strict=True) for f in frames]
            df, di = {f["id"] for f in defs}, {it["id"] for f in defs for it in f["items"]}
            cf, ci = {f["id"] for f in cleaned}, {it["id"] for f in cleaned for it in f["items"]}
            self._write_cached({"version": 2, "frames": cleaned, "_seen_frames": sorted(df), "_seen_items": sorted(di),
                                "_dismissed_frames": sorted(df - cf), "_dismissed_items": sorted(di - ci)}, cleaned)

    def reset(self) -> None:
        with self._lock:
            self.path.unlink(missing_ok=True)
            self._cache = None

class FrameArchive(_MtimeJsonStore):
    @staticmethod
    def _blank() -> dict:
        return {"version": 1, "done_items": {}, "last_maint_at": {}, "archived_notes": {}, "archived_item_notes": {},
                "archived_days": [], "archived_storm_days": [],
                "archived_causal": {"sea_work_trips": {}, "bad_weather_storms": {}, "stove_hours": {}, "rough_outing_by_bot": {}}}

    def _parse(self, path: Path) -> dict:
        raw, out = jsonio.load(path, {}), self._blank()
        if not isinstance(raw, dict):
            return out
        out.update({k: dict(raw[k]) for k in ("done_items", "last_maint_at") if isinstance(raw.get(k), dict)})
        out.update({k: {str(x): list(v) for x, v in raw[k].items() if isinstance(v, list)} for k in ("archived_notes", "archived_item_notes") if isinstance(raw.get(k), dict)})
        out.update({k: sorted({str(x)[:10] for x in raw[k] if x}) for k in ("archived_days", "archived_storm_days") if isinstance(raw.get(k), list)})
        if isinstance(ac := raw.get("archived_causal"), dict):
            out["archived_causal"].update({ck: copy.deepcopy(ac[ck]) for ck in out["archived_causal"] if isinstance(ac.get(ck), dict)})
        return out

    def load(self) -> dict:
        return self._read_cached(self._parse, self._blank)
    def _mutate(self, fn) -> bool:
        with self._lock:
            data = self.load()
            if not fn(data):
                return False
            self._write_cached(data)
            return True
    def mark_done_item(self, item_id: str, date_text: str, by: str = "", note: str = "") -> bool:
        iid = str(item_id or "").strip()
        return bool(iid) and self._mutate(lambda d: False if iid in d["done_items"] else (d["done_items"].__setitem__(iid, {"date": str(date_text or "")[:10], "by": str(by or ""), "note": str(note or "")[:80]}) or True))
    def unmark_done_item(self, item_id: str) -> bool:
        return self._mutate(lambda d: d["done_items"].pop(str(item_id or "").strip(), None) is not None)
    def mark_maint_done(self, item_id: str, at_text: str) -> bool:
        iid, at = str(item_id or "").strip(), str(at_text or "").strip()[:16]
        return bool(iid and at) and self._mutate(lambda d: False if str(d["last_maint_at"].get(iid) or "") >= at else (d["last_maint_at"].__setitem__(iid, at) or True))
    def add_archived_note(self, frame_id: str, entry: dict, limit: int = 6) -> None:
        if (fid := str(frame_id or "").strip()) and isinstance(entry, dict):
            one = {"date": str(entry.get("date") or "")[:10], "who": str(entry.get("who") or ""), "text": str(entry.get("text") or "")[:80]}
            self._mutate(lambda d: (res := _merge_notes(d["archived_notes"].get(fid), [one], limit))[1] and (d["archived_notes"].__setitem__(fid, res[0]) or True))

    def archive_days(self, world, dates: list[str], frames: list[dict], labels: dict | None = None, weather_of=None, home: str = "") -> int:
        if world is None or not dates:
            return 0
        f_map, i_map, _ = index_frames(frames)
        t2i, lbl = text_to_item_map(frames), labels or {}
        with self._lock:
            data, changed = self.load(), False
            done_days, storm_days, ac = set(data["archived_days"]), set(data["archived_storm_days"]), data["archived_causal"]
            for d_str in sorted({str(d)[:10] for d in dates if d}):
                if weather_of is not None and home and d_str not in storm_days:
                    storm_days.add(d_str)
                    changed = True
                    if _day_had_bad_weather(d_str, weather_of, home):
                        ac["bad_weather_storms"][d_str] = 1
                if d_str in done_days:
                    continue
                done_days.add(d_str)
                changed = True
                if not (entries := [e for e in ((world.entries_ro(d_str) if hasattr(world, "entries_ro") else world.entries(d_str)) or ()) if isinstance(e, dict)]):
                    continue
                for fid, nlist in _extract_day_notes(entries, d_str, frames, t2i, lbl).items():
                    if (f_map.get(fid) or {}).get("track_progress"):
                        data["archived_notes"][fid], a1 = _merge_notes(data["archived_notes"].get(fid), nlist, 6)
                        changed |= a1
                        for one in nlist:
                            if (oiid := str(one.get("item_id") or "").strip()) and "track_skill" in ((i_map.get(oiid) or {}).get("tags") or ()):
                                data["archived_item_notes"][oiid], a2 = _merge_notes(data["archived_item_notes"].get(oiid), [one], 4)
                                changed |= a2
                wood_sp, sea_ev, rough_ev, done_d, maint_d = _scan_day_causal(entries, d_str, i_map, t2i)
                for iid, info in done_d.items():
                    data["done_items"].setdefault(iid, info)
                for mk, end_t in maint_d.items():
                    data["last_maint_at"][mk] = max(str(data["last_maint_at"].get(mk) or ""), end_t)
                if (st_h := _union_hours(wood_sp)) > 0:
                    ac["stove_hours"][d_str] = round(st_h, 2)
                if (trips := _count_trips_by_day(sea_ev).get("", 0)) > 0:
                    ac["sea_work_trips"][d_str] = trips
                for b_id, cnt in _count_trips_by_day(rough_ev).items():
                    if cnt > 0:
                        ac["rough_outing_by_bot"].setdefault(b_id, {})[d_str] = cnt
            if changed:
                data["archived_days"], data["archived_storm_days"] = sorted(done_days), sorted(storm_days)
                self._write_cached(data)
            return int(changed)


# ---------------------------------------------------------------- 世界线单次扫盘 + WorldIndex
def _resolve_entry_frame_item(entry: dict, t2i: dict[str, tuple[str, str]]) -> tuple[str, str]:
    if not isinstance(orig := entry.get("origin"), dict):
        return "", ""
    fid, iid = str(orig.get("frame") or "").strip(), str(orig.get("item") or "").strip()
    if fid and iid:
        return fid, iid
    return t2i[txt] if (txt := str(orig.get("text") or "").strip()) and txt in t2i else (fid, iid)

def _match_place_frame(place_text: str, frames: list[dict]) -> str:
    return next((str(fr["id"]) for fr in (frames or ()) if any(kw and kw in plc for kw in (fr.get("place_keywords") or ()))), "") if (plc := str(place_text or "").strip()) else ""

def _format_entry_snippet(entry: dict, tail_entry: dict | None = None) -> str:
    doing, res = re.sub(r"\s+", " ", str(entry.get("doing") or "")).strip(), re.sub(r"\s+", " ", str((tail_entry or entry).get("result") or "")).strip()
    if not doing or not res or res in doing or doing in res:
        out = res if len(res) >= len(doing) else doing
    elif len(res) <= 10 and any(w in res for w in ("回船屋", "回舱", "回去", "收好")):
        out = doing
    else:
        out = f"{doing} → {res}"
    return out if len(out) <= 60 else out[:59] + "…"

def _is_sea_work_entry(e: dict, i_map: dict, t2i: dict) -> bool:
    if str(e.get("who") or "") == "master" or is_event(e) or real_stop(e):
        return False
    _, iid = _resolve_entry_frame_item(e, t2i)
    if iid in i_map and "sea_work" in (i_map[iid].get("tags") or ()):
        return True
    plc, doing = str(e.get("place") or ""), str(e.get("doing") or "")
    return not ("收购站" in plc or ("卖" in doing and "下水" not in doing and "潜" not in doing)) and any(w in plc for w in _SEA_PLACE_WORDS) and any(k in doing for k in ("潜", "下水", "打捞", "拉网", "摸回", "扫透", "出船"))

def _is_rough_outing_entry(e: dict, i_map: dict, t2i: dict) -> bool:
    if str(e.get("who") or "") == "master" or is_event(e) or real_stop(e) or not any(w in str(e.get("outfit") or "") for w in _WINTER_COAT_WORDS):
        return False
    _, iid = _resolve_entry_frame_item(e, t2i)
    if iid in i_map and "rough_outing" in (i_map[iid].get("tags") or ()):
        return True
    plc, doing = str(e.get("place") or ""), str(e.get("doing") or "")
    return any(k in plc or k in doing for k in _ROUGH_OUTING_KEYWORDS)

def _scan_day_causal(entries: list[dict], d_str: str, i_map: dict, t2i: dict):
    wood_sp, sea_ev, rough_ev, done_d, maint_d = [], [], [], {}, {}
    for e in entries:
        who = str(e.get("who") or "")
        if who == "master" or is_event(e) or real_stop(e):
            continue
        st, en = parse_time(e.get("start")), parse_time(e.get("end"))
        if str(e.get("stove") or "").strip() == "wood" and st and en and en > st and st.date().isoformat() == d_str:
            wood_sp.append((st, min(en, datetime.datetime.combine(st.date() + datetime.timedelta(days=1), datetime.time.min))))
        if st and _is_sea_work_entry(e, i_map, t2i):
            sea_ev.append(("", st, en or st))
        if st and _is_rough_outing_entry(e, i_map, t2i):
            rough_ev.append((who, st, en or st))
        if it := i_map.get(_resolve_entry_frame_item(e, t2i)[1]):
            iid = it["id"]
            if it.get("once"):
                done_d.setdefault(iid, {"date": d_str, "by": who, "note": _format_entry_snippet(e)[:80]})
            if it.get("causal") and (end_t := str(e.get("end") or e.get("start") or "")[:16]):
                for key in (iid, f"{iid}::{who.strip()}" if who.strip() else ""):
                    if key and end_t > maint_d.get(key, ""):
                        maint_d[key] = end_t
    return wood_sp, sea_ev, rough_ev, done_d, maint_d

def _count_trips_by_day(events: list[tuple[str, datetime.datetime, datetime.datetime]], *, after_dt=None, after_by_key=None) -> dict[str, int]:
    has_per, by_day, counts = (isinstance(after_by_key, dict) and bool(after_by_key)), collections.defaultdict(list), collections.Counter()
    for key, st, en in events:
        if (anc := after_by_key.get(key) if has_per else after_dt) is None or en > anc:
            by_day[st.date()].append((key, st, en))
    for rows in by_day.values():
        seen: dict[str, datetime.datetime] = {}
        for key, st, en in sorted(rows, key=lambda x: x[1]):
            if (prev := seen.get(key)) is None or (st - prev).total_seconds() > 10800:
                counts[key] += 1
            seen[key] = max(en, prev or st)
    return dict(counts)

def _extract_day_notes(entries: list[dict], date_text: str, frames: list[dict], t2i: dict, labels: dict, now_dt=None) -> dict[str, list[dict]]:
    now_flat = now_dt.replace(tzinfo=None) if now_dt is not None else None
    is_today, by_bot, raw_recs = (now_flat is not None and date_text == now_flat.strftime("%Y-%m-%d")), collections.defaultdict(list), []
    for e in entries:
        who = str(e.get("who") or "")
        if who == "master" or is_event(e) or real_stop(e) or e.get("sleep") or e.get("idle"):
            continue
        if is_today and now_flat and (((st := parse_time(e.get("start"))) and st > now_flat) or ((en := parse_time(e.get("end"))) and en > now_flat)):
            continue
        by_bot[who].append(e)
    hm = lambda s: _safe(lambda: int(s[11:13]) * 60 + int(s[14:16])) if (len(s := str(s or "").strip()) >= 16 and s[:10] == date_text) else None
    for bot, lst in by_bot.items():
        lst.sort(key=lambda x: str(x.get("start") or ""))
        w_lbl = str(labels.get(bot) or bot)
        for idx, e in enumerate(lst):
            if str((e.get("origin") or {}).get("kind") or "") == "routine":
                continue
            fid, iid = _resolve_entry_frame_item(e, t2i)
            if not (fid := fid or _match_place_frame(e.get("place"), frames)):
                continue
            tail, cur_plc = None, str(e.get("place") or "")
            for nxt in lst[idx + 1:]:
                n_fid = _match_place_frame(nxt.get("place"), frames)
                if str((nxt.get("origin") or {}).get("kind") or "") != "continue" or (n_fid and n_fid != fid) or (not n_fid and cur_plc and str(nxt.get("place") or "") != cur_plc):
                    break
                tail = nxt
            if snippet := _format_entry_snippet(e, tail):
                st_m = hm(e.get("start")) or 0
                raw_recs.append((fid, iid, st_m, hm((tail or e).get("end")) or (st_m + 30), w_lbl, snippet))
    grouped: dict[str, list[dict]] = collections.defaultdict(list)
    for fid, iid, st_m, en_m, w_lbl, snippet in sorted(raw_recs, key=lambda x: x[2]):
        if (hit := next((p for p in grouped[fid] if st_m <= p["_en"] + 15 and en_m >= p["_st"] - 15), None)) is not None:
            if w_lbl not in hit["_whos"]:
                hit["_whos"].append(w_lbl)
            hit.update({"text": snippet if len(snippet) > len(hit["text"]) else hit["text"], "item_id": hit.get("item_id") or iid, "_st": min(hit["_st"], st_m), "_en": max(hit["_en"], en_m)})
        else:
            grouped[fid].append({"date": date_text, "_whos": [w_lbl], "item_id": iid, "text": snippet, "_st": st_m, "_en": en_m})
    return {fid: [{"date": r["date"], "who": "、".join(r["_whos"]), "item_id": r.get("item_id") or "", "text": r["text"]} for r in rows] for fid, rows in grouped.items()}

def _is_bad_hour(h: dict) -> bool:
    return int(h.get("wind") or 0) >= 7 or float(h.get("rain") or 0.0) >= (2.0 if h.get("snow") else 2.5)
def _day_had_bad_weather(date_text: str, weather_of, home: str) -> bool:
    from . import weather as wm
    wtxt = weather_of(datetime.date.fromisoformat(date_text)) if callable(weather_of) else str(weather_of or "")
    return bool(_safe(lambda: any(_is_bad_hour(h) for h in wm.day_hours(date_text, wtxt, home)), False))

def _count_bad_weather_storms(flat_now: datetime.datetime, after_dt, weather_of, home: str, archived_storms: dict | None = None) -> int:
    if weather_of is None:
        return 0
    from . import weather as wm
    today = flat_now.date()
    start_day = max(today - datetime.timedelta(days=HISTORY_LOOKBACK_DAYS), after_dt.date()) if after_dt else (today - datetime.timedelta(days=HISTORY_LOOKBACK_DAYS))
    after_s, cut_s = (after_dt.date().isoformat() if after_dt else ""), start_day.isoformat()
    storms = sum(int(c or 0) for d_s, c in (archived_storms or {}).items() if d_s < cut_s and (not after_s or d_s > after_s))
    bad_hours, cur = [], start_day
    while cur <= today:
        wtxt = weather_of(cur) if callable(weather_of) else str(weather_of or "")
        for hr, h in enumerate(_safe(lambda d=cur, w=wtxt: wm.day_hours(d.isoformat(), w, home), ()) or ()):
            if (dt := datetime.datetime(cur.year, cur.month, cur.day, hr)) > flat_now:
                break
            if (after_dt is None or dt > after_dt) and _is_bad_hour(h):
                bad_hours.append(dt)
        cur += datetime.timedelta(days=1)
    return storms + (1 + sum(1 for a, b in zip(bad_hours, bad_hours[1:]) if (b - a).total_seconds() >= 43200) if bad_hours else 0)

def _day_morning_sleep_starts(day_entries: list[dict]) -> tuple[dict[str, datetime.datetime], datetime.datetime | None]:
    by_who, earliest = {}, None
    for row in day_entries:
        w = str(row.get("who") or "")
        if w == "master" or is_event(row) or real_stop(row) or not (row.get("sleep") or str(row.get("state") or "") == "睡觉"):
            continue
        s_t, e_t = parse_time(row.get("start")), parse_time(row.get("end"))
        if s_t and s_t.hour < 9 and (e_t is None or (e_t - s_t).total_seconds() >= 7200):
            by_who[w] = min(s_t, by_who[w]) if w in by_who else s_t
            earliest = min(s_t, earliest) if earliest else s_t
    return by_who, earliest

def scan_world_history(
    world, frames: list[dict], date_text: str, labels: dict | None = None, archive: FrameArchive | None = None,
    lookback_days: int = HISTORY_LOOKBACK_DAYS, now_dt: datetime.datetime | None = None, weather_of=None, home: str = "",
) -> dict:
    """单次扫描近 30 天世界线，产出冷却、进度、维护锚点与出海/粗活事件流（供 build_live_context 复用）。"""
    f_map, i_map, _ = index_frames(frames)
    t2i, lbl = text_to_item_map(frames), labels or {}
    arc_data = archive.load() if archive is not None else FrameArchive._blank()
    today = _safe(lambda: datetime.date.fromisoformat(str(date_text)[:10]), datetime.date.today())
    if world is not None and archive is not None and getattr(world, "root", None) is not None and (w_dir := Path(world.root) / "world").exists():
        cut_s, already, storm_done = (today - datetime.timedelta(days=lookback_days)).isoformat(), set(arc_data["archived_days"]), set(arc_data["archived_storm_days"])
        want_storm = weather_of is not None and bool(home)
        if older := [p.stem for p in sorted(w_dir.glob("*.json")) if len(p.stem) == 10 and p.stem < cut_s and (p.stem not in already or (want_storm and p.stem not in storm_done))]:
            _safe(lambda: archive.archive_days(world, older, frames, labels=lbl, weather_of=weather_of, home=home))
            arc_data = archive.load()

    f_all, f_bot, i_all, i_bot = (collections.defaultdict(set) for _ in range(4))
    f_notes, i_notes, today_used = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    maint_at = {m: dt for m, s in (arc_data.get("last_maint_at") or {}).items() if (dt := parse_time(s)) is not None}
    seen_today, done_items, sea_events, rough_events, scanned_days = set(), set(arc_data["done_items"].keys()), [], [], set()
    for fid, nl in (arc_data.get("archived_notes") or {}).items():
        for one in nl:
            if isinstance(one, dict) and one.get("text"):
                f_notes[fid].append(dict(one))
                if one.get("item_id"):
                    i_notes[str(one["item_id"])].append(dict(one))
    for iid_a, nl in (arc_data.get("archived_item_notes") or {}).items():
        i_notes[iid_a].extend(dict(one) for one in nl if isinstance(one, dict) and one.get("text"))

    now_flat, now_shift = (now_dt.replace(tzinfo=None) if now_dt is not None else None), 0
    read_entries = (world.entries_ro if hasattr(world, "entries_ro") else world.entries) if world is not None else None
    if world is not None and now_flat is not None and now_flat.hour < 9:
        _, now_e = _day_morning_sleep_starts([e for e in (read_entries(today.isoformat()) or ()) if isinstance(e, dict)])
        now_shift = int(now_flat < now_e) if now_e is not None else int(now_flat.hour < 5)

    for back in range(lookback_days, -1, -1) if world is not None else ():
        d_str = (today - datetime.timedelta(days=back)).isoformat()
        if not (entries := [e for e in (read_entries(d_str) or ()) if isinstance(e, dict)]):
            continue
        scanned_days.add(d_str)
        sleep_who, sleep_e = _day_morning_sleep_starts(entries)
        for fid, rows in _extract_day_notes(entries, d_str, frames, t2i, lbl, now_dt=now_flat if back == 0 else None).items():
            f_notes[fid].extend(rows)
            for r in rows:
                if r.get("item_id"):
                    i_notes[r["item_id"]].append(r)
        fin_entries = entries if (back > 0 or now_flat is None) else [
            e for e in entries if ((st := parse_time(e.get("start"))) is None or st <= now_flat) and ((en := parse_time(e.get("end")) or st) is None or en <= now_flat)
        ]
        _, sea_ev, rough_ev, done_d, maint_d = _scan_day_causal(fin_entries, d_str, i_map, t2i)
        sea_events.extend(sea_ev); rough_events.extend(rough_ev); done_items.update(done_d)
        for mk, end_s in maint_d.items():
            if (dt := parse_time(end_s)) is not None and (mk not in maint_at or dt > maint_at[mk]):
                maint_at[mk] = dt
        for e in entries:
            who = str(e.get("who") or "")
            if who == "master" or is_event(e) or real_stop(e):
                continue
            st_t = parse_time(e.get("start"))
            if now_flat is not None and back == 0 and st_t is not None and st_t > now_flat:
                continue
            e_shift = int(st_t < s_s) if (st_t and st_t.hour < 9 and (s_s := sleep_who.get(who) or sleep_e)) else int(bool(st_t and st_t.hour < 5))
            eff_back = max(0, (back + e_shift) - now_shift)
            orig = e.get("origin") if isinstance(e.get("origin"), dict) else {}
            okind = str(orig.get("kind") or "")
            fid, iid = _resolve_entry_frame_item(e, t2i)
            if not fid and okind not in ("routine", "sleep") and not e.get("sleep") and not e.get("idle"):
                fid = _match_place_frame(e.get("place"), frames)
            people = (who, *(str(p) for p in (e.get("with") or ()) if p and p != "master"))
            for key, ad, bd in ((fid, f_all, f_bot), (iid, i_all, i_bot)):
                if key:
                    ad[key].add(eff_back)
                    for p in people:
                        bd[(p, key)].add(eff_back)
            if eff_back == 0 and (fid or iid) and okind in DRAWN_ORIGIN_KINDS and (tk := (who, fid, iid or str(orig.get("text") or ""))) not in seen_today and not seen_today.add(tk):
                today_used[who].append({
                    "frame_id": fid, "frame_name": (f_map.get(fid) or {}).get("name") or fid, "item_id": iid,
                    "text": (i_map.get(iid) or {}).get("text") or str(orig.get("text") or ""), "kind": okind,
                    "night": bool(st_t is not None and (st_t.hour >= 18 or st_t.hour < 5)),
                })

    return {
        "frame_days_all": f_all, "frame_days_bot": f_bot, "item_days_all": i_all, "item_days_bot": i_bot,
        "frame_notes": {k: _merge_notes([], v, 6)[0] for k, v in f_notes.items()}, "item_notes": {k: _merge_notes([], v, 6)[0] for k, v in i_notes.items()},
        "maint_last_at": maint_at, "done_items": done_items, "today_used": dict(today_used),
        "archive_data": arc_data, "sea_events": sea_events, "rough_events": rough_events, "scanned_disk_days": scanned_days,
    }

_CHAT_PROG_CACHE: collections.OrderedDict = collections.OrderedDict()
_CHAT_PROG_LOCK = threading.Lock()

def chat_progress_summary(world, frames: list[dict], date_text: str, labels: dict | None = None, archive: FrameArchive | None = None, max_lines: int = 10, now_dt=None) -> str:
    now_flat = now_dt.replace(tzinfo=None) if now_dt is not None else None
    read_e = (world.entries_ro if hasattr(world, "entries_ro") else world.entries) if world is not None else None
    today_done = sum(1 for e in ((read_e(str(date_text)[:10]) or ()) if (read_e and now_flat) else ()) if isinstance(e, dict) and (en := parse_time(e.get("end")) or parse_time(e.get("start"))) and en <= now_flat)
    f_sig = tuple((str(fr.get("id") or ""), str(fr.get("name") or ""), str(fr.get("category") or ""), bool(fr.get("track_progress")), tuple(str(it.get("id") or "") for it in (fr.get("items") or ()) if isinstance(it, dict) and "track_skill" in (it.get("tags") or ()))) for fr in (frames or ()) if isinstance(fr, dict))
    ckey = (id(world), world.revision() if (world and hasattr(world, "revision")) else 0, _safe(lambda: archive.path.stat().st_mtime_ns if (archive and archive.path.exists()) else 0, 0), str(date_text)[:10], today_done, int(max_lines), f_sig)
    if world is not None:
        with _CHAT_PROG_LOCK:
            if ckey in _CHAT_PROG_CACHE:
                _CHAT_PROG_CACHE.move_to_end(ckey)
                return _CHAT_PROG_CACHE[ckey]
    hist = scan_world_history(world, frames, date_text, labels=labels, archive=archive, now_dt=now_dt)
    fmt = lambda fr_nm, last: (dt_s := str(last.get("date") or ""), f"- {fr_nm}：{dt_s[5:]} {last.get('who') or ''}，{str(last.get('text') or '')[:44]}")
    place_rows, skill_by_fr = [], collections.defaultdict(list)
    for fr in (f for f in (frames or ()) if f.get("track_progress")):
        if fr.get("category") == "place":
            if rows := hist["frame_notes"].get(fr["id"]):
                place_rows.append(fmt(fr["name"], rows[-1]))
        else:
            for it in fr.get("items") or ():
                if "track_skill" in (it.get("tags") or ()) and (rows := hist["item_notes"].get(it["id"])):
                    skill_by_fr[fr["id"]].append(fmt(fr["name"], rows[-1]))
    place_rows.sort(key=lambda x: x[0], reverse=True)
    for lst in skill_by_fr.values():
        lst.sort(key=lambda x: x[0], reverse=True)
    ordered, skill_rows, pos = sorted(skill_by_fr, key=lambda k: skill_by_fr[k][0][0], reverse=True), [], 0
    while batch := [skill_by_fr[k][pos] for k in ordered if pos < len(skill_by_fr[k])]:
        skill_rows.extend(batch)
        pos += 1
    sq = min(len(skill_rows), max(1, max_lines * 4 // 10))
    pq = min(len(place_rows), max_lines - sq)
    rem = max(0, max_lines - pq - sq)
    add_s = min(rem, max(0, len(skill_rows) - sq))
    lines = [r for _, r in place_rows[:pq + min(rem - add_s, max(0, len(place_rows) - pq))]] + [r for _, r in skill_rows[:sq + add_s]]
    result = ("【各地点与手艺近况】（去过的地方与学过的手艺最新进展，主人问起可直接对上号）\n" + "\n".join(lines[:max_lines])) if lines else ""
    if world is not None:
        with _CHAT_PROG_LOCK:
            _CHAT_PROG_CACHE[ckey] = result
            while len(_CHAT_PROG_CACHE) > 24:
                _CHAT_PROG_CACHE.popitem(last=False)
    return result

# ---------------------------------------------------------------- 实时上下文（WorldIndex + 零二次扫盘）
def _hours_with_dt(start: datetime.datetime, end: datetime.datetime, weather_of, home: str) -> list[tuple[datetime.datetime, dict]]:
    from . import weather as wm
    fa, fb = start.replace(tzinfo=None), max(end.replace(tzinfo=None), start.replace(tzinfo=None) + datetime.timedelta(hours=1))
    cur, out, cache = fa.replace(minute=0, second=0, microsecond=0), [], {}
    while cur < fb or not out:
        if (d_str := cur.date().isoformat()) not in cache:
            cache[d_str] = wm.day_hours(d_str, weather_of(cur.date()) if callable(weather_of) else str(weather_of or "多云"), home)
        out.append((cur, cache[d_str][cur.hour]))
        cur += datetime.timedelta(hours=1)
    return out

def _summarize_wx_slice(win_h: list[dict], past_h: list[dict], ahead_h: list[dict], recent4_h: list[dict], hour_num: int) -> dict:
    snow_mm = [float(h.get("rain") or 0.0) for h in win_h if h.get("snow")]
    temps = [float(h["temp"]) if h.get("temp") is not None else 18.0 for h in win_h]
    return {
        "has_weather": True,
        "max_rain": max(float(h.get("rain") or 0.0) for h in win_h), "soon_rain": max(float(h.get("rain") or 0.0) for h in ahead_h),
        "max_liquid_rain": max((float(h.get("rain") or 0.0) for h in win_h if not h.get("snow")), default=0.0),
        "soon_liquid_rain": max((float(h.get("rain") or 0.0) for h in ahead_h if not h.get("snow")), default=0.0),
        "has_snow": any(bool(h.get("snow")) for h in win_h), "max_snow_mm": max(snow_mm, default=0.0),
        "snow_accum": round(sum(float(h.get("rain") or 0.0) for h in past_h if h.get("snow")) + sum(snow_mm), 2),
        "max_wind": max(int(h.get("wind") or 0) for h in win_h), "max_fog": max(int(h.get("fog") or 0) for h in win_h),
        "recent_fog": max((int(h.get("fog") or 0) for h in recent4_h), default=0),
        "avg_cloud": sum(float(h.get("cloud") or 0.0) for h in win_h) / max(1, len(win_h)),
        "min_temp": min(temps), "max_temp": max(temps), "is_morning": 5 <= hour_num <= 10, "is_daytime": 6 <= hour_num <= 17,
        "rained_recently": any(float(h.get("rain") or 0.0) >= 0.5 for h in past_h),
        "storm_passed": any((float(h.get("rain") or 0.0) >= 8.0 and not h.get("snow")) or int(h.get("wind") or 0) >= 7 for h in past_h) or sum(1 for h in past_h if float(h.get("rain") or 0.0) >= 2.5 and not h.get("snow")) >= 3,
    }

def _collect_inventory_ctx(store, shelf, flat_start: datetime.datetime, home: str, weather_of, world, labels) -> dict:
    from . import things as tm, weathering
    shelf = shelf if shelf is not None else store.here(store.view(flat_start), flat_start)
    charcoal_g = wood_kg = hardwood_kg = kindling_kg = 0.0
    staples = dict.fromkeys(("oil_ml", "salt_g", "sugar_g", "vinegar_ml", "soy_ml"), 0.0)
    flags = dict.fromkeys(("has_unsplit_wood", "has_egg_or_root", "has_wet_laundry", "has_winter_coat", "has_thick_quilt", "has_own_net", "has_wood_stove_item", "outdoor_metal_rusted"), False)
    counts = dict.fromkeys(("scrap_stock", "sealed_loot_count", "spoiled_food_count", "cabin_item_count"), 0)
    coats_by_p, day_fn, home_fn = {}, (weather_of or (lambda _d: "多云")), (world.home_at if world is not None else (lambda _m: home))
    fire_fn = store._fire_lit_fn(flat_start) if hasattr(store, "_fire_lit_fn") else None
    id_to_name = {"napcat": "丛雨", "napcat2": "亚托莉", **({str(k): str(v) for k, v in labels.items() if k and v} if isinstance(labels, dict) else {})}
    for item in store._local_items(shelf.values(), flat_start):
        if tm.is_ended(item) is not None:
            continue
        nm, kd, cat = str(item.get("name") or ""), str(item.get("kind") or ""), tm.cat_of(item)
        if cat == tm.CAT_ITEM:
            flags["has_own_net"] |= ("渔网" in nm or "网兜" in nm)
            flags["has_wood_stove_item"] |= ("柴炉" in nm)
            counts["sealed_loot_count"] += int(bool(tm.is_sealed(item)))
            counts["scrap_stock"] += int(bool(tm.is_scrap(item) and ((sc := tm.stock(item)) is None or float(sc.get("left") or 0.0) > 0)))
            counts["cabin_item_count"] += int(not tm.is_charcoal(item) and not weathering.fuel_item(item) and "身上" not in str(((item.get("stages") or [{}])[-1]).get("place") or ""))
            flags["outdoor_metal_rusted"] |= (any(w in nm for w in ("打捞", "滑轮", "撬棍", "工具", "铁钩")) and not tm.is_scrap(item) and "锈" in str(item.get("_weather") or ""))
        if tm.is_charcoal(item):
            charcoal_g += float((tm.measure(item) or {}).get("left") or 0.0)
            continue
        if weathering.usable_stove_wood(item, flat_start, day_fn, home_fn, fire_lit_fn=fire_fn):
            qty = float(st_i.get("left") or 0.0) if (st_i := tm.stock(item)) is not None else 8.0
            wood_kg += qty
            hardwood_kg, kindling_kg = (hardwood_kg + qty, kindling_kg) if weathering.is_charcoal_wood(item, flat_start) else (hardwood_kg, kindling_kg + qty)
            continue
        if cat == tm.CAT_ITEM and (weathering.fuel_item(item) or kd in ("燃柴", "薪柴", "漂流木料")):
            flags["has_unsplit_wood"] |= (weathering.wood_fuel_meta(item, flat_start).get("tier") == "unsplit_log")
        if cat == tm.CAT_FOOD:
            counts["spoiled_food_count"] += int(bool(_safe(lambda it=item: store.profile(it, flat_start, shelf)["fresh"]["level"] == "坏了", False)))
            left_v = float((tm.measure(item) or {}).get("left") or 0.0)
            if sk := next((k for fn_n, k in (("_is_edible_oil", "oil_ml"), ("_is_salt_staple", "salt_g"), ("_is_sugar_staple", "sugar_g"), ("_is_vinegar_staple", "vinegar_ml"), ("_is_soy_staple", "soy_ml")) if getattr(store, fn_n)(item)), ""):
                staples[sk] += left_v
            flags["has_egg_or_root"] |= (kd == "禽蛋类" or any(w in nm for w in ("鸡蛋", "鸭蛋", "姜", "生姜", "番薯", "地瓜", "萝卜")))
        else:
            if kd in _WINTER_COAT_WORDS or any(w in nm for w in _WINTER_COAT_WORDS):
                raw_o = str(store.owner_of(item) if hasattr(store, "owner_of") else (item.get("owner") or "")).strip()
                if (own := id_to_name.get(raw_o, raw_o)) not in ("master", "主人"):
                    flags["has_winter_coat"] = True
                    coats_by_p.update({p: True for p in ([own] if own in TWIST_PEOPLE else ([p for p in TWIST_PEOPLE if p in nm] or (list(TWIST_PEOPLE) if own in ("", "共用") else [])))})
            flags["has_thick_quilt"] |= (kd in ("棉被", "厚被") or any(w in nm for w in ("棉被", "厚被", "厚棉被")))
            st_txt = str(((item.get("stages") or [{}])[-1]).get("state") or "") + str(item.get("_weather") or "")
            flags["has_wet_laundry"] |= (("衣" in nm or "衣" in kd) and any(w in st_txt for w in ("湿", "潮", "晾", "未干")))
    wsum = store.water_summary(shelf, flat_start) if hasattr(store, "water_summary") else {}
    return {
        "has_inventory": True, "charcoal_g": charcoal_g, "wood_kg": round(wood_kg, 2), "hardwood_kg": round(hardwood_kg, 2), "kindling_kg": round(kindling_kg, 2),
        **staples, "low_oil": staples["oil_ml"] <= 40.0, "low_salt": staples["salt_g"] <= 30.0, "low_vinegar": staples["vinegar_ml"] <= 50.0,
        **flags, "has_winter_gear": flags["has_winter_coat"] and flags["has_thick_quilt"], **counts,
        "has_winter_coat_by_person": coats_by_p, "has_water_room": (float(wsum.get("has_room_l") or 0.0) >= 5.0) if wsum.get("vessels") else True,
    }

def _build_wx_ctx(flat_start: datetime.datetime, flat_end: datetime.datetime, weather_of, home_s: str, has_tide: bool = False) -> dict:
    from . import tide as tm
    full_s, full_e = flat_start - datetime.timedelta(hours=24), flat_end + datetime.timedelta(hours=2)
    all_p = _hours_with_dt(full_s, full_e, weather_of, home_s)
    win_p = [(dt, h) for dt, h in all_p if dt + datetime.timedelta(hours=1) > flat_start and dt < flat_end] or _hours_with_dt(flat_start, flat_end, weather_of, home_s)
    h_ctxs = [
        {"dt": sa, "end_dt": sb, "hour": h_dt.hour, "has_tide": has_tide,
         "has_low_tide": bool(_safe(lambda a=sa, b=sb: tm.has_low_tide_in_window(a, b, home_s), False)) if has_tide else False,
         **_summarize_wx_slice([h], [ph for pdt, ph in all_p if h_dt - datetime.timedelta(hours=24) <= pdt < h_dt],
                               [ph for pdt, ph in all_p if h_dt <= pdt < h_dt + datetime.timedelta(hours=3)] or [h],
                               [ph for pdt, ph in all_p if h_dt - datetime.timedelta(hours=4) <= pdt < h_dt], h_dt.hour)}
        for h_dt, h in win_p if (sb := min(flat_end, h_dt + datetime.timedelta(hours=1))) > (sa := max(flat_start, h_dt))
    ]
    fs_hr, win_h = flat_start.replace(minute=0, second=0, microsecond=0), [h for _, h in win_p]
    return {
        **_summarize_wx_slice(win_h, [h for dt, h in all_p if full_s <= dt < fs_hr],
                              [h for dt, h in all_p if dt + datetime.timedelta(hours=1) > flat_start and dt < full_e] or win_h,
                              [h for dt, h in all_p if (flat_start - datetime.timedelta(hours=4)).replace(minute=0, second=0, microsecond=0) <= dt < fs_hr], flat_start.hour),
        "win_hour_ctxs": h_ctxs,
    }

def build_live_context(
    *, start: datetime.datetime, end: datetime.datetime | None = None, home: str = "", weather_of=None,
    tone: str = "", world=None, store=None, shelf=None, money=None, companion=None,
    labels: dict | None = None, frames: list[dict] | None = None, archive: FrameArchive | None = None,
    hist: dict | None = None,
) -> dict:
    """采集补写窗口 [start, end] 的真实天气、库存、钱匣、情绪与确定性因果累计（复用 WorldIndex，零二次扫盘）。"""
    from . import tide as tide_mod, weather as weather_mod
    flat_start = start.replace(tzinfo=None)
    flat_end = (end.replace(tzinfo=None) if (end is not None and end.replace(tzinfo=None) > flat_start) else flat_start + datetime.timedelta(hours=2 if end is not None else 3))
    home_s, lbl_map = str(home or "").strip(), (labels if isinstance(labels, dict) else {})
    has_tide = (t_info := _safe(lambda: tide_mod.tide_info(flat_start, home_s))) is not None
    ctx: dict = {
        "start": flat_start, "end": flat_end, "home": home_s, "tone": str(tone or "").strip(),
        "is_daytime": 6 <= flat_start.hour < 18, "sea_temp": _safe(lambda: weather_mod.sea_temp(flat_start, home_s)),
        "has_tide": has_tide, "has_low_tide": bool(_safe(lambda: tide_mod.has_low_tide_in_window(flat_start, flat_end, home_s), False)) if has_tide else False,
        "is_spring_tide": bool(t_info.get("is_spring")) if has_tide else False, "has_weather": False, "has_inventory": False, "has_supply": False,
    }
    if weather_of is not None and (wx_d := _safe(lambda: _build_wx_ctx(flat_start, flat_end, weather_of, home_s, has_tide))):
        ctx.update(wx_d)
    if home_s == "海边小镇" and weather_of is not None:
        from . import supply as sm
        if st := _safe(lambda: sm.state(flat_start, weather_of, home_s)):
            ctx.update({"has_supply": True, "ship_recent": int(st.get("since", 99)) <= 1, "town_power": bool(st.get("power")),
                        "ship_unpicked": (_safe(lambda: sm.picked_up(flat_start, world, weather_of, home_s)) if world else None) is False,
                        "lamp_hours": _safe(lambda: sm.lamp_left(flat_start, world, weather_of, home_s)) if world else None,
                        "power_hours": tuple(getattr(sm, "POWER_HOURS", (18, 21)))})
    if world is not None:
        banished: set[str] = set()
        for c in (_safe(lambda: world.constraints(active_only=True, scene=home_s), ()) or ()):
            if (m := _BANISH_POOL_RE.search(ct := str(c.get("text") or ""))) and not any(k in ct[max(0, m.start() - 6):m.start()] for k in ("否则", "不然", "要不然", "否则就")):
                cw = str(c.get("who") or "").strip()
                banished.update([cw, str(lbl_map[cw])] if cw and lbl_map.get(cw) else ([cw] if cw else [str(v) for v in lbl_map.values() if v]))
        if banished:
            ctx["banished_bots"] = banished
    if store is not None:
        _safe(lambda: ctx.update(_collect_inventory_ctx(store, shelf, flat_start, home_s, weather_of, world, lbl_map)))

    m_sleep = (bool(_safe(lambda: is_sleep(world.current("master", flat_start)), False)) if world is not None else False) or (bool(_safe(lambda: companion.safe("resting", flat_start, default=False), False)) if companion is not None else False)
    a_ids = {str(p.get("id") or "") for p in (_safe(world.intentions, ()) or ()) if p.get("id")} if (companion is not None and world is not None) else set()
    ctx["master_awake"] = not m_sleep
    ctx["has_captain_intent"] = bool(a_ids) and any(d.get("status") == "resolved" and d.get("topic") in ("salvage_order", "dive_outing") and str(d.get("intent") or "") in a_ids for d in (_safe(lambda: companion._data().get("decisions"), ()) or ()))

    if money is None and world is not None and getattr(world, "root", None) is not None and (Path(world.root) / "money.json").exists():
        from .money import MoneyBook
        money = _safe(lambda: MoneyBook(Path(world.root) / "money.json"))
    if money is not None and (tin_bal := _safe(lambda: ((money.snapshot(flat_start, world).get("accounts") or {}).get("tin_box") or {}).get("balance"))) is not None:
        ctx["tin_box_yuan"] = float(tin_bal)

    if hist is None:
        hist = scan_world_history(world, frames if frames is not None else default_frames(), flat_start.date().isoformat(), labels=labels, archive=archive, now_dt=flat_start, weather_of=weather_of, home=home_s)
    maint_at, arc_c, scanned, today_d = hist["maint_last_at"], (hist["archive_data"].get("archived_causal") or {}), hist["scanned_disk_days"], flat_start.date()
    net_a, gear_a, cab_a, stove_a, coat_g = (maint_at.get(k) for k in ("maint_mend_own_net", "maint_salvage_gear", "maint_tarpaulin_seams", "maint_chimney_ash", "maint_mend_coat"))
    coat_bot, sea_ev = {k.split("::", 1)[1]: v for k, v in maint_at.items() if k.startswith("maint_mend_coat::")}, hist["sea_events"]
    arc_sum = lambda d_map, anc: sum(float(v or 0) for d_s, v in (d_map or {}).items() if d_s not in scanned and (anc is None or d_s > anc.date().isoformat()))
    net_t = _count_trips_by_day(sea_ev, after_dt=net_a).get("", 0) + int(arc_sum(arc_c.get("sea_work_trips"), net_a))
    gear_t = _count_trips_by_day(sea_ev, after_dt=gear_a).get("", 0) + int(arc_sum(arc_c.get("sea_work_trips"), gear_a))
    rough_bot = collections.Counter(_count_trips_by_day(hist["rough_events"], after_dt=coat_g, after_by_key=coat_bot))
    for b_id, dm in (arc_c.get("rough_outing_by_bot") or {}).items():
        if isinstance(dm, dict):
            rough_bot[b_id] += int(arc_sum(dm, coat_bot.get(b_id) if coat_bot else coat_g))
    rough_nm: collections.Counter = collections.Counter()
    for b_id, cv in rough_bot.items():
        for k in (b_id, str(lbl_map.get(b_id) or "")):
            if k:
                rough_nm[k] += cv

    stove_h = arc_sum(arc_c.get("stove_hours"), stove_a)
    if world is not None:
        win_s = datetime.datetime.combine(today_d - datetime.timedelta(days=HISTORY_LOOKBACK_DAYS), datetime.time.min)
        if (since_dt := max(win_s, stove_a) if stove_a is not None else win_s) < flat_start:
            stove_h += get_world_index(world, flat_start, window_days=HISTORY_LOOKBACK_DAYS).wood_union_hours_since(since_dt, flat_start)

    clutter = {}
    if store is not None:
        from . import smell as smell_mod
        clutter = _safe(lambda: smell_mod.cabin_clutter_info(flat_start, store, shelf, home_s), {}) or {}
    latest_salv = max((st.date() for _, st, _ in sea_ev), default=None)
    ctx.update({
        "clutter_info": clutter, "days_since_salvage": max(0, (today_d - latest_salv).days) if latest_salv else (99 if world is not None else None),
        "causal_counts": {
            "sea_work_trips": max(net_t, gear_t), "net_work_trips": net_t, "gear_work_trips": gear_t,
            "bad_weather_storms": _count_bad_weather_storms(flat_start, cab_a, weather_of, home_s, archived_storms=arc_c.get("bad_weather_storms")),
            "stove_hours": round(stove_h, 2), "rough_outing_by_name": dict(rough_nm),
            "clutter": {k: (list(clutter.get(k) or ()) if k == "full_containers" else (bool(clutter.get(k)) if k in ("needs_declutter", "overloaded") else int(clutter.get(k) or 0)))
                        for k in ("needs_declutter", "overloaded", "full_containers", "loose_notes", "loose_drawings", "surface_count")},
        },
    })
    mood_by_bot, mood_views = {}, {}
    if companion is not None:
        b_lbls, raw_mm = dict(lbl_map), _safe(lambda: companion.safe("get_master_mood", flat_start, default=None))
        ids = list(dict.fromkeys(str(x).strip() for x in [*b_lbls, *(raw_mm.get("per_bot") or () if isinstance(raw_mm, dict) else ()), *(world.known_bots() if (world and hasattr(world, "known_bots")) else ())] if str(x or "").strip()))
        lfn = getattr(companion, "label", None)
        for bid in ids:
            nm = b_lbls.setdefault(bid, _safe(lambda b=bid: str(lfn(b) or "").strip(), bid) if callable(lfn) else bid) or bid
            if isinstance(mv := _safe(lambda b=bid: companion.safe("mood_view_for", b, flat_start, bots=ids, default=None)), dict):
                mood_views[bid] = mood_views[nm] = mood_by_bot[nm] = mv
    ctx["master_mood_by_bot"], ctx["master_mood_views"], ctx["_hist"] = mood_by_bot, mood_views, hist
    return ctx


# ---------------------------------------------------------------- 声明式气象门禁与二次复核
def _item_has_wx_constraint(item: dict) -> bool:
    return isinstance(item, dict) and bool(item.get("wx") or item.get("outdoor") or item.get("min_temp") is not None or item.get("link") == "laundry")

def _eval_wx_only(item: dict, wx_ctx: dict) -> tuple[list[tuple[str, str, str]], float, list[str]]:
    getf = lambda k, d: float(wx_ctx[k]) if wx_ctx.get(k) is not None else d
    mr, sr, snow = float(wx_ctx.get("max_rain") or 0.0), float(wx_ctx.get("soon_rain") or 0.0), bool(wx_ctx.get("has_snow"))
    msn, mt = getf("max_snow_mm", mr if snow else 0.0), getf("min_temp", 18.0)
    w = {
        "max_rain": mr, "soon_rain": sr, "has_snow": snow, "max_snow_mm": msn, "min_temp": mt, "max_temp": getf("max_temp", mt),
        "max_liquid_rain": getf("max_liquid_rain", 0.0 if snow else mr), "soon_liquid_rain": getf("soon_liquid_rain", 0.0 if snow else sr),
        "snow_accum": getf("snow_accum", msn), "max_wind": int(wx_ctx.get("max_wind") or 0), "max_fog": int(wx_ctx.get("max_fog") or 0),
        "recent_fog": int(wx_ctx.get("recent_fog") or 0), "avg_cloud": float(wx_ctx.get("avg_cloud") or 1.0),
        "is_morning": bool(wx_ctx.get("is_morning", True)), "is_daytime": bool(wx_ctx.get("is_daytime", True)), "storm_passed": bool(wx_ctx.get("storm_passed")),
    }
    wx, notes, mult = str(item.get("wx") or ""), [], 1.0
    gates = [(c, "hard", m) for cond, c, m in (
        (item.get("min_temp") is not None and mt < float(item["min_temp"]), "temp_cold", "天寒水冷不宜下水或露甲板吹冷风"),
        (item.get("link") == "laundry" and mt < 3.0, "temp_freeze_laundry", "天寒近冰点，甲板晾衣会冻硬"),
        ("water_collect" in (item.get("tags") or ()) and w["max_wind"] >= 6, "wind_salty_rain", "海风≥6级会卷咸浪沫进桶，不宜接雨水"),
    ) if cond]
    if wx == "sunny":
        if hit := next(((c, "discover", m) for bad, c, m in _SUNNY_CHECKS if bad(w)), None):
            gates.append(hit)
    elif wx in WX_RULES:
        pred, code, kind, msg, r_mult, r_note = WX_RULES[wx]
        if not pred(w):
            gates.append((code, kind, msg))
        elif wx == "freeze" and item.get("id") == "wx_freeze_sea_smoke" and not w["is_morning"]:
            gates.append(("wx_need_morning_freeze", "hard", "海浩仅出现在严寒清晨"))
        else:
            mult *= r_mult
            if r_note:
                notes.append(r_note)
    if item.get("outdoor") and wx not in _BAD_WX_EXEMPT and (w["max_wind"] >= 8 or mr >= 8.0):
        gates.append(("storm", "hard", "狂风暴雨不宜常规外出"))
    return gates, mult, notes

def wx_valid_spans(item: dict, ctx: dict | None) -> list[tuple[datetime.datetime, datetime.datetime]] | None:
    if not isinstance(ctx, dict) or not ctx.get("has_weather") or not isinstance(ctx.get("win_hour_ctxs"), list) or not ctx["win_hour_ctxs"]:
        return None
    need_tide = bool(item.get("low_tide") and ctx.get("has_tide"))
    if not _item_has_wx_constraint(item) and not need_tide:
        return None
    spans: list[tuple[datetime.datetime, datetime.datetime]] = []
    for hc in ctx["win_hour_ctxs"]:
        if (need_tide and not hc.get("has_low_tide")) or _eval_wx_only(item, hc)[0]:
            continue
        a, b = hc["dt"], hc["end_dt"]
        if spans and spans[-1][1] >= a:
            spans[-1] = (spans[-1][0], max(spans[-1][1], b))
        else:
            spans.append((a, b))
    return spans

def _fmt_span_pair(a: datetime.datetime, b: datetime.datetime) -> str:
    return f"{a.strftime('%H:%M')}–{'24:00' if (b.date() != a.date() and b.hour == 0 and b.minute == 0) else b.strftime('%H:%M')}"

def format_wx_window_hint(item: dict, ctx: dict | None) -> str:
    spans, hour_ctxs = wx_valid_spans(item, ctx), ((ctx or {}).get("win_hour_ctxs") or [] if isinstance(ctx, dict) else [])
    if not spans or not hour_ctxs or sum(max(0.0, (b - a).total_seconds()) for a, b in spans) >= sum(max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds()) for hc in hour_ctxs) - 60:
        return ""
    blocked = {c for hc in hour_ctxs for c, _, _ in _eval_wx_only(item, hc)[0]}
    tag = "气温合适" if (blocked and blocked <= {"temp_cold", "temp_freeze_laundry"}) else ("天气合适" if (blocked and not any(c.startswith("wx_") for c in blocked)) else (_WX_SHORT_TAG.get(str(item.get("wx") or "")) or "天气合适"))
    return f"仅 {'、'.join(_fmt_span_pair(a, b) for a, b in spans)} {tag}时可用"

def check_item_wx_at(item: dict, *, start: datetime.datetime, end: datetime.datetime, home: str, weather_of) -> str:
    if not isinstance(item, dict) or weather_of is None or not _item_has_wx_constraint(item):
        return ""
    fa, fb = start.replace(tzinfo=None), max(end.replace(tzinfo=None), start.replace(tzinfo=None) + datetime.timedelta(minutes=10))
    if not (hour_ctxs := (_safe(lambda: _build_wx_ctx(fa, fb, weather_of, str(home or "").strip()), {}) or {}).get("win_hour_ctxs") or []):
        return ""
    ok_sec, first_reason, first_bad = 0.0, "", fa + (fb - fa) / 2
    for hc in hour_ctxs:
        if not (hg := _eval_wx_only(item, hc)[0]):
            ok_sec += max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds())
        elif not first_reason:
            first_reason, first_bad = next((m for _, _, m in hg if m), ""), hc["dt"]
    if ok_sec > 0 and ok_sec >= min(600.0, max(1.0, (fb - fa).total_seconds()) * 0.35):
        return ""
    from . import weather as wm
    actual = _safe(lambda: wm.sky_wind_text(first_bad, weather_of, home), "")
    return f"在 {_fmt_span_pair(fa, fb)} {f'大部分时段实际天气为「{actual}」，' if actual else ''}不满足「{_WX_SHORT_TAG.get(str(item.get('wx') or '')) or '气象'}」条件（{first_reason or '天气不符'}）"

def _accident_allowed(acc: str, home: str, ctx: dict | None) -> bool:
    if (home and ACCIDENT_WHERE.get(acc, home) != home) or not (rule := ACCIDENT_WX.get(acc, "")) or not ctx or not ctx.get("has_weather"):
        return not (home and ACCIDENT_WHERE.get(acc, home) != home)
    return (int(ctx.get("max_wind") or 0) >= 6 or int(ctx.get("max_fog") or 0) >= 2 or float(ctx.get("max_rain") or 0.0) >= 8.0) if rule == "bad_wx" else (int(ctx.get("max_wind") or 0) < 8 and float(ctx.get("max_rain") or 0.0) < 8.0 if rule == "outdoor_ok" else True)

def check_accident_wx_at(acc_text: str, *, start: datetime.datetime, end: datetime.datetime, home: str, weather_of) -> str:
    if not (rule := ACCIDENT_WX.get(acc_text, "") if (acc_text and weather_of is not None) else ""):
        return ""
    fa, fb = start.replace(tzinfo=None), max(end.replace(tzinfo=None), start.replace(tzinfo=None) + datetime.timedelta(minutes=10))
    if _accident_allowed(acc_text, home, _safe(lambda: _build_wx_ctx(fa, fb, weather_of, str(home or "").strip()), {}) or {}):
        return ""
    from . import weather as wm
    actual = _safe(lambda: wm.sky_wind_text(fa, weather_of, home), "")
    return f"在 {_fmt_span_pair(fa, fb)} 实际天气为「{actual}」，{'并未起大风/浓雾/大雨，不能写封港意外' if rule == 'bad_wx' else '狂风暴雨不宜发生该户外意外'}"

# ---------------------------------------------------------------- 双层门禁评估与抽签核心
def _mood_views_for_eval(name: str, ctx: dict | None) -> list[dict]:
    if not isinstance(ctx, dict):
        return []
    by_bot, views = ctx.get("master_mood_by_bot"), ctx.get("master_mood_views")
    if name:
        mv = ((by_bot or {}).get(name) if isinstance(by_bot, dict) else None) or ((views or {}).get(name) if isinstance(views, dict) else None)
        return [mv] if isinstance(mv, dict) else []
    seen = set()
    return [mv for src in (by_bot, views) for mv in (src.values() if isinstance(src, dict) else ()) if isinstance(mv, dict) and id(mv) not in seen and not seen.add(id(mv))]

def _base_w(w_obj, name: str) -> float:
    return (float(w_obj.get(name) or 0.0) if name in TWIST_PEOPLE else max((float(v or 0.0) for v in w_obj.values()), default=0.0)) if isinstance(w_obj, dict) else float(w_obj or 0.0)
def _time_slot_ok(slot: str, st_dt, night: bool) -> bool:
    return (not night) if slot == "day" else (night if slot == "night" else (night and (not isinstance(st_dt, datetime.datetime) or st_dt.hour >= 22 or st_dt.hour < 6) if slot == "late" else True))
def _apply_band(val: float, bands: tuple[tuple[float, float, str], ...], notes: list) -> float:
    m, n = next(((m, n) for hi, m, n in bands if val < hi), (1.0, ""))
    if n:
        notes.append(n)
    return m

def _eval_causal(causal: str, item: dict, name: str, ctx: dict, gates: list, notes: list) -> float:
    cc, has_inv = ctx.get("causal_counts") or {}, bool(ctx.get("has_inventory"))
    if causal == "sea_work":
        if item.get("id") == "maint_mend_own_net":
            nt = int(cc["net_work_trips"] if cc.get("net_work_trips") is not None else (cc.get("sea_work_trips") or 0))
            if has_inv and not ctx.get("has_own_net"):
                gates.append(("no_own_net", "hard", "家里眼下没有现存自家渔网"))
            elif nt < CAUSAL_SEA_WORK_TRIPS:
                gates.append(("causal_sea_work", "hard", f"上次补网后仅出海 {nt}/{CAUSAL_SEA_WORK_TRIPS} 趟，渔网完好"))
        elif int(cc["gear_work_trips"] if cc.get("gear_work_trips") is not None else (cc.get("sea_work_trips") or 0)) < CAUSAL_SEA_WORK_TRIPS and not ctx.get("outdoor_metal_rusted"):
            gates.append(("causal_sea_work", "hard", f"上次保养后出海不足 {CAUSAL_SEA_WORK_TRIPS} 趟且无起锈"))
    elif causal == "bad_weather" and (st := int(cc.get("bad_weather_storms") or 0)) < CAUSAL_BAD_WEATHER_STORMS:
        gates.append(("causal_bad_wx", "hard", f"上次检修后仅经历 {st}/{CAUSAL_BAD_WEATHER_STORMS} 场大风大雨"))
    elif causal == "heavy_stove":
        if has_inv and not ctx.get("has_wood_stove_item"):
            gates.append(("no_stove", "hard", "家里没有铁桶柴炉"))
        elif (hrs := float(cc.get("stove_hours") or 0.0)) < CAUSAL_STOVE_HOURS:
            gates.append(("causal_stove", "hard", f"上次清灰后柴炉累计烧 {hrs:.1f}/{CAUSAL_STOVE_HOURS:.0f} 小时"))
    elif causal == "rough_outing":
        if has_inv and not (bool((ctx.get("has_winter_coat_by_person") or {}).get(name)) if name else bool(ctx.get("has_winter_coat"))):
            gates.append(("no_coat", "hard", "眼下没有现存冬衣可补"))
        elif (cnt := int((cc.get("rough_outing_by_name") or {}).get(name) or 0)) < CAUSAL_ROUGH_OUTINGS:
            gates.append(("causal_rough", "hard", f"上次缝补后实穿冬衣粗活 {cnt}/{CAUSAL_ROUGH_OUTINGS} 次"))
    elif causal == "cleanup" and has_inv and int(ctx.get("spoiled_food_count") or 0) == 0 and int(ctx.get("cabin_item_count") or 0) < 55:
        gates.append(("causal_clean", "hard", "船舱干净无坏食物"))
    elif causal == "clutter":
        if not (cl := ctx.get("clutter_info") or {}).get("needs_declutter"):
            gates.append(("causal_clutter_ok", "hard", "船舱明面整洁且收纳容器未满"))
        else:
            notes.append("容器已满/过挤 ×2.4" if cl.get("overloaded") else "容器快满/略挤 ×1.6")
            return 2.4 if cl.get("overloaded") else 1.6
    return 1.0

def _eval_link(link: str, item: dict, ctx: dict, gates: list, notes: list) -> float:
    mult = 1.0
    if ctx.get("has_inventory"):
        wood_kg = float(ctx.get("wood_kg") or 0.0)
        if link == "wood_stove":
            mt = float(ctx["min_temp"]) if ctx.get("min_temp") is not None else 15.0
            if wood_kg <= 0:
                gates.append(("no_wood", "hard", "家里没干柴烧柴炉"))
            elif ctx.get("has_weather") and mt > 17.5 and float(ctx.get("max_rain") or 0.0) < 0.2:
                gates.append(("warm_no_stove", "hard", "天暖无雨未点柴炉"))
            elif ctx.get("has_weather"):
                mult *= _apply_band(mt, _STOVE_BANDS, notes)
        elif link == "get_wood":
            if wood_kg >= 100.0:
                gates.append(("wood_full", "hard", "柴垛满满(≥100公斤)，无需弄柴"))
            else:
                mult *= _apply_band(wood_kg, ((15.0, 2.8 * (1.5 if item.get("big") else 1.0), "干柴告急 ×2.8"), (30.0, 1.8, "干柴偏少 ×1.8"), (50.0, 1.0 if item.get("big") else 0.4, "" if item.get("big") else "干柴尚够 ×0.4"), (100.0, 0.1, "柴垛充足 ×0.1")), notes)
            if float(ctx.get("hardwood_kg") or 0.0) <= 0 and wood_kg < 60.0:
                mult *= 1.3; notes.append("缺硬木 ×1.3")
        elif link == "split_wood":
            if not ctx.get("has_unsplit_wood"):
                gates.append(("no_unsplit_wood", "hard", "眼下没有未劈的大木头"))
            else:
                mult *= 2.4 if wood_kg < 30.0 else 1.3; notes.append("有未劈原木")
        elif link == "get_charcoal":
            mult *= (0.35 if (notes.append("闷炭充足 ×0.35") or True) else 0.35) if (cg := float(ctx.get("charcoal_g") or 0.0)) >= 1000.0 else _apply_band(cg, _CHARCOAL_BANDS, notes)
        elif link == "laundry" and ctx.get("has_wet_laundry"):
            gates.append(("wet_laundry", "hard", "还有湿衣晾着"))
    if link == "salvage":
        if ctx.get("tin_box_yuan") is not None:
            mult *= _apply_band(float(ctx["tin_box_yuan"]), _TIN_BANDS, notes)
        if ctx.get("days_since_salvage") is not None and float(ctx["days_since_salvage"]) >= 3.0:
            mult *= 1.3; notes.append("多日未打捞 ×1.3")
    elif link == "scrap_sell" and float(ctx.get("scrap_stock") or 0.0) <= 0:
        gates.append(("no_scrap", "hard", "家里没有可卖的废铜废铁"))
    elif link == "captain_salvage":
        if bad := next(((c, m) for cond, c, m in ((not ctx.get("is_daytime", True), "need_daytime", "夜间不出船深潜"), (not ctx.get("master_awake"), "need_master_awake", "主人休息中"), (not ctx.get("has_captain_intent"), "need_captain_intent", "暂无船长约好的出海深潜打算")) if cond), None):
            gates.append((bad[0], "hard", bad[1]))
        else:
            mult *= 3.0; notes.append("船长已拍板出船 ×3.0")
    elif link == "cleanup":
        sp, cl = int(ctx.get("spoiled_food_count") or 0), int(ctx.get("cabin_item_count") or 0)
        if sp >= 1:
            mult *= 2.2 if sp >= 2 else 1.5; notes.append(f"坏食物{sp}件 ×2.2" if sp >= 2 else "有坏食物 ×1.5")
        elif cl >= 70:
            mult *= 1.4; notes.append("杂物偏多 ×1.4")
    return mult

def _eval_wx_window(item: dict, ctx: dict, gates: list, notes: list) -> float:
    hour_ctxs, need_tide = ctx.get("win_hour_ctxs"), bool(item.get("low_tide") and ctx.get("has_tide"))
    if not (isinstance(hour_ctxs, list) and hour_ctxs and (_item_has_wx_constraint(item) or need_tide)):
        wg, wm, wn = _eval_wx_only(item, ctx)
        gates.extend(wg); notes.extend(wn)
        return wm
    win_tot = sum(max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds()) for hc in hour_ctxs)
    val_sec = wx_ok = 0.0
    best_m, best_n, first_g = 1.0, [], []
    for hc in hour_ctxs:
        hg, hm, hn = _eval_wx_only(item, hc)
        dur = max(0.0, (hc["end_dt"] - hc["dt"]).total_seconds())
        if not hg:
            wx_ok += dur
            if (not need_tide) or hc.get("has_low_tide"):
                val_sec += dur
                if hm >= best_m:
                    best_m, best_n = hm, hn
        elif not first_g:
            first_g = hg
    if val_sec > 0 and val_sec >= (min(1800.0, win_tot * 0.5) if win_tot > 0 else 0.0):
        notes.extend(best_n)
        return best_m
    gates.append(("low_tide_wx_mismatch", "hard", "退潮低位时段与合适天气窗口没有重叠")) if (need_tide and ctx.get("has_low_tide") and wx_ok > 0) else gates.extend(_eval_wx_only(item, ctx)[0] or first_g)
    return 1.0

def _eval_item_gates(frame: dict, item: dict, name: str, home: str, ctx: dict | None, *, night: bool, for_together: bool = False) -> tuple[float, float, list[tuple[str, str, str]], list[str]]:
    if home and frame.get("home") and frame["home"] != home:
        return 0.0, 0.0, [("where", "hard", "不在当前住处")], []
    if (mode := str(item.get("mode") or "solo")) == ("solo" if for_together else "together"):
        return 0.0, 0.0, [("mode", "hard", "仅单人" if for_together else "仅双人一起")], []
    if (raw_w := _base_w(item.get("w"), "" if for_together else name)) <= 0:
        return 0.0, 0.0, [("weight", "hard", "")], []
    st_dt, base, mood_states = ((ctx or {}).get("start") if isinstance(ctx, dict) else None), float(raw_w), list(item.get("mood_states") or ())
    if not _time_slot_ok(str(item.get("time_slot") or "any"), st_dt, night):
        return base, 0.0, [("time_slot", "hard", "不在合适时段内")], []
    if not ctx:
        return (base, 0.0, [("mood_state", "hard", "仅在主人特定情绪阶段触发")], []) if mood_states else (base, base, [], [])
    gates, notes, max_cap, mult = [], [], MAX_ITEM_MULTIPLIER, 1.0
    tags, outdoor, playful, is_idle = set(item.get("tags") or ()), bool(item.get("outdoor")), int(item.get("playful") or 0), frame.get("category") == "idle"
    if "town_power" in tags and ctx.get("has_supply"):
        if ctx.get("town_power") is False:
            return base, 0.0, [("no_town_power", "hard", "今晚镇上不发电，坡顶无路灯")], []
        en_dt, (pf, pt) = ctx.get("end") or st_dt, ctx.get("power_hours") or (18, 21)
        if isinstance(st_dt, datetime.datetime) and isinstance(en_dt, datetime.datetime) and (en_dt <= st_dt.replace(hour=int(pf), minute=0, second=0, microsecond=0) or st_dt >= st_dt.replace(hour=int(pt), minute=0, second=0, microsecond=0)):
            return base, 0.0, [("outside_power_hours", "hard", "不在镇上发电时段内")], []
    if (ban := ctx.get("banished_bots")) and item.get("cabin_bound") and ((name and name in ban) or (for_together and any(p in ban for p in TWIST_PEOPLE))):
        return base, 0.0, [("banished_no_cabin", "hard", "当前受禁回船屋约束，暂停船舱内候选")], []
    mv_list = _mood_views_for_eval("" if for_together else name, ctx)
    if mood_states:
        if not (matched := next((str(mv.get("code") or "").strip() for mv in mv_list if str(mv.get("code") or "").strip() in mood_states), "")):
            return base, 0.0, [("mood_state", "hard", "仅在主人特定情绪阶段触发")], []
        if matched.endswith("_out") and ctx.get("master_awake") is False:
            return base, 0.0, [("mood_out_sleeping", "hard", "主人已睡下")], []
        mult *= 2.0 if matched == "happy" else 3.5
        max_cap = max(max_cap, 4.0) if matched != "happy" else max_cap
        notes.append("主人顺心专属 ×2.0" if matched == "happy" else f"命中主人情绪({matched}) ×3.5")
    elif mv_list and any(bool(mv.get("block_playful_pool")) for mv in mv_list):
        if for_together and str(item.get("wx") or "") != "gale":
            gates.append(("mood_block_together", "hard", "主人情绪不佳，暂停双人常规娱乐"))
        elif is_idle and outdoor:
            gates.append(("mood_block_idle", "hard", "主人情绪不佳，暂停户外发呆"))
        elif playful >= 1:
            gates.append(("mood_block_playful", "hard", "主人情绪不佳，暂停玩乐外出"))
        elif not is_idle and frame.get("category") not in ("weather", "maintenance"):
            mult *= 0.25; notes.append("主人情绪不佳压低杂务 ×0.25")
    elif mv_list and any(int(mv.get("level") or 0) == 1 for mv in mv_list) and playful >= 2:
        mult *= 0.25; notes.append("主人微凉压低高调玩乐 ×0.25")
    if item.get("causal"):
        mult *= _eval_causal(str(item["causal"]), item, name, ctx, gates, notes)
    if item.get("min_water") is not None and ctx.get("sea_temp") is not None and float(ctx["sea_temp"]) < float(item["min_water"]):
        gates.append(("water_cold", "hard", "海水太冷不宜下水"))
    if ctx.get("has_weather"):
        mult *= _eval_wx_window(item, ctx, gates, notes)
    if "water_collect" in tags and ctx.get("has_water_room") is False:
        gates.append(("water_vessels_full", "hard", "家里储水桶已满，无空桶可接雨水"))
    if item.get("link"):
        mult *= _eval_link(str(item["link"]), item, ctx, gates, notes)
    if item.get("low_tide") and ctx.get("has_tide"):
        if not ctx.get("has_low_tide"):
            gates.append(("not_low_tide", "hard", "当前未落入退潮窗口"))
        else:
            mult *= 1.8 if ctx.get("is_spring_tide") else 1.4; notes.append("正逢退潮")
    if gates:
        return base, 0.0, gates, notes
    tone = str(ctx.get("tone") or "")
    mult *= (0.55 if outdoor else 1.2) if tone in ("宅家多", "懒散", "安静") else (1.3 if (tone == "外出多" and outdoor) else 1.0)
    return base, min(base * mult, float(raw_w) * max_cap), [], notes

def _days_info(days_set: set[int] | None) -> tuple[int | None, int]:
    return (min(days_set), sum(1 for d in days_set if d <= 14)) if days_set else (None, 0)
def _cool_curve(days_ago: int | None, hc: int, fc: int, *, is_item: bool = False) -> tuple[float, bool]:
    if days_ago is None or hc <= 0:
        return 1.0, False
    if days_ago <= 0:
        return (0.0001 if is_item else 0.0005), False
    if days_ago < hc:
        r = days_ago / float(hc)
        return (round(0.0005 + 0.0045 * r * r, 6) if is_item else round(0.005 + 0.025 * r * r, 5)), False
    return (1.0, False) if (days_ago >= fc or fc <= hc) else (max(0.12, (days_ago - hc) / float(fc - hc)), False)
def _frame_cool_metrics(fr: dict, bot: str, hist: dict, *, for_together: bool = False):
    fid, f_hc, f_sh = fr["id"], int(fr.get("hard_cool") or 0), bool(fr.get("shared", True)) or for_together
    f_all = hist.get("frame_days_all") or {}
    f_ago, f_cnt14 = _days_info(f_all.get(fid) if f_sh else (hist.get("frame_days_bot") or {}).get((bot, fid)))
    f_cool, f_hard = _cool_curve(f_ago, f_hc, int(fr.get("full_cool") or 1))
    if f_hc >= 1 and not f_sh and _days_info(f_all.get(fid))[0] == 0:
        f_cool = min(f_cool, 0.0005)
    f_fresh = 1.0 if fr.get("category") in ("idle", "mood", "weather") else (FRESH_BONUS_MULT if (f_ago is None or f_ago >= FRESH_BONUS_DAYS) else 1.0)
    return f_ago, f_cnt14, f_cool, f_hard, 1.0 / (1.0 + 0.4 * f_cnt14), f_fresh
def _item_cool_metrics(fr: dict, it: dict, bot: str, hist: dict, *, f_sh: bool):
    iid = it["id"]
    i_sh = bool(it["shared"]) if it.get("shared") is not None else (True if fr.get("category") != "idle" else f_sh)
    i_ago, _ = _days_info((hist.get("item_days_all") or {}).get(iid) if i_sh else (hist.get("item_days_bot") or {}).get((bot, iid)))
    i_cool, i_hard = _cool_curve(i_ago, int(it.get("hard_cool") or 0), int(it.get("full_cool") or 1), is_item=True)
    if fr.get("category") == "idle" and i_ago == 0:
        i_cool = min(i_cool, 0.0005)
    return i_ago, i_cool, i_hard, (1.5 if (i_ago is None or i_ago >= FRESH_BONUS_DAYS) else 1.0)
def _weighted_pick_one(rows: list[tuple[dict, float]], rng: random.Random) -> dict | None:
    if (tot := sum(w for _, w in rows if w > 0)) <= 0:
        return None
    pt = rng.random() * tot
    return next((obj for obj, w in rows if w > 0 and (pt := pt - w) <= 0), rows[-1][0])

def _evaluate_frame_candidates(frames, bot, name, home, ctx, hist, *, night, for_together=False, categories=None, exclude_frames=None, exclude_items=None, offered=None):
    done_items, out = hist.get("done_items") or set(), []
    for fr in frames or ():
        fid = fr["id"]
        if (categories is not None and fr.get("category") not in categories) or (exclude_frames and fid in exclude_frames) or (home and fr.get("home") and fr["home"] != home) or (fw := _base_w(fr.get("w"), "" if for_together else name)) <= 0:
            continue
        f_sh = bool(fr.get("shared", True)) or for_together
        _, _, f_cool, _, fatigue, f_fresh = _frame_cool_metrics(fr, bot, hist, for_together=for_together)
        live_items, max_boost = [], 1.0
        for it in fr.get("items") or ():
            if (exclude_items and it["id"] in exclude_items) or (it.get("once") and it["id"] in done_items):
                continue
            base_i, live_i, gates, _ = _eval_item_gates(fr, it, name, home, ctx, night=night, for_together=for_together)
            if gates or live_i <= 0:
                continue
            _, i_cool, _, i_fresh = _item_cool_metrics(fr, it, bot, hist, f_sh=f_sh)
            n_off = int((offered or {}).get(it["id"]) or 0)
            live_items.append((it, live_i * i_cool * (0.45 ** n_off if n_off > 0 else 1.0) * i_fresh))
            if base_i > 0:
                max_boost = max(max_boost, min(3.0, live_i / base_i))
        if not live_items:
            continue
        eff_fw = fw * f_cool * fatigue * f_fresh * max_boost
        if for_together and len(fr.get("items") or ()) > 1 and all(str(x.get("mode") or "") == "any" for x, _ in live_items) and (ratio := len(live_items) / float(len(fr["items"]))) < 0.5:
            eff_fw *= max(0.25, ratio)
        out.append((fr, eff_fw, live_items))
    return out

def _pick_foil_frame(frames, bot, name, home, ctx, hist, *, night, rng, exclude_frames) -> dict | None:
    if not ctx or night:
        return None
    cands, f_days = [], hist.get("frame_days_all") or {}
    for fr in frames or ():
        fid = fr["id"]
        if not fr.get("foilable") or fid in exclude_frames or (home and fr.get("home") and fr["home"] != home) or (fw := _base_w(fr.get("w"), name)) <= 0 or ((f_ago := _days_info(f_days.get(fid))[0]) is not None and f_ago <= 3):
            continue
        if hit := next((({"bot": bot, "frame_id": fid, "frame_name": fr["name"], "item_id": it["id"], "want": it["text"], "why": _FOIL_DISCOVER_TEXT[gates[0][0]]}, fw) for it in (fr.get("items") or ()) if it.get("mode") != "together" and it.get("outdoor") and (gates := _eval_item_gates(fr, it, name, home, ctx, night=night)[2]) and all(gk == "discover" for _, gk, _ in gates) and gates[0][0] in _FOIL_DISCOVER_TEXT), None):
            cands.append(hit)
    return _weighted_pick_one(cands, rng)

def _pack_candidate(fr: dict, it: dict, kind: str, ctx, hist: dict) -> dict:
    fid, iid = fr["id"], it["id"]
    notes = ((hist.get("item_notes") or {}).get(iid) if "track_skill" in (it.get("tags") or ()) else ((hist.get("frame_notes") or {}).get(fid) if fr.get("track_progress") else ())) or ()
    return {
        "frame_id": fid, "frame_name": fr["name"], "category": fr.get("category") or "", "item_id": iid, "text": it["text"],
        "kind": kind, "mode": it.get("mode") or "solo", "short": bool(it.get("short")), "big": bool(it.get("big")),
        "wx": str(it.get("wx") or ""), "wx_hint": format_wx_window_hint(it, ctx), "when": str(it.get("when") or ""),
        "link": str(it.get("link") or ""), "tags": list(it.get("tags") or ()), "mood_states": list(it.get("mood_states") or ()),
        "progress_notes": [f"{str(n.get('date') or '')[5:]} {n.get('who') or ''}：{n.get('text') or ''}" for n in notes[-2:] if n.get("text")],
    }

def _pick_from_pool(pool: list, rng: random.Random, kind: str, ctx, hist: dict, used_f: set[str], used_i: set[str], *, lock_frame: bool = True) -> dict | None:
    if not pool or (p_fr := pool[0][0] if len(pool) == 1 else _weighted_pick_one([(fr, fw) for fr, fw, _ in pool], rng)) is None or (p_it := _weighted_pick_one(next(rows for fr, _, rows in pool if fr["id"] == p_fr["id"]), rng)) is None:
        return None
    if lock_frame:
        used_f.add(p_fr["id"])
    used_i.add(p_it["id"])
    return _pack_candidate(p_fr, p_it, kind, ctx, hist)

def _used_history_values(history: dict, date_text: str, field: str, lookback: int, world=None) -> set[str]:
    if (day := _safe(lambda: datetime.date.fromisoformat(str(date_text)[:10]))) is None:
        return set()
    days = [(day - datetime.timedelta(days=n)).isoformat() for n in range(lookback + 1)]
    out = {str(rec[field]) for d in days if isinstance(rec := (history or {}).get(d), dict) and rec.get(field)}
    if world is not None:
        read_entries = world.entries_ro if hasattr(world, "entries_ro") else world.entries
        out.update(str(orig["text"]) for d in days for e in (read_entries(d) or ()) if isinstance(e, dict) and isinstance(orig := e.get("origin"), dict) and orig.get("kind") == field and orig.get("text"))
    return out

def draw_window(
    date_text: str, *, start: datetime.datetime, labels: dict, frames: list[dict] | None = None,
    seed: dict | None = None, history: dict | None = None, world=None, archive: FrameArchive | None = None,
    ctx: dict | None = None, offered: dict | None = None, rng: random.Random | None = None,
    home: str = "", night: bool = False, allow_foil: bool = True,
) -> dict:
    """按当前 2 小时窗口即时执行双层抽签（外层框架 → 内层子项），同窗防撞车，不够不硬凑。"""
    f_list, history, base_seed = (frames if frames is not None else default_frames()), (history or {}), dict(seed or {})
    rng = rng or random.Random(f"v2:{date_text}:{start.strftime('%H%M')}")
    hist = ((ctx or {}).get("_hist") if isinstance(ctx, dict) else None) or scan_world_history(world, f_list, date_text, labels=labels, archive=archive, now_dt=start)
    reg_cats, used_f, used_i, together_cands = {"place", "livelihood", "interaction", "cabin", "maintenance", "hoori"}, set(), set(), []
    if not any(r.get("kind") == "together" and bool(r.get("night")) == bool(night) for rows in (hist.get("today_used") or {}).values() for r in rows):
        tog_p = _evaluate_frame_candidates(f_list, "", "", home, ctx, hist, night=night, for_together=True, categories=reg_cats | {"mood", "weather"}, offered=(offered or {}).get("__together__"))
        if (cand := _pick_from_pool(tog_p, rng, "together", ctx, hist, used_f, used_i)) is not None:
            together_cands.append(cand)
    per_bot_frames, per_bot_idles, window_foiled = {}, {}, []
    foiled_today = {str(r["frame_id"]) for r in (base_seed.get("foiled") or ()) if isinstance(r, dict) and r.get("frame_id")}
    foiled_budget, bot_order = max(0, MAX_FOILED_PER_DAY - len(foiled_today)), list(labels.items())
    if len(bot_order) > 1 and rng.random() < 0.5:
        bot_order.reverse()
    for bot, name in bot_order:
        off_bot, chosen = (offered or {}).get(bot) or {}, []
        eval_c = lambda cats, ef=None: _evaluate_frame_candidates(f_list, bot, name, home, ctx, hist, night=night, categories=cats, exclude_frames=ef, exclude_items=used_i, offered=off_bot)
        if (c := _pick_from_pool(eval_c({"mood"}), rng, "frame", ctx, hist, used_f, used_i, lock_frame=False)) is not None:
            chosen.append(c)
        if (wx_p := eval_c({"weather"}, used_f)) and rng.random() < 0.65 and (c := _pick_from_pool(wx_p, rng, "frame", ctx, hist, used_f, used_i)) is not None:
            chosen.append(c)
        left_p = list(reg_p := eval_c(reg_cats, used_f))
        for _ in range(min(1, len(reg_p)) if len(reg_p) <= 2 else min(WINDOW_FRAME_PICK, len(reg_p))):
            if (c := _pick_from_pool(left_p, rng, "frame", ctx, hist, used_f, used_i)) is None:
                break
            chosen.append(c)
            left_p = [row for row in left_p if row[0]["id"] != c["frame_id"]]
        per_bot_frames[bot] = chosen
        if allow_foil and foiled_budget > 0 and rng.random() < FOIL_WINDOW_CHANCE and (f_pick := _pick_foil_frame(f_list, bot, name, home, ctx, hist, night=night, rng=rng, exclude_frames=used_f | foiled_today)):
            window_foiled.append(f_pick); foiled_today.add(f_pick["frame_id"]); foiled_budget -= 1
        idles_c: list[dict] = []
        if idle_p := eval_c({"idle"}):
            i_fr, rem, ikind = idle_p[0][0], list(idle_p[0][2]), ("night_idle" if night else "idle")
            for _ in range(min(WINDOW_IDLE_PICK, len(rem))):
                if (p_it := _weighted_pick_one(rem, rng)) is None:
                    break
                idles_c.append(_pack_candidate(i_fr, p_it, ikind, ctx, hist)); used_i.add(p_it["id"])
                rem = [(x, w) for x, w in rem if x["id"] != p_it["id"]]
        per_bot_idles[bot] = idles_c
    accident = ""
    read_entries = (world.entries_ro if hasattr(world, "entries_ro") else world.entries) if world is not None else None
    had_acc = bool(base_seed.get("accident")) or (read_entries is not None and any(isinstance(e.get("origin"), dict) and e["origin"].get("kind") == "accident" for e in (read_entries(date_text) or ()) if isinstance(e, dict)))
    if not night and not had_acc and ((m_ago := _days_info((hist.get("frame_days_all") or {}).get("cabin_mishap"))[0]) is None or m_ago >= 3) and rng.random() < WINDOW_ACCIDENT_CHANCE:
        here_acc = [a for a in ACCIDENTS if _accident_allowed(a, home, ctx)]
        used_acc = _used_history_values(history, date_text, "accident", ACCIDENT_LOOKBACK, world=world)
        if pool_acc := ([a for a in here_acc if a not in used_acc] or here_acc):
            accident = rng.choice(pool_acc)
    return {"version": 2, "weather": base_seed.get("weather") or "", "tone": base_seed.get("tone") or (ctx or {}).get("tone") or "",
            "moods": dict(base_seed.get("moods") or {}), "meals": base_seed.get("meals"),
            "frames": per_bot_frames, "together": together_cands, "idles": per_bot_idles, "accident": accident, "foiled": window_foiled}

def _precompute_outlook_pools(frames, bot, name, home, ctx, hist, *, night, for_together=False, categories=None):
    """为 pool_outlook 预计算静态候选池：把不变的门禁/天气/冷却计算提到蒙特卡洛循环外，零误差等价加速。"""
    done_items, out = hist.get("done_items") or set(), []
    for fr in frames or ():
        fid = fr["id"]
        if (categories is not None and fr.get("category") not in categories) or (home and fr.get("home") and fr["home"] != home) or (fw := _base_w(fr.get("w"), "" if for_together else name)) <= 0:
            continue
        f_sh = bool(fr.get("shared", True)) or for_together
        _, _, f_cool, _, fatigue, f_fresh = _frame_cool_metrics(fr, bot, hist, for_together=for_together)
        fw_base = fw * f_cool * fatigue * f_fresh
        items_meta = []
        for it in fr.get("items") or ():
            iid = it["id"]
            if it.get("once") and iid in done_items:
                continue
            base_i, live_i, gates, _ = _eval_item_gates(fr, it, name, home, ctx, night=night, for_together=for_together)
            if gates or live_i <= 0:
                continue
            _, i_cool, _, i_fresh = _item_cool_metrics(fr, it, bot, hist, f_sh=f_sh)
            eff_iw = live_i * i_cool * i_fresh
            boost = min(3.0, live_i / base_i) if base_i > 0 else 1.0
            items_meta.append((iid, eff_iw, boost, str(it.get("mode") or "") == "any"))
        if items_meta:
            out.append((fid, fw_base, len(fr.get("items") or ()), items_meta))
    return out


def _pick_precomputed(pre_pool, rng: random.Random, used_f: set[str], used_i: set[str], *, for_together: bool = False, lock_frame: bool = True):
    """在预计算候选池上按 used_f / used_i 过滤并严格按原权重公式抽签。"""
    if not pre_pool:
        return None
    f_cands = []
    for fid, fw_base, orig_n, items_meta in pre_pool:
        if fid in used_f:
            continue
        live_items = []
        max_boost = 1.0
        all_any = True
        for iid, eff_iw, boost, is_any in items_meta:
            if iid in used_i:
                continue
            live_items.append((iid, eff_iw))
            if boost > max_boost:
                max_boost = boost
            if not is_any:
                all_any = False
        if not live_items:
            continue
        eff_fw = fw_base * max_boost
        if for_together and orig_n > 1 and all_any:
            ratio = len(live_items) / float(orig_n)
            if ratio < 0.5:
                eff_fw *= max(0.25, ratio)
        if eff_fw > 0:
            f_cands.append((fid, eff_fw, live_items))
    if not f_cands:
        return None
    if len(f_cands) == 1:
        p_fid, _, p_items = f_cands[0]
    else:
        tot = sum(w for _, w, _ in f_cands)
        if tot <= 0:
            return None
        pt = rng.random() * tot
        p_fid, _, p_items = f_cands[-1]
        for row in f_cands:
            pt -= row[1]
            if pt <= 0:
                p_fid, _, p_items = row
                break
    it_tot = sum(w for _, w in p_items if w > 0)
    if it_tot <= 0:
        return None
    pt = rng.random() * it_tot
    p_iid = p_items[-1][0]
    for iid, w in p_items:
        if w > 0:
            pt -= w
            if pt <= 0:
                p_iid = iid
                break
    if lock_frame:
        used_f.add(p_fid)
    used_i.add(p_iid)
    return p_fid, p_iid


def pool_outlook(frames, history, date_text, labels, sims=240, home="", ctx=None, world=None, night_ctx=None, archive=None) -> dict:
    f_list, day = (frames if frames is not None else default_frames()), datetime.date.fromisoformat(str(date_text)[:10])
    now_dt = ctx["start"] if (isinstance(ctx, dict) and isinstance(ctx.get("start"), datetime.datetime)) else datetime.datetime.combine(day, datetime.time(12, 0))
    hist = (ctx.get("_hist") if isinstance(ctx, dict) else None) or scan_world_history(world, f_list, str(date_text), labels=labels, archive=archive, now_dt=now_dt)
    day_ctx = dict(ctx, _hist=hist) if isinstance(ctx, dict) else ctx
    night_ctx = dict(night_ctx, _hist=hist) if isinstance(night_ctx, dict) else day_ctx
    rng, n_sims = random.Random(f"outlook_v2:{date_text}:{now_dt.strftime('%H')}"), max(1, int(sims))
    f_hits, i_hits = {b: collections.Counter() for b in labels}, {b: collections.Counter() for b in labels}
    reg_cats = {"place", "livelihood", "interaction", "cabin", "maintenance", "hoori"}
    tog_cats = reg_cats | {"mood", "weather"}
    label_items = list(labels.items())

    # 预计算白天/夜间两个切片的静态候选池（400 次模拟中门禁/天气/冷却完全不变，提取到循环外一次算清）
    slices = []
    for cur_ctx, is_n in ((day_ctx, False), (night_ctx, True)):
        tog_done = any(r.get("kind") == "together" and bool(r.get("night")) == is_n for rows in (hist.get("today_used") or {}).values() for r in rows)
        tog_pre = [] if tog_done else _precompute_outlook_pools(f_list, "", "", home, cur_ctx, hist, night=is_n, for_together=True, categories=tog_cats)
        bot_pools = {}
        for bot, name in label_items:
            bot_pools[bot] = (
                _precompute_outlook_pools(f_list, bot, name, home, cur_ctx, hist, night=is_n, categories={"mood"}),
                _precompute_outlook_pools(f_list, bot, name, home, cur_ctx, hist, night=is_n, categories={"weather"}),
                _precompute_outlook_pools(f_list, bot, name, home, cur_ctx, hist, night=is_n, categories=reg_cats),
                _precompute_outlook_pools(f_list, bot, name, home, cur_ctx, hist, night=is_n, categories={"idle"}),
            )
        slices.append((tog_pre, bot_pools))

    multi_bot = len(label_items) > 1
    bot_keys = [b for b, _ in label_items]
    bot_keys_rev = list(reversed(bot_keys))
    for _ in range(n_sims):
        for tog_pre, bot_pools in slices:
            used_f: set[str] = set()
            used_i: set[str] = set()
            if tog_pre:
                picked = _pick_precomputed(tog_pre, rng, used_f, used_i, for_together=True, lock_frame=True)
                if picked is not None:
                    tfid, tiid = picked
                    for b in bot_keys:
                        f_hits[b][tfid] += 1
                        i_hits[b][tiid] += 1
            order = bot_keys_rev if (multi_bot and rng.random() < 0.5) else bot_keys
            for b in order:
                mood_p, wx_p, reg_p, idle_p = bot_pools[b]
                fh, ih = f_hits[b], i_hits[b]
                if mood_p:
                    p = _pick_precomputed(mood_p, rng, used_f, used_i, lock_frame=False)
                    if p is not None:
                        fh[p[0]] += 1; ih[p[1]] += 1
                if wx_p:
                    # 严格对应 draw_window：先判断是否有非 excluded 候选项，再以 0.65 概率抽
                    has_wx = any(fid not in used_f and any(iid not in used_i for iid, *_ in im) for fid, _, _, im in wx_p)
                    if has_wx and rng.random() < 0.65:
                        p = _pick_precomputed(wx_p, rng, used_f, used_i, lock_frame=True)
                        if p is not None:
                            fh[p[0]] += 1; ih[p[1]] += 1
                if reg_p:
                    avail_cnt = sum(1 for fid, _, _, im in reg_p if fid not in used_f and any(iid not in used_i for iid, *_ in im))
                    n_pick = min(1, avail_cnt) if avail_cnt <= 2 else min(WINDOW_FRAME_PICK, avail_cnt)
                    for _k in range(n_pick):
                        p = _pick_precomputed(reg_p, rng, used_f, used_i, lock_frame=True)
                        if p is None:
                            break
                        fh[p[0]] += 1; ih[p[1]] += 1
                if idle_p:
                    i_fid, _, _, i_meta = idle_p[0]
                    if i_fid not in used_f:
                        rem = [(iid, w) for iid, w, _, _ in i_meta if iid not in used_i and w > 0]
                        for _k in range(min(WINDOW_IDLE_PICK, len(rem))):
                            it_tot = sum(w for _, w in rem)
                            if it_tot <= 0:
                                break
                            pt = rng.random() * it_tot
                            p_iid = rem[-1][0]
                            for iid, w in rem:
                                pt -= w
                                if pt <= 0:
                                    p_iid = iid
                                    break
                            fh[i_fid] += 1; ih[p_iid] += 1
                            used_i.add(p_iid)
                            rem = [(x, w) for x, w in rem if x != p_iid]

    done_items, f_notes, today_used, bots_out = hist["done_items"], hist["frame_notes"], hist["today_used"], {}
    for bot, name in labels.items():
        frame_rows = []
        for fr in f_list:
            fid, f_sh = fr["id"], bool(fr.get("shared", True))
            f_ago, f_cnt14, f_cool, f_hard, fatigue, f_fresh = _frame_cool_metrics(fr, bot, hist)
            f_base, items_view, max_boost = _base_w(fr.get("w"), name), [], 1.0
            for it in fr.get("items") or ():
                iid, use_n = it["id"], str(it.get("time_slot") or "any") in ("night", "late")
                b_w, l_w, gates, notes = _eval_item_gates(fr, it, name, home, night_ctx if use_n else day_ctx, night=use_n, for_together=(it.get("mode") == "together"))
                i_ago, i_cool, i_hard, i_fresh = _item_cool_metrics(fr, it, bot, hist, f_sh=f_sh)
                retired = bool(it.get("once") and iid in done_items)
                blocked = ("一次性已触发并退休" if retired else (next((m for _, _, m in gates if m), "门禁拦截") if gates else (f"子项硬冷中（距上次 {i_ago} 天 / 硬冷 {it.get('hard_cool')} 天）" if i_hard else "")))
                if not blocked and b_w > 0:
                    max_boost = max(max_boost, min(3.0, l_w / b_w))
                items_view.append({"id": iid, "base": round(b_w, 3), "now": round(0.0 if blocked else l_w * i_cool * i_fresh, 3), "cool": round(i_cool, 3), "days": i_ago, "retired": retired, "blocked": blocked, "boost": "；".join(notes), "chance": round(i_hits[bot][iid] / float(n_sims), 4)})
            frame_rows.append({"id": fid, "base": round(f_base, 3), "cool": round(f_cool, 3), "fatigue": round(fatigue, 3), "now": round(0.0 if f_hard else f_base * f_cool * fatigue * f_fresh * max_boost, 3), "days": f_ago, "cnt14": f_cnt14, "hard_blocked": f_hard, "chance": round(min(1.0, f_hits[bot][fid] / float(n_sims)), 4), "notes": f_notes.get(fid) or [], "items": items_view})
        bots_out[bot] = {"frames": frame_rows, "today": today_used.get(bot) or []}
    return {"date": str(date_text), "sims": n_sims, "bots": bots_out, "causal_counts": (day_ctx or {}).get("causal_counts") or {},
            "causal_thresholds": {"sea_work_trips": CAUSAL_SEA_WORK_TRIPS, "bad_weather_storms": CAUSAL_BAD_WEATHER_STORMS, "stove_hours": CAUSAL_STOVE_HOURS, "rough_outings": CAUSAL_ROUGH_OUTINGS}}

# ---------------------------------------------------------------- 日级天象底色与 SeedLog
def _cold_snap_start(home: str, history: dict | None = None) -> str:
    if isinstance(history, dict) and (snaps := sorted(str(d)[:10] for d, row in history.items() if isinstance(row, dict) and row.get("cold_snap"))):
        return snaps[0]
    return str((get_scenario(home).cold_snap_dates or {}).get("start") or "")
def _season(month: int, date_text: str = "", home: str = "", history: dict | None = None) -> str:
    if (snap := _cold_snap_start(home, history)) and str(date_text)[:10] >= snap and month == int(snap[5:7]):
        return "winter"
    return "spring" if month in (3, 4, 5) else ("summer" if month in (6, 7, 8) else ("autumn" if month in (9, 10, 11) else "winter"))
def _weather(date_text: str, prev_weather: str, rng: random.Random, home: str = "", history: dict | None = None) -> str:
    from . import weather as wm
    if (snap := _cold_snap_start(home, history)) and str(date_text)[:10] == snap:
        return "北风寒潮南下，一夜间急转成「寒风」"
    choices = WEATHER_BY_HOME.get(str(home or "").strip(), WEATHER_BY_SEASON)[_season(_safe(lambda: int(str(date_text)[5:7]), 1), date_text, home, history)]
    if not str(prev_weather or "").strip():
        return rng.choice(choices)
    prev = wm.day_kinds(str(prev_weather).strip())[0]
    if rng.random() < WEATHER_KEEP:
        return f"和昨天差不多（昨天是「{prev}」），可以有点小起伏"
    return f"昨天是「{prev}」，今天慢慢转成「{rng.choice([w for w in choices if w not in prev and prev not in w] or list(choices))}」（顺着昨天自然变过来，别一下子跳过去）"
def init_day_seed(date_text: str, labels=None, history=None, prev_weather: str = "", rng=None, meals_rng=None, home: str = "") -> dict:
    rng, history, labels = rng or random.Random(), history or {}, labels or {}
    prev_day = _safe(lambda: (datetime.date.fromisoformat(str(date_text)[:10]) - datetime.timedelta(days=1)).isoformat(), "")
    prev_tone = str((history.get(prev_day) or {}).get("tone") or "") if isinstance(history.get(prev_day), dict) else ""
    out = {"weather": _weather(date_text, prev_weather, rng, home=home, history=history), "tone": rng.choice([t for t in TONES if t != prev_tone] or list(TONES)),
           "moods": {bot: rng.choice(MOODS) for bot in labels}, "meals": draw_meals(date_text, history, meals_rng or random.Random(rng.randrange(1 << 63)), home=home), "accident": "", "foiled": []}
    if (snap := _cold_snap_start(home, history)) and str(date_text)[:10] >= snap:
        out["cold_snap"] = True
    return out
class SeedLog(_MtimeJsonStore):
    def load(self) -> dict:
        return self._read_cached(lambda p: d if isinstance(d := jsonio.load(p, {}, strict=True), dict) else {}, dict, copy_out=False)
    def _save_trim(self, data: dict) -> None:
        trimmed = {day: data[day] for day in sorted(data)[-SEED_KEEP_DAYS:]}
        self._write_cached(trimmed, trimmed)
    def save(self, date_text: str, seed: dict) -> None:
        data = dict(self.load())
        old = data.get(date_text) if isinstance(data.get(date_text), dict) else {}
        data[date_text] = {**old, **seed, "moods": {**(old.get("moods") or {}), **(seed.get("moods") or {})}}
        self._save_trim(data)
    def record_used(self, date_text: str, written_by_bot: dict, frames: list[dict] | None = None, foiled: list | None = None, archive: FrameArchive | None = None) -> bool:
        data = dict(self.load())
        record = copy.deepcopy(data.get(date_text) if isinstance(data.get(date_text), dict) else {})
        changed, used_foiled = False, set()
        for bot, entries in (written_by_bot or {}).items():
            for e in entries or ():
                if isinstance(orig := e.get("origin") if isinstance(e, dict) else None, dict):
                    okind, otext, fid = str(orig.get("kind") or ""), str(orig.get("text") or "").strip(), str(orig.get("frame") or "").strip()
                    if okind == "accident" and otext and not record.get("accident"):
                        record["accident"], changed = otext, True
                    elif okind == "foiled" and fid:
                        used_foiled.add((str(bot), fid))
        if foiled:
            f_rows = [x for x in (record.get("foiled") or ()) if isinstance(x, dict)]
            seen = {str(x.get("frame_id") or "") for x in f_rows}
            for f_item in foiled:
                if isinstance(f_item, dict) and (f_fid := str(f_item.get("frame_id") or "")) and (str(f_item.get("bot") or ""), f_fid) in used_foiled and f_fid not in seen:
                    f_rows.append({k: str(f_item.get(k) or "") for k in ("bot", "frame_id", "frame_name", "item_id", "want", "why")})
                    seen.add(f_fid); changed = True
            record["foiled"] = f_rows
        if changed:
            data[date_text] = record
            self._save_trim(data)
        return changed
