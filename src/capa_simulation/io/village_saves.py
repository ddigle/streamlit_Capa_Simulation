# Purpose: 텃밭마을 저장 객체의 열쇠 · 꼴 · 읽고 쓰기(S3 경계).

"""텃밭마을(커뮤니티 게임)의 저장 — 사람마다 작은 JSON 하나.

운영 버킷의 `community/` 접두 아래 셋이다. 이미 쓰는 접두(세대 · 스냅샷 · `access/` · `secrets/` ·
`modules/` · `audit/` · `extra_process/`) 밖이라 하루 한 번 정리가 보지도 지우지도 않는다.

- `community/saves/<열쇠>.json` — 그 사람의 지금 판과 별명. `{"format":1,"rev","made","saved_at",
  "name","save"}`. `rev` 는 판 번호, `made` 는 그 판을 마지막으로 바꾼 창의 차례표(개발자가
  되살릴 때는 한 번도 쓴 적 없는 글), `save` 는 게임 판 그대로다.
- `community/days/<열쇠>/<0~6>.json` — 하루 한 벌 앞 판(요일 자리 일곱, 월 0). 같은 꼴이다.
- `community/names.json` — 별명 겹침을 막는 표 `{"format":1,"names":{"<열쇠>":"별명"}}`. 사람
  파일의 별명이 진짜이고 이것은 파생물이다.

**열쇠.** 정규화한 loginid(`auth.access.normalize_loginid`)에서 셈한 값이다 — 대소문자 · 앞뒤 공백만
다른 같은 사람이 한 파일을 쓴다. 파일 이름과 본문 어디에도 loginid 를 적지 않는다. 셈은 가리개이지
잠금이 아니다(loginid 목록이 있으면 맞춰 볼 수 있다 — 공개 범위는 버킷 권한이 정한다). 개발자는
`scripts/village_save_name.py` 로 찾는다.

**읽기 판정.** 객체 없음(`None`)만 「없음」 이다. 꼴이 어긋난 본문은 `BrokenSave` 이고 부르는 쪽이
덮지 않는다. 예외 글 · 사슬에 본문을 남기지 않는다(`json.JSONDecodeError.doc` 은 글 전체를 든다).

**켜지는 곳**(`place`). 통합인증이 켜져 있고 동기화 모드가 `managed` 인 서버뿐이다. 켜짐인데 설정이
어긋나면 `unset` 이다 — 꺼짐과 가르는 까닭은 부르는 쪽이 옛 브라우저 저장으로 떨어지지 않고
기다리게 하려는 것이다.

S3 부르기는 `io/s3_small` 그대로다(블로킹 — 이벤트 루프에서 부르지 않는다). 무거운 설정 모듈은 함수
안에서 불러온다.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Final, Literal, TypeGuard

from capa_simulation.auth.access import normalize_loginid
from capa_simulation.io import s3_small
from capa_simulation.io.s3_small import S3Failure, S3Target
from capa_simulation.korea_time import KST

PREFIX: Final = "community/"
SAVES_PREFIX: Final = f"{PREFIX}saves/"
DAYS_PREFIX: Final = f"{PREFIX}days/"
NAMES_KEY: Final = f"{PREFIX}names.json"
FORMAT: Final = 1
# 게임 판의 판 번호 — 서버는 판 안에서 이 칸만 본다.
SAVE_VERSION: Final = 2
# 브라우저 `Number.MAX_SAFE_INTEGER`.
MAX_REV: Final = 2**53 - 1
TICKET_CHARS: Final = 64

Place = Literal["off", "unset", "ready"]


class BrokenSave(ValueError):
    """파일은 있는데 꼴이 어긋남(모르는 형식 포함). 글에 본문을 싣지 않는다."""


# --- 열쇠 ---------------------------------------------------------------------------------
def person_id(loginid: str) -> str:
    """사람 하나 → 늘 해시인 열쇠. loginid 꼴이 아니면 `ValueError`(값은 싣지 않는다)."""
    key = normalize_loginid(loginid)
    if key is None:
        raise ValueError("loginid 꼴이 아니다")
    return hashlib.sha256(f"capa-village:{key}".encode()).hexdigest()[:32]


def object_name(loginid: str) -> str:
    """파일 이름이자 이름 표의 열쇠."""
    return person_id(loginid)


def person_of(name: str) -> str:
    """이름 표의 열쇠 → `person_id`."""
    return name


def save_key(name: str) -> str:
    return f"{SAVES_PREFIX}{name}.json"


def day_key(name: str, weekday: int) -> str:
    """하루치 앞 판의 자리(월 0 ~ 일 6)."""
    return f"{DAYS_PREFIX}{name}/{weekday}.json"


# --- 꼴 -----------------------------------------------------------------------------------
@dataclass(frozen=True)
class SaveFile:
    """사람 파일 한 벌. 판 · 별명 · 차례표는 repr 에 나오지 않는다."""

    rev: int
    made: str = field(repr=False)
    saved_at: str
    name: str | None = field(repr=False)
    save: bytes = field(repr=False)


def valid_rev(value: object) -> TypeGuard[int]:
    """판 번호인가 — 0 보다 큰 안전 정수."""
    return isinstance(value, int) and not isinstance(value, bool) and 0 < value <= MAX_REV


def valid_ticket(value: object) -> TypeGuard[str]:
    """차례표 꼴인가 — 빈 글이 아니고 길지 않으며 파일에 적을 수 있는 글(짝 없는 반쪽 글자 없음)."""
    if not isinstance(value, str) or not 0 < len(value) <= TICKET_CHARS:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def pack(value: object) -> bytes:
    """빈칸 없는 JSON 바이트. NaN · 무한 · 짝 없는 반쪽 글자는 `ValueError` 다."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )


def pack_save(value: object) -> bytes | None:
    """게임 판 → 쥘 바이트. 물건이 아니거나 판 번호가 다르거나 글로 못 바꾸면 `None`."""
    if not isinstance(value, dict) or value.get("v") != SAVE_VERSION:
        return None
    try:
        return pack(value)
    except (ValueError, RecursionError):
        return None


def _refuse_constant(_name: str) -> Any:
    raise ValueError


def _document(body: bytes) -> dict[str, Any]:
    """이 판이 아는 형식의 JSON 물건. 손으로 고친 파일의 BOM 은 받는다."""
    try:
        value = json.loads(body.decode("utf-8-sig"), parse_constant=_refuse_constant)
    except (ValueError, RecursionError):
        value = None
    # 처리 블록 밖에서 올린다 — 예외 사슬에 본문을 남기지 않게.
    if not isinstance(value, dict) or value.get("format") != FORMAT:
        raise BrokenSave("저장 파일의 꼴이 아니다")
    return value


def read_save(body: bytes) -> SaveFile:
    """사람 파일을 읽는다 — 어긋나면 `BrokenSave`. 별명 칸이 글이 아니면 별명만 없음으로 본다."""
    document = _document(body)
    rev, made = document.get("rev"), document.get("made")
    save = pack_save(document.get("save"))
    if save is None or not valid_rev(rev) or not valid_ticket(made):
        raise BrokenSave("저장 파일의 칸이 어긋난다")
    name, saved_at = document.get("name"), document.get("saved_at")
    return SaveFile(
        rev=rev,
        made=made,
        saved_at=saved_at if isinstance(saved_at, str) else "",
        name=name if isinstance(name, str) and name else None,
        save=save,
    )


def write_save(file: SaveFile) -> bytes:
    """사람 파일 바이트 — 판 바이트는 다시 풀지 않고 끼운다. 판이 없으면 던진다(판이 빈 파일은
    다음에 깨진 것으로 읽혀 그 사람이 갇힌다)."""
    if not file.save or not valid_rev(file.rev) or not valid_ticket(file.made):
        raise ValueError("판이 없는 파일은 쓰지 않는다")
    head = pack(
        {
            "format": FORMAT,
            "rev": file.rev,
            "made": file.made,
            "saved_at": file.saved_at,
            "name": file.name,
        }
    )
    return head[:-1] + b',"save":' + file.save + b"}"


def read_names(body: bytes) -> dict[str, str]:
    """이름 표(열쇠 → 별명). 표의 꼴이 어긋나면 `BrokenSave`, 글이 아닌 줄은 버린다."""
    names = _document(body).get("names")
    if not isinstance(names, dict):
        raise BrokenSave("이름 표의 꼴이 아니다")
    return {key: name for key, name in names.items() if isinstance(name, str) and key and name}


def write_names(names: Mapping[str, str]) -> bytes:
    return pack({"format": FORMAT, "names": dict(names)})


def day_of(moment: datetime) -> date:
    """시각대가 붙은 시각의 날(KST)."""
    return moment.astimezone(KST).date()


def saved_day(saved_at: str) -> date | None:
    """파일을 적은 날(KST). 시각을 못 읽으면 `None`."""
    try:
        moment = datetime.fromisoformat(saved_at)
        return None if moment.utcoffset() is None else day_of(moment)
    except (ValueError, OverflowError):
        return None


# --- 저장소 -------------------------------------------------------------------------------
@dataclass(frozen=True)
class S3Drive:
    """닿을 곳 한 벌에 매인 읽기 · 쓰기(블로킹). 실패는 `S3Failure` 그대로다."""

    target: S3Target = field(repr=False)

    def get(self, key: str) -> bytes | None:
        found = s3_small.get_object(self.target, key)
        return None if found is None else found.body

    def put(self, key: str, body: bytes) -> None:
        s3_small.put_object(self.target, key, body)


def place() -> tuple[Place, S3Target | None]:
    """저장이 서는 곳인가(모듈 설명 켜지는 곳). 설정 파일을 읽으므로 부르는 쪽이 한 번만 묻는다."""
    from capa_simulation.auth import runtime
    from capa_simulation.auth.config import SsoMode
    from capa_simulation.io import object_storage

    cfg = runtime.config()
    if cfg.mode is not SsoMode.ON:
        return "off", None
    try:
        mode = object_storage.load_settings().mode
    except object_storage.StorageSettingsError:
        return "unset", None
    if mode != object_storage.MODE_MANAGED:
        return "off", None
    target = cfg.access_s3
    return ("unset", None) if target is None else ("ready", target)


def store_down(failure: S3Failure) -> bool:
    """저장소가 안 되는 실패인가 — 닿지 못함 · 시간 넘김 · TLS · 5xx · 429. 그 밖의 답은 그 객체
    하나의 실패다."""
    if failure.kind in (s3_small.KIND_UNREACHABLE, s3_small.KIND_TIMEOUT, s3_small.KIND_TLS):
        return True
    return failure.status is not None and (failure.status >= 500 or failure.status == 429)
