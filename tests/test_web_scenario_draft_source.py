# Purpose: 탭마다 하나인 시나리오 편집본이 앱 전역 계산 원천이 되고 탭끼리 섞이지 않는지 지킨다.

"""새 서버 `api.scenario_edits` 를 계산 원천으로 — 지금 앱 `active_scenario` 한 칸과 같은 동작.

- 기준 정보 · 생산 계획에서 적용한 편집은 저장 전에도 계산 화면 아홉(HOME · Static Capa · 산출
  결과 · 필요 단축 · 공정 Capa 상세 · 제약 시뮬레이션 · 표준 목표 · 가용설비 현황 · HOME 설정)이
  `source=draft:<번호>` 로 읽고, 그 값은 같은 편집본을 저장한 리비전을 읽은 값과 같다(생산 계획
  적용 글 「… 홈 대시보드가 이 계획으로 다시 계산됩니다」 가 참).
- 편집본 번호는 하나다 — 생산 계획 `ws` · 기준 정보 `edit_id` · 계산 대상이 같은 번호.
- 다른 탭의 번호는 없는 것과 같다(404). 탭 머리 없는 내려받기는 사람만 견준다.
- 응답 머리 `X-Capa-Draft` 가 그 탭 편집본의 「번호.판.리비전」(적용한 편집이 없으면 「-」)을 단다.
- 다른 화면의 적용이 표 양식을 바꾸면 이 화면의 적용 전 초안은 버리고 한 번 알린다(지금
  `_grid_survivors` · `OTHER_APPLY_DROPPED_NOTICE`). 바꾸지 않은 표의 초안은 남는다.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, production_plan, scenario_edits
from capa_simulation.api.host import create_host

TAB = "drafttab"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.api import grid_drafts
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("draftdb")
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


def _raw(app: Any, method: str, path: str, body: Any = None, tab: str | None = TAB) -> Any:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json"}
    if tab is not None:
        headers["x-capa-tab"] = tab
    return http(app, method, "/api/v1" + path, headers=headers, body=raw)


def _call(
    app: Any, method: str, path: str, body: Any = None, tab: str | None = TAB
) -> tuple[int, Any]:
    response = _raw(app, method, path, body, tab)
    return response.status, json.loads(response.body)


def _mark(response: Any) -> str | None:
    value: str | None = response.header("x-capa-draft")
    return value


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
    리비전을 불러올 때 본 최신을 적는다(신규 리비전 저장의 대조 값)."""
    status, body = _call(app, "GET", "/shell/status?resume=", tab=tab)
    assert status == 200, body
    return str(body["data"]["meta"]["revision"])


def _ref_edit(app: Any, revision: str, table: str, value: float, tab: str = TAB) -> dict[str, Any]:
    """기준 정보 편집 표 첫 칸을 고치고(적용하지 않음) 그 표 상태를 돌려준다."""
    source = f"revision:{revision}"
    status, body = _call(
        app, "POST", "/reference-data/grids", {"table": table, "source": source}, tab
    )
    assert status == 200, body
    state = body["data"]
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [_op(state, 1, 0, 0, value)]},
        tab,
    )
    assert status == 200, body
    return {**state, "rev": body["data"]["rev"]}


def _ref_apply(app: Any, revision: str, table: str, value: float, tab: str = TAB) -> dict[str, Any]:
    state = _ref_edit(app, revision, table, value, tab)
    status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": state["rev"]},
        tab,
    )
    assert status == 200 and body["data"]["applied_now"] is True, body
    return state


def _plan_apply(app: Any, revision: str, tab: str = TAB) -> dict[str, Any]:
    status, body = _call(app, "POST", "/plan/workspaces", {"source": f"revision:{revision}"}, tab)
    assert status == 200, body
    ws = body["data"]
    base = f"/plan/workspaces/{ws['ws']}"
    status, body = _call(app, "POST", f"{base}/grids/pkg", {}, tab)
    grid = body["data"]["grid"]
    r, c, old = _first_value(grid["shell"])
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{grid['draft_id']}/ops",
        {"mount": "m1", "known_rev": grid["rev"], "ops": [_op(grid, 1, r, c, old * 3 + 50)]},
        tab,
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
        tab,
    )
    assert status == 200 and "refusal" not in body["data"], body
    assert "홈 대시보드가 이 계획으로 다시 계산됩니다" in body["data"]["notice"]["text"]
    reply: dict[str, Any] = body["data"]
    return reply


def _blocks(app: Any, path: str, source: str, tab: str = TAB) -> dict[str, Any]:
    joiner = "&" if "?" in path else "?"
    status, body = _call(app, "GET", f"{path}{joiner}source={source}", tab=tab)
    assert status == 200, body
    blocks: dict[str, Any] = body["data"]["blocks"]
    return blocks


def _discard(app: Any, tab: str = TAB) -> None:
    status, body = _call(app, "POST", "/scenario-edits/discard", {}, tab)
    assert status == 200, body


VIEWS = (
    "/views/home",
    "/views/static-capa",
    "/views/calculation-result/required",
    "/views/required-shortening",
    "/views/process-capa-detail",
    "/views/constraint-simulation",
    "/views/standard-target",
    "/views/available-equipment",
    "/home/settings",
)


# 저장 전 편집본이면 달라야 맞는 이름표 칸 — 알림 범위 이름(「미저장 편집」) · 내려받기 이름
# (`_unsaved`).
LABEL_KEYS = frozenset({"scope", "scope_label", "files", "file_name"})


def _strip(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _strip(item) for key, item in value.items() if key not in LABEL_KEYS}
    if isinstance(value, list):
        return [_strip(item) for item in value]
    return value


def _values(blocks: dict[str, Any]) -> dict[str, Any]:
    """계산 값 덩이만 — 이름표(조건 줄 · 주요 Case 칩 · 알림 범위 이름 · 내려받기 이름)를 뺀다.
    그 이름표는 저장 전 편집본이면 「미저장 편집」 · `_unsaved` 꼬리로 달라야 맞다(지금 앱과
    같음)."""
    return {
        key: _strip(value)
        for key, value in blocks.items()
        if not key.endswith(("/conditions", "/card.view"))
    }


def test_calc_views_read_the_tabs_applied_draft_and_it_equals_the_saved_revision(host: Any) -> None:
    revision = _revision(host)
    before = {path: _blocks(host, path, f"revision:{revision}") for path in VIEWS}
    applied = _plan_apply(host, revision)
    draft = applied["ws"]["ws"]
    _ref_apply(host, revision, "RQ_RUN_RATE", 0.31)
    # 두 화면이 같은 편집본 하나를 쓴다 — 생산 계획 번호가 계산 대상 번호다.
    held = scenario_edits.EDITS.slot("", TAB)
    assert held is not None and held.edit_id == draft and held.unsaved
    drafted = {path: _blocks(host, path, f"draft:{draft}") for path in VIEWS}
    # 이 표본에서 값이 움직이는 화면(나머지는 이 편집이 경고 · 확보 미달 공정 · 기본 공정 · 카드에
    # 닿지 않아 같은 값 — 아래 저장본 맞대기로 본다).
    for path in ("/views/home", "/views/calculation-result/required"):
        assert _values(drafted[path]) != _values(before[path]), f"{path} 저장 전 편집으로 다시 계산"
    # 리비전으로 물으면 저장본 그대로(편집본이 끼어들지 않는다).
    assert (
        _blocks(host, "/views/static-capa", f"revision:{revision}") == before["/views/static-capa"]
    )
    # 저장 전 편집본 계산의 이름표는 지금 앱처럼 「미저장 편집」 · 내려받기 이름 `_unsaved` 꼬리 ·
    # 주요 Case 칩은 칠하지도 「슬롯 밖」 이라 하지도 않는다.
    alerts = drafted["/views/static-capa"]["static_capa/alerts"]["items"]
    assert alerts and all("미저장 편집" in item["scope_label"] for item in alerts)
    files = drafted["/views/calculation-result/required"]["calculation_result@소요대수/heading"]
    assert files["files"]["csv"].endswith("_unsaved.csv")
    chips = drafted["/views/home"]["home/card.view"]["chips"]
    assert chips["outside"] is False and chips["status"] is None
    assert not any(item["painted"] for item in chips["items"])
    summary = _raw(host, "GET", f"/views/home/summary.xlsx?source=draft:{draft}")
    assert summary.status == 200 and "_unsaved" in str(summary.header("content-disposition"))
    status, body = _call(
        host,
        "POST",
        "/scenario-edits/revision",
        {"source": f"revision:{revision}", "name": "원천 시험", "note": ""},
    )
    assert status == 200 and body["data"].get("saved") is True, body
    saved = body["data"]["revision_id"]
    after = {path: _blocks(host, path, f"revision:{saved}") for path in VIEWS}
    for path in VIEWS:
        assert _values(after[path]) == _values(drafted[path]), path


def test_a_draft_number_belongs_to_its_own_tab_and_the_header_marks_it(host: Any) -> None:
    revision = _revision(host)
    _discard(host)
    response = _raw(host, "GET", "/shell/status")
    assert _mark(response) == "-"
    applied = _plan_apply(host, revision)
    draft = applied["ws"]["ws"]
    response = _raw(host, "GET", f"/views/static-capa?source=draft:{draft}")
    assert response.status == 200
    held = scenario_edits.EDITS.slot("", TAB)
    assert held is not None
    assert _mark(response) == f"{draft}.{held.epoch}.{revision}"
    # 다른 탭은 그 번호를 쓰지 못하고, 제 탭 표지는 「-」 다.
    other = _raw(host, "GET", f"/views/static-capa?source=draft:{draft}", tab="othertab")
    assert other.status == 404 and json.loads(other.body)["error"] == "draft_not_found"
    assert _mark(other) == "-"
    status, body = _call(host, "POST", f"/plan/workspaces/{draft}/grids/pkg", {}, tab="othertab")
    assert status == 404 and body["error"] == "ws_not_found", body
    # 탭 머리를 싣지 못하는 내려받기는 사람만 견준다(표지는 달지 않는다).
    download = _raw(host, "GET", f"/views/home/summary.xlsx?source=draft:{draft}", tab=None)
    assert download.status == 200
    assert _mark(download) is None
    # 남의 번호(다른 사람)는 없는 것과 같다.
    assert scenario_edits.EDITS.get(draft, user="someone-else") is None
    _discard(host)
    assert _mark(_raw(host, "GET", "/shell/status")) == "-"


def test_another_screens_apply_drops_only_the_drafts_whose_form_changed(host: Any) -> None:
    """생산 계획 가상 제품 등록이 기준 정보 편집 표 양식을 바꾸면 그 표의 적용 전 초안은 버리고
    알리며, 바꾸지 않은 표의 초안은 남는다(지금 `_grid_survivors`). 옛 양식 위의 적용은 덮어쓰지
    않는다."""
    from capa_simulation.api import reference_data

    tab = "survivetab"
    revision = _revision(host, tab)
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{revision}"}, tab)
    ws = body["data"]
    base = f"/plan/workspaces/{ws['ws']}"
    status, body = _call(host, "GET", f"{base}/virtual-product", None, tab)
    option = body["data"]["options"][0]
    # 가상 제품이 행을 더할 표 · 더하지 않을 표를 하나씩 미리 고쳐 둔다(적용하지 않음).
    from capa_simulation.services.virtual_product import VirtualProductRequest, clone_product

    held = scenario_edits.EDITS.slot("", tab)
    assert held is not None
    touched = set(
        clone_product(
            held.active["tables"],
            VirtualProductRequest(
                option["product"], option["stack"], "DEMO_VP_SURV", option["stack"]
            ),
        )
    )
    tables = sorted(reference_data.rules())
    hit = next(name for name in tables if name in touched)
    kept = next(name for name in tables if name not in touched)
    hit_state = _ref_edit(host, revision, hit, 0.5, tab)
    kept_state = _ref_edit(host, revision, kept, 0.25, tab)
    status, body = _call(
        host,
        "POST",
        f"{base}/virtual-product",
        {
            "source_product": option["product"],
            "source_stack": option["stack"],
            "product": "DEMO_VP_SURV",
            "stack": option["stack"],
            "expected_epoch": ws["epoch"],
        },
        tab,
    )
    assert status == 200 and "refusal" not in body["data"], body
    # 옛 양식 위의 적용은 쓰지 않고, 새 양식으로 다시 지은 표와 알림을 돌려준다.
    epoch = held.epoch
    status, body = _call(
        host,
        "POST",
        f"/reference-data/grids/{hit_state['draft_id']}/apply",
        {"expected_rev": hit_state["rev"]},
        tab,
    )
    assert status == 200 and body["data"]["applied_now"] is False, body
    assert held.epoch == epoch
    assert body["data"]["counts"]["cells"] == 0
    note = body["data"]["notes"][0]
    assert note["flash"] == "warning" and "다른 화면의 적용으로 표 내용이 바뀌어" in note["full"]
    assert f"{reference_data.rules()[hit].title} 1칸" in note["full"]
    # 바꾸지 않은 표는 다시 열어도 초안이 그대로다(알림 없음).
    status, body = _call(
        host,
        "POST",
        "/reference-data/grids",
        {"table": kept, "source": f"revision:{revision}"},
        tab,
    )
    assert body["data"]["draft_id"] == kept_state["draft_id"]
    assert body["data"]["counts"]["cells"] == 1 and "notes" not in body["data"]
    _discard(host, tab)


@pytest.mark.parametrize(
    ("with_draft", "named"),
    [(True, "(PKG PLAN 1칸 · PKG PLAN 붙여넣기)"), (False, "(PKG PLAN 붙여넣기)")],
)
def test_a_reference_apply_drops_the_plans_staged_paste_and_says_so(
    host: Any, with_draft: bool, named: str
) -> None:
    """기준 정보 적용(다른 화면)이 편집본을 바꾸면 생산 계획 붙여넣기 대기는 버리고 다음에 표를
    열 때 한 번 알린다(지금 load_conversion `_grid_survivors` — 붙여넣기 대기는 늘 버림). 그 위
    초안은 PKG PLAN 내용이 그대로여도 함께 버리고, 초안 없이 대기 표만 있어도 알린다."""
    tab = f"stagedtab{int(with_draft)}"
    revision = _revision(host, tab)
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{revision}"}, tab)
    ws = body["data"]
    base = f"/plan/workspaces/{ws['ws']}"
    status, body = _call(host, "POST", f"{base}/grids/pkg", {}, tab)
    grid = body["data"]["grid"]
    raw = _raw(host, "GET", f"{base}/paste/pkg/template.csv", None, tab)
    text = raw.body.decode("utf-8-sig").replace(",", "\t")
    status, body = _call(
        host, "POST", f"{base}/paste/pkg", {"text": text, "expected_epoch": ws["epoch"]}, tab
    )
    assert status == 200 and body["data"]["ws"]["staged"] is True, body
    assert grid["draft_id"]
    if with_draft:
        # 대기 표 양식 위에 PKG PLAN 칸 하나를 고쳐 둔다(대기 표에 붙은 초안 — 함께 버려진다).
        staged = body["data"]["grid"]
        r, c, old = _first_value(staged["shell"])
        status, body = _call(
            host,
            "POST",
            f"/grid-drafts/{staged['draft_id']}/ops",
            {"mount": "m1", "known_rev": staged["rev"], "ops": [_op(staged, 1, r, c, old + 1)]},
            tab,
        )
        assert status == 200, body
    _ref_apply(host, revision, "RQ_RUN_RATE", 0.44, tab)
    status, body = _call(host, "POST", f"{base}/grids/pkg", {}, tab)
    assert status == 200, body
    data = body["data"]
    assert data["ws"]["staged"] is False and data["staged"] is False
    notes = [note for note in data["alerts"] if note.get("flash") == "warning"]
    assert len(notes) == 1 and named in notes[0]["full"], data["alerts"]
    assert data["grid"]["counts"]["cells"] == 0
    # 한 번만 알린다.
    status, body = _call(host, "POST", f"{base}/grids/pkg", {}, tab)
    assert not [note for note in body["data"]["alerts"] if note.get("flash") == "warning"]
    _discard(host, tab)


def test_another_screens_apply_keeps_untouched_plan_drafts_and_drops_only_the_changed_one(
    host: Any,
) -> None:
    """다른 화면의 적용이 건드리지 않은 생산 계획 표(수율)의 초안은 남고, 계획을 바꾼 적용이면
    PKG PLAN 초안만 버리고 그 표만 이름으로 알린다(지금 load_conversion `_grid_survivors` — 양식
    내용 대조)."""
    tab = "plansurvivetab"
    revision = _revision(host, tab)
    status, body = _call(host, "POST", "/plan/workspaces", {"source": f"revision:{revision}"}, tab)
    ws = body["data"]
    base = f"/plan/workspaces/{ws['ws']}"
    drafts: dict[str, str] = {}
    for name in ("pkg", "yield"):
        status, body = _call(host, "POST", f"{base}/grids/{name}", {}, tab)
        assert status == 200, body
        grid = body["data"]["grid"]
        r, c, old = _first_value(grid["shell"])
        value = old + 1 if name == "pkg" else round(min(old, 0.9) * 0.5, 4)
        status, body = _call(
            host,
            "POST",
            f"/grid-drafts/{grid['draft_id']}/ops",
            {"mount": "m1", "known_rev": grid["rev"], "ops": [_op(grid, 1, r, c, value)]},
            tab,
        )
        assert status == 200, body
        drafts[name] = grid["draft_id"]
    # ① 기준 정보 적용(계획 · 수율 양식에 닿지 않음) — 두 초안 모두 남고 알림 없음.
    _ref_apply(host, revision, "RQ_RUN_RATE", 0.52, tab)
    for name in ("pkg", "yield"):
        status, body = _call(host, "POST", f"{base}/grids/{name}", {}, tab)
        data = body["data"]
        assert data["grid"]["draft_id"] == drafts[name] and data["grid"]["counts"]["cells"] == 1
        assert not [note for note in data["alerts"] if note.get("flash") == "warning"]
    # ② 다른 화면이 계획 표를 바꾼 적용(편집본 표 갈아 끼우기 — 같은 길) — PKG PLAN 초안만 버린다.
    held = scenario_edits.EDITS.slot("", tab)
    assert held is not None
    plan = held.active["tables"]["RQ_PKG_PLAN"].copy()
    plan.loc[plan.index[0], "생산수량"] = float(plan["생산수량"].iloc[0]) + 11.0
    with held.lock:
        scenario_edits.replace_tables(held, {"RQ_PKG_PLAN": plan})
    status, body = _call(host, "POST", f"{base}/grids/pkg", {}, tab)
    data = body["data"]
    notes = [note for note in data["alerts"] if note.get("flash") == "warning"]
    assert len(notes) == 1 and "(PKG PLAN 1칸)" in notes[0]["full"], data["alerts"]
    assert data["grid"]["counts"]["cells"] == 0
    status, body = _call(host, "POST", f"{base}/grids/yield", {}, tab)
    data = body["data"]
    assert data["grid"]["draft_id"] == drafts["yield"] and data["grid"]["counts"]["cells"] == 1
    _discard(host, tab)


UNIT_VIEW = "/views/calculation-result/unit-capacity"


def _unit_processes(app: Any, source: str, tab: str) -> list[str]:
    """산출 결과 대당 Capa 표의 공정 차례(첫 칸 원본 이름 — 같은 공정 줄은 하나로)."""
    table = _blocks(app, UNIT_VIEW, source, tab)["calculation_result@대당 Capa/table"]
    return list(dict.fromkeys(str(row[0]["value"]) for row in table["rows"]))


def _scope_rows(page: str, tab: str) -> list[list[Any]]:
    """공용 표시순서의 그 범위 줄(직접 편집 저장 본문 꼴 — 규칙 칸 차례)."""
    import pandas as pd

    from capa_simulation.persistence.cache import load_global_display_order
    from capa_simulation.services.display_order_editor import DISPLAY_ORDER_RULE_COLUMNS

    rules = load_global_display_order(str(settings.DUCKDB_PATH)).rules
    picked = rules[(rules["페이지 구분"] == page) & (rules["탭 구분"] == tab)]
    return [
        [None if pd.isna(value) else value for value in row]
        for row in picked[list(DISPLAY_ORDER_RULE_COLUMNS)].itertuples(index=False)
    ]


def _save_scope(page: str, tab: str, rows: list[list[Any]]) -> None:
    """Admin 직접 편집 저장 길(`admin_area.save_display_order`)로 그 범위를 바꾼다."""
    from capa_simulation.api import admin_area
    from capa_simulation.persistence.cache import load_global_display_order

    database = str(settings.DUCKDB_PATH)
    version = int(load_global_display_order(database).version)
    answer = admin_area.save_display_order(
        database, {"expected_version": version, "page": page, "tab": tab, "rows": rows}
    )
    assert answer["saved"] is True, answer


def test_a_display_order_change_reaches_the_tabs_applied_draft_on_a_calc_view(host: Any) -> None:
    """같은 탭에 편집을 적용한 채(계산 대상 `draft:<번호>`) 공용 표시순서가 바뀌면, 편집본을 다시
    열지 않고 곧장 연 계산 화면도 새 차례다 — 지금 앱은 저장한 세션의 표시순서를 곧바로 갈아
    끼워(`reference_cache.apply_global_display_order` — 편집은 그대로) 다음 회차의 산출 결과가 새
    차례로 선다(두 앱 장면 w10-scr-a ord-b: 지금 앱 뒤집힌 차례 ↔ 고치기 전 새 앱 옛 차례)."""
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_UNIT_CAPACITY

    tab = "ordertab"
    revision = _revision(host, tab)
    _ref_apply(host, revision, "RQ_RUN_RATE", 0.33, tab)
    held = scenario_edits.EDITS.slot("", tab)
    assert held is not None and held.unsaved
    draft = f"draft:{held.edit_id}"
    epoch = held.epoch
    opened = held.base
    before = _unit_processes(host, draft, tab)
    assert len(before) > 1, before
    # 표시순서가 그대로면 바탕을 갈지 않는다(같은 지문 — 요약 order_digest 가 헛되이 바뀌지 않게).
    assert held.base is opened
    original = _scope_rows(PAGE_CALCULATION, TAB_UNIT_CAPACITY)
    try:
        _save_scope(PAGE_CALCULATION, TAB_UNIT_CAPACITY, [[1, "공정", "내림차순", "", None, "Y"]])
        flipped = _unit_processes(host, f"revision:{revision}", tab)
        assert flipped != before and sorted(flipped) == sorted(before), flipped
        assert _unit_processes(host, draft, tab) == flipped
        # 편집은 그대로 — 같은 편집본 · 같은 판, 저장 안 함 그대로.
        again = scenario_edits.EDITS.slot("", tab)
        assert again is held and again.epoch == epoch and again.unsaved
    finally:
        _save_scope(PAGE_CALCULATION, TAB_UNIT_CAPACITY, original)
    assert _unit_processes(host, draft, tab) == before
    _discard(host, tab)
