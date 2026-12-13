# Purpose: 새 서버 Admin 「설정 판 이력」 창구가 공용 설정 다섯의 판을 새것 먼저 한 표로 모으고 바뀐
# 줄을 셀 수 있는 곳만 세는지 본다.

"""Admin 「설정 판 이력」(`api.setting_history` — `GET /api/v1/admin/setting-history`, 보드 답 D4-B
나).

- 표시명 · 표시순서 · 라인 그룹은 지금 판 한 줄(앞 판을 남기지 않음), 부하 예외 · 부대공정은 판마다
  한 줄.
- 바뀐 줄은 앞 판 내용을 남기는 부하 예외만 센다(더함 + 뺌). 첫 판은 그 판의 줄 수, 셀 수 없는 줄은
  빈칸.
- 줄마다 갈 곳(`targets` — 목록 줄 이름)과 줄이 있는 설정(`settings`)을 싣는다. 열람은 403.
"""

from __future__ import annotations

import json
import types
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, setting_history
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, request_context

V = "/api/v1"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("historydb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _history(app: Any) -> dict[str, Any]:
    response = http(app, "GET", V + "/admin/setting-history")
    assert response.status == 200, response.body
    block: dict[str, Any] = json.loads(response.body)["data"]["blocks"][setting_history.BLOCK]
    return block


def test_the_history_gathers_versions_newest_first_and_counts_changes_only_where_kept(
    host: Any,
) -> None:
    """빈 저장소(표시순서 시드 v1 만)에서 시작해 표시명 두 판 · 부하 예외 세 판을 넣으면 — 표시명은
    지금 판 한 줄 (둘째 판이라 바뀐 줄 빈칸), 부하 예외는 판마다(첫 판 줄 수 · 뒤 판 더함 + 뺌),
    새것 먼저."""
    from capa_simulation.persistence.cache import (
        clear_global_process_rename_cache,
        clear_global_route_load_exceptions_cache,
        get_scenario_repository,
    )
    from capa_simulation.services.process_rename import prepare_process_rename_rules
    from capa_simulation.services.route_load_exceptions import BUFFER_X_CORE_CHIP

    first = _history(host)
    assert [row[:2] for row in first["table"]["rows"]] == [["표시순서 관리", "v1"]]
    assert first["table"]["rows"][0][3] == "초기 표시순서 시드"
    assert first["table"]["rows"][0][4].endswith("줄")
    assert first["settings"] == ["표시순서 관리"]

    database = str(settings.DUCKDB_PATH.resolve())
    repository = get_scenario_repository(database)
    rules = pd.DataFrame({"공정": ["DEMO-A", "DEMO-B"], "표시명": ["DEMO 가", "DEMO 나"]})
    repository.replace_global_process_rename(
        prepare_process_rename_rules(rules), source="웹 직접 편집"
    )
    repository.replace_global_process_rename(
        prepare_process_rename_rules(rules.head(1)), source="Excel 붙여넣기"
    )
    clear_global_process_rename_cache()
    place = "Admin Area"
    seq = 0
    for entries in (
        {"DEMO-A": BUFFER_X_CORE_CHIP, "DEMO-B": BUFFER_X_CORE_CHIP},
        {"DEMO-A": BUFFER_X_CORE_CHIP, "DEMO-C": BUFFER_X_CORE_CHIP},
        {},
    ):
        state = repository.append_route_load_exceptions(
            expected_seq=seq, entries=entries, applied_by=None, source_place=place
        )
        seq = state.seq
    clear_global_route_load_exceptions_cache()

    block = _history(host)
    columns = [column["name"] for column in block["table"]["columns"]]
    assert columns == list(setting_history.COLUMNS)
    assert "부하 예외만" in block["table"]["columns"][4]["help"]
    rows = block["table"]["rows"]
    picked = [(row[0], row[1], row[3], row[4]) for row in rows]
    assert ("Proc Rename", "v2", "Excel 붙여넣기", None) in picked
    route = [row for row in picked if row[0] == "부하 예외"]
    assert route == [
        ("부하 예외", "판 3", place, "2줄"),
        ("부하 예외", "판 2", place, "2줄"),
        ("부하 예외", "판 1", place, "2줄"),
    ]
    times = [row[2] for row in rows]
    assert times == sorted(times, reverse=True)
    assert block["targets"] == [row[0] for row in rows]
    assert block["settings"] == ["Proc Rename", "표시순서 관리", "부하 예외"]
    assert block["count"] == len(rows) == 5
    assert block["last"] == times[0]


def test_extra_process_versions_count_only_the_first_content_version() -> None:
    """부대공정 — 판 번호(끄기 줄은 빈칸) · 갈래 · 첫 내용 판의 행 수만(뒤 판은 내용을 sha 로만 남겨
    빈칸)."""

    def item(version: int | None, label: str, counts: str | None) -> Any:
        return types.SimpleNamespace(
            version_no=version,
            kind_label=label,
            created_at=datetime(2026, 12, 1, 9, 0),
            row_counts=counts,
        )

    state = types.SimpleNamespace(
        history=(
            item(1, "가져옴", json.dumps({"A": 3, "B": 2})),
            item(None, "끄기", None),
            item(2, "앱 입력", json.dumps({"A": 4})),
        )
    )
    rows = setting_history.extra_rows(state)
    assert [(row.version, row.source, row.changed) for row in rows] == [
        ("판 1", "가져옴", 5),
        ("", "끄기", None),
        ("판 2", "앱 입력", None),
    ]


def test_a_viewer_cannot_read_the_history(host: Any) -> None:
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
    try:
        response = http(host, "GET", V + "/admin/setting-history")
    finally:
        request_context.install_api_judge()
    assert response.status == 403
    assert json.loads(response.body)["error"] == "admin_locked"
