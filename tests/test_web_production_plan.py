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
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, plan_workspace, production_plan
from capa_simulation.api import production_plan_view as view
from capa_simulation.api.host import create_host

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
    assert getattr(view, name) == _page_constants()[name]


def test_the_tab_labels_match_the_screen_tabs() -> None:
    constants = _page_constants()
    shown = [f":material/{icon}: {name}" for icon, name in view.TABS]
    assert shown == [constants["TAB_CONVERSION"], constants["TAB_PKG_PLAN"], constants["TAB_YIELD"]]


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

    class Base:
        database = ":memory:"

    item = plan_workspace.PlanWorkspace(
        ws_id="w",
        key=plan_workspace.DraftKey("", "-", "scenario", "plan:r"),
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


def _post(app: Any, target: str, body: dict[str, Any]) -> tuple[int, Any]:
    response = http(
        app,
        "POST",
        target,
        body=json.dumps(body).encode("utf-8"),
        headers={"content-type": "application/json"},
    )
    return response.status, json.loads(response.body)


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
