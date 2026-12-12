# Purpose: Admin 「배포 확인」 한 줄의 칸마다 꼴(합성 상태) · 사내 값 없음 · 새 서버 창구 · 지금
# 화면 펼침을 지킨다.

"""`deploy_check`(한 줄) · `api/start_check_view.deploy_check_view`(새 화면 창구) ·
`components/deploy_check_panel`(지금 화면 펼침).

칸 함수는 재료를 받는 순수 함수라 합성 재료로 칸마다 본다. 줄 전체는 합성 결과 파일 · 적용 기록을
시험 자리에 두고 지금 프로세스에서 모아 본다 — 키보드 글자만, 칸 차례, 사내 값처럼 보이는 합성
값(계정 · 경로 · pod 이름 · 까닭 원문)이 실리지 않는지. 컴포넌트 JS 는 AppTest 가 못 돌려 대역
(`diagnostic_copies`)이 받은 글로 본다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from streamlit.testing.v1 import AppTest

from capa_simulation import deploy_check, settings
from capa_simulation.api import start_check_view
from capa_simulation.api.app import ApiHeaders
from capa_simulation.auth import grades, request_context
from capa_simulation.components.diagnostic_copy import LINE_COMPONENT_KEY_PREFIX
from capa_simulation.deploy_check import (
    CELL_KEYS,
    Generation,
    LoginFacts,
    ProbeFacts,
    audit_cell,
    diag_gist,
    downtime_cell,
    entry_cell,
    extra_process_cell,
    limit_cell,
    login_cell,
    migration_cell,
    notice_cell,
    probe_cell,
    stamp_cell,
    start_cell,
    sync_cell,
)
from capa_simulation.io.container_start_report import CD_ONLY_ENVIRONMENT

# 합성 결과 파일 — 사내 값처럼 보이는 칸(계정 가림 · pod · 까닭 원문)을 일부러 싣는다.
REPORT: dict[str, Any] = {
    "version": 1,
    "written_at": "2026-12-12T09:00:00+09:00",
    "steps": {
        "install": {"status": "ok", "reason": "DEMO_INSTALL_REASON"},
        "token": {"status": "skipped", "reason": "DEMO_TOKEN_REASON"},
        "user_name": {"status": "ok", "reason": "있음"},
    },
    "bigdataquery_version": "2.5.0",
    "token_file": {"exists": False, "modified_at": None},
    "user_name": {"present": True, "masked": "de***"},
    "missing_environment": [],
    "pip_tail": [],
    "entry": {"asked": "react", "used": "react", "attempts": 2, "boot_failed": ["demo_stage"]},
    "sync": {
        "steps": {"timezone": {"status": "ok", "reason": "UTC+9"}},
        "started_at_utc": "2026-12-12T00:00:00Z",
        "pod": "demo-secret-pod-0",
        "pull_seconds": 2.5,
    },
}
SECRET_LOOKING = ("DEMO_INSTALL_REASON", "DEMO_TOKEN_REASON", "demo-secret-pod", "de***", "/")
KEYBOARD = re.compile(r"[0-9A-Za-z가-힣 .,;:()/?_\-]+")


def _write_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: dict[str, Any]) -> Path:
    path = tmp_path / "temp" / "container_start.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    (path.parent / "container_app_ready.json").write_text(
        json.dumps({"ready_at_utc": "2026-12-12T00:00:45Z"}), encoding="utf-8"
    )
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", path)
    return path


def _cells(line: str) -> list[str]:
    assert line.startswith(f"{deploy_check.KEY} ")
    return line[len(deploy_check.KEY) + 1 :].split("; ")


# --------------------------------------------------------------------------- 칸(순수)
def test_the_stamp_cell_keeps_a_stamp_and_blanks_odd_text() -> None:
    assert stamp_cell("202612120000") == "판 202612120000"
    assert stamp_cell(None) == "판 없음"
    assert stamp_cell("") == "판 없음"
    assert stamp_cell("C:/demo path; x") == "판 ?"


def test_the_entry_cell_names_the_server_and_the_switch_cell() -> None:
    assert entry_cell("streamlit", None) == "입구 지금화면, 칸 없음"
    assert entry_cell("react", {"asked": "react", "used": "react"}) == "입구 새화면, 칸 react"
    assert entry_cell("streamlit", {"asked": "demo"}) == "입구 지금화면, 칸 ?"
    assert (
        entry_cell("react", {"asked": "react", "attempts": 3, "boot_failed": ["a", "b"]})
        == "입구 새화면, 칸 react, 시도 3, 기동실패 2"
    )
    assert entry_cell("react", {"asked": "react", "attempts": True}) == "입구 새화면, 칸 react"


def test_the_migration_cell_shows_code_numbers_and_a_database_ahead() -> None:
    assert (
        migration_cell([Generation("시뮬", 42), Generation("설비", 38)])
        == "마이그레이션 시뮬 42, 설비 38"
    )
    assert (
        migration_cell([Generation("시뮬", 42, 43), Generation("설비", None)])
        == "마이그레이션 시뮬 42(DB 43), 설비 모름"
    )


def test_the_start_cell_carries_the_verdict_and_only_rows_that_are_not_ok() -> None:
    rows = [
        ("bigdataquery 설치", "정상", "DEMO 까닭"),
        ("통합인증", "건너뜀", "ADFS_CLIENT_ID 없음"),
        ("S3 키 기한", "실패", "꼴이 틀림"),
        ("DuckDB 메모리 한도", "건너뜀", "칸 없음"),
        ("새 단계 이름", "실패", "까닭"),
    ]
    assert start_cell("실패 있음", rows) == (
        "서버점검 실패있음, 통합인증 건너뜀, S3키기한 실패, DuckDB한도 건너뜀, 새단계이름 실패"
    )
    assert start_cell("모두 정상", [("bigdataquery 설치", "정상", "")]) == "서버점검 모두정상"
    assert start_cell("결과없음") == "서버점검 결과없음"
    assert start_cell(None) == "서버점검 모름"


def test_the_downtime_cell_rounds_seconds_and_says_unknown() -> None:
    assert downtime_cell(2.54, 45.4) == "받기 2.5초, 앱응답 45초"
    assert downtime_cell(None, None) == "받기 모름, 앱응답 모름"


def test_the_limit_cell_reads_the_duckdb_cell_and_the_cgroup_limit() -> None:
    assert limit_cell("2GB", False, 8 * 1024**3, False) == "한도 DuckDB 2GB, 메모리 8.0GiB"
    assert limit_cell(None, False, None, True) == "한도 DuckDB 없음, 메모리 없음"
    assert limit_cell(None, True, None, False) == "한도 DuckDB 틀림, 메모리 모름"


def test_the_sync_cell_words_counts_and_the_boot_fence() -> None:
    assert sync_cell(False, None, 0, None, False) == "동기화 해당없음"
    assert sync_cell(True, "올릴 것 없음", 0, 7, True) == "동기화 올릴것없음, 세대 7 시작펜스"
    assert sync_cell(True, "올릴 것 있음", 2, 8, False) == "동기화 올릴것있음 2, 세대 8"
    assert sync_cell(True, "멈춤", 0, None, False) == "동기화 멈춤, 세대 없음"


def test_the_audit_extra_and_notice_cells() -> None:
    assert audit_cell(True, 0) == "감사미전송 0"
    assert audit_cell(True, 12) == "감사미전송 12"
    assert audit_cell(False, None) == "감사미전송 꺼짐"
    assert extra_process_cell((3, 12), None) == "부대공정 판 3, 공정 12"
    assert extra_process_cell(None, 2) == "부대공정 꺼짐, 마지막판 2"
    assert extra_process_cell(None, None) == "부대공정 판 없음"
    assert extra_process_cell(None, None, readable=False) == "부대공정 모름"
    assert notice_cell(True) == "공지 있음"
    assert notice_cell(False) == "공지 없음"


def test_the_login_cell_states_codes_retry_and_the_diag_gist() -> None:
    assert login_cell(LoginFacts("off")) == "자동로그인 꺼짐"
    assert login_cell(LoginFacts("none")) == "자동로그인 계정없음"
    assert login_cell(LoginFacts("ok")) == "자동로그인 정상"
    assert login_cell(LoginFacts("ok", trouble="unreached")) == "자동로그인 정상, 걸림 unreached"
    gist = diag_gist(-9, "SIGKILL", 31.04, "import", "full")
    assert gist == "종료 -9(SIGKILL) 31.0초 단계 import load full"
    assert login_cell(LoginFacts("stopped", stop_reason="cut_limit", retry=3, diag=gist)) == (
        "자동로그인 멈춤 cut_limit, 다시시도 3/3, "
        "진단 종료 -9(SIGKILL) 31.0초 단계 import load full"
    )
    assert diag_gist(None, "", None, "", "") == "종료 - -초 단계 - load -"


def test_the_probe_cell_reads_the_last_wait_and_the_check_count() -> None:
    assert probe_cell(ProbeFacts(routed=False)) == "탐침 창구없음"
    assert probe_cell(ProbeFacts(routed=True)) == "탐침 안 잼, 검사 0건"
    assert (
        probe_cell(ProbeFacts(True, asked=120, waited=60.2, ended="gone", checks=40))
        == "탐침 끊김 60초/120초, 검사 40건"
    )
    assert (
        probe_cell(
            ProbeFacts(True, asked=30, waited=30.0, ended="done", checks=5, check_failures=1)
        )
        == "탐침 다기다림 30초/30초, 검사 5건 실패 1"
    )


def test_the_guide_explains_every_cell_and_every_optional_tail() -> None:
    """Guide 「배포 확인」 절이 칸마다, 그리고 칸 뒤에 붙을 수 있는 꼬리마다 읽는 법을 싣는다 —
    줄에는 실리는데 Guide 에 없는 낱말(자동로그인 `걸림` · 탐침 `실패 m` 같은)이 생기면 멈춘다."""
    guide = (Path(deploy_check.__file__).parent / "guides" / "admin_area.md").read_text(
        encoding="utf-8"
    )
    section = guide.split(f"#### {deploy_check.TITLE}\n", 1)[1].split("\n#### ", 1)[0]
    for key in CELL_KEYS:
        assert f"`{key}`" in section, key
    tails = (
        "`시도 n`",
        "`기동실패 n`",
        "`(DB n)`",
        "`해당없음`",
        "`올릴것있음 n`",
        "`시작펜스`",
        "`꺼짐, 마지막판 n`",
        "`판 없음`",
        "`걸림 ",
        "`다시시도 n/3`",
        "`진단`",
        "`실패 m`",
        f"`{deploy_check.PROBE_NOT_MEASURED}`",
        f"`{deploy_check.PROBE_NO_ROUTE}`",
        f"`{deploy_check.UNKNOWN}`",
    )
    for tail in tails:
        assert tail in section, tail


def test_a_cell_that_falls_over_becomes_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> str:
        raise RuntimeError("demo")

    monkeypatch.setattr(deploy_check, "collect_notice", broken)

    line = deploy_check.deploy_check_line(
        "streamlit", simulation_db="", sync_managed=False, probe_routed=False
    )

    assert _cells(line)[-1] == "공지 모름"


# --------------------------------------------------------------------------- 줄 전체(지금 프로세스)
def test_the_line_has_every_cell_in_order_in_keyboard_letters_without_house_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_report(tmp_path, monkeypatch, REPORT)
    monkeypatch.setattr("capa_simulation.deploy_stamp.deployed_stamp", lambda: "202612120000")

    line = deploy_check.deploy_check_line(
        "react", simulation_db="", sync_managed=False, probe_routed=False
    )

    cells = _cells(line)
    assert [cell.split(" ", 1)[0] for cell in cells] == list(CELL_KEYS)
    assert cells[0] == "판 202612120000"
    assert cells[1] == "입구 새화면, 칸 react, 시도 2, 기동실패 1"
    assert cells[3].startswith("서버점검 건너뜀있음, 토큰 건너뜀")
    assert cells[4] == "받기 2.5초, 앱응답 45초"
    assert cells[8] == "부대공정 모름"  # DB 자리를 넘기지 않음
    assert cells[10] == "탐침 창구없음"
    assert KEYBOARD.fullmatch(line.replace(deploy_check.KEY, "")), line
    for value in SECRET_LOOKING:
        assert value not in line, value


def test_the_line_reads_the_extra_process_version_and_the_database_generation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DB 자리를 넘기면 부대공정 판 이력을 읽는다 — 판이 없는 새 DB 는 `판 없음`, 마이그레이션은
    코드 번호(앞서지 않음)."""
    from capa_simulation.persistence.snapshot_export import code_migration_version

    _write_report(tmp_path, monkeypatch, REPORT)
    database = str((tmp_path / "scenario.duckdb").resolve())

    cells = _cells(
        deploy_check.deploy_check_line(
            "streamlit", simulation_db=database, sync_managed=False, probe_routed=True
        )
    )

    assert cells[2] == (
        f"마이그레이션 시뮬 {code_migration_version('simulation')}, "
        f"설비 {code_migration_version('equipment')}"
    )
    assert cells[8] == "부대공정 판 없음"
    assert cells[10].startswith("탐침 ")
    assert cells[10] != "탐침 창구없음"


# --------------------------------------------------------------------------- 새 화면 창구
@pytest.fixture
def _judge() -> Any:
    request_context.install_api_judge()
    yield
    request_context.install_api_judge()


def _app() -> Any:
    return ApiHeaders(Starlette(routes=start_check_view.routes()))


def _get(app: Any) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", "/admin/deploy-check")
    return response.status, json.loads(response.body)


@pytest.mark.usefixtures("_judge")
def test_the_api_is_hidden_on_a_development_pc() -> None:
    status, body = _get(_app())
    assert status == 200
    assert body["data"]["blocks"][start_check_view.DEPLOY_CHECK_BLOCK] == {"visible": False}


@pytest.mark.usefixtures("_judge")
def test_the_api_serves_the_react_line_on_a_cd_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_report(tmp_path, monkeypatch, REPORT)
    database = str((tmp_path / "scenario.duckdb").resolve())
    monkeypatch.setattr("capa_simulation.api.app.database", lambda: database)

    status, body = _get(_app())

    assert status == 200
    shown = body["data"]["blocks"][start_check_view.DEPLOY_CHECK_BLOCK]
    assert {key: shown[key] for key in ("visible", "title", "icon")} == {
        "visible": True,
        "title": "배포 확인",
        "icon": "checklist",
    }
    cells = _cells(shown["line"])
    assert cells[1].startswith("입구 새화면, 칸 react")
    assert cells[8] == "부대공정 판 없음"
    assert cells[10] == "탐침 창구없음"


@pytest.mark.usefixtures("_judge")
def test_a_cd_server_without_a_report_still_shows_the_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(CD_ONLY_ENVIRONMENT[0], "demo-value")

    status, body = _get(_app())

    shown = body["data"]["blocks"][start_check_view.DEPLOY_CHECK_BLOCK]
    assert status == 200 and shown["visible"] is True
    assert "서버점검 결과없음" in shown["line"]
    assert "demo-value" not in shown["line"]


@pytest.mark.usefixtures("_judge")
def test_a_locked_admin_area_refuses_the_deploy_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_report(tmp_path, monkeypatch, REPORT)
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))

    status, body = _get(_app())

    assert status == 403
    assert body["error"] == "admin_locked"
    assert body["data"] is None


# --------------------------------------------------------------------------- 지금 화면 펼침
PANEL_SCRIPT = """
from pathlib import Path

import capa_simulation.settings as settings
from capa_simulation.components.deploy_check_panel import render_deploy_check

settings.DUCKDB_PATH = Path({database!r})
settings.CONTAINER_START_REPORT_PATH = Path({report!r})
render_deploy_check()
"""


def test_the_current_panel_shows_the_line_with_a_line_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, diagnostic_copies: dict[str, str]
) -> None:
    report = _write_report(tmp_path, monkeypatch, REPORT)
    script = PANEL_SCRIPT.format(database=str(tmp_path / "scenario.duckdb"), report=str(report))

    app = AppTest.from_string(script)
    app.run(timeout=120)

    assert not list(app.exception), [element.message for element in app.exception]
    labels = [item.label for item in app.expander] + [item.label for item in app.status]
    assert labels == ["배포 확인"]
    line = diagnostic_copies[f"{LINE_COMPONENT_KEY_PREFIX}{deploy_check.COPY_KEY}"]
    cells = _cells(line)
    assert cells[1] == "입구 지금화면, 칸 react, 시도 2, 기동실패 1"
    assert cells[8] == "부대공정 판 없음"
    # 펼침 안에 설명 글을 두지 않는다 — 한 줄 칸과 단추뿐(UI-TXT-01).
    assert not [caption.value for caption in app.caption]
    assert not [text.value for text in app.markdown]


def test_the_current_panel_draws_nothing_on_a_development_pc(
    tmp_path: Path, diagnostic_copies: dict[str, str]
) -> None:
    script = PANEL_SCRIPT.format(
        database=str(tmp_path / "scenario.duckdb"), report=str(tmp_path / "none.json")
    )

    app = AppTest.from_string(script)
    app.run(timeout=120)

    assert not list(app.exception)
    assert not list(app.expander) and not list(app.status)
    assert not [key for key in diagnostic_copies if key.startswith(LINE_COMPONENT_KEY_PREFIX)]
