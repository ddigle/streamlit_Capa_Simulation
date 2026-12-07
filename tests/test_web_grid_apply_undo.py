# Purpose: 적용 되돌리기 — 생산 계획 · 기준 정보에서 칸을 고쳐 적용한 바로 뒤 한 번 되돌림을 지킨다.
"""grid-09 — 「변경사항 적용」 한 바로 뒤 빈 이력의 되돌리기는 그 적용으로 바뀐 칸을 모두 앞 값으로
돌리고(편집본 판 +1 · 알림 한 줄), 그 표에서 칸을 하나라도 고치거나 그 사이 다른 적용이 끼면
「되돌릴 편집이 없습니다」 로 거절한다. 한 번뿐 — 되돌린 뒤 또 되돌리기도 거절. 덩이는 그 탭
편집본 안에서만 산다(남에게 보이지 않음)."""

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

    folder = tmp_path_factory.mktemp("undodb")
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


def _cells(shell: dict[str, Any], n: int) -> list[tuple[int, int, float]]:
    out: list[tuple[int, int, float]] = []
    for r, row in enumerate(shell["values"]):
        for c, value in enumerate(row):
            if isinstance(value, (int, float)) and value > 0 and len(out) < n:
                out.append((r, c, float(value)))
    return out


def _write(app: Any, grid: dict[str, Any], picks: list[tuple[int, int, float]], tab: str) -> int:
    shell = grid["shell"]
    ops = [
        {
            "seq": k + 1,
            "at": float(k + 1),
            "gen": grid["gen"],
            "op": "write",
            "rows": [shell["keys"][r]],
            "cols": [shell["valueCols"][c]],
            "values": [[str(round(value + 7, 4))]],
        }
        for k, (r, c, value) in enumerate(picks)
    ]
    status, body = _post(
        app,
        f"/api/v1/grid-drafts/{grid['draft_id']}/ops",
        {"mount": "m1", "known_rev": grid["rev"], "ops": ops},
        tab,
    )
    assert status == 200, body
    rev: int = body["data"]["rev"]
    return rev


def test_plan_apply_then_undo_restores_the_cells_once(host: Any) -> None:
    tab = "undo-plan"
    status, body = _post(host, "/api/v1/plan/workspaces", {}, tab)
    assert status == 200
    ws = body["data"]
    base = f"/api/v1/plan/workspaces/{ws['ws']}"
    status, body = _post(host, f"{base}/grids/pkg", {}, tab)
    grid = body["data"]["grid"]
    assert grid["shell"]["applyUndo"] is False and grid["shell"]["appliedLog"] == []
    picks = _cells(grid["shell"], 5)
    rev = _write(host, grid, picks, tab)
    status, body = _post(
        host,
        f"{base}/grids/pkg/apply",
        {"draft_id": grid["draft_id"], "expected_rev": rev, "expected_epoch": ws["epoch"]},
        tab,
    )
    assert status == 200, body
    applied = body["data"]
    epoch = applied["ws"]["epoch"]
    after = applied["grid"]
    assert after["shell"]["applyUndo"] is True
    assert (
        len(after["shell"]["appliedLog"]) == 1
        and len(after["shell"]["appliedLog"][0]["cells"]) == 5
    )
    status, body = _post(
        host,
        f"{base}/grids/pkg/undo-apply",
        {"draft_id": after["draft_id"], "expected_epoch": epoch},
        tab,
    )
    assert status == 200, body
    undone = body["data"]
    assert undone["ws"]["epoch"] == epoch + 1
    assert undone["notice"]["text"].startswith("PKG PLAN 적용을 되돌렸습니다")
    back = undone["grid"]["shell"]
    for r, c, value in picks:
        assert back["values"][r][c] == pytest.approx(value)
    assert back["applyUndo"] is False and back["appliedLog"] == []
    # 한 번뿐 — 또 되돌리기는 거절.
    status, body = _post(
        host,
        f"{base}/grids/pkg/undo-apply",
        {"draft_id": undone["grid"]["draft_id"], "expected_epoch": epoch + 1},
        tab,
    )
    assert status == 409 and body["error"] == "nothing"
    assert body["message"] == grid_drafts.UNDO_EMPTY


def test_plan_undo_is_refused_after_a_cell_edit(host: Any) -> None:
    tab = "undo-plan2"
    status, body = _post(host, "/api/v1/plan/workspaces", {}, tab)
    ws = body["data"]
    base = f"/api/v1/plan/workspaces/{ws['ws']}"
    status, body = _post(host, f"{base}/grids/pkg", {}, tab)
    grid = body["data"]["grid"]
    rev = _write(host, grid, _cells(grid["shell"], 1), tab)
    status, body = _post(
        host,
        f"{base}/grids/pkg/apply",
        {"draft_id": grid["draft_id"], "expected_rev": rev, "expected_epoch": ws["epoch"]},
        tab,
    )
    after = body["data"]["grid"]
    epoch = body["data"]["ws"]["epoch"]
    _write(host, after, _cells(after["shell"], 1), tab)
    status, body = _post(
        host,
        f"{base}/grids/pkg/undo-apply",
        {"draft_id": after["draft_id"], "expected_epoch": epoch},
        tab,
    )
    assert status == 409 and body["error"] == "nothing"


def _ref_apply(host: Any, table: str, tab: str) -> dict[str, Any]:
    status, body = _post(host, "/api/v1/reference-data/grids", {"table": table}, tab)
    assert status == 200, body
    state = body["data"]
    picks = [
        (r, c, min(value, 0.5) if table == "RQ_RUN_RATE" else value)
        for r, c, value in _cells(state["shell"], 2)
    ]
    shell = state["shell"]
    ops = [
        {
            "seq": k + 1,
            "at": float(k + 1),
            "gen": state["gen"],
            "op": "write",
            "rows": [shell["keys"][r]],
            "cols": [shell["valueCols"][c]],
            "values": [["0.33" if table == "RQ_RUN_RATE" else "77"]],
        }
        for k, (r, c, _value) in enumerate(picks)
    ]
    status, body = _post(
        host,
        f"/api/v1/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": ops},
        tab,
    )
    assert status == 200, body
    status, body = _post(
        host,
        f"/api/v1/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
        tab,
    )
    assert status == 200 and body["data"]["applied_now"] is True, body
    applied: dict[str, Any] = body["data"]
    applied["before"] = state["shell"]["values"]
    applied["picks"] = picks
    return applied


def test_reference_apply_then_undo_restores_and_refuses_twice(host: Any) -> None:
    tab = "undo-ref"
    applied = _ref_apply(host, "RQ_RUN_RATE", tab)
    assert applied["shell"]["applyUndo"] is True
    status, body = _post(
        host, f"/api/v1/reference-data/grids/{applied['draft_id']}/undo-apply", {}, tab
    )
    assert status == 200, body
    undone = body["data"]
    for r, c, _value in applied["picks"]:
        assert undone["shell"]["values"][r][c] == pytest.approx(applied["before"][r][c])
    assert undone["notes"][0]["full"].startswith("효율 적용을 되돌렸습니다")
    assert undone["shell"]["applyUndo"] is False
    status, body = _post(
        host, f"/api/v1/reference-data/grids/{applied['draft_id']}/undo-apply", {}, tab
    )
    assert status == 409 and body["error"] == "nothing"


def test_reference_undo_is_refused_after_another_screens_apply(host: Any) -> None:
    tab = "undo-ref2"
    applied = _ref_apply(host, "RQ_RUN_RATE", tab)
    # 같은 탭 편집본을 다른 표 적용이 바꿈(편집본 판이 오름) — 덮어쓰지 않는다.
    _ref_apply(host, "RQ_UPEH", tab)
    status, body = _post(
        host, f"/api/v1/reference-data/grids/{applied['draft_id']}/undo-apply", {}, tab
    )
    assert status == 409 and body["error"] == "nothing"
