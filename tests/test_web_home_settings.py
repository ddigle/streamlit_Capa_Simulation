# Purpose: 새 서버 「HOME 설정」 창구의 쓰기 · 등급 · 겹침 거절 · 읽기 무쓰기를 지킨다.

"""새 서버 「HOME 설정」 창구(`api.home_settings` — F01 · F02 ~ F14).

- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부른다(첫 계산 요청의
  부트스트랩).
- 쓴 값은 지금 앱이 읽는 저장소 메서드(`DuckDBScenarioRepository.load_global_*`)로 다시 읽어 견준다
  — 지금 앱이 같은 결과를 읽는다.
- 등급은 판정기를 열람으로 바꿔 끼워 본다(시험 빌드는 「운영 아님 → 제한 없음」 이라 브라우저로는 볼
  수 없다). 끝나면 새 서버 판정기를 다시 꽂는다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, request_context
from capa_simulation.persistence.repository import DuckDBScenarioRepository


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("homesettings")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _repo() -> DuckDBScenarioRepository:
    return DuckDBScenarioRepository(Path(settings.DUCKDB_PATH))


def _get(app: Any) -> dict[str, Any]:
    response = http(app, "GET", "/api/v1/home/settings")
    assert response.status == 200, response.body[:400]
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


def _put(app: Any, path: str, payload: dict[str, Any], method: str = "PUT") -> tuple[int, Any]:
    response = http(
        app,
        method,
        f"/api/v1{path}",
        headers={"content-type": "application/json"},
        body=json.dumps(payload).encode("utf-8"),
    )
    return response.status, json.loads(response.body)


def _versions() -> dict[str, int]:
    repo = _repo()
    return {
        "threshold": repo.load_global_securement_threshold().version,
        "advance": repo.load_global_advance_load().version,
        "shipment": repo.load_global_advance_shipment().version,
        "execution": repo.load_global_execution_capacity().version,
        "summary": repo.load_global_summary_note().version,
        "top5": repo.load_global_top5_band().version,
        "key": repo.load_global_key_process().version,
        "group": repo.load_global_process_group().version,
        "comparison": repo.load_global_comparison_scenario().version,
        "cases": repo.load_global_main_cases().version,
        "past": repo.load_global_past_data().version,
    }


# --------------------------------------------------------------------------- 읽기
def test_the_view_carries_every_editor_and_does_not_write(host: Any) -> None:
    before = _versions()
    data = _get(host)
    after = _versions()
    assert before == after, "읽기 창구가 공용 프로필을 썼다(Q9 가 — 읽기는 쓰지 않는다)"
    for name in (
        "threshold",
        "advance_load",
        "advance_shipment",
        "execution",
        "summary",
        "top5",
        "key_process",
        "process_group",
        "comparison",
        "main_cases",
        "past",
    ):
        assert name in data, name
    assert data["read_only"] is False
    assert [tab["label"] for tab in data["texts"]["tabs"]] == [
        "비교 · 주요 Case",
        "판정 기준",
        "선행 · 보정",
        "Capa 요약 · 표시",
        "Past Data",
    ]
    assert data["inputs"]["months"], "시드 공식버전의 HOME 달이 비었다"
    assert data["summary"]["caption"].startswith("공용 버전 ")
    assert "home/settings.summary" in data["blocks"]
    assert data["meta"]["period"]


def test_the_monthly_editors_carry_the_label_column_width_of_the_current_editor(host: Any) -> None:
    """선행 B/O · 선행 입고 실적 표 「구분」 칸 폭은 지금 `_MONTHLY_AMOUNT_LABEL_WIDTH_PX`
    (가장 긴 행 이름 글 폭 + 20) — small(75)이면 「선행 입고 실적」 이 잘린다."""
    from capa_simulation.components import home_preference

    texts = _get(host)["texts"]
    width = home_preference._MONTHLY_AMOUNT_LABEL_WIDTH_PX
    assert width > 75
    assert texts["advance_load"]["key_width"] == width
    assert texts["advance_shipment"]["key_width"] == width


def test_the_view_is_read_only_for_a_viewer(host: Any) -> None:
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
    try:
        assert _get(host)["read_only"] is True
    finally:
        request_context.install_api_judge()


# --------------------------------------------------------------------------- 등급 · 겹침
WRITES: tuple[tuple[str, str, dict[str, Any]], ...] = (
    ("PUT", "/profiles/summary-note", {"note": "x", "expected_version": 0}),
    ("PUT", "/profiles/top5-band", {"min": 50, "max": 100, "expected_version": 0}),
    (
        "PUT",
        "/profiles/securement-threshold",
        {"secure": 110, "warning": 100, "months": [], "monthly": [], "expected_version": 0},
    ),
    ("PUT", "/profiles/advance-load", {"months": [], "values": [], "expected_version": 0}),
    ("PUT", "/profiles/advance-shipment", {"months": [], "values": [], "expected_version": 0}),
    ("PUT", "/profiles/execution-capacity", {"rows": [], "expected_version": 0}),
    ("PUT", "/profiles/key-process-presets", {"action": "save", "name": "A", "processes": []}),
    ("PUT", "/profiles/process-group", {"rows": [], "expected_version": 0}),
    ("PUT", "/profiles/comparison", {"scenario_id": None}),
    ("PUT", "/profiles/main-case/1", {"scenario_id": None, "expected_pair": [None, None]}),
    ("POST", "/profiles/past-data/parse", {"table": "월별", "text": ""}),
    ("PUT", "/profiles/past-data", {"tables": {"월별": {"rows": []}}, "expected_version": 0}),
)


@pytest.mark.parametrize(("method", "path", "payload"), WRITES, ids=[w[1] for w in WRITES])
def test_every_write_is_refused_on_the_server_below_manager(
    host: Any, method: str, path: str, payload: dict[str, Any]
) -> None:
    _get(host)
    before = _versions()
    grades.install_caller_source(lambda: grades.Caller(grades.EDITOR))
    try:
        status, body = _put(host, path, payload, method)
    finally:
        request_context.install_api_judge()
    assert status == 403
    assert body["error"] == "grade"
    assert body["message"] == "관리자부터 HOME 설정을 저장할 수 있습니다"
    assert _versions() == before


def test_summary_saves_then_reports_unchanged_then_refuses_a_stale_form(host: Any) -> None:
    version = _get(host)["summary"]["version"]
    status, body = _put(
        host, "/profiles/summary-note", {"note": "DEMO 요약", "expected_version": version}
    )
    assert status == 200 and body["data"]["status"] == "saved"
    assert body["data"]["message"] == "Capa 요약을 저장했습니다."
    saved = body["data"]["version"]
    assert _repo().load_global_summary_note().note == "DEMO 요약"
    status, body = _put(
        host, "/profiles/summary-note", {"note": "DEMO 요약", "expected_version": saved}
    )
    assert body["data"]["status"] == "unchanged"
    assert body["data"]["message"].startswith("바뀐 것이 없습니다")
    status, body = _put(
        host, "/profiles/summary-note", {"note": "옛 화면", "expected_version": version}
    )
    assert status == 409
    assert "다른 사용자가 먼저" in body["message"]
    assert _repo().load_global_summary_note().note == "DEMO 요약"
    status, body = _put(host, "/profiles/summary-note", {"note": "", "expected_version": saved})
    assert body["data"]["message"] == "Capa 요약을 내렸습니다."


def test_top5_band_saves_and_validates(host: Any) -> None:
    version = _get(host)["top5"]["version"]
    status, body = _put(
        host, "/profiles/top5-band", {"min": 60, "max": 120, "expected_version": version}
    )
    assert status == 200, body
    assert body["data"]["message"] == "B/N Top5 확보율 구간을 저장했습니다."
    band = _repo().load_global_top5_band()
    assert (round(band.min_rate, 6), round(band.max_rate, 6)) == (0.6, 1.2)
    status, body = _put(
        host,
        "/profiles/top5-band",
        {"min": 130, "max": 120, "expected_version": body["data"]["version"]},
    )
    assert status == 422


def test_threshold_replaces_only_visible_months_and_refuses_out_of_range(host: Any) -> None:
    data = _get(host)
    months = data["inputs"]["months"]
    version = data["threshold"]["version"]
    monthly: list[list[float | None]] = [[None, None] for _ in months]
    monthly[0] = [120, 105]
    status, body = _put(
        host,
        "/profiles/securement-threshold",
        {
            "secure": 110,
            "warning": 100,
            "months": months,
            "monthly": monthly,
            "note": "DEMO 기준",
            "expected_version": version,
        },
    )
    assert status == 200, body
    assert body["data"]["message"] == "확보율 판정 기준을 공용 설정으로 저장했습니다."
    saved = _repo().load_global_securement_threshold()
    assert saved.source == "DEMO 기준"
    assert {int(m) for m in saved.rows["생산계획년월"]} == {months[0]}
    monthly[0] = [1095, 105]
    status, body = _put(
        host,
        "/profiles/securement-threshold",
        {
            "secure": 110,
            "warning": 100,
            "months": months,
            "monthly": monthly,
            "expected_version": saved.version,
        },
    )
    assert status == 422
    assert "1095" in body["message"]
    # 같은 값 다시 — 새 버전 없이 「바뀐 것이 없습니다」
    monthly[0] = [120, 105]
    status, body = _put(
        host,
        "/profiles/securement-threshold",
        {
            "secure": 110,
            "warning": 100,
            "months": months,
            "monthly": monthly,
            "expected_version": saved.version,
        },
    )
    assert body["data"]["status"] == "unchanged"


def test_advance_load_compares_the_version_it_started_from(host: Any) -> None:
    data = _get(host)
    months = data["inputs"]["months"][:3]
    version = data["advance_load"]["version"]
    status, body = _put(
        host,
        "/profiles/advance-load",
        {"months": months, "values": [1.5, None, 2.25], "expected_version": version},
    )
    assert status == 200, body
    assert body["data"]["message"] == "선행 B/O 를 공용 설정으로 저장했습니다."
    rows = _repo().load_global_advance_load().rows
    stored = dict(zip(rows["생산계획년월"].astype(int), rows["선행 물량"], strict=True))
    assert stored.get(months[0]) == 1.5 and stored.get(months[2]) == 2.25
    status, body = _put(
        host,
        "/profiles/advance-load",
        {"months": months, "values": [9.0, None, None], "expected_version": version},
    )
    assert status == 409, "대조 없던 저장에 Q3 가 버전 대조를 더했다"
    assert "선행 B/O" in body["message"]


def test_advance_shipment_saves(host: Any) -> None:
    data = _get(host)
    months = data["inputs"]["months"][:2]
    status, body = _put(
        host,
        "/profiles/advance-shipment",
        {
            "months": months,
            "values": [-0.5, 1.0],
            "expected_version": data["advance_shipment"]["version"],
        },
    )
    assert status == 200, body
    assert body["data"]["message"] == "선행 입고 실적을 공용 설정으로 저장했습니다."


def test_execution_capacity_saves_rows(host: Any) -> None:
    data = _get(host)
    month = data["inputs"]["months"][0]
    process = data["inputs"]["processes"][0]["value"]
    status, body = _put(
        host,
        "/profiles/execution-capacity",
        {
            "rows": [{"month": month, "process": process, "delta": 2.5, "note": "DEMO"}],
            "expected_version": data["execution"]["version"],
        },
    )
    assert status == 200, body
    assert body["data"]["message"] == "확보율 보정을 저장했습니다."
    rows = _repo().load_global_execution_capacity().rows
    assert list(rows["공정"]) == [process]


def test_key_process_presets_are_made_renamed_promoted_and_deleted(host: Any) -> None:
    data = _get(host)
    options = [item["value"] for item in data["key_process"]["options"]][:2]

    def seen() -> dict[str, Any]:
        view = _get(host)["key_process"]
        return {"version": view["version"], "default": view["default"] or ""}

    status, body = _put(
        host,
        "/profiles/key-process-presets",
        {
            "action": "save",
            "target": None,
            "name": "A 그룹",
            "processes": options,
            "seen": {**seen(), "target": "＋ 새 프리셋", "processes": []},
        },
    )
    assert status == 200, body
    assert body["data"]["message"] == "프리셋 「A 그룹」을 저장했습니다."
    status, body = _put(
        host,
        "/profiles/key-process-presets",
        {
            "action": "save",
            "target": None,
            "name": "B 그룹",
            "processes": options[:1],
            "seen": {**seen(), "target": "＋ 새 프리셋", "processes": []},
        },
    )
    assert status == 200, body
    status, body = _put(
        host,
        "/profiles/key-process-presets",
        {
            "action": "default",
            "target": "B 그룹",
            "seen": {**seen(), "target": "B 그룹", "processes": options[:1]},
        },
    )
    assert body["data"]["message"] == "「B 그룹」을 기본 프리셋으로 옮겼습니다."
    assert _repo().load_global_key_process().preset_names[0] == "B 그룹"
    old = seen()
    status, body = _put(
        host,
        "/profiles/key-process-presets",
        {
            "action": "save",
            "target": "A 그룹",
            "name": "A 그룹(개정)",
            "processes": options,
            "seen": {**old, "target": "A 그룹", "processes": options},
        },
    )
    assert status == 200 and body["data"]["target"] == "A 그룹(개정)"
    # 남이 기본을 바꾼 뒤의 「기본으로」 는 거절(2026-11-08 U2)
    status, body = _put(
        host,
        "/profiles/key-process-presets",
        {
            "action": "default",
            "target": "A 그룹(개정)",
            "seen": {
                "version": old["version"] - 1,
                "default": "A 그룹",
                "target": "A 그룹(개정)",
                "processes": options,
            },
        },
    )
    assert status == 409
    status, body = _put(
        host,
        "/profiles/key-process-presets",
        {
            "action": "delete",
            "target": "B 그룹",
            "seen": {**seen(), "target": "B 그룹", "processes": options[:1]},
        },
    )
    assert body["data"]["message"] == "프리셋 「B 그룹」을 지웠습니다."
    assert list(_repo().load_global_key_process().preset_names) == ["A 그룹(개정)"]


def test_process_group_saves_and_refuses_a_stale_form(host: Any) -> None:
    data = _get(host)
    rows = [
        {"process": row["process"], "group": row["group"]} for row in data["process_group"]["rows"]
    ]
    assert rows
    rows[0]["group"] = data["process_group"]["groups"][0]
    version = data["process_group"]["version"]
    status, body = _put(
        host, "/profiles/process-group", {"rows": rows, "expected_version": version}
    )
    assert status == 200, body
    assert body["data"]["message"] == "라인 그룹을 저장했습니다."
    status, body = _put(
        host, "/profiles/process-group", {"rows": rows, "expected_version": version}
    )
    assert status == 409


def test_comparison_and_main_case_write_the_first_revision_with_the_scenario(host: Any) -> None:
    data = _get(host)
    scenario = data["comparison"]["scenarios"][0]["id"]
    status, body = _put(host, "/profiles/comparison", {"scenario_id": scenario})
    assert status == 200, body
    profile = _repo().load_global_comparison_scenario()
    revisions = _repo().list_revisions(scenario)
    assert (profile.scenario_id, profile.revision_id) == (scenario, revisions[0].revision_id)
    case = _get(host)["main_cases"]["cases"][0]
    status, body = _put(
        host,
        "/profiles/main-case/1",
        {"scenario_id": scenario, "expected_pair": case["seen"]},
    )
    assert status == 200, body
    assert _repo().load_global_main_cases().case(1) == (scenario, revisions[0].revision_id)
    # 화면이 그린 짝(옛 짝)으로 다시 고르면 겹침
    status, body = _put(
        host,
        "/profiles/main-case/1",
        {"scenario_id": None, "expected_pair": case["seen"]},
    )
    assert status == 409


def test_past_data_parses_then_saves_with_the_stored_tables(host: Any) -> None:
    data = _get(host)
    status, body = _put(
        host,
        "/profiles/past-data/parse",
        {"table": "월별", "text": "생산계획년월\tDensity\tWafer Total\n202401\t10.5\t1000\n"},
        "POST",
    )
    assert status == 200, body
    parsed = body["data"]
    assert parsed["message"].startswith("1행을 읽었습니다")
    version = data["past"]["version"]
    status, body = _put(
        host,
        "/profiles/past-data",
        {"tables": {"월별": {"rows": parsed["rows"]}}, "expected_version": version},
    )
    assert status == 200, body
    assert body["data"]["message"] == "과거 구간을 공용 설정으로 저장했습니다."
    stored = _repo().load_global_past_data()
    assert [int(m) for m in stored.monthly["생산계획년월"]] == [202401]
    status, body = _put(
        host,
        "/profiles/past-data",
        {"tables": {"월별": {"rows": parsed["rows"]}}, "expected_version": version},
    )
    assert status == 409
    status, body = _put(
        host,
        "/profiles/past-data/parse",
        {"table": "월별", "text": "생산계획년월\tDensity\tWafer Total\n202401\t1,000\t5\n"},
        "POST",
    )
    assert status == 422


def test_the_box_part_carries_only_box_texts_without_a_calculation(host: Any) -> None:
    response = http(host, "GET", "/api/v1/home/settings?part=box")
    assert response.status == 200
    data = json.loads(response.body)["data"]
    assert data["texts"]["title"] == "HOME 설정"
    assert set(data) == {"read_only", "texts"}


def test_past_data_paste_box_says_its_rules_by_alert_and_serves_its_template(host: Any) -> None:
    """칸을 편 회차의 알림은 PA-01(되돌릴 수 없는 덮어쓰기 + 그 표 규칙 — 칸 안 글 없음), 양식은
    작업 줄의 「CSV 양식
    다운로드」 — 저장본(비면 예시 행)을 `PAST_<표>.csv` 로(지금 past_table_csv ·
    tests/test_past_data.py)."""
    from urllib.parse import quote

    # 단추 이름만 새 화면 낱말(「CSV 양식 내려받기」 — 낱말 표 N-7, 보드 D0-WHEN W-WORDS 나).
    from capa_simulation.api.react_words import CSV_TEMPLATE_LABEL
    from capa_simulation.components.past_data_management import (
        PAST_REPLACE_NOTICE,
        PAST_TABLE_SPECS,
    )

    data = _get(host)
    assert data["texts"]["past"]["template"] == CSV_TEMPLATE_LABEL
    by_name = {table["name"]: table for table in data["past"]["tables"]}
    for spec in PAST_TABLE_SPECS:
        opening = by_name[spec.name]["opening"]
        assert (opening["code"], opening["flash"]) == ("PA-01", "warning")
        assert opening["full"].startswith(PAST_REPLACE_NOTICE.split("—")[0].strip()[:10])
        assert "통째로 바뀝니다" in opening["full"]
        response = http(
            host, "GET", f"/api/v1/profiles/past-data/template.csv?table={quote(spec.name)}"
        )
        assert response.status == 200
        assert "PAST_" in dict(response.headers).get("content-disposition", "")
        first_line = response.body.decode("utf-8-sig").splitlines()[0]
        assert first_line.split(",") == list(spec.columns)
    assert (
        http(host, "GET", f"/api/v1/profiles/past-data/template.csv?table={quote('없음')}").status
        == 422
    )


def test_a_profile_read_failure_is_an_hm01_mark_not_a_500(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """공용 프로필을 읽지 못하면 지금 화면처럼 「데이터 Error」 마크 + HM-01 알림(500 이 아니다)."""
    import duckdb

    from capa_simulation.api import home_settings

    def broken(_request: Any) -> dict[str, Any]:
        raise duckdb.IOException("IO Error: Could not set lock on file")

    monkeypatch.setattr(home_settings, "settings_data", broken)
    response = http(host, "GET", "/api/v1/home/settings")
    assert response.status == 200
    error = json.loads(response.body)["data"]["error"]
    assert error["code"] == "HM-01" and error["mark"]
    assert error["note"]["code"] == "HM-01"


def test_a_stopped_home_locks_the_box_and_stands_no_fingerprint_blocks(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """계산이 멈춘 회차 — 지금 화면은 「HOME 설정」 상자를 잠그고 팝업을 열 수
    없다(`close_home_settings` · `render_home_settings_box(stopped=True)`). 재료는 `stopped` 를
    싣고 팝업 지문 덩이는 서지 않는다(지금 앱 쪽 팝업 덩이도 없다)."""
    from capa_simulation.components.home_settings import STOPPED_HELP
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 HOME 계산 오류")

    monkeypatch.setattr(simulation_cache, "get_home_simulation", broken)
    data = _get(host)
    assert data["stopped"] == STOPPED_HELP
    assert data["blocks"] == {}
