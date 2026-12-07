# Purpose: 남의 설비 저장 뒤 첫 조작이 다시 연 편집본을 받는지 지킨다(others-save).

"""others-save (나) — 지금 앱처럼 남의 저장 뒤 **다음 조작 때** 다시 연다.

지금 앱(`ensure_equipment_drafts`)은 회차마다 저장본 토큰을 보고 바뀌었으면 편집본을 다시 세운다 —
그 회차의 누름은 옛 편집본 위의 것이라 얹지 않고(칸 고침은 `base` 대조로, 작은 편집표 제출은
「…이번 제출은 반영하지 않았습니다…」 거절), 저장 안 한 편집이 있었으면 버림 알림(EQ-05), 없었으면
「… 최신 저장본으로 다시 열었습니다」 한 번. 새 서버는 칸 고침 · 불러오기 · 작은 편집표 「편집본에
적용」 이 같은 쌍의 저장본 토큰을 먼저 보고, 옮았으면 쓰지 않고 다시 연 편집본 답
(`{draftReopened: …}`)을 200 으로 낸다(오류 줄 · 409 없음). 남의 저장은 저장소를 직접 부른다(다른
세션 — `test_web_equipment_scenes` 와 같은 합성 설비 DB).
"""

from __future__ import annotations

from typing import Any

from test_equipment_scenario_repository import OPERATIONS
from test_web_equipment_scenes import (
    _call,
    _cell,
    _open,
    _ops,
    _their_save,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)

from capa_simulation.api import space_draft
from capa_simulation.api.equipment_drafts import REOPENED_ANSWER, SMALL_EDITOR_REOPENED

TAB = "t-eqscenes-0001"


def _post(app: Any, path: str, body: dict[str, Any]) -> dict[str, Any]:
    status, reply, _ = _call(app, "POST", path, body)
    assert status == 200, reply
    return dict(reply["data"])


def _put(app: Any, path: str, body: dict[str, Any]) -> dict[str, Any]:
    status, reply, _ = _call(app, "PUT", path, body)
    assert status == 200, reply
    return dict(reply["data"])


def _value(draft: dict[str, Any], unit: str, column: str) -> Any:
    columns = [column_spec["name"] for column_spec in draft["grid"]["columns"]]
    (row,) = [row for row in draft["grid"]["rows"] if row["id"] == f"s:{unit}"]
    return row["values"][columns.index(column)]


def _loaded_draft(app: Any) -> str:
    draft_id = str(_open(app, None)["draft_id"])
    loaded = _post(app, f"/equipment/drafts/{draft_id}/load", {"kind": "all"})
    assert [row["id"] for row in loaded["grid"]["rows"]] == ["s:EQ-01", "s:EQ-02"]
    return draft_id


def test_a_cell_edit_after_their_save_reopens_drops_my_edits_and_tells_once(world: Any) -> None:  # noqa: F811
    """내가 EQ-01 칸을 고쳐 둔 사이 남이 저장 → 다음 칸 고침은 얹지 않고 최신 저장본으로 다시 연
    편집본 + 버림 알림(그 탭 설비 편집본 번호 — Space 와 한 벌) · 불러온 목록 남음."""
    app, repository = world
    draft_id = _loaded_draft(app)
    _ops(app, draft_id, None, _cell("EQ-01", "담당자", "A 담당"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _ops(app, draft_id, None, _cell("EQ-02", "메모1", "남의 저장 뒤 값"))
    assert set(answer) == {REOPENED_ANSWER}, sorted(answer)
    reopened = answer[REOPENED_ANSWER]
    assert reopened["draft_id"] != draft_id
    # 그 누름은 얹지 않았고 내 앞 편집은 버렸다 — 남의 값이 선다.
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    assert _value(reopened, "EQ-02", "담당자") == "B 담당"
    assert _value(reopened, "EQ-02", "메모1") in (None, "")
    assert _value(reopened, "EQ-01", "담당자") != "A 담당"
    assert [row["id"] for row in reopened["grid"]["rows"]] == ["s:EQ-01", "s:EQ-02"]
    assert reopened["notice"].startswith("다른 사용자가 공통 대장 r"), reopened["notice"]
    assert "버리고" in reopened["notice"], reopened["notice"]
    assert reopened["noticeShort"].endswith("저장해 내 설비 편집을 버렸습니다")
    held = space_draft.peek(*_who(app))
    assert held is not None and reopened["noticeId"] == held.draft_id
    assert not reopened.get("result")
    # 다시 연 번호로 화면을 다시 열어도 알림은 다시 싣지 않는다(한 번만).
    again = _open(app, None)
    assert again["draft_id"] == reopened["draft_id"] and not again.get("notice")


def _who(app: Any) -> tuple[str, str]:
    """시험 요청의 (사람, 탭) — 다시 연 편집본을 그 탭 설비 편집본에서 찾는다."""
    held = [key for key in space_draft.STORE._by_key if key[1] == TAB]
    assert held, list(space_draft.STORE._by_key)
    return held[0]


def test_an_edit_after_their_save_without_my_edits_says_reopened_once(world: Any) -> None:  # noqa: F811
    """내 편집이 없으면 버림 알림 없이 「… 최신 저장본으로 다시 열었습니다」 한 번(결과 글)."""
    app, repository = world
    draft_id = _loaded_draft(app)
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _ops(app, draft_id, None, _cell("EQ-01", "메모1", "남의 저장 뒤 값"))
    reopened = answer[REOPENED_ANSWER]
    assert not reopened.get("notice"), reopened.get("notice")
    result = reopened["result"]
    assert result["kind"] == "info"
    assert result["text"].startswith("다른 사용자가 공통 대장 r")
    assert result["text"].endswith("저장해 최신 저장본으로 다시 열었습니다"), result["text"]
    assert _value(reopened, "EQ-01", "메모1") in (None, "")
    assert [row["id"] for row in reopened["grid"]["rows"]] == ["s:EQ-01", "s:EQ-02"]
    # 다시 연 편집본에서는 칸 고침이 그대로 얹힌다.
    after = _ops(app, str(reopened["draft_id"]), None, _cell("EQ-01", "메모1", "다시 연 뒤 값"))
    assert REOPENED_ANSWER not in after and after["summary"]["pending"] == 1, after["summary"]


def test_a_load_after_their_save_reopens_without_loading(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _post(app, f"/equipment/drafts/{draft_id}/load", {"ids": ["s:EQ-01"]})
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _post(app, f"/equipment/drafts/{draft_id}/load", {"kind": "all"})
    reopened = answer[REOPENED_ANSWER]
    # 불러오지 않았다 — 앞 목록(EQ-01)만 남는다.
    assert [row["id"] for row in reopened["grid"]["rows"]] == ["s:EQ-01"]
    assert reopened["result"]["text"].endswith("다시 열었습니다")


def test_a_downtime_apply_after_their_save_is_not_applied_and_says_the_refusal(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    status, table, _ = _call(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")
    assert status == 200, table
    payload = table["data"]["table"]
    rows: list[dict[str, Any]] = [
        {"at": index, "cells": list(row)} for index, row in enumerate(payload["rows"])
    ]
    rows[0]["cells"][4] = "남의 저장 뒤 사유"
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _put(
        app,
        f"/equipment/drafts/{draft_id}/tables/downtime",
        {"rows": rows, "version": payload["version"]},
    )
    assert answer["refusal"] == SMALL_EDITOR_REOPENED
    assert "반영하지 않았습니다" in answer["refusal"]
    reopened = answer[REOPENED_ANSWER]
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    fresh_path = f"/equipment/drafts/{reopened['draft_id']}/tables/downtime"
    status, fresh, _ = _call(app, "GET", fresh_path)
    assert status == 200 and "남의 저장 뒤 사유" not in str(fresh["data"]["table"]["rows"])


def test_a_baseline_apply_after_their_save_is_not_applied_and_says_the_refusal(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    status, body, _ = _call(app, "GET", f"/equipment/drafts/{draft_id}/tables/baseline")
    assert status == 200, body
    rows = [list(row) for row in body["data"]["rows"]]
    rows[0][2] = float(rows[0][2]) + 5
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _put(app, f"/equipment/drafts/{draft_id}/tables/baseline", {"rows": rows})
    assert answer["refusal"] == SMALL_EDITOR_REOPENED
    reopened = answer[REOPENED_ANSWER]
    assert reopened["summary"]["pending"] == 0, reopened["summary"]


def test_without_their_save_the_three_paths_are_as_before(world: Any) -> None:  # noqa: F811
    """남의 저장이 없으면 답은 지금 꼴 그대로(다시 연 편집본 칸 없음)."""
    app, _repository = world
    draft_id = _loaded_draft(app)
    answer = _ops(app, draft_id, None, _cell("EQ-01", "메모1", "값"))
    assert REOPENED_ANSWER not in answer and answer["summary"]["pending"] == 1
    loaded = _post(app, f"/equipment/drafts/{draft_id}/load", {"clear": True})
    assert REOPENED_ANSWER not in loaded and loaded["draft_id"] == draft_id
