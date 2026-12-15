"""船屋与海边小镇的结构化金钱账本（V3）：分账户保管、物理携款、赊账/待收与物价边界。"""

from __future__ import annotations

import copy
import datetime
import math
import threading
from pathlib import Path

from astrbot.api import logger

from ...common import timeutil
from .ledger import _JsonBook
from .things import CAT_FOOD, CAT_ITEM, norm_step
from .world import clean_steps, clean_text, fmt_time, is_event, parse_time, step_finished_at

MONEY_FILE_NAME = "money.json"
MAX_RECORDS, SETTLE_DELAY_MINUTES, VOID_KEEP_DAYS = 400, 90, 14
ACCOUNT_ORDER = ("master", "tin_box", "napcat2", "napcat")
MONEY_KINDS = ("earn", "spend", "transfer", "debt_add", "debt_settle", "adjust")
_STEP_KINDS = ("earn", "spend", "transfer", "debt_add", "debt_settle")
DEBT_DIRECTIONS = ("payable", "receivable")
EARN_REASONS = ("work", "salvage", "sell", "consign_payout")
MAX_ROUTINE_EARN, MAX_WORK_EARN, MAX_SALVAGE_EARN, AUTONOMOUS_SELL_LIMIT, HANDOVER_HINT_YUAN = 300.0, 50.0, 250.0, 120.0, 50.0

DEFAULT_ACCOUNTS = {
    "master": {"label": "主人钱包", "balance": 3200.0, "place": "主人身上 / 书桌暗格",
               "note": "当家人与船长管着的大头家底，未经主人明确发话或同行出钱，其他人不能擅自动用"},
    "tin_box": {"label": "船屋公用铁盒", "balance": 100.0, "place": "船舱·矮桌抽屉里（p157 旧饼干铁盒）",
                "note": "日常买菜、买炭柴、买煤油与零碎家用；出门采买前要从盒里拿现钱揣身上，回来把零钱放回盒里"},
    "napcat2": {"label": "亚托莉口袋", "balance": 10.0, "place": "亚托莉·身上袖袋",
                "note": "日常跑腿找零、攒下的小零花；去集市买东西或替人跑腿付现只动用她兜里带着的钱"},
    "napcat": {"label": "丛雨零花", "balance": 0.0, "place": "丛雨·袖子里",
               "note": "丛雨的个人零钱；外人看不见她，没法独自去摊上交易，需要花钱得托主人或亚托莉代办"},
}
ACCOUNT_ALIASES = {a: k for k, xs in {
    "master": ("master", "主人", "主人钱包", "船长"),
    "tin_box": ("tin_box", "tinbox", "铁盒", "公用铁盒", "船屋铁盒", "船屋公用铁盒", "p157"),
    "napcat2": ("napcat2", "亚托莉", "亚托莉口袋"),
    "napcat": ("napcat", "丛雨", "丛雨零花"),
}.items() for a in xs}
KIND_ALIASES = {a: k for k, xs in {
    "earn": ("earn", "收入", "赚钱", "收款", "收钱", "卖"),
    "spend": ("spend", "支出", "花钱", "买", "付款"),
    "transfer": ("transfer", "转入", "拿钱", "放回", "上交", "给钱", "拨款", "交公"),
    "debt_add": ("debt_add", "赊账", "欠账", "挂账", "待收"),
    "debt_settle": ("debt_settle", "还账", "还款", "结账", "收尾款"),
    "adjust": ("adjust", "调账"),
}.items() for a in xs}
KIND_LABELS = {"earn": "进账", "spend": "花销", "transfer": "存取交接", "debt_add": "记欠/挂账", "debt_settle": "还账/结款", "adjust": "校准调账"}

SEASIDE_PRICE_GUIDE = (
    "海边小镇人民币物价与赚钱门路（写花销/挣钱严格照这个尺度，别乱喊天价）：\n"
    "- 吃食日常：两条鲜海鱼/小螺虾 6~15 元，一把青菜/萝卜/豆腐 3~8 元，五斤米面/豆子 15~25 元，"
    "盐糖醋酱一瓶袋 5~12 元，食用油一瓶 20~35 元，摊头小吃/热汤包 5~15 元。\n"
    "- 柴炭煤油与日用：干硬木柴约 1~1.5 元/公斤（买 20 公斤约 20~30 元，半湿原木 100 公斤约 60~90 元），紧俏闷炭一小罐 15~30 元，点灯煤油一壶 18~30 元，"
    "绳钉灯芯肥皂火柴 3~12 元，公共澡堂泡一回 6~10 元/人。\n"
    "- 冬衣大件（必须主人拍板）：旧衣铺厚棉衣 35~60 元，旧棉被 20~40 元，修船大件木料五金 60~250 元。\n"
    "- 赚钱门路（全须真干活或真交出库存实物，不准凭空变钱）：\n"
    "  1. 打零工/手艺零活：帮码头渔民清网卸货、帮诊所学校或镇民修旧收音机/灯具/小水泵，挣 10~35 元；\n"
    "  2. 废金属过秤卖收购站：必须先把真在库存里的废铜旧铁旧零件扛去（items 记消耗/送人），"
    f"按斤过秤换 15~{int(AUTONOMOUS_SELL_LIMIT)} 元（单笔 ≤ {int(AUTONOMOUS_SELL_LIMIT)} 元可自主结现；超过须先问主人）；\n"
    "  3. 打捞所接委托单：外人下单捞沉船/公寓物件，须主人同意后再接，交货后收 30~150 元工钱；\n"
    "  4. 完好旧时代遗物寄卖：沉街摸到的完好相机/唱片/老怀表随补给船寄去东港福记旧物行，等下趟船结算 200~800 元；\n"
    "  5. 多余渔获/鱼干/好浮木在集市或船坞卖出，换 8~40 元，或直接以物易物少掏现金。"
)
_SERVICE_SPEND_HINTS = (
    "泡澡", "澡堂", "洗澡", "修理费", "修船费", "修补费", "维修费", "代修", "请人修", "缝补费", "裁缝费",
    "运费", "船费", "渡费", "工钱", "工费", "邮费", "寄信", "寄包裹", "寄件", "快递", "门票", "理发",
    "诊费", "看病", "茶水费", "茶位", "租金", "租借费", "租船费", "房租", "押金",
    "打煤油", "灌煤油", "散装煤油", "一壶煤油", "小壶煤油", "打水", "淡水", "小费", "打赏", "捐款", "捐钱",
)
_GOODS_SPEND_HINTS = ("买", "购", "称", "置办", "添置", "挑了", "带回", "打回", "赊账买", "赊购")


def _parse_yuan(value, *, allow_none: bool = False) -> float | None:
    if value is None:
        return 0.0 if allow_none else None
    if isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return round(num, 2) if math.isfinite(num) else None

def round_yuan(value) -> float:
    return v if (v := _parse_yuan(value)) is not None else 0.0

def fmt_yuan(value) -> str:
    n = round_yuan(value)
    return str(int(round(n))) if abs(n - round(n)) < 1e-6 else (("%.1f" % n) if abs(n * 10 - round(n * 10)) < 1e-6 else ("%.2f" % n))

def _strict_yuan(value, field: str = "金额") -> float:
    if (v := _parse_yuan(value)) is None:
        raise ValueError(f"{field}必须是有效有限数字")
    return v

def normalize_account(raw) -> str:
    t = str(raw or "").strip()
    return (ACCOUNT_ALIASES.get(t) or ACCOUNT_ALIASES.get(t.lower()) or next((v for k, v in ACCOUNT_ALIASES.items() if k and k in t), "")) if t else ""

def normalize_kind(raw) -> str:
    t = str(raw or "").strip()
    return (KIND_ALIASES.get(t) or KIND_ALIASES.get(t.lower(), "")) if t else ""

def normalize_direction(raw) -> str:
    t = str(raw or "").strip().lower()
    return "payable" if t in ("payable", "owe", "欠", "欠人", "赊账") else ("receivable" if t in ("receivable", "owed", "待收", "别人欠", "应收") else "")

def _blank_book() -> dict:
    return {"version": 1, "next_id": 1, "next_debt_id": 1, "accounts": copy.deepcopy(DEFAULT_ACCOUNTS),
            "debts": [], "records": [], "settled_wl": {}, "void_wl": {}}

def _debts_index(debts: list) -> dict[str, dict]:
    return {str(d["id"]): d for d in (debts or ()) if isinstance(d, dict) and d.get("id")}

def _op_at(entry: dict, raw_op: dict) -> datetime.datetime | None:
    if (at_s := str(raw_op.get("at") or "").strip()) and (dt := parse_time(at_s)) is not None:
        return dt
    total, stopped = len(clean_steps(entry.get("steps"))), bool(entry.get("stopped"))
    try:
        no = int(raw_op.get("step")) if raw_op.get("step") not in (None, "") else 0
    except Exception:
        no = 0
    no = (total if (not stopped and total > 0) else 0) if no < 1 else (min(no, total) if (not stopped and total > 0) else (0 if not stopped else no))
    return step_finished_at(entry, no)

def _entry_wl_ops(entry: dict, date_text: str) -> list[tuple[str, datetime.datetime, dict]]:
    if not isinstance(entry, dict) or is_event(entry) or not isinstance(entry.get("money"), list):
        return []
    eid = str(entry.get("id") or "").strip()
    return [(f"{date_text}/{eid}/{i}", dt, op) for i, op in enumerate(entry["money"]) if isinstance(op, dict) and (dt := _op_at(entry, op)) is not None]

def _rec_balance_deltas(rec: dict, debts_map: dict[str, dict]) -> list[tuple[str, float]]:
    kind, amt = rec.get("kind"), round_yuan(rec.get("amount") or 0.0)
    if kind == "transfer":
        return [(a, d) for a, d in ((rec.get("from_account") or "", -amt), (rec.get("to_account") or "", amt)) if a]
    if not (acc := rec.get("account") or ""):
        return []
    if kind in ("earn", "adjust"):
        return [(acc, amt)]
    if kind == "spend":
        return [(acc, -amt)]
    if kind == "debt_settle" and amt > 0:
        direction = normalize_direction(rec.get("direction")) or (debts_map.get(str(rec.get("debt_id") or "")) or {}).get("direction") or "payable"
        return [(acc, -amt if direction == "payable" else amt)]
    return []

def _fmt_record_line(rec: dict, accs: dict, *, short_at: bool = False) -> str:
    note, amt_s = rec.get("what") or rec.get("counterparty") or "", fmt_yuan(abs(float(rec.get("amount") or 0)))
    at_s = str(rec.get("at") or "")[5:16] if short_at else str(rec.get("at") or "")
    if rec.get("kind") == "transfer":
        fa = (accs.get(rec.get("from_account")) or {}).get("label") or rec.get("from_account") or ""
        ta = (accs.get(rec.get("to_account")) or {}).get("label") or rec.get("to_account") or ""
        d = f"{fa}→{ta}" if (fa and ta) else KIND_LABELS["transfer"]
        return (f"{at_s} {d} {amt_s}元" + (f"（{note}）" if note else "")) if short_at else (f"  - {at_s} [{d}] {amt_s}元" + (f"｜{note}" if note else ""))
    lbl = KIND_LABELS.get(rec.get("kind"), "")
    return f"{at_s} {lbl} {amt_s}元（{note}）" if short_at else f"  - {at_s} [{lbl}] {amt_s}元｜{note}"

def _apply_bal(accs: dict, acc: str, delta: float, allow_neg: bool) -> bool:
    if acc not in accs or (delta < 0 and not allow_neg and accs[acc]["balance"] + 1e-6 < -delta):
        return False
    accs[acc]["balance"] = round_yuan(accs[acc]["balance"] + delta)
    return True


class MoneyBook(_JsonBook):
    """分账户金钱账本 + 挂账/待收 + 结构化收支流水。"""
    def __init__(self, path: Path) -> None:
        super().__init__(path, _blank_book())
        self._lock = threading.RLock()
        self._world, self._rev, self._archive_noop_cache, self._chat_text_cache = None, 1, None, {}

    def _save(self) -> None:
        super()._save()
        self._rev, self._archive_noop_cache = int(getattr(self, "_rev", 1)) + 1, None
        self._chat_text_cache.clear()

    def _resolve_world(self, world=None):
        if world is not None:
            self._world = world
        return self._world

    @staticmethod
    def _append_record(data: dict, rec: dict) -> None:
        data["records"].append(rec)
        if len(data["records"]) > MAX_RECORDS:
            data["records"] = data["records"][-MAX_RECORDS:]

    def _ensure_shape(self) -> dict:
        with self._lock:
            data = self._load()
            accs = data.setdefault("accounts", {})
            for k, meta in DEFAULT_ACCOUNTS.items():
                if not isinstance(accs.get(k), dict):
                    accs[k] = copy.deepcopy(meta)
                else:
                    for mk, mv in meta.items():
                        accs[k].setdefault(mk, mv)
                    accs[k]["balance"] = round_yuan(accs[k].get("balance", 0.0))
            for k, typ in (("debts", list), ("records", list), ("settled_wl", dict), ("void_wl", dict)):
                if not isinstance(data.get(k), typ):
                    data[k] = typ()
            return data

    def _next_debt_id(self) -> str:
        with self._lock:
            data = self._ensure_shape()
            val = int(data.get("next_debt_id") or 1) if str(data.get("next_debt_id") or "").isdigit() else 1
            data["next_debt_id"] = val + 1
            return f"d{val}"

    def _next_rec_id(self) -> str:
        with self._lock:
            return f"m{self._next_id()}"

    def _find_wl_op(self, wl_key: str, world=None, *, now: datetime.datetime | None = None):
        w, parts = self._resolve_world(world), str(wl_key or "").strip().split("/")
        if w is None or len(parts) != 3 or not parts[0] or not parts[1] or not parts[2].isdigit():
            return None
        date_str, eid, flat = parts[0], parts[1], (now.replace(tzinfo=None) if now is not None else None)
        try:
            read_entries = w.entries_ro if hasattr(w, "entries_ro") else w.entries
            entries = read_entries(date_str)
        except Exception:
            return None
        for entry in entries:
            if str(entry.get("id") or "").strip() == eid:
                for key, op_dt, op in _entry_wl_ops(entry, date_str):
                    if key == wl_key:
                        return None if (flat is not None and op_dt > flat) else (entry, op_dt, op, f"{date_str}/{eid}")
        return None

    def _materialize_wl_debt(self, data: dict, debt_id: str, *, now: datetime.datetime | None = None, world=None) -> dict | None:
        did = str(debt_id or "").strip()
        if not did.startswith("wl_"):
            return None
        if (existing := _debts_index(data["debts"]).get(did)) is not None:
            return existing
        wl_key = did[3:]
        if not wl_key or wl_key in (data.get("void_wl") or {}):
            return None
        hit = self._find_wl_op(wl_key, world=world, now=now)
        if hit is None or normalize_kind(hit[2].get("kind")) != "debt_add":
            return None
        entry, op_dt, op, wl_ref = hit
        debts_map = _debts_index(data["debts"])
        rec = self._apply_op_on_state(data["accounts"], debts_map, op, at_str=fmt_time(op_dt), source="step", wl_key=wl_key, wl_ref=wl_ref, who=str(entry.get("who") or "").strip(), allow_negative=True)
        if (debt := debts_map.get(did)) is None:
            return None
        data["debts"] = list(debts_map.values())
        if rec is not None and not any(str(r.get("wl_key") or "") == wl_key for r in data["records"] if isinstance(r, dict)):
            self._append_record(data, rec)
        data.setdefault("settled_wl", {})[wl_key] = fmt_time(now or timeutil.now())
        return debt

    def _find_or_materialize_debt(self, data: dict, debt_id: str, *, now: datetime.datetime, world=None) -> dict:
        did = str(debt_id or "").strip()
        target = _debts_index(data["debts"]).get(did) or (self._materialize_wl_debt(data, did, now=now, world=world) if did.startswith("wl_") else None)
        if target is None:
            raise ValueError(f"找不到账目 #{did}")
        return target

    def _void_wl_key(self, data: dict, wl_key: str, *, now: datetime.datetime | None, world) -> bool:
        if not wl_key or wl_key in data["void_wl"] or self._find_wl_op(wl_key, world=world, now=None) is None:
            return False
        data["void_wl"][wl_key] = fmt_time(now or timeutil.now())
        self._save()
        return True

    def _apply_op_on_state(
        self, accs: dict, debts: dict[str, dict], op: dict, *,
        at_str: str, source: str, wl_key: str = "", wl_ref: str = "", who: str = "",
        allow_negative: bool = True, alloc_id: bool = True,
    ) -> dict | None:
        kind, amount = normalize_kind(op.get("kind")), _parse_yuan(op.get("amount"), allow_none=True)
        if kind not in MONEY_KINDS or amount is None:
            return None
        what, cp = clean_text(op.get("what"), 120), clean_text(op.get("counterparty"), 40)
        acc, fa, ta = normalize_account(op.get("account")), normalize_account(op.get("from_account")), normalize_account(op.get("to_account"))
        debt_id = str(op.get("debt_id") or "").strip()
        rec = {
            "id": str(op.get("id") or "") or (wl_key or (self._next_rec_id() if alloc_id else "sim")),
            "at": at_str, "kind": kind, "reason": str(op.get("reason") or "").strip().lower(),
            "account": acc, "from_account": fa, "to_account": ta, "amount": amount,
            "who": str(who or op.get("who") or "").strip(), "counterparty": cp, "what": what,
            "items": [str(x).strip() for x in (op.get("items") or ()) if str(x).strip()],
            "debt_id": debt_id, "source": source, "wl": wl_ref, "wl_key": wl_key,
        }
        if kind in ("earn", "spend", "adjust"):
            delta = amount if kind in ("earn", "adjust") else -amount
            if (kind != "adjust" and amount <= 0) or not _apply_bal(accs, acc, delta, allow_negative if kind == "spend" else True):
                return None
        elif kind == "transfer":
            if amount <= 0 or fa == ta or ta not in accs or not _apply_bal(accs, fa, -amount, allow_negative):
                return None
            _apply_bal(accs, ta, amount, True)
        elif kind == "debt_add":
            direction = normalize_direction(op.get("direction")) or "payable"
            if not cp or amount < 0:
                return None
            debt_id = debt_id or (f"wl_{wl_key}" if wl_key else (self._next_debt_id() if alloc_id else "sim_d"))
            rec["debt_id"], rec["direction"] = debt_id, direction
            debts[debt_id] = {
                "id": debt_id, "direction": direction, "counterparty": cp, "amount": amount, "remaining": amount,
                "about": what or clean_text(op.get("about"), 100), "status": "open", "created": at_str, "updated": at_str,
                "source": source, "wl": wl_ref, "wl_key": wl_key,
            }
        elif kind == "debt_settle":
            if amount < 0:
                return None
            target = debts.get(debt_id) or next((c for c in debts.values() if c.get("status") == "open" and cp and cp in str(c.get("counterparty") or "")), None)
            if target is not None:
                debt_id = rec["debt_id"] = target["id"]
            direction = (target or {}).get("direction") or normalize_direction(op.get("direction")) or "payable"
            rec["direction"] = direction
            rem = round_yuan(target.get("remaining", target.get("amount", 0.0))) if target is not None else 0.0
            if (target is not None and rem > 0 and amount <= 0) or (acc in accs and amount > 0 and not _apply_bal(accs, acc, -amount if direction == "payable" else amount, allow_negative)):
                return None
            if target is not None:
                left = 0.0 if rem <= 0 else max(0.0, round_yuan(rem - amount))
                target["remaining"], target["status"], target["updated"] = left, ("settled" if left <= 0.01 else "open"), at_str
        return rec

    def _collect_pending_wl(self, moment: datetime.datetime, world, settled: dict, void_wl: dict):
        if world is None:
            return []
        flat, out = moment.replace(tzinfo=None), []
        read_entries = world.entries_ro if hasattr(world, "entries_ro") else world.entries
        for back in range(6, -1, -1):
            d_str = (flat.date() - datetime.timedelta(days=back)).isoformat()
            for entry in read_entries(d_str):
                eid = str(entry.get("id") or "").strip()
                meta = {"who": str(entry.get("who") or "").strip(), "wl": f"{d_str}/{eid}" if eid else "", "entry": entry}
                out.extend((k, dt, op, meta) for k, dt, op in _entry_wl_ops(entry, d_str) if k not in settled and k not in void_wl and dt <= flat)
        out.sort(key=lambda x: (x[1], x[0]))
        return out

    def snapshot(self, now: datetime.datetime, world=None) -> dict:
        with self._lock:
            eff_world, data = self._resolve_world(world), self._ensure_shape()
            accs, debts_map = copy.deepcopy(data["accounts"]), _debts_index(copy.deepcopy(data["debts"]))
            recs = [copy.deepcopy(r) for r in data["records"] if isinstance(r, dict)]
            for wl_key, op_dt, op, meta in self._collect_pending_wl(now, eff_world, data["settled_wl"], data["void_wl"]):
                if (rec := self._apply_op_on_state(accs, debts_map, op, at_str=fmt_time(op_dt), source="world", wl_key=wl_key, wl_ref=meta["wl"], who=meta["who"], allow_negative=True)) is not None:
                    recs.append(rec)
            recs.sort(key=lambda r: (str(r.get("at") or ""), str(r.get("id") or "")))
            cur_bal = {k: float(v.get("balance") or 0.0) for k, v in accs.items()}
            for rec in reversed(recs):
                deltas = _rec_balance_deltas(rec, debts_map)
                if rec.get("kind") == "transfer":
                    for acc_k, dlt in deltas:
                        if acc_k in cur_bal:
                            rec["from_after" if dlt < 0 else "to_after"] = round_yuan(cur_bal[acc_k])
                            cur_bal[acc_k] = round_yuan(cur_bal[acc_k] - dlt)
                elif deltas and deltas[0][0] in cur_bal:
                    acc_k, dlt = deltas[0]
                    rec["after_balance"] = round_yuan(cur_bal[acc_k])
                    cur_bal[acc_k] = round_yuan(cur_bal[acc_k] - dlt)
            return {
                "accounts": accs,
                "debts": sorted(debts_map.values(), key=lambda d: (d.get("status") != "open", str(d.get("created") or ""), str(d.get("id") or ""))),
                "records": recs,
                "total_cash": round_yuan(sum(accs[k]["balance"] for k in ACCOUNT_ORDER if k in accs)),
                "home_and_girls_cash": round_yuan(sum(accs[k]["balance"] for k in ("tin_box", "napcat2", "napcat") if k in accs)),
            }

    def archive_settled(self, now: datetime.datetime, world) -> int:
        with self._lock:
            if world is None:
                return 0
            self._resolve_world(world)
            flat, w_rev = now.replace(tzinfo=None), (world.revision() if hasattr(world, "revision") else None)
            ckey = (id(world), w_rev, int(self._rev), flat.date().isoformat())
            if w_rev is not None and self._archive_noop_cache and self._archive_noop_cache[0] == ckey and flat < self._archive_noop_cache[1]:
                return 0
            cutoff, data = flat - datetime.timedelta(minutes=SETTLE_DELAY_MINUTES), self._ensure_shape()
            settled, void_wl, to_archive, next_due = data["settled_wl"], data["void_wl"], [], None
            for wl_key, op_dt, op, meta in self._collect_pending_wl(flat, world, settled, void_wl):
                if (end_dt := parse_time(meta["entry"].get("end"))) is None:
                    continue
                if end_dt > cutoff:
                    due = end_dt + datetime.timedelta(minutes=SETTLE_DELAY_MINUTES)
                    next_due = due if (next_due is None or due < next_due) else next_due
                else:
                    to_archive.append((wl_key, op_dt, op, meta))
            if not to_archive:
                if w_rev is not None:
                    guard = flat + datetime.timedelta(minutes=5)
                    self._archive_noop_cache = (ckey, min(next_due, guard) if next_due else guard)
                return 0
            debts_map, count = _debts_index(data["debts"]), 0
            for wl_key, op_dt, op, meta in to_archive:
                rec = self._apply_op_on_state(data["accounts"], debts_map, op, at_str=fmt_time(op_dt), source="step", wl_key=wl_key, wl_ref=meta["wl"], who=meta["who"], allow_negative=True)
                settled[wl_key] = fmt_time(flat)
                if rec is not None:
                    self._append_record(data, rec)
                    count += 1
            keep_cut = (flat.date() - datetime.timedelta(days=VOID_KEEP_DAYS)).isoformat()
            data["debts"] = list(debts_map.values())
            data["settled_wl"] = {k: v for k, v in settled.items() if str(k)[:10] >= keep_cut}
            data["void_wl"] = {k: v for k, v in void_wl.items() if str(k)[:10] >= keep_cut}
            self._save()
            if count:
                logger.info("[super_enhance/money] 已固化归档 %d 笔世界线账目", count)
            return count

    def apply_record_ops(self, ops: list, *, now: datetime.datetime, default_at: str = "", source: str = "recorder", world=None, has_master: bool = True) -> list[dict]:
        if not isinstance(ops, list) or not ops:
            return []
        with self._lock:
            eff_world = self._resolve_world(world)
            self.archive_settled(now, eff_world)
            snap = self.snapshot(now, eff_world)
            sim_accs = {k: {"balance": round_yuan(v["balance"])} for k, v in snap["accounts"].items()}
            sim_debts, data, written = _debts_index(copy.deepcopy(snap["debts"])), self._ensure_shape(), []
            debts_map = _debts_index(data["debts"])
            for raw in ops:
                if not isinstance(raw, dict):
                    continue
                kind, amt = normalize_kind(raw.get("kind")), _parse_yuan(raw.get("amount"), allow_none=True)
                if kind not in _STEP_KINDS or amt is None:
                    continue
                at_s = clean_text(raw.get("at"), 16) or default_at or fmt_time(now)
                at_s = at_s if parse_time(at_s) is not None else (default_at or fmt_time(now))
                op = {**raw, "kind": kind, "amount": amt}
                acc, fa, ta = normalize_account(op.get("account")), normalize_account(op.get("from_account")), normalize_account(op.get("to_account"))
                if source == "recorder" and "master" not in (acc, fa, ta) and not (kind == "transfer" and has_master):
                    continue
                op_dt = parse_time(at_s) or now.replace(tzinfo=None)
                if any(r.get("kind") == kind and round_yuan(r.get("amount")) == amt and (r.get("account") or "") == acc and (r.get("from_account") or "") == fa and (r.get("to_account") or "") == ta and ((parse_time(r.get("at")) is not None and abs((op_dt - parse_time(r.get("at"))).total_seconds()) <= 7200) or str(r.get("at") or "")[:16] == at_s[:16]) for r in (snap["records"][-40:] + written)):
                    continue
                if kind == "debt_settle":
                    did = str(op.get("debt_id") or "").strip()
                    if amt <= 0 or did not in sim_debts:
                        continue
                    if did not in debts_map and did.startswith("wl_"):
                        if self._apply_op_on_state(copy.deepcopy(sim_accs), copy.deepcopy(sim_debts), op, at_str=at_s, source=source, allow_negative=False, alloc_id=False) is None:
                            continue
                        if (mat := self._materialize_wl_debt(data, did, now=now, world=eff_world)) is None:
                            continue
                        debts_map[did] = mat
                if self._apply_op_on_state(sim_accs, sim_debts, op, at_str=at_s, source=source, allow_negative=False, alloc_id=False) is None:
                    continue
                if (rec := self._apply_op_on_state(data["accounts"], debts_map, op, at_str=at_s, source=source, who=str(op.get("who") or ""), allow_negative=True)) is not None:
                    self._append_record(data, rec)
                    written.append(rec)
            if written:
                data["debts"] = list(debts_map.values())
                self._save()
            return written

    def set_balance_to(self, account: str, target_amount: float, *, now: datetime.datetime, note: str = "", world=None) -> dict:
        with self._lock:
            if not (acc := normalize_account(account)):
                raise ValueError(f"未知账户：{account}")
            if (target := _strict_yuan(target_amount, "目标余额")) < 0:
                raise ValueError("账户余额不能为负数")
            if world is not None:
                self.archive_settled(now, world)
            cur = round_yuan(self.snapshot(now, self._resolve_world(world))["accounts"][acc]["balance"])
            delta, data, rec = round_yuan(target - cur), self._ensure_shape(), None
            if abs(delta) >= 1e-6:
                op = {"kind": "adjust", "account": acc, "amount": delta, "who": "master",
                      "what": clean_text(note, 120) or f"网页把{data['accounts'][acc]['label']}调成 {fmt_yuan(target)} 元（原 {fmt_yuan(cur)} 元）"}
                rec = self._apply_op_on_state(data["accounts"], _debts_index(data["debts"]), op, at_str=fmt_time(now), source="web", allow_negative=True)
                self._append_record(data, rec)
                self._save()
            return {"account": acc, "balance": target, "delta": delta, "record": rec}

    def edit_account_meta(self, account: str, *, label: str | None = None, place: str | None = None, note: str | None = None) -> dict:
        with self._lock:
            acc, data = normalize_account(account), self._ensure_shape()
            if acc not in data["accounts"]:
                raise ValueError(f"找不到账户：{account}")
            meta = data["accounts"][acc]
            for k, val, lim, req in (("label", label, 20, True), ("place", place, 60, False), ("note", note, 160, False)):
                if val is not None and ((c := clean_text(val, lim)) or not req):
                    meta[k] = c
            self._save()
            return meta

    def add_web_record(self, payload: dict, *, now: datetime.datetime) -> dict:
        with self._lock:
            data, kind = self._ensure_shape(), normalize_kind(payload.get("kind"))
            if kind not in ("earn", "spend", "transfer", "adjust"):
                raise ValueError(f"不支持的流水类型：{payload.get('kind')}")
            if payload.get("amount") is None or str(payload.get("amount")).strip() == "":
                raise ValueError("金额不能为空")
            if (amt := _strict_yuan(payload["amount"], "金额")) <= 0 and kind != "adjust":
                raise ValueError("金额必须大于 0")
            if parse_time(at_s := clean_text(payload.get("at"), 16) or fmt_time(now)) is None:
                raise ValueError("时间格式要写成 YYYY-MM-DD HH:MM")
            op = {"kind": kind, "account": "" if kind == "transfer" else normalize_account(payload.get("account")),
                  "from_account": normalize_account(payload.get("from_account")), "to_account": normalize_account(payload.get("to_account")),
                  "amount": amt, "who": clean_text(payload.get("who"), 20) or "master",
                  "counterparty": clean_text(payload.get("counterparty"), 40), "what": clean_text(payload.get("what"), 120)}
            if (rec := self._apply_op_on_state(data["accounts"], _debts_index(data["debts"]), op, at_str=at_s, source="web", allow_negative=True)) is None:
                raise ValueError("账户或字段填得不对")
            self._append_record(data, rec)
            self._save()
            return rec

    def delete_record(self, rec_id: str, *, revert_balance: bool = True, now: datetime.datetime | None = None, world=None) -> bool:
        with self._lock:
            if not (rid := str(rec_id or "").strip()):
                return False
            eff_world, data = self._resolve_world(world), self._ensure_shape()
            for idx, rec in enumerate(data["records"]):
                if str(rec.get("id") or "") == rid:
                    if revert_balance:
                        self._revert_rec_balance(data["accounts"], rec, data["debts"])
                    data["records"].pop(idx)
                    self._save()
                    return True
            return self._void_wl_key(data, rid, now=now, world=eff_world) if "/" in rid else False

    @staticmethod
    def _revert_rec_balance(accs: dict, rec: dict, debts: list | None = None) -> None:
        debts_map = _debts_index(debts or [])
        for acc_k, dlt in _rec_balance_deltas(rec, debts_map):
            _apply_bal(accs, acc_k, -dlt, True)
        if rec.get("kind") == "debt_settle" and (amt := round_yuan(rec.get("amount") or 0.0)) > 0 and (tgt := debts_map.get(str(rec.get("debt_id") or "").strip())) is not None:
            tgt["remaining"], tgt["status"] = min(round_yuan(tgt.get("amount") or amt), round_yuan(round_yuan(tgt.get("remaining") or 0.0) + amt)), "open"

    def add_debt(self, payload: dict, *, now: datetime.datetime) -> dict:
        with self._lock:
            data = self._ensure_shape()
            if not (cp := clean_text(payload.get("counterparty"), 40)):
                raise ValueError("要写清楚对方是谁（如杂货铺、东港福记旧物行）")
            if (amt := _strict_yuan(payload["amount"] if payload.get("amount") not in (None, "") else 0.0, "金额")) < 0:
                raise ValueError("金额不能为负")
            at_s = fmt_time(now)
            debt = {"id": self._next_debt_id(), "direction": normalize_direction(payload.get("direction")) or "payable",
                    "counterparty": cp, "amount": amt, "remaining": amt, "about": clean_text(payload.get("about"), 120),
                    "status": "open", "created": at_s, "updated": at_s, "source": "web"}
            data["debts"].append(debt)
            self._save()
            return debt

    def update_debt(self, debt_id: str, payload: dict, *, now: datetime.datetime, world=None) -> dict:
        with self._lock:
            nums = {k: _strict_yuan(payload[k], lbl) for k, lbl in (("amount", "金额"), ("remaining", "剩余金额")) if payload.get(k) is not None}
            if any(v < 0 for v in nums.values()):
                raise ValueError("金额不能为负")
            data = self._ensure_shape()
            target = self._find_or_materialize_debt(data, debt_id, now=now, world=self._resolve_world(world))
            target.update(nums)
            if payload.get("direction") and (nd := normalize_direction(payload["direction"])):
                target["direction"] = nd
            if payload.get("counterparty") is not None and (cp := clean_text(payload["counterparty"], 40)):
                target["counterparty"] = cp
            if payload.get("about") is not None:
                target["about"] = clean_text(payload["about"], 120)
            if payload.get("status") in ("open", "settled"):
                target["status"] = payload["status"]
                if target["status"] == "settled":
                    target["remaining"] = 0.0
            target["updated"] = fmt_time(now)
            self._save()
            return target

    def settle_debt(self, debt_id: str, *, account: str = "", amount: float | None = None, now: datetime.datetime, what: str = "", world=None) -> dict:
        with self._lock:
            if (exp := _strict_yuan(amount, "结清金额") if amount is not None else None) is not None and exp <= 0:
                raise ValueError("结清金额必须大于 0")
            data, did = self._ensure_shape(), str(debt_id or "").strip()
            target = self._find_or_materialize_debt(data, did, now=now, world=self._resolve_world(world))
            amt = exp if exp is not None else round_yuan(target.get("remaining", target.get("amount", 0.0)))
            acc = normalize_account(account) if account else ""
            op = {"kind": "debt_settle", "debt_id": did, "account": acc, "amount": amt,
                  "what": clean_text(what, 120) or f"{'还清欠账' if target.get('direction') == 'payable' else '收回欠款'} #{did}（{target.get('counterparty') or ''}）"}
            debts_map = _debts_index(data["debts"])
            if (rec := self._apply_op_on_state(data["accounts"], debts_map, op, at_str=fmt_time(now), source="web", who="master", allow_negative=True)) is None:
                raise ValueError("结清账目失败，请检查金额与状态")
            if acc or amt > 0:
                self._append_record(data, rec)
            data["debts"] = list(debts_map.values())
            self._save()
            return {"debt": target, "record": rec}

    def delete_debt(self, debt_id: str, *, now: datetime.datetime | None = None, world=None) -> bool:
        with self._lock:
            eff_world, data, did = self._resolve_world(world), self._ensure_shape(), str(debt_id or "").strip()
            if len(kept := [d for d in data["debts"] if str(d.get("id") or "") != did]) != len(data["debts"]):
                data["debts"] = kept
                self._save()
                return True
            return self._void_wl_key(data, did[3:], now=now, world=eff_world) if did.startswith("wl_") else False

    @staticmethod
    def chat_static_rules() -> str:
        return (
            "船屋里的钱（人民币，分开保管）：\n"
            "- 大头家底在主人自己钱包里（`master`），未经主人亲口答应或同行付现，你不能擅自动用主人的钱；\n"
            "- 日常买菜、买柴炭煤油、小额开支从船舱矮桌抽屉里的「装钱的铁盒（p157）」取用：出门采买要先从盒里拿现钱揣在自己身上，回来要把没花完的零钱和找零放回铁盒；人在外头时手头没带够钱，不能凭空隔空掏出铁盒里的钱（只能少买、回家取，或跟熟摊主记账赊欠）；\n"
            "- 挣到 50 元以上的较大进账或正式打捞费，习惯揣回来交给当家主人收管，十块二十块的零碎外快可进公用铁盒或留作小零花；\n"
            "- " + SEASIDE_PRICE_GUIDE.replace("\n", "\n  ")
        )

    @staticmethod
    def _account_lines(snap: dict) -> list[str]:
        accs = snap["accounts"]
        return [f"- `{k}`（{accs[k].get('label') or k}）：**{fmt_yuan(accs[k].get('balance'))} 元**｜放在：{accs[k].get('place') or ''}｜{accs[k].get('note') or ''}" for k in ACCOUNT_ORDER if k in accs]

    @staticmethod
    def _open_debts(snap: dict) -> list[dict]:
        return [d for d in snap["debts"] if d.get("status") == "open"]

    def chat_now_text(self, now: datetime.datetime, world, bot: str, label_fn=str) -> str:
        flat, w_rev = now.replace(tzinfo=None), (world.revision() if (world is not None and hasattr(world, "revision")) else None)
        ckey = (id(world), w_rev, int(self._rev), flat.strftime("%Y-%m-%d %H:%M"), str(bot)) if w_rev is not None else None
        if ckey is not None and ckey in self._chat_text_cache:
            return self._chat_text_cache[ckey]
        snap = self.snapshot(now, world)
        accs, today = snap["accounts"], flat.date().isoformat()
        lines = ["此刻手头账面与船屋钱匣（人民币，真实金额）："]
        lines.extend(f"- {p}（{accs[k]['label']}）：{fmt_yuan(accs[k]['balance'])} 元（{accs[k].get('place') or ''}）" for k, p in ((bot, "你自己身上"), ("tin_box", "家里公用钱盒")) if k in accs)
        if open_d := self._open_debts(snap):
            lines.append("- 账本未结：" + "；".join(
                f"{d.get('id')} {d.get('counterparty')}（{'欠着对方' if d.get('direction') == 'payable' else '待结回款'}，"
                f"{f'{fmt_yuan(rem)} 元' if float((rem := d.get('remaining') if d.get('remaining') is not None else d.get('amount')) or 0) > 0 else '待估'}{('，' + d['about']) if d.get('about') else ''}）"
                for d in open_d[:5]
            ))
        visible = {bot, "tin_box"}
        recs = [r for r in snap["records"] if r.get("kind") != "adjust" and (r.get("who") == bot or bool({r.get("account"), r.get("from_account"), r.get("to_account")} & visible))]
        if recent := ([r for r in recs if str(r.get("at") or "")[:10] == today][-3:] or recs[-2:]):
            lines.append("- 最近几笔进出：" + "；".join(_fmt_record_line(r, accs, short_at=True) for r in recent))
        lines.append("（日常说话不用刻意报余额数字，遇到要买东西、省钱盘算、发愁或主人问起时照真实余额说，绝不凭空多钱）")
        out = "\n".join(lines)
        if ckey is not None:
            if len(self._chat_text_cache) > 64:
                self._chat_text_cache.clear()
            self._chat_text_cache[ckey] = out
        return out

    def step_block(self, moment: datetime.datetime, world) -> str:
        snap = self.snapshot(moment, world)
        lines = ["此刻钱匣与个人账面（人民币；写入段里 `money` 必填，无变动填 `[]`）：", *self._account_lines(snap)]
        if open_d := self._open_debts(snap):
            lines.append("未结欠账 / 待收（还清/收款写 `debt_settle` 并填 `debt_id`）：")
            lines.extend(f"  - `{d.get('id')}` [{'欠外人（payable）' if d.get('direction') == 'payable' else '待收（receivable）'}] 对方：{d.get('counterparty')}｜余 {fmt_yuan(d.get('remaining') if d.get('remaining') is not None else d.get('amount'))} 元｜{d.get('about') or ''}" for d in open_d)
        if recent := [r for r in snap["records"][-5:] if r.get("kind") != "adjust"]:
            lines.extend(("最近几笔真实进出（延续现状用，别重复入账）：", *(_fmt_record_line(r, snap["accounts"]) for r in recent)))
        return "\n".join(lines)

    def recorder_block(self, now: datetime.datetime, world) -> str:
        snap = self.snapshot(now, world)
        lines = ["【船屋此刻账面（人民币，account 填下列代号）】", *self._account_lines(snap)]
        if open_d := self._open_debts(snap):
            lines.append("未结欠账/待收编号：")
            lines.extend(f"  - {d.get('id')}：{d.get('counterparty')}（{'欠对方' if d.get('direction') == 'payable' else '待收'}，{fmt_yuan(d.get('remaining') if d.get('remaining') is not None else d.get('amount'))} 元，{d.get('about') or ''}）" for d in open_d)
        return "\n".join(lines)


def normalize_step_money_list(raws) -> list[dict]:
    if not isinstance(raws, list):
        return []
    out = []
    for raw in raws:
        if not isinstance(raw, dict) or (kind := normalize_kind(raw.get("kind"))) not in _STEP_KINDS:
            continue
        item = {
            "kind": kind, "account": normalize_account(raw.get("account")),
            "from_account": normalize_account(raw.get("from_account")), "to_account": normalize_account(raw.get("to_account")),
            "amount": round_yuan(raw.get("amount") or 0.0), "reason": str(raw.get("reason") or "").strip().lower(),
            "direction": normalize_direction(raw.get("direction")) or "", "debt_id": str(raw.get("debt_id") or "").strip(),
            "counterparty": clean_text(raw.get("counterparty"), 40), "what": clean_text(raw.get("what"), 120),
            "items": [str(x).strip() for x in (raw.get("items") or ()) if str(x).strip()],
        }
        if raw.get("step") is not None:
            item["step"] = raw["step"]
        out.append(item)
    return out


def _is_goods_spend(what_s: str) -> bool:
    return any(k in what_s for k in _GOODS_SPEND_HINTS) and not any(k in what_s for k in _SERVICE_SPEND_HINTS)

def _extract_segment_goods(raw: dict) -> tuple[list[str], int, set[str]]:
    bought, inbound, used_ids = [], 0, set()
    for field, cat, out_steps in (("things", CAT_FOOD, ("用完了", "用掉一部分", "送人了")), ("items", CAT_ITEM, ("用完了", "用了", "送人了"))):
        for eff in (raw.get(field) or ()):
            if not isinstance(eff, dict):
                continue
            w = norm_step(eff.get("what"), cat)
            if eff.get("new"):
                inbound += 1
                if w == "买回来":
                    bought.append(str(eff.get("name") or eff.get("new")))
            elif eff.get("id") and w in out_steps:
                used_ids.add(str(eff["id"]).strip())
    return bought, inbound, used_ids

def _check_dup_money_op(bot: str, kind: str, amt: float, cp: str, seg_dt, recent_ops: list, sim_debts: dict, direction: str, prefix: str) -> str:
    if kind not in ("earn", "spend", "debt_add") or not cp or seg_dt is None:
        return ""
    for r_who, r_kind, r_amt, r_cp, r_dt, r_what in recent_ops:
        if r_who == bot and r_kind == kind and abs(r_amt - amt) <= 1e-6 and r_cp == cp and abs((seg_dt - r_dt).total_seconds()) <= 2700:
            return f"{prefix}：近期已记过一笔同对手方「{cp}」同金额（{fmt_yuan(amt)} 元）的 {kind}（{fmt_time(r_dt)[11:16]} {r_what}），严禁跨段重复记账！"
    if kind == "debt_add":
        for d in sim_debts.values():
            c_dt = parse_time(d.get("created"))
            if d.get("direction") == direction and clean_text(d.get("counterparty"), 40) == cp and abs(round_yuan(d.get("amount") or 0.0) - amt) <= 1e-6 and c_dt is not None and abs((seg_dt - c_dt).total_seconds()) <= 2700:
                return f"{prefix}：未结欠账中已有同对手方「{cp}」同金额（{fmt_yuan(amt)} 元）的欠账 {d.get('id')}，严禁重复赊账！"
    return ""

def _remote_acc_err(acc: str, away: bool, with_list: list[str], prefix: str, *, tin_msg: str, master_msg: str = "") -> str:
    if away and tin_msg and acc == "tin_box":
        return f"{prefix}：{tin_msg}"
    return f"{prefix}：{master_msg}" if (away and master_msg and acc == "master" and "master" not in with_list) else ""

def _partner_bought_inbound(timeline: list, bot: str, with_list: list[str], seg_st_raw: str, seg_dt) -> bool:
    for p_st, p_bot, _, p_raw in timeline:
        if p_bot == bot or p_bot not in with_list or bot not in [str(x) for x in (p_raw.get("with") or ())]:
            continue
        p_dt = parse_time(p_st) if isinstance(p_st, str) else p_st
        near = str(p_raw.get("start") or "") == seg_st_raw or (seg_dt is not None and p_dt is not None and abs((p_dt - seg_dt).total_seconds()) <= 1800)
        if near and any(isinstance(e, dict) and e.get("new") and str(e.get("what") or "").strip() == "买回来" for e in (p_raw.get("things") or []) + (p_raw.get("items") or [])):
            return True
    return False

def _check_sufficient(sim_bal: dict, acc_labels: dict, acc: str, amt: float, prefix: str, verb: str) -> str:
    if sim_bal[acc] + 1e-6 < amt:
        return f"{prefix}：{acc_labels[acc]}({acc}) 仅余 {fmt_yuan(sim_bal[acc])} 元，不够{verb} {fmt_yuan(amt)} 元"
    return ""


def _validate_one_op(
    op: dict, *, prefix: str, bot: str, idx: int, m_i: int, at_home, with_list: list[str], seaside: bool,
    master_ok: bool, used_ids: set[str], sim_bal: dict[str, float], sim_debts: dict[str, dict],
    acc_labels: dict[str, str], recent_ops: list, seg_dt, moment: datetime.datetime,
) -> tuple[str, bool, str]:
    if not isinstance(op, dict):
        return f"{prefix}：必须是对象", False, ""
    if (kind := normalize_kind(op.get("kind"))) not in _STEP_KINDS:
        return f"{prefix}：kind={op.get('kind')!r} 非法（须填 earn/spend/transfer/debt_add/debt_settle）", False, ""
    if (amt := _parse_yuan(op.get("amount"))) is None or (kind != "debt_add" and amt <= 0) or (kind == "debt_add" and amt < 0):
        return f"{prefix}：amount 必须为合法有效数字", False, ""
    if not (what_s := clean_text(op.get("what"), 120)):
        return f"{prefix}：what 必须一句话写清这笔钱干了什么/打哪来的", False, ""
    op_cp = clean_text(op.get("counterparty"), 40)
    if dup := _check_dup_money_op(bot, kind, amt, op_cp, seg_dt, recent_ops, sim_debts, normalize_direction(op.get("direction")), prefix):
        return dup, False, ""
    if seaside and bot == "napcat" and "napcat2" not in with_list and "master" not in with_list and kind != "transfer":
        return f"{prefix}：丛雨外人看不见，不能独自在镇上做交易/收款/花钱（kind={kind}）", False, ""
    away = seaside and at_home is False

    if kind == "spend":
        acc = normalize_account(op.get("account"))
        if acc not in sim_bal or acc == "master":
            return f"{prefix}：{'幕间补写严禁直接从 master 钱包扣钱' if acc == 'master' else 'account 无效（须填 tin_box/napcat2/napcat）'}", False, ""
        if err := (_remote_acc_err(acc, away, with_list, prefix, tin_msg="人不在船屋（at_home=false），不能隔空掏铁盒(tin_box)！请先在船屋段 transfer 取现或花 napcat2/赊账") or _check_sufficient(sim_bal, acc_labels, acc, amt, prefix, "花")):
            return err, False, ""
        sim_bal[acc] = round_yuan(sim_bal[acc] - amt)
        if op_cp and seg_dt is not None:
            recent_ops.append((bot, kind, amt, op_cp, seg_dt, what_s[:60]))
        return "", True, (f"{fmt_yuan(amt)}元「{what_s}」" if _is_goods_spend(what_s) else "")

    if kind == "transfer":
        fa, ta = normalize_account(op.get("from_account")), normalize_account(op.get("to_account"))
        if fa not in sim_bal or ta not in sim_bal or fa == ta or fa == "master":
            return f"{prefix}：{'严禁补写擅自从 master 拨钱' if fa == 'master' else 'transfer 须写对不同的 from_account 与 to_account'}", False, ""
        if away and "tin_box" in (fa, ta):
            return f"{prefix}：人不在船屋（at_home=false），碰不到船舱抽屉里的公用铁盒(tin_box)！", False, ""
        if err := (_remote_acc_err(ta, away, with_list, prefix, tin_msg="", master_msg="人不在家也没跟主人在一起，没法隔空交到主人钱包(master)，请先带回家交或放铁盒") or _check_sufficient(sim_bal, acc_labels, fa, amt, prefix, "转出")):
            return err, False, ""
        sim_bal[fa], sim_bal[ta] = round_yuan(sim_bal[fa] - amt), round_yuan(sim_bal[ta] + amt)
        return "", False, ""

    if kind == "earn":
        if (acc := normalize_account(op.get("account"))) not in sim_bal:
            return f"{prefix}：earn 必须填合法收款账户 account", False, ""
        if err := _remote_acc_err(acc, away, with_list, prefix, tin_msg="在外头赚的钱先装自己兜里(napcat2)，回船屋后再放铁盒或交主人",
                                  master_msg="人不在家也没跟主人在一起，没法隔空塞进主人钱包(master)，请先装自己兜里(napcat2)"):
            return err, False, ""
        if seaside:
            reason = str(op.get("reason") or "").strip().lower()
            if reason not in EARN_REASONS:
                return f"{prefix}：海边赚钱必须填结构化 reason（work/salvage/sell/consign_payout）", False, ""
            if reason == "work" and amt > MAX_WORK_EARN:
                return f"{prefix}：零工/修补小活(reason=work)单笔最多 {int(MAX_WORK_EARN)} 元，当前 {fmt_yuan(amt)} 元过高", False, ""
            if reason == "salvage" and ((not master_ok and amt > MAX_WORK_EARN) or amt > MAX_SALVAGE_EARN):
                return f"{prefix}：打捞委托收费超限或未绑定主人确认的 intent（单次上限 {int(MAX_SALVAGE_EARN)} 元，未立单上限 {int(MAX_WORK_EARN)} 元）", False, ""
            if reason == "sell":
                if not used_ids:
                    return f"{prefix}：卖物换钱(reason=sell)必须在同段 things/items 里真有已有物品 id 去货，严禁无库存凭空变废铁卖钱！", False, ""
                if (not master_ok and amt > AUTONOMOUS_SELL_LIMIT) or amt > MAX_ROUTINE_EARN:
                    return f"{prefix}：变卖金额 {fmt_yuan(amt)} 元超限（未拍板自主上限 {int(AUTONOMOUS_SELL_LIMIT)} 元，普通单笔上限 {int(MAX_ROUTINE_EARN)} 元）", False, ""
            if reason == "consign_payout":
                return f"{prefix}：寄卖回款必须改用 kind=\"debt_settle\" 并填对应 debt_id 核销，不能用 earn 重复领款", False, ""
        sim_bal[acc] = round_yuan(sim_bal[acc] + amt)
        if op_cp and seg_dt is not None:
            recent_ops.append((bot, kind, amt, op_cp, seg_dt, what_s[:60]))
        return "", False, ""

    if kind == "debt_add":
        direction = normalize_direction(op.get("direction"))
        if direction not in DEBT_DIRECTIONS or not op_cp:
            return f"{prefix}：debt_add 必须填 direction(\"payable\"|\"receivable\") 与对方名字 counterparty", False, ""
        sim_id = f"sim_debt_{bot}_{idx}_{m_i}"
        sim_debts[sim_id] = {"id": sim_id, "direction": direction, "counterparty": op_cp, "amount": amt, "remaining": amt, "about": what_s, "status": "open", "created": fmt_time(seg_dt or moment)}
        if seg_dt is not None:
            recent_ops.append((bot, kind, amt, op_cp, seg_dt, what_s[:60]))
        paid = direction == "payable"
        return "", paid, (f"赊账{fmt_yuan(amt)}元「{what_s}」" if (paid and _is_goods_spend(what_s)) else "")

    did = str(op.get("debt_id") or "").strip()
    if (tgt := sim_debts.get(did)) is None:
        return f"{prefix}：debt_id={did!r} 在当前未结欠账/待收列表中不存在", False, ""
    if (acc := normalize_account(op.get("account"))) not in sim_bal:
        return f"{prefix}：debt_settle 必须填收/付款账户 account", False, ""
    if tgt.get("direction") == "payable":
        if acc == "master":
            return f"{prefix}：补写不能直接从主人钱包(master)代还欠账", False, ""
        if err := (_remote_acc_err(acc, away, with_list, prefix, tin_msg="人在外头不能直接掏屋里的公用铁盒还账") or _check_sufficient(sim_bal, acc_labels, acc, amt, prefix, "还")):
            return err, False, ""
        sim_bal[acc] = round_yuan(sim_bal[acc] - amt)
    else:
        if err := _remote_acc_err(acc, away, with_list, prefix, tin_msg="在外头收回的欠款先装进自己兜里(napcat2)，回船屋后再交",
                                  master_msg="人不在家也没跟主人在一起，没法隔空塞进主人钱包(master)，请先装自己兜里(napcat2)"):
            return err, False, ""
        sim_bal[acc] = round_yuan(sim_bal[acc] + amt)
    rem = round_yuan(tgt.get("remaining") if tgt.get("remaining") is not None else tgt.get("amount", 0.0))
    if rem > 0:
        tgt["remaining"] = max(0.0, round_yuan(rem - amt))
    if amt <= 0 or tgt.get("remaining", 0.0) <= 0.01:
        sim_debts.pop(did, None)
    return "", False, ""


def validate_step_segments_money(
    book: MoneyBook, moment: datetime.datetime, world, segments_by_bot: dict[str, list[dict]], *,
    seaside: bool, label_fn=str, valid_intents: set[str] | None = None, master_replied: bool = False,
) -> list[str]:
    """跨人跨段纯结构化校验与模拟余额追踪（绝不扫描正文猜金额）。"""
    errors, snap = [], book.snapshot(moment, world)
    sim_bal = {k: round_yuan(v.get("balance") or 0.0) for k, v in snap["accounts"].items()}
    sim_debts = {str(d["id"]): copy.deepcopy(d) for d in snap["debts"] if d.get("status") == "open"}
    acc_labels = {k: v.get("label") or k for k, v in snap["accounts"].items()}
    recent_ops = [
        (str(r.get("who") or "").strip(), normalize_kind(r.get("kind")), round_yuan(r.get("amount") or 0.0),
         clean_text(r.get("counterparty"), 40), parse_time(r.get("at")), clean_text(r.get("what"), 60))
        for r in snap["records"] if normalize_kind(r.get("kind")) in ("earn", "spend", "debt_add") and parse_time(r.get("at")) is not None
    ]
    timeline = []
    for bot, rows in segments_by_bot.items():
        if not isinstance(rows, list):
            continue
        who_lbl = label_fn(bot) or bot
        for idx, raw in enumerate(rows, 1):
            if not isinstance(raw, dict):
                continue
            tag = f"{who_lbl} 第{idx}段（{raw.get('start') or '?'}）"
            if str(raw.get("state") or "") in ("闲着", "睡觉"):
                if raw.get("money"):
                    errors.append(f"{tag}：闲着或睡觉段 money 必须填 []")
            elif not isinstance(raw.get("money"), list):
                errors.append(f"{tag}：做事段必须显式填 money 数组（没有动钱填 []）")
            else:
                timeline.append((str(raw.get("start") or ""), bot, idx, raw))
    timeline.sort(key=lambda x: (x[0], x[1], x[2]))

    for start_s, bot, idx, raw in timeline:
        tag = f"{label_fn(bot) or bot} 第{idx}段（{start_s or '?'}）"
        with_list = [str(x) for x in (raw.get("with") or ())]
        intent_id = str(raw.get("intent") or "").strip()
        master_ok = bool(master_replied or "master" in with_list or (intent_id and valid_intents and intent_id in valid_intents))
        bought_items, inbound_cnt, used_ids = _extract_segment_goods(raw)
        has_pay, goods_notes, seg_dt = bool(used_ids), [], parse_time(start_s)
        for m_i, op in enumerate(raw.get("money") or (), 1):
            err, paid, g_note = _validate_one_op(
                op, prefix=f"{tag} money[{m_i}]", bot=bot, idx=idx, m_i=m_i, at_home=raw.get("at_home"),
                with_list=with_list, seaside=seaside, master_ok=master_ok, used_ids=used_ids,
                sim_bal=sim_bal, sim_debts=sim_debts, acc_labels=acc_labels, recent_ops=recent_ops, seg_dt=seg_dt, moment=moment,
            )
            if err:
                errors.append(err)
            has_pay |= paid
            if g_note:
                goods_notes.append(g_note)
        if seaside and bought_items and not has_pay:
            errors.append(f"{tag}：买了 {'、'.join(bought_items)}（what=\"买回来\"），但 money 里既没写付钱(spend)、也没写赊账(debt_add)，也没以物易物！必须如实付现或赊账")
        if seaside and goods_notes and inbound_cnt == 0 and not raw.get("kerosene") and not raw.get("water") and not _partner_bought_inbound(timeline, bot, with_list, start_s, seg_dt):
            errors.append(f"{tag}：花了 {'、'.join(goods_notes)} 买实物，但本段 things/items 里没有对应的新物品入库（what=\"买回来\"）！买下的东西必须同步记入 things 或 items")
    return errors
