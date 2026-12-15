# Purpose: 단축 일정 진척 보고 엑셀(누적 진척 · 지난 주 대비 · 진척 비교 · 이행 지연 시트)을 짓는다.

"""필요 단축 일정 「진척 보고」 엑셀(2026-11-29 사용자 답 — 사내 양식이 없어 앱이 꼴을 짓는다).

「내려받기 ▾」 메뉴의 「진척 보고」 가 내는 통이다. 시트는 넷까지다.

- **누적 진척** — 첫 기록 주부터 받은 날의 주(이번 주)까지 모든 주가 한 줄씩(빈 주 포함)인 한 표:
  주차 · 주 시작 · 단축 필요일수 · 지난 기록 대비 · 최종 목표 · 남은 일수와 그 주 기록의 상세(기록
  방식 · 넣기 화면 합계 · 목표 확보율 · 현재 일정 기준 · 공정 범위 · 조회 달 · 저장자). 이번 주
  줄은 굵다. 숫자는 그 주에 남긴 기록 값(「이번 주 값 넣기」 · 손으로 적은 수)이고 기록이 없는
  주는 칸을 비운다(0 이 아니다 — 설계 규칙 UI-DAT-06, 차트 선도 끊긴다). 최종 목표는 모든 줄에
  같은 값이다(목표선). 기록이 하나라도 있으면 꺾은선 차트(단축 필요일수 + 최종 목표 점선 —
  「주차별」 그림과 같은 토큰 색)를 표 아래(표가 길면 표 오른쪽 위)에 얹는다(`CumulativeTable` 이
  범위와 자리). 기록 선은 기록이 있는 주마다 점 표지가 서서 앞뒤 주가 빈 기록도 점 하나로 보인다.
- **지난 주 대비** — 스냅숏(설비 0037)이 있는 가장 가까운 두 기록 주를 견준다(손으로 적은 주를
  건너뜀 — `shortening_progress_reasons.snapshot_weeks`). 까닭 항목은 「주차별」 꼬리표와 같은
  가름(`explain_pair`)이고 항목 합 = 두 기록의 차이가 맞을 때만 싣는다(UI-DAT-07). 호기 줄은
  `unit_changes`(Qual 당김 · 밀림 · 필요 늦춰짐 · 당겨짐 · 신규 필요 · 해소 …)다. 현재 일정 기준 ·
  목표가 다르면 호기별로 가르지 않는다. 두 주 사이에 이름을 바꾼 호기는 지금 이름 한 줄이고, 같은
  호기인지 모르는 해소 · 신규 필요가 한 공정에 함께면 머리 「이름 바꿈 의심」(「주차별」 풍선과 같은
  글). 견준 앞 주 뒤의 손으로 적은 주는 「비교 없음(손으로 적음)」
  한 줄씩이다.
- **진척 비교 · 이행 지연** — 화면에서 기준선을 골랐을 때만 선다. 기준선과 받은 날의 계획을 견준
  값이라(얼린 진척 비교는 없다 — 0037 은 호기 표만 남긴다) 머리에 받은 날을 적는다. 호기는 지금
  이름이고, 기준선 뒤에 이름이 바뀐 호기는 끝 칸 「기준선 호기」 에 그때 이름을 적는다(풍선을 볼 수
  없는 받은 사람이 기준선 때 이름으로 찾게). 이행 지연은
  화면 표 차례 끝에 빈 칸 조치 상태 · 메모를 더한다(받은 사람이 적는다).

시트 맨 위는 제목 한 줄과 (이름, 값) 머리 줄이고 첫 줄이 「바탕」 — 그 시트의 숫자가 무엇인지(남긴
값 / 받은 날 기준)다. 넣기 스냅숏을 못 읽어 기록만으로 지은 통은 누적 진척 · 지난 주 대비 머리에
「조건 표지」(`SNAPSHOT_UNREAD_MARK`)가 선다. 진척 비교 · 이행 지연의 화면 조건 줄(목표 · 기준 ·
공정 범위 · 기준선 · 기준선과 견줌 주의 · 조건 표지)은 부르는 쪽이 화면과 같은 함수로 지어
넘긴다(`ProgressPart.heading`). 공정은 화면처럼 표시명이다(`label`). 색은 밝은 테마 토큰이다(엑셀은
흰 바탕 — `theme.pinned_mode`).

순수 함수다 — Streamlit 을 import 하지 않고 세션 · 캐시 · DB 를 읽지 않는다. 화면은 그 바이트를
조건 키로 세션에 기억한다(`required_shortening_panel` — `sheet_download.remembered_bytes`).
"""

from __future__ import annotations

import functools
import math
import numbers
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Final

import numpy as np
import pandas as pd

from capa_simulation.design import theme, tokens
from capa_simulation.io.xlsx_small import (
    CellRange,
    Chart,
    ChartSeries,
    Edge,
    Sheet,
    Style,
    XlsxCell,
    workbook_bytes,
)
from capa_simulation.services.month_columns import month_label
from capa_simulation.services.shortening_baseline import ShorteningBaselineSummary
from capa_simulation.services.shortening_progress import (
    BASELINE_UNIT_COLUMN,
    PROGRESS_IMPROVED,
    PROGRESS_NEW,
    PROGRESS_REBASED,
    PROGRESS_RESOLVED,
    PROGRESS_WORSENED,
    ProgressSummary,
    progress_rows_in_order,
)
from capa_simulation.services.shortening_progress_log import (
    ProgressEntry,
    ProgressLog,
    ProgressWeek,
    summarize_log,
)
from capa_simulation.services.shortening_progress_reasons import (
    PROGRESS_TAGS,
    RENAMED_NOTE,
    TAG_SCOPE,
    UNIT_CHANGE_COLUMN,
    ProgressSnapshot,
    ProgressSnapshotDraft,
    WeekChange,
    explain_pair,
    snapshot_lineage,
    snapshot_weeks,
    unit_changes,
)
from capa_simulation.services.shortening_watch import (
    DELAYED_COLUMNS,
    MANAGER_COLUMN,
    row_manager,
)

__all__ = [
    "CUMULATIVE_SHEET",
    "DELAYED_SHEET",
    "HAND_WRITTEN",
    "NO_COMPARISON_HAND",
    "PROGRESS_SHEET",
    "REPORT_SCHEMA_VERSION",
    "REPORT_TITLE",
    "SNAPSHOT_UNREAD_MARK",
    "WEEK_SHEET",
    "CumulativeTable",
    "ProgressPart",
    "ReportRequest",
    "cumulative_sheet",
    "report_file_name",
    "report_sheets",
    "shortening_report_workbook",
]

REPORT_TITLE: Final = "필요 단축 일정 진척 보고"
CUMULATIVE_SHEET: Final = "누적 진척"
WEEK_SHEET: Final = "지난 주 대비"
PROGRESS_SHEET: Final = "진척 비교"
DELAYED_SHEET: Final = "이행 지연"
# 시트 꼴 판 — 꼴(칸 · 차례 · 머리 줄 · 차트)을 바꾸면 올린다. 화면의 기억 키에 든다.
REPORT_SCHEMA_VERSION: Final = 5
FILE_STEM: Final = "required_shortening_report"
# 기록 방식 칸 값 — 넣기 스냅숏이 그 기록 줄과 함께 남은 주 / 손으로만 적은 주.
FILLED: Final = "넣기"
HAND_WRITTEN: Final = "손으로 적음"
NO_COMPARISON_HAND: Final = "비교 없음(손으로 적음)"
# 넣기 스냅숏을 못 읽어 기록만으로 지은 통의 누적 진척 · 지난 주 대비 머리 줄(진척 비교 · 이행
# 지연 머리의 「조건 표지」 와 같은 꼴).
MARK_NAME: Final = "조건 표지"
SNAPSHOT_UNREAD_MARK: Final = "넣기 스냅숏을 읽지 못해 기록만으로 지음"
# 시트 머리 「바탕」 — 그 시트의 숫자가 무엇인가(총괄 지시 — 남긴 값 / 받은 날 기준).
BASIS_STORED: Final = (
    "그 주 「이번 주 값 넣기」 · 손으로 남긴 기록 값 — 받는 날과 상관없이 같습니다"
)
BASIS_SNAPSHOT: Final = (
    "「이번 주 값 넣기」 로 남긴 화면 호기 표(스냅숏)끼리 견줌 — 받는 날과 상관없이 같습니다"
)
BASIS_RECEIVED: Final = "기준선과 받은 날의 계획을 견줌 — 받는 날마다 달라집니다"
BASIS_DELAYED: Final = (
    "받은 날 기준 — 기준선 목표 Qual 이 받은 날보다 앞인데 설비 마스터 Qual 이 끝나지 않은 당긴 "
    "호기"
)
# 「누적 진척」 표 칸(차례가 열 번호다). 차트는 주차 · 단축 필요일수 · 최종 목표 세 열을 읽는다.
CUMULATIVE_COLUMNS: Final = (
    "주차",
    "주 시작",
    "단축 필요일수",
    "지난 기록 대비",
    "최종 목표",
    "남은 일수",
    "기록",
    "넣기 화면 합계",
    "목표 확보율",
    "현재 일정 기준",
    "공정 범위",
    "조회 달",
    "저장자",
)
WEEK_COLUMN: Final = 0
DAYS_COLUMN: Final = 2
GOAL_COLUMN: Final = 4
# 차트 자리(줄 · 열 수). 표가 한 분기(13주)까지면 표 아래 한 줄 띄워 B 열부터(굳힌 A 열을 걸치지
# 않는다 — 주 시작 ~ 기록 여섯 열), 더 길면 표 아래 차트가 첫 화면 밖이라 표 오른쪽 한 열 띄운
# 곳의 맨 위(굳힌 머리 줄 아래 첫 줄 — 기본 너비 여덟 열)다.
CHART_BELOW_MAX_WEEKS: Final = 13
CHART_GAP_COLUMNS: Final = 1
CHART_HEIGHT_ROWS: Final = 18
CHART_BELOW_COLUMNS: Final = 6
CHART_WIDTH_COLUMNS: Final = 8
# 진척 비교 표 칸 — 「진척 비교 CSV」 와 같은 차례(목표 칸은 머리 줄로) · 담당자 · 끝에 이름을 바꾼
# 호기만 채우는 기준선 때 이름.
PROGRESS_TABLE_COLUMNS: Final = (
    "공정",
    "호기",
    "구분",
    "상태",
    "과거 필요 시점",
    "과거 확보 시점",
    "과거 단축일수",
    "현재 필요 시점",
    "현재 확보 시점",
    "현재 단축일수",
    "단축일수 증감",
    "필요 시점 이동(일)",
    "확보 시점 이동(일)",
    "모듈 수",
    MANAGER_COLUMN,
    BASELINE_UNIT_COLUMN,
)
# 이행 지연 표 칸 — 화면 표(`shortening_watch.DELAYED_COLUMNS`) 차례 끝에 받은 사람이 적을 빈 칸 둘.
ACTION_COLUMN: Final = "조치 상태"
MEMO_COLUMN: Final = "메모"
DELAYED_TABLE_COLUMNS: Final = (*DELAYED_COLUMNS, ACTION_COLUMN, MEMO_COLUMN)
# 숫자 꼴 — 일수 · 부호 붙은 증감(부호 글자는 화면처럼 U+2212) · 목표 %. 남은 일수도 일수 꼴이다 —
# 목표에 닿거나 넘으면 0(머리 「목표 도달」 · 화면 「남은 n일」 처럼 음수를 적지 않는다).
DAYS_FORMAT: Final = "#,##0"
SIGNED_FORMAT: Final = '+#,##0;"−"#,##0;#,##0'
PERCENT_FORMAT: Final = "0%"
# 글자 크기(pt) · 열 너비(엑셀 단위).
TITLE_SIZE: Final = 12.0
SMALL_SIZE: Final = 9.0
MIN_WIDTH: Final = 6.0
MAX_WIDTH: Final = 40.0
_DATE_COLUMNS: Final = ("과거 필요 시점", "과거 확보 시점", "현재 필요 시점", "현재 확보 시점")
_DELAYED_DATE_COLUMNS: Final = frozenset({"기준선 목표 Qual", "Qual일정", "Qual실적"})
_SIGNED_COLUMNS: Final = frozenset({"단축일수 증감", "필요 시점 이동(일)", "확보 시점 이동(일)"})

Line = list[XlsxCell | None]


@dataclass(frozen=True, eq=False)
class ProgressPart:
    """기준선을 골랐을 때만 — 진척 비교 · 이행 지연 시트의 재료(받은 날의 계획과 견준 값).

    `rows` 는 화면이 짝지은 행(`compare_progress` — 고른 목표), `processes` 는 화면의 카드 차례(범위
    밖 공정은 뒤 — 「진척 비교 CSV」 와 같은 차례), `summary` 는 화면 요약과 같은 값, `delayed` 는
    이행 지연 표(`delayed_units`), `managers` 는 호기 → 담당자, `heading` 은 화면 조건 줄(목표 ·
    기준 · 공정 범위 · 기준선 · 시나리오 · 조회기간 · 설비 시나리오 · 조건 표지)이다.
    """

    baseline: ShorteningBaselineSummary
    rows: pd.DataFrame
    processes: tuple[str, ...]
    summary: ProgressSummary
    delayed: pd.DataFrame
    managers: Mapping[str, str] = field(default_factory=dict)
    heading: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, eq=False)
class ReportRequest:
    """통 한 벌의 재료 — 화면 회차가 값으로 잡아 넘긴다. `today` 는 받은 날(계획의 오늘 — 이번 주를
    정한다), `log` · `snapshots` 는 누적 진척 기록과 넣기 스냅숏(설비 0036 · 0037), `label` 은 공정
    표시명 함수, `progress` 는 기준선을 골랐을 때만이다. `snapshots_unread` 는 스냅숏을 못 읽어
    `snapshots` 를 비우고 지은 통 — 누적 진척 · 지난 주 대비 머리에 조건 표지를 단다."""

    today: date
    log: ProgressLog
    snapshots: Mapping[ProgressWeek, ProgressSnapshot] = field(default_factory=dict)
    label: Callable[[str], str] = str
    progress: ProgressPart | None = None
    snapshots_unread: bool = False

    @property
    def week(self) -> ProgressWeek:
        """받은 날의 ISO 주 — 이번 주."""
        return ProgressWeek.of(self.today)


@dataclass(frozen=True)
class CumulativeTable:
    """「누적 진척」 표의 자리(줄 · 열 0부터) — 꺾은선의 항목 · 계열 범위와 차트 자리."""

    header_row: int
    first_row: int
    last_row: int
    last_column: int

    @property
    def weeks(self) -> int:
        """표의 주 수(줄 수)."""
        return self.last_row - self.first_row + 1

    @property
    def categories(self) -> CellRange:
        """주차 열(항목)."""
        return CellRange((self.first_row, WEEK_COLUMN), (self.last_row, WEEK_COLUMN))

    @property
    def days(self) -> CellRange:
        """단축 필요일수 열(기록 — 빈 주는 빈 칸)."""
        return CellRange((self.first_row, DAYS_COLUMN), (self.last_row, DAYS_COLUMN))

    @property
    def goal(self) -> CellRange:
        """최종 목표 열(목표선 — 목표가 없으면 빈 칸)."""
        return CellRange((self.first_row, GOAL_COLUMN), (self.last_row, GOAL_COLUMN))

    @property
    def chart_anchor(self) -> tuple[tuple[int, int], tuple[int, int]]:
        """차트 자리 (왼쪽 위 칸, 오른쪽 아래 칸) — 표가 `CHART_BELOW_MAX_WEEKS` 주까지면 표 아래
        빈 자리, 더 길면 표 오른쪽 위."""
        if self.weeks <= CHART_BELOW_MAX_WEEKS:
            top, left, width = self.last_row + 2, 1, CHART_BELOW_COLUMNS
        else:
            top = self.first_row
            left, width = self.last_column + 1 + CHART_GAP_COLUMNS, CHART_WIDTH_COLUMNS
        return (top, left), (top + CHART_HEIGHT_ROWS - 1, left + width - 1)


def report_file_name(week: ProgressWeek) -> str:
    """`required_shortening_report_{YY-W##}.xlsx` — 받은 날의 주(꼬리 `_unsaved` 는 부르는 쪽)."""
    return f"{FILE_STEM}_{week.label}.xlsx"


def shortening_report_workbook(request: ReportRequest) -> bytes:
    """엑셀 통 바이트 — 시트 차례는 누적 진척 · 지난 주 대비(· 진척 비교 · 이행 지연)."""
    return workbook_bytes(report_sheets(request))


def report_sheets(request: ReportRequest) -> list[Sheet]:
    """시트들 — 밝은 테마 토큰으로 칠한다."""
    with theme.pinned_mode("light"):
        sheets = [cumulative_sheet(request)[0], _week_sheet(request)]
        if request.progress is not None:
            sheets += [
                _progress_sheet(request, request.progress),
                _delayed_sheet(request, request.progress),
            ]
    return sheets


# ================================================================== 누적 진척


def cumulative_sheet(request: ReportRequest) -> tuple[Sheet, CumulativeTable]:
    """「누적 진척」 시트와 그 표 자리. 줄은 첫 기록 주부터 이번 주(기록이 더 뒤면 그 주)까지 모든
    주이고 오래된 주가 위다. 표 머리 줄까지 굳힌다 — 이 시트만(다른 시트는 머리 · 요약 줄이 길어
    굳히면 화면을 덮는다). 기록이 하나라도 있으면 꺾은선 차트를 얹는다. 지금
    테마 토큰으로 칠한다 — `report_sheets` 가 밝게로 못박고 부른다."""
    log, week = request.log, request.week
    fresh = set(snapshot_weeks(log, request.snapshots))
    headline = summarize_log(log, request.today)
    goal = log.goal.goal
    heading: list[tuple[str, str]] = [("바탕", BASIS_STORED), ("받은 날", _received(request))]
    if headline.latest is None:
        heading.append(("지금 일수", "기록 없음"))
    else:
        change = (
            "" if headline.change is None else f" · 지난 기록 대비 {_signed_days(headline.change)}"
        )
        heading.append(
            ("지금 일수", f"{_days(headline.latest.days)} ({headline.latest.week.label}){change}")
        )
    if goal is None:
        heading.append(("최종 목표", "미지정"))
    else:
        left = ""
        if headline.remaining is not None:
            left = " · 목표 도달" if headline.reached else f" · 남은 {_days(headline.remaining)}"
            if headline.overdue:
                left += " · 목표 주차 지남"
        heading.append(("최종 목표", f"{_days(goal.days)} ({goal.week.label}){left}"))
    if request.snapshots_unread:
        heading.append((MARK_NAME, SNAPSHOT_UNREAD_MARK))
    rows = _head_lines(CUMULATIVE_SHEET, heading)
    header_row = len(rows)
    rows.append(_header_line(CUMULATIVE_COLUMNS))
    entries = {entry.week: entry for entry in log.entries}
    changes = dict(zip((entry.week for entry in log.entries), log.changes(), strict=True))
    weeks = _axis(log, week)
    for current in weeks:
        entry = entries.get(current)
        snapshot = request.snapshots.get(current) if current in fresh else None
        rows.append(
            _cumulative_line(
                current,
                entry,
                changes.get(current),
                goal.days if goal is not None else None,
                snapshot.draft if snapshot is not None else None,
                this_week=current == week,
            )
        )
    table = CumulativeTable(
        header_row=header_row,
        first_row=header_row + 1,
        last_row=header_row + len(weeks),
        last_column=len(CUMULATIVE_COLUMNS) - 1,
    )
    charted = bool(log.entries)
    sheet = Sheet(
        name=CUMULATIVE_SHEET,
        rows=rows,
        widths=_widths(rows, header_row),
        freeze=(header_row + 1, 1),
        charts=(_cumulative_chart(table, goal=goal is not None),) if charted else (),
    )
    return sheet, table


def _cumulative_chart(table: CumulativeTable, *, goal: bool) -> Chart:
    """「누적 진척」 꺾은선 — 주차별 단축 필요일수(기록 없는 주는 빈 칸이라 선이 끊기고, 기록이
    있는 주마다 점 표지 — 앞뒤 주가 빈 기록도 보인다)와 최종 목표 점선(목표가 있을 때만, 표지
    없음). 계열 이름은 표 머리 칸, 색은 「주차별」 그림과 같은 토큰(기록 선 `ACCENT` · 목표선
    `TEXT`)."""
    series = [ChartSeries(table.days, name=(table.header_row, DAYS_COLUMN), markers=True)]
    if goal:
        series.append(ChartSeries(table.goal, name=(table.header_row, GOAL_COLUMN), dashed=True))
    top_left, bottom_right = table.chart_anchor
    return Chart(
        kind="line",
        categories=table.categories,
        series=tuple(series),
        top_left=top_left,
        bottom_right=bottom_right,
        y_title="일",
        number_format=DAYS_FORMAT,
        colors=(_hex(tokens.ACCENT), _hex(tokens.TEXT)),
    )


def _axis(log: ProgressLog, week: ProgressWeek) -> list[ProgressWeek]:
    """첫 기록 주(없으면 이번 주)부터 이번 주 · 마지막 기록 주 가운데 늦은 주까지 모든 주."""
    start = log.entries[0].week if log.entries else week
    end = max(week, log.entries[-1].week) if log.entries else week
    start = min(start, end)
    return [start.shifted(offset) for offset in range(start.weeks_until(end) + 1)]


def _cumulative_line(
    week: ProgressWeek,
    entry: ProgressEntry | None,
    change: int | None,
    goal: int | None,
    draft: ProgressSnapshotDraft | None,
    *,
    this_week: bool,
) -> Line:
    """한 주 — 기록이 없으면 주차 · 주 시작 · 최종 목표만(나머지 빈 칸)."""
    days = entry.days if entry is not None else None
    values: list[tuple[object, str | None]] = [
        (week.label, None),
        (f"{week.monday:%Y-%m-%d}", None),
        (days, DAYS_FORMAT),
        (change, SIGNED_FORMAT),
        (goal, DAYS_FORMAT),
        (max(days - goal, 0) if days is not None and goal is not None else None, DAYS_FORMAT),
        (None if entry is None else (FILLED if draft is not None else HAND_WRITTEN), None),
        (None if draft is None else draft.days, DAYS_FORMAT),
        (None if draft is None else draft.level_percent / 100, PERCENT_FORMAT),
        (None if draft is None else draft.basis, None),
        (None if draft is None else _draft_scope(draft), None),
        (None if draft is None else _span(draft.months), None),
        ((entry.recorded_by or None) if entry is not None else None, None),
    ]
    return [_body_cell(value, number_format, bold=this_week) for value, number_format in values]


# ================================================================== 지난 주 대비


def _week_sheet(request: ReportRequest) -> Sheet:
    """「지난 주 대비」 — 스냅숏이 있는 가장 가까운 두 기록 주의 까닭 항목과 바뀐 호기. 조건 표지는
    견준 주 줄들 뒤 · 손으로 적은 주 줄들 앞이다."""
    log, label = request.log, request.label
    filled = snapshot_weeks(log, request.snapshots)
    entries = {entry.week: entry for entry in log.entries}
    heading: list[tuple[str, str]] = [("바탕", BASIS_SNAPSHOT), ("받은 날", _received(request))]
    pair = filled[-2:] if len(filled) >= 2 else None
    anchor = filled[-2] if len(filled) >= 2 else (filled[-1] if filled else None)
    change: WeekChange | None = None
    units: pd.DataFrame | None = None
    if pair is None:
        heading.append(("견준 주", "넣기로 남긴 주가 둘이 안 돼 견주지 않습니다"))
    else:
        older, newer = pair
        past, current = request.snapshots[older].draft, request.snapshots[newer].draft
        lineage = snapshot_lineage(request.snapshots[older], request.snapshots[newer])
        change = explain_pair(
            older,
            entries[older].days,
            past,
            newer,
            entries[newer].days,
            current,
            lineage=lineage,
        )
        units = unit_changes(past, current, lineage=lineage)
        between = change.weeks_between
        heading.append(
            (
                "견준 주",
                f"{older.label} → {newer.label}" + (f" · {between}주 사이" if between > 1 else ""),
            )
        )
        heading.append((older.label, _snapshot_text(entries[older], past)))
        heading.append((newer.label, _snapshot_text(entries[newer], current)))
        heading.append(("기록 차이", _signed_days(change.change)))
        if change.virtual is not None:
            heading.append(("추가N", f"{change.virtual[0]}대 → {change.virtual[1]}대"))
        if change.renamed:
            heading.append(
                (
                    "이름 바꿈 의심",
                    " · ".join(f"{label(process)} — {RENAMED_NOTE}" for process in change.renamed),
                )
            )
        inputs = [
            *change.inputs,
            *(
                f"{label(process)} Cut-off {before}일 → {after}일"
                for process, before, after in change.cutoffs
            ),
        ]
        if inputs:
            heading.append(("입력 바뀜", " · ".join(inputs)))
    if request.snapshots_unread:
        heading.append((MARK_NAME, SNAPSHOT_UNREAD_MARK))
    filled_set = set(filled)
    for entry in log.entries:
        if entry.week in filled_set or (anchor is not None and entry.week <= anchor):
            continue
        heading.append((entry.week.label, NO_COMPARISON_HAND))
    rows = _head_lines(WEEK_SHEET, heading)
    start = len(rows)
    if change is not None and units is not None:
        rows += _reason_lines(change, label)
        rows.append([])
        rows += _unit_lines(units, change, label)
    return Sheet(name=WEEK_SHEET, rows=rows, widths=_widths(rows, start))


def _snapshot_text(entry: ProgressEntry, draft: ProgressSnapshotDraft) -> str:
    """견준 주 한 줄 — 기록 · 넣기 화면 합계 · 그 화면 조건(목표 · 기준 · 공정 범위 · 조회 달 ·
    오늘)."""
    return " · ".join(
        (
            f"기록 {_days(entry.days)}",
            f"넣기 화면 합계 {_days(draft.days)}",
            f"목표 {draft.level_percent}%",
            draft.basis,
            f"공정 {_draft_scope(draft)}",
            f"조회 {_span(draft.months)}",
            f"오늘 {draft.today:%Y-%m-%d}",
        )
    )


def _reason_lines(change: WeekChange, label: Callable[[str], str]) -> list[Line]:
    """까닭 항목 표(꼬리표 · 공정 · 대수 · 일수 · 덧말)와 합 줄. 항목 합이 기록 차이와 맞지 않으면
    항목을 싣지 않고 한 줄로 알린다(설계 규칙 UI-DAT-07)."""
    if not change.balanced:
        return [
            [
                _note_cell(
                    f"항목 합 {_signed_days(change.total)} ≠ 기록 차이 "
                    f"{_signed_days(change.change)} — 까닭을 싣지 않습니다"
                )
            ]
        ]
    if not change.items:
        return [[_note_cell("까닭 항목이 없습니다(기록 차이 0일)")]]
    lines: list[Line] = [_header_line(("까닭", "공정", "대수", "일수", "덧말"))]
    for item in change.items:
        process = label(item.process) if item.process is not None else None
        if item.tag == TAG_SCOPE and item.parts:
            process = " · ".join(f"{label(name)} {_signed_days(days)}" for name, days in item.parts)
        color = _delta_color(item.days) if item.progress else tokens.TEXT_MUTED
        lines.append(
            [
                _body_cell(item.tag, None, color=color),
                _body_cell(process, None),
                _body_cell(item.units or None, DAYS_FORMAT),
                _body_cell(item.days, SIGNED_FORMAT),
                _body_cell(item.note or None, None),
            ]
        )
    lines.append(
        [
            _body_cell("합", None, bold=True),
            _body_cell("= 기록 차이", None, bold=True),
            _body_cell(None, None, bold=True),
            _body_cell(change.total, SIGNED_FORMAT, bold=True),
            _body_cell(None, None, bold=True),
        ]
    )
    return lines


def _unit_lines(units: pd.DataFrame, change: WeekChange, label: Callable[[str], str]) -> list[Line]:
    """바뀐 호기 표 — 두 기록 주의 필요 · 확보 시점 · 단축일수와 증감 · 이동(진척 비교와 같은 필요 →
    확보 차례). 현재 일정 기준 · 목표가 다르면(`WeekChange.conditions` — 스냅숏 합이 같아 「기준
    바뀜」 항목이 없어도) 가르지 않았다는 한 줄."""
    if change.conditions:
        return [
            [
                _note_cell(
                    "현재 일정 기준 · 목표가 달라 호기별로 가르지 않습니다("
                    + " · ".join(change.conditions)
                    + ")"
                )
            ]
        ]
    if units.empty:
        return [[_note_cell("단축일수가 바뀐 당긴 호기가 없습니다")]]
    older, newer = change.previous.label, change.week.label
    headers = (
        "공정",
        "호기",
        UNIT_CHANGE_COLUMN,
        f"{older} 필요 시점",
        f"{older} 확보 시점",
        f"{older} 단축일수",
        f"{newer} 필요 시점",
        f"{newer} 확보 시점",
        f"{newer} 단축일수",
        "단축일수 증감",
        "필요 시점 이동(일)",
        "확보 시점 이동(일)",
        "모듈 수",
    )
    lines: list[Line] = [_header_line(headers)]
    for record in units.to_dict("records"):
        tag = str(record[UNIT_CHANGE_COLUMN])
        delta = _whole(record["단축일수 증감"])
        color = _delta_color(delta or 0) if tag in PROGRESS_TAGS else tokens.TEXT_MUTED
        lines.append(
            [
                _body_cell(label(str(record["공정"])), None),
                _body_cell(str(record["호기"]), None),
                _body_cell(tag, None, color=color),
                _body_cell(_iso(record["과거 필요 시점"]), None),
                _body_cell(_iso(record["과거 확보 시점"]), None),
                _body_cell(_whole(record["과거 단축일수"]), DAYS_FORMAT),
                _body_cell(_iso(record["현재 필요 시점"]), None),
                _body_cell(_iso(record["현재 확보 시점"]), None),
                _body_cell(_whole(record["현재 단축일수"]), DAYS_FORMAT),
                _body_cell(delta, SIGNED_FORMAT),
                _body_cell(_whole(record["필요 시점 이동(일)"]), SIGNED_FORMAT),
                _body_cell(_whole(record["확보 시점 이동(일)"]), SIGNED_FORMAT),
                _body_cell(_whole(record["모듈 수"]), DAYS_FORMAT),
            ]
        )
    return lines


# ================================================================== 진척 비교 · 이행 지연


def _progress_sheet(request: ReportRequest, part: ProgressPart) -> Sheet:
    """「진척 비교」 — 요약 줄(화면 요약과 같은 값)과 호기마다 한 줄(화면 카드 차례)."""
    summary = part.summary
    heading = [("바탕", BASIS_RECEIVED), ("받은 날", _received(request)), *part.heading]
    rows = _head_lines(PROGRESS_SHEET, heading)
    counts = [
        f"개선 {summary.improved}",
        f"악화 {summary.worsened}",
        f"변동 없음 {summary.unchanged}",
        f"신규 {summary.new}",
        f"해소 {summary.resolved}",
    ]
    if summary.kept_new:
        counts.append(f"신규 유지 {summary.kept_new}")
    if summary.lapsed:
        counts.append(f"필요 시점 지남 {summary.lapsed}")
    if summary.rebased:
        counts.append(f"기준 바뀜 {summary.rebased}")
    rows += [
        _value_line("단축 필요일수 합계 · 과거", summary.past_days, DAYS_FORMAT),
        _value_line("단축 필요일수 합계 · 현재", summary.current_days, DAYS_FORMAT),
        _value_line("단축 필요일수 증감", summary.change, SIGNED_FORMAT),
    ]
    withheld = []
    if summary.lapsed:
        withheld.append(
            f"필요 시점 지난 {summary.lapsed}대(현재 {summary.lapsed_current_days:,}일)"
        )
    if summary.rebased:
        withheld.append(f"기준 바뀜 {summary.rebased}대(현재 {summary.rebased_current_days:,}일)")
    if withheld:
        rows.append(_value_line("합계에서 뺀 몫", " · ".join(withheld) + " 빼고 견줌", None))
    rows += [
        _value_line("호기 변동", " · ".join(counts), None),
        _value_line(
            "신규 투자(추가N)", f"{summary.past_virtual}대 → {summary.current_virtual}대", None
        ),
        [],
    ]
    chosen = progress_rows_in_order(part.rows, part.processes)
    if chosen.empty:
        rows.append([_note_cell("기준선과 지금 모두 단축할 호기가 없습니다")])
        return Sheet(name=PROGRESS_SHEET, rows=rows, widths=_widths(rows, len(rows)))
    header_row = len(rows)
    rows.append(_header_line(PROGRESS_TABLE_COLUMNS))
    for record in chosen.to_dict("records"):
        line: Line = []
        for column in PROGRESS_TABLE_COLUMNS:
            if column == "공정":
                line.append(_body_cell(request.label(str(record["공정"])), None))
            elif column == MANAGER_COLUMN:
                line.append(_body_cell(row_manager(record, part.managers), None))
            elif column == "상태":
                status = str(record["상태"])
                line.append(_body_cell(status, None, color=_status_color(status)))
            elif column in _DATE_COLUMNS:
                line.append(_body_cell(_iso(record[column]), None))
            elif column in ("호기", "구분"):
                line.append(_body_cell(str(record[column]), None))
            elif column == BASELINE_UNIT_COLUMN:
                line.append(_body_cell(_text(record[column]), None))
            else:
                number_format = SIGNED_FORMAT if column in _SIGNED_COLUMNS else DAYS_FORMAT
                line.append(_body_cell(_whole(record[column]), number_format))
        rows.append(line)
    return Sheet(name=PROGRESS_SHEET, rows=rows, widths=_widths(rows, header_row))


def _delayed_sheet(request: ReportRequest, part: ProgressPart) -> Sheet:
    """「이행 지연」 — 지난 일수가 긴 차례(화면 표와 같음), 조치 상태 · 메모는 빈 칸."""
    heading = [("바탕", BASIS_DELAYED), ("받은 날", _received(request)), *part.heading]
    rows = _head_lines(DELAYED_SHEET, heading)
    frame = part.delayed
    if frame.empty:
        rows.append([_note_cell("기준선 목표 Qual 이 지난 당긴 호기는 모두 Qual 을 마쳤습니다")])
        return Sheet(name=DELAYED_SHEET, rows=rows, widths=_widths(rows, len(rows)))
    header_row = len(rows)
    rows.append(_header_line(DELAYED_TABLE_COLUMNS))
    for record in frame.to_dict("records"):
        line: Line = []
        for column in DELAYED_TABLE_COLUMNS:
            if column == "공정":
                line.append(_body_cell(request.label(str(record["공정"])), None))
            elif column in (ACTION_COLUMN, MEMO_COLUMN):
                line.append(_body_cell(None, None))
            elif column == "지난 일수":
                line.append(_body_cell(_whole(record[column]), DAYS_FORMAT))
            elif column in _DELAYED_DATE_COLUMNS:
                line.append(_body_cell(_iso(record.get(column)), None))
            else:
                line.append(_body_cell(_text(record.get(column)), None))
        rows.append(line)
    widths = _widths(rows, header_row)
    widths[len(DELAYED_TABLE_COLUMNS) - 2] = max(widths[len(DELAYED_TABLE_COLUMNS) - 2], 14.0)
    widths[len(DELAYED_TABLE_COLUMNS) - 1] = MAX_WIDTH
    return Sheet(name=DELAYED_SHEET, rows=rows, widths=widths)


# ================================================================== 칸


def _head_lines(sheet: str, heading: Sequence[tuple[str, str]]) -> list[Line]:
    """제목 한 줄 · (이름, 값) 머리 줄 · 빈 줄."""
    rows: list[Line] = [
        [
            XlsxCell(
                f"{REPORT_TITLE} · {sheet}",
                Style(bold=True, size=TITLE_SIZE, color=_hex(tokens.TEXT)),
            )
        ]
    ]
    for name, value in heading:
        rows.append(
            [
                XlsxCell(name, Style(color=_hex(tokens.TEXT_MUTED), size=SMALL_SIZE)),
                XlsxCell(value, Style(color=_hex(tokens.TEXT), size=SMALL_SIZE)),
            ]
        )
    rows.append([])
    return rows


def _value_line(name: str, value: object, number_format: str | None) -> Line:
    """요약 한 줄 — 이름(흐림) · 값(숫자면 숫자 칸)."""
    return [
        XlsxCell(name, Style(color=_hex(tokens.TEXT_MUTED))),
        XlsxCell(
            _plain(value),
            Style(
                color=_hex(tokens.TEXT), bold=True, number_format=number_format, horizontal="left"
            ),
        ),
    ]


def _header_line(columns: Sequence[str]) -> Line:
    style = Style(
        bold=True,
        color=_hex(tokens.TEXT),
        fill=_hex(tokens.HEADER_BACKGROUND),
        horizontal="center",
        wrap=True,
        bottom=Edge("medium", _hex(tokens.BORDER_STRONG)),
    )
    return [XlsxCell(name, style) for name in columns]


def _body_cell(
    value: object, number_format: str | None, *, bold: bool = False, color: str | None = None
) -> XlsxCell:
    return XlsxCell(
        _plain(value),
        _body_style(number_format, bold, _hex(color or tokens.TEXT), _hex(tokens.BORDER)),
    )


@functools.lru_cache(maxsize=64)
def _body_style(number_format: str | None, bold: bool, color: str, border: str) -> Style:
    """표 칸 서식 — 같은 (꼴, 굵기, 글자색, 테두리색)이면 한 벌을 함께 쓴다(칸마다 새로 짓지
    않는다). 색은 풀린 `#RRGGBB` 라 테마 판과 상관없다."""
    return Style(bold=bold, color=color, number_format=number_format, bottom=Edge("thin", border))


def _note_cell(text: str) -> XlsxCell:
    return XlsxCell(text, Style(color=_hex(tokens.TEXT_MUTED)))


def _widths(rows: Sequence[Line], start: int) -> dict[int, float]:
    """열 너비 어림 — 표가 시작하는 줄(`start`)부터의 칸 글자 폭(넓은 글자는 둘). 그 위 머리
    줄(이름 · 값)의 값은 넘쳐 옆 빈 칸으로 흐르므로 이름 열(첫 열)만 센다. 제목 줄은 세지 않는다."""
    widths: dict[int, float] = {}
    for position, line in enumerate(rows):
        for column, cell in enumerate(line):
            if cell is None or cell.value is None:
                continue
            if position < start and column > 0:
                continue
            if position == 0:
                continue
            text = _shown(cell)
            widths[column] = max(widths.get(column, 0.0), _text_width(text))
    return {column: min(MAX_WIDTH, max(MIN_WIDTH, width + 2)) for column, width in widths.items()}


def _shown(cell: XlsxCell) -> str:
    value = cell.value
    if isinstance(value, float) and cell.style.number_format == PERCENT_FORMAT:
        return f"{value:.0%}"
    if isinstance(value, (int, float)):
        return f"{value:+,.0f}" if cell.style.number_format == SIGNED_FORMAT else f"{value:,.0f}"
    return str(value)


def _text_width(text: str) -> float:
    return float(sum(2 if unicodedata.east_asian_width(char) in ("W", "F") else 1 for char in text))


# ================================================================== 값


def _received(request: ReportRequest) -> str:
    return f"{request.today:%Y-%m-%d} ({request.week.label})"


def _draft_scope(draft: ProgressSnapshotDraft) -> str:
    count = len(draft.processes)
    return f"고른 {count}개" if draft.selected else f"전체 {count}개"


def _span(months: Sequence[int]) -> str:
    return f"{month_label(int(months[0]))}–{month_label(int(months[-1]))}"


def _days(value: int) -> str:
    return f"{value:,}일"


def _signed_days(change: int) -> str:
    if change > 0:
        return f"+{change:,}일"
    if change < 0:
        return f"−{-change:,}일"
    return "0일"


def _delta_color(delta: int) -> str:
    """줄임 `ACCENT` · 늘어남 `DELTA_INCREASE` · 0 흐림(화면 증감 글자색)."""
    if delta < 0:
        return tokens.ACCENT
    if delta > 0:
        return tokens.DELTA_INCREASE
    return tokens.TEXT_MUTED


def _status_color(status: str) -> str:
    """진척 비교 상태 글자색 — 화면 카드 배지와 같은 갈래."""
    if status in (PROGRESS_IMPROVED, PROGRESS_RESOLVED):
        return tokens.ACCENT
    if status in (PROGRESS_WORSENED, PROGRESS_NEW):
        return tokens.DELTA_INCREASE
    if status == PROGRESS_REBASED:
        return tokens.TEXT
    return tokens.TEXT_MUTED


def _plain(value: object) -> str | int | float | None:
    """표 칸 값 → 엑셀 칸 값. 빈 값(None · NaN · NA · NaT · `np.datetime64('NaT')`)은 빈 칸, 숫자는
    숫자, 그 밖은 글자."""
    if value is None or _blank(value):
        return None
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value)
    return text or None


def _blank(value: object) -> bool:
    try:
        return bool(pd.isna(value))  # type: ignore[call-overload]
    except (TypeError, ValueError):
        return False


def _whole(value: object) -> int | None:
    plain = _plain(value)
    if plain is None or isinstance(plain, str):
        return None
    return round(plain)


def _iso(value: object) -> str | None:
    """날짜 칸 — `YYYY-MM-DD`. 빈 값은 빈 칸이고 Timestamp · `np.datetime64` 는 날짜로 적는다(빈
    값을 먼저 걷는다 — NaT 는 datetime 의 자식이라 꼴을 적으면 멈춘다)."""
    plain = _plain(value)
    if plain is None:
        return None
    if isinstance(value, np.datetime64):
        value = pd.Timestamp(value)
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return f"{value:%Y-%m-%d}"
    return str(plain)


def _text(value: object) -> str | None:
    plain = _plain(value)
    return None if plain is None else str(plain)


def _hex(color: str) -> str:
    """토큰 색 → 불투명 `#RRGGBB`(반투명이면 흰 면 위에 섞는다)."""
    solid = _solid(color, tokens.SURFACE)
    if solid is None:
        raise ValueError(f"엑셀 색으로 옮길 수 없습니다: {color!r}")
    return solid


@functools.lru_cache(maxsize=64)
def _solid(color: str, surface: str) -> str | None:
    return tokens.opaque_over(color, surface)
