# Purpose: 저장 안 한 서버 편집본의 수명(버림 · 알림 · 이어 쓰기 · 설비 쌍 이어 쓰기)을 지킨다.

"""탭마다 든 서버 편집본의 수명(`api.draft_life` — 끝 검토 R3 (가)).

- 그 탭이 편집본을 마지막으로 고친 뒤 수명(시험은 기본 24시간 · 시계를 바꿔 낀다)이 지나면 다음
  요청이 처리기 **앞에서** 그 탭의 편집본을 모두 버린다 — 새로고침 이어 쓰기 · 다시 열기가 되살리지
  않는다. 수명 안이면 이어 쓴다.
- 버린 탭의 다음 껍데기 상태는 `GL-08` 꼴 사건 알림(고정 id)과 화면이 쥔 번호를 버리게 하는 표지를
  싣는다. 읽기는 시계를 밀지 않는다. 다른 탭은 그대로다. 닫힌 탭은 주기 훑기가 버린다.
- 시나리오 편집을 버린 탭은 불러온 기록도 지워, 다시 불러오기 전의 저장 · 복제가 서버가 다시 선 뒤와
  같은 글로 막힌다(편집 없이 서지 않음).
- 그 탭이 기본값 아닌 설비 시나리오 쌍에서 저장 안 한 설비 편집을 쥐었으면 쌍 머리 없는
  요청(새로고침 뒤)이 그 쌍으로 이어 쓰고 껍데기 상태가 그 쌍을 알린다 — 버린 뒤에는 기본값이다.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from test_equipment_availability import _baseline, _downtime, _equipment
from test_equipment_scenario_repository import OPERATIONS, _request, _session, _set, _with_unit

from capa_simulation import settings
from capa_simulation.api import (
    calc_entry,
    draft_life,
    equipment_drafts,
    equipment_tables,
    grid_drafts,
    production_plan,
    reference_data,
    scenario_edits,
)
from capa_simulation.api.host import EQUIPMENT_DB_NAME, create_host
from capa_simulation.api.space_draft import STORE
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_scenario_cache,
    clear_equipment_snapshot_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

TAB = "t-life-0001"
OTHER = "t-life-0002"
DAY = 24 * 3600.0
# 편집 표 마운트 이름 — 같은 초안을 다시 열어 고칠 때 op 차례(seq)가 겹치지 않게 마운트마다 새로.
_MOUNTS = itertools.count(1)


class Clock:
    """`draft_life._now` 대역 — 앞으로만 간다."""

    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _clear_books() -> None:
    production_plan.clear()
    scenario_edits.EDITS.clear()
    grid_drafts.BOOK.clear()
    equipment_drafts.BOOK.clear()
    equipment_tables.clear()
    STORE.clear()
    draft_life.clear()


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    monkeypatch.delenv(draft_life.TTL_ENV, raising=False)
    clock = Clock()
    monkeypatch.setattr(draft_life, "_now", clock)
    folder = tmp_path / "data"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    repository = DuckDBEquipmentRepository(folder / EQUIPMENT_DB_NAME)
    repository.initialize()
    repository.save_snapshot(_baseline(), _equipment(), _downtime(), note="처음")
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(
                _set(session.equipment, "EQ-02", "Qual일정", "2026-08-24"), "EQ-NEW", 70
            ),
        )
    )
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()
    _clear_books()
    app = create_host(tmp_path / "www", data_dir=folder)
    yield app, repository, clock
    _clear_books()
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()


def _call(
    app: Any,
    method: str,
    path: str,
    body: Any = None,
    *,
    tab: str = TAB,
    eq: str | None = None,
) -> tuple[int, Any]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    if eq:
        headers["x-capa-eq"] = eq
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _ok(app: Any, method: str, path: str, body: Any = None, **kw: Any) -> dict[str, Any]:
    status, reply = _call(app, method, path, body, **kw)
    assert status == 200, reply
    data: dict[str, Any] = reply["data"]
    return data


def _status(app: Any, query: str = "", **kw: Any) -> dict[str, Any]:
    return _ok(app, "GET", f"/shell/status{query}", **kw)


def _op(state: dict[str, Any], seq: int, value: Any) -> dict[str, Any]:
    shell = state["shell"]
    return {
        "seq": seq,
        "at": float(seq),
        "gen": state["gen"],
        "op": "write",
        "rows": [shell["keys"][0]],
        "cols": [shell["valueCols"][0]],
        "values": [[value]],
    }


def _reference_edit(app: Any, revision: str, value: float, *, tab: str = TAB) -> str:
    """기준 정보 가동률 표 첫 칸을 고쳐 그 탭 편집본에 적용한다 — 편집 표 초안 번호."""
    state = _ok(
        app,
        "POST",
        "/reference-data/grids",
        {"table": "RQ_RUN_RATE", "source": f"revision:{revision}"},
        tab=tab,
    )
    rev = _ok(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": f"m{next(_MOUNTS)}", "known_rev": state["rev"], "ops": [_op(state, 1, value)]},
        tab=tab,
    )["rev"]
    applied = _ok(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": rev},
        tab=tab,
    )
    assert applied["applied_now"] is True, applied
    return str(state["draft_id"])


def _tab_grids(tab: str) -> list[Any]:
    return [item for item in grid_drafts.BOOK._drafts.values() if item.handle.key.tab == tab]


def test_the_life_setting_reads_hours_in_one_place(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(draft_life.TTL_ENV, raising=False)
    assert draft_life.ttl_seconds() == DAY
    monkeypatch.setenv(draft_life.TTL_ENV, "0.5")
    assert draft_life.ttl_seconds() == 1800.0
    for broken in ("abc", "0", "-3"):
        monkeypatch.setenv(draft_life.TTL_ENV, broken)
        assert draft_life.ttl_seconds() == DAY
    assert [draft_life.span_text(value) for value in (DAY, 1800.0, 18.0, 5400.0)] == [
        "24시간",
        "30분",
        "18초",
        "1.5시간",
    ]


def test_the_served_api_carries_the_life_gate_inside_the_pair_gate() -> None:
    from capa_simulation.api.app import api_app

    layer: Any = api_app()
    seen: list[str] = []
    while layer is not None and len(seen) < 8:
        seen.append(type(layer).__name__)
        layer = getattr(layer, "app", None)
    assert seen.index("EquipmentPairGate") < seen.index("DraftLife"), seen


def test_a_tab_resumes_before_its_life_ends_and_starts_fresh_after(world: Any) -> None:
    app, _repository, clock = world
    official = str(_status(app)["meta"]["revision"])
    grid_id = _reference_edit(app, official, 0.41)
    held = scenario_edits.EDITS.slot("", TAB)
    assert held is not None and held.unsaved

    # 수명 안 — 읽기(껍데기 상태 · 이어 쓰기)는 시계를 밀지 않지만 편집본은 그대로 이어 쓴다.
    clock.advance(DAY - 60)
    resumed = _status(app, "?resume=")
    assert resumed["meta"]["source"] == f"draft:{held.edit_id}"
    assert resumed["drafts"] == {"expired": None, "equipment_pair": None}

    # 수명을 넘김 — 이어 쓰기 첫 상태가 처리기 앞에서 버리고 최신 공식버전 · 프리셋으로 선다.
    clock.advance(120)
    fresh = _status(app, "?resume=")
    assert fresh["meta"]["revision"] == official and fresh["meta"]["source"] == ""
    assert "미저장 변경" not in fresh["header"]["top"] + fresh["header"]["bottom"]
    expired = fresh["drafts"]["expired"]
    assert expired["families"] == ["scenario"] and expired["span"] == "24시간"
    # 버린 편집본 번호(시나리오 편집본 · 그 탭 편집 표 초안) — 화면 쓰기 문이 이 번호를 실은 쓰기만
    # 막는다(같은 꼴의 다른 번호 — VOC 글 id 등 — 는 그대로 나감).
    assert held.edit_id in expired["drafts"] and grid_id in expired["drafts"]
    notes = [note for note in fresh["blocks"]["shell/alerts"]["items"] if note["code"] == "GL-08"]
    assert notes == [
        {
            "id": expired["id"],
            "code": "GL-08",
            "kind": "event",
            "level": "check",
            "short": (
                "24시간 넘게 고치지 않아 저장하지 않은 고침을 버렸습니다 — 다시 불러온 뒤 "
                "편집하세요."
            ),
            "full": (
                "이 탭에서 24시간 넘게 고치지 않아 저장하지 않은 고침을 버렸습니다 — 시나리오 "
                "편집(기준 정보 · 생산 계획). 저장한 데이터는 그대로입니다. 다시 불러온 뒤 "
                "편집하세요."
            ),
            "cause": "마지막 고침 뒤 24시간이 지나 이 탭의 저장 안 한 편집본을 버림",
        }
    ]
    # 편집본 · 그 탭 편집 표 초안 · 연결 칸이 모두 비었다(버리기 창구와 같은 길).
    assert scenario_edits.EDITS.slot("", TAB) is None
    assert _tab_grids(TAB) == []
    assert grid_id not in reference_data._LINKS
    # 같은 기록은 잠시 다시 실린다(같은 id — 화면이 한 번만 띄운다) — 그 뒤에는 걷힌다.
    again = _status(app)
    assert again["drafts"]["expired"]["id"] == expired["id"]
    clock.advance(draft_life.TOLD_GRACE_SECONDS + 1)
    assert _status(app)["drafts"]["expired"] is None


def test_a_write_after_the_life_ends_does_not_revive_the_old_draft(world: Any) -> None:
    app, _repository, clock = world
    official = str(_status(app)["meta"]["revision"])
    _reference_edit(app, official, 0.42)
    old = scenario_edits.EDITS.slot("", TAB)
    assert old is not None
    clock.advance(DAY + 1)
    # 돌아온 탭의 첫 요청이 편집 화면 다시 열기(쓰기)여도 옛 편집본을 되살리지 않는다.
    opened = _ok(app, "POST", "/plan/workspaces", {"source": f"revision:{official}"})
    assert opened["unsaved"] is False and opened["ws"] != old.edit_id
    assert _status(app)["drafts"]["expired"]["families"] == ["scenario"]


def test_reads_do_not_extend_the_life_and_edits_do(world: Any) -> None:
    app, _repository, clock = world
    official = str(_status(app)["meta"]["revision"])
    _reference_edit(app, official, 0.43)
    for _ in range(3):
        clock.advance(DAY / 3 - 10)
        _status(app, f"?source=revision:{official}")
    clock.advance(60)
    assert scenario_edits.EDITS.slot("", TAB) is not None  # 아직 아무 요청도 넘김을 보지 않았다
    assert _status(app)["drafts"]["expired"]["families"] == ["scenario"]

    # 고침은 시계를 민다 — 하루 가까이 지나 한 번 더 고치면 그때부터 다시 하루다.
    _reference_edit(app, official, 0.44)
    clock.advance(DAY - 60)
    _reference_edit(app, official, 0.45)
    clock.advance(DAY - 60)
    held = scenario_edits.EDITS.slot("", TAB)
    status = _status(app, "?resume=")
    assert held is not None and status["meta"]["source"] == f"draft:{held.edit_id}"


def test_another_tab_keeps_its_drafts_and_a_closed_tab_goes_by_the_sweep(world: Any) -> None:
    app, _repository, clock = world
    official = str(_status(app)["meta"]["revision"])
    _reference_edit(app, official, 0.46)
    clock.advance(DAY - 3600)
    _reference_edit(app, official, 0.47, tab=OTHER)
    clock.advance(7200)
    # 다른 탭(넘지 않음)의 요청이 주기 훑기를 돌려 닫힌 탭(넘음) 몫을 버린다.
    assert _status(app, tab=OTHER)["drafts"]["expired"] is None
    assert scenario_edits.EDITS.slot("", TAB) is None
    assert scenario_edits.EDITS.slot("", OTHER) is not None
    assert (("", TAB) in draft_life.BOOK.notes) and _tab_grids(OTHER)
    # 끝내 돌아오지 않은 탭의 기록 · 시계는 수명이 한 번 더 지나면 걷힌다.
    clock.advance(DAY + 1)
    draft_life.sweep()
    assert ("", TAB) not in draft_life.BOOK.notes and ("", TAB) not in draft_life.BOOK.tabs


def test_an_untouched_draft_is_kept_while_the_tab_is_used_and_dropped_quietly_when_idle(
    world: Any,
) -> None:
    app, _repository, clock = world
    official = str(_status(app)["meta"]["revision"])
    _ok(app, "POST", "/plan/workspaces", {"source": f"revision:{official}"})
    held = scenario_edits.EDITS.slot("", TAB)
    assert held is not None and not held.dirty
    # 쓰는 중인 탭의 잃을 것 없는 편집본은 번호를 빼앗지 않는다.
    clock.advance(DAY / 2)
    _status(app)
    clock.advance(DAY / 2 + 60)
    assert _status(app)["drafts"]["expired"] is None
    assert scenario_edits.EDITS.slot("", TAB) is held
    # 아무 요청 없이 수명이 지난 탭은 말없이 버린다 — 알림은 없고 번호만 버리게 한다.
    clock.advance(2 * DAY)
    status = _status(app)
    assert status["drafts"]["expired"]["families"] == []
    assert not [n for n in status["blocks"]["shell/alerts"]["items"] if n["code"] == "GL-08"]
    assert scenario_edits.EDITS.slot("", TAB) is None


def _counted_writes(monkeypatch: pytest.MonkeyPatch) -> tuple[list[str], list[str]]:
    """시나리오 저장소 쓰기를 센다 — (복제로 지은 시나리오 이름, 새 리비전을 쓴 시나리오 id)."""
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    made: list[str] = []
    saved: list[str] = []
    create = DuckDBScenarioRepository.create_scenario
    save = DuckDBScenarioRepository.save_revision

    def counted_create(self: Any, request: Any, *args: Any, **kwargs: Any) -> Any:
        made.append(request.scenario_name)
        return create(self, request, *args, **kwargs)

    def counted_save(self: Any, scenario_id: str, *args: Any, **kwargs: Any) -> Any:
        saved.append(scenario_id)
        return save(self, scenario_id, *args, **kwargs)

    monkeypatch.setattr(DuckDBScenarioRepository, "create_scenario", counted_create)
    monkeypatch.setattr(DuckDBScenarioRepository, "save_revision", counted_save)
    return made, saved


def _clone(app: Any, revision: str, name: str, *, tab: str = TAB) -> dict[str, Any]:
    """「신규 시나리오 저장」(복제) — 시나리오 관리 › Capa 시나리오 › 복제 구획의 누름."""
    fields = {
        "scenario_name": name,
        "source_code": "DEMO-LIFE",
        "source_name": "시험 원천",
        "revision_name": "초기",
        "note": "",
    }
    return _ok(app, "POST", f"/scenario-mgmt/clone?source=revision:{revision}", fields, tab=tab)


def test_a_clone_or_a_save_right_after_the_life_ends_is_refused_like_after_a_restart(
    world: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """수명이 지난 탭의 첫 요청이 「신규 시나리오 저장」(복제)이나 사이드바 「새 리비전 저장」 이면
    처리기 앞에서 편집본을 버려 얹을 편집이 없다 — 서면 원 리비전 그대로인 복제본이 「저장했습니다」
    로 서고 저장은 「리비전 그대로」 라고 하는데, 화면에는 편집 값이 남아 편집이 저장된 줄 안다.
    시나리오 편집을 버릴 때 그 탭의 불러온 기록도 지워 서버가 다시 선 뒤와 같은 글로 거절한다(저장소
    쓰기 0). 그 글대로 다시 불러오면 편집을 실은 복제가 선다. 잃을 것이 없던 탭(열기만 한 편집본을
    말없이 버림)은 기록을 그대로 두어 복제가 선다."""
    app, _repository, clock = world
    refusal = {"code": "seen_missing", "message": scenario_edits.SEEN_MISSING_TEXT, "status": 409}
    official = str(_status(app, "?resume=")["meta"]["revision"])
    # 첫 상태가 합성 시드 시나리오를 지은 뒤부터 센다.
    made, saved = _counted_writes(monkeypatch)
    _reference_edit(app, official, 0.41)
    clock.advance(DAY + 60)
    assert _clone(app, official, "수명 뒤 복제") == {"refused": refusal}
    assert made == []
    assert _status(app)["drafts"]["expired"]["families"] == ["scenario"]

    # 다시 불러와 고친 뒤 수명이 지나 첫 요청이 사이드바 저장이어도 같다.
    _ok(app, "GET", f"/scenario-mgmt/activation?revision={official}")
    _reference_edit(app, official, 0.42)
    clock.advance(DAY + 60)
    save = {"source": f"revision:{official}", "name": "수명 뒤 저장", "note": ""}
    assert _ok(app, "POST", "/scenario-edits/revision", save) == {
        "refusal": {"code": "seen_missing", "text": scenario_edits.SEEN_MISSING_TEXT}
    }
    assert saved == []

    # 거절 글대로 다시 불러오면 편집을 실은 복제가 선다.
    _ok(app, "GET", f"/scenario-mgmt/activation?revision={official}")
    _reference_edit(app, official, 0.43)
    assert "refused" not in _clone(app, official, "다시 불러온 복제")
    assert made == ["다시 불러온 복제"]

    # 잃을 것 없이 말없이 버린 탭은 불러온 기록이 남아 복제가 선다.
    assert str(_status(app, "?resume=", tab=OTHER)["meta"]["revision"]) == official
    _ok(app, "POST", "/plan/workspaces", {"source": f"revision:{official}"}, tab=OTHER)
    clock.advance(2 * DAY)
    assert _status(app, tab=OTHER)["drafts"]["expired"]["families"] == []
    assert scenario_edits.EDITS.slot("", OTHER) is None
    assert "refused" not in _clone(app, official, "말없이 버린 탭 복제", tab=OTHER)
    assert made == ["다시 불러온 복제", "말없이 버린 탭 복제"]


def _revision_id(repository: DuckDBEquipmentRepository, number: int) -> str:
    return next(
        item.schedule_revision_id
        for item in repository.list_schedule_revisions(OPERATIONS)
        if item.revision_no == number
    )


def _master_edit(app: Any, eq: str | None) -> dict[str, Any]:
    opened = _ok(app, "POST", "/equipment/drafts", eq=eq)
    names = opened["loader"]["names"][:1]
    grid = _ok(
        app,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/load",
        {"ids": [f"s:{name}" for name in names]},
        eq=eq,
    )["grid"]
    op = {
        "op": "cell",
        "base": opened["base"],
        "id": grid["rows"][0]["id"],
        "col": "담당자",
        "text": "DEMO 담당",
    }
    reply = _ok(app, "POST", f"/equipment/drafts/{opened['draft_id']}/ops", {"ops": [op]}, eq=eq)
    assert reply["summary"]["cells"] == 1, reply
    return opened


def test_loading_rows_into_the_master_table_does_not_extend_the_life(world: Any) -> None:
    """설비 마스터 「불러오기」(행을 보기에 더할 뿐 고침이 아님)와 다시 열기는 시계를 밀지 않는다 —
    마지막 칸 고침 뒤 하루가 지나면 그 사이 불러오기만 했어도 버린다. 칸 고침은 민다."""
    app, _repository, clock = world
    opened = _master_edit(app, None)
    edited = draft_life.BOOK.tabs[("", TAB)].edited
    clock.advance(DAY * 0.9)
    names = opened["loader"]["names"][1:3]
    _ok(
        app,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/load",
        {"ids": [f"s:{name}" for name in names]},
    )
    _ok(app, "POST", "/equipment/drafts")
    assert draft_life.BOOK.tabs[("", TAB)].edited == edited
    clock.advance(DAY * 0.2)
    gone = _status(app)["drafts"]["expired"]
    assert gone["families"] == ["equipment"]
    # 버린 번호에 설비 마스터 편집본 번호가 든다(화면 쓰기 문이 그 번호를 실은 쓰기만 막는다).
    assert opened["draft_id"] in gone["drafts"]

    again = _master_edit(app, None)
    edited = draft_life.BOOK.tabs[("", TAB)].edited
    clock.advance(DAY * 0.9)
    grid = _ok(
        app,
        "POST",
        f"/equipment/drafts/{again['draft_id']}/load",
        {"ids": [f"s:{name}" for name in again["loader"]["names"][:1]]},
    )["grid"]
    op = {"op": "cell", "base": again["base"], "id": grid["rows"][0]["id"], "col": "담당자"}
    _ok(app, "POST", f"/equipment/drafts/{again['draft_id']}/ops", {"ops": [{**op, "text": "B"}]})
    assert draft_life.BOOK.tabs[("", TAB)].edited > edited
    clock.advance(DAY * 0.2)
    assert _status(app)["drafts"]["expired"] is None


def test_a_reload_resumes_the_equipment_pair_its_unsaved_edit_stands_on(world: Any) -> None:
    app, repository, clock = world
    first = _revision_id(repository, 1)
    pair = f"{OPERATIONS}:{first}"
    opened = _master_edit(app, pair)
    master = equipment_drafts.BOOK.previous("", TAB)
    assert master is not None and master.pair == (OPERATIONS, first)

    # 새로고침 — 쌍 머리 없이 온 요청이 그 쌍으로 읽히고 껍데기 상태가 쌍을 알린다.
    status = _status(app, "?resume=")
    assert status["drafts"]["equipment_pair"] == {"scenario": OPERATIONS, "revision": first}
    assert status["equipment_row"]["value"].endswith("r1"), status["equipment_row"]
    again = _ok(app, "POST", "/equipment/drafts")
    assert again["draft_id"] == opened["draft_id"] and again["created"] is False
    # 다른 탭(쌍 없음)은 기본값이다.
    assert _status(app, tab=OTHER)["drafts"]["equipment_pair"] is None
    # 머리를 실은 요청은 그 머리 그대로(이어 쓰기는 머리가 빈 요청만).
    assert _status(app, eq=pair)["drafts"]["equipment_pair"] is None

    # 수명이 지나면 설비 편집본 · 곁 칸을 버리고 쌍도 기본값으로 돌아간다.
    lane_id = opened["draft_id"]
    equipment_tables.lane(lane_id)
    clock.advance(DAY + 1)
    fresh = _status(app, "?resume=")
    assert fresh["drafts"]["expired"]["families"] == ["equipment"]
    assert fresh["drafts"]["equipment_pair"] is None
    assert "설비 편집(설비 마스터 · Space 배치)" in next(
        note["full"] for note in fresh["blocks"]["shell/alerts"]["items"] if note["code"] == "GL-08"
    )
    assert equipment_drafts.BOOK.previous("", TAB) is None
    assert lane_id not in equipment_tables._LANES


def test_a_discarded_equipment_edit_is_not_resumed(world: Any) -> None:
    app, repository, _clock = world
    first = _revision_id(repository, 1)
    pair = f"{OPERATIONS}:{first}"
    opened = _master_edit(app, pair)
    _ok(app, "POST", f"/equipment/drafts/{opened['draft_id']}/discard", {}, eq=pair)
    # 버릴 것이 없으면 새로고침은 지금처럼 기본 쌍(새 세션)이다.
    assert _status(app, "?resume=")["drafts"]["equipment_pair"] is None
    assert draft_life.BOOK.tabs[("", TAB)].pair is None


def test_a_tabless_draft_goes_by_the_sweep_without_a_notice(world: Any) -> None:
    """탭 머리 없이 연 편집본(도구 · 내려받기 길)은 알릴 탭이 없다 — 주기 훑기가 말없이 버린다."""
    app, _repository, clock = world
    official = str(_status(app)["meta"]["revision"])
    response = http(
        app,
        "POST",
        "/api/v1/plan/workspaces",
        headers={"content-type": "application/json"},
        body=json.dumps({"source": f"revision:{official}"}).encode("utf-8"),
    )
    assert response.status == 200, response.body
    assert scenario_edits.EDITS.slot("", draft_life.NO_TAB) is not None
    draft_life.sweep()
    clock.advance(DAY + 1)
    draft_life.sweep()
    assert scenario_edits.EDITS.slot("", draft_life.NO_TAB) is None
    assert ("", draft_life.NO_TAB) not in draft_life.BOOK.notes


def test_a_calc_source_of_the_just_dropped_draft_reads_its_revision(world: Any) -> None:
    """버린 직후 화면이 아직 든 `draft:<번호>` 계산 대상(껍데기 상태 · 계산 화면)은 404 대신 그
    바탕 리비전으로 답하고, 그 껍데기 상태가 버린 기록을 싣는다."""
    app, _repository, clock = world
    official = str(_status(app)["meta"]["revision"])
    _reference_edit(app, official, 0.48)
    held = scenario_edits.EDITS.slot("", TAB)
    assert held is not None
    stale = f"?source=draft:{held.edit_id}"
    assert _status(app, stale)["meta"]["source"] == f"draft:{held.edit_id}"
    clock.advance(DAY + 1)
    status = _status(app, stale)
    assert status["meta"]["revision"] == official
    assert status["meta"]["source"] == f"revision:{official}"
    assert status["drafts"]["expired"]["families"] == ["scenario"]
    static = _ok(app, "GET", f"/views/static-capa{stale}")
    assert static["meta"]["source"] == f"revision:{official}"
    # 기록이 걷힌 뒤의 낡은 번호는 지금처럼 404 다.
    clock.advance(draft_life.TOLD_GRACE_SECONDS + 1)
    draft_life.sweep()
    status_code, body = _call(app, "GET", f"/shell/status{stale}")
    assert (status_code, body["error"]) == (404, "draft_not_found")


@pytest.fixture
def space_world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Space 층 편집이 서는 합성 fleet(기존 보유대수 없음) — 설비 편집이 Space 배치뿐인 탭."""
    from datetime import date

    from capa_simulation.persistence.cache import get_scenario_repository
    from capa_simulation.services.equipment_contract import empty_equipment_baseline
    from capa_simulation.services.equipment_samples import (
        sample_downtime_schedule,
        sample_equipment_master,
    )

    monkeypatch.delenv(draft_life.TTL_ENV, raising=False)
    clock = Clock()
    monkeypatch.setattr(draft_life, "_now", clock)
    folder = tmp_path / "space"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    repository = DuckDBEquipmentRepository(folder / EQUIPMENT_DB_NAME)
    repository.initialize()
    repository.save_snapshot(
        empty_equipment_baseline(),
        sample_equipment_master(anchor_date=date.today()),
        sample_downtime_schedule(anchor_date=date.today()),
    )
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()
    _clear_books()
    app = create_host(tmp_path / "www", data_dir=folder)
    yield app, clock
    _clear_books()
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()


def _space_moved(app: Any, eq: str) -> None:
    """첫 층 편집기의 첫 단독 호기를 오른쪽으로 2 옮겨 편집본에 적용한다(Space 「적용」)."""
    from capa_simulation.api import space_editor
    from capa_simulation.services.fab_layout import floor_param

    located = space_editor.open_context(
        str(settings.EQUIPMENT_DUCKDB_PATH), today=None, as_of=None, basis=None
    ).rows["located"]
    floor = floor_param((str(located.iloc[0]["동"]), str(located.iloc[0]["층"])))
    data = _ok(app, "GET", f"/space/floors/{floor}/editor", eq=eq)["editor"]["data"]
    width = float(data["canvas"]["width"])
    unit = next(
        item
        for item in data["items"]
        if item["placed"] and not item["group"] and float(item["x"]) + float(item["w"]) + 2 <= width
    )
    change = {**{name: unit[name] for name in ("id", "y", "w", "h")}, "placed": True}
    change["x"] = float(unit["x"]) + 2
    body = {
        "epoch": data["epoch"],
        "cells": [],
        "changes": [change],
        "ghosts": [],
        "renames": [],
        "canvas": None,
        "marks": None,
        "groupLabels": [],
        "stack": None,
    }
    applied = _ok(app, "POST", f"/space/floors/{floor}/apply", body, eq=eq)
    assert applied["accepted"] is True, applied


def test_a_space_only_edit_resumes_its_pair_and_goes_with_the_bundle(space_world: Any) -> None:
    app, clock = space_world
    load = _ok(app, "GET", "/equipment-scenarios/popup")["load"]
    pair = f"{load['picked']}:{load['seed']}"
    _space_moved(app, pair)
    assert equipment_drafts.BOOK.previous("", TAB) is None
    held = [draft for key, draft in STORE._by_key.items() if key[:2] == ("", TAB)]
    assert len(held) == 1 and held[0].has_changes()

    # 수명 안 — 쌍 머리 없는 요청(새로고침 뒤)이 Space 편집을 쥔 그 쌍으로 이어 쓴다.
    clock.advance(DAY - 60)
    resumed = _status(app, "?resume=")
    assert resumed["drafts"]["equipment_pair"] == {
        "scenario": load["picked"],
        "revision": load["seed"],
    }
    assert _ok(app, "GET", "/space/draft")["pending"] is True

    # 수명을 넘기면 Space 편집본도 함께 버리고 설비 편집으로 알린다.
    clock.advance(120)
    fresh = _status(app, "?resume=")
    assert fresh["drafts"]["expired"]["families"] == ["equipment"]
    assert fresh["drafts"]["equipment_pair"] is None
    assert not [key for key in STORE._by_key if key[:2] == ("", TAB)]


def _first_floor() -> str:
    from capa_simulation.api import space_editor
    from capa_simulation.services.fab_layout import floor_param

    located = space_editor.open_context(
        str(settings.EQUIPMENT_DUCKDB_PATH), today=None, as_of=None, basis=None
    ).rows["located"]
    return floor_param((str(located.iloc[0]["동"]), str(located.iloc[0]["층"])))


def test_window_check_memos_without_a_draft_go_with_the_closed_tab(space_world: Any) -> None:
    """Space 편집기 data 를 읽기만 한 탭은 「호기 정보」 창 칸 판정 메모를 세우지 않는다. 칸
    「확인만」 은 편집본 없이도 메모를 두고(같은 base 의 다음 확인이 쓴다), 그 탭이 닫혀 수명이 지나
    시계가 걷힐 때 주기 훑기가 메모도 걷는다 — 다른 탭(쓰는 중)의 메모는 남는다(11차 반박 D5)."""
    app, clock = space_world
    floor = _first_floor()
    editor = _ok(app, "GET", f"/space/floors/{floor}/editor")["editor"]["data"]
    assert ("", TAB) not in STORE._sheet_memos
    unit = next(item for item in editor["items"] if item["placed"])
    body = {
        "epoch": editor["epoch"],
        "seq": 1,
        "base": 0,
        "cells": [{"id": unit["id"], "col": "투자구분", "text": "개발"}],
    }
    for tab in (TAB, OTHER):
        checked = _ok(app, "POST", f"/space/floors/{floor}/sheet-check", body, tab=tab)
        assert "verdict" in checked, checked
    assert {("", TAB), ("", OTHER)} <= set(STORE._sheet_memos)
    assert not [key for key in STORE._by_key if key[:2] == ("", TAB)]

    # 수명 안 — 닫힌 탭(TAB)의 메모도 남는다(다른 탭 요청이 주기 훑기를 돌려도).
    clock.advance(DAY - 60)
    _status(app, tab=OTHER)
    draft_life.sweep()
    assert ("", TAB) in STORE._sheet_memos
    # 닫힌 탭이 수명을 넘겨 시계가 걷히면 메모도 걷힌다. 쓰는 중인 탭(OTHER)의 메모는 그대로다.
    clock.advance(120)
    _status(app, tab=OTHER)
    draft_life.sweep()
    assert ("", TAB) not in draft_life.BOOK.tabs
    assert ("", TAB) not in STORE._sheet_memos
    assert ("", OTHER) in STORE._sheet_memos


def test_a_manual_downtime_release_by_someone_else_leaves_an_equipment_edit_in_place(
    world: Any,
) -> None:
    """쌍 없이(새 세션 기본값) 고친 탭 — 남의 입력 비가동 저장이 공식 발행을 내 기본값이 옮아도 설비
    편집본을 다시 세우지 않고(EQ-05 없음) 옛 쌍에 묶지도 않는다. 그 편집은 그대로 저장되고 새
    리비전이 남이 저장한 입력 비가동을 잇는다."""
    app, repository, _clock = world
    opened = _master_edit(app, None)
    cell = ("Process-A", 202608)
    saved = repository.save_schedule_manual_downtime(
        OPERATIONS, {cell: 2.0}, processes=[cell[0]], months=[cell[1]], expected_hash=None
    )
    assert saved is not None and saved.release_no is not None
    clear_equipment_scenario_cache()

    assert _status(app)["drafts"]["equipment_pair"] is None
    again = _ok(app, "POST", "/equipment/drafts")
    assert (again["draft_id"], again["created"]) == (opened["draft_id"], False)
    assert again["summary"]["cells"] == 1 and not again.get("discarded")
    reply = _ok(
        app,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/save",
        {"note": "담당자", "saved_by": None},
    )

    assert "저장" in json.dumps(reply, ensure_ascii=False)
    latest = repository.list_schedule_revisions(OPERATIONS)[0]
    assert repository.load_schedule_manual_downtime(latest.schedule_revision_id) == ((*cell, 2.0),)
