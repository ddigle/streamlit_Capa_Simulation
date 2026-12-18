# Purpose: 개선 카드 저장(improve/ 접두)의 키 · 꼴 검사 · 판 쓰기 · 요약 · 겹침 · 다시 짓기.

"""개선 카드 저장 — 운영 버킷의 `improve/` 접두 아래 작은 객체들.

```
improve/index.json                      요약(파생물 — 카드 판에서 다시 지을 수 있음)
improve/categories/r<rev:06d>.json      분류 판 — 넣기만
improve/cards/<no>/r<rev:06d>.json      카드 판 — 넣기만, 정본
improve/cards/<no>/purged.json          영구 지움 표지(번호를 다시 쓰지 않게)
improve/photos/<no>/p<pid:06d>.v.jpg    화면용 · .t.jpg 미리보기
improve/_probe/<token>                  탐침 — 쓰고 곧바로 지움
```

- **키는 함수로만 짓는다.** 정수 · 무작위 16진만 키에 든다 — JSON 안의 글은 키가 되지 못한다. 나열
  (LIST)은 부르지 않는다. 번호 차례와 판에 적힌 정수만으로 모두 찾는다.
- **넣기만.** 한 쓰기가 카드 판 하나다(`r<N+1>` 을 새 객체로). 덮어쓰지 않으므로 버전 관리 없는
  버킷에서도 앞 판이 남는다. 새 객체는 조건부로 쓴다 — 능력 파일이 참이고 탐침이 「지킴」 이면
  `If-None-Match: *` 만, 탐침 전이거나 「무시」 면 HEAD 로 없음을 본 뒤 그 머리를, 탐침이
  「거절」(저장소가 그 머리를 오류로 돌려보냄)이거나 능력이 거짓이면 HEAD 뒤 그냥 PUT 한다. 분류
  첫 판(씨앗)도 능력이 참이면 탐침 뒤에 쓴다.
- **요약은 파생물.** 쓸 때마다 `ver` 를 하나 올리고, 메모리 ETag 를 HEAD 로 대 본 뒤 다르면 다시
  읽어 합친다(줄 수는 줄지 않는다 — 지운 카드는 `purged` 줄). 첫 읽기에서 `next` 부터 앞으로 주워
  (`REBUILD_GAP`) 요약 뒤에 쓰인 카드를 다시 짓는다. 판 쓰기가 412 를 받으면 그 카드를 앞으로 주워
  요약 줄을 고친 뒤 `Conflict` 다.
- **못 읽음은 없음이 아니다.** 꼴이 어긋나거나 403 이면 `Unreadable` 이고 빈 요약을 쓰지 않는다.
  카드 판은 쓸 때와 같은 꼴 검사에 더해 전 · 후 날짜를 `improve_range.check_dates` 로 대 본다(읽는
  날은 저장소 시계 날짜 + 1일). 요약 · 첫 판은 HEAD 로 있는지 본다(코드 없는 404 를 주는
  저장소에서도 첫 판이 선다).
- **답이 끊김.** 새 객체를 쓰다 닿지 못함 · 시간 넘김이면 GET 으로 대 보고, 본문이 제 것이면 성공,
  남의 것이면 그 자리는 이미 있음, 없으면 저장소 안 됨이다(물러남은 대 본 뒤에만 건다).
- **물러남.** 저장소가 안 되는 실패면(`village_saves.store_down`) `BACKOFF` 차례로 쉬고, 그동안
  모든 메서드가 곧바로 `StoreDown` 이다.
- **안 하는 것.** 쓰기에서 전 · 후 날짜를 견주지 않는다(창구가 `services/improve_range` 로 본다).
  주인 · 등급을 보지 않는다. 감사 · 알림을 남기지 않는다 — 값과 예외만 돌려준다.

잠금 차례는 카드(또는 번호 잡기) → 분류 → 요약이다. S3 부르기는 블로킹이다 — 이벤트 루프에서
부르지 않는다. 예외 글에는 본문 · 키 · 이름을 싣지 않는다(`code` 만).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Final, Literal, Protocol, TypeGuard

from capa_simulation.auth.access import normalize_loginid
from capa_simulation.io import bucket_place, s3_small, village_saves
from capa_simulation.io.s3_small import S3Failure, S3Head, S3Object, S3Target
from capa_simulation.korea_time import KST
from capa_simulation.services import fab_layout, improve_range
from capa_simulation.settings import PROJECT_ROOT

Switch = Literal["on", "read", "off"]
StatusWord = Literal["ready", "off", "unset", "읽기만", "꺼짐"]
Side = Literal["before", "after"]
Size = Literal["v", "t"]

PREFIX: Final = "improve/"
FORMAT: Final = 1
SWITCH_ENV: Final = "CAPA_IMPROVE"
NUMBER_MAX: Final = 999_999
TITLE_MAX: Final = 80
TEXT_MAX: Final = 2_000
AROUND_ITEMS: Final = 24
AROUND_CHARS: Final = 64
PLACE_CHARS: Final = 64
# 쓴 사람 보이는 이름 한 줄(IdP 이름이 길면 자른다).
AUTHOR_CHARS: Final = 64
PHOTOS_PER_SIDE: Final = 3
CARD_MAX_BYTES: Final = 32 * 1024
INDEX_MAX_BYTES: Final = 8 * 1024 * 1024
CATEGORY_MAX_BYTES: Final = 16 * 1024
VIEW_MAX_BYTES: Final = 2 * 1024 * 1024
THUMB_MAX_BYTES: Final = 256 * 1024
VIEW_EDGE: Final = 1600
THUMB_EDGE: Final = 400
COORD_MAX: Final = 400.0
# 캔버스 크기 상한(칸) — 꼴 검사용. 공식 캔버스는 이보다 훨씬 작다.
CANVAS_MAX: Final = 100_000.0
ORPHAN_SPAN: Final = 8
REBUILD_GAP: Final = 8
# 새 카드 번호를 잡을 때 이미 쓰인 번호를 건너뛰는 상한.
CREATE_TRIES: Final = 32
CATEGORY_ITEMS: Final = 40
CATEGORY_NAME_MAX: Final = 20
CATEGORY_LETTER_MAX: Final = 1
MIN_MIB_PER_SECOND: Final = 0.3
BACKOFF: Final = (5.0, 10.0, 20.0, 40.0, 60.0)
CARD_CACHE: Final = 256
THUMB_CACHE: Final = 256
SEED_PATH: Final = PROJECT_ROOT / "config" / "improve_categories_seed.json"
INDEX_KEY: Final = f"{PREFIX}index.json"
CARDS_PREFIX: Final = f"{PREFIX}cards/"
PHOTOS_PREFIX: Final = f"{PREFIX}photos/"
CATEGORIES_PREFIX: Final = f"{PREFIX}categories/"
PROBE_PREFIX: Final = f"{PREFIX}_probe/"
JSON_TYPE: Final = "application/json"
JPEG_TYPE: Final = "image/jpeg"
SYSTEM_KEY: Final = "system"
_JPEG_HEAD: Final = b"\xff\xd8\xff"
_HEX32: Final = re.compile(r"[0-9a-f]{32}")
_DAY: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
_STAMP: Final = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
_SIDES: Final[tuple[Side, Side]] = ("before", "after")
_SIZES: Final[tuple[Size, Size]] = ("v", "t")
_AROUND_KEYS: Final = ("zones", "bays", "units", "columns")
_CARD_KEYS: Final = frozenset(
    {
        "format",
        "no",
        "rev",
        "made",
        "at",
        "by",
        "owner",
        "author",
        "floor",
        "x",
        "y",
        "canvas",
        "around",
        "around_day",
        "title",
        "text",
        "cat",
        "before",
        "after",
        "photos",
        "photo_next",
        "hidden",
        "removed",
    }
)


# --- 끄개 · 자리 · 메모리 값(S3 를 부르지 않는다) ---------------------------------------------
def switch() -> Switch:
    """끄개 칸 낱말 — 부를 때마다 읽는다. `read` · `off` 밖(없음 포함)은 모두 `on` 이다."""
    word = os.environ.get(SWITCH_ENV, "").strip().lower()
    if word == "read":
        return "read"
    if word == "off":
        return "off"
    return "on"


def status_word() -> StatusWord:
    """끄개 off → 「꺼짐」, 자리 off · unset → 그 낱말, 자리 ready + 끄개 read → 「읽기만」,
    그 밖 「ready」."""
    word = switch()
    if word == "off":
        return "꺼짐"
    state = bucket_place.place().state
    if state == "off":
        return "off"
    if state == "unset":
        return "unset"
    return "읽기만" if word == "read" else "ready"


_STORE_LOCK: Final = threading.Lock()
_STORE: ImproveStore | None = None
_STORE_PLACE: tuple[S3Target, bool] | None = None


def store() -> ImproveStore | None:
    """끄개가 off 가 아니고 자리가 ready 면 그 닿을 곳의 한 벌(프로세스에 하나 — 닿을 곳이 바뀌면
    새로 짓는다). 아니면 None. 짓기만 하고 S3 는 부르지 않는다."""
    global _STORE, _STORE_PLACE
    if switch() == "off":
        return None
    info = bucket_place.place()
    if info.state != "ready" or info.target is None:
        return None
    wanted = (info.target, info.conditional_put)
    with _STORE_LOCK:
        if _STORE is None or _STORE_PLACE != wanted:
            _STORE = ImproveStore(
                S3Drive(info.target), conditional_put=info.conditional_put, seed_path=SEED_PATH
            )
            _STORE_PLACE = wanted
        return _STORE


def current() -> ImproveStore | None:
    """이미 지은 한 벌만(짓지 않음) — 「배포 확인」 · Admin 줄."""
    return _STORE


def reset() -> None:
    """프로세스의 한 벌을 걷는다(시험 · 다시 기동 흉내)."""
    global _STORE, _STORE_PLACE
    with _STORE_LOCK:
        _STORE = None
        _STORE_PLACE = None


def memory_card_count() -> int | None:
    """지은 한 벌의 메모리 요약 줄 수(지운 줄 뺌). 한 벌이나 메모리 요약이 없으면 None."""
    held = current()
    index = None if held is None else held.memory_index()
    return None if index is None else len(index.rows)


def probe_result() -> ProbeResult | None:
    """이 프로세스의 탐침 결과(메모리). 아직이면 None."""
    held = current()
    return None if held is None else held.probe()


# --- 열쇠 · 이름 -------------------------------------------------------------------------
@dataclass(frozen=True)
class Writer:
    key: str
    name: str


SYSTEM_WRITER: Final = Writer(SYSTEM_KEY, "시스템")


def person_key(loginid: str) -> str:
    """사람 하나 → 늘 해시인 열쇠 32자. loginid 꼴이 아니면 `ValueError`(값은 싣지 않는다)."""
    normal = normalize_loginid(loginid)
    if normal is None:
        raise ValueError("loginid 꼴이 아니다")
    return hashlib.sha256(f"capa-improve:{normal}".encode()).hexdigest()[:32]


def writer_of(loginid: str, name: str | None) -> Writer:
    """쓴 사람 — 보이는 이름은 IdP 이름, 비면 loginid(앞뒤 공백 뗌, `AUTHOR_CHARS` 안)."""
    key = person_key(loginid)
    shown = (name or "").strip() or loginid.strip()
    return Writer(key, _clip(shown, AUTHOR_CHARS))


# --- 키 ------------------------------------------------------------------------------------
def _is_number(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= NUMBER_MAX


def _number(value: object, what: str) -> int:
    if not _is_number(value):
        raise ValueError(f"{what}: 1 ~ {NUMBER_MAX} 정수여야 한다")
    return value


def card_key(no: int, rev: int) -> str:
    return f"{CARDS_PREFIX}{_number(no, 'no')}/r{_number(rev, 'rev'):06d}.json"


def purged_key(no: int) -> str:
    return f"{CARDS_PREFIX}{_number(no, 'no')}/purged.json"


def photo_key(no: int, pid: int, size: Size) -> str:
    if size not in _SIZES:
        raise ValueError("size 는 v · t 다")
    return f"{PHOTOS_PREFIX}{_number(no, 'no')}/p{_number(pid, 'pid'):06d}.{size}.jpg"


def category_key(rev: int) -> str:
    return f"{CATEGORIES_PREFIX}r{_number(rev, 'rev'):06d}.json"


def probe_key(token: str) -> str:
    if not isinstance(token, str) or not _HEX32.fullmatch(token):
        raise ValueError("token 은 소문자 16진 32자다")
    return f"{PROBE_PREFIX}{token}"


def purge_keys(no: int, *, last_rev: int, photo_next: int) -> tuple[str, ...]:
    """영구 지우기 · 정리가 함께 쓰는 지울 키 — 사진 p1 … p<photo_next + ORPHAN_SPAN>(상한
    `NUMBER_MAX`)의 v · t(칸 차례로 v 다음 t), 그다음 카드 판 r1 … r<last_rev>. 표지는 들지 않는다.
    모든 키가 그 번호의 두 자리 아래인지 스스로 대 보고, 아니면 `ValueError`."""
    _number(no, "no")
    _number(last_rev, "last_rev")
    _number(photo_next, "photo_next")
    top = min(photo_next + ORPHAN_SPAN, NUMBER_MAX)
    keys = [photo_key(no, pid, size) for pid in range(1, top + 1) for size in _SIZES]
    keys += [card_key(no, rev) for rev in range(1, last_rev + 1)]
    homes = (f"{CARDS_PREFIX}{no}/", f"{PHOTOS_PREFIX}{no}/")
    if any(not key.startswith(homes) or ".." in key for key in keys):
        raise ValueError("지울 키가 그 번호 밖이다")
    return tuple(keys)


def deadline_for(size: int) -> float:
    """객체 하나의 요청 마감 — 연결 · 머리 마감에 바닥 속도로 그 크기를 보내는 시간을 더한다."""
    return s3_small.REQUEST_DEADLINE_SECONDS + max(size, 0) / (MIN_MIB_PER_SECOND * 1024 * 1024)


# --- 자료형 ----------------------------------------------------------------------------------
def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


@dataclass(frozen=True)
class Around:
    zones: tuple[str, ...] = ()
    bays: tuple[str, ...] = ()
    units: tuple[str, ...] = ()
    columns: tuple[str, ...] = ()


def place_line(around: Around) -> str:
    """zones[:1] + bays[:1] + units[:1] 을 「 · 」 로 잇고, 셋 다 비면 columns[:1].
    64자를 넘으면 63자 + 「…」."""
    parts = [*around.zones[:1], *around.bays[:1], *around.units[:1]]
    if not parts:
        parts = list(around.columns[:1])
    return _clip(" · ".join(parts), PLACE_CHARS)


@dataclass(frozen=True)
class RemovedPhoto:
    pid: int
    side: Side
    rev: int


@dataclass(frozen=True)
class Card:
    no: int
    rev: int
    made: str
    at: str
    by: str
    owner: str
    author: str
    floor: str
    x: float
    y: float
    canvas_w: float
    canvas_h: float
    around: Around
    around_day: date
    title: str
    text: str
    cat: int | None
    before: date
    after: date | None
    photos_before: tuple[int, ...]
    photos_after: tuple[int, ...]
    photo_next: int
    hidden_at: str | None
    hidden_by: str | None
    removed: tuple[RemovedPhoto, ...]
    extra: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @property
    def n_before(self) -> int:
        return len(self.photos_before)

    @property
    def n_after(self) -> int:
        return len(self.photos_after)

    @property
    def cover_before(self) -> int | None:
        return self.photos_before[0] if self.photos_before else None

    @property
    def cover_after(self) -> int | None:
        return self.photos_after[0] if self.photos_after else None

    @property
    def hidden(self) -> bool:
        return self.hidden_at is not None

    @property
    def place(self) -> str:
        return place_line(self.around)


@dataclass(frozen=True)
class IndexRow:
    no: int
    rev: int
    floor: str
    x: float
    y: float
    cat: int | None
    title: str
    place: str
    before: date
    after: date | None
    owner: str
    author: str
    hidden_at: str | None
    cover_before: int | None
    cover_after: int | None
    n_before: int
    n_after: int
    removed_n: int

    @property
    def hidden(self) -> bool:
        return self.hidden_at is not None


@dataclass(frozen=True)
class Index:
    ver: int
    next: int
    cats_rev: int
    rows: tuple[IndexRow, ...]
    purged: frozenset[int]
    read_only: bool
    _by_no: dict[int, IndexRow] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_by_no", {row.no: row for row in self.rows})

    def row(self, no: int) -> IndexRow | None:
        return self._by_no.get(no)


@dataclass(frozen=True)
class Category:
    id: int
    name: str
    letter: str
    order: int
    retired: bool


@dataclass(frozen=True)
class CategoryBook:
    rev: int
    items: tuple[Category, ...]
    seeded: bool = False
    seed_bytes: int = 0

    def live(self) -> tuple[Category, ...]:
        return tuple(item for item in self.items if not item.retired)


@dataclass(frozen=True)
class CategoryInput:
    id: int | None
    name: str
    letter: str
    retired: bool


@dataclass(frozen=True)
class CardDraft:
    floor: str
    x: float
    y: float
    canvas_w: float
    canvas_h: float
    around: Around
    around_day: date
    title: str
    text: str
    cat: int | None
    before: date


@dataclass(frozen=True)
class CardChange:
    title: str | None = None
    text: str | None = None
    set_cat: bool = False
    cat: int | None = None
    before: date | None = None
    set_after: bool = False
    after: date | None = None


@dataclass(frozen=True)
class PurgePlan:
    no: int
    rev: int
    keys: tuple[str, ...]
    photos: int


@dataclass(frozen=True)
class ProbeResult:
    at: datetime
    conditional: Literal["지킴", "무시", "거절"] | None
    missing: Literal["404", "403"] | None
    delete: Literal["됨", "거절"] | None

    def line(self) -> str:
        """「조건쓰기 지킴 · 없는키 404 · 지우기 됨」 — 못 잰 칸은 「모름」."""
        return " · ".join(
            (
                f"조건쓰기 {self.conditional or '모름'}",
                f"없는키 {self.missing or '모름'}",
                f"지우기 {self.delete or '모름'}",
            )
        )


def photo_state(card: Card, pid: int) -> Literal["current", "removed"] | None:
    """그 카드의 지금 사진인가 · 뺀 사진인가 · 어느 쪽도 아닌가(고아 · 없는 칸)."""
    if pid in card.photos_before or pid in card.photos_after:
        return "current"
    if any(item.pid == pid for item in card.removed):
        return "removed"
    return None


# --- 예외 ----------------------------------------------------------------------------------
class ImproveError(Exception):
    """개선 저장의 실패 — 글은 `code` 뿐이다."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Conflict(ImproveError):
    """판 다름 · 412 · 남의 made · 사진 칸 건너뛰기 상한."""

    def __init__(self) -> None:
        super().__init__("conflict")


class Gone(ImproveError):
    """없는 카드 · 지운 카드 · 없는 사진 칸 · 객체 없음."""

    def __init__(self) -> None:
        super().__init__("gone")


class Unreadable(ImproveError):
    """꼴 어긋남 · 403 · 요약 못 읽음."""

    def __init__(self) -> None:
        super().__init__("unreadable")


class StoreDown(ImproveError):
    """저장소 안 됨 · 물러나는 중 — `retry_after` 초 뒤 다시."""

    def __init__(self, retry_after: float) -> None:
        super().__init__("store_down")
        self.retry_after = retry_after


class ReadOnly(ImproveError):
    """새 format 카드 · 요약 — 보기만."""

    def __init__(self) -> None:
        super().__init__("too_new")


class BadValue(ImproveError):
    """상한 · 범위 · 층 낱말 · 꼴(화면이 막는 것). `field` 는 칸 이름이다."""

    def __init__(self, field: str) -> None:
        super().__init__("bad_value")
        self.field = field


RefusedCode = Literal[
    "photos_full",
    "cat_unknown",
    "cat_name_blank",
    "cat_letter_blank",
    "cat_letter_dup",
    "cat_too_many",
    "not_hidden",
]


class Refused(ImproveError):
    """업무 거절 — 부르는 쪽이 칸 곁 거부 글로 낸다."""

    def __init__(
        self, code: RefusedCode, *, field: str | None = None, index: int | None = None
    ) -> None:
        super().__init__(code)
        self.refused: RefusedCode = code
        self.field = field
        self.index = index


# --- 저장소 한 벌 --------------------------------------------------------------------------
class Drive(Protocol):
    def get(self, key: str, *, max_bytes: int) -> S3Object | None: ...

    def head(self, key: str) -> S3Head | None: ...

    def put(
        self, key: str, body: bytes, *, content_type: str, max_bytes: int, if_none_match: bool
    ) -> str: ...

    def delete(self, key: str) -> None: ...


@dataclass(frozen=True)
class S3Drive:
    """`io/s3_small` 위의 `Drive` — 객체마다 상한 · 마감(`deadline_for`)을 넘긴다. 모듈 속성으로
    부른다(시험의 갈아 끼우기가 듣게)."""

    target: S3Target = field(repr=False)

    def get(self, key: str, *, max_bytes: int) -> S3Object | None:
        return s3_small.get_object(
            self.target, key, max_bytes=max_bytes, deadline_seconds=deadline_for(max_bytes)
        )

    def head(self, key: str) -> S3Head | None:
        return s3_small.head_meta(self.target, key, deadline_seconds=deadline_for(0))

    def put(
        self, key: str, body: bytes, *, content_type: str, max_bytes: int, if_none_match: bool
    ) -> str:
        return s3_small.put_object(
            self.target,
            key,
            body,
            content_type=content_type,
            max_bytes=max_bytes,
            deadline_seconds=deadline_for(len(body)),
            if_none_match=if_none_match,
        )

    def delete(self, key: str) -> None:
        s3_small.delete_object(self.target, key, deadline_seconds=deadline_for(0))


# --- JSON 꼴 -------------------------------------------------------------------------------
def _pack(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )


def _refuse_constant(_name: str) -> Any:
    raise ValueError


def _document(body: bytes) -> dict[str, Any] | None:
    """JSON 물건 하나, 아니면 None(예외 사슬에 본문을 남기지 않게 값으로 돌려준다)."""
    try:
        value = json.loads(body.decode("utf-8"), parse_constant=_refuse_constant)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def _is_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_text(value: object, limit: int) -> TypeGuard[str]:
    """글 꼴 — 상한 안이고 UTF-8 로 적을 수 있다(짝 없는 반쪽 글자 없음)."""
    if not isinstance(value, str) or len(value) > limit:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _coord(value: object, top: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or not 0.0 <= number <= top:
        return None
    return number


def _day_of(value: object) -> date | None:
    if not isinstance(value, str) or not _DAY.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _is_stamp(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and _STAMP.fullmatch(value) is not None


def _is_writer_key(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and (value == SYSTEM_KEY or _HEX32.fullmatch(value) is not None)


def _is_person_key(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and _HEX32.fullmatch(value) is not None


def _floor_ok(word: object) -> TypeGuard[str]:
    """층 낱말 `C<n>-<n>F` 이고 FAB 의 층인가(적힌 글자 그대로)."""
    key = fab_layout.floor_from_param(word)
    return key is not None and fab_layout.floor_param(key) == word


def _stamp_of(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _names(value: object) -> tuple[str, ...] | None:
    if value is None:
        return ()
    if not isinstance(value, list) or len(value) > AROUND_ITEMS:
        return None
    if not all(_is_text(item, AROUND_CHARS) for item in value):
        return None
    return tuple(value)


def _around_of(value: object) -> Around | None:
    if not isinstance(value, dict):
        return None
    lists = [_names(value.get(name)) for name in _AROUND_KEYS]
    if any(item is None for item in lists):
        return None
    zones, bays, units, columns = (item or () for item in lists)
    return Around(zones, bays, units, columns)


def _pids(value: object) -> tuple[int, ...] | None:
    if not isinstance(value, list) or len(value) > PHOTOS_PER_SIDE:
        return None
    if not all(_is_number(item) for item in value) or len(set(value)) != len(value):
        return None
    return tuple(value)


def _removed_of(value: object, rev: int) -> tuple[RemovedPhoto, ...] | None:
    if not isinstance(value, list):
        return None
    found: list[RemovedPhoto] = []
    for item in value:
        if not isinstance(item, dict):
            return None
        pid, side, when = item.get("pid"), item.get("side"), item.get("rev")
        if not _is_number(pid) or side not in _SIDES or not _is_number(when) or when > rev:
            return None
        found.append(RemovedPhoto(pid, "before" if side == "before" else "after", when))
    return tuple(found)


def _hidden_of(value: object) -> tuple[str | None, str | None] | None:
    if value is None:
        return None, None
    if not isinstance(value, dict):
        return None
    at, by = value.get("at"), value.get("by")
    if not _is_stamp(at) or not _is_writer_key(by):
        return None
    return at, by


def _card_from(document: Mapping[str, Any], no: int, rev: int) -> Card | None:
    """판 JSON → 카드. 꼴이 어긋나면 None(format 이 더 새것이면 부르는 쪽이 먼저 가른다)."""
    get = document.get
    if get("format") != FORMAT or get("no") != no or get("rev") != rev:
        return None
    made, at, by, owner, author = get("made"), get("at"), get("by"), get("owner"), get("author")
    if not (isinstance(made, str) and _HEX32.fullmatch(made) and _is_stamp(at)):
        return None
    if not (_is_writer_key(by) and _is_person_key(owner) and _is_text(author, AUTHOR_CHARS)):
        return None
    floor, title, text = get("floor"), get("title"), get("text")
    if not (_floor_ok(floor) and _is_text(title, TITLE_MAX) and _is_text(text, TEXT_MAX)):
        return None
    canvas = get("canvas")
    x, y = _coord(get("x"), COORD_MAX), _coord(get("y"), COORD_MAX)
    width = _coord(canvas.get("w"), CANVAS_MAX) if isinstance(canvas, dict) else None
    height = _coord(canvas.get("h"), CANVAS_MAX) if isinstance(canvas, dict) else None
    around, around_day = _around_of(get("around")), _day_of(get("around_day"))
    cat = get("cat")
    if None in (x, y, width, height, around, around_day) or not (cat is None or _is_number(cat)):
        return None
    start, end_value = _day_of(get("before")), get("after")
    end = None if end_value is None else _day_of(end_value)
    if start is None or (end_value is not None and end is None) or not title.strip():
        return None
    photos, photo_next = get("photos"), get("photo_next")
    if not isinstance(photos, dict) or not _is_number(photo_next):
        return None
    # 사진 한 장 더하기는 판 하나에 칸을 `ORPHAN_SPAN` 넘게 밀지 못한다 — 판 수로 묶어, 손으로 키운
    # 값이 지울 키(`purge_keys`)를 부풀려 지우기 길을 붙잡지 못하게 한다.
    if photo_next > 1 + rev * ORPHAN_SPAN:
        return None
    first, second = _pids(photos.get("before")), _pids(photos.get("after"))
    removed, hidden = _removed_of(get("removed"), rev), _hidden_of(get("hidden"))
    if first is None or second is None or removed is None or hidden is None:
        return None
    current = (*first, *second)
    if len(set(current)) != len(current) or any(pid >= photo_next for pid in current):
        return None
    gone = [item.pid for item in removed]
    if set(gone) & set(current) or len(set(gone)) != len(gone):
        return None
    if any(pid >= photo_next for pid in gone):
        return None
    assert x is not None and y is not None and width is not None and height is not None
    assert around is not None and around_day is not None
    extra = {key: value for key, value in document.items() if key not in _CARD_KEYS}
    return Card(
        no=no,
        rev=rev,
        made=made,
        at=at,
        by=by,
        owner=owner,
        author=author,
        floor=floor,
        x=x,
        y=y,
        canvas_w=width,
        canvas_h=height,
        around=around,
        around_day=around_day,
        title=title,
        text=text,
        cat=cat,
        before=start,
        after=end,
        photos_before=first,
        photos_after=second,
        photo_next=photo_next,
        hidden_at=hidden[0],
        hidden_by=hidden[1],
        removed=removed,
        extra=extra,
    )


def read_card_bytes(body: bytes, no: int, rev: int) -> Card:
    """판 바이트 → 카드. 꼴이 어긋나면 `Unreadable`, 더 새 format 이면 `ReadOnly`."""
    document = _document(body)
    if document is None:
        raise Unreadable()
    form = document.get("format")
    if _is_int(form) and form > FORMAT:
        raise ReadOnly()
    card = _card_from(document, no, rev)
    if card is None:
        raise Unreadable()
    return card


def card_bytes(card: Card) -> bytes:
    """카드 → 판 바이트(칸 차례 고정 — 모르는 칸은 끝에 그대로)."""
    document: dict[str, Any] = {
        "format": FORMAT,
        "no": card.no,
        "rev": card.rev,
        "made": card.made,
        "at": card.at,
        "by": card.by,
        "owner": card.owner,
        "author": card.author,
        "floor": card.floor,
        "x": card.x,
        "y": card.y,
        "canvas": {"w": card.canvas_w, "h": card.canvas_h},
        "around": {name: list(getattr(card.around, name)) for name in _AROUND_KEYS},
        "around_day": card.around_day.isoformat(),
        "title": card.title,
        "text": card.text,
        "cat": card.cat,
        "before": card.before.isoformat(),
        "after": None if card.after is None else card.after.isoformat(),
        "photos": {"before": list(card.photos_before), "after": list(card.photos_after)},
        "photo_next": card.photo_next,
        "hidden": None if card.hidden_at is None else {"at": card.hidden_at, "by": card.hidden_by},
        "removed": [{"pid": item.pid, "side": item.side, "rev": item.rev} for item in card.removed],
    }
    for key, value in card.extra.items():
        if key not in _CARD_KEYS:
            document[key] = value
    return _pack(document)


def row_of(card: Card) -> IndexRow:
    """카드 → 요약 줄."""
    return IndexRow(
        no=card.no,
        rev=card.rev,
        floor=card.floor,
        x=card.x,
        y=card.y,
        cat=card.cat,
        title=card.title,
        place=card.place,
        before=card.before,
        after=card.after,
        owner=card.owner,
        author=card.author,
        hidden_at=card.hidden_at,
        cover_before=card.cover_before,
        cover_after=card.cover_after,
        n_before=card.n_before,
        n_after=card.n_after,
        removed_n=len(card.removed),
    )


def _row_json(row: IndexRow) -> dict[str, Any]:
    return {
        "no": row.no,
        "rev": row.rev,
        "floor": row.floor,
        "x": row.x,
        "y": row.y,
        "cat": row.cat,
        "title": row.title,
        "place": row.place,
        "before": row.before.isoformat(),
        "after": None if row.after is None else row.after.isoformat(),
        "owner": row.owner,
        "author": row.author,
        "hidden_at": row.hidden_at,
        "cover": {"before": row.cover_before, "after": row.cover_after},
        "n": {"before": row.n_before, "after": row.n_after},
        "removed_n": row.removed_n,
        "purged": False,
    }


def _count(value: object, top: int) -> int | None:
    return value if _is_int(value) and 0 <= value <= top else None


def _cover(value: object) -> int | None | bool:
    """대표 칸 — 정수 · None, 꼴이 어긋나면 False."""
    return value if value is None or _is_number(value) else False


def _row_from(item: object) -> IndexRow | tuple[int, int] | None:
    """요약 줄 → 줄 · (지운 번호, 판) · 어긋나면 None."""
    if not isinstance(item, dict):
        return None
    get = item.get
    no, rev = get("no"), get("rev")
    if not _is_number(no):
        return None
    if get("purged") is True:
        last = _count(rev, NUMBER_MAX)
        return None if last is None else (no, last)
    if get("purged") is not False or not _is_number(rev):
        return None
    floor, title, place, author = get("floor"), get("title"), get("place"), get("author")
    if not (_floor_ok(floor) and _is_text(title, TITLE_MAX) and _is_text(place, PLACE_CHARS)):
        return None
    owner, hidden_at, cat = get("owner"), get("hidden_at"), get("cat")
    if not (_is_person_key(owner) and _is_text(author, AUTHOR_CHARS)):
        return None
    if not (hidden_at is None or _is_stamp(hidden_at)) or not (cat is None or _is_number(cat)):
        return None
    x, y = _coord(get("x"), COORD_MAX), _coord(get("y"), COORD_MAX)
    start, end_value = _day_of(get("before")), get("after")
    end = None if end_value is None else _day_of(end_value)
    cover, counts = get("cover"), get("n")
    if not isinstance(cover, dict) or not isinstance(counts, dict):
        return None
    first, second = _cover(cover.get("before")), _cover(cover.get("after"))
    n_first, n_second = (_count(counts.get(name), PHOTOS_PER_SIDE) for name in _SIDES)
    removed_n = _count(get("removed_n"), NUMBER_MAX)
    if x is None or y is None or start is None or (end_value is not None and end is None):
        return None
    if first is False or second is False or None in (n_first, n_second, removed_n):
        return None
    assert n_first is not None and n_second is not None and removed_n is not None
    assert not isinstance(first, bool) and not isinstance(second, bool)
    return IndexRow(
        no=no,
        rev=rev,
        floor=floor,
        x=x,
        y=y,
        cat=cat,
        title=title,
        place=place,
        before=start,
        after=end,
        owner=owner,
        author=author,
        hidden_at=hidden_at,
        cover_before=first,
        cover_after=second,
        n_before=n_first,
        n_after=n_second,
        removed_n=removed_n,
    )


@dataclass
class _Book:
    """메모리 요약 — 요약 잠금 안에서만 고친다."""

    ver: int = 0
    next: int = 1
    cats_rev: int = 0
    rows: dict[int, IndexRow] = field(default_factory=dict)
    purged: dict[int, int] = field(default_factory=dict)
    read_only: bool = False
    etag: str | None = None
    dirty: bool = False

    def snapshot(self) -> Index:
        rows = tuple(self.rows[no] for no in sorted(self.rows))
        return Index(
            self.ver, self.next, self.cats_rev, rows, frozenset(self.purged), self.read_only
        )

    def body(self, ver: int) -> bytes:
        lines: dict[int, dict[str, Any]] = {no: _row_json(row) for no, row in self.rows.items()}
        for no, rev in self.purged.items():
            lines[no] = {"no": no, "rev": rev, "purged": True}
        return _pack(
            {
                "format": FORMAT,
                "ver": ver,
                "next": self.next,
                "cats_rev": self.cats_rev,
                "rows": [lines[no] for no in sorted(lines)],
            }
        )

    def keep(self, row: IndexRow) -> bool:
        """줄 하나를 얹는다(지운 번호 · 더 낡은 판이면 그대로). 바뀌었으면 참."""
        if row.no in self.purged:
            return False
        self.next = max(self.next, row.no + 1)
        held = self.rows.get(row.no)
        if held is not None and (held.rev > row.rev or held == row):
            return False
        self.rows[row.no] = row
        return True

    def merge(self, other: _Book) -> bool:
        """다른 요약(메모리 몫)을 이 요약에 합친다 — 줄은 판이 높은 쪽, 지움은 늘 남는다(줄 수가
        줄지 않음). 이 요약에 없던 것이 들어왔으면 참."""
        changed = False
        for no, rev in other.purged.items():
            if self.purged.get(no, -1) < rev or no in self.rows:
                self.purged[no] = max(self.purged.get(no, 0), rev)
                self.rows.pop(no, None)
                changed = True
        for row in other.rows.values():
            changed = self.keep(row) or changed
        if other.next > self.next or other.cats_rev > self.cats_rev:
            changed = True
        self.ver = max(self.ver, other.ver)
        self.next = max(self.next, other.next)
        self.cats_rev = max(self.cats_rev, other.cats_rev)
        return changed


def _book_from(body: bytes) -> _Book:
    """요약 바이트 → 메모리 요약. 어긋나면 `Unreadable`, 더 새 format 이면 보기만 요약."""
    document = _document(body)
    if document is None:
        raise Unreadable()
    form = document.get("format")
    newer = _is_int(form) and form > FORMAT
    if form != FORMAT and not newer:
        raise Unreadable()
    book = _read_book(document, lenient=newer)
    if book is None:
        if newer:
            return _Book(read_only=True)
        raise Unreadable()
    book.read_only = newer
    return book


def _read_book(document: Mapping[str, Any], *, lenient: bool) -> _Book | None:
    """요약 물건 → 메모리 요약. 어긋나면 None — 더 새 format(`lenient`)이면 읽히는 줄만 둔다."""
    ver, cats = _count(document.get("ver"), 2**53), _count(document.get("cats_rev"), NUMBER_MAX)
    following, rows = document.get("next"), document.get("rows")
    if ver is None or cats is None or not _is_number(following):
        return None
    if not isinstance(rows, list):
        return None
    book = _Book(ver=ver, next=following, cats_rev=cats)
    for item in rows:
        found = _row_from(item)
        no = None if found is None else found[0] if isinstance(found, tuple) else found.no
        if found is None or no is None or no in book.rows or no in book.purged:
            if lenient:
                continue
            return None
        if isinstance(found, tuple):
            book.purged[no] = found[1]
        else:
            book.rows[no] = found
        book.next = max(book.next, no + 1)
    return book


def _categories_from(body: bytes, rev: int) -> CategoryBook:
    document = _document(body)
    if document is None:
        raise Unreadable()
    form = document.get("format")
    if _is_int(form) and form > FORMAT:
        raise ReadOnly()
    items = document.get("items")
    if form != FORMAT or document.get("rev") != rev or not isinstance(items, list):
        raise Unreadable()
    if len(items) > CATEGORY_ITEMS:
        raise Unreadable()
    found: list[Category] = []
    for item in items:
        category = _category_from(item)
        if category is None:
            raise Unreadable()
        found.append(category)
    if len({item.id for item in found}) != len(found):
        raise Unreadable()
    found.sort(key=lambda item: (item.order, item.id))
    return CategoryBook(rev, tuple(found))


def _category_from(item: object) -> Category | None:
    if not isinstance(item, dict):
        return None
    ident, name, letter = item.get("id"), item.get("name"), item.get("letter")
    order, retired = item.get("order"), item.get("retired")
    if not (_is_number(ident) and _is_number(order) and isinstance(retired, bool)):
        return None
    if not (_is_text(name, CATEGORY_NAME_MAX) and name.strip()):
        return None
    if not _is_text(letter, CATEGORY_LETTER_MAX):
        return None
    return Category(ident, name, letter, order, retired)


def _category_bytes(rev: int, items: Sequence[Category]) -> bytes:
    return _pack(
        {
            "format": FORMAT,
            "rev": rev,
            "items": [
                {
                    "id": item.id,
                    "name": item.name,
                    "letter": item.letter,
                    "order": item.order,
                    "retired": item.retired,
                }
                for item in items
            ],
        }
    )


def seed_items(path: Path) -> tuple[Category, ...]:
    """씨앗 파일 → 첫 분류 목록. 없거나 꼴이 어긋나면 빈 목록(「분류 없음」)."""
    try:
        body = path.read_bytes()
    except OSError:
        return ()
    document = _document(body)
    if document is None or document.get("format") != FORMAT:
        return ()
    items = document.get("items")
    if not isinstance(items, list) or len(items) > CATEGORY_ITEMS:
        return ()
    found: list[Category] = []
    letters: set[str] = set()
    for order, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            return ()
        name = item.get("name")
        if not _is_text(name, CATEGORY_NAME_MAX) or not name.strip():
            return ()
        name = name.strip()
        letter = item.get("letter", name[0])
        if not _is_text(letter, CATEGORY_LETTER_MAX):
            return ()
        letter = letter.strip()
        if letter in letters:
            letter = ""
        if letter:
            letters.add(letter)
        found.append(Category(order, name, letter, order, False))
    return tuple(found)


def _check_text(value: object, limit: int, name: str, *, blank: bool) -> str:
    if not _is_text(value, limit):
        raise BadValue(name)
    if not blank and not value.strip():
        raise BadValue(name)
    return value


def _check_around(around: object) -> Around:
    if not isinstance(around, Around):
        raise BadValue("around")
    for name in _AROUND_KEYS:
        names = getattr(around, name)
        if not isinstance(names, tuple) or len(names) > AROUND_ITEMS:
            raise BadValue("around")
        if not all(_is_text(item, AROUND_CHARS) for item in names):
            raise BadValue("around")
    return around


def _check_draft(draft: CardDraft) -> CardDraft:
    if not _floor_ok(draft.floor):
        raise BadValue("floor")
    x, y = _coord(draft.x, COORD_MAX), _coord(draft.y, COORD_MAX)
    if x is None:
        raise BadValue("x")
    if y is None:
        raise BadValue("y")
    width, height = _coord(draft.canvas_w, CANVAS_MAX), _coord(draft.canvas_h, CANVAS_MAX)
    if width is None or height is None:
        raise BadValue("canvas")
    if not isinstance(draft.around_day, date) or isinstance(draft.around_day, datetime):
        raise BadValue("around_day")
    if not isinstance(draft.before, date) or isinstance(draft.before, datetime):
        raise BadValue("before")
    if not (draft.cat is None or _is_number(draft.cat)):
        raise BadValue("cat")
    title = _check_text(draft.title, TITLE_MAX + 1_000, "title", blank=False).strip()
    if len(title) > TITLE_MAX:
        raise BadValue("title")
    return CardDraft(
        floor=draft.floor,
        x=round(x, 1),
        y=round(y, 1),
        canvas_w=width,
        canvas_h=height,
        around=_check_around(draft.around),
        around_day=draft.around_day,
        title=title,
        text=_check_text(draft.text, TEXT_MAX, "text", blank=True),
        cat=draft.cat,
        before=draft.before,
    )


def _check_writer(who: Writer) -> Writer:
    if not isinstance(who, Writer) or not _is_writer_key(who.key):
        raise BadValue("who")
    if not _is_text(who.name, AUTHOR_CHARS) or not who.name.strip():
        raise BadValue("who")
    return who


def _new_made() -> str:
    return secrets.token_hex(16)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ImproveStore:
    """개선 저장 한 벌(프로세스에 하나). 메서드는 블로킹이다."""

    def __init__(
        self,
        drive: Drive,
        *,
        conditional_put: bool,
        clock: Callable[[], datetime] = _utc_now,
        seed_path: Path = SEED_PATH,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.drive = drive
        self.conditional_put = conditional_put
        self.clock = clock
        self.seed_path = seed_path
        self._monotonic = monotonic
        self._lock = threading.Lock()
        self._index_lock = threading.RLock()
        self._create_lock = threading.Lock()
        self._cats_lock = threading.RLock()
        self._probe_lock = threading.Lock()
        self._card_locks: dict[int, threading.RLock] = {}
        self._book: _Book | None = None
        self._snapshot: Index | None = None
        self._probe: ProbeResult | None = None
        self._down_until = 0.0
        self._down_step = 0
        self._cards: OrderedDict[tuple[int, int], Card] = OrderedDict()
        self._thumbs: OrderedDict[tuple[int, int], bytes] = OrderedDict()
        self._cats: CategoryBook | None = None

    # --- 메모리 값 --------------------------------------------------------------------------
    def memory_index(self) -> Index | None:
        with self._lock:
            return self._snapshot

    def probe(self) -> ProbeResult | None:
        """이 한 벌의 탐침 결과(메모리)."""
        with self._lock:
            return self._probe

    def paused_for(self) -> float:
        """물러나는 중이면 남은 초, 아니면 0.0."""
        with self._lock:
            return max(0.0, self._down_until - self._monotonic())

    @contextmanager
    def card_lock(self, no: int) -> Iterator[None]:
        """카드 하나의 잠금(쓰기 · 정리 · 되살림이 함께 쓴다 — 정리가 쥔 채 지우기를 부르므로
        다시 들어갈 수 있다)."""
        with self._lock:
            lock = self._card_locks.setdefault(no, threading.RLock())
        with lock:
            yield

    # --- 저장소 부르기 -----------------------------------------------------------------------
    def _check_paused(self) -> None:
        left = self.paused_for()
        if left > 0:
            raise StoreDown(left)

    def _rest(self) -> float:
        with self._lock:
            pause = BACKOFF[min(self._down_step, len(BACKOFF) - 1)]
            self._down_step += 1
            self._down_until = self._monotonic() + pause
            return pause

    def _fine(self) -> None:
        if self._down_step:
            with self._lock:
                self._down_step = 0

    def _error_of(self, failure: S3Failure) -> ImproveError:
        if village_saves.store_down(failure):
            return StoreDown(self._rest())
        if failure.kind == s3_small.KIND_PRECONDITION:
            return Conflict()
        return Unreadable()

    def _get(self, key: str, max_bytes: int, *, codeless_missing: bool = False) -> S3Object | None:
        """객체 하나. `codeless_missing` 이면 오류 코드 없는 404(`NoSuchKey` 를 싣지 않는 저장소)도
        없음으로 본다 — 없을 수 있는 키(사진)만 그렇게 읽는다. 요약 · 첫 판은 HEAD 로 없음을
        본다."""
        try:
            found = self.drive.get(key, max_bytes=max_bytes)
        except S3Failure as caught:
            failure = caught
        else:
            self._fine()
            return found
        if codeless_missing and failure.kind == s3_small.KIND_OTHER and failure.status == 404:
            self._fine()
            return None
        raise self._error_of(failure)

    def _head(self, key: str) -> S3Head | None:
        try:
            found = self.drive.head(key)
        except S3Failure as caught:
            failure = caught
        else:
            self._fine()
            return found
        raise self._error_of(failure)

    def _delete(self, key: str) -> None:
        """객체 하나를 지운다. 오류 코드 없는 404(`NoSuchKey` 를 싣지 않는 저장소)도 없는 키 — 지운
        것으로 본다(영구 지우기는 없을 수 있는 사진 칸 키까지 지운다 — `purge_keys`)."""
        try:
            self.drive.delete(key)
        except S3Failure as caught:
            failure = caught
        else:
            self._fine()
            return
        if failure.kind == s3_small.KIND_OTHER and failure.status == 404:
            self._fine()
            return
        raise self._error_of(failure)

    def _landed(self, key: str, body: bytes, max_bytes: int) -> bool | None:
        """답이 끊긴 쓰기를 대 본다 — 제 것 참 · 남의 것 거짓 · 없음 None(본문 전체를 견주므로
        카드 판이면 `made` 를 대 본 것과 같다)."""
        found = self._get(key, max_bytes)
        if found is None:
            return None
        return found.body == body

    def _put(self, key: str, body: bytes, *, content_type: str, max_bytes: int) -> str:
        """덮어쓰는 PUT(요약 · 지움 표지 · 탐침만)."""
        try:
            etag = self.drive.put(
                key, body, content_type=content_type, max_bytes=max_bytes, if_none_match=False
            )
        except S3Failure as caught:
            failure = caught
        else:
            self._fine()
            return etag
        if failure.kind in (s3_small.KIND_UNREACHABLE, s3_small.KIND_TIMEOUT):
            if self._landed(key, body, max_bytes):
                return ""
        raise self._error_of(failure)

    def _put_new(self, key: str, body: bytes, *, content_type: str, max_bytes: int) -> bool:
        """새 객체로만 쓴다 — 들어갔으면 참, 이미 있으면(남의 것) 거짓. 조건 머리는 능력이 참이고
        탐침이 「거절」 이 아닐 때만 싣는다."""
        conditional = (self.probe() or _NO_PROBE).conditional
        trusted = self.conditional_put and conditional == "지킴"
        if not trusted and self._head(key) is not None:
            return False
        try:
            self.drive.put(
                key,
                body,
                content_type=content_type,
                max_bytes=max_bytes,
                if_none_match=self.conditional_put and conditional != "거절",
            )
        except S3Failure as caught:
            failure = caught
        else:
            self._fine()
            return True
        if failure.kind == s3_small.KIND_PRECONDITION:
            self._fine()
            return False
        if failure.kind in (s3_small.KIND_UNREACHABLE, s3_small.KIND_TIMEOUT):
            landed = self._landed(key, body, max_bytes)
            if landed is not None:
                return landed
        raise self._error_of(failure)

    # --- 탐침 ------------------------------------------------------------------------------
    def ensure_probe(self) -> ProbeResult:
        """조건부 쓰기 · 없는 키 · 지우기를 한 번 잰다(프로세스에 한 번 — 결과는 메모리).
        쓰기 메서드가 첫 쓰기 직전에 스스로 부른다. 저장소가 안 되면 결과 없이 `StoreDown`."""
        with self._probe_lock:
            held = self.probe()
            if held is not None:
                return held
            key = probe_key(secrets.token_hex(16))
            missing = self._probe_missing(key)
            self._put(key, b"{}", content_type=JSON_TYPE, max_bytes=64)
            conditional = self._probe_conditional(key)
            deleted = self._probe_delete(key)
            result = ProbeResult(self.clock(), conditional, missing, deleted)
            with self._lock:
                self._probe = result
            return result

    def _probe_missing(self, key: str) -> Literal["404", "403"] | None:
        try:
            self.drive.head(key)
        except S3Failure as caught:
            failure = caught
        else:
            return "404"
        if failure.kind == s3_small.KIND_AUTH:
            return "403"
        if village_saves.store_down(failure):
            raise self._error_of(failure)
        return None

    def _probe_conditional(self, key: str) -> Literal["지킴", "무시", "거절"]:
        """방금 쓴 키에 조건 머리를 싣고 다시 쓴다 — 412 · 409 면 지킴, 덮이면 무시, 그 밖의 거절
        (400 · 403 · 501 따위 — 같은 키를 머리 없이는 막 썼으니 머리를 받지 않는 것)이면 거절. 501
        (구현 안 됨)은 저장소 안 됨(5xx)보다 먼저 거절로 본다."""
        try:
            self.drive.put(key, b"{}", content_type=JSON_TYPE, max_bytes=64, if_none_match=True)
        except S3Failure as caught:
            failure = caught
        else:
            return "무시"
        if failure.kind == s3_small.KIND_PRECONDITION:
            return "지킴"
        if failure.status == 501:
            return "거절"
        if village_saves.store_down(failure):
            raise self._error_of(failure)
        return "거절"

    def _probe_delete(self, key: str) -> Literal["됨", "거절"]:
        try:
            self.drive.delete(key)
        except S3Failure as caught:
            failure = caught
        else:
            return "됨"
        if village_saves.store_down(failure):
            raise self._error_of(failure)
        return "거절"

    # --- 요약 ------------------------------------------------------------------------------
    def read_index(self, *, fresh: bool = True) -> Index:
        """요약. `fresh=False` 면 메모리 요약이 있으면 그것(S3 0). 처음엔 HEAD 로 보고, 다음부터는
        ETag 를 HEAD 로 대 본 뒤 다를 때만 받는다."""
        self._check_paused()
        held = self.memory_index()
        if not fresh and held is not None:
            return held
        with self._index_lock:
            self._sync()
            snapshot = self.memory_index()
        assert snapshot is not None
        return snapshot

    def _settle(self, book: _Book) -> None:
        """메모리 요약을 바꾼다(요약 잠금 안)."""
        with self._lock:
            self._book = book
            self._snapshot = book.snapshot()

    def _remote(self) -> tuple[_Book | None, S3Head | None]:
        """저장소의 요약 — (요약, 머리). 없으면 (None, None)."""
        head = self._head(INDEX_KEY)
        if head is None:
            return None, None
        found = self._get(INDEX_KEY, INDEX_MAX_BYTES)
        if found is None:
            raise Unreadable()
        remote = _book_from(found.body)
        remote.etag = found.etag
        return remote, head

    def _sync(self) -> None:
        """저장소 요약과 맞춘다(요약 잠금 안). 처음이면 앞으로 줍고, 바뀐 것이 있으면 쓴다 — 맞추기
        실패는 올리고, 쓰기 실패는 메모리에 남겨 다음에 다시 쓴다(물러남은 걸린다)."""
        book = self._book
        if book is None:
            remote, _head = self._remote()
            fresh_book = remote if remote is not None else _Book()
            self._scan_forward(fresh_book)
            book = fresh_book
        else:
            head = self._head(INDEX_KEY)
            if head is None:
                book.dirty = book.dirty or bool(book.rows or book.purged)
                book.etag = None
            elif head.etag != book.etag or not head.etag:
                remote, _ = self._remote()
                if remote is not None:
                    remote.dirty = remote.merge(book) or (book.dirty and not remote.read_only)
                    book = remote
            self._settle(book)
        if book.dirty and not book.read_only and switch() == "on":
            try:
                self._flush(book)
            except ImproveError:
                return

    def _flush(self, book: _Book) -> None:
        """메모리 요약을 쓴다(요약 잠금 안) — `ver` 를 하나 올린다."""
        ver = book.ver + 1
        body = book.body(ver)
        if len(body) > INDEX_MAX_BYTES:
            raise BadValue("index")
        etag = self._put(INDEX_KEY, body, content_type=JSON_TYPE, max_bytes=INDEX_MAX_BYTES)
        book.ver = ver
        book.etag = etag or None
        book.dirty = False
        self._settle(book)

    def _commit(self, change: Callable[[_Book], bool]) -> None:
        """메모리 요약을 고치고 저장소에 맞춰 쓴다. 쓰기가 실패해도 메모리는 남는다(다음 쓰기 ·
        읽기가 다시 쓴다) — 카드 판(정본)은 이미 들어갔다."""
        with self._index_lock:
            try:
                book = self._loaded()
            except ImproveError:
                return
            if change(book):
                book.dirty = True
            self._settle(book)
            try:
                self._sync()
            except ImproveError:
                return

    def _loaded(self) -> _Book:
        """메모리 요약(요약 잠금 안) — 아직 없으면 처음 읽기(앞으로 줍기)부터 한다."""
        if self._book is None:
            self._sync()
        if self._book is None:
            raise Unreadable()
        return self._book

    def _scan_forward(self, book: _Book) -> None:
        """요약 뒤에 쓰인 카드 · 지움 표지를 `next` 부터 줍는다 — 빈 번호가 `REBUILD_GAP` 번
        이어지면 멈춘다(요약 잠금 안). 다 주운 뒤에만 메모리 요약으로 둔다 — 도중에 실패하면 다음
        읽기가 처음부터 다시 줍는다."""
        no, empties = book.next, 0
        while empties < REBUILD_GAP and no <= NUMBER_MAX:
            if no in book.rows or no in book.purged:
                no += 1
                continue
            if self._head(card_key(no, 1)) is not None:
                self._adopt(book, no, 1)
                empties = 0
            elif self._head(purged_key(no)) is not None:
                book.purged[no] = 0
                book.next = max(book.next, no + 1)
                book.dirty = True
                empties = 0
            else:
                empties += 1
            no += 1
        self._settle(book)

    def _latest_rev(self, no: int, start: int) -> int:
        """`start` 판부터 앞으로 HEAD 로 주워 마지막 판 번호."""
        rev = start
        while rev < NUMBER_MAX and self._head(card_key(no, rev + 1)) is not None:
            rev += 1
        return rev

    def _adopt(self, book: _Book, no: int, start: int) -> Card | None:
        """요약에 없거나 낡은 카드를 저장소 판으로 줍는다(요약 잠금 안). 못 읽으면 번호만 넘긴다."""
        rev = self._latest_rev(no, start)
        book.next = max(book.next, no + 1)
        try:
            card = self._read_rev(no, rev)
        except (Unreadable, ReadOnly, Gone):
            book.dirty = True
            return None
        if book.keep(row_of(card)):
            book.dirty = True
        return card

    def _heal(self, no: int) -> Card | None:
        """그 카드를 앞으로 주워 요약 줄을 고친다(쓰기 · 정리 · 번호 잡기가 부른다)."""
        with self._index_lock:
            book = self._loaded()
            held = book.rows.get(no)
            card = self._adopt(book, no, held.rev if held is not None else 1)
            self._settle(book)
            if book.dirty and not book.read_only and switch() == "on":
                try:
                    self._sync()
                except ImproveError:
                    pass
            return card

    # --- 카드 읽기 ----------------------------------------------------------------------------
    def _read_rev(self, no: int, rev: int) -> Card:
        """판 하나(몸통 LRU — (번호, 판)은 바뀌지 않는다). 꼴 검사 뒤 전 · 후 날짜도 쓰기와 같은
        `improve_range.check_dates` 로 대 보고, 어긋나면 그 카드만 「읽지 못함」 이다."""
        with self._lock:
            cached = self._cards.get((no, rev))
            if cached is not None:
                self._cards.move_to_end((no, rev))
                return cached
        found = self._get(card_key(no, rev), CARD_MAX_BYTES)
        if found is None:
            raise Gone()
        card = read_card_bytes(found.body, no, rev)
        problem = improve_range.check_dates(
            card.before, card.after, self._read_day(), has_after_photo=card.n_after > 0
        )
        if problem is not None:
            raise Unreadable()
        self._remember(card)
        return card

    def _read_day(self) -> date:
        """읽기 날짜 검사의 오늘 — 저장소 시계의 한국 날짜에 하루를 더 준다. 쓴 서버의 업무 오늘
        (벽시계)과 읽는 서버의 시계가 조금 달라도 방금 쓴 판을 「읽지 못함」 으로 두지 않게."""
        return self.clock().astimezone(KST).date() + timedelta(days=1)

    def _remember(self, card: Card) -> None:
        with self._lock:
            self._cards[(card.no, card.rev)] = card
            self._cards.move_to_end((card.no, card.rev))
            while len(self._cards) > CARD_CACHE:
                self._cards.popitem(last=False)

    def read_card(self, no: int, *, rev: int | None = None) -> Card:
        """카드 한 판. `rev` 가 None 이면 요약의 판(메모리 요약 — 없거나 줄이 없으면 저장소에
        대 본다)."""
        self._check_paused()
        if not _is_number(no) or not (rev is None or _is_number(rev)):
            raise Gone()
        if rev is not None:
            return self._read_rev(no, rev)
        return self._latest(no, fresh=False)

    def _latest(self, no: int, *, fresh: bool) -> Card:
        index = self.read_index(fresh=fresh)
        if no in index.purged:
            raise Gone()
        row = index.row(no)
        if row is None and not fresh:
            index = self.read_index(fresh=True)
            if no in index.purged:
                raise Gone()
            row = index.row(no)
        if row is None:
            card = self._heal(no) if self._head(card_key(no, 1)) is not None else None
            if card is None:
                raise Gone()
            return card
        return self._read_rev(no, row.rev)

    def read_photo(self, no: int, pid: int, size: Size) -> bytes:
        """사진 바이트(미리보기는 LRU). 없거나(코드 없는 404 포함) 머리가 `FF D8 FF` 가 아니면
        `Gone`."""
        self._check_paused()
        if not _is_number(no) or not _is_number(pid) or size not in _SIZES:
            raise Gone()
        if size == "t":
            with self._lock:
                cached = self._thumbs.get((no, pid))
                if cached is not None:
                    self._thumbs.move_to_end((no, pid))
                    return cached
        limit = VIEW_MAX_BYTES if size == "v" else THUMB_MAX_BYTES
        found = self._get(photo_key(no, pid, size), limit, codeless_missing=True)
        if found is None or not found.body.startswith(_JPEG_HEAD):
            raise Gone()
        if size == "t":
            with self._lock:
                self._thumbs[(no, pid)] = found.body
                while len(self._thumbs) > THUMB_CACHE:
                    self._thumbs.popitem(last=False)
        return found.body

    def _forget(self, no: int) -> None:
        with self._lock:
            for key in [key for key in self._cards if key[0] == no]:
                del self._cards[key]
            for key in [key for key in self._thumbs if key[0] == no]:
                del self._thumbs[key]

    # --- 분류 ------------------------------------------------------------------------------
    def read_categories(self) -> CategoryBook:
        """최신 분류 판. 판이 하나도 없으면(`r000001` HEAD 404) 씨앗으로 첫 판을 한 번 쓰고, 올린
        `cats_rev` 를 요약에 곧바로 쓴다(`write_categories` 와 같이) — 다음 읽기가 요약을 쓰며 `ver`
        를 올려 바뀐 카드 없이 엑셀이 `stale` 이 되지 않게."""
        self._check_paused()
        with self._cats_lock:
            book = self._categories(seed=True)
        if book.seeded:
            self._commit(lambda held: _raise_cats(held, book.rev))
        return book

    def _categories(self, *, seed: bool = False) -> CategoryBook:
        """최신 분류 판(분류 잠금 안). 씨앗은 `read_categories` 만 쓴다(`seeded` 를 받게)."""
        index = self.read_index(fresh=False)
        with self._lock:
            cached = self._cats
        rev = max(index.cats_rev, cached.rev if cached is not None else 0)
        rev = self._latest_category(rev)
        if rev == 0:
            return self._seed() if seed else CategoryBook(0, ())
        if cached is not None and cached.rev == rev:
            return cached
        found = self._get(category_key(rev), CATEGORY_MAX_BYTES)
        if found is None:
            raise Unreadable()
        book = _categories_from(found.body, rev)
        self._keep_categories(book)
        return book

    def _latest_category(self, rev: int) -> int:
        while rev < NUMBER_MAX and self._head(category_key(rev + 1)) is not None:
            rev += 1
        return rev

    def _keep_categories(self, book: CategoryBook) -> None:
        with self._lock:
            self._cats = CategoryBook(book.rev, book.items)
        with self._index_lock:
            held = self._book
            if held is not None and held.cats_rev < book.rev:
                held.cats_rev = book.rev
                held.dirty = True
                self._settle(held)

    def _seed(self) -> CategoryBook:
        """씨앗으로 첫 분류 판(분류 잠금 안). 빈 씨앗 · 끄개 read 면 쓰지 않는다. 능력이 참이면
        탐침을 먼저 돈다 — 조건 머리를 거절하는 저장소에서도 첫 판이 서게. 진 쪽은 이긴 판을
        읽는다."""
        items = seed_items(self.seed_path)
        if not items or switch() != "on":
            return CategoryBook(0, ())
        body = _category_bytes(1, items)
        if len(body) > CATEGORY_MAX_BYTES:
            return CategoryBook(0, ())
        key = category_key(1)
        if self.conditional_put:
            self.ensure_probe()
        if self._put_new(key, body, content_type=JSON_TYPE, max_bytes=CATEGORY_MAX_BYTES):
            book = CategoryBook(1, items, seeded=True, seed_bytes=len(body))
        else:
            found = self._get(key, CATEGORY_MAX_BYTES)
            if found is None:
                raise Unreadable()
            book = _categories_from(found.body, 1)
        self._keep_categories(book)
        return book

    def _check_cat(self, cat: int | None) -> None:
        with self._cats_lock:
            book = self._categories()
        live = {item.id for item in book.live()}
        if (live and cat not in live) or (not live and cat is not None):
            raise Refused("cat_unknown", field="cat")

    def write_categories(
        self, *, base_rev: int, items: Sequence[CategoryInput], who: Writer
    ) -> CategoryBook:
        """분류 판 하나를 넣는다(지우기 없음 — `retired`). 본 판이 다르면 `Conflict`."""
        self._check_paused()
        _check_writer(who)
        with self._cats_lock:
            self._prepare()
            current = self._categories()
            if current.rev != base_rev:
                raise Conflict()
            made = _category_list(current, items)
            rev = current.rev + 1
            if rev > NUMBER_MAX:
                raise BadValue("rev")
            body = _category_bytes(rev, made)
            if len(body) > CATEGORY_MAX_BYTES:
                raise BadValue("items")
            key = category_key(rev)
            if not self._put_new(key, body, content_type=JSON_TYPE, max_bytes=CATEGORY_MAX_BYTES):
                raise Conflict()
            book = CategoryBook(rev, made)
            self._keep_categories(book)
        self._commit(lambda held: _raise_cats(held, rev))
        return book

    # --- 쓰기 ------------------------------------------------------------------------------
    def _prepare(self) -> None:
        """쓰기 앞 — 물러남 · 보기만 요약을 보고, 첫 쓰기면 탐침을 한 번 돈다."""
        self._check_paused()
        index = self.read_index(fresh=True)
        if index.read_only:
            raise ReadOnly()
        self.ensure_probe()

    def _next(self, old: Card, who: Writer, **changes: Any) -> Card:
        values: dict[str, Any] = {name: getattr(old, name) for name in _FIELDS}
        values.update(changes)
        values.update(rev=old.rev + 1, made=_new_made(), at=_stamp_of(self.clock()), by=who.key)
        if not values["photos_after"]:
            values["after"] = None
        return Card(**values, extra=old.extra)

    def _write(self, old: Card, new: Card) -> Card:
        """`r<N+1>` 을 새 객체로 쓰고 요약을 고친다(카드 잠금 안). 이미 있으면 그 카드를 앞으로
        주워 요약을 고친 뒤 `Conflict`."""
        if new.rev > NUMBER_MAX:
            raise BadValue("rev")
        body = card_bytes(new)
        if len(body) > CARD_MAX_BYTES:
            raise BadValue("card")
        key = card_key(new.no, new.rev)
        if not self._put_new(key, body, content_type=JSON_TYPE, max_bytes=CARD_MAX_BYTES):
            self._heal(old.no)
            raise Conflict()
        self._remember(new)
        self._commit(lambda book: book.keep(row_of(new)))
        return new

    def _change(self, no: int, who: Writer, build: Callable[[Card], Card | None]) -> Card:
        self._check_paused()
        _check_writer(who)
        if not _is_number(no):
            raise Gone()
        with self.card_lock(no):
            self._prepare()
            old = self._latest(no, fresh=True)
            new = build(old)
            return old if new is None else self._write(old, new)

    def create_card(self, draft: CardDraft, *, who: Writer) -> Card:
        """새 카드 — 요약의 `next` 부터 첫 판을 조건부로 써서 번호를 잡는다."""
        self._check_paused()
        _check_writer(who)
        if who.key == SYSTEM_KEY:
            raise BadValue("who")
        clean = _check_draft(draft)
        with self._create_lock:
            self._prepare()
            self._check_cat(clean.cat)
            card = self._claim(clean, who)
        self._remember(card)
        self._commit(lambda book: book.keep(row_of(card)))
        return card

    def _claim(self, draft: CardDraft, who: Writer) -> Card:
        """번호 잡기 — 첫 판을 조건부로 쓴다. 이미 있거나(남의 것) 지움 표지가 서 있으면 다음 번호.
        지운 번호는 첫 판이 걷혀 있으므로 표지를 먼저 HEAD 로 본다."""
        index = self.read_index(fresh=False)
        no = index.next
        for _ in range(CREATE_TRIES):
            if no > NUMBER_MAX:
                raise BadValue("no")
            if index.row(no) is not None or no in index.purged:
                no += 1
                continue
            if self._head(purged_key(no)) is not None:
                self._note_purged(no)
                index = self.read_index(fresh=False)
                no += 1
                continue
            card = _first_card(no, draft, who, _stamp_of(self.clock()))
            body = card_bytes(card)
            if len(body) > CARD_MAX_BYTES:
                raise BadValue("card")
            with self.card_lock(no):
                key = card_key(no, 1)
                taken = not self._put_new(
                    key, body, content_type=JSON_TYPE, max_bytes=CARD_MAX_BYTES
                )
            if not taken:
                return card
            self._heal(no)
            index = self.read_index(fresh=False)
            no += 1
        raise Conflict()

    def _note_purged(self, no: int) -> None:
        """요약이 모르던 지움 표지를 메모리 요약에 얹는다(다음 요약 쓰기가 싣는다)."""
        with self._index_lock:
            book = self._loaded()
            if no not in book.purged:
                book.dirty = _mark_purged(book, no, 0)
            self._settle(book)

    def edit_card(self, no: int, *, base_rev: int, change: CardChange, who: Writer) -> Card:
        """글 고치기 — 본 판(`base_rev`)이 최신이 아니면 `Conflict`."""
        title = None
        if change.title is not None:
            title = _check_text(change.title, TITLE_MAX + 1_000, "title", blank=False).strip()
            if len(title) > TITLE_MAX:
                raise BadValue("title")
        if change.text is not None:
            _check_text(change.text, TEXT_MAX, "text", blank=True)
        if change.set_cat and not (change.cat is None or _is_number(change.cat)):
            raise BadValue("cat")
        for name, value in (("before", change.before), ("after", change.after)):
            if value is not None and (not isinstance(value, date) or isinstance(value, datetime)):
                raise BadValue(name)

        def build(old: Card) -> Card:
            if old.rev != base_rev:
                raise Conflict()
            if change.set_cat:
                self._check_cat(change.cat)
            changes: dict[str, Any] = {}
            if title is not None:
                changes["title"] = title
            if change.text is not None:
                changes["text"] = change.text
            if change.set_cat:
                changes["cat"] = change.cat
            if change.before is not None:
                changes["before"] = change.before
            if change.set_after:
                changes["after"] = change.after
            return self._next(old, who, **changes)

        return self._change(no, who, build)

    def hide_card(self, no: int, *, who: Writer) -> Card:
        """숨김 — 새 판. 이미 숨김이면 새 판 없이 그대로."""

        def build(old: Card) -> Card | None:
            if old.hidden:
                return None
            return self._next(old, who, hidden_at=_stamp_of(self.clock()), hidden_by=who.key)

        return self._change(no, who, build)

    def restore_card(self, no: int, *, who: Writer) -> Card:
        """되살림 — 새 판. 숨김이 아니면 그대로."""

        def build(old: Card) -> Card | None:
            if not old.hidden:
                return None
            return self._next(old, who, hidden_at=None, hidden_by=None)

        return self._change(no, who, build)

    def add_photo(
        self, no: int, side: Side, *, view: bytes, thumb: bytes, who: Writer, today: date
    ) -> Card:
        """사진 한 장 — 사진 칸 `photo_next` 부터 두 벌을 조건부로 쓰고(있으면 다음 칸,
        `ORPHAN_SPAN` 칸까지) 판을 쓴다. 판 쓰기가 분명히 실패하면 이 요청이 만든 사진 키만 지운다
        — 저장소 안 됨이면 판이 들어갔는지 모르므로 두고(고아는 영구 지우기 · 다음 칸이 걷는다).
        첫 후 사진의 후 날짜는 `today` 이되 전 날짜보다 앞이면 전 날짜다."""
        if side not in _SIDES:
            raise BadValue("side")
        for body, limit in ((view, VIEW_MAX_BYTES), (thumb, THUMB_MAX_BYTES)):
            if not isinstance(body, bytes) or not body.startswith(_JPEG_HEAD) or len(body) > limit:
                raise BadValue("photo")
        if not isinstance(today, date) or isinstance(today, datetime):
            raise BadValue("today")

        def build(old: Card) -> Card:
            held = old.photos_before if side == "before" else old.photos_after
            if len(held) >= PHOTOS_PER_SIDE:
                raise Refused("photos_full", field="photo")
            pid, made = self._place_photo(old, view, thumb)
            changes: dict[str, Any] = {"photo_next": pid + 1}
            if side == "before":
                changes["photos_before"] = (*old.photos_before, pid)
            else:
                changes["photos_after"] = (*old.photos_after, pid)
                if old.after is None:
                    changes["after"] = max(today, old.before)
            made_keys.extend(made)
            return self._next(old, who, **changes)

        made_keys: list[str] = []
        try:
            return self._change(no, who, build)
        except StoreDown:
            raise
        except ImproveError:
            for key in made_keys:
                try:
                    self._delete(key)
                except ImproveError:
                    break
            raise

    def _place_photo(self, old: Card, view: bytes, thumb: bytes) -> tuple[int, tuple[str, ...]]:
        """빈 사진 칸을 찾아 두 벌을 쓴다 — (칸, 만든 키)."""
        top = min(old.photo_next + ORPHAN_SPAN - 1, NUMBER_MAX)
        for pid in range(old.photo_next, top + 1):
            small = photo_key(old.no, pid, "t")
            if not self._put_new(small, thumb, content_type=JPEG_TYPE, max_bytes=THUMB_MAX_BYTES):
                continue
            large = photo_key(old.no, pid, "v")
            try:
                placed = self._put_new(
                    large, view, content_type=JPEG_TYPE, max_bytes=VIEW_MAX_BYTES
                )
            except ImproveError:
                self._quiet_delete(small)
                raise
            if placed:
                return pid, (small, large)
            self._quiet_delete(small)
        raise Conflict()

    def _quiet_delete(self, key: str) -> None:
        try:
            self._delete(key)
        except ImproveError:
            pass

    def remove_photo(self, no: int, pid: int, *, who: Writer) -> Card:
        """사진 빼기 — 새 판에서 빠지고 `removed` 에 붙는다. 객체는 지우지 않는다."""

        def build(old: Card) -> Card:
            if pid in old.photos_before:
                side: Side = "before"
            elif pid in old.photos_after:
                side = "after"
            else:
                raise Gone()
            first = tuple(item for item in old.photos_before if item != pid)
            second = tuple(item for item in old.photos_after if item != pid)
            gone = (*old.removed, RemovedPhoto(pid, side, old.rev + 1))
            return self._next(old, who, photos_before=first, photos_after=second, removed=gone)

        return self._change(no, who, build)

    def restore_photo(self, no: int, pid: int, *, who: Writer, today: date | None = None) -> Card:
        """뺀 사진 되살림 — 그쪽 맨 끝에 붙는다. 그쪽이 3장이면 `photos_full`, 객체가 없으면
        `Gone`. 후 사진이 0장이던 카드는 후 날짜를 `today`(없으면 저장소 시계의 한국 날)로
        채우되 전 날짜보다 앞이면 전 날짜로 채운다(판 읽기 검사가 받는 판만 쓴다)."""

        def build(old: Card) -> Card:
            entry = next((item for item in old.removed if item.pid == pid), None)
            if entry is None:
                raise Gone()
            held = old.photos_before if entry.side == "before" else old.photos_after
            if len(held) >= PHOTOS_PER_SIDE:
                raise Refused("photos_full", field="photo")
            for size in _SIZES:
                if self._head(photo_key(no, pid, size)) is None:
                    raise Gone()
            rest = tuple(item for item in old.removed if item.pid != pid)
            changes: dict[str, Any] = {"removed": rest}
            if entry.side == "before":
                changes["photos_before"] = (*old.photos_before, pid)
            else:
                changes["photos_after"] = (*old.photos_after, pid)
                if old.after is None:
                    day = today or self.clock().astimezone(KST).date()
                    changes["after"] = max(day, old.before)
            return self._next(old, who, **changes)

        return self._change(no, who, build)

    # --- 정리 몫(io/improve_cleanup 이 카드 잠금 안에서 부른다) -------------------------------
    def head(self, key: str) -> S3Head | None:
        """머리 하나 — 정리가 판의 놓인 시각과 저장소 시각을 본다(실패는 이 저장의 예외)."""
        self._check_paused()
        return self._head(key)

    def heal(self, no: int) -> None:
        """그 카드를 앞으로 주워 요약 줄을 고친다(정리가 뒤 판을 만났을 때)."""
        self._check_paused()
        self._heal(no)

    def drop_removed(self, no: int, pids: Sequence[int], *, base_rev: int) -> int:
        """뺀 사진 칸들의 두 벌을 지우고 `removed` 에서 걷은 새 판을 쓴다(쓴 사람 = 시스템). 본 판이
        최신이 아니거나 뒤 판이 서 있으면 `Conflict`. 지운 키 수."""
        self._check_paused()
        with self.card_lock(no):
            self._prepare()
            card = self._latest(no, fresh=True)
            if card.rev != base_rev:
                raise Conflict()
            gone = sorted({item.pid for item in card.removed} & set(pids))
            if not gone:
                return 0
            if self._head(card_key(no, card.rev + 1)) is not None:
                self._heal(no)
                raise Conflict()
            keys = [photo_key(no, pid, size) for pid in gone for size in _SIZES]
            for key in keys:
                self._delete(key)
            self._forget(no)
            rest = tuple(item for item in card.removed if item.pid not in gone)
            self._write(card, self._next(card, SYSTEM_WRITER, removed=rest))
            return len(keys)

    def purge_plan(self, no: int) -> PurgePlan:
        """영구 지우기 미리 보기 — 실행과 같은 키 함수. 숨기지 않은 카드면 `not_hidden`."""
        self._check_paused()
        if not _is_number(no):
            raise Gone()
        card = self._latest(no, fresh=True)
        return _plan_of(card)

    def purge_card(self, no: int, *, expect_rev: int, who: Writer) -> int:
        """영구 지우기 — 표지 → r<N+1> 다시 HEAD → 사진 → 판 → 요약 `purged`. 지운 키 수."""
        self._check_paused()
        _check_writer(who)
        if not _is_number(no):
            raise Gone()
        with self.card_lock(no):
            self._prepare()
            card = self._latest(no, fresh=True)
            plan = _plan_of(card)
            if card.rev != expect_rev:
                raise Conflict()
            return self._purge_now(card, plan)

    def _purge_now(self, card: Card, plan: PurgePlan) -> int:
        """지우기 차례(카드 잠금 안). 뒤 판이 서 있으면 표지를 지우고 물러선다."""
        mark = purged_key(card.no)
        self._put(mark, b"{}", content_type=JSON_TYPE, max_bytes=64)
        if self._head(card_key(card.no, card.rev + 1)) is not None:
            self._delete(mark)
            self._heal(card.no)
            raise Conflict()
        for key in plan.keys:
            self._delete(key)
        self._forget(card.no)
        self._commit(lambda book: _mark_purged(book, card.no, card.rev))
        return len(plan.keys)


_NO_PROBE: Final = ProbeResult(datetime(1970, 1, 1, tzinfo=timezone.utc), None, None, None)
_FIELDS: Final = (
    "no",
    "rev",
    "made",
    "at",
    "by",
    "owner",
    "author",
    "floor",
    "x",
    "y",
    "canvas_w",
    "canvas_h",
    "around",
    "around_day",
    "title",
    "text",
    "cat",
    "before",
    "after",
    "photos_before",
    "photos_after",
    "photo_next",
    "hidden_at",
    "hidden_by",
    "removed",
)


def _first_card(no: int, draft: CardDraft, who: Writer, at: str) -> Card:
    return Card(
        no=no,
        rev=1,
        made=_new_made(),
        at=at,
        by=who.key,
        owner=who.key,
        author=who.name,
        floor=draft.floor,
        x=draft.x,
        y=draft.y,
        canvas_w=draft.canvas_w,
        canvas_h=draft.canvas_h,
        around=draft.around,
        around_day=draft.around_day,
        title=draft.title,
        text=draft.text,
        cat=draft.cat,
        before=draft.before,
        after=None,
        photos_before=(),
        photos_after=(),
        photo_next=1,
        hidden_at=None,
        hidden_by=None,
        removed=(),
    )


def _plan_of(card: Card) -> PurgePlan:
    if not card.hidden:
        raise Refused("not_hidden")
    keys = purge_keys(card.no, last_rev=card.rev, photo_next=card.photo_next)
    photos = card.n_before + card.n_after + len(card.removed)
    return PurgePlan(card.no, card.rev, keys, photos)


def _mark_purged(book: _Book, no: int, rev: int) -> bool:
    book.rows.pop(no, None)
    book.purged[no] = max(book.purged.get(no, 0), rev)
    book.next = max(book.next, no + 1)
    return True


def _raise_cats(book: _Book, rev: int) -> bool:
    if book.cats_rev >= rev:
        return False
    book.cats_rev = rev
    return True


def _category_list(current: CategoryBook, items: Sequence[CategoryInput]) -> tuple[Category, ...]:
    """분류 판 본문 → 새 목록(차례 = `order`). 업무 거절은 `Refused`, 꼴은 `BadValue`."""
    if len(items) > CATEGORY_ITEMS:
        raise Refused("cat_too_many", field="items")
    known = {item.id for item in current.items}
    top = max(known, default=0)
    seen: set[int] = set()
    letters: dict[str, int] = {}
    made: list[Category] = []
    for index, item in enumerate(items):
        if not isinstance(item, CategoryInput) or not isinstance(item.retired, bool):
            raise BadValue("items")
        if not _is_text(item.name, CATEGORY_NAME_MAX + 1_000) or not item.name.strip():
            raise Refused("cat_name_blank", field="name", index=index)
        name = item.name.strip()
        if len(name) > CATEGORY_NAME_MAX:
            raise BadValue("name")
        if not _is_text(item.letter, CATEGORY_LETTER_MAX + 1_000):
            raise BadValue("letter")
        letter = item.letter.strip()
        if len(letter) > CATEGORY_LETTER_MAX:
            raise BadValue("letter")
        if not letter and not item.retired:
            raise Refused("cat_letter_blank", field="letter", index=index)
        if item.id is None:
            top += 1
            ident = top
        elif not _is_number(item.id) or item.id not in known or item.id in seen:
            raise BadValue("items")
        else:
            ident = item.id
        seen.add(ident)
        if not item.retired:
            if letter in letters:
                raise Refused("cat_letter_dup", field="letter", index=index)
            letters[letter] = index
        made.append(Category(ident, name, letter, index + 1, item.retired))
    if not known <= seen or top > NUMBER_MAX:
        raise BadValue("items")
    return tuple(made)
