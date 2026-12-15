# Purpose: HOME 점검표 「부분」 줄 장면을 새 서버 창구에서 지금 시험과 같은 차림으로 세운다.

"""HOME 점검표 「부분」 줄 장면(7차 partial-home).

지금 앱 시험(`tests/test_home_page.py` 등)이 세션 · 저장소로 세우는 장면을 같은 저장소 차림으로
세우고 새 서버 창구(`GET /api/v1/views/home` · `…/process-filter` · 시나리오 관리 보관 · 삭제 ·
「HOME 설정」 쓰기)를 끝까지 부른다. 시나리오를 만드는 일은 지금 시험과 같은 저장소 함수(다른 세션이
만든 것과 같다)이고, 보관 · 삭제 · 공용 프로필 저장은 새 서버 쓰기 창구로 한다(그 창구가 부르는 캐시
비우기까지 본다). 장면마다 빈 저장소 하나 — 첫 화면 요청이 내장 시드를 공식버전으로 세운다.

화면이 그리는 쪽(브라우저 값 · 칠함 · 자리)은 머리 없는 브라우저 장면 몫이다(worklog
`react-trial/w7-partial-home/`)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, home_view
from capa_simulation.api.host import create_host


@dataclass
class Scene:
    app: Any
    database: Path


@pytest.fixture
def scene(tmp_path: Path) -> Iterator[Scene]:
    """빈 저장소 하나 — 첫 화면 요청이 내장 시드를 공식버전으로 세운다."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "db"
    folder.mkdir()
    database = folder / "capa_simulation.duckdb"
    get_scenario_repository(str(database.resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path / "www", data_dir=folder)
    try:
        yield Scene(app, database.resolve())
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()


def _q(**params: Any) -> str:
    parts = []
    for name, value in params.items():
        if isinstance(value, (list, tuple)):
            value = json.dumps(list(value), ensure_ascii=False)
        parts.append(f"{name}={quote(str(value))}")
    return "&".join(parts)


def _view(app: Any, **params: Any) -> dict[str, Any]:
    target = "/api/v1/views/home" + (f"?{_q(**params)}" if params else "")
    response = http(app, "GET", target)
    assert response.status == 200, response.body[:400]
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


def _blocks(app: Any, **params: Any) -> dict[str, Any]:
    blocks: dict[str, Any] = _view(app, **params)["blocks"]
    return blocks


def _gap_annotations(blocks: dict[str, Any]) -> list[str]:
    """LOB 월 그림의 증감 주석(지금 시험 `_gap_annotations` 와 같은 고름)."""
    layout = blocks["home/lob.months"]["layout"]
    return [
        str(item.get("text", "")).strip()
        for item in layout.get("annotations") or []
        if str(item.get("text", "")).strip().startswith(("+", "-"))
    ]


def _gap_toggle(blocks: dict[str, Any]) -> dict[str, Any]:
    """지금 카드 GAP 토글 자리 — 개편 views-11 로 두 표 제목 줄의 표 보기(`home/table_views`)가
    맡는다: 켬 = 표 보기가 「값」 이 아님 · 잠김 = 「차이 · % 차이」 잠김 · 풍선 = 잠긴 까닭."""
    views = blocks["home/table_views"]
    return {
        "value": "value" not in (views["lob"], views["plan"]),
        "disabled": views["locked"],
        "help": views["help"],
    }


def _post(app: Any, path: str, payload: dict[str, Any], method: str = "POST") -> dict[str, Any]:
    response = http(
        app,
        method,
        f"/api/v1{path}",
        headers={"content-type": "application/json"},
        body=json.dumps(payload).encode("utf-8"),
    )
    assert response.status == 200, response.body[:400]
    body: dict[str, Any] = json.loads(response.body)
    return body


def _bootstrapped(scene: Scene) -> dict[str, Any]:
    """첫 화면(내장 시드 공식버전) — 오류 없이 선다."""
    blocks = _blocks(scene.app)
    assert "home/error" not in blocks, blocks.get("home/error")
    return blocks


# --------------------------------------------------------------------------- 비교 짝
def test_a_comparison_revision_from_another_scenario_is_ignored(scene: Scene) -> None:
    """test_home_page::test_a_comparison_revision_from_another_scenario_is_ignored — 남의 리비전이면
    조용히 비교를 끈다(멈추지 않는다)."""
    from test_home_page import _create_comparison_scenario

    _bootstrapped(scene)
    comparison_id, _ = _create_comparison_scenario(scene.database, 0.5)
    blocks = _blocks(scene.app, cmp=[comparison_id, "사라진-리비전"], gap=1)
    assert "home/error" not in blocks
    assert _gap_annotations(blocks) == []
    assert "home/dumbbell.label" not in blocks


def test_a_comparison_revision_deleted_after_the_check_draws_without_gap(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """test_home_page::test_a_comparison_revision_deleted_after_the_check_draws_without_gap — 확인
    뒤 계획을 읽기 전에 지워져(KeyError) 도 GAP 없이 선다."""
    from test_home_page import _create_comparison_scenario

    import capa_simulation.persistence.cache as scenario_cache
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    assert KeyError in BOOTSTRAP_ERRORS
    _bootstrapped(scene)
    comparison_id, comparison_revision_id = _create_comparison_scenario(scene.database, 0.5)
    original = scenario_cache.load_scenario_plan
    deleted: list[str] = []

    def delete_then_load(path: str, revision_id: str) -> pd.DataFrame:
        if revision_id == comparison_revision_id and not deleted:
            DuckDBScenarioRepository(scene.database).delete_scenario(comparison_id)
            scenario_cache.clear_scenario_snapshot_cache()
            deleted.append(revision_id)
        return original(path, revision_id)

    monkeypatch.setattr(scenario_cache, "load_scenario_plan", delete_then_load)
    blocks = _blocks(scene.app, cmp=[comparison_id, comparison_revision_id], gap=1)
    assert deleted == [comparison_revision_id]
    assert "home/error" not in blocks, blocks.get("home/error")
    assert "home/lob.months" in blocks
    assert _gap_annotations(blocks) == []


def test_a_comparison_scenario_newer_than_the_cached_list_is_kept(scene: Scene) -> None:
    """test_home_page::test_a_comparison_scenario_newer_than_the_cached_list_is_kept — 캐시 목록
    뒤에 만든 시나리오를 브라우저가 들면 DB 로 확인하고 남긴다."""
    from test_home_page import _create_comparison_scenario

    from capa_simulation.persistence.cache import listed_comparison_candidates

    _bootstrapped(scene)
    first_id, first_revision_id = _create_comparison_scenario(scene.database, 0.5)
    data = _view(scene.app, cmp=[first_id, first_revision_id], gap=1)
    assert _gap_annotations(data["blocks"])
    assert data["resolved"]["comparison"] == [first_id, first_revision_id]

    newer_id, newer_revision_id = _create_comparison_scenario(scene.database, 2.0, name="비교용 2")
    # 전제 — 후보 목록 캐시에는 아직 없다(캐시만 믿으면 걷힌다).
    assert newer_id not in listed_comparison_candidates(str(scene.database))
    data = _view(scene.app, cmp=[newer_id, newer_revision_id], gap=1)
    assert data["resolved"]["comparison"] == [newer_id, newer_revision_id]
    gaps = _gap_annotations(data["blocks"])
    assert gaps and all(text.startswith("-") for text in gaps), gaps


@pytest.mark.parametrize("removal", ["archive", "delete"])
def test_a_comparison_scenario_removed_elsewhere_leaves_the_pair_and_locks_gap(
    scene: Scene, removal: str
) -> None:
    """test_home_page::test_a_comparison_scenario_removed_elsewhere_leaves_the_session_and_locks_gap
    — 시나리오 관리 창구로 보관 · 영구 삭제하면 다음 요청이 브라우저가 든 짝을 걷고(`resolved` 빈 짝
    — 화면이 덮는다) GAP 을 잠근다."""
    from test_home_page import _create_comparison_scenario

    from capa_simulation.components.home_preference import GAP_LOCKED_HELP

    _bootstrapped(scene)
    comparison_id, comparison_revision_id = _create_comparison_scenario(scene.database, 0.5)
    pair = [comparison_id, comparison_revision_id]
    before = _view(scene.app, cmp=pair, gap=1)
    assert _gap_annotations(before["blocks"]), "고른 비교 시나리오의 GAP 이 처음부터 없다"
    assert _gap_toggle(before["blocks"])["disabled"] is False

    answer = _post(
        scene.app, "/scenario-mgmt/archive", {"scenario_id": comparison_id, "confirmed": True}
    )
    assert "refused" not in answer["data"], answer
    if removal == "delete":
        answer = _post(
            scene.app, "/scenario-mgmt/delete", {"scenario_id": comparison_id, "typed": "비교용"}
        )
        assert "refused" not in answer["data"], answer

    after = _view(scene.app, cmp=pair, gap=1)
    assert after["resolved"]["comparison"] == []
    assert _gap_annotations(after["blocks"]) == []
    gap = _gap_toggle(after["blocks"])
    assert gap["disabled"] is True
    assert gap["help"] == GAP_LOCKED_HELP
    assert "home/dumbbell.label" not in after["blocks"]


def test_a_removed_comparison_gives_way_to_the_shared_profile_in_the_same_request(
    scene: Scene,
) -> None:
    """test_home_page::test_a_removed_comparison_gives_way_to_the_shared_profile_in_the_same_run —
    걷은 요청에 공용 프로필(「HOME 설정」 창구로 저장)이 다른 비교 대상을 가리키면 그 요청에 바로
    그것이다."""
    from test_home_page import _create_comparison_scenario

    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    _bootstrapped(scene)
    removed_id, removed_revision_id = _create_comparison_scenario(scene.database, 0.5)
    shared_id, shared_revision_id = _create_comparison_scenario(
        scene.database, 2.0, name="공용 비교"
    )
    settings_view = json.loads(http(scene.app, "GET", "/api/v1/home/settings").body)["data"]
    answer = _post(
        scene.app,
        "/profiles/comparison",
        {
            "scenario_id": shared_id,
            "revision_id": shared_revision_id,
            "expected_version": settings_view["comparison"]["version"],
        },
        method="PUT",
    )
    assert "refused" not in answer["data"], answer
    stored = DuckDBScenarioRepository(scene.database).load_global_comparison_scenario()
    assert (stored.scenario_id, stored.revision_id) == (shared_id, shared_revision_id)
    pair = [removed_id, removed_revision_id]
    assert _view(scene.app, cmp=pair, gap=1)["resolved"]["comparison"] == pair

    answer = _post(
        scene.app, "/scenario-mgmt/archive", {"scenario_id": removed_id, "confirmed": True}
    )
    assert "refused" not in answer["data"], answer
    data = _view(scene.app, cmp=pair, gap=1)
    assert data["resolved"]["comparison"] == [shared_id, shared_revision_id]
    gaps = _gap_annotations(data["blocks"])
    assert gaps and all(text.startswith("-") for text in gaps), gaps


def test_comparison_can_target_another_revision_of_the_same_scenario(scene: Scene) -> None:
    """test_home_page::test_comparison_can_target_another_revision_of_the_same_scenario — 활성 공식
    리비전과 같은 시나리오의 새 리비전(계획 절반)을 견주면 GAP 은 모두 증가다."""
    from capa_simulation.persistence.cache import load_scenario_snapshot
    from capa_simulation.persistence.repository import REVISION_TABLES, DuckDBScenarioRepository

    _bootstrapped(scene)
    repository = DuckDBScenarioRepository(scene.database)
    official = repository.latest_official_release()
    assert official is not None
    base = load_scenario_snapshot(str(scene.database), official.revision_id)
    tables = {name: base.tables[name] for name in REVISION_TABLES if name in base.tables}
    halved = tables["RQ_PKG_PLAN"].copy()
    halved["생산수량"] = pd.to_numeric(halved["생산수량"], errors="coerce") * 0.5
    tables["RQ_PKG_PLAN"] = halved
    saved = repository.save_revision(
        official.scenario_id, tables, base.preset, revision_name="계획 절반"
    )
    pair = [str(official.scenario_id), str(saved.revision.revision_id)]
    data = _view(scene.app, cmp=pair, gap=1)
    assert data["meta"]["revision"] == official.revision_id
    gaps = _gap_annotations(data["blocks"])
    assert gaps, "같은 시나리오의 다른 리비전과 견준 GAP 이 하나도 없다"
    assert all(text.startswith("+") for text in gaps), gaps


def test_a_stopped_home_still_offers_the_gap_toggle_when_the_comparison_stops_it(
    scene: Scene,
) -> None:
    """test_home_page::test_a_stopped_home_still_offers_the_gap_toggle_when_the_comparison_stops_it
    — 비교 계획에 빈 제품타입이 있어 멈춘 요청에도 카드의 GAP 은 켜진 채 풀려 있고, 끄면 다시
    선다."""
    from test_home_page import _save_plan_with_blank_product_type

    _bootstrapped(scene)
    scenario_id, revision_id = _save_plan_with_blank_product_type(scene.database, publish=False)
    blocks = _blocks(scene.app, cmp=[scenario_id, revision_id], gap=1)
    assert blocks["home/error"]["code"] == "HM-01"
    assert "제품타입이 비어" in blocks["home/error"]["message"]
    gap = _gap_toggle(blocks)
    assert gap["value"] is True and gap["disabled"] is False

    again = _blocks(scene.app, cmp=[scenario_id, revision_id], gap=0)
    assert "home/error" not in again
    assert "home/lob.months" in again


# --------------------------------------------------------------------------- 범위 · 경계
def test_home_names_the_data_range_when_the_selection_is_outside_it(scene: Scene) -> None:
    """test_home_page::test_home_names_the_data_range_when_the_selection_is_outside_it — 조회기간이
    데이터 밖이면 있는 범위를 같이 말한다(422 거절이 아니라 멈춤 장면)."""
    _bootstrapped(scene)
    data = _view(scene.app, **{"from": "2029-01", "to": "2029-03"})
    assert data["meta"]["period"] == [202901, 202903]
    error = data["blocks"]["home/error"]
    assert error["code"] == "HM-01"
    assert "데이터 범위" in error["message"]
    (note,) = data["blocks"]["home/alerts"]["items"]
    assert "데이터 범위" in str(note["full"])


def test_a_broken_securement_display_order_shows_an_error_instead_of_a_traceback(
    scene: Scene,
) -> None:
    """test_home_page::test_a_broken_securement_display_order_shows_an_error_instead_of_a_traceback
    — 검사 전에 저장된 대소문자 중복 정렬 규칙이 있어도 HOME 창구는 500 이 아니라 멈춤
    장면(「중복」)."""
    from capa_simulation.persistence import display_order_store
    from capa_simulation.persistence._sql_helpers import connect, reset_profile, transaction
    from capa_simulation.persistence.cache import (
        clear_global_display_order_cache,
        clear_scenario_repository,
    )
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT

    data = _view(scene.app)
    process = sorted(data["resolved"]["include"])[0]
    assert process.upper() != process.lower()
    stored = pd.DataFrame(
        {
            "페이지 구분": [PAGE_CALCULATION] * 2,
            "탭 구분": [TAB_SECUREMENT] * 2,
            "정렬우선순위": [1] * 2,
            "분류컬럼": ["공정"] * 2,
            "정렬방식": ["사용자지정"] * 2,
            "분류값": [process.upper(), process.lower()],
            "값표시순서": [1, 2],
            "활성여부": ["Y"] * 2,
        }
    )
    with connect(scene.database) as connection, transaction(connection):
        version = reset_profile(connection, "global_display_order", "global_display_order_rule")
        display_order_store.insert_global_display_order(
            connection, stored, version=version, source="검사 전에 저장된 대소문자 중복"
        )
    clear_global_display_order_cache()
    clear_scenario_repository()
    calc_entry.forget_rechecks()

    response = http(scene.app, "GET", "/api/v1/views/home")
    assert response.status == 200, response.body[:400]
    blocks = json.loads(response.body)["data"]["blocks"]
    assert blocks["home/error"]["code"] == "HM-01"
    notes = [str(note.get("full", "")) for note in blocks["home/alerts"]["items"]]
    assert any("중복" in text for text in [blocks["home/error"]["message"], *notes])


def test_the_scenario_tab_and_a_stopped_home_raise_the_same_sc01_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """test_no_revision_pages::test_the_scenario_tab_and_a_stopped_screen_raise_the_same_row —
    공식버전 없는 저장소(시나리오 하나)에서 시나리오 관리 창구의 SC-01 과 HOME 창구의 SC-01 이 같은
    줄이다."""
    from test_page_bootstrap import _store_with_scenarios

    folder = tmp_path / "db"
    folder.mkdir()
    database = folder / "capa_simulation.duckdb"
    _store_with_scenarios(database, archived=0, active=1)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        app = create_host(tmp_path / "www", data_dir=folder)
        home = json.loads(http(app, "GET", "/api/v1/views/home").body)["data"]
        tab_response = http(app, "GET", "/api/v1/views/scenario-management")
        assert tab_response.status == 200, tab_response.body[:400]
        tab = json.loads(tab_response.body)["data"]
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()

    def missing(notes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [note for note in notes if note.get("code") == "SC-01" and note.get("active")]

    (from_home,) = missing(home["blocks"]["home/alerts"]["items"])
    tab_notes = [
        note
        for name, block in tab["blocks"].items()
        if name.endswith("alerts") and isinstance(block, dict)
        for note in block.get("items", [])
    ]
    (from_tab,) = missing(tab_notes)
    keys = ("code", "scope", "fp", "level", "short", "full", "page", "href", "tab")
    assert {key: from_tab.get(key) for key in keys} == {key: from_home.get(key) for key in keys}


# --------------------------------------------------------------------------- 주요 Case 칩
def _chips(blocks: dict[str, Any]) -> dict[str, dict[str, Any]]:
    field = blocks["home/card.view"]["chips"]
    return {chip["key"]: chip for chip in field["items"]}


def test_a_vanished_revision_and_a_missing_official_lock_their_chips(
    scene: Scene, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """test_home_main_case_chips::test_a_vanished_revision_and_a_missing_official_lock_their_chips —
    가리키던 리비전이 없으면 그 칩을 잠그고 다시 지정하라고 한다. 공식버전이 없어도 잠근다."""
    from test_home_page import _create_comparison_scenario

    from capa_simulation.components.home_main_case_chips import (
        CASE2_CHIP_KEY,
        MISSING_REVISION_HELP,
        OFFICIAL_CHIP_KEY,
    )
    from capa_simulation.persistence.cache import clear_global_main_cases_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.services.main_cases import NO_OFFICIAL_LABEL

    _bootstrapped(scene)
    case_scenario, _ = _create_comparison_scenario(scene.database, 1.0, name="증설안")
    DuckDBScenarioRepository(scene.database).replace_global_main_case(
        2, case_scenario, "revision-gone", source="시험"
    )
    clear_global_main_cases_cache()
    chips = _chips(_blocks(scene.app))
    case2 = chips[CASE2_CHIP_KEY]
    assert (case2["text"], case2["help"], case2["painted"], case2["disabled"]) == (
        "Case2",
        f"Case2 · {MISSING_REVISION_HELP}",
        False,
        True,
    )
    assert case2["dashed"] is False

    # 공식버전이 없는 저장소(시나리오만 하나) — 공식 칩 「공식」 이 잠기고 풍선이 까닭이다.
    from test_page_bootstrap import _store_with_scenarios

    folder = tmp_path / "nopub"
    folder.mkdir()
    database = folder / "capa_simulation.duckdb"
    _store_with_scenarios(database, archived=0, active=1)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        app = create_host(tmp_path / "www2", data_dir=folder)
        blocks = _blocks(app)
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()
    official = _chips(blocks)[OFFICIAL_CHIP_KEY]
    assert (official["text"], official["help"], official["painted"], official["disabled"]) == (
        "공식",
        NO_OFFICIAL_LABEL,
        False,
        True,
    )


def test_painting_needs_the_same_revision_and_otherwise_says_outside_the_slots(
    scene: Scene,
) -> None:
    """test_home_main_case_chips::test_painting_needs_the_same_revision_and_otherwise_says_outside_the_slots
    — Case1 을 연 뒤 다른 세션이 Case1 을 같은 시나리오의 새 리비전으로 바꾸면(「HOME 설정」 창구)
    아무 칩도 칠하지 않고 「슬롯 밖」 이 선다."""
    from capa_simulation.components.home_main_case_chips import (
        CASE1_CHIP_KEY,
        CASE2_CHIP_KEY,
        OFFICIAL_CHIP_KEY,
        OUTSIDE_SLOTS_TEXT,
    )
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    _bootstrapped(scene)
    repository = DuckDBScenarioRepository(scene.database)
    official = repository.latest_official_release()
    assert official is not None
    base = repository.load_revision(official.revision_id)
    tables = {name: frame.copy() for name, frame in base.tables.items()}
    from capa_simulation.persistence.models import ScenarioCreate

    second = repository.create_scenario(
        ScenarioCreate(
            scenario_name="증설안",
            source_simulation_code="CASE",
            source_simulation_name="증설안",
            source_type="DUCKDB_SCENARIO_CLONE",
            pipeline_version="duckdb-rq-snapshot-v3",
        ),
        tables,
        base.preset,
    )
    newer = repository.save_revision(
        second.scenario.scenario_id, tables, base.preset, revision_name="증설안 확정"
    )
    older_revision = str(second.revision.revision_id)

    held: list[list[str | None]] = [[None, None]]

    def save_case1(revision_id: str) -> None:
        answer = _post(
            scene.app,
            "/profiles/main-case/1",
            {
                "scenario_id": second.scenario.scenario_id,
                "revision_id": revision_id,
                "expected_pair": held[0],
            },
            method="PUT",
        )
        assert "refused" not in answer["data"], answer
        held[0] = [second.scenario.scenario_id, revision_id]

    save_case1(older_revision)
    # 칩 누름 확인 창구가 「불러오기」 로 답하고, 화면은 그 리비전을 연다(source).
    check = json.loads(
        http(
            scene.app,
            "GET",
            "/api/v1/views/home/chip-check?"
            + _q(index=1, scenario=second.scenario.scenario_id, revision=older_revision),
        ).body
    )["data"]
    assert check["action"] == "load" and check["revision_id"] == older_revision
    opened = _blocks(scene.app, source=f"revision:{older_revision}")
    assert _chips(opened)[CASE1_CHIP_KEY]["painted"] is True
    assert opened["home/card.view"]["chips"]["status"] is None

    save_case1(str(newer.revision.revision_id))
    again = _blocks(scene.app, source=f"revision:{older_revision}")
    chips = _chips(again)
    keys = (OFFICIAL_CHIP_KEY, CASE1_CHIP_KEY, CASE2_CHIP_KEY)
    assert [chips[key]["painted"] for key in keys] == [False, False, False]
    assert again["home/card.view"]["chips"]["status"] == OUTSIDE_SLOTS_TEXT
    assert OUTSIDE_SLOTS_TEXT in again["home/card.view"]["items"]


def test_the_official_chip_reads_the_same_checked_official_as_the_header(scene: Scene) -> None:
    """test_app_navigation::test_the_home_main_case_chips_follow_the_real_official_check 의 서버 몫
    — 공식 칩은 머리 띠 「공식 vN」(응답 `versions.official`)과 같은 30초 확인 값이다(지금 앱 두
    자리가 입장 요약의 같은 세션 값을 읽는 것). 남이 새 공식버전을 내도 확인 칸이 갈리기 전에는 둘
    다 앞 값이고, 칸이 갈리면(칩 누름 확인 · 30초) 둘 다 새 값이다 — 한 응답 안에서 서로 다른 말을
    하지 않는다."""
    from test_home_page import _create_comparison_scenario

    from capa_simulation.components.home_main_case_chips import OFFICIAL_CHIP_KEY
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    def official_pair() -> tuple[str, list[Any]]:
        body = json.loads(http(scene.app, "GET", "/api/v1/views/home").body)
        chip = _chips(body["data"]["blocks"])[OFFICIAL_CHIP_KEY]
        return chip["text"], body["versions"]["official"]

    _bootstrapped(scene)
    repository = DuckDBScenarioRepository(scene.database)
    first = repository.latest_official_release()
    assert first is not None
    assert official_pair() == (f"공식 v{first.release_no}", [first.revision_id, first.release_no])

    scenario_id, revision_id = _create_comparison_scenario(scene.database, 1.0, name="새 공식")
    repository.publish_official_revision(scenario_id, revision_id, release_name="새 공식")
    second = repository.latest_official_release()
    assert second is not None and second.release_no == first.release_no + 1
    # 30초 확인 칸 안 — 머리 띠와 칩 모두 앞 공식버전(전에는 칩만 저장소 새 값이었다).
    assert official_pair() == (f"공식 v{first.release_no}", [first.revision_id, first.release_no])
    calc_entry.forget_official_recheck()
    assert official_pair() == (
        f"공식 v{second.release_no}",
        [second.revision_id, second.release_no],
    )


# --------------------------------------------------------------------------- 라인 그룹
def _line_class(blocks: dict[str, Any]) -> dict[str, Any] | None:
    row: dict[str, Any] | None = blocks["home/card.view"]["line_class"]
    return row


def test_an_unreadable_process_group_profile_only_leaves_the_group_row_out(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """test_home_page::test_an_unreadable_process_group_profile_only_leaves_the_group_row_out —
    대응을 읽지 못하면 카드 「라인 그룹」 줄 · 팝업 그룹 단추가 빠질 뿐 화면 · 팝업은 멈추지
    않는다."""
    import duckdb
    from test_home_page import _save_process_groups

    from capa_simulation.persistence import cache

    data = _view(scene.app)
    options = list(data["resolved"]["include"])
    _save_process_groups(scene.database, [(options[0], "FRONT")])
    blocks = _blocks(scene.app)
    row = _line_class(blocks)
    assert row is not None and [item["group"] for item in row["items"]] == ["FRONT"]
    picker = json.loads(http(scene.app, "GET", "/api/v1/views/home/process-filter").body)["data"]
    assert [item["group"] for item in picker["blocks"]["home/process_filter"]["group_buttons"]] == [
        "FRONT"
    ]

    calls: list[str] = []

    def unreadable(database_path: str) -> Any:
        calls.append(database_path)
        raise duckdb.IOException("DEMO 읽기 실패")

    monkeypatch.setattr(cache, "load_global_process_group", unreadable)
    blocks = _blocks(scene.app)
    assert calls
    assert "home/error" not in blocks
    assert _line_class(blocks) is None
    assert "라인 그룹" not in blocks["home/card.view"]["items"]
    response = http(scene.app, "GET", "/api/v1/views/home/process-filter")
    assert response.status == 200, response.body[:400]
    popup = json.loads(response.body)["data"]["blocks"]["home/process_filter"]
    assert not popup.get("group_buttons")
    assert popup["items"]
    assert [note["code"] for note in blocks["home/alerts"]["items"]] == ["HM-02", "HM-04"]


def test_the_line_class_paints_by_the_applied_set_and_ignores_processes_outside_this_period(
    scene: Scene,
) -> None:
    """test_home_page::test_the_line_class_paints_by_the_applied_set_and_keeps_processes_outside_this_period
    의 서버 몫 — 칠함은 판정 대상 가운데 이번 선택지 안 공정이 그룹 공정과 같은 집합일 때(차례 ·
    선택지 밖 공정은 보지 않음), 하나라도 더 켜지면 칠하지 않는다. 누름 뒤 값은 브라우저 장면 몫."""
    from test_home_page import _save_process_groups

    options = list(_view(scene.app)["resolved"]["include"])
    assert len(options) >= 3
    hidden_on = "DEMO_HIDDEN_ON"
    _save_process_groups(scene.database, [(options[0], "FRONT"), (options[2], "FRONT")])
    data = _view(scene.app, include=[options[2], hidden_on, options[0]], seen=[*options, hidden_on])
    assert set(data["resolved"]["include"]) == {options[0], options[2], hidden_on}
    row = _line_class(data["blocks"])
    assert row is not None
    assert [(item["group"], item["painted"], item["disabled"]) for item in row["items"]] == [
        ("FRONT", True, False)
    ]
    assert row["applied"] == [options[0], options[2]]
    data = _view(
        scene.app,
        include=[options[2], options[0], options[1], hidden_on],
        seen=[*options, hidden_on],
    )
    row = _line_class(data["blocks"])
    assert row is not None
    assert [(item["group"], item["painted"]) for item in row["items"]] == [("FRONT", False)]


def test_a_stopped_home_keeps_the_line_class_row_locked(scene: Scene) -> None:
    """test_home_page::test_a_stopped_home_keeps_the_line_class_row_locked_in_place 의 서버 몫 —
    계산이 멈춘 요청에도 「라인 그룹」 줄이 서고 대응 있는 그룹 단추가 모두 잠기며 풍선이 까닭이다
    (칠함 없음). 공정 필터 칸은 잠긴다. 자리 · 기준값은 브라우저 장면 몫."""
    from test_home_page import _publish_blank_run_rate, _save_process_groups

    options = list(_view(scene.app)["resolved"]["include"])
    _save_process_groups(scene.database, [(options[0], "PKG"), (options[1], "FRONT")])
    _publish_blank_run_rate(scene.database)
    calc_entry.forget_rechecks()
    blocks = _blocks(scene.app)
    assert blocks["home/error"]["code"] == "HM-01"
    row = _line_class(blocks)
    assert row is not None and row["stopped"] is True
    assert [(i["group"], i["painted"], i["disabled"], i["help"]) for i in row["items"]] == [
        ("FRONT", False, True, home_view.LINE_CLASS_STOPPED_HELP),
        ("PKG", False, True, home_view.LINE_CLASS_STOPPED_HELP),
    ]
    field = next(r for r in blocks["home/conditions"]["rows"] if r.get("slug") == "process_filter")
    assert field["disabled"] is True
    items = blocks["home/card.view"]["items"]
    # 카드 글 차례 — 칩 셋 뒤에 「라인 그룹」 줄(지금 앱 사이드바 키 차례와 같음).
    assert items.index("라인 그룹") == items.index("Case2") + 1


@pytest.mark.parametrize(
    ("groups", "columns"),
    [
        (("FRONT", "PKG", "MI", "TEST"), None),
        (("FRONT", "PKG", "MI", "TEST", "FDY"), 3),
        (("FRONT", "PKG", "MI", "TEST", "FDY", "물류"), 3),
    ],
)
def test_more_than_four_line_class_buttons_ask_for_a_three_column_grid(
    scene: Scene, groups: tuple[str, ...], columns: int | None
) -> None:
    """test_home_page::test_more_than_four_line_class_buttons_stand_three_to_a_row_in_equal_widths
    의 서버 몫 — 넷을 넘으면 격자 3 칸, 넷 이하면 한 줄. 이번 선택지에 없는 그룹 단추도 잠긴 채 칸
    하나. 실제 폭 · 줄 차례는 브라우저 장면 몫."""
    from test_home_page import _save_process_groups

    from capa_simulation.services.process_group import PROCESS_GROUPS

    options = list(_view(scene.app)["resolved"]["include"])
    pairs = [
        (options[index] if index < len(options) else f"DEMO_ABSENT_{index}", group)
        for index, group in enumerate(groups)
    ]
    _save_process_groups(scene.database, pairs)
    row = _line_class(_blocks(scene.app))
    assert row is not None
    assert [item["group"] for item in row["items"]] == sorted(groups, key=PROCESS_GROUPS.index)
    assert row["columns"] == columns


# --------------------------------------------------------------------------- 선행 B/O
def test_the_advance_leaves_the_bottleneck_capa_alone_without_line_groups(scene: Scene) -> None:
    """test_home_page::test_advance_scales_the_plan_and_rate_but_leaves_capacity_alone 의 새 서버
    몫 — 라인 그룹을 하나도 저장하지 않아 어느 공정 확보율에도 변동률이 걸리지 않는 극단에서 선행
    B/O 를 켜면 Density 만 넣은 만큼 늘고 B/N Capa 막대는 그대로다(선행은 B/N 과 확보율을 바꿀
    수 있고 Capa 는 바꾸지 않는다)."""

    def traces(blocks: dict[str, Any]) -> dict[str, Any]:
        return {trace.get("name"): trace for trace in blocks["home/lob.months"]["data"]}

    before = traces(_bootstrapped(scene))
    label = str(before["Density"]["customdata"][0][0])
    month = 200000 + int(label.replace(".", ""))
    profile = json.loads(http(scene.app, "GET", "/api/v1/home/settings").body)["data"]
    _post(
        scene.app,
        "/profiles/advance-load",
        {
            "months": [month],
            "values": [2.5],
            "expected_version": profile["advance_load"]["version"],
        },
        method="PUT",
    )

    after = traces(_blocks(scene.app, advance=1))
    assert after["Density"]["y"][0] == pytest.approx(before["Density"]["y"][0] + 2.5)
    assert after["B/N 공정"]["y"] == pytest.approx(before["B/N 공정"]["y"])

    # 막대 글(확보율 — 풍선 · 판정 색 · 과부족 보기가 같은 값)은 늘어난 계획을 따른다 — 그 달 B/N
    # Capa ÷ 선행 반영 Density(2026-12-15 보드 NA-RULE 메모 답). 막대 높이는 그대로라 같은 높이에
    # 더 낮은 확보율이 적힌다.
    def rate_at(trace: dict[str, Any]) -> float:
        row = next(row for row in trace["customdata"] if str(row[0]) == label)
        return float(row[1])

    plan_before, plan_after = before["Density"]["y"][0], after["Density"]["y"][0]
    assert rate_at(after["B/N 공정"]) == pytest.approx(
        rate_at(before["B/N 공정"]) * plan_before / plan_after
    )
    gap = traces(_blocks(scene.app, advance=1, lob_chart="gap"))["B/N 공정"]
    at = next(i for i, row in enumerate(gap["customdata"]) if str(row[0]) == label)
    assert gap["y"][at] == pytest.approx((rate_at(after["B/N 공정"]) - 1) * 100)


# --------------------------------------------------------------------------- 그림 · 기준
def test_the_lob_panel_border_closes_on_the_bottom_edge(scene: Scene) -> None:
    """test_home_page::test_the_lob_panel_border_closes_on_the_bottom_edge — 새 서버가 싣는 LOB
    이름표 그림(`home/lob.labels`)의 맨 아래 가로선이 그림 높이의 맨 아랫줄이고 위 테두리와 같은
    굵기다."""
    from capa_simulation.components.home_dimensions import (
        LOB_BOTTOM_MARGIN_PX,
        LOB_TOP_MARGIN_PX,
    )

    for theme in ("light", "dark"):
        figure = _blocks(scene.app, theme=theme)["home/lob.labels"]
        layout = figure["layout"]
        plot_area = layout["height"] - LOB_TOP_MARGIN_PX - LOB_BOTTOM_MARGIN_PX
        horizontals = [
            shape
            for shape in layout.get("shapes") or []
            if shape.get("type") == "line" and shape.get("y0") == shape.get("y1")
        ]
        assert horizontals, "가로선이 하나도 없다"
        bottom_y = min(shape["y0"] for shape in horizontals)
        assert bottom_y <= 0
        bottom_px = LOB_TOP_MARGIN_PX + plot_area * (1 - bottom_y)
        assert bottom_px == pytest.approx(layout["height"])

        def widest(target_y: float, shapes: list[dict[str, Any]] = horizontals) -> float:
            return float(max(shape["line"]["width"] for shape in shapes if shape["y0"] == target_y))

        assert widest(bottom_y) == widest(1)


def test_a_stored_half_step_threshold_opens_whole_and_saves_as_it(scene: Scene) -> None:
    """test_threshold_editor::test_a_stored_half_step_threshold_opens_as_its_whole_percent_and_saves_as_it
    — 옛 관례 반 칸(1.095 · 0.995 · 1.195)은 칸에 110 · 100 · 120 으로 서고, 손대지 않은 저장은 쓰지
    않으며, 한 칸을 고쳐 저장하면 손대지 않은 칸도 정수 % 의 T/100 으로 저장된다(지금 앱 저장소로
    다시 읽음)."""
    from capa_simulation.components.home_preference import THRESHOLD_UNCHANGED_MESSAGE
    from capa_simulation.persistence import securement_threshold_store
    from capa_simulation.persistence.cache import clear_global_securement_threshold_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    _bootstrapped(scene)
    repository = DuckDBScenarioRepository(scene.database)
    view = json.loads(http(scene.app, "GET", "/api/v1/home/settings").body)["data"]
    months = view["inputs"]["months"]
    assert 202602 in months
    with repository._write_transaction() as connection:
        securement_threshold_store.replace_global_securement_threshold(
            connection,
            default_secure=1.095,
            default_warning=0.995,
            prepared_rows=pd.DataFrame(
                {
                    "생산계획년월": pd.Series([202602], dtype="int64"),
                    "확보 기준": pd.Series([1.195], dtype="float64"),
                    "경고 기준": pd.Series([None], dtype="float64"),
                }
            ),
            source="옛 저장",
            expected_version=0,
        )
    clear_global_securement_threshold_cache()
    view = json.loads(http(scene.app, "GET", "/api/v1/home/settings").body)["data"]
    threshold = view["threshold"]
    assert (threshold["secure"], threshold["warning"]) == (110, 100)
    cells = dict(zip(months, threshold["monthly"], strict=True))
    assert cells[202602][0] == 120
    assert "확보 110% · 경고 100%" in threshold["caption"]

    def save(secure: float, warning: float) -> dict[str, Any]:
        return _post(
            scene.app,
            "/profiles/securement-threshold",
            {
                "secure": secure,
                "warning": warning,
                "months": months,
                "monthly": threshold["monthly"],
                "expected_version": threshold["version"],
            },
            method="PUT",
        )

    answer = save(threshold["secure"], threshold["warning"])
    assert answer["data"]["status"] == "unchanged"
    assert answer["data"]["message"] == THRESHOLD_UNCHANGED_MESSAGE
    unchanged = DuckDBScenarioRepository(scene.database).load_global_securement_threshold()
    assert (unchanged.version, unchanged.default_secure) == (1, 1.095)

    answer = save(threshold["secure"], 99)
    assert "refused" not in answer["data"], answer
    profile = DuckDBScenarioRepository(scene.database).load_global_securement_threshold()
    assert profile.version == 2
    assert (profile.default_secure, profile.default_warning) == pytest.approx((1.1, 0.99))
    assert profile.rows["확보 기준"].tolist() == pytest.approx([1.2])


def test_the_preset_dialog_lists_presets_saved_after_home_last_read(scene: Scene) -> None:
    """test_home_page::test_the_preset_dialog_lists_presets_saved_after_home_last_ran — 「주요공정
    히트맵」 팝업 창구는 열 때 공용 프리셋을 다시 읽는다. 화면 값 묶음을 받은 뒤 다른 세션이 「HOME
    설정」 창구로 이름을 바꾸고 새 프리셋을 만들면, 칸 글은 받은 묶음 그대로이고 팝업 목록 ·
    미리보기는 새 묶음이다(이름이 바뀐 프리셋이 옛 이름으로 남지 않는다)."""
    options = list(_view(scene.app)["resolved"]["include"])

    def make(name: str, processes: list[str]) -> None:
        key = json.loads(http(scene.app, "GET", "/api/v1/home/settings").body)["data"]
        key = key["key_process"]
        answer = _post(
            scene.app,
            "/profiles/key-process-presets",
            {
                "action": "save",
                "target": None,
                "name": name,
                "processes": processes,
                "seen": {
                    "version": key["version"],
                    "default": key["default"] or "",
                    "target": "＋ 새 프리셋",
                    "processes": [],
                },
            },
            method="PUT",
        )
        assert "refused" not in answer["data"], answer

    make("A 그룹", options[:1])
    make("B 그룹", options[1:3])
    data = _view(scene.app)
    blocks = data["blocks"]
    presets = blocks["home/key_process.presets"]
    names = [item["name"] for item in presets["items"]]
    assert len(names) >= 2, names
    field = next(r for r in blocks["home/conditions"]["rows"] if r.get("slug") == "key_process")
    shown_value = field["value"]
    settings_view = json.loads(http(scene.app, "GET", "/api/v1/home/settings").body)["data"]
    key = settings_view["key_process"]
    renamed = names[1]
    renamed_processes = next(p["processes"] for p in key["presets"] if p["name"] == renamed)
    new_name = f"{renamed} 새 이름"
    answer = _post(
        scene.app,
        "/profiles/key-process-presets",
        {
            "action": "save",
            "target": renamed,
            "name": new_name,
            "processes": renamed_processes,
            "seen": {
                "version": key["version"],
                "default": key["default"] or "",
                "target": renamed,
                "processes": renamed_processes,
            },
        },
        method="PUT",
    )
    assert "refused" not in answer["data"], answer

    query = _q(preset=data["resolved"]["preset"])
    response = http(scene.app, "GET", f"/api/v1/views/home/key-process-presets?{query}")
    assert response.status == 200, response.body[:400]
    fresh = json.loads(response.body)["data"]["blocks"]["home/key_process.presets"]
    fresh_names = [item["name"] for item in fresh["items"]]
    assert renamed not in fresh_names and new_name in fresh_names
    assert fresh_names.index(new_name) == names.index(renamed)
    assert fresh["applied"] == presets["applied"]
    preview = next(item["preview"] for item in fresh["items"] if item["name"] == new_name)
    assert preview == next(item["preview"] for item in presets["items"] if item["name"] == renamed)
    # 칸 글은 받은 묶음 그대로 — 다음 화면 값 묶음에 바뀐다.
    assert field["value"] == shown_value
    again = _blocks(scene.app, preset=new_name)
    after = next(r for r in again["home/conditions"]["rows"] if r.get("slug") == "key_process")
    assert after["value"].startswith(f"{new_name} · ")


def test_a_loaded_revision_brings_its_preset_conditions_and_keeps_its_legacy_thresholds(
    scene: Scene,
) -> None:
    """test_e2e_scenario_switch::test_the_preset_owned_conditions_come_back_from_the_loaded_revision
    의 서버 몫 — 불러온 리비전(조회기간을 주지 않은 첫 요청)의 조회기간 · 공정 선택은 그 리비전
    프리셋이고 앱 기본값으로 떨어지지 않는다. 화면이 없는 옛 판정 기준 두 값(지금 앱은 세션 칸에
    올렸다가 저장 프리셋에 다시 싣는다)은 그 탭이 새 리비전을 저장해도 불러온 프리셋 값 그대로
    실린다(지금 앱이 읽는 저장소 값으로 확인)."""
    from capa_simulation.persistence.models import ScenarioCreate
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.settings import MONTH_SELECTION_END, MONTH_SELECTION_START

    options = list(_view(scene.app)["resolved"]["include"])
    repository = DuckDBScenarioRepository(scene.database)
    official = repository.latest_official_release()
    assert official is not None
    base = repository.load_revision(official.revision_id)
    preset = replace(
        base.preset,
        start_month=202602,
        end_month=202607,
        included_processes=(options[2], options[0], options[1]),
        secure_threshold=1.2,
        warning_threshold=1.05,
    )
    assert (preset.start_month, preset.end_month) != (MONTH_SELECTION_START, MONTH_SELECTION_END)
    created = repository.create_scenario(
        ScenarioCreate(
            scenario_name="DEMO 프리셋 리비전",
            source_simulation_code="PRESET-1",
            source_simulation_name="DEMO 프리셋 리비전",
            source_type="DUCKDB_SCENARIO_CLONE",
            pipeline_version="duckdb-rq-snapshot-v3",
        ),
        {name: frame.copy() for name, frame in base.tables.items()},
        preset,
    )
    revision = str(created.revision.revision_id)
    data = _view(scene.app, source=f"revision:{revision}")
    assert data["meta"]["period"] == [202602, 202607]
    assert data["meta"]["applied"] == [202602, 202607]
    picker = json.loads(
        http(scene.app, "GET", f"/api/v1/views/home/process-filter?source=revision:{revision}").body
    )["data"]["blocks"]["home/process_filter"]
    shown = [p for p in picker["options"] if p in options[:3]]
    assert data["resolved"]["include"][: len(shown)] == shown
    assert set(data["resolved"]["include"]) == set(options[:3])
    field = next(
        r for r in data["blocks"]["home/conditions"]["rows"] if r.get("slug") == "process_filter"
    )
    assert field["value"] == home_view.process_field_value(len(shown), len(picker["options"]))

    # 화면은 그 리비전을 불러온 탭에서 저장한다(불러오기 확인 — 서버가 불러올 때 본 최신을 적는다).
    loaded = http(
        scene.app,
        "GET",
        f"/api/v1/scenario-mgmt/activation?revision={revision}",
        headers={"x-capa-tab": "w7-preset-tab"},
    )
    assert loaded.status == 200, loaded.body
    response = http(
        scene.app,
        "POST",
        "/api/v1/scenario-edits/revision",
        headers={"content-type": "application/json", "x-capa-tab": "w7-preset-tab"},
        body=json.dumps(
            {
                "source": f"revision:{revision}",
                "name": "DEMO 공정 좁힘",
                "note": "",
                "include": [options[0]],
            }
        ).encode("utf-8"),
    )
    body = json.loads(response.body)
    assert response.status == 200 and body["data"]["saved"] is True, body
    saved = repository.load_revision(body["data"]["revision_id"]).preset
    assert (saved.secure_threshold, saved.warning_threshold) == (1.2, 1.05)
    assert (saved.start_month, saved.end_month) == (202602, 202607)
    assert saved.included_processes == (options[0],)


def test_the_popup_group_buttons_carry_only_processes_of_this_period(scene: Scene) -> None:
    """test_home_page::test_a_process_group_button_leaves_processes_outside_this_period_as_they_were
    의 서버 몫 — 공정 필터 팝업 재료의 그룹 단추는 그룹 공정 가운데 이번 선택지 안 것만 싣고(숨은
    FRONT 공정은 빠짐), 판정 대상 `applied` 는 세션 값에만 남은 켜진 공정을 그대로 싣는다(화면
    「적용」 이 그 공정을 붙인다 — 누름 뒤 값은 화면 시험 HomeHidden.test.tsx)."""
    from test_home_page import _save_process_groups

    options = list(_view(scene.app)["resolved"]["include"])
    hidden_on, hidden_front = "DEMO_HIDDEN_ON", "DEMO_HIDDEN_FRONT"
    _save_process_groups(
        scene.database,
        [(options[1], "FRONT"), (hidden_front, "FRONT"), (options[0], "PKG"), (hidden_on, "PKG")],
    )
    query = _q(include=[*options, hidden_on], seen=[*options, hidden_on])
    response = http(scene.app, "GET", f"/api/v1/views/home/process-filter?{query}")
    assert response.status == 200, response.body[:400]
    picker = json.loads(response.body)["data"]["blocks"]["home/process_filter"]
    buttons = {item["group"]: item["members"] for item in picker["group_buttons"]}
    assert buttons == {"FRONT": [options[1]], "PKG": [options[0]]}
    assert picker["applied"][-1] == hidden_on
    assert set(picker["applied"]) == {*options, hidden_on}
    assert hidden_on not in picker["included"] and hidden_on not in picker["options"]
