# Purpose: 등급 넷마다 React 전용 개선 카드 창구의 쓰기 판정이 허용 · 거절을 바르게 가르는지 본다.

"""React 전용 화면의 등급 갈래(다섯째 — `tests/test_grade_coverage.py` `LANES`).

개선 카드는 Streamlit 화면이 없어 넷 갈래(core · calc · equip · modules)가 덮지 못한다. 이 갈래는
새 서버 창구의 판정(`api/improve_gate`)과 실제 경로(`api/improve_view` — 새 서버 · 가짜 S3,
`tests/test_improve_routes.py` 의 `world`)를 등급 넷(`grade_support.operational_grades` — 운영 +
통합인증 켜짐 · 넷 계정의 등급을 단언)으로 불러 허용 · 거절을 단언한다. 이름만 `COVERED_ACTIONS`
에 적어 통과시키지 않는다 — 동작마다 등급 넷의 답이 실제로 갈린다.

React 갈래는 Streamlit 뿌리 파일이 없어 받는 자리 그물에 빈 목록을 넘긴다.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from typing import Final

import pytest
from grade_support import GRADE_ACCOUNTS, GRADE_PARAMS, assert_refusals_caught, operational_grades
from starlette.responses import JSONResponse
from test_improve_plan import _served_data_dir, drawn  # noqa: F401
from test_improve_routes import Server, mock, world  # noqa: F401

from capa_simulation import navigation, settings
from capa_simulation.api import improve_gate, write_gate
from capa_simulation.auth import grades, request_context
from capa_simulation.auth.identity import Identity
from capa_simulation.io import bucket_place, improve_store
from capa_simulation.io.s3_small import S3Target

COVERED_ACTIONS: Final = frozenset({"improve.write", "improve.manage", "improve.categories"})
# 받는 자리 그물에 넘길 뿌리 파일 — React 전용이라 없다.
ROOT_FILES: Final[tuple[str, ...]] = ()
TARGET: Final = S3Target(
    endpoint_url="https://s3.example.invalid",
    bucket="demo-bucket",
    region="us-east-1",
    access_key="DEMOACCESSKEY",
    secret_key="demo-secret-key",
)
# 동작 → 그 동작을 할 수 있는 등급.
ALLOWED: Final = {
    "improve.write": {grades.VIEWER, grades.EDITOR, grades.MANAGER, grades.DEVELOPER},
    "improve.manage": {grades.MANAGER, grades.DEVELOPER},
    "improve.categories": {grades.MANAGER, grades.DEVELOPER},
}


@pytest.fixture(autouse=True)
def _improve_on(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv(improve_store.SWITCH_ENV, raising=False)
    improve_store.reset()
    yield
    improve_store.reset()
    request_context.install_screen_source(None)


def identity(loginid: str) -> Identity:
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


def _world(monkeypatch: pytest.MonkeyPatch) -> None:
    operational_grades(monkeypatch)
    request_context.install_api_judge()


def _ready(monkeypatch: pytest.MonkeyPatch) -> None:
    """저장 자리를 ready 로(S3 는 부르지 않는다 — 판정만 본다)."""
    monkeypatch.setattr(
        bucket_place, "place", lambda: bucket_place.PlaceInfo("ready", TARGET, True)
    )


def _error(answer: JSONResponse | None) -> tuple[int, str | None]:
    assert answer is not None
    body = json.loads(bytes(answer.body))
    return answer.status_code, body.get("error")


def test_the_lane_hands_no_root_file() -> None:
    assert_refusals_caught(ROOT_FILES)


@GRADE_PARAMS
@pytest.mark.parametrize("action", sorted(COVERED_ACTIONS))
def test_the_write_wall_parts_the_four_grades_while_unfinished(
    monkeypatch: pytest.MonkeyPatch, grade: str, action: str
) -> None:
    """「구현 중」 동안 — 등급이 모자라면 `grade`, 지나면 「구현 중」(개발자만 지나 자리까지)."""
    _world(monkeypatch)
    _ready(monkeypatch)
    with request_context.bound(request_context.RequestIdentity(identity(GRADE_ACCOUNTS[grade]))):
        answer = improve_gate.write_refusal(action)
    if grade not in ALLOWED[action]:
        assert _error(answer) == (403, "grade")
    elif grade == grades.DEVELOPER:
        assert answer is None
    else:
        assert _error(answer) == (403, improve_gate.UNFINISHED)


@GRADE_PARAMS
@pytest.mark.parametrize("action", sorted(COVERED_ACTIONS))
def test_the_write_wall_parts_the_four_grades_once_finished(
    monkeypatch: pytest.MonkeyPatch, grade: str, action: str
) -> None:
    _world(monkeypatch)
    _ready(monkeypatch)
    monkeypatch.setattr(navigation, "IMPROVE_UNFINISHED", False)
    with request_context.bound(request_context.RequestIdentity(identity(GRADE_ACCOUNTS[grade]))):
        answer = improve_gate.write_refusal(action)
        manage = improve_gate.manage_refusal()
    if grade in ALLOWED[action]:
        assert answer is None
    else:
        assert _error(answer) == (403, "grade")
    if grade in ALLOWED["improve.manage"]:
        assert manage is None
    else:
        assert _error(manage) == (403, "grade")


@GRADE_PARAMS
def test_the_buttons_follow_the_grade(monkeypatch: pytest.MonkeyPatch, grade: str) -> None:
    _world(monkeypatch)
    _ready(monkeypatch)
    with request_context.bound(request_context.RequestIdentity(identity(GRADE_ACCOUNTS[grade]))):
        shown = improve_gate.can()
    assert shown == {
        "write": True,
        "manage": grade in ALLOWED["improve.manage"],
        "categories": grade in ALLOWED["improve.categories"],
        "why": None,
    }


@pytest.fixture
def finished(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """경로 시험 — 「구현 중」 을 내리고 열쇠 장부 · DB 경로를 시험 뒤 되돌린다."""
    monkeypatch.delenv(improve_store.SWITCH_ENV, raising=False)
    monkeypatch.setattr(navigation, "IMPROVE_UNFINISHED", False)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", settings.EQUIPMENT_DUCKDB_PATH)
    monkeypatch.setattr(settings, "DUCKDB_PATH", settings.DUCKDB_PATH)
    write_gate.BOOK.clear()
    yield
    write_gate.BOOK.clear()


@GRADE_PARAMS
def test_the_routes_part_the_four_grades(
    finished: None,
    world: Server,  # noqa: F811
    grade: str,
) -> None:
    """등급 넷이 실제 경로를 부른다 — 모자란 등급만 403 `grade`, 지나면 등급 거절이 아니다."""
    account = GRADE_ACCOUNTS[grade]
    other = GRADE_ACCOUNTS[grades.EDITOR if grade == grades.VIEWER else grades.VIEWER]
    mine = world.create(account)
    theirs = world.create(other)
    assert world.upload(theirs["no"], loginid=other).status == 200
    assert world.call("DELETE", f"/improve/cards/{theirs['no']}/photos/1", other).status == 200
    cases: tuple[tuple[str, str, str, object], ...] = (
        ("improve.write", "POST", "/improve/cards/{mine}/hide", {}),
        ("improve.manage", "PATCH", "/improve/cards/{theirs}", {"rev": 3, "text": "DEMO"}),
        ("improve.manage", "POST", "/improve/cards/{mine}/restore", None),
        ("improve.manage", "GET", "/improve/cards/{theirs}/purge_preview", None),
        ("improve.manage", "DELETE", "/improve/cards/{theirs}?rev=3", None),
        ("improve.manage", "POST", "/improve/cards/{theirs}/photos/1/restore", None),
        ("improve.categories", "PUT", "/improve/categories", {"rev": 0, "items": []}),
    )
    for action, method, path, body in cases:
        target = path.format(mine=mine["no"], theirs=theirs["no"])
        answer = world.call(method, target, account, body)
        got = (answer.status, json.loads(answer.text).get("error"))
        if grade in ALLOWED[action]:
            assert got != (403, "grade"), (target, answer.text)
            assert answer.status < 500, (target, answer.text)
        else:
            assert got == (403, "grade"), (target, answer.text)
