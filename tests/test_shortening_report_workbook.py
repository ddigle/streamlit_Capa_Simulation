# Purpose: 「진척 보고」 엑셀의 시트 · 남긴 값 · 손으로 적은 주 · 빈 주 · 머리 · 꺾은선 차트를 본다.

"""필요 단축 일정 「진척 보고」 엑셀(`components/shortening_report_workbook.py`).

기록 · 스냅숏 · 진척 비교 행은 손으로 만든 합성 값(공정 `PRC-xx` · 호기 `EQ-xx` · DEMO)이고 날짜는
손으로 셀 수 있게 잡았다 — 단축일수 = 확보 시점(기존 Qual) − 필요 시점(목표 Qual).
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import replace
from datetime import date, datetime

import numpy as np
import pandas as pd
from xlsx_read import read_charts

from capa_simulation.components.shortening_report_workbook import (
    CHART_BELOW_MAX_WEEKS,
    CUMULATIVE_COLUMNS,
    CUMULATIVE_SHEET,
    DAYS_COLUMN,
    DAYS_FORMAT,
    DELAYED_SHEET,
    DELAYED_TABLE_COLUMNS,
    GOAL_COLUMN,
    HAND_WRITTEN,
    NO_COMPARISON_HAND,
    PROGRESS_SHEET,
    PROGRESS_TABLE_COLUMNS,
    REPORT_TITLE,
    SNAPSHOT_UNREAD_MARK,
    WEEK_COLUMN,
    WEEK_SHEET,
    ProgressPart,
    ReportRequest,
    cumulative_sheet,
    report_file_name,
    report_sheets,
    shortening_report_workbook,
)
from capa_simulation.design import tokens
from capa_simulation.io.xlsx_small import Sheet, column_letter
from capa_simulation.services.required_shortening import KIND_NEW, KIND_SHORTENED
from capa_simulation.services.shortening_baseline import ShorteningBaselineSummary
from capa_simulation.services.shortening_progress import (
    NAME_TAKEN_COLUMN,
    compare_progress,
    summarize_progress,
)
from capa_simulation.services.shortening_progress_log import (
    ProgressEntry,
    ProgressGoal,
    ProgressGoalState,
    ProgressLog,
    ProgressWeek,
)
from capa_simulation.services.shortening_progress_reasons import (
    RENAMED_NOTE,
    SNAPSHOT_UNIT_COLUMNS,
    TAG_NEW,
    TAG_QUAL_EARLIER,
    TAG_RESOLVED,
    ProgressSnapshot,
    ProgressSnapshotDraft,
    snapshot_draft,
)
from capa_simulation.services.shortening_watch import DELAYED_COLUMNS

W44, W45, W46, W47 = (ProgressWeek(2026, week) for week in (44, 45, 46, 47))
TODAY = date(2026, 11, 18)
"""W47 수요일 — 받은 날 · 이번 주."""
NEED = date(2027, 3, 1)
LABELS = {"PRC-01": "DEMO 표시 01"}


def _real(process: str, unit: str, need: date, secure: date | None) -> dict[str, object]:
    return {
        "공정": process,
        "호기": unit,
        "구분": KIND_SHORTENED,
        "기존 Qual": secure,
        "목표 Qual": need,
        "단축일수": None if secure is None else (secure - need).days,
        "모듈 수": 1,
    }


def _draft(
    rows: list[dict[str, object]], *, level: int = 110, basis: str = "설비 마스터"
) -> ProgressSnapshotDraft:
    frame = pd.DataFrame(rows, columns=list(SNAPSHOT_UNIT_COLUMNS))
    return snapshot_draft(
        frame,
        ("PRC-01", "PRC-02"),
        level_percent=level,
        basis=basis,
        selected=False,
        today=date(2026, 11, 2),
        months=(202701, 202706),
    )


# W44 넣기: EQ-01 30일 · EQ-03 10일 = 40일. W45 넣기: EQ-01 20일(Qual 당김) · EQ-02 15일(신규 필요)
# = 35일(EQ-03 해소). W46 · W47 은 손으로 적음.
PAST = _draft(
    [
        _real("PRC-01", "EQ-01", NEED, date(2027, 3, 31)),
        _real("PRC-02", "EQ-03", NEED, date(2027, 3, 11)),
    ]
)
CURRENT = _draft(
    [
        _real("PRC-01", "EQ-01", NEED, date(2027, 3, 21)),
        _real("PRC-01", "EQ-02", NEED, date(2027, 3, 16)),
    ]
)


GOAL = ProgressGoal(20, ProgressWeek(2026, 52))


def _log(*, goal: ProgressGoal | None = GOAL) -> ProgressLog:
    return ProgressLog(
        entries=(
            ProgressEntry(W44, PAST.days, recorded_by="DEMO"),
            ProgressEntry(W45, CURRENT.days),
            ProgressEntry(W47, 33),
        ),
        goal=ProgressGoalState(goal=goal, version=1 if goal is not None else 0),
    )


SNAPSHOTS = {W44: ProgressSnapshot(W44, PAST), W45: ProgressSnapshot(W45, CURRENT)}


def _request(**changes: object) -> ReportRequest:
    request = ReportRequest(
        today=TODAY,
        log=_log(),
        snapshots=SNAPSHOTS,
        label=lambda process: LABELS.get(process, process),
    )
    return replace(request, **changes)  # type: ignore[arg-type]


def _progress_part() -> ProgressPart:
    past = pd.DataFrame(
        [
            _real("PRC-01", "EQ-01", NEED, date(2027, 3, 31)),
            _real("PRC-01", "EQ-05", date(2026, 11, 1), date(2026, 12, 1)),
        ],
        columns=list(SNAPSHOT_UNIT_COLUMNS),
    )
    current = pd.DataFrame(
        [
            _real("PRC-01", "EQ-01", NEED, date(2027, 3, 21)),
            {**_real("PRC-01", "추가1", NEED, None), "구분": KIND_NEW},
        ],
        columns=list(SNAPSHOT_UNIT_COLUMNS),
    )
    rows = compare_progress(past, current, current_processes=("PRC-01",), today=TODAY)
    delayed = pd.DataFrame(
        [
            {
                "공정": "PRC-01",
                "호기": "EQ-05",
                "기준선 목표 Qual": date(2026, 11, 1),
                "지난 일수": 17,
                "Qual일정": date(2026, 12, 1),
                "Qual실적": None,
                "Qual상태": "진행",
                "담당자": "DEMO 담당",
            }
        ],
        columns=list(DELAYED_COLUMNS),
    )
    return ProgressPart(
        baseline=ShorteningBaselineSummary(
            baseline_id="demo",
            name="DEMO 기준선",
            saved_at=datetime(2026, 11, 2, 9, 0),
            plan_today=date(2026, 11, 2),
            start_month=202701,
            end_month=202706,
        ),
        rows=rows,
        processes=("PRC-01",),
        summary=summarize_progress(rows, ("PRC-01",)),
        delayed=delayed,
        managers={"EQ-01": "DEMO 담당"},
        heading=(("목표 확보율", "110%"), ("조건 표지", "설비 합성 샘플")),
    )


def _values(sheet: Sheet) -> list[list[object]]:
    return [[None if cell is None else cell.value for cell in line] for line in sheet.rows]


def _heading(sheet: Sheet) -> dict[str, object]:
    """제목 다음 (이름, 값) 머리 줄 — 첫 빈 줄까지."""
    found: dict[str, object] = {}
    for line in _values(sheet)[1:]:
        if not line:
            break
        found[str(line[0])] = line[1]
    return found


def _table(sheet: Sheet, first: str) -> list[list[object]]:
    """`first` 칸으로 시작하는 표 머리 줄부터 다음 빈 줄까지."""
    values = _values(sheet)
    start = next(index for index, line in enumerate(values) if line and line[0] == first)
    rows = []
    for line in values[start:]:
        if not line:
            break
        rows.append(line)
    return rows


def test_the_sheets_follow_the_baseline_choice() -> None:
    """기준선을 고르지 않으면 누적 진척 · 지난 주 대비 둘, 고르면 진척 비교 · 이행 지연까지 넷."""
    assert [sheet.name for sheet in report_sheets(_request())] == [CUMULATIVE_SHEET, WEEK_SHEET]
    with_baseline = report_sheets(_request(progress=_progress_part()))
    assert [sheet.name for sheet in with_baseline] == [
        CUMULATIVE_SHEET,
        WEEK_SHEET,
        PROGRESS_SHEET,
        DELAYED_SHEET,
    ]
    for sheet in with_baseline:
        assert _values(sheet)[0] == [f"{REPORT_TITLE} · {sheet.name}"]


def test_the_stored_sheets_do_not_move_with_the_live_comparison() -> None:
    """누적 진척 · 지난 주 대비는 남긴 값만 읽는다 — 진척 비교(받은 날의 계획)를 바꿔도 칸이
    같다."""
    plain = report_sheets(_request())
    other = replace(_progress_part(), rows=_progress_part().rows.iloc[:0])
    compared = report_sheets(_request(progress=other))
    for before, after in zip(plain, compared[:2], strict=True):
        assert _values(before) == _values(after)


def test_the_cumulative_table_is_every_week_with_stored_values_and_blank_gaps() -> None:
    """첫 기록 주부터 이번 주까지 모든 주가 한 줄 — 숫자는 남긴 기록 값, 기록 없는 주는 빈 칸(0
    아님), 최종 목표는 모든 줄에 같은 값, 이번 주 줄은 굵다. 넣기 주는 그 화면 조건을, 손으로 적은
    주는 「손으로 적음」 만 적는다."""
    sheet, table = cumulative_sheet(_request())
    rows = _table(sheet, "주차")
    assert rows[0] == list(CUMULATIVE_COLUMNS)
    body = {line[0]: line for line in rows[1:]}
    assert list(body) == ["26-W44", "26-W45", "26-W46", "26-W47"]
    assert body["26-W44"][:8] == ["26-W44", "2026-10-26", 40, None, 20, 20, "넣기", 40]
    assert body["26-W44"][8:] == [1.1, "설비 마스터", "전체 2개", "27.01–27.06", "DEMO"]
    assert body["26-W45"][2:6] == [35, -5, 20, 15]
    # 빈 주 — 주차 · 주 시작 · 목표만.
    assert body["26-W46"] == ["26-W46", "2026-11-09", None, None, 20, *([None] * 8)]
    assert body["26-W47"][2:8] == [33, -2, 20, 13, HAND_WRITTEN, None]
    assert body["26-W47"][8:12] == [None] * 4
    # 남은 일수는 일수 꼴(부호 없음) — 화면 「남은 n일」 과 같다.
    left = sheet.rows[table.first_row][5]
    assert left is not None and left.value == 20 and left.style.number_format == DAYS_FORMAT
    bold = [cell.style.bold for cell in sheet.rows[table.last_row] if cell is not None]
    assert all(bold)
    assert not any(cell.style.bold for cell in sheet.rows[table.first_row] if cell is not None)
    head = _heading(sheet)
    assert (
        head["바탕"]
        == "그 주 「이번 주 값 넣기」 · 손으로 남긴 기록 값 — 받는 날과 상관없이 같습니다"
    )
    assert head["받은 날"] == "2026-11-18 (26-W47)"
    assert head["지금 일수"] == "33일 (26-W47) · 지난 기록 대비 −2일"
    assert head["최종 목표"] == "20일 (26-W52) · 남은 13일"


def test_weeks_at_or_below_the_goal_have_nothing_left() -> None:
    """목표에 닿거나 넘은 주의 남은 일수는 0 이다 — 음수를 적지 않는다(머리 「목표 도달」 과 같은
    뜻). 빈 주는 그대로 빈 칸이다."""
    log = replace(
        _log(), goal=ProgressGoalState(goal=ProgressGoal(35, ProgressWeek(2026, 52)), version=1)
    )
    sheet, _ = cumulative_sheet(_request(log=log))
    left = {line[0]: line[5] for line in _table(sheet, "주차")[1:]}
    assert left == {"26-W44": 5, "26-W45": 0, "26-W46": None, "26-W47": 0}
    assert _heading(sheet)["최종 목표"] == "35일 (26-W52) · 목표 도달"


def test_the_chart_ranges_point_at_the_week_days_and_goal_columns() -> None:
    """차트 범위 — 주차 · 단축 필요일수 · 최종 목표 세 열. 표가 한 분기까지면 차트는 표 아래 한
    줄 띄운 B 열부터(굳힌 A 열 · 머리 줄을 걸치지 않는다)."""
    sheet, table = cumulative_sheet(_request())
    values = _values(sheet)
    weeks = [values[row][column] for row, column in table.categories.cells()]
    assert weeks == ["26-W44", "26-W45", "26-W46", "26-W47"]
    assert [values[row][column] for row, column in table.days.cells()] == [40, 35, None, 33]
    assert [values[row][column] for row, column in table.goal.cells()] == [20] * 4
    assert (WEEK_COLUMN, DAYS_COLUMN, GOAL_COLUMN) == (0, 2, 4)
    (top, left), (bottom, right) = table.chart_anchor
    assert (top, left) == (table.last_row + 2, 1)
    assert len(sheet.rows) == table.last_row + 1  # 표 아래는 빈 자리다.
    assert bottom > top and right > left
    assert sheet.freeze == (table.header_row + 1, 1)


def _long_log(weeks: int, *, step: int = 1) -> ProgressLog:
    """W01 부터 `weeks` 주 — `step` 주마다 기록(2 면 가운데 주는 빈 칸)."""
    first = ProgressWeek(2026, 1)
    return ProgressLog(
        entries=tuple(
            ProgressEntry(first.shifted(offset), 100 - offset) for offset in range(0, weeks, step)
        ),
        goal=ProgressGoalState(goal=GOAL, version=1),
    )


def _long_request(weeks: int, *, step: int = 1) -> ReportRequest:
    """`_long_log` 를 마지막 주에 받은 통."""
    today = ProgressWeek(2026, weeks).monday
    return _request(log=_long_log(weeks, step=step), today=today, snapshots={})


def test_a_long_table_puts_the_chart_at_its_top_right() -> None:
    """표가 한 분기(13주)보다 길면 표 아래 차트가 첫 화면 밖이라 표 오른쪽 한 열 띄운 곳의 맨
    위(굳힌 머리 줄 아래 첫 줄)다. 13주는 아직 표 아래다. 쓴 통의 닻 · 참조도 그 자리 · 그 표다."""
    fits_sheet, fits = cumulative_sheet(_long_request(CHART_BELOW_MAX_WEEKS))
    assert fits.weeks == CHART_BELOW_MAX_WEEKS
    assert fits.chart_anchor[0] == (fits.last_row + 2, 1)
    (fits_chart,) = fits_sheet.charts
    assert fits_chart.top_left == (fits.last_row + 2, 1)
    request = _long_request(CHART_BELOW_MAX_WEEKS + 1)
    _, table = cumulative_sheet(request)
    assert table.weeks == CHART_BELOW_MAX_WEEKS + 1
    (top, left), (bottom, right) = table.chart_anchor
    assert (top, left) == (table.first_row, len(CUMULATIVE_COLUMNS) + 1)
    assert bottom > top and right > left
    (chart,) = read_charts(shortening_report_workbook(request))[CUMULATIVE_SHEET]
    assert chart.anchor == ((top, left), (bottom + 1, right + 1))
    first, last = table.first_row + 1, table.last_row + 1
    days, goal = chart.series
    assert days.values_ref == f"'{CUMULATIVE_SHEET}'!$C${first}:$C${last}"
    assert goal.values_ref == f"'{CUMULATIVE_SHEET}'!$E${first}:$E${last}"
    assert days.values == [100 - offset for offset in range(CHART_BELOW_MAX_WEEKS + 1)]


def test_the_cumulative_sheet_carries_a_line_chart_with_a_dashed_goal() -> None:
    """「누적 진척」 꺾은선 — 계열은 표 머리 칸 이름의 단축 필요일수(빈 주는 캐시 점이 빠져 선이
    끊긴다 — 글자 · 0 을 넣지 않는다)와 최종 목표 점선, 항목은 주차 열. 색은 「주차별」 그림과 같은
    밝은 테마 토큰(기록 선 ACCENT · 목표선 TEXT). 차트는 이 시트에만 있다."""
    data = shortening_report_workbook(_request(progress=_progress_part()))
    charts = read_charts(data)
    assert [name for name, found in charts.items() if found] == [CUMULATIVE_SHEET]
    (chart,) = charts[CUMULATIVE_SHEET]
    assert [(shape, grouping) for shape, grouping, _ in chart.groups] == [("line", "standard")]
    _, table = cumulative_sheet(_request())
    header, first, last = table.header_row + 1, table.first_row + 1, table.last_row + 1

    def ref(column: int) -> str:
        letter = column_letter(column)
        return f"'{CUMULATIVE_SHEET}'!${letter}${first}:${letter}${last}"

    days, goal = chart.series
    assert (days.name, days.name_ref) == ("단축 필요일수", f"'{CUMULATIVE_SHEET}'!$C${header}")
    assert (goal.name, goal.name_ref) == ("최종 목표", f"'{CUMULATIVE_SHEET}'!$E${header}")
    for series in (days, goal):
        assert series.categories_ref == ref(WEEK_COLUMN)
        assert series.categories == ["26-W44", "26-W45", "26-W46", "26-W47"]
        assert not series.categories_numeric
    assert days.values_ref == ref(DAYS_COLUMN) and goal.values_ref == ref(GOAL_COLUMN)
    # 빈 주(W46)는 점이 빠진다 — 점 수는 늘 범위 칸 수다.
    assert days.values == [40, 35, None, 33] and days.value_count == 4
    assert goal.values == [20, 20, 20, 20]
    assert [days.dashed, goal.dashed] == [False, True]
    # 기록 선은 기록이 있는 주마다 점 표지(선 색), 목표선은 표지 없음.
    assert [days.marker, goal.marker] == ["circle", "none"]
    assert days.marker_color == days.color
    assert [days.color, goal.color] == [
        str(tokens.palette_value("light", name)).lstrip("#").upper() for name in ("ACCENT", "TEXT")
    ]
    assert chart.value_format == (DAYS_FORMAT, "0") and chart.y_title == "일"
    assert chart.legend == "b" and chart.title is None
    (top, left), (bottom, right) = table.chart_anchor
    assert chart.anchor == ((top, left), (bottom + 1, right + 1))


def test_a_lone_record_is_a_marked_point_on_the_chart() -> None:
    """기록 선은 기록이 있는 주마다 점 표지라 앞뒤 주가 빈 기록(외톨이)도 그림에 점 하나로 보인다 —
    기록이 하나라도 있으면 차트가 선다(하나 · 떨어진 기록뿐인 격주도). 기록이 없으면 차트가 없다(빈
    차트를 싣지 않는다)."""
    assert cumulative_sheet(_request(log=ProgressLog(), snapshots={}))[0].charts == ()
    one = ProgressLog(entries=(ProgressEntry(W47, 33),))
    (chart,) = cumulative_sheet(_request(log=one, snapshots={}))[0].charts
    assert len(chart.series) == 1 and chart.series[0].markers
    apart = ProgressLog(entries=(ProgressEntry(W45, 35), ProgressEntry(W47, 33)))
    request = _request(log=apart, snapshots={})
    assert len(cumulative_sheet(request)[0].charts) == 1
    (written,) = read_charts(shortening_report_workbook(request))[CUMULATIVE_SHEET]
    (days,) = written.series
    assert days.values == [35, None, 33] and days.marker == "circle"
    (spread,) = cumulative_sheet(_long_request(8, step=2))[0].charts
    assert spread.series[0].markers


def test_without_a_goal_the_chart_is_the_record_line_only() -> None:
    """최종 목표가 없으면 목표선 계열 없이 기록 선 하나다."""
    sheet, _ = cumulative_sheet(_request(log=_log(goal=None)))
    (chart,) = sheet.charts
    assert [item.values for item in chart.series] == [cumulative_sheet(_request())[1].days]


def test_unread_snapshots_mark_the_two_stored_sheets() -> None:
    """넣기 스냅숏을 못 읽어 기록만으로 지은 통은 누적 진척 · 지난 주 대비 머리에 「조건 표지」 —
    지난 주 대비는 견준 주 줄 뒤 · 손으로 적은 주 줄 앞이다. 진척 비교 · 이행 지연 머리는 화면 조건
    그대로다. 읽은 통에는 표지가 없다."""
    request = _request(snapshots={}, snapshots_unread=True, progress=_progress_part())
    cumulative, week, progress, delayed = report_sheets(request)
    assert _heading(cumulative)["조건 표지"] == SNAPSHOT_UNREAD_MARK
    head = list(_heading(week).items())
    assert head[2:] == [
        ("견준 주", "넣기로 남긴 주가 둘이 안 돼 견주지 않습니다"),
        ("조건 표지", SNAPSHOT_UNREAD_MARK),
        ("26-W44", NO_COMPARISON_HAND),
        ("26-W45", NO_COMPARISON_HAND),
        ("26-W47", NO_COMPARISON_HAND),
    ]
    for sheet in (progress, delayed):
        assert _heading(sheet)["조건 표지"] == "설비 합성 샘플"
    for sheet in report_sheets(_request())[:2]:
        assert "조건 표지" not in _heading(sheet)


def test_without_records_the_cumulative_sheet_is_this_week_only() -> None:
    sheet, table = cumulative_sheet(_request(log=ProgressLog(), snapshots={}))
    assert table.first_row == table.last_row
    head = _heading(sheet)
    assert head["지금 일수"] == "기록 없음" and head["최종 목표"] == "미지정"
    assert _table(sheet, "주차")[1] == ["26-W47", "2026-11-16", *([None] * 11)]


def test_the_week_sheet_pairs_the_two_nearest_snapshot_weeks_and_marks_hand_written_ones() -> None:
    """스냅숏이 있는 가장 가까운 두 기록 주(W44 · W45)를 견주고, 그 뒤 손으로 적은 주(W47)는
    「비교 없음(손으로 적음)」 한 줄이다. 까닭 항목 합 = 기록 차이, 호기 줄은 Qual 당김 · 신규 필요
    · 해소."""
    (_, sheet) = report_sheets(_request())
    head = _heading(sheet)
    assert str(head["바탕"]).startswith("「이번 주 값 넣기」 로 남긴 화면 호기 표(스냅숏)끼리 견줌")
    assert head["견준 주"] == "26-W44 → 26-W45"
    assert head["기록 차이"] == "−5일"
    assert str(head["26-W44"]).startswith(
        "기록 40일 · 넣기 화면 합계 40일 · 목표 110% · 설비 마스터"
    )
    assert head["26-W47"] == NO_COMPARISON_HAND
    assert "26-W46" not in head  # 기록이 없는 주는 줄이 없다.
    reasons = _table(sheet, "까닭")
    assert reasons[-1][0] == "합" and reasons[-1][3] == -5
    assert sum(int(str(line[3])) for line in reasons[1:-1]) == -5
    units = _table(sheet, "공정")
    assert units[0][:3] == ["공정", "호기", "변화"]
    assert units[0][3] == "26-W44 필요 시점"
    # 이동 두 칸은 진척 비교 · 진척 비교 CSV 와 같은 필요 → 확보 차례다.
    assert units[0][10:12] == ["필요 시점 이동(일)", "확보 시점 이동(일)"]
    changes = {line[1]: (line[0], line[2], line[9]) for line in units[1:]}
    assert changes == {
        "EQ-01": ("DEMO 표시 01", TAG_QUAL_EARLIER, -10),
        "EQ-02": ("DEMO 표시 01", TAG_NEW, 15),
        "EQ-03": ("PRC-02", TAG_RESOLVED, -10),
    }


def test_the_week_sheet_without_two_snapshot_weeks_compares_nothing() -> None:
    snapshots = {W45: ProgressSnapshot(W45, CURRENT)}
    (_, sheet) = report_sheets(_request(snapshots=snapshots))
    head = _heading(sheet)
    assert head["견준 주"] == "넣기로 남긴 주가 둘이 안 돼 견주지 않습니다"
    assert head["26-W47"] == NO_COMPARISON_HAND
    assert "26-W44" not in head  # 하나 남은 스냅숏 주 앞의 손 기록은 견줄 거리가 아니다.
    assert not [line for line in _values(sheet) if line and line[0] == "까닭"]


def _records(draft: ProgressSnapshotDraft) -> list[dict[str, object]]:
    return [
        {str(key): value for key, value in row.items()} for row in draft.units.to_dict("records")
    ]


def test_a_basis_change_does_not_split_units() -> None:
    """현재 일정 기준이 다르면 호기별로 가르지 않는다 — 「기준 바뀜」 한 항목과 무엇이 바뀌었는지
    적은 한 줄."""
    other = _draft(_records(CURRENT), basis="Static")
    snapshots = {W44: ProgressSnapshot(W44, PAST), W45: ProgressSnapshot(W45, other)}
    (_, sheet) = report_sheets(_request(snapshots=snapshots))
    reasons = _table(sheet, "까닭")
    assert reasons[1][0] == "기준 바뀜"
    text = [str(line[0]) for line in _values(sheet) if line]
    assert (
        "현재 일정 기준 · 목표가 달라 호기별로 가르지 않습니다(현재 일정 기준 설비 마스터 → Static)"
        in text
    )
    assert "단축일수가 바뀐 당긴 호기가 없습니다" not in text


def test_a_basis_change_with_an_equal_total_still_says_units_were_not_split() -> None:
    """기준이 바뀌었는데 두 스냅숏 합이 같으면(호기 +5 · −5) 「기준 바뀜」 항목이 없다 — 그래도
    호기를 가르지 않았다고 적는다(「바뀐 호기가 없다」 가 아니다)."""
    rows = _records(PAST)
    moved = [
        {**rows[0], "단축일수": int(str(rows[0]["단축일수"])) + 5},
        {**rows[1], "단축일수": int(str(rows[1]["단축일수"])) - 5},
    ]
    other = _draft(moved, basis="Static")
    log = ProgressLog(entries=(ProgressEntry(W44, PAST.days), ProgressEntry(W45, other.days)))
    snapshots = {W44: ProgressSnapshot(W44, PAST), W45: ProgressSnapshot(W45, other)}
    (_, sheet) = report_sheets(_request(log=log, snapshots=snapshots))
    text = [str(line[0]) for line in _values(sheet) if line]
    assert "까닭 항목이 없습니다(기록 차이 0일)" in text
    assert (
        "현재 일정 기준 · 목표가 달라 호기별로 가르지 않습니다(현재 일정 기준 설비 마스터 → Static)"
        in text
    )
    assert "단축일수가 바뀐 당긴 호기가 없습니다" not in text


def test_a_process_with_resolved_and_new_units_is_flagged_as_a_possible_rename() -> None:
    """한 공정에 「해소」 와 「신규 필요」 가 함께면 머리 「이름 바꿈 의심」 — 「주차별」 풍선과
    같은 글(표시명 — 호기 이름이 바뀌었을 수 있습니다)이다. 항목 · 호기 줄은 그대로 싣는다."""
    renamed = _draft(
        [
            _real("PRC-01", "EQ-01-NEW", NEED, date(2027, 3, 31)),
            _real("PRC-02", "EQ-03", NEED, date(2027, 3, 11)),
        ]
    )
    log = ProgressLog(entries=(ProgressEntry(W44, PAST.days), ProgressEntry(W45, renamed.days)))
    snapshots = {W44: ProgressSnapshot(W44, PAST), W45: ProgressSnapshot(W45, renamed)}
    (_, sheet) = report_sheets(_request(log=log, snapshots=snapshots))
    assert _heading(sheet)["이름 바꿈 의심"] == f"DEMO 표시 01 — {RENAMED_NOTE}"
    tags = {line[1]: line[2] for line in _table(sheet, "공정")[1:]}
    assert tags == {"EQ-01": TAG_RESOLVED, "EQ-01-NEW": TAG_NEW}
    plain = report_sheets(_request())[1]
    assert "이름 바꿈 의심" not in _heading(plain)


def test_a_unit_renamed_between_the_two_weeks_is_one_line_in_both_tables() -> None:
    """두 주의 이름 대장이 같은 호기 키를 보이면(앱 안에서 바꾼 이름) 까닭 표와 호기 표가 같은
    지도로 한 줄이다 — 지금 이름 · 「Qual 당김」 −10일, 이름 바꿈 의심 줄이 없다."""
    renamed = _draft(
        [
            _real("PRC-01", "EQ-31", NEED, date(2027, 3, 21)),
            _real("PRC-02", "EQ-03", NEED, date(2027, 3, 11)),
        ]
    )
    log = ProgressLog(entries=(ProgressEntry(W44, PAST.days), ProgressEntry(W45, renamed.days)))
    snapshots = {
        W44: ProgressSnapshot(W44, PAST, ledger=(("EQ-01", "", "k1"), ("EQ-03", "", "k3"))),
        W45: ProgressSnapshot(W45, renamed, ledger=(("EQ-31", "", "k1"), ("EQ-03", "", "k3"))),
    }
    (_, sheet) = report_sheets(_request(log=log, snapshots=snapshots))
    assert "이름 바꿈 의심" not in _heading(sheet)
    (line,) = _table(sheet, "공정")[1:]
    assert line[:3] == ["DEMO 표시 01", "EQ-31", TAG_QUAL_EARLIER]
    (reason, _total) = _table(sheet, "까닭")[1:]
    assert reason[:4] == [TAG_QUAL_EARLIER, "DEMO 표시 01", 1, -10]


def test_reasons_that_do_not_add_up_to_the_record_change_are_one_line() -> None:
    """항목 합이 두 기록의 차이와 맞지 않으면(넣기 화면 합계가 호기 표 합과 다름 — 손 고침 −3일이
    더해져 −8일) 항목을 싣지 않고 한 줄로 알린다(설계 규칙 UI-DAT-07)."""
    off = replace(CURRENT, days=CURRENT.days + 3)
    snapshots = {W44: ProgressSnapshot(W44, PAST), W45: ProgressSnapshot(W45, off)}
    (_, sheet) = report_sheets(_request(snapshots=snapshots))
    text = [str(line[0]) for line in _values(sheet) if line]
    assert "항목 합 −8일 ≠ 기록 차이 −5일 — 까닭을 싣지 않습니다" in text
    assert not [line for line in _values(sheet) if line and line[0] == "까닭"]


def test_the_progress_sheets_carry_the_received_day_and_conditions() -> None:
    """진척 비교 · 이행 지연은 받은 날의 계획과 견준 값 — 머리에 받은 날과 화면 조건 · 조건 표지를
    적고, 이행 지연의 조치 상태 · 메모는 빈 칸이다. 공정은 표시명이다."""
    sheets = report_sheets(_request(progress=_progress_part()))
    progress, delayed = sheets[2], sheets[3]
    for sheet in (progress, delayed):
        head = _heading(sheet)
        assert head["받은 날"] == "2026-11-18 (26-W47)"
        assert head["조건 표지"] == "설비 합성 샘플"
        assert head["목표 확보율"] == "110%"
    assert _heading(progress)["바탕"] == "기준선과 받은 날의 계획을 견줌 — 받는 날마다 달라집니다"
    values = _values(progress)
    summary = {str(line[0]): line[1] for line in values if len(line) == 2}
    assert summary["단축 필요일수 합계 · 과거"] == 30
    assert summary["단축 필요일수 합계 · 현재"] == 20
    assert summary["단축 필요일수 증감"] == -10
    table = _table(progress, "공정")
    assert table[0] == list(PROGRESS_TABLE_COLUMNS)
    lines = {line[1]: dict(zip(PROGRESS_TABLE_COLUMNS, line, strict=True)) for line in table[1:]}
    assert list(lines) == ["EQ-05", "EQ-01", "추가1"]
    first = lines["EQ-01"]
    assert first["공정"] == "DEMO 표시 01" and first["상태"] == "개선"
    assert first["단축일수 증감"] == -10 and first["담당자"] == "DEMO 담당"
    assert first["과거 필요 시점"] == "2027-03-01"
    assert lines["EQ-05"]["상태"] == "필요 시점 지남" and lines["추가1"]["구분"] == KIND_NEW
    assert lines["추가1"]["현재 단축일수"] is None
    # 끝 칸은 이름이 바뀐 호기만 채운다.
    assert PROGRESS_TABLE_COLUMNS[-1] == "기준선 호기"
    assert {line["기준선 호기"] for line in lines.values()} == {None}
    part = _progress_part()
    linked = part.rows.copy()
    linked.loc[linked["호기"].eq("EQ-01"), "기준선 호기"] = "EQ-00"
    (again,) = [
        sheet
        for sheet in report_sheets(_request(progress=replace(part, rows=linked)))
        if sheet.name == PROGRESS_SHEET
    ]
    assert {line[1]: line[-1] for line in _table(again, "공정")[1:]} == {
        "EQ-05": None,
        "EQ-01": "EQ-00",
        "추가1": None,
    }
    # 지운 호기의 이름을 지금 다른 호기가 쓰면 그 담당자를 적지 않는다.
    taken = part.rows.copy()
    taken.loc[taken["호기"].eq("EQ-01"), NAME_TAKEN_COLUMN] = True
    (gone,) = [
        sheet
        for sheet in report_sheets(_request(progress=replace(part, rows=taken)))
        if sheet.name == PROGRESS_SHEET
    ]
    assert {line[PROGRESS_TABLE_COLUMNS.index("담당자")] for line in _table(gone, "공정")[1:]} == {
        None
    }
    rows = _table(delayed, "공정")
    assert rows[0] == list(DELAYED_TABLE_COLUMNS) == [*DELAYED_COLUMNS, "조치 상태", "메모"]
    line = dict(zip(DELAYED_TABLE_COLUMNS, rows[1], strict=True))
    assert line["호기"] == "EQ-05" and line["지난 일수"] == 17 and line["담당자"] == "DEMO 담당"
    assert line["조치 상태"] is None and line["메모"] is None
    assert line["Qual실적"] is None


def test_date_cells_take_timestamps_and_leave_missing_ones_blank() -> None:
    """이행 지연 표가 datetime64 열(Timestamp · NaT)이나 `np.datetime64` 칸으로 와도 날짜는
    `YYYY-MM-DD`, 빈 값은 빈 칸이다 — 글자 「NaT」 를 싣거나 통 짓기가 멈추지 않는다."""
    delayed = pd.DataFrame(
        {
            "공정": ["PRC-01", "PRC-01"],
            "호기": ["EQ-05", "EQ-06"],
            "기준선 목표 Qual": pd.to_datetime(["2026-11-01", "2026-11-03"]),
            "지난 일수": [17, 15],
            "Qual일정": pd.Series(
                [np.datetime64("2026-12-01"), np.datetime64("NaT")], dtype=object
            ),
            "Qual실적": pd.Series([pd.NaT, pd.NaT], dtype="datetime64[ns]"),
            "Qual상태": ["진행", None],
            "담당자": [None, "DEMO 담당"],
        },
        columns=list(DELAYED_COLUMNS),
    )
    part = replace(_progress_part(), delayed=delayed)
    rows = _table(report_sheets(_request(progress=part))[3], "공정")
    lines = [dict(zip(DELAYED_TABLE_COLUMNS, line, strict=True)) for line in rows[1:]]
    picked = [
        (
            line["기준선 목표 Qual"],
            line["Qual일정"],
            line["Qual실적"],
            line["Qual상태"],
            line["담당자"],
        )
        for line in lines
    ]
    assert picked == [
        ("2026-11-01", "2026-12-01", None, "진행", None),
        ("2026-11-03", None, None, None, "DEMO 담당"),
    ]


def test_an_empty_delay_list_is_one_line() -> None:
    part = replace(_progress_part(), delayed=pd.DataFrame(columns=list(DELAYED_COLUMNS)))
    delayed = report_sheets(_request(progress=part))[3]
    assert [str(line[0]) for line in _values(delayed) if line][-1] == (
        "기준선 목표 Qual 이 지난 당긴 호기는 모두 Qual 을 마쳤습니다"
    )


def test_the_file_name_is_the_received_week() -> None:
    assert report_file_name(W47) == "required_shortening_report_26-W47.xlsx"
    assert report_file_name(ProgressWeek(2027, 1)) == "required_shortening_report_27-W01.xlsx"


def test_the_workbook_opens_with_its_sheets_and_numeric_cells() -> None:
    """통은 xlsx 꼴 그대로 — 시트 이름 넷, 숫자 칸은 숫자 셀(기록 일수), 같은 입력은 같은 바이트,
    차트 파트는 첫 시트(누적 진척)의 드로잉 하나 · 차트 하나다."""
    request = _request(progress=_progress_part())
    data = shortening_report_workbook(request)
    assert data == shortening_report_workbook(request)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        workbook = archive.read("xl/workbook.xml").decode("utf-8")
        first = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
        names = archive.namelist()
        assert len([name for name in names if name.startswith("xl/worksheets/sheet")]) == 4
        assert sorted(name for name in names if "chart" in name or "drawing" in name) == [
            "xl/charts/chart1.xml",
            "xl/drawings/_rels/drawing1.xml.rels",
            "xl/drawings/drawing1.xml",
        ]
        assert [name for name in names if name.startswith("xl/worksheets/_rels/")] == [
            "xl/worksheets/_rels/sheet1.xml.rels"
        ]
    assert re.findall(r'<sheet name="([^"]+)"', workbook) == [
        CUMULATIVE_SHEET,
        WEEK_SHEET,
        PROGRESS_SHEET,
        DELAYED_SHEET,
    ]
    assert "<v>40</v>" in first and "<v>33</v>" in first


def test_the_condition_marks_name_the_sample_fleet_and_unsaved_equipment() -> None:
    """조건 표지(`required_shortening_panel.report_marks`) — 설비 합성 샘플 · 저장하지 않은
    설비 편집을 그 차례로, 둘 다 아니면 없음. 파일 이름 꼬리(`_unsaved`)는 기준 정보 · 생산 계획만
    본다."""
    from capa_simulation.components.required_shortening_panel import (
        SAMPLE_FLEET_MARK,
        UNSAVED_EQUIPMENT_MARK,
        report_marks,
    )

    assert report_marks(sample=False, unsaved_equipment=False) == ()
    assert report_marks(sample=True, unsaved_equipment=False) == (SAMPLE_FLEET_MARK,)
    assert report_marks(sample=True, unsaved_equipment=True) == (
        SAMPLE_FLEET_MARK,
        UNSAVED_EQUIPMENT_MARK,
    )
    assert SAMPLE_FLEET_MARK.startswith("설비 합성 샘플")
