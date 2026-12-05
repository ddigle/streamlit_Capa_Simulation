# Purpose: Space 「변경 내용」 두 표 · 필요 단축 칸 표의 막대 CSV 가 지금 화면 프레임과 같은지 본다.

"""새 서버 Space 읽기 표 막대(12차 b20).

지금 화면 「변경 내용」 팝오버의 「바뀐 호기」 · 「이름 바꿈」 은 `st.dataframe`(막대 — 팝오버
안이라 전체 화면은 없다, 내려받기는 등급을 가리지 않음)이다. 새 서버는 저장 안 한 배치
상자(`/space/draft`)의 두 표 덩이에 같은 프레임(`layout_changes` · `name_changes`)을
건네고(`table_csv.offer`), 화면이 `/tables/csv` 로 그 표 CSV 를 받는다. 지금 화면 AppTest 의 두
프레임으로 지은 CSV 바이트와 견준다. 필요 단축 칸의 표 셋은 같은 줄로 지은 프레임 · 설비 화면
내려받기 등급(`equipment.export`)이다.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

import pytest
from asgi_driver import http
from space_editor_js import install_fake_editor
from test_equipment_pages import PROJECT_ROOT
from test_space_layout_editor_page import FAKE_APPLY_KEY, _open_editor

from capa_simulation import settings
from capa_simulation.api import table_csv
from capa_simulation.api.host import EQUIPMENT_DB_NAME, SIMULATION_DB_NAME, create_host
from capa_simulation.api.space_draft import STORE
from capa_simulation.persistence.equipment_cache import clear_equipment_repository

# 지금 화면 벌이 도는 화면(`_open_editor` 가 이 화면을 AppTest 로 연다).
PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
V = "/api/v1"
FLOOR = "C1-1F"
MOVE = {"id": "EQ-02", "placed": True, "x": 60, "y": 20, "w": 12, "h": 7}
RENAME = {"kind": "unit", "from": "EQ-01", "to": "EQ-01X"}


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    from capa_simulation.api import app

    STORE.clear()
    clear_equipment_repository()
    before = app._SERVED["data_dir"]
    paths = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    yield
    app._SERVED["data_dir"] = before
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = paths
    STORE.clear()
    clear_equipment_repository()


@pytest.fixture
def editor_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    return install_fake_editor(monkeypatch, FAKE_APPLY_KEY)


def _host(tmp_path: Path, database: Path) -> Any:
    """지금 화면 벌과 같은 저장본을 DB 폴더 하나에 복사해 새 서버 앱(`create_host` — `/tables/csv`
    가 화면 값 창구를 같은 앱으로 다시 부른다)을 세운다."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "data"
    folder.mkdir()
    shutil.copy(database, folder / EQUIPMENT_DB_NAME)
    get_scenario_repository(str((folder / SIMULATION_DB_NAME).resolve()))
    settings.DUCKDB_PATH = folder / SIMULATION_DB_NAME
    settings.EQUIPMENT_DUCKDB_PATH = folder / EQUIPMENT_DB_NAME
    clear_equipment_repository()
    return create_host(tmp_path / "www", data_dir=folder)


def _get(app: Any, path: str) -> dict[str, Any]:
    answer = http(app, "GET", V + path)
    assert answer.status == 200, answer.body
    data: dict[str, Any] = json.loads(answer.body)["data"]
    return data


def test_the_unsaved_box_tables_download_the_page_frames(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """옮기기 + 이름 바꿈 적용 뒤 「바뀐 호기」 · 「이름 바꿈」 두 덩이가 칸 꼴과
    내려받기 (`csv` · 지문)를 싣고, `/tables/csv` 가 지은 머리 · 줄이 지금 화면 두 프레임의 CSV 와
    바이트로 같다. 이름 바꿈 아래 한 마디 · 풍선도 지금 화면 상수와 같다."""
    from capa_simulation.components.equipment_data_workspace import (
        NAME_CHANGES_CAPTION,
        NAME_CHANGES_MARK,
    )

    page_dir = tmp_path / "page"
    page_dir.mkdir()
    page, database = _open_editor(page_dir)
    page.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": [MOVE],
        "renames": [RENAME],
    }
    page.run()
    assert not page.exception, [item.message for item in page.exception]
    frames = {
        "changes": next(item.value for item in page.dataframe if "변경" in item.value.columns),
        "names": next(item.value for item in page.dataframe if "새 이름" in item.value.columns),
    }

    app = _host(tmp_path, database)
    epoch = _get(app, f"/space/floors/{FLOOR}/editor")["editor"]["data"]["epoch"]
    body = {"epoch": epoch, "cells": [], "changes": [MOVE], "renames": [RENAME]}
    answer = http(
        app,
        "POST",
        f"{V}/space/floors/{FLOOR}/apply",
        body=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    assert answer.status == 200 and json.loads(answer.body)["data"]["accepted"] is True
    summary = _get(app, "/space/draft")
    for name, frame in frames.items():
        block = summary[name]
        assert block["csv"] is True and isinstance(block[table_csv.SUM], str), name
        assert [column["name"] for column in block["columns"]] == [str(c) for c in frame.columns]
        query = {"src": "/space/draft", "ptr": f"/{name}", "sum": block[table_csv.SUM]}
        got = http(app, "GET", f"{V}/tables/csv?" + urlencode(query, quote_via=quote))
        assert got.status == 200, got.body
        lines = json.loads(got.body)["data"]
        assert (lines["head"] + "".join(lines["rows"])).encode("utf-8") == table_csv.csv_bytes(
            frame
        ), name
    kinds = {column["name"]: column["kind"] for column in summary["changes"]["columns"]}
    assert kinds["설비명"] == "text" and kinds["변경"] == "text"
    assert summary["namesNote"] == {
        "icon": "badge",
        "text": NAME_CHANGES_MARK.split(": ", 1)[-1],
        "help": NAME_CHANGES_CAPTION,
    }
    assert NAME_CHANGES_MARK == f":material/badge: {summary['namesNote']['text']}"


@pytest.mark.parametrize("grade", ["viewer", "editor", "manager", "developer"])
def test_a_layer_table_offers_the_download_only_from_the_equipment_export_grade(grade: str) -> None:
    """필요 단축 칸 표(`space_layer._table`)는 같은 줄로 지은 프레임을 건네고, 내려받기는 설비 화면
    내려받기 등급(관리자부터 — 지금 `toolbar_scope("equipment.export", …)`)에만 선다(등급 밖은
    지문도 싣지 않는다). 수 칸은 `figure`, 빈 단축(일)은 None 이다."""
    from capa_simulation.api import space_layer
    from capa_simulation.auth import grades, request_context

    rows = [
        ("좌표 없음", "U-1", "P-A", 3, "2026-09-01", "D-3", "kim"),
        ("추가", "추가1", "P-A", None, "2026-09-02", "D-4", ""),
    ]
    allowed = grade in ("manager", "developer")
    held = grades.caller_source()
    try:
        grades.install_caller_source(lambda: grades.Caller(grade))
        block = space_layer._table(space_layer.LOOSE_COLUMNS, rows)
    finally:
        grades.install_caller_source(held or request_context.api_caller)
    assert block["csv"] is allowed
    assert (table_csv.SUM in block) is allowed
    kinds = [column["kind"] for column in block["columns"]]
    assert kinds == ["text", "text", "text", "figure", "text", "text", "text"]
    assert block["rows"][1][3] is None
