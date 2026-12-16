# Purpose: Space FAB 「설비 찾기」 칸 · 후보 · 층 열기 · 도면 맞춤 신호 · 도면 밖 알림을 검사한다.

"""2026-11-27 사용자 요청 — Space 현황 FAB 전체 첫 화면에 설비명 찾기 칸을 두고, 친 글로 비슷한
설비명을 띄워 하나를 고르면 그 설비가 있는 자리로 옮긴다. 2026-12-08 사용자 요청으로 칸은 사이드바
「Space 도면」 상자에서 FAB 도면 머리(도구 줄 제목 오른쪽 · 확대 묶음 왼쪽)로 옮겼다.

- 칸은 FAB 도면(보기 · 배치 편집) 편집기 JS 의 것이고 후보는 data `find` 다 — FAB 블록 · 층
  목록 대수와 같은 표에서 층이 정해진 설비명(층 미정은 열 층이 없어 뺀다)과 그 층 이름. 층 상세 ·
  사이드바 상자에는 없다.
- 고르면 브라우저가 `find` 를 보내고 콜백이 그 층을 연다(층 사용 초안 규칙은 블록 열기와 같다 —
  같은 확인 창의 답 `discard`). **열었을 때만** 도면에 선 호기면 맞춤 대상을 두고, 그 층 상세를
  처음 그리는 회차가 도면 data `focus` ``{"id", "token"}`` 로 한 번 싣는다 — 뒤 회차 · FAB 에 갔다
  같은 층을 블록으로 다시 열기에는 없다. 도면에 서지 않은 호기(미배치 · 레이아웃 제외 · 기준일에
  도면 이탈)면 층을 열고 알림창 한 마디다. 칸은 브라우저가 고를 때마다 비운다.
- 거름(`// <unit-find>` — Streamlit 고르기 칸 기본 퍼지를 옮김)과 맞춤 판정(`// <search-focus>`)은
  `editor.js` 구획을 node 로 떼어 돌리고(node·bun 이 없으면 건너뛰고 CI 에서는 실패), 거는 자리 ·
  키 · 확인 창 · 잠금은 자산 글자로 붙잡는다. 실제 칸 · 확대는 브라우저로 본다.

AppTest 는 JS 를 못 돌린다 — `_EDITOR` 를 대역으로 바꿔 받은 data 를 적고, 블록 누르기 · 찾기는
`navigate` · `find` 를 세션에 넣고 콜백을 부른다(대역은 그리는 자리에서 부르므로 층 상세는 다음
회차에 선다).
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from alert_marks import flashed
from streamlit.testing.v1 import AppTest
from test_equipment_availability import _baseline, _downtime
from test_equipment_pages import PROJECT_ROOT, _page_script
from test_space_layout_edit import _master
from test_space_module_group import _node
from test_space_shortening_layer_page import PLAN_CACHE, _empty_database, _turn_on, _views
from test_space_shortening_layer_page import _app as _sample_app
from test_space_sidebar_box import _box, _box_order

from capa_simulation.components import space_floor_list, space_layout_editor
from capa_simulation.components.space_floor_list import FLOOR_OPEN_CONFIRM
from capa_simulation.components.space_layout import (
    SEARCH_EXCLUDED,
    SEARCH_EXITED,
    SEARCH_PLACED,
    SEARCH_UNPLACED,
    UnitSearchTarget,
    unit_search_targets,
)
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
JS = (space_layout_editor._ASSETS / "editor.js").read_text(encoding="utf-8")
HTML = (space_layout_editor._ASSETS / "editor.html").read_text(encoding="utf-8")
CSS = (space_layout_editor._ASSETS / "editor.css").read_text(encoding="utf-8")
FOCUS_KEY = "space_status_unit_focus"
PICKED_KEY = "space_status_picked_unit"
AS_OF_KEY = "space_status_as_of"
NAVIGATE_KEY = "test_fake_fab_navigate"
FIND_KEY = "test_fake_fab_find"
HIDDEN_KEY = "test_fake_focus_hidden"
_SEARCH_BLOCK = re.compile(r"// <search-focus>\n(?P<body>.*?)\n\s*// </search-focus>", re.S)
_FIND_BLOCK = re.compile(r"// <unit-find>\n(?P<body>.*?)\n\s*// </unit-find>", re.S)


# ---------------------------------------------------------------- 후보(순수 함수)


def _rows(*rows: tuple[str, str | None, str | None]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["설비명", "동", "층"])


def test_the_candidates_keep_floor_bound_names_in_natural_order_and_the_first_place_wins() -> None:
    """후보는 FAB 의 층이 정해진 설비명(앞뒤 공백을 걷음)이고 자연 정렬이다 — 층 미정 · FAB 밖 층은
    열 층이 없어 빠진다. 같은 이름이 여러 표에 있으면 앞 표(도면 → 미배치 → 레이아웃 제외 → 도면
    이탈)가 이긴다."""
    targets = unit_search_targets(
        placed=_rows(("DEMO-EQ-10", "C1", "1F"), (" DEMO-EQ-2 ", "C1", "2F")),
        unplaced=_rows(("DEMO-TRAY", "C2", "1F"), ("DEMO-FLOATING", None, None)),
        excluded=_rows(("DEMO-OFF", "C1", "1F"), ("DEMO-EQ-10", "C2", "2F")),
        exited=_rows(("DEMO-GONE", "C1", "3F"), ("DEMO-NOWHERE", "C9", "1F")),
    )
    assert list(targets) == ["DEMO-EQ-2", "DEMO-EQ-10", "DEMO-GONE", "DEMO-OFF", "DEMO-TRAY"]
    assert targets["DEMO-EQ-10"] == UnitSearchTarget(("C1", "1F"), SEARCH_PLACED)
    assert targets["DEMO-EQ-2"] == UnitSearchTarget(("C1", "2F"), SEARCH_PLACED)
    assert targets["DEMO-TRAY"].place == SEARCH_UNPLACED
    assert targets["DEMO-OFF"].place == SEARCH_EXCLUDED
    assert targets["DEMO-GONE"] == UnitSearchTarget(("C1", "3F"), SEARCH_EXITED)


def test_a_module_off_the_drawing_leads_to_a_standing_sibling_on_its_floor() -> None:
    """도면에 서지 않은 모듈은 같은 층 도면에 선 형제(자연 정렬 처음)를 `lead` 로 단다 — 도면이 그
    묶음으로 맞춘다. 형제가 다른 층에만 섰거나 없으면 `lead` 가 없다. 낱 호기 · 도면에 선 모듈은
    `group` 도 달지 않는다."""

    def modules(*rows: tuple[str, str, str, str | None]) -> pd.DataFrame:
        return pd.DataFrame(rows, columns=["설비명", "동", "층", "Main 설비"])

    targets = unit_search_targets(
        placed=modules(
            ("DEMO-M1-B", "C1", "1F", "DEMO-M1"),
            ("DEMO-M1-A", "C1", "1F", "DEMO-M1"),
            ("DEMO-M2-A", "C2", "1F", "DEMO-M2"),
            ("DEMO-EQ-01", "C1", "1F", None),
        ),
        unplaced=modules(
            ("DEMO-M1-C", "C1", "1F", "DEMO-M1"), ("DEMO-M2-B", "C1", "1F", "DEMO-M2")
        ),
        excluded=modules(("DEMO-M1-D", "C1", "1F", "DEMO-M1"), ("DEMO-OFF", "C1", "1F", None)),
        exited=modules(("DEMO-M3-A", "C1", "1F", "DEMO-M3")),
    )
    assert targets["DEMO-M1-C"] == UnitSearchTarget(
        ("C1", "1F"), SEARCH_UNPLACED, "DEMO-M1", "DEMO-M1-A"
    )
    assert targets["DEMO-M1-D"].lead == "DEMO-M1-A"
    assert targets["DEMO-M2-B"] == UnitSearchTarget(("C1", "1F"), SEARCH_UNPLACED, "DEMO-M2", None)
    assert targets["DEMO-M3-A"].lead is None
    assert targets["DEMO-M1-A"] == UnitSearchTarget(("C1", "1F"), SEARCH_PLACED)
    assert targets["DEMO-OFF"] == UnitSearchTarget(("C1", "1F"), SEARCH_EXCLUDED)


# ---------------------------------------------------------------- 화면(AppTest)


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """`_EDITOR` 대역 — 받은 data 를 적고, `NAVIGATE_KEY` 가 있으면 FAB 블록을 누른 것처럼
    `on_navigate_change` 를, `FIND_KEY` 가 있으면 FAB 도구 줄 「설비 찾기」 에서 고른 것처럼
    `on_find_change` 를(값에 `epoch` 가 없으면 그린 epoch), `HIDDEN_KEY` 가 있으면 층 보기가 맞출
    호기를 그 날 숨긴 것처럼 `on_focusHidden_change` 를 부른다."""
    recorded: list[dict[str, Any]] = []

    def _stub(**kwargs: Any) -> None:
        import streamlit as st

        data = kwargs["data"]
        recorded.append(data)
        payload = st.session_state.pop(NAVIGATE_KEY, None)
        if payload is not None and data.get("scope") == "fab":
            st.session_state[kwargs["key"]] = {"navigate": {"epoch": data["epoch"], **payload}}
            kwargs["on_navigate_change"]()
        found = st.session_state.pop(FIND_KEY, None)
        if found is not None and data.get("scope") == "fab":
            st.session_state[kwargs["key"]] = {"find": {"epoch": data["epoch"], **found}}
            kwargs["on_find_change"]()
        hidden = st.session_state.pop(HIDDEN_KEY, None)
        if hidden is not None and data.get("mode") == "view" and data.get("scope") == "floor":
            st.session_state[kwargs["key"]] = {"focusHidden": {"epoch": data["epoch"], **hidden}}
            kwargs["on_focusHidden_change"]()

    monkeypatch.setattr(space_layout_editor, "_EDITOR", _stub)
    return recorded


def _fleet() -> pd.DataFrame:
    """C1 1F — EQ-01·EQ-02 · Main 설비 MOD-1 모듈 둘(과 레이아웃표시 N 인 셋째 모듈) · 좌표 없는
    TRAY-01 · 레이아웃표시 N 인 N-01 ·
    기준일 전에 반출을 마친 OUT-01, C1 2F — UP-01, 동 · 층 미정 — FLOAT-01."""
    module = {"Main 설비": "MOD-1", "Xsize": 6, "Ysize": 4}
    return _master(
        {**module, "설비명": "MOD-1A", "X좌표": 60.0, "Y좌표": 10.0},
        {**module, "설비명": "MOD-1B", "X좌표": 66.0, "Y좌표": 10.0},
        {**module, "설비명": "MOD-1C", "레이아웃표시": "N", "X좌표": None, "Y좌표": None},
        {"설비명": "UP-01", "층": "2F"},
        {"설비명": "TRAY-01", "X좌표": None, "Y좌표": None},
        {"설비명": "N-01", "레이아웃표시": "N", "X좌표": 70.0},
        {
            "설비명": "OUT-01",
            "X좌표": 84.0,
            "정지일정": "2026-09-20",
            "반출/이설일정": "2026-10-01",
        },
        {"설비명": "FLOAT-01", "동": None, "층": None, "X좌표": None, "Y좌표": None},
    )


def _open(
    tmp_path: Path,
    *,
    inactive: dict[tuple[str, str], str] | None = None,
    fleet: pd.DataFrame | None = None,
    **query: str,
) -> AppTest:
    database = tmp_path / "space_search.duckdb"
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    repository.save_snapshot(_baseline(), _fleet() if fleet is None else fleet, _downtime())
    if inactive:
        repository.save_floor_states(inactive, expected_version=0, source="test")
    clear_equipment_repository()
    app = AppTest.from_string(_page_script(PAGE, database), default_timeout=90)
    for name, value in query.items():
        app.query_params[name] = value
    return _ok(app.run())


def _ok(app: AppTest) -> AppTest:
    assert not app.exception, [item.message for item in app.exception]
    return app


def _floor_views(calls: list[dict[str, Any]], since: int = 0) -> list[dict[str, Any]]:
    """층 도면(보기 · 배치 편집) data — `since` 번째 부름부터."""
    return [data for data in calls[since:] if data.get("scope") == "floor"]


def _search(app: AppTest, name: str, *, discard: bool = False) -> AppTest:
    """FAB 도구 줄 칸에서 고른다 — 콜백은 FAB 도면을 그리는 자리에서 돌아 층 상세는 다음 회차다."""
    app.session_state[FIND_KEY] = {"name": name, "discard": discard}
    _ok(app.run())
    return _ok(app.run())


def _fab_find(calls: list[dict[str, Any]]) -> dict[str, Any]:
    """마지막 FAB 도면(보기 · 편집) data 의 `find`."""
    fab = [data for data in calls if data.get("scope") == "fab"]
    assert fab, "FAB 도면을 그리지 않았습니다"
    return dict(fab[-1]["find"])


def _find_names(calls: list[dict[str, Any]]) -> list[str]:
    return [str(unit[0]) for unit in _fab_find(calls)["units"]]


def _short(shown: Any) -> str:
    """표지 알림의 알림창 짧은 글(`alerts.short_text` — 60자 말줄임)."""
    return str((shown.note or {}).get("short", ""))


def _focuses(calls: list[dict[str, Any]], since: int = 0) -> list[dict[str, Any]]:
    return [data["focus"] for data in _floor_views(calls, since) if "focus" in data]


def test_the_search_rides_the_fab_drawing_head_and_not_the_sidebar_box(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """후보는 FAB 도면 data `find` — 층이 정해진 설비명(층 미정 FLOAT-01 은 없다)을 자연 정렬로,
    층 이름은 따로 한 번씩 싣는다(층 열기 확인 창 `{target}`). 사이드바 「Space 도면」 상자에는
    찾기 줄이 없어 자리 줄 바로 다음이 배치 편집 토글이고, 층 상세 도면에는 후보가 없다."""
    app = _open(tmp_path)
    find = _fab_find(calls)
    assert find["floors"] == ["C1 1F", "C1 2F"]
    assert find["units"] == [
        ["EQ-01", 0],
        ["EQ-02", 0],
        ["MOD-1A", 0],
        ["MOD-1B", 0],
        ["MOD-1C", 0],
        ["N-01", 0],
        ["OUT-01", 0],
        ["TRAY-01", 0],
        ["UP-01", 1],
    ]
    order = _box_order(_box(app))
    assert "space_status_unit_search" not in order
    at = order.index("space_status_floor_jump_fab")
    assert order[at + 1] == "space_fab_edit_mode"
    assert not [box for box in app.selectbox if "unit_search" in str(box.key)]

    app.selectbox(key="space_status_floor_jump_fab").set_value("C1 1F")
    _ok(app.run())
    views = _floor_views(calls)
    assert views and all("find" not in view for view in views)


def test_the_find_payload_names_each_floor_once_in_the_order_it_meets_them() -> None:
    """data `find` — 층 이름은 처음 만난 차례로 한 번, 줄은 받은 차례(자연 정렬) 그대로다. 빈
    이름은 버리고 후보가 없으면 빈 목록 둘이다."""
    payload = space_layout_editor._find_payload(
        {"DEMO-A": ("C2", "3F"), "": ("C1", "1F"), "DEMO-B": ("C1", "1F"), "DEMO-C": ("C2", "3F")}
    )
    assert payload == {
        "floors": ["C2 3F", "C1 1F"],
        "units": [["DEMO-A", 0], ["DEMO-B", 1], ["DEMO-C", 0]],
    }
    assert space_layout_editor._find_payload(None) == {"floors": [], "units": []}


def test_a_stale_or_unknown_pick_is_quiet(tmp_path: Path, calls: list[dict[str, Any]]) -> None:
    """그린 epoch 와 다른 값(도면이 다시 서기 전에 고른 옛 칸) · 후보 밖 이름 · 빈 이름은 층을 열지
    않고 맞춤 대상을 두지 않는다."""
    app = _open(tmp_path)
    for payload in (
        {"name": "EQ-01", "discard": False, "epoch": "old"},
        {"name": "NOPE-01", "discard": False},
        {"name": "", "discard": False},
    ):
        app.session_state[FIND_KEY] = payload
        _ok(app.run())
        _ok(app.run())
        assert "space_status_selected_floor" not in app.session_state, payload
        assert FOCUS_KEY not in app.session_state


def test_a_placed_unit_opens_its_floor_and_the_drawing_gets_one_focus(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """도면에 선 호기 — 그 층이 열리고 그 회차 도면에만 `focus` 가 실린다. 다음 회차 · FAB 에 갔다
    같은 층을 블록으로 다시 연 회차에는 없다(다시 맞추지 않는다). 필요 단축을 끈 동안이라 고른
    호기를 파이썬이 쥐지 않는다."""
    app = _open(tmp_path)
    start = len(calls)
    _search(app, "EQ-02")
    assert app.session_state["space_status_selected_building"] == "C1"
    assert app.session_state["space_status_selected_floor"] == "1F"
    assert app.query_params["floor"] == ["C1-1F"]
    views = _floor_views(calls, start)
    assert views and views[0].get("mode") == "view"
    focus = views[0]["focus"]
    assert focus["id"] == "EQ-02" and focus["token"]
    assert _focuses(calls, start) == [focus]
    assert FOCUS_KEY not in app.session_state
    assert PICKED_KEY not in app.session_state
    assert views[-1]["pickToServer"] is False

    start = len(calls)
    _ok(app.run())
    assert _floor_views(calls, start) and not _focuses(calls, start)

    app.button(key="space_status_fab_breadcrumb").click()
    _ok(app.run())
    start = len(calls)
    app.session_state[NAVIGATE_KEY] = {"target": "C1 1F"}
    _ok(app.run())
    _ok(app.run())
    assert app.session_state["space_status_selected_floor"] == "1F"
    assert _floor_views(calls, start) and not _focuses(calls, start)


def test_the_same_name_again_moves_again_with_a_new_token(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """FAB 에 돌아와 같은 설비를 다시 골라도 새 토큰으로 다시 맞춘다(칸은 브라우저가 고를 때마다
    비운다). 모듈은 제 설비명으로 찾는다(브라우저가 묶음째 맞춘다)."""
    app = _open(tmp_path)
    start = len(calls)
    _search(app, "MOD-1B")
    first = _focuses(calls, start)
    assert [focus["id"] for focus in first] == ["MOD-1B"]

    app.button(key="space_status_fab_breadcrumb").click()
    _ok(app.run())
    start = len(calls)
    _search(app, "MOD-1B")
    again = _focuses(calls, start)
    assert [focus["id"] for focus in again] == ["MOD-1B"]
    assert again[0]["token"] != first[0]["token"]


@pytest.mark.parametrize(
    ("name", "why"),
    [
        ("TRAY-01", "미배치(좌표 없음)"),
        ("N-01", "레이아웃 제외"),
        ("OUT-01", "반출/이설 마침"),
    ],
)
def test_a_unit_off_the_drawing_opens_its_floor_and_says_why_in_the_alarm(
    tmp_path: Path, calls: list[dict[str, Any]], name: str, why: str
) -> None:
    """도면에 서지 않은 호기 — 그 층은 열고 맞추지 않으며, 알림창 · Alarm 에 안내 한 마디(무엇을 ·
    어디서 · 까닭 — 까닭이 이름 · 층 바로 뒤라 알림창 짧은 글에 남는다)다. 버튼 곁 칸에는 그리지
    않는다."""
    app = _open(tmp_path)
    start = len(calls)
    _search(app, name)
    assert app.session_state["space_status_selected_floor"] == "1F"
    assert _floor_views(calls, start) and not _focuses(calls, start)
    # 표지 글은 마크다운 원문이다 — 이름의 구두점 막음(`\\-`)을 걷고 읽는다.
    notes = [note.value.replace("\\", "") for note in flashed(app, "info")]
    assert any(f"「{name}」 C1 1F · " in note and why in note for note in notes), notes
    assert any(why in _short(note) for note in flashed(app, "info")), notes
    assert not app.info


def test_a_module_off_the_drawing_fits_its_standing_bundle_and_says_so(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """도면에 서지 않은 모듈(레이아웃표시 N 인 MOD-1C)은 층을 열고 같은 층 도면에 선 형제(MOD-1A)로
    맞춰 그 묶음을 보이며, 알림창 한 마디가 그 묶음으로 맞췄다고 말한다 — Main 설비 이름은 맨 끝
    괄호라 긴 이름에 짧은 글이 잘려도 「묶음으로 맞춤」 은 남는다."""
    app = _open(tmp_path)
    start = len(calls)
    _search(app, "MOD-1C")
    assert app.session_state["space_status_selected_floor"] == "1F"
    assert [focus["id"] for focus in _focuses(calls, start)] == ["MOD-1A"]
    notes = [note.value.replace("\\", "") for note in flashed(app, "info")]
    assert any(
        "「MOD-1C」 C1 1F · 레이아웃 제외 · 묶음으로 맞춤(Main 설비 「MOD-1」)" in note
        for note in notes
    ), notes


def test_a_long_module_name_keeps_the_bundle_word_in_the_alarm_short_text(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """이름이 길어 알림창 짧은 글(60자)이 잘려도 까닭과 「묶음으로 맞춤」 은 남는다 — Main 설비
    이름만 잘린다(설계 규칙 UI-NTF-06)."""
    module = {"Main 설비": "DEMO-MODULE-LONG-01", "Xsize": 6, "Ysize": 4}
    app = _open(
        tmp_path,
        fleet=_master(
            {**module, "설비명": "DEMO-MODULE-LONG-01A", "X좌표": 60.0, "Y좌표": 10.0},
            {
                **module,
                "설비명": "DEMO-MODULE-LONG-01C",
                "레이아웃표시": "N",
                "X좌표": None,
                "Y좌표": None,
            },
        ),
    )
    _search(app, "DEMO-MODULE-LONG-01C")
    shorts = [_short(note) for note in flashed(app, "info")]
    assert any(
        short.startswith("「DEMO-MODULE-LONG-01C」 C1 1F · 레이아웃 제외 · 묶음으로 맞춤")
        and short.endswith("…")
        for short in shorts
    ), shorts


def test_the_search_works_while_the_fab_layout_is_being_edited(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """FAB 배치 편집기 도구 줄에도 같은 후보로 서고, 고르면 그 층이 열려 첫 회차 도면이 맞춘다
    (FAB 편집 토글은 층에서 걷혀 층은 보기로 선다). 적용하지 않은 편집이 있는 동안의 잠금은
    브라우저 몫이다(자산 글자 시험)."""
    app = _open(tmp_path)
    app.toggle(key="space_fab_edit_mode").set_value(True)
    _ok(app.run())
    editor = [data for data in calls if data.get("scope") == "fab" and data.get("mode") != "view"]
    assert editor and "EQ-01" in [unit[0] for unit in editor[-1]["find"]["units"]]
    start = len(calls)
    _search(app, "EQ-01")
    assert app.session_state["space_status_selected_floor"] == "1F"
    views = _floor_views(calls, start)
    assert views[0].get("mode") == "view"
    assert [focus["id"] for focus in _focuses(calls, start)] == ["EQ-01"]


def _exiting_fleet(today: date) -> pd.DataFrame:
    """C1 1F — 오늘 뒤 30일에 반출하는 SOON-OUT · 오늘 앞 30일에 반출을 마친 PAST-OUT."""
    return _master(
        {
            "설비명": "SOON-OUT",
            "X좌표": 60.0,
            "정지일정": (today + timedelta(days=20)).isoformat(),
            "반출/이설일정": (today + timedelta(days=30)).isoformat(),
        },
        {
            "설비명": "PAST-OUT",
            "X좌표": 80.0,
            "정지일정": (today - timedelta(days=40)).isoformat(),
            "반출/이설일정": (today - timedelta(days=30)).isoformat(),
        },
    )


def _drawn(view: dict[str, Any], name: str) -> bool:
    """그 도면이 그 기준일(`asOf`)에 그리는 호기인가 — 브라우저 `unitState` 의 보임(도면 이탈일
    없음 또는 기준일 < 도면 이탈일)."""
    item = next((item for item in view["items"] if item.get("id") == name), None)
    return item is not None and (item.get("exitOn") is None or view["asOf"] < item["exitOn"])


@pytest.mark.parametrize("fab_edit", [False, True])
@pytest.mark.parametrize(("shift", "name"), [(60, "SOON-OUT"), (-60, "PAST-OUT")])
def test_the_search_judges_a_unit_on_the_day_the_opened_floor_draws(
    tmp_path: Path, calls: list[dict[str, Any]], fab_edit: bool, shift: int, name: str
) -> None:
    """색 기준 「필요 단축」 이면 연 층은 오늘로 선다 — FAB 배치 편집 중(필요 단축이 쉬어 FAB 은
    세션 기준일)에 찾아도 후보의 자리 · 알림 날은 연 층이 그릴 날이다. 맞춤은 그 도면이 그 날
    그리는 호기에만 실리고, 그 날 빠진 호기는 그 날로 알린다(세션 기준일은 반출일 너머)."""
    today = date.today()
    app = _open(tmp_path, fleet=_exiting_fleet(today))
    app.session_state[AS_OF_KEY] = today + timedelta(days=shift)
    _turn_on(_ok(app.run()))
    if fab_edit:
        app.toggle(key="space_fab_edit_mode").set_value(True)
        _ok(app.run())
    assert name in _find_names(calls)
    start = len(calls)
    _search(app, name)
    views = _floor_views(calls, start)
    assert views[0]["asOf"] == today.isoformat()
    drawn = _drawn(views[0], name)
    assert drawn is (name == "SOON-OUT")
    assert [focus["id"] for focus in _focuses(calls, start)] == ([name] if drawn else [])
    notes = [note.value.replace("\\", "") for note in flashed(app, "info")]
    if drawn:
        assert not notes, notes
    else:
        assert any(f"{today.isoformat()}" in note and "반출/이설" in note for note in notes), notes
        assert PICKED_KEY not in app.session_state


def test_a_unit_the_drawing_hides_that_day_is_said_in_the_alarm(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """그 날 도면에 숨은 호기(겹친 반입 예정 — 파이썬은 겹침을 모른다)는 브라우저가 맞추지 않고
    `focusHidden` 을 보내면 알림창 · Alarm 안내 한 마디다(무엇을 · 어디서 · 까닭). 옛 epoch 값 ·
    토큰 없는 값은 버린다."""
    app = _open(tmp_path)
    _search(app, "EQ-01")
    today = date.today().isoformat()
    app.session_state[HIDDEN_KEY] = {"id": "EQ-01", "token": "t", "covered": True}
    _ok(app.run())
    _ok(app.run())
    notes = [note.value.replace("\\", "") for note in flashed(app, "info")]
    assert any(f"「EQ-01」 C1 1F · {today}에 겹쳐 숨긴 반입 예정" in note for note in notes), notes
    assert not app.info

    for stale in ({"id": "EQ-02", "token": "t", "epoch": "old"}, {"id": "EQ-02"}):
        app.session_state[HIDDEN_KEY] = stale
        _ok(app.run())
        _ok(app.run())
        assert not any("「EQ-02」" in note.value for note in flashed(app, "info"))


def test_an_inactive_floor_still_opens_and_takes_the_focus(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """비활성 층도 연다(층 목록 표 「비활성 층」 길과 같다 — 배너가 말한다)."""
    app = _open(tmp_path, inactive={("C1", "2F"): "UNUSED"})
    assert "UP-01" in _find_names(calls)
    start = len(calls)
    _search(app, "UP-01")
    assert app.session_state["space_status_selected_floor"] == "2F"
    assert [focus["id"] for focus in _focuses(calls, start)] == ["UP-01"]
    assert any("비활성 층" in str(item.value) for item in app.caption)


def test_a_refused_open_leaves_no_focus(
    tmp_path: Path, calls: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """층 열기가 거절된 고르기(층 사용 초안이 있는데 확인 창 글이 data 에 닿기 전 고른 값 — 거름
    `floor_open_allowed` 가 거짓)는 층을 열지 않고 맞춤 대상 · 고른 호기를 남기지 않는다."""
    asked: list[tuple[tuple[str, str], bool]] = []

    def _refuse(target: tuple[str, str], *, discard: bool) -> bool:
        asked.append((target, discard))
        return False

    monkeypatch.setattr(space_floor_list, "floor_open_allowed", _refuse)
    app = _open(tmp_path)
    start = len(calls)
    _search(app, "EQ-01")
    assert asked == [(("C1", "1F"), False)]
    assert "space_status_selected_floor" not in app.session_state
    assert FOCUS_KEY not in app.session_state and PICKED_KEY not in app.session_state
    assert not _floor_views(calls, start)


def test_the_search_asks_like_a_block_while_a_floor_draft_waits(
    tmp_path: Path, calls: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """층 사용 편집 초안이 있는 동안은 블록 열기와 같은 확인 창 글이 FAB 도면 data 에 실리고(설계
    규칙 UI-STA-02 · UI-NTF-09), 「확인」 을 받은 고르기(`discard`)만 연다 — 묻지 않고 온 값은
    초안을 두고 열지 않는다."""
    monkeypatch.setattr(space_floor_list, "floor_state_draft_pending", lambda: True)
    app = _open(tmp_path)
    fab = [data for data in calls if data.get("scope") == "fab"]
    assert fab[-1]["openConfirm"] == FLOOR_OPEN_CONFIRM and "{target}" in FLOOR_OPEN_CONFIRM

    _search(app, "EQ-01")
    assert "space_status_selected_floor" not in app.session_state
    start = len(calls)
    _search(app, "EQ-01", discard=True)
    assert app.session_state["space_status_selected_floor"] == "1F"
    assert [focus["id"] for focus in _focuses(calls, start)] == ["EQ-01"]


def test_the_layout_editor_takes_the_same_one_time_focus(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """층 배치 편집 토글은 FAB 회차에 걷혀(위젯 상태) 찾기로 연 층은 늘 보기로 선다 — 그래도 맞춤
    대상이 편집 회차에 닿으면 배치 편집기 data 에도 한 번만 실린다."""
    app = _open(tmp_path, floor="C1-1F")
    app.toggle(key="space_layout_edit_mode").set_value(True)
    _ok(app.run())
    app.session_state[FOCUS_KEY] = ("C1", "1F", "EQ-01", "token-edit")
    start = len(calls)
    _ok(app.run())
    views = _floor_views(calls, start)
    assert views and all(view.get("mode") != "view" for view in views)
    assert _focuses(calls, start) == [{"id": "EQ-01", "token": "token-edit"}]
    start = len(calls)
    _ok(app.run())
    assert _floor_views(calls, start) and not _focuses(calls, start)

    # 다른 층의 값은 버린다.
    app.session_state[FOCUS_KEY] = ("C1", "2F", "UP-01", "token-other")
    start = len(calls)
    _ok(app.run())
    assert not _focuses(calls, start) and FOCUS_KEY not in app.session_state


def test_the_shortening_view_also_holds_the_found_unit_on_the_sample_fleet(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """색 기준 「필요 단축」 을 켠 동안(설비 합성 샘플 화면) — 찾은 호기를 필요 단축 칸의 고른
    호기로도 쥐어 도면 `picked` 와 `focus` 가 같은 호기다."""
    PLAN_CACHE.clear()
    clear_equipment_repository()
    app = _sample_app(_empty_database(tmp_path))
    _turn_on(_ok(app.run()))
    floor_view = None
    for label in app.selectbox(key="space_status_floor_jump_fab").options:
        app.selectbox(key="space_status_floor_jump_fab").set_value(label)
        _ok(app.run())
        view = _views(calls, "floor")[-1]
        if view.get("shortBadges"):
            floor_view = view
            break
        app.button(key="space_status_fab_breadcrumb").click()
        _ok(app.run())
    assert floor_view is not None
    unit = str(floor_view["shortBadges"][0]["ids"][0])
    building, floor = str(floor_view["floor"]).split()
    app.button(key="space_status_fab_breadcrumb").click()
    _ok(app.run())

    start = len(calls)
    _search(app, unit)
    views = _floor_views(calls, start)
    assert views[0]["focus"]["id"] == unit
    assert views[-1]["picked"] == unit and views[-1]["pickToServer"] is True
    assert app.session_state[PICKED_KEY] == (building, floor, unit)
    PLAN_CACHE.clear()
    clear_equipment_repository()


# ---------------------------------------------------------------- 브라우저(node · 자산 글자)


def _plan(cases: list[dict[str, Any]]) -> list[Any]:
    block = _SEARCH_BLOCK.search(JS)
    assert block, "editor.js 에 // <search-focus> 구획이 없습니다"
    runner = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
process.stdout.write(JSON.stringify(input.cases.map((c) => {
  const seen = new Set(c.seen || [])
  const known = new Set(c.known || [])
  const hidden = new Set(c.hidden || [])
  return focusPlan(c.focus, seen, (id) => known.has(id), (id) => hidden.has(id))
})))
"""
    result: Any = _node(block.group("body") + runner, {"cases": cases})
    return list(result)


def test_a_focus_is_taken_once_per_token_and_an_unknown_id_is_quiet() -> None:
    """맞춤 판정 — 새 토큰의 이 도면 호기면 그 호기다. 같은 토큰은 다시 맞추지 않는다(뒤 회차 · 같은
    epoch 다시 그리기). 이 도면에 없는 id 도 토큰은 쓴다(조용히 — 까닭은 파이썬 알림). 그 날 숨은
    호기면 `hidden` 이다(고르지도 맞추지도 않음 — 없는 id 는 숨음을 묻지 않는다). 빈 값 · 꼴이 다른
    값은 없음이다."""
    focus = {"id": "DEMO-EQ-01", "token": "t1"}
    assert _plan(
        [
            {"focus": focus, "known": ["DEMO-EQ-01"]},
            {"focus": focus, "known": ["DEMO-EQ-01"], "seen": ["t1"]},
            {"focus": {"id": "DEMO-EQ-09", "token": "t2"}, "known": ["DEMO-EQ-01"]},
            {"focus": focus, "known": ["DEMO-EQ-01"], "hidden": ["DEMO-EQ-01"]},
            {"focus": {"id": "DEMO-EQ-09", "token": "t4"}, "hidden": ["DEMO-EQ-09"]},
            {"focus": None},
            {"focus": {"id": "", "token": "t3"}},
            {"focus": {"id": "DEMO-EQ-01"}},
            {"focus": "DEMO-EQ-01"},
        ]
    ) == [
        {"id": "DEMO-EQ-01", "token": "t1", "known": True, "hidden": False},
        None,
        {"id": "DEMO-EQ-09", "token": "t2", "known": False, "hidden": False},
        {"id": "DEMO-EQ-01", "token": "t1", "known": True, "hidden": True},
        {"id": "DEMO-EQ-09", "token": "t4", "known": False, "hidden": False},
        None,
        None,
        None,
        None,
    ]


def test_the_focus_selects_and_fits_the_bundle_after_the_stage_is_measured() -> None:
    """거는 자리 — 층 도면만(FAB 아님), 무대 크기를 잰 뒤(`S.onResize()` 다음). 토큰은 id 가 없어도
    쓰고, 이 도면 호기면 고르고 도면에 선 호기면 묶음째(`expanded`) 「호기 정보」 목록 줄 찾아가기와
    같은 배율 상한(`LIST_ROW_ZOOM` — 설계 규칙 UI-NAV-03 300%)으로 맞춘다. 보기에서 그 날 숨은
    호기(`__visible === false` — 목록 줄 찾아가기와 같은 거름)는 고르지도 맞추지도 않고 그린 뒤에
    `focusHidden` 만 보낸다. 고른 호기를 서버로 보내지 않는다(필요 단축 칸은 파이썬 콜백이 쥔다)."""
    start = JS.index("  function applyFocus(focus = data.focus) {")
    body = JS[start : JS.index("\n  }\n", start)]
    assert "if (FAB) return" in body
    assert body.index("S.focusSeen.add(plan.token)") < body.index("if (!plan.known) return")
    assert "(id) => VIEW && S.groups.get(id)?.__visible === false" in body
    hidden = body[
        body.index("if (plan.hidden) {") : body.index("const item = S.items.get(plan.id)")
    ]
    assert body.index("if (!plan.known) return") < body.index("if (plan.hidden) {")
    assert "queueMicrotask" in hidden and "setTriggerValue('focusHidden', body)" in hidden
    assert "return\n" in hidden and "select(" not in hidden and "zoomToBox(" not in hidden
    assert body.index("select(plan.id)") < body.index("if (!onCanvas(item)) return")
    assert "zoomToBox(bbox(expanded([item])), LIST_ROW_ZOOM)" in body
    assert "notePick" not in body and "setTriggerValue('pick'" not in body
    assert body.count("setTriggerValue(") == 1
    assert "const LIST_ROW_ZOOM = 3" in JS
    assert "focusSeen: new Set()," in JS
    tail = JS[JS.rindex("  S.onResize()\n") :]
    assert tail.startswith("  S.onResize()\n  applyFocus()\n")


def _find(payload: dict[str, Any]) -> dict[str, Any]:
    block = _FIND_BLOCK.search(JS)
    assert block, "editor.js 에 // <unit-find> 구획이 없습니다"
    runner = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
process.stdout.write(JSON.stringify({
  matches: input.queries.map((q) => findMatches(q, input.names)),
  units: input.units.map((raw) => {
    const found = findUnits(raw)
    return { names: found.names, floors: [...found.floors.entries()] }
  }),
  places: (input.places || []).map((c) => findPlace(c.frame, c.anchor, c.width)),
}))
"""
    result: Any = _node(block.group("body") + runner, payload)
    return dict(result)


def test_the_filter_keeps_typed_letters_in_order_and_ranks_like_the_streamlit_selectbox() -> None:
    """거름 — 친 글자가 차례대로 든 이름만(대소문자 무시, 사이 글자는 건너뜀), 맞음 점수 차례(길이가
    같으면 맨 앞, 낱말 머리 · 붙은 글자가 앞), 같으면 받은 차례다. 빈 글은 모두 그대로 · 순서 바꾼
    글과 없는 글자는 「결과 없음」(2026-11-27 결정 「거름은 기본 퍼지 그대로」 — Streamlit 1.63 번들
    `fuzzyFilterSelectOptions` 와 같은 답을 무작위 3,000 경우로 견줘 옮겼다)."""
    names = [
        "DEMO-AVI-010",
        "DEMO-AVI-001",
        "DEMO-DAF-01",
        "SMP-WB-1",
        "demo-avi-002",
        "DEMO-가공-01",
        "AVI",
    ]
    queries = ["", "avi", "Avi", "AVI-01", "da1", "가공", "wb1", "iva", "avi "]
    assert _find({"names": names, "queries": queries, "units": []})["matches"] == [
        names,
        ["AVI", "DEMO-AVI-010", "DEMO-AVI-001", "demo-avi-002"],
        ["AVI", "DEMO-AVI-010", "DEMO-AVI-001", "demo-avi-002"],
        ["DEMO-AVI-010", "DEMO-AVI-001"],
        ["DEMO-DAF-01", "DEMO-AVI-010", "DEMO-AVI-001"],
        ["DEMO-가공-01"],
        ["SMP-WB-1"],
        [],
        [],
    ]


def test_the_find_data_drops_rows_of_the_wrong_shape_and_keeps_the_first_name() -> None:
    """data `find` 읽기 — 층 번호가 없는 줄 · 꼴이 다른 줄 · 빈 이름은 버리고, 거듭된 이름은 앞
    줄이 이긴다. 없거나 꼴이 다른 data 는 빈 후보다(칸이 잠긴다)."""
    raw = {
        "floors": ["C1 1F", "C2 3F"],
        "units": [["A", 0], ["B", 1], ["A", 1], ["", 0], ["C", 5], ["D", "0"], "E", ["F", 1]],
    }
    assert _find({"names": [], "queries": [], "units": [raw, None, {"floors": "x"}]})["units"] == [
        {"names": ["A", "B", "F"], "floors": [["A", "C1 1F"], ["B", "C2 3F"], ["F", "C2 3F"]]},
        {"names": [], "floors": []},
        {"names": [], "floors": []},
    ]


def test_the_candidate_panel_sits_right_under_the_box_even_when_the_toolbar_wraps() -> None:
    """후보 판 자리(몸 기준) — 칸 바로 아래 4px · 칸 왼쪽. 도구 줄이 한 줄이면 몸 위 8px 틈에
    걸쳐(위쪽 음수 조금), 둘째 줄 이상으로 접히면 칸이 몸보다 훨씬 위라 위쪽 값이 크게 음수다 —
    접힌 줄 위로 겹쳐 칸 바로 아래에 뜬다(390 창에서 접힌 도구 줄 밑 몸 위 끝에 떠 칸과 두 줄
    떨어지던 것 — 반박 V8). 판이 몸 오른쪽을 넘으면 왼쪽을 당기고 몸 왼쪽 8px 밑으로는 가지
    않는다. 화면 측정 값은 합성 사본 Chrome 1283 · 390(사이드바 연 창 · 접힌 창)에서 옮겼다."""
    frame_wide = {"left": 318, "top": 210, "width": 985}
    frame_1283 = {"left": 318, "top": 241, "width": 948}
    frame_390 = {"left": 18, "top": 309, "width": 355}
    anchor = {"left": 435, "bottom": 198}
    places = [
        {"frame": frame_wide, "anchor": anchor, "width": 200},
        {"frame": frame_1283, "anchor": anchor, "width": 200},
        {"frame": frame_390, "anchor": {"left": 135, "bottom": 198}, "width": 200},
        {"frame": frame_390, "anchor": {"left": 300, "bottom": 198}, "width": 200},
        {"frame": frame_390, "anchor": {"left": 10, "bottom": 198}, "width": 400},
    ]

    found = _find({"names": [], "queries": [], "units": [], "places": places})["places"]

    assert found == [
        {"left": 117, "top": -8},
        {"left": 117, "top": -39},
        {"left": 117, "top": -107},
        {"left": 147, "top": -107},
        {"left": 8, "top": -107},
    ]
    place = JS[JS.index("  function placeFind() {") :]
    place = place[: place.index("\n  }\n")]
    assert "findPlace(frame, anchor, findList.offsetWidth)" in place
    assert "findList.style.top = `${at.top}px`" in place


def test_the_box_sits_between_the_title_and_the_zoom_and_its_keys_stay_in_the_box() -> None:
    """자리 — FAB 도구 줄(보기 · 편집. 층 보기 칸은 새 화면만 — `test_space_floor_find_js`) 제목
    바로 뒤 · 확대 묶음 앞이고, 줄어드는 칸은 이것 하나다(넘치면 먼저 좁아짐). 후보 판은 도구 줄이
    넘침을 잘라 몸 안 판(`role=listbox`)이고 `[hidden]` 이 선다. 칸의 키는 도면 단축키로 새지
    않고(맨 앞 `stopPropagation`) 한글 조합 중 Enter 는 고르지 않는다. 고르면 블록 열기와 같은 확인
    창(`{target}` = 그 설비의 층) 뒤에 `find` 를 보내고, 편집에서는 적용하지 않은 FAB 편집이 있는
    동안 잠긴다(까닭 풍선 — UI-INP-07)."""
    toolbar = HTML[HTML.index('<div class="sle-toolbar">') : HTML.index('<div class="sle-body">')]
    title = toolbar.index('class="sle-title"')
    box = toolbar.index('class="sle-tiphost sle-find sle-fab-only"')
    assert title < box < toolbar.index('class="sle-zoom"')
    assert 'class="sle-find-input" role="combobox"' in toolbar
    assert 'placeholder="설비 찾기"' in toolbar
    body = HTML[HTML.index('<div class="sle-body">') :]
    assert '<div class="sle-find-list sle-fab-only" id="sle-find-list" role="listbox"' in body
    assert ".sle-find-list[hidden] { display: none; }" in CSS
    assert ".sle-toolbar > .sle-find { position: relative; flex: 0 1 200px;" in CSS
    assert "min-width: 120px;" in CSS[CSS.index(".sle-toolbar > .sle-find {") :]

    keys = JS[JS.index("  findInput.onkeydown = (event) => {") :]
    keys = keys[: keys.index("\n  }\n")]
    assert keys.index("event.stopPropagation()") < keys.index("event.isComposing")
    assert keys.index("event.isComposing") < keys.index("pickFind(")
    pick = JS[JS.index("  function pickFind(name) {") :]
    pick = pick[: pick.index("\n  }\n")]
    assert "OPEN_CONFIRM.replace('{target}', floor)" in pick
    assert "(!VIEW && hasPendingEdits())" in pick
    assert pick.rstrip().endswith("setTriggerValue('find', { epoch: S.epoch, name, discard })")
    lock = JS[JS.index("  function syncFindLock() {") :]
    lock = lock[: lock.index("\n  }\n")]
    assert "!VIEW && hasPendingEdits()" in lock and "lockWith(findInput, reason)" in lock
    zoom_lock = "lockWith(zoomSel, chosen.some(onCanvas) ? '' : noPickReason(chosen))"
    assert f"{zoom_lock}\n    syncFindLock()" in JS
    assert "if (findOpen()) placeFind()" in JS
    assert "const FIND = findUnits(FAB || FLOOR_FIND ? data.find : null)" in JS


_RENDER_FIND = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
let made = 0
const S = { findHits: null, findActive: -1, findShown: 0 }
const FIND_CHUNK = 100
const findInput = { value: input.query }
let FIND = { names: input.names }
const findMatches = (query, names) => names.filter((name) => name.includes(query))
const findRow = (at) => {
  made += 1
  return { id: `sle-find-opt-${at}`, text: S.findHits[at] }
}
const markFindActive = () => {}
const document = { createElement: () => ({ setAttribute: () => {} }) }
const findList = {
  children: [], scrollTop: 0,
  replaceChildren(...rows) { this.children = rows },
}
%s
renderFind(false)
const first = { made, rows: findList.children.map((row) => row.text) }
findList.children[0].stamp = 'kept'
findList.scrollTop = 40
S.findActive = 1
renderFind(true)
const again = {
  made: made - first.made, scroll: findList.scrollTop, active: S.findActive,
  kept: findList.children[0].stamp === 'kept',
}
FIND = { names: [...input.names, 'OTHER-1'] }
renderFind(true)
const other = { made: made - first.made, kept: findList.children[0].stamp === 'kept' }
FIND = { names: ['DEMO-A-0', ...input.names] }
renderFind(true)
const grown = {
  made: made - first.made, rows: findList.children.map((row) => row.text),
  active: S.findHits[S.findActive], scroll: findList.scrollTop,
}
process.stdout.write(JSON.stringify({ first, again, other, grown }))
"""


def test_a_rerun_with_the_same_candidates_keeps_the_open_find_list() -> None:
    """후보 판이 열린 채 회차가 다시 와도(저절로 다시 묻는 색 기준 등) 거른 후보가 그대로면 줄을
    다시 세우지 않는다 — 고른 줄(aria-activedescendant)이 새 줄로 바뀌어 화면 읽기가 또 읽거나 굴린
    자리가 맨 위로 튀지 않는다. 거른 후보가 바뀌면 다시 세우고 고른 줄은 이름으로 이어 쥔다."""
    start = JS.index("  function renderFind(keep) {")
    code = JS[start : JS.index("  function setFindOpen(open) {", start)]
    names = ["DEMO-A-1", "DEMO-A-2", "DEMO-B-1"]
    out = _node(_RENDER_FIND % code, {"query": "DEMO-A", "names": names})
    assert out["first"] == {"made": 2, "rows": ["DEMO-A-1", "DEMO-A-2"]}
    assert out["again"] == {"made": 0, "scroll": 40, "active": 1, "kept": True}
    assert out["other"] == {"made": 0, "kept": True}
    assert out["grown"] == {
        "made": 3,
        "rows": ["DEMO-A-0", "DEMO-A-1", "DEMO-A-2"],
        "active": "DEMO-A-2",
        "scroll": 0,
    }
