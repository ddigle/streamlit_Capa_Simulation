# Purpose: 서랍 카드 이름 — op 가 하나로 정해질 때만 동작 이름 · 적용 칸 줄은 첫 분류 칸을 지킨다.
"""X9(grid-16 · 17 · 18 뒤 고침) — 한 요청에 안 바뀐 넓은 op 뒤 그 범위 안 좁은 op 가 오면
새 걸음을 지은 op 가 하나로 정해지지 않으므로 이름 없이(「card.cells」 — 칸 묶음만) 싣고,
정해지는 묶음(붙여넣기 뒤 칸 고침 · 칸 고침 뒤 채우기)은 지금처럼 동작 이름을 단다. 적용 기록
칸 줄 글은 분류 칸 전부를 잇지 않고 첫 분류 칸 하나 — 기준 정보 공정 칸은 그 편집 표가
그리는 표시명과 같은 글이다. 서비스 쪽(edit_grid)은 그대로."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount

from capa_simulation import settings
from capa_simulation.api import calc_entry, grid_drafts, production_plan, scenario_edits
from capa_simulation.api.host import create_host
from capa_simulation.api.identity_gate import RequestIdentityGate


@pytest.fixture(scope="module")
def app(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.api.host import use_data_dir
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("cardnamesdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    grid_drafts.BOOK.clear()
    use_data_dir(folder)
    inner = Starlette(routes=grid_drafts.routes())
    yield Starlette(
        routes=[Mount("/api/v1", app=inner)], middleware=[Middleware(RequestIdentityGate)]
    )
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    grid_drafts.BOOK.clear()


def _call(app: Any, path: str, body: Any, tab: str) -> dict[str, Any]:
    raw = json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    response = http(app, "POST", "/api/v1" + path, headers=headers, body=raw)
    assert response.status in (200, 201), response.body
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


class Grid:
    def __init__(self, app: Any, tab: str) -> None:
        self.app, self.tab = app, tab
        opened = _call(app, "/grid-drafts", {"table": "RQ_UPEH"}, tab)
        self.id, self.gen, self.rev = opened["draft_id"], opened["gen"], opened["rev"]
        self.keys, self.months = opened["shell"]["keys"], opened["shell"]["valueCols"]
        self.texts = opened["shell"]["texts"]
        self.seq = 0

    def op(self, op: str, **fields: Any) -> dict[str, Any]:
        self.seq += 1
        return {"seq": self.seq, "at": self.seq, "gen": self.gen, "op": op, **fields}

    def send(self, *ops: dict[str, Any]) -> dict[str, Any]:
        data = _call(
            self.app,
            f"/grid-drafts/{self.id}/ops",
            {"mount": "m", "known_rev": self.rev, "ops": list(ops)},
            self.tab,
        )
        self.rev = data["rev"]
        return data


def _shape(cards: list[dict[str, Any]]) -> list[tuple[str, int]]:
    return [(card["kind"], len(card["cells"])) for card in cards]


PASTE = [["1", "2", "3"], ["4", "5", "6"]]


def test_a_step_inside_an_unchanged_wide_op_gets_no_name(app: Any) -> None:
    grid = Grid(app, "names1")
    k, m = grid.keys, grid.months
    first = grid.send(grid.op("write", rows=k[:2], cols=m[:3], values=PASTE))
    assert _shape(first["cards"]) == [("paste", 6)]
    # 같은 붙여넣기(안 바뀜 — 걸음 없음) 뒤 그 범위 안 칸 하나 고침 — 새 걸음은 둘 다
    # 지을 수 있었다.
    both = grid.send(
        grid.op("write", rows=k[:2], cols=m[:3], values=PASTE),
        grid.op("write", rows=[k[0]], cols=[m[0]], values=[["9"]]),
    )
    assert _shape(both["cards"]) == [(grid_drafts.UNNAMED_CARD, 1), ("paste", 5)]
    assert grid.texts["card.cells"] == "{n}칸"


def test_steps_whose_op_is_settled_keep_their_names(app: Any) -> None:
    grid = Grid(app, "names2")
    k, m = grid.keys, grid.months
    # 붙여넣기(두 줄) 뒤 그 안 칸 하나 — 두 줄 걸음은 붙여넣기만, 그 뒤 걸음은 칸 고침만
    # 지을 수 있다.
    data = grid.send(
        grid.op("write", rows=k[:2], cols=m[:3], values=PASTE),
        grid.op("write", rows=[k[0]], cols=[m[0]], values=[["9"]]),
    )
    assert _shape(data["cards"]) == [("write", 1), ("paste", 5)]
    two = grid.send(
        grid.op("write", rows=[k[3]], cols=[m[0]], values=[["7"]]),
        grid.op("fill", rows=k[4:6], cols=m[:1], src={"rows": k[3:4], "cols": m[:1]}, dir="down"),
    )
    assert _shape(two["cards"])[:2] == [("fill", 2), ("write", 1)]


def test_undo_inside_one_request_does_not_lend_the_dropped_op_its_name(app: Any) -> None:
    grid = Grid(app, "names3")
    k, m = grid.keys, grid.months
    # 채우기 → 되돌리기 → 그 범위 안 칸 고침: 남은 걸음은 채우기 · 칸 고침 둘 다 지을 수 있었다.
    data = grid.send(
        grid.op("fill", rows=k[1:3], cols=m[:2], src={"rows": k[0:1], "cols": m[:2]}, dir="down"),
        grid.op("undo"),
        grid.op("write", rows=[k[1]], cols=[m[0]], values=[["8"]]),
    )
    assert _shape(data["cards"]) == [(grid_drafts.UNNAMED_CARD, 1)]


def test_the_first_key_label_reads_only_a_process_first_column() -> None:
    from capa_simulation.components.process_labels import PROCESS_COLUMN

    assert grid_drafts.PROCESS_COLUMN == PROCESS_COLUMN
    plan = SimpleNamespace(spec=SimpleNamespace(key_columns=("양산구분", "제품정보")))
    assert grid_drafts._first_key_labels(plan) is None  # type: ignore[arg-type]
    keyless = SimpleNamespace(spec=SimpleNamespace(key_columns=()))
    assert grid_drafts._first_key_labels(keyless) is None  # type: ignore[arg-type]


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("cardnameshost")
    database = str((folder / "capa_simulation.duckdb").resolve())
    get_scenario_repository(database)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    production_plan.clear()
    grid_drafts.BOOK.clear()
    scenario_edits.EDITS.clear()
    app = create_host(tmp_path_factory.mktemp("cardnameswww"), data_dir=folder)
    yield app, database
    production_plan.clear()
    grid_drafts.BOOK.clear()
    scenario_edits.EDITS.clear()
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _post(app: Any, target: str, body: dict[str, Any], tab: str) -> dict[str, Any]:
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    response = http(app, "POST", target, body=json.dumps(body).encode("utf-8"), headers=headers)
    assert response.status == 200, response.body
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


def test_an_applied_row_is_the_first_key_with_the_process_display_name(host: Any) -> None:
    from capa_simulation.persistence.cache import (
        clear_global_process_rename_cache,
        get_scenario_repository,
    )

    app, database = host
    tab = "names4"
    opened = _post(app, "/api/v1/reference-data/grids", {"table": "RQ_RUN_RATE"}, tab)
    shell = opened["shell"]
    assert len(shell["keyCols"]) >= 2
    raw = shell["keyText"][0][0]
    try:
        get_scenario_repository(database).replace_global_process_rename(
            pd.DataFrame({"공정": [raw], "표시명": ["DEMO 표시 공정"]}), source="시험"
        )
        clear_global_process_rename_cache()
        state = _post(app, "/api/v1/reference-data/grids", {"table": "RQ_RUN_RATE"}, tab)
        shell = state["shell"]
        shown = shell["keyText"][0][0]
        assert shown != raw
        op = {
            "seq": 1,
            "at": 1.0,
            "gen": state["gen"],
            "op": "write",
            "rows": [shell["keys"][0]],
            "cols": [shell["valueCols"][0]],
            "values": [["0.37"]],
        }
        sent = _post(
            app,
            f"/api/v1/grid-drafts/{state['draft_id']}/ops",
            {"mount": "mn", "known_rev": state["rev"], "ops": [op]},
            tab,
        )
        applied = _post(
            app,
            f"/api/v1/reference-data/grids/{state['draft_id']}/apply",
            {"expected_rev": sent["rev"]},
            tab,
        )
        where, month, _before, _after = applied["shell"]["appliedLog"][0]["cells"][0]
        # 그 편집 표가 그리는 첫 분류 칸 글(표시명) 하나 — 둘째 분류 칸(양산구분)을 잇지 않는다.
        assert where == shown
        assert " · " not in where
        assert month == shell["valueCols"][0]
    finally:
        get_scenario_repository(database).replace_global_process_rename(
            pd.DataFrame({"공정": [], "표시명": []}), source="시험"
        )
        clear_global_process_rename_cache()
