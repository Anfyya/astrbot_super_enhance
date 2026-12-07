"""动态生活状态（自研实现）：生成、注入、主动对话、查询。"""

__all__ = ["LifeStateService"]


def __getattr__(name: str):
    if name == "LifeStateService":
        from .service import LifeStateService
        return LifeStateService
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
