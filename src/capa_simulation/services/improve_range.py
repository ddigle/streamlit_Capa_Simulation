# Purpose: 개선 카드의 조회 범위 · 그날 상태 · 전/후 날짜 검사를 한 곳에서 셈하는 순수 함수를 둔다.

"""개선 카드 범위 · 그날 상태 — 전 · 후 날짜를 견주는 한 곳.

2D 지도 · 3D 핀 · 카드 목록 · 개선 보고 · 엑셀 · 메일 글이 모두 이 모듈만 불러 「진행 중 /
완료」 와 「이 기간에 드는가」 를 정한다. 그래서 같은 기간 · 같은 보는 날이면 어디서나 수가
같다. 전 · 후 날짜를 `<` · `<=` · `>` · `>=` 로 견주는 일은 이 파일 밖에 두지 않는다
(`tests/test_improve_dates_net.py`).

- **그날 상태.** 완료 = 후 사진이 있고 후 날짜가 있으며 후 날짜 ≤ 보는 날. 그 밖은 진행 중이다. 전
  날짜가 보는 날보다 뒤면 그날은 진행 기간이 없어 상태도 없다.
- **진행 기간.** (전 날짜, 완료면 후 날짜 · 아니면 보는 날). 이 기간이 범위와 하루라도 겹치면 범위에
  든다. 끝내지 않은 카드는 기간 끝이 보는 날이라 늘 보인다. 숨긴 카드는 들지 않는다.
- 범위 양 끝은 모두 넣는다. Streamlit · 저장소를 모른다 — 카드는 읽기 속성 넷(`Dated`)만 본다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final, Literal, Protocol

DEFAULT_DAYS: Final = 30

State = Literal["doing", "done"]


class Dated(Protocol):
    """범위 · 상태 판정이 읽는 카드 칸 — 요약 줄과 카드 판이 함께 채운다."""

    @property
    def before(self) -> date: ...

    @property
    def after(self) -> date | None: ...

    @property
    def n_after(self) -> int: ...

    @property
    def hidden(self) -> bool: ...


def default_range(day: date) -> tuple[date, date]:
    """기본 범위 — (보는 날 − 30일, 보는 날), 양 끝 포함."""
    return day - timedelta(days=DEFAULT_DAYS), day


def state_on(card: Dated, day: date) -> State | None:
    """그날 상태. 전 날짜가 보는 날보다 뒤면 None(그날은 진행 기간이 없다)."""
    if card.before > day:
        return None
    if card.n_after >= 1 and card.after is not None and card.after <= day:
        return "done"
    return "doing"


def period(card: Dated, day: date) -> tuple[date, date] | None:
    """그날 진행 기간 (전 날짜, 완료면 후 날짜 · 아니면 보는 날). 상태가 없으면 None.

    후 날짜가 전 날짜보다 앞인 판은 쓰기 · 읽기 검사(`check_dates`)가 막는다. 손으로 고친 요약
    줄이 그렇더라도 기간이 거꾸로 서지 않게 끝을 전 날짜 아래로 내리지 않는다."""
    state = state_on(card, day)
    if state is None:
        return None
    end = card.after if state == "done" and card.after is not None else day
    return card.before, max(card.before, end)


def in_range(card: Dated, start: date, end: date, day: date) -> bool:
    """범위에 드는가 — 숨김이 아니고, 그날 진행 기간이 [start, end] 와 하루라도 겹친다."""
    if card.hidden:
        return False
    span = period(card, day)
    if span is None:
        return False
    first, last = span
    return first <= end and last >= start


def started_in(card: Dated, start: date, end: date) -> bool:
    """「새로 시작」 — 전 날짜가 [start, end] 안."""
    return start <= card.before <= end


def report_view_day(end: date, today: date) -> date:
    """개선 보고의 보는 날 — min(기간 끝, 오늘). 앞날 끝을 골라도 판정이 앞날로 가지 않는다."""
    return min(end, today)


@dataclass(frozen=True)
class DateProblem:
    """날짜 거절 — 칸 곁 거부 글 그대로."""

    field: Literal["before", "after"]
    code: Literal["before_missing", "before_future", "after_no_photo", "after_early"]
    text: str


def check_dates(
    before: date | None, after: date | None, today: date, *, has_after_photo: bool
) -> DateProblem | None:
    """전 · 후 날짜 검사. 차례대로 대 보고 처음 어긋난 하나를 돌려준다(없으면 None).

    `today` 는 서버 업무 오늘이다. 쓰기 창구 · 카드 창 칸 곁 거부 글이 함께 쓰고, 저장의 판 읽기
    검사(`io/improve_store`)는 저장소 시계 날짜에 하루를 더 준 날로 부른다."""
    if before is None:
        return DateProblem("before", "before_missing", "전 날짜를 적으세요")
    if before > today:
        return DateProblem("before", "before_future", "전 날짜는 오늘보다 뒤일 수 없습니다")
    if after is None:
        return None
    if not has_after_photo:
        return DateProblem("after", "after_no_photo", "후 날짜는 후 사진을 붙인 뒤에 적습니다")
    if after < before:
        return DateProblem("after", "after_early", "후 날짜는 전 날짜보다 앞일 수 없습니다")
    return None
