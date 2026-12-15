# Purpose: 텃밭마을 저장 창구를 새 서버 · 가짜 S3 로 끝에서 끝까지 — 신원 · 고장 · 꺼진 자리 · 흔적.

"""저장 창구 둘(`open` · `save`)과 차례표를 실은 join 을 새 서버 앱에 그대로 부른다.

- 서버는 통합인증 켜짐(`web_sso_support.start_operational`) + 동기화 `managed` 이고, 저장 객체
  (`community/…`)만 서명을 검증하는 가짜 S3(`scripts/s3_mock_store.py`)로 간다 — 명단 · 등급 파일은
  그 도우미의 가짜 버킷 그대로다.
- 올리기는 손으로 민다(`step`). 앞 창을 기다리는 초는 시험에서 줄인다(`short_wait`).
- 저장이 서지 않는 자리(통합인증 꺼짐 · 동기화 `local`)는 S3 요청이 0 이고 답이 앞과 같다.
- 서버 시각(`now`)은 받은 답에만 있다 — `taken` 이 걷어 보고 꼴을 확인한다.

규칙 하나하나(차례표 · 쉼 · 이름 표)는 `tests/test_community_store.py` 다. 사람 · 별명은 합성이다.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import AsgiResponse, _http, http
from community_support import (
    SAME_ORIGIN,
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
from starlette.concurrency import run_in_threadpool
from web_sso_support import api_headers, plugged, session_cookie, start_operational, write_www

from capa_simulation.api import community, community_store, host, identity_gate
from capa_simulation.auth import grades, names, runtime
from capa_simulation.io import object_storage, s3_small, village_saves
from capa_simulation.io.s3_small import S3Failure

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from s3_mock_store import MockStore, start_mock  # noqa: E402

C = community
S = community_store
KIM = GRADE_ACCOUNTS[grades.EDITOR]
LEE = GRADE_ACCOUNTS[grades.VIEWER]
MANAGED = {object_storage.MODE_ENV: object_storage.MODE_MANAGED}
# conftest · 도우미가 바꾸기 전의 진짜 S3 부르기.
REAL_GET, REAL_PUT = s3_small.get_object, s3_small.put_object


def save_key(loginid: str) -> str:
    return village_saves.save_key(village_saves.object_name(loginid))


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[Clock]:
    monkeypatch.delenv(C.COMMUNITY_SWITCH_ENV, raising=False)
    monkeypatch.delenv(object_storage.MODE_ENV, raising=False)
    ticking = Clock()
    C.reset(clock=ticking, autotick=False)
    yield ticking
    C.reset()


@pytest.fixture
def store() -> Iterator[MockStore]:
    mock = MockStore()
    server, endpoint = start_mock(mock)
    mock_endpoint[id(mock)] = endpoint
    yield mock
    del mock_endpoint[id(mock)]
    server.shutdown()
    server.server_close()


mock_endpoint: dict[int, str] = {}


def _s3(store: MockStore) -> dict[str, str]:
    return {
        names.ENV_S3_ACCESS_KEY: store.access_key,
        names.ENV_S3_SECRET_KEY: store.secret_key,
        names.ENV_S3_ENDPOINT: mock_endpoint[id(store)],
        names.ENV_S3_BUCKET: store.bucket,
        names.ENV_S3_REGION: store.region,
    }


class Server:
    """통합인증 켜진 새 서버 하나 — 사람마다의 쿠키로 창구를 부른다."""

    def __init__(self, app: Any, cfg: Any) -> None:
        self.app = app
        self.cfg = cfg

    def headers(self, loginid: str | None, **more: str | None) -> dict[str, str]:
        cookie = None if loginid is None else session_cookie(self.cfg, loginid)
        return api_headers(cookie, **more)

    def post(
        self, path: str, loginid: str | None, body: object = None, **more: str | None
    ) -> AsgiResponse:
        raw = body if isinstance(body, bytes) else json.dumps(body or {}).encode("utf-8")
        return http(self.app, "POST", path, headers=self.headers(loginid, **more), body=raw)

    def open(self, loginid: str, turn: str | None = None) -> dict[str, Any]:
        answer = self.post(C.OPEN_PATH, loginid, {} if turn is None else {"turn": turn})
        return taken(answer.status, answer.text)

    def save(self, loginid: str, turn: str, rev: int, **more: Any) -> AsgiResponse:
        body = {"turn": turn, "rev": rev, "made": turn, "save": game(rev), **more}
        return self.post(C.SAVE_PATH, loginid, body)

    def join(self, loginid: str, nick: str, **more: Any) -> AsgiResponse:
        return self.post(C.JOIN_PATH, loginid, {"name": nick, "via": "poll", **more})

    def socket(self, loginid: str) -> Guest:
        headers = {
            "origin": PUBLIC_URL,
            "host": "capa.example.invalid",
            "cookie": session_cookie(self.cfg, loginid),
        }
        return Guest(self.app, C.SOCKET_PATH, headers)


def _serve(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, store: MockStore, overrides: dict[str, str]
) -> Server:
    app = plugged(host.create_host(write_www(tmp_path / "www")))
    cfg = start_operational(monkeypatch, {**_s3(store), **overrides})
    fake_get, fake_put = s3_small.get_object, s3_small.put_object

    def get(target: Any, key: str, **more: Any) -> Any:
        ours = key.startswith(village_saves.PREFIX)
        return (REAL_GET if ours else fake_get)(target, key, **more)

    def put(target: Any, key: str, body: bytes, **more: Any) -> str:
        ours = key.startswith(village_saves.PREFIX)
        return (REAL_PUT if ours else fake_put)(target, key, body, **more)

    monkeypatch.setattr(s3_small, "get_object", get)
    monkeypatch.setattr(s3_small, "put_object", put)
    return Server(app, cfg)


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, store: MockStore) -> Server:
    return _serve(monkeypatch, tmp_path, store, MANAGED)


@pytest.fixture
def short_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(community_store, "OPEN_WAIT", 0.05)


def game(rev: int) -> dict[str, Any]:
    return {"v": 2, "coins": rev, "sign": "한글 🌱"}


def taken(status: int, text: str) -> dict[str, Any]:
    """받은 답의 칸 — 서버 시각은 확인하고 뺀다(서지 않는 자리의 답에는 없다)."""
    assert status == 200, text
    data = dict(json.loads(text)["data"])
    if data == {"store": False}:
        return data
    now = data.pop("now")
    assert type(now) is int and abs(now / 1000 - time.time()) < 60
    return data


def saved(answer: AsgiResponse) -> dict[str, Any]:
    return taken(answer.status, answer.text)


def step() -> None:
    asyncio.run(C.current().shelf.step())


def refusal(answer: AsgiResponse) -> tuple[int, str]:
    body = json.loads(answer.text)
    assert body["message"] == C.MESSAGES[body["error"]]
    assert body["data"] is None and "now" not in body
    return answer.status, body["error"]


def keys(store: MockStore, method: str) -> list[str]:
    """가짜 S3 가 받은 저장 객체의 열쇠(버킷 앞머리 없이)."""
    bucket = f"/{store.bucket}/"
    return [path.removeprefix(bucket) for verb, path in store.requests if verb == method]


# --------------------------------------------------------------------------- 끝에서 끝까지
def test_open_save_leave_and_open_again_after_a_restart(
    server: Server, store: MockStore, short_wait: None
) -> None:
    first = server.open(KIM)
    assert first == {
        "store": True,
        "turn": first["turn"],
        "same": False,
        "name": None,
        "rev": 0,
        "made": None,
        "save": None,
    }
    turn = first["turn"]
    joined = server.join(KIM, "감자", turn=turn)
    assert joined.status == 200 and json.loads(joined.text)["data"]["me"]["name"] == "감자"
    assert saved(server.save(KIM, turn, 1)) == {"rev": 1, "held": False}
    assert server.open(KIM, turn) == {
        "store": True,
        "turn": turn,
        "same": True,
        "name": "감자",
        "rev": 1,
    }
    assert saved(server.save(KIM, turn, 2, last=True))["rev"] == 2
    step()
    stored = json.loads(store.objects[save_key(KIM)])
    assert (stored["rev"], stored["made"], stored["save"]) == (2, turn, game(2))
    assert "now" not in stored
    assert stored["name"] == "감자"
    # 서버가 다시 떴다 — 다른 PC 의 첫 열기. loginid 의 대소문자가 달라도 한 사람이다.
    C.reset(clock=Clock(), autotick=False)
    again = server.open(KIM.upper())
    assert (again["rev"], again["made"], again["save"]) == (2, turn, game(2))
    assert again["name"] == "감자" and again["turn"] != turn
    assert refusal(server.save(KIM, turn, 3)) == (409, S.MOVED)
    assert refusal(server.join(KIM, "감자", turn=turn)) == (409, S.MOVED)
    assert server.join(KIM, "감자", turn=again["turn"]).status == 200


def test_a_second_place_closes_the_first_and_keeps_its_last_save(server: Server) -> None:
    async def scene() -> None:
        a = await _open(server, KIM)
        one = await server.socket(KIM).connect()
        await one.say({"t": "join", "name": "감자", "turn": a["turn"]})
        assert one.last("welcome")["me"]["name"] == "감자"
        await _save(server, KIM, a["turn"], 1)
        opening = asyncio.ensure_future(_open(server, KIM))
        for _ in range(200):
            await asyncio.sleep(0.005)
            if one.closed is not None:
                break
        assert one.closed == C.CLOSE_MOVED and not opening.done()
        assert await _save(server, KIM, a["turn"], 2, last=True) == (200, {"rev": 2, "held": False})
        b = await opening
        assert (b["rev"], b["save"]) == (2, game(2))
        status, body = await _save(server, KIM, a["turn"], 3)
        assert (status, body["error"]) == (409, S.MOVED)
        two = await server.socket(KIM).connect()
        await two.say({"t": "join", "name": "감자", "turn": b["turn"]})
        assert two.last("welcome")["me"]["name"] == "감자"
        for guest in (one, two):
            await guest.stop()

    run(scene)


def test_a_running_server_uploads_by_itself(
    server: Server, store: MockStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """손으로 밀지 않아도 — 운영이 세우는 그대로의 허브(`reset()`)가 저장 뒤 스스로 올린다."""
    monkeypatch.setattr(community_store, "STEP_GAP", 0.01)
    C.reset()

    async def scene() -> None:
        opened = await _open(server, KIM)
        assert (await _save(server, KIM, opened["turn"], 1))[0] == 200
        for _ in range(500):
            if save_key(KIM) in store.objects:
                break
            await asyncio.sleep(0.01)

    run(scene)
    assert json.loads(store.objects[save_key(KIM)])["rev"] == 1


async def _post_in(
    server: Server, path: str, loginid: str, body: object
) -> tuple[int, dict[str, Any]]:
    raw = json.dumps(body).encode("utf-8")
    answer = await _http(server.app, "POST", path, server.headers(loginid), [raw])
    if answer.status != 200:
        return answer.status, dict(json.loads(answer.text))
    if path == C.JOIN_PATH:
        return 200, dict(json.loads(answer.text)["data"])
    return 200, taken(200, answer.text)


async def _open(server: Server, loginid: str, turn: str | None = None) -> dict[str, Any]:
    status, body = await _post_in(
        server, C.OPEN_PATH, loginid, {} if turn is None else {"turn": turn}
    )
    assert status == 200, body
    return body


async def _save(
    server: Server, loginid: str, turn: str, rev: int, **more: Any
) -> tuple[int, dict[str, Any]]:
    body = {"turn": turn, "rev": rev, "made": turn, "save": game(rev), **more}
    return await _post_in(server, C.SAVE_PATH, loginid, body)


# --------------------------------------------------------------------------- 거절
def test_refusals_before_the_box(server: Server, store: MockStore) -> None:
    for path in (C.OPEN_PATH, C.SAVE_PATH):
        assert server.post(path, None).status == 401
        assert server.post(path, KIM, x_capa_tab=None).status == 403
        wrong = http(server.app, "GET", path, headers=server.headers(KIM))
        assert refusal(wrong) == (405, C.METHOD_REFUSED)
    assert refusal(server.post(C.SAVE_PATH, KIM, {"turn": "x"})) == (410, S.REOPEN)
    assert store.requests == []
    assert refusal(server.post(C.OPEN_PATH, KIM, {"turn": 3})) == (400, C.BAD_REQUEST)
    assert refusal(server.post(C.OPEN_PATH, KIM, b"[]")) == (400, C.BAD_REQUEST)


def test_a_page_of_another_account_is_turned_back(server: Server, store: MockStore) -> None:
    """로그인한 사람이 바뀐 뒤 남은 화면(계정 머리가 다름)은 저장하지 못한다."""
    for path in (C.OPEN_PATH, C.SAVE_PATH):
        answer = server.post(path, KIM, {"turn": "x"}, x_capa_account=LEE)
        assert answer.status == identity_gate.ACCOUNT_CHANGED_STATUS
        assert json.loads(answer.text)["error"] == identity_gate.ACCOUNT_CHANGED_CODE
    assert store.requests == []
    assert server.post(C.OPEN_PATH, KIM, x_capa_account=KIM).status == 200


def test_bodies_out_of_shape_are_400_and_too_big_is_413(server: Server) -> None:
    turn = server.open(KIM)["turn"]
    head = f'{{"turn":"{turn}","rev":1,"made":"{turn}","save":{{"v":2,"x":'.encode()
    for value in (b"NaN", b"Infinity", b"1e999", b'"\\ud800"', b'"\xff"'):
        answer = server.post(C.SAVE_PATH, KIM, head + value + b"}}")
        assert refusal(answer) == (400, C.BAD_REQUEST), value
    for made in (b"", b"\\ud800"):
        body = b'{"turn":"%s","rev":1,"made":"%s","save":{"v":2}}' % (turn.encode(), made)
        assert refusal(server.post(C.SAVE_PATH, KIM, body)) == (400, C.BAD_REQUEST), made
    big = head + b'"' + b"a" * (S.MAX_SAVE_BODY - len(head) - 4) + b'"}}'
    assert len(big) == S.MAX_SAVE_BODY
    assert server.post(C.SAVE_PATH, KIM, big).status == 200
    assert refusal(server.post(C.SAVE_PATH, KIM, big + b" ")) == (413, C.TOO_LARGE)
    # 다른 창구의 상한은 그대로다.
    long_name = {"name": "a" * C.MAX_BODY_BYTES}
    assert refusal(server.post(C.JOIN_PATH, KIM, long_name)) == (413, C.TOO_LARGE)
    assert refusal(server.post(C.OPEN_PATH, KIM, long_name)) == (413, C.TOO_LARGE)


def test_over_the_rate_the_body_is_not_read(server: Server) -> None:
    turn = server.open(KIM)["turn"]
    for _ in range(10):
        assert server.post(C.SAVE_PATH, KIM, {"turn": turn}).status == 200
    read: list[int] = []

    async def scene() -> None:
        async def receive() -> dict[str, Any]:
            read.append(1)
            return {"type": "http.request", "body": b"{}", "more_body": False}

        sent: list[Any] = []

        async def send(message: Any) -> None:
            sent.append(message)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": C.SAVE_PATH,
            "raw_path": C.SAVE_PATH.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [(k.encode(), v.encode()) for k, v in server.headers(KIM).items()],
            "client": ("127.0.0.1", 50000),
            "server": ("127.0.0.1", 8581),
        }
        await server.app(scope, receive, send)
        assert sent[0]["status"] == 429

    run(scene)
    assert read == []
    answer = server.save(KIM, turn, 1)
    assert refusal(answer) == (429, S.RATE_LIMITED)


# --------------------------------------------------------------------------- 고장
def test_a_store_that_fails_and_heals_ends_with_the_newest_save(
    server: Server, store: MockStore, clock: Clock
) -> None:
    turn = server.open(KIM)["turn"]
    assert server.join(KIM, "감자", turn=turn).status == 200
    step()
    for fault in ({"status": 503}, {"status": 500, "stored": True}, {"status": 503}):
        store.force_on("PUT", village_saves.SAVES_PREFIX, **fault)
    for rev in (1, 2, 3):
        assert server.save(KIM, turn, rev).status == 200
        step()
        assert saved(server.save(KIM, turn, rev)) == {"rev": rev, "held": True}
        clock.advance(S.BACKOFF[-1])
    step()
    assert saved(server.save(KIM, turn, 3)) == {"rev": 3, "held": False}
    assert json.loads(store.objects[save_key(KIM)])["rev"] == 3


def test_a_put_that_landed_but_answered_late_is_put_again_the_same(
    server: Server, store: MockStore, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    turn = server.open(KIM)["turn"]
    assert server.save(KIM, turn, 1).status == 200
    with monkeypatch.context() as patch:
        patch.setattr(s3_small, "REQUEST_DEADLINE_SECONDS", 0.3)
        store.answer_delay["PUT"] = 0.6
        step()
    store.answer_delay.clear()
    assert C.current().shelf.snapshot()["paused"] == 1
    landed = json.loads(store.objects[save_key(KIM)])
    assert landed["rev"] == 1 and C.current().shelf.snapshot()["waiting"] == 1
    clock.advance(S.BACKOFF[0])
    step()
    again = json.loads(store.objects[save_key(KIM)])
    assert {**again, "saved_at": ""} == {**landed, "saved_at": ""}
    assert C.current().shelf.snapshot()["waiting"] == 0


def test_a_missing_key_answered_403_keeps_only_the_new_person_out(
    server: Server, store: MockStore
) -> None:
    """목록 보기 권한이 없는 저장소는 없는 열쇠에 403 을 준다 — 「없음」 으로 읽지 않는다."""
    body = village_saves.write_save(
        village_saves.SaveFile(
            8, "before", "2026-12-14T00:00:00+00:00", "감자", village_saves.pack(game(8))
        )
    )
    store.put(save_key(KIM), body)
    store.put(village_saves.NAMES_KEY, village_saves.write_names({}))
    store.force_on("GET", save_key(LEE), status=403, code="AccessDenied", times=99)
    assert refusal(server.post(C.OPEN_PATH, LEE)) == (503, S.UNREAD)
    assert server.open(KIM)["rev"] == 8
    step()
    assert save_key(LEE) not in store.objects
    assert save_key(LEE) not in keys(store, "PUT")


@pytest.mark.parametrize("answer", [(404, b"<html>not here</html>"), (404, b""), (200, b"<html>")])
def test_an_answer_that_is_not_the_stores_is_never_no_file(
    server: Server, store: MockStore, answer: tuple[int, bytes]
) -> None:
    """저장소 앞단이 대신 답한 404 · 200 은 「없음」 도 「판」 도 아니다."""
    store.raw["GET"] = answer
    status, code = refusal(server.post(C.OPEN_PATH, KIM))
    # 앞단의 200 은 이름 표도 어긋나게 읽히므로 그 사람 파일에서 깨짐으로 선다.
    assert (status, code) == ((409, S.BROKEN) if answer[0] == 200 else (503, S.UNREAD))
    assert refusal(server.post(C.SAVE_PATH, KIM, {"turn": "x"})) == (410, S.REOPEN)
    store.raw.clear()
    step()
    assert keys(store, "PUT") == []


def test_a_broken_file_is_409_and_stays_as_it_was(server: Server, store: MockStore) -> None:
    store.put(save_key(KIM), b'{"format":1,"rev":3,')
    assert refusal(server.post(C.OPEN_PATH, KIM)) == (409, S.BROKEN)
    assert server.open(LEE)["rev"] == 0
    step()
    assert store.objects[save_key(KIM)] == b'{"format":1,"rev":3,'


# --------------------------------------------------------------------------- 서지 않는 자리
def test_with_the_login_off_nothing_changes_and_s3_is_not_called(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, store: MockStore
) -> None:
    for name, value in {**_s3(store), **MANAGED}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(C, "secrets", FixedIds())
    C.reset(clock=Clock(), autotick=False)
    app = host.create_host(write_www(tmp_path / "www"))
    for path in (C.OPEN_PATH, C.SAVE_PATH):
        assert http(app, "POST", path, headers=SAME_ORIGIN, body=b"{}").status == 403
    opened = http(app, "POST", C.OPEN_PATH, headers=WRITE, body=b'{"turn":"old"}')
    assert opened.status == 200 and json.loads(opened.text)["data"] == {"store": False}
    kept = http(app, "POST", C.SAVE_PATH, headers=WRITE, body=b'{"turn":"old"}')
    assert refusal(kept) == (410, S.REOPEN)
    status = http(app, "GET", C.STATUS_PATH)
    assert '"data":{"enabled":true,"online":0,"full":false,"instance":"0000000000000001"}' in (
        status.text
    )

    async def scene() -> None:
        a = await Guest(app, C.SOCKET_PATH, SAME_ORIGIN).connect()
        await a.say(join_say("감자", 1))
        b = await Guest(app, C.SOCKET_PATH, SAME_ORIGIN).connect()
        await b.say(join_say("고구마", 2))
        assert b.texts() == [OFF_WELCOME]
        await a.stop()
        await b.stop()

    run(scene)
    assert store.requests == []
    assert C.current().shelf.snapshot()["boxes"] == 0


# 저장이 없던 판의 허브가 같은 차례로 부를 때 보내는 글 그대로다.
OFF_WELCOME = (
    '{"t":"welcome","instance":"0000000000000001","me":{"peer":"0000000000000005",'
    '"by":"000000000004","name":"고구마","sid":1,"presence":{}},"v":2,"peers":['
    '{"peer":"0000000000000003","by":"000000000002","name":"감자","sid":0,"presence":{}}]}'
)


def test_with_the_sync_local_the_browser_keeps_the_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, store: MockStore
) -> None:
    server = _serve(monkeypatch, tmp_path, store, {})
    assert server.open(KIM) == {"store": False}
    assert refusal(server.save(KIM, "old", 1)) == (410, S.REOPEN)
    assert server.join(KIM, "감자").status == 200
    step()
    assert store.requests == []


def test_a_wrong_mode_never_falls_back_to_the_browser(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, store: MockStore
) -> None:
    server = _serve(monkeypatch, tmp_path, store, {object_storage.MODE_ENV: "manged"})
    assert refusal(server.post(C.OPEN_PATH, KIM)) == (503, S.UNREAD)
    assert refusal(server.save(KIM, "old", 1)) == (410, S.REOPEN)
    assert store.requests == []


def test_the_community_switch_closes_both(
    server: Server, store: MockStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(C.COMMUNITY_SWITCH_ENV, "off")
    for path in (C.OPEN_PATH, C.SAVE_PATH):
        assert refusal(server.post(path, KIM)) == (404, C.OFF)
    assert store.requests == []


# --------------------------------------------------------------------------- join 의 차례표
@pytest.mark.parametrize("via", ["poll", "ws"])
def test_the_join_turn_on_both_roads(server: Server, short_wait: None, via: str) -> None:
    async def join(turn: str | None, nick: str = "감자") -> str:
        more: dict[str, Any] = {} if turn is None else {"turn": turn}
        if via == "poll":
            status, body = await _post_in(server, C.JOIN_PATH, KIM, {"name": nick, **more})
            return "in" if status == 200 else str(body["error"])
        guest = await server.socket(KIM).connect()
        guests.append(guest)
        await guest.say({"t": "join", "name": nick, **more})
        if guest.says("welcome"):
            return "in"
        assert guest.closed == C.CLOSE_REFUSED
        return str(guest.last("refuse")["code"])

    guests: list[Guest] = []

    async def scene() -> None:
        assert await join("stale") == S.REOPEN, "서버가 다시 떴다"
        assert await join(None) == "in", "12-14 탭"
        a = await _open(server, KIM)
        assert await join("stale") == S.MOVED
        assert await join(a["turn"]) == "in"
        assert await join(None) == S.MOVED, "저장 중인 창을 밀지 못한다"
        assert await join(a["turn"]) == "in", "같은 창의 다시 붙기"
        for guest in guests:
            await guest.stop()

    run(scene)


def test_another_place_takes_over_the_game_and_the_block_list(
    server: Server, clock: Clock, short_wait: None
) -> None:
    """다른 PC 에서 들어와 앞 창이 닫혀도 같은 사람이다 — 두던 판은 새 창으로 오고, 걸린 청하기는
    끝나고, 막은 목록은 그대로다(새 창이 첫 들어가기에 목록을 싣지 않아도)."""

    def sync(who: str, session: str, *out: dict[str, Any]) -> list[dict[str, Any]]:
        body = {"session": session, "since": 0, **({"out": list(out)} if out else {})}
        return list(json.loads(server.post(C.SYNC_PATH, who, body).text)["data"].get("in", []))

    def join(who: str, nick: str, turn: str, **more: Any) -> tuple[str, str]:
        more = {"turn": turn, "caps": ["delta", "dm", "play"], **more}
        data = json.loads(server.join(who, nick, **more).text)["data"]
        return data["session"], data["me"]["by"]

    def say(i: int, k: str, to: str | None = None, **b: Any) -> dict[str, Any]:
        return {"t": "x", "i": i, "k": k, **({} if to is None else {"to": to}), "b": b}

    def of(items: list[dict[str, Any]], k: str) -> list[dict[str, Any]]:
        return [item for item in items if item["k"] == k]

    kim, lee, park = KIM, LEE, GRADE_ACCOUNTS[grades.MANAGER]
    one, mine = join(kim, "감자", server.open(kim)["turn"], blk=["당근"])
    other, yours = join(lee, "옥수수", server.open(lee)["turn"])
    third, _ = join(park, "당근", server.open(park)["turn"])
    [asked] = of(sync(kim, one, say(1, "inv", yours, g="om")), "asked")
    [answered] = of(sync(lee, other, say(1, "ans", ask=asked["ask"], yes=True)), "room")
    assert answered["away"] is None

    again = server.open(kim)
    assert refusal(server.post(C.SYNC_PATH, kim, {"session": one, "since": 0})) == (409, S.MOVED)
    clock.advance(2.0)
    [waits] = of(sync(lee, other), "room")
    assert (waits["tb"], 0 < waits["away"] <= 30_000) == (answered["tb"], True)
    two, still = join(kim, "감자", again["turn"])
    assert still == mine
    [sheet] = of(sync(kim, two), "room")
    assert (sheet["tb"], sheet["done"], sheet["away"]) == (answered["tb"], None, None)
    [back] = of(sync(lee, other), "room")
    assert back["away"] is None
    [refused] = of(sync(park, third, say(1, "dm", mine, m="안녕")), "ack")
    assert (refused["ok"], refused["code"]) == (False, "closed")

    # 걸린 청하기는 창을 옮기면 끝난다 — 두 쪽이 안다.
    sync(lee, other, say(2, "bye", tb=sheet["tb"]))
    [asked] = of(sync(lee, other, say(3, "inv", mine, g="rp")), "asked")
    server.open(kim)
    [ended] = of(sync(lee, other), "ask_end")
    assert (ended["ask"], ended["why"]) == (asked["ask"], "gone")


def test_the_nick_of_someone_away_is_taken_and_comes_back(server: Server, store: MockStore) -> None:
    turn = server.open(KIM)["turn"]
    server.join(KIM, "감자", turn=turn)
    step()
    assert keys(store, "PUT") == [village_saves.NAMES_KEY], "판이 없으면 이름 표뿐이다"
    C.reset(clock=Clock(), autotick=False)
    mine = server.open(LEE)["turn"]
    assert refusal(server.join(LEE, "감자", turn=mine)) == (409, C.NAME_TAKEN)
    assert server.join(LEE, "고구마", turn=mine).status == 200
    back = server.open(KIM)
    assert (back["name"], back["rev"], back["save"]) == ("감자", 0, None)


# --------------------------------------------------------------------------- 흔적
def test_no_log_tally_event_or_neighbour_carries_the_person(
    server: Server, store: MockStore, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    nick, word = "비밀감자", "비밀표지판"
    texts: list[str] = []
    secrets_seen = [KIM, nick, word, village_saves.object_name(KIM), C._person_key("id", KIM)]

    async def scene() -> None:
        a = await _open(server, KIM)
        secrets_seen.append(a["turn"])
        mine = await server.socket(KIM).connect()
        await mine.say({"t": "join", "name": nick, "turn": a["turn"]})
        b = await _open(server, LEE)
        near = await server.socket(LEE).connect()
        await near.say({"t": "join", "name": "고구마", "turn": b["turn"]})
        faults: list[dict[str, Any]] = [
            {"status": 403, "code": "AccessDenied"},
            {"status": 500},
            {"status": 400, "code": word},
        ]
        for rev, fault in enumerate(faults, start=1):
            store.force_on("PUT", save_key(KIM), **fault)
            save = {**game(rev), "sign": word}
            assert (await _save(server, KIM, a["turn"], rev, save=save))[0] == 200
            await C.current().shelf.step()
            clock.advance(S.BACKOFF[-1])
            await C.current().shelf.step()
        for bad in ({"save": {"v": 2, "sign": word, "x": "\ud800"}}, {"made": 3}):
            assert (await _save(server, KIM, a["turn"], 9, **bad))[0] == 400
        C.current().tick()
        await settle()
        texts.extend(near.texts())
        texts.append(C.current().status())
        for guest in (mine, near):
            await guest.stop()

    run(scene)
    assert any(nick in text for text in texts), "이웃은 별명만 본다"
    hidden = [item for item in secrets_seen if item != nick]
    for text in texts:
        assert not any(item in text for item in hidden)
    watched = [caplog.text, repr(C.current().snapshot()), repr(runtime.recent_events())]
    assert "AccessDenied" in caplog.text
    for text in watched:
        for item in secrets_seen:
            assert item not in text


def test_an_error_inside_the_endpoint_tells_only_its_kind(
    server: Server, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def boom(*_: Any) -> Any:
        raise RuntimeError(f"{KIM} 비밀")

    monkeypatch.setattr(S.Shelf, "save", boom)
    turn = server.open(KIM)["turn"]
    answer = server.save(KIM, turn, 1)
    assert answer.status == 500 and "비밀" not in answer.text and KIM not in answer.text
    assert "RuntimeError" in caplog.text and "비밀" not in caplog.text and KIM not in caplog.text


# --------------------------------------------------------------------------- 스레드
def test_a_stuck_store_holds_at_most_four_threads_and_business_goes_on(
    server: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    turns = {who: server.open(who)["turn"] for who in (KIM, LEE)}
    for nick, (who, turn) in zip(("감자", "고구마"), turns.items(), strict=True):
        assert server.join(who, nick, turn=turn).status == 200
        assert server.save(who, turn, 1).status == 200
    release, lock = threading.Event(), threading.Lock()
    inside: list[int] = [0, 0]

    def stuck(*_: Any, **__: Any) -> Any:
        with lock:
            inside[0] += 1
            inside[1] = max(inside[1], inside[0])
        release.wait(20)
        with lock:
            inside[0] -= 1
        raise S3Failure(s3_small.KIND_TIMEOUT)

    async def scene() -> None:
        with monkeypatch.context() as patch:
            patch.setattr(s3_small, "get_object", stuck)
            patch.setattr(s3_small, "put_object", stuck)
            shelf = C.current().shelf
            stepping = asyncio.ensure_future(shelf.step())
            opening = [
                asyncio.ensure_future(shelf.open(f"demo.q{number}", None)) for number in range(12)
            ]
            while inside[0] < S.READERS + S.WRITERS:
                await asyncio.sleep(0.01)
            # 업무 창구가 쓰는 같은 풀이 그대로 돌고, 저장 받기는 스레드를 쓰지 않는다.
            business = [run_in_threadpool(threading.get_ident) for _ in range(30)]
            assert len(await asyncio.wait_for(asyncio.gather(*business), 5)) == 30
            assert (await asyncio.wait_for(_save(server, KIM, turns[KIM], 2), 5))[0] == 200
            assert inside[0] == inside[1] == S.READERS + S.WRITERS
            release.set()
            await stepping
            assert set(await asyncio.gather(*opening)) == {S.UNREAD}

    try:
        run(scene)
    finally:
        release.set()


def test_the_dev_device_key_never_reaches_the_store(tmp_path: Path) -> None:
    """통합인증이 꺼진 서버의 기기 열쇠는 loginid 가 아니다 — 저장 열쇠로 쓰이지 않는다."""
    app = host.create_host(write_www(tmp_path / "www"))
    body = json.dumps({"key": device(1)}).encode("utf-8")
    opened = http(app, "POST", C.OPEN_PATH, headers=WRITE, body=body)
    assert json.loads(opened.text)["data"] == {"store": False}
