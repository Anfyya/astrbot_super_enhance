"""记录员：把对话原文里发生过的事合进世界线与账本。"""

from __future__ import annotations

import asyncio, copy, datetime, hashlib, re, time
from dataclasses import dataclass, field
from typing import Any

from astrbot.api import logger

from ...common import llm, timeutil
from ...common.text import strip_inline_system
from .decisions import RECORDER_NOTE
from .facts import fact_batch
from .models import bot_of_umo
from .scenarios import localize
from .scenarios.seaside import LIFECYCLE_RULES
from .things import (
    CAT_FOOD, CAT_ITEM, KEEPS, KINDS, SAME_NEW_MINUTES, SAME_STEP_MINUTES, STEPS, USE_STEPS,
    cat_of, checked_place, clean_stage, find_same, insert_stage, norm_kind, norm_step, reached_steps, spots_for, usable,
)
from .world import (
    MAX_STEP, WorldStore, clean_steps, clean_text, event_text_at, fit_steps, fmt_time,
    is_event, is_sleep, parse_steps, parse_time, step_minutes, why_text,
)

RAW_BACK_DAYS, MAKE_ROOM_HOURS, PLANNED_HOURS = 6, 3, 6
FREE_SHIFT_MINUTES, PAIR_NEAR_MINUTES, REVIEW_MAX_EVENTS = 10, 15, 160
SYSTEM_PROMPT = llm.SYSTEM_PROMPT

_VALID_COOKS, _VALID_STOVES = ("boil", "fry", "steam", "roast", "cold"), ("charcoal", "wood")
_EAT_RE = re.compile(r"吃|晚饭|午饭|早饭|夜宵|米饭|饭菜|火锅|喝粥|喝汤|吃面|用餐")
_MEAL_PREPLAN_RE = re.compile(r"买海鲜|买菜|买鱼|挑鱼|买虾|买肉|备菜|备餐|洗鱼|洗虾|洗菜|切菜|做饭|做午饭|做晚饭|做早饭|煮海鲜|海鲜锅|熬粥|煮汤|炖鱼|炒菜|煎鱼|蒸鱼|开火做|烧晚饭|烧午饭|开饭|吃午饭|吃晚饭|吃早饭|热剩菜|端上桌")
_PEER_INTERVENE_RE = re.compile(r"打晕|击晕|敲晕|制住|按住|按倒|绑起来|绑好|绑住|捆住|捆起来|捆好|偷袭|动手|下手|打过去|叉出去|拖走|拉走|拽走|扛走|赶出去|赶走|关出去|扔下水|扔出去|叫醒|摇醒|推醒|喊醒|拦住|堵住|搜身")
_PEER_WAKE_OR_FORCE_RE = re.compile(r"打晕|击晕|敲晕|制住|按住|按倒|绑|捆|拖走|拉走|拽走|扛走|赶出去|叉出去|扔下水|叫醒|摇醒|推醒|喊醒")
_CUR_STEP_NOISE = set("把将给往去来到在的了着过再先这就刚正忙好完收尾一下几两根捆块个只件张条份点些都也都跟和与对向从")
_CUR_FOLLOW_RE = re.compile(r"(?:[，,、；;]\s*)?(?:然后|接着|之后|随后|收好尾(?:这就|就|再)?|收完尾(?:这就|就|再)?|做完(?:这就|就|再|后)?|码完(?:这就|就|再|后)?|弄完(?:这就|就|再|后)?|忙完(?:这就|就|再|后)?|收拾完(?:这就|就|再|后)?|完(?:这就|就|再|后))")
_HOWS = (("没做", "没做"), ("压根", "没做"), ("做完", "做完"), ("收尾", "收尾"), ("收个尾", "收尾"), ("交给", "交给"), ("交接", "交给"), ("接手", "交给"), ("接着做", "接着做"), ("一个人", "接着做"), ("继续", "接着做"), ("放下", "放下"), ("撂下", "放下"), ("停", "放下"))
_CARRY_FIELDS = ("result", "importance", "msg_at", "msg_purpose", "msg_kind", "meal", "at_home", "stove", "intent", "origin")
_STAGE_PASSTHROUGH = ("what", "left", "keep", "state", "amount", "used", "note", "purpose", "weather", "spot")

RECORDER_SYSTEM_TEMPLATE = """{base_system}

规则（只记原文明确说出口的，不凭空推理）：
1. 时间：`start`/`end` 一律完整 `"YYYY-MM-DD HH:MM"`，日期照抄原文；未说明时间用该条消息时间；不许记晚于「现在」的事。
2. 主人（`who="master"`）：凡涉及某位女孩必须直呼其名（「丛雨」/「亚托莉」）并填进 `with`，严禁用「她」。持续活动/换地方（含「还在外面/还没回」）记 `activity`，未说结束则 `end` 留空；瞬间状态且无新地点（「吃完了/醒了/好了」）记 `event`；反问抱怨不记。之后安排或明确答应她的提议（「行/好/可以/走吧/听你的」；「嗯/哦/再说/随便」不算）记 `intentions`（一起去则她那边另记 `with:["master"]`）。
3. 约束（`constraints`/`lift_constraints`）：只记主人定下的持续规矩（只写主人意思，反问改直述，新规矩不填 id）；一次性交代记 `intentions`，但驱逐/赶走/禁足/不许靠近/「视野内不许看到她」除执行者记 `now:true` 外须同时给被限制方记持续约束。期限换算填 `until_time`（这几天=3天、今晚=23:59、明天之前=次日00:00），条件填 `until`，`since` 填消息时间。仅条件达成/到期/主人明确解除原谅/依附事件结束时填 `lift_constraints`（试探反话、夸一句、加码不算）。
4. 女孩条目（`entries`，只记现在与过去）：`activity` 仅在换地方、停下/做完、与手上段真冲突、或手上「闲着」而开始具体事时新建（接连几件按先后拆段；主人让做的写 `asked:true`）；顺带小事（递东西、被摸头、挨训等）记 `event`（无 `end`）。聊天本身、复述「正在做」或距开始 ≤10 分钟的下一段「还没到」什么都不记。答应现在去做但未做上：若已被「正在做」或紧邻「还没到」覆盖则不记（或记打算并填 `same_as`）；说「收尾再去下一件」则不打断当前段；真正改道记 `now:true` 打算并把手上段写进 `stale`，**绝不另写「往那边去的路上」无分步 activity**。明显提前（>10 分钟）已进入后续某段「还没到」补写事：记 `activity` 并显式填 `"same_as":"<原段编号>"`（照原段保留 `with`），手上段不写 `stale`。`public` 写外人可见粗粒度，`doing` 写细节，`seen_by` 写除本人外在场者与私聊对象，`training` 填 `"#编号"`；回忆旧事不按此刻重记；主动消息复述世界线不重复入账。认清「你/我」主语，写另一位进 `with` 前核对对方世界线。
5. 打算（`intentions`/`drop_intentions`）：之后具体事或答应此刻就去（`now:true`, `since` 填答应时间，`window`/`date` 留空）；单方面提议未获答应不记。`text` 只按最终口径写清做什么/在哪/跟谁/做到何样，前因写进 `why`；凌晨0点到天亮前说「明早/明天」指当天。**亚托莉白天说记纸质日志一律汇总到晚上（`window:"19:00~22:30"`，绝不填 `now:true`）**。已完成、对不上或做法/立场/金额/条件变更的旧打算填 `drop_intentions`（变更则写入新版）。
6. 过时世界线段收场（`stale`）：仅「正在做/还没到」段因对话真对不上时填 `who`/`entry`/`why`/`how`：`做完`(`minutes`)、`收尾`(`wrap`,`minutes`,`result`)、`交给`(`to`,`doing`,`minutes`)、`放下`、`没做`(另记实际条目)、`接着做`(`doing`,`result`)。同行人一起做的段及被动作直接作用的同处同伴（制住/打晕/捆绑/拉走/叫醒/赶走/对峙）同步写进 `stale`。
7. 吃的存货（`things`）：只记对话里已发生的（假设/打算不记，主动消息里买了/做了/吃了照记）。新建填 `new:"n1"`/`name`/`kind`（{kinds}）/`origin`/`from`+第一步（买回来/收到/换回来/捡到/做好了/原来就有）；已有填 `id`+步：`at`/`what`（{steps}）/`left`（用完吃完单写一步且 `left` 空）/`amount`/`used`（干货调料粮食/腌菜酱菜泡菜用克/毫升/斤）/`cook`（刚做好熟菜五选一：boil/fry/steam/roast/cold）/`place`（`{{"area","at","detail"}}`，area与at必填）/`keep`（{keeps}）/`spot`（{spots}，常温不填）/`state`/`by`/`into`/`quote`。做菜写 `from` 与原料 `into`；复热/回煎记「热了一下」，夹生记「清点」`state:"没熟透"`；主人动筷记 `what:"开吃",by:"master"`，整份端到主人跟前记「挪地方」`place:{{"area":"主人","at":"跟前","detail":""}}`。
8. 家里的东西（`items`，编号 `p` 开头，规矩同 7）：新建填 `new:"x1"`/有辨识度 `name`/`kind`（炉柴写燃柴/薪柴/引火料，闷炭写燃料，待卖废金属写废铜/废铁/废金属并可附 `purpose:"scrap"`，储水容器写储水桶/淡水桶/水缸/接水桶并可附 `water_capacity_l`）/`look`（纸条信件原话用「」写入）/`owner`（实际归属）/`origin`/`from`+第一步（买回来/收到/换回来/捡到/开始做/做好了/原来就有）。炉柴按公斤并附 `weather:{{"fuel_source":"land_deadwood|pruning|workshop|reclaimed|supplier|drift_unknown","fuel_size":"kindling|split|log","fuel_state":"ready|wet|drying"}}`（仅 `log` 附 `"split":false`，劈好改 `"split"`+`"split":true`）；封口旧物附 `weather:{{"sealed":true}}`（拆开记 `false`）。已有 `what`：挪地方/交给/用了/清点/做了一截/做好了/变了样/收进(须填`into`)/取出/卖了/换出去了/送人了/丢了/坏了扔了/用完了/记错了。
9. 钱（`money`，防双扣）：**只记** ① 直接涉及 `master` 钱包的已发生收支/拨款/上交；② 主人亲口发话让女孩当场放进/拿出铁盒的 `transfer`。**严禁记录女孩买菜买柴、卖废品、收打捞费、赊账还账**（归世界线），勿把现金建进 `items`。账户：`master`/`tin_box`/`napcat2`/`napcat`。
10. 重大事态（`situation`）：`action` 为 `"set"`（突发危急大事/重大冲突打断日常+一句话 `summary`）、`"clear"`（已有事态明确平息翻篇+原因）或 `"keep"`。
11. 其他：`entries` 填 `at_home`（住处/船屋/甲板/储物舱 `true`，外出/路上 `false`，未知 `null`）、海边打水补水填 `water:true`、明确换衣填换后完整 `outfit`；`promises` action=add/done/cancel；`trainings` action=start/update/done/drop；`abilities` 仅在主人确认学会非在练新本事时填。
{world_notes}

输出严格 JSON（无内容字段留空数组）：
{{
  "entries": [{{"who": "napcat", "kind": "activity", "start": "2026-10-11 09:00", "end": "2026-10-11 09:40", "place": "", "at_home": true, "doing": "", "public": "", "with": [], "training": "", "seen_by": [], "stove": "", "outfit": "", "lamp": false, "kerosene": false, "water": false, "asked": false, "same_as": "", "quote": "摘一句原文"}}],
  "constraints": [{{"who": "napcat", "text": "规矩", "public": "", "since": "2026-10-12 00:11", "until": "", "until_time": ""}}],
  "lift_constraints": ["c3"],
  "intentions": [{{"who": "napcat2", "text": "具体打算", "why": "对话起因", "now": false, "since": "", "window": "18:40~21:00", "date": "2026-10-17", "with": ["master"], "same_as": ""}}],
  "drop_intentions": ["i3"],
  "stale": [{{"who": "napcat2", "entry": "e100", "why": "原因", "how": "收尾", "wrap": "收尾动作", "minutes": 2, "result": "放下时状态", "to": "", "doing": ""}}],
  "things": [{{"new": "n1", "name": "嫩豆腐", "kind": "鲜水豆腐", "origin": "", "from": [], "at": "2026-10-18 08:30", "what": "买回来", "left": "两块", "place": {{"area": "灶房", "at": "水盆", "detail": ""}}, "keep": "泡在水里", "state": "整的", "by": "master", "quote": "摘一句原文"}}],
  "items": [{{"new": "x1", "name": "深青围巾", "kind": "围巾", "look": "深青粗毛线", "owner": "master", "origin": "", "from": [], "at": "2026-10-16 13:05", "what": "开始做", "place": {{"area": "卧房", "at": "矮桌", "detail": ""}}, "state": "起了个头", "by": "napcat", "quote": "摘一句原文"}}],
  "money": [{{"kind": "transfer", "from_account": "master", "to_account": "tin_box", "amount": 200, "what": "说明", "at": "2026-10-18 08:10", "quote": "摘一句原文"}}],
  "promises": [{{"action": "add", "bots": ["napcat"], "date": "2026-10-12", "time": "14:00", "what": "约定", "with": "主人"}}],
  "trainings": [{{"action": "start", "bot": "napcat", "what": "练习", "standard": "标准", "need_hours": 12}}],
  "abilities": [{{"bot": "napcat", "text": "新本事"}}],
  "companionship": {{"owner": {{}}, "decisions": []}},
  "situation": {{"action": "keep", "summary": ""}}
}}
{lifecycle_rules}
{recorder_note}
"""

RECORDER_TEMPLATE = """你在给一段对话做记录：把刚刚发生的事整理成结构化条目。
说话人对照：{labels}

{things_block}

{today_block}

{interaction}

现在：{now}
这段对话是谁和谁：{where}
对话原文（每条前面是完整日期时间，别把昨天的当成今天的）：
{transcript}
"""

REVIEW_TEMPLATE = """判断下面还在生效的规矩中，哪些已经不该再管着她们了。
还在生效的规矩：
{constraints}
最近两天发生的事：
{events}
算「不该再管着」：到期条件达成、主人撤销/放宽、后续事实已对不上、依附事件已结束。**严禁把“角色或补写一时没遵守规矩”当成规矩失效而撤销！** 说话方式类长期规矩不动；拿不准不动。
现在是 {now}。只输出 JSON：{{"lift": [{{"id": "c10", "reason": "一句话说明"}}]}}
"""


def norm_time(value, date_text: str, fallback: str = "") -> str:
    """把 09:00 / 2026-10-11 09:00 / 空 规整成 2026-10-11 09:00。"""
    text = str(value or "").strip().replace("T", " ")
    if len(text) == 5 and text[2] == ":": text = f"{date_text} {text}"
    elif len(text) >= 16: text = text[:16]
    elif not text: text = str(fallback or "")[:16]
    return text if parse_time(text) else ""

def same_place(a, b) -> bool:
    x, y = (re.sub(r"\s+|^穗织[·・]", "", str(v or "")) for v in (a, b))
    return bool(x and y) and (x == y or x in y or y in x)

def window_span(window, now: datetime.datetime):
    if not (m := re.search(r"(\d{1,2})[:：](\d{2})\s*[~～\-—–到至]\s*(\d{1,2})[:：](\d{2})", str(window or ""))): return None
    day = now.replace(tzinfo=None).date()
    try:
        lo = datetime.datetime.combine(day, datetime.time(int(m.group(1)), int(m.group(2))))
        hi = datetime.datetime.combine(day, datetime.time(int(m.group(3)) % 24, int(m.group(4))))
    except ValueError: return None
    return (lo, hi + datetime.timedelta(days=1)) if hi <= lo else (lo, hi)

def _as_bool(v) -> bool: return v is True or str(v or "").strip().lower() == "true"
def _digest(text: str) -> str: return hashlib.md5(str(text or "").encode("utf-8")).hexdigest()[:12]
def _day_span(*dts: datetime.datetime | None) -> list[str]: return sorted({dt.date().isoformat() for dt in dts if dt is not None})
def _overlaps(s0, e0, s1, e1) -> bool: return s0 is not None and s1 is not None and (e1 is None or s0 < e1) and (e0 is None or e0 > s1)

def _extract_companionship(data: dict) -> dict | None:
    if not isinstance(data, dict): return None
    out = dict(data["companionship"]) if isinstance(data.get("companionship"), dict) else {}
    if isinstance(data.get("owner"), dict) and not isinstance(out.get("owner"), dict): out["owner"] = data["owner"]
    if isinstance(data.get("decisions"), list) and data["decisions"]:
        out["decisions"] = (list(out["decisions"]) if isinstance(out.get("decisions"), list) else []) + list(data["decisions"])
    return out or None


def _wind_up_stale(item: dict, now: datetime.datetime, how: str, minutes: int = 0, wrap: str = "") -> dict:
    """计算 stale 收场更新字段与剩余分步 rest（不修改原 item）。"""
    start = parse_time(item.get("start"))
    flat = now.replace(tzinfo=None, second=0, microsecond=0)
    if start is None or flat <= start:
        flat = (start or flat) + datetime.timedelta(minutes=1)
    planned = item.get("steps_planned")
    texts, mins = parse_steps(planned) if isinstance(planned, list) and planned else (clean_steps(item.get("steps")), step_minutes(item))
    elapsed = max(1, int(round((flat - start).total_seconds() / 60)))
    done_t, done_m, full, rest = [], [], 0, []
    if texts and mins:
        left = elapsed
        for idx, (t, val) in enumerate(zip(texts, mins)):
            if left >= val:
                done_t.append(t); done_m.append(val); full += 1; left -= val
                continue
            if left > 0:
                done_t.append(t); done_m.append(left); rest.append({"text": t, "minutes": max(1, val - left)})
            else:
                rest.append({"text": t, "minutes": val})
            rest.extend({"text": tx, "minutes": mv} for tx, mv in zip(texts[idx + 1:], mins[idx + 1:]))
            break
    elif texts:
        total = max(1, int(round(((parse_time(item.get("end")) or flat) - start).total_seconds() / 60)))
        full = min(len(texts), int(len(texts) * min(1.0, elapsed / total)))
        done_t, rest = texts[:max(full, 1)], [{"text": tx, "minutes": 0} for tx in texts[full:]]

    mc = max(1, min(int(minutes or 0) or 2, 30))
    if how == "做完":
        out: dict[str, Any] = dict(end=fmt_time(flat + datetime.timedelta(minutes=mc)), stopped=False, stop_why="", stop_by="", stop_result="", stop_at_step=None, wrap=None, rest=[])
        if texts and mins:
            rt = sum(r["minutes"] for r in rest) or 1
            shares = [max(1, int(round(r["minutes"] * mc / rt))) for r in rest]
            new_m = list(done_m[:full]) + ([done_m[full] + (shares.pop(0) if shares else 0)] if len(done_t) > full else []) + shares
            if len(new_m) == len(texts):
                out.update(steps=list(texts), step_minutes=new_m)
        return out

    with_wrap = how in ("收尾", "交给")
    wtxt = (clean_text(wrap, MAX_STEP) or "把手上的东西收好放下") if with_wrap else ""
    out = {
        "end": fmt_time(flat + datetime.timedelta(minutes=mc) if with_wrap else flat),
        "stopped": True, "stop_at_step": full, "intent": "", "rest": rest,
        "steps": done_t + ([wtxt] if with_wrap else []),
        "step_minutes": (done_m + [mc]) if (with_wrap and (done_m or not done_t)) else (done_m if done_m else []),
        **({"wrap": wtxt} if with_wrap else {}),
        **({"steps_planned": [{"text": t, "minutes": m} for t, m in zip(texts, mins)]} if (texts and mins) else {}),
    }
    return out


@dataclass
class RecorderBatch:
    touched: dict[str, datetime.datetime] = field(default_factory=dict)
    mentioned: set[str] = field(default_factory=set)
    fresh: set[str] = field(default_factory=set)
    free_at: dict[str, datetime.datetime] = field(default_factory=dict)
    written: list[dict] = field(default_factory=list)
    moved_map: dict[tuple[str, str], tuple[str, dict]] = field(default_factory=dict)
    same_as_movers: set[str] = field(default_factory=set)
    same_as_targets: set[str] = field(default_factory=set)


class Recorder:
    """按会话防抖的对话→世界线整理。"""

    def __init__(self, context, cfg, world: WorldStore, raw_log, label_fn, now_fn, tz) -> None:
        self.context, self.cfg, self.world, self.raw_log, self.label, self._now, self.tz = context, cfg, world, raw_log, label_fn, now_fn, tz
        self._running: set[str] = set()
        self._start_proposals: dict[str, list[dict]] = {}
        self._proposal_tasks: dict[str, asyncio.Task] = {}
        self.batch = RecorderBatch()
        self.promises = self.trainings = self.abilities = self.finish_fn = self.things = self.money = self.companionship = None

    # ---------- start_doing 延迟裁定队列 ----------

    def _prune_proposals(self, umo: str) -> list[dict]:
        lst = [p for p in (self._start_proposals.get(umo) or []) if (time.time() - float(p.get("ts") or 0)) <= 600.0][-5:]
        if lst: self._start_proposals[umo] = lst
        else: self._start_proposals.pop(umo, None)
        return lst

    def peek_proposals(self, umo: str) -> list[dict]: return list(self._prune_proposals(umo))
    def due_proposals(self, umo: str) -> list[dict]: return [p for p in self._prune_proposals(umo) if time.time() >= float(p.get("due_ts") or 0)]

    def consume_proposals(self, umo: str, pids: set[str]) -> None:
        if pids and umo in self._start_proposals:
            left = [p for p in self._start_proposals[umo] if str(p.get("pid") or "") not in pids]
            if left: self._start_proposals[umo] = left
            else: self._start_proposals.pop(umo, None)

    def queue_start_proposal(self, umo: str, proposal: dict, delay: float = 60.0) -> None:
        now_ts, wait = time.time(), max(1.0, float(delay))
        row = {**proposal, "pid": proposal.get("pid") or f"sp_{int(now_ts * 1000)}_{len(self._start_proposals.get(umo) or [])}", "ts": float(proposal.get("ts") or now_ts), "due_ts": now_ts + wait}
        self._start_proposals[umo] = (self._prune_proposals(umo) + [row])[-5:]
        try: loop = asyncio.get_running_loop()
        except RuntimeError: return
        if (old := self._proposal_tasks.get(umo)) is not None and not old.done(): old.cancel()
        self._proposal_tasks[umo] = loop.create_task(self._delayed_proposal_run(umo, wait))

    def cancel_proposal_tasks(self) -> list[asyncio.Task]:
        cancelled = [t for t in self._proposal_tasks.values() if t is not None and not t.done()]
        for t in cancelled: t.cancel()
        self._proposal_tasks.clear()
        return cancelled

    async def _delayed_proposal_run(self, umo: str, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
            waited = 0.0
            while umo in self._running and waited < 180.0:
                await asyncio.sleep(0.5); waited += 0.5
            if bool(self.cfg.get("recorder_enable", True)) and umo not in self._running and self.peek_proposals(umo):
                await self.run(umo, self._now(), force_proposal=True)
        except asyncio.CancelledError: return
        except Exception: logger.warning("[super_enhance/world] start_doing 延迟唤醒记录员出错", exc_info=True)
        finally:
            try:
                if asyncio.current_task() is self._proposal_tasks.get(umo): self._proposal_tasks.pop(umo, None)
            except Exception: pass

    # ---------- 配置、游标与消息拉取 ----------

    def _cfg_float(self, key: str, default: float) -> float:
        try: return float(self.cfg.get(key, default) or default)
        except Exception: return default

    @property
    def quiet_seconds(self) -> float: return self._cfg_float("recorder_quiet_seconds", 90.0)
    @property
    def provider_id(self) -> str: return str(self.cfg.get("llm_provider_id") or "").strip()
    @property
    def timeout(self) -> float: return self._cfg_float("world_llm_timeout", 120.0)

    def _bots(self) -> set[str]: return set(self.raw_log.enabled_bots())

    def _cursor_info(self, umo: str) -> tuple[float, str]:
        cur = self.world.cursor(umo)
        return float(cur["ts"]), str(cur["hash"])

    def _advance_cursor(self, umo: str, item: dict, fallback_ts: float = 0.0) -> None:
        ts = float(item.get("ts") or fallback_ts)
        self.world.set_cursor(umo, ts, _digest(item.get("text")))

    def unprocessed_from(self, now: datetime.datetime) -> str:
        days = [datetime.datetime.fromtimestamp(ts, now.tzinfo).date().isoformat() for umo in self.sessions() if self.pending(umo, now) and (ts := self._cursor_info(umo)[0])]
        return min(days) if days else ""

    def pending(self, umo: str, now: datetime.datetime) -> list[dict]:
        last_ts, last_hash = self._cursor_info(umo)
        first = now.date() - datetime.timedelta(days=1)
        if last_ts:
            try: first = max(min(first, datetime.datetime.fromtimestamp(last_ts, now.tzinfo).date()), now.date() - datetime.timedelta(days=RAW_BACK_DAYS))
            except Exception: pass
        out = []
        for i in range((now.date() - first).days, -1, -1):
            for item in self.raw_log.read_day((now.date() - datetime.timedelta(days=i)).isoformat()):
                if str(item.get("umo") or "") != str(umo) or item.get("skip_recorder"):
                    continue
                ts = float(item.get("ts") or 0)
                if ts < last_ts or (ts == last_ts and (not last_hash or _digest(item.get("text")) == last_hash)):
                    continue
                out.append(item)
        return out

    def ready(self, umo: str, now: datetime.datetime) -> bool:
        if umo in self._running: return False
        if self.due_proposals(umo): return True
        items = self.pending(umo, now)
        try: return bool(items) and (now.timestamp() - max(float(x.get("ts") or 0) for x in items)) >= self.quiet_seconds
        except Exception: return False

    def sessions(self) -> list[str]:
        out: list[str] = []
        for key in ("proactive_targets", "session_list"):
            for x in (self.cfg.get(key) if isinstance(self.cfg.get(key), list) else []):
                s = str(x or "").strip()
                if s and s not in out: out.append(s)
        return out

    # ---------- Prompt 拼装 ----------

    def _transcript(self, items: list[dict], umo: str) -> str:
        label = self.label(bot_of_umo(umo)) or bot_of_umo(umo)
        lines = []
        for item in items:
            if item.get("skip_recorder"):
                continue
            is_pro = str(item.get("src") or "") == "proactive"
            role = "assistant" if is_pro else str(item.get("role") or "")
            text = str(item.get("text") or "")
            if role == "assistant":
                who = label + ("（主动发的，只代表她自己的话）" if is_pro else "")
            else:
                who, text = "主人", strip_inline_system(text)
                if not text.strip(): continue
            lines.append(f"{item.get('date')} {item.get('time')} {who}：{text}")
        return "\n".join(lines)

    def _today_block(self, now: datetime.datetime, since: datetime.datetime | None = None) -> str:
        if self.things is not None: self.things.view(now)
        parts: list[str] = []
        if (sit := self.world.active_situation()):
            parts.append(f"- 【当前重大事态（生效中，{str(sit.get('since') or '')[5:16]} 起）】：{sit.get('summary')}（平息填 clear，进展填 set，持续填 keep）")
        for c in self.world.constraints(active_only=True, scene=str(self.cfg.get("world_home") or "").strip()):
            u_txt = f"，到期条件：{c['until']}" if c.get("until") else ""
            parts.append(f"- 生效中的约束 {c.get('id')}（{self.label(str(c.get('who'))) or c.get('who')}，{str(c.get('since') or c.get('created') or '')[5:16]} 起{u_txt}）：{c.get('text')}")
        for it in self.world.intentions():
            tags = [str(it.get("who"))] + (["和主人一起"] if "master" in (it.get("with") or []) else [])
            when = " ".join(x for x in (str(it.get("date") or "")[5:], str(it.get("window") or "")) if x)
            if when: tags.append(when)
            if it.get("now_at"): tags.append(f"{timeutil.day_hm(it.get('now_at'))} 答应现在就去")
            elif it.get("now"): tags.append("答应现在就去")
            why = why_text(it)
            parts.append(f"- 打算 {it.get('id')}（{'，'.join(tags)}）：{it.get('text')}{f'（起因：{why}）' if why else ''}")
        for book, fmt in (
            (self.trainings, lambda t: f"- 在练的事 #{t.get('id')}（{t.get('bot')}）：{t.get('what')}（在练它时 training 填 #{t.get('id')}）"),
            (self.promises, lambda p: f"- 还没做的约定 #{p.get('id')}：{p.get('date')} {p.get('time') or ''} {p.get('what')}"),
        ):
            if book is not None:
                try: parts.extend(fmt(x) for x in book.items() if str(x.get("status")) == "open")
                except Exception: pass

        flat = now.replace(tzinfo=None)
        old_cutoff = (since.replace(tzinfo=None) if since is not None else flat) - datetime.timedelta(hours=3)
        day0, horizon = flat.replace(hour=0, minute=0, second=0, microsecond=0), flat + datetime.timedelta(hours=PLANNED_HOURS)
        bots = list(self.raw_log.enabled_bots())
        cur_ids = {b: str((self.world.current(b, flat) or {}).get("id") or "") for b in bots}
        lines: list[tuple[datetime.datetime, str]] = []
        for who in bots + ["master"]:
            name = "主人" if who == "master" else (self.label(who) or who)
            for day in (day0.date(), day0.date() + datetime.timedelta(days=1)):
                for item in self.world.entries(day.isoformat(), who):
                    start = parse_time(item.get("start"))
                    if start is None or start < day0 or start > horizon: continue
                    end = parse_time(item.get("end")) if item.get("end") else None
                    is_cur = who != "master" and str(item.get("id")) == cur_ids.get(who)
                    is_old = (not is_cur) and start <= flat and end is not None and end <= old_cutoff
                    if is_old and item.get("idle") and not item.get("asked"): continue
                    hm = timeutil.span_text(item.get("start"), item.get("end"), date_prefix=not is_old, ongoing="")
                    flags = [lbl for cond, lbl in ((is_cur, "正在做"), (start > flat, "还没到"), (item.get("idle"), "闲着"), (is_sleep(item), "睡觉"), (item.get("asked"), "主人让做的")) if cond]
                    partners = [self.label(x) or x for x in (item.get("with") or []) if x in bots and x != who] + (["主人"] if "master" in (item.get("with") or []) else [])
                    if partners: flags.append("和" + "、".join(partners) + "一起")
                    flag_s = ("（" + "、".join(flags) + "）") if flags else ""
                    body = event_text_at(item, flat)
                    lines.append((start, f"- {item.get('id')} {hm} {name}{flag_s}：{body[:75] + '…' if (is_old and len(body) > 76) else body}"))
        if lines:
            lines.sort(key=lambda x: x[0])
            parts.append("- 今天的简略世界线（从早到晚；标「还没到」的是还没发生的）：")
            parts.extend(t for _, t in lines)
        return "今天到目前为止（供你对照，别重复记）：\n" + ("\n".join(parts) if parts else "（空）")

    def _things_block(self, now: datetime.datetime) -> str:
        parts, flat = [], now.replace(tzinfo=None)
        if self.things is not None:
            shelf = self.things.here(self.things.view(flat), flat)
            parts.append("家里的吃的（按第 7 条记）：\n" + self.things.food_list(flat, shelf, self.label))
            parts.append("家里的东西（吃的以外，按第 8 条记）：\n" + self.things.item_list(flat, shelf, self.label))
            pending_lines = []
            try:
                for row in self.things.future(flat):
                    made, step = row.get("made") or {}, row.get("step") or {}
                    nm = str(step.get("name") or "").strip()
                    if not made.get("going") or not nm: continue
                    ks = f"〔{step['kind']}〕" if str(step.get("kind") or "").strip() else ""
                    amt = str(step.get("amount") or step.get("left") or "").strip()
                    at_s = str(row.get("at") or made.get("end") or "")
                    hhmm = at_s[11:16] if len(at_s) >= 16 else (at_s or "本段结束时")
                    who_nm = self.label(made.get("who") or "") if made.get("who") else ""
                    pending_lines.append(f"- {row.get('id') or ''} {nm}{ks}{f'｜{amt}' if amt else ''}（{who_nm} {made.get('entry') or ''} 进行中，预计 {hhmm} 入库）")
            except Exception:
                logger.debug("[super_enhance/things] 拼进行中待入库清单失败", exc_info=True)
            if pending_lines:
                parts.append("世界线进行中即将自动入库的（勿重复新建）：\n" + "\n".join(pending_lines))
        if self.money is not None and str(self.cfg.get("world_home") or "").strip() == "海边小镇":
            try: parts.append(self.money.recorder_block(flat, self.world))
            except Exception: logger.warning("[super_enhance/money] 记录员拼账面失败", exc_info=True)
        return "\n\n".join(parts)

    def build_system_prompt(self) -> str:
        home = str(self.cfg.get("world_home") or "")
        nlines = [x.strip().lstrip("-• ").strip() for x in str(self.cfg.get("chat_world_notes") or self.cfg.get("world_notes") or "").splitlines() if x.strip() and "写地点从这里挑" not in x]
        return localize(RECORDER_SYSTEM_TEMPLATE.format(
            base_system=SYSTEM_PROMPT, kinds=" / ".join(KINDS), steps=" / ".join(STEPS), keeps=" / ".join(KEEPS),
            spots=" / ".join(spots_for(home)), world_notes=("\n故事固定事实（不要冲突）：\n" + "\n".join("- " + x for x in nlines)) if nlines else "",
            lifecycle_rules=LIFECYCLE_RULES.strip(), recorder_note=RECORDER_NOTE,
        ), home)

    def build_prompt(self, umo: str, items: list[dict], now: datetime.datetime, proposals: list[dict] | None = None) -> str:
        labels = "、".join(f"{b}={self.label(b) or b}" for b in self.raw_log.enabled_bots())
        bot = bot_of_umo(umo)
        lbl = self.label(bot) or bot
        interaction = self.companionship.safe("render", bot, now, recorder=True, default="") if self.companionship is not None else ""
        previous = self.companionship.safe("reply_context", umo, items, now, default=[]) if self.companionship is not None else []
        transcript = self._transcript(items, umo) if items else "（本批暂无新增聊天消息，请直接裁定下方提议）"
        if previous:
            transcript = "此前实际发出的两句话（仅作理解上下文，不重复入账）：\n" + self._transcript(previous, umo) + "\n\n本批待记录消息：\n" + transcript
        if proposals:
            plines = ["【待裁定 start_doing 提议（尚未写入世界线）】：1) 正在做或约15分钟内已排好同一件事则忽略（或记打算填 same_as）；2) 主人不同意/改口/叫停则忽略；3) 确需此刻动身则记 intentions(now:true, since=提议时刻)，绝不写 entries（若已通过 decisions resolved 回应则不重复建）。"]
            for p in proposals:
                ws = ["主人" if x == "master" else (self.label(x) or x) for x in (p.get("with") or [])]
                at_s = str(p.get("at") or "")
                bits = [f"{at_s[11:16] or at_s} {self.label(p.get('bot')) or p.get('bot') or ''}提议立刻去做：{p.get('what') or ''}"] + ([f"since={at_s}"] if at_s else []) + ([f"地点={p['place']}"] if p.get("place") else []) + ([f"同行={'、'.join(ws)}"] if ws else [])
                plines.append("- " + "，".join(bits))
            transcript += "\n\n" + "\n".join(plines)
        stamps = [float(x["ts"]) for x in (items or []) if isinstance(x, dict) and x.get("ts") is not None]
        since = datetime.datetime.fromtimestamp(min(stamps), self.tz).replace(tzinfo=None) if stamps else (now - datetime.timedelta(minutes=30)).replace(tzinfo=None)
        return localize(RECORDER_TEMPLATE.format(
            now=fmt_time(now), where=f"{lbl}和主人的私聊（会话 {umo}）：主人话里的「你」就是{lbl}，「我」是主人自己",
            labels=labels or "（未配置）", transcript=transcript,
            today_block=self._today_block(now, since=since), things_block=self._things_block(now), interaction=interaction,
        ), str(self.cfg.get("world_home") or ""))

    # ---------- 执行、批量调度与约束复核 ----------

    async def run(self, umo: str, now: datetime.datetime | None = None, *, force_proposal: bool = False) -> bool:
        moment, has_due = now or self._now(), bool(self.due_proposals(umo))
        items = self.pending(umo, moment)
        proposals = self.peek_proposals(umo) if (force_proposal or has_due or items) else []
        if not items and not ((force_proposal or has_due) and proposals): return False
        if items and not proposals and all(str(x.get("src") or "") == "proactive" for x in items):
            if self.companionship is not None:
                for item in items: self.companionship.safe("observe_message", item)
            self._advance_cursor(umo, items[-1])
            return False
        items = items[:max(10, min(int(self._cfg_float("recorder_batch", 60.0)), 200))]
        if llm.resolve_provider(self.context, self.provider_id) is None:
            self.world.note_error("recorder", "没有可用的模型"); return False
        self._running.add(umo)
        prop_ids = {str(p.get("pid") or "") for p in proposals if p.get("pid")}
        try:
            text, _ = await llm.text_chat(
                self.context, self.build_prompt(umo, items, moment, proposals=proposals),
                provider_id=self.provider_id, timeout=self.timeout, session_id="super_enhance_recorder",
                system_prompt=self.build_system_prompt(), attempts=2,
                log_label="记录员(含start_doing裁定)" if proposals else "记录员",
            )
            if (data := llm.extract_json(text)) is None:
                self.world.note_error("recorder", "返回内容不是 JSON"); return False
            with fact_batch(self):
                self.apply(umo, data, moment, items)
                if items: self._advance_cursor(umo, items[-1], moment.timestamp())
            self.consume_proposals(umo, prop_ids)
            self.world.clear_error("recorder")
            logger.info("[super_enhance/world] 记录员处理了 %d 条%s（%s）", len(items), f" + 裁定 {len(proposals)} 条提议" if proposals else "", umo)
            return True
        except Exception as e:
            logger.error("[super_enhance/world] 记录员失败：%s", e)
            self.world.note_error("recorder", f"{type(e).__name__}: {e}")
            return False
        finally:
            self._running.discard(umo)

    async def run_all(self, now: datetime.datetime | None = None) -> int:
        moment, count = now or self._now(), 0
        for _ in range(3):
            did = 0
            for umo in self.sessions():
                if self.ready(umo, moment) and await self.run(umo, moment, force_proposal=bool(self.due_proposals(umo))):
                    count += 1; did += 1
            if not did: break
        return count

    def skip_pending(self, now: datetime.datetime | None = None) -> int:
        moment, moved = now or self._now(), 0
        for umo in self.sessions():
            if umo not in self._running and (items := self.pending(umo, moment)):
                self._advance_cursor(umo, items[-1]); moved += 1
        return moved

    async def review_constraints(self, now: datetime.datetime | None = None) -> list:
        moment = now or self._now()
        active = self.world.constraints(active_only=True, scene=str(self.cfg.get("world_home") or "").strip())
        if not active: return []
        if llm.resolve_provider(self.context, self.provider_id) is None:
            raise RuntimeError("没有可用的模型")
        flat = moment.replace(tzinfo=None)
        rows = [
            f"- {c.get('id')}（{self.label(str(c.get('who'))) or c.get('who')}，"
            f"{str(c.get('since') or c.get('created') or '')[5:16]} 起"
            + (f"，到期条件：{c['until']}" if c.get("until") else "")
            + (f"，到 {c['until_time']} 为止" if c.get("until_time") else "")
            + f"）：{c.get('text')}"
            for c in active
        ]
        events = [
            f"- {str(it.get('start'))[5:16]} {'主人' if it.get('who') == 'master' else (self.label(str(it.get('who') or '')) or it.get('who'))} {it.get('place') or ''}：{clean_text(it.get('doing') or it.get('public') or it.get('place'), 90)}"
            for back in (1, 0) for it in self.world.entries((flat.date() - datetime.timedelta(days=back)).isoformat())
            if (st := parse_time(it.get("start"))) is not None and st <= flat
        ]
        text, _ = await llm.text_chat(
            self.context, REVIEW_TEMPLATE.format(now=fmt_time(flat), constraints="\n".join(rows), events="\n".join(events[-REVIEW_MAX_EVENTS:]) or "（没有记录）"),
            provider_id=self.provider_id, timeout=self.timeout, session_id="super_enhance_constraint_review",
            system_prompt=SYSTEM_PROMPT, attempts=1, log_label="约束复核",
        )
        data = llm.extract_json(text)
        if not isinstance(data, dict): raise RuntimeError("返回内容不是 JSON")
        ids, lifted = {str(x.get("id")) for x in active}, []
        for raw in (x for x in (data.get("lift") or []) if isinstance(x, dict)):
            cid = str(raw.get("id") or "").strip()
            if cid in ids and cid not in lifted and self.world.lift_constraint(cid, why=f"复核解除：{clean_text(raw.get('reason'), 60)}"):
                lifted.append(cid)
        return lifted

    # ---------- 统一撤排 / 切段 / 重叠 / 同伴原语 ----------

    def training_id(self, value, bot: str = "") -> str:
        text = str(value or "").strip().lstrip("#＃").strip()
        if not text or self.trainings is None: return ""
        open_items = [x for x in self.trainings.items() if str(x.get("status")) == "open" and (not bot or str(x.get("bot")) == str(bot))]
        if text.isdigit():
            return text if any(str(x.get("id")) == text for x in open_items) else ""
        key = re.sub(r"[\s，。,.!！?？、：:「」（）()]+", "", text)
        for item in open_items:
            what = re.sub(r"[\s，。,.!！?？、：:「」（）()]+", "", str(item.get("what") or ""))
            if what and (what in key or key in what): return str(item.get("id"))
        return ""

    def _touch(self, who: str, moment: datetime.datetime | None) -> None:
        if moment is not None and who in self._bots():
            old = self.batch.touched.get(who)
            self.batch.touched[who] = moment if old is None else min(old, moment)

    def _prune_steps(
        self, who: str, since: datetime.datetime, *, until: datetime.datetime | None = None,
        predicate=None, keep_ids: set[str] | None = None, days: list[str] | None = None,
        skip_sleep_before: datetime.datetime | None = None,
    ) -> list[dict]:
        """原语 1：基于 world.prune_planned 撤掉 who 在 [since, until) 内的 step 活动段。"""
        keep = self.batch.fresh | self.batch.mentioned | set(keep_ids or ())
        target_days = days or _day_span(since, since + datetime.timedelta(days=1), until)

        def _pred(e: dict) -> bool:
            st = parse_time(e.get("start"))
            if is_event(e) or st is None or (until is not None and st >= until): return False
            if skip_sleep_before is not None and is_sleep(e) and st <= skip_sleep_before: return False
            return True if predicate is None else bool(predicate(e))

        return self.world.prune_planned(who, since, predicate=_pred, keep_ids=keep, days=target_days, sources=("step",))

    def _cut_or_drop(self, day: str, item: dict, cut_at: datetime.datetime, *, reason: str = "", force_sleep: bool = False, flat_now: datetime.datetime | None = None) -> str:
        """原语 2：单段撤除（未开始）或截断（进行中），返回 'dropped' / 'cut' / ''。"""
        iid, who = str(item.get("id") or ""), str(item.get("who") or "")
        st, en = parse_time(item.get("start")), parse_time(item.get("end")) if item.get("end") else None
        if not iid or st is None or (en is not None and en <= cut_at) or (is_sleep(item) and st <= (flat_now or cut_at) and not force_sleep):
            return ""
        if st >= cut_at:
            self.world.delete_entry(day, iid); return "dropped"
        self.world.update(day, iid, end=fmt_time(cut_at), stopped=True, intent="", stop_why=clean_text(reason, 80))
        self.world._fire_drop(who, {iid})
        return "cut"

    def _cut_matching_steps(self, days: list[str], cut_at: datetime.datetime, pred, *, reason: str = "", flat_now: datetime.datetime | None = None, touch: bool = False) -> None:
        bots = self._bots()
        for day in days:
            for item in self.world.entries(day):
                owner = str(item.get("who") or "")
                if owner in bots and str(item.get("source") or "") == "step" and not is_event(item) and pred(item):
                    if self._cut_or_drop(day, item, cut_at, reason=reason, flat_now=flat_now) and touch:
                        self._touch(owner, max(parse_time(item.get("start")) or cut_at, cut_at))

    def _find_overlap(
        self, who: str, start: datetime.datetime, end: datetime.datetime | None, *,
        with_who: str = "", exclude_with: str = "", include_steps: bool = False,
        near: bool = False, place: str = "", tool: str = "", back_day: bool = False,
    ) -> dict | None:
        """原语 3：统一跨日重叠段查找。"""
        stop = end or (start + datetime.timedelta(minutes=1))
        for day in _day_span(start - datetime.timedelta(days=1) if back_day else start, start, stop):
            for item in self.world.entries(day, who):
                if is_event(item) or (tool and item.get("tool") != tool) or (not include_steps and not tool and str(item.get("source") or "") == "step"):
                    continue
                wl = item.get("with") or []
                if (with_who and with_who not in wl) or (exclude_with and exclude_with in wl): continue
                s0, s1 = parse_time(item.get("start")), parse_time(item.get("end")) if item.get("end") else None
                if not _overlaps(s0, s1, start, end if tool else stop): continue
                if near and abs((s0 - start).total_seconds()) > PAIR_NEAR_MINUTES * 60 and not (place and same_place(place, item.get("place"))): continue
                return item
        return None

    def _strip_partner(self, day: str, item: dict, gone: list[str] | set[str], *, note: str = "", clean_doing: bool = False) -> None:
        """原语 4：从段里移除同伴并按需更新 doing。"""
        gone_set, doing = set(gone), str(item.get("doing") or "")
        if clean_doing:
            for other in gone_set:
                doing = re.sub(r"(和|跟|与|同)%s(一起|一道|一块儿?)?[，,、]?" % re.escape(self.label(other) or other), "", doing)
            doing = doing.strip("，, ") or str(item.get("doing") or "")
        if note and note not in doing: doing += note
        self.world.update(day, str(item.get("id")), doing=doing, **{"with": [x for x in (item.get("with") or []) if x not in gone_set]})

    def _drop_partner_overlap(self, other: str, who: str, start: datetime.datetime, end: datetime.datetime | None, *, stopped_only: bool = False) -> None:
        name, stop = self.label(who) or who, end or (start + datetime.timedelta(minutes=1))
        for day in _day_span(start, stop):
            for item in self.world.entries(day, other):
                if is_event(item) or who not in (item.get("with") or []): continue
                if stopped_only and (str(item.get("source") or "") != "step" or not item.get("stopped")): continue
                if not stopped_only and str(item.get("source") or "") not in ("step", "chat"): continue
                s0, s1 = parse_time(item.get("start")), parse_time(item.get("end")) if item.get("end") else None
                if _overlaps(s0, s1, start, stop):
                    self._strip_partner(day, item, {who}, note="" if stopped_only else (f"（{name}中途走了）" if s0 < start else f"（{name}不来了）"))

    # ---------- 落库主流程 ----------

    def apply(self, umo: str, data: dict, now: datetime.datetime, items=None) -> None:
        with fact_batch(self):
            self._apply(umo, data, now, items)

    def _merge_decision_plans(self, data: dict, extra_raws: list, now: datetime.datetime) -> dict:
        plans = []
        for d in (x for x in extra_raws if isinstance(x, dict)):
            if d.get("who") and d.get("text"): plans.append(d)
            elif (who := str(d.get("bot") or "").strip()) and (ch := clean_text(d.get("choice") or d.get("quote") or "", 160)):
                q = clean_text(d.get("question"), 80)
                plans.append({"who": who, "text": ch, "why": f"主人拍板[{d.get('id') or ''}]：{q} → {ch}" if q else f"主人拍板[{d.get('id') or ''}]", "date": str(d.get("plan_date") or "").strip(), "window": str(d.get("plan_window") or "").strip(), "with": ["master"] if d.get("with_master") else [], "now": bool(d.get("now")), "since": fmt_time(now) if d.get("now") else "", "_decision_id": str(d.get("id") or "")})
        if not plans: return data
        merged = list(data.get("intentions") or [])
        for p in plans:
            dup = next((i for i, oi in enumerate(merged) if isinstance(oi, dict) and str(oi.get("who") or "") == str(p.get("who") or "") and ((bool(p.get("now")) and bool(oi.get("now"))) or (str(oi.get("date") or "") == str(p.get("date") or "") and str(oi.get("window") or "") == str(p.get("window") or "")))), None)
            if dup is not None: merged[dup] = dict(merged[dup], _decision_id=p.get("_decision_id"))
            else: merged.append(p)
        return dict(data, intentions=merged)

    def _apply(self, umo: str, data: dict, now: datetime.datetime, items=None) -> None:
        batch, flat_now, bots = list(items or []), now.replace(tzinfo=None), self._bots()
        state = self.batch = RecorderBatch()
        with self.world.day_transaction():
            if self.companionship is not None:
                extra = self.companionship.safe("apply_record", umo, _extract_companionship(data), batch, now, default=[]) or []
                cancelled = self.companionship.safe("pop_cancelled_decisions", default=[]) or []
                if cancelled: self._cancel_decision_preplans(cancelled, now, bots)
                if extra: data = self._merge_decision_plans(data, extra, now)
            self._prescan_same_as(data.get("entries") or [], bots, flat_now)
            state.free_at = self._apply_stale(data.get("stale") or [], now)
            self._apply_entries(data.get("entries") or [], umo, now, bots, state.free_at, flat_now)
            if batch and not any(str(x.get("role") or "") == "user" for x in batch):
                data = dict(data, constraints=[], intentions=[])
            self._apply_constraints(data, umo, now, batch)
            self._apply_situation(data, now, batch)
            self._apply_intentions(data, umo, now, bots, flat_now, batch)
            for who, since in sorted(state.touched.items()):
                self._redo_after(who, since, now)
            self._unpair(now)
        self._apply_side_books(data, now, umo)
        self._apply_things(data.get("things") or [], umo, batch, now)
        self._apply_things(data.get("items") or [], umo, batch, now, cat=CAT_ITEM)
        self._apply_money(data.get("money") or [], umo, batch, now)

    # ---------- 条目 / 事态 / 约束 ----------

    def _apply_entries(self, raws, umo: str, now: datetime.datetime, bots: set[str], free_at: dict, flat_now: datetime.datetime) -> None:
        records = []
        for raw in (x for x in raws if isinstance(x, dict)):
            who = str(raw.get("who") or "").strip()
            start = norm_time(raw.get("start"), now.date().isoformat(), fallback=fmt_time(now))
            st_dt = parse_time(start)
            if not who or not st_dt or st_dt > flat_now + datetime.timedelta(minutes=5): continue
            kind = "event" if str(raw.get("kind") or "") == "event" else "activity"
            end = "" if kind == "event" else norm_time(raw.get("end"), start[:10])
            en_dt = parse_time(end) if end else None
            if en_dt is not None and en_dt <= st_dt: end, en_dt = "", None
            ready = free_at.get(who)
            if kind == "activity" and ready is not None and flat_now - datetime.timedelta(minutes=FREE_SHIFT_MINUTES) <= st_dt < ready:
                shift = ready - st_dt; start, st_dt = fmt_time(ready), ready
                if en_dt is not None: en_dt += shift; end = fmt_time(en_dt)
            if kind == "activity" and who != "master" and self._find_overlap(who, st_dt, en_dt, tool="start_doing", back_day=True) is not None: continue

            stove = str(raw.get("stove") or "").strip().lower()
            outfit = clean_text(raw.get("outfit"), 100) if str(raw.get("outfit") or "").strip() else ""
            seen = list(dict.fromkeys([x for x in ([who] + [str(x) for x in (raw.get("with") or [])] + [str(x) for x in (raw.get("seen_by") or [])] + [bot_of_umo(umo)]) if x]))
            entry: dict[str, Any] = {
                "who": who, "kind": kind, "start": start, "end": end, "with": raw.get("with") or [],
                "training": self.training_id(raw.get("training"), who), "seen_by": seen,
                "source": "chat", "src_umo": umo, "src_quote": raw.get("quote"), "created": fmt_time(now),
                "stove": stove if kind == "activity" and stove in _VALID_STOVES else "",
                "asked": bool(raw.get("asked")) and kind == "activity" and who != "master",
                **{k: raw.get(k) for k in ("place", "at_home", "doing", "public")},
                **({"outfit": outfit} if outfit else {}),
                **{f: True for f, act_only in (("lamp", True), ("kerosene", False), ("water", True)) if (not act_only or kind == "activity") and _as_bool(raw.get(f))},
            }
            moved = self._take_planned(raw.get("same_as"), who, start, end, flat_now) if kind == "activity" else None
            if moved:
                entry.update(moved)
                if outfit: entry["outfit"] = outfit
            target_day = str(entry.get("start") or start)[:10]
            prev_master = self._last_master_entry(flat_now) if who == "master" else None
            record = self.world.add_entry(target_day, entry)
            if record is None:
                mf = (moved or {}).get("moved_from")
                if isinstance(mf, dict) and isinstance(mf.get("entry"), dict) and mf.get("date"):
                    self.world.add_entry(str(mf["date"]), copy.deepcopy(mf["entry"]))
                continue

            self.batch.written.append(record)
            if kind == "event" and outfit and who in bots:
                if (cur := self.world.current(who, parse_time(start) or flat_now)) and cur.get("id"):
                    self.world.update(str(cur.get("start") or "")[:10] or target_day, str(cur["id"]), outfit=outfit)
            if moved and fit_steps(record):
                self.world.update(str(record.get("start"))[:10], str(record.get("id")), steps=record.get("steps"), step_minutes=record.get("step_minutes"))
            if who == "master":
                at_m, stop_m = parse_time(record.get("start")), parse_time(record.get("end")) if record.get("end") else None
                if kind == "activity" and at_m and isinstance(prev_master, dict) and not is_event(prev_master) and not is_sleep(prev_master) and not prev_master.get("end"):
                    pm_s = parse_time(prev_master.get("start"))
                    if pm_s is not None and pm_s < at_m and prev_master.get("id") and str(prev_master.get("id")) != str(record.get("id")):
                        self.world.update(str(prev_master.get("start"))[:10], str(prev_master["id"]), end=fmt_time(at_m))
                if at_m and (stop_m is None or stop_m > flat_now - datetime.timedelta(minutes=FREE_SHIFT_MINUTES)) and self._master_location_shifted(prev_master, record):
                    since_m = max(at_m, flat_now)
                    days_m = _day_span(since_m, flat_now, flat_now + datetime.timedelta(days=1))
                    self._prune_steps("master", since_m, days=days_m, predicate=lambda e: (parse_time(e.get("start")) or flat_now) > flat_now and not is_sleep(e))
                    for b in sorted(bots): self._prune_steps(b, since_m, days=days_m, predicate=lambda e: (parse_time(e.get("start")) or flat_now) > flat_now and not is_sleep(e))
            if kind == "activity" and who in bots:
                records.append(record)
                stop = parse_time(record.get("end")) if record.get("end") else None
                if moved: self._finish_same_as_move(record, moved, raws, umo, now, bots, flat_now)
                elif stop is None or stop > flat_now - datetime.timedelta(minutes=FREE_SHIFT_MINUTES): self._touch(who, parse_time(record.get("start")))
        self._pair_up(records, umo, now)

    def _apply_situation(self, data: dict, now: datetime.datetime, batch: list) -> None:
        raw = data.get("situation")
        if not isinstance(raw, dict): return
        act, summary = str(raw.get("action") or "").strip().lower(), clean_text(raw.get("summary"), 200)
        if act in ("set", "open", "start", "update", "active"):
            if summary and ((not batch) or any(str(x.get("role") or "") == "user" for x in batch) or self.world.active_situation()):
                self.world.set_situation(summary, source="recorder", now=now)
        elif act in ("clear", "end", "done", "close", "off", "lift", "resolve") and self.world.active_situation():
            self.world.clear_situation(reason=summary, now=now)

    def _apply_constraints(self, data: dict, umo: str, now: datetime.datetime, batch: list) -> None:
        changed, bots, flat = False, self._bots(), now.replace(tzinfo=None, second=0, microsecond=0)
        home_scene, base_day = str(self.cfg.get("world_home") or "").strip(), (batch[0].get("date") if batch else now.date().isoformat())
        for raw in (x for x in (data.get("constraints") or []) if isinstance(x, dict)):
            who, text = str(raw.get("who") or "").strip(), clean_text(raw.get("text"), 240)
            if not who or not text: continue
            existed = self.world.same_constraint(who, text)
            if existed is not None:
                nu, nut = clean_text(raw.get("until"), 80) or existed.get("until") or "", str(raw.get("until_time") or "").strip() or existed.get("until_time") or ""
                if (nu, nut) != (existed.get("until") or "", existed.get("until_time") or ""):
                    self.world.update_constraint(str(existed["id"]), {"until": nu, "until_time": nut})
                    changed = changed or who in bots
                continue
            if self.world.add_constraint({
                "who": who, "text": text, "public": raw.get("public"), "scene": home_scene,
                "until": raw.get("until"), "until_time": raw.get("until_time"),
                "since": norm_time(raw.get("since"), base_day, fallback=fmt_time(now)) or fmt_time(now),
                "source": "chat", "src_umo": umo,
            }):
                changed = changed or who in bots
        rules = {str(x.get("id")): x for x in self.world.constraints(active_only=False)} if data.get("lift_constraints") else {}
        for cid_s in (str(cid or "").strip() for cid in (data.get("lift_constraints") or [])):
            if cid_s and self.world.lift_constraint(cid_s, why="对话里解除"):
                changed = changed or str((rules.get(cid_s) or {}).get("who") or "") in bots
        if changed:
            for bot in bots: self._touch(bot, flat)

    # ---------- 打算、腾地方、即时出发与同伴干预 ----------

    def _apply_intentions(self, data: dict, umo: str, now: datetime.datetime, bots: set[str], flat_now: datetime.datetime, batch=None) -> None:
        existing_map = {str(x.get("id")): x for x in self.world.intentions()}
        has_master, today_str = any(str(x.get("role") or "") == "user" for x in (batch or [])), flat_now.date().isoformat()
        for tok in (str(t or "").strip() for t in (data.get("drop_intentions") or [])):
            if not re.match(r"^i\d+$", tok): continue
            old = existing_map.get(tok) or {}
            expired = bool(str(old.get("date") or "")[:10] and str(old.get("date") or "")[:10] < today_str)
            if not has_master and not expired:
                prot = bool(old.get("decision_id")) or (self.companionship is not None and self.companionship.safe("is_protected_intent", tok, default=False))
                if prot or "master" in (old.get("with") or []): continue
            self.world.drop_intention(tok)

        known = {str(x.get("id")) for x in self.world.intentions()}
        active_ids, heard = set(known), bot_of_umo(umo)

        def save_int(who: str, text: str, raw: dict, together: list[str], now_at: str = "") -> dict | None:
            rec = self.world.set_intention({
                "who": who, "text": text, "why": raw.get("why") or "", "date": raw.get("date") or "",
                "window": str(raw.get("window") or "").strip(), "with": together,
                "now": bool(now_at), "decision_id": str(raw.get("_decision_id") or ""),
            })
            if rec and rec.get("id"):
                extra = {k: v for k, v in (("now_at", now_at), ("heard_by", [heard] if who == "master" and heard else None)) if v}
                if extra: rec = self.world.update_intention(str(rec["id"]), extra) or rec
                active_ids.add(str(rec["id"]))
            if self.companionship is not None: self.companionship.safe("bind_plan", raw, rec)
            return rec

        def bind_cov(who: str, text: str, raw: dict, together: list[str], cov_day: str, cov_entry: dict) -> None:
            cid = str(cov_entry.get("intent") or "").strip()
            if cid and cid in active_ids: return
            rec = save_int(who, text, raw, together)
            if rec and rec.get("id"): self.world.update(cov_day, str(cov_entry.get("id")), intent=str(rec["id"]))

        for raw in (x for x in (data.get("intentions") or []) if isinstance(x, dict)):
            who, text = str(raw.get("who") or "").strip(), str(raw.get("text") or "").strip()
            if not who or not text: continue
            together = [str(x) for x in (raw.get("with") or []) if str(x) == "master"]
            same_as = str(raw.get("same_as") or "").strip()
            covered = (self.batch.moved_map.get((who, same_as)) or self._movable_step_ref(same_as, who, flat_now)) if (same_as and who in bots) else None
            same_as_invalid = bool(same_as and who in bots and covered is None)
            if covered is not None:
                bind_cov(who, text, raw, together, covered[0], covered[1]); continue

            now_at, deferred_cur = "", None
            if bool(raw.get("now")) and who in bots and not same_as_invalid:
                m = parse_time(norm_time(raw.get("since"), today_str, fallback=fmt_time(now)))
                at_dt = min(m, flat_now) if m is not None else flat_now
                now_at = fmt_time(at_dt)
                cur = self.world.current(who, at_dt)
                if cur and not is_event(cur) and not cur.get("idle") and not is_sleep(cur) and str(cur.get("source") or "") == "step" and str(cur.get("id")) not in self.batch.mentioned:
                    matched, tail = self._match_current_step(str(cur.get("doing") or ""), text)
                    if matched:
                        if not tail:
                            bind_cov(who, text, raw, together, str(cur.get("start") or "")[:10] or today_str, cur); continue
                        text = tail
                        if (ce := parse_time(cur.get("end"))) is not None and ce > at_dt:
                            now_at, deferred_cur = fmt_time(ce), ce

            rec = save_int(who, text, raw, together, now_at=now_at)
            if rec and str(rec.get("id")) not in known and who != "master" and not same_as_invalid:
                if deferred_cur is not None: self._touch(who, deferred_cur)
                elif now_at: self._go_now(dict(rec, now_at=now_at), now, same_as=same_as)
                else: self._make_room(rec, now)

    @classmethod
    def _match_current_step(cls, cur_doing: str, intent_text: str) -> tuple[bool, str]:
        cs, ins = str(cur_doing or "").strip(), str(intent_text or "").strip()
        if not cs or not ins: return False, ""
        head, tail = ins, ""
        if (m := _CUR_FOLLOW_RE.search(ins)):
            ch, ct = ins[:m.start()].strip(" ，,、；;。"), ins[m.end():].strip(" ，,、；;。")
            if len(ch) >= 4 and len(ct) >= 3: head, tail = ch, ct
        bigrams = lambda s: {c[i:i + 2] for i in range(len(c) - 1)} if len(c := "".join(ch for ch in re.sub(r"[\s\W\d_]+", "", s) if ch not in _CUR_STEP_NOISE)) >= 2 else set()
        bc, bh = bigrams(cs), bigrams(head)
        inter = bc & bh
        return (True, tail) if bc and bh and len(inter) >= 3 and len(inter) / max(1, min(len(bc), len(bh))) >= 0.45 else (False, "")

    def _make_room(self, intention: dict, now: datetime.datetime) -> None:
        sched = parse_time(str(intention.get("date") or "") + " 00:00")
        span = window_span(intention.get("window"), now.replace(year=sched.year, month=sched.month, day=sched.day) if sched else now)
        if span is None: return
        flat = now.replace(tzinfo=None)
        lo, hi = max(span[0], flat), span[1]
        if hi <= lo or hi - lo > datetime.timedelta(hours=MAKE_ROOM_HOURS): return
        who, iid = str(intention.get("who") or ""), str(intention.get("id") or "")
        self._cut_matching_steps(
            _day_span(lo, hi), lo,
            lambda e: str(e.get("intent") or "") != iid and (str(e.get("who") or "") == who or who in (e.get("with") or [])) and _overlaps(parse_time(e.get("start")), parse_time(e.get("end")) if e.get("end") else None, lo, hi),
            reason=f"到了说好去做的事：{clean_text(intention.get('text'), 30)}", flat_now=flat,
        )

    def _cancel_decision_preplans(self, cancelled_decs: list[dict], now: datetime.datetime, bots: set[str]) -> None:
        flat = now.replace(tzinfo=None)
        for cd in (x for x in cancelled_decs if isinstance(x, dict)):
            cut_at = min(parse_time(cd.get("since") or cd.get("closed_at")) or flat, flat)
            reason = f"主人取消：{clean_text(cd.get('choice') or '不做了', 32)}"
            bd, bid = str(cd.get("bound_date") or "").strip(), str(cd.get("bound_entry_id") or "").strip()
            if bd and bid and (item := self.world.find(bid, date_text=bd)) and str(item.get("source") or "") == "step" and not is_event(item) and not is_sleep(item):
                if self._cut_or_drop(bd, item, cut_at, reason=reason, flat_now=flat):
                    self._touch(str(item.get("who") or ""), max(parse_time(item.get("start")) or cut_at, cut_at))
            if str(cd.get("topic") or "").strip().lower() == "meal":
                self._cut_matching_steps(
                    [cut_at.date().isoformat()], cut_at,
                    lambda e: not is_sleep(e) and (bool(e.get("meal")) or bool(_MEAL_PREPLAN_RE.search(str(e.get("doing") or "")))),
                    reason=reason, flat_now=flat, touch=True,
                )

    def _go_now(self, intention: dict, now: datetime.datetime, same_as: str = "") -> None:
        who, flat = str(intention.get("who") or ""), now.replace(tzinfo=None)
        if (sa := str(same_as or intention.get("same_as") or "").strip()) and (cov := self._movable_step_ref(sa, who, flat)):
            if intention.get("id") and not cov[1].get("intent"):
                self.world.update(cov[0], str(cov[1].get("id")), intent=str(intention["id"]))
            return
        at = parse_time(intention.get("now_at")) or flat
        if self.world.sleep_at(who, at) is not None: return
        cur = self.world.current(who, at)
        if cur and not is_event(cur) and str(cur.get("source") or "") == "step" and str(cur.get("id")) not in self.batch.mentioned:
            self._cut_or_drop(str(cur.get("start") or "")[:10] or at.date().isoformat(), cur, at, reason=f"改去{clean_text(intention.get('text'), 30)}", flat_now=flat)
        self._touch(who, at)
        self._interrupt_affected_peers(who, intention, at, flat)

    def _interrupt_affected_peers(self, who: str, intention: dict, at: datetime.datetime, flat: datetime.datetime) -> None:
        text, why = str(intention.get("text") or "").strip(), str(intention.get("why") or "").strip()
        if not text or not _PEER_INTERVENE_RE.search(text): return
        with_set, blob = {str(x) for x in (intention.get("with") or [])}, f"{text} {why}"
        who_ref = self.world.current(who, at) or self.world.current(who, at - datetime.timedelta(minutes=1))
        wh, wp = (bool(who_ref.get("at_home")), str(who_ref.get("place") or "")) if isinstance(who_ref, dict) else (True, "")
        force_wake, who_name = bool(_PEER_WAKE_OR_FORCE_RE.search(text)), self.label(who) or who
        for other in [b for b in self._bots() if b and b != who]:
            oname = self.label(other) or ""
            if not (other in with_set or other in blob or (oname and oname in blob)): continue
            ocur = self.world.current(other, at)
            ref = ocur or self.world.current(other, at - datetime.timedelta(minutes=1))
            if isinstance(ref, dict) and not ((wh and bool(ref.get("at_home"))) or (wp and ref.get("place") and same_place(wp, ref.get("place")))):
                continue
            if isinstance(ocur, dict) and not is_event(ocur) and str(ocur.get("source") or "") == "step" and str(ocur.get("id") or "") not in self.batch.mentioned:
                res = self._cut_or_drop(str(ocur.get("start") or "")[:10] or at.date().isoformat(), ocur, at, reason=f"{who_name}过来{clean_text(text, 28)}", force_sleep=force_wake, flat_now=flat)
                if not res and is_sleep(ocur) and not force_wake: continue
            self._touch(other, at)

    # ---------- 配对图维护、撤排与主人动向 ----------

    def _pair_up(self, records: list[dict], umo: str, now: datetime.datetime) -> None:
        bots = self._bots()
        for rec in records:
            who, st, en = str(rec.get("who") or ""), parse_time(rec.get("start")), (parse_time(rec.get("end")) if rec.get("end") else None)
            if st is None: continue
            for other in [x for x in (rec.get("with") or []) if x in bots and x != who]:
                if self._find_overlap(other, st, en, with_who=who, near=True) or self._find_overlap(other, st, en, exclude_with=who):
                    continue
                before = self.world.current(other, st - datetime.timedelta(minutes=1))
                if not before or is_event(before) or who not in (before.get("with") or []) or str(before.get("source") or "") not in ("step", "chat") or str(before.get("id")) in self.batch.mentioned:
                    continue
                name, mine = self.label(who) or who, self.label(other) or other
                doing = str(rec.get("doing") or "")
                doing = doing.replace(mine, name) if mine and mine in doing else f"和{name}一起{doing}"
                if not before.get("end") or (parse_time(before.get("end")) or st) > st:
                    self._cut_or_drop(str(before.get("start") or "")[:10] or st.date().isoformat(), before, st, reason=f"改去{clean_text(doing, 30)}")
                if self.world.add_entry(str(rec.get("start"))[:10], {
                    "who": other, "kind": "activity", "start": rec.get("start"), "end": rec.get("end") or "",
                    "place": rec.get("place"), "at_home": rec.get("at_home"), "doing": doing, "public": rec.get("public"),
                    "with": [who] + [x for x in (rec.get("with") or []) if x == "master"],
                    "seen_by": sorted((set(rec.get("seen_by") or []) | {who}) - {other}),
                    "source": "chat", "src_umo": umo, "src_quote": rec.get("src_quote"), "created": fmt_time(now),
                }) is not None:
                    self._touch(other, st)

    def _still_with(self, who: str, other: str, since: datetime.datetime, until: datetime.datetime) -> bool:
        m = since
        for _ in range(24):
            if m >= until: return True
            cur = self.world.current(who, m)
            if cur is None or other not in (cur.get("with") or []): return False
            en = parse_time(cur.get("end")) if cur.get("end") else None
            if en is None or en <= m: return True
            m = en
        return True

    def _redo_after(self, who: str, since: datetime.datetime, now: datetime.datetime) -> None:
        flat, bots, name = now.replace(tzinfo=None), self._bots(), self.label(who) or who
        days = _day_span(since, flat, flat + datetime.timedelta(days=1))
        removed = self._prune_steps(who, since, days=days, skip_sleep_before=flat)
        cutoff: dict[str, datetime.datetime] = {}
        for item in removed:
            if (st := parse_time(item.get("start"))) is not None:
                for p in (item.get("with") or []):
                    if p in bots and p != who: cutoff[p] = min(cutoff.get(p, st), st)
        keep = self.batch.mentioned | self.batch.fresh
        for day in days:
            for item in self.world.entries(day):
                owner, iid = str(item.get("who") or ""), str(item.get("id") or "")
                if owner not in bots or owner == who or str(item.get("source") or "") != "step" or is_event(item) or iid in keep or who not in (item.get("with") or []):
                    continue
                st = parse_time(item.get("start"))
                if st is None or (is_sleep(item) and st <= flat): continue
                if st >= since:
                    cutoff[owner] = min(cutoff.get(owner, st), st)
                else:
                    en = parse_time(item.get("end")) if item.get("end") else None
                    if (en is None or en > since) and not self._still_with(who, owner, since, en or since + datetime.timedelta(hours=1)):
                        self._strip_partner(day, item, {who}, note=f"（{name}中途走了）")
                        self._drop_partner_overlap(who, owner, st, en or since, stopped_only=True)
        for partner, cut_dt in sorted(cutoff.items()):
            self._prune_steps(partner, cut_dt, days=days, skip_sleep_before=flat)

    def _last_master_entry(self, flat_now: datetime.datetime) -> dict | None:
        best, best_key, seq = None, None, 0
        for d in (-1, 0):
            for item in self.world.entries((flat_now.date() + datetime.timedelta(days=d)).isoformat(), "master"):
                if (st := parse_time(item.get("start"))) is not None and st <= flat_now + datetime.timedelta(minutes=5):
                    seq += 1
                    if best_key is None or (st, seq) >= best_key: best_key, best = (st, seq), item
        return best

    @classmethod
    def _master_location_shifted(cls, prev: dict | None, record: dict) -> bool:
        ch = record.get("at_home")
        if ch not in (True, False): return False
        if prev is None: return ch is False
        ph = prev.get("at_home")
        if ch is False:
            if ph is not False: return True
            major = lambda p: next((str(p or "").split(s, 1)[0].strip() for s in ("·", "・", "/", "-") if s in str(p or "") and str(p or "").split(s, 1)[0].strip()), str(p or "").strip())
            return bool((pm := major(prev.get("place"))) and (cm := major(record.get("place"))) and pm != cm)
        return ph is False

    def _unpair(self, now: datetime.datetime) -> None:
        flat, bots, cutoff = now.replace(tzinfo=None), self._bots(), now.replace(tzinfo=None) - datetime.timedelta(minutes=FREE_SHIFT_MINUTES)
        for day in _day_span(flat - datetime.timedelta(days=1), flat):
            for item in self.world.entries(day):
                who = str(item.get("who") or "")
                if who not in bots or is_event(item) or str(item.get("source") or "") != "chat": continue
                st, en = parse_time(item.get("start")), parse_time(item.get("end")) if item.get("end") else None
                if st is None or (en is not None and en <= cutoff): continue
                gone = [x for x in (item.get("with") or []) if x in bots and x != who and self._find_overlap(x, st, en, with_who=who, include_steps=True, near=True, place=str(item.get("place") or "")) is None]
                if gone:
                    self._strip_partner(day, item, gone, clean_doing=True)
                    for other in gone: self._drop_partner_overlap(other, who, st, en)

    # ---------- same_as 精准承接 ----------

    @staticmethod
    def _movable(entry: dict | None, now: datetime.datetime) -> bool:
        return bool(entry and str(entry.get("source") or "") == "step" and not is_event(entry) and not is_sleep(entry) and not entry.get("stopped") and ((en := parse_time(entry.get("end")) if entry.get("end") else None) is None or en > now))

    def _movable_step_ref(self, token, who: str, now: datetime.datetime) -> tuple[str, dict] | None:
        eid = str(token or "").strip()
        day = self.world.date_of(eid, who, now) if eid and who else ""
        planned = self.world.find(eid, date_text=day) if day else None
        return (day, planned) if (planned and planned.get("who") == who and self._movable(planned, now)) else None

    @staticmethod
    def _carry(planned: dict, start: str, end: str) -> dict:
        texts, mins = clean_steps(planned.get("steps")), step_minutes(planned)
        out: dict[str, Any] = {
            "steps": [{"text": t, "minutes": m} for t, m in zip(texts, mins)] if mins else texts,
            "things": [dict(x) for x in (planned.get("things") or []) if isinstance(x, dict)],
            "send_msg": bool(planned.get("send_msg")),
            **{k: (planned.get(k) if k in ("meal", "at_home", "origin") else (planned.get(k) or (0 if k == "importance" else ""))) for k in _CARRY_FIELDS},
            **{k: (True if k in ("lamp", "kerosene", "water") else planned[k]) for k in ("lamp", "kerosene", "water", "outfit", "mood") if planned.get(k)},
            **({"step_minutes": list(mins)} if mins else {}),
        }
        b, os_, oe_ = parse_time(start), parse_time(planned.get("start")), parse_time(planned.get("end"))
        if not end and b and os_ and oe_ and oe_ > os_: out["end"] = fmt_time(b + (oe_ - os_))
        return out

    def _prescan_same_as(self, raws: list, bots: set[str], flat_now: datetime.datetime) -> None:
        for raw in (x for x in raws if isinstance(x, dict) and str(x.get("kind") or "") != "event"):
            who, sa = str(raw.get("who") or "").strip(), str(raw.get("same_as") or "").strip()
            ref = self._movable_step_ref(sa, who, flat_now) if who in bots and sa else None
            if ref is None: continue
            planned = ref[1]
            pp = {x for x in (planned.get("with") or []) if x in bots and x != who}
            if pp - {x for x in (raw.get("with") or []) if x in bots and x != who}: continue
            self.batch.same_as_movers.add(who); self.batch.same_as_targets.add(sa)
            os_, oe_ = parse_time(planned.get("start")), parse_time(planned.get("end")) if planned.get("end") else None
            if os_ is not None:
                for other in pp:
                    self.batch.same_as_movers.add(other)
                    p_plan = self._find_overlap(other, os_, oe_, with_who=who, include_steps=True, near=True)
                    if self._movable(p_plan, flat_now): self.batch.same_as_targets.add(str(p_plan.get("id") or ""))

    def _take_planned(self, token, who: str, start: str, end: str, now: datetime.datetime) -> dict | None:
        ref = self._movable_step_ref(token, who, now)
        if ref is None: return None
        day, planned = ref
        backup = copy.deepcopy(planned)
        self.world.delete_entry(day, str(planned["id"]))
        return dict(self._carry(planned, start, end), moved_from={"date": day, "entry": backup})

    def _drop_skipped_steps(self, who: str, ns, os_, flat_now: datetime.datetime, carried_partners: set[str] | None = None) -> None:
        if ns is None or os_ is None or ns >= os_: return
        bots, skip_p = self._bots(), set(carried_partners or ())
        for item in self._prune_steps(who, ns, until=os_, days=_day_span(ns, os_), skip_sleep_before=flat_now):
            if (s0 := parse_time(item.get("start"))) is not None:
                e0 = parse_time(item.get("end")) if item.get("end") else None
                for p in (item.get("with") or []):
                    if p in bots and p != who and p not in skip_p: self._drop_partner_overlap(p, who, s0, e0)

    def _finish_same_as_move(self, rec: dict, moved: dict, raws: list, umo: str, now: datetime.datetime, bots: set[str], flat_now: datetime.datetime) -> None:
        def reg(w: str, od: str, oid: str, nd: str, r: dict) -> None:
            nid = str(r.get("id") or "")
            if nid: self.batch.fresh.add(nid); self.batch.mentioned.add(nid)
            if oid: self.batch.moved_map[(w, oid)] = (nd, r)
            if self.companionship is not None and oid and nid:
                self.companionship.safe("rebind_decision_entry", od, oid, nd, nid)

        who, new_day, ns = str(rec.get("who") or ""), str(rec.get("start") or "")[:10], parse_time(rec.get("start"))
        mf = moved.get("moved_from") or {}
        old_day, planned = str(mf.get("date") or ""), mf.get("entry") or {}
        old_id, os_, oe_ = str(planned.get("id") or ""), parse_time(planned.get("start")), parse_time(planned.get("end")) if planned.get("end") else None
        reg(who, old_day, old_id, new_day, rec)
        pp = {x for x in (planned.get("with") or []) if x in bots and x != who}
        if pp - {x for x in (rec.get("with") or []) if x in bots and x != who}:
            self._touch(who, ns); return
        carried: set[str] = set()
        for other in sorted(pp):
            if ns is None or os_ is None: continue
            has_exp = any(isinstance(r, dict) and str(r.get("who") or "").strip() == other and str(r.get("kind") or "") != "event" and (rs := parse_time(norm_time(r.get("start"), now.date().isoformat(), fallback=fmt_time(now)))) is not None and abs((rs - ns).total_seconds()) <= PAIR_NEAR_MINUTES * 60 for r in raws)
            p_plan = None if has_exp else self._find_overlap(other, os_, oe_, with_who=who, include_steps=True, near=True)
            if not self._movable(p_plan, flat_now): continue
            p_id = str(p_plan.get("id") or "")
            if not (p_old_day := self.world.date_of(p_id, other, flat_now)): continue
            p_old_st, p_backup = parse_time(p_plan.get("start")), copy.deepcopy(p_plan)
            self.world.delete_entry(p_old_day, p_id)
            c = dict(self._carry(p_plan, str(rec.get("start") or ""), str(rec.get("end") or "")), moved_from={"date": p_old_day, "entry": p_backup})
            twin = self.world.add_entry(new_day, {
                "who": other, "kind": "activity", "start": rec.get("start"), "end": rec.get("end") or c.get("end") or "",
                "place": p_plan.get("place") or rec.get("place"), "at_home": p_plan.get("at_home") if p_plan.get("at_home") is not None else rec.get("at_home"),
                "doing": p_plan.get("doing") or rec.get("doing"), "public": p_plan.get("public") or rec.get("public"),
                "with": [who] + [x for x in (rec.get("with") or []) if x not in (who, other)], "training": p_plan.get("training") or "",
                "seen_by": sorted((set(rec.get("seen_by") or []) | {who}) - {other}), "source": "chat", "src_umo": umo,
                "src_quote": rec.get("src_quote"), "created": fmt_time(now), "asked": bool(p_plan.get("asked")), **c,
            })
            if twin is None:
                self.world.add_entry(p_old_day, p_backup); continue
            self.batch.written.append(twin)
            if fit_steps(twin): self.world.update(new_day, str(twin.get("id")), steps=twin.get("steps"), step_minutes=twin.get("step_minutes"))
            reg(other, p_old_day, p_id, new_day, twin)
            self._drop_skipped_steps(other, ns, p_old_st, flat_now, carried_partners={who})
            carried.add(other)
        self._drop_skipped_steps(who, ns, os_, flat_now, carried_partners=carried)

    # ---------- stale 收场、交接、恢复与级联清理 ----------

    def _apply_stale(self, raws, now: datetime.datetime) -> dict[str, datetime.datetime]:
        flat, bots = now.replace(tzinfo=None), self._bots()
        self.batch.mentioned |= {str(x.get("entry") or "").strip() for x in raws if isinstance(x, dict)}
        free_at: dict[str, datetime.datetime] = {}
        pending, orphans = [], []
        how_of = lambda r: "没做" if r.get("never") else next((v for k, v in _HOWS if k in str(r.get("how") or "").strip()), "放下")
        mins_of = lambda v: int(m.group()) if (m := re.search(r"\d+", str(v or ""))) else next((n for w, n in (("一", 1), ("两", 2), ("二", 2), ("三", 3), ("五", 5), ("十", 10)) if w in str(v or "")), 0)
        ordered = [x for x in raws if isinstance(x, dict) and how_of(x) != "接着做"] + [x for x in raws if isinstance(x, dict) and how_of(x) == "接着做"]
        for raw in ordered:
            who, eid = str(raw.get("who") or "").strip(), str(raw.get("entry") or "").strip()
            if who not in bots or not eid or eid in self.batch.same_as_targets: continue
            how, why = how_of(raw), clean_text(raw.get("why"), 60)
            day = self.world.date_of(eid, who, flat)
            entry = self.world.find(eid, date_text=day) if day else None
            st, en = (parse_time(entry.get("start")), parse_time(entry.get("end")) if entry.get("end") else None) if entry else (None, None)
            if not entry or entry.get("who") != who or st is None or is_event(entry) or str(entry.get("source") or "") not in ("step", "chat"): continue
            if (en is not None and en <= flat and how != "没做") or (is_sleep(entry) and st <= flat): continue

            if how == "接着做":
                was_with = list(entry.get("with") or [])
                fields: dict[str, Any] = {"with": [x for x in was_with if x not in bots], "result": clean_text(raw.get("result"), 80)}
                if (alone := clean_text(raw.get("doing"), 120)):
                    fields["doing"] = alone
                    if en and en > flat:
                        if st >= flat:
                            fields.update(steps=[alone], step_minutes=[max(1, int(round((en - st).total_seconds() / 60)))], steps_planned=None)
                        else:
                            cut = _wind_up_stale(entry, flat, "放下")
                            done, dm, left_m = list(cut.get("steps") or []), list(cut.get("step_minutes") or []), max(1, int(round((en - flat).total_seconds() / 60)))
                            fields.update(steps=(done + [alone]) if (done and len(dm) == len(done)) else [alone], step_minutes=(dm + [left_m]) if (done and len(dm) == len(done)) else [max(1, int(round((en - st).total_seconds() / 60)))], steps_planned=None)
                moved = [{k: v for k, v in tag.items() if k != "step"} for lv, tags in orphans if lv in was_with for tag in list(tags)]
                for lv, tags in orphans:
                    if lv in was_with: tags.clear()
                if moved: fields["things"] = list(entry.get("things") or []) + moved
                self.world.update(day, eid, **fields)
                for lv in was_with:
                    if lv in bots and lv != who: self._drop_partner_overlap(lv, who, st, en or flat, stopped_only=True)
                self._touch(who, flat); continue

            if how == "没做" or st > flat:
                self.world.delete_entry(day, eid)
                snap = entry.get("moved_from") if isinstance(entry.get("moved_from"), dict) else None
                pl = snap.get("entry") if snap else None
                if isinstance(pl, dict) and (parse_time(pl.get("start")) or flat) > flat and self.world.add_entry(str(snap.get("date") or str(pl.get("start"))[:10]), dict(pl)) is not None:
                    continue
                if not (who in self.batch.same_as_movers and how != "没做"): self._touch(who, flat)
                orphans.append((who, [dict(x) for x in (entry.get("things") or []) if isinstance(x, dict)]))
                pending.append((who, entry, None, why)); continue

            to_lbl = self.label(str(raw.get("to") or "")) or "别人"
            wrap = raw.get("wrap") if how == "收尾" else ((raw.get("wrap") or f"把手上的活交给{to_lbl}") if how == "交给" else "")
            fields = _wind_up_stale(entry, flat, how, mins_of(raw.get("minutes")), wrap)
            rest = fields.pop("rest", [])
            if how != "做完":
                fields["stop_why"] = why
                if (res := clean_text(raw.get("result"), 80) or (f"交给{to_lbl}接着做" if how == "交给" else "")):
                    fields["stop_result"] = res
            before, after = dict(entry), (self.world.update(day, eid, **fields) or entry)
            if how != "做完" and fields.get("stopped"): self.world._fire_drop(who, {eid})
            if not (who in self.batch.same_as_movers and how in ("做完", "收尾", "放下")): self._touch(who, flat)
            if (ready := parse_time(after.get("end"))) is not None and ready > flat: free_at[who] = max(free_at.get(who, ready), ready)
            if how == "交给": self._hand_over(who, after, rest, raw, flat)
            elif how != "做完":
                tags = [x for x in (before.get("things") or []) if isinstance(x, dict)]
                reached = reached_steps(after, tags)
                orphans.append((who, [dict(x) for x in tags if x not in reached]))
                pending.append((who, before, after, why))

        for who, entry, after, why in pending:
            self._follow_up(who, entry, after, flat, why, only={str(x.get("new")) for lv, tags in orphans if lv == who for x in tags if x.get("new")})
        return free_at

    def _hand_over(self, who: str, after: dict, rest: list, raw: dict, now: datetime.datetime) -> None:
        to = str(raw.get("to") or "").strip()
        if to not in self._bots() or to == who: return
        start, mins, done = parse_time(after.get("end")) or now, sum(int(x.get("minutes") or 0) for x in rest) or 15, after.get("stop_at_step") or 0
        steps = [dict(x, step=x["step"] - done) for x in (after.get("things") or []) if isinstance(x, dict) and isinstance(x.get("step"), int) and x["step"] > done]
        end_msg = bool(after.get("send_msg")) and after.get("msg_at") == "end"
        rec = self.world.add_entry(str(start.date()), {
            **{k: after.get(k) for k in ("place", "public", "at_home", "importance")},
            "who": to, "kind": "activity", "start": fmt_time(start), "end": fmt_time(start + datetime.timedelta(minutes=mins)),
            "doing": clean_text(raw.get("doing"), 120) or f"接着把{clean_text(after.get('doing'), 40)}做完（{self.label(who) or who}交过来的）",
            "with": [], "seen_by": [to], "steps": [x for x in rest if x.get("minutes")] or [x.get("text") for x in rest],
            "things": steps, "source": "step", "stove": after.get("stove") or "", **({"lamp": True} if after.get("lamp") else {}),
            "send_msg": end_msg, "msg_at": "end" if end_msg else "",
            "msg_purpose": (after.get("msg_purpose") or "") if end_msg else "", "msg_kind": (after.get("msg_kind") or "") if end_msg else "",
            "origin": {"kind": "continue", "text": str(after.get("doing") or "")}, "created": fmt_time(now),
        })
        if rec is not None: self.batch.fresh.add(str(rec.get("id")))

    def _follow_up(self, who: str, before: dict, after, now: datetime.datetime, why: str, only=None) -> None:
        steps = [x for x in (before.get("things") or []) if isinstance(x, dict)]
        kept = {str(x.get("new")) for x in reached_steps(after, steps) if x.get("new")} if after is not None else set()
        lost = ({str(x.get("new")) for x in steps if x.get("new")} - kept) & set(only) if only is not None else ({str(x.get("new")) for x in steps if x.get("new")} - kept)
        doings = {str(before.get("doing") or "")} if after is None else set()
        if not lost and not doings: return
        days, bots, changed, gone, gone_ids = _day_span(now, now + datetime.timedelta(days=1)), list(self._bots()), True, [], set()
        while changed:
            changed = False
            for bot in bots:
                for day in days:
                    for item in self.world.entries(day, bot):
                        s0 = parse_time(item.get("start"))
                        if item.get("source") != "step" or is_event(item) or s0 is None or s0 <= now: continue
                        uses = {str(v) for s in (item.get("things") or []) if isinstance(s, dict) for v in ([s.get("id") or "", s.get("into") or ""] + list(s.get("from") or []))}
                        org = item.get("origin") if isinstance(item.get("origin"), dict) else {}
                        ot = str(org.get("text") or "")
                        follows = org.get("kind") == "continue" and bool(ot) and any(len(d) >= 4 and (d in ot or ot in d) for d in doings)
                        e0 = parse_time(item.get("end")) if item.get("end") else None
                        partner = any(str(g.get("id")) in gone_ids and g["who"] in (item.get("with") or []) and _overlaps(parse_time(g.get("start")), parse_time(g.get("end")) if g.get("end") else None, s0, e0) for g in gone)
                        if not (uses & lost or follows or partner): continue
                        iid = str(item.get("id"))
                        self.world.delete_entry(day, iid)
                        lost |= {str(x.get("new")) for x in (item.get("things") or []) if isinstance(x, dict) and x.get("new")}
                        doings.add(str(item.get("doing") or ""))
                        gone.append(dict(item)); gone_ids.add(iid); changed = True

    # ---------- 约定 / 练习 / 能力 / 存货 / 钱 ----------

    def _apply_side_books(self, data: dict, now: datetime.datetime, umo: str = "") -> None:
        if self.promises is not None:
            for raw in (x for x in (data.get("promises") or []) if isinstance(x, dict)):
                act = str(raw.get("action") or "add")
                try:
                    if act == "add": self.promises.add([str(x) for x in (raw.get("bots") or [])], str(raw.get("date") or ""), str(raw.get("time") or ""), raw.get("what"), str(raw.get("with") or ""), bot_of_umo(umo) or "napcat", "recorder")
                    elif act in ("done", "cancel"): self.promises.set_status(str(raw.get("id") or ""), "done" if act == "done" else "cancelled", note=clean_text(raw.get("note"), 80))
                except Exception as e: logger.warning("[super_enhance/world] 写约定失败：%s", e)
        if self.trainings is not None:
            for raw in (x for x in (data.get("trainings") or []) if isinstance(x, dict)):
                act = str(raw.get("action") or "start")
                try:
                    if act == "start": self.trainings.add(str(raw.get("bot") or ""), raw.get("what"), raw.get("standard") or "", float(raw.get("need_hours") or 12), arrangement=str(raw.get("arrangement") or ""), ability_after=str(raw.get("ability_after") or ""), replaces=raw.get("replaces"), source="recorder", created=fmt_time(now))
                    elif act == "update" and (fields := {k: raw[k] for k in ("what", "standard", "arrangement", "ability_after", "need_hours") if raw.get(k)}): self.trainings.update(str(raw.get("id") or ""), **fields)
                    elif act == "done" and (item := self.trainings.get(str(raw.get("id") or ""))) and str(item.get("status")) == "open":
                        if self.finish_fn is not None: self.finish_fn(str(item.get("bot")), item, now, "对话里练成")
                        else: self.trainings.set_status(item["id"], "done", note=clean_text(raw.get("note"), 80))
                    elif act == "drop": self.trainings.set_status(str(raw.get("id") or ""), "cancelled", note=clean_text(raw.get("note"), 80))
                except Exception as e: logger.warning("[super_enhance/world] 写在练的事失败：%s", e)
        if self.abilities is not None:
            for raw in (x for x in (data.get("abilities") or []) if isinstance(x, dict)):
                try: self.abilities.add(str(raw.get("bot") or ""), raw.get("text"), "recorder", since=now.date().isoformat())
                except Exception as e: logger.warning("[super_enhance/world] 写能力清单失败：%s", e)

    def _by(self, value) -> str:
        text = clean_text(value, 12)
        return "master" if text in ("master", "主人") else next((b for b in self._bots() if text and text in (b, self.label(b))), text)

    def _thing_stage(self, raw: dict, umo: str, items, day: str, now: datetime.datetime, new: bool = False) -> dict:
        probe = "".join(str(raw.get("quote") or "").split())
        hit = next((it for it in (items or []) if len(probe) >= 4 and (t := "".join(str(it.get("text") or "").split())) and (probe in t or t in probe)), None)
        said = norm_time(f"{hit.get('date')} {hit.get('time')}", day) if hit else ""
        src: dict[str, Any] = {"umo": umo, "quote": clean_text(raw.get("quote"), 80)}
        if hit:
            bot = bot_of_umo(umo)
            src.update(at=said, who=((self.label(bot) or bot) + ("（主动发的）" if str(hit.get("src") or "") == "proactive" else "")) if str(hit.get("role") or "") == "assistant" else "主人")
        try: place = checked_place(raw.get("place"), new, raw.get("name") or raw.get("id"))
        except Exception: place = ""
        cook = str(raw.get("cook") or "").strip().lower()
        return {
            **{k: raw.get(k) for k in _STAGE_PASSTHROUGH},
            "at": norm_time(raw.get("at"), day, fallback=said or fmt_time(now)), "place": place,
            "cook": cook if cook in _VALID_COOKS else "", "holder": self._by(raw.get("holder")) if raw.get("holder") else "",
            "owner": self._by(raw.get("owner")) if raw.get("owner") else "", "by": self._by(raw.get("by")),
            "src": src, "recorded": fmt_time(now),
        }

    def _apply_things(self, raws, umo: str, items, now: datetime.datetime, cat: str = CAT_FOOD) -> None:
        store = self.things
        if store is None or not isinstance(raws, list) or not raws: return
        flat, day = now.replace(tzinfo=None), str((items[0].get("date") if items else "") or now.replace(tzinfo=None).date().isoformat())
        view, going_futures, keys, dishes, gap = store.here(store.view(flat), flat), [], {}, [], datetime.timedelta(minutes=SAME_NEW_MINUTES)
        try:
            for row in store.future(flat):
                made, step = row.get("made") or {}, row.get("step") or {}
                if row.get("cat") == cat and made.get("going") and (f_at := parse_time(str(row.get("at") or made.get("end") or made.get("start") or ""))) is not None:
                    fw = norm_step(step.get("what"), cat) or ("做好了" if step.get("from") else ("收到" if cat == CAT_ITEM else "买回来"))
                    going_futures.append(({"id": str(row.get("id") or ""), "cat": cat, "name": str(step.get("name") or ""), "kind": str(step.get("kind") or "") if cat == CAT_ITEM else norm_kind(step.get("kind")), "owner": str(step.get("owner") or ""), "wl": str(made.get("ref") or ""), "stages": [{"at": fmt_time(f_at), "what": fw, "by": str(made.get("who") or "")}]}, parse_time(made.get("start")) or f_at, f_at))
        except Exception: pass
        bad_time = lambda st: (m := parse_time(st.get("at"))) is None or m > flat + datetime.timedelta(minutes=5)

        def resolve(tok) -> str:
            if (t := str(tok or "").strip()) in keys: return keys[t]
            if (obj := view.find(t)) is None: return ""
            if obj.get("virtual"): store.materialize(obj, view)
            return str(obj.get("id"))

        for raw in (x for x in raws if isinstance(x, dict) and str(x.get("new") or "").strip()):
            key, stage = str(raw["new"]).strip(), self._thing_stage(raw, umo, items, day, now, new=True)
            if bad_time(stage): continue
            moment, req_what, req_kind = parse_time(stage["at"]), norm_step(stage.get("what"), cat), (raw.get("kind") if cat == CAT_ITEM else norm_kind(raw.get("kind")))
            if (same := find_same([x for x in view.values() if cat_of(x) == cat], raw.get("name"), req_what, moment - gap, moment + gap, kind=req_kind, cat=cat, skip=set(keys.values()))) is not None:
                keys[key] = resolve(same.get("id")); continue
            req_owner = self._by(raw.get("owner")) if raw.get("owner") else ""
            if any(fs - datetime.timedelta(minutes=15) <= moment <= fa + gap and (not req_owner or req_owner == "共用" or not self._by(c.get("owner")) or self._by(c.get("owner")) in ("共用", req_owner)) and find_same([c], raw.get("name"), req_what, fa - datetime.timedelta(minutes=1), fa + datetime.timedelta(minutes=1), kind=req_kind, cat=cat) is not None for c, fs, fa in going_futures): continue
            sources = list(dict.fromkeys(sid for tok in (raw.get("from") or []) if (t := str(tok or "").strip()) and (so := (store.get(keys[t]) if t in keys else view.find(t))) is not None and usable(so, stage["at"]) and (sid := resolve(t))))
            if (item := store.create(raw.get("name"), raw.get("kind"), raw.get("origin"), sources, stage, fmt_time(now), cat=cat, look=raw.get("look") or "", owner=req_owner, water_capacity_l=raw.get("water_capacity_l"))[0]) is not None:
                keys[key] = str(item["id"]); view[item["id"]] = copy.deepcopy(item)
                if sources and cat == CAT_FOOD: dishes.append(item)

        for raw in (x for x in raws if isinstance(x, dict) and not str(x.get("new") or "").strip()):
            if not (tid := resolve(raw.get("id"))) or bad_time(stage := self._thing_stage(raw, umo, items, day, now)): continue
            into, wn = (resolve(raw.get("into")) if raw.get("into") else ""), norm_step(stage.get("what"), cat)
            if into and into != tid:
                if cat == CAT_ITEM and wn == "收进":
                    if store.would_cycle_container(tid, into, view): continue
                    if (c_obj := (view.find(into) or store.get(into))) is not None and not stage.get("place") and (c_plc := str(((c_obj.get("stages") or [{}])[-1]).get("place") or "").strip()):
                        stage["place"], stage["holder"] = c_plc, ""
                stage["into"] = into
            if (existing := (view.find(tid) or store.get(tid))) is None: continue
            trial = copy.deepcopy(existing)
            if insert_stage(trial, clean_stage(stage, cat)) or store.add_stage(tid, stage): continue
            view[tid] = trial
            if stage.get("into") and wn != "收进": store.link_source(into, tid)
            if cat == CAT_FOOD and str(stage.get("by") or "").strip().lower() == "master" and wn in ("吃完了", "吃光了"):
                at_dt = parse_time(stage.get("at") or "")
                cur = self.world.current("master", flat) if at_dt is not None else None
                st_dt = parse_time(cur.get("start")) if isinstance(cur, dict) else None
                if isinstance(cur, dict) and not is_event(cur) and not str(cur.get("end") or "").strip() and st_dt is not None and at_dt >= st_dt and _EAT_RE.search(str(cur.get("doing") or "")):
                    try: self.world.update(st_dt.date().isoformat(), str(cur.get("id") or ""), end=fmt_time(at_dt))
                    except Exception: pass

        for dish in dishes:
            first, made_at = dish["stages"][0], parse_time(dish["stages"][0].get("at"))
            for sid in dish.get("from") or []:
                sts = (store.get(sid) or {}).get("stages") or []
                if store.get(sid) is None or any(str(x.get("into") or "") == dish["id"] for x in sts): continue
                if made_at is not None and any(x.get("what") in USE_STEPS and not x.get("into") and parse_time(x.get("at")) and abs((parse_time(x["at"]) - made_at).total_seconds()) <= SAME_STEP_MINUTES * 60 for x in sts): continue
                store.add_stage(sid, {"at": first["at"], "what": "用掉一部分", "by": first.get("by"), "into": dish["id"], "note": "做这盘菜时用了，聊天里没说剩多少", "src": first.get("src"), "recorded": fmt_time(now)})

    def _apply_money(self, raws, umo: str, items, now: datetime.datetime) -> None:
        if self.money is None or not isinstance(raws, list) or not raws: return
        from .money import normalize_account, normalize_kind
        flat, has_master = now.replace(tzinfo=None), any(str(x.get("role") or "") == "user" for x in (items or []))
        last = items[-1] if items else {}
        fallback_at = f"{last['date']} {last['time']}" if (last.get("date") and last.get("time")) else fmt_time(flat)
        ops = []
        for raw in (x for x in raws if isinstance(x, dict)):
            if not (kind := normalize_kind(raw.get("kind"))): continue
            acc, fa, ta = (normalize_account(raw.get(k)) for k in ("account", "from_account", "to_account"))
            if "master" not in (acc, fa, ta) and not (kind == "transfer" and has_master): continue
            if not has_master and ((kind in ("spend", "earn", "debt_settle") and acc == "master") or (kind == "transfer" and "master" in (fa, ta))): continue
            ops.append(dict(raw, who=str(raw.get("who") or bot_of_umo(umo) or "").strip()))
        if ops:
            self.money.apply_record_ops(ops, now=now, default_at=fallback_at, source="recorder", world=self.world, has_master=has_master)
