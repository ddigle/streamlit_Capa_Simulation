# Purpose: 가용 시트 셈 부호(「= 가용」 · 「≈」 · GAP ⚠)가 새 서버 그림에만 서는지 지킨다(grid-28).

"""grid-28 sheet-sum-signs (가) — 「= 가용」 만 · 「≈」 · ⚠.

세 묶음 가용 줄 이름은 「= 가용」(「+」 없음), 화면 두 자리 수로 보유 + 대여 ≠ 가용인 칸은
값 앞 「≈」, 기준정보 가용 ≠ 보유 + 대여인 달은 Static · GAP 가용 칸 ⚠. 덧칠은 새 서버 시트
그림(api)만 — 지금 앱 그림 함수 · 시트 CSV 「항목」 · 근거 카드 제목은 그대로다. 수는 합성
예(카드의 26.12 꼴 — 샘플 관측 값을 본뜬 리터럴)다.
"""

from __future__ import annotations

import io
import json
from typing import Any
from urllib.parse import urlencode

import pandas as pd
from asgi_driver import http
from test_web_availability_gap import G, _get, app, folder  # noqa: F401 — 픽스처를 이 모듈에 들인다

from capa_simulation.api.availability_gap_view import (
    SHEET_SUM_LABEL,
    sheet_sum_signs,
    signed_sheet_canvas,
)
from capa_simulation.components.availability_sheet_canvas import (
    build_availability_sheet_canvas,
    build_availability_sheet_rows,
    sheet_value_text,
)
from capa_simulation.components.formula_text import written_total
from capa_simulation.services.availability_sheet import (
    GAP_ROWS,
    ROW_GAP_AVAILABLE,
    ROW_ITEMS,
    ROW_SCHEDULE_AVAILABLE,
    ROW_STATIC_AVAILABLE,
    SCHEDULE_ROWS,
    SHEET_ROWS,
    STATIC_ROWS,
    SheetView,
)

MONTHS = (202612, 202701, 202702)


def _view() -> SheetView:
    """26.12 — 설비 일정 기준 413.836 · −2.904 · 410.932(적힌 수 413.84 − 2.90 = 410.94 ≠
    410.93 → ≈), 27.01 — 모두 맞음, 27.02 — Static 530.33 − 32.00 ≠ 497.33(원천 다름 → ⚠)."""
    static = {
        202612: (431.33, -25.0, 406.33),
        202701: (431.33, -25.0, 406.33),
        202702: (530.33, -32.0, 497.33),
    }
    sched = {
        202612: (413.836, -2.904, 410.932),
        202701: (420.0, -3.0, 417.0),
        202702: (497.22, -2.64, 494.58),
    }
    values: dict[int, list[float]] = {}
    for month in MONTHS:
        s_row, d_row = static[month], sched[month]
        gap_row = tuple(d - s for d, s in zip(d_row, s_row, strict=True))
        values[month] = [*s_row, *d_row, *gap_row]
    frame = pd.DataFrame(values, index=list(SHEET_ROWS), dtype="float64")
    return SheetView(months=MONTHS, values=frame, mismatch=frozenset({202702}))


def _rows(view: SheetView) -> dict[str, Any]:
    rows = build_availability_sheet_rows(view=view, process_label="전체 합계", schedule_detail="")
    sheet_sum_signs(rows, view)
    return {row.row_id: row for row in rows}


def test_the_three_available_rows_say_equals_and_the_items_stay() -> None:
    rows = _rows(_view())
    assert [rows[row].label for row in (STATIC_ROWS[2], SCHEDULE_ROWS[2], GAP_ROWS[2])] == [
        SHEET_SUM_LABEL
    ] * 3
    assert SHEET_SUM_LABEL == "= 가용" and "+" not in SHEET_SUM_LABEL
    # 보유 · 대여 줄 이름 · CSV 「항목」 · 근거 카드 제목 원천(ROW_ITEMS)은 그대로.
    assert [rows[row].label for row in (*STATIC_ROWS[:2], *SCHEDULE_ROWS[:2])] == [
        ROW_ITEMS[row] for row in (*STATIC_ROWS[:2], *SCHEDULE_ROWS[:2])
    ]
    assert ROW_ITEMS[ROW_STATIC_AVAILABLE] == ROW_ITEMS[ROW_SCHEDULE_AVAILABLE] == "가용"


def test_every_equals_cell_adds_up_on_the_written_numbers_or_says_approx() -> None:
    """식 검산 그물 — 「=」 를 단 세 묶음 모든 달: 적힌 두 자리 수로 보유 + 대여 = 가용이거나 그
    칸에 「≈」, 원천 다른 달은 Static · GAP 가용 칸 ⚠(그 달은 「≈」 없음)."""
    view = _view()
    rows = _rows(view)
    for owned_id, lent_id, available_id in (STATIC_ROWS, SCHEDULE_ROWS, GAP_ROWS):
        for index, month in enumerate(MONTHS):
            text = rows[available_id].cells[index].text
            if month in view.mismatch and available_id in (ROW_STATIC_AVAILABLE, ROW_GAP_AVAILABLE):
                assert text.endswith(" ⚠") and not text.startswith("≈"), (available_id, text)
                continue
            plain = text.removeprefix("≈ ")
            total = written_total(rows[owned_id].cells[index].text, rows[lent_id].cells[index].text)
            assert total is not None
            adds_up = sheet_value_text(available_id, total) == plain
            assert adds_up != text.startswith("≈ "), (available_id, month, text)
    # 카드 예 — 설비 일정 기준 26.12 「≈ 410.93」, 27.01 은 그대로, 27.02 Static ⚠ · GAP ⚠.
    assert rows[ROW_SCHEDULE_AVAILABLE].cells[0].text == "≈ 410.93"
    assert rows[ROW_SCHEDULE_AVAILABLE].cells[1].text == "417.00"
    assert rows[ROW_STATIC_AVAILABLE].cells[2].text == "497.33 ⚠"
    assert rows[ROW_GAP_AVAILABLE].cells[2].text.endswith(" ⚠")


def test_the_page_canvas_stays_and_only_the_new_server_canvas_is_signed() -> None:
    view = _view()
    plain = build_availability_sheet_canvas(
        view=view, process_label="전체 합계", schedule_detail=""
    )
    signed = signed_sheet_canvas(
        view=view,
        process_label="전체 합계",
        schedule_detail="",
        selected=None,
        generation=0,
        scope="",
    )
    plain_labels = json.dumps(plain.labels.to_plotly_json(), ensure_ascii=False, default=str)
    signed_labels = json.dumps(signed.labels.to_plotly_json(), ensure_ascii=False, default=str)
    assert SHEET_SUM_LABEL not in plain_labels and SHEET_SUM_LABEL in signed_labels
    plain_months = json.dumps(plain.months.to_plotly_json(), ensure_ascii=False, default=str)
    signed_months = json.dumps(signed.months.to_plotly_json(), ensure_ascii=False, default=str)
    assert "≈ 410.93" not in plain_months and "≈ 410.93" in signed_months
    # 줄 id · 높이 · 그림 꼴은 같다(덧칠은 글뿐).
    assert signed.row_ids == plain.row_ids and signed.height == plain.height


def test_the_web_sheet_labels_are_signed_and_the_csv_items_stay(app: Any) -> None:  # noqa: F811
    blocks = _get(app, {"result": "분류별 내역"})
    labels = json.dumps(blocks[f"{G}.sheet.labels"], ensure_ascii=False)
    assert labels.count(SHEET_SUM_LABEL) == 3, labels.count(SHEET_SUM_LABEL)
    csv = http(
        app,
        "GET",
        "/api/v1/views/available-equipment/gap/sheet.csv?" + urlencode({"result": "분류별 내역"}),
    )
    table = pd.read_csv(io.BytesIO(csv.body), encoding="utf-8-sig")
    assert SHEET_SUM_LABEL not in set(table["항목"]) and "가용" in set(table["항목"])
