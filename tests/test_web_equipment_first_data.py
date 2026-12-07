# Purpose: 빈 설비 DB 에서 가용설비가 지금처럼 첫 데이터 길을 세우는지 본다.

"""지금 `app_pages/available_equipment_status.py` 는 저장본이 없으면 빈 세 표
편집본(`ensure_equipment_drafts` — `EMPTY_REVISION_TOKEN`)을 세워 설비 마스터 표에 첫 데이터
상자(「엑셀·CSV로 한꺼번에」 · 「+ 새 호기」)를 보이고, Summary › Main 머리에 「설비 데이터 입력」
단추와 건수 줄(`_render_first_data_checklist`)을 둔다. 새 서버는 전에 409 `no_snapshot` 으로
편집본을 세우지 않았다. 호기 없는 Summary › Main 은 지금 화면 「샘플 데이터」 끈 모습이다(12-06
물음 1 (가) — AppTest 화면과 맞댐)."""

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
from streamlit.testing.v1 import AppTest
from test_equipment_pages import _open_tab, _page_script
from test_web_space_no_fleet import _empty_db

from capa_simulation import settings
from capa_simulation.api import available_equipment_view as view
from capa_simulation.api import equipment_drafts, grid_drafts
from capa_simulation.api import equipment_main_view as main
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.api.space_no_fleet import NO_UNITS_HELP
from capa_simulation.components.process_field import FIELD_KEY as PROCESS_FIELD_KEY
from capa_simulation.components.sample_data import NO_UNITS_MARK, SAMPLE_TOGGLE_KEY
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


@pytest.mark.parametrize("shape", ["empty", "legacy"])
def test_an_empty_fleet_summary_is_the_page_with_the_sample_off(tmp_path: Path, shape: str) -> None:
    """호기 없는 설비 DB(초기화만 · 옛 배포 흔적 한 줄)의 Summary › Main — 지금 화면(「샘플 데이터」
    끈 세션)처럼 사이드바 「설비 조회 조건」 카드에 값 한 마디 + 풍선, 본문에 「등록된 호기가
    없습니다.」 한 줄만이고 볼 내용 줄 · 카드 칸 · 조회 조건 패널의 공용 공정 줄이 없다(12-06 물음 1
    (가)). Main 따로 창구는 결과 덩이 없이 그 회차 알림만 낸다."""
    from capa_simulation.api import app as api_app

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"])
    try:
        database = _empty_db(tmp_path, shape)
        api_app.remember_data_dir(tmp_path)
        page = AppTest.from_string(_page_script(PAGE, database), default_timeout=120)
        page.session_state[SAMPLE_TOGGLE_KEY] = False
        page.run()
        page = _open_tab(page, "Main")
        assert not page.exception, [item.message for item in page.exception]
        (mark,) = [item for item in page.sidebar.caption if str(item.value) == NO_UNITS_MARK]
        captions = [str(item.value) for item in page.main.caption]
        assert not page.main.segmented_control
        assert PROCESS_FIELD_KEY not in {button.key for button in page.sidebar.button}
        assert not {widget.label for widget in page.sidebar.multiselect} & set(view.FILTER_COLUMNS)

        clear_equipment_repository()
        equipment_drafts.BOOK.clear()
        server = Starlette(
            routes=[Mount("/api/v1", app=Starlette(routes=[*view.ROUTES, *main.ROUTES]))],
            middleware=[Middleware(RequestIdentityGate)],
        )
        status, body = _call(server, "GET", "/views/available-equipment?tab=summary")
        assert status == 200, body
        blocks = body["data"]["blocks"]
        # 풍선은 새 앱 글(스위치 구절 없음 — stale-texts (가)), 지금 앱 글은 그대로.
        assert blocks[f"{view.SUMMARY}/no_units"] == {"text": mark.value, "help": NO_UNITS_HELP}
        assert mark.proto.help != NO_UNITS_HELP
        (line,) = blocks[f"{view.SUMMARY}/empty"]["items"]
        assert line == view.NO_FLEET_TEXT and line in captions
        for name in ("card", "filters", "process", "picker", "weekly.heading", "error"):
            assert f"{view.SUMMARY}/{name}" not in blocks, name
        asks = (("호기 현황", "호기 목록"), ("Qual 일정", None), ("단계 전환", None))
        for question, shown in asks:
            asked = urlencode({"question": question, **({"view": shown} if shown else {})})
            status, body = _call(server, "GET", f"/views/available-equipment/main?{asked}")
            assert status == 200, body
            assert set(body["data"]["blocks"]) == {main.ASKED, main.ALERTS}, (question, body)
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"] = before
        clear_equipment_repository()
        equipment_drafts.BOOK.clear()
