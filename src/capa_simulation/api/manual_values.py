# Purpose: 새 서버의 계산과 화면이 그 계산에 넣는 설비 일정 리비전의 입력 비가동을 읽는 한 자리다.

"""입력 비가동은 설비 시나리오마다 따로다(설비 `0039` — 일정 리비전이 든다).

새 서버의 여섯 자리(Preference · Static 대비 일정 · 공정 Capa 상세 · 필요 단축 일정 · 제약
시뮬레이션 · Space 필요 단축)는 모두 이 함수로 읽는다 — **설비 표를 꺼낸 바로 그 세션**의 리비전이라
설비 일정과 입력 비가동이 늘 같은 리비전의 것이다. 요청 쌍(`requested_pair`)으로 따로 읽지 않는다 —
HOME 에서 들어온 공정 Capa 상세처럼 요청 쌍이 아니라 공식을 그리는 자리가 있다.

공식 값만 읽는 지금 앱의 함수(`equipment_cache.load_manual_downtime` · `shortening_source.
manual_downtime_for`)는 새 서버가 부르지 않는다(`tests/test_web_manual_downtime_sources.py`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.services.manual_downtime import ManualDowntime


def manual_schedule_id(session: EquipmentSession) -> str | None:
    """이 세션이 셈에 넣는 일정 리비전 — 합친 저장본의 것, 일정 없이 연 세션이면 고른 리비전."""
    schedule = session.snapshot.schedule if session.snapshot is not None else None
    return schedule.schedule_revision_id if schedule is not None else session.schedule_revision_id


def manual_downtime_of(database: str, session: EquipmentSession) -> ManualDowntime:
    """이 세션의 입력 비가동. 못 읽으면 `BOOTSTRAP_ERRORS` 를 그대로 올린다 — 빈 값으로 물러서지
    않는다(가용이 말없이 커진다)."""
    from capa_simulation.persistence.equipment_cache import load_schedule_manual_downtime

    return load_schedule_manual_downtime(database, manual_schedule_id(session))


__all__ = ["manual_downtime_of", "manual_schedule_id"]
