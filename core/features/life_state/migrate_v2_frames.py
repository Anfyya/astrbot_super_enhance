"""世界线生活引擎 V2 一次性幂等迁移脚本（旧 6 池 -> 双层框架 + FrameArchive）。

用法（可在容器内或宿主机运行）：
    python3 core/features/life_state/migrate_v2_frames.py /opt/astrbot/data/plugin_data/astrbot_plugin_super_enhance --dry-run
    python3 core/features/life_state/migrate_v2_frames.py /opt/astrbot/data/plugin_data/astrbot_plugin_super_enhance

原则：
1. 完全幂等：重复执行不产生重复记录，不覆盖更晚的维护锚点或已有的 done_items；
2. 绝不清空 daily_seeds.json 历史老字段（保留供 30 天历史查看）；
3. 若存在旧 pools.json，归档为 pools.json.legacy-bak（不直接删除）；
4. 扫描全部现存 world/*.json：
   - 回填所有已触发的一次性子项（done_items，如灯塔值班日志等）；
   - 回填所有已完成的维护动作锚点（last_maint_at）；
   - 若存在超过 30 天的更早世界线文件，归档其地点进度与因果基线至 frame_archive.json。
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


# 允许直接作为脚本运行（无需安装为包）
if __package__ in (None, ""):
    _ensure_astrbot_stub()
    _ROOT = Path(__file__).resolve().parents[3]
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from core.features.life_state.variety import (  # type: ignore
        HISTORY_LOOKBACK_DAYS,
        FrameArchive,
        FrameStore,
        _format_entry_snippet,
        _resolve_entry_frame_item,
        default_frames,
        index_frames,
        text_to_item_map,
    )
    from core.features.life_state.world import WorldStore, is_event, real_stop  # type: ignore
else:
    from .variety import (
        HISTORY_LOOKBACK_DAYS,
        FrameArchive,
        FrameStore,
        _format_entry_snippet,
        _resolve_entry_frame_item,
        default_frames,
        index_frames,
        text_to_item_map,
    )
    from .world import WorldStore, is_event, real_stop


# 历史旧世界线（未带 origin.item 前）中一次性剧情与维护动作的精准补认关键词
_LEGACY_ONCE_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("lighthouse_logbook", ("灯塔值班日志", "值班日志", "半本值班日志", "灯塔日志")),
    ("lighthouse_postcards", ("老明信片", "没寄出的发黄老明信片", "褪色明信片")),
    ("school_detective_comic", ("侦探连环画", "缺了最后一页的侦探")),
)

_LEGACY_MAINT_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("maint_mend_own_net", ("补渔网", "修补渔网", "补网", "修网", "修补蟹笼")),
    ("maint_salvage_gear", ("修打捞具", "擦泥除锈", "打捞船铁滑轮", "检修缆绳")),
    ("maint_tarpaulin_seams", ("补船篷", "修船篷", "填舱缝", "堵舱缝", "修帆布", "拉紧篷布", "检查船篷")),
    ("maint_chimney_ash", ("通烟管", "清烟管", "通烟囱", "清炉灰和烟道", "清理烟管")),
    ("maint_mend_coat", ("缝补冬衣", "补厚棉衣", "缝厚棉衣", "补冬衣")),
)


def _load_weather_fn(data_dir: Path, home: str):
    seeds_path = data_dir / "daily_seeds.json"
    seeds = {}
    if seeds_path.exists():
        try:
            seeds = json.loads(seeds_path.read_text(encoding="utf-8"))
        except Exception:
            seeds = {}
    if not isinstance(seeds, dict):
        seeds = {}
    known = sorted(k for k, v in seeds.items() if isinstance(v, dict) and v.get("weather"))

    def text_of(day: datetime.date) -> str:
        key = day.isoformat()
        if key == "2026-11-17" and key not in seeds and home == "海边小镇":
            return "北风寒潮南下，一夜间急转成「寒风」"
        older = [k for k in known if k <= key]
        return str(seeds[older[-1]]["weather"]) if older else "多云"

    return text_of


def migrate_data_dir(
    data_dir: str | Path,
    *,
    dry_run: bool = False,
    home: str = "海边小镇",
    today: datetime.date | None = None,
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    """执行 V2 迁移，返回结构化报告。"""
    root = Path(data_dir)
    if not root.exists():
        raise FileNotFoundError(f"数据目录不存在：{root}")

    today_d = today or datetime.datetime.now(_CN_TZ).date()
    labels_map = labels or {"napcat": "丛雨", "napcat2": "亚托莉"}
    world = WorldStore(root)
    fstore = FrameStore(root / "frames.json")
    frames = fstore.load() if fstore.custom() else default_frames()
    _f_map, i_map, _ = index_frames(frames)
    t2i = text_to_item_map(frames)

    arc_path = root / "frame_archive.json"
    archive = FrameArchive(arc_path)
    existing = archive.load()

    # 1) 旧 pools.json 处置（仅改名备份，不删）
    legacy_pools = root / "pools.json"
    legacy_bak = root / "pools.json.legacy-bak"
    pools_action = "none"
    if legacy_pools.exists():
        if legacy_bak.exists():
            pools_action = "already_backed_up"
        elif dry_run:
            pools_action = "would_rename_to_legacy_bak"
        else:
            legacy_pools.rename(legacy_bak)
            pools_action = "renamed_to_legacy_bak"

    # 2) 扫描全部现存 world/*.json
    world_dir = root / "world"
    day_files: list[str] = []
    if world_dir.exists():
        for p in sorted(world_dir.glob("*.json")):
            try:
                datetime.date.fromisoformat(p.stem)
                day_files.append(p.stem)
            except Exception:
                continue

    found_done: dict[str, dict] = {}
    found_maint: dict[str, str] = {}

    for d_str in day_files:
        for e in (world.entries(d_str) or ()):
            if not isinstance(e, dict) or is_event(e) or real_stop(e):
                continue
            who = str(e.get("who") or "")
            if who == "master":
                continue
            _fid, iid = _resolve_entry_frame_item(e, t2i)
            body = f"{e.get('place') or ''} {e.get('doing') or ''} {e.get('result') or ''}"
            at_s = str(e.get("end") or e.get("start") or "")[:16]
            snippet = _format_entry_snippet(e)

            # 2a) 结构化匹配（origin.item 或 LEGACY_TEXT_TO_ITEM）
            if iid and iid in i_map:
                meta = i_map[iid]
                if meta.get("once") and iid not in found_done:
                    found_done[iid] = {"date": d_str, "by": labels_map.get(who) or who, "note": snippet}
                if meta.get("causal") and at_s:
                    if not found_maint.get(iid) or at_s > found_maint[iid]:
                        found_maint[iid] = at_s
                    if who:
                        who_key = f"{iid}::{who}"
                        if not found_maint.get(who_key) or at_s > found_maint[who_key]:
                            found_maint[who_key] = at_s

            # 2b) 历史自由文本补认一次性剧情（仅匹配明确一次性关键词）
            for once_id, kws in _LEGACY_ONCE_HINTS:
                if once_id in found_done or once_id not in i_map:
                    continue
                if any(k in body for k in kws):
                    found_done[once_id] = {"date": d_str, "by": labels_map.get(who) or who, "note": snippet}

            # 2c) 历史维护动作补认锚点
            if at_s:
                for maint_id, kws in _LEGACY_MAINT_HINTS:
                    if maint_id not in i_map:
                        continue
                    if any(k in body for k in kws):
                        if not found_maint.get(maint_id) or at_s > found_maint[maint_id]:
                            found_maint[maint_id] = at_s
                        if who:
                            who_key = f"{maint_id}::{who}"
                            if not found_maint.get(who_key) or at_s > found_maint[who_key]:
                                found_maint[who_key] = at_s

    # 3) 超过 30 天的更早日文件归档（30 天以内的文件保留给实时扫描，不重复写入 archived_causal）
    cutoff_str = (today_d - datetime.timedelta(days=HISTORY_LOOKBACK_DAYS)).isoformat()
    old_days = [d for d in day_files if d < cutoff_str]

    new_done_ids = sorted(k for k in found_done if k not in (existing.get("done_items") or {}))
    new_maint_ids = sorted(
        k for k, v in found_maint.items()
        if v > str((existing.get("last_maint_at") or {}).get(k) or "")
    )

    archived_days_count = 0
    if not dry_run:
        for iid, rec in found_done.items():
            archive.mark_done_item(iid, rec["date"], by=rec["by"], note=rec["note"])
        for iid, at_s in found_maint.items():
            archive.mark_maint_done(iid, at_s)
        if old_days:
            weather_fn = _load_weather_fn(root, home)
            archived_days_count = archive.archive_days(
                world, old_days, frames, labels=labels_map, weather_of=weather_fn, home=home
            )
        # 确保即使空历史也生成合法的初始 frame_archive.json
        if not arc_path.exists():
            archive._save(archive.load())

    return {
        "data_dir": str(root),
        "dry_run": dry_run,
        "days_scanned": len(day_files),
        "old_days_to_archive": len(old_days),
        "archived_days_count": archived_days_count,
        "pools_action": pools_action,
        "found_done_items": found_done,
        "new_done_ids": new_done_ids,
        "found_maint_anchors": found_maint,
        "new_maint_ids": new_maint_ids,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="世界线生活引擎 V2 幂等迁移脚本")
    parser.add_argument("data_dir", help="插件数据目录路径（包含 world/、daily_seeds.json 等）")
    parser.add_argument("--dry-run", action="store_true", help="只扫描报告，不写盘、不改名")
    parser.add_argument("--home", default="海边小镇", help="当前居住场景名（默认：海边小镇）")
    args = parser.parse_args(argv)

    rep = migrate_data_dir(args.data_dir, dry_run=args.dry_run, home=args.home)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
