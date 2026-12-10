"""可插拔住处场景包：将特定住处（如海边小镇船屋）的地点分区、提示词本地化、
生活常识与实况提醒从通用引擎解耦。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class PlaceZone:
    """按住处定义的地点分区 token 表（唯一真源，替代全库 4 套分裂词表）。"""

    indoor_tokens: tuple[str, ...] = ()
    deck_tokens: tuple[str, ...] = ()
    outdoor_home_tokens: tuple[str, ...] = ()
    route_tokens: tuple[str, ...] = ("路上", "回船", "往", "走回", "步行", "快艇", "渡船", "路边")

    def classify(self, place: str, *, at_home: bool | None = None) -> str:
        """返回 'indoor' | 'deck' | 'outdoor_home' | 'route' | 'away'。"""
        p = str(place or "").strip()
        if not p:
            return "indoor" if at_home is not False else "away"
        if any(tok in p for tok in self.deck_tokens):
            return "deck"
        if any(tok in p for tok in self.outdoor_home_tokens):
            return "outdoor_home"
        if any(tok in p for tok in self.indoor_tokens):
            return "indoor"
        if at_home is False:
            return "route" if any(tok in p for tok in self.route_tokens) else "away"
        if any(tok in p for tok in self.route_tokens):
            return "route"
        return "indoor" if at_home else "away"

    def is_home_interior(self, place: str, *, at_home: bool | None = None) -> bool:
        return self.classify(place, at_home=at_home) == "indoor"

    def is_deck_or_outdoor_home(self, place: str, *, at_home: bool | None = None) -> bool:
        return self.classify(place, at_home=at_home) in ("deck", "outdoor_home")

    def is_outside_place(self, place: str, *, at_home: bool | None = None) -> bool:
        return self.classify(place, at_home=at_home) != "indoor"


@dataclass(frozen=True)
class ScenarioPack:
    """单个住处的完整场景配置包。"""

    home: str
    zones: PlaceZone = field(default_factory=PlaceZone)
    word_replacements: tuple[tuple[str, str], ...] = ()
    lifecycle_rules: str = ""
    step_lifecycle_rules: str = ""
    chat_lifecycle_note: str = ""
    living_note: str = ""
    has_tide: bool = False
    has_supply_ship: bool = False
    has_lamp_oil: bool = False
    has_heat_map: bool = False
    cold_snap_dates: dict[str, str] = field(default_factory=dict)
    nudge_builder: Callable[..., str] | None = None

    def localize(self, text: str) -> str:
        if not text or not self.word_replacements:
            return text
        out = text
        for old, new in self.word_replacements:
            out = out.replace(old, new)
        return out


_DEFAULT_ZONES = PlaceZone(
    indoor_tokens=("堂屋", "灶房", "卧房", "屋里", "室内", "房里", "客厅", "厨房", "卧室", "病房"),
    deck_tokens=("廊下", "走廊", "阳台", "露台"),
    outdoor_home_tokens=("院子", "门口", "后院", "前院"),
)

_DEFAULT_PACK = ScenarioPack(home="默认", zones=_DEFAULT_ZONES)
_REGISTRY: dict[str, ScenarioPack] = {}


def register(pack: ScenarioPack) -> ScenarioPack:
    _REGISTRY[pack.home] = pack
    return pack


def get_scenario(home: str) -> ScenarioPack:
    key = str(home or "").strip()
    if key in _REGISTRY:
        return _REGISTRY[key]
    return _DEFAULT_PACK


def localize(text: str, home: str) -> str:
    return get_scenario(home).localize(text)


# 注册内置场景包
from . import seaside as _seaside  # noqa: E402,F401
