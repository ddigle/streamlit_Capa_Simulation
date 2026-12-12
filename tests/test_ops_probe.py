# Purpose: 운영 탐침 — 고리 · 창구 넷의 등급 · 상한 · 끊김과 Admin 펼침 · 브라우저 판정을 시험한다.

"""운영 탐침(`ops_probe` · `components/ops_probe_panel.py`). 값은 모두 합성이다.

- 감싸개는 상태 검사로 보이는 요청만 고리(최근 200)에 적고 응답 코드(문지기의 302 까지)를
  남긴다. 브라우저 · 쿠키 든 요청 · 탐침 창구는 적지 않는다.
- 창구는 실제 개발자만 연다 — 켜짐의 개발자 아님 403 · 쿠키 없음은 문지기 401 · 꺼짐 403 · 막힘
  503. 기다림은 1 ~ 600초이고 끊김 · 밀림을 서버 쪽 기록에 남긴다(잠은 가짜 시계). 같은 탭의 새
  기다림은 앞 것을 밀고, 다른 탭이 기다리는 중이면 곧바로 409 「busy」 다.
- 펼침은 창구가 붙은 서버(문지기 있음)의 실제 개발자에게만 선다. 보낸 곳 · 알려진 이름 밖 UA 꼴은
  화면에만 있고 복사 글 · 한 줄에는 없다(UA 꼴은 「기타」). 판정 구획은 node 로 떼어 돌린다.
"""

from __future__ import annotations

import ast
import asyncio
import json
import os
import re
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import App, http, websocket_connect, websocket_talk
from js_runner import run_js_json
from sso_support import LOGINID, OTHER_LOGINID, use_config
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route
from starlette.types import Message
from streamlit.testing.v1 import AppTest

from capa_simulation import ops_probe
from capa_simulation.auth import names, runtime
from capa_simulation.auth.config import SsoConfig
from capa_simulation.auth.gate import SsoGate
from capa_simulation.auth.server import sso_routes
from capa_simulation.auth.tokens import issue_session
from capa_simulation.components import ops_probe_panel, sso_identity
from capa_simulation.components.diagnostic_copy import COMPONENT_KEY_PREFIX

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TAB = "tab0synthetic01"
OTHER_TAB = "tab0synthetic02"
PROBE = {"user-agent": "kube-probe/1.29"}
BROWSER = {
    "user-agent": "Mozilla/5.0 (synthetic)",
    "sec-fetch-mode": "navigate",
    "sec-fetch-dest": "document",
}
FETCH = {"sec-fetch-mode": "cors", "sec-fetch-dest": "empty", "sec-fetch-site": "same-origin"}
SCRIPT = """
from capa_simulation.components.ops_probe_panel import render_ops_probe

render_ops_probe()
"""


@pytest.fixture(autouse=True)
def _empty_ring() -> Iterator[None]:
    ops_probe.reset()
    yield
    ops_probe.reset()


@pytest.fixture
def fake_clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """기다림의 잠 · 단조 시계를 가짜로 — 잠 한 번이 시계를 그만큼 민다."""
    clock = [1000.0]

    async def _sleep(seconds: float) -> None:
        clock[0] += seconds
        await asyncio.sleep(0)

    monkeypatch.setattr(ops_probe, "_sleep", _sleep)
    monkeypatch.setattr(ops_probe, "_clock", lambda: clock[0])
    return clock


async def _inner(request: Request) -> Response:
    return PlainTextResponse(f"inner {request.url.path}")


def _gated() -> App:
    """감싸개(바깥) + 문지기 + 통합인증 · 탐침 경로 + 앱 자리 — 진입 파일과 같은 차례."""
    routes = [*sso_routes(), *ops_probe.probe_routes()]
    inner = Starlette(routes=[*routes, Route("/{rest:path}", _inner, methods=["GET"])])
    return ops_probe.ProbeRecorder(SsoGate(inner))


def _bare() -> App:
    return Starlette(routes=ops_probe.probe_routes())


def _cookie(cfg: SsoConfig, loginid: str = LOGINID) -> dict[str, str]:
    token, _ = issue_session(cfg, loginid=loginid, name=None, dept=None, now=int(time.time()))
    return {"cookie": f"{cfg.session_cookie}={token}"}


# --- 상태 검사 고리 -----------------------------------------------------------------------------


def test_the_agent_kind_keeps_only_the_product_name() -> None:
    assert ops_probe.agent_kind("kube-probe/1.29") == "kube-probe"
    assert ops_probe.agent_kind("Go-http-client/1.1") == "Go-http-client"
    assert ops_probe.agent_kind("Mozilla/5.0 (X11)") == ops_probe.AGENT_BROWSER
    assert ops_probe.agent_kind("  ") == ops_probe.AGENT_NONE
    assert ops_probe.agent_kind("(괄호)") == ops_probe.AGENT_OTHER


def test_only_known_checker_names_leave_the_screen() -> None:
    """복사 글 · 한 줄의 UA 꼴 — 알려진 공개 이름만 그대로(적힌 꼴로), 그 밖은 「기타」."""
    assert ops_probe.public_agent("kube-probe") == "kube-probe"
    assert ops_probe.public_agent("ELB-HEALTHCHECKER") == "ELB-HealthChecker"
    assert ops_probe.public_agent(ops_probe.agent_kind("Apache-HttpClient/4.5 (Java/17)")) == (
        "Apache-HttpClient"
    )
    assert ops_probe.public_agent(ops_probe.agent_kind("DemoWatch-Agent/2.0")) == "기타"
    assert ops_probe.public_agent("curl-demo") == "기타"
    for label in (ops_probe.AGENT_NONE, ops_probe.AGENT_BROWSER, ops_probe.AGENT_OTHER):
        assert ops_probe.public_agent(label) == label


def test_only_probe_like_requests_are_written_with_their_status() -> None:
    """검사 경로의 쿠키 없는 비브라우저 · 검사 낱말 UA 만 적는다 — 브라우저 · 쿠키 · 탐침 창구는
    적지 않는다. 문지기 바깥이라 켜짐의 `/` 는 302(로그인으로) 그대로 적힌다."""
    cfg = use_config()
    app = _gated()

    http(app, "GET", names.HEALTH_PATH, headers=PROBE)
    http(app, "GET", "/", headers={})
    http(app, "GET", "/somewhere/abc123", headers={"user-agent": "curl/8.0"})
    http(app, "GET", "/", headers=BROWSER)
    http(app, "GET", "/", headers={"user-agent": "kube-probe/1.29", **_cookie(cfg)})
    http(app, "GET", ops_probe.INSTANCE_PATH, headers={"user-agent": "curl/8.0"})

    seen = [(hit.path, hit.agent, hit.status) for hit in ops_probe.hits()]
    assert seen == [
        (names.HEALTH_PATH, "kube-probe", 200),
        ("/", ops_probe.AGENT_NONE, 302),
        (ops_probe.OTHER_PATH, "curl", 302),
        ("/", "kube-probe", 200),
    ]
    assert all(hit.source == "127.0.0.1" for hit in ops_probe.hits())


def test_the_ring_keeps_the_latest_two_hundred_and_counts_all() -> None:
    runtime.reset()
    app = _gated()
    for _ in range(ops_probe.RING_SIZE + 5):
        http(app, "GET", names.HEALTH_PATH, headers=PROBE)

    assert len(ops_probe.hits()) == ops_probe.RING_SIZE
    assert ops_probe.total_hits() == ops_probe.RING_SIZE + 5


def test_failures_are_counted_on_the_same_basis_as_the_total() -> None:
    """뜬 뒤 실패 수(`total_failures`)는 뜬 뒤 수(`total_hits`)와 같은 바탕이다 — 고리에서 밀려난
    실패도 남는다(「배포 확인」 탐침 칸 `검사 n건 실패 m`)."""
    hit = ops_probe.ProbeHit(0.0, "GET", names.HEALTH_PATH, "kube-probe", None, "")
    for status in (503, None):
        ops_probe.note_hit(hit, status)
    for _ in range(ops_probe.RING_SIZE):
        ops_probe.note_hit(hit, 200)

    assert ops_probe.total_hits() == ops_probe.RING_SIZE + 2
    assert ops_probe.total_failures() == 2
    assert not any(ops_probe.failed(item.status) for item in ops_probe.hits())

    ops_probe.reset()
    assert (ops_probe.total_hits(), ops_probe.total_failures()) == (0, 0)


def test_groups_carry_the_median_interval_and_failures() -> None:
    base = 1_800_000_000.0
    found = [
        ops_probe.ProbeHit(base + offset, "GET", "/_stcore/health", "kube-probe", status, "")
        for offset, status in ((0, 200), (10, 200), (20, 503), (31, None))
    ] + [ops_probe.ProbeHit(base, "GET", "/", "curl", 200, "")]

    groups = ops_probe.summarize(found)

    assert [(group.path, group.count, group.failures) for group in groups] == [
        ("/_stcore/health", 4, 2),
        ("/", 1, 0),
    ]
    assert groups[0].interval == 10
    assert groups[1].interval is None


def test_a_failing_recorder_never_blocks_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime.reset()

    def _boom(*_: Any) -> None:
        raise RuntimeError("합성 실패")

    monkeypatch.setattr(ops_probe, "note_hit", _boom)
    answer = http(_gated(), "GET", names.HEALTH_PATH, headers=PROBE)
    assert answer.status == 200


# --- 창구의 등급 ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [ops_probe.INSTANCE_PATH, ops_probe.HEADERS_PATH, f"{ops_probe.WAIT_PATH}?s=1&tab={TAB}"],
)
def test_the_windows_open_only_for_a_real_developer(path: str, fake_clock: list[float]) -> None:
    cfg = use_config()
    app = _gated()

    assert http(app, "GET", path, headers=_cookie(cfg)).status == 200
    assert http(app, "GET", path, headers=_cookie(cfg, OTHER_LOGINID)).status == 403
    # 쿠키 없는 fetch(탐색 아님)는 문지기가 처리기 앞에서 401 로 막는다.
    assert http(app, "GET", path, headers=FETCH).status == 401
    # 문지기 없이 붙어도 처리기가 쿠키를 다시 본다.
    assert http(_bare(), "GET", path, headers=_cookie(cfg, OTHER_LOGINID)).status == 403
    assert http(_bare(), "GET", path).status == 403

    runtime.reset()
    assert http(_bare(), "GET", path).status == 403
    use_config(drop=[names.ENV_ISSUER])
    assert http(_bare(), "GET", path).status == 503


def test_the_socket_window_opens_only_for_a_developer() -> None:
    cfg = use_config()
    headers = {**_cookie(cfg), "origin": "https://capa.example.invalid"}
    assert websocket_connect(_gated(), ops_probe.SOCKET_PATH, headers=headers) == "accepted"
    others = {**_cookie(cfg, OTHER_LOGINID), "origin": "https://capa.example.invalid"}
    assert websocket_connect(_bare(), ops_probe.SOCKET_PATH, headers=others) == ("closed", 1008)


# --- 창구의 답 --------------------------------------------------------------------------------


@pytest.mark.parametrize("value", ["", "0", "601", "abc", "-1", "%D9%A3"])
def test_the_wait_refuses_seconds_out_of_range(value: str, fake_clock: list[float]) -> None:
    cfg = use_config()
    path = f"{ops_probe.WAIT_PATH}?s={value}&tab={TAB}"
    answer = http(_bare(), "GET", path, headers=_cookie(cfg))
    assert answer.status == 400
    assert not ops_probe.wait_records()


@pytest.mark.parametrize("query", ["s=5", "s=5&tab=", "s=5&tab=short", "s=5&tab=has%20space1"])
def test_the_wait_needs_a_tab_mark(query: str, fake_clock: list[float]) -> None:
    cfg = use_config()
    answer = http(_bare(), "GET", f"{ops_probe.WAIT_PATH}?{query}", headers=_cookie(cfg))
    assert answer.status == 400
    assert answer.text == ops_probe.BAD_TAB
    assert not ops_probe.wait_records() and not ops_probe.wait_busy()


def test_the_wait_waits_and_marks_its_answer(fake_clock: list[float]) -> None:
    cfg = use_config()
    answer = http(_bare(), "GET", f"{ops_probe.WAIT_PATH}?s=600&tab={TAB}", headers=_cookie(cfg))

    assert answer.status == 200
    assert answer.header(ops_probe.MARK_HEADER) == "1"
    assert answer.header("cache-control") == "no-store"
    body = json.loads(answer.text)
    assert body == {
        "probe": "wait",
        "asked": 600,
        "waited": 600.0,
        "mark": ops_probe.PROCESS_MARK,
        "ended": ops_probe.ENDED_DONE,
    }
    (record,) = ops_probe.wait_records()
    assert (record.asked, record.waited, record.ended) == (600, 600.0, ops_probe.ENDED_DONE)
    assert not ops_probe.wait_busy()


def _wait_scope(cfg: SsoConfig, seconds: int) -> dict[str, Any]:
    cookie = _cookie(cfg)["cookie"]
    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": ops_probe.WAIT_PATH,
        "raw_path": ops_probe.WAIT_PATH.encode("ascii"),
        "query_string": f"s={seconds}&tab={TAB}".encode("ascii"),
        "root_path": "",
        "headers": [(b"cookie", cookie.encode("latin-1"))],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8581),
    }


def test_a_cut_connection_ends_the_wait_and_is_recorded(fake_clock: list[float]) -> None:
    """앞단이 끊으면 서버는 1초 안에 멈추고 그 초를 「연결 끊김」 으로 남긴다."""
    cfg = use_config()
    messages: list[Message] = [{"type": "http.request", "body": b"", "more_body": False}]
    calls = [0]

    async def receive() -> Message:
        calls[0] += 1
        if messages:
            return messages.pop(0)
        if fake_clock[0] >= 1060:
            return {"type": "http.disconnect"}
        await asyncio.sleep(3600)
        return {"type": "http.disconnect"}

    async def send(_: Message) -> None:
        return None

    async def drive() -> None:
        await _bare()(_wait_scope(cfg, 120), receive, send)

    asyncio.run(drive())

    (record,) = ops_probe.wait_records()
    assert record.ended == ops_probe.ENDED_GONE
    assert record.waited == 60
    assert not ops_probe.wait_busy()


def test_a_new_wait_from_the_same_tab_pushes_the_running_one_out(
    monkeypatch: pytest.MonkeyPatch, fake_clock: list[float]
) -> None:
    """한 번에 하나 — 같은 탭의 새 기다림이 차례를 가져가면 앞 것은 409 「밀림」 으로 끝난다
    (지켜보기가 앞단에 끊긴 기다림을 서버가 끊김을 알아채기 전에 다시 거는 길)."""
    cfg = use_config()
    sleeps = [0]
    taken: list[int | None] = []
    real_sleep = ops_probe._sleep

    async def _sleep(seconds: float) -> None:
        sleeps[0] += 1
        if sleeps[0] == 3:
            taken.append(ops_probe._take_turn(TAB))
        await real_sleep(seconds)

    monkeypatch.setattr(ops_probe, "_sleep", _sleep)
    answer = http(_bare(), "GET", f"{ops_probe.WAIT_PATH}?s=30&tab={TAB}", headers=_cookie(cfg))

    assert answer.status == 409
    assert json.loads(answer.text)["ended"] == ops_probe.ENDED_SUPERSEDED
    assert ops_probe.wait_records()[-1].waited == 3
    assert taken == [2]


def test_another_tab_is_refused_while_one_tab_waits(fake_clock: list[float]) -> None:
    """다른 탭이 기다리는 중이면 새 기다림은 차례를 잡지 않고 곧바로 409 「busy」 — 기록 없음 · 앞
    기다림의 차례 그대로. 앞 것이 끝나면 다른 탭도 잡는다."""
    cfg = use_config()
    held = ops_probe._take_turn(TAB)
    assert held == 1

    path = f"{ops_probe.WAIT_PATH}?s=30&tab={OTHER_TAB}"
    answer = http(_bare(), "GET", path, headers=_cookie(cfg))

    assert answer.status == 409
    assert answer.header(ops_probe.MARK_HEADER) == "1"
    body = json.loads(answer.text)
    assert body["ended"] == ops_probe.ENDED_BUSY
    assert body["waited"] == 0
    assert fake_clock[0] == 1000.0
    assert not ops_probe.wait_records()
    assert ops_probe._holds_turn(held)
    assert ops_probe._take_turn(OTHER_TAB) is None

    ops_probe._release(held)
    assert ops_probe._take_turn(OTHER_TAB) == 2


def test_the_header_window_names_headers_without_values() -> None:
    cfg = use_config()
    sent = {
        **_cookie(cfg),
        "x-forwarded-for": "198.51.100.7",
        "x-forwarded-proto": "https",
        "sec-fetch-mode": "cors",
        "x-synthetic-tag": "secret-synthetic",
    }
    answer = http(_gated(), "GET", ops_probe.HEADERS_PATH, headers=sent)

    assert answer.status == 200
    assert answer.header(ops_probe.STAGE_HEADER) == ops_probe.STAGE_PROBE_VALUE
    body = json.loads(answer.text)
    assert {"x-forwarded-for", "x-forwarded-proto", "sec-fetch-mode"} <= set(body["present"])
    assert "x-forwarded-host" in body["absent"]
    assert {"cookie", "x-synthetic-tag"} <= set(body["other"])
    assert not set(body["other"]) & set(ops_probe.REQUEST_HEADER_WATCH)
    assert "198.51.100.7" not in answer.text and "secret-synthetic" not in answer.text


def test_the_image_fragment_reads_the_cgroup_kind_from_the_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    v2 = tmp_path / "v2"
    (v2).mkdir()
    (v2 / "cgroup.controllers").write_text("cpu memory\n", encoding="utf-8")
    v1 = tmp_path / "v1"
    (v1 / "memory").mkdir(parents=True)
    bare = tmp_path / "bare"
    bare.mkdir()

    assert ops_probe.cgroup_version(v2) == "v2"
    assert ops_probe.cgroup_version(v1) == "v1"
    assert ops_probe.cgroup_version(bare) is None
    assert ops_probe.host_fragment(bare).endswith("; cgroup 모름")
    glibc = ops_probe.glibc_version()
    assert glibc is None or re.fullmatch(r"\d+\.\d+(\.\d+)?", glibc)

    def refuse(name: str) -> str:
        raise ValueError(name)

    # Windows 의 `os` 에는 `confstr` 가 없다 — 없는 속성도 바꿔 끼운다(되돌릴 때 지운다).
    monkeypatch.setattr(os, "confstr", refuse, raising=False)
    assert os.confstr is refuse  # type: ignore[attr-defined,comparison-overlap,unused-ignore]
    assert ops_probe.glibc_version() is None
    assert ops_probe.host_fragment(v1) == "glibc 모름; cgroup v1"


def test_the_socket_window_reports_upgrade_names_and_closes() -> None:
    cfg = use_config()
    headers = {
        **_cookie(cfg),
        "origin": "https://capa.example.invalid",
        "upgrade": "websocket",
        "connection": "Upgrade",
    }
    sent = websocket_talk(_gated(), ops_probe.SOCKET_PATH, headers=headers, frames=[])

    kinds = [message["type"] for message in sent]
    assert kinds == ["websocket.accept", "websocket.send", "websocket.close"]
    body = json.loads(sent[1]["text"])
    assert body["probe"] == "ws"
    assert {"upgrade", "connection", "origin"} <= set(body["present"])


def test_the_instance_window_names_this_process() -> None:
    cfg = use_config()
    body = json.loads(http(_gated(), "GET", ops_probe.INSTANCE_PATH, headers=_cookie(cfg)).text)
    assert body["probe"] == "instance"
    assert body["mark"] == ops_probe.PROCESS_MARK
    assert body["up"] >= 0


def test_the_entry_file_puts_the_recorder_outside_the_gate() -> None:
    """진입 파일 — 감싸개가 문지기 앞(바깥), 탐침 경로가 통합인증 경로 곁."""
    tree = ast.parse((PROJECT_ROOT / "capa_server.py").read_text(encoding="utf-8"))
    call = next(
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and ast.unparse(node.value.func) == "st.App"
    )
    keywords = {keyword.arg: ast.unparse(keyword.value) for keyword in call.keywords}
    assert keywords["middleware"] == "[*probe_middleware(), *sso_middleware()]"
    assert keywords["routes"] == "[*sso_routes(), *probe_routes()]"


# --- Admin 펼침 -------------------------------------------------------------------------------


def _show(monkeypatch: pytest.MonkeyPatch, *, developer: bool = True) -> SsoConfig:
    cfg = use_config()
    runtime.mark_gate_installed()
    monkeypatch.setattr(sso_identity, "viewer_is_developer", lambda: developer)
    return cfg


def _expanders(app: AppTest) -> list[str]:
    """아이콘 단 펼침은 AppTest 에서 `status` 로 잡힌다."""
    return [item.label for item in app.expander] + [item.label for item in app.status]


def test_the_panel_stays_away_without_the_gate_or_a_developer(
    monkeypatch: pytest.MonkeyPatch, ops_probe_runs: list[dict[str, Any]]
) -> None:
    use_config()
    monkeypatch.setattr(sso_identity, "viewer_is_developer", lambda: True)
    app = AppTest.from_string(SCRIPT).run()
    assert not list(app.exception)
    assert not _expanders(app) and not ops_probe_runs

    _show(monkeypatch, developer=False)
    app = AppTest.from_string(SCRIPT).run()
    assert not _expanders(app) and not ops_probe_runs


def test_an_empty_ring_is_an_answer(
    monkeypatch: pytest.MonkeyPatch,
    ops_probe_runs: list[dict[str, Any]],
    diagnostic_copies: dict[str, str],
) -> None:
    _show(monkeypatch)
    app = AppTest.from_string(SCRIPT).run()

    assert not list(app.exception)
    assert _expanders(app) == [ops_probe_panel.TITLE]
    assert any(ops_probe_panel.NO_CHECK_LINE in caption.value for caption in app.caption)
    (run,) = ops_probe_runs
    assert run["key"] == ops_probe_panel.RUNNER_KEY
    assert run["prefix"] == ""
    assert re.fullmatch(r"검사 안 옴\(관측 \d+초\)", run["check"])
    assert re.fullmatch(r"glibc \S+; cgroup (v1|v2|모름)", run["host"])
    assert any(caption.value.startswith("**이미지** · glibc ") for caption in app.caption)
    text = diagnostic_copies[f"{COMPONENT_KEY_PREFIX}{ops_probe_panel.COPY_KEY}"]
    assert text.splitlines()[0] == ops_probe_panel.TITLE


def test_the_source_address_and_unknown_names_stay_on_screen_only(
    monkeypatch: pytest.MonkeyPatch,
    ops_probe_runs: list[dict[str, Any]],
    diagnostic_copies: dict[str, str],
) -> None:
    """보낸 곳과 알려진 이름 밖 UA 꼴(합성 `DemoWatch-Agent`)은 화면 표에만 — 복사 글 · 한 줄은
    「기타」."""
    _show(monkeypatch)
    base = time.time() - 30
    for offset in (0, 10, 20):
        at = base + offset
        hit = ops_probe.ProbeHit(at, "GET", "/_stcore/health", "kube-probe", None, "10.20.30.40")
        ops_probe.note_hit(hit, 200)
    for offset in (0, 15):
        hit = ops_probe.ProbeHit(base + offset, "GET", "/", "DemoWatch-Agent", None, "10.20.30.41")
        ops_probe.note_hit(hit, 302)
    ops_probe._note_wait(60, 60.2, ops_probe.ENDED_GONE)

    app = AppTest.from_string(SCRIPT).run()

    assert not list(app.exception)
    hits_frame, waits_frame = (frame.value for frame in app.dataframe)
    assert hits_frame.iloc[0][ops_probe_panel.SOURCE_COLUMN] == "10.20.30.40"
    assert hits_frame.iloc[0]["간격(초)"] == 10
    assert list(hits_frame["UA 꼴"]) == ["kube-probe", "DemoWatch-Agent"]
    assert waits_frame.iloc[0]["끝"] == "연결 끊김"
    (run,) = ops_probe_runs
    assert run["check"] == "검사 /_stcore/health 10초 kube-probe 실패0, / 15초 기타 실패0"
    text = diagnostic_copies[f"{COMPONENT_KEY_PREFIX}{ops_probe_panel.COPY_KEY}"]
    for secret in ("10.20.30.40", "10.20.30.41", "DemoWatch"):
        assert secret not in text and secret not in run["check"]
    assert "kube-probe" in text and "기타" in text and "연결 끊김" in text


# --- 브라우저 판정 구획(node) ---------------------------------------------------------------


def _node(runner: str) -> Any:
    source = ops_probe_panel._JS
    head = source.split("// <ops-probe>")[0]
    match = re.search(r"// <ops-probe>\n(?P<body>.*?)\n// </ops-probe>", source, re.S)
    assert match, "운영 탐침 스크립트에 // <ops-probe> 구획이 없습니다"
    return run_js_json(head + match.group("body") + "\n" + runner, what="운영 탐침 판정 구획")


def test_the_cut_token_names_the_first_cut_or_says_it_held() -> None:
    runner = """
const ok = (asked) => ({ asked, ms: asked * 1000 + 30, status: 200, marked: true, error: null })
const proxy = { asked: 60, ms: 60040, status: 504, marked: false, error: null }
const lost = { asked: 90, ms: 75000, status: null, marked: false, error: 'TypeError' }
const pushed = { asked: 30, ms: 3000, status: 409, marked: true, error: null }
const out = {
  none: cutToken([], 6),
  held: cutToken(PLAN.map(ok), PLAN.length),
  proxy: cutToken([ok(30), proxy], 6),
  reset: cutToken([ok(30), ok(60), lost], 6),
  stopped: cutToken([ok(30)], 6),
  pushed: cutToken([pushed], 6),
  cutS: cutSeconds([ok(30), proxy]),
}
process.stdout.write(JSON.stringify(out))
"""
    assert _node(runner) == {
        "none": "안 잼",
        "held": "넘음(300초까지)",
        "proxy": "60초(앞단 답 504)",
        "reset": "75초(연결 끊김)",
        "stopped": "안 끊김(30초까지 · 멈춤)",
        "pushed": "모름(밀림)",
        "cutS": 60,
    }


def test_the_head_token_lists_present_and_missing_names() -> None:
    runner = """
const head = {
  json: { present: ['x-forwarded-for', 'x-forwarded-proto', 'sec-fetch-site', 'sec-fetch-mode',
    'sec-fetch-dest', 'origin'], absent: [], other: [] },
  stage: true,
  ws: { opened: true, present: ['upgrade', 'connection', 'origin'] },
}
const stripped = { json: { present: ['x-forwarded-for', 'x-forwarded-user'] }, stage: false,
  ws: { opened: false, present: [], error: 'close 1006' } }
process.stdout.write(JSON.stringify({
  full: headToken(head),
  stripped: headToken(stripped),
  failed: headToken({ json: null, status: 502, error: null }),
  none: headToken(null),
}))
"""
    out = _node(runner)
    assert out["full"] == (
        "있음 XFF·XFP·SF·Stage·WS 없음 XFH·XFPort·XFPrefix·Forwarded·XRealIP·신원"
    )
    assert out["stripped"] == (
        "있음 XFF·신원:XFUser 없음 XFP·XFH·XFPort·XFPrefix·Forwarded·XRealIP·SF·Stage·WS"
    )
    assert out["failed"] == "모름(답 502)"
    assert out["none"] == "안 잼"


def test_the_watch_tells_overlap_gap_and_grace() -> None:
    """옛 서버 a · 새 서버 b. 다시 만들기(Recreate) 꼴은 빈틈 · 유예를, 번갈아 답하는 꼴은
    겹침을 낸다. 걸어 둔 기다림이 앞단 끊김 초와 같이 끝나면 유예는 모름이다."""
    runner = """
const recreate = {
  t0: 0,
  inst0: 'a',
  samples: [[2000, 'a', 200], [4000, '', 502], [6000, '', 502], [40000, '', 503],
    [42000, 'b', 200], [44000, 'b', 200]],
  held: { start: 0, end: 33000, status: null, marked: false, mark: null, aborted: false },
}
const rolling = {
  t0: 0,
  inst0: 'a',
  samples: [[2000, 'a', 200], [4000, 'b', 200], [6000, 'a', 200], [8000, 'b', 200]],
  held: { start: 0, end: 36000, status: null, marked: false, mark: null },
}
const proxyCut = { ...recreate, held: { start: 0, end: 60000, status: 504, marked: false } }
const kept = { start: 0, end: 600000, status: 200, marked: true, mark: 'a' }
const survived = { ...recreate, held: kept }
process.stdout.write(JSON.stringify({
  recreate: watchVerdict(recreate, null),
  rolling: watchVerdict(rolling, null),
  proxyCut: watchVerdict(proxyCut, 60),
  survived: watchVerdict(survived, null),
  unseen: watchVerdict({ t0: 0, inst0: 'a', samples: [[2000, 'a', 200]], held: null }, null),
  line: oneLine('검사 / 10초 kube-probe 실패0', { cut: [], head: null, watch: recreate }),
  hosted: oneLine('', { cut: [], head: null, watch: null }, 'glibc 2.36; cgroup v2'),
}))
"""
    out = _node(runner)
    assert out["recreate"] == {"overlap": "없음", "gap": 40, "grace": "약 31초"}
    assert out["rolling"] == {"overlap": "있음", "gap": 0, "grace": "약 30초"}
    assert out["proxyCut"]["grace"] == "모름(앞단 끊김과 같음)"
    assert out["survived"]["grace"] == "598초 넘음"
    assert out["unseen"] == {"overlap": "모름", "gap": None, "grace": "모름"}
    assert out["line"] == (
        "탐침 끊김 안 잼; 검사 / 10초 kube-probe 실패0; 머리 안 잼; 유예 약 31초; "
        "겹침 없음(빈틈 40초)"
    )
    assert out["hosted"] == (
        "탐침 끊김 안 잼; 검사 모름; 머리 안 잼; 유예 모름; 겹침 모름; glibc 2.36; cgroup v2"
    )


def test_the_cut_run_stops_at_the_first_cut() -> None:
    runner = """
let clock = 0
const answers = { 30: [200, true, 30], 60: [504, false, 60] }
const deps = {
  root: 'https://app.test',
  now: () => clock,
  stopped: () => false,
  fetch: async (url) => {
    const asked = Number(url.split('s=')[1])
    const [status, marked, took] = answers[asked]
    clock += took * 1000
    return {
      status,
      headers: { get: (name) => (name === MARK_HEADER && marked ? '1' : null) },
      text: async () => JSON.stringify({ probe: 'wait', asked }),
    }
  },
}
const asked = []
runCut(deps, PLAN, (steps, next) => { if (next) asked.push(next) }).then((steps) => {
  process.stdout.write(JSON.stringify({ asked, token: cutToken(steps, PLAN.length) }))
})
"""
    assert _node(runner) == {"asked": [30, 60], "token": "60초(앞단 답 504)"}


def test_the_watch_run_settles_after_the_new_server_answers() -> None:
    """옛 서버 a 가 두 번 답한 뒤 끊기고, 걸어 둔 기다림이 20초에 끊기며 새 서버 b 가 답한다."""
    runner = """
let clock = 0
let polls = 0
const marked = (body) => ({
  status: 200,
  headers: { get: (name) => (name === MARK_HEADER ? '1' : null) },
  text: async () => JSON.stringify(body),
})
const deps = {
  root: 'https://app.test',
  now: () => clock,
  stopped: () => false,
  sleep: (ms) => new Promise((resolve) => {
    clock += ms
    setTimeout(resolve, 0)
  }),
  fetch: async () => {
    polls += 1
    if (polls <= 3) return marked({ probe: 'instance', mark: 'a' })
    if (polls <= 12) throw Object.assign(new Error('x'), { name: 'TypeError' })
    return marked({ probe: 'instance', mark: 'b' })
  },
  hold: () => new Promise((resolve) => {
    const tick = () => (clock >= 20000
      ? resolve({ status: null, marked: false, json: null, error: 'TypeError' })
      : setTimeout(tick, 0))
    tick()
  }),
  release: () => {},
}
const watch = { t0: 0, inst0: null, samples: [], held: null, done: false }
runWatch(deps, watch, () => {}).then((done) => {
  process.stdout.write(JSON.stringify({ done: done.done, verdict: watchVerdict(done, null) }))
})
"""
    out = _node(runner)
    assert out["done"] is True
    assert out["verdict"]["overlap"] == "없음"
    assert out["verdict"]["grace"] == "약 18초"


def test_the_watch_learns_the_front_cut_and_rearms_until_the_old_server_stops() -> None:
    """앞단이 기다림을 60초에 끊으면 그 초를 배워 55초로 다시 건다 — 옛 서버가 답하는 동안 거듭.

    옛 서버 a 는 150초까지 답하고 180초부터 새 서버 b 가 답한다. 셋째 기다림(116초에 걺)은
    171초에 끝날 몫이다 — 옛 서버가 그 전(160초)에 내려가면 그 시각이 유예(약 10초), 그 뒤(200초)에
    내려가면 기다림이 다 끝나 「22초 넘음」(아래 한계)이다. 끊긴 초를 배우지 않으면 앞단 끊김을
    유예로 읽는다."""
    runner = """
function run(kill) {
  let clock = 0
  let polls = 0
  const asked = []
  const marked = (body) => ({
    status: 200,
    headers: { get: (name) => (name === MARK_HEADER ? '1' : null) },
    text: async () => JSON.stringify(body),
  })
  const deps = {
    root: 'https://app.test',
    now: () => clock,
    stopped: () => false,
    sleep: (ms) => new Promise((resolve) => {
      clock += ms
      setTimeout(resolve, 0)
    }),
    fetch: async () => {
      polls += 1
      if (polls === 1 || clock <= 150000) return marked({ probe: 'instance', mark: 'a' })
      if (clock < 180000) throw Object.assign(new Error('x'), { name: 'TypeError' })
      return marked({ probe: 'instance', mark: 'b' })
    },
    hold: (path) => new Promise((resolve) => {
      asked.push(Number(path.split('?s=')[1]))
      const start = clock
      const limit = asked[asked.length - 1] * 1000
      const tick = () => {
        if (clock >= kill) {
          resolve({ status: null, marked: false, json: null, error: 'TypeError' })
        } else if (clock - start >= limit) {
          resolve({ status: 200, marked: true, json: { mark: 'a' }, error: null })
        } else if (clock - start >= 60000) {
          resolve({ status: 504, marked: false, json: null, error: null })
        } else {
          setTimeout(tick, 0)
        }
      }
      tick()
    }),
    release: () => {},
  }
  const watch = { t0: 0, inst0: null, samples: [], held: null, done: false }
  return runWatch(deps, watch, () => {}, null).then((done) => ({
    arms: done.arms,
    cutSeen: done.cutSeen,
    asked,
    verdict: watchVerdict(done, null),
  }))
}
Promise.all([run(160000), run(200000)]).then(([killed, survived]) => {
  process.stdout.write(JSON.stringify({
    killed,
    survived,
    holds: [holdSeconds(null), holdSeconds(60), holdSeconds(8), holdSeconds(900)],
  }))
})
"""
    out = _node(runner)
    limit = ops_probe.WAIT_LIMIT_SECONDS
    for case in (out["killed"], out["survived"]):
        assert case["arms"] == 3
        assert case["cutSeen"] == 60
        assert case["asked"] == [limit, 55, 55]
        assert case["verdict"]["overlap"] == "없음"
        assert case["verdict"]["gap"] == 30
    assert out["killed"]["verdict"]["grace"] == "약 10초"
    assert out["survived"]["verdict"]["grace"] == "22초 넘음"
    assert out["holds"] == [limit, 55, 5, limit]


def test_another_tab_refusal_is_named_in_the_cut_and_the_watch() -> None:
    """다른 탭이 재는 중(409 busy) — 끊김 재기는 첫 걸음에서 멈추고 「모름(다른 탭)」, 지켜보기는
    첫 기다림이 막히면 CI/CD 전에 곧바로 「다른 탭에서 재는 중」 으로 끝난다. 탭 표지는 기다림
    주소에 실린다."""
    runner = """
const busyBody = { probe: 'wait', asked: 30, waited: 0, mark: 'a', ended: BUSY }
const answer = (status, body) => ({
  status,
  headers: { get: (name) => (name === MARK_HEADER ? '1' : null) },
  text: async () => JSON.stringify(body),
})
const urls = []
let clock = 0
const cutDeps = {
  root: 'https://app.test',
  tab: 'tab0synthetic01',
  now: () => clock,
  stopped: () => false,
  fetch: async (url) => {
    urls.push(url)
    return answer(409, busyBody)
  },
}
let polls = 0
const watchDeps = {
  root: 'https://app.test',
  tab: 'tab0synthetic01',
  now: () => clock,
  stopped: () => false,
  sleep: (ms) => new Promise((resolve) => {
    clock += ms
    setTimeout(resolve, 0)
  }),
  fetch: async () => {
    polls += 1
    return answer(200, { probe: 'instance', mark: 'a' })
  },
  hold: (path) => {
    urls.push(path)
    return Promise.resolve({ status: 409, marked: true, json: busyBody, error: null })
  },
  release: () => {},
}
const later = {
  t0: 0,
  inst0: 'a',
  arms: 2,
  samples: [[2000, 'a', 200], [4000, '', 502], [8000, 'b', 200]],
  held: { start: 3000, end: 3100, status: 409, marked: true, busy: true },
}
runCut(cutDeps, PLAN, () => {}).then(async (steps) => {
  const watch = { t0: 0, inst0: null, samples: [], held: null, done: false }
  const done = await runWatch(watchDeps, watch, () => {}, null)
  process.stdout.write(JSON.stringify({
    steps: steps.length,
    cut: cutToken(steps, PLAN.length),
    text: stepText(steps[0]),
    cutS: cutSeconds(steps),
    cutRefused: refused({ cut: steps }, 'cut'),
    watchError: done.error,
    watchDone: done.done,
    arms: done.arms,
    polls,
    watchRefused: refused({ watch: done }, 'watch'),
    verdict: watchVerdict(done, null),
    later: watchVerdict(later, null),
    line: oneLine('', { cut: steps, head: null, watch: done }),
    urls,
    bare: waitPath({}, 30),
  }))
})
"""
    out = _node(runner)
    assert out["steps"] == 1
    assert out["cut"] == "모름(다른 탭)"
    assert out["text"] == ops_probe_panel.BUSY_TEXT
    assert out["cutS"] is None
    assert out["cutRefused"] is True
    assert out["watchError"] == ops_probe_panel.BUSY_TEXT
    assert out["watchDone"] is True
    assert out["arms"] == 1
    assert out["polls"] <= 3
    assert out["watchRefused"] is True
    assert out["verdict"]["grace"] == "모름(다른 탭)"
    assert out["later"] == {"overlap": "없음", "gap": 6, "grace": "모름(다른 탭)"}
    assert (
        out["line"]
        == "탐침 끊김 모름(다른 탭); 검사 모름; 머리 안 잼; 유예 모름(다른 탭); 겹침 모름"
    )
    wait = ops_probe.WAIT_PATH
    assert out["urls"] == [
        f"https://app.test{wait}?s=30&tab=tab0synthetic01",
        f"{wait}?s={ops_probe.WAIT_LIMIT_SECONDS}&tab=tab0synthetic01",
    ]
    assert out["bare"] == f"{wait}?s=30"


def test_the_buttons_lock_while_one_run_goes() -> None:
    """한 탭에서 하나가 도는 동안(끊김 재기 포함) 세 단추가 잠기고 멈춤만 보인다 — 끊김 재기 중에는
    지켜보기를 누를 수 없다."""
    source = ops_probe_panel._JS
    paint = source[source.index("function paint(") : source.index("function copyLine(")]
    assert "const busy = G.run !== null" in paint
    assert "for (const act of ['cut', 'head', 'watch'])" in paint
    assert "button.disabled = busy" in paint
    assert "stop.hidden = !busy" in paint
