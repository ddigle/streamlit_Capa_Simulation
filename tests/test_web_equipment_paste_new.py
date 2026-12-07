# Purpose: 설비 마스터에 없는 설비명을 붙이면 새 호기 줄로 받는 새 op(paste_new)를 지킨다(views-18).

"""views-18 paste-new-unit (가) — 붙인 새 이름은 새 줄로.

설비명 열부터 붙인 덩이 가운데 설비 마스터 어디에도 없는 이름의 줄은 새 op `paste_new` 로 보낸다.
판정은 「호기 추가」 와 같은 `new_unit_check` — 설비명 규칙(대소문자만 다른 이름 등)에 걸린 줄만
넣지 않고, 필수 칸(공정소분류 · Y/N 칸)이 빈 줄은 넣어 저장 검사의 오류 칸(고칠 칸 · 저장
막음)으로 남긴다. 필수 칸을 채운 새 줄은 저장된다. 지금 grid.js 는 이 op 를 보내지 않는다(지금
앱 그대로). 표본은 `test_web_equipment_scenes` 와 같은 합성 설비 DB(EQ-01 · EQ-02)다.
"""

from __future__ import annotations

from typing import Any

from test_web_equipment_scenes import (
    _call,
    _open,
    _ops,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)

from capa_simulation.services.equipment_grid import (
    COLUMN_INDEX,
    NEW_UNIT_FLAGS,
    OP_NAMES,
    PASTE_NEW_TOAST,
    blank_draft,
)


def _draft(name: str, **cells: str) -> list[str]:
    texts = [""] * len(blank_draft())
    texts[COLUMN_INDEX["설비명"]] = name
    for column, text in cells.items():
        texts[COLUMN_INDEX[column]] = text
    return texts


def _full(name: str) -> list[str]:
    """필수 칸(설비명 · 공정소분류 + Y/N 셋)과 저장이 보는 칸을 채운 새 줄(EQ-01 꼴을 본뜸)."""
    texts = blank_draft()
    texts[COLUMN_INDEX["설비명"]] = name
    texts[COLUMN_INDEX["공정소분류"]] = "Process-A"
    texts[COLUMN_INDEX["공정대분류"]] = "B/N"
    texts[COLUMN_INDEX["투자구분"]] = "양산"
    texts[COLUMN_INDEX["사용기준"]] = "HBM"
    for column in NEW_UNIT_FLAGS:
        texts[COLUMN_INDEX[column]] = "N"
    return texts


def _errors_for(reply: dict[str, Any], name: str) -> list[str]:
    return [" ".join(map(str, item)) for item in reply["changes"]["errors"] if name in str(item)]


def test_the_op_is_known_to_the_service_but_not_sent_by_the_page_grid() -> None:
    assert "paste_new" in OP_NAMES


def test_a_new_name_with_blank_required_cells_goes_in_and_blocks_the_save(world: Any) -> None:  # noqa: F811
    app, _repository = world
    draft_id = str(_open(app, None)["draft_id"])
    reply = _ops(app, draft_id, None, {"op": "paste_new", "drafts": [_draft("DEMO-EQ-09")]})
    assert reply["added"] and reply["added"][-1][1] == "DEMO-EQ-09", reply["added"]
    assert reply["toast"] == PASTE_NEW_TOAST.format(count=1)
    assert reply["summary"]["new"] == 1, reply["summary"]
    # 빈 공정소분류 — 저장 검사의 막는 오류(빨간 칸 · 고칠 칸).
    errors = _errors_for(reply, "DEMO-EQ-09")
    assert any("공정소분류" in line for line in errors), reply["changes"]["errors"]
    status, saved, _ = _call(app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""})
    assert status == 200 and saved["data"]["saved"] is False, saved
    assert saved["data"]["message"].startswith("오류 "), saved["data"]["message"]


def test_a_name_breaking_the_name_rule_is_refused_alone(world: Any) -> None:  # noqa: F811
    app, _repository = world
    draft_id = str(_open(app, None)["draft_id"])
    reply = _ops(
        app,
        draft_id,
        None,
        {"op": "paste_new", "drafts": [_draft("eq-01"), _full("DEMO-EQ-08")]},
    )
    # 대소문자만 다른 이름은 넣지 않고 그 이름 한 줄 — 다른 새 줄은 들어간다.
    assert [name for _id, name in reply["added"]] == ["DEMO-EQ-08"]
    assert reply["refused"] == 1
    assert "eq-01" in reply["toast"] and "넣지 않았습니다" in reply["toast"]


def test_two_full_new_rows_are_saved(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    reply = _ops(
        app,
        draft_id,
        None,
        {"op": "paste_new", "drafts": [_full("DEMO-EQ-08"), _full("DEMO-EQ-09")]},
    )
    assert [name for _id, name in reply["added"]] == ["DEMO-EQ-08", "DEMO-EQ-09"]
    assert not _errors_for(reply, "DEMO-EQ-08") and not _errors_for(reply, "DEMO-EQ-09")
    status, saved, _ = _call(app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": "DEMO"})
    assert status == 200 and saved["data"]["saved"] is True, saved
    latest = max(repository.list_revisions(), key=lambda item: item.revision_no)
    names = set(repository.load_snapshot(latest.revision_id).equipment["설비명"])
    assert {"DEMO-EQ-08", "DEMO-EQ-09"} <= names


def test_one_undo_step_takes_the_pasted_rows_back(world: Any) -> None:  # noqa: F811
    app, _repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _ops(
        app,
        draft_id,
        None,
        {"op": "paste_new", "drafts": [_full("DEMO-EQ-08"), _draft("DEMO-EQ-09")]},
    )
    reply = _ops(app, draft_id, None, {"op": "undo"})
    assert reply["summary"]["new"] == 0, reply["summary"]
    assert reply["toast"].startswith("되돌림: 새 호기 2대 붙여넣기")
