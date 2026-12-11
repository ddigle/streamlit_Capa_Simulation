# Purpose: 가용설비 현황 Preference 탭의 저장·다시 그리기·남의 먼저 저장 거부를 AppTest 로 검증한다.

"""가용설비 현황 ③ 「Preference」(`components/manual_downtime_tab.py`).

탭 조각만 띄운 AppTest 둘(두 세션)이 같은 설비 DB 를 본다 — 칸을 고쳐 저장하면 다시 그린 표가 그
값이고, v0 에서 편집을 시작한 다른 세션의 저장은 거부되며 DB 는 그대로다. 실제 화면에서는 탭 셋이
서고 Preference 가 조회기간 줄만 세운다(`navigation`).

편집표 key 는 표가 출발한 version 을 든다(`manual_editor_key`) — 남이 저장한 뒤의 회차·거부 뒤
회차는 새 key 로 최신을 그린다(보내지 않은 편집이 남의 칸을 가린 채 본 version 만 오르던 결함 —
2026-10-27 리뷰). 남의 저장에 거부된 누름의 둘째 누름 회차도 최신 key 로 그려 그 뒤 친 칸이 다음
누름에 닿는다. 같은 입력의 꼬리 누름은 「바뀐 것이 없습니다」 가 아니라 성공으로 다시 알린다.

표는 폼 밖이고 적은 칸은 세션 초안이다(2026-11-19 사용자 요청) — 다른 화면에 다녀와도 그 칸이
다시 서고, 남의 저장은 초안을 버리며 그 수를 알리고, 「되돌리기」 가 초안을 버리며, 조회기간 밖이
된 칸은 초안에 남되 저장하지 않는다.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pandas as pd
import pytest
from alert_marks import flashed, infos, successes
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import TextInput
from widget_browser import BrowserTables

import capa_simulation.components.write_guard as write_guard
from capa_simulation.components.manual_downtime_tab import (
    MANUAL_BASE_VERSION_KEY,
    MANUAL_COLUMNS_HELP,
    MANUAL_DRAFT_KEY,
    MANUAL_DROPPED_MESSAGE,
    MANUAL_EDITOR_KEY,
    MANUAL_FLASH_KEY,
    MANUAL_HIDDEN_NOTE,
    MANUAL_NOTE_KEY,
    MANUAL_REFUSED_DROPPED_TAIL,
    MANUAL_REVERT_BUTTON,
    MANUAL_REVERT_HIDDEN_HELP,
    MANUAL_SAVE_BUTTON,
    MANUAL_SAVE_NAME,
    MANUAL_SAVED_BY_KEY,
    MANUAL_SAVED_MESSAGE,
    MANUAL_UNCHANGED_MESSAGE,
    _folded,
    dropped_text,
    edited_cells,
    manual_editor_frame,
    manual_editor_key,
    manual_tab_processes,
)
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.components.profile_caption import HEADING_BASELINE_STYLE
from capa_simulation.components.write_guard import PROFILE_SAVES_KEY, TRAILING_PRESS_SECONDS
from capa_simulation.navigation import (
    AVAILABLE_EQUIPMENT_STATUS,
    EQUIPMENT_GAP_TAB,
    EQUIPMENT_MASTER_TAB,
    EQUIPMENT_PREFERENCE_TAB,
)
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.manual_downtime import ManualDowntime

A, B = "Wafer Mount", "Final Test"
MONTHS = (202607, 202608)


@pytest.fixture(autouse=True)
def _fresh_cache() -> None:
    clear_equipment_repository()


def _script(database_path: Path) -> str:
    """탭 조각 — 세션 칸 `test_away` 가 참이면 다른 화면을 본 회차처럼 그리지 않는다(위젯 상태가
    걷힌다). `test_months` 가 있으면 그 달들을, `test_processes` 가 있으면 그 공정들을 쓴다(조회기간
    · 설비 시나리오를 바꾼 회차). `test_viewer` 가 참이면 입력 비가동을 고칠 수 없는 화면 등급이다
    (`sso_identity.viewer_can` 을 그 회차에만 바꾼다). 맨 앞에서 `app.py` 처럼 초안 칸 수를 먼저
    센다(`count_before_page` — 탭 점 · 변경 칩 · 테마 표지의 때맞춤). 스크립트가 돈 수(앱 전체 회차
    — `st.rerun` 으로 다시 돈 것 포함)를 `test_runs` 에 쌓고, `test_head` 가 참이면 그 회차 머리
    글(화면 탭 점 풍선 · 변경 칩 줄)을 `head_before_page` 에 적는다."""
    return f"""
import streamlit as st

from capa_simulation.components import sso_identity
from capa_simulation.components.manual_downtime_tab import (
    manual_downtime_draft_count,
    render_manual_downtime_tab,
)
from capa_simulation.components.process_labels import ProcessLabels

original_can = sso_identity.viewer_can
if st.session_state.get("test_viewer"):
    sso_identity.viewer_can = lambda action: False
try:
    st.session_state["test_runs"] = st.session_state.get("test_runs", 0) + 1
    st.session_state["count_before_page"] = manual_downtime_draft_count()
    if st.session_state.get("test_head"):
        from capa_simulation.components.change_summary import session_changes
        from capa_simulation.components.page_tabs import page_unsaved_marks

        page_file = "available_equipment_status.py"
        st.session_state["head_before_page"] = (
            page_unsaved_marks(page_file),
            [(item["text"], item["top"]) for item in session_changes(page_file, hrefs={{}})],
        )
    if st.session_state.get("test_away"):
        st.write("다른 화면")
    else:
        render_manual_downtime_tab(
            database_path={str(database_path)!r},
            snapshot_processes=st.session_state.get("test_processes", [{A!r}, {B!r}]),
            months=st.session_state.get("test_months", {list(MONTHS)!r}),
            process_labels=ProcessLabels(version=1, labels={{{A!r}: "WM"}}),
            owner_tab=None,
        )
finally:
    sso_identity.viewer_can = original_can
"""


def _app(database_path: Path) -> AppTest:
    app = AppTest.from_string(_script(database_path), default_timeout=60).run()
    assert not app.exception, [element.message for element in app.exception]
    return app


def _edit(app: AppTest, cells: dict[tuple[int, str], float | None], *, version: int = 0) -> None:
    """편집표 칸을 고친다 — 행 위치(표의 공정 차례 A, B)와 달 칸 이름. `version` 은 그 표가 출발한
    저장본 version 이다(편집표 key 가 그것을 든다)."""
    edited: dict[int, dict[str, float | None]] = {}
    for (row, column), value in cells.items():
        edited.setdefault(row, {})[column] = value
    app.session_state[manual_editor_key(version)] = {
        "edited_rows": edited,
        "added_rows": [],
        "deleted_rows": [],
    }


def _memo(app: AppTest) -> TextInput:
    """변경 메모 칸 — 저장에 성공해도 key 가 그대로다(재시작 뒤 앞 세션 탭의 칸이 남는다)."""
    return app.text_input(key=MANUAL_NOTE_KEY)


def _save(app: AppTest, *, saved_by: str | None = None, note: str | None = None) -> AppTest:
    if saved_by is not None:
        app.session_state[MANUAL_SAVED_BY_KEY] = saved_by
    if note is not None:
        _memo(app).set_value(note)
    next(button for button in app.button if button.label == MANUAL_SAVE_BUTTON).click()
    app.run()
    assert not app.exception, [element.message for element in app.exception]
    return app


def _editor_values(app: AppTest) -> dict[str, list[object]]:
    frame = next(frame for frame in app.dataframe if MANUAL_EDITOR_KEY in frame.proto.id)
    data = frame.value
    return {column: data[column].tolist() for column in data.columns}


def _editor_id(app: AppTest) -> str:
    return str(
        next(frame for frame in app.dataframe if MANUAL_EDITOR_KEY in frame.proto.id).proto.id
    )


def _drawn_version(app: AppTest) -> int:
    """이 회차가 그린 편집표 key 의 version — 브라우저에서 사용자가 칸을 치는 위젯이다."""
    found = re.search(r"__v(\d+)", _editor_id(app))
    assert found is not None, _editor_id(app)
    return int(found.group(1))


def test_edit_save_and_the_table_redraws_the_saved_values(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    values = _editor_values(app)
    # 첫 칸은 공정 표시명, 달마다 한 칸 — 빈칸으로 시작한다.
    # 행은 원본 공정명 차례(Final Test < Wafer Mount)이고 보이는 글자는 표시명이다.
    assert values["공정"] == [B, "WM"]
    assert bool(pd.Series(values["202607"] + values["202608"], dtype="object").isna().all())

    row_a = values["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.5, (1 - row_a, "202608"): 0.25})
    app = _save(app, saved_by="홍길동", note="26.07 PM")

    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert stored.rows == ((B, 202608, 0.25), (A, 202607, 1.5))
    assert (stored.version, stored.saved_by, stored.note) == (1, "홍길동", "26.07 PM")
    assert any("입력 비가동대수를 저장했습니다" in item.value for item in successes(app))

    # 다시 그린 표(새 세션 — 위젯 편집 없이)는 저장한 값이다.
    fresh = _editor_values(_app(path))
    row_a = fresh["공정"].index("WM")
    assert fresh["202607"][row_a] == pytest.approx(1.5)
    assert fresh["202608"][1 - row_a] == pytest.approx(0.25)
    saves = DuckDBEquipmentRepository(path).load_manual_downtime_saves()
    assert [(save.version, save.changed_cells, save.filled_cells) for save in saves] == [(1, 2, 2)]


def test_a_long_process_list_reaches_the_editor_through_the_session_not_arguments(
    tmp_path: Path,
) -> None:
    """편집 칸은 공정 목록 · 표시명 · 저장본을 함수 인자로 받지 않고 탭 본문이 회차마다 적은 세션
    칸과 캐시로 다시 읽는다(AGENTS 9장 「구역 회차 규칙」 R3 — 구역 인자는 작은 값만). 공정이 많은
    (실데이터 수십) 화면도 그대로 서고 저장된다."""
    path = tmp_path / "equipment.duckdb"
    many = [f"P{index:02d}" for index in range(40)]
    app = AppTest.from_string(_script(path), default_timeout=60)
    app.session_state["test_processes"] = many
    app.run()
    assert not app.exception, [element.message for element in app.exception]
    values = _editor_values(app)
    assert values["공정"] == many

    _edit(app, {(len(many) - 1, "202608"): 0.5})
    app = _save(app)

    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version) == (((many[-1], 202608, 0.5),), 1)


def test_a_save_without_saver_and_memo_shows_a_caption_without_doubled_separators(
    tmp_path: Path,
) -> None:
    """저장자·변경 메모는 선택이다 — 둘 다 비운 저장의 버전 캡션은 출처 자리를 건너뛴
    `공용 버전 v1 · <저장 시각>` 이다(2026-10-27 E2E — `v1 · · 2026-…` 처럼 구분자가 겹쳤다)."""
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.0})
    app = _save(app)

    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.version, stored.saved_by, stored.note) == (1, "", "")
    # 버전 줄은 제목 옆 한 줄이다(g18 — `render_profile_heading`, 글자 밑줄 맞춤 규칙이 끝에
    # 붙는다).
    captions = [
        item.value.removesuffix(HEADING_BASELINE_STYLE)
        for item in app.caption
        if item.value.startswith("공용 버전 ")
    ]
    assert stored.updated_at is not None
    assert captions == [f"공용 버전 v1 · {stored.updated_at:%Y-%m-%d %H:%M}"]


def test_a_saved_note_leaves_the_field_and_only_the_saver_stays_for_the_next_save(
    tmp_path: Path,
) -> None:
    """저장에 성공하면 변경 메모 칸이 빈다 — 다시 적지 않은 메모가 값만 고친 다음 저장의 기록에
    실렸다. 저장자 칸은 같은 화면의 다음 저장에 이어 쓰도록 남는다."""
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.0})
    app = _save(app, saved_by="홍길동", note="첫 메모")
    assert _memo(app).value == ""
    assert app.session_state[MANUAL_SAVED_BY_KEY] == "홍길동"

    _edit(app, {(row_a, "202607"): 2.0}, version=1)
    app = _save(app)

    saves = DuckDBEquipmentRepository(path).load_manual_downtime_saves()
    assert [(save.version, save.saved_by, save.note) for save in saves] == [
        (2, "홍길동", ""),
        (1, "홍길동", "첫 메모"),
    ]


def test_a_refused_or_unchanged_save_keeps_the_typed_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """쓰지 않은 저장은 적은 메모를 지우지 않는다 — 까닭을 고쳐 다시 누르면 그 메모가 실린다."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    path = tmp_path / "equipment.duckdb"
    first, second = _app(path), _app(path)
    row_a = _editor_values(first)["공정"].index("WM")

    second = _save(second, note="그대로")
    assert any(item.value == MANUAL_UNCHANGED_MESSAGE for item in infos(second))
    assert _memo(second).value == "그대로"

    _edit(first, {(row_a, "202607"): 1.0})
    _save(first)
    _edit(second, {(row_a, "202607"): 9.0})
    second = _save(second, note="거부될 메모")
    assert any("다른 사용자가 먼저" in item.value for item in second.error)
    assert _memo(second).value == "거부될 메모"


def test_a_double_press_that_cut_the_first_run_still_empties_the_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """둘째 누름이 첫 저장의 뒷정리를 끊으면 칸을 비울 표지가 없다 — 제 저장임을 알아본 둘째 회차가
    칸을 비운다. AppTest 는 두 요청을 겹칠 수 없어 누른 화면의 위젯 값과 끊긴 회차가 남긴 본
    version 을 되살려 한 번 더 보낸다."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.0})
    _memo(app).set_value("첫 메모")
    next(button for button in app.button if button.label == MANUAL_SAVE_BUTTON).click()
    pressed = app._tree.get_widget_states()
    app.run()
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 1

    app.session_state[MANUAL_BASE_VERSION_KEY] = 0
    app._run(widget_state=pressed)

    assert not app.exception, [element.message for element in app.exception]
    assert any("입력 비가동대수를 저장했습니다" in item.value for item in successes(app))
    assert _memo(app).value == ""
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 1


@pytest.mark.parametrize(
    ("window", "seen_version"),
    [(60.0, 0), (60.0, 1), (0.0, 0)],
    ids=[
        "same-cells-from-the-screen-before-the-save",
        "same-cells-from-the-redrawn-screen",
        "refused-by-the-version-check",
    ],
)
def test_a_second_press_with_another_note_keeps_the_note_it_did_not_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, window: float, seen_version: int
) -> None:
    """첫 저장의 둘째 누름으로 판정된 누름은 쓰지 않으니 메모도 기록에 들지 않는다 — 다른 메모면
    칸에 남긴다. 같은 칸의 꼬리 누름(`save_once` 가 첫 결과를 돌려준다)과 버전 대조 거부 두
    갈래다."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", window)
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.0})
    app = _save(app, note="첫 메모")
    assert _memo(app).value == ""

    app.session_state[MANUAL_BASE_VERSION_KEY] = seen_version
    _edit(app, {(row_a, "202607"): 1.0}, version=seen_version)
    app = _save(app, note="둘째 메모")

    assert any("입력 비가동대수를 저장했습니다" in item.value for item in successes(app))
    assert _memo(app).value == "둘째 메모"
    saves = DuckDBEquipmentRepository(path).load_manual_downtime_saves()
    assert [(save.version, save.note) for save in saves] == [(1, "첫 메모")]


def test_a_second_session_that_started_from_the_old_version_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    first, second = _app(path), _app(path)
    row_a = _editor_values(first)["공정"].index("WM")

    _edit(first, {(row_a, "202607"): 1.0})
    _save(first)
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 1

    # 둘째 세션은 v0 화면에서 편집했다 — 거부되고 DB 는 첫 세션의 값 그대로다.
    _edit(second, {(row_a, "202607"): 9.0})
    second = _save(second)
    assert any("다른 사용자가 먼저" in item.value for item in second.error)
    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version) == (((A, 202607, 1.0),), 1)

    # 거부 뒤 회차는 새 key(v1)로 최신을 그린다 — 거부된 9.0 이 아니라 첫 세션의 1.0 이다.
    assert manual_editor_key(1) in _editor_id(second)
    assert _editor_values(second)["202607"][row_a] == pytest.approx(1.0)

    # 거부 뒤 최신을 본 화면에서 다시 누른 저장(겹친 누름 창이 지난 뒤)은 저장된다.
    time.sleep(TRAILING_PRESS_SECONDS + 0.1)
    _edit(second, {(row_a, "202607"): 2.0}, version=1)
    _save(second)
    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version) == (((A, 202607, 2.0),), 2)


def test_a_value_typed_after_a_held_second_press_reaches_the_next_press(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """남의 저장에 거부된 누름의 둘째 누름(held) 회차는 최신 저장본으로 표를 그리고, 그 표에 친 값은
    다음 누름에 닿는다.

    둘째 누름이 거부 뒤 회차를 본 version 을 적기 전에 끊으면 본 값이 옛 version 이다. 그 회차가 옛
    key 로 표를 그리면 거부된 제 값이 남의 값 자리에 보이고, 본 version 은 최신으로 적혀 다음 누름의
    표가 다른 위젯이 되므로 그 사이 친 값이 버려져 「바뀐 것이 없습니다」 가 섰다(2026-11-02 사본 앱
    두 세션 — 0.15초 더블클릭). 끊긴 회차는 본 version 을 옛 값으로 되살려 흉내 낸다.
    """
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 3600.0)
    path = tmp_path / "equipment.duckdb"
    first, second = _app(path), _app(path)
    row_a = _editor_values(first)["공정"].index("WM")
    _edit(first, {(row_a, "202607"): 1.0})
    _save(first)

    _edit(second, {(row_a, "202607"): 9.0})
    next(button for button in second.button if button.label == MANUAL_SAVE_BUTTON).click()
    pressed = second._tree.get_widget_states()
    second.run()
    assert any("다른 사용자가 먼저" in item.value for item in second.error)
    second.session_state[MANUAL_BASE_VERSION_KEY] = 0
    second._run(widget_state=pressed)
    assert not second.exception, [element.message for element in second.exception]
    assert any("다른 사용자가 먼저" in item.value for item in second.error)
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 1
    # 그 회차의 표는 거부된 9.0 이 아니라 남이 저장한 1.0 이다.
    assert _drawn_version(second) == 1
    assert _editor_values(second)["202607"][row_a] == pytest.approx(1.0)

    # 거부 표지의 창이 지났다 — 그 표에 새 값을 치고 한 번 누른 저장이다.
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    _edit(second, {(1 - row_a, "202608"): 0.5}, version=_drawn_version(second))
    second = _save(second)

    assert not any(item.value == MANUAL_UNCHANGED_MESSAGE for item in second.info)
    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version) == (((B, 202608, 0.5), (A, 202607, 1.0)), 2)


def test_another_sessions_save_redraws_the_table_from_the_new_version(tmp_path: Path) -> None:
    """남이 저장하면 다음 회차(제출 아님)는 새 key 로 그 저장본을 그린다 — 보내지 않은 편집이 남의
    칸을 가린 채 본 version 만 최신으로 오르지 않는다(2026-10-27 리뷰 samecell)."""
    path = tmp_path / "equipment.duckdb"
    first, second = _app(path), _app(path)
    assert manual_editor_key(0) in _editor_id(second)
    row_a = _editor_values(first)["공정"].index("WM")

    _edit(first, {(row_a, "202607"): 12.0})
    _save(first)
    # 둘째 세션은 v0 표에 적어 둔 칸이 있었다(보내지 않음). 탭 왕복 같은 회차 한 번이 돈다.
    _edit(second, {(row_a, "202607"): 1.0})
    second.run()
    assert not second.exception
    assert manual_editor_key(1) in _editor_id(second)
    assert _editor_values(second)["202607"][row_a] == pytest.approx(12.0)
    assert any("공용 버전 v1" in item.value for item in second.caption)

    # 그 화면에서 누른 저장은 v1 위에서 새로 적은 것만 싣는다 — 첫 세션의 칸을 몰래 덮지 않는다.
    _edit(second, {(1 - row_a, "202608"): 0.5}, version=1)
    _save(second)
    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version) == (((B, 202608, 0.5), (A, 202607, 12.0)), 2)


def test_the_second_press_of_a_refused_press_redraws_the_latest_so_the_next_press_saves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """남의 저장에 거부된 누름의 둘째 누름(held)이 거부 뒤 회차를 끊었을 때 — 그 회차는 본
    version 을 최신으로 적으므로 칸도 최신 key 로 그린다. 옛 key(본 값 v0)로 그리면 거부된 옛 편집이
    선 채 남고, 그 위에 친 칸은 다음 누름의 최신 key 위젯에 닿지 않아 「바뀐 것이 없습니다」 로
    버려졌다(2026-11-02 E2E — 둘째 누름 간격 0.13 ~ 0.23초)."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 3600.0)
    path = tmp_path / "equipment.duckdb"
    app, other = _app(path), _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    # 남이 v0 위에서 다른 칸을 저장한다(v1).
    _edit(other, {(1 - row_a, "202608"): 0.5})
    _save(other)
    # 이 화면은 v0 표에 적어 둔 칸(보내지 않음)으로 누른다 — 거부된다.
    _edit(app, {(row_a, "202607"): 9.0})
    app = _save(app)
    assert any("다른 사용자가 먼저" in item.value for item in app.error)

    # 둘째 누름이 거부 뒤 회차를 본 값을 적기 전에 끊었다 — 본 값은 v0 그대로이고, 브라우저는 옛 v0
    # 표의 편집을 든 채 보낸다.
    app.session_state[MANUAL_BASE_VERSION_KEY] = 0
    _edit(app, {(row_a, "202607"): 9.0})
    app = _save(app)
    errors = [item.value for item in app.error]
    assert len(errors) == 1 and "다른 사용자가 먼저" in errors[0], errors
    assert manual_editor_key(1) in _editor_id(app)
    values = _editor_values(app)
    assert bool(pd.Series(values["202607"], dtype="object").isna().iloc[row_a])
    assert values["202608"][1 - row_a] == pytest.approx(0.5)
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 1

    # 창이 지난 뒤 보이는 표에 새로 친 칸으로 누르면 그 칸이 든다 — 남의 칸도 그대로다.
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    _edit(app, {(row_a, "202608"): 1.25}, version=_drawn_version(app))
    app = _save(app)
    assert not any(item.value == MANUAL_UNCHANGED_MESSAGE for item in infos(app))
    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version) == (((B, 202608, 0.5), (A, 202608, 1.25)), 2)


def test_a_trailing_press_of_the_same_input_repeats_the_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """저장 뒤 새로 그린 표에서 온 같은 입력의 둘째 누름은 「바뀐 것이 없습니다」 가 아니라 성공을
    다시 알린다(2026-10-27 리뷰 dblclick). 창이 지난 같은 입력은 전처럼 「바뀐 것이
    없습니다」 다."""
    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 60.0)
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.5})
    _save(app)
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 1

    app = _save(app)
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 1
    assert any("입력 비가동대수를 저장했습니다" in item.value for item in successes(app))
    assert not any(item.value == MANUAL_UNCHANGED_MESSAGE for item in infos(app))

    monkeypatch.setattr(write_guard, "TRAILING_PRESS_SECONDS", 0.0)
    app = _save(app)
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 1
    assert any(item.value == MANUAL_UNCHANGED_MESSAGE for item in infos(app))


def test_an_unchanged_save_writes_nothing(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    app = _save(_app(path))
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 0
    assert any(item.value == MANUAL_UNCHANGED_MESSAGE for item in infos(app))


def test_a_locked_tab_shows_the_reason_and_cannot_save(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    script = _script(path).replace("owner_tab=None,", "owner_tab=None, locked_reason='잠금'")
    app = AppTest.from_string(script, default_timeout=60).run()
    assert not app.exception
    # 자리에는 표지 한 마디, 까닭은 풍선이다 — 표지 풍선과 꺼진 저장 단추(검수표 11/02 equip-44 와
    # 같은 꼴).
    assert not any(item.value == "잠금" for item in infos(app))
    assert any(item.proto.help == "잠금" for item in app.caption)
    save = next(button for button in app.button if button.label == MANUAL_SAVE_BUTTON)
    assert save.disabled and save.help == "잠금"


# ------------------------------------------------------------------ 표 재료(순수)


def test_the_editor_frame_lists_snapshot_processes_then_stored_only_ones() -> None:
    profile = ManualDowntime(rows=(("Gone", 202607, 1.0), (A, 202608, 0.5)), version=2)
    processes, absent = manual_tab_processes([A, B, " ", A], profile)
    assert processes == (B, A, "Gone") and absent == frozenset({"Gone"})
    frame = manual_editor_frame(profile, processes, MONTHS, ProcessLabels(), absent=absent)
    assert frame["공정"].tolist() == [B, A, "Gone (설비 마스터에 없음)"]
    assert frame.loc["Gone", "202607"] == 1.0 and pd.isna(frame.loc[B, "202607"])
    cells = edited_cells(frame, processes, MONTHS)
    assert cells[("Gone", 202607)] == 1.0 and cells[(B, 202608)] is None
    assert len(cells) == len(processes) * len(MONTHS)


def test_the_preference_tab_reads_only_the_period_on_the_sidebar() -> None:
    """Preference 는 조회기간 줄만 세운다 — 시나리오 줄은 Static 대비 일정 탭에서만 선다."""
    spec = AVAILABLE_EQUIPMENT_STATUS
    assert spec.reads_period_only_on(EQUIPMENT_PREFERENCE_TAB)
    assert not spec.reads_common_conditions_on(EQUIPMENT_PREFERENCE_TAB)
    assert not spec.reads_period_only_on(EQUIPMENT_MASTER_TAB)
    assert spec.reads_common_conditions_on(EQUIPMENT_GAP_TAB)
    assert not spec.has_cards_on(EQUIPMENT_PREFERENCE_TAB)


def test_folding_drops_cells_back_to_saved_and_keeps_cells_out_of_view() -> None:
    """초안 접기 — 보인 칸이 저장본과 같아지면(빈칸 · 0 은 같은 빈칸) 빼고, 다르면 두고, 보이지 않는
    칸(조회기간 밖)은 그대로 둔다."""
    draft: dict[tuple[str, int], float | None] = {(A, 202607): 2.0, (A, 202612): 3.0}
    shown = {(A, 202607): 1.5, (B, 202607): 0.0, (B, 202608): None, (A, 202608): 0.25}
    saved = {(A, 202607): 1.5, (B, 202608): 0.5}
    assert _folded(draft, shown, saved) == {
        (A, 202612): 3.0,
        (B, 202608): None,
        (A, 202608): 0.25,
    }


def test_the_month_columns_are_numbers_with_two_decimals(tmp_path: Path) -> None:
    app = _app(tmp_path / "equipment.duckdb")
    frame = next(frame for frame in app.dataframe if MANUAL_EDITOR_KEY in frame.proto.id)
    columns = json.loads(frame.proto.columns)
    assert columns["202607"]["label"] == "26.07"
    assert columns["202607"]["type_config"]["min_value"] == 0
    assert columns["202607"]["type_config"]["format"] == "%.2f"


def test_the_heading_row_carries_the_column_note_and_the_form_has_no_label_row(
    tmp_path: Path,
) -> None:
    """「열 · 생산월 … · 빈칸 = 0 · 모든 설비 시나리오 공용」 은 제목 아래 줄이 아니라 제목
    풍선이고, 조회기간 밖에 저장된 칸은 있을 때만 버전 줄 표지다. 저장자 · 변경 메모 칸은 라벨 줄이
    없고 칸 안 안내 글이 이름을 말한다(2026-11-09 상단 띠 재고 — 페이지 상단 문구 · 여백 최소화)."""
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    assert not any("열 · 생산월" in item.value for item in app.caption)
    (heading,) = [item for item in app.markdown if "월별 비가동대수(입력)" in item.value]
    assert "지금 열: 생산월 26.07–26.08." in str(heading.proto.help)
    assert MANUAL_COLUMNS_HELP in str(heading.proto.help)
    for key, placeholder in (
        (MANUAL_SAVED_BY_KEY, "저장자 · 예: 홍길동"),
        (MANUAL_NOTE_KEY, "변경 메모 · 예: 26.07 PM 1.5대"),
    ):
        field = app.text_input(key=key)
        assert field.placeholder == placeholder
        assert field.proto.label_visibility.value == field.proto.label_visibility.COLLAPSED

    DuckDBEquipmentRepository(path).save_manual_downtime(
        {(A, 202612): 1.0},
        processes=[A],
        months=[202612],
        expected_version=0,
    )
    clear_equipment_repository()
    app = _app(path)
    versions = [item.value for item in app.caption if item.value.startswith("공용 버전 ")]
    assert len(versions) == 1 and " · 조회기간 밖 저장 1칸 · " in versions[0], versions


# ------------------------------------------------------------------ 세션 초안(2026-11-19)


def _draft(app: AppTest) -> dict[tuple[str, int], float | None]:
    held = app.session_state[MANUAL_DRAFT_KEY] if MANUAL_DRAFT_KEY in app.session_state else {}
    return dict(held)


def _leave_and_return(app: AppTest, *, version: int = 0) -> AppTest:
    """다른 화면을 본 회차 하나 뒤 돌아온다 — 편집표 위젯 상태는 그 사이 걷힌다."""
    app.session_state["test_away"] = True
    app.run()
    assert not app.exception, [element.message for element in app.exception]
    key = manual_editor_key(version)
    if key in app.session_state:
        del app.session_state[key]
    app.session_state["test_away"] = False
    app.run()
    assert not app.exception, [element.message for element in app.exception]
    return app


def test_typed_cells_survive_another_screen_and_save_from_the_draft(tmp_path: Path) -> None:
    """적은 칸은 세션 초안이라 다른 화면에 다녀와도(위젯 상태가 걷혀도) 표에 다시 선다 — 그대로
    저장하면 그 값이 남고 초안이 빈다. 저장자 · 메모 칸도 남는다(`persist_state`)."""
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.5})
    app.run()
    assert _draft(app) == {(A, 202607): 1.5}
    app.text_input(key=MANUAL_SAVED_BY_KEY).set_value("홍길동").run()

    app = _leave_and_return(app)
    assert _draft(app) == {(A, 202607): 1.5}
    assert _editor_values(app)["202607"][row_a] == pytest.approx(1.5)
    assert app.text_input(key=MANUAL_SAVED_BY_KEY).value == "홍길동"
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 0

    app = _save(app)
    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version, stored.saved_by) == (((A, 202607, 1.5),), 1, "홍길동")
    assert _draft(app) == {}


def test_typing_a_cell_back_to_its_saved_value_leaves_no_draft(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.5})
    app.run()
    assert _draft(app) == {(A, 202607): 1.5}
    _edit(app, {(row_a, "202607"): None})
    app.run()
    assert _draft(app) == {}


def _told_once_without_a_box(app: AppTest, text: str) -> str:
    """버린 초안 알림이 알림창 · Alarm 표지에만 한 번 실렸고 저장 줄 아래 곁 상자는 없다 — 표지 id.
    그 자리에 고칠 입력이 없는 상태 글이다(설계 규칙 UI-NTF-03 — Space 층 사용의 버린 초안 알림과
    같은 꼴)."""
    assert text not in [item.value for item in app.warning]
    notes = [item.note for item in flashed(app, "warning") if item.value == text and item.note]
    assert [(note["code"], note["origin"]) for note in notes] == [("FL-03", MANUAL_FLASH_KEY)]
    return str(notes[0]["id"])


def test_another_sessions_save_drops_the_draft_and_says_so(tmp_path: Path) -> None:
    """초안이 붙든 version 위에 남이 저장하면 다음 회차는 초안을 버리고 그 수를 알림창 · Alarm
    으로만 알린 뒤(곁 상자 없음) 최신 저장본을 그린다 — 남의 칸 위에 옛 초안을 얹어 보이지 않게
    덮지 않는다."""
    path = tmp_path / "equipment.duckdb"
    mine, other = _app(path), _app(path)
    row_a = _editor_values(mine)["공정"].index("WM")
    _edit(mine, {(row_a, "202607"): 1.5, (1 - row_a, "202608"): 2.0})
    mine.run()
    assert len(_draft(mine)) == 2

    _edit(other, {(row_a, "202607"): 9.0})
    _save(other)
    clear_equipment_repository()
    mine = _leave_and_return(mine)
    assert _draft(mine) == {}
    _told_once_without_a_box(mine, MANUAL_DROPPED_MESSAGE.format(count=2, hidden="", particle="를"))
    assert manual_editor_key(1) in _editor_id(mine)
    assert _editor_values(mine)["202607"][row_a] == pytest.approx(9.0)
    assert mine.session_state[MANUAL_BASE_VERSION_KEY] == 1


def test_the_revert_button_drops_the_draft(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.5})
    app.run()
    assert _draft(app) == {(A, 202607): 1.5}
    next(button for button in app.button if button.label == MANUAL_REVERT_BUTTON).click().run()
    assert not app.exception
    assert _draft(app) == {}
    assert bool(pd.Series(_editor_values(app)["202607"], dtype="object").isna().iloc[row_a])
    assert DuckDBEquipmentRepository(path).load_manual_downtime().version == 0


def test_cells_out_of_the_period_stay_in_the_draft_and_are_not_saved(tmp_path: Path) -> None:
    """조회기간을 바꿔 보이지 않게 된 칸은 초안에 남고(점이 남는다) 저장은 보이는 칸만이다 — 다시
    그 달을 보면 칸이 선다."""
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202608"): 3.0})
    app.run()
    app.session_state["test_months"] = [202607]
    app = _leave_and_return(app)
    assert _draft(app) == {(A, 202608): 3.0}
    assert list(_editor_values(app)) == ["공정", "202607"]

    _edit(app, {(row_a, "202607"): 1.5})
    app = _save(app)
    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version) == (((A, 202607, 1.5),), 1)
    assert _draft(app) == {(A, 202608): 3.0}

    app.session_state["test_months"] = list(MONTHS)
    app.run()
    assert not app.exception
    assert _editor_values(app)["202608"][row_a] == pytest.approx(3.0)
    assert _draft(app) == {(A, 202608): 3.0}


def test_a_browser_cell_edit_is_folded_by_the_callback_before_the_page_draws(
    tmp_path: Path,
) -> None:
    """브라우저가 보낸 칸 편집은 편집표 `on_change` 가 그 회차 첫머리에 초안에 접는다 — `app.py`
    처럼 페이지보다 먼저 센 초안 칸 수가 그 회차에 벌써 1 이다(탭 점 · 변경 칩 · 새로고침 확인이
    한 회차 늦지 않다). 칸을 저장본 값으로 되돌리면 같은 회차에 0 이다."""
    path = tmp_path / "equipment.duckdb"
    app = AppTest.from_string(_script(path), default_timeout=60)
    tables = BrowserTables(app)
    tables.run()
    assert not app.exception
    row_a = _editor_values(app)["공정"].index("WM")

    tables.edit(manual_editor_key(0), row_a, "202607", 1.5)
    tables.run()
    assert not app.exception
    assert app.session_state["count_before_page"] == 1
    assert _draft(app) == {(A, 202607): 1.5}

    tables.edit(manual_editor_key(0), row_a, "202607", None)
    tables.run()
    assert app.session_state["count_before_page"] == 0
    assert _draft(app) == {}


def test_an_edit_sent_with_the_press_that_leaves_the_screen_is_kept(tmp_path: Path) -> None:
    """칸을 고친 직후 다른 화면으로 옮긴 회차 — 표를 그리지 않는 회차에도 그 회차 첫머리의
    `on_change` 가 칸을 초안에 접어 두어 돌아오면 그 칸이 선다."""
    path = tmp_path / "equipment.duckdb"
    app = AppTest.from_string(_script(path), default_timeout=60)
    tables = BrowserTables(app)
    tables.run()
    row_a = _editor_values(app)["공정"].index("WM")

    tables.edit(manual_editor_key(0), row_a, "202608", 2.25)
    app.session_state["test_away"] = True
    tables.run()
    assert not app.exception
    assert not [frame for frame in app.dataframe if MANUAL_EDITOR_KEY in frame.proto.id]
    assert _draft(app) == {(A, 202608): 2.25}

    app.session_state["test_away"] = False
    tables.run()
    assert not app.exception
    assert app.session_state["count_before_page"] == 1
    assert _editor_values(app)["202608"][row_a] == pytest.approx(2.25)


def test_another_save_under_a_mounted_editor_drops_the_typed_cells_with_their_count(
    tmp_path: Path,
) -> None:
    """표가 떠 있는 채 남이 저장하면 다음 회차(아무 조작)가 브라우저에 남은 칸 편집까지 버리고
    최신을 그린다 — 버린 칸 수를 알림창 · Alarm 으로만 알리고, 다음 회차의 표는 새 위젯이라 옛
    편집이 다시 접히지 않는다."""
    path = tmp_path / "equipment.duckdb"
    app = AppTest.from_string(_script(path), default_timeout=60)
    tables = BrowserTables(app)
    tables.run()
    row_a = _editor_values(app)["공정"].index("WM")
    tables.edit(manual_editor_key(0), row_a, "202607", 1.5)
    tables.edit(manual_editor_key(0), 1 - row_a, "202608", 0.5)
    tables.run()
    assert _draft(app) == {(A, 202607): 1.5, (B, 202608): 0.5}

    DuckDBEquipmentRepository(path).save_manual_downtime(
        {(A, 202607): 9.0}, processes=[A], months=[202607], expected_version=0
    )
    clear_equipment_repository()
    tables.run()
    assert not app.exception
    _told_once_without_a_box(app, MANUAL_DROPPED_MESSAGE.format(count=2, hidden="", particle="를"))
    assert _draft(app) == {}
    assert manual_editor_key(1) in _editor_id(app)
    assert _editor_values(app)["202607"][row_a] == pytest.approx(9.0)

    tables.run()
    assert not app.exception
    assert _draft(app) == {}
    assert app.session_state["count_before_page"] == 0


def test_the_run_that_drops_the_draft_clears_the_dot_and_chip_count_in_the_same_run(
    tmp_path: Path,
) -> None:
    """남의 저장이 초안을 버린 회차는 앱 머리(화면 탭 점 · 변경 칩 · ③ 탭 점 — 페이지보다 먼저 센
    초안 칸 수)도 그 회차에 걷는다(2026-11-19 E2E e3-D1 — 버림 경고와 빈 표가 선 회차에 점 · 「변경
    1」 칩이 남고 한 번 더 움직여야 걷혔다). 버린 회차는 한 번 다시 돌아 머리를 새 수로 그리고, 버림
    경고는 그 다시 돈 회차에 알림창 · Alarm 으로 한 번 선다. 다음 회차는 다시 돌지 않고 새로 내지도
    않는다."""
    path = tmp_path / "equipment.duckdb"
    app = AppTest.from_string(_script(path), default_timeout=60)
    tables = BrowserTables(app)
    tables.run()
    row_a = _editor_values(app)["공정"].index("WM")
    tables.edit(manual_editor_key(0), row_a, "202607", 1.5)
    tables.run()
    assert app.session_state["count_before_page"] == 1

    DuckDBEquipmentRepository(path).save_manual_downtime(
        {(A, 202608): 9.0}, processes=[A], months=[202608], expected_version=0
    )
    clear_equipment_repository()
    tables.run()
    assert not app.exception
    assert _draft(app) == {}
    assert app.session_state["count_before_page"] == 0
    dropped = MANUAL_DROPPED_MESSAGE.format(count=1, hidden="", particle="를")
    told = _told_once_without_a_box(app, dropped)

    tables.run()
    assert not app.exception
    assert app.session_state["count_before_page"] == 0
    assert dropped not in [item.value for item in app.warning]
    # 다음 회차는 새로 내지 않는다(끊긴 회차 대비로 다시 보내는 표지는 같은 id 다).
    assert {item.note["id"] for item in flashed(app, "warning") if item.note} <= {told}


# ------------------------------------------- 버린 칸 수 · 표 없는 화면의 초안(2026-11-19)


def test_a_refused_save_says_how_many_typed_cells_it_dropped_including_hidden_ones(
    tmp_path: Path,
) -> None:
    """저장을 누른 회차가 남의 저장에 지면 초안을 모두 버린다 — 조회기간 밖이라 보이지 않던 칸까지.
    거부 글 끝에 버린 칸 수와 그 가운데 보이지 않던 칸 수를 붙인다(저장 아닌 회차의 버림 알림과
    같이 말없이 버리지 않는다 — 설계 규칙 UI-STA-05). 「되돌리기」 풍선도 숨은 칸 수를 말한다."""
    path = tmp_path / "equipment.duckdb"
    mine, other = _app(path), _app(path)
    row_a = _editor_values(mine)["공정"].index("WM")
    _edit(mine, {(row_a, "202608"): 3.0})
    mine.run()
    mine.session_state["test_months"] = [202607]
    mine = _leave_and_return(mine)
    assert _draft(mine) == {(A, 202608): 3.0}
    revert = next(button for button in mine.button if button.label == MANUAL_REVERT_BUTTON)
    assert MANUAL_REVERT_HIDDEN_HELP.format(hidden=1) in str(revert.help)

    _edit(other, {(row_a, "202607"): 9.0})
    _save(other)
    _edit(mine, {(row_a, "202607"): 1.5})
    mine = _save(mine)

    errors = [str(item.value) for item in mine.error]
    tail = MANUAL_REFUSED_DROPPED_TAIL.format(
        count=2, hidden=MANUAL_HIDDEN_NOTE.format(hidden=1), particle="를"
    )
    assert any("다른 사용자가 먼저" in error and error.endswith(tail) for error in errors), errors
    assert len(errors) == 1, errors
    assert _draft(mine) == {}
    stored = DuckDBEquipmentRepository(path).load_manual_downtime()
    assert (stored.rows, stored.version) == (((A, 202607, 9.0),), 1)


def test_the_dropped_texts_read_the_same_with_and_without_hidden_cells() -> None:
    """버린 칸 수 글의 조사는 괄호 메모가 아니라 그 앞 「n개」 에 붙는다 — 숨은 칸 메모가 끼어도
    「…개(…)를」 이다(글은 2026-11-19 처음 판 그대로 — 조사 그물이 괄호 메모 자리를 값으로 읽어
    조사를 「n개」 의 끝소리로 고르게 바꿨다)."""
    visible = frozenset({(A, 202607)})
    shown = {(A, 202607): 1.0, (B, 202607): 2.0}
    assert dropped_text(MANUAL_DROPPED_MESSAGE, shown, frozenset(shown)) == (
        "다른 사용자가 입력 비가동을 저장해 저장하지 않은 칸 2개를 버렸습니다 — 최신 저장본을 "
        "다시 그렸습니다."
    )
    assert dropped_text(MANUAL_DROPPED_MESSAGE, shown, visible) == (
        "다른 사용자가 입력 비가동을 저장해 저장하지 않은 칸 2개(지금 표에 보이지 않는 1칸 포함)를 "
        "버렸습니다 — 최신 저장본을 다시 그렸습니다."
    )
    assert dropped_text(MANUAL_REFUSED_DROPPED_TAIL, shown, visible) == (
        " 저장하지 않은 칸 2개(지금 표에 보이지 않는 1칸 포함)를 버렸습니다."
    )


def test_a_grade_that_cannot_edit_keeps_the_draft_without_counting_it(tmp_path: Path) -> None:
    """입력 비가동을 고칠 수 없는 화면 등급(개발자의 「이 등급으로 보기 → 열람」 포함)은 읽기 표만
    그린다 — 초안을 버리지 않고 점 · 칩도 세지 않는다. 고칠 수 있는 등급으로 돌아오면 칸이 다시
    얹히고 수도 다시 선다."""
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.5})
    app.run()
    # 시험은 위젯 값을 직접 적어 콜백이 돌지 않는다 — 본문이 접은 초안을 다음 회차 첫머리가 센다.
    app.run()
    assert app.session_state["count_before_page"] == 1

    app.session_state["test_viewer"] = True
    app.run()
    assert not app.exception
    assert app.session_state["count_before_page"] == 0
    assert _draft(app) == {(A, 202607): 1.5}
    assert not [button for button in app.button if button.label == MANUAL_REVERT_BUTTON]

    app.session_state["test_viewer"] = False
    app = _leave_and_return(app)
    assert app.session_state["count_before_page"] == 1
    assert _editor_values(app)["202607"][row_a] == pytest.approx(1.5)


def test_a_screen_without_cells_offers_to_drop_a_leftover_draft(tmp_path: Path) -> None:
    """공정이 없는 설비 시나리오로 옮겨 표가 서지 않아도(「넣을 칸이 없습니다」) 남은 초안을 버릴
    「되돌리기」 가 선다 — 점 · 칩이 말하는 칸을 그 화면에서 지울 수 있다. 초안이 없으면 서지
    않는다."""
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    row_a = _editor_values(app)["공정"].index("WM")
    _edit(app, {(row_a, "202607"): 1.5})
    app.run()

    app.session_state["test_processes"] = []
    app = _leave_and_return(app)
    assert any(str(item.value) == "넣을 칸이 없습니다." for item in app.caption)
    assert app.session_state["count_before_page"] == 1
    next(button for button in app.button if button.label == MANUAL_REVERT_BUTTON).click().run()
    assert not app.exception
    assert _draft(app) == {}
    assert app.session_state["count_before_page"] == 0
    assert not [button for button in app.button if button.label == MANUAL_REVERT_BUTTON]


# ------------------------------------------- 머리 글은 있나 없나만(2026-11-20 사용자 결정)

_HEAD_ON = (
    {AVAILABLE_EQUIPMENT_STATUS.path: "저장하지 않은 입력 비가동"},
    [("입력 비가동 저장 안 함", "입력 비가동 미저장")],
)
_HEAD_OFF: tuple[dict[str, str], list[tuple[str, str]]] = ({}, [])


def _step(app: AppTest, tables: BrowserTables) -> tuple[int, object]:
    """브라우저 조작 하나 — 그 조작으로 스크립트가 돈 수와 그 회차 머리 글."""
    before = int(app.session_state["test_runs"])
    tables.run()
    assert not app.exception, [element.message for element in app.exception]
    return int(app.session_state["test_runs"]) - before, app.session_state["head_before_page"]


def test_the_head_changes_only_on_the_first_edit_and_the_last_revert_without_extra_runs(
    tmp_path: Path,
) -> None:
    """머리 글(화면 탭 점 풍선 · 변경 칩)은 칸 수를 싣지 않는다 — 첫 칸을 고친 회차에 서고, 둘째
    칸 · 하나를 되돌린 회차에는 그대로이며, 마지막 칸을 되돌린 회차에 걷힌다. 어느 편집도 앱 전체를
    한 번 더 돌리지 않는다(칸마다 스크립트 한 번)."""
    path = tmp_path / "equipment.duckdb"
    app = AppTest.from_string(_script(path), default_timeout=60)
    app.session_state["test_head"] = True
    tables = BrowserTables(app)
    tables.run()
    assert not app.exception
    assert app.session_state["head_before_page"] == _HEAD_OFF
    row_a = _editor_values(app)["공정"].index("WM")

    tables.edit(manual_editor_key(0), row_a, "202607", 1.5)
    assert _step(app, tables) == (1, _HEAD_ON)
    tables.edit(manual_editor_key(0), 1 - row_a, "202608", 0.5)
    assert _step(app, tables) == (1, _HEAD_ON)
    assert app.session_state["count_before_page"] == 2
    tables.edit(manual_editor_key(0), row_a, "202607", None)
    assert _step(app, tables) == (1, _HEAD_ON)
    tables.edit(manual_editor_key(0), 1 - row_a, "202608", None)
    assert _step(app, tables) == (1, _HEAD_OFF)
    assert _draft(app) == {}


def test_an_own_save_cut_short_with_hidden_cells_left_does_not_rerun_and_still_says_saved(
    tmp_path: Path,
) -> None:
    """저장한 첫 회차가 뒷정리 전에 끊긴 제 저장(`_settle_draft` — 제 저장 짝이 있다)은 보이는 칸만
    초안에서 빼고 조회기간 밖이라 보이지 않는 칸은 남긴다. 머리는 칸 수를 싣지 않아 「있음」
    그대로라 앱 전체를 다시 돌지 않고, 성공 알림은 그 회차의 알림 칸이 낸다."""
    path = tmp_path / "equipment.duckdb"
    app = _app(path)
    app.session_state["test_months"] = [202607]
    app.session_state[MANUAL_DRAFT_KEY] = {(A, 202607): 1.5, (A, 202608): 3.0}
    app.session_state[MANUAL_BASE_VERSION_KEY] = 0
    stored = DuckDBEquipmentRepository(path).save_manual_downtime(
        {(A, 202607): 1.5}, processes=[A], months=[202607], expected_version=0
    )
    assert stored == 1
    app.session_state[PROFILE_SAVES_KEY] = {MANUAL_SAVE_NAME: (0, 1)}
    clear_equipment_repository()
    before = int(app.session_state["test_runs"])
    app.run()

    assert not app.exception, [element.message for element in app.exception]
    assert int(app.session_state["test_runs"]) - before == 1
    assert _draft(app) == {(A, 202608): 3.0}
    assert MANUAL_SAVED_MESSAGE in [item.value for item in successes(app)]
    assert app.session_state[MANUAL_BASE_VERSION_KEY] == 1

    before = int(app.session_state["test_runs"])
    app.run()
    assert not app.exception
    assert int(app.session_state["test_runs"]) - before == 1
    assert app.session_state["count_before_page"] == 1
    assert _draft(app) == {(A, 202608): 3.0}


def test_another_save_dropping_every_cell_reruns_once_to_clear_the_head(tmp_path: Path) -> None:
    """남의 저장이 초안을 모두 버린 회차는 머리가 「있음」 에서 「없음」 으로 바뀌어 앱 전체를 한 번
    더 돈다 — 다시 돈 회차의 머리는 걷혀 있다."""
    path = tmp_path / "equipment.duckdb"
    app = AppTest.from_string(_script(path), default_timeout=60)
    app.session_state["test_head"] = True
    tables = BrowserTables(app)
    tables.run()
    row_a = _editor_values(app)["공정"].index("WM")
    tables.edit(manual_editor_key(0), row_a, "202607", 1.5)
    assert _step(app, tables) == (1, _HEAD_ON)

    DuckDBEquipmentRepository(path).save_manual_downtime(
        {(A, 202608): 9.0}, processes=[A], months=[202608], expected_version=0
    )
    clear_equipment_repository()
    assert _step(app, tables) == (2, _HEAD_OFF)
