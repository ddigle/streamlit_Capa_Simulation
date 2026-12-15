# Purpose: 고른 설비 시나리오 쌍(머리 X-Capa-Eq)이 모든 설비 창구의 설비 세션을 정하는지 지킨다.

"""새 서버 설비 쌍 문(`api.equipment_scenarios.EquipmentPairGate`)과 설비 세션 입구.

지금 앱은 사이드바가 고른 설비 시나리오 쌍을 세션이 들고, 모든 설비 화면 · Capa 계산 · 저장이 그
쌍을 따른다. 새 판은 브라우저가 쌍을 들고 요청마다 싣는다 — 이 시험은 문이 쌍을 요청 문맥에 담고,
설비 창구 모두가 쓰는 입구(`space_editor.open_session`)가 그 쌍을 여는지, 쌍이 없으면 지금처럼
새 세션 기본값인지, 꼴이 틀리면 422 인지 본다(D1). 그 탭의 설비 편집 확인 창구도 본다.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import equipment_scenarios, space_editor


def _probe_app() -> Any:
    def seen(_request: Request) -> JSONResponse:
        pair = equipment_scenarios.requested_pair()
        return JSONResponse({"pair": list(pair) if pair else None})

    return equipment_scenarios.EquipmentPairGate(Starlette(routes=[Route("/seen", seen)]))


def test_the_gate_reads_the_header_then_the_download_query() -> None:
    app = _probe_app()
    response = http(app, "GET", "/seen")
    assert json.loads(response.body) == {"pair": None}
    response = http(app, "GET", "/seen", headers={"x-capa-eq": "scn-b:"})
    assert json.loads(response.body) == {"pair": ["scn-b", None]}
    response = http(app, "GET", "/seen?eq_pair=scn-a:rev-1")
    assert json.loads(response.body) == {"pair": ["scn-a", "rev-1"]}
    # 질의 `eq` 는 공정 Capa 상세 들어오는 길의 카드 값이다 — 쌍으로 읽지 않는다.
    response = http(app, "GET", "/seen?eq=3")
    assert response.status == 200 and json.loads(response.body) == {"pair": None}


def test_a_malformed_pair_is_refused_before_any_route() -> None:
    response = http(_probe_app(), "GET", "/seen", headers={"x-capa-eq": "bad pair"})
    assert response.status == 422
    assert json.loads(response.body)["error"] == "bad_pair"


def test_every_equipment_route_opens_the_requested_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    """설비 창구(가용설비 현황 · Space · 공정 Capa 상세 · 제약 시뮬 · 필요 단축 · 설비 마스터
    편집본)는 모두 `space_editor.open_session` 으로 세션을 연다 — 그 입구가 요청의 쌍을 넘긴다."""
    opened: list[Any] = []

    def fake(database: str, pair: Any, **_options: Any) -> str:
        opened.append((database, pair))
        return "session"

    monkeypatch.setattr(equipment_scenarios, "open_session", fake)

    def route(_request: Request) -> JSONResponse:
        return JSONResponse({"session": space_editor.open_session("eq.duckdb")})

    app = equipment_scenarios.EquipmentPairGate(Starlette(routes=[Route("/open", route)]))
    http(app, "GET", "/open")
    http(app, "GET", "/open", headers={"x-capa-eq": "scn-b:rev-2"})
    assert opened == [("eq.duckdb", None), ("eq.duckdb", ("scn-b", "rev-2"))]


def test_the_served_api_carries_the_gate() -> None:
    from capa_simulation.api.app import api_app

    layer: Any = api_app()
    seen: list[str] = []
    while layer is not None and len(seen) < 6:
        seen.append(type(layer).__name__)
        layer = getattr(layer, "app", None)
    assert "EquipmentPairGate" in seen, seen


def test_the_header_tail_names_the_requested_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    """머리 띠 설비 시나리오 꼬리(B6) — 요청 쌍의 세션 라벨로 지금 equipment_header_suffix 글."""
    from capa_simulation.api import shell_status

    class Session:
        def label(self) -> dict[str, Any]:
            return {
                "scenario_name": "운영 일정",
                "revision_no": 3,
                "latest_revision_no": 3,
                "release_no": 3,
                "official_scenario": True,
                "official_pair": True,
                "stale": False,
                "unmerged": False,
                "layout_differs": False,
            }

    monkeypatch.setattr(space_editor, "equipment_database", lambda: "eq.duckdb")
    monkeypatch.setattr(space_editor, "open_session", lambda _database, **_options: Session())
    assert shell_status.equipment_suffix() == "설비 시나리오 · 운영 일정 · r3 · 공식 v3"


def test_the_condition_row_names_the_requested_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    """조회 조건 패널 설비 시나리오 줄(B7) — 지금 render_equipment_scenario_row 의 이름 · 값 ·
    배지."""
    import types

    from capa_simulation.api import shell_status

    session = types.SimpleNamespace(
        scenario_name="운영 일정",
        revision_no=3,
        scenario=object(),
        unmerged=False,
        is_official_pair=True,
        release_no=3,
        stale=False,
        latest_revision_no=3,
        layout_differs=False,
    )
    monkeypatch.setattr(space_editor, "equipment_database", lambda: "eq.duckdb")
    monkeypatch.setattr(space_editor, "open_session", lambda _database, **_options: session)
    row = shell_status.equipment_row()
    assert row is not None
    assert (row["slug"], row["name"]) == ("equipment", "설비 시나리오")
    assert row["value"] == "운영 일정 · r3"
    assert row["status"] == {"text": "공식 v3", "color": "green"}
    assert row["icon"] == "account_tree"
