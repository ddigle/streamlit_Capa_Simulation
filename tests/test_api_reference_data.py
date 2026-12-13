# Purpose: 기준 정보 새 서버 창구 동작과 지금 화면 글 · 규칙 맞댐 · 저장 뒤 같은 값 읽기를 지킨다.

"""기준 정보 창구(`api.reference_data`) — 지금 화면(`app_pages/reference_data.py`)과 같은 규칙인가.

- 글 · 표 규칙은 화면 파일을 들이지 않고 옮겨 두었으므로 화면 파일 AST 의 상수와 맞댄다.
- 창구는 빈 DB 로 시작해 첫 계산 요청이 내장 시드를 공식버전으로 세운다(바닥 편집 표 시험과 같다).
- 적용한 편집본을 지금 앱 저장소 함수(`save_revision`)로 새 리비전에 적으면 지금 앱 읽기 길
  (`load_scenario_snapshot_for_activation`)과 새 서버 화면 값이 같은 값을 읽는다.
"""

from __future__ import annotations

import ast
import csv
import io
import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount

from capa_simulation import settings
from capa_simulation.api import calc_entry, grid_drafts, reference_data, scenario_edits
from capa_simulation.api.identity_gate import RequestIdentityGate

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "reference_data.py"


def _page_constants() -> dict[str, Any]:
    """화면 파일의 맨 위 상수(글 · 튜플 · 사전 리터럴)."""
    tree = ast.parse(PAGE.read_text(encoding="utf-8"))
    found: dict[str, Any] = {}
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and node.value is not None:
                    try:
                        found[target.id] = ast.literal_eval(node.value)
                    except ValueError:
                        continue
    return found


def test_texts_match_the_current_page() -> None:
    page = _page_constants()
    for name in (
        "REMOVED_DROPS",
        "REMOVED_RATIO",
        "REMOVED_UNUSED",
        "REMOVED_EQUIPMENT",
        "RATIO_EMPTY_TEXT",
        "RATIO_EMPTY_HELP",
        "STEP_EMPTY_TEXT",
        "STEP_EMPTY_HELP",
        "STEP_DROP_HELP",
        "EDITOR_VALUE_HELP",
        "STEP_ROUTE_EDIT_TABLES",
        "STEP_SUMMARY_NUMBER_COLUMNS",
    ):
        assert getattr(reference_data, name) == page[name], name


def test_table_rules_match_the_current_page() -> None:
    page = _page_constants()
    rules = reference_data.rules()
    for table, (category, value_column, editor_key) in {
        row[0]: (row[1], row[2], row[3]) for row in page["EQUIPMENT_EDITORS"]
    }.items():
        rule = rules[table]
        assert (rule.category, rule.value_column, rule.editor_key) == (
            category,
            value_column,
            editor_key,
        )
        assert rule.kind == "equipment"
    assert rules["RQ_RUN_RATE"].dimensions == tuple(page["RUN_RATE_DIMENSIONS"])
    assert rules["RQ_VITAL"].dimensions == tuple(page["VITAL_DIMENSIONS"])
    assert rules["RQ_RUN_DAY"].dimensions == tuple(page["RUN_DAY_DIMENSIONS"])
    assert rules["RQ_LOT_RATIO"].dimensions == tuple(page["RATIO_DIMENSIONS"])
    assert {rules[name].kind for name in page["RATIO_TABLES"]} == {"ratio"}
    for name, editor in (
        ("RQ_UPEH", page["EDITOR_UPEH"]),
        ("RQ_RUN_RATE", page["EDITOR_RUN_RATE"]),
        ("RQ_VITAL", page["EDITOR_VITAL"]),
        ("RQ_RUN_DAY", page["EDITOR_RUN_DAY"]),
        ("RQ_LOT_RATIO", page["EDITOR_LOT_RATIO"]),
        ("RQ_WF_RATIO", page["EDITOR_WF_RATIO"]),
    ):
        assert rules[name].editor_key == editor


def test_formats_and_caps_match_the_grid_adapter() -> None:
    from capa_simulation.components import reference_grid

    assert dict(reference_data.GRID_FORMATS) == dict(reference_grid.GRID_FORMATS)
    assert (reference_data.CAP_CELLS, reference_data.CAP_BYTES, reference_data.CAP_ROWS) == (
        reference_grid.CAP_CELLS,
        reference_grid.CAP_BYTES,
        reference_grid.CAP_ROWS,
    )


@pytest.fixture(scope="module")
def app(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.api.host import use_data_dir
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("refdb")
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


def _call(app: Any, method: str, path: str, body: Any = None, tab: str = "tabA") -> tuple[int, Any]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    try:
        return response.status, json.loads(response.body)
    except ValueError:
        return response.status, response.body


def _write(gen: str, seq: int, row: str, col: str, value: Any) -> dict[str, Any]:
    return {
        "seq": seq,
        "at": seq,
        "gen": gen,
        "op": "write",
        "rows": [row],
        "cols": [col],
        "values": [[value]],
    }


def test_views_carry_the_grid_body_and_scope_for_every_kind(app: Any) -> None:
    for dataset in ("RQ_UPEH", "RQ_EQP_OWN", "RQ_RUN_RATE", "RQ_LOT_RATIO", "STEP"):
        status, body = _call(app, "GET", f"/views/reference-data/{dataset}")
        assert status == 200, body
        blocks = body["data"]["blocks"]
        assert blocks["reference_data/title"] == {"items": ["기준 정보"]}
        assert [name for name, _label in blocks["reference_data/kinds"]["items"]][-1] == "STEP"
        if dataset == "STEP":
            assert "reference_data/steps.summary" in blocks
            assert [row["slug"] for row in blocks["reference_data/conditions"]["rows"]] == [
                "scenario",
                "period",
            ]
            continue
        grid = blocks[f"reference_data/{dataset}.grid"]
        assert grid["table"] == dataset and grid["rows"] > 0
        assert blocks[f"reference_data/{dataset}.scope"]["items"][0].startswith("편집 범위 ")
        process = blocks["reference_data/conditions"]["rows"][-1]
        assert process["slug"] == "process" and process["value"].startswith("전체 ")
        table = body["data"]["table"]
        assert table["name"] == dataset and table["texts"]["apply"] == "변경사항 적용"
        # 표 조건 카드 거름 걷기 — 새 화면 낱말(보드 MB-RESET ① 나, 지금 앱은 「필터 초기화」).
        assert table["texts"]["cardReset"] == "필터 지우기"


@pytest.mark.parametrize(
    ("dataset", "target", "name"),
    [
        (
            "RQ_UPEH",
            "capa_simulation.services.capacity_reference_editor",
            "build_reference_edit_table",
        ),
        ("STEP", "capa_simulation.services.route_step_editor", "route_step_tables"),
    ],
)
def test_a_table_that_cannot_be_built_stops_like_the_current_page(
    app: Any, monkeypatch: pytest.MonkeyPatch, dataset: str, target: str, name: str
) -> None:
    """편집표 · STEP 표를 세우지 못하면 500 이 아니라 지금 화면처럼 ST-20 멈춤(`_template_or_stop` ·
    앞머리 `try`) — 마크 한 칸 · 알림 하나 · 조회 조건은 적용 기간까지(「공정」 칸 없음)."""
    import importlib

    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT, data_error_note
    from capa_simulation.page_bootstrap import bootstrap_error_message

    problem = ValueError("RQ_UPEH의 월별 연결 키가 중복되었습니다: [{'공정': 'DEMO'}]")

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise problem

    monkeypatch.setattr(importlib.import_module(target), name, broken)
    reference_data._TEMPLATES.clear()
    try:
        status, body = _call(app, "GET", f"/views/reference-data/{dataset}")
    finally:
        reference_data._TEMPLATES.clear()
    assert status == 200, body
    blocks = body["data"]["blocks"]
    message = bootstrap_error_message(problem)
    assert blocks["reference_data/error"] == {
        "code": "ST-20",
        "message": message,
        "mark": MARK_LABEL,
        "next": MARK_NEXT,
        "line": None,
    }
    expected = dict(data_error_note(message, code="ST-20"))
    note = blocks["reference_data/alerts"]["items"][0]
    assert len(blocks["reference_data/alerts"]["items"]) == 1
    assert {key: note[key] for key in expected} == json.loads(json.dumps(expected))
    assert [row["slug"] for row in blocks["reference_data/conditions"]["rows"]] == [
        "scenario",
        "period",
    ]
    assert not [key for key in blocks if key.endswith((".grid", ".scope", "steps.summary"))]
    assert body["data"]["table"] is None


def test_the_process_field_names_the_first_picked_process(app: Any) -> None:
    status, body = _call(app, "GET", "/views/reference-data/RQ_RUN_DAY")
    options = body["data"]["table"]["process"]
    picked = [str(options[1]["value"]), str(options[0]["value"])]
    query = "&".join(f"process={value}" for value in picked)
    status, body = _call(app, "GET", f"/views/reference-data/RQ_RUN_DAY?{query}")
    row = body["data"]["blocks"]["reference_data/conditions"]["rows"][-1]
    assert status == 200 and row["value"] == f"{options[0]['text']} 외 1개", row
    assert row["accent"] is True and row["status"] is None, "이 화면이 보낸 값은 출처를 달지 않는다"
    status, body = _call(app, "GET", f"/views/reference-data/RQ_RUN_DAY?{query}&origin=HOME")
    row = body["data"]["blocks"]["reference_data/conditions"]["rows"][-1]
    assert row["status"]["text"] == "HOME 에서"


def test_a_cell_edit_applies_to_the_server_edit_copy_not_the_revision(app: Any) -> None:
    status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE"})
    assert status == 200, body
    state = body["data"]
    shell = state["shell"]
    assert [col["name"] for col in shell["keyCols"]] == ["공정", "양산"]
    revision = state["revision_id"]
    op = _write(state["gen"], 1, shell["keys"][0], shell["valueCols"][0], 0.5)
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [op]},
    )
    assert status == 200 and body["data"]["counts"]["cells"] == 1
    status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
    )
    assert status == 200, body
    applied = body["data"]
    assert applied["applied_now"] is True and applied["counts"]["cells"] == 0
    assert applied["shell"]["values"][0][0] == 0.5
    assert applied["notes"][0]["code"] == "FL-01"
    assert applied["notes"][0]["full"].startswith("효율 편집값을 활성 시나리오에 적용했습니다.")
    edit = scenario_edits.EDITS.get(applied["edit_id"], user="")
    assert edit is not None and edit.changed == {"RQ_RUN_RATE"}
    assert not applied["content_token"].startswith("pristine-")
    # 리비전 자체는 그대로다 — 계산 대상 draft:<번호> 가 그 편집본이다.
    opened = calc_entry.open_source(
        reference_data._database(), calc_entry.parse_source(f"draft:{edit.edit_id}")
    )
    assert opened.revision_id == revision and opened.content_token == edit.content_token
    pristine = calc_entry.open_source(
        reference_data._database(), calc_entry.SourceRef("revision", revision)
    )
    assert pristine.content_token.startswith("pristine-")
    # 고친 칸이 없는 「적용」 은 아무것도 하지 않는다(알림도 없음).
    status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": applied["rev"]},
    )
    assert status == 200 and body["data"]["applied_now"] is False and "notes" not in body["data"]


def test_bad_cells_stop_the_apply_with_the_places(app: Any) -> None:
    status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_RUN_DAY"})
    state = body["data"]
    shell = state["shell"]
    op = _write(state["gen"], 1, shell["keys"][0], shell["valueCols"][0], "1.5")
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [op]},
    )
    assert body["data"]["counts"]["errors"] == 1
    status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
    )
    assert status == 409 and body["error"] == "bad_cells"
    assert body["message"].startswith("고칠 칸 1개 — 빨간 칸을 고치거나 비우세요: ")
    assert body["message"].endswith(shell["valueCols"][0])


def test_paste_round_trips_the_template_csv(app: Any) -> None:
    status, raw = _call(app, "GET", "/reference-data/template/RQ_EQP_OWN.csv")
    assert status == 200 and isinstance(raw, bytes)
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert rows[0][0] == "공정"
    rows[1][1] = "7"
    text = "\n".join("\t".join(row) for row in rows)
    status, body = _call(app, "POST", "/reference-data/paste/RQ_EQP_OWN", {"text": text})
    assert status == 200, body
    assert body["data"]["notes"][0]["full"].startswith("보유대수 붙여넣기 데이터를 활성 시나리오에")
    status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_EQP_OWN"})
    assert body["data"]["shell"]["values"][0][0] == 7
    status, body = _call(app, "POST", "/reference-data/paste/RQ_EQP_OWN", {"text": "  "})
    assert status == 422 and body["message"] == reference_data.PASTE_EMPTY
    # 탭 머리 없는 내려받기(`<a download>`)도 편집본 번호로 적용한 편집본의 양식을 받는다.
    _status, view = _call(app, "GET", "/views/reference-data/RQ_EQP_OWN")
    edit_id = view["data"]["edit"]["edit_id"]
    plain = http(app, "GET", f"/api/v1/reference-data/template/RQ_EQP_OWN.csv?edit={edit_id}")
    again = list(csv.reader(io.StringIO(plain.body.decode("utf-8-sig"))))
    assert plain.status == 200 and float(again[1][1]) == 7
    blind = http(app, "GET", "/api/v1/reference-data/template/RQ_EQP_OWN.csv")
    assert float(list(csv.reader(io.StringIO(blind.body.decode("utf-8-sig"))))[1][1]) != 7, (
        "번호도 탭 머리도 없으면 다른 (편집 없는) 편집본이다"
    )
    # 열이 다른 붙여넣기 — 거부 글이 가리키는 단추 · 양식 이름은 새 화면 이름이다(낱말 N-7 —
    # 「CSV 양식 내려받기」 · 「내려받은 양식」, 지금 앱 글은 「다운로드」 그대로).
    status, body = _call(app, "POST", "/reference-data/paste/RQ_EQP_OWN", {"text": "a\tb\n1\t2"})
    assert status == 422 and body["error"] == "bad_paste"
    refused = body["message"]
    assert "「CSV 양식 내려받기」로" in refused and "내려받은 양식과 다릅니다" in refused
    assert "다운로드" not in refused


def test_step_clone_changes_upeh_and_drops_its_draft(app: Any) -> None:
    status, body = _call(app, "GET", "/views/reference-data/STEP")
    routes = body["data"]["blocks"]["reference_data/steps.routes"]["items"]
    status, opened = _call(app, "POST", "/reference-data/grids", {"table": "RQ_UPEH"})
    before = opened["data"]["shell"]["rows"]
    status, body = _call(
        app,
        "POST",
        "/reference-data/steps",
        {"action": "clone", "route_id": routes[0]["id"], "new_mcp": "9Z", "new_step": "S999"},
    )
    assert status == 200, body
    assert body["data"]["notes"][0]["full"].startswith("STEP을 추가했습니다. 적용월 ")
    status, again = _call(app, "POST", "/reference-data/grids", {"table": "RQ_UPEH"})
    assert again["data"]["draft_id"] != opened["data"]["draft_id"]
    assert again["data"]["shell"]["rows"] > before
    status, body = _call(
        app, "POST", "/reference-data/steps", {"action": "delete", "route_id": routes[0]["id"]}
    )
    assert status == 422 and body["message"] == reference_data.STEP_TEXTS["needConfirm"]


def test_a_saved_edit_copy_reads_the_same_in_the_current_app(app: Any) -> None:
    """적용한 편집본을 지금 앱 저장소 함수로 새 리비전에 적으면 두 앱이 같은 값을 읽는다."""
    from capa_simulation.components.scenario_management import revision_tables_for_save
    from capa_simulation.persistence.cache import (
        get_scenario_repository,
        load_scenario_snapshot_for_activation,
    )
    from capa_simulation.scenario_preset_state import capture_scenario_preset

    status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_VITAL"})
    state = body["data"]
    shell = state["shell"]
    op = _write(state["gen"], 1, shell["keys"][0], shell["valueCols"][0], 0.37)
    _status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{state['draft_id']}/ops",
        {"mount": "m1", "known_rev": state["rev"], "ops": [op]},
    )
    _status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{state['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
    )
    edit = scenario_edits.EDITS.get(body["data"]["edit_id"], user="")
    assert edit is not None
    database = reference_data._database()
    tables = revision_tables_for_save(edit.active, dict(edit.base.reference_tables))  # type: ignore[arg-type]
    preset = capture_scenario_preset({**edit.base.reference_tables, "RQ_REQB": tables["RQ_REQB"]})
    saved = get_scenario_repository(database).save_revision(
        edit.base.scenario_id,
        tables,
        preset,
        revision_name="시험 저장",
        parent_revision_id=edit.base.revision_id,
    )
    snapshot = load_scenario_snapshot_for_activation(database, saved.revision.revision_id)
    month = int(shell["valueCols"][0])
    process, mass = shell["keys"][0].split("\x1f")[:2]
    frame = snapshot.tables["RQ_VITAL"]
    hit = frame[
        (frame["공정"].astype(str) == process)
        & (frame["양산구분"].astype(str) == mass)
        & (frame["생산계획년월"].astype(int) == month)
    ]
    assert hit["편중률"].astype(float).round(6).tolist() == [0.37]
    # 저장소 함수로 바로 썼으므로 이 탭의 편집본은 옛 리비전에 남아 있다 — 다른 리비전을 열기 전에
    # 「변경을 버리고 불러오기」 처럼 버린다(편집본은 탭마다 하나).
    assert scenario_edits.EDITS.drop(edit.edit_id, user="") is True
    status, body = _call(
        app, "GET", f"/views/reference-data/RQ_VITAL?source=revision:{saved.revision.revision_id}"
    )
    assert status == 200
    status, body = _call(
        app,
        "POST",
        "/reference-data/grids",
        {"table": "RQ_VITAL", "source": f"revision:{saved.revision.revision_id}"},
    )
    assert body["data"]["shell"]["values"][0][0] == 0.37


def test_applying_one_table_keeps_another_tables_draft_and_a_rule_refusal_keeps_its_own(
    app: Any,
) -> None:
    """한 표의 적용은 다른 표의 적용하지 않은 편집을 버리지 않고, 업무 규칙 거부는 문장으로 막고
    초안을 남긴다(일수 칸을 비우면 UPEH 경로가 쓰는 칸이라 막힌다)."""
    _status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_RUN_DAY"})
    day = body["data"]
    blank = {
        "seq": 1,
        "at": 1,
        "gen": day["gen"],
        "op": "clear",
        "rows": [day["shell"]["keys"][0]],
        "cols": [day["shell"]["valueCols"][0]],
    }
    _status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{day['draft_id']}/ops",
        {"mount": "m-day", "known_rev": day["rev"], "ops": [blank]},
    )
    day_rev = body["data"]["rev"]
    assert body["data"]["counts"]["cells"] == 1
    _status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE"})
    rate = body["data"]
    op = _write(rate["gen"], 1, rate["shell"]["keys"][0], rate["shell"]["valueCols"][0], 0.55)
    _status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{rate['draft_id']}/ops",
        {"mount": "m-rate", "known_rev": rate["rev"], "ops": [op]},
    )
    status, body = _call(
        app,
        "POST",
        f"/reference-data/grids/{rate['draft_id']}/apply",
        {"expected_rev": body["data"]["rev"]},
    )
    assert status == 200 and body["data"]["applied_now"] is True
    _status, body = _call(app, "GET", f"/grid-drafts/{day['draft_id']}")
    assert body["data"]["counts"]["cells"] == 1, "다른 표 초안은 남는다"
    status, body = _call(
        app, "POST", f"/reference-data/grids/{day['draft_id']}/apply", {"expected_rev": day_rev}
    )
    assert status == 409 and body["error"] == "refused" and "일수" in body["message"]
    _status, body = _call(app, "GET", f"/grid-drafts/{day['draft_id']}")
    assert body["data"]["counts"]["cells"] == 1, "거부된 초안은 남는다"


def _flip_run_rate_order(descending: bool) -> None:
    """공용 표시순서의 기준 정보 › 효율 범위를 공정 오름차순 · 내림차순 한 줄로 바꾼다(Admin
    직접 편집 저장 길 — 지금 `_render_direct_editor`)."""
    from capa_simulation.api import admin_area
    from capa_simulation.persistence.cache import load_global_display_order
    from capa_simulation.services.display_order_scopes import PAGE_REFERENCE, TAB_RUN_RATE

    database = reference_data._database()
    version = int(load_global_display_order(database).version)
    mode = "내림차순" if descending else "오름차순"
    answer = admin_area.save_display_order(
        database,
        {
            "expected_version": version,
            "page": PAGE_REFERENCE,
            "tab": TAB_RUN_RATE,
            "rows": [[1, "공정", mode, "", None, "Y"]],
        },
    )
    assert answer["saved"] is True, answer


def test_a_display_order_change_reorders_the_open_grid_and_keeps_its_draft_on_the_key(
    app: Any,
) -> None:
    """표시순서만 바뀐 뒤 다시 연 편집 표는 새 차례로 서고, 고친 칸은 같은 업무 키 줄에 남으며
    알리지 않는다 — 지금 화면은 다음 회차에 새 차례 양식을 그리고 초안(업무 키)을 그 위에
    얹는다(`test_editor_row_order_guard` 의 효율 · 설비대수 · 그리드 초안 줄). 화면 값 묶음은
    표시순서 지문을 실어 화면이 다시 열 때를 안다. 적용 뒤 다시 지은 양식도 지금 차례다."""
    tab = "tabOrder"
    _flip_run_rate_order(descending=False)
    status, body = _call(app, "GET", "/views/reference-data/RQ_RUN_RATE", tab=tab)
    assert status == 200, body
    digest_before = body["data"]["edit"]["order_digest"]
    _status, body = _call(app, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE"}, tab=tab)
    first = body["data"]
    keys_before = list(first["shell"]["keys"])
    assert len(keys_before) > 1
    edited = keys_before[0]
    op = _write(first["gen"], 1, edited, first["shell"]["valueCols"][0], 0.37)
    _status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{first['draft_id']}/ops",
        {"mount": "m-order", "known_rev": first["rev"], "ops": [op]},
        tab=tab,
    )
    assert body["data"]["counts"]["cells"] == 1
    try:
        _flip_run_rate_order(descending=True)
        status, body = _call(app, "GET", "/views/reference-data/RQ_RUN_RATE", tab=tab)
        assert body["data"]["edit"]["order_digest"] != digest_before
        status, body = _call(
            app, "POST", "/reference-data/grids", {"table": "RQ_RUN_RATE"}, tab=tab
        )
        assert status == 200, body
        again = body["data"]
        assert again["draft_id"] == first["draft_id"] and "notes" not in again
        keys_after = list(again["shell"]["keys"])
        assert keys_after != keys_before and sorted(keys_after) == sorted(keys_before)
        assert again["counts"]["cells"] == 1
        # 초안 칸은 새 차례의 줄 자리로 실린다 — 고친 업무 키 줄 그대로.
        assert again["draft"]["cells"] == [[keys_after.index(edited), 0, 0.37]]
        assert keys_after.index(edited) != 0
        status, body = _call(
            app,
            "POST",
            f"/reference-data/grids/{again['draft_id']}/apply",
            {"expected_rev": again["rev"]},
            tab=tab,
        )
        assert status == 200 and body["data"]["applied_now"] is True, body
        applied = body["data"]["shell"]
        # 적용 뒤 다시 지은 양식도 지금 표시순서 차례다(편집본을 연 때의 차례로 돌아가지 않는다).
        assert list(applied["keys"]) == keys_after
        row = list(applied["keys"]).index(edited)
        assert applied["values"][row][0] == 0.37
    finally:
        _flip_run_rate_order(descending=False)
