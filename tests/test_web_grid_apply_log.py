# Purpose: 적용 기록 — 적용 뒤 껍데기에 남는 「적용 n칸」 기록 · 되돌리기 뒤 빠짐 · 셈 밖을 지킨다.
"""grid-17 — 「변경사항 적용」 뒤에도 그 표 껍데기(appliedLog)에 적용 기록(시각 · 칸마다 앞 → 새)이
남는다(최근이 위). 두 번 적용하면 둘, 적용 되돌리기 뒤 그 기록이 빠지고, 편집본이 끝나면(리비전 저장
— forget_applied) 비운다. 적용 전 셈(counts · 사이드바)에는 들지 않는다. 그 탭 편집본 안에서만
— 남에게 보이는 2단계는 held_part."""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, grid_drafts, production_plan, scenario_edits
from capa_simulation.api.host import create_host


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("logdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    production_plan.clear()
    grid_drafts.BOOK.clear()
    scenario_edits.EDITS.clear()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    production_plan.clear()
    grid_drafts.BOOK.clear()
    scenario_edits.EDITS.clear()
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _post(app: Any, target: str, body: dict[str, Any], tab: str) -> tuple[int, Any]:
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    response = http(app, "POST", target, body=json.dumps(body).encode("utf-8"), headers=headers)
    return response.status, json.loads(response.body)


def _apply(host: Any, tab: str, n: int, value: str) -> dict[str, Any]:
    status, body = _post(host, "/api/v1/reference-data/grids", {"table": "RQ_RUN_RATE"}, tab)
    assert status == 200, body
    state = body["data"]
    shell = state["shell"]
    ops = [
        {
            "seq": k + 1,
            "at": float(k + 1),
            "gen": state["gen"],
            "op": "write",
            "rows": [shell["keys"][k]],
            "cols": [shell["valueCols"][0]],
            "values": [[value]],
        }
        for k in range(n)
    ]
    status, body = _post(
        host,
        f"/api/v1/grid-drafts/{state['draft_id']}/ops",
        {"mount": f"m{value}", "known_rev": state["rev"], "ops": ops},
        tab,
    )
    assert status == 200 and body["data"]["counts"]["cells"] == n, body
    status, body = _post(
        host,
        f"/api/v1/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
        tab,
    )
    assert status == 200 and body["data"]["applied_now"] is True, body
    applied: dict[str, Any] = body["data"]
    return applied


def test_an_apply_leaves_one_record_with_before_and_after(host: Any) -> None:
    applied = _apply(host, "log1", 3, "0.31")
    log = applied["shell"]["appliedLog"]
    assert len(log) == 1 and len(log[0]["cells"]) == 3
    where, month, before, after = log[0]["cells"][0]
    assert where and month == applied["shell"]["valueCols"][0]
    assert after == pytest.approx(0.31) and before != after
    assert len(log[0]["at"]) == 5 and log[0]["at"][2] == ":"
    # 적용 전 셈 밖 — 적용 뒤 고친 칸 0.
    assert applied["counts"]["cells"] == 0


def test_two_applies_are_two_records_and_undo_drops_the_last(host: Any) -> None:
    _apply(host, "log2", 1, "0.41")
    second = _apply(host, "log2", 2, "0.42")
    log = second["shell"]["appliedLog"]
    assert [len(entry["cells"]) for entry in log] == [2, 1]
    status, body = _post(
        host, f"/api/v1/reference-data/grids/{second['draft_id']}/undo-apply", {}, "log2"
    )
    assert status == 200, body
    assert [len(entry["cells"]) for entry in body["data"]["shell"]["appliedLog"]] == [1]


def test_forget_applied_empties_the_records_of_that_edit_copy(host: Any) -> None:
    applied = _apply(host, "log3", 1, "0.51")
    edit_id = applied["edit_id"]
    assert grid_drafts.apply_shell(edit_id, "RQ_RUN_RATE", -1, None)["appliedLog"]
    grid_drafts.forget_applied(edit_id)
    assert grid_drafts.apply_shell(edit_id, "RQ_RUN_RATE", -1, None)["appliedLog"] == []
