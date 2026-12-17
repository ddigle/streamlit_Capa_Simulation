# Purpose: 개선 카드 창구가 함께 쓰는 판정 차례 · S3 칸 · 본문 흘려 읽기 · 봉투 · 알림 글을 둔다.

"""개선 카드 창구의 공용 몫(쓰기 창구 `api/improve_view` · 보기 `api/improve_views`).

**판정 차례.** 쓰기는 끄개 off(404) → 끄개 read(403) → 신원(401) → 등급
(`write_gate.grade_refusal` — 403, 감사 한 줄) → 「구현 중」(403) → 저장 자리(off 404 · unset 503)
차례다. 등급을 「구현 중」 · 자리 앞에 두어, S3 가 없는 고정물에서도 관리자 몫 벽이 `grade` 로
잡힌다. 판정은 S3 를 부르지 않는다.

**칸.** S3 를 부르는 일은 루프 위 세마포어(읽기 · 쓰기 · 사진 받기)를 쥔 뒤에만 스레드 풀로 넘긴다.
JSON 쓰기 본문(상한 16 KiB)은 쓰기 칸을 쥐기 전에 다 읽는다 — 느리게 흘리는 손님이 칸을 쥐지 않게.
사진 올리기 본문 받기 · 검사는 따로 처리 칸을 쥔다(S3 밖). 칸은 마감 안에서 기다리고, 마감이 지나면
503 `busy` 다(올리기 칸이면 본문을 읽지 않는다). 칸은 이벤트 루프마다 한 벌이다.

**본문.** `Content-Length` 를 먼저 보고, 흘려 세며 읽어 상한을 넘는 순간 413 이다.

**글.** 거절 글 · 알림 글은 이 파일 한 곳에서 짓는다 — 화면은 글을 짓지 않는다.
"""

from __future__ import annotations

import asyncio
import json
import math
import threading
import weakref
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date
from typing import Any, Final, Literal, TypedDict, TypeVar

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from capa_simulation.api import write_gate
from capa_simulation.io import bucket_place, improve_jpeg, improve_store
from capa_simulation.services import fab_layout
from capa_simulation.services.floor_layout_mark import MARK_COLOR_KEYS

T = TypeVar("T")

# --- 거절 코드(봉투 `error`) ---------------------------------------------------------------
OFF: Final = "improve_off"
UNSET: Final = "improve_unset"
READ_ONLY: Final = "improve_read_only"
UNFINISHED: Final = "unfinished_hidden"
LOGIN: Final = "login_required"
BUSY: Final = "busy"
TOO_LARGE: Final = "too_large"
BAD_BODY: Final = "bad_body"
BAD_QUERY: Final = "bad_query"
STALE: Final = "stale"

# --- 크기 · 칸 · 기다림 ----------------------------------------------------------------------
BODY_MAX_BYTES: Final = 16 * 1024
UPLOAD_MAX_BYTES: Final = improve_store.VIEW_MAX_BYTES + improve_store.THUMB_MAX_BYTES
ORIGINAL_MAX_BYTES: Final = 15 * 1024 * 1024
ORIGINAL_MAX_PIXELS: Final = 50_000_000
READERS: Final = 2
WRITERS: Final = 1
PHOTO_READERS: Final = 2
UPLOADERS: Final = 2
READ_WAIT: Final = 9.0
WRITE_WAIT: Final = 4.0
PHOTO_WAIT: Final = 9.0
UPLOAD_WAIT: Final = 4.0
BUSY_RETRY_SECONDS: Final = 2
SPLIT_HEADER: Final = "X-Capa-Split"

# 「구현 중」 멈춤 글의 화면 id — 개선 지도(첫 화면).
SCREEN: Final = "improve_map"

# --- 글 --------------------------------------------------------------------------------------
OFF_TEXT: Final = "개선 카드를 끈 서버입니다"
READ_ONLY_TEXT: Final = "개선 카드는 지금 보기만 됩니다"
PLACE_OFF_TEXT: Final = "개선 카드 저장소가 없는 서버입니다"
PLACE_UNSET_TEXT: Final = "개선 카드 저장소 설정이 맞지 않습니다"
LOGIN_TEXT: Final = "로그인한 사람만 씁니다"
BUSY_TEXT: Final = "개선 카드 창구가 붐빕니다 — 잠시 뒤 다시 시도하세요"
TOO_LARGE_TEXT: Final = "보낸 본문이 너무 큽니다"
BAD_BODY_TEXT: Final = "보낸 본문의 꼴이 맞지 않습니다"
BAD_QUERY_TEXT: Final = "주소 질의의 꼴이 맞지 않습니다"
CONFLICT_TEXT: Final = "그 사이 다른 사람이 고쳤습니다 — 다시 불러오세요"
STALE_TEXT: Final = "그 사이 카드가 바뀌었습니다 — 다시 불러오세요"
GONE_TEXT: Final = "없거나 지운 개선 카드입니다"
TOO_NEW_TEXT: Final = "새 판 꼴 카드라 보기만 됩니다"
UNREADABLE_TEXT: Final = "개선 카드 저장소를 읽지 못했습니다"
STORE_DOWN_TEXT: Final = "개선 카드 저장소가 지금 되지 않습니다 — 잠시 뒤 다시 시도하세요"

# 업무 거절(200) 글 — `improve_store.Refused` 와 창구가 내는 둘.
REFUSED_TEXTS: Final[Mapping[str, str]] = {
    "photos_full": "그쪽 사진은 3장까지입니다",
    "cat_unknown": "분류를 고르세요",
    "cat_name_blank": "분류 이름을 적으세요",
    "cat_letter_blank": "핀 글자를 적으세요",
    "cat_letter_dup": "다른 분류와 핀 글자가 겹칩니다",
    "cat_too_many": "분류는 40줄까지입니다",
    "not_hidden": "숨긴 카드만 영구히 지웁니다",
    "card_hidden": "숨긴 카드입니다 — 되살린 뒤 고치세요",
    "off_plan": "도면 안을 눌러 넣으세요",
}
HEIC_TEXT: Final = "HEIC 사진은 올리지 않습니다 — JPG · PNG 로 바꿔 올리세요"
FORMAT_TEXT: Final = "JPG · PNG 로 읽히지 않는 파일입니다(DRM · 파일 깨짐)"
SIZE_TEXT: Final = "사진 한 장은 15MB 까지입니다"
PIXELS_TEXT: Final = "사진 한 장은 5천만 화소까지입니다"
TOO_LARGE_AFTER_TEXT: Final = "줄인 사진이 너무 큽니다 — 다른 사진을 고르세요"
PARTIAL_TEXT: Final = "사진 {n}장을 올리지 못했습니다"
# 사진 꼴 거절 코드(`improve_jpeg.JpegCode`) → (알림 코드, 글).
PHOTO_REFUSALS: Final[Mapping[str, tuple[str, str]]] = {
    "heic": ("IM-01", HEIC_TEXT),
    "not_jpeg": ("IM-02", FORMAT_TEXT),
    "drm": ("IM-02", FORMAT_TEXT),
    "broken": ("IM-02", FORMAT_TEXT),
    "too_large": ("IM-03", TOO_LARGE_AFTER_TEXT),
    "too_wide": ("IM-03", TOO_LARGE_AFTER_TEXT),
}
# 날짜 거절 코드(`improve_range.DateProblem.code`) — 알림 IM-04.
DATE_CODES: Final = frozenset({"before_missing", "before_future", "after_no_photo", "after_early"})
# 거절 자료에 실어 응답 머리 `Retry-After` 로 옮기는 칸(봉투에는 싣지 않는다).
RETRY_KEY: Final = "_retry_after"


# --- 답 꼴 ---------------------------------------------------------------------------------
class Can(TypedDict):
    write: bool
    manage: bool
    categories: bool
    why: str | None


class StoreError(TypedDict):
    code: Literal["unreadable", "store_down", "too_new"]
    mark: str


class StoreJson(TypedDict):
    state: Literal["ready", "read", "off", "unset"]
    error: StoreError | None
    # 「데이터 Error」 표지가 설 때(읽기 실패 · 자리 unset)만 — 표지 둘째 칸(MARK_NEXT)과 짝 알림 글(까닭).
    next: str | None
    why: str | None


class CategoryJson(TypedDict):
    id: int
    name: str
    letter: str
    order: int
    retired: bool
    color: str


# --- S3 칸(루프마다 한 벌) ------------------------------------------------------------------
@dataclass(frozen=True)
class Gates:
    read: asyncio.Semaphore
    write: asyncio.Semaphore
    photo: asyncio.Semaphore
    upload: asyncio.Semaphore


class Busy(Exception):
    """칸 마감이 지남 — 503 `busy`(올리기 칸이면 본문을 읽지 않는다)."""


_GATES: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, Gates] = weakref.WeakKeyDictionary()
_GATES_LOCK: Final = threading.Lock()


def gates() -> Gates:
    """이 이벤트 루프의 칸 한 벌(시험은 요청마다 루프가 다를 수 있다)."""
    loop = asyncio.get_running_loop()
    with _GATES_LOCK:
        held_gates = _GATES.get(loop)
        if held_gates is None:
            held_gates = _GATES[loop] = Gates(
                read=asyncio.Semaphore(READERS),
                write=asyncio.Semaphore(WRITERS),
                photo=asyncio.Semaphore(PHOTO_READERS),
                upload=asyncio.Semaphore(UPLOADERS),
            )
    return held_gates


def _drop(gate: asyncio.Semaphore, waiter: asyncio.Future[bool]) -> None:
    """칸 기다림을 걷는다 — 이미 쥐었으면 놓는다."""

    def give_back(task: asyncio.Future[bool]) -> None:
        if not task.cancelled() and task.exception() is None:
            gate.release()

    if waiter.done():
        give_back(waiter)
    else:
        waiter.cancel()
        waiter.add_done_callback(give_back)


@asynccontextmanager
async def held(gate: asyncio.Semaphore, wait: float) -> AsyncIterator[None]:
    """`wait` 초 안에 칸을 쥐고 그 안을 돈다. 마감이 지나면 `Busy`(칸을 흘리지 않는다)."""
    waiter: asyncio.Future[bool] = asyncio.ensure_future(gate.acquire())
    try:
        done, _pending = await asyncio.wait({waiter}, timeout=wait)
    except BaseException:
        _drop(gate, waiter)
        raise
    if not done:
        _drop(gate, waiter)
        raise Busy()
    try:
        yield
    finally:
        gate.release()


async def call(gate: asyncio.Semaphore, wait: float, work: Callable[[], T]) -> T:
    """칸을 쥔 채 블로킹 일 하나를 스레드 풀에서 돌린다."""
    async with held(gate, wait):
        return await run_in_threadpool(work)


# --- 판정 ----------------------------------------------------------------------------------
def _warning(code: str, text: str, status: int) -> JSONResponse:
    """FL-03 알림을 실은 거절 봉투."""
    return write_gate.answer(
        status, {"notices": [write_gate.notice("warning", text)]}, error=code, message=text
    )


def _place_refusal(place: bucket_place.Place) -> JSONResponse | None:
    if place == "off":
        return write_gate.answer(404, None, error=OFF, message=PLACE_OFF_TEXT)
    if place == "unset":
        return write_gate.answer(503, None, error=UNSET, message=PLACE_UNSET_TEXT)
    return None


def closed() -> JSONResponse | None:
    """끄개 off → 404 `improve_off`."""
    if improve_store.switch() == "off":
        return write_gate.answer(404, None, error=OFF, message=OFF_TEXT)
    return None


def hidden() -> bool:
    """「구현 중」 동안 그 화면을 볼 등급이 아닌가(막으면 감사 한 줄)."""
    from capa_simulation import navigation
    from capa_simulation.api import read_gate

    return bool(navigation.IMPROVE_UNFINISHED) and read_gate.refused("screen.unfinished")


def unfinished_answer() -> JSONResponse:
    """403 `unfinished_hidden` — 숨긴 화면의 멈춤 글(`pending_view.stop_payload` 꼴)."""
    from capa_simulation.api import pending_view

    stopped = pending_view.stop_payload(SCREEN)
    return write_gate.answer(403, stopped, error=UNFINISHED, message=stopped["stop"]["text"])


def read_refusal() -> JSONResponse | None:
    """읽기 — 끄개 off → 「구현 중」 → 저장 자리."""
    shut = closed()
    if shut is not None:
        return shut
    if hidden():
        return unfinished_answer()
    return _place_refusal(bucket_place.place().state)


def _signed_in() -> bool:
    from capa_simulation.auth import request_context

    held_identity = request_context.current()
    return held_identity is not None and held_identity.identity is not None


def write_refusal(action: str) -> JSONResponse | None:
    """쓰기 — 끄개 off → 끄개 read → 신원 → 등급 → 「구현 중」 → 저장 자리(S3 를 부르지 않는다)."""
    shut = closed()
    if shut is not None:
        return shut
    if improve_store.switch() == "read":
        return _warning(READ_ONLY, READ_ONLY_TEXT, 403)
    if not _signed_in():
        return write_gate.answer(401, None, error=LOGIN, message=LOGIN_TEXT)
    refused = write_gate.grade_refusal(action)
    if refused is not None:
        return _warning(refused[0], refused[1], 403)
    if hidden():
        return unfinished_answer()
    return _place_refusal(bucket_place.place().state)


def manage_refusal() -> JSONResponse | None:
    """남의 카드 손대기 — 관리자 등급이 아니면 403(감사 한 줄)."""
    refused = write_gate.grade_refusal("improve.manage")
    return None if refused is None else _warning(refused[0], refused[1], 403)


def writer() -> improve_store.Writer | None:
    """검증된 신원의 쓴 사람(열쇠 · 보이는 이름). 신원이 없거나 loginid 꼴이 아니면 None."""
    from capa_simulation.auth import request_context

    held_identity = request_context.current()
    who = None if held_identity is None else held_identity.identity
    if who is None:
        return None
    try:
        return improve_store.writer_of(who.loginid, who.name)
    except ValueError:
        return None


def _write_block() -> str | None:
    """쓰기가 막힌 까닭 가운데 등급 앞의 것(끄개 · 자리 · 신원)."""
    word = improve_store.switch()
    if word == "off":
        return OFF_TEXT
    if word == "read":
        return READ_ONLY_TEXT
    place = bucket_place.place().state
    if place == "off":
        return PLACE_OFF_TEXT
    if place == "unset":
        return PLACE_UNSET_TEXT
    if not _signed_in():
        return LOGIN_TEXT
    return None


def can() -> Can:
    """화면 단추 판정(기록 없음 — `request_context.screen_allowed`)."""
    from capa_simulation.auth import grades, request_context

    block = _write_block()
    write = block is None and request_context.screen_allowed("improve.write")
    manage = block is None and request_context.screen_allowed("improve.manage")
    categories = block is None and request_context.screen_allowed("improve.categories")
    why = block if block is not None else None
    if why is None and not write:
        why = grades.refusal_text("improve.write")
    return Can(write=write, manage=manage, categories=categories, why=why)


def store_json(error: improve_store.ImproveError | None = None) -> StoreJson:
    """저장 상태 칸 — 자리 · 끄개 낱말과 읽기 실패(「데이터 Error」 표지). 표지가 서면(읽기 실패 · 자리 unset)
    둘째 칸 글 `next` 와 화면이 Alarm 에 올릴 까닭 `why` 를 함께 싣는다(UI-NTF-08)."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT

    word = improve_store.switch()
    place = bucket_place.place().state
    state: Literal["ready", "read", "off", "unset"]
    if word == "off" or place == "off":
        state = "off"
    elif place == "unset":
        state = "unset"
    elif word == "read":
        state = "read"
    else:
        state = "ready"
    failed: StoreError | None = None
    why: str | None = None
    if isinstance(error, improve_store.Unreadable):
        failed, why = StoreError(code="unreadable", mark=MARK_LABEL), UNREADABLE_TEXT
    elif isinstance(error, improve_store.StoreDown):
        failed, why = StoreError(code="store_down", mark=MARK_LABEL), STORE_DOWN_TEXT
    elif isinstance(error, improve_store.ReadOnly):
        failed, why = StoreError(code="too_new", mark=MARK_LABEL), TOO_NEW_TEXT
    elif state == "unset":
        why = PLACE_UNSET_TEXT
    return StoreJson(
        state=state, error=failed, next=None if why is None else MARK_NEXT, why=why
    )


def the_store() -> improve_store.ImproveStore:
    """저장 한 벌 — 판정(자리 ready) 뒤에만 부른다."""
    held_store = improve_store.store()
    if held_store is None:
        raise RuntimeError("개선 저장 자리가 ready 가 아니다")
    return held_store


# --- 본문 ----------------------------------------------------------------------------------
class BodyRefused(Exception):
    """본문 · 질의 꼴 거절(413 · 422)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message


def too_large() -> BodyRefused:
    return BodyRefused(413, TOO_LARGE, TOO_LARGE_TEXT)


def bad_body() -> BodyRefused:
    return BodyRefused(422, BAD_BODY, BAD_BODY_TEXT)


def bad_query() -> BodyRefused:
    return BodyRefused(422, BAD_QUERY, BAD_QUERY_TEXT)


def declared_over(request: Request, limit: int) -> bool:
    """머리 `Content-Length` 가 상한을 넘는가(읽지 않고 보는 값)."""
    declared = request.headers.get("content-length")
    return declared is not None and declared.strip().isdigit() and int(declared) > limit


async def read_bytes(request: Request, *, limit: int) -> bytes:
    """본문 바이트 — 머리 길이를 먼저 보고, 흘려 세며 읽어 넘는 순간 413."""
    if declared_over(request, limit):
        raise too_large()
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise too_large()
        chunks.append(chunk)
    return b"".join(chunks)


def _refuse_constant(_name: str) -> Any:
    raise ValueError("NaN · Infinity 는 받지 않는다")


async def read_json(request: Request, *, limit: int = BODY_MAX_BYTES) -> dict[str, Any]:
    """본문 JSON 객체 — 상한을 넘으면 413, JSON 객체가 아니면 422."""
    raw = await read_bytes(request, limit=limit)
    try:
        body = json.loads(raw.decode("utf-8"), parse_constant=_refuse_constant)
    except (ValueError, RecursionError):
        raise bad_body() from None
    if not isinstance(body, dict):
        raise bad_body()
    return body


# --- 봉투 · 알림 ---------------------------------------------------------------------------
def notice(code: str, text: str) -> dict[str, Any]:
    """알림 코드 하나의 사건 알림(알림창 · Alarm)."""
    return write_gate.notice("info", text, code=code)


def _alert_of(code: str) -> str:
    if code in DATE_CODES:
        return "IM-04"
    photo = PHOTO_REFUSALS.get(code)
    if photo is not None:
        return photo[0]
    return write_gate.FLASH_CODES["error"]


def _text_of(code: str) -> str:
    photo = PHOTO_REFUSALS.get(code)
    if photo is not None:
        return photo[1]
    return REFUSED_TEXTS[code]


def refused_payload(
    code: str, *, field: str | None = None, index: int | None = None, text: str | None = None
) -> tuple[int, dict[str, Any]]:
    """200 업무 거절 — 거절 칸 · 알림 · 칸 곁 거부 글. 글은 코드의 글(날짜는 `text` 로 받는다)."""
    shown = text if text is not None else _text_of(code)
    return 200, {
        "refusal": {"code": code, "text": shown},
        "notices": [notice(_alert_of(code), shown)],
        "beside": {"kind": "error", "text": shown, "field": field, "index": index},
        "replayed": False,
    }


def _failed(
    status: int, code: str, text: str, alert: str | None, **extra: Any
) -> tuple[int, dict[str, Any]]:
    data: dict[str, Any] = {"error": code, "message": text, **extra}
    if alert is not None:
        data["notices"] = [notice(alert, text)]
    return status, data


def error_parts(error: Exception) -> tuple[int, dict[str, Any]]:
    """예외 → (HTTP, 자료). 4xx · 5xx 자료는 `error` · `message` 를 싣는다(`respond` 가 봉투로
    옮긴다)."""
    flash = write_gate.FLASH_CODES
    if isinstance(error, Busy):
        return _failed(503, BUSY, BUSY_TEXT, None, **{RETRY_KEY: BUSY_RETRY_SECONDS})
    if isinstance(error, BodyRefused):
        return _failed(error.status, error.code, error.message, None)
    if isinstance(error, improve_jpeg.JpegRefused):
        return refused_payload(error.code, field="photo")
    if isinstance(error, improve_store.Refused):
        return refused_payload(error.refused, field=error.field, index=error.index)
    if isinstance(error, improve_store.Conflict):
        return _failed(409, "conflict", CONFLICT_TEXT, "IM-07")
    if isinstance(error, improve_store.Gone):
        return _failed(404, "gone", GONE_TEXT, flash["warning"])
    if isinstance(error, improve_store.ReadOnly):
        return _failed(409, "too_new", TOO_NEW_TEXT, flash["warning"])
    if isinstance(error, improve_store.StoreDown):
        wait = max(1, math.ceil(error.retry_after))
        return _failed(503, "store_down", STORE_DOWN_TEXT, flash["error"], **{RETRY_KEY: wait})
    if isinstance(error, improve_store.BadValue):
        return _failed(422, BAD_BODY, BAD_BODY_TEXT, None, field=error.field)
    if isinstance(error, improve_store.ImproveError):
        return _failed(503, "unreadable", UNREADABLE_TEXT, "IM-08")
    raise error


def respond(status: int, payload: Mapping[str, Any]) -> JSONResponse:
    """(HTTP, 자료) → 봉투. 자료의 `error` · `message` 는 봉투로, 다시 시도 초는 머리로 옮긴다."""
    data = dict(payload)
    code = data.pop("error", None)
    message = data.pop("message", None)
    retry = data.pop(RETRY_KEY, None)
    response = write_gate.answer(
        status, data if code is None or data else None, error=code, message=message
    )
    if retry is not None:
        response.headers["Retry-After"] = str(retry)
    return response


def refusal_for(error: Exception) -> JSONResponse:
    """`ImproveError` · `JpegRefused` · `Busy` · `BodyRefused` → 거절 표의 봉투(감사는 부르는
    쪽)."""
    return respond(*error_parts(error))


def photo_notices() -> dict[str, dict[str, Any]]:
    """화면 사진 준비의 거절 알림 꼴(일곱 칸) — `partial` 글의 「{n}」 은 화면이 장 수로 바꾼다."""
    return {
        "heic": notice("IM-01", HEIC_TEXT),
        "format": notice("IM-02", FORMAT_TEXT),
        "unreadable": notice("IM-02", FORMAT_TEXT),
        "size": notice("IM-03", SIZE_TEXT),
        "pixels": notice("IM-03", PIXELS_TEXT),
        "too_large_after": notice("IM-03", TOO_LARGE_AFTER_TEXT),
        "partial": notice("IM-06", PARTIAL_TEXT),
    }


def limits_json() -> dict[str, int]:
    """화면이 넘겨 쓰는 상한."""
    return {
        "title": improve_store.TITLE_MAX,
        "text": improve_store.TEXT_MAX,
        "photos_per_side": improve_store.PHOTOS_PER_SIDE,
        "original_bytes": ORIGINAL_MAX_BYTES,
        "original_pixels": ORIGINAL_MAX_PIXELS,
        "view_edge": improve_store.VIEW_EDGE,
        "thumb_edge": improve_store.THUMB_EDGE,
        "view_bytes": improve_store.VIEW_MAX_BYTES,
        "thumb_bytes": improve_store.THUMB_MAX_BYTES,
    }


def category_json(item: improve_store.Category) -> CategoryJson:
    """분류 한 줄 — 색은 id 로 짓는다(차례 · 숨김이 바뀌어도 핀 색이 그대로)."""
    return CategoryJson(
        id=item.id,
        name=item.name,
        letter=item.letter,
        order=item.order,
        retired=item.retired,
        color=MARK_COLOR_KEYS[(item.id - 1) % len(MARK_COLOR_KEYS)],
    )


def read_categories(store: improve_store.ImproveStore) -> improve_store.CategoryBook:
    """분류 판 — 씨앗으로 첫 판을 썼으면 감사 한 줄(시스템 행위자)."""
    from capa_simulation.audit import recorder

    book = store.read_categories()
    if book.seeded:
        with recorder.as_system():
            recorder.record(
                "data_improve_categories",
                tgt={"type": "improve_categories", "id": str(book.rev)},
                det={"result": "ok", "bytes": book.seed_bytes},
            )
    return book


def photo_url(no: int, pid: int, size: improve_store.Size) -> str:
    """사진 주소(앞머리 `/api/v1` 을 뺀 꼴 — 화면이 앞에 붙인다)."""
    return f"/improve/photos/{no}/{pid}.{size}.jpg"


def floor_label(word: str) -> str:
    """층 낱말 → 화면 층 이름(「C1 2F」). 모르는 낱말은 그대로."""
    key = fab_layout.floor_from_param(word)
    return word if key is None else fab_layout.floor_label(key)


def today() -> date:
    """요청의 업무 오늘."""
    from capa_simulation.api.app import business_today

    return business_today()
