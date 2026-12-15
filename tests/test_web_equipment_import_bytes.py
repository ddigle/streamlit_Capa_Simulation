# Purpose: 엑셀·CSV 미리본 후보가 올린 바이트 대신 지문만 들고 넣기 대조 · 같은 넣기 되풀이가
# 그대로임을 본다.

"""새 서버 「엑셀·CSV로 한꺼번에」 의 미리본 후보(`api.equipment_tables._Lane.review`).

미리보기와 넣기 사이에 서버가 드는 것은 넣을 후보 세 표와 「입력이 그대로인가」 대조 재료뿐이다.
대조 재료로 올린 CSV 바이트(최대 50MB)나 붙여넣은 글 원문을 편집본이 버려질 때까지 쥐지 않고
지문만 든다. 같은 입력 · 같은 표지면 넣고, 바뀐 입력은 지금처럼 미리보기를 새로 짓는다.
붙여넣은 글과 같은 내용의 CSV 는 서로 다른 입력이다. 이미 넣은 파일을 또 넣으면 바뀌는 값이 없다는
글로 끝난다.
"""

from __future__ import annotations

import base64
from typing import Any

from test_web_equipment_tables import (
    _ok,
    _open,
    _paste_text,
    _texts,
    app,  # noqa: F401 — 합성 fleet 사본의 설비 편집본 창구 앱
)

from capa_simulation.api import equipment_tables
from capa_simulation.services.equipment_contract import DOWNTIME_COLUMNS


def _csv_body(unit: str, kind: str = "고장") -> tuple[bytes, str]:
    lines = [",".join(DOWNTIME_COLUMNS), f"{unit},{kind},2026-12-24,,,"]
    raw = ("\n".join(lines) + "\n").encode("utf-8-sig")
    return raw, base64.b64encode(raw).decode("ascii")


def _first_unit(app: Any, draft_id: str) -> str:  # noqa: F811 — 고정물 이름
    table = _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]
    return str(table["rows"][0][0])


def _held(draft_id: str) -> Any:
    return equipment_tables.lane(draft_id).review


def test_a_previewed_csv_is_not_held_as_bytes_but_still_applies(app: Any) -> None:  # noqa: F811
    draft_id = _open(app)["draft_id"]
    raw, encoded = _csv_body(_first_unit(app, draft_id))
    body = {"target": "비가동 일정", "csv": encoded, "file_name": "downtime.csv"}

    review = _ok(app, "POST", f"/equipment/drafts/{draft_id}/import/preview", body)["review"]

    held = _held(draft_id)
    assert held is not None
    assert held.payload != raw and raw not in str(held.payload).encode("utf-8")
    assert len(held.payload) < 100
    applied = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {**body, "token": review["token"]},
    )
    assert applied["applied"] is True, applied
    assert _held(draft_id) is None


def test_a_previewed_paste_is_not_held_as_text_but_still_applies(app: Any) -> None:  # noqa: F811
    draft_id = _open(app)["draft_id"]
    text = _paste_text([[_first_unit(app, draft_id), "고장", "2026-12-24", "", "", ""]])
    body = {"target": "비가동 일정", "text": text}

    review = _ok(app, "POST", f"/equipment/drafts/{draft_id}/import/preview", body)["review"]

    held = _held(draft_id)
    assert held is not None and held.payload != text and text not in str(held.payload)
    applied = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {**body, "token": review["token"]},
    )
    assert applied["applied"] is True, applied


def test_a_different_csv_under_the_same_token_refreshes_the_review(app: Any) -> None:  # noqa: F811
    draft_id = _open(app)["draft_id"]
    unit = _first_unit(app, draft_id)
    _raw, first = _csv_body(unit, "고장")
    _raw, second = _csv_body(unit, "공사")
    review = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "비가동 일정", "csv": first, "file_name": "downtime.csv"},
    )["review"]

    reply = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {
            "target": "비가동 일정",
            "csv": second,
            "file_name": "downtime.csv",
            "token": review["token"],
        },
    )

    assert reply["applied"] is False
    assert _texts(reply["review"]["notices"])[-1] == equipment_tables.REVIEW_REFRESHED
    refreshed = _held(draft_id)
    assert refreshed is not None and len(refreshed.payload) < 100


def test_a_paste_and_a_csv_of_the_same_text_are_different_inputs(app: Any) -> None:  # noqa: F811
    """붙여넣은 글과 같은 글의 CSV 바이트는 다른 길(글 · 파일)로 읽혀 지문도 다르다 — 미리본
    붙여넣기 표지로 CSV 를 넣지 않는다."""
    draft_id = _open(app)["draft_id"]
    text = _paste_text([[_first_unit(app, draft_id), "고장", "2026-12-24", "", "", ""]])
    review = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/preview",
        {"target": "비가동 일정", "text": text},
    )["review"]

    reply = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/import/apply",
        {
            "target": "비가동 일정",
            "csv": base64.b64encode(text.encode("utf-8")).decode("ascii"),
            "file_name": "downtime.csv",
            "token": review["token"],
        },
    )

    # 글 길로 미리본 후보를 넣지 않는다 — 파일 길로 다시 읽어 거절하거나 새로 미리본다.
    assert reply["applied"] is False and "draft" not in reply, reply


def test_putting_the_same_file_again_says_nothing_changes(app: Any) -> None:  # noqa: F811
    """넣은 파일을 또 넣으면(두 번째 · 세 번째) 편집본은 그대로이고 「바뀌는 값이 없어」 글로
    끝난다 — 되돌리기가 든 옛 표를 견주다 멈추지 않는다."""
    draft_id = _open(app)["draft_id"]
    _raw, encoded = _csv_body(_first_unit(app, draft_id))
    body = {"target": "비가동 일정", "csv": encoded, "file_name": "downtime.csv"}
    preview = f"/equipment/drafts/{draft_id}/import/preview"
    apply = f"/equipment/drafts/{draft_id}/import/apply"

    def put() -> dict[str, Any]:
        token = _ok(app, "POST", preview, body)["review"]["token"]
        reply = _ok(app, "POST", apply, {**body, "token": token})
        assert reply["applied"] is True, reply
        return reply

    def rows() -> Any:
        return _ok(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")["table"]["rows"]

    assert put()["message"] != equipment_tables.IMPORTED_NOTHING
    held = rows()
    for _again in range(2):
        reply = put()
        assert reply["message"] == equipment_tables.IMPORTED_NOTHING
        assert _texts(reply["notices"]) == [equipment_tables.IMPORTED_NOTHING]
        assert rows() == held
