# Purpose: 새 서버가 표 칸의 보일 글을 지금 앱 브라우저 표와 같은 규칙으로 짓는 작은 함수들을 둔다.

"""표 칸 보일 글(결정 4 — 글은 서버가 짓는다).

지금 앱의 `st.dataframe` 칸 글은 Streamlit 프런트가 칸 설정으로 입힌다. 새 화면은 글을 짓지 않고
그리기만 하므로 서버가 **같은 규칙**으로 지어 내린다.

- printf 꼴(`%.1f대` · `%d대`)은 Streamlit 이 sprintf-js 로 짓는다. `%.Nf` 는 JS `toFixed` — 이진 값
  그대로에서 반을 0 에서 먼 쪽으로 올린다(파이썬 `%` 의 짝수 반올림과 다르다 — 32.25 → 「32.3」).
  `%d` 는 `parseInt` 라 0 쪽으로 버린다(2.9 → 「2」).
- % 막대 칸(`percent_progress_column`)은 소수 둘째 자리 고정이다 — 저장소에 이미 있는 파이썬 쌍둥이
  `services.edit_grid.fixed_percent_text`(설계 규칙 UI-DAT-12)를 그대로 쓴다.
- 칸 설정이 없는 수 칸은 Streamlit `formatNumber` 기본 꼴이다(`dataframe_default_number`) —
  정수 칸은 자릿수 쉼표 없이, 실수 칸은 소수 넷째 자리에서 반올림하고 끝 0 을 뗀다(numbro
  mantissa 4 · trimMantissa — 406.33299999999997 → 「406.333」).
- 빈 값(None · NaN)은 빈 글이다(Streamlit 이 빈칸으로 그린다). 무한대도 빈 글이다.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from capa_simulation.services.edit_grid import fixed_percent_text

PERCENT_DIGITS: Final = 2


def _number(value: object) -> float | None:
    """수로 읽을 수 있는 유한한 값이면 float, 아니면 None(빈 값 · 글 · 무한대)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def js_fixed(value: float, digits: int) -> str:
    """JS `Number.prototype.toFixed(digits)` — 이진 값 그대로 반올림, 반은 0 에서 먼 쪽."""
    quantum = Decimal(1).scaleb(-digits)
    return format(Decimal(value).quantize(quantum, rounding=ROUND_HALF_UP), "f")


def fixed_unit(value: object, digits: int, unit: str) -> str:
    """`%.{digits}f{unit}` 칸 글(예 `%.1f대` → 「32.3대」). 빈 값이면 빈 글."""
    number = _number(value)
    return "" if number is None else f"{js_fixed(number, digits)}{unit}"


def integer_unit(value: object, unit: str) -> str:
    """`%d{unit}` 칸 글(예 `%d대` → 「3대」) — 0 쪽으로 버린다. 빈 값이면 빈 글. 부호는 Streamlit
    sprintf-js 규칙이다 — 음수면 버린 몫이 0 이어도 「-」(−0.25 → 「-0대」), 0 이상(−0 포함)이면
    없음."""
    number = _number(value)
    if number is None:
        return ""
    return f"{'-' if number < 0 else ''}{abs(int(number))}{unit}"


def percent(value: object) -> str:
    """% 막대 칸 글(분수 → 「96.10%」). 빈 값이면 빈 글."""
    number = _number(value)
    return "" if number is None else fixed_percent_text(number, PERCENT_DIGITS)


def dataframe_default_number(value: object) -> str:
    """칸 설정 없는 `st.dataframe` 수 칸 글 — Streamlit 프런트 `formatNumber(값)` 기본 갈래.

    정수 칸(걸음 1 → 소수 0자리)과 정수 값인 실수는 쉼표 없는 정수 글, 실수는 소수 넷째 자리(값이
    1e-4 보다 작으면 그 지수만큼)에서 JS `toFixed` 로 반올림하고 끝 0 · 점을 뗀다."""
    number = _number(value)
    if number is None:
        return ""
    if number.is_integer():
        return str(int(number))
    digits = 4 if abs(number) >= 1e-4 else abs(int(f"{number:e}".split("e")[1]))
    text = js_fixed(number, digits)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text
