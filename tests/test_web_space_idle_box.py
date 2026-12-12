# Purpose: Space 저장 안 한 배치 상자가 쉬는 때가 지금 화면과 같은지 서버 창구로 본다.

"""새 서버 Space `/space/draft` 의 쉬는 상자 판정(11차 반박 B1 · D3).

지금 화면(`_render_unsaved_layout_panel`)은 상자를 세울지를 배치 쪽(호기 배치 · 이름 바꿈 · 층 값 ·
「호기 정보」 칸 · FAB 대기분)만 보고 정한다. 설비 마스터의 다른 편집 · 곁표(기존 보유대수 · 비가동
일정) 편집은 상자를 그릴 때 머리 줄 조각으로만 센다 — 그것만 남았으면 배치 편집 중 쉬는 머리 줄
「저장할 배치 변경 없음」 · 잠긴 「배치 저장」 이다(지금 화면 시험
`test_the_idle_save_row_stays_true_while_a_master_edit_is_unsaved`). 같은 합성 저장소 두 벌(지금
화면 AppTest · 새 서버)로 세워 견준다.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from space_editor_js import install_fake_editor
from streamlit.testing.v1 import AppTest
from test_equipment_pages import PROJECT_ROOT
from test_space_layout_editor_page import (
    FAKE_APPLY_KEY,
    _cell_apply,
    _open_editor,
    _save_row,
)
from test_web_space_overlay import Api

from capa_simulation.api import equipment_drafts
from capa_simulation.api.space_draft import CANCEL_HELP, IDLE_MARK, STORE
from capa_simulation.components.equipment_data_workspace import (
    BUFFER_GENERATION_KEY,
    BUFFER_KEY,
)
from capa_simulation.persistence.equipment_cache import clear_equipment_repository

# 지금 화면 벌이 도는 화면(`_open_editor` 가 이 화면을 AppTest 로 연다).
PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
FLOOR = "C1-1F"
HEAD = "저장 안 한 배치 변경"
MEMO = "저장 안 한 다른 편집"


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    from capa_simulation.api import app

    STORE.clear()
    equipment_drafts.BOOK.clear()
    clear_equipment_repository()
    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before
    STORE.clear()
    equipment_drafts.BOOK.clear()
    clear_equipment_repository()


@pytest.fixture
def editor_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    return install_fake_editor(monkeypatch, FAKE_APPLY_KEY)


class _UnitsApi(Api):
    """새 서버 창구에 기존 보유대수 작은 편집표 창구(`equipment_units`)를 더한 벌."""

    def __init__(self, database: Path) -> None:
        from starlette.applications import Starlette
        from starlette.routing import Mount

        from capa_simulation.api import (
            equipment_scenarios,
            equipment_tables,
            equipment_units,
            space_editor,
            space_status,
        )
        from capa_simulation.api.app import ApiHeaders
        from capa_simulation.api.equipment_scenarios import EquipmentPairGate

        super().__init__(database)
        routes = [
            *space_editor.routes(),
            *space_status.routes(),
            *equipment_scenarios.routes(),
            *equipment_drafts.ROUTES,
            *equipment_tables.ROUTES,
            *equipment_units.ROUTES,
        ]
        self.app = ApiHeaders(
            EquipmentPairGate(Starlette(routes=[Mount("/api/v1", routes=routes)]))
        )


def _pair(tmp_path: Path) -> tuple[AppTest, Api]:
    """지금 화면 벌(배치 편집을 켠 C1 1F) · 새 서버 벌(같은 저장본을 복사한 DB)."""
    page_dir, api_dir = tmp_path / "page", tmp_path / "api"
    page_dir.mkdir()
    api_dir.mkdir()
    app, database = _open_editor(page_dir)
    copied = api_dir / database.name
    shutil.copy(database, copied)
    return app, _UnitsApi(copied)


def _page_edit(app: AppTest, position: int, edit: Any) -> None:
    """지금 화면 편집본(한 버퍼) 세 표 가운데 하나를 고쳐 넣는다 — 가용설비 설비 마스터 탭의 적용과
    같은 자리(편집본 세대를 올린다)."""
    frames = list(app.session_state[BUFFER_KEY])
    frames[position] = edit(frames[position].copy())
    app.session_state[BUFFER_KEY] = tuple(frames)
    app.session_state[BUFFER_GENERATION_KEY] = int(app.session_state[BUFFER_GENERATION_KEY]) + 1
    app.run()
    assert not app.exception, [item.message for item in app.exception]


def _page_memo(frame: Any) -> Any:
    frame.loc[frame["설비명"].eq("EQ-02"), "설비이력"] = MEMO
    return frame


def _page_baseline(frame: Any) -> Any:
    frame.loc[frame.index[0], "기존보유대수"] = float(frame.loc[frame.index[0], "기존보유대수"]) + 1
    return frame


def _page_head(app: AppTest) -> list[str] | None:
    head = [str(item.value) for item in app.markdown if HEAD in str(item.value)]
    return head[0].split(" — ", 1)[1].split(" · ") if head else None


def _page_idle(app: AppTest) -> bool:
    return any(str(item.value).endswith(IDLE_MARK) for item in app.caption)


def _api_draft(api: Api) -> tuple[str, str]:
    status, opened = api.post("/equipment/drafts", {})
    assert status == 200, opened
    return str(opened["draft_id"]), str(opened["base"])


def _api_memo(api: Api) -> None:
    """새 서버 — 그 탭 설비 마스터 편집본(Space 편집본과 같은 번호 — R2)에 칸 하나를 고쳐 넣는다."""
    draft_id, base = _api_draft(api)
    status, loaded = api.post(f"/equipment/drafts/{draft_id}/load", {"names": ["EQ-02"]})
    assert status == 200, loaded
    op = {"op": "cell", "base": base, "id": "s:EQ-02", "col": "설비이력", "text": MEMO}
    status, edited = api.post(f"/equipment/drafts/{draft_id}/ops", {"ops": [op]})
    assert status == 200, edited
    assert api.get(f"/equipment/drafts/{draft_id}")["summary"]["pending"] >= 1


def _api_baseline(api: Api) -> None:
    """새 서버 — 기존 보유대수 작은 편집표의 첫 줄 대수를 하나 올려 「편집본에 적용」."""
    draft_id, _ = _api_draft(api)
    rows = [list(row) for row in api.get(f"/equipment/drafts/{draft_id}/tables/baseline")["rows"]]
    rows[0][2] = float(rows[0][2]) + 1
    status, applied = api.post(
        f"/equipment/drafts/{draft_id}/tables/baseline", {"rows": rows}, method="PUT"
    )
    assert status == 200, applied
    assert applied["summary"]["pending"] >= 1


def test_a_master_cell_alone_leaves_the_box_idle_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """설비 마스터 칸 하나만 고친 편집본 — 지금 화면은 상자를 세우지 않고 쉬는 머리 줄(「저장할 배치
    변경 없음」 · 잠긴 「배치 저장」)이다. 새 서버도 상자를 쉬게 한다(pending 거짓 · 같은 표지)."""
    app, api = _pair(tmp_path)
    _page_edit(app, 1, _page_memo)
    assert _page_head(app) is None and _page_idle(app)
    assert _save_row(app) == {"save_locked": True}

    _api_memo(api)
    summary = api.get("/space/draft")

    assert summary["pending"] is False, summary
    assert summary["idle"]["mark"] == IDLE_MARK
    # React 판 저장 줄 「버리기 ▾」 의 「편집 취소」 풍선은 쉬는 회차에도 싣는다(편집기 적용 전
    # 변경은 서버 편집본과 따로 선다).
    assert summary["cancelHelp"] == CANCEL_HELP


def test_a_side_table_edit_alone_leaves_the_box_idle_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """곁표(기존 보유대수) 편집만 든 편집본도 지금 화면처럼 쉬는 머리 줄이다 — 「표 편집」 조각은
    상자를 그릴 때만 선다."""
    app, api = _pair(tmp_path)
    _page_edit(app, 0, _page_baseline)
    assert _page_head(app) is None and _page_idle(app)
    assert _save_row(app) == {"save_locked": True}

    _api_baseline(api)
    summary = api.get("/space/draft")

    assert summary["pending"] is False, summary
    assert summary["idle"]["mark"] == IDLE_MARK


def test_a_window_cell_next_to_a_master_edit_names_both_in_the_box(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """배치 쪽 편집(「호기 정보」 칸)이 서면 상자가 서고, 그때 설비 마스터 다른 편집은 머리 줄 조각
    「설비 마스터 다른 편집 n건」 으로 함께 선다 — 지금 화면과 같은 조각 · 차례."""
    app, api = _pair(tmp_path)
    _page_edit(app, 1, _page_memo)
    _cell_apply(app, editor_calls, ("EQ-01", "반입상태", "확정"))
    page_parts = _page_head(app)
    assert page_parts == ["호기 정보 칸 1건", "설비 마스터 다른 편집 1건"], page_parts
    assert _save_row(app) == {"save_locked": False}

    _api_memo(api)
    applied = api.apply(FLOOR, cells=[{"id": "EQ-01", "col": "반입상태", "text": "확정"}])
    assert applied["accepted"] is True, applied
    summary = api.get("/space/draft")

    assert summary["pending"] is True and summary["parts"] == page_parts, summary
    assert summary["saveDisabled"] is False
    assert summary["cancelHelp"] == CANCEL_HELP
