# Purpose: 커뮤니티 허브 시험 도우미 — 가짜 시계 · 웹소켓 · 폴링 손님 · 합성 열쇠와 머리.

"""커뮤니티 시험 재료(httpx 없이 ASGI 를 직접 부른다 — `asgi_driver` 꼴).

- `Clock` — 손으로 미는 단조 시계(`community.reset(clock=…)`). 벽시계 잠은 쓰지 않는다.
- `Guest` — 한 이벤트 루프 안의 웹소켓 손님 하나. 말을 보내면 루프를 몇 바퀴 돌려(`settle` —
  `asyncio.sleep(0)` 만) 앱이 보낸 것을 모은다. 여럿을 한 루프에 띄워 서로 받는지 본다.
  `stall` 이면 첫 말 뒤 보내기가 막힌다(느린 손님).
- `Poller` — 폴링 손님 하나. 허브 메서드를 바로 부르고 봉투 번호(`i`)를 스스로 붙인다. 낼 이름표는
  `caps` 다. `code_of` 는 답에 든 받음 확인 하나를 `ok` · 까닭 코드로 읽는다.
- `run` — 코루틴 하나를 새 루프에서(30초 안전 한도).
- `FixedIds` — 허브가 짓는 무작위 id(instance · peer · by · 폴링 세션)를 차례 번호로 바꾼다
  (바이트 대조 — 같은 차례로 부르면 같은 글).
- 기기 열쇠 · 출처 머리는 합성 값이다.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping, MutableMapping
from typing import Any, ClassVar, Final, TypeVar

from capa_simulation.api import community

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
App = Callable[[Scope, Callable[[], Awaitable[Message]], Callable[[Message], Awaitable[None]]], Any]
T = TypeVar("T")

HOST: Final = "127.0.0.1:8770"
ORIGIN: Final = f"http://{HOST}"
SAME_ORIGIN: Final = {"host": HOST, "origin": ORIGIN}
TAB: Final = "tab-community-1"
WRITE: Final = {**SAME_ORIGIN, "x-capa-tab": TAB, "content-type": "application/json"}


def device(index: int) -> str:
    """합성 기기 열쇠(16자 넘게)."""
    return f"demo-device-{index:08d}"


class FixedIds:
    """`community.secrets` 자리에 끼우는 차례 번호 id(모듈 설명)."""

    def __init__(self) -> None:
        self.count = 0

    def token_hex(self, size: int) -> str:
        self.count += 1
        return f"{self.count:0{size * 2}x}"

    def token_urlsafe(self, size: int) -> str:
        self.count += 1
        return f"session{self.count:03d}"


class Clock:
    """손으로 미는 시계."""

    def __init__(self, start: float = 1000.0) -> None:
        self.at = start

    def __call__(self) -> float:
        return self.at

    def advance(self, seconds: float) -> None:
        self.at += seconds


async def settle(rounds: int = 40) -> None:
    """루프를 몇 바퀴 돌린다(시간은 흐르지 않는다)."""
    for _ in range(rounds):
        await asyncio.sleep(0)


def run(make: Callable[[], Awaitable[T]]) -> T:
    async def guarded() -> T:
        return await asyncio.wait_for(make(), timeout=30)

    return asyncio.run(guarded())


def socket_scope(path: str, headers: Mapping[str, str]) -> Scope:
    return {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "scheme": "ws",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "root_path": "",
        "headers": [
            (key.lower().encode("latin-1"), value.encode("latin-1"))
            for key, value in headers.items()
        ],
        "client": ("127.0.0.1", 50001),
        "server": ("127.0.0.1", 8770),
        "subprotocols": [],
    }


class Guest:
    """웹소켓 손님 하나(모듈 설명)."""

    def __init__(
        self, app: App, path: str, headers: Mapping[str, str], *, stall: bool = False
    ) -> None:
        self.app = app
        self.scope = socket_scope(path, headers)
        self.inbox: asyncio.Queue[Message] = asyncio.Queue()
        self.sent: list[Message] = []
        self.stall = stall
        self.task: asyncio.Future[Any] | None = None

    async def _receive(self) -> Message:
        return await self.inbox.get()

    async def _send(self, message: Message) -> None:
        self.sent.append(message)
        if self.stall and message["type"] == "websocket.send":
            await asyncio.Event().wait()

    async def connect(self) -> Guest:
        self.inbox.put_nowait({"type": "websocket.connect"})
        self.task = asyncio.ensure_future(self.app(self.scope, self._receive, self._send))
        await settle()
        return self

    async def say(self, message: object, *, raw: str | None = None) -> None:
        text = raw if raw is not None else json.dumps(message, ensure_ascii=False)
        self.inbox.put_nowait({"type": "websocket.receive", "text": text})
        await settle()

    async def hang_up(self, code: int = 1000) -> None:
        self.inbox.put_nowait({"type": "websocket.disconnect", "code": code})
        await settle()

    @property
    def accepted(self) -> bool:
        return any(message["type"] == "websocket.accept" for message in self.sent)

    @property
    def closed(self) -> int | None:
        for message in self.sent:
            if message["type"] == "websocket.close":
                return int(message.get("code", 1000))
        return None

    @property
    def done(self) -> bool:
        return self.task is not None and self.task.done()

    def says(self, kind: str | None = None) -> list[dict[str, Any]]:
        """앱이 보낸 글 말(JSON) — `kind` 를 주면 그 `t` 만."""
        found = [
            json.loads(message["text"])
            for message in self.sent
            if message["type"] == "websocket.send" and "text" in message
        ]
        return [item for item in found if kind is None or item.get("t") == kind]

    def texts(self) -> list[str]:
        """앱이 보낸 글 말 그대로(바이트 대조 — 칸 차례 · 빈칸까지)."""
        return [
            str(message["text"])
            for message in self.sent
            if message["type"] == "websocket.send" and "text" in message
        ]

    def last(self, kind: str) -> dict[str, Any]:
        items = self.says(kind)
        assert items, f"{kind} 말이 없다: {self.says()}"
        return items[-1]

    async def stop(self) -> None:
        """끝까지 — 아직 돌면 끊김을 보내고 기다린다."""
        if self.task is None:
            return
        if not self.task.done():
            self.inbox.put_nowait({"type": "websocket.disconnect", "code": 1000})
            await settle()
        if not self.task.done():
            self.task.cancel()
        try:
            await self.task
        except asyncio.CancelledError:
            pass


def join_say(name: str, index: int, *, fellback: bool = False) -> dict[str, Any]:
    return {"t": "join", "name": name, "key": device(index), "fellback": fellback}


def person_key(index: int) -> str:
    """그 기기 열쇠로 들어온 사람의 열쇠 — 웹소켓과 폴링이 같은 사람으로 본다."""
    return community._person_key("dev", f"dev:{device(index)}")


def code_of(got: list[dict[str, Any]]) -> str:
    """`in` 목록의 받음 확인 하나 — 되면 `ok`, 아니면 까닭 코드."""
    acks = [item for item in got if item["k"] == "ack"]
    assert len(acks) == 1, got
    return "ok" if acks[0]["ok"] else str(acks[0]["code"])


class Poller:
    """폴링 손님 하나 — `say` 가 번호를 붙여 `out` 한 묶음을 보내고 답의 `in` 을 준다."""

    caps: ClassVar[list[str]] = ["delta", "dm"]

    def __init__(self, index: int, name: str, **extra: Any) -> None:
        self.index, self.number = index, 0
        self.join(name, **extra)

    def join(self, name: str, **extra: Any) -> None:
        body = {"name": name, "caps": self.caps, **extra}
        status, text = community.current().join_poll(person_key(self.index), body)
        assert status == 200, text
        data = json.loads(text)["data"]
        self.session, self.since = data["session"], data["v"]
        self.by, self.peer = str(data["me"]["by"]), str(data["me"]["peer"])

    def answer(self, out: object = None) -> dict[str, Any]:
        body: dict[str, Any] = {"session": self.session, "since": self.since}
        if out is not None:
            body["out"] = out
        status, text = community.current().sync(None, body)
        assert status == 200, text
        data = dict(json.loads(text)["data"])
        self.since = data["v"]
        return data

    def letter(self, k: str, to: str | None = None, **b: Any) -> dict[str, Any]:
        self.number += 1
        target = {} if to is None else {"to": to}
        return {"t": "x", "i": self.number, "k": k, **target, "b": b}

    def say(self, *letters: dict[str, Any]) -> list[dict[str, Any]]:
        return list(self.answer(list(letters)).get("in", []))

    def dm(self, to: str, text: str = "안녕") -> str:
        """1:1 하나 — 받음 확인이 ok 면 `ok`, 아니면 까닭 코드."""
        return code_of(self.say(self.letter("dm", to, m=text)))

    def heard(self) -> list[tuple[str, str]]:
        """받은 1:1 — (보낸 이 이름, 글)."""
        got = self.answer().get("in", [])
        return [(item["from"]["name"], item["m"]) for item in got if item["k"] == "dm"]

    def leave(self) -> None:
        community.current().leave(None, {"session": self.session})
