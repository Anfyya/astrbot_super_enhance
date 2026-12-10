"""薄转发到 scenarios.seaside（保持外部导入路径兼容）。"""

from .scenarios.seaside import CHAT_LIFECYCLE, LIFECYCLE_RULES, STEP_LIFECYCLE_RULES

__all__ = ["LIFECYCLE_RULES", "STEP_LIFECYCLE_RULES", "CHAT_LIFECYCLE"]
