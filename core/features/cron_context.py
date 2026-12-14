"""主动对话（cron）上下文裁剪：只把最近一段时间的纯对话正文喂进去。

AstrBot 的 cron 唤醒（``cron/manager.py::_woke_main_agent``）会把整份会话历史
塞进本次请求，里面混着 think / encrypted / tool_calls / 工具结果——聊天久了以后，
每次主动对话都是一次全量请求，token 成本极高。

本模块在内存里把这次请求的 ``req.contexts`` 换成「最近 N 小时内的 user/assistant
纯文本消息」：

- 不动数据库：``req.conversation.history``（随后写回历史用的那一份）保持完整；
- 不影响普通聊天：只有 cron 事件会被裁；
- 失败不静默：任何异常/失效都会把原因直接发到会话窗口。

实现：包装 ``astrbot.core.astr_main_agent.build_main_agent``。cron 路径在
``_woke_main_agent`` 里是函数内 import（每次重新取属性），patch 模块属性即可命中；
普通聊天走的是别处持有的引用，不受影响。
"""

import copy
import datetime
import json
import re
import time

from astrbot.api import logger
from astrbot.core.message.components import Plain
from astrbot.core.message.message_event_result import MessageChain

from ..common import text as text_utils
from ..common.patching import PatchSet
from ..config_view import SectionConfig
from . import error_voice

# cron 事件在 extras 里带这两个键；用它把主动对话和普通聊天区分开
CRON_EXTRA_KEYS = ("cron_job", "cron_payload")
CRON_CONV_EXTRA = "_super_enhance_cron_conv"
OUR_CRON_PREFIX = "超级增强·"
FINAL_CRON_TOOLS = frozenset({"send_message_to_user", "show_view", "send_view", "tell", "start_doing"})
CONVERSATION_TTL_SECONDS = 900
_cron_conversations: dict[str, list[tuple[object, float]]] = {}


def is_cron_event(event) -> bool:
    if event is None:
        return False
    for key in CRON_EXTRA_KEYS:
        try:
            if event.get_extra(key):
                return True
        except Exception:
            break
    extras = getattr(event, "extras", None)
    if isinstance(extras, dict) and any(key in extras for key in CRON_EXTRA_KEYS):
        return True
    return type(event).__name__ == "CronMessageEvent"


def is_plugin_cron_event(event) -> bool:
    if not is_cron_event(event):
        return False
    try:
        job = event.get_extra("cron_job") or {}
    except Exception:
        job = {}
    return isinstance(job, dict) and str(job.get("name") or "").startswith(OUR_CRON_PREFIX)


def _prune_cron_conversations() -> None:
    now = time.time()
    for key, stack in list(_cron_conversations.items()):
        fresh = [(conv, stamp) for conv, stamp in stack if now - stamp <= CONVERSATION_TTL_SECONDS]
        if fresh:
            _cron_conversations[key] = fresh
        else:
            _cron_conversations.pop(key, None)


def remember(umo: str, conversation, event=None) -> None:
    if umo and conversation is not None:
        _prune_cron_conversations()
        key = str(umo)
        stack = [item for item in _cron_conversations.get(key, []) if item[0] is not conversation]
        stack.append((conversation, time.time()))
        _cron_conversations[key] = stack
        if event is not None and hasattr(event, "set_extra"):
            try:
                event.set_extra(CRON_CONV_EXTRA, conversation)
            except Exception:
                pass


def get(umo: str, event=None):
    if event is not None and hasattr(event, "get_extra"):
        try:
            bound = event.get_extra(CRON_CONV_EXTRA)
            if bound is not None:
                return bound
        except Exception:
            pass
    _prune_cron_conversations()
    stack = _cron_conversations.get(str(umo or ""))
    return stack[-1][0] if stack else None


def forget(umo: str, conversation=None) -> None:
    key = str(umo or "")
    stack = _cron_conversations.get(key)
    if not stack:
        return
    if conversation is None:
        stack.pop()
    else:
        stack[:] = [item for item in stack if item[0] is not conversation]
    if not stack:
        _cron_conversations.pop(key, None)


def forget_event(event) -> None:
    if event is None:
        return
    umo = str(getattr(event, "unified_msg_origin", "") or "")
    conv = None
    if hasattr(event, "get_extra"):
        try:
            conv = event.get_extra(CRON_CONV_EXTRA)
        except Exception:
            conv = None
    if hasattr(event, "set_extra"):
        try:
            event.set_extra(CRON_CONV_EXTRA, None)
        except Exception:
            pass
    if conv is not None:
        forget(umo, conv)

TIME_RES = (text_utils.CURRENT_TIME_RE, text_utils.SENT_TIME_RE)

# 整块 system reminder 标签（含 User ID / Nickname / Current datetime 等元数据）
# /compact v2 写在会话开头的前情备忘
MEMO_PREFIX = text_utils.MEMO_PREFIX

STAMP_TAG_RE = text_utils.STAMP_TAG_RE

# AstrBot 的 cron 收尾会往历史里塞这两类系统噪声
SYSTEM_NOISE_TEXTS = text_utils.SYSTEM_NOISE_TEXTS
CRONJOB_PREFIX = text_utils.CRONJOB_PREFIX
CRONJOB_RESULT_MARK = "here is the result:"

NOTIFY_COOLDOWN_SECONDS = 600


class CronContextFeature:
    """把 cron 唤醒的上下文裁成「最近一段时间 + 纯对话正文」。"""

    def __init__(self, context, config) -> None:
        self.context = context
        self.config = config
        self.patches = PatchSet()
        self._notify_at: dict[str, float] = {}
        # cron 请求前处理回调（async (event, req)）：跑在 build_main_agent 之前，负责 prompt/contexts 准备
        self.cron_request_hooks: list = []
        # build_main_agent 装完人格与 system_reminder 后、agent_runner.reset() 冻结消息前的回调：
        # 确保 system_prompt（人格 → 声明 → 静态知识）与 extra_user_content_parts 顺序和私聊 100% 一致
        self.cron_post_build_hooks: list = []
        # AstrBot 把 cron 请求与 runner 都组好以后的回调（async (event, req)）：存请求快照等。
        self.cron_built_hooks: list = []

    # ---------- 配置 ----------

    @property
    def enabled(self) -> bool:
        return bool(self.config.get("enabled", False))

    @property
    def window_hours(self) -> float:
        try:
            value = float(self.config.get("window_hours", 24) or 24)
        except Exception:
            value = 24.0
        return max(0.5, min(value, 24.0 * 30))

    @property
    def max_messages(self) -> int:
        try:
            value = int(self.config.get("max_messages", 200) or 200)
        except Exception:
            value = 200
        return max(2, min(value, 2000))

    @property
    def notify_errors(self) -> bool:
        # 出错一律在会话里说一声（11-07 以前面板上有开关，一直开着）
        return True

    # ---------- 安装 / 卸载 ----------

    def install(self) -> None:
        try:
            from astrbot.core import astr_main_agent as ama
        except Exception as e:
            logger.error("[super_enhance/cron_ctx] 无法导入 astr_main_agent：%s", e)
            self._notify_targets_sync(
                "主动对话上下文裁剪未安装：无法导入 astr_main_agent（%s）" % e
            )
            return
        current = getattr(ama, "build_main_agent", None)
        if current is None:
            logger.error("[super_enhance/cron_ctx] 未找到 astr_main_agent.build_main_agent")
            self._notify_targets_sync(
                "主动对话上下文裁剪未安装：AstrBot 里找不到 build_main_agent（版本可能变了）"
            )
            return

        orig = getattr(current, "_super_enhance_cron_ctx_orig", None) or current
        feature = self

        async def patched(*args, **kwargs):
            event = kwargs.get("event")
            req = kwargs.get("req")
            is_cron = req is not None and is_cron_event(event)
            remembered: tuple[str, object] | None = None
            try:
                # 登记本次 cron 用的会话对象：cross_session 要把主动消息并入历史
                # （这一步与下面的裁剪开关无关，始终执行）。
                if is_cron:
                    conv = getattr(req, "conversation", None)
                    umo = getattr(event, "unified_msg_origin", "") or ""
                    if conv is not None:
                        remember(umo, conv, event=event)
                        remembered = (umo, conv)
                    for hook in list(feature.cron_request_hooks):
                        try:
                            await hook(event, req)
                        except Exception:
                            logger.error(
                                "[super_enhance/cron_ctx] cron 预处理失败", exc_info=True
                            )
                if feature.enabled:
                    await feature._maybe_trim(event, req)
            except Exception:
                logger.error("[super_enhance/cron_ctx] cron 钩子异常", exc_info=True)
            want_defer = is_cron and bool(kwargs.get("apply_reset", True)) and bool(feature.cron_post_build_hooks)
            call_kwargs = {**kwargs, "apply_reset": False} if want_defer else kwargs
            try:
                result = await orig(*args, **call_kwargs)
            except BaseException:
                if remembered is not None:
                    forget(*remembered)
                raise
            if result is not None and is_cron_event(event):
                built = getattr(result, "provider_request", None) or req
                runner = getattr(result, "agent_runner", None)
                if want_defer:
                    for hook in list(feature.cron_post_build_hooks):
                        try:
                            await hook(event, built)
                        except Exception:
                            logger.error(
                                "[super_enhance/cron_ctx] cron 装完人格后补注入失败", exc_info=True
                            )
                try:
                    feature._prepare_built_cron(event, built, runner, remembered=remembered)
                except Exception:
                    logger.error("[super_enhance/cron_ctx] cron 后置工具与一步收尾装配失败", exc_info=True)
                if want_defer:
                    reset_coro = getattr(result, "reset_coro", None)
                    if reset_coro is not None:
                        try:
                            await reset_coro
                            result.reset_coro = None
                        except BaseException:
                            if remembered is not None:
                                forget(*remembered)
                            raise
                for hook in list(feature.cron_built_hooks):
                    try:
                        await hook(event, built)
                    except Exception:
                        logger.error("[super_enhance/cron_ctx] cron 请求组好以后的回调失败", exc_info=True)
                try:
                    feature._sync_skill_like_tools(runner)
                except Exception:
                    logger.error("[super_enhance/cron_ctx] 同步 skills_like 工具集失败", exc_info=True)
                if remembered is not None and runner is None:
                    forget(*remembered)
            elif remembered is not None:
                forget(*remembered)
            return result

        self.patches.add(
            ama,
            "build_main_agent",
            orig,
            patched,
            marker="_super_enhance_cron_ctx_orig",
        )
        logger.info(
            "[super_enhance/cron_ctx] 已安装 cron 钩子（上下文裁剪=%s，窗口 %s 小时，上限 %d 条）",
            "开" if self.enabled else "关",
            self.window_hours,
            self.max_messages,
        )

    def uninstall(self) -> None:
        try:
            if self.patches.uninstall():
                logger.info("[super_enhance/cron_ctx] 已卸载主动对话上下文裁剪")
        except Exception:
            logger.error("[super_enhance/cron_ctx] 卸载失败", exc_info=True)

    # ---------- cron 工具清理与一步收尾 ----------

    def _prepare_built_cron(self, event, built, runner, *, remembered: tuple[str, object] | None = None) -> None:
        """build_main_agent 之后：同步摘除闲置内置工具（保持与私聊工具表一致以命中缓存），装一步收尾与会话释放包装。"""
        if getattr(built, "_se_strip_idle_tools", False):
            from .bot_dialog import IDLE_BUILTIN_TOOLS
            raw_set = getattr(runner, "_skill_like_raw_tool_set", None)
            if raw_set is not None and hasattr(raw_set, "remove_tool"):
                for tname in IDLE_BUILTIN_TOOLS:
                    raw_set.remove_tool(tname)
        if runner is not None and is_plugin_cron_event(event):
            self._install_one_step_finish(event, runner)
        if runner is not None and remembered is not None:
            self._install_conv_cleanup(event, runner, remembered[0], remembered[1])

    @staticmethod
    def _install_conv_cleanup(event, runner, umo: str, conv) -> None:
        """在 cron runner 跑完或异常退出时自动释放登记的会话对象，防止永久残留。"""
        if getattr(runner, "_se_cron_cleanup", False):
            return
        orig_step = getattr(runner, "step", None)
        if orig_step is None:
            return
        released = False

        def release() -> None:
            nonlocal released
            if released:
                return
            released = True
            forget(umo, conv)
            if event is not None and hasattr(event, "get_extra") and hasattr(event, "set_extra"):
                try:
                    if event.get_extra(CRON_CONV_EXTRA) is conv:
                        event.set_extra(CRON_CONV_EXTRA, None)
                except Exception:
                    pass

        async def wrapped_step(*s_args, **s_kwargs):
            failed = False
            try:
                async for item in orig_step(*s_args, **s_kwargs):
                    yield item
            except BaseException:
                failed = True
                raise
            finally:
                done = failed
                if not done:
                    try:
                        done = bool(runner.done())
                    except Exception:
                        done = True
                if done:
                    release()

        runner.step = wrapped_step
        runner._se_cron_cleanup = True

    @staticmethod
    def _sync_skill_like_tools(runner) -> None:
        raw_set = getattr(runner, "_skill_like_raw_tool_set", None) if runner is not None else None
        if raw_set is None or getattr(runner, "tool_schema_mode", None) != "skills_like":
            return
        req_set = getattr(getattr(runner, "req", None), "func_tool", None)
        if req_set is not None and hasattr(raw_set, "get_tool"):
            for t in getattr(req_set, "tools", None) or []:
                raw_tool = raw_set.get_tool(getattr(t, "name", ""))
                if raw_tool is not None and getattr(t, "description", None):
                    raw_tool.description = t.description
        if getattr(runner, "req", None) is not None and hasattr(raw_set, "get_light_tool_set"):
            runner.req.func_tool = raw_set.get_light_tool_set()
        if hasattr(raw_set, "get_param_only_tool_set"):
            runner._tool_schema_param_set = raw_set.get_param_only_tool_set()

    @staticmethod
    def _tool_result_map(messages: list) -> dict[str, str]:
        out: dict[str, str] = {}
        for msg in messages:
            role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
            if role != "tool":
                continue
            tc_id = str((msg.get("tool_call_id") if isinstance(msg, dict) else getattr(msg, "tool_call_id", "")) or "")
            content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
            if isinstance(content, list):
                content = " ".join(
                    str(p.get("text") if isinstance(p, dict) else getattr(p, "text", "") or "")
                    for p in content
                )
            if tc_id:
                out[tc_id] = str(content or "")
        return out

    @staticmethod
    def _tool_result_failed(tool_name: str, res_text: str) -> bool:
        """判断同轮某个工具结果是否失败或被拦截。"""
        text = str(res_text or "").strip()
        if not text:
            return True
        low = text.lower()
        if low.startswith("error") or ("error:" in low[:40]):
            return True
        if ("次上限" in text and "本轮已调用" in text) or "请勿再调用此工具" in text:
            return True
        if tool_name == "send_message_to_user":
            return not (
                "Message sent to session" in text
                or "主人已明确休息，普通主动消息暂未发送" in text
            )
        if tool_name == "start_doing":
            return text.startswith("没写进去")
        if tool_name == "show_view":
            return "已经发给对方了" not in text
        if tool_name == "send_view":
            return text.startswith(("没发", "画面呈现没开"))
        if tool_name == "tell":
            return text.startswith(("没传过去", "没有内容", "认不出", "没有配置"))
        return False

    @classmethod
    def _should_finish_after_send(cls, current_umo: str, llm_resp, new_messages: list) -> bool:
        names = list(getattr(llm_resp, "tools_call_name", None) or [])
        if "send_message_to_user" not in names or not (set(names) <= FINAL_CRON_TOOLS):
            return False
        args_list = list(getattr(llm_resp, "tools_call_args", None) or [])
        ids_list = list(getattr(llm_resp, "tools_call_ids", None) or [])
        result_by_id = cls._tool_result_map(new_messages)
        if any("[SYSTEM NOTICE] User sent follow-up messages" in txt for txt in result_by_id.values()):
            return False
        sent_current = False
        for idx, t_name in enumerate(names):
            tc_id = str(ids_list[idx]) if idx < len(ids_list) else ""
            if not tc_id or tc_id not in result_by_id:
                return False
            res_text = result_by_id[tc_id]
            # 同轮任一工具（含兄弟工具）失败或被拦截时，不强行结束循环，留给模型处理
            if cls._tool_result_failed(t_name, res_text):
                return False
            if t_name != "send_message_to_user":
                continue
            raw_args = args_list[idx] if idx < len(args_list) else {}
            if isinstance(raw_args, str):
                try:
                    raw_args = json.loads(raw_args)
                except Exception:
                    return False
            if not isinstance(raw_args, dict):
                return False
            session_arg = str(raw_args.get("session") or "").strip()
            targets_current = (
                not session_arg
                or session_arg == current_umo
                or (":" not in session_arg and bool(current_umo) and current_umo.endswith(":" + session_arg))
            )
            if targets_current:
                sent_current = True
        return sent_current

    @classmethod
    def _install_one_step_finish(cls, event, runner) -> None:
        if getattr(runner, "_se_cron_one_step", False):
            return
        orig_iter = getattr(runner, "_iter_llm_responses_with_fallback", None)
        orig_step = getattr(runner, "step", None)
        if orig_iter is None or orig_step is None:
            return
        state = {"llm_resp": None}
        current_umo = str(getattr(event, "unified_msg_origin", "") or "")

        async def wrapped_iter(*i_args, **i_kwargs):
            async for resp in orig_iter(*i_args, **i_kwargs):
                if not getattr(resp, "is_chunk", False):
                    state["llm_resp"] = resp
                yield resp

        async def wrapped_step(*s_args, **s_kwargs):
            state["llm_resp"] = None
            msgs = getattr(getattr(runner, "run_context", None), "messages", None)
            msg_start = len(msgs) if isinstance(msgs, list) else 0
            async for item in orig_step(*s_args, **s_kwargs):
                yield item
            if runner.done():
                return
            llm_resp = state["llm_resp"]
            msgs_after = getattr(getattr(runner, "run_context", None), "messages", None)
            new_msgs = msgs_after[msg_start:] if isinstance(msgs_after, list) else []
            if llm_resp is None or not cls._should_finish_after_send(current_umo, llm_resp, new_msgs):
                return
            from astrbot.core.agent.runners.base import AgentState

            done_resp = copy.copy(llm_resp)
            done_resp.tools_call_name = []
            done_resp.tools_call_args = []
            done_resp.tools_call_ids = []
            if not getattr(done_resp, "completion_text", ""):
                done_resp.completion_text = ""
            runner.final_llm_resp = done_resp
            runner._transition_state(AgentState.DONE)
            if getattr(runner, "stats", None) is not None:
                runner.stats.end_time = time.time()
            try:
                await runner.agent_hooks.on_agent_done(runner.run_context, done_resp)
            except Exception:
                logger.error("[super_enhance/cron_ctx] 主动对话一步收尾 on_agent_done 出错", exc_info=True)
            if hasattr(runner, "_resolve_unconsumed_follow_ups"):
                runner._resolve_unconsumed_follow_ups()
            logger.info("[super_enhance/cron_ctx] 主动对话已通过 send_message_to_user 发完，一步收尾结束循环（%s）", current_umo)

        runner._iter_llm_responses_with_fallback = wrapped_iter
        runner.step = wrapped_step
        runner._se_cron_one_step = True

    # ---------- 裁剪 ----------

    async def _maybe_trim(self, event, req) -> None:
        if not self.enabled or req is None:
            return
        contexts = getattr(req, "contexts", None)
        if not isinstance(contexts, list) or not contexts:
            return
        if not self._is_cron_event(event):
            return
        # 已由 history_transcript 接管的私聊会话跳过 24h 二次裁剪，使主动与私聊生成的聊天记录 100% 同前缀命中缓存
        if getattr(req, "_super_enhance_transcript", None):
            return
        try:
            trimmed, stats = self.trim(contexts)
        except Exception as e:
            logger.error("[super_enhance/cron_ctx] 裁剪失败：%s", e, exc_info=True)
            await self._notify(
                event,
                "主动对话上下文裁剪失败：%s\n本轮已按原样全量发送。" % e,
            )
            return

        req.contexts = trimmed
        logger.info(
            "[super_enhance/cron_ctx] 主动对话上下文 %d 条/%d 字符 → %d 条/%d 字符%s",
            stats["before_n"],
            stats["before_chars"],
            stats["after_n"],
            stats["after_chars"],
            stats["note"],
        )
        if stats.get("warning"):
            await self._notify(event, stats["warning"])

    def trim(self, contexts: list) -> tuple[list, dict]:
        """把 contexts 裁成最近 window_hours 内的纯 user/assistant 文本。"""
        before_chars = len(json.dumps(contexts, ensure_ascii=False))
        times = [self._time_of(self._text_of(m)) for m in contexts]
        last_time = next((t for t in reversed(times) if t is not None), None)
        note = ""
        warning = ""

        if last_time is None:
            # 历史里完全没有可解析的时间戳：退回按条数裁剪，并告知（口径已失效）
            start = max(0, len(contexts) - self.max_messages)
            note = "（无时间戳，退回按条数）"
            warning = (
                "主动对话上下文裁剪：历史里找不到可解析的时间戳，"
                "已退回按最近 %d 条消息裁剪（窗口 %s 小时未生效）。"
                % (self.max_messages, self.window_hours)
            )
        else:
            cutoff = last_time - datetime.timedelta(hours=self.window_hours)
            start = 0
            for i in range(len(contexts) - 1, -1, -1):
                t = times[i]
                if t is not None and t < cutoff:
                    start = i + 1
                    break

        # 开头的前情备忘（/compact v2、每天 0 点压缩写的）没有时间戳，裁窗口时会跟着更早的摘录一起被切掉：始终留着
        memo = None
        if start > 0 and contexts and contexts[0].get("role") == "user" \
                and self._text_of(contexts[0]).strip().startswith(MEMO_PREFIX):
            memo = contexts[0]

        kept: list[dict] = []
        for message in ([memo] if memo is not None else []) + list(contexts[start:]):
            role = message.get("role")
            if role not in ("user", "assistant"):
                continue
            text = self._clean_text(role, self._text_of(message))
            if not text:
                continue
            kept.append({"role": role, "content": text})

        if len(kept) > self.max_messages:
            head = kept[:1] if memo is not None and kept and kept[0]["content"].startswith(MEMO_PREFIX) else []
            kept = head + kept[-(self.max_messages - len(head)) :]

        stats = {
            "before_n": len(contexts),
            "before_chars": before_chars,
            "after_n": len(kept),
            "after_chars": len(json.dumps(kept, ensure_ascii=False)),
            "note": note,
            "warning": warning,
        }
        return kept, stats

    # ---------- 工具 ----------

    @staticmethod
    def _is_cron_event(event) -> bool:
        return is_cron_event(event)

    @staticmethod
    def _text_of(message) -> str:
        return text_utils.text_of(message, plain=True)

    def _clean_text(self, role: str, raw: str) -> str:
        """清掉系统噪声与元数据，时间戳只留一个最短的标签。"""
        text = (raw or "").strip()
        if not text:
            return ""
        if role == "user":
            if text in SYSTEM_NOISE_TEXTS:
                return ""
            return self._strip_stamps(text)
        # assistant
        if text.startswith(CRONJOB_PREFIX):
            # cron 的收尾摘要只是“任务已执行”的流水账（含工具调用描述），
            # 不含她实际说出去的话，直接丢掉。
            return ""
        return self._strip_stamps(text)

    def _strip_stamps(self, text: str) -> str:
        moments = []

        def repl(match) -> str:
            body = match.group("body") or ""
            moment = self._time_of(body)
            if moment is not None:
                moments.append(moment)
            if "系统代发" in body:
                # 报错兜底时写进历史的说明（error_voice）：留着，她才知道那句不是自己说的
                return "（%s）" % " ".join(body.split())
            return ""

        cleaned = STAMP_TAG_RE.sub(repl, text)
        cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
        if not cleaned:
            return ""
        if moments:
            # 留一个最短的时间戳标签（不再写成「[10-17 23:03] 正文」）：聊天记录（history_transcript）
            # 靠这个标签分清「备忘后面的摘录」和「之后的原话」，没了它主动对话的最近原话全被当成旧摘录（2026-10-18）
            return "%s\n<system_reminder>Current datetime: %s</system_reminder>" % (
                cleaned, moments[0].strftime("%Y-%m-%d %H:%M"))
        return cleaned

    @staticmethod
    def _time_of(text: str):
        return text_utils.time_of(text)

    # ---------- 通知 ----------

    def _notify_targets(self) -> list[str]:
        """安装期出错时的通知目标：取 life_state 的主动对话目标/会话名单。"""
        try:
            # life_state 在面板里分了小组，按键名取要走 SectionConfig
            life = SectionConfig(self.config.root(), "life_state")
        except Exception:
            life = {}
        targets = []
        for key in ("proactive_targets", "session_list"):
            value = life.get(key)
            if isinstance(value, list):
                targets.extend(str(x) for x in value if str(x).strip())
        seen = []
        for item in targets:
            if item not in seen:
                seen.append(item)
        return seen

    async def _notify(self, event, text: str) -> None:
        if not self.notify_errors:
            return
        umo = ""
        try:
            umo = event.unified_msg_origin
        except Exception:
            umo = ""
        if not umo:
            targets = self._notify_targets()
            umo = targets[0] if targets else ""
        if not umo:
            logger.warning("[super_enhance/cron_ctx] 无通知目标，仅记录日志：%s", text)
            return
        # 这次主动消息还在跑：补进历史要并到它登记的会话对象上，收尾时一起写库
        live_conv = get(umo, event=event) if self._is_cron_event(event) else None
        await self._send(umo, text, live_conv)

    def _notify_targets_sync(self, text: str) -> None:
        """安装期（无事件）同步通知。"""
        if not self.notify_errors:
            return
        targets = self._notify_targets()
        if not targets:
            logger.warning("[super_enhance/cron_ctx] 无通知目标，仅记录日志：%s", text)
            return
        import asyncio

        async def runner() -> None:
            await self._send(targets[0], text)

        try:
            asyncio.create_task(runner())
        except Exception:
            logger.error("[super_enhance/cron_ctx] 通知发送失败", exc_info=True)

    async def _send(self, umo: str, text: str, live_conv=None) -> None:
        now = datetime.datetime.now().timestamp()
        key = text[:60]
        if now - self._notify_at.get(key, 0) < NOTIFY_COOLDOWN_SECONDS:
            return
        self._notify_at[key] = now
        # 设置里给这个机器人备了句子就用她的口吻说，出了什么错只进日志
        voiced = error_voice.pick_for_umo(self.config, "cron", umo)
        sent = voiced or "[超级增强] " + text
        try:
            await self.context.send_message(umo, MessageChain(chain=[Plain(sent)]))
            logger.info("[super_enhance/cron_ctx] 已通知 %s：%s", umo, voiced or text)
            if voiced:
                logger.info("[super_enhance/cron_ctx] （出错原因：%s）", text)
        except Exception:
            logger.error("[super_enhance/cron_ctx] 通知发送失败", exc_info=True)
            return
        await error_voice.note_sent_error(self.context, self.config, umo, sent, text, live_conv)
