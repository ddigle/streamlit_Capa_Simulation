# Purpose: Space 10차 — 층 목록 두 표의 도구 막대 CSV 가 지금 화면 프레임과 같은 바이트인지 본다.

"""새 서버 Space 창구 — 10차(층 목록 표 도구 막대).

지금 화면 층 목록은 `st.dataframe`(표 도구 막대: 칸 보이기 · 숨기기 · CSV 내려받기 · 찾기 ·
전체 화면)이다. 새 서버는 화면 묶음(`/views/space-status`)의 두 표 덩이에 원본 프레임을
건네고(`table_csv.offer`), 화면이 `/tables/csv` 로 그 표 CSV 를 받는다. 가장자리 합성 표본(비활성
층 하나)에서 지금 화면 AppTest 의 두 프레임으로 지은 CSV 바이트와 견준다 — 두 앱 브라우저
장면(w10-space bar)의 지금 앱 내려받기 파일과 같은 꼴(머리 = 프레임 칸 이름, `사용` true/false,
점유율 원래 값).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

import pytest
from asgi_driver import http
from test_web_space_editor import EDGE_INACTIVE_FLOOR, _edge_master, _page_run, _saved_fleet

from capa_simulation import settings
from capa_simulation.api import table_csv
from capa_simulation.api.host import EQUIPMENT_DB_NAME, SIMULATION_DB_NAME, create_host
from capa_simulation.api.space_draft import STORE
from capa_simulation.components import space_layout_editor

V = "/api/v1"


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    from capa_simulation.api import app

    STORE.clear()
    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before
    STORE.clear()


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def stand_in(**kwargs: Any) -> None:
        calls.append({"key": kwargs["key"], "data": kwargs["data"]})

    monkeypatch.setattr(space_layout_editor, "_EDITOR", stand_in)
    return calls


@pytest.fixture
def edge_fleet(tmp_path: Path) -> Any:
    """가장자리 합성 표본(비활성 층 하나)을 DB 폴더 하나에 세운다 — 새 서버는 그 폴더를 받은
    앱(`create_host`)이다(`/tables/csv` 가 화면 값 창구를 같은 앱으로 다시 부른다)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "data"
    folder.mkdir()
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    # 빈 시뮬레이션 DB(새 서버는 DB 폴더에 두 파일이 있어야 선다 — 시나리오는 이 장면 밖).
    get_scenario_repository(str((folder / SIMULATION_DB_NAME).resolve()))
    database = _saved_fleet(
        folder / EQUIPMENT_DB_NAME, _edge_master(), inactive={EDGE_INACTIVE_FLOOR: "UNUSED"}
    )
    settings.DUCKDB_PATH = folder / SIMULATION_DB_NAME
    yield database
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before


def _api(database: Path) -> Any:
    return create_host(database.parent.parent / "www", data_dir=database.parent)


def _csv(app: Any, src: str, ptr: str, *, total: str | None = None) -> tuple[int, dict[str, Any]]:
    query = {"src": src, "ptr": ptr, **({"sum": total} if total else {})}
    response = http(app, "GET", f"{V}/tables/csv?" + urlencode(query, quote_via=quote))
    return response.status, json.loads(response.body)


def test_floor_list_tables_download_the_page_frames(
    edge_fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """사용 층 · 비활성 층 두 표 덩이가 내려받기를 세우고(`csv` · 지문), `/tables/csv` 가 지은
    머리 · 줄이 지금 화면 두 프레임(AppTest `st.dataframe` 값)의 CSV 와 바이트로 같다."""
    page, _ = _page_run(edge_fleet, captured, floor=None)
    frames = [frame.value for frame in page.dataframe]
    assert len(frames) == 2
    app = _api(edge_fleet)
    src = "/views/space-status"
    answer = http(app, "GET", V + src)
    assert answer.status == 200, answer.body
    floor_list = json.loads(answer.body)["data"]["screen"]["floorList"]
    for name, frame in zip(("active", "inactive"), frames, strict=True):
        block = floor_list[name]
        assert block["csv"] is True and isinstance(block[table_csv.SUM], str)
        status, body = _csv(app, src, f"/screen/floorList/{name}", total=block[table_csv.SUM])
        assert status == 200, body
        lines = body["data"]
        assert lines["name"].endswith("_export.csv")
        made = (lines["head"] + "".join(lines["rows"])).encode("utf-8")
        assert made == table_csv.csv_bytes(frame)
    head = table_csv.csv_bytes(frames[0]).decode("utf-8").splitlines()[0]
    assert head == "﻿동,층,사용,배치대수,미배치대수,점유율,캔버스"


def test_floor_list_csv_drops_the_columns_hidden_on_the_toolbar(
    edge_fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """막대 「칸 보이기 · 숨기기」 로 숨긴 칸(`hide`)은 내려받기에도 없다(지금 내려받기는 보이는
    칸만)."""
    app = _api(edge_fleet)
    src = "/views/space-status"
    query = {"src": src, "ptr": "/screen/floorList/active"}
    response = http(
        app,
        "GET",
        f"{V}/tables/csv?" + urlencode(query, quote_via=quote) + "&hide=" + quote("점유율"),
    )
    assert response.status == 200, response.body
    head = json.loads(response.body)["data"]["head"]
    assert head == "﻿동,층,사용,배치대수,미배치대수,캔버스\n"


@pytest.mark.parametrize("grade", ["viewer", "editor", "manager", "developer"])
def test_floor_list_tables_download_only_from_the_equipment_export_grade(
    edge_fleet: Path, grade: str
) -> None:
    """층 목록 두 표 막대의 내려받기는 설비 화면 내려받기 등급(관리자부터)에만 선다(지금
    `grade_ui.toolbar_scope("equipment.export", "space_floor_list_tools_v1")`). 등급 밖이면 덩이
    `csv` 가 거짓이고 지문(`SUM`)을 싣지 않으며, `/tables/csv` 는 403 · 거절 글이다(벽은 서버가
    진다 — 주소를 손으로 불러도 막힌다). 관리자부터는 200."""
    from capa_simulation.auth import grades, request_context

    app = _api(edge_fleet)
    src = "/views/space-status"
    allowed = grade in ("manager", "developer")
    held = grades.caller_source()
    try:
        grades.install_caller_source(lambda: grades.Caller(grade))
        answer = http(app, "GET", V + src)
        assert answer.status == 200, answer.body
        floor_list = json.loads(answer.body)["data"]["screen"]["floorList"]
        for name in ("active", "inactive"):
            block = floor_list[name]
            assert block["csv"] is allowed
            assert (table_csv.SUM in block) is allowed
            status, body = _csv(app, src, f"/screen/floorList/{name}")
            if not allowed:
                assert status == 403, body
                assert body["error"] == "grade"
                assert body["message"] == grades.refusal_text("equipment.export")
                continue
            assert status == 200, body
            assert body["data"]["name"].endswith("_export.csv")
    finally:
        grades.install_caller_source(held or request_context.api_caller)
