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
- 층 · FAB 적용 답은 얹은 편집본의 `EQ-17` 표지를 싣고, 그 표지는 바로 뒤 화면 묶음의 것과 같다.
  「배치 저장」 · 「버리기」 답도 그 회차의 표지를 싣는다.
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
from test_space_unit_search import (
    _search,
    calls,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)
from test_web_space_overlay import Api

from capa_simulation.api.space_draft import STORE, plain_text
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import sample_equipment_master

PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
FAKE_APPLY_KEY = "test_fake_editor_apply"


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
    tmp_path: Path,
    calls: list[dict[str, Any]],  # noqa: F811 — 들인 픽스처
    name: str,
) -> None:
    """도면에 서지 않은 호기 · 모듈을 찾으면 지금 화면이 알림창에 내는 한 마디와 같은 글이고(맨 글),
    모듈은 같은 층에 선 형제로 맞춘다. 지금 화면은 FAB 도면 도구 줄 칸이 보낸 `find` 를 콜백으로
    받는다(`test_space_unit_search` 대역)."""
    database = _saved(tmp_path / "space_search.duckdb", _search_fleet())
    app = AppTest.from_string(_page_script(PAGE, database), default_timeout=90).run()
    _search(app, name)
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


# --------------------------------------------------------------------------- 적용 · 겹침 · 보내기
def _equipment_db(tmp_path: Path) -> Path:
    from test_equipment_availability import _equipment

    return _saved(tmp_path / "space_edit.duckdb", _equipment())


def test_an_apply_lands_in_the_draft_and_one_save_writes_master_and_marks(tmp_path: Path) -> None:
    """호기 옮기기 + 도면 요소 적용 → 상자 「호기 배치 1건 · 도면 요소 1개 층」(지금 화면 줄) → 저장
    전에는 DB 그대로 → 「배치 저장」 한 번에 설비 마스터 새 리비전과 층 요소를 쓴다."""
    database = _equipment_db(tmp_path)
    api = Api(database)
    applied = api.apply(
        changes=[{"id": "EQ-01", "placed": True, "x": 40, "y": 20, "w": 12, "h": 7}],
        marks=[{"id": "D1", "kind": "door", "x": 80, "y": 0, "w": 4, "h": 4}],
    )
    assert applied["accepted"] is True and "편집본에 적용했습니다" in applied["message"]
    summary = api.get("/space/draft")
    assert " · ".join(summary["parts"]) == "호기 배치 1건 · 도면 요소 1개 층"
    repository = DuckDBEquipmentRepository(database)
    assert len(repository.list_revisions()) == 1
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True and "r2" in saved["message"], saved
    latest = repository.load_snapshot(str(repository.latest_revision_id()))
    assert latest.equipment.set_index("설비명").loc["EQ-01", "X좌표"] == 40.0
    assert [mark.mark_id for mark in repository.load_floor_layout_marks("C1", "1F")] == ["D1"]
    assert api.get("/space/draft")["pending"] is False


def test_overlaps_in_a_pending_layout_go_to_a_state_alert_not_the_box(tmp_path: Path) -> None:
    """겹친 호기는 상태 알림 `EQ-17`(건수 · 층 · Alarm 표 — 지금 화면과 같은 글)이고 상자 줄이
    아니다. 저장은 막지 않고, 저장하면 조건이 풀려 알림이 걷힌다."""
    database = _equipment_db(tmp_path)
    api = Api(database)
    applied = api.apply(
        changes=[{"id": "EQ-01", "placed": True, "x": 34, "y": 15, "w": 12, "h": 7}]
    )
    assert applied["accepted"] is True, applied
    alerts = api.get("/views/space-status")["screen"]["alerts"]
    note = next(item for item in alerts if item.get("code") == "EQ-17")
    assert note["short"] == "겹친 호기 1건(C1 1F) — 목록: Alarm › 이 줄"
    assert note["full"].startswith("Space 편집본 · 겹친 호기 1건(C1 1F)")
    assert "저장은 막지 않습니다" in note["full"]
    (table,) = note["tables"]
    assert table["columns"] == ["종류", "층", "호기", "상대"]
    assert table["rows"] == [["겹친 호기", "C1 1F", "EQ-01", "EQ-02"]]
    assert not any("겹친" in part for part in api.get("/space/draft")["parts"])
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    alerts = api.get("/views/space-status")["screen"]["alerts"]
    assert not [item for item in alerts if item.get("code") == "EQ-17" and item.get("active")]


# 적용 답의 겹침 표지 — 뒤 화면 묶음과 같은 표지여야 껍데기가 한 줄로 거른다(갈리면 Alarm 줄이 둘).
NOTE_KEYS = (
    "code",
    "kind",
    "level",
    "scope",
    "scope_label",
    "fp",
    "active",
    "short",
    "full",
    "tables",
)


def _overlap_note(notes: list[dict[str, Any]]) -> dict[str, Any]:
    (note,) = [item for item in notes if item.get("code") == "EQ-17"]
    return {key: note.get(key) for key in (*NOTE_KEYS, "page", "href")}


def test_an_apply_answer_carries_the_overlap_state_the_next_screen_bundle_shows(
    tmp_path: Path,
) -> None:
    """적용 답은 얹은 편집본의 겹침 상태 알림 `EQ-17` 표지 하나를 싣는다(지금 화면은 적용 회차가 그
    표지를 남긴다 — 바로 뒤 저장이 화면 묶음 다시 받기를 앞질러도 Alarm 줄이 선다). 바로 뒤 화면
    묶음의 표지와 지문 · 범위 · 글 · 표까지 같고, 겹침을 푼 적용은 꺼진 표지, 거절한 적용은 싣지
    않는다."""
    database = _equipment_db(tmp_path)
    api = Api(database)
    applied = api.apply(
        changes=[{"id": "EQ-01", "placed": True, "x": 34, "y": 15, "w": 12, "h": 7}]
    )
    assert applied["accepted"] is True, applied
    carried = _overlap_note(applied["alerts"])
    assert carried["active"] is True and carried["fp"]
    assert carried["short"] == "겹친 호기 1건(C1 1F) — 목록: Alarm › 이 줄"
    assert (carried["page"], carried["href"]) == ("Space 현황", "space_status")
    shown = _overlap_note(api.get("/views/space-status")["screen"]["alerts"])
    assert carried == shown
    apart = api.apply(changes=[{"id": "EQ-01", "placed": True, "x": 2, "y": 2, "w": 12, "h": 7}])
    assert apart["accepted"] is True, apart
    released = _overlap_note(apart["alerts"])
    assert released["active"] is False and released["scope"] == carried["scope"]
    assert released == _overlap_note(api.get("/views/space-status")["screen"]["alerts"])
    status, refused = api.post(
        "/space/floors/C1-1F/apply", {"epoch": "옛 epoch", "changes": [], "marks": None}
    )
    assert status == 200 and refused["accepted"] is False, refused
    assert "alerts" not in refused


def test_save_and_discard_answers_carry_the_overlap_state_of_their_round(tmp_path: Path) -> None:
    """「배치 저장」 답은 저장 뒤 범위(새 리비전 쌍)의 꺼진 겹침 표지를, 「버리기」 답은 남은
    편집본의 표지를 싣는다(지금 화면은 저장 · 버리기 회차도 그 표지를 낸다 — 바로 뒤 적용이 화면
    묶음 다시 받기를 앞질러도 앞 줄이 닫혀 새 줄이 선다). 저장 답의 표지는 저장 뒤 화면 묶음의
    것과 같다 — 층 저장은 리비전을 만들어 범위가 옮으므로 저장 앞 줄은 「범위 바뀜」 으로 닫히고
    그 알림창 칸이 걷힌다(지금 앱 — 7차 반박 B4, 저장 앞 범위로 지으면 「해소」 로 닫히고 칸이
    남음)."""
    database = _equipment_db(tmp_path)
    api = Api(database)
    overlap = [{"id": "EQ-01", "placed": True, "x": 34, "y": 15, "w": 12, "h": 7}]
    carried = _overlap_note(api.apply(changes=overlap)["alerts"])
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    closed = _overlap_note(saved["alerts"])
    assert closed["active"] is False and closed["scope"] != carried["scope"]
    assert closed == _overlap_note(api.get("/views/space-status")["screen"]["alerts"])
    again = _overlap_note(api.apply(changes=[{**overlap[0], "x": 35}])["alerts"])
    assert again["active"] is True
    _, dropped = api.post("/space/draft/discard", {"scope": "all"})
    gone = _overlap_note(dropped["alerts"])
    assert gone["active"] is False and gone["scope"] == again["scope"]
    assert gone == _overlap_note(api.get("/views/space-status")["screen"]["alerts"])


def test_a_save_answer_on_a_pinned_pair_reads_the_pair_it_moves_to_or_skips_the_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """가정 시나리오 쌍(머리 `x-capa-eq`)을 든 탭이 「배치 저장」 하면(새 일정 리비전 — 옮길 쌍
    `follow`) 답의 꺼진 겹침 표지는 옮길 쌍의 범위 — 그 쌍으로 받은 화면 묶음 표지와 같다(7차 반박
    B4). 저장 뒤 세션을 읽지 못하면(다른 프로세스 잠김 등) 저장 답은 그대로 내고 표지는 싣지
    않는다(저장은 이미 끝났다)."""
    import inspect

    import duckdb
    from test_space_layout_overlay_page import _overlay, _scenario
    from test_web_space_overlay import EQ02_MOVE

    from capa_simulation.api import equipment_scenarios

    repository, setup = _overlay(tmp_path)
    pinned = _scenario(repository, setup).latest_schedule_revision_id
    database = tmp_path / "equipment.duckdb"
    api = Api(database, (setup, pinned))
    carried = _overlap_note(api.apply(changes=[EQ02_MOVE])["alerts"])
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True and saved["follow"], saved
    follow = saved["follow"]
    closed = _overlap_note(saved["alerts"])
    assert closed["active"] is False and closed["scope"] != carried["scope"]
    api.pair = (follow["scenario_id"], follow["schedule_revision_id"])
    assert closed == _overlap_note(api.get("/views/space-status")["screen"]["alerts"])

    real = equipment_scenarios.open_session

    def locked_after_save(*args: Any, **kwargs: Any) -> Any:
        if inspect.stack()[1].function == "saved_notes":
            raise duckdb.IOException("IO Error: Could not set lock on file: Conflicting lock")
        return real(*args, **kwargs)

    monkeypatch.setattr(equipment_scenarios, "open_session", locked_after_save)
    assert api.apply(changes=[{**EQ02_MOVE, "x": 64}])["accepted"] is True
    status, again = api.post("/space/draft/save", {"note": ""})
    assert status == 200 and again["saved"] is True and again["alerts"] == [], again


def test_an_apply_or_discard_whose_overlap_cannot_be_measured_keeps_answer_and_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """적용 · 버리기가 편집본을 바꾼 뒤 겹침을 재지 못하면(캐시 밖 층 도면 읽기가 다른 프로세스
    잠김에 걸림 등) 받아진 답은 200 그대로이고 표지를 싣지 않는다 — 빈 목록이다(꺼진 표지면 서
    있는 EQ-17 줄이 「해소」 로 닫힌다). 지금 화면은 재지 못한 회차에 표지를 비워 앞 줄을 그대로
    둔다(7차 반박 D5 — 고침 앞 적용 답이 500 인데 편집본은 바뀌어 있었다)."""
    import duckdb

    from capa_simulation.api import space_status

    database = _equipment_db(tmp_path)
    api = Api(database)
    overlap = [{"id": "EQ-01", "placed": True, "x": 34, "y": 15, "w": 12, "h": 7}]
    assert _overlap_note(api.apply(changes=overlap)["alerts"])["active"] is True
    generation = api.get("/space/draft").get("generation")

    def locked(*_args: Any, **_kwargs: Any) -> Any:
        raise duckdb.IOException("IO Error: Could not set lock on file: Conflicting lock")

    monkeypatch.setattr(space_status, "draft_warnings", locked)
    moved = api.apply(changes=[{**overlap[0], "x": 35}])
    assert moved["accepted"] is True and moved["alerts"] == [], moved
    assert api.get("/space/draft").get("generation") != generation
    status, dropped = api.post("/space/draft/discard", {"scope": "all"})
    assert status == 200 and dropped["alerts"] == [], dropped


def test_a_fab_apply_answer_carries_the_doubled_block_state(tmp_path: Path) -> None:
    """FAB 적용 답도 같은 층을 가리키는 FAB 블록의 `EQ-17` 표지를 싣고, 바로 뒤 화면 묶음의 표지와
    같다."""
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
    carried = _overlap_note(applied["alerts"])
    assert carried["active"] is True
    assert carried["tables"][0]["rows"] == [["같은 층을 가리키는 FAB 블록", "C1 1F", "", ""]]
    assert carried == _overlap_note(api.get("/views/space-status")["screen"]["alerts"])


def test_send_to_another_floor_lists_active_floors_and_an_old_send_is_kept_with_a_note(
    tmp_path: Path,
) -> None:
    """「다른 층으로 보내기」 목록은 사용 층(과 지금 층)이고, 목록이 줄기 전에 보낸 적용은 받아
    적용 알림 끝에 「보낸 층 C2 2F는 비활성 층입니다」 를 단다(지금 화면 글). 지금 층이 비활성이면
    머리 표지가 「비활성 층 · 생산라인 아님」 이다."""
    from capa_simulation.persistence.equipment_cache import clear_floor_state_cache

    database = _equipment_db(tmp_path)
    repository = DuckDBEquipmentRepository(database)
    repository.save_floor_states(
        {("C2", "3F"): "UNUSED", ("C1", "1F"): "NOT_LINE"}, expected_version=0, source="test"
    )
    clear_floor_state_cache()
    api = Api(database)
    data = api.editor()
    assert "C1 1F" in data["floors"] and "C2 3F" not in data["floors"]
    assert "C2 2F" in data["floors"]
    inactive = api.get("/space/floors/C1-1F/view")["meta"]["inactive"]
    assert (inactive["mark"], inactive["reason"]) == ("비활성 층", "생산라인 아님")
    epoch = data["epoch"]
    repository.save_floor_states(
        {("C2", "3F"): "UNUSED", ("C1", "1F"): "NOT_LINE", ("C2", "2F"): "UNUSED"},
        expected_version=1,
        source="남",
    )
    clear_floor_state_cache()
    status, applied = api.post(
        "/space/floors/C1-1F/apply",
        {
            "epoch": epoch,
            "cells": [],
            "changes": [{"id": "EQ-01", "placed": False, "w": 12, "h": 7, "moveTo": "C2 2F"}],
            "ghosts": [],
            "renames": [],
            "canvas": None,
            "marks": None,
            "groupLabels": [],
            "stack": None,
        },
    )
    assert status == 200 and applied["accepted"] is True, applied
    assert "보낸 층 C2 2F는 비활성 층입니다" in applied["message"]
    assert "C2 2F" not in api.editor()["floors"]


# --------------------------------------------------------------------------- 페이더 명단
def test_the_roster_is_the_union_over_the_fader_range(tmp_path: Path) -> None:
    """그리는 호기는 범위(오늘 ±12개월) 어딘가에서 도면에 서는 호기의 합집합이다 — 20일 전
    반출/이설을 마친 GONE 은 들고(exitOn — 브라우저가 기준일과 견주어 숨긴다), 범위 시작 전에 마친
    LONG_GONE 은 없다. 기준일을 범위 양 끝으로 옮겨도 명단 · epoch 가 같다(지금 화면 장면)."""
    from datetime import date, timedelta

    import pandas as pd
    from test_equipment_availability import _equipment
    from test_space_fader_page import _existing

    from capa_simulation.services.space_unit_state import as_of_range

    today = date.today()
    equipment = _equipment()
    equipment["공정구분"] = ["PKG", "MI"]
    equipment["반출/이설일정"] = [None, (today + timedelta(days=60)).isoformat()]
    gone = (today - timedelta(days=20)).isoformat()
    extra = pd.DataFrame(
        [
            _existing("GONE", 50, **{"반출/이설일정": gone}),
            _existing(
                "LONG_GONE", 70, **{"반출/이설일정": (today - timedelta(days=400)).isoformat()}
            ),
        ],
        columns=equipment.columns,
    )
    database = _saved(
        tmp_path / "space_fader.duckdb", pd.concat([equipment, extra], ignore_index=True)
    )
    api = Api(database)
    first = api.get("/space/floors/C1-1F/view")["editor"]["data"]
    by_id = {item["id"]: item for item in first["items"]}
    assert sorted(by_id) == ["EQ-01", "EQ-02", "GONE"]
    assert by_id["GONE"]["exitOn"] == gone
    for moment in as_of_range(today):
        view = api.get(f"/space/floors/C1-1F/view?asOf={moment.isoformat()}")["editor"]["data"]
        assert view["asOf"] == moment.isoformat()
        assert view["epoch"] == first["epoch"]
        assert [item["id"] for item in view["items"]] == [item["id"] for item in first["items"]]
