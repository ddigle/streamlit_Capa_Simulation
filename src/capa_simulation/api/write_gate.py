# Purpose: 새 서버 쓰기 창구의 같은 요청 거름 · 본문 읽기 · 결과 알림 꼴을 한 곳에 둔다.

"""쓰기 창구 공용 몫.

- **같은 요청 거름.** 화면은 쓰기마다 `Idempotency-Key` 머리를 싣는다(폼 한 세대 · 누름 하나에 열쇠
  하나). 같은 열쇠(같은 탭 표지 · 같은 경로)가 다시 오면 쓰지 않고 첫 응답을 그대로 돌려준다 — 지금
  화면의 `write_guard.write_once`(세대 + 입력 지문 + 세션 잠금)가 막던 빠른 두 번 누름이다. 첫
  요청이
  아직 도는 사이 둘째가 오면 첫 요청이 끝날 때까지 기다렸다 같은 답을 받는다. 첫 요청이 예외나
  거절(4xx · 5xx)로 끝나면 열쇠를 지워 다시 보낼 수 있다(쓴 것만 남긴다). 열쇠는 10분 · 2,048개까지
  메모리에만 둔다(서버를 다시
  띄우면 사라진다 — 그 사이 다시 보낸 누름은 새 쓰기다).
- **결과 알림.** 쓰기 응답은 화면이 알림 칸에 넣을 사건 알림(`notices` — 등록부 코드 · 단계 · 짧은
  글 · 전문)과 그 자리 곁에 그릴 한 줄(`beside` — 경고 · 오류만)을 싣는다. 글은 서버가 짓는다(결정
  4). 코드는 지금 `flash.queue_flash` 와 같다(성공 FL-01 · 경고 FL-03 · 실패 FL-04).
- 본문은 JSON 객체 하나 · 64KB 까지다.
"""

from __future__ import annotations

import json
import re
import threading
import time
import uuid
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


def caller_scope(request: Request) -> str:
    """열쇠를 가르는 자리 — 신원(있으면) · 탭 표지 · 경로 · 방법."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    who = ""
    tab = ""
    if held is not None:
        who = held.identity.loginid if held.identity is not None else ""
        tab = held.tab or ""
    return f"{who}|{tab}|{request.method}|{request.url.path}"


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
        if status >= 400:
            # 거절은 남기지 않는다 — 고쳐 다시 보낸 같은 열쇠(DB 잠금이 풀린 뒤 등)는 새로 본다.
            # 지금
            # `write_once` 도 쓰기가 끝난 때만 「썼다」 를 적는다. 겹쳐 기다리던 요청은 같은 거절을
            # 받는다.
            with self._lock:
                if self._entries.get(slot) is entry:
                    self._entries.pop(slot)
        entry.done.set()
        return status, payload, False

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


BOOK: Final = IdempotencyBook()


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
    `grades.allowed` 를 쓴다."""
    from capa_simulation.auth import grades

    try:
        grades.require(action)
    except grades.REFUSALS as error:
        return refusal_parts(error)
    return None
