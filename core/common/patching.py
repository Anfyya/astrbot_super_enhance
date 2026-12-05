"""运行期猴子补丁的小型安装/卸载器。"""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class Patch:
    owner: Any
    name: str
    original: Any
    wrapped: Any
    slot: Any = None
    box: list[Any] | None = None


def current(owner, name: str):
    """优先取类自身的方法，避免拿到父类实现当成本类包装。"""
    return owner.__dict__.get(name) or getattr(owner, name)


def _make_slot(original: Any, wrapped: Any) -> tuple[Any, list[Any]]:
    """包一层可解绑代理壳：外层被别的插件继续包装时，卸载仅令壳退回透传，不覆盖外层钩子。"""
    box: list[Any] = [wrapped]

    if inspect.isasyncgenfunction(wrapped):
        async def slot(*args, **kwargs):
            async for item in box[0](*args, **kwargs):
                yield item
    elif inspect.isgeneratorfunction(wrapped):
        def slot(*args, **kwargs):
            yield from box[0](*args, **kwargs)
    elif inspect.iscoroutinefunction(wrapped):
        async def slot(*args, **kwargs):
            res = box[0](*args, **kwargs)
            return (await res) if inspect.isawaitable(res) else res
    else:
        def slot(*args, **kwargs):
            return box[0](*args, **kwargs)

    for attr in ("__name__", "__qualname__", "__doc__", "__module__"):
        val = getattr(wrapped, attr, None)
        if val is None:
            val = getattr(original, attr, None)
        if val is not None:
            try:
                setattr(slot, attr, val)
            except Exception:
                pass
    setattr(slot, "_patch_detached", False)
    setattr(slot, "_patch_original", original)
    return slot, box


def apply(
    owner,
    name: str,
    factory: Callable[[Any], Any],
    *,
    marker: str = "_super_enhance_orig",
) -> Patch:
    """用 factory(原函数) 换掉 owner.name，并打上可识别的包装标记。"""
    active = current(owner, name)
    original = getattr(active, marker, None) or active
    return attach(owner, name, original, factory(original), marker=marker)


def attach(
    owner,
    name: str,
    original: Any,
    wrapped: Any,
    *,
    marker: str = "_super_enhance_orig",
) -> Patch:
    """登记一个已经构造好的包装函数并替换目标属性。"""
    slot, box = _make_slot(original, wrapped)
    setattr(slot, marker, original)
    setattr(slot, "__wrapped__", original)
    setattr(owner, name, slot)
    return Patch(owner, name, original, wrapped, slot=slot, box=box)


def restore(patch: Patch) -> None:
    if patch.box is not None:
        patch.box[0] = patch.original
    expected = patch.slot if patch.slot is not None else patch.wrapped
    if patch.slot is not None:
        setattr(patch.slot, "_patch_detached", True)
    if current(patch.owner, patch.name) is expected:
        target = patch.original
        while getattr(target, "_patch_detached", False):
            nxt = getattr(target, "_patch_original", target)
            if nxt is target:
                break
            target = nxt
        setattr(patch.owner, patch.name, target)


class PatchSet:
    """同一功能安装的多处补丁，按反序卸载。"""

    def __init__(self) -> None:
        self.items: list[Patch] = []

    def patch(self, owner, name: str, factory, *, marker: str = "_super_enhance_orig") -> Any:
        item = apply(owner, name, factory, marker=marker)
        self.items.append(item)
        return item.slot

    def add(self, owner, name: str, original: Any, wrapped: Any, *, marker: str = "_super_enhance_orig") -> Any:
        item = attach(owner, name, original, wrapped, marker=marker)
        self.items.append(item)
        return item.slot

    def uninstall(self) -> int:
        count = len(self.items)
        for item in reversed(self.items):
            restore(item)
        self.items.clear()
        return count

    def __bool__(self) -> bool:
        return bool(self.items)

    def __len__(self) -> int:
        return len(self.items)
