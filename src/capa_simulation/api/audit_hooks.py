# Purpose: 새 서버 감사 기록의 앱 쪽 — 요청 칸 신원 해석기 · 탭 첫 요청 세션 줄 · local 큐 비우기
# 타이머를 둔다.

"""감사 기록기와 새 서버 사이(지금 앱 `components/audit_actor.py` 의 새 판 — 그 모듈은 Streamlit 을
들여 부르지 않는다).

- **해석기**(`api_resolver`) — 저장소 쓰기 · 창구가 행위자를 주지 않고 기록할 때 요청 칸
  (`auth.request_context`)의 신원을 행위자로 준다. 지금 해석기와 같이 loginid 를
  `recorder.normalize_actor` 로 소문자로 다듬은 뒤 그 값으로 등급을 본다(`recorder.grade_of` — 기동
  때 `audit.boot.start` 가 꽂은 판정기). 칸이 비면 `None`(기록기가 빈 행위자로 남긴다 — 예약 ·
  일꾼 스레드는 기록기가 스레드 이름으로 먼저 가른다).
- **세션 시작**(`AuditSessionNote`) — 지금 앱의 「Streamlit 세션 첫 회차」 자리가 새 서버에서는
  「브라우저 탭(`X-Capa-Tab`)의 첫 요청」 이다. 신원과 탭 표지가 모두 있는 요청의 (로그인 묶음 sid,
  탭) 첫 번에만 `session_created` 한 줄(`tab8` = 탭 표지의 SHA-256 앞 8자 — 표지 원문은 싣지
  않는다). 기억은 상한 있는 최근 목록이라 오래 뜬 서버에서 늘지 않는다 — 밀려난 탭이 다시 오면 한 줄
  더 남는다.
- **큐 비우기 타이머**(`start_drain_timer`) — 지금 앱은 회차마다 비우고(`app.py`) `managed` 서버는
  동기화 일꾼도 10초마다 비운다. 새 서버에는 회차가 없어 `managed` 가 아닌(local) 서버에만 10초
  타이머 스레드 하나를 세운다 — `managed` 는 일꾼이 맡는다(장부 F3).

켜짐은 기록기 한 곳이다(`recorder.enabled()` — 통합인증 켜짐 기동의 `audit.boot.start`). 꺼진
프로세스에서는 `install_audit_hooks` 가 아무것도 꽂지 않고 미들웨어는 신원 칸만 지나 보낸다. 이
모듈은 Streamlit 을 들이지 않는다(시험이 하위 프로세스로 잰다).
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections import OrderedDict
from typing import Final

from starlette.types import ASGIApp, Receive, Scope, Send

from capa_simulation.audit import recorder
from capa_simulation.auth import request_context

_LOGGER = logging.getLogger(__name__)

# 세션 시작을 남긴 (sid, 탭) 기억 상한 — 동시 20명 · 사람마다 탭 몇 개의 넉넉한 몇 배.
SESSION_MEMORY_LIMIT: Final = 4096
# local 서버의 큐 비우기 간격(초) — `managed` 동기화 일꾼의 감사 비우기 간격과 같다.
DRAIN_SECONDS: Final = 10.0
DRAIN_THREAD_NAME: Final = "capa-audit-drain"


def tab_tag(tab: str) -> str:
    """탭 표지의 SHA-256 앞 8자 — 지금 `audit_actor.tab_tag` 와 같은 셈(시험이 묶는다)."""
    return hashlib.sha256(tab.encode("utf-8")).hexdigest()[:8]


def api_resolver() -> recorder.Actor | None:
    """지금 요청 칸의 인증 신원(소문자 loginid · 그 등급). 칸이 비면 `None`."""
    held = request_context.current()
    if held is None or held.identity is None:
        return None
    loginid = recorder.normalize_actor(held.identity.loginid)
    if not loginid:
        return None
    return recorder.Actor(loginid, True, recorder.grade_of(loginid))


class _SessionMemory:
    """세션 시작을 남긴 (sid, 탭) — 잠금 하나 안의 상한 있는 최근 목록."""

    def __init__(self, limit: int = SESSION_MEMORY_LIMIT) -> None:
        self._lock = threading.Lock()
        self._seen: OrderedDict[tuple[str, str], None] = OrderedDict()
        self._limit = limit

    def first(self, sid: str, tab: str) -> bool:
        """이 (sid, 탭)이 처음이면 적고 참, 이미 있으면 맨 뒤로 옮기고 거짓."""
        key = (sid, tab)
        with self._lock:
            if key in self._seen:
                self._seen.move_to_end(key)
                return False
            self._seen[key] = None
            while len(self._seen) > self._limit:
                self._seen.popitem(last=False)
            return True

    def clear(self) -> None:
        with self._lock:
            self._seen.clear()


SESSIONS: Final = _SessionMemory()


def note_session() -> bool:
    """요청 칸에 신원과 탭 표지가 있고 그 (sid, 탭)의 첫 요청이면 `session_created` 한 줄 — 남겼는지
    돌려준다."""
    if not recorder.enabled():
        return False
    held = request_context.current()
    if held is None or held.identity is None or not held.tab:
        return False
    identity = held.identity
    if not SESSIONS.first(identity.sid, held.tab):
        return False
    recorder.record(
        "session_created",
        actor=identity.loginid,
        verified=True,
        sid8=identity.sid[:8],
        tab8=tab_tag(held.tab),
        ip="",
    )
    return True


class AuditSessionNote:
    """탭 첫 요청의 세션 시작 줄(순수 ASGI) — 신원 칸(`RequestIdentityGate`) **안쪽**에 둔다."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            try:
                note_session()
            except Exception:  # noqa: BLE001 — 기록이 요청을 막지 않는다
                _LOGGER.exception("감사 세션 시작 줄을 남기지 못했습니다.")
        await self.app(scope, receive, send)


class _DrainTimer:
    """local 서버의 큐 비우기 스레드 하나(데몬 — 멈춤 표지로 끝낸다)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def running(self) -> bool:
        thread = self._thread
        return thread is not None and thread.is_alive()

    def start(self, seconds: float) -> bool:
        """없으면 세운다. 세웠거나 이미 돌면 참."""
        with self._lock:
            if self.running():
                return True
            self._stop = threading.Event()
            stop = self._stop
            self._thread = threading.Thread(
                target=_drain_loop, args=(stop, seconds), name=DRAIN_THREAD_NAME, daemon=True
            )
            self._thread.start()
            return True

    def stop(self, timeout: float = 5.0) -> None:
        with self._lock:
            thread = self._thread
            self._stop.set()
            self._thread = None
        if thread is not None:
            thread.join(timeout)


_TIMER: Final = _DrainTimer()


def drain_once() -> int:
    """큐를 스풀에 한 번 비운다(대개 0 — 파일 IO 없음). 실패해도 올리지 않는다."""
    from capa_simulation.audit import spool

    try:
        return spool.drain()
    except Exception:  # noqa: BLE001 — 다음 차례에 다시 비운다
        _LOGGER.exception("감사 기록을 스풀에 비우지 못했습니다.")
        return 0


def _drain_loop(stop: threading.Event, seconds: float) -> None:
    while not stop.wait(seconds):
        drain_once()
    # 멈출 때 남은 것을 한 번 더 적는다(대개 0).
    drain_once()


def drain_timer_running() -> bool:
    return _TIMER.running()


def start_drain_timer(*, seconds: float = DRAIN_SECONDS) -> bool:
    """기록기가 켜졌고 `managed` 가 아닌 서버면 큐 비우기 타이머를 (없을 때만) 세운다. 세웠는지."""
    if not recorder.enabled():
        return False
    from capa_simulation import sync_boot

    if sync_boot.is_managed():
        return False
    return _TIMER.start(seconds)


def stop_drain_timer() -> None:
    """시험 · 끝 — 타이머를 멈추고 남은 것을 비운다."""
    _TIMER.stop()


def install_audit_hooks() -> bool:
    """기록기가 켜졌으면 해석기를 꽂고 local 서버면 큐 비우기 타이머를 세운다(진입이 기동 때 한 번,
    `audit.boot.start` 바로 뒤). 꽂았는지 돌려준다 — 꺼진 프로세스는 아무것도 하지 않는다."""
    if not recorder.enabled():
        return False
    from capa_simulation import module_window

    # 요청 칸이 빈 스레드(모듈 창 손님 회차)는 그 회차의 행위자로 — `module_window` 는 import 때
    # Streamlit 을 들이지 않는다.
    recorder.set_resolver(module_window.with_guest(api_resolver))
    start_drain_timer()
    return True


def reset() -> None:
    """시험 전용 — 세션 기억을 비우고 타이머를 멈춘다."""
    stop_drain_timer()
    SESSIONS.clear()
