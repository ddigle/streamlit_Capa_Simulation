# Purpose: 새 화면 조회 조건 「공정」 줄 덩이(선택지 · 글자 · 출처 · 없는 공정)를 한 함수로 짓는다.

"""공용 공정 줄 덩이 — 표준 목표 · 「Static 대비 일정」 탭 · 필요 단축 일정이 함께 쓴다.

공용 공정 값은 브라우저가 들고(새 화면 `state/sharedProcess.ts`) 요청에 실어 보낸다. 서버는 그 화면
선택지로 걸린 공정 · 없는 공정을 가르고 글(값 칸 · 출처 · 풍선)을 짓는다 — 글 규칙은 지금 앱 값 칸
(`components/process_field.render_process_filter` · `render_process_choice`)과 같은 도움 함수다.

- `MULTI` — 여러 개 따라감. 걸린 공정 · 강조 · 출처(다른 화면에서 온 값이 걸렸을 때만)까지 정한다.
- `SINGLE` — 하나 고름. 지금 공정이 공용 값을 따라 연 것인지는 브라우저만 안다 — 강조 · 출처는
  화면이 `from` 글로 단다. `whole` 은 공정이 아닌 선택지(「전체 합계」)이고 선택지 목록에는 들지
  않는다.
- `stopped` — 계산이 멈춘 회차의 잠긴 줄(선택지 없음). 화면은 이 줄을 그린 선택지로 적지 않는다.

계산 대상 · 표시명은 부르는 쪽이 정한다. 저장 값(`0019` · 리비전 프리셋)에는 닿지 않는다.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Final

MULTI: Final = "multi"
SINGLE: Final = "single"


def applied(shared: Sequence[str], options: Sequence[str]) -> list[str]:
    """공용 값 가운데 이 화면 선택지에 있는 것 — 선택지 차례(`shared_process.applied`)."""
    held = {str(value) for value in shared}
    return [option for option in dict.fromkeys(map(str, options)) if option in held]


def process_row(
    options: Sequence[str],
    text: Callable[[object], str] = str,
    *,
    screen: str,
    mode: str = MULTI,
    shared: Sequence[str] = (),
    origin: str | None = None,
    selected: str | None = None,
    whole: str | None = None,
    stopped: str | None = None,
) -> dict[str, Any]:
    """조회 조건 패널 「공정」 줄 하나. `screen` 은 그 화면의 출처 이름(「표준 목표」 …)이다."""
    from capa_simulation.components.process_field import (
        FIELD_LABEL,
        FROM_TEXT,
        NO_PROCESS_VALUE,
        filter_value,
        first_and_rest,
        origin_status,
    )

    choices = [] if stopped is not None else list(dict.fromkeys(map(str, options)))
    hits = applied(shared, choices)
    gone = [str(value) for value in shared if str(value) not in set(choices)]
    row: dict[str, Any] = {
        "slug": "process",
        "name": FIELD_LABEL,
        "screen": screen,
        "mode": mode,
        "status": None,
        "icon": "filter_alt",
        "pending": False,
        "disabled": not choices and whole is None,
        "accent": False,
        "help": None,
        "from": FROM_TEXT,
        "options": choices,
        "texts": [text(option) for option in choices],
        "selected": [],
        "missing": gone,
    }
    if stopped is not None:
        return {**row, "value": stopped, "missing": []}
    if mode == SINGLE:
        picked = selected if selected in choices else None
        value = text(picked) if picked is not None else whole
        return {
            **row,
            "value": value if value is not None else NO_PROCESS_VALUE,
            "selected": [] if picked is None else [picked],
            "whole": whole,
        }
    status = origin_status(origin if hits and origin and origin != screen else None)
    names = [text(value) for value in hits]
    return {
        **row,
        "status": None if status is None else {"text": status},
        # 새 화면은 글 그대로 그린다(마크다운 아님) — 이름을 막지 않는다.
        "value": first_and_rest(names) if hits else filter_value((), choices, text),
        "icon": "filter_alt_off" if gone and not hits else "filter_alt",
        "accent": bool(hits),
        # 풍선 — 둘 이상 걸렸으면 전체 목록(한 줄 글에는 첫 공정만 보인다).
        "help": " · ".join(names) if len(names) >= 2 else None,
        "selected": hits,
    }


def picker_texts() -> dict[str, str]:
    """여러 개 고름 판(산출 결과와 같은 판)의 글."""
    from capa_simulation.api.calculation_result_view import PICKER_TEXTS
    from capa_simulation.components.process_field import FIELD_LABEL

    return {"title": FIELD_LABEL, "icon": "filter_alt", **PICKER_TEXTS}
