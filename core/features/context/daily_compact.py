"""每晚主人睡下后自动 /compact v2：把「最近 N 条」以前的聊天压成前情备忘 + 原话摘录。

和「历史写成聊天记录」配着用：她每次看到的是 备忘 + 摘录 + 备忘之后的全部原话，
每晚睡下后压一次，避免 0 点还在聊时被拦腰压掉忘事，也不会越积越长。

触发与去重规则：
- 仅在夜间窗口（21:00–次日 09:00）检测到主人已睡下且持续满 5 分钟后执行（防午睡误压、防误触）；
- 睡眠信号支持实时唤醒（快捷指令 /sleep → on_master_sleep）与轮询兜底（世界线/陪伴状态）；
- 按「睡觉周期日」（(now - 9h).date()）去重：23:30 睡与凌晨 01:30 睡属于同一夜，跨 0 点绝不重复压；
- 失败了历史不动，15 分钟后（若仍在夜间睡眠中）再试；能压的太少算跑过了，不反复试；
- 写前照样整份备份到 compact_v2 目录，/compact v2 undo 能撤。
"""

import asyncio
import datetime
from pathlib import Path
from typing import Callable

from astrbot.api import logger

from ...common import jsonio, timeutil

START_DELAY_SECONDS = 90
RETRY_SECONDS = 15 * 60
POLL_SECONDS = 120
SLEEP_SETTLE_SECONDS = 5 * 60
NIGHT_START_HOUR = 21
NIGHT_END_HOUR = 9
FALLBACK_HOUR = 5


def _today() -> datetime.datetime:
    return timeutil.now(naive=True)


def in_night_window(moment: datetime.datetime) -> bool:
    """夜间睡觉窗口：21:00–次日 08:59，避免白天午睡误触发每日压缩。"""
    return moment.hour >= NIGHT_START_HOUR or moment.hour < NIGHT_END_HOUR


def sleep_cycle_key(moment: datetime.datetime) -> str:
    """把 21:00–次日 08:59 整夜映射到同一个睡觉周期日，跨 0 点绝不重复压缩。"""
    return (moment - datetime.timedelta(hours=NIGHT_END_HOUR)).date().isoformat()


class DailyCompact:
    def __init__(
        self,
        config,
        v2,
        data_dir,
        sleep_check: Callable[[datetime.datetime], bool] | None = None,
    ) -> None:
        self.config = config
        self.v2 = v2
        self.path = Path(data_dir) / "compact_v2" / "daily_state.json" if data_dir else None
        self.sleep_check = sleep_check
        self._task = None
        self._wake: asyncio.Event | None = None
        self._sleep_since: datetime.datetime | None = None
        self._next_retry_at: datetime.datetime | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.config.get("v2_daily", False))

    @property
    def sessions(self) -> list[str]:
        return [str(s).strip() for s in (self.config.get("v2_daily_sessions") or []) if str(s).strip()]

    @property
    def keep(self) -> str:
        return str(self.config.get("v2_daily_keep") or "12m").strip() or "12m"

    def _load(self) -> dict:
        return jsonio.load(self.path, {}) if self.path else {}

    def _save(self, state: dict) -> None:
        if self.path is None:
            return
        jsonio.save(self.path, state, indent=1)

    def _is_sleeping(self, now: datetime.datetime) -> bool:
        fn = self.sleep_check
        if fn is None:
            # 未接入生活状态时的兜底：仅凌晨 05:00–08:59 允许执行，绝不在 0 点打断熬夜聊天
            return FALLBACK_HOUR <= now.hour < NIGHT_END_HOUR
        try:
            return bool(fn(now))
        except Exception:
            logger.debug("[super_enhance/daily_compact] 读取主人睡眠状态失败", exc_info=True)
            return False

    def on_master_sleep(self, target: str, now: datetime.datetime | None = None) -> None:
        """收到快捷指令或手动切换主人睡眠状态时的实时回调。"""
        if not self.enabled or not self.sessions:
            return
        moment = now or _today()
        if moment.tzinfo is not None:
            moment = moment.astimezone(timeutil.zone()).replace(tzinfo=None)
        if target == "asleep":
            if self._sleep_since is None:
                self._sleep_since = moment
            self._next_retry_at = None
        else:
            self._sleep_since = None
            self._next_retry_at = None
        if self._wake is not None:
            self._wake.set()

    def start(self) -> None:
        if not self.enabled or not self.sessions:
            logger.info("[super_enhance/daily_compact] 没开（或没填会话），不自动压缩")
            return
        self._wake = asyncio.Event()
        self._task = asyncio.create_task(self._loop())
        logger.info(
            "[super_enhance/daily_compact] 已启动：每晚主人睡下满 %d 分钟后压缩 %s（保留最近 %s）",
            SLEEP_SETTLE_SECONDS // 60,
            "、".join(self.sessions),
            self.keep,
        )

    def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            self._task = None
        self._wake = None
        self._sleep_since = None
        self._next_retry_at = None

    def _evaluate_wait(self, now: datetime.datetime) -> tuple[bool, float]:
        """判断此刻是否满足夜间睡后压缩条件；返回 (should_run, next_wait_seconds)。"""
        if not self.enabled or not self.sessions:
            return False, float(POLL_SECONDS)
        if not in_night_window(now):
            self._sleep_since = None
            self._next_retry_at = None
            return False, float(POLL_SECONDS)
        if not self._is_sleeping(now):
            self._sleep_since = None
            self._next_retry_at = None
            return False, float(POLL_SECONDS)
        state = self._load()
        cycle = sleep_cycle_key(now)
        if all(state.get(umo) == cycle for umo in self.sessions):
            self._next_retry_at = None
            return False, float(POLL_SECONDS)
        if self._sleep_since is None:
            self._sleep_since = now
            return False, float(SLEEP_SETTLE_SECONDS)
        elapsed = (now - self._sleep_since).total_seconds()
        if elapsed < SLEEP_SETTLE_SECONDS:
            return False, max(5.0, float(SLEEP_SETTLE_SECONDS - elapsed))
        if self._next_retry_at is not None and now < self._next_retry_at:
            return False, max(5.0, (self._next_retry_at - now).total_seconds())
        return True, float(POLL_SECONDS)

    async def _run_due(self, now: datetime.datetime | None = None) -> bool:
        """把本睡觉周期还没跑成的会话跑一遍；返回还有没有失败待重试的。"""
        if not self.enabled:
            return False
        moment = now or _today()
        state = self._load()
        cycle = sleep_cycle_key(moment)
        pending = False
        for umo in self.sessions:
            if state.get(umo) == cycle:
                continue
            ok, text = await self.v2.auto_compact(umo, self.keep)
            skipped = (not ok) and "不值得压" in text
            if ok or skipped:
                state[umo] = cycle
                self._save(state)
                logger.info(
                    "[super_enhance/daily_compact] %s %s（睡眠周期 %s）：%s",
                    umo,
                    "压好了" if ok else "跳过",
                    cycle,
                    text.replace("\n", " "),
                )
            else:
                pending = True
                logger.error(
                    "[super_enhance/daily_compact] %s 没压成（%d 分钟后再试）：%s",
                    umo,
                    RETRY_SECONDS // 60,
                    text,
                )
        return pending

    async def _sleep_or_wake(self, wait_seconds: float) -> None:
        wait = max(5.0, min(float(wait_seconds), float(POLL_SECONDS)))
        if self._wake is None:
            await asyncio.sleep(wait)
            return
        self._wake.clear()
        try:
            await asyncio.wait_for(self._wake.wait(), timeout=wait)
        except asyncio.TimeoutError:
            pass

    async def _loop(self) -> None:
        await asyncio.sleep(START_DELAY_SECONDS)
        while True:
            now = _today()
            try:
                should_run, wait = self._evaluate_wait(now)
                if should_run:
                    pending = await self._run_due(now)
                    if pending:
                        self._next_retry_at = _today() + datetime.timedelta(seconds=RETRY_SECONDS)
                        wait = float(RETRY_SECONDS)
                    else:
                        self._next_retry_at = None
                        wait = float(POLL_SECONDS)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.error("[super_enhance/daily_compact] 跑的时候出错", exc_info=True)
                self._next_retry_at = _today() + datetime.timedelta(seconds=RETRY_SECONDS)
                wait = float(RETRY_SECONDS)
            await self._sleep_or_wake(wait)
