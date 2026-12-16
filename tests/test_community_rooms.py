# Purpose: 커뮤니티 놀이 방 — 청하기 · 판 · 끊김 · 다시 하기 · 보상 번호 · 숨긴 값 · 한도 · 끄개.

"""놀이 방(`api/community_rooms.py`) 시험 — 허브 메서드와 웹소켓 경로를 손 시계 · 손 틱으로 부른다.

- 한 판 끝까지: 폴링 둘끼리, 웹소켓과 폴링이 섞여서(놀이 넷 모두).
- 숨긴 값: 같은 장면을 숨긴 값만 바꿔 두 번 돌려 두 사람이 받은 글 · 셈 · 로그 전부가 바이트까지
  같은지로 본다(값이 새면 글이 갈린다).
- 막힘과 받지 않음: 청한 사람이 받는 글이 같고, 그 뒤 사정(자리 비움 · 두는 중)도 새지 않는다.
- 시간: 훑기(폴링 · 틱)가 먼저 본 때와 처리기가 먼저 본 때가 같은 답인지 함께 본다.
- 이웃: 놀이를 모르는 화면(이름표 없음 · `delta` · `dm`)이 받는 글은 이웃이 놀아도 그대로다.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from itertools import count
from typing import Any, ClassVar

import pytest
from community_support import (
    SAME_ORIGIN,
    Clock,
    FixedIds,
    Guest,
    Poller,
    code_of,
    device,
    join_say,
    run,
    settle,
)
from starlette.applications import Starlette

from capa_simulation.api import community, community_rooms
from capa_simulation.api import community_games as games
from capa_simulation.api.app import ApiHeaders
from capa_simulation.api.community_relay import PLAY

R = community_rooms
CAPS = ["delta", "dm", "play"]
NEVER = 10_000.0


def _fix(hub: community.Hub) -> None:
    """난수는 늘 0(자리 0 이 먼저), 번호는 차례대로."""
    numbers = count(1)
    hub.rooms.below = lambda limit: 0
    hub.rooms.mint = lambda: f"id{next(numbers):03d}"


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[Clock]:
    monkeypatch.delenv(community.COMMUNITY_SWITCH_ENV, raising=False)
    ticking = Clock()
    _fix(community.reset(clock=ticking, autotick=False))
    yield ticking
    community.reset()


class _Inbox:
    """받은 `in` 을 모두 쌓는다 — 마지막 청하기 · 판 · 끝난 청하기를 읽는다."""

    def __init__(self) -> None:
        self.log: list[dict[str, Any]] = []

    def last(self, k: str) -> dict[str, Any]:
        found = [item for item in self.log if item["k"] == k]
        assert found, f"{k} 가 없다: {self.log}"
        return found[-1]

    @property
    def sheet(self) -> dict[str, Any]:
        return self.last("room")

    @property
    def ends(self) -> list[tuple[str, str]]:
        """끝난 청하기 — (번호, 까닭)."""
        return [(item["ask"], item["why"]) for item in self.log if item["k"] == "ask_end"]


class Player(Poller):
    """놀이 이름표까지 낸 폴링 손님."""

    caps: ClassVar[list[str]] = CAPS

    def __init__(self, index: int, name: str, **extra: Any) -> None:
        self.box = _Inbox()
        super().__init__(index, name, **extra)

    def answer(self, out: object = None) -> dict[str, Any]:
        data = super().answer(out)
        self.box.log.extend(data.get("in", []))
        return data

    def see(self) -> Player:
        self.answer()
        return self

    def do(self, k: str, to: str | None = None, **b: Any) -> str:
        return code_of(self.say(self.letter(k, to, **b)))

    @property
    def sheet(self) -> dict[str, Any]:
        return self.box.sheet

    def mv(self, **body: Any) -> str:
        return self.do("mv", tb=self.sheet["tb"], n=self.sheet["n"], **body)

    def patch(self, **fields: Any) -> None:
        body = {"session": self.session, "since": self.since, "patch": fields}
        assert community.current().sync(None, body)[0] == 200


class Socket:
    """놀이 이름표까지 낸 웹소켓 손님 — 보낸 뒤 틱 한 번까지."""

    def __init__(self, index: int, name: str) -> None:
        app = Starlette(routes=community.routes(ApiHeaders))
        self.guest = Guest(app, community.SOCKET_PATH, SAME_ORIGIN)
        self.index, self.name, self.number, self.read = index, name, 0, 0
        self.box = _Inbox()

    async def come(self, **extra: Any) -> Socket:
        await self.guest.connect()
        await self.guest.say({**join_say(self.name, self.index), "caps": CAPS, **extra})
        self.by = str(self.guest.last("welcome")["me"]["by"])
        return await self.see()

    async def see(self) -> Socket:
        community.current().tick()
        await settle()
        frames = self.guest.says("peers")
        for frame in frames[self.read :]:
            self.box.log.extend(frame.get("in", []))
        self.read = len(frames)
        return self

    async def send(self, k: str, to: str | None = None, **b: Any) -> None:
        self.number += 1
        target = {} if to is None else {"to": to}
        await self.guest.say({"t": "x", "i": self.number, "k": k, **target, "b": b})

    async def do(self, k: str, to: str | None = None, **b: Any) -> str:
        await self.send(k, to, **b)
        await self.see()
        ack = self.box.last("ack")
        assert ack["i"] == self.number
        return "ok" if ack["ok"] else str(ack["code"])

    @property
    def sheet(self) -> dict[str, Any]:
        return self.box.sheet


def _pass(clock: Clock, seconds: float, *players: Poller) -> None:
    """시간을 보낸다 — 폴링이 끊기지 않게 사이마다 묻는다."""
    while seconds > 0:
        step = min(seconds, 5.0)
        clock.advance(step)
        seconds -= step
        for player in players:
            player.answer()


def _seat(a: Player, b: Player, g: str) -> str:
    """`a` 가 청하고 `b` 가 받아 앉는다 — 판 번호."""
    assert a.do("inv", b.by, g=g) == "ok"
    assert b.see().do("ans", ask=b.box.last("asked")["ask"], yes=True) == "ok"
    a.see()
    assert a.sheet["tb"] == b.sheet["tb"] and (a.sheet["me"], b.sheet["me"]) == (0, 1)
    return str(a.sheet["tb"])


_WINNER_STONES = [(0, 0), (1, 0), (2, 0), (3, 0), (7, 7), (4, 0)]


def _choose(sheet: dict[str, Any], win: int) -> dict[str, Any]:
    """그 자리가 낼 수 — 자리 `win` 이 끝까지 가서 이기게."""
    me, st = sheet["me"], sheet["st"]
    wins = me == win
    if sheet["g"] == "om":
        mine = st["bd"].count("1" if me == st["bk"] else "2")
        x, y = _WINNER_STONES[mine] if wins else (2 * mine, 2 * mine + 2)
        return {"x": x, "y": y}
    if sheet["g"] == "rp":
        return {"h": 1 if wins else 0}
    if sheet["g"] == "ho":
        return {"p": int(wins)} if st["did"] else {"c": 1}
    return {"a": 45, "f": 90} if wins else {"a": 10, "f": 0}


def _play_out(clock: Clock, a: Player, b: Player, win: int = 0) -> None:
    """앉은 판을 끝까지 둔다(자리 `win` 이 이김)."""
    for _ in range(40):
        for player in (a, b):
            clock.advance(0.4)
            player.see()
            if player.sheet["turn"]:
                assert player.mv(**_choose(player.sheet, win)) == "ok"
        if a.see().sheet["done"] is not None:
            b.see()
            return
    raise AssertionError("판이 끝나지 않는다")


def _hub() -> community.Hub:
    return community.current()


def _live() -> int:
    return int(_hub().snapshot()["rooms"])


# --------------------------------------------------------------------------- 한 판 끝까지
@pytest.mark.parametrize("win", [0, 1])
@pytest.mark.parametrize("g", games.GAMES)
def test_two_polls_play_a_whole_game(clock: Clock, g: str, win: int) -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    assert a.do("inv", b.by, g=g) == "ok"
    asked = {"k": "asked", "ask": "id001", "g": g, "ms": 15000}
    assert a.box.last("asked") == {**asked, "to": {"by": b.by, "name": "고구마"}}
    assert b.see().box.last("asked") == {**asked, "from": {"by": a.by, "name": "감자"}}
    assert _hub().snapshot()["asks"] == 1
    assert b.do("ans", ask="id001", yes=True) == "ok"
    a.see()
    for player in (a, b):
        assert player.box.ends == [("id001", "yes")]
    first = a.sheet
    names = [{"by": a.by, "name": "감자"}, {"by": b.by, "name": "고구마"}]
    assert first["seats"] == b.sheet["seats"] == names
    shown = games.SHOWN_SECONDS[g] * 1000
    assert (first["g"], first["ms"], first["away"], first["again"]) == (g, shown, None, None)
    assert "rw" not in first and first["done"] is None
    assert _live() == 1 and _hub().snapshot()["asks"] == 0

    _play_out(clock, a, b, win)
    winner, loser = (a, b) if win == 0 else (b, a)
    for player in (a, b):
        assert player.sheet["done"] == {"win": win, "why": "end"}
        assert player.sheet["again"]["did"] == [False, False]
        assert 19000 <= player.sheet["again"]["ms"] <= 20000
        numbers = [item["n"] for item in player.box.log if item["k"] == "room"]
        assert numbers == sorted(set(numbers)), "판 번호는 늘기만 하고 같은 장이 두 번 오지 않는다"
    assert winner.sheet["rw"] == "id003"
    assert not any("rw" in item for item in loser.box.log), "보상 번호는 이긴 사람 사본에만"
    assert _live() == 0
    assert "in" not in c.answer() and c.box.log == [], "남에게는 글 하나도 가지 않는다"


@pytest.mark.parametrize("g", games.GAMES)
def test_a_socket_and_a_poll_play_a_whole_game(clock: Clock, g: str) -> None:
    p = Player(2, "고구마")

    async def scene() -> None:
        w, other = await Socket(1, "감자").come(), await Socket(3, "옥수수").come()
        assert await w.do("inv", p.by, g=g) == "ok"
        assert p.see().do("ans", ask=p.box.last("asked")["ask"], yes=True) == "ok"
        await w.see()
        assert w.box.ends == p.box.ends == [(w.box.last("asked")["ask"], "yes")]
        for _ in range(40):
            clock.advance(0.4)
            await w.see()
            if w.sheet["turn"]:
                body = _choose(w.sheet, 0)
                assert await w.do("mv", tb=w.sheet["tb"], n=w.sheet["n"], **body) == "ok"
            if p.see().sheet["turn"]:
                assert p.mv(**_choose(p.sheet, 0)) == "ok"
            if p.see().sheet["done"] is not None:
                break
        await w.see()
        assert w.sheet["done"] == p.sheet["done"] == {"win": 0, "why": "end"}
        assert w.sheet["rw"] and "rw" not in p.sheet
        assert {**w.sheet, "me": 1, "turn": False, "rw": 0} == {**p.sheet, "rw": 0}, "같은 판"
        assert other.box.log == []
        for guest in (w, other):
            await guest.guest.stop()

    run(scene)


def test_a_sheet_stays_small(clock: Clock) -> None:
    a, b = Player(1, "가나다라마바사아자차카타"), Player(2, "타카차자아사바마라다나가")
    _seat(a, b, "om")
    _play_out(clock, a, b)
    assert len(json.dumps(a.sheet, ensure_ascii=False, separators=(",", ":")).encode()) <= 700
    assert list(a.sheet) == [
        *("k", "tb", "seats", "g", "n", "me", "turn", "ms", "st", "done", "away", "again", "rw")
    ]


def test_only_the_last_sheet_waits_in_the_box(clock: Clock) -> None:
    """판이 여러 번 바뀌어도 못 가져간 장은 하나뿐이고 그 사이 온 1:1 은 밀려나지 않는다."""
    a, b = Player(1, "감자"), Player(2, "고구마")
    tb = _seat(a, b, "rp")
    assert a.dm(b.by, "기다려요") == "ok"
    b.box.log.clear()
    for _ in range(40):
        clock.advance(0.3)
        a.join("감자")
    assert [item["k"] for item in b.see().box.log] == ["dm", "room"]
    assert (b.sheet["tb"], b.sheet["n"]) == (tb, a.see().sheet["n"])


# --------------------------------------------------------------------------- 숨긴 값
def _secret_view(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, g: str, secret: int
) -> str:
    """숨긴 값 하나만 다른 같은 장면 — 두 사람(웹소켓 A · 폴링 B)이 펼치기 전까지 받은 글 · 셈 ·
    로그 · 쥔 것의 글 모두. `sh` 의 숨긴 값은 아직 오지 않은 차례의 바람이다."""
    caplog.clear()
    monkeypatch.setattr(community, "secrets", FixedIds())
    clock = Clock()
    hub = community.reset(clock=clock, autotick=False)
    _fix(hub)
    if g == "sh":
        draws = iter([0, 30, secret, secret])
        hub.rooms.below = lambda limit: next(draws)
    polled: list[str] = []

    def see(b: Player, out: object = None) -> None:
        polled.append(json.dumps(b.answer(out), ensure_ascii=False))

    async def scene() -> str:
        a, b = await Socket(1, "감자").come(), Player(2, "고구마")
        assert await a.do("inv", b.by, g=g) == "ok"
        see(b)
        see(b, [b.letter("ans", ask=b.box.last("asked")["ask"], yes=True)])
        await a.see()
        body: dict[str, Any] = {"rp": {"h": secret}, "ho": {"c": secret}, "sh": {"a": 45, "f": 50}}[
            g
        ]
        place = {"tb": a.sheet["tb"], "n": a.sheet["n"]}
        assert await a.do("mv", **place, **body) == "ok"
        assert await a.do("mv", **place, **body) in ("turn", "late"), "두 번 내도"
        see(b)
        # 넘어진 수 · 끊김 · 다시 앉음 · 다시 봄도 지난다.
        broken = {"tb": b.sheet["tb"], "n": b.sheet["n"], "h": 9, "p": 9, "a": 9, "f": 9}
        see(b, [b.letter("mv", **broken)])
        clock.advance(1)
        b.join("고구마")
        see(b, [b.letter("look")])
        assert await a.do("look") == "ok"
        assert a.sheet["st"]["shown"] is None or g == "sh"
        room = next(iter(hub.rooms._rooms.values()))
        kept = [room, room.game, hub.rooms.player(room.seats[0]), room.seats[0].session]
        held = re.sub(r" at 0x[0-9a-fA-F]+", "", repr(kept))
        texts = a.guest.texts()
        await a.guest.stop()
        return "\n".join([*texts, *polled, json.dumps(hub.snapshot()), held, caplog.text])

    return run(scene)


@pytest.mark.parametrize(("g", "one", "other"), [("rp", 0, 2), ("ho", 3, 8), ("sh", 11, 52)])
def test_nothing_before_the_reveal_depends_on_the_hidden_value(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    g: str,
    one: int,
    other: int,
) -> None:
    caplog.set_level(logging.DEBUG)
    first = _secret_view(monkeypatch, caplog, g, one)
    assert first == _secret_view(monkeypatch, caplog, g, other)
    assert '"k": "room"' in first or '"k":"room"' in first


def test_a_failing_move_leaves_no_move_or_name_in_the_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "ho")

    def broken(game: object, seat: int, n: object, body: object, now: float) -> games.Moved:
        raise RuntimeError(f"{body} {a.by} 감자")

    with monkeypatch.context() as patched:
        patched.setattr(games, "move", broken)
        assert a.mv(c=7654321) == "bad"
    assert a.mv(c=7) == "ok", "그 말만 넘어진다"
    assert "RuntimeError" in caplog.text
    for secret in ("7654321", "감자", "고구마", a.by, b.by, device(1)):
        assert secret not in caplog.text, secret


# --------------------------------------------------------------------------- 청하기의 까닭
def test_invite_shapes_and_people_it_cannot_reach(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    odd: list[dict[str, Any]] = [{}, {"g": "zz"}, {"g": 3}, {"g": ["om"]}]
    for body in odd:
        assert a.do("inv", b.by, **body) == "bad", body
    assert a.do("inv", None, g="om") == "bad"
    odd = [{}, {"ask": 1, "yes": True}, {"ask": "id001"}, {"ask": "id001", "yes": 1}]
    for body in odd:
        assert a.do("ans", **body) == "bad", body
    assert a.do("cxl") == "bad"
    assert a.do("mv", tb=3, n=1) == "bad"
    clock.advance(10)
    for k in ("mv", "re", "bye"):
        assert a.do(k, tb="id001", n=1) == "late", "앉은 판이 없다"
    assert a.do("inv", "없는사람", g="om") == "gone"
    assert a.do("inv", a.by, g="om") == "gone"
    old = Poller(3, "옥수수")
    assert old.say(old.letter("inv", b.by, g="om")) == [], "놀이를 내지 않은 화면의 말은 버린다"
    assert a.do("inv", old.by, g="om") == "old"
    assert "in" not in old.answer() and b.see().box.log == []


def test_someone_away_from_the_keyboard_answers_away() -> None:
    bare = Poller(8, "당근", caps=None)
    for index, value in enumerate((1, 0, True, "1", 1.0, None), start=1):
        _fix(_hub())
        a, b = Player(10 + index, f"청한{index}"), Player(20 + index, f"받는{index}")
        b.patch(aw=value)
        assert a.do("inv", b.by, g="om") == ("away" if index == 1 else "ok"), value
        assert len(b.see().box.log) == (0 if index == 1 else 1)
        if index == 1:
            b.patch(aw=None)
            assert a.do("inv", b.by, g="om") == "ok", "돌아오면 받는다"
    assert "aw" not in json.dumps(bare.answer()), "이름표 없는 손님에게는 자리 비움 칸이 없다"
    labeled = Poller(9, "양파")
    b = Player(30, "받는이")
    b.patch(aw=1)
    assert labeled.answer()["joined"][-1]["presence"] == {"aw": 1}


def test_busy_people_and_the_three_invites_someone_can_hold(clock: Clock) -> None:
    a, b, c, d, e = (Player(index, f"이웃{index}") for index in range(1, 6))
    assert a.do("inv", b.by, g="om") == "ok"
    assert a.do("inv", c.by, g="om") == "busy", "보낸 청하기는 하나"
    assert c.do("inv", b.by, g="rp") == "ok" and d.do("inv", b.by, g="ho") == "ok"
    assert e.do("inv", b.by, g="sh") == "busy", "받은 청하기는 셋까지"
    asks = {item["from"]["by"]: item["ask"] for item in b.see().box.log}
    assert b.do("ans", ask=asks[c.by], yes=True) == "ok"
    for player, why in ((a, "busy"), (c, "yes"), (d, "busy")):
        assert player.see().box.ends == [(asks[player.by], why)]
    assert sorted(b.box.ends) == sorted(
        [(asks[a.by], "busy"), (asks[c.by], "yes"), (asks[d.by], "busy")]
    )
    clock.advance(1)
    assert b.do("ans", ask=asks[a.by], yes=True) == "late", "판이 섰으면 나머지는 끝났다"
    assert e.do("inv", b.by, g="om") == "busy", "두는 중인 사람"
    assert b.do("inv", e.by, g="om") == "busy", "내가 두는 중"
    assert _live() == 1 and _hub().snapshot()["asks"] == 0


def test_a_refusal_cools_down_for_a_minute_for_that_person_only(clock: Clock) -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    assert a.do("inv", b.by, g="om") == "ok"
    assert b.see().do("ans", ask=b.box.last("asked")["ask"], yes=False) == "ok"
    assert a.see().box.ends == b.box.ends == [(a.box.last("asked")["ask"], "no")]
    assert a.do("inv", b.by, g="rp") == "rate"
    a.join("감자둘")
    assert a.do("inv", c.by, g="om") == "ok", "다른 사람에게는 청한다"
    assert a.do("cxl", ask=a.box.last("asked")["ask"]) == "ok"
    assert b.do("inv", a.by, g="om") == "ok", "거절한 쪽은 청할 수 있다"
    assert b.do("cxl", ask=b.box.last("asked")["ask"]) == "ok"
    _pass(clock, R.COOL_SECONDS - 1, a, b, c)
    assert a.do("inv", b.by, g="om") == "rate"
    _pass(clock, 1, a, b, c)
    assert a.do("inv", b.by, g="om") == "ok"


def test_the_invite_bucket_survives_coming_back(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    for _ in range(R.ASK_BURST):
        assert a.do("inv", b.by, g="om") == "ok"
        assert a.do("cxl", ask=a.box.last("asked")["ask"]) == "ok"
    assert a.do("inv", b.by, g="om") == "rate"
    a.leave()
    a.join("감자")
    assert a.do("inv", b.by, g="om") == "rate"
    _pass(clock, R.ASK_REFILL_SECONDS, a, b)
    assert a.do("inv", b.by, g="om") == "ok"
    assert [why for _, why in b.see().box.ends] == ["cxl"] * R.ASK_BURST


def _refused_view(monkeypatch: pytest.MonkeyPatch, how: str, state: str) -> list[str]:
    """청한 A 가 받는 글 전부 — B 가 막았나(`blk`) 받지 않나(`set`)만 다르다. `state` 는 B 의
    사정."""
    monkeypatch.setattr(community, "secrets", FixedIds())
    clock = Clock()
    _fix(community.reset(clock=clock, autotick=False))
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    if state == "playing":
        _seat(b, c, "om")
    if state == "away":
        b.patch(aw=1)
    for _ in range(2):
        letter = b.letter("blk", a.by, on=True) if how == "blk" else b.letter("set", play=True)
        assert code_of(b.say(letter)) == "ok"
    seen = []
    for _ in range(5):
        clock.advance(4)
        for player in (b, c):
            player.see()
        seen.append(json.dumps(a.say(a.letter("inv", b.by, g="om"))))
    assert not any(item["k"] == "asked" and "감자" in str(item) for item in b.see().box.log)
    return seen


@pytest.mark.parametrize("state", ["here", "away", "playing"])
def test_blocked_and_not_receiving_look_the_same_whatever_they_do(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    blocked = _refused_view(monkeypatch, "blk", state)
    assert blocked == _refused_view(monkeypatch, "set", state)
    assert blocked == _refused_view(monkeypatch, "blk", "here"), "그 뒤 사정도 새지 않는다"
    text = "".join(blocked)
    assert '"closed"' in text and '"rate"' in text


def test_not_receiving_only_stops_invites_coming_in() -> None:
    a, b = Player(1, "감자", off={"play": True}), Player(2, "고구마")
    assert b.do("inv", a.by, g="om") == "closed"
    assert b.dm(a.by) == "ok", "1:1 은 그대로"
    _seat(a, b, "om")


def test_blocking_someone_after_asking_them_never_opens_a_table() -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    assert a.do("inv", b.by, g="om") == "ok"
    assert a.do("blk", b.by, on=True) == "ok"
    assert b.see().do("ans", ask=b.box.last("asked")["ask"], yes=True) == "late"
    assert a.see().box.ends == b.box.ends == [(a.box.last("asked")["ask"], "cxl")]
    assert _live() == 0


def test_blocking_drops_an_invite_not_yet_handed_over(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    assert a.do("inv", b.by, g="om") == "ok"
    b.say(b.letter("blk", a.by, on=True))
    assert not [item for item in b.box.log if item["k"] == "asked"]
    _pass(clock, R.ASK_SECONDS + games.GRACE_SECONDS, a, b)
    assert a.box.ends == [(a.box.last("asked")["ask"], "late")], "청한 쪽에는 답 없음과 같다"


# --------------------------------------------------------------------------- 청하기의 때
def test_an_invite_lasts_fifteen_seconds_and_the_grace(clock: Clock) -> None:
    life = R.ASK_SECONDS + games.GRACE_SECONDS
    a, b = Player(1, "감자"), Player(2, "고구마")
    assert a.do("inv", b.by, g="om") == "ok"
    ask = b.see().box.last("asked")["ask"]
    _pass(clock, life - 0.1, a, b)
    assert a.box.ends == []
    clock.advance(0.1)
    assert b.do("ans", ask=ask, yes=True) == "late", "만료와 받기가 같은 때면 만료다"
    assert a.see().box.ends == b.box.ends == [(ask, "late")], "한 번씩"
    assert _live() == 0
    assert a.do("inv", b.by, g="om") == "ok", "답이 없던 것은 식히지 않는다"
    ask = b.see().box.last("asked")["ask"]
    _pass(clock, life - 0.1, a, b)
    assert b.do("ans", ask=ask, yes=True) == "ok"


def test_a_socket_answer_at_the_very_end_gets_the_same_verdict(clock: Clock) -> None:
    """웹소켓 말은 훑기를 거치지 않고 온다 — 처리기가 먼저 봐도 만료는 만료다."""

    async def scene() -> None:
        a, b = await Socket(1, "감자").come(), await Socket(2, "고구마").come()
        assert await a.do("inv", b.by, g="om") == "ok"
        ask = (await b.see()).box.last("asked")["ask"]
        clock.advance(R.ASK_SECONDS + games.GRACE_SECONDS)
        assert await b.do("ans", ask=ask, yes=True) == "late"
        assert (await a.see()).box.ends == b.box.ends == [(ask, "late")]
        assert _live() == 0
        assert await a.do("cxl", ask=ask) == "late"
        for guest in (a, b):
            await guest.guest.stop()

    run(scene)


def test_the_asker_leaving_as_the_answer_comes(clock: Clock) -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    assert a.do("inv", b.by, g="om") == "ok"
    ask = b.see().box.last("asked")["ask"]
    a.leave()
    assert b.do("ans", ask=ask, yes=True) == "late"
    assert b.box.ends == [(ask, "gone")] and _live() == 0
    # 받는 쪽이 떠나도 · 다른 창으로 옮겨도 청하기는 끝난다.
    for step in (b.leave, lambda: b.join("고구마")):
        assert c.do("inv", b.by, g="om") == "ok"
        step()
        assert c.see().box.ends[-1] == (c.box.last("asked")["ask"], "gone")
        b.join("고구마")
        assert "in" not in b.answer()
    assert _hub().snapshot()["asks"] == 0
    assert a.box.ends == []


def test_only_the_person_asked_can_answer_and_only_the_asker_can_cancel() -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    assert a.do("inv", b.by, g="om") == "ok"
    ask = a.box.last("asked")["ask"]
    for player in (a, c):
        assert player.do("ans", ask=ask, yes=True) == "late"
    for player in (b, c):
        assert player.do("cxl", ask=ask) == "late"
    assert _live() == 0 and _hub().snapshot()["asks"] == 1
    assert a.do("cxl", ask=ask) == "ok"
    assert a.do("cxl", ask=ask) == "late"
    assert b.see().do("ans", ask=ask, yes=True) == "late"


def test_two_people_asking_each_other_open_one_table() -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    assert a.do("inv", b.by, g="om") == "ok" and b.do("inv", a.by, g="rp") == "ok"
    to_b = next(i for i in b.see().box.log if i["k"] == "asked" and "from" in i)["ask"]
    to_a = next(i for i in a.see().box.log if i["k"] == "asked" and "from" in i)["ask"]
    assert b.do("ans", ask=to_b, yes=True) == "ok"
    assert a.do("ans", ask=to_a, yes=True) == "late", "둘이 함께 받아도 판은 하나"
    for player in (a, b.see()):
        assert player.box.ends == [(to_b, "yes"), (to_a, "busy")]
        assert player.sheet["g"] == "om"
    assert a.sheet["tb"] == b.sheet["tb"]
    assert _live() == 1 and _hub().snapshot()["asks"] == 0


# --------------------------------------------------------------------------- 두기 · 시간
def test_a_move_is_taken_once_and_only_in_its_turn(clock: Clock) -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    tb = _seat(a, b, "om")
    n = a.sheet["n"]
    assert b.mv(x=0, y=0) == "turn"
    assert c.do("mv", tb=tb, n=n, x=0, y=0) == "late", "남의 판에는 못 둔다"
    assert a.mv(x=15, y=0) == "bad"
    assert a.do("mv", tb=tb, n=n, x=7, y=7) == "ok"
    assert a.do("mv", tb=tb, n=n, x=8, y=8) == "late", "같은 장을 보고 두 번 둔 것"
    assert b.see().sheet["st"]["last"] == [7, 7]
    assert b.mv(x=7, y=7) == "bad"


def test_the_play_bucket_is_six_and_three_a_second(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "om")
    codes = [a.do("look") for _ in range(R.PLAY_BURST + 1)]
    assert codes == ["ok"] * R.PLAY_BURST + ["rate"]
    a.join("감자")
    assert a.do("look") == "rate", "다시 들어와도 통은 이어진다"
    clock.advance(1)
    assert [a.do("look") for _ in range(4)] == ["ok"] * 3 + ["rate"]
    assert b.dm(a.by) == "ok" and a.dm(b.by) == "ok", "1:1 통과 따로다"


def test_missing_turns_loses_without_a_reward(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "rp")
    turn = games.SHOWN_SECONDS["rp"] + games.GRACE_SECONDS
    assert a.mv(h=1) == "ok"
    _pass(clock, turn, a, b)
    assert a.sheet["st"]["wins"] == [1, 0] and a.sheet["done"] is None
    assert a.mv(h=1) == "ok"
    _pass(clock, turn, a, b)
    assert a.sheet["done"] == b.sheet["done"] == {"win": 0, "why": "time"}
    assert "rw" not in a.sheet


@pytest.mark.parametrize("who", ["late", "waiting"])
def test_a_socket_letter_after_the_grace_finds_the_game_over(clock: Clock, who: str) -> None:
    """틱보다 먼저 온 말 — 처리기가 시간을 먼저 매긴다. 늦은 수는 late 이고, 기다리던 쪽이 막
    일어나도 기권이 아니라 상대의 시간 넘김이다."""

    async def scene() -> None:
        a, b = await Socket(1, "감자").come(), await Socket(2, "고구마").come()
        assert await a.do("inv", b.by, g="om") == "ok"
        assert await b.do("ans", ask=(await b.see()).box.last("asked")["ask"], yes=True) == "ok"
        await a.see()
        place = {"tb": a.sheet["tb"], "n": a.sheet["n"]}
        clock.advance(games.SHOWN_SECONDS["om"] + games.GRACE_SECONDS)
        if who == "late":
            assert await a.do("mv", **place, x=1, y=1) == "late"
            await b.see()
        else:
            assert await b.do("bye", tb=place["tb"]) == "ok"
            await a.see()
        assert a.sheet["done"] == b.sheet["done"] == {"win": 1, "why": "time"}
        for guest in (a, b):
            await guest.guest.stop()

    run(scene)


# --------------------------------------------------------------------------- 끊김
def test_a_break_holds_the_clock_and_the_game_goes_on(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    tb = _seat(a, b, "om")
    assert a.mv(x=0, y=0) == "ok"
    _pass(clock, 4, a, b)
    b.leave()
    held = a.see().sheet
    assert (held["away"], held["ms"], held["turn"]) == (30000, 26000, False)
    _pass(clock, 29, a)
    assert a.do("look") == "ok"
    assert (a.sheet["away"], a.sheet["ms"], a.sheet["done"]) == (1000, 26000, None)
    # 아이디를 바꿔 들어와도 같은 사람이면 이어지고, 묻지 않아도 새 세션에 판이 온다.
    b.box.log.clear()
    b.join("토마토")
    assert [item["k"] for item in b.see().box.log] == ["room"]
    assert (b.sheet["tb"], b.sheet["turn"], b.sheet["ms"]) == (tb, True, 26000)
    assert a.see().sheet["away"] is None
    assert a.sheet["seats"][1] == {"by": b.by, "name": "토마토"}
    _play_out(clock, a, b)
    assert a.sheet["done"] == {"win": 0, "why": "end"} and a.sheet["rw"]


def test_thirty_seconds_away_gives_the_game_up(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "om")
    b.leave()
    _pass(clock, R.AWAY_SECONDS, a)
    assert a.sheet["done"] == {"win": 0, "why": "quit"} and "rw" not in a.sheet
    b.join("고구마")
    assert b.see().sheet["done"] == {"win": 0, "why": "quit"}, "곧 돌아오면 끝난 판을 본다"
    assert a.see().sheet["away"] is None


def test_a_poll_that_stops_asking_counts_as_a_break(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "om")
    _pass(clock, community.POLL_EXPIRY_SECONDS + 0.1, a)
    assert a.see().sheet["away"] == 30000
    assert a.sheet["ms"] == 14900


def test_leaving_does_not_bring_an_overdue_turn_back(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "om")
    _pass(clock, games.SHOWN_SECONDS["om"] + games.GRACE_SECONDS - 0.1, a, b)
    clock.advance(0.2)
    a.leave()
    assert b.see().sheet["done"] == {"win": 1, "why": "time"}, "기다림이 아니라 시간 넘김"


def test_the_clock_runs_again_only_when_both_are_back(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "om")
    a.leave()
    clock.advance(10)
    b.leave()
    clock.advance(10)
    a.join("감자")
    assert (a.see().sheet["away"], a.sheet["ms"]) == (20000, 30000)
    _pass(clock, 10, a)
    assert a.do("look") == "ok"
    assert (a.sheet["away"], a.sheet["ms"], a.sheet["done"]) == (10000, 30000, None)
    b.join("고구마")
    assert (a.see().sheet["away"], b.see().sheet["away"]) == (None, None)
    clock.advance(1)
    assert a.do("look") == "ok" and a.sheet["ms"] == 29000


def test_coming_back_on_a_screen_that_cannot_play_is_not_coming_back(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "om")
    b.box.log.clear()
    b.join("고구마", caps=["delta", "dm"])
    assert a.see().sheet["away"] == 30000
    _pass(clock, R.AWAY_SECONDS, a, b)
    assert a.sheet["done"] == {"win": 0, "why": "quit"}
    assert b.see().box.log == [], "그 화면에는 판을 보내지 않는다"


def test_the_thirty_seconds_count_from_the_first_break(clock: Clock) -> None:
    """놀이를 모르는 화면이 들락거려도 기다림이 새로 서지 않는다 — 상대가 끝없이 묶이지 않게."""
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "om")
    b.leave()
    for _ in range(2):
        _pass(clock, 10, a)
        b.join("고구마", caps=["delta", "dm"])
        b.leave()
    assert a.do("look") == "ok" and (a.sheet["away"], a.sheet["done"]) == (10000, None)
    _pass(clock, 10, a)
    assert a.sheet["done"] == {"win": 0, "why": "quit"}


def test_breaks_in_one_game_add_up_to_thirty_seconds(clock: Clock) -> None:
    """잠깐씩 다녀오기를 되풀이해도 차례 시계를 끝없이 멈추지 못한다 — 새 판이면 다시 선다."""
    a, b = Player(1, "감자"), Player(2, "고구마")
    tb = _seat(a, b, "om")
    for spent, left in ((0, 10000), (20, 1000)):
        a.leave()
        _pass(clock, 9 if spent else 20, b)
        assert b.do("look") == "ok" and (b.sheet["away"], b.sheet["done"]) == (left, None)
        a.join("감자")
        assert b.see().sheet["away"] is None
    a.leave()
    assert b.see().sheet["away"] == 1000, "남은 몫만 보여 준다"
    _pass(clock, 1, b)
    assert b.sheet["done"] == {"win": 1, "why": "quit"}
    a.join("감자")
    assert a.see().do("re", tb=tb) == "ok" and b.do("re", tb=tb) == "ok"
    a.leave()
    assert b.see().sheet["away"] == 30000 and b.sheet["done"] is None


@pytest.mark.parametrize("watched", [True, False])
def test_when_both_are_gone_the_one_who_left_first_loses(clock: Clock, watched: bool) -> None:
    """마을에 남이 있어 훑기가 도는가와 상관없이 같은 끝이다."""
    a, b = Player(1, "감자"), Player(2, "고구마")
    others = [Player(3, "옥수수")] if watched else []
    _seat(a, b, "om")
    b.leave()
    _pass(clock, 5, *others)
    a.leave()
    _pass(clock, 31, *others)
    b.join("고구마")
    assert b.see().sheet["done"] == {"win": 0, "why": "quit"}
    assert b.sheet["again"]["ms"] == 14000, "다시 하기는 기다림이 다한 때부터 센다"


@pytest.mark.parametrize("wired", [False, True])
@pytest.mark.parametrize("back", [1, 2])
@pytest.mark.parametrize("seconds", [70, 6 * 3600])
def test_an_empty_village_does_not_keep_an_old_table(
    clock: Clock, seconds: int, back: int, wired: bool
) -> None:
    """둘 다 나가 훑기가 멎어도 판은 제때 끝난 것이다 — 한참 뒤 혼자 온 사람에게 판 장이 없다."""
    names = {1: "감자", 2: "고구마"}
    a, b = (Player(index, name) for index, name in names.items())
    _seat(a, b, "om")
    a.leave()
    clock.advance(3)
    b.leave()
    clock.advance(seconds)

    async def come() -> _Inbox:
        if wired:
            return (await Socket(back, names[back]).come()).box
        return Player(back, names[back]).see().box

    assert [item for item in run(come).log if item["k"] == "room"] == []
    assert not _hub().rooms._rooms


def test_a_finished_table_waits_for_the_one_who_is_away(clock: Clock) -> None:
    """끊긴 사이 이긴 사람이 기다림 안에 돌아오면 끝난 판과 보상 번호를 받는다."""
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "rp")
    for last in (False, True):
        a.see(), b.see()
        clock.advance(1)
        assert a.mv(h=1) == "ok"
        if last:
            a.leave()
            clock.advance(1)
        assert b.see().mv(h=0) == "ok"
    _pass(clock, R.AWAY_SECONDS - 1.1, b)
    a.join("감자")
    assert a.see().sheet["done"] == {"win": 0, "why": "end"} and a.sheet["rw"]
    _pass(clock, 1, a, b)
    assert not _hub().rooms._rooms, "돌아온 뒤에는 때가 지난 판을 걷는다"


def test_a_second_window_takes_the_seat_over(clock: Clock) -> None:
    """같은 사람이 창을 둘 — 자리는 하나고 새 창의 것이다. 앞 창은 두지 못한다."""
    p = Player(2, "고구마")

    async def scene() -> None:
        first = await Socket(1, "감자").come()
        assert await first.do("inv", p.by, g="om") == "ok"
        assert p.see().do("ans", ask=p.box.last("asked")["ask"], yes=True) == "ok"
        await first.see()
        tb, n = first.sheet["tb"], first.sheet["n"]
        second = await Socket(1, "감자").come()
        assert first.guest.closed == community.CLOSE_MOVED
        assert (second.by, second.sheet["tb"], second.sheet["me"]) == (first.by, tb, 0)
        assert p.see().sheet["away"] is None and p.sheet["done"] is None
        await first.send("mv", tb=tb, n=n, x=1, y=1)
        await first.send("bye", tb=tb)
        await first.guest.stop()
        assert "1" not in p.see().sheet["st"]["bd"] and p.sheet["away"] is None, "앞 창의 말 · 끊김"
        assert await second.do("mv", tb=tb, n=second.sheet["n"], x=3, y=3) == "ok"
        assert p.see().sheet["st"]["last"] == [3, 3]
        # 폴링으로 옮겨도 자리는 이어진다.
        third = Player(1, "감자")
        assert third.see().sheet["tb"] == tb and p.see().mv(x=5, y=5) == "ok"
        assert third.see().mv(x=4, y=4) == "ok"
        await second.guest.stop()
        assert p.see().sheet["away"] is None and _live() == 1

    run(scene)


# --------------------------------------------------------------------------- 다시 하기 · 일어나기
def test_both_pressing_again_opens_the_same_game_the_other_way_round(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    tb = _seat(a, b, "om")
    assert a.do("re", tb=tb) == "turn", "두는 중"
    _play_out(clock, a, b)
    n, paid = a.sheet["n"], a.sheet["rw"]
    assert a.do("re", tb=tb) == "ok"
    assert b.see().sheet["again"]["did"] == [True, False]
    assert a.sheet["rw"] == paid, "끝난 뒤의 모든 장에 같은 번호"
    assert a.do("re", tb=tb) == "ok" and b.see().sheet["done"] is not None, "혼자 두 번은 한 번"
    clock.advance(2)
    assert b.do("re", tb=tb) == "ok"
    for player in (a.see(), b):
        sheet = player.sheet
        assert (sheet["tb"], sheet["done"], sheet["again"]) == (tb, None, None)
        assert "rw" not in sheet and sheet["n"] > n
        assert sheet["st"]["bk"] == 1 and "1" not in sheet["st"]["bd"]
    assert (a.sheet["turn"], b.sheet["turn"]) == (False, True), "먼저 하는 쪽이 바뀐다"
    assert _live() == 1


def test_again_closes_after_twenty_seconds_and_the_table_goes_at_twenty_five(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    tb = _seat(a, b, "rp")
    _play_out(clock, a, b)
    over = _hub().rooms._rooms[tb].ended
    assert over is not None
    assert a.do("re", tb=tb) == "ok"
    closes = over + R.AGAIN_SECONDS + games.GRACE_SECONDS
    _pass(clock, closes - 0.1 - clock(), a, b)
    assert a.do("look") == "ok" and a.sheet["again"] == {"ms": 0, "did": [True, False]}
    clock.advance(0.1)
    assert b.do("re", tb=tb) == "late"
    _pass(clock, over + R.KEEP_SECONDS - 0.1 - clock(), a, b)
    assert a.do("look") == "ok" and a.sheet["tb"] == tb
    clock.advance(0.1)
    assert a.do("look") == "ok" and a.sheet == {"k": "room", "tb": None}
    assert not _hub().rooms._rooms
    assert a.do("re", tb=tb) == "late"


def test_leaving_takes_the_press_back(clock: Clock) -> None:
    a, b = Player(1, "감자"), Player(2, "고구마")
    tb = _seat(a, b, "rp")
    _play_out(clock, a, b)
    paid = a.sheet["rw"]
    assert a.do("re", tb=tb) == "ok"
    a.leave()
    assert b.see().sheet["again"]["did"] == [False, False]
    assert b.sheet["away"] == b.sheet["again"]["ms"]
    assert b.do("re", tb=tb) == "ok" and b.sheet["done"] is not None, "없는 사람과는 서지 않는다"
    a.join("감자")
    assert a.see().sheet["rw"] == paid, "끊겼다 와도 보상 번호는 그대로"
    assert b.see().sheet["away"] is None
    assert a.do("re", tb=tb) == "ok" and a.sheet["done"] is None


@pytest.mark.parametrize("pressed", [False, True])
@pytest.mark.parametrize("presser", ["blocked", "blocker"])
def test_blocking_closes_again_as_if_they_got_up(clock: Clock, presser: str, pressed: bool) -> None:
    """끝난 판에서 막으면 다시 하기가 서지 않는다 — 막힌 쪽에는 상대가 일어난 것과 같고, 막은
    쪽에는 아무것도 가지 않는다."""
    v, x = Player(1, "감자"), Player(2, "고구마")
    tb = _seat(v, x, "rp")
    _play_out(clock, v, x)
    if pressed:
        assert v.do("re", tb=tb) == "ok"
    assert v.do("blk", x.by, on=True) == "ok"
    x.see()
    clock.advance(1)
    v.box.log.clear()
    assert (x if presser == "blocked" else v).do("re", tb=tb) == "late"
    assert x.see().sheet["again"] is None and x.sheet["done"] is not None
    assert [item["k"] for item in v.see().box.log if item["k"] != "ack"] == []
    assert x.do("re", tb=tb) == "late" and _live() == 0


def test_getting_up_gives_the_game_and_frees_both(clock: Clock) -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    tb = _seat(a, b, "om")
    assert a.mv(x=0, y=0) == "ok" and b.see().mv(x=1, y=1) == "ok"
    # a 는 b 의 수가 든 장을 아직 받지 않았다 — 일어난 뒤에 그 장이 닿으면 판이 다시 열려 보인다.
    got = a.say(a.letter("bye", tb=tb))
    assert [item["k"] for item in got] == ["ack"]
    assert b.see().sheet["done"] == {"win": 1, "why": "quit"}
    assert b.sheet["again"] is None and "rw" not in b.sheet, "떠난 사람과는 다시 하지 못한다"
    assert b.do("re", tb=tb) == "late" and a.do("re", tb=tb) == "late"
    assert a.do("look") == "ok" and a.sheet == {"k": "room", "tb": None}
    clock.advance(1)
    assert b.do("bye", tb=tb) == "ok" and not _hub().rooms._rooms, "둘 다 일어나면 바로 걷힌다"
    _seat(c, a, "rp")


def test_a_finished_table_does_not_keep_anyone_busy(clock: Clock) -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    old = _seat(a, b, "rp")
    _play_out(clock, a, b)
    assert a.do("re", tb=old) == "ok"
    clock.advance(1)
    _seat(c, a, "om")
    assert b.see().sheet["tb"] == old and b.sheet["again"] is None, "상대가 다른 판으로 갔다"
    assert b.sheet["away"] is None
    assert b.do("inv", a.by, g="om") == "busy"
    assert b.do("inv", c.by, g="om") == "busy"


def test_pressing_again_ends_the_invites_both_hold(clock: Clock) -> None:
    a, b, c, d = (Player(index, f"이웃{index}") for index in range(1, 5))
    tb = _seat(a, b, "rp")
    _play_out(clock, a, b)
    assert c.do("inv", a.by, g="om") == "ok" and b.do("inv", d.by, g="om") == "ok"
    assert a.do("re", tb=tb) == "ok" and b.do("re", tb=tb) == "ok"
    assert c.see().box.ends[-1][1] == "busy" and d.see().box.ends[-1][1] == "busy"
    assert _hub().snapshot()["asks"] == 0 and _live() == 1


# --------------------------------------------------------------------------- 보상 번호
def test_rewards_stop_at_two_a_rival_and_six_a_day(clock: Clock) -> None:
    a = Player(1, "감자")
    rivals = [Player(index, f"이웃{index}") for index in range(2, 6)]
    got: list[str | None] = []
    times: list[float] = []

    def beat(rival: Player) -> None:
        _pass(clock, 21, a, *rivals)
        _seat(a, rival, "rp")
        _play_out(clock, a, rival)
        times.append(clock())
        got.append(a.sheet.get("rw"))
        assert a.do("bye", tb=a.sheet["tb"]) == "ok"

    for rival in rivals:
        for _ in range(3 if rival is rivals[0] else 2):
            beat(rival)
    assert [number is not None for number in got] == [True, True, False, *[True] * 4, False, False]
    paid = [number for number in got if number is not None]
    assert len(set(paid)) == 6, "번호는 다 다르다"
    # 하루는 달력이 아니라 지난 24시간을 굴려 센다 — 첫 이김이 빠지면 한 자리가 난다.
    everyone = [a, *rivals]
    clock.advance(times[0] + R.DAY_SECONDS - clock() - 30)
    for player in everyone:
        player.join(f"다시{player.index}")
    beat(rivals[3])
    assert clock() < times[0] + R.DAY_SECONDS and got[-1] is None
    _pass(clock, times[0] + R.DAY_SECONDS - clock(), *everyone)
    beat(rivals[3])
    beat(rivals[3])
    assert got[-2] is not None
    # 진 쪽이었던 사람은 제 몫이 그대로다.
    _pass(clock, 21, *everyone)
    _seat(a, rivals[0], "rp")
    _play_out(clock, a, rivals[0], win=1)
    assert rivals[0].sheet["rw"] and "rw" not in a.sheet


def test_reward_numbers_are_never_reused_by_a_new_village(clock: Clock) -> None:
    """브라우저가 받은 번호를 기억한다 — 마을이 다시 서도 겹치지 않게 무작위 글이다."""
    seen = set()
    for _ in range(3):
        community.reset(clock=clock, autotick=False)
        a, b = Player(1, "감자"), Player(2, "고구마")
        _seat(a, b, "rp")
        _play_out(clock, a, b, win=0)
        seen |= {a.sheet["rw"], a.sheet["tb"], a.box.last("asked")["ask"]}
    assert len(seen) == 9 and all(isinstance(number, str) for number in seen)


# --------------------------------------------------------------------------- 한도 · 걷기
def test_the_village_holds_so_many_live_tables(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert R.ROOM_LIMIT == 30
    monkeypatch.setattr(R, "ROOM_LIMIT", 2)
    folk = [Player(index, f"이웃{index}") for index in range(1, 9)]
    a, b, c, d, e, f, g, h = folk
    first = _seat(a, b, "rp")
    assert e.do("inv", f.by, g="om") == "ok"
    _seat(c, d, "om")
    assert f.see().do("ans", ask=f.box.last("asked")["ask"], yes=True) == "full"
    assert e.see().box.ends[-1][1] == f.box.ends[-1][1] == "full"
    assert g.do("inv", h.by, g="om") == "full"
    # 끝난 판은 자리를 차지하지 않는다 — 모자라면 오래된 것부터 걷힌다.
    _play_out(clock, a, b)
    for player in folk:
        player.see()
    _seat(e, f, "om")
    assert first not in _hub().rooms._rooms and len(_hub().rooms._rooms) == 2
    assert a.do("look") == "ok" and a.sheet["tb"] is None
    assert a.do("re", tb=first) == "late"


def test_a_full_village_also_stops_playing_again(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(R, "ROOM_LIMIT", 2)
    a, b, c, d = (Player(index, f"이웃{index}") for index in range(1, 5))
    tb = _seat(a, b, "rp")
    _play_out(clock, a, b)
    _seat(c, d, "om")
    monkeypatch.setattr(R, "ROOM_LIMIT", 1)
    assert a.do("re", tb=tb) == "ok" and b.do("re", tb=tb) == "full"
    assert a.see().sheet["again"]["did"] == [True, False]


def test_one_broken_table_is_dropped_and_the_village_stands(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    a, b, c, d = (Player(index, f"이웃{index}") for index in range(1, 5))
    broken, kept = _seat(a, b, "rp"), _seat(c, d, "rp")
    real, fallen = games.expire, _hub().rooms._rooms[broken].game

    def expire(game: games.Game, now: float) -> games.Game:
        if game is fallen:
            raise RuntimeError("이웃1")
        return real(game, now)

    with monkeypatch.context() as patched:
        patched.setattr(games, "expire", expire)
        assert a.answer()["v"] == _hub().v
    assert list(_hub().rooms._rooms) == [kept]
    assert a.do("look") == "ok" and a.sheet["tb"] is None
    assert "RuntimeError" in caplog.text and "이웃1" not in caplog.text


def test_a_person_dropped_from_the_table_of_people_gives_the_game_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(community, "PERSON_LIMIT", 2)
    a, b = Player(1, "감자"), Player(2, "고구마")
    _seat(a, b, "om")
    b.leave()
    Player(3, "옥수수")
    assert a.see().sheet["done"] == {"win": 0, "why": "quit"} and a.sheet["again"] is None


def test_nothing_is_left_when_everyone_goes(clock: Clock) -> None:
    folk = [Player(index, f"이웃{index}") for index in range(1, 5)]
    _seat(folk[0], folk[1], "om")
    assert folk[2].do("inv", folk[3].by, g="om") == "ok"
    for player in folk:
        player.leave()
    hub = _hub()
    for _ in range(3):
        clock.advance(NEVER)
        hub.status()
    assert not hub.rooms._rooms and not hub.rooms._asks
    for person in hub._persons.values():
        assert person.player is not None
        assert (person.player.room, person.player.sent, person.player.got) == (None, None, {})


# --------------------------------------------------------------------------- 끄개 · 이웃 · 셈
def test_the_village_value_clears_tables_and_answers_off(monkeypatch: pytest.MonkeyPatch) -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    tb = _seat(a, b, "om")
    assert c.do("inv", a.by, g="om") == "busy" and c.do("inv", "없음", g="om") == "gone"
    monkeypatch.setenv(community.COMMUNITY_SWITCH_ENV, "village")
    codes = [a.do("mv", tb=tb, n=1, x=1, y=1), a.do("inv", c.by, g="om"), a.do("look")]
    assert codes == ["off"] * 3
    snapshot = _hub().snapshot()
    assert (snapshot["rooms"], snapshot["asks"]) == (0, 0) and not _hub().rooms._rooms
    monkeypatch.delenv(community.COMMUNITY_SWITCH_ENV)
    assert a.do("look") == "ok" and a.sheet["tb"] is None


def test_turning_everything_off_leaves_no_table(monkeypatch: pytest.MonkeyPatch) -> None:
    async def scene() -> None:
        a, b, c = [await Socket(index, f"이웃{index}").come() for index in range(1, 4)]
        assert await a.do("inv", b.by, g="om") == "ok"
        assert await b.do("ans", ask=(await b.see()).box.last("asked")["ask"], yes=True) == "ok"
        assert await c.do("inv", a.by, g="om") == "busy"
        before = len(b.guest.texts())
        await a.see()
        monkeypatch.setenv(community.COMMUNITY_SWITCH_ENV, "off")
        _hub().tick()
        await settle()
        assert not _hub().rooms._rooms and _live() == 0
        assert len(b.guest.texts()) <= before + 1, "닫힐 손님에게 판을 다시 보내지 않는다"
        for guest in (a, b, c):
            assert guest.guest.closed == community.CLOSE_POLICY
            await guest.guest.stop()

    run(scene)


def _bystanders(monkeypatch: pytest.MonkeyPatch, *, play: bool) -> list[str]:
    """놀이를 모르는 손님 셋(이름표 없음 · `delta` · `delta` `dm`, 웹소켓과 폴링)이 받은 글 — 이웃
    둘이 노는지만 다르다."""
    monkeypatch.setattr(community, "secrets", FixedIds())
    clock = Clock()
    _fix(community.reset(clock=clock, autotick=False))
    labels: tuple[list[str] | None, ...] = (None, ["delta"], ["delta", "dm"])
    seen: list[str] = []

    async def scene() -> None:
        polls = [Poller(20 + at, f"옛판{at}", caps=caps) for at, caps in enumerate(labels)]
        sockets: list[Guest] = []
        for index, caps in enumerate(labels, start=10):
            socket = Socket(index, f"옛소켓{index}")
            await socket.guest.connect()
            await socket.guest.say(
                {**join_say(socket.name, index), **({} if caps is None else {"caps": caps})}
            )
            sockets.append(socket.guest)
        a, b = await Socket(1, "감자").come(), Player(2, "고구마")
        clock.advance(1)
        b.patch(x=3, aw=1)
        b.patch(aw=None)
        if play:
            assert await a.do("inv", b.by, g="rp") == "ok"
            assert b.see().do("ans", ask=b.box.last("asked")["ask"], yes=True) == "ok"
            for _ in range(2):
                await a.see()
                place = {"tb": a.sheet["tb"], "n": a.sheet["n"]}
                assert await a.do("mv", **place, h=1) == "ok"
                assert b.see().mv(h=0) == "ok"
            await a.see()
            assert a.sheet["rw"] and a.sheet["done"]
        await a.see()
        seen.extend(json.dumps(poll.answer(), ensure_ascii=False) for poll in polls)
        b.leave()
        await a.see()
        seen.extend(json.dumps(poll.answer(), ensure_ascii=False) for poll in polls)
        for guest in sockets:
            seen.extend(guest.texts())
            await guest.stop()
        await a.guest.stop()

    run(scene)
    return seen


def test_screens_that_cannot_play_get_the_same_bytes_while_others_play(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quiet = _bystanders(monkeypatch, play=False)
    assert quiet == _bystanders(monkeypatch, play=True)
    text = "".join(quiet)
    assert '"in"' not in text and '"room"' not in text


def test_the_counts_are_numbers_only(clock: Clock) -> None:
    a, b, c = Player(1, "감자"), Player(2, "고구마"), Player(3, "옥수수")
    _seat(a, b, "om")
    assert c.do("inv", a.by, g="om") == "busy"
    snapshot = _hub().snapshot()
    assert (snapshot["rooms"], snapshot["asks"]) == (1, 0)
    assert snapshot["labels"] == {"delta": 3, "dm": 3, PLAY: 3}
    assert snapshot["sent"] == {"inv": 1, "ans": 1} and snapshot["refused"]["busy"] == 1
    text = json.dumps(snapshot, ensure_ascii=False)
    for secret in ("감자", "고구마", a.by, b.by, a.sheet["tb"], device(1)):
        assert secret not in text
