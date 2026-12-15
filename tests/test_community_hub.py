# Purpose: 커뮤니티 허브(손 틱)의 들어옴 · 묶음 · moved · full · 만료 · 셈 · 이름표 · 바뀐 칸.

"""허브(`api/community.py`) — 통합인증 꺼짐(기기 열쇠 · 같은 출처)에서 허브 메서드와 웹소켓 경로를
한 루프 안에서 부른다(`community_support.Guest`). 틱은 손으로 민다(`Hub.tick` — 벽시계 잠 없음)."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from community_support import (
    SAME_ORIGIN,
    Clock,
    FixedIds,
    Guest,
    device,
    join_say,
    run,
    settle,
)
from starlette.applications import Starlette

from capa_simulation.api import community
from capa_simulation.api.app import API_PREFIX, ApiHeaders
from capa_simulation.api.community_rules import PATCH_RATE

WS = community.SOCKET_PATH


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[Clock]:
    monkeypatch.delenv(community.COMMUNITY_SWITCH_ENV, raising=False)
    ticking = Clock()
    community.reset(clock=ticking, autotick=False)
    yield ticking
    community.reset()


def _app() -> Starlette:
    return Starlette(routes=community.routes(ApiHeaders))


def _data(reply: tuple[int, str]) -> dict[str, Any]:
    status, text = reply
    assert status == 200, text
    body = json.loads(text)
    assert set(body) == {"data", "alerts", "versions"}
    return dict(body["data"])


def _refused(reply: tuple[int, str]) -> tuple[int, str]:
    status, text = reply
    body = json.loads(text)
    assert body["data"] is None and isinstance(body["message"], str) and body["message"]
    return status, str(body["error"])


def _poll(index: int, name: str, **extra: Any) -> tuple[int, str]:
    return community.current().join_poll(f"dev:{device(index)}", {"name": name, **extra})


def _guest(headers: dict[str, str] | None = None, *, stall: bool = False) -> Guest:
    return Guest(_app(), WS, SAME_ORIGIN if headers is None else headers, stall=stall)


def test_the_paths_live_under_the_api_prefix() -> None:
    assert community.BASE_PATH.startswith(API_PREFIX + "/")
    assert {route.path for route in community.routes(ApiHeaders)} == {  # type: ignore[attr-defined]
        community.STATUS_PATH,
        community.JOIN_PATH,
        community.SYNC_PATH,
        community.LEAVE_PATH,
        community.OPEN_PATH,
        community.SAVE_PATH,
        community.SOCKET_PATH,
    }
    assert community.POLLED_PATHS == {
        community.STATUS_PATH,
        community.SYNC_PATH,
        community.OPEN_PATH,
        community.SAVE_PATH,
    }


def test_a_poll_join_welcomes_with_me_and_the_others() -> None:
    first = _data(_poll(1, "감자"))
    assert set(first) == {"session", "instance", "me", "v", "peers"}
    assert first["peers"] == []
    me = first["me"]
    assert set(me) == {"peer", "by", "name", "sid", "presence"}
    assert me["name"] == "감자" and me["sid"] == 0 and me["presence"] == {}
    second = _data(_poll(2, "고구마"))
    assert [peer["name"] for peer in second["peers"]] == ["감자"]
    assert second["instance"] == first["instance"] == community.current().instance
    assert second["v"] > first["v"]
    synced = _data(
        community.current().sync(None, {"session": first["session"], "since": first["v"]})
    )
    assert [peer["name"] for peer in synced["joined"]] == ["고구마"]
    assert synced["updated"] == [] and synced["left"] == []


def test_device_keys_names_and_session_tokens_do_not_reach_other_guests() -> None:
    hub = community.current()
    first = _data(_poll(1, "감자"))
    second = _data(_poll(2, "고구마"))
    hub.sync(None, {"session": second["session"], "since": 0, "patch": {"x": 1}})
    text = hub.sync(None, {"session": first["session"], "since": 0})[1]
    for secret in (device(1), device(2), second["session"]):
        assert secret not in text
    assert first["me"]["by"] != second["me"]["by"]


def test_the_same_person_keeps_by_and_farm_number_across_joins() -> None:
    hub = community.current()
    first = _data(_poll(1, "감자"))
    hub.leave(None, {"session": first["session"]})
    again = _data(_poll(1, "감자밭"))
    assert again["me"]["by"] == first["me"]["by"]
    assert again["me"]["sid"] == first["me"]["sid"]
    assert again["me"]["peer"] != first["me"]["peer"]


def test_sixteen_people_online_get_farms_and_the_rest_get_none() -> None:
    farms = [_data(_poll(index, f"이웃{index}"))["me"]["sid"] for index in range(18)]
    assert farms == [*range(16), -1, -1]


def test_farm_numbers_are_shared_by_who_is_in_and_freed_when_they_leave() -> None:
    hub = community.current()
    joined = [_data(_poll(index, f"이웃{index}")) for index in range(17)]
    assert joined[16]["me"]["sid"] == -1
    left = _data(hub.leave(None, {"session": joined[3]["session"]}))
    assert left == {}
    gone = _data(hub.sync(None, {"session": joined[0]["session"], "since": joined[16]["v"]}))
    assert [(peer["name"], peer["sid"]) for peer in gone["left"]] == [("이웃3", 3)]
    # 번호가 없던 사람은 다시 들어올 때 풀린 번호를 받는다.
    again = _data(_poll(16, "이웃16"))
    assert again["me"]["sid"] == 3
    # 번호를 놓은 사람은 비어 있지 않으면 -1, 다시 비면 그 번호를.
    assert _data(_poll(3, "이웃3"))["me"]["sid"] == -1
    hub.leave(None, {"session": joined[7]["session"]})
    assert _data(_poll(3, "이웃3"))["me"]["sid"] == 7


def test_a_returning_person_gets_the_old_farm_number_back_when_it_is_free() -> None:
    hub = community.current()
    first = _data(_poll(1, "감자"))
    second = _data(_poll(2, "고구마"))
    assert (first["me"]["sid"], second["me"]["sid"]) == (0, 1)
    hub.leave(None, {"session": second["session"]})
    hub.leave(None, {"session": first["session"]})
    assert _data(_poll(2, "고구마"))["me"]["sid"] == 1
    assert _data(_poll(3, "옥수수"))["me"]["sid"] == 0
    assert _data(_poll(1, "감자"))["me"]["sid"] == 2


def test_a_moved_session_keeps_the_farm_number(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(community, "FARM_SLOTS", 2)
    _data(_poll(1, "감자"))
    second = _data(_poll(2, "고구마"))
    assert _data(_poll(3, "옥수수"))["me"]["sid"] == -1
    again = _data(_poll(2, "고구마"))
    assert again["me"]["sid"] == second["me"]["sid"] == 1


def test_an_expired_poll_session_frees_its_farm_number(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(community, "FARM_SLOTS", 1)
    first = _data(_poll(1, "감자"))
    second = _data(_poll(2, "고구마"))
    assert (first["me"]["sid"], second["me"]["sid"]) == (0, -1)
    clock.advance(community.POLL_EXPIRY_SECONDS + 1)
    assert _data(_poll(2, "고구마"))["me"]["sid"] == 0


def test_names_are_held_per_person_regardless_of_case_until_renamed() -> None:
    hub = community.current()
    first = _data(_poll(1, "Farmer"))
    hub.leave(None, {"session": first["session"]})
    assert _refused(_poll(2, "farmer")) == (409, community.NAME_TAKEN)
    assert _refused(_poll(2, "FARMER")) == (409, community.NAME_TAKEN)
    _data(_poll(1, "고구마"))
    taken = _data(_poll(2, "farmer"))
    assert taken["me"]["name"] == "farmer"


def test_names_out_of_rule_are_refused_with_the_reserved_message_apart() -> None:
    status, text = _poll(1, "a")
    assert (status, json.loads(text)["error"]) == (400, community.NAME_INVALID)
    reserved = json.loads(_poll(1, "관리자")[1])
    assert reserved["error"] == community.NAME_INVALID
    assert reserved["message"] == community.MESSAGES["reserved"]
    assert json.loads(text)["message"] != reserved["message"]


def test_a_full_village_refuses_newcomers_but_lets_a_member_come_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(community, "MAX_SESSIONS", 2)
    _data(_poll(1, "하나"))
    _data(_poll(2, "둘째"))
    assert _refused(_poll(3, "셋째")) == (503, community.FULL)
    assert json.loads(community.current().status())["full"] is True
    again = _data(_poll(2, "둘째"))
    assert again["me"]["name"] == "둘째"
    assert community.current().snapshot()["full"] == 1


def test_a_second_poll_join_moves_the_first_session() -> None:
    hub = community.current()
    first = _data(_poll(1, "감자"))
    _data(_poll(1, "감자"))
    assert _refused(hub.sync(None, {"session": first["session"], "since": 0})) == (
        409,
        community.MOVED,
    )
    assert _refused(hub.sync(None, {"session": "nobody", "since": 0})) == (
        410,
        community.NO_SESSION,
    )
    assert json.loads(hub.status())["online"] == 1


def test_a_poll_session_ends_after_fifteen_quiet_seconds(clock: Clock) -> None:
    hub = community.current()
    first = _data(_poll(1, "감자"))
    second = _data(_poll(2, "고구마"))
    clock.advance(10)
    _data(hub.sync(None, {"session": second["session"], "since": second["v"]}))
    clock.advance(5.0)
    assert json.loads(hub.status())["online"] == 2
    clock.advance(0.5)
    left = _data(hub.sync(None, {"session": second["session"], "since": second["v"]}))
    assert [peer["peer"] for peer in left["left"]] == [first["me"]["peer"]]
    assert left["left"][0]["presence"] == {}
    assert _refused(hub.sync(None, {"session": first["session"], "since": 0})) == (
        410,
        community.NO_SESSION,
    )
    assert hub.snapshot()["expired"] == 1


def test_a_stale_or_foreign_since_gets_everyone_in_joined(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    hub = community.current()
    first = _data(_poll(1, "감자"))
    _data(_poll(2, "고구마"))
    gone = _data(_poll(3, "옥수수"))
    hub.leave(None, {"session": gone["session"]})
    for since in (-1, hub.v + 5, "3", None, True):
        everyone = _data(hub.sync(None, {"session": first["session"], "since": since}))
        assert [peer["name"] for peer in everyone["joined"]] == ["고구마"], since
        assert everyone["left"] == [] and everyone["updated"] == []
    # 떠남 기록이 걷힌 뒤 그보다 옛 번호도 「모두」.
    old = hub.v - 1
    monkeypatch.setattr(community, "LEFT_KEEP_SECONDS", 1.0)
    clock.advance(2)
    everyone = _data(hub.sync(None, {"session": first["session"], "since": old}))
    assert [peer["name"] for peer in everyone["joined"]] == ["고구마"]


def test_leave_is_quiet_for_unknown_sessions() -> None:
    assert _data(community.current().leave(None, {"session": "nobody"})) == {}
    assert _data(community.current().leave(None, {})) == {}


def test_sockets_join_receive_each_other_and_ticks_batch_changes() -> None:
    hub = community.current()

    async def scene() -> None:
        a = await _guest().connect()
        b = await _guest().connect()
        assert a.accepted and b.accepted
        await a.say(join_say("감자", 1))
        welcome_a = a.last("welcome")
        assert welcome_a["peers"] == [] and welcome_a["me"]["name"] == "감자"
        await b.say(join_say("고구마", 2))
        welcome_b = b.last("welcome")
        assert [peer["name"] for peer in welcome_b["peers"]] == ["감자"]
        hub.tick()
        await settle()
        joined = a.last("peers")
        assert [peer["name"] for peer in joined["joined"]] == ["고구마"]
        assert b.says("peers") == []
        for x in (1, 2, 3):
            await a.say({"t": "p", "patch": {"x": x, "y": 9}})
        hub.tick()
        await settle()
        batch = b.says("peers")
        assert len(batch) == 1
        assert batch[0]["updated"][0]["presence"] == {"x": 3, "y": 9}
        assert batch[0]["v"] == hub.v
        assert len(a.says("peers")) == 1, "제 고침은 저에게 오지 않는다"
        hub.tick()
        await settle()
        assert len(b.says("peers")) == 1, "바뀐 것 없으면 안 보낸다"
        await a.say({"t": "p", "patch": {"y": None}})
        await a.say({"t": "p", "patch": {"nm": "사칭", "sid": 9}})
        hub.tick()
        await settle()
        update = b.last("peers")["updated"][0]
        assert update["presence"] == {"x": 3, "sid": welcome_a["me"]["sid"]}
        assert update["name"] == "감자"
        await a.say({"t": "ping"})
        assert a.says()[-1] == {"t": "pong"}
        await a.hang_up(1001)
        hub.tick()
        await settle()
        assert [peer["name"] for peer in b.last("peers")["left"]] == ["감자"]
        await b.stop()
        await a.stop()

    run(scene)
    snapshot = hub.snapshot()
    assert snapshot["closes"]["1001"] == 1 and snapshot["closes"]["1000"] == 1
    assert snapshot["ws"] == 0 and snapshot["peak"] == 2


def test_a_second_socket_of_the_same_person_moves_the_first() -> None:
    hub = community.current()

    async def scene() -> None:
        watcher = await _guest().connect()
        await watcher.say(join_say("구경꾼", 9))
        first = await _guest().connect()
        await first.say(join_say("감자", 1))
        old_peer = first.last("welcome")["me"]["peer"]
        hub.tick()
        await settle()
        second = await _guest().connect()
        await second.say(join_say("감자", 1))
        assert first.says()[-1] == {"t": "moved"}
        assert first.closed == community.CLOSE_MOVED
        assert second.last("welcome")["me"]["peer"] != old_peer
        hub.tick()
        await settle()
        change = watcher.last("peers")
        assert [peer["peer"] for peer in change["left"]] == [old_peer]
        assert [peer["name"] for peer in change["joined"]] == ["감자"]
        for guest in (first, second, watcher):
            await guest.stop()

    run(scene)
    assert hub.snapshot()["closes"]["4002"] == 1


def test_refusals_close_with_4001_and_bad_first_words_too(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(community, "MAX_SESSIONS", 1)
    hub = community.current()

    async def scene() -> None:
        holder = await _guest().connect()
        await holder.say(join_say("감자", 1))
        cases: list[tuple[object, str | None, str]] = [
            (join_say("고구마", 2), None, community.FULL),
            (join_say("a", 3), None, community.NAME_INVALID),
            ({"t": "p", "patch": {}}, None, community.BAD_REQUEST),
            (None, "not json", community.BAD_REQUEST),
            ({"t": "join", "name": "옥수수", "key": "short"}, None, community.BAD_REQUEST),
        ]
        for say, raw, code in cases:
            guest = await _guest().connect()
            await guest.say(say, raw=raw)
            assert guest.last("refuse")["code"] == code, say
            assert guest.closed == community.CLOSE_REFUSED
            await guest.stop()
        await holder.stop()

    run(scene)
    assert hub.snapshot()["closes"]["4001"] == 5


def test_a_socket_that_never_joins_is_closed_after_five_seconds(clock: Clock) -> None:
    hub = community.current()

    async def scene() -> None:
        guest = await _guest().connect()
        clock.advance(community.JOIN_WAIT_SECONDS - 0.1)
        hub.tick()
        await settle()
        assert guest.closed is None
        clock.advance(0.2)
        hub.tick()
        await settle()
        assert guest.closed == community.CLOSE_NORMAL
        await guest.stop()

    run(scene)


def test_patches_past_twelve_a_second_are_dropped_and_oversized_frames_close(
    clock: Clock,
) -> None:
    hub = community.current()

    async def scene() -> None:
        guest = await _guest().connect()
        await guest.say(join_say("감자", 1))
        before = hub.v
        for x in range(20):
            await guest.say({"t": "p", "patch": {"x": x}})
        assert hub.v - before == PATCH_RATE
        huge = "1" + "0" * 400
        clock.advance(1)
        await guest.say(None, raw='{"t":"p","patch":{"sy":[{"i":' + huge + ',"m":"x"}]}}')
        assert guest.closed is None and not guest.done, "큰 정수에도 읽기가 서 있다"
        clock.advance(1)
        await guest.say({"t": "p", "patch": {"big": "가" * 2000}})
        assert guest.closed is None, "합친 presence 상한을 넘는 고침은 버리고 연결은 둔다"
        await guest.say(None, raw=json.dumps({"t": "p", "patch": {"x": "y" * 9000}}))
        assert guest.closed == community.CLOSE_TOO_BIG, "틀 상한을 넘는 말은 그 연결을 닫는다"
        await guest.stop()

    run(scene)
    assert hub.v >= 12
    assert hub.snapshot()["dropped"] == 8 + 1 + 1


def test_a_joined_socket_that_stays_silent_is_closed_and_pings_keep_it(clock: Clock) -> None:
    hub = community.current()

    async def scene() -> None:
        guest = await _guest().connect()
        await guest.say(join_say("감자", 1))
        clock.advance(community.SILENT_SECONDS - 1)
        await guest.say({"t": "ping"})
        clock.advance(community.SILENT_SECONDS - 1)
        hub.tick()
        await settle()
        assert guest.closed is None, "ping 이 오면 말 없는 시간을 새로 센다"
        clock.advance(2)
        hub.tick()
        await settle()
        assert guest.closed == community.CLOSE_POLICY
        await guest.stop()

    run(scene)
    assert json.loads(hub.status())["online"] == 0


def test_one_person_holds_at_most_a_few_open_sockets() -> None:
    hub = community.current()
    held = [hub.open_socket("id:demo-person") for _ in range(community.PERSON_SOCKET_LIMIT)]
    assert all(sock is not None for sock in held)
    assert hub.open_socket("id:demo-person") is None
    assert hub.open_socket("id:demo-other") is not None, "다른 사람은 받는다"
    assert hub.snapshot()["overflow"] == 1
    first = held[0]
    assert first is not None
    first.finish(community.CLOSE_MOVED)
    assert hub.open_socket("id:demo-person") is not None, "닫히는 중인 연결은 세지 않는다"
    assert hub.open_socket(None) is not None, "꺼짐(손잡기 때 사람을 모름)은 전체 상한만"


def _heard(reply: tuple[int, str], into: set[float]) -> None:
    data = _data(reply)
    for peer in [*data["joined"], *data["updated"]]:
        for line in peer["presence"].get("sy", []):
            into.add(line["i"])


def test_coming_back_in_does_not_refill_the_say_and_patch_buckets(clock: Clock) -> None:
    hub = community.current()
    neighbor = _data(_poll(1, "이웃"))
    heard: set[float] = set()
    said = 0
    since = neighbor["v"]
    for cycle in range(10):
        token = _data(_poll(2, "도배"))["session"]
        lines = [{"i": 10_000 + cycle * 3 + n, "m": f"말{cycle}-{n}", "t": 1} for n in range(3)]
        said += len(lines)
        _data(hub.sync(None, {"session": token, "since": 0, "patch": {"v": 1, "sy": lines}}))
        reply = hub.sync(None, {"session": neighbor["session"], "since": since})
        since = _data(reply)["v"]
        _heard(reply, heard)
        clock.advance(0.1)
    # 1초 동안 — 통 셋 + 0.7초마다 하나. 다시 들어와도 통은 사람에게 남는다.
    assert said == 30 and len(heard) <= 4, sorted(heard)
    assert hub.snapshot()["says_dropped"] >= 26
    clock.advance(10)
    first = _data(_poll(3, "고침"))["session"]
    for x in range(PATCH_RATE):
        _data(hub.sync(None, {"session": first, "since": 0, "patch": {"x": x}}))
    again = _data(_poll(3, "고침"))["session"]
    dropped = hub.snapshot()["dropped"]
    for x in range(PATCH_RATE):
        _data(hub.sync(None, {"session": again, "since": 0, "patch": {"x": 100 + x}}))
    assert hub.snapshot()["dropped"] - dropped == PATCH_RATE, "고침 통도 사람에게 남는다"


def test_a_new_session_accepts_lower_say_numbers_from_another_device(clock: Clock) -> None:
    hub = community.current()
    neighbor = _data(_poll(1, "이웃"))
    first = _data(_poll(2, "감자"))["session"]
    _data(
        hub.sync(
            None, {"session": first, "since": 0, "patch": {"sy": [{"i": 9000, "m": "앞", "t": 1}]}}
        )
    )
    clock.advance(5)
    # 시계가 뒤처진 다른 기기 — 번호가 앞 세션의 것보다 작다.
    second = _data(_poll(2, "감자"))["session"]
    _data(
        hub.sync(
            None, {"session": second, "since": 0, "patch": {"sy": [{"i": 10, "m": "뒤", "t": 1}]}}
        )
    )
    heard: set[float] = set()
    _heard(hub.sync(None, {"session": neighbor["session"], "since": 0}), heard)
    assert heard == {10}


def test_a_slow_guest_is_cut_off_and_leaves(clock: Clock) -> None:
    hub = community.current()

    async def scene() -> None:
        slow = await _guest(stall=True).connect()
        await slow.say(join_say("느림보", 1))
        busy = await _guest().connect()
        await busy.say(join_say("바쁨", 2))
        for x in range(community.OUTBOX_LIMIT + 3):
            clock.advance(0.1)
            await busy.say({"t": "p", "patch": {"x": x}})
            hub.tick()
            await settle()
        assert slow.done, "막힌 손님은 끊긴다"
        hub.tick()
        await settle()
        assert busy.last("peers")["left"][0]["name"] == "느림보"
        await busy.stop()
        await slow.stop()

    run(scene)
    assert hub.snapshot()["slow"] == 1


def test_the_switch_off_closes_open_sockets_with_1008_on_the_next_tick(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hub = community.current()

    async def scene() -> None:
        guest = await _guest().connect()
        await guest.say(join_say("감자", 1))
        monkeypatch.setenv(community.COMMUNITY_SWITCH_ENV, " OFF ")
        hub.tick()
        await settle()
        assert guest.closed == community.CLOSE_POLICY
        await guest.stop()

    run(scene)
    assert json.loads(hub.status())["online"] == 0


def test_fellback_joins_and_the_longest_socket_are_counted(clock: Clock) -> None:
    hub = community.current()
    _data(_poll(1, "감자", fellback=True))

    async def scene() -> None:
        guest = await _guest().connect()
        await guest.say(join_say("고구마", 2, fellback=True))
        clock.advance(42)
        assert hub.snapshot()["longest_ws_seconds"] == 42
        await guest.stop()

    run(scene)
    snapshot = hub.snapshot()
    assert snapshot["fellback"] == 2 and snapshot["poll"] == 1
    assert snapshot["longest_ws_seconds"] == 42
    words = json.dumps(snapshot, ensure_ascii=False)
    for secret in (device(1), device(2), "감자", "고구마"):
        assert secret not in words


def test_the_ticker_starts_with_the_first_socket_and_stops_when_the_village_empties() -> None:
    gates: list[asyncio.Future[None]] = []

    async def sleep(seconds: float) -> None:
        assert seconds == community.TICK_SECONDS
        gate: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        gates.append(gate)
        await gate

    async def scene() -> None:
        hub = community.reset(clock=Clock(), sleep=sleep, autotick=True)
        a = await _guest().connect()
        ticker = hub._ticker
        assert ticker is not None and not ticker.done()
        await a.say(join_say("감자", 1))
        b = await _guest().connect()
        assert hub._ticker is ticker, "틱 작업은 하나"
        await b.say(join_say("고구마", 2))
        gates[-1].set_result(None)
        await settle()
        assert [peer["name"] for peer in a.last("peers")["joined"]] == ["고구마"]
        await a.stop()
        await b.stop()
        gates[-1].set_result(None)
        await settle()
        assert ticker.done(), "빈 마을이면 멈춘다"

    run(scene)


# --------------------------------------------------------------------------- 기능 이름표
# 이웃이 낸 이름표 — 허브가 아는 것 · 모르는 것 · 글이 아닌 것이 섞였다.
_LABEL: list[object] = ["delta", "zz", 3, "delta"]


def _unlabeled_view(monkeypatch: pytest.MonkeyPatch, clock: Clock, *, labeled: bool) -> list[str]:
    """이름표 없는 손님 둘(폴링 A · 웹소켓 C)이 받은 글 그대로 — 이웃 둘(폴링 B · 웹소켓 D)이
    이름표를 냈는지만 다르다. 들어옴 · 고침 · 떠남 · 다시 묻기를 한 번씩 지난다."""
    monkeypatch.setattr(community, "secrets", FixedIds())
    hub = community.reset(clock=clock, autotick=False)
    label: dict[str, Any] = {"caps": _LABEL} if labeled else {}
    # 이름표 이웃은 열셋 밖 칸(새 판 화면이 더하는 칸 꼴)도 같은 고침에 싣는다 — 차례(v)는 그대로다.
    extra: dict[str, Any] = {"po": 2, "zz": {"k": 1}} if labeled else {}
    seen: list[str] = []
    first = hub.join_poll(f"dev:{device(1)}", {"name": "감자"})
    seen.append(first[1])
    a = json.loads(first[1])["data"]
    b = json.loads(hub.join_poll(f"dev:{device(2)}", {"name": "고구마", **label})[1])["data"]
    say = [{"i": 1, "m": "안녕 <b>", "t": 0}]
    patch_b = (
        {"v": 1, "po": 1, **extra, "x": 5, "sy": say} if labeled else {"v": 1, "x": 5, "sy": say}
    )
    hub.sync(None, {"session": b["session"], "since": 0, "patch": patch_b})

    async def scene() -> None:
        c = await _guest().connect()
        await c.say(join_say("옥수수", 3))
        d = await _guest().connect()
        await d.say({**join_say("당근", 4), **label})
        hub.tick()
        await settle()
        clock.advance(0.1)
        await d.say({"t": "p", "patch": {"x": 7, **extra, "em": {"i": 1, "k": "wave"}}})
        hub.tick()
        await settle()
        seen.append(hub.sync(None, {"session": a["session"], "since": a["v"]})[1])
        hub.leave(None, {"session": b["session"]})
        await d.stop()
        hub.tick()
        await settle()
        seen.append(hub.sync(None, {"session": a["session"], "since": 0})[1])
        seen.extend(c.texts())
        await c.stop()

    run(scene)
    return seen


_PINNED: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "community" / "hub_unlabeled.json").read_text(
        encoding="utf-8"
    )
)


def _hub_caps(monkeypatch: pytest.MonkeyPatch) -> None:
    """허브가 아는 이름표를 둘로 못박는다 — 허브가 기능을 더 알게 되어도 이 시험들의 글은 그대로."""
    monkeypatch.setattr(community, "CAPS", ("delta", "dm"))


def test_unlabeled_guests_get_the_same_bytes_as_before_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _hub_caps(monkeypatch)
    plain = _unlabeled_view(monkeypatch, Clock(), labeled=False)
    assert plain == _PINNED["hub"]
    assert _unlabeled_view(monkeypatch, Clock(), labeled=True) == _PINNED["hub"], (
        "이웃이 이름표를 내고 열셋 밖 칸을 실어도 이름표 없는 손님이 받는 글은 바이트까지 같다"
    )


def test_a_labeled_guest_gets_the_hub_caps_build_and_peer_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _hub_caps(monkeypatch)
    hub = community.current()
    community.use_build("village-Demo_1.js")
    a = _data(_poll(1, "감자", caps=["dm", "zz", 7, "dm"]))
    assert list(a) == ["session", "instance", "me", "v", "peers", "caps", "build"]
    assert a["caps"] == ["delta", "dm"] and a["build"] == "village-Demo_1.js"
    assert list(a["me"]) == ["peer", "by", "name", "sid", "cp", "presence"]
    assert a["me"]["cp"] == ["dm"], "허브가 아는 것만 · 허브 차례로 · 한 번씩"
    b = _data(_poll(2, "고구마"))
    assert list(b) == ["session", "instance", "me", "v", "peers"]
    assert list(b["me"]) == ["peer", "by", "name", "sid", "presence"]
    assert list(b["peers"][0]) == ["peer", "by", "name", "sid", "presence"]
    v = hub.v

    async def scene() -> None:
        c = await _guest().connect()
        # 바뀐 칸(delta)을 내지 않은 이름표 손님 — 고침도 전부 + cp 로 받는다.
        await c.say({**join_say("옥수수", 3), "caps": ["dm"]})
        welcome = c.last("welcome")
        assert welcome["caps"] == ["delta", "dm"] and welcome["build"] == "village-Demo_1.js"
        assert welcome["me"]["cp"] == ["dm"]
        labels = [(p["name"], p["cp"]) for p in welcome["peers"]]
        assert labels == [("감자", ["dm"]), ("고구마", [])], "이름표 없는 사람은 빈 목록"
        hub.sync(None, {"session": a["session"], "since": 0, "patch": {"x": 2}})
        hub.tick()
        await settle()
        assert [(p["name"], p["cp"]) for p in c.last("peers")["updated"]] == [("감자", ["dm"])]
        seen_a = _data(hub.sync(None, {"session": a["session"], "since": v}))
        assert [(p["name"], p["cp"]) for p in seen_a["joined"]] == [("옥수수", ["dm"])]
        seen_b = hub.sync(None, {"session": b["session"], "since": v})[1]
        assert '"cp"' not in seen_b and '"caps"' not in seen_b and '"build"' not in seen_b
        await c.stop()

    run(scene)


@pytest.mark.parametrize(
    "order", [("delta", "dm", "plain"), ("plain", "dm", "delta"), ("dm", "plain", "delta")]
)
def test_one_tick_draws_each_socket_in_its_own_form(
    monkeypatch: pytest.MonkeyPatch, order: tuple[str, str, str]
) -> None:
    """같은 seen_v 의 바뀐 칸 소켓 · 이름표 소켓 · 이름표 없는 소켓이 한 틱에 받는 peers.

    틱이 나눠 쥐는 것은 사람 목록과 바뀐 칸 글(바뀐 칸 소켓끼리)뿐이라 꼴은 갈래마다다
    (들어온 차례를 바꿔도).
    """
    _hub_caps(monkeypatch)
    hub = community.current()
    a = _data(_poll(1, "감자", caps=["dm"]))
    caps = {"delta": {"caps": ["delta"]}, "dm": {"caps": ["dm"]}, "plain": {}}

    async def scene() -> dict[str, tuple[dict[str, Any], str]]:
        guests = {kind: await _guest().connect() for kind in order}
        for index, kind in enumerate(order, start=3):
            await guests[kind].say({**join_say(f"이웃{index}", index), **caps[kind]})
        hub.tick()
        await settle()
        hub.sync(None, {"session": a["session"], "since": 0, "patch": {"x": 2, "po": 1}})
        hub.tick()
        await settle()
        frames = {kind: (g.last("peers"), g.texts()[-1]) for kind, g in guests.items()}
        for guest in guests.values():
            await guest.stop()
        return frames

    frames = run(scene)
    delta, labeled, plain = frames["delta"][0], frames["dm"][0], frames["plain"][0]
    assert delta["updated"] == [{"peer": a["me"]["peer"], "presence": {"x": 2, "po": 1}}]
    assert [(p["name"], p["cp"], p["presence"]) for p in labeled["updated"]] == [
        ("감자", ["dm"], {"x": 2, "po": 1})
    ]
    assert [list(p) for p in plain["updated"]] == [["peer", "by", "name", "sid", "presence"]]
    assert plain["updated"][0]["presence"] == {"x": 2}, "이름표 없는 손님은 열셋 안 칸만"
    assert '"cp"' not in frames["plain"][1] and '"po"' not in frames["plain"][1]


def test_caps_that_are_not_a_list_count_as_unlabeled(monkeypatch: pytest.MonkeyPatch) -> None:
    _hub_caps(monkeypatch)
    for index, caps in enumerate(("delta", {"delta": True}, None, 3), start=1):
        joined = _data(_poll(index, f"이웃{index}", caps=caps))
        assert list(joined) == ["session", "instance", "me", "v", "peers"], caps
        assert "cp" not in joined["me"]
    empty = _data(_poll(9, "빈표", caps=[]))
    assert empty["caps"] == ["delta", "dm"] and empty["build"] is None
    assert empty["me"]["cp"] == [], "빈 목록도 이름표 손님이다"


def test_a_session_knows_only_the_labels_both_sides_know(monkeypatch: pytest.MonkeyPatch) -> None:
    _hub_caps(monkeypatch)
    hub = community.current()
    _poll(1, "옛판")
    _poll(2, "새판", caps=["delta", "zz"])
    sessions = {session.person.name: session for session in hub._sessions.values()}
    assert not sessions["옛판"].knows("delta"), "이름표 없는 손님은 아무 기능도 모른다"
    assert sessions["새판"].knows("delta")
    assert not sessions["새판"].knows("dm"), "내지 않은 기능"
    assert not sessions["새판"].knows("zz"), "허브가 모르는 기능"


def test_the_build_is_null_until_the_host_names_it_and_a_reset_clears_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert community.build_name() is None
    assert _data(_poll(1, "감자", caps=[]))["build"] is None
    community.use_build("village-Demo_2.js")
    assert _data(_poll(2, "고구마", caps=[]))["build"] == "village-Demo_2.js"
    community.reset(clock=Clock(), autotick=False)
    assert community.build_name() is None
    assert community.CAPS == ("delta", "dm", "play"), "바뀐 칸 · 1:1 · 놀이"


# --------------------------------------------------------------------------- 바뀐 칸만
def _delta_join(name: str, index: int) -> dict[str, Any]:
    return {**join_say(name, index), "caps": ["delta"]}


async def _tick() -> None:
    community.current().tick()
    await settle()


def test_delta_sockets_get_only_the_changed_fields_and_null_for_a_removed_one() -> None:
    hub = community.current()

    async def scene() -> None:
        a, b, u = await _guest().connect(), await _guest().connect(), await _guest().connect()
        await a.say(_delta_join("감자", 1))
        await b.say(_delta_join("고구마", 2))
        await u.say(join_say("옥수수", 3))
        await _tick()
        a_peer = a.last("welcome")["me"]["peer"]
        said = [{"i": 1, "m": "안녕", "t": 0}]
        await a.say({"t": "p", "patch": {"v": 1, "x": 1, "y": 2, "fa": "AAAA", "sy": said}})
        await _tick()
        assert b.last("peers")["updated"] == [
            {"peer": a_peer, "presence": {"v": 1, "x": 1, "y": 2, "fa": "AAAA", "sy": said}}
        ]
        # 게임은 몇 초마다 전부를 다시 보낸다 — 바뀐 x 하나만 나간다.
        await a.say({"t": "p", "patch": {"v": 1, "x": 3, "y": 2, "fa": "AAAA", "sy": said}})
        await _tick()
        assert b.texts()[-1] == (
            f'{{"t":"peers","v":{hub.v},"joined":[],'
            f'"updated":[{{"peer":"{a_peer}","presence":{{"x":3}}}}],"left":[]}}'
        )
        await a.say({"t": "p", "patch": {"sy": None}})
        await _tick()
        assert b.last("peers")["updated"] == [{"peer": a_peer, "presence": {"sy": None}}]
        assert u.last("peers")["updated"][0]["presence"] == {"v": 1, "x": 3, "y": 2, "fa": "AAAA"}
        assert list(u.last("peers")["updated"][0]) == ["peer", "by", "name", "sid", "presence"]
        # 같은 seen_v 의 바뀐 칸 소켓은 한 글을 함께 받는다 — 제 것도 실린다(통로가 거른다).
        assert a.texts()[-1] == b.texts()[-1]
        for guest in (a, b, u):
            await guest.stop()

    run(scene)


def test_a_newcomer_comes_in_whole_and_the_unlabeled_see_only_the_frozen_thirteen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _hub_caps(monkeypatch)
    hub = community.current()

    async def scene() -> None:
        b, u = await _guest().connect(), await _guest().connect()
        await b.say(_delta_join("고구마", 2))
        await u.say(join_say("옥수수", 3))
        await _tick()
        a = await _guest().connect()
        await a.say({**join_say("감자", 1), "caps": ["delta", "dm"]})
        await a.say({"t": "p", "patch": {"po": 1, "v": 1, "x": 4, "zz": [1]}})
        await _tick()
        joined = b.last("peers")["joined"]
        assert [list(p) for p in joined] == [["peer", "by", "name", "sid", "cp", "presence"]]
        assert joined[0]["cp"] == ["delta", "dm"]
        assert joined[0]["presence"] == {"po": 1, "v": 1, "x": 4, "zz": [1]}
        seen = u.last("peers")["joined"][0]["presence"]
        assert list(seen.items()) == [("v", 1), ("x", 4)], "열셋 안 칸만 · 넣은 차례 그대로"
        sent = len(u.says("peers"))
        await a.say({"t": "p", "patch": {"po": 2, "zz": None}})
        await _tick()
        a_peer = a.last("welcome")["me"]["peer"]
        assert b.last("peers")["updated"] == [{"peer": a_peer, "presence": {"po": 2, "zz": None}}]
        assert len(u.says("peers")) == sent, "열셋 밖 칸만 바뀐 고침은 이름표 없는 손님에게 안 감"
        assert len(community.LEGACY_FIELDS) == 13
        for guest in (a, b, u):
            await guest.stop()

    run(scene)
    assert hub.v > 0


def test_a_full_ask_sends_everyone_on_the_next_tick_even_in_a_quiet_village(
    clock: Clock,
) -> None:
    hub = community.current()

    async def scene() -> None:
        a, b = await _guest().connect(), await _guest().connect()
        await a.say(_delta_join("감자", 1))
        await b.say(_delta_join("고구마", 2))
        await b.say({"t": "p", "patch": {"v": 1, "x": 5}})
        await _tick()
        await _tick()
        asked, other = len(a.says("peers")), len(b.says("peers"))
        await a.say({"t": "x", "k": "full"})
        await _tick()
        assert len(a.says("peers")) == asked + 1
        everyone = a.last("peers")
        assert everyone["updated"] == [] and everyone["v"] == hub.v
        whole = {p["name"]: p for p in everyone["joined"]}
        assert sorted(whole) == ["감자", "고구마"], "나도 실린다(통로가 거른다)"
        assert whole["고구마"]["presence"] == {"v": 1, "x": 5}
        assert whole["고구마"]["cp"] == ["delta"]
        assert len(b.says("peers")) == other, "청하지 않은 소켓에는 가지 않는다"
        # 사람마다 10초에 한 번 — 그 사이 청함은 버린다.
        await a.say({"t": "x", "k": "full"})
        await _tick()
        assert len(a.says("peers")) == asked + 1
        clock.advance(community.FULL_GAP_SECONDS)
        await a.say({"t": "x", "k": "full"})
        await _tick()
        assert len(a.says("peers")) == asked + 2
        await a.say({"t": "x", "k": "nope"})
        await a.say({"t": "x"})
        for guest in (a, b):
            await guest.stop()

    run(scene)
    assert hub.snapshot()["dropped"] == 3


def test_poll_sessions_follow_the_same_rule(clock: Clock, monkeypatch: pytest.MonkeyPatch) -> None:
    hub = community.current()
    p = _data(_poll(1, "감자", caps=["delta"]))
    q = _data(_poll(2, "고구마", caps=["delta"]))
    q_peer = q["me"]["peer"]
    first = _data(hub.sync(None, {"session": p["session"], "since": p["v"]}))
    assert [list(x) for x in first["joined"]] == [["peer", "by", "name", "sid", "cp", "presence"]]
    hub.sync(None, {"session": q["session"], "since": 0, "patch": {"v": 1, "x": 5, "y": 6}})
    seen = _data(hub.sync(None, {"session": p["session"], "since": first["v"]}))
    assert seen["updated"] == [{"peer": q_peer, "presence": {"v": 1, "x": 5, "y": 6}}]
    hub.sync(None, {"session": q["session"], "since": 0, "patch": {"x": 7, "y": 6}})
    mine = _data(hub.sync(None, {"session": q["session"], "since": seen["v"]}))
    assert mine["updated"] == [], "폴링 답에는 제 것을 싣지 않는다"
    again = _data(hub.sync(None, {"session": p["session"], "since": seen["v"]}))
    assert again["updated"] == [{"peer": q_peer, "presence": {"x": 7}}]
    whole = _data(hub.sync(None, {"session": p["session"], "since": 0}))
    assert whole["updated"] == [] and [x["name"] for x in whole["joined"]] == ["고구마"]
    assert whole["joined"][0]["presence"] == {"v": 1, "x": 7, "y": 6}
    # 떠남 기록이 걷힌 뒤 그보다 옛 차례도 전부(joined).
    gone = _data(_poll(3, "옥수수", caps=["delta"]))
    old = hub.v
    hub.leave(None, {"session": gone["session"]})
    monkeypatch.setattr(community, "LEFT_KEEP_SECONDS", 1.0)
    clock.advance(2)
    hub.sync(None, {"session": q["session"], "since": 0, "patch": {"x": 8}})
    floor = _data(hub.sync(None, {"session": p["session"], "since": old}))
    assert floor["updated"] == [] and floor["joined"][0]["presence"] == {"v": 1, "x": 8, "y": 6}


def test_everyone_asked_below_the_kept_leavers_is_marked_whole(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """떠남 기록이 걷힌 뒤 전부를 다시 청하면 그 사이 떠난 사람을 `left` 로 낼 수 없다 — 바뀐 칸
    손님에게는 `joined` 가 전체 목록이라는 표지 `whole` 을 준다(통로가 목록에 없는 사람을 걷는다).
    떠남 기록이 다 있으면 `left` 에 실리고 표지는 없다."""
    monkeypatch.setattr(community, "LEFT_KEEP_SECONDS", 1.0)
    hub = community.current()
    p = _data(_poll(1, "감자", caps=["delta"]))
    u = _data(_poll(2, "고구마"))
    gone = _data(_poll(3, "옥수수", caps=["delta"]))

    def sync(who: dict[str, Any], since: int) -> dict[str, Any]:
        return _data(hub.sync(None, {"session": who["session"], "since": since}))

    async def scene() -> None:
        a = await _guest().connect()
        await a.say(_delta_join("당근", 4))
        await _tick()
        v = hub.v
        hub.leave(None, {"session": gone["session"]})
        early = sync(p, 0)
        assert [x["name"] for x in early["left"]] == ["옥수수"] and "whole" not in early
        clock.advance(2)
        sync(u, 0)
        polled = sync(p, 0)
        assert list(polled) == ["instance", "v", "joined", "updated", "left", "whole"]
        assert polled["whole"] is True and polled["left"] == []
        assert sorted(x["name"] for x in polled["joined"]) == ["고구마", "당근"]
        assert sync(p, v)["whole"] is True, "걷은 떠남보다 옛 차례"
        assert "whole" not in sync(p, polled["v"])
        assert list(sync(u, 0)) == ["instance", "v", "joined", "updated", "left"]
        await a.say({"t": "x", "k": "full"})
        await _tick()
        asked = a.last("peers")
        assert asked["whole"] is True and asked["left"] == []
        assert sorted(x["name"] for x in asked["joined"]) == ["감자", "고구마", "당근"]
        await a.stop()

    run(scene)


def _delta_view(monkeypatch: pytest.MonkeyPatch, clock: Clock, *, talk: bool) -> list[str]:
    """바뀐 칸 손님 둘(폴링 A · 웹소켓 C — 이름표 `delta` 하나, ① 판 화면)이 받은 글 그대로.

    들어옴 · 고침 · 지운 칸 · 전부 다시 청함 · 떠남 · 다시 묻기를 한 번씩 지난다. `talk` 이면 이웃
    둘(폴링 B · 웹소켓 D)이 1:1 이름표도 내고 그 사이 서로 말하고 막는다."""
    monkeypatch.setattr(community, "secrets", FixedIds())
    hub = community.reset(clock=clock, autotick=False)
    label = {"caps": ["delta", "dm"] if talk else ["delta"]}
    seen: list[str] = []
    first = hub.join_poll(f"dev:{device(1)}", {"name": "감자", "caps": ["delta"]})
    seen.append(first[1])
    a = json.loads(first[1])["data"]
    b = json.loads(hub.join_poll(f"dev:{device(2)}", {"name": "고구마", **label})[1])["data"]

    def sync_b(patch: dict[str, Any], out: list[dict[str, Any]]) -> None:
        body: dict[str, Any] = {"session": b["session"], "since": 0, "patch": patch}
        assert hub.sync(None, {**body, "out": out} if talk else body)[0] == 200

    async def scene() -> None:
        c = await _guest().connect()
        await c.say(_delta_join("옥수수", 3))
        d = await _guest().connect()
        await d.say({**join_say("당근", 4), **label})
        d_by = d.last("welcome")["me"]["by"]
        sync_b({"v": 1, "x": 5}, [{"t": "x", "i": 1, "k": "dm", "to": d_by, "b": {"m": "안녕"}}])
        await _tick()
        seen.append(hub.sync(None, {"session": a["session"], "since": a["v"]})[1])
        clock.advance(0.1)
        await d.say({"t": "p", "patch": {"x": 7, "po": 2, "sy": [{"i": 1, "m": "말", "t": 0}]}})
        if talk:
            by_b = b["me"]["by"]
            await d.say({"t": "x", "i": 1, "k": "dm", "to": by_b, "b": {"m": "반가워"}})
            await d.say({"t": "x", "i": 2, "k": "blk", "to": by_b, "b": {"on": True}})
        await _tick()
        clock.advance(0.1)
        await d.say({"t": "p", "patch": {"po": None}})
        sync_b({"x": 6}, [{"t": "x", "i": 2, "k": "dm", "to": d_by, "b": {"m": "또"}}])
        await _tick()
        await _tick()
        await c.say({"t": "x", "k": "full"})
        await _tick()
        hub.leave(None, {"session": b["session"]})
        await d.stop()
        await _tick()
        seen.append(hub.sync(None, {"session": a["session"], "since": a["v"]})[1])
        seen.extend(c.texts())
        await c.stop()

    run(scene)
    return seen


_PINNED_DELTA: list[str] = json.loads(
    (Path(__file__).parent / "fixtures" / "community" / "hub_delta.json").read_text(
        encoding="utf-8"
    )
)


def test_delta_only_guests_get_the_same_bytes_as_before_envelopes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """① 판 화면(이름표 `delta` 하나)이 받는 글 — 봉투를 모르는 허브가 주던 것과 바이트까지 같다.

    1:1 · 놀이를 끈 허브(`village`)면 그대로이고, 켠 허브에서는 이웃끼리 말하고 막아도 허브 · 이웃의
    이름표 목록(`caps` · `cp`)에 `dm` · `play` 가 더해지는 것 말고는 같다(이웃이 노는 장면은
    `test_community_rooms.py`)."""
    with monkeypatch.context() as quiet:
        quiet.setenv(community.COMMUNITY_SWITCH_ENV, community.SWITCH_VILLAGE)
        assert _delta_view(quiet, Clock(), talk=False) == _PINNED_DELTA
        assert _delta_view(quiet, Clock(), talk=True) == _PINNED_DELTA
    talked = _delta_view(monkeypatch, Clock(), talk=True)
    sent = community.current().snapshot()["sent"]
    assert sent == {"dm": 2, "blk": 1}, "이웃 사이 말이 실제로 오갔다"
    more = re.compile(r'\["delta","dm"(,"play")?\]')
    assert [more.sub('["delta"]', text) for text in talked] == _PINNED_DELTA
    assert not any('"in":' in text for text in talked)


def test_removed_field_marks_are_kept_only_so_far(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(community, "GONE_KEEP", 2)
    hub = community.current()
    p = _data(_poll(1, "감자", caps=["delta"]))
    q = _data(_poll(2, "고구마", caps=["delta"]))

    def patch(body: dict[str, Any]) -> None:
        clock.advance(0.2)
        _data(hub.sync(None, {"session": q["session"], "since": 0, "patch": body}))

    patch({"x": 1, "k1": 1, "k2": 1, "k3": 1})
    before = hub.v
    patch({"k1": None})
    patch({"k2": None})
    after = hub.v
    patch({"k3": None})
    session = hub._sessions[q["me"]["peer"]]
    assert sorted(k for k in session.marks if k not in session.presence) == ["k2", "k3"]
    recent = _data(hub.sync(None, {"session": p["session"], "since": after}))
    assert recent["updated"] == [{"peer": q["me"]["peer"], "presence": {"k3": None}}]
    older = _data(hub.sync(None, {"session": p["session"], "since": before}))
    assert older["updated"] == [], "걷은 표지보다 옛 차례에서 묻는 손님은 그 사람을 전부로 받는다"
    assert [x["presence"] for x in older["joined"]] == [{"x": 1}]
