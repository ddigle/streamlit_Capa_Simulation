# Purpose: 두 설비 시나리오 리비전을 견준 결과를 시트 셋짜리 엑셀 통으로 짓는다.

"""설비 시나리오 「견주기」 엑셀 — 호기별 날짜 차이 · 한쪽에만 있는 호기 · 공정×월 가용 차이.

화면 표 셋과 같은 줄이고 꼴은 호기 목록 엑셀과 한 벌이다(`availability_sheet_workbook.list_sheet`).
공정은 원본 공정명이다(설계 규칙 UI-DAT-10 — 파일은 원본). 화면에서 칸 글에 이어 적는 것은 끝 칸에
따로 둔다 — 이름이 바뀐 호기의 「옛 이름」, 가용 차이 가운데 입력 비가동 때문인 몫(해당이 있을 때만
선다). 날 수와 대수는 숫자 칸이라 정렬 · 셈이 된다.

순수 함수다 — Streamlit 을 import 하지 않고 세션 · 캐시 · DB 를 읽지 않는다.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

import pandas as pd

from capa_simulation.components.availability_sheet_workbook import list_sheet
from capa_simulation.design import theme
from capa_simulation.io.xlsx_small import Sheet, workbook_bytes
from capa_simulation.services.equipment_contract import SCENARIO_SCHEDULE_DATE_COLUMNS
from capa_simulation.services.equipment_scenario_compare import (
    BASE_SIDE,
    DOWNTIME_ITEM,
    OTHER_SIDE,
    ScenarioComparison,
)
from capa_simulation.services.month_columns import iso_month_text

__all__ = [
    "AVAILABILITY_SHEET",
    "CHANGES_SHEET",
    "FORMER_NAME_COLUMN",
    "MANUAL_SHARE_COLUMN",
    "ONE_SIDED_SHEET",
    "CompareWorkbookRequest",
    "compare_sheets",
    "equipment_compare_workbook",
]

CHANGES_SHEET: Final = "호기별 날짜 차이"
ONE_SIDED_SHEET: Final = "한쪽에만 있는 호기"
AVAILABILITY_SHEET: Final = "공정×월 가용 차이"
TITLE: Final = "설비 시나리오 견주기"
FORMER_NAME_COLUMN: Final = "옛 이름"
MANUAL_SHARE_COLUMN: Final = "그중 입력 비가동"
# 날 수 · 대수 차이의 엑셀 숫자 꼴 — 화면 글(「44일 늦음」 · 「−1.50」)과 같은 꼴이다. 둘째 자리보다
# 작은 차이는 화면만 자리를 늘려 보이고 엑셀 칸은 「+0.00」 · 「−0.00」 이다(칸 값은 그대로).
SHIFT_FORMAT: Final = '#,##0"일 늦음";#,##0"일 빠름"'
UNITS_FORMAT: Final = "#,##0.00"
SIGNED_UNITS_FORMAT: Final = '+#,##0.00;"−"#,##0.00;0.00'


@dataclass(frozen=True, eq=False)
class CompareWorkbookRequest:
    """통 한 벌의 재료 — 견준 결과(원본 공정명)와 두 쪽 이름표(「운영 일정 r12」), 지금 이름 → 옛
    이름, 시트마다 맨 위 (이름, 값) 줄(모든 시트 몫 · 그 시트 몫)."""

    comparison: ScenarioComparison
    base: str
    other: str
    former_names: Mapping[str, str] = field(default_factory=dict)
    heading: Sequence[tuple[str, str]] = ()
    sheet_heading: Mapping[str, Sequence[tuple[str, str]]] = field(default_factory=dict)


def equipment_compare_workbook(request: CompareWorkbookRequest) -> bytes:
    """엑셀 통 바이트 — 시트 셋."""
    return workbook_bytes(compare_sheets(request))


def compare_sheets(request: CompareWorkbookRequest) -> list[Sheet]:
    """시트 셋 — 밝은 테마 토큰으로 칠한다."""
    tables: tuple[tuple[str, pd.DataFrame, dict[str, str]], ...] = (
        (CHANGES_SHEET, _changes(request), {"차이": SHIFT_FORMAT}),
        (ONE_SIDED_SHEET, _one_sided(request), {}),
        (
            AVAILABILITY_SHEET,
            _availability(request),
            {
                request.base: UNITS_FORMAT,
                request.other: UNITS_FORMAT,
                "차이": SIGNED_UNITS_FORMAT,
                MANUAL_SHARE_COLUMN: SIGNED_UNITS_FORMAT,
            },
        ),
    )
    with theme.pinned_mode("light"):
        return [
            list_sheet(
                name=name,
                title=f"{TITLE} · {name}",
                table=table,
                formats=formats,
                heading=(*request.heading, *request.sheet_heading.get(name, ())),
            )
            for name, table, formats in tables
        ]


def _changes(request: CompareWorkbookRequest) -> pd.DataFrame:
    rows = request.comparison.changes
    # 비가동은 시작 · 종료를 함께 적는 글이라 숫자 칸으로 두지 않는다.
    counted = rows["일수"].notna() & ~rows["항목"].str.startswith(DOWNTIME_ITEM)
    words = rows["차이"].where(rows["한쪽"].eq(""), _lone(rows["한쪽"], request))
    table = pd.DataFrame(
        {
            "설비명": rows["설비명"],
            "공정": rows["공정"],
            "항목": rows["항목"],
            request.base: rows[BASE_SIDE].replace("", None),
            request.other: rows[OTHER_SIDE].replace("", None),
            "차이": [
                int(days) if numeric else (text or None)
                for days, numeric, text in zip(rows["일수"], counted, words, strict=True)
            ],
        }
    )
    return _with_former(table, request)


def _lone(side: pd.Series, request: CompareWorkbookRequest) -> pd.Series:
    return side.map({BASE_SIDE: f"{request.base}에만", OTHER_SIDE: f"{request.other}에만"})


def _one_sided(request: CompareWorkbookRequest) -> pd.DataFrame:
    rows = request.comparison.one_sided
    table = rows.loc[:, ["설비명", "공정"]].copy()
    table["있는 쪽"] = rows["있는 쪽"].map({BASE_SIDE: request.base, OTHER_SIDE: request.other})
    for column in SCENARIO_SCHEDULE_DATE_COLUMNS:
        table[column] = pd.to_datetime(rows[column]).dt.strftime("%Y-%m-%d")
    return _with_former(table, request)


def _availability(request: CompareWorkbookRequest) -> pd.DataFrame:
    rows = request.comparison.availability
    table = pd.DataFrame(
        {
            "공정": rows["공정"],
            "월": [iso_month_text(int(month)) for month in rows["생산계획년월"]],
            request.base: rows[BASE_SIDE],
            request.other: rows[OTHER_SIDE],
            "차이": rows["차이"],
        }
    )
    share = rows["입력비가동몫"]
    if share.ne(0).any():
        table[MANUAL_SHARE_COLUMN] = share.where(share.ne(0))
    return table


def _with_former(table: pd.DataFrame, request: CompareWorkbookRequest) -> pd.DataFrame:
    former = table["설비명"].map(dict(request.former_names))
    return table.assign(**{FORMER_NAME_COLUMN: former}) if former.notna().any() else table
