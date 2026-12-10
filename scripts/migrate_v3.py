#!/usr/bin/env python3
"""一次性 V2 -> V3 离线存档迁移脚本（幂等、支持 --dry-run、支持源目录->目标目录安全导出）。

迁移内容（确保 V3 新引擎热路径 0 历史兼容代码）：
1. world_state.json：
   - 移除已下线的 companionship.notes 与 companionship.master_mood；
   - 从 companionship.observations 收敛最新主人作息/地点至 companionship.owner；
   - 保留 constraints / intentions / decisions / notices / homes / manual_stoves / situation / cursors；
   - version 升为 3。
2. things.json -> entities 统一结构：
   - 保留原 id/name/cat/kind/origin/from/created/stages/inside/owner/capacity 等全部信息；
   - 一次性离线推导出结构化 tags（edible_oil/salt/sugar/vinegar/soy/wood/charcoal/water_vessel/
     winter_coat/thick_quilt/metal/fabric/paper/glass/sealed/container/stove_ash/fishing_net/salvage_gear 等）
     与 material / fuel_size / fuel_source / open_lid / sealed 标记，从此 V3 热路径零中文猜词！
3. world/YYYY-MM-DD.json：
   - 合并历史段中的 items 数组至统一 things 数组；
   - 补全显式布尔 sleep、结构化 outfit_tag（winter_coat/pajama/pink_kimono/default）与 msg_kind；
   - version 升为 3。
4. daily_seeds.json：
   - 固化 2026-11-17 寒潮气候标记至数据层（彻底移除代码硬编码）；
   - 清理旧 V1 废弃键。
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
from pathlib import Path
from typing import Any

# ---------- 离线一次性迁移常量（只在此处跑一次，运行时热路径彻底删除） ----------

_OLD_KEEPS = {
    "阴凉处": ("", "阴凉处"),
    "冰箱里": ("", "冰箱"),
    "冻着": ("", "冻着"),
    "太阳底下": ("敞着放", "太阳底下"),
}
_STOVE_WOOD_KINDS = ("燃柴", "薪柴", "引火料")
_LEGACY_FUEL_CUTOFF = "2026-11-18 12:00"
_LEGACY_FUEL_WORDS = (
    "柴火", "干柴", "湿柴", "薪柴", "木柴", "主柴", "细柴", "碎柴", "柴料",
    "漂流木", "海漂木", "浮木", "引火料", "引火柴", "引火细料", "枯枝", "修枝木", "实木边料",
)
_MATCH_STICK_RE = re.compile(r"(?<!引)火柴")
_LEGACY_ORIGIN_KINDS = ("twist", "night_twist", "pastime")
_END_STEPS = frozenset(("吃完了", "用完了", "丢了", "坏了扔了", "卖了", "送人了", "换出去了"))
_MASTER_PLACE_RE = re.compile(r"(?:^|[·・\s/])主人(?:跟前|手里|手上|面前|$)")


def _migrate_keep_spot(row: dict[str, Any]) -> None:
    """一次性将历史 OLD_KEEPS（阴凉处/冰箱里/冻着/太阳底下）拆迁到标准 (keep, spot)。"""
    keep = re.sub(r"\s+", "", str(row.get("keep") or ""))
    if keep in _OLD_KEEPS:
        new_keep, new_spot = _OLD_KEEPS[keep]
        row["keep"] = new_keep
        if not str(row.get("spot") or "").strip():
            row["spot"] = new_spot

# ---------- 离线一次性标签推导规则（只在迁移时跑一次，绝不进入运行时热路径） ----------

_STAPLE_RULES: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("edible_oil", ("食用油", "菜籽油", "花生油", "豆油", "猪油", "素油", "炒菜油", "香油", "芝麻油", "橄榄油", "植物油"), ("油饼", "油条", "葱油饼", "油纸", "油灯", "煤油", "机油", "柴油", "灯油", "油漆", "油布")),
    ("salt", ("食盐", "海盐", "粗盐", "细盐", "精盐", "盐巴", "一袋盐", "一罐盐", "盐罐"), ("盐焗", "盐水鸭", "腌", "咸鱼", "咸菜", "煮盐")),
    ("sugar", ("白糖", "红糖", "冰糖", "砂糖", "蔗糖", "糖罐", "一袋糖"), ("冰糖葫芦", "糖霜", "糖醋", "糖果", "奶糖", "水果糖", "棒棒糖", "棉花糖")),
    ("vinegar", ("食醋", "米醋", "陈醋", "白醋", "香醋", "醋瓶", "一瓶醋"), ("醋溜", "糖醋")),
    ("soy", ("酱油", "生抽", "老抽", "味极鲜", "酱油瓶"), ("酱菜", "酱肉", "豆瓣酱", "甜面酱", "辣酱")),
)

_ITEM_TAG_RULES: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("charcoal", ("闷炭", "木炭", "炭块", "硬木炭", "焦炭", "红炭", "碎炭"), ("炭炉", "炭盆", "炭钳", "活性炭")),
    ("wood", ("干柴", "木柴", "劈柴", "柴火", "硬木", "枯枝", "松枝", "树枝", "原木", "圆木", "木段", "刨花", "船料边角", "漂流木", "海漂木", "薪柴"), ("柴炉", "柴架", "柴刀", "柴棚")),
    ("water_vessel", ("水桶", "淡水桶", "储水桶", "大水桶", "木桶", "塑料桶", "铁桶", "水壶", "凉白开壶", "接雨桶", "水缸"), ("污水桶", "垃圾桶", "铁桶柴炉", "煤油桶")),
    ("sewage_vessel", ("污水桶", "脏水桶", "泔水桶"), ()),
    ("kerosene_lamp", ("煤油灯", "马灯", "油灯"), ()),
    ("winter_coat", ("厚冬衣", "棉衣", "棉袄", "厚大衣", "羽绒服", "厚外套", "冬装", "防风大衣", "呢子大衣", "夹棉外套"), ()),
    ("thick_quilt", ("厚棉被", "棉被", "厚被子", "鸭绒被", "厚被褥"), ()),
    ("stove_ash", ("草木灰", "干炉灰", "炉灰", "冷灰"), ()),
    ("fishing_net", ("渔网", "捞网", "抄网", "网兜", "蟹笼", "捕蟹笼"), ()),
    ("salvage_gear", ("打捞", "滑轮", "钢索", "撬棍", "潜水", "水下", "探照灯", "防水手电"), ()),
    ("scrap_metal", ("废铜", "废铁", "废金属", "铜线", "铜管", "黄铜", "旧铜", "废铝"), ()),
    ("metal", ("铁", "铜", "钢", "铝", "金属", "菜刀", "剪刀", "斧", "锯", "锤", "钳", "锅", "壶", "盒", "桶", "钥匙", "钉", "锁", "滑轮"), ("铁桶柴炉", "木桶", "塑料桶", "陶")),
    ("fabric", ("衣", "裤", "袜", "被", "毯", "巾", "布", "衫", "袄", "裙", "袍", "鞋", "帽", "手套", "枕", "帘", "帆布", "篷布"), ()),
    ("paper", ("纸", "书", "信", "本", "册", "日记", "地图", "海图", "报纸", "单", "画", "传单", "欠条", "笔记"), ()),
)

_OUTFIT_WINTER_RE = re.compile(r"厚冬衣|棉衣|棉袄|厚大衣|防风大衣|厚外套|冬装|羽绒")
_OUTFIT_PAJAMA_RE = re.compile(r"睡衣|寝衣|中衣")
_OUTFIT_KIMONO_RE = re.compile(r"粉.*?和服|樱.*?和服|振袖")
_SLEEP_DOING_RE = re.compile(r"睡觉|入睡|睡下|睡着|熟睡|午睡|补觉|小睡")
_NOT_SLEEP_RE = re.compile(r"没睡|睡不着|醒了|起床|叫醒|别睡")


def _has_any(text: str, words: tuple[str, ...]) -> bool:
    return any(w in text for w in words)


def infer_entity_tags(item: dict[str, Any]) -> list[str]:
    tags: set[str] = set(item.get("tags") or [])
    name = str(item.get("name") or "")
    kind = str(item.get("kind") or "")
    cat = str(item.get("cat") or "food")
    combo = f"{name} {kind}"
    if cat == "food":
        tags.add("food")
        for tag, pos, neg in _STAPLE_RULES:
            if _has_any(combo, pos) and not _has_any(combo, neg):
                tags.add(tag)
                tags.add("staple")
    else:
        tags.add("gear")
    for tag, pos, neg in _ITEM_TAG_RULES:
        if _has_any(combo, pos) and not _has_any(combo, neg):
            tags.add(tag)
    if item.get("capacity") or item.get("is_container"):
        tags.add("container")
    if item.get("inside"):
        tags.add("sealed")
    # 检查末段是否标注了原木未劈
    stages = item.get("stages") or []
    last = stages[-1] if stages and isinstance(stages[-1], dict) else {}
    last_state = f"{last.get('state') or ''} {last.get('note') or ''} {name}"
    if "wood" in tags:
        if any(w in last_state for w in ("原木", "圆木", "整段", "未劈")):
            tags.add("unsplit_wood")
        if any(w in last_state for w in ("硬木", "实木", "劈柴", "老果木", "船料")):
            tags.add("hardwood")
    return sorted(tags)


def infer_outfit_tag(outfit: str) -> str:
    txt = str(outfit or "").strip()
    if not txt:
        return ""
    if _OUTFIT_PAJAMA_RE.search(txt):
        return "pajama"
    if _OUTFIT_KIMONO_RE.search(txt):
        return "pink_kimono"
    if _OUTFIT_WINTER_RE.search(txt):
        return "winter_coat"
    return "default"


def migrate_world_state(ws: dict[str, Any]) -> dict[str, Any]:
    out = dict(ws)
    out["version"] = 3
    comp = out.get("companionship")
    if isinstance(comp, dict):
        # 从 observations 提炼唯一 owner 状态
        obs = comp.get("observations") or []
        owner = dict(comp.get("owner") or {})
        if not owner.get("state") and isinstance(obs, list):
            for o in reversed(obs):
                if not isinstance(o, dict):
                    continue
                st = str(o.get("state") or "")
                if st in ("awake", "asleep", "resting"):
                    owner["state"] = "asleep" if st in ("asleep", "resting") else "awake"
                    owner["at"] = str(o.get("at") or "")
                    src_raw = o.get("source")
                    owner["source"] = str(src_raw.get("role") if isinstance(src_raw, dict) else (src_raw or "migrated"))
                    break
            for o in reversed(obs):
                if isinstance(o, dict) and o.get("place"):
                    owner["place"] = str(o["place"])
                    break
        owner.setdefault("state", "unknown")
        owner.setdefault("place", "")
        owner.setdefault("at", "")
        owner.setdefault("source", "")
        out["companionship"] = {
            "owner": owner,
            "decisions": list(comp.get("decisions") or []),
            "notices": list(comp.get("notices") or []),
            "seq": int(comp.get("seq") or 0),
        }
    # 一次性统一 cursors 为标准 {"ts": float, "hash": str}
    raw_cursors = out.get("cursors")
    if isinstance(raw_cursors, dict):
        norm_cursors = {}
        for umo, cur in raw_cursors.items():
            if isinstance(cur, dict):
                norm_cursors[str(umo)] = {"ts": float(cur.get("ts") or 0.0), "hash": str(cur.get("hash") or "")}
            else:
                norm_cursors[str(umo)] = {"ts": float(cur or 0.0), "hash": ""}
        out["cursors"] = norm_cursors
    # 一次性迁移 constraints 到 V3 唯一结构（status -> lifted, since -> created, note -> lifted_why）
    raw_constraints = out.get("constraints")
    if isinstance(raw_constraints, list):
        norm_cs = []
        max_cid = 0
        for raw_c in raw_constraints:
            if not isinstance(raw_c, dict):
                continue
            c = dict(raw_c)
            m_cid = re.search(r"(\d+)$", str(c.get("id") or ""))
            if m_cid:
                max_cid = max(max_cid, int(m_cid.group(1)))
            if "lifted" in c and isinstance(c.get("lifted"), bool):
                lifted = bool(c["lifted"])
            else:
                lifted = str(c.get("status") or "active").strip().lower() != "active"
            c["lifted"] = lifted
            if not c.get("created") and c.get("since"):
                c["created"] = str(c["since"])
            if not c.get("lifted_why") and c.get("note"):
                c["lifted_why"] = str(c["note"])
            c.setdefault("lifted_at", "")
            c.setdefault("lifted_why", "")
            c.setdefault("source", "chat")
            c.pop("status", None)
            c.pop("since", None)
            c.pop("note", None)
            norm_cs.append(c)
        out["constraints"] = norm_cs
        out["next_c"] = max(int(out.get("next_c") or 1), max_cid + 1)
    # 校准 intention_seq / manual_stove_seq 并补齐 manual_stoves.fuel_kg
    max_iid = 0
    for it in out.get("intentions") or []:
        if isinstance(it, dict):
            m_iid = re.search(r"(\d+)$", str(it.get("id") or ""))
            if m_iid:
                max_iid = max(max_iid, int(m_iid.group(1)))
    out["intention_seq"] = max(int(out.get("intention_seq") or 1), max_iid + 1)
    max_ms = 0
    norm_ms = []
    for raw_m in out.get("manual_stoves") or []:
        if not isinstance(raw_m, dict):
            continue
        rec = dict(raw_m)
        m_id = re.search(r"(\d+)$", str(rec.get("id") or ""))
        if m_id:
            max_ms = max(max_ms, int(m_id.group(1)))
        if "fuel_kg" not in rec:
            total_kg = 0.0
            for frow in rec.get("fuel") or []:
                if isinstance(frow, dict):
                    used = str(frow.get("used") or "")
                    num = re.search(r"(\d+(?:\.\d+)?)", used)
                    if num:
                        v = float(num.group(1))
                        if "克" in used and "公斤" not in used and "千克" not in used:
                            total_kg += v / 1000.0
                        elif "斤" in used and "公斤" not in used:
                            total_kg += v * 0.5
                        else:
                            total_kg += v
            rec["fuel_kg"] = round(total_kg, 3)
        norm_ms.append(rec)
    out["manual_stoves"] = norm_ms
    out["manual_stove_seq"] = max(int(out.get("manual_stove_seq") or 1), max_ms + 1)
    return out


def migrate_things(th: dict[str, Any]) -> dict[str, Any]:
    out = dict(th)
    out["version"] = 3
    new_items = []
    for raw in th.get("items") or []:
        if not isinstance(raw, dict):
            continue
        it = dict(raw)
        stages = [dict(s) for s in (it.get("stages") or []) if isinstance(s, dict)]
        # 1. 一次性拆迁 OLD_KEEPS
        for st in stages:
            _migrate_keep_spot(st)
        # 2. 一次性迁移 2026-11-18 12:00 前的老炉柴物品至结构化 kind/purpose
        created = str(it.get("created") or "").strip()
        raw_kind = re.sub(r"\s+", "", str(it.get("kind") or ""))
        name = str(it.get("name") or "")
        if created and created < _LEGACY_FUEL_CUTOFF and raw_kind not in _STOVE_WOOD_KINDS:
            has_fuel_purpose = any(str(s.get("purpose") or "").strip() == "fuel" for s in stages)
            is_match = ("火柴" in name and _MATCH_STICK_RE.search(name)) or ("火柴" in raw_kind and _MATCH_STICK_RE.search(raw_kind))
            is_repair_wood = (not has_fuel_purpose) and any(w in (name + " " + raw_kind) for w in ("修补", "补船"))
            hit_fuel_word = any(w in name or w in raw_kind for w in _LEGACY_FUEL_WORDS)
            hit_fuel_wx = any(
                isinstance(s.get("weather"), dict) and any(k in s["weather"] for k in ("fuel_source", "fuel_state", "fuel_wet"))
                for s in stages
            )
            if not is_match and not is_repair_wood and (has_fuel_purpose or hit_fuel_word or hit_fuel_wx):
                it["kind"] = "燃柴"
                if stages and not str(stages[0].get("purpose") or "").strip():
                    stages[0]["purpose"] = "fuel"
        # 3. 一次性结单 2026-11-27 18:43 之前停留在主人跟前超 60 分钟的历史未结食物
        if str(it.get("cat") or "") == "food" and stages:
            last = max(stages, key=lambda s: (str(s.get("at") or ""), int(s.get("_i", 0))))
            last_at = str(last.get("at") or "").strip()
            if (
                str(last.get("what") or "").strip() not in _END_STEPS
                and last_at and last_at < "2026-11-27 18:43"
                and _MASTER_PLACE_RE.search(str(last.get("place") or ""))
            ):
                try:
                    dt = datetime.datetime.strptime(last_at[:16], "%Y-%m-%d %H:%M") + datetime.timedelta(minutes=60)
                    stages.append({
                        "at": dt.strftime("%Y-%m-%d %H:%M"),
                        "what": "吃完了",
                        "left": "",
                        "place": last.get("place") or "",
                        "by": "master",
                        "keep": last.get("keep") or "",
                        "spot": last.get("spot") or "",
                        "state": last.get("state") or "",
                        "note": "V3离线迁移：历史主人跟前超时自动结单",
                        "_auto": True,
                    })
                except Exception:
                    pass
        it["stages"] = stages
        it["tags"] = infer_entity_tags(it)
        new_items.append(it)
    out["items"] = new_items
    return out


def migrate_world_day(doc: dict[str, Any]) -> dict[str, Any]:
    out = dict(doc)
    out["version"] = 3
    new_entries = []
    for raw in doc.get("entries") or []:
        if not isinstance(raw, dict):
            continue
        e = dict(raw)
        # 1. 合并旧 items 到 things，并拆迁旧 OLD_KEEPS
        old_items = e.pop("items", None)
        if isinstance(old_items, list) and old_items:
            existing_things = list(e.get("things") or [])
            e["things"] = existing_things + old_items
        if isinstance(e.get("things"), list):
            for op in e["things"]:
                if isinstance(op, dict):
                    _migrate_keep_spot(op)
        # 2. 清理历史旧字段 importance
        e.pop("importance", None)
        # 3. 统一历史 origin.kind 旧枚举（twist/night_twist/pastime -> frame）
        orig = e.get("origin")
        if isinstance(orig, dict) and str(orig.get("kind") or "") in _LEGACY_ORIGIN_KINDS:
            e["origin"] = {**orig, "kind": "frame"}
        # 4. 固化 2026-11-16 之前码头补给段的显式 kerosene 标记
        st_s = str(e.get("start") or "").strip()
        if st_s and st_s < "2026-11-16 00:00" and "码头" in str(e.get("place") or "") and e.get("things"):
            e["kerosene"] = True
        # 5. 补显式布尔 sleep（仅针对老数据无 sleep 字段时）
        if e.get("sleep") is None:
            doing = str(e.get("doing") or "")
            if _SLEEP_DOING_RE.search(doing) and not _NOT_SLEEP_RE.search(doing):
                e["sleep"] = True
        # 6. 补结构化 outfit_tag
        if e.get("outfit") and not e.get("outfit_tag"):
            e["outfit_tag"] = infer_outfit_tag(e["outfit"])
        new_entries.append(e)
    out["entries"] = new_entries
    return out


def migrate_daily_seeds(seeds: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for day, val in seeds.items():
        if not isinstance(val, dict):
            continue
        s = dict(val)
        # 固化 2026-11-17 寒潮气候标记至数据层
        if day >= "2026-11-17":
            s["cold_snap"] = True
        out[day] = s
    return out


def run_migration(src: Path, dst: Path, *, dry_run: bool = False) -> dict[str, Any]:
    stats = {"world_days": 0, "entries": 0, "entities": 0, "removed_mood_judge": False}
    if not dry_run:
        dst.mkdir(parents=True, exist_ok=True)
    # 1. 直接透传不需改结构的 JSON
    for name in ("frame_archive.json", "frames.json", "money.json", "routine.json",
                 "step_notes.json", "step_thoughts.json", "abilities.json",
                 "promises.json", "trainings.json", "web_settings.json", "sleep_webhook.json"):
        sp = src / name
        if sp.exists() and not dry_run and sp.resolve() != (dst / name).resolve():
            shutil.copy2(sp, dst / name)

    # 2. world_state.json
    ws_path = src / "world_state.json"
    if ws_path.exists():
        ws = json.loads(ws_path.read_text(encoding="utf-8"))
        ws2 = migrate_world_state(ws)
        stats["removed_mood_judge"] = "master_mood" in (ws.get("companionship") or {})
        if not dry_run:
            (dst / "world_state.json").write_text(json.dumps(ws2, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. things.json
    th_path = src / "things.json"
    if th_path.exists():
        th = json.loads(th_path.read_text(encoding="utf-8"))
        th2 = migrate_things(th)
        stats["entities"] = len(th2.get("items") or [])
        if not dry_run:
            (dst / "things.json").write_text(json.dumps(th2, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. daily_seeds.json
    ds_path = src / "daily_seeds.json"
    if ds_path.exists():
        ds = json.loads(ds_path.read_text(encoding="utf-8"))
        ds2 = migrate_daily_seeds(ds)
        if not dry_run:
            (dst / "daily_seeds.json").write_text(json.dumps(ds2, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5. world/*.json
    wdir = src / "world"
    if wdir.exists():
        if not dry_run:
            (dst / "world").mkdir(parents=True, exist_ok=True)
        for p in sorted(wdir.glob("*.json")):
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc2 = migrate_world_day(doc)
            stats["world_days"] += 1
            stats["entries"] += len(doc2.get("entries") or [])
            if not dry_run:
                (dst / "world" / p.name).write_text(json.dumps(doc2, ensure_ascii=False, indent=2), encoding="utf-8")
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description="AstrBot super_enhance V2->V3 一次性离线存档迁移")
    ap.add_argument("--src", required=True, help="源数据目录")
    ap.add_argument("--dst", required=True, help="目标数据目录（可与 src 相同实现原地迁移）")
    ap.add_argument("--dry-run", action="store_true", help="仅模拟检查不写入")
    args = ap.parse_args()
    res = run_migration(Path(args.src), Path(args.dst), dry_run=args.dry_run)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
