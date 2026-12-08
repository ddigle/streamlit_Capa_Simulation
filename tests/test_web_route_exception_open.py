# Purpose: 새 서버 Admin 「부하 예외」 쓰기가 C-DEP 운영 자리의 실제 개발자에게 열린 판에서 저장 ·
# 바뀐 것 없음 · 비움 판 · 판 충돌 · 잠긴 누름을 지금 탭처럼 다루는지 본다.

"""새 서버 「부하 예외」 열린 판(`api.admin_area` — 장부 K4).

지금까지 새 창구는 늘 잠긴 판(개발 PC — `NOT_PRODUCTION_REASON`)으로만 돌았고, 저장을 본 시험은
잠금 판정(`production_lock_reason`)을 바꿔 끼웠다. 여기서는 잠금을 **실제 판정으로** 연다 —
동기화 `managed`(`CAPA_S3_SYNC_MODE`) + S3 명단이 켜진 운영 통합인증 설정(가짜 버킷의 합성 명단)
+ 문지기가 넘긴 실제 개발자 신원. 지금 탭 시험(`test_route_load_exception_admin.py`)의 열린 판
여섯(저장 · 잠긴 누름 · 바뀐 것 없음 · 비움 판 · 남의 저장 뒤 누름 · 같은 저장 둘째 누름)을 새
창구로 옮겼다. 마지막 하나는 지금 탭(제 저장 알아봄 — 성공 다시 알림)과 달리 새 창구는 409 다 —
새 화면은 저장 뒤 새 판을 받을 때까지 단추를 잠가 그 누름이 서지 않게 한다(`routeSave.test.tsx`).

이 시험 빌드는 통합인증 켜짐 설정으로 뜨지 않으므로(`host._check_startable`) 꺼짐으로 띄운 뒤
설정을 바꾸고 문지기가 넘길 신원 자리(`identity_gate.gate_identity`)를 바꿔 끼운다. 합성 공정은 내장
시드 소요기준의 공정(`seed_route_declaration`)과 `DEMO-` 이름뿐이다.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from before_custom_copy import seed_route_declaration
from grade_support import DEMO_DEVELOPER, DEMO_EDITOR, operational_grades

from capa_simulation import settings
from capa_simulation.api import admin_area, calc_entry, identity_gate
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, request_context, runtime
from capa_simulation.auth.identity import Identity
from capa_simulation.components import route_load_exception_admin as screen
from capa_simulation.components.sso_identity import NOT_PRODUCTION_REASON
from capa_simulation.io import object_storage
from capa_simulation.persistence.cache import clear_global_route_load_exceptions_cache
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.services.route_load_exceptions import BUFFER_X_CORE_CHIP

V = "/api/v1"
BLOCK = "admin_area/route_exceptions"
HISTORY = "admin_area/route_exceptions.history"
# 이번 데이터(시드 소요기준)에 없는 합성 공정.
MISSING_PROCESS = "DEMO-예외 공정 없음"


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


@pytest.fixture
def served(tmp_path: Path) -> Iterator[tuple[Any, Path]]:
    """시험마다 새 DB 의 새 서버(판 번호가 시험 사이에 섞이지 않게)."""
    from capa_simulation.application_bootstrap import ensure_initial_scenario
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "db"
    folder.mkdir()
    database = (folder / "capa_simulation.duckdb").resolve()
    # 선택지는 활성 리비전 소요기준 원본 공정명 — 운영 설정으로 바꾸기 전(개발 판정)에 내장 시드의
    # 첫 공식버전을 세운다(지금 탭 시험과 같다 — 운영 서버는 시드를 세우지 않는다).
    assert ensure_initial_scenario(get_scenario_repository(str(database)), seed=True).release
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    clear_global_route_load_exceptions_cache()
    runtime.reset()
    built = create_host(tmp_path / "www", data_dir=folder)
    yield built, database
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_global_route_load_exceptions_cache()


def _open_place(monkeypatch: pytest.MonkeyPatch, loginid: str = DEMO_DEVELOPER) -> None:
    """C-DEP 운영 자리(동기화 managed + S3 명단 켜진 운영 통합인증) · 그 계정의 문지기 신원."""
    operational_grades(monkeypatch)
    request_context.install_api_judge()
    monkeypatch.setenv(object_storage.MODE_ENV, object_storage.MODE_MANAGED)
    monkeypatch.setattr(identity_gate, "gate_identity", lambda scope: _identity(loginid))


def _get(app: Any) -> dict[str, Any]:
    response = http(app, "GET", V + "/views/admin-area", headers={"x-capa-tab": "tab-route"})
    body = json.loads(response.body)
    assert response.status == 200, body
    blocks: dict[str, Any] = body["data"]["blocks"]
    return blocks


def _save(app: Any, seq: int, picks: dict[str, list[str]]) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        "POST",
        V + "/admin/route-exceptions",
        headers={"content-type": "application/json", "x-capa-tab": "tab-route"},
        body=json.dumps({"expected_seq": seq, "picks": picks}).encode("utf-8"),
    )
    return response.status, json.loads(response.body)


def _process() -> str:
    (process,) = seed_route_declaration()
    return process


def _state(database: Path) -> Any:
    return DuckDBScenarioRepository(database).load_route_load_exceptions()


def _picked(blocks: dict[str, Any]) -> list[str]:
    (formula,) = [item for item in blocks[BLOCK]["formulas"] if item["id"] == BUFFER_X_CORE_CHIP]
    return list(formula["picked"])


# --------------------------------------------------------------------------- 잠금 판정
@pytest.mark.parametrize(
    ("managed", "loginid", "expected"),
    [
        (False, DEMO_DEVELOPER, "off"),
        (True, DEMO_EDITOR, "grade"),
        (True, DEMO_DEVELOPER, "open"),
    ],
)
def test_the_lock_opens_only_for_a_real_developer_on_the_production_place(
    monkeypatch: pytest.MonkeyPatch, managed: bool, loginid: str, expected: str
) -> None:
    """C-DEP 자리가 아니면 `NOT_PRODUCTION_REASON`, 자리라도 실제 개발자가 아니면 등급 거절 글,
    둘 다면 열린다 — 바꿔 끼우지 않은 실제 판정(`extra_process_intake.production_place` ·
    `admin_walls.real_developer`)."""
    _open_place(monkeypatch, loginid)
    if not managed:
        monkeypatch.delenv(object_storage.MODE_ENV)
    reasons = {
        "off": NOT_PRODUCTION_REASON,
        "grade": grades.refusal_text("admin.area"),
        "open": None,
    }

    with request_context.bound(request_context.RequestIdentity(_identity(loginid))):
        assert admin_area.production_lock_reason() == reasons[expected]


def test_the_open_tab_serves_no_lock(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, _database = served
    _open_place(monkeypatch)

    blocks = _get(app)

    assert blocks[BLOCK]["lock"] is None
    assert blocks[BLOCK]["status"] == f"{screen.STATUS_HEAD} · {screen.NO_DECLARATION}"
    assert _process() in [option["value"] for option in blocks[BLOCK]["formulas"][0]["options"]]
    assert HISTORY not in blocks, "판이 없으면 이력 표도 없다"


# --------------------------------------------------------------------------- 저장
def test_a_save_writes_a_new_version_by_the_developer(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, database = served
    _open_place(monkeypatch)
    process = _process()
    seq = _get(app)[BLOCK]["seq"]

    status, saved = _save(app, seq, {BUFFER_X_CORE_CHIP: [process]})

    assert status == 200 and saved["data"]["saved"] is True, saved
    assert saved["data"]["message"] == screen.SAVED_MESSAGE.format(seq=1)
    state = _state(database)
    assert state.seq == 1 and dict(state.declaration) == {process: BUFFER_X_CORE_CHIP}
    assert state.history[-1].applied_by == DEMO_DEVELOPER
    blocks = _get(app)
    assert blocks[BLOCK]["status"].startswith(f"{screen.STATUS_HEAD} · 판 1 · 공정 1 · ")
    assert _picked(blocks) == [process]
    history = blocks[HISTORY]
    assert [column["name"] for column in history["columns"]] == list(screen.HISTORY_COLUMNS)
    rows = [dict(zip(screen.HISTORY_COLUMNS, row, strict=True)) for row in history["rows"]]
    assert [(row["판"], row["누가"], row["산식"]) for row in rows] == [
        ("1", DEMO_DEVELOPER[:2] + "…", "Core = Buffer Wafer × Core 구분_Chip · Top_Dummy 0")
    ]


def test_a_press_after_the_lock_closed_writes_nothing(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """화면을 그릴 때 열렸어도 누른 때 잠금을 다시 판정한다 — 그 사이 C-DEP 자리가 아니게 되면
    쓰지 않고 그 까닭을 돌려준다(지금 UI-INP-07)."""
    app, database = served
    _open_place(monkeypatch)
    blocks = _get(app)
    assert blocks[BLOCK]["lock"] is None
    monkeypatch.delenv(object_storage.MODE_ENV)

    status, refused = _save(app, blocks[BLOCK]["seq"], {BUFFER_X_CORE_CHIP: [_process()]})

    assert status == 403 and refused["error"] == "locked"
    assert refused["message"] == NOT_PRODUCTION_REASON
    assert _state(database).seq == 0


def test_below_developer_a_direct_press_on_the_production_place_writes_nothing(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, database = served
    _open_place(monkeypatch, DEMO_EDITOR)

    status, refused = _save(app, 0, {BUFFER_X_CORE_CHIP: [_process()]})

    assert status == 403 and refused["error"] == "admin_locked", refused
    assert _state(database).seq == 0


def test_an_unchanged_save_writes_nothing(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, database = served
    _open_place(monkeypatch)

    status, answer = _save(app, _get(app)[BLOCK]["seq"], {BUFFER_X_CORE_CHIP: []})

    assert status == 200 and answer["data"] == {
        "saved": False,
        "message": screen.UNCHANGED_MESSAGE,
    }
    assert _state(database).seq == 0


def test_saving_with_everything_removed_is_one_empty_version(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, database = served
    _open_place(monkeypatch)
    process = _process()
    _save(app, 0, {BUFFER_X_CORE_CHIP: [process]})

    status, saved = _save(app, _get(app)[BLOCK]["seq"], {BUFFER_X_CORE_CHIP: []})

    assert status == 200 and saved["data"]["saved"] is True
    state = _state(database)
    assert state.seq == 2 and state.entries == () and state.digest == ""
    blocks = _get(app)
    assert blocks[BLOCK]["status"].startswith(f"{screen.STATUS_HEAD} · 판 2 · 공정 0 · ")
    rows = [dict(zip(screen.HISTORY_COLUMNS, row, strict=True)) for row in blocks[HISTORY]["rows"]]
    assert [row["판"] for row in rows] == ["2", "1"]
    assert [row["공정"] for row in rows] == ["", process]


def test_a_press_after_someone_else_saved_is_refused_and_the_view_shows_their_version(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """고른 채 남이 새 판을 저장하면 누른 저장은 지난 판이라 쓰지 않는다(409) — 화면은 거절 뒤
    다시 받은 묶음으로 새 판을 그린다(이번 데이터에 없는 공정은 표지를 달고 남는다)."""
    app, database = served
    _open_place(monkeypatch)
    seq = _get(app)[BLOCK]["seq"]
    # 다른 개발자의 저장(같은 저장소 함수 — 벽은 실제 개발자 신원으로 지난다).
    with request_context.bound(request_context.RequestIdentity(_identity(DEMO_DEVELOPER))):
        DuckDBScenarioRepository(database).append_route_load_exceptions(
            expected_seq=0,
            entries={MISSING_PROCESS: BUFFER_X_CORE_CHIP},
            applied_by=None,
            source_place="test",
        )
    clear_global_route_load_exceptions_cache()

    status, moved = _save(app, seq, {BUFFER_X_CORE_CHIP: [_process()]})

    assert status == 409 and moved["error"] == "moved"
    assert moved["message"] == screen.MOVED_MESSAGE.format(seq=1)
    assert _state(database).seq == 1
    blocks = _get(app)
    assert blocks[BLOCK]["seq"] == 1 and _picked(blocks) == [MISSING_PROCESS]
    texts = [option["text"] for option in blocks[BLOCK]["formulas"][0]["options"]]
    assert any(screen.MISSING_MARK in text for text in texts)


def test_a_second_press_of_the_same_save_is_a_conflict_not_a_second_version(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 본문을 두 번 — 새 판은 하나다. 지금 탭은 제 저장 짝을 알아봐 성공을 다시 알리지만 새
    창구는 판 대조 거절(409)이다. 새 화면은 저장 뒤 새 판을 받을 때까지 단추를 잠가 이 누름이 서지
    않는다(`routeSave.test.tsx`)."""
    app, database = served
    _open_place(monkeypatch)
    process = _process()
    _save(app, 0, {BUFFER_X_CORE_CHIP: [process]})

    status, again = _save(app, 0, {BUFFER_X_CORE_CHIP: [process]})

    assert status == 409 and again["error"] == "moved"
    assert _state(database).seq == 1
