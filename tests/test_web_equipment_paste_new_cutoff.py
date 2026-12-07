# Purpose: 공정소분류가 빈 새 호기 줄이 Cut-off 빠짐 공정(EQ-12) 셈에 들지 않음을 지킨다(L21 D5).

"""리드 L21 D5 — views-18(paste-new-unit (가))이 받는 새 호기 줄은 공정소분류가 비어도 들어가 저장
검사의 오류 칸으로 남는다. 그 빈 공정이 가용설비 머리 알림 EQ-12(「Cut-off 를 적지 않은 공정 n개 —
가용대수에서 빠짐」)와 「가용설비 설정」 Cut-off 빠짐 목록에 공정으로 세어지면 안 된다.

확인한 것(고칠 코드 없음): EQ-12 · 빠짐 목록은 저장본 계산 사본의 공정(`screen_processes` —
`calculation_frames` 는 저장본)으로 세고, 공정 목록(`processes_in`) · 빠짐 판정
(`missing_cutoff_processes`)이 빈 이름을 이미 거른다. 빈 공정 새 줄은 저장이 막혀(공정소분류 누락
오류) 저장본에 들지 않는다. 통합 B 그림(views-18-after)의 「1개」 는 합성 표본에 원래 있던 빠짐
공정(Cut-off 표에 없는 공정)이다 — 같은 표본에서 붙여넣기 앞뒤 알림 글이 같다(그 공정 이름 하나).
"""

from __future__ import annotations

from typing import Any

from test_web_equipment_paste_new import _draft
from test_web_equipment_scenes import (
    _call,
    _open,
    _ops,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)

from capa_simulation.api.available_equipment_view import CUTOFF_PATH, VIEW, VIEW_PATH


def _eq12(app: Any) -> dict[str, Any]:
    status, body, _ = _call(app, "GET", f"{VIEW_PATH}?tab=master")
    assert status == 200, body
    items = body["data"]["blocks"][f"{VIEW}/alerts"]["items"]
    (note,) = [item for item in items if item["code"] == "EQ-12"]
    return dict(note)


def _cutoff(app: Any) -> dict[str, Any]:
    status, body, _ = _call(app, "GET", CUTOFF_PATH)
    assert status == 200, body
    return dict(body["data"])


def _cover_every_process(app: Any) -> None:
    """Cut-off 를 설비 공정 모두에 적어 저장 — EQ-12 가 풀린 채 출발."""
    cutoff = _cutoff(app)
    rows = [{"공정": name, "Cutoff일수": 3, "비고": ""} for name in cutoff["processes"]]
    status, saved, _ = _call(
        app, "PUT", CUTOFF_PATH, {"rows": rows, "fingerprint": cutoff["fingerprint"]}
    )
    assert status == 200 and saved["data"]["saved"] is True, saved


def test_a_blank_process_new_row_is_not_counted_as_a_missing_cutoff(world: Any) -> None:  # noqa: F811
    app, _repository = world
    _cover_every_process(app)
    before = _eq12(app)
    assert before["active"] is False, before
    draft_id = str(_open(app, None)["draft_id"])
    reply = _ops(app, draft_id, None, {"op": "paste_new", "drafts": [_draft("DEMO-EQ-09")]})
    assert reply["summary"]["new"] == 1, reply["summary"]
    after = _eq12(app)
    assert after["active"] is False, after
    assert (after["short"], after["full"]) == (before["short"], before["full"])
    cutoff = _cutoff(app)
    assert cutoff["missing"] == [] and "" not in cutoff["processes"]


def test_a_named_missing_process_still_counts_and_the_blank_row_adds_nothing(world: Any) -> None:  # noqa: F811
    """Cut-off 가 없는 공정(합성 표본 Process-A)은 지금처럼 하나로 세고, 빈 공정 새 줄은 더하지
    않는다."""
    app, _repository = world
    before = _eq12(app)
    assert before["active"] is True and "공정 1개" in before["short"], before
    assert "— Process-A." in before["full"], before["full"]
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, {"op": "paste_new", "drafts": [_draft("DEMO-EQ-09")]})
    after = _eq12(app)
    assert (after["short"], after["full"]) == (before["short"], before["full"]), after
