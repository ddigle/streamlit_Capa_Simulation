# Purpose: 개선 보고 덩이(수 · 카드 줄 · 층 작은 그림 재료 · 메일 글)를 짓는 순수 함수를 둔다.

"""개선 보고 — 기간 · 층 · 분류 조건으로 고른 카드의 A4 보고 재료.

- **보는 날** = min(기간 끝, 오늘)(`improve_range.report_view_day`). 범위 · 상태 판정은
  `improve_range` · `improve_tally` 만 쓴다 — 보고 1쪽 수 · 엑셀 · 메일 글이 같은 `Tally` 하나에서
  나온다.
- **쪽 재료.** 1쪽 = `tally`(개선 · 완료 · 진행 중 · 새로 시작 · 층별 · 분류별) + 층 작은 그림
  (`sketches`) + 완료 줄(`done`). 2쪽부터 = 완료 카드 칸(`done` — 대표 사진 칸 · 글). 마지막 쪽 =
  진행 중 목록(`doing`) + 기간에 든 카드 모두(`listed`). 쪽 나눔은 화면 몫이다.
- **차례.** 완료는 후 날짜 → 번호, 진행 중은 전 날짜 → 번호, 모두는 번호 차례.
- **메일 글**은 줄 끝 CRLF, 맨 끝 줄바꿈 없음. 수는 `report.tally` 그대로다.
- 층 낱말은 저장 꼴(「C1-2F」) 그대로 두고, 사람이 읽는 글(조건 줄 · 메일 · 엑셀)만 「C1 2F」 로
  쓴다.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Final, Protocol

from capa_simulation.services.fab_layout import floor_from_param, floor_label
from capa_simulation.services.improve_around import FloorPlan, PlanBox
from capa_simulation.services.improve_range import State, report_view_day, state_on
from capa_simulation.services.improve_tally import Row, Tally, floor_order, in_view, tally

PLAN_WORD: Final = "공식 배치"
ALL_FLOORS: Final = "층 모두"
NO_CATEGORY: Final = "분류 없음"
NO_DONE: Final = "완료 없음"
MAIL_TAIL: Final = "자세한 내용은 붙임 PDF"
CRLF: Final = "\r\n"
_SEPARATOR: Final = " · "
# 칸 좌표 끝수(소수 1자리 합)가 캔버스 가장자리 핀을 그림 밖으로 밀지 않게 두는 여유.
_EPSILON: Final = 1e-9


class ReportRow(Row, Protocol):
    """보고가 읽는 카드 칸 — 요약 줄과 카드 판이 함께 채운다."""

    @property
    def title(self) -> str: ...

    @property
    def place(self) -> str: ...

    @property
    def author(self) -> str: ...

    @property
    def n_before(self) -> int: ...

    @property
    def cover_before(self) -> int | None: ...

    @property
    def cover_after(self) -> int | None: ...


@dataclass(frozen=True)
class ReportLine:
    no: int
    title: str
    floor: str
    place: str
    cat: int | None
    state: State
    before: date
    after: date | None
    author: str
    cover_before: int | None
    cover_after: int | None
    n_before: int
    n_after: int
    text: str | None


@dataclass(frozen=True)
class Report:
    start: date
    end: date
    view_day: date
    made: date
    floors: tuple[str, ...]
    cats: tuple[int | None, ...]
    head: str
    tally: Tally
    done: tuple[ReportLine, ...]
    doing: tuple[ReportLine, ...]
    listed: tuple[ReportLine, ...]
    mail: str


@dataclass(frozen=True)
class SketchPin:
    """층 작은 그림의 핀 점 — 칸 좌표 · 원점 왼쪽 아래."""

    no: int
    x: float
    y: float
    state: State
    cat: int | None


@dataclass(frozen=True)
class Sketch:
    """층 작은 그림 재료 — 공식 층 캔버스 · 설비 상자 · 기둥 · 핀(칸 좌표)."""

    floor: str
    w: float
    h: float
    units: tuple[PlanBox, ...]
    columns: tuple[PlanBox, ...]
    pins: tuple[SketchPin, ...]


def floor_text(word: str) -> str:
    """층 낱말(「C1-2F」) → 사람이 읽는 층 이름(「C1 2F」). 모르는 낱말은 그대로."""
    key = floor_from_param(word)
    return floor_label(key) if key is not None else word


def category_text(cat: int | None, cat_names: Mapping[int, str]) -> str:
    """분류 이름 — 분류 없음은 「분류 없음」, 이름을 모르는 id 는 「분류 <id>」."""
    if cat is None:
        return NO_CATEGORY
    return cat_names.get(cat, f"분류 {cat}")


def short_day(day: date) -> str:
    """보고 날짜 꼴 「26.11.16」."""
    return f"{day.year % 100:02d}.{day.month:02d}.{day.day:02d}"


def _cat_order(cats: Iterable[int | None]) -> list[int | None]:
    unique = set(cats)
    ids = sorted(cat for cat in unique if cat is not None)
    return [*ids, None] if None in unique else list(ids)


def _one_line(text: str) -> str:
    """메일 · 조건 줄에 넣는 글 — 줄바꿈을 빈칸으로(메일 줄이 갈리지 않게)."""
    return " ".join(text.splitlines())


def condition_line(
    floors: Sequence[str], cats: Sequence[int | None], cat_names: Mapping[int, str]
) -> str:
    """조건 줄 — 「공식 배치 · 층 모두」 / 「공식 배치 · C1 1F · C1 2F」, 분류를 거르면
    「 · 분류 1 · 분류 없음」 을 잇는다(분류 id 차례, 분류 없음 맨 끝)."""
    parts = [PLAN_WORD]
    parts += [floor_text(word) for word in floor_order(floors)] if floors else [ALL_FLOORS]
    parts += [_one_line(category_text(cat, cat_names)) for cat in _cat_order(cats)]
    return _SEPARATOR.join(parts)


def _line(row: ReportRow, state: State, texts: Mapping[int, str]) -> ReportLine:
    return ReportLine(
        no=row.no,
        title=row.title,
        floor=row.floor,
        place=row.place,
        cat=row.cat,
        state=state,
        before=row.before,
        after=row.after,
        author=row.author,
        cover_before=row.cover_before,
        cover_after=row.cover_after,
        n_before=row.n_before,
        n_after=row.n_after,
        text=texts.get(row.no),
    )


def build_report(
    rows: Iterable[ReportRow],
    *,
    start: date,
    end: date,
    today: date,
    floors: Sequence[str] = (),
    cats: Sequence[int | None] = (),
    texts: Mapping[int, str] | None = None,
    cat_names: Mapping[int, str] | None = None,
) -> Report:
    """보고 덩이 하나. 층 · 분류 조건을 먼저 거르고, 범위 · 상태는 보는 날로 판정한다."""
    view_day = report_view_day(end, today)
    floor_set = set(floors)
    cat_set = set(cats)
    chosen = [
        row
        for row in rows
        if (not floor_set or row.floor in floor_set) and (not cat_set or row.cat in cat_set)
    ]
    seen = in_view(chosen, start, end, view_day)
    lines: list[ReportLine] = []
    for row in seen:
        state = state_on(row, view_day)
        if state is not None:
            lines.append(_line(row, state, texts or {}))
    done = sorted(
        (line for line in lines if line.state == "done"),
        key=lambda line: (line.after or line.before, line.no),
    )
    doing = sorted(
        (line for line in lines if line.state == "doing"), key=lambda line: (line.before, line.no)
    )
    report = Report(
        start=start,
        end=end,
        view_day=view_day,
        made=today,
        floors=tuple(floor_order(floor_set)),
        cats=tuple(_cat_order(cat_set)),
        head=condition_line(tuple(floor_set), tuple(cat_set), cat_names or {}),
        tally=tally(chosen, start, end, view_day),
        done=tuple(done),
        doing=tuple(doing),
        listed=tuple(sorted(lines, key=lambda line: line.no)),
        mail="",
    )
    return replace(report, mail=mail_text(report))


def mail_text(report: Report) -> str:
    """메일 글 — 기간 · 조건 / 개선 n건(완료 · 진행 중) — 그중 새로 시작 / 층별 / 완료 제목(층) /
    「자세한 내용은 붙임 PDF」. 줄 끝 CRLF, 맨 끝 줄바꿈 없음. 개선 0건이면 층별 · 완료 줄을
    뺀다."""
    counted = report.tally
    lines = [
        f"개선 보고 {short_day(report.start)} ~ {short_day(report.end)} ({report.head})",
        f"개선 {counted.total}건(완료 {counted.done} · 진행 중 {counted.doing})"
        f" — 그중 기간 안에 시작 {counted.started}",
    ]
    if counted.total:
        floors = _SEPARATOR.join(f"{floor_text(word)} {count}" for word, count in counted.by_floor)
        lines.append(f"층별 {floors}")
        finished = _SEPARATOR.join(
            f"{_one_line(line.title)}({floor_text(line.floor)})" for line in report.done
        )
        lines.append(f"완료 — {finished}" if finished else NO_DONE)
    lines.append(MAIL_TAIL)
    return CRLF.join(lines)


def sketch_floors(report: Report) -> tuple[str, ...]:
    """층 작은 그림을 그릴 층 — 카드가 있는 층만, 층 차례(공식 도면을 이 층들로 연다)."""
    return tuple(word for word, _ in report.tally.by_floor)


def _on_canvas(plan: FloorPlan, x: float, y: float) -> bool:
    return -_EPSILON <= x <= plan.canvas_w + _EPSILON and -_EPSILON <= y <= plan.canvas_h + _EPSILON


def sketches(
    report: Report, rows: Iterable[Row], plans: Mapping[str, FloorPlan]
) -> tuple[Sketch, ...]:
    """층 작은 그림 재료 — `sketch_floors` 차례로, 공식 도면이 있는 층만.

    핀은 그 보고의 `listed` 카드(같은 번호의 줄에서 자리를 읽음)이고 상태는 보고 줄 그대로다.
    지금 캔버스 밖으로 나간 핀은 그림에 싣지 않는다(보고 수에는 그대로 든다)."""
    states = {line.no: line for line in report.listed}
    spots: dict[str, list[SketchPin]] = {}
    for row in rows:
        line = states.get(row.no)
        if line is None or line.floor != row.floor:
            continue
        spots.setdefault(row.floor, []).append(
            SketchPin(row.no, row.x, row.y, line.state, line.cat)
        )
    drawn: list[Sketch] = []
    for word in sketch_floors(report):
        plan = plans.get(word)
        if plan is None:
            continue
        pins = sorted(
            (pin for pin in spots.get(word, []) if _on_canvas(plan, pin.x, pin.y)),
            key=lambda pin: pin.no,
        )
        drawn.append(
            Sketch(
                floor=word,
                w=plan.canvas_w,
                h=plan.canvas_h,
                units=plan.units,
                columns=plan.columns,
                pins=tuple(pins),
            )
        )
    return tuple(drawn)
