# Purpose: 새 서버 생산 계획 창구가 지금 화면과 같은 글 · 표 갈아 끼우기 · 저장으로 도는지 지킨다.

"""새 서버 생산 계획(`api.production_plan` · `api.production_plan_view` · `api.plan_workspace`).

- 화면 글은 화면 파일(`app_pages/load_conversion.py` — import 하면 화면을 그림)의 같은 이름 상수와
  견준다(두 벌의 그물).
- 편집본 표 갈아 끼우기는 지금 함수 `scenario_state.apply_month_updates`(세션 길)와 같은 입력 · 같은
  표를 낸다.
- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부른다 — 편집본 열기 → 칸 고침
  (바닥 창구) → 적용 → 업무 규칙 거절(200 · `refusal`) → 붙여넣기 → 가상 제품 → 신규 리비전 저장 →
  저장소에서 그 리비전을 지금 읽기 길로 읽는다.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, plan_workspace, production_plan
from capa_simulation.api import production_plan_view as view
from capa_simulation.api.host import create_host
from capa_simulation.api.react_words import react_words

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "load_conversion.py"
SHARED_NAMES = (
    "EXCLUDED_PLAN_TITLE",
    "EXCLUDED_PLAN_CSV_LABEL",
    "LOCKED_YIELD_TITLE",
    "LOCKED_YIELD_CSV_LABEL",
    "LOCKED_YIELD_FILE_NAME",
    "EXCLUDED_PLAN_GUIDE",
    "LOCKED_YIELD_GUIDE",
    "PLAN_APPLY_HELP",
    "YIELD_APPLY_HELP",
    "VIRTUAL_DROP_HELP",
    "PLAN_PASTE_APPLY_LABEL",
    "AGGREGATION_LABEL",
    "AGGREGATION_LOCKED_HELP",
    "HOME_AGGREGATION_FILE_TAIL",
    "CONVERSION_TAB_NAME",
    "PKG_PLAN_TAB_NAME",
    "YIELD_TAB_NAME",
)


def _page_constants() -> dict[str, Any]:
    tree = ast.parse(PAGE.read_text(encoding="utf-8"))
    return {
        node.targets[0].id: node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
    }


@pytest.mark.parametrize("name", SHARED_NAMES)
def test_the_server_copy_of_a_screen_text_matches_the_screen_file(name: str) -> None:
    # CSV 단추 이름은 새 화면 낱말이다(「… CSV 내려받기」 — 낱말 표 N-7, 보드 D0-WHEN W-WORDS 나).
    assert getattr(view, name) == react_words(_page_constants()[name])


def test_the_tab_labels_match_the_screen_tabs() -> None:
    constants = _page_constants()
    shown = [f":material/{icon}: {name}" for icon, name in view.TABS]
    assert shown == [constants["TAB_CONVERSION"], constants["TAB_PKG_PLAN"], constants["TAB_YIELD"]]


def test_the_context_stop_prefix_is_the_screen_file_text() -> None:
    """머리 문맥을 못 연 회차의 글 머리(`CONTEXT_STOP_PREFIX`)는 화면 파일의 `load_page_context`
    멈춤 `render_data_error(f"…{bootstrap_error_message(exc)}", code="ST-20")` 의 앞 글과 같다."""
    tree = ast.parse(PAGE.read_text(encoding="utf-8"))
    heads = [
        node.values[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.JoinedStr)
        and len(node.values) == 2
        and isinstance(node.values[0], ast.Constant)
        and isinstance(node.values[1], ast.FormattedValue)
        and ast.unparse(node.values[1].value) == "bootstrap_error_message(exc)"
    ]
    assert heads == [view.CONTEXT_STOP_PREFIX]


def test_the_units_and_aggregated_bases_match_the_screen() -> None:
    source = PAGE.read_text(encoding="utf-8")
    for basis, unit in view.UNITS.items():
        assert f'"{basis}": "{unit}"' in source
    assert 'AGGREGATED_BASES: frozenset[DemandBasis] = frozenset({"Chip", "Wafer"})' in source
    assert view.AGGREGATED_BASES == frozenset({"Chip", "Wafer"})


# --------------------------------------------------------------------------- 편집본 갈아 끼우기
def _tables() -> dict[str, pd.DataFrame]:
    plan = pd.DataFrame(
        {
            "생산계획년월": [202611, 202612, 202701],
            "제품정보": ["DEMO-A", "DEMO-A", "DEMO-A"],
            "생산수량": [10.0, 20.0, 30.0],
        }
    )
    return {"RQ_PKG_PLAN": plan}


def test_month_updates_replace_the_same_rows_as_the_session_path(monkeypatch: Any) -> None:
    import streamlit as st

    from capa_simulation import scenario_state

    tables = _tables()
    replacement = pd.DataFrame(
        {"생산계획년월": [202612], "제품정보": ["DEMO-A"], "생산수량": [99.0]}
    )
    active = {
        "reference_version": 7,
        "revision": 3,
        "content_token": "pristine-7",
        "tables": tables,
    }
    session: dict[str, Any] = {}
    monkeypatch.setattr(st, "session_state", session)
    expected = scenario_state.apply_month_updates(
        dict(active),  # type: ignore[arg-type]
        {"RQ_PKG_PLAN": replacement},
        202612,
        202612,
    )

    revision_active = dict(active)

    class Base:
        database = ":memory:"
        revision_id = "r"
        active = revision_active

    item = plan_workspace.PlanWorkspace(
        edit_id="w",
        user="",
        tab="-",
        base=Base(),  # type: ignore[arg-type]
        active=dict(active),
        seen_latest="r",
    )
    plan_workspace.month_updates(item, {"RQ_PKG_PLAN": replacement}, 202612, 202612)
    pd.testing.assert_frame_equal(
        item.active["tables"]["RQ_PKG_PLAN"], expected["tables"]["RQ_PKG_PLAN"]
    )
    assert item.active["revision"] == expected["revision"] == 4
    assert item.epoch == 1 and item.unsaved
    assert item.active["content_token"] != "pristine-7"


def test_choice_locks_the_aggregation_on_pkg_and_density() -> None:
    assert view.ConversionChoice("PKG", "home").effective_aggregation == "total"
    assert view.ConversionChoice("Density", "home").effective_aggregation == "total"
    assert view.ConversionChoice("Wafer", "home").effective_aggregation == "home"


# --------------------------------------------------------------------------- 창구 끝-끝
@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("plandb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    production_plan.clear()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    production_plan.clear()
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _get(app: Any, target: str) -> tuple[int, Any]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


# 화면의 쓰기는 늘 탭 표지(X-Capa-Tab)를 싣는다 — 탭을 따로 주지 않은 시험 쓰기의 탭.
PLAN_TAB = "plantab"


def _post(
    app: Any, target: str, body: dict[str, Any], *, tab: str | None = PLAN_TAB
) -> tuple[int, Any]:
    headers = {"content-type": "application/json"}
    if tab is not None:
        headers["x-capa-tab"] = tab
    response = http(app, "POST", target, body=json.dumps(body).encode("utf-8"), headers=headers)
    return response.status, json.loads(response.body)


def _load(app: Any, tab: str = PLAN_TAB) -> str:
    """탭의 첫 상태(질의 resume — 화면 `api/queries.ts`) — 탭이 선 리비전. 서버는 그 탭이 그
    리비전을 불러올 때 본 최신을 적는다(신규 리비전 저장의 대조 값)."""
    response = http(app, "GET", "/api/v1/shell/status?resume=", headers={"x-capa-tab": tab})
    assert response.status == 200, response.body
    return str(json.loads(response.body)["data"]["meta"]["revision"])


def test_the_views_serve_registry_blocks(host: Any) -> None:
    status, body = _get(host, "/api/v1/views/load-conversion")
    assert status == 200
    blocks = body["data"]["blocks"]
    for name in ("title", "conditions", "card.conversion", "alerts", "heading"):
        assert f"load_conversion/{name}" in blocks
    assert blocks["load_conversion/title"] == {"items": ["생산 계획"]}
    assert [note["code"] for note in blocks["load_conversion/alerts"]["items"]] == ["ST-05"]
    status, body = _get(host, "/api/v1/views/load-conversion/edit")
    assert status == 200
    grids = body["data"]["blocks"]
    plan = grids["load_conversion@PKG PLAN/grid"]
    assert plan["table"] == "RQ_PKG_PLAN" and plan["title"] == "PKG PLAN"
    assert plan["keyCols"][0] == {"name": "양산구분", "label": "양산"}
    assert grids["load_conversion@PKG PLAN/alerts"] == {"items": []}
    status, body = _get(host, "/api/v1/views/load-conversion/files")
    assert status == 200 and body["data"]["blocks"]["load_conversion/csv"]["name"].endswith(".csv")


def test_a_yield_that_cannot_build_raises_its_stop_on_every_tab(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """수율 표를 세우지 못하면(연결 키 겹침) 지금 화면은 수율 탭 구역이 숨은 탭에서도 멈춤 글을
    그려(`_render_yield_scope`) 어느 탭이 열렸든 ST-20(수율 탭)이 화면 알림에 선다 — 환산 탭은
    ST-05 앞, PKG PLAN 탭은 그것 하나. 수율 그리드 덩이는 서지 않는다."""
    from capa_simulation.api import production_plan_view as view
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services import simulation_cache

    problem = ValueError("RQ_YLD 연결 키가 중복되었습니다: [{'제품정보': 'DEMO'}]")

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise problem

    monkeypatch.setattr(simulation_cache, "get_yield_edit_tables", broken)
    expected = data_error_note(
        view.yield_stop_text(bootstrap_error_message(problem)), code="ST-20", tab="수율"
    )
    status, body = _get(host, "/api/v1/views/load-conversion")
    assert status == 200
    notes = body["data"]["blocks"]["load_conversion/alerts"]["items"]
    assert [note["code"] for note in notes] == ["ST-20", "ST-05"]
    for field in ("code", "kind", "level", "short", "full", "tab"):
        assert notes[0].get(field) == expected.get(field), field
    status, body = _get(host, "/api/v1/views/load-conversion/edit")
    assert status == 200
    blocks = body["data"]["blocks"]
    plan_notes = blocks["load_conversion@PKG PLAN/alerts"]["items"]
    assert [note["code"] for note in plan_notes] == ["ST-20"]
    assert blocks["load_conversion@수율/alerts"] == blocks["load_conversion@PKG PLAN/alerts"]
    assert "load_conversion@PKG PLAN/grid" in blocks
    assert "load_conversion@수율/grid" not in blocks


def test_a_bad_basis_is_refused(host: Any) -> None:
    status, body = _get(host, "/api/v1/views/load-conversion?basis=Kea")
    assert status == 422 and body["error"] == "bad_basis"


def _first_value(state: dict[str, Any]) -> tuple[int, int, float]:
    shell = state["shell"]
    for r, row in enumerate(shell["values"]):
        for c, value in enumerate(row):
            if isinstance(value, (int, float)) and value > 0:
                return r, c, float(value)
    raise AssertionError("값 칸이 없다")


def test_edit_apply_refuse_paste_register_and_save_end_to_end(host: Any) -> None:
    from capa_simulation.persistence.cache import (
        get_scenario_repository,
        load_scenario_snapshot_for_activation,
    )

    _load(host)
    status, body = _post(host, "/api/v1/plan/workspaces", {})
    assert status == 200
    ws = body["data"]
    assert ws["epoch"] == 0 and not ws["unsaved"] and ws["texts"]["title"] == "생산 계획"
    base = f"/api/v1/plan/workspaces/{ws['ws']}"

    # 고친 것 없는 적용 — 아무것도 하지 않는다
    status, body = _post(host, f"{base}/grids/pkg", {})
    assert status == 200
    grid = body["data"]["grid"]
    status, body = _post(
        host,
        f"{base}/grids/pkg/apply",
        {"draft_id": grid["draft_id"], "expected_rev": grid["rev"], "expected_epoch": 0},
    )
    assert status == 200 and body["data"]["noop"] is True

    # 칸 하나를 틀린 글로 — 적용은 200 · refusal(작업 줄 아래 글)
    r, c, _old = _first_value(grid)
    key = grid["shell"]["keys"][r]
    month = grid["shell"]["valueCols"][c]
    op = {
        "seq": 1,
        "at": 1.0,
        "gen": grid["gen"],
        "op": "write",
        "rows": [key],
        "cols": [month],
        "values": [["abc"]],
    }
    status, body = _post(
        host,
        f"/api/v1/grid-drafts/{grid['draft_id']}/ops",
        {"mount": "m1", "known_rev": grid["rev"], "ops": [op]},
    )
    assert status == 200, body
    rev = body["data"]["rev"]
    status, body = _post(
        host,
        f"{base}/grids/pkg/apply",
        {"draft_id": grid["draft_id"], "expected_rev": rev, "expected_epoch": 0},
    )
    assert status == 200 and body["data"]["refusal"]["code"] == "bad_cells"
    assert body["data"]["refusal"]["text"].startswith("고칠 칸 1개")

    # 같은 칸을 수로 고쳐 적용 — 편집본 판 +1 · 적용 알림
    op = {
        "seq": 2,
        "at": 2.0,
        "gen": grid["gen"],
        "op": "write",
        "rows": [key],
        "cols": [month],
        "values": [["123"]],
    }
    status, body = _post(
        host,
        f"/api/v1/grid-drafts/{grid['draft_id']}/ops",
        {"mount": "m1", "known_rev": rev, "ops": [op]},
    )
    rev = body["data"]["rev"]
    status, body = _post(
        host,
        f"{base}/grids/pkg/apply",
        {"draft_id": grid["draft_id"], "expected_rev": rev, "expected_epoch": 0},
    )
    assert status == 200, body
    applied = body["data"]
    assert applied["notice"]["text"].startswith("PKG PLAN을 전역 계획값에 반영했습니다.")
    assert applied["ws"]["epoch"] == 1 and applied["ws"]["unsaved"]
    assert applied["grid"]["shell"]["values"][r][c] == 123

    # 적용 뒤 소요대수에 들지 않은 수요(ST-04 — 시나리오 전체 기간)는 따로 부른다
    status, body = _get(host, f"{base}/uncounted-demand")
    assert status == 200
    assert [note["code"] for note in body["data"]["alerts"]] in ([], ["ST-04"])

    # 낡은 판으로 누른 적용은 409
    status, body = _post(
        host,
        f"{base}/grids/pkg/apply",
        {"draft_id": applied["grid"]["draft_id"], "expected_rev": 0, "expected_epoch": 0},
    )
    assert status == 409 and body["error"] == "stale_ws"

    # 빈 붙여넣기 · 틀린 표는 200 · refusal
    status, body = _post(host, f"{base}/paste/pkg", {"text": " ", "expected_epoch": 1})
    assert body["data"]["refusal"]["code"] == "empty_paste"
    status, body = _post(host, f"{base}/paste/pkg", {"text": "a\tb\n1\t2", "expected_epoch": 1})
    assert body["data"]["refusal"]["code"] == "paste_refused"
    # 거부 글이 가리키는 단추 · 양식 이름은 새 화면 이름이다(낱말 N-7 — 「CSV 양식 내려받기」).
    refused = body["data"]["refusal"]["text"]
    assert "「CSV 양식 내려받기」로" in refused and "내려받은 양식과 다릅니다" in refused
    assert "다운로드" not in refused
    # 양식 그대로는 대기 표로 올라간다(적용 아님 — 판 그대로)
    response = http(host, "GET", f"{base}/paste/pkg/template.csv")
    assert response.status == 200
    text = response.body.decode("utf-8-sig").replace(",", "\t")
    status, body = _post(host, f"{base}/paste/pkg", {"text": text, "expected_epoch": 1})
    assert status == 200 and body["data"]["ws"]["staged"] and body["data"]["ws"]["epoch"] == 1
    staged_grid = body["data"]["grid"]
    # 편집 취소 — 대기 표를 버린다
    status, body = _post(
        host,
        f"{base}/grids/pkg/discard",
        {"draft_id": staged_grid["draft_id"], "expected_epoch": 1},
    )
    assert status == 200 and not body["data"]["ws"]["staged"]

    # 가상 제품 등록
    status, body = _get(host, f"{base}/virtual-product")
    options = body["data"]["options"]
    assert options
    status, body = _post(
        host,
        f"{base}/virtual-product",
        {
            "source_product": options[0]["product"],
            "source_stack": options[0]["stack"],
            "product": "DEMO_VP_TEST",
            "stack": options[0]["stack"],
            "expected_epoch": 1,
        },
    )
    assert status == 200, body
    assert body["data"]["notice"]["text"].startswith("가상 제품 DEMO_VP_TEST")
    assert body["data"]["ws"]["epoch"] == 2 and body["data"]["ws"]["virtual_products"] == 1

    # 신규 리비전 저장 → 저장소의 그 리비전을 지금 읽기 길로
    status, body = _post(host, f"{base}/revision", {"name": "RS 시험", "expected_epoch": 2})
    assert status == 200, body
    saved = body["data"]
    assert saved["saved"] and saved["notice"]["text"].startswith(
        f"신규 리비전 r{saved['revision_no']}"
    )
    assert saved["ws"]["revision_id"] == saved["revision_id"] and not saved["ws"]["unsaved"]
    database = str(settings.DUCKDB_PATH.resolve())
    snapshot = load_scenario_snapshot_for_activation(database, saved["revision_id"])
    plan = snapshot.tables["RQ_PKG_PLAN"]
    assert (plan["생산수량"] == 123).any()
    assert "DEMO_VP_TEST" in set(plan["제품정보"].astype(str))
    records = get_scenario_repository(database).list_virtual_products(saved["revision_id"])
    assert "DEMO_VP_TEST" in set(records["제품정보"].astype(str))

    # 바꾼 것 없는 저장은 쓰지 않는다(지금 RevisionUnchanged)
    fresh = f"/api/v1/plan/workspaces/{saved['ws']['ws']}"
    status, body = _post(host, f"{fresh}/revision", {"name": "같음", "expected_epoch": 0})
    assert status == 200 and body["data"]["saved"] is False


def test_the_api_capture_reads_value_and_file_blocks() -> None:
    import base64
    import sys

    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
    import fp_api
    import fp_core
    import fp_registry

    registry = fp_registry.load()
    grid = registry.block("load_conversion@PKG PLAN/grid")
    body = {"table": "RQ_PKG_PLAN", "vals": [None, 1, 2.5]}
    assert fp_api.block_from_payload(grid, body, keep=False) == fp_core.value_block(body)
    csv = registry.block("load_conversion/csv")
    data = "a,b\n1,2\n".encode("utf-8-sig")
    payload = {"name": "x.csv", "base64": base64.b64encode(data).decode("ascii")}
    assert fp_api.block_from_payload(csv, payload, keep=False) == fp_core.file_block("x.csv", data)
    with pytest.raises(fp_api.ContractError):
        fp_api.block_from_payload(csv, {"name": "x.csv"}, keep=False)


def test_a_row_order_change_keeps_the_grid_draft_on_its_business_key(host: Any) -> None:
    """표시순서만 바뀐 양식(줄 차례)에도 초안은 업무 키라 남고 양식만 새 차례가 된다(지금
    `order_free_keys`). 내용이 바뀐 양식이면 새 편집본이다."""
    import dataclasses

    from capa_simulation.api import grid_drafts

    status, body = _post(host, "/api/v1/plan/workspaces", {"source": ""})
    item = plan_workspace.BOOK.get(body["data"]["ws"], "")
    period = production_plan._period(item.base, None, None)
    tables = view.plan_tables(item.base, item.active, period, staged=item.staged)
    grid = production_plan._grid_draft(item, view.PLAN_TABLE, tables)
    key = grid.index.keys[0]
    month = grid.spec.value_columns[0]
    op = {"seq": 99, "at": 1.0, "gen": grid.history["gen"], "op": "write"}
    grid_drafts.apply_ops(
        grid, "m9", [{**op, "rows": [key], "cols": [month], "values": [["77"]]}], grid.rev
    )
    drafted = grid.draft
    flipped = dataclasses.replace(
        tables, plan_template=tables.plan_template.iloc[::-1].reset_index(drop=True)
    )
    again = production_plan._grid_draft(item, view.PLAN_TABLE, flipped)
    assert again is grid and again.draft == drafted
    assert again.template.iloc[0].tolist() == tables.plan_template.iloc[-1].tolist()
    changed = tables.plan_template.copy()
    changed.iloc[0, -1] = 999.0
    other = production_plan._grid_draft(
        item, view.PLAN_TABLE, dataclasses.replace(tables, plan_template=changed)
    )
    assert other is not grid and other.draft is None


def _write(
    app: Any, grid: dict[str, Any], r: int, c: int, text: str, seq: int, *, tab: str | None = None
) -> int:
    """바닥 창구로 칸 하나를 고치고 새 판을 돌려준다."""
    op = {
        "seq": seq,
        "at": float(seq),
        "gen": grid["gen"],
        "op": "write",
        "rows": [grid["shell"]["keys"][r]],
        "cols": [grid["shell"]["valueCols"][c]],
        "values": [[text]],
    }
    status, body = _post(
        app,
        f"/api/v1/grid-drafts/{grid['draft_id']}/ops",
        {"mount": "m-yield", "known_rev": grid["rev"], "ops": [op]},
        tab=tab,
    )
    assert status == 200, body
    rev: int = body["data"]["rev"]
    return rev


def test_yield_apply_keeps_the_plan_draft_and_saves_into_rq_yld(host: Any) -> None:
    """수율 칸 고침 → 적용(PKG PLAN 초안은 같은 편집본 · 같은 칸 수로 남음) → 수율 붙여넣기(바로
    적용) → PKG PLAN 대기 표 적용 → 저장 → 저장소의 RQ_YLD 를 지금 읽기 길로."""
    from capa_simulation.persistence.cache import load_scenario_snapshot_for_activation

    tab = "yieldtab"
    _load(host, tab)
    status, body = _post(host, "/api/v1/plan/workspaces", {}, tab=tab)
    ws = body["data"]
    base = f"/api/v1/plan/workspaces/{ws['ws']}"
    status, body = _post(host, f"{base}/grids/pkg", {}, tab=tab)
    plan = body["data"]["grid"]
    r, c, _old = _first_value(plan)
    _write(host, plan, r, c, "4321", 1, tab=tab)
    status, body = _post(host, f"{base}/grids/yield", {}, tab=tab)
    assert status == 200, body
    grid = body["data"]["grid"]
    assert grid["table"] == "RQ_YLD"
    yr, yc, _yold = _first_value(grid)
    rev = _write(host, grid, yr, yc, "0.5", 2, tab=tab)
    status, body = _post(
        host,
        f"{base}/grids/yield/apply",
        {"draft_id": grid["draft_id"], "expected_rev": rev, "expected_epoch": ws["epoch"]},
        tab=tab,
    )
    assert status == 200, body
    applied = body["data"]
    assert applied["notice"]["text"].startswith("수율 편집값을 활성 시나리오에 적용했습니다.")
    epoch = applied["ws"]["epoch"]
    assert epoch == ws["epoch"] + 1
    # PKG PLAN 초안은 그 표 양식이 그대로라 같은 편집본 · 같은 칸 수
    status, body = _post(host, f"{base}/grids/pkg", {}, tab=tab)
    again = body["data"]["grid"]
    assert again["draft_id"] == plan["draft_id"] and again["counts"]["cells"] == 1
    assert body["data"]["ws"]["pending_cells"] == {"RQ_PKG_PLAN": 1, "RQ_YLD": 0}

    # 수율 붙여넣기 — 양식 그대로 붙여넣으면 곧바로 적용(판 +1)
    response = http(host, "GET", f"{base}/paste/yield/template.csv", headers={"x-capa-tab": tab})
    text = response.body.decode("utf-8-sig").replace(",", "\t")
    status, body = _post(
        host, f"{base}/paste/yield", {"text": text, "expected_epoch": epoch}, tab=tab
    )
    assert status == 200 and body["data"]["ws"]["epoch"] == epoch + 1, body
    epoch += 1

    # PKG PLAN 대기 표를 적용 — 대기 표가 원본이고 적용하면 비워진다
    response = http(host, "GET", f"{base}/paste/pkg/template.csv", headers={"x-capa-tab": tab})
    text = response.body.decode("utf-8-sig").replace(",", "\t")
    status, body = _post(
        host, f"{base}/paste/pkg", {"text": text, "expected_epoch": epoch}, tab=tab
    )
    staged = body["data"]["grid"]
    assert body["data"]["ws"]["staged"] and staged["counts"]["cells"] == 0
    status, body = _post(
        host,
        f"{base}/grids/pkg/apply",
        {"draft_id": staged["draft_id"], "expected_rev": staged["rev"], "expected_epoch": epoch},
        tab=tab,
    )
    assert status == 200 and not body["data"]["ws"]["staged"], body
    epoch = body["data"]["ws"]["epoch"]

    status, body = _post(
        host,
        f"{base}/revision",
        {"name": "수율 시험", "expected_epoch": epoch, "discard_confirmed": True},
        tab=tab,
    )
    assert status == 200 and body["data"]["saved"], body
    snapshot = load_scenario_snapshot_for_activation(
        str(settings.DUCKDB_PATH.resolve()), body["data"]["revision_id"]
    )
    yields = snapshot.tables["RQ_YLD"]
    value_columns = [column for column in ("EDS_수율", "BE_수율") if column in yields.columns]
    assert value_columns and (yields[value_columns] == 0.5).any().any()


def test_a_later_save_from_another_tab_is_refused(host: Any) -> None:
    """같은 리비전을 연 두 탭 — 먼저 저장한 뒤 다른 탭의 저장은 409(지금 ScenarioRevisionConflict —
    R4 「나중 저장 거절」)."""
    opened = {}
    for tab in ("tabfirst", "tabsecond"):
        _load(host, tab)
        status, body = _post(host, "/api/v1/plan/workspaces", {}, tab=tab)
        opened[tab] = body["data"]
    assert opened["tabfirst"]["ws"] != opened["tabsecond"]["ws"]
    first = f"/api/v1/plan/workspaces/{opened['tabfirst']['ws']}"
    status, body = _post(host, f"{first}/grids/pkg", {}, tab="tabfirst")
    grid = body["data"]["grid"]
    r, c, _old = _first_value(grid)
    rev = _write(host, grid, r, c, "777", 1, tab="tabfirst")
    status, body = _post(
        host,
        f"{first}/grids/pkg/apply",
        {"draft_id": grid["draft_id"], "expected_rev": rev, "expected_epoch": 0},
        tab="tabfirst",
    )
    status, body = _post(
        host, f"{first}/revision", {"name": "먼저", "expected_epoch": 1}, tab="tabfirst"
    )
    assert status == 200 and body["data"]["saved"], body
    second = f"/api/v1/plan/workspaces/{opened['tabsecond']['ws']}"
    status, body = _post(
        host, f"{second}/revision", {"name": "나중", "expected_epoch": 0}, tab="tabsecond"
    )
    assert status == 409 and body["error"] == "conflict"


def test_a_viewer_edits_but_cannot_save_and_gets_no_save_tail(host: Any) -> None:
    """열람은 고쳐 적용해 보지만(내 화면에서 계산) 저장은 서버가 403 으로 막고, 적용 알림에 「신규
    리비전 저장」 꼬리가 없다(그 단추가 없는 등급 — 설계 규칙 UI-INP-07 예외)."""
    from capa_simulation.auth import grades
    from capa_simulation.components.scenario_edit_bar import REVISION_SAVE_TAIL

    before = grades.caller_source()
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
    try:
        tab = "viewertab"
        status, body = _post(host, "/api/v1/plan/workspaces", {}, tab=tab)
        base = f"/api/v1/plan/workspaces/{body['data']['ws']}"
        status, body = _post(host, f"{base}/grids/pkg", {}, tab=tab)
        grid = body["data"]["grid"]
        r, c, _old = _first_value(grid)
        rev = _write(host, grid, r, c, "55", 1, tab=tab)
        status, body = _post(
            host,
            f"{base}/grids/pkg/apply",
            {"draft_id": grid["draft_id"], "expected_rev": rev, "expected_epoch": 0},
            tab=tab,
        )
        assert status == 200, body
        assert REVISION_SAVE_TAIL not in body["data"]["notice"]["text"]
        from capa_simulation.audit import recorder

        events: list[str] = []
        held_record = recorder.record
        recorder.record = lambda ev, **_kw: events.append(ev)
        try:
            status, body = _post(
                host, f"{base}/revision", {"name": "x", "expected_epoch": 1}, tab=tab
            )
        finally:
            recorder.record = held_record
        assert status == 403 and body["error"] == "grade"
        assert body["message"] == grades.refusal_text("scenario.revision_save")
        assert events == ["authz_fail_grade"]
    finally:
        grades.install_caller_source(before)


def test_a_staged_paste_lives_only_in_the_period_it_was_pasted_for(host: Any) -> None:
    """기간이 바뀌면 붙여넣기 대기 표를 버린다(행 · 달 구성이 맞지 않음 — 지금 원본 토큰 바뀜)."""
    tab = "periodtab"
    status, body = _post(host, "/api/v1/plan/workspaces", {}, tab=tab)
    ws = body["data"]
    base = f"/api/v1/plan/workspaces/{ws['ws']}"
    response = http(host, "GET", f"{base}/paste/pkg/template.csv", headers={"x-capa-tab": tab})
    text = response.body.decode("utf-8-sig").replace(",", "\t")
    status, body = _post(host, f"{base}/paste/pkg", {"text": text, "expected_epoch": 0}, tab=tab)
    assert body["data"]["ws"]["staged"]
    period = body["data"]["period"]
    narrower = {"from": str(period[0]), "to": str(period[0])}
    status, body = _post(host, f"{base}/grids/pkg", narrower, tab=tab)
    assert status == 200 and not body["data"]["ws"]["staged"]
    assert body["data"]["grid"]["shell"]["valueCols"] == [str(period[0])]


def test_a_write_without_the_seen_epoch_is_refused(host: Any) -> None:
    """「나중 저장 거절」 — 본 편집본 판이 빠진 쓰기는 대조를 건너뛰지 않고 422 다(D11)."""
    tab = "epochtab"
    status, body = _post(host, "/api/v1/plan/workspaces", {}, tab=tab)
    base = f"/api/v1/plan/workspaces/{body['data']['ws']}"
    for path, payload in (
        (f"{base}/grids/pkg/discard", {}),
        (f"{base}/paste/pkg", {"text": "x"}),
        (f"{base}/revision", {"name": "판 없음"}),
    ):
        status, refused = _post(host, path, payload, tab=tab)
        assert status == 422 and refused["error"] == "epoch_missing", (path, refused)


def _flip_plan_products(descending: bool) -> None:
    """공용 표시순서의 생산 계획 › PKG PLAN 범위를 제품정보 오름차순 · 내림차순 한 줄로 바꾼다
    (Admin 직접 편집 저장 길)."""
    from capa_simulation.api import admin_area
    from capa_simulation.persistence.cache import load_global_display_order
    from capa_simulation.services.display_order_scopes import PAGE_PLAN, TAB_PKG_PLAN

    database = str(settings.DUCKDB_PATH)
    version = int(load_global_display_order(database).version)
    mode = "내림차순" if descending else "오름차순"
    answer = admin_area.save_display_order(
        database,
        {
            "expected_version": version,
            "page": PAGE_PLAN,
            "tab": TAB_PKG_PLAN,
            "rows": [[1, "제품정보", mode, "", None, "Y"]],
        },
    )
    assert answer["saved"] is True, answer


def test_a_display_order_change_reaches_the_open_workspace_and_its_grid(host: Any) -> None:
    """표시순서만 바뀌면 같은 탭 편집본을 다시 연 요약이 새 표시순서 지문을 싣고, 다시 연 PKG
    PLAN 표는 새 차례로 서며 고친 칸은 제 업무 키 줄에 남는다 — 지금 화면은 다음 회차에 새 차례
    양식을 그린다(`test_editor_row_order_guard` 생산 계획 줄). 편집본은 연 때의 표시순서에 묶이지
    않는다."""
    tab = "tabPlanOrder"
    _flip_plan_products(descending=False)
    status, body = _post(host, "/api/v1/plan/workspaces", {}, tab=tab)
    assert status == 200, body
    ws = body["data"]
    base = f"/api/v1/plan/workspaces/{ws['ws']}"
    status, body = _post(host, f"{base}/grids/pkg", {}, tab=tab)
    grid = body["data"]["grid"]
    keys_before = list(grid["shell"]["keys"])
    products = {key.split("\x1f")[1] for key in keys_before if "\x1f" in key}
    assert len(products) > 1, keys_before[:4]
    r, c, _old = _first_value(grid)
    edited = keys_before[r]
    op = {
        "seq": 1,
        "at": 1.0,
        "gen": grid["gen"],
        "op": "write",
        "rows": [edited],
        "cols": [grid["shell"]["valueCols"][c]],
        "values": [["555"]],
    }
    status, body = _post(
        host,
        f"/api/v1/grid-drafts/{grid['draft_id']}/ops",
        {"mount": "m-order", "known_rev": grid["rev"], "ops": [op]},
        tab=tab,
    )
    assert status == 200 and body["data"]["counts"]["cells"] == 1, body
    try:
        _flip_plan_products(descending=True)
        status, body = _post(host, "/api/v1/plan/workspaces", {}, tab=tab)
        again_ws = body["data"]
        assert again_ws["ws"] == ws["ws"] and again_ws["epoch"] == ws["epoch"]
        assert again_ws["order_digest"] != ws["order_digest"]
        status, body = _post(host, f"{base}/grids/pkg", {}, tab=tab)
        assert status == 200, body
        again = body["data"]["grid"]
        keys_after = list(again["shell"]["keys"])
        assert keys_after != keys_before and sorted(keys_after) == sorted(keys_before)
        assert again["draft_id"] == grid["draft_id"] and again["counts"]["cells"] == 1
        assert again["draft"]["cells"] == [[keys_after.index(edited), c, 555.0]]
    finally:
        _flip_plan_products(descending=False)


# ------------------------------------- 환산 표 줄 · 머리 = 보통 단계(views-10 · density (가))
def _conversion() -> view.Conversion:
    """제품 소계 · 생산 합계가 서는 작은 환산 결과(합성 DEMO 값)."""
    months = ["202701", "202702", "202703"]
    monthly = pd.DataFrame(
        {
            "양산구분": ["양산"] * 4 + ["ER"] * 2,
            "제품정보": ["DEMO_A", "DEMO_A", "DEMO_B", "DEMO_B", "DEMO_C", "DEMO_C"],
            "Stack": ["8H", "12H", "8H", "12H", "8H", "16H"],
            **{
                month: [float((row + index) % 5) * 10.0 for row in range(6)]
                for index, month in enumerate(months)
            },
        }
    )
    return view.Conversion(
        start=202701,
        end=202703,
        choice=view.ConversionChoice(),
        monthly=monthly,
        classification=["양산구분", "제품정보", "Stack"],
        excluded=pd.DataFrame(),
        csv_name="",
        csv=b"",
        excluded_name="",
        unit="",
        decimals=0,
        caption="",
        caption_help=None,
    )


def _built_now(done: view.Conversion) -> tuple[Any, Any, int, Any]:
    """지금 앱 짓는 몫(`build_split_table_figures` + `_add_table_grid`) 그대로 — 다시 재기 전
    그림."""
    from capa_simulation.components import grouped_monthly_table as grouped
    from capa_simulation.components.monthly_table_base import (
        COLUMN_LABELS,
        build_split_table_figures,
        classification_widths,
        header_label,
        month_label,
    )

    months = [column for column in done.monthly.columns if column not in done.classification]
    display = grouped._build_display_rows(done.monthly, done.classification, months, None)
    widths = classification_widths(
        display.classification_values, done.classification, COLUMN_LABELS
    )
    label, month = build_split_table_figures(
        classification_headers=[
            header_label(COLUMN_LABELS.get(column, column)) for column in done.classification
        ],
        classification_values=display.classification_values,
        classification_fill_colors=grouped._classification_fill_colors(
            display, done.classification
        ),
        column_widths=widths,
        month_headers=[header_label(month_label(value)) for value in months],
        month_values=grouped._formatted_month_values(display, len(months), done.decimals),
        month_row_colors=grouped._month_fill_colors(display),
        row_count=len(display.row_types),
    )
    grouped._add_table_grid(
        label_figure=label,
        month_figure=month,
        classification_widths=widths,
        month_columns=months,
        product_total_rows=display.product_total_rows,
        production_total_rows=display.production_total_rows,
        grand_total_row=display.grand_total_row,
        row_count=len(display.row_types),
    )
    return label, month, len(display.row_types), display


def _close(got: Any, want: Any, where: str = "") -> None:
    """두 JSON 값이 같다(수는 1e-9 안)."""
    if isinstance(want, dict):
        assert isinstance(got, dict) and sorted(got) == sorted(want), where
        for key in want:
            _close(got[key], want[key], f"{where}.{key}")
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), where
        for index, (one, other) in enumerate(zip(got, want, strict=True)):
            _close(one, other, f"{where}[{index}]")
    elif isinstance(want, float) or isinstance(got, float):
        assert got == pytest.approx(want, abs=1e-9), where
    else:
        assert got == want, where


def test_the_conversion_table_rows_and_head_are_the_regular_step() -> None:
    """환산 표 그림 칸 · 머리 30 · 그림 높이 = 30 + 30 × 줄 수, 머리 띠 · 굵은 선 자리도 30 셈 —
    같은 화면 PKG PLAN · 수율 편집 그리드 줄(보통 단계)과 같은 간격."""
    from capa_simulation.api.react_tokens import row_steps

    done = _conversion()
    split = view.split_table(done)
    assert split is not None
    *_, rows, display = _built_now(done)
    step = row_steps()["regular"]
    assert step == 30
    height = step + step * rows
    for spec in (split.labels, split.months):
        table = spec["data"][0]
        assert table["type"] == "table"
        assert table["header"]["height"] == step
        assert table["cells"]["height"] == step
        assert spec["layout"]["height"] == height
        assert spec["layout"]["yaxis"]["range"] == [height, 0]
        ys = {round(shape["y0"], 9) for shape in spec["layout"]["shapes"]}
        # 머리 띠 아랫변(머리 30) · 생산 합계 · 제품 소계 · 총합 줄 아래 가로선(줄 30 셈).
        band = next(s for s in spec["layout"]["shapes"] if s.get("type") == "rect")
        assert band["y0"] == pytest.approx(1 - step / height)
        for total in (
            *display.product_total_rows,
            *display.production_total_rows,
            display.grand_total_row,
        ):
            assert round(1 - (step + (total + 1) * step) / height, 9) in ys
    # 표 자리 값(분류 폭 · 바닥 폭 · 월 칸 수)은 높이와 무관 — 덩이 table.layout 그대로.
    assert split.month_count == 3


def test_the_conversion_head_is_the_figure_header_text() -> None:
    """표를 내렸을 때 화면이 다시 세우는 머리 줄 글(table.layout head — 보드 답 MA-FIT 줄 7
    가)은 그림 머리 글자 trace 의 글 · 글 크기 그대로(굵게 · 줄바꿈 없는 공백만 뺌), 높이는 다시
    잰 머리(보통 단계), 굵은 선은 분기가 바뀌는 달 앞."""
    from capa_simulation.api.react_tokens import row_steps

    done = _conversion()
    split = view.split_table(done)
    assert split is not None
    head = split.head
    assert _drawn_head(split.labels) == (head["labels"], head["font"])
    assert _drawn_head(split.months) == (head["months"], head["font"])
    # 기준선 = 그림 머리 글자 점(그림 위에서 잰 px — 뒤집힌 축) + plotly 기준선 몫(0.25em).
    for spec in (split.labels, split.months):
        points = set(spec["data"][1]["y"])
        assert points == {head["baseline"] - 0.25 * head["font"]}
        assert spec["layout"]["yaxis"]["range"][1] == 0
    assert head["height"] == row_steps()["regular"]
    assert head["strong"] == []
    assert view.split_table(_conversion_across_quarters()).head["strong"] == [1]  # type: ignore[union-attr]


def _drawn_head(spec: dict[str, Any]) -> tuple[list[str], int]:
    """월 표 그림의 머리 글자 trace(둘째 trace) 글(굵게 · 줄바꿈 없는 공백을 뺀 맨 글)과 글 크기."""
    trace = spec["data"][1]
    texts = [
        text.removeprefix("<b>").removesuffix("</b>").replace(chr(0xA0), " ")
        for text in trace["text"]
    ]
    return texts, trace["textfont"]["size"]


def test_the_served_conversion_layout_carries_the_figure_head_text(host: Any) -> None:
    """환산 답의 table.layout 덩이는 머리 줄 글(head)을 싣고, 그 글 · 글 크기는 같은 답에 실은 두
    그림의 머리 글자 trace 그대로다 — 덩이에서 빠지면 화면은 말없이 그림 머리만으로 돌아간다."""
    status, body = _get(host, "/api/v1/views/load-conversion")
    assert status == 200
    blocks = body["data"]["blocks"]
    head = blocks["load_conversion/table.layout"]["head"]
    assert head["labels"] and head["months"]
    assert _drawn_head(blocks["load_conversion/table.labels"]) == (head["labels"], head["font"])
    assert _drawn_head(blocks["load_conversion/table.months"]) == (head["months"], head["font"])
    assert len(head["months"]) == blocks["load_conversion/table.layout"]["month_count"]


def _conversion_across_quarters() -> Any:
    """분기를 넘는 두 달(26.12 → 27.01)만 남긴 환산 — 굵은 선 자리를 본다."""
    from dataclasses import replace

    done = _conversion()
    classification = list(done.classification)
    monthly = done.monthly.rename(columns={"202701": "202612", "202702": "202701"}).drop(
        columns=["202703"]
    )
    return replace(done, monthly=monthly[[*classification, "202612", "202701"]])


def test_the_resized_table_is_what_the_builder_draws_at_those_heights(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """다시 잰 그림은 지금 앱 짓는 몫을 줄 · 머리 30 상수로 돌린 그림과 같다 — 짓는 몫에 높이에 매인
    자리가 새로 생기면 여기서 갈린다."""
    from capa_simulation.api.figures import spec_of
    from capa_simulation.components import grouped_monthly_table, monthly_table_base

    done = _conversion()
    split = view.split_table(done)
    assert split is not None
    for module in (monthly_table_base, grouped_monthly_table):
        monkeypatch.setattr(module, "ROW_HEIGHT_PX", 30)
        monkeypatch.setattr(module, "HEADER_HEIGHT_PX", 30)
    label, month, *_ = _built_now(done)
    _close(split.labels, spec_of(label), "labels")
    _close(split.months, spec_of(month), "months")


def test_the_current_app_month_table_heights_stay_27_and_36() -> None:
    """지금 앱 길(생산 계획 · 다른 월 표)은 그대로 — 짓는 몫은 27 · 36 이고, 같은 높이로 다시 재면
    받은 그림과 같다."""
    from capa_simulation.api.figures import spec_of
    from capa_simulation.components import grouped_monthly_table, monthly_table_base
    from capa_simulation.design import tokens

    grouped_names = vars(grouped_monthly_table)
    assert monthly_table_base.ROW_HEIGHT_PX == grouped_names["ROW_HEIGHT_PX"] == 27
    assert monthly_table_base.HEADER_HEIGHT_PX == grouped_names["HEADER_HEIGHT_PX"] == 36
    assert (tokens.TABLE_ROW_HEIGHT_PX, tokens.TABLE_HEADER_HEIGHT_PX) == (27, 36)
    label, month, rows, _ = _built_now(_conversion())
    for figure in (label, month):
        spec = spec_of(figure)
        assert spec["data"][0]["cells"]["height"] == 27
        assert spec["data"][0]["header"]["height"] == 36
        assert spec["layout"]["height"] == 36 + 27 * rows
        _close(view.sized_table_spec(figure, row_count=rows, row_px=27, header_px=36), spec)


def test_the_three_plan_tabs_share_one_row_pitch() -> None:
    """생산 계획 세 탭(환산 · PKG PLAN · 수율)을 오가도 줄 간격이 같다 — 환산 그림 칸 높이 = 편집
    그리드 줄 높이(보통 단계 토큰 — `EditGrid.tsx` 의 `ROW_H`)."""
    from capa_simulation.api.react_tokens import row_steps
    from capa_simulation.design import tokens

    split = view.split_table(_conversion())
    assert split is not None
    edit_grid = (
        Path(__file__).resolve().parents[1] / "frontend" / "src" / "grid" / "view" / "EditGrid.tsx"
    ).read_text(encoding="utf-8")
    row_h = r"const ROW_H = TOKENS\.(constants\.MONTH_GRID_ROW_HEIGHT_PX|rowSteps\.regular)\n"
    assert re.search(row_h, edit_grid)
    assert row_steps()["regular"] == tokens.MONTH_GRID_ROW_HEIGHT_PX
    assert split.labels["data"][0]["cells"]["height"] == tokens.MONTH_GRID_ROW_HEIGHT_PX
    assert split.months["data"][0]["cells"]["height"] == tokens.MONTH_GRID_ROW_HEIGHT_PX
