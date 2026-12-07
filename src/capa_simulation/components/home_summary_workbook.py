# Purpose: HOME 본문 구획을 화면 자릿수 · 판정 색 그대로 시트마다 옮긴 요약 엑셀 통을 짓는다.

"""HOME 요약 엑셀 — 「Capa LOB 현황」 제목 줄 오른쪽 끝 단추 하나가 내려받는 통.

화면이 그리는 **같은 프레임**(`LobTables` · `PlanDetailTables` 와 확보율 · B/N 상세 표 — 페이지가
그림 묶음을 지을 때와 같은 함수로 짓는다)을 받아 구획마다 시트 한 장으로 편다. 그림에서 꺼내지
않는다.

- **시트** — `LOB 요약`(값 표 · 생산계획 LOB 을 B/N 공정 · 확보율 · B/N Capa 줄로 편 것 · B/N
  Top 5 · 제품별 비중 · 제품별 수량) · `계획 세부수량` · `주요공정` · `상세 BN` · GAP 이 실제로
  붙었을 때만 `시나리오 비교`(현재 · 비교 · 차이 열, 차이 큰 순 12 — 덤벨과 같은 줄
  `plan_comparison_rows`).
- **맨 위** — 첫 시트 첫 칸은 「Capa 요약」 글(있을 때만 — 감고 줄 높이는 Excel 상한 아래), 시트마다
  제목 · 조건 줄(부르는 쪽이 넘긴 (이름, 값)) · 주의 줄(해당할 때만) · 한 줄 띄움. 틀 고정은 왼쪽
  구분 열만이다 — 맨 위 묶음이 길어 줄을 고정하면 고정 틀이 창을 채운다.
- **값은 화면이 적은 글을 되읽은 숫자 셀**이다(`process_capa_workbook.screen_number` — 화면
  자릿수로 반올림한 값, 같은 글로 보이는 숫자 꼴). 칸 글은 그림과 같은 함수가 짓는다
  (`lob_table_texts` · `plan_detail_month_cells` · 풍선 글 `_format_rate_hover` ·
  `_format_equipment_count` · `_format_wafer_capa`, 풍선 꼴 상수 `CAPA_HOVER_SPEC` ·
  `TOP5_WAFER_HOVER_SPEC`). 풍선에만 있는 값(B/N 공정명 · 확보율 소수 첫째 · 가용 · 필요대수 · B/N
  Capa · Top 5 Wafer Capa(매) · 도넛 수량 · 「기타」 목록 · 상세 B/N Wafer Capa(천 매))은 풍선
  자릿수다. 실제 0 · 결측은 빈칸이고, 0 이 아닌데 반올림해 0 이 된 값은 화면 · 풍선 글 그대로
  (「0.00」 · 「0K」 · 「0.0대」) 적는다. 확보율 0% 는 판정 값이라 그대로 적는다.
- **서식** — 밝은 테마 토큰(`theme.pinned_mode`): 판정 칸은 그 달 실효 기준의 상태색
  (`_capacity_color`), 연간 Total 열 · 과거 구간 열은 화면 면색(`_month_surface`), 과거 구간 열
  머리 위 띠 「과거 구간」, 계획 세부수량 제품 묶음 줄무늬.
- **차트** — `LOB 요약` 표 아래 「차트 자료(달만)」 칸 묶음(연간 Total 을 뺀 달만 이어 붙인
  머리 · Density · B/N Capa · 제품별 수량 줄 — 칸은 표 칸 그대로)과 그 아래 겹치지 않는 차트 둘:
  막대+꺾은선(달마다 B/N Capa 막대 + Density 선, 같은 억Gb 세로축 하나)과 100% 누적 막대(제품별
  수량 — 계열 이름 = 제품, 「기타」 포함 · 합계 뺌). 연간 Total 이 낀 달 열은 이어지지 않아 차트는
  표가 아니라 자료 칸을 가리키고, 틀 고정 열 밖(첫 달 열)에 선다. 색은 토큰 — 막대
  `SERIES_EFFECTIVE` · 선 `LINE`(계열마다 한 색이라 판정 색은 표의 확보율 줄 몫 — 판정 색을
  다른 뜻에 쓰지 않음), 비중은 도넛 칸 색(`PRODUCT_SHARE_COLORS` · 「기타」
  `PRODUCT_SHARE_OTHER`).

순수 함수다 — Streamlit 을 import 하지 않고 세션 · 캐시를 읽지 않는다. 화면은 「요약 엑셀 만들기」
를 누른 회차에 지은 바이트를 조건 키로 세션에 기억한다(`sheet_download.remembered_bytes`).
"""

from __future__ import annotations

import math
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Any, Final, cast

import pandas as pd

from capa_simulation.components.home_figure_common import (
    _capacity_color,
    _format_equipment_count,
    _format_rate_hover,
    _format_wafer_capa,
    _month_surface,
    _past_surface,
)
from capa_simulation.components.home_key_process_figures import key_process_rows
from capa_simulation.components.home_lob_figures import (
    CAPA_HOVER_SPEC,
    TOP5_WAFER_HOVER_SPEC,
    TOP5_WAFER_HOVER_UNIT,
    _product_color,
    _share_amount,
    bottleneck_rate_deltas,
    lob_table_texts,
    product_share_legend,
)
from capa_simulation.components.home_plan_detail_figures import plan_detail_month_cells
from capa_simulation.components.plan_comparison_dumbbell import (
    COMPARISON_NAME,
    CURRENT_NAME,
    DEFAULT_TOP_N,
    DIFFERENCE_COLUMN,
    DIFFERENCE_TEXT_FORMAT,
    ROW_LABEL_COLUMN,
    TOTAL_HOVER_FORMAT,
)
from capa_simulation.components.process_capa_workbook import screen_number
from capa_simulation.components.process_labels import ProcessLabels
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
from capa_simulation.services.dashboard import DETAIL_DIMENSION_HEADERS
from capa_simulation.services.product_parts import part_merged_columns
from capa_simulation.services.product_share import ProductShareCell
from capa_simulation.services.securement_threshold import SecurementThresholds

__all__ = [
    "BOTTLENECK_SHEET",
    "COMPARISON_SHEET",
    "KEY_PROCESS_SHEET",
    "LOB_SHEET",
    "PLAN_DETAIL_SHEET",
    "SHEET_SCHEMA_VERSION",
    "HomeSummaryRequest",
    "LobTables",
    "PlanDetailTables",
    "home_summary_file_name",
    "home_summary_sheets",
    "home_summary_workbook",
]

# 시트 꼴 판 — 꼴을 바꾸면 올린다(세션에 기억한 통 키에 든다).
SHEET_SCHEMA_VERSION: Final = 5
LOB_SHEET: Final = "LOB 요약"
PLAN_DETAIL_SHEET: Final = "계획 세부수량"
KEY_PROCESS_SHEET: Final = "주요공정"
# Excel 시트 이름은 「/」 를 받지 않는다 — 시트 안 제목은 화면 그대로 「상세 B/N 공정」.
BOTTLENECK_SHEET: Final = "상세 BN"
COMPARISON_SHEET: Final = "시나리오 비교"
LOB_TITLE: Final = "Capa LOB 현황"
BOTTLENECK_TITLE: Final = "상세 B/N 공정"
COMPARISON_TITLE: Final = "시나리오 비교 · 차이 큰 분류"
# 「% 차이」 판 끝 칸 머리(개편 home-diff-view (나)).
PERCENT_DIFFERENCE_COLUMN: Final = "% 차이"
FILE_PREFIX: Final = "Home_Summary"
# 과거 구간 열 머리 위 띠 글.
PAST_BAND_TEXT: Final = "과거 구간"
# `LOB 요약` 줄 이름(값 표 · 생산계획 LOB 줄과 차트 자료 칸이 같다).
DENSITY_LABEL: Final = "Density (억Gb)"
CAPA_LABEL: Final = "B/N Capa (억Gb)"
# 차트 — 표 아래 자료 칸 묶음 제목, 막대+꺾은선 제목 · 세로축 단위(B/N Capa · Density 둘 다 억Gb),
# 차트 높이(줄 수)와 너비 하한(달 열 수 — 조회기간이 짧아도 이만큼은 넓다).
CHART_DATA_TITLE: Final = "차트 자료(달만)"
CAPA_CHART_TITLE: Final = "B/N Capa · Density"
CAPA_UNIT: Final = "억Gb"
CHART_ROWS: Final = 18
CHART_MIN_MONTHS: Final = 6
# 시나리오 비교 — 합계 칸 꼴(계획 세부수량 칸과 같은 「K」), 줄 아래 틀 글(덤벨 캡션과 같은 말)과
# 차이가 없을 때의 한 줄.
TOTAL_FORMAT: Final = '#,##0"K"'
COMPARISON_CAPTION: Final = "조회 기간 합계 · 차이 큰 순 최대 {top_n}개"
COMPARISON_SAME: Final = "두 시나리오의 계획 물량이 같습니다."
# 열 너비(엑셀 단위 ≈ 숫자 한 글자).
LABEL_WIDTH: Final = 24.0
DETAIL_WIDTH: Final = 18.0
MONTH_WIDTH: Final = 11.0
DIMENSION_WIDTH: Final = 22.0
COMPARISON_LABEL_WIDTH: Final = 40.0
# 글자 크기(pt) — 머리 값 줄 · 제목.
SMALL_SIZE: Final = 9.0
TITLE_SIZE: Final = 12.0
# 「Capa 요약」 칸 줄 높이(pt, 한 줄)와 상한(Excel 줄 높이 상한 409pt).
NOTE_LINE_HEIGHT: Final = 15.0
NOTE_MAX_HEIGHT: Final = 409.0
# 열 — 구분 · 세부 · 달(LOB · 주요공정 · 상세 B/N).
LABEL_COLUMN: Final = 0
DETAIL_COLUMN: Final = 1
FIRST_MONTH_COLUMN: Final = 2

Cells = list[XlsxCell | None]


@dataclass(frozen=True, eq=False)
class LobTables:
    """`Capa LOB 현황` 이 그리는 프레임 — 그림(`build_lob_summary_figures`)과 이 통이 같은 것을
    받는다."""

    lob_summary: pd.DataFrame
    bottleneck_capacity: pd.DataFrame
    monthly_top5: pd.DataFrame
    year_totals: Mapping[str, Mapping[str, float]]
    product_share_cells: Mapping[str, ProductShareCell]
    product_share_basis: str
    baseline_lob_summary: pd.DataFrame | None = None
    comparison_density: pd.DataFrame | None = None
    comparison_wafer: pd.DataFrame | None = None
    advance_shipment_notes: Sequence[tuple[str, str]] | None = None
    # 비교 증감을 「% 차이」 글로(개편 home-diff-view (나) — React 판 서버만 켬).
    comparison_percent: bool = False


@dataclass(frozen=True, eq=False)
class PlanDetailTables:
    """`계획 세부수량` 과 접힌 비교 덤벨이 그리는 프레임.

    `detail` 은 그림에 넘긴 세부수량(비교와 행을 맞추고 연간 Total 열을 더한 것),
    `comparison_detail` 은 행을 맞춘 비교 세부수량(GAP 이 붙지 않았으면 None), `comparison_rows` 는
    덤벨 줄
    (`plan_comparison_rows` — 차이가 없거나 GAP 이 붙지 않았으면 None)이다.
    """

    detail: pd.DataFrame
    dimensions: tuple[str, ...]
    comparison_detail: pd.DataFrame | None = None
    comparison_rows: pd.DataFrame | None = None
    # 한쪽 시나리오에만 있는 줄 표지(`home_plan_detail_figures.SIDE_*` — 개편 one-side-rows
    # (나), React 판 서버만 넘김). None 이면 지금 꼴 그대로다.
    row_sides: tuple[str | None, ...] | None = None
    # 「└ 비교 GAP」 줄 · 「시나리오 비교」 시트를 「% 차이」 글로(개편 home-diff-view (나)).
    percent: bool = False


@dataclass(frozen=True, eq=False)
class HomeSummaryRequest:
    """통 한 벌의 재료 — 화면 회차가 값으로 잡아 넘긴다(세션 · 캐시를 읽지 않는다).

    `heading` 은 시트마다 제목 아래 적는 조건 줄, `cautions` 는 그 아래 주의 줄(해당할 때만 넘긴다),
    `summary_note` 는 「Capa 요약」 글(빈 글이면 칸이 없다)이다. `comparison` 은 GAP 이 실제로
    붙었나
    — 참일 때만 `시나리오 비교` 시트가 선다.
    """

    heading: tuple[tuple[str, str], ...]
    cautions: tuple[tuple[str, str], ...]
    summary_note: str
    month_labels: tuple[str, ...]
    year_total_labels: tuple[str, ...]
    past_month_labels: frozenset[str]
    gap_month_labels: frozenset[str]
    thresholds: SecurementThresholds
    process_labels: ProcessLabels
    lob: LobTables
    plan_detail: PlanDetailTables
    securement_rate: pd.DataFrame
    key_processes: tuple[str, ...]
    key_process_title: str
    key_process_empty_notice: str
    bottleneck_details: pd.DataFrame
    comparison: bool


def home_summary_file_name(start_month: int, end_month: int) -> str:
    """내려받는 파일 이름 — `Home_Summary_{첫 달 YYYYMM}_{끝 달 YYYYMM}.xlsx`(고침 꼬리는 부르는
    쪽)."""
    return f"{FILE_PREFIX}_{int(start_month)}_{int(end_month)}.xlsx"


def home_summary_workbook(request: HomeSummaryRequest) -> bytes:
    """엑셀 통 바이트 — 시트는 `home_summary_sheets` 차례."""
    return workbook_bytes(home_summary_sheets(request))


def home_summary_sheets(request: HomeSummaryRequest) -> list[Sheet]:
    """구획마다 시트 한 장 — 색은 밝은 테마 토큰으로 못박는다."""
    with theme.pinned_mode("light"):
        sheets = [
            _lob_summary_sheet(request),
            _plan_detail_sheet(request),
            _key_process_sheet(request),
            _bottleneck_sheet(request),
        ]
        if request.comparison:
            sheets.append(_comparison_sheet(request))
    return sheets


# ================================================================== 맨 위


def _top_rows(
    request: HomeSummaryRequest, title: str, *, first: bool
) -> tuple[list[Cells], dict[int, float]]:
    """제목 · 조건 줄 · 주의 줄 · 한 줄 띄움(첫 시트는 맨 위 「Capa 요약」 칸부터)과 줄 높이."""
    rows: list[Cells] = []
    heights: dict[int, float] = {}
    note = request.summary_note.strip()
    if first and note:
        heights[len(rows)] = min(NOTE_LINE_HEIGHT * _note_lines(note), NOTE_MAX_HEIGHT)
        rows.append([XlsxCell(note, Style(color=_hex(tokens.TEXT), wrap=True, vertical="top"))])
    rows.append([XlsxCell(title, Style(bold=True, size=TITLE_SIZE, color=_hex(tokens.TEXT)))])
    for name, value in request.heading:
        rows.append(
            [
                XlsxCell(name, Style(color=_hex(tokens.TEXT_MUTED), size=SMALL_SIZE)),
                XlsxCell(value, Style(color=_hex(tokens.TEXT), size=SMALL_SIZE)),
            ]
        )
    for name, value in request.cautions:
        rows.append(
            [
                XlsxCell(name, Style(bold=True, color=_hex(tokens.TEXT), size=SMALL_SIZE)),
                XlsxCell(value, Style(color=_hex(tokens.TEXT), size=SMALL_SIZE)),
            ]
        )
    rows.append([])
    return rows, heights


def _note_lines(note: str) -> int:
    """「Capa 요약」 칸이 감길 줄 수 어림 — 줄마다 칸 폭(구분 열)에 든 글자 수로 나눈다."""
    return sum(max(1, math.ceil(_text_width(line) / LABEL_WIDTH)) for line in note.splitlines())


# ================================================================== 달 축


class _Axis:
    """월 축 열 한 벌 — 머리 띠 · 머리 · 칸 바탕(연간 Total · 과거 구간 면색)."""

    def __init__(self, request: HomeSummaryRequest, first_column: int) -> None:
        self.labels = list(request.month_labels)
        self.totals = frozenset(request.year_total_labels)
        self.past = request.past_month_labels
        self.first = first_column
        self._surfaces: dict[tuple[str, str | None], str | None] = {}

    def column(self, index: int) -> int:
        return self.first + index

    def month_columns(self) -> tuple[int, ...]:
        return tuple(
            self.column(index)
            for index, label in enumerate(self.labels)
            if label not in self.totals
        )

    def surface(self, label: str, base: str | None = None) -> str | None:
        """칸 바탕 — 흰 면이면 칠하지 않는다(None). (달, 바탕)마다 한 번만 셈한다."""
        key = (label, base)
        if key not in self._surfaces:
            color = _hex(_month_surface(label, self.totals, self.past, base=base))
            self._surfaces[key] = None if color == _hex(tokens.SURFACE) else color
        return self._surfaces[key]

    def band_row(self, lead: Cells) -> Cells | None:
        """과거 구간 열 머리 위 띠 — 이어진 과거 열의 첫 칸에 「과거 구간」, 나머지는 면만. 과거
        열이 없으면 None(줄이 없다)."""
        if not any(label in self.past for label in self.labels):
            return None
        cells: Cells = list(lead)
        previous_past = False
        for label in self.labels:
            is_past = label in self.past
            if not is_past:
                cells.append(None)
            else:
                cells.append(
                    XlsxCell(
                        None if previous_past else PAST_BAND_TEXT,
                        Style(
                            bold=True,
                            size=SMALL_SIZE,
                            color=_hex(tokens.TEXT_MUTED),
                            fill=_hex(_past_surface(tokens.SURFACE)),
                        ),
                    )
                )
            previous_past = is_past
        return cells

    def header_row(self, lead: Sequence[str]) -> Cells:
        cells: Cells = [XlsxCell(text, _header_style(left=False)) for text in lead]
        cells += [XlsxCell(label, _header_style(left=True)) for label in self.labels]
        return cells

    def head_rows(self, lead: Sequence[str]) -> list[Cells]:
        """표 머리 — 과거 열이 있으면 띠(앞 칸은 머리 글 수만큼 비움)를 먼저, 그다음 머리 줄."""
        band = self.band_row([None] * len(lead))
        rows: list[Cells] = [] if band is None else [band]
        rows.append(self.header_row(lead))
        return rows


def _header_style(*, left: bool) -> Style:
    return Style(
        bold=True,
        color=_hex(tokens.TEXT),
        fill=_hex(tokens.HEADER_BACKGROUND),
        horizontal="center",
        left=_grid() if left else None,
        bottom=Edge("medium", _hex(tokens.BORDER_STRONG)),
    )


def _grid() -> Edge:
    return Edge("thin", _hex(tokens.BORDER))


def _label_cells(label: str, detail: str, *, strong_top: bool = False) -> Cells:
    top = Edge("medium", _hex(tokens.BORDER_STRONG)) if strong_top else None
    fill = _hex(tokens.SURFACE_CLASSIFICATION)
    return [
        XlsxCell(
            label or None,
            Style(bold=bool(label), color=_hex(tokens.TEXT), fill=fill, top=top, bottom=_grid()),
        ),
        XlsxCell(
            detail or None,
            Style(
                color=_hex(tokens.TEXT_MUTED), size=SMALL_SIZE, fill=fill, top=top, bottom=_grid()
            ),
        ),
    ]


def _plain_value(text: str, *, fill: str | None) -> XlsxCell:
    """글자 그대로의 달 칸(공정 이름 — 숫자처럼 보여도 숫자로 읽지 않는다). 빈 글은 빈칸."""
    return XlsxCell(text or None, _value_style(_hex(tokens.TEXT), _hex(tokens.BORDER), fill, None))


# `_text_value` 의 `raw` 를 넘기지 않은 칸 — 화면이 0 · 결측을 빈 글로 적는 줄(증감 · 세부수량 ·
# 선행 입고)이라 적힌 글은 0 이 아닌 값이다.
_NONZERO_TEXT: Final = object()


def _text_value(
    text: str, *, fill: str | None, keep_zero: bool = False, raw: object = _NONZERO_TEXT
) -> XlsxCell:
    """화면 글 하나 → 칸. 숫자 꼴이면 숫자 셀(값은 글이 적는 값), 아니면 글자 셀. 빈 글 · 「-」 는
    빈칸이다. 0 은 실제 0 · 결측이면 빈칸이고 0 이 아닌데 반올림해 0 이 된 값은 글 그대로(「0.00」 ·
    「0K」 · 「0.0대」) 적는다 — 0 도 「0.00」 으로 적는 줄(값 표 · 합계)과 풍선 값은 원 값(`raw`)을
    넘겨 그 값이 정확히 0 · 결측일 때만 비운다. `keep_zero`(확보율 — 0% 가 판정 값)는 늘 적는다."""
    text_color, border = _hex(tokens.TEXT), _hex(tokens.BORDER)
    stripped = text.strip()
    if not stripped or stripped == "-":
        return XlsxCell(None, _value_style(text_color, border, fill, None))
    number = screen_number(stripped)
    if number is None:
        return XlsxCell(stripped, _value_style(text_color, border, fill, None))
    value, number_format = number
    if value == 0 and not keep_zero and raw is not _NONZERO_TEXT and _zero_or_missing(raw):
        return XlsxCell(None, _value_style(text_color, border, fill, None))
    return XlsxCell(value, _value_style(text_color, border, fill, number_format))


def _zero_or_missing(raw: object) -> bool:
    return bool(pd.isna(cast(Any, raw))) or float(cast(Any, raw)) == 0


def _hover_value(raw: object, spec: str, unit: str, *, fill: str | None) -> XlsxCell:
    """풍선 숫자 하나 → 칸 — 풍선 꼴(`spec` 은 `,.2f` 같은 d3 · 파이썬 공통 꼴, `unit` 은 뒤 글)로
    반올림한 값과 같은 글로 보이는 숫자 꼴. 원 값이 없거나 정확히 0 이면 빈칸."""
    text_color, border = _hex(tokens.TEXT), _hex(tokens.BORDER)
    if raw is None or _zero_or_missing(raw):
        return XlsxCell(None, _value_style(text_color, border, fill, None))
    written = format(float(cast(Any, raw)), spec)
    decimals = len(written.partition(".")[2])
    number_format = "#,##0" + (f".{'0' * decimals}" if decimals else "")
    if unit:
        number_format += f'"{unit}"'
    return XlsxCell(
        float(written.replace(",", "")), _value_style(text_color, border, fill, number_format)
    )


@lru_cache(maxsize=512)
def _value_style(
    text_color: str, border: str, fill: str | None, number_format: str | None
) -> Style:
    """달 칸 서식 — 같은 (글자색 · 선 색 · 칠 · 숫자 꼴)은 한 객체를 돌려쓴다(칸이 수천이다). 색은
    부르는 쪽이 지금 테마로 넘긴다(여기서 토큰을 읽지 않는다 — 기억이 테마에 묶이지 않게)."""
    return Style(
        color=text_color,
        fill=fill,
        number_format=number_format,
        horizontal="center",
        left=Edge("thin", border),
    )


def _with_format(style: Style, number_format: str) -> Style:
    return replace(style, number_format=number_format)


def _rate_cell(
    rate: object, month: object, request: HomeSummaryRequest, *, fill: str | None
) -> XlsxCell:
    """확보율 칸 — 풍선 글(소수 첫째)을 숫자로, 바탕은 그 달 실효 기준의 판정 색."""
    text = _format_rate_hover(rate)
    if text == "-" or bool(pd.isna(cast(Any, month))):
        return _text_value(text, fill=fill, keep_zero=True)
    status = _capacity_color(
        float(cast(Any, rate)), thresholds=request.thresholds, month=int(cast(Any, month))
    )
    return _text_value(text, fill=_hex(status), keep_zero=True)


def _rate_cells(
    entries: Mapping[str, pd.Series],
    labels: Sequence[str],
    axis: _Axis,
    request: HomeSummaryRequest,
) -> Cells:
    """확보율 줄의 달 칸 — 그 달 행(`entries`)이 없으면 빈칸, 있으면 `_rate_cell`."""
    cells: Cells = []
    for label in labels:
        entry = entries.get(label)
        fill = axis.surface(label)
        cells.append(
            _text_value("", fill=fill)
            if entry is None
            else _rate_cell(entry["확보율"], entry["생산계획년월"], request, fill=fill)
        )
    return cells


def _count_cells(
    entries: Mapping[str, pd.Series],
    labels: Sequence[str],
    axis: _Axis,
    column: str,
    write: Callable[[object], str],
) -> Cells:
    """대수 · Wafer Capa 줄의 달 칸 — 칸 글은 풍선 글(`write`), 0 판단은 원 값. 그 달 행이 없으면
    빈칸."""
    cells: Cells = []
    for label in labels:
        entry = entries.get(label)
        cells.append(
            _text_value("", fill=axis.surface(label))
            if entry is None
            else _text_value(
                write(entry.get(column)), fill=axis.surface(label), raw=entry.get(column)
            )
        )
    return cells


def _rows_by_rank(frame: pd.DataFrame) -> dict[int, dict[str, pd.Series]]:
    """순위 → {년월: 행}."""
    by_rank: dict[int, dict[str, pd.Series]] = {}
    for _, row in frame.iterrows():
        by_rank.setdefault(int(row["순위"]), {})[str(row["년월"])] = row
    return by_rank


# ================================================================== LOB 요약


def _lob_summary_sheet(request: HomeSummaryRequest) -> Sheet:
    """`LOB 요약` 시트 — 표 아래 「차트 자료(달만)」 와 차트 둘. 색은 지금 테마의 토큰이다 —
    `home_summary_sheets` 가 밝게로 못박고 부른다."""
    lob = request.lob
    rows, heights = _top_rows(request, LOB_TITLE, first=True)
    axis = _Axis(request, FIRST_MONTH_COLUMN)
    labels = list(request.month_labels)
    rows += axis.head_rows(["구분", ""])
    texts = lob_table_texts(
        lob.lob_summary,
        labels,
        year_totals=lob.year_totals,
        baseline_lob_summary=lob.baseline_lob_summary,
        comparison_density=lob.comparison_density,
        comparison_wafer=lob.comparison_wafer,
        comparison_percent=lob.comparison_percent,
    )
    shipment = (
        [text for text, _ in lob.advance_shipment_notes] if lob.advance_shipment_notes else None
    )

    def text_row(
        label: str,
        detail: str,
        values: Sequence[str],
        *,
        strong_top: bool = False,
        plain: bool = False,
        raws: Sequence[object] | None = None,
    ) -> int:
        """화면 글 한 줄 — `raws` 는 0 도 글로 적는 줄의 원 값(그 값이 0 · 결측인 칸만 빈칸)."""
        cells = _label_cells(label, detail, strong_top=strong_top)
        if plain:
            cells += [
                _plain_value(text, fill=axis.surface(month))
                for text, month in zip(values, labels, strict=True)
            ]
        elif raws is None:
            cells += [
                _text_value(text, fill=axis.surface(month))
                for text, month in zip(values, labels, strict=True)
            ]
        else:
            cells += [
                _text_value(text, fill=axis.surface(month), raw=raw)
                for text, month, raw in zip(values, labels, raws, strict=True)
            ]
        rows.append(cells)
        return len(rows) - 1

    def hover_row(detail: str, raws: Sequence[object], spec: str, unit: str = "") -> int:
        cells = _label_cells("", detail)
        cells += [
            _hover_value(raw, spec, unit, fill=axis.surface(month))
            for raw, month in zip(raws, labels, strict=True)
        ]
        rows.append(cells)
        return len(rows) - 1

    density_row = text_row(DENSITY_LABEL, "", texts.density, raws=_lob_raws(lob, labels, "부하량"))
    for detail, values in (
        ("선행 B/O 증감", texts.density_advance),
        ("비교 GAP", texts.density_comparison),
        ("선행 입고", shipment if shipment and any(shipment) else None),
    ):
        if values is not None:
            text_row("", detail, values)
    text_row("Wafer 계획", "", texts.wafer_plan, raws=_lob_raws(lob, labels, "Wafer 부하량"))
    for detail, values in (
        ("선행 B/O 증감", texts.wafer_plan_advance),
        ("비교 GAP", texts.wafer_plan_comparison),
    ):
        if values is not None:
            text_row("", detail, values)
    text_row(
        "Wafer Capa",
        "",
        texts.wafer_capa,
        raws=_lob_raws(lob, labels, "Wafer Capa", totals=False),
    )

    # 생산계획 LOB — 달마다 B/N 공정 막대(풍선: 공정 · 확보율 · Capa)와 막대 위 선행 B/O 증감.
    capacity = lob.bottleneck_capacity
    by_label = {str(row["년월"]): row for _, row in capacity.iterrows()}
    deltas = dict(
        zip(
            capacity["년월"].astype(str),
            bottleneck_rate_deltas(capacity, lob.baseline_lob_summary),
            strict=True,
        )
    )
    names = [
        _process_text(by_label[label]["공정"], request.process_labels) if label in by_label else ""
        for label in labels
    ]
    text_row("생산계획 LOB", "B/N 공정", names, strong_top=True, plain=True)
    rows.append(_label_cells("", "확보율") + _rate_cells(by_label, labels, axis, request))
    if any(deltas.values()):
        text_row("", "선행 B/O 증감", [deltas.get(label, "") for label in labels])
    capa_row = hover_row(
        CAPA_LABEL,
        [by_label[label]["B/N Capa"] if label in by_label else None for label in labels],
        CAPA_HOVER_SPEC,
    )

    # B/N Top 5 — 순위마다 공정 · 확보율 · Wafer Capa · B/N Capa(그 순위가 선 달이 있는 순위만).
    by_rank = _rows_by_rank(lob.monthly_top5)
    for position, rank in enumerate(sorted(by_rank)):
        months = by_rank[rank]
        text_row(
            f"B/N Top {rank}" if position == 0 else f"Top {rank}",
            "공정",
            [
                _process_text(months[label]["공정"], request.process_labels)
                if label in months
                else ""
                for label in labels
            ],
            strong_top=position == 0,
            plain=True,
        )
        rows.append(_label_cells("", "확보율") + _rate_cells(months, labels, axis, request))
        # Top 5 풍선의 Wafer Capa 는 매 단위 정수다(상세 B/N 풍선의 천 매 「K」 와 다르다).
        hover_row(
            "Wafer Capa",
            [months[label].get("Wafer Capa") if label in months else None for label in labels],
            TOP5_WAFER_HOVER_SPEC,
            TOP5_WAFER_HOVER_UNIT,
        )
        hover_row(
            CAPA_LABEL,
            [months[label]["B/N Capa"] if label in months else None for label in labels],
            CAPA_HOVER_SPEC,
        )

    # 제품별 비중 · 수량 — 도넛 조각(범례 차례)의 비중(풍선 소수 첫째) · 수량(풍선 「K」 소수 첫째).
    cells_by_label = lob.product_share_cells
    basis = lob.product_share_basis
    legend_slots = product_share_legend(cells_by_label)
    legend = [name for name, _ in legend_slots]

    def piece_row(
        label: str, name: str, index: int, write: Callable[[float], str], *, strong_top: bool
    ) -> int:
        """도넛 조각 한 줄 — 칸 글은 풍선 글(`write`), 0 판단은 조각 원 값(`index` — 0 비중 · 1
        수량)."""
        cells = _label_cells(label, name, strong_top=strong_top)
        for month in labels:
            found = _piece(cells_by_label.get(month), name)
            cells.append(
                _text_value("", fill=axis.surface(month))
                if found is None
                else _text_value(write(found[index]), fill=axis.surface(month), raw=found[index])
            )
        rows.append(cells)
        return len(rows) - 1

    for position, name in enumerate(legend):
        piece_row(
            f"제품별 비중 ({basis})" if position == 0 else "",
            name,
            0,
            lambda share: f"{share:.1%}",
            strong_top=position == 0,
        )
    amount_rows: list[int] = []
    for position, name in enumerate(legend):
        amount_rows.append(
            piece_row(
                f"제품별 수량 ({basis})" if position == 0 else "",
                name,
                1,
                lambda value: _share_amount(value, basis),
                strong_top=position == 0,
            )
        )
    if legend:
        found_cells = [cells_by_label.get(label) for label in labels]
        text_row(
            "",
            "합계",
            ["" if cell is None else _share_amount(cell.total, basis) for cell in found_cells],
            raws=[None if cell is None else cell.total for cell in found_cells],
        )
        members = [_other_members(cells_by_label.get(label)) for label in labels]
        if any(members):
            member_cells = _label_cells("", "기타 구성")
            member_cells += [
                XlsxCell(
                    text or None,
                    Style(
                        color=_hex(tokens.TEXT),
                        size=SMALL_SIZE,
                        fill=axis.surface(label),
                        left=_grid(),
                        wrap=True,
                        vertical="top",
                    ),
                )
                for text, label in zip(members, labels, strict=True)
            ]
            rows.append(member_cells)
    charts = _lob_charts(
        rows,
        axis,
        density_row=density_row,
        capa_row=capa_row,
        amount_rows=[
            (row, name, slot) for row, (name, slot) in zip(amount_rows, legend_slots, strict=True)
        ],
        basis=basis,
    )
    return Sheet(
        name=LOB_SHEET,
        rows=rows,
        widths=_month_widths(len(labels)),
        heights=heights,
        freeze=(0, FIRST_MONTH_COLUMN),
        charts=charts,
    )


def _lob_charts(
    rows: list[Cells],
    axis: _Axis,
    *,
    density_row: int,
    capa_row: int,
    amount_rows: Sequence[tuple[int, str, int | None]],
    basis: str,
) -> list[Chart]:
    """표 아래에 「차트 자료(달만)」 칸 묶음을 더하고(`rows` 를 늘린다) 그 칸을 가리키는 차트 둘을
    돌려준다. 자료 칸은 표 칸(값 · 숫자 꼴 · 면) 그대로를 연간 Total 열만 빼고 이어 붙인 것이다 —
    차트 캐시가 곧 화면 값이다. 달이 없으면 차트가 없고, 제품 줄이 없으면 비중 차트가 없다."""
    columns = axis.month_columns()
    if not columns:
        return []
    months = [label for label in axis.labels if label not in axis.totals]
    last = FIRST_MONTH_COLUMN + len(columns) - 1

    def data_row(label: str, detail: str, source: int) -> int:
        cells = _label_cells(label, detail)
        table = rows[source]
        cells += [table[column] if column < len(table) else None for column in columns]
        rows.append(cells)
        return len(rows) - 1

    def span(row: int) -> CellRange:
        return CellRange((row, FIRST_MONTH_COLUMN), (row, last))

    rows.append([])
    rows.append(
        [XlsxCell(CHART_DATA_TITLE, Style(bold=True, size=SMALL_SIZE, color=_hex(tokens.TEXT)))]
    )
    header = len(rows)
    head: Cells = [XlsxCell(text, _header_style(left=False)) for text in ("구분", "")]
    head += [XlsxCell(label, _header_style(left=True)) for label in months]
    rows.append(head)
    density = data_row(DENSITY_LABEL, "", density_row)
    capa = data_row(CAPA_LABEL, "", capa_row)
    amounts = [
        (data_row(f"제품별 수량 ({basis})" if index == 0 else "", name, row), slot)
        for index, (row, name, slot) in enumerate(amount_rows)
    ]
    top = len(rows) + 1
    right = max(last, FIRST_MONTH_COLUMN + CHART_MIN_MONTHS - 1)
    charts = [
        Chart(
            kind="column_line",
            categories=span(header),
            series=[
                ChartSeries(span(capa), name=(capa, 0), color=_hex(tokens.SERIES_EFFECTIVE)),
                ChartSeries(span(density), name=(density, 0), color=_hex(tokens.LINE), line=True),
            ],
            top_left=(top, FIRST_MONTH_COLUMN),
            bottom_right=(top + CHART_ROWS - 1, right),
            title=CAPA_CHART_TITLE,
            y_title=CAPA_UNIT,
        )
    ]
    if amounts:
        below = top + CHART_ROWS + 1
        charts.append(
            Chart(
                kind="percent_column",
                categories=span(header),
                series=[
                    ChartSeries(span(row), name=(row, 1), color=_hex(_product_color(slot)))
                    for row, slot in amounts
                ],
                top_left=(below, FIRST_MONTH_COLUMN),
                bottom_right=(below + CHART_ROWS - 1, right),
                title=f"제품별 비중 ({basis})",
            )
        )
    return charts


def _lob_raws(
    lob: LobTables, labels: Sequence[str], column: str, *, totals: bool = True
) -> list[object]:
    """값 표 한 줄의 원 값 — `lob_table_texts` 가 글을 짓는 칸 그대로(달은 라벨로 맞춘 LOB 요약,
    연간 Total 칸은 미리 더한 값 — `totals` 가 거짓이면(Wafer Capa) 합계를 적지 않는다)."""
    frame = lob.lob_summary
    if column not in frame.columns:
        return [None] * len(labels)
    values = frame.set_index(frame["년월"].astype("string"))[column].reindex(list(labels))
    raws: list[object] = []
    for label, value in zip(labels, values.tolist(), strict=True):
        total = lob.year_totals.get(label, {}).get(column) if totals else None
        raws.append(total if total is not None else value)
    return raws


def _process_text(process: object, labels: ProcessLabels) -> str:
    """공정 칸 글 — 화면 표시명(빈 값은 빈 글)."""
    if process is None or (not isinstance(process, str) and bool(pd.isna(cast(Any, process)))):
        return ""
    return labels.label(process)


def _piece(cell: ProductShareCell | None, name: str) -> tuple[float, float] | None:
    if cell is None:
        return None
    for piece in cell.slices:
        if piece.product == name:
            return piece.share, piece.value
    return None


def _other_members(cell: ProductShareCell | None) -> str:
    """「기타」 조각에 든 이름과 비중(풍선 글 꼴 — 다 적는다, 「외 N」 없음)."""
    if cell is None or not cell.total:
        return ""
    names = [
        f"{name} {value / cell.total:.1%}" for piece in cell.slices for name, value in piece.members
    ]
    return ", ".join(names)


def _month_widths(count: int) -> dict[int, float]:
    widths = {LABEL_COLUMN: LABEL_WIDTH, DETAIL_COLUMN: DETAIL_WIDTH}
    widths.update({FIRST_MONTH_COLUMN + index: MONTH_WIDTH for index in range(count)})
    return widths


# ================================================================== 계획 세부수량


def _plan_detail_sheet(request: HomeSummaryRequest) -> Sheet:
    """`계획 세부수량` — 분류 칸(제품 · Stack · 거래선, 부품은 제품 칸 이름표) · 달 칸 값(「K」),
    GAP 이
    붙으면 줄마다 딸린 줄 「└ 비교 GAP」. 위 줄과 같은 앞 분류는 비운다(화면처럼)."""
    tables = request.plan_detail
    dimensions, detail = part_merged_columns(tables.detail, list(tables.dimensions))
    labels = list(request.month_labels)
    cells_by_month = plan_detail_month_cells(
        detail,
        labels,
        comparison_detail=tables.comparison_detail,
        year_total_labels=request.year_total_labels,
        gap_month_labels=request.gap_month_labels,
        row_sides=tables.row_sides,
        percent=tables.percent,
    )
    rows, heights = _top_rows(request, PLAN_DETAIL_SHEET, first=False)
    axis = _Axis(request, len(dimensions))
    rows += axis.head_rows([DETAIL_DIMENSION_HEADERS.get(column, column) for column in dimensions])
    raw = [
        ["" if pd.isna(value) else str(value) for value in detail[column]] for column in dimensions
    ]
    previous: tuple[str, ...] | None = None
    group = -1
    previous_product: str | None = None
    for position in range(len(detail)):
        product = raw[0][position] if raw else ""
        if product != previous_product:
            group += 1
        previous_product = product
        odd = group % 2 == 1
        label_fill = _hex(
            tokens.SURFACE_CLASSIFICATION_GROUP if odd else tokens.SURFACE_CLASSIFICATION
        )
        base = tokens.SURFACE_SUBTLE if odd else tokens.SURFACE
        strong = position > 0 and product != (raw[0][position - 1] if raw else "")
        top = Edge("medium", _hex(tokens.BORDER_STRONG)) if strong else None
        line: Cells = []
        for index in range(len(dimensions)):
            prefix = tuple(raw[column][position] for column in range(index + 1))
            shown = raw[index][position]
            if previous is not None and prefix == previous[: index + 1]:
                shown = ""
            line.append(
                XlsxCell(
                    shown or None,
                    Style(color=_hex(tokens.TEXT), fill=label_fill, top=top, bottom=_grid()),
                )
            )
        previous = tuple(raw[column][position] for column in range(len(dimensions)))
        for month, (values, _) in zip(labels, cells_by_month, strict=True):
            cell = _text_value(values[position], fill=axis.surface(month, base))
            line.append(XlsxCell(cell.value, _with_top(cell.style, top)))
        rows.append(line)
        if tables.comparison_detail is not None:
            sub: Cells = [
                XlsxCell(
                    "└ 비교 GAP" if index == len(dimensions) - 1 else None,
                    Style(
                        color=_hex(tokens.TEXT_MUTED), size=SMALL_SIZE, fill=label_fill, indent=1
                    ),
                )
                for index in range(len(dimensions))
            ]
            sub += [
                _text_value(gaps[position], fill=axis.surface(month, base))
                for month, (_, gaps) in zip(labels, cells_by_month, strict=True)
            ]
            rows.append(sub)
    widths = {index: DIMENSION_WIDTH for index in range(len(dimensions))}
    widths.update({len(dimensions) + index: MONTH_WIDTH for index in range(len(labels))})
    return Sheet(
        name=PLAN_DETAIL_SHEET,
        rows=rows,
        widths=widths,
        heights=heights,
        freeze=(0, len(dimensions)),
    )


def _with_top(style: Style, top: Edge | None) -> Style:
    return style if top is None else replace(style, top=top)


# ================================================================== 주요공정


def _key_process_sheet(request: HomeSummaryRequest) -> Sheet:
    """`주요공정` — 고른 공정마다 확보율(판정 색) · 가용대수 · 필요대수(풍선 자릿수). 그릴 공정이
    없으면 화면의 빈 안내 한 줄."""
    labels = list(request.month_labels)
    rows, heights = _top_rows(request, request.key_process_title, first=False)
    axis = _Axis(request, FIRST_MONTH_COLUMN)
    rows += axis.head_rows(["주요공정", ""])
    shown = key_process_rows(request.securement_rate, request.key_processes, labels)
    if not request.key_processes:
        rows.append(
            [XlsxCell(request.key_process_empty_notice, Style(color=_hex(tokens.TEXT_MUTED)))]
        )
    by_process: dict[str, dict[str, pd.Series]] = {}
    for _, row in shown.iterrows():
        by_process.setdefault(str(row["공정"]), {})[str(row["년월"])] = row
    for process in request.key_processes:
        months = by_process.get(process, {})
        cells = _label_cells(
            _process_text(process, request.process_labels), "확보율", strong_top=True
        )
        rows.append(cells + _rate_cells(months, labels, axis, request))
        for detail, column in (("가용대수", "가용대수"), ("필요대수", "소요대수")):
            rows.append(
                _label_cells("", detail)
                + _count_cells(months, labels, axis, column, _format_equipment_count)
            )
    return Sheet(
        name=KEY_PROCESS_SHEET,
        rows=rows,
        widths=_month_widths(len(labels)),
        heights=heights,
        freeze=(0, FIRST_MONTH_COLUMN),
    )


# ================================================================== 상세 B/N


def _bottleneck_sheet(request: HomeSummaryRequest) -> Sheet:
    """`상세 B/N` — 순위마다 공정 · 확보율(판정 색) · 가용대수 · 필요대수 · Wafer Capa(풍선
    자릿수)."""
    labels = list(request.month_labels)
    rows, heights = _top_rows(request, BOTTLENECK_TITLE, first=False)
    axis = _Axis(request, FIRST_MONTH_COLUMN)
    rows += axis.head_rows(["B/N", ""])
    details = request.bottleneck_details
    shown = details.loc[details["년월"].astype("string").isin(labels)]
    by_rank = _rows_by_rank(shown)
    for rank in sorted(by_rank):
        months = by_rank[rank]
        cells = _label_cells(str(rank), "공정", strong_top=True)
        cells += [
            _plain_value(
                _process_text(months[label]["공정"], request.process_labels)
                if label in months
                else "",
                fill=axis.surface(label),
            )
            for label in labels
        ]
        rows.append(cells)
        rows.append(_label_cells("", "확보율") + _rate_cells(months, labels, axis, request))
        for detail, column, write in (
            ("가용대수", "가용대수", _format_equipment_count),
            ("필요대수", "소요대수", _format_equipment_count),
            ("Wafer Capa", "Wafer Capa", _format_wafer_capa),
        ):
            rows.append(
                _label_cells("", detail) + _count_cells(months, labels, axis, column, write)
            )
    return Sheet(
        name=BOTTLENECK_SHEET,
        rows=rows,
        widths=_month_widths(len(labels)),
        heights=heights,
        freeze=(0, FIRST_MONTH_COLUMN),
    )


# ================================================================== 시나리오 비교


def _comparison_sheet(request: HomeSummaryRequest) -> Sheet:
    """`시나리오 비교` — 덤벨 줄(차이 큰 순)의 분류 · 현재 · 비교 · 차이(기간 합계, 「K」). 반올림한
    현재 − 비교가 반올림한 차이와 다르면 차이 칸 앞에 「≈」(검산 — 설계 규칙 UI-DAT-07). 한쪽에만
    있는 분류의 없는 쪽(합계가 실제 0)은 빈칸이다 — 반올림해 0 이 된 합계는 「0K」."""
    if request.plan_detail.percent:
        return _comparison_percent_sheet(request)
    rows, heights = _top_rows(request, COMPARISON_TITLE, first=False)
    rows.append(
        [
            XlsxCell(text, _header_style(left=index > 0))
            for index, text in enumerate(
                (ROW_LABEL_COLUMN, CURRENT_NAME, COMPARISON_NAME, DIFFERENCE_COLUMN)
            )
        ]
    )
    table = request.plan_detail.comparison_rows
    if table is None or table.empty:
        rows.append([XlsxCell(COMPARISON_SAME, Style(color=_hex(tokens.TEXT_MUTED)))])
    else:
        body = Style(color=_hex(tokens.TEXT), bottom=_grid())
        number = Style(color=_hex(tokens.TEXT), horizontal="right", left=_grid(), bottom=_grid())
        columns = [ROW_LABEL_COLUMN, CURRENT_NAME, COMPARISON_NAME, DIFFERENCE_COLUMN]
        for label, current_total, comparison_total, difference_total in table[columns].itertuples(
            index=False, name=None
        ):
            current = _total_value(current_total)
            comparison = _total_value(comparison_total)
            difference = _total_value(difference_total, DIFFERENCE_TEXT_FORMAT)
            # 반올림한 두 합계의 차가 반올림한 차이와 다르면 「≈」(적힌 수로 다시 빼서 맞아야 한다).
            mark = '"≈"' if current - comparison != difference else ""
            total = _with_format(number, TOTAL_FORMAT)
            rows.append(
                [
                    XlsxCell(str(label), body),
                    XlsxCell(None if _zero_or_missing(current_total) else current, total),
                    XlsxCell(None if _zero_or_missing(comparison_total) else comparison, total),
                    XlsxCell(
                        difference,
                        _with_format(number, f'{mark}+#,##0"K";{mark}-#,##0"K";{mark}0"K"'),
                    ),
                ]
            )
        rows.append(
            [
                XlsxCell(
                    COMPARISON_CAPTION.format(top_n=DEFAULT_TOP_N),
                    Style(color=_hex(tokens.TEXT_MUTED), size=SMALL_SIZE),
                )
            ]
        )
    return Sheet(
        name=COMPARISON_SHEET,
        rows=rows,
        widths={
            0: COMPARISON_LABEL_WIDTH,
            1: MONTH_WIDTH + 2,
            2: MONTH_WIDTH + 2,
            3: MONTH_WIDTH + 2,
        },
        heights=heights,
    )


def _comparison_percent_sheet(request: HomeSummaryRequest) -> Sheet:
    """`시나리오 비교` 의 「% 차이」 판(개편 home-diff-view (나) — 화면 계획 세부수량 보기를
    따름). 줄 · 현재 · 비교 칸은 같고 끝 칸이 기간 합계의 (현재 ÷ 비교 − 1) × 100
    (`plan_gap.percent_gap_text` — 비교가 0 이면 빈칸)이다."""
    from capa_simulation.services.plan_gap import percent_gap_text

    rows, heights = _top_rows(request, COMPARISON_TITLE, first=False)
    rows.append(
        [
            XlsxCell(text, _header_style(left=index > 0))
            for index, text in enumerate(
                (ROW_LABEL_COLUMN, CURRENT_NAME, COMPARISON_NAME, PERCENT_DIFFERENCE_COLUMN)
            )
        ]
    )
    table = request.plan_detail.comparison_rows
    if table is None or table.empty:
        rows.append([XlsxCell(COMPARISON_SAME, Style(color=_hex(tokens.TEXT_MUTED)))])
    else:
        body = Style(color=_hex(tokens.TEXT), bottom=_grid())
        number = Style(color=_hex(tokens.TEXT), horizontal="right", left=_grid(), bottom=_grid())
        total = _with_format(number, TOTAL_FORMAT)
        columns = [ROW_LABEL_COLUMN, CURRENT_NAME, COMPARISON_NAME]
        for label, current_total, comparison_total in table[columns].itertuples(
            index=False, name=None
        ):
            current = float(cast(Any, current_total))
            before = float(cast(Any, comparison_total))
            rows.append(
                [
                    XlsxCell(str(label), body),
                    XlsxCell(
                        None if _zero_or_missing(current_total) else _total_value(current_total),
                        total,
                    ),
                    XlsxCell(
                        None
                        if _zero_or_missing(comparison_total)
                        else _total_value(comparison_total),
                        total,
                    ),
                    XlsxCell(percent_gap_text(current, before) or None, number),
                ]
            )
        rows.append(
            [
                XlsxCell(
                    COMPARISON_CAPTION.format(top_n=DEFAULT_TOP_N),
                    Style(color=_hex(tokens.TEXT_MUTED), size=SMALL_SIZE),
                )
            ]
        )
    return Sheet(
        name=COMPARISON_SHEET,
        rows=rows,
        widths={
            0: COMPARISON_LABEL_WIDTH,
            1: MONTH_WIDTH + 2,
            2: MONTH_WIDTH + 2,
            3: MONTH_WIDTH + 2,
        },
        heights=heights,
    )


def _total_value(value: object, number_format: str = TOTAL_HOVER_FORMAT) -> float:
    """기간 합계 하나를 덤벨 글(풍선 `,.0f` · 차이 `+,.0f`)로 반올림한 값."""
    text = number_format.format(float(cast(Any, value)))
    return float(text.replace(",", "").replace("+", ""))


# ================================================================== 색 · 글 폭


def _hex(color: str) -> str:
    """토큰 색 → 불투명 `#RRGGBB`(반투명이면 흰 면 위에 섞는다)."""
    solid = tokens.opaque_over(color, tokens.SURFACE)
    if solid is None:
        raise ValueError(f"엑셀 색으로 옮길 수 없습니다: {color!r}")
    return solid


def _text_width(text: str) -> float:
    """엑셀 열 너비 어림 — 넓은 글자(한글)는 둘, 그 밖은 하나."""
    return float(sum(2 if unicodedata.east_asian_width(char) in ("W", "F") else 1 for char in text))
