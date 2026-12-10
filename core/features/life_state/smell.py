"""船舱气味与杂乱度感官推导（V3 重写：100% 纯结构化，零正文正则猜词）。"""

from __future__ import annotations

import datetime
from typing import Any

from .scenarios import get_scenario
from .things import capacity_of, cat_of, is_ended

_LOOSE_NOTE_THRESHOLD = 4
_LOOSE_DRAWING_THRESHOLD = 4
_SURFACE_ITEM_THRESHOLD = 75
_RAW_SMELL_KINDS = frozenset({"生鱼虾水产", "生肉禽肉", "生内脏"})
_COOKED_AROMA_KINDS = frozenset({"熟菜炒菜", "熟汤羹粥", "熟肉卤味"})


def _is_in_cabin(place: str, home: str) -> bool:
    return get_scenario(home).zones.is_home_interior(place, at_home=True)


def cabin_smell_info(
    moment: datetime.datetime,
    store: Any,
    shelf: Any = None,
    world: Any = None,
    home: str = "海边小镇",
    *,
    temp_info: dict | None = None,
) -> dict[str, Any]:
    """纯结构化推导室内气味：仅看鲜度等级、密封结构标记、炉火温度，零中文否定正则。"""
    flat = moment.replace(tzinfo=None)
    room_word = "船舱" if home == "海边小镇" else "屋里"
    res: dict[str, Any] = {
        "level": 0,
        "spoiled_count": 0,
        "rotten_raw_count": 0,
        "open_raw_count": 0,
        "aroma_names": [],
        "smoke": False,
        "tags": [],
        "text": "",
    }
    if store is None:
        return res
    try:
        if shelf is None:
            shelf = store.here(store.view(flat), flat)
        local_vals = list(store._local_items(shelf.values(), flat))
    except Exception:
        return res

    spoiled_spots: list[str] = []
    rotten_raw = 0
    open_raw = 0
    aroma_names: list[str] = []
    for it in local_vals:
        if is_ended(it) is not None or cat_of(it) != "food":
            continue
        last = (it.get("stages") or [{}])[-1]
        place = str(last.get("place") or "")
        if not _is_in_cabin(place, home):
            continue
        fr = store.fresh_now(it, flat) or {}
        lvl = str(fr.get("level") or "")
        kd = str(it.get("kind") or "")
        sealed = bool(it.get("sealed") or "sealed" in (it.get("tags") or ()))
        if lvl in ("坏了", "spoiled", "bad", "rotten") or fr.get("bad"):
            if kd in _RAW_SMELL_KINDS:
                rotten_raw += 1
            else:
                spoiled_spots.append(place.split("·")[-1] if "·" in place else "灶台那边")
        elif kd in _RAW_SMELL_KINDS and not sealed:
            open_raw += 1
        elif kd in _COOKED_AROMA_KINDS and lvl in ("fresh", "warm") and fr.get("warm"):
            nm = str(it.get("name") or "")
            if nm and nm not in aroma_names:
                aroma_names.append(nm)

    smoke = bool(isinstance(temp_info, dict) and temp_info.get("wood_mode") == "burning")
    tags: list[str] = []
    clauses: list[str] = []
    level = 0
    if rotten_raw > 0:
        level = max(level, 3)
        tags.append("rotten_raw")
        clauses.append(f"{room_word}泛着一股放坏生鲜的腥臭味（有 {rotten_raw} 样生货臭了）")
    if spoiled_spots:
        level = max(level, 2)
        tags.append("spoiled")
        spot = spoiled_spots[0] or "灶台那边"
        clauses.append(f"{room_word}里有股隔夜吃食放馊的酸味（{spot}有 {len(spoiled_spots)} 样放坏了）")
    if open_raw > 0 and level < 2:
        level = max(level, 1)
        tags.append("open_raw")
        clauses.append(f"{room_word}隐约有点没遮严的生海鲜腥气")
    if aroma_names and level < 2:
        tags.append("aroma")
        clauses.append(f"{room_word}飘着热腾腾的{'、'.join(aroma_names[:2])}香味")
    if smoke and level < 2:
        tags.append("wood_smoke")

    res.update(
        level=level,
        spoiled_count=len(spoiled_spots),
        rotten_raw_count=rotten_raw,
        open_raw_count=open_raw,
        aroma_names=aroma_names[:3],
        smoke=smoke,
        tags=tags,
        text=("；".join(clauses[:2]) + "。") if clauses else "",
    )
    return res


def cabin_smell_text(
    moment: datetime.datetime,
    store: Any,
    shelf: Any = None,
    world: Any = None,
    home: str = "海边小镇",
    *,
    temp_info: dict | None = None,
) -> str:
    return str(cabin_smell_info(moment, store, shelf, world, home, temp_info=temp_info).get("text") or "")


def cabin_clutter_info(
    moment: datetime.datetime,
    store: Any,
    shelf: Any = None,
    home: str = "海边小镇",
) -> dict[str, Any]:
    flat = moment.replace(tzinfo=None)
    room_word = "船舱" if home == "海边小镇" else "屋里"
    res: dict[str, Any] = {
        "needs_declutter": False,
        "overloaded": False,
        "full_containers": [],
        "near_containers": [],
        "loose_notes": 0,
        "loose_drawings": 0,
        "surface_count": 0,
        "text": "",
    }
    if store is None:
        return res
    try:
        if shelf is None:
            shelf = store.here(store.view(flat), flat)
        local_vals = [
            it for it in store._local_items(shelf.values(), flat)
            if cat_of(it) == "item" and is_ended(it) is None
        ]
    except Exception:
        return res

    full_containers: list[dict] = []
    near_containers: list[dict] = []
    loose_notes = 0
    loose_drawings = 0
    surface_count = 0

    for it in local_vals:
        if store.container_item_of(it, shelf) is not None:
            continue
        last = (it.get("stages") or [{}])[-1]
        if _is_in_cabin(str(last.get("place") or ""), home):
            surface_count += 1
            kd = str(it.get("kind") or "")
            if kd == "纸条":
                loose_notes += 1
            elif kd == "画":
                loose_drawings += 1
        cap = capacity_of(it)
        if cap > 0:
            cnt = len(store.contained_in(str(it.get("id") or ""), shelf))
            info = {"id": str(it.get("id") or ""), "name": str(it.get("name") or ""), "count": cnt, "capacity": cap}
            if cnt >= cap:
                full_containers.append(info)
            elif cnt >= max(1, int(cap * 0.8)):
                near_containers.append(info)

    overloaded = bool(full_containers)
    needs = bool(full_containers or near_containers or loose_notes >= _LOOSE_NOTE_THRESHOLD or loose_drawings >= _LOOSE_DRAWING_THRESHOLD or surface_count >= _SURFACE_ITEM_THRESHOLD)
    clauses: list[str] = []
    if full_containers:
        parts = [f"{c['name']}({c['id']}，{c['count']}/{c['capacity']})" for c in full_containers[:2]]
        clauses.append(f"{'、'.join(parts)}已经塞满盖不严实了，该抽空翻出来留纪念、把废纸杂物烧火或清掉")
    elif near_containers:
        parts = [f"{c['name']}({c['id']}，{c['count']}/{c['capacity']})" for c in near_containers[:2]]
        clauses.append(f"{'、'.join(parts)}快塞满了")
    loose_bits: list[str] = []
    if loose_notes >= _LOOSE_NOTE_THRESHOLD:
        loose_bits.append(f"明面散着 {loose_notes} 张旧纸条")
    if loose_drawings >= _LOOSE_DRAWING_THRESHOLD:
        loose_bits.append(f"散放着 {loose_drawings} 张画纸")
    if loose_bits:
        clauses.append(f"{room_word}{'、'.join(loose_bits)}，该顺手收进纸匣/画册或清掉过时的")
    elif surface_count >= _SURFACE_ITEM_THRESHOLD and len(clauses) < 2:
        clauses.append(f"{room_word}明面零散物件摆得有点满（共 {surface_count} 件），显得略挤")

    res.update(
        needs_declutter=needs,
        overloaded=overloaded,
        full_containers=full_containers,
        near_containers=near_containers,
        loose_notes=loose_notes,
        loose_drawings=loose_drawings,
        surface_count=surface_count,
        text=("；".join(clauses[:2]) + "。") if clauses else "",
    )
    return res


def cabin_clutter_text(moment: datetime.datetime, store: Any, shelf: Any = None, home: str = "海边小镇") -> str:
    return str(cabin_clutter_info(moment, store, shelf, home).get("text") or "")
