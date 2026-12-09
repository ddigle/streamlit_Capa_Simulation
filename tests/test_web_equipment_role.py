# Purpose: 설비 마스터 서버 편집본 배치 칸 판정(찍힌 역할) · 가정 원자료 저장을 지금 화면과 견준다.

"""새 서버 설비 마스터 편집본(`api.equipment_drafts` · `api.equipment_tables` · `api.space_draft`) —
가정 설비 시나리오 원자료 장면(지금 화면 시험 `test_equipment_assumption_rawdata.py` 와 같은 합성
저장소 — 「운영 일정」 공식 v1 + 복제한 「셋업 실무」).

지금 앱은 회차마다 세션을 다시 읽고 배치 칸 판정을 `space_edit_mode(session, stamped_role=
live_layout_role())` 로 낸다 — 찍힌 역할은 편집본에 배치 편집(있던 호기 배치 칸 · 새 호기
자리)이나 층 값 대기분이 남아 있을 때만이다. 새 서버는 그 탭 설비 편집본 하나(R2)의 찍힌
역할을 같은 규칙(`space_draft.live_role`)으로 읽고, 설비 마스터 표 · Space 가 같은 판정을 쓴다.

- **배치 칸 판정** — 가정 세션은 배치 칸 고침이 그 시나리오의 배치 차이(머리 풍선 · 저장 글),
  남이 그 시나리오에 다른 배치를 저장한 낡은 쌍은 「배치 잠김」 표지, 찍힌 역할이 바뀐 회차(남의
  발행)는 설비 마스터가 Space 상자를 가리키는 잠금 글 · 잠긴 붙여넣기 거절.
- **다른 시나리오 일정 호기 삭제** — 묻지 않고 저장하고 결과 글이 지운 호기 수 · 일정이 함께 빠진
  다른 시나리오 수를 적는다(설비 마스터 · 사이드바 팝업 같은 저장).

저장한 뒤에는 지금 앱이 여는 같은 입구(저장소 · 지금 화면 AppTest)로 다시 읽어 같은 값인지 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http
from grid_fake import Calls, install_fake_grid
from streamlit.testing.v1 import AppTest
from test_equipment_assumption_rawdata import _buffer_value, _official, _page, _scenario
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _seeded,
    _session,
    _set,
)

from capa_simulation import settings
from capa_simulation.api import (
    equipment_drafts,
    equipment_scenario_tools,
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
    """편집본(프로세스 메모리) · 캐시를 시험마다 비우고 「DB 폴더를 받은 서버」 표지를 세운다 —
    요청이 바꾼 DB 자리는 끝에 되돌린다."""
    from capa_simulation.api import app

    STORE.clear()
    equipment_drafts.BOOK.clear()
    equipment_tables.clear()
    clear_equipment_repository()
    before = (app._SERVED["data_dir"], settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"], settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    STORE.clear()
    equipment_drafts.BOOK.clear()
    equipment_tables.clear()
    clear_equipment_repository()


@pytest.fixture
def grid(monkeypatch: pytest.MonkeyPatch) -> Calls:
    return install_fake_grid(monkeypatch)


def _forget_caches() -> None:
    """남이 저장한 뒤 — 다른 프로세스가 새로 여는 것과 같게 캐시를 비운다."""
    import streamlit as st

    st.cache_data.clear()
    clear_equipment_snapshot_cache()
    clear_floor_layout_cache()
    clear_floor_state_cache()
    clear_equipment_repository()


class Api:
    """새 서버 창구 — 브라우저가 든 설비 시나리오 쌍(`pair`)을 요청마다 머리 `X-Capa-Eq` 로 싣는다.
    지금 화면 AppTest 가 같은 프로세스에서 `settings` 를 제 DB 로 바꾸므로 요청마다 이 DB 로
    되돌린다."""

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
                                *equipment_scenario_tools.routes(),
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

    def post(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        answer = http(
            self.app,
            "POST",
            f"/api/v1{path}",
            body=json.dumps(body).encode(),
            headers={"content-type": "application/json", **self._headers()},
        )
        parsed: dict[str, Any] = json.loads(answer.body)
        data = parsed.get("data")
        return answer.status, parsed if data is None else data

    def ok(self, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        status, data = self.post(path, body or {})
        assert status == 200, data
        return data

    # ---------------------------------------------------------------- Space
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
        return self.ok(f"/space/floors/{floor}/apply", body)

    # ---------------------------------------------------------------- 설비 마스터
    def open_draft(self) -> dict[str, Any]:
        draft = self.ok("/equipment/drafts")
        self.ok(f"/equipment/drafts/{draft['draft_id']}/load", {"kind": "all", "ids": []})
        return self.get(f"/equipment/drafts/{draft['draft_id']}")

    def ops(self, draft: dict[str, Any], *ops: dict[str, Any]) -> dict[str, Any]:
        return self.ok(f"/equipment/drafts/{draft['draft_id']}/ops", {"ops": list(ops)})

    def save(self, draft: dict[str, Any]) -> dict[str, Any]:
        return self.ok(f"/equipment/drafts/{draft['draft_id']}/save", {"note": ""})

    def read(self, draft: dict[str, Any]) -> dict[str, Any]:
        return self.get(f"/equipment/drafts/{draft['draft_id']}")

    def preview(self, draft: dict[str, Any], text: str) -> tuple[int, dict[str, Any]]:
        return self.post(
            f"/equipment/drafts/{draft['draft_id']}/import/preview",
            {"target": "설비 마스터", "text": text},
        )


def _two(tmp_path: Path) -> tuple[DuckDBEquipmentRepository, str]:
    """「운영 일정」 r1(공식 v1) + 그것을 복제한 「셋업 실무」 r1 — 둘 다 EQ-01 · EQ-02 일정."""
    repository = _seeded(tmp_path)
    return repository, _clone(repository).equipment_scenario_id


def _db(tmp_path: Path) -> Path:
    return tmp_path / "equipment.duckdb"


def _held_role() -> str | None:
    """이 탭(시험 문맥 — 사람 「」 · 탭 「-」) 설비 편집본에 찍힌 역할."""
    held = STORE.peek(("", "-"))
    return held.role if held is not None else None


def _tsv(frame: pd.DataFrame) -> str:
    """붙여넣기 글 — 머리 줄 + 칸 글(빈 칸은 빈 글, 날짜는 날만)."""

    def cell(value: Any) -> str:
        if value is None or (not isinstance(value, str) and bool(pd.isna(value))):
            return ""
        if isinstance(value, pd.Timestamp):
            return value.date().isoformat()
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)

    lines = ["\t".join(str(column) for column in frame.columns)]
    lines.extend("\t".join(cell(value) for value in row) for row in frame.itertuples(index=False))
    return "\n".join(lines)


def _notices(reply: dict[str, Any]) -> str:
    return " ".join(str(note.get("full")) for note in reply.get("notices") or [])


# ------------------------------------------------------------------ 배치 칸 — 가정 · 공식 · 잠금


def test_an_assumption_grid_layout_edit_stamps_overlay_and_saves_only_that_scenario(
    tmp_path: Path, grid: Calls
) -> None:
    """가정 세션 — 맨 위 줄 표 고르기 풍선이 배치 칸 저장 자리(공식 자리로 되돌림)를 말하고, 표로
    고친 배치 칸은 편집본에 그대로 들어가며 역할 "overlay" 를 찍는다. 저장하면 그 시나리오 새
    리비전의 배치 차이고 공식은 그대로다 — 지금 앱이 다시 읽어도 같다."""
    from capa_simulation.components.equipment_master_tab import head_help

    repository, setup = _two(tmp_path)
    api = Api(_db(tmp_path), (setup, None))
    draft = api.open_draft()
    layout = draft["layout"]
    assert layout["mode"] == "overlay" and layout["lock"] is None
    assert layout["headHelp"] == plain_text(head_help("overlay"))
    assert layout["headHelp"].startswith("표 — 설비 마스터")
    assert "공식 자리로 되돌릴 수 있습니다" in layout["headHelp"]

    api.ops(
        draft,
        {"op": "cell", "id": "s:EQ-01", "col": "X좌표", "text": "50"},
        {"op": "cell", "id": "s:EQ-01", "col": "설비이력", "text": "고치는 중"},
    )
    assert _held_role() == "overlay"
    saved = api.save(draft)

    assert saved["saved"] is True, saved
    assert "「셋업 실무」의 가정 배치를 저장했습니다(공식과 다른 호기 1대)" in saved["message"]
    assert "Space 현황은" not in saved["message"]
    scenario = _scenario(repository, setup)
    assert scenario.latest_revision_no == 2 and scenario.latest_layout_unit_count == 1
    assert _official(repository, "EQ-01", "X좌표") == 10
    # 지금 앱(가용설비 현황 설비 마스터 탭 AppTest)이 그 시나리오를 열면 같은 값을 읽는다.
    page = _page(repository, setup)
    assert _buffer_value(page, "EQ-01", "X좌표") == 50.0
    assert _buffer_value(page, "EQ-01", "설비이력") == "고치는 중"


def test_an_official_session_head_help_says_the_official_layout(tmp_path: Path) -> None:
    from capa_simulation.components.equipment_master_tab import head_help

    _two(tmp_path)
    draft = Api(_db(tmp_path), (OPERATIONS, None)).open_draft()
    assert draft["layout"]["mode"] == "official"
    assert draft["layout"]["headHelp"] == plain_text(head_help("official"))
    assert draft["layout"]["headHelp"].endswith("배치 칸은 공식 배치(공통 대장)에 저장됩니다.")


def test_an_official_import_preview_warns_the_official_layout_moves(tmp_path: Path) -> None:
    """공식 세션의 「엑셀·CSV로 한꺼번에」 붙여넣기가 배치 칸을 바꾸면 미리보기 주의에 공식 배치가
    바뀐다고 적는다 — 지금 팝업 미리보기의 같은 주의(알림 칸이 그리는 맨 글)."""
    _two(tmp_path)
    api = Api(_db(tmp_path), (OPERATIONS, None))
    draft = api.open_draft()
    status, reply = api.preview(draft, "설비명\tX좌표\nEQ-01\t55")

    assert status == 200, reply
    assert "공식 배치 1칸(호기 1대 — EQ-01)이 바뀝니다" in _notices(reply["review"]), reply


def test_an_assumption_readded_unit_saves_as_that_scenarios_layout(tmp_path: Path) -> None:
    """가정 세션에서 지운 호기를 같은 이름으로 다시 넣고(엑셀·CSV 붙여넣기 — 같은 설비명이면 같은
    호기) 배치를 옮겨 저장해도 같은 호기라 그 시나리오의 배치 차이로 가고 공식 X좌표는 그대로다."""
    repository, setup = _two(tmp_path)
    api = Api(_db(tmp_path), (setup, None))
    draft = api.open_draft()
    api.ops(draft, {"op": "delete", "ids": ["s:EQ-01"]})
    row = _session(repository, setup).equipment
    row = row.loc[row["설비명"].eq("EQ-01")].assign(**{"X좌표": 77.0})
    status, reply = api.preview(draft, _tsv(row))
    assert status == 200, reply
    applied = api.ok(
        f"/equipment/drafts/{draft['draft_id']}/import/apply",
        {"target": "설비 마스터", "text": _tsv(row), "token": reply["review"]["token"]},
    )
    assert applied["applied"] is True, applied
    assert _held_role() == "overlay"
    saved = api.save(draft)

    assert saved["saved"] is True, saved
    assert _official(repository, "EQ-01", "X좌표") == 10
    assert _session(repository, setup).equipment.set_index("설비명").loc["EQ-01", "X좌표"] == 77.0


def _stale_with_other_layout(tmp_path: Path) -> tuple[DuckDBEquipmentRepository, str, str]:
    """「셋업 실무」 r1 에 묶인 쌍 — 그 뒤 남이 그 시나리오에 다른 배치(EQ-02 X=70)를 r2 로 저장."""
    repository, setup = _two(tmp_path)
    pinned = _scenario(repository, setup).latest_schedule_revision_id
    assert pinned is not None
    theirs = _session(repository, setup)
    repository.save_equipment(
        _request(theirs, setup, equipment=_set(theirs.equipment, "EQ-02", "X좌표", 70.0))
    )
    _forget_caches()
    return repository, setup, pinned


def test_a_stale_assumption_with_another_layout_marks_the_master_head_like_the_page(
    tmp_path: Path,
) -> None:
    """남이 그 가정 시나리오에 다른 배치를 저장한 낡은 쌍 — 설비 마스터 머리 아래 「배치 잠김」
    표지가 서고 풍선이 지금 화면 표지 풍선과 같다(무엇이 잠기는지 + 까닭). 표의 배치 칸 잠금 까닭도
    같은 글이다."""
    from test_equipment_pages import PROJECT_ROOT, _page_script

    from capa_simulation.components.equipment_master_tab import LAYOUT_LOCK_MARK
    from capa_simulation.equipment_scenario_activation import SELECTION_KEY

    repository, setup, pinned = _stale_with_other_layout(tmp_path)
    page_script = PROJECT_ROOT / "app_pages" / "available_equipment_status.py"
    app = AppTest.from_string(
        _page_script(page_script, repository.database_path), default_timeout=90
    )
    app.session_state[SELECTION_KEY] = {"scenario_id": setup, "schedule_revision_id": pinned}
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    (mark,) = [item for item in app.caption if item.value == LAYOUT_LOCK_MARK]
    page_help = str(mark.proto.help)

    draft = Api(_db(tmp_path), (setup, pinned)).open_draft()
    layout = draft["layout"]
    assert layout["mode"] == "locked"
    assert layout["mark"] == {"icon": "lock", "text": "배치 잠김"}
    assert layout["lock"] == plain_text(page_help)
    assert "배치 편집이 잠겨 있어" in layout["lock"]
    assert "r2에 다른 배치가 저장됐습니다" in layout["lock"]
    assert draft["grid"]["lockReasons"]["layout"] in layout["lock"]


def _role_changed(
    tmp_path: Path, *, canvas: bool = False
) -> tuple[DuckDBEquipmentRepository, str, Api, dict[str, Any]]:
    """공식 「운영 일정」 쌍에서 표로 EQ-01 X좌표를 고쳐(`canvas` 면 Space 에서 층 캔버스를
    넓혀) 역할 "official" 을 찍은 뒤, 남이 「셋업 실무」 를 공식으로 지정한다(그 쌍의 저장본은
    그대로 — 세션 역할만 가정이 됨)."""
    repository, setup = _two(tmp_path)
    api = Api(_db(tmp_path), (OPERATIONS, None))
    draft = api.open_draft()
    if canvas:
        # Space 층 캔버스 넓힘(층 값 대기분 — 설비 마스터 표에는 배치 편집이 없다).
        data = api.editor()
        width, height = float(data["canvas"]["width"]), float(data["canvas"]["height"])
        applied = api.apply(canvas={"width": width + 10, "height": height})
        assert applied["accepted"] is True, applied
    else:
        api.ops(draft, {"op": "cell", "id": "s:EQ-01", "col": "X좌표", "text": "55"})
    assert _held_role() == "official"
    release = _scenario(repository, setup).latest_schedule_revision_id
    assert release is not None
    repository.publish_equipment_release(
        release, released_by=None, note=None, expected_latest_release_no=1
    )
    _forget_caches()
    return repository, setup, api, draft


def test_a_role_change_locks_the_master_and_points_at_the_space_box(tmp_path: Path) -> None:
    """찍힌 역할이 바뀐 잠금 글 — 설비 마스터는 「배치 변경만 버리기」 단추가 없어 Space 현황
    저장 안 한 배치 변경 상자를 가리키고(머리 표지 · 표 칸 잠금 까닭), Space 현황은 그 자리의 단추를
    가리킨다(세션 줄 표지 · 배치 편집 토글). Space 에서 배치 변경만 버리면 찍힘이 걷혀 설비 마스터도
    지금 역할(가정)로 풀린다."""
    from capa_simulation.api.equipment_scenarios import open_session
    from capa_simulation.components.equipment_master_tab import layout_lock_help
    from capa_simulation.equipment_scenario_activation import space_edit_mode

    _repository, _setup, api, draft = _role_changed(tmp_path)
    mode = space_edit_mode(
        open_session(str(_db(tmp_path)), (OPERATIONS, None)), stamped_role="official"
    )
    assert mode.layout == "locked"

    master = api.read(draft)
    layout = master["layout"]
    assert layout["mode"] == "locked"
    assert layout["lock"] == plain_text(layout_lock_help(mode.master_tab_lock_reason))
    assert "Space 현황 「저장 안 한 배치 변경」 상자의 「배치 변경만 버리기」 로" in layout["lock"]
    assert master["grid"]["lockReasons"]["layout"] == mode.master_tab_lock_reason
    space = api.get(f"/space/floors/{FLOOR}/view")["meta"]
    assert space["session"]["mark"]["help"] == mode.lock_reason
    assert "— 「배치 변경만 버리기」 로 버린 뒤" in space["session"]["mark"]["help"]
    assert space["toggles"]["edit"]["lock"] == mode.lock_reason

    api.ok("/space/draft/discard", {"scope": "layout"})
    after = api.read(draft)
    assert after["layout"]["mode"] == "overlay" and after["layout"]["lock"] is None
    assert "layout" not in after["grid"]["lockReasons"]
    assert _held_role() is None


def test_an_op_that_first_meets_a_role_change_tells_the_screen_to_reread(tmp_path: Path) -> None:
    """남의 발행을 처음 알아챈 요청이 배치에 닿지 않는 칸 고침이어도 답이 잠긴 판정과 `layoutMoved`
    를 싣는다 — 화면이 표의 칸 잠금까지 편집본 전체를 다시 받는다. 다시 받은 뒤의 op 는 그대로."""
    _repository, _setup, api, draft = _role_changed(tmp_path)
    reply = api.ops(draft, {"op": "cell", "id": "s:EQ-02", "col": "설비이력", "text": "메모"})

    assert reply["layout"]["mode"] == "locked" and reply["layoutMoved"] is True
    assert api.read(draft)["layout"]["mode"] == "locked"
    again = api.ops(draft, {"op": "cell", "id": "s:EQ-02", "col": "설비이력", "text": "메모 둘"})
    assert again["layoutMoved"] is False


def test_the_locked_paste_check_takes_new_units_and_unchanged_layout_cells(tmp_path: Path) -> None:
    """찍힌 역할이 바뀌어 잠긴 회차(Space 층 캔버스 대기분으로 찍힘 — 표에는 배치 편집 없음)의
    붙여넣기 — 자리 없는 새 호기 · 저장본 값 그대로의 배치 칸은 받고, 새 호기 자리 · 있던 호기 배치
    칸 고침은 지금 팝업과 같은 글(`layout_paste_refusal` — 잠금 까닭 포함)로 미리보지 않는다. 표에
    배치 편집이 이미 있으면 후보 전체가 그것을 들어 어느 붙여넣기도 막힌다(지금과 같음)."""
    repository, _setup, api, draft = _role_changed(tmp_path, canvas=True)
    saved = _session(repository).equipment
    reason = api.read(draft)["grid"]["lockReasons"]["layout"]

    def paste(frame: pd.DataFrame) -> tuple[int, dict[str, Any]]:
        """(상태, 답) — 미리보기 거부는 200 + `refused`(콘솔 없음)라 거부 글을 답 자리로 올린다."""
        status, reply = api.preview(draft, _tsv(frame))
        refused = reply.get("refused") if status == 200 else None
        if refused is not None:
            # 알림창이 그대로 그리는 맨 글 — 마크다운 막음 역빗금이 남지 않는다.
            assert "\\" not in str(refused.get("message")), reply
            return int(refused["status"]), refused
        return status, reply

    same = saved.loc[saved["설비명"].eq("EQ-02")]
    status, reply = paste(same)
    assert status == 200, reply
    new = same.assign(설비명="EQ-NEW", 동=None, 층=None, X좌표=None, Y좌표=None)
    status, reply = paste(new)
    assert status == 200, reply
    status, placed = paste(same.assign(설비명="EQ-NEW", X좌표=70.0))
    assert status == 422, placed
    assert (
        "붙여넣기가 새 호기 1대(EQ-NEW)에 자리(동·층·X좌표·Y좌표)를 넣습니다" in placed["message"]
    )
    assert plain_text(reason) in placed["message"]
    status, moved = paste(same.assign(X좌표=33.0))
    assert status == 422, moved
    assert "붙여넣기가 있던 호기 1대(EQ-02)의 배치 칸을 바꿉니다" in moved["message"]


def test_a_reverted_layout_edit_drops_the_stamp_so_a_role_change_does_not_lock(
    tmp_path: Path,
) -> None:
    """칸 되돌리기로 배치 편집이 사라지면 찍힘이 걷힌다(지금 `live_layout_role`) — 그 뒤 남이 공식을
    바꿔도 설비 마스터 · Space 모두 잠그지 않는다."""
    repository, setup = _two(tmp_path)
    api = Api(_db(tmp_path), (OPERATIONS, None))
    draft = api.open_draft()
    api.ops(draft, {"op": "cell", "id": "s:EQ-01", "col": "X좌표", "text": "55"})
    api.ops(draft, {"op": "cell", "id": "s:EQ-01", "col": "X좌표", "text": "10"})
    release = _scenario(repository, setup).latest_schedule_revision_id
    assert release is not None
    repository.publish_equipment_release(
        release, released_by=None, note=None, expected_latest_release_no=1
    )
    _forget_caches()

    assert api.read(draft)["layout"]["mode"] == "overlay"
    assert api.get(f"/space/floors/{FLOOR}/view")["meta"]["session"]["mark"] is None
    assert _held_role() is None


def _judge_while_held(context: Any) -> tuple[list[Any], bool]:
    """다른 스레드(같은 탭 쓰기 꼴)가 그 탭 잠금을 든 동안 Space 편집 판정을 부른다 — (판정,
    기다렸나)."""
    import threading

    holding, finish = threading.Event(), threading.Event()

    def writer() -> None:
        with STORE.tab_lock("", "-"):
            holding.set()
            finish.wait(30)

    modes: list[Any] = []
    held = threading.Thread(target=writer)
    held.start()
    assert holding.wait(10)
    reader = threading.Thread(target=lambda: modes.append(space_editor._edit_mode(context)))
    reader.start()
    reader.join(15)
    waited = reader.is_alive()
    finish.set()
    held.join(10)
    reader.join(15)
    return modes, waited


def test_the_space_edit_judgement_does_not_wait_for_a_write_holding_the_tab(
    tmp_path: Path,
) -> None:
    """Space 편집 판정(`_edit_mode`)은 같은 탭 쓰기(저장 · 적용 · 설비 마스터 op)가 든 탭 잠금을
    기다리지 않는다. 그동안은 찍힘을 걷지 않고 읽어 판정이 같고(살아 있는 찍힘 — 잠김), 잠금이
    풀리면 지금처럼 살아 있는 찍힘으로 판정한다. 창구 단위로 기다리지 않는 창은 아래 창구 시험이
    본다."""
    from capa_simulation.api.equipment_scenarios import _CURRENT_PAIR

    _repository, _setup, api, _draft = _role_changed(tmp_path)
    api._headers()
    token = _CURRENT_PAIR.set((OPERATIONS, None))
    try:
        context = space_editor.open_context(str(_db(tmp_path)), today=None, as_of=None, basis=None)
        assert space_editor._edit_mode(context).layout == "locked"
        modes, waited = _judge_while_held(context)
        assert not waited, "판정이 쓰기의 탭 잠금을 기다렸다"
        assert [mode.layout for mode in modes] == ["locked"]
        assert _held_role() == "official"
    finally:
        _CURRENT_PAIR.reset(token)


def test_a_stale_stamp_judged_while_the_tab_is_held_reads_as_cleared(tmp_path: Path) -> None:
    """잠금을 못 잡은 판정도 잡았을 때와 같은 값이다 — 층 캔버스를 넓혔다 되돌려(배치 편집 · 층 값
    대기분 없음) 찍힘만 남은 탭에서 남이 가정 시나리오를 공식으로 지정하면, 쓰기가 탭 잠금을 든
    동안의 판정은 날 찍힘(공식)으로 잠그지 않고 걷은 것으로 읽어 지금 역할로 연다(찍힘은 걷지 않고 —
    걷기는 잠금을 잡는 다음 판정 몫). 전에는 그 창의 층 편집기 GET 이 편집기 없이 잠김 표지를 실어
    화면이 층 편집 토글을 껐다(6차 반박 D2)."""
    from capa_simulation.api.equipment_scenarios import _CURRENT_PAIR

    repository, setup = _two(tmp_path)
    api = Api(_db(tmp_path), (OPERATIONS, None))
    api.open_draft()
    data = api.editor()
    width, height = float(data["canvas"]["width"]), float(data["canvas"]["height"])
    assert api.apply(canvas={"width": width + 10, "height": height})["accepted"] is True
    assert api.apply(canvas={"width": width, "height": height})["accepted"] is True
    assert _held_role() == "official"
    release = _scenario(repository, setup).latest_schedule_revision_id
    assert release is not None
    repository.publish_equipment_release(
        release, released_by=None, note=None, expected_latest_release_no=1
    )
    _forget_caches()
    api._headers()
    token = _CURRENT_PAIR.set((OPERATIONS, None))
    try:
        context = space_editor.open_context(str(_db(tmp_path)), today=None, as_of=None, basis=None)
        modes, waited = _judge_while_held(context)
        assert not waited
        assert [mode.layout for mode in modes] == ["overlay"], modes
        assert _held_role() == "official"
        assert space_editor._edit_mode(context).layout == "overlay"
        assert _held_role() is None
    finally:
        _CURRENT_PAIR.reset(token)


def test_a_space_view_answers_when_a_write_takes_the_tab_after_it_opened_the_draft(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """창구 단위 — 읽기 창구(/views/space-status)가 그 탭 편집본을 연(`space_draft.open_draft`)
    바로 뒤 같은 탭 쓰기가 탭 잠금을 잡아도 그 쓰기를 기다리지 않고 답한다(같은 답). 편집본을 열기
    전에 쓰기가 잠금을 든 창은 지금도 그 쓰기 뒤에 답한다(편집본 열기가 같은 잠금을 기다림 — 그
    창은 이 판정 고침 밖)."""
    import threading
    import time

    from capa_simulation.api import space_draft

    _repository, _setup, api, _draft = _role_changed(tmp_path)
    plain = api.get("/views/space-status")
    hold = 3.0
    finish = threading.Event()
    threads: list[threading.Thread] = []
    armed = {"on": True}
    original = space_draft.open_draft

    def wrapped(context: Any, *, create: bool) -> Any:
        out = original(context, create=create)
        if armed["on"]:
            armed["on"] = False
            holding = threading.Event()

            def writer() -> None:
                with STORE.tab_lock("", "-"):
                    holding.set()
                    finish.wait(hold)

            thread = threading.Thread(target=writer)
            thread.start()
            threads.append(thread)
            assert holding.wait(5)
        return out

    monkeypatch.setattr(space_draft, "open_draft", wrapped)
    started = time.monotonic()
    during = api.get("/views/space-status")
    took = time.monotonic() - started
    finish.set()
    for thread in threads:
        thread.join(10)
    assert threads, "감싼 open_draft 를 거치지 않았다"
    assert took < hold, f"읽기 창구가 쓰기의 탭 잠금을 기다렸다({took:.2f}s)"
    assert {k: v for k, v in during.items() if k != "meta"} == {
        k: v for k, v in plain.items() if k != "meta"
    }


def test_an_assumption_group_across_official_floors_is_a_fix_first_line(tmp_path: Path) -> None:
    """가정 세션(배치 차이가 아직 없는 갓 복제 — 공식 자리 빈 dict)에서 공식 층이 다른 호기를 한
    묶음으로 묶는 고침은 「저장하기 전에 고칠 것」 에 오르고 저장을 막는다 — 지금 `_table_errors` 의
    가정 세션 묶음 거부 줄(같은 판정 `assumption_group_refusal`, 같은 글 꼴)."""
    from test_equipment_assumption_rawdata import _grouped_fleet

    from capa_simulation.components.equipment_data_workspace import layout_lock_origins
    from capa_simulation.services.layout_overlay import assumption_group_refusal

    repository, setup = _grouped_fleet(tmp_path)
    api = Api(_db(tmp_path), (setup, None))
    draft = api.open_draft()
    assert draft["layout"]["mode"] == "overlay"
    reply = api.ops(
        draft,
        {"op": "cell", "id": "s:EQ-03", "col": "Main 설비", "text": "MOD-1"},
        {"op": "cell", "id": "s:EQ-03", "col": "층", "text": "1F"},
    )
    mine = _session(repository, setup).equipment
    edited = _set(_set(mine, "EQ-03", "Main 설비", "MOD-1"), "EQ-03", "층", "1F")
    found = assumption_group_refusal(edited, mine, layout_lock_origins(edited, mine, {}), {})
    assert found is not None
    line = f"{found[1]} · Main 설비 — {found[0]}"
    errors = [" ".join(map(str, item)) for item in reply["changes"]["errors"]]
    assert any(line in text for text in errors), errors
    before = len(repository.list_revisions())
    saved = api.save(draft)
    assert saved["saved"] is False and "고쳐야 저장됩니다" in saved["message"], saved
    assert len(repository.list_revisions()) == before
    # 묶음 고침을 되돌리면 줄이 걷힌다.
    api.ops(
        draft,
        {"op": "revert", "id": "s:EQ-03", "col": "층"},
        {"op": "revert", "id": "s:EQ-03", "col": "Main 설비"},
    )
    again = api.read(draft)
    assert not any(
        "공식 층이 다른 호기를 한 묶음으로" in " ".join(map(str, item))
        for item in again["changes"]["errors"]
    ), again["changes"]["errors"]


# ------------------------------------------------------------------ 다른 시나리오 일정 호기 삭제


def _delete(api: Api, draft: dict[str, Any], name: str) -> None:
    api.ops(draft, {"op": "delete", "ids": [f"s:{name}"]})


def test_removing_a_unit_scheduled_in_another_scenario_saves_and_says_so(tmp_path: Path) -> None:
    """검수표 11/02 equip-13 — 저장에 확인이 없고, 저장하면 공통 대장에서 빠지며 결과 글이 지운 호기
    수와 일정이 함께 빠진 다른 설비 시나리오 수를 적는다."""
    repository, setup = _two(tmp_path)
    api = Api(_db(tmp_path), (OPERATIONS, None))
    draft = api.open_draft()
    _delete(api, draft, "EQ-02")
    saved = api.save(draft)

    assert saved["saved"] is True, saved
    assert len(repository.list_revisions()) == 2
    assert "EQ-02" not in set(_session(repository).equipment["설비명"])
    assert "EQ-02" not in set(_session(repository, setup).equipment["설비명"])
    assert "지운 호기 1대(다른 설비 시나리오 1개 일정도 빠짐)" in saved["message"], saved


def test_the_removal_count_is_taken_when_the_save_writes(tmp_path: Path) -> None:
    """지운 호기의 일정이 빠진 시나리오 수는 저장이 쓰는 그때의 수다 — 화면을 그린 뒤 남이 그 호기
    일정이 든 시나리오를 만들어도(복제) 그것까지 센다."""
    repository, _ = _two(tmp_path)
    api = Api(_db(tmp_path), (OPERATIONS, None))
    draft = api.open_draft()
    _delete(api, draft, "EQ-02")
    _clone(repository, "두 번째 가정")
    _forget_caches()
    saved = api.save(draft)

    assert saved["saved"] is True, saved
    assert len(repository.list_revisions()) == 2
    assert "다른 설비 시나리오 2개 일정도 빠짐" in saved["message"], saved


def test_the_popup_save_removes_the_unit_and_says_so_like_the_tab(tmp_path: Path) -> None:
    """사이드바 팝업 저장은 설비 마스터와 같은 저장이다 — 지울 호기로 거절되던 길이 없고 같은 결과
    글이 성공 알림 하나로 간다(화면이 알림창 · Alarm 사건 알림 FL-01 로 싣는다)."""
    repository, setup = _two(tmp_path)
    api = Api(_db(tmp_path), (OPERATIONS, None))
    draft = api.open_draft()
    _delete(api, draft, "EQ-02")
    reply = api.ok("/equipment-scenarios/save", {"note": ""})

    assert reply["saved"] is True, reply
    assert len(repository.list_revisions()) == 2
    assert "EQ-02" not in set(_session(repository, setup).equipment["설비명"])
    (note,) = reply["notices"]
    assert note["kind"] == "success"
    assert "다른 설비 시나리오 1개 일정도 빠짐" in note["text"]


def test_removing_a_unit_only_this_scenario_schedules_names_no_other_scenario(
    tmp_path: Path,
) -> None:
    repository = _seeded(tmp_path)
    api = Api(_db(tmp_path), (OPERATIONS, None))
    draft = api.open_draft()
    _delete(api, draft, "EQ-02")
    saved = api.save(draft)

    assert saved["saved"] is True, saved
    assert len(repository.list_revisions()) == 2
    assert "지운 호기 1대 " in saved["message"] or "지운 호기 1대." in saved["message"]
    assert "일정도 빠짐" not in saved["message"]
