# Purpose: 새로고침 뒤 편집본 이어 쓰기 · 확인 없는 불러오기 거절 · CSV 등록 편집본 버림을 지킨다.

"""탭마다 하나인 서버 시나리오 편집본(`api.scenario_edits`)과 그 탭의 리비전이 어긋나지 않게.

- **새로고침**(상태 설계 3-3 권고): 탭 표지는 새로고침에도 남아 서버 편집본은 그대로다. 껍데기 첫
  상태(질의 `resume`)는 그 탭이 버리면 사라지는 편집을 쥔 편집본의 리비전 · 브라우저가 적어 둔
  조회기간으로 선다(편집본 `draft:<번호>` — 머리 띠 「미저장 변경」). 버릴 것이 없거나 다른 탭 ·
  서버가 모르는 탭이면 지금처럼 최신 공식버전 · 프리셋이다. 질의 `resume` 이 없는 첫 상태(지문
  도구 · 다른 부르는 쪽)는 그대로다.
- **확인 없는 불러오기**: 그 탭이 버릴 것을 쥐었는데 「변경을 버리고 불러오기」 확인(`discard=1`)이
  없으면 불러오기 확인 창구가 지금 화면 거부 글로 거절한다.
- **CSV 등록**: 새 리비전을 올리며 그 탭의 편집본을 버린다(지금 `finish_registration` 의 활성화).
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, production_plan, scenario_edits
from capa_simulation.api.host import create_host

TAB = "resumetab"
OTHER_TAB = "resumeother"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.api import grid_drafts
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("resumedb")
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


def _status(app: Any, query: str = "", tab: str = TAB) -> dict[str, Any]:
    status, body = _call(app, "GET", f"/shell/status{query}", tab=tab)
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def _reference_draft(app: Any, revision: str, value: float, *, apply: bool) -> dict[str, Any]:
    """기준 정보 가동률 표 첫 칸을 고친다 — `apply` 면 편집본에 적용, 아니면 적용 전 초안."""
    source = f"revision:{revision}"
    status, body = _call(
        app, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE", "source": source}
    )
    assert status == 200, body
    state: dict[str, Any] = body["data"]
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [_op(state, 1, 0, 0, value)]},
    )
    assert status == 200, body
    if apply:
        status, body = _call(
            app,
            "POST",
            f"/reference-data/grids/{state['draft_id']}/apply",
            {"expected_rev": body["data"]["rev"]},
        )
        assert status == 200 and body["data"]["applied_now"] is True, body
    return state


def _second_revision(app: Any, official: str) -> str:
    """공식 아닌 리비전 하나 — 편집을 적용해 「새 리비전 저장」 으로 쓴다(탭 편집본은 새 리비전에
    다시 선다)."""
    _reference_draft(app, official, 0.31, apply=True)
    payload = {"source": f"revision:{official}", "name": "이어 쓰기 시험", "note": ""}
    status, body = _call(app, "POST", "/scenario-edits/revision", payload)
    assert status == 200 and body["data"]["saved"] is True, body
    return str(body["data"]["revision_id"])


def _discard(app: Any, tab: str = TAB) -> None:
    status, body = _call(app, "POST", "/scenario-edits/discard", {}, tab=tab)
    assert status == 200, body


def test_a_reload_resumes_the_tab_on_the_revision_its_unsaved_edit_stands_on(host: Any) -> None:
    # 탭의 첫 상태(질의 resume — 화면 queries.ts) — 서버가 그 탭이 불러올 때 본 최신을 적는다.
    official = str(_status(host, "?resume=")["meta"]["revision"])
    other = _second_revision(host, official)
    assert other != official
    _reference_draft(host, other, 0.57, apply=True)
    held = scenario_edits.EDITS.slot("", TAB)
    assert held is not None and held.revision_id == other and held.unsaved

    plain = _status(host)
    # 질의 resume 이 없는 첫 상태는 지금처럼 최신 공식버전이다(지문 도구 · 다른 부르는 쪽).
    assert plain["meta"]["revision"] == official

    period = [202602, 202606]
    resumed = _status(
        host,
        f"?resume=revision:{other}&resume_from={period[0]}&resume_to={period[1]}",
    )
    assert resumed["meta"]["revision"] == other
    assert resumed["meta"]["source"] == f"draft:{held.edit_id}"
    assert resumed["meta"]["period"] == period
    # 머리 띠 · 시나리오 줄 배지가 첫 응답부터 「미저장 변경」 이다.
    assert "미저장 변경" in resumed["header"]["top"] + resumed["header"]["bottom"]
    scenario_row = next(row for row in resumed["conditions"]["rows"] if row["slug"] == "scenario")
    assert scenario_row["status"]["text"] == "미저장 변경"

    # 적어 둔 계산 대상이 다른 리비전이면 조회기간 힌트는 버리고 그 리비전 프리셋이다.
    preset = _status(host, f"?source=revision:{other}")["meta"]["period"]
    stray = _status(host, f"?resume=revision:{official}&resume_from=202601&resume_to=202602")
    assert stray["meta"]["revision"] == other and stray["meta"]["period"] == preset
    # 빈 resume(적어 둔 것이 없는 탭)도 편집본으로 선다.
    assert _status(host, "?resume=")["meta"]["revision"] == other
    # 꼴이 깨진 조회기간 힌트는 버리고 프리셋이다(첫 상태가 422 로 막히지 않는다).
    broken = _status(host, f"?resume=revision:{other}&resume_from=2026xx&resume_to=202613")
    assert broken["meta"]["revision"] == other and broken["meta"]["period"] == preset

    # 다른 탭(탭 복제 — 새 표지)과 서버가 모르는 탭은 공식버전이다.
    assert _status(host, "?resume=", tab=OTHER_TAB)["meta"]["revision"] == official
    # 편집본은 그대로 남아 있다 — 이어 쓴 탭의 편집 화면이 409 없이 연다.
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{other}"})
    assert status == 200 and body["data"]["unsaved"] is True, body

    _discard(host)
    assert _status(host, "?resume=")["meta"]["revision"] == official


def test_a_pending_only_edit_also_resumes_and_a_clean_one_does_not(host: Any) -> None:
    _discard(host)
    official = str(_status(host)["meta"]["revision"])
    from capa_simulation.persistence.cache import get_scenario_repository

    repository = get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))
    scenario = next(item for item in repository.list_scenarios() if item.status == "ACTIVE")
    other = next(
        item.revision_id
        for item in repository.list_revisions(scenario.scenario_id)
        if item.revision_id != official
    )
    # 편집 없이 연 편집본(깨끗함)은 이어 쓰지 않는다 — 새로고침 = 새 세션(지금).
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{other}"})
    assert status == 200 and body["data"]["unsaved"] is False, body
    assert _status(host, f"?resume=revision:{other}")["meta"]["revision"] == official
    # 적용 전 초안만 남은 편집본(다른 리비전을 열면 초안과 함께 말없이 버려진다)은 이어 쓴다.
    _reference_draft(host, other, 0.66, apply=False)
    held = scenario_edits.EDITS.slot("", TAB)
    assert held is not None and not held.dirty
    resumed = _status(host, f"?resume=revision:{other}")
    assert resumed["meta"]["revision"] == other
    # 적용한 편집이 없으면 배지는 서지 않는다(계산 대상 토큰이 리비전 그대로).
    assert "미저장 변경" not in resumed["header"]["top"] + resumed["header"]["bottom"]
    _discard(host)


def test_a_load_without_the_discard_check_is_refused_while_the_tab_holds_edits(
    host: Any,
) -> None:
    from capa_simulation.api.scenario_mgmt import DISCARD_REFUSAL

    _discard(host)
    official = str(_status(host)["meta"]["revision"])
    target = f"/scenario-mgmt/activation?revision={official}"
    status, body = _call(host, "GET", target)
    assert status == 200, body
    _reference_draft(host, official, 0.48, apply=False)
    status, body = _call(host, "GET", target)
    assert (status, body["error"], body["message"]) == (409, "unsaved_edits", DISCARD_REFUSAL)
    # 「변경을 버리고 불러오기」 를 체크한 누름은 지난다(화면은 그 뒤 버리기 창구를 부른다).
    status, body = _call(host, "GET", f"{target}&discard=1")
    assert status == 200 and body["data"]["revision_id"] == official, body
    # 다른 탭은 이 탭의 편집과 상관없다.
    status, body = _call(host, "GET", target, tab=OTHER_TAB)
    assert status == 200, body
    _discard(host)
    status, body = _call(host, "GET", target)
    assert status == 200, body


def test_a_csv_registration_drops_the_tabs_edit_like_the_current_activation(host: Any) -> None:
    from source_csv_samples import demo_core_rows, source_csv_bytes
    from test_source_csv import _with_custom

    _discard(host)
    official = str(_status(host)["meta"]["revision"])
    _reference_draft(host, official, 0.52, apply=True)
    assert scenario_edits.EDITS.slot("", TAB) is not None
    response = http(
        host,
        "POST",
        f"/api/v1/scenario-mgmt/register/csv/inspect?name={quote('demo-resume.csv')}",
        headers={"content-type": "text/csv", "x-capa-tab": TAB},
        body=source_csv_bytes(_with_custom(demo_core_rows())),
    )
    assert response.status == 200, response.body
    data = json.loads(response.body)["data"]
    prefill = data["prefill"]["DEMO-SIM-1"]
    status, body = _call(
        host,
        "POST",
        "/scenario-mgmt/register/csv/save",
        {
            "file_id": data["file_id"],
            "code": "DEMO-SIM-1",
            "source_name": prefill["source_name"],
            "scenario_name": "이어 쓰기 CSV 등록",
            "revision_name": prefill["revision_name"],
            "registered_at": "",
            "note": "",
        },
    )
    assert status == 200 and "refused" not in body["data"], body
    assert body["data"]["discarded_edit"] is True
    assert scenario_edits.EDITS.slot("", TAB) is None
    # 새 리비전의 편집 화면이 409 없이 연다.
    revision = body["data"]["revision_id"]
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{revision}"})
    assert status == 200 and body["data"]["revision_id"] == revision, body
