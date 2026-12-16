# Purpose: 새 서버 Admin 「접속 명단」 창구가 개발자에게만 명단을 보이고 넣기 · 빼기 · 등급 바꾸기 ·
# 다시 읽기를 지금 저장 함수 · 저장 판 · 알림 글 그대로 다루고, 파일이 사라진 동안만 기억한 명단으로
# 파일을 다시 만드는지 본다.

"""새 서버 「접속 명단」(`api.admin_access` — 장부 E1).

저장소는 가짜 버킷(`grade_support.FakeBucket`)에 올린 합성 명단 · 등급 파일(`demo.*`)이고, 모든
시험이 운영 + 통합인증 켜짐 + S3 명단 켜짐 판정을 거친다(`grade_support.operational_grades` 가
단언). 이 시험 빌드는 통합인증 켜짐 설정으로 뜨지 않으므로 꺼짐으로 띄운 뒤 설정을 바꾸고 문지기가
넘길 신원 자리(`identity_gate.gate_identity`)를 바꿔 끼운다.

- 보임: S3 명단이 켜진 서버의 실제 개발자에게만(개발 PC 는 `visible` 거짓, 개발자 아닌 사람은
  Admin 잠금 403).
- 저장은 지금 저장 판(`access_list_plan.plan_changes`)과 저장 함수 차례(`access_list_admin.
  _write_plan`)다 — 문제가 하나라도 있으면 아무것도 쓰지 않고 200 + `refused`, 자기 줄 · 환경변수
  개발자 · 그 사이 바뀐 줄은 문제다. 알림 글에는 개수와 까닭만 싣는다(계정 없음).
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from typing import Any

import pytest
from asgi_driver import http
from grade_support import (
    ADDED_AT,
    DEMO_DEVELOPER,
    DEMO_EDITOR,
    DEMO_MANAGER,
    DEMO_VIEWER,
    FakeBucket,
    current_world,
    operational_grades,
)

from capa_simulation import settings
from capa_simulation.api import admin_access, admin_area, calc_entry, identity_gate
from capa_simulation.api.host import create_host
from capa_simulation.auth import access_store, grade_store, grades, request_context, runtime
from capa_simulation.auth.access import AccessSource, GradeSource, ListDocument
from capa_simulation.auth.identity import Identity
from capa_simulation.components import access_list_admin as screen
from capa_simulation.components import access_list_grid as grid
from capa_simulation.components.sso_status import access_problem_text
from capa_simulation.io import s3_small
from capa_simulation.services import access_list_plan as plan

V = "/api/v1"
NEWCOMER = "demo.newcomer"


def _identity(loginid: str) -> Identity:
    now = int(time.time())
    return Identity(
        loginid=loginid,
        name=None,
        dept=None,
        iat=now - 10,
        exp=now + 3_600,
        jti="jti-demo",
        sid="sid-demo",
        auth_time=now - 10,
    )


@pytest.fixture(autouse=True)
def _judges() -> Iterator[None]:
    runtime.reset()
    request_context.install_api_judge()
    yield
    runtime.reset()
    request_context.install_api_judge()


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("accessdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    built = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield built
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _signed_in(monkeypatch: pytest.MonkeyPatch, loginid: str = DEMO_DEVELOPER) -> FakeBucket:
    """운영 + 켜짐 + S3 명단(가짜 버킷) · 새 서버 판정기 · 그 계정의 문지기 신원."""
    operational_grades(monkeypatch)
    request_context.install_api_judge()
    monkeypatch.setattr(identity_gate, "gate_identity", lambda scope: _identity(loginid))
    world = current_world()
    assert world is not None
    return world.bucket


def _get(app: Any) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", V + "/admin/access-list", headers={"x-capa-tab": "tab-access"})
    return response.status, json.loads(response.body)


def _section(app: Any) -> dict[str, Any]:
    status, body = _get(app)
    assert status == 200, body
    section: dict[str, Any] = body["data"]["blocks"][admin_access.ACCESS_BLOCK]
    return section


def _send(app: Any, method: str, target: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        method,
        V + target,
        headers={"content-type": "application/json", "x-capa-tab": "tab-access"},
        body=json.dumps(body).encode("utf-8"),
    )
    return response.status, json.loads(response.body)


def _origins(section: dict[str, Any], *keys: str) -> dict[str, list[str]]:
    table = dict(zip(section["keys"], section["origins"], strict=True))
    return {key: table[key] for key in keys}


def _cfg() -> Any:
    return runtime.config()


# --------------------------------------------------------------------------- 보임
def test_off_the_access_list_server_nothing_stands(host: Any) -> None:
    assert _section(host) == {"visible": False}


def test_below_developer_the_read_is_the_admin_lock(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _signed_in(monkeypatch, DEMO_MANAGER)

    status, body = _get(host)

    assert status == 403 and body["error"] == "admin_locked"
    assert DEMO_VIEWER not in json.dumps(body, ensure_ascii=False)


def test_the_developer_sees_the_list_with_its_locks_and_caption(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _signed_in(monkeypatch)
    cfg = _cfg()

    section = _section(host)

    assert section["visible"] and section["read"] and section["title"] == screen.EXPANDER_LABEL
    assert section["keys"] == [DEMO_DEVELOPER, DEMO_EDITOR, DEMO_MANAGER, DEMO_VIEWER]
    assert [row[5] for row in section["rows"]] == ["개발자", "실무자", "관리자", "열람"]
    assert [row[4] for row in section["rows"]] == [grid.VIA_ADMIN_LABEL] * 4
    assert section["rows"][1][1:3] == ["DEMO 이대리", "DEMO 팀"]
    assert section["rows"][0][3] == grid.date_text(ADDED_AT)
    # 나 자신(환경변수 개발자이기도 함)은 자기 줄 까닭이 이긴다.
    assert section["locked"] == {DEMO_DEVELOPER: grid.SELF_WHY}
    assert section["origins"][2] == [grades.MANAGER, ADDED_AT]
    assert section["caption"] == screen.list_caption(
        1, 4, runtime.current_access(cfg).admin_count, 1, unread=False
    )
    assert section["columns"][-1] == admin_access.REMOVE_COLUMN
    assert section["grade_options"] == ["열람", "실무자", "관리자", "개발자"]
    assert section["recent_empty"] == "없음" and section["recent_table"] is None
    assert section["save_help"] == screen.SAVE_HELP


def test_the_list_carries_the_one_table_shape_of_the_grid(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """표 하나의 꼴은 지금 `access_list_grid` 값 그대로 — 분류 칸 · 새 줄 수 · 줄 규칙 까닭 ·
    계정 꼴 · 글자 수 · 못 읽은 칸 글 · 「고칠 칸 n개」 · 저장 판 머리 글."""
    _signed_in(monkeypatch)

    section = _section(host)

    assert section["key_column"] == grid.KEY_COLUMN
    assert section["fresh_rows"] == grid.FRESH_ROWS
    assert section["listed_why"] == grid.LISTED_WHY and section["fresh_why"] == grid.FRESH_WHY
    assert section["listed_locked"] == list(grid.RULE_KINDS[grid.LISTED].cols)
    assert section["fresh_locked"] == list(grid.RULE_KINDS[grid.FRESH].cols)
    assert section["formats"][plan.ACCOUNT_COLUMN] == {
        "pattern": grid.ACCOUNT_PATTERN,
        "max_length": 64,
    }
    assert set(section["formats"]) == {plan.ACCOUNT_COLUMN, plan.NAME_COLUMN, plan.DEPT_COLUMN}
    assert section["grid_texts"]["errors"]["pattern"] == grid.ACCOUNT_PATTERN_ERROR
    assert section["grid_texts"]["changesButton"] == grid.CHANGES_BUTTON
    assert section["errors_text"].format(n=3) == "고칠 칸 3개"
    assert section["problems_lead"] == screen.PROBLEMS_LEAD


def test_another_developer_sees_the_environment_lock_on_the_first_row(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _signed_in(monkeypatch)
    cfg = _cfg()
    grade_store.change_grades(cfg, _identity(DEMO_DEVELOPER), {DEMO_MANAGER: grades.DEVELOPER})
    monkeypatch.setattr(identity_gate, "gate_identity", lambda scope: _identity(DEMO_MANAGER))

    section = _section(host)

    assert section["locked"] == {DEMO_DEVELOPER: grid.ENV_WHY, DEMO_MANAGER: grid.SELF_WHY}


# --------------------------------------------------------------------------- 저장
def test_one_save_removes_regrades_and_adds_in_the_narrowing_order(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    section = _section(host)

    status, body = _send(
        host,
        "PUT",
        "/admin/access-list",
        {
            "grades": {DEMO_VIEWER: "관리자"},
            "removed": [DEMO_EDITOR],
            "added": [{"account": NEWCOMER, "name": "DEMO 새사람", "dept": "DEMO 팀", "grade": ""}],
            "origins": _origins(section, DEMO_VIEWER, DEMO_EDITOR),
        },
    )

    assert status == 200, body
    data = body["data"]
    assert data["saved"] is True and data["level"] == "success"
    revision = access_store.parse_document(bucket.objects[cfg.access_object_key][0]).revision
    assert data["message"] == (
        f"접속 명단을 저장했습니다 — 뺌 1명 · 등급 1명 · 넣음 1명 · 버전 {revision}"
    )
    assert "demo." not in data["message"], "알림 글에는 개수만"
    assert sorted(data["done"]) == sorted(["+1", DEMO_EDITOR, DEMO_VIEWER])
    assert grade_store.grade_of(cfg, DEMO_VIEWER) == grades.MANAGER
    assert grade_store.grade_of(cfg, NEWCOMER) == grades.EDITOR, "빈 등급의 새 사람은 실무자"
    assert not runtime.current_access(cfg).allows(DEMO_EDITOR)
    after = _section(host)
    assert NEWCOMER in after["keys"] and DEMO_EDITOR not in after["keys"]
    recent = after["recent_table"]["rows"]
    assert sorted(row[2] for row in recent) == sorted([grid.VIA_ADMIN_LABEL, "뺌"])


def test_problems_write_nothing_and_come_back_as_a_fixable_refusal(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    section = _section(host)
    writes = bucket.counter

    status, body = _send(
        host,
        "PUT",
        "/admin/access-list",
        {
            "grades": {DEMO_DEVELOPER: "열람", DEMO_VIEWER: "관리자"},
            "removed": [],
            "added": [
                {"account": "loginid", "grade": "열람"},
                {"account": "!!", "grade": "열람"},
                {"account": DEMO_MANAGER, "grade": "열람"},
                {"account": "", "name": "DEMO 이름만"},
            ],
            "origins": _origins(section, DEMO_DEVELOPER, DEMO_VIEWER),
        },
    )

    assert status == 200, body
    data = body["data"]
    assert data["saved"] is False and data["refused"]["status"] == 422
    message = data["message"]
    assert message.startswith(screen.PROBLEMS_LEAD)
    for part in (
        "계정이 빈 새 줄 1개",
        "계정 꼴이 아닌 새 줄 1개",
        "머리 글(loginid · 계정)이 든 새 줄 1개",
        "이미 명단에 있거나 겹치는 계정 1개",
        "바꾸거나 지울 수 없는 줄 1개",
    ):
        assert part in message, part
    assert bucket.counter == writes, "문제가 하나라도 있으면 아무것도 쓰지 않는다"
    assert grade_store.grade_of(_cfg(), DEMO_VIEWER) == grades.VIEWER


def test_a_row_changed_since_the_edit_began_is_a_stale_problem(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    writes = bucket.counter

    status, body = _send(
        host,
        "PUT",
        "/admin/access-list",
        {
            "grades": {DEMO_VIEWER: "관리자"},
            "origins": {DEMO_VIEWER: [grades.EDITOR, ADDED_AT]},
        },
    )

    assert status == 200 and "그 사이 바뀐 줄 1개" in body["data"]["message"]
    assert bucket.counter == writes


def test_nothing_sent_is_nothing_changed(host: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _signed_in(monkeypatch)

    status, body = _send(host, "PUT", "/admin/access-list", {"grades": {}, "removed": []})

    assert status == 200
    assert body["data"] == {
        "saved": False,
        "level": "info",
        "message": screen.NOTHING_CHANGED,
        "done": [],
    }


def test_a_failed_list_write_says_it_and_keeps_the_list(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    # 답을 받은 거절(인증 거절) — 「그대로」 라고 쓸 수 있는 실패(답을 못 받은 PUT 은
    # 「알 수 없음」).
    bucket.fail_kind = s3_small.KIND_AUTH
    bucket.fail("put", cfg.access_object_key)
    section = _section(host)

    status, body = _send(
        host,
        "PUT",
        "/admin/access-list",
        {"removed": [DEMO_VIEWER], "origins": _origins(section, DEMO_VIEWER)},
    )

    assert status == 200
    data = body["data"]
    assert data["saved"] is False and data["level"] == "error" and data["done"] == []
    assert data["message"].startswith("S3 에 저장하지 못했습니다 — ")
    assert data["message"].endswith("명단은 그대로입니다")
    assert runtime.current_access(cfg).allows(DEMO_VIEWER)


def test_the_store_error_code_in_the_write_and_reread_messages_is_plain_text(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """저장 · 다시 읽기 실패 글은 화면이 평문 알림으로 낸다 — 저장소 오류 코드의 구두점이 막음
    역슬래시 없이 그대로다(지금 `flash` 가 `alerts.plain_text` 로 풀어 낸 글과 같다)."""
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    bucket.fail_kind, bucket.fail_code = s3_small.KIND_AUTH, "Access_Denied.Key-1"
    bucket.fail("put", cfg.access_object_key)
    section = _section(host)

    _, body = _send(
        host,
        "PUT",
        "/admin/access-list",
        {"removed": [DEMO_VIEWER], "origins": _origins(section, DEMO_VIEWER)},
    )
    saved = body["data"]["message"]
    bucket.fail("get", cfg.access_object_key)
    _, body = _send(host, "POST", "/admin/access-list/reread", {})
    reread = body["data"]["message"]

    for message in (saved, reread):
        assert "Access_Denied.Key-1" in message and "\\" not in message, message


def test_below_developer_a_direct_write_is_refused_by_the_store_wall(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Admin 잠금을 지나도(바꿔 끼움) 창구가 실제 개발자를 다시 보고, 저장 함수도 다시 본다."""
    bucket = _signed_in(monkeypatch, DEMO_MANAGER)
    monkeypatch.setattr(admin_area, "_locked", lambda: False)
    writes = bucket.counter

    status, body = _send(
        host, "PUT", "/admin/access-list", {"grades": {DEMO_VIEWER: "개발자"}, "origins": {}}
    )

    assert status == 403 and body["error"] == "not_admin"
    assert body["message"] == screen.NOT_ADMIN_MESSAGE
    assert bucket.counter == writes
    status, body = _send(host, "POST", "/admin/access-list/reread", {})
    assert status == 403 and body["error"] == "not_admin"


# --------------------------------------------------------------------------- 다시 읽기
def test_reread_reads_both_files_and_names_the_stale_rows(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _signed_in(monkeypatch)

    status, body = _send(
        host,
        "POST",
        "/admin/access-list/reread",
        {
            "origins": {
                DEMO_VIEWER: [grades.EDITOR, ADDED_AT],
                DEMO_MANAGER: [grades.MANAGER, ADDED_AT],
            }
        },
    )

    assert status == 200
    data = body["data"]
    assert data["stale"] == [DEMO_VIEWER]
    assert data["message"] == (
        "접속 명단을 다시 읽었습니다 — 명단 4 · 버전 1 · 그 사이 바뀐 줄 1개의 고침을 걷었습니다"
    )


def test_a_failed_reread_keeps_the_list_and_says_why(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    bucket.fail("get", cfg.access_object_key)

    status, body = _send(host, "POST", "/admin/access-list/reread", {})

    assert status == 200
    data = body["data"]
    assert data["level"] == "error"
    source = runtime.access_source()
    assert source is not None and source.problem is not None
    assert data["message"] == f"{screen.LIST_READ_FAILED} — {access_problem_text(source.problem)}"
    assert runtime.current_access(cfg).allows(DEMO_VIEWER), "메모리 한 벌은 그대로"


def test_the_section_reads_without_streamlit_session_slots(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """펼침 값은 요청 신원만 읽는다 — 지금 표의 세션 칸(`access_list_grid.CELLS`)을 쓰지 않는다."""
    _signed_in(monkeypatch)

    def boom(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("세션 칸을 읽었다")

    monkeypatch.setattr(grid, "build_table", boom)
    monkeypatch.setattr(type(grid.CELLS), "peek", boom)
    with request_context.bound(request_context.RequestIdentity(_identity(DEMO_DEVELOPER))):
        section = admin_access.access_section()

    assert section["visible"] and len(section["keys"]) == 4


# --------------------------------------------------------------------------- 파일 다시 만들기
def _gone(bucket: FakeBucket) -> None:
    """버킷에서 명단 파일이 지워진다(서버는 다음 「다시 읽기」 에서 「파일 없음」 으로 안다)."""
    del bucket.objects[_cfg().access_object_key]


def test_the_restore_stands_only_while_the_file_is_gone_and_writes_the_list_back(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    assert _section(host)["restore"] is None
    _gone(bucket)
    assert _section(host)["restore"] is None, "다시 읽기 전에는 사라진 것을 모른다"
    _, body = _send(host, "POST", "/admin/access-list/reread", {})
    assert body["data"]["level"] == "error"
    assert _section(host)["restore"] == {
        "label": admin_access.RESTORE_LABEL,
        "help": admin_access.RESTORE_HELP,
    }

    status, body = _send(host, "POST", "/admin/access-list/restore", {})

    assert status == 200, body
    assert body["data"] == {
        "saved": True,
        "level": "success",
        "message": admin_access.RESTORED_MESSAGE.format(n=4, rev=1),
    }
    assert "demo." not in body["data"]["message"], "알림 글에는 개수만"
    written = access_store.parse_document(bucket.objects[cfg.access_object_key][0])
    assert [entry.loginid for entry in written.entries] == [
        DEMO_DEVELOPER,
        DEMO_EDITOR,
        DEMO_MANAGER,
        DEMO_VIEWER,
    ]
    after = _section(host)
    assert after["restore"] is None and after["keys"] == [
        DEMO_DEVELOPER,
        DEMO_EDITOR,
        DEMO_MANAGER,
        DEMO_VIEWER,
    ]
    status, body = _send(
        host,
        "PUT",
        "/admin/access-list",
        {"removed": [DEMO_VIEWER], "origins": _origins(after, DEMO_VIEWER)},
    )
    assert body["data"]["level"] == "success", "다시 만든 파일 위에 그 사이 바뀜 없이 저장된다"


def test_a_save_refused_by_the_missing_file_names_the_restore_not_the_reread(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """파일이 없는 동안 「다시 읽기」 는 또 「파일 없음」 이다 — 사라진 것을 안 뒤의 저장 거절은
    푸는 단추를 말하고, 그대로 하면 같은 저장이 된다. 아직 모르는 동안(다시 읽기 전)은 지금 글이
    맞다."""
    bucket = _signed_in(monkeypatch)
    section = _section(host)
    body = {
        "grades": {DEMO_VIEWER: "개발자"},
        "removed": [DEMO_EDITOR],
        "origins": _origins(section, DEMO_VIEWER, DEMO_EDITOR),
    }
    _gone(bucket)

    _, early = _send(host, "PUT", "/admin/access-list", body)
    assert early["data"]["message"] == screen.CONFLICT_MESSAGE
    _send(host, "POST", "/admin/access-list/reread", {})
    status, reply = _send(host, "PUT", "/admin/access-list", body)

    assert status == 200
    assert reply["data"] == {
        "saved": False,
        "level": "error",
        "message": admin_access.GONE_MESSAGE,
        "done": [],
    }
    assert admin_access.RESTORE_LABEL in admin_access.GONE_MESSAGE
    assert "다시 읽기" not in admin_access.GONE_MESSAGE
    _send(host, "POST", "/admin/access-list/restore", {})
    _, again = _send(host, "PUT", "/admin/access-list", body)
    assert again["data"]["level"] == "success", again


def test_a_half_saved_lowering_names_the_restore_while_the_file_is_gone(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """개발자 → 아래는 등급 파일을 먼저 쓰고 명단을 쓴다 — 명단만 막힌 반쪽 저장도 같은 단추를
    말하고, 다시 만든 뒤의 같은 저장이 나머지를 마친다."""
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    raised = {"grades": {DEMO_VIEWER: "개발자"}, "origins": _origins(_section(host), DEMO_VIEWER)}
    assert _send(host, "PUT", "/admin/access-list", raised)[1]["data"]["level"] == "success"
    lowered = {"grades": {DEMO_VIEWER: "관리자"}, "origins": _origins(_section(host), DEMO_VIEWER)}
    _gone(bucket)
    _send(host, "POST", "/admin/access-list/reread", {})

    _, reply = _send(host, "PUT", "/admin/access-list", lowered)

    assert reply["data"]["level"] == "error" and reply["data"]["done"] == []
    assert reply["data"]["message"].startswith(admin_access.GONE_DOWN_MESSAGE)
    assert admin_access.RESTORE_LABEL in admin_access.GONE_DOWN_MESSAGE
    assert grade_store.grade_of(cfg, DEMO_VIEWER) == grades.DEVELOPER
    _send(host, "POST", "/admin/access-list/restore", {})
    _, again = _send(host, "PUT", "/admin/access-list", lowered)
    assert again["data"]["level"] == "success", again
    assert grade_store.grade_of(cfg, DEMO_VIEWER) == grades.MANAGER


def test_a_conflict_that_the_restore_cannot_clear_keeps_the_reread_message(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 「그 사이 바뀜」 이라도 파일이 있는데 바뀐 명단과, 명단이 사라진 동안 등급 파일에서 막힌
    저장은 다시 만들기로 풀리지 않는다 — 지금 글 그대로다."""
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    section = _section(host)
    key = cfg.access_object_key
    changed = access_store.render_document(ListDocument(revision=7))
    held = bucket.objects[key]
    bucket.put(None, key, changed)
    remove = {"removed": [DEMO_VIEWER], "origins": _origins(section, DEMO_VIEWER)}

    _, reply = _send(host, "PUT", "/admin/access-list", remove)

    assert reply["data"]["message"] == screen.CONFLICT_MESSAGE
    bucket.objects[key] = held
    _gone(bucket)
    _send(host, "POST", "/admin/access-list/reread", {})
    del bucket.objects[grade_store.object_key(cfg)]
    regrade = {"grades": {DEMO_VIEWER: "실무자"}, "origins": _origins(section, DEMO_VIEWER)}
    _, reply = _send(host, "PUT", "/admin/access-list", regrade)
    assert _section(host)["restore"] is not None
    assert reply["data"]["message"] == screen.CONFLICT_MESSAGE
    _, reply = _send(host, "PUT", "/admin/access-list", remove)
    assert reply["data"]["message"] == admin_access.GONE_MESSAGE, "앞 등급 충돌에 끌려가지 않는다"


def test_the_restore_does_not_write_the_grade_file_back(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """등급 파일도 함께 사라진 버킷 — 다시 만들기는 명단 파일만 쓴다(풍선 · Guide 가 그렇게 말한다).
    재시작 뒤 실무자는 열람이고, 등급 파일의 표지까지 지우고 「다시 읽기」 해야 등급을 다시
    정한다."""
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    _gone(bucket)
    del bucket.objects[grade_store.object_key(cfg)]
    _send(host, "POST", "/admin/access-list/reread", {})
    assert "등급 파일은 쓰지 않습니다" in _section(host)["restore"]["help"]

    _, body = _send(host, "POST", "/admin/access-list/restore", {})

    assert body["data"]["saved"] is True
    assert cfg.access_object_key in bucket.objects
    assert grade_store.object_key(cfg) not in bucket.objects
    assert grade_store.read_problem(cfg) is not None, "등급 파일 알림은 남는다"
    assert grade_store.grade_of(cfg, DEMO_EDITOR) == grades.EDITOR, "기억한 등급으로 잇는다"
    developer = _identity(DEMO_DEVELOPER)
    with pytest.raises(access_store.StoreConflictError):
        grade_store.change_grades(cfg, developer, {DEMO_VIEWER: grades.EDITOR})

    runtime.publish_access_source(AccessSource(access=cfg.access))
    runtime.publish_grade_source(GradeSource())
    access_store.read_at_start(cfg)
    grade_store.read_at_start(cfg)
    assert runtime.current_access(cfg).allows(DEMO_EDITOR), "명단은 되살아났다"
    assert grade_store.grade_of(cfg, DEMO_EDITOR) == grades.VIEWER
    with pytest.raises(grade_store.GradeUnreadError):
        grade_store.change_grades(cfg, developer, {DEMO_EDITOR: grades.EDITOR})

    del bucket.objects[grade_store.mark_key(cfg)]
    assert grade_store.reread(cfg, developer) == (None, None)
    grade_store.change_grades(cfg, developer, {DEMO_EDITOR: grades.EDITOR})
    assert grade_store.grade_of(cfg, DEMO_EDITOR) == grades.EDITOR


def test_a_file_that_is_there_is_not_overwritten_by_the_restore(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    _gone(bucket)
    _send(host, "POST", "/admin/access-list/reread", {})
    elsewhere = access_store.render_document(ListDocument(revision=7))
    bucket.put(None, cfg.access_object_key, elsewhere)
    writes = bucket.counter

    status, body = _send(host, "POST", "/admin/access-list/restore", {})

    assert status == 200
    assert body["data"] == {
        "saved": False,
        "level": "error",
        "message": admin_access.RESTORE_PRESENT_MESSAGE,
    }
    assert bucket.counter == writes and bucket.objects[cfg.access_object_key][0] == elsewhere


def test_a_failed_restore_says_it_and_keeps_the_list(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    cfg = _cfg()
    _gone(bucket)
    _send(host, "POST", "/admin/access-list/reread", {})
    bucket.fail_kind = s3_small.KIND_AUTH
    bucket.fail("put", cfg.access_object_key)

    status, body = _send(host, "POST", "/admin/access-list/restore", {})

    assert status == 200
    data = body["data"]
    assert data["saved"] is False and data["level"] == "error"
    assert data["message"].startswith("S3 에 저장하지 못했습니다 — ")
    assert data["message"].endswith("명단은 그대로입니다")
    assert runtime.current_access(cfg).allows(DEMO_VIEWER)
    assert _section(host)["restore"] is not None, "다시 누를 수 있다"


def test_without_a_list_held_from_a_file_the_restore_writes_nothing(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch)
    source = runtime.access_source()
    assert source is not None
    runtime.publish_access_source(AccessSource(access=source.access))
    writes = bucket.counter

    status, body = _send(host, "POST", "/admin/access-list/restore", {})

    assert status == 200
    assert body["data"]["message"] == admin_access.RESTORE_NOTHING_MESSAGE
    assert bucket.counter == writes


def test_below_developer_the_restore_is_refused_by_both_walls(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    bucket = _signed_in(monkeypatch, DEMO_MANAGER)
    _gone(bucket)
    writes = bucket.counter

    status, body = _send(host, "POST", "/admin/access-list/restore", {})
    assert status == 403 and body["error"] == "admin_locked"

    monkeypatch.setattr(admin_area, "_locked", lambda: False)
    status, body = _send(host, "POST", "/admin/access-list/restore", {})

    assert status == 403 and body["error"] == "not_admin"
    assert bucket.counter == writes and _cfg().access_object_key not in bucket.objects
