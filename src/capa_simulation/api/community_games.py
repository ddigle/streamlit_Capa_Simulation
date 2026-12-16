# Purpose: 커뮤니티 놀이 넷(오목 · 가위바위보 · 홀짝 · 신발 멀리 던지기)의 상태 없는 판정 규칙.

"""텃밭마을 놀이 판정 — 순수 함수다. 시계(`now` — 초)와 난수(`below`)는 부르는 쪽이 준다. 판
(`Game`)은 얼린 값이고 함수는 새 판을 돌려준다(바뀐 것이 없으면 받은 판 그대로 — `is` 로 견준다).

**들머리** — 놀이 방은 이 이름만 부른다. 자리(`seat`)는 0 · 1 이다.

- `GAMES` — 놀이 이름 넷(`om` · `rp` · `ho` · `sh`). 그 밖의 이름은 부르는 쪽이 먼저 거른다.
- `start(g, now, below)` — 새 판. 먼저 하는 쪽은 `below(2)` 로 뽑는다(`below(k)` 는 0 이상 k 미만
  정수 — `secrets.randbelow` 를 그대로 넣는다).
- `rematch(game, now, below)` — 같은 놀이 새 판. 먼저 하는 쪽이 바뀌고 판 번호는 이어진다.
- `move(game, seat, n, body, now)` → `Moved(game, problem)` — 한 수. `problem` 이 있으면 판은
  그대로다.
- `expire(game, now)` — 시간 넘김 하나를 매긴다. 아무 때나 불러도 된다(안 넘었으면 받은 판 그대로).
- `resign(game, seat)` — 기권 · 나감 · 끊긴 채 기다림이 끝남. 상대가 이긴다.
- `pause(game, now)` · `resume(game, now)` — 끊긴 상대를 기다리는 동안 차례 시계를 멈춘다. 멈춘
  판은 `expire` 가 건드리지 않고, 멈춘 동안 둔 수는 다음 차례 시계를 멈춘 채로 연다. 이미 넘긴
  차례가 멈춰 되살아나지 않게 `pause` 앞에 `expire` 를 먼저 부른다.
- `touch(game)` — 판 밖의 바뀜(다시 하기 누름 등)을 손님이 다시 그리게 판 번호만 올린다. 이미 보낸
  수는 그대로 받는다.
- `view(game, seat, now)` — 그 자리에 보낼 칸 `{g, n, me, turn, ms, st, done}`. 방은 판 이름 ·
  자리 이름 · 자리 비움 · 다시 하기 · 보상 번호만 더한다.
- `pays(game)` — 이긴 쪽에 보상을 줄 판인가. 하루 몇 번 · 누구에게서는 방이 본다.

**판 번호와 까닭 코드.** 판 번호 `n` 은 판이 바뀔 때마다 하나씩 오른다. `move` 는 손님이 본 번호가
지금 차례가 열린 번호(`since`)와 지금 번호 사이일 때만 받는다 — 함께 내는 놀이에서 상대가 먼저 내
번호가 올라도 내 수가 버려지지 않고, 같은 수가 두 번 와도 다음 판에 잘못 들어가지 않는다. 보는
차례는 번호 꼴(`bad`) → 끝난 판 · 옛 번호 · 시간 넘긴 뒤(`late`) → 낼 차례 아님 · 이미 냄(`turn`)
→ 값(`bad`)이다. 값은 정수만 받는다(참거짓 · 실수 · 범위 밖은 `bad`).

**시간.** 차례마다 보여 주는 초(`SHOWN_SECONDS`)가 있고, 실제로는 `GRACE_SECONDS` 를 더 기다린다 —
그 사이 온 수는 받는다. `view` 의 `ms` 는 보여 주는 쪽의 남은 시간이고 여유 동안은 0 이다. 한
사람이 낼 차례를 두 번 연달아 넘기면 상대가 이긴다(둘이 함께면 비김).

**끝**(`Done`) — `win` 은 이긴 자리(비김은 `None`), `why` 는 `end`(놀이가 정한 끝까지 감) ·
`time`(시간 넘김으로 끝남) · `quit` 이다. 보상은 `end` 로 이긴 판만이고, 오목은 합쳐 10수 이상,
가위바위보 · 홀짝은 이긴 쪽 점수에 상대의 시간 넘김으로 얻은 것이 없고, 신발은 여섯 번 다 던진
판이어야 한다.

**숨긴 값.** 펼치기 전의 손 · 구슬 수와 아직 오지 않은 차례의 바람은 `view` 의 어느 칸에도 — 낸
사람에게 가는 것에도 — 없다(「냈어요」 만). 판을 글로 바꿔도(`repr`) 나오지 않는다.

**놀이마다** — 몸(`body`) / 공개 상태(`st`):

- 오목 `{x, y}` / `bd` 225자(0 빈칸 · 1 흑 · 2 백, 왼쪽 위부터 가로로) · `bk` 흑 자리 · `last`
  마지막 수 · `line` 이긴 줄 칸들. 15×15 · 금수 없음 · 다섯 이상 이김 · 한 수를 넘기면 짐 · 판이
  차면 비김.
- 가위바위보 `{h}`(0 가위 · 1 바위 · 2 보) / `past` 지난 판 수 · `wins` · `did` 낸 자리 · `shown`
  방금 펼친 판 `{h: [0번, 1번], win}`(안 낸 쪽은 null). 두 판 먼저 이기면 끝 · 비긴 판은 안 셈 ·
  아홉 판이면 비김 · 안 내면 그 판을 짐(둘 다 안 내면 비긴 판).
- 홀짝 숨김 `{c}`(1~10) · 맞힘 `{p}`(0 짝 · 1 홀) / `past` · `pts` · `hide` 숨기는 자리 · `did`
  숨겼나 · `shown` 방금 펼친 판 `{hide, c, p, win}`. 판마다 역할이 바뀌고 세 점이면 끝 · 시간을
  넘기면 그 점수는 상대 것이다.
- 신발 `{a, f}`(각도 10~80 · 힘 0~100) / `w` 지금 바람 · `far` 자리마다 던진 거리(넘긴 번은
  null = 0m) · `shown` 방금 던짐 `{seat, a, f, w, d, slip}`. 번갈아 세 번씩, 같은 차례 둘은 같은
  바람이고 가장 멀리 간 한 번으로 견준다(같으면 비김). 바람은 0.1m/s, 거리는 0.1m 단위 정수다.

오목 판정 · 신발 거리 · 남은 초는 게임 쪽 규칙과 같은 벡터로 견준다
(`tests/fixtures/community/village_play.json`).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, Final, Protocol

OMOK: Final = "om"
HANDS: Final = "rp"
MARBLES: Final = "ho"
SHOES: Final = "sh"
GAMES: Final = (OMOK, HANDS, MARBLES, SHOES)

# 까닭 코드(모듈 설명)
TURN: Final = "turn"
BAD: Final = "bad"
LATE: Final = "late"
# 끝난 까닭(모듈 설명)
END: Final = "end"
TIME: Final = "time"
QUIT: Final = "quit"

SHOWN_SECONDS: Final[Mapping[str, int]] = {OMOK: 30, HANDS: 10, MARBLES: 10, SHOES: 15}
GRACE_SECONDS: Final = 3
MISS_LIMIT: Final = 2

BOARD_SIZE: Final = 15
LINE_LENGTH: Final = 5
OMOK_PAID_MOVES: Final = 10
HANDS_WINS: Final = 2
HANDS_ROUNDS: Final = 9
MARBLES_MAX: Final = 10
MARBLES_POINTS: Final = 3
ANGLE_RANGE: Final = (10, 80)
POWER_RANGE: Final = (0, 100)
SLIP_POWER: Final = 97
WIND_MAX: Final = 30
THROWS_EACH: Final = 3

_GRAVITY: Final = 9.8
_EMPTY: Final = "0"
_LINE_STEPS: Final = ((1, 0), (0, 1), (1, 1), (1, -1))

Below = Callable[[int], int]


@dataclass(frozen=True)
class Done:
    """끝난 판 — 이긴 자리(비김은 `None`)와 까닭(`END` · `TIME` · `QUIT`)."""

    win: int | None
    why: str


@dataclass(frozen=True)
class _Step:
    """한 수 · 시간 넘김 뒤의 놀이판 — `waiting` 은 이제 낼 자리들. `same` 이면 상대만 아직 안 낸
    같은 차례라 시계와 차례 번호를 그대로 둔다."""

    table: _Table
    waiting: tuple[int, ...]
    done: Done | None = None
    same: bool = False


class _Table(Protocol):
    """놀이 하나의 판 — 시계 · 판 번호 · 연달아 넘긴 수는 `Game` 이 본다."""

    def play(self, seat: int, body: Mapping[str, Any]) -> _Step | None:
        """낼 차례인 자리의 한 수. 값이 틀리면 `None`."""

    def miss(self, waiting: tuple[int, ...]) -> _Step:
        """`waiting` 자리들이 시간을 넘김."""

    def public(self) -> dict[str, Any]:
        """공개 상태(`st`)."""

    def fair(self, win: int) -> bool:
        """끝까지 가서 이긴 `win` 에게 보상을 줄 만한 이김인가."""


@dataclass(frozen=True)
class Game:
    """판 하나(모듈 설명). `due` 는 보여 주는 시간이 끝나는 때, `held` 는 멈춘 동안의 남은 초."""

    g: str
    n: int
    since: int
    first: int
    waiting: tuple[int, ...]
    misses: tuple[int, int]
    due: float
    held: float | None
    table: _Table
    done: Done | None = None


@dataclass(frozen=True)
class Moved:
    """한 수의 결과 — 받았으면 `problem` 이 None, 아니면 까닭 코드이고 `game` 은 받은 판 그대로."""

    game: Game
    problem: str | None = None


def _whole(value: object, low: int, high: int) -> int | None:
    """손님이 보낸 정수 하나 — 참거짓 · 실수 · 범위 밖은 None."""
    return value if type(value) is int and low <= value <= high else None


def _other(seat: int) -> int:
    return 1 - seat


def _plus(pair: tuple[int, int], seat: int) -> tuple[int, int]:
    return (pair[0] + 1, pair[1]) if seat == 0 else (pair[0], pair[1] + 1)


# ── 오목 ──


def five_line(board: str, x: int, y: int) -> tuple[tuple[int, int], ...]:
    """(x, y) 돌을 지나는 같은 색 다섯 이상 줄의 칸들(없으면 빈 것). 여럿이면 가로 · 세로 · 왼쪽
    위에서 내려오는 빗금 · 왼쪽 아래에서 올라가는 빗금 차례의 첫 줄이다."""
    stone = board[y * BOARD_SIZE + x]
    if stone == _EMPTY:
        return ()

    def run(step_x: int, step_y: int) -> list[tuple[int, int]]:
        cells = []
        cx, cy = x + step_x, y + step_y
        while (
            0 <= cx < BOARD_SIZE and 0 <= cy < BOARD_SIZE and board[cy * BOARD_SIZE + cx] == stone
        ):
            cells.append((cx, cy))
            cx, cy = cx + step_x, cy + step_y
        return cells

    for step_x, step_y in _LINE_STEPS:
        line = [*reversed(run(-step_x, -step_y)), (x, y), *run(step_x, step_y)]
        if len(line) >= LINE_LENGTH:
            return tuple(line)
    return ()


@dataclass(frozen=True)
class _Omok:
    black: int
    board: str = _EMPTY * (BOARD_SIZE * BOARD_SIZE)
    count: int = 0
    last: tuple[int, int] | None = None
    line: tuple[tuple[int, int], ...] = ()

    def play(self, seat: int, body: Mapping[str, Any]) -> _Step | None:
        x = _whole(body.get("x"), 0, BOARD_SIZE - 1)
        y = _whole(body.get("y"), 0, BOARD_SIZE - 1)
        if x is None or y is None:
            return None
        cell = y * BOARD_SIZE + x
        if self.board[cell] != _EMPTY:
            return None
        stone = "1" if seat == self.black else "2"
        board = self.board[:cell] + stone + self.board[cell + 1 :]
        line = five_line(board, x, y)
        table = _Omok(self.black, board, self.count + 1, (x, y), line)
        if line:
            return _Step(table, (), Done(seat, END))
        if table.count == len(board):
            return _Step(table, (), Done(None, END))
        return _Step(table, (_other(seat),))

    def miss(self, waiting: tuple[int, ...]) -> _Step:
        return _Step(self, (), Done(_other(waiting[0]), TIME))

    def public(self) -> dict[str, Any]:
        return {
            "bd": self.board,
            "bk": self.black,
            "last": None if self.last is None else list(self.last),
            "line": [list(cell) for cell in self.line],
        }

    def fair(self, win: int) -> bool:
        return self.count >= OMOK_PAID_MOVES


# ── 가위바위보 ──


def hands_winner(first: int, second: int) -> int | None:
    """0번 · 1번 자리의 손(0 가위 · 1 바위 · 2 보) → 이긴 자리, 같으면 None."""
    return (None, 0, 1)[(first - second) % 3]


_Picks = tuple[int | None, int | None]


@dataclass(frozen=True)
class _Hands:
    past: int = 0
    wins: tuple[int, int] = (0, 0)
    # 상대가 시간을 넘겨 얻은 이김 수
    given: tuple[int, int] = (0, 0)
    picks: _Picks = field(default=(None, None), repr=False)
    # 방금 펼친 판 — 두 손과 이긴 자리
    shown: tuple[_Picks, int | None] | None = None

    def play(self, seat: int, body: Mapping[str, Any]) -> _Step | None:
        hand = _whole(body.get("h"), 0, 2)
        if hand is None:
            return None
        theirs = self.picks[_other(seat)]
        picks = (hand, theirs) if seat == 0 else (theirs, hand)
        if theirs is None:
            return _Step(replace(self, picks=picks), (_other(seat),), same=True)
        win = hands_winner(hand, theirs) if seat == 0 else hands_winner(theirs, hand)
        return self._close(picks, win, END)

    def miss(self, waiting: tuple[int, ...]) -> _Step:
        win = _other(waiting[0]) if len(waiting) == 1 else None
        return self._close(self.picks, win, TIME)

    def _close(self, picks: _Picks, win: int | None, why: str) -> _Step:
        wins = self.wins if win is None else _plus(self.wins, win)
        given = self.given if win is None or why == END else _plus(self.given, win)
        table = _Hands(self.past + 1, wins, given, shown=(picks, win))
        if win is not None and wins[win] >= HANDS_WINS:
            return _Step(table, (), Done(win, why))
        if table.past >= HANDS_ROUNDS:
            return _Step(table, (), Done(None, END))
        return _Step(table, (0, 1))

    def public(self) -> dict[str, Any]:
        shown = self.shown
        return {
            "past": self.past,
            "wins": list(self.wins),
            "did": [pick is not None for pick in self.picks],
            "shown": None if shown is None else {"h": list(shown[0]), "win": shown[1]},
        }

    def fair(self, win: int) -> bool:
        return self.given[win] == 0


# ── 홀짝 ──


@dataclass(frozen=True)
class _Guessed:
    """펼친 홀짝 한 판 — 숨긴 자리 · 구슬 수 · 맞힘(0 짝 · 1 홀) · 점수를 얻은 자리."""

    hide: int
    c: int | None
    p: int | None
    win: int


@dataclass(frozen=True)
class _Marbles:
    first: int
    past: int = 0
    points: tuple[int, int] = (0, 0)
    # 상대가 시간을 넘겨 얻은 점수
    given: tuple[int, int] = (0, 0)
    count: int | None = field(default=None, repr=False)
    shown: _Guessed | None = None

    @property
    def hider(self) -> int:
        return self.first if self.past % 2 == 0 else _other(self.first)

    def play(self, seat: int, body: Mapping[str, Any]) -> _Step | None:
        if self.count is None:
            count = _whole(body.get("c"), 1, MARBLES_MAX)
            return None if count is None else _Step(replace(self, count=count), (_other(seat),))
        guess = _whole(body.get("p"), 0, 1)
        if guess is None:
            return None
        win = seat if self.count % 2 == guess else self.hider
        return self._close(_Guessed(self.hider, self.count, guess, win), END)

    def miss(self, waiting: tuple[int, ...]) -> _Step:
        return self._close(_Guessed(self.hider, self.count, None, _other(waiting[0])), TIME)

    def _close(self, shown: _Guessed, why: str) -> _Step:
        win = shown.win
        points = _plus(self.points, win)
        given = self.given if why == END else _plus(self.given, win)
        table = _Marbles(self.first, self.past + 1, points, given, shown=shown)
        if points[win] >= MARBLES_POINTS:
            return _Step(table, (), Done(win, why))
        return _Step(table, (table.hider,))

    def public(self) -> dict[str, Any]:
        shown = self.shown
        return {
            "past": self.past,
            "pts": list(self.points),
            "hide": self.hider,
            "did": self.count is not None,
            "shown": None
            if shown is None
            else {"hide": shown.hide, "c": shown.c, "p": shown.p, "win": shown.win},
        }

    def fair(self, win: int) -> bool:
        return self.given[win] == 0


# ── 신발 멀리 던지기 ──


def throw_distance(angle: int, power: int, wind: int) -> int:
    """신발 거리(0.1m 단위 정수) — 각도(도) · 힘 · 바람(0.1m/s, 뒤에서 밀면 +). 0 아래는 0, 헛디딤
    (`SLIP_POWER` 이상)은 절반, 그 뒤 반올림(꼭 절반은 위로)이다."""
    speed = 5 + 0.13 * power
    radians = math.radians(angle)
    flight = 2 * speed * math.sin(radians) / _GRAVITY
    meters = speed * math.cos(radians) * flight + 0.5 * (wind / 10) * flight**2
    meters = max(0.0, meters)
    if power >= SLIP_POWER:
        meters *= 0.5
    return math.floor(meters * 10 + 0.5)


@dataclass(frozen=True)
class _Throw:
    """던진 한 번 — 시간을 넘긴 번은 각도 · 힘이 없고 거리 0 이다."""

    seat: int
    wind: int
    angle: int | None = None
    power: int | None = None
    distance: int = 0


@dataclass(frozen=True)
class _Shoes:
    first: int
    # 같은 차례 둘이 함께 쓰는 바람 — 아직 오지 않은 것은 공개 상태에 없다
    winds: tuple[int, ...] = field(repr=False)
    throws: tuple[_Throw, ...] = ()

    @property
    def wind(self) -> int | None:
        turn = len(self.throws) // 2
        return self.winds[turn] if turn < len(self.winds) else None

    def play(self, seat: int, body: Mapping[str, Any]) -> _Step | None:
        angle = _whole(body.get("a"), *ANGLE_RANGE)
        power = _whole(body.get("f"), *POWER_RANGE)
        wind = self.wind
        if angle is None or power is None or wind is None:
            return None
        return self._add(_Throw(seat, wind, angle, power, throw_distance(angle, power, wind)))

    def miss(self, waiting: tuple[int, ...]) -> _Step:
        return self._add(_Throw(waiting[0], self.wind or 0))

    def _add(self, throw: _Throw) -> _Step:
        table = replace(self, throws=(*self.throws, throw))
        if len(table.throws) < 2 * len(self.winds):
            return _Step(table, (_other(throw.seat),))
        best = [max(thrown.distance for thrown in table._of(seat)) for seat in (0, 1)]
        win = None if best[0] == best[1] else int(best[1] > best[0])
        return _Step(table, (), Done(win, END))

    def _of(self, seat: int) -> list[_Throw]:
        return [throw for throw in self.throws if throw.seat == seat]

    def public(self) -> dict[str, Any]:
        last = self.throws[-1] if self.throws else None
        return {
            "w": self.wind,
            "far": [
                [None if throw.angle is None else throw.distance for throw in self._of(seat)]
                for seat in (0, 1)
            ],
            "shown": None
            if last is None
            else {
                "seat": last.seat,
                "a": last.angle,
                "f": last.power,
                "w": last.wind,
                "d": last.distance,
                "slip": last.power is not None and last.power >= SLIP_POWER,
            },
        }

    def fair(self, win: int) -> bool:
        return all(throw.angle is not None for throw in self.throws)


# ── 들머리(모듈 설명) ──


def _open_table(g: str, first: int, below: Below) -> tuple[_Table, tuple[int, ...]]:
    """놀이의 첫 판과 먼저 낼 자리들."""
    if g == OMOK:
        return _Omok(black=first), (first,)
    if g == HANDS:
        return _Hands(), (0, 1)
    if g == MARBLES:
        return _Marbles(first), (first,)
    if g == SHOES:
        winds = tuple(below(2 * WIND_MAX + 1) - WIND_MAX for _ in range(THROWS_EACH))
        return _Shoes(first, winds), (first,)
    raise ValueError("모르는 놀이 이름")


def _begin(g: str, now: float, below: Below, *, first: int, n: int) -> Game:
    table, waiting = _open_table(g, first, below)
    return Game(
        g=g,
        n=n,
        since=n,
        first=first,
        waiting=waiting,
        misses=(0, 0),
        due=now + SHOWN_SECONDS[g],
        held=None,
        table=table,
    )


def start(g: str, now: float, below: Below) -> Game:
    """새 판(모듈 설명). `GAMES` 밖의 이름은 `ValueError`."""
    return _begin(g, now, below, first=below(2), n=1)


def rematch(game: Game, now: float, below: Below) -> Game:
    """같은 놀이 새 판 — 먼저 하는 쪽이 바뀌고 판 번호는 이어진다."""
    return _begin(game.g, now, below, first=_other(game.first), n=game.n + 1)


def _advance(game: Game, step: _Step, misses: tuple[int, int], now: float) -> Game:
    """놀이판이 바뀐 새 판 — 새 차례면 시계를 새로 연다(멈춘 판은 멈춘 채로)."""
    n = game.n + 1
    moved = replace(
        game, n=n, table=step.table, waiting=step.waiting, misses=misses, done=step.done
    )
    if step.same:
        return moved
    shown = SHOWN_SECONDS[game.g]
    held = None if game.held is None or step.done is not None else float(shown)
    return replace(moved, since=n, due=now + shown, held=held)


def _overdue(game: Game, now: float) -> bool:
    return game.done is None and game.held is None and now >= game.due + GRACE_SECONDS


def move(game: Game, seat: int, n: object, body: object, now: float) -> Moved:
    """한 수(모듈 설명 — 까닭 코드의 차례도)."""
    if type(n) is not int:
        return Moved(game, BAD)
    if game.done is not None or not game.since <= n <= game.n or _overdue(game, now):
        return Moved(game, LATE)
    if seat not in game.waiting:
        return Moved(game, TURN)
    step = game.table.play(seat, body) if isinstance(body, dict) else None
    if step is None:
        return Moved(game, BAD)
    misses = (0, game.misses[1]) if seat == 0 else (game.misses[0], 0)
    return Moved(_advance(game, step, misses, now))


def expire(game: Game, now: float) -> Game:
    """시간 넘김 하나(모듈 설명). 여유까지 지나지 않았거나 멈춘 · 끝난 판은 받은 판 그대로다."""
    if not _overdue(game, now):
        return game
    misses = game.misses
    for seat in game.waiting:
        misses = _plus(misses, seat)
    step = game.table.miss(game.waiting)
    out = [seat for seat in (0, 1) if misses[seat] >= MISS_LIMIT]
    if out:
        win = _other(out[0]) if len(out) == 1 else None
        step = _Step(step.table, (), Done(win, TIME))
    return _advance(game, step, misses, now)


def resign(game: Game, seat: int) -> Game:
    """`seat` 이 기권 · 나감. 끝난 판이면 받은 판 그대로다."""
    if game.done is not None:
        return game
    n = game.n + 1
    return replace(game, n=n, since=n, waiting=(), held=None, done=Done(_other(seat), QUIT))


def pause(game: Game, now: float) -> Game:
    """차례 시계를 멈춘다. 이미 멈췄거나 끝난 판은 받은 판 그대로다."""
    if game.done is not None or game.held is not None:
        return game
    return replace(game, n=game.n + 1, held=game.due - now)


def resume(game: Game, now: float) -> Game:
    """멈춘 시계를 남은 만큼 이어 간다. 멈추지 않은 판은 받은 판 그대로다."""
    if game.held is None:
        return game
    return replace(game, n=game.n + 1, due=now + game.held, held=None)


def touch(game: Game) -> Game:
    """판 번호만 올린다 — 이미 보낸 수는 그대로 받는다."""
    return replace(game, n=game.n + 1)


def left_ms(game: Game, now: float) -> int:
    """보여 주는 남은 시간(ms). 여유 동안 · 끝난 판은 0."""
    if game.done is not None:
        return 0
    left = game.due - now if game.held is None else game.held
    return max(0, round(left * 1000))


def view(game: Game, seat: int, now: float) -> dict[str, Any]:
    """`seat` 에게 보낼 칸(모듈 설명). `turn` 은 지금 내가 낼 차례인가, `done` 은 `{win, why}`."""
    done = game.done
    return {
        "g": game.g,
        "n": game.n,
        "me": seat,
        "turn": seat in game.waiting,
        "ms": left_ms(game, now),
        "st": game.table.public(),
        "done": None if done is None else {"win": done.win, "why": done.why},
    }


def pays(game: Game) -> bool:
    """이긴 쪽에 보상을 줄 판인가(모듈 설명)."""
    done = game.done
    if done is None or done.win is None or done.why != END:
        return False
    return game.table.fair(done.win)
