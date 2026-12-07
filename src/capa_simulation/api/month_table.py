# Purpose: 계층 월 표의 보이는 표 덩이를 지금 Plotly 표와 같은 글 · 폭으로 짓는다.

"""계층 월 표의 「보이는 표」(설계 `screens-calc.md` 3장 ⑧ · 8장, 준비 16 · 18).

지금 화면은 `components.hierarchical_monthly_table.render_hierarchical_monthly_table` 이 `go.Table`
두 벌(분류 칸 · 달 칸)을 그린다. 새 화면은 그 표를 HTML 표로 그린다(나중 결정 D3 「단순 월 표는 HTML
표」 — 권장안으로 가정). 그래서 서버가 **같은 함수로** 칸 글을 짓는다:

- 분류 칸 글 = `_build_hierarchical_display`(반복 앞머리 비우기 · 공정 표시명) → 치환 되돌림
  (`restore_cell_text` — Plotly 칸 높이 때문에 바꾼 글자는 HTML 에서는 필요 없다).
- 달 칸 글 = `_formatted_month_values`(0 · 빈 값은 빈 칸, 소수 자리 · 백분율 꼴).
- 분류 칸 폭 = `classification_widths`(글자 폭 셈 — 지금 표와 같은 px).
- 줄무늬 = 맨 앞 분류가 바뀔 때마다 오르는 묶음 번호, 묶음 경계 = (줄, 바뀐 분류 칸) — 깊을수록
  가는 선(지금 `_add_table_grid`).
- 「표시 범위」 쪽 나누기 = 지금 표의 `page_size`(줄이 넘을 때만 선다) · 그 글.

칸은 `{value, text}` 다 — `value` 는 원래 값(분류는 원본 이름, 달은 수 또는 null), `text` 는
보일 글.
지문 대조는 지금 앱이 표에 넘긴 프레임으로 같은 함수를 불러 같은 꼴을 지어 견준다
(`tests/test_fp_screen_capture.py` 의 `month_table` 갈래).

Plotly · 계산 함수 import 는 함수 안에 둔다(`calc_entry` 머리말 — Streamlit 몫).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Final, Literal

if TYPE_CHECKING:
    import pandas as pd

ValueFormat = Literal["number", "percent"]
# 지금 표의 빈 결과 글(`render_hierarchical_monthly_table`).
EMPTY_TEXT: Final = "표시할 월별 데이터가 없습니다."
# 「표시 범위」 선택지 글(`render_hierarchical_monthly_table` 의 `format_func`).
PAGE_TEXT: Final = "{first:,}–{last:,}행 / {total:,}행"


def page_text(index: int, size: int, total: int) -> str:
    """「표시 범위」 선택지 하나의 글 — 지금 표와 같다."""
    return PAGE_TEXT.format(
        first=index * size + 1, last=min((index + 1) * size, total), total=total
    )


def _number(value: Any) -> float | int | None:
    if value is None or isinstance(value, str):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return int(number) if number.is_integer() else number


def _plain(value: Any) -> Any:
    """분류 칸 원래 값 — JSON 에 실을 낱값(빈 값은 null)."""
    import pandas as pd

    if value is None:
        return None
    if not isinstance(value, str) and bool(pd.isna(value)):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def visible_month_table(
    data: pd.DataFrame,
    *,
    classification_columns: Sequence[str],
    column_labels: Mapping[str, str],
    decimal_places: int,
    value_format: ValueFormat = "number",
    value_labels: Mapping[str, Mapping[str, str]] | None = None,
    page_size: int | None = None,
    page_index: int = 0,
) -> dict[str, Any]:
    """보이는 표 덩이 — 빈 표면 `{"empty": 지금 빈 결과 글}` 만."""
    from capa_simulation.components.hierarchical_monthly_table import (
        _build_hierarchical_display,
        _formatted_month_values,
    )
    from capa_simulation.components.monthly_table_base import (
        classification_widths,
        month_label,
        restore_cell_text,
    )

    classes = list(classification_columns)
    months = [column for column in data.columns if column not in classes]
    if data.empty or not months:
        return {"empty": EMPTY_TEXT}
    total = len(data)
    page: dict[str, Any] | None = None
    if page_size is not None and page_size > 0 and total > page_size:
        count = (total + page_size - 1) // page_size
        index = min(max(int(page_index), 0), count - 1)
        page = {
            "size": page_size,
            "index": index,
            "total": total,
            "options": [page_text(i, page_size, total) for i in range(count)],
        }
        data = data.iloc[index * page_size : (index + 1) * page_size].copy()
    display = _build_hierarchical_display(data, classes, value_labels)
    widths = classification_widths(display.classification_values, classes, column_labels)
    texts = _formatted_month_values(data, months, decimal_places, value_format)
    rows: list[list[dict[str, Any]]] = []
    raw_classes = [data[column].tolist() for column in classes]
    raw_months = [data[month].tolist() for month in months]
    for row in range(len(data)):
        cells = [
            {
                "value": _plain(raw_classes[col][row]),
                "text": restore_cell_text(display.classification_values[col][row]),
            }
            for col in range(len(classes))
        ]
        cells.extend(
            {"value": _number(raw_months[col][row]), "text": texts[col][row]}
            for col in range(len(months))
        )
        rows.append(cells)
    columns = [
        {"name": str(column), "label": column_labels.get(column, column), "kind": "class"}
        for column in classes
    ] + [{"name": str(month), "label": month_label(month), "kind": "month"} for month in months]
    return {
        "columns": columns,
        "rows": rows,
        "classes": len(classes),
        "widths": widths,
        "groups": display.top_group_indices,
        "bounds": [[row, column] for row, column in display.group_boundaries],
        "format": {"decimals": decimal_places, "kind": value_format},
        "page": page,
    }


# 확보율 표 분류 칸 끝 붙박이 칸(개편 views-07 · shortfall-name (가)) — 그 줄이 처음 확보 기준
# 아래로 내려간 달. 낱말 「미달」 은 공정 고르기 판 「확보 기준 미달」 · 공정 Capa 상세 ◀▶ 와 같다.
FIRST_SHORT_LABEL: Final = "미달 첫 달"
FIRST_SHORT_KIND: Final = "first_short"
# 칸 폭(px) — 머리 글(「미달 첫 달」)과 달 글(「27.01」)이 분류 칸 글 크기로 잘리지 않는 폭.
FIRST_SHORT_PX: Final = 84


def first_short_tail(
    data: pd.DataFrame,
    *,
    classification_columns: Sequence[str],
    thresholds: Any,
    process_column: str | None = None,
) -> dict[str, Any] | None:
    """분류 칸 표 끝 붙박이 칸 「미달 첫 달」 덩이(줄은 표 덩이 줄 차례 그대로).

    값은 그 줄이 처음 확보 기준 아래로 내려간 달(판정은 공정 Capa 상세가 여는 달과 같은 한 길 —
    `process_detail_state.first_shortfall_month` · `SecurementThresholds.status`, views-22)을
    「27.01」 꼴 글로, 그런 달이 없으면 빈칸이다. 빈 표면 None. 칸 글은 표 덩이 밖 새 키라 표
    지문(칸 · 줄 · 머리)과 확보율 CSV(원본 프레임)는 그대로다. `process_column` 을 주면 그 칸에만
    갈 곳(`links` — 원본 공정 · 그 달, 빈칸은 null)을 싣는다(개편 views-08 — 누르면 공정 Capa
    상세가 그 공정 · 그 달로)."""
    from capa_simulation.process_detail_state import first_shortfall_month
    from capa_simulation.services.month_columns import month_label

    classes = list(classification_columns)
    months = [column for column in data.columns if column not in classes]
    if data.empty or not months:
        return None
    cells: list[dict[str, Any]] = []
    links: list[dict[str, Any] | None] = []
    for _index, row in data.iterrows():
        month = first_shortfall_month(
            ((int(str(column)), _number(row[column])) for column in months), thresholds
        )
        cells.append({"value": month, "text": "" if month is None else month_label(month)})
        process = _plain(row[process_column]) if process_column is not None else None
        links.append(
            None if month is None or process is None else {"process": str(process), "month": month}
        )
    out: dict[str, Any] = {
        "label": FIRST_SHORT_LABEL,
        "kind": FIRST_SHORT_KIND,
        "px": FIRST_SHORT_PX,
        "cells": cells,
    }
    if process_column is not None:
        out["links"] = links
    return out
