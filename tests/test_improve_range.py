# Purpose: 개선 카드 범위 · 그날 상태 · 날짜 검사(services/improve_range)의 경계를 표로 붙든다.

"""`capa_simulation.services.improve_range` — 보드 날짜 띠의 다섯 카드가 경계 표의 씨앗이다.

보드(「개선 카드 — 짓기 전에 정하실 것」 c2 날짜 띠)는 보는 날 26.12.16 · 범위 26.11.16 ~
26.12.16 에서 「가 — 진행 기간이 범위와 겹치면」 을 다섯 카드로 그렸고, 사용자가 (가)를 골랐다.
그 표의 「가」 칸이 `in_range` 의 기대값이다. 그 밖의 줄은 계획 4-1 경계(30일 양 끝 · 후 날짜 =
보는 날 · 전 날짜 = 보는 날 + 1 · 위조 카드 둘 · 숨김)와 `check_dates` 네 갈래다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pytest

from capa_simulation.services.improve_range import (
    DEFAULT_DAYS,
    Dated,
    DateProblem,
    check_dates,
    default_range,
    in_range,
    period,
    report_view_day,
    started_in,
    state_on,
)

DAY = date(2026, 12, 16)
START, END = date(2026, 11, 16), date(2026, 12, 16)


@dataclass(frozen=True)
class FakeRow:
    """요약 줄 꼴 — 칸이 그대로 속성이다."""

    before: date
    after: date | None = None
    n_after: int = 0
    hidden: bool = False


@dataclass(frozen=True)
class FakeCard:
    """카드 판 꼴 — 사진 수 · 숨김이 속성 함수다."""

    before: date
    after: date | None
    photos_after: tuple[int, ...]
    hidden_at: str | None = None

    @property
    def n_after(self) -> int:
        return len(self.photos_after)

    @property
    def hidden(self) -> bool:
        return self.hidden_at is not None


def _as_dated(card: Dated) -> Dated:
    return card


def _done(before: date, after: date) -> FakeRow:
    return FakeRow(before=before, after=after, n_after=1)


# 보드 c2 날짜 띠 다섯 카드 — (이름, 전, 후 또는 None(진행 중), 「가」 칸).
BOARD_CARDS = [
    ("① 배관 정리", date(2026, 11, 20), date(2026, 12, 5), True),
    ("② 받침대 높이 맞춤", date(2026, 10, 30), date(2026, 11, 14), False),
    ("③ 케이블 받침 바꿈", date(2026, 10, 20), None, True),
    ("④ 통로 표시 다시 칠함", date(2026, 11, 5), date(2026, 11, 25), True),
    ("⑤ 안전 펜스 보강", date(2026, 12, 10), None, True),
]


@pytest.mark.parametrize(("name", "before", "after", "seen"), BOARD_CARDS)
def test_the_board_line_cards_follow_answer_ga(
    name: str, before: date, after: date | None, seen: bool
) -> None:
    card = _done(before, after) if after is not None else FakeRow(before=before)
    assert in_range(card, START, END, DAY) is seen, name
    assert state_on(card, DAY) == ("done" if after is not None else "doing")


def test_the_board_range_is_the_default_range() -> None:
    assert DEFAULT_DAYS == 30
    assert default_range(DAY) == (START, END)
    assert default_range(date(2026, 3, 1)) == (date(2026, 1, 30), date(2026, 3, 1))


# 경계 표 — (설명, 카드, 범위 시작, 범위 끝, 보는 날, 그날 상태, 기간, 범위에 드는가).
EDGES: list[tuple[str, FakeRow, date, date, date, str | None, tuple[date, date] | None, bool]] = [
    (
        "범위 시작 날에 끝난 완료 카드 — 양 끝 포함",
        _done(date(2026, 11, 1), START),
        START,
        END,
        DAY,
        "done",
        (date(2026, 11, 1), START),
        True,
    ),
    (
        "범위 시작 하루 전에 끝난 완료 카드",
        _done(date(2026, 11, 1), date(2026, 11, 15)),
        START,
        END,
        DAY,
        "done",
        (date(2026, 11, 1), date(2026, 11, 15)),
        False,
    ),
    (
        "범위 끝 날에 시작한 진행 중 카드 — 양 끝 포함",
        FakeRow(before=END),
        START,
        END,
        DAY,
        "doing",
        (END, DAY),
        True,
    ),
    (
        "후 날짜 = 보는 날 — 완료",
        _done(date(2026, 12, 1), DAY),
        START,
        END,
        DAY,
        "done",
        (date(2026, 12, 1), DAY),
        True,
    ),
    (
        "후 날짜가 보는 날 뒤 — 그날은 진행 중, 기간 끝은 보는 날",
        _done(date(2026, 12, 1), date(2026, 12, 17)),
        START,
        END,
        DAY,
        "doing",
        (date(2026, 12, 1), DAY),
        True,
    ),
    (
        "전 날짜 = 보는 날 — 진행 중",
        FakeRow(before=DAY),
        START,
        END,
        DAY,
        "doing",
        (DAY, DAY),
        True,
    ),
    (
        "전 날짜 = 보는 날 + 1 — 그날은 진행 기간이 없다(범위 끝을 뒤로 골라도)",
        FakeRow(before=date(2026, 12, 17)),
        START,
        date(2026, 12, 31),
        DAY,
        None,
        None,
        False,
    ),
    (
        "후 날짜만 있는 위조 카드(후 사진 0) — 진행 중",
        FakeRow(before=date(2026, 11, 1), after=date(2026, 11, 2), n_after=0),
        START,
        END,
        DAY,
        "doing",
        (date(2026, 11, 1), DAY),
        True,
    ),
    (
        "후 사진만 있는 위조 카드(후 날짜 없음) — 진행 중",
        FakeRow(before=date(2026, 11, 1), after=None, n_after=2),
        START,
        END,
        DAY,
        "doing",
        (date(2026, 11, 1), DAY),
        True,
    ),
    (
        "숨긴 카드 — 상태는 있어도 범위에 들지 않는다",
        FakeRow(before=date(2026, 12, 1), hidden=True),
        START,
        END,
        DAY,
        "doing",
        (date(2026, 12, 1), DAY),
        False,
    ),
    (
        "후 < 전 위조 판 — 기간이 거꾸로 서지 않는다",
        _done(date(2026, 12, 10), date(2026, 11, 1)),
        date(2026, 11, 1),
        date(2026, 11, 5),
        DAY,
        "done",
        (date(2026, 12, 10), date(2026, 12, 10)),
        False,
    ),
]


@pytest.mark.parametrize(
    ("label", "card", "start", "end", "day", "state", "span", "seen"),
    EDGES,
    ids=[edge[0] for edge in EDGES],
)
def test_range_edges(
    label: str,
    card: FakeRow,
    start: date,
    end: date,
    day: date,
    state: str | None,
    span: tuple[date, date] | None,
    seen: bool,
) -> None:
    assert state_on(card, day) == state, label
    assert period(card, day) == span, label
    assert in_range(card, start, end, day) is seen, label


def test_card_shaped_fakes_with_properties_read_the_same() -> None:
    card = _as_dated(FakeCard(before=date(2026, 12, 1), after=DAY, photos_after=(3,)))
    assert state_on(card, DAY) == "done"
    assert in_range(card, START, END, DAY)
    removed = FakeCard(before=date(2026, 12, 1), after=DAY, photos_after=())
    assert state_on(removed, DAY) == "doing"
    hidden = FakeCard(
        before=date(2026, 12, 1), after=None, photos_after=(), hidden_at="2026-12-15T00:00:00Z"
    )
    assert not in_range(hidden, START, END, DAY)


def test_an_unfinished_card_is_seen_whatever_the_view_day() -> None:
    card = FakeRow(before=date(2025, 1, 1))
    for day in (date(2025, 1, 1), date(2026, 6, 30), DAY):
        start, end = default_range(day)
        assert in_range(card, start, end, day)


def test_started_in_takes_both_ends() -> None:
    assert started_in(FakeRow(before=START), START, END)
    assert started_in(FakeRow(before=END), START, END)
    assert not started_in(FakeRow(before=date(2026, 11, 15)), START, END)
    assert not started_in(FakeRow(before=date(2026, 12, 17)), START, END)
    # 보드 다섯 카드 가운데 범위 안에서 시작한 것은 ① · ⑤ 둘(「나」 칸).
    seeds = [_done(b, a) if a else FakeRow(before=b) for _, b, a, _ in BOARD_CARDS]
    assert [started_in(card, START, END) for card in seeds] == [True, False, False, False, True]


def test_report_view_day_is_the_earlier_of_end_and_today() -> None:
    assert report_view_day(END, DAY) == DAY
    assert report_view_day(date(2026, 12, 31), DAY) == DAY
    assert report_view_day(date(2026, 12, 1), DAY) == date(2026, 12, 1)


# check_dates — (전, 후, 후 사진, 기대).
DATE_CHECKS: list[tuple[date | None, date | None, bool, DateProblem | None]] = [
    (None, None, False, DateProblem("before", "before_missing", "전 날짜를 적으세요")),
    (None, DAY, False, DateProblem("before", "before_missing", "전 날짜를 적으세요")),
    (
        date(2026, 12, 17),
        None,
        False,
        DateProblem("before", "before_future", "전 날짜는 오늘보다 뒤일 수 없습니다"),
    ),
    (
        date(2026, 12, 17),
        date(2026, 12, 1),
        False,
        DateProblem("before", "before_future", "전 날짜는 오늘보다 뒤일 수 없습니다"),
    ),
    (DAY, None, False, None),
    (
        date(2026, 12, 1),
        date(2026, 12, 5),
        False,
        DateProblem("after", "after_no_photo", "후 날짜는 후 사진을 붙인 뒤에 적습니다"),
    ),
    (
        date(2026, 12, 1),
        date(2026, 11, 30),
        False,
        DateProblem("after", "after_no_photo", "후 날짜는 후 사진을 붙인 뒤에 적습니다"),
    ),
    (
        date(2026, 12, 1),
        date(2026, 11, 30),
        True,
        DateProblem("after", "after_early", "후 날짜는 전 날짜보다 앞일 수 없습니다"),
    ),
    (date(2026, 12, 1), date(2026, 12, 1), True, None),
    (date(2026, 12, 1), date(2026, 12, 20), True, None),
    (date(2026, 12, 1), None, True, None),
]


@pytest.mark.parametrize(("before", "after", "photo", "expected"), DATE_CHECKS)
def test_check_dates_order_and_text(
    before: date | None, after: date | None, photo: bool, expected: DateProblem | None
) -> None:
    assert check_dates(before, after, DAY, has_after_photo=photo) == expected
