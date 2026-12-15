# Purpose: 새 서버 무거운 계산 창구 앞 문 — 동시 상한 · 기다림 줄(줄 차례 묻기) · 같은 요청 합류 ·
# 끊긴 요청 빼기와 같은 내용 응답 기억.

"""무거운 계산 창구의 앞 문(장부 J2 · J3 — 긴 요청 · 메모리).

새 서버는 계산 · 화면 값 짓기를 **HTTP 요청 하나를 붙든 채** 동기 처리기(스레드 풀)에서 끝까지
돈다. 일꾼은 하나(파이썬 한 프로세스)라 탭 스물이 한꺼번에 HOME 을 부르면 스무 계산이 한 GIL 을
다투어 모두가 늦게 끝난다 — 합성 표본에서 혼자 0.97초인 HOME 이 20탭 동시면 마지막 39.2초,
같은 리비전 캐시 적중이어도 마지막 11.7초 · 그동안 가벼운 창구(`/shell/status`)도 최장 6.4초
`[샘플 관측 — perf-mem]`. 이 문은 그 다툼을 줄로 바꾼다.

**`HeavyGate`(ASGI — 이벤트 루프에서 돈다)**

- **무거운 창구만** 막는다(`is_heavy`): GET · HEAD 의 `/views/…` · `/figures/…` · 입장 요약
  (`/intro/summary`) · 표 CSV(`/tables/csv` — 화면 값 창구를 다시 부른다) · 시나리오 관리 월 머지 ·
  부대공정 얹기 미리보기(`/scenario-mgmt/merge/preview` · `…/extra/preview` — 리비전 둘을 맞대 짓는
  계산 · 등록 점검을 품어 몇 초, 보드 7) · 설비 시나리오 견주기와 그 엑셀
  (`/equipment-scenarios/compare` · `….xlsx` — 가용 셈을 두 번 돈다). 진행 단계 읽기
  (`/views/home/progress` — 계산하는 동안 짧게 거듭 묻는다) · 칩 누름 확인 · 자리 상자는 가볍다.
  쓰기(POST · PUT · PATCH · DELETE)와 그 밖 창구는 그대로 지난다.
- **동시 상한 + 기다림 줄**: 무거운 요청은 자리(`limit` — 기본 2)를 얻어야 안쪽 앱에 든다. 자리를
  기다리는 요청은 **이벤트 루프에서** 기다린다 — 스레드 풀 칸을 쥐지 않으므로 가벼운 창구 · 상태
  검사가 줄 뒤에 밀리지 않는다. 줄은 온 차례(FIFO)다.
- **같은 요청 합류**: 요청 줄 · 질의 · 머리가 바이트로 같은 무거운 요청(같은 탭이 다시 누름 · 앞단이
  끊은 뒤 다시 부름)이 앞 요청이 끝나기 전에 오면 계산을 다시 하지 않고 앞 요청의 답을 그대로
  받는다. 머리가 같아야 하므로(탭 표지 · 쿠키 · 설비 쌍 · 「이 등급으로 보기」) 남의 답을 받는
  일이 없다. 다른 탭끼리 같은 내용은 화면 쪽 기억(`ResponseMemory` — HOME)이 합친다.
- **끊긴 요청 빼기**: 줄에서 기다리던 요청의 손님이 끊으면(앞단 끊김 · 탭 닫힘) 그 요청을 줄에서
  뺀다 — 아무도 받지 않을 계산을 시작하지 않는다. 이미 시작한 계산은 끝까지 돈다(동기 처리기
  스레드는 멈출 수 없다 — 자리도 끝날 때 돌려준다). 끝난 답은 그 사이 합류한 다시 부름이 받는다.
- **기다림 상한**(`wait_seconds` — 기본 없음): 주면 자리를 그만큼 기다려도 못 얻은 요청에 503
  봉투(`error: busy` · `Retry-After`)로 답한다 — 앞단 끊김 값(장부 J1 — 사내 답 대기)보다 짧게
  두면 화면이 앞단의 HTML 504 대신 읽을 수 있는 거절을 받는다. 없으면 지금 앱처럼 끝까지 기다린다.
- **줄 차례 묻기**(`GET …/gate/line` — 문이 스스로 답한다): 탭 표지(`X-Capa-Tab`)가 같은 요청
  가운데 줄에서 가장 앞에 선 것의 차례(1부터 — 줄에 없으면 0)와 머리 띠 표지 글(「줄 n번째」)을
  준다. 화면은 보이는 화면 몫 받기가 길어질 때만 짧게 거듭 묻는다(보드 7 (가) — 동시 상한 · 줄
  안내). 문을 연(0) 서버도 「줄 없음」 으로 답한다.
- 설정은 환경 변수 두 칸(`CAPA_WEB_HEAVY_LIMIT` — 0 이면 문을 연다(그대로 지남) ·
  `CAPA_WEB_HEAVY_WAIT_SECONDS`)이고 `wrap` 이 읽는다. 셈(`snapshot`)은 Admin 진단 · 재기 도구가
  읽는다.

**`ResponseMemory`(스레드 — 처리기 안에서 돈다)**

같은 내용 응답 바이트를 열쇠로 기억한다(바이트 상한 LRU + 수명). 같은 열쇠를 한 스레드가 짓는 동안
온 다른 스레드는 그 답을 기다려 받는다(합류). 무엇이 「같은 내용」 인가는 부르는 화면이 열쇠로
말한다(HOME — `home_view.memory_key`). 200 JSON 응답만 기억한다. 화면은 **문을 지난 요청에만**
기억을 쓴다(`gated` — 문이 요청 범위에 표지를 단다). 그래서 문 상한 칸 하나(0)가 두 몫을 함께
끈다.

한 프로세스 전제(일꾼 1 — `scripts/run_web_server.py`)다. 서버가 다시 서면 비워진다.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import threading
import time
import weakref
from collections import OrderedDict, deque
from collections.abc import Callable, Hashable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_LOGGER = logging.getLogger(__name__)

LIMIT_ENV: Final = "CAPA_WEB_HEAVY_LIMIT"
WAIT_ENV: Final = "CAPA_WEB_HEAVY_WAIT_SECONDS"
# 동시에 안쪽 앱에 드는 무거운 요청 수. 합성 표본(편집본마다 다른 HOME 20 동시)에서 문을 열면
# 마지막 답 40초 · 순간 메모리 691MB, 2 는 31초 · 364MB, 1 은 20초 · 337MB 였다
# `[샘플 관측 — perf-mem-w10]`. 1 이 가장 빠르지만 긴 계산 하나가 모든 무거운 요청을 막는다 — 2 는
# 하나가 길어도 다른 하나(기억한 HOME 등)가 지나간다. 사내 데이터로 1 · 2 를 다시 잰다
# (`scripts/measure_web_server.py --heavy-limit`).
DEFAULT_LIMIT: Final = 2
HEAVY_METHODS: Final = frozenset({"GET", "HEAD"})
HEAVY_PREFIXES: Final = ("/views/", "/figures/")
HEAVY_PATHS: Final = frozenset(
    {
        "/intro/summary",
        "/tables/csv",
        "/scenario-mgmt/merge/preview",
        "/scenario-mgmt/extra/preview",
        "/equipment-scenarios/compare",
        "/equipment-scenarios/compare.xlsx",
    }
)
LIGHT_PATHS: Final = frozenset({"/views/home/progress", "/views/home/chip-check"})
LIGHT_PREFIXES: Final = ("/views/pending/",)
# 기다림 상한을 넘긴 요청의 거절(봉투 꼴 — `api.app.refusal` 과 같은 칸).
BUSY_STATUS: Final = 503
BUSY_CODE: Final = "busy"
BUSY_TEXT: Final = "요청이 몰려 기다림이 길어졌습니다 — 잠시 뒤 다시 엽니다."
BUSY_RETRY_SECONDS: Final = 5
# 줄 차례 묻기(문이 스스로 답하는 가벼운 읽기 — 화면 값 창구 앞머리 밖) · 탭 표지 머리(화면
# `api/client.ts` 가 모든 창구 요청에 싣는 `X-Capa-Tab` — `identity_gate.TAB_HEADER` 와 같은 이름) ·
# 머리 띠 표지 글.
LINE_PATH: Final = "/gate/line"
TAB_HEADER: Final = b"x-capa-tab"
LINE_TEXT: Final = "줄 {n}번째"
# 문을 지난 요청 표지(요청 범위 칸) — 화면 쪽 응답 기억(`ResponseMemory`)은 이 표지가 든 요청에만
# 쓴다. 문을 연(0) 서버 · 문을 꽂지 않은 앱은 지금처럼 요청마다 짓는다(물러서기 한 칸).
GATED_KEY: Final = "capa.heavy_gate"


def route_path(scope: Scope) -> str:
    """묶음 안에서의 경로 — 바깥 `Mount` 가 든 앞머리(`root_path` — `/api/v1`)를 뗀다."""
    path = str(scope.get("path", ""))
    root = str(scope.get("root_path", ""))
    if root and path.startswith(root):
        path = path[len(root) :]
    return path or "/"


def is_heavy(scope: Scope) -> bool:
    """이 요청이 무거운 계산 창구인가(GET · HEAD 의 화면 값 · 그림과 `HEAVY_PATHS`)."""
    if scope.get("type") != "http" or str(scope.get("method", "")).upper() not in HEAVY_METHODS:
        return False
    path = route_path(scope)
    if path in LIGHT_PATHS or path.startswith(LIGHT_PREFIXES):
        return False
    return path in HEAVY_PATHS or path.startswith(HEAVY_PREFIXES)


def gated(scope: Scope) -> bool:
    """이 요청이 열린 문(상한 1 이상)을 지났나 — 응답 기억을 쓸 수 있나."""
    return bool(scope.get(GATED_KEY))


def request_key(scope: Scope) -> tuple[Any, ...]:
    """합류 열쇠 — 요청 줄 · 질의 · 머리가 바이트로 같아야 같은 요청이다(다른 탭 · 다른 사람은
    머리가 달라 합류하지 않는다)."""
    headers = tuple((bytes(name), bytes(value)) for name, value in scope.get("headers", []))
    return (
        str(scope.get("method", "")).upper(),
        str(scope.get("root_path", "")),
        str(scope.get("path", "")),
        bytes(scope.get("query_string", b"")),
        headers,
    )


def read_limit(raw: str | None) -> int:
    """동시 상한 칸 — 비었거나 꼴이 틀리면 기본값, 0 이면 문을 연다(음수도 0)."""
    text = (raw or "").strip()
    if not text:
        return DEFAULT_LIMIT
    try:
        value = int(text)
    except ValueError:
        _LOGGER.warning(
            "%s 값을 읽지 못해 기본값으로 둡니다 — 받은 값 %r · 기본 %d",
            LIMIT_ENV,
            text,
            DEFAULT_LIMIT,
        )
        return DEFAULT_LIMIT
    return max(value, 0)


def read_wait(raw: str | None) -> float | None:
    """기다림 상한 칸(초) — 비었거나 0 이하 · 꼴이 틀리면 없음(끝까지 기다림)."""
    text = (raw or "").strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        _LOGGER.warning("%s 값을 읽지 못해 기다림 상한 없이 둡니다 — 받은 값 %r", WAIT_ENV, text)
        return None
    return value if math.isfinite(value) and value > 0 else None


def tab_of(scope: Scope) -> str:
    """요청의 탭 표지(머리 값 — 없으면 빈 글). 줄 차례를 가르는 표지일 뿐 신원이 아니다."""
    for name, value in scope.get("headers", []):
        if bytes(name).lower() == TAB_HEADER:
            return bytes(value).decode("latin-1").strip()
    return ""


def line_messages(position: int) -> list[Message]:
    """줄 차례 답(봉투 꼴 200 — 바깥 `ApiHeaders` 가 창구 머리를 단다). 0 이면 표지 글 없음."""
    data = {"position": position, "text": LINE_TEXT.format(n=position) if position else None}
    body = json.dumps(
        {"data": data, "alerts": [], "versions": {}}, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return [
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"cache-control", b"no-store"),
            ],
        },
        {"type": "http.response.body", "body": body},
    ]


def busy_messages() -> list[Message]:
    """기다림 상한을 넘긴 요청의 503 봉투(머리 `Retry-After`)."""
    body = json.dumps(
        {"data": None, "alerts": [], "versions": {}, "error": BUSY_CODE, "message": BUSY_TEXT},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return [
        {
            "type": "http.response.start",
            "status": BUSY_STATUS,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"retry-after", str(BUSY_RETRY_SECONDS).encode("ascii")),
            ],
        },
        {"type": "http.response.body", "body": body},
    ]


def _copy(message: Message) -> Message:
    """보낸 메시지 한 벌 — 안쪽 감싸개가 머리 목록을 고쳐도 합류한 요청이 받을 것은 그대로."""
    out = dict(message)
    if "headers" in out:
        out["headers"] = [(bytes(name), bytes(value)) for name, value in out["headers"]]
    return out


@dataclass
class GateCounts:
    """문이 본 셈(프로세스 수명) — Admin 진단 · 재기 도구가 읽는다."""

    heavy: int = 0
    started: int = 0
    joined: int = 0
    dropped: int = 0
    # 손님이 끊었지만 이미 시작해 끝까지 돈 계산(답은 그 사이 합류한 다시 부름이 받는다).
    left_running: int = 0
    busy: int = 0
    active_peak: int = 0
    queued_peak: int = 0
    wait_max_seconds: float = 0.0


class _Slots:
    """자리 셈(이벤트 루프 하나) — 온 차례로 넘긴다. 자리를 넘길 때 `active` 는 그대로다."""

    def __init__(self, limit: int, counts: GateCounts) -> None:
        self.limit = limit
        self.active = 0
        self.waiting: deque[asyncio.Future[None]] = deque()
        # 줄에 선 표 → 그 요청의 탭 표지(줄 차례 묻기 몫 — 표가 줄을 떠나면 함께 지운다).
        self.tags: dict[asyncio.Future[None], str] = {}
        self.counts = counts

    def queued(self) -> int:
        """줄 길이 — 다른 스레드(Admin 진단)가 읽어도 되게 줄을 훑지 않고 길이만 본다(빠진 표는
        그 자리에서 줄에서 지운다)."""
        return len(self.waiting)

    def position(self, tag: str) -> int:
        """그 탭 표지 요청 가운데 줄에서 가장 앞에 선 것의 차례(1부터) — 줄에 없으면 0."""
        if not tag:
            return 0
        at = 0
        for ticket in list(self.waiting):
            if ticket.done():
                continue
            at += 1
            if self.tags.get(ticket) == tag:
                return at
        return 0

    async def acquire(self, timeout: float | None, tag: str = "") -> bool:
        """자리를 얻으면 참, 기다림 상한을 넘기면 거짓. 취소되면 줄에서 빠진다."""
        if self.active < self.limit and not self.waiting:
            self.active += 1
            return True
        ticket: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.waiting.append(ticket)
        self.tags[ticket] = tag
        self.counts.queued_peak = max(self.counts.queued_peak, self.queued())
        try:
            await asyncio.wait({ticket}, timeout=timeout)
        except asyncio.CancelledError:
            self._leave(ticket)
            raise
        if ticket.done():
            return True
        self._leave(ticket)
        return False

    def _leave(self, ticket: asyncio.Future[None]) -> None:
        self.tags.pop(ticket, None)
        if ticket.done() and not ticket.cancelled():
            # 빠지려는 순간 자리를 넘겨받았다 — 다음 차례로 넘긴다.
            self.release()
            return
        ticket.cancel()
        try:
            self.waiting.remove(ticket)
        except ValueError:
            pass

    def release(self) -> None:
        while self.waiting:
            ticket = self.waiting.popleft()
            self.tags.pop(ticket, None)
            if not ticket.done():
                ticket.set_result(None)
                return
        self.active -= 1


@dataclass
class _Flight:
    """같은 요청 하나의 계산 — 처음 온 요청이 세우고 합류한 요청이 함께 기다린다."""

    key: tuple[Any, ...]
    request: Message
    tag: str = ""
    done: asyncio.Event = field(default_factory=asyncio.Event)
    messages: list[Message] = field(default_factory=list)
    error: Exception | None = None
    started: bool = False
    waiters: int = 0
    task: asyncio.Future[None] | None = None
    queued_at: float = field(default_factory=time.monotonic)

    async def receive(self) -> Message:
        """안쪽 앱의 받기 — 첫 메시지 뒤에는 끝까지 기다린다(합류한 손님이 남았을 수 있다)."""
        if self.request:
            first, self.request = self.request, {}
            return first
        await asyncio.Event().wait()
        return {"type": "http.disconnect"}

    async def record(self, message: Message) -> None:
        self.messages.append(_copy(message))


@dataclass
class _LoopState:
    loop: asyncio.AbstractEventLoop
    slots: _Slots
    flights: dict[tuple[Any, ...], _Flight] = field(default_factory=dict)


class HeavyGate:
    """무거운 계산 창구 앞 문(순수 ASGI) — 머리말 참고."""

    def __init__(
        self, app: ASGIApp, *, limit: int = DEFAULT_LIMIT, wait_seconds: float | None = None
    ) -> None:
        self.app = app
        self.limit = max(int(limit), 0)
        self.wait_seconds = wait_seconds
        self.counts = GateCounts()
        self._state: _LoopState | None = None

    @classmethod
    def from_env(cls, app: ASGIApp, environ: Mapping[str, str] | None = None) -> HeavyGate:
        env = os.environ if environ is None else environ
        return cls(
            app, limit=read_limit(env.get(LIMIT_ENV)), wait_seconds=read_wait(env.get(WAIT_ENV))
        )

    def _loop_state(self) -> _LoopState:
        loop = asyncio.get_running_loop()
        state = self._state
        if state is None or state.loop is not loop:
            # 이벤트 루프가 바뀌면(시험의 요청마다 새 루프) 자리 · 합류를 새로 센다.
            state = _LoopState(loop=loop, slots=_Slots(self.limit, self.counts))
            self._state = state
        return state

    def snapshot(self) -> dict[str, Any]:
        """지금 자리 · 줄과 지금까지의 셈."""
        state = self._state
        active = 0 if state is None else state.slots.active
        queued = 0 if state is None else state.slots.queued()
        counts = self.counts
        return {
            "limit": self.limit,
            "wait_seconds": self.wait_seconds,
            "active": active,
            "queued": queued,
            "heavy": counts.heavy,
            "started": counts.started,
            "joined": counts.joined,
            "dropped": counts.dropped,
            "left_running": counts.left_running,
            "busy": counts.busy,
            "active_peak": counts.active_peak,
            "queued_peak": counts.queued_peak,
            "wait_max_seconds": round(counts.wait_max_seconds, 3),
        }

    def line_position(self, tag: str) -> int:
        """이 이벤트 루프의 줄에서 그 탭 요청의 차례(문을 열었거나 줄이 없으면 0)."""
        state = self._state
        if self.limit <= 0 or state is None or state.loop is not asyncio.get_running_loop():
            return 0
        return state.slots.position(tag)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope.get("type") == "http"
            and str(scope.get("method", "")).upper() in HEAVY_METHODS
            and route_path(scope) == LINE_PATH
        ):
            # 줄 차례 묻기 — 문을 연 서버도 답한다(「줄 없음」).
            for message in line_messages(self.line_position(tab_of(scope))):
                await send(message)
            return
        if self.limit <= 0 or not is_heavy(scope):
            await self.app(scope, receive, send)
            return
        first = await receive()
        if first.get("type") != "http.request" or first.get("body") or first.get("more_body"):
            # 본문이 든 읽기(무거운 창구에는 없는 꼴)는 막지 않고 받은 메시지를 다시 준다.
            await self.app(scope, _replayed(first, receive), send)
            return
        state = self._loop_state()
        self.counts.heavy += 1
        key = request_key(scope)
        flight = state.flights.get(key)
        if flight is None:
            flight = _Flight(key=key, request=dict(first), tag=tab_of(scope))
            state.flights[key] = flight
            inner = {**scope, GATED_KEY: True}
            flight.task = asyncio.ensure_future(self._fly(state, flight, inner))
        else:
            self.counts.joined += 1
        flight.waiters += 1
        try:
            left = await _wait_or_leave(flight.done, receive)
        finally:
            flight.waiters -= 1
        if left:
            if not flight.started:
                self.counts.dropped += 1
                _LOGGER.info("손님이 끊어 무거운 요청을 줄에서 뺐습니다 — %s", route_path(scope))
                if flight.waiters == 0 and flight.task is not None:
                    # 아무도 받지 않을 계산은 시작하지 않는다(자리를 얻기 전).
                    if state.flights.get(key) is flight:
                        del state.flights[key]
                    flight.task.cancel()
            else:
                self.counts.left_running += 1
            return
        if flight.error is not None:
            raise flight.error
        if not flight.messages:
            # 합류한 답이 없다(일어나지 않을 갈래) — 스스로 부른다.
            await self.app(scope, _replayed(first, receive), send)
            return
        for message in flight.messages:
            await send(_copy(message))

    async def _fly(self, state: _LoopState, flight: _Flight, scope: Scope) -> None:
        """자리를 얻어 안쪽 앱을 한 번 부르고 보낸 메시지를 적는다(합류한 요청 모두가 받는다)."""
        slots = state.slots
        try:
            got = await slots.acquire(self.wait_seconds, flight.tag)
        except asyncio.CancelledError:
            flight.done.set()
            raise
        waited = time.monotonic() - flight.queued_at
        if not got:
            self.counts.busy += 1
            _LOGGER.warning(
                "무거운 요청이 %.1f초 기다려 자리를 얻지 못해 바쁨으로 답했습니다 — %s",
                waited,
                route_path(scope),
            )
            flight.messages = busy_messages()
            if state.flights.get(flight.key) is flight:
                del state.flights[flight.key]
            flight.done.set()
            return
        flight.started = True
        counts = self.counts
        counts.started += 1
        counts.active_peak = max(counts.active_peak, slots.active)
        counts.wait_max_seconds = max(counts.wait_max_seconds, waited)
        try:
            await self.app(scope, flight.receive, flight.record)
        except Exception as error:  # noqa: BLE001 — 합류한 요청 모두에 같은 오류를 돌려준다
            flight.error = error
        finally:
            slots.release()
            if state.flights.get(flight.key) is flight:
                del state.flights[flight.key]
            flight.done.set()


def _replayed(first: Message, receive: Receive) -> Receive:
    """받은 첫 메시지를 먼저 다시 주는 받기."""
    pending = [first]

    async def again() -> Message:
        if pending:
            return pending.pop()
        return await receive()

    return again


async def _until_disconnect(receive: Receive) -> None:
    while True:
        message = await receive()
        if message.get("type") == "http.disconnect":
            return
        if not message.get("more_body"):
            # 본문이 끝난 뒤에도 곧바로 메시지를 주는 받기(끊김을 알리지 않는 손님) — 끊김은 더
            # 보지 않는다(헛돌며 이벤트 루프를 붙들지 않게).
            await asyncio.Event().wait()


async def _wait_or_leave(done: asyncio.Event, receive: Receive) -> bool:
    """계산이 끝나기를 기다린다 — 그 전에 손님이 끊으면 참(끝났으면 끊김보다 답이 먼저)."""
    finished = asyncio.ensure_future(done.wait())
    gone = asyncio.ensure_future(_until_disconnect(receive))
    try:
        await asyncio.wait({finished, gone}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in (finished, gone):
            if not task.done():
                task.cancel()
    return not done.is_set()


# 마지막으로 감싼 문 — Admin 진단 · 재기 도구가 셈을 읽는다(시험이 새로 감싸면 바뀐다).
_GATES: weakref.WeakValueDictionary[str, HeavyGate] = weakref.WeakValueDictionary()


def wrap(app: ASGIApp, environ: Mapping[str, str] | None = None) -> HeavyGate:
    """창구 묶음을 문으로 감싼다(환경 변수 두 칸 — `from_env`)."""
    gate = HeavyGate.from_env(app, environ)
    _GATES["current"] = gate
    _LOGGER.info(
        "무거운 계산 창구 문 — 동시 %s · 기다림 상한 %s",
        gate.limit if gate.limit > 0 else "열림",
        "없음" if gate.wait_seconds is None else f"{gate.wait_seconds:g}초",
    )
    return gate


def snapshot() -> dict[str, Any] | None:
    """지금 문의 셈(감싼 문이 없으면 None)."""
    gate = _GATES.get("current")
    return None if gate is None else gate.snapshot()


def diag_lines() -> list[str]:
    """Admin 진단에 보일 두 줄 — 문 셈 · HOME 응답 기억 셈(문을 꽂지 않은 서버는 그렇다고 한 줄)."""
    from capa_simulation.api.home_view import MEMORY

    shot = snapshot()
    if shot is None or shot["limit"] <= 0:
        gate = "무거운 계산 문 — 열림(상한 없음 · 응답 기억 안 씀)"
    else:
        wait = "없음" if shot["wait_seconds"] is None else f"{shot['wait_seconds']:g}초"
        gate = (
            f"무거운 계산 문 — 동시 {shot['active']}/{shot['limit']}"
            f" · 줄 {shot['queued']}(최고 {shot['queued_peak']}) · 합류 {shot['joined']}"
            f" · 끊겨 뺌 {shot['dropped']} · 바쁨 {shot['busy']} · 기다림 상한 {wait}"
            f" · 가장 긴 기다림 {shot['wait_max_seconds']:.1f}초"
        )
    held = MEMORY.snapshot()
    memory = (
        f"HOME 응답 기억 — {held['entries']}개 {held['bytes'] / 2**20:.1f}MB"
        f"/{held['max_bytes'] / 2**20:.0f}MB · 적중 {held['hits']} · 지음 {held['misses']}"
        f" · 합류 {held['joined']}"
    )
    return [gate, memory]


# --------------------------------------------------------------------------- 같은 내용 응답 기억
@dataclass
class _Held:
    body: bytes
    media_type: str
    at: float


@dataclass(frozen=True)
class Unkept:
    """기억하지 말 답(짓는 쪽이 고른다 — 계산이 멈춘 장면처럼 다음 요청이 다시 지어야 할 것)."""

    response: Response


@dataclass
class _Pending:
    event: threading.Event = field(default_factory=threading.Event)
    held: _Held | None = None


# 기억하는 응답 머리 — 이 밖의 머리(쿠키 등)가 든 응답은 남에게 줄 수 없어 기억하지 않는다.
_PLAIN_HEADERS: Final = frozenset({b"content-length", b"content-type"})


class ResponseMemory:
    """같은 내용 응답 바이트 기억(스레드 안전) — 바이트 상한 LRU · 수명 · 같은 열쇠 합류."""

    def __init__(
        self,
        *,
        max_bytes: int,
        seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_bytes = int(max_bytes)
        self.seconds = float(seconds)
        self._clock = clock
        self._lock = threading.Lock()
        self._items: OrderedDict[Hashable, _Held] = OrderedDict()
        self._flights: dict[Hashable, _Pending] = {}
        self._bytes = 0
        self.hits = 0
        self.misses = 0
        self.joined = 0

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._bytes = 0

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "entries": len(self._items),
                "bytes": self._bytes,
                "max_bytes": self.max_bytes,
                "seconds": self.seconds,
                "hits": self.hits,
                "misses": self.misses,
                "joined": self.joined,
            }

    def _fresh(self, key: Hashable) -> _Held | None:
        held = self._items.get(key)
        if held is None:
            return None
        if self._clock() - held.at >= self.seconds:
            del self._items[key]
            self._bytes -= len(held.body)
            return None
        self._items.move_to_end(key)
        return held

    def _keep(self, key: Hashable, held: _Held) -> None:
        old = self._items.pop(key, None)
        if old is not None:
            self._bytes -= len(old.body)
        if len(held.body) > self.max_bytes:
            return
        self._items[key] = held
        self._bytes += len(held.body)
        while self._bytes > self.max_bytes and self._items:
            _key, dropped = self._items.popitem(last=False)
            self._bytes -= len(dropped.body)

    def serve(self, key: Hashable, build: Callable[[], Response | Unkept]) -> Response:
        """기억한 답(또는 같은 열쇠를 짓는 중인 답)을 주고, 없으면 지어 기억한다(`Unkept` 로 감싼
        답은 그 요청에만 준다)."""
        with self._lock:
            held = self._fresh(key)
            if held is not None:
                self.hits += 1
                return _answer(held)
            pending = self._flights.get(key)
            lead = pending is None
            if pending is None:
                pending = _Pending()
                self._flights[key] = pending
            else:
                self.joined += 1
        if not lead:
            pending.event.wait()
            if pending.held is not None:
                return _answer(pending.held)
            # 앞선 짓기가 기억할 답을 내지 못했다(거절 · 오류 · 기억하지 말 답) — 스스로 짓는다.
            return _unwrapped(build())
        made: _Held | None = None
        try:
            built = build()
            if isinstance(built, Unkept):
                return built.response
            made = _storable(built, self._clock())
            return built
        finally:
            with self._lock:
                self._flights.pop(key, None)
                self.misses += 1
                if made is not None:
                    self._keep(key, made)
            pending.held = made
            pending.event.set()


def _storable(response: Response, now: float) -> _Held | None:
    """남에게 그대로 줄 수 있는 답이면 그 바이트(200 · JSON · 뒷일 없음 · 쿠키 등 머리 없음)."""
    if response.status_code != 200 or response.background is not None:
        return None
    media_type = response.media_type or ""
    if not media_type.startswith("application/json"):
        return None
    if any(bytes(name).lower() not in _PLAIN_HEADERS for name, _value in response.raw_headers):
        return None
    return _Held(body=bytes(response.body), media_type=media_type, at=now)


def _unwrapped(built: Response | Unkept) -> Response:
    return built.response if isinstance(built, Unkept) else built


def _answer(held: _Held) -> Response:
    return Response(content=held.body, status_code=200, media_type=held.media_type)
