"""动态生活状态的服务层：装配、生命周期、请求注入、主人睡眠同步与账本查询。"""

from __future__ import annotations

import asyncio
import datetime
import functools
from pathlib import Path

from astrbot.api import logger

from ...common import jsonio, timeutil
from ...common.bots import BotRegistry, platform_of
from . import loop as loop_mod
from . import operations as operations_mod
from . import raw_log as raw_log_mod
from . import training as training_calc
from . import view as view_mod
from .decisions import DecisionStore
from .injector import as_context_part, strip_fake_messages
from .ledger import (
    AbilityBook,
    PromiseBook,
    TrainingBook,
    promise_with_for,
    set_timezone as set_ledger_timezone,
)
from .models import clock_to_minute, weekday_cn
from .money import MONEY_FILE_NAME, MoneyBook
from .proactive import ProactivePlanner
from .raw_log import RawMessageLog
from .recorder import Recorder
from .sleep_webhook import SleepWebhook
from .step import LifeStep
from .things import FILE_NAME as THINGS_FILE_NAME
from .things import ThingStore
from .variety import FrameArchive, FrameStore, SeedLog
from .world import WorldStore, fmt_time, parse_time

DEFAULT_TZ = "Asia/Shanghai"
ABILITY_FILE_NAME = "abilities.json"
PROMISE_FILE_NAME = "promises.json"
TRAINING_FILE_NAME = "trainings.json"
PROMISE_LOOKAHEAD_DAYS = 7
PROMISE_OVERDUE_MINUTES = 120


class LifeStateService:
    """把世界线存储、记录员、补写、注入、主动对话与账本统一收口，main.py 只做转发。"""

    STEP_NOTES_NAME = "step_notes.json"
    STEP_THOUGHTS_NAME = "step_thoughts.json"

    def __init__(self, context, cfg, data_dir: Path) -> None:
        self.context = context
        self.cfg = cfg
        self.data_dir = Path(data_dir)
        self.bots = BotRegistry(cfg)
        self.raw_log = RawMessageLog(context, cfg, self.data_dir)
        self.world = WorldStore(self.data_dir)
        self.world.tz = self.timezone

        # 三本小账（见 ledger.py）
        set_ledger_timezone(self.timezone)
        self.abilities = AbilityBook(self.data_dir / ABILITY_FILE_NAME)
        self.promises = PromiseBook(self.data_dir / PROMISE_FILE_NAME)
        self.trainings = TrainingBook(self.data_dir / TRAINING_FILE_NAME)

        # 会话活跃度与主动消息发出时间戳
        self._activity: dict[str, float] = {}
        self._proactive_sent: dict[str, float] = {}

        # 主动对话排期与闸门
        self.planner = ProactivePlanner(context, cfg)
        self.planner.world = self.world
        self.planner.raw_log = self.raw_log
        self.planner.bots_fn = self.enabled_bots
        self.planner.label_fn = self.bots.label_for
        self.planner.training_done_fn = self.training_finished
        self.planner.recent_fn = functools.partial(raw_log_mod.recent_messages, self)
        self.planner.activity_fn = functools.partial(raw_log_mod.last_activity, self)
        self.planner.sent_fn = lambda umo: self._proactive_sent.get(str(umo), 0.0)
        if self.enabled:
            self.planner.promises = self.promises
        self.world.on_drop = self.planner.on_entries_dropped

        # 每日种子与框架库
        self.seed_log = SeedLog(self.data_dir / "daily_seeds.json")
        self.frame_store = FrameStore(self.data_dir / "frames.json")
        self.frame_archive = FrameArchive(self.data_dir / "frame_archive.json")
        self.pool_store = self.frame_store

        # 存货与分账户现金账本
        self.things = ThingStore(
            self.data_dir / THINGS_FILE_NAME,
            weather_fn=functools.partial(operations_mod.weathers, self),
        )
        self.things.world = self.world
        self.things.bots_fn = self.raw_log.enabled_bots
        self.planner.things = self.things
        self.money = MoneyBook(self.data_dir / MONEY_FILE_NAME)

        # 记录员
        self.recorder = Recorder(
            context, cfg, self.world, self.raw_log,
            label_fn=self.bots.label_for, now_fn=self._now, tz=self.timezone,
        )
        self.raw_log.keep_from_fn = lambda: self.recorder.unprocessed_from(self._now())
        self.recorder.promises = self.promises
        self.recorder.trainings = self.trainings
        self.recorder.abilities = self.abilities
        self.recorder.finish_fn = self._finish_training
        self.recorder.things = self.things
        self.recorder.money = self.money

        # 补写引擎
        self.life_step = LifeStep(
            context, cfg, self.world, self.raw_log,
            self.seed_log, self.bots.label_for, self._now,
        )
        self.life_step.life = self
        self.life_step.promises = self.promises
        self.life_step.trainings = self.trainings
        self.life_step.frame_store = self.frame_store
        self.life_step.frame_archive = self.frame_archive
        self.life_step.pool_store = self.frame_store
        self.life_step.abilities = self.abilities if self.enabled else None
        self.life_step.recorder = self.recorder
        self.life_step.planner = self.planner
        self.life_step.things = self.things
        self.life_step.money = self.money

        # 当家拍板与主人作息状态（decisions / companionship 双向别名无缝兼容）
        self.decisions = DecisionStore(self.world, cfg, self.raw_log, self.bots.label_for)
        self.companionship = self.decisions
        self.recorder.companionship = self.decisions
        self.life_step.companionship = self.decisions
        self.planner.companionship = self.decisions

        self._world_task: asyncio.Task | None = None
        self._world_day = None
        self.on_master_sleep = None
        self.sleep_webhook = SleepWebhook(self, self.data_dir)

    # ---------- 网页配置与基础属性 ----------

    def step_notes_text(self) -> str:
        try:
            data = jsonio.load(self.data_dir / self.STEP_NOTES_NAME, {})
            return str((data or {}).get("text") or "")
        except Exception:
            return ""

    def set_step_notes(self, text: str) -> bool:
        try:
            jsonio.save(self.data_dir / self.STEP_NOTES_NAME, {"text": str(text or "")}, indent=2)
            logger.info("[super_enhance/life] 补写注意事项已更新（%d 字）", len(str(text or "")))
            return True
        except Exception:
            logger.warning("[super_enhance/life] 保存补写注意事项失败", exc_info=True)
            return False

    def step_thoughts(self, limit: int = 3) -> list:
        try:
            data = jsonio.load(self.data_dir / self.STEP_THOUGHTS_NAME, [])
            items = data if isinstance(data, list) else []
            return [x for x in reversed(items[-max(1, int(limit or 3)):]) if isinstance(x, dict)]
        except Exception:
            return []

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("enabled", False))

    @property
    def abilities_enabled(self) -> bool:
        return self.enabled

    @property
    def promise_enabled(self) -> bool:
        return self.enabled

    @property
    def training_enabled(self) -> bool:
        return self.enabled

    @property
    def timezone(self):
        return timeutil.timezone(self.cfg, self.context, DEFAULT_TZ)

    def _now(self) -> datetime.datetime:
        return timeutil.now(self.timezone)

    def _today(self) -> str:
        return self._now().date().isoformat()

    def _debug(self, message: str, *args) -> None:
        if self.cfg.get("debug", False):
            logger.info("[super_enhance/life] " + message, *args)

    def _bot_enabled(self, bot: str) -> bool:
        return bot in [platform_of(x) for x in (self.cfg.get("session_list") or [])]

    def enabled_bots(self) -> list[str]:
        return self.bots.enabled_bots()

    # ---------- 生命周期 ----------

    async def initialize(self) -> None:
        self.sleep_webhook.start()
        if not self.enabled:
            logger.info("[super_enhance/life] 未启用（life_state.enabled=false）")
            return
        try:
            await self.raw_log.backfill()
        except Exception as e:
            logger.warning("[super_enhance/life] 原始消息回补失败：%s", e)
        try:
            await self.planner.cleanup_stale(self._today())
        except Exception as e:
            logger.warning("[super_enhance/life] 清理过期主动任务失败：%s", e)
        if self.planner.enabled and not self.planner.install_gate():
            logger.warning("[super_enhance/life] cron_manager 尚不可用，主动对话闸门将在排期时接管")
        self.life_step.abilities_txt = self._ability_text
        self._world_task = asyncio.create_task(loop_mod.world_loop(self))
        logger.info("[super_enhance/life] 已启用（时区 %s，世界线 V3）", self.timezone)

    async def terminate(self) -> None:
        await self.sleep_webhook.stop()
        self.planner.uninstall_gate()
        recorder = getattr(self, "recorder", None)
        if recorder is not None and hasattr(recorder, "cancel_proposal_tasks"):
            prop_tasks = recorder.cancel_proposal_tasks() or []
            if prop_tasks:
                await asyncio.gather(*prop_tasks, return_exceptions=True)
        for attr in ("_world_task", "_step_task"):
            task = getattr(self, attr, None)
            if task is not None:
                if not task.done():
                    task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass
                setattr(self, attr, None)

    def on_master_message(self, event, *, bot_dialog=None) -> bool:
        """保留主消息回调契约（V3 已移除 mood_judge 情绪打分，直接安全返回）。"""
        del event, bot_dialog
        return False

    # ---------- 请求注入（私聊与主动对话共享静态前缀） ----------

    def _inject_world_request(self, req, bot: str, *, now: datetime.datetime | None = None) -> None:
        static_text, dynamic_text = view_mod.split_world_text(self, bot, now if now is not None else self._now())
        sys_prompt = str(getattr(req, "system_prompt", "") or "").rstrip()
        if sys_prompt and str(self.cfg.get("world_home") or "").strip() == "海边小镇":
            compacted = view_mod.compact_hoori_map(sys_prompt)
            if compacted != sys_prompt:
                sys_prompt = compacted
                req.system_prompt = sys_prompt
        if static_text:
            marker = "共同生活与当家分工："
            if marker not in sys_prompt and "【后来学会的】" not in sys_prompt and "你们住的这一带" not in sys_prompt:
                req.system_prompt = (sys_prompt + "\n\n" + static_text) if sys_prompt else static_text
        if dynamic_text:
            parts = getattr(req, "extra_user_content_parts", None)
            if not isinstance(parts, list):
                parts = []
                req.extra_user_content_parts = parts
            parts.append(as_context_part(dynamic_text))

    async def on_llm_request(self, event, req) -> None:
        if not self.enabled:
            return
        bot = platform_of(getattr(event, "unified_msg_origin", ""))
        if not self._bot_enabled(bot):
            return
        strip_fake_messages(getattr(req, "contexts", None) or [])
        self._inject_world_request(req, bot)

    def prepare_cron_prompt(self, event, req) -> None:
        if not self.enabled or req is None:
            return
        bot = platform_of(getattr(event, "unified_msg_origin", ""))
        if not self._bot_enabled(bot):
            return
        try:
            self.planner.prepare_request(event, req)
        except Exception:
            logger.error("[super_enhance/life] 主动对话换提示词失败", exc_info=True)

    async def on_cron_request(self, event, req) -> None:
        if not self.enabled or req is None:
            return
        bot = platform_of(getattr(event, "unified_msg_origin", ""))
        if not self._bot_enabled(bot):
            return
        anchor = self.planner.world_now_for_event(event)
        self._inject_world_request(req, bot, now=anchor)
        if anchor is not None:
            logger.info("[super_enhance/life] [%s] 主动对话已注入世界线（段尾锚点 %s）", bot, anchor.strftime("%H:%M:%S"))
        else:
            logger.info("[super_enhance/life] [%s] 主动对话已注入世界线", bot)

    # ---------- 约定 / 能力注入文本 ----------

    def _day_word(self, date_text: str, today: datetime.date) -> str:
        try:
            day = datetime.date.fromisoformat(date_text)
        except Exception:
            return date_text
        return "%s（%s%s）" % (date_text, weekday_cn(date_text), "，今天" if day == today else "")

    def _promise_text(self, bot: str, now: datetime.datetime) -> str:
        if not self.enabled:
            return ""
        today = now.date()
        try:
            items = self.promises.open_for(bot, today.isoformat(), PROMISE_LOOKAHEAD_DAYS)
        except Exception:
            logger.warning("[super_enhance/life] 读取约定失败", exc_info=True)
            return ""
        if not items:
            return ""
        now_minute = now.hour * 60 + now.minute
        lines = [
            "【约定】你答应过、还没做完的事（到时候要做到；做完用 close_promise 标完成，"
            "真做不了要先跟对方说清楚再用 close_promise 取消）："
        ]
        for item in items:
            others = [self.bots.label_for(b) for b in (item.get("bots") or []) if b != bot]
            with_text = promise_with_for(item, bot, self.bots.label_for)
            flags = []
            minute = clock_to_minute(item.get("time"))
            if item.get("date") == today.isoformat() and minute is not None and now_minute - minute > PROMISE_OVERDUE_MINUTES:
                flags.append("时间已过，做了没做要有个交代")
            if others:
                flags.append("%s也记着这件事" % "、".join(others))
            lines.append(
                "- #%s %s %s %s%s%s"
                % (
                    item.get("id"),
                    self._day_word(str(item.get("date")), today),
                    item.get("time") or "（没定具体时间）",
                    item.get("what"),
                    "（和%s）" % with_text if with_text else "",
                    "［%s］" % "；".join(flags) if flags else "",
                )
            )
        return "\n".join(lines)

    def _ability_text(self, bot: str) -> str:
        if not self.enabled:
            return ""
        try:
            text = self.abilities.render(bot)
        except Exception:
            logger.warning("[super_enhance/life] 读取能力清单失败", exc_info=True)
            return ""
        if not text:
            return ""
        return (
            "【后来学会的】人设是你最初的样子；下面是你在主人的训练下后来学会、"
            "或长期改变的事，和人设冲突时以这里为准：\n" + text
        )

    # ---------- 主人睡眠同步（委托 world + decisions） ----------

    def is_master_sleeping(self, now: datetime.datetime | None = None) -> bool:
        """统一委托 WorldStore.is_master_sleeping（唯一睡眠真值源）。"""
        return bool(self.world.is_master_sleeping(now or self._now(), self.companionship))

    async def apply_master_sleep(self, target: str, now: datetime.datetime | None = None) -> dict:
        """统一收口 /sleep 与 /wake：委托 world.set_master_sleep 与 decisions.set_sleep_state。"""
        moment = now or self._now()
        flat = moment.astimezone(self.timezone).replace(tzinfo=None) if moment.tzinfo is not None else moment
        norm_target = "asleep" if str(target or "").strip().lower() in ("asleep", "resting", "sleep") else "awake"
        home = str(self.cfg.get("world_home") or "").strip()

        owner_before = self.decisions.owner_state(moment)
        before = str(owner_before.get("state") or "unknown")
        was_asleep = self.is_master_sleeping(moment)

        # 醒来前先计算本次睡眠时长（供是否触发早醒招呼判定）
        slept_mins = 0.0
        if norm_target == "awake" and was_asleep:
            cur_sleep = self.world.sleep_at("master", flat)
            start_dt = parse_time((cur_sleep or {}).get("start")) or parse_time(owner_before.get("at"))
            if start_dt is not None and flat > start_dt:
                slept_mins = (flat - start_dt).total_seconds() / 60.0

        self.planner._capture_loop()

        # 幂等防误触：状态已一致时直接返回
        if (norm_target == "asleep" and was_asleep) or (norm_target == "awake" and not was_asleep):
            return {
                "ok": True,
                "previous": before,
                "state": norm_target,
                "resting": norm_target == "asleep",
                "slept_minutes": 0.0,
                "wake_greet": 0,
                "at": fmt_time(flat),
            }

        self.world.set_master_sleep(norm_target, flat, home=home)
        after = self.decisions.set_sleep_state(norm_target, moment)

        if norm_target == "asleep":
            cur_m = self.world.current("master", flat)
            if cur_m is not None and str(cur_m.get("source") or "") == "step" and not cur_m.get("sleep"):
                self.world.interrupt("master", flat, why="主人去睡了")
            self.world.clear_planned("master", flat)
            for bot in self.enabled_bots():
                cur = self.world.current(bot, flat)
                if cur is not None and str(cur.get("source") or "") == "step" and "master" in [str(x) for x in (cur.get("with") or [])]:
                    self.world.interrupt(bot, flat, why="主人去睡了")
                self.world.clear_planned(bot, flat)
        else:
            self.world.clear_planned("master", flat)
            for bot in self.enabled_bots():
                self.world.clear_planned(bot, flat)

        self.decisions.safe("apply_refresh", moment, self.enabled_bots())

        wake_greet = 0
        if norm_target == "awake" and was_asleep and slept_mins >= 45.0:
            try:
                wake_greet = await self.planner.on_master_wake(moment)
            except Exception:
                logger.warning("[super_enhance/life] 主人睡醒后排问候失败", exc_info=True)

        cb = getattr(self, "on_master_sleep", None)
        if callable(cb):
            try:
                cb(norm_target, flat)
            except Exception:
                logger.warning("[super_enhance/life] 通知睡眠回调失败", exc_info=True)

        state_val = str(after.get("state") or norm_target)
        return {
            "ok": True,
            "previous": before,
            "state": state_val,
            "resting": state_val in ("resting", "asleep"),
            "slept_minutes": round(slept_mins, 1),
            "wake_greet": wake_greet,
            "at": fmt_time(flat),
        }

    # ---------- 在练的事 ----------

    def training_progress(self, item: dict, now: datetime.datetime | None = None):
        return training_calc.training_progress(self, item, now)

    def _training_spans(self, bot: str, tid: str, date_text: str) -> list:
        return training_calc._training_spans(self, bot, tid, date_text)

    async def settle_trainings(self, bot: str) -> list[dict]:
        return await training_calc.settle_trainings(self, bot)

    def _finish_training(self, bot: str, item: dict, when: datetime.datetime, how: str) -> str:
        return training_calc._finish_training(self, bot, item, when, how)

    def _master_targets(self, bot: str) -> list[str]:
        return training_calc._master_targets(self, bot)

    def _told_master(self, bot: str, since: datetime.datetime) -> bool:
        return training_calc._told_master(self, bot, since)

    def _training_text(self, bot: str, now: datetime.datetime) -> str:
        return training_calc._training_text(self, bot, now)

    async def training_finished(self, bot: str, tid: str) -> bool:
        return await training_calc.training_finished(self, bot, tid)

    async def _resync_today(self, bot: str) -> None:
        return await training_calc._resync_today(self, bot)
