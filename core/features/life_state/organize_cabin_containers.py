"""船舱现有存量物品「真物理收纳整理」一次性幂等脚本（一件不删，全部实打实归进有限容量容器）。

设计原则：
1. 绝不凭空删除任何画作、纸条或旧物（零异次元蒸发）；
2. 为船屋建立/标注有限容量物理容器：
   - 旧纸匣（矮桌抽屉，capacity=15）：收纳历史纸条（保留最新 1 张在矮桌明面）；
     *超载后由船舱满载感知与 clutter 因果门禁自然触发她们自己在世界线里翻匣取舍（留纪念、废纸烧火引火）；
   - p142 旧画册（capacity=25）：收纳散页画（保留主人画的螃蟹剪刀手 p134 在明面）；
   - p167 针线盒（capacity=12）：收纳零散绣花布头；
   - 储物舱杂物木箱（储物舱，capacity=15）：收纳多余挂饰、挂件材料、草图、折纸、废旧碎件（保留 1 件挂饰在船舱明面）；
   - 船屋留言小黑板（船舱门边）：供日常出门/留饭一写一擦循环留言，从源头减少一次性废纸条。
3. 100% 幂等：重复执行不会重复创建容器，也不会重复写入「收进」阶段。

用法：
    python3 core/features/life_state/organize_cabin_containers.py <data_dir> --dry-run
    python3 core/features/life_state/organize_cabin_containers.py <data_dir>
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

_CN_TZ = ZoneInfo("Asia/Shanghai")


def _ensure_astrbot_stub() -> None:
    """宿主机无 astrbot 运行环境时注入最小 stub，允许直接独立运行脚本。"""
    import logging
    import types

    if "astrbot" in sys.modules:
        return
    try:
        __import__("astrbot.api")
        return
    except Exception:
        pass
    pkg = types.ModuleType("astrbot")
    api = types.ModuleType("astrbot.api")
    api.logger = logging.getLogger("astrbot_script")  # type: ignore[attr-defined]
    api.AstrBotConfig = dict  # type: ignore[attr-defined]
    ev = types.ModuleType("astrbot.api.event")
    ev.AstrMessageEvent = object  # type: ignore[attr-defined]
    ev.filter = types.SimpleNamespace(  # type: ignore[attr-defined]
        on_llm_request=lambda *a, **k: (lambda fn: fn),
        on_llm_response=lambda *a, **k: (lambda fn: fn),
        on_decorating_result=lambda *a, **k: (lambda fn: fn),
        after_message_sent=lambda *a, **k: (lambda fn: fn),
        event_message_type=lambda *a, **k: (lambda fn: fn),
        EventMessageType=types.SimpleNamespace(ALL=0),
    )
    star = types.ModuleType("astrbot.api.star")
    star.Context = object  # type: ignore[attr-defined]
    star.Star = object  # type: ignore[attr-defined]
    msg_comp = types.ModuleType("astrbot.api.message_components")
    msg_comp.Plain = object  # type: ignore[attr-defined]
    msg_comp.Image = object  # type: ignore[attr-defined]
    msg_comp.BaseMessageComponent = object  # type: ignore[attr-defined]
    core_m = types.ModuleType("astrbot.core")
    core_ev = types.ModuleType("astrbot.core.message")
    core_mc = types.ModuleType("astrbot.core.message.message_event_result")
    core_mc.MessageChain = list  # type: ignore[attr-defined]
    sys.modules["astrbot"] = pkg
    sys.modules["astrbot.api"] = api
    sys.modules["astrbot.api.event"] = ev
    sys.modules["astrbot.api.star"] = star
    sys.modules["astrbot.api.message_components"] = msg_comp
    sys.modules["astrbot.core"] = core_m
    sys.modules["astrbot.core.message"] = core_ev
    sys.modules["astrbot.core.message.message_event_result"] = core_mc


if __package__ in (None, ""):
    _ensure_astrbot_stub()
    _ROOT = Path(__file__).resolve().parents[3]
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from core.common import jsonio  # type: ignore
    from core.features.life_state.things import (  # type: ignore
        CAT_ITEM,
        SEQ_KEY,
        ThingStore,
        capacity_of,
        cat_of,
        clean_stage,
        container_of,
        insert_stage,
        is_ended,
    )
    from core.features.life_state.world import WorldStore  # type: ignore
else:
    from ...common import jsonio
    from .things import (
        CAT_ITEM,
        SEQ_KEY,
        ThingStore,
        capacity_of,
        cat_of,
        clean_stage,
        container_of,
        insert_stage,
        is_ended,
    )
    from .world import WorldStore


# 留在明面不收进箱子的珍贵纪念/必备物品 ID
KEEP_ON_SURFACE_IDS = frozenset((
    "p101",  # 丛雨丸
    "p132",  # 彩笔和白纸
    "p134",  # 主人画的螃蟹剪刀手画
    "p136",  # 铜管铁罐笔筒
    "p142",  # 旧画册（容器本体）
    "p144",  # 旧食谱本
    "p145",  # 旧作业本
    "p150",  # 冲好的照片
    "p156",  # 打捞所账本
    "p157",  # 装钱的铁盒
    "p167",  # 针线盒（容器本体）
    "p170",  # 旧收音机
    "p186",  # 小铜铃
    "p189",  # 祖母的旧海图
))

MISC_BOX_KINDS = frozenset((
    "挂饰", "挂件", "挂件材料", "折纸", "草图", "旧铁罐", "旧铜件",
    "旧物", "漂流物", "旧报纸", "书签", "诗", "收价单", "海螺", "螺壳", "海玻璃",
))


def organize_cabin(
    data_dir: str | Path,
    *,
    dry_run: bool = False,
    now_dt: datetime.datetime | None = None,
) -> dict[str, Any]:
    root = Path(data_dir)
    if not root.exists():
        raise FileNotFoundError(f"数据目录不存在：{root}")
    now = (now_dt or datetime.datetime.now(_CN_TZ)).replace(tzinfo=None, second=0, microsecond=0)
    at_str = now.strftime("%Y-%m-%d %H:%M")

    world = WorldStore(root)
    store = ThingStore(root / "things.json")
    store.world = world
    shelf = store.here(store.view(now), now)

    # 现存本地物品
    alive = [
        it for it in store._local_items(shelf.values(), now)
        if cat_of(it) == CAT_ITEM and is_ended(it) is None
    ]
    alive_by_id = {str(it["id"]): it for it in alive}

    # 查找或准备容器 ID
    def _find_by_name(name_sub: str) -> dict | None:
        for it in alive:
            if name_sub in str(it.get("name") or ""):
                return it
        return None

    paper_box = _find_by_name("旧纸匣")
    misc_box = _find_by_name("杂物木箱")
    blackboard = _find_by_name("留言小黑板")
    album = alive_by_id.get("p142") or _find_by_name("旧画册")
    sewing = alive_by_id.get("p167") or _find_by_name("针线盒")

    # 预分配新 ID（dry-run 不落盘；严格对齐 ThingStore 真发号键 seq_item）
    seq_key = SEQ_KEY[CAT_ITEM]
    max_p = 0
    raw_book = jsonio.load(store.path, {}) if store.path.exists() else {}
    stored_items = list((raw_book or {}).get("items") or [])
    for it in list(shelf.values()) + stored_items:
        tid = str((it or {}).get("id") or "")
        if tid.startswith("p") and tid[1:].isdigit():
            max_p = max(max_p, int(tid[1:]))
    next_id_num = max(max_p, int((raw_book or {}).get(seq_key) or 0)) + 1

    def _alloc_id() -> str:
        nonlocal next_id_num
        tid = f"p{next_id_num}"
        next_id_num += 1
        return tid

    created_items: list[dict] = []
    if paper_box is None:
        pid = _alloc_id()
        paper_box = {
            "id": pid,
            "cat": CAT_ITEM,
            "name": "旧纸匣",
            "kind": "纸匣",
            "look": "一只旧硬纸盒，放在矮桌抽屉里专门收留给主人的纸条和旧信（容量 15 张）",
            "owner": "共用",
            "origin": "船屋原有旧盒",
            "capacity": 15,
            "created": at_str,
            "recorded": at_str,
            "stages": [clean_stage({
                "at": at_str, "what": "原来就有", "place": "船屋·船舱矮桌抽屉",
                "state": "放在抽屉里收纸条和信件", "by": "manual", "capacity": 15,
            }, CAT_ITEM)],
        }
        created_items.append(paper_box)

    if misc_box is None:
        mid = _alloc_id()
        misc_box = {
            "id": mid,
            "cat": CAT_ITEM,
            "name": "储物舱杂物木箱",
            "kind": "木箱",
            "look": "带盖的旧木箱，搁在储物舱角落专门收纳平时不挂出来的挂饰、旧小件与手工杂物（容量 15 件）",
            "owner": "共用",
            "origin": "船屋储物舱旧木箱",
            "capacity": 15,
            "created": at_str,
            "recorded": at_str,
            "stages": [clean_stage({
                "at": at_str, "what": "原来就有", "place": "船屋·储物舱角落",
                "state": "盖着盖子收零碎小物件", "by": "manual", "capacity": 15,
            }, CAT_ITEM)],
        }
        created_items.append(misc_box)

    if blackboard is None:
        bid = _alloc_id()
        blackboard = {
            "id": bid,
            "cat": CAT_ITEM,
            "name": "船屋留言小黑板",
            "kind": "黑板",
            "look": "一块巴掌大的旧木框小黑板配两截粉笔头和旧布擦，挂在船舱门边，出门留饭报行踪一写一擦循环用",
            "owner": "共用",
            "origin": "半沉学校旧教室顺回来的小黑板",
            "created": at_str,
            "recorded": at_str,
            "stages": [clean_stage({
                "at": at_str, "what": "原来就有", "place": "船屋·船舱门边木壁",
                "state": "擦得干干净净挂在门边", "by": "manual",
            }, CAT_ITEM)],
        }
        created_items.append(blackboard)

    # 给已有容器补齐 capacity 标注
    cap_updates: list[tuple[str, int]] = []
    if album is not None and capacity_of(album) == 0:
        cap_updates.append((str(album["id"]), 25))
    if sewing is not None and capacity_of(sewing) == 0:
        cap_updates.append((str(sewing["id"]), 12))

    # 规划「收进」动作（按类别，绝不删除任何物品，且绝不把私密物品装进公用容器）
    moves: list[tuple[str, str, str]] = []  # (item_id, container_id, reason)
    non_secret_alive = [it for it in alive if not store.is_secret(it)]

    # 1) 纸条：保留最新 1 张压在矮桌明面，其余全部收进旧纸匣
    notes = sorted(
        [it for it in non_secret_alive if str(it.get("kind") or "") == "纸条" and not container_of(it)],
        key=lambda x: str(x.get("created") or ""),
    )
    if len(notes) > 1:
        for it in notes[:-1]:
            moves.append((str(it["id"]), str(paper_box["id"]), "旧纸条归入旧纸匣"))

    # 2) 散页画：除 KEEP_ON_SURFACE_IDS（主人画的螃蟹剪刀手 p134）外，全部夹进旧画册
    if album is not None:
        drawings = sorted(
            [
                it for it in non_secret_alive
                if str(it.get("kind") or "") == "画"
                and str(it["id"]) not in KEEP_ON_SURFACE_IDS
                and not container_of(it)
            ],
            key=lambda x: str(x.get("created") or ""),
        )
        for it in drawings:
            moves.append((str(it["id"]), str(album["id"]), "散画夹进旧画册"))

    # 3) 绣花布片：全部收进针线盒
    if sewing is not None:
        cloths = sorted(
            [it for it in non_secret_alive if str(it.get("kind") or "") == "布片" and not container_of(it)],
            key=lambda x: str(x.get("created") or ""),
        )
        for it in cloths:
            moves.append((str(it["id"]), str(sewing["id"]), "绣布头收进针线盒"))

    # 4) 多余挂饰与零碎杂物：保留最新 1 件挂饰挂在明面，其余零碎收进储物舱杂物木箱
    pendants = sorted(
        [
            it for it in non_secret_alive
            if str(it.get("kind") or "") in ("挂饰", "挂件")
            and str(it["id"]) not in KEEP_ON_SURFACE_IDS
            and not container_of(it)
        ],
        key=lambda x: str(x.get("created") or ""),
    )
    keep_pendant_id = str(pendants[-1]["id"]) if pendants else ""
    for it in non_secret_alive:
        tid = str(it["id"])
        if tid in KEEP_ON_SURFACE_IDS or tid == keep_pendant_id or container_of(it):
            continue
        if tid in (str(paper_box["id"]), str(misc_box["id"]), str(blackboard["id"]),
                   str((album or {}).get("id") or ""), str((sewing or {}).get("id") or "")):
            continue
        if str(it.get("kind") or "") in MISC_BOX_KINDS:
            moves.append((tid, str(misc_box["id"]), "零碎物件收进储物舱杂物木箱"))

    if not dry_run and (created_items or cap_updates or moves):
        # 持久化到 things.json（注意保留原库结构并把虚拟项物化后再追加 manual 收进 stage）
        book = store._load()
        stored_map = {str(x.get("id")): x for x in (book.get("items") or []) if isinstance(x, dict) and x.get("id")}

        def _ensure_stored(tid: str) -> dict | None:
            if tid in stored_map:
                return stored_map[tid]
            v_item = shelf.get(tid)
            if v_item is None:
                return None
            # 复用 ThingStore.materialize 彻底剥离 _ended_cache/_i/_auto/virtual 等私有运行态键
            rec = store.materialize(v_item, shelf)
            stored_map[tid] = rec
            return rec

        for new_it in created_items:
            if str(new_it["id"]) not in stored_map:
                book.setdefault("items", []).append(new_it)
                stored_map[str(new_it["id"])] = new_it

        for cid, cap_v in cap_updates:
            rec = _ensure_stored(cid)
            if rec is not None:
                rec["capacity"] = int(cap_v)

        cont_place_map: dict[str, str] = {}
        for _cobj in (paper_box, misc_box, album, sewing):
            if isinstance(_cobj, dict) and _cobj.get("id"):
                _c_sts = _cobj.get("stages") or []
                cont_place_map[str(_cobj["id"])] = str((_c_sts[-1] if _c_sts else {}).get("place") or "").strip()

        for tid, cid, reason in moves:
            rec = _ensure_stored(tid)
            if rec is None or container_of(rec) == cid:
                continue
            prev_sts = rec.get("stages") or []
            prev_last = prev_sts[-1] if prev_sts else {}
            prev_at = str(prev_last.get("at") or "").strip()
            step_at = max(at_str, prev_at) if prev_at else at_str
            st = clean_stage({
                "at": step_at,
                "what": "收进",
                "into": cid,
                "place": cont_place_map.get(cid) or str(prev_last.get("place") or "").strip(),
                "state": str(prev_last.get("state") or "").strip(),
                "by": "manual",
                "note": reason,
            }, CAT_ITEM)
            why = insert_stage(rec, st)
            if why:
                rec.setdefault("stages", []).append(st)

        book[seq_key] = max(int(book.get(seq_key) or 0), next_id_num - 1)
        book.pop("next_item", None)
        store._save()

    by_container: dict[str, int] = {}
    for _tid, cid, _r in moves:
        by_container[cid] = by_container.get(cid, 0) + 1

    return {
        "data_dir": str(root),
        "dry_run": dry_run,
        "at": at_str,
        "alive_before": len(alive),
        "created_containers": [{"id": x["id"], "name": x["name"], "capacity": x.get("capacity", 0)} for x in created_items],
        "capacity_updates": cap_updates,
        "total_stowed": len(moves),
        "stowed_by_container": by_container,
        "estimated_surface_after": len(alive) + len(created_items) - len(moves),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="船舱存量物品有限容量容器收纳整理脚本（一件不删）")
    parser.add_argument("data_dir", help="插件数据目录")
    parser.add_argument("--dry-run", action="store_true", help="只预览不落盘")
    args = parser.parse_args(argv)
    rep = organize_cabin(args.data_dir, dry_run=args.dry_run)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
