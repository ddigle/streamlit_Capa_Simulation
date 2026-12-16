# Purpose: 새 서버 「DB 등록」 탭 창구(상태 알림 · 원천 CSV 올림 · 저장 · 거절)를 끝-끝으로 지킨다.

"""새 서버 「DB 등록」 창구(`api.scenario_register`).

- 빈 저장소에서 첫 계산 요청이 내장 시드를 공식버전으로 세운 뒤 부른다(`test_web_scenario_mgmt` 와
  같은 바탕). 원천 CSV 는 합성 견본(`source_csv_samples` — `DEMO_*` 만)이다.
- 저장은 지금 저장소 함수를 부르므로 쓴 뒤 저장소를 직접 읽어 지금 앱이 읽는 자리와 같은지 본다.
- BigDataQuery 는 없는 것으로 본다 — DB 조회 길은 지금 화면처럼 상태 알림 `AD-04` 와 잠긴
  저장 · 조회 실패 거부 글까지만 본다. 패키지가 깔린 PC(사내)에서도 조회를 보내지 않게 그
  시험은 `sys.modules` 칸을 비워 「패키지 없음」 으로 막는다.
"""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any
from urllib.parse import quote

import pytest
from asgi_driver import http
from source_csv_samples import demo_core_rows, source_csv_bytes
from test_source_csv import _with_custom

from capa_simulation import settings
from capa_simulation.api import calc_entry, scenario_register
from capa_simulation.api.host import create_host

TAB = "/api/v1/scenario-mgmt/register"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("regdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    # 첫 계산 요청이 내장 시드를 공식버전으로 세운다.
    assert http(app, "GET", "/api/v1/views/scenario-management").status == 200
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _get(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


def _post(app: Any, target: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        "POST",
        target,
        headers={"content-type": "application/json"},
        body=json.dumps(payload).encode("utf-8"),
    )
    body = json.loads(response.body)
    refused = (body.get("data") or {}).get("refused") if response.status == 200 else None
    if refused:
        return int(refused["status"]), {"error": refused["code"], "message": refused["message"]}
    return response.status, body


def _upload(
    app: Any, data: bytes, name: str, modified: int | None = None
) -> tuple[int, dict[str, Any]]:
    """올림 — `modified` 는 새 화면이 싣는 파일 수정 시각(`File.lastModified` — 밀리초)."""
    tail = "" if modified is None else f"&modified={modified}"
    response = http(
        app,
        "POST",
        f"{TAB}/csv/inspect?name={quote(name)}{tail}",
        headers={"content-type": "text/csv"},
        body=data,
    )
    return response.status, json.loads(response.body)


def _repository() -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    return get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))


def test_the_tab_serves_the_bigdataquery_state_alert_and_the_route_texts(host: Any) -> None:
    status, body = _get(host, TAB)
    assert status == 200
    data = body["data"]
    alerts = data["blocks"]["scenario_management@DB 등록/alerts"]["items"]
    assert [note["code"] for note in alerts] == ["AD-04"]
    assert alerts[0]["tab"] == "DB 등록"
    texts = data["texts"]
    assert texts["routes"] == ["DB 조회", "CSV 파일"]
    assert texts["csv"]["save"] == "CSV 파일로 시나리오 저장"
    assert texts["db"]["save"] == "DB 조회 후 시나리오 저장"
    assert data["held"] is None


def test_an_unreadable_file_gives_one_refusal_line_and_holds_nothing(host: Any) -> None:
    status, body = _upload(host, b"not,a,core\r\n1,2,3\r\n", "bad.csv")
    assert status == 200
    data = body["data"]
    assert "앱이 모르는 열" in data["refusal"]
    assert "table" not in data
    assert _get(host, TAB)[1]["data"]["held"] is None


def test_two_codes_list_every_code_plan_row_and_seed_the_first_pick(host: Any) -> None:
    rows = demo_core_rows(code="DEMO-SIM-1") + demo_core_rows(code="DEMO-SIM-2")
    status, body = _upload(host, source_csv_bytes(rows), "demo-two.csv")
    assert status == 200
    data = body["data"]
    assert data["value_line"].startswith("원천 CSV · 코드 2 · ")
    assert [column["name"] for column in data["table"]["columns"]] == [
        "등록여부",
        "저장가능",
        "시뮬레이션 코드",
        "PLAN 코드",
        "행 수",
    ]
    assert set(data["prefill"]) == {"DEMO-SIM-1", "DEMO-SIM-2"}
    assert data["pick"] is None  # 코드가 여럿이면 아무 행도 고르지 않는다(저장 잠김)
    held = _get(host, TAB)[1]["data"]["held"]
    assert held["file_id"] == data["file_id"]


def test_the_csv_save_refuses_blank_fields_and_a_changed_file_and_writes_nothing(
    host: Any,
) -> None:
    rows = demo_core_rows()
    _status, body = _upload(host, source_csv_bytes(rows), "demo-one.csv")
    data = body["data"]
    before = len(_repository().list_scenarios(include_archived=True))
    fields = {
        "file_id": data["file_id"],
        "code": "DEMO-SIM-1",
        "source_name": "",
        "scenario_name": "",
        "revision_name": "",
        "registered_at": "",
        "note": "",
    }
    status, refused = _post(host, f"{TAB}/csv/save", fields)
    assert (status, refused["error"]) == (422, "missing_fields")
    assert "원천 시뮬레이션명" in refused["message"] and "저장할 시나리오명" in refused["message"]
    status, refused = _post(
        host,
        f"{TAB}/csv/save",
        {**fields, "source_name": "S", "scenario_name": "N", "registered_at": "어제"},
    )
    assert (status, refused["error"]) == (422, "bad_registered_at")
    status, refused = _post(
        host,
        f"{TAB}/csv/save",
        {**fields, "file_id": "0" * 64, "source_name": "S", "scenario_name": "N"},
    )
    assert (status, refused["error"]) == (409, "changed_file")
    assert len(_repository().list_scenarios(include_archived=True)) == before


def test_the_csv_save_says_how_many_change_counts_were_not_numbers(host: Any) -> None:
    """변화대수 칸의 글자는 0 대로 보고 저장하며, 새 화면 저장 알림이 그 칸 수를 적는다."""
    rows = _with_custom(demo_core_rows(code="DEMO-SIM-CHG"))
    for row in rows:
        row["설비대수변화관리"] = "0"
    rows[0]["설비대수변화관리"] = "DEMO_글자"
    _status, body = _upload(host, source_csv_bytes(rows), "demo-change.csv")
    status, done = _post(
        host,
        f"{TAB}/csv/save",
        {
            "file_id": body["data"]["file_id"],
            "code": "DEMO-SIM-CHG",
            "source_name": "S",
            "scenario_name": "글자 칸 시험",
            "revision_name": "초기",
            "registered_at": "",
            "note": "",
        },
    )
    assert status == 200, done
    [warning] = [note for note in done["data"]["notices"] if "변화대수" in note["text"]]
    assert warning["kind"] == "warning"
    assert "1칸을 숫자로 읽지 못해 0 대로 보고" in warning["text"]


def test_the_csv_save_writes_a_scenario_the_current_app_reads(host: Any) -> None:
    """저장한 리비전 메모에 원천 파일 기록이 남는다 — 이름 · 올림과 함께 온 수정 시각(KST 분) · 올린
    바이트 sha256 앞 8자리."""
    rows = _with_custom(demo_core_rows())
    payload = source_csv_bytes(rows)
    # 2026-12-01 09:30:15 KST(합성 값).
    _status, body = _upload(host, payload, "demo-one.csv", modified=1796085015000)
    data = body["data"]
    assert data["pick"] == 0
    prefill = data["prefill"]["DEMO-SIM-1"]
    status, done = _post(
        host,
        f"{TAB}/csv/save",
        {
            "file_id": data["file_id"],
            "code": "DEMO-SIM-1",
            "source_name": prefill["source_name"],
            "scenario_name": "CSV 등록 시험",
            "revision_name": prefill["revision_name"],
            "registered_at": "2026-08-29 14:30:00",
            "note": "합성 견본",
        },
    )
    assert status == 200, done
    saved = done["data"]
    assert saved["notices"][0]["kind"] == "success"
    assert saved["notices"][0]["text"].startswith("CSV 등록 시험을 저장하고 r1을 올렸습니다")
    repository = _repository()
    scenario = next(
        item for item in repository.list_scenarios() if item.scenario_id == saved["scenario_id"]
    )
    assert scenario.scenario_name == "CSV 등록 시험"
    assert scenario.source_type == "CSV_CORE_DATA_UPLOAD"
    assert scenario.source_simulation_code == "DEMO-SIM-1"
    assert str(scenario.source_registered_at).startswith("2026-08-29 14:30")
    revision = repository.list_revisions(saved["scenario_id"])[0]
    assert revision.revision_id == saved["revision_id"]
    digest = hashlib.sha256(payload).hexdigest()[:8]
    assert f"CSV 파일 demo-one.csv (수정 2026-12-01 09:30 · 해시 {digest}) · " in (
        revision.note or ""
    )
    # 저장했으면 올린 파일을 놓는다 — 같은 이름으로 다시 누르면 같은 이름 거절이 먼저다.
    assert _get(host, TAB)[1]["data"]["held"] is None
    status, refused = _post(
        host,
        f"{TAB}/csv/save",
        {
            "file_id": data["file_id"],
            "code": "DEMO-SIM-1",
            "source_name": "S",
            "scenario_name": "CSV 등록 시험",
        },
    )
    assert (status, refused["error"]) == (409, "same_name")


def test_a_tab_that_registered_a_csv_saves_on_it_without_reloading(host: Any) -> None:
    """등록 응답으로 탭이 새 시나리오에 선다(화면은 불러오기 확인을 따로 부르지 않는다) — 그 탭의
    사이드바 「새 리비전 저장」 이 「다시 불러와」 로 막히지 않는다(등록이 불러올 때 본 최신을
    적는다)."""
    tab = {"x-capa-tab": "csvsavetab"}
    rows = _with_custom(demo_core_rows())
    response = http(
        host,
        "POST",
        f"{TAB}/csv/inspect?name={quote('demo-tab.csv')}",
        headers={**tab, "content-type": "text/csv"},
        body=source_csv_bytes(rows),
    )
    data = json.loads(response.body)["data"]
    prefill = data["prefill"]["DEMO-SIM-1"]
    form = {
        "file_id": data["file_id"],
        "code": "DEMO-SIM-1",
        "source_name": prefill["source_name"],
        "scenario_name": "탭 CSV 등록 뒤 저장",
        "revision_name": prefill["revision_name"],
        "registered_at": "2026-08-30 09:00:00",
        "note": "",
    }
    headers = {**tab, "content-type": "application/json"}
    response = http(
        host, "POST", f"{TAB}/csv/save", headers=headers, body=json.dumps(form).encode("utf-8")
    )
    saved = json.loads(response.body)["data"]
    assert response.status == 200 and "refused" not in saved, saved
    # 수정 시각을 싣지 않은 올림은 「모름」 이다.
    [revision] = _repository().list_revisions(saved["scenario_id"])
    assert "CSV 파일 demo-tab.csv (수정 모름 · 해시 " in (revision.note or "")
    payload = {"source": f"revision:{saved['revision_id']}", "name": "등록 뒤 저장", "note": ""}
    response = http(
        host,
        "POST",
        "/api/v1/scenario-edits/revision",
        headers=headers,
        body=json.dumps(payload).encode("utf-8"),
    )
    body = json.loads(response.body)
    # 편집 없이 누른 저장 — 「다시 불러와」(seen_missing)가 아니라 그 리비전 그대로라는 안내다.
    assert response.status == 200 and "refusal" not in body["data"], body
    assert body["data"]["notice"]["text"].startswith("바뀐 것이 없습니다"), body


def test_drop_forgets_the_held_file(host: Any) -> None:
    _upload(host, source_csv_bytes(demo_core_rows(4)), "demo-four.csv")
    assert _get(host, TAB)[1]["data"]["held"] is not None
    status, body = _post(host, f"{TAB}/csv/drop", {})
    assert status == 200 and body["data"]["dropped"] is True
    assert _get(host, TAB)[1]["data"]["held"] is None


def test_a_catalog_query_without_bigdataquery_returns_the_current_refusal(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "bigdataquery", None)
    status, refused = _post(host, f"{TAB}/catalog", {"start": "2026-11-01", "end": "2026-12-01"})
    assert status in (502, 422)
    assert refused["error"] in ("catalog_failed",)
    status, refused = _post(host, f"{TAB}/catalog", {"start": "2026-12-02", "end": "2026-12-01"})
    assert (status, refused["error"]) == (422, "bad_window")


def test_an_oversized_upload_is_refused_before_reading(host: Any) -> None:
    response = http(
        host,
        "POST",
        f"{TAB}/csv/inspect?name=big.csv",
        headers={
            "content-type": "text/csv",
            "content-length": str(scenario_register.UPLOAD_LIMIT_BYTES + 1),
        },
        body=b"x",
    )
    assert response.status == 413


def test_the_official_history_carries_the_current_column_widths(host: Any) -> None:
    status, body = _get(host, "/api/v1/scenario-mgmt/history")
    assert status == 200
    columns = body["data"]["blocks"]["scenario_management/history"]["columns"]
    assert [column.get("px") for column in columns] == [66, 96, 54, 112, None]


def test_a_viewer_is_refused_the_tab_the_upload_and_the_save_with_the_grade_text(host: Any) -> None:
    """DB 등록은 실무자부터 — 열람 등급은 탭 값 · 올림 · 저장 모두 403 봉투 · 등급 글이고 아무것도
    쓰지 않는다."""
    from capa_simulation.auth import grades, request_context

    before = len(_repository().list_scenarios(include_archived=True))
    text = grades.refusal_text("scenario.db_register")
    held = grades.caller_source()
    try:
        grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
        status, body = _get(host, TAB)
        assert status == 403 and body["error"] == "grade" and body["message"] == text
        status, body = _upload(host, source_csv_bytes(demo_core_rows(4)), "demo.csv")
        assert status == 403 and body["error"] == "grade" and body["message"] == text
        status, refused = _post(
            host,
            f"{TAB}/csv/save",
            {
                "file_id": "0" * 64,
                "code": "DEMO-SIM-1",
                "source_name": "S",
                "scenario_name": "등급",
            },
        )
        assert (status, refused["error"], refused["message"]) == (403, "grade", text)
    finally:
        grades.install_caller_source(held or request_context.api_caller)
    assert len(_repository().list_scenarios(include_archived=True)) == before


def test_uploads_are_held_per_person_and_tab_and_not_pushed_out_by_others(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D9 — 올린 CSV 칸은 사람 · 탭마다 한 벌이다. 다른 사람 · 탭이 여럿(아홉 넘게) 올려도 내 칸을
    밀어내지 않고(전체 끝은 칸 수 64 · 바이트 1GiB), 30분 쓰지 않은 칸만 놓는다."""
    import time as clock

    from capa_simulation.api import scenario_register as register

    uploads = register._Uploads()
    summary = None

    def held(name: str, size: int = 10) -> register.Held:
        return register.Held(name, f"{name}.csv", b"x" * size, summary)  # type: ignore[arg-type]

    now = [1000.0]
    monkeypatch.setattr(clock, "monotonic", lambda: now[0])
    uploads.put(("me", "tab1"), held("mine"))
    for index in range(20):
        now[0] += 1
        uploads.put((f"user{index}", "tab"), held(f"f{index}"))
    found = uploads.get(("me", "tab1"))
    assert found is not None and found.file_id == "mine"
    now[0] += register.HELD_TTL_SECONDS - 1
    assert uploads.get(("me", "tab1")) is not None, "쓰면 시간이 다시 선다"
    now[0] += register.HELD_TTL_SECONDS + 1
    assert uploads.get(("me", "tab1")) is None
    assert uploads.get(("user0", "tab")) is None
