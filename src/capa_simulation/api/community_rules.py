# Purpose: 커뮤니티 허브의 순수 규칙 — 아이디 · 기기 열쇠 · presence 고침 · 말 토큰 통 · 크기 한도.

"""커뮤니티(텃밭마을) 허브 규칙 — 상태 없는 함수와 작은 셈 틀이다. 시계는 부르는 쪽이 준다(`now`).

- **아이디**(`check_name`): NFC 로 모은 뒤 앞뒤 공백을 걷고 2~12자, 한글 음절 · 영문 · 숫자 · `_` ·
  `-` 만이다. 겹침은 대소문자를 가리지 않고(`name_fold`), 예약어(`RESERVED_WORDS`)가 들어 있으면
  거절이다 — 「관리자님」 처럼 예약어를 품은 이름도 운영 쪽 사칭이 되므로 막는다.
- **기기 열쇠**(`device_key` — 통합인증 꺼짐): 16~64자 `[A-Za-z0-9_-]`. 앞의 `dev:` 는 걷고 다시
  붙인다(손님이 붙여 보내도 · 맨 열쇠를 보내도 같은 사람).
- **presence 고침**(`apply_patch`): 최상위 합침이고 값 null 은 그 칸을 지운다. 칸 이름은 식별자
  꼴(`[A-Za-z_][A-Za-z0-9_-]`, 32자 안 · 원형 오염 이름 셋 금지)이다. 문자열은 제어 · 보이지 않는
  글자 · `<` · `>` 를 걷고(`clean_text` — 이모지 잇기 글자 ZWJ 는 둔다), 깊이 8, 수는 유한한
  것 · 안전 범위 정수만 둔다. `nm` 칸은 버리고(이름은 허브가 확인한 아이디만) `sid` 칸은 허브
  값으로 덮는다. 합친 JSON(UTF-8, 빈칸 없는 꼴 — 게임의 `JSON.stringify` 셈과 같다)이 4096
  바이트를 넘으면 그 고침을 통째로 버린다.
- **말**(`sy` 칸 — `SayGate`): 줄마다 80자, 마지막 셋. 새 말(번호가 받은 것보다 큼)은 토큰 통(3개,
  0.7초마다 하나 — `say_bucket`)을 쓰고, 통이 비면 그 말은 버린다. 한 번 받은 번호는 다음 고침에서도
  둔다.
- **빈도**(`Bucket`): 고침 12/초 같은 상한의 토큰 통(`patch_bucket`).
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

NAME_MIN: Final = 2
NAME_MAX: Final = 12
# 운영 쪽 사칭이 되는 낱말 — 대소문자 무시로 이름 안에 들어 있으면 거절.
RESERVED_WORDS: Final = ("운영", "관리자", "시스템", "admin", "system", "개발자", "developer")
_NAME: Final = re.compile(r"[가-힣A-Za-z0-9_-]+")
NAME_FORMAT: Final = "format"
NAME_RESERVED: Final = "reserved"

DEVICE_PREFIX: Final = "dev:"
_DEVICE: Final = re.compile(r"[A-Za-z0-9_-]{16,64}")

MAX_PRESENCE_BYTES: Final = 4096
MAX_DEPTH: Final = 8
# 정수 한도 — 브라우저 `Number.MAX_SAFE_INTEGER`.
MAX_SAFE_INTEGER: Final = 2**53 - 1
NAME_FIELD: Final = "nm"
SID_FIELD: Final = "sid"
SAY_FIELD: Final = "sy"
SAY_CHARS: Final = 80
SAY_KEEP: Final = 3
SAY_BURST: Final = 3
SAY_REFILL_SECONDS: Final = 0.7
PATCH_RATE: Final = 12
_KEY: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{0,31}")
_BLOCKED_KEYS: Final = frozenset({"__proto__", "prototype", "constructor"})
# 걷는 글자 갈래 — 제어(Cc) · 보이지 않는 서식(Cf) · 짝 없는 반쪽(Cs — UTF-8 로 못 쓴다) · 줄 · 단락
# 가름(Zl · Zp). 서식 가운데 이모지 잇기 글자(ZWJ)는 둔다.
_STRIPPED_CATEGORIES: Final = frozenset({"Cc", "Cf", "Cs", "Zl", "Zp"})
_KEPT_FORMAT: Final = frozenset({"‍"})
_MARKUP: Final = frozenset({"<", ">"})


class _Dropped:
    """버린 값 표지(`clean_value`)."""

    def __repr__(self) -> str:
        return "DROP"


DROP: Final = _Dropped()


@dataclass(frozen=True)
class NameCheck:
    """아이디 판정 — 받으면 `name`(걷은 값), 아니면 `problem`(`NAME_FORMAT` · `NAME_RESERVED`)."""

    name: str | None
    problem: str | None


def check_name(raw: object) -> NameCheck:
    """아이디 규칙(모듈 설명)."""
    if not isinstance(raw, str):
        return NameCheck(None, NAME_FORMAT)
    name = unicodedata.normalize("NFC", raw).strip()
    if not NAME_MIN <= len(name) <= NAME_MAX or not _NAME.fullmatch(name):
        return NameCheck(None, NAME_FORMAT)
    folded = name_fold(name)
    if any(word.casefold() in folded for word in RESERVED_WORDS):
        return NameCheck(None, NAME_RESERVED)
    return NameCheck(name, None)


def name_fold(name: str) -> str:
    """겹침을 견주는 꼴 — 대소문자 무시."""
    return name.casefold()


def device_key(raw: object) -> str | None:
    """기기 열쇠(모듈 설명) → `dev:<열쇠>`, 꼴 밖이면 None."""
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    if value.startswith(DEVICE_PREFIX):
        value = value[len(DEVICE_PREFIX) :]
    return DEVICE_PREFIX + value if _DEVICE.fullmatch(value) else None


def clean_text(text: str) -> str:
    """제어 · 보이지 않는 글자 · `<` · `>` 를 걷은 글."""
    return "".join(
        char
        for char in text
        if char not in _MARKUP
        and (char in _KEPT_FORMAT or unicodedata.category(char) not in _STRIPPED_CATEGORIES)
    )


def clean_line(raw: object) -> str:
    """말 한 줄(공개 말 · 1:1 이 함께 씀) — 걷은 글의 앞 `SAY_CHARS` 자, 글이 아니면 빈 글."""
    return clean_text(raw)[:SAY_CHARS].strip() if isinstance(raw, str) else ""


def number_allowed(value: int | float) -> bool:
    """수 하나 — 실수는 유한한 것, 정수는 JS 안전 범위(`MAX_SAFE_INTEGER`) 안. 아주 긴 정수
    글자는 실수로 바꾸다 넘치고(`OverflowError`) 브라우저에서는 값이 뭉개진다."""
    if isinstance(value, int):
        return -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER
    return math.isfinite(value)


def key_allowed(key: object) -> bool:
    """칸 이름이 식별자 꼴이고 원형 오염 이름이 아닌가."""
    return isinstance(key, str) and key not in _BLOCKED_KEYS and bool(_KEY.fullmatch(key))


def clean_value(value: object, depth: int = 1) -> Any:
    """값 하나를 걷는다 — 문자열은 `clean_text`, 수는 유한한 것만, 칸 이름은 `key_allowed`, 깊이는
    `MAX_DEPTH` 까지. 받을 수 없는 값은 `DROP`(목록 · 칸에서는 그 원소만 빠진다)."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value if number_allowed(value) else DROP
    if isinstance(value, str):
        return clean_text(value)
    if depth >= MAX_DEPTH:
        return DROP
    if isinstance(value, list):
        items = [clean_value(item, depth + 1) for item in value]
        return [item for item in items if item is not DROP]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if not key_allowed(key):
                continue
            cleaned = clean_value(item, depth + 1)
            if cleaned is not DROP:
                out[key] = cleaned
        return out
    return DROP


def compact_json(value: object) -> str:
    """빈칸 없는 JSON 글(UTF-8 글자 그대로 · NaN 거절)."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def presence_bytes(presence: Mapping[str, Any]) -> int:
    """합친 presence 의 JSON UTF-8 바이트 수."""
    return len(compact_json(presence).encode("utf-8"))


def _refuse_constant(name: str) -> Any:
    raise ValueError("JSON 상수(NaN · Infinity)는 받지 않는다")


def parse_json(text: str | bytes) -> Any:
    """JSON 한 덩이 — NaN · Infinity 글자는 거절(`ValueError`)."""
    return json.loads(text, parse_constant=_refuse_constant)


@dataclass
class Bucket:
    """토큰 통 — `size` 개까지 차고 초마다 `per_second` 개 찬다. 처음엔 가득."""

    size: float
    per_second: float
    tokens: float = -1.0
    stamp: float | None = None

    def take(self, now: float) -> bool:
        if self.tokens < 0:
            self.tokens = self.size
        if self.stamp is not None and now > self.stamp:
            self.tokens = min(self.size, self.tokens + (now - self.stamp) * self.per_second)
        self.stamp = now if self.stamp is None else max(self.stamp, now)
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


def patch_bucket() -> Bucket:
    """presence 고침 빈도 통(12/초)."""
    return Bucket(size=PATCH_RATE, per_second=PATCH_RATE)


def say_bucket() -> Bucket:
    """새 말 토큰 통(3개, 0.7초마다 하나)."""
    return Bucket(size=SAY_BURST, per_second=1 / SAY_REFILL_SECONDS)


def _finite(value: object) -> bool:
    """받는 수인가 — 유한한 실수 · 안전 범위 안 정수(`number_allowed`)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and number_allowed(value)


@dataclass
class SayGate:
    """한 세션의 말(`sy`) 문지기 — 받은 번호 · 토큰 통(모듈 설명). 통은 부르는 쪽이 사람마다
    하나를 넘겨 세션을 넘어 이어 쓴다(다시 들어오기로 통이 새로 차지 않게). 받은 번호는 세션마다다 —
    다른 기기의 게임은 번호를 제 시계에서 새로 짓는다."""

    bucket: Bucket = field(default_factory=say_bucket)
    top: float = -math.inf
    kept: deque[float] = field(default_factory=lambda: deque(maxlen=SAY_KEEP * 4))

    def admit(self, items: object, now: float) -> tuple[list[dict[str, Any]], int]:
        """고침의 `sy` 목록 → (둘 줄, 버린 새 말 수). 꼴이 맞는 줄의 마지막 셋만 본다 — 목록이
        아니면 빈 목록."""
        if not isinstance(items, list):
            return [], 0
        lines: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict) or not _finite(item.get("i")):
                continue
            line = clean_line(item.get("m"))
            if line:
                stamp = item.get("t")
                lines.append({"i": item["i"], "m": line, "t": stamp if _finite(stamp) else 0})
        out: list[dict[str, Any]] = []
        dropped = 0
        for said in lines[-SAY_KEEP:]:
            number = float(said["i"])
            if number not in self.kept:
                if number <= self.top:
                    continue
                if not self.bucket.take(now):
                    dropped += 1
                    continue
                self.top = number
                self.kept.append(number)
            out.append(said)
        return out, dropped


@dataclass(frozen=True)
class Patched:
    """고침 결과 — 버렸으면 `presence` 가 None 이고 `problem` 이 까닭(`shape` · `size`)."""

    presence: dict[str, Any] | None
    changed: bool
    problem: str | None
    says_dropped: int


PATCH_SHAPE: Final = "shape"
PATCH_SIZE: Final = "size"


def apply_patch(
    current: Mapping[str, Any], patch: object, *, sid: int, says: SayGate, now: float
) -> Patched:
    """presence 고침 한 번(모듈 설명) — `current` 는 바꾸지 않는다."""
    if not isinstance(patch, dict):
        return Patched(None, False, PATCH_SHAPE, 0)
    merged = dict(current)
    dropped = 0
    for key, value in patch.items():
        if key == NAME_FIELD or not key_allowed(key):
            continue
        if value is None:
            merged.pop(key, None)
            continue
        if key == SID_FIELD:
            merged[key] = sid
            continue
        if key == SAY_FIELD:
            kept, refused = says.admit(value, now)
            dropped += refused
            merged[key] = kept
            continue
        cleaned = clean_value(value)
        if cleaned is not DROP:
            merged[key] = cleaned
    if presence_bytes(merged) > MAX_PRESENCE_BYTES:
        return Patched(None, False, PATCH_SIZE, dropped)
    return Patched(merged, merged != dict(current), None, dropped)
