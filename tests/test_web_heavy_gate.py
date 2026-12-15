# Purpose: 새 서버 무거운 계산 창구 앞 문의 동시 상한 · 줄 차례 · 합류 · 끊긴 요청 빼기를 지킨다.

"""무거운 계산 창구 앞 문(`api.heavy_gate.HeavyGate` — 장부 J2)과 같은 내용 응답 기억
(`ResponseMemory` — 스레드 합류 · 200 JSON 만 · 바이트 상한 · 수명).

한 이벤트 루프에서 요청 여럿을 함께 부른다(`asgi_driver.http` 는 요청마다 새 루프라 줄을 못 본다).
안쪽 앱은 시험이 놓아줄 때까지 기다리는 가짜(순수 ASGI)와 스레드 풀 동기 처리기(Starlette) 둘이다.
실제 창구 묶음에 꽂은 꼴(`ApiHeaders(UnhandledGate(wrap(api_app())))` — 꽂기는 진입 갈래 몫)도 합성
저장소로 한 번 부른다.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import threading
import time
from collections.abc import Awaitable, Callable, Coroutine
from pathlib import Path
from typing import Any, TypeVar

import pytest
from child_env import narrow_child_env
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route
from starlette.types import Message, Receive, Scope, Send

from capa_simulation.api import heavy_gate
from capa_simulation.api.heavy_gate import HeavyGate, ResponseMemory, Unkept

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ROOT = "/api/v1"
T = TypeVar("T")


# --------------------------------------------------------------------------- 운전기
class Call:
    """요청 하나 — `leave` 를 놓으면 손님이 끊는다."""

    def __init__(self, path: str, *, tab: str = "t1", method: str = "GET") -> None:
        route, _, query = path.partition("?")
        self.scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": ROOT + route,
            "raw_path": (ROOT + route).encode("ascii"),
            "root_path": ROOT,
            "query_string": query.encode("ascii"),
            "headers": [(b"x-capa-tab", tab.encode("ascii"))],
            "client": ("127.0.0.1", 50000),
            "server": ("127.0.0.1", 8781),
        }
        self.leave = asyncio.Event()
        self.sent: list[Message] = []
        self._first = True

    async def receive(self) -> Message:
        if self._first:
            self._first = False
            return {"type": "http.request", "body": b"", "more_body": False}
        await self.leave.wait()
        return {"type": "http.disconnect"}

    async def send(self, message: Message) -> None:
        self.sent.append(message)

    async def run(self, app: Callable[[Scope, Receive, Send], Awaitable[None]]) -> Call:
        await app(self.scope, self.receive, self.send)
        return self

    @property
    def status(self) -> int | None:
        start = [m for m in self.sent if m["type"] == "http.response.start"]
        return int(start[0]["status"]) if start else None

    @property
    def body(self) -> bytes:
        return b"".join(
            bytes(m.get("body", b"")) for m in self.sent if m["type"] == "http.response.body"
        )

    def header(self, name: str) -> str | None:
        start = [m for m in self.sent if m["type"] == "http.response.start"]
        for key, value in start[0]["headers"] if start else []:
            if bytes(key).decode("latin-1").lower() == name:
                return bytes(value).decode("latin-1")
        return None


class HeldApp:
    """시험이 놓아줄 때까지 답하지 않는 안쪽 앱 — 든 차례 · 동시 수 · 부른 수를 적는다."""

    def __init__(self) -> None:
        self.order: list[str] = []
        self.now = 0
        self.most = 0
        self.calls: dict[str, int] = {}
        self.release: dict[str, asyncio.Event] = {}
        self.entered: dict[str, asyncio.Event] = {}
        self.fail: set[str] = set()

    def _event(self, table: dict[str, asyncio.Event], name: str) -> asyncio.Event:
        if name not in table:
            table[name] = asyncio.Event()
        return table[name]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        name = f"{scope['path'][len(ROOT) :]}?{bytes(scope['query_string']).decode()}"
        name = name.rstrip("?")
        self.order.append(name)
        self.calls[name] = self.calls.get(name, 0) + 1
        self.now += 1
        self.most = max(self.most, self.now)
        self._event(self.entered, name).set()
        try:
            await self._event(self.release, name).wait()
            if name in self.fail:
                raise RuntimeError(f"넘어짐 {name}")
            body = json.dumps({"data": name}).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-type", b"application/json")],
                }
            )
            await send({"type": "http.response.body", "body": body})
        finally:
            self.now -= 1

    def let_go(self, name: str) -> None:
        self._event(self.release, name).set()

    async def wait_entered(self, name: str) -> None:
        await asyncio.wait_for(self._event(self.entered, name).wait(), 5)


async def _settle() -> None:
    """줄 세우기 · 자리 넘김이 이벤트 루프에서 다 돌게 몇 바퀴 양보한다."""
    for _ in range(20):
        await asyncio.sleep(0)


def _run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(asyncio.wait_for(coro, 20))


# --------------------------------------------------------------------------- 가르기 · 설정
@pytest.mark.parametrize(
    ("method", "path", "heavy"),
    [
        ("GET", "/views/home", True),
        ("HEAD", "/views/home", True),
        ("GET", "/views/process-capa-detail/sheet.xlsx", True),
        ("GET", "/views/calculation-result/required", True),
        ("GET", "/figures/calculation-result/securement-heatmap", True),
        ("GET", "/intro/summary", True),
        ("GET", "/tables/csv", True),
        ("GET", "/scenario-mgmt/merge/preview", True),
        ("GET", "/scenario-mgmt/extra/preview", True),
        ("HEAD", "/scenario-mgmt/extra/preview", True),
        ("GET", "/equipment-scenarios/compare", True),
        ("GET", "/equipment-scenarios/compare.xlsx", True),
        ("POST", "/scenario-mgmt/merge", False),
        ("POST", "/scenario-mgmt/extra", False),
        ("GET", "/scenario-mgmt/shift/preview", False),
        ("GET", "/views/home/progress", False),
        ("GET", "/views/home/chip-check", False),
        ("GET", "/views/pending/voc", False),
        ("GET", "/shell/status", False),
        ("GET", "/me", False),
        ("GET", "/intro/shell", False),
        ("POST", "/views/standard-target/availability", False),
        ("POST", "/scenario-mgmt/list", False),
    ],
)
def test_only_heavy_reads_are_gated(method: str, path: str, heavy: bool) -> None:
    scope = Call(path, method=method).scope
    assert heavy_gate.is_heavy(scope) is heavy
    assert heavy_gate.route_path(scope) == path


def test_the_two_derive_previews_are_routes_of_the_derive_module() -> None:
    """문 목록의 월 머지 · 부대공정 얹기 미리보기는 그 창구 모듈이 꽂는 GET 경로 그대로다(보드 7 —
    몇 초 걸리는 계산 미리보기라 동시 상한 안)."""
    from capa_simulation.api import scenario_derive

    gets = {
        route.path
        for route in scenario_derive.routes()
        if "GET" in (getattr(route, "methods", None) or ())
    }
    previews = {path for path in heavy_gate.HEAVY_PATHS if path.startswith("/scenario-mgmt/")}
    assert previews == {"/scenario-mgmt/merge/preview", "/scenario-mgmt/extra/preview"}
    assert previews <= gets


def test_the_comparison_and_its_file_are_gated_where_they_are_routed() -> None:
    """설비 시나리오 견주기와 그 엑셀은 가용 셈을 두 번 돈다 — 문 목록이 창구 모듈이 꽂는 경로
    그대로다(같은 견주기의 표 CSV 는 `/tables/csv` 로 이미 문 안이다)."""
    from capa_simulation.api import equipment_scenario_compare

    routed = {str(getattr(route, "path", "")) for route in equipment_scenario_compare.routes()}
    gated = {path for path in heavy_gate.HEAVY_PATHS if path.startswith("/equipment-scenarios/")}
    assert gated == routed


def test_the_two_settings_read_from_the_environment() -> None:
    assert heavy_gate.read_limit(None) == heavy_gate.DEFAULT_LIMIT
    assert heavy_gate.read_limit("") == heavy_gate.DEFAULT_LIMIT
    assert heavy_gate.read_limit("x") == heavy_gate.DEFAULT_LIMIT
    assert heavy_gate.read_limit(" 3 ") == 3
    assert heavy_gate.read_limit("0") == 0
    assert heavy_gate.read_limit("-2") == 0
    assert heavy_gate.read_wait(None) is None
    assert heavy_gate.read_wait("0") is None
    assert heavy_gate.read_wait("nan") is None
    assert heavy_gate.read_wait("x") is None
    assert heavy_gate.read_wait("45") == 45.0
    gate = HeavyGate.from_env(HeldApp(), {heavy_gate.LIMIT_ENV: "4", heavy_gate.WAIT_ENV: "30"})
    assert (gate.limit, gate.wait_seconds) == (4, 30.0)
    gate = heavy_gate.wrap(HeldApp(), {})
    assert (gate.limit, gate.wait_seconds) == (heavy_gate.DEFAULT_LIMIT, None)
    assert heavy_gate.snapshot() == gate.snapshot()


def test_the_admin_lines_say_open_or_the_counts() -> None:
    held = HeavyGate(HeldApp(), limit=0)
    heavy_gate._GATES["current"] = held
    lines = heavy_gate.diag_lines()
    assert lines[0] == "무거운 계산 문 — 열림(상한 없음 · 응답 기억 안 씀)"
    assert lines[1].startswith("HOME 응답 기억 — ")
    gate = heavy_gate.wrap(HeldApp(), {heavy_gate.WAIT_ENV: "45"})
    first = heavy_gate.diag_lines()[0]
    assert first.startswith(f"무거운 계산 문 — 동시 0/{gate.limit} · 줄 0(최고 0)")
    assert "기다림 상한 45초" in first


# --------------------------------------------------------------------------- 상한 · 줄
def test_light_reads_and_writes_pass_straight_through() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=1)

    async def go() -> list[Call]:
        calls = [
            Call("/shell/status"),
            Call("/views/home/progress"),
            Call("/scenario-edits/revision", method="POST"),
        ]
        tasks = [asyncio.ensure_future(call.run(gate)) for call in calls]
        await _settle()
        # 상한 1 이어도 셋이 함께 들었다 — 문이 막지 않는다.
        assert inner.now == 3
        for name in ("/shell/status", "/views/home/progress", "/scenario-edits/revision"):
            inner.let_go(name)
        return list(await asyncio.gather(*tasks))

    calls = _run(go())
    assert [call.status for call in calls] == [200, 200, 200]
    assert gate.counts.heavy == 0


def test_heavy_reads_wait_in_arrival_order_up_to_the_limit() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=2)
    names = [f"/views/home?n={index}" for index in range(5)]

    async def go() -> None:
        tasks = []
        for name in names:
            tasks.append(asyncio.ensure_future(Call(name).run(gate)))
            await _settle()
        assert inner.now == 2
        assert gate.snapshot()["queued"] == 3
        for name in names:
            await inner.wait_entered(name)
            inner.let_go(name)
            await _settle()
        await asyncio.gather(*tasks)

    _run(go())
    assert inner.order == names
    assert inner.most == 2
    shot = gate.snapshot()
    assert (shot["heavy"], shot["started"], shot["active"], shot["queued"]) == (5, 5, 0, 0)
    assert (shot["active_peak"], shot["queued_peak"]) == (2, 3)


def test_the_limit_zero_opens_the_gate() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=0)

    async def go() -> None:
        tasks = [asyncio.ensure_future(Call(f"/views/home?n={i}").run(gate)) for i in range(3)]
        await _settle()
        assert inner.now == 3
        for index in range(3):
            inner.let_go(f"/views/home?n={index}")
        await asyncio.gather(*tasks)

    _run(go())
    assert gate.counts.heavy == 0


# --------------------------------------------------------------------------- 합류
def test_identical_requests_join_one_computation_but_other_tabs_do_not() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=2)

    async def go() -> list[Call]:
        same = [Call("/views/home?source=revision:r1", tab="t1") for _ in range(3)]
        other = Call("/views/home?source=revision:r1", tab="t2")
        tasks = [asyncio.ensure_future(call.run(gate)) for call in [*same, other]]
        await _settle()
        inner.let_go("/views/home?source=revision:r1")
        return list(await asyncio.gather(*tasks))

    calls = _run(go())
    # 같은 탭 셋은 한 번 · 다른 탭은 따로(머리가 다르면 남의 답을 받지 않는다).
    assert inner.calls == {"/views/home?source=revision:r1": 2}
    assert [call.status for call in calls] == [200, 200, 200, 200]
    assert len({call.body for call in calls}) == 1
    assert gate.counts.joined == 2


def test_a_queued_request_whose_client_left_is_dropped_and_frees_nothing_it_did_not_hold() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=1)

    async def go() -> tuple[Call, Call, Call]:
        first = Call("/views/home?n=1")
        cut = Call("/views/home?n=2")
        late = Call("/views/home?n=3")
        t1 = asyncio.ensure_future(first.run(gate))
        await inner.wait_entered("/views/home?n=1")
        t2 = asyncio.ensure_future(cut.run(gate))
        await _settle()
        assert gate.snapshot()["queued"] == 1
        cut.leave.set()
        await t2
        await _settle()
        assert gate.snapshot()["queued"] == 0
        t3 = asyncio.ensure_future(late.run(gate))
        await _settle()
        inner.let_go("/views/home?n=1")
        await inner.wait_entered("/views/home?n=3")
        assert inner.most == 1
        inner.let_go("/views/home?n=3")
        await asyncio.gather(t1, t3)
        return first, cut, late

    first, cut, late = _run(go())
    assert "/views/home?n=2" not in inner.calls
    assert (first.status, cut.status, late.status) == (200, None, 200)
    shot = gate.snapshot()
    assert (shot["dropped"], shot["started"], shot["active"]) == (1, 2, 0)


def test_a_started_computation_runs_to_the_end_and_a_retry_joins_it() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=1)

    async def go() -> tuple[Call, Call]:
        cut = Call("/views/home?n=1")
        retry = Call("/views/home?n=1")
        t1 = asyncio.ensure_future(cut.run(gate))
        await inner.wait_entered("/views/home?n=1")
        cut.leave.set()
        await t1
        t2 = asyncio.ensure_future(retry.run(gate))
        await _settle()
        inner.let_go("/views/home?n=1")
        await t2
        return cut, retry

    cut, retry = _run(go())
    assert inner.calls == {"/views/home?n=1": 1}
    assert (cut.status, retry.status) == (None, 200)
    shot = gate.snapshot()
    assert (shot["left_running"], shot["joined"], shot["dropped"], shot["active"]) == (1, 1, 0, 0)


def test_an_error_reaches_every_joined_request() -> None:
    inner = HeldApp()
    inner.fail.add("/views/home?n=1")
    gate = HeavyGate(inner, limit=1)

    async def go() -> list[BaseException | Call]:
        calls = [Call("/views/home?n=1") for _ in range(2)]
        tasks = [asyncio.ensure_future(call.run(gate)) for call in calls]
        await _settle()
        inner.let_go("/views/home?n=1")
        return list(await asyncio.gather(*tasks, return_exceptions=True))

    results = _run(go())
    assert all(isinstance(item, RuntimeError) for item in results), results
    assert gate.snapshot()["active"] == 0


def test_the_wait_cap_answers_busy_before_the_front_cuts() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=1, wait_seconds=0.05)

    async def go() -> Call:
        t1 = asyncio.ensure_future(Call("/views/home?n=1").run(gate))
        await inner.wait_entered("/views/home?n=1")
        waited = await Call("/views/home?n=2").run(gate)
        inner.let_go("/views/home?n=1")
        await t1
        return waited

    waited = _run(go())
    assert waited.status == heavy_gate.BUSY_STATUS
    assert waited.header("retry-after") == str(heavy_gate.BUSY_RETRY_SECONDS)
    body = json.loads(waited.body)
    assert (body["error"], body["message"], body["data"]) == (
        heavy_gate.BUSY_CODE,
        heavy_gate.BUSY_TEXT,
        None,
    )
    assert "/views/home?n=2" not in inner.calls
    assert gate.snapshot()["busy"] == 1


# --------------------------------------------------------------------------- 스레드 풀 처리기
def test_sync_handlers_in_the_thread_pool_run_at_most_limit_at_once() -> None:
    lock = threading.Lock()
    seen = {"now": 0, "most": 0}

    def slow(request: Request) -> PlainTextResponse:
        with lock:
            seen["now"] += 1
            seen["most"] = max(seen["most"], seen["now"])
        time.sleep(0.05)
        with lock:
            seen["now"] -= 1
        return PlainTextResponse(request.query_params.get("n", ""))

    def light(request: Request) -> JSONResponse:
        return JSONResponse({"ok": True})

    inner = Starlette(routes=[Route("/views/home", slow), Route("/shell/status", light)])
    gate = HeavyGate(inner, limit=2)

    async def go() -> list[Call]:
        heavy = [Call(f"/views/home?n={index}") for index in range(6)]
        tasks = [asyncio.ensure_future(call.run(gate)) for call in heavy]
        await asyncio.sleep(0.01)
        quick = await Call("/shell/status").run(gate)
        assert quick.status == 200
        return list(await asyncio.gather(*tasks))

    calls = _run(go())
    assert [call.body for call in calls] == [str(index).encode() for index in range(6)]
    assert seen["most"] == 2


# --------------------------------------------------------------------------- 같은 내용 응답 기억
def _json(value: Any) -> JSONResponse:
    return JSONResponse({"data": value})


def test_threads_asking_the_same_key_build_once_and_share() -> None:
    memory = ResponseMemory(max_bytes=1 << 20, seconds=60)
    built: list[int] = []
    gate = threading.Event()

    def build() -> Response:
        built.append(1)
        gate.wait(5)
        return _json("v")

    answers: list[bytes] = []
    lock = threading.Lock()

    def ask() -> None:
        answer = memory.serve("k", build)
        with lock:
            answers.append(bytes(answer.body))

    threads = [threading.Thread(target=ask) for _ in range(5)]
    for thread in threads:
        thread.start()
    time.sleep(0.1)
    gate.set()
    for thread in threads:
        thread.join(5)
    assert built == [1]
    assert answers == [b'{"data":"v"}'] * 5
    shot = memory.snapshot()
    assert (shot["misses"], shot["joined"], shot["entries"]) == (1, 4, 1)


def test_a_failed_build_lets_the_waiting_threads_build_themselves() -> None:
    memory = ResponseMemory(max_bytes=1 << 20, seconds=60)
    calls: list[int] = []
    gate = threading.Event()

    def build() -> Response:
        calls.append(1)
        if len(calls) == 1:
            gate.wait(5)
            raise RuntimeError("넘어짐")
        return _json("again")

    results: list[Any] = []

    def ask() -> None:
        try:
            results.append(bytes(memory.serve("k", build).body))
        except RuntimeError as error:
            results.append(error)

    leader = threading.Thread(target=ask)
    leader.start()
    time.sleep(0.05)
    follower = threading.Thread(target=ask)
    follower.start()
    time.sleep(0.05)
    gate.set()
    leader.join(5)
    follower.join(5)
    assert len(calls) == 2
    assert any(isinstance(item, RuntimeError) for item in results)
    assert b'{"data":"again"}' in results


def _given(response: Response) -> Callable[[], Response]:
    return lambda: response


def test_only_plain_200_json_is_kept() -> None:
    memory = ResponseMemory(max_bytes=1 << 20, seconds=60)
    refused = JSONResponse({"error": "x"}, status_code=409)
    cookie = _json(1)
    cookie.set_cookie("a", "b")
    for index, response in enumerate((refused, cookie, PlainTextResponse("x"))):
        assert memory.serve(index, _given(response)) is response
    assert memory.snapshot()["entries"] == 0


def test_an_unkept_answer_goes_to_its_request_only() -> None:
    memory = ResponseMemory(max_bytes=1 << 20, seconds=60)
    built: list[int] = []

    def build() -> Unkept:
        built.append(1)
        return Unkept(_json("stopped"))

    assert memory.serve("k", build).body == b'{"data":"stopped"}'
    assert memory.serve("k", build).body == b'{"data":"stopped"}'
    assert built == [1, 1]
    assert memory.snapshot()["entries"] == 0


def test_the_byte_budget_and_the_age_evict() -> None:
    now = [0.0]
    memory = ResponseMemory(max_bytes=30, seconds=10, clock=lambda: now[0])
    memory.serve("a", lambda: _json("aaaa"))  # 15바이트
    memory.serve("b", lambda: _json("bbbb"))
    assert memory.snapshot()["entries"] == 2
    memory.serve("c", lambda: _json("cccc"))
    # 가장 오래 안 쓴 a 가 밀렸다.
    built: list[str] = []

    def build_a() -> Response:
        built.append("a")
        return _json("aaaa")

    memory.serve("a", build_a)
    assert built == ["a"]
    memory.serve("a", build_a)
    assert built == ["a"]
    now[0] = 11.0
    memory.serve("a", build_a)
    assert built == ["a", "a"]
    # 상한보다 큰 답은 기억하지 않는다.
    memory.serve("big", lambda: _json("x" * 64))
    assert "big" not in {key for key in memory._items}


# --------------------------------------------------------------------------- 꽂은 꼴(합성 저장소)
@pytest.fixture(scope="module")
def gated_host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """`host.create_host` 가 창구 묶음을 문으로 감싼 꼴 — 진입 갈래가 꽂을 줄을 흉내 낸다."""
    from capa_simulation import settings
    from capa_simulation.api import app as api_module
    from capa_simulation.api import calc_entry, host
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("gatedb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    patch = pytest.MonkeyPatch()
    real = api_module.api_app
    made: list[HeavyGate] = []

    def gated() -> Any:
        made.append(heavy_gate.wrap(real(), {}))
        return made[-1]

    patch.setattr(host, "api_app", gated)
    try:
        app = host.create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    finally:
        patch.undo()
    yield app, made[0]
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def test_the_gate_inside_the_api_mount_serves_the_same_envelope(gated_host: Any) -> None:
    from asgi_driver import http

    app, gate = gated_host
    before = gate.snapshot()
    home = http(app, "GET", "/api/v1/views/home")
    progress = http(app, "GET", "/api/v1/views/home/progress")
    status = http(app, "GET", "/api/v1/shell/status")
    assert home.status == 200, home.text
    assert home.header("x-capa-api") == "1"
    assert json.loads(home.body)["data"]["blocks"]["home/title"] == {"items": ["Capa LOB Summary"]}
    assert (progress.status, status.status) == (200, 200)
    after = gate.snapshot()
    # 화면 값 하나만 문을 지났다(진행 단계 읽기 · 껍데기 상태는 가볍다).
    assert after["heavy"] - before["heavy"] == 1
    assert after["active"] == 0


_NO_STREAMLIT = """
import asyncio, sys
from capa_simulation.api import heavy_gate
async def app(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})
async def receive():
    return {"type": "http.request", "body": b"", "more_body": False}
sent = []
async def send(message):
    sent.append(message)
scope = {"type": "http", "method": "GET", "path": "/api/v1/views/home", "root_path": "/api/v1",
         "query_string": b"", "headers": []}
asyncio.run(heavy_gate.wrap(app, {})(scope, receive, send))
assert sent[0]["status"] == 200, sent
loaded = sorted(name for name in sys.modules if name.split(".")[0] == "streamlit")
print(",".join(loaded[:5]))
raise SystemExit(1 if loaded else 0)
"""


def test_the_gate_never_imports_streamlit() -> None:
    """문은 껍데기 길(상태 검사 · 결과물)처럼 Streamlit 없이 선다 — 진입이 언제나 감쌀 수 있다."""
    result = subprocess.run(
        [sys.executable, "-c", _NO_STREAMLIT],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
        env=narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src")}),
    )
    assert result.returncode == 0, result.stdout + result.stderr


# --------------------------------------------------------------------------- 줄 차례 묻기
async def _place(gate: HeavyGate, tab: str) -> tuple[int, str | None]:
    call = await Call(heavy_gate.LINE_PATH, tab=tab).run(gate)
    assert call.status == 200
    assert call.header("cache-control") == "no-store"
    data = json.loads(call.body)["data"]
    return int(data["position"]), data["text"]


def test_the_line_tells_each_tab_its_first_place_in_the_queue() -> None:
    """줄 차례 묻기 — 탭마다 줄에서 가장 앞에 선 제 요청의 차례(1부터)와 표지 글, 자리를 얻었거나
    줄에 없으면 0. 묻기는 문을 지나지 않고(무거운 셈 그대로) 안쪽 앱에 닿지 않는다."""
    inner = HeldApp()
    gate = HeavyGate(inner, limit=1)

    async def go() -> list[tuple[int, str | None]]:
        tasks = [asyncio.ensure_future(Call("/views/home?n=0", tab="t1").run(gate))]
        await inner.wait_entered("/views/home?n=0")
        for name, tab in (("n=1", "t2"), ("n=2", "t3"), ("n=3", "t2")):
            tasks.append(asyncio.ensure_future(Call(f"/views/home?{name}", tab=tab).run(gate)))
            await _settle()
        seen = [await _place(gate, tab) for tab in ("t1", "t2", "t3", "t9")]
        inner.let_go("/views/home?n=0")
        await inner.wait_entered("/views/home?n=1")
        seen += [await _place(gate, tab) for tab in ("t2", "t3")]
        for name in ("n=1", "n=2", "n=3"):
            await inner.wait_entered(f"/views/home?{name}")
            inner.let_go(f"/views/home?{name}")
            await _settle()
        await asyncio.gather(*tasks)
        seen.append(await _place(gate, "t2"))
        return seen

    seen = _run(go())
    assert seen == [
        (0, None),
        (1, "줄 1번째"),
        (2, "줄 2번째"),
        (0, None),
        (2, "줄 2번째"),
        (1, "줄 1번째"),
        (0, None),
    ]
    assert heavy_gate.LINE_PATH not in "".join(inner.calls)
    assert gate.counts.heavy == 4
    assert gate._state is not None and gate._state.slots.tags == {}


def test_a_dropped_or_busy_request_leaves_the_line_and_its_tab_mark() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=1, wait_seconds=0.05)

    async def go() -> tuple[int, int]:
        first = asyncio.ensure_future(Call("/views/home?n=0", tab="t1").run(gate))
        await inner.wait_entered("/views/home?n=0")
        leaving = Call("/views/home?n=1", tab="t2")
        left = asyncio.ensure_future(leaving.run(gate))
        await _settle()
        before, _ = await _place(gate, "t2")
        leaving.leave.set()
        await left
        busy = await Call("/views/home?n=2", tab="t3").run(gate)
        assert busy.status == heavy_gate.BUSY_STATUS
        after, _ = await _place(gate, "t2")
        inner.let_go("/views/home?n=0")
        await first
        return before, after

    assert _run(go()) == (1, 0)
    assert gate._state is not None and gate._state.slots.tags == {}


def test_an_open_gate_still_answers_the_line_with_no_place() -> None:
    inner = HeldApp()
    gate = HeavyGate(inner, limit=0)
    assert _run(_place(gate, "t1")) == (0, None)
    assert inner.calls == {}


def test_the_line_inside_the_api_mount_carries_the_api_mark(gated_host: Any) -> None:
    from asgi_driver import http

    app, gate = gated_host
    before = gate.snapshot()["heavy"]
    line = http(app, "GET", f"/api/v1{heavy_gate.LINE_PATH}", headers={"x-capa-tab": "tab-a"})
    assert line.status == 200, line.text
    assert line.header("x-capa-api") == "1"
    assert json.loads(line.body)["data"] == {"position": 0, "text": None}
    assert gate.snapshot()["heavy"] == before
