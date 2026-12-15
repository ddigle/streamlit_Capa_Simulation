# Purpose: Space 서버 편집본이 가정 설비 시나리오 장면에서 지금 화면과 같은 결과를 내는지 본다.

"""새 서버 Space 편집본(`api.space_draft` · `api.space_status` · `api.space_editor`) — 가정 설비
시나리오 장면.

지금 화면 시험(`test_space_layout_overlay_page.py`)과 같은 합성 저장소(「운영 일정」 공식 + 복제한
「셋업 실무」 — EQ-01 을 X=50 으로 옮긴 가정 배치)를 두 벌 세워, 한 벌은 지금 화면
(`app_pages/space_status.py` AppTest — 편집기 대역)으로, 다른 한 벌은 새 서버 창구(브라우저가 든
쌍을 머리 `X-Capa-Eq` 로 싣는다)로 같은 조작을 하고 글 · 편집본 · 저장 결과를 견준다.

- **남의 공통 저장 뒤 다시 얹기** — 가정 역할로 찍힌 배치 편집은 새 저장본 위에 다시 얹고 찍힌
  역할을 남긴다. 버림 알림 글은 지금 `discarded_notice` 와 같다(맨 글). 공식 역할은 지금처럼 버린다.
- **낡은 쌍 잠금** — 남이 그 시나리오에 다른 배치를 저장하면 잠금 표지 · 「최신 rM 불러오기」 와,
  버릴 것이 배치 변경뿐이면 한 단계 「배치 변경 버리고 최신 rM 불러오기」.
- **저장 자리 글 · 거절** — 가정 세션 적용 알림 · 저장 단추 풍선 · 캔버스 · 순서 거절.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from alert_marks import flashed
from asgi_driver import http
from space_editor_js import install_fake_editor
from streamlit.testing.v1 import AppTest
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _seeded,
    _session,
    _set,
)
from test_space_layout_edit import _master as _layout_master
from test_space_layout_overlay_page import (
    FAKE_APPLY_KEY,
    _apply_eq02,
    _buffer_x,
    _far_hypothetical_layout,
    _lock_with_my_eq02_move,
    _mark_help,
    _ok,
    _one_step_buttons,
    _overlay,
    _save_help,
    _scenario,
    _space,
    _texts,
)

from capa_simulation import settings
from capa_simulation.api import (
    equipment_drafts,
    equipment_scenarios,
    equipment_tables,
    space_editor,
    space_status,
)
from capa_simulation.api.space_draft import STORE, plain_text
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_equipment_snapshot_cache,
    clear_floor_layout_cache,
    clear_floor_state_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

FLOOR = "C1-1F"


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    """편집본(Space · 설비 마스터 — 프로세스 메모리) · 캐시를 시험마다 비우고 「DB 폴더를 받은
    서버」 표지를 세운다."""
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


def _forget_caches() -> None:
    """남이 저장한 뒤 — 다른 프로세스가 새로 여는 것과 같게 캐시를 비운다."""
    import streamlit as st

    st.cache_data.clear()
    clear_equipment_snapshot_cache()
    clear_floor_layout_cache()
    clear_floor_state_cache()
    clear_equipment_repository()


class Api:
    """새 서버 창구 — 브라우저가 든 설비 시나리오 쌍(`pair`)을 요청마다 머리로 싣는다. 지금 화면
    AppTest 가 같은 프로세스에서 `settings` 를 제 DB 로 바꾸므로 요청마다 이 벌의 DB 로 되돌린다."""

    def __init__(self, database: Path, pair: tuple[str, str | None] | None = None) -> None:
        from starlette.applications import Starlette
        from starlette.routing import Mount

        from capa_simulation.api.app import ApiHeaders
        from capa_simulation.api.equipment_scenarios import EquipmentPairGate

        self.database = database
        self.pair = pair
        self.app = ApiHeaders(
            EquipmentPairGate(
                Starlette(
                    routes=[
                        Mount(
                            "/api/v1",
                            routes=[
                                *space_editor.routes(),
                                *space_status.routes(),
                                *equipment_scenarios.routes(),
                                *equipment_drafts.ROUTES,
                                *equipment_tables.ROUTES,
                            ],
                        )
                    ]
                )
            )
        )

    def _headers(self) -> dict[str, str]:
        settings.EQUIPMENT_DUCKDB_PATH = self.database
        settings.DUCKDB_PATH = self.database.with_name(f"{self.database.stem}_simulation.duckdb")
        if self.pair is None:
            return {}
        return {"x-capa-eq": f"{self.pair[0]}:{self.pair[1] or ''}"}

    def get(self, path: str) -> dict[str, Any]:
        answer = http(self.app, "GET", f"/api/v1{path}", headers=self._headers())
        assert answer.status == 200, answer.body
        data: dict[str, Any] = json.loads(answer.body)["data"]
        return data

    def post(
        self, path: str, body: dict[str, Any], method: str = "POST"
    ) -> tuple[int, dict[str, Any]]:
        answer = http(
            self.app,
            method,
            f"/api/v1{path}",
            body=json.dumps(body).encode(),
            headers={"content-type": "application/json", **self._headers()},
        )
        parsed: dict[str, Any] = json.loads(answer.body)
        data = parsed.get("data")
        return answer.status, parsed if data is None else data

    def editor(self, floor: str = FLOOR) -> dict[str, Any]:
        data: dict[str, Any] = self.get(f"/space/floors/{floor}/editor")["editor"]["data"]
        return data

    def apply(self, floor: str = FLOOR, **values: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "epoch": self.editor(floor)["epoch"],
            "cells": [],
            "changes": [],
            "ghosts": [],
            "renames": [],
            "canvas": None,
            "marks": None,
            "groupLabels": [],
            "stack": None,
            **values,
        }
        status, answer = self.post(f"/space/floors/{floor}/apply", body)
        assert status == 200, answer
        return answer


EQ02_MOVE = {"id": "EQ-02", "placed": True, "x": 60, "y": 20, "w": 12, "h": 7}


def _two_overlays(tmp_path: Path, name: str = "셋업 실무") -> tuple[Path, Path]:
    """지금 화면 벌 · 새 서버 벌 — 같은 합성 저장소 둘(시나리오 id 는 벌마다 다르다)."""
    page_dir, api_dir = tmp_path / "page", tmp_path / "api"
    page_dir.mkdir()
    api_dir.mkdir()
    return page_dir, api_dir


def _api_x(api: Api, name: str, floor: str = FLOOR) -> float:
    """새 서버 편집기(편집본 위)에 선 호기 X."""
    item = next(row for row in api.editor(floor)["items"] if row["id"] == name)
    return float(item["x"])


def _common_save(repository: DuckDBEquipmentRepository, **changes: Any) -> None:
    """남의 공통 저장(공식 시나리오 쌍 — 공통 대장 새 리비전)."""
    theirs = _session(repository)
    equipment = theirs.equipment
    for name, (column, value) in changes.items():
        equipment = _set(equipment, name.replace("_", "-"), column, value)
    repository.save_equipment(_request(theirs, equipment=equipment))
    _forget_caches()


def _page_notice(app: AppTest, needle: str) -> str:
    return next(str(item.value) for item in app.warning if needle in str(item.value))


# --------------------------------------------------------------------------- 다시 얹기
def test_a_common_save_by_someone_else_reapplies_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """남이 공통을 저장하면 가정 배치 편집을 새 저장본 위에 다시 얹는다 — 알림 글이 지금 화면과
    같고, 남의 공통 편집(설비이력)은 새 저장본에서 오며, 다시 얹은 편집을 저장하면 그 시나리오의 새
    리비전(공식과 다른 호기 2대)이고 공통 리비전은 남의 것 그대로다. 지금 화면이 저장한 자리를
    읽는다."""
    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    _apply_eq02(app, editor_calls)
    _common_save(page_repo, EQ_02=("설비이력", "남의 공통 편집"))
    _ok(app.run())
    page_notice = _page_notice(app, "다시 얹었습니다")
    assert _buffer_x(app, "EQ-02") == 60.0

    api_repo, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    applied = api.apply(changes=[EQ02_MOVE])
    assert applied["accepted"] is True, applied
    _common_save(api_repo, EQ_02=("설비이력", "남의 공통 편집"))
    summary = api.get("/space/draft")
    assert summary["rebuilt"] == plain_text(page_notice)
    assert "가정 배치 편집 1대(호기 위치)는 그 위에 다시 얹었습니다" in summary["rebuilt"]
    assert summary["rebuiltShort"] == (
        "다른 사용자가 공통 대장 r2를 저장해 내 설비 편집을 버렸습니다"
    )
    assert summary["pending"] is True and summary["parts"] == ["호기 배치 1건"]
    assert _api_x(api, "EQ-02") == 60.0
    draft = next(iter(STORE._by_key.values()))
    assert draft.role == "overlay"
    master = draft.frames[1]
    assert master.loc[master["설비명"].eq("EQ-02"), "설비이력"].iloc[0] == "남의 공통 편집"

    common_before = api_repo.latest_revision_id()
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    assert api_repo.latest_revision_id() == common_before
    assert _scenario(api_repo, api_setup).latest_layout_unit_count == 2
    _forget_caches()
    reread = _ok(_space(api_dir, api_setup).run())
    assert any("EQ-02" == item["id"] and item["x"] == 60 for item in editor_calls[-1]["items"])
    del reread


def test_a_save_that_first_meets_a_common_save_is_refused_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """남이 공통을 저장한 뒤 화면을 다시 받지 않고 곧바로 「배치 저장」 을 누르면 그 누름은 쓰지
    않는다 — 지금 화면은 콜백이 저장소 충돌로 거절하고(`common_conflict_reopened`) 같은 회차가
    편집본을 다시 세워 알림을 띄운다. 새 서버도 그 요청이 다시 세웠으면 저장하지 않고 같은 거절 글과
    다시 세운 알림(EQ-05)을 돌려준다. 알림을 본 다음 누름은 저장한다(R4 「나중 저장 거절」)."""
    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    _apply_eq02(app, editor_calls)
    _common_save(page_repo, EQ_02=("설비이력", "남의 공통 편집"))
    app.button(key="space_layout_save").click().run()
    page_errors = [
        str(item.value) for item in app.error if "저장하지 않았습니다" in str(item.value)
    ]
    assert len(page_errors) == 1 and "다시 열었습니다" in page_errors[0], page_errors
    page_notice = _page_notice(app, "다시 얹었습니다")

    api_repo, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    _common_save(api_repo, EQ_02=("설비이력", "남의 공통 편집"))
    common_before = api_repo.latest_revision_id()
    layouts_before = _scenario(api_repo, api_setup).latest_layout_unit_count
    status, refused = api.post("/space/draft/save", {"note": ""})
    assert status == 200 and refused["saved"] is False, refused
    assert refused["message"] == plain_text(page_errors[0])
    assert refused["rebuilt"] == plain_text(page_notice)
    assert refused["rebuiltShort"] == (
        "다른 사용자가 공통 대장 r2를 저장해 내 설비 편집을 버렸습니다"
    )
    assert refused["summary"]["pending"] is True
    assert api_repo.latest_revision_id() == common_before
    assert _scenario(api_repo, api_setup).latest_layout_unit_count == layouts_before

    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    assert api_repo.latest_revision_id() == common_before
    assert _scenario(api_repo, api_setup).latest_layout_unit_count == 2


@pytest.mark.parametrize("first", ["space", "master"])
def test_space_and_the_master_name_one_rebuild_with_one_notice_id(
    tmp_path: Path, editor_calls: list[dict[str, Any]], first: str
) -> None:
    """같은 탭에서 남의 공통 저장으로 다시 세운 그 탭 설비 편집본을 Space 도면 답과 설비 마스터
    편집본 답이 함께 받아도 버림 알림(EQ-05) id 의 편집본 번호가 같다 — Space meta.draftId 와
    설비 마스터 noticeId 가 같은 `SpaceDraft` 번호라 새 앱 알림창 · Alarm 에 한 번만 선다(지금
    앱은 다시 세운 회차에 한 번). 어느 화면이 먼저 받아도 같다. 표 손잡이 번호(draft_id)는 다른
    값이다."""
    del editor_calls
    _, api_dir = _two_overlays(tmp_path)
    api_repo, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    status, opened = api.post("/equipment/drafts", {})
    assert status == 200 and not opened.get("notice") and opened.get("noticeId") is None, opened
    _common_save(api_repo, EQ_02=("설비이력", "남의 공통 편집"))
    if first == "space":
        floor = api.get(f"/space/floors/{FLOOR}/view")["meta"]
        status, master = api.post("/equipment/drafts", {})
    else:
        status, master = api.post("/equipment/drafts", {})
        floor = api.get(f"/space/floors/{FLOOR}/view")["meta"]
    assert status == 200, master
    assert floor["rebuilt"] and master.get("notice"), (floor, master.get("notice"))
    assert master["noticeId"] == floor["draftId"]
    assert master["draft_id"] != floor["draftId"]


def test_a_unit_someone_else_deleted_is_named_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """남이 지운 호기(EQ-01)의 편집은 다시 얹지 않고 이름을 적는다 — 다른 호기(EQ-02)는 얹는다.
    알림 글이 지금 화면과 같다."""
    moves = [
        {"id": "EQ-01", "placed": True, "x": 70, "y": 40, "w": 12, "h": 7},
        EQ02_MOVE,
    ]

    def delete_eq01(repository: DuckDBEquipmentRepository) -> None:
        theirs = _session(repository)
        kept = theirs.equipment.loc[~theirs.equipment["설비명"].eq("EQ-01")].reset_index(drop=True)
        downtime = theirs.downtime.loc[~theirs.downtime["설비명"].eq("EQ-01")].reset_index(
            drop=True
        )
        repository.save_equipment(_request(theirs, equipment=kept, downtime=downtime))
        _forget_caches()

    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    app.toggle(key="space_layout_edit_mode").set_value(True).run()
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": moves,
        "canvas": None,
        "marks": None,
    }
    _ok(app.run())
    delete_eq01(page_repo)
    _ok(app.run())
    page_notice = _page_notice(app, "다시 얹었습니다")

    api_repo, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    assert api.apply(changes=moves)["accepted"] is True
    delete_eq01(api_repo)
    summary = api.get("/space/draft")
    assert summary["rebuilt"] == plain_text(page_notice)
    assert "빠진 호기 1대(EQ-01)의 편집은 뺐습니다" in summary["rebuilt"]
    assert _api_x(api, "EQ-02") == 60.0


def test_an_edit_only_of_a_unit_someone_else_deleted_names_it_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """다시 얹을 편집이 남이 지운 호기 하나뿐이면(다시 얹은 0대) 버렸다는 일반 글에 빠진 호기와
    까닭을 적고 「다시 옮기세요」 라 하지 않는다 — 지금 화면과 같은 글, 편집본은 저장본 그대로."""
    move = [{"id": "EQ-01", "placed": True, "x": 70, "y": 40, "w": 12, "h": 7}]

    def delete_eq01(repository: DuckDBEquipmentRepository) -> None:
        theirs = _session(repository)
        kept = theirs.equipment.loc[~theirs.equipment["설비명"].eq("EQ-01")].reset_index(drop=True)
        downtime = theirs.downtime.loc[~theirs.downtime["설비명"].eq("EQ-01")].reset_index(
            drop=True
        )
        repository.save_equipment(_request(theirs, equipment=kept, downtime=downtime))
        _forget_caches()

    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    app.toggle(key="space_layout_edit_mode").set_value(True).run()
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": move,
        "canvas": None,
        "marks": None,
    }
    _ok(app.run())
    delete_eq01(page_repo)
    _ok(app.run())
    page_notice = _page_notice(app, "다시 열었습니다")

    api_repo, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    assert api.apply(changes=move)["accepted"] is True
    delete_eq01(api_repo)
    summary = api.get("/space/draft")
    assert summary["rebuilt"] == plain_text(page_notice)
    assert "빠진 호기 1대(EQ-01)의 편집은 뺐습니다" in summary["rebuilt"]
    assert "다시 옮기세요" not in summary["rebuilt"]
    assert summary["pending"] is False


def test_a_rename_dropped_with_a_reapplied_move_is_told_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """옮기기 + 이름 바꿈(EQ-02 → EQ-02T) 뒤 남의 공통 저장 — 위치는 다시 얹고 이름 바꿈은 버리며
    알림이 「이름 바꿈 1건」 을 버린 것에 적는다(지금 화면과 같은 글)."""
    rename = [{"kind": "unit", "from": "EQ-02", "to": "EQ-02T"}]
    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    app.toggle(key="space_layout_edit_mode").set_value(True).run()
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": [EQ02_MOVE],
        "canvas": None,
        "marks": None,
        "renames": rename,
    }
    _ok(app.run())
    _common_save(page_repo, EQ_01=("설비이력", "남의 공통 편집"))
    _ok(app.run())
    page_notice = _page_notice(app, "다시 얹었습니다")

    api_repo, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    applied = api.apply(changes=[EQ02_MOVE], renames=rename)
    assert applied["accepted"] is True and "이름 바꿈 1건도 넣었습니다" in applied["message"]
    _common_save(api_repo, EQ_01=("설비이력", "남의 공통 편집"))
    summary = api.get("/space/draft")
    assert summary["rebuilt"] == plain_text(page_notice)
    assert "이름 바꿈 1건" in summary["rebuilt"]
    assert _api_x(api, "EQ-02") == 60.0


def test_a_reapplied_editor_group_keeps_its_approval_and_saves(tmp_path: Path) -> None:
    """숨은 모듈이 든 묶음을 가정 세션 편집기로 다른 층에 보낸 뒤 남이 공통을 저장해도, 다시 얹은
    묶음의 편집기 모양 승인이 남아 그대로 저장된다(알림 수는 묶음 1대)."""
    module = {"Main 설비": "GRP-1", "Xsize": 10, "Ysize": 7}
    master = _layout_master(
        {**module, "설비명": "G1-A", "X좌표": 50.0, "Y좌표": 37.0},
        {**module, "설비명": "G1-B", "X좌표": 60.0, "Y좌표": 37.0, "레이아웃표시": "N"},
        {**module, "설비명": "G1-C", "X좌표": 50.0, "Y좌표": 30.0},
        {**module, "설비명": "G1-D", "X좌표": 60.0, "Y좌표": 30.0},
    )
    repository = _seeded(tmp_path, master)
    setup = _clone(repository).equipment_scenario_id
    api = Api(tmp_path / "equipment.duckdb", (setup, None))
    applied = api.apply(
        changes=[
            {"id": "G1-A", "placed": True, "x": 50, "y": 37, "w": 10, "h": 7, "moveTo": "C2 2F"},
            {"id": "G1-C", "placed": True, "x": 50, "y": 30, "w": 10, "h": 7, "moveTo": "C2 2F"},
            {"id": "G1-D", "placed": True, "x": 60, "y": 30, "w": 10, "h": 7, "moveTo": "C2 2F"},
        ]
    )
    assert applied["accepted"] is True, applied
    assert "GRP-1" in next(iter(STORE._by_key.values())).module_layouts
    _common_save(repository, EQ_02=("설비이력", "남의 공통 편집"))
    summary = api.get("/space/draft")
    assert "가정 배치 편집 1대(호기 위치)" in summary["rebuilt"]
    assert "GRP-1" in next(iter(STORE._by_key.values())).module_layouts
    common_before = repository.latest_revision_id()
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    assert repository.latest_revision_id() == common_before
    assert _scenario(repository, setup).latest_layout_unit_count == 4
    floors = _session(repository, setup).equipment.set_index("설비명").loc[["G1-A", "G1-C"], "층"]
    assert set(floors) == {"2F"}


def test_an_official_layout_edit_is_still_dropped_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """공식 역할의 배치 편집은 공통 대장에 들어갈 편집이라 다시 얹지 않고 버린다(지금 화면 글)."""
    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, _ = _overlay(page_dir)
    app = _ok(_space(page_dir, OPERATIONS).run())
    _apply_eq02(app, editor_calls)
    _common_save(page_repo, EQ_02=("설비이력", "남의 공통 편집"))
    _ok(app.run())
    page_notice = _page_notice(app, "다시 열었습니다")

    api_repo, _ = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (OPERATIONS, None))
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    _common_save(api_repo, EQ_02=("설비이력", "남의 공통 편집"))
    summary = api.get("/space/draft")
    assert summary["rebuilt"] == plain_text(page_notice)
    assert "저장하지 않은 설비 편집(설비 마스터·Space 배치)을 버리고" in summary["rebuilt"]
    assert summary["pending"] is False
    assert _api_x(api, "EQ-02") != 60.0


# --------------------------------------------------------------------------- 낡은 쌍 잠금
def _api_lock(api_dir: Path) -> tuple[Api, DuckDBEquipmentRepository, str]:
    """`_lock_with_my_eq02_move` 와 같은 장면을 새 서버로 — 가정 세션(그 시나리오 r2 에 고정)에서
    EQ-02 를 옮겨 적용해 둔 사이 남이 그 시나리오 r3 에 다른 배치(EQ-01 X=70)를 저장했다."""
    repository, setup = _overlay(api_dir)
    pinned = _scenario(repository, setup).latest_schedule_revision_id
    api = Api(api_dir / "equipment.duckdb", (setup, pinned))
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    theirs = _session(repository, setup)
    repository.save_equipment(
        _request(theirs, setup, equipment=_set(theirs.equipment, "EQ-01", "X좌표", 70.0))
    )
    _forget_caches()
    return api, repository, setup


def test_a_locked_layout_change_is_dropped_and_the_latest_loaded_in_one_step(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """남이 그 시나리오에 다른 배치를 저장해 잠긴 쌍 — 상자에 「배치 저장 잠김」(까닭은 풍선 —
    지금 화면과 같은 글) · 「배치 변경만 버리기」 곁 「배치 변경 버리고 최신 r3 불러오기」 가 서고,
    누르면 배치 변경만 버린 뒤 옮길 쌍(그 시나리오 최신)을 준다. 그 쌍으로 다시 열면 배치 편집이
    풀리고 저장 안 한 변경이 없으며 남의 배치(EQ-01 X=70)가 선다 — 지금 화면 결과와 같다."""
    page_dir, api_dir = _two_overlays(tmp_path)
    app, page_repo, page_setup = _lock_with_my_eq02_move(page_dir, editor_calls)
    (button,) = _one_step_buttons(app)
    locked_help = next(
        str(item.help) for item in app.caption if "배치 저장 잠김" in str(item.value)
    )
    button.click().run()
    _ok(app)
    page_done = next(text for text in _texts(app) if "배치 변경을 버리고 최신" in text)

    api, api_repo, api_setup = _api_lock(api_dir)
    summary = api.get("/space/draft")
    assert summary["layoutLocked"] is True and summary["saveDisabled"] is True
    assert summary["lockedMark"]["text"] == "배치 저장 잠김"
    assert summary["lockedMark"]["help"] == plain_text(locked_help)
    assert "r3에 다른 배치가 저장됐습니다" in summary["lockedMark"]["help"]
    assert summary["loadLatest"]["label"] == button.label == "배치 변경 버리고 최신 r3 불러오기"
    assert summary["loadLatest"]["help"] == str(button.help)
    latest = _scenario(api_repo, api_setup).latest_schedule_revision_id
    assert summary["loadLatest"]["target"] == {"scenario": api_setup, "revision": latest}

    _, answer = api.post("/space/draft/discard", {"scope": "layout_latest"})
    assert answer["load"]["target"] == {"scenario": api_setup, "revision": latest}
    assert answer["load"]["done"] == plain_text(page_done)
    api.pair = (api_setup, latest)
    meta = api.get(f"/space/floors/{FLOOR}/view")["meta"]
    assert meta["toggles"]["edit"]["lock"] is None
    assert meta["rebuilt"] is None
    assert api.get("/space/draft")["pending"] is False
    assert _api_x(api, "EQ-01") == 70.0
    assert _scenario(api_repo, api_setup).latest_revision_no == 3
    del page_repo, page_setup


def test_the_one_step_load_waits_while_other_equipment_edits_remain(tmp_path: Path) -> None:
    """불러오기가 함께 버릴 설비 편집이 남아 있으면 한 단계 단추를 세우지 않는다 — 새 판은 그
    탭의 설비 마스터 편집본(가용설비 현황)이 따로라 그 편집본의 저장 안 한 편집을 센다(같은 탭에서
    공통 칸 하나를 고쳐 넣음). 그 사이 생겼으면 누름도 불러오지 않고 지금 화면 글로 까닭을 말하며,
    그 편집은 남는다."""
    api, _, _ = _api_lock(tmp_path)
    assert api.get("/space/draft")["loadLatest"]["label"].endswith("최신 r3 불러오기")
    status, opened = api.post("/equipment/drafts", {})
    assert status == 200, opened
    draft_id = opened["draft_id"]
    status, loaded = api.post(f"/equipment/drafts/{draft_id}/load", {"names": ["EQ-01"]})
    assert status == 200, loaded
    # 낡은 쌍이라 일정 칸 · 비가동 일정은 잠긴다 — 공통 칸(메모1)을 고친다.
    op = {
        "op": "cell",
        "base": opened["base"],
        "id": "s:EQ-01",
        "col": "메모1",
        "text": "탭 미저장",
    }
    status, edited = api.post(f"/equipment/drafts/{draft_id}/ops", {"ops": [op]})
    assert status == 200, edited
    assert api.get(f"/equipment/drafts/{draft_id}")["summary"]["pending"] >= 1
    summary = api.get("/space/draft")
    assert summary["layoutLocked"] is True and "loadLatest" not in summary
    _, answer = api.post("/space/draft/discard", {"scope": "layout_latest"})
    assert answer["load"] is None
    assert answer["message"] == (
        "배치 변경만 버렸습니다 — 설비 마스터의 다른 편집이 남아 있어 최신 r3을 불러오지 "
        "않았습니다. 사이드바 「최신 r3 불러오기」 에서 변경을 버리고 불러오세요."
    )
    assert api.get(f"/equipment/drafts/{draft_id}")["summary"]["pending"] >= 1


def test_a_unit_waiting_to_be_included_keeps_the_one_step_load_away(tmp_path: Path) -> None:
    """「이 시나리오에 넣기」 로 넣은 호기도 불러오기가 함께 버릴 편집이다 — 칸이 하나도 안 바뀌어
    다른 셈에는 잡히지 않는다."""
    api, _, _ = _api_lock(tmp_path)
    assert "loadLatest" in api.get("/space/draft")
    (held,) = STORE._by_key.values()
    held.included = frozenset({"EQ-01"})
    held.bump()
    summary = api.get("/space/draft")
    assert summary["layoutLocked"] is True and "loadLatest" not in summary
    _, answer = api.post("/space/draft/discard", {"scope": "layout_latest"})
    assert answer["load"] is None and held.included == {"EQ-01"}


def test_a_rename_keeps_the_one_step_load_away_like_the_page(tmp_path: Path) -> None:
    """이름 바꿈이 함께 남은 잠김 — 불러오기가 이름 바꿈까지 버리므로 한 단계 단추가 없다(지금
    화면 `names.empty` 조건)."""
    repository, setup = _overlay(tmp_path)
    pinned = _scenario(repository, setup).latest_schedule_revision_id
    api = Api(tmp_path / "equipment.duckdb", (setup, pinned))
    applied = api.apply(
        changes=[EQ02_MOVE], renames=[{"kind": "unit", "from": "EQ-02", "to": "EQ-02R"}]
    )
    assert applied["accepted"] is True
    theirs = _session(repository, setup)
    repository.save_equipment(
        _request(theirs, setup, equipment=_set(theirs.equipment, "EQ-01", "X좌표", 70.0))
    )
    _forget_caches()
    summary = api.get("/space/draft")
    assert summary["layoutLocked"] is True and "loadLatest" not in summary


def test_a_window_cell_keeps_the_one_step_load_away_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """「호기 정보」 창 칸이 함께 남은 잠김 — 불러오기가 그 칸까지 버리므로 한 단계 단추가 없고
    「배치 변경만 버리기」 만 선다(지금 화면 `not sheet_count` 조건). 상자 머리 조각은 두 벌
    같다."""
    cell = [{"id": "EQ-02", "col": "투자구분", "text": "개발"}]
    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    app = _ok(
        _space(
            page_dir, page_setup, _scenario(page_repo, page_setup).latest_schedule_revision_id
        ).run()
    )
    _apply_eq02(app, editor_calls)
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": [],
        "cells": cell,
        "canvas": None,
        "marks": None,
    }
    _ok(app.run())
    theirs = _session(page_repo, page_setup)
    page_repo.save_equipment(
        _request(theirs, page_setup, equipment=_set(theirs.equipment, "EQ-01", "X좌표", 70.0))
    )
    _forget_caches()
    _ok(app.run())
    page_head = next(text for text in _texts(app) if "저장 안 한 배치 변경" in text)
    assert _one_step_buttons(app) == []
    assert app.button(key="space_layout_discard_layout").label == "배치 변경만 버리기"

    repository, setup = _overlay(api_dir)
    pinned = _scenario(repository, setup).latest_schedule_revision_id
    api = Api(api_dir / "equipment.duckdb", (setup, pinned))
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    assert api.apply(cells=cell)["accepted"] is True
    theirs = _session(repository, setup)
    repository.save_equipment(
        _request(theirs, setup, equipment=_set(theirs.equipment, "EQ-01", "X좌표", 70.0))
    )
    _forget_caches()
    summary = api.get("/space/draft")

    assert summary["layoutLocked"] is True and "loadLatest" not in summary, summary
    assert summary["parts"] == ["호기 배치 1건", "호기 정보 칸 1건"]
    assert " · ".join(summary["parts"]) in page_head


def test_a_stale_assumption_with_another_layout_locks_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """남이 그 시나리오에 다른 배치를 저장한 낡은 쌍 — 세션 줄 잠금 표지 풍선 · 「최신 r3
    불러오기」 풍선이 지금 화면과 같고, 잃을 것이 없어(설비 편집 없음) 묻지 않는다. 저장 안 한
    배치를 든 채면 확인 창구가 「미저장」 을 알려 화면이 체크 뒤에 둔다."""
    from capa_simulation.api.space_editor import DISCARD_CHECK_HELP

    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    pinned = _scenario(page_repo, page_setup).latest_schedule_revision_id
    theirs = _session(page_repo, page_setup)
    page_repo.save_equipment(
        _request(theirs, page_setup, equipment=_set(theirs.equipment, "EQ-02", "X좌표", 70.0))
    )
    app = _ok(_space(page_dir, page_setup, pinned).run())
    page_mark = _mark_help(app, ":material/lock: 배치 잠김")
    page_button = str(app.button(key="space_load_latest").help)

    api_repo, api_setup = _overlay(api_dir)
    api_pinned = _scenario(api_repo, api_setup).latest_schedule_revision_id
    theirs = _session(api_repo, api_setup)
    api_repo.save_equipment(
        _request(theirs, api_setup, equipment=_set(theirs.equipment, "EQ-02", "X좌표", 70.0))
    )
    _forget_caches()
    api = Api(api_dir / "equipment.duckdb", (api_setup, api_pinned))
    line = api.get(f"/space/floors/{FLOOR}/view")["meta"]["session"]
    assert line["mark"]["help"] == plain_text(page_mark)
    assert "r3에 다른 배치가 저장됐습니다" in line["mark"]["help"]
    assert line["action"]["help"] == plain_text(page_button)
    assert "그 시나리오의 최신 r3으로 옮깁니다" in line["action"]["help"]
    assert line["discard"]["help"] == DISCARD_CHECK_HELP
    assert api.get("/equipment-scenarios/edits")["unsaved"] is False


def test_unsaved_layout_puts_the_lock_line_move_behind_the_check(tmp_path: Path) -> None:
    """저장 안 한 배치를 든 잠긴 쌍 — 「변경을 버리고 불러오기」 확인 창구가 미저장을 알린다(화면이
    세션 줄 「최신 r3 불러오기」 를 체크 뒤 팝오버에 둔다 — 지금 `_render_switch_popover`)."""
    api, _, _ = _api_lock(tmp_path)
    assert api.get("/equipment-scenarios/edits")["unsaved"] is True
    assert api.get(f"/space/floors/{FLOOR}/view")["meta"]["session"]["action"]["label"] == (
        "최신 r3 불러오기"
    )


# --------------------------------------------------------------------------- 저장 자리 글
def test_a_rename_only_apply_in_an_assumption_names_the_common_ledger(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """가정 세션에서 이름만 바꾼 적용은 가정 배치를 말하지 않고, 저장 풍선이 「이름 바꿈은 공통
    대장에 저장합니다」 로 시작한다(지금 화면과 같은 풍선). 저장은 공통 대장에만 간다."""
    rename = [{"kind": "unit", "from": "EQ-02", "to": "EQ-02R"}]
    page_dir, api_dir = _two_overlays(tmp_path)
    _, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    app.toggle(key="space_layout_edit_mode").set_value(True).run()
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": [],
        "canvas": None,
        "marks": None,
        "renames": rename,
    }
    _ok(app.run())
    page_help = _save_help(app)

    api_repo, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    applied = api.apply(renames=rename)
    assert applied["accepted"] is True and "가정 배치로 들어가고" not in applied["message"]
    summary = api.get("/space/draft")
    assert summary["saveHelp"] == plain_text(page_help)
    assert summary["saveHelp"].startswith("이름 바꿈은 공통 대장에 저장합니다")
    common_before = len(api_repo.list_revisions())
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    assert len(api_repo.list_revisions()) == common_before + 1
    assert _scenario(api_repo, api_setup).latest_revision_no == 2


def test_a_move_with_a_rename_in_an_assumption_names_both_places(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """옮기기 + 이름 바꿈 — 적용 알림이 가정 배치로 간다고 말하고, 저장 풍선이 가정 배치 · 공통 대장
    두 자리를 함께 적는다(지금 화면과 같은 풍선)."""
    rename = [{"kind": "unit", "from": "EQ-02", "to": "EQ-02R"}]
    page_dir, api_dir = _two_overlays(tmp_path)
    _, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    app.toggle(key="space_layout_edit_mode").set_value(True).run()
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": [EQ02_MOVE],
        "canvas": None,
        "marks": None,
        "renames": rename,
    }
    _ok(app.run())
    page_help = _save_help(app)
    page_flash = next(text for text in _texts(app) if "가정 배치로 들어가고" in text)

    _, api_setup = _overlay(api_dir)
    api = Api(api_dir / "equipment.duckdb", (api_setup, None))
    applied = api.apply(changes=[EQ02_MOVE], renames=rename)
    assert applied["message"] == plain_text(page_flash)
    summary = api.get("/space/draft")
    assert summary["saveHelp"] == plain_text(page_help)
    assert "새 리비전(가정 배치)으로 저장합니다" in summary["saveHelp"]
    assert "이름 바꿈은 공통 대장에 저장합니다" in summary["saveHelp"]


@pytest.mark.parametrize("name", ["가정~R3~X", "가정*R6*B"], ids=["물결표", "별표"])
def test_a_marked_up_scenario_name_stays_literal_in_the_apply_and_save_texts(
    tmp_path: Path, name: str
) -> None:
    """설비 시나리오 이름의 물결표 · 별표 — 적용 알림 · 저장 풍선 · 저장 알림이 이름을 그대로
    싣는다(새 판 알림 칸 · 풍선은 맨 글이라 막기 글자도 꾸밈도 없다)."""
    repository, setup = _overlay(tmp_path, name)
    api = Api(tmp_path / "equipment.duckdb", (setup, None))
    applied = api.apply(changes=[EQ02_MOVE])
    assert f"저장하면 「{name}」의 가정 배치로 들어가고" in applied["message"]
    assert "\\" not in applied["message"]
    summary = api.get("/space/draft")
    assert f"「{name}」의 새 리비전(가정 배치)으로 저장합니다" in summary["saveHelp"]
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True and name in saved["message"] and "\\" not in saved["message"]
    assert _scenario(repository, setup).latest_revision_no == 3


def test_the_fast_forward_line_is_written_once_beside_an_unsaved_layout(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """적용해 둔 배치 변경이 있는 채 그 시나리오에 남의 일정 저장이 들어왔다(빨리 감기) — 저장
    풍선은 가정 배치 저장 자리를, 빨리 감기 글은 세션 줄 ▸▸ 표지 풍선에 한 번만(지금 화면과 같은
    글)."""
    page_dir, api_dir = _two_overlays(tmp_path)
    page_repo, page_setup = _overlay(page_dir)
    app = _ok(_space(page_dir, page_setup).run())
    _apply_eq02(app, editor_calls)
    theirs = _session(page_repo, page_setup)
    page_repo.save_equipment(
        _request(
            theirs, page_setup, equipment=_set(theirs.equipment, "EQ-02", "Qual일정", "2026-09-01")
        )
    )
    clear_equipment_repository()
    _ok(app.run())
    page_mark = _mark_help(app, ":material/fast_forward: 최신 일정에 저장")
    page_help = _save_help(app)

    api_repo, api_setup = _overlay(api_dir)
    pinned = _scenario(api_repo, api_setup).latest_schedule_revision_id
    api = Api(api_dir / "equipment.duckdb", (api_setup, pinned))
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    theirs = _session(api_repo, api_setup)
    api_repo.save_equipment(
        _request(
            theirs, api_setup, equipment=_set(theirs.equipment, "EQ-02", "Qual일정", "2026-09-01")
        )
    )
    _forget_caches()
    summary = api.get("/space/draft")
    line = api.get(f"/space/floors/{FLOOR}/view")["meta"]["session"]
    assert summary["saveHelp"] == plain_text(page_help)
    assert "의 새 리비전(가정 배치)으로 저장합니다" in summary["saveHelp"]
    assert "더 새롭지만 배치는 같습니다" not in summary["saveHelp"]
    assert line["mark"]["help"] == plain_text(page_mark)
    assert "더 새롭지만 배치는 같습니다" in line["mark"]["help"]


# --------------------------------------------------------------------------- 거절
def test_an_assumption_canvas_value_from_an_old_browser_is_refused(tmp_path: Path) -> None:
    """가정 세션 편집기는 캔버스 칸을 끈다 — 옛 브라우저가 캔버스 값을 보내도 서버가 거부하고 다른
    변경도 얹지 않는다(지금 화면 글 「적용하지 못했습니다: 층 캔버스는 …」)."""
    from capa_simulation.equipment_scenario_activation import CANVAS_LOCK_REASON

    _, setup = _overlay(tmp_path)
    api = Api(tmp_path / "equipment.duckdb", (setup, None))
    data = api.editor()
    assert data["canvasEditable"] is False and data["canvasLock"] == CANVAS_LOCK_REASON
    width, height = float(data["canvas"]["width"]), float(data["canvas"]["height"])
    applied = api.apply(changes=[EQ02_MOVE], canvas={"width": width + 10, "height": height})
    assert applied["accepted"] is False
    assert applied["message"] == f"적용하지 못했습니다: {CANVAS_LOCK_REASON}"
    assert api.get("/space/draft")["pending"] is False


def test_an_assumption_order_apply_is_refused(tmp_path: Path) -> None:
    """가정 설비 시나리오는 공식 겹친 순서를 따른다 — 잠긴 단추를 지나 온 옛 화면의 순서 적용은
    대기분을 세우지 않고 거부한다(지금 화면 `ORDER_LOCK_REASON`)."""
    from capa_simulation.equipment_scenario_activation import ORDER_LOCK_REASON

    _, setup = _overlay(tmp_path)
    api = Api(tmp_path / "equipment.duckdb", (setup, None))
    ids = [row["id"] for row in api.editor()["items"] if row["placed"]]
    applied = api.apply(stack={"units": list(reversed(ids)), "raised": []})
    assert applied["accepted"] is False
    assert applied["message"] == f"적용하지 못했습니다: {ORDER_LOCK_REASON}"
    assert api.get("/space/draft")["pending"] is False


def test_a_stack_naming_a_unit_outside_the_editor_is_refused(tmp_path: Path) -> None:
    """공식 세션 순서 적용에 편집기 밖 호기가 오면 거부하고 편집본에 얹지 않는다(지금 화면 글
    「이 편집기에 없는 호기의 순서가 왔습니다」)."""
    _overlay(tmp_path)
    api = Api(tmp_path / "equipment.duckdb", (OPERATIONS, None))
    ids = [row["id"] for row in api.editor()["items"] if row["placed"]]
    applied = api.apply(stack={"units": [*ids, "NOT-HERE"], "raised": []})
    assert applied["accepted"] is False
    assert applied["message"] == (
        "적용하지 못했습니다: 이 편집기에 없는 호기의 순서가 왔습니다: NOT-HERE"
    )
    assert api.get("/space/draft")["pending"] is False


def test_an_apply_canvas_below_a_hypothetical_layout_is_refused_like_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """공식 세션 층 편집기의 캔버스 하한에 가정 설비 시나리오 배치가 든다 — 옛 화면이 그보다 작은
    캔버스를 보내면 적용을 받지 않는다(지금 화면과 같은 글). 하한 이상이면 받는다."""
    repository = _far_hypothetical_layout(tmp_path)
    del repository
    api = Api(tmp_path / "equipment.duckdb", (OPERATIONS, None))
    data = api.editor()
    limits = data["canvasLimits"]
    assert limits["overlay"], limits
    app = _ok(_space(tmp_path, OPERATIONS).run())
    app.toggle(key="space_layout_edit_mode").set_value(True).run()
    # 편집기 「캔버스」 칸 하한 재료(가정 설비 시나리오 이 층 차이)가 지금 화면 편집기 data 와 같다.
    assert data["canvasEditable"] is True and editor_calls[-1]["canvasEditable"] is True
    assert limits == editor_calls[-1]["canvasLimits"]
    assert limits["overlay"][0]["name"] == "셋업 실무" and limits["overlay"][0]["right"] >= 92.0
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": [],
        "canvas": {"width": 80, "height": 60},
        "marks": None,
    }
    _ok(app.run())
    page_refused = next(
        str(item.value)
        for item in flashed(app, "error")
        if "적용하지 못했습니다" in str(item.value)
    )
    applied = api.apply(canvas={"width": 80, "height": 60})
    assert applied["accepted"] is False
    assert applied["message"] == plain_text(page_refused)
    outside = "캔버스 80 × 60 밖에 가정 설비 시나리오 「셋업 실무」 배치가 남습니다"
    assert outside in applied["message"]
    wide = api.apply(canvas={"width": 130, "height": 60})
    assert wide["accepted"] is True, wide


def test_an_assumption_fab_apply_and_floor_use_are_official_only(tmp_path: Path) -> None:
    """FAB 전체 · 층 사용은 공식 설비 시나리오에서만(G5 · Q3) — 가정 세션 FAB 적용은 거부되고,
    「배치 편집」(FAB) · 「사용 편집」 토글은 까닭 풍선과 함께 잠긴다."""
    from capa_simulation.equipment_scenario_activation import FAB_LOCK_REASON

    _, setup = _overlay(tmp_path)
    api = Api(tmp_path / "equipment.duckdb", (setup, None))
    fab = api.get("/space/fab/view")
    assert fab["meta"]["toggles"]["edit"]["lock"] == FAB_LOCK_REASON
    assert "공식 설비 시나리오에서만" in FAB_LOCK_REASON
    status, answer = api.post(
        "/space/fab/apply", {"epoch": "x", "changes": [], "canvas": None, "marks": None}
    )
    assert status == 200 and answer["accepted"] is False
    assert answer["message"] == "FAB 배치는 공식 설비 시나리오에서만 고칩니다."
    view = api.get("/views/space-status")
    toggle = view["screen"]["floorList"]["toggle"]
    assert toggle["lock"] and "층 사용은 공식 설비 시나리오에서" in toggle["lock"]


@pytest.mark.parametrize("name", ["가정~R3~X", "가정*R6*B"], ids=["물결표", "별표"])
def test_the_session_move_notice_keeps_the_scenario_name_literal(tmp_path: Path, name: str) -> None:
    """설비 시나리오를 옮긴 알림(사이드바 설비 시나리오 줄 · Space 세션 줄 「최신 rM 불러오기」 가
    같은 활성화 창구를 부른다)은 알림창 평문이다 — 이름의 물결표 · 별표가 막기 글자 없이
    그대로다(지금 화면도 알림창 평문 — `textContent`)."""
    repository, setup = _overlay(tmp_path, name)
    revision = _scenario(repository, setup).latest_schedule_revision_id
    api = Api(tmp_path / "equipment.duckdb")
    done = api.get(f"/equipment-scenarios/activation?scenario={setup}&revision={revision}")
    (notice,) = done["notices"]
    assert notice["text"] == f"설비 시나리오 「{name}」 r2를 불러왔습니다."


def test_an_assumption_layout_apply_saves_as_that_scenarios_revision(tmp_path: Path) -> None:
    """가정 세션 편집기는 층 캔버스 칸을 끄고(공용 값 — 설계 8-4) 하한 재료를 싣지 않는다. 옮겨
    적용하면 저장 풍선이 그 시나리오의 새 리비전(가정 배치)을 말하고, 저장하면 그 시나리오 r3(공식과
    다른 호기 2대)이며 공식 배치는 그대로다 — 지금 화면과 같은 글."""
    repository, setup = _overlay(tmp_path)
    api = Api(tmp_path / "equipment.duckdb", (setup, None))
    data = api.editor()
    assert data["canvasEditable"] is False and data["canvasLock"]
    assert data["canvasLimits"]["overlay"] == []
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    summary = api.get("/space/draft")
    assert "「셋업 실무」의 새 리비전(가정 배치)으로 저장합니다" in summary["saveHelp"]
    assert "공식 배치는 바뀌지 않습니다" in summary["saveHelp"]
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    assert "가정 배치를 저장했습니다(공식과 다른 호기 2대)" in saved["message"]
    scenario = _scenario(repository, setup)
    assert scenario.latest_revision_no == 3 and scenario.latest_layout_unit_count == 2
    official = repository.load_official_snapshot()
    assert official is not None
    assert official.equipment.set_index("설비명").loc["EQ-02", "X좌표"] != 60.0
    assert (
        next(iter(STORE._by_key.values()), None) is None
        or not next(iter(STORE._by_key.values())).has_changes()
    )


def test_an_own_assumption_save_moves_the_pinned_pair_to_the_new_revision(tmp_path: Path) -> None:
    """그 시나리오 r2 를 쌍으로 든 탭이 가정 배치를 저장하면(그 시나리오 r3) 옮길 쌍을 함께 받는다 —
    지금 앱은 저장한 세션이 새 리비전으로 옮는다(가용설비 저장의 `follow` 와 같다). 옮긴 쌍에서는
    배치 편집이 잠기지 않는다. 쌍을 싣지 않은 탭(새 세션 기본값)은 옮길 쌍이 없다."""
    repository, setup = _overlay(tmp_path)
    pinned = _scenario(repository, setup).latest_schedule_revision_id
    api = Api(tmp_path / "equipment.duckdb", (setup, pinned))
    assert api.apply(changes=[EQ02_MOVE])["accepted"] is True
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    latest = _scenario(repository, setup).latest_schedule_revision_id
    assert latest != pinned
    assert saved["follow"] == {"scenario_id": setup, "schedule_revision_id": latest}
    api.pair = (setup, latest)
    meta = api.get(f"/space/floors/{FLOOR}/view")["meta"]
    assert meta["toggles"]["edit"]["lock"] is None and meta["session"]["mark"] is None
    plain = Api(tmp_path / "equipment.duckdb")
    assert plain.apply(changes=[{**EQ02_MOVE, "x": 64}])["accepted"] is True
    _, again = plain.post("/space/draft/save", {"note": ""})
    assert again["saved"] is True and again["follow"] is None


def test_a_kept_alive_editor_on_a_newly_locked_pair_answers_the_lock_not_a_refusal(
    tmp_path: Path,
) -> None:
    """배치 편집을 켠 채 둔 탭이 그 사이 잠긴 쌍을 다시 물으면 거절(409) 대신 편집기 없이 잠김
    까닭(`editLocked`)과 잠금 줄을 싣는다 — 화면이 편집을 끄고 보기로 다시 받는다(지금 화면은 잠기면
    「배치 편집」 을 끈다)."""
    api, _, _ = _api_lock(tmp_path)
    answer = http(api.app, "GET", f"/api/v1/space/floors/{FLOOR}/editor", headers=api._headers())
    assert answer.status == 200, answer.body
    data = json.loads(answer.body)["data"]
    assert data["editor"] is None
    assert "r3에 다른 배치가 저장됐습니다" in data["meta"]["editLocked"]
    assert data["meta"]["session"]["action"]["label"] == "최신 r3 불러오기"
    assert data["meta"]["pending"] is True
