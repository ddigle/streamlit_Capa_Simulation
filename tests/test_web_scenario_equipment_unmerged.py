# Purpose: 합쳐지지 않는 옛 배포 흔적에서 새 서버 설비 화면이 일정 없이 여는지 본다.

"""새 서버 `equipment_scenarios.open_session` 의 일정 없이 엶 갈래(12차 g04).

지금 `resolve_equipment_session` 은 옛 배포 흔적이 공식과도 합쳐지지 않으면 「준비하지
못했습니다」 로 멈추지 않고 공통만 읽어 **일정 없이** 연다(배지 「일정 없이 엶」 · `SB-20`).
시나리오 관리 「설비 시나리오」 탭은 이어 쓰기 단추 대신 「이어 쓰기 막힘」 표지와 꺼진
「이대로 이어 쓰기」(풍선에 백업 복원)를 세운다(지금 화면 시험
`test_equipment_scenario_screens` 의 일정 없이 엶 시험). 새 서버는 전에 합치기 예외
(`EquipmentScenarioIncompatible`)를 그대로 내 그 탭 창구가 503 이었다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from test_equipment_migration_0027_scenarios import build_legacy_database
from test_equipment_scenario_repository import _add_unmergeable_trace

from capa_simulation import settings
from capa_simulation.components.equipment_scenario_management import CONTINUE_BLOCKED_LINE
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    from capa_simulation.api import app

    clear_equipment_repository()
    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    path = tmp_path / "equipment.duckdb"
    build_legacy_database(path)
    repository = DuckDBEquipmentRepository(path)
    repository.initialize()
    _add_unmergeable_trace(repository)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", path)
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "scenario.duckdb")
    yield
    app._SERVED["data_dir"] = before
    clear_equipment_repository()


def _api() -> Any:
    from starlette.applications import Starlette
    from starlette.routing import Mount

    from capa_simulation.api import (
        equipment_drafts,
        equipment_scenario_tools,
        equipment_scenarios,
    )
    from capa_simulation.api.app import ApiHeaders
    from capa_simulation.api.equipment_scenarios import EquipmentPairGate

    equipment_drafts.BOOK.clear()
    routes = [
        *equipment_scenarios.routes(),
        *equipment_scenario_tools.routes(),
        *equipment_drafts.ROUTES,
    ]
    return ApiHeaders(EquipmentPairGate(Starlette(routes=[Mount("/api/v1", routes=routes)])))


def _get(api: Any, path: str) -> tuple[int, dict[str, Any]]:
    answer = http(api, "GET", f"/api/v1{path}")
    body: dict[str, Any] = json.loads(answer.body)
    return answer.status, body.get("data") or body


def _post(api: Any, path: str, sent: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    answer = http(
        api,
        "POST",
        f"/api/v1{path}",
        headers={"content-type": "application/json"},
        body=json.dumps(sent).encode("utf-8"),
    )
    body: dict[str, Any] = json.loads(answer.body)
    return answer.status, body.get("data") or body


def test_an_unmergeable_trace_opens_the_equipment_tab_without_schedules() -> None:
    """설비 시나리오 탭 화면 값 · 쓰기 도구 창구가 200 이고, 세션은 일정 없이 연 판(`unmerged`)
    이며 옛 배포 흔적 칸은 「이어 쓰기 막힘」 표지 · 꺼진 단추 풍선(이어 쓸 수 없음 · 백업
    복원)이다 — 지금 화면 단언과 같은 글."""
    from capa_simulation.api import equipment_scenarios

    api = _api()
    status, view = _get(api, "/views/scenario-management/equipment")
    assert status == 200, view
    status, tools = _get(api, "/equipment-scenarios/tools")
    assert status == 200, tools

    session = equipment_scenarios.open_session(str(settings.EQUIPMENT_DUCKDB_PATH), None)
    assert session.unmerged and session.snapshot is not None and session.snapshot.schedule is None
    assert session.notice is not None and "일정 없이 열었습니다" in session.notice
    assert "백업을 복원하세요" in session.notice

    legacy = tools.get("legacy")
    assert legacy is not None and legacy["kind"] == "blocked", legacy
    assert legacy["button"] == "이대로 이어 쓰기"
    mark = legacy["mark"]
    assert CONTINUE_BLOCKED_LINE == f":material/{mark['icon']}: {mark['text']}", mark
    assert "이어 쓸 수 없습니다" in legacy["help"] and "백업을 복원하세요" in legacy["help"]


def test_a_session_without_schedules_marks_no_unit_as_missing_one() -> None:
    """일정 없이 연 판은 모든 호기가 일정 없음이다 — 「일정 없음」 표지도 「이 시나리오에 넣기」 도
    세우지 않는다(그 호기만의 일이 아니고 저장도 막혀 있다)."""
    api = _api()
    status, draft = _post(api, "/equipment/drafts", {})
    assert status == 200, draft
    assert "일정 없이 열었습니다" in json.dumps(draft, ensure_ascii=False)
    assert draft["loader"]["unscheduledIds"] == []
    status, loaded = _post(
        api, f"/equipment/drafts/{draft['draft_id']}/load", {"names": ["설비01", "설비02"]}
    )
    assert status == 200, loaded
    rows = loaded["grid"]["rows"]
    assert [row["id"] for row in rows] == ["s:설비01"], rows
    assert all("schedule" not in row for row in rows)


def test_a_missing_revision_whose_move_also_fails_opens_unmerged_by_the_last_error() -> None:
    """고른 쌍의 리비전이 없고(KeyError) 옮길 곳(그 시나리오 최신)도 합쳐지지 않는 옛 배포 흔적 —
    지금 `resolve_equipment_session` 은 마지막 예외
    (`except EquipmentScenarioIncompatible as last`)로 갈라 일정 없이 열고 알림도 그 예외로
    짓는다. 새 서버도 같다(전에는 첫 예외 KeyError 를 내 멈춤 판이 섰다)."""
    from capa_simulation import equipment_scenario_activation as activation
    from capa_simulation.api import equipment_scenarios
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_scenario_catalog,
        load_merged_equipment_snapshot,
    )
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible

    database = str(settings.EQUIPMENT_DUCKDB_PATH)
    catalog = load_equipment_scenario_catalog(database)
    official = activation._default_selection(catalog)
    assert official is not None and official[1] is not None
    common = latest_equipment_revision_id(database)
    assert common is not None
    with pytest.raises(KeyError):
        load_merged_equipment_snapshot(database, common, "no-such-revision")
    with pytest.raises(EquipmentScenarioIncompatible) as caught:
        load_merged_equipment_snapshot(database, common, official[1])

    session = equipment_scenarios.open_session(database, (official[0], "no-such-revision"))
    assert session.unmerged and session.snapshot is not None and session.snapshot.schedule is None
    assert session.notice == activation.unmerged_trace_notice(caught.value)
    assert session.schedule_revision_id == "no-such-revision"
