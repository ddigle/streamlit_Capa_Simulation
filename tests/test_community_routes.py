# Purpose: 커뮤니티 창구를 새 서버로 — 경로 차례 · 끄개 · 문지기 · 등급 · ws 말 · 이름표 · 봉투.

"""커뮤니티 경로(`api/community.py`)를 새 서버 앱(`host.create_host`)에 그대로 꽂아 부른다.

- 경로 차례: 창구 묶음 `Mount(API_PREFIX)` 앞 — 묶음이 websocket 을 받기 전에 닫지 않는다. 모르는
  하위 주소는 창구 묶음의 JSON 404 로 떨어진다.
- 끄개 꺼짐: http 여섯 404 `off`, ws 받기 전 닫힘(1008).
- 꺼짐(개발): 출처(Origin == Host)를 허브가 직접 본다. 쓰기는 탭 표지(`WriteMarkGate`)도 지난다.
- 켜짐(`web_sso_support.plugged` · `start_operational`): 로그인 없는 http 401 · ws 받기 전 닫힘 ·
  탭 표지 없는 POST 403, 열람 등급도 들어온다. loginid 는 어느 답에도 없다. ws 말 차례 · refuse
  4001 · moved 4002. 허브가 말 없는 ws 를 닫아도(1008) 세션이 살아 있으면 상태 창구는 200 이다.
- 봉투(1:1 · 놀이): 꺼짐 · 켜짐 모두 보낸 이는 허브가 확인한 사람뿐이고, 남의 세션 표로는 보내지
  못한다. 오간 글 · 둔 수 · 이름은 로그에 없다.
- 거듭 묻는 경로(상태 · 폴링)는 「화면 응답」 부하 표본에 들지 않는다.

이 창구는 창구 묶음(`api_app`) 밖이라 등급 그물(`test_web_route_grade_net`)이 훑지 않는다 — 등급
(모두 들어옴)은 이 시험이 지킨다.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import AsgiResponse, http, websocket_connect
from community_support import (
    SAME_ORIGIN,
    TAB,
    WRITE,
    Clock,
    FixedIds,
    Guest,
    device,
    join_say,
    run,
    settle,
)
from grade_support import GRADE_ACCOUNTS
from sso_support import PUBLIC_URL
from starlette.routing import Mount
from web_sso_support import api_headers, plugged, session_cookie, start_operational, write_www

from capa_simulation import load_metrics
from capa_simulation.api import community, community_relay, host
from capa_simulation.api.app import API_PREFIX
from capa_simulation.auth import grades, runtime

C = community
HTTP_PATHS = (C.STATUS_PATH, C.JOIN_PATH, C.SYNC_PATH, C.LEAVE_PATH, C.OPEN_PATH, C.SAVE_PATH)


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[Clock]:
    monkeypatch.delenv(C.COMMUNITY_SWITCH_ENV, raising=False)
    ticking = Clock()
    C.reset(clock=ticking, autotick=False)
    yield ticking
    C.reset()


@pytest.fixture
def app(tmp_path: Path) -> Any:
    return host.create_host(write_www(tmp_path / "www"))


def _body(response: AsgiResponse) -> dict[str, Any]:
    assert response.header("x-capa-api") == "1", response.headers
    assert response.header("cache-control") == "no-store"
    return dict(json.loads(response.text))


def _post(app: Any, path: str, body: object, headers: dict[str, str]) -> AsgiResponse:
    return http(app, "POST", path, headers=headers, body=json.dumps(body).encode("utf-8"))


def _join_body(name: str, index: int) -> dict[str, Any]:
    return {"name": name, "key": device(index), "via": "poll", "fellback": True}


# --------------------------------------------------------------------------- 경로 차례
def test_the_community_routes_stand_before_the_api_mount(app: Any) -> None:
    paths = [getattr(route, "path", None) for route in app.router.routes]
    mount = next(
        index
        for index, route in enumerate(app.router.routes)
        if isinstance(route, Mount) and route.path == API_PREFIX
    )
    for path in (*HTTP_PATHS, C.SOCKET_PATH):
        assert paths.index(path) < mount, path
    assert websocket_connect(app, C.SOCKET_PATH, headers=SAME_ORIGIN) == "accepted"
    lost = http(app, "GET", f"{C.BASE_PATH}/nothing")
    assert lost.status == 404 and _body(lost)["error"] == "not_found"
    status = http(app, "GET", C.STATUS_PATH)
    data = _body(status)["data"]
    assert status.status == 200 and data["enabled"] is True and data["online"] == 0
    refused = http(app, "PUT", C.STATUS_PATH, headers=WRITE)
    assert refused.status == 405 and _body(refused)["error"] == C.METHOD_REFUSED


def test_the_switch_off_answers_404_and_closes_the_socket_before_accept(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(C.COMMUNITY_SWITCH_ENV, "Off")
    assert not C.community_enabled()
    answers = [http(app, "GET", C.STATUS_PATH)]
    for path in HTTP_PATHS[1:]:
        answers.append(_post(app, path, _join_body("감자", 1), WRITE))
    for response in answers:
        assert response.status == 404
        assert _body(response)["error"] == C.OFF
    assert websocket_connect(app, C.SOCKET_PATH, headers=SAME_ORIGIN) == ("closed", 1008)
    monkeypatch.setenv(C.COMMUNITY_SWITCH_ENV, "on")
    assert C.community_enabled()


# --------------------------------------------------------------------------- 꺼짐(개발)
def test_off_mode_checks_the_origin_itself(app: Any) -> None:
    for headers in (
        {"host": SAME_ORIGIN["host"]},
        {**SAME_ORIGIN, "origin": "http://evil.example"},
    ):
        assert websocket_connect(app, C.SOCKET_PATH, headers=headers) == ("closed", 1008)
    no_origin = {key: value for key, value in WRITE.items() if key != "origin"}
    refused = _post(app, C.JOIN_PATH, _join_body("감자", 1), no_origin)
    assert refused.status == 403 and _body(refused)["error"] == C.CROSS_ORIGIN
    no_tab = {key: value for key, value in WRITE.items() if key != "x-capa-tab"}
    untabbed = _post(app, C.JOIN_PATH, _join_body("감자", 1), no_tab)
    assert untabbed.status == 403 and _body(untabbed)["error"] == "cross_origin"
    bad_key = _post(app, C.JOIN_PATH, {"name": "감자", "key": "short"}, WRITE)
    assert bad_key.status == 400 and _body(bad_key)["error"] == C.BAD_REQUEST


def test_off_mode_poll_round_trip_through_the_server(app: Any) -> None:
    first = _body(_post(app, C.JOIN_PATH, _join_body("감자", 1), WRITE))["data"]
    second = _body(_post(app, C.JOIN_PATH, _join_body("고구마", 2), WRITE))["data"]
    patch = {"session": second["session"], "since": second["v"], "patch": {"x": 3}}
    assert _post(app, C.SYNC_PATH, patch, WRITE).status == 200
    seen = _body(
        _post(app, C.SYNC_PATH, {"session": first["session"], "since": first["v"]}, WRITE)
    )["data"]
    assert [peer["name"] for peer in seen["joined"]] == ["고구마"]
    assert seen["joined"][0]["presence"] == {"x": 3}
    gone = _post(app, C.LEAVE_PATH, {"session": second["session"]}, WRITE)
    assert gone.status == 200 and _body(gone)["data"] == {}
    huge = http(app, "POST", C.SYNC_PATH, headers=WRITE, body=b"{" + b" " * 9000 + b"}")
    assert huge.status == 413 and _body(huge)["error"] == C.TOO_LARGE
    broken = http(app, "POST", C.SYNC_PATH, headers=WRITE, body=b'{"since": NaN}')
    assert broken.status == 400 and _body(broken)["error"] == C.BAD_REQUEST


def test_a_delta_poll_guest_gets_only_changed_fields_through_the_server(app: Any) -> None:
    delta = {"caps": ["delta"]}
    first = _body(_post(app, C.JOIN_PATH, {**_join_body("감자", 1), **delta}, WRITE))["data"]
    second = _body(_post(app, C.JOIN_PATH, {**_join_body("고구마", 2), **delta}, WRITE))["data"]
    patch = {"session": second["session"], "since": second["v"], "patch": {"x": 3, "y": 4}}
    _post(app, C.SYNC_PATH, patch, WRITE)
    seen = _body(
        _post(app, C.SYNC_PATH, {"session": first["session"], "since": first["v"]}, WRITE)
    )["data"]
    assert seen["joined"][0]["presence"] == {"x": 3, "y": 4}
    patch = {"session": second["session"], "since": 0, "patch": {"x": 5, "y": 4, "sy": None}}
    _post(app, C.SYNC_PATH, patch, WRITE)
    again = _body(
        _post(app, C.SYNC_PATH, {"session": first["session"], "since": seen["v"]}, WRITE)
    )["data"]
    assert again["updated"] == [{"peer": second["me"]["peer"], "presence": {"x": 5}}]


_CAPS = {"caps": ["delta", "dm"]}


def _dm(i: int, to: str, text: str, **extra: Any) -> dict[str, Any]:
    return {"t": "x", "i": i, "k": "dm", "to": to, "b": {"m": text}, **extra}


def test_off_mode_letters_go_through_the_server_for_polls_and_sockets(app: Any) -> None:
    first = _body(_post(app, C.JOIN_PATH, {**_join_body("감자", 1), **_CAPS}, WRITE))["data"]
    second = _body(_post(app, C.JOIN_PATH, {**_join_body("고구마", 2), **_CAPS}, WRITE))["data"]
    assert first["caps"] == ["delta", "dm", "play"] and second["me"]["cp"] == ["delta", "dm"]
    ask = {"session": first["session"], "since": second["v"]}
    quiet = _body(_post(app, C.SYNC_PATH, ask, WRITE))["data"]
    assert list(quiet) == ["instance", "v", "joined", "updated", "left"]
    out = [_dm(1, second["me"]["by"], "창구를 지난 말")]
    sent = _body(_post(app, C.SYNC_PATH, {**ask, "out": out}, WRITE))["data"]
    assert sent["in"] == [{"k": "ack", "i": 1, "ok": True}]
    hear = {"session": second["session"], "since": second["v"]}
    got = _body(_post(app, C.SYNC_PATH, hear, WRITE))["data"]["in"]
    sender = {"by": first["me"]["by"], "name": "감자"}
    assert got == [{"k": "dm", "from": sender, "i": 1, "m": "창구를 지난 말"}]
    assert "in" not in _body(_post(app, C.SYNC_PATH, hear, WRITE))["data"], "한 번만"


def test_the_village_value_keeps_the_desk_open_without_letters(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(C.COMMUNITY_SWITCH_ENV, "village")
    status = http(app, "GET", C.STATUS_PATH)
    assert status.status == 200 and _body(status)["data"]["enabled"] is True
    joined = _body(_post(app, C.JOIN_PATH, {**_join_body("감자", 1), **_CAPS}, WRITE))["data"]
    assert joined["caps"] == ["delta"] and joined["me"]["cp"] == ["delta"]
    body = {"session": joined["session"], "since": joined["v"], "out": [_dm(1, "누구", "말")]}
    answer = _body(_post(app, C.SYNC_PATH, body, WRITE))["data"]
    assert answer["in"] == [{"k": "ack", "i": 1, "ok": False, "code": "off"}]
    assert websocket_connect(app, C.SOCKET_PATH, headers=SAME_ORIGIN) == "accepted"


def _runs() -> int:
    """부하 표본 수(`response_view` 는 5초 기억이라 날 표본을 센다)."""
    return len(load_metrics._STATE.runs)


def test_polling_and_status_stay_out_of_the_response_samples(app: Any) -> None:
    joined = _body(_post(app, C.JOIN_PATH, _join_body("감자", 1), WRITE))["data"]
    runs = _runs()
    for _ in range(5):
        _post(app, C.SYNC_PATH, {"session": joined["session"], "since": joined["v"]}, WRITE)
        http(app, "GET", C.STATUS_PATH, headers={"x-capa-tab": TAB})
    assert _runs() == runs
    _post(app, C.LEAVE_PATH, {"session": joined["session"]}, WRITE)
    assert _runs() == runs + 1


def test_no_chat_name_or_key_reaches_the_server_log(
    app: Any, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    line = "비밀 말 한 줄"

    async def scene() -> None:
        a = await Guest(app, C.SOCKET_PATH, SAME_ORIGIN).connect()
        b = await Guest(app, C.SOCKET_PATH, SAME_ORIGIN).connect()
        await a.say(join_say("감자", 1))
        await b.say(join_say("고구마", 2))
        await a.say({"t": "p", "patch": {"sy": [{"i": 1, "m": line, "t": 0}]}})
        C.current().tick()
        await settle()
        assert b.last("peers")["updated"][0]["presence"]["sy"][0]["m"] == line
        await a.stop()
        await b.stop()

    run(scene)
    for secret in (line, "감자", "고구마", device(1), device(2)):
        assert secret not in caplog.text


def test_no_letter_text_name_or_key_reaches_the_server_log(
    app: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1:1 — 오간 글 · 막힌 글 · 넘어진 글(처리기 · 창구 전체) 어디서도 로그에 글 · 이름이 없다."""
    caplog.set_level(logging.DEBUG)
    line = "둘만 아는 말"
    one = _body(_post(app, C.JOIN_PATH, {**_join_body("감자", 1), **_CAPS}, WRITE))["data"]
    two = _body(_post(app, C.JOIN_PATH, {**_join_body("고구마", 2), **_CAPS}, WRITE))["data"]
    body = {"session": one["session"], "since": one["v"]}

    def send(i: int) -> AsgiResponse:
        return _post(app, C.SYNC_PATH, {**body, "out": [_dm(i, two["me"]["by"], line)]}, WRITE)

    assert _body(send(1))["data"]["in"] == [{"k": "ack", "i": 1, "ok": True}]
    heard = _post(app, C.SYNC_PATH, {"session": two["session"], "since": 0}, WRITE)
    assert line in heard.text
    block = {"i": 1, "k": "blk", "b": {"n": "감자", "on": True}}
    _post(app, C.SYNC_PATH, {"session": two["session"], "since": 0, "out": [block]}, WRITE)
    assert _body(send(2))["data"]["in"][0]["code"] == "closed"

    def broken(*args: object, **kwargs: object) -> str:
        raise ValueError(f"{line} 감자 {args} {kwargs}")

    with monkeypatch.context() as patched:
        patched.setattr(community_relay, "clean_line", broken)
        assert _body(send(3))["data"]["in"][0]["code"] == "bad", "그 말만 넘어진다"
    with monkeypatch.context() as patched:
        patched.setattr(C.current().relay, "drain", broken)
        assert send(4).status == 500
    assert caplog.text.count("ValueError") == 2
    for secret in (line, "감자", "고구마", one["me"]["by"], two["me"]["by"], one["session"]):
        assert secret not in caplog.text, secret


def test_a_whole_game_goes_through_the_server_and_leaves_no_trace(
    app: Any, caplog: pytest.LogCaptureFixture, clock: Clock
) -> None:
    """놀이 — 폴링 둘이 새 서버를 지나 청하고 두고 끝낸다. 이름 · 번호 · 둔 수는 로그에 없다."""
    caplog.set_level(logging.DEBUG)
    caps = {"caps": ["delta", "dm", "play"]}
    one = _body(_post(app, C.JOIN_PATH, {**_join_body("감자", 1), **caps}, WRITE))["data"]
    two = _body(_post(app, C.JOIN_PATH, {**_join_body("고구마", 2), **caps}, WRITE))["data"]
    numbers = iter(range(1, 100))
    heard: dict[str, list[dict[str, Any]]] = {"감자": [], "고구마": []}

    def send(who: dict[str, Any], k: str, b: dict[str, Any], to: str | None = None) -> None:
        clock.advance(0.4)
        letter = {"t": "x", "i": next(numbers), "k": k, "b": b, **({"to": to} if to else {})}
        body = {"session": who["session"], "since": who["v"], "out": [letter]}
        got = _body(_post(app, C.SYNC_PATH, body, WRITE))["data"]["in"]
        assert got[0]["k"] == "ack" and got[0]["ok"] is True, got
        heard[who["me"]["name"]] += got[1:]

    send(one, "inv", {"g": "rp"}, two["me"]["by"])
    send(two, "look", {})
    ask = next(item for item in heard["고구마"] if item["k"] == "asked")
    assert ask["from"] == {"by": one["me"]["by"], "name": "감자"}
    send(two, "ans", {"ask": ask["ask"], "yes": True})
    for _ in range(2):
        for who, hand in ((one, 1), (two, 0)):
            send(who, "look", {})
            sheet = heard[who["me"]["name"]][-1]
            send(who, "mv", {"tb": sheet["tb"], "n": sheet["n"], "h": hand})
    send(one, "look", {})
    won, lost = heard["감자"][-1], heard["고구마"][-1]
    assert won["done"] == lost["done"] == {"win": 0, "why": "end"}
    assert won["rw"] and "rw" not in lost
    secrets = (one["me"]["by"], two["me"]["by"], won["tb"], won["rw"], ask["ask"], '"h"')
    for secret in ("감자", "고구마", *secrets):
        assert secret not in caplog.text, secret


# --------------------------------------------------------------------------- 기능 이름표
def _unlabeled_through_the_server(
    app: Any, monkeypatch: pytest.MonkeyPatch, clock: Clock, *, labeled: bool
) -> list[str]:
    """새 서버를 지나 이름표 없는 손님(폴링 A · 웹소켓 C)이 받은 글 그대로 — 이웃(폴링 B)이 이름표를
    냈는지만 다르다."""
    monkeypatch.setattr(C, "secrets", FixedIds())
    hub = C.reset(clock=clock, autotick=False)
    label: dict[str, Any] = {"caps": ["delta", "dm"]} if labeled else {}
    # 이름표 이웃은 열셋 밖 칸도 같은 고침에 싣는다(차례는 그대로).
    extra: dict[str, Any] = {"po": 1, "lx": "AB"} if labeled else {}
    seen: list[str] = []
    first = _post(app, C.JOIN_PATH, _join_body("감자", 1), WRITE)
    seen.append(first.text)
    a = _body(first)["data"]
    b = _body(_post(app, C.JOIN_PATH, {**_join_body("고구마", 2), **label}, WRITE))["data"]
    patch = {"session": b["session"], "since": 0, "patch": {**extra, "x": 3}}
    _post(app, C.SYNC_PATH, patch, WRITE)
    seen.append(_post(app, C.SYNC_PATH, {"session": a["session"], "since": a["v"]}, WRITE).text)

    async def scene() -> None:
        c = await Guest(app, C.SOCKET_PATH, SAME_ORIGIN).connect()
        await c.say(join_say("옥수수", 3))
        clock.advance(0.1)
        # 루프 안이라 창구 대신 허브를 부른다(창구가 부르는 그 메서드).
        hub.sync(None, {"session": b["session"], "since": 0, "patch": {"x": 4, **extra}})
        hub.tick()
        await settle()
        seen.extend(c.texts())
        await c.stop()

    run(scene)
    return seen


_PINNED: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "community" / "hub_unlabeled.json").read_text(
        encoding="utf-8"
    )
)


def test_unlabeled_guests_get_the_same_bytes_through_the_server(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(C, "CAPS", ("delta", "dm"))
    pinned = _PINNED["server"]
    assert _unlabeled_through_the_server(app, monkeypatch, Clock(), labeled=False) == pinned
    assert _unlabeled_through_the_server(app, monkeypatch, Clock(), labeled=True) == pinned, (
        "이웃이 이름표를 내고 열셋 밖 칸을 실어도 이름표 없는 손님이 받는 글은 바이트까지 같다"
    )


def _manifest(www: Path, body: object) -> Path:
    (www / ".vite").mkdir(parents=True, exist_ok=True)
    text = body if isinstance(body, str) else json.dumps(body)
    (www / ".vite" / "manifest.json").write_text(text, encoding="utf-8")
    return www


def test_the_host_names_the_game_build_from_the_build_manifest(tmp_path: Path) -> None:
    entry = {"file": "assets/village-Demo_1.js", "isEntry": True, "src": "village.html"}
    www = _manifest(write_www(tmp_path / "www"), {"village.html": entry, "index.html": {}})
    assert host.village_build(www) == "village-Demo_1.js"
    served = host.create_host(www)
    assert C.build_name() == "village-Demo_1.js"
    labeled = _body(_post(served, C.JOIN_PATH, {**_join_body("감자", 1), "caps": []}, WRITE))
    assert labeled["data"]["build"] == "village-Demo_1.js"
    assert labeled["data"]["caps"] == list(C.CAPS)
    plain = _body(_post(served, C.JOIN_PATH, _join_body("고구마", 2), WRITE))["data"]
    assert set(plain) == {"session", "instance", "me", "v", "peers"}
    assert "cp" not in plain["peers"][0]
    # 이름표 없음 · 깨짐 · 입구 없음 · 꼴 밖 이름은 None(개발 · 시험 결과물).
    for index, body in enumerate(
        (
            "{not json",
            {"index.html": {}},
            {"village.html": {"file": 3}},
            {"village.html": {"file": "assets/village demo.js"}},
            {"village.html": "assets/village-Demo_1.js"},
        )
    ):
        assert host.village_build(_manifest(tmp_path / f"bad{index}", body)) is None, body
    assert host.village_build(write_www(tmp_path / "bare")) is None
    host.create_host(write_www(tmp_path / "bare"))
    assert C.build_name() is None, "다시 세우면 그 결과물 이름표를 다시 읽는다"


# --------------------------------------------------------------------------- 켜짐
@pytest.fixture
def gated(app: Any, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Any]:
    plugged_app = plugged(app)
    cfg = start_operational(monkeypatch)
    return plugged_app, cfg


def _socket_headers(cookie: str | None) -> dict[str, str]:
    headers = {"origin": PUBLIC_URL, "host": "capa.example.invalid"}
    if cookie is not None:
        headers["cookie"] = cookie
    return headers


def test_on_mode_refuses_without_login_and_writes_without_the_tab_mark(
    gated: tuple[Any, Any],
) -> None:
    served, cfg = gated
    status = http(served, "GET", C.STATUS_PATH, headers=api_headers())
    assert status.status == 401 and _body(status)["error"] == "login_required"
    anonymous = _post(served, C.JOIN_PATH, {"name": "감자"}, api_headers())
    assert anonymous.status == 401
    assert websocket_connect(served, C.SOCKET_PATH, headers=_socket_headers(None)) == (
        "closed",
        1008,
    )
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.EDITOR])
    foreign = {**_socket_headers(cookie), "origin": "https://elsewhere.example.invalid"}
    assert websocket_connect(served, C.SOCKET_PATH, headers=foreign) == ("closed", 1008)
    untabbed = _post(served, C.JOIN_PATH, {"name": "감자"}, api_headers(cookie, x_capa_tab=None))
    assert untabbed.status == 403 and _body(untabbed)["error"] == "cross_origin"


@pytest.mark.parametrize("grade", grades.GRADES)
def test_every_grade_comes_in_and_no_loginid_is_sent(gated: tuple[Any, Any], grade: str) -> None:
    served, cfg = gated
    account = GRADE_ACCOUNTS[grade]
    cookie = session_cookie(cfg, account)
    answer = _post(served, C.JOIN_PATH, {"name": "텃밭지기", "key": device(1)}, api_headers(cookie))
    assert answer.status == 200, answer.text
    data = _body(answer)["data"]
    assert data["me"]["name"] == "텃밭지기"
    synced = _post(
        served, C.SYNC_PATH, {"session": data["session"], "since": 0}, api_headers(cookie)
    )
    assert synced.status == 200
    for text in (
        answer.text,
        synced.text,
        http(served, "GET", C.STATUS_PATH, headers=api_headers(cookie)).text,
    ):
        assert account not in text


def test_on_mode_binds_a_poll_session_to_its_person(gated: tuple[Any, Any]) -> None:
    served, cfg = gated
    owner = session_cookie(cfg, GRADE_ACCOUNTS[grades.EDITOR])
    other = session_cookie(cfg, GRADE_ACCOUNTS[grades.VIEWER])
    data = _body(_post(served, C.JOIN_PATH, {"name": "감자"}, api_headers(owner)))["data"]
    stolen = _post(
        served, C.SYNC_PATH, {"session": data["session"], "since": 0}, api_headers(other)
    )
    assert stolen.status == 410 and _body(stolen)["error"] == C.NO_SESSION
    kept = _post(served, C.LEAVE_PATH, {"session": data["session"]}, api_headers(other))
    assert kept.status == 200
    assert json.loads(C.current().status())["online"] == 1


def test_on_mode_letters_carry_the_checked_person_only(gated: tuple[Any, Any]) -> None:
    """켜짐 — 사람은 문지기 신원이다. 기기 열쇠를 남의 것으로 적어도 · 남의 세션 표를 들고 와도 남의
    이름으로 보낼 수 없고, loginid 는 어느 글에도 없다."""
    served, cfg = gated
    accounts = [GRADE_ACCOUNTS[grade] for grade in grades.GRADES[:3]]
    a, b, c = (api_headers(session_cookie(cfg, account)) for account in accounts)

    def join(name: str, headers: dict[str, str]) -> dict[str, Any]:
        body = {"name": name, "key": device(1), **_CAPS}
        return dict(_body(_post(served, C.JOIN_PATH, body, headers))["data"])

    def sync(who: dict[str, Any], headers: dict[str, str], *out: dict[str, Any]) -> AsgiResponse:
        body = {"session": who["session"], "since": who["v"], "out": list(out)}
        return _post(served, C.SYNC_PATH, body, headers)

    one, two, three = join("감자", a), join("고구마", b), join("옥수수", c)
    assert len({who["me"]["by"] for who in (one, two, three)}) == 3, "같은 기기 열쇠여도 딴 사람"
    to = two["me"]["by"]
    stolen = sync(one, c, _dm(1, to, "남의 표로"))
    assert stolen.status == 410 and "in" not in _body(sync(two, b))["data"]
    forged = {"by": one["me"]["by"], "name": "감자"}
    sent = sync(three, c, _dm(1, to, "나는 감자", **{"from": forged, **forged}))
    assert _body(sent)["data"]["in"] == [{"k": "ack", "i": 1, "ok": True}]
    heard = sync(two, b)
    assert [item["from"] for item in _body(heard)["data"]["in"]] == [
        {"by": three["me"]["by"], "name": "옥수수"}
    ]

    async def scene() -> None:
        headers = {**_socket_headers(session_cookie(cfg, accounts[0]))}
        guest = await Guest(served, C.SOCKET_PATH, headers).connect()
        await guest.say({"t": "join", "name": "감자", "key": device(3), "fellback": False, **_CAPS})
        assert guest.last("welcome")["me"]["by"] == one["me"]["by"], "다시 들어와도 같은 사람"
        await guest.say(_dm(1, to, "소켓에서"))
        C.current().tick()
        await settle()
        assert guest.last("peers")["in"] == [{"k": "ack", "i": 1, "ok": True}]
        await guest.stop()

    run(scene)
    last = sync(two, b)
    assert _body(last)["data"]["in"][0]["from"] == {"by": one["me"]["by"], "name": "감자"}
    for text in (sent.text, heard.text, last.text):
        assert not any(account in text for account in accounts)


def test_on_mode_polling_adds_no_sso_event_per_request(gated: tuple[Any, Any]) -> None:
    served, cfg = gated
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.VIEWER])
    data = _body(_post(served, C.JOIN_PATH, {"name": "감자"}, api_headers(cookie)))["data"]
    before = len(runtime.recent_events())
    for _ in range(10):
        body = {"session": data["session"], "since": data["v"], "patch": {"x": 1}}
        assert _post(served, C.SYNC_PATH, body, api_headers(cookie)).status == 200
        http(served, "GET", C.STATUS_PATH, headers=api_headers(cookie))
    assert len(runtime.recent_events()) == before


def test_on_mode_a_silent_socket_is_closed_but_the_login_stands(
    gated: tuple[Any, Any], clock: Clock
) -> None:
    """얼었다 깨어난 탭 — 허브가 말 없는 ws 를 닫아도(1008) 세션이 살아 있으면 손님이 다시 묻는 상태
    창구가 200 이다(손님 통로는 그 답으로 로그인 끝이 아니라 다시 붙기로 간다). 문지기는 그 닫힘을
    세션 끝 사건으로 적지 않는다."""
    served, cfg = gated
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.EDITOR])
    before = [event.event for event in runtime.recent_events()]

    async def scene() -> None:
        guest = await Guest(served, C.SOCKET_PATH, _socket_headers(cookie)).connect()
        await guest.say({"t": "join", "name": "감자", "fellback": False})
        assert guest.last("welcome")["me"]["name"] == "감자"
        clock.advance(C.SILENT_SECONDS + 1)
        C.current().tick()
        await settle()
        assert guest.closed == C.CLOSE_POLICY
        await guest.stop()

    run(scene)
    status = http(served, "GET", C.STATUS_PATH, headers=api_headers(cookie))
    assert status.status == 200 and _body(status)["data"]["enabled"] is True
    after = [event.event for event in runtime.recent_events()]
    assert after.count("session_closed") == before.count("session_closed")


def test_on_mode_socket_talk_refuse_and_moved(gated: tuple[Any, Any]) -> None:
    served, cfg = gated
    editor = session_cookie(cfg, GRADE_ACCOUNTS[grades.EDITOR])
    viewer = session_cookie(cfg, GRADE_ACCOUNTS[grades.VIEWER])

    async def scene() -> None:
        a = await Guest(served, C.SOCKET_PATH, _socket_headers(editor)).connect()
        assert a.accepted
        # 켜짐에서는 손님 열쇠를 보지 않는다(없어도 · 꼴 밖이어도 문지기 신원).
        await a.say({"t": "join", "name": "감자", "key": "x", "fellback": False})
        welcome = a.last("welcome")
        assert welcome["me"]["name"] == "감자"
        b = await Guest(served, C.SOCKET_PATH, _socket_headers(viewer)).connect()
        await b.say({"t": "join", "name": "감자", "fellback": False})
        assert b.last("refuse")["code"] == C.NAME_TAKEN
        assert b.closed == C.CLOSE_REFUSED
        c = await Guest(served, C.SOCKET_PATH, _socket_headers(viewer)).connect()
        await c.say({"t": "join", "name": "고구마", "fellback": False})
        assert [peer["name"] for peer in c.last("welcome")["peers"]] == ["감자"]
        C.current().tick()
        await settle()
        assert [peer["name"] for peer in a.last("peers")["joined"]] == ["고구마"]
        again = await Guest(served, C.SOCKET_PATH, _socket_headers(editor)).connect()
        await again.say({"t": "join", "name": "감자", "fellback": False})
        assert a.says()[-1] == {"t": "moved"} and a.closed == C.CLOSE_MOVED
        assert again.last("welcome")["me"]["by"] == welcome["me"]["by"]
        for guest in (a, b, c, again):
            text = json.dumps(guest.says(), ensure_ascii=False)
            assert GRADE_ACCOUNTS[grades.EDITOR] not in text
            assert GRADE_ACCOUNTS[grades.VIEWER] not in text
            await guest.stop()

    run(scene)
    closes = C.current().snapshot()["closes"]
    assert closes["4001"] == 1 and closes["4002"] == 1
