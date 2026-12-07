# Purpose: 적용 기록 · 적용 되돌리기 장부가 시나리오 편집본이 끝나는 길(FORGET_HOOKS)에서 함께 걷히는지 지킨다.
"""grid-09 · grid-17 — 「적용 기록 · 적용 되돌리기」 장부(`grid_drafts._APPLIED`)는 편집본 번호마다
적용 전 표를 든다. 편집본이 끝나는 길(버리기 · 「변경을 버리고 불러오기」 · 복제 · 다른 화면 저장 ·
discard 로 다시 열기 · 탭 하루 수명 정리 — 모두 `scenario_edits.FORGET_HOOKS`)에서 함께 걷혀야 끝난
편집본의 기록이 서버가 사는 동안 쌓이지 않는다. 살아 있는 편집본의 기록 · 다른 편집본의 기록은 그대로."""

from __future__ import annotations

from typing import Any

from test_web_grid_apply_undo import _cells, _post, _write, host  # noqa: F401

from capa_simulation.api import draft_life, grid_drafts, scenario_edits


def _apply_once(app: Any, tab: str) -> str:
    """새 탭의 생산 계획 편집본에서 PKG PLAN 칸 셋을 고쳐 적용하고 편집본 번호를 돌려준다."""
    status, body = _post(app, "/api/v1/plan/workspaces", {}, tab)
    assert status == 200, body
    ws = body["data"]
    base = f"/api/v1/plan/workspaces/{ws['ws']}"
    status, body = _post(app, f"{base}/grids/pkg", {}, tab)
    assert status == 200, body
    grid = body["data"]["grid"]
    rev = _write(app, grid, _cells(grid["shell"], 3), tab)
    status, body = _post(
        app,
        f"{base}/grids/pkg/apply",
        {"draft_id": grid["draft_id"], "expected_rev": rev, "expected_epoch": ws["epoch"]},
        tab,
    )
    assert status == 200, body
    edit_id: str = ws["ws"]
    return edit_id


def _held(edit_id: str) -> list[tuple[str, str]]:
    return [key for key in grid_drafts._APPLIED if key[0] == edit_id]


def test_dropping_the_edit_forgets_its_apply_records_only(host: Any) -> None:  # noqa: F811
    mine = _apply_once(host, "forget-tab-a")
    other = _apply_once(host, "forget-tab-b")
    assert _held(mine), "적용 기록이 서야 한다"
    assert _held(other)
    # 살아 있는 동안은 그대로(적용 되돌리기 몫).
    assert scenario_edits.EDITS.get(mine, user="") is not None
    assert scenario_edits.EDITS.drop(mine, user="")
    assert _held(mine) == []
    # 다른 탭 편집본의 기록은 남는다.
    assert _held(other)
    assert scenario_edits.EDITS.drop(other, user="")
    assert _held(other) == []


def test_the_tab_lifetime_cleanup_forgets_the_apply_records(host: Any) -> None:  # noqa: F811
    edit_id = _apply_once(host, "forget-tab-ttl")
    assert _held(edit_id)
    draft_life.drop_tab("", "forget-tab-ttl")
    assert scenario_edits.EDITS.get(edit_id, user="") is None
    assert _held(edit_id) == []
