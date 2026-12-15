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
from test_space_unit_search import calls  # noqa: F401 — 픽스처를 이 모듈에 들인다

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


def _page_floor(calls: list[dict[str, Any]]) -> dict[str, Any]:  # noqa: F811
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
    from test_space_layout_overlay_page import FAKE_APPLY_KEY, _apply_eq02, _ok, _overlay, _space
    from test_web_space_overlay import EQ02_MOVE, Api, _common_save, _page_notice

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
    from test_space_layout_overlay_page import (
        FAKE_APPLY_KEY,
        FAST_FORWARD_MARK,
        _mark_help,
        _ok,
        _overlay,
        _scenario,
        _space,
    )
    from test_web_space_overlay import Api, _forget_caches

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


# ---------------------------------------------------------------- 가정 세션의 EQ-04 · EQ-13
def test_an_assumption_raises_the_same_unscheduled_and_layout_alerts_as_the_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """함께 넣기를 끄고 공식에 넣은 새 호기는 가정 설비 시나리오에 일정이 없다 — 상태 알림
    `EQ-04`(「그 화면으로」 가용설비 현황 › 설비 마스터)와 `EQ-13`(「가정 배치 · 공식과 같음」 ·
    info)이 지금 화면과 같고, 공식으로 돌아오면 둘 다 꺼진 표지다. `EQ-04` 의 넣는 길만 새 화면의
    단추다(가용설비 현황과 같은 글)."""
    from alert_marks import active_state, states
    from space_editor_js import install_fake_editor
    from test_equipment_scenario_repository import (
        OPERATIONS,
        _clone,
        _request,
        _seeded,
        _session,
        _with_unit,
    )
    from test_space_layout_overlay_page import FAKE_APPLY_KEY, _ok, _space
    from test_web_space_overlay import Api, _forget_caches

    from capa_simulation.api import equipment_scenarios
    from capa_simulation.api.available_equipment_view import unscheduled_note

    install_fake_editor(monkeypatch, FAKE_APPLY_KEY)

    def world(directory: Path) -> tuple[str, str | None]:
        directory.mkdir()
        repository = _seeded(directory)
        clone = _clone(repository)
        session = _session(repository)
        repository.save_equipment(
            _request(
                session,
                equipment=_with_unit(session.equipment, "EQ-NEW", 70),
                propagate_new_units=False,
            )
        )
        _forget_caches()
        return clone.equipment_scenario_id, clone.latest_schedule_revision_id

    page_pair = world(tmp_path / "page")
    app = _ok(_space(tmp_path / "page", *page_pair, floor=False).run())
    found = {code: active_state(app, code) for code in ("EQ-04", "EQ-13")}
    page = {code: state for code, state in found.items() if state is not None}
    assert page.keys() == found.keys(), found

    _forget_caches()
    api_pair = world(tmp_path / "api")
    api = Api(tmp_path / "api" / "equipment.duckdb", api_pair)
    alerts = api.get("/views/space-status")["screen"]["alerts"]
    for code, want in page.items():
        (mine,) = [note for note in alerts if note["code"] == code and note.get("active")]
        same = ("level",) if code == "EQ-04" else ("short", "full", "level")
        for name in same:
            assert mine[name] == want[name], (code, name)
        if code == "EQ-04":
            assert mine["short"] == (
                "이 설비 시나리오에 일정이 없는 호기 1대 — 도면 · 계산에서 빠짐 · 설비 마스터 「이 "
                "시나리오에 넣기」"
            )
            facts = want["full"].partition("넣으려면")[0]
            assert facts and mine["full"].startswith(facts)
            assert "「이 시나리오에 넣기」 를 누르고 저장하세요." in mine["full"]
            database = str(tmp_path / "api" / "equipment.duckdb")
            other = unscheduled_note(equipment_scenarios.open_session(database, api_pair))
            assert [other[name] for name in ("short", "full", "fp")] == [
                mine[name] for name in ("short", "full", "fp")
            ]
            assert (mine.get("page"), mine.get("href"), mine.get("tab")) == (
                want["page"],
                want["href"],
                want["tab"],
            )
    assert page["EQ-04"]["short"] == (
        "이 설비 시나리오에 일정이 없는 호기 1대 — 도면 · 계산에서 빠짐 · 설비 마스터 일정 칸에 "
        "적어 저장"
    )
    assert page["EQ-13"]["short"] == "가정 배치 · 공식과 같음"

    official = Api(tmp_path / "api" / "equipment.duckdb", (OPERATIONS, None))
    back = official.get("/views/space-status")["screen"]["alerts"]
    for code in ("EQ-04", "EQ-13"):
        assert not [note for note in back if note["code"] == code and note.get("active")]
    del states
    clear_equipment_repository()


# ---------------------------------------------------------------- 두 층의 캔버스 밖 호기
def test_two_floors_outside_their_canvas_alert_and_widen_one_floor_at_a_time_like_the_page(
    tmp_path: Path,
) -> None:
    """두 층(C1 1F · 2F)에 캔버스 밖 호기 — 상태 알림 `EQ-18` 「캔버스 밖 호기 2대(C1 1F 외
    1개 층)」, 그 층만 본 적용 거절(「적용하지 못했습니다」 · 「C1 1F 캔버스 105 × 60」), 넓힌
    적용은 받고 「배치 저장」 은 남은 층 글(「C1 2F 캔버스 100 × 60」)로 막고, 2F 도 넓혀
    적용하면 저장한다 — 지금 화면 시험(`test_two_floors_outside_their_canvas_are_widened_one_
    floor_at_a_time`)과 같은 글 · 결과."""
    from test_equipment_availability import _baseline, _downtime, _equipment
    from test_web_space_overlay import Api

    from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

    database = tmp_path / "space_two_floors.duckdb"
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    for floor in ("1F", "2F"):
        repository.save_floor_layout_canvas("C1", floor, 120.0, 60.0)
    fleet = _equipment()
    fleet.loc[0, "X좌표"] = 100
    fleet.loc[1, "층"] = "2F"
    fleet.loc[1, "X좌표"] = 100
    repository.save_snapshot(_baseline(), fleet, _downtime(), note="r1")
    for floor in ("1F", "2F"):
        repository.save_floor_layout_canvas("C1", floor, 100.0, 60.0)
    clear_equipment_repository()
    api = Api(database)

    alerts = api.get("/views/space-status")["screen"]["alerts"]
    (canvas,) = [note for note in alerts if note["code"] == "EQ-18" and note.get("active")]
    assert canvas["short"] == "캔버스 밖 호기 2대(C1 1F 외 1개 층)"

    refused = api.apply("C1-1F", canvas={"width": 105, "height": 60})
    assert refused["accepted"] is False
    assert "적용하지 못했습니다" in refused["message"]
    assert "C1 1F 캔버스 105 × 60" in refused["message"]
    taken = api.apply("C1-1F", canvas={"width": 120, "height": 60})
    assert taken["accepted"] is True, taken
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is False and "C1 2F 캔버스 100 × 60" in saved["message"], saved
    assert repository.load_floor_layout_canvases()[("C1", "1F")] == (100.0, 60.0)

    second = api.apply("C1-2F", canvas={"width": 120, "height": 60})
    assert second["accepted"] is True, second
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    clear_equipment_repository()
    canvases = DuckDBEquipmentRepository(database).load_floor_layout_canvases()
    assert canvases[("C1", "1F")] == canvases[("C1", "2F")] == (120.0, 60.0)


# ---------------------------------------------------------------- 설비 찾기 — 연 층이 그릴 날
@pytest.mark.parametrize(("shift", "name"), [(60, "SOON-OUT"), (-60, "PAST-OUT")])
def test_the_search_judges_on_the_day_the_opened_floor_draws_while_the_fab_is_edited(
    tmp_path: Path,
    calls: list[dict[str, Any]],  # noqa: F811 — 들인 픽스처
    shift: int,
    name: str,
) -> None:
    """색 기준 「필요 단축」 · FAB 배치 편집 중(필요 단축이 쉬어 FAB 은 세션 기준일)에 찾아도 후보의
    자리 · 알림 날은 연 층이 그릴 날(오늘)이다 — 지금 화면 `search_as_of`. 그 날 그리는 호기
    (SOON-OUT)는 맞춤만, 그 날 빠진 호기(PAST-OUT)는 「오늘에 반출/이설 마침」 알림이 지금 화면과
    같은 글이고, 연 층 도면은 오늘로 선다. 지금 화면은 FAB 도면 도구 줄 칸이 보낸 `find` 를
    콜백으로 받는다(`test_space_unit_search` 대역)."""
    from alert_marks import flashed
    from test_space_shortening_layer_page import _turn_on
    from test_space_unit_search import AS_OF_KEY as SEARCH_AS_OF_KEY
    from test_space_unit_search import _exiting_fleet, _search
    from test_space_unit_search import _open as _search_floor
    from test_web_space_overlay import Api

    from capa_simulation.api.space_draft import plain_text

    today = date.today()
    later = (today + timedelta(days=shift)).isoformat()
    page = _search_floor(tmp_path, fleet=_exiting_fleet(today))
    page.session_state[SEARCH_AS_OF_KEY] = today + timedelta(days=shift)
    _turn_on(page.run())
    page.toggle(key="space_fab_edit_mode").set_value(True).run()
    assert not page.exception
    _search(page, name)
    page_notes = [plain_text(str(item.value)) for item in flashed(page, "info")]

    api = Api(Path(settings.EQUIPMENT_DUCKDB_PATH))
    view = api.get(
        "/views/space-status?" + urlencode({"basis": "필요 단축", "editing": "1", "asOf": later})
    )
    target = view["screen"]["search"]["targets"][name]
    assert target["floor"] == "C1-1F"
    if name == "SOON-OUT":
        assert target["place"] == "placed" and target["focus"] == name
        assert target["message"] is None and not page_notes
    else:
        assert target["message"] is not None
        assert f"{today.isoformat()}에 반출/이설 마침" in target["message"]
        assert target["message"] in page_notes, (target["message"], page_notes)
    floor = api.get(
        f"/space/floors/{FLOOR}/view?" + urlencode({"basis": "필요 단축", "asOf": later})
    )
    assert floor["editor"]["data"]["asOf"] == today.isoformat()
    clear_equipment_repository()


# ---------------------------------------------------------------- 남의 발행 뒤 다음 누름
def test_the_session_stamp_changes_when_someone_publishes_and_matches_the_drawing(
    tmp_path: Path,
) -> None:
    """설비 세션 표지(`/space/stamp`)는 도면 답 meta.stamp 와 같고, 남이 그 시나리오에 새 리비전을
    저장해 공식으로 발행하면 바뀐다 — 화면이 다음 누름에 물어 Space 를 다시 받는다(지금 화면은
    회차마다 목록을 다시 읽어 다음 누름에 세션 라벨이 바뀐다). 다시 받은 도면은 낡은 세션이다."""
    from test_equipment_scenario_repository import OPERATIONS, _request, _seeded, _session, _set
    from test_web_space_overlay import Api, _forget_caches

    repository = _seeded(tmp_path)
    release = repository.latest_equipment_release()
    assert release is not None
    api = Api(Path(repository.database_path), (OPERATIONS, release.schedule_revision_id))
    first = api.get(f"/space/floors/{FLOOR}/view")["meta"]
    stamp = api.get("/space/stamp")["stamp"]
    assert first["stamp"] == stamp
    assert api.get("/space/stamp")["stamp"] == stamp

    theirs = _session(repository)
    draft = repository.save_equipment(
        _request(
            theirs,
            equipment=_set(theirs.equipment, "EQ-02", "Qual일정", "2026-08-24"),
            publish_official=False,
        )
    )
    assert draft.schedule is not None
    repository.publish_equipment_release(
        draft.schedule.schedule_revision_id,
        released_by=None,
        note=None,
        expected_latest_release_no=release.release_no,
    )
    _forget_caches()
    moved = api.get("/space/stamp")["stamp"]
    assert moved != stamp
    again = api.get(f"/space/floors/{FLOOR}/view")["meta"]
    assert again["stamp"] == moved
    # 다시 받은 도면은 낡은 세션(최신 r2 있음 — 지금 화면 다음 회차의 세션 라벨)이다.
    assert first["scenario"]["stale"] is False
    assert again["scenario"]["stale"] is True and again["scenario"]["latest_revision_no"] == 2
    clear_equipment_repository()


# ---------------------------------------------------------------- 합성 표본 밖 장면
def test_the_popup_opened_on_space_past_the_fifty_revision_limit_says_the_count_like_the_page(
    tmp_path: Path,
) -> None:
    """리비전 60개(한도 50 밖 — 합성 변형 DB) — Space 에서 연 사이드바 설비 시나리오 팝업
    「불러오기」 구획의 라디오는 최근 50개이고 끝 한 줄(「최근 50개 · 전체 60개 — 더 옛 10개는
    시나리오 관리 › 설비 시나리오에서 고릅니다.」 꼴)이 지금 팝업 캡션과 같다."""
    from test_equipment_revision_list_limit import PILED, _piled
    from test_space_layout_overlay_page import _load_section

    from capa_simulation.persistence.equipment_cache import SCHEDULE_REVISION_LIST_LIMIT

    repository = _piled(tmp_path)
    database = Path(repository.database_path)
    page = AppTest.from_function(_load_section, args=(str(database),), default_timeout=60).run()
    assert not page.exception
    clear_equipment_repository()
    api = _api(database)
    load = _get(api, "/equipment-scenarios/popup", screen="space_status")["load"]
    assert len(load["revisions"]) == SCHEDULE_REVISION_LIST_LIMIT < PILED
    assert load["count_line"]
    assert load["count_line"] in [str(item.value) for item in page.caption]
    clear_equipment_repository()
