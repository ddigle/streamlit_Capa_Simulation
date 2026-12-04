# Purpose: 「Qual 마감 계산기」 팝업 입력으로 호기 마감 · 월 점검 결과와 보일 글을 짓는다.

"""Qual 마감 계산기 창구(설계 `api-catalog.md` E25 — 순수 계산, 쓰기 없음).

지금 화면(`components/qual_deadline_calculator.py`)은 세션 칸에 입력을 들고 회차마다
`services/qual_deadline.compute_qual_deadlines` 로 다시 계산한다. 새 판은 입력을 브라우저 화면 값이
들고(결정 7 — 닫았다 다시 열어도 · 탭을 다녀와도 남는다) 이 창구가 같은 서비스 함수로 계산 · 보일 글
(호기별 표 · 월 점검 표 · 지표 넷 · 예시 표지)을 지어 돌려준다(결정 4). 설비 DB · 시나리오는 열지
않는다 — 지금 계산기와 같이 다른 데이터와 잇지 않는다.

- `GET /views/required-shortening/qual-deadline` — 처음 여는 세션의 예시 입력(오늘은 업무 오늘)과
  그 결과. 지문 대조(`scripts/fp_api.py`)도 이 덩이를 뜬다(지금 앱은 팝업을 연 판).
- `POST /tools/qual-deadline` — `{"state": 입력, "action": "compute" | "paste" | "reset" | "clear",
  "text": 붙여넣기 글}`. `paste` 는 지금 「표에 넣기」 와 같은 규칙(`parse_pasted_months`)으로
  1월부터 갈고 원본 토스트 글을 `notice` 로 싣는다(넣은 줄이 없으면 info — 거절이 아니다).
  `reset` · `clear` 는 지금 「예시로 되돌리기」 · 「모두 비우기」 와 같은 값을 돌려준다.

칸 범위는 지금 위젯과 같다 — Cut-off 0 ~ 365, 연도 2000 ~ 2100, 오늘 2000-01-01 ~ 2100-12-31.
범위 밖 값은 받지 않는다(지금 칸이 확정하지 않는 값 — 화면이 앞 값으로 되돌린다).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

VIEW_PREFIX: Final = "required_shortening/qual"
MIN_YEAR: Final = 2000
MAX_YEAR: Final = 2100
MAX_CUTOFF_DAYS: Final = 365
ACTIONS: Final = ("compute", "paste", "reset", "clear")
# 지표 넷 — 지금 `_render_kpis` 의 이름 · 풍선 글.
KPI_HELP: Final[Mapping[str, str]] = {
    "units": "목표를 채우는 데 쓰여 Qual 마감이 나온 호기 수입니다.",
    "past": "마감이 「오늘」보다 앞선 호기 수입니다. 오늘을 비우면 세지 않습니다.",
    "short": "적은 호기를 다 써도 목표에 모자라는 달 수입니다.",
}
# 칸 머리 풍선 — 지금 표 칸 설정(`column_config` help) 글.
UNIT_COLUMN_HELP: Final[Mapping[str, str]] = {
    "그 달 기여": (
        "1 보다 작으면 그 달 구간 일부만 채우면 되는 호기입니다 — 마감이 구간 안쪽 날짜로 늦춰지고 "
        "다음 달부터 1대로 셉니다."
    ),
    "Qual 완료 마감": "이 날 Qual 을 끝내면 다음 날부터 기여합니다.",
    "메모": (
        "메모가 둘 이상 붙어 잘리면 이 머리 칸 오른쪽 경계를 끌어 넓히거나 표 오른쪽 위 내려받기로 "
        "봅니다."
    ),
}
CHECK_COLUMN_HELP: Final[Mapping[str, str]] = {
    "W/D 구간": "(앞 경계, 끝] — 앞 경계 날은 앞 달 몫입니다.",
    "기존 + 앞달 호기": "직전 달 가용대수 + 앞 달까지 쓰인 호기가 이 달에 보태는 몫입니다.",
}
RIGHT_COLUMNS: Final = frozenset({"그 달 기여", "목표", "기존 + 앞달 호기", "이 달 호기로 채움"})
# 입력 칸 글 — 지금 `_render_inputs` 의 이름표 · 풍선(화면이 그대로 그린다).
FIELDS: Final[Mapping[str, Mapping[str, str | None]]] = {
    "cutoff": {
        "label": "Cut-off (일)",
        "help": "그 공정을 끝낸 물건이 입고되기까지의 표준 납기(일)입니다. 비우면 0 입니다.",
    },
    "year": {"label": "연도", "help": None},
    "base": {
        "label": "직전 달(전년 12월) 가용대수",
        "help": "1월 앞까지 이미 있는 가용대수입니다. 비우면 0 입니다.",
    },
    "today": {"label": "오늘(지난 마감 표시용)", "help": None},
    "target": {
        "label": "목표 가용대수",
        "help": "그 달 W/D 구간 전체 기준 대수(소수 가능). 비우면 그 달은 판정하지 않습니다.",
    },
    "units": {
        "label": "신규 호기",
        "help": "그 달 목표를 채울 차례대로 적습니다 — 쉼표·띄어쓰기·줄바꿈으로 나눕니다.",
    },
}


class ToolRequestError(Exception):
    """받을 수 없는 입력 — 창구가 상태 코드 · 짧은 글로 낸다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 입력
def _number(raw: Any, name: str) -> float | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        raise ToolRequestError(
            422, f"bad_{name}", f"{FIELDS[name]['label']} 칸 값이 수가 아닙니다."
        )
    return float(raw)


def parse_state(raw: Any) -> Any:
    """화면 값 → `QualDeadlineInput`. 칸 범위 밖이면 422(지금 위젯이 확정하지 않는 값)."""
    from capa_simulation.services.qual_deadline import (
        MONTHS_PER_YEAR,
        QualDeadlineInput,
        QualMonthInput,
        parse_number,
    )

    if not isinstance(raw, Mapping):
        raise ToolRequestError(422, "bad_state", "계산기 입력은 객체입니다.")
    cutoff = _number(raw.get("cutoff"), "cutoff")
    if cutoff is not None and not (0 <= cutoff <= MAX_CUTOFF_DAYS and cutoff == int(cutoff)):
        raise ToolRequestError(422, "bad_cutoff", f"Cut-off 는 0 ~ {MAX_CUTOFF_DAYS}일 정수입니다.")
    year = _number(raw.get("year"), "year")
    if year is not None and not (MIN_YEAR <= year <= MAX_YEAR and year == int(year)):
        raise ToolRequestError(422, "bad_year", f"연도는 {MIN_YEAR} ~ {MAX_YEAR} 입니다.")
    base = _number(raw.get("base"), "base")
    today: date | None = None
    if raw.get("today"):
        try:
            today = date.fromisoformat(str(raw.get("today")))
        except ValueError as error:
            raise ToolRequestError(422, "bad_today", "오늘 꼴이 아닙니다(YYYY-MM-DD).") from error
        if not date(MIN_YEAR, 1, 1) <= today <= date(MAX_YEAR, 12, 31):
            raise ToolRequestError(422, "bad_today", f"오늘은 {MIN_YEAR} ~ {MAX_YEAR}년 안입니다.")
    months_raw = raw.get("months") or []
    if not isinstance(months_raw, Sequence) or isinstance(months_raw, str):
        raise ToolRequestError(422, "bad_months", "열두 달 입력은 목록입니다.")
    months: list[Any] = []
    for row in list(months_raw)[:MONTHS_PER_YEAR]:
        if not isinstance(row, Mapping):
            raise ToolRequestError(422, "bad_months", "달 입력은 객체입니다.")
        units = row.get("units")
        months.append(
            QualMonthInput(parse_number(row.get("target")), units if isinstance(units, str) else "")
        )
    return QualDeadlineInput(
        cutoff_days=cutoff, year=year, base_units=base, today=today, months=tuple(months)
    )


def state_of(inputs: Any) -> dict[str, Any]:
    """`QualDeadlineInput` → 화면 값(열두 달을 채운다)."""
    from capa_simulation.services.qual_deadline import MONTHS_PER_YEAR, QualMonthInput

    months = list(inputs.months[:MONTHS_PER_YEAR])
    months += [QualMonthInput()] * (MONTHS_PER_YEAR - len(months))

    def plain(value: float | None) -> float | int | None:
        if value is None:
            return None
        return int(value) if float(value).is_integer() else float(value)

    return {
        "cutoff": plain(inputs.cutoff_days),
        "year": plain(inputs.year),
        "base": None if inputs.base_units is None else float(inputs.base_units),
        "today": None if inputs.today is None else inputs.today.isoformat(),
        "months": [{"target": plain(row.target), "units": row.units_text} for row in months],
    }


# --------------------------------------------------------------------------- 결과
def _table(
    columns: Sequence[str], rows: list[tuple[str, ...]], helps: Mapping[str, str]
) -> dict[str, Any]:
    """표 덩이 — 칸마다 {원래 값, 보일 글}, 칸 머리 풍선, 표 도구 막대 CSV 칸 글(`csv_cells`).

    지금 화면은 이 줄로 지은 프레임(Styler)을 st.dataframe 에 넘겨 막대 내려받기가 그
    프레임을 낸다. 이 결과는 POST 로 받아 표 CSV 창구가 다시 부를 수 없으므로 칸 글(그
    창구와 같은 꼴 — 싸기까지)을 덩이에 싣고 화면이 보이는 칸 · 정렬 차례로 잇는다."""
    from capa_simulation.api.table_csv import cell_text

    return {
        "columns": [
            {
                "name": name,
                "label": name,
                "kind": "text",
                "align": "right" if name in RIGHT_COLUMNS else "left",
                **({"help": helps[name]} if name in helps else {}),
            }
            for name in columns
        ],
        "rows": [[{"value": cell, "text": cell} for cell in row] for row in rows],
        "height": "content",
        "csv_cells": {
            "head": [cell_text(name) for name in columns],
            "rows": [[cell_text(cell) for cell in row] for row in rows],
        },
    }


def result_blocks(inputs: Any, example_today: date) -> dict[str, Any]:
    """계산 결과 덩이 — 지표 넷 · 호기별 표(칠할 갈래) · 월 점검 표(판정 색) · 예시 표지."""
    from capa_simulation.services.qual_deadline import (
        CHECK_TABLE_COLUMNS,
        EMPTY_UNITS_MESSAGE,
        UNIT_TABLE_COLUMNS,
        check_table_rows,
        compute_qual_deadlines,
        format_day,
        format_short_day,
        is_example,
        unit_table_rows,
    )

    result = compute_qual_deadlines(inputs)
    kpis = result.kpis
    earliest = kpis.earliest_deadline
    units = unit_table_rows(result)
    checks = check_table_rows(result)
    return {
        f"{VIEW_PREFIX}.kpis": {
            "items": [
                {
                    "label": "마감 낸 호기",
                    "value": f"{kpis.unit_count}대",
                    "help": KPI_HELP["units"],
                },
                {
                    "label": "가장 이른 마감",
                    "value": format_short_day(earliest) if earliest else "—",
                    "note": format_day(earliest) if earliest else None,
                },
                {
                    "label": "이미 지난 마감",
                    "value": f"{kpis.past_count}대",
                    "tone": "critical" if kpis.past_count else "neutral",
                    "help": KPI_HELP["past"],
                },
                {
                    "label": "목표 대비 부족 달",
                    "value": f"{kpis.short_months}개월",
                    "tone": "critical" if kpis.short_months else "neutral",
                    "help": KPI_HELP["short"],
                },
            ]
        },
        f"{VIEW_PREFIX}.units": (
            {
                **_table(UNIT_TABLE_COLUMNS, [row.cells for row in units], UNIT_COLUMN_HELP),
                "marks": [
                    "leftover" if row.leftover else "past" if row.past else None for row in units
                ],
            }
            if units
            else None
        ),
        f"{VIEW_PREFIX}.units.empty": None if units else EMPTY_UNITS_MESSAGE,
        f"{VIEW_PREFIX}.checks": {
            **_table(CHECK_TABLE_COLUMNS, [row.cells for row in checks], CHECK_COLUMN_HELP),
            "tones": [row.tone for row in checks],
        },
        f"{VIEW_PREFIX}.example": is_example(inputs, example_today),
    }


def fixed_texts() -> dict[str, Any]:
    """칸 이름표 · 풍선 · 단추 · 안내 글(지금 계산기와 같은 글 — 화면이 그대로 그린다)."""
    from capa_simulation.components.qual_deadline_calculator import INTRO_TEXT
    from capa_simulation.services.qual_deadline import PASTE_HINT

    return {
        "intro": INTRO_TEXT,
        "fields": {name: dict(value) for name, value in FIELDS.items()},
        "paste": {
            "title": "엑셀에서 한 번에 붙여넣기",
            "label": "엑셀 붙여넣기 칸",
            "help": PASTE_HINT,
            "apply": "표에 넣기",
        },
        "reset": "예시로 되돌리기",
        "clear": "모두 비우기",
        "exampleBadge": "지금 값은 예시입니다",
        "headings": {
            "inputs": "입력",
            "results": "결과",
            "units": "호기별 Qual 마감",
            "checks": "월 점검",
        },
        "limits": {
            "cutoff": [0, MAX_CUTOFF_DAYS],
            "year": [MIN_YEAR, MAX_YEAR],
            "today": [f"{MIN_YEAR}-01-01", f"{MAX_YEAR}-12-31"],
        },
    }


def answer(state: Any, example_today: date, notice: dict[str, str] | None = None) -> dict[str, Any]:
    return {
        "state": state_of(state),
        "blocks": result_blocks(state, example_today),
        "notice": notice,
        "texts": fixed_texts(),
    }


def run(payload: Mapping[str, Any], example_today: date) -> dict[str, Any]:
    """`POST` 한 번 — 계산 · 붙여넣기 · 되돌리기 · 비우기."""
    from dataclasses import replace

    from capa_simulation.services.qual_deadline import (
        MONTHS_PER_YEAR,
        QualMonthInput,
        cleared_input,
        example_input,
        parse_pasted_months,
    )

    action = str(payload.get("action") or "compute")
    if action not in ACTIONS:
        raise ToolRequestError(422, "bad_action", "계산기 동작이 아닙니다.")
    if action == "reset":
        return answer(example_input(example_today), example_today)
    inputs = parse_state(payload.get("state"))
    if action == "clear":
        return answer(cleared_input(inputs), example_today)
    if action == "paste":
        # 지금 `_apply_pasted_months` — 1월부터 붙여 넣은 줄 수만큼 갈고 그 뒤 달은 둔다.
        pasted = parse_pasted_months(str(payload.get("text") or ""))
        merged = list(inputs.months) + [QualMonthInput()] * (MONTHS_PER_YEAR - len(inputs.months))
        for row, month in enumerate(pasted.months):
            merged[row] = month
        notice = {"kind": "success" if pasted.months else "info", "text": pasted.message}
        changed = replace(inputs, months=tuple(merged)) if pasted.months else inputs
        return answer(changed, example_today, notice)
    return answer(inputs, example_today)


# --------------------------------------------------------------------------- 창구
def example_route(request: Request) -> JSONResponse:
    """처음 여는 세션의 예시와 그 결과(오늘 = 업무 오늘)."""
    from capa_simulation.api.app import business_today, envelope, served_meta
    from capa_simulation.services.qual_deadline import example_input

    today = business_today()
    body = answer(example_input(today), today)
    return envelope({**body, "meta": {**served_meta(), "today": today.isoformat()}})


async def tool_route(request: Request) -> JSONResponse:
    """계산기 한 번 — 쓰기 없음."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import business_today, envelope, refusal

    raw = await request.body()
    try:
        try:
            payload = json.loads(raw) if raw else {}
        except ValueError as error:
            raise ToolRequestError(422, "bad_body", "본문이 JSON 이 아닙니다.") from error
        if not isinstance(payload, Mapping):
            raise ToolRequestError(422, "bad_body", "본문이 JSON 객체가 아닙니다.")
        today = business_today()
        body = await run_in_threadpool(run, payload, today)
    except ToolRequestError as error:
        return refusal(error.status, error.code, error.message)
    return envelope(body)


def routes() -> list[Route]:
    return [
        Route("/views/required-shortening/qual-deadline", example_route, methods=["GET"]),
        Route("/tools/qual-deadline", tool_route, methods=["POST"]),
    ]
