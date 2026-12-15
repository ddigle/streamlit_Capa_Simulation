# Purpose: HOME의 생산계획·Wafer 부하량·Bottleneck 순위·Capa 대시보드 데이터를 집계한다.

from collections.abc import Collection, Sequence

import pandas as pd

from capa_simulation.services.advance_load import ADVANCE_CAPACITY_FACTOR_COLUMN
from capa_simulation.services.display_order_scopes import (
    PAGE_PLAN,
    TAB_PKG_PLAN,
)
from capa_simulation.services.frame_contracts import require_columns
from capa_simulation.services.load_calculator import (
    calculate_density_load,
    exclude_dummy_series,
)
from capa_simulation.services.month_columns import month_label, year_total_label
from capa_simulation.services.product_parts import (
    PART_COLUMN,
    apply_part_display_order,
    split_product_parts,
)

# 제품 → 부품(`CUSTOM`) → Stack. 부품은 칸으로 그리지 않는다 — 그림이 제품 칸 글에 녹여
# 「제품 (부품)」 이름표 하나로 쓰고(`product_parts.part_merged_columns`), 부품이 하나뿐인 제품은
# 접힌 값(빈 글자)이라 지금처럼 제품 이름만이다.
PRODUCTION_DETAIL_DIMENSIONS = ["제품정보", PART_COLUMN, "Stack"]

# `상세 계획` 을 켜면 거래선을 가장 아래 분류로 더한다. `Customer` 는 `RQ_PKG_PLAN` 의 1급
# 컬럼이라 조인이 아니라 묶는 키 하나가 늘어나는 것뿐이다.
PRODUCTION_DETAIL_CUSTOMER_DIMENSIONS = [*PRODUCTION_DETAIL_DIMENSIONS, "Customer"]

# 화면 머리글. 원본 컬럼명을 그대로 쓰면 `제품정보` 가 칸을 넘는다. 계약 컬럼명은 그대로
# 두고 표시 글자만 여기서 정한다. 부품 칸은 그리지 않아 머리글 · 폭이 없다.
DETAIL_DIMENSION_HEADERS = {"제품정보": "제품", "Stack": "Stack", "Customer": "거래선"}

# 라벨 칸 안에서 분류 컬럼이 나눠 갖는 폭. 제품명이 길고 Stack 은 짧다. 거래선은 끝 글자로 갈리는
# 이름이라 한 칸에 온전히 들어야 한다(라벨 칸 260px 의 약 102px).
DETAIL_DIMENSION_WIDTHS = {"제품정보": 1.4, "Stack": 0.6, "Customer": 1.3}


def build_production_dashboard(
    plan: pd.DataFrame,
    density_data: pd.DataFrame,
    display_order: pd.DataFrame | None = None,
    *,
    detail_dimensions: list[str] | None = None,
    multi_part: Collection[str] = (),
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build mass-production Density totals and PKG Plan detail by the given dimensions.

    분류에 `CUSTOM` 이 있으면 세부수량은 (제품, 부품, …)으로 묶는다 — `multi_part`(부품이 둘
    이상인 제품정보, `product_parts.multi_part_products` 로 리비전 계획 전체에서 낸 것)에 없는
    제품은 부품을 접은 값(빈 글자)이라 묶음 · 행이 부품을 싣기 전과 같다. 기본(빈 판정)은 모두
    접는다. Density 는 접지 않은 계획 그대로다.
    """
    dimensions = list(detail_dimensions or PRODUCTION_DETAIL_DIMENSIONS)
    density = calculate_density_load(plan, density_data)
    production_class = density["양산구분"].astype("string").str.strip()
    density = density.loc[production_class.eq("양산")].copy()
    if density.empty:
        return (
            pd.DataFrame(columns=["생산계획년월", "부하량", "년월"]),
            pd.DataFrame(columns=dimensions),
        )
    monthly = (
        density.groupby("생산계획년월", as_index=False, dropna=False)[["물량"]]
        .sum()
        .rename(columns={"물량": "부하량"})
        .sort_values("생산계획년월")
        .reset_index(drop=True)
    )
    monthly["년월"] = monthly["생산계획년월"].map(_month_label)

    production_plan = (
        split_product_parts(plan, multi_part) if PART_COLUMN in dimensions else plan.copy()
    )
    production_plan["양산구분"] = production_plan["양산구분"].astype("string").str.strip()
    for column in dimensions:
        production_plan[column] = production_plan[column].astype("string").str.strip()
    production_plan["생산계획년월"] = pd.to_numeric(
        production_plan["생산계획년월"], errors="coerce"
    ).astype("Int64")
    production_plan["생산수량"] = pd.to_numeric(
        production_plan["생산수량"], errors="coerce"
    ).fillna(0.0)
    production_plan = production_plan.loc[production_plan["양산구분"].eq("양산")]
    grouped_detail = production_plan.groupby(
        ["생산계획년월", *dimensions],
        as_index=False,
        dropna=False,
    )["생산수량"].sum()
    detail = grouped_detail.pivot(
        index=dimensions,
        columns="생산계획년월",
        values="생산수량",
    ).reset_index()
    detail.columns.name = None
    raw_month_columns = [column for column in detail.columns if column not in dimensions]
    detail = detail.rename(columns={month: _month_label(int(month)) for month in raw_month_columns})
    month_columns = [_month_label(int(month)) for month in sorted(raw_month_columns)]
    detail = detail[[*dimensions, *month_columns]]
    detail = apply_part_display_order(detail, display_order, PAGE_PLAN, TAB_PKG_PLAN)
    return monthly, detail


def build_year_totals(
    monthly_density: pd.DataFrame,
    monthly_wafer: pd.DataFrame,
    total_labels: Sequence[str],
) -> dict[str, dict[str, float]]:
    """연간 Total 칸에 적을 합계. 라벨 → 컬럼 → 값.

    Wafer Capa 는 넣지 않는다. 월별 Capa 의 단순 합은 연간 Capa 가 아니다.
    """
    if not total_labels:
        return {}
    density = monthly_density[["생산계획년월", "부하량"]].copy()
    density["생산계획년월"] = pd.to_numeric(density["생산계획년월"], errors="coerce").astype(
        "Int64"
    )
    wafer = monthly_wafer[["생산계획년월", "Wafer 부하량"]].copy()
    wafer["생산계획년월"] = pd.to_numeric(wafer["생산계획년월"], errors="coerce").astype("Int64")
    merged = density.merge(wafer, on="생산계획년월", how="left")
    merged["연도"] = merged["생산계획년월"] // 100
    totals: dict[str, dict[str, float]] = {}
    for year, group in merged.dropna(subset=["연도"]).groupby("연도", dropna=True):
        label = year_total_label(int(str(year)))
        if label not in total_labels:
            continue
        totals[label] = {
            "부하량": float(pd.to_numeric(group["부하량"], errors="coerce").sum()),
            "Wafer 부하량": float(pd.to_numeric(group["Wafer 부하량"], errors="coerce").sum()),
        }
    return totals


def add_detail_year_totals(
    detail: pd.DataFrame,
    dimensions: list[str],
    total_labels: Sequence[str],
) -> pd.DataFrame:
    """계획 세부수량에 연간 Total 열을 더한다. 그 해 월 컬럼의 행별 합이다."""
    if not total_labels:
        return detail
    result = detail.copy()
    for label in total_labels:
        year_prefix = f"{label[:2]}."
        month_columns = [
            column
            for column in detail.columns
            if column not in dimensions and str(column).startswith(year_prefix)
        ]
        if not month_columns:
            continue
        numeric = result[month_columns].apply(pd.to_numeric, errors="coerce")
        result[label] = numeric.sum(axis=1, skipna=True)
    return result


def align_detail_with_comparison(
    current: pd.DataFrame,
    comparison: pd.DataFrame,
    dimensions: list[str],
    display_order: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """두 세부수량 표를 같은 행 집합·같은 차례로 맞춘다.

    비교 시나리오에만 있는 분류 조합도 행으로 남긴다 — 빠진 제품을 화면에서 보이게 하는
    것이 비교의 목적이다. 그 행의 현재 수량은 결측이고 비교값만 있다.

    행이 늘었으므로 표시순서를 다시 건다. 새 행이 맨 뒤에 붙으면 같은 제품의 행이 표
    위아래로 흩어진다. 부품을 가르는 제품의 비교에만 있는 줄(짝을 못 찾은 「제품 (-)」)도 그
    제품의 부품 곁에 선다(`apply_part_display_order`).
    """
    missing = [column for column in dimensions if column not in current.columns]
    if missing:
        raise ValueError(f"세부수량 분류 컬럼이 없습니다: {', '.join(missing)}")
    if any(column not in comparison.columns for column in dimensions):
        return current.copy(), current.iloc[0:0].copy()
    keys = pd.concat(
        [current[dimensions], comparison[dimensions]], ignore_index=True
    ).drop_duplicates()
    keys = apply_part_display_order(keys, display_order, PAGE_PLAN, TAB_PKG_PLAN).reset_index(
        drop=True
    )
    aligned_current = keys.merge(current, on=dimensions, how="left", validate="one_to_one")
    aligned_comparison = keys.merge(comparison, on=dimensions, how="left", validate="one_to_one")
    return aligned_current, aligned_comparison


def home_aggregation_wafer_load(wafer_load: pd.DataFrame) -> pd.DataFrame:
    """HOME `Wafer 계획` 이 묶는 상세 Wafer 부하량 — Dummy 계열을 뺀 원천 집계 기준.

    HOME 의 Wafer 정의는 이 함수 하나다. 월 합(`build_monthly_wafer_load_from_load`)과 제품별 비중의
    분모(`product_share.build_product_volume`)가 같은 거른 프레임을 받아 둘의 합이 한 치도 다르지
    않고, 비교 GAP · 선행 B/O · 입장 화면 Summary 도 이 거른 값 위에서 잰다. 소요대수 · 확보율은
    거르지 않은 부하량 그대로다(`load_calculator.exclude_dummy_series`).
    """
    return exclude_dummy_series(wafer_load)


def build_monthly_wafer_load_from_load(wafer: pd.DataFrame) -> pd.DataFrame:
    """Aggregate a precomputed detailed Wafer load by month."""
    required = ["생산계획년월", "물량"]
    require_columns(wafer, required, "Wafer 부하량")
    if wafer.empty:
        return pd.DataFrame(columns=["생산계획년월", "Wafer 부하량", "년월"])
    monthly = (
        wafer.groupby("생산계획년월", as_index=False, dropna=False)[["물량"]]
        .sum()
        .rename(columns={"물량": "Wafer 부하량"})
        .sort_values("생산계획년월")
        .reset_index(drop=True)
    )
    monthly["년월"] = monthly["생산계획년월"].map(_month_label)
    return monthly


def build_production_lob_summary(
    monthly_density: pd.DataFrame,
    monthly_wafer: pd.DataFrame,
    monthly_bottlenecks: pd.DataFrame,
) -> pd.DataFrame:
    """Combine Density, Wafer load, and bottleneck-adjusted Wafer capacity.

    `확보율` 은 월 LOB 확보율(`lob_bottleneck_rates` — 그 달 B/N Capa ÷ 선행 반영 계획)이라
    `Wafer 부하량 × 확보율 = Wafer Capa` 가 늘 맞는다.
    """
    result = monthly_density[["생산계획년월", "년월", "부하량"]].merge(
        monthly_wafer[["생산계획년월", "Wafer 부하량"]],
        on="생산계획년월",
        how="left",
        validate="one_to_one",
    )
    result = result.merge(
        lob_bottleneck_rates(monthly_bottlenecks)[["생산계획년월", "확보율"]],
        on="생산계획년월",
        how="left",
        validate="one_to_one",
    )
    result["Wafer Capa"] = result["Wafer 부하량"] * result["확보율"]
    return result


# 순위 파생이 **있을 때만** 함께 나르는 컬럼. 앞의 둘은 원래부터 상세 화면이 쓰던 것이고,
# 다음 셋은 확보율 보정이 남긴 기준값이다. 증감 영역을 그리려면 조정 전 확보율이
# 필요하므로 순위 단계에서 잃어버리면 안 된다. `실행 비고` 는 자유 텍스트라 숫자 변환에서
# 뺀다. 끝은 선행 B/O 가 남긴 Capa 몫 변동률이다(`_capacity_rate`).
BOTTLENECK_PASSTHROUGH_COLUMNS = (
    "가용대수",
    "소요대수",
    "기준 확보율",
    "확보율 증감",
    "실행 비고",
    ADVANCE_CAPACITY_FACTOR_COLUMN,
)
BOTTLENECK_TEXT_PASSTHROUGH_COLUMNS = ("실행 비고",)


def _passthrough(frame: pd.DataFrame) -> list[str]:
    """그 프레임에 실제로 있는 패스스루 컬럼만."""
    return [column for column in BOTTLENECK_PASSTHROUGH_COLUMNS if column in frame.columns]


def _capacity_rate(frame: pd.DataFrame, rate_column: str) -> pd.Series:
    """Capa 를 내는 확보율 — 계획(선행 반영)에 곱하면 Capa 다.

    선행 B/O 를 건 프레임은 그 행 확보율에 곱하지 않은 변동률(`Capa 변동률`)을 함께 곱해 어느 공정이
    B/N 이어도 `기존 계획 × 선행 전 확보율` 이다 — 선행은 B/N 순위만 바꾸고 Capa 는 바꾸지 않는다.
    칸이 없으면(선행 끔) 확보율 그대로다. 월 B/N 줄에서는 이 값이 곧 LOB 확보율이다
    (`lob_bottleneck_rates`).
    """
    rate = frame[rate_column]
    if not _carries_capacity_factor(frame):
        return rate
    return rate * frame[ADVANCE_CAPACITY_FACTOR_COLUMN].fillna(1.0)


def _carries_capacity_factor(frame: pd.DataFrame) -> bool:
    return ADVANCE_CAPACITY_FACTOR_COLUMN in frame.columns


def lob_bottleneck_rates(monthly_bottlenecks: pd.DataFrame) -> pd.DataFrame:
    """월 B/N 줄의 확보율을 **월 LOB 확보율** — 그 달 B/N Capa ÷ 선행 반영 계획 — 으로 바꾼다.

    2026-12-15 보드 NA-RULE 메모 답(「글자도 바뀐 계획으로」): 생산계획 LOB 막대 높이(Capa)는
    그대로 두고, 막대 글 · 판정 색 · 과부족 보기 · 증감 글 · 요약 엑셀 · 입장 Summary 가 늘어나거나
    줄어든 계획을 따른다(10억Gb 에서 100% 인 막대는 20억Gb 가 되면 같은 높이에 50%). 선행 B/O 를
    건 프레임(`Capa 변동률` 칸)은 `확보율` · `기준 확보율` 에 그 칸을 곱하고(`_capacity_rate`) 칸을
    걷는다 — FRONT 공정은 칸이 1 이라 순위 확보율 그대로, FRONT 밖 공정은 선행 전 확보율 × 그 달
    변동률이다. `계획 × 확보율` 은 곱하기 전 Capa 와 같다. 칸이 없으면(선행 끔) 받은 프레임
    그대로다.

    B/N 을 **고르는** 순위와 Top 5 · 상세 B/N 은 이 함수를 거치지 않는다 — 공정 확보율(선행은
    FRONT 공정에만)이 그 자리의 값이다. 대수 칸(`가용대수` · `소요대수`)은 그대로 둔다(HOME 은
    대수를 바꾸지 않는다 — 입장 Summary 는 `advance_load.apply_advance_to_required` 로 따로 센다).
    """
    if not _carries_capacity_factor(monthly_bottlenecks):
        return monthly_bottlenecks
    result = monthly_bottlenecks.copy()
    for column in ("확보율", "기준 확보율"):
        if column in result.columns:
            result[column] = _capacity_rate(result, column)
    return result.drop(columns=[ADVANCE_CAPACITY_FACTOR_COLUMN])


def unapplied_process_months(prepared: pd.DataFrame) -> pd.Series:
    """그 달 미적용으로 보는 (달, 공정) 줄 — 가용대수 0 · 소요대수 > 0 · 확보율 0 이 모두 맞는 줄.

    확보율은 순위에 드는 값(확보율 보정 · 선행 B/O 를 얹은 뒤)이다 — 보정으로 0 이 아니게 된 줄과
    가용대수가 있는데 보정으로 0 이 된 줄은 그대로 든다. 대수 칸이 없는 프레임과 대수가 빈 줄(과거
    구간)은 빼지 않는다. 숫자로 바꾼 프레임을 받는다.
    """
    if not {"가용대수", "소요대수"} <= set(prepared.columns):
        return pd.Series(False, index=prepared.index, dtype=bool)
    unapplied = prepared["가용대수"].eq(0) & prepared["소요대수"].gt(0) & prepared["확보율"].eq(0)
    return unapplied.fillna(False).astype(bool)


def build_monthly_bottleneck_ranking(
    securement_rate: pd.DataFrame,
    included_processes: list[str] | None = None,
) -> pd.DataFrame:
    """Normalize and rank each month's valid processes once for all HOME views.

    그 달 미적용인 줄(`unapplied_process_months`)은 그 달 순위에서만 뺀다 — 같은 공정도 다른 달은
    그대로 들고, 한 달의 공정이 모두 빠지면 그 달은 B/N 이 없다(그리는 쪽이 빈 달로 그린다). 공정별
    확보율 표는 이 함수를 거치지 않아 0% 그대로다.
    """
    required = ["생산계획년월", "공정", "확보율"]
    require_columns(securement_rate, required, "확보율")
    detail_columns = _passthrough(securement_rate)
    prepared = securement_rate[[*required, *detail_columns]].copy()
    numeric_columns = [
        column
        for column in ["확보율", *detail_columns]
        if column not in BOTTLENECK_TEXT_PASSTHROUGH_COLUMNS
    ]
    for column in numeric_columns:
        prepared[column] = pd.to_numeric(prepared[column], errors="coerce")
    prepared["공정"] = prepared["공정"].astype("string").str.strip()
    prepared = prepared.dropna(subset=["생산계획년월", "공정", "확보율"])
    prepared = prepared.loc[~unapplied_process_months(prepared)]
    if included_processes is not None:
        prepared = prepared.loc[prepared["공정"].isin(included_processes)]
    prepared = prepared.sort_values(["생산계획년월", "확보율", "공정"], kind="stable").reset_index(
        drop=True
    )
    prepared["순위"] = prepared.groupby("생산계획년월").cumcount() + 1
    return prepared


def build_monthly_bottlenecks_from_ranking(ranking: pd.DataFrame) -> pd.DataFrame:
    """Select monthly Top 1 from an already normalized bottleneck ranking."""
    required = ["생산계획년월", "공정", "확보율", "순위"]
    require_columns(ranking, required, "B/N 순위")
    carried = [*required[:-1], *_passthrough(ranking)]
    prepared = ranking.loc[ranking["순위"].eq(1), carried].copy().reset_index(drop=True)
    prepared["년월"] = prepared["생산계획년월"].map(_month_label).astype("string")
    prepared["축레이블"] = prepared["년월"].str.cat(prepared["공정"], sep="<br>")
    return prepared


def build_bottleneck_capacity(
    monthly_density: pd.DataFrame,
    monthly_bottlenecks: pd.DataFrame,
) -> pd.DataFrame:
    """Convert monthly bottleneck securement rates to Density capacity.

    `확보율` · `기준 확보율` 은 월 LOB 확보율(`lob_bottleneck_rates`)이다 — 막대 글 · 판정 색 ·
    과부족 보기 · 요약 엑셀이 이 프레임을 읽고, `부하량 × 확보율 = B/N Capa`(막대 높이)가 늘
    맞는다.
    """
    density_required = ["생산계획년월", "부하량", "년월"]
    bottleneck_required = ["생산계획년월", "공정", "확보율"]
    for data, required, label in (
        (monthly_density, density_required, "월별 부하량"),
        (monthly_bottlenecks, bottleneck_required, "월별 B/N"),
    ):
        require_columns(data, required, label)

    bottlenecks = lob_bottleneck_rates(monthly_bottlenecks)
    carried = [*bottleneck_required, *_passthrough(bottlenecks)]
    result = monthly_density[density_required].merge(
        bottlenecks[carried],
        on="생산계획년월",
        how="left",
        validate="one_to_one",
    )
    result["B/N Capa"] = result["부하량"] * result["확보율"]
    if "기준 확보율" in result.columns:
        # 증감 영역은 조정 전 Capa 와의 차이로 그린다. 여기서 만들지 않으면 Figure 가
        # 부하량을 다시 들고 와 곱해야 한다.
        result["기준 B/N Capa"] = result["부하량"] * result["기준 확보율"]
    return result


def build_monthly_bottleneck_top5_from_ranking(
    ranking: pd.DataFrame,
    monthly_density: pd.DataFrame,
    monthly_wafer: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build Top 5 capacity output from one shared monthly ranking."""
    required = ["생산계획년월", "공정", "확보율", "순위"]
    require_columns(ranking, required, "B/N 순위")
    prepared = ranking.loc[ranking["순위"].le(5), [*required, *_passthrough(ranking)]].copy()
    density = monthly_density[["생산계획년월", "부하량"]].copy()
    result = prepared.merge(
        density,
        on="생산계획년월",
        how="inner",
        validate="many_to_one",
    )
    result["B/N Capa"] = result["부하량"] * _capacity_rate(result, "확보율")
    if "기준 확보율" in result.columns:
        result["기준 B/N Capa"] = result["부하량"] * _capacity_rate(result, "기준 확보율")
    if monthly_wafer is not None:
        wafer_required = ["생산계획년월", "Wafer 부하량"]
        require_columns(monthly_wafer, wafer_required, "월별 Wafer")
        result = result.merge(
            monthly_wafer[wafer_required],
            on="생산계획년월",
            how="left",
            validate="many_to_one",
        )
        result["Wafer Capa"] = result["Wafer 부하량"] * _capacity_rate(result, "확보율")
        if "기준 확보율" in result.columns:
            result["기준 Wafer Capa"] = result["Wafer 부하량"] * _capacity_rate(
                result, "기준 확보율"
            )
    result["년월"] = result["생산계획년월"].map(_month_label)
    return result.reset_index(drop=True)


def build_monthly_bottleneck_details_from_ranking(
    ranking: pd.DataFrame,
    monthly_wafer: pd.DataFrame,
    *,
    rank_limit: int,
) -> pd.DataFrame:
    """Build the lowest-rate equipment details from one shared monthly ranking.

    `rank_limit`은 화면이 보여줄 순위 상한이다. 그 달의 유효 공정이 상한보다 적으면
    있는 만큼만 나온다.
    """
    if rank_limit < 1:
        raise ValueError("B/N 상세 순위 상한은 1 이상이어야 합니다.")
    required = ["생산계획년월", "공정", "가용대수", "소요대수", "확보율", "순위"]
    require_columns(ranking, required, "B/N 순위")
    extra = [column for column in _passthrough(ranking) if column not in required]
    prepared = ranking.loc[ranking["순위"].le(rank_limit), [*required, *extra]].copy()

    wafer_required = ["생산계획년월", "Wafer 부하량"]
    require_columns(monthly_wafer, wafer_required, "월별 Wafer")
    result = prepared.merge(
        monthly_wafer[wafer_required],
        on="생산계획년월",
        how="left",
        validate="many_to_one",
    )
    result["Wafer Capa"] = result["Wafer 부하량"] * _capacity_rate(result, "확보율")
    if "기준 확보율" in result.columns:
        result["기준 Wafer Capa"] = result["Wafer 부하량"] * _capacity_rate(result, "기준 확보율")
    result["년월"] = result["생산계획년월"].map(_month_label)
    return result.reset_index(drop=True)


def _month_label(month: int | float) -> str:
    """`Series.map` 에 넘길 수 있게 float 도 받는 얇은 겉면. 서식은 소유 모듈이 정한다."""
    return month_label(int(month))
