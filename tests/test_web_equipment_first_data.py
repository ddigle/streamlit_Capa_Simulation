# Purpose: 빈 설비 DB 에서 가용설비가 지금처럼 첫 데이터 길을 세우는지 본다.

"""지금 `app_pages/available_equipment_status.py` 는 저장본이 없으면 빈 세 표
편집본(`ensure_equipment_drafts` — `EMPTY_REVISION_TOKEN`)을 세워 설비 마스터 표에 첫 데이터
상자(「엑셀·CSV로 한꺼번에」 · 「+ 새 호기」)를 보이고, Summary › Main 머리에 「설비 데이터 입력」
단추와 건수 줄(`_render_first_data_checklist`)을 둔다. 새 서버는 전에 409 `no_snapshot` 으로
편집본을 세우지 않았다."""

from __future__ import annotations

import ast
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount

from capa_simulation import settings
from capa_simulation.api import available_equipment_view as view
from capa_simulation.api import equipment_drafts, grid_drafts
from capa_simulation.api import equipment_main_view as main
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

PAGE = Path(__file__).resolve().parents[1] / "app_pages" / "available_equipment_status.py"


@pytest.fixture
def empty(tmp_path: Path) -> Iterator[Starlette]:
    from capa_simulation.api import app as api_app

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"])
    database = tmp_path / "equipment.duckdb"
    DuckDBEquipmentRepository(database).initialize()
    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name("equipment_simulation.duckdb")
    api_app.remember_data_dir(tmp_path)
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    grid_drafts.BOOK.clear()
    routes = [*view.ROUTES, *main.ROUTES, *grid_drafts.routes(), *equipment_drafts.ROUTES]
    yield Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"] = before
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    grid_drafts.BOOK.clear()


def _call(app: Any, method: str, path: str, body: Any = None) -> tuple[int, dict[str, Any]]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": "tabA"}
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _page_constant(name: str) -> Any:
    for node in ast.parse(PAGE.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == name:
                return ast.literal_eval(node.value)
    raise AssertionError(name)


def test_an_empty_equipment_db_opens_an_empty_master_draft_with_the_first_data_box(
    empty: Starlette,
) -> None:
    status, body = _call(empty, "POST", "/equipment/drafts")
    assert status == 200, body
    data = body["data"]
    assert data["loader"]["firstData"] is True
    assert data["loader"]["total"] == 0
    assert data["loader"]["newEnabled"] is True


def test_the_main_tab_carries_the_first_data_guide_like_the_page(empty: Starlette) -> None:
    status, body = _call(empty, "GET", "/views/available-equipment")
    assert status == 200, body
    first = body["data"]["blocks"]["available_equipment_status@Summary/first_data"]
    assert first["button"] == {
        "label": "설비 데이터 입력",
        "icon": "add",
        "help": _page_constant("FIRST_DATA_HELP"),
    }
    assert [(row["mark"], row["title"], row["count"]) for row in first["rows"]] == [
        ("✗", "설비 마스터", "0건"),
        ("✗", "비가동 일정", "0건"),
        ("✗", "공정별 Cut-off", "0건"),
    ]
    assert [row["action"] for row in first["rows"]] == [
        "설비 마스터 탭에서 붙여넣기",
        "설비 마스터 탭에서 붙여넣기",
        None,
    ]


def test_an_empty_fleet_carries_no_unit_alerts_like_the_page(empty: Starlette) -> None:
    """빈 설비 DB 의 Summary — 지금 화면(「샘플 데이터」 끈 모습)은 「등록된 호기가 없습니다.」 만
    그리고 탐색기를 부르지 않아 일정 미정(EQ-20) · 사용기준 밖(EQ-22) · 미확인(EQ-21) 알림을 내지도
    걷지도 않는다. 새 서버 Summary 알림 · 볼 내용 알림에도 그 칸(해소 칸 포함)이 없다(11차 반박
    F3)."""
    unit_codes = {"EQ-20", "EQ-21", "EQ-22"}
    status, body = _call(empty, "GET", "/views/available-equipment?tab=summary")
    assert status == 200, body
    alerts = body["data"]["blocks"]["available_equipment_status@Summary/alerts"]["items"]
    assert not unit_codes & {item.get("code") for item in alerts}, alerts
    for question, shown in (("호기 현황", "호기 목록"), ("비가동 호기", None)):
        asked = {"question": question, **({"view": shown} if shown else {})}
        status, body = _call(empty, "GET", f"/views/available-equipment/main?{urlencode(asked)}")
        assert status == 200, body
        blocks = body["data"]["blocks"]
        notes = next(value["items"] for name, value in blocks.items() if name.endswith("alerts"))
        assert not unit_codes & {item.get("code") for item in notes}, (question, notes)


def test_a_saved_fleet_has_no_first_data_guide(empty: Starlette) -> None:
    from datetime import date

    from capa_simulation.services.equipment_samples import (
        sample_downtime_schedule,
        sample_equipment_baseline,
        sample_equipment_master,
    )

    baseline = sample_equipment_baseline()
    baseline["기존보유대수"] = baseline["기존보유대수"] + 1
    DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).save_snapshot(
        baseline,
        sample_equipment_master(anchor_date=date.today()),
        sample_downtime_schedule(anchor_date=date.today()),
    )
    clear_equipment_repository()
    status, body = _call(empty, "GET", "/views/available-equipment")
    assert status == 200, body
    assert "available_equipment_status@Summary/first_data" not in body["data"]["blocks"]
    status, body = _call(empty, "POST", "/equipment/drafts")
    assert status == 200 and body["data"]["loader"]["firstData"] is False, body


def test_the_first_save_from_the_empty_draft_writes_the_first_revision(empty: Starlette) -> None:
    # 지금 첫 저장: 빈 편집본의 출발점은 EMPTY_REVISION_TOKEN — 저장소가 공통 리비전 없음과 맞대 첫
    # 리비전을 쓴다.
    from capa_simulation.api import space_editor
    from capa_simulation.services.equipment_grid import COLUMN_INDEX, blank_draft

    status, body = _call(empty, "POST", "/equipment/drafts")
    assert status == 200, body
    opened = body["data"]
    values = blank_draft()
    values[COLUMN_INDEX["설비명"]] = "DEMO-FIRST-01"
    values[COLUMN_INDEX["공정소분류"]] = "DEMO_PROC"
    ops = [{"op": "add", "draftSeq": 1, "draft": values, "base": opened["base"]}]
    status, body = _call(empty, "POST", f"/equipment/drafts/{opened['draft_id']}/ops", {"ops": ops})
    assert status == 200, body
    status, body = _call(
        empty,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/save",
        {"note": "DEMO 첫 데이터", "saved_by": "DEMO"},
    )
    assert status == 200 and body["data"]["saved"] is True, body
    clear_equipment_repository()
    session = space_editor.open_session(str(settings.EQUIPMENT_DUCKDB_PATH))
    assert session.snapshot is not None
    assert "DEMO-FIRST-01" in set(session.snapshot.equipment["설비명"])
