"""世界线单次扫盘索引层（WorldIndex）。

按 world.revision() 做版本缓存，单次遍历近 N 天 world.entries() + manual_stoves，
一次性产出所有子系统共用的结构化索引：
- stove_tracks：统一炉火区间（彻底消除 weather/things/heat/variety 四套口径分裂）
- lamp_spans / kerosene_pickups：煤油灯消耗与补给领取（供 supply.py）
- water_events：打水/接雨水事件（供 weathering.py / scenarios/seaside.py）
- entity_ops：按时间排序的全部实体操作流（供 entities.py）
- stove_union_hours_by_day / sea_trips_by_day / maint_anchors / frame_history（供 variety.py / view.py）
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any

from .world import is_event, parse_time, real_stop, stove_active_in_entry


@dataclass(frozen=True)
class StoveTrack:
    stove: str          # "wood" | "charcoal"
    start: datetime.datetime
    end: datetime.datetime
    fuel_kg: float = 0.0
    who: str = ""
    source: str = "world"   # "world" | "manual"
    entry_id: str = ""


@dataclass(frozen=True)
class LampSpan:
    start: datetime.datetime
    end: datetime.datetime
    who: str = ""
    entry_id: str = ""


@dataclass
class WorldIndex:
    revision: int
    anchor_day: str
    window_days: int
    stove_tracks: list[StoveTrack] = field(default_factory=list)
    lamp_spans: list[LampSpan] = field(default_factory=list)
    kerosene_pickups: list[datetime.datetime] = field(default_factory=list)
    store_kerosene_refills: list[datetime.datetime] = field(default_factory=list)
    water_fetches: list[dict[str, Any]] = field(default_factory=list)
    entity_ops: list[dict[str, Any]] = field(default_factory=list)
    stove_union_hours_by_day: dict[str, float] = field(default_factory=dict)
    sea_trips_by_day: dict[str, list[datetime.datetime]] = field(default_factory=dict)
    frame_records: list[dict[str, Any]] = field(default_factory=list)
    last_maint_by_item: dict[str, datetime.datetime] = field(default_factory=dict)

    # ---------- 便捷查询接口 ----------

    def stove_tracks_between(
        self,
        start: datetime.datetime,
        end: datetime.datetime,
        *,
        stove: str = "",
    ) -> list[StoveTrack]:
        s = start.replace(tzinfo=None)
        e = end.replace(tzinfo=None)
        out: list[StoveTrack] = []
        for tr in self.stove_tracks:
            if stove and tr.stove != stove:
                continue
            if tr.end <= s or tr.start >= e:
                continue
            out.append(tr)
        return out

    def has_stove_within(self, moment: datetime.datetime, *, hours: float, stove: str = "wood") -> bool:
        flat = moment.replace(tzinfo=None)
        cutoff = flat - datetime.timedelta(hours=float(hours))
        return any(tr.stove == stove and tr.start <= flat and tr.end >= cutoff for tr in self.stove_tracks)

    def count_stove_within(self, moment: datetime.datetime, *, hours: float, stove: str = "wood") -> int:
        flat = moment.replace(tzinfo=None)
        cutoff = flat - datetime.timedelta(hours=float(hours))
        return sum(1 for tr in self.stove_tracks if tr.stove == stove and tr.start <= flat and tr.end >= cutoff)

    def has_water_fetch_within(self, moment: datetime.datetime, *, hours: float = 36.0) -> bool:
        flat = moment.replace(tzinfo=None)
        cutoff = flat - datetime.timedelta(hours=float(hours))
        return any(cutoff <= ev["at"] <= flat for ev in self.water_fetches)

    def union_lamp_hours(self, start: datetime.datetime, end: datetime.datetime) -> float:
        """同一时段两人共用一盏煤油灯，按区间并集计算真实点灯小时数。"""
        s = start.replace(tzinfo=None)
        e = end.replace(tzinfo=None)
        spans: list[tuple[datetime.datetime, datetime.datetime]] = []
        for sp in self.lamp_spans:
            a = max(s, sp.start)
            b = min(e, sp.end)
            if b > a:
                spans.append((a, b))
        return _union_hours(spans)

    def wood_union_hours_since(self, since: datetime.datetime, until: datetime.datetime) -> float:
        s = since.replace(tzinfo=None)
        e = until.replace(tzinfo=None)
        spans = []
        for tr in self.stove_tracks:
            if tr.stove != "wood":
                continue
            a = max(s, tr.start)
            b = min(e, tr.end)
            if b > a:
                spans.append((a, b))
        return _union_hours(spans)


def _union_hours(spans: list[tuple[datetime.datetime, datetime.datetime]]) -> float:
    if not spans:
        return 0.0
    spans.sort(key=lambda x: x[0])
    total_sec = 0.0
    cur_s, cur_e = spans[0]
    for a, b in spans[1:]:
        if a <= cur_e:
            cur_e = max(cur_e, b)
        else:
            total_sec += (cur_e - cur_s).total_seconds()
            cur_s, cur_e = a, b
    total_sec += (cur_e - cur_s).total_seconds()
    return total_sec / 3600.0


def _merge_day_wood_hours(tracks: list[StoveTrack]) -> dict[str, float]:
    by_day: dict[str, list[tuple[datetime.datetime, datetime.datetime]]] = {}
    for tr in tracks:
        if tr.stove != "wood" or tr.end <= tr.start:
            continue
        cur = tr.start
        while cur < tr.end:
            day_end = datetime.datetime.combine(cur.date() + datetime.timedelta(days=1), datetime.time.min)
            seg_end = min(tr.end, day_end)
            by_day.setdefault(cur.date().isoformat(), []).append((cur, seg_end))
            cur = seg_end
    return {d: round(_union_hours(sp), 3) for d, sp in by_day.items()}


_INDEX_CACHE: dict[tuple[int, str, int], WorldIndex] = {}


def get_world_index(world, now: datetime.datetime, *, window_days: int = 32) -> WorldIndex:
    """获取或构建按 (world.revision, anchor_day, window_days) 缓存的 WorldIndex。"""
    flat = now.replace(tzinfo=None)
    anchor_day = flat.date().isoformat()
    rev = int(world.revision()) if hasattr(world, "revision") else 0
    cache_key = (id(world), rev, anchor_day, int(window_days))
    cached = _INDEX_CACHE.get(cache_key)
    if cached is not None:
        return cached

    idx = _build_world_index(world, flat, window_days=int(window_days), rev=rev)
    # 保持小缓存避免内存泄漏
    if len(_INDEX_CACHE) > 24:
        _INDEX_CACHE.clear()
    _INDEX_CACHE[cache_key] = idx
    return idx


def _build_world_index(world, flat: datetime.datetime, *, window_days: int, rev: int) -> WorldIndex:
    start_day = flat.date() - datetime.timedelta(days=window_days)
    end_day = flat.date() + datetime.timedelta(days=1)
    idx = WorldIndex(revision=rev, anchor_day=flat.date().isoformat(), window_days=window_days)

    cur_d = start_day
    while cur_d <= end_day:
        day_str = cur_d.isoformat()
        for e in world.entries(day_str):
            if real_stop(e):
                # 中途打断但已经点过灯的段（非 stop_at_step<=0）按实际 [start, end] 扣煤油
                stop_step = e.get("stop_at_step")
                if e.get("lamp") is True and str(e.get("who") or "") != "master" and not (isinstance(stop_step, int) and stop_step <= 0):
                    st_l, en_l = parse_time(e.get("start")), parse_time(e.get("end"))
                    if st_l is not None and en_l is not None and en_l > st_l:
                        idx.lamp_spans.append(LampSpan(start=st_l, end=en_l, who=str(e.get("who") or ""), entry_id=str(e.get("id") or "")))
                continue
            st = parse_time(e.get("start"))
            if st is None:
                continue
            en = parse_time(e.get("end")) if e.get("end") else None
            eff_end = en if (en is not None and en > st) else (st + datetime.timedelta(minutes=45) if not is_event(e) else st)
            eid = str(e.get("id") or "")
            who = str(e.get("who") or "")

            # 1. 炉火
            stove = stove_active_in_entry(e)
            if stove and eff_end > st:
                idx.stove_tracks.append(StoveTrack(
                    stove=stove,
                    start=st,
                    end=eff_end,
                    fuel_kg=float(e.get("fuel_kg") or 0.0),
                    who=who,
                    source="world",
                    entry_id=eid,
                ))

            # 2. 煤油灯与煤油补给（区分补给船整桶 vs 杂货铺小壶，时间点取 end 或 start）
            if e.get("lamp") is True and eff_end > st:
                idx.lamp_spans.append(LampSpan(start=st, end=eff_end, who=who, entry_id=eid))
            if who != "master":
                k_moment = en if en is not None else st
                orig_d = e.get("origin") if isinstance(e.get("origin"), dict) else {}
                has_supply_th = any(
                    isinstance(t, dict) and any(k in str(t.get("origin") or "") for k in ("补给船", "配给"))
                    for t in (e.get("things") or ())
                )
                place_s, doing_s = str(e.get("place") or ""), str(e.get("doing") or "")
                is_store_k = False
                if e.get("kerosene") is True:
                    if str(orig_d.get("text") or "") == "拎着空油壶去坡上杂货铺打回一壶煤油，顺手带了一小盒火柴" or str(e.get("kerosene_source") or "").strip().lower() == "store":
                        is_store_k = True
                    elif "补给船" not in (place_s + doing_s) and not has_supply_th:
                        if any(k in place_s for k in ("杂货铺", "集市", "商店街", "旧衣铺", "小铺", "商店", "铺子", "货铺", "五金")) or any(
                            k in doing_s for k in ("小壶", "一壶", "打回一壶", "换回一壶", "杂货铺", "小铺", "换了点煤油", "换煤油", "打煤油", "买煤油")
                        ):
                            is_store_k = True
                        elif any(isinstance(op, dict) and str(op.get("kind") or "").strip().lower() in ("spend", "debt_add") for op in (e.get("money") or ())):
                            is_store_k = True
                    if is_store_k:
                        idx.store_kerosene_refills.append(k_moment)
                    else:
                        idx.kerosene_pickups.append(k_moment)
                elif has_supply_th or (k_moment < datetime.datetime(2026, 11, 16, 0, 0) and "码头" in place_s and e.get("things")):
                    idx.kerosene_pickups.append(k_moment)

            # 3. 打水/接水事件
            orig = e.get("origin") if isinstance(e.get("origin"), dict) else {}
            orig_frame = str(orig.get("frame") or "")
            orig_item = str(orig.get("item") or "")
            if e.get("water") is True or orig_item == "wx_rain_collect":
                idx.water_fetches.append({"at": eff_end, "start": st, "who": who, "id": eid, "item": orig_item})

            # 4. 实体动作流（合并 things / 兼容遗留 items）
            ops = e.get("things") if isinstance(e.get("things"), list) else []
            if ops:
                idx.entity_ops.append({
                    "day": day_str,
                    "entry_id": eid,
                    "who": who,
                    "start": st,
                    "end": eff_end,
                    "place": str(e.get("place") or ""),
                    "at_home": e.get("at_home"),
                    "stove": stove,
                    "cook": str(e.get("cook") or ""),
                    "ops": ops,
                })

            # 5. 出海/下水趟次（用于渔网/打捞具因果维护）
            if orig_frame in ("deep_water", "salvage_biz") or (orig_item and "dive" in orig_item):
                idx.sea_trips_by_day.setdefault(day_str, []).append(st)

            # 6. 框架/子项历史（用于冷却、进度与维护锚点）
            if orig_frame or orig_item:
                idx.frame_records.append({
                    "day": day_str,
                    "entry_id": eid,
                    "who": who,
                    "with": list(e.get("with") or []),
                    "start": st,
                    "end": eff_end,
                    "frame": orig_frame,
                    "item": orig_item,
                    "doing": str(e.get("doing") or ""),
                    "result": str(e.get("result") or ""),
                    "place": str(e.get("place") or ""),
                })
                if orig_item and eff_end <= flat:
                    prev_m = idx.last_maint_by_item.get(orig_item)
                    if prev_m is None or eff_end > prev_m:
                        idx.last_maint_by_item[orig_item] = eff_end
        cur_d += datetime.timedelta(days=1)

    # 合并手动炉火
    if hasattr(world, "manual_stoves"):
        for ms in world.manual_stoves(start_day, end_day):
            st = parse_time(ms.get("start"))
            en = parse_time(ms.get("end"))
            stove = str(ms.get("stove") or "wood").strip().lower()
            if st is not None and en is not None and en > st and stove in ("wood", "charcoal"):
                idx.stove_tracks.append(StoveTrack(
                    stove=stove,
                    start=st,
                    end=en,
                    fuel_kg=float(ms.get("fuel_kg") or 0.0),
                    who=str(ms.get("by") or "manual"),
                    source="manual",
                    entry_id=str(ms.get("id") or ""),
                ))

    idx.stove_tracks.sort(key=lambda x: x.start)
    idx.lamp_spans.sort(key=lambda x: x.start)
    idx.kerosene_pickups.sort()
    idx.store_kerosene_refills.sort()
    idx.entity_ops.sort(key=lambda x: (x["start"], x["entry_id"]))
    idx.stove_union_hours_by_day = _merge_day_wood_hours(idx.stove_tracks)
    return idx
