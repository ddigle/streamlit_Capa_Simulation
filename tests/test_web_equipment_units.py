# Purpose: 설비 마스터 오른쪽 칸(호기 상세·새 호기·저장 이력)과 기존 보유대수 편집표 창구를 지킨다.

"""새 서버 `api.equipment_units` — 지금 화면이 부르는 같은 서비스 함수를 같은 편집본 위에서 부른
값과 견주고, 쓰기(새 호기 · 기존 보유대수)는 저장한 뒤 지금 앱이 여는 같은 입구(`open_session`)로
다시 읽어 같은 값인지 본다. DB 는 합성 데모 fleet(`equipment_samples` — 오늘 기준)을 저장본으로
세운 사본.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import pytest
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount
from test_web_available_equipment import _call, app  # noqa: F401 — 픽스처를 이 모듈에 들인다

from capa_simulation import settings
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository


@pytest.fixture
def units_app(app: Any) -> Any:  # noqa: F811
    from datetime import date

    from capa_simulation.api import equipment_drafts, equipment_units
    from capa_simulation.services.equipment_samples import (
        sample_downtime_schedule,
        sample_equipment_baseline,
        sample_equipment_master,
    )

    # 기존 보유대수 예시 행(손대지 않은 합성 행)은 저장 벽이 막는다 — 값을 바꾼 저장본으로 세운다.
    baseline = sample_equipment_baseline()
    baseline["기존보유대수"] = baseline["기존보유대수"] + 1
    DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).save_snapshot(
        baseline,
        sample_equipment_master(anchor_date=date.today()),
        sample_downtime_schedule(anchor_date=date.today()),
    )
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    routes = [*equipment_drafts.ROUTES, *equipment_units.ROUTES]
    yield Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    equipment_drafts.BOOK.clear()


def _open(served: Any) -> dict[str, Any]:
    status, body = _call(served, "POST", "/equipment/drafts")
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def _item(draft_id: str) -> Any:
    from capa_simulation.api import equipment_drafts, grid_drafts

    user, _tab = grid_drafts._who()
    return equipment_drafts.BOOK.get(draft_id, user)


def _ops(served: Any, opened: dict[str, Any], ops: list[dict[str, Any]]) -> dict[str, Any]:
    stamped = [{**op, "base": opened["base"]} for op in ops]
    status, body = _call(
        served, "POST", f"/equipment/drafts/{opened['draft_id']}/ops", {"ops": stamped}
    )
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def _reread() -> Any:
    from capa_simulation.api import space_editor

    clear_equipment_repository()
    session = space_editor.open_session(str(settings.EQUIPMENT_DUCKDB_PATH))
    assert session.snapshot is not None
    return session.snapshot


def test_the_detail_is_what_the_screen_gives_its_detail_mount(units_app: Any) -> None:
    from capa_simulation.services.equipment_grid import detail_data

    opened = _open(units_app)
    name = opened["loader"]["names"][0]
    _call(units_app, "POST", f"/equipment/drafts/{opened['draft_id']}/load", {"names": [name]})
    status, body = _call(
        units_app, "GET", f"/equipment/drafts/{opened['draft_id']}/units/{quote('s:' + name)}"
    )
    assert status == 200, body
    data = body["data"]
    expected = detail_data(_item(opened["draft_id"]).view, f"s:{name}")
    assert {key: value for key, value in data.items() if key not in ("readOnly", "rev")} == expected
    from capa_simulation.services.equipment_grid import NAME_INDEX

    assert data["unit"]["values"][NAME_INDEX] == name and data["readOnly"] is None
    # 없는 id 는 빈 상세(지금 「고른 호기가 없습니다」).
    _status, gone = _call(
        units_app, "GET", f"/equipment/drafts/{opened['draft_id']}/units/{quote('s:없는')}"
    )
    assert gone["data"]["unit"] is None


def _draft(opened: dict[str, Any], **cells: str) -> list[str]:
    from capa_simulation.services.equipment_grid import COLUMN_INDEX, blank_draft

    values = blank_draft()
    for column, text in cells.items():
        values[COLUMN_INDEX[column]] = text
    return values


def test_the_new_unit_check_blocks_a_blank_name_and_add_keeps_process_and_floor(
    units_app: Any,
) -> None:
    opened = _open(units_app)
    draft_id = opened["draft_id"]
    status, body = _call(units_app, "POST", f"/equipment/drafts/{draft_id}/new-unit/check", {})
    assert status == 200, body
    blank = body["data"]
    assert blank["panel"] == "new" and blank["blocked"] is True
    assert blank["draft"]["values"][blank["required"][2]] == "N", "Y/N 기본값"
    process = opened["loader"]["processes"][0][0]
    values = _draft(opened, 설비명="DEMO-NEW-01", 공정소분류=process, 동="C1", 층="1F")
    status, body = _call(
        units_app,
        "POST",
        f"/equipment/drafts/{draft_id}/new-unit/check",
        {"seq": 1, "values": values},
    )
    assert status == 200 and body["data"]["blocked"] is False, body
    reply = _ops(units_app, opened, [{"op": "add", "draftSeq": 1, "draft": values}])
    assert reply["added"] == [["n:DEMO-NEW-01", "DEMO-NEW-01"]]
    assert reply["toast"].startswith("DEMO-NEW-01을 표 맨 위에 넣었습니다")
    assert reply["order"][0] == "n:DEMO-NEW-01" and reply["summary"]["new"] == 1
    kept = reply["keptDraft"]
    assert kept["seq"] == 2 and reply["draftSeq"] == 2
    assert process in kept["values"] and "DEMO-NEW-01" not in kept["values"]
    # 같은 초안 번호의 둘째 「호기 추가」 는 말없이 버린다(이름 겹침 거절로 첫 결과를 덮지 않게).
    again = _ops(units_app, opened, [{"op": "add", "draftSeq": 1, "draft": values}])
    assert again["added"] == [] and again["refused"] == 0 and again["toast"] is None
    # 막힌 「호기 추가」 는 「새 호기」 칸 머리 글(toastAt) — 설비명 칸을 말한다.
    blocked = _ops(units_app, opened, [{"op": "add", "draftSeq": 2, "draft": _draft(opened)}])
    assert blocked["toastAt"] == "new"
    assert blocked["toast"].startswith("아직 추가할 수 없습니다 — 설비명")
    # 상세에서 지운 저장 전 새 호기는 바로 빠진다.
    removed = _ops(units_app, opened, [{"op": "delete", "ids": ["n:DEMO-NEW-01"]}])
    assert removed["toast"] == "새 호기 1대 뺌" and removed["summary"]["new"] == 0
    undone = _ops(units_app, opened, [{"op": "undo"}])
    assert undone["summary"]["new"] == 1


def test_copy_takes_info_and_place_and_tells_a_miss(units_app: Any) -> None:
    from capa_simulation.services.equipment_grid import COLUMN_INDEX

    opened = _open(units_app)
    draft_id = opened["draft_id"]
    name = opened["loader"]["names"][0]
    status, body = _call(
        units_app, "POST", f"/equipment/drafts/{draft_id}/new-unit/copy", {"id": f"s:{name}"}
    )
    assert status == 200 and body["data"]["found"] is True, body
    copied = body["data"]
    assert copied["result"].startswith(f"{name} 의 호기 정보·위치를 가져왔습니다")
    values = copied["draft"]["values"]
    assert values[COLUMN_INDEX["설비명"]] == "" and values[COLUMN_INDEX["공정소분류"]]
    typed = _draft(opened, 설비명="EQ-30")
    status, body = _call(
        units_app,
        "POST",
        f"/equipment/drafts/{draft_id}/new-unit/copy",
        {"query": "없는", "draft": {"seq": 3, "values": typed}},
    )
    missed = body["data"]
    assert missed["found"] is False and missed["toast"] == "「없는」 설비명을 찾지 못했습니다"
    assert (
        missed["draft"]["values"][COLUMN_INDEX["설비명"]] == "EQ-30" and missed["target"] == "new"
    )
    _status, body = _call(
        units_app, "POST", f"/equipment/drafts/{draft_id}/new-unit/copy", {"id": "s:사라진"}
    )
    assert body["data"]["toast"] == "그 호기를 찾지 못했습니다"


def test_a_new_unit_saves_and_the_current_app_reads_it_back(units_app: Any) -> None:
    opened = _open(units_app)
    process = opened["loader"]["processes"][0][0]
    values = _draft(opened, 설비명="DEMO-NEW-02", 공정소분류=process)
    _ops(units_app, opened, [{"op": "add", "draftSeq": 1, "draft": values}])
    status, body = _call(
        units_app,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/save",
        {"note": "DEMO 새 호기", "saved_by": "DEMO"},
    )
    assert status == 200 and body["data"]["saved"] is True, body
    master = _reread().equipment.set_index("설비명")
    assert master.loc["DEMO-NEW-02", "공정소분류"] == process
    # 저장 뒤 다시 연 편집본에 새 호기가 저장본 id 로 남는다.
    assert "s:DEMO-NEW-02" in {row["id"] for row in body["data"]["draft"]["grid"]["rows"]}


def test_save_with_nothing_changed_says_so_without_writing(units_app: Any) -> None:
    opened = _open(units_app)
    status, body = _call(units_app, "POST", f"/equipment/drafts/{opened['draft_id']}/save", {})
    assert status == 200, body
    assert body["data"] == {"saved": False, "kind": "info", "message": "고친 것이 없습니다"}


def test_the_baseline_editor_applies_counts_and_saves(units_app: Any) -> None:
    opened = _open(units_app)
    draft_id = opened["draft_id"]
    status, body = _call(units_app, "GET", f"/equipment/drafts/{draft_id}/tables/baseline")
    assert status == 200, body
    table = body["data"]
    assert table["columns"] == ["공정", "분류", "기존보유대수", "비고"] and table["examples"] == 0
    rows = [list(row) for row in table["rows"]]
    # 그대로 적용 — 판이 오르지 않고 알리지 않는다(지금 `_remember_edits` 는 말없이 넣는다).
    _status, body = _call(
        units_app, "PUT", f"/equipment/drafts/{draft_id}/tables/baseline", {"rows": rows}
    )
    assert body["data"]["results"] == [], body
    assert body["data"]["summary"]["pending"] == 0
    rows[0][2] = float(rows[0][2]) + 2
    rows.append(["", "", None, ""])  # 필수 칸을 비운 새 줄은 버린다
    _status, body = _call(
        units_app, "PUT", f"/equipment/drafts/{draft_id}/tables/baseline", {"rows": rows}
    )
    applied = body["data"]
    # 넣었다는 알림 없이 — 버린 새 줄 알림(AE2)만.
    assert [item["kind"] for item in applied["results"]] == ["warning"]
    assert applied["summary"]["pending"] == 1 and applied["summary"]["total"] == 0
    assert applied["changes"]["others"].startswith("기존 보유대수 1행")
    status, body = _call(units_app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": "DEMO"})
    assert status == 200 and body["data"]["saved"] is True, body
    baseline = _reread().baseline
    first = baseline.loc[(baseline["공정"] == rows[0][0]) & (baseline["분류"] == rows[0][1])]
    assert float(first["기존보유대수"].iloc[0]) == rows[0][2]


def test_a_baseline_apply_clears_the_grid_undo_and_says_so(units_app: Any) -> None:
    opened = _open(units_app)
    draft_id = opened["draft_id"]
    name = opened["loader"]["names"][0]
    _call(units_app, "POST", f"/equipment/drafts/{draft_id}/load", {"names": [name]})
    _ops(
        units_app, opened, [{"op": "cell", "id": f"s:{name}", "col": "시나리오 메모", "text": "A"}]
    )
    _status, body = _call(units_app, "GET", f"/equipment/drafts/{draft_id}/tables/baseline")
    rows = [list(row) for row in body["data"]["rows"]]
    rows[0][3] = "DEMO 비고"
    _status, body = _call(
        units_app, "PUT", f"/equipment/drafts/{draft_id}/tables/baseline", {"rows": rows}
    )
    texts = [item["text"] for item in body["data"]["results"]]
    assert texts[-1].startswith("표 밖에서 편집본을 바꿔")
    assert body["data"]["summary"]["undo"] == 0 and body["data"]["summary"]["cells"] == 1


def test_the_example_rows_are_flagged_and_dropped_in_one_press(app: Any) -> None:  # noqa: F811
    """손대지 않은 합성 예시 행(기본 fleet 저장본) — 표 위 경고 · 고칠 것 줄 · 한 번에 지우기."""
    from capa_simulation.api import equipment_drafts, equipment_units

    equipment_drafts.BOOK.clear()
    routes = [*equipment_drafts.ROUTES, *equipment_units.ROUTES]
    served = Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    opened = _open(served)
    draft_id = opened["draft_id"]
    _status, body = _call(served, "GET", f"/equipment/drafts/{draft_id}/tables/baseline")
    count = body["data"]["examples"]
    assert count > 0 and body["data"]["examplesWarning"].startswith(
        f"기존 보유대수에 손대지 않은 예시 행 {count:,}건"
    )
    assert any("예시 행" in str(item) for item in opened["changes"]["errors"])
    _status, body = _call(served, "POST", f"/equipment/drafts/{draft_id}/tables/baseline/examples")
    assert body["data"]["results"][0]["text"].startswith(
        f"예시 행 {count:,}건을 편집본에서 뺐습니다"
    )
    assert body["data"]["baseline"]["examples"] == 0
    # 둘째 누름은 아무것도 하지 않는다.
    _status, body = _call(served, "POST", f"/equipment/drafts/{draft_id}/tables/baseline/examples")
    assert body["data"]["results"] == []
    equipment_drafts.BOOK.clear()


def test_the_history_lists_revisions_and_shows_a_revision_as_it_was(units_app: Any) -> None:
    opened = _open(units_app)
    name = opened["loader"]["names"][0]
    _call(units_app, "POST", f"/equipment/drafts/{opened['draft_id']}/load", {"names": [name]})
    _ops(
        units_app, opened, [{"op": "cell", "id": f"s:{name}", "col": "시나리오 메모", "text": "H"}]
    )
    _call(units_app, "POST", f"/equipment/drafts/{opened['draft_id']}/save", {"note": "DEMO 이력"})
    status, body = _call(units_app, "GET", "/equipment/revisions")
    assert status == 200, body
    data = body["data"]
    revisions = data["blocks"]["available_equipment_status/history.revisions"]
    assert [column["name"] for column in revisions["columns"]][:3] == [
        "리비전",
        "리비전명",
        "저장시각",
    ]
    assert revisions["rows"][0][0]["text"] == data["choices"][0][1].split(" · ")[0]
    assert any(row[-1]["text"] == "DEMO 이력" for row in revisions["rows"])
    assert data["commonLabel"].startswith("공통 대장 저장 이력")
    chosen = data["choices"][0][0]
    status, body = _call(units_app, "GET", f"/equipment/revisions/{chosen}")
    assert status == 200, body
    shown = body["data"]
    assert [item["label"] for item in shown["tables"]] == [
        "기존 보유대수",
        "설비 마스터",
        "비가동 일정",
    ]
    process = shown["options"]["공정소분류"][0]
    status, body = _call(
        units_app, "GET", f"/equipment/revisions/{chosen}?process={quote(process)}"
    )
    narrowed = body["data"]["tables"][1]["table"]["rows"]
    assert narrowed and len(narrowed) < len(shown["tables"][1]["table"]["rows"])
    _status, body = _call(
        units_app, "GET", f"/equipment/revisions/{chosen}?start=2030-01-02&end=2030-01-01"
    )
    assert body["data"]["error"] == "조회 시작일이 종료일보다 늦습니다. 기간을 다시 선택하세요."


def test_a_viewer_cannot_copy_or_apply_the_baseline(
    units_app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.auth import grades

    opened = _open(units_app)
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))
    status, body = _call(
        units_app, "POST", f"/equipment/drafts/{opened['draft_id']}/new-unit/copy", {"query": "x"}
    )
    assert status == 403 and body["message"] == grades.refusal_text("equipment.save"), body
    status, body = _call(
        units_app, "PUT", f"/equipment/drafts/{opened['draft_id']}/tables/baseline", {"rows": []}
    )
    assert status == 403, body
    _status, body = _call(
        units_app, "GET", f"/equipment/drafts/{opened['draft_id']}/tables/baseline"
    )
    assert body["data"]["readOnly"] == grades.refusal_text("equipment.save")
    # 기존 보유대수 막대 CSV 는 설비 내려받기 등급부터(지금 toolbar_scope("equipment.export")).
    assert body["data"]["csv"] is False
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.MANAGER))
    _status, body = _call(
        units_app, "GET", f"/equipment/drafts/{opened['draft_id']}/tables/baseline"
    )
    assert body["data"]["csv"] is True


def test_a_practitioner_sees_the_save_section_but_not_the_master_edits(
    units_app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """실무자(비가동 일정만 고침) — 설비 마스터 표 · 새 호기는 잠기고(op 403), 저장 구획은 선다
    (지금 hidden_sides — 「저장 전 변경」 은 비가동 일정이라도 고치는 등급)."""
    from capa_simulation.auth import grades

    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.EDITOR))
    opened = _open(units_app)
    assert opened["editable"] is False and opened["downtimeEditable"] is True
    # 표의 잠금 갈래 grade 까닭(칸 풍선 · 설비명 칸 붙여넣기 한 줄) — 지금 read_only_data 의
    # lockReasons.grade.
    assert opened["grid"]["lockReasons"]["grade"] == grades.refusal_text("equipment.save")
    name = opened["loader"]["names"][0]
    status, body = _call(
        units_app,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/ops",
        {"ops": [{"op": "cell", "base": opened["base"], "id": f"s:{name}", "col": "담당자"}]},
    )
    assert status == 403, body
    _status, body = _call(
        units_app, "GET", f"/equipment/drafts/{opened['draft_id']}/units/{quote('s:' + name)}"
    )
    assert body["data"]["readOnly"] == grades.refusal_text("equipment.save")


def test_an_unchanged_baseline_with_a_blank_note_does_not_bump_the_draft(units_app: Any) -> None:
    """비고가 빈 줄을 그대로 다시 적용해도(저장본에서 읽은 빈 값 ↔ 받은 빈 글) 편집본 판이
    그대로다."""
    from datetime import date

    from capa_simulation.services.equipment_samples import (
        sample_downtime_schedule,
        sample_equipment_baseline,
        sample_equipment_master,
    )

    baseline = sample_equipment_baseline()
    baseline["기존보유대수"] = baseline["기존보유대수"] + 1
    baseline.loc[0, "비고"] = None
    DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).save_snapshot(
        baseline,
        sample_equipment_master(anchor_date=date.today()),
        sample_downtime_schedule(anchor_date=date.today()),
    )
    clear_equipment_repository()
    opened = _open(units_app)
    draft_id = opened["draft_id"]
    _status, body = _call(units_app, "GET", f"/equipment/drafts/{draft_id}/tables/baseline")
    rows = body["data"]["rows"]
    assert any(row[3] == "" for row in rows)
    before = body["data"]["rev"]
    _status, body = _call(
        units_app, "PUT", f"/equipment/drafts/{draft_id}/tables/baseline", {"rows": rows}
    )
    assert body["data"]["results"] == [], body
    assert body["data"]["rev"] == before and body["data"]["summary"]["pending"] == 0
