# Purpose: Space 현황 창구(화면 묶음 · 층 사용 · 편집본 저장)가 지금 화면과 같은 값을 내는지 본다.

"""새 서버 Space 현황 화면 창구(`api.space_status` · `api.space_draft`).

- **읽기** — 지금 화면(`app_pages/space_status.py`)을 AppTest 로 돌린 FAB 전체 첫 회차의 층
  목록 두 표 · 「설비 찾기」 · 「층 바로 가기」 선택지 · 「Space 도면」 상자 토글 · 「Space 조건」
  카드와 창구가 같은 DB · 같은 날로 지은 값을 견준다.
- **쓰기** — 창구로 층 사용 · 배치(층 적용 → 배치 저장) · FAB 배치를 저장한 뒤 지금 화면을 다시
  돌려 같은 결과를 읽는지 본다(결정 1 — 지금 화면이 부르는 같은 저장소 함수).

DB 는 합성 데모 fleet(`equipment_samples` — 오늘 기준)을 저장본 하나로 세운 사본이다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http
from streamlit.testing.v1 import AppTest
from test_space_unit_search import (
    _search,
    calls,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)
from test_web_space_editor import (
    EDGE_INACTIVE_FLOOR,
    _canonical,
    _edge_master,
    _page_run,
    _saved_fleet,
)

from capa_simulation import settings
from capa_simulation.api import space_editor, space_status
from capa_simulation.api.space_draft import STORE
from capa_simulation.components import space_layout_editor
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_equipment_snapshot_cache,
    clear_floor_layout_cache,
    clear_floor_state_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import sample_equipment_master
from capa_simulation.services.fab_layout import floor_label, floor_param

UNIT_SEARCH_KEY = "space_status_unit_search"
FLOOR_JUMP_FAB_KEY = "space_status_floor_jump_fab"


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    """편집본(프로세스 메모리) · 캐시를 시험마다 비우고, 「DB 폴더를 받은 서버」 표지를 세운다."""
    from capa_simulation.api import app

    STORE.clear()
    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before
    STORE.clear()


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []  # noqa: F811 — 들인 픽스처 이름과 겹치는 지역 이름

    def stand_in(**kwargs: Any) -> None:
        calls.append({"key": kwargs["key"], "data": kwargs["data"]})

    monkeypatch.setattr(space_layout_editor, "_EDITOR", stand_in)
    return calls


@pytest.fixture
def fleet(tmp_path: Path) -> Path:
    from datetime import date

    return _saved_fleet(
        tmp_path / "space_status.duckdb", sample_equipment_master(anchor_date=date.today())
    )


@pytest.fixture
def clean_fleet(tmp_path: Path) -> Path:
    """기존 보유대수 예시 행이 없는 저장본 — 「배치 저장」 의 예시 행 막기(지금 화면과 같은 벽)에
    걸리지 않게 기존 보유대수를 비운 합성 fleet."""
    from datetime import date

    from capa_simulation.services.equipment_contract import empty_equipment_baseline
    from capa_simulation.services.equipment_samples import sample_downtime_schedule

    database = tmp_path / "space_status_clean.duckdb"
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    repository.save_snapshot(
        empty_equipment_baseline(),
        sample_equipment_master(anchor_date=date.today()),
        sample_downtime_schedule(anchor_date=date.today()),
    )
    clear_equipment_repository()
    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name(f"{database.stem}_simulation.duckdb")
    return database


def test_save_refuses_untouched_example_rows_like_the_page(fleet: Path) -> None:
    """기존 보유대수에 손대지 않은 예시 행이 남은 저장본이면 「배치 저장」 이 지금 화면과 같은 글로
    거절하고 아무것도 쓰지 않는다(`save_equipment_buffer` 의 예시 행 막기)."""
    app = _api(fleet)
    located = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None).rows[
        "located"
    ]
    floor = floor_param((str(located.iloc[0]["동"]), str(located.iloc[0]["층"])))
    _, body = _moved_apply(app, floor)
    _send(app, "POST", f"/space/floors/{floor}/apply", body)
    before = fleet.read_bytes()
    _, saved = _send(app, "POST", "/space/draft/save", {"note": ""})
    assert saved["saved"] is False and "예시 행이" in saved["message"]
    assert fleet.read_bytes() == before


@pytest.fixture
def edge_fleet(tmp_path: Path) -> Path:
    return _saved_fleet(
        tmp_path / "space_status_edge.duckdb",
        _edge_master(),
        inactive={EDGE_INACTIVE_FLOOR: "UNUSED"},
    )


def _api(database: Path) -> Any:
    from starlette.applications import Starlette
    from starlette.routing import Mount

    from capa_simulation.api.app import ApiHeaders

    settings.EQUIPMENT_DUCKDB_PATH = database
    return ApiHeaders(
        Starlette(
            routes=[Mount("/api/v1", routes=[*space_editor.routes(), *space_status.routes()])]
        )
    )


def _get(app: Any, path: str) -> dict[str, Any]:
    answer = http(app, "GET", f"/api/v1{path}")
    assert answer.status == 200, answer.body
    data: dict[str, Any] = json.loads(answer.body)["data"]
    return data


def _send(app: Any, method: str, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    answer = http(
        app,
        method,
        f"/api/v1{path}",
        body=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    parsed: dict[str, Any] = json.loads(answer.body)
    return answer.status, parsed.get("data", parsed)


def _forget_caches() -> None:
    """지금 화면을 다시 돌리기 전에 — 다른 프로세스의 화면이 새로 여는 것과 같게 캐시를 비운다."""
    import streamlit as st

    st.cache_data.clear()
    clear_equipment_snapshot_cache()
    clear_floor_layout_cache()
    clear_floor_state_cache()
    clear_equipment_repository()


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return _canonical(frame.reset_index(drop=True).to_dict(orient="records"))  # type: ignore[no-any-return]


def _page_tables(app: AppTest) -> list[pd.DataFrame]:
    return [frame.value for frame in app.dataframe]


# --------------------------------------------------------------------------- 읽기
def test_screen_view_matches_the_page_fab_round(
    edge_fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """FAB 전체 첫 회차 — 층 목록 두 표 · 설비 찾기 · 층 바로 가기 · 카드가 지금 화면과 같다.
    「설비 찾기」 칸은 FAB 도면 도구 줄(섬)이라 후보는 도면 data `find` 와 같은 차례이고, 「Space
    도면」 상자에는 찾기 줄이 없다(지금 화면도 상자에서 걷음)."""
    page, fab = _page_run(edge_fleet, captured, floor=None)
    view = _get(_api(edge_fleet), "/views/space-status")
    screen = view["screen"]
    tables = _page_tables(page)
    assert len(tables) == 2  # 사용 층 · 비활성 층(가장자리 표본은 비활성 층이 하나)
    for frame, payload in zip(
        tables, (screen["floorList"]["active"], screen["floorList"]["inactive"]), strict=True
    ):
        mine = pd.DataFrame(payload["rows"], columns=[c["name"] for c in payload["columns"]])
        assert list(mine.columns) == list(frame.columns)
        assert _records(mine) == _records(frame)
    assert screen["floorList"]["inactiveLabel"] == "비활성 층 1개"
    assert fab["data"]["scope"] == "fab"
    assert list(screen["search"]["targets"]) == [unit[0] for unit in fab["data"]["find"]["units"]]
    assert not [box for box in page.selectbox if box.key == UNIT_SEARCH_KEY]
    assert screen["search"]["label"] not in [row[1] for row in view["blocks"]["space_status/box"]]
    jump = page.selectbox(key=FLOOR_JUMP_FAB_KEY)
    inactive = floor_label(EDGE_INACTIVE_FLOOR)
    assert inactive not in jump.options
    blocks = view["blocks"]
    assert blocks["space_status/box"][1][5:] == list(jump.options)
    radio = page.radio(key="space_color_basis")
    card = screen["card"]
    assert card["options"] == list(radio.options) and card["value"] == radio.value
    assert card["help"] == radio.help
    checks = [box for box in page.checkbox if box.key and box.key.startswith("space_color_")]
    assert [group["name"].replace("~", "\\~") for group in card["groups"]] == [
        box.label for box in checks
    ]


def test_floor_list_rows_carry_the_floor_they_open(edge_fleet: Path) -> None:
    """층 목록 두 표(화면 재료 · 지문 덩이)의 줄마다 누르면 열 층 낱말(`floors`)이 그 줄의 동 · 층
    이다 — 줄 수 · 차례가 같다. 지문은 이 열쇠 목록을 견주지 않아(표 칸만) 서버 시험이 지킨다(11차
    반박 F5 — 화면 `FloorTable` 이 `floors[i]` 로 층을 연다)."""
    view = _get(_api(edge_fleet), "/views/space-status")
    tables = [
        view["screen"]["floorList"]["active"],
        view["screen"]["floorList"]["inactive"],
        view["blocks"]["space_status/floors.active"],
        view["blocks"]["space_status/floors.inactive"],
    ]
    for payload in tables:
        names = [column["name"] for column in payload["columns"]]
        building, floor = names.index("동"), names.index("층")
        assert payload["rows"], payload
        assert payload["floors"] == [
            floor_param((str(row[building]), str(row[floor]))) for row in payload["rows"]
        ]
    assert floor_param(EDGE_INACTIVE_FLOOR) in tables[1]["floors"]
    assert floor_param(EDGE_INACTIVE_FLOOR) not in tables[0]["floors"]


def test_search_targets_open_the_floor_the_page_opens(
    edge_fleet: Path,
    calls: list[dict[str, Any]],  # noqa: F811 — 들인 픽스처
) -> None:
    """「설비 찾기」 로 고른 설비마다 열 층 · 맞출 호기 · 안내 한 마디가 지금 화면 콜백과 같다 —
    도면 밖 호기(미배치 · 레이아웃 제외)는 그 층을 열고 까닭 한 마디를 낸다. 지금 화면은 FAB 도면
    도구 줄 칸이 보낸 `find` 를 콜백으로 받는다(`test_space_unit_search` 대역)."""
    view = _get(_api(edge_fleet), "/views/space-status")
    targets = view["screen"]["search"]["targets"]
    unplaced = targets["DEMO-EDGE-U2"]
    assert unplaced["floor"] == "C2-2F" and unplaced["place"] == "unplaced"
    assert "미배치(좌표 없음)" in unplaced["message"]
    placed = next(item for item in targets.values() if item["place"] == "placed")
    assert placed["message"] is None and placed["focus"]
    page, _ = _page_run(edge_fleet, calls, floor=None)
    _search(page, "DEMO-EDGE-U2")
    assert page.session_state["space_status_selected_building"] == "C2"
    assert page.session_state["space_status_selected_floor"] == "2F"


def test_the_fab_find_rides_the_drawing_and_asks_like_a_block_while_a_floor_draft_waits(
    edge_fleet: Path,
) -> None:
    """「설비 찾기」 칸은 FAB 도면 섬 도구 줄이다 — 후보는 도면 data `find`(층 이름 한 번씩 · 줄마다
    층 번호)이고 화면 묶음 후보(열 층 · 맞춤 · 알림)와 이름 · 층이 같다. 층 사용 초안을 든 화면
    (`openConfirm=1`)이면 블록 열기와 같은 확인 글(`{target}` 은 그 설비의 층)이 실려 섬이 묻고
    「확인」 을 `discard` 로 보낸다. 섬이 보내는 `find` 는 이벤트 목록에 있다."""
    from capa_simulation.components.space_floor_list import FLOOR_OPEN_CONFIRM

    app = _api(edge_fleet)
    targets = _get(app, "/views/space-status")["screen"]["search"]["targets"]
    for path in ("/space/fab/view", "/space/fab/view?openConfirm=1"):
        editor = _get(app, path)["editor"]
        found = editor["data"]["find"]
        assert "find" in editor["events"]
        assert [unit[0] for unit in found["units"]] == list(targets)
        assert {
            name: floor_param(space_editor.parse_floor(found["floors"][index].replace(" ", "-")))
            for name, index in found["units"]
        } == {name: item["floor"] for name, item in targets.items()}
        confirm = editor["data"]["openConfirm"]
        assert confirm == (FLOOR_OPEN_CONFIRM if path.endswith("=1") else "")
    assert "{target}" in FLOOR_OPEN_CONFIRM


def test_the_floor_state_reason_help_is_plain_text(fleet: Path) -> None:
    """층 사용 편집표 「사유」 머리 풍선은 평문이다 — 지금 칸 풍선(마크다운)이 예시 글 괄호에 단
    막음 역빗금이 새 칸 머리 풍선(평글로 그림)에 실리지 않고, 지금 풍선이 그리는 글자 그대로다."""
    help_text = _get(_api(fleet), "/space/floor-states")["help"]["reason"]
    assert "「생산라인 아님(사무·창고 등)」" in help_text and "\\" not in help_text, help_text


def test_the_plain_text_undoes_every_markdown_escape() -> None:
    """`space_draft.plain_text` 는 `literal_markdown` 의 거꿀이다 — 막은 ASCII 구두점 모두(「/」 ·
    「:」 · 「%」 · 「&」 도)의 역빗금을 걷어, 이름에 그 글자가 든 알림 · 확인 글이 새 화면 평글에
    역빗금째 실리지 않는다."""
    import string

    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.components.literal_markdown import literal_markdown

    every = f"C1/2F A:B 50% R&D 「{string.punctuation}」"
    assert plain_text(literal_markdown(every)) == every


# --------------------------------------------------------------------------- 층 사용
def test_a_refused_open_warns_with_the_page_line_for_every_floor(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """층 사용 초안이 있는데 확인 없이 온 열기(섬 확인 글이 닿기 전의 「설비 찾기」)는 지금 화면처럼
    초안을 두고 층 목록 알림 칸에 경고 한 줄을 낸다 — 편집표 재료 `openRefused` 의 글은 층마다 지금
    `floor_open_allowed` 가 내는 글(맨 글)과 같다."""
    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.components import space_floor_list as sfl
    from capa_simulation.services.fab_layout import FLOOR_KEYS

    editor = _get(_api(fleet), "/space/floor-states")
    refused = editor["openRefused"]
    assert set(refused) == {floor_param(key) for key in FLOOR_KEYS}

    said: list[tuple[str, str]] = []
    monkeypatch.setattr(sfl, "floor_state_draft_pending", lambda: True)
    monkeypatch.setattr(sfl, "_notice", lambda kind, text: said.append((kind, text)))
    for key in FLOOR_KEYS:
        assert sfl.floor_open_allowed(key, discard=False) is False
        kind, text = said.pop()
        assert kind == "warning"
        assert refused[floor_param(key)] == plain_text(text) == space_status.floor_open_refused(key)


def test_floor_state_save_is_what_the_page_reads(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """빈 층을 끄면 확인 없이 저장되고(감사 · 버전 +1), 호기 남은 층을 끄면 먼저 확인을 돌려준다 —
    확인 목록을 실어 다시 보내면 저장된다. 지금 화면은 저장한 층을 비활성 표에서 읽는다."""
    app = _api(fleet)
    editor = _get(app, "/space/floor-states")
    version = editor["version"]
    empty = next(row for row in editor["rows"] if row["units"] == 0)
    status, saved = _send(
        app,
        "PUT",
        "/space/floor-states",
        {"floors": {empty["floor"]: "UNUSED"}, "expectedVersion": version},
    )
    assert status == 200 and saved["saved"] is True, saved
    assert saved["message"].startswith("층 사용 설정을 저장했습니다 — 비활성 1개")
    busy = next(row for row in editor["rows"] if row["units"] > 0)
    body = {
        "floors": {empty["floor"]: "UNUSED", busy["floor"]: "점검 중"},
        "expectedVersion": saved["version"],
    }
    _, asked = _send(app, "PUT", "/space/floor-states", body)
    assert asked["saved"] is False and asked["confirm"]["floors"][0][0] == floor_label(
        (busy["동"], busy["층"])
    )
    _, stale = _send(app, "PUT", "/space/floor-states", {**body, "expectedVersion": version})
    assert stale["saved"] is False and stale["kind"] == "warning" and stale["restart"]
    _, done = _send(
        app, "PUT", "/space/floor-states", {**body, "confirmed": asked["confirm"]["floors"]}
    )
    assert done["saved"] is True, done
    _forget_caches()
    page, _ = _page_run(fleet, captured, floor=None)
    inactive = _page_tables(page)[1]
    assert set(zip(inactive["동"], inactive["층"], strict=True)) == {
        (empty["동"], empty["층"]),
        (busy["동"], busy["층"]),
    }
    assert "점검 중" in set(inactive["사유"])


def test_floor_state_refuses_bad_reasons_and_no_change(fleet: Path) -> None:
    app = _api(fleet)
    version = _get(app, "/space/floor-states")["version"]
    _, long = _send(
        app,
        "PUT",
        "/space/floor-states",
        {"floors": {"C1-4F": "가" * 30}, "expectedVersion": version},
    )
    assert long["saved"] is False and "20자까지" in long["message"]
    _, same = _send(app, "PUT", "/space/floor-states", {"floors": {}, "expectedVersion": version})
    assert same == {"saved": False, "kind": "info", "message": "바뀐 층이 없습니다."}
    status, _ = _send(
        app, "PUT", "/space/floor-states", {"floors": {"X9-1F": "a"}, "expectedVersion": 0}
    )
    assert status == 422


# --------------------------------------------------------------------------- 배치 저장
def _moved_apply(app: Any, floor: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """그 층 편집기의 첫 단독 호기를 오른쪽으로 2 옮기는 적용값(편집기 data 와 함께)."""
    data = _get(app, f"/space/floors/{floor}/editor")["editor"]["data"]
    canvas_width = float(data["canvas"]["width"])
    unit = next(
        item
        for item in data["items"]
        if item["placed"]
        and not item["group"]
        and float(item["x"]) + float(item["w"]) + 2 <= canvas_width
    )
    change = {
        "id": unit["id"],
        "placed": True,
        "x": float(unit["x"]) + 2,
        "y": unit["y"],
        "w": unit["w"],
        "h": unit["h"],
    }
    body = {
        "epoch": data["epoch"],
        "cells": [],
        "changes": [change],
        "ghosts": [],
        "renames": [],
        "canvas": None,
        "marks": None,
        "groupLabels": [],
        "stack": None,
    }
    return data, body


def test_layout_apply_then_save_writes_a_revision_the_page_reads(
    clean_fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """층 적용 → 저장 안 한 배치 상자(호기 배치 1건) → 「배치 저장」 → 새 리비전. 지금 화면의 층
    보기가 옮긴 자리를 그린다."""
    app = _api(clean_fleet)
    located = space_editor.open_context(str(clean_fleet), today=None, as_of=None, basis=None).rows[
        "located"
    ]
    building, floor_name = (str(located.iloc[0]["동"]), str(located.iloc[0]["층"]))
    floor = floor_param((building, floor_name))
    data, body = _moved_apply(app, floor)
    _, applied = _send(app, "POST", f"/space/floors/{floor}/apply", body)
    assert applied["accepted"] is True, applied
    assert applied["message"].startswith(f"{building} {floor_name} 배치를 편집본에 적용했습니다.")
    summary = _get(app, "/space/draft")
    assert summary["pending"] is True and summary["parts"] == ["호기 배치 1건"]
    assert summary["changes"]["rows"] and summary["changesLabel"] == "바뀐 호기 1건"
    assert _get(app, f"/space/floors/{floor}/view")["editor"]["data"]["pendingSave"] is True
    repository = DuckDBEquipmentRepository(clean_fleet)
    before = repository.latest_revision_id()
    _, saved = _send(app, "POST", "/space/draft/save", {"note": "시험 이동", "savedBy": "시험"})
    assert saved["saved"] is True, saved
    assert repository.latest_revision_id() != before
    assert _get(app, "/space/draft")["pending"] is False
    moved_id = body["changes"][0]["id"]
    _forget_caches()
    captured.clear()
    _, call = _page_run(clean_fleet, captured, floor=floor)
    assert call["key"].startswith("space_layout_viewer_"), call["key"]
    ids = [row["id"] for row in call["data"]["items"]]
    assert moved_id in ids, moved_id
    item = next(row for row in call["data"]["items"] if row["id"] == moved_id)
    assert float(item["x"]) == body["changes"][0]["x"]
    # 새 서버의 층 보기도 같은 자리(같은 저장본).
    view = _get(app, f"/space/floors/{floor}/view")["editor"]["data"]
    assert next(row for row in view["items"] if row["id"] == moved_id)["x"] == item["x"]
    del data


def test_discard_layout_and_all(clean_fleet: Path) -> None:
    app = _api(clean_fleet)
    located = space_editor.open_context(str(clean_fleet), today=None, as_of=None, basis=None).rows[
        "located"
    ]
    floor = floor_param((str(located.iloc[0]["동"]), str(located.iloc[0]["층"])))
    _, body = _moved_apply(app, floor)
    _send(app, "POST", f"/space/floors/{floor}/apply", body)
    assert _get(app, "/space/draft")["pending"] is True
    _, answer = _send(app, "POST", "/space/draft/discard", {"scope": "layout"})
    assert answer["message"].startswith("배치 변경만 버렸습니다")
    assert _get(app, "/space/draft")["pending"] is False
    _, body = _moved_apply(app, floor)
    _send(app, "POST", f"/space/floors/{floor}/apply", body)
    _send(app, "POST", "/space/draft/discard", {"scope": "all"})
    assert _get(app, "/space/draft")["pending"] is False
    status, _ = _send(app, "POST", "/space/draft/discard", {"scope": "?"})
    assert status == 422


def test_foreign_save_rebuilds_the_draft(clean_fleet: Path) -> None:
    """남이 설비를 저장하면(저장본 토큰이 바뀜) 저장 안 한 배치 편집을 버리고 까닭을 싣는다."""
    from capa_simulation.services.equipment_samples import (
        sample_downtime_schedule,
        sample_equipment_baseline,
    )

    app = _api(clean_fleet)
    located = space_editor.open_context(str(clean_fleet), today=None, as_of=None, basis=None).rows[
        "located"
    ]
    floor = floor_param((str(located.iloc[0]["동"]), str(located.iloc[0]["층"])))
    _, body = _moved_apply(app, floor)
    _send(app, "POST", f"/space/floors/{floor}/apply", body)
    from datetime import date

    repository = DuckDBEquipmentRepository(clean_fleet)
    master = sample_equipment_master(anchor_date=date.today())
    master.loc[master.index[0], "Model"] = "DEMO-FOREIGN"
    repository.save_snapshot(
        sample_equipment_baseline(), master, sample_downtime_schedule(anchor_date=date.today())
    )
    _forget_caches()
    # 동시 첫 요청 가운데 어느 것이 먼저 알아채도 알림은 다음 적용 · 버리기 · 저장까지 남는다.
    assert _get(app, "/space/fab/view")["meta"]["rebuilt"]
    summary = _get(app, "/space/draft")
    assert summary["pending"] is False and summary["rebuilt"]
    assert _get(app, f"/space/floors/{floor}/view")["meta"]["rebuilt"]
    _send(app, "POST", "/space/draft/discard", {"scope": "layout"})
    assert _get(app, "/space/draft")["rebuilt"] is None


def test_fab_apply_then_save_writes_the_fab_layout(
    clean_fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """FAB 적용(캔버스 넓힘) → 상자 「S.PKG FAB 전체 배치」 → 저장 — 설비 리비전 없이 FAB 만 쓴다.
    지금 화면 FAB 뷰어가 넓힌 캔버스를 그린다."""
    app = _api(clean_fleet)
    fab = _get(app, "/space/fab/editor")["editor"]["data"]
    width, height = float(fab["canvas"]["width"]), float(fab["canvas"]["height"])
    wider = {"width": width + 10, "height": height}
    _, applied = _send(
        app,
        "POST",
        "/space/fab/apply",
        {"epoch": fab["epoch"], "changes": [], "canvas": wider, "marks": None},
    )
    assert applied["accepted"] is True, applied
    summary = _get(app, "/space/draft")
    assert summary["parts"] == ["S.PKG FAB 전체 배치"] and summary["fabOnly"] is True
    repository = DuckDBEquipmentRepository(clean_fleet)
    before = repository.latest_revision_id()
    _, saved = _send(app, "POST", "/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    assert saved["message"].startswith("S.PKG FAB 전체 배치를 저장했습니다")
    assert repository.latest_revision_id() == before
    _forget_caches()
    captured.clear()
    _, call = _page_run(clean_fleet, captured, floor=None)
    assert float(call["data"]["canvas"]["width"]) == width + 10


def test_save_needs_the_grade(clean_fleet: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """등급 벽은 서버 몫 — 비가동 저장 등급 밑이면 「배치 저장」 을 403 으로 거절하고 아무것도
    쓰지 않는다."""
    from capa_simulation.auth import grades

    app = _api(clean_fleet)
    located = space_editor.open_context(str(clean_fleet), today=None, as_of=None, basis=None).rows[
        "located"
    ]
    floor = floor_param((str(located.iloc[0]["동"]), str(located.iloc[0]["층"])))
    _, body = _moved_apply(app, floor)
    _send(app, "POST", f"/space/floors/{floor}/apply", body)
    before = clean_fleet.read_bytes()

    def refuse(actions: Any) -> None:
        raise grades.GradeDenied("equipment.downtime", "실무자", "열람")

    monkeypatch.setattr(grades, "require_all", refuse)
    answer = http(
        app,
        "POST",
        "/api/v1/space/draft/save",
        body=json.dumps({"note": ""}).encode(),
        headers={"content-type": "application/json"},
    )
    assert answer.status == 403
    refused = json.loads(answer.body)
    # 튜플 repr(「('equipment.downtime', …)」)이 아니라 지금 refusal_text 글.
    assert refused["message"] == grades.refusal_text("equipment.downtime"), refused
    assert clean_fleet.read_bytes() == before
