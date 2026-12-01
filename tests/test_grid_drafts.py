# Purpose: 서버 편집본 편집 표 창구의 칸 고침 · 되돌리기 · 버리기 · 적용과 바뀐 칸 응답을 지킨다.

"""서버 편집본 창구(`api.grid_drafts`).

창구 묶음(`api.app.api_app`)에 아직 꽂지 않은 채로도 돌게, 시험이 제 Starlette 를 `routes()` 둘레에
세운다
(신원 칸 문지기 포함). 저장소는 빈 DB 로 시작해 첫 계산 요청이 내장 시드를 공식버전으로 세운다.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount

from capa_simulation import settings
from capa_simulation.api import calc_entry, grid_drafts
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.services import edit_grid as eg

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def app(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.api.host import use_data_dir
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("griddb")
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


def _call(
    app: Any, method: str, path: str, body: Any = None, tab: str = "tabA"
) -> tuple[int, dict[str, Any]]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _open(app: Any, table: str = "RQ_UPEH", tab: str = "tabA") -> dict[str, Any]:
    status, body = _call(app, "POST", "/grid-drafts", {"table": table}, tab=tab)
    assert status in (200, 201), body
    data: dict[str, Any] = body["data"]
    return data


def _write(
    gen: str, seq: int, rows: list[str], cols: list[str], values: list[list[Any]]
) -> dict[str, Any]:
    return {
        "seq": seq,
        "at": seq,
        "gen": gen,
        "op": "write",
        "rows": rows,
        "cols": cols,
        "values": values,
    }


def _ops(
    app: Any,
    draft_id: str,
    mount: str,
    ops: list[dict[str, Any]],
    known_rev: int,
    tab: str = "tabA",
) -> dict[str, Any]:
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{draft_id}/ops",
        {"mount": mount, "known_rev": known_rev, "ops": ops},
        tab=tab,
    )
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def test_opening_a_table_gives_the_shell_once_and_the_same_number_again(app: Any) -> None:
    first = _open(app)
    shell = first["shell"]
    assert first["created"] is True and first["rev"] == 0
    assert (
        shell["table"] == "RQ_UPEH"
        and shell["fmt"]["kind"] == "sig"
        and shell["fmt"]["digits"] == 6
    )
    assert shell["rows"] == len(shell["keys"]) == len(shell["values"]) > 0
    assert all(len(month) == 6 and month.isdigit() for month in shell["valueCols"])
    assert [col["name"] for col in shell["keyCols"]][:2] == ["공정", "Area_Name"]
    assert len(shell["keyText"]) == len(shell["keyCols"])
    again = _open(app)
    assert again["draft_id"] == first["draft_id"] and again["created"] is False
    other_tab = _open(app, tab="tabB")
    assert other_tab["draft_id"] != first["draft_id"], "브라우저 탭마다 편집본이 따로다"


def test_a_cell_edit_answers_only_the_changed_cell_and_a_resend_counts_once(app: Any) -> None:
    opened = _open(app, tab="edit1")
    shell, draft_id, gen = opened["shell"], opened["draft_id"], opened["gen"]
    key, month = shell["keys"][0], shell["valueCols"][0]
    op = _write(gen, 1, [key], [month], [["1,234.5"]])
    first = _ops(app, draft_id, "m1", [op], 0, tab="edit1")
    assert first["acks"] == {"m1": 1} and first["rev"] == 1 and first["full"] is None
    assert first["patch"] == [{"r": 0, "c": 0, "v": 1234.5, "dirty": True, "bad": None}]
    assert first["counts"]["cells"] == 1 and first["counts"]["undo"] == 1
    # 망이 끊겨 같은 op 를 다시 보내도(같은 마운트 · seq) 한 번만 든다.
    again = _ops(app, draft_id, "m1", [op], 1, tab="edit1")
    assert again["acks"] == {"m1": 1} and again["rev"] == 1 and again["patch"] == []


def test_bad_text_stays_in_its_cell_and_blocks_apply(app: Any) -> None:
    opened = _open(app, tab="bad1")
    shell, draft_id, gen = opened["shell"], opened["draft_id"], opened["gen"]
    key, month = shell["keys"][1], shell["valueCols"][2]
    data = _ops(app, draft_id, "m", [_write(gen, 1, [key], [month], [["abc"]])], 0, tab="bad1")
    assert data["patch"] == [{"r": 1, "c": 2, "v": None, "dirty": True, "bad": ["abc", "num"]}]
    assert data["counts"]["errors"] == 1
    status, body = _call(
        app, "POST", f"/grid-drafts/{draft_id}/apply", {"expected_rev": data["rev"]}, tab="bad1"
    )
    assert status == 409 and body["error"] == "bad_cells"


def test_paste_fill_undo_redo_follow_the_server_rules(app: Any) -> None:
    opened = _open(app, tab="hist")
    shell, draft_id, gen = opened["shell"], opened["draft_id"], opened["gen"]
    keys, months = shell["keys"][:3], shell["valueCols"][:2]
    pasted = _ops(
        app,
        draft_id,
        "m",
        [_write(gen, 1, keys[:2], months, [["1", "2"], ["3", "4"]])],
        0,
        tab="hist",
    )
    assert [(c["r"], c["c"], c["v"]) for c in pasted["patch"]] == [
        (0, 0, 1.0),
        (0, 1, 2.0),
        (1, 0, 3.0),
        (1, 1, 4.0),
    ]
    fill = {
        "seq": 2,
        "at": 2,
        "gen": gen,
        "op": "fill",
        "rows": [keys[2]],
        "cols": months,
        "src": {"rows": [keys[1]], "cols": months},
        "dir": "down",
    }
    filled = _ops(app, draft_id, "m", [fill], pasted["rev"], tab="hist")
    assert [(c["r"], c["c"], c["v"]) for c in filled["patch"]] == [(2, 0, 3.0), (2, 1, 4.0)]
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{draft_id}/undo",
        {"mount": "m", "seq": 3, "known_rev": filled["rev"]},
        tab="hist",
    )
    assert status == 200
    undone = body["data"]
    assert [(c["r"], c["c"], c["dirty"]) for c in undone["patch"]] == [(2, 0, False), (2, 1, False)]
    template = shell["values"][2][:2]
    assert [c["v"] for c in undone["patch"]] == template, "되돌린 칸은 양식 값으로 칠한다"
    assert undone["counts"]["redo"] == 1
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{draft_id}/redo",
        {"mount": "m", "seq": 4, "known_rev": undone["rev"]},
        tab="hist",
    )
    assert [(c["r"], c["c"], c["v"]) for c in body["data"]["patch"]] == [(2, 0, 3.0), (2, 1, 4.0)]


def test_a_stale_known_rev_gets_the_full_draft(app: Any) -> None:
    opened = _open(app, tab="stale")
    shell, draft_id, gen = opened["shell"], opened["draft_id"], opened["gen"]
    _ops(
        app,
        draft_id,
        "a",
        [_write(gen, 1, [shell["keys"][0]], [shell["valueCols"][0]], [["5"]])],
        0,
        tab="stale",
    )
    other = _ops(
        app,
        draft_id,
        "b",
        [_write(gen, 1, [shell["keys"][1]], [shell["valueCols"][0]], [["6"]])],
        0,
        tab="stale",
    )
    assert other["full"] is not None and other["full"]["rev"] == 2
    assert sorted(cell[:2] for cell in other["full"]["draft"]["cells"]) == [[0, 0], [1, 0]]


def test_discard_starts_a_new_generation_and_drops_old_ops_with_a_count(app: Any) -> None:
    opened = _open(app, tab="disc")
    shell, draft_id, gen = opened["shell"], opened["draft_id"], opened["gen"]
    data = _ops(
        app,
        draft_id,
        "m",
        [_write(gen, 1, [shell["keys"][0]], [shell["valueCols"][0]], [["7"]])],
        0,
        tab="disc",
    )
    status, body = _call(app, "POST", f"/grid-drafts/{draft_id}/discard", {}, tab="disc")
    assert status == 200
    dropped = body["data"]
    assert dropped["gen"] != gen and dropped["counts"]["cells"] == 0
    assert dropped["patch"] == [
        {"r": 0, "c": 0, "v": shell["values"][0][0], "dirty": False, "bad": None}
    ]
    late = _ops(
        app,
        draft_id,
        "m",
        [_write(gen, 2, [shell["keys"][0]], [shell["valueCols"][0]], [["8"]])],
        dropped["rev"],
        tab="disc",
    )
    assert late["patch"] == [] and late["toasts"] == [eg.DROPPED_TOAST.format(n=1)]
    assert data["rev"] < dropped["rev"]


def test_apply_folds_the_draft_into_the_table_without_saving(app: Any) -> None:
    opened = _open(app, table="RQ_RUN_RATE", tab="apply")
    shell, draft_id, gen = opened["shell"], opened["draft_id"], opened["gen"]
    assert shell["fmt"]["kind"] == "percent" and shell["fmt"]["max"] == 1.0
    data = _ops(
        app,
        draft_id,
        "m",
        [_write(gen, 1, [shell["keys"][0]], [shell["valueCols"][1]], [["85%"]])],
        0,
        tab="apply",
    )
    assert data["patch"][0]["v"] == 0.85
    stale, body = _call(
        app,
        "POST",
        f"/grid-drafts/{draft_id}/apply",
        {"expected_rev": data["rev"] - 1},
        tab="apply",
    )
    assert stale == 409 and body["error"] == "stale"
    status, body = _call(
        app, "POST", f"/grid-drafts/{draft_id}/apply", {"expected_rev": data["rev"]}, tab="apply"
    )
    assert status == 200
    applied = body["data"]
    assert (
        applied["applied"] == 1
        and applied["applied_cells"] == 1
        and applied["counts"]["cells"] == 0
    )
    assert applied["shell"]["values"][0][1] == 0.85, "적용한 값이 편집본 표(양식)에 들었다"
    status, body = _call(app, "GET", f"/grid-drafts/{draft_id}", tab="apply")
    assert body["data"]["shell"]["values"][0][1] == 0.85 and body["data"]["gen"] != gen


def test_unknown_numbers_tables_and_bodies_are_refused(app: Any) -> None:
    assert _call(app, "GET", "/grid-drafts/nope")[0] == 404
    assert _call(app, "POST", "/grid-drafts", {"table": "RQ_NOPE"})[0] == 422
    opened = _open(app, tab="refuse")
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{opened['draft_id']}/ops",
        {"mount": "m", "ops": "x"},
        tab="refuse",
    )
    assert status == 422 and body["error"] == "bad_ops"
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{opened['draft_id']}/ops",
        {"mount": "m", "ops": ["x"]},
        tab="refuse",
    )
    assert status == 422 and body["error"] == "bad_ops", "객체가 아닌 op 는 500 이 아니라 거절이다"
    status, _body = _call(
        app, "POST", f"/grid-drafts/{opened['draft_id']}/ops", {"ops": []}, tab="refuse"
    )
    assert status == 422
    with pytest.raises(grid_drafts.GridDraftError) as caught:
        grid_drafts.BOOK.get(opened["draft_id"], "someone-else")
    assert caught.value.status == 404, "남의 번호는 없는 것과 같다"
    assert _call(app, "DELETE", f"/grid-drafts/{opened['draft_id']}", tab="refuse")[0] == 200
    assert _call(app, "GET", f"/grid-drafts/{opened['draft_id']}", tab="refuse")[0] == 404


def test_formats_and_dimensions_match_the_reference_screen() -> None:
    """값 형식 · 분류 칸 · 표시순서 탭은 지금 기준 정보 화면과 같다(그 모듈은 Streamlit 을 끌고 와
    창구가 들이지 않는다)."""
    from capa_simulation.components.reference_grid import GRID_FORMATS
    from capa_simulation.services import display_order_scopes

    for table, source in grid_drafts.TABLES.items():
        assert source.fmt == GRID_FORMATS[table], table
    assert grid_drafts.TABLES["RQ_UPEH"].page_tab == display_order_scopes.TAB_UPEH
    assert grid_drafts.TABLES["RQ_RUN_RATE"].page_tab == display_order_scopes.TAB_RUN_RATE
    page = ast.parse((PROJECT_ROOT / "app_pages" / "reference_data.py").read_text(encoding="utf-8"))
    literal = next(
        node.value
        for node in page.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "RUN_RATE_DIMENSIONS"
    )
    assert tuple(ast.literal_eval(literal)) == grid_drafts.RUN_RATE_DIMENSIONS


def test_the_shell_carries_the_current_grid_texts(app: Any) -> None:
    """글은 서버가 짓는다(결정 4) — 껍데기 글 표는 지금 기준 정보 그리드 글 표 그대로에 보내기
    상태 글만 더한다."""
    from capa_simulation.components import edit_grid
    from capa_simulation.components.reference_grid import CHANGES_LABEL

    assert grid_drafts.CHANGES_LABEL == CHANGES_LABEL
    for table in grid_drafts.TABLES:
        opened = _open(app, table=table, tab="texts")
        item = grid_drafts.BOOK.get(opened["draft_id"], "")
        expected = edit_grid.texts(item.spec, changes_label=CHANGES_LABEL)
        shell_texts = opened["shell"]["texts"]
        assert {k: v for k, v in shell_texts.items() if k in expected} == json.loads(
            json.dumps(expected)
        ), table
        assert set(shell_texts) - set(expected) == set(grid_drafts.SEND_TEXTS), table


def test_one_request_is_capped_by_the_limits_the_shell_carries(app: Any) -> None:
    """한 요청의 op 수 · 본문 바이트 상한 — 껍데기가 그 값을 실어 보내기 장치가 나눠 보낸다."""
    opened = _open(app, tab="caps")
    shell, draft_id, gen = opened["shell"], opened["draft_id"], opened["gen"]
    assert shell["limits"] == {
        "opsPerRequest": grid_drafts.OPS_PER_REQUEST,
        "bodyBytes": grid_drafts.BODY_LIMIT,
    }
    key, month = shell["keys"][0], shell["valueCols"][0]
    many = [_write(gen, k + 1, [key], [month], [[str(k)]]) for k in range(501)]
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{draft_id}/ops",
        {"mount": "m", "known_rev": 0, "ops": many},
        tab="caps",
    )
    assert status == 413 and body["error"] == "too_many_ops"
    data = _ops(app, draft_id, "m", many[:500], 0, tab="caps")
    assert data["acks"] == {"m": 500}
    big = "1" * (grid_drafts.BODY_LIMIT + 1)
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{draft_id}/ops",
        {
            "mount": "m",
            "known_rev": data["rev"],
            "ops": [_write(gen, 501, [key], [month], [[big]])],
        },
        tab="caps",
    )
    assert status == 413 and body["error"] == "too_large"


def test_someone_else_cannot_close_a_draft(app: Any) -> None:
    opened = _open(app, tab="close")
    assert grid_drafts.BOOK.close(opened["draft_id"], "someone-else") is False
    assert _call(app, "GET", f"/grid-drafts/{opened['draft_id']}", tab="close")[0] == 200


def test_a_new_period_drops_the_old_draft_of_that_table_in_the_same_tab(app: Any) -> None:
    """원본(리비전 · 조회기간)이 바뀌면 그 표의 옛 편집본을 버린다 — 지금 앱이 원본 토큰이
    바뀌면 초안을 버리는 것과 같다(`reset_editors_on_source_change`). 돌아와도 옛 편집본이
    되살아나지 않고, 한 탭 · 한 표의 편집본은 늘 하나다. 다른 표 · 다른 탭의 편집본은 그대로다."""
    first = _open(app, tab="period")
    other_table = _open(app, table="RQ_RUN_RATE", tab="period")
    other_tab = _open(app, tab="period-b")
    gen, key, month = first["gen"], first["shell"]["keys"][0], first["shell"]["valueCols"][0]
    _ops(app, first["draft_id"], "m", [_write(gen, 1, [key], [month], [["9"]])], 0, tab="period")
    start = str(first["period"][0])
    status, body = _call(
        app, "POST", "/grid-drafts", {"table": "RQ_UPEH", "from": start, "to": start}, tab="period"
    )
    assert status == 201 and body["data"]["period"] == [first["period"][0]] * 2
    narrowed = body["data"]
    assert narrowed["draft_id"] != first["draft_id"]
    assert _call(app, "GET", f"/grid-drafts/{first['draft_id']}", tab="period")[0] == 404
    back = _open(app, tab="period")
    assert back["created"] is True and back["draft_id"] not in (
        first["draft_id"],
        narrowed["draft_id"],
    ), "돌아오면 새 편집본 — 옛 초안이 되살아나지 않는다"
    assert back["counts"]["cells"] == 0
    assert _call(app, "GET", f"/grid-drafts/{narrowed['draft_id']}", tab="period")[0] == 404
    for kept, tab in ((other_table, "period"), (other_tab, "period-b")):
        assert _call(app, "GET", f"/grid-drafts/{kept['draft_id']}", tab=tab)[0] == 200
    mine = [
        item
        for item in grid_drafts.BOOK._drafts.values()
        if item.handle.key.tab == "period" and item.source.table == "RQ_UPEH"
    ]
    assert len(mine) == 1
