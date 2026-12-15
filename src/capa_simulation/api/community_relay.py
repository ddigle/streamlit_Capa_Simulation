# Purpose: 커뮤니티 봉투 — 한 사람에게 가는 말(1:1) · 막기 · 받지 않기의 상태와 규칙.

"""한 사람에게 가는 말의 봉투(새 서버 커뮤니티만). 마을 · 세션 · 창구 · 틱은 `api/community.py` 가
쥐고, 이 모듈은 봉투 하나의 상태와 규칙만 맡는다 — 시계는 부르는 쪽이 주고(`now`), 허브의 사람 ·
아이디 · 세션 표는 읽기만 한다.

**손님 → 허브** `{t:"x", i, k, to?, b?}` — 웹소켓은 말 하나, 폴링은 `sync` 본문 `out` 목록(같은 꼴,
한 번에 `OUT_LIMIT` 개까지 — 넘는 것은 버림).

- `i` — 0 이상 안전 범위 정수. 세션마다 늘기만 하고, 받은 가장 큰 `i` 이하는 답 없이 버린다(폴링
  되보냄 겹침). 새 세션이면 허브의 가장 큰 `i` 도 새로 선다.
- `to` — 받는 사람 `by`. `b` — 그 `k` 의 몸(칸 목록).
- 크기 — 빈칸 없는 JSON 의 UTF-8 로 말 하나 `MESSAGE_BYTES`, `b` 는 `BODY_BYTES` 까지.
- 모르는 `k`, `i` 가 꼴 밖인 말, 그 기능 이름표를 내지 않은 화면의 말은 답 없이 버린다.

| k | 몸 | 하는 일 |
|---|---|---|
| `dm` | `to` · `b{m}` | 1:1 한 줄 — 글은 공개 말과 같이 다듬어 80자(`clean_line`) |
| `blk` | `to` 또는 `b.n`(아이디) · `b{on}` | 막기(`on` 참) · 풀기(거짓) |
| `set` | `b{dm?, play?}` | 받지 않기 — 참이면 그 기능 말을 받지 않는다(적은 칸만 바꿈) |

join 은 `blk`(막은 아이디 목록 `BLOCK_LIMIT` 개까지)와 `off`(`{dm, play}` — 참이면 받지 않음)를
실을 수 있다. `off` 는 그대로 갈아 끼우고, `blk` 는 허브가 쥔 목록에 **더하기만** 한다(풀기는
`x blk` 로만 — 다른 브라우저의 빈 목록이 막기를 풀지 않게). 칸이 없으면 쥔 것을 그대로 둔다.

**허브 → 손님** `in` 목록 — 웹소켓은 틱 묶음 `peers` 틀의 끝 칸(사람 바뀜이 없으면 `t` · `v` ·
`in` 만 실은 틀), 폴링은 `sync` 답의 끝 칸. 실을 것이 없으면 칸을 두지 않는다. 한 번에 `BOX_LIMIT`
개까지다.

- `{k:"ack", i, ok:true}` · `{k:"ack", i, ok:false, code}` — 버리지 않은 말마다 하나(폴링은 같은
  답에). 한 웹소켓에 아직 못 준 받음 확인이 `BOX_LIMIT` 개면 그 뒤 말은 답 없이 버린다.
- `{k:"dm", from:{by, name}, i, m}` — `from` 은 허브가 확인한 보낸 세션의 것이다(본문의 이름 ·
  `by` 는 보지 않는다). `i` 는 보낸 사람이 붙인 번호다.

**까닭 코드**(`REASONS`) — `off` 끄개 값 · `big` 크기 · `bad` 꼴 · `rate` 통 · `gone` 마을에 없음 ·
나에게 보냄 · `old` 상대 화면이 그 기능을 모름 · `closed` 받지 않음 · 막힘(둘을 가르지 않는다 — 한
판정 `reach`, 같은 틱 · 같은 글 · 같은 통) · `full` 막은 목록이 참. 나머지(`busy` · `late` ·
`turn` · `away`)는 놀이가 쓴다.

**통**(사람마다 — 다시 들어와도 이어짐): 1:1 3개(0.7초마다 하나) · 새 상대 5개(12초마다 하나) · 설정
(`blk` · `set`) 10개(초마다 하나). 새 상대는 말을 주고받은 적 없는 사람이다(마지막 `PARTNER_LIMIT`
명을 기억 — 다른 화면에 다녀와 세션이 바뀌어도 이어진다). 먼저 말을 건 사람에게 답할 때는 새 상대
통을 쓰지 않는다.

**막은 목록** — 사람 열쇠로 쥔다(막힌 사람이 나갔다 들어와 아이디를 바꿔도 막힘이 남는다). 아직 없는
아이디는 표로 두었다가 그 아이디가 들어올 때 사람 열쇠로 바꾼다. 허브는 놓은 아이디를 잡아 두지
않으므로 막은 때 아이디와 마지막으로 본 아이디를 함께 쥐어, 다시 맞추는 말(join 의 `blk` · `to`
없이 `b.n` 만 온 `x blk`)의 옛 아이디가 그 아이디를 새로 가진 남을 막지 않게 한다. 그래서 사람을
골라 막는 화면은 `to` 를 함께 싣는다 — 허브가 아는 `by` 면 그 사람을 막는다. 풀기는 `to` 의 사람과
마지막으로 본 아이디가 `b.n` 인 이를 모두 풀고, 아무도 없을 때만 막은 때 아이디로 찾는다(놓은
아이디의 옛 임자가 새 임자와 함께 풀리지 않게). 막은 목록을 쥔 세션 없는 사람은 `HOLDER_LIMIT`
명까지만 두고 넘으면 오래된 사람의 목록부터 걷는다(통 · 받지 않기는 남는다) — 걷힌 뒤에는 join 의
`blk` 로 다시 맞춘다.

**받은 줄** — 세션마다 `BOX_LIMIT` 개. 넘치면 오래된 것부터 버리고 세며, `BOX_SECONDS` 넘게 못 준
것과 세션이 끝난 것은 버린다. `slot` 을 준 말은 같은 `slot` 의 앞 말을 갈아 끼운다(판은 마지막 한
장).

**놀이가 붙는 자리** — `Relay.on(k, 처리기, 기능 이름…)`(놀이 말의 정본은 `api/community_rooms.py`
머리 글). 처리기는 `Letter` 를 받아 까닭 코드(되면 None)를 낸다. 받는 사람은 `Relay.reach`, 보내기는
`Relay.push`, 못 준 장 걷기는 `Relay.withdraw` 를 쓴다. 처리기가 넘어지면 그 말만 `bad` 로 답하고
종류 이름 · 자리만 로그에 남긴다.

**남기지 않는 것** — 글 · 이름 · 열쇠는 로그 · 셈 · 파일에 쓰지 않는다. 셈(`snapshot`)은 수뿐이다.
"""

from __future__ import annotations

from collections import Counter, OrderedDict, deque
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from capa_simulation.api.community_rules import (
    MAX_SAFE_INTEGER,
    Bucket,
    check_name,
    clean_line,
    compact_json,
    name_fold,
)

if TYPE_CHECKING:
    from capa_simulation.api.community import _Person, _Session

# 이 봉투를 쓰는 기능 이름(허브 `CAPS` 의 일부) — 끄개 값 `village` 가 빼는 것도 이것이다.
DM: Final = "dm"
PLAY: Final = "play"
RELAY_CAPS: Final = (DM, PLAY)

MESSAGE_BYTES: Final = 640
BODY_BYTES: Final = 512
OUT_LIMIT: Final = 8
BOX_LIMIT: Final = 32
BOX_SECONDS: Final = 30.0
BLOCK_LIMIT: Final = 50
# 막은 목록을 쥔 세션 없는 사람 수.
HOLDER_LIMIT: Final = 500
# 사람마다 기억하는 말 주고받은 상대 수(오래된 것부터 잊는다).
PARTNER_LIMIT: Final = 64

DM_BURST: Final = 3
DM_REFILL_SECONDS: Final = 0.7
NEWCOMER_BURST: Final = 5
NEWCOMER_REFILL_SECONDS: Final = 12.0
SETTING_BURST: Final = 10
SETTING_REFILL_SECONDS: Final = 1.0

OFF: Final = "off"
BIG: Final = "big"
BAD: Final = "bad"
RATE: Final = "rate"
GONE: Final = "gone"
OLD: Final = "old"
CLOSED: Final = "closed"
FULL: Final = "full"
BUSY: Final = "busy"
LATE: Final = "late"
TURN: Final = "turn"
AWAY: Final = "away"
REASONS: Final = (OFF, BIG, BAD, RATE, GONE, OLD, CLOSED, FULL, BUSY, LATE, TURN, AWAY)


@dataclass(eq=False, repr=False)
class Desk:
    """사람 몫 — 통 셋 · 말을 주고받은 상대 · 막은 목록 · 받지 않기. 막은 목록은 사람 열쇠(아직
    없는 아이디는 `_ticket` 표) → (막은 때 아이디, 마지막으로 본 아이디)이고 넣은 차례다."""

    dms: Bucket = field(default_factory=lambda: Bucket(DM_BURST, 1 / DM_REFILL_SECONDS))
    newcomers: Bucket = field(
        default_factory=lambda: Bucket(NEWCOMER_BURST, 1 / NEWCOMER_REFILL_SECONDS)
    )
    settings: Bucket = field(
        default_factory=lambda: Bucket(SETTING_BURST, 1 / SETTING_REFILL_SECONDS)
    )
    partners: dict[str, None] = field(default_factory=dict)
    blocked: dict[str, tuple[str, str]] = field(default_factory=dict)
    off: set[str] = field(default_factory=set)


@dataclass(frozen=True, eq=False, repr=False)
class _Line:
    at: float
    text: str
    slot: str | None
    sender: str | None


@dataclass(eq=False, repr=False)
class Tray:
    """세션 몫 — 받은 가장 큰 `i` · 받음 확인 · 받은 줄."""

    top: int = -1
    acks: deque[str] = field(default_factory=deque)
    lines: deque[_Line] = field(default_factory=deque)


@dataclass(frozen=True, eq=False, repr=False)
class Letter:
    """처리기가 받는 말 하나 — `me` 는 허브가 확인한 보낸 세션이다. `to` 는 손님이 준 그대로다."""

    me: _Session
    i: int
    to: object
    b: Mapping[str, Any]
    now: float


Handler = Callable[[Letter], "str | None"]


@dataclass
class _Tally:
    sent: Counter[str] = field(default_factory=Counter)
    refused: Counter[str] = field(default_factory=Counter)
    spilled: int = 0
    stale: int = 0


def _ticket(fold: str) -> str:
    """막은 목록에서 아직 없는 아이디의 표 — 사람 열쇠(`id:` · `dev:`)와 겹치지 않는다."""
    return f"name:{fold}"


def _fold(raw: object) -> str | None:
    """손님이 준 아이디의 겹침 꼴(아이디 규칙 밖이면 None)."""
    name = check_name(raw).name
    return None if name is None else name_fold(name)


def _weigh(value: object) -> int | None:
    """빈칸 없는 JSON 의 UTF-8 크기 — 글로 못 쓰는 값(무한대 · 너무 깊음)이면 None."""
    try:
        return len(compact_json(value).encode("utf-8", "surrogatepass"))
    except (ValueError, RecursionError):
        return None


class Relay:
    """봉투(모듈 설명). `persons` · `names` · `sessions` 는 허브의 표 그대로다(읽기만) — 사람 열쇠 →
    사람, 아이디 겹침 꼴 → 사람 열쇠, `peer` → 세션."""

    def __init__(
        self,
        *,
        persons: Mapping[str, _Person],
        names: Mapping[str, str],
        sessions: Mapping[str, _Session],
        enabled: Callable[[], bool],
        failed: Callable[[str, BaseException], None],
    ) -> None:
        self._persons = persons
        self._names = names
        self._sessions = sessions
        self._enabled = enabled
        self._failed = failed
        self._by: dict[str, _Person] = {}
        # 막은 목록을 쥔 세션 없는 사람(오래된 것부터).
        self._idle: OrderedDict[str, _Person] = OrderedDict()
        self._kinds: dict[str, tuple[Handler, tuple[str, ...]]] = {}
        self.tally = _Tally()
        self.on("dm", self._dm, DM)
        self.on("blk", self._blk, *RELAY_CAPS)
        self.on("set", self._set, *RELAY_CAPS)

    def on(self, kind: str, handler: Handler, *caps: str) -> None:
        """`k` 하나의 처리기를 붙인다 — `caps` 가운데 하나라도 낸 화면의 말만 닿는다."""
        self._kinds[kind] = (handler, caps)

    # ----------------------------------------------------------------- 사람 · 세션(허브가 부른다)
    def meet(self, person: _Person) -> None:
        """허브가 사람을 새로 세웠다."""
        self._by[person.by] = person

    def forget(self, person: _Person) -> None:
        """허브가 사람을 내보냈다 — 사람 몫도 걷는다."""
        self._by.pop(person.by, None)
        self._idle.pop(person.key, None)
        person.desk = None

    def enter(self, session: _Session, blk: object, off: object) -> None:
        """새 세션이 섰다 — 남의 막은 목록에서 이 사람의 아이디를 맞추고, join 의 `blk` · `off` 를
        든다."""
        person = session.person
        self._idle.pop(person.key, None)
        self._follow(person)
        if not any(session.knows(cap) for cap in RELAY_CAPS):
            return
        if isinstance(off, dict):
            refused = {cap for cap in RELAY_CAPS if off.get(cap) is True}
            if refused or person.desk is not None:
                self.desk(person).off = refused
        if isinstance(blk, list) and blk:
            self._merge(person, blk)

    def leave(self, session: _Session) -> None:
        """세션이 끝났다 — 받은 줄은 세션과 함께 사라지고 사람 몫은 남는다. 막은 목록은 세션 없는
        사람 수를 지켜 걷는다."""
        person = session.person
        if person.desk is None or not person.desk.blocked:
            return
        self._idle[person.key] = person
        while len(self._idle) > HOLDER_LIMIT:
            _, oldest = self._idle.popitem(last=False)
            if oldest.desk is not None:
                oldest.desk.blocked = {}

    def sweep(self, now: float) -> None:
        """`BOX_SECONDS` 넘게 못 준 받은 줄을 걷는다."""
        for session in self._sessions.values():
            lines = session.tray.lines
            while lines and now - lines[0].at > BOX_SECONDS:
                lines.popleft()
                self.tally.stale += 1

    @staticmethod
    def desk(person: _Person) -> Desk:
        """그 사람의 사람 몫(없으면 세운다)."""
        if person.desk is None:
            person.desk = Desk()
        return person.desk

    # ----------------------------------------------------------------- 받기
    def take(self, me: _Session, raw: object, now: float) -> bool:
        """손님 말 하나 — 받음 확인을 쌓았으면 참, 답 없이 버렸으면 거짓(모듈 설명). 가장 큰 `i` 는
        처리 앞에서 올린다 — 처리하다 넘어진 말을 폴링이 되보내도 다시 하지 않는다."""
        if not isinstance(raw, dict) or me.caps is None:
            return False
        kind, i = raw.get("k"), raw.get("i")
        entry = self._kinds.get(kind) if isinstance(kind, str) else None
        if entry is None or not isinstance(kind, str):
            return False
        if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i <= MAX_SAFE_INTEGER:
            return False
        enabled = self._enabled()
        if enabled and not any(me.knows(cap) for cap in entry[1]):
            return False
        tray = me.tray
        if i <= tray.top or len(tray.acks) >= BOX_LIMIT:
            return False
        tray.top = i
        code = self._answer(entry[0], me, i, raw, now) if enabled else OFF
        if code is None:
            self.tally.sent[kind] += 1
            tray.acks.append(f'{{"k":"ack","i":{i},"ok":true}}')
        else:
            self.tally.refused[code] += 1
            tray.acks.append(f'{{"k":"ack","i":{i},"ok":false,"code":"{code}"}}')
        return True

    def _answer(
        self, handler: Handler, me: _Session, i: int, raw: Mapping[str, Any], now: float
    ) -> str | None:
        whole, body = _weigh(raw), raw.get("b", {})
        if whole is None or not isinstance(body, dict):
            return BAD
        if whole > MESSAGE_BYTES or (_weigh(body) or 0) > BODY_BYTES:
            return BIG
        try:
            return handler(Letter(me, i, raw.get("to"), body, now))
        except Exception as error:  # noqa: BLE001 — 말 하나가 넘어져도 그 묶음 · 연결은 선다
            self._failed("봉투", error)
            return BAD

    def reach(self, me: _Session, to: object, cap: str) -> _Session | str:
        """받는 사람의 지금 세션, 아니면 까닭 코드 — 막힘과 받지 않음은 여기 한 자리에서 한
        코드(`closed`)로 답한다."""
        if not isinstance(to, str):
            return BAD
        person = self._by.get(to)
        target = None if person is None else person.session
        if target is None or target.person is me.person:
            return GONE
        if not target.knows(cap):
            return OLD
        desk = target.person.desk
        refused = desk is not None and cap in desk.off
        if refused or self.blocks(target.person, me.person):
            return CLOSED
        return target

    @staticmethod
    def blocks(holder: _Person, other: _Person) -> bool:
        """`holder` 가 `other` 를 막았나."""
        return holder.desk is not None and other.key in holder.desk.blocked

    # ----------------------------------------------------------------- 보내기
    def push(
        self,
        target: _Session,
        item: Mapping[str, Any],
        now: float,
        *,
        slot: str | None = None,
        sender: str | None = None,
    ) -> None:
        """그 세션의 받은 줄에 하나(모듈 설명 받은 줄). `sender` 는 보낸 사람 열쇠다 — 막으면 아직
        못 준 그 사람의 줄을 걷는다."""
        lines = target.tray.lines
        if slot is not None:
            for line in lines:
                if line.slot == slot:
                    lines.remove(line)
                    break
        if len(lines) >= BOX_LIMIT:
            lines.popleft()
            self.tally.spilled += 1
        lines.append(_Line(now, compact_json(item), slot, sender))

    @staticmethod
    def withdraw(target: _Session, slot: str) -> None:
        """아직 못 준 그 `slot` 의 말을 걷는다."""
        lines = target.tray.lines
        target.tray.lines = deque(line for line in lines if line.slot != slot)

    def waiting(self) -> bool:
        """틱이 나를 것이 있나 — 웹소켓 세션의 받음 확인 · 받은 줄."""
        return any(
            session.kind == "ws" and (session.tray.acks or session.tray.lines)
            for session in self._sessions.values()
        )

    def drain(self, session: _Session, now: float) -> str:
        """`in` 칸에 실을 글(원소를 쉼표로 이음) — 받음 확인 먼저, 합쳐 `BOX_LIMIT` 개. 없으면 빈
        글."""
        tray = session.tray
        out: list[str] = []
        while tray.acks and len(out) < BOX_LIMIT:
            out.append(tray.acks.popleft())
        while tray.lines and len(out) < BOX_LIMIT:
            line = tray.lines.popleft()
            if now - line.at > BOX_SECONDS:
                self.tally.stale += 1
                continue
            out.append(line.text)
        return ",".join(out)

    # ----------------------------------------------------------------- 1:1
    def _dm(self, letter: Letter) -> str | None:
        me, now = letter.me, letter.now
        line = clean_line(letter.b.get("m"))
        if not line:
            return BAD
        desk = self.desk(me.person)
        if not desk.dms.take(now):
            return RATE
        target = self.reach(me, letter.to, DM)
        if isinstance(target, str):
            return target
        if target.person.key not in desk.partners and not desk.newcomers.take(now):
            return RATE
        self._know(me.person, target.person)
        self._know(target.person, me.person)
        sender = {"by": me.person.by, "name": me.person.name}
        item = {"k": "dm", "from": sender, "i": letter.i, "m": line}
        self.push(target, item, now, sender=me.person.key)
        return None

    def _know(self, person: _Person, other: _Person) -> None:
        partners = self.desk(person).partners
        partners.pop(other.key, None)
        partners[other.key] = None
        if len(partners) > PARTNER_LIMIT:
            del partners[next(iter(partners))]

    # ----------------------------------------------------------------- 막기 · 받지 않기
    def _set(self, letter: Letter) -> str | None:
        wanted = {cap: letter.b[cap] for cap in RELAY_CAPS if cap in letter.b}
        if not wanted or not all(isinstance(value, bool) for value in wanted.values()):
            return BAD
        desk = self.desk(letter.me.person)
        if not desk.settings.take(letter.now):
            return RATE
        for cap, refuse in wanted.items():
            (desk.off.add if refuse else desk.off.discard)(cap)
        return None

    def _blk(self, letter: Letter) -> str | None:
        me, on = letter.me, letter.b.get("on")
        said = _fold(letter.b.get("n"))
        if not isinstance(on, bool) or not (isinstance(letter.to, str) or said is not None):
            return BAD
        desk = self.desk(me.person)
        if not desk.settings.take(letter.now):
            return RATE
        person = self._by.get(letter.to) if isinstance(letter.to, str) else None
        if person is me.person or (person is None and said is None):
            return GONE
        if not on:
            for held in self._under(desk, person, said):
                del desk.blocked[held]
            return None
        if person is not None and person.name is not None:
            key, fold = person.key, name_fold(person.name)
            pair = (desk.blocked.get(key, (fold, fold))[0], fold)
        elif said is not None:
            same = self._under(desk, None, said)
            key = same[0] if same else self._names.get(said, _ticket(said))
            pair = desk.blocked.get(key, (said, said))
        else:
            return GONE
        if key == me.person.key:
            return GONE
        if key not in desk.blocked and len(desk.blocked) >= BLOCK_LIMIT:
            return FULL
        desk.blocked[key] = pair
        kept = [line for line in me.tray.lines if line.sender != key]
        me.tray.lines = deque(kept)
        return None

    @staticmethod
    def _under(desk: Desk, person: _Person | None, fold: str | None) -> list[str]:
        """쥔 목록에서 그 사람과 그 아이디의 열쇠들 — 마지막으로 본 아이디가 먼저, 아무도 없으면
        막은 때 아이디로(모듈 설명 막은 목록)."""
        mine = None if person is None else person.key
        found = [key for key, (_, last) in desk.blocked.items() if key == mine or last == fold]
        return found or [key for key, (first, _) in desk.blocked.items() if first == fold]

    def _merge(self, person: _Person, names: list[Any]) -> None:
        """join 의 막은 아이디를 쥔 목록에 더한다 — 이미 쥔 사람의 옛 · 새 아이디면 그 사람으로
        보고, 처음 보는 아이디만 지금 임자(없으면 표)로 바꾼다. 넘치면 이번에 오지 않은 것부터
        걷는다."""
        desk = self.desk(person)
        folds = [_fold(raw) for raw in names[:BLOCK_LIMIT]]
        wanted = {fold: None for fold in folds if fold is not None}
        seen: dict[str, tuple[str, str]] = {}
        for key, (first, last) in desk.blocked.items():
            hit = last if last in wanted else first if first in wanted else None
            if hit is not None:
                seen[key] = (hit, self._shown(key) or hit)
        matched = {first for first, _ in seen.values()}
        for fold in wanted:
            key = self._names.get(fold, _ticket(fold))
            if fold not in matched and key != person.key:
                seen[key] = (fold, fold)
        merged = {key: pair for key, pair in desk.blocked.items() if key not in seen} | seen
        while len(merged) > BLOCK_LIMIT:
            del merged[next(iter(merged))]
        desk.blocked = merged

    def _shown(self, key: str) -> str | None:
        """지금 마을에 있는 그 사람의 아이디 겹침 꼴(없으면 None)."""
        person = self._persons.get(key)
        if person is None or person.session is None or person.name is None:
            return None
        return name_fold(person.name)

    def _follow(self, person: _Person) -> None:
        """들어온 사람의 아이디를 남의 막은 목록에 맞춘다 — 기다리던 아이디 표는 사람 열쇠로 바꾸고,
        그 사람을 막고 마을에 있는 이의 목록에는 새 아이디를 마지막으로 본 아이디로 적는다."""
        if person.name is None:
            return
        fold = name_fold(person.name)
        ticket = _ticket(fold)
        for holder, present in self._holders():
            blocked = holder.desk.blocked if holder.desk is not None else {}
            waited = blocked.pop(ticket, None) is not None and holder is not person
            if waited or (present and person.key in blocked):
                first = blocked.get(person.key, (fold, fold))[0]
                blocked[person.key] = (first, fold)

    def _holders(self) -> Iterator[tuple[_Person, bool]]:
        """막은 목록을 쥘 수 있는 이들과 그 사람이 지금 마을에 있는가."""
        for session in self._sessions.values():
            yield session.person, True
        for person in self._idle.values():
            yield person, False

    # ----------------------------------------------------------------- 셈
    def snapshot(self) -> dict[str, Any]:
        """봉투 셈 — 수만(이름표별 사람 · `k` 별 받음 · 까닭별 버림 · 받은 줄 버림 둘)."""
        # 다른 스레드(동기 처리기)에서 불려도 되게 살아 있는 표는 먼저 떠 둔다.
        sessions = list(self._sessions.values())
        refused = dict(self.tally.refused)
        labels = Counter(cap for session in sessions for cap in session.caps or ())
        return {
            "labels": dict(labels),
            "sent": dict(self.tally.sent),
            "refused": {code: refused.get(code, 0) for code in REASONS},
            "box_spilled": self.tally.spilled,
            "box_stale": self.tally.stale,
        }
