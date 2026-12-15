# Purpose: 두 공통 대장 리비전의 호기 키를 견줘 그때 호기가 지금 어느 호기인지 잇는다.

"""호기 이름 잇기 — 이름을 바꿔도 같은 호기는 하나로 본다.

기준선 · 누적 진척 넣기 스냅숏은 저장할 때의 이름으로 굳어 있다. 앱 안의 이름 바꾸기(Space · 호기
상세 · 표 칸)는 **호기 키**를 지키므로, 그때 공통 대장 리비전과 지금 리비전의 이름 대장
(`UnitLedger`)을 키로 맞대면 옛 이름이 지금 어느 이름인지 안다. 이력 표는 없다 — 저장본마다 든 키가
근거다.

단위는 **설비키**(Main 설비, 없으면 설비명 — `equipment_units.unit_keys` 와 같은 규칙, 필요 단축
일정의 `호기`)다. 잇는 규칙은 이렇다.

- 그때 이름 아래 키가 하나라도 지금 그 이름 아래 있으면 그 이름 그대로다(모듈이 들고 나도 같은
  설비).
- 이름이 다르면 **모두 그대로 옮겨 간 것만** 잇는다 — 그때 키가 모두 지금 한 설비 아래 있고, 그
  설비의 키 가운데 그때도 있던 것이 모두 그 설비의 것일 때. 맞바꿈(A↔B) · 사슬(A→B→C) · 「A→B 뒤
  새 A」 가 그대로 풀린다. 묶음이 갈라지거나 합쳐졌으면 잇지 않는다.
- 키가 지금 없으면(지웠다 다시 넣음 · 엑셀 · CSV 로 통째로 바꿈) 이을 근거가 없다 — 부르는 쪽이
  이름으로 짝짓는다.

순수 함수다 — 이름 대장은 `persistence/equipment_cache.load_unit_ledger` 가 준다.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import cached_property

from capa_simulation.services.equipment_scenario import UnitLedger

__all__ = ["NO_LINEAGE", "UnitLineage", "unit_lineage"]


@dataclass(frozen=True)
class UnitLineage:
    """그때 호기(설비키) → 지금 호기. 없는 호기는 이을 근거가 없는 것이다."""

    links: Mapping[str, str] = field(default_factory=dict)
    """이름이 그대로인 호기도 든다(같은 호기임을 키로 안다)."""

    units: frozenset[str] = frozenset()
    """지금 대장의 호기 모두."""

    token: str = ""
    """캐시 키에 실을 글 — 두 리비전 id(내용은 불변). 이을 것이 없으면 빈 글."""

    @cached_property
    def origins(self) -> Mapping[str, str]:
        """지금 호기 → 그때 이름(`links` 를 뒤집은 것 — 지금 호기 하나에 그때 호기 하나뿐이다).
        그때도 있던 지금 호기만 든다."""
        return {now: then for then, now in self.links.items()}

    def displaced(self, unit: str) -> bool:
        """이을 근거가 없는 그때 호기인데 그 이름을 지금은 그때의 다른 호기가 쓴다(B 를 지우고 A 를
        B 로 바꿈) — 이름이 같아도 같은 호기가 아니다."""
        return unit not in self.links and unit in self.origins

    def covers(self, units: Iterable[str]) -> bool:
        """지금 호기가 모두 이 대장의 것인가 — 다른 리비전으로 낸 표(남이 막 저장한 사이 · 합성
        샘플)에 이 지도를 걸지 않게."""
        return self.units.issuperset(units)


NO_LINEAGE = UnitLineage()
"""이을 근거가 없는 지도 — 이름으로만 짝짓는다."""


def unit_lineage(past: UnitLedger, current: UnitLedger, *, token: str = "") -> UnitLineage:
    """그때 이름 대장(`past`)의 호기를 지금 대장(`current`)의 호기에 잇는다(모듈 설명의 규칙). 어느
    쪽이든 비었으면 `NO_LINEAGE` 다."""
    if not past or not current:
        return NO_LINEAGE
    before, after = _keys_by_unit(past), _keys_by_unit(current)
    then = {key: unit for unit, keys in before.items() for key in keys}
    now = {key: unit for unit, keys in after.items() for key in keys}
    links = {unit: unit for key, unit in then.items() if now.get(key) == unit}
    for unit, keys in before.items():
        if unit in links:
            continue
        holders = {now.get(key) for key in keys}
        holder = holders.pop()
        if holder is None or holders:
            continue
        if {then[key] for key in after[holder] if key in then} == {unit}:
            links[unit] = holder
    return UnitLineage(links=links, units=frozenset(after), token=token)


def _keys_by_unit(ledger: UnitLedger) -> dict[str, list[str]]:
    units: dict[str, list[str]] = {}
    for name, parent, key in ledger:
        units.setdefault(parent.strip() or name.strip(), []).append(key)
    return units
