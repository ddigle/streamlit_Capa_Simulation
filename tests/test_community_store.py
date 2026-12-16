# Purpose: 텃밭마을 저장 허브의 차례표 · 받기 · 모아 올리기 · 쉼 · 이름 표 · 비우기를 고정한다.

"""저장 허브(`api/community_store.Shelf`)를 손 시계와 메모리 저장소로 한 루프 안에서 부른다.

- `World` — 시계 · 잠 · 날짜 · 세션 표 · 저장소 한 벌. 잠은 시계를 밀 때만 깬다(`advance`). S3
  부르기는 스레드 대신 같은 루프에서 돌고(`_inline`), `drive.hold` 를 걸면 풀 때까지 답하지 않는다.
- `restart` — 서버가 예고 없이 꺼졌다 다시 뜬 것. 상자 · 이름 표 · 세션이 사라지고 저장소만 남는다.

창구 · 웹소켓을 지나는 길은 `tests/test_community_store_routes.py` 다. 사람 · 별명은 합성이다."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Iterator, Mapping
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from community_support import Clock, run, settle

from capa_simulation.api import community_store
from capa_simulation.api.community_rules import name_fold
from capa_simulation.api.community_store import Live, Opened, Saved, Shelf
from capa_simulation.io import s3_small, village_saves
from capa_simulation.io.s3_small import S3Failure

S = community_store
KIM, LEE, PARK = "demo.kim", "demo.lee", "demo.park"
DOWN = S3Failure(s3_small.KIND_TIMEOUT)
DENIED = S3Failure(s3_small.KIND_AUTH, 403, "AccessDenied")
BAD = S3Failure(s3_small.KIND_OTHER, 400)
NAMES = village_saves.NAMES_KEY


def person(loginid: str) -> str:
    return S.person_key(loginid)


def save_key(loginid: str) -> str:
    return village_saves.save_key(village_saves.object_name(loginid))


def day_key(loginid: str, weekday: int) -> str:
    return village_saves.day_key(village_saves.object_name(loginid), weekday)


class MemoryDrive:
    """메모리 저장소 — `fail` 은 열쇠(또는 `*`)마다의 예외, `hold` 는 답을 붙든다."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.calls: list[tuple[str, str]] = []
        self.fail: dict[tuple[str, str], Exception] = {}
        self.hold: dict[str, asyncio.Event] = {}
        self.busy = 0
        self.most = 0

    def _check(self, method: str, key: str) -> None:
        self.calls.append((method, key))
        error = self.fail.get((method, key)) or self.fail.get((method, "*"))
        if error is not None:
            raise error

    def get(self, key: str) -> bytes | None:
        self._check("GET", key)
        return self.objects.get(key)

    def put(self, key: str, body: bytes) -> None:
        self._check("PUT", key)
        self.objects[key] = body

    def count(self, method: str, key: str | None = None) -> int:
        return sum(1 for call in self.calls if call[0] == method and key in (None, call[1]))

    def stored(self, loginid: str) -> dict[str, Any]:
        return dict(json.loads(self.objects[save_key(loginid)]))

    def names(self) -> dict[str, str]:
        return dict(json.loads(self.objects[NAMES])["names"])


class World:
    def __init__(self, *, autostep: bool = False, place: village_saves.Place = "ready") -> None:
        self.clock = Clock()
        self.drive = MemoryDrive()
        self.now = datetime(2026, 12, 15, 3, 0, tzinfo=timezone.utc)
        self.sessions: dict[str, str | None] = {}
        self.sent_off: list[str] = []
        self.waits: list[tuple[float, asyncio.Future[None]]] = []
        self.autostep = autostep
        self.place = place
        self.shelf = self._build()

    def _build(self) -> Shelf:
        return Shelf(
            clock=self.clock,
            sleep=self._sleep,
            wall=lambda: self.now,
            place=lambda: (self.place, self.drive if self.place == "ready" else None),
            live=self._live,
            send_off=self._send_off,
            autostep=self.autostep,
        )

    def _live(self, key: str) -> Live:
        return Live(key in self.sessions, self.sessions.get(key))

    def _send_off(self, key: str) -> None:
        self.sent_off.append(key)
        self.sessions.pop(key, None)

    async def _sleep(self, seconds: float) -> None:
        waiting: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.waits.append((self.clock.at + seconds, waiting))
        await waiting

    async def advance(self, seconds: float) -> None:
        """시계를 밀며 그사이 깰 잠을 차례로 깨운다."""
        end = self.clock.at + seconds
        while True:
            await settle()
            self.waits = [item for item in self.waits if not item[1].done()]
            due = min((item for item in self.waits if item[0] <= end), key=_at, default=None)
            if due is None:
                break
            self.clock.at = max(self.clock.at, due[0])
            due[1].set_result(None)
        self.clock.at = end
        await settle()

    def restart(self) -> None:
        self.sessions.clear()
        self.shelf = self._build()

    async def open(self, loginid: str = KIM, turn: str | None = None) -> Opened:
        found = await self.shelf.open(loginid, turn)
        assert isinstance(found, Opened), found
        return found

    async def enter(self, loginid: str, nick: str, turn: str | None = None) -> Opened:
        """열고 마을에 들어온다(마을의 `_join` 이 하는 물음 셋을 그 차례로)."""
        found = await self.open(loginid, turn)
        self.join(loginid, nick, found.turn)
        return found

    def join(self, loginid: str, nick: str, turn: str | None) -> str | None:
        key = person(loginid)
        refused = self.shelf.may_join(key, turn)
        if refused is None and self.shelf.name_taken(key, name_fold(nick)):
            refused = "name_taken"
        if refused is None:
            self.sessions[key] = turn
            if turn is not None:
                self.shelf.joined(key, turn, nick)
        return refused

    def leave(self, loginid: str) -> None:
        self.sessions.pop(person(loginid), None)

    def save(
        self, loginid: str, turn: str, rev: int, *, made: str | None = None, **more: Any
    ) -> Saved | str:
        body = {"turn": turn, "rev": rev, "made": made or turn, "save": game(rev), **more}
        return self.shelf.save(person(loginid), body)

    async def step(self) -> None:
        await self.shelf.step()


def _at(item: tuple[float, asyncio.Future[None]]) -> float:
    return item[0]


def game(rev: int) -> dict[str, Any]:
    return {"v": 2, "coins": rev}


def file(rev: int, made: str, nick: str | None, *, at: str = "2026-12-15T02:00:00+00:00") -> bytes:
    return village_saves.write_save(
        village_saves.SaveFile(rev, made, at, nick, village_saves.pack(game(rev)))
    )


def coins(opened: Opened) -> int | None:
    return None if opened.save is None else int(json.loads(opened.save)["coins"])


@pytest.fixture(autouse=True)
def _inline(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """S3 부르기를 스레드 없이 — 함께 도는 수를 세고, 붙들린 열쇠는 풀릴 때까지 기다린다."""

    async def call(work: Callable[[MemoryDrive], Any], drive: MemoryDrive) -> Any:
        drive.busy += 1
        drive.most = max(drive.most, drive.busy)
        try:
            for hold in list(drive.hold.values()):
                await hold.wait()
            await asyncio.sleep(0)
            return work(drive)
        finally:
            drive.busy -= 1

    monkeypatch.setattr(community_store, "run_in_threadpool", call)
    yield


def scene(make: Callable[[World], Awaitable[None]], **world: Any) -> None:
    async def body() -> None:
        await make(World(**world))

    run(body)


# --------------------------------------------------------------------------- 받기(계약 4-2)
def test_a_save_is_taken_only_from_the_turn_in_hand_and_only_when_newer() -> None:
    async def play(w: World) -> None:
        key = person(KIM)
        assert w.shelf.save(key, {"turn": "never"}) == S.REOPEN, "상자가 없다"
        w.shelf.admit(key, "open")
        assert w.shelf.save(key, {"turn": "never"}) == S.REOPEN, "차례표가 아직 없다"
        a = (await w.enter(KIM, "감자")).turn
        assert w.save(KIM, "other", 1) == S.MOVED
        assert w.save(KIM, a, 3) == Saved(3, False)
        assert w.save(KIM, a, 3) == Saved(3, False), "답이 끊겨 다시 보낸 것"
        assert w.save(KIM, a, 2) == Saved(3, False), "늦게 닿은 앞 판"
        assert w.shelf.save(key, {"turn": a}) == Saved(3, False), "확인만"
        await w.step()
        assert w.drive.stored(KIM)["save"] == game(3)
        # 남이 만든 판을 대신 올려도 만든 이가 그대로 적힌다.
        assert w.save(KIM, a, 5, made="older-window", last=True) == Saved(5, False)
        await w.step()
        stored = w.drive.stored(KIM)
        assert (stored["rev"], stored["made"], stored["save"]) == (5, "older-window", game(5))
        w.leave(KIM)
        again = await w.open(KIM)
        assert (again.same, again.rev, again.made, coins(again)) == (False, 5, "older-window", 5)

    scene(play)


@pytest.mark.parametrize(
    "change",
    [
        {"turn": None},
        {"turn": ""},
        {"turn": "x" * 65},
        {"turn": "\ud800"},
        {"rev": None},
        {"rev": 0},
        {"rev": -1},
        {"rev": 1.5},
        {"rev": True},
        {"rev": 2**53},
        {"made": None},
        {"made": ""},
        {"made": "\ud800"},
        {"save": None},
        {"save": []},
        {"save": {"v": 1}},
        {"save": {"v": 2, "n": float("inf")}},
        {"save": {"v": 2, "t": "\ud800"}},
        {"last": 1},
        {"last": None},
    ],
)
def test_an_out_of_shape_save_is_refused_before_it_touches_the_box(change: dict[str, Any]) -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        body = {"turn": a, "rev": 2, "made": a, "save": game(2), **change}
        assert w.shelf.save(person(KIM), body) == S.BAD_REQUEST
        assert w.shelf.save(person(KIM), {"turn": a}) == Saved(1, False)

    scene(play)


# --------------------------------------------------------------------------- 창 옮김
def test_the_last_save_of_the_closed_window_is_in_the_new_one() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 12)
        opening = asyncio.ensure_future(w.shelf.open(KIM, None))
        await settle()
        assert w.sent_off == [person(KIM)] and not opening.done(), "앞 창을 닫고 기다린다"
        # 기다리는 동안 저장이 막히지 않는다 — 앞 창의 마지막 판이 바로 들어간다.
        assert w.save(KIM, a, 13, last=True) == Saved(13, False)
        await settle()
        b = await opening
        assert isinstance(b, Opened)
        assert b.turn != a and (b.rev, b.made, coins(b)) == (13, a, 13)
        assert w.save(KIM, a, 14) == S.MOVED, "닫힌 창은 쓰지 못한다"
        assert w.save(KIM, b.turn, 14) == Saved(14, False)

    scene(play)


def test_a_silent_closed_window_holds_the_new_one_two_seconds_and_then_loses() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 12)
        opening = asyncio.ensure_future(w.shelf.open(KIM, None))
        await w.advance(S.OPEN_WAIT - 0.1)
        assert not opening.done()
        await w.advance(0.2)
        b = await opening
        assert isinstance(b, Opened) and coins(b) == 12
        assert w.save(KIM, a, 13, last=True) == S.MOVED
        assert w.shelf.save(person(KIM), {"turn": b.turn}) == Saved(12, False)

    scene(play)


def test_nobody_waits_for_a_window_that_already_left() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 3, last=True)
        # 숨긴 창 — 마지막 저장을 보냈고 세션은 아직 남아 있다.
        assert coins(await w.open(KIM)) == 3
        w.leave(KIM)
        assert coins(await w.open(KIM)) == 3
        assert all(waiting.done() for _when, waiting in w.waits), "마지막 저장을 기다리지 않는다"

    scene(play)


@pytest.mark.parametrize("sign", ["save", "check", "join"])
def test_a_window_that_plays_on_after_its_last_save_is_waited_for_again(sign: str) -> None:
    """늦게 닿은 마지막 저장 — 그 창이 다시 움직이면 떠난 것이 아니다."""

    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        w.leave(KIM)
        assert (await w.open(KIM, a)).same, "곧바로 돌아왔다"
        if sign == "join":
            w.save(KIM, a, 1, last=True)
            assert w.join(KIM, "감자", a) is None
        else:
            assert w.join(KIM, "감자", a) is None
            w.save(KIM, a, 1, last=True)
            if sign == "save":
                assert w.save(KIM, a, 2) == Saved(2, False)
            else:
                assert w.shelf.save(person(KIM), {"turn": a}) == Saved(1, False)
        opening = asyncio.ensure_future(w.shelf.open(KIM, None))
        await settle()
        assert w.sent_off == [person(KIM)] and not opening.done(), "앞 창의 마지막 판을 기다린다"
        assert w.save(KIM, a, 3, last=True) == Saved(3, False)
        b = await opening
        assert isinstance(b, Opened) and (b.rev, coins(b)) == (3, 3)

    scene(play)


# --------------------------------------------------------------------------- 다시 이어짐
def test_the_same_window_comes_back_without_a_read_and_gets_the_nick() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 2)
        gets = w.drive.count("GET")
        again = await w.open(KIM, a)
        assert again == Opened(turn=a, same=True, name="감자", rev=2)
        assert json.loads(again.json(w.shelf.server_now())) == {
            "store": True,
            "turn": a,
            "same": True,
            "name": "감자",
            "rev": 2,
            "now": int(w.now.timestamp() * 1000),
        }
        assert w.drive.count("GET") == gets

    scene(play)


def test_a_waking_window_does_not_push_out_the_one_in_use() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 14)
        w.leave(KIM)
        b = (await w.enter(KIM, "감자")).turn
        w.save(KIM, b, 20)
        assert await w.shelf.open(KIM, a) == S.MOVED
        assert w.sent_off == [] and w.sessions[person(KIM)] == b
        # 아무도 쥐고 있지 않으면 새 차례표와 지금 판을 받는다.
        w.leave(KIM)
        back = await w.open(KIM, a)
        assert back.turn not in (a, b) and (back.rev, back.made) == (20, b)

    scene(play)


def test_opens_of_one_person_stand_in_line() -> None:
    async def play(w: World) -> None:
        w.drive.hold["get"] = asyncio.Event()
        one, two = (asyncio.ensure_future(w.shelf.open(KIM, None)) for _ in range(2))
        await settle()
        assert not one.done() and not two.done()
        w.drive.hold["get"].set()
        first, second = await one, await two
        assert isinstance(first, Opened) and isinstance(second, Opened)
        assert first.turn != second.turn
        assert w.save(KIM, first.turn, 1) == S.MOVED
        assert w.save(KIM, second.turn, 1) == Saved(1, False)
        assert w.drive.count("GET", save_key(KIM)) == 1

    scene(play)


def test_after_a_restart_an_old_tab_without_a_turn_does_not_count_as_the_holder() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 9, last=True)
        await w.step()
        w.restart()
        assert w.join(KIM, "감자", None) is None, "12-14 탭이 먼저 붙는다"
        back = await w.open(KIM, a)
        assert back.turn != a and back.rev == 9
        assert w.join(KIM, "감자", back.turn) is None
        # 이제 저장 중인 창이 있으니 12-14 탭은 밀어내지 못한다.
        assert w.join(KIM, "감자", None) == S.MOVED

    scene(play)


def test_the_turn_decides_who_may_join() -> None:
    async def play(w: World) -> None:
        assert w.join(KIM, "감자", "a-turn") == S.REOPEN, "상자가 없다"
        assert w.join(KIM, "감자", None) is None, "차례표 없는 손님은 앞과 같이 들어온다"
        w.leave(KIM)
        opened = await w.open(KIM)
        assert w.join(KIM, "감자", "stale") == S.MOVED
        assert w.join(KIM, "감자", None) is None, "열기만 한 창은 아직 쥔 세션이 아니다"
        assert w.join(KIM, "감자", opened.turn) is None
        assert w.join(KIM, "감자", None) == S.MOVED
        assert w.join(KIM, "감자", opened.turn) is None, "같은 창이 다시 붙는다"

    scene(play)


# --------------------------------------------------------------------------- 못 읽음 · 깨짐
@pytest.mark.parametrize("key", ["save", "names"])
@pytest.mark.parametrize("failure", [DOWN, DENIED, BAD, RuntimeError("뜻밖")])
def test_an_unread_file_is_never_taken_for_no_file(key: str, failure: Exception) -> None:
    async def play(w: World) -> None:
        w.drive.objects[save_key(KIM)] = file(40, "before", "감자")
        w.drive.objects[NAMES] = village_saves.write_names({village_saves.object_name(KIM): "감자"})
        kept = dict(w.drive.objects)
        w.drive.fail["GET", save_key(KIM) if key == "save" else NAMES] = failure
        w.sessions[person(KIM)] = None
        assert await w.shelf.open(KIM, None) == S.UNREAD
        assert w.sent_off == [], "못 읽으면 앞 창을 닫지 않는다"
        assert w.save(KIM, "any", 1) == S.REOPEN
        await w.step()
        assert w.drive.objects == kept and w.drive.count("PUT") == 0
        w.drive.fail.clear()
        await w.advance(S.BACKOFF[0])
        found = await w.open(KIM)
        assert (found.rev, found.made, found.name) == (40, "before", "감자")

    scene(play)


@pytest.mark.parametrize(
    "body", [b"", b"{", file(3, "x", "감자").replace(b'"format":1', b'"format":2')]
)
def test_a_broken_file_stops_that_person_and_is_never_overwritten(body: bytes) -> None:
    async def play(w: World) -> None:
        w.drive.objects[save_key(KIM)] = body
        w.sessions[person(KIM)] = None
        for _ in range(2):
            assert await w.shelf.open(KIM, None) == S.BROKEN
        assert w.sent_off == [] and w.save(KIM, "any", 1) == S.REOPEN
        await w.enter(LEE, "고구마")
        await w.step()
        assert w.drive.count("PUT", save_key(KIM)) == 0
        assert w.drive.objects[save_key(KIM)] == body
        # 고치면 「지금 다시」 가 새로 읽는다.
        w.drive.objects[save_key(KIM)] = file(3, "x", "감자")
        assert (await w.open(KIM)).rev == 3

    scene(play)


def test_a_read_longer_than_the_wait_still_fills_the_box() -> None:
    async def play(w: World) -> None:
        w.drive.objects[save_key(KIM)] = file(6, "x", "감자")
        w.drive.hold["get"] = asyncio.Event()
        opening = asyncio.ensure_future(w.shelf.open(KIM, None))
        await w.advance(S.READ_WAIT + 0.1)
        assert await opening == S.UNREAD
        w.drive.hold["get"].set()
        await settle()
        gets = w.drive.count("GET")
        assert (await w.open(KIM)).rev == 6
        assert w.drive.count("GET") == gets

    scene(play)


def test_a_wrong_setting_answers_unread_and_never_the_browser_save() -> None:
    async def play(w: World) -> None:
        assert not w.shelf.off_for(KIM)
        assert w.shelf.admit(person(KIM), "open") is None
        assert await w.shelf.open(KIM, None) == S.UNREAD
        assert w.shelf.admit(person(KIM), "save") == S.REOPEN
        assert w.drive.calls == []

    scene(play, place="unset")


def test_the_place_is_asked_once_and_odd_loginids_stay_in_the_browser() -> None:
    async def play(w: World) -> None:
        for loginid in (None, "", "꼴 밖", "DOMAIN\\demo"):
            assert w.shelf.off_for(loginid)
        assert not w.shelf.off_for(KIM)
        w.place = "off"
        assert not w.shelf.off_for(KIM), "프로세스가 사는 동안 처음 잰 값이다"
        w.restart()
        assert w.shelf.off_for(KIM)

    scene(play)


# --------------------------------------------------------------------------- 쉼
def test_a_dead_store_is_not_called_until_its_time_and_one_call_tries_it() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        b = (await w.enter(LEE, "고구마")).turn
        await w.step()
        w.drive.fail["PUT", "*"] = w.drive.fail["GET", "*"] = DOWN
        w.save(KIM, a, 1)
        w.save(LEE, b, 1)
        await w.step()
        assert w.drive.count("PUT", save_key(KIM)) + w.drive.count("PUT", save_key(LEE)) == 2
        for wait in (*S.BACKOFF, S.BACKOFF[-1]):
            calls = len(w.drive.calls)
            assert w.save(KIM, a, 1) == Saved(1, True), "못 올리는 중임을 알린다"
            await w.advance(wait - 0.5)
            await w.step()
            assert await w.shelf.open(PARK, None) == S.UNREAD
            assert len(w.drive.calls) == calls, "쉬는 동안 0"
            await w.advance(0.5)
            await w.step()
            assert len(w.drive.calls) == calls + 1, "그때가 지나면 하나만 해 본다"
        w.drive.fail.clear()
        await w.advance(S.BACKOFF[-1])
        await w.step()
        assert w.save(KIM, a, 1) == Saved(1, False)
        await w.step()
        assert w.drive.stored(KIM)["rev"] == w.drive.stored(LEE)["rev"] == 1
        assert (await w.open(PARK)).rev == 0

    scene(play)


def test_calls_that_fail_together_lengthen_the_rest_once() -> None:
    async def play(w: World) -> None:
        turns = {who: (await w.enter(who, nick)).turn for who, nick in TWO.items()}
        await w.step()
        w.drive.fail["PUT", "*"] = DOWN
        for who, turn in turns.items():
            w.save(who, turn, 1)
        await w.step()
        w.drive.fail.clear()
        await w.advance(S.BACKOFF[0])
        await w.step()
        await w.step()
        assert all(w.drive.stored(who)["rev"] == 1 for who in turns)

    scene(play)


def test_a_server_that_woke_with_the_store_dead_lets_people_in_when_it_heals() -> None:
    """올릴 상자가 하나도 없는 서버도 첫 열기의 읽기로 풀린다."""

    async def play(w: World) -> None:
        w.drive.fail["GET", "*"] = DOWN
        assert await w.shelf.open(KIM, None) == S.UNREAD
        assert await w.shelf.open(LEE, None) == S.UNREAD
        assert len(w.drive.calls) == 1
        await w.advance(S.BACKOFF[0])
        w.drive.fail.clear()
        assert (await w.open(KIM)).rev == 0
        assert (await w.open(LEE)).rev == 0

    scene(play)


def test_while_one_call_tries_the_others_turn_back_at_once() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(PARK, "옥수수")).turn
        w.drive.fail["GET", "*"] = DOWN
        assert await w.shelf.open(KIM, None) == S.UNREAD
        w.save(PARK, a, 1)
        w.drive.fail.clear()
        await w.advance(S.BACKOFF[0])
        calls = len(w.drive.calls)
        hold = w.drive.hold["get"] = asyncio.Event()
        trying = asyncio.ensure_future(w.shelf.open(KIM, None))
        await settle()
        assert await w.shelf.open(LEE, None) == S.UNREAD, "줄을 서지 않고 곧바로 물러난다"
        await w.step()
        assert w.drive.busy == 1 and not trying.done(), "시험 몫은 하나다"
        hold.set()
        assert isinstance(await trying, Opened)
        assert isinstance(await w.shelf.open(LEE, None), Opened)
        await w.step()
        assert w.drive.stored(PARK)["rev"] == 1
        assert len(w.drive.calls) > calls + 1

    scene(play)


def test_boxes_stay_while_the_store_rests_and_sixty_seconds_after() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 4, last=True)
        await w.step()
        w.leave(KIM)
        w.drive.fail["GET", "*"] = DOWN
        assert await w.shelf.open(LEE, None) == S.UNREAD
        for _ in range(4):
            await w.advance(40)
            await w.step()
        gets = w.drive.count("GET", save_key(KIM))
        assert (await w.open(KIM)).rev == 4, "쉬는 동안에는 상자가 남아 그대로 들어온다"
        assert w.drive.count("GET", save_key(KIM)) == gets

    scene(play)


# --------------------------------------------------------------------------- 한 사람의 탈
@pytest.mark.parametrize("failure", [DENIED, BAD, RuntimeError("뜻밖")])
def test_one_persons_trouble_does_not_stop_the_others(failure: Exception) -> None:
    async def play(w: World) -> None:
        turns = {who: (await w.enter(who, nick)).turn for who, nick in TWO.items()}
        w.drive.fail["PUT", save_key(KIM)] = failure
        for rev in range(1, 4):
            for who, turn in turns.items():
                w.save(who, turn, rev)
            await w.step()
            assert w.drive.stored(LEE)["rev"] == rev
            await w.advance(S.PUT_GAP)
        assert w.save(KIM, turns[KIM], 9) == Saved(9, True)
        assert w.save(LEE, turns[LEE], 9) == Saved(9, False)
        assert w.shelf.snapshot()["paused"] == 0 and w.shelf.snapshot()["resting"] == 1
        assert (await w.enter(PARK, "옥수수")).rev == 0
        w.drive.fail.clear()
        await w.advance(S.BACKOFF[-1])
        await w.step()
        assert w.drive.stored(KIM)["rev"] == 9
        assert w.save(KIM, turns[KIM], 9) == Saved(9, False)

    scene(play)


def test_one_persons_unreadable_file_keeps_only_that_person_out() -> None:
    async def play(w: World) -> None:
        w.drive.fail["GET", save_key(KIM)] = DENIED
        assert await w.shelf.open(KIM, None) == S.UNREAD
        gets = w.drive.count("GET", save_key(KIM))
        assert await w.shelf.open(KIM, None) == S.UNREAD
        assert w.drive.count("GET", save_key(KIM)) == gets, "그 상자만 쉰다"
        assert (await w.enter(LEE, "고구마")).rev == 0

    scene(play)


def test_the_longest_waiting_box_goes_first() -> None:
    async def play(w: World) -> None:
        people = [f"demo.p{number}" for number in range(5)]
        turns = {who: (await w.enter(who, f"이웃{who[-1]}")).turn for who in people}
        for rev, who in enumerate(people, start=1):
            w.save(who, turns[who], rev)
            await w.step()
            await w.advance(1)
        w.drive.calls.clear()
        for who in reversed(people):
            w.save(who, turns[who], 10)
        await w.advance(S.PUT_GAP)
        await w.step()
        puts = [key for method, key in w.drive.calls if method == "PUT"]
        assert puts == [save_key(who) for who in people]
        assert w.drive.most <= S.WRITERS

    scene(play)


def test_reads_and_writes_stay_within_four_calls() -> None:
    async def play(w: World) -> None:
        turns = {who: (await w.enter(who, nick)).turn for who, nick in TWO.items()}
        w.drive.most = 0
        w.drive.hold["slow"] = asyncio.Event()
        for who, turn in turns.items():
            w.save(who, turn, 1)
        stepping = asyncio.ensure_future(w.step())
        opening = [asyncio.ensure_future(w.shelf.open(f"demo.q{n}", None)) for n in range(12)]
        await settle()
        assert w.drive.most == S.READERS + S.WRITERS
        w.drive.hold["slow"].set()
        await stepping
        assert all([isinstance(await item, Opened) for item in opening])
        assert w.drive.most == S.READERS + S.WRITERS

    scene(play)


# --------------------------------------------------------------------------- 모아 올리기
def test_ten_saves_within_the_gap_are_one_put_of_the_newest() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        await w.step()
        assert w.drive.stored(KIM)["rev"] == 1, "첫 판은 다음 바퀴에"
        for rev in range(2, 12):
            w.save(KIM, a, rev)
            await w.advance(1)
            await w.step()
        assert w.drive.count("PUT", save_key(KIM)) == 1
        await w.advance(S.PUT_GAP - 10)
        await w.step()
        assert w.drive.count("PUT", save_key(KIM)) == 2 and w.drive.stored(KIM)["rev"] == 11
        # 오래 조용했으면 다음 바퀴에, 마지막 저장도 다음 바퀴에.
        await w.advance(S.PUT_GAP)
        w.save(KIM, a, 12)
        await w.step()
        w.save(KIM, a, 13, last=True)
        await w.step()
        assert w.drive.stored(KIM)["rev"] == 13

    scene(play)


def test_a_person_who_only_looked_leaves_the_nick_and_no_file() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        assert w.shelf.save(person(KIM), {"turn": a, "last": True}) == Saved(0, False)
        w.leave(KIM)
        for _ in range(4):
            await w.step()
            await w.advance(S.PUT_GAP)
        assert [key for method, key in w.drive.calls if method == "PUT"] == [NAMES]
        await w.advance(S.KEEP)
        await w.step()
        assert w.shelf.snapshot()["boxes"] == 0, "판이 없는 상자도 비워진다"
        w.restart()
        again = await w.open(KIM)
        assert (again.rev, again.made, again.save, again.name) == (0, None, None, "감자")
        assert json.loads(again.json(7)) == {
            "store": True,
            "turn": again.turn,
            "same": False,
            "name": "감자",
            "rev": 0,
            "now": 7,
            "made": None,
            "save": None,
        }

    scene(play)


def test_what_changes_during_a_put_goes_up_once_more_and_puts_do_not_overlap() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        await w.step()
        w.save(KIM, a, 1)
        hold = w.drive.hold["put"] = asyncio.Event()
        stepping = asyncio.ensure_future(w.step())
        await settle()
        assert w.drive.busy == 1
        # 올리는 도중 별명만 바꾸고 나간다.
        assert w.join(KIM, "왕감자", a) is None
        w.leave(KIM)
        other = asyncio.ensure_future(w.step())
        await settle()
        assert sum(1 for method, key in w.drive.calls if key == save_key(KIM)) == 1, "GET 하나"
        hold.set()
        await stepping
        await other
        assert w.drive.stored(KIM)["name"] == "감자"
        await w.step()
        assert w.drive.stored(KIM)["name"] == "왕감자"
        assert w.drive.count("PUT", save_key(KIM)) == 2
        await w.step()
        assert w.drive.count("PUT", save_key(KIM)) == 2

    scene(play)


def test_an_ordinary_save_during_a_put_waits_for_the_gap() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        await w.step()
        await w.advance(S.PUT_GAP)
        w.save(KIM, a, 2, last=True)
        hold = w.drive.hold["put"] = asyncio.Event()
        stepping = asyncio.ensure_future(w.step())
        await settle()
        w.save(KIM, a, 3)
        hold.set()
        await stepping
        await w.advance(1)
        await w.step()
        assert w.drive.stored(KIM)["rev"] == 2
        await w.advance(S.PUT_GAP)
        await w.step()
        assert w.drive.stored(KIM)["rev"] == 3

    scene(play)


def test_the_step_task_stands_again_after_it_died_and_ends_when_empty() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        await w.advance(S.STEP_GAP)
        assert w.drive.stored(KIM)["rev"] == 1
        assert w.shelf._stepper is not None
        w.shelf._stepper.cancel()
        await w.advance(S.PUT_GAP)
        w.save(KIM, a, 2)
        await w.advance(S.STEP_GAP)
        assert w.drive.stored(KIM)["rev"] == 2
        w.leave(KIM)
        await w.advance(S.KEEP + 2)
        assert w.shelf._stepper.done() and w.shelf.snapshot()["boxes"] == 0
        await w.open(KIM)
        assert not w.shelf._stepper.done()

    scene(play, autostep=True)


def test_a_crash_inside_one_round_does_not_end_the_rounds(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        with monkeypatch.context() as patch:
            patch.setattr(w.shelf, "_sweep", _raise)
            await w.advance(S.STEP_GAP)
        assert save_key(KIM) not in w.drive.objects
        await w.advance(S.STEP_GAP)
        assert w.drive.stored(KIM)["rev"] == 1
        assert "ZeroDivisionError" in caplog.text and "비밀" not in caplog.text

    scene(play, autostep=True)


def _raise(_now: float) -> None:
    raise ZeroDivisionError("비밀")


# --------------------------------------------------------------------------- 하루 한 벌
def test_the_first_put_of_a_new_day_keeps_the_day_before_once() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        await w.step()
        before = w.drive.objects[save_key(KIM)]
        w.now += timedelta(days=1)  # 12-15(화) → 12-16
        for rev in (2, 3):
            await w.advance(S.PUT_GAP)
            w.save(KIM, a, rev)
            await w.step()
        assert w.drive.objects[day_key(KIM, 1)] == before
        assert [key for method, key in w.drive.calls if "/days/" in key] == [day_key(KIM, 1)]
        puts = [key for method, key in w.drive.calls if method == "PUT" and key != NAMES]
        assert puts.index(day_key(KIM, 1)) < len(puts) - 1 - puts[::-1].index(save_key(KIM))
        assert puts == [save_key(KIM), day_key(KIM, 1), save_key(KIM), save_key(KIM)]

    scene(play)


def test_the_day_before_survives_a_restart_in_between() -> None:
    async def play(w: World) -> None:
        body = file(5, "x", "감자", at="2026-12-13T14:59:00+00:00")  # 일요일 23:59(KST)
        w.drive.objects[save_key(KIM)] = body
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 6)
        await w.step()
        assert w.drive.objects[day_key(KIM, 6)] == body and w.drive.stored(KIM)["rev"] == 6

    scene(play)


@pytest.mark.parametrize("failure", [DENIED, RuntimeError("뜻밖")])
def test_a_refused_day_copy_does_not_hold_the_save_and_is_tried_again(failure: Exception) -> None:
    async def play(w: World) -> None:
        body = file(5, "x", "감자", at="2026-12-14T03:00:00+00:00")
        w.drive.objects[save_key(KIM)] = body
        w.drive.fail["PUT", day_key(KIM, 0)] = failure
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 6)
        await w.step()
        assert w.drive.stored(KIM)["rev"] == 6 and day_key(KIM, 0) not in w.drive.objects
        assert w.save(KIM, a, 6) == Saved(6, False), "본 판은 올라갔다"
        w.drive.fail.clear()
        await w.advance(S.PUT_GAP)
        await w.step()
        assert w.drive.objects[day_key(KIM, 0)] == body
        assert w.drive.count("PUT", save_key(KIM)) == 1, "바뀌지 않은 본 판은 다시 올리지 않는다"

    scene(play)


def test_a_dead_store_at_the_day_copy_keeps_both_for_later() -> None:
    async def play(w: World) -> None:
        body = file(5, "x", "감자", at="2026-12-14T03:00:00+00:00")
        w.drive.objects[save_key(KIM)] = body
        a = (await w.enter(KIM, "감자")).turn
        await w.step()
        w.drive.fail["PUT", day_key(KIM, 0)] = DOWN
        w.save(KIM, a, 6)
        await w.step()
        assert w.drive.objects[save_key(KIM)] == body, "앞 판을 남기기 전에 덮지 않는다"
        w.drive.fail.clear()
        await w.advance(S.BACKOFF[0])
        await w.step()
        assert w.drive.objects[day_key(KIM, 0)] == body and w.drive.stored(KIM)["rev"] == 6

    scene(play)


def test_a_box_holding_a_refused_day_copy_is_kept_until_it_lands() -> None:
    async def play(w: World) -> None:
        body = file(5, "x", "감자", at="2026-12-14T03:00:00+00:00")
        w.drive.objects[save_key(KIM)] = body
        w.drive.fail["PUT", day_key(KIM, 0)] = DENIED
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 6, last=True)
        await w.step()
        w.leave(KIM)
        for _ in range(int(2 * S.KEEP / S.PUT_GAP)):
            await w.advance(S.PUT_GAP)
            await w.step()
        assert w.drive.stored(KIM)["rev"] == 6 and w.shelf.snapshot()["boxes"] == 1
        w.drive.fail.clear()
        await w.advance(S.PUT_GAP)
        await w.step()
        assert w.drive.objects[day_key(KIM, 0)] == body, "창이 떠난 뒤에도 앞 날 판이 남는다"
        await w.advance(S.KEEP)
        await w.step()
        assert w.shelf.snapshot()["boxes"] == 0

    scene(play)


def test_a_day_copy_that_never_lands_does_not_hold_the_box_for_good() -> None:
    async def play(w: World) -> None:
        w.drive.objects[save_key(KIM)] = file(5, "x", "감자", at="2026-12-14T03:00:00+00:00")
        w.drive.fail["PUT", day_key(KIM, 0)] = DENIED
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 6, last=True)
        await w.step()
        w.leave(KIM)
        for _ in range(S.DAY_TRIES):
            await w.advance(S.PUT_GAP)
            await w.step()
        for _ in range(2):
            await w.advance(S.KEEP)
            await w.step()
        assert w.shelf.snapshot()["boxes"] == 0 and w.drive.stored(KIM)["rev"] == 6
        assert w.drive.count("PUT", day_key(KIM, 0)) <= S.DAY_TRIES + 2

    scene(play)


# --------------------------------------------------------------------------- 이름 표
TWO = {KIM: "감자", LEE: "고구마"}


def test_a_nick_is_held_while_its_owner_is_away_and_freed_when_changed() -> None:
    async def play(w: World) -> None:
        await w.enter(KIM, "Potato")
        await w.step()
        w.leave(KIM)
        w.restart()
        b = await w.open(LEE)
        assert w.join(LEE, "potato", b.turn) == "name_taken"
        assert w.join(LEE, "고구마", b.turn) is None
        back = await w.open(KIM)
        assert back.name == "Potato"
        assert w.join(KIM, "옥수수", back.turn) is None
        assert w.join(LEE, "potato", b.turn) is None, "바꾸면 앞 별명이 풀린다"
        await w.step()
        assert sorted(w.drive.names().values()) == ["potato", "옥수수"]

    scene(play)


def test_two_people_taking_one_nick_together_leave_one_owner() -> None:
    async def play(w: World) -> None:
        a, b = await w.open(KIM), await w.open(LEE)
        assert w.join(KIM, "감자", a.turn) is None
        assert w.join(LEE, "감자", b.turn) == "name_taken"
        await w.step()
        assert w.drive.names() == {village_saves.object_name(KIM): "감자"}

    scene(play)


@pytest.mark.parametrize(
    ("in_file", "in_table", "nick", "table_after"),
    [
        ("감자", {}, "감자", {KIM: "감자"}),
        ("감자", {KIM: "옛감자"}, "감자", {KIM: "감자"}),
        ("감자", {LEE: "감자"}, "감자", {LEE: "감자"}),
        (None, {KIM: "감자"}, "감자", {KIM: "감자"}),
        ("감자", {KIM: "감자"}, "감자", {KIM: "감자"}),
    ],
)
def test_opening_heals_a_table_that_differs_from_the_file(
    in_file: str | None, in_table: Mapping[str, str], nick: str, table_after: Mapping[str, str]
) -> None:
    async def play(w: World) -> None:
        if in_file is not None:
            w.drive.objects[save_key(KIM)] = file(4, "x", in_file)
        before = {village_saves.object_name(who): name for who, name in in_table.items()}
        w.drive.objects[NAMES] = village_saves.write_names(before)
        found = await w.open(KIM)
        assert found.name == nick
        await w.step()
        after = {village_saves.object_name(who): name for who, name in table_after.items()}
        assert w.drive.names() == after
        assert w.drive.count("PUT", NAMES) == int(after != before)
        if LEE in table_after:
            assert w.join(KIM, nick, found.turn) == "name_taken", "지금의 별명 폼이 선다"

    scene(play)


def test_a_broken_table_is_built_again_from_the_files(caplog: pytest.LogCaptureFixture) -> None:
    async def play(w: World) -> None:
        w.drive.objects[NAMES] = b'{"format":1,"names":'
        w.drive.objects[save_key(KIM)] = file(4, "x", "감자")
        w.drive.objects[save_key(LEE)] = file(4, "x", "고구마")
        await w.open(KIM)
        await w.open(LEE)
        await w.step()
        assert sorted(w.drive.names().values()) == ["감자", "고구마"]

    scene(play)
    assert "이름 표" in caplog.text and "감자" not in caplog.text


def test_a_tab_without_a_turn_only_looks_at_the_table() -> None:
    async def play(w: World) -> None:
        await w.enter(KIM, "감자")
        await w.step()
        puts = w.drive.count("PUT")
        assert w.join(LEE, "감자", None) == "name_taken"
        assert w.join(LEE, "고구마", None) is None
        await w.step()
        assert w.drive.count("PUT") == puts

    scene(play)


def test_the_table_is_read_once_and_keeps_what_joined_meanwhile() -> None:
    async def play(w: World) -> None:
        w.drive.objects[NAMES] = village_saves.write_names(
            {village_saves.object_name(PARK): "옥수수"}
        )
        hold = w.drive.hold["get"] = asyncio.Event()
        opening = [asyncio.ensure_future(w.shelf.open(who, None)) for who in (KIM, LEE)]
        await settle()
        hold.set()
        a, b = [await item for item in opening]
        assert isinstance(a, Opened) and isinstance(b, Opened)
        assert w.join(KIM, "감자", a.turn) is None and w.join(LEE, "고구마", b.turn) is None
        await w.open(PARK)
        assert w.drive.count("GET", NAMES) == 1
        await w.step()
        assert sorted(w.drive.names().values()) == ["감자", "고구마", "옥수수"]

    scene(play)


# --------------------------------------------------------------------------- 비우기 · 빈도 · 흔적
def test_a_box_is_dropped_sixty_seconds_after_its_window_left_and_all_went_up() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        await w.step()
        await w.advance(S.KEEP * 3)
        await w.step()
        assert w.shelf.snapshot()["boxes"] == 1, "세션이 있다"
        w.leave(KIM)
        w.drive.fail["PUT", save_key(KIM)] = DENIED
        w.save(KIM, a, 2, last=True)
        for _ in range(3):
            await w.step()
            await w.advance(S.KEEP)
        assert w.shelf.snapshot()["boxes"] == 1, "못 올렸다"
        w.drive.fail.clear()
        await w.step()
        await w.advance(S.KEEP - 1)
        await w.step()
        assert w.shelf.snapshot()["boxes"] == 1
        assert (await w.open(KIM, a)).same, "1분 안에 돌아온 같은 창"
        await w.advance(S.KEEP)
        await w.step()
        assert w.shelf.snapshot()["boxes"] == 0
        assert w.save(KIM, a, 3) == S.REOPEN
        back = await w.open(KIM, a)
        assert not back.same and back.turn != a and back.rev == 2

    scene(play)


def test_a_box_whose_opening_is_waiting_is_not_dropped() -> None:
    async def play(w: World) -> None:
        a = (await w.enter(KIM, "감자")).turn
        w.save(KIM, a, 1)
        await w.step()
        opening = asyncio.ensure_future(w.shelf.open(KIM, None))
        await settle()
        assert person(KIM) not in w.sessions
        w.clock.at += S.KEEP + 1
        await w.step()
        assert w.shelf.snapshot()["boxes"] == 1
        w.save(KIM, a, 2, last=True)
        b = await opening
        assert isinstance(b, Opened) and b.rev == 2

    scene(play)


def test_each_person_has_one_bucket_for_opening_and_one_for_saving() -> None:
    async def play(w: World) -> None:
        key = person(KIM)
        assert w.shelf.admit(key, "save") == S.REOPEN, "상자가 없으면 세우지 않는다"
        assert w.shelf.snapshot()["boxes"] == 0
        assert [w.shelf.admit(key, "open") for _ in range(7)] == [None] * 6 + [S.RATE_LIMITED]
        assert [w.shelf.admit(key, "save") for _ in range(11)] == [None] * 10 + [S.RATE_LIMITED]
        assert w.shelf.admit(person(LEE), "open") is None
        await w.advance(2)
        assert w.shelf.admit(key, "open") is None and w.shelf.admit(key, "open") == S.RATE_LIMITED
        assert w.shelf.admit(key, "save") is None

    scene(play)


def test_the_log_and_the_tally_carry_no_person(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    secrets_seen: list[str] = []

    async def play(w: World) -> None:
        a = (await w.enter(KIM, "비밀감자")).turn
        secrets_seen.extend((a, person(KIM), village_saves.object_name(KIM), KIM, "비밀감자"))
        for failure in (DENIED, DOWN, RuntimeError(f"{KIM} 비밀감자 {a}")):
            w.drive.fail["PUT", "*"] = w.drive.fail["GET", "*"] = failure
            w.save(KIM, a, w.clock.at.__int__())
            await w.advance(S.PUT_GAP)
            await w.step()
            await w.shelf.open(LEE, None)
            w.drive.fail.clear()
            await w.advance(S.BACKOFF[-1])
            await w.step()
            await w.step()
        w.drive.objects[save_key(PARK)] = b'{"format":1,"name":"' + "비밀감자".encode() + b'"'
        assert await w.shelf.open(PARK, None) == S.BROKEN
        snapshot = w.shelf.snapshot()
        assert all(isinstance(value, int) for value in snapshot.values())
        assert snapshot["failed"] >= 3 and snapshot["puts"] >= 1 and snapshot["gets"] >= 1
        assert "비밀감자" not in repr(await w.open(KIM, a)) and a not in repr(await w.open(KIM, a))

    scene(play)
    assert "AccessDenied" in caplog.text and "timeout" in caplog.text
    assert "RuntimeError" in caplog.text
    for secret in secrets_seen:
        assert secret not in caplog.text
