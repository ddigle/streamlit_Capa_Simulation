# Purpose: 새 서버 「자동 갱신」 탭 창구(상태 · 설정 저장 · 지금 실행 · 기록)를 끝-끝으로 지킨다.

"""새 서버 「자동 갱신」 창구(`api.auto_update_view`).

- 빈 저장소에서 첫 계산 요청이 내장 시드를 공식버전으로 세운 뒤 부른다(`test_web_scenario_mgmt` 와
  같은 바탕). 설정 저장 · 지금 실행은 지금 저장소 함수를 부르므로 쓴 뒤 저장소를 직접 읽어 본다.
- 이 시험 빌드에는 BigDataQuery 가 없다 — 「지금 실행」 은 지금 화면처럼 목록 조회 단계에서 멈춘
  오류 회차를 기록에 남기거나(주차 있는 공식버전), 주차가 없으면 돌지 않고 거절한다.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api.host import create_host

TAB = "/api/v1/scenario-mgmt/auto-update"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("audb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    assert http(app, "GET", "/api/v1/views/scenario-management").status == 200
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _get(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


def _post(
    app: Any, target: str, payload: dict[str, Any], key: str | None = None
) -> tuple[int, dict[str, Any]]:
    headers = {"content-type": "application/json"}
    if key is not None:
        headers["idempotency-key"] = key
    response = http(app, "POST", target, headers=headers, body=json.dumps(payload).encode("utf-8"))
    body = json.loads(response.body)
    refused = (body.get("data") or {}).get("refused") if response.status == 200 else None
    if refused:
        return int(refused["status"]), {"error": refused["code"], "message": refused["message"]}
    return response.status, body


def _repository() -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    return get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))


def test_the_tab_serves_status_settings_history_and_the_scheduler_alerts(host: Any) -> None:
    status, body = _get(host, TAB)
    assert status == 200
    data = body["data"]
    alerts = data["blocks"]["scenario_management@자동 갱신/alerts"]["items"]
    assert [note["code"] for note in alerts] == ["AU-01", "AU-02"]
    assert all(note["active"] is False for note in alerts)
    lines = data["status"]["lines"]
    assert lines[0] == {
        "label": "예약",
        "value": "이 서버에서는 꺼짐",
        "help": lines[0]["help"],
    }
    assert lines[1]["label"] == "현재 공식버전"
    config = data["settings"]["config"]
    assert set(config) == {"enabled", "check_time", "keyword", "threshold_percent"}
    assert data["settings"]["read_only"] is False
    assert data["run"]["can"] is True
    assert data["history"]["runs_caption"] == "최근 30회차까지 · 최근 것이 위"


def test_the_enabled_help_is_the_tab_toggle_help(host: Any) -> None:
    """「자동 갱신 켜기」 ⓘ 풍선 글은 지금 탭 st.toggle(help=) 글 그대로다(Markdown — 환경변수는
    `코드` 로 보인다 — 두 앱 풍선 장면 w10-scr-a tips-a1 의 <code> 하나)."""
    import ast
    import inspect

    from capa_simulation.components import auto_official_update_tab as tab

    calls = [
        node
        for node in ast.walk(ast.parse(inspect.getsource(tab)))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "toggle"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "자동 갱신 켜기"
    ]
    assert len(calls) == 1
    shown = next(item.value for item in calls[0].keywords if item.arg == "help")
    expected = eval(compile(ast.Expression(shown), "help", "eval"), vars(tab))  # noqa: S307
    served = _get(host, TAB)[1]["data"]["settings"]["helps"]["enabled"]
    assert served == expected and "`" in served


@pytest.mark.parametrize(
    ("key", "func", "label"),
    [
        ("time", "time_input", "확인 시각"),
        ("keyword", "text_input", "시뮬레이션명 키워드"),
        ("threshold", "number_input", "기준 확보율(%)"),
        ("changed_by", "text_input", "바꾼 사람(선택)"),
    ],
)
def test_the_settings_helps_are_the_tab_field_helps(
    host: Any, key: str, func: str, label: str
) -> None:
    """설정 칸 풍선 글은 지금 탭 칸의 help= 글 그대로다 — 기준 확보율은 자동 off 판정이 그 달
    미적용 달(소요 > 0 · 가용 0)도 보지 않는다는 글이고 「미만」 을 굵게(Markdown) 쓴다."""
    import ast
    import inspect

    from capa_simulation.components import auto_official_update_tab as tab

    calls = [
        node
        for node in ast.walk(ast.parse(inspect.getsource(tab)))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == func
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == label
    ]
    assert len(calls) == 1
    shown = next(item.value for item in calls[0].keywords if item.arg == "help")
    expected = eval(compile(ast.Expression(shown), "help", "eval"), vars(tab))  # noqa: S307
    assert _get(host, TAB)[1]["data"]["settings"]["helps"][key] == expected
    if key == "threshold":
        assert "**미만**" in expected and "그 달 미적용" in expected


def test_the_settings_save_follows_the_seen_version_and_refuses_a_stale_one(host: Any) -> None:
    data = _get(host, TAB)[1]["data"]["settings"]
    version = data["version"]
    config = data["config"]
    status, done = _post(
        host, f"{TAB}/settings", {**config, "expected_version": version, "changed_by": ""}
    )
    assert status == 200 and done["data"]["saved"] is False
    assert done["data"]["notice"]["text"].startswith("바뀐 것이 없습니다")
    status, done = _post(
        host,
        f"{TAB}/settings",
        {**config, "keyword": "DEMO", "expected_version": version, "changed_by": "시험"},
    )
    assert status == 200, done
    assert done["data"]["saved"] is True
    assert done["data"]["notice"]["text"].startswith("자동 갱신 설정을 저장했습니다")
    stored = _repository().load_auto_official_update_settings()
    assert stored.config.keyword == "DEMO" and stored.version == done["data"]["version"]
    status, refused = _post(
        host,
        f"{TAB}/settings",
        {**config, "keyword": "OTHER", "expected_version": version, "changed_by": ""},
    )
    assert (status, refused["error"]) == (409, "settings_conflict")
    assert _repository().load_auto_official_update_settings().config.keyword == "DEMO"
    status, refused = _post(host, f"{TAB}/settings", {**config, "changed_by": ""})
    assert (status, refused["error"]) == (409, "seen_missing")
    history = _get(host, TAB)[1]["data"]["history"]
    assert history["changes"] is not None
    assert history["changes"]["rows"][0][1]["text"] == "시험"


def test_a_second_settings_save_with_another_key_is_refused_by_the_seen_version(
    host: Any,
) -> None:
    """화면은 누름마다 새 요청 열쇠를 싣는다 — 같은 본문(같은 본 version)의 둘째 저장은 버전
    대조(장부 `VERSION_CHECK`)로 막히고 version 은 한 번만 오른다."""
    data = _get(host, TAB)[1]["data"]["settings"]
    body = {**data["config"], "keyword": "PRESS", "expected_version": data["version"]}
    status, first = _post(host, f"{TAB}/settings", {**body, "changed_by": ""}, key="press-set-1")
    assert status == 200 and first["data"]["saved"] is True, first
    status, again = _post(host, f"{TAB}/settings", {**body, "changed_by": ""}, key="press-set-2")
    assert (status, again["error"]) == (409, "settings_conflict")
    stored = _repository().load_auto_official_update_settings()
    assert stored.version == first["data"]["version"] == data["version"] + 1


def test_a_run_request_while_a_round_runs_does_not_start_another(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """「지금 실행」 의 둘째 요청(새 열쇠)은 실행 잠금(장부 `RUN_CLAIM` — 지금 앱과 같은
    `auto_official_update_runner._RUN_LOCK`)에 걸려 회차를 잡지 않고 「이미 도는 중」 알림이다.
    잠금은 도는 회차 하나를 흉내 내 쥔다(주차 확인은 통과시킴 — 잠금 앞에서 멈추지 않게)."""
    from capa_simulation import auto_official_update_runner as runner

    monkeypatch.setattr(runner, "current_official_baseline", lambda _repository: None)
    before = len(_repository().list_auto_official_update_runs(limit=30))
    assert runner._RUN_LOCK.acquire(blocking=False)
    try:
        status, busy = _post(host, f"{TAB}/run", {}, key="press-run-2")
    finally:
        runner._RUN_LOCK.release()
    assert status == 200, busy
    assert [item["text"] for item in busy["data"]["notices"]] == [runner.BUSY_MESSAGE]
    assert len(_repository().list_auto_official_update_runs(limit=30)) == before


def test_run_now_without_bigdataquery_records_a_stopped_round_or_refuses_without_a_week(
    host: Any,
) -> None:
    before = len(_repository().list_auto_official_update_runs(limit=30))
    status, done = _post(host, f"{TAB}/run", {})
    if status == 409:
        assert done["error"] == "missing_week"
        assert len(_repository().list_auto_official_update_runs(limit=30)) == before
        return
    assert status == 200, done
    notice = done["data"]["notices"][0]
    assert notice["kind"] == "error" and notice["place"] == "beside"
    assert notice["text"].startswith("지금 실행 회차 — 오류.")
    assert len(_repository().list_auto_official_update_runs(limit=30)) == before + 1
    runs = _get(host, TAB)[1]["data"]["history"]["runs"]
    assert runs is not None and runs["rows"][0][1]["text"] == "지금 실행"


def test_grades_a_manager_reads_values_only_and_an_editor_does_not_see_the_tab(host: Any) -> None:
    """탭은 관리자부터, 설정 저장 · 지금 실행은 개발자만 — 관리자는 값만(설정 칸 잠김 · 「지금
    실행」 없음)이고 두 쓰기는 403 등급 글, 실무자는 탭 값부터 403 이다. 아무것도 쓰지 않는다."""
    from capa_simulation.auth import grades, request_context

    stored = _repository().load_auto_official_update_settings()
    runs = len(_repository().list_auto_official_update_runs(limit=30))
    held = grades.caller_source()
    try:
        grades.install_caller_source(lambda: grades.Caller(grades.MANAGER))
        status, body = _get(host, TAB)
        assert status == 200
        assert body["data"]["settings"]["read_only"] is True
        assert body["data"]["run"]["can"] is False
        edit = grades.refusal_text("auto_update.edit")
        config = body["data"]["settings"]["config"]
        status, refused = _post(
            host,
            f"{TAB}/settings",
            {**config, "keyword": "MGR", "expected_version": stored.version, "changed_by": ""},
        )
        assert (status, refused["error"], refused["message"]) == (403, "grade", edit)
        status, refused = _post(host, f"{TAB}/run", {})
        assert (status, refused["error"], refused["message"]) == (403, "grade", edit)
        grades.install_caller_source(lambda: grades.Caller(grades.EDITOR))
        status, body = _get(host, TAB)
        assert status == 403 and body["message"] == grades.refusal_text("auto_update.view")
    finally:
        grades.install_caller_source(held or request_context.api_caller)
    after = _repository().load_auto_official_update_settings()
    assert (after.version, after.config) == (stored.version, stored.config)
    assert len(_repository().list_auto_official_update_runs(limit=30)) == runs
