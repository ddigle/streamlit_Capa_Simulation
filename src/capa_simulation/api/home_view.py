# Purpose: HOME 보기 몫 — 화면 값 묶음 · 공정 필터 팝업 재료 · 요약 엑셀을 세션 없이 짓는다.

"""HOME 보기 창구(`GET /api/v1/views/home` · `…/process-filter` · `…/key-process-presets` ·
`…/summary.xlsx`).

지금 화면(`app_pages/home.py`)은 계산 조립(과거 합치기 · 확보율 보정 · 선행 B/O · 공정 차례 · 계산
밖 · 프레임 짓기)을 화면 파일 안에 품고 있어 새 서버가 부를 길이 없다. 화면 파일은 import 하면
화면을 그리므로, 그 조립을 **같은 차례 · 같은 함수 호출**로 여기 한 벌 더 둔다(`static_capa_view` 와
같은 꼴 — 보일 값 떼기 m3 「ㄴ」 이 정해지면 한 벌로 합친다). 세션 메모(`HOME_SORT_MEMO`) · 그림
세션 칸 · 요약 엑셀 메모는 옮기지 않는다 — 계산 칸(`st.cache_data`)이 프로세스 공용이라 같은 조건의
둘째 요청은 계산을 다시 하지 않는다.

**세션을 읽지 않는다.** 화면이 세션에서 읽던 값은 모두 요청 질의로 받는다(결정 7 — 브라우저 값):

- 토글 일곱(`advance` · `shipment` · `execution` · `gap` · `customer` · `edp` · `past` — `1` · `0`,
  비우면 `home_state.HOME_TOGGLE_DEFAULTS`) · 제품별 비중 단위(`basis`) · 볼 히트맵
  프리셋(`preset` — 비우거나 지워졌으면 첫 프리셋).
- 표 보기 둘(`lob_view` · `plan_view` — `value` · `diff` · `pct`, 개편 home-diff-view (나) —
  「Capa LOB 현황」 · 「계획 세부수량」 제목 줄의 「값 · 차이 · % 차이」). 카드 GAP 토글은 걷었다 —
  React 화면은 `gap` 을 싣지 않고 표 보기를 싣는다. 표 보기가 없는 질의(지문 도구 · 옛 주소)는
  `gap=1` 을 두 표 「차이」 로 읽는다(지금 GAP 켬과 같은 그림).
- 계획 세부수량 거르기 둘(개편 views-12 — `changed` 「바뀐 줄만」 · `over` 「차이 n K 넘는 것만」
  `1` · `0`, `k` 문턱 n — 비우면 5). 걸리면 비교 계획을 읽어(표 보기가 「값」 이어도) 맞춘 뒤
  거른다.
- 공정 필터 판정 대상(`include` — JSON 목록)과 이 브라우저가 이미 본 공정(`seen` — JSON 목록).
  `include` 가 없으면 리비전 프리셋을 막 건 세션(`apply_pending_scenario_preset` — 본 공정 기억
  없음)과 같다. 서버가 고친 값(새 공정 포함 · 본 공정)은 `resolved` 로 돌려준다 — 브라우저가 덮는다.
- 비교 짝(`cmp` — JSON `[시나리오, 리비전]`, `[]` 은 고르지 않음). 없으면 공용 비교 프로필에서
  심는다(`seed_comparison_selection` 과 같은 규칙 — 첫 값만 공용 프로필). 목록에서 사라진
  시나리오면 걷고 다시 심는다(`forget_unlisted_comparison`).
- 테마(`theme` — 그림 색이 구워진다).

덩이 id 는 지문 등록표(`scripts/fp_registry.json`)의 `home/…` 그대로다(새 화면은 그리기만 한다 —
결정 4). 그림은 지금 그림 함수(`components/home_*_figures`)를 그대로 부르고 `figures.figure_payload`
로 싣는다. 「HOME 설정」 팝업(쓰기)은 다른 갈래 몫이고 여기서는 읽기만 한다 — 팝업을 그리는 회차가
하던 자동 쓰기 셋(Q9)도 하지 않는다.

**계산 단계**(`GET …/views/home/progress` — 개편 progress-stop (가)): 화면 값 묶음을 짓는 동안
지금 화면 진행 막대의 단계 다섯(`home_rendering.HOME_LOADING_STAGES` — 같은 자리에서 넘김)을 이
탭 · 이 질의 열쇠로 적어 두고, 브라우저가 같은 질의로 그 창구를 짧게 거듭 물어 머리 띠에 단계
글 · 퍼센트를 그린다. 덩이는 그대로다(단계는 새 창구). 서버는 일꾼 하나
(`scripts/run_web_server.py`)라 적어 둔 단계를 같은 프로세스가 읽는다.

계산 · 그림 함수 import 는 함수 안에 둔다(`calc_entry` 머리말 — Streamlit 몫).
"""

from __future__ import annotations

import json
import math
import threading
import time
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import date
from typing import TYPE_CHECKING, Any, Final, Literal, cast
from urllib.parse import urlencode

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import calc_entry
from capa_simulation.api.heavy_gate import ResponseMemory, Unkept
from capa_simulation.api.page_keys import page_constant

if TYPE_CHECKING:
    import pandas as pd

VIEW: Final = "home"
VIEW_PATH: Final = "/views/home"
PAGE_TITLE: Final = "HOME"
PAGE_HREF: Final = ""
# 화면 머리 제목(화면에서는 숨고 읽기 도구 · 인쇄에만 — `render_page_header_with_status`).
TITLE: Final = "Capa LOB Summary"
# 사이드바 조건 패널 칸 — `app_pages/home.py` 와 같은 글(시험이 화면 파일 글과 묶는다).
PROCESS_FIELD_LABEL: Final = "공정 필터"
PROCESS_FIELD_HINT: Final = "B/N 판정 대상"
# 칸 열쇠는 지금 화면 파일이 주인이다 — 그 값을 읽는다(같은 키를 여기 다시 적지 않는다).
PROCESS_FIELD_KEY: Final = page_constant("home.py", "PROCESS_FIELD_KEY")
PROCESS_FIELD_ICON: Final = "filter_alt"
PROCESS_GROUP_ABSENT_HELP: Final = "이 그룹에 넣은 공정이 이번 시나리오 · 조회기간에 없습니다."
LINE_CLASS_LABEL: Final = "라인 그룹"
LINE_CLASS_ONE_ROW_MAX: Final = 4
LINE_CLASS_GRID_COLUMNS: Final = 3
LINE_CLASS_STOPPED_HELP: Final = "계산이 멈춰 적용할 수 없습니다 — Alarm 의 오류를 먼저 고칩니다."
VIEW_CARD_LABEL: Final = "LOB 표시 조건"
VIEW_CARD_ICON: Final = "tune"
SHARE_BASIS_LABEL: Final = "제품별 비중 단위"
SUMMARY_NOTE_LABEL: Final = "Capa 요약"
DUMBBELL_LABEL: Final = "시나리오 비교 · 차이 큰 분류"
DUMBBELL_SAME_TEXT: Final = "두 시나리오의 계획 물량이 같습니다."
LOB_TITLE: Final = "Capa LOB 현황"
PLAN_DETAIL_TITLE: Final = "계획 세부수량"
BOTTLENECK_TITLE: Final = "상세 B/N 공정"
PICKER_GROUPS: Final = (
    ("shortfall", "확보 기준 미달"),
    ("sufficient", "확보 기준 충족"),
    ("unavailable", "확보율 없음"),
)
PICKER_NO_SHORTFALL: Final = "조회기간에 확보 기준 미달인 공정이 없습니다."
PICKER_APPLY_HELP: Final = "눌러야 대시보드에 반영됩니다. 닫으면 고른 초안은 버립니다."
# 질의 이름 → HOME 토글 세션 키(`home_state`). 키 이름은 다른 화면이 HOME 토글을 읽는 계약이라
# 브라우저 상태 저장소(`frontend/src/state/home.ts`)도 같은 키로 든다.
TOGGLE_PARAMS: Final = (
    ("advance", "home_show_advance"),
    ("shipment", "home_show_advance_shipment"),
    ("execution", "home_show_execution"),
    ("gap", "home_show_comparison"),
    ("customer", "home_preference_plan_detail_customer"),
    ("edp", "home_preference_include_edp"),
    ("past", "home_preference_include_past"),
)


# 표 보기(개편 home-diff-view (나)) — 질의 값 · 단추 글. 「값」 은 지금 GAP 끔, 「차이」 는 지금
# GAP 켬 그림 그대로, 「% 차이」 는 값 아래 글이 (현재 ÷ 비교 − 1) × 100 이다.
TABLE_VIEW_VALUE: Final = "value"
TABLE_VIEW_DIFF: Final = "diff"
TABLE_VIEW_PERCENT: Final = "pct"
TABLE_VIEWS: Final = (
    (TABLE_VIEW_VALUE, "값"),
    (TABLE_VIEW_DIFF, "차이"),
    (TABLE_VIEW_PERCENT, "% 차이"),
)
TABLE_VIEW_PARAMS: Final = (("lob_view", "lob"), ("plan_view", "plan"))
# 생산계획 LOB 그림 보기(hc-lob-da — 2026-12-13 HOME 차트 개선 보드 답 home-lob 다 + 메모) — 질의
# `lob_chart` 값 · 단추 글. 「확보 현황」 은 지금 LOB 그대로, 「과부족」 은 막대를 확보율 − 100% 로
# 100% 선 위 · 아래에 세운다(`home_touch.lob_gap`). 보는 꼴이지 계산 조건이 아니다.
LOB_CHART_COVER: Final = "cover"
LOB_CHART_GAP: Final = "gap"
LOB_CHARTS: Final = ((LOB_CHART_COVER, "확보 현황"), (LOB_CHART_GAP, "과부족"))
TABLE_VIEW_HEADING: Final = "차이 보기"
# 계획 세부수량 거르기(개편 views-12 — 12-04 M6 (가) · one-side-rows (나)). 문턱 단위는 칸 글과
# 같은 K.
FILTER_CHANGED_LABEL: Final = "바뀐 줄만"
FILTER_OVER_BEFORE: Final = "차이"
FILTER_OVER_AFTER: Final = "K 넘는 것만"
FILTER_K_DEFAULT: Final = 5.0
FILTER_HEADING: Final = "거르기"
FILTER_EMPTY_TEXT: Final = "조건에 맞는 줄이 없습니다."
# 「바뀐 줄」 의 문턱 — 칸 증감 글이 서는 문턱(0.5K — `home_plan_detail_figures`)과 같아 증감이
# 하나도 적히지 않은 줄이 「같은 줄」 이다.
FILTER_CHANGED_EPSILON: Final = 0.5


class HomeQueryError(calc_entry.SourceError):
    """질의 꼴이 틀렸다(422)."""


# --------------------------------------------------------------------------- 질의
@dataclass(frozen=True)
class HomeQuery:
    """화면이 세션에서 읽던 보는 조건 — 모두 브라우저 값(결정 7)."""

    toggles: Mapping[str, bool]
    basis: str
    preset: str | None
    include: tuple[str, ...] | None
    seen: tuple[str, ...] | None
    comparison: tuple[str, str] | tuple[()] | None
    mode: Literal["light", "dark"] = "light"
    lob_view: str = TABLE_VIEW_VALUE
    plan_view: str = TABLE_VIEW_VALUE
    changed_only: bool = False
    over_on: bool = False
    over_k: float = FILTER_K_DEFAULT
    lob_chart: str = LOB_CHART_COVER

    def toggle(self, key: str) -> bool:
        return bool(self.toggles[key])

    @property
    def filters_on(self) -> bool:
        """계획 세부수량 거르기가 하나라도 걸렸나."""
        return self.changed_only or self.over_on

    @property
    def wants_comparison(self) -> bool:
        """비교 계획을 읽어야 하나 — 표 보기 하나라도 「값」 이 아니거나 거르기가 걸렸으면."""
        return (
            self.lob_view != TABLE_VIEW_VALUE
            or self.plan_view != TABLE_VIEW_VALUE
            or self.filters_on
        )


def _json_list(raw: str | None, name: str) -> list[Any] | None:
    if raw is None:
        return None
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise HomeQueryError(422, "bad_query", f"{name} 칸은 JSON 목록이어야 합니다.") from error
    if not isinstance(value, list):
        raise HomeQueryError(422, "bad_query", f"{name} 칸은 JSON 목록이어야 합니다.")
    return value


def _text_tuple(raw: str | None, name: str) -> tuple[str, ...] | None:
    value = _json_list(raw, name)
    if value is None:
        return None
    if not all(isinstance(item, str) for item in value):
        raise HomeQueryError(422, "bad_query", f"{name} 칸은 글이어야 합니다.")
    return tuple(value)


def parse_query(query: Mapping[str, str]) -> HomeQuery:
    """질의를 읽는다 — 비운 칸은 지금 화면의 새 세션 값과 같다."""
    from capa_simulation.home_state import (
        COMPARISON_TOGGLE_KEY,
        HOME_TOGGLE_DEFAULTS,
        PRODUCT_SHARE_BASIS_DEFAULT,
    )
    from capa_simulation.services.product_share import PRODUCT_SHARE_BASES

    toggles: dict[str, bool] = {}
    for name, key in TOGGLE_PARAMS:
        raw = query.get(name)
        if raw is None or raw == "":
            toggles[key] = bool(HOME_TOGGLE_DEFAULTS[key])
        elif raw in ("1", "true"):
            toggles[key] = True
        elif raw in ("0", "false"):
            toggles[key] = False
        else:
            raise HomeQueryError(422, "bad_query", f"{name} 칸은 1 · 0 이어야 합니다.")
    basis = query.get("basis") or PRODUCT_SHARE_BASIS_DEFAULT
    # 모르는 값(예전 세션에 남은 값)은 기본 단위로 읽는다 — 화면 파일과 같다.
    if basis not in PRODUCT_SHARE_BASES:
        basis = PRODUCT_SHARE_BASIS_DEFAULT
    pair = _text_tuple(query.get("cmp"), "cmp")
    comparison: tuple[str, str] | tuple[()] | None
    if pair is None:
        comparison = None
    elif len(pair) == 0:
        comparison = ()
    elif len(pair) == 2:
        comparison = (pair[0], pair[1])
    else:
        raise HomeQueryError(422, "bad_query", "cmp 는 [시나리오, 리비전] 이어야 합니다.")
    from capa_simulation.api.figures import parse_mode

    mode = parse_mode(query.get("theme"))
    if mode is None:
        raise HomeQueryError(422, "bad_theme", "테마 값이 아닙니다(light · dark).")
    known_views = {value for value, _label in TABLE_VIEWS}
    legacy = TABLE_VIEW_DIFF if toggles[COMPARISON_TOGGLE_KEY] else TABLE_VIEW_VALUE
    views: dict[str, str] = {}
    for name, _table in TABLE_VIEW_PARAMS:
        raw = query.get(name) or legacy
        if raw not in known_views:
            raise HomeQueryError(422, "bad_query", f"{name} 칸은 value · diff · pct 이어야 합니다.")
        views[name] = raw
    flags: dict[str, bool] = {}
    for name in ("changed", "over"):
        raw = query.get(name)
        if raw in (None, "", "0", "false"):
            flags[name] = False
        elif raw in ("1", "true"):
            flags[name] = True
        else:
            raise HomeQueryError(422, "bad_query", f"{name} 칸은 1 · 0 이어야 합니다.")
    raw_k = query.get("k")
    try:
        over_k = FILTER_K_DEFAULT if raw_k in (None, "") else float(str(raw_k))
    except ValueError as error:
        raise HomeQueryError(422, "bad_query", "k 칸은 0 이상 수여야 합니다.") from error
    if not (math.isfinite(over_k) and over_k >= 0):
        raise HomeQueryError(422, "bad_query", "k 칸은 0 이상 수여야 합니다.")
    lob_chart = query.get("lob_chart") or LOB_CHART_COVER
    if lob_chart not in {value for value, _label in LOB_CHARTS}:
        raise HomeQueryError(422, "bad_query", "lob_chart 칸은 cover · gap 이어야 합니다.")
    return HomeQuery(
        toggles=toggles,
        basis=basis,
        preset=query.get("preset") or None,
        include=_text_tuple(query.get("include"), "include"),
        seen=_text_tuple(query.get("seen"), "seen"),
        comparison=comparison,
        mode=mode,
        lob_view=views["lob_view"],
        plan_view=views["plan_view"],
        changed_only=flags["changed"],
        over_on=flags["over"],
        over_k=over_k,
        lob_chart=lob_chart,
    )


# --------------------------------------------------------------------------- 공용 값
def process_field_value(included: int, total: int) -> str:
    """`app_pages/home.py:process_field_value` 와 같다."""
    if total == 0:
        return "집계할 공정 없음"
    if included >= total:
        return f"전체 {total}공정"
    return f"{included} / {total} 공정"


def _comparison_pair(
    database: str, asked: tuple[str, str] | tuple[()] | None
) -> tuple[str, str] | tuple[()]:
    """비교 짝 — 화면의 `forget_unlisted_comparison` → `seed_comparison_selection` 차례.

    브라우저가 든 짝의 시나리오가 목록에서 사라졌으면 걷고, 짝이 없으면(처음 · 걷음) 공용 비교
    프로필에서 심는다. 브라우저가 「고르지 않음」(`[]`)을 들면 그대로다 — 지금 세션 칸이 있으면
    심지 않는 것과 같다. 리비전 없이 시나리오만 심는 공용 값은 `(시나리오, "")` 로 돌려준다
    (`comparison_ready` 거짓 — 화면과 같다)."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import (
        get_scenario_repository,
        listed_comparison_candidates,
        load_global_comparison_scenario,
    )

    pair = asked
    if pair:
        scenario_id = pair[0]
        try:
            listed = scenario_id in listed_comparison_candidates(database) or scenario_id in {
                item.scenario_id for item in get_scenario_repository(database).list_scenarios()
            }
        except BOOTSTRAP_ERRORS:
            listed = True
        if not listed:
            pair = None
    if pair is not None:
        return pair
    try:
        profile = load_global_comparison_scenario(database)
    except BOOTSTRAP_ERRORS:
        return ()
    if profile.scenario_id is None:
        return ()
    return (profile.scenario_id, profile.revision_id or "")


def _scope(source: calc_entry.CalcSource, period: tuple[int, int] | None) -> dict[str, Any]:
    """`state_alerts.simulation_scope` 와 같은 범위 — 이름표는 입구 값."""
    from capa_simulation.components.state_alerts import FULL_PERIOD_LABEL, UNSAVED_LABEL
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.month_columns import month_label

    token = source.content_token
    scope: dict[str, object] = {"token": token}
    parts = [f"{source.scenario_name} · r{source.revision_no}"]
    if not is_pristine_content_token(token):
        parts.append(UNSAVED_LABEL)
    if period is not None:
        scope["period"] = [int(period[0]), int(period[1])]
        parts.append(f"{month_label(period[0])}–{month_label(period[1])}")
    else:
        parts.append(FULL_PERIOD_LABEL)
    return {"scope": scope, "label": " · ".join(parts)}


def _paged(note: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(note)
    if not out.get("page"):
        out["page"], out["href"] = PAGE_TITLE, PAGE_HREF
    return out


# --------------------------------------------------------------------------- 계산
@dataclass
class HomeComputed:
    """한 번의 HOME 계산 — 덩이 · 팝업 재료 · 요약 엑셀이 함께 쓴다."""

    query: HomeQuery
    labels: Any
    group_rows: tuple[tuple[str, str], ...]
    comparison_pair: tuple[str, str] | tuple[()]
    selected: tuple[int, int]
    error: str | None = None
    error_note: dict[str, Any] | None = None
    period_state: str = "applied"
    first_hidden_past: int | None = None
    values: dict[str, Any] = field(default_factory=dict)

    def __getattr__(self, name: str) -> Any:
        values = self.__dict__.get("values")
        if values is not None and name in values:
            return values[name]
        raise AttributeError(name)


def compute(source: calc_entry.CalcSource, selected: tuple[int, int], q: HomeQuery) -> HomeComputed:
    """`app_pages/home.py` 계산 조립 — 같은 차례 · 같은 함수(세션 칸 대신 질의 · 입구 값)."""
    import pandas as pd

    from capa_simulation.api.static_capa_view import process_labels as read_labels
    from capa_simulation.components.outside_calculation_mark import outside_calculation_mark
    from capa_simulation.home_state import (
        ADVANCE_SHIPMENT_TOGGLE_KEY,
        ADVANCE_TOGGLE_KEY,
        EDP_TOGGLE_KEY,
        EXECUTION_TOGGLE_KEY,
        PAST_DATA_TOGGLE_KEY,
        PLAN_DETAIL_CUSTOMER_KEY,
    )
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        bootstrap_error_message,
        calculation_stop_notice,
    )
    from capa_simulation.persistence.cache import (
        load_global_advance_load,
        load_global_advance_shipment,
        load_global_execution_capacity,
        load_global_key_process,
        load_global_past_data,
        load_global_process_group,
        load_global_route_load_exceptions,
        load_global_securement_threshold,
        load_global_summary_note,
        load_global_top5_band,
        load_scenario_plan,
        scenario_has_revision,
    )
    from capa_simulation.services.advance_load import (
        advance_target_processes,
        apply_advance_to_density,
        apply_advance_to_securement,
        apply_advance_to_wafer,
        build_advance_load_ratio,
        unapplicable_advance_months,
    )
    from capa_simulation.services.dashboard import (
        PRODUCTION_DETAIL_CUSTOMER_DIMENSIONS,
        PRODUCTION_DETAIL_DIMENSIONS,
    )
    from capa_simulation.services.display_order import apply_display_order, prepare_display_order
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT
    from capa_simulation.services.execution_capacity import (
        apply_execution_adjustment,
        clamped_execution_adjustments,
        empty_execution_capacity,
        unmatched_execution_adjustments,
    )
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.past_data import (
        display_month_range,
        merge_past_frame,
        merge_past_months,
        merge_past_plan_detail,
        past_plan_detail_to_wide,
    )
    from capa_simulation.services.product_parts import multi_part_products
    from capa_simulation.services.product_share import combine_product_volume, past_product_volume
    from capa_simulation.services.simulation_cache import (
        build_home_simulation_cache_key,
        get_home_comparison_plan,
        get_home_lob_without_edp,
        get_home_plan_detail,
        get_home_simulation,
        get_unimplemented_basis_processes,
    )

    database = source.database
    labels = read_labels(database)
    try:
        group_rows = tuple(load_global_process_group(database).assignments)
    except BOOTSTRAP_ERRORS:
        group_rows = ()
    include_edp = q.toggle(EDP_TOGGLE_KEY)
    include_past = q.toggle(PAST_DATA_TOGGLE_KEY)
    show_advance = q.toggle(ADVANCE_TOGGLE_KEY)
    show_advance_shipment = q.toggle(ADVANCE_SHIPMENT_TOGGLE_KEY)
    show_execution = q.toggle(EXECUTION_TOGGLE_KEY)
    plan_detail_customer = q.toggle(PLAN_DETAIL_CUSTOMER_KEY)
    pair = _comparison_pair(database, q.comparison)
    comparison_ready = bool(pair and pair[0] and pair[1])
    # 비교 계획은 표 보기가 「값」 이 아닐 때만 읽는다(개편 views-11 — 지금 GAP 토글 자리).
    show_comparison = q.wants_comparison and comparison_ready
    plan_detail_dimensions = (
        PRODUCTION_DETAIL_CUSTOMER_DIMENSIONS
        if plan_detail_customer
        else PRODUCTION_DETAIL_DIMENSIONS
    )
    done = HomeComputed(q, labels, group_rows, pair, selected)
    done.values.update(
        comparison_ready=comparison_ready,
        include_edp=include_edp,
        include_past=include_past,
        show_advance=show_advance,
        show_advance_shipment=show_advance_shipment,
        show_execution=show_execution,
        plan_detail_customer=plan_detail_customer,
        plan_detail_dimensions=plan_detail_dimensions,
    )
    reference_version = source.reference_version
    reference_tables = dict(source.reference_tables)
    active = source.active
    selected_start, selected_end = selected
    try:
        source_start, source_end = available_month_range(
            reference_tables["RQ_PKG_PLAN"], "RQ_PKG_PLAN"
        )
        stored_past_profile = load_global_past_data(database)
        past_profile = stored_past_profile
        if not include_past:
            past_profile = replace(
                stored_past_profile,
                version=0,
                monthly=past_profile.monthly.iloc[:0],
                plan_detail=past_profile.plan_detail.iloc[:0],
                securement=past_profile.securement.iloc[:0],
            )
        past_months = [int(value) for value in past_profile.monthly["생산계획년월"]]
        display_range = display_month_range(
            (selected_start, selected_end), (source_start, source_end), past_months
        )
        available_start, available_end = display_range.available_start, display_range.available_end
        effective_start, effective_end = display_range.start, display_range.end
        if display_range.empty:
            done.period_state = "unavailable"
            raise ValueError(
                "선택 범위에 생산계획 데이터가 없습니다 "
                f"(데이터 범위 {month_label(available_start)}–"
                f"{month_label(available_end)})"
            )
        hidden_past_months = [month for month in past_months if month < effective_start]
        if hidden_past_months:
            done.period_state = "past_outside"
            done.first_hidden_past = min(hidden_past_months)
        else:
            done.period_state = "applied"
        done.values.update(effective_start=effective_start, effective_end=effective_end)
        # 지금 화면 `loading.advance()` 첫째 자리(기준정보 · 시나리오 뒤) — 「Capa 를 계산하는 중」.
        _stage(1)
        # 부하 예외 선언 판 — 공용 프로필(`page_bootstrap.route_exceptions_of` 의 읽기만. 세션에
        # 적어 두는 편집본 칸 걷기 몫은 세션이 없는 서버에 없다).
        route_exceptions = load_global_route_load_exceptions(database)
        home_simulation_cache_key = build_home_simulation_cache_key(
            reference_version=reference_version,
            scenario_token=active["content_token"],
            start_month=effective_start,
            end_month=effective_end,
            display_order=reference_tables["RQ_DISPLAY_ORDER"],
            route_exceptions=route_exceptions.declaration,
        )
        try:
            (
                monthly_density,
                production_detail,
                monthly_wafer,
                securement_rate,
                assumed_capacity_defaults,
                product_volume_with_edp,
            ) = get_home_simulation(
                cache_key=home_simulation_cache_key,
                _tables=active["tables"],
                _display_order=reference_tables["RQ_DISPLAY_ORDER"],
                _reference_tables=reference_tables,
            )
        except ValueError:
            done.period_state = "stopped"
            raise
        product_volume = product_volume_with_edp
        if not include_edp:
            (
                monthly_density,
                production_detail,
                monthly_wafer,
                product_volume,
            ) = get_home_lob_without_edp(
                cache_key=home_simulation_cache_key,
                _tables=active["tables"],
                _display_order=reference_tables["RQ_DISPLAY_ORDER"],
            )
        if plan_detail_customer:
            production_detail = get_home_plan_detail(
                cache_key=home_simulation_cache_key,
                _tables=active["tables"],
                _display_order=reference_tables["RQ_DISPLAY_ORDER"],
                include_edp=include_edp,
                include_customer=True,
            )
        comparison_density: pd.DataFrame | None = None
        comparison_wafer: pd.DataFrame | None = None
        comparison_detail: pd.DataFrame | None = None
        applied_comparison_revision_id: str | None = None
        if show_comparison:
            assert pair
            # 이 안에서 멈추면 비교 때문에 멈춘 회차다(멈춘 화면에 표 보기 단추 줄을 세운다).
            done.values["comparing"] = True
            try:
                owned = scenario_has_revision(database, pair[0], pair[1])
            except BOOTSTRAP_ERRORS:
                owned = False
            owned_revision_id = pair[1] if owned else None
            comparison_plan: pd.DataFrame | None = None
            if owned_revision_id is not None:
                try:
                    comparison_plan = load_scenario_plan(database, owned_revision_id)
                except BOOTSTRAP_ERRORS:
                    owned_revision_id = None
            if owned_revision_id is not None and comparison_plan is not None:
                (
                    comparison_density,
                    comparison_wafer,
                    comparison_detail,
                ) = get_home_comparison_plan(
                    cache_key=home_simulation_cache_key,
                    _tables=active["tables"],
                    _comparison_plan=comparison_plan,
                    _display_order=reference_tables["RQ_DISPLAY_ORDER"],
                    comparison_revision_id=owned_revision_id,
                    include_edp=include_edp,
                    detail_dimensions=tuple(plan_detail_dimensions),
                )
                applied_comparison_revision_id = owned_revision_id
            done.values["comparing"] = False
        calculated_months = {int(value) for value in monthly_density["생산계획년월"]}
        monthly_density = merge_past_months(
            monthly_density,
            past_profile.monthly,
            value_columns={"Density": "부하량"},
            start_month=effective_start,
            end_month=effective_end,
        )
        monthly_wafer = merge_past_months(
            monthly_wafer,
            past_profile.monthly,
            value_columns={"Wafer Total": "Wafer 부하량"},
            start_month=effective_start,
            end_month=effective_end,
        )
        securement_rate = merge_past_frame(
            securement_rate,
            past_profile.securement,
            start_month=effective_start,
            end_month=effective_end,
        )
        for equipment_column in ("가용대수", "소요대수"):
            if equipment_column not in securement_rate.columns:
                securement_rate[equipment_column] = pd.NA
        raw_display_order = reference_tables["RQ_DISPLAY_ORDER"]
        prepared: list[Any] = []

        def _prepared_order() -> Any:
            if not prepared:
                prepared.append(prepare_display_order(raw_display_order))
            return prepared[0]

        parts: list[frozenset[str]] = []

        def _product_parts() -> frozenset[str]:
            if not parts:
                parts.append(multi_part_products(active["tables"]["RQ_PKG_PLAN"]))
            return parts[0]

        past_detail = past_plan_detail_to_wide(
            past_profile.plan_detail,
            plan_detail_dimensions,
            start_month=effective_start,
            end_month=effective_end,
            exclude_months=calculated_months,
            multi_part=_product_parts(),
        )
        production_detail = merge_past_plan_detail(
            production_detail,
            past_detail,
            plan_detail_dimensions,
            None if past_detail.empty else _prepared_order(),
        ).copy()
        past_products = past_product_volume(
            past_profile.plan_detail,
            start_month=effective_start,
            end_month=effective_end,
            exclude_months=calculated_months,
            multi_part=_product_parts(),
        )
        product_volume = combine_product_volume(product_volume, past_products)
        execution_profile = load_global_execution_capacity(database)
        top5_band_profile = load_global_top5_band(database)
        key_process_profile = load_global_key_process(database)
        threshold_profile = load_global_securement_threshold(database)
        summary_profile = load_global_summary_note(database)
        execution_rows = execution_profile.rows if show_execution else empty_execution_capacity()
        unmatched_execution = unmatched_execution_adjustments(securement_rate, execution_rows)
        securement_rate = apply_execution_adjustment(securement_rate, execution_rows)
        clamped_execution = clamped_execution_adjustments(securement_rate)
        advance_profile = load_global_advance_load(database)
        advance_shipment_profile = load_global_advance_shipment(database)
        baseline_density = monthly_density
        baseline_wafer = monthly_wafer
        baseline_securement = securement_rate
        advance_processes = advance_target_processes(group_rows) if show_advance else ()
        advance_ratio: pd.DataFrame | None = None
        unapplied_advance_months: list[int] = []
        if show_advance:
            advance_ratio = build_advance_load_ratio(monthly_density, advance_profile.rows)
            unapplied_advance_months = unapplicable_advance_months(advance_ratio)
            monthly_density = apply_advance_to_density(monthly_density, advance_ratio)
            monthly_wafer = apply_advance_to_wafer(monthly_wafer, advance_ratio)
            product_volume = apply_advance_to_wafer(product_volume, advance_ratio)
            securement_rate = apply_advance_to_securement(
                securement_rate, advance_ratio, processes=advance_processes
            )
        process_names = tuple(
            sorted(securement_rate["공정"].astype("string").str.strip().dropna().unique().tolist())
        )
        process_options = (
            apply_display_order(
                pd.DataFrame({"공정": list(process_names)}),
                _prepared_order(),
                PAGE_CALCULATION,
                TAB_SECUREMENT,
            )["공정"]
            .astype(str)
            .tolist()
        )
        outside_processes = get_unimplemented_basis_processes(
            str(active["content_token"]),
            effective_start,
            effective_end,
            _reqb=active["tables"]["RQ_REQB"],
        )
        outside_names = tuple(item.process for item in outside_processes)
        outside_order: tuple[str, ...] = (
            tuple(
                apply_display_order(
                    pd.DataFrame({"공정": list(outside_names)}),
                    _prepared_order(),
                    PAGE_CALCULATION,
                    TAB_SECUREMENT,
                )["공정"]
                .astype(str)
                .tolist()
            )
            if outside_names
            else ()
        )
        bottleneck_mark = outside_calculation_mark(
            outside_processes, label=labels.label, order=outside_order
        )
        # 지금 화면 둘째 자리(HOME 계산 파이프라인 뒤) — 「B/N 순위를 집계하는 중」.
        _stage(2)
    except BOOTSTRAP_ERRORS as exc:
        if done.period_state == "applied" or done.period_state == "past_outside":
            # 범위는 읽었지만 계산 · 그 뒤 단계에서 멈췄다 — 화면과 같이 「✓ 적용」 은 그대로 둔다
            # (`show_calculation_stopped` 는 `get_home_simulation` 의 ValueError 만 건다).
            pass
        stop = calculation_stop_notice(exc, labels=labels)
        message = bootstrap_error_message(exc, labels=labels) if stop is None else stop.message
        done.error = message
        from capa_simulation.components.data_error_mark import data_error_note

        done.error_note = _paged(
            data_error_note(
                message,
                code="HM-01",
                text=None if stop is None else stop.text,
                goto=None if stop is None else stop.goto,
            )
        )
        return done
    done.values.update(
        source_range=(source_start, source_end),
        past_profile=past_profile,
        stored_past_profile=stored_past_profile,
        home_simulation_cache_key=home_simulation_cache_key,
        route_exceptions=route_exceptions,
        monthly_density=monthly_density,
        monthly_wafer=monthly_wafer,
        production_detail=production_detail,
        securement_rate=securement_rate,
        assumed_capacity_defaults=assumed_capacity_defaults,
        product_volume=product_volume,
        product_volume_with_edp=product_volume_with_edp,
        past_products=past_products,
        comparison_density=comparison_density,
        comparison_wafer=comparison_wafer,
        comparison_detail=comparison_detail,
        applied_comparison_revision_id=applied_comparison_revision_id,
        calculated_months=calculated_months,
        execution_profile=execution_profile,
        top5_band_profile=top5_band_profile,
        key_process_profile=key_process_profile,
        threshold_profile=threshold_profile,
        thresholds=threshold_profile.thresholds,
        summary_profile=summary_profile,
        unmatched_execution=unmatched_execution,
        clamped_execution=clamped_execution,
        advance_profile=advance_profile,
        advance_shipment_profile=advance_shipment_profile,
        baseline_density=baseline_density,
        baseline_wafer=baseline_wafer,
        baseline_securement=baseline_securement,
        advance_processes=advance_processes,
        advance_ratio=advance_ratio,
        unapplied_advance_months=unapplied_advance_months,
        process_options=process_options,
        outside_processes=outside_processes,
        outside_order=outside_order,
        bottleneck_mark=bottleneck_mark,
    )
    _resolve_view(source, done)
    return done


def _resolve_view(source: calc_entry.CalcSource, done: HomeComputed) -> None:
    """계산 뒤 화면이 세션과 맞대던 값 — 볼 프리셋 · 판정 대상 · 월 축(`home.py:891-1226`)."""
    from capa_simulation.components.home_figures import (
        KEY_PROCESS_ABSENT_NOTICE,
        KEY_PROCESS_EMPTY_NOTICE,
    )
    from capa_simulation.services.key_process import resolve_preset_name
    from capa_simulation.services.month_columns import (
        build_month_axis,
        build_past_month_labels,
        leading_past_column_count,
        month_label,
    )
    from capa_simulation.services.process_selection import (
        remember_known_processes,
        resolve_included_processes,
        revision_processes,
        visible_processes,
    )

    q = done.query
    profile = done.key_process_profile
    options: list[str] = list(done.process_options)
    key_process_preset = resolve_preset_name(profile.preset_names, q.preset)
    applied_key_processes = [
        process for process in profile.processes_of(key_process_preset) if process in set(options)
    ]
    known = None if q.seen is None else list(q.seen)
    # 판정 대상이 없으면(질의에 없음) 리비전 프리셋을 막 건 세션이다 — 포함 목록은 프리셋 값,
    # 본 공정
    # 기억은 없다(`apply_pending_scenario_preset`).
    if q.include is None:
        saved: list[str] = list(source.preset.included_processes)
        known = None
    else:
        saved = list(q.include)
    universe = revision_processes(source.active["tables"]) if known is None else []
    selection = resolve_included_processes(saved, options, known)
    seen = remember_known_processes(known, options, universe)
    included = visible_processes(selection, options)
    month_labels, year_total_labels = build_month_axis(
        [int(value) for value in done.monthly_density["생산계획년월"]]
    )
    gap_month_labels = {month_label(month) for month in done.calculated_months}
    past_month_labels = build_past_month_labels(month_labels, year_total_labels, gap_month_labels)
    key_process_empty_notice = (
        KEY_PROCESS_ABSENT_NOTICE
        if profile.processes_of(key_process_preset)
        else KEY_PROCESS_EMPTY_NOTICE
    )
    done.values.update(
        key_process_preset=key_process_preset,
        applied_key_processes=applied_key_processes,
        selection=list(selection),
        seen=list(seen),
        included_processes=list(included),
        month_labels=list(month_labels),
        year_total_labels=list(year_total_labels),
        gap_month_labels=gap_month_labels,
        past_month_labels=past_month_labels,
        leading_past_months=leading_past_column_count(list(month_labels), set(past_month_labels)),
        key_process_empty_notice=key_process_empty_notice,
        key_process_title=(
            f"주요공정 - {key_process_preset}" if key_process_preset else "주요공정 확보율"
        ),
    )


def applied_view(done: HomeComputed, table: str) -> str:
    """그 표에 실제로 걸린 보기 — 비교가 붙지 않았으면(잠김 · 비교 리비전 없음) 늘 「값」."""
    if not done.values.get("applied_comparison_revision_id"):
        return TABLE_VIEW_VALUE
    return done.query.lob_view if table == "lob" else done.query.plan_view


# --------------------------------------------------------------------------- 프레임(그림 · 엑셀)
class Frames:
    """그림 묶음과 요약 엑셀이 같은 프레임 함수로 같은 프레임을 받는다(한 요청에 한 번만 짓는다)."""

    def __init__(self, source: calc_entry.CalcSource, done: HomeComputed) -> None:
        self.source = source
        self.done = done
        self._held: dict[str, Any] = {}

    def _once(self, name: str, build: Callable[[], Any]) -> Any:
        if name not in self._held:
            self._held[name] = build()
        return self._held[name]

    def ranking(self) -> pd.DataFrame:
        from capa_simulation.services.dashboard import build_monthly_bottleneck_ranking

        done = self.done
        held: pd.DataFrame = self._once(
            "ranking",
            lambda: build_monthly_bottleneck_ranking(
                done.securement_rate, included_processes=done.included_processes
            ),
        )
        return held

    def lob(self) -> Any:
        from capa_simulation.components.home_summary_workbook import LobTables
        from capa_simulation.services.advance_shipment import advance_shipment_notes
        from capa_simulation.services.dashboard import (
            build_bottleneck_capacity,
            build_monthly_bottleneck_ranking,
            build_monthly_bottleneck_top5_from_ranking,
            build_monthly_bottlenecks_from_ranking,
            build_production_lob_summary,
            build_year_totals,
        )
        from capa_simulation.services.product_share import (
            assign_product_slots,
            build_product_share_cells,
        )

        done = self.done

        lob_view = applied_view(done, "lob")
        compared = lob_view != TABLE_VIEW_VALUE

        def build() -> Any:
            ranking = self.ranking()
            monthly_bottlenecks = build_monthly_bottlenecks_from_ranking(ranking)
            baseline_lob_summary = None
            if done.advance_ratio is not None:
                # 선행 전 B/N 은 선행 전 확보율로 따로 매긴다(지금 화면 `lob_tables` 와 같다).
                baseline_lob_summary = build_production_lob_summary(
                    done.baseline_density,
                    done.baseline_wafer,
                    build_monthly_bottlenecks_from_ranking(
                        build_monthly_bottleneck_ranking(
                            done.baseline_securement,
                            included_processes=done.included_processes,
                        )
                    ),
                )
            return LobTables(
                lob_summary=build_production_lob_summary(
                    done.monthly_density, done.monthly_wafer, monthly_bottlenecks
                ),
                bottleneck_capacity=build_bottleneck_capacity(
                    done.monthly_density, monthly_bottlenecks
                ),
                monthly_top5=build_monthly_bottleneck_top5_from_ranking(
                    ranking, done.monthly_density, monthly_wafer=done.monthly_wafer
                ),
                year_totals=build_year_totals(
                    done.monthly_density, done.monthly_wafer, done.year_total_labels
                ),
                product_share_cells=build_product_share_cells(
                    done.product_volume,
                    done.query.basis,
                    assign_product_slots(
                        done.product_volume_with_edp,
                        self.source.reference_tables["RQ_DISPLAY_ORDER"],
                        past_volume=done.past_products,
                    ),
                    month_labels=done.month_labels,
                    year_total_labels=done.year_total_labels,
                ),
                product_share_basis=done.query.basis,
                baseline_lob_summary=baseline_lob_summary,
                comparison_density=done.comparison_density if compared else None,
                comparison_wafer=done.comparison_wafer if compared else None,
                comparison_percent=lob_view == TABLE_VIEW_PERCENT,
                advance_shipment_notes=(
                    advance_shipment_notes(done.advance_shipment_profile.rows, done.month_labels)
                    if done.show_advance_shipment
                    else None
                ),
            )

        return self._once("lob", build)

    def plan_detail(self) -> Any:
        from capa_simulation.components.home_summary_workbook import PlanDetailTables
        from capa_simulation.components.plan_comparison_dumbbell import plan_comparison_rows
        from capa_simulation.services.dashboard import (
            add_detail_year_totals,
            align_detail_with_comparison,
        )

        done = self.done
        dimensions = done.plan_detail_dimensions
        plan_view = applied_view(done, "plan")

        filtering = done.comparison_detail is not None and done.query.filters_on

        def build() -> Any:
            displayed_detail = done.production_detail
            aligned = None
            comparison_rows = None
            row_sides = None
            if filtering and plan_view == TABLE_VIEW_VALUE:
                # 「값」 보기에서도 거르기는 비교와 맞대 고른다 — 보이는 줄은 현재 줄 그대로
                # (비교에만 있는 줄은 「값」 보기에 서지 않는다).
                matched, against = align_detail_with_comparison(
                    done.production_detail,
                    done.comparison_detail,
                    dimensions,
                    self.source.reference_tables["RQ_DISPLAY_ORDER"],
                )
                kept = matched.loc[
                    plan_filter_mask(matched, against, done.gap_month_labels, done.query),
                    dimensions,
                ]
                displayed_detail = _rows_with_keys(done.production_detail, kept, dimensions)
            if done.comparison_detail is not None and plan_view != TABLE_VIEW_VALUE:
                displayed_detail, aligned = align_detail_with_comparison(
                    done.production_detail,
                    done.comparison_detail,
                    dimensions,
                    self.source.reference_tables["RQ_DISPLAY_ORDER"],
                )
                if filtering:
                    keep = plan_filter_mask(
                        displayed_detail, aligned, done.gap_month_labels, done.query
                    )
                    displayed_detail = displayed_detail.loc[keep].reset_index(drop=True)
                    aligned = aligned.loc[keep].reset_index(drop=True)
                comparison_rows = plan_comparison_rows(
                    done.production_detail,
                    done.comparison_detail,
                    dimensions=dimensions,
                    months=done.gap_month_labels,
                )
                row_sides = one_side_rows(displayed_detail, aligned, done.gap_month_labels)
            return PlanDetailTables(
                detail=add_detail_year_totals(displayed_detail, dimensions, done.year_total_labels),
                dimensions=tuple(dimensions),
                comparison_detail=aligned,
                comparison_rows=comparison_rows,
                row_sides=row_sides,
                percent=plan_view == TABLE_VIEW_PERCENT,
            )

        return self._once("plan_detail", build)

    def bottleneck_details(self) -> pd.DataFrame:
        from capa_simulation.components.home_figures import BOTTLENECK_DETAIL_RANK_LIMIT
        from capa_simulation.services.dashboard import (
            build_monthly_bottleneck_details_from_ranking,
        )

        done = self.done
        held: pd.DataFrame = self._once(
            "bottleneck_details",
            lambda: build_monthly_bottleneck_details_from_ranking(
                self.ranking(), done.monthly_wafer, rank_limit=BOTTLENECK_DETAIL_RANK_LIMIT
            ),
        )
        return held


def plan_filter_mask(
    current: pd.DataFrame, comparison: pd.DataFrame, months: Collection[str], q: HomeQuery
) -> list[bool]:
    """맞춘 두 세부수량 표(같은 줄 차례)의 줄마다 거르기를 지나는가(개편 views-12).

    견주는 달(DB 계산 구간)마다 차이 = 현재 − 비교, 한쪽에만 있는 줄은 없는 쪽을 0 으로 센다
    (one-side-rows (나)). 「바뀐 줄만」 = 차이가 0.5K(증감 글이 서는 문턱) 이상인 달이 있는 줄,
    「차이 n K 넘는 것만」 = |차이| 가 n K 를 넘는 달이 있는 줄. 둘 다 걸리면 둘 다 지나야 한다."""
    import pandas as pd

    columns = [month for month in months if month in current.columns]
    if not columns:
        return [not q.filters_on] * len(current)

    def numbers(frame: pd.DataFrame) -> pd.DataFrame:
        held = pd.DataFrame(index=frame.index)
        for column in columns:
            held[column] = (
                pd.to_numeric(frame[column], errors="coerce")
                if column in frame.columns
                else pd.Series(0.0, index=frame.index)
            )
        return held.fillna(0.0)

    difference = (numbers(current) - numbers(comparison).set_axis(current.index)).abs()
    keep = pd.Series(True, index=current.index)
    if q.changed_only:
        keep &= difference.ge(FILTER_CHANGED_EPSILON).any(axis=1)
    if q.over_on:
        keep &= difference.gt(q.over_k).any(axis=1)
    return [bool(flag) for flag in keep]


def _rows_with_keys(
    frame: pd.DataFrame, keys: pd.DataFrame, dimensions: Sequence[str]
) -> pd.DataFrame:
    """`frame` 에서 분류 칸이 `keys` 의 한 줄과 같은 줄만(차례 그대로 — 빈 분류 값끼리도 같다)."""

    def tuples(source: pd.DataFrame) -> list[tuple[object, ...]]:
        part = source[list(dimensions)].astype(object)
        part = part.where(part.notna(), "\0")
        return [tuple(row) for row in part.itertuples(index=False)]

    wanted = set(tuples(keys))
    return frame.loc[[row in wanted for row in tuples(frame)]].reset_index(drop=True)


def one_side_rows(
    current: pd.DataFrame, comparison: pd.DataFrame, months: Collection[str]
) -> tuple[str | None, ...]:
    """맞춘 두 세부수량 표(같은 줄 차례)의 줄마다 한쪽 표지(개편 views-13 — one-side-rows (나)).

    견주는 달(DB 계산 구간 — `gap_month_labels`)에서 수량이 한쪽에만 있으면 그쪽 표지다 — 현재에만
    있으면 「현재만」, 비교에만 있으면 「비교만」. 과거 구간은 공용 프로필이라 보지 않는다(과거에만
    있는 줄은 표지 없음). 둘 다 없거나 둘 다 있으면 None."""
    import pandas as pd

    from capa_simulation.components.home_plan_detail_figures import (
        SIDE_COMPARISON_ONLY,
        SIDE_CURRENT_ONLY,
    )

    columns = [month for month in months if month in current.columns]

    def present(frame: pd.DataFrame) -> list[bool]:
        held = [column for column in columns if column in frame.columns]
        if not held:
            return [False] * len(frame)
        numeric = cast(
            "pd.DataFrame", frame[held].apply(lambda column: pd.to_numeric(column, errors="coerce"))
        )
        return [bool(flag) for flag in numeric.fillna(0.0).ne(0.0).any(axis=1)]

    sides: list[str | None] = []
    for now, before in zip(present(current), present(comparison), strict=True):
        if now and not before:
            sides.append(SIDE_CURRENT_ONLY)
        elif before and not now:
            sides.append(SIDE_COMPARISON_ONLY)
        else:
            sides.append(None)
    return tuple(sides)


# 그림 자리 → (덩이 이름, config 갈래, 누름 이동). config 는 `home_rendering.render_home_figures` 의
# `st.plotly_chart(config=…)` 그대로다.
LOB_MONTHS_CONFIG: Final = {
    "displayModeBar": False,
    "responsive": True,
    "doubleClick": False,
    "showAxisDragHandles": False,
    "scrollZoom": False,
}
FIGURE_BLOCKS: Final = (
    ("lob.labels", "static", False),
    ("plan_detail.labels", "hover", False),
    ("key_process.labels", "static", False),
    ("bottleneck.labels", "static", False),
    ("lob.months", "lob", True),
    ("plan_detail.months", "static", False),
    ("key_process.months", "hover", True),
    ("bottleneck.months", "hover", True),
)


def build_figures(
    source: calc_entry.CalcSource,
    done: HomeComputed,
    frames: Frames,
    *,
    today: date | None = None,
) -> dict[str, Any]:
    """그림 여덟(+ 덤벨) — 지금 그림 함수를 테마 `mode` 로 못박고 부른다. 푼 그림 사전은 같은 테마
    핀 안에서 카드 손질 차례 표대로 고치고 새 덩이를 덧붙인다(`home_touch`). `today` 는 요청의 업무
    오늘(`_built` 가 질의로 읽음 — 비우면 요청 문맥의 업무 오늘)."""
    from capa_simulation.api import home_touch
    from capa_simulation.api.app import business_today
    from capa_simulation.api.figures import build_in_mode, figure_payload, home_cell_click
    from capa_simulation.components.home_figures import (
        build_bottleneck_detail_figures,
        build_key_process_heatmap_figures,
        build_lob_summary_figures,
        build_plan_detail_figures,
    )
    from capa_simulation.components.home_lob_figures import top5_bar_targets
    from capa_simulation.components.plan_comparison_dumbbell import plan_comparison_figure
    from capa_simulation.components.plotly_layout import hover_chart_config, static_chart_config

    mode = done.query.mode
    thresholds = done.thresholds
    context = home_touch.TouchContext(
        done=done,
        frames=frames,
        mode=mode,
        today=business_today() if today is None else today,
        label_width=HOME_LABEL_WIDTH_PX,
    )

    def build() -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, dict[str, Any]]]:
        # B/N 단일 순위(같은 요청 칸 — 아래 표들이 다시 쓴다) 뒤가 지금 화면 셋째 자리 —
        # 「차트를 그리는 중」.
        frames.ranking()
        _stage(3)
        lob = frames.lob()
        lob_labels, lob_months = build_lob_summary_figures(
            monthly_density=done.monthly_density,
            monthly_top5=lob.monthly_top5,
            bottleneck_capacity=lob.bottleneck_capacity,
            lob_summary=lob.lob_summary,
            month_labels=done.month_labels,
            thresholds=thresholds,
            process_labels=done.labels,
            baseline_lob_summary=lob.baseline_lob_summary,
            comparison_density=lob.comparison_density,
            comparison_wafer=lob.comparison_wafer,
            year_totals=lob.year_totals,
            top5_rate_band=done.top5_band_profile.band,
            past_month_labels=done.past_month_labels,
            product_share_cells=lob.product_share_cells,
            product_share_basis=lob.product_share_basis,
            advance_shipment_notes=lob.advance_shipment_notes,
            comparison_percent=lob.comparison_percent,
        )
        detail = frames.plan_detail()
        detail_labels, detail_months = build_plan_detail_figures(
            production_detail=detail.detail,
            month_labels=done.month_labels,
            detail_dimensions=done.plan_detail_dimensions,
            comparison_detail=detail.comparison_detail,
            year_total_labels=done.year_total_labels,
            gap_month_labels=done.gap_month_labels,
            past_month_labels=done.past_month_labels,
            row_sides=detail.row_sides,
            percent=detail.percent,
        )
        # 덤벨 줄은 줄 단계에서 거른다(`detail.comparison_rows` 는 그대로 — 요약 엑셀이 같은 줄을
        # 읽음). 모두 빠지면 빈 글 길(`DUMBBELL_SAME_TEXT`)이다.
        rows, dropped = home_touch.comparison_rows(detail.comparison_rows)
        context.notes["dumbbell.dropped"] = dropped
        dumbbell = plan_comparison_figure(rows) if rows is not None and not rows.empty else None
        key_labels, key_months = build_key_process_heatmap_figures(
            securement_rate=done.securement_rate,
            key_processes=done.applied_key_processes,
            month_labels=done.month_labels,
            thresholds=thresholds,
            process_labels=done.labels,
            year_total_labels=done.year_total_labels,
            past_month_labels=done.past_month_labels,
            empty_notice=done.key_process_empty_notice,
        )
        bottleneck_labels, bottleneck_months = build_bottleneck_detail_figures(
            monthly_bottleneck_details=frames.bottleneck_details(),
            month_labels=done.month_labels,
            thresholds=thresholds,
            process_labels=done.labels,
            year_total_labels=done.year_total_labels,
            past_month_labels=done.past_month_labels,
        )
        figures = {
            "lob.labels": lob_labels,
            "lob.months": lob_months,
            "plan_detail.labels": detail_labels,
            "plan_detail.months": detail_months,
            "key_process.labels": key_labels,
            "key_process.months": key_months,
            "bottleneck.labels": bottleneck_labels,
            "bottleneck.months": bottleneck_months,
            "dumbbell": dumbbell,
        }
        # B/N Top 5 키보드 자리는 지금처럼 Figure 에서 센다(손질 전 그림).
        top5_items = top5_bar_targets(lob_months)
        specs = home_touch.apply_all(home_touch.specs_of(figures), context)
        return specs, top5_items, home_touch.extras(specs, context)

    specs, top5_items, extra = build_in_mode(mode, build)
    # 지금 화면 넷째 자리(그림 뒤) — 「화면에 전달하는 중」.
    _stage(4)
    configs = {
        "static": static_chart_config(),
        "hover": hover_chart_config(),
        "lob": dict(LOB_MONTHS_CONFIG),
    }

    out: dict[str, Any] = {}
    # B/N Top 5 막대마다 키보드 자리 · 이동 정보(화면이 막대 위에 단추를 얹어 Tab · Enter 로 연다).
    out[f"{VIEW}/top5.keys"] = {"items": top5_items}
    click = home_cell_click()
    for name, config, clickable in FIGURE_BLOCKS:
        out[f"{VIEW}/{name}"] = figure_payload(
            specs[name], mode=mode, config=configs[config], click=click if clickable else None
        )
    # 「시나리오 비교 · 차이 큰 분류」 는 계획 세부수량 보기가 차이 · % 차이일 때만(개편 views-11).
    if done.applied_comparison_revision_id and applied_view(done, "plan") != TABLE_VIEW_VALUE:
        if specs["dumbbell"] is None:
            out[f"{VIEW}/dumbbell.empty"] = {"items": [DUMBBELL_SAME_TEXT]}
        else:
            out[f"{VIEW}/dumbbell"] = figure_payload(
                specs["dumbbell"], mode=mode, config={"staticPlot": False}
            )
    out.update(extra)
    return out


# --------------------------------------------------------------------------- 사이드바 재료
def _official_identity(database: str) -> Any:
    """칩 재료 공식버전 — 지금 앱은 입장 요약이 세션에 둔 값(`latest_official_identity` — 머리 띠
    「공식 vN」 과 같은 값)을 쓴다. 새 서버는 머리 띠가 읽는 같은 30초 확인 칸
    (`calc_entry.latest_official_release`)을 같은 꼴로 짓는다."""
    from capa_simulation.components.intro_summary import OfficialIdentity

    release = calc_entry.latest_official_release(database)
    if release is None:
        return None
    return OfficialIdentity(**{name: getattr(release, name) for name in OfficialIdentity._fields})


def chips(
    source: calc_entry.CalcSource | None, database: str, *, settings_ready: bool
) -> dict[str, Any] | None:
    """주요 Case 칩 셋(`home_main_case_chips._slot_chips_now` 와 같은 재료). 읽지 못하면
    None(칩 필드가
    서지 않는다). 칠할 기준은 이 요청이 연 저장 리비전이다(편집본은 칠하지 않는다 —
    `painting_reference`)."""
    from capa_simulation.components.home_main_case_chips import (
        CHIP_FIELD_NAME,
        OUTSIDE_SLOTS_TEXT,
        outside_slots,
        slot_chips,
        stopped_chips,
    )
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import load_main_case_targets
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.main_cases import MAIN_CASE_NUMBERS, main_case_slots

    if source is None or not is_pristine_content_token(source.content_token):
        active: tuple[str | None, str | None] = (None, None)
    else:
        active = (source.scenario_id, source.revision_id)
    try:
        targets = load_main_case_targets(database)
        official = _official_identity(database)
    except BOOTSTRAP_ERRORS:
        return None
    slots = main_case_slots(
        official=official,
        cases=[targets.profile.case(case_no) for case_no in MAIN_CASE_NUMBERS],
        scenarios=targets.scenarios,
        revisions=targets.revisions,
    )
    made = slot_chips(
        slots,
        official_release_no=None if official is None else official.release_no,
        active=active,
    )
    shown = made if settings_ready else stopped_chips(made)
    outside = outside_slots(made, active)
    return {
        "name": CHIP_FIELD_NAME,
        "status": OUTSIDE_SLOTS_TEXT if outside else None,
        "outside": outside,
        "painted": next((chip.text for chip in made if chip.painted), None),
        "items": [
            {
                "key": chip.key,
                "text": chip.text,
                "help": chip.help,
                "target": None if chip.target == (None, None) else list(chip.target),
                "painted": chip.painted,
                "disabled": chip.disabled,
                "dashed": chip.dashed,
            }
            for chip in shown
        ],
    }


def line_class(
    group_rows: Sequence[tuple[str, str]],
    options: Sequence[str] | None,
    applied: Collection[str] = (),
) -> dict[str, Any] | None:
    """「라인 그룹」 줄(`home.py:render_line_class`) — 대응이 없으면 None.

    `options` 가 None 이면 계산이 멈춘 회차(모두 잠금). 기준값(이 세션 전용)은 브라우저가
    든다 — 서버는 칠함 · 잠금 · 그룹 공정만."""
    from capa_simulation.services.process_group import process_group_buttons

    buttons = process_group_buttons(tuple(group_rows), tuple(options or ()))
    if not buttons:
        return None
    applied_set = set(applied)
    items = []
    for group, members in buttons:
        painted = options is not None and bool(members) and set(members) == applied_set
        reason = (
            LINE_CLASS_STOPPED_HELP
            if options is None
            else (None if members else PROCESS_GROUP_ABSENT_HELP)
        )
        items.append(
            {
                "group": group,
                "members": list(members),
                "painted": painted,
                "disabled": reason is not None,
                "help": reason,
            }
        )
    return {
        "name": LINE_CLASS_LABEL,
        "columns": LINE_CLASS_GRID_COLUMNS if len(buttons) > LINE_CLASS_ONE_ROW_MAX else None,
        "items": items,
        "stopped": options is None,
        # 기준값을 짓고 되돌리는 재료(브라우저가 든다) — 이번 선택지 차례와 지금 판정 대상.
        "options": list(options or ()),
        "applied": [process for process in (options or ()) if process in applied_set],
    }


def toggles(
    q: HomeQuery, *, comparison_ready: bool, filters_stopped: bool = False
) -> dict[str, Any]:
    """「LOB 표시 조건」 토글 여섯 · 제품별 비중 단위(카드 차례).

    GAP 토글은 카드에서 걷었다 — 「Capa LOB 현황」 · 「계획 세부수량」 제목 줄의 표 보기
    (`table_views`)가 맡는다(개편 views-11 · home-diff-view (나))."""
    from capa_simulation.home_state import COMPARISON_TOGGLE_KEY, HOME_TOGGLE_LABELS
    from capa_simulation.services.product_share import PRODUCT_SHARE_BASES

    names = {key: name for name, key in TOGGLE_PARAMS}
    items = [
        {
            "key": key,
            "param": names[key],
            "label": label,
            "value": q.toggle(key),
            "disabled": False,
            "help": None,
        }
        for key, label in HOME_TOGGLE_LABELS.items()
        if key != COMPARISON_TOGGLE_KEY
    ]
    return {
        "items": items,
        "filters": plan_filters(q, comparison_ready=comparison_ready, stopped=filters_stopped),
        "basis": {
            "label": SHARE_BASIS_LABEL,
            "options": list(PRODUCT_SHARE_BASES),
            "value": q.basis,
        },
    }


def filters_text(q: HomeQuery) -> str:
    """걸린 거르기 글(요약 엑셀 머리 줄) — 예 「바뀐 줄만 · 차이 5K 넘는 것만」."""
    parts: list[str] = []
    if q.changed_only:
        parts.append(FILTER_CHANGED_LABEL)
    if q.over_on:
        parts.append(f"{FILTER_OVER_BEFORE} {q.over_k:g}{FILTER_OVER_AFTER}")
    return " · ".join(parts)


def plan_filters(q: HomeQuery, *, comparison_ready: bool, stopped: bool = False) -> dict[str, Any]:
    """「LOB 표시 조건」 카드의 계획 세부수량 거르기 두 줄(개편 views-12 — M6 (가) 사이드바 한 곳).

    비교 시나리오가 없으면 잠그고 GAP 잠김 풍선과 같은 까닭, 계산이 멈춘 회차(비교 때문이 아닌)는
    「라인 그룹」 과 같은 멈춤 까닭으로 잠근다. 켠 토글 · 숫자가 걸린 조건 표지다."""
    from capa_simulation.components.home_preference import GAP_LOCKED_HELP

    help_text = (
        GAP_LOCKED_HELP if not comparison_ready else (LINE_CLASS_STOPPED_HELP if stopped else None)
    )
    locked = help_text is not None
    return {
        "changed": {
            "key": "changed",
            "label": FILTER_CHANGED_LABEL,
            "value": q.changed_only,
            "disabled": locked,
            "help": help_text,
        },
        "over": {
            "key": "over",
            "label": FILTER_OVER_BEFORE,
            "unit": FILTER_OVER_AFTER,
            "value": q.over_on,
            "k": q.over_k,
            "disabled": locked,
            "help": help_text,
        },
    }


def table_views(q: HomeQuery, *, comparison_ready: bool, stopped: bool = False) -> dict[str, Any]:
    """두 표 제목 줄의 「값 · 차이 · % 차이」(개편 views-11 · home-diff-view (나) — 표마다 따로).

    비교 시나리오가 없으면 「차이 · % 차이」 를 잠그고 지금 GAP 잠김 풍선 글을 싣는다(보기는
    「값」).
    `stopped` 는 비교 계획을 읽다 멈춘 회차 — 그림 틀이 서지 않으므로 화면은 멈춘 마크 위에 같은
    단추 줄 하나를 세워 「값」 으로 돌아가게 한다(임시 자리 — 다음 보드)."""
    from capa_simulation.components.home_preference import GAP_LOCKED_HELP

    locked = not comparison_ready
    return {
        "options": [{"value": value, "label": label} for value, label in TABLE_VIEWS],
        "lob": TABLE_VIEW_VALUE if locked else q.lob_view,
        "plan": TABLE_VIEW_VALUE if locked else q.plan_view,
        "locked": locked,
        "help": GAP_LOCKED_HELP if locked else None,
        "stopped": stopped,
    }


def view_card(
    source: calc_entry.CalcSource | None,
    database: str,
    q: HomeQuery,
    *,
    comparison_ready: bool,
    group_rows: Sequence[tuple[str, str]],
    options: Sequence[str] | None,
    applied: Collection[str],
    filters_stopped: bool = False,
) -> dict[str, Any]:
    """「LOB 표시 조건」 카드 덩이.

    `items` 는 지문 대조용 보이는 글 차례다(카드 이름 · 칩 필드 이름 · 「슬롯 밖」 · 칩 글 ·
    「라인 그룹」 · 그룹 단추 글 — 지금 앱 카드의 글 잎 · 단추 이름표 차례)."""
    chip_field = chips(source, database, settings_ready=options is not None)
    row = line_class(group_rows, options, applied)
    items: list[str] = [VIEW_CARD_LABEL]
    if chip_field is not None:
        items.append(chip_field["name"])
        if chip_field["status"]:
            items.append(chip_field["status"])
        items.extend(chip["text"] for chip in chip_field["items"])
    if row is not None:
        items.append(row["name"])
        items.extend(item["group"] for item in row["items"])
    return {
        "items": items,
        "label": VIEW_CARD_LABEL,
        "icon": VIEW_CARD_ICON,
        "chips": chip_field,
        "line_class": row,
        "toggles": toggles(q, comparison_ready=comparison_ready, filters_stopped=filters_stopped),
    }


def _conditions(
    source: calc_entry.CalcSource | None,
    selected: tuple[int, int],
    done: HomeComputed | None,
    fields: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """조회 조건 패널 — 껍데기 줄(시나리오 · 조회기간) + HOME 칸 둘(공정 필터 · 주요공정 히트맵).

    `items` 는 지금 앱 조건 구역의 보이는 글 차례다 — 지문 뜨기(`condition_items`)가 이름 줄 글과
    key 가 `_field` 로 끝나는 값 칸 단추만 읽으므로 같은 규칙으로 싣는다(공정 필터 값 칸 key 는
    `…_dialog_open` 이라 빠진다)."""
    from capa_simulation.api.shell_status import _icon_text, conditions
    from capa_simulation.services.month_columns import month_label

    if done is None:
        period = ("selected", *selected)
    elif done.period_state in ("applied", "past_outside") and done.error is None:
        period = ("applied", done.effective_start, done.effective_end)
    elif done.period_state in ("unavailable", "stopped"):
        period = (done.period_state, *selected)
    elif done.error is not None and "effective_start" in done.values:
        period = ("applied", done.effective_start, done.effective_end)
    else:
        period = ("selected", *selected)
    out = conditions(source, selected, period=period)  # type: ignore[arg-type]
    if done is not None and done.period_state == "past_outside" and done.error is None:
        first = int(done.first_hidden_past or 0)
        status = _icon_text(f":material/info: 과거 밖 · {month_label(first)}부터")
        for row in out["rows"]:
            if row["slug"] == "period":
                row["status"] = status
        out["items"] = []
        for row in out["rows"]:
            out["items"].append(row["name"])
            if row["status"]:
                out["items"].append(row["status"]["text"])
            out["items"].append(row["value"])
    for item in fields:
        out["rows"].append(item)
        out["items"].append(item["name"])
        if item.get("status"):
            out["items"].append(item["status"]["text"])
        if str(item.get("key", "")).endswith("_field"):
            out["items"].append(item["value"])
    return out


def _field(
    slug: str,
    name: str,
    value: str,
    *,
    key: str,
    icon: str,
    hint: str | None = None,
    disabled: bool = False,
    help: str | None = None,
) -> dict[str, Any]:
    return {
        "slug": slug,
        "name": name,
        "status": None if hint is None else {"text": hint},
        "value": value,
        "icon": icon,
        "pending": False,
        "key": key,
        "disabled": disabled,
        "help": help,
        "page": True,
    }


def _key_process_field(done: HomeComputed) -> dict[str, Any]:
    from capa_simulation.components.home_preference import (
        KEY_PROCESS_FIELD_KEY,
        KEY_PROCESS_FIELD_LABEL,
        KEY_PROCESS_LOCKED_HELP,
    )

    names = list(done.key_process_profile.preset_names)
    if not names:
        return _field(
            "key_process",
            KEY_PROCESS_FIELD_LABEL,
            "프리셋 없음",
            key=KEY_PROCESS_FIELD_KEY,
            icon="dataset",
            disabled=True,
            help=KEY_PROCESS_LOCKED_HELP,
        )
    shown = len(done.applied_key_processes)
    return _field(
        "key_process",
        KEY_PROCESS_FIELD_LABEL,
        f"{done.key_process_preset} · {shown}공정",
        key=KEY_PROCESS_FIELD_KEY,
        icon="dataset",
    )


def key_process_presets(done: HomeComputed) -> dict[str, Any]:
    """「주요공정 히트맵」 팝업 재료 — 프리셋마다 미리보기(`key_process_preview` 의 글,
    마크다운 막음
    없이)."""
    from capa_simulation.components.home_preference import KEY_PROCESS_FIELD_LABEL

    profile = done.key_process_profile
    known = set(done.process_options)
    items = []
    for name in profile.preset_names:
        processes = profile.processes_of(name)
        shown = [done.labels.label(process) for process in processes if process in known]
        absent = [done.labels.label(process) for process in processes if process not in known]
        text = f"{len(shown)}공정 · " + " · ".join(shown) if shown else "그릴 공정 없음"
        if absent:
            text += " · 이 화면에 없음: " + ", ".join(absent)
        items.append({"name": name, "preview": text})
    return {"title": KEY_PROCESS_FIELD_LABEL, "applied": done.key_process_preset, "items": items}


# --------------------------------------------------------------------------- 알림
def alerts(source: calc_entry.CalcSource, done: HomeComputed) -> list[dict[str, Any]]:
    """HM-02(측정률 1.0 가정) · HM-04(선행 B/O 못 붙인 달) — 화면이 내는 차례."""
    from capa_simulation import alerts as alert_kit
    from capa_simulation.components.capacity_assumption_notice import (
        _table_to_open,
        assumption_message,
        assumption_short,
    )
    from capa_simulation.components.home_preference import _month_labels, unapplied_advance_text
    from capa_simulation.navigation import REFERENCE_DATA
    from capa_simulation.page_tabs_state import tab_label

    assumptions = done.assumed_capacity_defaults
    message = assumption_message(assumptions.counts, assumptions.months)
    whole = _scope(source, None)
    full = f"{PAGE_TITLE} — {alert_kit.plain_text(message)}" if message else None
    hm02 = alert_kit.state_note(
        "HM-02",
        scope=whole["scope"],
        content={
            table: [count, list(assumptions.months.get(table, ()))]
            for table, count in sorted(assumptions.counts.items())
            if count
        },
        active=bool(message),
        text=assumption_short(assumptions.counts) if message else None,
        full=full,
        scope_label=whole["label"],
        tab=_table_to_open(assumptions.counts),
        goto=(tab_label(REFERENCE_DATA), REFERENCE_DATA.href),
        # 세션을 읽지 않는다(화면 · 주소는 goto · `_paged` 가 단다).
        pageless=True,
    )
    months = list(done.unapplied_advance_months)
    viewed = _scope(source, (done.effective_start, done.effective_end))
    labels = _month_labels(months) if months else ""
    hm04 = alert_kit.state_note(
        "HM-04",
        scope=viewed["scope"],
        content=sorted(int(month) for month in months),
        active=bool(months),
        text=unapplied_advance_text(months),
        full=(
            f"선행 B/O 반영 계획이 0 이하가 되어 적용하지 못한 달이 있습니다: {labels}. 해당 달은 "
            "기존 계획 그대로 그립니다. 선행 B/O 는 「HOME 설정」 → 선행 · 보정 탭에서 고칩니다."
        ),
        scope_label=viewed["label"],
        pageless=True,
    )
    return [_paged(hm02), _paged(hm04)]


# LOB 판 머리 줄(그림 맨 윗줄 「구분 · 달」) 글 · 글 크기 — `home_lob_figures` 표 첫 줄과 같은 값.
# 화면은 판을 내렸을 때 이 글로 머리 줄을 위에 다시 세운다(보드 답 D3-FIT 줄 1 · D3-BULK 줄 1 —
# 그림 안 머리는 붙일 수 없다).
LOB_HEAD_LABEL: Final = "구분"
LOB_HEAD_FONT_PX: Final = 21
# 새 HOME 라벨 칸 폭(px — 2026-12-13 HOME 차트 개선 보드 답 home-frame 나). 그림 함수는 지금 앱
# 상수 `home_dimensions.DASHBOARD_LABEL_COLUMN_WIDTH_PX`(260 — 공정 Capa 상세 · 제약 시뮬레이션 ·
# 가용설비 GAP 도 같은 상수)로 짓고, 라벨 그림 넷의 260 기준 셈은 손질(`home_touch.fit_labels`)이 이
# 폭으로 다시 한다.
HOME_LABEL_WIDTH_PX: Final = 200
# 새 HOME 구획 제목 띠(계획 세부수량 · 주요공정 · 상세 B/N — 라벨 칸 제목 줄과 월 칸 짝 빈 줄이 같은
# 높이)의 위 · 아래 안쪽 여백(px — 2026-12-13 보드 답 home-frame 라). 띠 = 위 + 제목 글줄 + 아래 =
# 40(지금 앱 `DASHBOARD_TITLE_BAND_PX` 58 = 구획 사이 24 + 글줄 + 제목→시트 10 은 그대로).
HOME_BAND_PAD_PX: Final = (10, 6)


# --------------------------------------------------------------------------- 덩이
def layout() -> dict[str, Any]:
    """두 칸 그림 틀 치수(`home_dimensions` · `tokens` · 새 HOME 라벨 칸 · 제목 띠) — 화면은 이
    값으로 격자를 짓는다. `band_pad` 는 구획 제목 띠의 위 · 아래 안쪽 여백이다(띠 = 위 + 글줄 +
    아래)."""
    from capa_simulation.components.home_dimensions import (
        DASHBOARD_PANEL_TITLE_GAP_PX,
        DASHBOARD_TITLE_LINE_PX,
        LOB_TABLE_HEADER_HEIGHT_PX,
    )
    from capa_simulation.design import tokens

    return {
        "label_width": HOME_LABEL_WIDTH_PX,
        "month_width": tokens.MONTH_COLUMN_WIDTH_PX,
        "title_band": HOME_BAND_PAD_PX[0] + DASHBOARD_TITLE_LINE_PX + HOME_BAND_PAD_PX[1],
        "band_pad": list(HOME_BAND_PAD_PX),
        "title_line": DASHBOARD_TITLE_LINE_PX,
        "scrollbar": tokens.SCROLLBAR_HEIGHT_PX,
        "panel_gap": DASHBOARD_PANEL_TITLE_GAP_PX,
        "section_gap": tokens.SECTION_GAP_PX,
        "title_sheet_gap": tokens.SECTION_TITLE_SHEET_GAP_PX,
        "scroll_threshold": tokens.DASHBOARD_MONTH_SCROLL_THRESHOLD,
        "head": {
            "label": LOB_HEAD_LABEL,
            "height": LOB_TABLE_HEADER_HEIGHT_PX,
            "font": LOB_HEAD_FONT_PX,
        },
    }


def _resolved(done: HomeComputed) -> dict[str, Any]:
    return {
        "include": done.values.get("selection"),
        "seen": done.values.get("seen"),
        "preset": done.values.get("key_process_preset"),
        "comparison": list(done.comparison_pair) if done.comparison_pair else [],
    }


def stopped_blocks(
    source: calc_entry.CalcSource | None,
    database: str,
    selected: tuple[int, int],
    done: HomeComputed | None,
    *,
    message: str,
    note: dict[str, Any],
    q: HomeQuery,
    group_rows: Sequence[tuple[str, str]],
    comparison_ready: bool,
) -> dict[str, Any]:
    """계산이 멈춘 화면(`home.py:844-889`) — 잠긴 칸 둘 · HM-01 · 카드(칩 · 잠긴 라인 그룹 ·
    토글)."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.components.home_preference import (
        KEY_PROCESS_FIELD_KEY,
        KEY_PROCESS_FIELD_LABEL,
    )
    from capa_simulation.page_bootstrap import empty_state, stopped_field_value

    value = stopped_field_value(message)
    fields = [
        _field(
            "process_filter",
            PROCESS_FIELD_LABEL,
            value,
            key=PROCESS_FIELD_KEY,
            icon=PROCESS_FIELD_ICON,
            hint=PROCESS_FIELD_HINT,
            disabled=True,
        ),
        _field(
            "key_process",
            KEY_PROCESS_FIELD_LABEL,
            value,
            key=KEY_PROCESS_FIELD_KEY,
            icon="dataset",
            disabled=True,
        ),
    ]
    state = empty_state(message)
    return {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/conditions": _conditions(source, selected, done, fields),
        f"{VIEW}/card.view": view_card(
            source,
            database,
            q,
            comparison_ready=comparison_ready,
            group_rows=group_rows,
            options=None,
            applied=(),
            # 비교 때문에 멈춘 회차는 거르기를 끌 수 있어야 한다(거르기도 비교 계획을 읽게 한다).
            filters_stopped=not (done is not None and done.values.get("comparing")),
        ),
        f"{VIEW}/error": {
            "code": "HM-01",
            "message": message,
            "mark": None if state is not None else MARK_LABEL,
            "next": None if state is not None else MARK_NEXT,
            "line": None if state is None else state.line,
        },
        f"{VIEW}/alerts": {"items": [note]},
        f"{VIEW}/layout": layout(),
        f"{VIEW}/table_views": table_views(
            q,
            comparison_ready=comparison_ready,
            stopped=bool(done is not None and done.values.get("comparing")),
        ),
    }


def blocks(
    source: calc_entry.CalcSource,
    done: HomeComputed,
    *,
    with_figures: bool = True,
    today: date | None = None,
) -> dict[str, Any]:
    """화면 덩이(등록표 id → 자료). 서지 않는 덩이는 키를 두지 않는다(등록표 `contract.absent`).
    `today` 는 그림 손질이 읽는 요청의 업무 오늘(`build_figures`)."""
    database = source.database
    if done.error is not None:
        return stopped_blocks(
            source,
            database,
            done.selected,
            done,
            message=done.error,
            note=done.error_note or {},
            q=done.query,
            group_rows=done.group_rows,
            comparison_ready=done.comparison_ready,
        )
    options = done.process_options
    included = done.included_processes
    process_field = _field(
        "process_filter",
        PROCESS_FIELD_LABEL,
        process_field_value(len(set(included) & set(options)), len(options)),
        key=PROCESS_FIELD_KEY,
        icon=PROCESS_FIELD_ICON,
        hint=PROCESS_FIELD_HINT,
        disabled=not options,
    )
    out: dict[str, Any] = {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/conditions": _conditions(
            source, done.selected, done, [process_field, _key_process_field(done)]
        ),
        f"{VIEW}/card.view": view_card(
            source,
            database,
            done.query,
            comparison_ready=done.comparison_ready,
            group_rows=done.group_rows,
            options=options,
            applied=included,
        ),
        f"{VIEW}/alerts": {"items": alerts(source, done)},
        f"{VIEW}/layout": layout(),
        f"{VIEW}/table_views": table_views(done.query, comparison_ready=done.comparison_ready),
        f"{VIEW}/axis": {
            "month_labels": done.month_labels,
            "leading_past": done.leading_past_months,
        },
        f"{VIEW}/sections": {
            "lob": LOB_TITLE,
            "plan_detail": PLAN_DETAIL_TITLE,
            "key_process": done.key_process_title,
            "bottleneck": BOTTLENECK_TITLE,
            "bottleneck_mark": (
                None
                if done.bottleneck_mark is None
                else {"caption": done.bottleneck_mark.caption, "help": done.bottleneck_mark.help}
            ),
        },
        f"{VIEW}/key_process.presets": key_process_presets(done),
        f"{VIEW}/summary_sheet": {
            "make": "요약 엑셀 만들기",
            "label": "요약 엑셀",
        },
    }
    note = str(done.summary_profile.note)
    if note.strip():
        out[f"{VIEW}/summary_note"] = {"items": [note], "label": SUMMARY_NOTE_LABEL}
    if done.applied_comparison_revision_id and applied_view(done, "plan") != TABLE_VIEW_VALUE:
        from capa_simulation.components.plan_comparison_dumbbell import DEFAULT_TOP_N

        out[f"{VIEW}/dumbbell.label"] = {
            "items": [DUMBBELL_LABEL],
            # 그림 밑 캡션(`render_plan_comparison_dumbbell` 의 글).
            "caption": f"조회 기간 합계 · 차이 큰 순 최대 {DEFAULT_TOP_N}개",
        }
    if with_figures:
        frames = Frames(source, done)
        out.update(build_figures(source, done, frames, today=today))
        if (
            done.query.filters_on
            and done.applied_comparison_revision_id
            and frames.plan_detail().detail.empty
        ):
            from capa_simulation.components.home_dimensions import (
                lower_delta_row_height,
                table_row_height,
            )
            from capa_simulation.components.home_plan_detail_figures import (
                DETAIL_HEADER_FONT_SIZE_PX,
                DETAIL_VALUE_FONT_SIZE_PX,
            )

            # 거른 결과가 비면 표 자리(머리 아래 빈 줄)에 빈 결과 한 줄(UI-STA-03).
            out[f"{VIEW}/plan_detail.empty"] = {
                "items": [FILTER_EMPTY_TEXT],
                "top": table_row_height(DETAIL_HEADER_FONT_SIZE_PX),
                "height": lower_delta_row_height(DETAIL_VALUE_FONT_SIZE_PX),
            }
    return out


# --------------------------------------------------------------------------- 공정 필터 팝업
def process_filter(source: calc_entry.CalcSource, done: HomeComputed) -> dict[str, Any]:
    """공정 필터 팝업 재료(`home.py:_process_filter_dialog`).

    공정 단추 묶음(구역 · 최저 확보율 · 풍선), 자동 갱신 표지, 계산 밖 표지, 그룹 단추. 풍선 끝
    줄(ON · OFF)은 초안에 따라 바뀌어 둘 다 싣는다."""
    from capa_simulation.auto_official_update_runner import auto_off_marks
    from capa_simulation.components.outside_calculation_mark import whole_outside_bases
    from capa_simulation.components.process_picker import tile_rate_text, tile_tooltip_text
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import get_scenario_repository
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.process_group import process_group_buttons
    from capa_simulation.services.process_picker import build_process_picker_summary
    from capa_simulation.services.securement_threshold import securement_threshold_caption
    from capa_simulation.services.simulation_cache import get_unimplemented_basis_processes

    options = list(done.process_options)
    start, end = done.effective_start, done.effective_end
    picker = build_process_picker_summary(
        done.securement_rate,
        options,
        start_month=start,
        end_month=end,
        thresholds=done.thresholds,
    )
    try:
        marks = auto_off_marks(
            get_scenario_repository(source.database), source.scenario_id, source.revision_id
        )
    except BOOTSTRAP_ERRORS:
        marks = {}
    outside = whole_outside_bases(
        get_unimplemented_basis_processes(
            source.content_token, start, end, _reqb=source.active["tables"]["RQ_REQB"]
        ),
        options,
    )
    shown = done.labels.unique_format_func(options)
    items = []
    for item in picker:
        label = shown(item.process)
        mark = marks.get(item.process)
        basis = outside.get(item.process)
        items.append(
            {
                "process": item.process,
                "label": label,
                "group": item.group,
                "rate": tile_rate_text(item, outside=basis),
                "mark": mark,
                "tip_on": tile_tooltip_text(item, label, enabled=True, mark=mark, outside=basis),
                "tip_off": tile_tooltip_text(item, label, enabled=False, mark=mark, outside=basis),
            }
        )
    caption = securement_threshold_caption(done.thresholds, start_month=start, end_month=end)
    groups = [
        {"group": group, "members": list(members)}
        for group, members in process_group_buttons(tuple(done.group_rows), tuple(options))
    ]
    return {
        "title": PROCESS_FIELD_LABEL,
        "help": (
            f"B/N·확보율 판정에 넣을 공정 · {month_label(start)}–{month_label(end)} · {caption}"
        ),
        "apply_help": PICKER_APPLY_HELP,
        "options": options,
        "applied": list(done.selection),
        "included": list(done.included_processes),
        "sections": [{"group": group, "title": title} for group, title in PICKER_GROUPS],
        "no_shortfall": None
        if any(item.group == "shortfall" for item in picker)
        else PICKER_NO_SHORTFALL,
        "items": items,
        "group_buttons": [
            {
                **group,
                "disabled": not group["members"],
                "help": None if group["members"] else PROCESS_GROUP_ABSENT_HELP,
            }
            for group in groups
        ],
        "labels": {option: shown(option) for option in options},
    }


# --------------------------------------------------------------------------- 요약 엑셀
def summary_workbook(source: calc_entry.CalcSource, done: HomeComputed) -> tuple[str, bytes]:
    """HOME 요약 엑셀(`home.py:_summary_heading` · `_summary_cautions` · `_home_summary_bytes`)."""
    from capa_simulation.components.app_header import header_lines
    from capa_simulation.components.capacity_assumption_notice import (
        assumption_message,
        assumption_short,
    )
    from capa_simulation.components.edit_file_tail import with_unsaved_tail
    from capa_simulation.components.home_main_case_chips import OUTSIDE_SLOTS_TEXT
    from capa_simulation.components.home_preference import unapplied_advance_text
    from capa_simulation.components.home_summary_workbook import (
        HomeSummaryRequest,
        home_summary_file_name,
        home_summary_workbook,
    )
    from capa_simulation.components.revision_label import revision_label
    from capa_simulation.home_state import (
        ADVANCE_SHIPMENT_TOGGLE_KEY,
        ADVANCE_TOGGLE_KEY,
        COMPARISON_TOGGLE_KEY,
        EDP_TOGGLE_KEY,
        EXECUTION_TOGGLE_KEY,
        HOME_TOGGLE_LABELS,
        PAST_DATA_TOGGLE_KEY,
        PLAN_DETAIL_CUSTOMER_KEY,
    )
    from capa_simulation.korea_time import kst_clock
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import get_scenario_repository
    from capa_simulation.scenario_activation import ActiveScenarioLabel
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.securement_threshold import securement_threshold_caption

    frames = Frames(source, done)
    chip_field = chips(source, source.database, settings_ready=True)
    painted = None if chip_field is None else chip_field["painted"]
    outside = bool(chip_field and chip_field["outside"])
    # GAP 은 카드에서 걷었다 — 표 보기 한 줄(「차이 보기」)이 따로 선다(개편 views-11).
    toggles_on = {
        ADVANCE_TOGGLE_KEY: done.show_advance,
        ADVANCE_SHIPMENT_TOGGLE_KEY: done.show_advance_shipment,
        EXECUTION_TOGGLE_KEY: done.show_execution,
        PLAN_DETAIL_CUSTOMER_KEY: done.plan_detail_customer,
        EDP_TOGGLE_KEY: done.include_edp,
        PAST_DATA_TOGGLE_KEY: done.include_past,
    }
    shown = [
        label
        for key, label in HOME_TOGGLE_LABELS.items()
        if key != COMPARISON_TOGGLE_KEY and toggles_on[key]
    ]
    view_names = dict(TABLE_VIEWS)
    views_line = (
        f"{LOB_TITLE} {view_names[applied_view(done, 'lob')]} · "
        f"{PLAN_DETAIL_TITLE} {view_names[applied_view(done, 'plan')]}"
    )
    top, _bottom = header_lines(
        ActiveScenarioLabel(
            scenario_id=source.scenario_id,
            revision_id=source.revision_id,
            scenario_name=source.scenario_name,
            simulation_code=source.simulation_code,
            source_type=source.source_type,
            registered_at=source.registered_at,
            revision_no=source.revision_no,
            revision_name=source.revision_name,
            saved_at=source.saved_at,
            first_month=source.first_month,
            last_month=source.last_month,
        ),
        official=source.official,
        unsaved=not is_pristine_content_token(source.content_token),
        newer_revision_no=source.newer_revision_no,
    )
    selected = done.selected
    effective = (done.effective_start, done.effective_end)
    chosen = f"{month_label(selected[0])}–{month_label(selected[1])}"
    applied = f"{month_label(effective[0])}–{month_label(effective[1])}"
    options = done.process_options
    included = done.included_processes
    heading: list[tuple[str, str]] = [
        ("시나리오", top),
        ("조회기간", chosen if chosen == applied else f"{chosen} · 적용 {applied}"),
        *((("주요 Case", painted),) if painted else ()),
        (PROCESS_FIELD_LABEL, process_field_value(len(set(included) & set(options)), len(options))),
        ("주요공정 프리셋", done.key_process_preset or "없음"),
        ("표시 조건", " · ".join(shown) if shown else "없음"),
        (TABLE_VIEW_HEADING, views_line),
        *(
            ((FILTER_HEADING, filters_text(done.query)),)
            if done.query.filters_on and done.applied_comparison_revision_id
            else ()
        ),
        ("제품별 비중 단위", done.query.basis),
        (
            "판정 기준",
            securement_threshold_caption(
                done.thresholds, start_month=effective[0], end_month=effective[1]
            ),
        ),
    ]
    cautions: list[tuple[str, str]] = []
    assumed = done.assumed_capacity_defaults
    if assumption_message(assumed.counts, assumed.months):
        cautions.append(("측정률 가정", assumption_short(assumed.counts)))
    if done.unapplied_advance_months:
        cautions.append(("선행 B/O", unapplied_advance_text(done.unapplied_advance_months)))
    if done.bottleneck_mark is not None:
        names = " · ".join(done.labels.label(name) for name in done.outside_order)
        cautions.append(("계산 밖", f"{done.bottleneck_mark.caption} — {names}"))
    if outside:
        cautions.append(("주요 Case", OUTSIDE_SLOTS_TEXT))
    if done.applied_comparison_revision_id:
        scenario_id = done.comparison_pair[0] if done.comparison_pair else ""
        revision_id = done.applied_comparison_revision_id
        try:
            repository = get_scenario_repository(source.database)
            scenario = next(
                (item for item in repository.list_scenarios() if item.scenario_id == scenario_id),
                None,
            )
            revision = next(
                (
                    item
                    for item in repository.list_revisions(scenario_id)
                    if item.revision_id == revision_id
                ),
                None,
            )
            name = (
                revision_id
                if scenario is None or revision is None
                else f"{scenario.scenario_name} · {revision_label(revision)}"
            )
        except BOOTSTRAP_ERRORS:
            name = revision_id
        heading.append(("비교 리비전", name))
    heading.append(("만든 시각", f"{kst_clock(time.time(), '%Y-%m-%d %H:%M')} KST"))
    body = home_summary_workbook(
        HomeSummaryRequest(
            heading=tuple(heading),
            cautions=tuple(cautions),
            summary_note=done.summary_profile.note,
            month_labels=tuple(done.month_labels),
            year_total_labels=tuple(done.year_total_labels),
            past_month_labels=frozenset(done.past_month_labels),
            gap_month_labels=frozenset(done.gap_month_labels),
            thresholds=done.thresholds,
            process_labels=done.labels,
            lob=frames.lob(),
            plan_detail=frames.plan_detail(),
            securement_rate=done.securement_rate,
            key_processes=tuple(done.applied_key_processes),
            key_process_title=done.key_process_title,
            key_process_empty_notice=done.key_process_empty_notice,
            bottleneck_details=frames.bottleneck_details(),
            comparison=bool(done.applied_comparison_revision_id)
            and applied_view(done, "plan") != TABLE_VIEW_VALUE,
        )
    )
    name = home_summary_file_name(*effective)
    if not is_pristine_content_token(source.content_token):
        name = with_unsaved_tail(name)
    return name, body


# --------------------------------------------------------------------------- 계산 단계
# 이 요청이 단계를 적는 자리(화면 값 묶음 창구만 담는다 — 팝업 재료 · 요약 엑셀의 같은 계산은
# 적지 않음).
_STAGE_SINK: ContextVar[Callable[[int], None] | None] = ContextVar("home_stage_sink", default=None)
_STAGES: dict[str, int] = {}
_STAGES_LOCK: Final = threading.Lock()


def _stage(index: int) -> None:
    """지금 계산이 `index` 단계에 들었다(`HOME_LOADING_STAGES` 차례 — 단계를 적는 요청이 아니면
    아무것도 하지 않는다)."""
    sink = _STAGE_SINK.get()
    if sink is not None:
        sink(index)


def stage_key(request: Request) -> str:
    """같은 탭이 같은 질의로 부른 계산의 열쇠 — 브라우저 탭 표지(`request_context` 의 tab — 신원
    아님) + 질의(이름 차례 무관). 다른 탭 · 다른 사람의 계산은 서로 보이지 않는다."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    tab = held.tab if held is not None and held.tab else ""
    return f"{tab}\n{urlencode(sorted(request.query_params.multi_items()))}"


@contextmanager
def stage_scope(key: str) -> Iterator[None]:
    """그 안의 계산이 넘기는 단계를 `key` 로 적는다 — 들어서면 첫 단계, 끝나면(무엇이 지나가도)
    걷는다."""

    def sink(index: int) -> None:
        with _STAGES_LOCK:
            _STAGES[key] = index

    token = _STAGE_SINK.set(sink)
    sink(0)
    try:
        yield
    finally:
        _STAGE_SINK.reset(token)
        with _STAGES_LOCK:
            _STAGES.pop(key, None)


def stages() -> list[tuple[str, int]]:
    """단계 글과 그 단계에 든 때의 막대 퍼센트 — 지금 `LoadingProgress` 처럼 앞 단계까지의 누적(첫
    단계 0)이다(0 · 5 · 25 · 32 · 95)."""
    from capa_simulation.components.home_rendering import HOME_LOADING_STAGES

    out: list[tuple[str, int]] = []
    completed = 0
    for stage in HOME_LOADING_STAGES:
        out.append((stage.label, completed))
        completed = stage.percent
    return out


def progress_route(request: Request) -> JSONResponse:
    """`GET /api/v1/views/home/progress` — 같은 탭 · 같은 질의의 HOME 계산이 든 단계(없으면 null).
    질의는 화면 값 묶음과 같은 것을 그대로 싣는다(읽기만 — 계산하지 않음)."""
    from capa_simulation.api.app import envelope

    with _STAGES_LOCK:
        index = _STAGES.get(stage_key(request))
    if index is None:
        return envelope({"stage": None})
    label, percent = stages()[index]
    return envelope({"stage": {"index": index, "label": label, "percent": percent}})


# --------------------------------------------------------------------------- 같은 내용 응답 기억
# 화면 값 묶음(767KB JSON — 그림 여덟 · 표)을 요청마다 다시 짓지 않는다(장부 J3). 같은 공식 리비전
# HOME 을 탭 스물이 한꺼번에 부르면 계산 칸은 적중해도 덩이 짓기를 스물이 다투어 마지막 답이 11.7초
# 였다 `[샘플 관측 — perf-mem]`. 지금 앱이 세션끼리 HOME 그림을 나누는 저장소
# (`simulation_cache.shared_home_figure_store` — 편집 없는 리비전만)와 같은 갈래다.
# 값 하나가 합성 표본 약 0.77MB — 32MB 면 마흔 남짓. 수명은 열쇠가 놓친 입력이 있어도 낡은 답이
# 머무는 때를 묶는 띠다(열쇠가 내용을 말하므로 보통은 수명 전에 열쇠가 바뀐다).
MEMORY_BYTES: Final = 32 * 1024 * 1024
MEMORY_SECONDS: Final = 300.0
MEMORY: Final = ResponseMemory(max_bytes=MEMORY_BYTES, seconds=MEMORY_SECONDS)


def store_generation() -> tuple[Any, ...]:
    """공용 프로필 · 스냅샷 · 비교 계획 쓰기 세대 — 저장이 캐시를 비울 때마다 오른다
    (`persistence.cache._bump_write_generation`). 읽기만 한다."""
    from capa_simulation.persistence import cache as store

    with store._GENERATION_LOCK:
        return (store._MODULE_EPOCH, tuple(sorted(store._write_generations.items())))


def memory_key(
    request: Request, source: calc_entry.CalcSource, selected: tuple[int, int]
) -> tuple[Any, ...] | None:
    """같은 내용 HOME 응답의 열쇠 — 기억하지 않을 요청이면 None.

    무거운 계산 창구 앞 문(`heavy_gate.HeavyGate`)을 지난 요청만 기억을 쓴다 — 문을 연(0) 서버 ·
    문을 꽂지 않은 앱은 지금처럼 요청마다 짓는다. 기억하는 것은 편집 없는 저장 리비전(공식 ·
    `revision:<id>`)뿐이다 — 편집본(`draft:<번호>`)은 그 탭만 쓰므로 남에게 줄 일이 없다(지금 앱
    공용 그림 저장소와 같은 규칙). 표 CSV 다시 부름(`table_csv` 가 원본 프레임을 잡는 요청)도
    기억을 건너뛴다.

    열쇠는 응답을 바꾸는 입력 모두다: 질의(보는 조건 · 테마 · 조회기간 — 이름 차례 무관), 연
    리비전 · 내용 토큰 · 기준정보 판 · 응답에 싣는 이름표(시나리오 이름 · 리비전 이름 · 번호), 30초
    확인 칸의 공식버전 · 더 새 리비전 번호(머리 칩 · 배지), 고른 조회기간, 업무 오늘, 공용 프로필
    쓰기 세대(`store_generation`), 등급 둘(실제 · 화면 판정). 공용 프로필 · 스냅샷 세대와 표 CSV
    잡기 칸은 그 모듈의 내부 이름을 읽는다(`persistence.cache` · `table_csv` — 시험이 붙든다)."""
    from capa_simulation.api import table_csv
    from capa_simulation.api.app import business_today
    from capa_simulation.api.heavy_gate import gated
    from capa_simulation.auth import grades, request_context
    from capa_simulation.scenario_state import is_pristine_content_token

    if not gated(request.scope):
        return None
    if source.source.kind == "draft" or not is_pristine_content_token(source.content_token):
        return None
    if table_csv._CAPTURE.get() is not None:
        return None
    real, screen = grades.caller(), request_context.screen_caller()
    return (
        source.database,
        urlencode(sorted(request.query_params.multi_items())),
        source.revision_id,
        source.content_token,
        source.reference_version,
        (source.scenario_name, source.revision_name, source.revision_no),
        source.official,
        source.newer_revision_no,
        tuple(selected),
        business_today().isoformat(),
        store_generation(),
        (real.grade, real.unrestricted, real.ended),
        (screen.grade, screen.unrestricted, screen.ended),
    )


# --------------------------------------------------------------------------- 창구
class _Opened:
    def __init__(
        self,
        source: calc_entry.CalcSource | None,
        selected: tuple[int, int],
        q: HomeQuery,
    ) -> None:
        self.source = source
        self.selected = selected
        self.q = q


def _open(request: Request) -> _Opened | JSONResponse:
    from capa_simulation.api.app import database, refusal

    query = request.query_params
    try:
        q = parse_query(query)
        ref = calc_entry.parse_source(query.get("source"))
        try:
            source = calc_entry.open_source(database(), ref)
        except calc_entry.NoRevision:
            return _Opened(None, calc_entry.default_period(query.get("from"), query.get("to")), q)
        selected = calc_entry.selected_period(source, query.get("from"), query.get("to"))
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    return _Opened(source, selected, q)


def _no_revision_blocks(database: str, opened: _Opened) -> dict[str, Any]:
    """공식버전이 없는 장면 — 계산 멈춤 화면과 같은 꼴, 값 칸은 빈 상태 글(「공식버전 없음」)."""
    from capa_simulation.api.static_capa_view import process_labels as read_labels
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import load_global_process_group

    labels = read_labels(database)
    message = bootstrap_error_message(NoActiveRevision(NO_OFFICIAL_MESSAGE), labels=labels)
    try:
        group_rows = tuple(load_global_process_group(database).assignments)
    except BOOTSTRAP_ERRORS:
        group_rows = ()
    pair = _comparison_pair(database, opened.q.comparison)
    return stopped_blocks(
        None,
        database,
        opened.selected,
        None,
        message=message,
        note=_paged(data_error_note(message, code="HM-01")),
        q=opened.q,
        group_rows=group_rows,
        comparison_ready=bool(pair and pair[0] and pair[1]),
    )


def view_route(request: Request) -> Response:
    """`GET /api/v1/views/home` — HOME 화면 값 묶음(그림 여덟 · 덤벨 · 사이드바 칸 · 카드 ·
    알림). 짓는 동안 계산 단계를 이 탭 · 이 질의 열쇠로 적는다(`progress_route`)."""
    with stage_scope(stage_key(request)):
        return _view(request)


def _view(request: Request) -> Response:
    """화면 값 묶음을 짓는다(단계 적기는 부르는 쪽 몫). 같은 내용이면 기억한 바이트를 준다."""
    from capa_simulation.api.app import _meta, database, envelope

    opened = _open(request)
    if isinstance(opened, JSONResponse):
        return opened
    if opened.source is None:
        data = {
            "blocks": _no_revision_blocks(database(), opened),
            "meta": {**_meta(request, opened.selected, None), "theme": opened.q.mode},
            "resolved": {"include": None, "seen": None, "preset": None, "comparison": []},
        }
        return envelope(data)
    source = opened.source
    key = memory_key(request, source, opened.selected)
    if key is None:
        built = _built(request, opened, source)
        return built.response if isinstance(built, Unkept) else built
    return MEMORY.serve(key, lambda: _built(request, opened, source))


def _built(
    request: Request, opened: _Opened, source: calc_entry.CalcSource
) -> JSONResponse | Unkept:
    """계산해 화면 값 묶음 봉투를 짓는다. 계산이 멈춘 장면은 기억하지 않는다(`Unkept` — 지금 화면도
    다음 회차에 다시 계산한다)."""
    from capa_simulation.api.app import _meta, _versions, envelope, refusal
    from capa_simulation.api.figures import FigureError
    from capa_simulation.api.shortening_view import ViewRequestError, request_today

    try:
        today = request_today(request.query_params)
    except ViewRequestError as error:
        return refusal(error.status, error.code, error.message)
    done = compute(source, opened.selected, opened.q)
    try:
        made = blocks(source, done, today=today)
    except FigureError as error:
        return refusal(500, "figure_refused", f"그림을 브라우저 꼴로 싣지 못했습니다 — {error}")
    meta = {
        **_meta(request, opened.selected, source),
        "theme": opened.q.mode,
        "applied": (
            None
            if "effective_start" not in done.values
            else [done.effective_start, done.effective_end]
        ),
    }
    response = envelope(
        {"blocks": made, "meta": meta, "resolved": _resolved(done)}, versions=_versions(source)
    )
    return response if done.error is None else Unkept(response)


def process_filter_route(request: Request) -> JSONResponse:
    """`GET /api/v1/views/home/process-filter` — 공정 필터 팝업 재료(여는 회차에만 부른다)."""
    from capa_simulation.api.app import _meta, _versions, envelope, refusal

    opened = _open(request)
    if isinstance(opened, JSONResponse):
        return opened
    if opened.source is None:
        return refusal(409, "no_official", "공식버전이 없어 공정 목록이 없습니다.")
    done = compute(opened.source, opened.selected, opened.q)
    if done.error is not None:
        return refusal(409, "stopped", done.error)
    return envelope(
        {
            "blocks": {f"{VIEW}/process_filter": process_filter(opened.source, done)},
            "meta": _meta(request, opened.selected, opened.source),
            "resolved": _resolved(done),
        },
        versions=_versions(opened.source),
    )


def key_process_route(request: Request) -> JSONResponse:
    """`GET /api/v1/views/home/key-process-presets` — 「주요공정 히트맵」 팝업 재료(열 때마다).

    지금 팝업은 열 때 공용 프리셋을 다시 읽는다(`dialog_host` 「쓰는 쪽이 지키는 것」 1 — 칸을 그린
    회차의 목록을 실으면 남이 이름을 바꾼 프리셋이 옛 이름으로 남는다). 화면 값 묶음의 프리셋 덩이는
    그 묶음을 받은 때의 것이라 팝업은 이 창구로 다시 받는다 — 칸 글(「주요공정 히트맵」 값)은 다음
    화면 값 묶음에 바뀐다(지금 「다음 앱 전체 회차」)."""
    from capa_simulation.api.app import _meta, _versions, envelope, refusal

    opened = _open(request)
    if isinstance(opened, JSONResponse):
        return opened
    if opened.source is None:
        return refusal(409, "no_official", "공식버전이 없어 프리셋 목록이 없습니다.")
    done = compute(opened.source, opened.selected, opened.q)
    if done.error is not None:
        return refusal(409, "stopped", done.error)
    return envelope(
        {
            "blocks": {f"{VIEW}/key_process.presets": key_process_presets(done)},
            "meta": _meta(request, opened.selected, opened.source),
        },
        versions=_versions(opened.source),
    )


def summary_route(request: Request) -> Response:
    """`GET /api/v1/views/home/summary.xlsx` — HOME 요약 엑셀(지금 보는 조건 그대로, 밝은 테마)."""
    from capa_simulation.api.app import refusal
    from capa_simulation.api.figures import build_in_mode

    opened = _open(request)
    if isinstance(opened, JSONResponse):
        return opened
    if opened.source is None:
        return refusal(409, "no_official", "공식버전이 없어 요약 엑셀이 없습니다.")
    source = opened.source
    done = compute(source, opened.selected, opened.q)
    if done.error is not None:
        return refusal(409, "stopped", done.error)
    name, body = build_in_mode("light", lambda: summary_workbook(source, done))
    from urllib.parse import quote

    return Response(
        body,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


def _chip_routes() -> tuple[Route, ...]:
    from capa_simulation.api import home_chips

    return home_chips.ROUTES


ROUTES: Final[tuple[Route, ...]] = (
    *_chip_routes(),
    Route(VIEW_PATH, view_route, methods=["GET"]),
    Route(f"{VIEW_PATH}/progress", progress_route, methods=["GET"]),
    Route(f"{VIEW_PATH}/process-filter", process_filter_route, methods=["GET"]),
    Route(f"{VIEW_PATH}/key-process-presets", key_process_route, methods=["GET"]),
    Route(f"{VIEW_PATH}/summary.xlsx", summary_route, methods=["GET"]),
)
