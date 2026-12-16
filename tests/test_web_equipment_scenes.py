# Purpose: 설비 마스터 낡은 세션 · 저장 길 판정 · 쌍 옮김 · 새 호기 퍼짐 · 등급 단추를 지킨다.

"""가용설비 현황 점검표의 「R2 를 합친 뒤 볼 몫」 11줄을 새 서버에서 장면으로 세운다.

지금 앱 시험(`test_equipment_master_tab_scenarios` · `test_equipment_save_preflight` ·
`test_equipment_unsaved_mark` · `test_equipment_master_tab_new_unit` · `test_grade_ui_equip`)과 같은
합성 설비 DB(공통 r1 · 「운영 일정」 r1 · 공식 v1, 필요하면 그 복제 가정 시나리오)를 새 서버 사본
폴더에 두고 창구를 끝까지 부른다. 남의 저장은 저장소를 직접 부른다(다른 세션). 글은 지금 함수
그대로라 대표 줄만 견주고, 쓴 뒤에는 저장소를 직접 읽어 지금 앱이 읽는 값과 같은지 본다.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest
from asgi_driver import http
from test_equipment_availability import _baseline, _downtime, _equipment
from test_equipment_scenario_repository import OPERATIONS, _request, _scenario, _session, _set

from capa_simulation import settings
from capa_simulation.api import calc_entry, draft_life, equipment_drafts
from capa_simulation.api.host import EQUIPMENT_DB_NAME, create_host
from capa_simulation.components.equipment_data_workspace import (
    STALE_SCENARIO_EDITS_ELSEWHERE,
    STALE_SCENARIO_EDITS_TAB,
)
from capa_simulation.components.equipment_master_tab import LAYOUT_LOCK_HELP
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_equipment_scenario_cache,
    clear_equipment_snapshot_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

TAB = "t-eqscenes-0001"
# 세 저장 길이 함께 쓰는 판정의 몸통(`test_equipment_save_preflight`).
CORE = "다른 사람이 저장하기 전에 고친 일정·시나리오 메모 칸 1개(호기 1대)는 저장되지 않습니다"
WAY_OUT = "그 칸을 되돌리면(↶) 공통 칸은 저장됩니다"
SPOTS = "EQ-01 시나리오 메모"


def _forget() -> None:
    calc_entry.forget_rechecks()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()
    clear_equipment_repository()


@pytest.fixture
def world(tmp_path: Path) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "data"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    repository = DuckDBEquipmentRepository(folder / EQUIPMENT_DB_NAME)
    repository.initialize()
    repository.save_snapshot(_baseline(), _equipment(), _downtime(), note="처음")
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    _forget()
    equipment_drafts.BOOK.clear()
    draft_life.clear()
    app = create_host(tmp_path / "www", data_dir=folder)
    yield app, repository
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    _forget()
    equipment_drafts.BOOK.clear()
    draft_life.clear()


def _clone(repository: DuckDBEquipmentRepository, name: str) -> str:
    release = repository.latest_equipment_release()
    assert release is not None
    made = repository.clone_equipment_scenario(
        release.schedule_revision_id, name=name, created_by="홍길동"
    )
    _forget()
    return made.equipment_scenario_id


def _pair(repository: DuckDBEquipmentRepository, scenario: str) -> str:
    """그 시나리오 지금 최신 일정 리비전을 고정한 쌍(브라우저가 팝업 「불러오기」 로 드는 값)."""
    return f"{scenario}:{_scenario(repository, scenario).latest_schedule_revision_id}"


def _call(
    app: Any,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    *,
    eq: str | None = None,
) -> tuple[int, dict[str, Any], dict[str, str]]:
    headers = {"x-capa-tab": TAB, "content-type": "application/json"}
    if eq:
        headers["x-capa-eq"] = eq
    response = http(
        app,
        method,
        f"/api/v1{path}",
        headers=headers,
        body=b"" if body is None else json.dumps(body).encode("utf-8"),
    )
    return response.status, json.loads(response.body), dict(response.headers)


def _open(app: Any, eq: str | None) -> dict[str, Any]:
    status, opened, _ = _call(app, "POST", "/equipment/drafts", {}, eq=eq)
    assert status == 200, opened
    return dict(opened["data"])


def _ops(app: Any, draft_id: str, eq: str | None, *ops: dict[str, Any]) -> dict[str, Any]:
    status, reply, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": list(ops)}, eq=eq
    )
    assert status == 200, reply
    return dict(reply["data"])


def _cell(unit: str, column: str, text: str) -> dict[str, Any]:
    return {"op": "cell", "id": f"s:{unit}", "col": column, "text": text}


def _errors(changes: dict[str, Any]) -> list[str]:
    return [" ".join(map(str, item)) for item in changes["errors"]]


def _their_save(
    repository: DuckDBEquipmentRepository, scenario: str, column: str, value: Any
) -> None:
    """다른 세션이 그 시나리오에 EQ-02 한 칸을 바꿔 저장한다."""
    theirs = _session(repository, scenario)
    repository.save_equipment(
        _request(theirs, scenario, equipment=_set(theirs.equipment, "EQ-02", column, value))
    )
    _forget()


# -------------------- 머리 표지(낡은 세션 · 배치 잠김)
def test_a_stale_layout_locked_session_shows_both_marks_with_the_name_as_typed(world: Any) -> None:
    """master_tab_scenarios 의 별표 이름 · 배치 잠김 표지 — 남이 그 가정 시나리오에 다른 배치를
    저장한 낡은 쌍을 열면 머리 표지 「일정 잠김」(풍선 낡음 글)과 「배치 잠김」(풍선: 무엇이 잠기나
    한 문장 + 까닭 둘째 문장)이 서고, 비가동 「선택 행 삭제」 풍선 · 표 잠금 글에 이름이 그대로
    실린다(새 화면은 평문이라 별표를 막을 것이 없다 — 기울지 않음)."""
    app, repository = world
    setup = _clone(repository, "E2E*가정*A")
    pair = _pair(repository, setup)
    _their_save(repository, setup, "X좌표", 70.0)

    opened = _open(app, pair)
    marks = opened["marks"]
    stale = marks["stale"]
    assert (stale["icon"], stale["text"]) == ("lock_clock", "일정 잠김")
    assert "「E2E*가정*A」 r2가 더 새롭습니다" in stale["help"], stale
    assert "「저장 전 변경」 에서 되돌려야" in stale["help"] and "\\" not in stale["help"]
    # 「배치 잠김」 표지는 머리 줄 재료(layout — mark · lock 풍선)가 싣는다.
    layout = opened["layout"]
    assert layout["mode"] == "locked", layout
    assert (layout["mark"]["icon"], layout["mark"]["text"]) == ("lock", "배치 잠김")
    assert layout["lock"].startswith(LAYOUT_LOCK_HELP + " "), layout
    assert "잠겨 있어 있던" not in layout["lock"] and layout["lock"].count(" — ") == 1
    assert "「E2E*가정*A」 r2에 다른 배치가 저장됐습니다 — 배치를 고치려면 최신" in layout["lock"]
    assert "가 더 새롭습니다" in opened["grid"]["lockReasons"]["stale"]
    status, table, _ = _call(
        app, "GET", f"/equipment/drafts/{opened['draft_id']}/tables/downtime", eq=pair
    )
    assert status == 200, table
    lock = table["data"]["table"]["deleteLock"]
    assert "지울 수 없습니다" in lock and "「E2E*가정*A」" in lock, lock

    # 최신을 들면 두 표지가 없다(늘 서 있는 칸 안 — 값이 아니라 조건이 있을 때만).
    latest = _open(app, _pair(repository, setup))
    assert latest["marks"] == {"stale": None, "inactive": [], "loadLatest": None}
    assert latest["layout"]["mark"] is None and latest["layout"]["lock"] is None, latest["layout"]


# -------------------- 출납과 저장 누름(같은 회차)
def test_an_op_sent_right_before_the_save_is_saved_with_it(world: Any) -> None:
    """master_tab_scenarios 의 「출납과 「리비전 저장」 누름이 한 회차」 — 새 판은 칸 op 를 한 줄로
    보내고 저장은 그 줄 뒤에 간다(화면 `queue`). 서버는 받은 차례대로 얹고 저장해 그 칸이 새
    리비전에 든다."""
    app, repository = world
    opened = _open(app, None)
    _ops(app, opened["draft_id"], None, _cell("EQ-01", "담당자", "같은 회차"))
    status, saved, _ = _call(
        app, "POST", f"/equipment/drafts/{opened['draft_id']}/save", {"note": ""}
    )
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert len(repository.list_revisions()) == 2
    assert _session(repository).equipment.set_index("설비명").loc["EQ-01", "담당자"] == "같은 회차"


# -------------------- 낡기 전에 고친 일정 칸(세 저장 길)
def _stale_edits(app: Any, repository: DuckDBEquipmentRepository) -> tuple[str, str, str]:
    """가정 시나리오 최신을 든 탭이 시나리오 메모 · 배치(X좌표) · 공통(설비이력) 칸을 고친 뒤 남이
    그 시나리오 일정만 저장해 낡은 쌍이 된다(`test_equipment_save_preflight._stale` — 배치 지문
    그대로)."""
    setup = _clone(repository, "셋업 실무")
    pair = _pair(repository, setup)
    opened = _open(app, pair)
    _ops(
        app,
        opened["draft_id"],
        pair,
        _cell("EQ-01", "시나리오 메모", "낡기 전 메모"),
        _cell("EQ-01", "X좌표", "41"),
        _cell("EQ-01", "설비이력", "공통 이력"),
    )
    _their_save(repository, setup, "Qual일정", "2026-09-01")
    return setup, pair, str(opened["draft_id"])


def test_scenario_cells_edited_before_going_stale_block_the_tab_save_with_a_way_out(
    world: Any,
) -> None:
    """master_tab_scenarios · save_preflight 의 탭 갈래 — 편집본을 연 뒤 낡은 쌍이 되면 「저장하기
    전에 고칠 것」 에 버려질 칸 줄(탭 꼴 — 평문 이름)이 서고 머리 「일정 잠김」 풍선이 되돌리는 길을
    말한다. 「리비전 저장」 은 「오류 n개를 고쳐야 저장됩니다」 로 쓰지 않는다(저장소의 「다른
    사용자가 먼저 …」 로 공통 칸까지 지지 않는다). 그 칸을 되돌리면 공통 칸은 저장된다."""
    app, repository = world
    _setup, pair, draft_id = _stale_edits(app, repository)
    line = STALE_SCENARIO_EDITS_TAB.format(cells=1, units=1, spots=SPOTS)
    assert CORE in line and WAY_OUT in line

    # 낡은 뒤 첫 누름이 「리비전 저장」 — 쓰지 않고, 그 답이 고칠 것 줄 · 머리 표지를 싣는다.
    before = len(repository.list_revisions())
    status, refused, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""}, eq=pair
    )
    assert status == 200 and refused["data"]["saved"] is False, refused
    assert "고쳐야 저장됩니다" in refused["data"]["message"], refused
    assert "다른 사용자가 먼저" not in refused["data"]["message"]
    view = refused["data"]["view"]
    assert any(line in text for text in _errors(view["changes"])), view["changes"]
    assert "「저장 전 변경」 에서 되돌려야" in view["marks"]["stale"]["help"]
    assert len(repository.list_revisions()) == before

    reopened = _open(app, pair)
    assert reopened["draft_id"] == draft_id
    assert any(line in text for text in _errors(reopened["changes"])), reopened["changes"]

    reverted = _ops(app, draft_id, pair, {"op": "revert", "id": "s:EQ-01", "col": "시나리오 메모"})
    assert not any(line in text for text in _errors(reverted["changes"])), reverted["changes"]
    status, saved, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""}, eq=pair
    )
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert len(repository.list_revisions()) == before + 1
    common = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    assert common.set_index("설비명").loc["EQ-01", "설비이력"] == "공통 이력"


def test_the_stale_refusal_carries_the_load_latest_button_until_those_cells_are_reverted(
    world: Any,
) -> None:
    """지금 `_render_save_section` — 낡은 세션의 낡기 전 편집(버려질 칸)이 저장을 막는 동안 저장
    단추 곁에 「최신 rN 불러오기(변경 버림)」(그 설비 시나리오 최신 일정 리비전 · 풍선)이 선다. 그
    칸을 되돌려 막는 줄이 없으면 서지 않는다(공통 칸 고침만 남아도 — 저장이 된다)."""
    from capa_simulation.components.equipment_scenario_status import load_latest_label

    app, repository = world
    setup, pair, draft_id = _stale_edits(app, repository)
    status, refused, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""}, eq=pair
    )
    assert status == 200 and refused["data"]["saved"] is False, refused
    latest = refused["data"]["view"]["marks"]["loadLatest"]
    scenario = _scenario(repository, setup)
    number = scenario.latest_revision_no
    assert latest is not None and number is not None, refused["data"]["view"]["marks"]
    assert latest["label"] == load_latest_label(number) == f"최신 r{number} 불러오기(변경 버림)"
    assert latest["scenario_id"] == scenario.equipment_scenario_id
    assert latest["schedule_revision_id"] == scenario.latest_schedule_revision_id
    assert latest["help"] == equipment_drafts.LOAD_LATEST_HELP.format(latest_no=number)
    assert _open(app, pair)["marks"]["loadLatest"] == latest

    reverted = _ops(app, draft_id, pair, {"op": "revert", "id": "s:EQ-01", "col": "시나리오 메모"})
    reverted = _ops(app, draft_id, pair, {"op": "revert", "id": "s:EQ-01", "col": "X좌표"})
    assert reverted["marks"]["stale"] is not None and reverted["marks"]["loadLatest"] is None


def test_an_op_after_going_stale_brings_the_marks_and_the_locks_without_a_reopen(
    world: Any,
) -> None:
    """같은 편집본에 남은 화면 — 낡은 뒤 첫 op 답이 머리 표지 · 고칠 것 줄 · 잠긴 줄(시나리오 칸
    잠금)을 함께 싣는다(지금 앱은 다음 회차가 표 전체를 다시 그린다)."""
    app, repository = world
    setup = _clone(repository, "셋업 실무")
    pair = _pair(repository, setup)
    draft_id = str(_open(app, pair)["draft_id"])
    status, loaded, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"}, eq=pair
    )
    assert status == 200 and len(loaded["data"]["grid"]["rows"]) == 2, loaded
    _ops(app, draft_id, pair, _cell("EQ-01", "시나리오 메모", "낡기 전 메모"))
    _their_save(repository, setup, "Qual일정", "2026-09-01")
    reply = _ops(app, draft_id, pair, _cell("EQ-02", "담당자", "낡은 뒤 고침"))
    assert reply["marks"]["stale"] is not None
    line = STALE_SCENARIO_EDITS_TAB.format(cells=1, units=1, spots=SPOTS)
    assert any(line in text for text in _errors(reply["changes"]))
    assert {row["id"] for row in reply["rows"]} >= {"s:EQ-01", "s:EQ-02"}, reply["rows"]


def _stale_alert(app: Any, eq: str | None) -> bool:
    """가용설비 보기 알림 덩이의 낡은 세션 상태 알림(EQ-19)이 열려 있나."""
    status, view, _ = _call(app, "GET", "/views/available-equipment", eq=eq)
    assert status == 200, view
    items = view["data"]["blocks"]["available_equipment_status/alerts"]["items"]
    return any(note["code"] == "EQ-19" and note["active"] for note in items)


def test_a_pair_picked_after_opening_the_default_goes_stale_on_their_schedule_save(
    world: Any,
) -> None:
    """기본 세션으로 표를 연 탭이 팝업으로 같은 저장본의 쌍(「운영 일정」 최신)을 고르면 같은
    편집본 번호를 받는다 — 그 편집본은 그 쌍을 든다. 남이 그 시나리오 일정만 저장하면(공식 지정
    동반 — 공통 대장 그대로) 지금 앱처럼 낡은 세션이다: 「일정 잠김」 · 버려질 칸 줄 · 저장은
    「오류 1개」 로 막고 편집 · 불러온 줄을 남긴다(저장소의 「다른 사용자가 먼저 …」 로 지지
    않는다)."""
    app, repository = world
    first = _open(app, None)
    pair = _pair(repository, OPERATIONS)
    opened = _open(app, pair)
    assert opened["draft_id"] == first["draft_id"]
    draft_id = str(opened["draft_id"])
    status, loaded, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"}, eq=pair
    )
    assert status == 200 and len(loaded["data"]["grid"]["rows"]) == 2, loaded
    _ops(
        app,
        draft_id,
        pair,
        _cell("EQ-01", "시나리오 메모", "낡기 전 메모"),
        _cell("EQ-01", "담당자", "A 담당"),
    )
    _their_save(repository, OPERATIONS, "시나리오 메모", "남의 메모")
    assert _stale_alert(app, pair)

    status, view, _ = _call(app, "GET", f"/equipment/drafts/{draft_id}", eq=pair)
    assert status == 200, view
    data = view["data"]
    assert data["marks"]["stale"] is not None, data["marks"]
    line = STALE_SCENARIO_EDITS_TAB.format(cells=1, units=1, spots=SPOTS)
    assert any(line in text for text in _errors(data["changes"])), data["changes"]
    before = len(repository.list_revisions())
    status, refused, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""}, eq=pair
    )
    assert status == 200 and refused["data"]["saved"] is False, refused
    assert "고쳐야 저장됩니다" in refused["data"]["message"], refused
    kept = refused["data"]["view"]
    assert kept["summary"]["pending"] == 2 and len(kept["grid"]["rows"]) == 2, kept["summary"]
    assert len(repository.list_revisions()) == before


def test_a_default_session_tab_with_edits_goes_stale_on_their_official_schedule_save(
    world: Any,
) -> None:
    """쌍 없이(새 세션 기본값) 표를 연 탭이 칸을 고친 뒤 남이 공식 「운영 일정」 의 시나리오 칸만
    저장하면(공식 지정 동반 — 기본값이 새 리비전으로 옮음) 지금 앱처럼 그 탭은 편집이 선 쌍에 남아
    낡은 세션이다(지금 앱은 세션이 처음 고정한 쌍 그대로): 쌍 머리 없는 요청이 그 쌍으로 읽혀
    「일정 잠김」 · 버려질 칸 줄 · EQ-19 가 서고, 저장은 「오류 1개」 로 막고 편집 · 불러온 줄을
    남긴다(공통 대장 다시 열기로 버리지 않는다). 껍데기 상태가 그 쌍을 알려 화면이 든다. 남의 저장
    전에는 쌍 머리 없는 요청이 기본값 그대로다."""
    app, repository = world
    old = _pair(repository, OPERATIONS)
    draft_id = str(_open(app, None)["draft_id"])
    status, loaded, _ = _call(app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"})
    assert status == 200 and len(loaded["data"]["grid"]["rows"]) == 2, loaded
    _ops(
        app,
        draft_id,
        None,
        _cell("EQ-01", "시나리오 메모", "낡기 전 메모"),
        _cell("EQ-01", "담당자", "A 담당"),
    )
    status, shell, _ = _call(app, "GET", "/shell/status")
    assert status == 200 and shell["data"]["drafts"]["equipment_pair"] is None, shell["data"]
    _their_save(repository, OPERATIONS, "시나리오 메모", "남의 메모")

    status, view, headers = _call(app, "GET", f"/equipment/drafts/{draft_id}")
    assert status == 200, view
    # 그 쌍으로 읽은 응답이 쌍 옮김 머리(알림 표지 없음)를 실어 화면이 곧 그 쌍을 든다.
    assert headers.get("x-capa-eq-moved") == old and "x-capa-eq-moved-note" not in headers
    data = view["data"]
    assert data["draft_id"] == draft_id and data["notice"] is None, data["notice"]
    assert data["marks"]["stale"] is not None, data["marks"]
    line = STALE_SCENARIO_EDITS_TAB.format(cells=1, units=1, spots=SPOTS)
    assert any(line in text for text in _errors(data["changes"])), data["changes"]
    assert _stale_alert(app, None)
    status, shell, _ = _call(app, "GET", "/shell/status")
    scenario, revision = old.split(":")
    assert shell["data"]["drafts"]["equipment_pair"] == {"scenario": scenario, "revision": revision}

    before = len(repository.list_revisions())
    status, refused, _ = _call(app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""})
    assert status == 200 and refused["data"]["saved"] is False, refused
    assert "고쳐야 저장됩니다" in refused["data"]["message"], refused
    kept = refused["data"]["view"]
    assert kept["summary"]["pending"] == 2 and len(kept["grid"]["rows"]) == 2, kept["summary"]
    assert len(repository.list_revisions()) == before
    # 화면이 그 쌍을 들면 같은 편집본이다.
    again = _open(app, old)
    assert again["draft_id"] == draft_id and again["marks"]["stale"] is not None
    # 「모두 버리기」 뒤에도 그 쌍(r1 · 낡음)에 남는다 — 표와 껍데기 상태가 같은 리비전을
    # 말한다(지금 앱은 최신을 불러오기 전까지 고정한 쌍).
    status, discarded, _ = _call(app, "POST", f"/equipment/drafts/{draft_id}/discard", {}, eq=old)
    assert status == 200 and discarded["data"]["summary"]["pending"] == 0, discarded
    assert discarded["data"]["session"]["revision_no"] == 1, discarded["data"]["session"]
    assert discarded["data"]["session"]["stale"] is True
    status, shell, _ = _call(app, "GET", "/shell/status", eq=old)
    assert status == 200 and "r1" in shell["data"]["equipment_row"]["value"], shell["data"]
    assert _stale_alert(app, old)


def test_a_fab_only_draft_left_by_an_own_save_does_not_pin_the_old_revision(world: Any) -> None:
    """쌍 없이 고친 탭은 그 편집이 선 쌍을 적는데(`draft_life._default_pin`), 저장 안 한 설비 편집이
    있을 때만이다 — 제 저장 뒤 FAB 대기분만 남긴 편집본(지금 `_cleared` 꼴 — 옛 저장본을 든 채)은
    그 탭을 옛 리비전에 붙들지 않는다(붙들면 제 저장 뒤 옛 리비전으로 읽힌다)."""
    from capa_simulation.api import space_draft

    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, _cell("EQ-01", "시나리오 메모", "제 메모"))
    held = space_draft.peek("", TAB)
    assert held is not None and held.unsaved()
    first = _pair(repository, OPERATIONS).split(":")
    assert draft_life._default_pin("", TAB) == (first[0], first[1])
    space_draft.STORE.put(("", TAB), space_draft._cleared(held, fab=object()))  # type: ignore[arg-type]
    assert draft_life._default_pin("", TAB) is None


def test_a_save_reopened_by_their_common_save_keeps_the_loaded_units(world: Any) -> None:
    """남이 공통 칸을 저장한 뒤 첫 「리비전 저장」 은 지금처럼 쓰지 않고 새 저장본으로 다시
    연다(편집 버림 · 알림) — 다시 연 표는 불러온 호기를 그대로 보인다(지금 앱은 고른 호기 목록이
    세션 칸에 남는다)."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    status, loaded, _ = _call(app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"})
    assert status == 200 and len(loaded["data"]["grid"]["rows"]) == 2, loaded
    _ops(app, draft_id, None, _cell("EQ-01", "담당자", "A 담당"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    status, answer, _ = _call(app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""})
    assert status == 200 and answer["data"]["saved"] is False, answer
    assert "다른 사용자가 먼저" in answer["data"]["message"], answer["data"]["message"]
    reopened = answer["data"]["draft"]
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    assert [row["id"] for row in reopened["grid"]["rows"]] == ["s:EQ-01", "s:EQ-02"]


@pytest.mark.parametrize("scenario", ["setup", OPERATIONS])
def test_an_own_schedule_save_on_a_pinned_pair_reopens_on_the_new_revision(
    world: Any, scenario: str
) -> None:
    """팝업으로 고정한 쌍에서 시나리오 칸을 고쳐 「리비전 저장」 하면 새 리비전(follow)으로 다시 연
    편집본을 싣는다 — 낡은 세션 표지가 없고 불러온 줄이 남는다. 화면이 그 쌍을 들고 다시 열면 같은
    편집본(같은 줄)이고, 새 쌍의 보기에는 EQ-19 가 없다(지금 앱은 저장한 세션이 새 리비전으로)."""
    app, repository = world
    target = _clone(repository, "셋업 가속안") if scenario == "setup" else OPERATIONS
    pair = _pair(repository, target)
    draft_id = str(_open(app, pair)["draft_id"])
    status, loaded, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"}, eq=pair
    )
    assert status == 200 and len(loaded["data"]["grid"]["rows"]) == 2, loaded
    _ops(app, draft_id, pair, _cell("EQ-01", "시나리오 메모", "내 메모"))
    status, saved, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""}, eq=pair
    )
    assert status == 200 and saved["data"]["saved"] is True, saved
    follow = saved["data"]["follow"]
    assert follow is not None and follow["scenario_id"] == target, follow
    after = f"{follow['scenario_id']}:{follow['schedule_revision_id']}"
    assert after == _pair(repository, target)
    reopened = saved["data"]["draft"]
    assert reopened["marks"]["stale"] is None, reopened["marks"]
    assert reopened["session"]["stale"] is False, reopened["session"]
    assert len(reopened["grid"]["rows"]) == 2
    assert not _stale_alert(app, after)
    again = _open(app, after)
    assert again["draft_id"] == reopened["draft_id"]
    assert len(again["grid"]["rows"]) == 2 and again["marks"]["stale"] is None


def test_the_sidebar_popup_save_refuses_with_the_same_judgement(world: Any) -> None:
    """save_preflight 의 팝업 갈래 — 같은 판정(표 밖 꼴 — 「가용설비 현황 › 설비 마스터 「저장 전
    변경」 에서」)으로 쓰기 전에 멈추고 그 글은 알림창으로 간다(거절 꼴 `refused`). 저장 구획에도
    같은 줄과 「최신 rN 불러오기(변경 버림)」 이 선다."""
    app, repository = world
    _setup, pair, _draft = _stale_edits(app, repository)
    line = STALE_SCENARIO_EDITS_ELSEWHERE.format(cells=1, units=1, spots=SPOTS)
    assert CORE in line and WAY_OUT in line
    status, popup, _ = _call(
        app, "GET", "/equipment-scenarios/popup?screen=available_equipment_status", eq=pair
    )
    assert status == 200 and popup["data"]["save"]["refusal"] == line, popup["data"]["save"]
    assert popup["data"]["save"]["load_latest"]["label"] == "최신 r2 불러오기(변경 버림)"
    before = len(repository.list_revisions())
    status, answer, _ = _call(app, "POST", "/equipment-scenarios/save", {"note": ""}, eq=pair)
    assert status == 200, answer
    assert answer["data"]["refused"]["message"] == f"저장하지 못했습니다: {line}"
    assert len(repository.list_revisions()) == before


def test_a_stale_space_save_still_writes_the_pending_fab_layout(world: Any) -> None:
    """save_preflight 의 Space 갈래 — FAB 전체 배치 대기분(공식 쌍에서 적용한 뒤 가정 시나리오를
    불러와도 남음 — FAB 편집은 공식에서만)은 설비 저장 거절 앞에서 쓰고(별도 쓰기), 설비 쪽은 같은
    판정 글로 멈춘다(「S.PKG FAB 전체 배치는 저장했지만 …」). 설비 리비전은 그대로다."""
    app, repository = world
    status, fab, _ = _call(app, "GET", "/space/fab/editor")
    assert status == 200, fab
    editor = fab["data"]["editor"]["data"]
    canvas = editor.get("canvas") if isinstance(editor.get("canvas"), dict) else {}
    body = {
        "epoch": editor["epoch"],
        "canvas": {"width": 120, "height": canvas.get("height", 100)},
        "marks": None,
    }
    status, applied, _ = _call(app, "POST", "/space/fab/apply", body)
    assert status == 200 and applied["data"]["accepted"] is True, applied
    _setup, pair, _draft = _stale_edits(app, repository)
    status, space, _ = _call(app, "GET", "/space/draft", eq=pair)
    assert status == 200 and "S.PKG FAB 전체 배치" in json.dumps(space["data"], ensure_ascii=False)
    before = len(repository.list_revisions())
    status, answer, _ = _call(app, "POST", "/space/draft/save", {"note": ""}, eq=pair)
    assert status == 200, answer
    text = json.dumps(answer["data"], ensure_ascii=False)
    line = STALE_SCENARIO_EDITS_ELSEWHERE.format(cells=1, units=1, spots=SPOTS)
    assert "S.PKG FAB 전체 배치는 저장했지만 설비·층 배치는 저장하지 못했습니다" in text, text
    assert line in text and "다른 사용자가 먼저" not in text, text
    profile = repository.load_fab_layout_profile()
    assert profile is not None and profile.canvas_width == 120
    assert len(repository.list_revisions()) == before


# -------------------- 같은 누름의 둘째 요청(세 저장 길)
_SAVE_PATHS = {
    "master": "/equipment/drafts/{draft_id}/save",
    "popup": "/equipment-scenarios/save",
    "space": "/space/draft/save",
}


def _counted_equipment_saves(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """저장소 설비 쓰기(`save_equipment`)를 부른 수 — 쓰기 시도마다 한 칸."""
    calls: list[str] = []
    original = DuckDBEquipmentRepository.save_equipment

    def counted(self: DuckDBEquipmentRepository, request: Any) -> Any:
        calls.append(request.equipment_scenario_id)
        return original(self, request)

    monkeypatch.setattr(DuckDBEquipmentRepository, "save_equipment", counted)
    return calls


@pytest.mark.parametrize("window", sorted(_SAVE_PATHS))
def test_a_second_request_of_the_same_save_press_writes_once(
    world: Any, window: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """save_preflight 의 「제 저장 판정」 몫 — 세 저장 창구(설비 마스터 「리비전 저장」 · 사이드바
    팝업 · Space 「배치 저장」)는 탭 잠금 안에서 저장한 편집본을 걷는다. 같은 누름이 열쇠 없이 한
    번 더 와도(Space 는 열쇠를 싣지 않는다) 저장소 설비 쓰기는 한 번이고, 둘째 답은 제 저장을
    「다른 사용자가 먼저 저장」 으로 알리지 않는다(지금 앱 `save_once` 가 막던 일 — 2026-10-26
    E2E)."""
    app, repository = world
    calls = _counted_equipment_saves(monkeypatch)
    opened = _open(app, None)
    _ops(app, opened["draft_id"], None, _cell("EQ-01", "담당자", "두 번 누름"))
    before = len(repository.list_revisions())
    path = _SAVE_PATHS[window].format(draft_id=opened["draft_id"])

    first = _call(app, "POST", path, {"note": ""})
    second = _call(app, "POST", path, {"note": ""})

    assert first[0] == 200 and "공통 대장 r2" in json.dumps(first[1], ensure_ascii=False), first
    assert len(calls) == 1, calls
    assert len(repository.list_revisions()) == before + 1
    text = json.dumps(second[1], ensure_ascii=False)
    assert "다른 사용자가 먼저" not in text and "저장했습니다" not in text, text
    assert '"saved": true' not in text, text


@pytest.mark.parametrize("window", ["master", "popup"])
def test_a_resent_save_with_the_same_key_gets_the_first_answer(
    world: Any, window: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """열쇠를 싣는 두 저장 창구(설비 마스터 · 팝업)는 같은 `Idempotency-Key` 의 둘째 요청에 쓰지
    않고 첫 답을 그대로 준다(write_gate — 쓰기 장부 `SAME_KEY`)."""
    app, repository = world
    calls = _counted_equipment_saves(monkeypatch)
    opened = _open(app, None)
    _ops(app, opened["draft_id"], None, _cell("EQ-01", "담당자", "다시 보냄"))
    path = _SAVE_PATHS[window].format(draft_id=opened["draft_id"])
    headers = {
        "x-capa-tab": TAB,
        "content-type": "application/json",
        "idempotency-key": "k-resent-save-0001",
    }

    answers = [
        http(app, "POST", f"/api/v1{path}", headers=headers, body=b'{"note": ""}') for _ in range(2)
    ]

    assert [answer.status for answer in answers] == [200, 200]
    first, second = (json.loads(answer.body)["data"] for answer in answers)
    assert second == first and first["saved"] is True, (first, second)
    assert len(calls) == 1, calls
    assert len(repository.list_revisions()) == 2


@pytest.mark.parametrize("window", sorted(_SAVE_PATHS))
def test_a_second_request_arriving_during_the_first_save_writes_once(
    world: Any, window: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 누름의 둘째 요청이 첫 요청의 저장소 쓰기 **도중에** 와도 설비 쓰기는 한 번이다. 둘째는
    첫 쓰기가 끝나기 전에 답하지 않고, 제 저장을 「다른 사용자가 먼저 저장」 으로 알리지 않는다."""
    app, repository = world
    calls: list[str] = []
    entered = threading.Event()
    release = threading.Event()
    original = DuckDBEquipmentRepository.save_equipment

    def held(self: DuckDBEquipmentRepository, request: Any) -> Any:
        calls.append(request.equipment_scenario_id)
        entered.set()
        release.wait(30)
        return original(self, request)

    monkeypatch.setattr(DuckDBEquipmentRepository, "save_equipment", held)
    opened = _open(app, None)
    _ops(app, opened["draft_id"], None, _cell("EQ-01", "담당자", "겹친 누름"))
    before = len(repository.list_revisions())
    path = _SAVE_PATHS[window].format(draft_id=opened["draft_id"])
    answers: dict[str, tuple[Any, ...]] = {}

    def send(name: str) -> None:
        answers[name] = _call(app, "POST", path, {"note": ""})

    first = threading.Thread(target=send, args=("first",))
    first.start()
    try:
        assert entered.wait(30)
        second = threading.Thread(target=send, args=("second",))
        second.start()
        time.sleep(0.5)
        assert second.is_alive()  # 첫 쓰기가 끝나기 전에는 답하지 않는다
    finally:
        release.set()
    first.join(60)
    second.join(60)

    assert "공통 대장 r2" in json.dumps(answers["first"][1], ensure_ascii=False), answers
    assert len(calls) == 1, calls
    assert len(repository.list_revisions()) == before + 1
    text = json.dumps(answers["second"][1], ensure_ascii=False)
    assert "다른 사용자가 먼저" not in text and "저장했습니다" not in text, text
    assert '"saved": true' not in text, text


# -------------------- 고정 쌍이 합쳐지지 않음(세션 이동)
def _their_unmergeable_saves(repository: DuckDBEquipmentRepository) -> None:
    """`test_equipment_unsaved_mark._their_unmergeable_saves` — 「운영 일정」 r1 을 지금 공통 대장과
    합칠 수 없게 한다(일정에서 EQ-02 Qual일정을 비운 r2 뒤 공통에서 Qual상태를 비움)."""
    _their_save(repository, OPERATIONS, "Qual일정", None)
    _their_save(repository, OPERATIONS, "Qual상태", None)


def test_a_pinned_pair_that_no_longer_merges_moves_drops_the_edit_and_says_so(
    world: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """unsaved_mark 의 세션 이동 — 남의 저장으로 고정 쌍이 합쳐지지 않으면 화면이 멈추지 않고(지금
    앱처럼) 그 시나리오 최신으로 옮겨 연다: 응답 머리가 옮긴 쌍과 SB-14 표지(「… 저장하지 않은 설비
    편집은 버렸습니다.」)를 싣고, 그 탭 편집본은 버려 미저장 표지 · 변경 칩이 걷힌다. 같은 옛 쌍의
    다음 요청도 같은 옮김(같은 id)이다."""
    from capa_simulation import equipment_scenario_activation as activation
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_scenario_catalog,
        load_merged_equipment_snapshot,
    )
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible

    app, repository = world
    old = _pair(repository, OPERATIONS)
    opened = _open(app, old)
    reply = _ops(app, opened["draft_id"], old, _cell("EQ-01", "담당자", "담당Z"))
    assert reply["summary"]["pending"] == 1
    _their_unmergeable_saves(repository)

    status, view, headers = _call(app, "GET", "/views/available-equipment", eq=old)
    assert status == 200, view
    new = _pair(repository, OPERATIONS)
    assert headers["x-capa-eq-moved"] == new
    note = json.loads(unquote(headers["x-capa-eq-moved-note"]))
    assert note["code"] == "SB-14" and note["kind"] == "event", note
    assert note["full"].endswith(" 저장하지 않은 설비 편집은 버렸습니다."), note
    assert (
        "「운영 일정」 r1을 지금 공통 대장과 합칠 수 없어 「운영 일정」 r2로 열었습니다"
        in note["full"]
    )

    # 지금 앱 글과 같다(같은 이동 · 버림이 있었던 회차 — 버림만 대역).
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    catalog = load_equipment_scenario_catalog(database)
    common = latest_equipment_revision_id(database)
    assert common is not None
    scenario = catalog.scenario(OPERATIONS)
    pinned = old.split(":")[1]
    with pytest.raises(EquipmentScenarioIncompatible) as caught:
        load_merged_equipment_snapshot(database, common, pinned)
    monkeypatch.setattr(activation, "discard_drafts_for_session_move", lambda: (True, True))
    current = activation._move_after_incompatible(
        database, catalog, common, scenario, pinned, caught.value
    )
    assert current[3] == note["full"]

    # 같은 옛 쌍의 다른 요청 — 같은 옮김 · 같은 표지 id, 편집본은 옮긴 쌍의 것이라 다시 버리지
    # 않는다.
    status, again, again_headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)
    assert status == 200 and again["data"]["summary"]["pending"] == 0, again
    assert again_headers["x-capa-eq-moved"] == new
    assert json.loads(unquote(again_headers["x-capa-eq-moved-note"]))["id"] == note["id"]
    # 화면이 옮긴 쌍을 들면 머리가 없고 미저장 표지 · 변경 칩이 걷혀 있다.
    status, unsaved, moved_headers = _call(app, "GET", "/equipment-scenarios/unsaved", eq=new)
    assert status == 200 and unsaved["data"]["unsaved"] is False, unsaved
    assert "x-capa-eq-moved" not in moved_headers
    status, changes, _ = _call(app, "GET", "/shell/changes", eq=new)
    assert not any(item["text"] == "설비 편집 저장 안 함" for item in changes["data"]["items"])
    status, popup, _ = _call(
        app, "GET", "/equipment-scenarios/popup?screen=available_equipment_status", eq=old
    )
    assert status == 200, popup


def test_a_moved_pair_keeps_edits_made_after_the_move(world: Any) -> None:
    """옮긴 뒤 새 쌍에서 고친 편집은 늦게 온 옛 쌍 요청이 버리지 않는다(버리기는 옛 쌍 편집본만)."""
    app, repository = world
    old = _pair(repository, OPERATIONS)
    opened = _open(app, old)
    _ops(app, opened["draft_id"], old, _cell("EQ-01", "담당자", "담당Z"))
    _their_unmergeable_saves(repository)
    new = _pair(repository, OPERATIONS)
    status, _view, headers = _call(app, "GET", "/views/available-equipment", eq=old)
    assert status == 200 and headers["x-capa-eq-moved"] == new
    moved = _open(app, new)
    _ops(app, moved["draft_id"], new, _cell("EQ-01", "담당자", "옮긴 뒤 고침"))
    status, late, headers = _call(app, "GET", "/views/available-equipment", eq=old)
    assert status == 200 and headers["x-capa-eq-moved"] == new
    assert _open(app, new)["summary"]["pending"] == 1


def _load_all(app: Any, draft_id: str, eq: str | None) -> list[str]:
    """전체 불러오기 — 표에 든 줄 id(차례 그대로)."""
    status, loaded, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all", "ids": []}, eq=eq
    )
    assert status == 200, loaded
    return [str(row["id"]) for row in loaded["data"]["grid"]["rows"]]


@pytest.mark.parametrize("first", ["ops", "downtime", "undo", "save", "downtime_get", "import_get"])
def test_an_edit_as_the_first_request_after_the_break_moves_without_rebuilding_the_old_pair(
    world: Any, first: str
) -> None:
    """옛 쌍 편집본에 남은 화면의 첫 요청이 쓰기(칸 op · 비가동 작은 편집표 넣기 · 한 단계
    되돌리기 · 리비전 저장)나 읽기(비가동 작은 편집표 고르기 · 「엑셀·CSV로 한꺼번에」 열기)여도
    옮김이 그 탭 편집본을 버린 뒤 옛 쌍 편집본을 다시 세우지 않는다.
    칸 op · 되돌리기 · 두 읽기는 거절 아닌 답(200 `draftMoved` — 화면이 옮긴 쌍으로 다시 열
    뿐 알리지 않는다, ES6 (가) — 지금 앱은 SB-14 하나로 끝내고 오류 줄 · 콘솔 409 가 없다)이고,
    「리비전 저장」 은 지금 앱 곧바로 누른 회차처럼 쓰지 않는 거절 글(「다른 사용자가 먼저 … 다시
    열었습니다(위 알림)」) + 옮긴 쌍으로 다시 연 표다. 머리가 옮긴 쌍을 싣는다. 옮긴 쌍으로 다시
    연 표는 미저장이 없고(옛 쌍 편집이 남아 409 unsaved_elsewhere 로 막히지 않는다) 불러온 목록을
    잇는다(지금 `GRID_LOADED_KEY`)."""
    app, repository = world
    old = _pair(repository, OPERATIONS)
    opened = _open(app, old)
    draft_id = str(opened["draft_id"])
    loaded = _load_all(app, draft_id, old)
    assert loaded
    _ops(app, draft_id, old, _cell("EQ-01", "담당자", "담당Z"))
    status, table, _ = _call(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime", eq=old)
    assert status == 200, table
    _their_unmergeable_saves(repository)
    new = _pair(repository, OPERATIONS)
    rows = [{"at": i, "cells": list(row)} for i, row in enumerate(table["data"]["table"]["rows"])]
    requests = {
        "ops": (
            "POST",
            f"/equipment/drafts/{draft_id}/ops",
            {"ops": [_cell("EQ-01", "담당자", "옛")]},
        ),
        "downtime": (
            "PUT",
            f"/equipment/drafts/{draft_id}/tables/downtime",
            {"rows": rows, "version": table["data"]["table"].get("version")},
        ),
        "undo": ("POST", f"/equipment/drafts/{draft_id}/undo", {}),
        "save": ("POST", f"/equipment/drafts/{draft_id}/save", {"note": ""}),
        "downtime_get": ("GET", f"/equipment/drafts/{draft_id}/tables/downtime", None),
        "import_get": ("GET", f"/equipment/drafts/{draft_id}/import", None),
    }
    method, path, body = requests[first]
    status, answer, headers = _call(app, method, path, body, eq=old)
    message = None
    if first == "downtime":
        # 작은 편집표 넣기는 세션을 다시 열지 않는다 — 옛 쌍 편집본에 얹히고 다음 요청의
        # 옮김이 버린다.
        assert status == 200, answer
    elif first == "save":
        data = answer["data"]
        assert status == 200 and data["saved"] is False and data["kind"] == "error", answer
        message = data["message"]
        assert message.startswith("다른 사용자가 먼저 공통 대장 r")
        assert "저장하지 않았습니다" in message
        assert "그 저장본으로 다시 열었습니다(위 알림)" in message
        assert data["draft"]["draft_id"] != draft_id
        assert [row["id"] for row in data["draft"]["grid"]["rows"]] == loaded
        assert data["draft"]["saveResult"] is None
        assert headers["x-capa-eq-moved"] == new
    else:
        assert status == 200 and answer["data"] == {equipment_drafts.MOVED_ANSWER: True}, answer
        assert headers["x-capa-eq-moved"] == new
        # 같은 줄에 먼저 선 옛 번호 요청(화면이 옮긴 쌍을 든 뒤)도 쓰지 않고 같은 답이다.
        status, again, _ = _call(app, method, path, body, eq=new)
        assert status == 200 and again["data"] == {equipment_drafts.MOVED_ANSWER: True}, again
    # 화면의 다음 요청(아직 옛 쌍)도 옮긴 쌍을 받는다.
    status, _view, headers = _call(app, "GET", "/views/available-equipment", eq=old)
    assert status == 200 and headers["x-capa-eq-moved"] == new
    note = json.loads(unquote(headers["x-capa-eq-moved-note"]))
    assert note["full"].endswith(" 저장하지 않은 설비 편집은 버렸습니다."), note
    reopened = _open(app, new)
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    assert [row["id"] for row in reopened["grid"]["rows"]] == loaded
    # 저장 거절 뒤 새 쌍으로 다시 선 표는 저장 구획 결과 줄을 한 번 잇는다(알림은 거절 답 한 번).
    expected = {"kind": "error", "text": message} if message else None
    assert reopened["saveResult"] == expected
    assert _open(app, new)["saveResult"] is None
    status, unsaved, _ = _call(app, "GET", "/equipment-scenarios/unsaved", eq=new)
    assert unsaved["data"]["unsaved"] is False
    # 쓴 것은 남의 두 저장뿐(공통은 Qual상태 저장 하나 — 처음 r1 에 더해 r2).
    assert len(repository.list_revisions()) == 2


def test_a_move_seen_first_by_another_request_keeps_the_loaded_list(world: Any) -> None:
    """남의 저장 뒤 쌍 옮김을 다른 요청(화면 값 · HOME 다녀오기)이 먼저 알아채도, 옮긴 쌍으로 새로
    여는 표는 앞 표의 불러온 목록을 잇는다(지금 앱 — 세션을 옮겨도 `GRID_LOADED_KEY` 가 남는다).
    그 사이 옛 번호로 온 화면 부름(작은 편집표 넣기 · 새 호기 확인 · 비가동 표 읽기)은 거절 아닌
    답(200 `draftMoved`)이다. 사람이 고른 다른 쌍(팝업 불러오기)은 잇지 않는다."""
    app, repository = world
    old = _pair(repository, OPERATIONS)
    opened = _open(app, old)
    draft_id = str(opened["draft_id"])
    loaded = _load_all(app, draft_id, old)
    assert loaded
    status, table, _ = _call(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime", eq=old)
    assert status == 200, table
    _their_unmergeable_saves(repository)
    new = _pair(repository, OPERATIONS)
    status, _view, headers = _call(app, "GET", "/views/available-equipment", eq=old)
    assert status == 200 and headers["x-capa-eq-moved"] == new
    rows = [{"at": i, "cells": list(row)} for i, row in enumerate(table["data"]["table"]["rows"])]
    late = (
        (
            "PUT",
            f"/equipment/drafts/{draft_id}/tables/downtime",
            {"rows": rows, "version": table["data"]["table"].get("version")},
        ),
        ("POST", f"/equipment/drafts/{draft_id}/new-unit/check", {"seq": 0, "values": []}),
    )
    for method, path, body in late:
        status, answer, _ = _call(app, method, path, body, eq=new)
        assert status == 200 and answer["data"] == {equipment_drafts.MOVED_ANSWER: True}, answer
    path = f"/equipment/drafts/{draft_id}/tables/downtime"
    status, read, _ = _call(app, "GET", path, eq=new)
    assert status == 200 and read["data"] == {equipment_drafts.MOVED_ANSWER: True}, read
    moved = _open(app, new)
    assert [row["id"] for row in moved["grid"]["rows"]] == loaded
    # 다른 설비 시나리오를 고르면(팝업 불러오기 — 미저장 없음) 불러온 목록을 잇지 않는다.
    other = _clone(repository, "가정 고르기")
    chosen = _open(app, _pair(repository, other))
    assert chosen["grid"]["rows"] == []


@pytest.mark.parametrize("first", ["downtime_get", "import_get", "files_get"])
def test_a_read_after_space_rebuilt_the_same_pair_answers_moved_not_refused(
    world: Any, first: str
) -> None:
    """같은 쌍에 남의 (합쳐지는) 저장이 온 뒤 Space 요청이 그 탭 설비 편집본을 먼저 다시 세우면,
    옛 번호로 온 설비 마스터의 첫 요청이 읽기(비가동 작은 편집표 고르기 · 「엑셀·CSV로 한꺼번에」
    열기 · 메뉴 「엑셀·CSV」 열기)여도 거절 아닌 답(200 `draftMoved` — 쌍은 그대로라 옮김 머리는
    없다)이다. 화면은 다시 열 뿐 알리지 않는다(ES6 (가) — 지금 앱은 오류 줄 · 콘솔 409 가 없다).
    다시 연 표는 새 번호다."""
    app, repository = world
    opened = _open(app, None)
    draft_id = str(opened["draft_id"])
    assert _load_all(app, draft_id, None)
    _ops(app, draft_id, None, _cell("EQ-01", "담당자", "A 담당"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    status, space, _ = _call(app, "GET", "/space/draft", None, eq=None)
    assert status == 200, space
    paths = {
        "downtime_get": f"/equipment/drafts/{draft_id}/tables/downtime",
        "import_get": f"/equipment/drafts/{draft_id}/import",
        "files_get": f"/equipment/files?draft={draft_id}",
    }
    status, answer, headers = _call(app, "GET", paths[first], None, eq=None)
    assert status == 200 and answer["data"] == {equipment_drafts.MOVED_ANSWER: True}, answer
    assert "x-capa-eq-moved" not in headers
    assert _open(app, None)["draft_id"] != draft_id


def test_a_pair_that_merges_again_is_not_moved_by_the_old_record(world: Any) -> None:
    """옮긴 뒤 그 옛 쌍이 다시 합쳐지면(남이 공통을 되돌림) 그 쌍을 다시 골라 연 편집본은 옛 옮김
    기록에 막히지 않는다(다시 합쳐진 요청이 기록을 걷는다)."""
    app, repository = world
    old = _pair(repository, OPERATIONS)
    status_before = _session(repository).equipment.set_index("설비명").loc["EQ-02", "Qual상태"]
    _open(app, old)
    _their_save(repository, OPERATIONS, "Qual일정", None)
    first = _session(repository)
    repository.save_equipment(
        _request(first, equipment=_set(first.equipment, "EQ-02", "Qual상태", None))
    )
    _forget()
    status, _view, headers = _call(app, "GET", "/views/available-equipment", eq=old)
    assert status == 200 and "x-capa-eq-moved" in headers
    back = _session(repository)
    repository.save_equipment(
        _request(back, equipment=_set(back.equipment, "EQ-02", "Qual상태", status_before))
    )
    _forget()
    status, reopened, headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)
    assert status == 200 and "x-capa-eq-moved" not in headers, reopened
    draft_id = reopened["data"]["draft_id"]
    status, reply, _ = _call(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/ops",
        {"ops": [_cell("EQ-01", "담당자", "다시")]},
        eq=old,
    )
    assert status == 200, reply


def test_a_long_move_note_is_cut_to_the_header_limit() -> None:
    """옮김 표지 머리는 상한(앞단 머리 버퍼) 안 — 까닭 글이 길면 전문만 말줄임한다."""
    from capa_simulation.api import pair_move

    note = {"id": "move-1", "code": "SB-14", "short": "짧은 글", "full": "가" * 2000}
    move = pair_move.Move(("s", "r1"), ("s", "r2"), note)
    headers = dict(move.header_values())
    encoded = headers[pair_move.MOVED_NOTE_HEADER]
    assert len(encoded) <= pair_move.NOTE_HEADER_LIMIT
    parsed = json.loads(unquote(encoded.decode("latin-1")))
    assert parsed["short"] == "짧은 글" and parsed["full"].endswith("…")


# -------------------- 새 호기 퍼짐(세 저장 길)
def _first_unit_draft(app: Any, draft_id: str, eq: str | None, name: str) -> list[str]:
    """첫 호기를 본뜬 새 호기 초안(자리 없이) — 일정 칸까지 같다(`_with_copy_of_first`)."""
    from capa_simulation.services.equipment_grid import COLUMN_INDEX

    status, loaded, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/load", {"ids": ["s:EQ-01"]}, eq=eq
    )
    assert status == 200, loaded
    row = next(row for row in loaded["data"]["grid"]["rows"] if row["id"] == "s:EQ-01")
    values = [("" if value is None else str(value)) for value in row["values"]]
    values[COLUMN_INDEX["설비명"]] = name
    for column in ("동", "층", "X좌표", "Y좌표"):
        values[COLUMN_INDEX[column]] = ""
    return values


def test_an_assumption_space_save_spreads_a_new_unit_to_the_official(world: Any) -> None:
    """new_unit 의 Space 갈래 — 가정 쌍에서 든 새 호기(EQ-09)를 Space 「배치 저장」 하면 다른 설비
    시나리오(공식)에도 같은 일정으로 들고 공식으로 발행한다(설비 마스터 탭 · 팝업과 같은 저장)."""
    app, repository = world
    setup = _clone(repository, "셋업 실무")
    pair = _pair(repository, setup)
    opened = _open(app, pair)
    draft_id = str(opened["draft_id"])
    values = _first_unit_draft(app, draft_id, pair, "EQ-09")
    added = _ops(app, draft_id, pair, {"op": "add", "draftSeq": 1, "draft": values})
    assert added["added"] == [["n:EQ-09", "EQ-09"]], added
    _ops(app, draft_id, pair, _cell("EQ-02", "X좌표", "70"))
    release = repository.latest_equipment_release()
    assert release is not None
    status, answer, _ = _call(app, "POST", "/space/draft/save", {"note": ""}, eq=pair)
    assert status == 200 and answer["data"]["saved"] is True, answer
    _forget()
    official = _session(repository, OPERATIONS)
    mine = _session(repository, setup)
    assert "EQ-09" in official.equipment["설비명"].tolist()
    assert official.unscheduled_units == frozenset() == mine.unscheduled_units
    for column in ("반입일정", "Qual일정"):
        assert (
            official.equipment.set_index("설비명").loc["EQ-09", column]
            == mine.equipment.set_index("설비명").loc["EQ-09", column]
        ), column
    after = repository.latest_equipment_release()
    assert after is not None and after.release_no == release.release_no + 1


def test_the_sidebar_popup_save_spreads_a_new_unit_and_counts_it(world: Any) -> None:
    """new_unit 의 팝업 갈래 — 팝업 「설비 데이터 저장」 도 새 호기를 다른 설비 시나리오에 함께 넣고
    결과 알림(알림창 · Alarm — 성공 꼴)이 그 대수를 적는다. 저장 전에 서던 「「새 호기」 칸에서 …」
    한 줄은 없다."""
    app, repository = world
    setup = _clone(repository, "셋업 실무")
    opened = _open(app, None)
    draft_id = str(opened["draft_id"])
    values = _first_unit_draft(app, draft_id, None, "EQ-09")
    _ops(app, draft_id, None, {"op": "add", "draftSeq": 1, "draft": values})
    status, popup, _ = _call(
        app, "GET", "/equipment-scenarios/popup?screen=available_equipment_status"
    )
    assert status == 200 and "「새 호기」 칸에서" not in json.dumps(popup, ensure_ascii=False)
    status, answer, _ = _call(app, "POST", "/equipment-scenarios/save", {"note": ""})
    assert status == 200 and answer["data"]["saved"] is True, answer
    notice = answer["data"]["notices"][0]
    assert notice["kind"] == "success" and "다른 설비 시나리오 1개에 호기 1대" in notice["text"]
    assert "「새 호기」 칸에서" not in notice["text"]
    _forget()
    other = _session(repository, setup)
    assert other.unscheduled_units == frozenset()
    assert "EQ-09" in other.equipment["설비명"].tolist()


# -------------------- 설비 시나리오 단추 등급
@pytest.mark.parametrize("grade", ["viewer", "editor", "manager", "developer"])
def test_the_equipment_scenario_buttons_follow_the_grade(world: Any, grade: str) -> None:
    """grade_ui_equip — 시나리오 관리 「설비 시나리오」 탭의 쓰기 단추(이름 · 되돌리기 · 새 시나리오
    · 리비전명)와 「공식으로 지정」 은 관리자부터, 「이 리비전 불러오기」 는 모든 등급(쓰기가 아니라
    고른 쌍이 합쳐지는지 보는 창구라 등급이 없다), 옛 배포 흔적 「이대로 이어 쓰기」 는 개발자만(그
    밖 등급은 값 한 줄)."""
    from test_equipment_scenario_publish_guard import _add_trace

    from capa_simulation.auth import grades, request_context

    app, repository = world
    setup = _clone(repository, "셋업 실무")
    _add_trace(repository.database_path, "old-deploy", 2)
    _forget()
    revision = _scenario(repository, setup).latest_schedule_revision_id
    held = grades.caller_source()
    try:
        grades.install_caller_source(lambda: grades.Caller(grade))
        status, tools, _ = _call(
            app, "GET", f"/equipment-scenarios/tools?scenario={setup}&revision={revision}"
        )
        assert status == 200, tools
        data = tools["data"]
        manager = grade in ("manager", "developer")
        assert data["can_change"] is manager and data["can_publish"] is manager
        assert (data["revision"]["restore"] is not None) is manager
        assert (data["revision"]["branch"] is not None) is manager
        assert (data["revision"]["publish"] is not None) is manager
        legacy = data["legacy"]
        assert legacy is not None
        assert (legacy["kind"] != "view") is (grade == "developer"), legacy
        status, loaded, _ = _call(
            app, "GET", f"/equipment-scenarios/activation?scenario={setup}&revision={revision}"
        )
        assert status == 200 and loaded["data"]["scenario_id"] == setup, loaded
    finally:
        grades.install_caller_source(held or request_context.api_caller)
