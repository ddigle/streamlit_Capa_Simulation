# Purpose: Space 서버 창구의 찾기 · 저장 · 상태 알림 글이 지금 화면과 같은지 본다.

"""새 서버 Space 창구 — 지금 화면 시험이 합성 fleet 으로 세우는 장면의 글을 같은 합성 fleet 으로
견준다.

- 「설비 찾기」 도면 밖 호기 알림 한 마디(미배치 · 레이아웃 제외 · 반출/이설 마침 · 묶음으로 맞춤)
  — 지금 화면 `_search_miss` 와 같은 글(맨 글).
- Main 설비명 위치만 적용 → 「배치 저장」 은 새 리비전 없이 위치만 쓰고, 그 사이 남이 같은 층
  위치를 저장했으면 거부한다.
- 묶음 이름 바꿈 적용 알림 · 저장 뒤 묶음 모든 행(편집기 밖 형제 포함)의 Main 설비.
- 같은 층을 가리키는 FAB 블록은 상태 알림 `EQ-17` 한 줄(지금 화면과 같은 짧은 글 · 표)이고,
  버리면 걷힌다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from alert_marks import flashed
from space_editor_js import install_fake_editor
from streamlit.testing.v1 import AppTest
from test_equipment_pages import PROJECT_ROOT, _page_script
from test_space_layout_editor_page import _label_master, _save_labels_elsewhere
from test_space_layout_rename import _bundle_master
from test_space_unit_search import _fleet as _search_fleet
from test_web_space_overlay import Api

from capa_simulation.api.space_draft import STORE, plain_text
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import sample_equipment_master

PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
FAKE_APPLY_KEY = "test_fake_editor_apply"
SEARCH_KEY = "space_status_unit_search"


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


def _saved(database: Path, master: Any) -> Path:
    from test_equipment_availability import _baseline, _downtime

    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    repository.save_snapshot(_baseline(), master, _downtime(), note="r1")
    clear_equipment_repository()
    return database


# --------------------------------------------------------------------------- 설비 찾기
@pytest.mark.parametrize("name", ["TRAY-01", "N-01", "OUT-01", "MOD-1C"])
def test_the_search_miss_notice_is_the_page_text(
    tmp_path: Path, editor_calls: list[dict[str, Any]], name: str
) -> None:
    """도면에 서지 않은 호기 · 모듈을 찾으면 지금 화면이 알림창에 내는 한 마디와 같은 글이고(맨 글),
    모듈은 같은 층에 선 형제로 맞춘다."""
    database = _saved(tmp_path / "space_search.duckdb", _search_fleet())
    app = AppTest.from_string(_page_script(PAGE, database), default_timeout=90).run()
    app.selectbox(key=SEARCH_KEY).set_value(name).run()
    assert not app.exception, [item.message for item in app.exception]
    page = [str(note.value) for note in flashed(app, "info")]
    api = Api(database)
    found = api.get("/views/space-status")["screen"]["search"]["targets"][name]
    assert found["floor"] == "C1-1F"
    assert any(plain_text(text) == found["message"] for text in page), (page, found)
    if name == "MOD-1C":
        assert (
            found["message"]
            == "「MOD-1C」 C1 1F · 레이아웃 제외 · 묶음으로 맞춤(Main 설비 「MOD-1」)"
        )
        assert found["focus"] == "MOD-1A"
    else:
        assert found["focus"] is None


# --------------------------------------------------------------------------- Main 설비명 위치
def test_a_group_label_apply_saves_without_a_revision_and_follows_a_rename(tmp_path: Path) -> None:
    """Main 설비명 위치만 적용 → 상자 「Main 설비명 위치 1개 층」 → 「배치 저장」 은 새 리비전 없이
    층 현행값으로 쓴다(지금 화면 글). 묶음 이름을 바꾸면 위치가 새 이름으로 따라간다."""
    database = _saved(tmp_path / "space_edit.duckdb", _label_master())
    api = Api(database)
    applied = api.apply(groupLabels=[{"group": "GRP-1", "position": "center"}])
    assert applied["accepted"] is True, applied
    assert api.get("/space/draft")["parts"] == ["Main 설비명 위치 1개 층"]
    repository = DuckDBEquipmentRepository(database)
    assert repository.load_floor_group_labels("C1", "1F") == {}
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    assert saved["message"] == (
        "설비 마스터가 바뀌지 않아 새 리비전 없이 Main 설비명 위치만 저장했습니다."
    )
    assert len(repository.list_revisions()) == 1
    assert repository.load_floor_group_labels("C1", "1F") == {"GRP-1": "center"}
    assert api.get("/space/floors/C1-1F/view")["editor"]["data"]["groupLabels"] == {
        "GRP-1": "center"
    }
    applied = api.apply(
        renames=[{"kind": "group", "from": "GRP-1", "to": "GRP-X"}],
        groupLabels=[{"group": "GRP-1", "position": "bottom"}],
    )
    assert applied["accepted"] is True, applied
    assert api.editor()["groupLabels"] == {"GRP-X": "bottom"}
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    assert repository.load_floor_group_labels("C1", "1F") == {"GRP-X": "bottom"}


def test_a_label_only_apply_keeps_its_base_and_does_not_overwrite_a_newer_save(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """위치만 적용한 대기분도 본 저장값을 쥔다 — 그 사이 다른 세션이 같은 층 위치를 저장했으면
    「배치 저장」 이 지금 화면과 같은 글로 거부되고 남의 위치가 남는다."""
    master = _label_master()
    database = _saved(tmp_path / "space_edit.duckdb", master)
    app = AppTest.from_string(_page_script(PAGE, database), default_timeout=60)
    app.session_state["space_status_selected_building"] = "C1"
    app.session_state["space_status_selected_floor"] = "1F"
    app.run()
    app.toggle(key="space_layout_edit_mode").set_value(True).run()
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": [],
        "marks": None,
        "canvas": None,
        "groupLabels": [{"group": "GRP-1", "position": "center"}],
    }
    app.run()
    api = Api(database)
    applied = api.apply(groupLabels=[{"group": "GRP-1", "position": "center"}])
    assert applied["accepted"] is True, applied
    _save_labels_elsewhere(database, master, {"GRP-1": "bottom"})
    app.button(key="space_layout_save").click().run()
    page_error = next(
        str(item.value) for item in app.error if "다른 사용자가 먼저 바꿔" in str(item.value)
    )
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is False
    assert "다른 사용자가 먼저 바꿔" in saved["message"]
    assert saved["message"] == plain_text(page_error)
    repository = DuckDBEquipmentRepository(database)
    assert repository.load_floor_group_labels("C1", "1F") == {"GRP-1": "bottom"}
    assert len(repository.list_revisions()) == 1


# --------------------------------------------------------------------------- 묶음 이름 바꿈
def test_a_group_rename_is_saved_on_every_module_row(tmp_path: Path) -> None:
    """묶음 이름(BIG → BIG-2)만 바꾼 적용은 비가동 일정을 말하지 않는 「이름 바꿈 1건도
    넣었습니다.」 이고, 저장하면 편집기 밖 형제(M-3 — 레이아웃표시 N)까지 모든 묶음 행이 새 Main
    설비다."""
    database = _saved(tmp_path / "space_edit.duckdb", _bundle_master())
    api = Api(database)
    applied = api.apply(renames=[{"kind": "group", "from": "BIG", "to": "BIG-2"}])
    assert applied["accepted"] is True, applied
    assert "이름 바꿈 1건도 넣었습니다." in applied["message"]
    assert "비가동" not in applied["message"]
    groups = {row["group"] for row in api.editor()["items"] if row["id"].startswith("M-")}
    assert groups == {"BIG-2"}
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    repository = DuckDBEquipmentRepository(database)
    latest = repository.load_snapshot(str(repository.latest_revision_id()))
    parents = latest.equipment.set_index("설비명")["Main 설비"]
    assert parents.loc[["M-1", "M-2", "M-3"]].tolist() == ["BIG-2"] * 3


# --------------------------------------------------------------------------- FAB 블록
def test_two_blocks_on_one_floor_go_to_a_state_alert_not_the_box(tmp_path: Path) -> None:
    """같은 층을 가리키는 FAB 블록은 막지 않는 상태 — 상태 알림 `EQ-17` 한 줄(지금 화면과 같은 짧은
    글 · 표)이고 상자 · 적용 알림에는 적지 않는다. 버리면 걷힌다."""
    from datetime import date

    from test_web_space_editor import _saved_fleet

    database = _saved_fleet(
        tmp_path / "fab_dup.duckdb", sample_equipment_master(anchor_date=date.today())
    )
    api = Api(database)
    fab = api.get("/space/fab/editor")["editor"]["data"]
    marks = [dict(mark) for mark in fab["marks"]]
    next(mark for mark in marks if mark["link"] == "C1 2F")["link"] = "C1 1F"
    status, applied = api.post(
        "/space/fab/apply", {"epoch": fab["epoch"], "changes": [], "canvas": None, "marks": marks}
    )
    assert status == 200 and applied["accepted"] is True, applied
    assert "같은 층을 가리키는" not in applied["message"]
    alerts = api.get("/views/space-status")["screen"]["alerts"]
    note = next(item for item in alerts if item.get("code") == "EQ-17")
    assert note["short"] == "같은 층을 가리키는 FAB 블록 1개 층(C1 1F) — 목록: Alarm › 이 줄"
    assert note["tables"][0]["rows"] == [["같은 층을 가리키는 FAB 블록", "C1 1F", "", ""]]
    assert not any("같은 층을 가리키는" in part for part in api.get("/space/draft")["parts"])
    api.post("/space/draft/discard", {"scope": "all"})
    alerts = api.get("/views/space-status")["screen"]["alerts"]
    assert not [item for item in alerts if item.get("code") == "EQ-17" and item.get("active")]
