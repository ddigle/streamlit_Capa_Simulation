# Purpose: 공식버전 없는 저장소의 새 서버 네 화면이 회색 「공식버전 없음」 · SC-01 장면인지 본다.

"""새 서버 「공식버전 없음」 갈래 — 반박 F1 (1) · (3) · (4).

필요 단축 일정 (2)는 `test_web_required_shortening` 의 설비 호기 든 저장소에서 본다.

지금 화면은 불러온 리비전이 없으면 그 예외 글(`bootstrap_error_message` — 공식버전 없음 전문)을
`render_data_error` 로 그리고, 그 글이 빈 상태(`page_bootstrap.empty_state`)라 「데이터 Error」 마크
대신 회색 한 줄 「공식버전 없음」 · 상태 알림 `SC-01` 하나다(`data_error_mark.place_html` ·
`data_error_note`). 빈 디스크에 새 서버를 세워 첫 물음으로 내장 시드 · 공식버전을 올린 뒤, 공식 표지
(`app_meta.official_release`)만 지운 저장소로 같은 회차를 본다.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation.api import host
from capa_simulation.api.app import API_PREFIX
from capa_simulation.page_bootstrap import MISSING_OFFICIAL_CODE

INDEX = "<!doctype html><title>Capa</title><div id=root></div>"


@pytest.fixture
def no_official(tmp_path: Path) -> Iterator[Any]:
    """공식 표지만 지운 저장소에 선 새 서버."""
    import duckdb

    from capa_simulation import settings
    from capa_simulation.api import calc_entry
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    www = tmp_path / "release"
    (www / "assets").mkdir(parents=True)
    (www / "index.html").write_text(INDEX, encoding="utf-8")
    (www / ".vite").mkdir()
    (www / ".vite" / "manifest.json").write_text("{}", encoding="utf-8")
    folder = tmp_path / "db"
    folder.mkdir()
    duckdb.connect(str(folder / host.SIMULATION_DB_NAME)).close()
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        app = host.create_host(www, data_dir=folder)
        assert http(app, "GET", f"{API_PREFIX}/views/static-capa").status == 200
        simulation = DuckDBScenarioRepository(folder / host.SIMULATION_DB_NAME)
        assert simulation.latest_official_release() is not None
        connection = duckdb.connect(str(folder / host.SIMULATION_DB_NAME))
        connection.execute("DELETE FROM app_meta.official_release")
        connection.execute("CHECKPOINT")
        connection.close()
        # 30초 칸만 비운다 — 부트스트랩 표지까지 비우면 저장소에 하나뿐인 내장 시드를 다시 발행한다
        # (`ensure_initial_scenario` 의 발행 전에 멈춘 시드 갈래).
        calc_entry._RECHECK.forget()
        assert simulation.latest_official_release() is None
        assert simulation.list_scenarios(include_archived=True)
        yield app
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()


def _view(app: Any, path: str) -> dict[str, Any]:
    response = http(app, "GET", f"{API_PREFIX}/views/{path}")
    assert response.status == 200, (path, response.status, response.text[:300])
    data = json.loads(response.text)["data"]
    assert isinstance(data, dict)
    return data


def _codes(notes: list[dict[str, Any]]) -> list[str]:
    return [str(note.get("code")) for note in notes]


def test_reference_data_without_an_official_release_is_one_grey_line(no_official: Any) -> None:
    """기준 정보 — 자리는 마크 없이 회색 「공식버전 없음」 한 줄(긴 전문이 아님), 알림은 SC-01
    하나."""
    data = _view(no_official, "reference-data?dataset=RQ_UPEH")
    error = data["blocks"]["reference_data/error"]
    assert error["mark"] is None and error["next"] is None
    assert error["line"] == "공식버전 없음"
    assert _codes(data["blocks"]["reference_data/alerts"]["items"]) == [MISSING_OFFICIAL_CODE]


@pytest.mark.parametrize(
    ("path", "screen"),
    [
        ("constraint-simulation", "constraint_simulation"),
        ("process-capa-detail", "process_capa_detail"),
    ],
)
def test_a_stopped_screen_without_an_official_release_still_opens_the_equipment_row(
    no_official: Any, path: str, screen: str
) -> None:
    """제약 시뮬레이션 · 공정 Capa 상세 — 지금 화면은 공식버전이 없어 멈춘 회차에도 설비 줄을 열어
    조회 조건 패널에 「설비 시나리오」 칸이 서고(공정 칸 앞) 그 줄의 SB-20 상태 알림이 실린다(반박
    F1 (4)). 자리는 회색 「공식버전 없음」 한 줄 · SC-01."""
    data = _view(no_official, path)
    blocks = data["blocks"]
    rows = blocks[f"{screen}/conditions"]["rows"]
    slugs = [row["slug"] for row in rows]
    assert "equipment_scenario" in slugs and slugs.index("equipment_scenario") < slugs.index(
        "process"
    ), slugs
    assert "설비 시나리오" in blocks[f"{screen}/conditions"]["items"]
    codes = _codes(blocks[f"{screen}/alerts"]["items"])
    assert MISSING_OFFICIAL_CODE in codes and "SB-20" in codes, codes
    assert blocks[f"{screen}/error"]["line"] == "공식버전 없음"


def test_load_conversion_without_an_official_release_is_the_stopped_header_scene(
    no_official: Any,
) -> None:
    """생산 계획 — 지금 화면은 머리 문맥(`load_page_context`)이 멈춰 탭 · 카드 없이 제목 · 조회 조건
    (「올라온 리비전 없음」 · 고른 조회기간) · 회색 한 줄 「공식버전 없음」 · 알림 SC-01 하나다(반박
    F1 (3) — 넷째 표본 지문 title · conditions · alerts 「오른쪽에 없음」, 고치기 전 404)."""
    data = _view(no_official, "load-conversion")
    blocks = data["blocks"]
    assert sorted(blocks) == [
        "load_conversion/alerts",
        "load_conversion/conditions",
        "load_conversion/error",
        "load_conversion/title",
    ]
    assert blocks["load_conversion/title"]["items"] == ["생산 계획"]
    error = blocks["load_conversion/error"]
    assert error["mark"] is None and error["next"] is None
    assert error["line"] == "공식버전 없음"
    assert error["message"].startswith("기준정보를 불러오지 못했습니다: ")
    assert _codes(blocks["load_conversion/alerts"]["items"]) == [MISSING_OFFICIAL_CODE]
    assert data["meta"]["revision"] is None
