# Purpose: 설비 마스터 불러오기 줄 창구(일정 확인 · 불러오기 · 저장본 재료)를 지금 화면과 견준다.

"""새 서버 `api.equipment_loader` — 지금 설비 마스터 탭이 불러오기 마운트에 넘기는 재료(일정 확인
호기 · 못 찾은 설비명 · 첫 데이터 · 새 호기 켬)와 불러오기 결과 글을 같은 DB 에서 견준다. 지금
화면 쪽은 표 대역(`tests/grid_fake.py`)이 받은 data 와 결과 알림을 읽는다. 설비 DB 는 시험마다
`tmp_path` 의 새 파일이다(운영 `data/` 를 열지 않는다). 이 창구는 편집본만 바꾸고 DB 에 쓰지
않는다.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from alert_marks import alert_notes
from asgi_driver import http
from grid_fake import Calls, install_fake_grid, last, send
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount
from streamlit.testing.v1 import AppTest
from test_equipment_pages import PROJECT_ROOT, _page_script
from test_schedule_confirmation_screens import (
    _actual_but_open,
    _day,
    _done_without_actual,
    _late,
    _master,
    _unit,
)

from capa_simulation import settings
from capa_simulation.components import equipment_master_grid as emg
from capa_simulation.navigation import EQUIPMENT_MASTER_TAB, EQUIPMENT_TAB_KEY
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_equipment_scenario_cache,
    clear_equipment_snapshot_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_contract import (
    empty_downtime_schedule,
    empty_equipment_baseline,
)
from capa_simulation.services.schedule_confirmation import (
    MISSING_ACTUAL,
    STATUS_UPDATE_NEEDED,
    UNCONFIRMED,
)

PAGE = PROJECT_ROOT / "app_pages" / "available_equipment_status.py"
TAB = "t-loader-0001"
Serve = Callable[[Path], Any]


def _forget() -> None:
    from capa_simulation.api import equipment_drafts

    clear_equipment_repository()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()
    equipment_drafts.BOOK.clear()


@pytest.fixture
def serve() -> Iterator[Serve]:
    """그 설비 DB 를 여는 새 서버 설비 창구 묶음(편집본 · 불러오기 · 작은 편집표 · 쌍 머리)."""
    from capa_simulation.api import app as api_app
    from capa_simulation.api import (
        equipment_drafts,
        equipment_loader,
        equipment_tables,
        equipment_units,
    )
    from capa_simulation.api.equipment_scenarios import EquipmentPairGate
    from capa_simulation.api.identity_gate import RequestIdentityGate

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"])

    def make(database: Path) -> Any:
        settings.EQUIPMENT_DUCKDB_PATH = database
        settings.DUCKDB_PATH = database.with_name(f"{database.stem}_simulation.duckdb")
        api_app.remember_data_dir(database.parent)
        _forget()
        routes = [
            *equipment_drafts.ROUTES,
            *equipment_loader.ROUTES,
            *equipment_tables.ROUTES,
            *equipment_units.ROUTES,
        ]
        return EquipmentPairGate(
            Starlette(
                routes=[Mount("/api/v1", app=Starlette(routes=routes))],
                middleware=[Middleware(RequestIdentityGate)],
            )
        )

    yield make
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"] = before
    _forget()


@pytest.fixture
def grid(monkeypatch: pytest.MonkeyPatch) -> Calls:
    return install_fake_grid(monkeypatch)


def _call(
    app: Any, method: str, path: str, body: Any = None, *, eq: str | None = None
) -> tuple[int, dict[str, Any]]:
    headers = {"content-type": "application/json", "x-capa-tab": TAB}
    if eq:
        headers["x-capa-eq"] = eq
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _ok(app: Any, method: str, path: str, body: Any = None, *, eq: str | None = None) -> Any:
    status, payload = _call(app, method, path, body, eq=eq)
    assert status == 200, payload
    return payload["data"]


def _saved(path: Path, *rows: dict[str, Any]) -> Path:
    repository = DuckDBEquipmentRepository(path)
    repository.initialize()
    repository.save_snapshot(
        empty_equipment_baseline(), _master(*rows), empty_downtime_schedule(), note="원본"
    )
    return path


def _page(path: Path, selection: dict[str, Any] | None = None) -> AppTest:
    """지금 가용설비 현황 탭 ① (표 대역) — 같은 DB 파일."""
    from capa_simulation.equipment_scenario_activation import SELECTION_KEY

    clear_equipment_repository()
    app = AppTest.from_string(_page_script(PAGE, path), default_timeout=90)
    app.session_state[EQUIPMENT_TAB_KEY] = EQUIPMENT_MASTER_TAB
    if selection is not None:
        app.session_state[SELECTION_KEY] = selection
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    return app


def _page_results(app: AppTest, kind: str) -> list[str]:
    from capa_simulation.components.equipment_master_tab import LOAD_RESULT_KEY

    return [
        str(note["full"])
        for note in alert_notes(app, again=True)
        if note.get("flash") == kind and note.get("origin") == LOAD_RESULT_KEY
    ]


def _row_alerts(rows: list[dict[str, Any]]) -> dict[str, str]:
    return {row["id"]: row["alert"] for row in rows if row.get("alert")}


# --------------------------------------------------------------------------- 일정 확인 표지
def test_the_alerts_count_each_unit_and_stage_like_the_master_tab(
    tmp_path: Path, serve: Serve, grid: Calls
) -> None:
    """「일정 확인 n대」 의 호기와 불러온 줄의 설비명 풍선 갈래 글이 지금 탭과 같다(개편 명세
    4-1·4-4 — `test_the_master_tab_marks_each_unit_and_stage_to_check` 와 같은 표본)."""
    path = _saved(
        tmp_path / "equipment.duckdb",
        _late(),
        _done_without_actual(),
        _actual_but_open(),
        _unit("EQ-OK"),
    )
    page = _page(path)
    screen = last(grid, emg.LOADER_KEY)
    app = serve(path)
    opened = _ok(app, "POST", "/equipment/drafts")
    assert sorted(opened["loader"]["alertIds"]) == ["s:EQ-DONE", "s:EQ-LATE", "s:EQ-MOVED"]
    assert opened["loader"]["alertIds"] == screen["alertIds"]
    body = {"kind": "alerts", "ids": opened["loader"]["alertIds"], "missing": [], "label": ""}
    loaded = _ok(app, "POST", f"/equipment/drafts/{opened['draft_id']}/load", body)
    expected = {
        "s:EQ-LATE": f"반입 {UNCONFIRMED}",
        "s:EQ-DONE": f"Qual {MISSING_ACTUAL}",
        "s:EQ-MOVED": f"반입 {STATUS_UPDATE_NEEDED}",
    }
    assert _row_alerts(loaded["grid"]["rows"]) == expected
    assert loaded["result"] == {"kind": "success", "text": "일정 확인 — 3대를 새로 불러왔습니다"}
    # 지금 탭 — 같은 트리거면 같은 결과 글 · 같은 풍선.
    send(page, emg.LOADER_KEY, "load", body)
    assert _page_results(page, "success") == ["일정 확인 — 3대를 새로 불러왔습니다"]
    assert _row_alerts(last(grid, emg.GRID_KEY)["rows"]) == expected
    # 저장을 막지 않는다 — 고칠 것(오류)이 없다.
    assert loaded["changes"]["counts"]["errors"] == 0


def test_nothing_to_check_leaves_the_alerts_empty(
    tmp_path: Path, serve: Serve, grid: Calls
) -> None:
    path = _saved(
        tmp_path / "equipment.duckdb",
        _unit("EQ-OK"),
        _unit("EQ-PLAN", Qual일정=_day(3), Qual상태="계획"),
    )
    _page(path)
    app = serve(path)
    opened = _ok(app, "POST", "/equipment/drafts")
    assert opened["loader"]["alertIds"] == last(grid, emg.LOADER_KEY)["alertIds"] == []
    body = {"kind": "all", "ids": [], "missing": [], "label": ""}
    loaded = _ok(app, "POST", f"/equipment/drafts/{opened['draft_id']}/load", body)
    assert _row_alerts(loaded["grid"]["rows"]) == {}
    assert loaded["result"] == {"kind": "success", "text": "전체 — 2대를 새로 불러왔습니다"}


def test_an_unsaved_actual_and_an_import_drop_units_from_the_alerts(
    tmp_path: Path, serve: Serve
) -> None:
    """편집본 기준이다 — 표에서 고친 저장 전 실적이 곧바로 그 호기를 빼고, 「엑셀·CSV로
    한꺼번에」 로 편집본에 넣은 행도 그렇다."""
    path = _saved(tmp_path / "equipment.duckdb", _late(), _done_without_actual())
    app = serve(path)
    opened = _ok(app, "POST", "/equipment/drafts")
    draft_id = opened["draft_id"]
    assert sorted(opened["loader"]["alertIds"]) == ["s:EQ-DONE", "s:EQ-LATE"]
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all", "ids": []})
    op = {"op": "cell", "base": opened["base"], "id": "s:EQ-DONE", "col": "Qual실적"}
    reply = _ok(
        app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [{**op, "text": _day(-100)}]}
    )
    assert reply["loader"]["alertIds"] == ["s:EQ-LATE"]
    assert "s:EQ-DONE" not in _row_alerts(reply["rows"]) and reply["rows"][0]["id"] == "s:EQ-DONE"
    text = f"설비명\t반입실적\t반입상태\nEQ-LATE\t{_day(-29)}\t완료"
    review = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "설비 마스터", "text": text},
    )["review"]
    applied = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {"target": "설비 마스터", "text": text, "token": review["token"]},
    )
    assert applied["applied"] is True
    assert applied["draft"]["loader"]["alertIds"] == []


def test_an_assumption_counts_alerts_by_the_official_schedule(
    tmp_path: Path, serve: Serve, grid: Calls
) -> None:
    """가정 설비 시나리오의 「일정 확인」 은 공식 일정 기준이다(4-1·4-10) — 그 시나리오 일정을
    모두 뒤로 미뤄도 공식 일정에서 미확인인 호기가 불러오기 줄 수에 든다(지금 탭과 같은 호기)."""
    from test_equipment_assumption_rawdata import _two_scenarios
    from test_equipment_scenario_repository import _request, _session

    folder = tmp_path / "data"
    folder.mkdir()
    repository, setup = _two_scenarios(folder)
    path = Path(repository.database_path)
    app = serve(path)
    official = _ok(app, "POST", "/equipment/drafts")["loader"]["alertIds"]
    assert official
    mine = _session(repository, setup)
    moved = mine.equipment.copy()
    for column in ("제진대일정", "물류일정", "반입일정", "Qual일정"):
        moved[column] = pd.to_datetime(moved[column]) + pd.DateOffset(years=5)
    repository.save_equipment(_request(mine, setup, equipment=moved))
    _forget()
    opened = _ok(app, "POST", "/equipment/drafts", eq=f"{setup}:")
    assert opened["loader"]["alertIds"] == official
    _page(path, {"scenario_id": setup, "schedule_revision_id": None})
    assert last(grid, emg.LOADER_KEY)["alertIds"] == official


def test_an_open_assumption_draft_follows_a_new_official_schedule(
    tmp_path: Path, serve: Serve
) -> None:
    """D3 — 가정 쌍으로 연 설비 마스터 편집본은 남이 공식 일정을 저장하면 다음 요청부터 새 공식
    기준으로 「일정 확인」 을 센다(지금 앱은 회차마다 `official_snapshot_for` 를 다시 읽는다). 가정
    쌍 저장본은 그대로라 편집본 번호 · 저장 안 한 편집은 남는다."""
    from test_equipment_assumption_rawdata import _two_scenarios
    from test_equipment_scenario_repository import _request, _session

    folder = tmp_path / "data"
    folder.mkdir()
    repository, setup = _two_scenarios(folder)
    app = serve(Path(repository.database_path))
    eq = f"{setup}:"
    opened = _ok(app, "POST", "/equipment/drafts", eq=eq)
    before = opened["loader"]["alertIds"]
    assert before
    target = before[0].removeprefix("s:")
    draft_id = opened["draft_id"]
    memo = {"op": "cell", "id": before[-1], "col": "설비이력", "text": "가정 쪽 미저장"}
    assert _ok(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [memo]}, eq=eq)
    theirs = _session(repository)
    later = theirs.equipment.copy()
    rows = later["설비명"].astype("string").str.strip().eq(target)
    for column in ("제진대일정", "물류일정", "반입일정", "Qual일정"):
        later.loc[rows, column] = pd.Timestamp("2031-09-01")
    for column in ("제진대실적", "물류실적", "반입실적", "Qual실적"):
        if column in later.columns:
            later.loc[rows, column] = pd.NaT
    repository.save_equipment(_request(theirs, equipment=later))
    _forget_snapshots()
    read = _ok(app, "GET", f"/equipment/drafts/{draft_id}", eq=eq)
    assert f"s:{target}" not in read["loader"]["alertIds"]
    assert read["summary"]["pending"] == 1
    again = _ok(app, "POST", "/equipment/drafts", eq=eq)
    assert again["draft_id"] == draft_id and again["notice"] is None
    assert again["loader"]["alertIds"] == read["loader"]["alertIds"]


def _forget_snapshots() -> None:
    """남이 저장한 뒤 — 편집본은 두고 저장본 캐시만 비운다(다른 프로세스가 새로 읽는 것과 같게)."""
    clear_equipment_repository()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()


def test_the_assumption_master_is_the_tab_function_with_the_draft_renames(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`confirmation_master` = 지금 `official_confirmation_master`(세션 이름 지도 대신 편집본
    지도)."""
    from test_equipment_assumption_rawdata import _two_scenarios
    from test_equipment_scenario_repository import _session

    from capa_simulation.api.equipment_loader import confirmation_master
    from capa_simulation.components import equipment_data_workspace as workspace
    from capa_simulation.services.space_layout_edit import PendingRenames

    repository, setup = _two_scenarios(tmp_path)
    official = repository.load_official_snapshot()
    assert official is not None
    mine = _session(repository, setup).equipment.copy()
    first = str(mine.loc[0, "설비명"])
    renamed = mine.copy()
    renamed.loc[0, "설비명"] = f"{first}-NEW"
    for master, units in ((mine, {}), (renamed, {f"{first}-NEW": first})):
        monkeypatch.setattr(
            workspace, "pending_unit_renames", lambda units=units: PendingRenames(units=units)
        )
        expected = workspace.official_confirmation_master(master, official)
        pd.testing.assert_frame_equal(confirmation_master(master, official, units), expected)


def test_a_stale_session_locks_new_rows_on_the_loader_and_the_new_unit_panel(
    tmp_path: Path, serve: Serve, grid: Calls
) -> None:
    """남이 그 시나리오에 저장해 낡은 세션(고른 옛 리비전) — 불러오기 재료의 새 호기 잠금이 서고(첫
    화면 「+ 새 호기」 가 꺼진다) 「새 호기」 칸은 「… 더 새롭습니다」 까닭으로 잠긴다(지금
    `test_a_stale_session_locks_the_panel_and_the_loader_button` 과 같은 표본)."""
    from test_equipment_assumption_rawdata import _two_scenarios
    from test_equipment_scenario_repository import _request, _scenario, _session, _set

    from capa_simulation.services import equipment_grid as eg

    folder = tmp_path / "data"
    folder.mkdir()
    repository, setup = _two_scenarios(folder)
    pinned = _scenario(repository, setup).latest_schedule_revision_id
    theirs = _session(repository, setup)
    repository.save_equipment(
        _request(theirs, setup, equipment=_set(theirs.equipment, "EQ-02", "시나리오 메모", "남의"))
    )
    path = Path(repository.database_path)
    app = serve(path)
    eq = f"{setup}:{pinned}"
    opened = _ok(app, "POST", "/equipment/drafts", eq=eq)
    assert opened["loader"]["newRowsLocked"] is True
    _page(path, {"scenario_id": setup, "schedule_revision_id": pinned})
    assert last(grid, emg.LOADER_KEY)["newRowsLocked"] is True
    panel = _ok(
        app,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/new-unit/check",
        {"seq": 0, "values": eg.blank_draft()},
        eq=eq,
    )
    assert panel["locked"] and "더 새롭습니다" in panel["locked"]
    # 「호기 추가」 도 막힌다 — 편집본에 들지 않는다(지금 탭과 같은 판정).
    draft = eg.blank_draft({"설비명": "EQ-09", "공정소분류": "Process-A"})
    op = {"op": "add", "base": opened["base"], "draftSeq": 0, "draft": draft}
    added = _ok(app, "POST", f"/equipment/drafts/{opened['draft_id']}/ops", {"ops": [op]}, eq=eq)
    assert added["added"] == [] and added["refused"]
    after = _ok(app, "GET", f"/equipment/drafts/{opened['draft_id']}", eq=eq)
    assert "EQ-09" not in after["loader"]["names"]
    # 견줌 — 낡지 않은 같은 시나리오(최신 리비전)에서는 같은 초안이 들어간다(막은 것은 낡은 세션).
    fresh = _ok(app, "POST", "/equipment/drafts", eq=f"{setup}:")
    assert fresh["loader"]["newRowsLocked"] is False
    again = {**op, "base": fresh["base"]}
    took = _ok(
        app, "POST", f"/equipment/drafts/{fresh['draft_id']}/ops", {"ops": [again]}, eq=f"{setup}:"
    )
    assert took["added"] and not took["refused"]


# --------------------------------------------------------------------------- 불러오기
def test_load_clear_and_missing_names_say_what_the_tab_says(
    tmp_path: Path, serve: Serve, grid: Calls
) -> None:
    """불러옴 · 목록 비움 결과 글(알림창) · 못 찾은 설비명 줄이 지금 탭과 같다 — 이미 목록에
    있으면 안내, 못 찾은 설비명은 설비명 갈래에서만 남고 다음 불러오기 · 비우기가 걷는다."""
    path = _saved(tmp_path / "equipment.duckdb", _unit("DA*01*"), _unit("DA-02"), _unit("DB-03"))
    page = _page(path)
    app = serve(path)
    opened = _ok(app, "POST", "/equipment/drafts")
    url = f"/equipment/drafts/{opened['draft_id']}/load"

    first = {"kind": "names", "ids": ["s:DA*01*"], "missing": ["X-9"], "label": "DA*01*"}
    again = {**first, "missing": []}
    clear: dict[str, Any] = {"clear": True}
    steps: list[tuple[dict[str, Any], str, str, list[str]]] = [
        (first, "success", "DA*01* — 1대를 새로 불러왔습니다", ["X-9"]),
        (again, "info", "DA*01* — 0대를 새로 불러왔습니다(1대는 이미 목록에 있음)", []),
        (
            {
                "kind": "process",
                "ids": ["s:DA-02", "s:DB-03"],
                "missing": ["X"],
                "label": "공정 DEMO_P",
            },
            "success",
            "공정 DEMO_P — 2대를 새로 불러왔습니다",
            [],
        ),
        (clear, "info", "목록을 비웠습니다 — 고친 내용은 그대로 남습니다", []),
    ]
    for body, kind, text, missing in steps:
        reply = _ok(app, "POST", url, body)
        assert reply["result"] == {"kind": kind, "text": text}, body
        assert reply["loader"]["missing"] == missing
        if body is clear:
            send(page, emg.LOADER_KEY, "clear", {})
        else:
            send(page, emg.LOADER_KEY, "load", body)
        assert _page_results(page, kind)[-1:] == [text]
        screen = last(grid, emg.LOADER_KEY)
        assert screen["missing"] == missing
        assert screen["loadedCount"] == reply["loader"]["loadedCount"]
        assert screen["loaded"] == reply["loader"]["loaded"]
    # 모르는 갈래는 거절 — 편집본에 없는 id 는 조용히 뺀다(지금 `_on_load`).
    status, refused = _call(app, "POST", url, {"kind": "모름", "ids": []})
    assert status == 422 and refused["error"] == "bad_load"
    ghost = _ok(app, "POST", url, {"kind": "names", "ids": ["s:없음"], "label": "「없음」"})
    assert ghost["result"] == {"kind": "info", "text": "「없음」 — 0대를 새로 불러왔습니다"}


def test_the_read_route_is_the_open_drafts_loader(tmp_path: Path, serve: Serve) -> None:
    """GET /equipment/loader(지문 덩이) = 편집본 열기의 불러오기 재료(등록표 pick 칸)."""
    from capa_simulation.api.equipment_loader import LOADER_BLOCK, LOADER_FP_FIELDS

    path = _saved(tmp_path / "equipment.duckdb", _late(), _done_without_actual(), _unit("EQ-OK"))
    app = serve(path)
    read = _ok(app, "GET", "/equipment/loader")
    block = read["blocks"][LOADER_BLOCK]
    assert tuple(block) == LOADER_FP_FIELDS and "today" in read["meta"]
    opened = _ok(app, "POST", "/equipment/drafts")
    assert block == {name: opened["loader"][name] for name in LOADER_FP_FIELDS}
    assert block["alertIds"] and block["newEnabled"] is True and block["firstData"] is False


def test_the_read_route_on_an_empty_database_is_the_first_data_loader(
    tmp_path: Path, serve: Serve
) -> None:
    """초기화만 한 빈 설비 DB(저장본 없음)에서도 읽기 창구가 불러오기 덩이를 낸다 — 지금 화면은 그때
    빈 세 표로 첫 데이터 불러오기 줄을 그린다(지문 빈 설비 DB 회차 master.loader). 편집본 열기의
    불러오기 재료와 같다."""
    from capa_simulation.api.equipment_loader import LOADER_BLOCK, LOADER_FP_FIELDS

    path = tmp_path / "equipment.duckdb"
    DuckDBEquipmentRepository(path).initialize()
    app = serve(path)
    read = _ok(app, "GET", "/equipment/loader")
    block = read["blocks"][LOADER_BLOCK]
    assert tuple(block) == LOADER_FP_FIELDS
    assert block["firstData"] is True and block["total"] == 0 and block["names"] == []
    opened = _ok(app, "POST", "/equipment/drafts")
    assert block == {name: opened["loader"][name] for name in LOADER_FP_FIELDS}


# --------------------------------------------------------------------------- 한 편집본(R2)
def test_an_assumption_grid_layout_edit_is_reapplied_when_the_save_meets_a_common_save(
    tmp_path: Path, serve: Serve
) -> None:
    """지금 `test_a_save_pressed_right_after_another_common_save_says_the_reopen_path` — 가정 쌍에서
    설비 마스터 배치 칸(X좌표)을 고치면 그 탭 설비 편집본에 가정 역할이 찍힌다. 남이 공통 대장을
    저장한 직후 「리비전 저장」 을 누르면 쓰지 않고 「… 이 화면을 그 저장본으로 다시 열었습니다(위
    알림)」 로 거절하며, 다시 연 표의 버림 알림은 「… 그 위에 다시 얹었습니다」(가정 배치 다시
    얹기)이고 고친 자리(55)는 남는다. 「화면을 다시 불러와」 는 어디에도 없다."""
    from test_equipment_assumption_rawdata import _two_scenarios
    from test_equipment_scenario_repository import _request, _scenario, _session, _set

    from capa_simulation.api import space_draft

    folder = tmp_path / "data"
    folder.mkdir()
    repository, setup = _two_scenarios(folder)
    app = serve(Path(repository.database_path))
    eq = f"{setup}:{_scenario(repository, setup).latest_schedule_revision_id}"
    opened = _ok(app, "POST", "/equipment/drafts", eq=eq)
    op = {"op": "cell", "base": opened["base"], "id": "s:EQ-01", "col": "X좌표", "text": "55"}
    _ok(app, "POST", f"/equipment/drafts/{opened['draft_id']}/ops", {"ops": [op]}, eq=eq)
    held = space_draft.peek("", TAB) or next(iter(space_draft.STORE._by_key.values()))
    assert held.role == "overlay"
    theirs = _session(repository)
    repository.save_equipment(
        _request(theirs, equipment=_set(theirs.equipment, "EQ-02", "담당자", "남의 담당"))
    )
    clear_equipment_repository()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()
    before = _scenario(repository, setup).latest_revision_no
    status, answer = _call(app, "POST", f"/equipment/drafts/{opened['draft_id']}/save", {}, eq=eq)
    data = answer["data"]
    assert status == 200 and data["saved"] is False, answer
    assert "이 화면을 그 저장본으로 다시 열었습니다(위 알림)" in data["message"]
    assert "그 위에 다시 얹었습니다" in str(data["draft"]["notice"]), data["draft"]["notice"]
    assert "화면을 다시 불러와" not in data["message"]
    reopened = data["draft"]
    loaded = _ok(
        app, "POST", f"/equipment/drafts/{reopened['draft_id']}/load", {"ids": ["s:EQ-01"]}, eq=eq
    )
    columns = [column["name"] for column in loaded["grid"]["columns"]]
    row = next(row for row in loaded["grid"]["rows"] if row["id"] == "s:EQ-01")
    assert float(str(row["values"][columns.index("X좌표")]).replace(",", "")) == 55.0
    assert _scenario(repository, setup).latest_revision_no == before


def test_a_no_change_op_keeps_the_buffer_generation(tmp_path: Path, serve: Serve) -> None:
    """지금 `replace_equipment_buffer` — 내용이 그대로인 제출은 편집본 세대를 올리지 않는다(버림
    알림 오탐 · 편집기 세대 낡음을 막는다). 바꾸는 op 는 한 칸 올린다."""
    from capa_simulation.api import space_draft

    path = _saved(tmp_path / "equipment.duckdb", _unit("DA-01"), _unit("DA-02"))
    app = serve(path)
    opened = _ok(app, "POST", "/equipment/drafts")
    url = f"/equipment/drafts/{opened['draft_id']}/ops"
    held = next(iter(space_draft.STORE._by_key.values()))
    generation = held.generation
    same = {"op": "cell", "base": opened["base"], "id": "s:DA-01", "col": "설비명", "text": "DA-01"}
    _ok(app, "POST", url, {"ops": [same]})
    assert next(iter(space_draft.STORE._by_key.values())).generation == generation
    memo = {
        "op": "cell",
        "base": opened["base"],
        "id": "s:DA-01",
        "col": "설비이력",
        "text": "DEMO",
    }
    _ok(app, "POST", url, {"ops": [memo]})
    assert next(iter(space_draft.STORE._by_key.values())).generation == generation + 1
