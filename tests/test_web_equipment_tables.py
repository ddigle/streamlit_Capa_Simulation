# Purpose: 설비 편집본 비가동 일정 편집표 · 일괄 삭제 · 엑셀·CSV 넣기 · 양식 창구를 지킨다.

"""새 서버 설비 마스터 ② 창구(`api.equipment_tables`).

DB 는 합성 데모 fleet(`equipment_samples` — 오늘 기준)을 저장본 하나로 세운 사본이다. 쓰기는
편집본(서버가 번호 뒤에 든다)만 바꾸고, 저장은 편집본 창구 「리비전 저장」 이 지금 화면과 같은
저장소 함수로 한다 — 저장 뒤 지금 앱이 여는 같은 입구(`space_editor.open_session`)로 다시 읽어 같은
값인지 본다. 미리보기 · 삭제 계획 · 되살리기 · 양식 · 현재 데이터 바이트는 지금 화면이 부르는 같은
함수의 결과와 견준다.
"""

from __future__ import annotations

import base64
import json
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount
from test_web_space_editor import _saved_fleet

from capa_simulation import settings
from capa_simulation.api import equipment_drafts, equipment_tables
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.auth import grades
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import (
    sample_downtime_schedule,
    sample_equipment_baseline,
    sample_equipment_master,
)


@pytest.fixture
def app(tmp_path: Path) -> Any:
    from capa_simulation.api import app as api_app

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"])
    database = _saved_fleet(
        tmp_path / "equipment.duckdb", sample_equipment_master(anchor_date=date.today())
    )
    # 기존 보유대수 예시 행(손대지 않은 합성 행)은 저장 벽이 막는다 — 값을 바꾼 저장본으로 다시
    # 세운다.
    baseline = sample_equipment_baseline()
    baseline["기존보유대수"] = baseline["기존보유대수"] + 1
    DuckDBEquipmentRepository(database).save_snapshot(
        baseline,
        sample_equipment_master(anchor_date=date.today()),
        sample_downtime_schedule(anchor_date=date.today()),
    )
    api_app.remember_data_dir(tmp_path)
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    equipment_tables.clear()
    routes = [*equipment_drafts.ROUTES, *equipment_tables.ROUTES]
    yield Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"] = before
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    equipment_tables.clear()


def _call(app: Any, method: str, path: str, body: Any = None) -> tuple[int, dict[str, Any]]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": "tabA"}
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _ok(app: Any, method: str, path: str, body: Any = None) -> dict[str, Any]:
    status, reply = _call(app, method, path, body)
    assert status == 200, reply
    data: dict[str, Any] = reply["data"]
    return data


def _open(app: Any) -> dict[str, Any]:
    return _ok(app, "POST", "/equipment/drafts")


def _rows(table: dict[str, Any]) -> list[dict[str, Any]]:
    """편집표 줄을 보낼 꼴로 — 편집본 자리(at)를 붙인다."""
    return [{"at": index, "cells": list(row)} for index, row in enumerate(table["rows"])]


def _snapshot_downtime() -> pd.DataFrame:
    from capa_simulation.api import space_editor

    clear_equipment_repository()
    session = space_editor.open_session(str(settings.EQUIPMENT_DUCKDB_PATH))
    assert session.snapshot is not None
    return session.snapshot.downtime


def _texts(notices: list[dict[str, Any]]) -> list[str]:
    return [str(note["full"]) for note in notices]


def test_the_downtime_table_carries_the_saved_schedule_and_the_editor_columns(app: Any) -> None:
    from capa_simulation.services.equipment_contract import DOWNTIME_COLUMNS, DOWNTIME_TYPES

    draft = _open(app)
    data = _ok(app, "GET", f"/equipment/drafts/{draft['draft_id']}/tables/downtime")
    table = data["table"]
    assert [column["name"] for column in table["columns"]] == list(DOWNTIME_COLUMNS)
    assert [column["name"] for column in table["columns"] if column["required"]] == [
        "설비명",
        "비가동유형",
        "시작일",
    ]
    kinds = {column["name"]: column["kind"] for column in table["columns"]}
    assert kinds["비가동유형"] == "choice" and kinds["시작일"] == kinds["종료일"] == "date"
    assert set(DOWNTIME_TYPES) <= set(table["columns"][1]["options"])
    saved = _snapshot_downtime()
    assert len(table["rows"]) == len(saved) > 0
    first = saved.iloc[0]
    assert table["rows"][0][0] == first["설비명"]
    assert table["rows"][0][2] == pd.Timestamp(first["시작일"]).strftime("%Y-%m-%d")
    assert table["readOnly"] is None and table["stale"] is False
    # 표 막대 CSV 는 그 표를 고치는 등급부터(지금 grade_ui.toolbar_scope(TABLE_ACTIONS[비가동])).
    assert table["csv"] is True
    assert data["summary"]["pending"] == 0


def test_an_unchanged_apply_keeps_the_draft_clean(app: Any) -> None:
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    reply = _ok(app, "PUT", path, {"rows": _rows(table), "version": table["version"]})
    assert reply["changed"] is False and reply["rev"] == table["rev"]
    assert reply["summary"]["pending"] == 0 and reply["changes"]["others"] == ""


def test_a_downtime_edit_counts_as_a_change_and_saves_a_revision_the_app_reads(app: Any) -> None:
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    rows = _rows(table)
    rows[0]["cells"][4] = "DEMO 사유 고침"
    reply = _ok(app, "PUT", path, {"rows": rows, "version": table["version"]})
    assert reply["changed"] is True
    # 머리 「저장 전 변경」 은 다른 표 한 줄을 하나로 센다(지금 탭 pending) — 「리비전 저장」 이
    # 선다.
    assert reply["summary"]["pending"] == 1 and reply["summary"]["total"] == 0
    assert reply["changes"]["others"] == "비가동 일정 1행 바뀜 — 함께 저장됩니다"
    saved = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft['draft_id']}/save",
        {"note": "DEMO 비가동", "saved_by": "DEMO"},
    )
    assert saved["saved"] is True, saved
    downtime = _snapshot_downtime()
    assert downtime.iloc[0]["상세사유"] == "DEMO 사유 고침"
    assert saved["draft"]["summary"]["pending"] == 0


def test_a_new_row_and_a_date_round_trip_through_the_save(app: Any) -> None:
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    name = table["rows"][0][0]
    rows = [*_rows(table), {"at": None, "cells": [name, "공사", "2026-12-20", "", "", "DEMO"]}]
    reply = _ok(app, "PUT", path, {"rows": rows, "version": table["version"]})
    assert reply["changed"] is True and len(reply["table"]["rows"]) == len(rows)
    assert _ok(app, "POST", f"/equipment/drafts/{draft['draft_id']}/save", {})["saved"] is True
    downtime = _snapshot_downtime()
    added = downtime.loc[downtime["비고"].eq("DEMO")]
    assert len(added) == 1 and pd.Timestamp(added.iloc[0]["시작일"]).date() == date(2026, 12, 20)
    assert pd.isna(added.iloc[0]["종료일"])


def test_a_duplicated_key_is_a_fix_first_line_and_the_save_refuses_it(app: Any) -> None:
    """겹침 — 설비명 · 비가동유형 · 시작일이 같은 두 줄은 지금 정규화(`prepare_downtime_schedule`)
    글로 막는다."""
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    rows = _rows(table)
    rows.append({"at": None, "cells": list(table["rows"][0])})
    reply = _ok(app, "PUT", path, {"rows": rows, "version": table["version"]})
    lines = [item[3] for item in reply["changes"]["errors"]]
    assert any(
        line.startswith("비가동 일정 — 설비명·비가동유형·시작일이 중복되었습니다") for line in lines
    ), lines
    assert reply["changes"]["counts"]["errors"] >= 1
    # 저장 앞 판정(지금 `_save_revision` 첫 벽)은 거절 아닌 답 — 200 · saved False · kind error.
    refused = _ok(app, "POST", f"/equipment/drafts/{draft['draft_id']}/save", {})
    assert refused["saved"] is False and refused["kind"] == "error", refused
    assert refused["message"].startswith("오류 1개를 고쳐야 저장됩니다"), refused


def test_a_bad_date_is_refused_with_the_column_name(app: Any) -> None:
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    rows = _rows(table)
    rows[0]["cells"][2] = "2026-13-40"
    status, body = _call(app, "PUT", path, {"rows": rows, "version": table["version"]})
    assert status == 422 and body["error"] == "bad_date" and "시작일" in body["message"], body


def test_bulk_delete_then_one_step_undo_restores_the_rows(app: Any) -> None:
    from capa_simulation.components.equipment_data_workspace import DELETE_CONFIRM_HELP

    draft = _open(app)
    draft_id = draft["draft_id"]
    path = f"/equipment/drafts/{draft_id}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    keys = table["keys"][:2]
    reply = _ok(
        app,
        "POST",
        f"{path}/delete",
        {"keys": keys, "rows": _rows(table), "version": table["version"]},
    )
    assert reply["deleted"] == 2 and len(reply["table"]["rows"]) == len(table["rows"]) - 2
    note = _texts(reply["notices"])[-1]
    assert note.startswith("비가동 일정 2건을 편집본에서 지웠습니다. 대상: ")
    assert note.endswith(DELETE_CONFIRM_HELP)
    assert reply["changes"]["others"] == "비가동 일정 2행 바뀜 — 함께 저장됩니다"
    undone = _ok(app, "POST", f"/equipment/drafts/{draft_id}/undo", {"base": draft["base"]})
    assert undone["toast"] == "방금 지운 행을 편집본에 되살렸습니다." and undone["tableChanged"]
    # 지금 `_restore_removed` 는 kind="info" 로 알린다(FL-02 꼴 — 두 앱 장면 d26 · b13).
    assert undone["toastKind"] == "info"
    again = _ok(app, "GET", path)["table"]
    assert again["rows"] == table["rows"], "지우기 전 자리로 되돌아온다"
    assert undone["summary"]["pending"] == 0
    empty = _ok(app, "POST", f"/equipment/drafts/{draft_id}/undo", {"base": draft["base"]})
    assert empty["toast"] == "되돌릴 고침이 없습니다"


def test_nothing_chosen_deletes_nothing(app: Any) -> None:
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}/tables/downtime"
    reply = _ok(app, "POST", f"{path}/delete", {"keys": []})
    assert reply["deleted"] == 0 and reply["summary"]["pending"] == 0
    assert _texts(reply["notices"]) == [equipment_tables.NOTHING_CHOSEN]


def test_an_apply_after_a_grid_step_empties_the_grid_undo_and_says_so(app: Any) -> None:
    draft = _open(app)
    draft_id = draft["draft_id"]
    name = draft["loader"]["names"][0]
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/load", {"names": [name]})
    op = {"op": "cell", "base": draft["base"], "id": f"s:{name}", "col": "메모1", "text": "DEMO"}
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [op]})
    path = f"/equipment/drafts/{draft_id}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    rows = _rows(table)
    rows[0]["cells"][5] = "DEMO 비고"
    reply = _ok(app, "PUT", path, {"rows": rows, "version": table["version"]})
    assert _texts(reply["notices"]) == [equipment_tables.UNDO_CLEARED]
    assert reply["summary"]["undo"] == 0
    empty = _ok(app, "POST", f"/equipment/drafts/{draft_id}/undo", {"base": draft["base"]})
    assert empty["toast"] == "되돌릴 고침이 없습니다"


def _paste_text(rows: list[list[str]]) -> str:
    from capa_simulation.services.equipment_contract import DOWNTIME_COLUMNS

    return "\n".join(["\t".join(DOWNTIME_COLUMNS), *("\t".join(row) for row in rows)])


def test_the_import_preview_is_the_screen_review_and_apply_puts_it_in_the_draft(app: Any) -> None:
    from capa_simulation.api import space_editor
    from capa_simulation.components.equipment_data_workspace import build_import_review

    draft = _open(app)
    draft_id = draft["draft_id"]
    table = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    name = table["rows"][0][0]
    text = _paste_text([[name, "고장", "2026-12-24", "2026-12-26", "DEMO 고장", ""]])
    context = _ok(app, "GET", f"/equipment/drafts/{draft_id}/import")
    assert context["targets"] == ["설비 마스터", "기존 보유대수", "비가동 일정"]
    reply = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "비가동 일정", "text": text},
    )
    review = reply["review"]
    assert review["head"] == "비가동 일정 · 바뀔 행 1행"
    assert review["metrics"][:2] == [
        {"label": "신규", "value": "1건"},
        {"label": "기존 대체", "value": "0건"},
    ]
    # 같은 편집본 · 같은 원문으로 지금 화면 미리보기를 지으면 같은 바뀔 행 표다.
    session = space_editor.open_session(str(settings.EQUIPMENT_DUCKDB_PATH))
    assert session.snapshot is not None
    frames = (session.snapshot.baseline, session.snapshot.equipment, session.snapshot.downtime)
    expected = build_import_review(
        "비가동 일정",
        text,
        frames,
        floor_canvases=equipment_drafts.BOOK.get(draft_id, "").floor_canvases,
        layout_role="official",
    )
    assert review["changes"] == equipment_tables._plain_frame(expected.changes)
    assert any("넣은 뒤 편집본:" in line for line in _texts(review["notices"]))
    applied = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {"target": "비가동 일정", "text": text, "token": review["token"]},
    )
    assert applied["applied"] is True
    assert applied["message"] == (
        "붙여넣기로 1행을 편집본에 넣었습니다 — 「저장 전 변경」 에서 확인하고 리비전을 저장하세요"
    )
    assert applied["draft"]["summary"]["pending"] == 1
    after = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    assert len(after["rows"]) == len(table["rows"]) + 1
    # 통째 단계 하나 — 「한 단계 되돌리기」 가 넣기 전으로 돌린다.
    undone = _ok(app, "POST", f"/equipment/drafts/{draft_id}/undo", {"base": draft["base"]})
    assert undone["toast"] == "되돌림: 엑셀·CSV 넣기"
    assert (
        _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]["rows"]
        == (table["rows"])
    )


def test_undo_over_an_import_with_an_unchanged_downtime_table_still_undoes(app: Any) -> None:
    """지금 `_undo_lines_up` — 비가동 표 내용이 그대로(고르기만)면 통째 단계 위에도 되돌린다."""
    draft = _open(app)
    draft_id = draft["draft_id"]
    table = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    text = _paste_text([[table["rows"][0][0], "이설", "2026-12-28", "", "", ""]])
    review = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "비가동 일정", "text": text},
    )["review"]
    _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {"target": "비가동 일정", "text": text, "token": review["token"]},
    )
    current = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    undone = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/undo",
        {"base": draft["base"], "rows": _rows(current), "version": current["version"]},
    )
    assert undone["toast"] == "되돌림: 엑셀·CSV 넣기" and undone["tableChanged"] is True
    # 내용이 바뀐 적용 전 편집은 통째 단계 위에서는 되돌리기를 비운다(그 사실을 알린다).
    review = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "비가동 일정", "text": text},
    )["review"]
    _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {"target": "비가동 일정", "text": text, "token": review["token"]},
    )
    current = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    rows = _rows(current)
    rows[0]["cells"][5] = "점검"
    undone = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/undo",
        {"base": draft["base"], "rows": rows, "version": current["version"]},
    )
    assert _texts(undone["notices"]) == [equipment_tables.UNDO_CLEARED]
    assert undone["toast"] == "되돌릴 고침이 없습니다"
    kept = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    assert kept["rows"][0][5] == "점검", "적용 전 편집은 편집본에 남는다"


def _put_in(app: Any, draft_id: str, body: dict[str, Any]) -> dict[str, Any]:
    """미리보고 그 후보를 편집본에 넣는다."""
    path = f"/equipment/drafts/{draft_id}/import"
    review = _ok(app, "POST", f"{path}/preview", body)["review"]
    reply = _ok(app, "POST", f"{path}/apply", {**body, "token": review["token"]})
    assert reply["applied"] is True, reply
    return reply


def _current_csv(draft_id: str, target: str) -> dict[str, Any]:
    """편집본의 그 표를 「현재 데이터」 로 내려받아 고치지 않고 그대로 올린 본문."""
    from capa_simulation.services.equipment_csv import (
        baseline_csv_bytes,
        downtime_csv_bytes,
        equipment_csv_bytes,
    )

    frames = equipment_drafts.BOOK.get(draft_id, "").state.frames
    raw = {
        "기존 보유대수": lambda: baseline_csv_bytes(frames[0]),
        "설비 마스터": lambda: equipment_csv_bytes(frames[1]),
        "비가동 일정": lambda: downtime_csv_bytes(frames[2]),
    }[target]()
    return {"target": target, "csv": base64.b64encode(raw).decode("ascii"), "file_name": "now.csv"}


def test_the_same_import_twice_still_undoes_the_first_one(app: Any) -> None:
    """같은 글을 또 넣으면 바뀌는 값이 없어 편집본은 그대로다 — 앞 되돌리기 단계를 빈 단계로 갈아
    끼우지 않아 「한 단계 되돌리기」 가 첫 넣기를 되돌린다."""
    draft = _open(app)
    draft_id = draft["draft_id"]
    path = f"/equipment/drafts/{draft_id}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    text = _paste_text([[table["rows"][0][0], "고장", "2026-12-24", "2026-12-26", "DEMO", ""]])
    body = {"target": "비가동 일정", "text": text}
    _put_in(app, draft_id, body)

    again = _put_in(app, draft_id, body)

    assert again["message"] == equipment_tables.IMPORTED_NOTHING
    assert again["draft"]["summary"]["undo"] == 1
    assert len(_ok(app, "GET", path)["table"]["rows"]) == len(table["rows"]) + 1
    undone = _ok(app, "POST", f"/equipment/drafts/{draft_id}/undo", {"base": draft["base"]})
    assert undone["toast"] == "되돌림: 엑셀·CSV 넣기"
    assert _ok(app, "GET", path)["table"]["rows"] == table["rows"]


@pytest.mark.parametrize("target", equipment_tables.TARGETS)
def test_an_import_that_changes_nothing_leaves_no_undo_step(app: Any, target: str) -> None:
    """고치지 않고 다시 올린 「현재 데이터」 — 새 편집본에는 빈 단계가 생기지 않고, 칸을 고친 뒤면
    그 칸 고침의 단계가 그대로 남아 되돌린다."""
    draft = _open(app)
    draft_id = draft["draft_id"]

    first = _put_in(app, draft_id, _current_csv(draft_id, target))

    assert first["message"] == equipment_tables.IMPORTED_NOTHING
    assert first["draft"]["summary"]["undo"] == 0
    name = draft["loader"]["names"][0]
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/load", {"names": [name]})
    op = {"op": "cell", "base": draft["base"], "id": f"s:{name}", "col": "메모1", "text": "DEMO"}
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [op]})

    second = _put_in(app, draft_id, _current_csv(draft_id, target))

    assert second["message"] == equipment_tables.IMPORTED_NOTHING
    assert second["draft"]["summary"]["undo"] == 1 and second["draft"]["summary"]["cells"] == 1
    undone = _ok(app, "POST", f"/equipment/drafts/{draft_id}/undo", {"base": draft["base"]})
    assert "엑셀·CSV" not in undone["toast"], undone["toast"]
    assert undone["summary"]["cells"] == 0 and undone["summary"]["undo"] == 0


def test_an_import_that_only_drops_unread_cells_can_be_undone(app: Any) -> None:
    """바뀌는 줄은 없어도 못 읽은 칸에 적던 글을 버린 넣기는 되돌리기 단계를 남긴다 — 되돌리면 그
    글이 돌아온다."""
    draft = _open(app)
    draft_id = draft["draft_id"]
    name = draft["loader"]["names"][0]
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/load", {"names": [name]})
    op = {"op": "cell", "base": draft["base"], "id": f"s:{name}", "col": "반입일정", "text": "모름"}
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [op]})
    item = equipment_drafts.BOOK.get(draft_id, "")
    unread = dict(item.state.overlay)
    assert list(unread.values()) == ["모름"]

    reply = _put_in(app, draft_id, _current_csv(draft_id, "비가동 일정"))

    assert reply["message"] == equipment_tables.IMPORTED_NOTHING + (
        equipment_tables.IMPORTED_OVERLAY_TAIL.format(count=1)
    )
    assert not item.state.overlay
    undone = _ok(app, "POST", f"/equipment/drafts/{draft_id}/undo", {"base": draft["base"]})
    assert undone["toast"] == "되돌림: 엑셀·CSV 넣기"
    assert dict(item.state.overlay) == unread


def _refused(app: Any, path: str, body: dict[str, Any]) -> dict[str, Any]:
    """사용자가 고칠 거절은 200 + `refused`(넣지 않음) — 브라우저 콘솔에 요청 실패가 남지 않는다."""
    status, reply = _call(app, "POST", path, body)
    assert status == 200, reply
    data: dict[str, Any] = reply["data"]
    assert data["applied"] is False and "review" not in data, data
    refused: dict[str, Any] = data["refused"]
    return refused


def test_import_refusals_say_the_screen_words(app: Any) -> None:
    """사용자가 고칠 거절(둘 다 · 입력 없음 · 미리보기 거부 글)은 200 + `refused`, 꼴이 틀린
    요청(없는 표)은 그대로 422 — 미리보기 · 넣기 모두."""
    draft = _open(app)
    for leaf in ("preview", "apply"):
        path = f"/equipment/drafts/{draft['draft_id']}/import/{leaf}"
        csv = base64.b64encode(b"a,b\n1,2\n").decode("ascii")
        refused = _refused(app, path, {"target": "비가동 일정", "text": "x", "csv": csv})
        assert refused["message"] == equipment_tables.BOTH_INPUTS, refused
        refused = _refused(app, path, {"target": "비가동 일정", "text": "  "})
        assert refused["message"] == equipment_tables.NO_INPUT, refused
        status, body = _call(app, "POST", path, {"target": "없는 표", "text": "x"})
        assert status == 422 and body["message"] == equipment_tables.BAD_TARGET, body
        # 없는 설비명 — 지금 미리보기 거부 글(`read_downtime_clipboard`).
        text = _paste_text([["NO-SUCH-UNIT", "고장", "2026-12-24", "", "", ""]])
        refused = _refused(app, path, {"target": "비가동 일정", "text": text, "token": "x"})
        assert refused["code"] == "invalid" and "NO-SUCH-UNIT" in refused["message"], refused


def test_an_out_of_range_location_refusal_keeps_its_tildes_as_plain_text(app: Any) -> None:
    """범위 밖 동 · 층 거부(지금 `st.error` 마크다운 — 「C1\\~C5」 로 막아 물결표가 그대로 보인다)는
    알림창이 그대로 그리는 맨 글이다 — 물결표 그대로 · 역빗금 없음."""
    draft = _open(app)
    table = _ok(app, "GET", f"/equipment/drafts/{draft['draft_id']}/tables/downtime")["table"]
    unit = table["rows"][0][0]
    refused = _refused(
        app,
        f"/equipment/drafts/{draft['draft_id']}/import/preview",
        {"target": "설비 마스터", "text": f"설비명\t동\t층\n{unit}\tC9\t1F\n"},
    )
    assert "동은 C1~C5, 층은 1F~6F 범위여야 합니다" in refused["message"], refused
    assert "\\" not in refused["message"], refused


def test_a_changed_input_refreshes_the_review_instead_of_putting_the_old_one(app: Any) -> None:
    draft = _open(app)
    draft_id = draft["draft_id"]
    table = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    first = _paste_text([[table["rows"][0][0], "고장", "2026-12-24", "", "", ""]])
    second = _paste_text([[table["rows"][0][0], "공사", "2026-12-25", "", "", ""]])
    review = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "비가동 일정", "text": first},
    )["review"]
    reply = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {"target": "비가동 일정", "text": second, "token": review["token"]},
    )
    assert reply["applied"] is False
    assert _texts(reply["review"]["notices"])[-1] == equipment_tables.REVIEW_REFRESHED
    assert reply["review"]["token"] != review["token"]


def test_a_csv_upload_previews_like_the_paste(app: Any) -> None:
    from capa_simulation.services.equipment_contract import DOWNTIME_COLUMNS

    draft = _open(app)
    draft_id = draft["draft_id"]
    table = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    lines = [",".join(DOWNTIME_COLUMNS), f"{table['rows'][0][0]},고장,2026-12-24,,,"]
    payload = base64.b64encode(("\n".join(lines) + "\n").encode("utf-8-sig")).decode("ascii")
    reply = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "비가동 일정", "csv": payload, "file_name": "downtime.csv"},
    )
    assert reply["review"]["head"] == "비가동 일정 · 바뀔 행 1행"


def test_a_downtime_only_grade_imports_downtime_but_not_the_master(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    draft = _open(app)
    draft_id = draft["draft_id"]
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.EDITOR))
    context = _ok(app, "GET", f"/equipment/drafts/{draft_id}/import")
    assert context["targets"] == ["비가동 일정"]
    status, body = _call(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "설비 마스터", "text": "설비명\nX"},
    )
    assert status == 403 and body["message"] == grades.refusal_text("equipment.save"), body
    table = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    assert table["readOnly"] is None
    text = _paste_text([[table["rows"][0][0], "고장", "2026-12-24", "", "", ""]])
    review = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "비가동 일정", "text": text},
    )["review"]
    applied = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {"target": "비가동 일정", "text": text, "token": review["token"]},
    )
    assert applied["applied"] is True
    files = _ok(app, "GET", f"/equipment/files?draft={draft_id}")["menu"]
    assert [item["label"] for item in files["items"]] == [
        "비가동 일정 양식",
        f"비가동 일정 현재 데이터 · {len(table['rows']) + 1:,}행",
    ]
    status, _body = _call(app, "GET", "/equipment/templates/master")
    assert status == 403


def test_a_viewer_sees_a_locked_table_and_cannot_write(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    draft = _open(app)
    draft_id = draft["draft_id"]
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))
    table = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    assert table["readOnly"] == grades.refusal_text("equipment.downtime")
    # 열람 등급은 막대 CSV 가 없다(찾기 · 크게 보기만 — 지금 toolbar_scope 가 CSV 단추만 감춤).
    assert table["csv"] is False
    status, body = _call(
        app,
        "PUT",
        f"/equipment/drafts/{draft_id}/tables/downtime",
        {"rows": _rows(table), "version": table["version"]},
    )
    assert status == 403 and body["error"] == "grade", body
    assert body["message"] == grades.refusal_text("equipment.downtime")
    status, _body = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/tables/downtime/delete", {"keys": []}
    )
    assert status == 403
    menu = _ok(app, "GET", "/equipment/files")["menu"]
    assert menu["visible"] is False and menu["items"] == []
    assert _ok(app, "GET", f"/equipment/drafts/{draft_id}/import")["targets"] == []


def test_templates_and_current_data_are_the_screen_bytes(app: Any) -> None:
    from capa_simulation.api import space_editor
    from capa_simulation.services.equipment_csv import (
        downtime_csv_bytes,
        downtime_csv_template,
        equipment_csv_template,
    )

    response = http(app, "GET", "/api/v1/equipment/templates/downtime")
    assert response.status == 200 and response.body == downtime_csv_template()
    response = http(app, "GET", "/api/v1/equipment/templates/master")
    assert response.status == 200 and response.body == equipment_csv_template()
    data = _ok(app, "GET", "/equipment/files")
    menu = data["menu"]
    session = space_editor.open_session(str(settings.EQUIPMENT_DUCKDB_PATH))
    snapshot = session.snapshot
    assert snapshot is not None
    assert menu["caption"].endswith(" · 저장본과 같음") and menu["caption"].startswith(
        "현재 데이터 · 저장본 r"
    )
    labels = [item["label"] for item in menu["items"]]
    assert labels[:3] == ["설비 마스터 양식", "기존 보유대수 양식", "비가동 일정 양식"]
    assert labels[5] == f"비가동 일정 현재 데이터 · {len(snapshot.downtime):,}행"
    block = data["blocks"]["available_equipment_status/downtime.current_csv"]
    assert base64.b64decode(block["base64"]) == downtime_csv_bytes(snapshot.downtime)
    assert "_edited" not in block["file_name"]
    # 편집본을 고치면 그 편집본 바이트 · 「저장하지 않은 변경 포함」 · `_edited` 이름이다.
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    rows = _rows(table)
    rows[0]["cells"][5] = "DEMO 비고"
    _ok(app, "PUT", path, {"rows": rows, "version": table["version"]})
    edited = _ok(app, "GET", f"/equipment/files?draft={draft['draft_id']}")
    assert edited["menu"]["caption"].endswith(" · 저장하지 않은 변경 포함")
    assert (
        "_edited"
        in edited["blocks"]["available_equipment_status/downtime.current_csv"]["file_name"]
    )


def test_undo_of_a_unit_delete_keeps_an_unapplied_downtime_edit(app: Any) -> None:
    """지금 `defer_grid_undo` — 맨 위 표 단계(호기 지움 — 딸린 비가동도 뺌)가 비가동 일정을 바꾸면
    적용 전 편집을 먼저 넣고(줄 자리가 그대로라 되돌리기를 지킴) 되돌린다. 되살린 줄과 고친 칸이
    함께 남는다."""
    draft = _open(app)
    draft_id = draft["draft_id"]
    path = f"/equipment/drafts/{draft_id}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    first, last = table["rows"][0][0], table["rows"][-1][0]
    assert first != last
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/load", {"names": [last]})
    op = {"op": "delete", "base": draft["base"], "ids": [f"s:{last}"]}
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [op]})
    current = _ok(app, "GET", path)["table"]
    assert last not in {row[0] for row in current["rows"]}
    rows = _rows(current)
    rows[0]["cells"][4] = "점검"
    undone = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/undo",
        {"base": draft["base"], "rows": rows, "version": current["version"]},
    )
    assert str(undone["toast"]).startswith("되돌림:") and undone["tableChanged"] is True
    after = _ok(app, "GET", path)["table"]
    assert last in {row[0] for row in after["rows"]}
    assert after["rows"][0][4] == "점검" and after["rows"][0][0] == first


def test_master_ops_below_the_grade_are_refused_with_one_audit_line_each(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D4 — 설비 마스터 표 op 를 등급 밖(열람 · 실무자)에서 보내면 403 에 지금 화면 글(설비 저장
    등급 `equipment.save` 의 `refusal_text`)을 싣고 감사 한 줄(authz_fail_grade)을 남긴다(지금
    `_within_grade` → `refuse_out_of_grade` — `grades.require`). 「한 단계 되돌리기」(undo)만 보낸
    것은 버리지 않아 거절도 감사 줄도 없다(지금 `_within_grade` 는 undo 를 받는다)."""
    from capa_simulation.audit import recorder

    draft = _open(app)
    draft_id = draft["draft_id"]
    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **kw: events.append(ev))
    for grade in (grades.VIEWER, grades.EDITOR):
        monkeypatch.setattr(grades, "caller", lambda grade=grade: grades.Caller(grade))
        cell = [{"op": "cell", "base": draft["base"], "id": "s:없음", "col": "비고", "text": "A"}]
        status, body = _call(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": cell})
        assert status == 403 and body["error"] == "grade", body
        assert body["message"] == grades.refusal_text("equipment.save")
        undo = [{"op": "undo", "base": draft["base"]}]
        status, body = _call(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": undo})
        assert status == 200, body
    assert events == ["authz_fail_grade"] * 2


def test_a_downtime_grade_undoes_its_own_downtime_import(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D4 — 실무자가 비가동 일정 「엑셀·CSV 넣기」 로 남긴 되돌리기 단계를 그 실무자가 「한 단계
    되돌리기」(/undo) · Ctrl+Z(/ops undo) 로 되돌린다 — 거절 · 감사 줄 없이(지금 `_within_grade` 는
    undo 를 받고 `_undo_step` 에는 등급 판정이 없다)."""
    from capa_simulation.audit import recorder

    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **kw: events.append(ev))
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.EDITOR))
    for route in ("undo", "ops"):
        draft = _open(app)
        draft_id = draft["draft_id"]
        table = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
        text = _paste_text([[table["rows"][0][0], "고장", "2026-12-24", "", "", ""]])
        review = _ok(
            app,
            "POST",
            f"/equipment/drafts/{draft_id}/import/preview",
            {"target": "비가동 일정", "text": text},
        )["review"]
        applied = _ok(
            app,
            "POST",
            f"/equipment/drafts/{draft_id}/import/apply",
            {"target": "비가동 일정", "text": text, "token": review["token"]},
        )
        assert applied["applied"] is True
        summary = _ok(app, "GET", f"/equipment/drafts/{draft_id}")["summary"]
        assert summary["undo"] == 1 and summary["pending"] == 1, summary
        if route == "undo":
            reply = _ok(app, "POST", f"/equipment/drafts/{draft_id}/undo", {})
        else:
            undo = [{"op": "undo", "base": draft["base"]}]
            reply = _ok(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": undo})
        assert reply["summary"]["undo"] == 0 and reply["summary"]["pending"] == 0, reply["summary"]
        _ok(app, "POST", f"/equipment/drafts/{draft_id}/discard")
    assert "authz_fail_grade" not in events


def test_an_apply_from_a_table_read_before_a_master_rename_is_refused_and_says_reload(
    app: Any,
) -> None:
    """D2 — 설비 마스터 표에서 호기 이름을 바꾸면 딸린 비가동 행도 바뀐다. op 답이 그 사실
    (`tableChanged`)을 싣고, 이름 바꿈 앞에 읽은 표(옛 판)로 「편집본에 적용」 하면 옛 줄로 갈아
    끼우지 않고 409 로 거절한다 — 이름 바꿈의 딸린 변경 · 되돌리기 단계가 남는다. 판을 싣지 않은
    적용도 쓰지 않는다."""
    draft = _open(app)
    draft_id = draft["draft_id"]
    path = f"/equipment/drafts/{draft_id}/tables/downtime"
    before = _ok(app, "GET", path)["table"]
    name = before["rows"][0][0]
    loaded = _ok(app, "POST", f"/equipment/drafts/{draft_id}/load", {"names": [name]})
    row_id = loaded["grid"]["rows"][0]["id"]
    op = {"op": "cell", "base": draft["base"], "id": row_id, "col": "설비명", "text": name + "-R"}
    reply = _ok(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [op]})
    assert reply["tableChanged"] is True
    renamed = _ok(app, "GET", path)["table"]
    assert renamed["version"] != before["version"]
    count = sum(1 for row in renamed["rows"] if row[0] == name + "-R")
    assert count >= 1 and all(row[0] != name for row in renamed["rows"])
    stale = _rows(before)
    stale[-1]["cells"][5] = "늦게 보낸 표"
    status, body = _call(app, "PUT", path, {"rows": stale, "version": before["version"]})
    assert status == 409 and body["error"] == "stale_table", body
    assert body["message"] == equipment_tables.STALE_TABLE
    status, body = _call(app, "PUT", path, {"rows": stale})
    assert status == 409 and body["error"] == "seen_missing", body
    kept = _ok(app, "GET", path)["table"]
    assert kept["rows"] == renamed["rows"]
    summary = _ok(app, "GET", f"/equipment/drafts/{draft_id}")["summary"]
    assert summary["undo"] == 1 and summary["errors"] == 0
    # 다시 읽은 표(새 판)로는 적용된다. 표를 바꾸지 않는 op 는 표를 다시 읽게 하지 않는다.
    fresh = _rows(renamed)
    fresh[-1]["cells"][5] = "다시 읽고 고침"
    applied = _ok(app, "PUT", path, {"rows": fresh, "version": renamed["version"]})
    assert applied["changed"] is True
    memo = {"op": "cell", "base": draft["base"], "id": row_id, "col": "메모1", "text": "DEMO"}
    quiet = _ok(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [{**memo}]})
    assert quiet["tableChanged"] is False


def test_a_draft_follows_the_business_today_of_each_request(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D5 — 설비 마스터 편집본은 연 날의 「오늘」 을 쥐지 않는다. 날이 바뀐 뒤 다시 열기 · 모두
    버리기 · 칸 op 는 그 요청의 업무 오늘(`app.business_today`)로 표 조건 · 칸 결과(실적 > 오늘 등)
    · 저장 앞 막는 수를 다시 본다(지금 앱은 회차마다 오늘을 다시 읽는다 — R3 ㄷ)."""
    from datetime import date as day

    from capa_simulation.api import app as api_app

    monkeypatch.setattr(api_app, "_wall_today", lambda: day(2026, 11, 2))
    draft = _open(app)
    item = equipment_drafts.BOOK.get(draft["draft_id"], "")
    assert item.today == day(2026, 11, 2) and item.context.today == day(2026, 11, 2)
    monkeypatch.setattr(api_app, "_wall_today", lambda: day(2026, 11, 3))
    again = _open(app)
    assert again["draft_id"] == draft["draft_id"]
    assert item.today == day(2026, 11, 3) and item.context.today == day(2026, 11, 3)
    monkeypatch.setattr(api_app, "_wall_today", lambda: day(2026, 11, 4))
    _ok(app, "POST", f"/equipment/drafts/{draft['draft_id']}/discard")
    assert item.today == day(2026, 11, 4) and item.context.today == day(2026, 11, 4)
    monkeypatch.setattr(api_app, "_wall_today", lambda: day(2026, 11, 5))
    name = draft["loader"]["names"][0]
    op = {"op": "cell", "base": draft["base"], "id": f"s:{name}", "col": "메모1", "text": "DEMO"}
    _ok(app, "POST", f"/equipment/drafts/{draft['draft_id']}/ops", {"ops": [op]})
    assert item.today == day(2026, 11, 5) and item.context.today == day(2026, 11, 5)


def test_a_repeated_save_with_the_same_key_gets_the_first_answer_and_writes_once(
    app: Any,
) -> None:
    """D6 — 설비 저장을 같은 `Idempotency-Key` 로 두 번 보내면 둘째는 쓰지 않고 첫 답(저장함)을
    받는다(지금 `stage_own_save_carry` — 둘째 누름은 첫 저장 결과를 잇는다). 열쇠 없는 요청 ·
    다른 열쇠는 그대로 처리한다(첫 저장이 편집본을 닫아 404)."""
    from capa_simulation.api import write_gate

    write_gate.ASYNC_BOOK.clear()
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}/tables/downtime"
    table = _ok(app, "GET", path)["table"]
    rows = _rows(table)
    rows[0]["cells"][4] = "DEMO 두 번 누름"
    _ok(app, "PUT", path, {"rows": rows, "version": table["version"]})

    def schedule_revisions() -> int:
        repository = DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH)
        scenarios = repository.load_scenario_catalog().scenarios
        return sum(
            len(repository.list_schedule_revisions(item.equipment_scenario_id))
            for item in scenarios
        )

    before = schedule_revisions()

    def save(key: str | None) -> tuple[int, dict[str, Any]]:
        headers = {"content-type": "application/json", "x-capa-tab": "tabA"}
        if key:
            headers["idempotency-key"] = key
        target = f"/api/v1/equipment/drafts/{draft['draft_id']}/save"
        response = http(app, "POST", target, headers=headers, body=b'{"note": "DEMO"}')
        return response.status, json.loads(response.body)

    first = save("k-save-000000000001")
    assert first[0] == 200 and first[1]["data"]["saved"] is True, first
    again = save("k-save-000000000001")
    assert again == first
    assert schedule_revisions() == before + 1
    status, _body = save("k-save-000000000002")
    assert status == 404
    status, _body = save(None)
    assert status == 404
    write_gate.ASYNC_BOOK.clear()


def test_a_guard_keeps_the_allowed_change_and_tells_the_refusal_once(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """지금 `_grade_kept` — 화면 등급 밖 표의 변경만 걷고 등급 안 변경은 남기며 거절 알림을 한 번
    낸다(여러 표에 걸친 후보 — 지금 화면 길에서는 서지 않는 갈래). 걷고 남은 변경이 없으면 403."""
    from capa_simulation.auth import grades

    opened = _open(app)
    item = equipment_drafts.BOOK.get(str(opened["draft_id"]), "")
    monkeypatch.setattr(equipment_tables, "_allowed", lambda action: action == "equipment.downtime")
    with item.lock:
        current = item.state.frames
        baseline = current[0].copy()
        baseline["기존보유대수"] = baseline["기존보유대수"] + 5
        downtime = current[2].iloc[1:].reset_index(drop=True)
        guarded, notices = equipment_tables._guard_frames(item, (baseline, current[1], downtime))
        assert guarded[0] is current[0], "등급 밖(기존 보유대수) 변경은 걷는다"
        assert guarded[2] is downtime, "등급 안(비가동 일정) 변경은 남긴다"
        assert [note["level"] for note in notices] == ["error"]
        assert notices[0]["full"] == grades.refusal_text("equipment.save")
        with pytest.raises(equipment_tables.TableError) as refused:
            equipment_tables._guard_frames(item, (baseline, current[1], current[2]))
    assert refused.value.status == 403


def test_a_unit_put_on_an_inactive_floor_is_warned_with_its_name_as_typed(app: Any) -> None:
    """지금 `_render_notices` 의 비활성 층 경고(막지 않음) — 머리 재료 `marks.inactive` 가 싣는다.
    지금 화면은 이름 · 사유를 마크다운 막음으로 끼워 「DA*31*R」 이 쓴 그대로 보이므로 새 글은 맨
    글이다(역빗금 없음). 저장본 그대로인 호기는 세지 않는다. 남의 저장으로 다시 세운 버림 알림의
    빠진 호기 이름도 맨 글이다(`space_draft` 가 `plain_text(discarded_notice(…))` 로 싣는다)."""
    from test_web_equipment_role import _tsv

    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.components.equipment_data_workspace import discarded_notice
    from capa_simulation.persistence.equipment_cache import clear_floor_state_cache
    from capa_simulation.services.layout_overlay import ReappliedLayout

    repository = DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH)
    states = repository.load_floor_states()
    repository.save_floor_states(
        {**dict(states.inactive), ("C5", "6F"): "NOT_LINE"},
        expected_version=states.version,
        source="test",
    )
    clear_floor_state_cache()
    draft = _open(app)
    assert draft["marks"]["inactive"] == [], draft["marks"]

    saved = _snapshot_master().iloc[[0]]
    row = saved.assign(설비명="DA*31*R", 동="C5", 층="6F", X좌표=None, Y좌표=None)
    path = f"/equipment/drafts/{draft['draft_id']}/import"
    review = _ok(app, "POST", f"{path}/preview", {"target": "설비 마스터", "text": _tsv(row)})
    applied = _ok(
        app,
        "POST",
        f"{path}/apply",
        {"target": "설비 마스터", "text": _tsv(row), "token": review["review"]["token"]},
    )
    (warning,) = applied["draft"]["marks"]["inactive"]
    assert warning.startswith("비활성 층으로 옮긴 호기 1대"), warning
    assert warning.endswith(": DA*31*R") and "\\" not in warning, warning
    assert "C5 6F" in warning, warning

    notice = plain_text(
        discarded_notice(
            "공통 r3",
            overlay_dropped=0,
            reapplied=ReappliedLayout(equipment=pd.DataFrame(), reapplied=1, dropped=("DA*31*R",)),
        )
    )
    assert "빠진 호기 1대(DA*31*R)의 편집은 뺐습니다" in notice, notice


def _snapshot_master() -> pd.DataFrame:
    from capa_simulation.api import space_editor

    clear_equipment_repository()
    session = space_editor.open_session(str(settings.EQUIPMENT_DUCKDB_PATH))
    assert session.snapshot is not None
    return session.snapshot.equipment


def test_a_csv_review_replaces_and_a_future_open_downtime_sets_the_history_period(
    app: Any,
) -> None:
    """지금 test_equipment_data_workspace::test_csv_review_and_future_open_downtime_history — 설비
    마스터 CSV(그 호기 한 줄)의 미리보기는 그 줄을 「대체」 로 싣고, 열린(종료일 없는) 앞날 비가동만
    있는 저장본의 「저장 이력」 비가동 일정 기간 기본값은 그 시작일에서 선다(지금 `_render_history`
    와 같은 셈 — 시작 = 그 시작일, 끝 ≥ 시작)."""
    from datetime import timedelta

    from capa_simulation.api import equipment_units
    from capa_simulation.services.equipment_contract import (
        DOWNTIME_COLUMNS,
        EQUIPMENT_COLUMNS,
        empty_equipment_baseline,
    )
    from capa_simulation.services.equipment_validation import (
        prepare_downtime_schedule,
        prepare_equipment_master,
    )

    master = prepare_equipment_master(
        pd.DataFrame(
            {
                "설비명": ["EQ-FUTURE"],
                "공정소분류": ["Die Attach"],
                "보관유무": ["N"],
                "기존설비여부": ["Y"],
                "레이아웃표시": ["N"],
            }
        ).reindex(columns=EQUIPMENT_COLUMNS)
    )
    future = date.today() + timedelta(days=60)
    downtime = prepare_downtime_schedule(
        pd.DataFrame(
            {"설비명": ["EQ-FUTURE"], "비가동유형": ["고장"], "시작일": [future], "종료일": [None]}
        ).reindex(columns=DOWNTIME_COLUMNS),
        equipment=master,
    )
    DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).save_snapshot(
        empty_equipment_baseline(), master, downtime
    )
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    equipment_tables.clear()
    routes = [*equipment_drafts.ROUTES, *equipment_tables.ROUTES, *equipment_units.ROUTES]
    host = Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    draft = _open(host)
    csv = base64.b64encode(master.to_csv(index=False).encode("utf-8-sig")).decode("ascii")
    review = _ok(
        host,
        "POST",
        f"/equipment/drafts/{draft['draft_id']}/import/preview",
        {"target": "설비 마스터", "text": "", "csv": csv, "file_name": "equipment_master.csv"},
    )["review"]
    at = review["changes"]["columns"].index("Import구분")
    assert [row[at] for row in review["changes"]["rows"]] == ["대체"], review["changes"]

    choices = _ok(host, "GET", "/equipment/revisions")["choices"]
    period = _ok(host, "GET", f"/equipment/revisions/{choices[0][0]}")["period"]
    start, end = (date.fromisoformat(day) for day in period["default"])
    assert start == future and end >= start, period
    assert (period["start"], period["end"]) == tuple(period["default"])


def test_a_paste_that_only_repeats_the_template_process_name_is_still_the_user_s_row(
    app: Any,
) -> None:
    """지금 test_e2e_equipment_import 의 같은 이름 시험 — 기존 보유대수 붙여넣기의 공정명만 양식
    예시(`SAMPLE_BASELINE_PROCESS`)와 같고 분류 · 대수 · 비고가 다르면 예시 행으로 막지 않는다 —
    「저장하기 전에 고칠 것」 에 예시 행 줄이 없고 「리비전 저장」 이 새 공통 대장 리비전을 쓴다."""
    from capa_simulation.services.equipment_contract import BASELINE_COLUMNS
    from capa_simulation.services.equipment_csv import (
        SAMPLE_BASELINE_COUNT,
        SAMPLE_BASELINE_PROCESS,
    )

    repository = DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH)
    before = repository.list_revisions(limit=1)[0].revision_no
    draft = _open(app)
    path = f"/equipment/drafts/{draft['draft_id']}"
    row = "\t".join([SAMPLE_BASELINE_PROCESS, "임대", str(SAMPLE_BASELINE_COUNT), "실제 집계"])
    text = "\t".join(BASELINE_COLUMNS) + "\n" + row
    review = _ok(app, "POST", f"{path}/import/preview", {"target": "기존 보유대수", "text": text})
    applied = _ok(
        app,
        "POST",
        f"{path}/import/apply",
        {"target": "기존 보유대수", "text": text, "token": review["review"]["token"]},
    )
    assert applied["applied"] is True, applied
    errors = [str(item[3]) for item in applied["draft"]["changes"]["errors"]]
    assert not any("예시 행" in line for line in errors), errors
    saved = _ok(app, "POST", f"{path}/save", {"note": ""})
    assert saved["saved"] is True, saved
    after = repository.list_revisions(limit=1)[0]
    assert after.revision_no == before + 1
    assert f"공통 대장 r{after.revision_no}" in saved["message"], saved["message"]
    rows = repository.load_snapshot(after.revision_id).baseline
    mine = rows.loc[rows["공정"].eq(SAMPLE_BASELINE_PROCESS), ["분류", "비고"]]
    assert mine.values.tolist() == [["임대", "실제 집계"]], mine
