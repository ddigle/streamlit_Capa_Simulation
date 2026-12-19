# Purpose: 개선 카드 쓰기 · 읽기 창구(카드 · 사진 · 분류 · 그때 이름)를 새 서버에 둔다.

"""개선 카드 창구(R1 ~ R14 — 앞머리 `/api/v1`).

**차례.** 쓰기는 `improve_gate.write_refusal` → (번호 경로) 메모리 요약으로 이른 주인 대조 → 본문
흘려 읽기 → 칸 → `write_gate.BOOK.run`(스레드 풀) 이다. 사진은 올리기 칸 안에서 본문을 읽고 검사한
뒤 쓰기 칸을 쥔다. `work` 가 카드를 다시 읽어 없음 · 숨김 · 주인을 정본으로 대 본다. 읽기는
`improve_gate.read_refusal` → 칸이다. S3 는 칸 안에서만 부른다.

**숨긴 카드.** 관리자가 아니면 카드 · 고치기 · 숨김 · 사진 경로가 모두 404 `gone` 이다(주인에게도).
관리자는 고치기 · 사진에서 200 `card_hidden` 을 받고, 되살린 뒤 고친다.

**사진 캐시.** 보통 사진은 `private, no-cache` + 강한 꼬리표 `"<번호>-<사진 칸>-<벌>"`(번호 ·
사진 칸은 다시 쓰지 않는다)이고, 권한 · 「그 카드의 지금 사진인가」 판정 뒤에만 `If-None-Match` 가
맞으면 304(사진 GET 0)다. 숨긴 카드 · 뺀 사진(관리자만 받는 것)은 `no-store` 에 꼬리표 · 304 가
없다.

**감사.** 쓰기 창구마다 성공 · 실패 한 줄(`data_improve_*` — 한 일 · 결과 · 바이트)이다. 제목 ·
글 · 분류 이름 · 쓴 사람 이름은 싣지 않는다. 등급 · 끄개 · 자리 · 칸 · 본문 꼴 거절은
줄이 없다(등급은 `grades.require` 가 따로 남긴다). 같은 열쇠로 다시 낸 답은 줄을 더하지 않는다.
"""

from __future__ import annotations

import dataclasses
import math
import re
from collections.abc import Callable, Mapping
from datetime import date
from typing import Any, Final, Literal

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import improve_gate, write_gate
from capa_simulation.io import improve_jpeg, improve_store
from capa_simulation.services import improve_around, improve_range
from capa_simulation.services.korean_particle import with_object_particle

Work = Callable[[], tuple[int, dict[str, Any]]]

_DAY: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
PHOTO_CACHE_CONTROL: Final = "private, no-cache"
PHOTO_NO_STORE: Final = "no-store"
PHOTO_SECURITY: Final = "sandbox; default-src 'none'"
SIDES: Final = ("before", "after")
SIZES: Final = ("v", "t")

CREATED_TEXT: Final = "개선 카드를 저장했습니다"
EDITED_TEXT: Final = "고쳤습니다"
HIDDEN_TEXT: Final = "숨겼습니다"
RESTORED_TEXT: Final = "되살렸습니다"
PHOTO_ADDED_TEXT: Final = "사진을 올렸습니다"
PHOTO_REMOVED_TEXT: Final = "사진을 뺐습니다"
PHOTO_RESTORED_TEXT: Final = "사진을 되살렸습니다"
CATEGORIES_TEXT: Final = "분류 목록을 저장했습니다"


def purged_text(no: int) -> str:
    card = with_object_particle(f"카드 {no}")
    return f"{card} 영구히 지웠습니다"


def purge_line(no: int, objects: int, photos: int) -> str:
    card = with_object_particle(f"카드 {no}")
    return f"{card} 영구히 지웁니다 — 객체 {objects}개 · 사진 {photos}장"


# --- JSON ----------------------------------------------------------------------------------
def _iso(day: date | None) -> str | None:
    return None if day is None else day.isoformat()


def _refs(no: int, pids: tuple[int, ...]) -> list[dict[str, Any]]:
    return [
        {
            "pid": pid,
            "view": improve_gate.photo_url(no, pid, "v"),
            "thumb": improve_gate.photo_url(no, pid, "t"),
        }
        for pid in pids
    ]


@dataclasses.dataclass(frozen=True)
class Viewer:
    """카드 JSON 을 짓는 사람 쪽 값 — 요청마다 루프에서 한 번 읽는다."""

    today: date
    key: str | None
    can: improve_gate.Can
    # 뺀 사진 · 숨긴 카드를 보는 등급(끄개 · 자리와 무관 — 단추 판정 `can` 과 따로).
    manager: bool


def viewer() -> Viewer:
    from capa_simulation.auth import request_context

    who = improve_gate.writer()
    return Viewer(
        improve_gate.today(),
        None if who is None else who.key,
        improve_gate.can(),
        request_context.screen_allowed("improve.manage"),
    )


def card_json(card: improve_store.Card, seen: Viewer) -> dict[str, Any]:
    """카드 한 장(`frontend/src/improve/types.ts` 의 `ImproveCard`) — 뺀 사진은 관리자에게만
    싣는다."""
    mine = seen.key is not None and card.owner == seen.key
    can = seen.can
    hands = can["write"] and (mine or can["manage"])
    shown = not card.hidden
    return {
        "no": card.no,
        "rev": card.rev,
        "floor": card.floor,
        "floor_label": improve_gate.floor_label(card.floor),
        "x": card.x,
        "y": card.y,
        "canvas": {"w": card.canvas_w, "h": card.canvas_h},
        "around": {
            "zones": list(card.around.zones),
            "bays": list(card.around.bays),
            "units": list(card.around.units),
            "columns": list(card.around.columns),
        },
        "around_day": _iso(card.around_day),
        "place": card.place,
        "title": card.title,
        "text": card.text,
        "cat": card.cat,
        "before": _iso(card.before),
        "after": _iso(card.after),
        "state": improve_range.state_on(card, seen.today),
        "photos": {
            "before": _refs(card.no, card.photos_before),
            "after": _refs(card.no, card.photos_after),
        },
        "removed": (
            [
                {**_refs(card.no, (item.pid,))[0], "side": item.side, "rev": item.rev}
                for item in card.removed
            ]
            if seen.manager
            else []
        ),
        "author": card.author,
        "mine": mine,
        "at": card.at,
        "hidden": None if card.hidden_at is None else {"at": card.hidden_at},
        "can": {
            "edit": hands and shown,
            "hide": hands and shown,
            "restore": can["manage"] and card.hidden,
            "purge": can["manage"] and card.hidden,
            "photo": hands and shown,
            "restore_photo": can["manage"] and shown and bool(card.removed),
        },
    }


def categories_json(book: improve_store.CategoryBook) -> dict[str, Any]:
    """분류 목록(`frontend/src/improve/types.ts` 의 `ImproveCategoriesAnswer`)."""
    return {
        "rev": book.rev,
        "items": [improve_gate.category_json(item) for item in book.items],
        "can": {"edit": improve_gate.can()["categories"]},
    }


def _ver(store: improve_store.ImproveStore) -> int | None:
    """메모리 요약의 `ver` — 저장소 물러남을 다시 보지 않는다. 쓰기가 들어간 뒤 같은 쓰기의 요약
    쓰기가 실패해 물러남이 걸려도 성공한 쓰기를 실패 답으로 바꾸지 않는다(같은 열쇠로 다시 보내면
    장부가 답을 되풀이한다). 요약을 아직 한 번도 읽지 못했으면 None 이다."""
    index = store.memory_index()
    return None if index is None else index.ver


def _done(text: str, store: improve_store.ImproveStore, **extra: Any) -> tuple[int, dict[str, Any]]:
    return 200, {
        **extra,
        "ver": _ver(store),
        "notices": [improve_gate.notice("IM-05", text)],
        "beside": None,
    }


# --- 감사 ----------------------------------------------------------------------------------
def _card_target(no: int | None) -> dict[str, str]:
    return {"type": "improve_card", "id": "new" if no is None else str(no)}


def _result_of(error: Exception) -> str | None:
    """실패의 결과 낱말 — 꼴 거절은 None(줄 없음)."""
    if isinstance(error, improve_store.BadValue):
        return None
    if isinstance(error, improve_store.Conflict):
        return "conflict"
    if isinstance(error, improve_store.Refused | improve_jpeg.JpegRefused):
        return "refused"
    return "fail"


def _record(
    event: str,
    target: Mapping[str, str],
    result: str,
    *,
    act: str | None = None,
    written: int | None = None,
    objects: int | None = None,
) -> None:
    from capa_simulation.audit import recorder

    det: dict[str, object] = {"result": result}
    if act is not None:
        det["act"] = act
    if written is not None:
        det["bytes"] = written
    if objects is not None:
        det["objects"] = objects
    recorder.record(event, out="success" if result == "ok" else "fail", tgt=dict(target), det=det)


def _card_bytes(card: improve_store.Card) -> int:
    return len(improve_store.card_bytes(card))


class _Stop(Exception):
    """`work` 안에서 끊는 답 — 줄을 남길지는 `result`."""

    def __init__(self, status: int, payload: dict[str, Any], result: str | None) -> None:
        super().__init__(status)
        self.status = status
        self.payload = payload
        self.result = result


def _audited(event: str, act: str | None, no: int | None, run: Work) -> Work:
    """`run` 의 실패를 봉투로 옮기고 감사 한 줄을 남기는 `work`(성공 줄은 `run` 이 남긴다)."""

    def work() -> tuple[int, dict[str, Any]]:
        from capa_simulation.api.space_editor import SpaceRequestError

        try:
            return run()
        except _Stop as stop:
            if stop.result is not None:
                _record(event, _card_target(no), stop.result, act=act)
            return stop.status, stop.payload
        except SpaceRequestError as error:
            _record(event, _card_target(no), "fail", act=act)
            return error.status, {"error": error.code, "message": error.message}
        except (improve_store.ImproveError, improve_jpeg.JpegRefused) as error:
            result = _result_of(error)
            if result is not None:
                _record(event, _card_target(no), result, act=act)
            return improve_gate.error_parts(error)

    return work


# --- 카드 대조(정본 — `work` 안) --------------------------------------------------------------
def _grade_stop(action: str) -> _Stop | None:
    refused = write_gate.grade_refusal(action)
    if refused is None:
        return None
    code, text = refused
    payload = {
        "error": code,
        "message": text,
        "notices": [write_gate.notice("warning", text)],
    }
    return _Stop(403, payload, None)


def _checked(
    store: improve_store.ImproveStore,
    no: int,
    who: improve_store.Writer,
    *,
    keep_hidden: bool = False,
) -> improve_store.Card:
    """고칠 카드 — 없음 · 지움은 `Gone`, 숨김은 관리자에게 `card_hidden`(밖은 `Gone`), 남의 카드는
    관리자 등급 벽. `keep_hidden` 이면 숨긴 카드를 관리자에게 그대로 준다(숨김 다시 누름)."""
    from capa_simulation.auth import request_context

    card = store.read_card(no)
    if card.hidden:
        if not request_context.screen_allowed("improve.manage"):
            raise improve_store.Gone()
        if not keep_hidden:
            status, payload = improve_gate.refused_payload("card_hidden")
            raise _Stop(status, payload, "refused")
    if card.owner != who.key:
        stop = _grade_stop("improve.manage")
        if stop is not None:
            raise stop
    return card


# --- 입력 꼴 -------------------------------------------------------------------------------
def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _whole(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _day(value: object) -> date | None:
    """`YYYY-MM-DD` → 날짜. 꼴이 아니면 `ValueError`."""
    if not isinstance(value, str) or not _DAY.fullmatch(value):
        raise ValueError("날짜 꼴이 아니다")
    return date.fromisoformat(value)


def _optional_day(value: object) -> date | None:
    return None if value is None else _day(value)


def _title(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("제목")
    title = value.strip()
    if not title or len(title) > improve_store.TITLE_MAX:
        raise ValueError("제목")
    return title


def _text(value: object) -> str:
    if not isinstance(value, str) or len(value) > improve_store.TEXT_MAX:
        raise ValueError("글")
    return value


def _cat(value: object) -> int | None:
    if value is None:
        return None
    number = _whole(value)
    if number is None:
        raise ValueError("분류")
    return number


def _coord(value: object) -> float:
    number = _number(value)
    if number is None or not 0.0 <= number <= improve_store.COORD_MAX:
        raise ValueError("좌표")
    return number


# --- 공용 흐름 -----------------------------------------------------------------------------
def _path_number(request: Request, name: str) -> int:
    return int(request.path_params[name])


def _early_owner(no: int) -> JSONResponse | None:
    """본문을 읽기 전 메모리 요약만으로 남의 카드를 끊는다(S3 0). 줄이 없거나 숨김이면 넘긴다."""
    held_store = improve_store.store()
    index = None if held_store is None else held_store.memory_index()
    row = None if index is None else index.row(no)
    who = improve_gate.writer()
    if row is None or row.hidden or who is None or row.owner == who.key:
        return None
    return improve_gate.manage_refusal()


async def _booked(request: Request, work: Work) -> JSONResponse:
    status, payload, replayed = await run_in_threadpool(
        write_gate.BOOK.run,
        write_gate.caller_scope(request),
        write_gate.idempotency_key(request),
        work,
    )
    data = dict(payload)
    data["replayed"] = replayed
    return improve_gate.respond(status, data)


Build = Callable[[dict[str, Any]], Work]


def _unknown_writer() -> JSONResponse | None:
    """판정을 지난 신원이 쓴 사람 열쇠로 바뀌지 않으면(loginid 꼴 밖) 401."""
    if improve_gate.writer() is not None:
        return None
    return write_gate.answer(401, None, error=improve_gate.LOGIN, message=improve_gate.LOGIN_TEXT)


async def _gated(
    request: Request, make: Callable[[], Build], *, no: int | None = None, body: bool = True
) -> JSONResponse:
    """판정 뒤 — 이른 주인 대조 → 본문 흘려 읽기 → 쓰기 칸 → 열쇠 장부(스레드 풀). 본문은 칸
    밖에서 다 읽는다 — 느리게 흘리는 손님이 쓰기 칸(S3 몫)을 쥐고 다른 쓰기를 `busy` 로 막지
    않게."""
    unknown = _unknown_writer()
    if unknown is not None:
        return unknown
    if no is not None:
        early = _early_owner(no)
        if early is not None:
            return early
    build = make()
    try:
        payload = await improve_gate.read_json(request) if body else {}
        work = build(payload)
        async with improve_gate.held(improve_gate.gates().write, improve_gate.WRITE_WAIT):
            return await _booked(request, work)
    except (improve_gate.Busy, improve_gate.BodyRefused) as error:
        return improve_gate.refusal_for(error)


async def _write(
    request: Request,
    action: str,
    make: Callable[[], Build],
    *,
    no: int | None = None,
    body: bool = True,
) -> JSONResponse:
    """JSON 쓰기 한 번 — 판정(`write_refusal`)을 지나면 `_gated`."""
    refused = improve_gate.write_refusal(action)
    if refused is not None:
        return refused
    return await _gated(request, make, no=no, body=body)


# --- R1 카드 -------------------------------------------------------------------------------
async def card_route(request: Request) -> JSONResponse:
    """GET /improve/cards/{no} — 숨긴 카드는 관리자 밖 404."""
    from capa_simulation.auth import request_context

    refused = improve_gate.read_refusal()
    if refused is not None:
        return refused
    no = _path_number(request, "no")
    store = improve_gate.the_store()
    seen = viewer()

    def read() -> tuple[improve_store.Card, int | None]:
        card = store.read_card(no)
        return card, _ver(store)

    try:
        card, ver = await improve_gate.call(improve_gate.gates().read, improve_gate.READ_WAIT, read)
    except (improve_store.ImproveError, improve_gate.Busy) as error:
        return improve_gate.refusal_for(error)
    if card.hidden and not request_context.screen_allowed("improve.manage"):
        return improve_gate.refusal_for(improve_store.Gone())
    return write_gate.answer(200, {"card": card_json(card, seen), "ver": ver})


# --- R2 새 카드 ----------------------------------------------------------------------------
@dataclasses.dataclass(frozen=True)
class _NewCard:
    floor: str
    x: float
    y: float
    asof: date | None
    title: str
    text: str
    cat: int | None
    before: date | None


def _new_card(body: Mapping[str, Any]) -> _NewCard:
    from capa_simulation.services.fab_layout import floor_from_param

    floor = body.get("floor")
    if not isinstance(floor, str) or floor_from_param(floor) is None:
        raise improve_gate.bad_body()
    try:
        return _NewCard(
            floor=floor,
            x=_coord(body.get("x")),
            y=_coord(body.get("y")),
            asof=_optional_day(body.get("asof")),
            title=_title(body.get("title")),
            text=_text(body.get("text", "")),
            cat=_cat(body.get("cat")),
            before=_optional_day(body.get("before")),
        )
    except ValueError:
        raise improve_gate.bad_body() from None


def _create_work() -> Build:
    store = improve_gate.the_store()
    seen = viewer()
    who = improve_gate.writer()
    assert who is not None

    def build(body: dict[str, Any]) -> Work:
        draft = _new_card(body)
        return _audited("data_improve_card", "create", None, lambda: run(draft))

    def run(draft: _NewCard) -> tuple[int, dict[str, Any]]:
        from capa_simulation.api import improve_plan

        problem = improve_range.check_dates(draft.before, None, seen.today, has_after_photo=False)
        if problem is not None:
            status, payload = improve_gate.refused_payload(
                problem.code, field=problem.field, text=problem.text
            )
            raise _Stop(status, payload, "refused")
        assert draft.before is not None
        plan = improve_plan.floor_plan(draft.floor, draft.asof or seen.today)
        if plan is None or improve_around.off_plan(plan, draft.x, draft.y) is not None:
            status, payload = improve_gate.refused_payload("off_plan", field="floor")
            raise _Stop(status, payload, "refused")
        names = improve_around.around_of(plan, draft.x, draft.y)
        card = store.create_card(
            improve_store.CardDraft(
                floor=draft.floor,
                x=draft.x,
                y=draft.y,
                canvas_w=plan.canvas_w,
                canvas_h=plan.canvas_h,
                around=improve_store.Around(**dataclasses.asdict(names)),
                around_day=plan.day,
                title=draft.title,
                text=draft.text,
                cat=draft.cat,
                before=draft.before,
            ),
            who=who,
        )
        _record(
            "data_improve_card",
            _card_target(card.no),
            "ok",
            act="create",
            written=_card_bytes(card),
        )
        return _done(CREATED_TEXT, store, card=card_json(card, seen))

    return build


async def create_route(request: Request) -> JSONResponse:
    """POST /improve/cards {floor, x, y, asof, title, text, cat, before}."""
    return await _write(request, "improve.write", _create_work)


# --- R3 고치기 -----------------------------------------------------------------------------
@dataclasses.dataclass(frozen=True)
class _Edit:
    rev: int
    change: improve_store.CardChange
    before_given: bool
    before: date | None


def _edit(body: Mapping[str, Any]) -> _Edit:
    rev = _whole(body.get("rev"))
    if rev is None:
        raise improve_gate.bad_body()
    try:
        title = _title(body["title"]) if "title" in body else None
        text = _text(body["text"]) if "text" in body else None
        cat = _cat(body.get("cat"))
        before = _optional_day(body.get("before"))
        after = _optional_day(body.get("after"))
    except ValueError:
        raise improve_gate.bad_body() from None
    change = improve_store.CardChange(
        title=title,
        text=text,
        set_cat="cat" in body,
        cat=cat,
        before=before,
        set_after="after" in body,
        after=after,
    )
    return _Edit(rev=rev, change=change, before_given="before" in body, before=before)


def _edit_work(no: int) -> Build:
    store = improve_gate.the_store()
    seen = viewer()
    who = improve_gate.writer()
    assert who is not None

    def build(body: dict[str, Any]) -> Work:
        asked = _edit(body)

        def run() -> tuple[int, dict[str, Any]]:
            card = _checked(store, no, who)
            if card.rev != asked.rev:
                raise improve_store.Conflict()
            first = asked.before if asked.before_given else card.before
            last = asked.change.after if asked.change.set_after else card.after
            problem = improve_range.check_dates(
                first, last, seen.today, has_after_photo=card.n_after > 0
            )
            if problem is not None:
                status, payload = improve_gate.refused_payload(
                    problem.code, field=problem.field, text=problem.text
                )
                raise _Stop(status, payload, "refused")
            new = store.edit_card(no, base_rev=asked.rev, change=asked.change, who=who)
            _record(
                "data_improve_card",
                _card_target(no),
                "ok",
                act="edit",
                written=_card_bytes(new),
            )
            return _done(EDITED_TEXT, store, card=card_json(new, seen))

        return _audited("data_improve_card", "edit", no, run)

    return build


async def edit_route(request: Request) -> JSONResponse:
    """PATCH /improve/cards/{no} {rev, title?, text?, cat?, before?, after?}."""
    no = _path_number(request, "no")
    return await _write(request, "improve.write", lambda: _edit_work(no), no=no)


# --- R4 · R5 숨김 · 되살림 -------------------------------------------------------------------
def _hide_work(no: int) -> Build:
    store = improve_gate.the_store()
    seen = viewer()
    who = improve_gate.writer()
    assert who is not None

    def run() -> tuple[int, dict[str, Any]]:
        card = _checked(store, no, who, keep_hidden=True)
        new = card if card.hidden else store.hide_card(no, who=who)
        written = 0 if new is card else _card_bytes(new)
        _record("data_improve_card", _card_target(no), "ok", act="hide", written=written)
        return _done(HIDDEN_TEXT, store, card=card_json(new, seen))

    return lambda _body: _audited("data_improve_card", "hide", no, run)


async def hide_route(request: Request) -> JSONResponse:
    """POST /improve/cards/{no}/hide — 본문 없음."""
    no = _path_number(request, "no")
    return await _write(request, "improve.write", lambda: _hide_work(no), no=no, body=False)


def _restore_work(no: int) -> Build:
    store = improve_gate.the_store()
    seen = viewer()
    who = improve_gate.writer()
    assert who is not None

    def run() -> tuple[int, dict[str, Any]]:
        old = store.read_card(no)
        new = store.restore_card(no, who=who)
        written = 0 if new.rev == old.rev else _card_bytes(new)
        _record("data_improve_card", _card_target(no), "ok", act="restore", written=written)
        return _done(RESTORED_TEXT, store, card=card_json(new, seen))

    return lambda _body: _audited("data_improve_card", "restore", no, run)


async def restore_route(request: Request) -> JSONResponse:
    """POST /improve/cards/{no}/restore — 관리자."""
    no = _path_number(request, "no")
    return await _write(request, "improve.manage", lambda: _restore_work(no), body=False)


# --- R6 · R7 영구 지우기 -------------------------------------------------------------------
async def purge_preview_route(request: Request) -> JSONResponse:
    """GET /improve/cards/{no}/purge_preview — 관리자. 숨기지 않은 카드는 200 `not_hidden`."""
    from capa_simulation.api import read_gate
    from capa_simulation.auth import grades

    refused = improve_gate.read_refusal()
    if refused is not None:
        return refused
    if read_gate.refused("improve.manage"):
        text = grades.refusal_text("improve.manage")
        return write_gate.answer(
            403, {"notices": [write_gate.notice("warning", text)]}, error="grade", message=text
        )
    no = _path_number(request, "no")
    store = improve_gate.the_store()
    try:
        plan = await improve_gate.call(
            improve_gate.gates().read, improve_gate.READ_WAIT, lambda: store.purge_plan(no)
        )
    except (improve_store.ImproveError, improve_gate.Busy) as error:
        return improve_gate.refusal_for(error)
    objects = len(plan.keys)
    return write_gate.answer(
        200,
        {
            "no": plan.no,
            "rev": plan.rev,
            "objects": objects,
            "photos": plan.photos,
            "line": purge_line(plan.no, objects, plan.photos),
        },
    )


def _purge_work(no: int, rev: int) -> Build:
    store = improve_gate.the_store()
    who = improve_gate.writer()
    assert who is not None
    target = _card_target(no)

    def run() -> tuple[int, dict[str, Any]]:
        try:
            objects = store.purge_card(no, expect_rev=rev, who=who)
        except (improve_store.ImproveError, improve_jpeg.JpegRefused) as error:
            result = _result_of(error)
            if result is not None:
                _record("data_improve_purge", target, result)
            return improve_gate.error_parts(error)
        _record("data_improve_purge", target, "ok", objects=objects)
        status, payload = _done(purged_text(no), store, no=no, objects=objects)
        payload.pop("beside")
        return status, payload

    return lambda _body: run


async def purge_route(request: Request) -> JSONResponse:
    """DELETE /improve/cards/{no}?rev=<미리 본 판> — 관리자."""
    no = _path_number(request, "no")
    refused = improve_gate.write_refusal("improve.manage")
    if refused is not None:
        return refused
    rev = request.query_params.get("rev", "")
    if not rev.isdigit() or not 1 <= int(rev) <= improve_store.NUMBER_MAX:
        return improve_gate.refusal_for(improve_gate.bad_query())
    return await _gated(request, lambda: _purge_work(no, int(rev)), body=False)


# --- R8 · R9 · R10 사진 --------------------------------------------------------------------
def _split(request: Request, size: int) -> int:
    raw = request.headers.get(improve_gate.SPLIT_HEADER, "").strip()
    if not raw.isdigit() or not 1 <= int(raw) < size:
        raise improve_gate.bad_body()
    return int(raw)


def _photo_refused(no: int, error: improve_jpeg.JpegRefused) -> JSONResponse:
    _record("data_improve_photo", _card_target(no), "refused", act="add")
    status, payload = improve_gate.error_parts(error)
    return improve_gate.respond(status, payload)


def _add_photo_work(no: int, side: Literal["before", "after"], view: bytes, thumb: bytes) -> Work:
    store = improve_gate.the_store()
    seen = viewer()
    who = improve_gate.writer()
    assert who is not None

    def run() -> tuple[int, dict[str, Any]]:
        _checked(store, no, who)
        card = store.add_photo(no, side, view=view, thumb=thumb, who=who, today=seen.today)
        written = len(view) + len(thumb) + _card_bytes(card)
        _record("data_improve_photo", _card_target(no), "ok", act="add", written=written)
        return _done(PHOTO_ADDED_TEXT, store, card=card_json(card, seen))

    return _audited("data_improve_photo", "add", no, run)


async def add_photo_route(request: Request) -> JSONResponse:
    """POST /improve/cards/{no}/photos?side= — 본문 = 화면용 JPEG + 미리보기 JPEG, 머리
    `X-Capa-Split` = 화면용 바이트 수."""
    no = _path_number(request, "no")
    refused = improve_gate.write_refusal("improve.write")
    if refused is not None:
        return refused
    side = request.query_params.get("side")
    if side not in SIDES:
        return improve_gate.refusal_for(improve_gate.bad_query())
    picked: Literal["before", "after"] = "before" if side == "before" else "after"
    unknown = _unknown_writer()
    if unknown is not None:
        return unknown
    early = _early_owner(no)
    if early is not None:
        return early
    try:
        async with improve_gate.held(improve_gate.gates().upload, improve_gate.UPLOAD_WAIT):
            raw = await improve_gate.read_bytes(request, limit=improve_gate.UPLOAD_MAX_BYTES)
            split = _split(request, len(raw))
            try:
                view = improve_jpeg.accept(
                    raw[:split],
                    max_edge=improve_store.VIEW_EDGE,
                    max_bytes=improve_store.VIEW_MAX_BYTES,
                )
                thumb = improve_jpeg.accept(
                    raw[split:],
                    max_edge=improve_store.THUMB_EDGE,
                    max_bytes=improve_store.THUMB_MAX_BYTES,
                )
            except improve_jpeg.JpegRefused as error:
                return _photo_refused(no, error)
            work = _add_photo_work(no, picked, view, thumb)
            scope = write_gate.caller_scope(request)
            key = write_gate.idempotency_key(request)
            status, payload, replayed = await improve_gate.call(
                improve_gate.gates().write,
                improve_gate.WRITE_WAIT,
                lambda: write_gate.BOOK.run(scope, key, work),
            )
    except (improve_gate.Busy, improve_gate.BodyRefused) as error:
        return improve_gate.refusal_for(error)
    data = dict(payload)
    data["replayed"] = replayed
    return improve_gate.respond(status, data)


def _remove_photo_work(no: int, pid: int) -> Build:
    store = improve_gate.the_store()
    seen = viewer()
    who = improve_gate.writer()
    assert who is not None

    def run() -> tuple[int, dict[str, Any]]:
        _checked(store, no, who)
        new = store.remove_photo(no, pid, who=who)
        _record(
            "data_improve_photo", _card_target(no), "ok", act="remove", written=_card_bytes(new)
        )
        return _done(PHOTO_REMOVED_TEXT, store, card=card_json(new, seen))

    return lambda _body: _audited("data_improve_photo", "remove", no, run)


async def remove_photo_route(request: Request) -> JSONResponse:
    """DELETE /improve/cards/{no}/photos/{pid} — 객체는 지우지 않고 뺀 사진으로 남긴다."""
    no = _path_number(request, "no")
    pid = _path_number(request, "pid")
    return await _write(
        request, "improve.write", lambda: _remove_photo_work(no, pid), no=no, body=False
    )


def _restore_photo_work(no: int, pid: int) -> Build:
    store = improve_gate.the_store()
    seen = viewer()
    who = improve_gate.writer()
    assert who is not None

    def run() -> tuple[int, dict[str, Any]]:
        _checked(store, no, who)
        new = store.restore_photo(no, pid, who=who, today=seen.today)
        _record(
            "data_improve_photo", _card_target(no), "ok", act="restore", written=_card_bytes(new)
        )
        return _done(PHOTO_RESTORED_TEXT, store, card=card_json(new, seen))

    return lambda _body: _audited("data_improve_photo", "restore", no, run)


async def restore_photo_route(request: Request) -> JSONResponse:
    """POST /improve/cards/{no}/photos/{pid}/restore — 관리자."""
    no = _path_number(request, "no")
    pid = _path_number(request, "pid")
    return await _write(request, "improve.manage", lambda: _restore_photo_work(no, pid), body=False)


# --- R11 사진 받기 -------------------------------------------------------------------------
async def photo_route(request: Request) -> Response:
    """GET /improve/photos/{no}/{pid}.{size}.jpg — 지금 사진만(뺀 사진 · 숨긴 카드는 관리자)."""
    from capa_simulation.auth import request_context

    refused = improve_gate.read_refusal()
    if refused is not None:
        return refused
    no = _path_number(request, "no")
    pid = _path_number(request, "pid")
    size = request.path_params["size"]
    if size not in SIZES:
        return improve_gate.refusal_for(improve_store.Gone())
    picked: improve_store.Size = "v" if size == "v" else "t"
    store = improve_gate.the_store()
    manage = request_context.screen_allowed("improve.manage")
    tag = photo_tag(no, pid, picked)
    asked = request.headers.get("if-none-match")

    def read() -> tuple[bool, bytes | None]:
        """(관리자만 받는 사진인가, 바이트 — 꼬리표가 맞으면 None)."""
        card = store.read_card(no)
        state = improve_store.photo_state(card, pid)
        if state is None or (not manage and (card.hidden or state == "removed")):
            raise improve_store.Gone()
        private = card.hidden or state == "removed"
        if not private and tag_matches(asked, tag):
            return False, None
        return private, store.read_photo(no, pid, picked)

    try:
        private, body = await improve_gate.call(
            improve_gate.gates().photo, improve_gate.PHOTO_WAIT, read
        )
    except (improve_store.ImproveError, improve_gate.Busy) as error:
        return improve_gate.refusal_for(error)
    if body is None:
        return Response(
            status_code=304, headers={"Cache-Control": PHOTO_CACHE_CONTROL, "ETag": tag}
        )
    cache = (
        {"Cache-Control": PHOTO_NO_STORE}
        if private
        else {
            "Cache-Control": PHOTO_CACHE_CONTROL,
            "ETag": tag,
        }
    )
    return Response(
        body,
        media_type="image/jpeg",
        headers={
            **cache,
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": PHOTO_SECURITY,
        },
    )


def photo_tag(no: int, pid: int, size: improve_store.Size) -> str:
    """사진 한 벌의 강한 꼬리표 — 번호 · 사진 칸은 다시 쓰지 않아 바이트가 바뀌지 않는다."""
    return f'"{no}-{pid}-{size}"'


def tag_matches(asked: str | None, tag: str) -> bool:
    """`If-None-Match` 가 이 꼬리표를 품는가(쉼표 목록 · 약한 `W/` · `*`)."""
    if asked is None:
        return False
    parts = [part.strip() for part in asked.split(",")]
    return any(part == "*" or part.removeprefix("W/") == tag for part in parts)


# --- R12 · R13 분류 ------------------------------------------------------------------------
async def categories_route(request: Request) -> JSONResponse:
    """GET /improve/categories — 판이 하나도 없으면 씨앗으로 첫 판을 쓴다(감사 한 줄)."""
    del request
    refused = improve_gate.read_refusal()
    if refused is not None:
        return refused
    store = improve_gate.the_store()
    try:
        book = await improve_gate.call(
            improve_gate.gates().read,
            improve_gate.READ_WAIT,
            lambda: improve_gate.read_categories(store),
        )
    except (improve_store.ImproveError, improve_gate.Busy) as error:
        return improve_gate.refusal_for(error)
    return write_gate.answer(200, categories_json(book))


def _category_inputs(body: Mapping[str, Any]) -> tuple[int, list[improve_store.CategoryInput]]:
    rev = _whole(body.get("rev"))
    items = body.get("items")
    if rev is None or not isinstance(items, list):
        raise improve_gate.bad_body()
    made: list[improve_store.CategoryInput] = []
    for item in items:
        if not isinstance(item, dict):
            raise improve_gate.bad_body()
        ident = item.get("id")
        name = item.get("name")
        letter = item.get("letter")
        retired = item.get("retired", False)
        if (
            not (ident is None or _whole(ident) is not None)
            or not isinstance(name, str)
            or not isinstance(letter, str)
            or not isinstance(retired, bool)
        ):
            raise improve_gate.bad_body()
        made.append(improve_store.CategoryInput(ident, name, letter, retired))
    return rev, made


def _categories_work() -> Build:
    store = improve_gate.the_store()
    who = improve_gate.writer()
    assert who is not None

    def build(body: dict[str, Any]) -> Work:
        rev, items = _category_inputs(body)
        return lambda: run(rev, items)

    def run(rev: int, items: list[improve_store.CategoryInput]) -> tuple[int, dict[str, Any]]:
        target = {"type": "improve_categories", "id": str(rev)}
        try:
            book = store.write_categories(base_rev=rev, items=items, who=who)
        except (improve_store.ImproveError, improve_jpeg.JpegRefused) as error:
            result = _result_of(error)
            if result is not None:
                _record("data_improve_categories", target, result)
            return improve_gate.error_parts(error)
        written = len(improve_store._category_bytes(book.rev, book.items))
        _record(
            "data_improve_categories",
            {"type": "improve_categories", "id": str(book.rev)},
            "ok",
            written=written,
        )
        return _done(CATEGORIES_TEXT, store, categories=categories_json(book))

    return build


async def write_categories_route(request: Request) -> JSONResponse:
    """PUT /improve/categories {rev, items: [{id | null, name, letter, retired}]} — 관리자."""
    return await _write(request, "improve.categories", _categories_work)


# --- R14 그때 이름 미리 보기 ----------------------------------------------------------------
def _around_query(request: Request) -> tuple[str, float, float, date | None]:
    from capa_simulation.services.fab_layout import floor_from_param

    query = request.query_params
    floor = query.get("floor", "")
    if floor_from_param(floor) is None:
        raise improve_gate.bad_query()
    try:
        x = _coord(float(query.get("x", "")))
        y = _coord(float(query.get("y", "")))
        asof = _optional_day(query.get("asof") or None)
    except ValueError:
        raise improve_gate.bad_query() from None
    return floor, x, y, asof


async def around_route(request: Request) -> JSONResponse:
    """GET /improve/around?floor&x&y&asof — 그 점의 그때 이름(공식 도면 · S3 를 부르지 않음)."""
    from capa_simulation.api.space_editor import SpaceRequestError

    shut = improve_gate.closed()
    if shut is not None:
        return shut
    try:
        floor, x, y, asof = _around_query(request)
    except improve_gate.BodyRefused as error:
        return improve_gate.refusal_for(error)
    day = asof or improve_gate.today()

    def look() -> dict[str, Any]:
        from capa_simulation.api import improve_plan

        plan = improve_plan.floor_plan(floor, day)
        reason = improve_around.off_plan(plan, x, y)
        names = (
            improve_around.AroundNames((), (), (), ())
            if plan is None
            else improve_around.around_of(plan, x, y)
        )
        around = improve_store.Around(**dataclasses.asdict(names))
        return {
            "around": {
                "zones": list(names.zones),
                "bays": list(names.bays),
                "units": list(names.units),
                "columns": list(names.columns),
            },
            "place": improve_store.place_line(around),
            "around_day": (day if plan is None else plan.day).isoformat(),
            "off_plan": reason,
        }

    try:
        data = await run_in_threadpool(look)
    except SpaceRequestError as error:
        return write_gate.answer(error.status, None, error=error.code, message=error.message)
    return write_gate.answer(200, data)


ROUTES: Final = [
    Route("/improve/cards", create_route, methods=["POST"]),
    Route("/improve/cards/{no:int}", card_route, methods=["GET"]),
    Route("/improve/cards/{no:int}", edit_route, methods=["PATCH"]),
    Route("/improve/cards/{no:int}", purge_route, methods=["DELETE"]),
    Route("/improve/cards/{no:int}/hide", hide_route, methods=["POST"]),
    Route("/improve/cards/{no:int}/restore", restore_route, methods=["POST"]),
    Route("/improve/cards/{no:int}/purge_preview", purge_preview_route, methods=["GET"]),
    Route("/improve/cards/{no:int}/photos", add_photo_route, methods=["POST"]),
    Route("/improve/cards/{no:int}/photos/{pid:int}", remove_photo_route, methods=["DELETE"]),
    Route(
        "/improve/cards/{no:int}/photos/{pid:int}/restore", restore_photo_route, methods=["POST"]
    ),
    Route("/improve/photos/{no:int}/{pid:int}.{size}.jpg", photo_route, methods=["GET"]),
    Route("/improve/categories", categories_route, methods=["GET"]),
    Route("/improve/categories", write_categories_route, methods=["PUT"]),
    Route("/improve/around", around_route, methods=["GET"]),
]
