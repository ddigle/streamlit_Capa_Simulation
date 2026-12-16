# Purpose: 텃밭마을 저장 허브 — 사람별 상자 · 차례표 · 이름 표 · S3 로 모아 올리기.

"""텃밭마을(커뮤니티 게임) 저장의 허브 쪽 한 벌. 마을 · 세션 · 창구는 `api/community.py` 가 쥐고 이
모듈은 저장 하나의 상태와 규칙만 맡는다 — 시계 · 잠 · 세션 보기 · 세션 닫기는 만들 때 받는다(그
모듈을 들이지 않는다). 파일의 꼴 · 열쇠 · S3 부르기는 `io/village_saves.py` 다.

**뼈대.** 손님이 판을 만들고, 사람마다의 상자(`_Box`)가 지금 판을 메모리에 쥐고, S3 는 그 판의
사본이다. 상자는 이벤트 루프에서만 만지고 S3 부르기만 스레드 풀로 넘긴다(새 스레드 없음).

**차례표**(`turn`). 들어올 때 하나를 새로 주고, 지금 차례표를 쥔 창만 저장할 수 있다.

- `open(loginid, turn)` — 차례표가 지금 것이면 `same`(S3 를 읽지 않음), 남의 차례표를 쥔 세션이
  살아 있으면 `moved`, 그 밖은 새 차례표 + 머리 판이다. `turn` 이 없으면 「여기서 새로」 라 살아
  있는 앞 세션을 닫고, 그 창의 마지막 저장을 `OPEN_WAIT` 초까지 기다린다. 닫기는 읽기 뒤다 — 못
  읽으면 앞 세션이 그대로 산다. 같은 사람의 `open` 은 자물쇠로 줄을 세운다.
- `save(person, body)` — 동기이고 자물쇠를 타지 않는다(`open` 이 마지막 저장을 기다리는 동안에도
  받는다). 차례표가 지금 것이고 판 번호(`rev`)가 머리보다 클 때만 받는다. 같거나 작은 번호는 다시
  보냄 · 늦게 닿음이라 버리고 지금 값을 답한다. 판 안은 보지 않는다. 마지막 저장(`last`)은 그 창이
  그 뒤로 아무것도 하지 않는 동안만 「떠났다」 이다 — 늦게 닿은 것이면 다음 저장 · 들어옴이 푼다.
- `may_join(person, turn)` — 마을에 들어올 때의 차례표 확인. 차례표 없는 손님(12-14 탭)은 저장 중인
  창을 밀어내지 못한다.

**못 읽은 것은 「없음」 이 아니다.** 객체 없음만 빈 판이고, 읽지 못하면 `unread`, 꼴이 어긋나면
`broken` 이다 — 둘 다 차례표를 주지 않아 아무것도 덮지 않는다.

**올리기.** 작업 하나(`step` 을 `STEP_GAP` 초마다)가 밀린 상자를 훑는다. 사람마다 `PUT_GAP` 초에 한
번이고, 첫 판 · 마지막 저장 · 별명 바뀜은 다음 바퀴다. 해 본 지 오래된 것부터 올린다. 쥔 상자가
없으면 끝나고 다음 `open` · `save` 가 다시 세운다. 날(KST)이 바뀐 뒤 첫 올리기 앞에는 S3 에 있던
판을 그 판을 적은 요일 자리에 한 벌 남긴다 — 그것이 실패해도 본 판은 올린다. 판이 없는 사람
(`rev` 0)은 사람 파일을 쓰지 않고 별명을 이름 표에만 적는다.

**실패**(`_call`). 저장소가 안 되는 실패(`village_saves.store_down`)는 허브 전체가 쉬고, 그 밖은 그
상자만 쉰다(`BACKOFF` 로 늘림). 전체 쉼은 「다음에 해 볼 때」 시각 하나다 — 그때가 지나면 읽기든
올리기든 먼저 온 하나가 시험 몫이 되고, 나머지는 곧바로 물러난다.

**이름 표.** 프로세스가 처음 사람 파일을 읽기 앞에 한 번 읽는다(작업 하나를 여럿이 함께 기다린다).
꺼진 사람의 별명도 이 표로 잡혀 있다. 사람 파일의 별명이 진짜이고, 열 때 표의 그 사람 줄이 다르면
고쳐 올린다(그사이 남이 가졌으면 표를 둔다). 차례표 없는 세션은 표를 보기만 한다.

**비우기.** 세션이 없고 다 올라간 뒤 `KEEP` 초가 지난 상자는 걷는다. 못 올린 상자와 전체가 쉬는
동안의 상자는 걷지 않는다. 하루치만 못 올린 상자는 `DAY_TRIES` 번까지 쥔다 — 그 사람의 본 판은 이미
S3 에 있다.

**서버 시각**(`server_now`). 받은 답마다 서버 벽시계(UTC 밀리초)를 새로 찍어 싣는다 — PC 시계를 믿지
않는 놀이가 쓴다. 거절 답 · 파일 · 로그에는 싣지 않는다.

**남기지 않는 것.** 로그 · 셈에는 실패 갈래 · 상태 · 저장소 오류 코드 · 수만 적는다. 사람 열쇠 ·
별명 · 차례표 · 판은 적지 않는다. 작업은 예외를 밖으로 던지지 않는다 — 거두지 않은 예외의 자취가
로그에 남지 않게.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Final, Literal, NamedTuple, Protocol, TypeVar

from starlette.concurrency import run_in_threadpool

from capa_simulation.api.community_rules import Bucket, compact_json, name_fold
from capa_simulation.auth.access import normalize_loginid
from capa_simulation.io import village_saves
from capa_simulation.io.s3_small import S3Failure

_LOGGER = logging.getLogger(__name__)
T = TypeVar("T")

# 앞 창의 마지막 저장을 기다리는 초 · 읽기 하나를 기다리는 초(손님이 끊는 10초보다 짧게).
OPEN_WAIT: Final = 2.0
READ_WAIT: Final = 9.0
# 함께 도는 S3 부르기 — 스레드 풀을 업무 창구와 나눠 쓴다.
READERS: Final = 2
WRITERS: Final = 2
STEP_GAP: Final = 1.0
PUT_GAP: Final = 15.0
KEEP: Final = 60.0
# 거절된 하루치 하나에 상자를 붙들어 두는 횟수(`PUT_GAP` 마다 한 번 — 5분).
DAY_TRIES: Final = 20
BACKOFF: Final = (5.0, 10.0, 20.0, 40.0, 60.0)
# `save` 본문 상한 — 게임이 허락하는 가장 큰 판(UTF-16 글자 32,768)이 UTF-8 로 가장 커질 때보다
# 크다(`frontend/village/rules/save.js` 의 `SAVE_MAX` 와 시험이 맞댄다).
MAX_SAVE_BODY: Final = 102_400

BAD_REQUEST: Final = "bad_request"
MOVED: Final = "moved"
REOPEN: Final = "reopen"
UNREAD: Final = "unread"
BROKEN: Final = "broken"
RATE_LIMITED: Final = "rate_limited"


def person_key(loginid: str) -> str:
    """허브의 사람 열쇠 — 대소문자 · 앞뒤 공백만 다른 loginid 는 한 사람이다."""
    return _person(village_saves.person_id(loginid))


def _person(person_id: str) -> str:
    return f"id:{person_id}"


class Live(NamedTuple):
    """그 사람의 지금 세션 — 마을에 있나 · 그 세션이 실은 차례표(12-14 탭은 None)."""

    here: bool
    turn: str | None


class Drive(Protocol):
    """객체 저장소(블로킹 — 이 모듈이 스레드 풀로 부른다)."""

    def get(self, key: str) -> bytes | None: ...

    def put(self, key: str, body: bytes) -> None: ...


def s3_place() -> tuple[village_saves.Place, Drive | None]:
    """운영의 저장 자리."""
    state, target = village_saves.place()
    return state, None if target is None else village_saves.S3Drive(target)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Opened:
    """`open` 의 답. `same` 이면 손님이 이미 쥔 판이라 판을 싣지 않는다."""

    turn: str = field(repr=False)
    same: bool
    name: str | None = field(repr=False)
    rev: int
    made: str | None = field(default=None, repr=False)
    save: bytes | None = field(default=None, repr=False)

    def json(self, now: int) -> str:
        head = compact_json(
            {
                "store": True,
                "turn": self.turn,
                "same": self.same,
                "name": self.name,
                "rev": self.rev,
                "now": now,
            }
        )
        if self.same:
            return head
        save = "null" if self.save is None else self.save.decode("utf-8")
        return f'{head[:-1]},"made":{compact_json(self.made)},"save":{save}}}'


@dataclass(frozen=True)
class Saved:
    """`save` 의 답 — 머리 판 번호와 S3 에 못 올리는 중인가."""

    rev: int
    held: bool

    def json(self, now: int) -> str:
        return compact_json({"rev": self.rev, "held": self.held, "now": now})


class Paused(Exception):
    """저장소가 쉬는 중이라 부르지 않았다."""


# --------------------------------------------------------------------------- 상태
@dataclass(eq=False)
class _Cargo:
    """올릴 것 하나 — 바뀔 때마다 `seq` 가 늘고, 올린 순간의 `seq` 가 `stored_seq` 가 된다."""

    seq: int = 0
    stored_seq: int = 0
    tried_at: float = float("-inf")
    urgent: bool = False
    putting: bool = False
    rest_until: float = float("-inf")
    rest_step: int = 0

    @property
    def dirty(self) -> bool:
        return self.seq != self.stored_seq

    def change(self, *, urgent: bool) -> None:
        self.seq += 1
        self.urgent = self.urgent or urgent

    def rest(self, now: float) -> None:
        self.rest_step = min(self.rest_step + 1, len(BACKOFF))
        self.rest_until = now + BACKOFF[self.rest_step - 1]


@dataclass(eq=False)
class _Box(_Cargo):
    """한 사람의 상자 — 머리 판(`rev` · `made` · `save`)과 지금 차례표."""

    person: str = ""
    name: str = ""
    turn: str | None = None
    loaded: bool = False
    rev: int = 0
    made: str | None = None
    save: bytes | None = None
    nick: str | None = None
    # S3 에 닿은 파일 바이트와 그것을 적은 날(KST) — 하루치의 바탕. 못 올린 하루치는 (열쇠, 바이트),
    # `day_tries` 는 그것이 거절된 수.
    stored: bytes | None = None
    stored_day: date | None = None
    daily: tuple[str, bytes] | None = None
    day_tries: int = 0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    # 지금 차례표를 쥔 창이 마지막 저장을 보냈나.
    released: asyncio.Event = field(default_factory=asyncio.Event)
    reading: asyncio.Task[str | None] | None = None
    touched: float = 0.0
    saves: Bucket = field(default_factory=lambda: Bucket(size=10, per_second=1))
    opens: Bucket = field(default_factory=lambda: Bucket(size=6, per_second=0.5))


@dataclass(eq=False)
class _Names(_Cargo):
    """이름 표 — 파일 열쇠 → 별명, 접은 별명 → 사람."""

    loaded: bool = False
    rows: dict[str, str] = field(default_factory=dict)
    owners: dict[str, str] = field(default_factory=dict)
    reading: asyncio.Task[str | None] | None = None

    def fill(self, rows: Mapping[str, str]) -> None:
        self.rows = dict(rows)
        self.owners = {}
        for key, nick in self.rows.items():
            self.owners.setdefault(name_fold(nick), _person(village_saves.person_of(key)))
        self.loaded = True

    def owner(self, fold: str) -> str | None:
        return self.owners.get(fold)

    def give(self, box: _Box, nick: str) -> None:
        """그 사람의 줄을 바꾼다 — 앞 별명은 풀린다. 이미 같으면 아무 일도 없다."""
        before = self.rows.get(box.name)
        if before == nick and self.owners.get(name_fold(nick)) == box.person:
            return
        if before is not None and self.owners.get(name_fold(before)) == box.person:
            del self.owners[name_fold(before)]
        self.rows[box.name] = nick
        self.owners[name_fold(nick)] = box.person
        self.change(urgent=True)


@dataclass
class _Tally:
    gets: int = 0
    puts: int = 0
    failed: int = 0


class Shelf:
    """저장 허브 하나(모듈 설명). 마을(`community.Hub`)과 수명이 같다."""

    def __init__(
        self,
        *,
        clock: Callable[[], float],
        sleep: Callable[[float], Awaitable[None]],
        wall: Callable[[], datetime],
        place: Callable[[], tuple[village_saves.Place, Drive | None]],
        live: Callable[[str], Live],
        send_off: Callable[[str], None],
        autostep: bool = True,
    ) -> None:
        self._clock = clock
        self._sleep = sleep
        self._wall = wall
        self._ask_place = place
        self._live = live
        self._send_off = send_off
        self._autostep = autostep
        self._known_place: tuple[village_saves.Place, Drive | None] | None = None
        self._boxes: dict[str, _Box] = {}
        self._names = _Names()
        self._readers = asyncio.Semaphore(READERS)
        self._writers = asyncio.Semaphore(WRITERS)
        self._stepper: asyncio.Task[None] | None = None
        # 허브 전체의 쉼 — 단계(0 이면 안 쉼) · 다음에 해 볼 때 · 시험 몫이 도는 중.
        self._pause_step = 0
        self._pause_until = float("-inf")
        self._probing = False
        self.tally = _Tally()

    def server_now(self) -> int:
        """서버 벽시계(UTC 밀리초)."""
        return int(self._wall().timestamp() * 1000)

    # ----------------------------------------------------------------- 켜짐
    def _place(self) -> tuple[village_saves.Place, Drive | None]:
        """저장이 서는 곳인가 — 처음 물을 때 한 번 재어 쥔다."""
        if self._known_place is None:
            self._known_place = self._ask_place()
        return self._known_place

    def off_for(self, loginid: str | None) -> bool:
        """브라우저 저장으로 답할 사람인가 — 저장이 서지 않는 서버, 또는 꼴 밖의 loginid."""
        return loginid is None or normalize_loginid(loginid) is None or self._place()[0] == "off"

    def admit(self, person: str, kind: Literal["open", "save"]) -> str | None:
        """본문을 읽기 앞의 확인 — 거절 코드 또는 None. `open` 은 빈 상자를 세우고 `save` 는 세우지
        않는다."""
        box = self._boxes.get(person)
        now = self._clock()
        if kind == "save":
            if box is None:
                return REOPEN
            return None if box.saves.take(now) else RATE_LIMITED
        if self._place()[0] != "ready":
            return None
        if box is None:
            box = self._new_box(person)
        return None if box.opens.take(now) else RATE_LIMITED

    def _new_box(self, person: str) -> _Box:
        box = self._boxes[person] = _Box(person=person, touched=self._clock())
        self._ensure_stepper()
        return box

    # ----------------------------------------------------------------- 열기
    async def open(self, loginid: str, turn: str | None) -> Opened | str:
        """들어오기 · 다시 이어짐(모듈 설명 차례표). 글이 돌아오면 거절 코드다."""
        if self._place()[0] != "ready":
            return UNREAD
        person = person_key(loginid)
        box = self._boxes.get(person) or self._new_box(person)
        box.name = village_saves.object_name(loginid)
        self._ensure_stepper()
        async with box.lock:
            box.touched = self._clock()
            if turn is not None and turn == box.turn:
                box.released.clear()
                return Opened(turn=turn, same=True, name=box.nick, rev=box.rev)
            if turn is not None and self._held_by_session(box):
                return MOVED
            refused = await self._load(box)
            if refused is not None:
                return refused
            if turn is None and self._live(person).here:
                # 닫기 앞에 본다 — 닫고 나면 그 세션이 무엇을 쥐었는지 모른다.
                wait = self._held_by_session(box) and not box.released.is_set()
                self._send_off(person)
                if wait:
                    await self._within(OPEN_WAIT, asyncio.ensure_future(box.released.wait()))
            # 여기서부터 기다리지 않는다 — 답에 실은 머리 판과 차례표가 한 순간의 것이다.
            box.turn = secrets.token_urlsafe(12)
            box.released.clear()
            box.touched = self._clock()
            self._settle_name(box)
            return Opened(
                turn=box.turn,
                same=False,
                name=box.nick,
                rev=box.rev,
                made=box.made,
                save=box.save,
            )

    def _held_by_session(self, box: _Box) -> bool:
        """지금 차례표를 쥔 세션이 마을에 살아 있나. 차례표 없는 세션은 쥔 것이 아니다."""
        live = self._live(box.person)
        return live.here and box.turn is not None and live.turn == box.turn

    async def _load(self, box: _Box) -> str | None:
        """상자를 채운다 — 읽기 작업은 상자마다 하나이고, 기다림이 넘어도 작업은 끝까지 간다."""
        if box.loaded:
            return None
        if box.reading is None:
            if self._clock() < box.rest_until:
                return UNREAD
            box.reading = asyncio.get_running_loop().create_task(self._read(box))
        reading = box.reading
        if not await self._within(READ_WAIT, reading, keep=True):
            return UNREAD
        return reading.result()

    async def _within(
        self, seconds: float, work: asyncio.Future[Any], *, keep: bool = False
    ) -> bool:
        """그 초 안에 끝났나 — `keep` 이 아니면 넘었을 때 그 일을 걷는다."""
        timer = asyncio.ensure_future(self._sleep(seconds))
        try:
            await asyncio.wait({work, timer}, return_when=asyncio.FIRST_COMPLETED)
            return work.done()
        finally:
            timer.cancel()
            if not keep:
                work.cancel()

    async def _read(self, box: _Box) -> str | None:
        """이름 표 → 사람 파일. 예외를 던지지 않고 거절 코드(됐으면 None)를 돌려준다."""
        try:
            refused = await self._load_names()
            if refused is not None:
                return refused
            key = village_saves.save_key(box.name)
            body = await self._call(self._readers, lambda drive: drive.get(key))
            self.tally.gets += 1
            if body is not None:
                file = village_saves.read_save(body)
                box.rev, box.made, box.save, box.nick = file.rev, file.made, file.save, file.name
                box.stored, box.stored_day = body, village_saves.saved_day(file.saved_at)
            box.loaded = True
            self._rested(box)
            return None
        except village_saves.BrokenSave:
            _LOGGER.warning("텃밭마을 저장 파일 하나의 꼴이 어긋나 읽지 않았습니다")
            return BROKEN
        except Exception as error:  # noqa: BLE001 — 한 사람의 탈로 묶고 종류만 적는다
            self._failed(box, error)
            return UNREAD
        finally:
            box.reading = None
            box.touched = self._clock()

    async def _load_names(self) -> str | None:
        """이름 표를 한 번 읽는다 — 여럿이 함께 오면 같은 작업을 기다린다."""
        names = self._names
        if names.loaded:
            return None
        if names.reading is None:
            if self._clock() < names.rest_until:
                return UNREAD
            names.reading = asyncio.get_running_loop().create_task(self._read_names())
        return await asyncio.shield(names.reading)

    async def _read_names(self) -> str | None:
        names = self._names
        try:
            body = await self._call(self._readers, lambda drive: drive.get(village_saves.NAMES_KEY))
            self.tally.gets += 1
            rows: Mapping[str, str] = {}
            if body is not None:
                try:
                    rows = village_saves.read_names(body)
                except village_saves.BrokenSave:
                    _LOGGER.warning("텃밭마을 이름 표의 꼴이 어긋나 빈 표에서 다시 쌓습니다")
            names.fill(rows)
            self._rested(names)
            return None
        except Exception as error:  # noqa: BLE001 — 종류만 적고 다음 열기가 다시 읽는다
            self._failed(names, error)
            return UNREAD
        finally:
            names.reading = None

    def _settle_name(self, box: _Box) -> None:
        """파일의 별명과 이름 표를 맞춘다(모듈 설명 이름 표)."""
        if box.nick is None:
            box.nick = self._names.rows.get(box.name)
        if box.nick is None:
            return
        owner = self._names.owner(name_fold(box.nick))
        if owner is None or owner == box.person:
            self._names.give(box, box.nick)

    # ----------------------------------------------------------------- 저장
    def save(self, person: str, body: Mapping[str, Any]) -> Saved | str:
        """판 하나(또는 확인만)를 받는다. 글이 돌아오면 거절 코드다."""
        turn = body.get("turn")
        last = body.get("last", False)
        if not village_saves.valid_ticket(turn) or not isinstance(last, bool):
            return BAD_REQUEST
        sent: tuple[int, str, bytes] | None = None
        if "save" in body:
            rev, made = body.get("rev"), body.get("made")
            packed = village_saves.pack_save(body["save"])
            if (
                packed is None
                or not village_saves.valid_rev(rev)
                or not village_saves.valid_ticket(made)
            ):
                return BAD_REQUEST
            sent = (rev, made, packed)
        box = self._boxes.get(person)
        if box is None or box.turn is None:
            return REOPEN
        if turn != box.turn:
            return MOVED
        if sent is not None and sent[0] > box.rev:
            box.rev, box.made, box.save = sent
            box.change(urgent=box.stored is None)
        if last:
            box.released.set()
            box.urgent = box.urgent or box.dirty
        else:
            box.released.clear()
        box.touched = self._clock()
        self._ensure_stepper()
        return Saved(box.rev, self._pause_step > 0 or box.rest_step > 0)

    # ----------------------------------------------------------------- 들어옴
    def may_join(self, person: str, turn: object) -> str | None:
        """들어올 때 실은 차례표(없으면 None)의 확인 — 거절 코드 또는 None."""
        box = self._boxes.get(person)
        held = None if box is None else box.turn
        if turn is not None:
            if held is None:
                return REOPEN
            return None if turn == held else MOVED
        return MOVED if box is not None and self._held_by_session(box) else None

    def name_taken(self, person: str, fold: str) -> bool:
        """이름 표에서 남이 잡은 별명인가(꺼져 있는 사람 포함)."""
        owner = self._names.owner(fold)
        return owner is not None and owner != person

    def joined(self, person: str, turn: str, nick: str) -> None:
        """차례표를 실은 세션이 그 별명으로 들어왔다 — 바뀌었으면 곧바로 올린다."""
        box = self._boxes.get(person)
        if box is None or turn != box.turn:
            return
        box.released.clear()
        box.touched = self._clock()
        if box.nick != nick:
            box.nick = nick
            # 판이 없는 사람은 파일도 없다 — 첫 판이 올라갈 때 별명도 함께 실린다.
            if box.save is not None:
                box.change(urgent=True)
        self._names.give(box, nick)
        self._ensure_stepper()

    # ----------------------------------------------------------------- S3 부르기
    async def _call(self, gate: asyncio.Semaphore, work: Callable[[Drive], T]) -> T:
        """S3 부르기 하나(모듈 설명 실패) — 쉬는 중이면 `Paused`."""
        drive = self._place()[1]
        if drive is None:
            raise Paused
        async with gate:
            step = self._pause_step
            probe = step > 0
            if probe and (self._probing or self._clock() < self._pause_until):
                raise Paused
            self._probing = self._probing or probe
            try:
                found = await run_in_threadpool(work, drive)
            except S3Failure as failure:
                if village_saves.store_down(failure):
                    self._pause(step, failure)
                elif failure.status is not None:
                    self._resume()
                raise
            finally:
                if probe:
                    self._probing = False
            self._resume()
            return found

    def _pause(self, step: int, failure: S3Failure) -> None:
        """허브 전체가 쉰다 — 함께 떠난 부르기 여럿이 실패해도 단계는 한 번만 오른다."""
        if self._pause_step != step:
            return
        if step == 0:
            _LOGGER.warning("텃밭마을 저장소 쉼 — %s", _cause(failure))
        self._pause_step = min(step + 1, len(BACKOFF))
        self._pause_until = self._clock() + BACKOFF[self._pause_step - 1]

    def _resume(self) -> None:
        if self._pause_step > 0:
            _LOGGER.warning("텃밭마을 저장소 쉼 풀림")
        self._pause_step = 0
        self._pause_until = float("-inf")

    def _failed(self, cargo: _Cargo, error: Exception) -> None:
        """실패 하나 — 저장소가 안 되는 것이면 허브 전체가 이미 쉬고, 그 밖은 그것만 쉰다."""
        if isinstance(error, Paused):
            return
        self.tally.failed += 1
        if isinstance(error, S3Failure) and village_saves.store_down(error):
            return
        if cargo.rest_step == 0:
            _LOGGER.warning("텃밭마을 저장 객체 하나 쉼 — %s", _cause(error))
        cargo.rest(self._clock())

    @staticmethod
    def _rested(cargo: _Cargo) -> None:
        if cargo.rest_step > 0:
            _LOGGER.warning("텃밭마을 저장 객체 하나 쉼 풀림")
        cargo.rest_step = 0
        cargo.rest_until = float("-inf")

    # ----------------------------------------------------------------- 올리기
    def _ensure_stepper(self) -> None:
        """올리기 작업을 세운다(이 루프에서 돌고 있으면 그대로)."""
        if not self._autostep:
            return
        loop = asyncio.get_running_loop()
        task = self._stepper
        if task is not None and not task.done() and task.get_loop() is loop:
            return
        self._stepper = loop.create_task(self._run_steps())

    async def _run_steps(self) -> None:
        while self._boxes or self._names.dirty:
            await self._sleep(STEP_GAP)
            try:
                await self.step()
            except Exception as error:  # noqa: BLE001 — 한 바퀴가 넘어져도 다음 바퀴가 돈다
                _LOGGER.error("텃밭마을 올리기 오류 — %s", type(error).__name__)

    async def step(self) -> None:
        """올리기 한 바퀴 — 비울 상자를 걷고, 올릴 것을 해 본 지 오래된 것부터 함께 올린다."""
        now = self._clock()
        self._sweep(now)
        if self._pause_step > 0 and (self._probing or now < self._pause_until):
            return
        due = [cargo for cargo in (self._names, *self._boxes.values()) if self._due(cargo, now)]
        due.sort(key=lambda cargo: cargo.tried_at)
        if self._pause_step > 0:
            del due[1:]
        await asyncio.gather(*(self._ship(cargo) for cargo in due))

    @staticmethod
    def _due(cargo: _Cargo, now: float) -> bool:
        if cargo.putting or now < cargo.rest_until:
            return False
        left = isinstance(cargo, _Box) and cargo.daily is not None
        if not cargo.dirty and not left:
            return False
        return (cargo.dirty and cargo.urgent) or now - cargo.tried_at >= PUT_GAP

    async def _ship(self, cargo: _Cargo) -> None:
        """하나를 올린다 — 예외는 여기서 그것 하나의 일로 끝난다."""
        before, urgent = cargo.tried_at, cargo.urgent
        cargo.putting, cargo.urgent = True, False
        cargo.tried_at = self._clock()
        try:
            if isinstance(cargo, _Box):
                await self._put_box(cargo)
            else:
                await self._put_names()
        except Paused:
            cargo.tried_at, cargo.urgent = before, cargo.urgent or urgent
        except Exception as error:  # noqa: BLE001 — 한 사람의 탈이 다른 사람을 멈추지 않게
            # 쉼이 끝나면 간격을 기다리지 않고 다시 올린다.
            cargo.urgent = True
            self._failed(cargo, error)
        else:
            self._rested(cargo)
        finally:
            cargo.putting = False

    async def _put(self, key: str, body: bytes) -> None:
        await self._call(self._writers, lambda drive: drive.put(key, body))
        self.tally.puts += 1

    async def _put_names(self) -> None:
        names = self._names
        seq = names.seq
        await self._put(village_saves.NAMES_KEY, village_saves.write_names(names.rows))
        self._stored(names, seq)

    async def _put_box(self, box: _Box) -> None:
        moment = self._wall()
        if box.dirty:
            self._keep_day(box, moment)
        if box.daily is not None:
            await self._put_day(box)
        if not box.dirty or box.save is None or box.made is None:
            return
        seq = box.seq
        body = village_saves.write_save(
            village_saves.SaveFile(
                rev=box.rev,
                made=box.made,
                saved_at=moment.isoformat(timespec="seconds"),
                name=box.nick,
                save=box.save,
            )
        )
        await self._put(village_saves.save_key(box.name), body)
        box.stored, box.stored_day = body, village_saves.day_of(moment)
        self._stored(box, seq)

    def _keep_day(self, box: _Box, moment: datetime) -> None:
        """S3 에 있던 판이 앞 날(KST)의 것이면 하루치로 쥔다 — 판이 덮이기 앞에."""
        day = box.stored_day
        if box.stored is not None and day is not None and day != village_saves.day_of(moment):
            box.daily = (village_saves.day_key(box.name, day.weekday()), box.stored)
            box.day_tries = 0

    async def _put_day(self, box: _Box) -> None:
        """하루치를 올린다 — 그 객체만의 실패면 쥔 채 두고 본 판으로 간다."""
        assert box.daily is not None
        daily = box.daily
        try:
            await self._put(*daily)
        except Paused:
            raise
        except Exception as error:  # noqa: BLE001 — 하루치의 탈이 본 판을 막지 않게
            if isinstance(error, S3Failure) and village_saves.store_down(error):
                raise
            self.tally.failed += 1
            box.day_tries += 1
            _LOGGER.warning("텃밭마을 하루치 하나를 못 올렸습니다 — %s", _cause(error))
            return
        if box.daily is daily:
            box.daily = None

    @staticmethod
    def _stored(cargo: _Cargo, seq: int) -> None:
        """올린 순간의 번호만 닿은 것으로 친다 — 그사이 바뀌었으면 그 급함도 남는다."""
        cargo.stored_seq = seq
        if not cargo.dirty:
            cargo.urgent = False

    def _sweep(self, now: float) -> None:
        """비울 상자를 걷는다(모듈 설명 비우기). `touched` 는 걷지 못할 까닭이 있는 동안 따라 흘러,
        그 뒤 `KEEP` 초를 잰다."""
        for person, box in list(self._boxes.items()):
            busy = (
                self._pause_step > 0
                or box.dirty
                or (box.daily is not None and box.day_tries < DAY_TRIES)
                or box.putting
                or box.reading is not None
                or box.lock.locked()
                or self._live(person).here
            )
            if busy:
                box.touched = now
            elif now - box.touched >= KEEP:
                del self._boxes[person]

    # ----------------------------------------------------------------- 셈
    def snapshot(self) -> dict[str, int]:
        """셈 — 수만(사람 열쇠 · 별명 없음)."""
        boxes = list(self._boxes.values())
        return {
            "boxes": len(boxes),
            "waiting": sum(1 for box in boxes if box.dirty),
            "resting": sum(1 for box in boxes if box.rest_step > 0),
            "paused": int(self._pause_step > 0),
            "gets": self.tally.gets,
            "puts": self.tally.puts,
            "failed": self.tally.failed,
        }


def _cause(error: Exception) -> str:
    """로그에 적을 까닭 — S3 실패는 갈래 · 상태 · 저장소 오류 코드, 그 밖은 종류 이름만."""
    if isinstance(error, S3Failure):
        return f"{error.kind} · {error.status or '-'} · {error.code or '-'}"
    return type(error).__name__
