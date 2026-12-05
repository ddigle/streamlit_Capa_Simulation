# Purpose: Space 「호기 정보」 창 재료 · 편집 잠금이 공식 세션 밖에서도 지금 화면과 같은지 본다.

"""새 서버 Space 층 편집기의 「호기 정보」 창 칸 재료(`sheetEdit`) — 새 공식 세션 밖 셋(12차 a05).

지금 화면(AppTest — 편집기 대역이 받은 data) 벌과 새 서버 벌을 같은 합성 저장소 둘로 세워 견준다.

- 가정 시나리오 세션: 창 칸 꼴 · 잠금 갈래 · 줄마다 잠금이 같다.
- 낡은 쌍(남의 일정 저장 — 빨리 감기): 줄마다 `stale` 잠금 · 까닭 글(최신 rN 불러오기 안내)이 같다.
- 낡은 쌍(남의 다른 배치 저장): 지금 화면은 배치 편집 토글이 잠겨 창이 서지 않고, 새 서버도 편집기
  없이 같은 까닭(`editLocked`)을 돌려준다.
- 일정 없이 엶(합쳐지지 않는 옛 배포 흔적): 지금 화면은 멈추지 않고 공통만 읽어 연다 — 배치 편집 ·
  공식과 견주기는 잠금. 새 서버도 멈추지 않고(전에는 합치기 예외로 창구가 섰다) 같은 잠금 글을 준다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from alert_marks import active_state
from space_editor_js import install_fake_editor
from streamlit.testing.v1 import AppTest
from test_equipment_pages import PROJECT_ROOT, _page_script
from test_equipment_scenario_repository import _request, _session, _set
from test_space_layout_overlay_page import FAKE_APPLY_KEY, _ok, _overlay, _scenario, _space
from test_web_space_overlay import FLOOR, Api, _forget_caches, _two_overlays

from capa_simulation.api.space_draft import STORE, plain_text
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
EDIT = "space_layout_edit_mode"
LOCKED_EDIT = "space_layout_edit_mode_locked"


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    from capa_simulation.api import app

    STORE.clear()
    clear_equipment_repository()
    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before
    STORE.clear()
    clear_equipment_repository()


@pytest.fixture
def editor_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    return install_fake_editor(monkeypatch, FAKE_APPLY_KEY)


def _their_save(repository: DuckDBEquipmentRepository, setup: str, column: str, value: Any) -> None:
    """남이 그 시나리오에 저장 — `column` 이 일정 칸이면 일정 리비전, 좌표면 다른 배치."""
    theirs = _session(repository, setup)
    repository.save_equipment(
        _request(theirs, setup, equipment=_set(theirs.equipment, "EQ-02", column, value))
    )


def test_an_assumption_window_has_the_page_cells_and_locks(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """가정 시나리오(「셋업 실무」 r2) 세션 — 창 칸 꼴 · 잠금 갈래(`locks`) · 줄마다 잠금이 지금
    화면과 같다(전 — 새 공식 세션 시험뿐)."""
    page_dir, api_dir = _two_overlays(tmp_path)
    _, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    _ok(app.toggle(key=EDIT).set_value(True).run())
    page = editor_calls[-1]["sheetEdit"]
    assert page is not None and page["rows"] and page["locks"]

    _, api_setup = _overlay(api_dir)
    mine = Api(api_dir / "equipment.duckdb", (api_setup, None)).editor(FLOOR)["sheetEdit"]

    assert mine == page


def test_a_stale_pair_window_locks_the_schedule_cells_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """낡은 쌍(그 시나리오에 남의 일정 저장 — 배치는 같아 편집은 선다) — 줄마다 `stale` 잠금과 그
    까닭(최신 r3 불러오기 안내)이 지금 화면과 같다."""
    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    pinned = _scenario(page_repo, page_setup).latest_schedule_revision_id
    _their_save(page_repo, page_setup, "Qual일정", "2026-09-01")
    app = _ok(_space(page_dir, page_setup, pinned).run())
    _ok(app.toggle(key=EDIT).set_value(True).run())
    page = editor_calls[-1]["sheetEdit"]
    assert {unit: row["k"] for unit, row in page["rows"].items()} == {
        "EQ-01": ["stale"],
        "EQ-02": ["stale"],
    }
    assert "최신 r3을 불러오세요" in page["reasons"]["stale"]

    api_repo, api_setup = _overlay(api_dir)
    api_pinned = _scenario(api_repo, api_setup).latest_schedule_revision_id
    _their_save(api_repo, api_setup, "Qual일정", "2026-09-01")
    _forget_caches()
    mine = Api(api_dir / "equipment.duckdb", (api_setup, api_pinned)).editor(FLOOR)["sheetEdit"]

    assert mine == page


def test_a_stale_pair_with_another_layout_opens_no_window_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """낡은 쌍(그 시나리오에 남의 다른 배치 저장) — 지금 화면은 배치 편집 토글이 잠겨(다른 key 의
    꺼진 토글) 편집기 · 창이 서지 않는다. 새 서버 편집기 창구도 편집기 없이 같은 까닭을 준다."""
    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    pinned = _scenario(page_repo, page_setup).latest_schedule_revision_id
    _their_save(page_repo, page_setup, "X좌표", 70.0)
    app = _ok(_space(page_dir, page_setup, pinned).run())
    locked = app.toggle(key=LOCKED_EDIT)
    assert locked.disabled and not any(item.key == EDIT for item in app.toggle)
    assert all(call.get("mode") != "edit" for call in editor_calls)

    api_repo, api_setup = _overlay(api_dir)
    api_pinned = _scenario(api_repo, api_setup).latest_schedule_revision_id
    _their_save(api_repo, api_setup, "X좌표", 70.0)
    _forget_caches()
    answer = Api(api_dir / "equipment.duckdb", (api_setup, api_pinned)).get(
        f"/space/floors/{FLOOR}/editor"
    )

    assert answer["editor"] is None
    assert answer["meta"]["editLocked"] == plain_text(str(locked.help))
    assert "r3에 다른 배치가 저장됐습니다" in answer["meta"]["editLocked"]


def _unmerged(folder: Path) -> Path:
    """합쳐지지 않는 옛 배포 흔적 — 0027 앞 옛 저장 + 경계 뒤 계약 v3 r4(설비01 Qual상태 비움)."""
    from test_equipment_migration_0027_scenarios import build_legacy_database
    from test_equipment_scenario_repository import _add_unmergeable_trace

    folder.mkdir()
    path = folder / "equipment.duckdb"
    build_legacy_database(path)
    repository = DuckDBEquipmentRepository(path)
    repository.initialize()
    _add_unmergeable_trace(repository)
    return path


def test_an_unmergeable_legacy_trace_opens_space_without_schedules_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """일정 없이 엶 — 지금 화면은 「준비하지 못했습니다」 로 멈추지 않고 공통만 읽어 층을 연다(배치
    편집 · 공식과 견주기 잠금, 창 없음) · 상태 알림 `SB-20`(사이드바 설비 시나리오 줄). 새 서버도
    멈추지 않고 화면 묶음 · 층 보기 · 편집기 창구가 같은 잠금 글 · 같은 `SB-20` 을 준다(전 — 합치기
    예외로 창구가 섰다)."""
    page_db = _unmerged(tmp_path / "page")
    app = AppTest.from_string(_page_script(PAGE, page_db), default_timeout=60)
    app.session_state["space_status_selected_building"] = "C1"
    app.session_state["space_status_selected_floor"] = "1F"
    _ok(app.run())
    texts = [
        str(item.value) for kind in ("error", "warning", "markdown") for item in getattr(app, kind)
    ]
    assert not any("준비하지 못했습니다" in text for text in texts)
    edit = app.toggle(key=LOCKED_EDIT)
    compare = app.toggle(key="space_compare_official_locked_v1")
    assert edit.disabled and compare.disabled
    assert "일정 없이 연 상태라 배치 편집을 잠갔습니다" in str(edit.help)
    assert all(call.get("mode") != "edit" for call in editor_calls)

    page_unmerged = active_state(app, "SB-20")
    assert page_unmerged is not None

    api_db = _unmerged(tmp_path / "api")
    _forget_caches()
    api = Api(api_db, None)
    bundle = api.get("/views/space-status")
    (mine,) = [note for note in bundle["screen"]["alerts"] if note["code"] == "SB-20"]
    assert mine["active"] is True
    for name in ("short", "full", "scope", "tab"):
        assert mine.get(name) == page_unmerged.get(name), name
    view = api.get(f"/space/floors/{FLOOR}/view")
    editor = api.get(f"/space/floors/{FLOOR}/editor")

    assert view["editor"]["key"] == "space_layout_viewer_C1_1F"
    assert view["meta"]["toggles"]["edit"]["lock"] == plain_text(str(edit.help))
    assert view["meta"]["toggles"]["compare"]["lock"] == plain_text(str(compare.help))
    assert editor["editor"] is None and editor["meta"]["editLocked"] == plain_text(str(edit.help))
