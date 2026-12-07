# Purpose: 남의 설비 저장 뒤 다시 여는 때가 편집본을 쓰는 조작 전부인지 지킨다(L21 D3).

"""others-save (나) 범위 넓힘(리드 L21 D3) — 지금 앱(`ensure_equipment_drafts`)은 회차마다 저장본
토큰을 보고 다시 세우므로, 남의 저장 뒤에는 어떤 조작이든 그 회차에 편집본이 최신 저장본으로 선다.
새 서버는 칸 op · 불러오기 · 되돌리기 · 작은 편집표 「편집본에 적용」 에 더해 아래 조작도 같은
쌍의 저장본 토큰을 먼저 보고, 옮았으면 그 누름을 얹지 않고 다시 연 편집본 답
(`{draftReopened: …}`)을 낸다.

- 엑셀 · CSV 「편집본에 넣기」 — 넣지 않음 + 지금 「미리보기를 갱신했습니다」 글(지금 앱은 다시 세운
  편집본으로 미리보기를 새로 짓는다 — 새 편집본 위 미리보기는 화면이 같은 입력으로 다시 부른다).
- 비가동 「삭제 확정」 — 적용 전 편집 · 삭제 모두 넣지 않음 + 작은 편집표 거절 글(지금 삭제 확정은
  작은 편집표 제출과 같은 submit).
- 모두 버리기 · 호기 상세 · 예시 행 지우기 — 다시 연 편집본(거절 글 없음, 버린 편집이 있으면 EQ-05 ·
  없으면 「다시 열었습니다」 한 번).

잠금 · 남이 편집 중 표지 · 남의 편집 알림 새 코드 없음 — 다시 세움 · EQ-05 · 거절은 이미 있던 길.
남의 저장은 저장소를 직접 부른다(`test_web_equipment_others_save` 와 같은 합성 설비 DB).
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

from capa_simulation.api.equipment_drafts import REOPENED_ANSWER, SMALL_EDITOR_REOPENED
from capa_simulation.api.equipment_tables import REVIEW_REFRESHED, TARGET_DOWNTIME


def _send(app: Any, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    status, reply, _ = _call(app, method, path, body)
    assert status == 200, reply
    return dict(reply["data"])


def _downtime(app: Any, draft_id: str) -> dict[str, Any]:
    return dict(_send(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"])


def _paste(table: dict[str, Any]) -> str:
    """비가동 일정 표를 붙여넣기 글로 — 첫 줄 상세사유만 바꿈."""
    names = [column["name"] for column in table["columns"]]
    rows = [list(row) for row in table["rows"]]
    rows[0][names.index("상세사유")] = "붙여 넣은 사유"
    lines = [
        "\t".join(names),
        *("\t".join("" if cell is None else str(cell) for cell in row) for row in rows),
    ]
    return "\n".join(lines)


def test_an_import_after_their_save_is_not_put(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    body = {
        "target": TARGET_DOWNTIME,
        "text": _paste(_downtime(app, draft_id)),
        "paste_layout": False,
    }
    preview = _send(app, "POST", f"/equipment/drafts/{draft_id}/import/preview", body)
    token = (preview.get("review") or {}).get("token", "")
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _send(
        app, "POST", f"/equipment/drafts/{draft_id}/import/apply", {**body, "token": token}
    )
    assert set(answer) == {REOPENED_ANSWER, "refusal"}, sorted(answer)
    assert answer["refusal"] == REVIEW_REFRESHED
    reopened = answer[REOPENED_ANSWER]
    assert reopened["draft_id"] != draft_id
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    assert reopened["result"]["text"].endswith("다시 열었습니다"), reopened.get("result")
    # 넣지 않았다 — 새 편집본 비가동 표에 붙인 사유가 없다. 새 번호로는 같은 입력을 다시 미리본다.
    fresh = str(reopened["draft_id"])
    assert "붙여 넣은 사유" not in str(_downtime(app, fresh)["rows"])
    again = _send(app, "POST", f"/equipment/drafts/{fresh}/import/preview", body)
    assert REOPENED_ANSWER not in again


def test_a_delete_after_their_save_deletes_nothing_and_says_the_refusal(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    table = _downtime(app, draft_id)
    keys = [list(key) for key in table["keys"][:1]]
    assert keys, table
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _send(
        app, "POST", f"/equipment/drafts/{draft_id}/tables/downtime/delete", {"keys": keys}
    )
    assert answer["refusal"] == SMALL_EDITOR_REOPENED
    reopened = answer[REOPENED_ANSWER]
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    fresh = _downtime(app, str(reopened["draft_id"]))
    assert [list(key) for key in fresh["keys"]][:1] == keys


def test_a_discard_after_their_save_reopens_and_tells_the_dropped_edits_once(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _send(app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"})
    _ops(app, draft_id, None, _cell("EQ-01", "담당자", "A 담당"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _send(app, "POST", f"/equipment/drafts/{draft_id}/discard")
    assert set(answer) == {REOPENED_ANSWER}, sorted(answer)
    reopened = answer[REOPENED_ANSWER]
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    assert "버리고" in reopened["notice"], reopened.get("notice")
    assert not reopened.get("result")


def test_a_unit_detail_after_their_save_reopens_and_the_new_number_answers(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _send(app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"})
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    answer = _send(app, "GET", f"/equipment/drafts/{draft_id}/units/s:EQ-01")
    reopened = answer[REOPENED_ANSWER]
    assert not reopened.get("notice") and reopened["result"]["text"].endswith("다시 열었습니다")
    detail = _send(app, "GET", f"/equipment/drafts/{reopened['draft_id']}/units/s:EQ-01")
    assert REOPENED_ANSWER not in detail and detail["unit"]["id"] == "s:EQ-01"


def test_an_example_row_drop_after_their_save_reopens(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    answer = _send(app, "POST", f"/equipment/drafts/{draft_id}/tables/baseline/examples")
    assert REOPENED_ANSWER in answer and "refusal" not in answer


def test_without_their_save_the_new_paths_are_as_before(world: Any) -> None:  # noqa: F811
    """남의 저장이 없으면 답은 지금 꼴 그대로(다시 연 편집본 칸 없음)."""
    app, _repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _send(app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"})
    detail = _send(app, "GET", f"/equipment/drafts/{draft_id}/units/s:EQ-01")
    assert REOPENED_ANSWER not in detail and detail["unit"]["id"] == "s:EQ-01"
    table = _downtime(app, draft_id)
    deleted = _send(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/tables/downtime/delete",
        {"keys": [list(key) for key in table["keys"][:1]]},
    )
    assert REOPENED_ANSWER not in deleted and deleted["deleted"] == 1
    discarded = _send(app, "POST", f"/equipment/drafts/{draft_id}/discard")
    assert REOPENED_ANSWER not in discarded and discarded["draft_id"] == draft_id
