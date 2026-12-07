# Purpose: 가용 시트 셈 부호 — 기준정보 ⚠ 달(원천 다른 달)에도 설비 일정 기준 가용 칸의 「≈」 가 서는지 지킨다(grid-28).

"""grid-28 sheet-sum-signs (가) — 「=」 를 단 세 묶음 모든 달에서 적힌 두 자리 수로 보유 + 대여 = 가용이거나
그 칸에 「≈」, 원천 다른 달(`view.mismatch` — 기준정보 가용 ≠ 보유 + 대여)은 Static · GAP 가용 칸 ⚠ 이고 그 둘만
「≈」 를 두지 않는다. 설비 일정 기준 줄은 기준정보와 따로 셈하는 줄이라 그 달에도 「≈」 판정을 그대로 한다.
수는 합성 리터럴(카드의 26.12 꼴 — 샘플 관측 값을 본뜸)이다."""

from __future__ import annotations

import pandas as pd

from capa_simulation.api.availability_gap_view import sheet_sum_signs
from capa_simulation.components.availability_sheet_canvas import build_availability_sheet_rows
from capa_simulation.services.availability_sheet import (
    ROW_GAP_AVAILABLE,
    ROW_SCHEDULE_AVAILABLE,
    ROW_STATIC_AVAILABLE,
    SHEET_ROWS,
    SheetView,
)

MONTHS = (202612, 202702)


def _texts() -> dict[str, list[str]]:
    static = {202612: (431.33, -25.0, 406.33), 202702: (530.33, -32.0, 497.33)}
    # 두 달 모두 설비 일정 기준 적힌 수 413.84 − 2.90 = 410.94 ≠ 410.93(반올림 차이 → 「≈」 자리).
    sched = {202612: (413.836, -2.904, 410.932), 202702: (413.836, -2.904, 410.932)}
    values: dict[int, list[float]] = {}
    for month in MONTHS:
        s_row, d_row = static[month], sched[month]
        gap_row = tuple(d - s for d, s in zip(d_row, s_row, strict=True))
        values[month] = [*s_row, *d_row, *gap_row]
    frame = pd.DataFrame(values, index=list(SHEET_ROWS), dtype="float64")
    # 27.02 만 기준정보 가용 530.33 − 32.00 ≠ 497.33(원천 다른 달 → ⚠).
    view = SheetView(months=MONTHS, values=frame, mismatch=frozenset({202702}))
    rows = build_availability_sheet_rows(view=view, process_label="전체 합계", schedule_detail="")
    sheet_sum_signs(rows, view)
    by_id = {row.row_id: row for row in rows}
    return {
        row_id: [by_id[row_id].cells[index].text for index in range(len(MONTHS))]
        for row_id in (ROW_STATIC_AVAILABLE, ROW_SCHEDULE_AVAILABLE, ROW_GAP_AVAILABLE)
    }


def test_the_schedule_row_keeps_its_approx_mark_in_a_mismatch_month() -> None:
    texts = _texts()
    assert texts[ROW_SCHEDULE_AVAILABLE] == ["≈ 410.93", "≈ 410.93"]


def test_static_and_gap_say_only_the_warning_in_a_mismatch_month() -> None:
    texts = _texts()
    assert texts[ROW_STATIC_AVAILABLE][1] == "497.33 ⚠"
    assert texts[ROW_GAP_AVAILABLE][1].endswith(" ⚠")
    assert not texts[ROW_STATIC_AVAILABLE][1].startswith("≈")
    assert not texts[ROW_GAP_AVAILABLE][1].startswith("≈")
