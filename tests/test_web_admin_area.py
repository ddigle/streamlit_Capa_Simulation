# Purpose: 새 서버 Admin Area 창구의 덩이 · 쓰기 · 내려받기 · 등급 벽(R3 ㄱ)과 화면 글 묶음을 본다.

"""새 서버 Admin Area 창구(`api.admin_area` · `api.admin_diag` · `api.admin_walls`).

- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부른다.
- 쓰기는 지금 화면이 부르는 같은 저장소 함수다 — 판 대조 · 바뀐 것 없음 · 판 모름(422)을 본다.
- 벽: 화면 등급으로 Admin 을 못 여는 사람은 읽기까지 403 이고, 공지는 운영 서버의 실제 개발자가
  아니면 · 사내 DB 계정 · 토큰 · 동기화 올리기는 실제 개발자가 아니면 거절하고 쓰지 않으며 거절 감사
  줄을 남긴다(이 시험 빌드는 운영 기동을 하지 않아 브라우저로는 볼 수 없는 자리다).
- 서버가 다시 지은 글은 지금 화면 조각의 같은 글과 묶는다(두 벌의 그물).
"""

from __future__ import annotations

import json
import types
from datetime import time, timedelta
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import notice_board, settings
from capa_simulation.api import admin_area, admin_walls, calc_entry
from capa_simulation.api.host import create_host
from capa_simulation.audit import recorder as audit_recorder
from capa_simulation.auth import grades, request_context, runtime
from capa_simulation.auth.config import SsoMode
from capa_simulation.korea_time import KST

V = "/api/v1"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("admindb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _get(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", V + target)
    return response.status, json.loads(response.body)


def _send(app: Any, method: str, target: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        method,
        V + target,
        headers={"content-type": "application/json"},
        body=json.dumps(body).encode("utf-8"),
    )
    return response.status, json.loads(response.body)


@pytest.fixture
def viewer() -> Any:
    """화면 등급이 열람인 요청(통합인증 켜짐의 개발자 아닌 사람과 같은 판정)."""
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
    yield
    request_context.install_api_judge()


@pytest.fixture
def audit_lines(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    lines: list[tuple[str, dict[str, Any]]] = []

    def record(ev: str, **kwargs: Any) -> None:
        lines.append((ev, kwargs))

    monkeypatch.setattr(audit_recorder, "record", record)
    return lines


@pytest.fixture
def operational(monkeypatch: pytest.MonkeyPatch) -> None:
    """운영 서버(통합인증 꺼짐 — 신원 없음)로 판정하게 한다."""
    fake = types.SimpleNamespace(operational=True, mode=SsoMode.OFF)
    monkeypatch.setattr(runtime, "config", lambda: fake)


# --------------------------------------------------------------------------- 덩이
def test_the_view_serves_every_admin_block(host: Any) -> None:
    status, body = _get(host, "/views/admin-area")
    assert status == 200
    blocks = body["data"]["blocks"]
    for name in (
        "admin_area/title",
        "admin_area/tabs",
        "admin_area/alerts",
        "admin_area/process_rename.available",
        "admin_area/process_rename.table",
        "admin_area/process_rename.heading",
        "admin_area/display_order.rules",
        "admin_area/display_order.heading",
        "admin_area/process_group.table",
        "admin_area/process_group.heading",
        "admin_area@원천 품질/source_quality.caption",
        "admin_area/extra_process",
        "admin_area/route_exceptions",
        "admin_area/notice",
        "admin_area@표시순서 관리/alerts",
        "admin_area@부대공정/alerts",
    ):
        assert name in blocks, name
    assert blocks["admin_area/title"] == {"items": ["Admin Area"]}
    labels = [item["label"] for item in blocks["admin_area/tabs"]["items"]]
    assert labels == [
        "Proc Rename",
        "표시순서 관리",
        "원천 품질",
        "부대공정",
        "라인 그룹",
        "부하 예외",
        "공지",
    ]
    codes = [note["code"] for note in blocks["admin_area/alerts"]["items"]]
    assert codes == ["AD-02", "AD-03", "MO-01", "AD-06"]
    # 개발 PC 는 C-DEP 가 아니라 부대공정 · 부하 예외 쓰기가 잠긴다(지금 화면과 같은 까닭 글).
    from capa_simulation.components.sso_identity import NOT_PRODUCTION_REASON

    assert blocks["admin_area/extra_process"]["lock"] == NOT_PRODUCTION_REASON
    assert blocks["admin_area/route_exceptions"]["lock"] == NOT_PRODUCTION_REASON
    assert body["data"]["meta"]["today"]


def test_the_diag_view_hides_every_section_off_the_production_server(host: Any) -> None:
    status, body = _get(host, "/admin/diag")
    assert status == 200
    diag = body["data"]["blocks"]["admin_area/diag"]
    assert {name: part["visible"] for name, part in diag.items()} == {
        "audit": False,
        "bdq": False,
        "sync": False,
        "modules": False,
    }
    status, _body = _get(host, "/admin/audit")
    assert status == 403


def _sync_status(**changes: Any) -> Any:
    from capa_simulation import object_sync_worker

    return object_sync_worker.WorkerStatus(alive=True, phase="idle", last_tick=0.0, **changes)


def test_the_sync_section_counts_the_next_try_on_the_workers_clock(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """「다음 시도 n초 뒤」 는 일꾼 시계(단조 시계)로 센다 — 지금 화면 `_render_body` 와 같다.
    벽시계로 세면 다음 시도가 늘 「0초 뒤」 다."""
    import time as clock

    from capa_simulation import object_sync_worker
    from capa_simulation.api import data_place
    from capa_simulation.components import object_sync_status

    status = _sync_status(next_try_at=clock.monotonic() + 90.0)
    health = object_sync_worker.SyncHealth(object_sync_worker.TITLE_DIRTY)
    monkeypatch.setattr(data_place, "sync_panel_applies", lambda: True)
    monkeypatch.setattr(object_sync_status, "current_health", lambda: (status, health))
    _status, body = _get(host, "/admin/diag")
    lines = body["data"]["blocks"]["admin_area/diag"]["sync"]["lines"]
    waits = [line for line in lines if line.startswith("**다음 시도**")]
    assert waits and waits[0] != "**다음 시도** · 0초 뒤", lines
    seconds = int(waits[0].removeprefix("**다음 시도** · ").removesuffix("초 뒤"))
    assert 80 <= seconds <= 90


def test_the_sync_section_carries_the_copy_text_of_the_screen(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """「DB 동기화」 펼침의 「복사」 글 — 지금 화면 `_render_body` 와 같은 제목(판정 · CI/CD 판정
    낱말)과 평문 줄이다."""
    from capa_simulation import object_sync_worker
    from capa_simulation.api import data_place
    from capa_simulation.components import object_sync_status
    from capa_simulation.components.diagnostic_copy import diagnostic_text, plain_lines

    status = _sync_status(seq=7)
    health = object_sync_worker.SyncHealth(object_sync_worker.TITLE_CLEAN)
    monkeypatch.setattr(data_place, "sync_panel_applies", lambda: True)
    monkeypatch.setattr(object_sync_status, "current_health", lambda: (status, health))
    _status, body = _get(host, "/admin/diag")
    sync = body["data"]["blocks"]["admin_area/diag"]["sync"]
    assert sync["copy"] == diagnostic_text(
        "DB 동기화 · 올릴 것 없음 · CI/CD 눌러도 됨", plain_lines(sync["lines"])
    )
    assert "**" not in sync["copy"] and "\n세대 · 7\n" in sync["copy"]


@pytest.mark.parametrize(
    ("title", "verdict", "tone"),
    [
        ("올릴 것 없음", "올릴 것 없음 · CI/CD 눌러도 됨", "ok"),
        ("올릴 것 있음", "올릴 것 있음 · 기다리세요", "wait"),
        ("실패", "실패 · 누르면 저장 잃음", "bad"),
    ],
)
def test_the_list_row_of_db_sync_carries_the_panel_verdict_words_and_a_tone(
    host: Any, monkeypatch: pytest.MonkeyPatch, title: str, verdict: str, tone: str
) -> None:
    """목록 줄 둘째 줄(보드 답 D4-A) — 지금 펼침 제목의 판정 + CI/CD 판정 낱말 그대로, 점은 판정
    색의 갈래."""
    from capa_simulation import object_sync_worker
    from capa_simulation.api import data_place
    from capa_simulation.components import object_sync_status

    health = object_sync_worker.SyncHealth(title)
    monkeypatch.setattr(data_place, "sync_panel_applies", lambda: True)
    monkeypatch.setattr(object_sync_status, "current_health", lambda: (_sync_status(), health))
    _status, body = _get(host, "/admin/diag")
    sync = body["data"]["blocks"]["admin_area/diag"]["sync"]
    assert (sync["verdict"], sync["tone"]) == (verdict, tone)


@pytest.mark.parametrize(
    ("title", "audit", "verdict", "tone", "overdue_line"),
    [
        # 미전송만 있는 감사(실패 없음 · 30분 안)는 판정을 바꾸지 않는다 — 쓰는 동안 늘 있다.
        ("올릴 것 없음", {"unshipped_since": -60.0}, "올릴 것 없음 · CI/CD 눌러도 됨", "ok", False),
        ("올릴 것 없음", {"failures": 1}, "올릴 것 없음 · 기다리세요", "wait", False),
        (
            "올릴 것 없음",
            {"unshipped_since": -1_801.0},
            "올릴 것 없음 · 누르면 감사 기록 잃음",
            "bad",
            True,
        ),
        ("올릴 것 있음", {"failures": 2}, "올릴 것 있음 · 기다리세요", "wait", False),
        (
            "올리는 중",
            {"failures": 3, "unshipped_since": -3_600.0},
            "올리는 중 · 누르면 감사 기록 잃음",
            "bad",
            True,
        ),
        # DB 가 이미 빨강이면 DB 낱말이 선다(더 나쁜 쪽이 이김 — 같으면 DB).
        ("실패", {"unshipped_since": -3_600.0}, "실패 · 누르면 저장 잃음", "bad", True),
    ],
)
def test_the_cicd_verdict_of_the_new_screen_watches_audit_failures_and_the_30_minute_limit(
    host: Any,
    monkeypatch: pytest.MonkeyPatch,
    title: str,
    audit: dict[str, Any],
    verdict: str,
    tone: str,
    overdue_line: bool,
) -> None:
    """감사 올리기는 실패이거나 올리지 못한 줄이 30분 넘게 남았을 때만 판정을 주황 · 빨강으로
    올린다(감사 미전송 수는 보지 않음). 빨강의 까닭은 값 줄 「감사 올리기 밀림 · 30분 넘음」 이고
    「복사」 글 제목도 같은 낱말이다. 지금 화면 배지 표는 그대로다."""
    import time as clock

    from capa_simulation import object_sync_worker
    from capa_simulation.api import data_place
    from capa_simulation.audit import shipper
    from capa_simulation.components import object_sync_status

    now = clock.monotonic()
    state = dict(audit)
    if "unshipped_since" in state:
        state["unshipped_since"] = now + state["unshipped_since"]
    health = object_sync_worker.SyncHealth(title)
    monkeypatch.setattr(data_place, "sync_panel_applies", lambda: True)
    monkeypatch.setattr(object_sync_status, "current_health", lambda: (_sync_status(), health))
    monkeypatch.setattr(audit_recorder, "enabled", lambda: True)
    monkeypatch.setattr(shipper, "health", lambda: shipper.AuditHealth(worker=True, **state))
    _status, body = _get(host, "/admin/diag")
    sync = body["data"]["blocks"]["admin_area/diag"]["sync"]
    assert (sync["verdict"], sync["tone"]) == (verdict, tone)
    assert sync["copy"].startswith(f"DB 동기화 · {verdict}\n")
    assert ("**감사 올리기 밀림** · 30분 넘음" in sync["lines"]) is overdue_line
    assert object_sync_status.cicd_verdict(health) == object_sync_status.CICD_VERDICTS[title]


def test_the_cicd_verdict_ignores_audit_on_a_server_without_audit(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """감사 기록이 꺼진 서버는 감사 상태가 남아 있어도 DB 판정 그대로다."""
    import time as clock

    from capa_simulation import object_sync_worker
    from capa_simulation.api import data_place
    from capa_simulation.audit import shipper
    from capa_simulation.components import object_sync_status

    stale = shipper.AuditHealth(failures=4, unshipped_since=clock.monotonic() - 7_200.0)
    health = object_sync_worker.SyncHealth(object_sync_worker.TITLE_CLEAN)
    monkeypatch.setattr(data_place, "sync_panel_applies", lambda: True)
    monkeypatch.setattr(object_sync_status, "current_health", lambda: (_sync_status(), health))
    monkeypatch.setattr(audit_recorder, "enabled", lambda: False)
    monkeypatch.setattr(shipper, "health", lambda: stale)
    _status, body = _get(host, "/admin/diag")
    sync = body["data"]["blocks"]["admin_area/diag"]["sync"]
    assert (sync["verdict"], sync["tone"]) == ("올릴 것 없음 · CI/CD 눌러도 됨", "ok")


def test_the_list_rows_of_modules_and_login_carry_their_words_and_tones(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """모듈 상태는 제목의 셈(실패가 있으면 bad · 꺼짐만 있으면 wait), 자동 로그인은 「상태」 값 줄
    첫 낱말과 지금 화면 이름(「BDQ 자동 로그인」 — 알림 AD-10 · AD-23 이 가리키는 이름)."""
    import capa_simulation.navigation as navigation
    from capa_simulation.api import admin_diag
    from capa_simulation.components import bdq_login_admin
    from capa_simulation.module_registry import ModuleRecord, ModuleScan

    def record(index: int, state: str) -> ModuleRecord:
        name = f"m{index}"
        return ModuleRecord(name, settings.DATA_DIR / name, state, "", None)  # type: ignore[arg-type]

    def scan(*states: str) -> ModuleScan:
        records = tuple(record(index, state) for index, state in enumerate(states))
        return ModuleScan(settings.DATA_DIR, True, records, "", ())

    monkeypatch.setattr(navigation, "module_scan", lambda: scan("on", "off"))
    section = admin_diag.modules_section()
    assert (section["verdict"], section["tone"]) == ("켜짐 1 · 꺼짐 1 · 실패 0", "wait")
    monkeypatch.setattr(navigation, "module_scan", lambda: scan("on", "failed"))
    assert admin_diag.modules_section()["tone"] == "bad"
    monkeypatch.setattr(navigation, "module_scan", lambda: scan("on"))
    assert admin_diag.modules_section()["tone"] == "ok"

    stored = types.SimpleNamespace(stored=object())
    assert admin_diag.bdq_verdict(None) == (bdq_login_admin.UNREAD_WORD, "wait")
    empty = types.SimpleNamespace(load=types.SimpleNamespace(stored=None), state="none")
    assert admin_diag.bdq_verdict(empty) == (bdq_login_admin.NONE_WORD, "wait")
    ok = types.SimpleNamespace(load=stored, state="ok")
    assert admin_diag.bdq_verdict(ok) == ("정상", "ok")
    stopped = types.SimpleNamespace(load=stored, state="stopped")
    assert admin_diag.bdq_verdict(stopped) == ("멈춤", "bad")


def test_the_login_section_carries_the_current_screen_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """자동 로그인 칸 title 은 지금 화면 이름 `BDQ_LOGIN_LABEL`(「BDQ 자동 로그인」 — 알림 AD-10 ·
    AD-23 이 가리키는 이름)."""
    from capa_simulation.api import admin_diag, admin_walls
    from capa_simulation.io import bdq_login, bdq_login_store
    from capa_simulation.io.container_start_report import BDQ_LOGIN_LABEL

    monkeypatch.setattr(bdq_login_store, "availability", lambda: None)
    monkeypatch.setattr(admin_walls, "real_developer", lambda: True)
    monkeypatch.setattr(bdq_login, "status", lambda: None)
    section = admin_diag.bdq_section()
    assert section["visible"] and section["title"] == BDQ_LOGIN_LABEL == "BDQ 자동 로그인"


# --------------------------------------------------------------------------- 내려받기
def test_downloads_are_the_service_bytes(host: Any) -> None:
    from capa_simulation.persistence.cache import (
        load_global_display_order,
        load_global_process_rename,
    )
    from capa_simulation.services.display_order_csv import display_order_to_csv
    from capa_simulation.services.display_order_editor import validate_display_order
    from capa_simulation.services.extra_process_pack import template_zip
    from capa_simulation.services.process_rename import process_rename_to_csv

    database = str(settings.DUCKDB_PATH.resolve())
    rename = load_global_process_rename(database)
    response = http(host, "GET", V + "/admin/process-rename.csv")
    assert response.status == 200
    assert response.body == process_rename_to_csv(rename.rules)
    assert f"PROC_RENAME_v{rename.version}.csv" in (response.header("content-disposition") or "")
    order = load_global_display_order(database)
    response = http(host, "GET", V + "/admin/display-order.csv")
    assert response.body == display_order_to_csv(
        validate_display_order(order.rules, allow_value_clashes=True), allow_value_clashes=True
    )
    response = http(host, "GET", V + "/admin/extra-process/template.zip")
    assert response.status == 200
    assert response.body == template_zip()


# --------------------------------------------------------------------------- 쓰기
def test_process_rename_save_checks_the_version_and_skips_unchanged(host: Any) -> None:
    _status, body = _get(host, "/views/admin-area")
    blocks = body["data"]["blocks"]
    version = blocks["admin_area/process_rename.heading"]["version"]
    rows = blocks["admin_area/process_rename.table"]["rows"]
    status, refused = _send(host, "PUT", "/admin/process-rename", {"rows": rows})
    assert status == 422 and refused["error"] == "expected_missing"
    new_rows = [*rows, ["DEMO-ADMIN-공정", "DEMO 표시"]]
    status, saved = _send(
        host,
        "PUT",
        "/admin/process-rename",
        {"rows": new_rows, "note": "시험", "expected_version": version},
    )
    assert status == 200 and saved["data"]["saved"] is True
    after = saved["data"]["version"]
    assert after == version + 1
    status, same = _send(
        host, "PUT", "/admin/process-rename", {"rows": new_rows, "expected_version": after}
    )
    assert status == 200 and same["data"]["saved"] is False
    from capa_simulation.components.process_rename_management import (
        PROCESS_RENAME_UNCHANGED_MESSAGE,
    )

    assert same["data"]["message"] == PROCESS_RENAME_UNCHANGED_MESSAGE
    status, stale = _send(
        host, "PUT", "/admin/process-rename", {"rows": rows, "expected_version": version}
    )
    assert status == 409 and stale["error"] == "version_conflict"
    _status, body = _get(host, "/views/admin-area")
    table = body["data"]["blocks"]["admin_area/process_rename.table"]["rows"]
    assert ["DEMO-ADMIN-공정", "DEMO 표시"] in table


def test_process_group_and_display_order_saves_reach_the_store(host: Any) -> None:
    _status, body = _get(host, "/views/admin-area")
    blocks = body["data"]["blocks"]
    group = blocks["admin_area/process_group.table"]["rows"]
    heading = blocks["admin_area/process_group.heading"]
    option = heading["options"][0]
    changed = [[group[0][0], option], *group[1:]]
    status, saved = _send(
        host,
        "PUT",
        "/admin/process-group",
        {"rows": changed, "expected_version": heading["version"]},
    )
    assert status == 200 and saved["data"]["saved"] is True
    rules = blocks["admin_area/display_order.rules"]
    scope = rules["scopes"][0]
    page, tab = scope["page"], scope["tabs"][0]
    first = [row[2:] for row in rules["rows"] if row[0] == page and row[1] == tab]
    version = blocks["admin_area/display_order.heading"]["version"]
    status, same = _send(
        host,
        "PUT",
        "/admin/display-order",
        {"page": page, "tab": tab, "rows": first, "expected_version": version},
    )
    assert status == 200 and same["data"]["saved"] is False
    status, saved = _send(
        host,
        "PUT",
        "/admin/display-order",
        {"page": page, "tab": tab, "rows": first[1:], "expected_version": version},
    )
    assert status == 200 and saved["data"]["saved"] is True, saved
    _status, body = _get(host, "/views/admin-area")
    assert body["data"]["blocks"]["admin_area/display_order.heading"]["version"] == version + 1


def test_fixable_save_refusals_are_200_with_the_refusal_and_write_nothing(host: Any) -> None:
    """고칠 수 있는 저장 거절(겹친 이름 · 검사 실패 · 빈 붙여넣기 · 확인 안 함)은 200 +
    `refused` 다 — 쓰지 않았고(`saved` 거짓 · 판 그대로) 글은 지금 화면 거절 글
    (`save_status.error(refused)`)이다. 콘솔에 요청 실패 줄이 남지 않게(가정 A10). 판 모름 ·
    표 줄 꼴(422)은 4xx 그대로다."""
    from capa_simulation.persistence.cache import (
        load_global_display_order,
        load_global_process_group,
        load_global_process_rename,
    )
    from capa_simulation.services.process_rename import process_rename_duplicate_message

    database = str(settings.DUCKDB_PATH.resolve())
    _status, body = _get(host, "/views/admin-area")
    blocks = body["data"]["blocks"]
    rename = load_global_process_rename(database)
    version = blocks["admin_area/process_rename.heading"]["version"]
    rows = blocks["admin_area/process_rename.table"]["rows"]
    # 두 공정에 같은 표시명(1:1 검사) — 지금 화면도 저장하지 않고 거절 상자.
    clash = [*rows, ["DEMO-겹침-A", "DEMO 같은 이름"], ["DEMO-겹침-B", "DEMO 같은 이름"]]
    status, got = _send(
        host, "PUT", "/admin/process-rename", {"rows": clash, "expected_version": version}
    )
    assert status == 200, got
    refused = got["data"]["refused"]
    assert refused["code"] == "invalid" and refused["status"] == 422
    assert got["data"]["saved"] is False and got["data"]["message"] == refused["message"]
    assert refused["message"] == process_rename_duplicate_message("표시명", ["DEMO 같은 이름"])
    assert load_global_process_rename(database).version == rename.version
    status, empty = _send(host, "POST", "/admin/process-rename/paste", {"text": "  "})
    assert status == 200 and empty["data"]["refused"]["code"] == "empty"
    assert empty["data"]["message"] == admin_area.PASTE_EMPTY_RENAME
    status, empty = _send(host, "POST", "/admin/display-order/paste", {"text": ""})
    assert status == 200 and empty["data"]["refused"]["code"] == "empty"
    # 라인 그룹 — 한 공정을 두 그룹에(겹친 공정).
    group_rows = blocks["admin_area/process_group.table"]["rows"]
    options = blocks["admin_area/process_group.heading"]["options"]
    group_version = blocks["admin_area/process_group.heading"]["version"]
    before_group = load_global_process_group(database).version
    if group_rows and len(options) >= 2:
        twice = [[group_rows[0][0], options[0]], [group_rows[0][0], options[1]]]
        status, got = _send(
            host,
            "PUT",
            "/admin/process-group",
            {"rows": twice, "expected_version": group_version},
        )
        assert status == 200 and got["data"]["refused"]["code"] == "invalid", got
        assert load_global_process_group(database).version == before_group
    # 표시순서 — 범위 안 규칙 검사 실패.
    rules = blocks["admin_area/display_order.rules"]
    scope = rules["scopes"][0]
    page, tab = scope["page"], scope["tabs"][0]
    first = [row[2:] for row in rules["rows"] if row[0] == page and row[1] == tab]
    order_version = blocks["admin_area/display_order.heading"]["version"]
    before_order = load_global_display_order(database).version
    assert first, "첫 범위에 규칙이 있어야 한다"
    bad = [[0, *first[0][1:]], *first[1:]]  # 정렬우선순위 0 — 「1 이상의 정수」 검사
    status, got = _send(
        host,
        "PUT",
        "/admin/display-order",
        {"page": page, "tab": tab, "rows": bad, "expected_version": order_version},
    )
    assert status == 200 and got["data"]["refused"]["code"] == "invalid", got
    assert got["data"]["saved"] is False
    assert load_global_display_order(database).version == before_order
    # 요청 꼴 · 낡은 판은 4xx 그대로.
    status, missing = _send(host, "PUT", "/admin/process-rename", {"rows": clash})
    assert status == 422 and missing["error"] == "expected_missing"
    status, shape = _send(
        host, "PUT", "/admin/process-group", {"rows": "x", "expected_version": group_version}
    )
    assert status == 422 and shape["error"] == "bad_rows"


def test_a_store_that_cannot_write_is_not_a_fixable_refusal(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """저장소가 쓰지 못한 회차(DB 잠김 · 읽기 실패)는 고칠 입력이 없다 — 200 + refused 로
    바꾸지 않고 4xx 그대로(지금 화면은 같은 거절 상자)."""
    import duckdb

    from capa_simulation.persistence import cache

    _status, body = _get(host, "/views/admin-area")
    blocks = body["data"]["blocks"]
    version = blocks["admin_area/process_group.heading"]["version"]
    rows = blocks["admin_area/process_group.table"]["rows"]
    options = blocks["admin_area/process_group.heading"]["options"]
    changed = [[rows[0][0], options[-1]], *rows[1:]] if rows and options else rows

    class _Locked:
        def replace_global_process_group(self, *_args: Any, **_kwargs: Any) -> Any:
            raise duckdb.IOException("DEMO 잠김")

    monkeypatch.setattr(cache, "get_scenario_repository", lambda _database: _Locked())
    status, got = _send(
        host, "PUT", "/admin/process-group", {"rows": changed, "expected_version": version}
    )
    assert status == 422 and got["error"] == "invalid", got


def test_the_paste_windows_carry_the_paste_form_texts(host: Any) -> None:
    """붙여넣기 창 두 벌(표시명 · 표시순서)은 지금 paste_form 의 글을 싣는다 — 제목 줄 「CSV 양식
    다운로드」 · 잠긴 「적용」 까닭 둘 · 연 회차 알림 PA-01(확인 필요). 창 안에 글을 두지 않는다."""
    from capa_simulation import alerts

    # 단추 이름만 새 화면 낱말(「CSV 양식 내려받기」 — 낱말 표 N-7, 보드 D0-WHEN W-WORDS 나).
    from capa_simulation.api.react_words import CSV_TEMPLATE_LABEL
    from capa_simulation.components.paste_form import (
        PASTE_CONFIRM_WHY,
        PASTE_EMPTY_WHY,
        PASTE_OPENING_ALERT,
    )

    _status, body = _get(host, "/views/admin-area")
    blocks = body["data"]["blocks"]
    for name in ("process_rename", "display_order"):
        paste = blocks[f"admin_area/{name}.heading"]["paste"]
        assert paste["template"] == CSV_TEMPLATE_LABEL
        assert (paste["empty_why"], paste["confirm_why"]) == (PASTE_EMPTY_WHY, PASTE_CONFIRM_WHY)
        assert paste["opening_code"] == PASTE_OPENING_ALERT == "PA-01"
        assert paste["opening_level"] == alerts.spec(PASTE_OPENING_ALERT).level


def test_locked_writes_never_reach_the_store(host: Any) -> None:
    status, body = _send(host, "POST", "/admin/route-exceptions", {"expected_seq": 0, "picks": {}})
    assert status == 403 and body["error"] == "locked"
    status, body = _send(host, "POST", "/admin/extra-process/off", {"expected_seq": 0})
    assert status == 403 and body["error"] == "locked"


# --------------------------------------------------------------------------- 등급 벽
def test_admin_area_refuses_reads_and_writes_below_developer(
    host: Any, viewer: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.audit import recorder

    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **_kw: events.append(ev))
    for target in (
        "/views/admin-area",
        "/admin/process-rename.csv",
        "/admin/display-order.csv",
        "/admin/extra-process/template.zip",
        "/admin/diag",
    ):
        response = http(host, "GET", V + target)
        assert response.status == 403, target
        assert json.loads(response.body)["error"] == "admin_locked"
    # 막힌 읽기도 거절 한 번 = 감사 한 줄(끝 검토 R6 — 쓰기 거절과 같은 사건).
    assert events == ["authz_fail_grade"] * 5
    status, body = _send(host, "PUT", "/admin/process-rename", {"rows": [], "expected_version": 1})
    assert status == 403 and body["error"] == "admin_locked"
    # 쓰기 거절 한 번 = 감사 한 줄(새 판은 창구를 바로 부를 수 있다 — D6).
    assert events == ["authz_fail_grade"] * 6


def test_walled_admin_writes_below_developer_leave_one_audit_line_each(
    host: Any, viewer: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D8 — 사내 DB 계정 넣기 · 지우기 · 토큰 넣기 · 동기화 「지금 올리기」 창구도 잠긴 등급의
    쓰기 거절은 감사 한 줄(authz_fail_grade)을 남긴다(다른 Admin 쓰기 창구와 같은 잠금 —
    `_require_open_write`). 읽기용 잠금이 먼저 거절해 감사 없이 403 이던 길이다."""
    from capa_simulation.audit import recorder

    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **_kw: events.append(ev))
    for method, target, body in (
        ("POST", "/admin/sync/upload", {}),
        ("PUT", "/admin/bdq-login", {"account": "demo", "password": "x"}),
        ("DELETE", "/admin/bdq-login", {}),
        ("PUT", "/admin/bdq-login/token", {"token": "x"}),
    ):
        status, answer = _send(host, method, target, body)
        assert status == 403 and answer["error"] == "admin_locked", (target, answer)
    assert events == ["authz_fail_grade"] * 4


def test_notice_wall_refuses_on_the_production_server_and_writes_nothing(
    operational: None, audit_lines: list[tuple[str, dict[str, Any]]]
) -> None:
    notice_board.reset()
    until = notice_board.default_until().isoformat()
    with pytest.raises(admin_walls.WallRefused) as caught:
        admin_walls.send_notice("DEMO 공지", until, "")
    assert caught.value.message == admin_walls.NOTICE_NOT_ADMIN
    assert notice_board.current() is None
    assert audit_lines == [
        (admin_walls.AUDIT_NOTICE_SEND, {"out": "denied", "det": {"result": "not_admin"}})
    ]
    with pytest.raises(admin_walls.WallRefused):
        admin_walls.withdraw_notice("x")
    assert audit_lines[-1][0] == admin_walls.AUDIT_NOTICE_WITHDRAW
    assert audit_lines[-1][1]["out"] == "denied"
    with pytest.raises(admin_walls.WallRefused):
        admin_walls.check_notice("DEMO", time(23, 50))


def test_notice_send_and_withdraw_off_the_production_server(
    host: Any, audit_lines: list[tuple[str, dict[str, Any]]]
) -> None:
    notice_board.reset()
    clock = notice_board.default_until().strftime("%H:%M")
    status, checked = _send(host, "POST", "/admin/notice/check", {"text": "DEMO", "until": clock})
    assert status == 200, checked
    held = checked["data"]
    assert held["confirm"].startswith("끝 ")
    status, sent = _send(
        host,
        "POST",
        "/admin/notice",
        {"text": held["text"], "until": held["until"], "expected": held["expected"]},
    )
    assert status == 200 and sent["data"]["saved"] is True
    standing = notice_board.current()
    assert standing is not None and standing.text == "DEMO"
    _status, body = _get(host, "/views/admin-area")
    assert body["data"]["blocks"]["admin_area/notice"]["standing"]["id"] == standing.id
    status, gone = _send(host, "POST", "/admin/notice/withdraw", {"id": standing.id})
    assert status == 200 and gone["data"]["message"] == admin_walls.NOTICE_WITHDRAWN
    assert notice_board.current() is None
    assert [line[0] for line in audit_lines] == [
        admin_walls.AUDIT_NOTICE_SEND,
        admin_walls.AUDIT_NOTICE_WITHDRAW,
    ]
    status, empty = _send(host, "POST", "/admin/notice/check", {"text": " ", "until": clock})
    # 빈 글은 고칠 수 있는 거절 — 200 + refused(쓰지 않음, 본디 상태 422 는 refused.status).
    assert status == 200
    assert empty["data"]["saved"] is False
    assert empty["data"]["refused"]["status"] == 422
    assert empty["data"]["refused"]["message"] == empty["data"]["message"] != ""
    assert notice_board.current() is None


def test_a_refused_notice_send_is_200_refused_but_an_unreadable_end_stays_422(host: Any) -> None:
    """팝업 「보내기」 의 글 거부도 고칠 수 있는 거절(200 + refused)이고, 읽지 못한 끝
    시각(요청 꼴)은 422 그대로다 — 지금 화면은 둘째 경우를 만들 수 없다(시각 칸 위젯)."""
    notice_board.reset()
    until = notice_board.default_until().isoformat()
    blank_body = {"text": " ", "until": until, "expected": ""}
    status, blank = _send(host, "POST", "/admin/notice", blank_body)
    assert status == 200
    assert blank["data"]["saved"] is False and blank["data"]["refused"]["status"] == 422
    broken_body = {"text": "DEMO", "until": "x", "expected": ""}
    status, broken = _send(host, "POST", "/admin/notice", broken_body)
    assert status == 422 and broken["message"] == "끝 시각을 읽지 못했습니다"
    assert notice_board.current() is None


class _Clock:
    """`notice_board.now_kst` 자리 — 시험이 한국 시각을 손으로 옮긴다(묶음 · 확인 · 보냄이 같은
    시계 — 지금 test_notice_admin 의 _Clock 과 같은 꼴)."""

    def __init__(self, hour: int, minute: int = 0) -> None:
        from datetime import datetime

        self.moment = datetime(2026, 11, 17, hour, minute, tzinfo=KST)

    def __call__(self) -> Any:
        return self.moment

    def at(self, hour: int, minute: int = 0) -> None:
        self.moment = self.moment.replace(hour=hour, minute=minute)


def _notice_view(app: Any) -> dict[str, Any]:
    _status, body = _get(app, "/views/admin-area")
    notice: dict[str, Any] = body["data"]["blocks"]["admin_area/notice"]
    return notice


def test_an_untouched_default_end_that_has_passed_moves_to_a_new_default_on_check(
    host: Any, monkeypatch: pytest.MonkeyPatch, audit_lines: list[tuple[str, dict[str, Any]]]
) -> None:
    """지금 test_notice_admin 「손대지 않은 기본값이 지났으면 보내기에서 새 기본값」 과 같은 장면 —
    10:00 에 연 묶음의 기본값 11:00(심은 끝)을 14:00 에 그대로 보내면 서버가 지금 기준 새 기본값
    15:00 으로 보고 칸도 그 값으로 옮기게 돌려준다(그대로 두면 「내일 11:00」)."""
    notice_board.reset()
    clock = _Clock(10)
    monkeypatch.setattr(notice_board, "now_kst", clock)
    seeded = _notice_view(host)
    assert seeded["default_until"] == "11:00"
    assert seeded["default_seed"] == clock.moment.replace(hour=11).isoformat()
    assert seeded["now"] == clock.moment.isoformat()
    clock.at(14)

    body = {"text": "점검 공지", "until": "11:00", "seed": seeded["default_seed"]}
    status, checked = _send(host, "POST", "/admin/notice/check", body)

    assert status == 200, checked
    held = checked["data"]
    assert held["renewed"] == {"until": "15:00", "seed": clock.moment.replace(hour=15).isoformat()}
    assert held["until"] == clock.moment.replace(hour=15).isoformat()
    assert held["confirm"] == "끝 15:00"
    status, sent = _send(
        host,
        "POST",
        "/admin/notice",
        {"text": held["text"], "until": held["until"], "expected": held["expected"]},
    )
    assert status == 200 and sent["data"]["saved"] is True
    standing = notice_board.current()
    assert standing is not None and standing.until - clock.moment == timedelta(hours=1)
    notice_board.reset()


def test_a_chosen_end_is_kept_even_when_it_has_passed(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """사람이 고른 시각(심은 시각과 다름)은 지났어도 그대로라 「내일 그 시각」 이다 — 확인 줄이
    다음 날을 말하고 칸을 옮기지 않는다(지금 같은 시험의 둘째 반쪽)."""
    notice_board.reset()
    clock = _Clock(14)
    monkeypatch.setattr(notice_board, "now_kst", clock)
    seeded = _notice_view(host)
    assert seeded["default_until"] == "15:00"
    clock.at(14, 20)

    body = {"text": "내일 낮까지", "until": "12:30", "seed": seeded["default_seed"]}
    status, checked = _send(host, "POST", "/admin/notice/check", body)

    assert status == 200, checked
    assert checked["data"]["renewed"] is None
    assert checked["data"]["confirm"] == "끝 내일 12:30"


def test_after_a_send_the_end_goes_back_to_a_fresh_default(
    host: Any, monkeypatch: pytest.MonkeyPatch, audit_lines: list[tuple[str, dict[str, Any]]]
) -> None:
    """보낸 뒤 칸은 **그때의** 새 기본값이다 — 사람이 고른 16:30 도, 탭을 연 때의 기본값도 아니다
    (지금 「보낸 뒤 첫 앱 전체 회차」 와 같은 값)."""
    notice_board.reset()
    clock = _Clock(14)
    monkeypatch.setattr(notice_board, "now_kst", clock)
    seeded = _notice_view(host)
    body = {"text": "16시 반까지 공지", "until": "16:30", "seed": seeded["default_seed"]}
    _status, checked = _send(host, "POST", "/admin/notice/check", body)
    held = checked["data"]
    clock.at(14, 5)

    status, sent = _send(
        host,
        "POST",
        "/admin/notice",
        {"text": held["text"], "until": held["until"], "expected": held["expected"]},
    )

    assert status == 200 and sent["data"]["saved"] is True
    standing = notice_board.current()
    assert standing is not None and standing.until == clock.moment.replace(hour=16, minute=30)
    fresh = notice_board.default_until(clock.moment)
    assert sent["data"]["fresh"] == {"until": "15:10", "seed": fresh.isoformat()}
    notice_board.reset()


def test_a_refused_blank_notice_still_moves_a_passed_default(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """빈 글 거부(200 + refused)에도 지난 기본값은 새 기본값으로 간다 — 지금 콜백은 글을 보기 전에
    칸을 다시 심는다(`_open_confirm`). 거절 봉투가 그 값을 싣는다."""
    notice_board.reset()
    clock = _Clock(10)
    monkeypatch.setattr(notice_board, "now_kst", clock)
    seeded = _notice_view(host)
    clock.at(14)

    body = {"text": " ", "until": "11:00", "seed": seeded["default_seed"]}
    status, refused = _send(host, "POST", "/admin/notice/check", body)

    assert status == 200
    assert refused["data"]["saved"] is False
    assert refused["data"]["refused"]["status"] == 422
    assert refused["data"]["renewed"] == {
        "until": "15:00",
        "seed": clock.moment.replace(hour=15).isoformat(),
    }


def test_the_stale_seed_rule_matches_the_screen_component() -> None:
    """`admin_walls.stale_seed` 는 지금 `notice_admin.stale_seed` 와 같은 판정이다."""
    from datetime import datetime

    from capa_simulation.components import notice_admin

    moment = datetime(2026, 11, 17, 14, tzinfo=KST)
    seed = moment.replace(hour=11).isoformat()
    naive = moment.replace(hour=11, tzinfo=None).isoformat()
    cases = [
        (time(11, 0), seed),
        (time(12, 30), seed),
        (time(11, 0), moment.replace(hour=15).isoformat()),
        (time(11, 0), naive),
        (time(11, 0), "x"),
        (time(11, 0), None),
        ("11:00", seed),
        (time(14, 0), moment.isoformat()),
    ]
    for chosen, seeded in cases:
        assert admin_walls.stale_seed(chosen, seeded, moment) == notice_admin.stale_seed(
            chosen, seeded, moment
        ), (chosen, seeded)


@pytest.mark.parametrize(
    ("target", "method", "body", "event"),
    [
        ("/admin/sync/upload", "POST", {}, admin_walls.AUDIT_SYNC_PUSH),
        ("/admin/bdq-login", "PUT", {"account": "a", "password": "b"}, admin_walls.AUDIT_BDQ_SET),
        ("/admin/bdq-login", "DELETE", {}, admin_walls.AUDIT_BDQ_DELETE),
        ("/admin/bdq-login/token", "PUT", {"token": "x" * 64}, admin_walls.AUDIT_TOKEN_SET),
    ],
)
def test_developer_writes_refuse_without_a_verified_developer(
    host: Any,
    monkeypatch: pytest.MonkeyPatch,
    audit_lines: list[tuple[str, dict[str, Any]]],
    target: str,
    method: str,
    body: dict[str, Any],
    event: str,
) -> None:
    from capa_simulation import object_sync_worker
    from capa_simulation.io import bdq_login, bdq_token

    def boom(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("벽 뒤 함수가 불렸다")

    monkeypatch.setattr(bdq_login, "login_from_form", boom)
    monkeypatch.setattr(bdq_login, "forget_login", boom)
    monkeypatch.setattr(bdq_token, "install_token", boom)
    monkeypatch.setattr(object_sync_worker, "running_worker", boom)
    status, refused = _send(host, method, target, body)
    assert status == 403 and refused["error"] == "not_admin"
    assert audit_lines == [(event, {"out": "denied", "det": {"result": "not_admin"}})]


# --------------------------------------------------------------------------- 글 묶음
def test_texts_match_the_screen_components() -> None:
    from datetime import datetime, timedelta

    from capa_simulation.components import notice_admin

    assert admin_walls.NOTICE_NOT_ADMIN == notice_admin.NOT_ADMIN_MESSAGE
    assert admin_walls.NOTICE_SENT == notice_admin.SENT_MESSAGE
    assert admin_walls.NOTICE_WITHDRAWN == notice_admin.WITHDRAWN_MESSAGE
    assert admin_walls.NOTICE_CHANGED == notice_admin.CHANGED_MESSAGE
    assert admin_walls.NOTICE_ENDED == notice_admin.ENDED_MESSAGE
    assert admin_walls.NOTICE_GONE == notice_admin.GONE_MESSAGE
    assert admin_walls.NOTICE_ALREADY_GONE == notice_admin.ALREADY_GONE_MESSAGE
    assert admin_walls.AUDIT_NOTICE_SEND == notice_admin.AUDIT_SEND
    assert admin_walls.AUDIT_NOTICE_WITHDRAW == notice_admin.AUDIT_WITHDRAW
    now = notice_board.now_kst()
    for until in (now + timedelta(hours=1), now + timedelta(hours=20)):
        for replaces in (True, False):
            assert admin_walls.confirm_line(
                until, replaces=replaces, now=now
            ) == notice_admin.confirm_line(until, replaces=replaces, now=now)
    assert isinstance(now, datetime)
    from capa_simulation.components import (
        bdq_login_admin,
        bdq_token_admin,
        display_order_management,
        object_sync_status,
    )

    assert admin_walls.AUDIT_BDQ_SET == bdq_login_admin.AUDIT_SET
    assert admin_walls.AUDIT_BDQ_DELETE == bdq_login_admin.AUDIT_DELETE
    assert bdq_token_admin.NOT_ADMIN_MESSAGE and object_sync_status.NOT_ADMIN_MESSAGE
    assert admin_area.screen_paste_opening() in _source(display_order_management)
    assert admin_area.SOURCE_QUALITY_ALL_GOOD.format(n="{len(table):,}") in _source_text(
        "source_quality"
    )


def _source(module: Any) -> str:
    import inspect

    return inspect.getsource(module)


def _source_text(name: str) -> str:
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "src" / "capa_simulation" / "components"
    return (root / f"{name}.py").read_text(encoding="utf-8")


# --------------------------------------------------------------------------- 붙여넣기 · 풀린 쓰기
def test_process_rename_paste_replaces_the_whole_profile_once_confirmed(host: Any) -> None:
    from capa_simulation.persistence.cache import load_global_process_rename

    database = str(settings.DUCKDB_PATH.resolve())
    before = load_global_process_rename(database)
    text = "공정\t표시명\nDEMO-PASTE-공정\tDEMO 붙임\n"
    status, refused = _send(host, "POST", "/admin/process-rename/paste", {"text": text})
    assert status == 200 and refused["data"]["refused"]["code"] == "unconfirmed"
    assert refused["data"]["saved"] is False
    status, saved = _send(
        host, "POST", "/admin/process-rename/paste", {"text": text, "confirmed": True}
    )
    assert status == 200 and saved["data"]["saved"] is True, saved
    after = load_global_process_rename(database)
    assert after.version == before.version + 1
    assert after.rules["공정"].tolist() == ["DEMO-PASTE-공정"]
    status, same = _send(
        host, "POST", "/admin/process-rename/paste", {"text": text, "confirmed": True}
    )
    assert status == 200 and same["data"]["saved"] is False


def test_display_order_paste_replaces_the_whole_profile_once_confirmed(host: Any) -> None:
    from capa_simulation.persistence.cache import load_global_display_order

    database = str(settings.DUCKDB_PATH.resolve())
    csv_text = http(host, "GET", V + "/admin/display-order.csv").body.decode("utf-8-sig")
    tsv = "\n".join(line.replace(",", "\t") for line in csv_text.splitlines())
    status, refused = _send(host, "POST", "/admin/display-order/paste", {"text": tsv})
    assert status == 200 and refused["data"]["refused"]["code"] == "unconfirmed"
    before = load_global_display_order(database).version
    status, same = _send(
        host, "POST", "/admin/display-order/paste", {"text": tsv, "confirmed": True}
    )
    assert status == 200 and same["data"]["saved"] is False, same
    lines = tsv.splitlines()
    status, saved = _send(
        host,
        "POST",
        "/admin/display-order/paste",
        {"text": "\n".join(lines[:-1]), "confirmed": True},
    )
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert load_global_display_order(database).version == before + 1


def test_unlocked_route_exception_and_extra_process_writes_reach_the_store(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(admin_area, "production_lock_reason", lambda: None)
    _status, body = _get(host, "/views/admin-area")
    route = body["data"]["blocks"]["admin_area/route_exceptions"]
    formula = route["formulas"][0]
    pick = formula["options"][0]["value"]
    status, saved = _send(
        host,
        "POST",
        "/admin/route-exceptions",
        {"expected_seq": route["seq"], "picks": {formula["id"]: [pick]}},
    )
    assert status == 200 and saved["data"]["saved"] is True, saved
    status, moved = _send(
        host,
        "POST",
        "/admin/route-exceptions",
        {"expected_seq": route["seq"], "picks": {formula["id"]: []}},
    )
    assert status == 409 and moved["error"] == "moved"
    extra = body["data"]["blocks"]["admin_area/extra_process"]
    status, toggled = _send(
        host, "POST", "/admin/extra-process/off", {"expected_seq": extra["seq"]}
    )
    # 판이 없는 저장소 — 끌 판이 없어 저장소가 거절한다(지금 화면은 단추가 잠김).
    assert status in (200, 409), toggled


def test_the_repository_gate_still_refuses_when_the_screen_lock_is_passed(
    host: Any, viewer: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(admin_area, "_locked", lambda: False)
    _status, rows = 0, [["DEMO-GATE", "막힘"]]
    status, refused = _send(
        host, "PUT", "/admin/process-rename", {"rows": rows, "expected_version": 999}
    )
    assert status == 403 and refused["error"] == "grade_denied", refused
    assert not refused["message"].startswith("(") and refused["message"].endswith("수 있습니다")


def test_a_tab_read_failure_carries_ad07_for_that_tab_only(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """라인 그룹을 못 읽으면 그 탭 표지(AD-07 — 「데이터 Error」 마크 + 「라인 그룹」 탭으로 가는
    알림)만 실리고 다른
    탭 덩이 · 공지는 그대로다(지금 test_a_process_group_read_failure_marks_only_the_opened_tab)."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.persistence import cache

    def broken(_path: str) -> Any:
        raise OSError("DEMO 라인 그룹 읽기 실패")

    monkeypatch.setattr(cache, "load_global_process_group", broken)
    status, body = _get(host, "/views/admin-area")
    assert status == 200, body
    blocks = body["data"]["blocks"]
    failures = blocks["admin_area/tab_errors"]
    assert list(failures) == ["라인 그룹"]
    failure = failures["라인 그룹"]
    assert (failure["code"], failure["mark"], failure["next"]) == ("AD-07", MARK_LABEL, MARK_NEXT)
    assert failure["note"]["code"] == "AD-07" and failure["note"]["tab"] == "라인 그룹"
    assert "admin_area/process_group.heading" not in blocks
    assert "admin_area/process_rename" in blocks or any(
        name.startswith("admin_area/process_rename") for name in blocks
    )
    assert "admin_area/notice" in blocks or any("notice" in name for name in blocks)


def test_a_database_that_cannot_open_marks_every_database_tab(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DB 를 못 열면(지금 화면 get_scenario_repository 실패) DB 를 쓰는 탭 여섯 모두 같은 글의 표지
    — 공지 탭은 선다
    (지금 test_the_process_group_tab_carries_the_mark_when_the_database_cannot_open · 부하 예외 같은
    시험)."""
    import duckdb

    from capa_simulation.api import admin_area
    from capa_simulation.persistence import cache

    def broken(_path: str) -> Any:
        raise duckdb.IOException("IO Error: Cannot open database: it is a directory")

    monkeypatch.setattr(cache, "get_scenario_repository", broken)
    status, body = _get(host, "/views/admin-area")
    assert status == 200, body
    blocks = body["data"]["blocks"]
    failures = blocks["admin_area/tab_errors"]
    assert set(failures) == set(admin_area.TAB_FAILURES)
    assert all(item["code"] == "AD-07" for item in failures.values())
    assert failures["부하 예외"]["note"]["tab"] == "부하 예외"
    assert any("notice" in name for name in blocks)
    assert blocks["admin_area/tabs"]["items"]


# --------------------------------------------------------------------------- 잠김 판 꼴
def _admin_css_rule(selector: str) -> str:
    import re
    from pathlib import Path

    css = Path(__file__).resolve().parents[1] / "frontend/src/screens/admin_area/admin.css"
    text = re.sub(r"/\*.*?\*/", "", css.read_text(encoding="utf-8"), flags=re.S)
    for head, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        if head.strip() == selector:
            return " ".join(body.split())
    return ""


def test_the_locked_panel_is_the_wide_streamlit_warning_with_its_page_link() -> None:
    """잠김 판(「이 등급으로 보기」 · 개발자 아님)은 지금 st.warning(icon=:material/lock:) +
    st.page_link 와 같은 계산값이다 — 상자는 본문 폭 그대로(작은 알약이 아님 · 두 앱 잰 값
    945px), 글 md 14px/21px · 자물쇠 1.25rem · 아이콘 곁 0.5rem · 안 여백 14px(아래 16px), 링크는
    상자 아래 0.75rem · 높이 1.75rem(worklog w9-p-admin-scen/out/lock-*.json)."""
    assert "justify-items" not in _admin_css_rule(".adm-locked")
    assert "gap: 0.75rem" in _admin_css_rule(".adm-locked")
    notice = _admin_css_rule(".adm-locked > .adm-notice")
    for part in ("padding: 14px 14px 16px", "font-size: var(--st-font-sizes-md)", "gap: 0.5rem"):
        assert part in notice, part
    assert "font-size: 1.25rem" in _admin_css_rule(".adm-locked > .adm-notice > .capa-icon")
    link = _admin_css_rule(".adm-locked > .adm-page-link")
    for part in ("justify-self: start", "padding: 0 0.5rem", "line-height: 1.75rem"):
        assert part in link, part


def test_the_heading_captions_are_plain_text_of_the_current_markdown() -> None:
    """제목 줄 캡션(공용 버전 · 출처 · 저장시각)은 지금 마크다운 캡션이 그리는 글자 그대로의
    평문이다 — 출처를 막은 역슬래시(`literal_markdown`)가 새 화면에 글자로 보이지 않는다(9차
    장면: 출처 「검사 전 저장본(합성 장면)」 이 「저장본\\(합성 장면\\)」 로 보였다)."""
    from datetime import datetime
    from types import SimpleNamespace

    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.profile_caption import profile_version_caption

    every = "".join(chr(code) for code in range(33, 127))
    assert admin_area.caption_text(literal_markdown(every)) == every
    profile = SimpleNamespace(
        version=2, source="검사 전 저장본(합성 장면)", updated_at=datetime(2026, 12, 4, 15, 56)
    )
    caption = admin_area.caption_text(profile_version_caption(profile, empty="-"))
    assert caption == "공용 버전 v2 · 검사 전 저장본(합성 장면) · 2026-12-04 15:56"


def test_the_short_version_caption_drops_the_source_and_the_year() -> None:
    """좁은 작업 면의 짧은 판 글(보드 답 MB-ADMIN ③) — 출처(사람이 적은 메모일 수 있음)와 해를 뺀
    `공용 버전 v<판> · MM-DD HH:MM`. 저장한 적 없는 판은 None(화면이 넓은 꼴 글을 쓴다)."""
    from datetime import datetime
    from types import SimpleNamespace

    saved = SimpleNamespace(
        version=4, source="웹 직접 편집", updated_at=datetime(2026, 12, 2, 17, 58)
    )
    assert admin_area.short_version_caption(saved) == "공용 버전 v4 · 12-02 17:58"
    unstamped = SimpleNamespace(version=3, source="DEMO 메모", updated_at=None)
    assert admin_area.short_version_caption(unstamped) == "공용 버전 v3"
    never = SimpleNamespace(version=0, source="", updated_at=None)
    assert admin_area.short_version_caption(never) is None


def test_the_process_rename_heading_carries_the_short_caption_of_the_saved_version(
    host: Any, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """MB-ADMIN ③ 서버 계약 — Proc Rename 머리 덩이의 `short` 는 저장한 판이면 출처 · 해를 뺀
    `공용 버전 v<판> · MM-DD HH:MM`(넓은 꼴 caption 은 출처를 그대로 싣는다), 저장한 적 없는
    판(v0)이면 None 이라 화면이 넓은 꼴 글을 쓴다."""
    from capa_simulation.persistence.cache import (
        get_scenario_repository,
        load_global_process_rename,
    )

    heading = "admin_area/process_rename.heading"
    fresh = str((tmp_path_factory.mktemp("shortdb") / "capa_simulation.duckdb").resolve())
    get_scenario_repository(fresh)
    never = admin_area.process_rename_blocks(fresh, [])[heading]
    assert never["version"] == 0 and never["short"] is None

    _status, body = _get(host, "/views/admin-area")
    blocks = body["data"]["blocks"]
    rows = [*blocks["admin_area/process_rename.table"]["rows"], ["DEMO-SHORT-공정", "DEMO 짧은 글"]]
    note = "DEMO 짧은 판 글 메모"
    status, saved = _send(
        host,
        "PUT",
        "/admin/process-rename",
        {"rows": rows, "note": note, "expected_version": blocks[heading]["version"]},
    )
    assert status == 200 and saved["data"]["saved"] is True
    profile = load_global_process_rename(str(settings.DUCKDB_PATH.resolve()))
    _status, body = _get(host, "/views/admin-area")
    shown = body["data"]["blocks"][heading]
    assert shown["version"] == profile.version > 0
    updated = profile.updated_at
    assert updated is not None
    assert shown["short"] == f"공용 버전 v{profile.version} · {updated:%m-%d %H:%M}"
    assert note in shown["caption"] and note not in shown["short"]
    assert str(updated.year) in shown["caption"]
    assert str(updated.year) not in shown["short"]
