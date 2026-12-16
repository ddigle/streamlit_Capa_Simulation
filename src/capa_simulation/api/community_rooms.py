# Purpose: 커뮤니티 놀이 방 — 청하기 · 판 자리 · 끊김 기다림 · 다시 하기 · 보상 번호의 상태와 규칙.

"""놀이 방(새 서버 커뮤니티만). 사람 · 세션의 오고감은 `api/community.py`, 말 나르기 · 막힘 · 받지
않기는 `api/community_relay.py`, 한 판의 판정은 `api/community_games.py` 가 맡고, 이 모듈은 누가
누구와 어느 판에 앉았나와 그 때만 맡는다. 시계는 부르는 쪽이 준다(`now`). 난수(`below`)와 번호
짓기(`mint`)는 갈아 끼울 수 있다.

**손님 → 허브**(봉투의 `k` — 이름표 `play` 를 낸 화면만)

| k | 몸 | 하는 일 |
|---|---|---|
| `inv` | `to` · `b{g}` | 놀이 청하기(`g` — `om` · `rp` · `ho` · `sh`) |
| `ans` | `b{ask, yes}` | 받은 청하기에 답 — 참이면 판이 선다 |
| `cxl` | `b{ask}` | 내가 보낸 청하기를 거둠 |
| `mv` | `b{tb, n, …}` | 한 수 — `n` 은 손님이 본 판 번호, 놀이마다의 몸은 `community_games` |
| `re` | `b{tb}` | 다시 하기 — 둘 다 누르면 같은 놀이 새 판(먼저 하는 쪽이 바뀜) |
| `bye` | `b{tb}` | 자리에서 일어남 — 두는 중이면 기권이다 |
| `look` | — | 지금 앉은 판을 다시 줌 |

**허브 → 손님**(`in` 목록의 원소 — 번호 `ask` · `tb` · `rw` 는 무작위 글이라 서버가 다시 떠도 겹치지
않는다)

- `{k:"asked", ask, from:{by, name}, g, ms}` — 청하기를 받음. 청한 사람에게도 `from` 자리에
  `to:{by, name}` 를 둔 같은 말이 간다(거둘 번호와 남은 시간). `ms` 는 보여 주는 남은 시간이다.
- `{k:"ask_end", ask, why}` — 청하기가 끝남. 하나가 두 쪽에(마을에 있는 쪽에만) 한 번씩 간다.
  `why` 는 `yes` 받음 · `no` 거절 · `late` 답 없음 · `cxl` 거둠 · `gone` 한쪽이 마을을 떠남 ·
  `busy` 한쪽이 다른 판에 앉음 · `full` 판이 다 참.
- `{k:"room", tb, seats, g, n, me, turn, ms, st, done, away, again, rw?}` — 사건이 아니라 매번 판
  전체다. 아직 못 준 앞 장은 갈아 끼워 판마다 마지막 한 장만 간다. `g` 부터 `done` 까지는
  `community_games.view` 그대로다.
  - `seats` — 자리 0 · 1 의 `{by, name}`. 자리 0 이 청한 사람이다.
  - `away` — 상대의 끊김을 기다리는 남은 ms(끝난 판이면 다시 하기의 남은 ms), 끊기지 않았으면 null.
  - `again` — 다시 하기 `{ms, did}`(남은 ms · 자리마다 눌렀나). 두는 중이거나 상대가 아주 떠났으면
    null.
  - `rw` — 보상 번호. 보상을 받는 이긴 사람의 장에만, 그 판이 끝난 뒤 모든 장에 있다.
- `{k:"room", tb:null}` — `look` 의 답: 앉은 판이 없다.

**까닭 코드**(봉투의 것 + 놀이)

- `busy` — 내가 또는 상대가 두는 중 · 내가 보낸 청하기가 걸려 있음 · 상대가 받은 청하기가
  `ASKED_LIMIT` 개.
- `away` — 상대가 자리 비움(presence `aw` 가 1).
- `rate` — 통이 비었거나, 거절한 상대에게 `COOL_SECONDS` 안에 다시 청함.
- `full` — 두는 판이 `ROOM_LIMIT` 개(청할 때 · 받을 때 · 다시 할 때 본다).
- `late` — 이미 끝난 청하기 · 내 것이 아닌 청하기 · 걷힌 판 · 지난 차례 · 때를 넘긴 다시 하기.
- `turn` — 낼 차례가 아님 · 두는 중인 판의 다시 하기.

청하기를 보는 차례는 꼴 → 청하기 통 → 내가 바쁨 → `gone` · `old` · `closed` → 거절 식힘 → `away`
→ 상대가 바쁨 → `full` 이다. 막힘과 받지 않음은 `Relay.reach` 의 `closed` 하나라 막힌 사람은 그 뒤
사정(자리 비움 · 두는 중)도 알 수 없다.

**청하기** — 보낸 것은 한 사람에 하나, 받은 것은 셋까지. 보여 주는 `ASK_SECONDS` 에 놀이와 같은 여유
(`GRACE_SECONDS`)를 더 기다린다. 서로 청하면 청하기 둘이 따로 서고 먼저 받은 쪽이 판을 연다 — 판이
서면 두 사람의 나머지 청하기(보낸 것 · 받은 것)는 모두 끝난다. 어느 쪽이든 마을을 떠나면(다른 창으로
옮겨도) 끝난다. 청한 뒤 그 상대를 막았으면 상대가 받아도 판이 서지 않는다. 끝난 판의 다시 하기도
같다 — 어느 쪽이든 누르면 막은 쪽이 그 자리에서 일어난 것으로 친다(막힌 쪽이 막혔음을 알 수 없다).

**판** — 한 사람은 판 하나에만 앉는다. 끝난 판은 걷힐 때까지(`KEEP_SECONDS` — 끊긴 사람이 있으면
그 사람을 기다리는 시간까지) 남지만 바쁨으로 치지 않고, 새 판에 앉으면 저절로 일어난다. 상한
`ROOM_LIMIT` 은 두는 중인 판으로 세며, 끝난 판은 새 판이 설 자리가 모자라면 오래된 것부터 걷는다.
둘 다 일어나면 바로 걷힌다.

**끊김** — 두는 중에 세션이 끝나면 자리는 남고 차례 시계가 멈춘다. 같은 사람이(다른 창이든 새
통로든 · 아이디를 바꿨든) 다시 들면 이어 가고 새 세션에 판을 보낸다. 한 판에서 끊겨 있던 시간을
자리마다 더해 `AWAY_SECONDS` 를 넘기면 상대가 이긴다(`quit` — 둘 다 넘겼으면 먼저 넘긴 쪽이 진다).
다녀올 때마다 새로 세지 않는 것은 짧은 끊김을 되풀이해 시계를 끝없이 멈추지 못하게 하려는 것이고,
다시 하기로 선 판은 0 에서 센다. 놀이를 모르는 화면으로 들어오면 아직 안 온 것으로 보고, 그 화면이
들락거려도 기다림은 첫 끊김부터 센다.

**보상** — 허브는 줄 판인지만 정한다(액수는 게임). 끝까지 가서 이긴 판(`community_games.pays`)만,
사람마다 지난 24시간에 `PAID_WINS` 번 · 같은 상대에게서 `PAID_SAME` 번까지다.

**켜짐** — 봉투가 꺼지면(끄개 값 `off` · `village`) 훑기가 판 · 청하기를 말없이 모두 걷는다.

**남기지 않는 것** — 이름 · 둔 수 · 숨긴 값은 로그 · 셈 · 파일에 쓰지 않고, 펼치기 전 숨긴 값은
어느 장에도 없다. 셈(`snapshot`)은 두는 판 · 걸린 청하기의 수뿐이다.
"""

from __future__ import annotations

import secrets
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from capa_simulation.api import community_games as games
from capa_simulation.api.community_relay import (
    AWAY,
    BAD,
    BUSY,
    FULL,
    LATE,
    PLAY,
    RATE,
    TURN,
    Letter,
    Relay,
)
from capa_simulation.api.community_rules import Bucket

if TYPE_CHECKING:
    from capa_simulation.api.community import _Person, _Session

# 두는 중인 판 수 — 마을 상한의 절반(한 사람이 판 하나).
ROOM_LIMIT: Final = 30
ASKED_LIMIT: Final = 3
ASK_SECONDS: Final = 15
COOL_SECONDS: Final = 60.0
AWAY_SECONDS: Final = 30.0
# 걷기는 다시 하기(+ 여유)보다 늦다.
AGAIN_SECONDS: Final = 20
KEEP_SECONDS: Final = 25.0

PLAY_BURST: Final = 6
PLAY_RATE: Final = 3
ASK_BURST: Final = 3
ASK_REFILL_SECONDS: Final = 20.0

DAY_SECONDS: Final = 86400.0
PAID_WINS: Final = 6
PAID_SAME: Final = 2

# 자리 비움을 알리는 presence 칸 — 게임이 탭을 숨길 때 1 로 둔다.
AWAY_FIELD: Final = "aw"

# 청하기가 끝난 까닭(모듈 설명) — 나머지는 까닭 코드와 같은 낱말이다.
YES: Final = "yes"
NO: Final = "no"
CANCELLED: Final = "cxl"
GONE: Final = "gone"


@dataclass(eq=False, repr=False)
class _Ask:
    id: str
    g: str
    frm: _Person
    to: _Person
    # 보여 주는 시간이 끝나는 때
    due: float


@dataclass(eq=False, repr=False)
class _Room:
    tb: str
    seats: tuple[_Person, _Person]
    game: games.Game
    # 자리마다 끊긴 때(있으면 None) · 이 판에서 앞서 끊겨 있던 초 · 아주 떠난 자리 · 다시 하기를
    # 누른 자리
    away: list[float | None] = field(default_factory=lambda: [None, None])
    spent: list[float] = field(default_factory=lambda: [0.0, 0.0])
    out: set[int] = field(default_factory=set)
    again: set[int] = field(default_factory=set)
    ended: float | None = None
    rw: str | None = None

    @property
    def live(self) -> bool:
        return self.game.done is None

    @property
    def slot(self) -> str:
        return f"room:{self.tb}"

    def seat_of(self, person: _Person) -> int:
        return 0 if self.seats[0] is person else 1

    def waits(self, seat: int) -> float | None:
        """두는 판에서 끊긴 그 자리를 기다리는 끝(끊기지 않았으면 None)."""
        left_at = self.away[seat]
        return None if left_at is None else left_at + AWAY_SECONDS - self.spent[seat]


@dataclass(eq=False, repr=False)
class Player:
    """사람 몫 — 통 둘 · 앉은 판 · 보낸 청하기 · 받은 청하기 · 거절한 상대(사람 열쇠 → 식는 때) ·
    보상받은 이김(때 · 상대 사람 열쇠). 다시 들어와도 이어지고 사람과 함께 걷힌다."""

    moves: Bucket = field(default_factory=lambda: Bucket(PLAY_BURST, PLAY_RATE))
    asks: Bucket = field(default_factory=lambda: Bucket(ASK_BURST, 1 / ASK_REFILL_SECONDS))
    room: _Room | None = None
    sent: _Ask | None = None
    got: dict[str, _Ask] = field(default_factory=dict)
    cool: dict[str, float] = field(default_factory=dict)
    wins: deque[tuple[float, str]] = field(default_factory=deque)

    @property
    def playing(self) -> bool:
        return self.room is not None and self.room.live


def _card(person: _Person) -> dict[str, Any]:
    return {"by": person.by, "name": person.name}


def _left(due: float, now: float) -> int:
    """보여 주는 남은 시간(ms)."""
    return max(0, round((due - now) * 1000))


def _is_away(session: _Session) -> bool:
    value = session.presence.get(AWAY_FIELD)
    return type(value) is int and value == 1


def _mint() -> str:
    return secrets.token_hex(6)


class Rooms:
    """놀이 방(모듈 설명). 허브가 세션의 오고감(`enter` · `leave`) · 사람 걷기(`forget`) · 훑기
    (`sweep`) · 끄기(`close`)에서 부르고, 손님 말은 봉투가 부른다."""

    def __init__(
        self,
        relay: Relay,
        *,
        enabled: Callable[[], bool],
        failed: Callable[[str, BaseException], None],
        below: games.Below = secrets.randbelow,
        mint: Callable[[], str] = _mint,
    ) -> None:
        self._relay = relay
        self._enabled = enabled
        self._failed = failed
        self.below = below
        self.mint = mint
        # 선 차례대로다(오래된 것부터).
        self._rooms: dict[str, _Room] = {}
        self._asks: dict[str, _Ask] = {}
        for kind, handler in (
            ("inv", self._inv),
            ("ans", self._ans),
            ("cxl", self._cxl),
            ("mv", self._mv),
            ("re", self._re),
            ("bye", self._bye),
            ("look", self._look),
        ):
            relay.on(kind, handler, PLAY)

    # ----------------------------------------------------------------- 사람 · 세션(허브가 부른다)
    def enter(self, session: _Session, now: float) -> None:
        """새 세션이 섰다 — 앉은 판이 있으면 이어 가고 판을 다시 보낸다. 기다림을 이미 넘긴 판이
        되살아나지 않게 시간을 먼저 매긴다."""
        player = session.person.player
        if player is None or player.room is None or not session.knows(PLAY):
            return
        room = player.room
        self._tend(room, now)
        if player.room is not room:
            return
        seat = room.seat_of(session.person)
        left_at = room.away[seat]
        if left_at is not None:
            room.spent[seat] += now - left_at
            room.away[seat] = None
        both = all(left_at is None for left_at in room.away)
        self._set(room, games.resume(room.game, now) if both else room.game, now)

    def leave(self, session: _Session, now: float) -> None:
        """세션이 끝났다 — 청하기는 바로 끝나고 앉은 자리는 비움으로 둔다. 이미 넘긴 차례가 멈춰
        되살아나지 않게 시간 넘김을 먼저 매긴다."""
        person = session.person
        player = person.player
        if player is None:
            return
        self._end_asks(player, GONE, now)
        room = player.room
        if room is None:
            return
        self._tend(room, now)
        if player.room is not room:
            return
        seat = room.seat_of(person)
        if room.away[seat] is not None:
            # 놀이를 모르는 화면이 왔다 간 것 — 기다림은 첫 끊김부터다.
            return
        room.away[seat] = now
        room.again.discard(seat)
        self._set(room, games.pause(room.game, now), now)

    def forget(self, person: _Person, now: float) -> None:
        """허브가 사람을 내보냈다 — 기다리던 자리도 놓는다."""
        if person.player is not None and person.player.room is not None:
            self._step_out(person.player.room, person, now)
        person.player = None

    def sweep(self, now: float) -> None:
        """만료 · 시간 넘김 · 끊김 기다림 · 끝난 판을 본다. 한 판이 넘어지면 그 판만 걷는다."""
        if not self._enabled():
            self.close()
            return
        self._lapse(now)
        for room in list(self._rooms.values()):
            try:
                self._tend(room, now)
            except Exception as error:  # noqa: BLE001 — 판 하나가 넘어져도 마을은 선다
                self._failed("놀이", error)
                self._clear(room)

    def close(self) -> None:
        """판 · 청하기를 말없이 모두 걷는다."""
        for room in list(self._rooms.values()):
            self._clear(room)
        for ask in list(self._asks.values()):
            self._take_down(ask)

    @staticmethod
    def player(person: _Person) -> Player:
        """그 사람의 사람 몫(없으면 세운다)."""
        if person.player is None:
            person.player = Player()
        return person.player

    # ----------------------------------------------------------------- 청하기
    def _inv(self, letter: Letter) -> str | None:
        me, now, g = letter.me, letter.now, letter.b.get("g")
        if not isinstance(g, str) or g not in games.GAMES or not isinstance(letter.to, str):
            return BAD
        mine = self.player(me.person)
        if not mine.asks.take(now):
            return RATE
        self._lapse(now)
        if mine.playing or mine.sent is not None:
            return BUSY
        target = self._relay.reach(me, letter.to, PLAY)
        if isinstance(target, str):
            return target
        mine.cool = {key: until for key, until in mine.cool.items() if until > now}
        if target.person.key in mine.cool:
            return RATE
        if _is_away(target):
            return AWAY
        theirs = self.player(target.person)
        if theirs.playing or len(theirs.got) >= ASKED_LIMIT:
            return BUSY
        if self._full():
            return FULL
        ask = _Ask(self.mint(), g, me.person, target.person, now + ASK_SECONDS)
        self._asks[ask.id] = theirs.got[ask.id] = mine.sent = ask
        head, tail = {"k": "asked", "ask": ask.id}, {"g": g, "ms": _left(ask.due, now)}
        asked = {**head, "from": _card(ask.frm), **tail}
        self._tell(ask.to, asked, now, sender=ask.frm.key)
        self._tell(ask.frm, {**head, "to": _card(ask.to), **tail}, now)
        return None

    def _ans(self, letter: Letter) -> str | None:
        me, now = letter.me, letter.now
        number, yes = letter.b.get("ask"), letter.b.get("yes")
        if not isinstance(number, str) or not isinstance(yes, bool):
            return BAD
        mine = self.player(me.person)
        if not mine.moves.take(now):
            return RATE
        self._lapse(now)
        ask = mine.got.get(number)
        if ask is None:
            return LATE
        if not yes:
            self.player(ask.frm).cool[me.person.key] = now + COOL_SECONDS
            self._end(ask, NO, now)
            return None
        if self._relay.blocks(ask.frm, me.person):
            self._end(ask, CANCELLED, now)
            return LATE
        if self._full():
            self._end(ask, FULL, now)
            return FULL
        self._open(ask, now)
        return None

    def _cxl(self, letter: Letter) -> str | None:
        number, now = letter.b.get("ask"), letter.now
        if not isinstance(number, str):
            return BAD
        mine = self.player(letter.me.person)
        if not mine.moves.take(now):
            return RATE
        self._lapse(now)
        if mine.sent is None or mine.sent.id != number:
            return LATE
        self._end(mine.sent, CANCELLED, now)
        return None

    def _lapse(self, now: float) -> None:
        """답 없이 때를 넘긴 청하기를 끝낸다."""
        for ask in list(self._asks.values()):
            if now >= ask.due + games.GRACE_SECONDS:
                self._end(ask, LATE, now)

    def _end(self, ask: _Ask, why: str, now: float) -> None:
        self._take_down(ask)
        for person in (ask.frm, ask.to):
            self._tell(person, {"k": "ask_end", "ask": ask.id, "why": why}, now)

    def _end_asks(self, player: Player, why: str, now: float) -> None:
        """그 사람이 보낸 것 · 받은 것을 모두 끝낸다."""
        sent = () if player.sent is None else (player.sent,)
        for ask in (*sent, *player.got.values()):
            self._end(ask, why, now)

    def _take_down(self, ask: _Ask) -> None:
        self._asks.pop(ask.id, None)
        self.player(ask.frm).sent = None
        self.player(ask.to).got.pop(ask.id, None)

    # ----------------------------------------------------------------- 판에서 온 말
    def _mv(self, letter: Letter) -> str | None:
        room = self._mine(letter)
        if isinstance(room, str):
            return room
        seat, now = room.seat_of(letter.me.person), letter.now
        moved = games.move(room.game, seat, letter.b.get("n"), letter.b, now)
        if moved.problem is not None:
            return moved.problem
        self._set(room, moved.game, now)
        return None

    def _re(self, letter: Letter) -> str | None:
        room = self._mine(letter)
        if isinstance(room, str):
            return room
        now = letter.now
        if room.ended is None:
            return TURN
        if room.out or now >= room.ended + AGAIN_SECONDS + games.GRACE_SECONDS:
            return LATE
        seat = room.seat_of(letter.me.person)
        for holder, rival in (room.seats, room.seats[::-1]):
            if self._relay.blocks(holder, rival):
                self._step_out(room, holder, now)
                return LATE
        if 1 - seat not in room.again:
            room.again.add(seat)
            self._set(room, room.game, now)
            return None
        if self._full():
            return FULL
        for person in room.seats:
            self._end_asks(self.player(person), BUSY, now)
        room.again, room.ended, room.rw, room.spent = set(), None, None, [0.0, 0.0]
        self._set(room, games.rematch(room.game, now, self.below), now)
        return None

    def _bye(self, letter: Letter) -> str | None:
        room = self._mine(letter)
        if isinstance(room, str):
            return room
        if room.live:
            # 일어난 뒤에 앞 장이 닿아 판이 다시 열려 보이지 않게(끝난 판의 장은 보상 번호를 품을 수
            # 있어 그대로 간다).
            self._relay.withdraw(letter.me, room.slot)
        self._step_out(room, letter.me.person, letter.now)
        return None

    def _look(self, letter: Letter) -> str | None:
        person, now = letter.me.person, letter.now
        player = self.player(person)
        if not player.moves.take(now):
            return RATE
        if player.room is not None:
            self._tend(player.room, now)
        if player.room is None:
            self._tell(person, {"k": "room", "tb": None}, now)
        else:
            self._show(player.room, person, now)
        return None

    def _mine(self, letter: Letter) -> _Room | str:
        """손님이 적은 판이 그 사람이 지금 앉은 판이면 시간을 먼저 매긴 그 판, 아니면 까닭 코드."""
        tb, now = letter.b.get("tb"), letter.now
        if not isinstance(tb, str):
            return BAD
        player = self.player(letter.me.person)
        if not player.moves.take(now):
            return RATE
        room = player.room
        if room is None or room.tb != tb:
            return LATE
        self._tend(room, now)
        return room if player.room is room else LATE

    # ----------------------------------------------------------------- 판
    def _full(self) -> bool:
        return sum(room.live for room in self._rooms.values()) >= ROOM_LIMIT

    def _open(self, ask: _Ask, now: float) -> None:
        """청하기를 받아 판을 세운다 — 두 사람의 나머지 청하기를 끝내고 앉아 있던 끝난 판에서
        일어난다."""
        self._end(ask, YES, now)
        seats = (ask.frm, ask.to)
        for person in seats:
            player = self.player(person)
            self._end_asks(player, BUSY, now)
            if player.room is not None:
                self._step_out(player.room, person, now)
        ended = [room for room in self._rooms.values() if not room.live]
        for room in ended[: max(0, len(self._rooms) - ROOM_LIMIT + 1)]:
            self._clear(room)
        room = _Room(self.mint(), seats, games.start(ask.g, now, self.below))
        self._rooms[room.tb] = room
        for person in seats:
            self.player(person).room = room
            self._show(room, person, now)

    def _tend(self, room: _Room, now: float) -> None:
        """시간이 바꾸는 것 — 차례 넘김 · 끊긴 채 기다림이 끝남 · 끝난 판 걷기."""
        game, ended = games.expire(room.game, now), now
        ends = [(end, seat) for seat in (0, 1) if (end := room.waits(seat)) is not None]
        if game.done is None and ends and now >= min(ends)[0]:
            # 마을이 비면 훑기가 멎는다 — 알아챈 때가 아니라 기다림이 다한 때에 끝난 것이다.
            ended, seat = min(ends)
            game = games.resign(game, seat)
        if game is not room.game:
            self._set(room, game, now, ended)
        if room.ended is None:
            return
        # 끊긴 사람이 기다림 안에 돌아오면 끝난 판(보상 번호)을 보게.
        slack = AWAY_SECONDS + games.GRACE_SECONDS
        backs = [left_at + slack for left_at in room.away if left_at is not None]
        if now >= max([room.ended + KEEP_SECONDS, *backs]):
            self._clear(room)

    def _step_out(self, room: _Room, person: _Person, now: float) -> None:
        """자리에서 아주 일어난다 — 두는 중이면 기권이고, 둘 다 일어나면 판을 걷는다."""
        seat = room.seat_of(person)
        room.out.add(seat)
        room.away[seat] = None
        room.again.clear()
        self.player(person).room = None
        if len(room.out) == len(room.seats):
            self._clear(room)
        else:
            self._set(room, games.resign(room.game, seat), now)

    def _clear(self, room: _Room) -> None:
        self._rooms.pop(room.tb, None)
        for person in room.seats:
            if person.player is not None and person.player.room is room:
                person.player.room = None

    def _set(self, room: _Room, game: games.Game, now: float, ended: float | None = None) -> None:
        """판이 바뀌었다 — 놀이판은 그대로고 자리 쪽만 바뀌었어도 판 번호를 올려 둘에게 보낸다.
        `ended` 는 끝난 때(없으면 `now`)다."""
        room.game = games.touch(game) if game is room.game else game
        if not room.live and room.ended is None:
            room.ended = now if ended is None else ended
            room.rw = self._reward(room, now)
        for seat, person in enumerate(room.seats):
            if seat not in room.out:
                self._show(room, person, now)

    def _reward(self, room: _Room, now: float) -> str | None:
        """방금 끝난 판의 보상 번호 — 줄 판이 아니거나 한도를 넘으면 None."""
        done = room.game.done
        if done is None or done.win is None or not games.pays(room.game):
            return None
        wins = self.player(room.seats[done.win]).wins
        loser = room.seats[1 - done.win].key
        while wins and now - wins[0][0] >= DAY_SECONDS:
            wins.popleft()
        if len(wins) >= PAID_WINS or sum(key == loser for _, key in wins) >= PAID_SAME:
            return None
        wins.append((now, loser))
        return self.mint()

    # ----------------------------------------------------------------- 보내기
    def _tell(
        self,
        person: _Person,
        item: Mapping[str, Any],
        now: float,
        *,
        slot: str | None = None,
        sender: str | None = None,
    ) -> None:
        """그 사람의 지금 세션에 — 마을에 없거나 놀이를 모르는 화면이면 보내지 않는다."""
        session = person.session
        if session is not None and session.knows(PLAY):
            self._relay.push(session, item, now, slot=slot, sender=sender)

    def _show(self, room: _Room, person: _Person, now: float) -> None:
        sheet = self._sheet(room, room.seat_of(person), now)
        self._tell(person, sheet, now, slot=room.slot)

    @staticmethod
    def _sheet(room: _Room, seat: int, now: float) -> dict[str, Any]:
        """그 자리에 보낼 판 한 장(모듈 설명)."""
        ended, back, done = room.ended, room.waits(1 - seat), room.game.done
        open_ms = None if ended is None else _left(ended + AGAIN_SECONDS, now)
        away = again = None
        if back is not None:
            away = _left(back, now) if open_ms is None else open_ms
        if open_ms is not None and not room.out:
            again = {"ms": open_ms, "did": [each in room.again for each in (0, 1)]}
        paid = room.rw is not None and done is not None and done.win == seat
        return {
            "k": "room",
            "tb": room.tb,
            "seats": [_card(person) for person in room.seats],
            **games.view(room.game, seat, now),
            "away": away,
            "again": again,
            **({"rw": room.rw} if paid else {}),
        }

    # ----------------------------------------------------------------- 셈
    def snapshot(self) -> dict[str, int]:
        """두는 판 · 걸린 청하기의 수."""
        # 다른 스레드(동기 처리기)에서 불려도 되게 살아 있는 표는 먼저 떠 둔다.
        rooms = list(self._rooms.values())
        return {"rooms": sum(room.live for room in rooms), "asks": len(self._asks)}
