# Purpose: 표준 목표 화면 값 · 주차 CSV · 가용설비 양식 · 붙여넣기 저장 · 비우기를 세션 없이 짓는다.

"""표준 목표 창구 몫(`/api/v1/views/standard-target…`).

계산 · 저장은 지금 화면(`app_pages/standard_target_capa.py`)이 부르는 함수 그대로다 — 유효 기간
(`RQ_UPEH`) · 달력 주차 · 시나리오 키 · 요약 캐시(공정 선택지 · 예외 행 수) · 주차 결과 캐시 · 로직
분석 · 양식 CSV · 설비 저장소의 `save_standard_target_availability` /
`clear_standard_target_availability`. 화면 파일은 import 하면 화면을 그려 부를 수 없어, 화면 쪽 글 ·
규칙(조회일 맞춤 · 로직 분석 식 세 줄 · 누락 알림 글 · 예외 표)은 여기 한 벌을 더 두고
`tests/test_web_standard_target.py` 가 화면 파일의 같은 함수 · 상수와 묶는다(static_capa_view 와
같은 결 — 보일 값 떼기 m3 가 정해지면 한 벌로 합친다).

**화면 값(결정 7).** 조회일 둘 · 공정 필터 · 상세 · 분류 수준 · 표시 항목은 브라우저가 들고 요청마다
싣는다. 싣지 않은 칸은 연 리비전의 프리셋 값(없으면 화면 기본값)이다 — 지금 리비전을 불러올 때
`apply_pending_scenario_preset` 이 여섯 칸을 세션에 맞추는 것과 같은 출발점. 응답 `view.preset` 에
그 리비전의 여섯 칸을 실어, 리비전 저장(사이드바 — 이 갈래 밖)이 프리셋 **전부**를 실을 수 있게
한다(calc Q1 권장 가).

**공용 공정(질의 `process` 여러 번 · `origin`).** 화면들이 같이 쓰는 공정은 **주차 표 · 주차 CSV
만** 좁힌다 — 카드 「공정 필터」(`processes`)가 고른 공정 안에서 걸린 공정만 셈한다(`weekly_result`
— 카드로 그 공정만 고른 때와 같은 키라, 고르지 않은 공정의 오류가 표를 막지 않는다). 카드 값 ·
공용 기본값 배지 · 프리셋 · 양식 · 로직 분석 · 빈칸 알림(ST-17)에는 닿지 않는다. 카드가 고르지
않은 공정은 걸리지 않고 「이 화면에 없음」 이다. 사이드바 「공정」 줄은 지금 앱에 짝이 없어 지문
덩이가 아니라 `view.process` 에 싣는다 — 주차 표가 선 회차에만 세우고(로직 분석 · 저장된 가용대수
없음은 이 값이 결과를 바꾸지 않는다), 본문이 멈춘 회차에는 잠긴 줄이다.

**쓰기.** 붙여넣기 적용 · 입력 초기화는 등급 `target.availability`(관리자부터)를 서버가 먼저 보고,
저장소 벽(`@audited` 바닥 동작)이 한 번 더 본다. 두 번 누름 막이(지금 세대 칸)는 요청마다 멱등
키로 바꿨다 — 같은 키 · 같은 글이면 쓰지 않고 든 결과를 다시 낸다. 겹친 저장 대조는 지금처럼
없다(calc 11-2 — 잠금 설계 목록).

계산 함수 import 는 함수 안에 둔다(`calc_entry` 머리말 — Streamlit 몫).
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from calendar import monthrange
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from math import isfinite
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from capa_simulation.api import calc_entry, read_gate
from capa_simulation.api.shared_process_row import applied
from capa_simulation.api.write_gate import grade_refusal

if TYPE_CHECKING:
    import pandas as pd
    from starlette.routing import Route

VIEW: Final = "standard_target_capa"
TITLE: Final = "표준 목표"
API_VIEW: Final = "standard-target"
ERROR_CODE: Final = "ST-20"
CARD_LABEL: Final = "표준 목표 조건"
CARD_ICON: Final = "tune"
PAGE_SIZE: Final = 80
# ---- 화면 글 · 규칙 — `app_pages/standard_target_capa.py` 와 같은 값(시험이 묶는다).
DETAIL_LEVEL_LABELS: Final[Mapping[str, str]] = {
    "제품정보": "제품",
    "Stack": "제품 · Stack",
    "WF 구분": "제품 · Stack · WF 속성",
}
OUTPUT_METRICS: Final[Mapping[str, int]] = {
    "일 표준 가능량": 0,
    "대당 일 Capa": 2,
    "가용대수": 1,
}
OUTPUT_OPTIONS: Final = (*OUTPUT_METRICS, "로직 분석")
OUTPUT_METRIC_HELP: Final = (
    "표시 항목 — 결과 상자에 볼 것입니다. 일 표준 가능량 · 대당 일 Capa · 가용대수는 주차 표, "
    "로직 분석은 한 건의 산출 근거입니다. 늘 하나가 골라져 있습니다."
)
CONTRIBUTION_TABLE_MAX_HEIGHT_PX: Final = 520
CONTRIBUTION_TABLE_CONTENT_ROWS: Final = 15
AVAILABILITY_BASED_METRICS: Final = frozenset({"일 표준 가능량", "가용대수"})
LOGIC_EMPTY: Final = "산출 근거를 그릴 한 건이 아직 없습니다."
AVAILABILITY_EMPTY: Final = "저장된 주차별 가용대수가 없습니다."
MISSING_LIST_TITLE: Final = "누락 공정·주차"
MISSING_PROCESS_HELP: Final = (
    "화면 표시명입니다 — 붙여넣기에는 「가용설비 붙여넣기」 창 양식의 원본 공정명을 씁니다."
)
PASTE_OPENING: Final = (
    "값을 적은 공정·Weeknum 만 덮어쓰며 되돌릴 수 없습니다 — 양식에는 지금 저장된 가용대수가 "
    "채워져 있고, 가용대수를 비운 칸은 저장된 값(없으면 미설정)을 그대로 둡니다. 0 을 적으면 "
    "「0 대」로 저장되고, 설비 DB 에 최신본 하나만 남아 이전 값으로 되돌릴 수 없습니다."
)
CLEAR_OPENING: Final = (
    "저장된 주차별 가용설비를 모든 공정·모든 주차 지우며 되돌릴 수 없습니다 — 지금 공정 "
    "필터·기간 밖의 값도 함께 지워지고, 양식은 필터·기간 안의 행만 실으므로 그 밖의 값은 "
    "되살릴 수 없습니다."
)
CLEAR_CONFIRM_HELP: Final = "지우는 것을 확인하면 누를 수 있습니다."
CLEAR_LOCKED_HELP: Final = "지울 저장값이 없습니다."
# 고르는 일곱 칸 — (소요대수 칸, 화면 이름표). 차례가 곧 사슬이다(`_render_logic_analysis`).
LOGIC_FIELDS: Final[tuple[tuple[str, str], ...]] = (
    ("Weeknum", "Weeknum"),
    ("공정", "공정"),
    ("소요기준", "소요기준"),
    ("양산구분", "양산"),
    ("제품정보", "제품"),
    ("Stack", "Stack"),
    ("WF 구분", "WF 속성"),
)
# ---- 화면 글(위젯 이름표 · 단추) — 화면 파일의 위젯 인자 글과 같다.
DATE_LABEL: Final = "조회일"
FILTER_LABEL: Final = "공정 필터"
FILTER_PLACEHOLDER: Final = "미선택 시 전체 공정"
# 공정을 고르는 곳이 둘이라(사이드바 「공정」 = 지금 보기만, 카드 = 리비전에 저장) 카드 이름 줄 끝
# 풍선이 가른다 — 새 화면만의 글이다.
FILTER_HELP: Final = (
    "이 화면이 셀 공정입니다. 신규 리비전을 저장하면 다음 공용 기본값이 됩니다. "
    "조회 조건의 「공정」 은 여러 화면이 같이 쓰는 거름입니다 — 여기서 고른 공정 안에서 "
    "주차 표 · CSV 만 좁히고 저장되지 않습니다."
)
RESTORE_LABEL: Final = "공용 기본값으로 복원"
DETAIL_LABEL: Final = "상세"
LEVEL_LABEL: Final = "제품 분류 수준"
PKG_LABEL: Final = "PKG 기준"
OUTPUT_LABEL: Final = "표시 항목"
PASTE_LABEL: Final = "가용설비 붙여넣기"
CLEAR_CONFIRM_LABEL: Final = "지우는 것을 확인합니다."
PASTE_TEXT_LABEL: Final = "가용설비 표 붙여넣기"
PASTE_APPLY_LABEL: Final = "붙여넣기 적용"
PASTE_EMPTY_TEXT: Final = "적용할 가용설비 표를 Excel에서 복사해 붙여넣으세요."
PASTE_SAVED_TEXT: Final = "주차별 가용설비 최신본을 저장했습니다. 서버를 재시작해도 유지됩니다."
CLEARED_TEXT: Final = "주차별 가용설비 입력을 비웠습니다."
# 두 쓰기(붙여넣기 적용 · 입력 초기화)는 본문 열쇠가 거름이다(`ONCE` — 장부 `KEY_AND_TEXT`). 열쇠
# 없는 요청은 거르지 못하므로 쓰지 않는다 — 화면은 창을 연 세대마다 열쇠 하나를 싣는다.
KEY_MISSING_TEXT: Final = "요청 열쇠가 없어 저장하지 않았습니다. 창을 닫았다 다시 열어 누르세요."
EXCEPTIONS_LABEL: Final = "예외 처리 공정"
CONTRIBUTION_HEADING: Final = "제품·WF 속성별 Mix 산출 근거"
CONTRIBUTION_CAPTION: Final = "`●` 선택한 분류"
LOGIC_HEADING: Final = "일 표준 가능량 로직 분석"
RESULT_HEADING: Final = "선택 결과"
UPEH_EMPTY_MESSAGE: Final = "선택 범위에 표준 목표 기준정보가 없습니다."
PASTE_ACTION: Final = "target.availability"


class ViewError(Exception):
    """요청을 읽을 수 없다 — 창구가 상태 코드 · 짧은 글로 낸다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 요청 값
@dataclass(frozen=True)
class Params:
    """브라우저가 싣는 화면 값. None 은 「싣지 않음」 — 리비전 프리셋(없으면 화면 기본값)."""

    start: date | None = None
    end: date | None = None
    processes: tuple[str, ...] | None = None
    metric: str | None = None
    detail: bool | None = None
    level: str | None = None
    pkg: bool = False
    page: int = 0
    logic: tuple[str | None, ...] = ()
    shared: tuple[str, ...] = ()
    origin: str | None = None


def _day(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return date.fromisoformat(text.strip())
    except ValueError as error:
        raise ViewError(422, "bad_date", f"날짜 꼴이 아닙니다: {text}") from error


def _flag(text: str | None) -> bool | None:
    if text is None or text == "":
        return None
    return text.strip().lower() in ("1", "true", "yes", "on")


def _texts(raw: str | None, *, allow_null: bool = False) -> tuple[Any, ...] | None:
    if raw is None:
        return None
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise ViewError(422, "bad_list", "목록 꼴이 아닙니다(JSON 배열).") from error
    if not isinstance(value, list) or not all(
        isinstance(item, str) or (allow_null and item is None) for item in value
    ):
        raise ViewError(422, "bad_list", "목록 꼴이 아닙니다(JSON 배열).")
    return tuple(value)


def parse_params(query: Mapping[str, str]) -> Params:
    """질의 칸을 화면 값으로 — 꼴 밖이면 422."""
    page_text = query.get("page") or "0"
    if not page_text.isdigit():
        raise ViewError(422, "bad_page", "쪽 번호 꼴이 아닙니다.")
    logic = _texts(query.get("logic"), allow_null=True) or ()
    several = getattr(query, "getlist", None)
    shared = several("process") if several is not None else [query.get("process")]
    return Params(
        start=_day(query.get("start")),
        end=_day(query.get("end")),
        processes=_texts(query.get("processes")),
        metric=query.get("metric") or None,
        detail=_flag(query.get("detail")),
        level=query.get("level") or None,
        pkg=bool(_flag(query.get("pkg"))),
        page=int(page_text),
        logic=tuple(logic)[: len(LOGIC_FIELDS)],
        shared=tuple(dict.fromkeys(value for value in shared if value)),
        origin=query.get("origin") or None,
    )


# --------------------------------------------------------------------------- 화면 쪽 규칙 한 벌
def first_day(month: int) -> date:
    return date(month // 100, month % 100, 1)


def last_day(month: int) -> date:
    year, month_number = divmod(month, 100)
    return date(year, month_number, monthrange(year, month_number)[1])


@dataclass(frozen=True)
class FittedDates:
    """조회일 두 칸을 조회기간 안으로 맞춘 값과 맞춘 사실 글(`_fit_dates_to_period` 규칙)."""

    start: date
    end: date
    notes: tuple[str, ...]


def fit_dates(wanted: tuple[date, date], lower: date, upper: date) -> FittedDates:
    """브라우저가 든 값(사용자 · 프리셋 값)을 범위 안으로. 맞춰 달라졌으면 알림 글 한 줄.

    지금 화면은 맞추기 전 값을 곁 칸(`standard_target_dates_before_fit`)에 두고 넓히면 되살린다.
    새 화면은 브라우저가 원래 값을 그대로 들고 요청마다 싣으므로, 넓히면 맞춘 값이 아니라 원래
    값으로 돌아온다(같은 동작). 같은 맞춤을 다시 알리지 않는 일은 알림 id(맞추기 전 · 뒤 값의
    지문)가 맡는다."""
    fitted = (min(max(wanted[0], lower), upper), min(max(wanted[1], lower), upper))
    notes: list[str] = []
    if fitted != wanted:
        notes.append(
            f"조회일이 현재 조회기간 밖이라 {lower:%Y-%m-%d} ~ {upper:%Y-%m-%d} 안으로 맞췄습니다."
        )
    start, end = fitted
    if start > end:
        end = start
        notes.append("시작일이 종료일보다 늦어 종료일을 시작일에 맞췄습니다.")
    return FittedDates(start, end, tuple(notes))


def format_metric(value: object, decimal_places: int = 2) -> str:
    """`_format_metric` 와 같다."""
    import pandas as pd

    numeric = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(numeric) or not isfinite(float(numeric)):
        return "-"
    return f"{float(numeric):,.{decimal_places}f}"


def _operand_text(value: object, base_places: int, extra: int) -> str:
    text = format_metric(value, base_places + extra)
    if extra == 0 or text == "-":
        return text
    whole, fraction = text.split(".")
    return f"{whole}.{fraction.rstrip('0').ljust(base_places, '0')}"


def _recomputed(texts: tuple[str, str], *, multiply: bool) -> str | None:
    try:
        left, right = (Decimal(text.replace(",", "")) for text in texts)
        value = left * right if multiply else left / right
    except (InvalidOperation, ZeroDivisionError):
        return None
    return f"{value:,.2f}"


def formula_line(
    left: object,
    right: object,
    result: object,
    *,
    multiply: bool,
    left_places: int = 2,
    right_places: int = 2,
) -> str:
    """`_formula_line` 와 같다 — 적힌 인수로 다시 셈해도 적힌 결과가 나오게 자릿수를 고른다."""
    from capa_simulation.components.formula_text import EQUALS, consistent_places

    shown = format_metric(result)
    bases: tuple[int, ...] = (left_places, right_places)

    def texts(places: Sequence[int]) -> tuple[str, str]:
        return (
            _operand_text(left, left_places, places[0] - left_places),
            _operand_text(right, right_places, places[1] - right_places),
        )

    if "-" in (*texts(bases), shown):
        places, sign = bases, EQUALS
    else:
        places, sign = consistent_places(
            lambda chosen: _recomputed(texts(chosen), multiply=multiply), shown, bases
        )
    left_text, right_text = texts(places)
    operator = "×" if multiply else "÷"
    return f"                 = {left_text} {operator} {right_text} {sign} {shown}"


def logic_formula_text(row: Any) -> str:
    """`logic_formula_text` 와 같다 — 로직 분석 식 세 줄."""
    return "\n".join(
        (
            "공정별 대당 Capa = 원수요 부하량 합 ÷ STEP 소요대수 합",
            formula_line(
                row["원수요_부하량"], row["STEP_소요대수"], row["공정 유효 Capa"], multiply=False
            ),
            "대당 일 Capa     = 공정별 대당 Capa ÷ RUN_DAY",
            formula_line(
                row["공정 유효 Capa"],
                row["RUN_DAY"],
                row["대당 일 Capa"],
                multiply=False,
                right_places=1,
            ),
            "일 표준 가능량   = 대당 일 Capa × 가용대수",
            formula_line(
                row["대당 일 Capa"],
                row["가용대수"],
                row["일 표준 가능량"],
                multiply=True,
                right_places=1,
            ),
        )
    )


def exception_process_help(excluded_row_count: int) -> str:
    """`exception_process_help` 와 같다."""
    return f"현재 조회범위 제외 행: {excluded_row_count:,}"


def _ordered_text_options(values: pd.Series) -> list[str]:
    normalized = values.astype("string").str.strip().dropna()
    normalized = normalized.loc[normalized.ne("")]
    return [str(item) for item in normalized.drop_duplicates().astype(str).tolist()]


def missing_note_texts(count: int, *, carried: bool) -> tuple[str, str]:
    """`report_missing_availability` 의 짧은 글 · 전문(조건이 있을 때)."""
    from capa_simulation.components.state_alerts import ALARM_ROW_PLACE, alarm_table_place

    page_place = f"결과 상자 안 「{MISSING_LIST_TITLE} 확인」"
    text = (
        f"가용대수가 없는 공정·주차 {count:,}건 — 결과 빈칸. 목록: "
        f"{ALARM_ROW_PLACE if carried else page_place}"
    )
    full = (
        f"선택 범위의 공정·주차 중 {count:,}건에 가용대수가 없어 결과를 빈칸으로 "
        "표시합니다. 목록은 "
        + (alarm_table_place(MISSING_LIST_TITLE) if carried else page_place)
        + " 이고, 「표시 항목」 줄 오른쪽 끝 「가용설비 붙여넣기」로"
        " 그 공정·주차의 가용설비를 넣으면 채워집니다."
    )
    return text, full


# --------------------------------------------------------------------------- 칸 짓기
def _scope(
    source: calc_entry.CalcSource, dates: tuple[date, date]
) -> tuple[dict[str, object], str]:
    """`state_alerts.simulation_scope(dates=)` 와 같은 범위 — 이름표는 입구 값."""
    from capa_simulation.components.state_alerts import UNSAVED_LABEL
    from capa_simulation.scenario_state import is_pristine_content_token

    token = source.content_token
    parts = [f"{source.scenario_name} · r{source.revision_no}"]
    if not is_pristine_content_token(token):
        parts.append(UNSAVED_LABEL)
    parts.append(f"{dates[0]:%y.%m.%d}–{dates[1]:%y.%m.%d}")
    return {"token": token, "dates": [dates[0].isoformat(), dates[1].isoformat()]}, " · ".join(
        parts
    )


def _file_name(source: calc_entry.CalcSource, name: str) -> str:
    """`edited_file_name` 과 같다 — 세션 칸 대신 계산 대상의 내용 토큰으로 가른다."""
    from capa_simulation.components.edit_file_tail import with_unsaved_tail
    from capa_simulation.scenario_state import is_pristine_content_token

    return name if is_pristine_content_token(source.content_token) else with_unsaved_tail(name)


def _paged(note: dict[str, Any]) -> dict[str, Any]:
    note["page"], note["href"] = TITLE, VIEW
    return note


_CODE_SPAN: Final = re.compile(r"`[^`]*`")
_SPAN_BACKSLASH: Final = re.compile(r"\\(?!~)")


def _plain_text(markdown: str) -> str:
    """알림 글(마크다운)을 알림창 · Alarm 의 평문으로 — `alerts.plain_text` 와 같되 코드 칸(`…`) 안
    역슬래시는 물결표 막음(`\\~`)만 빼고 글자 그대로 둔다.

    마크다운은 코드 칸 안의 역슬래시를 막음으로 읽지 않는다. `alerts.plain_text` 는 코드 칸 표지를
    먼저 걷고 막음(`\\_` 따위)을 풀어, DB 오류 글의 파일 칸(`bootstrap_error_message` 의 「파일:
    `D:\\a\\_temp\\…`」)에서 Windows 경로의 `\\_` 를 `_` 로 먹는다. 그래서 코드 칸 안
    역슬래시를 두 겹으로 넘겨 그 풀기가 하나로 되돌리게 한다. `\\~` 만은 한 겹 그대로 넘겨 `~` 로
    풀리게 한다 — 예외 글은 코드 칸 안까지 물결표를 막아 오므로(`markdown_safe_tildes`), 거절
    글이 사용자가 친 값을 코드 칸째 되풀이하면(붙여넣기 「`A~B`」) 두 겹으로 넘긴 `\\~` 는 친 적
    없는 역슬래시로 남는다. 막음과 가릴 수 없는 날 `\\~`(`~` 로 시작하는 폴더)도 `~` 로 읽힌다 —
    `alerts.plain_text` 와 같다. 코드 칸에 막음 아닌 역슬래시가 없는 글은 `alerts.plain_text` 와
    같은 평문이다."""
    from capa_simulation import alerts

    return alerts.plain_text(
        _CODE_SPAN.sub(lambda span: _SPAN_BACKSLASH.sub(r"\\\\", span.group(0)), markdown)
    )


def event_note(
    code: str, text: str, *, flash: str, origin: str = "", alert_id: str | None = None
) -> dict[str, Any]:
    """`alerts.event_note` 와 같은 칸의 사건 알림 — 세션 칸을 읽지 않는다(화면 · 주소는 이 화면).

    `alerts.event_note` 는 머리를 지을 때 지금 화면을 세션 칸에서 읽는다(`current_page`). 실행 문맥
    없는 서버에서 그 칸은 모든 요청이 함께 쓰는 모의 칸이라 닿지 않는다(D5). 평문은 코드 칸 안
    경로를 그대로 둔다(`_plain_text`)."""
    from capa_simulation import alerts

    entry = alerts.spec(code)
    plain = _plain_text(text)
    note: dict[str, Any] = {
        "code": code,
        "kind": entry.kind,
        "level": entry.level,
        "short": alerts.short_text(plain),
        "full": plain,
        "id": alert_id or alerts.new_id(),
        "flash": flash,
    }
    if origin:
        note["origin"] = origin
    return _paged(note)


def _error_note(message: str, *, text: str | None = None, goto: Any = None) -> dict[str, Any]:
    from capa_simulation.components.data_error_mark import data_error_note

    note = dict(data_error_note(message, code=ERROR_CODE, text=text, goto=goto))
    if not note.get("page"):
        _paged(note)
    return note


def _error_block(message: str) -> dict[str, Any]:
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.page_bootstrap import empty_state

    state = empty_state(message)
    return {
        "code": ERROR_CODE,
        "message": message,
        "mark": None if state is not None else MARK_LABEL,
        "next": None if state is not None else MARK_NEXT,
        "line": None if state is None else state.line,
    }


def _option_list(values: Sequence[str], label_of: Callable[[str], str]) -> list[dict[str, str]]:
    return [{"value": value, "label": str(label_of(value))} for value in values]


def month_table(
    data: pd.DataFrame,
    *,
    classification_columns: list[str],
    decimal_places: int,
    value_labels: Mapping[str, Mapping[str, str]] | None,
    page: int,
) -> dict[str, Any]:
    """주차 표 한 쪽 — 지금 `render_hierarchical_monthly_table` 이 Plotly 표 쌍에 싣는 글 그대로.

    분류 칸 글(반복 접두 비움 · 표시명) · 묶음 차례(줄무늬) · 묶음 경계(어느 분류 칸에서 바뀌나 —
    선 굵기) · 칸 폭(px, 지금 셈) · 값 글(0 · 빈칸은 빈 글). 80줄이 넘으면 「표시 범위」 쪽을
    나눈다."""
    from capa_simulation.components.hierarchical_monthly_table import (
        _build_hierarchical_display,
        _formatted_month_values,
    )
    from capa_simulation.components.monthly_table_base import (
        COLUMN_LABELS,
        classification_widths,
        month_label,
        restore_cell_text,
    )

    month_columns = [str(c) for c in data.columns if c not in classification_columns]
    out: dict[str, Any] = {
        "columns": [
            {"name": column, "label": COLUMN_LABELS.get(column, column)}
            for column in classification_columns
        ],
        "weeks": [{"name": week, "label": month_label(week)} for week in month_columns],
        "rows": [],
        "page": None,
        "widths": [],
    }
    if data.empty or not month_columns:
        out["empty"] = "표시할 월별 데이터가 없습니다."
        return out
    total = len(data)
    if total > PAGE_SIZE:
        count = (total + PAGE_SIZE - 1) // PAGE_SIZE
        index = min(max(page, 0), count - 1)
        out["page"] = {
            "index": index,
            "options": [
                f"{i * PAGE_SIZE + 1:,}–{min((i + 1) * PAGE_SIZE, total):,}행 / {total:,}행"
                for i in range(count)
            ],
        }
        data = data.iloc[index * PAGE_SIZE : (index + 1) * PAGE_SIZE].copy()
    display = _build_hierarchical_display(data, classification_columns, value_labels)
    out["widths"] = classification_widths(
        display.classification_values, classification_columns, COLUMN_LABELS
    )
    values = _formatted_month_values(data, month_columns, decimal_places)
    boundaries = {row: column for row, column in display.group_boundaries}
    out["rows"] = [
        {
            "cells": [restore_cell_text(column[row]) for column in display.classification_values],
            "values": [column[row] for column in values],
            "group": display.top_group_indices[row],
            "boundary": boundaries.get(row),
        }
        for row in range(len(data))
    ]
    return out


def weekly_csv(
    table: pd.DataFrame, classification_columns: list[str], decimal_places: int
) -> bytes:
    """`_export_csv` 와 같은 바이트."""
    from capa_simulation.components.hierarchical_monthly_table import (
        build_hierarchical_monthly_export,
    )
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.services.excel_csv import excel_csv_bytes

    export = build_hierarchical_monthly_export(
        table,
        classification_columns=classification_columns,
        column_labels=COLUMN_LABELS,
        decimal_places=decimal_places,
    )
    return excel_csv_bytes(export)


def _frame_table(frame: pd.DataFrame, formats: Mapping[str, str] | None = None) -> dict[str, Any]:
    """작은 읽기 표 — 칸마다 {원래 값, 보일 글}. 글은 칸 설정 printf(`%.2f` 등)를 서버가 입힌다.
    표 도구 막대 CSV 는 이 프레임(지금 화면이 `st.dataframe` 에 넘기는 것)으로 짓는다."""
    import pandas as pd

    from capa_simulation.api.table_csv import offer

    shapes = formats or {}
    rows: list[list[dict[str, Any]]] = []
    for record in frame.itertuples(index=False, name=None):
        row: list[dict[str, Any]] = []
        for column, value in zip(frame.columns, record, strict=True):
            pattern = shapes.get(str(column))
            missing = value is None or (not isinstance(value, str) and bool(pd.isna(value)))
            if missing:
                row.append({"value": None, "text": ""})
            elif pattern is not None:
                row.append({"value": float(value), "text": _printf(float(value), pattern)})
            elif isinstance(value, float):
                row.append({"value": value, "text": f"{value:,}"})
            else:
                row.append(
                    {
                        "value": value if isinstance(value, (int, str)) else str(value),
                        "text": str(value),
                    }
                )
        rows.append(row)
    block = {
        "columns": [
            {
                "name": str(column),
                "label": str(column),
                "align": "right" if str(column) in shapes else "left",
            }
            for column in frame.columns
        ],
        "rows": rows,
    }
    return offer(block, frame)


def _printf(value: float, pattern: str) -> str:
    """`NumberColumn(format="%.2f%%")` 같은 printf 꼴 — 브라우저(JS toFixed)와 같은 반올림."""
    import re

    matched = re.fullmatch(r"%\.(\d+)f(%%)?", pattern)
    if matched is None:
        return str(value)
    digits = int(matched.group(1))
    text = _js_fixed(value, digits)
    return text + ("%" if matched.group(2) else "")


def _js_fixed(value: float, digits: int) -> str:
    """JS `toFixed` — 실제 이진 값에서 반은 0 에서 먼 쪽."""
    from decimal import ROUND_HALF_UP

    exact = Decimal(value)
    quantum = Decimal(1).scaleb(-digits)
    return str(exact.quantize(quantum, rounding=ROUND_HALF_UP))


# --------------------------------------------------------------------------- 한 번의 계산
@dataclass
class Opened:
    """요청 하나의 재료 — 화면 값을 푼 뒤의 값들."""

    source: calc_entry.CalcSource
    selected: tuple[int, int]
    labels: Any
    equipment_database: str
    availability: pd.DataFrame | None = None
    effective: tuple[int, int] | None = None
    dates: FittedDates | None = None
    wanted: tuple[date, date] | None = None
    bounds: tuple[date, date] | None = None
    data_months: tuple[int, int] | None = None
    scenario_key: Any = None
    run_day: pd.DataFrame | None = None
    process_options: list[str] = field(default_factory=list)
    public_default: list[str] = field(default_factory=list)
    processes: list[str] = field(default_factory=list)
    # 공용 공정 가운데 카드가 고른 공정 안에 있는 것 — 주차 표 · CSV 만 좁힌다(빈 목록 = 그대로).
    narrowed: list[str] = field(default_factory=list)
    exception_rows: int = 0
    metric: str = "일 표준 가능량"
    show_detail: bool = False
    level: str = "제품정보"
    pkg: bool = False
    stage: str = "applied"
    error: str | None = None
    error_note: dict[str, Any] | None = None


def equipment_database() -> str:
    """이 요청이 여는 설비 DB — 부를 때의 `settings.EQUIPMENT_DUCKDB_PATH`(DB 폴더가 없으면 503)."""
    from capa_simulation import settings
    from capa_simulation.api.app import database

    database()  # DB 폴더 확인(없으면 SourceError 503)
    return str(settings.EQUIPMENT_DUCKDB_PATH.resolve())


def _preset_metric(preset: Any) -> str:
    from capa_simulation.persistence.models import DEFAULT_STANDARD_TARGET_OUTPUT_METRIC

    value = getattr(preset, "standard_target_output_metric", None)
    return value if value in OUTPUT_OPTIONS else DEFAULT_STANDARD_TARGET_OUTPUT_METRIC


def _metric(params: Params, preset: Any) -> str:
    from capa_simulation.persistence.models import DEFAULT_STANDARD_TARGET_OUTPUT_METRIC

    if params.metric is None:
        return _preset_metric(preset)
    if params.metric not in OUTPUT_OPTIONS:  # 옛 「일 최대 투입 가능량」 등
        return DEFAULT_STANDARD_TARGET_OUTPUT_METRIC
    return params.metric


def _level(params: Params, preset: Any) -> str:
    from capa_simulation.persistence.models import DEFAULT_STANDARD_TARGET_DETAIL_LEVEL

    value = params.level if params.level is not None else preset.standard_target_detail_level
    return value if value in DETAIL_LEVEL_LABELS else DEFAULT_STANDARD_TARGET_DETAIL_LEVEL


def preset_values(preset: Any) -> dict[str, Any]:
    """그 리비전 프리셋의 표준 목표 여섯 칸(브라우저 출발점 · 리비전 저장에 실을 값)."""
    start = preset.standard_target_start_date
    end = preset.standard_target_end_date
    return {
        "start": None if start is None else start.isoformat(),
        "end": None if end is None else end.isoformat(),
        "processes": list(preset.standard_target_processes),
        "show_detail": bool(preset.standard_target_show_detail),
        "detail_level": str(preset.standard_target_detail_level),
        "output_metric": str(preset.standard_target_output_metric),
    }


def open_view(
    source: calc_entry.CalcSource,
    selected: tuple[int, int],
    params: Params,
    *,
    read_availability: bool = True,
) -> Opened:
    """지금 화면과 같은 차례로 화면 값을 푼다. 멈추면 `error` · `error_note` 에 ST-20.

    `read_availability` 를 끄면 저장된 가용설비를 읽지 않는다 — 붙여넣기 창 열기는 저장값을 제
    본문에서 다시 읽어 못 읽으면 그 자리에서 거절한다(지금 `_paste_dialog` 가 화면이 읽은 값을 쓰지
    않고 설비 DB 하나만 적어 거절하는 것과 같다)."""
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        bootstrap_error_message,
        calculation_stop_notice,
    )
    from capa_simulation.persistence.cache import load_global_route_load_exceptions
    from capa_simulation.persistence.equipment_cache import load_standard_target_availability
    from capa_simulation.scenario_state import scenario_month_table
    from capa_simulation.services.display_order_scopes import (
        PAGE_STANDARD_TARGET,
        TAB_TARGET_CAPACITY,
    )
    from capa_simulation.services.iso_week_calendar import build_iso_week_calendar
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.simulation_cache import (
        display_order_digest,
        get_display_ordered_values,
        get_prepared_display_order,
        get_standard_target_summary,
        scenario_cache_key,
    )
    from capa_simulation.settings import DUCKDB_PATH, EQUIPMENT_DUCKDB_PATH

    database = source.database
    labels = process_labels(database)
    opened = Opened(source, selected, labels, equipment_database())
    preset = source.preset
    active = source.active
    opened.metric = _metric(params, preset)
    opened.level = _level(params, preset)
    opened.show_detail = (
        params.detail if params.detail is not None else bool(preset.standard_target_show_detail)
    )
    opened.pkg = params.pkg
    try:
        first, last = available_month_range(active["tables"]["RQ_UPEH"], "RQ_UPEH")
        opened.data_months = (int(first), int(last))
        effective = (max(selected[0], first), min(selected[1], last))
        if effective[0] > effective[1]:
            opened.stage = "unavailable"
            raise ValueError(
                f"{UPEH_EMPTY_MESSAGE} (데이터 범위 {month_label(first)}–{month_label(last)})"
            )
        opened.effective = effective
        if read_availability:
            opened.availability = load_standard_target_availability(opened.equipment_database)
    except BOOTSTRAP_ERRORS as exc:
        message = bootstrap_error_message(exc, database_paths=(DUCKDB_PATH, EQUIPMENT_DUCKDB_PATH))
        opened.error, opened.error_note = message, _error_note(message)
        return opened
    lower, upper = first_day(effective[0]), last_day(effective[1])
    opened.bounds = (lower, upper)
    wanted = (
        params.start or preset.standard_target_start_date or lower,
        params.end or preset.standard_target_end_date or upper,
    )
    opened.wanted = wanted
    opened.dates = fit_dates(wanted, lower, upper)
    calendar = build_iso_week_calendar(opened.dates.start, opened.dates.end)
    start_month = int(calendar["생산계획년월"].min())
    end_month = int(calendar["생산계획년월"].max())
    try:
        opened.run_day = scenario_month_table(active, "RQ_RUN_DAY", start_month, end_month)  # type: ignore[arg-type]
        scenario_month_table(active, "RQ_PKG_PLAN", start_month, end_month)  # type: ignore[arg-type]
        route = load_global_route_load_exceptions(database)
        opened.scenario_key = scenario_cache_key(
            source.reference_version,
            active,
            start_month,
            end_month,
            route_exceptions=route.declaration,
        )
        try:
            summary = get_standard_target_summary(
                opened.scenario_key,
                _scenario_tables=active["tables"],
                _reference_tables=source.reference_tables,
            )
        except ValueError:
            opened.stage = "stopped"
            raise
    except BOOTSTRAP_ERRORS as exc:
        stop = calculation_stop_notice(exc, labels=labels)
        message = bootstrap_error_message(exc, labels=labels) if stop is None else stop.message
        opened.error = message
        opened.error_note = _error_note(
            message,
            text=None if stop is None else stop.text,
            goto=None if stop is None else stop.goto,
        )
        return opened
    opened.exception_rows = int(summary.exception_rows)
    display_order = get_prepared_display_order(source.reference_tables["RQ_DISPLAY_ORDER"])
    opened.process_options = get_display_ordered_values(
        summary.processes,
        display_order_digest(source.reference_tables["RQ_DISPLAY_ORDER"]),
        PAGE_STANDARD_TARGET,
        TAB_TARGET_CAPACITY,
        _display_order=display_order,
    )
    allowed = set(opened.process_options)
    opened.public_default = [p for p in preset.standard_target_processes if p in allowed]
    asked = params.processes if params.processes is not None else opened.public_default
    opened.processes = [p for p in asked if p in allowed]
    opened.narrowed = applied(params.shared, card_processes(opened))
    return opened


def card_processes(opened: Opened) -> list[str]:
    """카드 「공정 필터」 가 고른 공정(비면 전체) — 표시순서 차례. 공용 공정 줄의 선택지다."""
    chosen = set(opened.processes)
    return [p for p in opened.process_options if p in chosen] or list(opened.process_options)


# --------------------------------------------------------------------------- 덩이 · 화면 값
def _card_caption(opened: Opened) -> tuple[str, bool, dict[str, str], str]:
    effective_default = set(opened.public_default or opened.process_options)
    effective_selection = set(opened.processes or opened.process_options)
    override = effective_selection != effective_default
    default_label = (
        "전체 공정" if not opened.public_default else f"{len(opened.public_default):,}개 공정"
    )
    badge = (
        {"text": "개인 임시 변경", "color": "orange"}
        if override
        else {"text": "공용 기본값 적용", "color": "green"}
    )
    markup = f":{badge['color']}-badge[{badge['text']}] 리비전 공용 기본값 · {default_label}"
    return markup, override, badge, f"리비전 공용 기본값 · {default_label}"


def _exceptions(opened: Opened) -> dict[str, Any]:
    import pandas as pd

    from capa_simulation.api.table_csv import offer
    from capa_simulation.services.standard_target_capacity import (
        STANDARD_TARGET_DUMMY_EXCLUDED_PROCESSES,
    )

    rows = [
        [
            {"value": opened.labels.label(process), "text": str(opened.labels.label(process))},
            {"value": "WF 구분 = Dummy", "text": "WF 구분 = Dummy"},
            {
                "value": "Dummy 부하량과 STEP 소요대수를 제품 Mix 가중 분자·분모에서 제외",
                "text": "Dummy 부하량과 STEP 소요대수를 제품 Mix 가중 분자·분모에서 제외",
            },
        ]
        for process in STANDARD_TARGET_DUMMY_EXCLUDED_PROCESSES
    ]
    block = {
        "columns": [
            {
                "name": "공정",
                "label": "공정",
                "align": "left",
                "help": exception_process_help(opened.exception_rows),
            },
            {"name": "제외 대상", "label": "제외 대상", "align": "left"},
            {"name": "적용 내용", "label": "적용 내용", "align": "left"},
        ],
        "rows": rows,
        "height": "content",
    }
    # 표 도구 막대 CSV — 지금 `_render_standard_target_exceptions` 가 넘기는 프레임(같은 세 칸 ·
    # 같은 줄).
    frame = pd.DataFrame(
        [[cell["value"] for cell in row] for row in rows],
        columns=["공정", "제외 대상", "적용 내용"],
    )
    return offer(block, frame)


def _date_note(opened: Opened) -> dict[str, Any] | None:
    from capa_simulation import alerts

    if opened.dates is None or not opened.dates.notes or opened.wanted is None:
        return None
    digest = hashlib.sha256(
        json.dumps(
            [
                [d.isoformat() for d in opened.wanted],
                [opened.dates.start.isoformat(), opened.dates.end.isoformat()],
                source_token(opened),
            ]
        ).encode()
    ).hexdigest()[:16]
    return event_note(
        alerts.FLASH_CODES["warning"],
        " ".join(opened.dates.notes),
        flash="warning",
        origin="standard_target_date_fit_flash",
        alert_id=f"standard_target_date_fit:{digest}",
    )


def source_token(opened: Opened) -> str:
    return opened.source.content_token


def shared_process_view(
    opened: Opened, params: Params, kind: str, stop: Mapping[str, Any] | None
) -> dict[str, Any]:
    """사이드바 「공정」 줄(공용 공정 — 여러 개 따라감)과 그 판 글. 본문(`kind`)이 주차 표가 아닌
    회차는 줄이 없다(`row` None). 본문이 멈춘 회차(`stop` — 오류 덩이)는 공정 선택지가 있어도 잠긴
    줄이다. `options` 는 머리 칩 · 화면 탭 표지가 읽는 선택지라 줄이 없는 회차에도 싣는다(표지는
    화면 단위다)."""
    from capa_simulation.api.shared_process_row import picker_texts, process_row

    if stop is not None:
        return stopped_process_view(stop["message"])
    choices = card_processes(opened)
    row = None
    if kind == "weekly":
        row = process_row(
            choices,
            opened.labels.unique_format_func(choices) if choices else str,
            screen=TITLE,
            shared=params.shared,
            origin=params.origin,
        )
    return {"row": row, "options": choices, "picker": picker_texts()}


def stopped_process_view(message: str) -> dict[str, Any]:
    """계산이 멈춘 회차의 잠긴 「공정」 줄 — 본문 빈 상태 줄과 같은 글 또는 「계산 멈춤」."""
    from capa_simulation.api.shared_process_row import picker_texts, process_row
    from capa_simulation.page_bootstrap import stopped_field_value

    row = process_row((), screen=TITLE, stopped=stopped_field_value(message))
    return {"row": row, "options": [], "picker": picker_texts()}


def compute_view(
    source: calc_entry.CalcSource, selected: tuple[int, int], params: Params
) -> tuple[dict[str, Any], dict[str, Any]]:
    """화면 덩이(등록표 id → 자료)와 화면 값(`view`). 서지 않는 덩이는 키를 두지 않는다."""
    opened = open_view(source, selected, params)
    blocks, view = _screen(opened, params)
    # 「공정」 줄은 본문이 정해진 뒤 정한다 — 주차 계산은 공정 선택지가 선 뒤에도 멈출 수 있다.
    stop = blocks.get(f"{VIEW}/error")
    view["process"] = shared_process_view(opened, params, view["body"]["kind"], stop)
    return blocks, view


def _screen(opened: Opened, params: Params) -> tuple[dict[str, Any], dict[str, Any]]:
    """`compute_view` 의 덩이 · 화면 값 — 「공정」 줄 빼고."""
    from capa_simulation.api.react_words import INPUT_CLEAR_LABEL
    from capa_simulation.api.shell_status import conditions
    from capa_simulation.auth import request_context
    from capa_simulation.components.required_shortening_panel import PROCESS_CLEAR_LABEL

    source, selected = opened.source, opened.selected
    blocks: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    if opened.effective is not None and opened.stage == "applied":
        period: tuple[str, int, int] = ("applied", *opened.effective)
    else:
        period = (opened.stage, *selected)
    blocks[f"{VIEW}/conditions"] = conditions(source, selected, period=period)  # type: ignore[arg-type]
    view: dict[str, Any] = {
        "preset": preset_values(source.preset),
        "card": {"label": CARD_LABEL, "icon": CARD_ICON},
        "texts": _texts_block(),
    }
    notes: list[dict[str, Any]] = []
    date_note = _date_note(opened)
    if date_note is not None:
        notes.append(date_note)
    if opened.dates is not None and opened.bounds is not None:
        view["dates"] = {
            "label": DATE_LABEL,
            "start": opened.dates.start.isoformat(),
            "end": opened.dates.end.isoformat(),
            "min": opened.bounds[0].isoformat(),
            "max": opened.bounds[1].isoformat(),
        }
        if opened.data_months is not None:
            # 자료 달 범위(RQ_UPEH — 조회일 범위 끝 = 조회기간 ∩ 이 범위). 조회기간을 바꿔 다시 받는
            # 동안 화면이 새 범위 끝을 가늠해 늘어날 주차 열만 뼈대로 세운다(grid-04 · 지문 밖).
            view["data_months"] = list(opened.data_months)
    if opened.error is not None and not opened.process_options:
        # 공정 선택지 전에 멈춤 — 카드는 조회일까지만(지금 화면도 조회일 칸 뒤 `st.stop()`). 조회일
        # 앞(유효 기간 · 설비 DB)에서 멈추면 지금 화면은 카드를 만들기 전에 멈춘다 — 카드 없음.
        # 지문 카드 덩이(카드 안 보이는 글)는 두지 않는다 — 조회일 칸 하나뿐이라 글 잎이 없다.
        if opened.dates is None:
            del view["card"]
        blocks[f"{VIEW}/error"] = _error_block(opened.error)
        if opened.error_note is not None:
            notes.append(opened.error_note)
        blocks[f"{VIEW}/alerts"] = {"items": notes}
        view["body"] = {"kind": "error"}
        return blocks, view
    markup, override, badge, caption = _card_caption(opened)
    card_items = [CARD_LABEL, markup]
    if override:
        card_items.append(RESTORE_LABEL)
    blocks[f"{VIEW}/card"] = {"items": card_items}
    label_of = opened.labels.unique_format_func(opened.process_options)
    view["filter"] = {
        "label": FILTER_LABEL,
        "help": FILTER_HELP,
        "placeholder": FILTER_PLACEHOLDER,
        "options": _option_list(opened.process_options, label_of),
        "selected": opened.processes,
        "public_default": opened.public_default,
        "override": override,
        "badge": badge,
        "caption": caption,
        "restore": RESTORE_LABEL,
        "clear": PROCESS_CLEAR_LABEL,
    }
    logic_view = opened.metric == "로직 분석"
    view["output"] = {
        "label": OUTPUT_LABEL,
        "options": list(OUTPUT_OPTIONS),
        "value": opened.metric,
        "help": OUTPUT_METRIC_HELP,
    }
    view["detail"] = {"label": DETAIL_LABEL, "value": opened.show_detail, "shown": not logic_view}
    view["level"] = {
        "label": LEVEL_LABEL,
        "options": [{"value": k, "label": v} for k, v in DETAIL_LEVEL_LABELS.items()],
        "value": opened.level,
        "shown": (not logic_view) and opened.show_detail,
    }
    view["pkg"] = {
        "label": PKG_LABEL,
        "value": opened.pkg,
        "shown": opened.metric == "일 표준 가능량",
    }
    availability = opened.availability
    assert availability is not None
    can_write = request_context.screen_allowed(PASTE_ACTION)
    view["actions"] = {
        "shown": can_write,
        "paste": {"label": PASTE_LABEL, "icon": "content_paste"},
        "clear": {
            "label": INPUT_CLEAR_LABEL,
            "icon": "delete",
            "disabled": bool(availability.empty),
            "help": CLEAR_LOCKED_HELP if availability.empty else None,
        },
    }
    blocks[f"{VIEW}/exceptions"] = _exceptions(opened)
    view["exceptions"] = {"label": EXCEPTIONS_LABEL}
    if opened.error is not None:
        blocks[f"{VIEW}/error"] = _error_block(opened.error)
        if opened.error_note is not None:
            notes.append(opened.error_note)
        blocks[f"{VIEW}/alerts"] = {"items": notes}
        view["body"] = {"kind": "error"}
        return blocks, view
    if availability.empty and opened.metric in AVAILABILITY_BASED_METRICS:
        view["body"] = {
            "kind": "empty",
            "heading": f"주차별 {opened.metric}",
            "line": AVAILABILITY_EMPTY,
        }
    elif logic_view:
        view["body"] = _logic_body(opened, params, notes)
    else:
        view["body"] = _weekly_body(opened, params, blocks, notes)
    blocks[f"{VIEW}/alerts"] = {"items": notes}
    return blocks, view


def _texts_block() -> dict[str, str]:
    from capa_simulation.api.react_words import INPUT_CLEAR_LABEL

    return {
        "paste_title": PASTE_LABEL,
        "paste_opening": PASTE_OPENING,
        "paste_text_label": PASTE_TEXT_LABEL,
        "paste_apply": PASTE_APPLY_LABEL,
        "template": "CSV 양식 내려받기",
        "paste_empty_why": "표를 붙여넣으면 누를 수 있습니다.",
        "clear_title": INPUT_CLEAR_LABEL,
        "clear_opening": CLEAR_OPENING,
        "clear_confirm": CLEAR_CONFIRM_LABEL,
        "clear_confirm_help": CLEAR_CONFIRM_HELP,
        "csv": "CSV 내려받기",
        "missing_title": f"{MISSING_LIST_TITLE} 확인",
        "missing_help": MISSING_PROCESS_HELP,
    }


@dataclass(frozen=True)
class WeeklyResult:
    """주차 표 한 판 — 화면 덩이와 CSV 창구가 함께 쓴다."""

    table: pd.DataFrame
    classification_columns: list[str]
    decimal_places: int
    title: str
    file_name: str
    missing: pd.DataFrame
    missing_shown: bool


def weekly_result(opened: Opened) -> WeeklyResult:
    """지금 화면 `else:` 갈래와 같은 차례(멈추면 ValueError). 공용 공정이 걸렸으면 그 공정만
    셈한다."""
    from capa_simulation.services.display_order import apply_display_order
    from capa_simulation.services.display_order_scopes import (
        PAGE_STANDARD_TARGET,
        TAB_TARGET_CAPACITY,
    )
    from capa_simulation.services.simulation_cache import (
        get_prepared_display_order,
        get_standard_target_weekly_result,
        standard_target_weekly_cache_key,
    )
    from capa_simulation.services.standard_target_capacity import (
        PKG_EQUIVALENT_COLUMN,
        weekly_standard_target_to_wide,
    )
    from capa_simulation.services.weighted_unit_capacity import WEIGHTED_CAPACITY_HIERARCHY

    assert opened.dates is not None and opened.availability is not None
    source = opened.source
    tables = source.active["tables"]
    detail_level = opened.level if opened.show_detail else "공정"
    pkg_basis = opened.pkg and opened.metric == "일 표준 가능량"

    def calculated(processes: Sequence[str], *, pkg: bool = False) -> pd.DataFrame:
        assert opened.dates is not None and opened.availability is not None
        return get_standard_target_weekly_result(
            standard_target_weekly_cache_key(
                opened.scenario_key,
                availability=opened.availability,
                start_date=opened.dates.start,
                end_date=opened.dates.end,
                detail_level=detail_level,
                processes=processes,
            ),
            pkg=pkg,
            _scenario_tables=tables,
            _reference_tables=source.reference_tables,
            _weekly_availability=opened.availability,
        )

    drawn = opened.narrowed or opened.processes
    weekly = calculated(drawn)
    counted = weekly
    if opened.narrowed:
        # 빈칸 알림은 카드가 고른 공정으로 센다. 그 가운데 멈춘 공정이 있어 셈할 수 없으면 표에 선
        # 공정만 센다.
        with suppress(ValueError):
            counted = calculated(opened.processes)
    missing = (
        counted.loc[counted["가용대수"].isna(), ["공정", "Weeknum"]]
        .drop_duplicates()
        .reset_index(drop=True)
    )
    missing_shown = not missing.empty and opened.metric in AVAILABILITY_BASED_METRICS
    classification_columns = [
        "공정",
        "소요기준",
        *WEIGHTED_CAPACITY_HIERARCHY[1 : WEIGHTED_CAPACITY_HIERARCHY.index(detail_level) + 1],
    ]
    value_column = opened.metric
    title = opened.metric
    decimal_places = OUTPUT_METRICS[opened.metric]
    file_metric = opened.metric
    if pkg_basis:
        weekly = calculated(drawn, pkg=True)
        value_column = PKG_EQUIVALENT_COLUMN
        title = "일 표준 가능량 (PKG Kea)"
        decimal_places = 2
        file_metric = "일_표준_가능량_PKG"
    table = weekly_standard_target_to_wide(
        weekly, classification_columns, value_column=value_column
    )
    table = apply_display_order(
        table,
        get_prepared_display_order(source.reference_tables["RQ_DISPLAY_ORDER"]),
        PAGE_STANDARD_TARGET,
        TAB_TARGET_CAPACITY,
    )
    start, end = opened.dates.start, opened.dates.end
    name = _file_name(source, f"Standard_Target_Capa_{file_metric}_{start:%Y%m%d}_{end:%Y%m%d}.csv")
    return WeeklyResult(
        table, classification_columns, decimal_places, title, name, missing, missing_shown
    )


def _weekly_body(
    opened: Opened, params: Params, blocks: dict[str, Any], notes: list[dict[str, Any]]
) -> dict[str, Any]:
    from capa_simulation import alerts
    from capa_simulation.components.state_alerts import alert_table
    from capa_simulation.page_bootstrap import bootstrap_error_message

    assert opened.dates is not None
    try:
        done = weekly_result(opened)
    except ValueError as exc:
        message = bootstrap_error_message(exc)
        blocks[f"{VIEW}/error"] = _error_block(message)
        notes.append(_error_note(message))
        return {"kind": "error"}
    dates = (opened.dates.start, opened.dates.end)
    table = (
        alert_table(
            done.missing,
            title=MISSING_LIST_TITLE,
            file_name=_file_name(
                opened.source,
                f"Capa_Standard_Target_Missing_Availability_{dates[0]}_{dates[1]}.csv",
            ),
            labels=opened.labels,
            column_help={"공정": MISSING_PROCESS_HELP} if opened.labels else None,
        )
        if done.missing_shown
        else None
    )
    scope, scope_label = _scope(opened.source, dates)
    text, full = missing_note_texts(len(done.missing), carried=table is not None)
    note = alerts.state_note(
        "ST-17",
        scope=scope,
        content=sorted(
            (str(process), str(week))
            for process, week in zip(done.missing["공정"], done.missing["Weeknum"], strict=True)
        )
        if done.missing_shown
        else [],
        active=done.missing_shown,
        text=text,
        full=full,
        scope_label=scope_label,
        tables=[table],
        pageless=True,
    )
    notes.append(_paged(dict(note)))
    missing_block = None
    if done.missing_shown and table is None:
        shown = done.missing.copy()
        shown["공정"] = opened.labels.series(shown["공정"])
        missing_block = _frame_table(shown)
        if opened.labels:
            missing_block["columns"][0]["help"] = MISSING_PROCESS_HELP
    csv = weekly_csv(done.table, done.classification_columns, done.decimal_places)
    blocks[f"{VIEW}/weekly.csv"] = {"name": done.file_name, "text": csv.decode("utf-8")}
    return {
        "kind": "weekly",
        "heading": f"주차별 {done.title}",
        "csv": {"name": done.file_name},
        "missing": missing_block,
        "table": month_table(
            done.table,
            classification_columns=done.classification_columns,
            decimal_places=done.decimal_places,
            value_labels=opened.labels.value_labels(),
            page=params.page,
        ),
    }


def _logic_body(opened: Opened, params: Params, notes: list[dict[str, Any]]) -> dict[str, Any]:
    """`_render_logic_analysis` 와 같은 사슬 · 결과."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.frame_contracts import normalize_demand_basis
    from capa_simulation.services.iso_week_calendar import build_iso_week_calendar
    from capa_simulation.services.simulation_cache import get_standard_target_split
    from capa_simulation.services.standard_target_logic import (
        build_standard_target_logic_analysis,
    )

    assert opened.dates is not None and opened.availability is not None
    assert opened.run_day is not None
    body: dict[str, Any] = {"kind": "logic", "heading": LOGIC_HEADING}
    try:
        required = get_standard_target_split(
            opened.scenario_key,
            _scenario_tables=opened.source.active["tables"],
            _reference_tables=opened.source.reference_tables,
        )[0]
    except BOOTSTRAP_ERRORS as exc:
        message = bootstrap_error_message(exc)
        notes.append(_error_note(message))
        body["error"] = _error_block(message)
        return body
    if opened.processes:
        required = required.loc[required["공정"].isin(opened.processes)].reset_index(drop=True)
    process_order = opened.processes or opened.process_options
    calendar = build_iso_week_calendar(opened.dates.start, opened.dates.end)
    import pandas as pd

    source_months = pd.to_numeric(required["생산계획년월"], errors="coerce")
    available_months = set(source_months.dropna().astype("int64").tolist())
    week_options = [
        str(w)
        for w in calendar.loc[calendar["생산계획년월"].isin(available_months), "Weeknum"]
        .astype(str)
        .tolist()
    ]
    asked = list(params.logic) + [None] * (len(LOGIC_FIELDS) - len(params.logic))
    label_of = opened.labels.unique_format_func(process_order)
    chain: list[dict[str, Any]] = []
    chosen: list[str | None] = []

    def pick(index: int, options: list[str], *, labels: Callable[[str], str] = str) -> str | None:
        value = asked[index]
        value = value if value in options else None
        waits = None if index == 0 or chosen[index - 1] is not None else LOGIC_FIELDS[index - 1][1]
        chain.append(
            {
                "field": LOGIC_FIELDS[index][0],
                "label": LOGIC_FIELDS[index][1],
                "options": _option_list(options, labels),
                "value": value,
                "disabled": waits is not None,
                "help": None if waits is None else f"{waits} 칸을 먼저 고릅니다.",
                "placeholder": f"{LOGIC_FIELDS[index][1]} 선택",
            }
        )
        chosen.append(value)
        return value

    weeknum = pick(0, week_options)
    month_source = required.iloc[0:0].copy()
    if weeknum is not None:
        selected_month = int(calendar.loc[calendar["Weeknum"].eq(weeknum), "생산계획년월"].iloc[0])
        month_source = required.loc[source_months.eq(selected_month)].copy()
    source_processes = set(_ordered_text_options(month_source["공정"]))
    process = pick(1, [p for p in process_order if p in source_processes], labels=label_of)
    process_source = month_source.iloc[0:0].copy()
    if process is not None:
        process_source = month_source.loc[
            month_source["공정"].astype("string").str.strip().eq(process)
        ].copy()
    basis_values = normalize_demand_basis(process_source["소요기준"])
    basis = pick(2, _ordered_text_options(basis_values))
    frames = [process_source.iloc[0:0].copy()]
    if basis is not None:
        frames[0] = process_source.loc[basis_values.eq(basis)].copy()
    previous = frames[0]
    values: list[str | None] = []
    for index, column in ((3, "양산구분"), (4, "제품정보"), (5, "Stack"), (6, "WF 구분")):
        value = pick(index, _ordered_text_options(previous[column]))
        values.append(value)
        narrowed = previous.iloc[0:0].copy()
        if value is not None:
            narrowed = previous.loc[previous[column].astype("string").str.strip().eq(value)].copy()
        previous = narrowed
    body["chain"] = chain
    if any(value is None for value in chosen):
        body["empty"] = LOGIC_EMPTY
        return body
    production, product, stack, wf_type = (str(v) for v in values)
    try:
        target, contributions = build_standard_target_logic_analysis(
            required_equipment=required,
            run_day=opened.run_day,
            weekly_availability=opened.availability,
            weeknum=str(weeknum),
            process=str(process),
            demand_basis=str(basis),
        )
    except ValueError as exc:
        message = bootstrap_error_message(exc)
        notes.append(_error_note(message))
        body["error"] = _error_block(message)
        return body
    mask = (
        contributions["양산구분"].astype("string").str.strip().eq(production)
        & contributions["제품정보"].astype("string").str.strip().eq(product)
        & contributions["Stack"].astype("string").str.strip().eq(stack)
        & contributions["WF 구분"].astype("string").str.strip().eq(wf_type)
    )
    picked = contributions.loc[mask].reset_index(drop=True)
    if len(picked) != 1:
        message = "선택한 제품·Stack·WF 속성의 Mix 기여 행을 하나로 확정할 수 없습니다."
        notes.append(_error_note(message))
        body["error"] = _error_block(message)
        return body
    row = target.iloc[0]
    part = picked.iloc[0]
    unit = "매" if basis == "WF" else "Kea"
    body["result"] = {
        "heading": RESULT_HEADING,
        "metrics": [
            [
                {"label": f"원수요 부하량 ({unit})", "value": format_metric(row["원수요_부하량"])},
                {"label": "STEP 소요대수", "value": format_metric(row["STEP_소요대수"])},
                {"label": "공정별 대당 Capa", "value": format_metric(row["공정 유효 Capa"])},
                {"label": "RUN_DAY", "value": format_metric(row["RUN_DAY"], 1)},
            ],
            [
                {"label": "대당 일 Capa", "value": format_metric(row["대당 일 Capa"])},
                {"label": "가용대수", "value": format_metric(row["가용대수"], 1)},
                {
                    "label": f"일 표준 가능량 ({unit})",
                    "value": format_metric(row["일 표준 가능량"]),
                },
            ],
        ],
        "formula": logic_formula_text(row),
        "share": [
            {"label": "선택 분류 부하량 비중", "value": f"{float(part['부하량 비중']):.2%}"},
            {"label": "선택 분류 소요대수 비중", "value": f"{float(part['소요대수 비중']):.2%}"},
            {"label": "선택 분류 유효 Capa", "value": format_metric(part["분류 유효 Capa"])},
        ],
        "contribution_heading": CONTRIBUTION_HEADING,
        "contribution_caption": CONTRIBUTION_CAPTION,
        "contribution": _contribution_table(contributions, mask, unit),
    }
    return body


def _contribution_table(contributions: pd.DataFrame, mask: pd.Series, unit: str) -> dict[str, Any]:
    shown = contributions.copy()
    shown.insert(0, "선택", mask.map({True: "●", False: ""}))
    shown["부하량 비중"] *= 100
    shown["소요대수 비중"] *= 100
    shown = shown.rename(
        columns={
            "양산구분": "양산",
            "제품정보": "제품",
            "WF 구분": "속성",
            "원수요_부하량": f"원수요 부하량 ({unit})",
            "부하량 비중": "부하량 비중 (%)",
            "STEP_소요대수": "STEP 소요대수",
            "소요대수 비중": "소요대수 비중 (%)",
        }
    )
    order = [
        "선택",
        "양산",
        "제품",
        "Stack",
        "속성",
        f"원수요 부하량 ({unit})",
        "부하량 비중 (%)",
        "STEP 소요대수",
        "소요대수 비중 (%)",
        "분류 유효 Capa",
        "Capa 역수 기여",
    ]
    formats = {
        f"원수요 부하량 ({unit})": "%.2f",
        "부하량 비중 (%)": "%.2f%%",
        "STEP 소요대수": "%.4f",
        "소요대수 비중 (%)": "%.2f%%",
        "분류 유효 Capa": "%.2f",
        "Capa 역수 기여": "%.8f",
    }
    table = _frame_table(shown[order].reset_index(drop=True), formats)
    table["height"] = (
        "content"
        if len(shown) <= CONTRIBUTION_TABLE_CONTENT_ROWS
        else CONTRIBUTION_TABLE_MAX_HEIGHT_PX
    )
    return table


# --------------------------------------------------------------------------- 양식 · 쓰기
def template_csv(opened: Opened) -> tuple[str, bytes]:
    """붙여넣기 창 양식 — 그 순간 저장값을 다시 읽어 채운다(남의 저장을 옛 양식으로 덮지 않게)."""
    from capa_simulation.persistence.equipment_cache import load_standard_target_availability
    from capa_simulation.services.simulation_cache import (
        frame_digest,
        get_weekly_availability_template_csv,
    )

    assert opened.dates is not None
    saved = load_standard_target_availability(opened.equipment_database)
    processes = tuple(opened.processes or opened.process_options)
    start, end = opened.dates.start, opened.dates.end
    body = get_weekly_availability_template_csv(
        processes, start, end, frame_digest(saved), _saved=saved
    )
    return f"Weekly_Available_Equipment_{start:%Y%m%d}_{end:%Y%m%d}.csv", bytes(body)


class _Once:
    """멱등 키 칸 — 같은 키 · 같은 글이면 든 결과(프로세스 메모리, 최근 256개)."""

    LIMIT: Final = 256

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: OrderedDict[str, tuple[str, dict[str, Any]]] = OrderedDict()

    def get(self, key: str, fingerprint: str) -> dict[str, Any] | None:
        with self._lock:
            held = self._held.get(key)
        return held[1] if held is not None and held[0] == fingerprint else None

    def put(self, key: str, fingerprint: str, result: dict[str, Any]) -> None:
        with self._lock:
            self._held[key] = (fingerprint, result)
            self._held.move_to_end(key)
            while len(self._held) > self.LIMIT:
                self._held.popitem(last=False)

    def forget(self) -> None:
        with self._lock:
            self._held.clear()


ONCE = _Once()
_WRITE_LOCK = threading.Lock()


def _flash(code_kind: str, text: str) -> dict[str, Any]:
    from capa_simulation import alerts

    return event_note(alerts.FLASH_CODES[code_kind], text, flash=code_kind)


def _refused(text: str) -> dict[str, Any]:
    return {"ok": False, "note": _flash("error", text)}


def save_availability(opened: Opened, text: str, key: str) -> dict[str, Any]:
    """붙여넣기 적용 — 파싱(아는 공정만) → 저장소 upsert → 캐시 비움. 거절은 FL-04 사건 알림."""
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        clear_standard_target_availability_cache,
        get_equipment_repository,
    )
    from capa_simulation.services.weekly_availability_input import (
        parse_weekly_availability_clipboard,
    )
    from capa_simulation.settings import EQUIPMENT_DUCKDB_PATH

    refused = grade_refusal(PASTE_ACTION)
    if refused is not None:
        raise ViewError(403, *refused)
    if not key:
        raise ViewError(422, "key_missing", KEY_MISSING_TEXT)
    if not text.strip():
        return _refused(PASTE_EMPTY_TEXT)
    fingerprint = hashlib.sha256(f"save\x1f{text}".encode()).hexdigest()
    held = ONCE.get(key, fingerprint)
    if held is not None:
        return held
    with _WRITE_LOCK:
        held = ONCE.get(key, fingerprint)
        if held is not None:
            return held
        try:
            pasted = parse_weekly_availability_clipboard(
                text, known_processes=opened.process_options
            )
            saved = get_equipment_repository(
                opened.equipment_database
            ).save_standard_target_availability(pasted)
        except (grades.GradeDenied, grades.SignInEnded) as exc:
            raise ViewError(403, "grade", str(exc)) from exc
        except BOOTSTRAP_ERRORS as exc:
            return _refused(bootstrap_error_message(exc, database_paths=(EQUIPMENT_DUCKDB_PATH,)))
        clear_standard_target_availability_cache()
        result = {
            "ok": True,
            "rows": int(len(pasted)),
            "saved_total": int(len(saved)),
            "note": _flash("success", PASTE_SAVED_TEXT),
        }
        ONCE.put(key, fingerprint, result)
        return result


def clear_availability(opened: Opened, key: str, confirmed: bool) -> dict[str, Any]:
    """입력 초기화 — 모든 공정 · 모든 주차. 확인 체크 없이는 쓰지 않는다."""
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        clear_standard_target_availability_cache,
        get_equipment_repository,
    )
    from capa_simulation.settings import EQUIPMENT_DUCKDB_PATH

    refused = grade_refusal(PASTE_ACTION)
    if refused is not None:
        raise ViewError(403, *refused)
    if not confirmed:
        raise ViewError(422, "not_confirmed", CLEAR_CONFIRM_HELP)
    if not key:
        raise ViewError(422, "key_missing", KEY_MISSING_TEXT)
    fingerprint = "clear"
    held = ONCE.get(key, fingerprint)
    if held is not None:
        return held
    with _WRITE_LOCK:
        held = ONCE.get(key, fingerprint)
        if held is not None:
            return held
        try:
            get_equipment_repository(opened.equipment_database).clear_standard_target_availability()
        except (grades.GradeDenied, grades.SignInEnded) as exc:
            raise ViewError(403, "grade", str(exc)) from exc
        except BOOTSTRAP_ERRORS as exc:
            return _refused(bootstrap_error_message(exc, database_paths=(EQUIPMENT_DUCKDB_PATH,)))
        clear_standard_target_availability_cache()
        result = {"ok": True, "note": _flash("success", CLEARED_TEXT)}
        ONCE.put(key, fingerprint, result)
        return result


def paste_form(opened: Opened) -> dict[str, Any]:
    """붙여넣기 창을 여는 물음 — 저장값을 지금 다시 읽는다. 못 읽으면 창을 세우지 않고 FL-04."""
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import load_standard_target_availability
    from capa_simulation.settings import EQUIPMENT_DUCKDB_PATH

    if read_gate.refused(PASTE_ACTION):
        raise ViewError(403, "grade", grades.refusal_text(PASTE_ACTION))
    try:
        load_standard_target_availability(opened.equipment_database)
    except BOOTSTRAP_ERRORS as exc:
        return _refused(bootstrap_error_message(exc, database_paths=(EQUIPMENT_DUCKDB_PATH,)))
    assert opened.dates is not None
    start, end = opened.dates.start, opened.dates.end
    return {
        "ok": True,
        "template": f"Weekly_Available_Equipment_{start:%Y%m%d}_{end:%Y%m%d}.csv",
        "note": event_note(
            "PA-01", PASTE_OPENING, flash="warning", origin="standard_target_availability"
        ),
    }


def clear_form() -> dict[str, Any]:
    """초기화 창을 연 회차의 알림(PA-01)."""
    return {
        "ok": True,
        "note": event_note("PA-01", CLEAR_OPENING, flash="warning", origin="standard_target_clear"),
    }


# --------------------------------------------------------------------------- 창구
def _open(request: Request, params: Params) -> tuple[calc_entry.CalcSource, tuple[int, int]]:
    from capa_simulation.api.app import database

    query = request.query_params
    ref = calc_entry.parse_source(query.get("source"))
    source = calc_entry.open_source(database(), ref)
    return source, calc_entry.selected_period(source, query.get("from"), query.get("to"))


def _meta(request: Request, source: calc_entry.CalcSource | None, selected: Any) -> dict[str, Any]:
    from capa_simulation.api.app import served_meta

    return {
        **served_meta(),
        "period": None if selected is None else list(selected),
        "revision": None if source is None else source.revision_id,
        "source": None if source is None else source.source.text,
    }


def view_route(request: Request) -> JSONResponse:
    """표준 목표 화면 값 묶음(E07 · E08 · E09 를 한 창구로 — 화면 값이 한 덩어리라)."""
    from capa_simulation.api.app import _versions, envelope, refusal
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision
    from capa_simulation.page_bootstrap import bootstrap_error_message

    try:
        params = parse_params(request.query_params)
        try:
            source, selected = _open(request, params)
        except calc_entry.NoRevision:
            from capa_simulation.api.app import database
            from capa_simulation.api.shell_status import conditions

            chosen = calc_entry.default_period(
                request.query_params.get("from"), request.query_params.get("to")
            )
            labels = process_labels(database())
            message = bootstrap_error_message(NoActiveRevision(NO_OFFICIAL_MESSAGE), labels=labels)
            blocks = {
                f"{VIEW}/title": {"items": [TITLE]},
                f"{VIEW}/conditions": conditions(None, chosen, period=("selected", *chosen)),
                f"{VIEW}/error": _error_block(message),
                f"{VIEW}/alerts": {"items": [_error_note(message)]},
            }
            return envelope(
                {
                    "blocks": blocks,
                    "view": {
                        "body": {"kind": "error"},
                        "texts": _texts_block(),
                        "process": stopped_process_view(message),
                    },
                    "meta": _meta(request, None, chosen),
                }
            )
        blocks, view = compute_view(source, selected, params)
    except ViewError as error:
        return refusal(error.status, error.code, error.message)
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    return envelope(
        {"blocks": blocks, "view": view, "meta": _meta(request, source, selected)},
        versions=_versions(source),
    )


def _csv_response(name: str, body: bytes) -> Response:
    from urllib.parse import quote

    return Response(
        body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


def weekly_csv_route(request: Request) -> Response:
    """주차 표 CSV(E13) — 화면 표와 같은 분류 · 소수 자리, 지금 앱 내려받기와 같은 바이트."""
    from capa_simulation.api.app import refusal

    try:
        params = parse_params(request.query_params)
        source, selected = _open(request, params)
        opened = open_view(source, selected, params)
        if opened.error is not None:
            return refusal(409, "stopped", opened.error)
        if opened.metric == "로직 분석":
            return refusal(409, "no_table", "로직 분석에는 주차 표가 없습니다.")
        assert opened.availability is not None
        if opened.availability.empty and opened.metric in AVAILABILITY_BASED_METRICS:
            return refusal(409, "no_table", AVAILABILITY_EMPTY)
        try:
            done = weekly_result(opened)
        except ValueError as exc:
            return refusal(409, "stopped", str(exc))
    except (ViewError, calc_entry.SourceError) as error:
        return refusal(error.status, error.code, error.message)
    return _csv_response(
        done.file_name, weekly_csv(done.table, done.classification_columns, done.decimal_places)
    )


def template_csv_route(request: Request) -> Response:
    """붙여넣기 양식 CSV(E10) — 누르는 순간의 저장값(관리자부터)."""
    from capa_simulation.api.app import refusal
    from capa_simulation.auth import grades

    try:
        if read_gate.refused(PASTE_ACTION):
            raise ViewError(403, "grade", grades.refusal_text(PASTE_ACTION))
        params = parse_params(request.query_params)
        source, selected = _open(request, params)
        opened = open_view(source, selected, params)
        if opened.dates is None or not opened.process_options:
            return refusal(409, "stopped", opened.error or "양식을 지을 수 없습니다.")
        name, body = template_csv(opened)
    except (ViewError, calc_entry.SourceError) as error:
        return refusal(error.status, error.code, error.message)
    return _csv_response(name, body)


def _write_answer(answer: dict[str, Any]) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(answer, status=200 if answer.get("ok") else 422)


async def _body(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except ValueError as error:
        raise ViewError(422, "bad_body", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(payload, dict):
        raise ViewError(422, "bad_body", "본문이 객체가 아닙니다.")
    return payload


def _opened_for_write(request: Request, *, read_availability: bool = True) -> Opened:
    params = parse_params(request.query_params)
    source, selected = _open(request, params)
    opened = open_view(source, selected, params, read_availability=read_availability)
    if not opened.process_options:
        raise ViewError(409, "stopped", opened.error or "공정 목록을 지을 수 없습니다.")
    return opened


async def availability_save_route(request: Request) -> JSONResponse:
    """붙여넣기 적용(E11) — 본문 `{text, key}`. 화면 값(공정 · 조회일)은 질의에 싣는다."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import refusal

    try:
        payload = await _body(request)
        text = payload.get("text")
        key = str(payload.get("key") or "")[:128]
        if not isinstance(text, str):
            raise ViewError(422, "bad_body", "붙여넣은 글이 없습니다.")

        def run() -> dict[str, Any]:
            return save_availability(_opened_for_write(request), text, key)

        answer = await run_in_threadpool(run)
    except (ViewError, calc_entry.SourceError) as error:
        return refusal(error.status, error.code, error.message)
    return _write_answer(answer)


async def availability_clear_route(request: Request) -> JSONResponse:
    """입력 초기화(E12) — 본문 `{confirmed: true, key}`."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import refusal

    try:
        payload = await _body(request)
        key = str(payload.get("key") or "")[:128]
        confirmed = payload.get("confirmed") is True

        def run() -> dict[str, Any]:
            return clear_availability(_opened_for_write(request), key, confirmed)

        answer = await run_in_threadpool(run)
    except (ViewError, calc_entry.SourceError) as error:
        return refusal(error.status, error.code, error.message)
    return _write_answer(answer)


def paste_form_route(request: Request) -> JSONResponse:
    """붙여넣기 창 열기 — 저장값 다시 읽기 · 양식 이름 · 여는 알림(PA-01).

    화면 값은 저장값 없이 풀고(`read_availability=False`) 저장값은 `paste_form` 이 다시 읽는다 —
    못 읽으면 거절(FL-04 · 설비 DB 하나)도 200 답이다. 창 열기는 읽기라 거절도 열린 창의 답이고
    (지금 앱은 제목만 선 빈 팝업 틀), 4xx 로 답하면 브라우저가 리소스 오류를 콘솔에 남긴다."""
    from capa_simulation.api.app import envelope, refusal

    try:
        answer = paste_form(_opened_for_write(request, read_availability=False))
    except (ViewError, calc_entry.SourceError) as error:
        return refusal(error.status, error.code, error.message)
    return envelope(answer, status=200)


def clear_form_route(request: Request) -> JSONResponse:
    """초기화 창 열기 — 여는 알림(PA-01)만(등급은 서버가 본다)."""
    from capa_simulation.api.app import refusal
    from capa_simulation.auth import grades

    if read_gate.refused(PASTE_ACTION):
        return refusal(403, "grade", grades.refusal_text(PASTE_ACTION))
    return _write_answer(clear_form())


def routes() -> list[Route]:
    """`/api/v1` 묶음에 꽂을 경로(`api_app()` 의 `/{rest:path}` 앞)."""
    from starlette.routing import Route

    base = f"/views/{API_VIEW}"
    return [
        Route(base, view_route, methods=["GET"]),
        Route(f"{base}/weekly.csv", weekly_csv_route, methods=["GET"]),
        Route(f"{base}/template.csv", template_csv_route, methods=["GET"]),
        Route(f"{base}/availability/form", paste_form_route, methods=["GET"]),
        Route(f"{base}/availability/clear-form", clear_form_route, methods=["GET"]),
        Route(f"{base}/availability", availability_save_route, methods=["POST"]),
        Route(f"{base}/availability/clear", availability_clear_route, methods=["POST"]),
    ]
