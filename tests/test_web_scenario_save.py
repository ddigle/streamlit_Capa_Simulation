# Purpose: 사이드바 시나리오 팝업 편집본 창구(상태 · 버리기 · 저장)와 편집본 보존을 지킨다.

"""새 서버 `api.scenario_save` — 탭마다 하나인 시나리오 편집본(생산 계획 · 기준 정보)의 창구.

- 기준 정보에서 적용한 편집과 생산 계획에서 적용한 편집이 사이드바 「새 리비전 저장」 한 번에 한
  리비전으로 들어간다(지금 앱은 편집본이 하나다 — B2 · D3). 같은 표를 함께 고쳐도 차례로 쌓인다.
- 적용 전 편집이 남으면 확인 없이 저장하지 않는다(지금 `PENDING_SAVE_REFUSAL`).
- 다른 리비전의 저장 안 한 생산 계획 편집본은 확인 없이 버리지 않는다(409) — 「변경을 버리고
  불러오기」 의 버리기 창구 뒤에만 연다(D2).
- 복제는 이 탭의 저장 안 한 편집을 싣고 그 편집본을 버린다(지금 `ensure_active_scenario` — D3).
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, production_plan, scenario_edits
from capa_simulation.api.host import create_host

TAB = "savetab"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.api import grid_drafts
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("savedb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    production_plan.clear()
    scenario_edits.EDITS.clear()
    grid_drafts.BOOK.clear()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    production_plan.clear()
    scenario_edits.EDITS.clear()
    grid_drafts.BOOK.clear()
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _call(app: Any, method: str, path: str, body: Any = None, tab: str = TAB) -> tuple[int, Any]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _op(state: dict[str, Any], seq: int, row: int, col: int, value: Any) -> dict[str, Any]:
    shell = state["shell"]
    return {
        "seq": seq,
        "at": float(seq),
        "gen": state["gen"],
        "op": "write",
        "rows": [shell["keys"][row]],
        "cols": [shell["valueCols"][col]],
        "values": [[value]],
    }


def _first_value(shell: dict[str, Any]) -> tuple[int, int, float]:
    for r, row in enumerate(shell["values"]):
        for c, value in enumerate(row):
            if isinstance(value, (int, float)) and value > 0:
                return r, c, float(value)
    raise AssertionError("값 칸이 없다")


def _revision(app: Any) -> str:
    status, body = _call(app, "GET", "/shell/status")
    assert status == 200, body
    return str(body["data"]["meta"]["revision"])


def _reference_apply(app: Any, revision: str, table: str, value: float) -> dict[str, Any]:
    source = f"revision:{revision}"
    status, body = _call(app, "POST", "/reference-data/grids", {"table": table, "source": source})
    assert status == 200, body
    state: dict[str, Any] = body["data"]
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [_op(state, 1, 0, 0, value)]},
    )
    assert status == 200, body
    status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
    )
    assert status == 200 and body["data"]["applied_now"] is True, body
    return state


def _plan_apply(app: Any, revision: str) -> tuple[dict[str, Any], float]:
    status, body = _call(app, "POST", "/plan/workspaces", {"source": f"revision:{revision}"})
    assert status == 200, body
    ws = body["data"]
    base = f"/plan/workspaces/{ws['ws']}"
    status, body = _call(app, "POST", f"{base}/grids/pkg", {})
    grid = body["data"]["grid"]
    r, c, old = _first_value(grid["shell"])
    new = old + 7.0
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{grid['draft_id']}/ops",
        {"mount": "m1", "known_rev": grid["rev"], "ops": [_op(grid, 1, r, c, new)]},
    )
    assert status == 200, body
    status, body = _call(
        app,
        "POST",
        f"{base}/grids/pkg/apply",
        {
            "draft_id": grid["draft_id"],
            "expected_rev": body["data"]["rev"],
            "expected_epoch": ws["epoch"],
        },
    )
    assert status == 200 and "refusal" not in body["data"], body
    return ws, new


def _value_column(table: str) -> str:
    from capa_simulation.api import reference_data

    column = reference_data.rules()[table].value_column
    assert column is not None, table
    return column


def _state(app: Any, revision: str) -> dict[str, Any]:
    status, body = _call(app, "GET", f"/scenario-edits/state?source=revision:{revision}")
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def test_one_save_writes_both_screens_edits_into_one_revision(host: Any) -> None:
    from capa_simulation.persistence.cache import load_scenario_snapshot_for_activation

    revision = _revision(host)
    clean = _state(host, revision)
    assert clean["unsaved"] is False and clean["pending"] == [] and clean["can_save"] is True
    assert clean["texts"]["modes"] == ["불러오기", "새 리비전 저장"]

    ref_state = _reference_apply(host, revision, "RQ_RUN_RATE", 0.42)
    _ws, plan_value = _plan_apply(host, revision)
    # 적용 전 편집 하나(기준 정보 표 초안)를 남긴다.
    status, body = _call(
        host,
        "POST",
        "/reference-data/grids",
        {"table": "RQ_VITAL", "source": f"revision:{revision}"},
    )
    vital = body["data"]
    _call(
        host,
        "POST",
        f"/grid-drafts/{vital['draft_id']}/ops",
        {"mount": "m1", "known_rev": vital["rev"], "ops": [_op(vital, 1, 0, 0, 0.11)]},
    )
    dirty = _state(host, revision)
    assert dirty["unsaved"] is True
    assert any(
        name.startswith("기준 정보 · ") and name.endswith("1칸") for name in dirty["pending"]
    )

    payload = {"source": f"revision:{revision}", "name": "두 화면 저장", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload)
    assert status == 200 and body["data"]["refusal"]["code"] == "pending", body
    status, body = _call(
        host, "POST", "/scenario-edits/revision", {**payload, "discard_confirmed": True}
    )
    assert status == 200 and body["data"]["saved"] is True, body
    saved_id = body["data"]["revision_id"]

    snapshot = load_scenario_snapshot_for_activation(str(settings.DUCKDB_PATH.resolve()), saved_id)
    run_rate = snapshot.tables["RQ_RUN_RATE"]
    month = int(ref_state["shell"]["valueCols"][0])
    process, mass = ref_state["shell"]["keys"][0].split("\x1f")[:2]
    hit = run_rate[
        (run_rate["공정"].astype(str) == process)
        & (run_rate["양산구분"].astype(str) == mass)
        & (run_rate["생산계획년월"].astype(int) == month)
    ]
    assert hit[_value_column("RQ_RUN_RATE")].astype(float).round(6).tolist() == [0.42]
    assert plan_value in set(snapshot.tables["RQ_PKG_PLAN"]["생산수량"].astype(float))
    # 실은 편집본은 비워진다 — 탭의 편집본은 새 리비전 그대로 다시 선다(저장할 것이 없다).
    held = scenario_edits.EDITS.held(user="", tab=TAB)
    assert [(item.revision_id, item.dirty) for item in held] == [(saved_id, False)]
    after = _state(host, saved_id)
    assert after["unsaved"] is False and after["pending"] == []


def test_an_unsaved_plan_edit_is_not_dropped_silently_when_another_revision_opens(
    host: Any,
) -> None:
    revision = _revision(host)
    _plan_apply(host, revision)
    from capa_simulation.persistence.cache import get_scenario_repository

    repository = get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))
    scenario = next(item for item in repository.list_scenarios() if item.status == "ACTIVE")
    others = [
        item.revision_id
        for item in repository.list_revisions(scenario.scenario_id)
        if item.revision_id != revision
    ]
    assert others, "다른 리비전이 있어야 한다(앞 시험이 저장했다)"
    other = others[0]
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{other}"})
    assert status == 409 and body["error"] == "unsaved_elsewhere", body
    # 「변경을 버리고 불러오기」 — 버리기 창구 뒤에는 연다.
    status, body = _call(host, "POST", "/scenario-edits/discard", {})
    assert status == 200 and body["data"]["discarded"] is True
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{other}"})
    assert status == 200 and body["data"]["unsaved"] is False, body
    # 다른 탭의 편집본은 이 탭의 버리기와 상관없다.
    assert _state(host, other)["unsaved"] is False


def test_a_clone_carries_the_tabs_unsaved_edit_and_forgets_it(host: Any) -> None:
    from capa_simulation.persistence.cache import load_scenario_snapshot_for_activation

    revision = _revision(host)
    ref_state = _reference_apply(host, revision, "RQ_RUN_RATE", 0.77)
    fields = {
        "scenario_name": "편집 실은 복제",
        "source_code": "DEMO-CARRY-01",
        "source_name": "시험 원천",
        "revision_name": "초기",
        "note": "",
    }
    status, body = _call(host, "POST", f"/scenario-mgmt/clone?source=revision:{revision}", fields)
    assert status == 200 and "refused" not in body["data"], body
    snapshot = load_scenario_snapshot_for_activation(
        str(settings.DUCKDB_PATH.resolve()), body["data"]["revision_id"]
    )
    month = int(ref_state["shell"]["valueCols"][0])
    process, mass = ref_state["shell"]["keys"][0].split("\x1f")[:2]
    frame = snapshot.tables["RQ_RUN_RATE"]
    hit = frame[
        (frame["공정"].astype(str) == process)
        & (frame["양산구분"].astype(str) == mass)
        & (frame["생산계획년월"].astype(int) == month)
    ]
    assert hit[_value_column("RQ_RUN_RATE")].astype(float).round(6).tolist() == [0.77]
    assert scenario_edits.EDITS.held(user="", tab=TAB) == []


def test_both_screens_changing_one_table_save_once_with_both(host: Any) -> None:
    """가상 제품 등록(생산 계획 — 제품 행이 있는 표마다 행을 더함)과 기준 정보 편집이 같은 표를
    고쳐도 편집본이 하나라 나중 적용이 앞 적용 위에 쌓인다(지금 앱 `active_scenario`) — 기준 정보
    편집 표가 가상 제품 행을 보이고, 저장 한 번에 두 편집이 함께 들어간다(옛 `both_changed` 거절
    없음)."""
    from capa_simulation.api import plan_workspace, reference_data
    from capa_simulation.persistence.cache import load_scenario_snapshot_for_activation

    revision = _revision(host)
    tab = "overlaptab"
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{revision}"}, tab)
    base = f"/plan/workspaces/{body['data']['ws']}"
    status, body = _call(host, "GET", f"{base}/virtual-product", None, tab)
    option = body["data"]["options"][0]
    status, body = _call(
        host,
        "POST",
        f"{base}/virtual-product",
        {
            "source_product": option["product"],
            "source_stack": option["stack"],
            "product": "DEMO_VP_OVERLAP",
            "stack": option["stack"],
            "expected_epoch": 0,
        },
        tab,
    )
    assert status == 200 and "refusal" not in body["data"], body
    plan = plan_workspace.BOOK.slot_item("", tab)
    assert plan is not None
    shared = sorted(plan.changed_tables() & set(reference_data.rules()))
    assert shared, "가상 제품이 기준 정보 편집 표에도 행을 더한다"
    table = shared[0]
    source = f"revision:{revision}"
    status, body = _call(
        host, "POST", "/reference-data/grids", {"table": table, "source": source}, tab
    )
    state = body["data"]
    assert state["edit_id"] == plan.edit_id, "두 화면이 같은 편집본을 쓴다"
    virtual_rows = [
        index for index, key in enumerate(state["shell"]["keys"]) if "DEMO_VP_OVERLAP" in key
    ]
    assert virtual_rows, "기준 정보 편집 표가 가상 제품 행을 보인다"
    row = virtual_rows[0]
    _call(
        host,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [_op(state, 1, row, 0, 0.5)]},
        tab,
    )
    status, body = _call(host, "GET", f"/grid-drafts/{state['draft_id']}", None, tab)
    rev = body["data"]["rev"] if status == 200 else state["rev"] + 1
    status, body = _call(
        host, "POST", f"/reference-data/grids/{state['draft_id']}/apply", {"expected_rev": rev}, tab
    )
    assert status == 200 and body["data"]["applied_now"] is True, body
    status, body = _call(
        host, "POST", "/scenario-edits/revision", {"source": source, "name": "겹침"}, tab
    )
    assert status == 200 and body["data"].get("saved") is True, body
    snapshot = load_scenario_snapshot_for_activation(
        str(settings.DUCKDB_PATH.resolve()), body["data"]["revision_id"]
    )
    frame = snapshot.tables[table]
    month = int(state["shell"]["valueCols"][0])
    key_parts = state["shell"]["keys"][row].split("\x1f")
    rule = reference_data.rules()[table]
    hit = frame[frame["생산계획년월"].astype(int) == month]
    for column, value in zip(rule.dimensions, key_parts, strict=False):
        hit = hit[hit[column].astype(str) == value]
    assert hit[rule.value_column].astype(float).round(6).tolist() == [0.5]
    # 가상 제품이 더한 다른 달 행도 그대로 실렸다(기준 정보 적용이 덮지 않았다).
    product = next(
        column
        for column in rule.dimensions
        if "DEMO_VP_OVERLAP" in key_parts[rule.dimensions.index(column)]
    )
    others = frame[frame["생산계획년월"].astype(int) != month]
    assert (others[product].astype(str) == "DEMO_VP_OVERLAP").any()


def test_the_standard_target_six_fields_ride_into_the_saved_preset(host: Any) -> None:
    """B04 — 사이드바 「새 리비전 저장」 은 그 탭이 표준 목표 화면에서 푼 여섯 칸을 새 리비전
    프리셋에 싣는다(지금
    capture_scenario_preset). 지금 앱이 불러올 때 읽는 저장소 값(`load_revision().preset`)으로
    확인한다. 비면 불러온 프리셋
    그대로, 꼴이 다르면 422."""
    from capa_simulation.persistence.cache import get_scenario_repository

    revision = _revision(host)
    repository = get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))
    base = repository.load_revision(revision).preset
    processes = [*base.included_processes[:2]]
    fields = {
        "start": "2026-03-02",
        "end": "2026-04-26",
        "processes": processes,
        "show_detail": True,
        "detail_level": "제품",
        "output_metric": base.standard_target_output_metric,
    }
    payload = {
        "source": f"revision:{revision}",
        "name": "표준 목표 칸",
        "note": "",
        "standard_target": fields,
    }
    status, body = _call(
        host, "POST", "/scenario-edits/revision", {**payload, "standard_target": {"start": "x"}}
    )
    assert (status, body["error"]) == (422, "bad_standard_target")
    status, body = _call(host, "POST", "/scenario-edits/revision", payload)
    assert status == 200 and body["data"]["saved"] is True, body
    saved = repository.load_revision(body["data"]["revision_id"]).preset
    assert saved.standard_target_start_date == date(2026, 3, 2)
    assert saved.standard_target_end_date == date(2026, 4, 26)
    assert saved.standard_target_processes == tuple(processes)
    assert saved.standard_target_show_detail is True
    assert saved.standard_target_detail_level == "제품"
    # 표준 목표를 열지 않은 탭(null)은 불러온 프리셋 그대로 싣는다 — 바꾼 것이 없으면 「바뀐 것
    # 없음」.
    status, body = _call(
        host,
        "POST",
        "/scenario-edits/revision",
        {
            "source": f"revision:{body['data']['revision_id']}",
            "name": "그대로",
            "note": "",
            "standard_target": None,
        },
    )
    assert status == 200 and body["data"]["saved"] is False, body


def test_saving_the_home_resolved_filter_unchanged_writes_nothing(host: Any) -> None:
    """D3 — 화면은 HOME 을 그리면 서버가 푼 판정 대상(`resolved.include` — 선택지 차례 + 밖 값)을
    들고(absorb) 저장에 싣는다. 고친 것 없이 그 목록을 실은 저장은 불러온 프리셋과 같은 공정
    필터라 새 리비전을 쓰지 않는다(「바뀐 것이 없습니다」 — 차례만 다른 같은 목록)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    repository = get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))
    scenario_id = repository.load_revision(_revision(host)).scenario.scenario_id
    # 견줄 대상은 그 시나리오의 최신 리비전이다 — 최신을 불러온 탭으로 본다(앞 시험이
    # 리비전을 더했다).
    latest = max(repository.list_revisions(scenario_id), key=lambda item: item.revision_no)
    revision = latest.revision_id
    status, view = _call(host, "GET", f"/views/home?source=revision:{revision}")
    assert status == 200, view
    resolved = view["data"]["resolved"]["include"]
    assert resolved, view["data"]["resolved"]
    before = len(repository.list_revisions(scenario_id))
    status, body = _call(
        host,
        "POST",
        "/scenario-edits/revision",
        {"source": f"revision:{revision}", "name": "D3 그대로", "note": "", "include": resolved},
    )
    assert status == 200 and body["data"]["saved"] is False, body
    assert body["data"]["notice"]["text"].startswith("바뀐 것이 없습니다"), body
    assert len(repository.list_revisions(scenario_id)) == before


def test_the_home_process_filter_rides_into_the_saved_preset(host: Any) -> None:
    """D3 — 「새 리비전 저장」 은 그 탭의 HOME 판정 대상 포함 목록(결정 7 — 브라우저가 들고
    /views/home 에 include 로 싣는 값)을 새 리비전 프리셋 공정 필터로 싣는다(지금
    `capture_scenario_preset` — 세션 `PROCESS_SELECTION_KEY` 를 저장할 `RQ_REQB` 공정으로 거름).
    공정만 좁혀도 새 리비전이 서고, null 이면 불러온 프리셋 그대로, 꼴이 다르면 422."""
    from capa_simulation.persistence.cache import get_scenario_repository

    revision = _revision(host)
    repository = get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))
    base = repository.load_revision(revision).preset
    assert len(base.included_processes) > 1
    keep = base.included_processes[0]
    payload = {"source": f"revision:{revision}", "name": "공정 필터", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", {**payload, "include": "공정"})
    assert (status, body["error"]) == (422, "bad_include")
    status, body = _call(
        host,
        "POST",
        "/scenario-edits/revision",
        {**payload, "include": [keep, "DEMO_없는_공정"]},
    )
    assert status == 200 and body["data"]["saved"] is True, body
    saved = repository.load_revision(body["data"]["revision_id"]).preset
    assert saved.included_processes == (keep,)
