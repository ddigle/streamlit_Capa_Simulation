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
from fragment_browser import FragmentBrowser, install_fragment_browser
from starlette.applications import Starlette
from streamlit.proto.WidgetStates_pb2 import WidgetState
from streamlit.testing.v1 import AppTest

from capa_simulation import deploy_check, settings
from capa_simulation.api import start_check_view
from capa_simulation.api.app import ApiHeaders
from capa_simulation.auth import grades, request_context
from capa_simulation.components import deploy_check_panel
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
    improve_cell,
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
from capa_simulation.persistence.repository import DuckDBScenarioRepository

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


def test_the_improve_cell_has_five_words_and_a_card_count_only_where_cards_are_written() -> None:
    assert improve_cell("ready", 12) == "개선 ready, 카드 12"
    assert improve_cell("ready", None) == "개선 ready, 카드 모름"
    assert improve_cell("읽기만", 0) == "개선 읽기만, 카드 0"
    assert improve_cell("off", None) == "개선 off"
    assert improve_cell("unset", 3) == "개선 unset"
    assert improve_cell("꺼짐", 3) == "개선 꺼짐"


def test_the_improve_cell_reads_memory_values_without_calling_the_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """칸 재료는 끄개 · 자리 낱말과 이미 지은 저장소의 메모리 요약 수뿐이다 — 저장소를 짓거나
    부르지 않는다(지은 한 벌이 없으면 `카드 모름`)."""
    from capa_simulation.io import improve_store

    def never() -> None:
        raise AssertionError("배포 확인이 개선 저장소를 지었다")

    monkeypatch.setattr(improve_store, "store", never)
    monkeypatch.setattr(improve_store, "status_word", lambda: "ready")
    monkeypatch.setattr(improve_store, "current", lambda: None)
    assert deploy_check.collect_improve() == "개선 ready, 카드 모름"
    monkeypatch.setattr(improve_store, "memory_card_count", lambda: 4)
    assert deploy_check.collect_improve() == "개선 ready, 카드 4"
    monkeypatch.setattr(improve_store, "status_word", lambda: "꺼짐")
    assert deploy_check.collect_improve() == "개선 꺼짐"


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
    assert probe_cell(ProbeFacts(routed=True)) == "탐침 안잼, 검사 0건"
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


@pytest.fixture
def _empty_probe() -> Any:
    from capa_simulation import ops_probe

    ops_probe.reset()
    yield
    ops_probe.reset()


@pytest.mark.usefixtures("_empty_probe")
def test_the_probe_cell_counts_checks_and_failures_since_the_server_started() -> None:
    """`검사 n건 실패 m` 의 n · m 은 같은 바탕(서버가 뜬 뒤)이다 — 「운영 탐침」 표의 최근 200건
    고리에서 밀려난 실패도 m 에 남는다."""
    from capa_simulation import ops_probe

    hit = ops_probe.ProbeHit(0.0, "GET", "/_stcore/health", "kube-probe", None, "")
    ops_probe.note_hit(hit, 503)
    for _ in range(ops_probe.RING_SIZE):
        ops_probe.note_hit(hit, 200)

    assert deploy_check.collect_probe(True) == (
        f"탐침 {deploy_check.PROBE_NOT_MEASURED}, 검사 {ops_probe.RING_SIZE + 1}건 실패 1"
    )
    assert deploy_check.PROBE_NOT_MEASURED == "안잼"


def test_every_step_word_key_is_a_server_start_step_label() -> None:
    """`STEP_WORDS` 열쇠는 「서버 시작 점검」 표 단계 이름 상수를 글자로 옮긴 것이다 — 두 쪽이
    어긋나면(이름을 바꾸거나 단계를 더함) 짧은 이름이 조용히 「빈칸 걷은 원래 이름」 으로 바뀌므로
    여기서 멈춘다. 짧은 이름은 빈칸 없는 낱말이고 서로 겹치지 않는다."""
    from capa_simulation.components.container_start_check import CUSTOM_TABLE_STEP_LABEL
    from capa_simulation.components.memory_diagnostic import MEMORY_LIMIT_STEP_LABEL
    from capa_simulation.components.object_sync_status import KEY_EXPIRY_STEP_LABEL
    from capa_simulation.components.sso_status import START_STEP_LABEL
    from capa_simulation.io.container_start_report import (
        BDQ_LOGIN_LABEL,
        STEP_LABELS,
        SYNC_STEP_LABELS,
    )

    labels = {
        *STEP_LABELS.values(),
        START_STEP_LABEL,
        BDQ_LOGIN_LABEL,
        *SYNC_STEP_LABELS.values(),
        KEY_EXPIRY_STEP_LABEL,
        CUSTOM_TABLE_STEP_LABEL,
        MEMORY_LIMIT_STEP_LABEL,
    }
    assert set(deploy_check.STEP_WORDS) == labels
    words = list(deploy_check.STEP_WORDS.values())
    assert all(" " not in word for word in words), words
    assert len(set(words)) == len(words), words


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
        "`ready`",
        "`읽기만`",
        "`off`",
        "`unset`",
        "`꺼짐`",
        "`카드 n`",
        "`카드 모름`",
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

    assert _cells(line)[CELL_KEYS.index("공지")] == "공지 모름"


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
    assert cells[-1] == "개선 off"  # 운영이 아닌 시험 서버 — 저장 자리가 없다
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
# `app.py` 처럼 실행 표지(`begin_app_run`)와 여닫기 빈 프래그먼트를 세운다 — 여닫기가 어느 회차로
# 가는지(빈 프래그먼트인가, 펼침의 프래그먼트인가)를 진짜 프래그먼트 회차로 가른다.
PANEL_SCRIPT = """
from pathlib import Path

import capa_simulation.settings as settings
from capa_simulation.components.deploy_check_panel import render_deploy_check
from capa_simulation.sidebar_status import begin_app_run, render_box_toggle_sink

settings.DUCKDB_PATH = Path({database!r})
settings.CONTAINER_START_REPORT_PATH = Path({report!r})
run = begin_app_run()
render_box_toggle_sink()
render_deploy_check()
run.finish()
"""
LINE_COPY_KEY = f"{LINE_COMPONENT_KEY_PREFIX}{deploy_check.COPY_KEY}"


def _count_extra_reads(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """부대공정 판 이력 읽기(한 줄 가운데 DuckDB 를 여는 칸)를 센다."""
    reads: list[int] = []
    original = DuckDBScenarioRepository.load_extra_process_state

    def counted(self: DuckDBScenarioRepository) -> Any:
        reads.append(1)
        return original(self)

    monkeypatch.setattr(DuckDBScenarioRepository, "load_extra_process_state", counted)
    return reads


def _expander_id(browser: FragmentBrowser, key: str) -> str:
    """그 키의 펼침(상태 위젯)을 그린 마지막 메시지의 위젯 id — 브라우저가 여닫기로 보내는 id."""
    for message in reversed(browser.emitted or browser.messages):
        if message.WhichOneof("type") != "delta" or message.delta.WhichOneof("type") != "add_block":
            continue
        block = message.delta.add_block
        if block.WhichOneof("type") == "expandable" and block.expandable.id.endswith(f"-{key}"):
            return str(block.expandable.id)
    raise AssertionError(f"{key} 펼침을 그린 메시지가 없다")


def test_the_current_panel_builds_the_line_only_while_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, diagnostic_copies: dict[str, str]
) -> None:
    """접힌 회차는 줄을 짓지 않는다 — 부대공정 판 이력을 읽지 않아 잦은 Admin 회차마다 DuckDB 를
    열지 않는다. 편 회차에만 한 줄 칸 · 「한 줄 복사」 가 선다."""
    report = _write_report(tmp_path, monkeypatch, REPORT)
    reads = _count_extra_reads(monkeypatch)
    script = PANEL_SCRIPT.format(database=str(tmp_path / "scenario.duckdb"), report=str(report))

    app = AppTest.from_string(script)
    app.run(timeout=120)
    app.run(timeout=120)

    assert not list(app.exception), [element.message for element in app.exception]
    labels = [item.label for item in app.expander] + [item.label for item in app.status]
    assert labels == ["배포 확인"]
    assert LINE_COPY_KEY not in diagnostic_copies
    assert reads == []

    app.session_state[deploy_check.EXPANDER_KEY] = True
    app.run(timeout=120)

    assert not list(app.exception), [element.message for element in app.exception]
    assert reads == [1]
    cells = _cells(diagnostic_copies[LINE_COPY_KEY])
    assert cells[1] == "입구 지금화면, 칸 react, 시도 2, 기동실패 1"
    assert cells[8] == "부대공정 판 없음"
    # 펼침 안에 설명 글을 두지 않는다 — 한 줄 칸과 단추뿐(UI-TXT-01).
    assert not [caption.value for caption in app.caption]
    assert not [text.value for text in app.markdown]


def test_opening_the_panel_runs_only_its_fragment_and_builds_the_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, diagnostic_copies: dict[str, str]
) -> None:
    """여닫기는 앱 전체도, 사이드바 상자의 빈 프래그먼트도 아니라 펼침의 프래그먼트만 돌린다
    (UI-PRF-01) — 편 그 회차에 줄이 지어진다. 빈 프래그먼트로 옮겨 가면 편 상자가 빈 채 남는다."""
    browser = install_fragment_browser(monkeypatch)
    report = _write_report(tmp_path, monkeypatch, REPORT)
    reads = _count_extra_reads(monkeypatch)
    script = PANEL_SCRIPT.format(database=str(tmp_path / "scenario.duckdb"), report=str(report))
    app = AppTest.from_string(script)
    app.run(timeout=120)
    assert not list(app.exception), [element.message for element in app.exception]
    assert LINE_COPY_KEY not in diagnostic_copies
    box = browser.fragment_keyed(deploy_check_panel.FRAGMENT_KEY)
    expander = _expander_id(browser, deploy_check.EXPANDER_KEY)

    states = app._tree.get_widget_states()
    kept = [state for state in states.widgets if state.id != expander]
    del states.widgets[:]
    states.widgets.extend(kept)
    states.widgets.append(WidgetState(id=expander, bool_value=True))
    browser.fragment_queue = [box]
    app._run(widget_state=states)

    assert not list(app.exception), [element.message for element in app.exception]
    assert browser.started == [[box]]
    assert all(
        message.delta.fragment_id == box
        for message in browser.messages
        if message.WhichOneof("type") == "delta"
    )
    assert reads == [1]
    assert _cells(diagnostic_copies[LINE_COPY_KEY])[8] == "부대공정 판 없음"
    assert app.session_state[f"{deploy_check.EXPANDER_KEY}__remembered"] == (True, "배포 확인")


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
