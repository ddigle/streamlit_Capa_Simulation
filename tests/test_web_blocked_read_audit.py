# Purpose: 새 서버의 등급으로 막힌 읽기가 쓰기 거절과 같은 감사 한 줄을 남기고 응답은 그대로인지
# 본다.

"""막힌 읽기 감사(2026-12-02 끝 검토 R6 (가) — `api.read_gate`).

- 등급 밖 읽기 창구(Admin 묶음 · 진단 · 접속 기록 · 모듈 상태 · 잠긴 Admin Guide · 자동 갱신 탭 ·
  DB 등록 탭 · 숨긴 구현 중 화면 · 입장 화면 티저 · 설비 양식 CSV)는 거절 한 번에 감사 한 줄 —
  사건 · 칸은 지금 쓰기 거절과 같다(`authz_fail_grade` 동작 · 필요한 등급 · 지금 등급, 로그인
  끝남은 `authz_fail_signin`).
  표준 목표 창 열기 · 양식 CSV 는 `test_web_standard_target` 이 쓰기와 함께 센다.
- 응답(상태 · 코드)은 앞 판 그대로다 — 줄만 더한다.
- 열 수 있는 등급은 줄이 없다(거절이 아니다). 화면 꼴을 고르는 판정(껍데기 목록 · 탭 목록)도 줄이
  없다.
- 기록기를 켜면 그 줄이 지금 감사 읽기(「등급 때문에 막힘」)로 읽힌다.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, pending_view, shell_manifest
from capa_simulation.api.equipment_tables import TARGET_MASTER
from capa_simulation.api.host import create_host
from capa_simulation.audit import events, recorder
from capa_simulation.auth import grades, request_context
from capa_simulation.components.equipment_data_workspace import TABLE_ACTIONS

V = "/api/v1"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("readauditdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    request_context.install_api_judge()


@pytest.fixture
def lines(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, dict[str, Any]]]:
    """감사 줄 받기 — (사건, out, det)."""
    got: list[tuple[str, str, dict[str, Any]]] = []

    def record(ev: str, **kwargs: Any) -> None:
        got.append((ev, str(kwargs.get("out")), dict(kwargs.get("det") or {})))

    monkeypatch.setattr(recorder, "record", record)
    return got


def _as(caller: grades.Caller) -> None:
    grades.install_caller_source(lambda: caller)


def _hidden_screen() -> str:
    """숨긴 구현 중 화면 하나(자리 상자 화면 가운데 구현 중)."""
    by_id = shell_manifest.screens_by_id()
    return next(
        screen
        for screen in (*pending_view.PENDING_SCREENS, *pending_view.MODULE_SLOT_SCREENS)
        if by_id.get(screen, {}).get("unfinished")
    )


def _admin() -> str:
    return str(shell_manifest.declarations()["support"]["admin_area"])


def _reads() -> list[tuple[str, str, grades.Caller]]:
    """(주소, 동작, 막히는 사람) — 등급으로 막힌 읽기 창구 모두(표준 목표 둘은 그 시험 파일)."""
    viewer = grades.Caller(grades.VIEWER)
    return [
        ("/views/admin-area", "admin.area", viewer),
        ("/admin/process-rename.csv", "admin.area", viewer),
        ("/admin/diag", "admin.area", viewer),
        ("/admin/audit", "admin.area", viewer),
        ("/admin/modules", "admin.area", viewer),
        (f"/guides/{_admin()}", "admin.area", viewer),
        ("/scenario-mgmt/auto-update", "auto_update.view", grades.Caller(grades.EDITOR)),
        ("/scenario-mgmt/register", "scenario.db_register", viewer),
        (f"/views/pending/{_hidden_screen()}", "screen.unfinished", grades.Caller(grades.MANAGER)),
        ("/equipment/templates/master", TABLE_ACTIONS[TARGET_MASTER], viewer),
    ]


def test_every_blocked_read_leaves_one_grade_line_and_keeps_its_answer(
    host: Any, lines: list[tuple[str, str, dict[str, Any]]]
) -> None:
    for target, action, caller in _reads():
        _as(caller)
        lines.clear()
        response = http(host, "GET", V + target)
        assert response.status == 403, (target, response.status)
        assert lines == [
            (
                "authz_fail_grade",
                "denied",
                {"action": action, "need": grades.need_of(action), "have": caller.grade},
            )
        ], target
    request_context.install_api_judge()


def test_a_refused_teaser_read_leaves_one_line_and_stays_a_404(
    host: Any, lines: list[tuple[str, str, dict[str, Any]]]
) -> None:
    """입장 화면 티저는 개발자 몫(`screen.unfinished`) — 막히면 줄 하나, 답은 앞 판 그대로
    404(있는지도 말하지 않음). 화면은 `teaser.available` 일 때만 부른다."""
    _as(grades.Caller(grades.MANAGER))
    try:
        response = http(host, "GET", V + "/intro/teaser")
        assert response.status == 404 and json.loads(response.body)["error"] == "no_teaser"
        assert lines == [
            (
                "authz_fail_grade",
                "denied",
                {"action": "screen.unfinished", "need": "developer", "have": "manager"},
            )
        ]
    finally:
        request_context.install_api_judge()


def test_the_answers_stay_as_before(
    host: Any, lines: list[tuple[str, str, dict[str, Any]]]
) -> None:
    """상태 · 코드 · 글은 앞 판 그대로 — 감사 줄만 더했다."""
    _as(grades.Caller(grades.VIEWER))
    try:
        expected = {
            "/views/admin-area": ("admin_locked", grades.stop_text("admin.area", place="page")),
            "/admin/diag": ("admin_locked", grades.stop_text("admin.area", place="page")),
            "/admin/modules": ("admin_locked", grades.stop_text("admin.area", place="page")),
            f"/guides/{_admin()}": ("admin_locked", "개발자만 여는 화면입니다."),
            "/scenario-mgmt/register": (
                "grade",
                grades.refusal_text("scenario.db_register"),
            ),
        }
        for target, (code, message) in expected.items():
            body = json.loads(http(host, "GET", V + target).body)
            assert (body["error"], body["message"]) == (code, message), target
        body = json.loads(http(host, "GET", V + f"/views/pending/{_hidden_screen()}").body)
        assert body["error"] == "unfinished_hidden"
        assert body["data"]["stop"]["text"] == grades.stop_text("screen.unfinished", place="page")
    finally:
        request_context.install_api_judge()


def test_a_signed_out_read_leaves_the_sign_in_line(
    host: Any, lines: list[tuple[str, str, dict[str, Any]]]
) -> None:
    """로그인이 끝난 사람의 막힌 읽기는 등급 줄이 아니라 로그인 끝남 줄(지금 쓰기와 같은 가름)."""
    _as(grades.Caller(grades.VIEWER, ended="expired"))
    try:
        response = http(host, "GET", V + "/views/admin-area")
        assert response.status == 403
        assert json.loads(response.body)["error"] == "admin_locked"
        assert lines == [
            ("authz_fail_signin", "denied", {"action": "admin.area", "reason": "expired"})
        ]
    finally:
        request_context.install_api_judge()


def test_readers_who_may_read_and_the_screen_choices_leave_no_line(
    host: Any, lines: list[tuple[str, str, dict[str, Any]]]
) -> None:
    """열 수 있는 사람의 읽기 · 등급으로 화면 꼴만 고르는 읽기(껍데기 목록 · 시나리오 관리 탭
    목록)는 거절이 아니라 줄이 없다."""
    _as(grades.Caller(grades.DEVELOPER))
    try:
        for target in ("/scenario-mgmt/register", f"/views/pending/{_hidden_screen()}"):
            assert http(host, "GET", V + target).status == 200, target
        _as(grades.Caller(grades.VIEWER))
        manifest = json.loads(http(host, "GET", V + "/shell/manifest").body)["data"]
        assert manifest["admin_locked"] is True and manifest["hide_unfinished"] is True
        assert lines == []
    finally:
        request_context.install_api_judge()


def test_the_line_reads_as_blocked_by_grade_in_the_audit_view(host: Any) -> None:
    """기록기를 켠 프로세스 — 막힌 읽기 줄이 지금 쓰기 거절 줄과 같은 꼴로 큐에 들고 감사 읽기
    표시 이름은 「등급 때문에 막힘」 이다."""
    recorder.reset()
    recorder.start(env="cdep", version="test", inst="i-test")
    _as(grades.Caller(grades.EDITOR))
    try:
        assert http(host, "GET", V + "/scenario-mgmt/auto-update").status == 403
        (line,) = recorder.take_pending()
        assert line["ev"] == "authz_fail_grade" and line["out"] == "denied"
        assert line["det"] == {"action": "auto_update.view", "need": "manager", "have": "editor"}
        assert events.label_of(line["ev"]) == "등급 때문에 막힘"
    finally:
        recorder.reset()
        request_context.install_api_judge()


def test_a_read_blocked_only_by_the_preview_is_refused_without_a_line(
    lines: list[tuple[str, str, dict[str, Any]]],
) -> None:
    """「이 등급으로 보기」(R4)와 맞물림 — 막을지는 화면 판정(보는 등급), 줄은 실제 등급이다.
    미리 보기로만 막힌 읽기는 거절하되 줄이 없고, 실제로도 막힌 읽기는 한 줄, 열 수 있는 읽기는
    줄이 없다. 설비 내려받기(Static 대비 일정)도 같은 갈래다(`write_gate.screen_refusal`)."""
    import time

    from sso_support import LOGINID, OTHER_LOGINID, use_config

    from capa_simulation.api import read_gate, write_gate
    from capa_simulation.auth import runtime
    from capa_simulation.auth.identity import Identity

    def identity(loginid: str) -> Identity:
        now = int(time.time())
        return Identity(
            loginid=loginid,
            name="개발 사용자",
            dept="개발부서",
            iat=now - 10,
            exp=now + 3_600,
            jti="jti-demo",
            sid="sid-demo",
            auth_time=now - 10,
        )

    runtime.reset()
    request_context.install_api_judge()
    use_config()
    try:
        previewing = request_context.RequestIdentity(identity(LOGINID), preview=grades.VIEWER)
        with request_context.bound(previewing):
            assert read_gate.refused("admin.area")
            assert write_gate.screen_refusal("equipment.export") == (
                "grade",
                grades.refusal_text("equipment.export"),
            )
        assert lines == [], "미리 보기로만 막힘 — 막힌 사람이 없다"
        with request_context.bound(request_context.RequestIdentity(identity(LOGINID))):
            assert not read_gate.refused("admin.area")
            assert write_gate.screen_refusal("equipment.export") is None
        assert lines == [], "열 수 있는 읽기는 줄이 없다"
        with request_context.bound(request_context.RequestIdentity(identity(OTHER_LOGINID))):
            assert read_gate.refused("admin.area")
        assert [(event, det["action"]) for event, _out, det in lines] == [
            ("authz_fail_grade", "admin.area")
        ]
    finally:
        runtime.reset()
        request_context.install_api_judge()
