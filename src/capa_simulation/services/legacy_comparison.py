# Purpose: 원천 Core Data 에 남아 있는 기존 결과와 신규 계산값을 같은 단위로 대조한다.

"""기존 앱이 계산해 원천에 실어 보낸 값과 이 앱의 계산값을 맞춰 본다.

`raw_data.core_data` 에 기존 결과 컬럼이 그대로 보존돼 있어 별도 테이블이 필요 없다.

**집계 단위를 맞추는 것이 이 모듈의 전부다.** 원천은 경로(공정·STEP·MCP)별로 행이
펼쳐져 있고 기존 결과 컬럼은 그 경로 행마다 같은 값이 반복된다. 그래서 기존 쪽은
**계획 한 줄(`RQ_PKG_PLAN` 업무 키) × `WF 구분`** 을 한 칸으로 보고 그 안의 반복을 접은
뒤, 대조 키로 합산한다. 신규 쪽도 같은 계획 줄들을 합산하므로 양쪽 단위가 같아진다.

접는 층을 한 단계 위(대조 키)에서 잡으면 **서로 다른 계획 줄까지 하나로 뭉개진다.**
처음에 그렇게 만들었다가 값이 갈리는 키를 전부 `대조 불가` 로 떨어뜨렸고, 그 결과
샘플에서 Wafer 270키 중 121키만 보고 "차이율 0.0000%, 완전 일치" 라는 거짓 결론을 냈다.
빠진 149키는 기존값이 없어서가 아니라 계획 줄이 여럿이라 갈린 것이었다.
`tests/test_legacy_comparison.py` 가 이 함정을 고정한다.

기존 결과 컬럼이 한 칸 안에서도 갈리면 그때는 접을 수 없다. 조용히 하나를 고르지 않고
`값 불일치` 로 세어 밖으로 내보낸다. 실데이터의 Wafer `WF수(매)` 가 그렇다 — 경로마다 다른 값이
실려 온다(아래 「Wafer 경로 값 가르기」). 그래서 그 값을 계획 행에서만 읽는 갈래(아래 「계획 행으로
접음」)를 따로 두고, 정식 대조의 접기는 그대로 둔다.

**정식 대조(`COMPARISONS`)는 셋이다.**

| 기존 컬럼 | 신규 계산 | 단위 | 대조 키 |
|---|---|---|---|
| `WF수(매)` | `calculate_wafer_load` 의 물량 | 매 | `COMPARISON_KEYS` |
| `EQ(억Gb)` | `calculate_density_load` 의 물량 | 억Gb | `COMPARISON_KEYS` |
| `Plan_Chip(K개)` | `calculate_chip_load` 의 물량 | K개 | 계획 줄(Pack Code 합산) × WF 구분 |

`Plan_Chip(K개)` 는 사내 실데이터(리뷰 202610071831 8-2)에서 신규 Chip 부하량과 계획 줄 단위로
거의 모든 키가 ≈1 이라 같은 정의로 보고 넣었다(2026-10-08 사용자 결정). `GOOD_DIE` 는
부하량이 아니라 웨이퍼당 양품 다이 쪽 속성이라 넣지 않는다. `PCB수(K매)` 는 신규 산식이 없다.
`소요대수` 는 값이 경로 행마다 달라 대조 단위가 다르다 — 사내 확인 스크립트가 경로 키로 따로
대조하고, 기존÷신규가 ≈60 인 무리를 가르는 집계(아래 「소요대수 ≈60 배 가르기」)도 거기서 쓴다.
로컬 합성 샘플은 `소요대수` 를 채우지 않는다(`scripts/generate_sample_core_data.py`).

Wafer `WF수(매)` 는 사내 실데이터에서 계획 줄 × WF 구분 안에서도 경로 행마다 갈렸다(경로
값이다). 신규 계산에는 경로마다 갈리는 Wafer 값이 없으므로, 아래 「Wafer 경로 값 가르기」가
원천 경로 값이 어느 경로 칸을 따라 갈리는지를 개수로 가른다. 계획 줄 대조는 연속성을 위해
그대로 둔다. 계획 줄 값은 계획 행(`계획기초정보여부 = Y` 이면서 공정이 빈 행)에 실려 오므로, 「계획
행으로 접음」 갈래가 그 행만 넘겨 같은 `compare_metric` 을 한 번 더 한다(`plan_row_frame`). 계획 행
밖 행은 그 갈래에 넣지 않고 `plan_row_diagnostics` 가 개수로만 센다.

`CUSTOM`(한 제품의 부품을 가르는 RQ 표 업무 키 — 마이그레이션 0039)은 대조 키와 접는 단위에
함께 든다 — 두 부품을 한 키로 더하지 않는다. 기존 쪽은 원천(`raw_data.core_data`)에서 다시
파생하는데, 0039 전에 등록한 데이터셋은 원천 `CUSTOM` 칸에 그때 조회문이 실은 값이 그대로 있고
리비전 표는 0039 가 넣은 빈 값 표지(`CUSTOM_BLANK`)뿐이다. 그대로 맞대면 모든 키가 한쪽에만
남는다. 그래서 리비전의 `CUSTOM` 키 표가 모두 표지뿐이면 원천 `CUSTOM` 칸도 표지로 바꾼 사본으로
대조한다(`source_custom_aligned` — 부르는 쪽이 파생 전에 한 번 건다). 리비전에 표지 아닌 값이
하나라도 있으면 원천을 그대로 둔다.

사내 실데이터에서는 키별 값을 밖으로 낼 수 없다. 그래서 대조 결과를 **분포로만** 접는
`difference_distribution`(차이율)·`ratio_distribution`(기존 ÷ 신규) 를 둔다 —
`scripts/inspect_real_data_checks.py` 가 이 둘로 리뷰 문서에 옮길 집계를 만든다. 대조 키와 접는
단위는 `compare_metric` 의 `keys`·`grain` 으로 바꿀 수 있다(소요대수는 경로 키로 접는다).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from capa_simulation.io.core_data_source import CoreDataContract, load_core_data_contract
from capa_simulation.services.core_data_derivation import CUSTOM_BLANK, plan_row_mask
from capa_simulation.services.frame_contracts import (
    DEMAND_BASES,
    match_key,
    normalize_demand_basis,
    require_columns,
)
from capa_simulation.services.load_calculator import CHIP_KEYS, YIELD_KEYS
from capa_simulation.services.required_equipment import LOAD_KEYS, REQB_COLUMNS
from capa_simulation.services.revision_compatibility import CUSTOM_COLUMN, custom_keyed_tables
from capa_simulation.services.unit_capacity import (
    MODULE_KEYS,
    PERFORMANCE_KEYS,
    RUN_DAY_KEYS,
    RUN_RATE_KEYS,
    ST_MINUTES_PER_HOUR,
    VITAL_KEYS,
    converted_upeh,
)

# 원천 행과 신규 계산 행을 잇는 키. 둘 다 이 조합을 갖고 있다. `CUSTOM` 은 계산 상수처럼 Stack 뒤다.
COMPARISON_KEYS: list[str] = ["생산계획년월", "제품정보", "Stack", "CUSTOM", "WF 구분"]

COMPARISON_COLUMNS: list[str] = [
    *COMPARISON_KEYS,
    "지표",
    "기존값",
    "신규값",
    "차이",
    "차이율",
    "값 불일치",
]

# 차이율이 이 값을 넘으면 반올림 오차가 아니다. 화면·스크립트가 바꿔 넘길 수 있다.
DEFAULT_TOLERANCE = 0.005


@dataclass(frozen=True)
class LegacyMetric:
    """대조할 지표 하나. 기존 컬럼과 신규 계산 결과를 같은 단위로 맞춰 둔다.

    `plan_line` 이 참이면 대조 키가 `COMPARISON_KEYS` 가 아니라 **계획 줄(Pack Code 합산) ×
    WF 구분**(`plan_line_keys`)이다. 계획 줄마다 맞대므로 월×제품×Stack×CUSTOM 합계보다 엄격하다.
    """

    label: str
    legacy_column: str
    new_column: str = "물량"
    plan_line: bool = False


COMPARISONS: tuple[LegacyMetric, ...] = (
    LegacyMetric(label="Wafer 부하량 (매)", legacy_column="WF수(매)"),
    LegacyMetric(label="Density (억Gb)", legacy_column="EQ(억Gb)"),
    LegacyMetric(label="Chip 부하량 (K개)", legacy_column="Plan_Chip(K개)", plan_line=True),
)


def legacy_grain(contract: CoreDataContract) -> list[str]:
    """기존 결과 값이 한 번만 기록되는 단위.

    계획 한 줄(`RQ_PKG_PLAN` 업무 키)에 `WF 구분` 을 더한 것이다. 업무 키를 계약에서
    읽으므로 키가 늘면(예: `Pack Code` 승격) 대조도 따라 움직인다.
    """
    return [*contract.derived_keys["RQ_PKG_PLAN"], "WF 구분"]


def plan_line_keys(contract: CoreDataContract) -> list[str]:
    """계획 줄(Pack Code 합산) × WF 구분. 부하량 계산 결과에는 `Pack Code` 가 없다 — 합산된다."""
    return [key for key in legacy_grain(contract) if key != "Pack Code"]


def metric_keys(metric: LegacyMetric, contract: CoreDataContract) -> list[str]:
    """그 지표의 대조 키."""
    return plan_line_keys(contract) if metric.plan_line else list(COMPARISON_KEYS)


def source_custom_aligned(raw: pd.DataFrame, tables: Mapping[str, pd.DataFrame]) -> pd.DataFrame:
    """리비전에 맞춘 원천 — 리비전의 `CUSTOM` 키 표가 모두 빈 값 표지(`CUSTOM_BLANK`)뿐이면 원천
    `CUSTOM` 칸을 표지로 바꾼 사본, 아니면 원천 그대로(같은 객체)다. 원천은 고치지 않는다.

    0039 전에 등록한 데이터셋은 원천 칸에 그때 조회문이 실은 값이 남아 있고 리비전 표는 0039 가
    넣은 표지뿐이라, 그대로 파생해 맞대면 모든 키가 한쪽에만 남는다(머리말). 리비전이 부품을 가른
    적이 없으면 원천도 한 부품으로 본다. 기존 결과를 원천에서 다시 파생하는 자리마다 파생 **전에**
    한 번 건다.

    `tables` 는 일부만 와도 된다 — 받은 `CUSTOM` 키 표(`custom_keyed_tables`)만 본다. 없는 표 ·
    빈 표는 건너뛰고, 칸이 없는 표(0039 전 사본)는 표지뿐으로 본다(0039 와 같은 뜻). 빈 값(NULL ·
    빈 글자 · 공백뿐)은 표지와 같이 본다 — 파생(`normalize_custom_values`)이 원천 빈 값을 표지로
    두는 것과 같다. 고유값만 본다. 원천에 `CUSTOM` 칸이 없거나 이미 표지 · 빈 값뿐이면 바꿀 것이
    없어 원천 그대로다.
    """
    if CUSTOM_COLUMN not in raw.columns or _only_custom_blank(raw[CUSTOM_COLUMN]):
        return raw
    for name in custom_keyed_tables():
        frame = tables.get(name)
        if frame is None or frame.empty or CUSTOM_COLUMN not in frame.columns:
            continue
        if not _only_custom_blank(frame[CUSTOM_COLUMN]):
            return raw
    return raw.assign(**{CUSTOM_COLUMN: CUSTOM_BLANK})


def _only_custom_blank(values: pd.Series) -> bool:
    """`CUSTOM` 칸의 고유값이 모두 표지이거나 빈 값(NULL · 빈 글자 · 공백뿐)인가."""
    text = pd.Series(values.unique()).astype("string").str.strip().fillna("")
    return bool(text.isin(("", CUSTOM_BLANK)).all())


def compare_metric(
    core: pd.DataFrame,
    calculated: pd.DataFrame,
    metric: LegacyMetric,
    contract: CoreDataContract | None = None,
    *,
    keys: Sequence[str] | None = None,
    grain: Sequence[str] | None = None,
) -> pd.DataFrame:
    """기존 컬럼과 신규 계산을 대조 키 단위 합계로 맞춰 본다.

    `core` 는 `build_q_core_data` 를 거친 **파생 프레임**이어야 한다. 업무 키의 `양산구분`
    이 그 단계에서 만들어지므로 원시 프레임을 넘기면 `require_columns` 가 막는다.

    한쪽에만 있는 키도 결과에 남긴다. 빠진 쪽은 0 이 아니라 결측으로 두어 "값이 0" 과
    "그 키가 없음" 을 구분한다.

    `keys` 는 양쪽을 잇는 대조 키(비우면 지표의 `metric_keys`), `grain` 은 기존 값이 한 번만
    기록되는 단위다(기본은 `legacy_grain`). 기존 쪽은 `grain` 안의 반복을 접은 뒤 `keys` 로
    더하므로 `keys` 는 `grain` 안에 있어야 한다. 결과의 앞 칸은 `keys` 차례 그대로다.
    """
    selected = contract or load_core_data_contract()
    key_list = list(dict.fromkeys(keys if keys is not None else metric_keys(metric, selected)))
    grain_list = list(dict.fromkeys(grain if grain is not None else legacy_grain(selected)))
    outside = [key for key in key_list if key not in grain_list]
    if outside:
        raise ValueError(f"대조 키가 접는 단위 밖에 있습니다: {outside}")
    require_columns(core, [*grain_list, metric.legacy_column], "Core Data")
    require_columns(calculated, [*key_list, metric.new_column], "신규 계산")

    legacy = _legacy_totals(core, metric.legacy_column, grain_list, key_list)
    fresh = _summed(calculated, metric.new_column, "신규값", key_list)
    merged = legacy.merge(fresh, on=key_list, how="outer", validate="one_to_one")
    # outer 조인으로 생긴 결측은 "불일치 아님" 이다. `eq(True)` 가 결측을 False 로 접는다.
    merged["값 불일치"] = merged["값 불일치"].eq(True)

    merged["지표"] = metric.label
    merged["차이"] = merged["신규값"] - merged["기존값"]
    # 기존값이 0 이면 비율이 무한대가 된다. 절대 차이만 남기고 비율은 비운다.
    denominator = merged["기존값"].abs()
    merged["차이율"] = (merged["차이"].abs() / denominator).where(denominator.gt(0))
    columns = [*key_list, *COMPARISON_COLUMNS[len(COMPARISON_KEYS) :]]
    return merged.loc[:, columns].sort_values(["지표", *key_list], ignore_index=True)


def summarize_comparison(
    comparison: pd.DataFrame,
    tolerance: float = DEFAULT_TOLERANCE,
) -> dict[str, object]:
    """지표별로 "몇 건 중 몇 건이 어긋나는가" 를 센다.

    원인이 다른 것을 같은 통에 넣지 않는다. **한쪽에만 있는 키**는 연결 실패,
    **값 불일치**는 기존 쪽을 접을 수 없었다는 뜻, **기존 0·신규 있음**은 기존이 0 을
    적어 비율을 구할 수 없는 자리, **허용 초과**만이 비율로 확인한 계산 차이다.
    뭉치면 원인을 못 찾는다 — 실제로 값 불일치를 `신규에만 있음` 으로 흘려보내
    "기존이 비워 둔 자리" 라고 잘못 읽은 적이 있고, 기존 0 은 `fillna(0.0)` 때문에
    통과로 세어 버린 적이 있다.
    """
    if comparison.empty:
        return {
            "대조 건수": 0,
            "허용 초과": 0,
            "기존 0·신규 있음": 0,
            "값 불일치": 0,
            "신규에만 있음": 0,
            "기존에만 있음": 0,
            "최대 차이율": None,
        }
    conflicting = comparison["값 불일치"].astype(bool)
    legacy_missing = comparison["기존값"].isna() & ~conflicting
    fresh_missing = comparison["신규값"].isna()
    matched = comparison.loc[~conflicting & ~comparison["기존값"].isna() & ~fresh_missing]
    ratio = matched["차이율"]
    exceeded = matched.loc[ratio.gt(tolerance)]
    # 기존값이 0 이면 비율이 없다. 예전에 `fillna(0.0)` 으로 통과시켜 59건을 놓쳤다.
    zero_based = matched.loc[ratio.isna() & matched["차이"].ne(0)]
    return {
        "대조 건수": int(len(matched)),
        "허용 초과": int(len(exceeded)),
        # 기존이 0 을 적어 둔 자리. 비율이 없으므로 절대 차이로만 판단해야 한다.
        "기존 0·신규 있음": int(len(zero_based)),
        # 기존 쪽을 접을 수 없었던 키. 차이가 아니라 집계 실패다.
        "값 불일치": int(conflicting.sum()),
        # 기존이 비워 둔 자리를 신규가 채우는 것은 안전한 방향이다.
        "신규에만 있음": int((legacy_missing & ~fresh_missing).sum()),
        # 신규가 놓친 자리다. 이쪽이 0 이 아니면 계산이 빠뜨린 것이 있다는 뜻이다.
        "기존에만 있음": int((fresh_missing & ~legacy_missing & ~conflicting).sum()),
        "최대 차이율": (None if ratio.dropna().empty else float(ratio.max())),
    }


@dataclass(frozen=True)
class DifferenceDistribution:
    """키별 차이율(|신규 − 기존| ÷ |기존|)을 분포로만 접은 것. 키·값은 담지 않는다.

    대상은 `summarize_comparison` 의 「대조 건수」와 같은 키(양쪽에 값이 있고 접을 수 있었던
    키) 가운데 기존값이 0 이 아닌 것이다. `sum_ratio` 는 그 키들의 Σ신규 ÷ Σ기존 — 합계 자체는
    업무 물량이라 비율로만 남긴다.
    """

    keys: int
    median: float | None
    p95: float | None
    maximum: float | None
    over: tuple[tuple[float, int], ...]
    sum_ratio: float | None


@dataclass(frozen=True)
class RatioDistribution:
    """키별 기존 ÷ 신규 비율의 분포. 단위·정의가 같은지 값을 내보내지 않고 가늠하는 증거다.

    두 값이 모두 양수인 키만 본다(`undefined` 는 나머지 대조 키 수). `near` 는 (기준, 키 수) —
    비율이 기준의 ±`tolerance` 안에 든 키다. `decades` 는 (k, 키 수) — 비율을 10^k 자릿수로
    반올림해 센 것이다(1000 배 단위 차이가 한눈에 보인다).
    """

    keys: int
    undefined: int
    median: float | None
    p5: float | None
    p95: float | None
    tolerance: float
    near: tuple[tuple[float, int], ...]
    decades: tuple[tuple[int, int], ...]


# 「거의 같다」 기준. 단위가 1000 배 갈렸는지 가리는 용도라 반올림 오차보다 넉넉하게 둔다.
NEAR_TOLERANCE = 0.05
NEAR_TARGETS: tuple[float, ...] = (1.0, 1_000.0, 0.001)
DIFFERENCE_THRESHOLDS: tuple[float, ...] = (0.001, 0.01)


def _matched_rows(comparison: pd.DataFrame) -> pd.DataFrame:
    """`summarize_comparison` 의 「대조 건수」 와 같은 행 — 양쪽에 값이 있고 접을 수 있었던 키."""
    conflicting = comparison["값 불일치"].astype(bool)
    present = comparison["기존값"].notna() & comparison["신규값"].notna()
    return comparison.loc[present & ~conflicting]


def _quantile(values: pd.Series, q: float) -> float | None:
    return None if values.empty else float(np.quantile(values.to_numpy(dtype="float64"), q))


def difference_distribution(
    comparison: pd.DataFrame,
    thresholds: Sequence[float] = DIFFERENCE_THRESHOLDS,
) -> DifferenceDistribution:
    """`compare_metric` 결과의 차이율 분포. 임계(기본 0.1%·1%)를 넘는 키 수를 함께 센다."""
    matched = _matched_rows(comparison)
    rates = pd.to_numeric(matched["차이율"], errors="coerce").dropna().astype("float64")
    legacy_total = float(pd.to_numeric(matched["기존값"], errors="coerce").sum())
    fresh_total = float(pd.to_numeric(matched["신규값"], errors="coerce").sum())
    return DifferenceDistribution(
        keys=int(len(rates)),
        median=_quantile(rates, 0.5),
        p95=_quantile(rates, 0.95),
        maximum=None if rates.empty else float(rates.max()),
        over=tuple((float(limit), int(rates.gt(limit).sum())) for limit in thresholds),
        sum_ratio=fresh_total / legacy_total if legacy_total else None,
    )


def ratio_distribution(
    comparison: pd.DataFrame,
    *,
    targets: Sequence[float] = NEAR_TARGETS,
    tolerance: float = NEAR_TOLERANCE,
) -> RatioDistribution:
    """`compare_metric` 결과의 기존 ÷ 신규 비율 분포."""
    matched = _matched_rows(comparison)
    legacy = pd.to_numeric(matched["기존값"], errors="coerce").astype("float64")
    fresh = pd.to_numeric(matched["신규값"], errors="coerce").astype("float64")
    return describe_ratios(legacy, fresh, targets=targets, tolerance=tolerance)


def describe_ratios(
    numerator: pd.Series,
    denominator: pd.Series,
    *,
    targets: Sequence[float] = NEAR_TARGETS,
    tolerance: float = NEAR_TOLERANCE,
) -> RatioDistribution:
    """같은 길이의 두 수열로 비율 분포를 만든다. 두 값이 모두 양수인 자리만 센다.

    키 대조 없이 행 단위로 정의 후보(예: `GOOD_DIE ÷ Net Die`)를 볼 때도 쓴다.
    """
    top = pd.to_numeric(numerator, errors="coerce").astype("float64").reset_index(drop=True)
    bottom = pd.to_numeric(denominator, errors="coerce").astype("float64").reset_index(drop=True)
    usable = top.gt(0) & bottom.gt(0)
    ratios = (top.loc[usable] / bottom.loc[usable]).astype("float64")
    near = tuple(
        (float(target), int(((ratios / target) - 1.0).abs().le(tolerance).sum()))
        for target in targets
    )
    decade_counts: dict[int, int] = {}
    for value in ratios:
        decade = int(math.floor(math.log10(value) + 0.5))
        decade_counts[decade] = decade_counts.get(decade, 0) + 1
    return RatioDistribution(
        keys=int(len(ratios)),
        undefined=int(len(top) - len(ratios)),
        median=_quantile(ratios, 0.5),
        p5=_quantile(ratios, 0.05),
        p95=_quantile(ratios, 0.95),
        tolerance=tolerance,
        near=near,
        decades=tuple(sorted(decade_counts.items())),
    )


def _summed(
    frame: pd.DataFrame, value_column: str, output_name: str, keys: list[str]
) -> pd.DataFrame:
    """신규 계산 쪽. 키 하나에 여러 행이 나올 수 있으므로 더한다."""
    prepared = _normalized(frame, keys, value_column)
    grouped = prepared.groupby(keys, as_index=False, dropna=False)[[value_column]].sum()
    grouped.columns = [*keys, output_name]
    return grouped


def _legacy_totals(
    frame: pd.DataFrame, value_column: str, grain: list[str], keys: list[str]
) -> pd.DataFrame:
    """기존 결과 쪽. 그레인 안의 경로 반복을 접은 뒤 대조 키로 합산한다.

    한 그레인 안에서 값이 갈리면 접을 수 없다. 그 대조 키는 `값 불일치` 로 표시하고
    기존값을 비워 둔다 — 조용히 하나를 고르면 대조가 거짓말이 된다.
    """
    prepared = _normalized(frame, grain, value_column)
    folded = prepared.groupby(grain, as_index=False, dropna=False).agg(
        **{
            value_column: pd.NamedAgg(column=value_column, aggfunc="max"),
            "_고유값수": pd.NamedAgg(column=value_column, aggfunc="nunique"),
        }
    )
    folded["_불일치"] = folded["_고유값수"].gt(1)
    grouped = folded.groupby(keys, as_index=False, dropna=False).agg(
        기존값=pd.NamedAgg(column=value_column, aggfunc="sum"),
        **{"값 불일치": pd.NamedAgg(column="_불일치", aggfunc="any")},
    )
    grouped.loc[grouped["값 불일치"], "기존값"] = pd.NA
    return grouped


def _normalized_keys(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """키 칸만 대조 꼴로 — 글자는 앞뒤 공백을 떼고 월은 정수. 대조 결과의 키 칸과 맞댈 수 있다."""
    prepared = frame.loc[:, keys].copy()
    for key in keys:
        if key != "생산계획년월":
            prepared[key] = prepared[key].astype("string").str.strip()
    prepared["생산계획년월"] = pd.to_numeric(prepared["생산계획년월"], errors="coerce").astype(
        "Int64"
    )
    return prepared


def _normalized(frame: pd.DataFrame, keys: list[str], value_column: str) -> pd.DataFrame:
    prepared = _normalized_keys(frame, keys)
    prepared[value_column] = pd.to_numeric(frame[value_column], errors="coerce").to_numpy()
    return prepared.dropna(subset=[value_column])


# ---------------------------------------------------------------- Chip 꼬리 키 모양
#
# Chip 대조(계획 줄 키)에서 차이율이 `CHIP_TAIL_RATE` 를 넘는 꼬리 키가 어떤 꼴인지를 수 · 비 ·
# 몫으로만 접는다. 원인을 정하지 않고 가를 칸만 낸다 — 기존 칸이 한 격자 위에 놓였고 꼬리가 그 격자
# 안의 작은 키인가(출력 양자화), 같은 거친 키의 형제 계획 줄 사이에서 합이 보존되는가(형제 나눔),
# 같은 계획 줄의 다른 소요기준 경로도 함께 벗어나는가(계획 물량 층) 아니면 Chip 에만 있는가. 키 ·
# 값은 담지 않는다.

CHIP_TAIL_RATE = 0.01
# 기존 칸의 격자 후보(K개) — 굵은 것부터. 칸의 `GRID_SHARE` 이상이 놓인 가장 굵은 것을 단위로 본다.
GRID_UNITS: tuple[float, ...] = (1000.0, 100.0, 10.0, 1.0, 0.1, 0.01, 0.001, 1e-4, 1e-5, 1e-6)
GRID_SHARE = 0.99
# 「작은 키」 의 문턱 — 맞대진 키 가운데 기존값 순위가 이 몫 안인 꼬리 키를 센다(`bottom_keys`).
BOTTOM_RANK = 0.05
# 격자 위 판정의 허용 — 값의 1e-9 배(부동소수 잡음)이되 격자의 1e-3 을 넘지 않는다. 값에 비례만
# 시키면 큰 칸은 잔 격자에 늘 올라앉는다.
_GRID_NOISE = 1e-9
_GRID_SLACK = 1e-3
# 키 칸을 이어 붙인 글자의 가름과 결측 표지 — 프레임 사이 맞대기에만 쓴다.
_TAG_SEP = "\x1f"
_TAG_NA = "\x00"


@dataclass(frozen=True)
class ChipTailKey:
    """꼬리 키 하나의 모양 — 값 · 키 없이 비 · 몫 · 개수만.

    - `share` — 그 키 기존값 ÷ 맞대진 키 기존값 평균. `rank` — 맞대진 키 가운데 기존값이 그 키
      이하인 몫(하위 몇 %).
    - `cells` — 그 키로 더해진 기존 칸(계획 줄 × Pack Code × WF 구분). `within_grid` — |신규 − 기존|
      < 격자 × `cells`(칸마다 격자 하나 아래로 잘렸으면 선다). 격자가 없으면 None.
    - `siblings` — 같은 거친 키(`COMPARISON_KEYS`)의 계획 줄 수(자기 포함), `sibling_rate` — 그 거친
      키의 |Σ신규 − Σ기존| ÷ Σ기존(값 불일치 키는 뺀다).
    - `routes` — (소요기준, 차이율 > 문턱, 맞대진 경로 키). 같은 계획 줄(WF 구분 뺌 — PKG 경로는
      WF 구분이 비거나 다를 수 있다)의 경로 키 대조에서 센다. 경로 대조가 없으면 빈 튜플이다.
    """

    rate: float
    rising: bool
    share: float | None
    rank: float
    cells: int
    within_grid: bool | None
    siblings: int
    sibling_rate: float | None
    routes: tuple[tuple[str, int, int], ...]


@dataclass(frozen=True)
class ChipOutlierShape:
    """Chip 꼬리 키 모양(`chip_outlier_shape`).

    `cells` 는 값(양수)이 든 기존 칸 수, `grid` 는 (격자, 그 위에 놓인 칸), `unit` 은 칸의
    `GRID_SHARE` 이상이 놓인 가장 굵은 격자(없으면 None)다. `keys` 는 맞대진 키, `tail` 은 꼬리 키를
    차이율 큰 차례로 둔 것이다. `routes` 는 꼬리 키의 계획 줄(WF 구분 뺌)을 겹침 없이 모아
    소요기준별로 더한 (소요기준, 차이율 > 문턱, 맞대진 경로 키) — 경로 대조가 없으면 None 이다.
    """

    cells: int
    grid: tuple[tuple[float, int], ...]
    unit: float | None
    keys: int
    tail: tuple[ChipTailKey, ...]
    routes: tuple[tuple[str, int, int], ...] | None

    @property
    def on_grid(self) -> int:
        """`unit` 위 칸 — 단위가 없으면 가장 잔 격자 위 칸."""
        unit = self.unit if self.unit is not None else self.grid[-1][0]
        return dict(self.grid).get(unit, 0)

    @property
    def rising(self) -> int:
        """신규 > 기존인 꼬리 키."""
        return sum(key.rising for key in self.tail)

    @property
    def within(self) -> int | None:
        """|신규 − 기존| < 격자 × 칸인 꼬리 키 — 단위가 없으면 None."""
        return None if self.unit is None else sum(bool(key.within_grid) for key in self.tail)

    @property
    def largest_share(self) -> float | None:
        shares = [key.share for key in self.tail if key.share is not None]
        return max(shares) if shares else None

    @property
    def highest_rank(self) -> float | None:
        return max((key.rank for key in self.tail), default=None)

    @property
    def bottom_keys(self) -> int:
        """기존값이 맞대진 키의 하위 `BOTTOM_RANK` 안인 꼬리 키(큰 꼬리 키 하나에 흔들리지 않음)."""
        return sum(key.rank <= BOTTOM_RANK for key in self.tail)

    @property
    def with_siblings(self) -> int:
        """형제 계획 줄이 있는 꼬리 키."""
        return sum(key.siblings > 1 for key in self.tail)

    @property
    def sibling_rate(self) -> float | None:
        rates = [key.sibling_rate for key in self.tail if key.sibling_rate is not None]
        return max(rates) if rates else None


def _key_tags(frame: pd.DataFrame, keys: Sequence[str]) -> pd.Series:
    """키 칸을 이어 붙인 글자(결측도 한 값). 이미 `_normalized` 를 거친 칸끼리 맞대는 데만 쓴다."""
    if frame.empty:
        return pd.Series([], index=frame.index, dtype="object")
    parts = [frame[key].astype("string").fillna(_TAG_NA) for key in keys]
    tags = parts[0].astype("object")
    for part in parts[1:]:
        tags = tags + _TAG_SEP + part.astype("object")
    return tags


def _on_grid(values: pd.Series, unit: float) -> pd.Series:
    """값이 `unit` 격자 위에 놓였나 — 허용은 값의 `_GRID_NOISE` 배, 격자의 `_GRID_SLACK` 까지."""
    nearest = (values / unit).round() * unit
    slack = (values.abs() * _GRID_NOISE).clip(upper=unit * _GRID_SLACK)
    return (values - nearest).abs().le(slack)


def _route_counts(
    route_comparison: pd.DataFrame, line_keys: Sequence[str], threshold: float
) -> pd.DataFrame:
    """경로 키 대조를 계획 줄(`line_keys`) × 소요기준으로 센다 — 밖(`_밖`) · 맞대진 키(`_키`)."""
    matched = _matched_rows(route_comparison)
    rate = pd.to_numeric(matched["차이율"], errors="coerce")
    table = pd.DataFrame(
        {
            "_줄": _key_tags(matched, line_keys),
            "_기준": normalize_demand_basis(matched["소요기준"]).astype("string").fillna(""),
            "_밖": rate.gt(threshold).fillna(False).astype(int),
        }
    )
    return table.groupby(["_줄", "_기준"], as_index=False).agg(
        _밖=pd.NamedAgg(column="_밖", aggfunc="sum"),
        _키=pd.NamedAgg(column="_밖", aggfunc="size"),
    )


def _basis_counts(counts: pd.DataFrame) -> tuple[tuple[str, int, int], ...]:
    """소요기준별 (이름, 밖, 키) — 계약 소요기준 차례, 없는 것은 0/0."""
    by_basis = counts.groupby("_기준")[["_밖", "_키"]].sum()
    return tuple(
        (
            basis,
            int(by_basis["_밖"].get(basis, 0)),
            int(by_basis["_키"].get(basis, 0)),
        )
        for basis in DEMAND_BASES
    )


def chip_outlier_shape(
    core: pd.DataFrame,
    chip_comparison: pd.DataFrame,
    route_comparison: pd.DataFrame | None = None,
    contract: CoreDataContract | None = None,
    *,
    value_column: str = "Plan_Chip(K개)",
    threshold: float = CHIP_TAIL_RATE,
) -> ChipOutlierShape:
    """Chip 대조에서 차이율이 `threshold` 를 넘는 꼬리 키의 모양(`ChipOutlierShape`).

    `core` 는 `compare_metric` 에 넘긴 파생 프레임, `chip_comparison` 은 그 Chip 대조(계획 줄 키 —
    `COMPARISONS` 의 Chip), `route_comparison` 은 소요대수를 경로 키(`REQB_COLUMNS`)로 맞댄 대조다
    (없으면 None — 경로 칸을 비운다). 기존 칸은 `_legacy_totals` 와 같은 접기 단위(`legacy_grain`)로
    보고 경로 반복은 한 번만 센다. 맞대진 키는 「대조 건수」 와 같은 키(`_matched_rows`)다.
    """
    selected = contract or load_core_data_contract()
    grain = legacy_grain(selected)
    keys = plan_line_keys(selected)
    line_keys = [key for key in keys if key != "WF 구분"]
    require_columns(core, [*grain, value_column], "Core Data")

    prepared = _normalized(core, grain, value_column)
    values = prepared.drop_duplicates([*grain, value_column])[value_column].astype("float64")
    values = values.loc[values.gt(0)]
    grid = tuple((unit, int(_on_grid(values, unit).sum())) for unit in GRID_UNITS)
    unit = next(
        (size for size, count in grid if not values.empty and count >= GRID_SHARE * len(values)),
        None,
    )
    cells_per_key = _key_tags(prepared.drop_duplicates(grain), keys).value_counts()

    matched = _matched_rows(chip_comparison)
    legacy = pd.to_numeric(matched["기존값"], errors="coerce").astype("float64")
    fresh = pd.to_numeric(matched["신규값"], errors="coerce").astype("float64")
    rate = pd.to_numeric(matched["차이율"], errors="coerce").astype("float64")
    mean = float(legacy.mean()) if not legacy.empty else 0.0
    rank = legacy.rank(method="max", pct=True)
    tag = _key_tags(matched, keys)
    parent = _key_tags(matched, COMPARISON_KEYS)

    usable = chip_comparison.loc[~chip_comparison["값 불일치"].astype(bool)]
    sums = pd.DataFrame(
        {
            "_거친": _key_tags(usable, COMPARISON_KEYS),
            "_기존": pd.to_numeric(usable["기존값"], errors="coerce").fillna(0.0),
            "_신규": pd.to_numeric(usable["신규값"], errors="coerce").fillna(0.0),
        }
    ).groupby("_거친")
    lines_per_parent = sums.size()
    totals = sums[["_기존", "_신규"]].sum()
    parent_rate = ((totals["_신규"] - totals["_기존"]).abs() / totals["_기존"]).where(
        totals["_기존"].gt(0)
    )

    routes = (
        None if route_comparison is None else _route_counts(route_comparison, line_keys, threshold)
    )
    line_tag = _key_tags(matched, line_keys)
    out = rate.gt(threshold).fillna(False)
    order = (
        pd.DataFrame({"_rate": rate.loc[out], "_tag": tag.loc[out]})
        .sort_values(["_rate", "_tag"], ascending=[False, True], kind="stable")
        .index
    )
    tail: list[ChipTailKey] = []
    for index in order:
        cells = int(cells_per_key.get(tag.loc[index], 0))
        gap = abs(fresh.loc[index] - legacy.loc[index])
        sibling_rate = parent_rate.get(parent.loc[index])
        own = (
            ()
            if routes is None
            else _basis_counts(routes.loc[routes["_줄"].eq(line_tag.loc[index])])
        )
        tail.append(
            ChipTailKey(
                rate=float(rate.loc[index]),
                rising=bool(fresh.loc[index] > legacy.loc[index]),
                share=float(legacy.loc[index] / mean) if mean else None,
                rank=float(rank.loc[index]),
                cells=cells,
                within_grid=None if unit is None else bool(gap < unit * cells),
                siblings=int(lines_per_parent.get(parent.loc[index], 0)),
                sibling_rate=None if pd.isna(sibling_rate) else float(sibling_rate),
                routes=own,
            )
        )
    tail_lines = set(line_tag.loc[order])
    return ChipOutlierShape(
        cells=int(len(values)),
        grid=grid,
        unit=unit,
        keys=int(len(matched)),
        tail=tuple(tail),
        routes=(
            None if routes is None else _basis_counts(routes.loc[routes["_줄"].isin(tail_lines)])
        ),
    )


# ---------------------------------------------------------------- 소요대수 ≈60 배 가르기
#
# 사내 실데이터(리뷰 202610071831~202610182227 8-2)의 ≈60 무리(60 ±0.1%)는
# 모두 MI 경로였다. `RQ_UPEH` 의 ST 는 한 개당 분이라는 정의(2026-10-22 사용자 결정)로 신규
# 환산이 60 ÷ ST 이므로 그 무리는 ≈1 이 된다. 아래 함수들은 ≈60 무리가 다시 나는지 보는
# 감시로, 나면 어디서 나는지를 값 없이 개수로 가른다(2026-10-08 사용자 결정). 세 무리 —
# 기존 ÷ 신규가 ≈60, ≈1(각 ±`NEAR_TOLERANCE`), 그 밖 — 로 나누고 무리마다 속성·공정·산식
# 인자를 견준다. 입력은 `compare_metric(keys=REQB_COLUMNS)` 결과(경로 키)다.

SUSPECT_RATIO = 60.0
SUSPECT_GROUP = "≈60"
AGREE_GROUP = "≈1"
OTHER_GROUP = "그 밖"
RATIO_GROUPS: tuple[str, ...] = (SUSPECT_GROUP, AGREE_GROUP, OTHER_GROUP)
GROUP_COLUMN = "무리"
RATIO_COLUMN = "기존÷신규"
# 단위 상수가 원인이면 비율이 60 에 딱 붙는다. ±5% 안이지만 퍼져 있으면 다른 원인이다.
TIGHT_TOLERANCE = 0.001
# 키 하나에 원천 경로 행의 값이 여럿이면 이 표지로 묶는다(값은 찍지 않는다).
MANY_VALUES = "<여럿>"
# 신규 계산 결과(`calculate_required_equipment`)에서 읽는 인자의 표 이름.
RESULT_TABLE = "신규 계산"


@dataclass(frozen=True)
class RatioGroups:
    """비율이 정의된 대조 키(두 값이 모두 양수)에 `무리`·`기존÷신규` 칸을 단 것."""

    frame: pd.DataFrame
    undefined: int
    tight: int

    def size(self, group: str) -> int:
        return int(self.frame[GROUP_COLUMN].eq(group).sum())


def ratio_groups(comparison: pd.DataFrame, *, tolerance: float = NEAR_TOLERANCE) -> RatioGroups:
    """`compare_metric` 결과를 세 무리로 나눈다. `undefined` 는 비율이 없는 대조 건수다.

    대상은 `ratio_distribution` 과 같은 키라 두 표의 수가 맞아떨어진다.
    """
    matched = _matched_rows(comparison)
    legacy = pd.to_numeric(matched["기존값"], errors="coerce").astype("float64")
    fresh = pd.to_numeric(matched["신규값"], errors="coerce").astype("float64")
    usable = legacy.gt(0) & fresh.gt(0)
    frame = matched.loc[usable].copy()
    ratio = (legacy.loc[usable] / fresh.loc[usable]).astype("float64")
    frame[RATIO_COLUMN] = ratio
    frame[GROUP_COLUMN] = OTHER_GROUP
    frame.loc[_near(ratio, 1.0, tolerance), GROUP_COLUMN] = AGREE_GROUP
    frame.loc[_near(ratio, SUSPECT_RATIO, tolerance), GROUP_COLUMN] = SUSPECT_GROUP
    return RatioGroups(
        frame=frame.reset_index(drop=True),
        undefined=int(len(matched) - int(usable.sum())),
        tight=int(_near(ratio, SUSPECT_RATIO, TIGHT_TOLERANCE).sum()),
    )


@dataclass(frozen=True)
class ProcessConsistency:
    """공정마다 그 키들이 어느 무리에 드는가. 다섯 칸의 합이 `processes` 다."""

    processes: int
    all_suspect: int
    all_agree: int
    all_other: int
    mixed: int  # ≈60 과 ≈1 이 함께 있다(그 밖이 끼어도)
    partly_other: int  # ≈60·≈1 가운데 하나와 그 밖


def process_consistency(frame: pd.DataFrame, process: str = "공정") -> ProcessConsistency:
    present = (
        pd.crosstab(_match_column(frame, process), frame[GROUP_COLUMN])
        .reindex(columns=list(RATIO_GROUPS), fill_value=0)
        .gt(0)
    )
    suspect = present[SUSPECT_GROUP]
    agree = present[AGREE_GROUP]
    other = present[OTHER_GROUP]
    return ProcessConsistency(
        processes=int(len(present)),
        all_suspect=int((suspect & ~agree & ~other).sum()),
        all_agree=int((agree & ~suspect & ~other).sum()),
        all_other=int((other & ~suspect & ~agree).sum()),
        mixed=int((suspect & agree).sum()),
        partly_other=int((other & (suspect ^ agree)).sum()),
    )


@dataclass(frozen=True)
class SplitCount:
    """≈60 과 ≈1 이 섞인 공정 가운데 그 속성이 둘을 가르는 공정 수.

    `splits` — 공정 안에서 속성 값마다 무리가 하나뿐이다. `trivial` — 그렇지만 값이 키마다 달라
    저절로 갈린 것이라 증거가 못 된다. `fails` — 한 값 안에 두 무리가 섞여 있다.
    """

    attribute: str
    splits: int
    fails: int
    trivial: int


def split_mixed_processes(
    frame: pd.DataFrame, attributes: Sequence[str], process: str = "공정"
) -> tuple[SplitCount, ...]:
    """≈60 과 ≈1 이 함께 있는 공정만 골라, 속성마다 두 무리를 가르는지 센다(그 밖 키는 뺀다)."""
    pair = frame.loc[frame[GROUP_COLUMN].isin((SUSPECT_GROUP, AGREE_GROUP))]
    owner = _match_column(pair, process)
    kinds = pair[GROUP_COLUMN].groupby(owner).nunique()
    mixed = pair.loc[owner.isin(set(kinds.index[kinds.gt(1)]))]
    results: list[SplitCount] = []
    for attribute in attributes:
        if attribute not in mixed.columns:
            continue
        cells = pd.DataFrame(
            {
                "공정": _match_column(mixed, process),
                "값": _match_column(mixed, attribute),
                "무리": mixed[GROUP_COLUMN],
            }
        )
        pure = cells.groupby(["공정", "값"])["무리"].nunique().eq(1).groupby(level="공정").all()
        values = cells.groupby("공정")["값"].nunique()
        size = cells.groupby("공정").size()
        trivial = pure & values.eq(size)
        results.append(
            SplitCount(
                attribute=attribute,
                splits=int((pure & ~trivial).sum()),
                fails=int((~pure).sum()),
                trivial=int(trivial.sum()),
            )
        )
    return tuple(results)


@dataclass(frozen=True)
class Quantiles:
    keys: int
    p5: float | None
    median: float | None
    p95: float | None


def group_spread(frame: pd.DataFrame, values: pd.Series) -> dict[str, Quantiles]:
    """무리마다 값의 p5·중앙·p95. `values` 는 `frame` 과 같은 인덱스다(빈 값은 뺀다)."""
    numeric = pd.to_numeric(values, errors="coerce").astype("float64")
    spread: dict[str, Quantiles] = {}
    for group in RATIO_GROUPS:
        part = numeric.loc[frame[GROUP_COLUMN].eq(group)].dropna()
        spread[group] = Quantiles(
            keys=int(len(part)),
            p5=_quantile(part, 0.05),
            median=_quantile(part, 0.5),
            p95=_quantile(part, 0.95),
        )
    return spread


def median_ratio(spread: dict[str, Quantiles]) -> float | None:
    """≈60 무리 중앙 ÷ ≈1 무리 중앙. 60 이나 1/60 근처면 그 인자가 단위째 다르다."""
    suspect = spread[SUSPECT_GROUP].median
    agree = spread[AGREE_GROUP].median
    if suspect is None or agree is None or agree == 0:
        return None
    return suspect / agree


@dataclass(frozen=True)
class ScalingCheck:
    """한 인자를 60 배로 고쳐 다시 계산한 결과(`scaling_check`)."""

    applicable: int  # 그 인자가 산식에 걸리는 ≈60 키
    fixed: int
    collateral: int


def scaling_check(
    frame: pd.DataFrame,
    keys: Sequence[str],
    applies: pd.Series | None = None,
    *,
    factor: float = SUSPECT_RATIO,
    tolerance: float = NEAR_TOLERANCE,
) -> ScalingCheck:
    """그 인자를 신규가 60 배가 되는 쪽으로 고쳐 다시 계산하면 ≈60 키가 몇이나 ≈1 이 되는가.

    소요대수 = 부하량 ÷ 대당 Capa 는 인자들의 곱·나눗셈이다. 그래서 **키 하나만 보면 어느 인자를
    고쳐도 똑같이 60 배가 맞는다** — 그것으로는 인자를 가를 수 없다. 가르는 것은 인자 값이 정해지는
    단위(`keys`)다. 인자 값 하나는 그 단위를 같이 쓰는 경로 키 모두에 걸리므로, 고침도 인자 값
    단위로 한다.

    - `fixed` — ≈1 키와 같이 쓰지 않는 인자 값만 고쳤을 때 ≈1 이 되는 ≈60 키.
    - `collateral` — ≈60 키가 쓰는 인자 값을 모두 고치면 함께 바뀌어 ≈1 을 벗어나는 ≈1 키.

    `fixed` 가 `applicable` 과 같고 `collateral` 이 0 이면 그 인자 하나로 60 배가 설명된다.
    `applies` 는 그 인자가 산식에 걸리는 키다(UPEH 는 Main, ST 는 MI 에만 걸린다). 걸리지 않는
    키는 고쳐도 값이 바뀌지 않는다.
    """
    if applies is None:
        reach = pd.Series(True, index=frame.index)
    else:
        reach = applies.reindex(frame.index, fill_value=False).astype(bool)
    group = frame[GROUP_COLUMN]
    suspect = group.eq(SUSPECT_GROUP) & reach
    agree = group.eq(AGREE_GROUP) & reach
    entity = _key_ids(frame, keys)
    touched = reach & entity.isin(set(entity.loc[suspect]))
    shared = entity.isin(set(entity.loc[agree]))
    legacy = pd.to_numeric(frame["기존값"], errors="coerce").astype("float64")
    fresh = pd.to_numeric(frame["신규값"], errors="coerce").astype("float64")

    def near_one(scaled: pd.Series) -> pd.Series:
        rescaled = fresh.where(~scaled, fresh * factor)
        return _near(legacy / rescaled, 1.0, tolerance)

    return ScalingCheck(
        applicable=int(suspect.sum()),
        fixed=int((suspect & near_one(touched & ~shared)).sum()),
        collateral=int((agree & ~near_one(touched)).sum()),
    )


@dataclass(frozen=True)
class FormulaInput:
    """소요대수 산식의 인자 하나 — 어느 표의 어느 칸이고, 값이 어느 단위로 정해지며, 어디에 걸리나.

    `keys` 는 인자 값이 정해지는 단위(`scaling_check` 가 공유를 판정한다), `join_keys` 는 값을
    읽어 오는 키다(비우면 `keys`). `bases`·`area` 가 비면 모든 키에 걸린다. `volume` 이면 업무
    물량이라 절대값을 찍지 않는다.
    """

    label: str
    table: str
    column: str
    keys: tuple[str, ...]
    join_keys: tuple[str, ...] = ()
    bases: tuple[str, ...] = ()
    area: str | None = None
    volume: bool = False

    @property
    def lookup_keys(self) -> tuple[str, ...]:
        return self.join_keys or self.keys


_PERFORMANCE_INPUT_KEYS = (*PERFORMANCE_KEYS, "소요기준")

# 산식(AGENTS.md 6장): 소요대수 = 부하량 ÷ 대당 Capa,
# 대당 Capa = 환산_UPEH × 24 × CAPA_RUN_RATE ÷ 편중률 × 모듈수 × RUN_DAY ÷ Lot 측정률 ÷ WF측정률,
# 환산_UPEH = UPEH(Main) 또는 60 ÷ ST(MI — ST 는 분 단위), CHIP·PKG 는 ÷ 1000.
# WF 부하량 = 생산수량 × 1000 × 구분_Chip ÷ EDS ÷ BE ÷ Net Die,
# CHIP 부하량 = 생산수량 × 구분_Chip ÷ BE, PKG 부하량 = 생산수량.
# Dummy 는 (1 − EDS) 가 더 걸려 수율이 곱으로만 들지 않는다.
FORMULA_INPUTS: tuple[FormulaInput, ...] = (
    FormulaInput(
        "부하량",
        RESULT_TABLE,
        "부하량",
        keys=tuple(LOAD_KEYS),
        join_keys=tuple(REQB_COLUMNS),
        volume=True,
    ),
    FormulaInput("구분_Chip", "RQ_CHIP_QTY", "구분_Chip", tuple(CHIP_KEYS), bases=("CHIP", "WF")),
    FormulaInput("Net Die", "RQ_CHIP_QTY", "Net Die", tuple(CHIP_KEYS), bases=("WF",)),
    FormulaInput("EDS_수율", "RQ_YLD", "EDS_수율", tuple(YIELD_KEYS), bases=("WF",)),
    FormulaInput("BE_수율", "RQ_YLD", "BE_수율", tuple(YIELD_KEYS), bases=("CHIP", "WF")),
    FormulaInput("UPEH", "RQ_UPEH", "UPEH", _PERFORMANCE_INPUT_KEYS, area="Main"),
    FormulaInput("ST", "RQ_UPEH", "ST", _PERFORMANCE_INPUT_KEYS, area="MI"),
    FormulaInput("CAPA_RUN_RATE", "RQ_RUN_RATE", "CAPA_RUN_RATE", tuple(RUN_RATE_KEYS)),
    FormulaInput("편중률", "RQ_VITAL", "편중률", tuple(VITAL_KEYS)),
    FormulaInput("모듈수", "RQ_MODULE", "모듈수", tuple(MODULE_KEYS)),
    FormulaInput("RUN_DAY", "RQ_RUN_DAY", "RUN_DAY", tuple(RUN_DAY_KEYS)),
    FormulaInput("Lot 측정률", "RQ_LOT_RATIO", "Lot 측정률", tuple(PERFORMANCE_KEYS)),
    FormulaInput("WF측정률", "RQ_WF_RATIO", "WF측정률", tuple(PERFORMANCE_KEYS)),
)


def attach_formula_inputs(
    frame: pd.DataFrame,
    required: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
    inputs: Sequence[FormulaInput] = FORMULA_INPUTS,
) -> pd.DataFrame:
    """키마다 산식 인자 값을 붙인다(칸 이름은 `label`). 표나 칸이 없으면 빈 칸이다.

    값은 계산이 받는 리비전 표 그대로다 — 계산이 빈 측정률 · 행 없음을 1.0 으로 메우는 것은 하지
    않는다.
    """
    result = frame.copy()
    for item in inputs:
        source = required if item.table == RESULT_TABLE else tables.get(item.table)
        needed = [*item.lookup_keys, item.column]
        if source is None or any(column not in source.columns for column in needed):
            result[item.label] = np.nan
            continue
        result[item.label] = _lookup(frame, source, item.lookup_keys, item.column)
    return result


def input_applies(frame: pd.DataFrame, item: FormulaInput) -> pd.Series:
    """그 인자가 산식에 걸리는 키."""
    reach = pd.Series(True, index=frame.index)
    if item.bases:
        bases = {basis.casefold() for basis in item.bases}
        reach &= _match_column(frame, "소요기준").isin(bases)
    if item.area is not None:
        reach &= _match_column(frame, "Area_Name").eq(item.area.casefold())
    return reach


def hourly_rate(frame: pd.DataFrame) -> pd.Series:
    """계산이 쓰는 환산_UPEH — Main 은 UPEH, MI 는 60 ÷ ST(ST 는 분 단위 — 정의), CHIP·PKG 는 ÷1000.

    `attach_formula_inputs` 가 붙인 `UPEH`·`ST` 칸을 대당 Capa 계산과 같은 식(`converted_upeh`)에
    넣는다. ST 가 0 이하인 키는 빈 값이다.
    """
    area = _match_column(frame, "Area_Name")
    upeh = pd.to_numeric(frame["UPEH"], errors="coerce").astype("float64")
    st = pd.to_numeric(frame["ST"], errors="coerce").astype("float64")
    return converted_upeh(
        upeh,
        st.where(st.gt(0)),
        main=area.eq("main"),
        mi=area.eq("mi"),
        per_kea=_match_column(frame, "소요기준").isin({"chip", "pkg"}),
    )


def time_agreement(frame: pd.DataFrame) -> pd.Series:
    """UPEH × ST ÷ 60 — 두 칸이 다 있는 키의 참고 대조.

    ST 가 정의(한 개당 분)대로 입력됐고 UPEH 가 같은 처리 속도를 적었으면 1 근처다. 벗어나면 원천
    입력이 정의와 다르다는 신호다 — 판정하지 않고 분포만 낸다.
    """
    upeh = pd.to_numeric(frame["UPEH"], errors="coerce").astype("float64")
    st = pd.to_numeric(frame["ST"], errors="coerce").astype("float64")
    return (upeh * st / ST_MINUTES_PER_HOUR).where(upeh.gt(0) & st.gt(0))


def folded_route_totals(
    frame: pd.DataFrame, route: pd.DataFrame, column: str, grain: Sequence[str]
) -> pd.Series:
    """원천 경로 행의 값을 기존 소요대수와 같은 규칙(`grain` 안에서 접고 경로 키로 합산)으로 붙인다.

    `일 필요` 처럼 기존 시스템이 경로 행마다 실어 보낸 중간값을 키 단위로 견줄 때 쓴다.
    """
    if column not in route.columns:
        return pd.Series(np.nan, index=frame.index, dtype="float64")
    grain_list = list(dict.fromkeys([*grain, *REQB_COLUMNS]))
    totals = _legacy_totals(route, column, grain_list, list(REQB_COLUMNS))
    return _lookup(frame, totals, REQB_COLUMNS, "기존값")


@dataclass(frozen=True)
class CategoryContrast:
    """원천 범주 컬럼 하나의 무리별 값 종류. 값 자체는 담지 않는다."""

    column: str
    distinct: dict[str, int]
    shared: int  # ≈60·≈1 둘 다에 있는 값 종류
    suspect_only: int  # ≈60 에만 있는 값 종류
    suspect_only_keys: int  # 그 값을 가진 ≈60 키
    agree_only: int  # ≈1 에만 있는 값 종류
    numeric_ratio: float | None  # 숫자로 읽히는 값의 무리 중앙 ≈60 ÷ ≈1


@dataclass(frozen=True)
class RouteLink:
    """무리를 단 경로 키와 원천 경로 행의 짝. 원천에만 있는 칸(기존 시스템의 값)을 키에 붙인다.

    `pairs` 는 (`_키`, `_원천`) — `frame` 인덱스와 `route` 인덱스다. 키 하나에 원천 행이 여럿일 수
    있다(Pack Code 가 다른 계획 줄).
    """

    frame: pd.DataFrame
    route: pd.DataFrame
    pairs: pd.DataFrame

    @classmethod
    def build(
        cls, frame: pd.DataFrame, route: pd.DataFrame, keys: Sequence[str] = tuple(REQB_COLUMNS)
    ) -> RouteLink:
        key_list = list(keys)
        left = pd.DataFrame({key: _match_column(frame, key) for key in key_list})
        left["_키"] = frame.index
        right = pd.DataFrame({key: _match_column(route, key) for key in key_list})
        right["_원천"] = route.index
        pairs = left.merge(right, on=key_list, how="inner").loc[:, ["_키", "_원천"]]
        return cls(frame=frame, route=route, pairs=pairs.reset_index(drop=True))

    def texts(self, column: str) -> pd.DataFrame:
        """(`_키`, `무리`, `값`) — 빈 값은 뺀다."""
        if column not in self.route.columns:
            return pd.DataFrame(columns=["_키", GROUP_COLUMN, "값"])
        values = self.route[column].astype("string").str.strip()
        texts = pd.DataFrame(
            {
                "_키": self.pairs["_키"].to_numpy(),
                GROUP_COLUMN: self.frame[GROUP_COLUMN].reindex(self.pairs["_키"]).to_numpy(),
                "값": values.reindex(self.pairs["_원천"]).to_numpy(),
            }
        )
        filled = texts["값"].astype("string").fillna("").ne("")
        return texts.loc[filled.astype(bool)].reset_index(drop=True)

    def numbers(self, column: str) -> pd.Series:
        """키마다 원천 값의 중앙(숫자로 읽히는 것만)."""
        texts = self.texts(column)
        numeric = pd.to_numeric(texts["값"], errors="coerce").astype("float64")
        per_key = numeric.groupby(texts["_키"]).median()
        return per_key.reindex(self.frame.index).astype("float64")

    def labels(self, column: str) -> pd.Series:
        """키마다 원천 값 — 하나뿐이면 그 값, 여럿이면 `MANY_VALUES`, 없으면 빈 칸."""
        texts = self.texts(column)
        grouped = texts.groupby("_키")["값"]
        single = grouped.first().where(grouped.nunique().eq(1), MANY_VALUES)
        return single.reindex(self.frame.index).astype("string")

    def contrast(self, column: str) -> CategoryContrast | None:
        """무리별 값 종류와 겹침. 컬럼이 없거나 값이 하나도 없으면 `None`."""
        texts = self.texts(column)
        if texts.empty:
            return None
        sets = {
            group: set(texts.loc[texts[GROUP_COLUMN].eq(group), "값"].dropna())
            for group in RATIO_GROUPS
        }
        suspect_only = sets[SUSPECT_GROUP] - sets[AGREE_GROUP]
        holders = texts.loc[
            texts[GROUP_COLUMN].eq(SUSPECT_GROUP) & texts["값"].isin(suspect_only), "_키"
        ]
        spread = group_spread(self.frame, self.numbers(column))
        return CategoryContrast(
            column=column,
            distinct={group: len(values) for group, values in sets.items()},
            shared=len(sets[SUSPECT_GROUP] & sets[AGREE_GROUP]),
            suspect_only=len(suspect_only),
            suspect_only_keys=int(holders.nunique()),
            agree_only=len(sets[AGREE_GROUP] - sets[SUSPECT_GROUP]),
            numeric_ratio=median_ratio(spread),
        )


# ---------------------------------------------------------------- Wafer `WF수(매)` 경로 값 가르기
#
# 사내 실데이터(리뷰 202610071831 8-2)에서 Wafer 대조 키 대부분이 `값 불일치` 였다 —
# 같은 계획 줄 × WF 구분 안에서도 경로(공정) 행마다 원천 `WF수(매)` 가 갈린다. 계획 줄 값이
# 아니라 경로 값이라 대조를 경로 단위로 다시 본다(2026-10-10 사용자 결정). **신규 계산에는
# 경로마다 갈리는 Wafer 값이 없다** — `required_equipment` 는 계획 줄(Pack Code 합산) × WF 구분의
# Wafer 부하량을 그 계획 줄의 모든 WF 경로에 같은 `부하량` 으로 붙이고, 측정률은 부하가 아니라
# 대당 Capa 의 분모로 들며, Step수·Side반영률은 산식에 없다. 그래서 아래 함수들은 원천 경로 값이
# 무엇으로 갈리는지를 값 없이 개수로 가른다.

# 칸 안의 값이 「한 값」인지 — (최대 − 최소) ≤ 이 비율 × 최대 절댓값. 곱·나눗셈 뒤의
# 반올림만 넘긴다.
ROUTE_SPLIT_TOLERANCE = TIGHT_TOLERANCE
# 계획 줄 × WF 구분 칸 안에서 경로 행마다 달라질 수 있는 칸. 계획 줄 키는 칸 안에서 한 값이라
# 넣지 않는다.
WAFER_ROUTE_ATTRIBUTES: tuple[str, ...] = (
    "소요기준",
    "Area_Name",
    "공정",
    "STEP_SEQ",
    "MCP_SEQ",
    "Step수",
    "Para",
)


@dataclass(frozen=True)
class RouteFactor:
    """경로 값을 가를 후보 하나 — 원천 경로 칸(여럿이면 곱).

    `additive` 면 경로 값과 같은 단위라 곱·나눗셈이 아니라 더하기·빼기로 견준다.
    """

    label: str
    columns: tuple[str, ...]
    additive: bool = False


WAFER_ROUTE_FACTORS: tuple[RouteFactor, ...] = (
    RouteFactor("Lot 측정률", ("Lot 측정률",)),
    RouteFactor("WF측정률", ("WF측정률",)),
    RouteFactor("Lot 측정률 × WF측정률", ("Lot 측정률", "WF측정률")),
    RouteFactor("Side반영률", ("Side반영률",)),
    RouteFactor("MCP_Chip_Ratio", ("MCP_Chip_Ratio",)),
    RouteFactor("CUM_수율", ("CUM_수율",)),
    RouteFactor("Step수", ("Step수",)),
    RouteFactor("Para", ("Para",)),
    RouteFactor("Shot수", ("Shot수",)),
)
# 기존 시스템이 경로마다 실어 보낸 **결과** 칸. 원천 경로 값에서 만들어졌을 수 있어(인과 방향을
# 모른다) 설명 후보와 따로 센다 — 그 칸으로 갈림이 풀려도 원인이 아니라 같이 움직인다는 뜻이다.
# `TEST WF수(매)` 는 경로 값과 같은 단위(매)라 빼기·더하기로 본다.
WAFER_ROUTE_RESULTS: tuple[RouteFactor, ...] = (
    RouteFactor("일 필요", ("일 필요",)),
    RouteFactor("TEST WF수(매)", ("TEST WF수(매)",), additive=True),
)


def route_factor_values(frame: pd.DataFrame, factor: RouteFactor) -> pd.Series:
    """행마다 후보 값 — 칸들의 곱. 칸이 없거나 숫자로 읽히지 않으면 빈 값이다.

    글자 칸(`Step수`·`Para`·`Shot수`)도 숫자로 읽히면 읽는다.
    """
    if any(column not in frame.columns for column in factor.columns):
        return pd.Series(np.nan, index=frame.index, dtype="float64")
    product = pd.Series(1.0, index=frame.index, dtype="float64")
    for column in factor.columns:
        product = product * pd.to_numeric(frame[column], errors="coerce").astype("float64")
    return product


@dataclass(frozen=True)
class RouteValueSpread:
    """계획 줄 × WF 구분 칸이 경로마다 갈리는 정도.

    `split` 은 `compare_metric` 이 `값 불일치` 로 떨어뜨리는 규칙(칸 안 고유값이 둘 이상) 그대로다.
    `route_split` 은 경로 행(Area_Name 있음)·양수 값만 남겨 `tolerance` 를 넘게 갈리는 칸이다 —
    아래 가르기(`split_route_cells`·`fold_route_cells`)가 보는 칸이다. 둘의 차는 계획 줄 행·0 값이
    만든 갈림이다.
    """

    cells: int
    split: int
    route_cells: int
    route_split: int


@dataclass(frozen=True)
class RouteCells:
    """경로 행·양수 값만 남긴 원천 행과 칸 번호·값. `split` 은 갈리는 칸 번호다."""

    frame: pd.DataFrame
    cell: pd.Series
    values: pd.Series
    split: frozenset[int]

    def split_rows(self) -> pd.Series:
        return self.cell.isin(self.split)


def _varies(values: pd.Series, cell: pd.Series, tolerance: float) -> pd.Series:
    """칸마다 값이 갈리나 — (최대 − 최소) > `tolerance` × 최대 절댓값. 인덱스는 칸 번호다."""
    grouped = values.groupby(cell)
    high = grouped.max()
    low = grouped.min()
    scale = pd.concat([high.abs(), low.abs()], axis=1).max(axis=1)
    return (high - low).gt(scale * tolerance)


def route_cells(
    core: pd.DataFrame,
    value_column: str,
    grain: Sequence[str],
    *,
    tolerance: float = ROUTE_SPLIT_TOLERANCE,
) -> tuple[RouteValueSpread, RouteCells]:
    """기존 값이 한 번만 실린다고 본 칸(`grain`, 보통 `legacy_grain`)이 경로마다 갈리는지 센다.

    행 번호를 새로 매긴다 — 인덱스가 겹친 프레임이 와도 행끼리 섞이지 않는다.
    """
    core = core.reset_index(drop=True)
    values = pd.to_numeric(core[value_column], errors="coerce").astype("float64")
    present = core.loc[values.notna()]
    cell_all = _key_ids(present, grain)
    distinct = values.loc[present.index].groupby(cell_all).nunique()
    area = present["Area_Name"].astype("string").str.strip().fillna("")
    route_mask = area.ne("") & values.loc[present.index].gt(0)
    route = present.loc[route_mask]
    cell = cell_all.loc[route.index]
    route_values = values.loc[route.index]
    varies = _varies(route_values, cell, tolerance)
    split = frozenset(int(index) for index in varies.index[varies])
    spread = RouteValueSpread(
        cells=int(len(distinct)),
        split=int(distinct.gt(1).sum()),
        route_cells=int(cell.nunique()),
        route_split=len(split),
    )
    return spread, RouteCells(frame=route, cell=cell, values=route_values, split=split)


def split_route_cells(
    cells: RouteCells,
    attributes: Sequence[str] = WAFER_ROUTE_ATTRIBUTES,
    *,
    tolerance: float = ROUTE_SPLIT_TOLERANCE,
) -> tuple[SplitCount, ...]:
    """갈리는 칸마다 그 속성 값 안에서 경로 값이 한 값인지 센다(`SplitCount` 와 같은 세 칸).

    `splits` — 칸 안에서 속성 값마다 한 값이다. `trivial` — 그렇지만 속성 값이 행마다 달라 저절로
    그렇게 된 것이라 증거가 못 된다. `fails` — 한 속성 값 안에서도 갈린다.
    """
    rows = cells.split_rows()
    frame = cells.frame.loc[rows]
    cell = cells.cell.loc[rows]
    values = cells.values.loc[rows]
    results: list[SplitCount] = []
    for attribute in attributes:
        if attribute not in frame.columns:
            continue
        pair = pd.DataFrame(
            {"칸": cell.to_numpy(), "값": _match_column(frame, attribute).to_numpy()},
            index=frame.index,
        )
        sub_cell = pair.groupby(["칸", "값"], sort=False).ngroup()
        owner = pair["칸"].groupby(sub_cell).first()
        pure = (~_varies(values, sub_cell, tolerance)).groupby(owner).all()
        distinct = pair.groupby("칸")["값"].nunique().reindex(pure.index)
        size = pair.groupby("칸").size().reindex(pure.index)
        trivial = pure & distinct.eq(size)
        results.append(
            SplitCount(
                attribute=attribute,
                splits=int((pure & ~trivial).sum()),
                fails=int((~pure).sum()),
                trivial=int(trivial.sum()),
            )
        )
    return tuple(results)


@dataclass(frozen=True)
class FactorFold:
    """갈리는 칸이 후보를 나누거나 곱하면 한 값이 되는가. 값은 담지 않는다.

    `testable` — 갈리는 칸 가운데 모든 행에 후보 값(양수)이 있는 칸. `constant` — 그 가운데
    후보가 칸 안에서 한 값이라 후보로는 가를 수 없는 칸. `divided` 가 `testable − constant` 에
    가까우면 원천 경로 값 = 계획 줄 값 × 후보다(후보의 단위·배율과 무관 — 칸 안의 비만 본다).
    """

    label: str
    testable: int
    constant: int
    divided: int
    multiplied: int


def fold_route_cells(
    cells: RouteCells,
    factor: pd.Series,
    *,
    label: str,
    tolerance: float = ROUTE_SPLIT_TOLERANCE,
) -> FactorFold:
    """`factor` 는 `cells.frame` 과 같은 인덱스의 후보 값이다(`route_factor_values`)."""
    rows = cells.split_rows()
    cell = cells.cell.loc[rows]
    values = cells.values.loc[rows]
    candidate = factor.reindex(cell.index).astype("float64")
    complete = candidate.gt(0).groupby(cell).all()
    testable = cell.isin(set(complete.index[complete]))
    cell = cell.loc[testable]
    values = values.loc[testable]
    candidate = candidate.loc[testable]
    return FactorFold(
        label=label,
        testable=int(cell.nunique()),
        constant=int((~_varies(candidate, cell, tolerance)).sum()),
        divided=int((~_varies(values / candidate, cell, tolerance)).sum()),
        multiplied=int((~_varies(values * candidate, cell, tolerance)).sum()),
    )


@dataclass(frozen=True)
class ResultFold:
    """결과 칸(`WAFER_ROUTE_RESULTS`) 하나로 갈리는 칸이 한 값이 되는가. 값은 담지 않는다.

    `equal` — 모든 행에서 그 칸이 경로 값과 같은 칸. 그 칸이 곧 경로 값이라 아무것도 설명하지
    않으므로 `inverse`(÷, 같은 단위면 −)·`forward`(×, 같은 단위면 +) 에서 뺀다.
    """

    label: str
    additive: bool
    testable: int
    constant: int
    equal: int
    inverse: int
    forward: int


def fold_route_result(
    cells: RouteCells, factor: RouteFactor, *, tolerance: float = ROUTE_SPLIT_TOLERANCE
) -> ResultFold:
    """모든 행에 그 칸 값이 있는 갈리는 칸만 본다(곱 칸은 양수, 같은 단위 칸은 0 도 된다)."""
    rows = cells.split_rows()
    cell = cells.cell.loc[rows]
    values = cells.values.loc[rows]
    candidate = route_factor_values(cells.frame.loc[rows], factor)
    usable = candidate.notna() if factor.additive else candidate.gt(0)
    complete = usable.groupby(cell).all()
    keep = cell.isin(set(complete.index[complete]))
    cell = cell.loc[keep]
    values = values.loc[keep]
    candidate = candidate.loc[keep]
    equal = (values - candidate).abs().le(values.abs() * tolerance).groupby(cell).all()
    if factor.additive:
        inverse, forward = values - candidate, values + candidate
    else:
        inverse, forward = values / candidate, values * candidate
    return ResultFold(
        label=factor.label,
        additive=factor.additive,
        testable=int(cell.nunique()),
        constant=int((~_varies(candidate, cell, tolerance)).sum()),
        equal=int(equal.sum()),
        inverse=int((~_varies(inverse, cell, tolerance) & ~equal).sum()),
        forward=int((~_varies(forward, cell, tolerance) & ~equal).sum()),
    )


def measured_wafer_load(required: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> pd.Series:
    """`부하량 × Lot 측정률 × WF측정률` — 소요대수가 실제로 나누는 부하.

    측정률은 부하가 아니라 대당 Capa 의 분모로 들지만, 곱으로 옮기면 이 값이 된다.

    측정률이 비었거나 행이 없으면 계산과 같이 1.0 이고, 값 0 이면 그 경로 소요가 0 이라 이 값도
    0 이다(`unit_capacity.zero_measured`). 음수 행은 계산이 이미 뺐다.
    """
    measured = [item for item in FORMULA_INPUTS if item.label in {"Lot 측정률", "WF측정률"}]
    inputs = attach_formula_inputs(required, required, tables, measured)
    load = pd.to_numeric(required["부하량"], errors="coerce").astype("float64")
    for item in measured:
        ratio = pd.to_numeric(inputs[item.label], errors="coerce").astype("float64")
        load = load * ratio.where(ratio.ge(0), 1.0)
    return load


@dataclass(frozen=True)
class FactorAgreement:
    """경로 키마다 기존 ÷ 신규가 후보를 따라가는가. 값은 담지 않는다.

    `keys` — 비율과 후보 값(양수)이 다 있는 키. `off_one` — 그 가운데 후보가 1 이 아닌 키(1 인 키는
    따라가는지 가를 수 없다). 그 키들을 기존 ÷ 신규가 후보(`near_factor`)·1 ÷ 후보(`near_inverse`)·1
    (`near_one` — 후보와 무관)에 붙는지 센다. 셋 모두 `tolerance` 안이다.
    """

    label: str
    keys: int
    off_one: int
    near_factor: int
    near_inverse: int
    near_one: int


def factor_agreement(
    frame: pd.DataFrame,
    factor: pd.Series,
    *,
    label: str,
    tolerance: float = TIGHT_TOLERANCE,
) -> FactorAgreement:
    """`frame` 은 `ratio_groups(...).frame`(비율 칸이 있다), `factor` 는 같은 인덱스의 키별
    후보 값이다."""
    ratio = pd.to_numeric(frame[RATIO_COLUMN], errors="coerce").astype("float64")
    candidate = factor.reindex(frame.index).astype("float64")
    usable = ratio.gt(0) & candidate.gt(0)
    off = usable & ~_near(candidate, 1.0, tolerance)
    return FactorAgreement(
        label=label,
        keys=int(usable.sum()),
        off_one=int(off.sum()),
        near_factor=int((off & _near(ratio / candidate, 1.0, tolerance)).sum()),
        near_inverse=int((off & _near(ratio * candidate, 1.0, tolerance)).sum()),
        near_one=int((off & _near(ratio, 1.0, tolerance)).sum()),
    )


def route_factor_by_key(link: RouteLink, factor: RouteFactor) -> pd.Series:
    """키마다 후보 값 — 짝지은 원천 경로 행의 후보 값 중앙(`RouteLink.numbers` 와 같은 규칙)."""
    column = "_후보"
    route = link.route.assign(**{column: route_factor_values(link.route, factor)})
    return RouteLink(frame=link.frame, route=route, pairs=link.pairs).numbers(column)


# ---------------------------------------------------------------- 계획 행으로 접음
#
# 원천 Wafer `WF수(매)` 는 계획 줄 × WF 구분 칸 안에서도 경로 행마다 갈려 정식 대조가 그 칸을
# `값 불일치` 로 떨어뜨린다(위 「Wafer 경로 값 가르기」). 이 갈래는 그 칸의 값을 **계획 행에서만**
# 읽는다 — 계획 행(`계획기초정보여부 = Y`)이면서 공정이 빈 행이다(2026-11-22 사용자 요청). 넘기는
# 행만 다르고 접기 · 대조 · 요약은 `compare_metric` · `summarize_comparison` 그대로다. 정식 대조
# (`COMPARISONS`)와 `_legacy_totals` 는 바꾸지 않는다 — 소요대수 대조가 같은 접기를 쓴다.

PLAN_FLAG_COLUMN = "계획기초정보여부"
PROCESS_COLUMN = "공정"
AREA_COLUMN = "Area_Name"

# 「계획 행으로 접음」 갈래의 지표. 정식 대조의 Wafer 와 같은 기존 컬럼이고, 결과를 한 CSV 에 모아도
# 정식 대조 행과 섞이지 않게 이름만 다르다.
PLAN_ROW_METRIC = LegacyMetric(label="Wafer 부하량 (매) · 계획 행", legacy_column="WF수(매)")


def _blank_process(frame: pd.DataFrame) -> pd.Series:
    """공정이 빈(NULL · 빈 글자 · 공백뿐) 행."""
    return match_key(frame[PROCESS_COLUMN]).eq("").astype(bool)


def plan_row_frame(core: pd.DataFrame) -> pd.DataFrame:
    """「계획 행으로 접음」 갈래가 기존 값을 읽는 행 — 계획 행(`plan_row_mask`)이면서 공정이 빈 행.

    `core` 는 `compare_metric` 과 같은 파생 프레임이다. 계획 행인데 공정이 든 행은 넣지 않고
    `plan_row_diagnostics` 가 센다. 행 번호(index)는 그대로 둔다.
    """
    require_columns(core, [PLAN_FLAG_COLUMN, PROCESS_COLUMN], "Core Data")
    return core.loc[plan_row_mask(core) & _blank_process(core)].copy()


@dataclass(frozen=True)
class PlanRowDiagnostics:
    """「계획 행으로 접음」 갈래의 진단. 수만 담는다 — 값 · 공정 이름은 담지 않는다.

    행 수 셋은 넘겨받은 행 전체에서 센다.

    - `plan_rows` — 접는 행(계획 행이면서 공정이 빈 행).
    - `flagged_with_process` — 계획 행인데 공정이 든 행. 접지 않는다.
    - `blank_process_unflagged` — 공정이 빈데 계획 행이 아닌 행.

    칸 수 넷은 기존 값이 있는 행만 `grain`(기본 `legacy_grain`)으로 묶어 센다. 묶는 꼴은 정식 대조의
    접기(`_legacy_totals`)와 같다.

    - `cells` — 값이 있는 칸.
    - `cells_without_plan_row` — 값이 있는 접는 행이 없는 칸. 이 갈래는 그 칸의 기존 값을 읽지
      않는다. 대조 키(`compare_metric` 의 `keys`) 하나에 든 칸이 모두 이렇다면 그 키는 기존값이
      없어 「신규에만 있음」 이 되고(키가 `grain` 과 같으면 늘 이쪽), 같은 키의 다른 칸에 접는
      행이 있으면(기본 `COMPARISON_KEYS` 는 계획 줄 여럿을 한 키로 묶는다) 이 칸의 값만 합에서
      빠져 `차이` · 「허용 초과」 로 나타난다.
    - `cells_with_many_plan_values` — 접는 행의 값이 둘 이상인 칸(같은 값인지는 정식 대조처럼 정확히
      본다). 이 갈래에서도 `값 불일치` 가 된다.
    - `cells_split_in_one_process` — 접는 행의 값이 하나인 칸 가운데, 그 값과 갈리는 계획 행 밖 경로
      행이 있고 그 행들이 모두 한 공정인 칸. 보는 행 · 허용은 경로 값 가르기(`route_cells`)와 같다
      — `Area_Name` 이 있고 값이 양수인 행만 보고(0 행 · 경로 아닌 행은 갈림으로 치지 않는다),
      「갈린다」 는 |차| > `tolerance` × (두 값 가운데 큰 절댓값)이라 곱 · 나눗셈 뒤의 반올림은
      갈림이 아니다.
    """

    plan_rows: int
    flagged_with_process: int
    blank_process_unflagged: int
    cells: int
    cells_without_plan_row: int
    cells_with_many_plan_values: int
    cells_split_in_one_process: int


def plan_row_diagnostics(
    core: pd.DataFrame,
    value_column: str = PLAN_ROW_METRIC.legacy_column,
    grain: Sequence[str] | None = None,
    *,
    contract: CoreDataContract | None = None,
    tolerance: float = ROUTE_SPLIT_TOLERANCE,
) -> PlanRowDiagnostics:
    """`plan_row_frame` 이 무엇을 넣고 뺐는지를 개수로 센다(`PlanRowDiagnostics`)."""
    grain_list = list(
        dict.fromkeys(
            grain if grain is not None else legacy_grain(contract or load_core_data_contract())
        )
    )
    require_columns(
        core,
        [*grain_list, PLAN_FLAG_COLUMN, PROCESS_COLUMN, AREA_COLUMN, value_column],
        "Core Data",
    )
    frame = core.reset_index(drop=True)
    flagged = plan_row_mask(frame)
    blank = _blank_process(frame)
    folded = flagged & blank

    prepared = _normalized(frame, grain_list, value_column)
    cell = prepared.groupby(grain_list, sort=False, dropna=False).ngroup()
    values = prepared[value_column].astype("float64")
    in_plan = folded.loc[prepared.index]

    plan_values = values.loc[in_plan].groupby(cell.loc[in_plan])
    many = plan_values.nunique().gt(1)
    single = plan_values.first().loc[~many]

    route = match_key(frame.loc[prepared.index, AREA_COLUMN]).ne("")
    outside = ~in_plan & route & values.gt(0)
    reference = cell.loc[outside].map(single).astype("float64")
    others = values.loc[outside]
    scale = pd.concat([reference.abs(), others.abs()], axis=1).max(axis=1)
    differs = reference.notna() & (others - reference).abs().gt(scale * tolerance)
    owners = match_key(frame.loc[differs.index[differs], PROCESS_COLUMN])
    by_cell = owners.groupby(cell.loc[owners.index])
    one_process = by_cell.nunique().eq(1) & by_cell.first().ne("")

    return PlanRowDiagnostics(
        plan_rows=int(folded.sum()),
        flagged_with_process=int((flagged & ~blank).sum()),
        blank_process_unflagged=int((blank & ~flagged).sum()),
        cells=int(cell.nunique()),
        cells_without_plan_row=int(cell.nunique() - len(plan_values)),
        cells_with_many_plan_values=int(many.sum()),
        cells_split_in_one_process=int(one_process.sum()),
    )


# ------------------------------------------------------------- 정보 줄(8-2Z · 8-2C3 · 8-2P2)
#
# 사내 확인 스크립트 8장의 정보 칸 — 수 · 몫만 내고 판정 · 기대는 없다. 이름은 계약 어휘(`WF 구분` ·
# `Area_Name`)만 담고 그 밖의 값은 빈 글(「그 밖」)로 접는다.

# 측정률 칸 상태 — 값 0 · 행은 있는데 빈 값 · 그 키의 행 없음 · 양수 · 음수(계산이 이미 빼는 행).
RATIO_STATES: tuple[str, ...] = ("zero", "blank", "missing", "positive", "negative")
# 측정률 두 표(이름 · 값 칸) — 산식 인자 `FORMULA_INPUTS` 와 같은 표 · 칸이다.
LOT_RATIO_SOURCE = ("RQ_LOT_RATIO", "Lot 측정률")
WF_RATIO_SOURCE = ("RQ_WF_RATIO", "WF측정률")
AREA_LABELS: Mapping[str, str] = {"main": "Main", "mi": "MI"}
VOLUME_COLUMN = "생산수량"
# 계획 행이 아닌 행의 `계획기초정보여부` 갈래(원천 사전 조사 C11 과 같은 가름 — 앞뒤 공백 · 대소문자
# 무시, 계획 행 `Y` 는 이미 빠졌다).
PLAN_FLAG_KINDS: tuple[str, ...] = ("N", "빈칸", "다른표기")


def _zero_based_rows(comparison: pd.DataFrame) -> pd.Series:
    """`summarize_comparison` 의 「기존 0·신규 있음」 과 같은 키 — 맞대진 키 가운데 기존이 0 이라
    차이율이 없고 차이가 0 이 아닌 것."""
    conflicting = comparison["값 불일치"].astype(bool)
    present = comparison["기존값"].notna() & comparison["신규값"].notna()
    no_rate = pd.to_numeric(comparison["차이율"], errors="coerce").isna()
    moved = pd.to_numeric(comparison["차이"], errors="coerce").ne(0)
    return (present & ~conflicting & no_rate & moved).fillna(False).astype(bool)


def _ratio_states(frame: pd.DataFrame, table: pd.DataFrame | None, column: str) -> pd.Series:
    """키마다 측정률 칸 상태(`RATIO_STATES`) — `PERFORMANCE_KEYS` 로 그 표를 읽는다. 표 · 칸이
    없으면 모두 「행 없음」. 맞대기(`match_key`)로 키가 겹치면 첫 행의 상태다 — 첫 행이 빈 값이면
    「빈 값」 이다(첫 비지 않은 값을 쓰는 `_lookup` 과 다르다. 계산은 글자 그대로 붙여 겹친 키를
    받지 않는다)."""
    keys = list(PERFORMANCE_KEYS)
    if frame.empty:
        return pd.Series([], index=frame.index, dtype="object")
    if table is None or any(key not in table.columns for key in [*keys, column]):
        return pd.Series("missing", index=frame.index, dtype="object")
    left = pd.DataFrame({key: _match_column(frame, key) for key in keys})
    right = pd.DataFrame({key: _match_column(table, key) for key in keys})
    right["_값"] = pd.to_numeric(table[column], errors="coerce").to_numpy(dtype="float64")
    right["_있음"] = True
    right = right.drop_duplicates(keys, keep="first")
    merged = left.merge(right, on=keys, how="left", validate="many_to_one")
    value = merged["_값"].astype("float64")
    present = merged["_있음"].eq(True).to_numpy()
    states = np.select(
        [~present, value.isna().to_numpy(), value.eq(0).to_numpy(), value.gt(0).to_numpy()],
        ["missing", "blank", "zero", "positive"],
        default="negative",
    )
    return pd.Series(states, index=frame.index, dtype="object")


def _contract_names(values: pd.Series, names: Sequence[str]) -> pd.Series:
    """맞대기 값(`match_key`)을 계약 어휘 이름으로 — 어휘 밖은 빈 글."""
    known = {name.casefold(): name for name in names}
    return values.map(known).fillna("").astype("object")


@dataclass(frozen=True)
class ZeroLegacyGroup:
    """「기존 0·신규 있음」 키 한 무리 — 측정률 상태 둘 × Area(`Main` · `MI` · 빈 글 — 그 밖) ×
    `WF 구분`(계약 어휘 이름 · 빈 글 — 그 밖). `share` 는 그 무리 신규 합 ÷ 대조 신규 전체 합."""

    lot: str
    wf: str
    area: str
    division: str
    keys: int
    share: float | None


@dataclass(frozen=True)
class ZeroLegacySplit:
    """소요대수 경로 키 대조의 「기존 0·신규 있음」 키 가름(요약 `8-2Z`).

    - `keys` · `share` — 그 키 수와 그 키 신규 합 ÷ 대조 신규 전체 합(한쪽에만 · 값 불일치 키의
      신규도 든다 — 신규 합이 0 이면 None).
    - `lot` · `wf` — 측정률 상태(`RATIO_STATES` 차례)별 키 수.
    - `groups` — 무리마다(키 많은 차례, 같으면 상태 · Area · WF 구분 차례).
    - `other_divisions` — 계약 어휘 밖 `WF 구분` 의 종류 수(이름은 담지 않는다).
    """

    keys: int
    share: float | None
    lot: tuple[tuple[str, int], ...]
    wf: tuple[tuple[str, int], ...]
    groups: tuple[ZeroLegacyGroup, ...]
    other_divisions: int


def zero_legacy_split(
    comparison: pd.DataFrame,
    tables: Mapping[str, pd.DataFrame],
    divisions: Sequence[str],
) -> ZeroLegacySplit:
    """`comparison` 은 소요대수를 경로 키(`REQB_COLUMNS`)로 맞댄 `compare_metric` 결과, `tables` 는
    계산이 받는 리비전 표(측정률 두 표를 읽는다 — 계산이 빈 값 · 행 없음을 1.0 으로 메우기 전 값),
    `divisions` 는 이름을 담아도 되는 `WF 구분` 계약 어휘다."""
    zero = _zero_based_rows(comparison)
    frame = comparison.loc[zero]
    fresh_all = float(pd.to_numeric(comparison["신규값"], errors="coerce").fillna(0.0).sum())
    fresh = pd.to_numeric(frame["신규값"], errors="coerce").fillna(0.0).astype("float64")

    def share(values: pd.Series) -> float | None:
        return float(values.sum()) / fresh_all if fresh_all else None

    lot_table, lot_column = LOT_RATIO_SOURCE
    wf_table, wf_column = WF_RATIO_SOURCE
    lot = _ratio_states(frame, tables.get(lot_table), lot_column)
    wf = _ratio_states(frame, tables.get(wf_table), wf_column)
    area = _contract_names(_match_column(frame, "Area_Name"), list(AREA_LABELS.values()))
    raw_division = _match_column(frame, "WF 구분")
    division = _contract_names(raw_division, divisions)
    others = raw_division.loc[division.eq("")].nunique()
    parts = pd.DataFrame({"lot": lot, "wf": wf, "area": area, "division": division, "fresh": fresh})
    order = {state: index for index, state in enumerate(RATIO_STATES)}
    groups = [
        ZeroLegacyGroup(
            lot=str(lot_state),
            wf=str(wf_state),
            area=str(area_name),
            division=str(division_name),
            keys=int(len(part)),
            share=share(part["fresh"]),
        )
        for (lot_state, wf_state, area_name, division_name), part in parts.groupby(
            ["lot", "wf", "area", "division"], sort=False
        )
    ]
    groups.sort(
        key=lambda group: (
            -group.keys,
            order[group.lot],
            order[group.wf],
            group.area == "",
            group.area,
            group.division == "",
            group.division,
        )
    )
    return ZeroLegacySplit(
        keys=int(zero.sum()),
        share=share(fresh),
        lot=tuple((state, int(lot.eq(state).sum())) for state in RATIO_STATES),
        wf=tuple((state, int(wf.eq(state).sum())) for state in RATIO_STATES),
        groups=tuple(groups),
        other_divisions=int(others),
    )


@dataclass(frozen=True)
class ChipTailMix:
    """Chip 대조 꼬리 키(차이율 > `CHIP_TAIL_RATE` — `chip_outlier_shape` 와 같은 키)의 덧칸(요약
    `8-2C3`).

    - `divisions` — `WF 구분` 계약 어휘 이름(있는 것만, 어휘 차례)별 꼬리 키 수. 어휘 밖은 `other`
      (키 수)와 `other_kinds`(종류 수 — 이름은 담지 않는다).
    - `eds_ratio` — 기존 ÷ 신규 가 (1 − EDS) ÷ EDS 의 ±`tolerance` 안인 꼬리 키(Dummy 식이 걸린
      모양). `RQ_YLD` 가 없으면 None. EDS 가 0 초과 1 미만이고 신규가 양수인 키만 견준다.
    - `eds_unusable` — `eds_ratio` 가 견주지 못한 꼬리 키(EDS 를 읽지 못함 · EDS 가 0 이하 · 1
      이상 · 신규가 양수가 아님 — 요약 `8-2C5`). `eds_ratio` 는 이 키를 분모에만 센다.
      `eds_missing` 은 그 가운데 EDS 를 읽지 못한 키(`RQ_YLD` 에 같은 `YIELD_KEYS` 행이 없거나
      `EDS_수율` 이 빈 키)다 — 계산이 수율 행이 없거나 빈 계획 행을 빼므로 맞대진 꼬리 키에서는
      보통 0 이다. 둘 다 `RQ_YLD` 가 없으면 None.
    - `custom_split` — 같은 월 × 제품 × Stack × `WF 구분`(`COMPARISON_KEYS` 에서 `CUSTOM` 만 뺀
      것)에 맞대진 `CUSTOM` 이 둘 이상인 꼬리 키(한 제품이 부품으로 갈린 꼴). `without_custom_split`
      이 그 키를 뺀 수다.
    """

    tail: int
    divisions: tuple[tuple[str, int], ...]
    other: int
    other_kinds: int
    eds_ratio: int | None
    eds_unusable: int | None
    eds_missing: int | None
    custom_split: int

    @property
    def without_custom_split(self) -> int:
        return self.tail - self.custom_split


def chip_tail_mix(
    chip_comparison: pd.DataFrame,
    tables: Mapping[str, pd.DataFrame],
    divisions: Sequence[str],
    *,
    threshold: float = CHIP_TAIL_RATE,
    tolerance: float = TIGHT_TOLERANCE,
) -> ChipTailMix:
    """`chip_comparison` 은 Chip 대조(계획 줄 키 — `COMPARISONS` 의 Chip), `tables` 는 리비전 표
    (`RQ_YLD` 의 `EDS_수율` 을 `YIELD_KEYS` 로 읽는다), `divisions` 는 `WF 구분` 계약 어휘다."""
    matched = _matched_rows(chip_comparison)
    tail = _chip_tail(chip_comparison, threshold)

    raw_division = _match_column(tail, "WF 구분")
    named = _contract_names(raw_division, divisions)
    counted = named.loc[named.ne("")].value_counts()
    shown = tuple((name, int(counted[name])) for name in divisions if name in counted.index)

    yields = tables.get("RQ_YLD")
    eds_ratio: int | None = None
    eds_unusable: int | None = None
    eds_missing: int | None = None
    if yields is not None and all(column in yields.columns for column in [*YIELD_KEYS, "EDS_수율"]):
        eds = _lookup(tail, yields, YIELD_KEYS, "EDS_수율")
        legacy = pd.to_numeric(tail["기존값"], errors="coerce").astype("float64")
        fresh = pd.to_numeric(tail["신규값"], errors="coerce").astype("float64")
        usable = eds.gt(0) & eds.lt(1) & fresh.gt(0)
        target = ((1.0 - eds) / eds).where(usable)
        ratio = (legacy / fresh).where(usable)
        near = ((ratio / target) - 1.0).abs().le(tolerance)
        eds_ratio = int((near & usable).fillna(False).sum())
        eds_unusable = int(len(tail) - usable.fillna(False).sum())
        eds_missing = int(eds.isna().sum())

    # `Capa Code` 하나는 `CUSTOM` 하나라(등록이 막는다) 계획 줄 키로 묶으면 갈림이 늘 0 이다 — 대조
    # 키(월 × 제품 × Stack × `WF 구분`)로 묶어 한 제품이 부품으로 갈린 꼴을 본다.
    line_keys = [key for key in COMPARISON_KEYS if key != CUSTOM_COLUMN]
    line = _key_tags(
        pd.DataFrame({key: _match_column(matched, key) for key in line_keys}), line_keys
    )
    customs = _match_column(matched, CUSTOM_COLUMN)
    per_line = customs.groupby(line, sort=False).nunique()
    split = line.loc[tail.index].map(per_line).fillna(0).gt(1)
    return ChipTailMix(
        tail=int(len(tail)),
        divisions=shown,
        other=int(named.eq("").sum()),
        other_kinds=int(raw_division.loc[named.eq("")].nunique()),
        eds_ratio=eds_ratio,
        eds_unusable=eds_unusable,
        eds_missing=eds_missing,
        custom_split=int(split.sum()),
    )


def _chip_tail(chip_comparison: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Chip 대조의 꼬리 키 — 맞대진 키(`_matched_rows`) 가운데 차이율이 `threshold` 를 넘는 행."""
    matched = _matched_rows(chip_comparison)
    rate = pd.to_numeric(matched["차이율"], errors="coerce").astype("float64")
    return matched.loc[rate.gt(threshold).fillna(False)]


def chip_tail_keys_with(
    core: pd.DataFrame,
    chip_comparison: pd.DataFrame,
    rows: pd.Series,
    contract: CoreDataContract | None = None,
    *,
    threshold: float = CHIP_TAIL_RATE,
) -> int:
    """Chip 꼬리 키(`chip_tail_mix` 와 같은 키) 가운데 `rows` 가 참인 파생 행을 하나라도 가진 키 수.

    `core` 는 `compare_metric` 에 넘긴 파생 프레임, `rows` 는 그 행 차례대로의 참 · 거짓이다.
    키는 계획 줄 키(`plan_line_keys`)로 대조 결과의 키 칸과 같은 꼴(`_normalized_keys`)에 맞댄다 —
    `chip_outlier_shape` 가 기존 칸을 꼬리 키에 잇는 것과 같다. 요약 `8-2C5` 의 `못봄` 칸이 쓴다.
    """
    keys = plan_line_keys(contract or load_core_data_contract())
    marked = core.loc[rows.to_numpy(dtype=bool)]
    if marked.empty:
        return 0
    found = set(_key_tags(_normalized_keys(marked, keys), keys))
    tail = _chip_tail(chip_comparison, threshold)
    return int(_key_tags(tail, keys).isin(found).sum())


@dataclass(frozen=True)
class BlankProcessVolume:
    """공정이 빈데 계획 행이 아닌 행(`PlanRowDiagnostics.blank_process_unflagged` 와 같은 행 — 요약
    `8-2P2`). 그 가운데 `생산수량` 이 0 보다 큰 행(`producing`)과 그 행의 `계획기초정보여부`
    갈래(`PLAN_FLAG_KINDS` 차례 — 빈 값 · 공백뿐은 `빈칸`, `N` 밖의 글자는 `다른표기`)."""

    rows: int
    producing: int
    flags: tuple[tuple[str, int], ...]

    @property
    def share(self) -> float | None:
        return self.producing / self.rows if self.rows else None


def blank_process_volume(core: pd.DataFrame) -> BlankProcessVolume:
    """`core` 는 파생 프레임이다(`plan_row_diagnostics` 와 같은 행 집합)."""
    require_columns(core, [PLAN_FLAG_COLUMN, PROCESS_COLUMN, VOLUME_COLUMN], "Core Data")
    unflagged = _blank_process(core) & ~plan_row_mask(core)
    volume = pd.to_numeric(core[VOLUME_COLUMN], errors="coerce")
    producing = unflagged & volume.gt(0).fillna(False).astype(bool)
    flags = core.loc[producing, PLAN_FLAG_COLUMN].astype("string").str.strip().str.upper()
    text = flags.fillna("").to_numpy(dtype="object")
    kinds = np.where(text == "", "빈칸", np.where(text == "N", "N", "다른표기"))
    counted = pd.Series(kinds, dtype="object").value_counts()
    return BlankProcessVolume(
        rows=int(unflagged.sum()),
        producing=int(producing.sum()),
        flags=tuple((kind, int(counted.get(kind, 0))) for kind in PLAN_FLAG_KINDS),
    )


def _near(values: pd.Series, target: float, tolerance: float) -> pd.Series:
    return ((values / target) - 1.0).abs().le(tolerance).fillna(False).astype(bool)


def _match_column(frame: pd.DataFrame, column: str) -> pd.Series:
    """맞대기 전용 값 — 월은 정수, 소요기준은 `normalize_demand_basis` 를 거쳐 `match_key`."""
    values = frame[column]
    if column == "생산계획년월":
        values = pd.to_numeric(values, errors="coerce").astype("Int64")
    elif column == "소요기준":
        values = normalize_demand_basis(values)
    return match_key(values)


def _key_ids(frame: pd.DataFrame, keys: Sequence[str]) -> pd.Series:
    """`keys` 조합마다 번호 하나. 인자 값 하나를 같이 쓰는 키는 같은 번호다."""
    key_list = list(keys)
    matched = pd.DataFrame({key: _match_column(frame, key) for key in key_list})
    return matched.groupby(key_list, sort=False, dropna=False).ngroup()


def _lookup(
    target: pd.DataFrame, source: pd.DataFrame, keys: Sequence[str], column: str
) -> pd.Series:
    """`source` 의 `column` 을 `keys` 로 `target` 행마다 읽는다. 키가 겹치면 첫 값이다."""
    key_list = list(keys)
    left = pd.DataFrame({key: _match_column(target, key) for key in key_list})
    right = pd.DataFrame({key: _match_column(source, key) for key in key_list})
    right["_값"] = pd.to_numeric(source[column], errors="coerce").to_numpy(dtype="float64")
    folded = right.groupby(key_list, sort=False, dropna=False)["_값"].first().reset_index()
    merged = left.merge(folded, on=key_list, how="left", validate="many_to_one")
    return pd.Series(merged["_값"].to_numpy(dtype="float64"), index=target.index)
