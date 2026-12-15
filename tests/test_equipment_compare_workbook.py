# Purpose: 설비 시나리오 견주기 엑셀의 시트 셋 · 숫자 칸 · 해당이 있을 때만 서는 끝 칸을 지킨다.

"""견주기 엑셀(`components/equipment_compare_workbook.py`). 통을 실제로 열어 칸을 읽는다."""

from __future__ import annotations

from typing import Any

import pandas as pd
from xlsx_read import ReadSheet, read_workbook

from capa_simulation.components.equipment_compare_workbook import (
    AVAILABILITY_SHEET,
    CHANGES_SHEET,
    ONE_SIDED_SHEET,
    CompareWorkbookRequest,
    equipment_compare_workbook,
)
from capa_simulation.services.equipment_contract import SCENARIO_SCHEDULE_DATE_COLUMNS
from capa_simulation.services.equipment_scenario_compare import (
    AVAILABILITY_COLUMNS,
    BASE_SIDE,
    CHANGE_COLUMNS,
    ONE_SIDED_COLUMNS,
    OTHER_SIDE,
    ScenarioComparison,
)

BASE, OTHER = "운영 일정 r12", "셋업 실무 r4"


def _comparison(*, manual: float = 0.0) -> ScenarioComparison:
    changes = pd.DataFrame(
        [
            ("EQ-1", "DEMO_TCB", "반입일정", "2027-03-02", "2027-04-15", 44, "44일 늦음", "", True),
            ("EQ-1", "DEMO_TCB", "정지일정", "2027-09-01", "", None, "", BASE_SIDE, True),
            (
                "EQ-2",
                "DEMO_TCB",
                "비가동 PM",
                "2027-05-01 ~ 2027-05-04",
                "2027-05-03 ~ 2027-05-04",
                2,
                "시작 2일 늦음",
                "",
                True,
            ),
        ],
        columns=list(CHANGE_COLUMNS),
    ).astype({"일수": "Int64"})
    blank = dict.fromkeys(SCENARIO_SCHEDULE_DATE_COLUMNS, pd.NaT)
    one_sided = pd.DataFrame(
        [
            {
                "설비명": "EQ-9",
                "공정": "DEMO_TCB",
                "있는 쪽": OTHER_SIDE,
                **blank,
                "반입일정": pd.Timestamp("2027-06-01"),
            }
        ],
        columns=list(ONE_SIDED_COLUMNS),
    )
    availability = pd.DataFrame(
        [("DEMO_TCB", 202705, 12.4, 10.9, -1.5, manual), ("DEMO_TCB", 202706, 12.0, 12.5, 0.5, 0)],
        columns=list(AVAILABILITY_COLUMNS),
    )
    return ScenarioComparison(changes, one_sided, availability)


def _sheets(**options: Any) -> dict[str, ReadSheet]:
    manual = options.pop("manual", 0.0)
    body = equipment_compare_workbook(
        CompareWorkbookRequest(
            comparison=_comparison(manual=manual), base=BASE, other=OTHER, **options
        )
    )
    return read_workbook(body)


def _table(sheet: ReadSheet) -> list[list[str | float | None]]:
    """머리 줄부터 끝까지 — 머리 줄은 첫 칸이 「설비명」 이나 「공정」 인 줄이다."""
    last = max(row for row, _ in sheet.cells)
    rows = [sheet.row(index) for index in range(last + 1)]
    head = next(index for index, row in enumerate(rows) if row and row[0] in ("설비명", "공정"))
    return rows[head:]


def test_the_file_has_the_three_tables_one_sheet_each() -> None:
    sheets = _sheets(
        heading=(("기준", BASE), ("견줄 쪽", OTHER)),
        sheet_heading={AVAILABILITY_SHEET: (("조회기간", "2027-05 ~ 2027-06"),)},
    )

    assert list(sheets) == [CHANGES_SHEET, ONE_SIDED_SHEET, AVAILABILITY_SHEET]
    for name, sheet in sheets.items():
        assert sheet.row(0)[0] == f"설비 시나리오 견주기 · {name}"
        assert [sheet.row(1)[:2], sheet.row(2)[:2]] == [["기준", BASE], ["견줄 쪽", OTHER]]
    assert sheets[AVAILABILITY_SHEET].row(3)[:2] == ["조회기간", "2027-05 ~ 2027-06"]
    assert not sheets[CHANGES_SHEET].row(3)


def test_the_date_changes_are_numbers_that_read_as_the_screen_words() -> None:
    sheet = _sheets()[CHANGES_SHEET]

    assert _table(sheet) == [
        ["설비명", "공정", "항목", BASE, OTHER, "차이"],
        ["EQ-1", "DEMO_TCB", "반입일정", "2027-03-02", "2027-04-15", 44],
        ["EQ-1", "DEMO_TCB", "정지일정", "2027-09-01", None, f"{BASE}에만"],
        [
            "EQ-2",
            "DEMO_TCB",
            "비가동 PM",
            "2027-05-01 ~ 2027-05-04",
            "2027-05-03 ~ 2027-05-04",
            "시작 2일 늦음",
        ],
    ]
    shift = next(cell for cell in sheet.cells.values() if cell.value == 44)
    assert shift.numeric and shift.number_format == '#,##0"일 늦음";#,##0"일 빠름"'


def test_the_one_sided_units_name_the_side_that_has_them() -> None:
    head, row = _table(_sheets()[ONE_SIDED_SHEET])

    assert head == ["설비명", "공정", "있는 쪽", *SCENARIO_SCHEDULE_DATE_COLUMNS]
    assert row[:3] == ["EQ-9", "DEMO_TCB", OTHER]
    assert dict(zip(head, row, strict=True))["반입일정"] == "2027-06-01"
    assert dict(zip(head, row, strict=True))["Qual일정"] is None


def test_the_manual_share_and_the_former_name_stand_only_when_there_is_one() -> None:
    """화면은 같은 칸에 이어 적지만 파일은 숫자 · 이름 칸을 흐리지 않게 끝 칸에 둔다."""
    plain = _sheets()
    assert _table(plain[AVAILABILITY_SHEET])[0] == ["공정", "월", BASE, OTHER, "차이"]
    assert "옛 이름" not in _table(plain[CHANGES_SHEET])[0]

    sheets = _sheets(manual=-0.5, former_names={"EQ-1": "EQ-OLD", "EQ-8": "EQ-7"})

    assert _table(sheets[AVAILABILITY_SHEET]) == [
        ["공정", "월", BASE, OTHER, "차이", "그중 입력 비가동"],
        ["DEMO_TCB", "2027-05", 12.4, 10.9, -1.5, -0.5],
        ["DEMO_TCB", "2027-06", 12.0, 12.5, 0.5, None],
    ]
    names = [(row[0], row[-1]) for row in _table(sheets[CHANGES_SHEET])]
    assert names == [("설비명", "옛 이름"), ("EQ-1", "EQ-OLD"), ("EQ-1", "EQ-OLD"), ("EQ-2", None)]
    assert "옛 이름" not in _table(sheets[ONE_SIDED_SHEET])[0]


def test_empty_tables_still_make_three_sheets() -> None:
    full = _comparison()
    empty = ScenarioComparison(
        full.changes.iloc[0:0], full.one_sided.iloc[0:0], full.availability.iloc[0:0]
    )

    sheets = read_workbook(
        equipment_compare_workbook(CompareWorkbookRequest(comparison=empty, base=BASE, other=OTHER))
    )

    assert list(sheets) == [CHANGES_SHEET, ONE_SIDED_SHEET, AVAILABILITY_SHEET]
    assert all(len(_table(sheet)) == 1 for sheet in sheets.values())
