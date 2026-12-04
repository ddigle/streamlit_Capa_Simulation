# Purpose: Space 점검표 「부분」 줄(9차)의 합성 장면에서 새 서버 창구가 지금 화면과 같은지 본다.

"""새 서버 Space 창구 — 9차 「부분」 줄의 장면.

점검표의 이 줄들은 「찾을 글 가운데 일부만 섰다」(기본 합성 표본 화면 글 모음에 그 시험의
합성 값이 없음)로 부분이었다. 지금 화면 시험이 세우는 합성 저장소를 그대로 세워 지금
화면(`app_pages/space_status.py` AppTest — 편집기 대역)과 새 서버 창구에 같은 조작을 하고 글 ·
도면 data 를 견준다.

- 색 기준 · 그룹 체크(PKG 322K · MI 180K) — 층 도면 data(호기 면 · 범례 · 기준일)와 「Space 조건」
  카드의 그룹 체크 이름(투자Capa 기준 `180K` · `322K`).
- 기준일 페이더를 놓은 날 — 범례 · 요약 · 그리는 호기 목록 · epoch.
- 사이드바 설비 시나리오 팝업 — 공식 설비 시나리오 id 와 층 사용 초안 확인 한 줄(지금
  `FLOOR_DRAFT_DISCARD_NOTE`).
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest
from asgi_driver import http
from streamlit.testing.v1 import AppTest
from test_space_color_basis_page import _open_floor as _color_floor
from test_space_fader_page import AS_OF_KEY, RELEASE_KEY
from test_space_fader_page import _open as _fader_floor

from capa_simulation import settings
from capa_simulation.api import (
    equipment_scenario_tools,
    equipment_scenarios,
    space_editor,
    space_status,
)
from capa_simulation.api.space_draft import STORE
from capa_simulation.components import space_layout_editor
from capa_simulation.persistence.equipment_cache import clear_equipment_repository

FLOOR = "C1-1F"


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
def page_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """지금 화면 편집기 대역 — 받은 data 를 적고, 「놓을 날」(`RELEASE_KEY`)이 있으면 `asOf` 를
    보낸다(`test_space_fader_page.calls` 와 같은 대역)."""
    recorded: list[dict[str, Any]] = []

    def _stub(**kwargs: Any) -> None:
        import streamlit as st

        recorded.append({**kwargs["data"], "key": kwargs["key"]})
        released = st.session_state.get(RELEASE_KEY)
        callback = kwargs.get("on_asOf_change")
        if released is not None and callback is not None:
            del st.session_state[RELEASE_KEY]
            st.session_state[kwargs["key"]] = {"asOf": released}
            callback()

    monkeypatch.setattr(space_layout_editor, "_EDITOR", _stub)
    return recorded


def _api(database: Path) -> Any:
    from starlette.applications import Starlette
    from starlette.routing import Mount

    from capa_simulation.api.app import ApiHeaders

    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name(f"{database.stem}_simulation.duckdb")
    return ApiHeaders(
        Starlette(
            routes=[
                Mount(
                    "/api/v1",
                    routes=[
                        *space_editor.routes(),
                        *space_status.routes(),
                        *equipment_scenarios.routes(),
                        *equipment_scenario_tools.routes(),
                    ],
                )
            ]
        )
    )


def _get(app: Any, path: str, **query: Any) -> dict[str, Any]:
    words = urlencode(
        [
            (name, word)
            for name, value in query.items()
            for word in (value if isinstance(value, list | tuple) else [value])
        ]
    )
    answer = http(app, "GET", f"/api/v1{path}{'?' + words if words else ''}")
    assert answer.status == 200, answer.body
    data: dict[str, Any] = json.loads(answer.body)["data"]
    return data


def _canonical(value: object) -> Any:
    return json.loads(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str))


def _page_floor(calls: list[dict[str, Any]]) -> dict[str, Any]:
    view = next(call for call in reversed(calls) if call.get("scope") == "floor")
    return {key: value for key, value in view.items() if key != "key"}


def _legend_text(data: dict[str, Any]) -> str:
    legend = data.get("legend") or {}
    return " · ".join(
        [str(entry["label"]) for entry in legend.get("entries") or []]
        + [str(legend.get("asOf") or "")]
    )


def _database(app: AppTest) -> Path:
    return Path(settings.EQUIPMENT_DUCKDB_PATH)


# --------------------------------------------------------------------------- 색 기준 · 그룹 체크
def test_colour_checks_and_legend_counts_match_the_page_on_the_two_unit_floor(
    tmp_path: Path, page_calls: list[dict[str, Any]]
) -> None:
    """PKG(322K) · MI(180K, 60일 뒤 반출/이설) 두 호기 층 — 공정구분 기준 처음 · MI 끔 · PKG
    끔 · 투자Capa 기준에서 층 도면 data(면 · 범례 「PKG 1대 · MI 1대 · 반출/이설 예정 1대 · 미확인
    2대 · 기준 …」 · 「그 밖 1대」)가 지금 화면과 통째로 같고, 카드의 그룹 체크 이름이 지금
    사이드바 체크와 같다(투자Capa `180K` · `322K`)."""
    page = _color_floor(tmp_path)
    database = Path(settings.EQUIPMENT_DUCKDB_PATH)
    api = _api(database)

    first = _page_floor(page_calls)
    mine = _get(api, f"/space/floors/{FLOOR}/view")["editor"]["data"]
    assert _canonical(mine) == _canonical(first)
    legend = _legend_text(mine)
    for word in ("PKG 1대", "MI 1대", "반출/이설 예정 1대", "미확인 2대", f"기준 {date.today()}"):
        assert word in legend, legend
    card = _get(api, "/views/space-status")["screen"]["card"]
    assert [group["name"] for group in card["groups"]] == [
        box.label for box in page.sidebar.checkbox
    ]

    # 그룹 체크를 끈 회차 — 같은 epoch 에 면만 바뀐다.
    page.sidebar.checkbox(key="space_color_line_MI").uncheck().run()
    assert not page.exception
    off_mi = _get(api, f"/space/floors/{FLOOR}/view", off="MI")["editor"]["data"]
    assert _canonical(off_mi) == _canonical(_page_floor(page_calls))
    assert off_mi["epoch"] == mine["epoch"]

    page.sidebar.checkbox(key="space_color_line_MI").check().run()
    page.sidebar.checkbox(key="space_color_line_PKG").uncheck().run()
    assert not page.exception
    off_pkg = _get(api, f"/space/floors/{FLOOR}/view", off="PKG")["editor"]["data"]
    assert _canonical(off_pkg) == _canonical(_page_floor(page_calls))
    assert "PKG" not in _legend_text(off_pkg) and "그 밖 1대" in _legend_text(off_pkg)

    # 투자Capa 기준 — 숫자 차례의 청록 단과 그 기준의 그룹 체크(180K · 322K).
    page.sidebar.radio(key="space_color_basis").set_value("투자Capa").run()
    assert not page.exception
    capa = _get(api, f"/space/floors/{FLOOR}/view", basis="투자Capa")["editor"]["data"]
    assert _canonical(capa) == _canonical(_page_floor(page_calls))
    assert capa["epoch"] == mine["epoch"]
    card = _get(api, "/views/space-status", basis="투자Capa")["screen"]["card"]
    labels = [box.label for box in page.sidebar.checkbox]
    assert labels == ["180K", "322K"]
    assert [group["name"] for group in card["groups"]] == labels
    clear_equipment_repository()


# --------------------------------------------------------------------------- 기준일 페이더
def test_releasing_the_fader_moves_legend_and_summary_like_the_page(
    tmp_path: Path, page_calls: list[dict[str, Any]]
) -> None:
    """놓은 날(61일 뒤)의 층 도면 — 범례 「기준 …」 · 「PKG 1대」(MI 는 반출/이설이 지나 빠짐) ·
    요약 「배치 1대」 · 같은 epoch · 같은 호기 목록이 지금 화면과 통째로 같다."""
    page, today = _fader_floor(tmp_path)
    database = Path(settings.EQUIPMENT_DUCKDB_PATH)
    api = _api(database)
    first = _get(api, f"/space/floors/{FLOOR}/view")["editor"]["data"]
    assert _canonical(first) == _canonical(_page_floor(page_calls))
    assert "배치 2대" in first["summary"] and "MI 1대" in _legend_text(first)

    later = today + timedelta(days=61)
    page.session_state[RELEASE_KEY] = later.isoformat()
    page.run()
    page.run()
    assert not page.exception
    assert page.session_state[AS_OF_KEY] == later
    moved = _get(api, f"/space/floors/{FLOOR}/view", asOf=later.isoformat())["editor"]["data"]
    assert _canonical(moved) == _canonical(_page_floor(page_calls))
    assert moved["epoch"] == first["epoch"]
    assert [item["id"] for item in moved["items"]] == [item["id"] for item in first["items"]]
    legend = _legend_text(moved)
    assert f"기준 {later.isoformat()}" in legend and "PKG 1대" in legend and "MI" not in legend
    assert "배치 1대" in moved["summary"]
    clear_equipment_repository()


# --------------------------------------------------------------------------- 층 사용 초안 확인
def test_the_popup_carries_the_official_scenario_and_the_floor_draft_line(tmp_path: Path) -> None:
    """팝업 「불러오기」 구획은 공식 설비 시나리오 id 와 층 사용 초안 확인 한 줄(지금
    `FLOOR_DRAFT_DISCARD_NOTE` 와 같은 글)을 싣는다 — 초안은 브라우저 화면 값이라 화면이 「초안이
    있고 가정 시나리오를 고름」 을 가른다(지금 `_render_load` 의 floor_draft)."""
    from test_space_layout_overlay_page import _overlay

    from capa_simulation.components.equipment_scenario_status import FLOOR_DRAFT_DISCARD_NOTE

    repository, setup = _overlay(tmp_path)
    api = _api(Path(repository.database_path))
    official = _get(api, "/equipment-scenarios/popup", screen="space_status")["load"]
    assumption = _get(api, "/equipment-scenarios/popup", screen="space_status", scenario=setup)[
        "load"
    ]
    assert official["official_scenario"] == official["picked"] != setup
    assert assumption["picked"] == setup and assumption["official_scenario"] == official["picked"]
    assert assumption["floor_draft_note"] == FLOOR_DRAFT_DISCARD_NOTE
    assert assumption["discard_label"] == "변경을 버리고 불러오기"
    clear_equipment_repository()


# --------------------------------------------------------------------------- 다시 세운 회차의 EQ-05
def test_the_drawing_answer_that_rebuilt_carries_the_page_eq05_event(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """남의 공통 저장 뒤 Space 를 다시 연 회차 — 지금 화면은 편집본을 다시 세운 그 회차에 사건 알림
    `EQ-05`(짧은 글 「다른 사용자가 … 저장해 내 설비 편집을 버렸습니다」)를 낸다. 새 서버 도면 GET
    (층 · FAB)은 그 알림의 짧은 글 · 전문과 다시 세운 편집본 번호(화면이 알림 id 로 한 번만 띄움)를
    싣는다 — 같은 편집본의 다른 답도 같은 번호다."""
    from alert_marks import alert_notes
    from space_editor_js import install_fake_editor
    from test_web_space_overlay import (
        EQ02_MOVE,
        FAKE_APPLY_KEY,
        Api,
        _apply_eq02,
        _common_save,
        _ok,
        _overlay,
        _page_notice,
        _space,
    )

    from capa_simulation.api.space_draft import plain_text

    editor_calls = install_fake_editor(monkeypatch, FAKE_APPLY_KEY)
    page_dir, api_dir = tmp_path / "page", tmp_path / "api"
    page_dir.mkdir()
    api_dir.mkdir()
    page_repo, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    _apply_eq02(app, editor_calls)
    _common_save(page_repo, EQ_02=("설비이력", "남의 공통 편집"))
    _ok(app.run())
    told = [note for note in alert_notes(app) if note.get("code") == "EQ-05"]
    assert told, alert_notes(app)
    page_short = str(told[-1].get("text") or told[-1].get("short"))
    page_full = plain_text(_page_notice(app, "다시 얹었습니다"))

    api_repo, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    _common_save(api_repo, EQ_02=("설비이력", "남의 공통 편집"))
    floor = api.get(f"/space/floors/{FLOOR}/view")["meta"]
    assert floor["rebuiltShort"] == page_short
    assert floor["rebuilt"] == page_full
    assert floor["draftId"]
    fab = api.get("/space/fab/view")["meta"]
    assert (fab["rebuilt"], fab["rebuiltShort"], fab["draftId"]) == (
        floor["rebuilt"],
        floor["rebuiltShort"],
        floor["draftId"],
    )
    clear_equipment_repository()


# ---------------------------------------------------------------- 빨리 감기 · 새 호기 잠김 줄
@pytest.mark.parametrize("name", ["가정~R3~X", "가정*R6*B"], ids=["물결표", "별표"])
def test_the_fast_forward_and_new_unit_lines_keep_a_marked_up_name_like_the_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """낡은 가정 세션(배치 같음 — 빨리 감기) — 세션 줄 ▸▸ 표지 풍선(「「이름」 r3 … 더 새롭지만
    배치는 같습니다」)과 층 배치 편집기 위 한 줄(새 호기를 넣지 않는 까닭 — 지금 lock_clock
    캡션)이 지금 화면과 같은 글이고 이름의 물결표 · 별표가 맨 글 그대로다."""
    from space_editor_js import install_fake_editor
    from test_equipment_scenario_repository import _request, _session, _set
    from test_space_layout_overlay_page import FAST_FORWARD_MARK, _mark_help
    from test_web_space_overlay import (
        FAKE_APPLY_KEY,
        Api,
        _forget_caches,
        _ok,
        _overlay,
        _scenario,
        _space,
    )

    from capa_simulation.api.space_draft import plain_text

    install_fake_editor(monkeypatch, FAKE_APPLY_KEY)
    page_dir, api_dir = tmp_path / "page", tmp_path / "api"
    page_dir.mkdir()
    api_dir.mkdir()

    def stale(directory: Path) -> tuple[Any, str, str]:
        repository, setup = _overlay(directory, name)
        pinned = _scenario(repository, setup).latest_schedule_revision_id
        theirs = _session(repository, setup)
        repository.save_equipment(
            _request(
                theirs, setup, equipment=_set(theirs.equipment, "EQ-02", "Qual일정", "2026-09-01")
            )
        )
        return repository, setup, pinned

    _repo, page_setup, page_pinned = stale(page_dir)
    app = _ok(_space(page_dir, page_setup, page_pinned).run())
    page_mark = _mark_help(app, FAST_FORWARD_MARK)
    app.toggle(key="space_layout_edit_mode").set_value(True).run()
    _ok(app)
    (page_line,) = [
        str(item.value) for item in app.caption if "새 호기를 넣지 않습니다" in str(item.value)
    ]
    assert page_line.startswith(":material/lock_clock: ")

    _forget_caches()
    _repo2, api_setup, api_pinned = stale(api_dir)
    _forget_caches()
    api = Api(api_dir / "equipment.duckdb", (api_setup, api_pinned))
    line = api.get(f"/space/floors/{FLOOR}/view")["meta"]["session"]
    assert line["mark"]["help"] == plain_text(page_mark)
    assert f"「{name}」 r3" in line["mark"]["help"]
    assert "더 새롭지만 배치는 같습니다" in line["mark"]["help"]
    editor = api.get(f"/space/floors/{FLOOR}/editor")
    lock = editor["meta"]["newUnitLock"]
    assert lock == plain_text(page_line.removeprefix(":material/lock_clock: "))
    assert f"「{name}」" in lock and "새 호기를 넣지 않습니다" in lock
    assert editor["editor"]["data"]["newUnit"]["disabled"] == lock
    clear_equipment_repository()
