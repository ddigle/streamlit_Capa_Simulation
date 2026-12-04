# Purpose: 「이 탭의 변경」 창구가 지금 앱 변경 칩 · 탭 점과 같은 글 · 차례를 짓는지 지킨다.

"""새 서버 변경 목록(`api.shell_changes`).

- 같은 재료면 판 줄(`change_summary.session_changes`)과 탭 점(`page_tabs.page_unsaved_marks`)이 지금
  앱과 같다 — 지금 앱 함수가 읽는 세션 판정 함수를 대역으로 바꿔 같은 재료를 먹이고 견준다.
- 창구는 사람 · 탭이 쥔 서버 편집본이 없으면 빈 목록이고, 브라우저가 실은 값(적어 둔 답변 · UPEH
  가정 · Past Data 대기 · 목록 고침)만으로도 줄을 세운다.
- 가용설비 Preference 입력 비가동 초안은 칸을 고친 뒤에만 줄 · 점이 선다(열기만 한 초안은 아님).
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation.api import shell_changes, shell_manifest
from capa_simulation.api.host import create_host
from capa_simulation.navigation import runtime_specs


def _hrefs_by_path() -> dict[str, str]:
    return {spec.path: spec.href for spec in runtime_specs()}


def _facts(**overrides: Any) -> shell_changes.Facts:
    screens = shell_manifest.screens_by_id()
    base: dict[str, Any] = {
        "titles": {key: str(item["title"]) for key, item in screens.items()},
        "hrefs": {key: str(item["href"]) for key, item in screens.items()},
    }
    base.update(overrides)
    return shell_changes.Facts(**base)


PLAN = shell_changes.PageDrafts(
    "load_conversion",
    "생산 계획",
    drafts=("생산 계획 · PKG PLAN", "생산 계획 · 수율"),
    staged=("생산 계획 · PKG PLAN 붙여넣기",),
)
REFERENCE = shell_changes.PageDrafts("reference_data", "기준 정보", drafts=("기준 정보 · UPEH",))
EQUIPMENT_LABEL = {"scenario_name": "셋업 가속안 시나리오 이름이 긴 것", "revision_no": 4}


def _patch_current(monkeypatch: pytest.MonkeyPatch, facts: shell_changes.Facts) -> None:
    """지금 앱 두 함수가 읽는 세션 판정을 같은 재료로 바꾼다."""
    from capa_simulation.components import change_summary, page_tabs
    from capa_simulation.components.scenario_edit_bar import PageEdits
    from capa_simulation.upeh_assumption_state import UPEH_ASSUMPTION_PERCENT_KEY

    pages = {
        f"{page.screen}.py": PageEdits(page.title, (), page.staged, page.drafts)
        for page in facts.pages
    }
    # 번호를 모르는 편집본(0)은 지금 앱의 「활성 시나리오 라벨 없음」 과 같다 — 번호 꼬리가 없다.
    label = (
        SimpleNamespace(revision_no=facts.scenario_revision) if facts.scenario_revision else None
    )
    remembered = None if facts.equipment_label is None else dict(facts.equipment_label)
    session: dict[str, Any] = {}
    if facts.upeh_percent is not None:
        session[UPEH_ASSUMPTION_PERCENT_KEY] = facts.upeh_percent
    for module in (change_summary, page_tabs):
        monkeypatch.setattr(module, "pending_edit_pages", lambda _page: pages)
        monkeypatch.setattr(module, "has_unsaved_equipment_edits", lambda: facts.equipment_unsaved)
        monkeypatch.setattr(
            module, "pending_fab_layout", lambda: object() if facts.fab_pending else None
        )
        monkeypatch.setattr(module, "manual_downtime_draft_pending", lambda: facts.manual_downtime)
        monkeypatch.setattr(module, "past_data_has_pending", lambda: facts.past_data)
        monkeypatch.setattr(module, "list_has_edits", lambda: facts.list_edits)
        monkeypatch.setattr(module, "kept_reply_count", lambda: facts.kept)
        monkeypatch.setattr(module, "floor_state_draft_pending", lambda: facts.floor_draft)
        monkeypatch.setattr(module, "editor_has_edits", lambda: False)
        monkeypatch.setattr(module, "small_editor_edits", lambda: [])
    monkeypatch.setattr(
        change_summary, "has_unsaved_scenario_changes", lambda: facts.scenario_revision is not None
    )
    monkeypatch.setattr(change_summary, "active_scenario_label", lambda: label)
    monkeypatch.setattr(change_summary, "remembered_equipment_label", lambda: remembered)
    monkeypatch.setattr(change_summary, "st", SimpleNamespace(session_state=session))


CASES: dict[str, dict[str, Any]] = {
    "empty": {},
    "voc": {"kept": 1203},
    "everything": {
        "scenario_revision": 7,
        "equipment_unsaved": True,
        "fab_pending": True,
        "pages": (REFERENCE, PLAN),
        "kept": 2,
        "equipment_label": EQUIPMENT_LABEL,
        "upeh_percent": 92.5,
    },
    "fab_only": {"fab_pending": True, "upeh_percent": 100.0},
    "floor_draft": {"floor_draft": True},
    "floor_draft_with_fab_and_voc": {"fab_pending": True, "floor_draft": True, "kept": 1},
    "unknown_revision": {"scenario_revision": 0, "upeh_percent": 120.0},
    "manual_downtime": {"manual_downtime": True},
    "past_data_and_list": {"past_data": True, "list_edits": True, "upeh_percent": 95.0},
    "all_keep_lines": {
        "scenario_revision": 3,
        "equipment_unsaved": True,
        "fab_pending": True,
        "floor_draft": True,
        "manual_downtime": True,
        "pages": (REFERENCE, PLAN),
        "past_data": True,
        "list_edits": True,
        "kept": 4,
        "equipment_label": EQUIPMENT_LABEL,
    },
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_items_and_marks_match_the_current_chip_and_tab_strip(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    from capa_simulation.components import change_summary, page_tabs

    facts = _facts(**CASES[case])
    _patch_current(monkeypatch, facts)
    hrefs = _hrefs_by_path()
    current = change_summary.session_changes("home.py", hrefs=hrefs)
    built = shell_changes.change_items(facts)
    assert [dict(item) for item in current] == built

    by_path = {spec.path: Path(spec.path).stem for spec in runtime_specs()}
    current_marks = {
        by_path[path]: note for path, note in page_tabs.page_unsaved_marks("home.py").items()
    }
    assert current_marks == shell_changes.tab_marks(facts)
    assert shell_changes.payload(facts)["leave"] is any(
        item["group"] != "assume" for item in current
    )


@pytest.fixture
def app(tmp_path: Path) -> Any:
    return create_host(tmp_path)


def test_the_route_lists_browser_facts_without_server_drafts(app: Any) -> None:
    response = http(app, "GET", "/api/v1/shell/changes")
    assert response.status == 200
    assert json.loads(response.body)["data"] == {"items": [], "marks": {}, "leave": False}

    response = http(app, "GET", "/api/v1/shell/changes?floor=1")
    data = json.loads(response.body)["data"]
    assert [item["text"] for item in data["items"]] == ["층 사용 편집 저장 안 함"]
    assert data["marks"] == {"space_status": "저장하지 않은 층 사용 편집"}
    assert data["leave"] is True

    response = http(app, "GET", "/api/v1/shell/changes?kept=3&upeh=110")
    data = json.loads(response.body)["data"]
    assert [item["text"] for item in data["items"]] == ["적어 둔 답변 3건", "UPEH 가정 110%"]
    assert data["marks"] == {"voc": "적어 둔 답변 3건"}
    assert data["leave"] is True
    assert data["items"][0]["href"] == shell_manifest.screens_by_id()["voc"]["href"]


def test_past_data_and_list_edits_are_browser_flags(app: Any) -> None:
    response = http(app, "GET", "/api/v1/shell/changes?past=1&list=1")
    data = json.loads(response.body)["data"]
    assert [(item["page"], item["text"], item["tab"]) for item in data["items"]] == [
        ("HOME", "Past Data 저장 안 함", ""),
        ("시나리오 관리", "목록 편집 저장 안 함", "Capa 시나리오"),
    ]
    assert data["marks"] == {
        "home": "저장하지 않은 Past Data",
        "scenario_management": "저장하지 않은 목록 편집",
    }
    assert data["leave"] is True


@pytest.fixture
def manual_app(tmp_path: Path) -> Any:
    """가용설비 창구 · 편집 표 바닥 · 변경 목록을 한 앱에(합성 데모 fleet 저장본 — 가용설비 창구
    시험과 같은 꼴)."""
    from datetime import date

    from starlette.applications import Starlette
    from starlette.middleware import Middleware
    from starlette.routing import Mount
    from test_web_space_editor import _saved_fleet

    from capa_simulation import settings
    from capa_simulation.api import app as api_app
    from capa_simulation.api import available_equipment_view as view
    from capa_simulation.api import grid_drafts
    from capa_simulation.api.identity_gate import RequestIdentityGate
    from capa_simulation.persistence.equipment_cache import (
        clear_equipment_repository,
        clear_manual_downtime_cache,
    )
    from capa_simulation.services.equipment_samples import sample_equipment_master

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"])
    _saved_fleet(tmp_path / "equipment.duckdb", sample_equipment_master(anchor_date=date.today()))
    api_app.remember_data_dir(tmp_path)
    clear_manual_downtime_cache()
    grid_drafts.BOOK.clear()
    routes = [*view.ROUTES, *grid_drafts.routes(), *shell_changes.ROUTES]
    yield Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"] = before
    clear_equipment_repository()
    clear_manual_downtime_cache()
    grid_drafts.BOOK.clear()


def _changes(app: Any, tab: str) -> dict[str, Any]:
    response = http(app, "GET", "/api/v1/shell/changes", headers={"x-capa-tab": tab})
    assert response.status == 200
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


def test_a_manual_downtime_draft_lines_up_only_after_a_cell_edit(manual_app: Any) -> None:
    from test_web_available_equipment import _open_manual, _write

    draft = _open_manual(manual_app)
    # 열기만 한 초안은 세지 않는다(지금 manual_downtime_draft_pending — 칸 수 0).
    assert _changes(manual_app, "tabA") == {"items": [], "marks": {}, "leave": False}
    key, month = draft["shell"]["keys"][0], draft["shell"]["valueCols"][0]
    _write(manual_app, draft, key, month, 1.5)
    data = _changes(manual_app, "tabA")
    assert [(item["page"], item["text"], item["top"], item["tab"]) for item in data["items"]] == [
        ("가용설비 현황", "입력 비가동 저장 안 함", "입력 비가동 미저장", "Preference")
    ]
    assert (
        data["items"][0]["href"]
        == shell_manifest.screens_by_id()["available_equipment_status"]["href"]
    )
    assert data["marks"] == {"available_equipment_status": "저장하지 않은 입력 비가동"}
    assert data["leave"] is True
    # 다른 브라우저 탭은 그 탭의 초안이 아니다.
    assert _changes(manual_app, "tabB")["items"] == []


def test_bad_browser_numbers_are_ignored(app: Any) -> None:
    response = http(app, "GET", "/api/v1/shell/changes?kept=abc&upeh=")
    assert json.loads(response.body)["data"]["items"] == []


@pytest.fixture(scope="module")
def plan_host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(생산 계획 창구 시험과 같은
    꼴)."""
    from capa_simulation import settings
    from capa_simulation.api import calc_entry, production_plan
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("changesdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    production_plan.clear()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    production_plan.clear()
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def test_a_staged_paste_in_the_plan_workspace_marks_only_that_tab(plan_host: Any) -> None:
    """서버 생산 계획 편집본에 붙여넣기 대기가 서면 그 탭의 변경 목록에 탭 점 · 판 줄이 선다 — 다른
    탭은 빈 목록이다(편집본 열쇠는 사람 · 탭)."""
    tab = "changestab"
    headers = {"content-type": "application/json", "x-capa-tab": tab}

    def post(target: str, body: dict[str, Any]) -> Any:
        response = http(
            plan_host, "POST", target, body=json.dumps(body).encode("utf-8"), headers=headers
        )
        return json.loads(response.body)

    ws = post("/api/v1/plan/workspaces", {})["data"]
    base = f"/api/v1/plan/workspaces/{ws['ws']}"
    template = http(plan_host, "GET", f"{base}/paste/pkg/template.csv", headers={"x-capa-tab": tab})
    text = template.body.decode("utf-8-sig").replace(",", "\t")
    staged = post(f"{base}/paste/pkg", {"text": text, "expected_epoch": 0})
    assert staged["data"]["ws"]["staged"], staged

    mine = http(plan_host, "GET", "/api/v1/shell/changes", headers={"x-capa-tab": tab})
    data = json.loads(mine.body)["data"]
    assert data["marks"] == {"load_conversion": "적용 전 편집: 생산 계획 · PKG PLAN 붙여넣기"}
    assert [(item["page"], item["text"], item["top"]) for item in data["items"]] == [
        ("생산 계획", "올린 붙여넣기 적용 대기", "붙여넣기 대기")
    ]
    assert data["leave"] is True
    other = http(plan_host, "GET", "/api/v1/shell/changes", headers={"x-capa-tab": "othertab"})
    assert json.loads(other.body)["data"] == {"items": [], "marks": {}, "leave": False}
