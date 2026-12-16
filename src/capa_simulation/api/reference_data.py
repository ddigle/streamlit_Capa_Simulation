# Purpose: 기준 정보 화면 창구(편집 표 아홉 · 적용 · 붙여넣기 · 양식 CSV · STEP)를 둔다.

"""기준 정보 화면(지금 `app_pages/reference_data.py`)의 새 서버 창구.

- **화면 값 묶음** `GET /views/reference-data[/{종류}]` — 종류(표 아홉 · `STEP`)마다 지금 화면이
  그리는 값을 지문 등록표 덩이로 싣는다: 머리 · 조회 조건 줄 · 상태 알림 · 그리드 본문(지금
  그리드 껍데기 본문 `edit_grid_payload.encode_table` 꼴 — 지문 대조의 정본) · 편집 범위 글 ·
  측정률 빈 기간 줄 ·
  큰 표 표지 · STEP 요약 표. 화면이 쓰는 칸 정의(거름 칸 · 고를 값 · 글)는 `table` 에 싣는다.
- **편집 표**는 바닥 창구(`api.grid_drafts` 의 편집본 책 `BOOK`)에 이 화면의 양식을 얹어 연다
  (`POST /reference-data/grids`). 칸 고침 · 되돌리기 · 버리기는 바닥 창구(`/grid-drafts/{번호}/…`)
  그대로다. 양식은 **서버 시나리오 편집본**(`api.scenario_edits`)의 표에서 짓는다 — 지금 앱이 세션
  활성 시나리오에서 짓는 것과 같다.
- **적용**(`POST /reference-data/grids/{번호}/apply`)은 지금 화면 `_apply_pressed` ·
  `_apply_edit` 와 같은 차례다: 고친 칸이 없으면 아무것도 하지 않고(알림 없음), 칸 오류가
  남았으면 고칠 칸 알림으로 멈추고, 아니면 양식에 초안을 덮어 표마다 행 꼴로 바꾸고 업무
  규칙(`reference_consistency`)을 본 뒤 편집본의 그 기간 행을 갈아 낀다. 저장(리비전)은 아니다.
- **붙여넣기**(`POST /reference-data/paste/{표}`)는 전체 표 계약(걸러지지 않은 양식 — 걸러진 표를
  넘기면 나머지 공정을 지운다)과 같은 하한 · 상한 · 정수 규칙으로 읽고 같은 적용 길을 탄다.
- **STEP**(`POST /reference-data/steps`)은 경로 키로 고른 STEP 을 복제 · 삭제하고 UPEH · 측정률
  두 표의  적용하지 않은 편집을 버린다(지금 화면과 같음).
- 등급: 편집본 쓰기는 등급을 보지 않는다(지금 앱과 같음 — 저장 벽은 리비전 저장 창구). 적용 알림 끝
  「신규 리비전 저장」 안내만 실제 등급으로 가른다(`with_revision_save_tail` 과 같은 규칙).

글은 지금 화면 글 그대로다 — 화면 파일(`app_pages`)은 들이지 않으므로 그 상수는 여기 옮겨 두고
`tests/test_api_reference_data.py` 가 화면 파일의 글과 맞댄다.
"""

from __future__ import annotations

import math
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import grid_drafts, scenario_edits
from capa_simulation.api.drafts import DraftHandle, DraftKey
from capa_simulation.korea_time import kst_clock
from capa_simulation.reference_grid_keys import DATASETS, DEFAULT_DATASET, EDIT_TABLES, STEP_VIEW
from capa_simulation.services import edit_grid as eg

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource
    from capa_simulation.api.scenario_edits import ScenarioEdit

VIEW: Final = "reference_data"
TITLE: Final = "기준 정보"
VIEW_PATH: Final = "reference-data"
# 공용 공정 칸의 출처 이름(지금 화면 `SCREEN`).
SCREEN: Final = "기준 정보"
PROCESS_COLUMN: Final = "공정"

# ------------------------------------------------------------------ 지금 화면 글(맞댐 시험)
REMOVED_DROPS: Final = "값이 지워진 칸 {count:,}개는 계산에서 빠집니다. "
REMOVED_RATIO: Final = "값이 지워진 칸 {count:,}개는 측정률 1.0 으로 계산합니다. "
REMOVED_UNUSED: Final = (
    "값이 지워진 칸 {count:,}개는 행을 지웠습니다 — 쓰는 UPEH 경로가 없어 계산은 그대로입니다. "
)
REMOVED_EQUIPMENT: Final = "빈칸 {count:,}개는 0 대로 저장했습니다. "
RATIO_EMPTY_TEXT: Final = "이 기간에 {label} 행이 없습니다."
RATIO_EMPTY_HELP: Final = (
    "모든 경로를 측정률 1.0 으로 계산합니다. 이 표에서는 행을 더할 수 없습니다."
)
STEP_EMPTY_TEXT: Final = "선택한 조회기간에 편집할 공정 경로 STEP이 없습니다."
STEP_EMPTY_HELP: Final = "사이드바 조회기간을 넓히면 그 기간의 경로 STEP 이 나옵니다."
STEP_DROP_HELP: Final = "편집을 남기려면 먼저 그 표의 「변경사항 적용」 을 누릅니다."
EDITOR_VALUE_HELP: Final[Mapping[str, str]] = {
    "RQ_UPEH": "Main 행은 UPEH(시간당 처리량), MI 행은 ST(분) — 한 개를 처리하는 데 드는 분입니다.",
}
EMPTY_UPEH_MESSAGE: Final = "선택 범위에 공정별 Capa 기준정보가 없습니다."
# STEP 팝업(지금 화면 `_step_dialog`)의 글 — 위젯 이름표 · 단추 · 확인 체크 · 값 줄.
STEP_TEXTS: Final[Mapping[str, str]] = {
    "open": "STEP 추가·삭제",
    "title": "STEP 추가·삭제",
    "mode": "작업",
    "add": "STEP 추가",
    "delete": "STEP 삭제",
    "route": "복제 원본 또는 삭제 대상 STEP",
    "newMcp": "신규 MCP_SEQ",
    "newStep": "신규 STEP_SEQ",
    "newMcpHint": "실제 MCP_SEQ 입력",
    "newStepHint": "실제 STEP_SEQ 입력",
    "submitAdd": "STEP 일괄 추가",
    "submitDelete": "STEP 일괄 삭제",
    "confirm": "선택한 STEP을 조회기간의 모든 연결 수요에서 삭제합니다.",
    "variants": "함께 처리하는 수요 변형(Capa Code·Customer·CS) {n}개",
    "dropped": "적용 안 한 편집 {n}개 버림 · {tables}",
    "dropHelp": STEP_DROP_HELP,
    "needConfirm": "STEP 삭제 확인이 필요합니다.",
}
STEP_SUMMARY_RENAMES: Final[Mapping[str, str]] = {
    "생산계획년월": "월",
    "Area_Name": "Area",
    "양산구분": "양산",
    "제품정보": "제품",
    "WF 구분": "속성",
}
STEP_SUMMARY_NUMBER_COLUMNS: Final = ("월", "STEP 수", "수요 변형 수")
STEP_ROUTE_EDIT_TABLES: Final = ("RQ_UPEH", "RQ_LOT_RATIO", "RQ_WF_RATIO")
PASTE_EMPTY: Final = "적용할 표를 Excel에서 복사해 붙여넣으세요."
# 「표 조건」 카드 여러 고름(지금 `column_filter` 의 `select_all=True`)이 펼친 목록 맨 위에 세우는
# Streamlit 1.63 글 — 찾기 글이 없으면 모두 담기, 있으면 맞는 것만 담기.
SELECT_ALL_LABEL: Final = "Select all"
SELECT_MATCHES_LABEL: Final = "Select {n} matches"
# 붙여넣기 창(지금 `paste_form` · `reference_csv_tools`)의 글.
PASTE_TEXTS: Final[Mapping[str, str]] = {
    "title": "Excel 붙여넣기 · {table}",
    "textLabel": "{table} 표 붙여넣기",
    "apply": "붙여넣기 적용",
    "template": "양식 내려받기",
}
# 작업 줄 단추 글(지금 `reference_grid.render_actions`).
ACTION_TEXTS: Final[Mapping[str, str]] = {
    "apply": "변경사항 적용",
    "paste": "Excel 붙여넣기",
    "discard": "편집 취소",
    "errors": "고칠 칸 {n}개",
}


@dataclass(frozen=True)
class TableRule:
    """편집 표 하나의 양식 · 적용 규칙 — 지금 화면 `TABLE_SOURCES` · `EQUIPMENT_EDITORS` ·
    `_editor` 의 한 줄."""

    table: str
    editor_key: str
    dimensions: tuple[str, ...]
    value_column: str | None
    scope_tab: str
    kind: str  # upeh · required · ratio · equipment
    removed_notice: str
    category: str | None = None

    @property
    def title(self) -> str:
        return DATASETS[self.table]

    @property
    def blank_is_zero(self) -> bool:
        return self.kind == "equipment"


def _rules() -> dict[str, TableRule]:
    from capa_simulation.services.capacity_reference_editor import PERFORMANCE_EDITOR_DIMENSIONS
    from capa_simulation.services.display_order_scopes import (
        TAB_EQUIPMENT_COUNT,
        TAB_LOT_RATIO,
        TAB_RUN_DAY,
        TAB_RUN_RATE,
        TAB_UPEH,
        TAB_VITAL,
        TAB_WF_RATIO,
    )
    from capa_simulation.services.equipment_count import EQUIPMENT_DIMENSIONS

    ratio_dims = (
        "공정",
        "Area_Name",
        "양산구분",
        "제품정보",
        "Stack",
        "CUSTOM",
        "WF 구분",
        "STEP_SEQ",
        "MCP_SEQ",
    )
    equipment = tuple(EQUIPMENT_DIMENSIONS)
    rules = [
        TableRule(
            "RQ_UPEH",
            "capa_upeh_editor",
            tuple(PERFORMANCE_EDITOR_DIMENSIONS),
            None,
            TAB_UPEH,
            "upeh",
            REMOVED_DROPS,
        ),
        TableRule(
            "RQ_EQP_OWN",
            "capa_eqp_own_editor",
            equipment,
            "설비보유",
            TAB_EQUIPMENT_COUNT,
            "equipment",
            REMOVED_EQUIPMENT,
            "보유",
        ),
        TableRule(
            "RQ_EQP_LENT",
            "capa_eqp_lent_editor",
            equipment,
            "설비대여평가",
            TAB_EQUIPMENT_COUNT,
            "equipment",
            REMOVED_EQUIPMENT,
            "대여",
        ),
        TableRule(
            "RQ_EQP_AVBL",
            "capa_eqp_avbl_editor",
            equipment,
            "가용대수",
            TAB_EQUIPMENT_COUNT,
            "equipment",
            REMOVED_EQUIPMENT,
            "가용",
        ),
        TableRule(
            "RQ_RUN_RATE",
            "capa_run_rate_editor",
            ("공정", "양산구분"),
            "CAPA_RUN_RATE",
            TAB_RUN_RATE,
            "required",
            REMOVED_UNUSED,
        ),
        TableRule(
            "RQ_VITAL",
            "capa_vital_editor",
            ("공정", "양산구분"),
            "편중률",
            TAB_VITAL,
            "required",
            REMOVED_UNUSED,
        ),
        TableRule(
            "RQ_RUN_DAY",
            "capa_run_day_editor",
            ("공정",),
            "RUN_DAY",
            TAB_RUN_DAY,
            "required",
            REMOVED_UNUSED,
        ),
        TableRule(
            "RQ_LOT_RATIO",
            "capa_lot_ratio_editor",
            ratio_dims,
            "Lot 측정률",
            TAB_LOT_RATIO,
            "ratio",
            REMOVED_RATIO,
        ),
        TableRule(
            "RQ_WF_RATIO",
            "capa_wf_ratio_editor",
            ratio_dims,
            "WF측정률",
            TAB_WF_RATIO,
            "ratio",
            REMOVED_RATIO,
        ),
    ]
    return {rule.table: rule for rule in rules}


_RULES: dict[str, TableRule] = {}


def rules() -> dict[str, TableRule]:
    """표 규칙(처음 부를 때 짓는다 — 서비스 상수를 들이므로)."""
    if not _RULES:
        _RULES.update(_rules())
    return _RULES


# 값 칸의 표시 · 다듬기 규칙 — 지금 `components.reference_grid.GRID_FORMATS` 와 같다(시험이 맞댄다 —
# 그 모듈은 Streamlit 화면 조각이라 들이지 않는다).
GRID_FORMATS: Final[Mapping[str, eg.ValueFormat]] = {
    "RQ_UPEH": eg.ValueFormat("sig", 6),
    "RQ_RUN_RATE": eg.ValueFormat("percent", 2, max_value=1.0),
    "RQ_VITAL": eg.ValueFormat("percent", 2),
    "RQ_RUN_DAY": eg.ValueFormat("fixed", 0, integer=True),
    "RQ_EQP_OWN": eg.ValueFormat("fixed", 2, blank_zero=True),
    "RQ_EQP_LENT": eg.ValueFormat("fixed", 2, blank_zero=True),
    "RQ_EQP_AVBL": eg.ValueFormat("fixed", 2, blank_zero=True),
    "RQ_LOT_RATIO": eg.ValueFormat("percent", 2, max_value=1.0),
    "RQ_WF_RATIO": eg.ValueFormat("percent", 2, max_value=1.0),
}
# 큰 표 상한 — 지금 `reference_grid.CAP_*` 와 같다(시험이 맞댄다).
CAP_CELLS: Final = 300_000
CAP_BYTES: Final = 400_000
CAP_ROWS: Final = 1_000


class ReferenceError(Exception):
    """창구가 그대로 상태 코드 · 짧은 글로 내는 거절."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# ------------------------------------------------------------------ 문맥


@dataclass
class Context:
    """한 요청이 보는 것 — 리비전 입력 · 서버 편집본 · 고른 · 유효 조회기간 · 표시순서 · 표시명."""

    base: CalcSource
    edit: ScenarioEdit
    selected: tuple[int, int]
    effective: tuple[int, int] | None
    error: str | None
    display_order: Any
    order_digest: str
    labels: Any

    @property
    def database(self) -> str:
        return self.base.database


def _who() -> tuple[str, str]:
    return scenario_edits.request_who()


def _database() -> str:
    from capa_simulation.api.app import database

    return database()


def _process_labels(database: str) -> Any:
    from capa_simulation.api.static_capa_view import process_labels

    return process_labels(database)


def _effective(
    base: CalcSource, selected: tuple[int, int]
) -> tuple[tuple[int, int] | None, str | None]:
    """조회기간 ∩ UPEH 기준정보 범위(지금 `resolve_effective_months` — 리비전 표 기준)."""
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range

    try:
        first, last = available_month_range(base.reference_tables["RQ_UPEH"], "RQ_UPEH")
    except (KeyError, ValueError, TypeError) as exc:
        return None, str(exc)
    start, end = max(selected[0], first), min(selected[1], last)
    if start > end:
        return None, (
            f"{EMPTY_UPEH_MESSAGE} (데이터 범위 {month_label(first)}–{month_label(last)})"
        )
    return (start, end), None


def open_context(
    source_text: str | None, start: str | None, end: str | None, edit_id: str | None = None
) -> Context:
    """질의(계산 대상 · 조회기간)로 문맥을 연다. 공식버전이 없으면 `calc_entry.NoRevision`.

    편집본은 그 탭의 시나리오 편집본 하나(생산 계획과 함께 씀 — `api.scenario_edits`)다. 탭 머리를
    싣지 못하는 요청(`<a download>` 양식 CSV)은 화면이 받은 편집본 번호(`edit_id`)를 싣는다 — 그
    사람의 그 리비전 편집본이면 그것이다. 계산 대상이 편집본 번호(`draft:<번호>`)면 그 편집본의 바탕
    리비전으로 연다(같은 탭이면 같은 편집본)."""
    from capa_simulation.api import calc_entry

    ref = calc_entry.parse_source(source_text)
    if ref.kind == "draft":
        base = scenario_edits.resolve(str(ref.ident)).base
    else:
        base = calc_entry.open_source(_database(), ref)
    selected = calc_entry.selected_period(base, start, end)
    user, tab = _who()
    named = scenario_edits.EDITS.get(edit_id, user=user, tab=tab) if edit_id else None
    if named is not None and named.revision_id == base.revision_id:
        return _context_of(base, named, selected)
    edit = scenario_edits.open_for(base)
    return _context_of(base, edit, selected)


def _context_of(base: CalcSource, edit: ScenarioEdit, selected: tuple[int, int]) -> Context:
    from capa_simulation.services.simulation_cache import (
        display_order_digest,
        get_prepared_display_order,
    )

    effective, error = _effective(base, selected)
    order_frame = base.reference_tables["RQ_DISPLAY_ORDER"]
    return Context(
        base=base,
        edit=edit,
        selected=selected,
        effective=effective,
        error=error,
        display_order=get_prepared_display_order(order_frame),
        order_digest=display_order_digest(order_frame),
        labels=_process_labels(base.database),
    )


# ------------------------------------------------------------------ 양식


def edit_slice(ctx: Context, table: str) -> pd.DataFrame:
    """편집본 그 표의 유효 기간 조각 — 측정률은 통째로 빈 표면 같은 칸의 빈 표(지금
    `_ratio_month_table`)."""
    from capa_simulation.scenario_state import scenario_month_table

    assert ctx.effective is not None
    start, end = ctx.effective
    frame: pd.DataFrame | None = ctx.edit.active["tables"].get(table)
    if (
        table in ("RQ_LOT_RATIO", "RQ_WF_RATIO")
        and frame is not None
        and frame.empty
        and "생산계획년월" in frame.columns
    ):
        return frame.head(0).copy()
    return scenario_month_table(ctx.edit.active, table, start, end)  # type: ignore[arg-type]


_TEMPLATES: OrderedDict[tuple[Any, ...], pd.DataFrame] = OrderedDict()
_TEMPLATES_LOCK = threading.Lock()
TEMPLATE_MEMO: Final = 24


def template(ctx: Context, table: str) -> pd.DataFrame:
    """편집 표 하나의 양식(분류 칸 + 월 칸, 표시순서 차례) — 지금 화면 `_source_template` 와 같은
    길. 편집표 키(`scenario_content_key` — 판 · 내용 토큰 · 기간, 선언을 접지 않는다 — AGENTS 5장
    44) · 표시순서 지문 · 표 이름으로 메모한다(사본을 돌려준다)."""
    from capa_simulation.services.capacity_reference_editor import build_reference_edit_table
    from capa_simulation.services.display_order import apply_display_order
    from capa_simulation.services.display_order_scopes import PAGE_REFERENCE
    from capa_simulation.services.equipment_count import equipment_count_to_edit_table
    from capa_simulation.services.simulation_cache import scenario_content_key

    assert ctx.effective is not None
    key = (
        *scenario_content_key(ctx.base.reference_version, ctx.edit.active, *ctx.effective),
        ctx.order_digest,
        table,
    )
    with _TEMPLATES_LOCK:
        held = _TEMPLATES.get(key)
        if held is not None:
            _TEMPLATES.move_to_end(key)
            return held.copy()
    rule = rules()[table]
    data = edit_slice(ctx, table)
    if rule.kind == "equipment":
        assert rule.category is not None and rule.value_column is not None
        made = apply_display_order(
            equipment_count_to_edit_table(data, rule.category, rule.value_column),
            ctx.display_order,
            PAGE_REFERENCE,
            rule.scope_tab,
        )
    else:
        made = build_reference_edit_table(
            data,
            table_name=table,
            dimensions=rule.dimensions,
            value_column=rule.value_column,
            display_order=ctx.display_order,
            page=PAGE_REFERENCE,
            tab=rule.scope_tab,
        )
    with _TEMPLATES_LOCK:
        _TEMPLATES[key] = made
        while len(_TEMPLATES) > TEMPLATE_MEMO:
            _TEMPLATES.popitem(last=False)
    return made.copy()


def grid_spec(table: str, frame: pd.DataFrame) -> eg.GridSpec:
    """양식의 그리드 규격(지금 `reference_grid.grid_spec`)."""
    rule = rules()[table]
    months = tuple(str(column) for column in frame.columns if column not in rule.dimensions)
    return eg.GridSpec(
        table,
        rule.title,
        rule.dimensions,
        months,
        GRID_FORMATS[table],
        EDITOR_VALUE_HELP.get(table),
    )


def _labels_for(ctx: Context, table: str) -> dict[str, Mapping[str, str]] | None:
    rule = rules()[table]
    labels = {
        column: mapping
        for column, mapping in (ctx.labels.value_labels() or {}).items()
        if column in rule.dimensions and mapping
    }
    return labels or None


def grid_body(ctx: Context, table: str, frame: pd.DataFrame) -> dict[str, Any]:
    """지금 그리드 껍데기의 표 본문(`encode_table`)과 같은 꼴 — 머리 글은 짧은 이름(지금
    `reference_grid._shell`). 지문 대조의 정본 값이다."""
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.services.edit_grid_payload import build_base

    spec = grid_spec(table, frame)
    frame = frame.copy()
    frame.columns = [str(column) for column in frame.columns]
    body = dict(build_base(frame, spec, _labels_for(ctx, table)).body)
    body["keyCols"] = [
        {"name": column, "label": COLUMN_LABELS.get(column, column)} for column in spec.key_columns
    ]
    return body


def scope_text(frame: pd.DataFrame, months: Sequence[str]) -> str | None:
    """표 아래 상태 줄의 편집 범위 글(지금 `month_editor.scope_text` — 거름 없는 꼴). 거른 줄 수
    꼬리는    화면이 `SCOPE_FILTERED` 로 붙인다."""
    if not months:
        return None
    span = f"{months[0]} – {months[-1]}" if len(months) > 1 else str(months[0])
    return f"편집 범위 {span} · {len(months)}개월 · 전체 {len(frame):,}개 행"


SCOPE_FILTERED: Final = " · 필터로 {n}개 행 표시"


def card_columns(table: str) -> tuple[str, ...]:
    """「표 조건」 카드에 서는 거를 칸 — 공정은 공용 공정 칸이라 빠진다(지금 `card_columns`)."""
    return tuple(column for column in rules()[table].dimensions if column != PROCESS_COLUMN)


def _options(ctx: Context, frame: pd.DataFrame, column: str) -> list[dict[str, Any]]:
    """거름 칸 하나의 고를 값 — 값은 원본, 글은 표시명(겹치면 「표시명 (원본)」)."""
    if column not in frame.columns:
        return []
    values = frame[column].dropna().drop_duplicates().tolist()
    if column == PROCESS_COLUMN and ctx.labels.labels:
        text = ctx.labels.unique_format_func(values)
    else:
        text = str
    return [{"value": _plain(value), "text": text(value)} for value in values]


def _plain(value: Any) -> Any:
    if isinstance(value, float) and math.isnan(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def table_info(ctx: Context, table: str, frame: pd.DataFrame) -> dict[str, Any]:
    """화면이 쓰는 표 정의 — 거름 칸 · 고를 값 · 글 · 큰 표 판정."""
    from capa_simulation.api.react_words import CSV_TEMPLATE_LABEL, FILTER_CLEAR_LABEL
    from capa_simulation.components.month_editor import APPLY_NOTICE, RENAME_HELP
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.components.paste_form import PASTE_EMPTY_WHY, PASTE_OPENING_ALERT
    from capa_simulation.components.reference_grid import (
        ACTION_ROW_RESERVE_PX,
        CAP_BY_CARD,
        CAP_BY_PROCESS,
        CAP_FILTERED_NOTICE,
        CAP_HEAD_NOTICE,
        CAP_HELP,
        CAP_HELP_SHARED,
        DISCARD_HELP,
        ERRORS_NOTICE,
        ONE_LINE_MIN_WINDOW_PX,
        OUTSIDE_HELP,
        OUTSIDE_NOTICE,
        PASTE_DROPS_DRAFT_NOTICE,
    )
    from capa_simulation.services.korean_particle import direction_particle
    from capa_simulation.sidebar_status import TABLE_CARD_ICON, TABLE_CARD_LABEL

    rule = rules()[table]
    spec = grid_spec(table, frame)
    shared = PROCESS_COLUMN in rule.dimensions
    places = [f"「{CAP_BY_PROCESS}」"] if shared else []
    if card_columns(table):
        places.append(f"「{CAP_BY_CARD}」")
    joined = " · ".join(places)
    cells = len(frame) * len(spec.value_columns)
    return {
        "name": table,
        "title": rule.title,
        "editorKey": rule.editor_key,
        "dims": list(rule.dimensions),
        "months": list(spec.value_columns),
        "rows": len(frame),
        "cells": cells,
        "cardColumns": [
            {
                "column": column,
                "label": COLUMN_LABELS.get(column, column),
                "options": _options(ctx, frame, column),
            }
            for column in card_columns(table)
        ],
        "process": _options(ctx, frame, PROCESS_COLUMN) if shared else None,
        "scope": scope_text(frame, spec.value_columns),
        "renamed": bool(_labels_for(ctx, table)),
        "fmt": eg.format_payload(spec.fmt),
        "valueHelp": spec.value_help,
        # 작업 줄과 표 도구 막대를 한 줄로 세우는 창 폭 · 왼쪽 비움(`one_line_style` 인자).
        "oneLine": {"minWindow": ONE_LINE_MIN_WINDOW_PX, "reserve": ACTION_ROW_RESERVE_PX},
        "texts": {
            **ACTION_TEXTS,
            "applyHelp": APPLY_NOTICE,
            "discardHelp": DISCARD_HELP,
            "errorsNotice": ERRORS_NOTICE,
            "outside": _plain_icon(OUTSIDE_NOTICE),
            "outsideHelp": OUTSIDE_HELP,
            "pasteDrops": PASTE_DROPS_DRAFT_NOTICE,
            "renameHelp": RENAME_HELP,
            "scopeFiltered": SCOPE_FILTERED,
            "capFiltered": _plain_icon(CAP_FILTERED_NOTICE),
            "capHead": _plain_icon(CAP_HEAD_NOTICE),
            "capHelp": CAP_HELP.format(
                places=f"{joined} {direction_particle(joined)}" if joined else "",
                shared=CAP_HELP_SHARED if shared else "",
            ),
            "csvTemplate": CSV_TEMPLATE_LABEL,
            "card": TABLE_CARD_LABEL,
            "cardIcon": _plain_icon_name(TABLE_CARD_ICON),
            "cardReset": FILTER_CLEAR_LABEL,
            "cardAll": "전체",
            # 지금 카드 여러 고름(`select_all=True`)의 Streamlit 1.63 모두 담기 · 찾은 것만 담기 줄.
            "cardSelectAll": SELECT_ALL_LABEL,
            "cardSelectMatches": SELECT_MATCHES_LABEL,
            "pasteEmptyWhy": PASTE_EMPTY_WHY,
            "pasteOpeningCode": PASTE_OPENING_ALERT,
            **{
                f"paste.{name}": text.format(table=rule.title) for name, text in PASTE_TEXTS.items()
            },
        },
        # 큰 표 상한(지금 `build_grid_table` 의 첫 판정 — 칸 수 · 본문 바이트). 넘으면 화면이 거른
        # 줄만        # 그린다(거름이 없으면 앞 `CAP_ROWS` 줄).
        "cap": {
            "cells": CAP_CELLS,
            "bytes": CAP_BYTES,
            "rows": CAP_ROWS,
            "over": cells > CAP_CELLS,
        },
    }


def _plain_icon(text: str) -> str:
    """머리 `:material/…:` 아이콘을 뗀 글(아이콘은 화면이 따로 그린다)."""
    if text.startswith(":material/"):
        end = text.find(":", len(":material/"))
        if end > 0:
            return text[end + 1 :].lstrip()
    return text


# ------------------------------------------------------------------ 화면 값 묶음


def _conditions(ctx: Context | None, selected: tuple[int, int], period: Any) -> dict[str, Any]:
    from capa_simulation.api.shell_status import conditions

    return conditions(None if ctx is None else ctx.base, selected, period=period)


def _error_note(message: str) -> dict[str, Any]:
    from capa_simulation.api.react_words import data_error_note

    note = dict(data_error_note(message, code="ST-20"))
    note.setdefault("page", TITLE)
    note.setdefault("href", VIEW)
    return note


def _stop_message(exc: BaseException) -> str:
    """지금 화면 `render_data_error(bootstrap_error_message(exc), code="ST-20")` 의 글."""
    from capa_simulation.page_bootstrap import bootstrap_error_message

    return bootstrap_error_message(exc)


def _stopped(out: dict[str, Any], message: str) -> dict[str, Any]:
    """멈춘 회차 — 자리에는 「데이터 Error」 마크(빈 상태 글이면 회색 한 줄)만, 글은 ST-20 알림으로
    (지금 `data_error_mark.render_data_error` · `place_html`). 표 · 범위 · 공정 칸은 서지 않는다.
    `message` 는 원문이다 — 빈 상태 판정이 원문 대조라 새 화면 낱말로 바꾼 글을 받으면 빗나간다."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.page_bootstrap import empty_state

    state = empty_state(message)
    out[f"{VIEW}/error"] = {
        "code": "ST-20",
        "message": message,
        "mark": None if state is not None else MARK_LABEL,
        "next": None if state is not None else MARK_NEXT,
        "line": None if state is None else state.line,
    }
    out[f"{VIEW}/alerts"] = {"items": [_error_note(message)]}
    return out


def process_row(
    ctx: Context, frame: pd.DataFrame, picked: Sequence[str], origin: str | None = None
) -> dict[str, Any]:
    """조회 조건 패널 「공정」 칸 한 줄(지금 `process_field.render_process_filter` 의 값 칸) — 걸린
    것이    없으면 「전체 N공정」, 걸렸으면 「<첫 공정> 외 n개」(첫 공정은 표시순서상 첫 공정)."""
    from capa_simulation.components.process_field import (
        FIELD_ICON,
        FIELD_LABEL,
        FIELD_SLUG,
        MISSING_ICON,
        NO_PROCESS_VALUE,
        first_and_rest,
        origin_status,
    )

    choices = [str(value) for value in dict.fromkeys(frame[PROCESS_COLUMN].dropna().tolist())]
    wanted = set(picked)
    hits = [choice for choice in choices if choice in wanted]
    text = ctx.labels.unique_format_func(choices) if ctx.labels.labels else str
    if not choices:
        value = NO_PROCESS_VALUE
    elif not hits:
        value = f"전체 {len(choices)}공정"
    else:
        value = first_and_rest([text(choice) for choice in hits])
    gone = bool(wanted) and not hits
    # 출처는 다른 화면에서 온 값이 이 화면에 걸렸을 때만(`shared_process.origin_for`).
    status = origin_status(origin) if hits and origin and origin != SCREEN else None
    return {
        "slug": FIELD_SLUG,
        "name": FIELD_LABEL,
        "status": None if status is None else {"text": status, "color": None, "icon": None},
        "value": value,
        "icon": _plain_icon_name(MISSING_ICON if gone else FIELD_ICON),
        "pending": False,
        "accent": bool(hits),
        "help": " · ".join(text(choice) for choice in hits) if len(hits) >= 2 else None,
    }


def _plain_icon_name(icon: str) -> str:
    return icon.removeprefix(":material/").rstrip(":")


def _with_process(conditions: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    rows = [*conditions["rows"], row]
    items = [*conditions["items"], row["name"]]
    if row["status"]:
        items.append(row["status"]["text"])
    items.append(row["value"])
    return {**conditions, "rows": rows, "items": items}


def view_blocks(
    ctx: Context, dataset: str, process: Sequence[str] = (), origin: str | None = None
) -> dict[str, Any]:
    """화면 덩이(등록표 id → 자료). 서지 않는 덩이는 키를 두지 않는다. `process` 는 브라우저가 든
    공용 공정 값(조회 조건 「공정」 칸 글)이다."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS

    out: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    out[f"{VIEW}/kinds"] = {"items": [[name, label] for name, label in DATASETS.items()]}
    if ctx.error is not None or ctx.effective is None:
        out[f"{VIEW}/conditions"] = _conditions(ctx, ctx.selected, ("unavailable", *ctx.selected))
        return _stopped(out, ctx.error or EMPTY_UPEH_MESSAGE)
    conditions = _conditions(ctx, ctx.selected, ("applied", *ctx.effective))
    out[f"{VIEW}/alerts"] = {"items": []}
    if dataset == STEP_VIEW:
        # STEP 구성은 공용 공정을 잇지 않는다(값 칸을 그리지 않는다 — 지금 화면 머리말).
        out[f"{VIEW}/conditions"] = conditions
        try:
            out.update(step_blocks(ctx))
        except BOOTSTRAP_ERRORS as exc:
            # 지금 화면 앞머리 `try` 의 `get_route_step_tables` 멈춤과 같다.
            return _stopped(out, _stop_message(exc))
        return out
    try:
        frame = template(ctx, dataset)
    except BOOTSTRAP_ERRORS as exc:
        # 지금 `_template_or_stop` — 편집표를 세우지 못하면 조회 조건 「공정」 칸 앞에서 멈춘다.
        out[f"{VIEW}/conditions"] = conditions
        return _stopped(out, _stop_message(exc))
    out[f"{VIEW}/conditions"] = _with_process(conditions, process_row(ctx, frame, process, origin))
    spec = grid_spec(dataset, frame)
    out[f"{VIEW}/{dataset}.grid"] = grid_body(ctx, dataset, frame)
    scope = scope_text(frame, spec.value_columns)
    if scope is not None:
        out[f"{VIEW}/{dataset}.scope"] = {"items": [scope]}
    if dataset in ("RQ_LOT_RATIO", "RQ_WF_RATIO") and edit_slice(ctx, dataset).empty:
        out[f"{VIEW}/{dataset}.ratio_empty"] = {
            "items": [RATIO_EMPTY_TEXT.format(label=rules()[dataset].title)],
            "help": RATIO_EMPTY_HELP,
        }
    return out


# ------------------------------------------------------------------ STEP 구성


def step_tables(ctx: Context) -> tuple[pd.DataFrame, pd.DataFrame]:
    """STEP 구성 (요약, 고를 목록) — 지금 `get_route_step_tables` 와 같은 순수 함수."""
    from capa_simulation.services.route_step_editor import route_step_tables

    return route_step_tables(edit_slice(ctx, "RQ_UPEH"), edit_slice(ctx, "RQ_REQB"))


def route_choices(ctx: Context, catalog: pd.DataFrame) -> dict[str, str]:
    """경로 키 → 보이는 글(지금 화면 `_step_route_choices` 와 같은 규칙)."""
    from capa_simulation.services.route_step_editor import ROUTE_GROUP_COLUMNS, STEP_PAIR_COLUMNS

    key_columns = [*ROUTE_GROUP_COLUMNS, *STEP_PAIR_COLUMNS]
    process_text = ctx.labels.unique_format_func(catalog["공정"].astype(str))
    choices: dict[str, str] = {}
    used: set[str] = set()
    for row in catalog.to_dict("records"):
        route_id = candidate_id = "\x1f".join(str(row[column]) for column in key_columns)
        suffix = 2
        while candidate_id in choices:
            candidate_id = f"{route_id}\x1f#{suffix}"
            suffix += 1
        text = candidate = (
            f"{process_text(row['공정'])} · {row['양산구분']} · {row['제품정보']} · "
            f"{row['Stack']} · {row['CUSTOM']} · {row['WF 구분']} · {row['Area_Name']} · "
            f"{row['소요기준']} · "
            f"MCP {row['MCP_SEQ']} / STEP {row['STEP_SEQ']} · {row['적용월수']}개월"
        )
        suffix = 2
        while candidate in used:
            candidate = f"{text} #{suffix}"
            suffix += 1
        used.add(candidate)
        choices[candidate_id] = candidate
    return choices


def step_summary_table(ctx: Context, summary: pd.DataFrame) -> dict[str, Any]:
    """STEP 구성 요약 — 화면 이름 머리 · 공정 표시명(지금 `_render_step_view` — 높이 260 · 수 칸은
    정수 글)."""
    shown = summary.rename(columns=dict(STEP_SUMMARY_RENAMES)).copy()
    shown["공정"] = ctx.labels.series(shown["공정"])
    numbers = [name for name in STEP_SUMMARY_NUMBER_COLUMNS if name in shown.columns]
    columns = [
        {
            "name": str(column),
            "label": str(column),
            "kind": "number" if column in numbers else "text",
            "align": "right" if column in numbers else "left",
        }
        for column in shown.columns
    ]
    rows = [
        [{"value": _plain(value), "text": _cell_text(value)} for value in row]
        for row in shown.itertuples(index=False, name=None)
    ]
    from capa_simulation.api.table_csv import offer

    # 표 도구 막대 CSV — 지금 화면이 넘기는 표시명 프레임(`_compact_step_summary` 는 dtype 만 줄여
    # 글은 같다).
    return offer({"columns": columns, "rows": rows, "height": 260}, shown)


def _cell_text(value: Any) -> str:
    plain = _plain(value)
    if plain is None:
        return ""
    if isinstance(plain, float) and plain.is_integer():
        return str(int(plain))
    return str(plain)


def step_blocks(ctx: Context) -> dict[str, Any]:
    summary, catalog = step_tables(ctx)
    out: dict[str, Any] = {f"{VIEW}/steps.summary": step_summary_table(ctx, summary)}
    if catalog.empty:
        out[f"{VIEW}/steps.empty"] = {"items": [STEP_EMPTY_TEXT], "help": STEP_EMPTY_HELP}
        return out
    choices = route_choices(ctx, catalog)
    variants = catalog["수요 변형 수"].tolist()
    out[f"{VIEW}/steps.routes"] = {
        "items": [
            {"id": route_id, "text": text, "variants": int(count)}
            for (route_id, text), count in zip(choices.items(), variants, strict=True)
        ]
    }
    return out


# ------------------------------------------------------------------ 편집 표(바닥 편집본 위)

# 편집 표 번호 → (편집본 번호, 표, 유효 기간, 고른 기간) — 적용 · 붙여넣기가 문맥을 다시 짓는다.
_LINKS: dict[str, tuple[str, str, tuple[int, int], tuple[int, int]]] = {}
_LINKS_LOCK = threading.Lock()


def _key_text(ctx: Context, table: str, frame: pd.DataFrame) -> list[list[str | None]]:
    """분류 칸 글 — 공정은 표시명(지금 그리드 `labels`)."""
    labels = _labels_for(ctx, table) or {}
    out: list[list[str | None]] = []
    for column in rules()[table].dimensions:
        mapping = labels.get(column)
        values = frame[column].tolist()
        out.append(
            [
                None
                if value is None or (isinstance(value, float) and math.isnan(value))
                else str(mapping.get(str(value), value) if mapping else value)
                for value in values
            ]
        )
    return out


def _shell(ctx: Context, item: grid_drafts.GridDraft) -> dict[str, Any]:
    """바닥 껍데기에 이 화면 꼴을 입힌다 — 짧은 머리 글 · 공정 표시명."""
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS

    shell = grid_drafts.shell_payload(item)
    shell["keyCols"] = [
        {"name": COLUMN_LABELS.get(column, column)} for column in item.spec.key_columns
    ]
    shell["keyText"] = _key_text(ctx, item.spec.table, item.template)
    # 상한이 있는 표(효율 · Lot · WF 측정률)만 — 범위 밖 칸 목록을 껍데기 칸으로(지문 덩이
    # build_base 본문 밖 · 막대 「틀린 값 모두 표시」 가 이 칸이 있는 표에만 선다 — grid-14).
    fmt = GRID_FORMATS.get(item.spec.table)
    if fmt is not None and fmt.max_value is not None:
        shell["outOfRange"] = grid_drafts.out_of_range(item)
    # 적용 기록 · 적용 되돌리기 있음(grid-09 · grid-17 — 이 탭 편집본 안).
    shell.update(grid_drafts.apply_shell(ctx.edit.edit_id, item.spec.table, ctx.edit.epoch, item))
    return shell


def _state(ctx: Context, item: grid_drafts.GridDraft) -> dict[str, Any]:
    payload = grid_drafts.state_payload(item, with_shell=False)
    payload["shell"] = _shell(ctx, item)
    payload["edit_id"] = ctx.edit.edit_id
    payload["content_token"] = ctx.edit.content_token
    return payload


def _draft_for(ctx: Context, table: str) -> tuple[grid_drafts.GridDraft, bool]:
    """그 표의 편집 표 편집본 — 바닥 책(`grid_drafts.BOOK`)에 이 화면 양식으로 연다."""
    assert ctx.effective is not None
    user, tab = _who()
    target = f"{ctx.edit.edit_id}/{table}/{ctx.effective[0]}-{ctx.effective[1]}"
    key = DraftKey(user=user, tab=tab, family="scenario", target=target)
    rule = rules()[table]

    def build(handle: DraftHandle) -> grid_drafts.GridDraft:
        frame = template(ctx, table)
        frame.columns = [str(column) for column in frame.columns]
        spec = grid_spec(table, frame)
        return grid_drafts.GridDraft(
            handle=handle,
            source=grid_drafts.TableSource(
                table, rule.title, rule.value_column, GRID_FORMATS[table], rule.scope_tab
            ),
            spec=spec,
            template=frame.reset_index(drop=True),
            index=eg.build_index(frame.reset_index(drop=True), spec),
            revision_id=ctx.base.revision_id,
            period=ctx.effective,  # type: ignore[arg-type]
            content_token=ctx.edit.content_token,
            order_digest=ctx.order_digest,
        )

    item, made = grid_drafts.BOOK.open(key, f"reference:{table}", build, time.time())
    with _LINKS_LOCK:
        _LINKS[item.handle.draft_id] = (ctx.edit.edit_id, table, ctx.effective, ctx.selected)
    return item, made


def _close_reference_grids(edit: ScenarioEdit) -> None:
    """편집본을 버릴 때(저장 · 버리기 · 다른 리비전) 그 편집본에 걸린 편집 표 초안을 닫는다."""
    with _LINKS_LOCK:
        links = [
            draft_id for draft_id, (edit_id, *_rest) in _LINKS.items() if edit_id == edit.edit_id
        ]
        for draft_id in links:
            _LINKS.pop(draft_id, None)
    for draft_id in links:
        grid_drafts.BOOK.close(draft_id, edit.user)


if not any(getattr(hook, "__module__", "") == __name__ for hook in scenario_edits.FORGET_HOOKS):
    scenario_edits.FORGET_HOOKS.append(_close_reference_grids)


def _template_stamp(frame: pd.DataFrame) -> str:
    """양식 내용 지문(줄 차례를 뺀 — 초안은 업무 키라 차례만 바뀐 양식에는 제 칸에 붙는다)."""
    from capa_simulation.api.production_plan_view import template_digest

    return template_digest(frame, ordered=False)


def _resync(ctx: Context, item: grid_drafts.GridDraft, table: str) -> int:
    """편집본이 이 편집 표를 지은 뒤 바뀌었으면(다른 화면 — 생산 계획 가상 제품 등록 — 의 적용)
    지금 `_grid_survivors` 처럼 가른다: 양식 내용이 같으면 초안을 그대로 두고, 다르면 새 양식으로
    다시 짓고 버린 적용 전 칸 수를 돌려준다. 공용 표시순서만 바뀌었으면 양식 줄 차례만 새 차례로
    다시 세운다 — 초안 · 이력은 업무 키라 제 줄에 남고 알리지 않는다(지금 화면은 다음 회차에 새 차례
    양식 위에 초안을 얹는다 — `test_editor_row_order_guard`). 부르는 쪽이 `item.lock` 을 쥔다."""
    if item.content_token == ctx.edit.content_token and item.order_digest == ctx.order_digest:
        return 0
    frame = template(ctx, table)
    frame.columns = [str(column) for column in frame.columns]
    frame = frame.reset_index(drop=True)
    if _template_stamp(frame) == _template_stamp(item.template):
        item.content_token = ctx.edit.content_token
        item.order_digest = ctx.order_digest
        _reorder(item, table, frame)
        return 0
    cells = int(eg.change_counts(item.draft)[0])
    _refresh(ctx, item, table)
    return cells


def _reorder(item: grid_drafts.GridDraft, table: str, frame: pd.DataFrame) -> None:
    """같은 내용 양식의 줄 차례가 바뀌었으면 양식 · 색인만 새 차례로 바꾼다(차례가 같으면
    그대로 — 판 번호를 올리지 않는다). 초안 · 이력은 업무 키라 그대로 둔다. 부르는 쪽이
    `item.lock` 을 쥔다."""
    spec = grid_spec(table, frame)
    index = eg.build_index(frame, spec)
    if index.keys == item.index.keys:
        return
    item.spec = spec
    item.template = frame
    item.index = index
    item.rev += 1


def other_apply_note(table: str, cells: int) -> dict[str, Any]:
    """다른 화면 적용으로 버린 초안 알림(지금 `OTHER_APPLY_DROPPED_NOTICE` — 경고 알림창)."""
    from capa_simulation.components.scenario_edit_bar import OTHER_APPLY_DROPPED_NOTICE

    text = OTHER_APPLY_DROPPED_NOTICE.format(tables=f"{rules()[table].title} {cells:,}칸")
    return flash_note(text, kind="warning", origin="reference_grid_dropped_flash")


def open_grid(
    table: str, source_text: str | None, start: str | None, end: str | None
) -> dict[str, Any]:
    if table not in EDIT_TABLES:
        raise ReferenceError(422, "bad_table", "편집 표 이름이 아닙니다.")
    ctx = open_context(source_text, start, end)
    if ctx.effective is None:
        raise ReferenceError(409, "no_period", ctx.error or EMPTY_UPEH_MESSAGE)
    item, made = _draft_for(ctx, table)
    with ctx.edit.lock, item.lock:
        dropped = 0 if made else _resync(ctx, item, table)
        payload = _state(ctx, item)
    payload["created"] = made
    if dropped:
        payload["notes"] = [other_apply_note(table, dropped)]
    return payload


def _linked(draft_id: str) -> tuple[Context, grid_drafts.GridDraft, str]:
    user, _tab = _who()
    try:
        item = grid_drafts.BOOK.get(draft_id, user)
    except grid_drafts.GridDraftError as error:
        raise ReferenceError(error.status, error.code, error.message) from error
    with _LINKS_LOCK:
        link = _LINKS.get(draft_id)
    if link is None:
        raise ReferenceError(404, "draft_not_found", "그 편집본을 찾지 못했습니다.")
    edit_id, table, _effective_period, selected = link
    edit = scenario_edits.EDITS.get(edit_id, user=user)
    if edit is None:
        raise ReferenceError(404, "edit_not_found", "그 시나리오 편집본을 찾지 못했습니다.")
    # 편집본 바탕은 그 탭이 화면 값 묶음 · 다시 열기로 편집본을 열 때마다 지금 공용 표시순서를
    # 따른다(`scenario_edits._follow_display_order`).
    ctx = _context_of(edit.base, edit, selected)
    return ctx, item, table


def _error_places(ctx: Context, item: grid_drafts.GridDraft) -> str | None:
    """「변경사항 적용」 을 막는 칸 오류 알림(지금 `reference_grid.error_notice` — 글자 그대로)."""
    from capa_simulation.components.reference_grid import ERROR_PLACES, ERRORS_NOTICE

    draft = item.draft
    errors = eg.change_counts(draft)[2]
    if not errors:
        return None
    places = []
    for entry in eg.change_list(item.index, draft):
        if entry.bad is None:
            continue
        row = item.template.iloc[entry.row]
        parts = [
            ctx.labels.label(row[column]) if column == PROCESS_COLUMN else str(row[column])
            for column in item.spec.key_columns
        ]
        places.append(f"{' · '.join(parts)} · {entry.month}")
        if len(places) == ERROR_PLACES:
            break
    return ERRORS_NOTICE.format(n=f"{errors:,}", places=", ".join(places))


def to_rows(ctx: Context, table: str, frame: pd.DataFrame) -> pd.DataFrame:
    """편집표(분류 칸 + 월 칸) → 그 표의 적용 행 + 업무 규칙(지금 화면 `_editor` 의 `to_rows`)."""
    from capa_simulation.services.capacity_reference_editor import (
        performance_from_edit_table,
        reference_from_edit_table,
    )
    from capa_simulation.services.equipment_count import equipment_count_from_edit_table
    from capa_simulation.services.reference_consistency import (
        validate_required_edit,
        validate_upeh_edit,
    )

    rule = rules()[table]
    tables = ctx.edit.active["tables"]
    if rule.kind == "equipment":
        assert rule.category is not None and rule.value_column is not None
        return equipment_count_from_edit_table(frame, rule.category, rule.value_column)
    if rule.kind == "upeh":
        source = edit_slice(ctx, "RQ_UPEH")
        rows = performance_from_edit_table(frame, source)
        validate_upeh_edit(source, rows, tables)
        return rows
    assert rule.value_column is not None
    rows = reference_from_edit_table(
        frame, list(rule.dimensions), rule.value_column, f"{rule.title} 편집값"
    )
    if rule.kind == "required":
        validate_required_edit(
            table, rule.title, edit_slice(ctx, table), rows, rule.value_column, tables
        )
    return rows


def revival_note(ctx: Context, table: str, rows: pd.DataFrame) -> dict[str, Any] | None:
    """측정률 표 적용이 0 이하에서 살린 경로의 빈 효율 · 여유율 · 일수 — 적용 뒤 경고 알림(막지
    않는다, `reference_consistency.revived_ratio_notice`). 적용 **전** 활성 시나리오와 맞대므로
    `replace_months` 앞에서 부른다. 측정률 밖의 표 · 결손이 없으면 None.

    활성 시나리오의 표 자체가 깨져(월 형식 · Area_Name) 판정이 서지 않으면 알리지 않는다 — 그
    꼴은 계산이 먼저 제 글로 멈춰 알리고, 이 알림 때문에 측정률 적용이 막히면 안 된다.

    고칠 칸의 공정은 편집표와 같은 표시명으로 적는다(`_error_places` 와 같음). 표시명은 사람 글이라
    마크다운 구두점을 막아 전문 평문(`alerts.plain_text`)에 적은 글자 그대로 남긴다."""
    from capa_simulation.api.react_words import react_words
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.services.reference_consistency import revived_ratio_notice

    rule = rules()[table]
    if rule.kind != "ratio":
        return None
    try:
        found = revived_ratio_notice(
            table,
            edit_slice(ctx, table),
            rows,
            ctx.edit.active["tables"],
            process_text=lambda value: literal_markdown(ctx.labels.label(value)),
        )
    except (KeyError, ValueError):
        return None
    if found is None:
        return None
    short, full = found
    return flash_note(
        react_words(full),
        kind="warning",
        origin=f"{rule.editor_key}_revived_flash",
        short=short,
    )


def _removed(table: str, frame: pd.DataFrame, imported: pd.DataFrame) -> int:
    """붙여넣기로 비워진 칸 수(지금 `_removed_values`)."""
    from capa_simulation.services.reference_csv import count_removed_values

    rule = rules()[table]
    base = frame
    if rule.blank_is_zero:
        months = [column for column in base.columns if column not in rule.dimensions]
        base = base.copy()
        base[months] = base[months].mask(base[months].eq(0))
    return count_removed_values(base, imported, list(rule.dimensions))


def edit_flash(table: str, *, imported: bool, removed: int = 0) -> str:
    """적용 결과 글(지금 `_edit_flash` + `with_revision_save_tail`)."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.scenario_edit_bar import REVISION_SAVE_TAIL

    rule = rules()[table]
    origin = "붙여넣기 데이터를" if imported else "편집값을"
    removal = rule.removed_notice.format(count=removed) if removed else ""
    body = f"{rule.title} {origin} 활성 시나리오에 적용했습니다. {removal}".rstrip()
    if not request_context.screen_allowed("scenario.revision_save"):
        return body
    return f"{body} {REVISION_SAVE_TAIL}"


def flash_note(
    text: str, *, kind: str = "success", origin: str = "", short: str | None = None
) -> dict[str, Any]:
    """알림창 · Alarm 표지(지금 `flash._alert` 와 같은 꼴 — 성공 · 안내는 알림창으로만). `short` 를
    주면 짧은 글은 그것이고 전문은 `text` 다(주지 않으면 전문을 접는다)."""
    from capa_simulation import alerts

    plain = alerts.plain_text(text)
    note = dict(
        alerts.event_note(alerts.FLASH_CODES[kind], text=short or plain, full=plain, origin=origin)
    )
    note["flash"] = kind
    note["markdown"] = text
    note["page"], note["href"] = TITLE, VIEW
    return note


def _message(exc: BaseException) -> str:
    from capa_simulation.api.react_words import react_words
    from capa_simulation.page_bootstrap import bootstrap_error_message

    # 붙여넣기 거부 글이 가리키는 단추 이름은 새 화면 이름이다(「CSV 양식 내려받기」 — N-7).
    return react_words(bootstrap_error_message(exc, markdown=False))


def _refresh(ctx: Context, item: grid_drafts.GridDraft, table: str) -> None:
    """편집본이 바뀐 뒤 그 표 편집 표의 양식을 새 편집본에서 다시 짓고 초안 · 이력을 비운다."""
    frame = template(ctx, table)
    frame.columns = [str(column) for column in frame.columns]
    frame = frame.reset_index(drop=True)
    item.spec = grid_spec(table, frame)
    item.template = frame
    item.index = eg.build_index(frame, item.spec)
    item.content_token = ctx.edit.content_token
    item.order_digest = ctx.order_digest
    item.draft = None
    item.history = eg.new_history()
    item.rev += 1


def apply_grid(draft_id: str, expected_rev: object) -> dict[str, Any]:
    """「변경사항 적용」 — 지금 화면 `_apply_pressed` 와 같은 차례."""
    ctx, item, table = _linked(draft_id)
    if ctx.effective is None:
        raise ReferenceError(409, "no_period", ctx.error or EMPTY_UPEH_MESSAGE)
    with ctx.edit.lock, item.lock:
        if expected_rev != item.rev:
            raise ReferenceError(409, "stale", grid_drafts.STALE_NOTICE)
        dropped = _resync(ctx, item, table)
        if dropped:
            # 다른 화면의 적용이 이 표 양식을 바꿨다 — 옛 양식 위의 초안을 덮어쓰지 않는다(지금
            # 화면은 그 회차에 초안을 버리고 알린다). 새 양식으로 다시 지은 편집 표를 돌려준다.
            payload = _state(ctx, item)
            payload["applied_now"] = False
            payload["notes"] = [other_apply_note(table, dropped)]
            return payload
        if not eg.change_counts(item.draft)[0]:
            payload = _state(ctx, item)
            payload["applied_now"] = False
            return payload
        blocked = _error_places(ctx, item)
        if blocked is not None:
            raise ReferenceError(409, "bad_cells", blocked)
        assert item.draft is not None
        merged = eg.merge_into_template(item.template, item.spec, item.draft)
        # 적용 되돌리기 · 적용 기록(grid-09 · grid-17) — 칸과 적용 전 양식을 같은 길로 지은 줄.
        applied = grid_drafts.applied_cells(item)
        try:
            before = to_rows(ctx, table, item.template)
            rows = to_rows(ctx, table, merged)
            revived = revival_note(ctx, table, rows)
            scenario_edits.replace_months(ctx.edit, {table: rows}, *ctx.effective)
        except (KeyError, ValueError) as exc:
            raise ReferenceError(409, "refused", _message(exc)) from exc
        text = edit_flash(table, imported=False)
        _refresh(ctx, item, table)
        item.applied += 1
        grid_drafts.record_apply(
            ctx.edit.edit_id,
            table,
            grid_drafts.AppliedRecord(
                at=kst_clock(time.time(), "%H:%M"),
                cells=applied,
                restore=(before, ctx.effective),
                epoch=ctx.edit.epoch,
                draft_id=item.handle.draft_id,
                rev=item.rev,
            ),
        )
        payload = _state(ctx, item)
    payload["applied_now"] = True
    payload["notes"] = [flash_note(text, origin=f"{rules()[table].editor_key}_apply_flash")]
    if revived is not None:
        payload["notes"].append(revived)
    return payload


def undo_apply_grid(draft_id: str) -> dict[str, Any]:
    """적용 되돌리기(grid-09 apply-undo (가)) — 빈 이력에서 온 되돌리기. 그 표 마지막 적용 뒤
    편집본 · 편집 표가 그대로면 앞 줄을 다시 적용(적용과 같은 차례 — replace_months)하고 새 편집
    표 · 알림을 돌려준다. 아니면 「되돌릴 편집이 없습니다」."""
    ctx, item, table = _linked(draft_id)
    with ctx.edit.lock, item.lock:
        record = grid_drafts.undo_target(ctx.edit.edit_id, table, ctx.edit.epoch, item)
        if record is None:
            raise ReferenceError(409, "nothing", grid_drafts.UNDO_EMPTY)
        before, effective = record.restore
        try:
            scenario_edits.replace_months(ctx.edit, {table: before}, *effective)
        except (KeyError, ValueError) as exc:
            raise ReferenceError(409, "refused", _message(exc)) from exc
        grid_drafts.pop_apply(ctx.edit.edit_id, table)
        _refresh(ctx, item, table)
        text = grid_drafts.APPLY_UNDONE.format(title=rules()[table].title, n=len(record.cells))
        payload = _state(ctx, item)
    payload["applied_now"] = True
    payload["notes"] = [flash_note(text, origin=f"{rules()[table].editor_key}_undo_apply_flash")]
    return payload


def _close_drafts(ctx: Context, tables: Sequence[str]) -> dict[str, int]:
    """그 표들의 편집 표 편집본을 버린다(그 사람 · 탭). 버린 표 → 적용하지 않은 칸 수."""
    user, _tab = _who()
    dropped: dict[str, int] = {}
    with _LINKS_LOCK:
        links = list(_LINKS.items())
    for draft_id, (edit_id, table, _effective, _selected) in links:
        if edit_id != ctx.edit.edit_id or table not in tables:
            continue
        try:
            item = grid_drafts.BOOK.get(draft_id, user)
        except grid_drafts.GridDraftError:
            continue
        cells = eg.change_counts(item.draft)[0]
        if cells:
            dropped[table] = dropped.get(table, 0) + cells
        grid_drafts.BOOK.close(draft_id, user)
        with _LINKS_LOCK:
            _LINKS.pop(draft_id, None)
    return dropped


def paste(
    table: str, text: str, source_text: str | None, start: str | None, end: str | None
) -> dict[str, Any]:
    """「Excel 붙여넣기」 적용 — 전체 표 계약으로 읽어 같은 적용 길(지금 `_grid_paste_dialog`)."""
    from capa_simulation.services.reference_csv import parse_reference_edit_clipboard

    if table not in EDIT_TABLES:
        raise ReferenceError(422, "bad_table", "편집 표 이름이 아닙니다.")
    ctx = open_context(source_text, start, end)
    if ctx.effective is None:
        raise ReferenceError(409, "no_period", ctx.error or EMPTY_UPEH_MESSAGE)
    if not text.strip():
        raise ReferenceError(422, "empty", PASTE_EMPTY)
    rule = rules()[table]
    fmt = GRID_FORMATS[table]
    with ctx.edit.lock:
        frame = template(ctx, table)
        try:
            imported = parse_reference_edit_clipboard(
                text,
                frame,
                list(rule.dimensions),
                rule.title,
                min_value=fmt.min_value,
                max_value=fmt.max_value,
                integer=fmt.integer,
            )
        except ValueError as exc:
            raise ReferenceError(422, "bad_paste", _message(exc)) from exc
        try:
            rows = to_rows(ctx, table, imported)
            removed = _removed(table, frame, imported)
            revived = revival_note(ctx, table, rows)
            scenario_edits.replace_months(ctx.edit, {table: rows}, *ctx.effective)
        except (KeyError, ValueError) as exc:
            raise ReferenceError(422, "refused", _message(exc)) from exc
    _close_drafts(ctx, (table,))
    message = edit_flash(table, imported=True, removed=removed)
    notes = [flash_note(message, origin=f"{rule.editor_key}_apply_flash")]
    if revived is not None:
        notes.append(revived)
    return {
        "notes": notes,
        "content_token": ctx.edit.content_token,
        "edit_id": ctx.edit.edit_id,
    }


def template_csv(
    table: str,
    source_text: str | None,
    start: str | None,
    end: str | None,
    edit_id: str | None = None,
) -> tuple[str, bytes]:
    """양식 CSV(전체 표 — 화면은 표시명이어도 파일은 원본). 탭 머리 없이 오는 내려받기라 편집본
    번호(`edit`)로 그 편집본을 고른다."""
    from capa_simulation.services.reference_csv import reference_edit_csv_bytes

    if table not in EDIT_TABLES:
        raise ReferenceError(422, "bad_table", "편집 표 이름이 아닙니다.")
    ctx = open_context(source_text, start, end, edit_id)
    if ctx.effective is None:
        raise ReferenceError(409, "no_period", ctx.error or EMPTY_UPEH_MESSAGE)
    frame = template(ctx, table)
    name = f"{table}_{ctx.effective[0]}_{ctx.effective[1]}.csv"
    return name, reference_edit_csv_bytes(frame, list(rules()[table].dimensions))


def step_change(body: Mapping[str, Any]) -> dict[str, Any]:
    """STEP 일괄 추가 · 삭제(지금 화면 `_step_dialog` 의 제출 뒤)."""
    from capa_simulation.services.route_step_editor import (
        ROUTE_GROUP_COLUMNS,
        clone_route_step,
        delete_route_step,
    )

    action = body.get("action")
    if action not in ("clone", "delete"):
        raise ReferenceError(422, "bad_action", "작업이 아닙니다(clone · delete).")
    ctx = open_context(_text(body.get("source")), _text(body.get("from")), _text(body.get("to")))
    if ctx.effective is None:
        raise ReferenceError(409, "no_period", ctx.error or EMPTY_UPEH_MESSAGE)
    with ctx.edit.lock:
        _summary, catalog = step_tables(ctx)
        if catalog.empty:
            raise ReferenceError(409, "no_steps", STEP_EMPTY_TEXT)
        choices = route_choices(ctx, catalog)
        ids = list(choices)
        route_id = str(body.get("route_id") or "")
        if route_id not in choices:
            raise ReferenceError(
                409, "route_moved", "고른 STEP 이 목록에 없습니다 — 다시 고르세요."
            )
        row = catalog.iloc[ids.index(route_id)]
        route = {column: row[column] for column in ROUTE_GROUP_COLUMNS}
        route_tables = {
            name: edit_slice(ctx, name)
            for name in ("RQ_REQB", "RQ_UPEH", "RQ_LOT_RATIO", "RQ_WF_RATIO")
        }
        try:
            if action == "clone":
                result = clone_route_step(
                    route_tables,
                    route,
                    source_mcp_seq=str(row["MCP_SEQ"]),
                    source_step_seq=str(row["STEP_SEQ"]),
                    new_mcp_seq=str(body.get("new_mcp") or ""),
                    new_step_seq=str(body.get("new_step") or ""),
                )
                label = "추가"
            elif body.get("confirmed") is True:
                result = delete_route_step(
                    route_tables,
                    route,
                    mcp_seq=str(row["MCP_SEQ"]),
                    step_seq=str(row["STEP_SEQ"]),
                )
                label = "삭제"
            else:
                raise ValueError(STEP_TEXTS["needConfirm"])
            scenario_edits.replace_months(ctx.edit, result.replacements, *ctx.effective)
        except (KeyError, ValueError) as exc:
            raise ReferenceError(422, "refused", _message(exc)) from exc
    dropped = _close_drafts(ctx, STEP_ROUTE_EDIT_TABLES)
    names = [rules()[table].title for table in STEP_ROUTE_EDIT_TABLES if table in dropped]
    months = ", ".join(str(month) for month in result.affected_months)
    dropped_text = f". {'·'.join(names)} 표의 적용하지 않은 편집은 버렸습니다" if names else ""
    message = (
        f"STEP을 {label}했습니다. 적용월 {months} · "
        f"수요 변형 {result.affected_variants:,}개 · "
        f"RQ_REQB {result.affected_reqb_rows:,}행{dropped_text}"
    )
    return {
        "notes": [flash_note(message, origin="capacity_step_flash")],
        "content_token": ctx.edit.content_token,
        "dropped": sorted(dropped),
    }


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


# ------------------------------------------------------------------ 창구


def _reply(data: Any, *, status: int = 200, versions: dict[str, Any] | None = None) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data, status=status, versions=versions)


def _refuse(status: int, code: str, message: str) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(status, code, message)


def _view(request: Request, dataset: str) -> JSONResponse:
    from capa_simulation.api import calc_entry
    from capa_simulation.api.app import served_meta

    if dataset not in DATASETS:
        return _refuse(422, "bad_dataset", "기준 정보 종류가 아닙니다.")
    query = request.query_params
    try:
        ctx = open_context(query.get("source"), query.get("from"), query.get("to"))
    except calc_entry.NoRevision:
        selected = calc_entry.default_period(query.get("from"), query.get("to"))
        from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision

        # 멈춘 회차와 같은 자리 꼴 — 빈 상태 글이라 마크 대신 회색 한 줄 「공식버전 없음」
        # (지금 place_html · empty_state_html) · 알림은 SC-01 하나(data_error_note 빈 상태 갈래).
        # 빈 상태는 원문으로 가른다 — 새 화면 낱말은 거절 글(`_message`) · 알림(`react_note`)에만.
        message = _stop_message(NoActiveRevision(NO_OFFICIAL_MESSAGE))
        blocks = _stopped(
            {
                f"{VIEW}/title": {"items": [TITLE]},
                f"{VIEW}/kinds": {"items": [[name, label] for name, label in DATASETS.items()]},
                f"{VIEW}/conditions": _conditions(None, selected, ("selected", *selected)),
            },
            message,
        )
        meta = {**served_meta(), "period": list(selected), "revision": None, "source": None}
        return _reply({"blocks": blocks, "meta": meta, "table": None})
    except calc_entry.SourceError as error:
        return _refuse(error.status, error.code, error.message)
    blocks = view_blocks(ctx, dataset, query.getlist("process"), query.get("origin"))
    table = None
    if dataset != STEP_VIEW and f"{VIEW}/error" not in blocks:
        table = table_info(ctx, dataset, template(ctx, dataset))
    meta = {
        **served_meta(),
        "period": list(ctx.selected),
        "effective": None if ctx.effective is None else list(ctx.effective),
        "revision": ctx.base.revision_id,
        "source": ctx.base.source.text,
    }
    data = {
        "blocks": blocks,
        "meta": meta,
        "table": table,
        "step": {"texts": dict(STEP_TEXTS)} if dataset == STEP_VIEW else None,
        "edit": {
            "edit_id": ctx.edit.edit_id,
            "content_token": ctx.edit.content_token,
            # 공용 표시순서 지문 — 바뀌면 화면이 열린 편집 표를 다시 열어 새 차례로 세운다.
            "order_digest": ctx.order_digest,
            "epoch": ctx.edit.epoch,
            "changed": sorted(ctx.edit.changed),
        },
    }
    versions = {
        "content_token": ctx.edit.content_token,
        "revision_id": ctx.base.revision_id,
        "scenario_id": ctx.base.scenario_id,
    }
    return _reply(data, versions=versions)


def view_route(request: Request) -> JSONResponse:
    """GET /views/reference-data — 지금 화면 기본 종류(UPEH)."""
    return _view(request, DEFAULT_DATASET)


def view_dataset_route(request: Request) -> JSONResponse:
    """GET /views/reference-data/{종류} — 표 아홉 · STEP."""
    return _view(request, str(request.path_params["dataset"]))


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > grid_drafts.BODY_LIMIT:
        raise ReferenceError(413, "too_large", "보낸 글이 너무 큽니다.")
    if not raw:
        return {}
    import json

    try:
        value = json.loads(raw)
    except ValueError as error:
        raise ReferenceError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise ReferenceError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


async def _call(work: Callable[..., Any], *args: Any) -> JSONResponse:
    from capa_simulation.api import calc_entry

    try:
        data = await run_in_threadpool(work, *args)
    except ReferenceError as error:
        return _refuse(error.status, error.code, error.message)
    except calc_entry.NoRevision:
        return _refuse(409, "no_official", "공식버전이 없어 편집할 표가 없습니다.")
    except calc_entry.SourceError as error:
        return _refuse(error.status, error.code, error.message)
    return _reply(data)


async def open_grid_route(request: Request) -> JSONResponse:
    """POST /reference-data/grids {table, source?, from?, to?} — 이 화면 양식으로 편집 표를 연다."""
    try:
        body = await _body(request)
    except ReferenceError as error:
        return _refuse(error.status, error.code, error.message)
    return await _call(
        open_grid,
        str(body.get("table") or ""),
        _text(body.get("source")),
        _text(body.get("from")),
        _text(body.get("to")),
    )


async def apply_grid_route(request: Request) -> JSONResponse:
    """POST /reference-data/grids/{번호}/apply {expected_rev} — 편집본에 적용(저장 아님)."""
    try:
        body = await _body(request)
    except ReferenceError as error:
        return _refuse(error.status, error.code, error.message)
    return await _call(apply_grid, str(request.path_params["draft_id"]), body.get("expected_rev"))


async def undo_apply_route(request: Request) -> JSONResponse:
    """POST /reference-data/grids/{번호}/undo-apply {} — 그 표 마지막 적용을 되돌린다(grid-09)."""
    return await _call(undo_apply_grid, str(request.path_params["draft_id"]))


async def paste_route(request: Request) -> JSONResponse:
    """POST /reference-data/paste/{표} {text, source?, from?, to?} — 붙여넣기 적용."""
    try:
        body = await _body(request)
    except ReferenceError as error:
        return _refuse(error.status, error.code, error.message)
    return await _call(
        paste,
        str(request.path_params["table"]),
        str(body.get("text") or ""),
        _text(body.get("source")),
        _text(body.get("from")),
        _text(body.get("to")),
    )


async def template_csv_route(request: Request) -> Response:
    """GET /reference-data/template/{표}.csv — 양식 CSV(전체 표)."""
    from capa_simulation.api import calc_entry

    query = request.query_params
    try:
        name, data = await run_in_threadpool(
            template_csv,
            str(request.path_params["table"]),
            query.get("source"),
            query.get("from"),
            query.get("to"),
            query.get("edit"),
        )
    except ReferenceError as error:
        return _refuse(error.status, error.code, error.message)
    except calc_entry.SourceError as error:
        return _refuse(error.status, error.code, error.message)
    return Response(
        data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


async def steps_route(request: Request) -> JSONResponse:
    """POST /reference-data/steps {action, route_id, new_mcp?, new_step?, confirmed?, 계산 대상}."""
    try:
        body = await _body(request)
    except ReferenceError as error:
        return _refuse(error.status, error.code, error.message)
    return await _call(step_change, body)


def routes() -> list[Route]:
    """`/api/v1` 아래에 꽂는 경로 — `api_app()` 의 끝 `/{rest:path}` 보다 앞에 둔다."""
    return [
        Route(f"/views/{VIEW_PATH}", view_route, methods=["GET"]),
        Route(f"/views/{VIEW_PATH}/{{dataset}}", view_dataset_route, methods=["GET"]),
        Route("/reference-data/grids", open_grid_route, methods=["POST"]),
        Route("/reference-data/grids/{draft_id}/apply", apply_grid_route, methods=["POST"]),
        Route("/reference-data/grids/{draft_id}/undo-apply", undo_apply_route, methods=["POST"]),
        Route("/reference-data/paste/{table}", paste_route, methods=["POST"]),
        Route("/reference-data/template/{table}.csv", template_csv_route, methods=["GET"]),
        Route("/reference-data/steps", steps_route, methods=["POST"]),
    ]
