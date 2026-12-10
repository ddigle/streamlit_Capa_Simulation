# Purpose: 사이드바 시나리오 팝업 편집본 창구(상태 · 버리기 · 저장)와 편집본 보존을 지킨다.

"""새 서버 `api.scenario_save` — 탭마다 하나인 시나리오 편집본(생산 계획 · 기준 정보)의 창구.

- 기준 정보에서 적용한 편집과 생산 계획에서 적용한 편집이 사이드바 「새 리비전 저장」 한 번에 한
  리비전으로 들어간다(지금 앱은 편집본이 하나다 — B2 · D3). 같은 표를 함께 고쳐도 차례로 쌓인다.
- 적용 전 편집이 남으면 확인 없이 저장하지 않는다(지금 `PENDING_SAVE_REFUSAL`).
- 다른 리비전의 저장 안 한 생산 계획 편집본은 확인 없이 버리지 않는다(409) — 「변경을 버리고
  불러오기」 의 버리기 창구 뒤에만 연다(D2).
- 복제는 이 탭의 저장 안 한 편집을 싣고 그 편집본을 버린다(지금 `ensure_active_scenario` — D3).
  불러온 기록이 없는 탭(서버가 다시 섰다)의 복제는 저장처럼 거절한다.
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


def _call(
    app: Any, method: str, path: str, body: Any = None, tab: str = TAB, key: str | None = None
) -> tuple[int, Any]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    if key is not None:
        headers["idempotency-key"] = key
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


def _revision(app: Any, tab: str = TAB) -> str:
    """탭의 첫 상태(질의 resume — 화면 `api/queries.ts`) — 탭이 선 리비전. 서버는 그 탭이 그
    리비전을 불러올 때 본 최신을 적는다."""
    status, body = _call(app, "GET", "/shell/status?resume=", tab=tab)
    assert status == 200, body
    return str(body["data"]["meta"]["revision"])


def _reference_apply(
    app: Any, revision: str, table: str, value: float, tab: str = TAB
) -> dict[str, Any]:
    source = f"revision:{revision}"
    status, body = _call(
        app, "POST", "/reference-data/grids", {"table": table, "source": source}, tab
    )
    assert status == 200, body
    state: dict[str, Any] = body["data"]
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [_op(state, 1, 0, 0, value)]},
        tab,
    )
    assert status == 200, body
    status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
        tab,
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

    tab = "overlaptab"
    revision = _revision(host, tab)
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


# -------------------- 「새 리비전 저장」 둘째 요청 · 낡은 탭 — 불러올 때 본 최신(규칙 5장 25)
#
# 화면(`api/scenarioEdits.ts`)은 요청마다 새 Idempotency-Key 를 실어 열쇠 거름이 둘째 요청을 잡지
# 않는다. 거르는 것은 그 탭이 리비전을 불러올 때 본 최신(지금 `seen_latest_revision_id`)이다 —
# 저장하는 순간 저장소에 물어 채우면 같은 누름의 둘째 요청 · 낡은 탭이 남의(제) 저장을 되돌린다.


def _cell(revision_id: str, state: dict[str, Any]) -> float:
    """그 리비전 RQ_RUN_RATE 의 편집 표 첫 칸 값."""
    from capa_simulation.persistence.cache import load_scenario_snapshot_for_activation

    snapshot = load_scenario_snapshot_for_activation(
        str(settings.DUCKDB_PATH.resolve()), revision_id
    )
    frame = snapshot.tables["RQ_RUN_RATE"]
    month = int(state["shell"]["valueCols"][0])
    process, mass = state["shell"]["keys"][0].split("\x1f")[:2]
    hit = frame[
        (frame["공정"].astype(str) == process)
        & (frame["양산구분"].astype(str) == mass)
        & (frame["생산계획년월"].astype(int) == month)
    ]
    values = hit[_value_column("RQ_RUN_RATE")].astype(float).round(6).tolist()
    assert len(values) == 1, values
    return float(values[0])


def _head(revision_id: str) -> tuple[str, int]:
    """그 리비전이 든 시나리오의 (지금 최신 리비전 id, 리비전 수)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    repository = get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))
    scenario_id = repository.load_revision(revision_id).scenario.scenario_id
    listed = repository.list_scenarios(include_archived=True)
    head = next(item for item in listed if item.scenario_id == scenario_id).active_revision_id
    return str(head), len(repository.list_revisions(scenario_id))


def _counted_revision_saves(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    calls: list[str] = []
    original = DuckDBScenarioRepository.save_revision

    def counted(self: DuckDBScenarioRepository, scenario_id: str, *args: Any, **kwargs: Any) -> Any:
        calls.append(scenario_id)
        return original(self, scenario_id, *args, **kwargs)

    monkeypatch.setattr(DuckDBScenarioRepository, "save_revision", counted)
    return calls


def test_a_resent_sidebar_save_does_not_write_the_old_revision_again(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 누름을 다른 열쇠로 한 번 더 보내도 쓰지 않는다 — 창 안이면 같은 본문 거름이 첫 성공 답을
    그대로 돌려주고, 창 밖이면 첫 저장이 탭을 새 리비전으로 옮겨 옛 리비전을 가리키는 요청은 그 탭이
    서 있지 않은 리비전이다(「다시 불러와」). 옛 내용이 새 최신으로 서 첫 저장을 되돌리지 않고, 탭이
    쥔 새 리비전 편집본도 그대로다."""
    from capa_simulation.api import write_gate

    tab = "resendtab"
    revision = _revision(host, tab)
    state = _reference_apply(host, revision, "RQ_RUN_RATE", 0.777, tab)
    payload = {"source": f"revision:{revision}", "name": "다시 보낸 누름", "note": ""}
    status, first = _call(host, "POST", "/scenario-edits/revision", payload, tab, key="press-1")
    assert status == 200 and first["data"]["saved"] is True, first
    saved_id = first["data"]["revision_id"]
    assert _cell(saved_id, state) == 0.777
    head = _head(saved_id)
    assert head[0] == saved_id

    calls = _counted_revision_saves(monkeypatch)
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, tab, key="press-2")
    assert status == 200 and body == first, body
    write_gate.SAME_BODY.clear()  # 창이 지났다
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, tab, key="press-3")
    assert status == 200 and body["data"].get("saved") is not True, body
    assert body["data"]["refusal"]["code"] == "seen_missing", body
    assert body["data"]["refusal"]["text"] == scenario_edits.SEEN_MISSING_TEXT
    assert calls == []
    assert _head(saved_id) == head
    assert _cell(head[0], state) == 0.777
    held = scenario_edits.EDITS.held(user="", tab=tab)
    assert [(item.revision_id, item.dirty) for item in held] == [(saved_id, False)]


def test_a_tab_loaded_before_another_save_does_not_save_its_old_revision_over_it(
    host: Any,
) -> None:
    """다른 탭이 저장하기 전에 불러온 탭(한 번도 쓰지 않음)이 옛 리비전을 편집 없이 저장해도 그
    저장을 되돌리지 않는다 — 불러올 때 본 최신이 지금 최신이 아니다(충돌)."""
    stale, fresh = "staletab", "freshtab"
    revision = _revision(host, stale)
    assert _revision(host, fresh) == revision
    state = _reference_apply(host, revision, "RQ_RUN_RATE", 0.555, fresh)
    status, body = _call(
        host,
        "POST",
        "/scenario-edits/revision",
        {"source": f"revision:{revision}", "name": "먼저 저장", "note": ""},
        fresh,
    )
    assert status == 200 and body["data"]["saved"] is True, body
    head = _head(body["data"]["revision_id"])

    status, body = _call(
        host,
        "POST",
        "/scenario-edits/revision",
        {"source": f"revision:{revision}", "name": "낡은 탭", "note": ""},
        stale,
    )
    assert status == 409 and body["error"] == "conflict", body
    assert _head(revision) == head
    assert _cell(head[0], state) == 0.555


def test_a_tab_without_a_load_mark_is_refused_even_on_the_latest_revision(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """불러오기 표지가 없는 탭(서버가 다시 선 뒤 — 표지는 메모리라 비워진다)은 그 탭의 리비전이 지금
    그 시나리오 최신이어도 저장하지 않는다 — 화면에 남은 편집 값은 서버에 없어, 서면 보이는 편집
    없이 저장이 선다. 편집 없는 사이드바 저장은 편집본도 짓지 않고, 편집 적용은 막지 않되 그 뒤의
    사이드바 저장 · 생산 계획 화면 저장도 쓰지 않는다. 거절 글은 「이 탭이 불러온 기록이 서버에
    없습니다 — … 다시 불러온 뒤 편집 · 저장」 이다(재시작인지 모르는 갈래에도 참). 그 글대로 변경을
    버리고 다시 불러오면(표지가 선 탭) 고쳐 저장한다."""
    latest, count = _head(_revision(host, "marklessprobe"))
    restarted = "marklesslatest"
    assert scenario_edits.EDITS.seen_for("", restarted, latest) is None
    calls = _counted_revision_saves(monkeypatch)
    payload = {"source": f"revision:{latest}", "name": "표지 없는 최신", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, restarted)
    assert status == 200 and body["data"]["refusal"] == {
        "code": "seen_missing",
        "text": "이 탭이 불러온 기록이 서버에 없습니다 — "
        "변경을 버리고 다시 불러온 뒤 편집 · 저장하세요.",
    }, body
    assert scenario_edits.EDITS.held(user="", tab=restarted) == []

    _reference_apply(host, latest, "RQ_RUN_RATE", 0.2468, restarted)
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, restarted)
    assert status == 200 and body["data"]["refusal"]["code"] == "seen_missing", body
    assert body["data"]["refusal"]["text"] == scenario_edits.SEEN_MISSING_TEXT
    status, body = _call(
        host, "POST", "/plan/workspaces", {"source": f"revision:{latest}"}, restarted
    )
    assert status == 200, body
    ws = body["data"]
    status, body = _call(
        host,
        "POST",
        f"/plan/workspaces/{ws['ws']}/revision",
        {"name": "표지 없는 계획 화면", "note": "", "expected_epoch": ws["epoch"]},
        restarted,
    )
    assert status == 200 and body["data"]["refusal"]["code"] == "seen_missing", body
    assert body["data"]["refusal"]["text"] == scenario_edits.SEEN_MISSING_TEXT
    assert calls == []
    assert _head(latest) == (latest, count)

    status, body = _call(
        host, "GET", f"/scenario-mgmt/activation?revision={latest}&discard=1", None, restarted
    )
    assert status == 200 and body["data"]["revision_id"] == latest, body
    status, body = _call(host, "POST", "/scenario-edits/discard", {}, restarted)
    assert status == 200 and body["data"]["discarded"] is True, body
    state = _reference_apply(host, latest, "RQ_RUN_RATE", 0.1357, restarted)
    payload = {"source": f"revision:{latest}", "name": "다시 불러온 탭", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, restarted)
    assert status == 200 and body["data"]["saved"] is True, body
    assert _head(latest) == (body["data"]["revision_id"], count + 1)
    assert _cell(body["data"]["revision_id"], state) == 0.1357


def test_a_tab_the_restarted_server_does_not_know_is_refused_a_clone(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """편집을 적용한 탭이 열린 채 서버가 다시 서면(편집본 · 표지는 메모리라 비워진다) 그 탭의 복제는
    쓰지 않고 사이드바 저장과 같은 글로 거절한다 — 서면 복제본은 원 리비전 그대로인데 화면은 편집이
    저장된 줄 안다. 편집 화면이 그 사이 편집본을 새로 열었거나 그 위에 다시 고쳤어도 같다(앞 편집은
    없다). 그 글대로 다시 불러오면 편집을 실은 복제가 서고, 편집 없이 불러온 탭의 복제도 선다."""
    from capa_simulation.api import grid_drafts
    from capa_simulation.persistence.cache import get_scenario_repository
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    made: list[str] = []
    original = DuckDBScenarioRepository.create_scenario

    def counted(self: DuckDBScenarioRepository, request: Any, *args: Any, **kwargs: Any) -> Any:
        made.append(request.scenario_name)
        return original(self, request, *args, **kwargs)

    monkeypatch.setattr(DuckDBScenarioRepository, "create_scenario", counted)
    tab = "restartclone"
    revision = _revision(host, tab)
    _reference_apply(host, revision, "RQ_RUN_RATE", 0.9137, tab)
    production_plan.clear()
    scenario_edits.EDITS.clear()
    grid_drafts.BOOK.clear()

    target = f"/scenario-mgmt/clone?source=revision:{revision}"
    fields = {
        "scenario_name": "재시작 뒤 복제",
        "source_code": "DEMO-RESTART",
        "source_name": "시험 원천",
        "revision_name": "초기",
        "note": "",
    }

    def refused() -> None:
        status, body = _call(host, "POST", target, fields, tab)
        assert status == 200 and body["data"] == {
            "refused": {
                "code": "seen_missing",
                "message": scenario_edits.SEEN_MISSING_TEXT,
                "status": 409,
            }
        }, body
        assert made == []

    refused()
    assert scenario_edits.EDITS.held(user="", tab=tab) == []
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{revision}"}, tab)
    assert status == 200, body
    refused()
    _reference_apply(host, revision, "RQ_RUN_RATE", 0.2222, tab)
    refused()
    held = scenario_edits.EDITS.held(user="", tab=tab)
    assert [(item.revision_id, item.dirty) for item in held] == [(revision, True)]

    activation = f"/scenario-mgmt/activation?revision={revision}"
    status, body = _call(host, "GET", f"{activation}&discard=1", None, tab)
    assert status == 200, body
    status, body = _call(host, "POST", "/scenario-edits/discard", {}, tab)
    assert status == 200 and body["data"]["discarded"] is True, body
    state = _reference_apply(host, revision, "RQ_RUN_RATE", 0.9137, tab)
    status, body = _call(host, "POST", target, fields, tab)
    assert status == 200 and "refused" not in body["data"], body
    assert _cell(body["data"]["revision_id"], state) == 0.9137

    status, body = _call(host, "GET", activation, None, tab)
    assert status == 200, body
    plain = {**fields, "scenario_name": "편집 없이 복제"}
    status, body = _call(host, "POST", target, plain, tab)
    assert status == 200 and "refused" not in body["data"], body
    assert _cell(body["data"]["revision_id"], state) == _cell(revision, state)
    assert made == ["재시작 뒤 복제", "편집 없이 복제"]
    repository = get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))
    names = [item.scenario_name for item in repository.list_scenarios()]
    assert names.count("재시작 뒤 복제") == 1 and names.count("편집 없이 복제") == 1


def test_loading_an_old_revision_and_saving_it_unedited_still_saves(host: Any) -> None:
    """정상 길 — 옛 리비전을 불러오기(확인 창구)로 다시 불러와 편집 없이 새 리비전으로 저장하면
    선다(불러올 때 본 최신이 지금 최신이다). 옛 리비전은 다른 탭이 그 뒤에 저장을 하나 더해
    짓는다."""
    tab = "reloadtab"
    official = _revision(host, "reloadprobe")
    _reference_apply(host, official, "RQ_RUN_RATE", 0.8642, "reloadprobe")
    payload = {"source": f"revision:{official}", "name": "옛 리비전 뒤 저장", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, "reloadprobe")
    assert status == 200 and body["data"]["saved"] is True, body
    head, count = _head(official)
    assert head != official
    status, body = _call(host, "GET", f"/scenario-mgmt/activation?revision={official}", None, tab)
    assert status == 200, body
    status, body = _call(
        host,
        "POST",
        "/scenario-edits/revision",
        {"source": f"revision:{official}", "name": "옛 리비전 다시", "note": ""},
        tab,
    )
    assert status == 200 and body["data"]["saved"] is True, body
    assert _head(official) == (body["data"]["revision_id"], count + 1)


def test_a_second_request_during_the_first_sidebar_save_writes_once(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 누름의 둘째 요청이 첫 요청의 저장소 쓰기 **도중에** 와도 쓰기는 한 번이다 — 둘째는 첫
    쓰기가 끝나기 전에 답하지 않고, 닫힌 편집본의 옛 내용을 다시 쓰지 않으며 첫 성공 답을 그대로
    받는다(제 저장을 「다른 사람이 먼저 저장」 · 「다시 불러와」 로 알리지 않는다)."""
    import threading
    import time

    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    tab = "overlapsave"
    revision = _revision(host, tab)
    state = _reference_apply(host, revision, "RQ_RUN_RATE", 0.333, tab)
    calls: list[str] = []
    entered = threading.Event()
    release = threading.Event()
    original = DuckDBScenarioRepository.save_revision

    def held(self: DuckDBScenarioRepository, scenario_id: str, *args: Any, **kwargs: Any) -> Any:
        calls.append(scenario_id)
        entered.set()
        release.wait(30)
        return original(self, scenario_id, *args, **kwargs)

    monkeypatch.setattr(DuckDBScenarioRepository, "save_revision", held)
    payload = {"source": f"revision:{revision}", "name": "겹친 누름", "note": ""}
    answers: dict[str, tuple[int, Any]] = {}

    def send(name: str, key: str) -> None:
        answers[name] = _call(host, "POST", "/scenario-edits/revision", payload, tab, key=key)

    first = threading.Thread(target=send, args=("first", "overlap-1"))
    first.start()
    try:
        assert entered.wait(30)
        second = threading.Thread(target=send, args=("second", "overlap-2"))
        second.start()
        time.sleep(0.5)
        assert second.is_alive()  # 첫 쓰기가 끝나기 전에는 답하지 않는다
    finally:
        release.set()
    first.join(60)
    second.join(60)

    assert answers["first"][1]["data"]["saved"] is True, answers
    saved_id = answers["first"][1]["data"]["revision_id"]
    assert len(calls) == 1, calls
    assert _head(saved_id)[0] == saved_id and _cell(saved_id, state) == 0.333
    assert answers["second"] == answers["first"], answers


def test_another_tab_saving_the_same_body_is_not_given_the_first_tabs_answer(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 본문 거름은 탭마다다 — 같은 리비전에서 고친 두 탭이 창 안에 같은 본문(같은 원천 · 이름 ·
    메모)으로 저장해도 둘째 탭은 첫 탭의 성공 답(남의 리비전 id)을 받지 않는다. 둘째 탭의 저장은
    제 대조를 지나 충돌이다 — 제 편집이 「저장했습니다」 로 말없이 사라지지 않는다."""
    from capa_simulation.api import write_gate

    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    first_tab, second_tab = "samebodyone", "samebodytwo"
    revision = _revision(host, first_tab)
    assert _revision(host, second_tab) == revision
    state = _reference_apply(host, revision, "RQ_RUN_RATE", 0.1111, first_tab)
    _reference_apply(host, revision, "RQ_RUN_RATE", 0.2222, second_tab)
    payload = {"source": f"revision:{revision}", "name": "두 탭 같은 본문", "note": ""}
    status, first = _call(host, "POST", "/scenario-edits/revision", payload, first_tab, key="one-1")
    assert status == 200 and first["data"]["saved"] is True, first
    head = _head(first["data"]["revision_id"])
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, second_tab, key="two-1")
    assert status == 409 and body["error"] == "conflict", body
    assert _head(revision) == head
    assert _cell(head[0], state) == 0.1111


def test_a_save_that_changed_nothing_does_not_answer_the_next_save_of_the_same_body(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """「바뀐 것 없음」(`saved` 거짓 — 새 리비전 id 가 없다)은 쓴 답이 아니어서 같은 본문 거름이
    남기지 않는다 — 그 뒤 편집을 적용해 창 안에 같은 본문(같은 원천 · 이름 · 메모)으로 누른 저장은
    「바뀐 것 없음」 을 다시 받지 않고 그 편집을 쓴다."""
    from capa_simulation.api import write_gate

    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    tab = "unchangedtab"
    revision = _revision(host, tab)
    _reference_apply(host, revision, "RQ_RUN_RATE", 0.9876, tab)
    payload = {"source": f"revision:{revision}", "name": "바뀐 것 없음 앞", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, tab, key="nochange-0")
    assert status == 200 and body["data"]["saved"] is True, body
    saved_id = body["data"]["revision_id"]

    payload = {"source": f"revision:{saved_id}", "name": "바뀐 것 없음 뒤", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, tab, key="nochange-1")
    assert status == 200 and body["data"]["saved"] is False, body
    assert body["data"]["notice"]["text"].startswith("바뀐 것이 없습니다"), body
    count = _head(saved_id)[1]
    state = _reference_apply(host, saved_id, "RQ_RUN_RATE", 0.8765, tab)
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, tab, key="nochange-2")
    assert status == 200 and body["data"]["saved"] is True, body
    assert _head(saved_id) == (body["data"]["revision_id"], count + 1)
    assert _cell(body["data"]["revision_id"], state) == 0.8765


def _same_body_routes() -> list[tuple[str, int]]:
    """새 서버 `/api/v1` 창구 가운데 같은 본문 거름(`write_gate.once_per_body`)을 지나는 것의 (경로,
    거름 상한) — 창구 표에서 찾는다(손으로 적지 않아 새 창구도 든다)."""
    import inspect

    from capa_simulation.api.app import api_app

    app: Any = api_app()
    while not hasattr(app, "routes"):
        app = app.app
    found = []
    for route in app.routes:
        endpoint: Any = getattr(route, "endpoint", None)
        if getattr(endpoint, "__qualname__", "") == "once_per_body.<locals>.route":
            found.append((route.path, inspect.getclosurevars(endpoint).nonlocals["limit"]))
    return found


def _padded(size: int) -> bytes:
    """꼭 `size` 바이트인 JSON 객체 본문."""
    return b'{"pad":"' + b"x" * (size - 10) + b'"}'


def test_every_same_body_route_prints_only_up_to_its_handlers_own_limit(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 본문 거름을 지나는 창구마다 거름 상한은 처리기 자기 본문 상한과 같다 — 상한 + 1 바이트
    본문은 지문(JSON 풀기 · 다시 쓰기 · 해시)을 뜨지 않고 처리기의 413 이고(쓰지 않는다), 꼭 상한인
    본문은 지문을 한 번 뜨고 처리기가 413 없이 받는다. 거름 상한이 처리기보다 낮으면 처리기가 받는
    본문이 거름 없이 가고(두 번 쓰기), 높거나 처리기 상한이 없으면 처리기가 버릴 · 그대로 풀 큰
    본문을 거름이 먼저 푼다."""
    from capa_simulation.api import write_gate

    routes = _same_body_routes()
    assert {path for path, _limit in routes} >= {
        "/scenario-edits/revision",
        "/scenario-mgmt/clone",
        "/scenario-mgmt/shift",
        "/scenario-mgmt/merge",
        "/scenario-mgmt/extra",
        "/shortening/baselines",
        "/plan/workspaces/{ws}/revision",
    }, routes
    # 지문 한 번이 GIL 을 쥐는 길이는 창구 상한이 묶는다 — 큰 표 상한(생산 계획 붙여넣기 4MB)을
    # 덧붙이는 쓰기 창구에 그대로 쓰면 작업공간 없는 주소로 보낸 큰 본문도 요청마다 다 푼다.
    assert max(limit for _path, limit in routes) <= 256_000, routes
    printed: list[int] = []
    original = write_gate.body_print

    def counted(request: Any, raw: bytes) -> str:
        printed.append(len(raw))
        return original(request, raw)

    monkeypatch.setattr(write_gate, "body_print", counted)
    tab = "limittab"
    status, body = _call(
        host, "POST", "/plan/workspaces", {"source": f"revision:{_revision(host, tab)}"}, tab
    )
    assert status == 200, body
    ws = body["data"]["ws"]
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    for path, limit in routes:
        target = "/api/v1" + path.replace("{ws}", ws)
        assert "{" not in target, path
        printed.clear()
        over = http(host, "POST", target, headers=headers, body=_padded(limit + 1))
        assert over.status == 413 and json.loads(over.body)["error"] == "too_large", (path, over)
        assert printed == [], path
        at = http(host, "POST", target, headers=headers, body=_padded(limit))
        assert at.status != 413, (path, at.body[:200])
        assert printed == [limit], path


def test_printing_a_body_does_not_hold_other_requests(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 본문 지문은 일꾼 스레드에서 뜬다 — 지문을 뜨는 동안에도 같은 서버의 다른 요청(상태
    검사)이 답한다. 이벤트 루프 위에서 뜨면 지문이 끝날 때까지 상태 검사도 서 있다. 지문 함수를
    GIL 을 놓고 기다리는 함수로 바꿔 재는 꼴이라 루프를 놓는 것만 본다 — 실제 JSON 풀기는 GIL 을
    쥐어 그동안 다른 요청도 밀린다(길이는 창구 상한이 묶는다 — `write_gate.once_per_body`)."""
    import asyncio
    import threading

    import asgi_driver

    from capa_simulation.api import write_gate

    entered, finished = threading.Event(), threading.Event()
    original = write_gate.body_print

    def held(request: Any, raw: bytes) -> str:
        entered.set()
        try:
            threading.Event().wait(3)
            return original(request, raw)
        finally:
            finished.set()

    monkeypatch.setattr(write_gate, "body_print", held)
    headers = {"content-type": "application/json", "x-capa-tab": "printtab"}
    payload = json.dumps({"source": "revision:none", "name": "지문 중", "note": ""}).encode()

    async def both() -> tuple[Any, bool, Any]:
        save = asyncio.create_task(
            asgi_driver._http(host, "POST", "/api/v1/scenario-edits/revision", headers, [payload])
        )
        for _ in range(500):
            if entered.is_set():
                break
            await asyncio.sleep(0.01)
        health = await asyncio.wait_for(
            asgi_driver._http(host, "GET", "/_stcore/health", {}, [b""]), timeout=10
        )
        answered_while_printing = entered.is_set() and not finished.is_set()
        return health, answered_while_printing, await save

    health, answered_while_printing, save = asyncio.run(both())
    assert health.status == 200 and save.status < 500
    assert answered_while_printing


def test_a_tab_that_cloned_a_scenario_saves_on_it_without_reloading(host: Any) -> None:
    """복제 응답으로 탭이 새 시나리오에 선다(화면은 불러오기 확인을 따로 부르지 않는다) — 그 탭의
    사이드바 저장이 「다시 불러와」 로 막히지 않는다(복제가 그 탭의 불러올 때 본 최신을 적는다)."""
    tab = "clonedtab"
    revision = _revision(host, tab)
    fields = {
        "scenario_name": "복제 뒤 저장 시험",
        "source_code": "DEMO-CLONE-SAVE",
        "source_name": "시험 원천",
        "revision_name": "초기",
        "note": "",
    }
    status, body = _call(
        host, "POST", f"/scenario-mgmt/clone?source=revision:{revision}", fields, tab
    )
    assert status == 200 and "refused" not in body["data"], body
    cloned = body["data"]["revision_id"]
    _reference_apply(host, cloned, "RQ_RUN_RATE", 0.6789, tab)
    payload = {"source": f"revision:{cloned}", "name": "복제 뒤 저장", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, tab)
    assert status == 200 and body["data"]["saved"] is True, body
    assert _head(cloned) == (body["data"]["revision_id"], 2)


def test_a_save_between_two_presses_keeps_each_same_body_answer(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """복제 → 같은 탭의 사이드바 저장(생산 계획 저장과 같은 `revision_save_sync`) → 창 안 같은 본문
    복제는 첫 복제 답 그대로다. 거꾸로 그 저장 → 같은 탭의 다른 복제 → 창 안 같은 본문 저장도 첫
    저장 답이다 — 덧붙이는 쓰기는 덧붙인 것을 없애거나 바꾸지 않아 그 탭의 같은 본문 칸을 비우지
    않는다(방금 한 저장 뒤에 이름 거절 · 「다시 불러와」 를 보지 않는다)."""
    from capa_simulation.api import write_gate
    from capa_simulation.persistence.cache import get_scenario_repository

    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    tab = "keepclonetab"
    revision = _revision(host, tab)
    fields = {
        "scenario_name": "사이 저장 앞 복제",
        "source_code": "DEMO-KEEP-CLONE",
        "source_name": "시험 원천",
        "revision_name": "초기",
        "note": "",
    }
    target = f"/scenario-mgmt/clone?source=revision:{revision}"
    status, first = _call(host, "POST", target, fields, tab)
    assert status == 200 and "refused" not in first["data"], first
    cloned = first["data"]["revision_id"]
    _reference_apply(host, cloned, "RQ_RUN_RATE", 0.4321, tab)
    payload = {"source": f"revision:{cloned}", "name": "복제 사이 저장", "note": ""}
    status, saved = _call(host, "POST", "/scenario-edits/revision", payload, tab)
    assert status == 200 and saved["data"]["saved"] is True, saved
    status, again = _call(host, "POST", target, fields, tab)
    assert status == 200 and again == first, again
    other = {**fields, "scenario_name": "사이 저장 뒤 다른 복제"}
    standing = f"/scenario-mgmt/clone?source=revision:{saved['data']['revision_id']}"
    status, body = _call(host, "POST", standing, other, tab)
    assert status == 200 and "refused" not in body["data"], body
    status, again = _call(host, "POST", "/scenario-edits/revision", payload, tab)
    assert status == 200 and again == saved, again
    assert _head(cloned) == (saved["data"]["revision_id"], 2)
    database = str(settings.DUCKDB_PATH.resolve())
    names = [item.scenario_name for item in get_scenario_repository(database).list_scenarios()]
    assert names.count("사이 저장 앞 복제") == 1, names


def test_a_home_chip_press_while_the_tab_holds_edits_is_not_a_load(host: Any) -> None:
    """적용 전 편집을 쥔 탭의 HOME 칩 누름은 화면이 사이드바 팝업으로 돌려 리비전을 바꾸지 않는다 —
    그 확인이 그 탭의 불러올 때 본 최신을 남의 저장 뒤로 당기지 않는다. 그 편집을 적용해 저장하면
    남의 저장을 되돌리지 않고 충돌이다."""
    from capa_simulation.persistence.cache import get_scenario_repository

    stale, fresh = "chipstale", "chipfresh"
    revision = _revision(host, stale)
    source = f"revision:{revision}"
    status, body = _call(
        host, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE", "source": source}, stale
    )
    assert status == 200, body
    state = body["data"]
    status, body = _call(
        host,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [_op(state, 1, 0, 0, 0.444)]},
        stale,
    )
    assert status == 200, body
    rev = body["data"]["rev"]
    held = scenario_edits.EDITS.slot("", stale)
    assert held is not None and not held.dirty

    assert _revision(host, fresh) == revision
    _reference_apply(host, revision, "RQ_RUN_RATE", 0.4321, fresh)
    payload = {"source": source, "name": "칩 앞 저장", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, fresh)
    assert status == 200 and body["data"]["saved"] is True, body
    head = _head(body["data"]["revision_id"])

    official = get_scenario_repository(
        str(settings.DUCKDB_PATH.resolve())
    ).latest_official_release()
    assert official is not None and official.revision_id == revision
    seen = scenario_edits.EDITS.seen_for("", stale, revision)
    assert seen is not None and seen != head[0]
    status, body = _call(
        host,
        "GET",
        f"/views/home/chip-check?index=0&scenario={official.scenario_id}&revision={revision}",
        None,
        stale,
    )
    assert status == 200 and body["data"]["action"] == "load", body
    # 불러오기가 아니다 — 그 탭이 본 최신은 칩 앞 값 그대로다(남의 저장으로 당기지 않는다).
    assert scenario_edits.EDITS.seen_for("", stale, revision) == seen

    status, body = _call(
        host,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": rev},
        stale,
    )
    assert status == 200 and body["data"]["applied_now"] is True, body
    payload = {"source": source, "name": "낡은 칩 탭", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, stale)
    assert status == 409 and body["error"] == "conflict", body
    assert _head(revision) == head
    assert _cell(head[0], state) == 0.4321


def test_a_reload_resuming_the_tabs_edit_keeps_the_latest_it_saw(host: Any) -> None:
    """새로고침 뒤 첫 상태(질의 resume)가 그 탭이 쥔 편집본으로 이어 서도 불러오기가 아니다 — 그
    탭이 본 최신은 앞 값 그대로다(남의 저장으로 당기지 않는다). 그 뒤 편집본이 버려지고(오래 고치지
    않아 만료) 다시 고쳐 저장해도 남의 저장을 덮지 않고 충돌이다."""
    from capa_simulation.api import draft_life

    stale, fresh = "resumestale", "resumefresh"
    revision = _revision(host, stale)
    _reference_apply(host, revision, "RQ_RUN_RATE", 0.3141, stale)
    seen = scenario_edits.EDITS.seen_for("", stale, revision)
    assert seen is not None
    assert _revision(host, fresh) == revision
    state = _reference_apply(host, revision, "RQ_RUN_RATE", 0.2718, fresh)
    payload = {"source": f"revision:{revision}", "name": "이어 쓰기 앞 저장", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, fresh)
    assert status == 200 and body["data"]["saved"] is True, body
    head = _head(body["data"]["revision_id"])
    assert head[0] != seen

    status, body = _call(host, "GET", f"/shell/status?resume=revision:{revision}", tab=stale)
    assert status == 200 and str(body["data"]["meta"]["revision"]) == revision, body
    assert scenario_edits.EDITS.seen_for("", stale, revision) == seen

    draft_life.drop_tab("", stale)
    _reference_apply(host, revision, "RQ_RUN_RATE", 0.1618, stale)
    payload = {"source": f"revision:{revision}", "name": "이어 쓴 낡은 탭", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, stale)
    assert status == 409 and body["error"] == "conflict", body
    assert _head(revision) == head
    assert _cell(head[0], state) == 0.2718


def test_the_first_state_reads_the_latest_before_opening_the_revision(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """첫 상태는 불러올 때 본 최신을 리비전을 열기 **앞에서** 읽는다 — 연 뒤에 읽으면 여는 사이 든
    남의 저장을 그 탭이 본 것으로 적어, 그 탭의 저장이 남의 저장을 말없이 덮는다. 공식버전은 앞
    탭이 먼저 세운다(첫 시드가 여는 자리에서 서면 그때는 연 뒤 최신이다)."""
    _revision(host, "firstseed")
    order: list[str] = []
    real_open = calc_entry.open_source
    real_latest = scenario_edits.latest_revisions

    def opened(*args: Any, **kwargs: Any) -> Any:
        order.append("open")
        return real_open(*args, **kwargs)

    def read(database: str) -> dict[str, str]:
        order.append("latest")
        return real_latest(database)

    monkeypatch.setattr(calc_entry, "open_source", opened)
    monkeypatch.setattr(scenario_edits, "latest_revisions", read)
    revision = _revision(host, "firstorder")
    assert order == ["latest", "open"], order
    assert scenario_edits.EDITS.seen_for("", "firstorder", revision) is not None


def _stale_tab_with_a_pending_draft(
    host: Any, stale: str, fresh: str, value: float
) -> tuple[str, dict[str, Any], int, tuple[str, int]]:
    """낡은 탭 — 리비전 R 에 적용 전 표 초안 하나를 쥔 채, 다른 탭이 R 을 고쳐 저장한다(머리가
    앞선다)."""
    revision = _revision(host, stale)
    source = f"revision:{revision}"
    status, body = _call(
        host, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE", "source": source}, stale
    )
    assert status == 200, body
    state = body["data"]
    status, body = _call(
        host,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [_op(state, 1, 0, 0, 0.444)]},
        stale,
    )
    assert status == 200, body
    rev = body["data"]["rev"]
    assert _revision(host, fresh) == revision
    _reference_apply(host, revision, "RQ_RUN_RATE", value, fresh)
    payload = {"source": source, "name": "남이 먼저 저장", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, fresh)
    assert status == 200 and body["data"]["saved"] is True, body
    return revision, state, rev, _head(body["data"]["revision_id"])


def test_a_confirmed_load_whose_discard_never_came_keeps_the_edit_stale(host: Any) -> None:
    """확인한 불러오기는 편집 버리기보다 먼저 온다(화면 차례) — 버리기가 끊겨 적용 전 편집이 남으면
    그 편집은 불러올 때 본 최신을 새로 하지 않는다. 그 편집을 적용해 저장하면 남의 저장을 덮지 않고
    충돌이다."""
    from capa_simulation.persistence.cache import get_scenario_repository

    stale, fresh = "discardlost", "discardlostfresh"
    revision, state, rev, head = _stale_tab_with_a_pending_draft(host, stale, fresh, 0.5432)
    official = get_scenario_repository(
        str(settings.DUCKDB_PATH.resolve())
    ).latest_official_release()
    assert official is not None and official.revision_id == revision
    query = f"scenario={official.scenario_id}&revision={revision}&discard=1"
    status, body = _call(host, "GET", f"/scenario-mgmt/activation?{query}", None, stale)
    assert status == 200 and body["data"]["revision_id"] == revision, body

    status, body = _call(
        host,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": rev},
        stale,
    )
    assert status == 200 and body["data"]["applied_now"] is True, body
    payload = {"source": f"revision:{revision}", "name": "버리기 끊긴 탭", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, stale)
    assert status == 409 and body["error"] == "conflict", body
    assert _head(revision) == head
    assert _cell(head[0], state) == 0.5432


def test_a_confirmed_load_then_discard_saves_on_the_loaded_revision(host: Any) -> None:
    """확인한 불러오기 뒤 편집 버리기(화면 차례 그대로) — 그 탭은 다시 불러오지 않고 고쳐 저장한다
    (불러오기가 적은 본 최신이 버리기 뒤에도 남는다)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    stale, fresh = "discardok", "discardokfresh"
    revision, _state, _rev, head = _stale_tab_with_a_pending_draft(host, stale, fresh, 0.6543)
    official = get_scenario_repository(
        str(settings.DUCKDB_PATH.resolve())
    ).latest_official_release()
    assert official is not None and official.revision_id == revision
    query = f"scenario={official.scenario_id}&revision={revision}&discard=1"
    status, body = _call(host, "GET", f"/scenario-mgmt/activation?{query}", None, stale)
    assert status == 200 and body["data"]["revision_id"] == revision, body
    status, body = _call(host, "POST", "/scenario-edits/discard", {}, stale)
    assert status == 200 and body["data"]["discarded"] is True, body

    _reference_apply(host, revision, "RQ_RUN_RATE", 0.7654, stale)
    payload = {"source": f"revision:{revision}", "name": "버리고 불러온 탭", "note": ""}
    status, body = _call(host, "POST", "/scenario-edits/revision", payload, stale)
    assert status == 200 and body["data"]["saved"] is True, body
    assert _head(revision)[1] == head[1] + 1
