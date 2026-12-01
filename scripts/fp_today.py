# Purpose: 지문 뜨기 프로세스 안에서만 「오늘」 을 앱 코드를 고치지 않고 한 날로 얼린다.

"""「오늘」 얼리기 — 지문 대조(결정 6)가 같은 입력 · 같은 날로 두 판을 견주게.

지금 앱은 업무 「오늘」 을 22곳 남짓에서 따로 읽는다(`tests/test_server_clock_sites.py` 의 허용 목록
—
`date.today()` · `datetime.now()`). 그 자리를 한 곳으로 모으는 일은 코어를 고치는 일이라(설계 Q3) 이
도구는 **뜨기 프로세스 안에서만** 날짜 읽는 자리를 한 번에 덮는다. freezegun 이 저장소 의존성에 없어
같은 꼴을 손으로 짓는다.

- `datetime` 모듈의 `date` · `datetime` 이름과, 이미 불러온 `capa_simulation` 모듈이 들고 있는 같은
  이름을 가짜 클래스로 바꾼다. 화면 대본은 돌 때마다 `from datetime import date` 로 모듈 이름을 다시
  읽으므로 모듈 이름을 바꾸면 따라온다.
- 가짜는 `today()` · `now()` 만 고정한다. **만들면 진짜 값이 나온다**(`__new__`) — DuckDB 가 준 진짜
  값을 보는 `isinstance(값, datetime)` 도 참이다(메타클래스). 시제품이 이 둘에서 앱을 멈췄다(설계
  4-3).
- Streamlit 캐시의 pickle 이 「`datetime.datetime` 이 같은 객체가 아니다」 로 깨지지 않게 진짜 값을
  되살리는 함수를 `copyreg` 에 건다.
- `now()` 는 얼린 날 09:00(시각대 없음)이고, 시각대를 주면 그날 00:00 UTC 를 그 시각대로 옮긴
  값이다.

얼리지 못하는 것: `time.time()` · `time.monotonic()`(인증 · 감사 · 저장 시각 쪽 — 첫 화면 값에는
닿지
않음, 설계 4-3), C 로 짓는 pandas · DuckDB 의 「지금」.
"""

from __future__ import annotations

import copyreg
import datetime as real_dt
import sys
from collections.abc import Callable
from typing import Any, Final, cast

_REAL_DATE: Final = real_dt.date
_REAL_DATETIME: Final = real_dt.datetime
_FROZEN: list[real_dt.date] = []
NOW_HOUR: Final = 9  # 얼린 날의 `datetime.now()` 시각(시각대 없음)


class _DateMeta(type):
    def __instancecheck__(cls, obj: object) -> bool:
        return isinstance(obj, _REAL_DATE)


class _DateTimeMeta(type):
    def __instancecheck__(cls, obj: object) -> bool:
        return isinstance(obj, _REAL_DATETIME)


class FrozenDate(real_dt.date, metaclass=_DateMeta):
    """만들면 진짜 `date` 가 나온다(pickle · 비교가 그대로). `today()` 만 고정."""

    def __new__(cls, *args: Any, **kwargs: Any) -> real_dt.date:  # type: ignore[misc]
        return _REAL_DATE(*args, **kwargs)

    @classmethod
    def today(cls) -> real_dt.date:  # type: ignore[override]
        if not _FROZEN:  # 되돌린 뒤에도 그 사이 불러온 모듈이 이 이름을 쥐고 있을 수 있다
            return _REAL_DATE.today()
        day = _FROZEN[0]
        return _REAL_DATE(day.year, day.month, day.day)


class FrozenDateTime(real_dt.datetime, metaclass=_DateTimeMeta):
    """만들면 진짜 `datetime` 이 나온다. `now()` · `today()` 만 고정."""

    def __new__(cls, *args: Any, **kwargs: Any) -> real_dt.datetime:  # type: ignore[misc]
        return _REAL_DATETIME(*args, **kwargs)

    @classmethod
    def now(cls, tz: real_dt.tzinfo | None = None) -> real_dt.datetime:  # type: ignore[override]
        if not _FROZEN:
            return _REAL_DATETIME.now(tz)
        day = _FROZEN[0]
        if tz is None:
            return _REAL_DATETIME(day.year, day.month, day.day, NOW_HOUR)
        midnight = _REAL_DATETIME(day.year, day.month, day.day, tzinfo=real_dt.timezone.utc)
        return midnight.astimezone(tz)

    @classmethod
    def today(cls) -> real_dt.datetime:  # type: ignore[override]
        return cls.now()


def _rebuild_date(year: int, month: int, day: int) -> real_dt.date:
    return _REAL_DATE(year, month, day)


def _rebuild_datetime(
    args: tuple[int, int, int, int, int, int, int], tzinfo: real_dt.tzinfo | None, fold: int
) -> real_dt.datetime:
    return _REAL_DATETIME(*args, tzinfo=tzinfo, fold=fold)


def _reduce_date(value: real_dt.date) -> tuple[Callable[..., real_dt.date], tuple[int, int, int]]:
    return _rebuild_date, (value.year, value.month, value.day)


def _reduce_datetime(
    value: real_dt.datetime,
) -> tuple[Callable[..., real_dt.datetime], tuple[Any, ...]]:
    args = (
        value.year,
        value.month,
        value.day,
        value.hour,
        value.minute,
        value.second,
        value.microsecond,
    )
    return _rebuild_datetime, (args, value.tzinfo, value.fold)


def frozen_day() -> real_dt.date | None:
    """지금 얼린 날(얼리지 않았으면 None)."""
    return _FROZEN[0] if _FROZEN else None


def freeze(
    day: real_dt.date, *, prefixes: tuple[str, ...] = ("capa_simulation",)
) -> Callable[[], None]:
    """`day` 로 얼리고, 되돌리는 함수를 돌려준다. 이미 얼렸으면 날만 바꾼다.

    `prefixes` 는 이미 불러온 모듈 가운데 `date` · `datetime` 이름을 바꿀 모듈 이름 머리다 — 뒤에
    불러오는 모듈은 `datetime` 모듈의 바뀐 이름을 읽어 저절로 따라온다.
    """
    if _FROZEN:
        _FROZEN[:] = [day]
        return lambda: None
    _FROZEN[:] = [day]
    undo: list[Callable[[], None]] = []

    def swap(owner: Any, name: str, value: Any) -> None:
        before = getattr(owner, name)
        setattr(owner, name, value)
        undo.append(lambda: setattr(owner, name, before))

    table = cast(dict[Any, Any], copyreg.dispatch_table)

    def swap_reducer(kind: type, reducer: Any) -> None:
        had = kind in table
        before = table.get(kind)
        table[kind] = reducer
        if had:
            undo.append(lambda: table.__setitem__(kind, before))
        else:
            undo.append(lambda: table.pop(kind, None))

    swap_reducer(_REAL_DATE, _reduce_date)
    swap_reducer(_REAL_DATETIME, _reduce_datetime)
    swap(real_dt, "date", FrozenDate)
    swap(real_dt, "datetime", FrozenDateTime)
    for name, module in list(sys.modules.items()):
        if module is None or not name.startswith(prefixes):
            continue
        if getattr(module, "date", None) is _REAL_DATE:
            swap(module, "date", FrozenDate)
        if getattr(module, "datetime", None) is _REAL_DATETIME:
            swap(module, "datetime", FrozenDateTime)

    def restore() -> None:
        while undo:
            undo.pop()()
        _FROZEN.clear()

    return restore
