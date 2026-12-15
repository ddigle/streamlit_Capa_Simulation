# Purpose: 커뮤니티 봉투 — 1:1 나르기 · 까닭 코드 · 통 · 막기 · 받지 않기 · 받은 줄 한도 · 끄개 값.

"""봉투(`api/community_relay.py`) 시험 — 허브 메서드와 웹소켓 경로를 손 시계 · 손 틱으로 부른다.

- 나르기: 웹소켓은 받는 사람의 틱 묶음 `in` 에만, 폴링은 `sync` 의 `out` · `in`. 빈 `in` 은 칸이
  없다.
- 막힘과 받지 않음은 보낸 사람이 받는 글 전부(틱마다 글 · 통이 비는 때)가 같은지로 본다.
- 막은 목록은 사람 열쇠로 남는다 — 아이디 바꿈 · 다시 들어옴 · 그 아이디를 새로 가진 남.
- 보낸 이 이름 · `by` 는 허브가 확인한 세션의 것뿐이고, 글 · 이름은 로그 · 셈에 없다.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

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
    person_key,
    run,
    settle,
)
from starlette.applications import Starlette

from capa_simulation.api import community, community_relay
from capa_simulation.api.app import ApiHeaders
from capa_simulation.api.community_relay import Letter

R = community_relay
CAPS = Poller.caps


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[Clock]:
    monkeypatch.delenv(community.COMMUNITY_SWITCH_ENV, raising=False)
    ticking = Clock()
    community.reset(clock=ticking, autotick=False)
    yield ticking
    community.reset()


def _guest() -> Guest:
    app = Starlette(routes=community.routes(ApiHeaders))
    return Guest(app, community.SOCKET_PATH, SAME_ORIGIN)


async def _joined(name: str, index: int, caps: list[str] | None = None, **extra: Any) -> Guest:
    guest = await _guest().connect()
    await guest.say({**join_say(name, index), "caps": CAPS if caps is None else caps, **extra})
    return guest


def _by(guest: Guest) -> str:
    return str(guest.last("welcome")["me"]["by"])


async def _tick() -> None:
    community.current().tick()
    await settle()


def _x(i: int, k: str, to: str | None = None, **b: Any) -> dict[str, Any]:
    return {"t": "x", "i": i, "k": k, **({} if to is None else {"to": to}), "b": b}


# --------------------------------------------------------------------------- 나르기
def test_a_socket_dm_reaches_only_its_target_on_the_next_tick() -> None:
    hub = community.current()

    async def scene() -> None:
        a, b, c = await _joined("감자", 1), await _joined("고구마", 2), await _joined("옥수수", 3)
        await _tick()
        counts = [len(guest.texts()) for guest in (a, b, c)]
        await a.say(_x(1, "dm", _by(b), m="둘만의 말"))
        assert [len(guest.texts()) for guest in (a, b, c)] == counts, "틱 전에는 아무것도 안 감"
        await _tick()
        assert a.texts()[counts[0] :] == [
            f'{{"t":"peers","v":{hub.v},"in":[{{"k":"ack","i":1,"ok":true}}]}}'
        ]
        letter = f'{{"k":"dm","from":{{"by":"{_by(a)}","name":"감자"}},"i":1,"m":"둘만의 말"}}'
        assert b.texts()[counts[1] :] == [f'{{"t":"peers","v":{hub.v},"in":[{letter}]}}']
        assert len(c.texts()) == counts[2], "남의 소켓에는 글 하나도 가지 않는다"
        await _tick()
        assert len(b.texts()) == counts[1] + 1, "한 번만"
        # 사람 바뀜과 같은 틱이면 그 묶음 끝 칸 — 틱마다 틀 하나.
        await c.say({"t": "p", "patch": {"x": 1}})
        await b.say(_x(1, "dm", _by(a), m="답"))
        await _tick()
        frame = a.last("peers")
        assert list(frame) == ["t", "v", "joined", "updated", "left", "in"]
        assert frame["updated"][0]["presence"] == {"x": 1}
        assert [item["k"] for item in frame["in"]] == ["dm"]
        assert list(c.last("peers")) == ["t", "v", "joined", "updated", "left"]
        assert len(a.texts()) == counts[0] + 2
        for guest in (a, b, c):
            await guest.stop()

    run(scene)


def test_polls_carry_letters_in_the_sync_body_and_answer() -> None:
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    plain = ["instance", "v", "joined", "updated", "left"]
    assert list(a.answer()) == plain and list(b.answer()) == plain
    assert list(a.answer([])) == plain, "빈 out 이면 in 칸도 없다"
    sent = a.answer([a.letter("dm", b.by, m="안녕")])
    assert list(sent) == [*plain, "in"]
    assert sent["in"] == [{"k": "ack", "i": 1, "ok": True}], "받음 확인은 같은 답에"
    got = b.answer()
    assert got["in"] == [{"k": "dm", "from": {"by": a.by, "name": "감자"}, "i": 1, "m": "안녕"}]
    assert list(b.answer()) == plain


def test_socket_and_poll_guests_talk_to_each_other() -> None:
    p = Poller(1, "감자")

    async def scene() -> None:
        w = await _joined("고구마", 2)
        assert p.dm(_by(w), "폴링에서") == "ok"
        await _tick()
        assert w.last("peers")["in"][0]["m"] == "폴링에서"
        await w.say(_x(1, "dm", p.by, m="소켓에서"))
        assert p.heard() == [("고구마", "소켓에서")]
        await w.stop()

    run(scene)


def test_an_out_list_is_read_up_to_eight() -> None:
    a = Poller(1, "감자")
    hub = community.current()
    before = hub.snapshot()["dropped"]
    got = a.say(*[a.letter("set", dm=True) for _ in range(10)])
    assert [item["i"] for item in got] == list(range(1, R.OUT_LIMIT + 1))
    assert hub.snapshot()["dropped"] - before == 2
    assert a.say({"i": 9, "k": "set", "b": {"dm": False}})[0]["i"] == 9, "넘친 것은 다시 보낸다"
    for odd in ({"k": "dm"}, "x", 3):
        assert "in" not in a.answer(odd), "목록이 아니면 없는 것으로 본다"


# --------------------------------------------------------------------------- 번호 · 꼴 · 크기
def test_a_number_is_taken_once_and_a_new_session_starts_over() -> None:
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    letter = a.letter("dm", b.by, m="한 번")
    assert code_of(a.say(letter)) == "ok"
    assert a.say(letter) == [], "폴링 되보냄 — 답 없이 버린다"
    assert a.say({**letter, "i": 0}) == []
    assert b.heard() == [("감자", "한 번")]
    for i in (None, "2", 2.0, True, -1, 2**53):
        assert a.say({**letter, "i": i}) == [], i
    a.join("감자")
    assert code_of(a.say(letter)) == "ok", "새 세션이면 가장 큰 번호도 새로 선다"
    assert b.heard() == [("감자", "한 번")]


def test_letters_the_hub_or_the_screen_does_not_know_are_dropped_without_an_answer() -> None:
    hub = community.current()
    b = Poller(2, "고구마")
    a = Poller(1, "감자")
    old = Poller(3, "옥수수", caps=["delta"])
    bare = Poller(4, "당근", caps=None)
    before = hub.snapshot()["dropped"]
    for k in ("nope", "full", "inv", None, 3, ["dm"]):
        assert a.say({"i": 1, "k": k, "to": b.by, "b": {"m": "글"}}) == []
    for guest in (old, bare):
        assert guest.say(guest.letter("dm", b.by, m="글")) == []
        assert guest.say(guest.letter("set", dm=True)) == []
    assert a.say({"i": 1, "k": "dm"}, "dm") == [{"k": "ack", "i": 1, "ok": False, "code": "bad"}]  # type: ignore[arg-type]
    assert b.heard() == []
    assert hub.snapshot()["dropped"] - before == 6 + 4 + 1


def test_bad_shapes_and_big_letters_are_refused_by_their_own_codes(clock: Clock) -> None:
    a, b = Poller(1, "감자"), Poller(2, "고구마")

    def code(**fields: Any) -> str:
        a.number += 1
        return code_of(a.say({"t": "x", "i": a.number, "k": "dm", "to": b.by, **fields}))

    odd: list[dict[str, Any]] = [
        {"b": "글"},
        {"b": {}},
        {"b": {"m": 3}},
        {"b": {"m": " \n\u200b "}},
        {"b": {"m": "글", "z": float("inf")}},
        {"b": {"m": "글"}, "to": None},
        {"b": {"m": "글"}, "to": {"by": b.by}},
    ]
    for fields in odd:
        assert code(**fields) == "bad", fields
    clock.advance(5)
    room = R.BODY_BYTES - len('{"m":"글","z":""}'.encode())
    assert code(b={"m": "글", "z": "z" * room}) == "ok"
    assert code(b={"m": "글", "z": "z" * (room + 1)}) == "big"
    assert code(b={"m": "글"}, pad="z" * R.MESSAGE_BYTES) == "big"
    assert len(b.heard()) == 1


def test_a_line_is_cleaned_and_cut_like_public_talk() -> None:
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    assert a.dm(b.by, " <b>\x00안녕‮</b>  ") == "ok"
    assert a.dm(b.by, "가" * 100) == "ok"
    assert [text for _, text in b.heard()] == ["b안녕/b", "가" * 80]


def test_a_failing_handler_answers_bad_and_leaves_no_text_in_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    hub = community.current()
    a, b = Poller(1, "감자"), Poller(2, "고구마")

    def broken(letter: Letter) -> str | None:
        raise RuntimeError(f"{letter.b['m']} {letter.me.person.name} {letter.me.person.key}")

    hub.relay.on("inv", broken, "dm")
    got = a.say(a.letter("inv", b.by, m="새면 안 되는 글"), a.letter("dm", b.by, m="이어지는 글"))
    assert [(item["i"], item.get("code")) for item in got] == [(1, "bad"), (2, None)]
    assert b.heard() == [("감자", "이어지는 글")]

    async def scene() -> None:
        w = await _joined("옥수수", 3)
        await w.say(_x(1, "inv", b.by, m="소켓의 글"))
        await w.say(_x(2, "dm", b.by, m="다음 글"))
        await _tick()
        assert [item["ok"] for item in w.last("peers")["in"]] == [False, True]
        assert w.closed is None, "말 하나가 넘어져도 연결은 선다"
        await w.stop()

    run(scene)
    assert caplog.text.count("RuntimeError") == 2, "종류 이름과 자리는 남는다"
    for secret in ("글", "감자", "고구마", "옥수수", a.by, b.by, device(1), device(3)):
        assert secret not in caplog.text, secret


# --------------------------------------------------------------------------- 받는 사람
def test_gone_old_and_to_myself(clock: Clock) -> None:
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    old = Poller(3, "옥수수", caps=["delta"])
    bare = Poller(4, "당근", caps=None)
    assert a.dm("없는사람") == "gone"
    assert a.dm(a.by) == "gone"
    assert a.dm(old.by) == "old"
    clock.advance(5)
    assert a.dm(bare.by) == "old"
    assert a.dm(b.peer) == "gone", "받는 사람은 peer 가 아니라 by 다"
    b.leave()
    assert a.dm(b.by) == "gone"
    assert "in" not in old.answer() and "in" not in bare.answer()


def test_the_sender_is_only_what_the_hub_checked() -> None:
    a, b, c = Poller(1, "감자"), Poller(2, "고구마"), Poller(3, "옥수수")
    forged = {"by": c.by, "name": "옥수수"}
    letter = a.letter("dm", b.by, m="누구게", **{"from": forged, **forged})
    got = a.say({**letter, "from": forged, **forged, "session": c.session, "key": device(3)})
    assert code_of(got) == "ok"
    assert b.answer()["in"][0]["from"] == {"by": a.by, "name": "감자"}
    # 아이디를 바꿔 들어와도 by 는 그 사람 것이고 이름은 지금 확인한 아이디다.
    a.join("토마토")
    assert a.dm(b.by, "다시") == "ok"
    assert b.answer()["in"][0]["from"] == {"by": a.by, "name": "토마토"}


def test_a_moved_session_takes_its_letters_with_it() -> None:
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    assert a.dm(b.by, "앞 창에") == "ok"
    first = b.session
    b.join("고구마")
    assert b.heard() == [], "끝난 세션의 줄은 새 세션으로 넘어가지 않는다"
    status, text = community.current().sync(None, {"session": first, "since": 0})
    assert status == 409 and "앞 창에" not in text
    assert a.dm(b.by, "새 창에") == "ok"
    assert b.heard() == [("감자", "새 창에")]


# --------------------------------------------------------------------------- 통
def test_dm_and_newcomer_buckets_and_coming_back_does_not_refill(clock: Clock) -> None:
    a = Poller(1, "감자")
    others = [Poller(index, f"이웃{index}") for index in range(2, 10)]
    assert [a.dm(others[0].by) for _ in range(4)] == ["ok", "ok", "ok", "rate"]
    a.join("감자둘")
    assert a.dm(others[0].by) == "rate", "통은 사람에게 있다"
    clock.advance(R.DM_REFILL_SECONDS)
    assert [a.dm(others[0].by) for _ in range(2)] == ["ok", "rate"]
    # 새 상대 — 앞에서 하나를 썼으니 넷이 남았다(다시 들어와도 말하던 사람은 새 상대가 아니다).
    said = []
    for other in others[1:7]:
        clock.advance(1)
        said.append(a.dm(other.by))
    assert said == ["ok", "ok", "ok", "ok", "rate", "rate"]
    assert a.dm(others[1].by) == "ok", "말을 주고받은 사람에게는 이어서 말한다"
    clock.advance(1)
    assert others[6].dm(a.by, "먼저") == "ok"
    assert a.dm(others[6].by, "답") == "ok", "먼저 말을 건 사람에게 답하는 것은 새 상대가 아니다"
    for poller in (a, *others):
        poller.answer()
    clock.advance(R.NEWCOMER_REFILL_SECONDS - 5)
    assert [a.dm(others[5].by), a.dm(others[7].by)] == ["ok", "rate"]


def test_the_slow_link_sends_talks_no_faster_than_the_hub_takes() -> None:
    """느린 연결은 1:1 을 모아 싣는다 — 바깥 틀의 통이 허브 통보다 크거나 빠르면 rate 로 잃는다."""
    root = Path(__file__).resolve().parents[1]
    source = (root / "frontend/src/screens/community/transport.ts").read_text(encoding="utf-8")
    found = {
        name: int(value)
        for name, value in re.findall(r"^export const (DM_\w+) = (\d+)$", source, re.M)
    }
    assert found["DM_BURST"] <= R.DM_BURST
    assert found["DM_REFILL_MS"] > R.DM_REFILL_SECONDS * 1000


def test_going_back_and_forth_keeps_the_people_already_talking(clock: Clock) -> None:
    """다른 화면에 다녀오기를 되풀이해도 이어 오던 두 대화가 새 상대 통에 걸리지 않는다."""
    a, b, c = Poller(1, "감자"), Poller(2, "고구마"), Poller(3, "옥수수")
    assert b.dm(a.by) == c.dm(a.by) == "ok"
    for _ in range(9):
        assert [a.dm(b.by), a.dm(c.by)] == ["ok", "ok"]
        a.leave()
        for _ in range(2):
            clock.advance(5)
            b.answer(), c.answer()
        a.join("감자")


def test_setting_bucket(clock: Clock) -> None:
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    for index in range(5):
        assert code_of(a.say(a.letter("set", dm=bool(index % 2)))) == "ok"
        assert code_of(a.say(a.letter("blk", b.by, on=bool(index % 2)))) == "ok"
    assert code_of(a.say(a.letter("set", dm=True))) == "rate"
    assert code_of(a.say(a.letter("blk", b.by, on=True))) == "rate"
    assert b.dm(a.by) == "ok", "통이 비어 못 바꾼 것은 바뀌지 않았다"
    clock.advance(1)
    assert code_of(a.say(a.letter("blk", b.by, on=True))) == "ok"
    assert b.dm(a.by) == "closed"


# --------------------------------------------------------------------------- 막힘 · 받지 않음
def _sender_view(monkeypatch: pytest.MonkeyPatch, how: str) -> tuple[list[str], list[str]]:
    """보낸 사람(웹소켓 A · 폴링 P)이 받은 글 전부 — 받는 B 가 막았나(`blk`) 받지 않나(`set`)만
    다르다. 말이 오간 뒤 닫히고, 통이 빌 때까지 · 새 상대 통이 빌 때까지 두드린다."""
    monkeypatch.setattr(community, "secrets", FixedIds())
    clock = Clock()
    community.reset(clock=clock, autotick=False)
    others = [Poller(index, f"이웃{index}") for index in range(10, 18)]
    polled: list[str] = []

    async def scene() -> list[str]:
        a, b = await _joined("감자", 1), await _joined("고구마", 2)
        p = Poller(3, "옥수수")
        target, mine = _by(b), [_by(a), p.by]
        assert p.dm(target, "먼저") == "ok"
        await _tick()
        if how == "blk":
            for number, by in enumerate(mine, start=1):
                await b.say(_x(number, "blk", by, on=True))
        else:
            await b.say(_x(1, "set", dm=True))
            await b.say(_x(2, "set", dm=True))
        await _tick()
        number = 0
        for round_ in range(6):
            for _ in range(5):
                number += 1
                await a.say(_x(number, "dm", target, m="말"))
            await _tick()
            out = [p.letter("dm", target, m="말") for _ in range(3)]
            polled.append(json.dumps(p.answer(out), ensure_ascii=False))
            number += 1
            await a.say(_x(number, "dm", others[round_].by, m="새 상대"))
            clock.advance(0.9)
            await _tick()
            for other in others:
                other.answer()
            p.answer()
        assert [m["in"] for m in b.says("peers") if any(i["k"] == "dm" for i in m.get("in", []))]
        assert not any("말" in text for text in b.texts() if '"dm"' in text)
        texts = a.texts()
        for guest in (a, b):
            await guest.stop()
        return texts

    return run(scene), polled


def test_blocked_and_not_receiving_look_the_same_to_the_sender(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    blocked, refused = _sender_view(monkeypatch, "blk"), _sender_view(monkeypatch, "set")
    assert blocked == refused, "글 · 차례 · 틱 · 통이 비는 때까지 같다"
    text = "".join(blocked[0] + blocked[1])
    assert '"code":"closed"' in text and '"code":"rate"' in text


def test_not_receiving_is_set_at_join_and_by_letter(clock: Clock) -> None:
    a = Poller(1, "감자")
    b = Poller(2, "고구마", off={"dm": True, "play": False})
    assert a.dm(b.by) == "closed"
    assert code_of(b.say(b.letter("set", dm=False))) == "ok"
    assert a.dm(b.by) == "ok"
    assert code_of(b.say(b.letter("set", play=True))) == "ok"
    assert a.dm(b.by) == "ok", "적은 칸만 바뀐다"
    for odd in ({}, {"dm": 1}, {"dm": True, "play": "x"}, {"other": True}):
        assert code_of(b.say(b.letter("set", **odd))) == "bad"
    b.join("고구마", off={"dm": True})
    clock.advance(5)
    assert a.dm(b.by) == "closed"
    b.join("고구마")
    assert a.dm(b.by) == "closed", "join 에 칸이 없으면 쥔 것을 그대로 둔다"
    b.join("고구마", off={})
    assert a.dm(b.by) == "ok"


def test_a_block_follows_the_person_through_new_names_and_sessions(clock: Clock) -> None:
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    assert code_of(b.say(b.letter("blk", a.by, on=True))) == "ok"
    assert a.dm(b.by) == "closed"
    a.leave()
    a.join("토마토")
    assert a.dm(b.by) == "closed", "막힌 사람이 나갔다 들어와 아이디를 바꿔도"
    b.leave()
    b.join("고구마둘", blk=["감자"])
    clock.advance(5)
    assert a.dm(b.by) == "closed", "막은 사람이 나갔다 들어와 아이디를 바꿔도"
    # 놓은 아이디를 남이 쓰면 그 남은 막히지 않는다 — 브라우저는 아직 옛 아이디를 보낸다.
    d = Poller(4, "감자")
    b.join("고구마", blk=["감자"])
    assert d.dm(b.by) == "ok"
    assert a.dm(b.by) == "closed"
    # 브라우저가 따라 고친 아이디를 보내도 같은 사람이다 — 그 사이 또 바꿔도.
    b.leave()
    a.join("양파")
    e = Poller(5, "토마토")
    b.join("고구마", blk=["토마토"])
    clock.advance(5)
    assert a.dm(b.by) == "closed"
    assert e.dm(b.by) == "ok"
    # 빈 목록 · 다른 목록은 풀지 않는다(다른 브라우저) — 풀기는 x blk 로만.
    for names in ([], ["당근"]):
        b.join("고구마", blk=names)
        clock.advance(1)
        assert a.dm(b.by) == "closed", names
    assert code_of(b.say(b.letter("blk", a.by, on=False))) == "ok"
    clock.advance(5)
    assert a.dm(b.by) == "ok"


def test_the_name_someone_left_behind_does_not_cover_for_the_next_owner(clock: Clock) -> None:
    """막은 사람이 놓은 아이디를 남이 새로 가졌을 때 — 사람을 골라 막는 말(`to`)은 그 사람을 막고,
    저장한 목록을 다시 맞추는 말(아이디만)은 새 임자를 막지 않으며, 풀기는 지금 그 아이디인
    사람만 푼다."""
    v, x = Poller(1, "감자"), Poller(2, "고구마")
    assert code_of(v.say(v.letter("blk", x.by, n="고구마", on=True))) == "ok"
    x.join("토마토")
    z = Poller(3, "고구마")
    assert code_of(v.say(v.letter("blk", n="고구마", on=True))) == "ok"
    clock.advance(2)
    assert (x.dm(v.by), z.dm(v.by)) == ("closed", "ok"), "다시 맞추는 말"
    assert code_of(v.say(v.letter("blk", z.by, n="고구마", on=True))) == "ok"
    clock.advance(2)
    assert (x.dm(v.by), z.dm(v.by)) == ("closed", "closed"), "골라 막는 말"
    assert code_of(v.say(v.letter("blk", n="고구마", on=False))) == "ok"
    clock.advance(2)
    assert (x.dm(v.by), z.dm(v.by)) == ("closed", "ok"), "새 임자만 푼다"
    assert code_of(v.say(v.letter("blk", x.by, n="토마토", on=False))) == "ok"
    clock.advance(2)
    assert x.dm(v.by) == "ok"


@pytest.mark.parametrize("pointed", [True, False])
def test_freeing_a_name_frees_everyone_held_under_it(clock: Clock, pointed: bool) -> None:
    """막은 사람이 없는 사이 아이디가 남에게 넘어가 둘을 한 아이디로 막았으면 함께 푼다 — 화면의
    막은 목록에는 그 아이디 한 줄뿐이라 하나가 남으면 풀 길이 없다."""
    v, x = Poller(1, "감자"), Poller(2, "고구마")
    assert code_of(v.say(v.letter("blk", x.by, on=True))) == "ok"
    v.leave()
    x.join("토마토")
    z = Poller(3, "고구마")
    v.join("감자")
    assert code_of(v.say(v.letter("blk", z.by, on=True))) == "ok"
    clock.advance(2)
    assert (x.dm(v.by), z.dm(v.by)) == ("closed", "closed")
    to = z.by if pointed else None
    assert code_of(v.say(v.letter("blk", to, n="고구마", on=False))) == "ok"
    clock.advance(2)
    assert (x.dm(v.by), z.dm(v.by)) == ("ok", "ok")


def test_names_not_here_yet_are_blocked_when_they_come_in(clock: Clock) -> None:
    b = Poller(2, "고구마", blk=["감자", "당근", "x", 3, "고구마"])
    c = Poller(3, "당근")
    assert c.dm(b.by) == "closed"
    b.leave()
    a = Poller(1, "감자")
    a.leave()
    a.join("토마토")
    b.join("고구마")
    assert a.dm(b.by) == "closed", "막은 사람이 없는 사이 들어왔다 아이디를 바꿔도"
    assert code_of(b.say(b.letter("blk", n="감자", on=False))) == "ok"
    clock.advance(5)
    assert a.dm(b.by) == "ok", "쥔 옛 아이디로도 푼다"
    assert code_of(b.say(b.letter("blk", n="아직없음", on=True))) == "ok"
    assert Poller(5, "아직없음").dm(b.by) == "closed"


def test_block_letters_out_of_shape_to_myself_and_past_fifty() -> None:
    hub = community.current()
    b = Poller(2, "고구마")
    desk = hub.relay.desk(hub._persons[person_key(2)])
    for fields in ({"on": 1, "n": "감자"}, {"n": "감자"}, {"on": True}, {"on": True, "n": "<b>"}):
        assert code_of(b.say(b.letter("blk", None, **fields))) == "bad"
    assert code_of(b.say(b.letter("blk", "없는by", on=True))) == "gone"
    assert code_of(b.say(b.letter("blk", b.by, on=True))) == "gone"
    assert code_of(b.say(b.letter("blk", "없는by", n="감자", on=True))) == "ok", "없으면 아이디로"
    assert list(desk.blocked) == ["name:감자"]
    b.join("고구마", blk=[f"이웃{index}" for index in range(60)])
    assert len(desk.blocked) == R.BLOCK_LIMIT
    assert "name:감자" not in desk.blocked, "넘치면 이번에 오지 않은 것부터 걷는다"
    assert code_of(b.say(b.letter("blk", n="하나더", on=True))) == "full"
    assert code_of(b.say(b.letter("blk", n="이웃0", on=True))) == "ok", (
        "이미 막은 사람은 그대로 된다"
    )
    assert code_of(b.say(b.letter("blk", n="이웃0", on=False))) == "ok"
    assert code_of(b.say(b.letter("blk", n="하나더", on=True))) == "ok"


def test_blocking_drops_the_lines_still_waiting_from_that_person() -> None:
    a, b, c = Poller(1, "감자"), Poller(2, "고구마"), Poller(3, "옥수수")
    assert a.dm(b.by, "막기 전") == "ok" and c.dm(b.by, "남는 말") == "ok"
    got = b.say(b.letter("blk", a.by, on=True))
    assert [item.get("m") for item in got if item["k"] == "dm"] == ["남는 말"]


def test_block_lists_of_people_away_are_kept_only_so_far(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(R, "HOLDER_LIMIT", 2)
    hub = community.current()
    a = Poller(9, "감자")
    holders = [Poller(index, f"이웃{index}", blk=["감자"]) for index in range(3)]
    talker = Poller(4, "수다", off={"play": True})
    assert [holders[0].dm(a.by) for _ in range(4)] == ["ok", "ok", "ok", "rate"]
    assert talker.dm(a.by) == "ok"
    for leaver in (*holders, talker):
        leaver.leave()
    desks = [hub.relay.desk(hub._persons[person_key(index)]) for index in (0, 1, 2, 4)]
    assert [len(desk.blocked) for desk in desks] == [0, 1, 1, 0], "오래된 사람의 목록부터 걷는다"
    assert desks[3].off == {"play"}, "막은 목록이 없는 사람은 세지 않는다"
    holders[0].join("이웃0", blk=["감자"])
    assert holders[0].dm(a.by) == "rate", "목록이 걷혀도 통은 새로 차지 않는다"
    assert a.dm(holders[0].by) == "closed", "걷힌 뒤에는 join 의 목록으로 다시 맞춘다"
    holders[1].join("이웃1")
    assert a.dm(holders[1].by) == "closed"


def test_an_evicted_person_leaves_nothing_behind(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(community, "PERSON_LIMIT", 2)
    hub = community.current()
    b = Poller(2, "고구마", blk=["감자"])
    by = b.by
    b.leave()
    Poller(3, "옥수수")
    a = Poller(1, "감자")
    assert by not in hub.relay._by and not hub.relay._idle
    assert len(hub.relay._by) == len(hub._persons) == 2
    assert a.dm(by) == "gone"


# --------------------------------------------------------------------------- 받은 줄 한도
def _session(poller: Poller) -> Any:
    return community.current()._sessions[poller.peer]


def test_the_box_keeps_thirty_two_lines_for_thirty_seconds(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(community, "POLL_EXPIRY_SECONDS", 1000.0)
    hub = community.current()
    b = Poller(2, "고구마")
    for number in range(R.BOX_LIMIT + 1):
        hub.relay.push(_session(b), {"k": "dm", "i": number}, clock())
    got = b.answer()["in"]
    assert [item["i"] for item in got] == list(range(1, R.BOX_LIMIT + 1)), "33번째에 첫째가 밀린다"
    hub.relay.push(_session(b), {"k": "dm", "i": 1}, clock())
    clock.advance(R.BOX_SECONDS - 1)
    hub.relay.push(_session(b), {"k": "dm", "i": 2}, clock())
    clock.advance(1)
    assert [item["i"] for item in b.answer()["in"]] == [1, 2], "30초까지는 준다"
    hub.relay.push(_session(b), {"k": "dm", "i": 3}, clock())
    clock.advance(R.BOX_SECONDS + 0.1)
    hub.status()
    assert not _session(b).tray.lines, "묻지 않아도 훑기가 걷는다"
    assert "in" not in b.answer()
    snapshot = hub.snapshot()
    assert (snapshot["box_spilled"], snapshot["box_stale"]) == (1, 1)


def test_a_slot_keeps_only_the_last_sheet_and_acks_push_no_line_out(clock: Clock) -> None:
    hub = community.current()
    b = Poller(2, "고구마")
    hub.relay.push(_session(b), {"k": "room", "n": 1}, clock(), slot="room:1")
    hub.relay.push(_session(b), {"k": "dm", "i": 0}, clock())
    for n in range(2, 50):
        hub.relay.push(_session(b), {"k": "room", "n": n}, clock(), slot="room:1")
    assert [item.get("n", "dm") for item in b.answer()["in"]] == ["dm", 49]
    for number in range(R.BOX_LIMIT):
        hub.relay.push(_session(b), {"k": "dm", "i": number}, clock())
    first = b.say(*[b.letter("set", dm=False) for _ in range(8)])
    assert len(first) == R.BOX_LIMIT and [item["k"] for item in first[:8]] == ["ack"] * 8
    rest = b.answer()["in"]
    assert [item["i"] for item in first[8:] + rest] == list(range(R.BOX_LIMIT)), "남은 것은 다음 답"


def test_a_flood_of_letters_in_one_tick_stops_at_the_ack_limit() -> None:
    hub = community.current()

    async def scene() -> None:
        a = await _joined("감자", 1)
        before = hub.snapshot()["dropped"]
        for number in range(100):
            await a.say(_x(number, "dm", "없음", m="말"))
        assert hub.snapshot()["dropped"] - before == 100 - R.BOX_LIMIT
        await _tick()
        assert len(a.last("peers")["in"]) == R.BOX_LIMIT
        await a.say(_x(100, "set", dm=True))
        await _tick()
        assert a.last("peers")["in"] == [{"k": "ack", "i": 100, "ok": True}]
        await a.stop()

    run(scene)


def _weight(value: Any, seen: set[int]) -> int:
    """물건 하나가 쥔 바이트(같은 물건은 한 번)."""
    if id(value) in seen:
        return 0
    seen.add(id(value))
    size = sys.getsizeof(value)
    if isinstance(value, dict):
        size += sum(_weight(k, seen) + _weight(v, seen) for k, v in value.items())
    elif isinstance(value, (list, tuple, set)) or type(value).__name__ == "deque":
        size += sum(_weight(item, seen) for item in value)
    elif hasattr(value, "__dict__"):
        size += _weight(vars(value), seen)
    return size


def test_sixty_people_talking_to_everyone_stay_inside_the_memory_bounds(clock: Clock) -> None:
    """모두가 모두에게 두드리고 아무도 가져가지 않는 최악 — 줄 · 상대 · 통이 한도 안이고 크기도
    작다."""
    hub = community.current()
    crowd = [
        Poller(index, f"이웃{index:02d}", blk=[f"없는이{n:02d}" for n in range(60)])
        for index in range(community.MAX_SESSIONS)
    ]
    sessions = [_session(poller) for poller in crowd]
    number = 0
    for round_ in range(40):
        clock.advance(0.7)
        for me in sessions:
            me.seen = clock()
        for at, me in enumerate(sessions):
            for step in range(3):
                number += 1
                # 새 상대 통 안에서 — 저마다 이웃 다섯에게 돌아가며.
                to = crowd[(at + 1 + (round_ + step) % 5) % len(crowd)].by
                # 받음 확인은 폴링 답에 바로 나가므로 여기서도 걷는다.
                hub.relay.take(
                    me, {"i": number, "k": "dm", "to": to, "b": {"m": "\U0001f600" * 80}}, clock()
                )
                me.tray.acks.clear()
    snapshot = hub.snapshot()
    assert snapshot["poll"] == community.MAX_SESSIONS and snapshot["box_spilled"] > 0
    assert {len(me.tray.lines) for me in sessions} == {R.BOX_LIMIT}, "모두의 줄이 찼다"
    assert all(len(me.person.desk.partners) <= R.PARTNER_LIMIT for me in sessions)
    assert all(len(me.person.desk.blocked) <= R.BLOCK_LIMIT for me in sessions)
    seen: set[int] = set()
    lines = sum(_weight(me.tray, seen) for me in sessions)
    desks = sum(_weight(me.person.desk, seen) for me in sessions)
    assert lines < 2_000_000 and desks < 1_500_000, (lines, desks)


# --------------------------------------------------------------------------- 끄개 값 · 셈
def test_the_village_value_keeps_the_village_and_turns_letters_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hub = community.current()
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    monkeypatch.setenv(community.COMMUNITY_SWITCH_ENV, " Village ")
    assert community.community_enabled() and not community.relay_enabled()
    for letter in (
        a.letter("dm", b.by, m="말"),
        a.letter("blk", b.by, on=True),
        a.letter("set", dm=True),
    ):
        assert code_of(a.say(letter)) == "off"
    assert b.heard() == []
    late = json.loads(hub.join_poll(f"dev:{device(3)}", {"name": "옥수수", "caps": CAPS})[1])
    assert late["data"]["caps"] == ["delta"] and late["data"]["me"]["cp"] == ["delta"]

    async def scene() -> None:
        w, bare = await _joined("당근", 4), await _guest().connect()
        await bare.say(join_say("양파", 5))
        assert w.last("welcome")["caps"] == ["delta"]
        await w.say(_x(1, "dm", b.by, m="말"))
        await bare.say(_x(1, "dm", b.by, m="말"))
        await _tick()
        ack = {"k": "ack", "i": 1, "ok": False, "code": "off"}
        assert w.last("peers")["in"] == [ack]
        assert not any('"in"' in text for text in bare.texts()), "이름표 없는 손님에게는 답도 없다"
        for guest in (w, bare):
            await guest.stop()

    run(scene)
    assert hub.snapshot()["refused"]["off"] == 4


@pytest.mark.parametrize("value", [None, "", "on", "1", "villages"])
def test_any_other_value_keeps_everything_on(
    monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    if value is not None:
        monkeypatch.setenv(community.COMMUNITY_SWITCH_ENV, value)
    assert community.community_enabled() and community.relay_enabled()
    assert community.hub_caps() == community.CAPS
    monkeypatch.setenv(community.COMMUNITY_SWITCH_ENV, "off")
    assert not community.community_enabled() and not community.relay_enabled()


def test_the_counts_are_numbers_only() -> None:
    hub = community.current()
    a, b = Poller(1, "감자"), Poller(2, "고구마")
    Poller(3, "옥수수", caps=["delta"])
    assert a.dm(b.by, "비밀 말") == "ok" and a.dm("없음") == "gone"
    assert code_of(b.say(b.letter("blk", a.by, on=True))) == "ok" and a.dm(b.by) == "closed"
    snapshot = hub.snapshot()
    assert snapshot["labels"] == {"delta": 3, "dm": 2}
    assert snapshot["sent"] == {"dm": 1, "blk": 1}
    assert {code: n for code, n in snapshot["refused"].items() if n} == {"gone": 1, "closed": 1}
    assert set(snapshot["refused"]) == set(R.REASONS)
    text = json.dumps(snapshot, ensure_ascii=False)
    for secret in ("비밀", "감자", "고구마", a.by, b.by, device(1)):
        assert secret not in text
    for held in (_session(a).tray, _session(b).person.desk, R.Tray()):
        assert "감자" not in repr(held), "거푸집 repr 에도 글 · 이름이 없다"


def test_a_new_kind_is_attached_with_its_label() -> None:
    """놀이가 붙는 자리 — `k` 하나와 그 기능 이름. 막힘 · 받지 않음 판정은 1:1 과 같은 자리다."""
    hub = community.current()

    def invite(letter: Letter) -> str | None:
        target = hub.relay.reach(letter.me, letter.to, "dm")
        if isinstance(target, str):
            return target
        item = {"k": "asked", "from": {"by": letter.me.person.by}, "g": letter.b["g"]}
        hub.relay.push(target, item, letter.now, sender=letter.me.person.key)
        return None

    a, b = Poller(1, "감자"), Poller(2, "고구마")
    assert a.say(a.letter("inv", b.by, g="om")) == []
    hub.relay.on("inv", invite, "play")
    assert a.say(a.letter("inv", b.by, g="om")) == [], "그 이름표를 내지 않은 화면"
    hub.relay.on("inv", invite, "dm")
    assert code_of(a.say(a.letter("inv", b.by, g="om"))) == "ok"
    assert b.answer()["in"] == [{"k": "asked", "from": {"by": a.by}, "g": "om"}]
    assert code_of(b.say(b.letter("blk", a.by, on=True))) == "ok"
    assert code_of(a.say(a.letter("inv", b.by, g="om"))) == "closed"
