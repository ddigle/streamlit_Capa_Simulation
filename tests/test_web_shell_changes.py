# Purpose: 새 서버 「이 탭의 변경」 창구가 지금 앱 변경 칩 · 화면 탭 점과 같은 글 · 차례를 짓는지 지킨다.

"""새 서버 변경 목록(`api.shell_changes`).

- 같은 재료면 판 줄(`change_summary.session_changes`)과 탭 점(`page_tabs.page_unsaved_marks`)이 지금 앱과
  같다 — 지금 앱 함수가 읽는 세션 판정 함수를 대역으로 바꿔 같은 재료를 먹이고 견준다.
- 창구는 사람 · 탭이 쥔 서버 편집본이 없으면 빈 목록이고, 브라우저가 실은 값(적어 둔 답변 · UPEH
  가정)만으로도 줄을 세운다.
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

    pages = {
        f"{page.screen}.py": PageEdits(page.title, (), page.staged, page.drafts)
        for page in facts.pages
    }
    # 번호를 모르는 편집본(0)은 지금 앱의 「활성 시나리오 라벨 없음」 과 같다 — 번호 꼬리가 없다.
    label = (
        SimpleNamespace(revision_no=facts.scenario_revision) if facts.scenario_revision else None
    )
    remembered = None if facts.equipment_label is None else dict(facts.equipment_label)
    session = {}
    if facts.upeh_percent is not None:
        session[change_summary.UPEH_ASSUMPTION_PERCENT_KEY] = facts.upeh_percent
    for module in (change_summary, page_tabs):
        monkeypatch.setattr(module, "pending_edit_pages", lambda _page: pages)
        monkeypatch.setattr(module, "has_unsaved_equipment_edits", lambda: facts.equipment_unsaved)
        monkeypatch.setattr(
            module, "pending_fab_layout", lambda: object() if facts.fab_pending else None
        )
        monkeypatch.setattr(module, "manual_downtime_draft_pending", lambda: False)
        monkeypatch.setattr(module, "past_data_has_pending", lambda: False)
        monkeypatch.setattr(module, "list_has_edits", lambda: False)
        monkeypatch.setattr(module, "kept_reply_count", lambda: facts.kept)
        monkeypatch.setattr(module, "floor_state_draft_pending", lambda: False)
        monkeypatch.setattr(module, "editor_has_edits", lambda: False)
        monkeypatch.setattr(module, "small_editor_edits", lambda: [])
    monkeypatch.setattr(
        change_summary, "has_unsaved_scenario_changes", lambda: facts.scenario_revision is not None
    )
    monkeypatch.setattr(change_summary, "active_scenario_label", lambda: label)
    monkeypatch.setattr(change_summary, "remembered_equipment_label", lambda: remembered)
    monkeypatch.setattr(change_summary, "st", SimpleNamespace(session_state=session))


CASES = {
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
    "unknown_revision": {"scenario_revision": 0, "upeh_percent": 120.0},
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
    current_marks = {by_path[path]: note for path, note in page_tabs.page_unsaved_marks("home.py").items()}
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

    response = http(app, "GET", "/api/v1/shell/changes?kept=3&upeh=110")
    data = json.loads(response.body)["data"]
    assert [item["text"] for item in data["items"]] == ["적어 둔 답변 3건", "UPEH 가정 110%"]
    assert data["marks"] == {"voc": "적어 둔 답변 3건"}
    assert data["leave"] is True
    assert data["items"][0]["href"] == shell_manifest.screens_by_id()["voc"]["href"]


def test_bad_browser_numbers_are_ignored(app: Any) -> None:
    response = http(app, "GET", "/api/v1/shell/changes?kept=abc&upeh=")
    assert json.loads(response.body)["data"]["items"] == []
