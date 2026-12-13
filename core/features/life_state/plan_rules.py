"""补写计划校验规则（Plan Validator）：纯结构化字段、物理硬不变量、容器容量与煤油灯唯一性。

从原 step.py 1,341 行巨函数拆出，按职责拆成 8 组小函数，全部基于结构化字段与实时库存快照校验。
"""

from __future__ import annotations

import datetime
import re

from . import weathering
from .decisions import DECISION_TOPICS, GLOBAL_DAILY_ASK_LIMIT, topic_ask_limit
from .money import validate_step_segments_money
from .recorder import norm_time
from .scenarios import get_scenario
from .view import ALLOW_STEP_MASTER_ACTING, ATRI_DECLINE_PHASE, ATRI_IN_BLADE_PHASE
from .things import (
    CAT_FOOD,
    CAT_ITEM,
    END_STEPS,
    ITEM_END_STEPS,
    ITEM_MID_STEPS,
    ITEM_START_STEPS,
    KINDS,
    MEASURED_KINDS,
    MID_STEPS,
    START_STEPS,
    capacity_of,
    is_charcoal,
    is_ended,
    is_sealed,
    is_strict_qty,
    is_strict_weight_qty,
    norm_kind,
    norm_step,
    parse_amount,
    staple_of,
)
from .variety import (
    DRAWN_ORIGIN_KINDS,
    V2_ACTION_ORIGIN_KINDS,
    V2_IDLE_ORIGIN_KINDS,
    check_accident_wx_at,
    check_item_wx_at,
    format_wx_window_hint,
    index_frames,
)
from .world import clean_text, fmt_time, is_event, parse_steps, parse_time, real_stop

STATE_WORDS = {"做事": "do", "闲着": "idle", "睡觉": "sleep", "do": "do", "idle": "idle", "sleep": "sleep"}
MAX_IDLE_MINUTES = 180

_SICK_HINTS = ("发烧", "高烧", "生病", "养病", "退烧", "卧床", "养伤")
_SLEEP_ALLOW_WORDS = ("先睡", "去睡", "早点睡", "睡吧", "快睡", "先歇", "去歇", "不用等我", "别等我")
_WINTER_GEAR_KINDS = frozenset(("冬衣", "厚衣", "棉袄", "外套", "大衣", "夹克", "毛衣", "棉衣", "棉袍", "棉被", "厚被", "被褥", "铺盖"))
_RETURN_HOME_WORDS = (
    "回船屋", "回到船屋", "回家", "回到家", "回住处", "返回船屋",
    "拎回船屋", "带回船屋", "搬回船屋", "提回船屋", "拿回船屋", "送回船屋", "扛回船屋",
)
_NEG_RETURN_RE = re.compile(r"(还没|还未|暂不|先不|没打算|不急着|不用|不必|暂时不|先别|尚未)[^\n，。；,.;]{0,4}(回船屋|回到船屋|回家|回到家|回住处|返回船屋)")
_HOME_PLACE_HINTS = ("船屋", "船舱", "甲板", "柴架", "灶台", "砖炕", "矮桌", "木架", "窗台", "铁盒", "补给箱", "杂物箱")
# 主人正在睡觉（快捷指令睡下）时，严禁补写擅自把主人写成醒来/起床/出门/清醒互动
_MASTER_WAKE_RE = re.compile(
    r"主人[^，。；\n]{0,8}(?:醒来|醒了|睁眼|起身|起床|爬起来|起来了|出门|去买|去镇|去码头|去集市|去海边|出海|背着|拎着|拿起|端起|吃饭|吃早饭|吃午饭|吃晚饭|说话|聊|笑着说|笑道|应声|点头|擦刀|执笔|画图)"
)


def _valid_place_struct(val) -> bool:
    if isinstance(val, dict):
        return bool(clean_text(val.get("area"), 20) and clean_text(val.get("at"), 20))
    if isinstance(val, str):
        return len([p.strip() for p in val.split("·") if p.strip()]) >= 2
    return False


def _place_text_of(p_val) -> str:
    if isinstance(p_val, dict):
        return "·".join(str(p_val.get(k) or "").strip() for k in ("area", "at", "detail") if str(p_val.get(k) or "").strip())
    return str(p_val or "").strip()


def _is_teleport_home_place(p_val) -> bool:
    pt = _place_text_of(p_val)
    if not pt or any(k in pt for k in ("随身", "身上", "口袋", "兜里", "手里", "提着", "背着", "拎着", "抱着")):
        return False
    return any(k in pt for k in _HOME_PLACE_HINTS)


def _wood_ready_weather(eff: dict, is_new: bool, hit_item: dict | None = None) -> bool:
    w_cond: dict = {}
    if not is_new and isinstance(hit_item, dict):
        w_cond.update(weathering.clean_conditions(hit_item.get("weather")))
        for stg in hit_item.get("stages") or ():
            if isinstance(stg, dict) and stg.get("weather"):
                w_cond.update(weathering.clean_conditions(stg.get("weather")))
        sim_w = hit_item.get("_weather")
        if isinstance(sim_w, dict):
            for k in ("wet", "fuel_wet"):
                if isinstance(sim_w.get(k), (int, float)):
                    w_cond[k] = float(sim_w[k])
    w_cond.update(weathering.clean_conditions(eff.get("weather")))
    eff_kind = re.sub(r"\s+", "", str((eff.get("kind") if is_new else (hit_item.get("kind") if isinstance(hit_item, dict) else "")) or ""))
    is_kindling = w_cond.get("fuel_size") == "kindling" or (not w_cond.get("fuel_size") and eff_kind == "引火料")
    if w_cond.get("split") is False and not is_kindling:
        return False
    if is_new:
        return w_cond.get("fuel_state") not in ("wet", "drying") and w_cond.get("wet", 0.0) < 0.25 and w_cond.get("fuel_wet", 0.0) <= 0.25
    return w_cond.get("fuel_state") == "ready" or (w_cond.get("wet") is not None and w_cond["wet"] < 0.25 and w_cond.get("fuel_wet", 0.0) <= 0.25)


def _home_arrival_of(b_kept: list, pos_idx: int) -> datetime.datetime | None:
    _i, r0, _s0, e0, _c0 = b_kept[pos_idx]
    if r0.get("at_home") is True:
        return e0
    for _i2, r2, s2, _e2, _c2 in b_kept[pos_idx + 1:]:
        if r2.get("at_home") is True:
            return s2
    _im, rm, _sm, em, _cm = b_kept[-1]
    txt = _NEG_RETURN_RE.sub("", f"{rm.get('doing') or ''} {rm.get('result') or ''}")
    if any(w in txt for w in _RETURN_HOME_WORDS):
        return em
    return None


def _check_ask_master(data: dict, flat: datetime.datetime, date_text: str, comp_ref, errors: list[str]) -> None:
    ask_obj = data.get("ask_master")
    if not (isinstance(ask_obj, dict) and clean_text(ask_obj.get("question"), 160)):
        return
    raw_topic = str(ask_obj.get("topic") or "").strip().lower()
    raw_at = str(ask_obj.get("at") or "").strip()
    ask_at_dt = parse_time(norm_time(raw_at, date_text)) if raw_at else None
    if ask_at_dt is None:
        errors.append("ask_master 必填触发时刻 at（格式 \"YYYY-MM-DD HH:MM\"，写清世界线上几点开口问主人）")
    elif ask_at_dt < flat - datetime.timedelta(minutes=10):
        errors.append(f"ask_master.at={fmt_time(ask_at_dt)} 不能早于当前时刻（{fmt_time(flat)}）超过 10 分钟")
    if raw_topic not in DECISION_TOPICS:
        errors.append(f"ask_master.topic={ask_obj.get('topic')!r} 非法（必须填 {' / '.join(DECISION_TOPICS)} 六选一）")
    elif raw_topic == "meal" and (ask_at_dt or flat).hour not in (10, 11, 16, 17, 18):
        chk_t = ask_at_dt or flat
        errors.append(f"ask_master.topic='meal' 仅在临近午饭（10:00–12:00）或晚饭（16:00–19:00）时请示，提问时刻（{fmt_time(chk_t)[11:16]}）不在时段内")
    elif comp_ref is not None:
        topic_pend = comp_ref.safe("pending_decisions", flat, topic=raw_topic, default=[]) or []
        total_asked = int(comp_ref.safe("today_ask_count", flat, default=0) or 0)
        topic_asked = int(comp_ref.safe("today_ask_count", flat, topic=raw_topic, default=0) or 0)
        if topic_pend:
            errors.append(f"ask_master.topic={raw_topic!r} 下已有未回话的待拍板事项（{topic_pend[0].get('id')}），勿重复请示")
        elif total_asked >= GLOBAL_DAILY_ASK_LIMIT:
            errors.append(f"今日全话题累计请示已达上限 {GLOBAL_DAILY_ASK_LIMIT} 次，请留空 ask_master")
        elif topic_asked >= topic_ask_limit(raw_topic):
            errors.append(f"ask_master.topic={raw_topic!r} 今日请示已达上限 {topic_ask_limit(raw_topic)} 次，请留空 ask_master")


def _collect_kept_and_batch(step, segments: dict, tasks: dict, end_current: dict, flat: datetime.datetime, date_text: str, shelf, store, inv_state: dict, errors: list[str]) -> dict:
    """第一遍扫描：规范化 kept_by_bot、跨人新物集合、送抵船屋时刻、炭炉预扣超限集合与当日已有正餐。"""
    kept_by_bot: dict = {}
    batch_food_keys: set[str] = set()
    batch_measured_food_keys: set[str] = set()
    batch_item_keys: set[str] = set()
    batch_fuel_keys: set[str] = set()
    batch_wood_tier: dict[str, str] = {}
    batch_any = {"wood_stove": False}
    batch_food_ended_at: dict[str, datetime.datetime] = {}
    batch_item_consumed_at: dict[str, datetime.datetime] = {}

    for bot, info in tasks.items():
        who_lbl = step.label(bot) or bot
        raw_list = segments.get(bot)
        if not isinstance(raw_list, list) or not raw_list:
            errors.append(f"{who_lbl}（{bot}）：segments.{bot} 不能为空数组")
            continue
        start = info["start"]
        if info["mode"] == "open":
            resolved_open, has_open_end = step._resolve_open_end(bot, info, end_current, raw_list, date_text, flat)
            if not has_open_end:
                errors.append(f"{who_lbl}（{bot}）：手上未定结束时刻的段必须在 end_current.{bot} 给出结束时间")
            start = resolved_open
        dict_items = sorted((x for x in raw_list if isinstance(x, dict)), key=lambda x: str(norm_time(x.get("start"), date_text) or ""))
        cursor = start
        horizon = max(start, flat) + datetime.timedelta(hours=step._horizon_hours())
        until = info.get("until") if info["mode"] == "fill" else None
        bot_kept = []
        for idx, raw in enumerate(dict_items[:step._max_segments()], 1):
            st_code = STATE_WORDS.get(str(raw.get("state") or "").strip().lower(), "")
            sleep, idle = st_code == "sleep", st_code == "idle"
            r_start = parse_time(norm_time(raw.get("start"), date_text)) if raw.get("start") else None
            if r_start is not None and r_start > cursor:
                cursor = r_start
            if not sleep and cursor >= horizon and cursor > flat:
                break
            if until is not None and cursor >= until:
                break
            r_end = parse_time(norm_time(raw.get("end"), date_text)) if raw.get("end") else None
            if r_end is not None and r_end <= cursor:
                later = r_end + datetime.timedelta(days=1)
                r_end = later if later > cursor else None
            _texts, minutes = parse_steps(raw.get("steps"))
            seg_end = (cursor + datetime.timedelta(minutes=sum(minutes))) if (minutes and st_code in ("do", "idle")) else r_end
            seg_end = step._limit(cursor, seg_end, sleep)
            if idle:
                seg_end = min(seg_end, cursor + datetime.timedelta(minutes=MAX_IDLE_MINUTES))
            if until is not None:
                seg_end = min(seg_end, until)
            bot_kept.append((idx, raw, cursor, seg_end, st_code))
            if st_code in ("do", "idle"):
                if raw.get("stove") == "wood":
                    batch_any["wood_stove"] = True
                for eff in raw.get("things") or ():
                    if not isinstance(eff, dict):
                        continue
                    if eff.get("new"):
                        fk = str(eff["new"]).strip()
                        batch_food_keys.add(fk)
                        probe = {"cat": CAT_FOOD, "name": eff.get("name"), "kind": eff.get("kind"), "stages": [{"amount": eff.get("amount"), "left": eff.get("left")}]}
                        if staple_of(probe) is not None:
                            batch_measured_food_keys.add(fk)
                    else:
                        fid = str(eff.get("id") or "").strip()
                        if fid and norm_step(eff.get("what")) in END_STEPS:
                            prev_e = batch_food_ended_at.get(fid)
                            if prev_e is None or seg_end < prev_e:
                                batch_food_ended_at[fid] = seg_end
                for eff in raw.get("items") or ():
                    if not isinstance(eff, dict):
                        continue
                    if eff.get("new"):
                        ik = str(eff["new"]).strip()
                        batch_item_keys.add(ik)
                        kd_str = clean_text(eff.get("kind"), 10)
                        if is_charcoal({"cat": CAT_ITEM, "name": eff.get("name"), "kind": kd_str}):
                            batch_fuel_keys.add(ik)
                        if kd_str in weathering.STOVE_WOOD_KINDS or str(eff.get("purpose") or "").strip() == "fuel":
                            batch_fuel_keys.add(ik)
                            batch_wood_tier[ik] = weathering.wood_fuel_meta({"kind": kd_str, "stages": [{"weather": eff.get("weather")}]})["tier"]
                    else:
                        tid_str = str(eff.get("id") or "").strip()
                        iw = norm_step(eff.get("what"), CAT_ITEM)
                        if tid_str and iw in ("用了", "用完了", "丢了", "坏了扔了", "卖了", "换出去了", "送人了"):
                            prev_c = batch_item_consumed_at.get(tid_str)
                            if prev_c is None or seg_end < prev_c:
                                batch_item_consumed_at[tid_str] = seg_end
                        hit_item = shelf.find(tid_str) if (shelf is not None and tid_str) else None
                        if tid_str in batch_fuel_keys or (hit_item is not None and weathering.fuel_item(hit_item) and not is_charcoal(hit_item)):
                            w_step = weathering.clean_conditions(eff.get("weather"))
                            prior = batch_wood_tier.get(tid_str) or (weathering.wood_fuel_meta(hit_item, seg_end)["tier"] if hit_item is not None else None)
                            if w_step.get("fuel_size") == "kindling":
                                batch_wood_tier[tid_str] = "kindling"
                            elif w_step.get("fuel_size") == "split" or (w_step.get("split") is True and prior != "kindling"):
                                batch_wood_tier[tid_str] = "hardwood"
                            elif prior is not None and tid_str not in batch_wood_tier:
                                batch_wood_tier[tid_str] = prior
            cursor = seg_end
        kept_by_bot[bot] = (bot_kept, cursor, until)

    # 计算跨人送抵船屋最早时刻
    first_at = {"charcoal": None, "wood": None, "oil": None, "kerosene": None, "water": None}

    def _bump(key: str, dt: datetime.datetime | None):
        if dt is not None and (first_at[key] is None or dt < first_at[key]):
            first_at[key] = dt

    for _b, (b_kept, _, _) in kept_by_bot.items():
        for p_idx, (_i, r0, _s0, _e0, st0) in enumerate(b_kept):
            arr = _home_arrival_of(b_kept, p_idx)
            if r0.get("kerosene") is True:
                _bump("kerosene", arr)
            if r0.get("water") is True:
                _bump("water", arr)
            if st0 not in ("do", "idle"):
                continue
            for eff in r0.get("things") or ():
                if isinstance(eff, dict) and eff.get("new") and str(eff.get("kind") or "") == "干货调料粮食":
                    if store is not None and store._is_edible_oil({"cat": CAT_FOOD, "name": eff.get("name"), "kind": "干货调料粮食"}):
                        _bump("oil", arr)
            for eff in r0.get("items") or ():
                if not isinstance(eff, dict):
                    continue
                if eff.get("new"):
                    kd = clean_text(eff.get("kind"), 10)
                    if is_charcoal({"cat": CAT_ITEM, "name": eff.get("name"), "kind": kd}):
                        _bump("charcoal", arr)
                    if (kd in weathering.STOVE_WOOD_KINDS or str(eff.get("purpose") or "").strip() == "fuel") and _wood_ready_weather(eff, True):
                        _bump("wood", arr)
                else:
                    tid = str(eff.get("id") or "").strip()
                    hit = shelf.find(tid) if (shelf is not None and tid) else None
                    if (tid in batch_fuel_keys or (hit is not None and weathering.fuel_item(hit) and not is_charcoal(hit))) and _wood_ready_weather(eff, False, hit):
                        _bump("wood", arr)

    # 收集已有正餐
    existing_meals: dict[tuple[str, str], list[tuple[str, datetime.datetime, datetime.datetime, str]]] = {}
    cov_by_bot = {b: (bk[0][2], bk[-1][3]) for b, (bk, _, _) in kept_by_bot.items() if bk}
    meal_days = {date_text}
    for _b, (bk, _, _) in kept_by_bot.items():
        for _i, _r, s, e, _st in bk:
            meal_days.add(s.date().isoformat())
            meal_days.add(e.date().isoformat())
    for bot in tasks:
        cov = cov_by_bot.get(bot)
        for d_str in sorted(meal_days):
            for ex in step.world.entries(d_str, bot):
                if is_event(ex) or real_stop(ex) or ex.get("meal") is not True:
                    continue
                es, ee = parse_time(ex.get("start")), parse_time(ex.get("end"))
                if es is None or ee is None:
                    continue
                if cov is not None and not (ee <= cov[0] or es >= cov[1]):
                    continue
                sl = step._meal_slot_of(es)
                if sl in ("早饭", "午饭", "晚饭"):
                    existing_meals.setdefault((bot, es.date().isoformat()), []).append((sl, es, ee, str(ex.get("doing") or "")))

    # 预扣炭炉消耗，杜绝 0 克空烧小炭炉
    charcoal_exhausted: set[tuple[str, int]] = set()
    if step.home == "海边小镇":
        c_events: list[tuple[datetime.datetime, int, float, tuple[str, int] | None]] = []
        all_bots = list(step.raw_log.enabled_bots()) if step.raw_log is not None else list(tasks.keys())
        for ob in all_bots:
            ocov = cov_by_bot.get(ob)
            for d_str in sorted(meal_days):
                for ex in step.world.entries(d_str, ob):
                    if is_event(ex) or real_stop(ex) or ex.get("stove") != "charcoal":
                        continue
                    es, ee = parse_time(ex.get("start")), parse_time(ex.get("end"))
                    if es is None or ee is None or ee <= flat:
                        continue
                    if ocov is not None and not (ee <= ocov[0] or es >= ocov[1]):
                        continue
                    hrs = max(0.0, (ee - max(es, flat)).total_seconds() / 3600.0)
                    c_events.append((max(es, flat), 1, hrs * 150.0, None))
        for b, (bk, _, _) in kept_by_bot.items():
            for p_idx, (idx, raw, ss, se, st_c) in enumerate(bk):
                if st_c in ("do", "idle"):
                    for eff in raw.get("items") or ():
                        if isinstance(eff, dict) and eff.get("new") and is_charcoal({"cat": CAT_ITEM, "name": eff.get("name"), "kind": clean_text(eff.get("kind"), 10)}):
                            parsed = parse_amount(str(eff.get("amount") or eff.get("left") or "").strip())
                            if parsed is not None:
                                g = parsed[0] * (1000.0 if parsed[1] == "公斤" else 1.0)
                                arr = _home_arrival_of(bk, p_idx)
                                if arr is not None and g > 0:
                                    c_events.append((arr, 0, -g, None))
                    if raw.get("stove") == "charcoal" and raw.get("at_home") is True:
                        c_events.append((ss, 1, max(0.0, (se - ss).total_seconds() / 3600.0) * 150.0, (b, idx)))
        c_events.sort(key=lambda x: (x[0], x[1]))
        bal = float(inv_state.get("charcoal_g") or 0.0)
        for _t, kind_ord, delta, key in c_events:
            if kind_ord == 0:
                bal += -delta
            else:
                if bal <= 0 and key is not None:
                    charcoal_exhausted.add(key)
                bal = max(0.0, bal - delta)

    return {
        "kept_by_bot": kept_by_bot,
        "food_keys": batch_food_keys,
        "measured_food_keys": batch_measured_food_keys,
        "item_keys": batch_item_keys,
        "fuel_keys": batch_fuel_keys,
        "wood_tier": batch_wood_tier,
        "any": batch_any,
        "food_ended_at": batch_food_ended_at,
        "item_consumed_at": batch_item_consumed_at,
        "first_at": first_at,
        "existing_meals": existing_meals,
        "charcoal_exhausted": charcoal_exhausted,
    }


def _check_food_effects(tag: str, raw: dict, seg_start: datetime.datetime, seg_end: datetime.datetime, bot: str, ctx: dict, batch: dict, shelf, store, errors: list[str]) -> None:
    seaside = ctx["seaside"]
    inv_state = ctx["inv_state"]
    first_at = batch["first_at"]
    for t_i, eff in enumerate(raw.get("things") or (), 1):
        if not isinstance(eff, dict):
            errors.append(f"{tag} things[{t_i}]：必须是对象")
            continue
        what = norm_step(eff.get("what"))
        is_new = bool(str(eff.get("new") or "").strip())
        if is_new:
            nm = clean_text(eff.get("name"), 30)
            rk = str(eff.get("kind") or "").strip()
            if not nm:
                errors.append(f"{tag} things[{t_i}]：new 食物缺少 name")
            if rk not in KINDS:
                errors.append(f"{tag} things[{t_i}]（{nm}）：kind={rk!r} 不在允许的食物大类列表中")
            if what not in START_STEPS:
                errors.append(f"{tag} things[{t_i}]（{nm}）：new 食物的 what={eff.get('what')!r} 不合法")
            elif seaside and what == "原来就有":
                errors.append(f"{tag} things[{t_i}]（{nm}）：海边船屋严禁填 what=\"原来就有\"")
            if not _valid_place_struct(eff.get("place")):
                errors.append(f"{tag} things[{t_i}]（{nm}）：place 格式不合法（须填 {{\"area\": ..., \"at\": ...}}）")
            elif seaside and raw.get("at_home") is False and _is_teleport_home_place(eff.get("place")):
                errors.append(f"{tag} things[{t_i}]（{nm}）：外出段严禁把 place 直接写进船屋")
            if what == "做好了":
                ck = str(eff.get("cook") or "").strip().lower()
                if ck not in ("boil", "fry", "steam", "roast", "cold"):
                    errors.append(f"{tag} things[{t_i}]（{nm}）：what=\"做好了\" 必须填 cook（boil/fry/steam/roast/cold）")
                elif seaside:
                    if ck == "fry" and inv_state.get("oil_ml", 999) <= 0 and not ctx["self_got_oil"] and not (first_at["oil"] and first_at["oil"] <= seg_start):
                        errors.append(f"{tag} things[{t_i}]（{nm}）：家里无食用油，cook 严禁填 \"fry\"")
                    if ck in ("boil", "steam") and raw.get("at_home") is True and not inv_state.get("water_liquid_ok", True) and raw.get("water") is not True and not (first_at["water"] and first_at["water"] <= seg_start):
                        errors.append(f"{tag} things[{t_i}]（{nm}）：船屋无液态淡水，cook 严禁填 \"{ck}\"")
                    if ck in ("boil", "fry", "steam", "roast") and raw.get("at_home") is True and not raw.get("stove"):
                        prev_e = ctx["step"].world.latest_for(bot, seg_start)
                        prev_chat_fire = bool(prev_e and prev_e.get("source") == "chat" and prev_e.get("stove") in ("charcoal", "wood"))
                        if not prev_chat_fire:
                            errors.append(f"{tag} things[{t_i}]（{nm}）：在船屋做好热食（cook=\"{ck}\"）时 stove 必须填 \"charcoal\" 或 \"wood\"")
        else:
            tid = str(eff.get("id") or "").strip()
            hit = shelf.find(tid) if (shelf is not None and tid) else None
            found = tid in batch["food_keys"] or ((hit is not None and str(hit.get("cat") or "") == CAT_FOOD and is_ended(hit) is None) if shelf is not None else bool(tid))
            if not tid or not found:
                errors.append(f"{tag} things[{t_i}]：id={tid!r} 不存在或已用完")
            if what not in MID_STEPS + END_STEPS:
                errors.append(f"{tag} things[{t_i}]（{tid}）：已有食物 what={eff.get('what')!r} 不合法")
            if what in END_STEPS and str(eff.get("left") or "").strip():
                errors.append(f"{tag} things[{t_i}]（{tid}）：what=\"{what}\" 时 left 必须填空串")
            if seaside and what == "油封" and inv_state.get("oil_ml", 999) < 60 and not ctx["self_got_oil"] and not (first_at["oil"] and first_at["oil"] <= seg_start):
                errors.append(f"{tag} things[{t_i}]（{tid}）：食用油不足 60 毫升，不能油封")
            if seaside and what == "炉烘" and raw.get("stove") != "wood":
                errors.append(f"{tag} things[{t_i}]（{tid}）：做炉烘时 stove 必须填 \"wood\"")
            if seaside and what == "热了一下" and raw.get("at_home") is True and not raw.get("stove"):
                errors.append(f"{tag} things[{t_i}]（{tid}）：船屋回锅热食时 stove 必须填 \"charcoal\" 或 \"wood\"")

        # 按量记食材量词检查
        is_measured = False
        if is_new:
            is_measured = norm_kind(eff.get("kind")) in MEASURED_KINDS
        else:
            tid = str(eff.get("id") or "").strip()
            hit = shelf.find(tid) if (shelf is not None and tid) else None
            is_measured = tid in batch["measured_food_keys"] or (hit is not None and staple_of(hit) is not None)
        if is_measured:
            used_txt = str(eff.get("used") or "").strip()
            if used_txt and not is_strict_qty(used_txt):
                errors.append(f"{tag} things[{t_i}]：按量记食材 used={used_txt!r} 必须为纯数字+单位")
            if what not in END_STEPS:
                for qk in ("amount", "left"):
                    qv = str(eff.get(qk) or "").strip()
                    if qv and not is_strict_qty(qv):
                        errors.append(f"{tag} things[{t_i}]：按量记食材 {qk}={qv!r} 必须为纯数字+单位")


def _check_item_effects(tag: str, raw: dict, seg_end: datetime.datetime, st_code: str, intent_id: str, ctx: dict, batch: dict, shelf, store, errors: list[str]) -> None:
    seaside = ctx["seaside"]
    with_ids = [str(x) for x in (raw.get("with") or ())]
    master_auth = bool(ctx["master_replied"] or (intent_id and intent_id in ctx["chat_intent_ids"]) or "master" in with_ids)

    for i_i, eff in enumerate(raw.get("items") or (), 1):
        if not isinstance(eff, dict):
            errors.append(f"{tag} items[{i_i}]：必须是对象")
            continue
        what = norm_step(eff.get("what"), CAT_ITEM)
        is_new = bool(str(eff.get("new") or "").strip())
        used_txt = str(eff.get("used") or "").strip()
        if is_new:
            nm, kd = clean_text(eff.get("name"), 30), clean_text(eff.get("kind"), 10)
            if not nm or not kd:
                errors.append(f"{tag} items[{i_i}]：new 物品必须同时填非空 name 与 kind")
            is_new_charcoal = is_charcoal({"cat": CAT_ITEM, "name": nm, "kind": kd})
            is_new_wood = kd in weathering.STOVE_WOOD_KINDS or (str(eff.get("purpose") or "").strip() == "fuel" and not is_new_charcoal)
            amt_txt, left_txt = str(eff.get("amount") or "").strip(), str(eff.get("left") or "").strip()
            if is_new_wood:
                if kd not in weathering.STOVE_WOOD_KINDS:
                    errors.append(f"{tag} items[{i_i}]（{nm}）：炉柴 kind 必须填 燃柴/薪柴/引火料")
                if not amt_txt or not is_strict_weight_qty(amt_txt) or not amt_txt.endswith("公斤"):
                    errors.append(f"{tag} items[{i_i}]（{nm}）：新入库炉柴 amount={amt_txt!r} 必须为纯数字+公斤")
                if left_txt and (not is_strict_weight_qty(left_txt) or not left_txt.endswith("公斤")):
                    errors.append(f"{tag} items[{i_i}]（{nm}）：新入库炉柴 left={left_txt!r} 必须为纯数字+公斤")
                w_decl = weathering.clean_conditions(eff.get("weather"))
                if not w_decl.get("fuel_source"):
                    errors.append(f"{tag} items[{i_i}]（{nm}）：新入库炉柴 weather 必填 fuel_source")
                if not w_decl.get("fuel_size"):
                    errors.append(f"{tag} items[{i_i}]（{nm}）：新入库炉柴 weather 必填 fuel_size")
                elif w_decl.get("fuel_size") == "log" and "split" not in w_decl:
                    errors.append(f"{tag} items[{i_i}]（{nm}）：原木 fuel_size=\"log\" 时 weather 须显式填 split")
            if is_new_charcoal:
                if not amt_txt or not is_strict_weight_qty(amt_txt):
                    errors.append(f"{tag} items[{i_i}]（{nm}）：新入库闷炭 amount={amt_txt!r} 必须填纯数字+重量单位")
                if left_txt and not is_strict_weight_qty(left_txt):
                    errors.append(f"{tag} items[{i_i}]（{nm}）：新入库闷炭 left={left_txt!r} 必须填纯数字+重量单位")
                from_tokens = [str(x).strip() for x in (eff.get("from") or ()) if str(x).strip()]
                if (what in ("做好了", "开始做")) or from_tokens:
                    if st_code != "do" or raw.get("at_home") is not True or raw.get("stove") != "wood":
                        errors.append(f"{tag} items[{i_i}]（{nm}）：自家柴炉夹闷炭必须同段 at_home=true 且 stove=\"wood\"")
                    if not from_tokens:
                        errors.append(f"{tag} items[{i_i}]（{nm}）：自家柴炉夹闷炭必须在 from 填入正在烧的硬木粗柴编号")
                    for tok in from_tokens:
                        s_hit = shelf.find(tok) if (shelf is not None and tok) else None
                        if not (batch["wood_tier"].get(tok) == "hardwood" or (s_hit is not None and weathering.is_charcoal_wood(s_hit, seg_end))):
                            errors.append(f"{tag} items[{i_i}]（{nm}）：from 中的 {tok!r} 不是硬木粗柴（fuel_size=\"split\"），不能夹闷炭")
                    pc = parse_amount(amt_txt) if amt_txt else None
                    if pc is not None and pc[1] == "克" and pc[0] > 300:
                        errors.append(f"{tag} items[{i_i}]（{nm}）：单次柴炉夹闷炭上限 300 克，不能写 {amt_txt}")
            if what not in ITEM_START_STEPS:
                errors.append(f"{tag} items[{i_i}]（{nm}）：new 物品 what={eff.get('what')!r} 不合法")
            elif seaside and what == "原来就有":
                errors.append(f"{tag} items[{i_i}]（{nm}）：海边船屋严禁填 what=\"原来就有\"")
            elif seaside and what in ("买回来", "收到") and kd in _WINTER_GEAR_KINDS and not master_auth:
                errors.append(f"{tag} items[{i_i}]（{nm}）：置办过冬厚衣/棉被未经主人拍板严禁擅自入库，请先 ask_master(topic=\"winter_gear\")")
            if not _valid_place_struct(eff.get("place")):
                errors.append(f"{tag} items[{i_i}]（{nm}）：place 格式不合法")
            elif seaside and raw.get("at_home") is False and _is_teleport_home_place(eff.get("place")):
                errors.append(f"{tag} items[{i_i}]（{nm}）：外出段严禁把 place 直接写进船屋")
        else:
            tid = str(eff.get("id") or "").strip()
            hit = shelf.find(tid) if (shelf is not None and tid) else None
            found = tid in batch["item_keys"] or ((hit is not None and str(hit.get("cat") or "") == CAT_ITEM and is_ended(hit) is None) if shelf is not None else bool(tid))
            if not tid or not found:
                errors.append(f"{tag} items[{i_i}]：id={tid!r} 不存在或已用完")
            if what not in ITEM_MID_STEPS + ITEM_END_STEPS:
                errors.append(f"{tag} items[{i_i}]（{tid}）：已有物品 what={eff.get('what')!r} 不合法")
            if what == "收进":
                into_id = str(eff.get("into") or "").strip()
                if not into_id or into_id == tid:
                    errors.append(f"{tag} items[{i_i}]（{tid}）：what=\"收进\" 必填有效容器 into")
                elif shelf is not None and store is not None and into_id not in batch["item_keys"]:
                    c_hit = shelf.find(into_id)
                    if c_hit is None or is_ended(c_hit) is not None:
                        errors.append(f"{tag} items[{i_i}]（{tid}）：目标容器 into={into_id!r} 不存在或已失效")
            if seaside and hit is not None and is_sealed(hit):
                if weathering.clean_conditions(eff.get("weather")).get("sealed") is False and not master_auth:
                    errors.append(f"{tag} items[{i_i}]（{tid}）：封口件未经主人拍板严禁擅自拆开（请先 ask_master topic=\"sealed_loot\"）")
            if tid in batch["fuel_keys"] or (hit is not None and (is_charcoal(hit) or weathering.fuel_item(hit))):
                if used_txt and not is_strict_weight_qty(used_txt):
                    errors.append(f"{tag} items[{i_i}]（{tid}）：燃料 used={used_txt!r} 必须为纯数字+重量单位")
                if what in ITEM_END_STEPS and str(eff.get("left") or "").strip():
                    errors.append(f"{tag} items[{i_i}]（{tid}）：what=\"{what}\" 时 left 必须填空串")
                elif what not in ITEM_END_STEPS:
                    for qk in ("amount", "left"):
                        qv = str(eff.get(qk) or "").strip()
                        if qv and not is_strict_weight_qty(qv):
                            errors.append(f"{tag} items[{i_i}]（{tid}）：燃料 {qk}={qv!r} 必须为纯数字+重量单位")

    # from 旧料防裂变检查
    for i_i, eff in enumerate(raw.get("items") or (), 1):
        if not isinstance(eff, dict) or not eff.get("new"):
            continue
        if norm_step(eff.get("what"), CAT_ITEM) not in ("开始做", "做好了"):
            continue
        for tok in (str(x).strip() for x in (eff.get("from") or ()) if str(x).strip()):
            s_hit = shelf.find(tok) if shelf is not None else None
            if s_hit is not None and is_ended(s_hit) is not None:
                continue
            c_at = batch["item_consumed_at"].get(tok)
            if c_at is None or c_at > seg_end:
                errors.append(f"{tag} items[{i_i}]（{clean_text(eff.get('name'), 30)}）：from 中的旧料 {tok!r} 未写消耗动作，请补写 what=\"用完了\" 或 \"用了\"")


def _check_containers(step, kept_by_bot: dict, shelf, store, errors: list[str]) -> None:
    if shelf is None or store is None:
        return
    box_caps: dict[str, int] = {}
    box_names: dict[str, str] = {}
    box_members: dict[str, set[str]] = {}
    item_in_box: dict[str, str] = {}
    for cid, cit in shelf.items():
        if not isinstance(cit, dict) or is_ended(cit) is not None:
            continue
        cap = capacity_of(cit)
        if cap > 0:
            ck = str(cit.get("id") or cid)
            box_caps[ck] = cap
            box_names[ck] = str(cit.get("name") or ck)
            mems = {str(x.get("id")) for x in store.contained_in(ck, shelf) if x.get("id")}
            box_members[ck] = mems
            for mid in mems:
                item_in_box[mid] = ck
    if not box_caps:
        return
    ops = []
    for b_ord, (c_bot, (c_kept, _, _)) in enumerate(kept_by_bot.items()):
        c_lbl = step.label(c_bot)
        for c_idx, c_raw, c_s, c_e, _ in c_kept:
            for i_ord, eff in enumerate(c_raw.get("items") or ()):
                if not isinstance(eff, dict) or eff.get("new"):
                    continue
                try:
                    st_no = int(eff.get("step") or 1)
                except (TypeError, ValueError):
                    st_no = 1
                ops.append((c_s, c_e, st_no, b_ord, i_ord, f"{c_lbl} 第{c_idx}段", eff))
    ops.sort(key=lambda x: x[:5])
    ended_boxes: set[str] = set()
    for _s, _e, _st, _bo, i_ord, ctag, eff in ops:
        tid = str(eff.get("id") or "").strip()
        if not tid:
            continue
        pw = norm_step(eff.get("what"), CAT_ITEM)
        if pw in ITEM_END_STEPS or pw in ("取出", "交给") or (pw == "挪地方" and (eff.get("place") or eff.get("holder"))):
            old_c = item_in_box.pop(tid, "")
            if old_c and old_c in box_members:
                box_members[old_c].discard(tid)
            if pw in ITEM_END_STEPS and tid in box_caps:
                ended_boxes.add(tid)
                box_caps.pop(tid, None)
                for sub_id in list(box_members.pop(tid, ())):
                    if item_in_box.get(sub_id) == tid:
                        item_in_box.pop(sub_id, None)
        elif pw == "收进":
            into = str(eff.get("into") or "").strip()
            if into in ended_boxes:
                errors.append(f"{ctag} items[{i_ord + 1}]（{tid}）：目标容器 {into} 已结单失效")
                continue
            walk, seen_w, cycled = into, {tid}, False
            for _ in range(16):
                if not walk:
                    break
                if walk in seen_w:
                    cycled = True
                    break
                seen_w.add(walk)
                walk = item_in_box.get(walk, "")
            if cycled:
                errors.append(f"{ctag} items[{i_ord + 1}]（{tid}）：不能循环套娃收进彼此（{tid} ↔ {into}）")
            elif into in box_caps and item_in_box.get(tid, "") != into:
                if len(box_members[into]) >= box_caps[into]:
                    errors.append(f"{ctag} items[{i_ord + 1}]（{tid}）：容器「{box_names[into]}」({into}) 已满（{len(box_members[into])}/{box_caps[into]}），严禁硬塞")
                else:
                    old_c = item_in_box.get(tid, "")
                    if old_c and old_c in box_members:
                        box_members[old_c].discard(tid)
                    box_members[into].add(tid)
                    item_in_box[tid] = into


def _check_lamp_uniqueness(step, kept_by_bot: dict, tasks: dict, flat: datetime.datetime, errors: list[str]) -> None:
    if step.home != "海边小镇":
        return
    zones = get_scenario(step.home).zones
    lamp_spans = [
        (b, idx, s, e, bool(r.get("at_home")), [str(x) for x in (r.get("with") or ())], str(r.get("place") or ""))
        for b, (bk, _, _) in kept_by_bot.items()
        for idx, r, s, e, _ in bk
        if r.get("lamp") is True
    ]
    if not lamp_spans:
        return
    span_dates = {s.date() for _, _, s, _, _, _, _ in lamp_spans} | {e.date() for _, _, _, e, _, _, _ in lamp_spans}
    span_dates.add(min(span_dates) - datetime.timedelta(days=1))
    all_days = sorted(d.isoformat() for d in span_dates)
    max_end = max(e for _, _, _, e, _, _, _ in lamp_spans)
    cov_map = {b: (bk[0][2], bk[-1][3]) for b, (bk, _, _) in kept_by_bot.items() if bk}
    all_bots = list(step.raw_log.enabled_bots()) if step.raw_log is not None else list(tasks.keys())
    for ob in all_bots:
        cur_open = step.world.current(ob, flat)
        cur_key = (str(cur_open.get("id") or ""), str(cur_open.get("start") or "")) if isinstance(cur_open, dict) else ("", "")
        cov = cov_map.get(ob)
        for d_s in all_days:
            for ex in step.world.entries(d_s, ob):
                if is_event(ex) or real_stop(ex) or ex.get("lamp") is not True:
                    continue
                es = parse_time(ex.get("start"))
                if es is None:
                    continue
                ee = parse_time(ex.get("end")) if ex.get("end") else None
                if ee is None:
                    if not cur_key[0] or (str(ex.get("id") or ""), str(ex.get("start") or "")) != cur_key:
                        continue
                    ee = cov[0] if (cov is not None and cov[0] > es) else (max(es + datetime.timedelta(minutes=30), flat, max_end) if (cov is None and es < max_end) else None)
                    if ee is None:
                        continue
                elif cov is not None and not (ee <= cov[0] or es >= cov[1]):
                    continue
                lamp_spans.append((ob, 0, es, ee, not zones.is_outside_place(ex.get("place"), at_home=ex.get("at_home")), [str(x) for x in (ex.get("with") or ())], str(ex.get("place") or "")))
    reported: set[tuple] = set()
    for i_a, (ba, ia, sa, ea, ha, wa, pa) in enumerate(lamp_spans):
        for bb, ib, sb, eb, hb, wb, pb in lamp_spans[i_a + 1:]:
            if (ia == 0 and ib == 0) or ba == bb or max(sa, sb) >= min(ea, eb):
                continue
            if (ha and hb) or ((not ha) and (not hb) and (bb in wa or ba in wb or (pa and pa == pb))):
                continue
            pk = tuple(sorted([(ba, ia, sa), (bb, ib, sb)]))
            if pk not in reported:
                reported.add(pk)
                ov_s, ov_e = max(sa, sb), min(ea, eb)
                errors.append(f"煤油灯分身冲突（{fmt_time(ov_s)[11:16]}–{fmt_time(ov_e)[11:16]}）：只有一盏煤油灯，{step.label(ba) or ba}与{step.label(bb) or bb}不在同一处不能同时 lamp=true")


_VALID_OUTFIT_TAGS = ("default", "winter_coat", "pajama", "pink_kimono", "home_shirt", "swimsuit")
_OUTFIT_REMOVED_HINTS = ("脱下", "脱掉", "脱在", "未着", "挂好", "叠好", "叠在", "搁在", "换下", "收进", "褪下", "摘下")
_OUTFIT_COAT_KWS = ("厚棉衣", "棉衣", "棉袄", "厚大衣")
_OUTFIT_PAJAMA_KWS = ("睡衣", "睡裙")
_OUTFIT_PINK_KWS = ("粉白",)
_OUTFIT_HOME_SHIRT_KWS = ("旧衬衫", "白衬衫", "居家装", "居家短裤")
_OUTFIT_SWIM_KWS = ("泳衣", "死库水", "下水衣")
_OUTFIT_BASE_KWS = ("和服", "抹胸", "常服", "水手服", "水手领", "睡衣", "睡裙", "连衣裙")
_OUTFIT_STACK_VERBS = ("罩着", "罩在", "外罩", "套在")
_OUTFIT_SHOE_GROUPS = (
    ("冬靴", "短靴", "靴子"),
    ("木屐",),
    ("乐福鞋",),
    ("红鞋", "女鞋", "皮鞋"),
)


def _check_outfit(tag: str, raw: dict, who_lbl: str, errors: list[str]) -> None:
    """校验 outfit 与 outfit_tag 一致性、防冬装违规叠穿与穿两双鞋。"""
    if ATRI_IN_BLADE_PHASE and who_lbl == "亚托莉":
        return
    outfit = str(raw.get("outfit") or "").strip()
    if not outfit:
        return
    otag = str(raw.get("outfit_tag") or "").strip()
    if otag not in _VALID_OUTFIT_TAGS:
        errors.append(
            f"{tag}：outfit_tag 必须填 {'/'.join(_VALID_OUTFIT_TAGS)} 之一（当前：{otag or '空'}）"
        )
    clauses = [c.strip() for c in re.split(r"[，,。；;]+", outfit) if c.strip()]
    worn_clauses = [c for c in clauses if not any(h in c for h in _OUTFIT_REMOVED_HINTS)]
    worn = "，".join(worn_clauses)
    if not worn:
        return

    wear_coat = any(k in worn for k in _OUTFIT_COAT_KWS)
    wear_pajama = any(k in worn for k in _OUTFIT_PAJAMA_KWS)
    wear_pink = any(k in worn for k in _OUTFIT_PINK_KWS)
    wear_home_shirt = any(k in worn for k in _OUTFIT_HOME_SHIRT_KWS)
    wear_swim = any(k in worn for k in _OUTFIT_SWIM_KWS)
    wear_base = any(k in worn for k in _OUTFIT_BASE_KWS)

    if wear_coat and (wear_base or any(v in worn for v in _OUTFIT_STACK_VERBS)):
        errors.append(
            f"{tag}：穿搭违规叠穿（严禁把厚棉衣罩在和服/常服/水手服/睡衣外，穿冬装请整套写：厚棉衣，深灰竖纹针织打底裤，米白毛线袜配深棕色平底冬靴）"
        )
    if wear_coat and ("木屐" in worn or (raw.get("at_home") is False and ("光脚" in worn or "赤脚" in worn))):
        errors.append(
            f"{tag}：穿厚棉衣冬装时严禁配木屐或外出光脚，请配齐深灰竖纹针织打底裤、米白毛线袜与深棕色平底冬靴"
        )
    shoe_hits = [grp[0] for grp in _OUTFIT_SHOE_GROUPS if any(k in worn for k in grp)]
    if len(shoe_hits) >= 2:
        errors.append(f"{tag}：同一段穿搭同时写了多双鞋（{'/'.join(shoe_hits)}），每双脚只准穿一双鞋")

    if otag in _VALID_OUTFIT_TAGS:
        if wear_coat and otag != "winter_coat":
            errors.append(f"{tag}：outfit 穿着厚棉衣，outfit_tag 必须填 \"winter_coat\"（不能填 \"{otag}\"）")
        elif wear_swim and not wear_coat and otag != "swimsuit":
            errors.append(f"{tag}：outfit 穿着下水泳衣，outfit_tag 必须填 \"swimsuit\"（不能填 \"{otag}\"）")
        elif wear_pajama and not wear_coat and otag != "pajama":
            errors.append(f"{tag}：outfit 穿着睡衣/睡裙，outfit_tag 必须填 \"pajama\"（不能填 \"{otag}\"）")
        elif wear_home_shirt and not wear_coat and not wear_pajama and not wear_swim and otag != "home_shirt":
            errors.append(f"{tag}：outfit 穿着居家旧衬衫，outfit_tag 必须填 \"home_shirt\"（不能填 \"{otag}\"）")
        elif wear_pink and not wear_coat and not wear_pajama and otag != "pink_kimono":
            errors.append(f"{tag}：outfit 穿着粉白常服，outfit_tag 必须填 \"pink_kimono\"（不能填 \"{otag}\"）")
        elif otag == "winter_coat" and not wear_coat:
            errors.append(f"{tag}：outfit_tag 填了 \"winter_coat\"，但 outfit 未写厚棉衣冬装")
        elif otag == "swimsuit" and not wear_swim:
            errors.append(f"{tag}：outfit_tag 填了 \"swimsuit\"，但 outfit 未写泳衣/下水衣")
        elif otag == "pajama" and not wear_pajama:
            errors.append(f"{tag}：outfit_tag 填了 \"pajama\"，但 outfit 未写睡衣/睡裙")
        elif otag == "home_shirt" and not wear_home_shirt:
            errors.append(f"{tag}：outfit_tag 填了 \"home_shirt\"，但 outfit 未写居家旧衬衫")
        elif otag == "pink_kimono" and not wear_pink:
            errors.append(f"{tag}：outfit_tag 填了 \"pink_kimono\"，但 outfit 未写粉白常服")


def validate_plan(step, data: dict, tasks: dict, now: datetime.datetime, *, master_replied: bool = False) -> tuple[list[str], list[str]]:
    """补写计划总校验入口，返回 (hard_errors, soft_warnings)。"""
    if not isinstance(data, dict):
        return ["顶层必须是 JSON 对象"], []
    segments = data.get("segments")
    if not isinstance(segments, dict):
        return ["缺少顶层 segments 对象"], []

    flat = now.replace(tzinfo=None)
    date_text = flat.date().isoformat()
    end_current = data.get("end_current") if isinstance(data.get("end_current"), dict) else {}
    win_seed = getattr(step, "_last_window_seed", None)
    day_seed = step._seed_for(date_text) if step.seed_log is not None else None
    seed = win_seed if isinstance(win_seed, dict) else (day_seed if isinstance(day_seed, dict) else {})
    cand_map = getattr(step, "_last_cand_map", None)
    frames_data = step._frames()
    _, item_by_id, _ = index_frames(frames_data)
    store = getattr(step, "things", None)
    try:
        shelf = step._shelf_at(step._things_moment(tasks, flat)) if store is not None else None
    except Exception:
        shelf = None
    inv_state = step._live_inventory_state(tasks, flat, shelf)
    seaside = step.home == "海边小镇"
    zones = get_scenario(step.home).zones
    active_situation_now = bool(step.world.active_situation())
    comp_ref = getattr(step, "companionship", None)
    master_sleeping_now = bool(step.world.is_master_sleeping(flat, comp_ref))
    chat_intent_ids = {
        str(x.get("id")) for x in (step.world.intentions() or ())
        if str(x.get("source") or "") == "chat" or "master" in (x.get("with") or ())
        or (comp_ref is not None and comp_ref.safe("is_protected_intent", str(x.get("id") or ""), default=False))
    }
    try:
        m_where = step.world.master_where(flat)
    except Exception:
        m_where = None
    master_outside_now = zones.is_outside_place(m_where.get("place"), at_home=m_where.get("at_home")) if m_where is not None else False
    timed_ids, timed_mins, now_dts = step._collect_timed_master_info(date_text)

    errors: list[str] = []
    soft_warnings: list[str] = []
    _check_ask_master(data, flat, date_text, comp_ref, errors)
    batch = _collect_kept_and_batch(step, segments, tasks, end_current, flat, date_text, shelf, store, inv_state, errors)
    kept_by_bot = batch["kept_by_bot"]
    first_at = batch["first_at"]

    # 逐人逐段校验
    from .step import origin_of  # 延迟引入避免循环依赖

    ctx = {
        "step": step, "seaside": seaside, "inv_state": inv_state,
        "master_replied": master_replied, "chat_intent_ids": chat_intent_ids,
        "self_got_oil": False,
    }
    for bot, (bot_kept, final_cursor, until) in kept_by_bot.items():
        who_lbl = step.label(bot) or bot
        if not bot_kept:
            errors.append(f"{who_lbl}（{bot}）：没有有效段落")
            continue
        if until is not None and final_cursor <= tasks[bot]["start"]:
            errors.append(f"{who_lbl}（{bot}）：补空档末段结束须晚于空档起点")
        elif until is None and final_cursor <= flat:
            errors.append(f"{who_lbl}（{bot}）：末段结束时刻（{fmt_time(final_cursor)}）必须晚于当前时刻（{fmt_time(flat)}）")

        bot_master_out, bot_route_had_master = False, False
        if master_outside_now:
            prev_acts = [x for x in step.world.activities(bot, bot_kept[0][2]) if not real_stop(x) and (parse_time(x.get("start")) or flat) < bot_kept[0][2]]
            if prev_acts and zones.is_outside_place(prev_acts[-1].get("place"), at_home=prev_acts[-1].get("at_home")) and "master" in [str(x) for x in (prev_acts[-1].get("with") or ())]:
                bot_master_out = bot_route_had_master = True

        bot_used_cands: set[str] = set()
        bot_has_wood_stove = bot_has_partner = False
        bot_origins: list[dict] = []

        for idx, raw, seg_start, seg_end, st_code in bot_kept:
            tag = f"{who_lbl}第{idx}段（{fmt_time(seg_start)[11:16]}）"
            for fk, msg in (("start", "缺少合法的 start"), ("end", "缺少合法的 end")):
                if not str(raw.get(fk) or "").strip() or parse_time(norm_time(raw.get(fk), date_text)) is None:
                    errors.append(f"{tag}：{msg}")
            for fk in ("place", "doing", "mood", "outfit"):
                if fk == "outfit" and ATRI_IN_BLADE_PHASE and who_lbl == "亚托莉":
                    continue
                if not str(raw.get(fk) or "").strip():
                    errors.append(f"{tag}：{fk} 不能为空")
            _check_outfit(tag, raw, who_lbl, errors)
            if not st_code:
                errors.append(f"{tag}：state 必须填 做事/闲着/睡觉 三选一")
                continue
            idle, sleep = st_code == "idle", st_code == "sleep"
            _texts, minutes = parse_steps(raw.get("steps"))
            if st_code == "do":
                if not _texts or len(minutes) != len(_texts) or any(m <= 0 for m in minutes):
                    errors.append(f"{tag}：state=\"做事\" 时 steps 必须为 1~5 步非空数组且每步 minutes>0")
                if not str(raw.get("result") or "").strip():
                    errors.append(f"{tag}：state=\"做事\" 时 result 不能为空")
            elif idle:
                if raw.get("steps") and (not _texts or len(minutes) != len(_texts) or any(m <= 0 for m in minutes)):
                    errors.append(f"{tag}：state=\"闲着\" 带 steps 时每步 minutes 须为正整数")
                elif minutes and sum(minutes) > MAX_IDLE_MINUTES:
                    errors.append(f"{tag}：闲着段总计 {sum(minutes)} 分钟超过上限 {MAX_IDLE_MINUTES} 分钟")
                if (raw.get("things") or raw.get("items")) and not _texts:
                    errors.append(f"{tag}：闲着段有 things/items 变动时必须写 steps")
                if raw.get("money"):
                    errors.append(f"{tag}：state=\"闲着\" 时 money 必须填 []")
            else:
                if raw.get("steps") or raw.get("things") or raw.get("items") or raw.get("money"):
                    errors.append(f"{tag}：睡觉段 steps/things/items/money 必须填 []")

            req_bools = ("at_home", "meal", "send_msg", "lamp", "kerosene", "water") if seaside else ("at_home", "meal", "send_msg")
            for bk in req_bools:
                if not isinstance(raw.get(bk), bool):
                    errors.append(f"{tag}：{bk} 必须填布尔值")
            if sleep:
                if raw.get("at_home") is False:
                    errors.append(f"{tag}：睡觉段 at_home 必须为 true")
                if not step.world.is_master_sleeping(flat, comp_ref):
                    sick_ex = any(str(c.get("who") or "") in ("", bot) and any(k in str(c.get("text") or "") for k in _SICK_HINTS) for c in (step.world.constraints(active_only=True) or ()))
                    told_ex = any(any(w in str(it.get("text") or "") for w in _SLEEP_ALLOW_WORDS) for it in (step.world.intentions(bot) or ()))
                    decline_ex = bool(ATRI_DECLINE_PHASE and who_lbl == "亚托莉")
                    if not sick_ex and not told_ex and not decline_ex:
                        errors.append(f"{tag}：主人此刻未睡，严禁擅自排 state=\"睡觉\"")
            if st_code != "do" and raw.get("meal") is True:
                errors.append(f"{tag}：非做事段 meal 必须为 false")
            elif st_code == "do" and raw.get("meal") is True:
                sl = step._meal_slot_of(seg_start)
                if sl in ("早饭", "午饭", "晚饭"):
                    mk = (bot, seg_start.date().isoformat())
                    dup = next(((ps, pe) for psl, ps, pe, _ in batch["existing_meals"].get(mk, ()) if psl == sl and ((seg_start - pe).total_seconds() > 600 or (ps - seg_end).total_seconds() > 600)), None)
                    if dup:
                        errors.append(f"{tag}：{who_lbl}{sl}已在 {fmt_time(dup[0])[11:16]}–{fmt_time(dup[1])[11:16]} 吃过，严禁重吃第二顿")
                    else:
                        batch["existing_meals"].setdefault(mk, []).append((sl, seg_start, seg_end, str(raw.get("doing") or "")))

            with_ids = [str(x) for x in (raw.get("with") or ())]
            if with_ids:
                bot_has_partner = True
            if master_sleeping_now:
                if not sleep and "master" in with_ids:
                    errors.append(f"{tag}：主人此刻仍在睡觉（起床只能由主人本人触发），非睡觉段严禁把 \"master\" 写进 with")
                seg_blob = " ".join(
                    [str(raw.get(k) or "") for k in ("doing", "result", "mood")]
                    + [str(t) for t in _texts]
                )
                if (m_wake := _MASTER_WAKE_RE.search(seg_blob)) is not None:
                    errors.append(f"{tag}：主人此刻仍在睡觉，严禁把主人写成醒来/起床或清醒互动（命中「{m_wake.group(0)}」；起床只能由主人本人触发）")
            prior_out = any(pr.get("at_home") is False and "master" in [str(x) for x in (pr.get("with") or ())] for _, (ok, _, _) in kept_by_bot.items() for _, pr, ps, _, _ in ok if ps < seg_start)
            if raw.get("at_home") is True and "master" in with_ids and master_outside_now and not master_replied and not prior_out and not ALLOW_STEP_MASTER_ACTING:
                errors.append(f"{tag}：主人已外出，在家段严禁把 \"master\" 写进 with")
            if raw.get("at_home") is False and "master" in with_ids and not master_replied and not master_outside_now and not (ALLOW_STEP_MASTER_ACTING and not master_sleeping_now):
                seg_min = seg_start.hour * 60 + seg_start.minute
                near_t = any(abs(seg_min - tm) <= 20 for tm in timed_mins) or any(-600 <= (seg_start - ndt).total_seconds() <= 3600 for ndt in now_dts)
                if not (str(raw.get("intent") or "").strip() in timed_ids or near_t or prior_out):
                    errors.append(f"{tag}：主人在家且未到约好钟点，严禁擅自把主人带出门")
            if raw.get("at_home") is False:
                if "master" in with_ids:
                    bot_master_out = bot_route_had_master = True
                elif bot_master_out:
                    bot_route_had_master = False
            elif bot_master_out and raw.get("at_home") is True:
                if not bot_route_had_master:
                    errors.append(f"{tag}：带主人出门但回程路途段未把 \"master\" 写进 with，主人被丢在外面了")
                bot_master_out = bot_route_had_master = False

            if seaside and raw.get("lamp") is True:
                if sleep:
                    errors.append(f"{tag}：睡觉段 lamp 必须为 false")
                elif not (inv_state.get("lamp_ok") or (raw.get("kerosene") is True and raw.get("at_home") is True) or (first_at["kerosene"] and first_at["kerosene"] <= seg_start)):
                    errors.append(f"{tag}：家里煤油已点完且未补领，lamp 不能填 true")

            if raw.get("send_msg") is True:
                m_at = str(raw.get("msg_at") or "").strip()
                if m_at not in ("start", "end"):
                    errors.append(f"{tag}：send_msg=true 时 msg_at 必须填 start/end")
                if not str(raw.get("msg_purpose") or "").strip():
                    errors.append(f"{tag}：send_msg=true 时 msg_purpose 不能为空")
                if sleep and m_at == "end":
                    errors.append(f"{tag}：睡觉段道晚安 msg_at 必须填 start")
            elif raw.get("send_msg") is False and (str(raw.get("msg_at") or "").strip() or str(raw.get("msg_purpose") or "").strip()):
                errors.append(f"{tag}：send_msg=false 时 msg_at 与 msg_purpose 必须填 \"\"")

            # 同段自产自用检查
            self_got_charcoal = self_got_wood = self_got_oil = False
            if st_code in ("do", "idle") and raw.get("at_home") is True:
                for e in raw.get("things") or ():
                    if isinstance(e, dict) and e.get("new") and str(e.get("kind") or "") == "干货调料粮食" and store is not None and store._is_edible_oil({"cat": CAT_FOOD, "name": e.get("name"), "kind": "干货调料粮食"}):
                        self_got_oil = True
                for e in raw.get("items") or ():
                    if not isinstance(e, dict):
                        continue
                    if e.get("new"):
                        kd = clean_text(e.get("kind"), 10)
                        if is_charcoal({"cat": CAT_ITEM, "name": e.get("name"), "kind": kd}):
                            self_got_charcoal = True
                        if (kd in weathering.STOVE_WOOD_KINDS or str(e.get("purpose") or "").strip() == "fuel") and _wood_ready_weather(e, True):
                            self_got_wood = True
                    else:
                        tid = str(e.get("id") or "").strip()
                        hit = shelf.find(tid) if (shelf is not None and tid) else None
                        if (tid in batch["fuel_keys"] or (hit is not None and weathering.fuel_item(hit) and not is_charcoal(hit))) and _wood_ready_weather(e, False, hit):
                            self_got_wood = True
            ctx["self_got_oil"] = self_got_oil

            stove_val = raw.get("stove")
            if not isinstance(stove_val, str) or stove_val not in ("", "charcoal", "wood"):
                errors.append(f"{tag}：stove 必须填 \"\"/\"charcoal\"/\"wood\"")
            else:
                if not seaside and stove_val != "":
                    errors.append(f"{tag}：非海边住处 stove 必须填 \"\"")
                elif stove_val and raw.get("at_home") is False:
                    errors.append(f"{tag}：外出段 stove 必须填 \"\"")
                elif stove_val == "charcoal" and ((inv_state["charcoal_g"] <= 0 and not (first_at["charcoal"] and first_at["charcoal"] <= seg_start)) or (bot, idx) in batch["charcoal_exhausted"]) and not self_got_charcoal:
                    errors.append(f"{tag}：家里闷炭已耗尽，stove 严禁填 \"charcoal\"")
                elif stove_val == "wood" and inv_state["wood_kg"] <= 0 and not self_got_wood and not (first_at["wood"] and first_at["wood"] <= seg_start):
                    errors.append(f"{tag}：家里干柴为 0 公斤，stove 严禁填 \"wood\"")
                if stove_val == "wood":
                    bot_has_wood_stove = True

            raw_intent, raw_tr = str(raw.get("intent") or "").strip(), str(raw.get("training") or "").strip()
            intent_id = "" if idle else step.intent_id(raw_intent, bot, with_ids)
            training_id = step.training_id(raw_tr, bot)
            if raw_intent and idle:
                errors.append(f"{tag}：闲着段不能填 intent={raw_intent!r}")
            elif raw_intent and not intent_id:
                errors.append(f"{tag}：intent={raw_intent!r} 无效")
            if raw_tr and not training_id:
                errors.append(f"{tag}：training={raw_tr!r} 无效")

            raw_from = str(raw.get("from") or "").strip()
            orig = origin_of(raw_from, bot, seed, intent=intent_id, training=training_id, frames=frames_data, cand_map=cand_map)
            cand_key = raw_from.strip("[]【】()（）").upper()
            cand_entry = cand_map.get(cand_key) if isinstance(cand_map, dict) else None
            if orig["kind"] in ("", "unmatched"):
                errors.append(f"{tag}：from={raw_from!r} 无效")
            elif cand_entry is not None and cand_entry.get("bot") not in ("", bot) and cand_entry.get("bot") not in with_ids:
                errors.append(f"{tag}：候选编号 {raw_from!r} 属于他人候选，未同行不能冒用")
            elif orig["kind"] == "intent" and not intent_id:
                errors.append(f"{tag}：from=intent 时 intent 必填有效编号")
            elif orig["kind"] == "training" and not training_id:
                errors.append(f"{tag}：from=training 时 training 必填有效编号")
            else:
                if cand_entry is not None:
                    bot_used_cands.add(cand_key)
                bot_origins.append(orig)
                dur_min = max(0.0, (seg_end - seg_start).total_seconds() / 60.0)
                p_info = item_by_id.get(str(orig.get("item") or "")) if orig.get("item") else None
                if st_code == "do" and orig["kind"] in V2_ACTION_ORIGIN_KINDS and isinstance(p_info, dict):
                    sm = round(dur_min)
                    if p_info.get("short") and sm > 15:
                        soft_warnings.append(f"{tag}：短事「{orig['text'][:18]}…」写了 {sm} 分钟过长，请压缩到 ≤15 分钟")
                    elif p_info.get("big") and until is None and sm < 45:
                        soft_warnings.append(f"{tag}：大活「{orig['text'][:18]}…」只写了 {sm} 分钟过短，请展开 ≥45 分钟")
                    elif not p_info.get("short") and not p_info.get("big") and until is None and sm < 15:
                        soft_warnings.append(f"{tag}：候选「{orig['text'][:18]}…」只写了 {sm} 分钟过短，请写足 ≥15 分钟")
                if orig["kind"] in DRAWN_ORIGIN_KINDS and isinstance(p_info, dict):
                    wx_err = check_item_wx_at(p_info, start=seg_start, end=seg_end, home=step.home, weather_of=step._weather_text_of())
                    if wx_err:
                        wx_h = str((cand_entry or {}).get("wx_hint") or format_wx_window_hint(p_info, getattr(step, "_last_live_ctx", None)) or "").strip()
                        errors.append(f"{tag}：候选「{orig['text'][:18]}…」{wx_err}" + (f"（{wx_h}）" if wx_h else ""))
                elif orig["kind"] == "accident":
                    acc_err = check_accident_wx_at(orig["text"], start=seg_start, end=seg_end, home=step.home, weather_of=step._weather_text_of())
                    if acc_err:
                        errors.append(f"{tag}：意外「{orig['text'][:18]}…」{acc_err}")
                if (st_code == "do" and orig["kind"] in ("self", "routine") and raw.get("meal") is not True
                        and not raw.get("stove") and raw.get("water") is not True and raw.get("kerosene") is not True
                        and not (raw.get("things") or ()) and not (raw.get("money") or ())
                        and not any(isinstance(e, dict) and (e.get("new") or norm_step(e.get("what"), CAT_ITEM) in ITEM_END_STEPS) for e in (raw.get("items") or ()))):
                    if not active_situation_now and not (raw.get("items") or ()) and not with_ids and raw.get("send_msg") is not True and round(dur_min) > 30:
                        soft_warnings.append(f"{tag}「{clean_text(raw.get('doing'), 24)}」({round(dur_min)}分钟)无状态变化且超过30分钟，请改写闲着或缩到≤30分钟")

            if st_code == "sleep" or (idle and not (raw.get("things") or raw.get("items"))):
                continue
            if not isinstance(raw.get("things"), list):
                errors.append(f"{tag}：things 必须填数组")
            if not isinstance(raw.get("items"), list):
                errors.append(f"{tag}：items 必须填数组")
            _check_food_effects(tag, raw, seg_start, seg_end, bot, ctx, batch, shelf, store, errors)
            _check_item_effects(tag, raw, seg_end, st_code, intent_id, ctx, batch, shelf, store, errors)

        # 连续同地短闲着软提示
        for bi in range(len(bot_kept) - 1):
            ia, ra, sa, _ea, sta = bot_kept[bi]
            ib, rb, _sb, eb, stb = bot_kept[bi + 1]
            if sta == "idle" and stb == "idle" and (eb - sa).total_seconds() / 60.0 <= MAX_IDLE_MINUTES and ra.get("send_msg") is not True and rb.get("send_msg") is not True and str(ra.get("place") or "").strip() == str(rb.get("place") or "").strip() and [str(x) for x in (ra.get("with") or ())] == [str(x) for x in (rb.get("with") or ())]:
                soft_warnings.append(f"{who_lbl}第{ia}~{ib}段：连续两段同地闲着合计≤{MAX_IDLE_MINUTES}分钟，请合并")

        # 框架 link 核对（已放开贴地气 from="self" 自由发挥，不再强制打回逼选候选池）
        for orig in bot_origins:
            if orig["kind"] in V2_ACTION_ORIGIN_KINDS:
                p_row = item_by_id.get(str(orig.get("item") or "")) or {}
                if p_row.get("link") == "wood_stove" and seaside and not (bot_has_wood_stove or ((orig["kind"] == "together" or bot_has_partner) and batch["any"]["wood_stove"])):
                    errors.append(f"{who_lbl}采用了烧柴炉活动「{orig['text']}」，对应段必须填 \"stove\": \"wood\"")

    errors.extend(step._validate_with_symmetry(kept_by_bot))
    _check_containers(step, kept_by_bot, shelf, store, errors)
    _check_lamp_uniqueness(step, kept_by_bot, tasks, flat, errors)

    money_book = getattr(step, "money", None)
    if money_book is not None:
        norm_segs = {
            mb: [dict(r, start=fmt_time(ss), intent=step.intent_id(r.get("intent"), mb, [str(x) for x in (r.get("with") or ())])) for _, r, ss, _, _ in bk]
            for mb, (bk, _, _) in kept_by_bot.items()
        }
        all_iids = {str(x.get("id")) for x in (step.world.intentions() or ()) if x.get("id")}
        errors.extend(validate_step_segments_money(money_book, step._things_moment(tasks, flat), step.world, norm_segs, seaside=seaside, label_fn=step.label, valid_intents=all_iids, master_replied=master_replied))

    # 主人清醒轨（segments.master）结构化硬校验
    raw_master_segs = segments.get("master")
    if isinstance(raw_master_segs, list) and raw_master_segs:
        if not ALLOW_STEP_MASTER_ACTING:
            errors.append("segments.master：当前未放开编排主人，严禁输出 segments.master")
        elif master_sleeping_now:
            errors.append("segments.master：主人此刻正在快捷指令睡觉，严禁输出 segments.master")
        else:
            prev_m_end = None
            for mi, mraw in enumerate(raw_master_segs, 1):
                mtag = f"主人第{mi}段"
                if not isinstance(mraw, dict):
                    errors.append(f"{mtag}：必须是 JSON 对象")
                    continue
                m_st = STATE_WORDS.get(str(mraw.get("state") or "").strip().lower(), "")
                if m_st == "sleep" or mraw.get("sleep") is True:
                    errors.append(f"{mtag}：主人睡眠只能由快捷指令或对话触发，严禁补写替主人排睡觉")
                ms = parse_time(norm_time(mraw.get("start"), date_text)) if mraw.get("start") else None
                me = parse_time(norm_time(mraw.get("end"), date_text)) if mraw.get("end") else None
                if ms is None or me is None:
                    errors.append(f"{mtag}：start/end 必须为合法时间")
                else:
                    if me <= ms:
                        later = me + datetime.timedelta(days=1)
                        if later <= ms:
                            errors.append(f"{mtag}：end 必须晚于 start")
                    if prev_m_end is not None and ms < prev_m_end:
                        errors.append(f"{mtag}：开始时间早于上一段结束时间，存在重叠")
                    prev_m_end = me
                if not str(mraw.get("place") or "").strip():
                    errors.append(f"{mtag}：place 不能为空")
                if not str(mraw.get("doing") or "").strip():
                    errors.append(f"{mtag}：doing 不能为空")

    return errors, soft_warnings
