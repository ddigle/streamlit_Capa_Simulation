# Purpose: 기준 정보 편집 표 껍데기의 범위 밖 칸 목록과 칸 검증 · 적용이 그대로인지 지킨다.
"""grid-14 — 상한이 있는 표(효율 · Lot · WF 측정률)의 껍데기에 불러온 값 가운데 형식 범위 밖 칸
[줄, 값 칸] 목록을 싣는다(지문 덩이 build_base 본문 밖 — 뷰 덩이 `*.grid` 는 그대로). 보기만이라
같은 값을 다시 적어도 오류가 아니고(편집 표 명세 12) 다른 칸 적용을 막지 않는다."""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount

from capa_simulation import settings
from capa_simulation.api import calc_entry, grid_drafts, reference_data, scenario_edits
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.services import edit_grid as eg


@pytest.fixture(scope="module")
def app(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.api.host import use_data_dir
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("refout")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    grid_drafts.BOOK.clear()
    scenario_edits.EDITS.clear()
    use_data_dir(folder)
    inner = Starlette(routes=[*reference_data.routes(), *grid_drafts.routes()])
    yield Starlette(
        routes=[Mount("/api/v1", app=inner)], middleware=[Middleware(RequestIdentityGate)]
    )
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    grid_drafts.BOOK.clear()
    scenario_edits.EDITS.clear()


def _call(app: Any, method: str, path: str, body: Any = None) -> tuple[int, Any]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": "tabO"}
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _op(gen: str, seq: int, row: str, col: str, value: Any) -> dict[str, Any]:
    return {"seq": seq, "at": seq, "gen": gen, "op": "write", "rows": [row], "cols": [col]} | {
        "values": [[value]]
    }


def _plant(state: dict[str, Any], cells: list[tuple[int, int, float]]) -> grid_drafts.GridDraft:
    """원천 값에 범위 밖 값을 심는다(합성 — 원천 효율 104% · 120% 든 표와 같은 꼴)."""
    item = grid_drafts.BOOK.get(state["draft_id"], "")
    assert item is not None
    frame = item.template.copy()
    months = list(item.spec.value_columns)
    for row, col, value in cells:
        frame.loc[frame.index[row], months[col]] = value
    item.template = frame
    item.index = eg.build_index(frame, item.spec)
    return item


def test_only_tables_with_an_upper_bound_carry_the_list(app: Any) -> None:
    for table, carries in (
        ("RQ_RUN_RATE", True),
        ("RQ_LOT_RATIO", True),
        ("RQ_WF_RATIO", True),
        ("RQ_UPEH", False),
        ("RQ_VITAL", False),
        ("RQ_RUN_DAY", False),
        ("RQ_EQP_OWN", False),
    ):
        status, body = _call(app, "POST", "/reference-data/grids", {"table": table})
        assert status == 200, (table, body)
        assert ("outOfRange" in body["data"]["shell"]) is carries, table


def test_out_of_range_cells_ride_in_the_shell_and_do_not_block(app: Any) -> None:
    status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE"})
    assert status == 200, body
    state = body["data"]
    item = _plant(state, [(0, 0, 1.04), (1, 0, 1.2)])
    assert grid_drafts.out_of_range(item) == [[0, 0], [1, 0]]
    status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE"})
    assert status == 200 and body["data"]["draft_id"] == state["draft_id"]
    shell = body["data"]["shell"]
    assert shell["outOfRange"] == [[0, 0], [1, 0]]
    # 같은 값을 다시 적어도 오류가 아니다(원본과 같은 값은 범위 검사 안 함 — 명세 12 그대로).
    gen, rev = body["data"]["gen"], body["data"]["rev"]
    keys, months = shell["keys"], shell["valueCols"]
    ops = [_op(gen, 1, keys[0], months[0], 1.04), _op(gen, 2, keys[2], months[0], 0.9)]
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": rev, "ops": ops},
    )
    assert status == 200, body
    assert body["data"]["counts"]["errors"] == 0
    # 적용은 막지 않는다 — 범위 밖 원본 칸은 고칠 칸 셈 밖.
    status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
    )
    assert status == 200, body
    assert body["data"]["applied_now"] is True
    assert [1, 0] in body["data"]["shell"]["outOfRange"]


def test_the_view_grid_block_does_not_carry_the_list(app: Any) -> None:
    status, body = _call(app, "GET", "/views/reference-data/RQ_RUN_RATE")
    if status == 404:
        pytest.skip("뷰 창구가 이 앱 조립에 없음")
    block = body["data"]["blocks"]["reference_data/RQ_RUN_RATE.grid"]
    assert "outOfRange" not in block
