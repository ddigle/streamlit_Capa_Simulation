# Purpose: 생산 계획 화면 값(편집 양식 · 환산 월 표 그림 · CSV · 알림)을 세션 없이 짓는다.

"""생산 계획 창구 몫의 계산 · 그림 · 글(`api.production_plan` 이 부른다).

지금 화면 `app_pages/load_conversion.py` 가 부르는 함수 그대로다 — 편집 양식(`get_plan_edit_table` ·
`get_yield_edit_tables`), 환산(`get_monthly_volume` · `filter_edp_plan` · `load_exclusions`), 월 표
그림(`components/grouped_monthly_table` 의 짓는 몫 +
`monthly_table_base.build_split_table_figures`),
CSV(`build_grouped_monthly_export`). 화면 파일은 import 하면 화면을 그려 부를 수 없어, 화면 파일 안
글(알림 · 단위 · 집계 이름)과 작은 규칙(`_report_excluded_plans` · `_report_locked_yield_rows` ·
`_removed_yield_note` · 유효 기간)은 여기 한 벌을 더 두고 `tests/test_web_production_plan.py` 가
화면
파일의 같은 이름과 묶는다(Static Capa 와 같은 꼴 — 보일 값 떼기 아침 물음 m3 「ㄴ」 이 정해지면 한
벌로 합친다).

환산 월 표 그림만 줄 · 머리 높이가 지금 화면과 다르다 — React 판은 같은 화면 PKG PLAN · 수율 편집
그리드와 같은 보통 단계(30px — `api/react_tokens.row_steps`, 12-07 density (가))로 그림을 다시 잰다
(`sized_table_spec`). 지금 앱 월 표 짓는 함수는 그대로 27 · 36 이다.

덩이 id 는 지문 등록표(`scripts/fp_registry.json`)의 id 그대로다. 계산 함수 import 는 함수 안에 둔다
(`calc_entry` 머리말 — Streamlit 몫).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Literal

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource
    from capa_simulation.services.edit_grid import GridIndex, GridSpec

VIEW: Final = "load_conversion"
TITLE: Final = "생산 계획"
PLAN_TABLE: Final = "RQ_PKG_PLAN"
YIELD_TABLE: Final = "RQ_YLD"
# 탭 이름(아이콘 없이) — 화면 파일 `CONVERSION_TAB_NAME` · `PKG_PLAN_TAB_NAME` · `YIELD_TAB_NAME`.
CONVERSION_TAB_NAME: Final = "환산"
PKG_PLAN_TAB_NAME: Final = "PKG PLAN"
YIELD_TAB_NAME: Final = "수율"
# 탭 단추(아이콘 · 이름) — 화면 파일 `TAB_LABELS` 의 `:material/…:` 를 나눈 꼴.
TABS: Final = (
    ("calculate", CONVERSION_TAB_NAME),
    ("edit_calendar", PKG_PLAN_TAB_NAME),
    ("percent", YIELD_TAB_NAME),
)
TABLE_TITLES: Final[Mapping[str, str]] = {
    PLAN_TABLE: PKG_PLAN_TAB_NAME,
    YIELD_TABLE: YIELD_TAB_NAME,
}
EMPTY_PLAN_MESSAGE: Final = "선택 범위에 PKG PLAN 데이터가 없습니다."
ERROR_CODE: Final = "ST-20"
# 화면 머리 문맥(`load_page_context`)을 못 열었을 때 그 예외 글 앞 머리 — 화면 파일
# `render_data_error(f"기준정보를 불러오지 못했습니다: …", code="ST-20")` 와 같은 글(시험이 묶는다).
CONTEXT_STOP_PREFIX: Final = "기준정보를 불러오지 못했습니다: "
# 화면 글 — 화면 파일과 같은 값(시험이 묶는다).
EXCLUDED_PLAN_TITLE: Final = "제외한 계획"
EXCLUDED_PLAN_CSV_LABEL: Final = "제외한 계획 전체 CSV 내려받기"
LOCKED_YIELD_TITLE: Final = "편집 불가 수율 행"
LOCKED_YIELD_CSV_LABEL: Final = "편집 불가 수율 행 전체 CSV 내려받기"
LOCKED_YIELD_FILE_NAME: Final = "Capa_Locked_Yield_Rows.csv"
EXCLUDED_PLAN_GUIDE: Final = (
    "기준정보(수율·Chip 구성 등)가 없어 계산에서 제외한 계획은 그 기준정보를 채우면 환산과 "
    "소요대수에 반영됩니다. 생산수량이 빈 계획은 계획 없음(0)으로 봤습니다."
)
LOCKED_YIELD_GUIDE: Final = (
    "원천 수율 값이 비었거나 0 이하·100% 초과인 행은 표에서 값을 뺐습니다(편집 불가 — 그 달 칸이 "
    "빈칸으로 보입니다). 값이 빈 행은 환산에서 빠지고, 0 이하·100% 초과 행은 Chip·Wafer 환산과 "
    "HOME·소요대수·확보율 계산을 멈춥니다. 그 달 칸에 EDS·BE 를 모두 넣어 적용하면 고쳐집니다 — "
    "비워 두면 원본 그대로 남습니다."
)
CONDITION_CARD_LABEL: Final = "환산 조건"
CONDITION_CARD_ICON: Final = "tune"
DEMAND_BASES: Final = ("PKG", "Chip", "Wafer", "Density")
AGGREGATED_BASES: Final = frozenset({"Chip", "Wafer"})
UNITS: Final[Mapping[str, str]] = {"PKG": "Kea", "Chip": "Kea", "Wafer": "매", "Density": "억Gb"}
AGGREGATION_LABEL: Final = "집계 기준"
AGGREGATION_LOCKED_HELP: Final = (
    "PKG · Density 는 두 기준의 값이 같습니다 — Chip · Wafer 에서 고릅니다."
)
HOME_AGGREGATION_FILE_TAIL: Final = "_HOME"
PLAN_APPLY_HELP: Final = "누르면 환산·소요대수·확보율과 홈 대시보드가 이 계획으로 다시 계산됩니다."
YIELD_APPLY_HELP: Final = "누르면 환산수량과 다른 페이지의 산출값이 이 수율로 다시 계산됩니다."
VIRTUAL_DROP_HELP: Final = (
    "편집을 남기려면 먼저 그 표의 「변경사항 적용」 을 누릅니다. 붙여넣기는 등록한 뒤 다시 "
    "붙여넣어도 됩니다."
)
PLAN_PASTE_APPLY_LABEL: Final = "붙여넣기 올리기"
EMPTY_TABLE_TEXT: Final = "표시할 환산 데이터가 없습니다."
EMPTY_MONTH_TEXT: Final = "표시할 월별 환산 데이터가 없습니다."

Aggregation = Literal["total", "home"]


def dummy_series_names() -> str:
    from capa_simulation.services.product_type import DUMMY_SERIES_DIVISIONS_BY_PRODUCT_TYPE

    return " · ".join(
        f"{product_type} 의 {' · '.join(names)}"
        for product_type, names in DUMMY_SERIES_DIVISIONS_BY_PRODUCT_TYPE.items()
        if names
    )


def aggregation_names() -> dict[str, str]:
    from capa_simulation.services.load_calculator import (
        MONTHLY_AGGREGATION_HOME,
        MONTHLY_AGGREGATION_TOTAL,
    )

    return {MONTHLY_AGGREGATION_TOTAL: "산출 기준 총량", MONTHLY_AGGREGATION_HOME: "HOME 집계 기준"}


def aggregation_help() -> str:
    return (
        "산출 기준 총량은 모든 `WF 구분` 행의 합으로, 소요대수 · 확보율이 읽는 부하량과 같습니다. "
        f"HOME 집계 기준은 HOME 「Wafer 계획」 처럼 Dummy 계열({dummy_series_names()}) 행을 뺀 "
        "합입니다."
    )


def home_caption_help() -> str:
    return (
        f"Dummy 계열({dummy_series_names()}) 행을 뺀 합 — HOME 「Wafer 계획」 과 같은 집계입니다."
    )


# --------------------------------------------------------------------------- 기간 · 양식
def effective_period(base: CalcSource, selected: tuple[int, int]) -> tuple[int, int]:
    """고른 조회기간 ∩ 리비전 `RQ_PKG_PLAN` 범위 — `page_bootstrap.resolve_effective_months` 와 같은
    셈 · 같은 거절 글(사이드바 표지 쓰기만 뺀다)."""
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range

    first, last = available_month_range(base.reference_tables[PLAN_TABLE], PLAN_TABLE)
    start, end = max(selected[0], first), min(selected[1], last)
    if start > end:
        raise ValueError(
            f"{EMPTY_PLAN_MESSAGE} (데이터 범위 {month_label(first)}–{month_label(last)})"
        )
    return start, end


@dataclass(frozen=True)
class PlanTables:
    """한 판(편집본 내용 · 기간)의 편집 양식 — PKG PLAN 원본 · 그리드 양식, 수율 양식 · 잠근 행."""

    start: int
    end: int
    plan_rows: pd.DataFrame
    yield_rows: pd.DataFrame
    default_plan: pd.DataFrame
    plan_source: pd.DataFrame
    plan_template: pd.DataFrame
    yield_template: pd.DataFrame | None
    locked: pd.DataFrame
    yield_error: str | None
    order_digest: str


def plan_tables(
    base: CalcSource,
    active: Mapping[str, Any],
    period: tuple[int, int],
    *,
    staged: pd.DataFrame | None = None,
) -> PlanTables:
    """지금 화면 본문 앞머리와 같은 차례 — 편집 양식은 (기준정보 판 · 내용 토큰 · 기간) + 표시순서
    지문 키 캐시(`get_plan_edit_table` · `get_yield_edit_tables`)."""
    from capa_simulation.components.plan_grid import zero_as_blank
    from capa_simulation.scenario_state import scenario_month_table
    from capa_simulation.services.load_calculator import PLAN_EDITOR_DIMENSIONS
    from capa_simulation.services.simulation_cache import (
        display_order_digest,
        get_plan_edit_table,
        get_prepared_display_order,
        scenario_content_key,
    )

    start, end = period
    references = base.reference_tables
    plan_rows = scenario_month_table(active, PLAN_TABLE, start, end)  # type: ignore[arg-type]
    order_digest = display_order_digest(references["RQ_DISPLAY_ORDER"])
    prepared = get_prepared_display_order(references["RQ_DISPLAY_ORDER"])
    # 편집표 키(선언을 접지 않는다 — AGENTS 5장 44)는 편집표 원본 칸에만 넘긴다.
    default_plan = get_plan_edit_table(
        scenario_content_key(base.reference_version, active, start, end),
        order_digest,
        _plan=plan_rows,
        _display_order=prepared,
    )
    yield_rows, yield_template, locked, yield_error = yield_tables(base, active, period)
    source = default_plan
    if staged is not None and set(PLAN_EDITOR_DIMENSIONS).issubset(staged.columns):
        source = staged
    return PlanTables(
        start=start,
        end=end,
        plan_rows=plan_rows,
        yield_rows=yield_rows,
        default_plan=default_plan,
        plan_source=source,
        plan_template=zero_as_blank(source, PLAN_EDITOR_DIMENSIONS),
        yield_template=yield_template,
        locked=locked,
        yield_error=yield_error,
        order_digest=order_digest,
    )


def yield_tables(
    base: CalcSource, active: Mapping[str, Any], period: tuple[int, int]
) -> tuple[pd.DataFrame, pd.DataFrame | None, pd.DataFrame, str | None]:
    """수율 (원천 조각, 양식, 잠근 행, 세우지 못한 까닭) — 지금 화면 본문 앞머리처럼 열린 탭과
    상관없이 세워 본다(`get_yield_edit_tables` 키 캐시). 못 세우면 양식 None · 까닭 글."""
    import pandas as pd

    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.scenario_state import scenario_month_table
    from capa_simulation.services.load_calculator import YIELD_KEYS, YIELD_VALUE_COLUMNS
    from capa_simulation.services.simulation_cache import (
        display_order_digest,
        get_prepared_display_order,
        get_yield_edit_tables,
        scenario_content_key,
    )

    start, end = period
    references = base.reference_tables
    yield_rows = scenario_month_table(active, YIELD_TABLE, start, end)  # type: ignore[arg-type]
    order_digest = display_order_digest(references["RQ_DISPLAY_ORDER"])
    prepared = get_prepared_display_order(references["RQ_DISPLAY_ORDER"])
    locked = pd.DataFrame(columns=[*YIELD_KEYS, *YIELD_VALUE_COLUMNS])
    try:
        # 편집표 키(선언을 접지 않는다)는 편집표 원본 칸에만 넘긴다.
        template, locked = get_yield_edit_tables(
            scenario_content_key(base.reference_version, active, start, end),
            order_digest,
            _yield_data=yield_rows,
            _display_order=prepared,
        )
    except ValueError as exc:
        return yield_rows, None, locked, bootstrap_error_message(exc)
    return yield_rows, template, locked, None


def yield_stop_note(error: str | None) -> dict[str, Any] | None:
    """수율 표를 세우지 못한 회차의 ST-20 사건 알림(수율 탭 몫) — 지금 화면은 수율 탭 구역이 숨은
    탭에서도 그 멈춤 글을 그려(`_render_yield_scope`) 어느 탭을 열든 화면 알림에 선다."""
    if error is None:
        return None
    return data_error_note(yield_stop_text(error), tab=YIELD_TAB_NAME)


def grid_spec(table: str, template: pd.DataFrame) -> GridSpec:
    """`plan_grid.build` 와 같은 규격(표 · 이름 · 분류 칸 · 월 칸 · 값 꼴)."""
    from capa_simulation.components.plan_grid import FORMATS
    from capa_simulation.services.edit_grid import GridSpec
    from capa_simulation.services.load_calculator import (
        PLAN_EDITOR_DIMENSIONS,
        YIELD_EDITOR_DIMENSIONS,
    )

    dimensions = PLAN_EDITOR_DIMENSIONS if table == PLAN_TABLE else YIELD_EDITOR_DIMENSIONS
    months = tuple(str(column) for column in template.columns if column not in dimensions)
    return GridSpec(table, TABLE_TITLES[table], tuple(dimensions), months, FORMATS[table])


def key_columns(spec: GridSpec) -> list[dict[str, str]]:
    """분류 칸 머리 — 다른 표와 같은 짧은 이름(「양산구분」 → 「양산」, `plan_grid._shell`)."""
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS

    return [{"name": name, "label": COLUMN_LABELS.get(name, name)} for name in spec.key_columns]


def grid_body(template: pd.DataFrame, spec: GridSpec) -> tuple[dict[str, Any], GridIndex]:
    """그리드 껍데기 본문(지금 앱 `edit_grid_payload.build_base` + `plan_grid._shell` 의 머리 글과
    같은 꼴 — 지문 대조 재료)."""
    from capa_simulation.services.edit_grid import build_index
    from capa_simulation.services.edit_grid_payload import encode_table

    index = build_index(template, spec)
    body = encode_table(template, spec, None, index)
    body["keyCols"] = key_columns(spec)
    return body, index


def template_digest(template: pd.DataFrame | None, *, ordered: bool = True) -> str:
    """그리드 양식 내용 지문 — 같으면 초안이 같은 칸에 붙는다(지금 `_grid_template_digest`).

    `ordered=False` 는 줄 차례를 뺀 지문이다 — 표시순서만 바뀐 양식에도 초안은 업무 키라 제 칸에
    붙는다(지금 `order_free_keys` — 줄 차례만 바뀐 회차에는 초안을 남긴다)."""
    if template is None:
        return "-"
    from capa_simulation.services.simulation_cache import frame_digest

    frame = template
    if not ordered:
        keys = [str(column) for column in template.columns if not _is_month(column)]
        try:
            frame = template.sort_values(keys, kind="stable").reset_index(drop=True)
        except TypeError:
            frame = template
    return frame_digest(frame)[:16]


def _is_month(column: object) -> bool:
    text = str(column)
    return len(text) == 6 and text.isdigit()


# --------------------------------------------------------------------------- 알림
@dataclass(frozen=True)
class Scope:
    """상태 알림 지문 범위 — `state_alerts.simulation_scope` 와 같은 꼴(이름표는 입구 값)."""

    scope: dict[str, object]
    label: str


def scope_of(base: CalcSource, active: Mapping[str, Any], period: tuple[int, int]) -> Scope:
    from capa_simulation.components.state_alerts import UNSAVED_LABEL
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.month_columns import month_label

    token = str(active["content_token"])
    parts = [f"{base.scenario_name} · r{base.revision_no}"]
    if not is_pristine_content_token(token):
        parts.append(UNSAVED_LABEL)
    parts.append(f"{month_label(period[0])}–{month_label(period[1])}")
    return Scope({"token": token, "period": [int(period[0]), int(period[1])]}, " · ".join(parts))


def _page(note: Mapping[str, Any]) -> dict[str, Any]:
    """화면 · 주소를 단 알림 표지(세션 없이 지었으므로 — 지금 `current_page()` 가 다는 값)."""
    return {**note, "page": TITLE, "href": VIEW}


def _clipped_sentence(table: Mapping[str, Any], *, tab: str, csv_label: str) -> str:
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.components.state_alerts import clipped_label
    from capa_simulation.services.korean_particle import direction_particle

    return (
        f"Alarm 표는 {clipped_label(table)} — 전체는 {tab} 탭 맨 아래 "  # type: ignore[arg-type]
        f"{quoted(csv_label)}{direction_particle(csv_label)} 받습니다."
    )


def excluded_plans_note(
    excluded: pd.DataFrame, *, scope: Scope, file_name: str
) -> tuple[dict[str, Any], bool]:
    """`_report_excluded_plans` 와 같은 상태 알림 `ST-05`(안 그림)와 표가 잘렸는가."""
    from capa_simulation import alerts
    from capa_simulation.components.state_alerts import (
        ALARM_ROW_PLACE,
        alarm_table_place,
        alert_table,
        table_clipped,
    )
    from capa_simulation.services.load_calculator import PLAN_QUANTITY_BLANK_REASON

    blank = (
        int(excluded["누락 기준정보"].eq(PLAN_QUANTITY_BLANK_REASON).sum())
        if not excluded.empty
        else 0
    )
    missing = len(excluded) - blank
    table = (
        None
        if excluded.empty
        else alert_table(
            excluded,
            title=EXCLUDED_PLAN_TITLE,
            file_name=file_name,
            column_help={"누락 기준정보": EXCLUDED_PLAN_GUIDE},
            clip=True,
        )
    )
    clipped = table is not None and table_clipped(table)
    sentences = []
    if table is not None and clipped:
        sentences.append(
            _clipped_sentence(table, tab=CONVERSION_TAB_NAME, csv_label=EXCLUDED_PLAN_CSV_LABEL)
        )
    if missing:
        sentences.append(
            f"기준정보가 없어 계산에서 제외한 계획이 {missing:,}건 있습니다. "
            f"목록({alarm_table_place(EXCLUDED_PLAN_TITLE)})의 기준정보를 채우면 환산과 소요대수에 "
            "반영됩니다."
        )
    if blank:
        sentences.append(f"생산수량이 빈 계획 {blank:,}건은 계획 없음(0)으로 봤습니다.")
    note = alerts.state_note(
        "ST-05",
        scope=scope.scope,
        content=[missing, blank],
        active=not excluded.empty,
        text=f"환산에서 빠진 계획 {len(excluded):,}건 — 목록: {ALARM_ROW_PLACE}",
        full=" ".join(sentences),
        scope_label=scope.label,
        tab=CONVERSION_TAB_NAME,
        tables=[table],
        pageless=True,
    )
    return _page(note), clipped


def locked_yield_note(locked: pd.DataFrame, *, scope: Scope) -> tuple[dict[str, Any], bool]:
    """`_report_locked_yield_rows` 와 같은 상태 알림 `ST-06`(수율 탭이 열린 때 — 안 그림)."""
    from capa_simulation import alerts
    from capa_simulation.components.state_alerts import (
        alarm_table_place,
        alert_table,
        table_clipped,
    )
    from capa_simulation.services.load_calculator import (
        YIELD_KEYS,
        YIELD_LOCK_REASON_COLUMN,
        YIELD_VALUE_COLUMNS,
    )

    columns = [*YIELD_KEYS, *YIELD_VALUE_COLUMNS, YIELD_LOCK_REASON_COLUMN]
    table = (
        None
        if locked.empty
        else alert_table(
            locked[columns],
            title=LOCKED_YIELD_TITLE,
            file_name=LOCKED_YIELD_FILE_NAME,
            column_help={YIELD_LOCK_REASON_COLUMN: LOCKED_YIELD_GUIDE},
            clip=True,
        )
    )
    clipped = table is not None and table_clipped(table)
    sentences = []
    if table is not None and clipped:
        sentences.append(
            _clipped_sentence(table, tab=YIELD_TAB_NAME, csv_label=LOCKED_YIELD_CSV_LABEL)
        )
    sentences.append(
        f"원천 수율 행 {len(locked):,}개(목록: {alarm_table_place(LOCKED_YIELD_TITLE)}) — "
        f"{LOCKED_YIELD_GUIDE}"
    )
    note = alerts.state_note(
        "ST-06",
        scope=scope.scope,
        content=len(locked),
        active=not locked.empty,
        text=(
            f"수율 표에서 값을 뺀 원천 행 {len(locked):,}개 — 그 달 EDS·BE 를 넣어 적용하면 고쳐짐"
        ),
        full=" ".join(sentences),
        scope_label=scope.label,
        tab=YIELD_TAB_NAME,
        tables=[table],
        pageless=True,
    )
    return _page(note), clipped


def data_error_note(message: str, *, tab: str = "") -> dict[str, Any]:
    """「데이터 Error」 사건 알림(`render_data_error(..., code="ST-20")` 의 표지 — 안 그림)."""
    from capa_simulation.components.data_error_mark import data_error_note as note_of

    note = note_of(message, code=ERROR_CODE, tab=tab)
    if not note.get("page"):
        note["page"], note["href"] = TITLE, VIEW
    return dict(note)


def error_place(message: str) -> dict[str, Any]:
    """오류 자리 한 칸(`data_error_mark.place_html` 과 같은 갈래) — 빈 상태 글이면 회색 한
    줄(`line`), 아니면 「데이터 Error」 마크 두 칸(`mark` · `next`). 오류 글은 알림으로만 간다."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.page_bootstrap import empty_state

    state = empty_state(message)
    return {
        "mark": None if state is not None else MARK_LABEL,
        "next": None if state is not None else MARK_NEXT,
        "line": None if state is None else state.line,
    }


def locked_yield_csv(locked: pd.DataFrame) -> bytes:
    from capa_simulation.services.excel_csv import excel_csv_bytes
    from capa_simulation.services.load_calculator import (
        YIELD_KEYS,
        YIELD_LOCK_REASON_COLUMN,
        YIELD_VALUE_COLUMNS,
    )

    columns = [*YIELD_KEYS, *YIELD_VALUE_COLUMNS, YIELD_LOCK_REASON_COLUMN]
    return excel_csv_bytes(locked[columns])


# --------------------------------------------------------------------------- 환산
@dataclass(frozen=True)
class ConversionChoice:
    """사이드바 「환산 조건」 값(브라우저 화면 값 — 결정 7)."""

    basis: str = "PKG"
    aggregation: str = "total"
    detail: bool = False
    edp: bool = False

    @property
    def locked(self) -> bool:
        return self.basis not in AGGREGATED_BASES

    @property
    def effective_aggregation(self) -> str:
        """잠긴 소요기준(PKG · Density)에서는 늘 총량 — 화면 파일 `aggregation` 셈과 같다."""
        from capa_simulation.services.load_calculator import (
            MONTHLY_AGGREGATION_HOME,
            MONTHLY_AGGREGATION_TOTAL,
        )

        if not self.locked and self.aggregation == MONTHLY_AGGREGATION_HOME:
            return MONTHLY_AGGREGATION_HOME
        return MONTHLY_AGGREGATION_TOTAL


@dataclass(frozen=True)
class Conversion:
    """환산 한 판 — 덩이 · CSV 가 함께 쓴다."""

    start: int
    end: int
    choice: ConversionChoice
    monthly: pd.DataFrame
    classification: list[str]
    excluded: pd.DataFrame
    csv_name: str
    csv: bytes
    excluded_name: str
    unit: str
    decimals: int
    caption: str
    caption_help: str | None


def with_unsaved_tail(file_name: str, unsaved: bool) -> str:
    """`edit_file_tail.edited_file_name` 와 같은 꼬리 — 판정은 세션 칸 대신 편집본 내용 토큰."""
    from capa_simulation.components.edit_file_tail import with_unsaved_tail as tail

    return tail(file_name) if unsaved else file_name


def conversion(
    base: CalcSource,
    active: Mapping[str, Any],
    period: tuple[int, int],
    choice: ConversionChoice,
    *,
    unsaved: bool,
) -> Conversion:
    """환산 탭 본문과 같은 차례로 계산한다. 막히면 ValueError(화면 파일은 그 글로 ST-20)."""
    from capa_simulation.components.grouped_monthly_table import build_grouped_monthly_export
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.scenario_state import scenario_month_table, scenario_table
    from capa_simulation.services.excel_csv import excel_csv_bytes
    from capa_simulation.services.load_calculator import (
        CLASSIFICATION_COLUMNS,
        MONTHLY_AGGREGATION_HOME,
        filter_edp_plan,
        load_exclusions,
    )
    from capa_simulation.services.product_type import WF_DIVISION_COLUMN
    from capa_simulation.services.simulation_cache import get_monthly_volume

    start, end = period
    aggregation = choice.effective_aggregation
    plan = filter_edp_plan(
        scenario_month_table(active, PLAN_TABLE, start, end),  # type: ignore[arg-type]
        choice.edp,
    )
    monthly = get_monthly_volume(
        plan=plan,
        yield_data=scenario_month_table(active, YIELD_TABLE, start, end),  # type: ignore[arg-type]
        chip_qty=scenario_table(active, "RQ_CHIP_QTY"),  # type: ignore[arg-type]
        demand_basis=choice.basis,  # type: ignore[arg-type]
        detailed=choice.detail,
        density_data=scenario_table(active, "RQ_CHIP_EQ"),  # type: ignore[arg-type]
        display_order=base.reference_tables["RQ_DISPLAY_ORDER"],
        aggregation=aggregation,  # type: ignore[arg-type]
    )
    excluded = load_exclusions(monthly)
    excluded_name = with_unsaved_tail(f"Capa_Conversion_Excluded_Plans_{start}_{end}.csv", unsaved)
    unit = UNITS[choice.basis]
    decimals = 2 if choice.basis == "Density" else 0
    caption = f"단위: {unit}"
    caption_help: str | None = None
    if choice.basis in AGGREGATED_BASES:
        caption = f"{caption} · {aggregation_names()[aggregation]}"
    if aggregation == MONTHLY_AGGREGATION_HOME:
        caption_help = home_caption_help()
    tail = HOME_AGGREGATION_FILE_TAIL if aggregation == MONTHLY_AGGREGATION_HOME else ""
    wanted = set(CLASSIFICATION_COLUMNS)
    if choice.detail:
        wanted.add(WF_DIVISION_COLUMN)
    classification = [column for column in monthly.columns if column in wanted]
    export = build_grouped_monthly_export(
        monthly, classification_columns=classification, column_labels=COLUMN_LABELS
    )
    csv = excel_csv_bytes(export, float_format=f"%.{decimals}f")
    csv_name = with_unsaved_tail(f"Capa_Conversion_{choice.basis}{tail}_{start}_{end}.csv", unsaved)
    return Conversion(
        start,
        end,
        choice,
        monthly,
        classification,
        excluded,
        csv_name,
        csv,
        excluded_name,
        unit,
        decimals,
        caption,
        caption_help,
    )


@dataclass(frozen=True)
class SplitTable:
    """월 표 그림 한 쌍(분류 칸 · 월 칸 — `figure_payload` 가 받는 spec)과 자리 값(분류 폭 · 바닥
    폭 · 월 칸 수) · 머리 줄 글(`head` — 화면이 표를 내렸을 때 같은 글로 다시 세워 붙인다)."""

    labels: Any
    months: Any
    widths: list[float]
    floor_px: int
    month_count: int
    head: dict[str, Any]


# 월 표 머리 글 크기 — `build_split_table_figures` 의 머리 글자 trace 와 같은 값.
SPLIT_HEAD_FONT_PX: Final = 14

# 그림 머리 글자 trace(scatter · `middle center`)는 기준선을 점보다 글자 크기의 이 배수만큼 아래에
# 놓는다(plotly.js `textPointPosition` — 0.75em − 0.5em, 글꼴과 무관). `plotly_layout.table_text_y`
# 설명과 같은 값.
SCATTER_TEXT_BASELINE_EM: Final = 0.25


def sized_table_spec(
    figure: Any, *, row_count: int, row_px: float, header_px: float
) -> dict[str, Any]:
    """월 표 그림 하나를 줄 높이 `row_px` · 머리 높이 `header_px` 로 다시 잰 spec.

    지금 앱 짓는 함수(`build_split_table_figures` + `_add_table_grid`)는 줄 · 머리 높이가 모듈
    상수(27 · 36)라 그 그림을 받아 세로 자리만 옮긴다. 세로로 높이에 매인 것은 넷이다 — 그림 높이 ·
    표 머리 · 칸 높이, 머리 글자 축 범위(그림 위에서 잰 px — 글자 자리는 칸 위 모서리에서 재므로
    그대로), 종이 좌표 도형(머리 띠 · 머리 밑줄 · 묶음 가로선 · 테두리 · 세로선)의 y. 도형 y 는
    머리 안은 머리 높이 비율로, 본문은 줄 높이 비율로 옮긴다 — 줄 경계에 선 선은 같은 줄 경계로
    간다. 높이를 상수 그대로 넘기면 받은 그림과 같다."""
    from capa_simulation.api.figures import spec_of
    from capa_simulation.components.monthly_table_base import HEADER_HEIGHT_PX, ROW_HEIGHT_PX

    spec = spec_of(figure)
    rows = max(row_count, 1)
    before = HEADER_HEIGHT_PX + rows * ROW_HEIGHT_PX
    after = header_px + rows * row_px

    def moved(y: float) -> float:
        top = (1 - y) * before
        if top <= HEADER_HEIGHT_PX:
            top = top * header_px / HEADER_HEIGHT_PX
        else:
            top = header_px + (top - HEADER_HEIGHT_PX) * row_px / ROW_HEIGHT_PX
        return 1 - top / after

    layout = spec.setdefault("layout", {})
    layout["height"] = after
    if isinstance(layout.get("yaxis"), dict) and "range" in layout["yaxis"]:
        layout["yaxis"]["range"] = [after, 0]
    for trace in spec.get("data") or []:
        if trace.get("type") == "table":
            trace.setdefault("header", {})["height"] = header_px
            trace.setdefault("cells", {})["height"] = row_px
    for shape in layout.get("shapes") or []:
        if shape.get("yref") != "paper":
            continue
        for key in ("y0", "y1"):
            if isinstance(shape.get(key), int | float):
                shape[key] = moved(float(shape[key]))
    return spec


def split_table(done: Conversion) -> SplitTable | None:
    """`render_grouped_monthly_table` 의 짓는 몫 그대로(그리는 몫 `render_split_scroll_table` 은
    브라우저가 한다)에 줄 · 머리 높이만 보통 단계(`react_tokens.row_steps` — 같은 화면 PKG PLAN ·
    수율 편집 그리드 줄과 같은 간격)로 다시 잰다. 빈 결과면 None — 화면은 그 자리에 캡션 한 줄."""
    from capa_simulation.api.react_tokens import row_steps
    from capa_simulation.components import grouped_monthly_table as grouped
    from capa_simulation.components.monthly_table_base import (
        COLUMN_LABELS,
        build_split_table_figures,
        classification_floor_px,
        classification_widths,
        header_label,
        month_label,
        quarter_key,
    )
    from capa_simulation.components.plotly_layout import table_text_y

    data = done.monthly
    classification = done.classification
    months = [column for column in data.columns if column not in classification]
    if data.empty or not months:
        return None
    display = grouped._build_display_rows(data, classification, months, None)
    widths = classification_widths(display.classification_values, classification, COLUMN_LABELS)
    # 머리 글 — 그림 머리(굵게 · 줄바꿈 없는 공백)와 같은 글을 맨 글로도 낸다(보드 답 MA-FIT
    # 줄 7 가 — 표를 내리면 화면이 이 글로 머리 줄을 다시 세워 붙인다. 그림 안 머리는 붙일 수
    # 없다).
    label_heads = [str(COLUMN_LABELS.get(column, column)) for column in classification]
    month_heads = [month_label(month) for month in months]
    label_figure, month_figure = build_split_table_figures(
        classification_headers=[header_label(text) for text in label_heads],
        classification_values=display.classification_values,
        classification_fill_colors=grouped._classification_fill_colors(display, classification),
        column_widths=widths,
        month_headers=[header_label(text) for text in month_heads],
        month_values=grouped._formatted_month_values(display, len(months), done.decimals),
        month_row_colors=grouped._month_fill_colors(display),
        row_count=len(display.row_types),
    )
    grouped._add_table_grid(
        label_figure=label_figure,
        month_figure=month_figure,
        classification_widths=widths,
        month_columns=months,
        product_total_rows=display.product_total_rows,
        production_total_rows=display.production_total_rows,
        grand_total_row=display.grand_total_row,
        row_count=len(display.row_types),
    )
    step = row_steps()["regular"]
    sized = {
        "row_count": len(display.row_types),
        "row_px": step,
        "header_px": step,
    }
    quarters = [quarter_key(month) for month in months]
    return SplitTable(
        sized_table_spec(label_figure, **sized),
        sized_table_spec(month_figure, **sized),
        [float(width) for width in widths],
        int(classification_floor_px(widths)),
        len(months),
        {
            "labels": label_heads,
            "months": month_heads,
            # 분기가 바뀌는 달(그 달 앞 굵은 선) — `add_month_boundaries` 와 같은 판정.
            "strong": [
                index
                for index in range(1, len(months))
                if quarters[index] is not None
                and quarters[index - 1] is not None
                and quarters[index] != quarters[index - 1]
            ],
            "height": step,
            "font": SPLIT_HEAD_FONT_PX,
            # 머리 글 기준선(표 위끝에서 px) — 그림 머리 글자 점(`build_split_table_figures` 의
            # header_y)과 같은 셈 + 기준선 몫. 화면은 글을 이 기준선에 놓아 글꼴과 상관없이 그림
            # 머리 글과 같은 높이에 선다(가운데 맞춤은 글꼴 어센트를 따라 2 ~ 3px 어긋났다).
            "baseline": round(
                table_text_y(0, SPLIT_HEAD_FONT_PX, markup=True)
                + SCATTER_TEXT_BASELINE_EM * SPLIT_HEAD_FONT_PX,
                3,
            ),
        },
    )


def empty_table_text(done: Conversion) -> str | None:
    """빈 결과의 캡션 — `render_grouped_monthly_table` 앞머리와 같은 글."""
    if done.monthly.empty:
        return EMPTY_TABLE_TEXT
    if not [column for column in done.monthly.columns if column not in done.classification]:
        return EMPTY_MONTH_TEXT
    return None


def conversion_card(choice: ConversionChoice) -> dict[str, Any]:
    """사이드바 「환산 조건」 카드 — 칸 이름 · 고를 값 · 잠금 · 풍선(글은 서버 — 결정 4)."""
    from capa_simulation.services.load_calculator import MONTHLY_AGGREGATIONS

    names = aggregation_names()
    return {
        "items": [CONDITION_CARD_LABEL],
        "icon": CONDITION_CARD_ICON,
        "basis": {"label": "소요기준", "options": list(DEMAND_BASES), "value": choice.basis},
        "aggregation": {
            "label": AGGREGATION_LABEL,
            "options": [{"value": value, "label": names[value]} for value in MONTHLY_AGGREGATIONS],
            "value": choice.aggregation,
            "locked": choice.locked,
            "help": AGGREGATION_LOCKED_HELP if choice.locked else aggregation_help(),
        },
        "detail": {"label": "상세", "value": choice.detail},
        "edp": {"label": "EDP", "value": choice.edp},
    }


def figure_payloads(split: SplitTable, mode: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """두 그림을 브라우저 꼴로(테마 견본 · 조작 없는 설정 — `static_chart_config`)."""
    from capa_simulation.api.figures import figure_payload
    from capa_simulation.components.plotly_layout import static_chart_config

    return (
        figure_payload(split.labels, mode=mode, config=static_chart_config()),
        figure_payload(split.months, mode=mode, config=static_chart_config()),
    )


def removed_yield_note(source: pd.DataFrame, applied: pd.DataFrame) -> str:
    """`_removed_yield_note` 와 같은 꼬리 글(지운 값이 없으면 빈 글)."""
    from capa_simulation.services.load_calculator import YIELD_EDITOR_DIMENSIONS
    from capa_simulation.services.reference_csv import count_removed_values

    removed = count_removed_values(source, applied, YIELD_EDITOR_DIMENSIONS)
    if not removed:
        return ""
    return (
        f" {removed:,}칸을 비워 그 달 수율 행을 지웠습니다 — 해당 계획은 환산에서 빠집니다"
        "(소요대수에서도 빠져 산출 결과 → 소요대수 탭을 열면 Alarm 이 건수와 목록을 알립니다)."
    )


def pending_names(counts: Mapping[str, int], staged: bool) -> list[str]:
    """적용 전 편집 이름(「PKG PLAN 3칸」 · 「PKG PLAN 붙여넣기」) — 저장 팝업 · 머리 칩."""
    names = [f"{TABLE_TITLES[table]} {cells:,}칸" for table, cells in counts.items() if cells]
    if staged:
        names.append("PKG PLAN 붙여넣기")
    return names


def conversion_blocks(
    base: CalcSource,
    active: Mapping[str, Any],
    selected: tuple[int, int],
    done: Conversion | None,
    *,
    mode: Any,
    error: str | None = None,
    yield_error: str | None = None,
) -> dict[str, Any]:
    """환산 탭 덩이(등록표 id → 자료). 막힌 날은 오류 덩이 · ST-20 알림만. `yield_error` 는
    수율 표를 세우지 못한 까닭 — 그 멈춤 알림이 ST-05 앞에 선다(지금 화면은 수율 탭 구역이 환산
    탭 몫보다 먼저 돈다)."""
    from capa_simulation.api.shell_status import conditions

    out: dict[str, Any] = {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/tabs": {"items": [[icon, name] for icon, name in TABS]},
    }
    if done is None:
        out[f"{VIEW}/conditions"] = conditions(base, selected, period=("unavailable", *selected))
        out[f"{VIEW}/error"] = {"code": ERROR_CODE, "message": error, **error_place(error or "")}
        out[f"{VIEW}/alerts"] = {"items": [data_error_note(error or "", tab="")]}
        return out
    out[f"{VIEW}/conditions"] = conditions(base, selected, period=("applied", done.start, done.end))
    out[f"{VIEW}/card.conversion"] = conversion_card(done.choice)
    scope = scope_of(base, active, (done.start, done.end))
    note, clipped = excluded_plans_note(done.excluded, scope=scope, file_name=done.excluded_name)
    stop = yield_stop_note(yield_error)
    out[f"{VIEW}/alerts"] = {"items": [note] if stop is None else [stop, note]}
    out[f"{VIEW}/heading"] = {
        "items": [CONVERSION_TAB_NAME, done.caption],
        "help": done.caption_help,
        "csv": done.csv_name,
    }
    split = split_table(done)
    if split is None:
        out[f"{VIEW}/table.empty"] = {"items": [empty_table_text(done)]}
    else:
        labels, months = figure_payloads(split, mode)
        out[f"{VIEW}/table.labels"] = labels
        out[f"{VIEW}/table.months"] = months
        out[f"{VIEW}/table.layout"] = {
            "widths": split.widths,
            "floor_px": split.floor_px,
            "month_count": split.month_count,
            "head": split.head,
        }
    if clipped:
        out[f"{VIEW}/excluded.csv"] = {"label": EXCLUDED_PLAN_CSV_LABEL, "name": done.excluded_name}
    return out


def no_revision_blocks(selected: tuple[int, int]) -> dict[str, Any]:
    """불러온 리비전이 없는 장면(공식버전 없음) — 지금 화면과 같은 차례 · 같은 글(결정 9).

    화면 파일은 머리 · 가이드 뒤 `load_page_context` 가 `NoActiveRevision` 으로 멈추면 그 글에
    `CONTEXT_STOP_PREFIX` 를 붙여 `render_data_error(..., code="ST-20")` 로 그리고 멈춘다 — 탭 ·
    카드 없이 자리에는 빈 상태 회색 한 줄(「공식버전 없음」 등 — `empty_state`), 알림은
    `data_error_note` 가 고른 상태 알림 `SC-01` 이다. 조건 줄은 「올라온 리비전 없음」 · 조회기간은
    고른 값 그대로(「선택 · …」)."""
    from capa_simulation.api.shell_status import conditions
    from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision
    from capa_simulation.page_bootstrap import bootstrap_error_message

    message = CONTEXT_STOP_PREFIX + bootstrap_error_message(NoActiveRevision(NO_OFFICIAL_MESSAGE))
    return {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/conditions": conditions(None, selected, period=("selected", *selected)),
        f"{VIEW}/error": {"code": ERROR_CODE, "message": message, **error_place(message)},
        f"{VIEW}/alerts": {"items": [data_error_note(message)]},
    }


def grid_blocks(base: CalcSource, active: Mapping[str, Any], tables: PlanTables) -> dict[str, Any]:
    """PKG PLAN · 수율 탭 덩이 — 그리드 껍데기 본문(지문 재료) · 탭 알림."""
    out: dict[str, Any] = {}
    plan_spec = grid_spec(PLAN_TABLE, tables.plan_template)
    out[f"{VIEW}@{PKG_PLAN_TAB_NAME}/grid"] = grid_body(tables.plan_template, plan_spec)[0]
    stop = yield_stop_note(tables.yield_error) if tables.yield_template is None else None
    out[f"{VIEW}@{PKG_PLAN_TAB_NAME}/alerts"] = {"items": [] if stop is None else [stop]}
    scope = scope_of(base, active, (tables.start, tables.end))
    if tables.yield_template is None:
        out[f"{VIEW}@{YIELD_TAB_NAME}/alerts"] = {"items": [] if stop is None else [stop]}
        return out
    yield_spec = grid_spec(YIELD_TABLE, tables.yield_template)
    out[f"{VIEW}@{YIELD_TAB_NAME}/grid"] = grid_body(tables.yield_template, yield_spec)[0]
    note, _clipped = locked_yield_note(tables.locked, scope=scope)
    out[f"{VIEW}@{YIELD_TAB_NAME}/alerts"] = {"items": [note]}
    return out


def yield_stop_text(error: str | None) -> str:
    """수율 표를 세우지 못한 날의 멈춤 글 — 화면 파일 `_render_yield_scope` 와 같은 글."""
    return (
        f"수율 표를 만들지 못했습니다: {error} 원천 RQ_YLD 를 고치기 전까지 이 "
        "탭만 멈춥니다 — PKG PLAN 편집과 가상 제품 등록은 그대로 쓸 수 있습니다."
    )


def files_blocks(done: Conversion | None) -> dict[str, Any]:
    """내려받기 덩이(지문 대조 몫 — 화면은 CSV 창구 주소로 받는다)."""
    import base64

    if done is None:
        return {}
    return {
        f"{VIEW}/csv": {
            "name": done.csv_name,
            "base64": base64.b64encode(done.csv).decode("ascii"),
        }
    }


def body_keys() -> Sequence[str]:
    """그리드 본문 지문이 견주는 칸(껍데기에서 호스트 · 지문 · 글 · 팔레트를 뺀 몫)."""
    return (
        "table",
        "title",
        "rows",
        "keyCols",
        "valueCols",
        "valueHelp",
        "fmt",
        "dims",
        "labels",
        "codes",
        "codeWidths",
        "vals",
        "valWidth",
        "runs",
        "dupes",
    )


def screen_texts() -> dict[str, Any]:
    """화면 고정 글(단추 · 풍선 · 창 제목 · 칸 이름) — 화면 파일 · 공용 부품의 글 그대로(결정 4).

    화면 코드는 이 표의 글만 그린다. 값이 든 글(알림 · 적용 알림)은 창구 응답이 따로 싣는다."""
    from capa_simulation.api.react_words import CSV_DOWNLOAD_LABEL, CSV_TEMPLATE_LABEL
    from capa_simulation.components.edit_grid import DISCARD_ICON
    from capa_simulation.components.month_editor import PASTE_DROPS_EDITS_NOTICE
    from capa_simulation.components.paste_form import PASTE_EMPTY_WHY, PASTE_TEXT_HEIGHT
    from capa_simulation.components.plan_grid import LAYOUTS, MORE_HELP
    from capa_simulation.components.reference_csv_tools import PASTE_APPLY_LABEL
    from capa_simulation.components.scenario_status import (
        PENDING_DISCARD_HELP,
        PENDING_DISCARD_LABEL,
        SAVE_BUTTON_HELP,
    )

    return {
        "title": TITLE,
        "tabs": [[icon, name] for icon, name in TABS],
        "apply": {"label": "변경사항 적용", "icon": "check"},
        "applyHelp": {PLAN_TABLE: PLAN_APPLY_HELP, YIELD_TABLE: YIELD_APPLY_HELP},
        "paste": {"label": "Excel 붙여넣기", "icon": "content_paste"},
        "more": {"help": MORE_HELP, "icon": "more_horiz"},
        "virtual": {"label": "가상 제품 등록", "icon": "library_add"},
        "discard": {"label": "편집 취소", "icon": DISCARD_ICON.removeprefix(":material/")[:-1]},
        "discardHelp": {
            PLAN_TABLE: "PKG PLAN 표에서 적용하지 않은 편집과 붙여넣기 대기분을 버립니다.",
            YIELD_TABLE: "수율 표에서 적용하지 않은 편집을 버립니다.",
        },
        "errors": "고칠 칸 {n}개",
        "undo": "되돌리기",
        "redo": "다시 실행",
        # 작업 줄과 표 도구 막대를 한 줄로 세우는 창 폭 · 왼쪽 비움 — 표마다(`plan_grid.LAYOUTS`).
        "oneLine": {
            table: {"minWindow": layout.min_window_px, "reserve": layout.reserve_px}
            for table, layout in LAYOUTS.items()
        },
        "pasteTitle": {
            PLAN_TABLE: f"Excel 붙여넣기 · {PKG_PLAN_TAB_NAME}",
            YIELD_TABLE: f"Excel 붙여넣기 · {YIELD_TAB_NAME}",
        },
        "pasteLabel": {
            PLAN_TABLE: f"{PKG_PLAN_TAB_NAME} 표 붙여넣기",
            YIELD_TABLE: f"{YIELD_TAB_NAME} 표 붙여넣기",
        },
        "pasteApply": {PLAN_TABLE: PLAN_PASTE_APPLY_LABEL, YIELD_TABLE: PASTE_APPLY_LABEL},
        "pasteEmptyWhy": PASTE_EMPTY_WHY,
        "pasteHeight": PASTE_TEXT_HEIGHT,
        "pasteDropsEdits": PASTE_DROPS_EDITS_NOTICE,
        "csvTemplate": CSV_TEMPLATE_LABEL,
        "csv": CSV_DOWNLOAD_LABEL,
        "virtualTitle": "가상 제품 등록",
        "virtualSource": "기준이 될 제품",
        "virtualProduct": "제품정보",
        "virtualStack": "Stack",
        "virtualEmpty": "복제할 수 있는 제품이 없습니다.",
        "virtualEmptyHelp": "기준정보가 완결된 제품이 하나는 있어야 복제할 수 있습니다.",
        "virtualRegistered": "이 세션에서 등록한 가상 제품",
        "saveTitle": "신규 리비전 저장",
        "saveName": "새 리비전명",
        "saveNamePlaceholder": "예: 공정 조건 변경안",
        "saveNote": "변경 메모",
        "saveButton": {"label": "신규 리비전 저장", "icon": "save_as"},
        "saveHelp": SAVE_BUTTON_HELP,
        "savePendingBadge": "적용 전 편집",
        "saveDiscardLabel": PENDING_DISCARD_LABEL,
        "saveDiscardHelp": PENDING_DISCARD_HELP,
        "close": "닫기",
        "card": CONDITION_CARD_LABEL,
        "excludedCsv": EXCLUDED_PLAN_CSV_LABEL,
        "lockedCsv": LOCKED_YIELD_CSV_LABEL,
        "counting": "적용한 계획의 소요대수 반영을 확인하는 중입니다...",
    }


def uncounted_demand_note(base: CalcSource, active: Mapping[str, Any]) -> dict[str, Any] | None:
    """PKG PLAN 적용 뒤 소요대수에 들지 않은 수요 — 화면 파일 `_render_uncounted_demand_after_apply`
    와 같은 셈(시나리오 전체 기간 `get_full_capacity_outcome` — 같은 캐시 칸이라 HOME · 산출 결과를
    데운다)과 같은 알림 `ST-04`(`alert_uncounted_demand` 의 몸을 `state_note` 로 — 안 그림). 계산이
    멈추면 그 오류는 계산 화면들이 말하므로 None 이다."""
    from capa_simulation import alerts
    from capa_simulation.api.exclusion_lists import plan_exclusion_lists
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.components.required_exclusion_notice import (
        FULL_SCOPE,
        REQUIRED_LIST_NOTE_ON_PAGE,
        REQUIRED_LIST_NOTE_THIS_ROW,
        REQUIRED_LIST_PLACE,
        plan_side_counts,
        required_exclusion_message,
    )
    from capa_simulation.components.state_alerts import ALARM_ROW_PLACE, FULL_PERIOD_LABEL
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import load_global_route_load_exceptions
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.required_equipment import (
        REQUIRED_LOAD_EXCLUSIONS_ATTR,
        UNROUTED_LOADS_ATTR,
        required_exclusion_counts,
    )
    from capa_simulation.services.simulation_cache import (
        full_scenario_cache_key,
        get_full_capacity_outcome,
        get_prepared_display_order,
    )

    token = str(active["content_token"])
    try:
        declaration = load_global_route_load_exceptions(base.database).declaration
        outcome = get_full_capacity_outcome(
            full_scenario_cache_key(base.reference_version, token, route_exceptions=declaration),
            _scenario_tables=active["tables"],
            _reference_tables=dict(base.reference_tables),
        )
    except BOOTSTRAP_ERRORS:
        return None
    if outcome.error is not None or outcome.required_equipment is None:
        return None
    required = outcome.required_equipment
    lists = plan_exclusion_lists(
        required.attrs.get(REQUIRED_LOAD_EXCLUSIONS_ATTR),
        required.attrs.get(UNROUTED_LOADS_ATTR),
        display_order=get_prepared_display_order(base.reference_tables["RQ_DISPLAY_ORDER"]),
        labels=process_labels(base.database),
        file_suffix="Full_Period",
        unsaved=not is_pristine_content_token(token),
    )
    plan = plan_side_counts(required_exclusion_counts(required))
    carried = bool(lists) and all(item.table is not None for item in lists)
    message = required_exclusion_message(
        plan,
        scope=FULL_SCOPE,
        list_note=REQUIRED_LIST_NOTE_THIS_ROW if carried else REQUIRED_LIST_NOTE_ON_PAGE,
    )
    total = plan.excluded_plans + plan.blank_plans + plan.unrouted_loads
    place = ALARM_ROW_PLACE if carried else REQUIRED_LIST_PLACE
    parts = [f"{base.scenario_name} · r{base.revision_no}"]
    if not is_pristine_content_token(token):
        from capa_simulation.components.state_alerts import UNSAVED_LABEL

        parts.append(UNSAVED_LABEL)
    parts.append(FULL_PERIOD_LABEL)
    note = alerts.state_note(
        "ST-04",
        scope={"token": token},
        content=[plan.excluded_plans, plan.blank_plans, plan.unrouted_loads, plan.excluded_routes],
        active=bool(message),
        text=(
            f"소요대수에 안 든 계획 수요 {total:,}건({FULL_SCOPE}) — 목록: {place}"
            if message
            else None
        ),
        full=alerts.plain_text(message) if message else None,
        scope_label=" · ".join(parts),
        tab=PKG_PLAN_TAB_NAME,
        tables=[item.table for item in lists],
        pageless=True,
    )
    return _page(note)
