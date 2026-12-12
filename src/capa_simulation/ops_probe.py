# Purpose: 운영 탐침 서버 몫 — 상태 검사로 보이는 요청을 적는 감싸개와 개발자 전용 창구 넷.

"""운영 탐침 — C-DEP 의 값을 담당에게 묻지 않고 운영 앱이 시스템에서 직접 본다.

C-DEP 앞단 · 상태 검사 · 재시작의 값을 담당에게 묻는 대신 운영 앱이 스스로 본다. 이
모듈은 서버 쪽이고 Streamlit 을 들이지 않는다. 화면은 `components/ops_probe_panel.py`
(Admin Area 「운영 탐침」 — 실제 개발자만)다. `capa_server.py` 가 감싸개를 문지기보다
**바깥**에, 창구를 통합인증 경로 곁에 붙인다 — `app.py` 로 뜬 서버에는 둘 다 없다.

- **상태 검사 고리**(`ProbeRecorder`) — http 요청 가운데 상태 검사로 보이는 것(쿠키
  없는 비브라우저가 검사 경로 `HEALTH_PATHS` 를 물음 · User-Agent 에 검사 낱말
  `PROBE_AGENTS`)만 메모리 고리(최근 `RING_SIZE`)에 적는다 — 시각 · 메서드 · 경로(목록
  밖은 `OTHER_PATH`) · UA 꼴(`agent_kind` — 첫 낱말만) · 응답 코드(문지기의 302 · 401
  · 503 까지 보이게 바깥에 선다) · 보낸 곳. 보낸 곳(사내 주소)과 UA 꼴 그대로는 화면에만
  보이고, 복사 글 · 한 줄에는 보낸 곳 없이 UA 꼴을 알려진 검사기 이름(`PUBLIC_AGENTS`)이나
  「기타」(`public_agent`)로 싣는다 — 사내 검사기 이름이 사외로 옮겨지지 않게. 뜬 뒤 수와
  그 가운데 실패 수는 고리 밖에 따로 센다(`total_hits` · `total_failures`). 디스크 ·
  버킷에 쓰지 않는다 — 재시작하면 비고 다시 센다. 다른 요청은 머리만 한 번 훑고 넘긴다. 적다
  실패해도 삼킨다 — 앱 요청을 막지 않는다. 로그인 없이도 적히므로 누구나 고리를 채울 수 있다
  (값이 흐려질 뿐 — Guide 한계).
- **창구 넷**(`probe_routes`) — 모두 실제 개발자만이다(`refusal` — 켜짐에서 쿠키를
  처리기가 다시 검증해 개발자가 아니면 403, 꺼짐은 403, 막힘은 503). 답에는
  `MARK_HEADER` 와 JSON 의 `probe` 칸이 붙는다 — 브라우저가 앞단이 낸 답(오류 쪽 · 앱
  껍데기 200)과 가른다.
  - `WAIT_PATH?s=N&tab=T` — 응답 전 N초(1 ~ `WAIT_LIMIT_SECONDS`) 기다린다. 앞단이 요청
    하나를 몇 초까지 기다리는지 브라우저가 30 · 60 · … 초로 차례로 잰다. 서버에 한 번에
    하나이고 탭 표지 T(브라우저 탭마다 무작위)로 가른다 — 같은 탭의 새 기다림이 오면 앞
    기다림은 1초 안에 멈추고 409 「밀림」(`ENDED_SUPERSEDED`), 다른 탭이 기다리는 중이면 새
    것이 곧바로 409 「다른 탭에서 재는 중」(`ENDED_BUSY` — 차례를 잡지 않고 기록하지 않는다)
    이다. 연결이 끊기면(앞단이 끊음) 1초 안에 멈추고 그 초를 서버 쪽 기록(`wait_records`)에
    남긴다 — 브라우저가 못 본 앞단 끊김 초를 서버가 본다. 기다리는 동안 바이트를 보내지 않는다.
  - `HEADERS_PATH` — 받은 머리 가운데 지켜볼 이름(`REQUEST_HEADER_WATCH`)의 있음 ·
    없음과 그 밖에 받은 머리 이름(값은 싣지 않음 — 앞단이 넣는 신원 · 접두 머리).
    답에 `X-Capa-Stage` 를 달아 앞단이 그 응답 머리를 브라우저까지 넘기는지도 본다(시작
    임시 응답의 표지 이름 — 이 답에만).
  - `SOCKET_PATH` — 웹소켓 시험 경로. `/_stcore/stream` 밖 새 경로의 웹소켓을 앞단이
    넘기는지와 받은 Upgrade · Connection 머리 이름을 한 번 보내고 닫는다.
  - `INSTANCE_PATH` — 이 프로세스의 표지(`PROCESS_MARK`)와 뜬 초. 브라우저가 CI/CD
    동안 2초마다 물어 옛 · 새 서버의 답이 섞이는지(겹침) · 빈틈 · 옛 서버가 신호 뒤 산
    초(유예)를 잰다 — 신호 처리기를 달지 않고 버킷에 쓰지 않는다. 옛 서버가 신호 뒤에도
    사는 것은 uvicorn 이 처리 중인 요청(지켜보기 · 끊김 재기가 건 기다림 하나)을 끝까지
    기다려서다 — 그 기다림이 걸린 동안만이고 평소 끝내기는 그대로다. 그동안 사용자 접속
    끊김이 길어질 수 있어 공지한 CI/CD 때만 지켜보고, 끊김 재기는 CI/CD 와 겹치지 않게
    한다(Guide · 단추 풍선).
- **이미지 사실**(`host_fragment`) — glibc 판(`os.confstr`)과 cgroup 판(`/sys/fs/cgroup` 의
  파일 갈래). 셸이 없는 서버라 화면이 읽는다.
"""

from __future__ import annotations

import asyncio
import os
import re
import secrets
import statistics
import sys
import threading
import time
from collections import deque
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import BaseRoute, Route, WebSocketRoute
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.websockets import WebSocket

from capa_simulation.auth import access_store, runtime
from capa_simulation.auth.config import SsoMode
from capa_simulation.auth.gate import request_headers
from capa_simulation.auth.identity import Identity, identity_from_cookie_header
from capa_simulation.auth.web import text_response

PREFIX: Final = "/capa/diag"
WAIT_PATH: Final = f"{PREFIX}/wait"
HEADERS_PATH: Final = f"{PREFIX}/headers"
SOCKET_PATH: Final = f"{PREFIX}/ws"
INSTANCE_PATH: Final = f"{PREFIX}/instance"
# 탐침 답의 표지 — 앞단이 낸 답과 가른다(브라우저가 본다).
MARK_HEADER: Final = "X-Capa-Probe"
# 머리 창구 답에 다는 응답 머리 — 시작 임시 응답(`scripts/container_stage.py`)의 표지 이름이다.
STAGE_HEADER: Final = "X-Capa-Stage"
STAGE_PROBE_VALUE: Final = "probe"
WAIT_LIMIT_SECONDS: Final = 600
# 기다림 한 조각 — 끊김 · 밀림을 이 간격으로 본다.
SLICE_SECONDS: Final = 1.0
RING_SIZE: Final = 200
WAIT_RECORDS: Final = 20
FORBIDDEN: Final = "developer only"
UNAVAILABLE: Final = "probe unavailable"
BAD_SECONDS: Final = f"s must be an integer 1-{WAIT_LIMIT_SECONDS}"
# 탭 표지 — 브라우저 탭마다 무작위(화면이 세션 저장소에 둔다). 기다림을 탭으로 가른다.
TAB_PATTERN: Final = re.compile(r"[A-Za-z0-9_-]{8,64}")
BAD_TAB: Final = "tab must be 8-64 of A-Z a-z 0-9 _ -"
RESPONSE_HEADERS: Final = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    MARK_HEADER: "1",
}

# 상태 검사가 흔히 묻는 경로 — 쿠키 없는 비브라우저 요청이 여기 오면 적는다. 목록 밖 경로는 글자를
# 남기지 않는다(`OTHER_PATH`).
HEALTH_PATHS: Final = frozenset(
    {
        "/",
        "/_stcore/health",
        "/_stcore/script-health-check",
        "/healthz",
        "/health",
        "/readyz",
        "/livez",
        "/ready",
        "/live",
        "/ping",
        "/status",
    }
)
OTHER_PATH: Final = "(목록 밖 경로)"
# User-Agent 에 이 낱말이 들면 경로와 상관없이 적는다(소문자 견줌).
PROBE_AGENTS: Final = (
    "kube-probe",
    "elb-healthchecker",
    "googlehc",
    "go-http-client",
    "curl",
    "wget",
    "python-requests",
    "python-urllib",
    "python-httpx",
    "aiohttp",
    "prometheus",
    "blackbox",
    "consul",
    "envoy",
    "haproxy",
    "health",
    "probe",
    "monitor",
    "uptime",
)
AGENT_NONE: Final = "(없음)"
AGENT_BROWSER: Final = "브라우저"
AGENT_OTHER: Final = "기타"
_AGENT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,23}")
# 복사 글 · 한 줄에 이름 그대로 싣는 UA 꼴 — 공개된 일반 검사기 · 도구 이름만(`agent_kind` 결과와
# 대소문자 없이 온전히 맞을 때). 그 밖은 「기타」 로 싣는다 — 이름 그대로는 화면 표에만 보인다.
PUBLIC_AGENTS: Final = (
    "kube-probe",
    "ELB-HealthChecker",
    "GoogleHC",
    "Go-http-client",
    "curl",
    "Wget",
    "Python-urllib",
    "python-requests",
    "python-httpx",
    "Python",
    "Java",
    "okhttp",
    "Apache-HttpClient",
    "Envoy",
    "Prometheus",
    "Blackbox",
    "Consul",
    "node-fetch",
    "axios",
)
_PUBLIC_AGENT_NAMES: Final = {name.lower(): name for name in PUBLIC_AGENTS}

# 머리 창구가 있음 · 없음을 보는 이름(소문자) — 앞단이 붙이는 전달 머리, 브라우저 Sec-Fetch-*,
# 앞단이 통합인증을 대신할 때 붙는 신원 머리. 값은 싣지 않는다.
FORWARD_HEADERS: Final = (
    "x-forwarded-for",
    "x-forwarded-proto",
    "x-forwarded-host",
    "x-forwarded-port",
    "x-forwarded-prefix",
    "forwarded",
    "x-real-ip",
)
FETCH_SITE_HEADERS: Final = ("sec-fetch-site", "sec-fetch-mode", "sec-fetch-dest")
IDENTITY_HEADERS: Final = (
    "x-forwarded-user",
    "x-forwarded-email",
    "x-auth-request-user",
    "x-auth-request-email",
    "remote-user",
    "x-remote-user",
    "authorization",
)
REQUEST_HEADER_WATCH: Final = (
    *FORWARD_HEADERS,
    *FETCH_SITE_HEADERS,
    "origin",
    *IDENTITY_HEADERS,
)
SOCKET_HEADER_WATCH: Final = (
    "upgrade",
    "connection",
    "sec-websocket-version",
    "sec-websocket-key",
    "sec-websocket-extensions",
    "origin",
)
OTHER_HEADER_LIMIT: Final = 40
CGROUP_ROOT: Final = Path("/sys/fs/cgroup")
UNKNOWN: Final = "모름"

ENDED_DONE: Final = "done"
ENDED_GONE: Final = "gone"
ENDED_SUPERSEDED: Final = "superseded"
# 다른 탭이 기다리는 중이라 거절 — 기다리지 않았으므로 서버 쪽 기록에 남기지 않는다.
ENDED_BUSY: Final = "busy"
ENDED_LABELS: Final = {
    ENDED_DONE: "다 기다림",
    ENDED_GONE: "연결 끊김",
    ENDED_SUPERSEDED: "다음 재기에 밀림",
}

# 이 프로세스의 표지 · 뜬 시각(지켜보기가 옛 · 새 서버를 가른다).
PROCESS_MARK: Final = secrets.token_hex(4)
STARTED_AT: Final = time.time()


@dataclass(frozen=True)
class ProbeHit:
    """상태 검사로 보인 요청 하나. `source` 는 화면에만 보인다."""

    at: float
    method: str
    path: str
    agent: str
    status: int | None
    source: str


@dataclass(frozen=True)
class HitGroup:
    """(경로, UA 꼴) 묶음 — 횟수 · 간격 중앙값(초, 둘 미만이면 None) · 실패 수 · 마지막."""

    path: str
    agent: str
    count: int
    interval: float | None
    failures: int
    last_at: float
    sources: tuple[str, ...]


@dataclass(frozen=True)
class WaitRecord:
    """서버가 본 기다림 하나."""

    at: float
    asked: int
    waited: float
    ended: str


_LOCK = threading.Lock()
_HITS: deque[ProbeHit] = deque(maxlen=RING_SIZE)
_WAITS: deque[WaitRecord] = deque(maxlen=WAIT_RECORDS)
_TOTAL = [0]
_FAILED = [0]
_TURN = [0]
# 지금 기다리는 (차례, 탭 표지).
_ACTIVE: list[tuple[int, str] | None] = [None]
# 시험이 바꾸는 자리 — 기다림의 잠 · 단조 시계.
_sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
_clock: Callable[[], float] = time.monotonic


def reset() -> None:
    """시험 전용 — 고리 · 기다림 기록 · 차례를 비운다."""
    with _LOCK:
        _HITS.clear()
        _WAITS.clear()
        _TOTAL[0] = 0
        _FAILED[0] = 0
        _TURN[0] = 0
        _ACTIVE[0] = None


# ------------------------------------------------------------------ 상태 검사 고리
def agent_kind(user_agent: str) -> str:
    """User-Agent → 꼴(제품 이름만 — 판 · 덧붙인 글은 버린다)."""
    text = user_agent.strip()
    if not text:
        return AGENT_NONE
    if text.lower().startswith("mozilla/"):
        return AGENT_BROWSER
    found = _AGENT_NAME.match(text.split("/", 1)[0].split(" ", 1)[0])
    return found.group(0) if found else AGENT_OTHER


def public_agent(agent: str) -> str:
    """UA 꼴 → 복사 글 · 한 줄의 꼴 — 알려진 이름(`PUBLIC_AGENTS`) · 우리 표지만 그대로.

    그 밖은 「기타」 — 사내 플랫폼 검사기 이름이 사용자가 옮겨 적는 줄에 실리지 않게 한다(이름
    그대로는 화면 표에만)."""
    if agent in (AGENT_NONE, AGENT_BROWSER, AGENT_OTHER):
        return agent
    return _PUBLIC_AGENT_NAMES.get(agent.lower(), AGENT_OTHER)


def _is_browser(headers: dict[str, str]) -> bool:
    if any(name.startswith("sec-fetch-") for name in headers):
        return True
    return headers.get("user-agent", "").lower().startswith("mozilla/")


def health_like(scope: Scope) -> ProbeHit | None:
    """상태 검사로 보이는 http 요청이면 응답 코드 빈 기록, 아니면 None."""
    path: str = scope.get("path", "")
    if path.startswith(PREFIX):
        return None
    headers = request_headers(scope)
    user_agent = headers.get("user-agent", "")
    lowered = user_agent.lower()
    agent_says = any(word in lowered for word in PROBE_AGENTS)
    browser = _is_browser(headers)
    plain = path in HEALTH_PATHS and "cookie" not in headers and not browser
    if not plain and not (agent_says and not browser):
        return None
    client = scope.get("client")
    source = str(client[0]) if isinstance(client, (tuple, list)) and client else ""
    return ProbeHit(
        at=time.time(),
        method=str(scope.get("method", "GET")),
        path=path if path in HEALTH_PATHS else OTHER_PATH,
        agent=agent_kind(user_agent),
        status=None,
        source=source,
    )


def note_hit(hit: ProbeHit, status: int | None) -> None:
    with _LOCK:
        _HITS.append(ProbeHit(hit.at, hit.method, hit.path, hit.agent, status, hit.source))
        _TOTAL[0] += 1
        if failed(status):
            _FAILED[0] += 1


def hits() -> tuple[ProbeHit, ...]:
    with _LOCK:
        return tuple(_HITS)


def total_hits() -> int:
    """이 프로세스가 뜬 뒤 적은 수(고리에서 밀려난 것까지)."""
    with _LOCK:
        return _TOTAL[0]


def total_failures() -> int:
    """`total_hits` 가운데 실패(`failed`)로 친 수 — 같은 바탕(고리에서 밀려난 것까지)."""
    with _LOCK:
        return _FAILED[0]


def failed(status: int | None) -> bool:
    """상태 검사 쪽에서 실패로 칠 답 — 응답 없음 · 400 이상(200 ~ 399 는 검사 통과 꼴)."""
    return status is None or status >= 400


def summarize(found: Iterable[ProbeHit]) -> list[HitGroup]:
    """(경로, UA 꼴) 마다 묶는다 — 많이 온 차례."""
    groups: dict[tuple[str, str], list[ProbeHit]] = {}
    for hit in found:
        groups.setdefault((hit.path, hit.agent), []).append(hit)
    summary: list[HitGroup] = []
    for (path, agent), members in groups.items():
        moments = sorted(hit.at for hit in members)
        gaps = [later - earlier for earlier, later in zip(moments, moments[1:], strict=False)]
        summary.append(
            HitGroup(
                path=path,
                agent=agent,
                count=len(members),
                interval=statistics.median(gaps) if gaps else None,
                failures=sum(1 for hit in members if failed(hit.status)),
                last_at=moments[-1],
                sources=tuple(sorted({hit.source for hit in members if hit.source})),
            )
        )
    return sorted(summary, key=lambda group: (-group.count, group.path, group.agent))


class ProbeRecorder:
    """순수 ASGI 감싸개 — 문지기보다 바깥에 서서 상태 검사로 보이는 요청과 그 응답 코드를 적는다."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        try:
            candidate = health_like(scope)
        except Exception:  # noqa: BLE001 — 적기가 앱 요청을 막지 않는다
            candidate = None
        if candidate is None:
            await self.app(scope, receive, send)
            return
        status: list[int | None] = [None]

        async def watched(message: Message) -> None:
            if message.get("type") == "http.response.start":
                status[0] = int(message.get("status", 0))
            await send(message)

        try:
            await self.app(scope, receive, watched)
        finally:
            try:
                note_hit(candidate, status[0])
            except Exception:  # noqa: BLE001
                pass


# ------------------------------------------------------------------ 창구
def refusal(scope: Scope) -> Response | None:
    """실제 개발자가 아니면 거절 답(꺼짐 · 신원 없음 · 개발자 아님 → 403, 막힘 → 503)."""
    cfg = runtime.config()
    if cfg.mode is SsoMode.BROKEN:
        return text_response(UNAVAILABLE, 503)
    if cfg.mode is not SsoMode.ON:
        return text_response(FORBIDDEN, 403)
    identity = identity_from_cookie_header(
        request_headers(scope).get("cookie"), cfg, int(time.time())
    )
    if not isinstance(identity, Identity) or not access_store.is_admin(cfg, identity.loginid):
        return text_response(FORBIDDEN, 403)
    return None


def asked_seconds(value: str | None) -> int | None:
    """`s` 칸 → 1 ~ 상한 정수, 아니면 None."""
    if value is None or not value.isascii() or not value.isdigit():
        return None
    seconds = int(value)
    return seconds if 1 <= seconds <= WAIT_LIMIT_SECONDS else None


def tab_token(value: str | None) -> str | None:
    """`tab` 칸 → 탭 표지(8 ~ 64자 영문 · 숫자 · `_` · `-`), 아니면 None."""
    if value is None or not TAB_PATTERN.fullmatch(value):
        return None
    return value


def _take_turn(tab: str) -> int | None:
    """차례를 잡는다 — 같은 탭이면 앞 기다림을 밀고, 다른 탭이 기다리는 중이면 잡지 않고 None."""
    with _LOCK:
        active = _ACTIVE[0]
        if active is not None and active[1] != tab:
            return None
        _TURN[0] += 1
        _ACTIVE[0] = (_TURN[0], tab)
        return _TURN[0]


def _holds_turn(turn: int) -> bool:
    with _LOCK:
        active = _ACTIVE[0]
        return active is not None and active[0] == turn


def _release(turn: int) -> None:
    with _LOCK:
        active = _ACTIVE[0]
        if active is not None and active[0] == turn:
            _ACTIVE[0] = None


def wait_busy() -> bool:
    with _LOCK:
        return _ACTIVE[0] is not None


def wait_records() -> tuple[WaitRecord, ...]:
    with _LOCK:
        return tuple(_WAITS)


def _note_wait(asked: int, waited: float, ended: str) -> None:
    with _LOCK:
        _WAITS.append(WaitRecord(at=time.time(), asked=asked, waited=waited, ended=ended))


def _json(
    payload: dict[str, object], *, status: int = 200, extra: dict[str, str] | None = None
) -> Response:
    return JSONResponse(payload, status_code=status, headers={**RESPONSE_HEADERS, **(extra or {})})


async def wait(request: Request) -> Response:
    """`GET WAIT_PATH?s=N&tab=T` — 응답 전 N초 기다린다(모듈 설명)."""
    refused = refusal(request.scope)
    if refused is not None:
        return refused
    asked = asked_seconds(request.query_params.get("s"))
    if asked is None:
        return text_response(BAD_SECONDS, 400)
    tab = tab_token(request.query_params.get("tab"))
    if tab is None:
        return text_response(BAD_TAB, 400)
    turn = _take_turn(tab)
    if turn is None:
        busy: dict[str, object] = {"probe": "wait", "asked": asked, "waited": 0.0}
        return _json({**busy, "mark": PROCESS_MARK, "ended": ENDED_BUSY}, status=409)
    started = _clock()
    ended = ENDED_DONE
    try:
        while True:
            left = asked - (_clock() - started)
            if left <= 0:
                break
            await _sleep(min(SLICE_SECONDS, left))
            if not _holds_turn(turn):
                ended = ENDED_SUPERSEDED
                break
            if await request.is_disconnected():
                ended = ENDED_GONE
                break
    finally:
        waited = _clock() - started
        _release(turn)
        _note_wait(asked, waited, ended)
    payload: dict[str, object] = {
        "probe": "wait",
        "asked": asked,
        "waited": round(waited, 1),
        "mark": PROCESS_MARK,
    }
    if ended == ENDED_SUPERSEDED:
        return _json({**payload, "ended": ended}, status=409)
    return _json({**payload, "ended": ended})


def watched_names(headers: dict[str, str], watch: Sequence[str]) -> tuple[list[str], list[str]]:
    present = [name for name in watch if name in headers]
    return present, [name for name in watch if name not in headers]


def glibc_version() -> str | None:
    """이 이미지의 glibc 판(`2.36` 꼴). 못 읽으면(musl · 다른 OS) `None`."""
    if sys.platform == "win32":
        return None
    try:
        text = os.confstr("CS_GNU_LIBC_VERSION")
    except (AttributeError, ValueError, OSError):
        return None
    words = (text or "").split()
    return words[-1] if len(words) == 2 and words[0] == "glibc" else None


def cgroup_version(root: Path | None = None) -> str | None:
    """cgroup 판 — 뿌리에 `cgroup.controllers` 가 있으면 v2, `memory/` 폴더면 v1."""
    base = CGROUP_ROOT if root is None else root
    try:
        if (base / "cgroup.controllers").is_file():
            return "v2"
        if (base / "memory").is_dir():
            return "v1"
    except OSError:
        return None
    return None


def host_fragment(root: Path | None = None) -> str:
    """한 줄의 이미지 조각 — `glibc <판|모름>; cgroup <v1|v2|모름>`."""
    return f"glibc {glibc_version() or UNKNOWN}; cgroup {cgroup_version(root) or UNKNOWN}"


async def header_names(request: Request) -> Response:
    """`GET HEADERS_PATH` — 받은 머리 이름의 있음 · 없음(값 없음)."""
    refused = refusal(request.scope)
    if refused is not None:
        return refused
    seen = request_headers(request.scope)
    present, absent = watched_names(seen, REQUEST_HEADER_WATCH)
    other = sorted(name for name in seen if name not in REQUEST_HEADER_WATCH)[:OTHER_HEADER_LIMIT]
    return _json(
        {"probe": "headers", "present": present, "absent": absent, "other": other},
        extra={STAGE_HEADER: STAGE_PROBE_VALUE},
    )


async def socket_probe(websocket: WebSocket) -> None:
    """`SOCKET_PATH` — 받으면 받은 머리 이름을 한 번 보내고 닫는다."""
    if refusal(websocket.scope) is not None:
        await websocket.close(code=1008)
        return
    present, absent = watched_names(request_headers(websocket.scope), SOCKET_HEADER_WATCH)
    await websocket.accept()
    await websocket.send_json({"probe": "ws", "present": present, "absent": absent})
    await websocket.close(code=1000)


async def instance(request: Request) -> Response:
    """`GET INSTANCE_PATH` — 이 프로세스 표지와 뜬 초."""
    refused = refusal(request.scope)
    if refused is not None:
        return refused
    up = max(0, round(time.time() - STARTED_AT))
    return _json({"probe": "instance", "mark": PROCESS_MARK, "up": up})


def probe_routes() -> list[BaseRoute]:
    """창구 넷 — Streamlit 예약 접두 · 통합인증 경로와 겹치지 않는다."""
    return [
        Route(WAIT_PATH, wait, methods=["GET"]),
        Route(HEADERS_PATH, header_names, methods=["GET"]),
        Route(INSTANCE_PATH, instance, methods=["GET"]),
        WebSocketRoute(SOCKET_PATH, socket_probe),
    ]


def probe_middleware() -> list[Middleware]:
    """감싸개 하나 — 진입 파일이 문지기 앞(바깥)에 둔다."""
    return [Middleware(ProbeRecorder)]
