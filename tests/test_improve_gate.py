# Purpose: 개선 카드 창구 공용 몫(판정 차례 · 단추 까닭 · 본문 읽기 · 거절 봉투 · 칸)을 지킨다.

"""`api/improve_gate` — 판정 차례 · `can()` 까닭 글 · 본문 흘려 읽기 · 거절 표 · 칸 마감 · 꼴 짓개.

판정은 등급 넷(`grade_support.operational_grades`)과 신원 칸(`request_context.bound`)으로 부르고,
저장 자리는 판정 함수(`bucket_place.place`)만 갈아 끼운다 — S3 는 부르지 않는다.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import time
from collections.abc import Iterator
from typing import Any, Final

import pytest
from grade_support import GRADE_ACCOUNTS, GRADE_PARAMS, operational_grades
from starlette.requests import Request
from starlette.responses import JSONResponse

from capa_simulation import navigation
from capa_simulation.api import improve_gate
from capa_simulation.auth import grades, request_context
from capa_simulation.auth.identity import Identity
from capa_simulation.io import bucket_place, improve_jpeg, improve_store
from capa_simulation.io.s3_small import S3Target
from capa_simulation.services import improve_around, improve_report

TARGET: Final = S3Target(
    endpoint_url="https://s3.example.invalid",
    bucket="demo-bucket",
    region="us-east-1",
    access_key="DEMOACCESSKEY",
    secret_key="demo-secret-key",
)
ACTIONS: Final = ("improve.write", "improve.manage", "improve.categories")


@pytest.fixture(autouse=True)
def _improve_on(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv(improve_store.SWITCH_ENV, raising=False)
    improve_store.reset()
    yield
    improve_store.reset()
    request_context.install_screen_source(None)


def identity(loginid: str, *, ended: bool = False) -> Identity:
    now = int(time.time())
    if ended:
        now -= 100_000
    return Identity(
        loginid=loginid,
        name=None,
        dept=None,
        iat=now - 10,
        exp=now + 3_600,
        jti="jti-demo",
        sid="sid-demo",
        auth_time=now - 10,
    )


def _as(grade: str | None, *, ended: bool = False) -> request_context.RequestIdentity:
    who = None if grade is None else identity(GRADE_ACCOUNTS[grade], ended=ended)
    return request_context.RequestIdentity(who)


def _world(monkeypatch: pytest.MonkeyPatch) -> None:
    operational_grades(monkeypatch)
    request_context.install_api_judge()


def _place(monkeypatch: pytest.MonkeyPatch, state: bucket_place.Place) -> None:
    target = TARGET if state == "ready" else None
    monkeypatch.setattr(bucket_place, "place", lambda: bucket_place.PlaceInfo(state, target, True))


def _body(answer: JSONResponse) -> dict[str, Any]:
    body = json.loads(bytes(answer.body))
    assert isinstance(body, dict)
    return body


def _refused(answer: JSONResponse | None) -> tuple[int, str]:
    assert answer is not None
    return answer.status_code, str(_body(answer)["error"])


# --------------------------------------------------------------------------- 판정 차례
@pytest.mark.parametrize("action", ACTIONS)
def test_the_write_wall_checks_in_order(monkeypatch: pytest.MonkeyPatch, action: str) -> None:
    """끄개 off → 끄개 read → 신원 → 등급 → 「구현 중」 → 자리 — 앞 칸을 하나씩 풀며 본다."""
    _world(monkeypatch)
    _place(monkeypatch, "off")
    monkeypatch.setenv(improve_store.SWITCH_ENV, "off")
    with request_context.bound(_as(None)):
        assert _refused(improve_gate.write_refusal(action)) == (404, improve_gate.OFF)
        monkeypatch.setenv(improve_store.SWITCH_ENV, "read")
        answer = improve_gate.write_refusal(action)
        assert _refused(answer) == (403, improve_gate.READ_ONLY)
        assert answer is not None
        assert [note["code"] for note in _body(answer)["data"]["notices"]] == ["FL-03"]
        monkeypatch.setenv(improve_store.SWITCH_ENV, "on")
        assert _refused(improve_gate.write_refusal(action)) == (401, improve_gate.LOGIN)
    with request_context.bound(_as(grades.VIEWER)):
        if action == "improve.write":
            assert _refused(improve_gate.write_refusal(action)) == (403, improve_gate.UNFINISHED)
        else:
            assert _refused(improve_gate.write_refusal(action)) == (403, "grade")
    with request_context.bound(_as(grades.MANAGER)):
        assert _refused(improve_gate.write_refusal(action)) == (403, improve_gate.UNFINISHED)
    with request_context.bound(_as(grades.DEVELOPER)):
        assert _refused(improve_gate.write_refusal(action)) == (404, improve_gate.OFF)
        _place(monkeypatch, "unset")
        assert _refused(improve_gate.write_refusal(action)) == (503, improve_gate.UNSET)
        _place(monkeypatch, "ready")
        assert improve_gate.write_refusal(action) is None


@GRADE_PARAMS
def test_reading_is_closed_only_by_the_switch_the_unfinished_mark_and_the_place(
    monkeypatch: pytest.MonkeyPatch, grade: str
) -> None:
    _world(monkeypatch)
    _place(monkeypatch, "ready")
    with request_context.bound(_as(grade)):
        if grade == grades.DEVELOPER:
            assert improve_gate.read_refusal() is None
        else:
            assert _refused(improve_gate.read_refusal()) == (403, improve_gate.UNFINISHED)
        monkeypatch.setattr(navigation, "IMPROVE_UNFINISHED", False)
        assert improve_gate.read_refusal() is None
        _place(monkeypatch, "unset")
        assert _refused(improve_gate.read_refusal()) == (503, improve_gate.UNSET)
        monkeypatch.setenv(improve_store.SWITCH_ENV, "off")
        assert _refused(improve_gate.read_refusal()) == (404, improve_gate.OFF)


def test_the_unfinished_answer_is_the_pending_stop() -> None:
    from capa_simulation.api import pending_view

    answer = improve_gate.unfinished_answer()
    body = _body(answer)
    assert answer.status_code == 403
    assert body["data"] == pending_view.stop_payload(improve_gate.SCREEN)
    assert body["message"] == body["data"]["stop"]["text"]


# --------------------------------------------------------------------------- 단추 까닭
def test_the_buttons_say_the_first_block(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch)
    _place(monkeypatch, "ready")
    with request_context.bound(_as(grades.VIEWER)):
        monkeypatch.setenv(improve_store.SWITCH_ENV, "read")
        assert improve_gate.can()["why"] == improve_gate.READ_ONLY_TEXT
        monkeypatch.setenv(improve_store.SWITCH_ENV, "on")
        _place(monkeypatch, "off")
        assert improve_gate.can()["why"] == improve_gate.PLACE_OFF_TEXT
        _place(monkeypatch, "unset")
        assert improve_gate.can()["why"] == improve_gate.PLACE_UNSET_TEXT
        _place(monkeypatch, "ready")
        assert improve_gate.can() == {
            "write": True,
            "manage": False,
            "categories": False,
            "why": None,
        }
    with request_context.bound(_as(None)):
        assert improve_gate.can()["why"] == improve_gate.LOGIN_TEXT
    with request_context.bound(_as(grades.VIEWER, ended=True)):
        assert improve_gate.can() == {
            "write": False,
            "manage": False,
            "categories": False,
            "why": grades.refusal_text("improve.write"),
        }


def test_the_writer_is_the_verified_person(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch)
    with request_context.bound(_as(None)):
        assert improve_gate.writer() is None
    with request_context.bound(_as(grades.VIEWER)):
        who = improve_gate.writer()
    assert who == improve_store.writer_of(GRADE_ACCOUNTS[grades.VIEWER], None)


def test_the_store_state_words(monkeypatch: pytest.MonkeyPatch) -> None:
    _place(monkeypatch, "ready")
    assert improve_gate.store_json() == {"state": "ready", "error": None, "next": None, "why": None}
    assert improve_gate.store_json(improve_store.Unreadable()) == {
        "state": "ready",
        "error": {"code": "unreadable", "mark": "데이터 Error"},
        "next": "Alarm 확인 필요",
        "why": improve_gate.UNREADABLE_TEXT,
    }
    down = improve_gate.store_json(improve_store.StoreDown(3.0))
    assert down["error"] == {"code": "store_down", "mark": "데이터 Error"}
    assert (down["next"], down["why"]) == ("Alarm 확인 필요", improve_gate.STORE_DOWN_TEXT)
    monkeypatch.setenv(improve_store.SWITCH_ENV, "read")
    assert improve_gate.store_json(improve_store.ReadOnly()) == {
        "state": "read",
        "error": {"code": "too_new", "mark": "데이터 Error"},
        "next": "Alarm 확인 필요",
        "why": improve_gate.TOO_NEW_TEXT,
    }
    _place(monkeypatch, "unset")
    unset = improve_gate.store_json()
    # 표지만 서고 까닭이 없던 자리 — 짝 알림 글은 쓰기 잠김 까닭과 같은 글이다.
    assert (unset["state"], unset["next"], unset["why"]) == (
        "unset",
        "Alarm 확인 필요",
        improve_gate.PLACE_UNSET_TEXT,
    )
    _place(monkeypatch, "off")
    off = improve_gate.store_json()
    assert (off["state"], off["next"], off["why"]) == ("off", None, None)


# --------------------------------------------------------------------------- 본문
def _request(chunks: list[bytes], *, length: int | None = None) -> Request:
    headers = [] if length is None else [(b"content-length", str(length).encode())]
    scope = {"type": "http", "method": "POST", "path": "/", "headers": headers}
    pending = list(chunks)

    async def receive() -> dict[str, Any]:
        if not pending:
            return {"type": "http.request", "body": b"", "more_body": False}
        chunk = pending.pop(0)
        return {"type": "http.request", "body": chunk, "more_body": bool(pending)}

    return Request(scope, receive)


def _read(request: Request, limit: int = 32) -> dict[str, Any] | tuple[int, str]:
    async def run() -> dict[str, Any] | tuple[int, str]:
        try:
            return await improve_gate.read_json(request, limit=limit)
        except improve_gate.BodyRefused as error:
            return error.status, error.code

    return asyncio.run(run())


def test_the_body_is_counted_as_it_streams() -> None:
    assert _read(_request([b'{"a":', b" 1}"])) == {"a": 1}
    assert _read(_request([b"{}"], length=33)) == (413, improve_gate.TOO_LARGE)
    # 머리 길이를 줄여 말해도 흘려 세다 넘는 순간 멈춘다.
    assert _read(_request([b'{"a": "', b"x" * 40, b'"}'], length=10)) == (
        413,
        improve_gate.TOO_LARGE,
    )
    assert _read(_request([b"[1, 2]"])) == (422, improve_gate.BAD_BODY)
    assert _read(_request([b"{nope"])) == (422, improve_gate.BAD_BODY)
    assert _read(_request([b'{"x": NaN}'])) == (422, improve_gate.BAD_BODY)
    assert _read(_request([])) == (422, improve_gate.BAD_BODY)


def test_the_upload_cap_is_the_two_photo_caps() -> None:
    assert improve_gate.UPLOAD_MAX_BYTES == 2 * 1024 * 1024 + 256 * 1024
    assert improve_gate.BODY_MAX_BYTES == 16 * 1024


# --------------------------------------------------------------------------- 거절 표
@pytest.mark.parametrize(
    ("error", "status", "code", "alert", "retry"),
    [
        (improve_store.Conflict(), 409, "conflict", "IM-07", None),
        (improve_store.Gone(), 404, "gone", "FL-03", None),
        (improve_store.ReadOnly(), 409, "too_new", "FL-03", None),
        (improve_store.Unreadable(), 503, "unreadable", "IM-08", None),
        (improve_store.StoreDown(2.2), 503, "store_down", "FL-04", "3"),
        (improve_store.BadValue("title"), 422, "bad_body", None, None),
        (improve_gate.Busy(), 503, "busy", None, "2"),
        (improve_gate.too_large(), 413, "too_large", None, None),
        (improve_gate.bad_query(), 422, "bad_query", None, None),
    ],
)
def test_each_failure_has_its_envelope(
    error: Exception, status: int, code: str, alert: str | None, retry: str | None
) -> None:
    answer = improve_gate.refusal_for(error)
    body = _body(answer)
    assert answer.status_code == status
    assert body["error"] == code and body["message"]
    assert set(body) == {"data", "alerts", "versions", "error", "message"}
    notices = (body["data"] or {}).get("notices", [])
    assert [note["code"] for note in notices] == ([] if alert is None else [alert])
    assert answer.headers.get("retry-after") == retry


def test_the_conflict_and_stale_texts() -> None:
    body = _body(improve_gate.refusal_for(improve_store.Conflict()))
    assert body["message"] == "그 사이 다른 사람이 고쳤습니다 — 다시 불러오세요"
    assert body["data"]["notices"][0]["full"] == body["message"]
    assert improve_gate.STALE_TEXT == "그 사이 카드가 바뀌었습니다 — 다시 불러오세요"


@pytest.mark.parametrize(
    ("error", "code", "alert", "field", "index"),
    [
        (
            improve_store.Refused("photos_full", field="photo"),
            "photos_full", "FL-04", "photo", None,
        ),
        (
            improve_store.Refused("cat_letter_dup", field="letter", index=2),
            "cat_letter_dup", "FL-04", "letter", 2,
        ),
        (improve_jpeg.JpegRefused("heic"), "heic", "IM-01", "photo", None),
        (improve_jpeg.JpegRefused("drm"), "drm", "IM-02", "photo", None),
        (improve_jpeg.JpegRefused("not_jpeg"), "not_jpeg", "IM-02", "photo", None),
        (improve_jpeg.JpegRefused("broken"), "broken", "IM-02", "photo", None),
        (improve_jpeg.JpegRefused("too_large"), "too_large", "IM-03", "photo", None),
        (improve_jpeg.JpegRefused("too_wide"), "too_wide", "IM-03", "photo", None),
    ],
)  # fmt: skip
def test_business_refusals_answer_200_beside_the_field(
    error: Exception, code: str, alert: str, field: str, index: int | None
) -> None:
    answer = improve_gate.refusal_for(error)
    body = _body(answer)
    assert answer.status_code == 200 and "error" not in body
    data = body["data"]
    assert data["refusal"]["code"] == code
    assert [note["code"] for note in data["notices"]] == [alert]
    assert data["beside"] == {
        "kind": "error",
        "text": data["refusal"]["text"],
        "field": field,
        "index": index,
    }
    assert data["replayed"] is False


def test_the_date_and_off_plan_refusals() -> None:
    status, data = improve_gate.refused_payload(
        "before_future", field="before", text="전 날짜는 오늘보다 뒤일 수 없습니다"
    )
    assert status == 200 and data["notices"][0]["code"] == "IM-04"
    assert data["beside"]["field"] == "before"
    status, data = improve_gate.refused_payload("off_plan", field="floor")
    assert data["refusal"] == {"code": "off_plan", "text": "도면 안을 눌러 넣으세요"}
    assert data["notices"][0]["code"] == "FL-04"
    _, data = improve_gate.refused_payload("card_hidden")
    assert data["refusal"]["text"] == "숨긴 카드입니다 — 되살린 뒤 고치세요"


def test_every_refused_code_of_the_store_has_a_text() -> None:
    from typing import get_args

    assert set(get_args(improve_store.RefusedCode)) <= set(improve_gate.REFUSED_TEXTS)
    assert set(get_args(improve_jpeg.JpegCode)) == set(improve_gate.PHOTO_REFUSALS)


# --------------------------------------------------------------------------- 꼴 짓개
def test_photo_urls_and_floor_labels() -> None:
    assert improve_gate.photo_url(12, 3, "t") == "/improve/photos/12/3.t.jpg"
    assert improve_gate.photo_url(12, 3, "v") == "/improve/photos/12/3.v.jpg"
    assert improve_gate.floor_label("C1-2F") == "C1 2F"
    assert improve_gate.floor_label("Z9-9F") == "Z9-9F"


def test_category_colours_follow_the_id() -> None:
    from capa_simulation.services.floor_layout_mark import MARK_COLOR_KEYS

    def made(ident: int) -> improve_gate.CategoryJson:
        return improve_gate.category_json(improve_store.Category(ident, "DEMO", "A", 1, False))

    assert made(1)["color"] == MARK_COLOR_KEYS[0]
    assert made(6)["color"] == MARK_COLOR_KEYS[5]
    assert made(7)["color"] == MARK_COLOR_KEYS[0]
    assert made(2) == {
        "id": 2,
        "name": "DEMO",
        "letter": "A",
        "order": 1,
        "retired": False,
        "color": MARK_COLOR_KEYS[1],
    }


def test_photo_notices_and_limits() -> None:
    notices = improve_gate.photo_notices()
    assert {name: note["code"] for name, note in notices.items()} == {
        "heic": "IM-01",
        "format": "IM-02",
        "unreadable": "IM-02",
        "size": "IM-03",
        "pixels": "IM-03",
        "too_large_after": "IM-03",
        "partial": "IM-06",
    }
    assert "{n}" in notices["partial"]["full"]
    assert improve_gate.limits_json() == {
        "title": 80,
        "text": 2_000,
        "photos_per_side": 3,
        "original_bytes": 15 * 1024 * 1024,
        "original_pixels": 50_000_000,
        "view_edge": 1600,
        "thumb_edge": 400,
        "view_bytes": 2 * 1024 * 1024,
        "thumb_bytes": 256 * 1024,
    }


# --------------------------------------------------------------------------- 칸
def test_a_full_gate_answers_busy_and_does_not_leak() -> None:
    async def run() -> list[str]:
        seen: list[str] = []
        gate = asyncio.Semaphore(1)
        async with improve_gate.held(gate, 1.0):
            try:
                async with improve_gate.held(gate, 0.05):
                    seen.append("held twice")
            except improve_gate.Busy:
                seen.append("busy")
        async with improve_gate.held(gate, 0.05):
            seen.append("held again")
        seen.append(f"free {gate._value}")
        return seen

    assert asyncio.run(run()) == ["busy", "held again", "free 1"]


def test_a_cancelled_wait_gives_the_slot_on() -> None:
    async def run() -> int:
        gate = asyncio.Semaphore(1)
        await gate.acquire()
        waiting = asyncio.ensure_future(improve_gate.call(gate, 5.0, lambda: 1))
        await asyncio.sleep(0.01)
        waiting.cancel()
        gate.release()
        await asyncio.sleep(0.01)
        return gate._value

    assert asyncio.run(run()) == 1


def test_the_gates_are_one_set_per_loop() -> None:
    async def sizes() -> tuple[int, int, int, int, bool]:
        first = improve_gate.gates()
        return (
            first.read._value,
            first.write._value,
            first.photo._value,
            first.upload._value,
            first is improve_gate.gates(),
        )

    assert asyncio.run(sizes()) == (2, 1, 2, 2, True)
    assert improve_gate.READERS + improve_gate.WRITERS + improve_gate.PHOTO_READERS == 5


# --------------------------------------------------------------------------- 계약 맞댐
def test_store_shapes_fill_the_service_protocols() -> None:
    def _row(row: improve_store.IndexRow) -> improve_report.ReportRow:
        return row

    def _card(card: improve_store.Card) -> improve_report.ReportRow:
        return card

    assert callable(_row) and callable(_card)
    assert improve_store.AROUND_ITEMS == improve_around.AROUND_ITEMS
    assert improve_store.AROUND_CHARS == improve_around.AROUND_CHARS
    assert [f.name for f in dataclasses.fields(improve_store.Around)] == [
        f.name for f in dataclasses.fields(improve_around.AroundNames)
    ]
