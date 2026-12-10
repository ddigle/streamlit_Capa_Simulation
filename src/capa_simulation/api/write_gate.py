# Purpose: 새 서버 쓰기 창구의 같은 요청 · 같은 본문 거름 · 본문 읽기 · 결과 알림 꼴을 한 곳에 둔다.

"""쓰기 창구 공용 몫.

- **같은 요청 거름.** 화면은 쓰기마다 `Idempotency-Key` 머리를 싣는다(폼 한 세대 · 누름 하나에 열쇠
  하나). 같은 열쇠(같은 탭 표지 · 같은 경로)가 다시 오면 쓰지 않고 첫 응답을 그대로 돌려준다 — 지금
  화면의 `write_guard.write_once`(세대 + 입력 지문 + 세션 잠금)가 막던 빠른 두 번 누름이다. 첫
  요청이 아직 도는 사이 둘째가 오면 첫 요청이 끝날 때까지 기다렸다 같은 답을 받는다. 첫 요청이
  예외나 거절(4xx · 5xx, 또는 200 답의 업무 거절 칸 `refusal` · `refused` — `refused_answer`)로
  끝나면 열쇠를 지워 같은 열쇠로 다시 보내면 다시 시도한다(쓴 답만 남긴다). 열쇠는 10분 ·
  2,048개까지 메모리에만 둔다(서버를 다시 띄우면 사라진다 — 그 사이 다시 보낸 누름은 새 쓰기다).
- **같은 본문 거름**(`once_per_body` — 덧붙이는 쓰기: 복제 · 파생 · 연도 Shift · 기준선 · 신규
  리비전 저장). 화면이 누름마다 새 열쇠를 싣는 창구라 열쇠 거름은 둘째 요청을 거르지 못한다. 그래서
  지금 `write_once` 의 입력 지문 몫을 (사람 · 탭 · 경로, 질의 + 본문 지문)으로 한다 — 같은 본문이 첫
  요청이 도는 사이에 오면 기다렸다 첫 답을 받고, 첫 답이 끝난 뒤 `SAME_BODY_SECONDS` 안에 오면 쓰지
  않고 첫 답을 받는다. 창은 지금 앱의 세대가 첫 쓰기의 뒷정리에서 바뀌기까지의 몫이라
  짧다(`write_guard.save_once` 의 `TRAILING_PRESS_SECONDS` 와 같은 값) — 창 밖 같은 본문(다시 불러와
  고친 뒤 같은 이름 · 메모로 누른 저장)은 새 쓰기이고 저장소의 이름 유일 · 본 최신 대조가 받는다.
  쓴 답(새로 선 것을 실은 답 — `written_answer`)만 남긴다 — 거절 · 「바뀐 것 없음」 은 남기지
  않는다. 같은 사람 · 탭이 덧붙인 것을 없애거나 바꾸는 쓰기(지우기 · 보관 · 되살리기 · 이름 바꾸기 ·
  공식 지정 — 쓰기 장부의 `TAB_SLOTS`)를 마치면 그 탭의 끝난 칸을 비운다(`tab_wrote`). 다른 덧붙임 ·
  설정 저장은 비우지 않아 그 뒤 창 안 같은 본문은 첫 답이다. 서버 편집본 손(적용 · 버리기)은
  쓰기가 아니다.
- **결과 알림.** 쓰기 응답은 화면이 알림 칸에 넣을 사건 알림(`notices` — 등록부 코드 · 단계 · 짧은
  글 · 전문)과 그 자리 곁에 그릴 한 줄(`beside` — 경고 · 오류만)을 싣는다. 글은 서버가 짓는다(결정
  4). 코드는 지금 `flash.queue_flash` 와 같다(성공 FL-01 · 경고 FL-03 · 실패 FL-04).
- 본문은 JSON 객체 하나 · 64KB 까지다.
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
import uuid
import weakref
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse

IDEMPOTENCY_HEADER: Final = "idempotency-key"
_KEY_PATTERN: Final = re.compile(r"[A-Za-z0-9_.:-]{8,128}")
KEEP_SECONDS: Final = 600.0
KEEP_COUNT: Final = 2048
WAIT_SECONDS: Final = 60.0
BODY_LIMIT: Final = 64 * 1024
# 같은 본문 거름의 창(첫 답이 끝난 뒤) — 지금 `write_guard.TRAILING_PRESS_SECONDS`(가장 긴 더블클릭
# 간격에 회차 한 번의 여유)와 같은 값 · 같은 뜻.
SAME_BODY_SECONDS: Final = 1.0
# 같은 본문 거름이 한 이벤트 루프에서 함께 뜨는 지문 수 — 풀린 JSON 이 하나만 살아 있게(지문을 루프
# 위에서 하나씩 뜨던 때와 같은 메모리 몫).
PRINT_SLOTS: Final = 1
# 같은 본문 둘째 요청이 첫 답을 루프 위에서 기다리며 묻는 간격(스레드 칸을 쥐지 않는다).
WAIT_POLL_SECONDS: Final = 0.02
# 200 답이 업무 거절을 싣는 칸 — 값이 글이나 dict 이면 거절이다(`"refused": 0` · `"refusal": None`
# 은 거절이 아니다).
REFUSAL_FIELDS: Final = ("refusal", "refused")
# 덧붙이는 쓰기의 쓴 답이 새로 선 것을 싣는 칸 — 새 리비전 id(복제 · 파생 · 연도 Shift · 신규 리비전
# 저장) · 기준선(기준선 저장). 「바뀐 것 없음」(`"saved": False`) 답에는 없다.
WRITTEN_FIELDS: Final = ("revision_id", "baseline")

# 지금 `alerts.FLASH_CODES` 와 같은 갈래 → 코드.
FLASH_CODES: Final = {"success": "FL-01", "info": "FL-02", "warning": "FL-03", "error": "FL-04"}


class BodyError(Exception):
    """본문을 읽을 수 없다 — 창구가 그대로 상태 · 코드 · 글로 낸다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


async def json_body(request: Request) -> dict[str, Any]:
    """본문 JSON 객체(비면 빈 dict)."""
    raw = await request.body()
    if len(raw) > BODY_LIMIT:
        raise BodyError(413, "too_large", "보낸 글이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise BodyError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise BodyError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


def idempotency_key(request: Request) -> str | None:
    """머리 열쇠가 꼴에 맞으면 그 값, 없거나 꼴 밖이면 None(거르지 않고 쓴다)."""
    raw = request.headers.get(IDEMPOTENCY_HEADER)
    if raw is None:
        return None
    value = raw.strip()
    return value if _KEY_PATTERN.fullmatch(value) else None


def caller_tab() -> tuple[str, str]:
    """지금 요청의 (신원 — 있으면, 탭 표지) — 요청 밖이면 둘 다 빈 글."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    if held is None:
        return "", ""
    return (held.identity.loginid if held.identity is not None else ""), held.tab or ""


def caller_scope(request: Request) -> str:
    """열쇠를 가르는 자리 — 신원(있으면) · 탭 표지 · 경로 · 방법."""
    who, tab = caller_tab()
    return f"{who}|{tab}|{request.method}|{request.url.path}"


def _answer_places(payload: Any) -> tuple[Mapping[str, Any], ...]:
    """답의 칸 자리 — 자료 dict 또는 응답(`Response` — 본문 JSON 을 읽는다)의 맨 위와, 봉투면
    `data`. 읽을 수 없으면 비었다."""
    body = payload
    raw = getattr(payload, "body", None)
    if isinstance(raw, bytes | bytearray | memoryview):
        try:
            body = json.loads(bytes(raw))
        except ValueError:
            return ()
    if not isinstance(body, Mapping):
        return ()
    data = body.get("data")
    return (body, data) if isinstance(data, Mapping) else (body,)


def refused_answer(status: int, payload: Any) -> bool:
    """거절 답인가 — 4xx · 5xx, 또는 200 이라도 업무 거절 칸(`REFUSAL_FIELDS` — 봉투면 `data` 안)을
    실은 답. `payload` 는 자료 dict 또는 응답(`Response` — 본문 JSON 을 읽는다)이다. 거름은 이 답을
    남기지 않는다 — 고쳐 다시 보낸 같은 요청은 새로 본다(지금 `write_once` 는 쓴 때만 표지를
    적는다)."""
    if status >= 400:
        return True
    return any(
        isinstance(value, Mapping | str) and bool(value)
        for place in _answer_places(payload)
        for value in (place.get(name) for name in REFUSAL_FIELDS)
    )


def written_answer(status: int, payload: Any) -> bool:
    """같은 본문 거름이 남기는 쓴 답인가 — 거절이 아니고 새로 선 것(`WRITTEN_FIELDS` — 새 리비전
    id · 기준선, 봉투면 `data` 안)을 실은 답. 「바뀐 것 없음」(`"saved": False`)처럼 쓰지 않은 200
    답은 아니다 — 그 뒤 편집을 적용해 창 안에 같은 본문으로 누른 저장이 첫 답을 받으면 쓰지
    않는다(지금 `write_once` 는 쓴 때만 표지를 적는다)."""
    if refused_answer(status, payload):
        return False
    return any(
        bool(place.get(name)) for place in _answer_places(payload) for name in WRITTEN_FIELDS
    )


@dataclass
class _Entry:
    done: threading.Event = field(default_factory=threading.Event)
    status: int = 0
    payload: Any = None
    at: float = field(default_factory=time.monotonic)


class IdempotencyBook:
    """열쇠 → 첫 응답(메모리). 같은 열쇠의 둘째 요청은 쓰지 않고 첫 응답을 받는다."""

    def __init__(self, keep_seconds: float = KEEP_SECONDS, keep_count: int = KEEP_COUNT) -> None:
        self._lock = threading.Lock()
        self._entries: OrderedDict[tuple[str, str], _Entry] = OrderedDict()
        self._keep_seconds = keep_seconds
        self._keep_count = keep_count

    def _prune(self, now: float) -> None:
        while self._entries:
            key, entry = next(iter(self._entries.items()))
            old = now - entry.at > self._keep_seconds
            if not (old or len(self._entries) > self._keep_count):
                break
            if not entry.done.is_set() and not old:
                break
            self._entries.pop(key)

    def run(
        self, scope: str, key: str | None, work: Callable[[], tuple[int, Any]]
    ) -> tuple[int, Any, bool]:
        """(상태, 자료, 다시 낸 답인가). 열쇠가 없으면 그냥 쓴다."""
        if key is None:
            status, payload = work()
            return status, payload, False
        slot = (scope, key)
        with self._lock:
            now = time.monotonic()
            self._prune(now)
            entry = self._entries.get(slot)
            owner = entry is None
            if entry is None:
                entry = _Entry(at=now)
                self._entries[slot] = entry
        if not owner:
            entry.done.wait(WAIT_SECONDS)
            if entry.done.is_set():
                return entry.status, entry.payload, True
            # 첫 요청이 너무 오래 걸린다 — 겹쳐 쓰지 않고 거절한다.
            return 409, {"error": "in_flight", "message": "앞 요청이 아직 처리 중입니다."}, True
        try:
            status, payload = work()
        except BaseException:
            with self._lock:
                self._entries.pop(slot, None)
            entry.done.set()
            raise
        entry.status, entry.payload = status, payload
        if refused_answer(status, payload):
            # 거절은 남기지 않는다 — 고쳐 다시 보낸 같은 열쇠(DB 잠금이 풀린 뒤 · 「변경 버림」 을
            # 체크한 뒤 등)는 새로 본다. 지금 `write_once` 도 쓰기가 끝난 때만 「썼다」 를 적는다.
            # 겹쳐 기다리던 요청은 같은 거절을 받는다.
            with self._lock:
                if self._entries.get(slot) is entry:
                    self._entries.pop(slot)
        entry.done.set()
        return status, payload, False

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


BOOK: Final = IdempotencyBook()


@dataclass
class _Pending:
    future: Any
    at: float = field(default_factory=time.monotonic)


class AsyncIdempotency:
    """`IdempotencyBook` 의 비동기 짝 — 창구 처리기가 이미 async(본문을 읽고 일꾼에 맡김)인 쓰기
    창구를 감싼다(`idempotent`). 같은 이벤트 루프 안에서 열쇠 → 첫 응답 future 를 들고, 같은
    열쇠의 둘째 요청은 처리기를 부르지 않고 첫 응답을 기다려 받는다. 거절(`refused_answer`) · 예외면
    열쇠를 지운다(쓴 것만 남긴다 — 지금 `write_guard.save_once` 가 첫 저장 결과를 잇는 것과 같은
    뜻)."""

    def __init__(self, keep_seconds: float = KEEP_SECONDS, keep_count: int = KEEP_COUNT) -> None:
        self._entries: OrderedDict[tuple[str, str], _Pending] = OrderedDict()
        self._keep_seconds = keep_seconds
        self._keep_count = keep_count

    def _prune(self, now: float) -> None:
        while self._entries:
            key, entry = next(iter(self._entries.items()))
            old = now - entry.at > self._keep_seconds
            if not (old or len(self._entries) > self._keep_count):
                break
            if not entry.future.done() and not old:
                break
            self._entries.pop(key)

    async def run(self, slot: tuple[str, str], work: Callable[[], Any]) -> Any:
        now = time.monotonic()
        self._prune(now)
        held = self._entries.get(slot)
        if held is not None:
            return await asyncio.shield(held.future)
        entry = _Pending(asyncio.get_running_loop().create_future(), now)
        self._entries[slot] = entry
        try:
            response = await work()
        except BaseException as error:
            if self._entries.get(slot) is entry:
                self._entries.pop(slot)
            entry.future.set_exception(error)
            entry.future.exception()  # 기다린 요청이 없어도 「꺼내지 않은 예외」 경고를 남기지 않게
            raise
        status = int(getattr(response, "status_code", 200))
        if refused_answer(status, response) and self._entries.get(slot) is entry:
            self._entries.pop(slot)
        entry.future.set_result(response)
        return response

    def clear(self) -> None:
        self._entries.clear()


# 응답 몸(목록 표 등)을 쥐는 장부는 적게 둔다 — 빠른 두 번 누름 · 다시 보냄만 거르면 된다.
ANSWER_KEEP_COUNT: Final = 256
ASYNC_BOOK: Final = AsyncIdempotency(keep_seconds=120.0, keep_count=ANSWER_KEEP_COUNT)


@dataclass
class _BodyAnswer:
    done: threading.Event = field(default_factory=threading.Event)
    response: Any = None
    error: BaseException | None = None
    # 첫 답이 끝난 때(`time.monotonic()`) — 도는 동안은 None 이고 창을 재지 않는다.
    done_at: float | None = None
    # 칸을 세운 (사람, 탭) — 그 탭의 비우는 쓰기(`tab_wrote`)가 끝난 칸을 비운다(`forget_done`).
    owner: tuple[str, str] | None = None


class SameBody:
    """(사람 · 탭 · 경로, 본문 지문) → 첫 답(메모리) — `once_per_body` 의 장부.

    같은 칸의 둘째 요청은 처리기를 부르지 않는다 — 첫 요청이 도는 중이면 끝나기를 기다려 같은 답을,
    끝난 뒤 `keep_seconds` 안이면 그 답을 받는다. 쓴 답(`written_answer`)이 아니거나(거절 · 「바뀐
    것 없음」) 예외면 칸을 지운다 — 다음 같은 본문은 다시 시도한다. 칸은 `keep_count` 개까지
    든다(끝난 오래된 것부터 걷는다). 끝남 표지는 스레드 사건이라 요청마다 이벤트 루프가 달라도
    되고, 둘째 요청은 그 표지를 루프 위에서 짧게 물으며 기다린다(`WAIT_POLL_SECONDS` — 스레드 풀
    칸을 쥐지 않아 같은 본문이 여럿 겹쳐도 다른 창구의 일꾼 일이 서지 않는다). 같은 (사람, 탭)의
    비우는 쓰기(`tab_wrote`)가 끝나면 그 탭의 끝난 칸은 비운다(`forget_done` — 도는 칸은 두어 겹친
    둘째 요청이 함께 쓰지 않는다)."""

    def __init__(
        self, keep_seconds: float = SAME_BODY_SECONDS, keep_count: int = ANSWER_KEEP_COUNT
    ) -> None:
        self._lock = threading.Lock()
        self._entries: OrderedDict[tuple[str, str], _BodyAnswer] = OrderedDict()
        self.keep_seconds = keep_seconds
        self._keep_count = keep_count

    def _prune(self, now: float) -> None:
        for slot, entry in list(self._entries.items()):
            if entry.done_at is not None and now - entry.done_at > self.keep_seconds:
                del self._entries[slot]
        done = [slot for slot, entry in self._entries.items() if entry.done_at is not None]
        for slot in done[: max(0, len(self._entries) - self._keep_count)]:
            del self._entries[slot]

    async def run(
        self,
        slot: tuple[str, str],
        work: Callable[[], Any],
        *,
        owner: tuple[str, str] | None = None,
    ) -> Any:
        with self._lock:
            self._prune(time.monotonic())
            entry = self._entries.get(slot)
            first = entry is None
            if entry is None:
                entry = _BodyAnswer(owner=owner)
                self._entries[slot] = entry
        if not first:
            deadline = time.monotonic() + WAIT_SECONDS
            while not entry.done.is_set() and time.monotonic() < deadline:
                await asyncio.sleep(WAIT_POLL_SECONDS)
            if not entry.done.is_set():
                # 첫 요청이 너무 오래 걸린다 — 겹쳐 쓰지 않고 거절한다.
                return answer(409, None, error="in_flight", message="앞 요청이 아직 처리 중입니다.")
            if isinstance(entry.error, Exception):
                raise entry.error
            if entry.error is not None:
                # 첫 요청이 끊겼다(쓰기 전 취소 등) — 칸은 비었으니 이 요청이 새로 쓴다.
                return await self.run(slot, work, owner=owner)
            return entry.response
        try:
            response = await work()
        except BaseException as error:
            with self._lock:
                if self._entries.get(slot) is entry:
                    self._entries.pop(slot)
            entry.error = error
            entry.done.set()
            raise
        entry.response = response
        status = int(getattr(response, "status_code", 200))
        with self._lock:
            if written_answer(status, response):
                entry.done_at = time.monotonic()
            elif self._entries.get(slot) is entry:
                self._entries.pop(slot)
        entry.done.set()
        return response

    def forget_done(self, owner: tuple[str, str]) -> None:
        """그 (사람, 탭)의 끝난 칸을 모두 비운다 — 다음 같은 본문은 새 쓰기다."""
        with self._lock:
            for slot, entry in list(self._entries.items()):
                if entry.owner == owner and entry.done_at is not None:
                    del self._entries[slot]

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


SAME_BODY: Final = SameBody()


def tab_wrote() -> None:
    """이 요청의 사람 · 탭이 덧붙인 것을 없애거나 바꿨다 — 그 탭의 끝난 같은 본문 칸을 비운다.

    같은 본문 거름이 덧붙인 것(시나리오 · 리비전 · 기준선)을 지우기 · 보관 · 되살리기 · 이름
    바꾸기 · 공식 지정이 바꾸면, 그 뒤 창 안 같은 본문은 첫 답(없거나 바뀐 것)이 아니라 새 쓰기다
    — 기준선 저장 → 지우기 → 창 안 같은 본문 저장이 쓰지 않고 첫 답을 받는 일이 없게. 그 밖의
    쓰기(다른 덧붙임 · 설정)는 부르지 않는다 — 방금 한 저장 뒤 창 안 다시 누름이 저장소 거절
    대신 첫 답을 받는다. 어느 쓰기가 부르는지는 쓰기 장부의 `TAB_SLOTS` 가 하나씩 적고 시험이
    본다. 비우는 것은 그 탭의 끝난 칸 모두다(건드린 것의 칸만 가리지 않는다). 도는 칸(제 요청 ·
    겹친 둘째)은 두고, 요청 밖(일감 스레드)은 아무것도 하지 않는다."""
    from capa_simulation.auth import request_context

    if request_context.current() is not None:
        SAME_BODY.forget_done(caller_tab())


def body_print(request: Request, raw: bytes) -> str:
    """요청 입력 지문 — 질의(복제의 `source` · 기준선의 계획 질의가 여기 있다)와 본문 JSON(키 차례를
    고른 꼴 — JSON 이 아니면 바이트 그대로)."""
    import hashlib

    try:
        text = json.dumps(json.loads(raw or b"{}"), sort_keys=True, ensure_ascii=False)
    except ValueError:
        text = raw.decode("utf-8", "replace")
    query = sorted(request.query_params.multi_items())
    return hashlib.sha256(json.dumps([query, text], ensure_ascii=False).encode("utf-8")).hexdigest()


_PRINT_GATES: weakref.WeakKeyDictionary[Any, asyncio.Semaphore] = weakref.WeakKeyDictionary()
_PRINT_GATES_LOCK: Final = threading.Lock()


def _print_gate() -> asyncio.Semaphore:
    """이 이벤트 루프의 지문 자리(`PRINT_SLOTS` 칸) — 루프마다 따로 둔다(시험은 요청마다 루프가
    다르다)."""
    loop = asyncio.get_running_loop()
    with _PRINT_GATES_LOCK:
        gate = _PRINT_GATES.get(loop)
        if gate is None:
            gate = _PRINT_GATES[loop] = asyncio.Semaphore(PRINT_SLOTS)
    return gate


def once_per_body(handler: Callable[[Request], Any], *, limit: int) -> Callable[[Request], Any]:
    """덧붙이는 쓰기 창구 감싸개 — 같은 사람 · 탭 · 경로의 같은 질의 + 본문 요청은 처리기를 한 번만
    부르고, 둘째는 첫 답(쓴 답 — 거절 · 「바뀐 것 없음」 은 남기지 않음)을 받는다(`SameBody`).
    지금 `write_once` 의 입력 지문 몫이다 — 화면이 누름마다 새 열쇠를 실어도 겹친 · 잇단 둘째
    요청이 방금 한 저장 자리에 이름 거절 · 「다시 불러와」 를 세우지 않는다. 처리기보다 먼저
    본다(처리기의 대조가 둘째를 거절하기 전에).

    `limit` 는 처리기 자기 본문 상한이다(같은 값 — 시험이 창구마다 상한과 상한 + 1 바이트로 묶는다).
    넘는 본문은 지문 없이 처리기로 넘겨 처리기의 413 이 나간다(쓰지 않는다). 그 안이면 지문은 일꾼
    스레드에서 루프마다 `PRINT_SLOTS` 개씩 뜬다. JSON 풀기 · 다시 쓰기는 GIL 을 쥔 C 호출이라 그동안
    다른 요청도 밀린다 — 꾸민 꼴 본문 하나에 16KB · 64KB · 256KB 창구는 20ms 안쪽이고(지문 몫만 —
    처리기가 본문을 다시 푸는 몫은 따로, 샘플 관측), 여럿이 오면 차례로 떠 요청 수만큼 늘어난다.
    길이는 창구 상한이 묶는다(거름을 지나는 창구는 256,000 바이트까지 — 시험이 본다)."""

    async def route(request: Request) -> Any:
        from starlette.concurrency import run_in_threadpool

        raw = await request.body()
        if len(raw) > limit:
            # 처리기 상한 밖 — 지문(JSON 풀기 · 다시 쓰기)을 뜨지 않고 처리기의 413 으로.
            return await handler(request)
        async with _print_gate():
            printed = await run_in_threadpool(body_print, request, raw)
        return await SAME_BODY.run(
            (caller_scope(request), printed), lambda: handler(request), owner=caller_tab()
        )

    route.__name__ = getattr(handler, "__name__", "route")
    return route


def idempotent(handler: Callable[[Request], Any]) -> Callable[[Request], Any]:
    """쓰기 창구 감싸개 — 머리 `Idempotency-Key` 가 있으면 같은 열쇠(같은 사람 · 탭 · 경로 ·
    방법)의 둘째 요청은 쓰지 않고 첫 응답을 받는다(빠른 두 번 누름 · 다시 보냄). 열쇠가 없으면
    그대로 부른다. 설비 저장 · 신규 리비전 저장 · 시나리오 관리 쓰기 · DB 등록 저장이 쓴다."""

    async def route(request: Request) -> Any:
        key = idempotency_key(request)
        if key is None:
            return await handler(request)
        return await ASYNC_BOOK.run((caller_scope(request), key), lambda: handler(request))

    route.__name__ = getattr(handler, "__name__", "route")
    return route


def notice(kind: str, text: str, *, code: str | None = None) -> dict[str, Any]:
    """사건 알림 하나(알림창 · Alarm) — 지금 `flash._alert` 의 짧은 글 · 전문 · 단계."""
    from capa_simulation import alerts

    chosen = code or FLASH_CODES[kind]
    plain = alerts.plain_text(text)
    return {
        "id": f"w-{uuid.uuid4().hex}",
        "code": chosen,
        "kind": "event",
        "level": alerts.spec(chosen).level,
        "short": alerts.short_text(plain),
        "full": plain,
    }


def answer(
    status: int,
    data: Mapping[str, Any] | None,
    *,
    error: str | None = None,
    message: str | None = None,
) -> JSONResponse:
    """쓰기 응답 — 봉투 꼴 그대로. 거절이면 `error` · `message` 를 더하고 `data` 에도 알림을
    싣는다."""
    body: dict[str, Any] = {"data": dict(data or {}), "alerts": [], "versions": {}}
    if error is not None:
        body["error"] = error
        body["message"] = message or ""
    return JSONResponse(body, status_code=status)


def refusal_parts(error: BaseException) -> tuple[str, str]:
    """등급 벽 거절(`grades.REFUSALS`)의 (코드, 화면 글) — 로그인 끝남은 `SIGNED_OUT_TEXT`, 등급
    모자람은 그 동작의 `refusal_text`(「실무자부터 … 수 있습니다」). 상태는 늘 403 이다."""
    from capa_simulation.auth import grades

    if isinstance(error, grades.SignInEnded):
        return "signed_out", grades.SIGNED_OUT_TEXT
    action = getattr(error, "action", None)
    if isinstance(action, str) and action in grades.ACTIONS:
        return "grade", grades.refusal_text(action)
    return "grade", grades.refusal_text(grades.UNMAPPED_ACTION)


def grade_refusal(action: str) -> tuple[str, str] | None:
    """창구 앞 등급 판정 — 할 수 있으면 None, 못 하면 감사 한 줄(`grades.require` — 「거절 한 번 =
    감사 한 줄」)을 남기고 (코드, 화면 글)을 돌려준다. 화면 고르기(읽기 표로 그릴지)에는 기록 없는
    `request_context.screen_allowed` 를 쓴다."""
    from capa_simulation.auth import grades

    try:
        grades.require(action)
    except grades.REFUSALS as error:
        return refusal_parts(error)
    return None


def screen_refusal(action: str) -> tuple[str, str] | None:
    """화면 등급 밖 누름의 거절 — 지금 `equipment_data_workspace.refuse_out_of_grade` 와 같은 뜻.

    실제 등급으로도 모자라면 `grade_refusal`(감사 한 줄 — 저장 벽까지 가지 않은 막힌 누름)이고,
    「이 등급으로 보기」 로만 막혔으면(실제 등급은 지남) 감사 없이 보는 등급의 같은 글이다 — 막힌
    사람이 없다. 화면 등급으로 할 수 있으면 None."""
    from capa_simulation.auth import grades, request_context

    refused = grade_refusal(action)
    if refused is not None:
        return refused
    if request_context.screen_allowed(action):
        return None
    return "grade", grades.refusal_text(action)
