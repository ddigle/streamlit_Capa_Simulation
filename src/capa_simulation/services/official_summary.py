# Purpose: 입장 화면 Summary 가 그리는 공식버전 요약(모든 달의 생산계획·B/N·월별 시트)을 계산한다.

"""공식버전 요약 — 입장 화면 `Summary` 가 그리는 값.

HOME 은 고른 시나리오·조회기간·토글로 **상세**를 보여 준다. 입장 화면의 `Summary` 는 그와 따로
**사용자가 지정해 둔 최신 공식버전** 하나를 여섯 달 창으로 요약한다(2026-10-02 사용자 결정).

- **기간**(2026-11-02 사용자 요청(검수표) home-02): 값은 공식버전이 데이터를 가진 **모든 달**을 한
  번에 낸다 — HOME 기본 조회기간(`settings.MONTH_SELECTION_START`~`END`)에 계산 원천 범위를 과거
  구간만큼 넓혀 맞댄 범위(`past_data.display_month_range` — HOME 과 같은 함수라 공식 시나리오·기본
  조회기간의 HOME 과 계산 캐시 키가 같다), 처음부터 끝까지 빠짐없는 달이다(`summary_months`). 화면은
  그중 **여섯 달 창**만 그리고 기본 창은 **지난달부터**다(`default_window_start` — 오늘이 11월이면
  10월~3월. 데이터 밖이면 가장 가까운 여섯 달). 창을 한 달씩 옮기는 것은 브라우저가 한다(입장 화면
  `intro.js` 의 `<intro-window>` — rerun 없음). 연간 Total 은 넣지 않는다.
- **과거 구간**: 계산 원천에 없는 달은 HOME 처럼 과거 구간 입력값(`GlobalPastData`)으로 채운다 —
  Density·Wafer 는 월별 실적, B/N 은 과거 공정별 확보율(대수가 없어 부족 대수는 비운다). 제품 비중은
  Wafer 기준이라 과거 달은 비운다(과거 입력에 제품별 Wafer 가 없다 — HOME `Wafer` 단위 도넛과 같다).
  계산이 있는 달은 계산이 이긴다(`merge_summary_past`).
- **생산계획**: HOME `Density (억Gb)` 행과 같은 값(`부하량`)이다.
- **B/N 확보율**: 리비전 프리셋의 `B/N 집계 공정`(필터)만 놓고 달마다 확보율이 가장 낮은 공정 —
  HOME 의 B/N 과 같은 순위 함수다. 부족 대수는 그 공정이 **그 달 실효 경고 기준**까지 모자란 정수
  대수다 — 막대 색(판정)과 같은 기준이고, Static Capa 「경고기준 필요대수」와 같은 식·같은 올림
  (`securement_rate.warning_need_units`)이다.
- **월별 시트**: 그 달의 Density · Wafer 계획 · 제품별 비중(Wafer 기준). 색 칸 배정은 HOME 과 같은
  함수로 요약의 모든 달에서 정한다 — HOME 기본 조회기간과 같은 범위라 색도 HOME 과 같고 창을 옮겨도
  제품 색이 바뀌지 않는다(범례는 창 안에 조각이 있는 제품만 — `intro.js`).

HOME 토글의 **기본값**과 같은 화면이다 — EDP 제외, 과거 구간 포함, 선행·확보율 보정 없음.

Summary 머리 줄의 토글 셋(선행 B/O·선행 입고·GAP)이 켜졌을 때의 값도 여기서 함께 낸다.
토글은 브라우저 안에서만 바뀌므로 세 갈래를 미리 다 계산해 보낸다. **HOME 의 같은 토글과 같은
함수**를 쓴다.

- **선행 B/O**(`build_advance_summary`): `build_advance_load_ratio` 로 변동률을 내
  `apply_advance_to_*` 로 Density·Wafer·확보율에 건다. 변동률은 화면이 쓰는 계획(EDP 제외) 기준이고
  확보율에는 라인 그룹 FRONT 공정에만 곱해 B/N 공정이 바뀔 수 있다. B/N 확보율은 HOME 막대 글과 같은
  월 LOB 확보율(`dashboard.lob_bottleneck_rates` — 그 달 B/N Capa ÷ 선행 반영 계획)이다. 부족 대수는
  HOME 과 달리 선행 반영 소요대수(`apply_advance_to_required` — 모든 공정의 소요 ÷ 변동률)로 다시
  센다 — 막대 판정과 「부족 n대」 가 맞다.
- **GAP**(`build_comparison_summary`): 비교 시나리오 계획과의 차이 = 선행 **전** 값 − 비교 값.
  HOME 이 선행을 켜도 GAP 을 원 데이터끼리 재는 것과 같다(`home_lob_figures`).
- 증감 글자는 HOME 과 같은 형식·숨김 규칙(`services/plan_gap.py`)이다.

이 모듈은 프레임만 받는 순수 계산이다. 공식버전을 찾고 캐시된 HOME 계산을 부르는 일은
`components/intro_summary.py` 가 한다.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass

import pandas as pd

from capa_simulation.services.advance_load import (
    apply_advance_to_density,
    apply_advance_to_required,
    apply_advance_to_securement,
    apply_advance_to_wafer,
    build_advance_load_ratio,
    prepare_advance_load,
)
from capa_simulation.services.dashboard import (
    build_monthly_bottleneck_ranking,
    build_monthly_bottlenecks_from_ranking,
    lob_bottleneck_rates,
)
from capa_simulation.services.display_order import DisplayOrderInput
from capa_simulation.services.frame_contracts import require_columns
from capa_simulation.services.month_columns import month_label
from capa_simulation.services.past_data import merge_past_frame, merge_past_months
from capa_simulation.services.plan_gap import (
    DENSITY_GAP_FORMAT,
    GAP_EPSILON,
    WAFER_GAP_FORMAT,
    WAFER_GAP_SCALE,
    format_gap,
)
from capa_simulation.services.product_share import (
    OTHER_PRODUCT_LABEL,
    PRODUCT_SHARE_BASIS_WAFER,
    assign_product_slots,
    build_product_share_cells,
)
from capa_simulation.services.securement_rate import warning_need_units
from capa_simulation.services.securement_threshold import SecurementThresholds

# 화면이 한 번에 그리는 달(창) 수. 값은 모든 달을 보내고 창은 브라우저가 고른다.
SUMMARY_MONTH_COUNT = 6


def shift_month(month: int, offset: int) -> int:
    """`YYYYMM` 에서 `offset` 달 뒤(음수면 앞)의 `YYYYMM`."""
    index = (month // 100) * 12 + (month % 100 - 1) + offset
    return (index // 12) * 100 + index % 12 + 1


def summary_months(start: int, end: int) -> list[int]:
    """요약이 가진 달 — `start` 부터 `end` 까지 빠짐없이. 값이 없는 달(과거 구간과 계산 원천 사이의
    빈 달 등)도 칸으로 둔다 — 건너뛰면 선이 떨어진 두 달을 이웃처럼 잇는다. `start > end` 면 빈
    목록."""
    months: list[int] = []
    month = start
    while month <= end:
        months.append(month)
        month = shift_month(month, 1)
    return months


def default_window_start(
    months: Sequence[int], today_month: int, size: int = SUMMARY_MONTH_COUNT
) -> int:
    """기본 창의 첫 달 차례 — **지난달**부터 `size` 달(2026-11-02 사용자 요청(검수표) home-02:
    오늘이 11월이면 10월~3월).

    지난달이 데이터 밖이면 가장 가까운 창이다 — 첫 달보다 앞이면 처음부터, 끝에서 `size` 달이 안
    남으면 마지막 `size` 달. 달이 `size` 보다 적으면 0 이다(있는 달을 다 그린다). `months` 는
    오름차순 `YYYYMM` 이고 `today_month` 는 오늘의 `YYYYMM` 이다.
    """
    month_list = list(months)
    last_start = max(0, len(month_list) - max(1, size))
    target = shift_month(today_month, -1)
    index = next((i for i, month in enumerate(month_list) if month >= target), len(month_list))
    return min(index, last_start)


@dataclass(frozen=True)
class SummaryFrames:
    """요약이 쓰는 월별 계획·확보율 — 계산 원천에 없는 달을 과거 구간으로 채운 것.

    `past` 는 과거 구간 입력으로 채운 달이다(계산이 있는 달은 계산이 이겨 들지 않는다).
    """

    density: pd.DataFrame
    wafer: pd.DataFrame
    securement: pd.DataFrame
    past: frozenset[int]


def merge_summary_past(
    *,
    monthly_density: pd.DataFrame,
    monthly_wafer: pd.DataFrame,
    securement_rate: pd.DataFrame,
    past_monthly: pd.DataFrame,
    past_securement: pd.DataFrame,
    start_month: int,
    end_month: int,
) -> SummaryFrames:
    """HOME 과 같은 규칙으로 과거 구간을 잇는다(`app_pages/home.py` 의 과거 병합 — 같은 함수).

    Density·Wafer 는 월별 실적(`Density`·`Wafer Total`), 확보율은 과거 공정별 확보율이다. 과거
    확보율 행에는 대수 칸이 없어 결측으로 자리만 만든다 — B/N 부족 대수가 빈다. 제품별 수량은 잇지
    않는다 — 요약의 제품 비중은 Wafer 기준이고 과거 입력에는 제품별 Wafer 가
    없어(`past_product_volume`) 이어도 그 달 도넛은 빈다.
    """
    calculated = {
        int(value)
        for value in pd.to_numeric(monthly_density["생산계획년월"], errors="coerce").dropna()
    }
    density = merge_past_months(
        monthly_density,
        past_monthly,
        value_columns={"Density": "부하량"},
        start_month=start_month,
        end_month=end_month,
    )
    wafer = merge_past_months(
        monthly_wafer,
        past_monthly,
        value_columns={"Wafer Total": "Wafer 부하량"},
        start_month=start_month,
        end_month=end_month,
    )
    securement = merge_past_frame(
        securement_rate, past_securement, start_month=start_month, end_month=end_month
    )
    for equipment_column in ("가용대수", "소요대수"):
        if equipment_column not in securement.columns:
            securement[equipment_column] = pd.NA
    filled = {
        int(value)
        for frame in (density, securement)
        for value in pd.to_numeric(frame["생산계획년월"], errors="coerce").dropna()
    }
    return SummaryFrames(
        density=density,
        wafer=wafer,
        securement=securement,
        past=frozenset(month for month in filled - calculated if start_month <= month <= end_month),
    )


@dataclass(frozen=True)
class BottleneckMonth:
    """한 달의 B/N. 대수가 없으면 `required`·`available`·`short_units` 가 None 이다.

    `short_units` 는 그 달 실효 경고 기준까지 모자라는 정수 대수다(`short_units` 함수).
    """

    process: str
    rate: float
    required: float | None
    available: float | None
    short_units: int | None


@dataclass(frozen=True)
class OfficialSummary:
    """요약 한 벌. 모든 튜플은 `months` 와 같은 차례·같은 길이다(값이 없는 달은 None)."""

    months: tuple[int, ...]
    density: tuple[float | None, ...]
    wafer: tuple[float | None, ...]
    bottlenecks: tuple[BottleneckMonth | None, ...]
    # 범례 차례. `product_slots[i]` 는 그 제품의 색 칸 번호이고 `기타` 는 None 이다.
    products: tuple[str, ...]
    product_slots: tuple[int | None, ...]
    # 달마다 (제품 차례, 비중) — 도넛 조각 차례 그대로.
    mix: tuple[tuple[tuple[int, float], ...], ...]
    # 과거 구간 입력으로 채운 달인가(`merge_summary_past`). 화면은 그 달 도넛 자리에 「과거 구간」
    # 을 적는다.
    past: tuple[bool, ...] = ()

    @property
    def labels(self) -> tuple[str, ...]:
        return tuple(month_label(month) for month in self.months)


def _finite(value: object) -> float | None:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _monthly_values(frame: pd.DataFrame, column: str, months: Sequence[int]) -> list[float | None]:
    require_columns(frame, ["생산계획년월", column], column)
    values = pd.to_numeric(frame[column], errors="coerce")
    by_month = values.groupby(pd.to_numeric(frame["생산계획년월"], errors="coerce")).sum(
        min_count=1
    )
    return [_finite(by_month.get(month)) for month in months]


def short_units(required: float | None, available: float | None, warning: float) -> int | None:
    """경고 기준(`warning`, 비율)까지 모자라는 정수 대수. 대수가 없으면 None 이다.

    Static Capa 「경고기준 필요대수」 한 칸과 같은 식이다 — `소요 × 경고기준 − 가용` 을 9자리에서
    반올림한 뒤 올린다(0.2대 모자라도 한 대를 더 들여야 하고, 부동소수 꼬리는 한 대를 만들지
    않는다).
    """
    if required is None or available is None:
        return None
    return warning_need_units(required, available, warning)


def _bottlenecks(
    securement_rate: pd.DataFrame,
    included_processes: Sequence[str],
    months: Sequence[int],
    thresholds: SecurementThresholds,
) -> list[BottleneckMonth | None]:
    ranking = build_monthly_bottleneck_ranking(securement_rate, list(included_processes))
    # 고르는 것은 순위 확보율, 적는 것은 월 LOB 확보율(선행을 켠 프레임만 다르다 — HOME 막대 글과
    # 같다).
    top = lob_bottleneck_rates(build_monthly_bottlenecks_from_ranking(ranking))
    rows = {int(row["생산계획년월"]): row for _, row in top.iterrows()}
    result: list[BottleneckMonth | None] = []
    for month in months:
        row = rows.get(month)
        rate = None if row is None else _finite(row["확보율"])
        if row is None or rate is None:
            result.append(None)
            continue
        required = _finite(row.get("소요대수"))
        available = _finite(row.get("가용대수"))
        result.append(
            BottleneckMonth(
                process=str(row["공정"]),
                rate=rate,
                required=required,
                available=available,
                short_units=short_units(required, available, thresholds.warning_for(month)),
            )
        )
    return result


def build_official_summary(
    *,
    months: Sequence[int],
    monthly_density: pd.DataFrame,
    monthly_wafer: pd.DataFrame,
    securement_rate: pd.DataFrame,
    product_volume: pd.DataFrame,
    slot_volume: pd.DataFrame,
    display_order: DisplayOrderInput,
    included_processes: Sequence[str],
    thresholds: SecurementThresholds,
    past_months: Collection[int] = (),
) -> OfficialSummary:
    """캐시된 HOME 계산 결과로 요약 한 벌을 만든다.

    `product_volume` 은 그리는 수량(EDP 제외), `slot_volume` 은 색 칸을 정하는 수량(EDP 포함)이다 —
    HOME 과 같은 짝이라 EDP 가 빠져도 남은 제품의 색이 바뀌지 않는다. `thresholds` 는 공용 판정
    기준이고 B/N 부족 대수를 그 달 실효 경고 기준까지 센다. `past_months` 는 과거 구간으로 채운
    달이다(`merge_summary_past` 의 `past`).
    """
    month_list = list(months)
    labels = [month_label(month) for month in month_list]
    slots = assign_product_slots(slot_volume, display_order)
    cells = build_product_share_cells(
        product_volume, PRODUCT_SHARE_BASIS_WAFER, slots, month_labels=labels
    )
    products = list(slots.order)
    product_slots: list[int | None] = [slots.slot[name] for name in products]
    has_other = any(
        piece.product == OTHER_PRODUCT_LABEL for cell in cells.values() for piece in cell.slices
    )
    if has_other:
        products.append(OTHER_PRODUCT_LABEL)
        product_slots.append(None)
    index = {name: position for position, name in enumerate(products)}
    mix = tuple(
        tuple(
            (index[piece.product], float(piece.share))
            for piece in (cells[label].slices if label in cells else ())
            if piece.product in index
        )
        for label in labels
    )
    return OfficialSummary(
        months=tuple(month_list),
        density=tuple(_monthly_values(monthly_density, "부하량", month_list)),
        wafer=tuple(_monthly_values(monthly_wafer, "Wafer 부하량", month_list)),
        bottlenecks=tuple(
            _bottlenecks(securement_rate, included_processes, month_list, thresholds)
        ),
        products=tuple(products),
        product_slots=tuple(product_slots),
        mix=mix,
        past=tuple(month in past_months for month in month_list),
    )


@dataclass(frozen=True)
class AdvanceSummary:
    """선행 B/O 를 켠 요약. 튜플은 모두 요약의 `months` 와 같은 차례·같은 길이다.

    `bottlenecks` 의 소요대수 · 부족 대수는 선행 반영 소요대수로 다시 센 값이다(가용대수는 그대로 —
    HOME 은 대수를 바꾸지 않는다). `density_delta`·`wafer_delta`·`rate_delta` 는 HOME 이 값 위·막대
    안에 적는 증감 글자 그대로다(적을 것이 없는 달은 빈 글자 — B/N 증감은 선행 전 B/N 과의 차이).
    `applied` 는 선행 B/O 가 실제로 걸린 달, `unapplied` 는 입력은 있지만 반영하면 계획이 0 이하가
    되어 걸지 못한 달이다(HOME 화면 경고와 같은 규칙).
    """

    density: tuple[float | None, ...]
    wafer: tuple[float | None, ...]
    bottlenecks: tuple[BottleneckMonth | None, ...]
    density_delta: tuple[str, ...]
    wafer_delta: tuple[str, ...]
    rate_delta: tuple[str, ...]
    applied: tuple[int, ...]
    unapplied: tuple[int, ...]


def _rate_delta(rate: float | None, base: float | None) -> str:
    """HOME B/N 막대 안 증감(`home_lob_figures._bottleneck_rate_labels`)과 같은 글자."""
    if rate is None or base is None:
        return ""
    difference = rate - base
    if math.isnan(difference) or abs(difference) < GAP_EPSILON:
        return ""
    return f"{difference * 100:+.0f}%"


def build_advance_summary(
    *,
    months: Sequence[int],
    monthly_density: pd.DataFrame,
    monthly_wafer: pd.DataFrame,
    securement_rate: pd.DataFrame,
    included_processes: Sequence[str],
    advance_rows: pd.DataFrame,
    advance_processes: Collection[str],
    thresholds: SecurementThresholds,
) -> AdvanceSummary:
    """HOME 「선행 B/O」 토글과 같은 계산으로 요약의 Density·Wafer·B/N 을 다시 낸다.

    `monthly_density`·`monthly_wafer`·`securement_rate` 는 요약이 그리는 계획(EDP 제외)과 확보율
    이다 — `build_official_summary` 에 넘긴 것과 같은 프레임. 증감 글자는 같은 프레임으로 낸 원래
    값(요약과 같은 함수)과의 차이라, 요약 한 벌을 다시 만들지 않는다. `advance_processes` 는
    변동률을 거는 FRONT 공정(`advance_target_processes`)이다. `thresholds` 도 요약과 같은 공용 판정
    기준이고, 부족 대수는 선행 반영 소요대수로 그 달 실효 경고 기준까지 센다 — 막대 판정(월 LOB
    확보율 = 가용 ÷ 선행 반영 소요)과 같은 소요다.
    """
    month_list = list(months)
    base_density = _monthly_values(monthly_density, "부하량", month_list)
    base_wafer = _monthly_values(monthly_wafer, "Wafer 부하량", month_list)
    base_bottlenecks = _bottlenecks(securement_rate, included_processes, month_list, thresholds)
    ratio = build_advance_load_ratio(monthly_density, advance_rows)
    density = apply_advance_to_density(monthly_density, ratio)
    wafer = apply_advance_to_wafer(monthly_wafer, ratio)
    securement = apply_advance_to_required(
        apply_advance_to_securement(securement_rate, ratio, processes=advance_processes), ratio
    )
    density_values = _monthly_values(density, "부하량", month_list)
    wafer_values = _monthly_values(wafer, "Wafer 부하량", month_list)
    bottlenecks = _bottlenecks(securement, included_processes, month_list, thresholds)
    entered = prepare_advance_load(advance_rows)
    inputs = {
        int(month)
        for month, amount in zip(entered["생산계획년월"], entered["선행 물량"], strict=True)
        if float(amount) != 0.0
    }
    applied_months = {
        int(month)
        for month, amount in zip(ratio["생산계획년월"], ratio["선행 물량"], strict=True)
        if float(amount) != 0.0
    }
    return AdvanceSummary(
        density=tuple(density_values),
        wafer=tuple(wafer_values),
        bottlenecks=tuple(bottlenecks),
        density_delta=tuple(
            format_gap(_difference(new, old), DENSITY_GAP_FORMAT)
            for new, old in zip(density_values, base_density, strict=True)
        ),
        wafer_delta=tuple(
            format_gap(_difference(new, old), WAFER_GAP_FORMAT, scale=WAFER_GAP_SCALE)
            for new, old in zip(wafer_values, base_wafer, strict=True)
        ),
        rate_delta=tuple(
            _rate_delta(
                None if new is None else new.rate,
                None if old is None else old.rate,
            )
            for new, old in zip(bottlenecks, base_bottlenecks, strict=True)
        ),
        applied=tuple(month for month in month_list if month in applied_months),
        unapplied=tuple(
            month for month in month_list if month in inputs and month not in applied_months
        ),
    )


@dataclass(frozen=True)
class ComparisonSummary:
    """GAP — 비교 시나리오 계획과의 차이. 튜플은 요약의 `months` 와 같은 차례·같은 길이다.

    `density`·`wafer` 는 비교 시나리오 쪽 값(없는 달은 None), `*_gap` 은 HOME 이 값 아래에 적는
    GAP 글자 그대로다(요약 값 − 비교 값, 적을 것이 없는 달은 빈 글자).
    """

    density: tuple[float | None, ...]
    wafer: tuple[float | None, ...]
    density_gap: tuple[str, ...]
    wafer_gap: tuple[str, ...]

    @property
    def covered(self) -> bool:
        """비교 시나리오가 이 기간의 달을 하나라도 가졌는가."""
        return any(value is not None for value in self.density) or any(
            value is not None for value in self.wafer
        )


def _difference(new: float | None, old: float | None) -> float | None:
    return None if new is None or old is None else new - old


def build_comparison_summary(
    *,
    months: Sequence[int],
    monthly_density: pd.DataFrame,
    monthly_wafer: pd.DataFrame,
    comparison_density: pd.DataFrame,
    comparison_wafer: pd.DataFrame,
) -> ComparisonSummary:
    """요약(선행 전)과 비교 시나리오의 같은 달 계획 차이.

    `monthly_density`·`monthly_wafer` 는 요약이 그리는 계획(EDP 제외, 선행 전)이고
    `comparison_density`·`comparison_wafer` 는 비교 시나리오의 계획을 공식버전의 기준정보로 환산한
    월별 표다(`simulation_cache.get_home_comparison_plan` — HOME GAP 과 같은 함수).
    """
    month_list = list(months)
    own_density = _monthly_values(monthly_density, "부하량", month_list)
    own_wafer = _monthly_values(monthly_wafer, "Wafer 부하량", month_list)
    density = _monthly_values(comparison_density, "부하량", month_list)
    wafer = _monthly_values(comparison_wafer, "Wafer 부하량", month_list)
    return ComparisonSummary(
        density=tuple(density),
        wafer=tuple(wafer),
        density_gap=tuple(
            format_gap(_difference(own, other), DENSITY_GAP_FORMAT)
            for own, other in zip(own_density, density, strict=True)
        ),
        wafer_gap=tuple(
            format_gap(_difference(own, other), WAFER_GAP_FORMAT, scale=WAFER_GAP_SCALE)
            for own, other in zip(own_wafer, wafer, strict=True)
        ),
    )
