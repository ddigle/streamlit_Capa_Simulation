# Purpose: 개선 보고 덩이의 줄 차례 · 보는 날 · 조건 줄 · 층 작은 그림 · 메일 글을 붙든다.

"""`capa_simulation.services.improve_report` — `test_improve_tally` 의 합성 카드 열두 장을
씨앗으로 쓴다. 메일 글은 기간 · 개선 수 · 층별 · 완료 제목 · 꼬리 줄이고, 완료 제목(넷째 줄)은
한 줄로 잇는다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date

from test_improve_tally import BOARD_ROWS, END, START, FakeRow, doing_row, done_row

from capa_simulation.services.improve_around import FloorPlan, PlanBox
from capa_simulation.services.improve_report import (
    CRLF,
    Report,
    ReportRow,
    SketchPin,
    build_report,
    condition_line,
    floor_text,
    mail_text,
    short_day,
    sketch_floors,
    sketches,
)
from capa_simulation.services.improve_tally import Tally

TODAY = date(2026, 12, 16)
NAMES = {1: "분류 1", 2: "분류 2", 3: "분류 3"}
D = date


@dataclass(frozen=True)
class FakeCard:
    """카드 판 꼴(`improve_store.Card`) — 사진 수 · 대표 · 숨김 · 자리 줄이 속성 함수다."""

    no: int
    floor: str
    x: float
    y: float
    cat: int | None
    title: str
    before: date
    after: date | None
    author: str = "DEMO 사용자 B"
    photos_before: tuple[int, ...] = (1,)
    photos_after: tuple[int, ...] = ()
    hidden_at: str | None = None
    zones: tuple[str, ...] = field(default=("DEMO 영역 1",))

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
        return " · ".join(self.zones[:1])


def _as_report_row(row: ReportRow) -> ReportRow:
    return row


def _board() -> Report:
    return build_report(BOARD_ROWS, start=START, end=END, today=TODAY, cat_names=NAMES)


def test_index_rows_and_cards_both_fill_the_report_row() -> None:
    rows = [
        _as_report_row(BOARD_ROWS[0]),
        _as_report_row(
            FakeCard(
                no=31,
                floor="C1-2F",
                x=1.0,
                y=1.0,
                cat=None,
                title="DEMO-EQP-01 곁 바닥 정리",
                before=D(2026, 12, 10),
                after=D(2026, 12, 12),
                photos_after=(4, 5),
            )
        ),
    ]
    report = build_report(rows, start=START, end=END, today=TODAY)
    card = report.listed[1]
    assert (card.no, card.state, card.place, card.cover_after, card.n_after) == (
        31,
        "done",
        "DEMO 영역 1",
        4,
        2,
    )


def test_the_board_report_numbers_and_line_orders() -> None:
    report = _board()
    assert report.view_day == TODAY and report.made == TODAY
    assert report.tally == Tally(
        total=12,
        done=5,
        doing=7,
        started=6,
        by_floor=(("C1-1F", 3), ("C1-2F", 6), ("C1-3F", 3)),
        by_cat=((1, 5), (2, 4), (3, 3)),
    )
    # 완료 — 후 날짜 차례(11.25 · 11.28 · 12.05 · 12.09 · 12.12).
    assert [line.no for line in report.done] == [2, 3, 1, 4, 5]
    # 진행 중 — 전 날짜 차례(10.20 · 10.25 · 11.01 · 11.10 · 11.12 · 11.30 · 12.10).
    assert [line.no for line in report.doing] == [6, 11, 9, 7, 12, 10, 8]
    assert [line.no for line in report.listed] == list(range(1, 13))
    assert len(report.done) == report.tally.done and len(report.doing) == report.tally.doing
    assert {line.state for line in report.done} == {"done"}
    assert {line.state for line in report.doing} == {"doing"}


def test_lines_with_the_same_date_fall_back_to_the_number() -> None:
    rows = (
        done_row(9, "C1-1F", 1.0, 1.0, 1, D(2026, 12, 1), D(2026, 12, 5), "다"),
        done_row(4, "C1-1F", 1.0, 1.0, 1, D(2026, 12, 2), D(2026, 12, 5), "나"),
        doing_row(8, "C1-1F", 1.0, 1.0, 1, D(2026, 12, 3), "라"),
        doing_row(2, "C1-1F", 1.0, 1.0, 1, D(2026, 12, 3), "가"),
    )
    report = build_report(rows, start=START, end=END, today=TODAY)
    assert [line.no for line in report.done] == [4, 9]
    assert [line.no for line in report.doing] == [2, 8]
    assert [line.no for line in report.listed] == [2, 4, 8, 9]


BOARD_MAIL = [
    "개선 보고 26.11.16 ~ 26.12.16 (공식 배치 · 층 모두)",
    "개선 12건(완료 5 · 진행 중 7) — 그중 기간 안에 시작 6",
    "층별 C1 1F 3 · C1 2F 6 · C1 3F 3",
    "완료 — 통로 표시 다시 칠함(C1 1F) · 공구 선반 자리 옮김(C1 2F) · 배관 정리(C1 2F) · "
    "배기 덕트 받침 보강(C1 3F) · 케이블 덮개 바꿈(C1 2F)",
    "자세한 내용은 붙임 PDF",
]


def test_the_board_mail_text_with_crlf_and_no_trailing_break() -> None:
    report = _board()
    assert report.mail == CRLF.join(BOARD_MAIL)
    assert report.mail == mail_text(report)
    assert CRLF == "\r\n"
    assert not report.mail.endswith(("\r", "\n"))
    assert report.mail.count("\n") == report.mail.count("\r\n") == len(BOARD_MAIL) - 1


def _mail_numbers(mail: str) -> tuple[int, int, int, int]:
    second = mail.split(CRLF)[1]
    found = re.fullmatch(
        r"개선 (\d+)건\(완료 (\d+) · 진행 중 (\d+)\) — 그중 기간 안에 시작 (\d+)", second
    )
    assert found, second
    total, done, doing, started = (int(value) for value in found.groups())
    return total, done, doing, started


def test_mail_numbers_are_the_report_tally() -> None:
    cases: list[tuple[tuple[str, ...], tuple[int | None, ...]]] = [
        ((), ()),
        (("C1-2F",), ()),
        ((), (2,)),
        (("C1-1F", "C1-3F"), (1, 3)),
        ((), (None,)),
    ]
    for floors, cats in cases:
        case = (floors, cats)
        report = build_report(
            BOARD_ROWS, start=START, end=END, today=TODAY, floors=floors, cats=cats
        )
        counted = report.tally
        assert _mail_numbers(report.mail) == (
            counted.total,
            counted.done,
            counted.doing,
            counted.started,
        ), case
        if counted.total:
            floor_line = report.mail.split(CRLF)[2]
            assert floor_line == "층별 " + " · ".join(
                f"{floor_text(word)} {count}" for word, count in counted.by_floor
            )


def test_a_report_without_finished_cards_says_so() -> None:
    rows = (
        doing_row(1, "C1-1F", 1.0, 1.0, 1, D(2026, 12, 1), "가"),
        doing_row(2, "C1-2F", 1.0, 1.0, 2, D(2026, 11, 1), "나"),
    )
    report = build_report(rows, start=START, end=END, today=TODAY)
    lines = report.mail.split(CRLF)
    assert lines[1] == "개선 2건(완료 0 · 진행 중 2) — 그중 기간 안에 시작 1"
    assert lines[2] == "층별 C1 1F 1 · C1 2F 1"
    assert lines[3] == "완료 없음"
    assert lines[4] == "자세한 내용은 붙임 PDF"


def test_an_empty_report_drops_the_floor_and_finished_lines() -> None:
    report = build_report((), start=START, end=END, today=TODAY)
    assert report.mail.split(CRLF) == [
        "개선 보고 26.11.16 ~ 26.12.16 (공식 배치 · 층 모두)",
        "개선 0건(완료 0 · 진행 중 0) — 그중 기간 안에 시작 0",
        "자세한 내용은 붙임 PDF",
    ]
    assert report.done == report.doing == report.listed == ()
    assert sketch_floors(report) == ()


def test_a_title_with_line_breaks_stays_on_one_mail_line() -> None:
    rows = (done_row(1, "C1-1F", 1.0, 1.0, 1, D(2026, 12, 1), D(2026, 12, 2), "줄\r\n바꿈\n제목"),)
    report = build_report(rows, start=START, end=END, today=TODAY)
    assert report.mail.split(CRLF)[3] == "완료 — 줄 바꿈 제목(C1 1F)"
    assert report.done[0].title == "줄\r\n바꿈\n제목"  # 보고 칸의 글은 그대로


def test_the_view_day_is_the_earlier_of_range_end_and_today() -> None:
    early = build_report(BOARD_ROWS, start=START, end=D(2026, 12, 5), today=TODAY)
    assert early.view_day == D(2026, 12, 5)
    # 12.05 에는 ④ · ⑤ 가 아직 진행 중이고, ⑧(12.10 시작)은 진행 기간이 없다.
    assert [line.no for line in early.done] == [2, 3, 1]
    assert 8 not in [line.no for line in early.listed]
    assert {line.no: line.state for line in early.listed}[4] == "doing"

    late = build_report(BOARD_ROWS, start=START, end=D(2026, 12, 31), today=TODAY)
    assert late.view_day == TODAY
    assert late.tally == _board().tally
    finished_later = replace(BOARD_ROWS[4], after=D(2026, 12, 20))
    assert (
        build_report((finished_later,), start=START, end=D(2026, 12, 31), today=TODAY)
        .listed[0]
        .state
        == "doing"
    )


def test_floor_and_category_conditions() -> None:
    second = build_report(BOARD_ROWS, start=START, end=END, today=TODAY, floors=("C1-2F",))
    assert second.tally.total == 6 and second.head == "공식 배치 · C1 2F"
    assert {line.floor for line in second.listed} == {"C1-2F"}

    picked = build_report(
        BOARD_ROWS,
        start=START,
        end=END,
        today=TODAY,
        floors=("C1-3F", "C1-1F", "C1-3F"),
        cats=(None, 2),
        cat_names=NAMES,
    )
    assert picked.floors == ("C1-1F", "C1-3F")
    assert picked.cats == (2, None)
    assert picked.head == "공식 배치 · C1 1F · C1 3F · 분류 2 · 분류 없음"
    assert [line.no for line in picked.listed] == [2, 12]
    assert picked.mail.split(CRLF)[0] == (
        "개선 보고 26.11.16 ~ 26.12.16 (공식 배치 · C1 1F · C1 3F · 분류 2 · 분류 없음)"
    )


def test_condition_line_words() -> None:
    assert condition_line((), (), {}) == "공식 배치 · 층 모두"
    assert condition_line(("C1-2F", "C1-1F"), (), NAMES) == "공식 배치 · C1 1F · C1 2F"
    assert (
        condition_line((), (3, None, 1), NAMES)
        == "공식 배치 · 층 모두 · 분류 1 · 분류 3 · 분류 없음"
    )
    assert condition_line((), (7,), {}) == "공식 배치 · 층 모두 · 분류 7"
    assert condition_line(("X-1F",), (), {}) == "공식 배치 · X-1F"


def test_texts_ride_on_their_lines_only() -> None:
    report = build_report(
        BOARD_ROWS, start=START, end=END, today=TODAY, texts={1: "가" * 2_000, 99: "없는 카드"}
    )
    lines = {line.no: line for line in report.listed}
    assert lines[1].text == "가" * 2_000
    assert lines[2].text is None


def test_short_day() -> None:
    assert short_day(D(2026, 11, 16)) == "26.11.16"
    assert short_day(D(2005, 1, 2)) == "05.01.02"
    assert floor_text("C1-2F") == "C1 2F"
    assert floor_text("C9-9F") == "C9-9F"


def _plan(floor: str, width: float, height: float) -> FloorPlan:
    return FloorPlan(
        floor=floor,
        day=TODAY,
        canvas_w=width,
        canvas_h=height,
        active=True,
        zones=(PlanBox("DEMO 영역 1", 0.0, 0.0, 10.0, 10.0),),
        bays=(),
        units=(PlanBox("DEMO-EQP-01", 2.0, 3.0, 4.0, 5.0),),
        columns=(PlanBox("A-3", 50.0, 20.0, 0.5, 0.5),),
    )


def test_sketches_cover_floors_with_cards_and_skip_floors_without_a_plan() -> None:
    report = _board()
    assert sketch_floors(report) == ("C1-1F", "C1-2F", "C1-3F")
    plans = {"C1-2F": _plan("C1-2F", 100.0, 60.0), "C1-1F": _plan("C1-1F", 120.0, 60.0)}
    drawn = sketches(report, BOARD_ROWS, plans)
    assert [sketch.floor for sketch in drawn] == ["C1-1F", "C1-2F"]
    first, second = drawn
    assert (second.w, second.h) == (100.0, 60.0)
    assert second.units == (PlanBox("DEMO-EQP-01", 2.0, 3.0, 4.0, 5.0),)
    assert second.columns == (PlanBox("A-3", 50.0, 20.0, 0.5, 0.5),)
    # ⑧(110, 55)은 줄인 캔버스 밖이라 그림에 없다 — 보고 수에는 그대로 든다.
    assert [pin.no for pin in second.pins] == [1, 3, 5, 9, 10]
    assert second.pins[0] == SketchPin(1, 12.0, 8.0, "done", 1)
    assert [(pin.no, pin.state) for pin in first.pins] == [(2, "done"), (6, "doing"), (7, "doing")]


def test_sketch_pins_are_only_the_report_cards() -> None:
    report = build_report(BOARD_ROWS, start=START, end=END, today=TODAY, cats=(3,))
    plans = {word: _plan(word, 120.0, 60.0) for word in ("C1-1F", "C1-2F", "C1-3F")}
    drawn = sketches(report, BOARD_ROWS, plans)
    pins = {sketch.floor: [pin.no for pin in sketch.pins] for sketch in drawn}
    assert pins == {"C1-1F": [7], "C1-2F": [8], "C1-3F": [4]}
    moved: FakeRow = replace(BOARD_ROWS[6], floor="C1-2F")  # 다른 층 줄은 그 카드의 자리가 아니다
    assert sketches(report, [moved], plans)[0].pins == ()


def test_a_switched_off_floor_draws_no_pins() -> None:
    report = _board()
    off = replace(_plan("C1-1F", 120.0, 60.0), active=False)
    drawn = sketches(report, BOARD_ROWS, {"C1-1F": off, "C1-3F": _plan("C1-3F", 120.0, 60.0)})
    assert [(sketch.floor, len(sketch.pins)) for sketch in drawn] == [("C1-1F", 0), ("C1-3F", 3)]
    assert report.tally.by_floor[0] == ("C1-1F", 3)  # 그림에서 빠져도 수에는 든다
