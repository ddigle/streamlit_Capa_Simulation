# Purpose: 실데이터로만 답이 나오는 항목을 두 DB·BigDataQuery 에서 읽기만 해 집계로 찍는다.

"""사내 실데이터 확인 도구 — 런북 8장(`docs/internal_update_runbook.md`)이 부른다.

사외에는 합성 표본밖에 없어 **실데이터로만 답이 나오는 질문**이 쌓인다(`docs/TODO.md`). 이
스크립트는 그 질문을 사내에서 한 번에 재고, 결과를 리뷰 문서에 **그대로 붙일 수 있는 Markdown
블록**으로 찍는다.

    uv run --no-sync python scripts/inspect_real_data_checks.py             # DB 확인 일곱
    uv run --no-sync python scripts/inspect_real_data_checks.py --only bdq  # BigDataQuery

사내에서는 확인 묶음(`run_deploy_checks.py` — 런북 6-2)이 두 사본과 블록(`--only`)을 정해
부르고 사내 에이전트가 결과를 옮긴다(런북 0장 · 8-0 — 출력이 개수 · 비율 · 꼴 낱말뿐인 블록).
8-2 `legacy` 는 묶음의 제 단계(`legacy`)로 돌고, 나머지 여섯은 `real` 단계다 — 8-2 도 원천 값과
앱 계산의 차를 비율 · 백분위 · 개수로만 찍는다(2026-12-12 보드 답). 인자 없는 직접 줄은 운영
DB 를 열어 권한 템플릿이 막는다. **런북은 `bdq` 블록을 부르지 않는다** — 꼭 필요하면 정본 개발
에이전트가 사용자에게 먼저 요청하고 사용자가 직접 돌린다(런북 8-5).

| 블록 | `--only` | 무엇을 |
|---|---|---|
| 8-1 | `env` | 두 DB 의 마이그레이션 번호·주요 표 행 수, 적용 배포, `ref_data` 사본 |
| 8-2 | `legacy` | 기존 결과 대조 차이율·비율 분포, Wafer 경로 값, ST 정의 대조, ≈60 배 가르기 |
| 8-3 | `reqb` | 원천 `RQ_REQB` 의 소요기준별 행·공정 수 |
| 8-4 | `equipment` | 설비 DB 의 옛 Qual 자리표·모듈 환산비·일정 미정·사용기준·38열 개편 분포 |
| 8-5 | `bdq` | 목록 조회 시간·`reg_date` 꼴·코드 규칙 위반·적재일·사본 여부 — 런북은 안 부름 |
| 8-10 | `census` | 「지금대로」 결정의 꼴이 저장 리비전에 몇 개(센서스) · 객체 칸 종류(`8-10T`) |
| 8-11 | `grid` | 기준 정보 편집 표 아홉의 줄 · 칸 수와 본문 바이트 — 큰 표 상한 대비 |
| 8-12 | `blank` | 남는 경로의 빈 칸으로 대당 Capa 가 멈춘 리비전 — 칸 분포 · 원천 형제 · 부하 |

8-6 ~ 8-8 은 런북의 다른 절(리뷰에 옮기는 법 등)이 쓰는 번호라 블록 번호로 쓰지 않는다. 8-9
(`home` — HOME 월 축에서 빠지는 계획 달)는 닫을 조건(EDP 포함 · 뺌 모두 0)이 리뷰마다 서서 걷었고
번호는 다시 쓰지 않는다 — 지난 압축본의 `8-9` 줄은 `--check-summary` 가 다른 줄처럼 그대로 셈한다.

**끝에 「전송용 요약」 을 찍는다.** 사내 리뷰는 사람이 손으로 옮겨 적는다(2026-10-22
사용자 답) — 블록은 리뷰 전문(`review/<stamp>.full.md`)에 남고, 사외로 가는 것은 압축본
(`review/<stamp>.md`)이다(런북 5장). 그래서 돌린 블록마다 판정에 쓰는 수를 **짧은 키와
수만으로** 한 줄에 싣는다(예: `8-2W 0/12 · 0.00% · -` — 키의 뜻은 런북 8-6 범례 한 곳). 합이
서는 수 묶음은 같은 줄 안에 `합 = 항 + 항` 식으로 두고, 줄 끝에 그 줄의 수로 만든 확인 코드
`#NN` 을 단다 — 사외가 받은 압축본에 `--check-summary <파일>` 을 돌려 한 자리 오타 · 자리바꿈 ·
빠진 8-10 · 8-12 줄을 잡는다(DB 를 열지 않는다. 압축본의 손으로 쓴 줄도 `합 = 항 + 항` 식은 다시
셈한다).
블록 출력은 그대로 두고 요약은 그 뒤에 따로
찍으며, 멈춘 실행(`Ctrl+C`)도 잰 데까지의 요약을 남긴다. 요약도 판정은 내리지 않는다 — 기대
꼴은 런북 8장이 적는다.

**지키는 것 셋.**

- **앱을 끄고 돌린다.** DuckDB 는 프로세스 배타 잠금인데 앱은 rerun 동안만 DB 를 쥐므로,
  쉬는 앱은 잠금에 안 잡힌다. 그래서 운영 DB 를 열 때는 이 저장소의 앱 프로세스
  (`streamlit run … app.py`)를 먼저 보고, 보이거나 DB 가 잠겨 있으면 그렇게 알린 뒤 멈춘다
  (코드 1). 프로세스를 살피지 못하면 잠금만 보고 그 사실을 한 줄 찍는다 — 런북 1-1 로 앱이
  꺼진 것을 먼저 본다. 사본만 열면 앱을 보지 않는다.
  새 진입(`run_web_server.py` — 바꾼 뒤의 새 화면)도 사용자 앱으로 센다(화면 확인 스크립트와
  같은 함수).
- **읽기만 한다.** 두 DB 를 `read_only=True` 로 열고 저장소(Repository)를 만들지 않는다 —
  저장소의 `initialize()` 는 마이그레이션을 건다(쓰기다). 그래서 시뮬레이션 사본이 `0039`(CUSTOM
  칸) 전이면 리비전 표를 0039 와 같은 뜻 — CUSTOM 키 표의 모든 행이 빈 값 표지 — 으로 채워 읽고
  (`revision_compatibility.custom_blank_filled`), 손 SQL 은 같은 판정으로 CUSTOM 조건을 빼며,
  블록 앞에 `사본 0039 전` 한 줄을 찍는다. 0039 뒤로 적힌 사본은 채우지도 빼지도 않는다 — 칸이
  없으면 계산과 손 SQL 이 그대로 멈춰 드러난다. 소요대수는 앱처럼 사본의 지금 부하 예외 선언
  (`0040` 판 이력의 마지막 줄 — 같은 연결로 한 번 읽음)을 넘겨 셈하고, 선언 표가 없는 사본(0039 뒤 ·
  0040 전)은 빈 선언으로 셈하며 블록 앞에 `사본 0040 전` 한 줄을 찍는다. 선언이 있으면 판 · 공정 수
  한 줄(이름 없음)을 찍고, 8-2 끝 `8-2E` 가 선언 공정의 WF 경로를 원천 `WF수(매)` 와 맞댄다.
- **값을 찍지 않는다.** 개수·비율·dtype·초만 찍는다. 제품·고객·공정·설비·시뮬레이션 이름과
  코드, 키별 값, 합계 물량, 파일 경로, **예외 문구**를 찍지 않는다 — 이 앱의 오류 문구에는
  설계상 식별값이 박혀 있다. 실패는 예외 종류(클래스 이름)만 적는다. 출력은 리뷰 문서를 거쳐
  사외로 나가는 유일한 것이다.

사외에서 돌린 수는 합성 표본의 `샘플 관측` 일 뿐 업무 사실이 아니다(AGENTS.md 10-1).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Hashable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from functools import lru_cache, partial
from pathlib import Path
from typing import Final, NamedTuple, Protocol, TextIO, TypeVar, cast

import duckdb
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from capa_simulation.io.bigdataquery_catalog import (  # noqa: E402
    fetch_simulation_catalog,
    is_bigdataquery_catalog_configured,
)
from capa_simulation.io.company_bigdataquery_adapter import (  # noqa: E402
    BDQ_USER_NAME_ENV,
    DETAIL_WINDOW_DAYS_AFTER,
    DETAIL_WINDOW_DAYS_BEFORE,
    QUERY_FAILURE_TIMEOUT,
    QUERY_FAILURE_TOKEN,
    QUERY_TEMPLATE,
    SOURCE_COLUMN_MAPPING,
    BigDataQueryCallError,
    BigDataQueryModule,
    QueryWindow,
    build_query,
    call_get_data,
    classify_query_failure,
    failure_type_names,
    is_bigdataquery_adapter_configured,
    is_bigdataquery_package_available,
    is_valid_simulation_code,
    load_bigdataquery_module,
    query_failure_clue,
    registration_detail_window,
    resolve_user_name,
)
from capa_simulation.io.core_data_source import (  # noqa: E402
    CoreDataContract,
    load_core_data_contract,
)
from capa_simulation.persistence._sql_helpers import load_frame, quote  # noqa: E402
from capa_simulation.persistence.equipment_migration_runner import (  # noqa: E402
    load_equipment_migrations,
)
from capa_simulation.persistence.equipment_repository import (  # noqa: E402
    LEGACY_QUAL_PLACEHOLDER,
    EquipmentSnapshot,
    read_merged,
    read_official_pair,
)
from capa_simulation.persistence.equipment_scenario_store import (  # noqa: E402
    OPERATIONS_SCENARIO_ID,
    latest_release_row,
    legacy_trace_count,
    scenario_rows,
    schedule_revision_row,
)
from capa_simulation.persistence.migration_runner import load_migrations  # noqa: E402
from capa_simulation.persistence.models import RouteLoadExceptionState  # noqa: E402
from capa_simulation.persistence.repository import (  # noqa: E402
    DATASET_TABLES,
    REVISION_TABLES,
)
from capa_simulation.persistence.route_load_exception_store import (  # noqa: E402
    BEFORE_ROUTE_EXCEPTION_COPY,
    read_route_load_exceptions,
)
from capa_simulation.reference_grid_keys import DATASETS  # noqa: E402
from capa_simulation.services.bigdataquery_catalog_view import (  # noqa: E402
    code_registration_span,
    first_registration_dates,
    format_registered_at,
    normalize_catalog,
)
from capa_simulation.services.capacity_reference_editor import (  # noqa: E402
    PERFORMANCE_EDITOR_DIMENSIONS,
    build_reference_edit_table,
)
from capa_simulation.services.core_data_derivation import (  # noqa: E402
    CS_PRODUCTION_CLASSES,
    CUSTOM_BLANK,
    EQUIPMENT_CHANGE_COLUMN,
    derive_q_core_data,
    normalize_custom_values,
    plan_row_mask,
)
from capa_simulation.services.core_data_pipeline import (  # noqa: E402
    conflict_cause_counts,
    summarize_reference_conflicts,
)
from capa_simulation.services.dashboard import home_aggregation_wafer_load  # noqa: E402
from capa_simulation.services.edit_grid import GridSpec, ValueFormat  # noqa: E402
from capa_simulation.services.edit_grid_payload import build_base  # noqa: E402
from capa_simulation.services.equipment_contract import (  # noqa: E402
    AREA_CODES,
    COUNTED_USAGE_BASIS,
    EQUIPMENT_ID_COLUMN,
    LINE_TYPE_GROUPS,
    QUAL_CONFIRMATION_STATUSES,
    RELOCATION_DATE_COLUMN,
    STOP_DATE_COLUMN,
    USAGE_BASIS_COLUMN,
    counts_for_capacity,
    usage_basis_key,
)
from capa_simulation.services.equipment_count import (  # noqa: E402
    EQUIPMENT_DIMENSIONS,
    equipment_count_to_edit_table,
)
from capa_simulation.services.equipment_units import (  # noqa: E402
    format_unit_count,
    unit_keys,
)
from capa_simulation.services.extra_process_merge import (  # noqa: E402
    OUTCOME_MERGED,
    strip_extra_processes,
)
from capa_simulation.services.frame_contracts import (  # noqa: E402
    AREA_NAMES,
    DEMAND_BASES,
    UNIMPLEMENTED_BASES,
    duplicate_route_rows,
    match_key,
    normalize_demand_basis,
    scalar_match_key,
)
from capa_simulation.services.korean_particle import (  # noqa: E402
    with_direction_particle,
    with_object_particle,
)
from capa_simulation.services.legacy_comparison import (  # noqa: E402
    AGREE_GROUP,
    COMPARISON_KEYS,
    COMPARISONS,
    FORMULA_INPUTS,
    GROUP_COLUMN,
    NEAR_TARGETS,
    NEAR_TOLERANCE,
    OTHER_GROUP,
    PLAN_ROW_METRIC,
    RATIO_GROUPS,
    ROUTE_SPLIT_TOLERANCE,
    SUSPECT_GROUP,
    TIGHT_TOLERANCE,
    WAFER_ROUTE_FACTORS,
    WAFER_ROUTE_RESULTS,
    ChipOutlierShape,
    ChipTailMix,
    DifferenceDistribution,
    FactorAgreement,
    FormulaInput,
    LegacyMetric,
    Quantiles,
    RatioDistribution,
    RatioGroups,
    RouteCells,
    RouteLink,
    ScalingCheck,
    ZeroLegacySplit,
    attach_formula_inputs,
    blank_process_volume,
    chip_outlier_shape,
    chip_tail_keys_with,
    chip_tail_mix,
    compare_metric,
    difference_distribution,
    factor_agreement,
    fold_route_cells,
    fold_route_result,
    folded_route_totals,
    group_spread,
    hourly_rate,
    input_applies,
    legacy_grain,
    measured_wafer_load,
    median_ratio,
    plan_row_diagnostics,
    plan_row_frame,
    process_consistency,
    ratio_distribution,
    ratio_groups,
    route_cells,
    route_factor_by_key,
    route_factor_values,
    scaling_check,
    source_custom_aligned,
    split_mixed_processes,
    split_route_cells,
    summarize_comparison,
    time_agreement,
    zero_legacy_split,
)
from capa_simulation.services.load_calculator import (  # noqa: E402
    MONTHLY_AGGREGATION_HOME,
    build_monthly_volume,
    calculate_chip_load,
    calculate_density_load,
    calculate_wafer_load,
    wf_division_mask,
)
from capa_simulation.services.month_filter import (  # noqa: E402
    available_month_range,
    filter_month_range,
)
from capa_simulation.services.product_type import (  # noqa: E402
    CORE_DIVISION,
    DUMMY_SERIES_DIVISIONS_BY_PRODUCT_TYPE,
    EDP_PRODUCT_TYPE,
    PRODUCT_TYPE_COLUMN,
    SOURCE_TOP_DIVISION,
    TOP_DUMMY_DIVISION,
    WF_DIVISION_COLUMN,
    WF_DIVISIONS_BY_PRODUCT_TYPE,
)
from capa_simulation.services.reference_transformer import (  # noqa: E402
    build_reference_tables_with_conflicts,
)
from capa_simulation.services.required_equipment import (  # noqa: E402
    REQB_COLUMNS,
    REQUIRED_EQUIPMENT_EXCLUSIONS_ATTR,
    UNROUTED_KEY_MISMATCH_REASON,
    UNROUTED_LOADS_ATTR,
    UNROUTED_REASON_COLUMN,
    UNROUTED_UNKNOWN_PRODUCT_REASON,
    UNROUTED_UNUSED_REASON,
    calculate_required_equipment,
    required_exclusion_counts,
)
from capa_simulation.services.revision_compatibility import (  # noqa: E402
    BEFORE_CUSTOM_COPY,
    CUSTOM_COLUMN,
    CUSTOM_MIGRATION,
    custom_blank_filled,
)
from capa_simulation.services.route_load_exceptions import (  # noqa: E402
    NO_ROUTE_LOAD_EXCEPTIONS,
    RouteLoadDeclaration,
    route_load_targets,
)
from capa_simulation.services.scenario_transform import (  # noqa: E402
    MONTHLY_TABLES,
    missing_calendar_months,
)
from capa_simulation.services.undated_equipment import (  # noqa: E402
    UNDATED_KIND_COLUMN,
    UNDATED_KINDS,
    undated_counts,
    undated_equipment,
)
from capa_simulation.services.unit_capacity import (  # noqa: E402
    JOIN_BLANK_VALUE,
    MODULE_KEYS,
    RUN_DAY_KEYS,
    RUN_RATE_KEYS,
    VITAL_KEYS,
    ReferenceJoinError,
    ReferenceJoinProblem,
    calculate_unit_capacity,
    failure_kind,
    zero_measured_capacity,
)
from capa_simulation.services.usage_basis import (  # noqa: E402
    usage_excluded_count,
    usage_excluded_equipment,
)
from capa_simulation.settings import (  # noqa: E402
    DUCKDB_PATH,
    EQUIPMENT_DUCKDB_PATH,
    is_operational_database_place,
)

CHECKS: Final[tuple[str, ...]] = (
    "env",
    "legacy",
    "reqb",
    "equipment",
    "bdq",
    "census",
    "grid",
    "blank",
)
# BigDataQuery 는 사내 DB 를 길게 훑는다. 따로 부를 때만 돈다.
DEFAULT_CHECKS: Final[tuple[str, ...]] = (
    "env",
    "legacy",
    "reqb",
    "equipment",
    "census",
    "grid",
    "blank",
)

# 기존 결과가 실려 오는 원천 컬럼. 채움 상태는 늘 찍는다.
LEGACY_CANDIDATES: Final[tuple[str, ...]] = (
    "WF수(매)",
    "EQ(억Gb)",
    "소요대수",
    "PCB수(K매)",
    "Plan_Chip(K개)",
    "GOOD_DIE",
)
# 소요기준 PKG 의 계수 단위. 이름을 찍어도 되는 것은 계약 어휘(코드에 적힌 분류명)뿐이다.
KNOWN_BASES: Final[tuple[str, ...]] = (*DEMAND_BASES, *sorted(UNIMPLEMENTED_BASES))
BUFFER_DIVISION: Final = "BUFFER"
# `WF 구분` 의 계약 어휘. 이 밖의 값은 이름을 찍지 않고 종류 수만 센다.
DECLARED_DIVISIONS: Final[tuple[str, ...]] = tuple(
    dict.fromkeys(name for names in WF_DIVISIONS_BY_PRODUCT_TYPE.values() for name in names)
)

# 정식 대조(`COMPARISONS`)마다 표의 이름과 신규 계산. 대조 목록에 지표를 더하면 여기도 더한다.
LoadBuilder = Callable[[dict[str, pd.DataFrame]], pd.DataFrame]
LOAD_BUILDERS: Final[dict[str, tuple[str, LoadBuilder]]] = {
    "WF수(매)": (
        "Wafer",
        lambda t: calculate_wafer_load(t["RQ_PKG_PLAN"], t["RQ_YLD"], t["RQ_CHIP_QTY"]),
    ),
    "EQ(억Gb)": ("Density", lambda t: calculate_density_load(t["RQ_PKG_PLAN"], t["RQ_CHIP_EQ"])),
    "Plan_Chip(K개)": (
        "Chip",
        lambda t: calculate_chip_load(t["RQ_PKG_PLAN"], t["RQ_YLD"], t["RQ_CHIP_QTY"]),
    ),
}

# 경로 키로 맞댄 대조의 이름 — 수는 경로 키(`REQB_COLUMNS` — `RQ_REQB` 업무 키)의 칸 수에서 낸다.
ROUTE_KEY_LABEL: Final = f"경로 키 {len(REQB_COLUMNS)}"

# 소요대수 ≈60 배 가르기. 섞인 공정을 가를 후보 — 경로 키(`REQB_COLUMNS`) 가운데 공정·소요기준·
# CUSTOM 을 뺀 것과,
# 원천에만 있는 설비 칸(키에 값이 여럿이면 한 묶음으로 센다).
SPLIT_ATTRIBUTES: Final[tuple[str, ...]] = (
    "Area_Name",
    "WF 구분",
    "생산계획년월",
    "양산구분",
    "제품정보",
    "Stack",
    "Capa Code",
    "Customer",
    "CS",
    "STEP_SEQ",
    "MCP_SEQ",
)
ROUTE_SPLITTERS: Final[tuple[str, ...]] = ("메이커", "모델명")
# 기존 시스템이 경로 행마다 실어 보내고 신규 산식에는 없는 칸. 값은 찍지 않고 종류 수만 센다.
ROUTE_CATEGORIES: Final[tuple[str, ...]] = (
    "메이커",
    "모델명",
    "Para",
    "Step수",
    "Shot Time",
    "Shot수",
    "Index Time",
)
ROUTE_NUMBERS: Final[tuple[str, ...]] = ("Side반영률", "MCP_Chip_Ratio")

# 설비 모듈 행 환산비 — 직접 편집 칸의 `step=0.1` 이 0.25 를 0.2 로 자르던 결함의 흔적.
TRUNCATED_RATIO: Final = 0.2
MODULE_RATIO: Final = 0.25

# 시나리오 관리 DB 등록 탭과 같은 값이어야 한다(`components/bigdataquery_registration.py` —
# 그 모듈은 streamlit 을 불러 여기서 import 하지 않는다. 테스트가 두 값을 대조한다).
CATALOG_DEFAULT_DAYS: Final = 30
CATALOG_BUSY_ROWS: Final = 3000
CATALOG_MAX_DAYS: Final = 366
DEFAULT_SAMPLE: Final = 5
DEFAULT_MARGIN_DAYS: Final = 30

# 표본 코드의 적재일을 세는 조회. 사외에서 돌려 볼 수 없는 유일한 새 SQL 이다 — 테이블·컬럼은
# 상세·목록 SQL 과 같고 함수는 Impala·Hive 공통(`substr`·`cast ... AS string`)만 쓴다. 사내 엔진이
# 받지 않으면 이 줄만 실패로 적고 나머지는 계속한다.
LOAD_DAYS_QUERY_TEMPLATE: Final = """
SELECT
    substr(cast(impala_insert_time AS string), 1, 10) AS load_day,
    count(*) AS row_count
FROM camp_tsp.campavp_catb_sim_rslt_report
WHERE impala_insert_time >= '{start_date}'
  AND impala_insert_time <  '{end_date}'
  AND catb_sim_info_id = '{simulation_code}'
GROUP BY substr(cast(impala_insert_time AS string), 1, 10)
"""

# 목록 창 안의 **모든 코드**의 적재일 수·첫·끝 적재일·행 수를 한 번에 센다(GROUP BY 한 번).
# 이것도 사외에서 돌려 보지 못한 SQL 이다 — 테이블·컬럼·함수는 위 적재일 조회와 같고,
# `count(DISTINCT …)` 는 쿼리에 하나뿐이다(Impala 는 한 쿼리에 여럿을 받지 않는다). 결과에
# 코드가 실리지만 분포로만 접고 찍지 않는다.
CODE_LOAD_DAYS_QUERY_TEMPLATE: Final = """
SELECT
    catb_sim_info_id AS simulation_code,
    count(DISTINCT substr(cast(impala_insert_time AS string), 1, 10)) AS load_days,
    min(substr(cast(impala_insert_time AS string), 1, 10)) AS first_day,
    max(substr(cast(impala_insert_time AS string), 1, 10)) AS last_day,
    count(*) AS row_count
FROM camp_tsp.campavp_catb_sim_rslt_report
WHERE impala_insert_time >= '{start_date}'
  AND impala_insert_time <  '{end_date}'
GROUP BY catb_sim_info_id
"""
# 사본 확인의 기본 — 여러 날 코드 둘(표본 것 먼저), 코드마다 적재일 넷(첫 적재일·가운데·
# 끝 앞날·끝 날)을 앱 SQL 로 하루씩 다시 받는다 → 하루치 상세 조회 최대 8번. 사내 상세 한
# 번이 초 단위에서 수십 초라 그보다 많으면 8-5 가 수십 분으로 는다. 한 번에 받지 않는 것은 매일
# 다시 적재된 코드가 적재일 수만큼 부푼 프레임(사내 표본에서 본 꼴)으로 메모리에 오르기 때문이다.
DEFAULT_COPY_CODES: Final = 2
DEFAULT_COPY_DAYS: Final = 4
# 사본 확인의 조회(적재일 · 하루치 상세)가 실패하면 이만큼 쉬고 한 번 더 묻는다 — 사내 리뷰
# `202610271800` 에서 두 판마다 다른 코드의 하루치 상세가 간헐로 「SQL」 실패했다. 시간 초과는 다시
# 묻지 않는다 — 한 번 더 기다리면 8-5 가 그만큼 길어져 창이 닫히면 요약까지 잃을 수 있다.
RETRY_PAUSE_SECONDS: Final = 2.0

# 다른 시나리오에서 만든 데이터셋의 원천 종류(`components/` 의 복제·월 병합·연도 이동·부대공정
# 얹기가 적는 값).
MONTH_MERGE_SOURCE: Final = "SCENARIO_MONTH_MERGE"
DERIVED_SOURCE_TYPES: Final[tuple[str, ...]] = (
    "DUCKDB_SCENARIO_CLONE",
    MONTH_MERGE_SOURCE,
    "SCENARIO_YEAR_SHIFT",
    "SCENARIO_EXTRA_PROCESS",
)

_Picked = TypeVar("_Picked", bound=Hashable)

_CODE_RULE: Final = "^[A-Za-z0-9._-]+$"
_DEFAULT_WINDOW: Final = f"−{DETAIL_WINDOW_DAYS_BEFORE}~+{DETAIL_WINDOW_DAYS_AFTER}일"
_LOCK_MESSAGE: Final = (
    "DB 를 열지 못했습니다. 앱이 떠 있으면 먼저 끄세요 — DuckDB 는 프로세스 배타 잠금입니다. "
    "앱이 꺼져 있는데도 이 줄이 나오면 파일 손상일 수 있다 — 그대로 리뷰 문서에 적는다."
)
_APP_RUNNING_MESSAGE: Final = (
    "사용자 앱이 떠 있습니다 — DB 는 열지 않았습니다. 앱을 끈 뒤 다시 칩니다(런북 1-1)."
)
_SCAN_FAILED_NOTE: Final = (
    "- 앱 프로세스를 살피지 못해 DB 잠금만 봤다 — 쉬는 앱은 잠금에 안 잡힌다"
    "(런북 1-1 로 앱이 꺼진 것을 먼저 본다).\n"
)


# ---------------------------------------------------------------------------------- 출력 도우미


def _count(value: int | float | None) -> str:
    return "-" if value is None else f"{int(value):,}"


def _percent(value: float | None, digits: int = 4) -> str:
    return "-" if value is None else f"{value:.{digits}%}"


def _ratio(value: float | None) -> str:
    return "-" if value is None else f"{value:.4g}"


def _seconds(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"


def _failure(exc: BaseException) -> str:
    """예외 종류만. 문구는 식별값을 실을 수 있어 찍지 않는다.

    대당 Capa 기준정보 연결 오류(`ReferenceJoinError`)도 `ValueError` 로 적는다(`failure_kind`) —
    꼴과 개수는 6-3 a(`inspect_revision_calculations.py`)가 리비전마다 적고, 8-2D 는 건너뛴 원천에,
    8-2R 은 돌아온 원천의 멈춤에 꼴 이름만 덧붙인다(`_shape_name`).
    """
    return f"실패({failure_kind(exc)})"


def _table(headers: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines


def _ranges(versions: Sequence[int]) -> str:
    """[1, 4, 5, 6, 9] → `1, 4–6, 9`."""
    if not versions:
        return "(없음)"
    ordered = sorted(set(versions))
    parts: list[str] = []
    start = previous = ordered[0]
    for value in ordered[1:]:
        if value == previous + 1:
            previous = value
            continue
        parts.append(str(start) if start == previous else f"{start}–{previous}")
        start = previous = value
    parts.append(str(start) if start == previous else f"{start}–{previous}")
    return ", ".join(parts)


def _heading(number: str, title: str, check: str) -> list[str]:
    return [f"### {number}. {title} (`{check}`)", ""]


# ---------------------------------------------------------------------------------- 전송용 요약
#
# 요약 줄은 사람이 손으로 옮겨 적는다(런북 5장). 그래서 줄은 짧은 키와 수만 싣고(키의 뜻은 런북 8-6
# 범례 한 곳), 줄 끝에 그 줄의 수로 만든 확인 코드 `#NN` 을 단다 — 사외가 `--check-summary` 로 다시
# 셈해 한 자리 오타·자리바꿈을 잡는다. 합이 서는 수 묶음은 같은 줄 안에 `합 = 항 + 항` 식으로 둔다.

_SUMMARY_NUMBER: Final = re.compile(r"\d+(?:\.\d+)?")
_SUMMARY_CODE: Final = re.compile(r"^(?P<body>.*?)\s*#(?P<code>\d{2})\s*$")
# 옮겨 적은 줄 앞의 목록 표지 — 코드에 넣지 않는다.
_SUMMARY_PREFIX: Final = re.compile(r"^\s*(?:[-*]\s+)?")
# 칸 가름 — 찍는 것은 ` · ` 이고, 손으로 옮기며 `;` 나 `, ` 로 바꿔 써도 같은 칸으로 본다. 붙여 쓴
# 가운뎃점(갈래 이름 `K·CHIP·WF`)과 띄지 않은 쉼표(천 단위 `1,020`)는 칸을 가르지 않는다.
_CELL_SPLIT: Final = re.compile(r"\s*;\s*|\s+·\s*|\s*·\s+|,\s+")
_CELL_SEP: Final = r"\s*(?:·|;|,)\s*"
# 요약 줄의 키(`8-1` · `8-2W` · `8-4s` · `8-5C1` · `8-10`) — 이 꼴로 시작하는 줄은 확인 코드가
# 있어야 한다. 다만 글자가 없는 키(`8-2` · `8-4` …)는 손 메모(`8-2 CS 빈 원천 행 0 (…)`)도 그렇게
# 시작하므로, 스크립트가 그 키로 찍는 첫 낱말(`_BARE_KEY_SHAPE`)일 때만 요약 줄로 본다.
_SUMMARY_KEY: Final = re.compile(r"^8-\d+[A-Za-z]?\d*(?:\s|$)")
_BARE_KEY: Final = re.compile(r"^8-\d+(?:\s|$)")
# 글자 없는 키 뒤에 스크립트가 찍는 첫 낱말 — 수(`8-3 4,350 = …` · 걷은 블록의 `8-9 0`),
# `S 5/5` · `S -`(8-1) · `M 1,020 = …`(8-4 — 옛 줄은 `r12`) · `C11 3`(8-10 수 줄), 멈춤 · 실패 ·
# 건너뜀 꼴(8-2 원천
# 못 읽음 · 파생 프레임, 8-4 설비 DB · 리비전 0, 8-5 건너뜀 · 패키지, 8-10 활성 · 전부 · 시뮬레이션
# DB · 리비전 목록, 모든 블록의 멈춤 · 요약 실패). 키로 찍는 꼴을 더하면 여기도 더한다(시험이
# 스크립트의 `_note` 첫 칸을 모두 지나 본다).
_BARE_KEY_SHAPE: Final = re.compile(
    r"^8-\d+\s+(?:\d|[SrCM]\s*[\d-]|원천|파생|설비|리비전|건너뜀|패키지|멈춤|요약|활성|전부|시뮬레이션)"
)


def summary_code(text: str) -> str:
    """줄의 수만으로 만든 두 자리 확인 코드(0~96).

    쉼표를 떼고 수(소수점 포함)를 차례대로 읽어 숫자는 0~9, 소수점은 10, 수와 수 사이는 11 로 놓고
    12 진수로 이어 97 로 나눈 나머지다. 97 이 12 보다 큰 소수라 숫자 한 자리를 바꾸거나 한 수 안의
    이웃한 두 자리를 바꾸면 늘 코드가 달라진다. 수 하나를 빼먹거나 쪼개거나 붙인 것은 97 가운데 96
    꼴로 잡힌다(보장은 아니다 — 8-10 줄 수는 머리의 `0 아님 k` 가 따로 잡는다). 글자·기호는 셈에
    들지 않는다 — 손으로 옮기며 띄어쓰기를 바꾸거나 가운뎃점을 `;` · `, ` 로(갈래 이름 안의 것은
    `.` 으로) 바꿔 써도 같고, 키의 숫자(`8-2`)는 든다. 칸 가름을 그렇게 바꾼 줄은 `check_transcript`
    도 같은 칸으로 읽는다.
    """
    value = 0
    for token in _SUMMARY_NUMBER.findall(text.replace(",", "")):
        for char in token:
            value = (value * 12 + (10 if char == "." else int(char))) % 97
        value = (value * 12 + 11) % 97
    return f"{value:02d}"


def _summary_body(line: str) -> str:
    return _SUMMARY_PREFIX.sub("", line, count=1).strip()


def _note(key: str, *parts: str) -> str:
    """요약 한 줄 — `- <키> <칸> · <칸>`. 확인 코드는 찍을 때 붙인다(`summary_lines`)."""
    return f"- {key} " + " · ".join(part for part in parts if part)


def _short(text: str | None) -> str:
    """요약 칸의 실패·빈 값 — 예외 종류(`실패(X)`)는 그대로, 원천이 빈 것은 「빔」."""
    if not text:
        return "-"
    return "빔" if "비어" in text else text


def _noted(notes: list[str], key: str, build: Callable[[], Sequence[str]]) -> None:
    """요약 줄 조립이 멈춰도 블록 줄은 지킨다 — 요약에는 그 키와 실패 종류만 남긴다."""
    try:
        notes.extend(build())
    except Exception as exc:  # 요약은 덧붙이는 것이라 블록 출력을 잃지 않는다
        notes.append(_note(key, f"요약 {_failure(exc)}"))


# ---------------------------------------------------------------------------------- DB 열기


@dataclass
class Session:
    """한 번 실행 동안 연 두 DB 와 읽어 둔 표. 블록끼리 나눠 쓴다."""

    simulation_path: Path
    equipment_path: Path
    dataset_id: str | None
    simulation: duckdb.DuckDBPyConnection | None = None
    equipment: duckdb.DuckDBPyConnection | None = None
    simulation_failure: str | None = None
    equipment_failure: str | None = None
    _source: SourceData | None = None
    _source_failure: str | None = None
    locked: bool = False
    # 전송용 요약에 모을 줄 — 블록이 돈 차례대로 쌓는다(`summary_lines`).
    notes: list[str] = field(default_factory=list)
    # 공식 설비 시나리오 한 벌(8-1·8-4 가 나눈다 — 한 번만 읽는다). 못 읽었으면 그 까닭 글.
    _official: OfficialEquipment | str | None = None
    # 시뮬레이션 사본의 부하 예외 선언 판 이력(소요대수를 셈하는 블록이 나눈다 — 한 번만 읽는다).
    # 선언 표가 없는 사본(0040 전)은 None 이다.
    _route_state: RouteLoadExceptionState | None = None
    _route_read: bool = False

    def route_state(self) -> RouteLoadExceptionState | None:
        """사본의 부하 예외 선언 판 이력 — 같은 `read_only` 연결로 한 번 읽는다(표가 없으면
        None)."""
        if not self._route_read:
            assert self.simulation is not None
            self._route_state = read_route_load_exceptions(self.simulation)
            self._route_read = True
        return self._route_state

    def route_exceptions(self) -> RouteLoadDeclaration:
        """앱이 모든 리비전에 거는 지금 부하 예외 선언 — 선언 표가 없는 사본이면 빈 선언이다."""
        state = self.route_state()
        return NO_ROUTE_LOAD_EXCEPTIONS if state is None else state.declaration

    def official_equipment(self) -> OfficialEquipment | str:
        """공식 설비 시나리오(공통 최신 + 최신 공식 발행)를 한 번 읽어 둔다."""
        if self._official is None:
            assert self.equipment is not None
            self._official = _read_official_equipment(self.equipment)
        return self._official

    def close(self) -> None:
        for connection in (self.simulation, self.equipment):
            if connection is not None:
                connection.close()


def _open_read_only(path: Path) -> tuple[duckdb.DuckDBPyConnection | None, str | None, bool]:
    """(연결, 실패 문구, 잠금 여부). 파일 경로는 문구에 넣지 않는다 — 이름만."""
    if not path.exists():
        return None, f"`{path.name}` 파일이 없다", False
    try:
        return duckdb.connect(str(path), read_only=True), None, False
    except duckdb.IOException:
        return None, _LOCK_MESSAGE, True
    except duckdb.Error as exc:
        return None, f"`{path.name}` 파일을 열지 못했다 — {_failure(exc)}", False


def _scalar(connection: duckdb.DuckDBPyConnection, sql: str, params: Sequence[object] = ()) -> int:
    row = connection.execute(sql, list(params)).fetchone()
    return 0 if row is None or row[0] is None else int(row[0])


def _safe_scalar(
    connection: duckdb.DuckDBPyConnection, sql: str, params: Sequence[object] = ()
) -> str:
    try:
        return _count(_scalar(connection, sql, params))
    except duckdb.Error as exc:
        return _failure(exc)


def _versions(connection: duckdb.DuckDBPyConnection, table: str) -> list[int] | None:
    try:
        rows = connection.execute(f"SELECT version FROM {table} ORDER BY version").fetchall()
    except duckdb.Error:
        return None
    return [int(row[0]) for row in rows]


def _before_custom(connection: duckdb.DuckDBPyConnection) -> bool:
    """시뮬레이션 사본이 CUSTOM 칸(0039) 전인가 — 마이그레이션 최고 번호로 본다. 기록 표를 읽지
    못하면 채우지 않는다(거짓)."""
    versions = _versions(connection, "app_meta.schema_migration")
    return versions is not None and max(versions, default=0) < CUSTOM_MIGRATION


def _custom_filled(
    connection: duckdb.DuckDBPyConnection, tables: dict[str, pd.DataFrame]
) -> dict[str, pd.DataFrame]:
    """0039 전 사본이면 CUSTOM 키 표에 빈 값 표지 칸을 채운 묶음, 아니면 받은 그대로."""
    return custom_blank_filled(tables) if _before_custom(connection) else tables


def _before_custom_line(connection: duckdb.DuckDBPyConnection) -> str:
    """블록 앞 한 줄 — 0039 전 사본을 고치지 않고 채워 읽었다는 것."""
    versions = _versions(connection, "app_meta.schema_migration") or []
    return (
        f"- {BEFORE_CUSTOM_COPY} — 시뮬레이션 마이그레이션 최고 {max(versions, default=0)} · "
        "리비전 표의 CUSTOM 키 표는 0039 와 같이 모든 행을 빈 값 표지(`-`)로 채워 읽고, 손 SQL 은 "
        "CUSTOM 조건 없이 맞댔다(사본은 고치지 않는다)\n"
    )


def _route_exception_line(session: Session) -> str | None:
    """블록 앞 한 줄 — 선언 표가 없는 사본(0039 뒤 · 0040 전)은 빈 선언으로 셌다는 것, 선언이 있으면
    판 · 공정 수(이름 없음). 선언 표가 있고 비었으면 줄이 없다. 0039 전 사본은 부르지 않는다
    (`사본 0039 전` 줄이 그 사실까지 말한다)."""
    assert session.simulation is not None
    state = session.route_state()
    if state is None:
        versions = _versions(session.simulation, "app_meta.schema_migration") or []
        return (
            f"- {BEFORE_ROUTE_EXCEPTION_COPY} — 시뮬레이션 마이그레이션 최고 "
            f"{max(versions, default=0)} · 부하 예외 선언 표가 없어 소요대수를 빈 선언으로 셈했다"
            "(사본은 고치지 않는다)\n"
        )
    if not state.declaration:
        return None
    return (
        f"- 부하 예외 선언 판 {state.seq} · 공정 {len(state.declaration):,} — 소요대수를 그 "
        "선언으로 셈했다(앱과 같다 · 공정 이름은 찍지 않는다)\n"
    )


def _migration_line(
    label: str, path: Path, versions: list[int] | None, code_versions: Sequence[int]
) -> str:
    """사본(운영 DB 자리 밖)이 낮으면 운영 앱을 띄우라고 하지 않는다 — 운영 앱은 사본을 올리지 않고,
    버킷 사본은 운영 앱이 이 판으로 첫 저장을 하기 전까지 낮은 것이 정상이다(런북 7장)."""
    code_max = max(code_versions, default=0)
    size = path.stat().st_size / 1_000_000 if path.exists() else 0.0
    if versions is None:
        return f"- {label} `{path.name}` {size:,.1f} MB — 마이그레이션 표를 읽지 못함"
    db_max = max(versions, default=0)
    if db_max < code_max and not is_operational_database_place(path):
        state = (
            "**코드보다 낮다** — 사본이라 앱을 띄워 올리지 않는다"
            "(버킷 사본이면 운영 앱의 첫 저장 전 꼴 — 그 배포 7장)"
        )
    elif db_max < code_max:
        state = "**코드보다 낮다** — 앱을 띄워 그 DB 를 여는 화면을 연 뒤 다시(4-2)"
    elif db_max > code_max:
        state = "**코드보다 높다** — 옛 배포를 적용했을 수 있다"
    else:
        state = "코드와 같다"
    return (
        f"- {label} `{path.name}` {size:,.1f} MB — 마이그레이션 {_ranges(versions)} "
        f"(최고 {db_max} · 코드 {code_max}, {state})"
    )


# ---------------------------------------------------------------------------------- 공식 설비


@dataclass(frozen=True)
class OfficialEquipment:
    """공식 설비 시나리오 한 벌 — 앱이 새 세션에 여는 것과 같은 길(`read_official_pair` →
    `read_merged`)로 읽는다.

    공통 칸은 공통 대장 최신(`common_*`), 일정 칸(날짜 여섯·시나리오 메모·비가동)은 최신 공식 발행의
    일정 리비전(`schedule_*`)이다. 일정 리비전이 0027 이관 리비전이면 그 원천인 옛 리비전 id 가
    `legacy_revision_id` 다 — 옛 Qual 자리표는 그 원천 행에만 있다(새 표에는 없다 — 읽기 투영이
    빈칸으로 바꿔 넣는다). 합친 읽기가 막히면 `snapshot` 이 None 이고 `failure` 가 그 종류다.
    """

    common_id: str
    common_no: int
    contract: int
    schedule_id: str | None = None
    schedule_no: int | None = None
    legacy_revision_id: str | None = None
    migrated_scenario: bool = False
    release_no: int | None = None
    snapshot: EquipmentSnapshot | None = None
    failure: str | None = None


# 가정 배치 차이(설비 0031) — 앱의 리비전 읽기(투영의 배치 차이 셈·지문 칸)가 이 번호의 표·칸에
# 기댄다. 0027 뒤 이 번호 전의 사본은 「설비 0031 전」 으로 따로 적고 공식 설비 읽기를 건너뛴다(지금
# 까닭 「0027 전」 으로 잘못 찍히지 않게 — 설계 7-1).
_LAYOUT_OVERLAY_MIGRATION = 31
_SCENARIO_MIGRATION = 27


def _read_official_equipment(connection: duckdb.DuckDBPyConnection) -> OfficialEquipment | str:
    """공식 설비 시나리오를 읽는다. 리비전이 없거나 설비 시나리오 표가 없거나(0027 전) 가정 배치
    차이 표가 없으면(0031 전) 그 까닭 글."""
    versions = _versions(connection, "equipment_meta.schema_migration")
    if (
        versions is not None
        and _SCENARIO_MIGRATION in versions
        and _LAYOUT_OVERLAY_MIGRATION not in versions
    ):
        return "설비 0031 전(가정 배치 차이 표 없음) — 앱을 띄워 마이그레이션을 건 뒤 다시"
    try:
        pair = read_official_pair(connection)
        if pair is None:
            return "리비전 0"
        common_id, schedule_id = pair
        common = _latest_equipment_revision(connection)
        assert common is not None
        schedule = schedule_revision_row(connection, schedule_id) if schedule_id else None
        release = latest_release_row(connection)
    except duckdb.Error as exc:
        return f"설비 시나리오 표를 읽지 못함 {_failure(exc)} — 0027 전이면 앱을 띄운 뒤 다시"
    snapshot: EquipmentSnapshot | None = None
    failure: str | None = None
    try:
        snapshot = read_merged(connection, common_id, schedule_id)
    except Exception as exc:  # 검증 오류 문구는 설비명을 싣는다. 종류만 적는다
        failure = _failure(exc)
    return OfficialEquipment(
        common_id=common_id,
        common_no=common[1],
        contract=common[2],
        schedule_id=schedule_id,
        schedule_no=int(str(schedule["revision_no"])) if schedule is not None else None,
        legacy_revision_id=(
            str(schedule["legacy_revision_id"])
            if schedule is not None and schedule["legacy_revision_id"] is not None
            else None
        ),
        migrated_scenario=(
            schedule is not None and schedule["equipment_scenario_id"] == OPERATIONS_SCENARIO_ID
        ),
        release_no=int(str(release["release_no"])) if release is not None else None,
        snapshot=snapshot,
        failure=failure,
    )


def _official_downtime_rows(official: OfficialEquipment | str) -> str:
    """공식 일정 리비전의 비가동 행 수(합친 읽기 — 레거시 비가동 중복은 앱처럼 하나로 본다)."""
    if isinstance(official, str):
        return _short(official)
    if official.snapshot is None:
        return official.failure or "-"
    return f"{len(official.snapshot.downtime):,}"


# ---------------------------------------------------------------------------------- 8-1 env


def _applied_deploy(root: Path) -> str:
    path = root / ".deploy" / "applied.json"
    if not path.exists():
        return "기록 없음(`.deploy/applied.json` 없음 — 사외 작업 폴더이거나 적용기를 쓰지 않았다)"
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return f"기록을 읽지 못함 — {_failure(exc)}"
    stamp = str(state.get("stamp") or "?")
    commit = str(state.get("commit") or "")[:7] or "?"
    return f"`{stamp}` (사외 커밋 `{commit}`)"


def _ref_data_copies(connection: duckdb.DuckDBPyConnection) -> tuple[int, int]:
    """(리비전 표 사본이 `ref_data` 에 남은 데이터셋 수, 그 사본 행 수)."""
    unions = " UNION ".join(
        f"SELECT DISTINCT dataset_id FROM ref_data.{table}" for table in REVISION_TABLES.values()
    )
    datasets = _scalar(connection, f"SELECT count(*) FROM ({unions})")
    rows = sum(
        _scalar(connection, f"SELECT count(*) FROM ref_data.{table}")
        for table in REVISION_TABLES.values()
    )
    return datasets, rows


def _migration_note(label: str, versions: list[int] | None, code_versions: Sequence[int]) -> str:
    """전송용 요약의 마이그레이션 칸 — 「S 35/35」(DB 최고 번호 / 코드 최고 번호).

    읽지 못하면 「S -」 다.
    """
    if versions is None:
        return f"{label} -"
    return f"{label} {max(versions, default=0)}/{max(code_versions, default=0)}"


def check_env(session: Session, *, now: datetime, root: Path = PROJECT_ROOT) -> list[str]:
    lines = _heading("8-1", "환경 — 두 DB 와 적용 배포", "env")
    lines.append(f"- 실행 {now:%Y-%m-%d %H:%M} · 적용 배포 {_applied_deploy(root)}")
    code_simulation = [migration.version for migration in load_migrations()]
    code_equipment = [migration.version for migration in load_equipment_migrations()]
    # 요약 — 「8-1 S 35/35 · E 23/23 · R 12 · O 3」(R 리비전 · O 공식버전).
    note = {"S": "S -", "E": "E -", "R": "R -", "O": "O -"}

    simulation = session.simulation
    if simulation is None:
        lines.append(f"- 시뮬레이션 DB — {session.simulation_failure}")
    else:
        versions = _versions(simulation, "app_meta.schema_migration")
        lines.append(
            _migration_line("시뮬레이션 DB", session.simulation_path, versions, code_simulation)
        )
        note["S"] = _migration_note("S", versions, code_simulation)
        rows: list[list[str]] = []
        for label, sql in (
            ("데이터셋", "SELECT count(*) FROM app_meta.dataset"),
            ("시나리오(보관 포함)", "SELECT count(*) FROM app_meta.scenario"),
            ("보관된 시나리오", "SELECT count(*) FROM app_meta.scenario WHERE status <> 'ACTIVE'"),
            ("리비전", "SELECT count(*) FROM app_meta.scenario_revision"),
            ("공식버전", "SELECT count(*) FROM app_meta.official_release"),
            ("원천 행 `raw_data.core_data`", "SELECT count(*) FROM raw_data.core_data"),
            ("리비전 행 `rev_data.rq_reqb`", "SELECT count(*) FROM rev_data.rq_reqb"),
            ("리비전 행 `rev_data.rq_pkg_plan`", "SELECT count(*) FROM rev_data.rq_pkg_plan"),
        ):
            rows.append([label, _safe_scalar(simulation, sql)])
        counted = dict((label, value) for label, value in rows)
        note["R"] = f"R {counted.get('리비전', '-')}"
        note["O"] = f"O {counted.get('공식버전', '-')}"
        try:
            kinds = simulation.execute(
                "SELECT source_type, count(*) FROM app_meta.dataset GROUP BY 1 ORDER BY 1"
            ).fetchall()
            rows.append(
                [
                    "데이터셋 원천 종류",
                    " · ".join(f"`{kind}` {int(count):,}" for kind, count in kinds) or "-",
                ]
            )
        except duckdb.Error as exc:
            rows.append(["데이터셋 원천 종류", _failure(exc)])
        try:
            copied, copied_rows = _ref_data_copies(simulation)
            cleaned = simulation.execute(
                "SELECT count(*) FROM app_meta.schema_migration WHERE version = 33"
            ).fetchall()[0][0]
            meaning = (
                "리비전 1 과 달라 `0033` 이 남긴 사본. 0 이 아니어도 결함 아님"
                if cleaned
                else "`0033` 적용 전 — 앱을 띄우면 리비전 1 과 같은 사본은 지워진다"
            )
            rows.append(
                [
                    "`ref_data` 에 리비전 표 사본이 남은 데이터셋",
                    f"{copied:,} (사본 {copied_rows:,}행 — {meaning})",
                ]
            )
        except duckdb.Error as exc:
            rows.append(["`ref_data` 에 리비전 표 사본이 남은 데이터셋", _failure(exc)])
        lines.extend(["", *_table(["시뮬레이션 DB", "행"], rows), ""])

    equipment = session.equipment
    if equipment is None:
        lines.append(f"- 설비 DB — {session.equipment_failure}")
        lines.append("")
        session.notes.append(_note("8-1", *note.values()))
        return lines
    versions = _versions(equipment, "equipment_meta.schema_migration")
    lines.append(_migration_line("설비 DB", session.equipment_path, versions, code_equipment))
    note["E"] = _migration_note("E", versions, code_equipment)
    session.notes.append(_note("8-1", *note.values()))
    rows = []
    latest = _latest_equipment_revision(equipment)
    rows.append(
        ["설비 리비전", _safe_scalar(equipment, "SELECT count(*) FROM equipment_ops.revision")]
    )
    if latest is None:
        rows.append(["최신 설비 리비전", "없음"])
    else:
        revision_id, revision_no, contract = latest
        # 설비 리비전 = 공통 호기 대장 리비전(0027 뒤). 마스터·보유대수는 공통 최신, 비가동은 설비
        # 시나리오 일정에 있어 **공식 일정 리비전**(최신 공식 발행)으로 센다 — 공통만 저장해도
        # 비가동 수가 0 으로 보이지 않는다.
        rows.append(["최신 설비 리비전", f"r{revision_no} · 계약 v{contract}"])
        for label, table in (
            ("최신 리비전 설비 마스터", "equipment_master_snapshot"),
            ("최신 리비전 기존 보유대수", "baseline_snapshot"),
        ):
            rows.append(
                [
                    label,
                    _safe_scalar(
                        equipment,
                        f"SELECT count(*) FROM equipment_ops.{table} WHERE revision_id = ?",
                        [revision_id],
                    ),
                ]
            )
        official = session.official_equipment()
        rows.append(
            [
                "공식 일정 리비전",
                _short(official) if isinstance(official, str) else _official_place(official),
            ]
        )
        rows.append(["공식 일정 리비전 비가동 일정", _official_downtime_rows(official)])
    lines.extend(["", *_table(["설비 DB", "행"], rows), ""])
    return lines


def _official_place(official: OfficialEquipment) -> str:
    """「공식 v1 → 이관 시나리오 r3」 — 시나리오 이름은 사용자가 지은 값이라 찍지 않는다."""
    if official.release_no is None or official.schedule_no is None:
        return "발행 없음"
    scenario = "이관 시나리오" if official.migrated_scenario else "다른 시나리오"
    return f"공식 v{official.release_no} → {scenario} r{official.schedule_no}"


def _latest_equipment_revision(
    connection: duckdb.DuckDBPyConnection,
) -> tuple[str, int, int] | None:
    try:
        row = connection.execute(
            "SELECT revision_id, revision_no, coalesce(equipment_contract_version, 2) "
            "FROM equipment_ops.revision ORDER BY revision_no DESC LIMIT 1"
        ).fetchone()
    except duckdb.Error:
        return None
    if row is None:
        return None
    return str(row[0]), int(row[1]), int(row[2])


# ---------------------------------------------------------------------------------- 원천 읽기


# 원천 데이터셋을 고를 때 리비전 1 계산(대당 Capa → 소요대수)이 서는지 볼 최근 후보 수. 사내
# 리뷰 `202610271800` 에서 가장 최근 원천의 리비전 1 계산이 멈춰 8-2 맞대기가 비었다 — 그때 다음
# 데이터셋으로 넘어간다. 후보마다 리비전 표를 읽고 계산하므로 수를 묶는다. 서는 것이 없으면 가장
# 최근 것으로 돌아간다.
SOURCE_CANDIDATES: Final = 5
# 건너뛴 원천의 꼴 칸 — 꼴이 없는 멈춤과 리비전 1 없음(8-2D).
NO_SHAPE: Final = "-"


@dataclass(frozen=True)
class SkippedSource:
    """리비전 1 계산이 서지 않아 건너뛴 원천 데이터셋 — 원천에서 온 것 가운데 최근부터 차례 ·
    적재일 · 원천 종류(앱이 붙인 이름) · 까닭(단계와 예외 종류만) · 자리 · 꼴. 이름·ID·값은
    싣지 않는다.

    `place` 는 6-3 a(`inspect_revision_calculations`)와 같은 차례 번호 `S<n> r1` 이다 — 리비전
    1 이 없으면 `S<n>`, 6-3 a 가 번호를 매기지 않는 시나리오(리비전이 하나도 없음)면 `S-`.
    `shape` 는 기준정보 연결 오류(`ReferenceJoinError`)의 꼴 이름(`0 이하(ST)` 같은 것 — 개수
    없이)이고, 꼴이 없는 멈춤과 리비전 1 없음은 `-` 다.
    """

    order: int
    imported: str
    source_type: str
    reason: str
    place: str = "S-"
    shape: str = NO_SHAPE


# 원천 칸 `Capa Code` — 부품 하나의 코드. CUSTOM 종류 · 둘 이상은 이 칸이 빈 행을 빼고 센다.
CAPA_CODE_COLUMN: Final = "Capa Code"


@dataclass(frozen=True)
class SourceCustom:
    """원천 `CUSTOM` 의 수 — 리비전에 맞추기(`source_custom_aligned`) **앞**의 원천에서 센다. 값은
    담지 않는다(요약 `8-2P` · `8-2K` 머리 칸).

    - `kinds` — `Capa Code` 가 빈 행을 뺀 원천의 CUSTOM 종류 수. `normalize_custom_values` 로
      맞춰 센다 — 빈 값은 표지(`CUSTOM_BLANK`) 하나로, 앞뒤 공백 · 대소문자만 다른 것은 하나로.
      0039 전에 등록한 데이터셋은 그때 조회문 값 하나라 1 이고, CUSTOM 원천 표로 받은 새 등록은
      부품 수다(등록 메모 「CUSTOM 원천 대조 — 종류 n」 과 같은 셈). 원천에 칸이 없으면 0,
      `Capa Code` 칸이 없으면 모든 행으로 센다.
    - `split_codes` — 빈 값이 아닌 CUSTOM 이 둘 이상인 `Capa Code` 수(등록이 멈추는 꼴이라 새
      등록은 0).
    """

    kinds: int = 0
    split_codes: int = 0


def source_custom_counts(raw: pd.DataFrame) -> SourceCustom:
    """`SourceCustom` 을 센다 — `raw` 는 리비전에 맞추기 전의 원천이다."""
    if CUSTOM_COLUMN not in raw.columns:
        return SourceCustom()
    values = normalize_custom_values(raw[CUSTOM_COLUMN])
    if CAPA_CODE_COLUMN not in raw.columns:
        return SourceCustom(kinds=int(values.nunique()))
    codes = raw[CAPA_CODE_COLUMN].astype("string").str.strip().fillna("")
    listed = codes.ne("").astype(bool)
    filled = listed & values.ne(CUSTOM_BLANK).fillna(False).astype(bool)
    per_code = values.loc[filled].groupby(codes.loc[filled]).nunique()
    return SourceCustom(
        kinds=int(values.loc[listed].nunique()), split_codes=int(per_code.gt(1).sum())
    )


@dataclass
class SourceData:
    """대조 기준 — 데이터셋의 원천 행과 그 시나리오의 리비전 1 표. `raw` 는 원천 `CUSTOM` 을
    리비전에 맞춘 것이다(`source_custom_aligned`). `custom` 은 맞추기 **앞** 원천의 CUSTOM 수다
    (`SourceCustom` — 맞춘 뒤에는 0039 전 등록분의 조회문 값이 표지로 바뀌어 셀 수 없다).

    `required` 는 고를 때 이미 돌린 리비전 1 계산(8-2 가 다시 쓴다). `order` 는 원천에서 온
    데이터셋 가운데 최근부터 차례(`--dataset-id` 면 0), `sources` 는 그 수다. `skipped` 는 계산이
    서지 않아 지나친 더 최근 데이터셋이고, `fell_back` 이면 본 후보가 모두 서지 않아 가장 최근
    것으로 돌아왔다(그때 `skipped` 는 고른 것 말고 본 것이다). `place` 는 돌아왔을 때만 고른 것의
    자리(6-3 a 와 같은 `S<n> r1` — `SkippedSource.place` 와 같은 규칙)이고, 8-2R 이 멈춤 뒤에
    꼴과 함께 붙인다 — 멈춘 원천 n 개가 모두 6-3 a 와 번호로 맞대어진다.
    """

    dataset_label: str
    raw: pd.DataFrame
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    revision_id: str = ""
    required: Required | None = None
    order: int = 0
    sources: int = 0
    skipped: tuple[SkippedSource, ...] = ()
    fell_back: bool = False
    place: str | None = None
    custom: SourceCustom = field(default_factory=SourceCustom)

    def label_lines(self) -> list[str]:
        """블록 머리의 데이터셋 줄 — 고른 데이터셋 한 줄과 건너뛴 데이터셋마다 한 줄."""
        lines = [f"- {self.dataset_label}"]
        if self.skipped:
            lines.append(
                f"- 원천에서 온 최근 데이터셋 {len(self.skipped) + 1:,}개 모두 리비전 1 계산"
                "(대당 Capa → 소요대수)이 서지 않아 가장 최근 것으로 돌아왔다(런북 8-2). 그 밖에 "
                "본 것:"
                if self.fell_back
                else "- 리비전 1 계산(대당 Capa → 소요대수)이 서지 않아 건너뛴 더 최근 원천 "
                f"데이터셋 {len(self.skipped):,}(런북 8-2):"
            )
            lines.extend(
                f"  - 최근부터 {item.order:,}번째 · {item.place} · 원천 종류 "
                f"`{item.source_type}` · 적재 {item.imported} — {item.reason}"
                + ("" if item.shape == NO_SHAPE else f" · 꼴 {item.shape}")
                for item in self.skipped
            )
        return lines


_SOURCE_DATASET_FILTER: Final = (
    f"source_type NOT IN ({', '.join('?' for _ in DERIVED_SOURCE_TYPES)}) "
    "AND EXISTS (SELECT 1 FROM raw_data.core_data AS c WHERE c.dataset_id = d.dataset_id)"
)


def _dataset_rows(
    connection: duckdb.DuckDBPyConnection, dataset_id: str | None
) -> list[tuple[str, str, str, object]]:
    """`--dataset-id` 가 있으면 그 데이터셋 하나, 없으면 원천에서 온 데이터셋을 최근 것부터
    `SOURCE_CANDIDATES` 개.

    복제·월 병합·연도 이동은 다른 시나리오에서 만든 데이터셋이라 리비전 1 이 원천 그대로가 아니다
    (복제는 원천 행도 없다). 가장 최근이 그런 것이면 대조가 조용히 원천이 아닌 것을 보게 된다.
    """
    if dataset_id:
        rows = connection.execute(
            "SELECT dataset_id, scenario_id, source_type, imported_at FROM app_meta.dataset "
            "WHERE dataset_id = ?",
            [dataset_id],
        ).fetchall()
    else:
        rows = connection.execute(
            "SELECT dataset_id, scenario_id, source_type, imported_at FROM app_meta.dataset AS d "
            f"WHERE {_SOURCE_DATASET_FILTER} ORDER BY imported_at DESC, dataset_id LIMIT ?",
            [*DERIVED_SOURCE_TYPES, SOURCE_CANDIDATES],
        ).fetchall()
    return [(str(row[0]), str(row[1]), str(row[2]), row[3]) for row in rows]


class NumberedRevision(NamedTuple):
    """리비전 하나의 자리 — 6-3 a 와 같은 시나리오 차례 번호와 리비전 번호, ID 둘."""

    scenario_no: int
    scenario_id: str
    dataset_id: str | None
    revision_id: str
    revision_no: int


def _numbered_revisions(connection: duckdb.DuckDBPyConnection) -> list[NumberedRevision]:
    """저장된 모든 리비전과 그 시나리오 차례 번호 — 6-3 a 의 `list_revisions` 와 같은 규칙이다.

    시나리오는 만든 차례(같으면 ID 차례)이고 리비전이 없는 시나리오는 번호를 받지 않는다. 같은
    DB 면 8-2D · 8-12 의 `S<n> r<n>` 이 6-3 a 의 줄과 같다.
    """
    numbers: dict[str, int] = {}
    revisions: list[NumberedRevision] = []
    for scenario_id, dataset_id, revision_id, revision_no in connection.execute(
        """
        SELECT s.scenario_id, d.dataset_id, r.revision_id, r.revision_no
        FROM app_meta.scenario AS s
        JOIN app_meta.scenario_revision AS r ON r.scenario_id = s.scenario_id
        LEFT JOIN app_meta.dataset AS d ON d.scenario_id = s.scenario_id
        ORDER BY s.created_at, s.scenario_id, r.revision_no
        """
    ).fetchall():
        revisions.append(
            NumberedRevision(
                scenario_no=numbers.setdefault(str(scenario_id), len(numbers) + 1),
                scenario_id=str(scenario_id),
                dataset_id=None if dataset_id is None else str(dataset_id),
                revision_id=str(revision_id),
                revision_no=int(revision_no),
            )
        )
    return revisions


def _source_place(numbers: dict[str, int], scenario_id: str, *, revision_one: bool) -> str:
    """건너뛴 원천의 자리 — `S<n> r1`, 리비전 1 이 없으면 `S<n>`, 번호가 없으면 `S-`."""
    number = numbers.get(scenario_id)
    if number is None:
        return "S-"
    return f"S{number} r1" if revision_one else f"S{number}"


def _revision_one(
    connection: duckdb.DuckDBPyConnection, scenario_id: str, dataset_id: str
) -> tuple[str, dict[str, pd.DataFrame]] | None:
    """그 데이터셋 시나리오의 리비전 1 과 그 표(리비전 표 + 데이터셋 표). 없으면 None.

    그 데이터셋에 합친 부대공정(BDQ 밖 — 데이터셋 출처 `0037`)의 행은 걷는다 — 이 블록들은 원천과
    기존 결과를 맞대는 것이라 원천에 없는 공정이 섞이면 소요대수 대조가 「신규만」 으로 센다(설계
    A12). 걷은 공정 수는 데이터셋 줄이 「원천 + 부대공정 n」 으로 적는다(`_extra_processes`)."""
    revision = connection.execute(
        "SELECT revision_id FROM app_meta.scenario_revision "
        "WHERE scenario_id = ? AND revision_no = 1",
        [scenario_id],
    ).fetchone()
    if revision is None:
        return None
    revision_id = str(revision[0])
    tables = _revision_tables(connection, revision_id, dataset_id)
    extras = _extra_processes(connection, dataset_id)
    return revision_id, strip_extra_processes(tables, extras) if extras else tables


def _extra_processes(connection: duckdb.DuckDBPyConnection, dataset_id: str) -> tuple[str, ...]:
    """그 데이터셋에 합친 부대공정 이름(데이터셋 출처 — 0037). 0037 전 판의 DB 사본이라 표가
    없으면 빈 묶음이다."""
    try:
        rows = connection.execute(
            "SELECT DISTINCT process_name FROM app_meta.dataset_extra_process "
            "WHERE dataset_id = ? AND outcome = ? ORDER BY process_name",
            [dataset_id, OUTCOME_MERGED],
        ).fetchall()
    except duckdb.CatalogException:
        return ()
    return tuple(str(row[0]) for row in rows)


def _revision_tables(
    connection: duckdb.DuckDBPyConnection, revision_id: str, dataset_id: str
) -> dict[str, pd.DataFrame]:
    """리비전 하나의 표 — 리비전 표 + 데이터셋 표. 앱이 리비전을 읽는 길과 같은 자리다.

    0039 전 사본이면 CUSTOM 키 표에 칸을 채운다 — 계산(`_calculate_required`)과 원천 맞춤
    (`source_custom_aligned`) · 8-12 가 모두 이 묶음을 받아 같은 채운 표를 본다.
    """
    tables: dict[str, pd.DataFrame] = {}
    for logical, physical in REVISION_TABLES.items():
        tables[logical] = load_frame(
            connection,
            schema="rev_data",
            table_name=physical,
            owner_column="revision_id",
            owner_id=revision_id,
        )
    for logical, physical in DATASET_TABLES.items():
        tables[logical] = load_frame(
            connection,
            schema="ref_data",
            table_name=physical,
            owner_column="dataset_id",
            owner_id=dataset_id,
        )
    return _custom_filled(connection, tables)


def _raw_core_data(connection: duckdb.DuckDBPyConnection, dataset_id: str) -> pd.DataFrame:
    """그 데이터셋의 원천 행(typed raw) — 등록 때 받은 차례. 복제 · 월 병합은 행이 없다."""
    return connection.execute(
        "SELECT * EXCLUDE (dataset_id, source_row_no, row_hash) "
        "FROM raw_data.core_data WHERE dataset_id = ? ORDER BY source_row_no",
        [dataset_id],
    ).fetch_df()


@dataclass(frozen=True)
class _Candidate:
    order: int
    dataset_id: str
    source_type: str
    imported_at: object
    revision_id: str
    tables: dict[str, pd.DataFrame]
    required: Required
    place: str


def _imported_day(imported_at: object) -> str:
    return str(imported_at)[:10] if imported_at is not None else "?"


def load_source(session: Session) -> SourceData | None:
    """원천 데이터셋 하나의 원천과 리비전 1 표. 한 번만 읽고 8-2 · 8-3 이 나눠 본다.

    `--dataset-id` 가 없으면 원천에서 온 데이터셋을 최근 것부터 보아 리비전 1 계산(대당 Capa →
    소요대수)이 서는 첫 것을 고른다 — 서지 않은 것은 건너뛰고 그 차례 · 적재일 · 원천 종류 · 까닭
    (단계와 예외 종류) · 6-3 a 와 같은 자리(`S<n> r1`) · 꼴을 남긴다. 최근 `SOURCE_CANDIDATES` 개가
    모두 서지 않으면 가장 최근 것으로 돌아간다(그 계산 실패가 8-2R 에 같은 자리 · 꼴과 함께 찍힌다).
    `--dataset-id` 로 고른 것은 건너뛰지 않고 자리도 매기지 않는다.
    """
    if session._source is not None or session._source_failure is not None:
        return session._source
    connection = session.simulation
    if connection is None:
        session._source_failure = str(session.simulation_failure)
        return None
    skipped: list[SkippedSource] = []
    try:
        rows = _dataset_rows(connection, session.dataset_id)
        if not rows:
            session._source_failure = (
                "그 데이터셋이 없다"
                if session.dataset_id
                else "원천에서 온 데이터셋이 없다(복제·월 병합·연도 이동뿐이거나 등록한 적이 없다)"
            )
            return None
        total = _scalar(connection, "SELECT count(*) FROM app_meta.dataset")
        sources = _scalar(
            connection,
            f"SELECT count(*) FROM app_meta.dataset AS d WHERE {_SOURCE_DATASET_FILTER}",
            DERIVED_SOURCE_TYPES,
        )
        picked: _Candidate | None = None
        newest: _Candidate | None = None
        # 6-3 a 와 같은 시나리오 차례 번호 — `--dataset-id` 는 건너뛰지 않아 쓰지 않는다.
        numbers = (
            {}
            if session.dataset_id
            else {
                revision.scenario_id: revision.scenario_no
                for revision in _numbered_revisions(connection)
            }
        )
        for order, (dataset_id, scenario_id, source_type, imported_at) in enumerate(rows, 1):
            loaded = _revision_one(connection, scenario_id, dataset_id)
            if loaded is None:
                if session.dataset_id:
                    break
                skipped.append(
                    SkippedSource(
                        order,
                        _imported_day(imported_at),
                        source_type,
                        "리비전 1 없음",
                        place=_source_place(numbers, scenario_id, revision_one=False),
                    )
                )
                continue
            candidate = _Candidate(
                order=0 if session.dataset_id else order,
                dataset_id=dataset_id,
                source_type=source_type,
                imported_at=imported_at,
                revision_id=loaded[0],
                tables=loaded[1],
                required=_calculate_required(loaded[1], session.route_exceptions()),
                place=_source_place(numbers, scenario_id, revision_one=True),
            )
            if session.dataset_id or candidate.required.frame is not None:
                picked = candidate
                break
            newest = newest or candidate
            skipped.append(
                SkippedSource(
                    order,
                    _imported_day(imported_at),
                    source_type,
                    f"{candidate.required.step} {candidate.required.failure}",
                    place=candidate.place,
                    shape=_shape_name(candidate.required),
                )
            )
        fell_back = picked is None and newest is not None
        if picked is None:
            picked = newest
        if picked is None:
            session._source_failure = (
                "그 데이터셋 시나리오의 리비전 1 이 없다"
                if session.dataset_id
                else f"원천에서 온 최근 데이터셋 {len(rows):,}개 모두 리비전 1 이 없다"
            )
            return None
        # 기존 쪽은 이 원천에서 다시 파생한다 — 리비전이 부품을 가르지 않았으면 원천 CUSTOM 도
        # 표지로 맞춘다(0039 전 등록분은 원천 칸에 그때 값이 남아 있다). 8-2 의 모든 절이 이
        # `raw` 를 보고, 원천 CUSTOM 의 수(8-2P · 8-2K 머리)만 맞추기 앞에서 센다.
        source_raw = _raw_core_data(connection, picked.dataset_id)
        custom = source_custom_counts(source_raw)
        raw = source_custom_aligned(source_raw, picked.tables)
        extras = _extra_processes(connection, picked.dataset_id)
    except (duckdb.Error, RuntimeError) as exc:
        session._source_failure = _failure(exc)
        return None
    if session.dataset_id:
        which = "`--dataset-id` 로 고른"
    elif fell_back:
        which = (
            f"원천에서 온 것 가운데 최근부터 {picked.order:,}번째(리비전 1 계산이 서는 것이 없어 "
            "가장 최근 것으로 돌아왔다)"
        )
    elif picked.order == 1:
        which = "원천에서 온 것 가운데 가장 최근에 적재한"
    else:
        which = (
            f"원천에서 온 것 가운데 리비전 1 계산이 서는 가장 최근(최근부터 {picked.order:,}번째)"
        )
    label = (
        f"{which} 데이터셋(전체 {total:,}개 · 원천에서 온 것 {sources:,}개) · 원천 종류 "
        f"`{picked.source_type}` · 적재 {_imported_day(picked.imported_at)} · "
        f"원천 {len(raw):,}행 · 계산은 그 시나리오의 리비전 1"
    )
    if picked.source_type in DERIVED_SOURCE_TYPES or raw.empty:
        label += " · **⚠ 원천에서 온 데이터셋이 아니다 — 리비전 1 이 원천 그대로가 아닐 수 있다**"
    elif extras:
        label += f"(원천 + 부대공정 {len(extras):,} — 부대공정 행은 대조 · 계산에서 뺌)"
    else:
        label += "(원천 그대로)"
    # 돌아온 것은 건너뛴 목록에서 뺀다 — 고른 것이 그 줄에 두 번 서지 않게.
    session._source = SourceData(
        dataset_label=label,
        raw=raw,
        tables=picked.tables,
        revision_id=picked.revision_id,
        required=picked.required,
        order=picked.order,
        sources=sources,
        skipped=tuple(item for item in skipped if item.order != picked.order),
        fell_back=fell_back,
        place=picked.place if fell_back else None,
        custom=custom,
    )
    return session._source


def _source_note(source: SourceData) -> str | None:
    """요약의 8-2D — 더 최근 원천 데이터셋을 건너뛴 때만. 「8-2D 고름 k/N · 건너뜀 n · <차례>번째
    <까닭> <자리> <꼴> …」, 후보가 모두 서지 않았으면 「건너뜀」 대신 「선 것 없음」.

    자리 · 꼴은 까닭 뒤에 붙인다 — 그 앞은 옛 꼴(`1번째 대당 Capa 실패(ValueError)`) 그대로다.
    자리는 6-3 a 와 같은 `S<n> r1`(`SkippedSource.place`), 꼴은 개수 없는 꼴 이름이나 `-` 다."""
    if not source.skipped:
        return None
    return _note(
        "8-2D",
        f"고름 {source.order:,}/{source.sources:,}",
        f"선 것 없음 {len(source.skipped) + 1:,}"
        if source.fell_back
        else f"건너뜀 {len(source.skipped):,}",
        *(f"{item.order:,}번째 {item.reason} {item.place} {item.shape}" for item in source.skipped),
    )


# ---------------------------------------------------------------------------------- 8-2 legacy


@dataclass(frozen=True)
class ComparisonResult:
    label: str
    comparison: pd.DataFrame | None = None
    failure: str | None = None


def _difference_row(result: ComparisonResult) -> list[str]:
    if result.comparison is None:
        return [result.label, result.failure or "-", *["-"] * 10]
    summary = summarize_comparison(result.comparison)
    spread: DifferenceDistribution = difference_distribution(result.comparison)
    over = dict(spread.over)
    return [
        result.label,
        _count(spread.keys),
        _percent(spread.median),
        _percent(spread.p95),
        _percent(spread.maximum),
        _count(over.get(0.001)),
        _count(over.get(0.01)),
        _ratio(spread.sum_ratio),
        _count(cast(int, summary["기존 0·신규 있음"])),
        _count(cast(int, summary["값 불일치"])),
        _count(cast(int, summary["신규에만 있음"])),
        _count(cast(int, summary["기존에만 있음"])),
    ]


_DIFFERENCE_HEADERS: Final = (
    "대조",
    "키",
    "차이율 중앙",
    "p95",
    "최대",
    ">0.1%",
    ">1%",
    "Σ신규÷Σ기존",
    "기존 0·신규 있음",
    "값 불일치",
    "신규에만",
    "기존에만",
)


def _decades(spread: RatioDistribution) -> str:
    return " · ".join(f"10^{power}: {count:,}" for power, count in spread.decades) or "-"


def _ratio_row(label: str, spread: RatioDistribution) -> list[str]:
    near = dict(spread.near)
    return [
        label,
        _count(spread.keys),
        _count(spread.undefined),
        _ratio(spread.p5),
        _ratio(spread.median),
        _ratio(spread.p95),
        _count(near.get(1.0)),
        _count(near.get(1_000.0)),
        _count(near.get(0.001)),
        _decades(spread),
    ]


_RATIO_HEADERS: Final = (
    "비율",
    "자리",
    "정의 안 됨",
    "p5",
    "중앙",
    "p95",
    "≈1",
    "≈1000",
    "≈0.001",
    "자릿수(10^k: 자리 수)",
)


def _fill_rows(raw: pd.DataFrame) -> list[list[str]]:
    rows: list[list[str]] = []
    for column in LEGACY_CANDIDATES:
        if column not in raw.columns:
            rows.append([f"`{column}`", "원천에 컬럼 없음", "-", "-", "-"])
            continue
        values = pd.to_numeric(raw[column], errors="coerce")
        filled = int(values.notna().sum())
        rows.append(
            [
                f"`{column}`",
                f"{filled:,} / {len(raw):,}",
                _count(int(values.eq(0).sum())),
                _count(int(values.lt(0).sum())),
                _count(int(values.nunique())),
            ]
        )
    return rows


def _filled(frame: pd.DataFrame, column: str) -> bool:
    return column in frame.columns and bool(
        pd.to_numeric(frame[column], errors="coerce").notna().any()
    )


def _compare_built(
    core: pd.DataFrame,
    build: Callable[[], pd.DataFrame],
    metric: LegacyMetric,
    contract: CoreDataContract,
) -> pd.DataFrame:
    return compare_metric(core, build(), metric, contract)


def _guarded(label: str, build: Callable[[], pd.DataFrame]) -> ComparisonResult:
    try:
        return ComparisonResult(label=label, comparison=build())
    except Exception as exc:  # 계산·대조 어디서 실패해도 다른 지표는 계속 잰다
        return ComparisonResult(label=label, failure=_failure(exc))


def _route_frame(core: pd.DataFrame) -> pd.DataFrame:
    """경로 행 — `RQ_REQB` 를 만드는 것과 같은 행(Area_Name 이 빈 행은 경로가 아니다)."""
    route = core.loc[core["Area_Name"].astype("string").str.strip().fillna("").ne("")].copy()
    route["소요기준"] = normalize_demand_basis(route["소요기준"])
    return route


def _key_set(frame: pd.DataFrame, keys: Sequence[str]) -> set[tuple[object, ...]]:
    prepared = frame.loc[:, list(keys)].copy()
    for key in keys:
        if key == "생산계획년월":
            prepared[key] = pd.to_numeric(prepared[key], errors="coerce").astype("Int64")
        else:
            prepared[key] = prepared[key].astype("string").str.strip()
    return {
        tuple(None if pd.isna(value) else value for value in row)
        for row in prepared.astype(object).to_numpy()
    }


def _unit_capacity(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    return calculate_unit_capacity(
        upeh=tables["RQ_UPEH"],
        run_rate=tables["RQ_RUN_RATE"],
        vital=tables["RQ_VITAL"],
        module=tables["RQ_MODULE"],
        run_day=tables["RQ_RUN_DAY"],
        lot_ratio=tables["RQ_LOT_RATIO"],
        wf_ratio=tables["RQ_WF_RATIO"],
    )


def _required_equipment(
    tables: dict[str, pd.DataFrame], route_exceptions: RouteLoadDeclaration
) -> pd.DataFrame:
    return _required_from(tables, _unit_capacity(tables), route_exceptions)


def _required_from(
    tables: dict[str, pd.DataFrame],
    unit_capacity: pd.DataFrame,
    route_exceptions: RouteLoadDeclaration,
) -> pd.DataFrame:
    """소요대수 — `route_exceptions` 는 사본의 지금 부하 예외 선언이다
    (`Session.route_exceptions`)."""
    return calculate_required_equipment(
        reqb=tables["RQ_REQB"],
        plan=tables["RQ_PKG_PLAN"],
        yield_data=tables["RQ_YLD"],
        chip_qty=tables["RQ_CHIP_QTY"],
        unit_capacity=unit_capacity,
        route_exceptions=route_exceptions,
    )


REQUIREMENT_METRIC: Final = LegacyMetric(
    label="소요대수", legacy_column="소요대수", new_column="소요대수"
)


def _route_path_comparison(
    route: pd.DataFrame, required: pd.DataFrame, contract: CoreDataContract
) -> pd.DataFrame:
    """경로 키로 맞댄 소요대수 — 같은 경로 반복은 접고 Pack Code 는 더한다. 신규가 아직 세지 않는
    소요기준(BOX · PCB) 경로는 뺀다. 8-2R 표 첫 줄과 8-2C2 가 같은 대조를 본다."""
    compared = route.loc[~route["소요기준"].isin(UNIMPLEMENTED_BASES).fillna(False)]
    return compare_metric(
        compared,
        required,
        REQUIREMENT_METRIC,
        contract,
        keys=REQB_COLUMNS,
        grain=[*legacy_grain(contract), *REQB_COLUMNS],
    )


def _requirement_section(
    core: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
    calculated: Required,
    notes: list[str] | None = None,
    *,
    st_reference: Callable[[], StReference | str | None] | None = None,
    place: str | None = None,
) -> list[str]:
    """`place` 는 돌아온 원천의 자리(`SourceData.place`) — 계산이 멈췄으면 8-2D 처럼 그 뒤에 꼴과
    함께 붙인다(`8-2R 대당 Capa 실패(ValueError) S<n> r1 <꼴>`). None 이면 옛 꼴 그대로다."""
    notes = [] if notes is None else notes
    lines = [
        "**소요대수** — 신규는 리비전 1 로 다시 계산한 `RQ_REQB` 행별 소요대수다.",
        "",
        *_st_definition_lines(tables, notes, reference=st_reference),
    ]
    contract = load_core_data_contract()
    required = calculated.frame
    if required is None:
        # 멈춘 단계(대당 Capa · 소요대수)를 함께 적는다 — 「8-2R 대당 Capa 실패(ValueError)」.
        stopped = f"{calculated.step} {calculated.failure}".strip()
        if place is None:
            notes.append(_note("8-2R", _short(stopped)))
            return [*lines, f"- 신규 소요대수 계산이 멈췄다 — {stopped}. 대조하지 않았다", ""]
        shape = _shape_name(calculated)
        notes.append(_note("8-2R", f"{_short(stopped)} {place} {shape}"))
        where = f"{stopped} · {place}" + ("" if shape == NO_SHAPE else f" · 꼴 {shape}")
        return [*lines, f"- 신규 소요대수 계산이 멈췄다 — {where}. 대조하지 않았다", ""]
    route = _route_frame(core)
    exclusions = required.attrs.get(REQUIRED_EQUIPMENT_EXCLUSIONS_ATTR)
    excluded_keys = (
        _key_set(exclusions, REQB_COLUMNS)
        if isinstance(exclusions, pd.DataFrame) and not exclusions.empty
        else set()
    )
    fresh_keys = _key_set(required, REQB_COLUMNS) | excluded_keys
    route_keys = _key_set(route, REQB_COLUMNS)
    linked = len(fresh_keys & route_keys)
    link_share = _percent(linked / len(fresh_keys) if fresh_keys else None, 2)
    lines.append(
        f"- 키 연결(값과 무관) — 신규 경로 키 {len(fresh_keys):,} 중 원천 경로에 있는 키 "
        f"{linked:,} ({link_share}) · "
        "신규가 제외 목록에 둔 키 "
        f"{len(excluded_keys):,}"
    )
    # 요약 — 「8-2R 키 연결 % · 경로 키 접음 차이율 최대 % · ≈60 무리」.
    requirement_note = [link_share]
    left_out_notes: list[str] = []
    lines.extend(_left_out_lines(required, left_out_notes))
    if not _filled(route, "소요대수"):
        notes.extend([_note("8-2R", *requirement_note, "빔"), *left_out_notes])
        lines.extend(["- 원천 `소요대수` 가 비어 있어 대조 불가", ""])
        return lines
    unimplemented = route["소요기준"].isin(UNIMPLEMENTED_BASES).fillna(False)
    dropped = int((unimplemented & pd.to_numeric(route["소요대수"], errors="coerce").notna()).sum())
    lines.append(
        f"- 원천 소요기준 BOX·PCB 경로 행 가운데 값이 든 {dropped:,}행은 뺐다"
        "(신규가 아직 세지 않는다)"
    )
    compared = route.loc[~unimplemented].copy()
    compared["_원천행"] = np.arange(len(compared))
    metric = REQUIREMENT_METRIC
    finest = [*legacy_grain(contract), *REQB_COLUMNS]
    month_process = ["생산계획년월", "공정", "소요기준"]
    results = [
        _guarded(
            f"{ROUTE_KEY_LABEL} · 같은 경로 반복을 접음",
            lambda: _route_path_comparison(compared, required, contract),
        ),
        _guarded(
            "월×공정×소요기준 · 접음",
            lambda: compare_metric(
                compared, required, metric, contract, keys=month_process, grain=finest
            ),
        ),
        _guarded(
            "월×공정×소요기준 · 접지 않고 행마다 더함",
            lambda: compare_metric(
                compared,
                required,
                metric,
                contract,
                keys=month_process,
                grain=[*month_process, "_원천행"],
            ),
        ),
    ]
    by_basis = results[1].comparison
    if by_basis is not None:
        for basis in DEMAND_BASES:
            part = by_basis.loc[by_basis["소요기준"].astype("string").eq(basis)]
            if not part.empty:
                results.append(
                    ComparisonResult(label=f"└ 접음 · 소요기준 {basis}", comparison=part)
                )
    lines.extend(["", *_table(_DIFFERENCE_HEADERS, [_difference_row(r) for r in results]), ""])
    ratio_rows = [
        _ratio_row(f"기존÷신규 · {r.label}", ratio_distribution(r.comparison))
        for r in results[:3]
        if r.comparison is not None
    ]
    if ratio_rows:
        lines.extend([*_table(_RATIO_HEADERS, ratio_rows), ""])
    path = results[0].comparison
    if path is None:
        requirement_note.append(_short(results[0].failure))
    else:
        spread = difference_distribution(path)
        requirement_note.append(_percent(spread.maximum, 2))
        try:
            # 무리 수도 가르기와 같은 `ratio_groups` 다 — 둘 다 이 안에서 재야 실패가 이 절에
            # 머문다.
            groups = ratio_groups(path)
            requirement_note.append(f"{groups.size(SUSPECT_GROUP):,}")
            lines.extend(_ratio_breakdown(path, compared, required, tables, finest, groups))
        except Exception as exc:  # 가르기가 실패해도 아래 절은 계속 잰다
            if len(requirement_note) < 3:
                requirement_note.append(_failure(exc))
            lines.extend([f"- ≈60 배 가르기 {_failure(exc)}", ""])
        # 끝 칸 — 경로 키 대조의 Σ신규÷Σ기존(표 첫 줄과 같은 값).
        requirement_note.append(f"Σ {_ratio(spread.sum_ratio)}")
    zero_lines, zero_notes = _zero_legacy_section(path, results[0].failure, tables)
    lines.extend(zero_lines)
    notes.extend([_note("8-2R", *requirement_note), *zero_notes, *left_out_notes])
    return lines


# ---------------------------------------------------------------------------------- 8-2Z
#
# 소요대수 경로 키 대조의 「기존 0·신규 있음」 키(`legacy_comparison.zero_legacy_split`)를 측정률
# 상태 × Area × `WF 구분` 으로 가르는 정보 줄이다 — 계산이 1.0 으로 메우는 빈 값 · 행 없음(값 0 은
# 소요 0)과 「기존 0 = 소요 0」 이 맞서는지, 예외 공정 경로인지 가를 칸. 판정 · 기대는 없다.

# 본문 표에 싣는 무리 — 키 많은 차례로 이만큼, 나머지는 위 수에만 든다.
ZERO_GROUP_ROWS: Final = 40
# 측정률 상태 낱말(`RATIO_STATES` 차례). 요약 칸은 앞 셋(0 / 빈 값 / 행 없음)만 싣는다.
RATIO_STATE_LABELS: Final[dict[str, str]] = {
    "zero": "값 0",
    "blank": "빈 값",
    "missing": "행 없음",
    "positive": "양수",
    "negative": "음수",
}
_NOTE_STATES: Final = ("zero", "blank", "missing")


def zero_legacy_note(split: ZeroLegacySplit) -> str:
    """요약 `8-2Z` — `키 n · 몫 x% · L a/b/c · W d/e/f`(L · W 는 Lot · WF 측정률이 0 / 빈 값 / 행
    없음인 키 수 — 범례 런북 8-6)."""

    def triple(states: tuple[tuple[str, int], ...]) -> str:
        counted = dict(states)
        return "/".join(f"{counted[state]:,}" for state in _NOTE_STATES)

    return _note(
        "8-2Z",
        f"키 {split.keys:,}",
        f"몫 {_percent(split.share, 2)}",
        f"L {triple(split.lot)}",
        f"W {triple(split.wf)}",
    )


def _state_cells(states: tuple[tuple[str, int], ...]) -> str:
    return " · ".join(f"{RATIO_STATE_LABELS[state]} {count:,}" for state, count in states)


def _zero_legacy_lines(split: ZeroLegacySplit) -> list[str]:
    lines = [
        f"- 키 {split.keys:,} · 신규 몫 {_percent(split.share, 2)} · Lot 측정률 — "
        f"{_state_cells(split.lot)} · WF측정률 — {_state_cells(split.wf)}",
    ]
    if split.other_divisions:
        lines.append(f"- `WF 구분` 그 밖 {split.other_divisions:,}종(이름은 찍지 않는다)")
    if not split.groups:
        return [*lines, ""]
    rows = [
        [
            RATIO_STATE_LABELS[group.lot],
            RATIO_STATE_LABELS[group.wf],
            group.area or "그 밖",
            group.division or "그 밖",
            f"{group.keys:,}",
            _percent(group.share, 2),
        ]
        for group in split.groups[:ZERO_GROUP_ROWS]
    ]
    headers = ["Lot 측정률", "WF측정률", "Area", "`WF 구분`", "키", "신규 몫"]
    lines.extend(["", *_table(headers, rows), ""])
    rest = len(split.groups) - ZERO_GROUP_ROWS
    if rest > 0:
        lines.extend(
            [
                f"- 키 많은 차례로 {ZERO_GROUP_ROWS} 무리만 — 나머지 {rest:,} 무리는 위 수에만",
                "",
            ]
        )
    return lines


def _zero_legacy_section(
    path: pd.DataFrame | None, failure: str | None, tables: dict[str, pd.DataFrame]
) -> tuple[list[str], list[str]]:
    """(본문, 요약 `8-2Z`) — 경로 키 대조가 없으면 그 까닭만, 멈춰도 그 칸에 머문다."""
    lines = [
        "**기존 0 · 신규 있음 키** — 위 경로 키 대조에서 기존이 0 인데 신규가 있는 키를 측정률 "
        "상태(리비전 표 값 — 계산이 빈 값 · 행 없음을 1.0 으로 메우기 전, 값 0 은 소요 0) × Area × "
        "`WF 구분` 으로 가른다. 신규 몫은 그 키 신규 합 ÷ 대조 신규 전체 합(정보 — 판정 없음).",
        "",
    ]
    if path is None:
        shown = _short(failure)
        return [*lines, f"- 경로 키 대조가 없어 재지 않았다 — {shown}", ""], [_note("8-2Z", shown)]
    try:
        split = zero_legacy_split(path, tables, (*DECLARED_DIVISIONS, TOP_DUMMY_DIVISION))
        body = _zero_legacy_lines(split)
        note = zero_legacy_note(split)
    except Exception as exc:  # 이 칸이 멈춰도 8-2R 과 다음 절은 잰다
        return [*lines, f"- 기존 0 · 신규 있음 가름 — {_failure(exc)}", ""], [
            _note("8-2Z", _failure(exc))
        ]
    return [*lines, *body], [note]


@dataclass(frozen=True)
class StReference:
    """ST 정의 대조를 대신 본 리비전 — 그 `RQ_UPEH` 와 저장 차례(만든 시각 차례, 1 이 처음 저장한
    리비전) `order` / 전체 리비전 수 `total`. 이름·번호 대신 차례만 찍는다."""

    upeh: pd.DataFrame
    order: int
    total: int


# 대신 볼 리비전 후보 — UPEH·ST 가 둘 다 양수이고 Area 가 MI 일 수 있는 행이 하나라도 있는 리비전.
# Area 맞춤의 끝 판정은 파이썬 `match_key`(앞뒤 공백 · 대소문자)가 한다 — SQL 은 그보다 넓게만
# 거른다(`mi` 를 품은 값). Main 행만 양수인 리비전마다 `RQ_UPEH` 전체를 읽지 않게 한다.
_ST_CANDIDATES_SQL: Final = (
    "SELECT DISTINCT revision_id FROM rev_data.{table} "
    'WHERE TRY_CAST("UPEH" AS DOUBLE) > 0 AND TRY_CAST("ST" AS DOUBLE) > 0 '
    """AND lower("Area_Name") LIKE '%mi%'"""
)


def _mi_agreement(upeh: pd.DataFrame) -> tuple[pd.Series, pd.Series] | None:
    """(UPEH × ST ÷ 60 이 선 행, 그 행의 Area 맞댐 값). 칸이 없으면 None."""
    if not {"Area_Name", "UPEH", "ST"} <= set(upeh.columns):
        return None
    agreement = time_agreement(upeh).dropna()
    return agreement, match_key(upeh["Area_Name"]).loc[agreement.index]


def _mi_rows(upeh: pd.DataFrame) -> int:
    found = _mi_agreement(upeh)
    return 0 if found is None else int(found[1].eq("mi").sum())


def load_st_reference(session: Session) -> StReference | str | None:
    """리비전 1 에 UPEH·ST 가 둘 다 양수인 MI 행이 없을 때 ST 정의 대조가 대신 볼 리비전.

    가장 최근에 저장한 리비전부터 거꾸로 보아 그런 MI 행이 있는 첫 리비전이다(리비전 1 은 뺀다).
    없으면 None, 읽다 멈추면 그 실패 종류 글. 원천에 ST 가 빈 리비전 1 만으로는 정의 대조가 판정
    불가였다(`202610231430` 리뷰 사외 요청 5).
    """
    connection = session.simulation
    source = session._source
    if connection is None or source is None:
        return None
    table = REVISION_TABLES["RQ_UPEH"]
    try:
        ordered = connection.execute(
            "SELECT revision_id FROM app_meta.scenario_revision ORDER BY created_at, revision_id"
        ).fetchall()
        candidates = {
            str(row[0])
            for row in connection.execute(_ST_CANDIDATES_SQL.format(table=quote(table))).fetchall()
        }
        revisions = [str(row[0]) for row in ordered]
        fill = _before_custom(connection)
        for position in range(len(revisions) - 1, -1, -1):
            revision_id = revisions[position]
            if revision_id == source.revision_id or revision_id not in candidates:
                continue
            upeh = load_frame(
                connection,
                schema="rev_data",
                table_name=table,
                owner_column="revision_id",
                owner_id=revision_id,
            )
            if fill:
                upeh = custom_blank_filled({"RQ_UPEH": upeh})["RQ_UPEH"]
            if _mi_rows(upeh):
                return StReference(upeh=upeh, order=position + 1, total=len(revisions))
    except (duckdb.Error, RuntimeError) as exc:
        return _failure(exc)
    return None


def _st_definition_lines(
    tables: dict[str, pd.DataFrame],
    notes: list[str] | None = None,
    *,
    reference: Callable[[], StReference | str | None] | None = None,
) -> list[str]:
    """ST 정의 대조(참고) — `RQ_UPEH` 에서 UPEH·ST 가 둘 다 양수인 행의 UPEH × ST ÷ 60 을 MI·Main
    으로 나눠 찍는다.

    `RQ_UPEH` 의 MI 행 ST 는 한 개당 분이다(정의). 두 칸이 같은 처리 속도를 적었으면 1 근처이고,
    MI 쪽이 벗어나면 원천 입력이 정의와 다르다는 신호다. 계산이 쓰는 ST 는 MI 행뿐이라 MI 를 앞에
    따로 두고, ST 가 계산에 들지 않는 Main 행은 뒤에 참고로만 둔다 — 한 분포로 섞으면 Main 에 다른
    뜻으로 실린 ST 가 MI 분포를 가린다. 판정하지 않고 행 수와 분포만 찍는다. ≈60 가르기와 달리
    소요대수 대조가 없어도 늘 찍는다.

    리비전 1 에 그런 MI 행이 없으면(원천에 ST 가 빈 리비전) `reference` 가 내는 리비전(가장 최근에
    저장한 리비전 가운데 그런 MI 행이 있는 것)으로 한 줄을 더 찍는다. 요약은 첫 칸이 늘 리비전 1 의
    MI 행 수이고, 대신 본 것이 있으면 `대신 k/N` 칸 뒤에 그 리비전의 MI 세 칸이 붙는다.
    """
    head = "- ST 정의 대조(참고) — 리비전 1 `RQ_UPEH` 의 UPEH × ST ÷ 60(ST 는 분 단위라 기대 1)"
    notes = [] if notes is None else notes
    upeh = tables.get("RQ_UPEH")
    found = None if upeh is None else _mi_agreement(upeh)
    if upeh is None or found is None:
        lines = [f"{head} — 칸 없음"]
        mi_count: int | None = None
    else:
        agreement, area = found
        mi_count = int(area.eq("mi").sum())
        if agreement.empty:
            lines = [f"{head} — UPEH·ST 가 둘 다 양수인 행 0"]
        else:
            lines = [f"{head} — {' / '.join(_agreement_parts(agreement, area))}"]
    if mi_count:
        mi = agreement.loc[area.eq("mi")]
        near = int(mi.sub(1.0).abs().le(NEAR_TOLERANCE).sum())
        # 요약 — 「8-2T MI 행 · 중앙 · 1 ±5% 안」.
        notes.append(_note("8-2T", f"{mi_count:,}", _ratio(float(mi.median())), f"{near:,}"))
        return lines
    first = "-" if mi_count is None else "0"
    picked = reference() if reference is not None else None
    other = (
        "- ST 정의 대조(대신) — 리비전 1 에 UPEH·ST 가 둘 다 양수인 MI 행이 없어 가장 최근에 "
        "저장한 리비전 가운데 그런 MI 행이 있는 것"
    )
    if reference is None:
        notes.append(_note("8-2T", first))
    elif isinstance(picked, StReference):
        agreement, area = cast(tuple[pd.Series, pd.Series], _mi_agreement(picked.upeh))
        mi = agreement.loc[area.eq("mi")]
        near = int(mi.sub(1.0).abs().le(NEAR_TOLERANCE).sum())
        lines.append(
            f"{other}(저장 차례 {picked.order:,}/{picked.total:,})의 `RQ_UPEH` — "
            + " / ".join(_agreement_parts(agreement, area))
        )
        # 요약 — 「8-2T 0 · 대신 k/N · MI 행 · 중앙 · 1 ±5% 안」.
        notes.append(
            _note(
                "8-2T",
                first,
                f"대신 {picked.order:,}/{picked.total:,}",
                f"{len(mi):,}",
                _ratio(float(mi.median())),
                f"{near:,}",
            )
        )
    elif picked is None:
        lines.append(f"{other} — 없음")
        notes.append(_note("8-2T", first, "대신 없음"))
    else:
        lines.append(f"{other} — 찾지 못함 {picked}")
        notes.append(_note("8-2T", first, f"대신 {picked}"))
    return lines


def _agreement_parts(agreement: pd.Series, area: pd.Series) -> list[str]:
    """MI · Main(계산에 쓰지 않음) · 그 밖 — 한 리비전의 UPEH × ST ÷ 60 분포 칸들."""
    parts = [
        _agreement_part("MI", agreement.loc[area.eq("mi")]),
        _agreement_part("Main(계산에 쓰지 않음)", agreement.loc[area.eq("main")]),
    ]
    others = int((~area.isin(["mi", "main"])).sum())
    if others:
        parts.append(f"그 밖 {others:,}")
    return parts


def _agreement_part(label: str, values: pd.Series) -> str:
    """한 Area 의 UPEH × ST ÷ 60 — 행 수, p5·중앙·p95, 1 ±5% 안 행 수."""
    if values.empty:
        return f"{label} 0"
    near = int(values.sub(1.0).abs().le(NEAR_TOLERANCE).sum())
    p5, median, p95 = (float(np.quantile(values.to_numpy(), q)) for q in (0.05, 0.5, 0.95))
    return (
        f"{label} {len(values):,} · p5 · 중앙 · p95 {_ratio(p5)} · {_ratio(median)} · "
        f"{_ratio(p95)} · 1 ±{NEAR_TOLERANCE:.0%} 안 {near:,}"
    )


# 경로 없는 부하의 사유 → 짧은 이름. 사유는 코드 상수라 찍어도 실데이터 값이 아니다.
_UNROUTED_REASON_LABELS = {
    UNROUTED_KEY_MISMATCH_REASON: "키 어긋남",
    UNROUTED_UNKNOWN_PRODUCT_REASON: "REQB 에 없는 제품",
    UNROUTED_UNUSED_REASON: "규칙상 미사용",
}


def _left_out_lines(required: pd.DataFrame, notes: list[str] | None = None) -> list[str]:
    """소요대수에 들지 않은 수요 건수(저장·발행 검사가 알리고 목록 관리 「점검」 이 세는 것과 같은
    셈)와 경로 없는 부하의 갈래.

    경로 없는 부하는 사유·소요기준·WF 구분별 개수만 적는다. 세지 않는 「규칙상 미사용」(그 제품에 그
    소요기준·WF 구분 경로가 없음)도 따로 찍는다 — 세는 두 사유가 한 갈래에 몰려 있으면 아직 규칙으로
    가르지 못한 구조일 수 있어(경고가 늘 뜨는 잡음) 사외가 규칙을 정할 근거가 된다. 이름은 계약
    어휘(`KNOWN_BASES`·`DECLARED_DIVISIONS`)만 찍고 그 밖은 「그 밖」으로 묶는다.
    """
    counts = required_exclusion_counts(required)
    lines = [
        "- 소요대수에 들지 않은 수요(리비전 1 전체 기간) — 기준정보가 없어 부하량에서 빠진 계획 "
        f"{counts.excluded_plans:,} · 생산수량이 빈 계획 {counts.blank_plans:,} · 경로에 닿지 "
        f"않은 계획 부하 {counts.unrouted_loads:,} · 대당 Capa 없는 부하 경로 "
        f"{counts.excluded_routes:,}"
    ]
    notes = [] if notes is None else notes
    # 요약 — 「8-2X 기준정보 없음 · 생산수량 빈 · 경로에 닿지 않음 · 대당 Capa 없는 경로」.
    notes.append(
        _note(
            "8-2X",
            *(
                f"{value:,}"
                for value in (
                    counts.excluded_plans,
                    counts.blank_plans,
                    counts.unrouted_loads,
                    counts.excluded_routes,
                )
            ),
        )
    )
    unrouted = required.attrs.get(UNROUTED_LOADS_ATTR)
    if not isinstance(unrouted, pd.DataFrame) or unrouted.empty:
        return lines
    bases = {name.casefold(): name for name in KNOWN_BASES}
    divisions = {name.casefold(): name.upper() for name in DECLARED_DIVISIONS}
    divisions[""] = "(PKG)"
    reasons = (
        unrouted[UNROUTED_REASON_COLUMN]
        if UNROUTED_REASON_COLUMN in unrouted.columns
        else pd.Series(UNROUTED_KEY_MISMATCH_REASON, index=unrouted.index)
    )
    labels = pd.DataFrame(
        {
            "reason": reasons.map(_UNROUTED_REASON_LABELS).fillna("그 밖"),
            "basis": match_key(unrouted["소요기준"]).map(bases).fillna("그 밖"),
            "division": match_key(unrouted["WF 구분"]).map(divisions).fillna("그 밖"),
        }
    )
    groups = labels.groupby(["reason", "basis", "division"]).size().reset_index(name="count")
    branches = " · ".join(
        f"{reason} · {basis} · {division} {int(count):,}"
        for reason, basis, division, count in groups.itertuples(index=False)
    )
    lines.append(
        "  - 경로에 닿지 않은 계획 부하의 갈래(사유 · 소요기준 · WF 구분 → 개수, 규칙상 미사용은 "
        "세지 않음) " + branches
    )
    # 갈래 줄은 `8-2X` 셋째 칸(같은 수)에 접혔다 — 그 칸이 0 이 아닐 때만 갈래를 따로 싣는다
    # (2026-12-12 보드 답 · 정본은 전문을 못 본다).
    if counts.unrouted_loads:
        notes.append(_branch_note(groups, counts.unrouted_loads))
    return lines


# 요약의 갈래 이름 — 사유는 한 글자로 접는다(범례 런북 8-6). 소요기준·WF 구분 칸의 「그 밖」 은 `?`.
_REASON_KEYS: Final = {
    "키 어긋남": "K",
    "REQB 에 없는 제품": "P",
    "규칙상 미사용": "U",
    "그 밖": "?",
}
SUMMARY_BRANCHES: Final = 3


def _branch_note(groups: pd.DataFrame, unrouted_loads: int) -> str:
    """요약의 경로 갈래 줄 — 「8-2B 닿지 않음 = 큰 갈래 셋 + 그 밖 n갈래 m · U 규칙상 미사용」.

    세는 갈래(규칙상 미사용 밖)를 개수가 큰 차례로 셋까지 이름과 함께, 나머지는 갈래 수와 합만
    적는다 — 갈래가 몇 개든 줄 길이가 정해진다. 식의 합은 `경로에 닿지 않음` 이라 줄 안에서 검산이
    선다.
    """
    unused = _UNROUTED_REASON_LABELS[UNROUTED_UNUSED_REASON]

    def label(reason: str, basis: str, division: str) -> str:
        names = [
            _REASON_KEYS.get(reason, "?"),
            *("?" if n == "그 밖" else n for n in (basis, division)),
        ]
        return "·".join(names)

    counted = sorted(
        (
            (int(count), label(reason, basis, division))
            for reason, basis, division, count in groups.itertuples(index=False)
            if reason != unused
        ),
        key=lambda item: (-item[0], item[1]),
    )
    terms = [f"{name} {count:,}" for count, name in counted[:SUMMARY_BRANCHES]]
    rest = counted[SUMMARY_BRANCHES:]
    if rest:
        terms.append(f"그 밖 {len(rest):,}갈래 {sum(count for count, _ in rest):,}")
    unused_count = sum(
        int(count) for reason, *_, count in groups.itertuples(index=False) if reason == unused
    )
    return _note(
        "8-2B", f"{unrouted_loads:,} = " + (" + ".join(terms) or "0"), f"U {unused_count:,}"
    )


# ------------------------------------------------------------------ 8-2 소요대수 ≈60 배 가르기


def _ratio_breakdown(
    path: pd.DataFrame,
    route: pd.DataFrame,
    required: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
    grain: Sequence[str],
    groups: RatioGroups | None = None,
) -> list[str]:
    """경로 키 대조를 기존÷신규 ≈60·≈1·그 밖 세 무리로 나눠 어디서 60 배가 나는지 센다.

    사내 리뷰 202610071831~202610182227 의 ≈60 무리는 모두 MI 경로였고, `RQ_UPEH` 의 ST 를 분
    단위로 읽는 정의(2026-10-22)로 신규가 그 무리에 맞는다. 이 가르기는 ≈60 무리가 다시 나는지 보는
    감시다 — 나오면 다른 원인이라 판정하지 않고 속성·공정·산식 인자·원천 칸마다 개수와 분포를 낸다.
    """
    groups = ratio_groups(path) if groups is None else groups
    frame = groups.frame
    if groups.size(SUSPECT_GROUP) == 0:
        return [
            f"- ≈60 배 가르기 — 비율이 정의된 경로 키 {len(frame):,} 가운데 ≈60 이 없어 건너뛴다",
            "",
        ]
    link = RouteLink.build(frame, route)
    sizes = {group: groups.size(group) for group in RATIO_GROUPS}
    lines = [
        f"**소요대수 ≈60 배 가르기** — 위 `{ROUTE_KEY_LABEL}` 대조의 키를 기존÷신규 ≈60 · ≈1(각 ±"
        f"{NEAR_TOLERANCE:.0%}) · 그 밖 세 무리로 나눠 60 배가 어디서 나는지 개수로 본다. "
        "ST 를 분 단위로 읽는 정의 뒤에도 남은 무리다 — 판정하지 않는다.",
        "",
        f"- 비율이 정의된 경로 키 {len(frame):,} — ≈60 {sizes[SUSPECT_GROUP]:,}"
        f"(그 가운데 60 ±0.1% 안 {groups.tight:,}) · ≈1 {sizes[AGREE_GROUP]:,} · 그 밖 "
        f"{sizes[OTHER_GROUP]:,} · 비율이 정의되지 않은 키 {groups.undefined:,}",
        "",
        "무리마다 속성별 키 수 — 한 줄에 몰리면 그 속성이 60 배를 가른다. WF 구분은 계약 어휘만 "
        "이름을 적고 나머지는 종류 수만 적는다.",
        "",
        *_table(["속성", *RATIO_GROUPS], _group_attribute_rows(frame)),
        "",
    ]
    lines.extend(_process_split_lines(frame, link))
    lines.extend(_formula_input_lines(frame, required, tables, link, route, grain))
    lines.extend(_route_category_lines(link, route))
    return lines


def _group_attribute_rows(frame: pd.DataFrame) -> list[list[str]]:
    group = frame[GROUP_COLUMN]

    def row(label: str, mask: pd.Series) -> list[str]:
        return [label, *(_count(int((mask & group.eq(name)).sum())) for name in RATIO_GROUPS)]

    rows = [row("키", pd.Series(True, index=frame.index))]
    basis = match_key(normalize_demand_basis(frame["소요기준"]))
    for name in DEMAND_BASES:
        mask = basis.eq(name.casefold())
        if mask.any():
            rows.append(row(f"소요기준 {name}", mask))
    area = match_key(frame["Area_Name"])
    for name in AREA_NAMES:
        mask = area.eq(name.casefold())
        if mask.any():
            rows.append(row(f"{name} 경로", mask))
    division = match_key(frame["WF 구분"])
    declared = {name.casefold(): name for name in DECLARED_DIVISIONS}
    for key, name in declared.items():
        mask = division.eq(key)
        if mask.any():
            rows.append(row(f"WF 구분 {name.upper()}", mask))
    others = ~division.isin(set(declared))
    if others.any():
        rows.append(row(f"WF 구분 그 밖({division.loc[others].nunique():,}종)", others))
    return rows


def _process_split_lines(frame: pd.DataFrame, link: RouteLink) -> list[str]:
    consistency = process_consistency(frame)
    lines = [
        f"- 공정 {consistency.processes:,}개 — 키가 전부 ≈60 {consistency.all_suspect:,} · 전부 ≈1 "
        f"{consistency.all_agree:,} · 전부 그 밖 {consistency.all_other:,} · **≈60 과 ≈1 이 섞임 "
        f"{consistency.mixed:,}** · ≈60·≈1 하나와 그 밖이 섞임 {consistency.partly_other:,}",
        "",
    ]
    if consistency.mixed == 0:
        return lines
    candidates = frame.copy()
    splitters = list(SPLIT_ATTRIBUTES)
    for column in ROUTE_SPLITTERS:
        if not link.texts(column).empty:
            candidates[column] = link.labels(column)
            splitters.append(column)
    rows = [
        [f"`{count.attribute}`", _count(count.splits), _count(count.fails), _count(count.trivial)]
        for count in split_mixed_processes(candidates, splitters)
    ]
    lines.extend(
        [
            f"≈60 과 ≈1 이 섞인 공정 {consistency.mixed:,}개를 무엇이 가르나 — 공정 안에서 "
            "그 칸 값마다 무리가 하나뿐이면 「가름」, 값이 키마다 달라 저절로 갈린 것은 "
            "「자명」(증거가 못 된다).",
            "",
            *_table(["칸", "가름", "못 가름", "자명"], rows),
            "",
        ]
    )
    return lines


def _reach_label(item: FormulaInput) -> str:
    if item.area is not None:
        return item.area
    if item.bases:
        return "·".join(item.bases)
    return "전부"


def _over(value: float | None, base: float | None) -> float | None:
    """값 ÷ 바탕 — 바탕이 없거나 0 이면 None(칸은 `-`)."""
    if value is None or base is None or base == 0:
        return None
    return value / base


def _spread_cell(quantiles: Quantiles, base: float | None, *, volume: bool) -> str:
    """무리의 p5 · 중앙 · p95 를 바탕(≈1 무리 중앙)으로 나눈 비 — 원 값은 찍지 않는다."""
    if quantiles.keys == 0:
        return "-"
    if volume:
        return "(물량)"
    return " · ".join(
        _ratio(_over(value, base)) for value in (quantiles.p5, quantiles.median, quantiles.p95)
    )


def _input_row(
    label: str,
    reach: str,
    spread: dict[str, Quantiles],
    *,
    volume: bool = False,
    check: ScalingCheck | None = None,
    as_is: bool = False,
) -> list[str]:
    """산식 인자 한 줄. 분포 칸은 ≈1 무리 중앙에 견준 비다 — 인자의 원 값(UPEH · Net Die 같은
    것)은 찍지 않는다. 정의상 1 근처여야 하는 비 줄(`as_is`)만 비를 그대로 싣는다."""
    other = spread[OTHER_GROUP]
    base = 1.0 if as_is else spread[AGREE_GROUP].median
    return [
        label,
        reach,
        f"{spread[SUSPECT_GROUP].keys:,} / {spread[AGREE_GROUP].keys:,}",
        _spread_cell(spread[SUSPECT_GROUP], base, volume=volume),
        _spread_cell(spread[AGREE_GROUP], base, volume=volume),
        "(물량)" if volume and other.keys else _ratio(_over(other.median, base)),
        _ratio(median_ratio(spread)),
        "-" if check is None else f"{check.fixed:,} / {check.applicable:,}",
        "-" if check is None else _count(check.collateral),
    ]


_INPUT_HEADERS: Final = (
    "인자",
    "걸리는 곳",
    "값 있는 키 ≈60 / ≈1",
    "≈60 p5 · 중앙 · p95 (÷ ≈1 중앙)",
    "≈1 p5 · 중앙 · p95 (÷ ≈1 중앙)",
    "그 밖 중앙 (÷ ≈1 중앙)",
    "중앙 ≈60÷≈1",
    "60 배로 고침",
    "같이 어긋남",
)


def _formula_input_lines(
    frame: pd.DataFrame,
    required: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
    link: RouteLink,
    route: pd.DataFrame,
    grain: Sequence[str],
) -> list[str]:
    inputs = attach_formula_inputs(frame, required, tables)
    rows: list[list[str]] = []
    for item in FORMULA_INPUTS:
        reach = input_applies(inputs, item)
        rows.append(
            _input_row(
                item.label,
                _reach_label(item),
                group_spread(inputs, inputs[item.label].where(reach)),
                volume=item.volume,
                check=scaling_check(inputs, item.keys, reach),
            )
        )
    load = pd.to_numeric(inputs["부하량"], errors="coerce").astype("float64")
    run_day = pd.to_numeric(inputs["RUN_DAY"], errors="coerce").astype("float64")
    daily_load = (load / run_day).where(run_day.gt(0) & load.gt(0))
    daily_need = folded_route_totals(inputs, route, "일 필요", grain)
    # (이름, 값, 비 그대로) — 정의상 1 근처여야 하는 두 비 줄만 그대로 싣는다.
    derived: list[tuple[str, pd.Series, bool]] = [
        ("환산_UPEH (CHIP·PKG ÷1000)", hourly_rate(inputs), False),
        ("UPEH × ST ÷ 60 (둘 다 있는 키 — 정의대로면 1, 비 그대로)", time_agreement(inputs), True),
        ("원천 `일 필요` ÷ (부하량 ÷ RUN_DAY) (비 그대로)", daily_need / daily_load, True),
        *[(f"원천 `{column}`", link.numbers(column), False) for column in ROUTE_NUMBERS],
    ]
    rows.extend(
        _input_row(label, "-", group_spread(inputs, values), as_is=as_is)
        for label, values, as_is in derived
    )
    return [
        "산식 인자 — 무리별 p5 · 중앙 · p95 를 ≈1 무리 중앙에 견준 비(원 값은 찍지 않는다)와 "
        "중앙의 비(≈60 ÷ ≈1 이 60 이나 0.0167 근처면 "
        "그 인자가 단위째 다르다). 「60 배로 고침」은 ≈1 키가 쓰지 않는 인자 값만 신규가 60 배가 "
        "되는 쪽으로 고쳐 다시 계산했을 때 ≈1 이 되는 ≈60 키 / 그 인자가 걸리는 ≈60 키(분모가 "
        "첫 줄의 ≈60 전체보다 작으면 그 인자는 ≈60 무리 일부에만 걸린다), 「같이 어긋남」은 ≈60 "
        "키가 쓰는 인자 값을 모두 고치면 함께 ≈1 을 벗어나는 ≈1 키다. 고침이 ≈60 전체이고 "
        "어긋남이 0 인 인자만 혼자서 60 배를 설명한다(산식이 곱이라 키 하나로는 어느 인자든 "
        "맞춰진다). 공정마다 무리가 하나뿐이면 공정 단위보다 잘게 정해지는 인자는 모두 그렇게 "
        "보인다 — 그때 가르는 것은 공정을 넘어 값을 나눠 쓰는 부하량·제품 단위 인자와 위 표들이다.",
        "",
        *_table(_INPUT_HEADERS, rows),
        "",
        "- 상수(하루 24시간 · MI 의 60 ÷ ST · CHIP·PKG 의 ÷1000)는 인자 값처럼 가를 수 없다 — "
        "60 은 MI, ÷1000 은 CHIP·PKG 에만 걸리므로 위 속성 표의 Main/MI·소요기준 줄이 그 "
        "답이다. `원천 …` 줄은 기존 시스템이 실어 보낸 값이라 신규 산식에 없다 — `일 필요` 가 "
        "하루 부하라면 그 줄이 ≈60 무리에서도 1 근처일 때 60 배는 부하가 아니라 능력(대당 Capa) "
        "쪽에 있다.",
        "",
    ]


def _route_category_lines(link: RouteLink, route: pd.DataFrame) -> list[str]:
    rows: list[list[str]] = []
    for column in ROUTE_CATEGORIES:
        label = f"`{column}`"
        if column not in route.columns:
            rows.append([label, "원천에 컬럼 없음", *["-"] * 4])
            continue
        contrast = link.contrast(column)
        if contrast is None:
            rows.append([label, "값 없음", *["-"] * 4])
            continue
        distinct = contrast.distinct
        rows.append(
            [
                label,
                " / ".join(f"{distinct[group]:,}" for group in RATIO_GROUPS),
                _count(contrast.shared),
                f"{contrast.suspect_only:,} ({contrast.suspect_only_keys:,}키)",
                _count(contrast.agree_only),
                _ratio(contrast.numeric_ratio),
            ]
        )
    return [
        "원천 범주 칸 — 무리별 값 종류 수만 센다(값은 적지 않는다). ≈60 에만 있는 값이 ≈60 키 "
        "대부분을 덮으면 그 칸(설비 모델·시간 표기 등)이 60 배를 가른다. 숫자로 읽히는 값은 무리 "
        "중앙의 비도 본다.",
        "",
        *_table(
            [
                "원천 칸",
                "값 종류 ≈60 / ≈1 / 그 밖",
                "≈60·≈1 둘 다",
                "≈60 에만(그 값을 가진 ≈60 키)",
                "≈1 에만",
                "숫자 중앙 ≈60÷≈1",
            ],
            rows,
        ),
        "",
    ]


# ------------------------------------------------------------------ 8-2 Wafer 경로 값 가르기


@dataclass(frozen=True)
class Required:
    """리비전 1 로 다시 계산한 `RQ_REQB` 행별 결과. 실패하면 멈춘 단계(`대당 Capa` · `소요대수`)와
    예외 종류, 기준정보 연결 오류(`ReferenceJoinError`)면 그 꼴(개수 · 컬럼 이름만)이 남는다."""

    frame: pd.DataFrame | None
    failure: str | None = None
    step: str = ""
    problem: ReferenceJoinProblem | None = None


def _stopped(step: str, exc: BaseException) -> Required:
    """멈춘 계산 — 6-3 a(`inspect_revision_calculations._failed`)처럼 꼴은 예외가 든 것만 든다."""
    problem = exc.problem if isinstance(exc, ReferenceJoinError) else None
    return Required(frame=None, failure=_failure(exc), step=step, problem=problem)


def _shape_name(required: Required) -> str:
    """멈춘 계산의 꼴 칸(8-2D · 8-2R) — 6-3 a 갈래 표 `꼴` 칸과 같은 이름(개수 없이), 없으면 `-`."""
    return NO_SHAPE if required.problem is None else required.problem.label


def _calculate_required(
    tables: dict[str, pd.DataFrame], route_exceptions: RouteLoadDeclaration
) -> Required:
    """대당 Capa → 소요대수. 기준정보 오류면 계산이 멈춘다 — 멈춘 단계와 종류 · 꼴만 적는다."""
    try:
        unit_capacity = _unit_capacity(tables)
    except Exception as exc:  # 문구에는 키 값이 실린다
        return _stopped("대당 Capa", exc)
    try:
        return Required(frame=_required_from(tables, unit_capacity, route_exceptions))
    except Exception as exc:  # 문구에는 키 값이 실린다
        return _stopped("소요대수", exc)


def _wafer_route_tables(cells: RouteCells) -> list[str]:
    split_rows = [
        [f"`{count.attribute}`", _count(count.splits), _count(count.fails), _count(count.trivial)]
        for count in split_route_cells(cells)
    ]
    fold_rows: list[list[str]] = []
    for factor in WAFER_ROUTE_FACTORS:
        fold = fold_route_cells(cells, route_factor_values(cells.frame, factor), label=factor.label)
        fold_rows.append(
            [
                f"`{fold.label}`",
                _count(fold.testable),
                _count(fold.constant),
                _count(fold.divided),
                _count(fold.multiplied),
            ]
        )
    result_rows: list[list[str]] = []
    for factor in WAFER_ROUTE_RESULTS:
        result = fold_route_result(cells, factor)
        inverse, forward = _count(result.inverse), _count(result.forward)
        result_rows.append(
            [
                f"`{result.label}`",
                _count(result.testable),
                _count(result.constant),
                _count(result.equal),
                "-" if result.additive else inverse,
                "-" if result.additive else forward,
                inverse if result.additive else "-",
                forward if result.additive else "-",
            ]
        )
    return [
        "갈리는 칸을 무엇이 가르나 — 칸 안에서 그 칸 값마다 `WF수(매)` 가 한 값이면 "
        "「가름」, 칸 값이 행마다 달라 저절로 그렇게 된 것은 「자명」(증거가 못 된다).",
        "",
        *_table(["칸", "가름", "못 가름", "자명"], split_rows),
        "",
        "경로 칸으로 나누거나 곱하면 한 값이 되나 — 갈리는 칸 가운데 모든 행에 그 칸 "
        "값(양수)이 있는 칸만 본다. 「÷ 로 한 값」이 `값이 다 있는 칸` − `칸 안에서 한 값` 에 "
        "가까우면 원천 경로 값 = 계획 줄 값 × 그 칸이다(칸 안의 비만 보므로 그 칸의 "
        "단위·배율과 무관하다). 같이 움직인다는 뜻이지 원인이라는 뜻은 아니다.",
        "",
        *_table(
            [
                "경로 칸",
                "값이 다 있는 칸",
                "칸 안에서 한 값(가를 수 없음)",
                "÷ 로 한 값",
                "× 로 한 값",
            ],
            fold_rows,
        ),
        "",
        "결과 칸 — 기존 시스템이 경로마다 실어 보낸 결과라 원천 경로 값에서 만들어졌을 수 "
        "있다(인과 "
        "방향을 모른다). 한 값이 되어도 설명이 아니라 같이 움직인다는 뜻이다. `값과 같은 칸` 은 "
        "그 칸이 곧 "
        "경로 값인 칸이라 나머지 칸에서 뺐다. `TEST WF수(매)` 는 같은 단위라 빼기·더하기로 본다.",
        "",
        *_table(
            [
                "결과 칸",
                "값이 다 있는 칸",
                "칸 안에서 한 값",
                "값과 같은 칸",
                "÷ 로 한 값",
                "× 로 한 값",
                "− 로 한 값",
                "+ 로 한 값",
            ],
            result_rows,
        ),
        "",
    ]


def _wafer_route_comparison(
    core: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
    required: Required,
    grain: Sequence[str],
    contract: CoreDataContract,
    note: list[str] | None = None,
) -> list[str]:
    """`note` 에는 전송용 요약의 Wafer 경로 줄 조각(맞대기 차이율·가장 잘 따라가는 칸)을 더한다."""
    column = "WF수(매)"
    note = [] if note is None else note
    if required.frame is None:
        note.append(_short(required.failure))
        return [f"- 신규 계산 {required.failure} — 경로 키로 맞대지 않았다", ""]
    route = _route_frame(core)
    wf_route = route.loc[route["소요기준"].eq("WF").fillna(False).astype(bool)]
    fresh = required.frame
    wf_fresh = fresh.loc[
        normalize_demand_basis(fresh["소요기준"]).eq("WF").fillna(False).astype(bool)
    ].copy()
    finest = [*grain, *REQB_COLUMNS]

    def compared(new_column: str) -> pd.DataFrame:
        if new_column not in wf_fresh.columns:
            wf_fresh[new_column] = measured_wafer_load(wf_fresh, tables)
        metric = LegacyMetric(label="Wafer 경로", legacy_column=column, new_column=new_column)
        return compare_metric(wf_route, wf_fresh, metric, contract, keys=REQB_COLUMNS, grain=finest)

    results = [
        _guarded(f"WF {ROUTE_KEY_LABEL} · 신규 `부하량`", lambda: compared("부하량")),
        _guarded(
            f"WF {ROUTE_KEY_LABEL} · 신규 `부하량 × Lot 측정률 × WF측정률`",
            lambda: compared("측정 반영 부하량"),
        ),
    ]
    lines = [
        f"신규와 {with_direction_particle(ROUTE_KEY_LABEL)} 맞대기 — 소요기준 WF 경로만"
        "(CHIP·PKG 경로의 `부하량` 은 Wafer 가 아니다). 같은 경로 반복은 접고 Pack Code 는 "
        "더한다(소요대수와 같은 접기). 둘째 줄은 측정률을 부하 쪽으로 옮긴 값이다(소요대수가 "
        "실제로 나누는 부하).",
        "",
        *_table(_DIFFERENCE_HEADERS, [_difference_row(result) for result in results]),
        "",
    ]
    ratio_rows = [
        _ratio_row(f"기존÷신규 · {result.label}", ratio_distribution(result.comparison))
        for result in results
        if result.comparison is not None
    ]
    if ratio_rows:
        lines.extend([*_table(_RATIO_HEADERS, ratio_rows), ""])
    path = results[0].comparison
    if path is None:
        note.append(_short(results[0].failure))
        return lines
    note.append(_percent(difference_distribution(path).median, 2))
    frame = ratio_groups(path).frame
    link = RouteLink.build(frame, wf_route)
    rows: list[list[str]] = []
    best: FactorAgreement | None = None
    for factor in WAFER_ROUTE_FACTORS:
        agreement = factor_agreement(frame, route_factor_by_key(link, factor), label=factor.label)
        if agreement.off_one and (
            best is None
            or agreement.near_factor * best.off_one > best.near_factor * agreement.off_one
        ):
            best = agreement
        rows.append(
            [
                f"`{agreement.label}`",
                _count(agreement.keys),
                _count(agreement.off_one),
                _count(agreement.near_factor),
                _count(agreement.near_inverse),
                _count(agreement.near_one),
            ]
        )
    lines.extend(
        [
            "기존÷신규(`부하량`)가 경로 칸을 따라가나 — 경로 키마다 그 키 원천 경로 행의 칸 "
            f"값(중앙)과 견준다. **이 표의 ≈ 는 ±{TIGHT_TOLERANCE:.1%}** 다(위 표들의 "
            f"±{NEAR_TOLERANCE:.0%} 가 아니다). `≈ 칸` 이 `칸 ≠1 인 키` 에 가까우면 원천 경로 "
            "값 = 신규 계획 줄 Wafer × 그 칸이다.",
            "",
            *_table(
                ["경로 칸", "키", "칸 ≠1 인 키", "그 가운데 기존÷신규 ≈ 칸", "≈ 1÷칸", "≈1"],
                rows,
            ),
            "",
        ]
    )
    # 가장 잘 따라가는 칸 — 칸 ≠1 인 키가 없으면 「-」, 어느 칸도 따라가지 않으면 「0」.
    if best is None:
        note.append("-")
    elif best.near_factor == 0:
        note.append("0")
    else:
        note.append(f"{best.label} {best.near_factor:,}/{best.off_one:,}")
    return lines


def _wafer_route_section(
    core: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
    required: Required,
    grain: Sequence[str],
    contract: CoreDataContract,
    notes: list[str] | None = None,
) -> list[str]:
    """Wafer `WF수(매)` 를 경로 단위로 본다(2026-10-10 사용자 결정).

    원천 안에서 경로 값이 무엇으로 갈리는지 가르고, 신규 계산과 경로 키(`REQB_COLUMNS`)로 맞댄다.
    """
    column = "WF수(매)"
    notes = [] if notes is None else notes
    lines = [
        "**Wafer `WF수(매)` 경로 값** — 위 표의 Wafer `값 불일치` 는 계획 줄 × WF 구분 안에서 "
        "경로 행마다 `WF수(매)` 가 갈려서다(계획 줄 값이 아니라 경로 값). 신규 계산에는 경로마다 "
        "갈리는 Wafer 값이 없다 — 소요기준 WF 경로의 `부하량` 은 계획 줄(Pack Code 합산) × "
        "WF 구분의 Wafer 부하량을 그 계획 줄의 모든 WF 경로에 같은 값으로 붙인 것이고, 측정률은 "
        "대당 Capa 의 분모로만 든다. 그래서 원천 경로 값이 무엇으로 갈리는지를 개수로 가른다.",
        "",
    ]
    if not _filled(core, column):
        notes.append(_note("8-2W", "빔"))
        return [*lines, "- 원천 `WF수(매)` 가 비어 있다", ""]
    spread, cells = route_cells(core, column, grain)
    lines.extend(
        [
            f"- 계획 줄 × WF 구분 칸 {spread.cells:,} 가운데 값이 갈리는 칸 {spread.split:,}(위 "
            f"`값 불일치` 가 여기서 난다) · 경로 행(Area_Name 있음)·양수만 남기면 칸 "
            f"{spread.route_cells:,} 가운데 ±{ROUTE_SPLIT_TOLERANCE:.1%} 를 넘게 갈리는 칸 "
            f"**{spread.route_split:,}** — 아래 두 표는 이 칸만 본다",
            "",
        ]
    )
    if spread.route_split:
        lines.extend(_wafer_route_tables(cells))
    # 요약 — 「8-2W 갈리는 칸/경로 칸 · 맞대기 차이율 중앙 % · 가장 잘 따라가는 칸 ≈칸/칸≠1」.
    note = [f"{spread.route_split:,}/{spread.route_cells:,}"]
    lines.extend(_wafer_route_comparison(core, tables, required, grain, contract, note))
    notes.append(_note("8-2W", *note))
    return lines


def _with_raw_columns(
    core: pd.DataFrame, raw: pd.DataFrame, columns: Sequence[str]
) -> pd.DataFrame:
    """파생 프레임이 떨어뜨린 원천 칸(`메이커`·`모델명` 등)을 행 번호(index)로 맞춰 되붙인다.

    파생 프레임은 CS 가 빈 행을 빼되 원천 행 번호를 그대로 둔다 — 남은 행이 모두 원천에 있으면
    붙인다.
    """
    missing = [column for column in columns if column not in core and column in raw]
    if not missing or not _rows_in_raw(core, raw):
        return core
    return core.assign(**{column: raw.loc[core.index, column] for column in missing})


def _rows_in_raw(core: pd.DataFrame, raw: pd.DataFrame) -> bool:
    """파생 프레임의 행 번호가 모두 원천에 있는가. CS 가 빈 행을 뺀 프레임도 참이다."""
    return raw.index.is_unique and bool(core.index.isin(raw.index).all())


def _pcb_section(raw: pd.DataFrame, core: pd.DataFrame, grain: Sequence[str]) -> list[str]:
    """PCB 는 신규 계산이 없어 값이 계획 줄 단위인지(경로마다 갈리는 칸 수)만 센다. 한 매당 Unit
    (`생산수량 ÷ PCB수(K매)`)의 분포는 두 계산의 차가 아니라 원천 값의 분포라 찍지 않는다."""
    column = "PCB수(K매)"
    lines = [
        "**PCB수(K매)** — 신규 계산이 없다(PCB 산식 미구현, 소요기준 PCB 는 계산에서 뺀다).",
        "",
    ]
    if not _filled(raw, column):
        return [*lines, "- 원천 `PCB수(K매)` 가 비어 있다", ""]
    if not _rows_in_raw(core, raw):
        return [*lines, "- 원천과 파생 프레임의 행이 맞지 않아 건너뜀", ""]
    frame = core.loc[:, list(grain)].copy()
    frame[column] = pd.to_numeric(raw.loc[core.index, column], errors="coerce")
    distinct = frame.dropna(subset=[column]).groupby(list(grain), dropna=False)[column].nunique()
    return [
        *lines,
        f"- 계획 줄×WF 구분 {len(distinct):,}칸 가운데 경로마다 값이 갈리는 칸 "
        f"{int(distinct.gt(1).sum()):,} (0 이면 계획 줄 단위 값이다)",
        "",
    ]


# 요약의 부하량 이름 — 한 글자(범례 런북 8-6). 대조 목록에 지표를 더하면 여기도 더한다.
_LOAD_KEYS: Final = {"Wafer": "W", "Density": "D", "Chip": "C"}


def _load_note(names: Sequence[str], results: Sequence[ComparisonResult]) -> str:
    """요약의 부하량 줄 — 「8-2L W 차이율 최대 % · D … · C …」."""
    cells = [
        f"{_LOAD_KEYS.get(name, name)} "
        + (
            _short(result.failure)
            if result.comparison is None
            else _percent(difference_distribution(result.comparison).maximum, 2)
        )
        for name, result in zip(names, results, strict=True)
    ]
    return _note("8-2L", *cells)


# ---------------------------------------------------------------------------------- 8-2C
#
# Chip 꼬리 키 모양(`legacy_comparison.chip_outlier_shape`) — 부하량 표 Chip 줄의 차이율 > 1% 키가
# 기존 칸 격자에 걸린 작은 키인가, 형제 계획 줄 사이 나눔인가, 같은 계획 줄의 다른 소요기준 경로도
# 벗어나는가를 가르는 정보 줄이다. 8-2L 판정은 바꾸지 않는다. 요약 줄 하나는 90 자에 넘쳐 두
# 줄(`8-2C` · `8-2C2`)이다.

# 본문 표에 싣는 꼬리 키 — 차이율 큰 차례로 이만큼, 나머지는 요약 수에만 든다.
CHIP_TAIL_ROWS: Final = 40


def _grid_unit(unit: float) -> str:
    """격자(K개)를 지수 없이 — `1000` · `0.001` · `0.000001`."""
    return f"{unit:.6f}".rstrip("0").rstrip(".")


def _share(value: float | None) -> str:
    """몫(기존 ÷ 맞대진 키 평균)을 % 로 — 0.01% 아래는 지수 표기 대신 `<0.01%` 로 접는다."""
    if value is None:
        return "-"
    return "<0.01%" if 0 < value < 0.0001 else _percent(value, 2)


def _route_cells(routes: tuple[tuple[str, int, int], ...]) -> list[str]:
    return [f"{basis} {out:,}/{total:,}" for basis, out, total in routes]


def _chip_route_path(
    core: pd.DataFrame, required: Required, contract: CoreDataContract
) -> tuple[pd.DataFrame | None, str | None]:
    """8-2C2 가 보는 경로 키 대조와 그것이 없을 때의 칸(`빔` · `실패(종류)`)."""
    if required.frame is None:
        return None, _short(required.failure)
    route = _route_frame(core)
    if not _filled(route, "소요대수"):
        return None, "빔"
    try:
        return _route_path_comparison(route, required.frame, contract), None
    except Exception as exc:  # 경로 칸만 비우고 Chip 모양은 잰다
        return None, _failure(exc)


def chip_shape_notes(shape: ChipOutlierShape, route_state: str | None = None) -> list[str]:
    """요약 `8-2C` · `8-2C2` 두 줄 — 칸 뜻은 런북 8-6 범례. 확인 코드까지 90 자 안인 것은 시험이 잰
    범위(칸 다섯 자리 · 꼬리 키 세 자리 · 경로 키 네 자리)까지다."""
    unit = "-" if shape.unit is None else _grid_unit(shape.unit)
    within = shape.within
    routes = [f"경로 {route_state or '-'}"] if shape.routes is None else _route_cells(shape.routes)
    return [
        _note(
            "8-2C",
            f"격자 {unit} {shape.on_grid:,}/{shape.cells:,}",
            f"밖 {len(shape.tail):,}",
            f"신규큼 {shape.rising:,}",
            f"안 {'-' if within is None else f'{within:,}'}",
            f"몫 {_share(shape.largest_share)}",
            f"하위5% {shape.bottom_keys:,}",
        ),
        _note(
            "8-2C2",
            *routes,
            f"형제 {shape.with_siblings:,}/{len(shape.tail):,} {_percent(shape.sibling_rate, 2)}",
        ),
    ]


def _yes(value: bool | None) -> str:
    return "-" if value is None else ("예" if value else "아니오")


def _chip_shape_lines(shape: ChipOutlierShape, route_state: str | None) -> list[str]:
    """본문 — 격자 분포 한 줄, 꼬리 키 묶음 두 줄, 꼬리 키별 표(값 · 키 없이)."""
    grid = " · ".join(f"{_grid_unit(unit)} {count:,}" for unit, count in shape.grid)
    unit = "-" if shape.unit is None else _grid_unit(shape.unit)
    lines = [
        f"- 기존 `Plan_Chip(K개)` 값이 든 칸(계획 줄 × Pack Code × WF 구분 — 경로 반복은 한 번) "
        f"{shape.cells:,} 가운데 격자(K개) 위 — {grid}. 단위 {unit}(칸의 99% 이상이 놓인 가장 굵은 "
        "격자 — 없으면 -)",
        f"- 밖(차이율 > 1%) {len(shape.tail):,} / 맞대진 키 {shape.keys:,} · 신규 > 기존 "
        f"{shape.rising:,} · |신규 − 기존| < 격자 × 칸 "
        f"{'-' if shape.within is None else f'{shape.within:,}'} · 형제 계획 줄이 있는 키 "
        f"{shape.with_siblings:,}",
    ]
    if shape.routes is None:
        lines.append(f"- 밖 계획 줄의 경로 키 대조 — {route_state or '-'}")
    else:
        lines.append(
            "- 밖 계획 줄(WF 구분 뺌 · 겹침 없이)의 "
            f"{ROUTE_KEY_LABEL} 소요대수 차이율 > 1% / 맞대진 경로 키 — "
            + " · ".join(_route_cells(shape.routes))
        )
    if not shape.tail:
        return [*lines, ""]
    rows = [
        [
            f"{order:,}",
            _percent(key.rate, 2),
            "신규 큼" if key.rising else "신규 작음",
            _share(key.share),
            _percent(key.rank, 1),
            _count(key.cells),
            _yes(key.within_grid),
            _count(key.siblings),
            _percent(key.sibling_rate, 2),
            *(f"{out:,}/{total:,}" for _basis, out, total in key.routes),
        ]
        for order, key in enumerate(shape.tail[:CHIP_TAIL_ROWS], start=1)
    ]
    route_headers = [f"{basis} 경로 >1%" for basis, _out, _total in shape.tail[0].routes]
    headers = [
        "차례",
        "차이율",
        "방향",
        "몫(기존÷평균)",
        "하위",
        "기존 칸",
        "격자 안",
        "형제 줄",
        "형제 합 차이율",
        *route_headers,
    ]
    lines.extend(["", *_table(headers, rows), ""])
    rest = len(shape.tail) - CHIP_TAIL_ROWS
    if rest > 0:
        lines.extend(
            [f"- 차이율 큰 차례로 {CHIP_TAIL_ROWS} 키만 — 나머지 {rest:,} 키는 위 수에만 든다", ""]
        )
    return lines


def _chip_shape_section(
    core: pd.DataFrame,
    chip: ComparisonResult | None,
    required: Required,
    contract: CoreDataContract,
    notes: list[str],
) -> list[str]:
    """부하량 표 Chip 줄의 꼬리 키 모양(요약 `8-2C` · `8-2C2`). 멈춰도 블록의 나머지는 잰다."""
    lines = [
        "**Chip 꼬리 키** — 위 Chip 줄에서 차이율이 1% 를 넘는 키(밖)의 꼴. 키 · 값 없이 몫 · "
        "순위 · 개수만 싣는다(정보 — 8-2L 판정은 그대로).",
        "",
    ]
    if chip is None or chip.comparison is None:
        failure = _short(None if chip is None else chip.failure)
        notes.append(_note("8-2C", failure))
        return [*lines, f"- Chip 대조가 없어 재지 않았다 — {failure}", ""]
    try:
        route, route_state = _chip_route_path(core, required, contract)
        shape = chip_outlier_shape(core, chip.comparison, route, contract)
        body = _chip_shape_lines(shape, route_state)
    except Exception as exc:  # 이 절이 멈춰도 Wafer 경로 · 소요대수 절은 잰다
        notes.append(_note("8-2C", _failure(exc)))
        return [*lines, f"- Chip 꼬리 키 모양 — {_failure(exc)}", ""]
    _noted(notes, "8-2C", lambda: chip_shape_notes(shape, route_state))
    return [*lines, *body]


# ---------------------------------------------------------------------------- 8-2C3 · 8-2C4 · 8-2C5
#
# Chip 꼬리 키(위 8-2C 의 밖 키)의 덧칸(`legacy_comparison.chip_tail_mix`) — `WF 구분` 무리, 기존 ÷
# 신규 가 (1 − EDS) ÷ EDS 인 키(Dummy 식이 걸린 모양), 같은 제품(월 × 제품 × Stack × `WF 구분`)에
# `CUSTOM` 이 갈린 키를 뺀 수다. 한 줄이면 확인 코드까지 90 자를 넘어 두 줄(`8-2C3` 무리 식 ·
# `8-2C4` 나머지). `8-2C5` 는 `EDS비` 가 Dummy 식 갈래를 기각하지 못하는 두 자리 — 밖 키 가운데 8-2P
# `못봄` 행을 가진 키와 `EDS비` 가 견주지 못한 키 — 와, 견주지 못한 키 가운데 EDS 를 읽지 못한
# 키(행 없음 · 빈 칸 — 압축본만으로 「EDS 행 없음」 과 「EDS 값이 범위 밖」 을 가르게)다. 판정 없음.

# 요약 `8-2C3` 에 이름째 싣는 `WF 구분` 무리 수 — 넷째부터는 `외` 한 항에 키 수만 모은다(이름은
# 본문). 무리가 몇 개든 줄 길이가 정해진다.
CHIP_MIX_SUMMARY_NAMES: Final = 3


def chip_mix_notes(mix: ChipTailMix) -> list[str]:
    """요약 `8-2C3` · `8-2C4` 두 줄 — `밖 n = <WF 구분> a + <WF 구분> b + <WF 구분> c + 외 r +
    그밖 o` · `EDS비 e/n · CUSTOM뺌 m/n`. 이름은 키 많은 차례로 셋까지(같으면 어휘 차례), 넷째부터는
    `외` 에 키 수만 모아 식이 그대로 선다. 확인 코드까지 90 자 안인 것은 시험이 잰 범위(키 네 자리 ·
    가장 긴 이름 셋 + 외 + 그밖)까지다."""
    ranked = sorted(mix.divisions, key=lambda item: -item[1])
    terms = [f"{name} {count:,}" for name, count in ranked[:CHIP_MIX_SUMMARY_NAMES]]
    folded = ranked[CHIP_MIX_SUMMARY_NAMES:]
    if folded:
        terms.append(f"외 {sum(count for _name, count in folded):,}")
    if mix.other or not terms:
        terms.append(f"그밖 {mix.other:,}")
    eds = "-" if mix.eds_ratio is None else f"{mix.eds_ratio:,}"
    return [
        _note("8-2C3", f"밖 {mix.tail:,} = {' + '.join(terms)}"),
        _note(
            "8-2C4",
            f"EDS비 {eds}/{mix.tail:,}",
            f"CUSTOM뺌 {mix.without_custom_split:,}/{mix.tail:,}",
        ),
    ]


def chip_miss_note(mix: ChipTailMix, unseen: int) -> str:
    """요약 `8-2C5` 한 줄 — `못봄 d/n · EDS못견줌 u/n · EDS없음 m/n`(n 은 `8-2C3` 의 밖 키, d 는
    8-2P `못봄` 행을 가진 밖 키, u 는 `ChipTailMix.eds_unusable`, m 은 그 가운데 EDS 를 읽지 못한 키
    `ChipTailMix.eds_missing`). `RQ_YLD` 가 없으면 `EDS못견줌 -/n · EDS없음 -/n` 이다."""
    unusable = "-" if mix.eds_unusable is None else f"{mix.eds_unusable:,}"
    missing = "-" if mix.eds_missing is None else f"{mix.eds_missing:,}"
    return _note(
        "8-2C5",
        f"못봄 {unseen:,}/{mix.tail:,}",
        f"EDS못견줌 {unusable}/{mix.tail:,}",
        f"EDS없음 {missing}/{mix.tail:,}",
    )


def _chip_mix_section(
    core: pd.DataFrame,
    chip: ComparisonResult | None,
    tables: dict[str, pd.DataFrame],
    contract: CoreDataContract,
    notes: list[str],
) -> list[str]:
    """Chip 꼬리 키 덧칸(요약 `8-2C3` · `8-2C4` · `8-2C5`). Chip 대조가 없으면 서지 않는다(8-2C 가
    까닭을 싣는다). 덧칸이 멈추면 `8-2C5` 도 서지 않고, `8-2C5` 만 멈추면 그 칸에 종류만 남는다.
    멈춰도 블록의 나머지는 잰다."""
    if chip is None or chip.comparison is None:
        return []
    lines = [
        "**Chip 꼬리 키 덧칸** — 위 밖 키를 `WF 구분` 으로 가르고, 기존 ÷ 신규 가 (1 − EDS) ÷ EDS "
        f"의 ±{TIGHT_TOLERANCE:.1%} 안인 키(EDS 는 `RQ_YLD`)와 같은 월 × 제품 × Stack × `WF 구분` "
        "에 `CUSTOM` 이 둘 이상 맞대진 키(한 제품이 부품으로 갈림)를 센다. 밖 키 가운데 8-2P "
        "`못봄` 행을 가진 키와 그 비를 견주지 못한 키도 센다(정보 — 판정 없음).",
        "",
    ]
    try:
        mix = chip_tail_mix(chip.comparison, tables, (*DECLARED_DIVISIONS, TOP_DUMMY_DIVISION))
    except Exception as exc:  # 이 칸이 멈춰도 Wafer 경로 · 소요대수 절은 잰다
        notes.append(_note("8-2C3", _failure(exc)))
        return [*lines, f"- Chip 꼬리 키 덧칸 — {_failure(exc)}", ""]
    named = " · ".join(f"{name} {count:,}" for name, count in mix.divisions) or "-"
    eds = "-(`RQ_YLD` 없음)" if mix.eds_ratio is None else f"{mix.eds_ratio:,}"
    lines.extend(
        [
            f"- 밖 {mix.tail:,} — `WF 구분` {named} · 그 밖 {mix.other:,}키 "
            f"{mix.other_kinds:,}종(이름은 찍지 않는다)",
            f"- 기존 ÷ 신규 ≈ (1 − EDS) ÷ EDS {eds} · `CUSTOM` 이 갈린 키 {mix.custom_split:,} "
            f"(뺀 수 {mix.without_custom_split:,})",
        ]
    )
    _noted(notes, "8-2C3", lambda: chip_mix_notes(mix))
    try:
        unseen = chip_tail_keys_with(core, chip.comparison, unrecognized_dummy_rows(core), contract)
    except Exception as exc:  # 이 칸이 멈춰도 8-2C3 · 8-2C4 와 Wafer 경로 절은 잰다
        notes.append(_note("8-2C5", _failure(exc)))
        return [*lines, f"- 밖 키의 못봄 · EDS 못 견줌 — {_failure(exc)}", ""]
    if mix.eds_unusable is None or mix.eds_missing is None:
        unusable = "-(`RQ_YLD` 없음)"
    else:
        unusable = f"{mix.eds_unusable:,}(그 가운데 EDS 를 읽지 못한 키 {mix.eds_missing:,})"
    lines.extend(
        [
            f"- dummy 꼴인데 앱이 Dummy 계열로 보지 않은 행(8-2P `못봄`)을 가진 밖 키 {unseen:,} · "
            f"(1 − EDS) ÷ EDS 를 견주지 못한 밖 키(EDS 못 읽음 · 0 이하 · 1 이상 · 신규 0 이하) "
            f"{unusable}",
            "",
        ]
    )
    _noted(notes, "8-2C5", lambda: [chip_miss_note(mix, unseen)])
    return lines


# ---------------------------------------------------------------------------------- 8-2P · 8-2K
#
# 「계획 행으로 접음」 대조(사용자 요청 F)와 같은 줄에 덧붙인 확인 칸(2026-11-22 답 Q8 —
# 원천 CUSTOM 종류 · Dummy 계열 행 · 충돌 키밖 · 그 밖)을 짓는다. 요약 줄은 손으로 옮기는
# 몫이라 짧은 칸 이름만 싣고 뜻은 런북 8-6 범례가 맡는다. 판정은 넣지 않는다 — 사외가
# `종류 n` 으로 기대를 가른다.

PLAN_MONTH_COLUMN: Final = "생산계획년월"
WAFER_LOAD_COLUMN: Final = "WF수(매)"
# 원천 `WF 구분` 의 dummy 꼴 — 대소문자를 없애고 공백 · 밑줄 · 붙임표를 뗀 이름에 이 낱말이
# 들면 dummy 꼴이다(앱 목록의 `Dummy` · `Top_Dummy` 를 같은 규칙으로 줄인 공통 조각).
DUMMY_STEM: Final = scalar_match_key("Dummy")
_DIVISION_SEPARATORS: Final = r"[\s_\-]+"


def _edp_rows(frame: pd.DataFrame) -> pd.Series:
    """`제품타입` 이 EDP-TSV 인 행(대소문자 무시). 칸이 없으면 모두 거짓이다."""
    if PRODUCT_TYPE_COLUMN not in frame.columns:
        return pd.Series(False, index=frame.index, dtype=bool)
    return (
        match_key(frame[PRODUCT_TYPE_COLUMN])
        .eq(scalar_match_key(EDP_PRODUCT_TYPE))
        .fillna(False)
        .astype(bool)
    )


def _dummy_series(frame: pd.DataFrame) -> pd.Series:
    """앱이 Dummy 계열로 보는 행 — HOME 집계와 같은 목록 · 게이트
    (`DUMMY_SERIES_DIVISIONS_BY_PRODUCT_TYPE`)."""
    return (
        wf_division_mask(frame, DUMMY_SERIES_DIVISIONS_BY_PRODUCT_TYPE).fillna(False).astype(bool)
    )


@dataclass(frozen=True)
class DummyRows:
    """파생 프레임의 Dummy 계열 행 수(값 · 이름 없음 — 요약 `8-2P` 의 `D` · `T` · `못봄`).

    - `dummy` · `top_dummy` — 앱이 Dummy 계열로 보는 행(`_dummy_series`)을 `Top_Dummy` 와 그
      밖으로 가른 수.
    - `unrecognized` — 원천 `WF 구분` 이 dummy 꼴(`DUMMY_STEM`)인데 앱이 Dummy 계열로 보지 않은
      행. EDP-TSV 의 「Dummy」 이름 행은 뺀다(EDP-TSV 에는 Dummy 계열이 없다). 0 이 아니면 표기가
      앱 목록과 어긋나 HOME 집계에서 빠지지 않은 행이 있다는 뜻이다.
    """

    dummy: int
    top_dummy: int
    unrecognized: int


def unrecognized_dummy_rows(core: pd.DataFrame) -> pd.Series:
    """원천 `WF 구분` 이 dummy 꼴(`DUMMY_STEM`)인데 앱이 Dummy 계열(`_dummy_series`)로 보지 않은
    행 — 요약 `8-2P` 의 `못봄` 행이고 `8-2C5` 의 `못봄` 이 이 행을 가진 꼬리 키를 센다. EDP-TSV 의
    「Dummy」 이름 행은 뺀다(EDP-TSV 에는 Dummy 계열이 없다)."""
    folded = match_key(core[WF_DIVISION_COLUMN]).str.replace(_DIVISION_SEPARATORS, "", regex=True)
    dummy_like = folded.str.contains(DUMMY_STEM, regex=False).fillna(False).astype(bool)
    edp_dummy = _edp_rows(core) & folded.eq(DUMMY_STEM).fillna(False).astype(bool)
    return dummy_like & ~_dummy_series(core) & ~edp_dummy


def dummy_series_rows(core: pd.DataFrame) -> DummyRows:
    """`DummyRows` 를 센다 — `core` 는 파생 프레임(등록과 같은 행)이다."""
    series = _dummy_series(core)
    division = match_key(core[WF_DIVISION_COLUMN])
    top = series & division.eq(scalar_match_key(TOP_DUMMY_DIVISION)).fillna(False).astype(bool)
    return DummyRows(
        dummy=int((series & ~top).sum()),
        top_dummy=int(top.sum()),
        unrecognized=int(unrecognized_dummy_rows(core).sum()),
    )


def _monthly_sums(load: pd.DataFrame) -> pd.Series:
    """상세 부하량의 달마다 `물량` 합 — index 는 달 글자(`202611` 꼴)."""
    months = pd.to_numeric(load[PLAN_MONTH_COLUMN], errors="coerce").astype("Int64")
    values = pd.to_numeric(load["물량"], errors="coerce")
    sums = values.groupby(months).sum()
    sums.index = [str(int(month)) for month in sums.index]
    return sums


def _volume_month_sums(volume: pd.DataFrame) -> pd.Series:
    """환산 표(`build_monthly_volume`)의 달 칸마다 합 — 그 표의 달 칸 이름이 달 글자다."""
    frame = volume.rename(columns=str)
    months = [column for column in frame.columns if column.isdigit()]
    return pd.Series(
        {month: float(pd.to_numeric(frame[month], errors="coerce").sum()) for month in months},
        dtype="float64",
    )


@dataclass(frozen=True)
class SameMonths:
    """두 달 합이 같은 달 수 `same` 와 두 쪽 달의 합집합 수 `months`. 한쪽에만 있는 달은
    다르다."""

    same: int
    months: int

    def cell(self, label: str) -> str:
        return f"{label} {self.same:,}/{self.months:,}"


def same_months(left: pd.Series, right: pd.Series) -> SameMonths:
    """달 글자 index 의 두 합을 견준다 — 더한 차례에 따른 반올림만 다르면 같다."""
    months = sorted(set(left.index) | set(right.index))
    same = sum(
        1
        for month in months
        if month in left.index
        and month in right.index
        and math.isclose(float(left[month]), float(right[month]), rel_tol=1e-9, abs_tol=1e-6)
    )
    return SameMonths(same=same, months=len(months))


def keys_within(comparison: pd.DataFrame, tolerance: float = TIGHT_TOLERANCE) -> pd.Series:
    """`compare_metric` 결과에서 ±`tolerance` 안에 든 키 — 양쪽에 값이 있고 접을 수 있었으며
    차이율이 허용 안이거나 차이가 0 인 키다. 두 쪽이 모두 0 인 키는 든다(차이율이 없어 차이로 본다).

    한쪽에만 있는 키 · 원천을 접지 못한 키(`값 불일치`) · 원천 0 인데 앱이 있는 키는 들지 못한다.
    """
    legacy = pd.to_numeric(comparison["기존값"], errors="coerce")
    fresh = pd.to_numeric(comparison["신규값"], errors="coerce")
    matched = ~comparison["값 불일치"].astype(bool) & legacy.notna() & fresh.notna()
    rate = pd.to_numeric(comparison["차이율"], errors="coerce")
    gap = pd.to_numeric(comparison["차이"], errors="coerce")
    return (matched & (rate.le(tolerance) | gap.eq(0)).fillna(False)).astype(bool)


def months_off(monthly: pd.DataFrame, tolerance: float = TIGHT_TOLERANCE) -> int:
    """달마다 맞댄 대조(`compare_metric` 의 키가 생산계획년월 하나)에서 ±`tolerance` 안에 들지
    못한 달 수(`keys_within` 의 나머지).

    한쪽에만 있는 달 · 원천을 접지 못한 달(`값 불일치`) · 원천 0 인데 앱이 있는 달도 든다. 두
    쪽이 모두 0 인 달은 든 것으로 본다.
    """
    return int(len(monthly) - keys_within(monthly, tolerance).sum())


@dataclass(frozen=True)
class PlanRowNote:
    """요약 `8-2P` 한 줄의 수 — `종류 n · 불일치 k · 달 x% · 넘음 m · G a/N · 총 b/N · D a · T b
    · 못봄 c`.

    `mismatch` 가 None 이면 원천 `WF수(매)` 가 비어 셋째까지의 대조 칸 대신 「빔」 하나다.
    `mismatch` 는 계획 행 대조(`COMPARISON_KEYS`)의 `값 불일치` 키 수, `largest` 는 달 비의 차이율
    최대, `off` 는 ±0.1% 안에 들지 못한 달 수(`months_off`)다.
    """

    custom: SourceCustom
    home: SameMonths
    total: SameMonths
    dummy: DummyRows
    mismatch: int | None = None
    largest: float | None = None
    off: int = 0

    def line(self) -> str:
        cells = [f"종류 {self.custom.kinds:,}"]
        if self.mismatch is None:
            cells.append("빔")
        else:
            cells.extend(
                [
                    f"불일치 {self.mismatch:,}",
                    f"달 {_percent(self.largest, 2)}",
                    f"넘음 {self.off:,}",
                ]
            )
        cells.extend(
            [
                self.home.cell("G"),
                self.total.cell("총"),
                f"D {self.dummy.dummy:,}",
                f"T {self.dummy.top_dummy:,}",
                f"못봄 {self.dummy.unrecognized:,}",
            ]
        )
        return _note("8-2P", *cells)


def custom_key_note(custom: SourceCustom, total: int, causes: tuple[int, int] | None) -> str:
    """요약 `8-2K` 한 줄 — `종류 n · 충돌 t = 키밖 a + 그밖 b · Capa둘이상 s`.

    `causes` 는 (키밖, 그 밖) 묶음 수다. 충돌이 없거나 원인 칸이 없는 옛 꼴이면(None) 식 없이
    `충돌 t` 다 — 줄 안 식(`합 = 항 + 항`)은 둘로 가를 수 있을 때만 둔다.
    """
    conflict = f"충돌 {total:,}"
    if total and causes is not None:
        outside, rest = causes
        conflict += f" = 키밖 {outside:,} + 그밖 {rest:,}"
    return _note("8-2K", f"종류 {custom.kinds:,}", conflict, f"Capa둘이상 {custom.split_codes:,}")


def _plan_row_section(
    core: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
    contract: CoreDataContract,
    custom: SourceCustom,
    notes: list[str],
) -> list[str]:
    """Wafer 「계획 행으로 접음」 대조 · 원천 집계 대비 달 비 · 환산 탭 달 합 · Dummy 계열
    행(요약 `8-2P`)."""
    kinds = f"종류 {custom.kinds:,}"
    lines = [
        "**Wafer 계획 행으로 접음** — 원천 `WF수(매)` 를 계획 행(계획기초정보여부 "
        "Y · 공정 빈)에서만 읽어 같은 대조를 한 번 더 한다. 둘째 줄은 달마다 그 계획 행의 원천 "
        "집계와 앱 HOME Wafer 계획을 맞댄 것이다 — 두 쪽 모두 EDP 와 Dummy 계열을 뺀다.",
        "",
    ]
    try:
        plan, yields, chips = tables["RQ_PKG_PLAN"], tables["RQ_YLD"], tables["RQ_CHIP_QTY"]
        wafer = calculate_wafer_load(plan, yields, chips)
        home_wafer = home_aggregation_wafer_load(wafer)
        home_volume = build_monthly_volume(
            plan, yields, chips, "Wafer", aggregation=MONTHLY_AGGREGATION_HOME
        )
        total_volume = build_monthly_volume(plan, yields, chips, "Wafer")
        home_same = same_months(_volume_month_sums(home_volume), _monthly_sums(home_wafer))
        total_same = same_months(_volume_month_sums(total_volume), _monthly_sums(wafer))
        note = PlanRowNote(
            custom=custom, home=home_same, total=total_same, dummy=dummy_series_rows(core)
        )
        dummy = note.dummy
        if _filled(core, WAFER_LOAD_COLUMN):
            plan_rows = plan_row_frame(core)
            keyed = compare_metric(plan_rows, wafer, PLAN_ROW_METRIC, contract)
            source_side = plan_rows.loc[~(_edp_rows(plan_rows) | _dummy_series(plan_rows))]
            app_side = home_aggregation_wafer_load(wafer.loc[~_edp_rows(wafer)])
            monthly = compare_metric(
                source_side, app_side, PLAN_ROW_METRIC, contract, keys=[PLAN_MONTH_COLUMN]
            )
            note = replace(
                note,
                mismatch=cast(int, summarize_comparison(keyed)["값 불일치"]),
                largest=difference_distribution(monthly).maximum,
                off=months_off(monthly),
            )
            found = plan_row_diagnostics(core, contract=contract)
            rows = [
                ComparisonResult(f"Wafer `{WAFER_LOAD_COLUMN}` · 계획 행", keyed),
                ComparisonResult("달 — 원천 집계 ↔ HOME Wafer 계획", monthly),
            ]
            lines.extend(
                [
                    *_table(_DIFFERENCE_HEADERS, [_difference_row(row) for row in rows]),
                    "",
                    f"- 계획 행 진단 — 접은 행 {found.plan_rows:,} · 계획 행인데 공정 있음 "
                    f"{found.flagged_with_process:,}행 · 공정 빈데 계획 행 아님 "
                    f"{found.blank_process_unflagged:,}행 · 칸 {found.cells:,} · 계획 행 없는 "
                    f"칸 {found.cells_without_plan_row:,} · 계획 행 값 둘 이상 칸 "
                    f"{found.cells_with_many_plan_values:,} · 계획 행 밖 갈림이 공정 하나뿐인 "
                    f"칸 {found.cells_split_in_one_process:,}",
                    f"- 달 비 — 달 {len(monthly):,} 가운데 ±{TIGHT_TOLERANCE:.1%} 안에 들지 "
                    f"못한 달 {note.off:,}(한쪽에만 있는 달 · 접지 못한 달 포함) · 차이율 최대 "
                    f"{_percent(note.largest, 2)}",
                ]
            )
        else:
            lines.append("- 원천 `WF수(매)` 가 비어 있다")
        lines.extend(
            [
                "- 환산 탭 달 합 — 「HOME 집계 기준」 이 HOME Wafer 계획과 같은 달 "
                f"{home_same.same:,}/{home_same.months:,} · 「산출 기준 총량」 이 신규 Wafer "
                f"부하량 합과 같은 달 {total_same.same:,}/{total_same.months:,}",
                f"- `{WF_DIVISION_COLUMN}` Dummy 계열(앱 목록) — Dummy {dummy.dummy:,}행 · "
                f"{TOP_DUMMY_DIVISION} {dummy.top_dummy:,}행 · dummy 꼴인데 앱이 Dummy "
                f"계열로 보지 않은 행 {dummy.unrecognized:,}(EDP 의 Dummy 이름 행 뺌)",
                "",
            ]
        )
    except Exception as exc:  # 이 절이 멈춰도 8-2K 와 다음 블록은 잰다
        notes.append(_note("8-2P", kinds, _failure(exc)))
        return [*lines, f"- 계획 행으로 접음 — {_failure(exc)}", ""]
    notes.append(note.line())
    return lines


def _blank_process_section(core: pd.DataFrame) -> list[str]:
    """공정이 빈데 계획 행이 아닌 행의 `생산수량` — 본문뿐이다(요약 `8-2P2` 는 물음이 닫혀
    2026-12-12 보드 답으로 걷었다). 멈춰도 블록의 나머지는 잰다."""
    lines = [
        "**공정 빈 행의 생산수량** — 위 「공정 빈데 계획 행 아님」 행 가운데 `생산수량` 이 0 보다 "
        "큰 행과 그 행의 `계획기초정보여부` 갈래(원천 사전 조사 C11 과 같은 가름 — 계획 행이 "
        "아니라 계획에 들지 않는 수량이다, 정보 — 판정 없음).",
        "",
    ]
    try:
        found = blank_process_volume(core)
    except Exception as exc:  # 이 칸이 멈춰도 8-2K 와 다음 블록은 잰다
        return [*lines, f"- 공정 빈 행의 생산수량 — {_failure(exc)}", ""]
    flags = " · ".join(f"{kind} {count:,}" for kind, count in found.flags)
    lines.extend(
        [
            f"- 공정 빈데 계획 행 아님 {found.rows:,}행 · 그 가운데 `생산수량` > 0 "
            f"{found.producing:,}행({_percent(found.share, 2)}) — `계획기초정보여부` {flags}",
            "",
        ]
    )
    return lines


def _conflict_rows(conflicts: pd.DataFrame) -> list[list[str]]:
    """RQ 표마다 충돌 묶음 · 키밖 · 그 밖 · 충돌 원천 행 수 — 표 이름은 계약 어휘다."""

    def counted(value: object) -> str:
        number = cast("float | None", value)
        return "-" if pd.isna(number) else f"{int(number):,}"

    summary = summarize_reference_conflicts(conflicts)
    return [
        [
            f"`{row['RQ테이블']}`",
            counted(row["충돌 업무키 그룹수"]),
            counted(row["키밖 갈림 그룹수"]),
            counted(row["그 밖 갈림 그룹수"]),
            counted(row["충돌 원천행수"]),
        ]
        for _, row in summary.iterrows()
    ]


def _custom_key_section(
    source: SourceData, contract: CoreDataContract, notes: list[str]
) -> list[str]:
    """원천 CUSTOM 종류 · Capa Code 하나에 둘 이상 · 업무 키 충돌 키밖 / 그 밖(요약 `8-2K`)."""
    custom = source.custom
    kinds = f"종류 {custom.kinds:,}"
    lines = [
        "**CUSTOM · 업무 키 충돌** — CUSTOM 수는 리비전에 맞추기 앞의 원천으로 센다. 충돌은 "
        "리비전에 맞춘 원천을 등록과 같은 길로 다시 파생해 센 묶음이고, 업무 키 밖 구분 칸 "
        "하나로 갈린 것(키밖)과 그 밖(재적재 등)으로 가른다.",
        "",
        f"- 원천 CUSTOM 종류 {custom.kinds:,}(Capa Code 가 빈 행 뺌) · Capa Code 하나에 CUSTOM "
        f"이 둘 이상인 부품 {custom.split_codes:,}",
    ]
    try:
        display_order = source.tables.get("RQ_DISPLAY_ORDER", pd.DataFrame())
        conflicts = build_reference_tables_with_conflicts(
            source.raw, display_order, contract
        ).conflicts
        other, out_of_key = conflict_cause_counts(conflicts)
    except Exception as exc:  # 다시 파생이 멈춰도 블록의 나머지와 요약은 지킨다
        notes.append(_note("8-2K", kinds, _failure(exc)))
        return [*lines, f"- 업무 키 충돌 — {_failure(exc)}", ""]
    total = len(conflicts)
    # `conflict_cause_counts` 는 (그 밖, 키밖) 차례다 — 줄은 키밖을 앞에 둔다.
    causes = None if other.empty and out_of_key.empty else (int(out_of_key.sum()), int(other.sum()))
    if total and causes is not None:
        lines.append(f"- 업무 키 충돌 {total:,}묶음 — 키밖 {causes[0]:,} · 그 밖 {causes[1]:,}")
    else:
        lines.append(f"- 업무 키 충돌 {total:,}묶음")
    if total:
        headers = ["RQ 표", "충돌 묶음", "키밖", "그 밖", "충돌 원천 행"]
        lines.extend(["", *_table(headers, _conflict_rows(conflicts))])
    notes.append(custom_key_note(custom, total, causes))
    return [*lines, ""]


# ---------------------------------------------------------------------------------- 8-2E
#
# 공정별 부하 산출 예외(사용자 요청 E · 2026-11-22 답 Q8 ③)가 원천 산식을 따라가는지 본다 — 지금
# 선언 공정의 소요기준 WF 경로만 원천 경로 `WF수(매)` 와 선언을 건 신규 `부하량` 을 경로 키로
# 맞댄다(위 Wafer 경로 맞대기와 같은 접기). 원천은 그 공정의 Core 를 Buffer Wafer × Core 구분_Chip
# 으로, Top_Dummy 를 0 으로 실어 보낸다는 관측이고 나머지 `WF 구분` 은 일반 산식이다. 켬 · 끔
# 견줌(그 밖의 공정 소요대수 · HOME Wafer 계획이 같은지)은 6-3 a
# (`inspect_revision_calculations.py`)가 맡는다.

ROUTE_EXCEPTION_METRIC: Final = LegacyMetric(
    label="부하 예외 경로", legacy_column=WAFER_LOAD_COLUMN, new_column="부하량"
)


@dataclass(frozen=True)
class KeyAgreement:
    """`WF 구분` 무리 하나에서 ±0.1% 안에 든 키 `within` 와 그 무리의 키 `keys`."""

    within: int
    keys: int

    def cell(self, label: str) -> str:
        return f"{label} {self.within:,}/{self.keys:,}"


@dataclass(frozen=True)
class RouteExceptionNote:
    """요약 `8-2E` 한 줄의 수 — `선언 n · Core a/N · TD0 b/N · 그밖 c/N · Top비 x(m)`.

    `core` · `top_dummy` · `other` 는 선언 공정의 WF 경로 키를 `WF 구분` 으로 가른 세 무리(`Core` ·
    `Top_Dummy` · 그 밖 — Buffer · Top · Dummy 와 그 밖 표기)다. `top_ratio` 는 그 밖 가운데 `Top`
    키의 기존 ÷ 신규 중앙(두 값이 모두 양수인 키 `top_keys` 개 — 없으면 None)이다.
    """

    declared: int
    core: KeyAgreement
    top_dummy: KeyAgreement
    other: KeyAgreement
    top_ratio: float | None
    top_keys: int

    def line(self) -> str:
        ratio = "-" if self.top_ratio is None else f"{self.top_ratio:.3f}"
        return _note(
            "8-2E",
            f"선언 {self.declared:,}",
            self.core.cell("Core"),
            self.top_dummy.cell("TD0"),
            self.other.cell("그밖"),
            f"Top비 {ratio}({self.top_keys:,})",
        )


def _division_rows(comparison: pd.DataFrame, division: str) -> pd.Series:
    """`WF 구분` 이 `division` 인 키(대소문자 · 앞뒤 공백 무시)."""
    return (
        match_key(comparison[WF_DIVISION_COLUMN])
        .eq(scalar_match_key(division))
        .fillna(False)
        .astype(bool)
    )


def _agreement(within: pd.Series, rows: pd.Series) -> KeyAgreement:
    return KeyAgreement(within=int((within & rows).sum()), keys=int(rows.sum()))


def route_exception_note(comparison: pd.DataFrame, declared: int) -> RouteExceptionNote:
    """선언 공정의 WF 경로를 경로 키로 맞댄 `compare_metric` 결과를 `WF 구분` 무리로 가른다.

    든 키는 `keys_within`(±0.1%, 두 쪽 모두 0 인 키도 든다)이다 — `Top_Dummy` 는 신규가 0 이라
    원천도 0 인 키만 든다. 바탕이 없어 소요대수에서 뺀 Core 줄은 신규 쪽에 없어 들지 못한다.
    """
    within = keys_within(comparison)
    core = _division_rows(comparison, CORE_DIVISION)
    top_dummy = _division_rows(comparison, TOP_DUMMY_DIVISION)
    other = ~(core | top_dummy)
    top = ratio_distribution(comparison.loc[_division_rows(comparison, SOURCE_TOP_DIVISION)])
    return RouteExceptionNote(
        declared=declared,
        core=_agreement(within, core),
        top_dummy=_agreement(within, top_dummy),
        other=_agreement(within, other),
        top_ratio=top.median,
        top_keys=top.keys,
    )


def _route_exception_rows(comparison: pd.DataFrame) -> list[list[str]]:
    """무리마다 키 · ±0.1% 안 · 기존에만 · 신규에만 · 값 불일치(`WF 구분` 이름은 계약 어휘)."""
    within = keys_within(comparison)
    core = _division_rows(comparison, CORE_DIVISION)
    top_dummy = _division_rows(comparison, TOP_DUMMY_DIVISION)
    groups = (
        (f"`{CORE_DIVISION}`", core),
        (f"`{TOP_DUMMY_DIVISION}`", top_dummy),
        ("그 밖", ~(core | top_dummy)),
        (f"그 밖 가운데 `{SOURCE_TOP_DIVISION}`", _division_rows(comparison, SOURCE_TOP_DIVISION)),
    )
    rows = []
    for label, chosen in groups:
        summary = summarize_comparison(comparison.loc[chosen])
        rows.append(
            [
                label,
                _count(int(chosen.sum())),
                _count(int((within & chosen).sum())),
                _count(cast(int, summary["기존에만 있음"])),
                _count(cast(int, summary["신규에만 있음"])),
                _count(cast(int, summary["값 불일치"])),
            ]
        )
    return rows


def _route_exception_section(
    core: pd.DataFrame,
    required: Required,
    grain: Sequence[str],
    contract: CoreDataContract,
    declaration: RouteLoadDeclaration,
    notes: list[str],
) -> list[str]:
    """선언 공정의 WF 경로 — 원천 `WF수(매)` ↔ 선언을 건 신규 `부하량`(요약 `8-2E`)."""
    if not declaration:
        notes.append(_note("8-2E", "선언 없음"))
        return ["**부하 예외 경로** — 지금 선언이 없어 맞댈 경로가 없다", ""]
    declared = f"선언 {len(declaration):,}"
    within = f"±{TIGHT_TOLERANCE:.1%} 안"
    lines = [
        "**부하 예외 경로** — 지금 선언 공정의 소요기준 WF 경로만 원천 `WF수(매)` 와 선언을 건 "
        f"신규 `부하량` 을 {with_direction_particle(ROUTE_KEY_LABEL)} 맞댄다(위 Wafer 경로 "
        f"맞대기와 같은 접기). 산식은 `{CORE_DIVISION}` 줄을 Buffer Wafer × Core 구분_Chip 으로, "
        f"`{TOP_DUMMY_DIVISION}` 줄을 0 으로 바꾸고 그 밖은 일반 산식이다. 든 키는 {within} — "
        f"바탕이 없어 소요대수에서 뺀 `{CORE_DIVISION}` 줄은 `기존에만` 에 든다. 공정 이름은 찍지 "
        "않는다.",
        "",
    ]
    if required.frame is None:
        notes.append(_note("8-2E", declared, _short(required.failure)))
        return [*lines, f"- 신규 계산 {required.failure} — 경로 키로 맞대지 않았다", ""]
    if not _filled(core, WAFER_LOAD_COLUMN):
        notes.append(_note("8-2E", declared, "빔"))
        return [*lines, "- 원천 `WF수(매)` 가 비어 있다", ""]
    try:
        route = _route_frame(core)
        fresh = required.frame
        comparison = compare_metric(
            route.loc[route_load_targets(route, declaration)],
            fresh.loc[route_load_targets(fresh, declaration)],
            ROUTE_EXCEPTION_METRIC,
            contract,
            keys=REQB_COLUMNS,
            grain=[*grain, *REQB_COLUMNS],
        )
        note = route_exception_note(comparison, len(declaration))
        rows = _route_exception_rows(comparison)
    except Exception as exc:  # 이 절이 멈춰도 블록의 나머지와 요약은 지킨다
        notes.append(_note("8-2E", declared, _failure(exc)))
        return [*lines, f"- 부하 예외 경로 — {_failure(exc)}", ""]
    ratio = "-" if note.top_ratio is None else f"{note.top_ratio:.4g}"
    lines.extend(
        [
            *_table(["`WF 구분`", "키", within, "기존에만", "신규에만", "값 불일치"], rows),
            "",
            f"- `{SOURCE_TOP_DIVISION}` 줄 기존÷신규 — 두 값이 모두 양수인 키 {note.top_keys:,} · "
            f"중앙 {ratio}",
            "",
        ]
    )
    notes.append(note.line())
    return lines


def check_legacy(session: Session) -> list[str]:
    lines = _heading("8-2", "기존 결과 대조 — 분포만", "legacy")
    notes = session.notes
    source = load_source(session)
    if source is None:
        notes.append(_note("8-2", f"원천 못 읽음 {session._source_failure}"))
        return [*lines, f"- 원천을 읽지 못함 — {session._source_failure}", ""]
    raw, tables = source.raw, source.tables
    lines.extend([*source.label_lines(), ""])
    skipped_note = _source_note(source)
    if skipped_note is not None:
        notes.append(skipped_note)
    lines.extend(
        [
            *_table(["원천 컬럼", "값 있음", "0", "음수", "고유값 수"], _fill_rows(raw)),
            "",
        ]
    )
    if raw.empty:
        notes.append(_note("8-2", "원천 행 0"))
        return [*lines, "- 원천 행이 없다", ""]
    contract = load_core_data_contract()
    try:
        derived = derive_q_core_data(raw, contract)
    except Exception as exc:  # 원천이 계약을 어기면 여기서 멈춘다
        notes.append(_note("8-2", f"파생 프레임 {_failure(exc)}"))
        return [*lines, f"- 파생 프레임을 만들지 못함 — {_failure(exc)}", ""]
    core = derived.frame
    # 등록과 같은 규칙으로 CS 가 빈 행은 파생 프레임에서 빠진다 — 대조는 RQ 표와 같은 행 집합을
    # 본다. 계획 행·경로 행 어느 쪽에서 비는지와 경로 일부를 잃었을 수 있는 남은 계획 줄 수는
    # 실데이터만 답한다(등록 알림과 같은 셈 `BlankCsDrop`).
    blank_cs = derived.blank_cs
    lines.extend(
        [
            f"- CS 가 빈 원천 행 {blank_cs.rows:,} (계획 {blank_cs.plan_rows:,} · 경로 "
            f"{blank_cs.route_rows:,} · 경로 일부 빠진 남은 계획 줄 "
            f"{blank_cs.plans_missing_routes:,})"
            " — 파생에서 뺐다(등록과 같은 규칙). 대조는 남은 행만 본다.",
            "",
        ]
    )
    grain = legacy_grain(contract)

    lines.extend(
        [
            f"**부하량** — 대조 키 `{' × '.join(COMPARISON_KEYS)}`, Chip 은 계획 줄"
            "(Pack Code 합산) × WF 구분(값은 계획 줄 × WF 구분에서 접은 뒤 더함).",
            "",
        ]
    )
    load_results: list[ComparisonResult] = []
    load_names: list[str] = []
    for metric in COMPARISONS:
        name, build = LOAD_BUILDERS.get(metric.legacy_column, (metric.label, None))
        label = f"{name} `{metric.legacy_column}`"
        load_names.append(name)
        if build is None:
            load_results.append(ComparisonResult(label=label, failure="신규 계산 연결 없음"))
            continue
        if not _filled(core, metric.legacy_column):
            load_results.append(ComparisonResult(label=label, failure="원천이 비어 대조 불가"))
            continue
        load_results.append(
            _guarded(label, partial(_compare_built, core, partial(build, tables), metric, contract))
        )
    lines.extend([*_table(_DIFFERENCE_HEADERS, [_difference_row(r) for r in load_results]), ""])
    _noted(notes, "8-2L", lambda: [_load_note(load_names, load_results)])

    required = source.required or _calculate_required(tables, session.route_exceptions())
    chip = next((r for m, r in zip(COMPARISONS, load_results, strict=True) if m.plan_line), None)
    lines.extend(_chip_shape_section(core, chip, required, contract, notes))
    lines.extend(_chip_mix_section(core, chip, tables, contract, notes))
    try:
        lines.extend(_wafer_route_section(core, tables, required, grain, contract, notes))
    except Exception as exc:  # 이 절이 멈춰도 소요대수·PCB 절과 다음 블록은 잰다
        notes.append(_note("8-2W", _failure(exc)))
        lines.extend([f"- Wafer `WF수(매)` 경로 값 — {_failure(exc)}", ""])
    lines.extend(
        _requirement_section(
            _with_raw_columns(core, raw, ROUTE_CATEGORIES),
            tables,
            required,
            notes,
            st_reference=partial(load_st_reference, session),
            place=source.place,
        )
    )
    lines.extend(_pcb_section(raw, core, grain))
    lines.extend(_plan_row_section(core, tables, contract, source.custom, notes))
    lines.extend(_blank_process_section(core))
    lines.extend(_custom_key_section(source, contract, notes))
    lines.extend(
        _route_exception_section(core, required, grain, contract, session.route_exceptions(), notes)
    )
    lines.extend(
        [
            f"- ≈ 는 기준의 ±{NEAR_TOLERANCE:.0%} 안. 기준 "
            + " · ".join(f"{target:g}" for target in NEAR_TARGETS)
            + ". 차이율은 |신규 − 기존| ÷ |기존|, 비율은 기존 ÷ 신규(두 값이 모두 양수인 자리만).",
            "",
        ]
    )
    return lines


# ---------------------------------------------------------------------------------- 8-3 reqb


def check_reqb(session: Session) -> list[str]:
    lines = _heading("8-3", "원천 RQ_REQB 소요기준 분포", "reqb")
    # 전송용 요약 줄은 걷었다(2026-12-12 보드 답 — 물음이 닫혔다). 본문 블록은 그대로 찍는다.
    source = load_source(session)
    if source is None:
        return [*lines, f"- 원천을 읽지 못함 — {session._source_failure}", ""]
    reqb = source.tables.get("RQ_REQB", pd.DataFrame()).copy()
    lines.extend([*source.label_lines(), ""])
    if reqb.empty:
        return [*lines, "- 리비전 1 의 `RQ_REQB` 가 비어 있다", ""]
    reqb["소요기준"] = normalize_demand_basis(reqb["소요기준"]).fillna("")
    reqb["공정"] = reqb["공정"].astype("string").str.strip()
    reqb["Area_Name"] = reqb["Area_Name"].astype("string").str.strip()
    reqb["WF 구분"] = reqb["WF 구분"].astype("string").str.strip().str.upper()

    rows: list[list[str]] = []
    for basis in KNOWN_BASES:
        part = reqb.loc[reqb["소요기준"].eq(basis)]
        divisions = part.dropna(subset=["WF 구분"]).groupby("공정")["WF 구분"]
        single = divisions.nunique().eq(1)
        buffer_only = single & divisions.first().eq(BUFFER_DIVISION)
        area_counts = [
            int(part.loc[part["Area_Name"].str.casefold().eq(area.casefold()), "공정"].nunique())
            for area in AREA_NAMES
        ]
        rows.append(
            [
                basis,
                _count(len(part)),
                _count(part["공정"].nunique()),
                *[_count(count) for count in area_counts],
                _count(int(single.sum())),
                _count(int(buffer_only.sum())),
            ]
        )
    others = reqb.loc[~reqb["소요기준"].isin(KNOWN_BASES)]
    lines.extend(
        [
            *_table(
                [
                    "소요기준",
                    "행",
                    "공정",
                    *[f"{area} 공정" for area in AREA_NAMES],
                    "WF 구분이 하나뿐인 공정",
                    "그 하나가 BUFFER",
                ],
                rows,
            ),
            "",
        ]
    )
    bases_per_process = reqb.groupby("공정")["소요기준"].nunique()
    mixed = int(bases_per_process.gt(1).sum())
    lines.append(
        f"- 그 밖의 소요기준 {others['소요기준'].nunique():,}종 {len(others):,}행 "
        f"{others['공정'].nunique():,}공정(값은 적지 않는다)"
    )
    lines.append(
        f"- 공정 {reqb['공정'].nunique():,}개 가운데 소요기준이 둘 이상인 공정 "
        f"{mixed:,} (업무 규칙상 0 이어야 한다)"
    )
    lines.append("")
    return lines


# ---------------------------------------------------------------------------------- 8-4 equipment


_PLACEHOLDER_ROW: Final = (
    f"Qual일정 = {LEGACY_QUAL_PLACEHOLDER} (공식 일정 리비전의 원천, 이제 빈 Qual 로 읽음)"
)
_TRUNCATED_ROW: Final = f"**모듈 행 환산비 {TRUNCATED_RATIO}** — 다시 입력할 행"


def check_equipment(session: Session) -> list[str]:
    lines = _heading("8-4", "설비 DB — 옛 Qual 자리표·환산비 0.2·일정 미정·사용기준", "equipment")
    connection = session.equipment
    if connection is None:
        session.notes.append(_note("8-4", f"설비 DB {session.equipment_failure}"))
        return [*lines, f"- 설비 DB — {session.equipment_failure}", ""]
    latest = _latest_equipment_revision(connection)
    if latest is None:
        session.notes.append(_note("8-4", "리비전 0"))
        return [*lines, "- 설비 리비전이 없다(저장한 적이 없다)", ""]
    revision_id, revision_no, contract = latest
    official = session.official_equipment()
    lines.append(f"- 최신 설비 리비전(공통 대장) r{revision_no} · 계약 v{contract}")
    lines.append(
        "- 공식 일정 리비전(일정 칸·비가동은 여기서 센다) — "
        + (_short(official) if isinstance(official, str) else _official_place(official))
    )
    if contract < 3:
        lines.extend(
            [
                "- 최신 리비전이 옛 계약(v2)이라 설비 마스터 표가 없다 — "
                "이 절의 수는 모두 0 이 정상",
                "",
            ]
        )
    rows: list[list[str]] = []
    placeholder = f"DATE '{LEGACY_QUAL_PLACEHOLDER}'"
    master = "equipment_ops.equipment_master_snapshot"
    # 옛 Qual 자리표는 **레거시 원천 행**에만 있다 — 새 일정 표에는 없다(읽기 투영이 빈칸으로 바꿔
    # 넣는다). 공식 일정 리비전이 이관 리비전이면 그 원천 리비전의 행을 세고, 아니면 0 이다. 0027 전
    # DB(설비 시나리오 표 없음)는 최신 리비전이 곧 원천이다.
    placeholder_source = _placeholder_source(official, revision_id)
    rows.append(
        [
            "최신 리비전 설비 마스터 행",
            _safe_scalar(
                connection, f"SELECT count(*) FROM {master} WHERE revision_id = ?", [revision_id]
            ),
        ]
    )
    rows.append(
        [
            _PLACEHOLDER_ROW,
            _safe_scalar(
                connection,
                f"SELECT count(*) FROM {master} "
                f"WHERE revision_id = ? AND qual_date = {placeholder}",
                [placeholder_source],
            )
            if placeholder_source is not None
            else "0",
        ]
    )
    for label, sql in (
        (
            f"Qual일정 = {LEGACY_QUAL_PLACEHOLDER} (모든 리비전 합)",
            f"SELECT count(*) FROM {master} WHERE qual_date = {placeholder}",
        ),
        (
            f"Qual일정 = {LEGACY_QUAL_PLACEHOLDER} 이 든 리비전",
            f"SELECT count(DISTINCT revision_id) FROM {master} WHERE qual_date = {placeholder}",
        ),
    ):
        rows.append([label, _safe_scalar(connection, sql)])

    module = "nullif(trim(parent_equipment_id), '') IS NOT NULL"
    ratio_is = "abs(conversion_ratio - {value}) < 1e-9"
    for label, condition in (
        ("모듈 행(Main 설비 있음)", module),
        (f"모듈 행 환산비 {MODULE_RATIO}", f"{module} AND {ratio_is.format(value=MODULE_RATIO)}"),
        (
            _TRUNCATED_ROW,
            f"{module} AND {ratio_is.format(value=TRUNCATED_RATIO)}",
        ),
        (
            f"Main 설비 없이 환산비 {TRUNCATED_RATIO} 인 행 (Main 설비 도입 전 모듈일 수 있음)",
            f"NOT ({module}) AND {ratio_is.format(value=TRUNCATED_RATIO)}",
        ),
    ):
        rows.append(
            [
                label,
                _safe_scalar(
                    connection,
                    f"SELECT count(*) FROM {master} WHERE revision_id = ? AND {condition}",
                    [revision_id],
                ),
            ]
        )
    # 본문 줄과 요약 8-4m 은 한 번 센 같은 수다 — 어긋남 술어가 갈리지 않는다.
    sums = _module_sum_split(connection, revision_id)
    rows.append(
        [
            "Main 설비 묶음 / 그 가운데 모듈 환산비 합이 1 이 아닌 묶음(±0.01)",
            f"{sums.groups:,} / {sums.off:,}" if isinstance(sums, ModuleSums) else sums,
        ]
    )
    if isinstance(sums, ModuleSums):
        rows.extend(
            [
                ["└ 합이 1 보다 작은 묶음", f"{sums.low:,}"],
                ["└ 합이 1 보다 큰 묶음", f"{sums.high:,}"],
                ["└ 그 가운데 환산비 빈 모듈 행이 든 묶음(빈 값은 1.0 으로 셈)", f"{sums.blank:,}"],
            ]
        )
    lines.extend(["", *_table(["항목", "수"], rows), ""])
    usage: dict[str, str] = {}
    lines.extend(_undated_lines(connection, official, placeholder_source, usage))
    lines.append("")
    facts: dict[str, str] = {}
    lines.extend(_column_shape_lines(connection, revision_id, facts, official=official))
    migration: dict[str, str] = {}
    lines.extend(_scenario_migration_lines(connection, official, migration))
    counted = dict((label, value) for label, value in rows)

    def note() -> list[str]:
        # 「8-4 M 마스터 행 = Qual상태마다 + 빈 + ? · D 개편 전 두 날짜」. 옛 칸 셋은 걷거나 접었다
        # (2026-12-12 보드 답) — `r` 은 8-1 설비 표, `T` 는 8-4m(0.2 가 든 묶음은 합이 1 이 아니다),
        # `Q` 는 걷음. 셋 모두 본문 표에는 그대로 있다.
        statuses = [
            f"{status} {facts[f'Qual상태 {status}']}" for status in QUAL_CONFIRMATION_STATUSES
        ]
        terms = " + ".join(
            [*statuses, f"빈 {facts['Qual상태 빈 칸']}", f"? {facts['Qual상태 그 밖']}"]
        )
        return [
            _note(
                "8-4",
                f"M {counted['최신 리비전 설비 마스터 행']} = {terms}",
                f"D {facts['개편 전 두 날짜']}",
            ),
        ]

    _noted(session.notes, "8-4", note)
    # 모듈 환산비 합 줄도 따로 — 8-4 줄은 확인 코드까지 90 자에 거의 차 칸을 더하지 않는다.
    _noted(session.notes, "8-4m", lambda: [module_sum_note(sums)])
    # 이관 확인 줄은 따로 짓는다 — 8-4 줄이 멈춰도 이 줄은 남는다.
    _noted(session.notes, "8-4s", lambda: [_scenario_migration_note(migration)])
    _noted(session.notes, "8-4u", lambda: [_usage_basis_note(usage)])
    return lines


def _column_shape_lines(
    connection: duckdb.DuckDBPyConnection,
    revision_id: str,
    facts: dict[str, str] | None = None,
    *,
    official: OfficialEquipment | str | None = None,
) -> list[str]:
    """설비 마스터 38열 개편(2026-10-16)이 기대는 값의 꼴 — 공통 칸은 최신(공통 대장) 리비전의 DB
    컬럼을 직접 세고, 일정 칸(정지일정·반출/이설일정)은 **공식 일정 리비전**을 합쳐 읽은 마스터로
    센다(`official` — 0027 뒤 공통 리비전의 마스터 표에는 일정 칸이 비어 있다). `official` 을 주지
    않거나 0027 전 DB 면 최신 리비전의 DB 컬럼을 센다.

    Area Code(`classification_1`)·공정구분(`line_type`)은 계약이 정한 이름(Main·MI·부대, 공정구분
    여섯)만 이름을 적고, 그 밖의 값은 **종류 수와 행 수**로만 접는다(값을 찍지 않는다). 대조는
    앞뒤 공백을 떼고 대소문자를 가리지 않는다. 빠진 `설비가동현황`(`classification_3`)은 DB 에
    남아 있어 그대로 센다. 정지일정(`removal_date`)·반출/이설일정(`relocation_date`)이 둘 다 있는
    행은 개편 전에는 막혀 있었으므로 **개편 전 마지막 리비전**(설비 마이그레이션 23 을 적용하기 전에
    저장한 리비전 가운데 가장 늦은 것, 23 이 없으면 최신 리비전)에서 0 이어야 한다 — 그 수가 기존
    데이터의 숫자·도면이 바뀌지 않는다는 근거다. 개편 뒤에는 두 날짜를 함께 저장할 수 있으므로 최신
    리비전의 수는 정보 줄로 따로 적는다. 마이그레이션 0023 전에도 돈다(옛 컬럼만 본다).
    """
    master = "equipment_ops.equipment_master_snapshot"
    rows: list[list[str]] = []

    def count(condition: str) -> str:
        return _safe_scalar(
            connection,
            f"SELECT count(*) FROM {master} WHERE revision_id = ? AND ({condition})",
            [revision_id],
        )

    def kinds(condition: str, column: str) -> str:
        return _safe_scalar(
            connection,
            f"SELECT count(DISTINCT trim({column})) FROM {master} "
            f"WHERE revision_id = ? AND ({condition})",
            [revision_id],
        )

    def listed(column: str, names: Sequence[str]) -> str:
        quoted = ", ".join("'" + name.casefold().replace("'", "''") + "'" for name in names)
        return f"lower(trim({column})) IN ({quoted})"

    def blank(column: str) -> str:
        return f"nullif(trim({column}), '') IS NULL"

    for title, column, names in (
        ("Area Code(classification_1)", "classification_1", AREA_CODES),
        ("공정구분(line_type)", "line_type", LINE_TYPE_GROUPS),
    ):
        for name in names:
            rows.append(
                [f"{title} = {name}", count(f"lower(trim({column})) = '{name.casefold()}'")]
            )
        rows.append([f"{title} 빈 칸", count(blank(column))])
        other = f"NOT ({blank(column)}) AND NOT ({listed(column, names)})"
        rows.append([f"{title} 그 밖 — 행 / 종류", f"{count(other)} / {kinds(other, column)}"])
    capa_filled = f"NOT ({blank('investment_capa')})"
    rows.append(
        [
            "투자Capa(investment_capa) 값 있는 행 / 종류 / 빈 칸",
            f"{count(capa_filled)} / {kinds(capa_filled, 'investment_capa')} / "
            f"{count(blank('investment_capa'))}",
        ]
    )
    rows.append(
        [
            "설비가동현황(classification_3, 계약에서 빠짐) 값 있는 행",
            count(f"NOT ({blank('classification_3')})"),
        ]
    )
    schedule = _official_master(official)
    for title, column, contract_column in (
        ("정지일정(removal_date)", "removal_date", STOP_DATE_COLUMN),
        ("반출/이설일정(relocation_date)", "relocation_date", RELOCATION_DATE_COLUMN),
    ):
        if isinstance(schedule, pd.DataFrame):
            dates = pd.to_datetime(schedule[contract_column], errors="coerce")
            before_today = int(dates.lt(pd.Timestamp(date.today())).sum())
            value = f"{int(dates.notna().sum()):,} / {before_today:,}"
        elif isinstance(schedule, str):
            value = schedule
        else:
            value = f"{count(f'{column} IS NOT NULL')} / {count(f'{column} < current_date')}"
        rows.append([f"{title} 값 있는 행 / 오늘 전", value])
    both = "removal_date IS NOT NULL AND relocation_date IS NOT NULL"
    before = _pre_column_overhaul_revision(connection)
    rows.append(
        [
            "개편 전 마지막 리비전(설비 마이그레이션 23 적용 전 저장) 번호",
            before[1] if before else "없음",
        ]
    )
    facts = {} if facts is None else facts
    facts["개편 전 두 날짜"] = (
        _safe_scalar(
            connection,
            f"SELECT count(*) FROM {master} WHERE revision_id = ? AND ({both})",
            [before[0]],
        )
        if before
        else "-"
    )
    rows.append(
        [
            "**개편 전 마지막 리비전의 정지일정·반출/이설일정 둘 다 있는 행** — 0 이어야 함",
            facts["개편 전 두 날짜"],
        ]
    )
    if isinstance(schedule, pd.DataFrame):
        both_mask = schedule[STOP_DATE_COLUMN].notna() & schedule[RELOCATION_DATE_COLUMN].notna()
        both_rows = f"{int(both_mask.sum()):,}"
    elif isinstance(schedule, str):
        both_rows = schedule
    else:
        both_rows = count(both)
    rows.append(
        [
            "공식 일정 리비전의 정지일정·반출/이설일정 둘 다 있는 행 (개편 뒤 저장 가능 — 정보)",
            both_rows,
        ]
    )
    for status in QUAL_CONFIRMATION_STATUSES:
        facts[f"Qual상태 {status}"] = count(f"trim(qual_confirmation_status) = '{status}'")
        rows.append([f"Qual상태(qual_confirmation_status) = {status}", facts[f"Qual상태 {status}"]])
    status_listed = listed("qual_confirmation_status", QUAL_CONFIRMATION_STATUSES)
    facts["Qual상태 빈 칸"] = count(blank("qual_confirmation_status"))
    facts["Qual상태 그 밖"] = count(
        f"NOT ({blank('qual_confirmation_status')}) AND NOT ({status_listed})"
    )
    rows.append(["Qual상태 빈 칸", facts["Qual상태 빈 칸"]])
    rows.append(["Qual상태 그 밖", facts["Qual상태 그 밖"]])
    return [
        "- 38열 개편 컬럼 분포(공통 칸은 최신 리비전, 정지·반출/이설일정은 공식 일정 리비전 — 값은 "
        "찍지 않고 계약 이름만 적는다)",
        "",
        *_table(["항목", "수"], rows),
        "",
    ]


def _pre_column_overhaul_revision(
    connection: duckdb.DuckDBPyConnection,
) -> tuple[str, str] | None:
    """설비 마이그레이션 23(38열 개편)을 적용하기 전에 저장한 가장 늦은 리비전의 (id, 번호 글자).

    23 이 아직 없으면 모든 리비전이 개편 전이라 최신 리비전이다. 리비전이 없거나 읽지 못하면 `None`.
    두 시각은 모두 DuckDB 의 `current_timestamp` 기본값이라 같은 시계로 견준다.
    """
    try:
        row = connection.execute(
            """
            WITH cut AS (
                SELECT min(applied_at) AS applied_at
                FROM equipment_meta.schema_migration
                WHERE version = 23
            )
            SELECT revision_id, revision_no
            FROM equipment_ops.revision, cut
            WHERE cut.applied_at IS NULL OR created_at < cut.applied_at
            ORDER BY revision_no DESC
            LIMIT 1
            """
        ).fetchone()
    except duckdb.Error:
        return None
    if row is None:
        return None
    return str(row[0]), f"{int(row[1]):,}"


@dataclass(frozen=True)
class ModuleSums:
    """최신 리비전 Main 설비 묶음의 모듈 환산비 합(본문 「합이 1 이 아닌 묶음」 · 요약 `8-4m`) —
    묶음 수, 합이 ±0.01 밖인 묶음(`off`), 그 가운데 합이 1 보다 작은 것 · 큰 것, 어긋난 묶음
    가운데 환산비가 빈 모듈 행이 든 묶음(합은 빈 값을 1.0 으로 센다). 넷은 한 술어
    (`_module_sum_split`)로 한 번에 센다 — 작음 + 큼 = 어긋남 이 서야 한다."""

    groups: int
    off: int
    low: int
    high: int
    blank: int


def module_sum_note(sums: ModuleSums | str) -> str:
    """요약 `8-4m` — `묶음 n · 어긋남 k = 작음 a + 큼 b · 빈칸 c`, 세지 못했으면 그 까닭 한 칸."""
    if isinstance(sums, str):
        return _note("8-4m", sums)
    return _note(
        "8-4m",
        f"묶음 {sums.groups:,}",
        f"어긋남 {sums.off:,} = 작음 {sums.low:,} + 큼 {sums.high:,}",
        f"빈칸 {sums.blank:,}",
    )


def _module_sum_split(connection: duckdb.DuckDBPyConnection, revision_id: str) -> ModuleSums | str:
    """`ModuleSums` — 못 세면 실패 종류 글. 작음 · 큼 · 빈칸은 어긋남 술어(`abs(합 − 1) > 0.01`)
    안에서만 가른다 — DOUBLE 합이 경계(0.99 · 1.01)에 서도 본문 수와 갈리지 않는다."""
    try:
        found = connection.execute(
            """
            SELECT count(*),
                   count(*) FILTER (WHERE outside),
                   count(*) FILTER (WHERE outside AND total < 1.0),
                   count(*) FILTER (WHERE outside AND total > 1.0),
                   count(*) FILTER (WHERE outside AND blanks > 0)
            FROM (
                SELECT total, blanks, abs(total - 1.0) > 0.01 AS outside
                FROM (
                    SELECT sum(coalesce(conversion_ratio, 1.0)) AS total,
                           count(*) FILTER (WHERE conversion_ratio IS NULL) AS blanks
                    FROM equipment_ops.equipment_master_snapshot
                    WHERE revision_id = ? AND nullif(trim(parent_equipment_id), '') IS NOT NULL
                    GROUP BY trim(parent_equipment_id)
                )
            )
            """,
            [revision_id],
        ).fetchone() or (0, 0, 0, 0, 0)
    except duckdb.Error as exc:
        return _failure(exc)
    groups, off, low, high, blank = (int(value or 0) for value in found)
    return ModuleSums(groups=groups, off=off, low=low, high=high, blank=blank)


def _undated_lines(
    connection: duckdb.DuckDBPyConnection,
    official: OfficialEquipment | str,
    placeholder_source: str | None,
    usage: dict[str, str],
) -> list[str]:
    """일정 미정·사용기준 — 공식 설비 시나리오의 **계산 프레임**(그 시나리오에 일정이 없는 호기를
    뺀 것)을 앱 화면과 같은 셈으로 센다. 옛 자리표에서 온 Qual 미정은 레거시 원천 행만 본다.
    `usage` 에는 요약 8-4u 의 수를 담고, 세지 못했으면 `skip` 에 그 까닭을 담는다."""
    code_max = max((migration.version for migration in load_equipment_migrations()), default=0)
    db_max = max(_versions(connection, "equipment_meta.schema_migration") or [0])
    if db_max < code_max:
        usage["skip"] = "건너뜀"
        return [
            f"- 일정 미정 — 건너뜀: 설비 DB 마이그레이션이 코드보다 낮다({db_max} < {code_max}). "
            "앱을 띄워 `가용설비 현황` 을 연 뒤 앱을 끄고 다시 돌린다(4-2)."
        ]
    if isinstance(official, str):
        usage["skip"] = _short(official)
        return [f"- 일정 미정 — {_short(official)}"]
    if official.snapshot is None:
        usage["skip"] = official.failure or "-"
        return [f"- 일정 미정 — {official.failure or '-'}"]
    try:
        equipment = official.snapshot.calculation_frames()[1]
        undated = undated_equipment(equipment)
    except Exception as exc:  # 검증 오류 문구는 설비명을 싣는다. 종류만 적는다
        usage["skip"] = _failure(exc)
        return [f"- 일정 미정 — {_failure(exc)}"]
    usage_line = _usage_basis_line(equipment, usage)
    counts = undated_counts(undated)
    rows_by_kind = {
        kind: int(undated[UNDATED_KIND_COLUMN].eq(kind).sum()) for kind in UNDATED_KINDS
    }
    parts = " · ".join(
        f"{kind} {format_unit_count(counts[kind])}대({rows_by_kind[kind]:,}행)"
        for kind in UNDATED_KINDS
    )
    placeholder_units = 0
    if placeholder_source is not None:
        try:
            placeholder_ids = {
                str(row[0])
                for row in connection.execute(
                    "SELECT equipment_id FROM equipment_ops.equipment_master_snapshot "
                    f"WHERE revision_id = ? AND qual_date = DATE '{LEGACY_QUAL_PLACEHOLDER}'",
                    [placeholder_source],
                ).fetchall()
            }
        except duckdb.Error:
            placeholder_ids = set()
        qual_rows = undated.loc[undated[UNDATED_KIND_COLUMN].eq(UNDATED_KINDS[1])]
        placeholder_units = int(
            qual_rows[EQUIPMENT_ID_COLUMN].astype("string").isin(placeholder_ids).sum()
        )
    return [
        f"- 일정 미정(`services/undated_equipment.py`, 화면 알림과 같은 셈 — 공식 설비 시나리오) — "
        f"{parts}",
        f"- 그 가운데 Qual 미정 행이 옛 자리표 {LEGACY_QUAL_PLACEHOLDER} 에서 온 것 "
        f"{placeholder_units:,}행",
        usage_line,
    ]


def _official_master(official: OfficialEquipment | str | None) -> pd.DataFrame | str | None:
    """일정 칸을 셀 마스터 — 공식 합친 스냅샷(39칸). 0027 전이거나 주지 않았으면 None(옛 길), 합친
    읽기가 막혔으면 그 실패 글."""
    if not isinstance(official, OfficialEquipment):
        return None
    if official.snapshot is None:
        return official.failure or "-"
    return official.snapshot.equipment


def _placeholder_source(official: OfficialEquipment | str, latest_revision_id: str) -> str | None:
    """옛 Qual 자리표를 셀 레거시 원천 리비전 — 공식 일정 리비전이 이관 리비전이면 그 원천, 새
    리비전이면 None(새 표에는 자리표가 없다). 0027 전 DB(설비 시나리오 표 없음)는 최신
    리비전이다."""
    if isinstance(official, OfficialEquipment):
        return official.legacy_revision_id
    return latest_revision_id


def _scenario_migration_lines(
    connection: duckdb.DuckDBPyConnection,
    official: OfficialEquipment | str,
    facts: dict[str, str],
) -> list[str]:
    """설비 시나리오 이관(0027) 확인 줄 — 시나리오 수, 이관 시나리오 리비전 수와 그 가운데 이관 수,
    이관 전 설비 리비전 수(경계 1행), 공식, 옛 배포 흔적, 공식 리비전의 일정 없음·고아 일정 행.

    이관 직후에는 시나리오 1 · 이관 리비전 = 이관 전 리비전 · 공식 v1 → 마지막 이관 리비전 ·
    흔적 0 · 일정 없음 0 · 고아 0 이다. 시나리오 이름은 사용자가 지은 값이라 찍지 않는다.
    """
    if isinstance(official, str):
        facts["skip"] = _short(official)
        return [f"- 설비 시나리오 이관 확인 — {_short(official)}", ""]

    def scalar(sql: str) -> str:
        return _safe_scalar(connection, sql)

    facts["S"] = scalar("SELECT count(*) FROM equipment_ops.equipment_scenario")
    migrated = f"equipment_scenario_id = '{OPERATIONS_SCENARIO_ID}'"
    facts["L"] = scalar(
        "SELECT count(*) FROM equipment_ops.equipment_schedule_revision "
        f"WHERE {migrated} AND origin = 'legacy'"
    )
    facts["all"] = scalar(
        f"SELECT count(*) FROM equipment_ops.equipment_schedule_revision WHERE {migrated}"
    )
    facts["N"] = scalar(
        "SELECT coalesce((SELECT through_revision_no FROM equipment_ops.equipment_legacy_boundary "
        "ORDER BY boundary_no LIMIT 1), 0)"
    )
    try:
        facts["X"] = f"{legacy_trace_count(connection):,}"
    except duckdb.Error as exc:
        facts["X"] = _failure(exc)
    facts["O"] = (
        f"v{official.release_no}→r{official.schedule_no}"
        if official.release_no is not None and official.schedule_no is not None
        else "-"
    )
    snapshot = official.snapshot
    facts["U"] = f"{len(snapshot.unscheduled_units):,}" if snapshot is not None else "-"
    facts["G"] = f"{snapshot.orphan_rows:,}" if snapshot is not None else "-"
    layout = _layout_overlay_counts(connection)
    facts["Y"] = layout["units"]
    rows = [
        ["설비 시나리오", facts["S"]],
        [
            "이관 시나리오(operations) 리비전 / 그 가운데 이관(legacy)",
            f"{facts['all']} / {facts['L']}",
        ],
        ["이관 전 설비 리비전(이관 경계 1행) — 이관 리비전 수와 같아야 함", facts["N"]],
        ["공식", _official_place(official)],
        ["**경계 뒤 계약 v3 공통(옛 배포로 저장한 흔적)** — 0 이어야 함", facts["X"]],
        [
            "공식 일정 리비전의 일정 없음 호기 / 고아 일정 행(이관 직후 0)",
            f"{facts['U']} / {facts['G']}",
        ],
        [
            "가정 배치 차이(0031 — ACTIVE 시나리오 최신의 저장된 행): 시나리오 / 호기 / 요소 / "
            "이름표",
            f"{layout['scenarios']} / {layout['units']} / {layout['marks']} / {layout['labels']}",
        ],
        [
            "**배치 옛 코드 흔적(차이가 있는 리비전 뒤 지문 없이 저장된 리비전)** — 0 이어야 함",
            layout["traces"],
        ],
    ]
    return ["- 설비 시나리오 이관 확인(0027)", "", *_table(["항목", "수"], rows), ""]


def _layout_overlay_counts(connection: duckdb.DuckDBPyConnection) -> dict[str, str]:
    """가정 배치 차이(설비 0031) 셈 — ACTIVE 설비 시나리오 최신마다 저장된 호기·요소·이름표 차이 행
    수의 합과 그런 시나리오 수, 옛 코드 흔적(0031 을 모르는 옛 판이 차이 있는 리비전 뒤에 저장한
    리비전) 수. 앱의 목록 투영(`scenario_rows`)을 그대로 읽는다 — 값·이름은 찍지 않는다. 0031 직후는
    모두 0 이다."""
    try:
        listed = [row for row in scenario_rows(connection) if row["status"] == "ACTIVE"]
    except duckdb.Error as exc:
        failed = _failure(exc)
        return dict.fromkeys(("scenarios", "units", "marks", "labels", "traces"), failed)

    def total(column: str) -> int:
        return sum(int(str(row[column] or 0)) for row in listed)

    differing = sum(
        1
        for row in listed
        if int(str(row["latest_layout_unit_count"] or 0))
        + int(str(row["latest_layout_mark_count"] or 0))
        + int(str(row["latest_layout_label_count"] or 0))
    )
    return {
        "scenarios": f"{differing:,}",
        "units": f"{total('latest_layout_unit_count'):,}",
        "marks": f"{total('latest_layout_mark_count'):,}",
        "labels": f"{total('latest_layout_label_count'):,}",
        "traces": f"{total('layout_trace_count'):,}",
    }


def _scenario_migration_note(facts: dict[str, str]) -> str:
    """요약의 8-4s — 「8-4s G0 · Y0」(고아 일정 행 · 가정 배치 차이 호기 행). 옛 칸 `S` 는 7-8
    `eq_scenario` 로 접고 `L` · `O` · `X` · `U` 는 걷었다(2026-12-12 보드 답 — 본문 표에는 그대로
    있다). `--check-summary` 는 수만 셈하므로 옛 칸이 든 지난 요약 줄도 그대로 받는다."""
    if "skip" in facts:
        return _note("8-4s", facts["skip"])
    return _note("8-4s", f"G{facts['G']}", f"Y{facts['Y']}")


# 사용기준 「다른 값」 가운데 줄 수만 따로 세는 앞글자(값은 찍지 않는다). 셈 규칙은 정확히 같은 값만
# 세고(`COUNTED_USAGE_BASIS`), 이 앞글자로 시작해도 세지 않는다.
USAGE_WATCHED_PREFIX: Final = "HBM"


def _usage_basis_line(equipment: pd.DataFrame, usage: dict[str, str]) -> str:
    """세는 사용기준(HBM·EDP)마다의 행 수와 가용대수에서 빠지는 설비 대수.

    설비 일정 기준 가용대수는 사용기준이 HBM·EDP 인 호기만 센다(2026-10-08 사용자 결정).
    사용기준을 비워 둔 옛 리비전은 그 결정으로 가용대수에서 빠지므로 배포마다 이 수를 받아 본다.
    세는 값은 계약 상수라 이름을 적고, 그 밖의 값(사용기준 글자)은 찍지 않고 `다른 값` 으로
    접는다. 그 가운데 `USAGE_WATCHED_PREFIX` 로 시작하는 줄 수만 따로 센다 — 셈 규칙은 그대로이고
    사내가 칸을 채우는 동안 그 꼴이 몇 줄인지 받는다(2026-11-05 사용자 답).
    """
    try:
        keys = usage_basis_key(equipment[USAGE_BASIS_COLUMN])
        by_basis = {
            basis: int(keys.eq(basis.strip().casefold()).fillna(False).astype(bool).sum())
            for basis in COUNTED_USAGE_BASIS
        }
        counted = counts_for_capacity(equipment)
        counted_rows = int(counted.sum())
        blank_rows = int(keys.isna().sum())
        prefixed_rows = int(
            (
                keys.str.startswith(USAGE_WATCHED_PREFIX.casefold()).fillna(False).astype(bool)
                & ~counted
            ).sum()
        )
        excluded_units = usage_excluded_count(usage_excluded_equipment(equipment))
        total_units = int(unit_keys(equipment).nunique())
    except Exception as exc:  # 검증 오류 문구는 설비명을 싣는다. 종류만 적는다
        usage["skip"] = _failure(exc)
        return f"- 사용기준 — {_failure(exc)}"
    other_rows = len(equipment) - counted_rows - blank_rows
    counted_parts = " · ".join(f"{basis} {rows:,}행" for basis, rows in by_basis.items())
    usage.update(
        {
            "total": f"{len(equipment):,}",
            "terms": " + ".join(
                [
                    *(f"{basis[0]} {rows:,}" for basis, rows in by_basis.items()),
                    f"앞 {prefixed_rows:,}",
                    f"다른 {other_rows - prefixed_rows:,}",
                    f"빈 {blank_rows:,}",
                ]
            ),
            "excluded": f"{format_unit_count(excluded_units)}/{total_units:,}",
        }
    )
    return (
        "- 사용기준(`equipment_contract.counts_for_capacity`, 설비 일정 기준 가용대수는 "
        f"{'·'.join(COUNTED_USAGE_BASIS)} 만 센다) — {counted_parts} · 다른 값 {other_rows:,}행 · "
        f"빈 칸 {blank_rows:,}행 / 가용대수에서 빠지는 설비 {format_unit_count(excluded_units)}대"
        f"(설비 {total_units:,}대 중) · 다른 값 가운데 {USAGE_WATCHED_PREFIX} 으로 시작하는 줄 "
        f"{prefixed_rows:,}행"
    )


def _usage_basis_note(usage: dict[str, str]) -> str:
    """요약의 8-4u — 「8-4u 행 9 = H 6 + E 1 + 앞 0 + 다른 1 + 빈 1 · 뺌 2/6」. 세는 값은 첫
    글자로만 적는다 — 요약 줄은 사내 자가 점검(런북 5장)에 걸리는 글자를 싣지 않는다. 뜻은 런북
    8-6 범례."""
    if "skip" in usage:
        return _note("8-4u", usage["skip"])
    return _note("8-4u", f"행 {usage['total']} = {usage['terms']}", f"뺌 {usage['excluded']}")


# ---------------------------------------------------------------------------------- 8-10 census

# 센서스가 보는 리비전. 기본은 시나리오마다 활성 리비전과 공식버전 대상(런북 6-3 a
# `--active-only` 와 같은 묶음)이고, `--census-all-revisions` 면 저장된 모든 리비전이다.
_ACTIVE_REVISIONS: Final = (
    "picked AS (SELECT revision_id FROM app_meta.scenario_revision "
    "WHERE revision_id IN (SELECT active_revision_id FROM app_meta.scenario) "
    "OR revision_id IN (SELECT revision_id FROM app_meta.official_release))"
)
_ALL_REVISIONS: Final = "picked AS (SELECT revision_id FROM app_meta.scenario_revision)"

# 편집 격자가 상한 1 로 받는 값 칸과, 하한 0 으로 받는 값 칸 전부. 격자의 범위는
# `components/reference_grid.GRID_FORMATS` 다 — 화면 모듈이라 부르지 않고 시험이 맞대 본다.
# Excel 붙여넣기가 그 범위를 거치지 않던 때(사내 리뷰 202610120655 E5)의 값이 저장 리비전에
# 남았을 수 있다.
CENSUS_RATIO_COLUMNS: Final[tuple[tuple[str, str], ...]] = (
    ("RQ_RUN_RATE", "CAPA_RUN_RATE"),
    ("RQ_LOT_RATIO", "Lot 측정률"),
    ("RQ_WF_RATIO", "WF측정률"),
)
CENSUS_VALUE_COLUMNS: Final[tuple[tuple[str, str], ...]] = (
    ("RQ_UPEH", "UPEH"),
    ("RQ_UPEH", "ST"),
    ("RQ_RUN_RATE", "CAPA_RUN_RATE"),
    ("RQ_VITAL", "편중률"),
    ("RQ_LOT_RATIO", "Lot 측정률"),
    ("RQ_WF_RATIO", "WF측정률"),
    ("RQ_RUN_DAY", "RUN_DAY"),
    ("RQ_EQP_OWN", "설비보유"),
    ("RQ_EQP_LENT", "설비대여평가"),
    ("RQ_EQP_AVBL", "가용대수"),
)
# `WF 구분` 칸이 있는 리비전 표 — 계산은 이 칸의 대소문자를 접지 않는다(결정 6).
CENSUS_DIVISION_TABLES: Final[tuple[str, ...]] = (
    "RQ_CHIP_EQ",
    "RQ_CHIP_QTY",
    "RQ_LOT_RATIO",
    "RQ_REQB",
    "RQ_UPEH",
    "RQ_WF_RATIO",
    "RQ_YLD",
)

# 대당 Capa 계산(`unit_capacity.calculate_unit_capacity`)은 효율·편중률·모듈수·RUN_DAY 의 빈 칸을
# **제외 뒤에 남은 경로에서만** 막는다(2026-11-01 사용자 결정 — 결정 7 고침). 고치기 전에는 제외를
# 정하기 전에 막아, 붙은 경로가 모두 뒤에서 빠질 경로(Main UPEH 0 이하 · 효율 0 이하 · 측정률
# 음수)인 칸 하나에도 그 리비전 계산이 멈췄다. 이 SQL 은 그런 칸을 리비전마다 센다 — 고침이 살린
# 칸의 규모다. 연결은 계산과 같은 키이고 글자 키는 앞뒤 공백을 떼어 견준다(`Area_Name` 은 대소문자도
# 무시). BOX·PCB 경로는 계산 대상이 아니라 처음부터 뺀다. 측정률 값 0 경로(`unmeasured` —
# `unit_capacity.zero_measured`)는 빠지지 않지만 소요가 늘 0 이라 계산이 그 경로의 빈 칸을 보지
# 않는다. 그래서 `C9` 은 `only_dropped`(빠질 경로만), 8-12 목록은 빠지지도 0 도 아닌 경로가 붙은
# 칸(`NOT unchecked`)이다 — 계산이 그 칸으로 멈춘다. `CUSTOM` 은 0039 전 사본(`_before_custom` —
# 리비전 표를 채우는 것과 같은 판정)에서만 빼고 맞댄다 — 그 사본에는 칸이 없고, 모든 행이 한
# 값(빈 값 표지)과 같은 뜻이라 빼고 맞대도 같다. 0039 뒤로 적힌 사본에 칸이 없으면 이 SQL 도
# 멈춰 드러난다.


def _performance_join(alias: str, *, custom: bool) -> str:
    """측정률 표(`alias`)를 경로(`perf`)에 붙이는 조건 — 계산과 같은 키."""
    custom_condition = f'AND trim({alias}."CUSTOM") = perf.cu ' if custom else ""
    return (
        f'{alias}.revision_id = perf.revision_id AND {alias}."생산계획년월" = perf.m '
        f'AND lower(trim({alias}."Area_Name")) = perf.a AND trim({alias}."공정") = perf.p '
        f'AND trim({alias}."STEP_SEQ") = perf.s AND trim({alias}."MCP_SEQ") = perf.c '
        f'AND trim({alias}."양산구분") = perf.q AND trim({alias}."제품정보") = perf.g '
        f'AND trim({alias}."Stack") = perf.k {custom_condition}'
        f'AND trim({alias}."WF 구분") = perf.w'
    )


_BLANK_CAPACITY_CELLS: Final = """
WITH {picked},
perf AS MATERIALIZED (
    SELECT u.revision_id, u."생산계획년월" AS m, trim(u."공정") AS p, trim(u."양산구분") AS q,
           lower(trim(u."Area_Name")) AS a, trim(u."STEP_SEQ") AS s, trim(u."MCP_SEQ") AS c,
           trim(u."제품정보") AS g, trim(u."Stack") AS k,{custom_column}
           trim(u."WF 구분") AS w,
           coalesce(lower(trim(u."Area_Name")) = 'main' AND u."UPEH" <= 0, false) AS upeh_out
    FROM rev_data.rq_upeh AS u JOIN picked USING (revision_id)
    WHERE upper(trim(u."소요기준")) NOT IN ('BOX', 'PCB')
),
routes AS MATERIALIZED (
    SELECT perf.revision_id, perf.m, perf.p, perf.q,
           perf.upeh_out
           OR coalesce(rr."CAPA_RUN_RATE" <= 0, false)
           OR coalesce(lr."Lot 측정률" < 0, false)
           OR coalesce(wr."WF측정률" < 0, false) AS dropped,
           coalesce(lr."Lot 측정률" = 0, false)
           OR coalesce(wr."WF측정률" = 0, false) AS unmeasured
    FROM perf
    LEFT JOIN rev_data.rq_run_rate AS rr
      ON rr.revision_id = perf.revision_id AND rr."생산계획년월" = perf.m
     AND trim(rr."공정") = perf.p AND trim(rr."양산구분") = perf.q
    LEFT JOIN rev_data.rq_lot_ratio AS lr ON {lot_join}
    LEFT JOIN rev_data.rq_wf_ratio AS wr ON {wf_join}
),
datasets AS (
    SELECT r.revision_id, d.dataset_id
    FROM app_meta.scenario_revision AS r JOIN picked USING (revision_id)
    JOIN app_meta.dataset AS d ON d.scenario_id = r.scenario_id
),
cells AS (
    SELECT b.revision_id, bool_and(routes.dropped) AS only_dropped,
           bool_and(routes.dropped OR routes.unmeasured) AS unchecked
    FROM rev_data.rq_run_rate AS b JOIN picked USING (revision_id)
    JOIN routes ON routes.revision_id = b.revision_id AND routes.m = b."생산계획년월"
     AND routes.p = trim(b."공정") AND routes.q = trim(b."양산구분")
    WHERE b."CAPA_RUN_RATE" IS NULL
    GROUP BY b.revision_id, b.source_row_no
    UNION ALL
    SELECT b.revision_id, bool_and(routes.dropped),
           bool_and(routes.dropped OR routes.unmeasured)
    FROM rev_data.rq_vital AS b JOIN picked USING (revision_id)
    JOIN routes ON routes.revision_id = b.revision_id AND routes.m = b."생산계획년월"
     AND routes.p = trim(b."공정") AND routes.q = trim(b."양산구분")
    WHERE b."편중률" IS NULL
    GROUP BY b.revision_id, b.source_row_no
    UNION ALL
    SELECT b.revision_id, bool_and(routes.dropped),
           bool_and(routes.dropped OR routes.unmeasured)
    FROM rev_data.rq_run_day AS b JOIN picked USING (revision_id)
    JOIN routes ON routes.revision_id = b.revision_id AND routes.m = b."생산계획년월"
     AND routes.p = trim(b."공정")
    WHERE b."RUN_DAY" IS NULL
    GROUP BY b.revision_id, b.source_row_no
    UNION ALL
    SELECT datasets.revision_id, bool_and(routes.dropped),
           bool_and(routes.dropped OR routes.unmeasured)
    FROM ref_data.rq_module AS b JOIN datasets USING (dataset_id)
    JOIN routes ON routes.revision_id = datasets.revision_id AND routes.p = trim(b."공정")
    WHERE b."모듈수" IS NULL
    GROUP BY datasets.revision_id, b.source_row_no
)
SELECT revision_id, count(*) FROM cells WHERE {condition} GROUP BY 1
"""


@dataclass(frozen=True)
class CensusScope:
    """센서스가 보는 리비전 묶음 — CTE 한 덩이와 그 리비전 수."""

    picked: str
    revisions: int
    label: str


@dataclass(frozen=True)
class CensusRow:
    """센서스 한 줄. `hit` 은 그 꼴이 하나라도 있는 리비전(또는 데이터셋·설비 리비전) 수다."""

    key: str
    label: str
    basis: str
    unit: str
    scope: str = "리비전"
    hit: int = 0
    seen: int = 0
    count: int = 0
    failure: str | None = None
    parts: tuple[tuple[str, int], ...] = ()

    @property
    def figure(self) -> str:
        """수 — 나눠 센 줄은 `합 = 이름 수 + 이름 수`(요약 줄의 식 검산이 본다)."""
        if not self.parts:
            return f"{self.count:,}"
        return f"{self.count:,} = " + " + ".join(f"{name} {count:,}" for name, count in self.parts)

    def cells(self) -> list[str]:
        if self.failure is not None:
            return [self.key, self.label, self.basis, "-", self.failure]
        return [
            self.key,
            self.label,
            self.basis,
            f"{self.hit:,} / {self.seen:,} {self.scope}",
            f"{self.unit} {self.figure}",
        ]


def _by_owner(
    connection: duckdb.DuckDBPyConnection, sql: str, params: Sequence[object] = ()
) -> Counter[str]:
    """`SELECT 주인, 개수` 결과 → 주인마다 개수(0 은 뺀다)."""
    return Counter(
        {
            str(owner): int(count)
            for owner, count in connection.execute(sql, list(params)).fetchall()
            if count
        }
    )


def _cells_where(
    connection: duckdb.DuckDBPyConnection,
    scope: CensusScope,
    columns: Sequence[tuple[str, str]],
    condition: str,
) -> Counter[str]:
    """리비전 표의 값 칸이 `condition`(`{value}` 자리)에 걸리는 행 수를 리비전마다 더한다."""
    found: Counter[str] = Counter()
    for logical, column in columns:
        value = f't."{column}"'
        found.update(
            _by_owner(
                connection,
                f"WITH {scope.picked} SELECT t.revision_id, count(*) "
                f"FROM rev_data.{REVISION_TABLES[logical]} AS t JOIN picked USING (revision_id) "
                f"WHERE {condition.format(value=value)} GROUP BY 1",
            )
        )
    return found


def _census_key_columns(connection: duckdb.DuckDBPyConnection, table: str) -> list[str]:
    """리비전 표의 키 칸(값 칸 `DOUBLE`·주인·행 번호·`WF 구분` 을 뺀 것).

    글자 칸은 앞뒤 공백을 떼어 견준다 — 계산이 키를 붙이기 전에 하는 것과 같다.
    """
    columns = connection.execute(
        "SELECT column_name, data_type FROM duckdb_columns() "
        "WHERE schema_name = 'rev_data' AND table_name = ? ORDER BY column_index",
        [table],
    ).fetchall()
    keys: list[str] = []
    for name, kind in columns:
        if name in ("revision_id", "source_row_no", "WF 구분") or kind == "DOUBLE":
            continue
        keys.append(f'trim(t."{name}")' if kind == "VARCHAR" else f't."{name}"')
    return keys


def _census_division_case(
    connection: duckdb.DuckDBPyConnection, scope: CensusScope
) -> Counter[str]:
    """`WF 구분` 의 대소문자만 다른 행이 같은 키에 둘 이상 있는 키 수 — 표 일곱의 합."""
    found: Counter[str] = Counter()
    for logical in CENSUS_DIVISION_TABLES:
        table = REVISION_TABLES[logical]
        keys = ", ".join(_census_key_columns(connection, table))
        found.update(
            _by_owner(
                connection,
                f"""
                WITH {scope.picked}
                SELECT revision_id, count(*) FROM (
                    SELECT t.revision_id
                    FROM rev_data.{table} AS t JOIN picked USING (revision_id)
                    GROUP BY t.revision_id, {keys}, lower(trim(t."WF 구분"))
                    HAVING count(DISTINCT trim(t."WF 구분")) > 1
                ) GROUP BY 1
                """,
            )
        )
    return found


def _picked_revisions(connection: duckdb.DuckDBPyConnection, scope: CensusScope) -> list[str]:
    return [
        str(row[0])
        for row in connection.execute(
            f"WITH {scope.picked} SELECT revision_id FROM picked ORDER BY 1"
        ).fetchall()
    ]


def _census_route_folds(connection: duckdb.DuckDBPyConnection, scope: CensusScope) -> Counter[str]:
    """`RQ_REQB` 에서 계산이 앞 행과 같은 경로로 접는 행 가운데 글자 그대로는 다른 행.

    접는 규칙은 등록·계산과 같은 `frame_contracts.duplicate_route_rows` 다(앞뒤 공백 · 소요기준
    `WAFER` · `Area_Name` 대소문자). 리비전마다 따로 읽어 한 번에 한 리비전만 메모리에 둔다.
    `CUSTOM` 은 0039 전 사본(`_before_custom`)에서만 키에서 뺀다 — 그 사본은 칸이 없고 모든 행이 한
    값과 같은 뜻이다.
    """
    before_custom = _before_custom(connection)
    keys = [column for column in REQB_COLUMNS if column != CUSTOM_COLUMN or not before_custom]
    columns = ", ".join(f'"{column}"' for column in keys)
    found: Counter[str] = Counter()
    for revision_id in _picked_revisions(connection, scope):
        frame = connection.execute(
            f"SELECT {columns} FROM rev_data.rq_reqb WHERE revision_id = ?", [revision_id]
        ).fetch_df()
        folded = duplicate_route_rows(frame, keys) & ~frame.duplicated(subset=keys)
        if folded.any():
            found[revision_id] = int(folded.sum())
    return found


def _blank_capacity_cells(
    connection: duckdb.DuckDBPyConnection, scope: CensusScope, condition: str
) -> Counter[str]:
    custom = not _before_custom(connection)
    return _by_owner(
        connection,
        _BLANK_CAPACITY_CELLS.format(
            picked=scope.picked,
            custom_column=' trim(u."CUSTOM") AS cu,' if custom else "",
            lot_join=_performance_join("lr", custom=custom),
            wf_join=_performance_join("wr", custom=custom),
            condition=condition,
        ),
    )


def _census_blank_capacity(
    connection: duckdb.DuckDBPyConnection, scope: CensusScope
) -> Counter[str]:
    return _blank_capacity_cells(connection, scope, "only_dropped")


def _census_merge_gaps(connection: duckdb.DuckDBPyConnection, scope: CensusScope) -> CensusCount:
    """월 머지로 만든 시나리오의 리비전마다 첫 달 ~ 끝 달 사이 어느 월 표에도 없는 달."""
    merged = [
        str(row[0])
        for row in connection.execute(
            f"WITH {scope.picked} SELECT r.revision_id "
            "FROM app_meta.scenario_revision AS r JOIN picked USING (revision_id) "
            "JOIN app_meta.dataset AS d ON d.scenario_id = r.scenario_id "
            "WHERE d.source_type = ?",
            [MONTH_MERGE_SOURCE],
        ).fetchall()
    ]
    months_sql = " UNION ".join(
        f'SELECT "생산계획년월" FROM rev_data.{REVISION_TABLES[name]} WHERE revision_id = ?'
        for name in MONTHLY_TABLES
    )
    found: Counter[str] = Counter()
    for revision_id in merged:
        months = [
            int(row[0])
            for row in connection.execute(
                months_sql, [revision_id] * len(MONTHLY_TABLES)
            ).fetchall()
            if row[0] is not None
        ]
        gaps = len(missing_calendar_months(months))
        if gaps:
            found[revision_id] = gaps
    return len(found), len(merged), sum(found.values())


def _plan_flag_kind(flags: Sequence[object]) -> list[str]:
    """원천 `계획기초정보여부` 값마다 `Y` · `N` · `빈칸` · `다른표기` — 앱의 판정 그대로.

    `Y` 는 앱의 계획 행 판정(`plan_row_mask`)이 받는 값이고(「`Y`」 뒤 탭 · 줄바꿈도), `N` 은
    같은 다듬기(파이썬 `str.strip()` · 대문자)로 `N` 인 값이다. 다듬어 빈 글이면 `빈칸`(빈 값 ·
    공백 · 탭 · 줄바꿈뿐), 그 밖은 `다른표기` 다 — 앱이 `Y` 로도 `N` 으로도 받지 못하는 꼴만 든다.
    """
    frame = pd.DataFrame({"계획기초정보여부": pd.Series(list(flags), dtype="object")})
    planned = plan_row_mask(frame)
    trimmed = frame["계획기초정보여부"].astype("string").str.strip().str.upper().fillna("")
    return [
        "Y" if bool(plan) else "N" if text == "N" else "빈칸" if not text else "다른표기"
        for plan, text in zip(planned, trimmed, strict=True)
    ]


def _census_plan_flag(connection: duckdb.DuckDBPyConnection, scope: CensusScope) -> CensusSplit:
    """원천 `계획기초정보여부` 가 앱이 `Y` · `N` 으로 받지 못하는 행 — `빈칸`(빈 값 · 공백뿐)과
    `다른표기`(그 밖의 글자)로 나눠 센다. 값은 찍지 않는다.

    가르는 것은 앱의 계획 행 판정(`_plan_flag_kind` — `plan_row_mask`)이다(2026-11-12 사용자 답
    ②-8 (가)). DuckDB `trim` 은 탭 · 줄바꿈을 떼지 않으므로, SQL 은 `upper(trim(…)) NOT IN
    ('Y', 'N')` 으로 넓게 거르고 파이썬이 앱처럼 다시 가른다 — 「`Y`」 뒤 탭처럼 앱이 `Y` 로 받는
    꼴은 세지 않는다. 그래서 합이 지난 리뷰의 C11(거르는 식만으로 센 수)보다 작을 수 있다.

    둘은 고칠 길이 다르다 — 빈 칸은 원천이 정하지 않은 행이고, 다른 표기는 대개 계획 행으로 잡히지
    않아 계획이 빠지는 결함 후보다(사내 리뷰 202611111500 물음 lines-8 Q4). 본 리비전의 시나리오가
    가진 데이터셋 가운데 원천 행이 있는 것(복제는 원천 행이 없다)만 센다.
    """
    rows = connection.execute(
        f"""
        WITH {scope.picked},
        sets AS (
            SELECT DISTINCT d.dataset_id
            FROM app_meta.scenario_revision AS r JOIN picked USING (revision_id)
            JOIN app_meta.dataset AS d ON d.scenario_id = r.scenario_id
        )
        SELECT c.dataset_id,
            CASE WHEN upper(trim(coalesce(c."계획기초정보여부", ''))) NOT IN ('Y', 'N')
                THEN coalesce(c."계획기초정보여부", '') END AS flag,
            count(*)
        FROM raw_data.core_data AS c JOIN sets USING (dataset_id)
        GROUP BY 1, 2
        """
    ).fetchall()
    filtered = [(str(dataset_id), flag, int(count)) for dataset_id, flag, count in rows]
    kinds = _plan_flag_kind([flag for _, flag, _ in filtered if flag is not None])
    blank: Counter[str] = Counter()
    other: Counter[str] = Counter()
    for (dataset_id, _, count), kind in zip(
        [row for row in filtered if row[1] is not None], kinds, strict=True
    ):
        if kind == "빈칸":
            blank[dataset_id] += count
        elif kind == "다른표기":
            other[dataset_id] += count
    return CensusSplit(
        hit=len(blank.keys() | other.keys()),
        seen=len({dataset_id for dataset_id, _, _ in filtered}),
        parts=(("빈칸", sum(blank.values())), ("다른표기", sum(other.values()))),
    )


def _census_equipment_names(connection: duckdb.DuckDBPyConnection) -> CensusCount:
    """설비 마스터에서 앞뒤 공백·대소문자만 다른 설비명 묶음 — 수는 최신 리비전의 묶음 수."""
    found = _by_owner(
        connection,
        """
        SELECT revision_id, count(*) FROM (
            SELECT revision_id FROM equipment_ops.equipment_master_snapshot
            GROUP BY revision_id, lower(trim(equipment_id))
            HAVING count(DISTINCT equipment_id) > 1
        ) GROUP BY 1
        """,
    )
    seen = _scalar(connection, "SELECT count(*) FROM equipment_ops.revision")
    latest = _latest_equipment_revision(connection)
    return len(found), seen, 0 if latest is None else found.get(latest[0], 0)


class _NotOpened(Exception):
    """센서스 줄이 볼 DB 를 열지 못했다 — 문구는 이 스크립트가 지은 것뿐이다."""


def _opened(connection: duckdb.DuckDBPyConnection | None, label: str) -> duckdb.DuckDBPyConnection:
    if connection is None:
        raise _NotOpened(f"{with_object_particle(label)} 열지 못함")
    return connection


CensusCount = tuple[int, int, int]


class CensusSplit(NamedTuple):
    """(걸린 수, 본 수, 꼴을 나눠 센 (이름, 수)) — 줄의 수는 나눈 수의 합이다."""

    hit: int
    seen: int
    parts: tuple[tuple[str, int], ...]


CensusRun = Callable[[Session, CensusScope], CensusCount | CensusSplit]


@dataclass(frozen=True)
class CensusItem:
    """센서스 한 줄의 정의 — `run` 은 (걸린 수, 본 수, 꼴의 수) 를 돌려준다. 꼴을 나눠 세는 줄은
    `CensusSplit` 이고 줄의 수는 그 합이다 — 키 · 합은 지난 리뷰와 그대로 견준다.

    `key`(C1 ~)는 전송용 요약이 이 줄을 가리키는 이름이다 — 줄을 더할 때는 끝에 새 번호로 더하고
    지운 번호를 다시 쓰지 않는다(옮겨 적은 지난 리뷰와 견준다). `basis` 는 이 수가 근거가 되는
    `docs/TODO.md` 결정과 그 가운데 잰 부분이다 — 수가 0 이어도 결정을 닫지는 않는다(사외가
    사용자에게 묻는다).
    """

    key: str
    label: str
    basis: str
    unit: str
    run: CensusRun
    scope: str = "리비전"

    def measure(self, session: Session, scope: CensusScope) -> CensusRow:
        row = CensusRow(
            key=self.key, label=self.label, basis=self.basis, unit=self.unit, scope=self.scope
        )
        try:
            measured = self.run(session, scope)
        except _NotOpened as exc:
            return replace(row, failure=str(exc))
        except Exception as exc:  # 한 줄이 멈춰도 다음 줄은 센다. 문구는 찍지 않는다
            return replace(row, failure=_failure(exc))
        if isinstance(measured, CensusSplit):
            total = sum(count for _, count in measured.parts)
            return replace(
                row, hit=measured.hit, seen=measured.seen, count=total, parts=measured.parts
            )
        hit, seen, count = measured
        return replace(row, hit=hit, seen=seen, count=count)


def _per_revision(count: Callable[..., Counter[str]], *args: object) -> CensusRun:
    """리비전마다 센 수 → (걸린 리비전, 본 리비전, 합)."""

    def run(session: Session, scope: CensusScope) -> CensusCount:
        found = count(_opened(session.simulation, "시뮬레이션 DB"), scope, *args)
        return len(found), scope.revisions, sum(found.values())

    return run


def _on_simulation(
    count: Callable[[duckdb.DuckDBPyConnection, CensusScope], CensusCount | CensusSplit],
) -> CensusRun:
    return lambda session, scope: count(_opened(session.simulation, "시뮬레이션 DB"), scope)


# 센서스 줄 차례. 근거는 `docs/TODO.md` 「사내 리뷰 `202610120655` 후속 — 사용자 결정 대기」 의
# 번호와 그 리뷰의 결함 ID, 괄호는 그 결정 가운데 이 줄이 재는 부분이다 — 결정 9·10 처럼 권장이
# 「지금대로」 가 아닌 결정도 있고, 센서스가 그 결정 전부를 재지도 않는다. 「참고 · 고침」 은 이미
# 고친 것(결정 7 처럼 사용자 결정으로 고친 것 포함)의 남은 꼴이다. 결정 6·9 는 옛 리비전이 대상이라
# 기본(활성·공식) 범위의 0 은 근거가 되지 못한다.
_OLD_REVISIONS: Final = " — 옛 리비전은 `--census-all-revisions` 일 때만"
CENSUS_ITEMS: Final[tuple[CensusItem, ...]] = (
    CensusItem(
        "C1",
        "효율·측정률 1 초과(`CAPA_RUN_RATE`·`Lot 측정률`·`WF측정률`)",
        "근거 · 결정 8(E5 범위 밖 값)",
        "칸",
        _per_revision(_cells_where, CENSUS_RATIO_COLUMNS, "{value} > 1"),
    ),
    CensusItem(
        "C2",
        "편집 값 칸 음수(UPEH·ST·효율·편중률·측정률·RUN_DAY·보유·대여평가·가용)",
        "근거 · 결정 8(E5 범위 밖 값)",
        "칸",
        _per_revision(_cells_where, CENSUS_VALUE_COLUMNS, "{value} < 0"),
    ),
    CensusItem(
        "C3",
        "`RQ_RUN_DAY` 0 칸",
        "참고 · 고침 E2",
        "칸",
        _per_revision(_cells_where, (("RQ_RUN_DAY", "RUN_DAY"),), "{value} = 0"),
    ),
    CensusItem(
        "C4",
        "`RQ_PKG_PLAN` 빈 생산수량",
        "참고 · 고침 P5",
        "행",
        _per_revision(_cells_where, (("RQ_PKG_PLAN", "생산수량"),), "{value} IS NULL"),
    ),
    CensusItem(
        "C5",
        "빈 보유대수(`RQ_EQP_OWN`)",
        "근거 · 결정 8(P7 빈 보유대수)",
        "칸",
        _per_revision(_cells_where, (("RQ_EQP_OWN", "설비보유"),), "{value} IS NULL"),
    ),
    CensusItem(
        "C6",
        "빈 대여평가(`RQ_EQP_LENT`)",
        "근거 · 결정 8(P7 빈 대여평가)",
        "칸",
        _per_revision(_cells_where, (("RQ_EQP_LENT", "설비대여평가"),), "{value} IS NULL"),
    ),
    CensusItem(
        "C7",
        "같은 키에 `WF 구분` 대소문자만 다른 행이 둘 이상(표 일곱)",
        f"근거 · 결정 6(P8 대소문자 겹침{_OLD_REVISIONS})",
        "키",
        _per_revision(_census_division_case),
    ),
    CensusItem(
        "C8",
        "`RQ_REQB` 에서 계산이 앞 행과 같은 경로로 접는, 표기만 다른 행",
        "근거 · 결정 8(P4 표기만 다른 경로)",
        "행",
        _per_revision(_census_route_folds),
    ),
    CensusItem(
        "C9",
        "효율·편중률·모듈수·RUN_DAY 빈 칸 가운데 붙은 경로가 모두 뒤에서 빠질 칸",
        "참고 · 고침 결정 7(P6 — 이제 멈추지 않는 빈 칸의 규모)",
        "칸",
        _per_revision(_census_blank_capacity),
    ),
    CensusItem(
        "C10",
        "월 머지 리비전의 달력 공백 달(첫 달 ~ 끝 달 사이 어느 월 표에도 없는 달)",
        f"근거 · 결정 9(D6 빈 달{_OLD_REVISIONS})",
        "달",
        _on_simulation(_census_merge_gaps),
        scope="머지 리비전",
    ),
    CensusItem(
        "C11",
        "원천 `계획기초정보여부` 의 `Y`·`N` 밖 표기(앱 판정 — 빈 칸 포함, 빈칸 · 다른표기로 나눔)",
        "근거 · 사내 확인 요청(P8 표기)",
        "행",
        _on_simulation(_census_plan_flag),
        scope="원천 데이터셋",
    ),
    CensusItem(
        "C12",
        "앞뒤 공백·대소문자만 다른 설비명 묶음(설비 DB · 수는 최신 리비전)",
        "근거 · 결정 10(Q6·Q7 이름 대소문자)",
        "묶음",
        lambda session, _scope: _census_equipment_names(_opened(session.equipment, "설비 DB")),
        scope="설비 리비전",
    ),
)


# 리비전 표 객체 칸의 값 종류 — 메모리 줄이기 R1(2026-11-17 메모리 보드 decided 1 · 4)은
# 표를 읽은 직후 값이 모두 글자인 객체 칸만 같은 글자를 한 객체로 모은다. 숫자 · 참거짓이
# 섞인 칸까지 모으면 `1` · `1.0` · `True` 처럼 같다고 비교되는 값이 한 객체로 합쳐지고
# `DataFrame.equals` 는 그것을 못 잡는다. 사외 표본에는 섞인 칸이 없어(글자 · 빈 값뿐)
# 「글자 칸만」 조건이 실데이터에서도 맞는지는 여기서 센다. 8-10 의 `C<번호>` 줄(「지금대로」
# 결정의 꼴 — 0 이 정상)과 뜻이 달라 머리의 `0 아님` · `합` 에 넣지 않고 요약 키 `8-10T`
# 한 줄로 따로 낸다.
OBJECT_TEXT: Final = "글자만"
OBJECT_MIXED: Final = "섞임"
OBJECT_EMPTY: Final = "빈"


def object_column_kind(values: pd.Series) -> str:
    """객체 칸 하나의 값 종류 — 빈 값(None · NaN)을 빼고 모두 글자면 `글자만`, 빈 값뿐이면 `빈`,
    글자가 아닌 값(숫자 · 참거짓 · 바이트 등)이 하나라도 있으면 `섞임`(글자가 하나도 없어도). R1 이
    모으는 칸은 `글자만` 안에서만 나온다 — 첫 판정은 같고
    (`pd.api.types.infer_dtype(skipna=True)`), R1 은 그 위에 고유 값이 정확히 `str` 이 아니거나
    모두 다른 칸을 더 거른다(`_sql_helpers.share_repeated_text`)."""
    kind = pd.api.types.infer_dtype(values, skipna=True)
    if kind == "string":
        return OBJECT_TEXT
    if kind == "empty":
        return OBJECT_EMPTY
    return OBJECT_MIXED


class ObjectColumns(NamedTuple):
    """리비전 표 객체 칸을 값 종류로 센 수 — 칸은 리비전 · 표 · 칸마다 한 번 센다."""

    text: int
    mixed: int
    empty: int
    hit: int
    seen: int

    @property
    def total(self) -> int:
        return self.text + self.mixed + self.empty


def census_object_columns(
    connection: duckdb.DuckDBPyConnection, scope: CensusScope
) -> ObjectColumns:
    """본 리비전마다 리비전 표를 앱이 읽는 길(`load_frame`) 그대로 읽어 객체 칸을 값 종류로 센다.

    한 번에 한 리비전의 한 표만 메모리에 둔다. 행이 없는 표는 셀 값이 없어 세지 않는다. `hit` 은
    `섞임` 칸이 하나라도 있는 리비전 수다. 값 · 칸 이름은 내지 않는다. 0039 전 사본은 앱이 0039 를
    건 뒤 읽을 꼴(CUSTOM 칸 — 글자만)로 채워 센다.
    """
    counts: Counter[str] = Counter()
    hit = 0
    revisions = _picked_revisions(connection, scope)
    fill = _before_custom(connection)
    for revision_id in revisions:
        mixed_before = counts[OBJECT_MIXED]
        for logical, physical in REVISION_TABLES.items():
            frame = load_frame(
                connection,
                schema="rev_data",
                table_name=physical,
                owner_column="revision_id",
                owner_id=revision_id,
            )
            if fill:
                frame = custom_blank_filled({logical: frame})[logical]
            if not len(frame):
                continue
            for position in range(frame.shape[1]):
                column = frame.iloc[:, position]
                if column.dtype == object:
                    counts[object_column_kind(column)] += 1
        hit += counts[OBJECT_MIXED] > mixed_before
    return ObjectColumns(
        text=counts[OBJECT_TEXT],
        mixed=counts[OBJECT_MIXED],
        empty=counts[OBJECT_EMPTY],
        hit=hit,
        seen=len(revisions),
    )


def _object_columns_note(measured: ObjectColumns) -> str:
    """요약의 `8-10T` — `칸 = 글자만 + 섞임 + 빈` 식과 섞인 칸이 있는 리비전 / 본 리비전."""
    return _note(
        "8-10T",
        f"칸 {measured.total:,} = {OBJECT_TEXT} {measured.text:,} + {OBJECT_MIXED} "
        f"{measured.mixed:,} + {OBJECT_EMPTY} {measured.empty:,}",
        f"걸림 {measured.hit:,}/{measured.seen:,}",
    )


def _object_columns_line(measured: ObjectColumns) -> str:
    return (
        "- 객체 칸(메모리 줄이기 R1 의 「글자 칸만」 조건 — 요약 키 `8-10T`) — 본 리비전의 "
        "리비전 표를 앱이 읽는 길(`load_frame`) 그대로 읽어 객체(object) 칸을 리비전 · 표 · "
        f"칸마다 센다(행 없는 표는 뺌): {OBJECT_TEXT} {measured.text:,} · {OBJECT_MIXED}(빈 "
        f"값이 아닌 글자 아닌 값 — 숫자 · 참거짓 등이 든 칸) {measured.mixed:,} · "
        f"{OBJECT_EMPTY}(빈 값뿐) {measured.empty:,} · 섞인 칸이 있는 리비전 "
        f"{measured.hit:,} / {measured.seen:,}. 값 · 칸 이름은 찍지 않는다."
    )


def _census_scope(connection: duckdb.DuckDBPyConnection, all_revisions: bool) -> CensusScope:
    picked = _ALL_REVISIONS if all_revisions else _ACTIVE_REVISIONS
    count = _scalar(connection, f"WITH {picked} SELECT count(*) FROM picked")
    label = (
        "저장된 모든 리비전(`--census-all-revisions`)"
        if all_revisions
        else "시나리오마다 활성 리비전과 공식버전 대상(6-3 a `--active-only` 와 같은 묶음)"
    )
    return CensusScope(picked=picked, revisions=count, label=label)


_CENSUS_HEADERS: Final = ("키", "항목", "근거 — 결정(잰 부분)", "걸림 / 봄", "수")


# 요약에 싣는 센서스 줄 — 나머지 C 줄은 결정이 닫혀 걷었고 머리는 이 줄에 접었다(2026-12-12 보드
# 답). 본문 표는 열두 줄을 그대로 센다.
CENSUS_SUMMARY_KEY: Final = "C11"


def _census_notes(rows: Sequence[CensusRow]) -> list[str]:
    """요약의 8-10 — `8-10 C11 n = 빈칸 a + 다른표기 b` 한 줄(줄 안 식이 스스로 선다).

    그 줄이 멈췄으면 까닭, 거기까지 세지 못하고 멈췄으면 `중단 잰 k/12` 를 그 키 칸에 둔다.
    """
    key = f"8-10 {CENSUS_SUMMARY_KEY}"
    row = next((row for row in rows if row.key == CENSUS_SUMMARY_KEY), None)
    if row is None:
        return [_note(key, f"중단 잰 {len(rows)}/{len(CENSUS_ITEMS)}")]
    return [_note(key, row.figure if row.failure is None else str(row.failure))]


def iter_census(session: Session, *, all_revisions: bool = False) -> Iterator[list[str]]:
    """8-10 을 줄마다 내준다 — 한 줄이 끝나는 대로 찍혀 중간에 멈춰도 앞 줄은 남는다.

    「지금대로」 로 정한 결정(`docs/TODO.md` 사내 리뷰 `202610120655` 후속 결정 대기)마다 그 꼴이
    저장 리비전에 몇 개 있는지 **개수만** 센다. 수는 결정의 근거일 뿐이다 — 0 이어도 결정을 닫는
    것은 사외가 사용자에게 「지금대로」 로 닫을지 물은 뒤다. BigDataQuery 조회가 있어야 하는 것(PSM
    코드의 주차 꼴 등)은 넣지 않는다. 요약 줄은 멈춰도(`Ctrl+C`·시간 제한) 잰 데까지 쌓는다.
    """
    started = time.perf_counter()
    lines = _heading("8-10", "센서스 — 「지금대로」 결정의 실데이터 유병률", "census")
    connection = session.simulation
    if connection is None:
        session.notes.append(_note("8-10", f"시뮬레이션 DB {session.simulation_failure}"))
        yield [*lines, f"- 시뮬레이션 DB — {session.simulation_failure}", ""]
        return
    try:
        scope = _census_scope(connection, all_revisions)
    except duckdb.Error as exc:
        session.notes.append(_note("8-10", f"리비전 목록 {_failure(exc)}"))
        yield [*lines, f"- 리비전 목록을 읽지 못함 — {_failure(exc)}", ""]
        return
    rows: list[CensusRow] = []
    objects_note: str | None = None
    try:
        yield [
            *lines,
            f"- 본 리비전 {scope.revisions:,} — {scope.label}",
            "- 개수만 센다(값·이름은 찍지 않는다). `키` 는 전송용 요약이 이 줄을 가리키는 "
            "이름, `근거` 는 `docs/TODO.md` 「사내 리뷰 `202610120655` 후속 — 사용자 결정 "
            "대기」 의 번호 · 그 리뷰의 결함 ID 와 그 결정 가운데 이 줄이 재는 부분이다"
            "(「참고 · 고침」 은 이미 고친 것의 남은 꼴).",
            "",
            *_table(_CENSUS_HEADERS, []),
        ]
        for item in CENSUS_ITEMS:
            row = item.measure(session, scope)
            rows.append(row)
            yield ["| " + " | ".join(row.cells()) + " |"]
        try:
            measured = census_object_columns(connection, scope)
        except Exception as exc:  # 이 줄이 멈춰도 센서스 표와 요약은 남긴다. 문구는 찍지 않는다
            objects_note = _note("8-10T", _failure(exc))
            objects_line = f"- 객체 칸(요약 키 `8-10T`) — {_failure(exc)}"
        else:
            objects_note = _object_columns_note(measured)
            objects_line = _object_columns_line(measured)
        yield [
            "",
            objects_line,
            "- 읽는 법 — `걸림 / 봄` 은 그 꼴이 하나라도 있는 리비전(또는 데이터셋 · 설비 "
            "리비전) 수 / 본 수, `수` 는 그 꼴의 칸 · 키 · 행 · 달 · 묶음 수다(설비명 묶음만 최신 "
            "리비전의 수). 수는 결정의 근거일 뿐이다 — **0 이어도 결정을 닫지 않는다.** "
            "정본 개발 에이전트가 사용자에게 「지금대로」 로 닫을지 묻는다. 결정 6 · 9 는 옛 "
            "리비전이 대상이라 "
            "`--census-all-revisions` 로 센 0 만 근거가 된다. 에이전트는 판정하지 않고 수만 "
            "옮긴다.",
            f"- 걸린 시간 {time.perf_counter() - started:.1f}초",
            "",
        ]
    finally:
        session.notes.extend(_census_notes(rows))
        if objects_note is not None:
            session.notes.append(objects_note)


# ---------------------------------------------------------------------------------- 8-11 grid

# 기준 정보 편집 그리드의 큰 표 안전 상한 — `components/reference_grid.CAP_CELLS`·`CAP_BYTES`·
# `CAP_ROWS` 와 같은 값이다. 화면 모듈(streamlit)이라 부르지 않고 시험이 맞대 본다.
GRID_CAP_CELLS: Final = 300_000
GRID_CAP_BYTES: Final = 400_000
GRID_CAP_ROWS: Final = 1_000


@dataclass(frozen=True)
class GridTableSpec:
    """편집 표 하나의 양식 규격 — 화면(`app_pages/reference_data.py`)과 같은 분류 칸 · 값 칸.

    `value_column` 이 None 이면 UPEH(Main 은 UPEH, MI 는 ST 를 한 칸에), `equipment` 가 있으면
    설비대수 셋(원천 `구분` · 값 칸 — `equipment_count_to_edit_table`)이다. `fmt` 는
    `reference_grid.GRID_FORMATS` 와 같은 값 형식(본문에 실리는 몇 바이트 몫)이다.
    """

    table: str
    dimensions: tuple[str, ...]
    value_column: str | None
    fmt: ValueFormat
    equipment: tuple[str, str] | None = None


_RATIO_DIMENSIONS: Final = (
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
_PERCENT_TOP: Final = ValueFormat("percent", 2, max_value=1.0)
_COUNT: Final = ValueFormat("fixed", 2, blank_zero=True)
# 차례는 편집 표 아홉의 종류 단추 차례(`reference_grid_keys.EDIT_TABLES`)다.
GRID_TABLES: Final[tuple[GridTableSpec, ...]] = (
    GridTableSpec("RQ_UPEH", tuple(PERFORMANCE_EDITOR_DIMENSIONS), None, ValueFormat("sig", 6)),
    GridTableSpec(
        "RQ_EQP_OWN", tuple(EQUIPMENT_DIMENSIONS), "설비보유", _COUNT, ("보유", "설비보유")
    ),
    GridTableSpec(
        "RQ_EQP_LENT", tuple(EQUIPMENT_DIMENSIONS), "설비대여평가", _COUNT, ("대여", "설비대여평가")
    ),
    GridTableSpec(
        "RQ_EQP_AVBL", tuple(EQUIPMENT_DIMENSIONS), "가용대수", _COUNT, ("가용", "가용대수")
    ),
    GridTableSpec("RQ_RUN_RATE", ("공정", "양산구분"), "CAPA_RUN_RATE", _PERCENT_TOP),
    GridTableSpec("RQ_VITAL", ("공정", "양산구분"), "편중률", ValueFormat("percent", 2)),
    GridTableSpec("RQ_RUN_DAY", ("공정",), "RUN_DAY", ValueFormat("fixed", 0, integer=True)),
    GridTableSpec("RQ_LOT_RATIO", _RATIO_DIMENSIONS, "Lot 측정률", _PERCENT_TOP),
    GridTableSpec("RQ_WF_RATIO", _RATIO_DIMENSIONS, "WF측정률", _PERCENT_TOP),
)
# 측정률 두 표는 통째로 비어도 화면이 선다(행이 없으면 1.0 으로 가정 — `_ratio_month_table`).
_EMPTY_OK_TABLES: Final = frozenset({"RQ_LOT_RATIO", "RQ_WF_RATIO"})


@dataclass(frozen=True)
class GridSize:
    """양식 하나의 크기 — 본문 바이트는 칸이 상한 안일 때만 잰다(앱과 같다 — 넘으면 None)."""

    rows: int
    months: int
    body_bytes: int | None

    @property
    def cells(self) -> int:
        return self.rows * self.months

    @property
    def over_cells(self) -> bool:
        return self.cells > GRID_CAP_CELLS

    @property
    def over_bytes(self) -> bool:
        return self.body_bytes is not None and self.body_bytes > GRID_CAP_BYTES


@dataclass
class GridTally:
    """표 하나를 리비전마다 잰 것의 모음 — 최대와 상한에 걸린 리비전 수, 실패 종류."""

    spec: GridTableSpec
    sizes: list[GridSize] = field(default_factory=list)
    failures: Counter[str] = field(default_factory=Counter)

    @property
    def label(self) -> str:
        return f"{DATASETS[self.spec.table]} (`{self.spec.table}`)"

    def most(self, pick: Callable[[GridSize], int | None]) -> int | None:
        values = [value for value in map(pick, self.sizes) if value is not None]
        return max(values) if values else None

    def row(self) -> list[str]:
        cells = self.most(lambda size: size.cells)
        body = self.most(lambda size: size.body_bytes)
        failed = ", ".join(f"{count} {kind}" for kind, count in sorted(self.failures.items()))
        return [
            self.label,
            _count(len(self.sizes)),
            _count(self.most(lambda size: size.rows)),
            _count(self.most(lambda size: size.months)),
            _count(cells),
            _grid_ratio(cells, GRID_CAP_CELLS),
            _grid_kb(body),
            _grid_ratio(body, GRID_CAP_BYTES),
            _count(sum(size.over_cells for size in self.sizes)),
            _count(sum(size.over_bytes for size in self.sizes)),
            failed or "0",
        ]


def _grid_ratio(value: int | None, cap: int) -> str:
    return "-" if value is None else f"{value / cap:.1%}"


def _grid_kb(value: int | None) -> str:
    return "-" if value is None else f"{value / 1000:,.1f}"


def grid_template(spec: GridTableSpec, frame: pd.DataFrame) -> pd.DataFrame:
    """편집 표 양식(분류 칸 + 월 칸) — 화면과 같은 함수로 펴되 줄 차례(표시순서)는 입히지 않는다.

    본문 바이트는 줄 차례와 상관없다 — 분류 칸은 줄마다 고정 폭 코드, 값은 줄마다 RLE 다
    (`edit_grid_payload.encode_table`).
    """
    if spec.equipment is not None:
        category, count_column = spec.equipment
        return equipment_count_to_edit_table(frame, category, count_column)
    return build_reference_edit_table(
        frame,
        table_name=spec.table,
        dimensions=list(spec.dimensions),
        value_column=spec.value_column,
        display_order=None,
        page="",
        tab="",
    )


def grid_size(spec: GridTableSpec, template: pd.DataFrame) -> GridSize:
    """양식의 줄 · 달 수와 껍데기 본문 JSON 바이트(`build_base` — 앱이 상한에 견주는 그 수).

    공정 표시명 사전(`labels`)과 UPEH 월 머리 도움말은 빼고 잰다 — 앱 본문은 그만큼(공정 수 ×
    이름 길이, 도움말 한 줄) 더 크다. 칸이 상한을 넘으면 앱처럼 본문을 짓지 않는다.
    """
    months = tuple(str(column) for column in template.columns if column not in spec.dimensions)
    size = GridSize(rows=len(template), months=len(months), body_bytes=None)
    if size.over_cells:
        return size
    grid = GridSpec(spec.table, DATASETS[spec.table], spec.dimensions, months, spec.fmt)
    return replace(size, body_bytes=build_base(template, grid, None).size)


def _grid_slice(spec: GridTableSpec, frame: pd.DataFrame, start: int, end: int) -> pd.DataFrame:
    """화면의 편집 기간 조각 — 측정률 두 표는 통째로 비면 빈 표 그대로(`_ratio_month_table`)."""
    if spec.table in _EMPTY_OK_TABLES and frame.empty and "생산계획년월" in frame.columns:
        return frame.head(0).copy()
    return filter_month_range(frame, start, end, spec.table)


def _measure_grid_revision(
    connection: duckdb.DuckDBPyConnection, revision_id: str, tallies: Sequence[GridTally]
) -> str | None:
    """리비전 하나의 아홉 표를 잰다. 기간을 정하지 못하면(UPEH 가 비거나 달 꼴이 틀림) 그 종류.

    0039 전 사본이면 CUSTOM 키 표(UPEH · 측정률 둘)에 칸을 채운다 — 편집 표 차원이 CUSTOM 을 싣는다.
    """
    frames = _custom_filled(
        connection,
        {
            tally.spec.table: load_frame(
                connection,
                schema="rev_data",
                table_name=REVISION_TABLES[tally.spec.table],
                owner_column="revision_id",
                owner_id=revision_id,
            )
            for tally in tallies
        },
    )
    try:
        start, end = available_month_range(frames["RQ_UPEH"], "RQ_UPEH")
    except Exception as exc:  # 화면도 이 리비전에서는 편집 표를 세우지 않는다 — 종류만 적는다
        return failure_kind(exc)
    for tally in tallies:
        try:
            template = grid_template(
                tally.spec, _grid_slice(tally.spec, frames[tally.spec.table], start, end)
            )
            tally.sizes.append(grid_size(tally.spec, template))
        except Exception as exc:  # 한 표가 멈춰도 다음 표는 잰다. 문구는 찍지 않는다
            tally.failures[failure_kind(exc)] += 1
    return None


_GRID_HEADERS: Final = (
    "표",
    "잰 리비전",
    "줄 최대",
    "달 최대",
    "칸 최대",
    f"칸 / {GRID_CAP_CELLS:,}",
    "본문 최대(KB)",
    f"본문 / {GRID_CAP_BYTES // 1000:,} KB",
    "칸 넘음",
    "본문 넘음",
    "실패",
)


def _grid_note(revisions: int, tallies: Sequence[GridTally], skipped: Counter[str]) -> str:
    """요약 8-11 — `활성 N · 걸림 = 칸 + 본문 · 칸 최대 · 본문 최대`(+ 실패 · 건너뜀).

    `걸림` 은 상한에 걸린 (리비전 · 표) 수다 — 칸이 넘는 것과, 칸은 안인데 본문이 넘는 것은
    겹치지 않는다(앱과 같이 본문은 칸이 상한 안인 표만 잰다).
    """
    sized = [(tally.spec.table, size) for tally in tallies for size in tally.sizes]
    over_cells = sum(size.over_cells for _, size in sized)
    over_bytes = sum(size.over_bytes for _, size in sized)
    parts = [
        f"활성 {revisions:,}",
        f"걸림 {over_cells + over_bytes:,} = 칸 {over_cells:,} + 본문 {over_bytes:,}",
    ]
    widest = max(sized, key=lambda item: item[1].cells, default=None)
    parts.append(
        "칸 -"
        if widest is None
        else f"칸 {widest[1].cells:,} {widest[0].removeprefix('RQ_')} "
        f"{_grid_ratio(widest[1].cells, GRID_CAP_CELLS)}"
    )
    weighed = [(table, size) for table, size in sized if size.body_bytes is not None]
    heaviest = max(weighed, key=lambda item: item[1].body_bytes or 0, default=None)
    parts.append(
        "본문 -"
        if heaviest is None
        else f"본문 {_grid_kb(heaviest[1].body_bytes)}KB {heaviest[0].removeprefix('RQ_')} "
        f"{_grid_ratio(heaviest[1].body_bytes, GRID_CAP_BYTES)}"
    )
    failed = sum(sum(tally.failures.values()) for tally in tallies)
    if failed:
        parts.append(f"실패 {failed:,}")
    if skipped:
        parts.append(f"건너뜀 {sum(skipped.values()):,}")
    return _note("8-11", *parts)


def check_grid_sizes(session: Session) -> list[str]:
    """기준 정보 편집 표 아홉의 실데이터 크기를 큰 표 상한(칸 300,000 · 본문 400 KB)에 견준다.

    2026-11-03 사용자 결정(편집 그리드 후속 「권장대로」 — 런북 8장에 센서스 줄). 리비전은 8-10
    기본과 같은 묶음(시나리오마다 활성 리비전과 공식버전 대상)이고, 기간은 리비전마다 UPEH
    기준정보의 첫 달 ~ 끝 달이다(앱은 조회기간 ∩ 이 범위만 싣는다 — 조회기간을 가장 넓게 고른
    때의 크기다).
    값 · 이름 · 리비전 번호는 찍지 않고 표마다 줄 · 달 · 칸 수의 최대, 본문 바이트의 최대, 상한에
    걸린 리비전 수만 찍는다. 수는 판정이 아니다 — 상한에 걸리면 앱은 표 조건 필터로 고른 줄이나 앞
    `GRID_CAP_ROWS` 줄만 싣고 알린다(적용은 표 전체).
    """
    started = time.perf_counter()
    lines = _heading("8-11", "기준 정보 편집 표 크기 — 큰 표 상한 대비", "grid")
    connection = session.simulation
    if connection is None:
        session.notes.append(_note("8-11", f"시뮬레이션 DB {session.simulation_failure}"))
        return [*lines, f"- 시뮬레이션 DB — {session.simulation_failure}", ""]
    try:
        scope = _census_scope(connection, all_revisions=False)
        revisions = _picked_revisions(connection, scope)
    except duckdb.Error as exc:
        session.notes.append(_note("8-11", f"리비전 목록 {_failure(exc)}"))
        return [*lines, f"- 리비전 목록을 읽지 못함 — {_failure(exc)}", ""]
    tallies = [GridTally(spec) for spec in GRID_TABLES]
    skipped: Counter[str] = Counter()
    try:
        for revision_id in revisions:
            kind = _measure_grid_revision(connection, revision_id, tallies)
            if kind is not None:
                skipped[kind] += 1
    finally:
        session.notes.append(_grid_note(len(revisions), tallies, skipped))
    lines.extend(
        [
            f"- 본 리비전 {len(revisions):,} — {scope.label}",
            "- 기간 — 리비전마다 `RQ_UPEH` 의 첫 달 ~ 끝 달(조회기간을 가장 넓게 고른 때 — 앱은 "
            "조회기간 ∩ 이 범위만 싣는다)",
        ]
    )
    if skipped:
        kinds = ", ".join(f"{count} {kind}" for kind, count in sorted(skipped.items()))
        lines.append(f"- 기간을 정하지 못해 건너뛴 리비전 {sum(skipped.values()):,} — {kinds}")
    lines.extend(
        [
            "",
            *_table(_GRID_HEADERS, (tally.row() for tally in tallies)),
            "",
            f"- 읽는 법 — 상한은 칸 {GRID_CAP_CELLS:,} · 껍데기 본문 "
            f"{GRID_CAP_BYTES // 1000:,} KB 다. 넘는 표는 앱이 사이드바 「공정」 · 「표 조건」 "
            f"으로 고른 줄이나 앞 {GRID_CAP_ROWS:,}줄만 싣고 알린다(「변경사항 적용」 은 표 전체). "
            "`칸 넘음` · `본문 넘음` 은 그 상한에 걸린 리비전 수이고 본문은 칸이 상한 안인 표만 "
            "잰다(앱과 같다). 본문은 공정 표시명 사전 · UPEH 월 머리 도움말을 빼고 잰 바이트라 "
            "앱보다 그만큼 작다. 에이전트는 판정하지 않고 수만 옮긴다.",
            f"- 걸린 시간 {time.perf_counter() - started:.1f}초",
            "",
        ]
    )
    return lines


# ---------------------------------------------------------------------------------- 8-12 blank

# 대당 Capa 가 남는 경로의 `빈 값` 으로 멈추는 표 — 값 칸과 연결 키는 계산(`unit_capacity`)과 같다.
# 측정률 둘은 빈 값을 1.0 으로 이어 가 멈추지 않는다.
BLANK_STOP_TABLES: Final[dict[str, tuple[str, tuple[str, ...]]]] = {
    "RQ_RUN_RATE": ("CAPA_RUN_RATE", tuple(RUN_RATE_KEYS)),
    "RQ_VITAL": ("편중률", tuple(VITAL_KEYS)),
    "RQ_MODULE": ("모듈수", tuple(MODULE_KEYS)),
    "RQ_RUN_DAY": ("RUN_DAY", tuple(RUN_DAY_KEYS)),
}
# 자세히 재는 리비전 수 — 요약이 손으로 옮기는 줄이라 묶는다. 리비전 하나에 다섯 줄이다.
BLANK_STOP_LIMIT: Final = 3
# 남은 경로 · 부하를 세려고 계산을 끝까지 돌릴 때 메모리의 사본 칸에만 넣는 자리값. 대당 Capa 의
# 크기는 보지 않고 찍지도 않는다 — 어느 경로가 남고 어느 경로에 부하가 닿는지는 이 값과 상관없다.
_BLANK_PLACEHOLDER: Final = 1.0
_MONTH_KEY: Final = "생산계획년월"
_CLASS_KEY: Final = "양산구분"
_PROCESS_KEY: Final = "공정"
_BLANK_FLAG: Final = "_빈칸"
_MARK: Final = "_표"


@dataclass(frozen=True)
class BlankStopPlace:
    """남는 경로에 빈 칸이 붙은 리비전의 자리 — 이름 대신 6-3 a 와 같은 차례 번호."""

    scenario_no: int
    revision_no: int
    revision_id: str
    dataset_id: str | None

    @property
    def label(self) -> str:
        return f"S{self.scenario_no} r{self.revision_no}"


@dataclass(frozen=True)
class BlankSpread:
    """한 칸(달 · 공정)의 값 가운데 빈 키가 있는 것 / 쓰는 값 전부 · 모든 키가 빈 것."""

    hit: int
    total: int
    full: int

    def cell(self, name: str) -> str:
        return f"{name} {self.hit:,}/{self.total:,} 온 {self.full:,}"


@dataclass(frozen=True)
class SourceSiblings:
    """빈 키마다 원천에서 같은 키의 형제 행이 무엇을 들었나 — 넷으로 갈라 합이 빈 키 수다.

    `only_blank` 모두 빈 값 · `zero_blank` 0 과 빈 값뿐(지금 등록은 0 을 고른다 — 그 전에 저장한
    리비전은 원천 행 차례대로 빈 값일 수 있다) · `valued` 실값이나 0 만 있음(저장 표가 원천과
    다르다) · `absent` 같은 키의 원천 행 없음. `raw_blank`/`raw_rows` 는 공정이 있는 원천 행의 그 칸
    빈 행 수와 행 수다.
    """

    only_blank: int = 0
    zero_blank: int = 0
    valued: int = 0
    absent: int = 0
    raw_blank: int = 0
    raw_rows: int = 0

    @property
    def keys(self) -> int:
        return self.only_blank + self.zero_blank + self.valued + self.absent


@dataclass(frozen=True)
class BlankStop:
    """멈춘 리비전 하나를 잰 수. `note` 가 있으면 자세히 재지 못한 까닭이고 다른 칸은 비어 있다."""

    place: BlankStopPlace
    note: str | None = None
    table: str = ""
    blank_cells: int = 0
    live_keys: int = 0
    dropped_keys: int = 0
    unmeasured_keys: int = 0
    unused_keys: int = 0
    used_keys: int = 0
    blank_routes: int = 0
    routes: int = 0
    months: BlankSpread | None = None
    processes: BlankSpread | None = None
    classes: tuple[tuple[str, int, int], ...] = ()
    areas: tuple[tuple[str, int, int], ...] = ()
    bases: tuple[tuple[str, int, int], ...] = ()
    month_shape: str = ""
    other_class: int | None = None
    other_month: int | None = None
    later: tuple[ReferenceJoinProblem, ...] = ()
    source: SourceSiblings | str = "-"
    loaded: int | None = None
    unloaded: int | None = None
    load_failure: str | None = None

    @property
    def leading_months(self) -> int:
        """앞에서부터 빈 키가 하나도 없는 달의 수 — 빈 칸이 뒤쪽 달에서 시작하는지 본다."""
        return len(self.month_shape) - len(self.month_shape.lstrip("."))


def _blank_stop_places(
    connection: duckdb.DuckDBPyConnection, scope: CensusScope
) -> list[BlankStopPlace]:
    """남는 경로에 빈 칸이 붙은 리비전. 번호는 6-3 a(`inspect_revision_calculations`)와 같다."""
    found = _blank_capacity_cells(connection, scope, "NOT unchecked")
    if not found:
        return []
    return [
        BlankStopPlace(
            scenario_no=revision.scenario_no,
            revision_no=revision.revision_no,
            revision_id=revision.revision_id,
            dataset_id=revision.dataset_id,
        )
        for revision in _numbered_revisions(connection)
        if revision.revision_id in found
    ]


def _normal_keys(frame: pd.DataFrame, keys: Sequence[str]) -> pd.DataFrame:
    """계산이 붙이는 꼴의 키 — 달은 정수, 글자는 앞뒤 공백을 뗀다."""
    normal = pd.DataFrame(index=frame.index)
    for key in keys:
        normal[key] = (
            pd.to_numeric(frame[key], errors="coerce").astype("Int64")
            if key == _MONTH_KEY
            else frame[key].astype("string").str.strip()
        )
    return normal


def _in_keys(frame: pd.DataFrame, known: pd.DataFrame, keys: Sequence[str]) -> pd.Series:
    """`frame` 의 행마다 — 그 키(`keys`)가 `known` 에 있는가."""
    columns = list(keys)
    marked = known[columns].drop_duplicates().assign(**{_MARK: True})
    merged = frame[columns].merge(marked, how="left", on=columns)
    return pd.Series(merged[_MARK].notna().to_numpy(), index=frame.index)


def _blank_values(values: pd.Series) -> pd.Series:
    """계산(`unit_capacity._join_reference`)이 빈 값으로 보는 칸 — 결측과 빈 글자."""
    blank = values.isna()
    if not pd.api.types.is_numeric_dtype(values):
        blank |= values.astype("string").str.strip().eq("").fillna(False)
    return blank


def _capacity_with_blanks_held(
    tables: dict[str, pd.DataFrame],
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, tuple[ReferenceJoinProblem, ...]]:
    """빈 칸에 자리값을 넣은 **사본**으로 대당 Capa 를 끝까지 돌린다 — 남는 경로 전부를 얻으려는 것.

    첫 표의 빈 칸만 메우면 다음 표에서 또 멈출 수 있어 표마다 차례로 메우고, 걸린 꼴을 차례대로
    돌려준다(첫 것이 리비전이 실제로 멈춘 꼴이다). 메우는 표의 빈 값이 아닌 꼴로 멈추면 그 예외를
    그대로 올린다 — 경로의 바탕 표(`RQ_UPEH`) 자체의 멈춤도 그렇다(효율보다 먼저 본다). 받는 쪽
    (`measure_blank_stop`)이 그 꼴과 수를 한 마디로 적는다.
    """
    held = dict(tables)
    problems: list[ReferenceJoinProblem] = []
    for _ in range(len(BLANK_STOP_TABLES) + 1):
        try:
            return held, _unit_capacity(held), tuple(problems)
        except ReferenceJoinError as exc:
            problem = exc.problem
            if problem.shape != JOIN_BLANK_VALUE or problem.table not in BLANK_STOP_TABLES:
                raise
            value, _keys = BLANK_STOP_TABLES[problem.table]
            frame = held[problem.table]
            held[problem.table] = frame.assign(
                **{value: frame[value].mask(_blank_values(frame[value]), _BLANK_PLACEHOLDER)}
            )
            problems.append(problem)
    raise RuntimeError("빈 칸을 메워도 계산이 멈춘다")


def _blank_spread(used: pd.DataFrame, column: str) -> BlankSpread | None:
    if column not in used.columns:
        return None
    grouped = used.groupby(column, dropna=False)[_BLANK_FLAG]
    return BlankSpread(
        hit=int(grouped.any().sum()), total=int(grouped.ngroups), full=int(grouped.all().sum())
    )


def _month_shape(used: pd.DataFrame) -> str:
    """쓰는 달마다 한 글자 — `X` 모든 키가 빔 · `x` 일부 빔 · `.` 빈 키 없음."""
    if _MONTH_KEY not in used.columns:
        return ""
    months = used.groupby(_MONTH_KEY)[_BLANK_FLAG].agg(["any", "all"]).sort_index()
    return "".join(
        "X" if every else "x" if some else "."
        for some, every in zip(months["any"], months["all"], strict=True)
    )


def _named_counts(
    frame: pd.DataFrame, column: str, known: Sequence[str]
) -> tuple[tuple[str, int, int], ...]:
    """그 칸의 값마다 (이름, 빈 칸에 걸린 행, 행). 이름은 계약 어휘만 찍고 그 밖은 묶는다."""
    if column not in frame.columns:
        return ()
    counts: list[tuple[str, int, int]] = []
    names = frame[column].astype("string").fillna("")
    for name in known:
        mask = names.eq(name)
        if bool(mask.any()):
            counts.append((name, int(frame.loc[mask, _BLANK_FLAG].sum()), int(mask.sum())))
    other = ~names.isin(list(known))
    if bool(other.any()):
        counts.append(("그 밖", int(frame.loc[other, _BLANK_FLAG].sum()), int(other.sum())))
    return tuple(counts)


def _neighbor_counts(
    cells: pd.DataFrame, valued: pd.Series, blank_live: pd.DataFrame, keys: Sequence[str]
) -> tuple[int | None, int | None]:
    """빈 키 가운데 같은 달 · 공정의 다른 양산구분, 같은 공정 · 양산구분의 다른 달에 0 보다 큰 값이
    있는 키 수. 그 표의 키에 그 칸이 없으면 None."""

    def count(dropped: str) -> int | None:
        rest = [key for key in keys if key != dropped]
        if dropped not in keys or not rest:
            return None
        return int(_in_keys(blank_live, cells.loc[valued], rest).sum())

    return count(_CLASS_KEY), count(_MONTH_KEY)


def _source_siblings(
    raw: pd.DataFrame, value: str, keys: Sequence[str], blank_live: pd.DataFrame
) -> SourceSiblings:
    """빈 키의 원천 형제 행을 등록과 같은 정규화(`derive_q_core_data`)로 모아 넷으로 가른다."""
    core = derive_q_core_data(raw, load_core_data_contract()).frame
    core = core.loc[core[_PROCESS_KEY].astype("string").str.strip().fillna("").ne("")]
    numbers = pd.to_numeric(core[value], errors="coerce").astype("Float64")
    columns = list(keys)
    siblings = (
        _normal_keys(core, columns)
        .assign(
            _빈=numbers.isna(),
            _영=numbers.eq(0).fillna(False).astype(bool),
            _값=numbers.ne(0).fillna(False).astype(bool),
        )
        .groupby(columns, as_index=False, dropna=False)[["_빈", "_영", "_값"]]
        .any()
        .assign(_형제=True)
    )
    merged = blank_live[columns].merge(siblings, how="left", on=columns)
    present = merged["_형제"].notna()
    blank = merged["_빈"].where(present, False).astype(bool)
    zero = merged["_영"].where(present, False).astype(bool)
    real = merged["_값"].where(present, False).astype(bool)
    return SourceSiblings(
        only_blank=int((blank & ~zero & ~real).sum()),
        zero_blank=int((blank & zero & ~real).sum()),
        valued=int((real | (zero & ~blank)).sum()),
        absent=int((~present).sum()),
        raw_blank=int(numbers.isna().sum()),
        raw_rows=len(core),
    )


def _attached_keys(upeh: pd.DataFrame, keys: Sequence[str]) -> pd.DataFrame:
    """제외를 정하기 전에 그 표의 키가 붙는 자리 — 계산 대상 소요기준의 `RQ_UPEH` 행."""
    basis = upeh["소요기준"].astype("string").str.strip().str.upper()
    return _normal_keys(upeh.loc[~basis.isin(UNIMPLEMENTED_BASES)], keys)


def measure_blank_stop(
    place: BlankStopPlace,
    tables: dict[str, pd.DataFrame],
    raw: pd.DataFrame | None,
    route_exceptions: RouteLoadDeclaration,
) -> BlankStop:
    """리비전 하나 — 멈춘 표의 빈 칸을 남은 경로 · 빠질 경로 · 측정률 0 경로 · 안 붙음으로 가르고
    분포를 센다.

    측정률 값 0 경로(`zero_measured_capacity`)는 결과에 남지만 남는 경로가 아니다 — 계산이 그 경로의
    빈 칸으로 멈추지 않는다(앱과 같음 — 소요 0). 그래서 경로 · 부하는 그 경로를 빼고 센다 — `남음` ·
    그 경로가 6-3 a 의 `빈 값 키` · `경로` 와 같다.
    """
    try:
        held, capacity, problems = _capacity_with_blanks_held(tables)
    except ReferenceJoinError as exc:
        return BlankStop(
            place, note=f"{exc.problem.table.removeprefix('RQ_')} {exc.problem.summary()}"
        )
    if not problems:
        return BlankStop(place, note="됨")
    problem = problems[0]
    value, keys = BLANK_STOP_TABLES[problem.table]
    reference = tables[problem.table]
    cells = _normal_keys(reference, keys)
    cells[_BLANK_FLAG] = _blank_values(reference[value])
    numbers = pd.to_numeric(reference[value], errors="coerce")
    zero = zero_measured_capacity(capacity)
    checked = capacity.loc[~zero]
    routes = _normal_keys(checked, keys)
    live = _in_keys(cells, routes, keys)
    unmeasured = _in_keys(cells, _normal_keys(capacity.loc[zero], keys), keys) & ~live
    attached = _in_keys(cells, _attached_keys(tables["RQ_UPEH"], keys), keys)
    blank = cells[_BLANK_FLAG]
    used = cells.loc[live]
    blank_live = cells.loc[blank & live, list(keys)]
    route_flags = checked[["Area_Name", "소요기준"]].assign(
        **{_BLANK_FLAG: _in_keys(routes, blank_live, keys)}
    )
    source: SourceSiblings | str = "-"
    if raw is not None and not raw.empty:
        try:
            source = _source_siblings(raw, value, keys, blank_live)
        except Exception as exc:  # 원천이 계약을 어겨도 앞의 수는 남긴다. 문구는 찍지 않는다
            source = _failure(exc)
    other_class, other_month = _neighbor_counts(cells, numbers.gt(0), blank_live, keys)
    loaded: int | None = None
    load_failure: str | None = None
    try:
        required = _required_from(held, capacity, route_exceptions)
    except Exception as exc:  # 소요대수가 멈춰도 앞의 수는 남긴다. 문구는 찍지 않는다
        load_failure = _failure(exc)
    else:
        carried = required.loc[~zero_measured_capacity(required)]
        carried = _normal_keys(carried, keys).assign(
            _부하=pd.to_numeric(carried["부하량"], errors="coerce").fillna(0.0)
        )
        totals = carried.groupby(list(keys), as_index=False, dropna=False)["_부하"].sum()
        loaded = int(_in_keys(blank_live, totals.loc[totals["_부하"].gt(0)], keys).sum())
    return BlankStop(
        place,
        table=problem.table,
        blank_cells=int(blank.sum()),
        live_keys=len(blank_live),
        dropped_keys=int((blank & attached & ~live & ~unmeasured).sum()),
        unmeasured_keys=int((blank & unmeasured).sum()),
        unused_keys=int((blank & ~attached).sum()),
        used_keys=len(used),
        blank_routes=int(route_flags[_BLANK_FLAG].sum()),
        routes=len(routes),
        months=_blank_spread(used, _MONTH_KEY),
        processes=_blank_spread(used, _PROCESS_KEY),
        classes=_named_counts(
            used, _CLASS_KEY, list(dict.fromkeys(CS_PRODUCTION_CLASSES.values()))
        ),
        areas=_named_counts(route_flags, "Area_Name", AREA_NAMES),
        bases=_named_counts(route_flags, "소요기준", DEMAND_BASES),
        month_shape=_month_shape(used),
        other_class=other_class,
        other_month=other_month,
        later=problems[1:],
        source=source,
        loaded=loaded,
        unloaded=None if loaded is None else len(blank_live) - loaded,
        load_failure=load_failure,
    )


def _load_blank_stop(
    connection: duckdb.DuckDBPyConnection,
    place: BlankStopPlace,
    route_exceptions: RouteLoadDeclaration,
) -> BlankStop:
    """리비전 표와 원천 행을 읽어 잰다. 멈추지 않는 것은 까닭 한 마디로 남긴다."""
    if place.dataset_id is None:
        return BlankStop(place, note="데이터셋 없음")
    try:
        tables = _revision_tables(connection, place.revision_id, place.dataset_id)
        raw = _raw_core_data(connection, place.dataset_id)
        return measure_blank_stop(place, tables, raw, route_exceptions)
    except Exception as exc:  # 한 리비전이 멈춰도 다음 리비전은 잰다. 문구는 찍지 않는다
        return BlankStop(place, note=_failure(exc))


def _source_cell(source: SourceSiblings | str) -> str:
    if isinstance(source, str):
        return source
    return (
        f"{source.keys:,} = 빈만 {source.only_blank:,} + 영빈 {source.zero_blank:,} + "
        f"값 {source.valued:,} + 없음 {source.absent:,}"
    )


def _raw_cell(source: SourceSiblings | str) -> str:
    return "-" if isinstance(source, str) else f"{source.raw_blank:,}/{source.raw_rows:,}"


def _load_cell(stop: BlankStop) -> str:
    if stop.load_failure is not None:
        return stop.load_failure
    return f"{stop.live_keys:,} = 있음 {_count(stop.loaded)} + 없음 {_count(stop.unloaded)}"


def _cells_cell(stop: BlankStop) -> str:
    return (
        f"{stop.blank_cells:,} = 남음 {stop.live_keys:,} + 빠짐 {stop.dropped_keys:,} + "
        f"측정0 {stop.unmeasured_keys:,} + 안붙음 {stop.unused_keys:,}"
    )


def _spread_text(spread: BlankSpread | None, name: str) -> str:
    return f"{name} -" if spread is None else spread.cell(name)


def _named_text(counts: Sequence[tuple[str, int, int]]) -> list[str]:
    return [f"{name} {hit:,}/{total:,}" for name, hit, total in counts]


def _blank_stop_notes(stop: BlankStop) -> list[str]:
    """요약 — 리비전 하나에 다섯 줄. `8-12K` 칸 · `8-12D` 키 분포 · `8-12R` 경로 분포 · `8-12S` 원천
    · `8-12L` 부하."""
    label = stop.place.label
    if stop.note is not None:
        return [_note("8-12K", label, stop.note)]
    table = stop.table.removeprefix("RQ_")
    later = [f"이어서 {item.table.removeprefix('RQ_')} {item.summary()}" for item in stop.later]
    months = _spread_text(stop.months, "달")
    if stop.months is not None:
        months += f" 앞 {stop.leading_months:,}"
    return [
        _note(
            "8-12K",
            f"{label} {table}",
            f"칸 {_cells_cell(stop)}",
            f"쓰는키 {stop.used_keys:,}",
            f"경로 {stop.blank_routes:,}/{stop.routes:,}",
            *later,
        ),
        _note(
            "8-12D",
            label,
            months,
            _spread_text(stop.processes, "공정"),
            *(_named_text(stop.classes) or ["양산 -"]),
        ),
        _note("8-12R", label, *_named_text(stop.areas), *_named_text(stop.bases)),
        _note(
            "8-12S",
            label,
            f"원천 {_source_cell(stop.source)}",
            f"원천행 빈 {_raw_cell(stop.source)}",
        ),
        _note(
            "8-12L",
            label,
            f"부하 {_load_cell(stop)}",
            f"다른양산 {_count(stop.other_class)}",
            f"다른달 {_count(stop.other_month)}",
        ),
    ]


_BLANK_CELL_HEADERS: Final = (
    "리비전",
    "표",
    "빈 칸 = 남는 경로 + 빠질 경로만 + 측정률 0 경로만 + 안 붙음",
    "쓰는 키",
    "빈 키의 경로 / 전체 경로",
    "달 빈/전체 · 온통 빔",
    "달 꼴",
    "공정 빈/전체 · 온통 빔",
    "양산구분 빈/쓰는 키",
    "Area · 소요기준 빈 경로/경로",
    "그다음 멈춤",
)
_BLANK_CAUSE_HEADERS: Final = (
    "리비전",
    "원천 형제 — 빈 키 = 모두 빈 값 + 0·빈 값 + 값 있음 + 행 없음",
    "원천 행 그 칸 빈 행 / 행",
    "부하 — 빈 키 = 닿음 + 안 닿음",
    "같은 달·공정의 다른 양산구분에 값",
    "같은 공정·양산구분의 다른 달에 값",
)


def _blank_cell_row(stop: BlankStop) -> list[str]:
    later = " · ".join(f"{item.table.removeprefix('RQ_')} {item.summary()}" for item in stop.later)
    return [
        stop.place.label,
        stop.table.removeprefix("RQ_"),
        _cells_cell(stop),
        f"{stop.used_keys:,}",
        f"{stop.blank_routes:,} / {stop.routes:,}",
        _spread_text(stop.months, "달"),
        f"`{stop.month_shape}`" if stop.month_shape else "-",
        _spread_text(stop.processes, "공정"),
        " · ".join(_named_text(stop.classes)) or "-",
        " · ".join([*_named_text(stop.areas), *_named_text(stop.bases)]) or "-",
        later or "-",
    ]


def _blank_cause_row(stop: BlankStop) -> list[str]:
    return [
        stop.place.label,
        _source_cell(stop.source),
        _raw_cell(stop.source),
        _load_cell(stop),
        _count(stop.other_class),
        _count(stop.other_month),
    ]


def check_blank_stops(session: Session) -> list[str]:
    """남는 경로의 빈 칸으로 대당 Capa 가 멈춘 리비전을 값 없이 꼴로 가른다.

    6-3 a 는 그 리비전을 `빈 값 키 n · 경로 m` 으로만 적어, 원천이 그 칸을 안 채운 것인지(업무 결정
    거리) 저장 표가 원천과 달라진 것인지(코드 결함) 사외가 가르지 못한다(사내 리뷰 202611041000 발견
    1 — S27 r1). 리비전은 6-3 a 와 같이 저장된 모든 리비전이다 — 활성만 보면 6-3 a 가 멈춤으로 적은
    옛 리비전이 `걸림 0` 으로 비어 보인다. 찾는 것은 SQL 이라 빠르고, 재는 것은 걸린 리비전 앞 몇
    개뿐이다. 측정률 값 0 경로는 멈춤이 아니다(앱과 같음 — 소요 0) — 그 경로에만 붙은 칸은 `측정0`
    이다. 수는 판정이 아니다 — 읽는 길은 런북 8-12 다.
    """
    started = time.perf_counter()
    lines = _heading("8-12", "대당 Capa 빈 값 멈춤의 꼴", "blank")
    connection = session.simulation
    if connection is None:
        session.notes.append(_note("8-12", f"시뮬레이션 DB {session.simulation_failure}"))
        return [*lines, f"- 시뮬레이션 DB — {session.simulation_failure}", ""]
    try:
        scope = _census_scope(connection, all_revisions=True)
        places = _blank_stop_places(connection, scope)
    except duckdb.Error as exc:
        session.notes.append(_note("8-12", f"리비전 목록 {_failure(exc)}"))
        return [*lines, f"- 리비전 목록을 읽지 못함 — {_failure(exc)}", ""]
    measured = places[:BLANK_STOP_LIMIT]
    picked = f"잰 {len(measured):,}" if len(places) > len(measured) else ""
    session.notes.append(
        _note("8-12", f"전부 {scope.revisions:,}", f"걸림 {len(places):,}", picked)
    )
    lines.extend(
        [
            f"- 본 리비전 {scope.revisions:,} — 저장된 모든 리비전(6-3 a 와 같은 묶음)",
            f"- 남는 경로에 빈 칸이 붙은 리비전 {len(places):,}"
            + (f" — 앞 {len(measured):,}개만 잰다" if picked else ""),
            "",
        ]
    )
    route_exceptions = session.route_exceptions()
    stops = [_load_blank_stop(connection, place, route_exceptions) for place in measured]
    for stop in stops:
        session.notes.extend(_blank_stop_notes(stop))
    full = [stop for stop in stops if stop.note is None]
    if full:
        lines.extend([*_table(_BLANK_CELL_HEADERS, map(_blank_cell_row, full)), ""])
        lines.extend([*_table(_BLANK_CAUSE_HEADERS, map(_blank_cause_row, full)), ""])
    lines.extend(f"- {stop.place.label} — {stop.note}" for stop in stops if stop.note is not None)
    lines.extend(
        [
            "- 읽는 법 — 수만 옮긴다(에이전트는 판정하지 않는다). `남음` · 그 경로는 6-3 a 의 "
            "`빈 값 키` · `경로` 와 같고, `빠짐` 은 8-10 `C9` 와 같은 칸(이제 멈추지 않는다), "
            "`측정0` 은 측정률 값 0 경로에만 붙은 칸(앱처럼 멈춤이 아니다 — 소요 0)이다. "
            "`달 꼴` 은 쓰는 달마다 `X` 모든 키가 빔 · `x` 일부 빔 · `.` 빈 키 없음이다.",
            f"- 걸린 시간 {time.perf_counter() - started:.1f}초",
            "",
        ]
    )
    return lines


# ---------------------------------------------------------------------------------- 8-5 bdq


class BigDataQueryProbe(Protocol):
    """이 스크립트가 BigDataQuery 에 묻는 다섯 가지. 테스트는 가짜를 넘긴다."""

    def catalog(self, window: QueryWindow) -> pd.DataFrame: ...

    def detail_rows(self, code: str, window: QueryWindow) -> int: ...

    def detail_frame(self, code: str, window: QueryWindow) -> pd.DataFrame: ...

    def load_days(self, code: str, window: QueryWindow) -> pd.DataFrame: ...

    def code_load_days(self, window: QueryWindow) -> pd.DataFrame: ...


class CompanyProbe:
    """사내 `bigdataquery` 패키지로 묻는다. 상세는 앱과 같은 SQL(`QUERY_TEMPLATE`)이다."""

    def __init__(self) -> None:
        self._module = cast(BigDataQueryModule, load_bigdataquery_module())

    def _frame(self, sql: str) -> pd.DataFrame:
        frame = call_get_data(self._module, sql)
        if not isinstance(frame, pd.DataFrame):
            raise TypeError("getData 반환값이 DataFrame 이 아니다")
        return frame

    def catalog(self, window: QueryWindow) -> pd.DataFrame:
        return fetch_simulation_catalog(window)

    def detail_rows(self, code: str, window: QueryWindow) -> int:
        return int(len(self.detail_frame(code, window)))

    def detail_frame(self, code: str, window: QueryWindow) -> pd.DataFrame:
        return self._frame(build_query(QUERY_TEMPLATE, code, window=window))

    def load_days(self, code: str, window: QueryWindow) -> pd.DataFrame:
        if not is_valid_simulation_code(code):
            raise ValueError("시뮬레이션 코드 규칙 위반")
        start, end = window.sql_bounds()
        sql = LOAD_DAYS_QUERY_TEMPLATE.format(simulation_code=code, start_date=start, end_date=end)
        return self._frame(sql)

    def code_load_days(self, window: QueryWindow) -> pd.DataFrame:
        start, end = window.sql_bounds()
        return self._frame(CODE_LOAD_DAYS_QUERY_TEMPLATE.format(start_date=start, end_date=end))


def _bdq_failure(exc: BaseException) -> str:
    """우리 어댑터가 낸 안내만 뜻으로 옮긴다. 원문은 찍지 않는다."""
    text = str(exc)
    if isinstance(exc, RuntimeError) and BDQ_USER_NAME_ENV in text:
        return f"요청자 계정 필요 — `{BDQ_USER_NAME_ENV}` 을 넣고 새 셸에서 다시(런북 8-0)"
    if isinstance(exc, RuntimeError) and "패키지가 없습니다" in text:
        return "`bigdataquery` 패키지 없음"
    if isinstance(exc, RuntimeError) and "설정되지 않았습니다" in text:
        return "SQL 미설정"
    if isinstance(exc, ValueError) and "계약 별칭" in text:
        return "목록 결과에 계약 별칭 5개가 없다"
    # 패키지 예외는 어댑터가 감싸 올린다 — 감싸기 전 사슬의 종류 이름과 갈래(토큰·시간 초과·연결·
    # SQL, 문구 낱말로 가른 추정)를 적는다. 「Error」 하나로는 시간 초과인지 가를 수 없었다
    # (사내 리뷰 202610200720).
    # 갈래 뒤 `:낱말` 은 갈래를 정한 어댑터 목록의 낱말이다(문구 원문이 아니다) — 같은 「SQL」 이
    # 문법 낱말로 섰는지 `not found` 같은 넓은 낱말로 섰는지, 「그 밖」 이 `sql` 같은 어떤 단서를
    # 달고 왔는지 가른다.
    if isinstance(exc, BigDataQueryCallError):
        names, kind, clue = exc.type_names, exc.kind, exc.clue
    else:
        names, kind = failure_type_names(exc), classify_query_failure(exc)
        clue = query_failure_clue(exc)
    return f"조회 실패({' ← '.join(names)} · {kind}{f':{clue}' if clue else ''})"


def _retryable(exc: BaseException) -> bool:
    """한 번 더 물을 실패인가 — 우리 어댑터의 안내(계정 · 패키지 · SQL 미설정)와 토큰 실패는 다시
    물어도 같고, 시간 초과는 시간 예산(`RETRY_PAUSE_SECONDS` 주석) 때문에 다시 묻지 않는다."""
    if isinstance(exc, RuntimeError) and not isinstance(exc, BigDataQueryCallError):
        return False
    kind = exc.kind if isinstance(exc, BigDataQueryCallError) else classify_query_failure(exc)
    return kind not in (QUERY_FAILURE_TIMEOUT, QUERY_FAILURE_TOKEN)


@dataclass(frozen=True)
class Asked:
    """조회 한 번(실패하면 한 번 더)의 결과 — 값 또는 실패 꼴, 그리고 다시 물었는지."""

    frame: pd.DataFrame | None
    failure: str | None = None
    retried: bool = False


def ask_twice(call: Callable[[], pd.DataFrame]) -> Asked:
    """조회 한 번 — 실패하면 `RETRY_PAUSE_SECONDS` 쉬고 한 번 더(`_retryable` 인 것만).

    두 번 다 실패하면 꼴이 같으면 「… 두 번」, 다르면 「첫 꼴 뒤 둘째 꼴」 이다. `KeyboardInterrupt`
    는 잡지 않는다.
    """
    try:
        return Asked(frame=call())
    except Exception as exc:  # 사내 패키지 예외 종류를 모른다
        first = _bdq_failure(exc)
        if not _retryable(exc):
            return Asked(frame=None, failure=first)
    time.sleep(RETRY_PAUSE_SECONDS)
    try:
        return Asked(frame=call(), retried=True)
    except Exception as exc:  # 사내 패키지 예외 종류를 모른다
        second = _bdq_failure(exc)
    failure = f"{first} 두 번" if second == first else f"{first} 뒤 {second}"
    return Asked(frame=None, failure=failure, retried=True)


@dataclass
class CatalogRun:
    label: str
    window: QueryWindow
    frame: pd.DataFrame | None = None
    seconds: float | None = None
    failure: str | None = None


def _run_catalog(probe: BigDataQueryProbe, label: str, window: QueryWindow) -> CatalogRun:
    started = time.perf_counter()
    try:
        frame = probe.catalog(window)
    except Exception as exc:  # 사내 패키지 예외 종류를 모른다
        # 실패까지 걸린 초도 적는다 — 패키지의 시간 제한에 닿았는지 가르는 실마리다.
        return CatalogRun(
            label=label,
            window=window,
            failure=_bdq_failure(exc),
            seconds=time.perf_counter() - started,
        )
    return CatalogRun(
        label=label, window=window, frame=frame, seconds=time.perf_counter() - started
    )


def _catalog_row(run: CatalogRun) -> list[str]:
    if run.frame is None:
        return [
            run.label,
            f"{run.window.days}일",
            run.failure or "-",
            _seconds(run.seconds),
            "-",
            "-",
            "-",
            "-",
        ]
    frame = run.frame
    try:
        normalized = normalize_catalog(frame)
        codes = frame["simulation_code"].astype("string").str.strip().nunique()
    except Exception as exc:  # 계약 별칭이 빠진 결과
        return [run.label, f"{run.window.days}일", _failure(exc), "-", "-", "-", "-", "-"]
    return [
        run.label,
        f"{run.window.days}일",
        "성공",
        _seconds(run.seconds),
        _count(len(frame)),
        _count(len(normalized)),
        _count(int(codes)),
        "넘음" if len(normalized) > CATALOG_BUSY_ROWS else "아니오",
    ]


def _catalog_note(run: CatalogRun) -> str:
    """전송용 요약의 목록 칸 — 「366일 4행 1.2초」.

    실패면 「366일 조회 실패(종류 · 갈래) 30.0초」 다.
    """
    if run.frame is None:
        return f"{run.window.days}일 {run.failure or '-'} {_seconds(run.seconds)}초"
    return f"{run.window.days}일 {len(run.frame):,}행 {_seconds(run.seconds)}초"


def _value_shape(value: object) -> str:
    """값의 꼴만 — 숫자는 9, 영문은 A, 그 밖의 글자는 ? 로 바꾸고 기호·공백은 남긴다."""
    text = str(value)[:40]
    return "".join(
        "9"
        if char.isdigit()
        else "A"
        if char.isascii() and char.isalpha()
        else char
        if char.isascii()
        else "?"
        for char in text
    )


def describe_registered_at(values: pd.Series) -> list[str]:
    """`reg_date`(목록의 `regist_data`) 의 dtype·종류·꼴. 값은 찍지 않는다."""
    lines = [
        f"- `reg_date` dtype `{values.dtype}` · 빈 값 {int(values.isna().sum()):,} / "
        f"{len(values):,}"
    ]
    kinds: dict[str, int] = {}
    digits: dict[int, int] = {}
    shapes: dict[str, int] = {}
    with_time = 0
    with_zone = 0
    for value in values.dropna():
        if isinstance(value, bool):
            kind = "bool"
        elif isinstance(value, (int, float, np.integer, np.floating)):
            kind = "숫자"
            number = float(value)
            if math.isfinite(number):
                width = len(str(int(abs(number))))
                digits[width] = digits.get(width, 0) + 1
        elif isinstance(value, datetime):
            kind = "날짜시각"
            stamp = pd.Timestamp(value)
            with_time += int(stamp != stamp.normalize())
            with_zone += int(stamp.tzinfo is not None)
        elif isinstance(value, date):
            kind = "날짜"
        elif isinstance(value, str):
            kind = "문자열"
            shape = _value_shape(value.strip())
            shapes[shape] = shapes.get(shape, 0) + 1
        else:
            kind = type(value).__name__
        kinds[kind] = kinds.get(kind, 0) + 1
    lines.append(
        "- 값의 종류 — " + (" · ".join(f"{kind} {count:,}" for kind, count in kinds.items()) or "-")
    )
    if digits:
        lines.append(
            "- 숫자 자릿수 — "
            + " · ".join(f"{width}자리 {count:,}" for width, count in sorted(digits.items()))
            + " (8 = YYYYMMDD · 14 = YYYYMMDDHHMMSS · 10/13 = 에폭 초/밀리초 · 19 = 나노초)"
        )
    if kinds.get("날짜시각"):
        lines.append(
            f"- 날짜시각 가운데 시각이 0 시가 아닌 값 {with_time:,} · "
            f"시간대가 붙은 값 {with_zone:,}"
        )
    if shapes:
        top = sorted(shapes.items(), key=lambda item: (-item[1], item[0]))[:5]
        lines.append(
            "- 문자열 꼴(상위 5) — " + " · ".join(f"`{shape}` {count:,}" for shape, count in top)
        )
    unreadable = sum(1 for value in values.dropna() if not format_registered_at(value))
    lines.append(
        f"- 원천 등록시각으로 읽지 못하는 값 {unreadable:,} "
        "(저장 시 빈 원천 등록시점이 된다 — 숫자는 "
        "1970 년으로 읽히는 것을 막으려고 일부러 버린다)"
    )
    return lines


def _code_rule_split(codes: pd.Series) -> tuple[list[str], list[str]]:
    """(서로 다른 코드, 그 가운데 규칙을 어긴 코드). 코드는 부르는 쪽이 찍지 않는다."""
    distinct = [str(code) for code in codes.astype("string").fillna("").unique()]
    return distinct, [code for code in distinct if not is_valid_simulation_code(code)]


def describe_codes(codes: pd.Series) -> str:
    """`catb_sim_info_id` 규칙 위반 수와 까닭의 종류. 코드는 찍지 않는다.

    세는 일은 파이썬으로 한다 — pandas 2.2 는 문자열 Series 에 `.map` 을 걸면 참/거짓도
    문자열로 돌려줘 `.sum()` 이 `Cannot perform reduction 'sum' with string dtype` 으로 죽었다
    (사내 리뷰 202610070927·202610071831 의 8-5). 판올림마다 갈리는 dtype 추론에 기대지 않는다.
    """
    distinct, invalid = _code_rule_split(codes)
    empty = sum(1 for code in invalid if not code.strip())
    spaced = sum(1 for code in invalid if re.search(r"\s", code.strip()))
    non_ascii = sum(1 for code in invalid if not code.isascii())
    others = len(invalid) - empty - spaced - non_ascii
    return (
        f"- `catb_sim_info_id` 규칙(`{_CODE_RULE}`) 위반 — 코드 {len(distinct):,}개 중 "
        f"{len(invalid):,}개 (빈 값 {empty:,} · 가운데 공백 {spaced:,} · 비ASCII {non_ascii:,} · "
        f"그 밖 {max(others, 0):,}, 겹쳐 셀 수 있다)"
    )


@dataclass
class SampleResult:
    default_rows: int | None = None
    wide_rows: int | None = None
    default_seconds: float | None = None
    wide_seconds: float | None = None
    failure: str | None = None
    load_days: pd.DataFrame | None = None
    load_failure: str | None = None
    first_registered: date | None = None
    last_registered: date | None = None
    default_window: QueryWindow | None = None
    wide_window: QueryWindow | None = None


def _pick_evenly(items: Sequence[_Picked], count: int) -> list[_Picked]:
    if count <= 0 or not items:
        return []
    if count >= len(items):
        return list(items)
    if count == 1:
        return [items[len(items) // 2]]
    picks = [items[round(index * (len(items) - 1) / (count - 1))] for index in range(count)]
    return list(dict.fromkeys(picks))


def _timed(
    call: Callable[[str, QueryWindow], int], code: str, window: QueryWindow
) -> tuple[int, float]:
    started = time.perf_counter()
    value = call(code, window)
    return value, time.perf_counter() - started


def _sample_codes(
    probe: BigDataQueryProbe,
    frame: pd.DataFrame,
    *,
    sample: int,
    margin_days: int,
    today: date,
) -> tuple[list[str], dict[str, SampleResult], int, int]:
    """(표본 코드, 결과, 규칙을 지키는 코드 수, 등록일을 읽은 코드 수)."""
    normalized = normalize_catalog(frame)
    first = first_registration_dates(frame)
    spans: dict[str, tuple[date, date]] = {}
    valid = [
        code
        for code in normalized["simulation_code"].drop_duplicates()
        if is_valid_simulation_code(str(code))
    ]
    for code in valid:
        span = code_registration_span(normalized, first, str(code))
        if span is not None:
            spans[str(code)] = span
    ordered = sorted(spans, key=lambda code: (spans[code][0], spans[code][1], code))
    picked = _pick_evenly(ordered, sample)
    margin = max(margin_days, DETAIL_WINDOW_DAYS_BEFORE, DETAIL_WINDOW_DAYS_AFTER)
    results: dict[str, SampleResult] = {}
    probe_days = True
    for code in picked:
        earliest, latest = spans[code]
        default = registration_detail_window(earliest, latest, today=today)
        wide_end = max(default.end_date, min(latest + timedelta(days=margin), today))
        wide = QueryWindow(start_date=earliest - timedelta(days=margin), end_date=wide_end)
        result = SampleResult(
            first_registered=earliest,
            last_registered=latest,
            default_window=default,
            wide_window=wide,
        )
        try:
            result.default_rows, result.default_seconds = _timed(probe.detail_rows, code, default)
            result.wide_rows, result.wide_seconds = _timed(probe.detail_rows, code, wide)
        except Exception as exc:  # 사내 패키지 예외 종류를 모른다
            result.failure = _bdq_failure(exc)
        if probe_days:
            try:
                result.load_days = probe.load_days(code, wide)
            except Exception as exc:  # 새 SQL 이 사내 엔진에서 돌지 않을 수 있다
                result.load_failure = _bdq_failure(exc)
                probe_days = False
        results[code] = result
    return picked, results, len(valid), len(spans)


def _load_day_stats(results: Sequence[SampleResult]) -> list[list[str]]:
    probed = [result for result in results if result.load_days is not None]
    failures = [result.load_failure for result in results if result.load_failure]
    rows: list[list[str]] = [
        [
            "적재일 조회(`impala_insert_time` 날짜별 행 수, 사외에서 돌려 보지 못한 SQL)",
            f"{len(probed):,} / {len(results):,} 성공" + (f" · {failures[0]}" if failures else ""),
        ]
    ]
    if not probed:
        return rows
    spans: list[int] = []
    multi = 0
    outside = 0
    edge = 0
    unreadable = 0
    first_offsets: list[int] = []
    last_offsets: list[int] = []
    for result in probed:
        frame = cast(pd.DataFrame, result.load_days)
        if frame.empty or "load_day" not in frame.columns:
            continue
        days = pd.to_datetime(frame["load_day"].astype("string"), errors="coerce")
        unreadable += int(days.isna().sum())
        stamps = sorted({stamp.date() for stamp in days.dropna()})
        if not stamps:
            continue
        multi += int(len(stamps) > 1)
        spans.append((stamps[-1] - stamps[0]).days + 1)
        assert result.first_registered is not None and result.last_registered is not None
        first_offsets.append((stamps[0] - result.first_registered).days)
        last_offsets.append((stamps[-1] - result.last_registered).days)
        default = cast(QueryWindow, result.default_window)
        wide = cast(QueryWindow, result.wide_window)
        outside += int(any(day < default.start_date or day > default.end_date for day in stamps))
        edge += int(stamps[0] <= wide.start_date or stamps[-1] >= wide.end_date)
    median_span = float(np.median(spans)) if spans else None
    rows.extend(
        [
            ["여러 날에 나눠 적재된 코드", f"{multi:,} / {len(probed):,}"],
            [
                "적재일 폭(첫 적재일 ~ 끝 적재일, 일)",
                f"중앙 {_ratio(median_span)} · 최대 {_count(max(spans) if spans else None)}",
            ],
            [
                "첫 적재일 − 첫 원천 등록일(일)",
                f"최소 {_count(min(first_offsets)) if first_offsets else '-'} · 최대 "
                f"{_count(max(first_offsets)) if first_offsets else '-'}",
            ],
            [
                "끝 적재일 − 끝 원천 등록일(일)",
                f"최소 {_count(min(last_offsets)) if last_offsets else '-'} · 최대 "
                f"{_count(max(last_offsets)) if last_offsets else '-'}",
            ],
            [
                f"기본 창({_DEFAULT_WINDOW}) 밖 적재일이 있는 코드",
                f"{outside:,} / {len(probed):,}",
            ],
            ["넓은 창 첫날·끝날에 적재가 닿은 코드(창 밖에도 있을 수 있다)", f"{edge:,}"],
            ["날짜로 읽지 못한 적재일 값", f"{unreadable:,}"],
        ]
    )
    return rows


# -------------------------------------------------------- 8-5 전 코드 적재일 · 여러 날 사본


def _as_day(value: object) -> date | None:
    """적재일 문자열(`YYYY-MM-DD…`)을 날짜로. 읽지 못하면 `None`."""
    if value is None:
        return None
    try:
        stamp = pd.Timestamp(str(value)[:10])
    except (TypeError, ValueError):
        return None
    if pd.isna(stamp):
        return None
    return stamp.date()


@dataclass(frozen=True)
class LoadSpan:
    """코드 하나의 적재 — 목록 창 안에서 서로 다른 적재일 수, 첫·끝 적재일, 행 수."""

    days: int
    first: date
    last: date
    rows: int

    @property
    def width(self) -> int:
        return (self.last - self.first).days + 1


@dataclass
class CodeLoadDays:
    """전 코드 적재일 조회. `spans` 는 규칙을 지키고 적재일을 읽은 코드뿐이며 코드는 찍지 않는다."""

    window: QueryWindow
    spans: dict[str, LoadSpan] = field(default_factory=dict)
    codes: int = 0
    invalid: int = 0
    unreadable: int = 0
    seconds: float | None = None
    failure: str | None = None


def parse_code_load_days(frame: pd.DataFrame, window: QueryWindow) -> CodeLoadDays:
    """`CODE_LOAD_DAYS_QUERY_TEMPLATE` 결과를 코드별 `LoadSpan` 으로. 나머지는 수만 센다."""
    result = CodeLoadDays(window=window)
    codes = frame["simulation_code"].astype("string").str.strip().fillna("")
    days = pd.to_numeric(frame["load_days"], errors="coerce")
    rows = pd.to_numeric(frame["row_count"], errors="coerce")
    result.codes = int(codes.nunique())
    for code, count, first, last, size in zip(
        codes, days, frame["first_day"], frame["last_day"], rows, strict=True
    ):
        text = str(code)
        if not is_valid_simulation_code(text):
            result.invalid += 1
            continue
        first_day, last_day = _as_day(first), _as_day(last)
        if first_day is None or last_day is None or pd.isna(count) or pd.isna(size):
            result.unreadable += 1
            continue
        result.spans.setdefault(
            text, LoadSpan(days=int(count), first=first_day, last=last_day, rows=int(size))
        )
    return result


def _run_code_load_days(probe: BigDataQueryProbe, window: QueryWindow) -> CodeLoadDays:
    started = time.perf_counter()
    try:
        frame = probe.code_load_days(window)
        result = parse_code_load_days(frame, window)
    except Exception as exc:  # 새 SQL 이 사내 엔진에서 돌지 않을 수 있다
        return CodeLoadDays(window=window, failure=_bdq_failure(exc))
    result.seconds = time.perf_counter() - started
    return result


def _spread(values: Sequence[float]) -> str:
    if not values:
        return "-"
    ordered = np.asarray(values, dtype="float64")
    return (
        f"중앙 {_ratio(float(np.median(ordered)))} · p95 "
        f"{_ratio(float(np.quantile(ordered, 0.95)))} · 최대 {_ratio(float(ordered.max()))}"
    )


def _code_load_day_rows(loads: CodeLoadDays) -> list[list[str]]:
    label = (
        f"조회(목록 창 {loads.window.days}일 전체를 GROUP BY 한 번, 사외에서 돌려 보지 못한 SQL)"
    )
    if loads.failure is not None:
        return [[label, loads.failure]]
    spans = list(loads.spans.values())
    multi = [span for span in spans if span.days > 1]
    total_rows = sum(span.rows for span in spans)
    multi_rows = sum(span.rows for span in multi)
    coverage = [span.days / span.width for span in multi]
    at_end = sum(1 for span in multi if span.last >= loads.window.end_date)
    one = sum(1 for span in spans if span.days == 1)
    few = sum(1 for span in spans if 2 <= span.days <= 5)
    many = sum(1 for span in spans if span.days >= 6)
    return [
        [label, f"성공 · {_seconds(loads.seconds)}초"],
        [
            "코드",
            f"규칙을 지키고 적재일을 읽은 코드 {len(spans):,} (결과 코드 {loads.codes:,} · "
            f"규칙 위반 {loads.invalid:,} · 적재일을 읽지 못함 {loads.unreadable:,})",
        ],
        ["적재일 1일 · 2–5일 · 6일 이상", f"{one:,} · {few:,} · {many:,}"],
        ["적재일 폭(첫 ~ 끝 적재일, 일) — 전체", _spread([span.width for span in spans])],
        ["적재일 폭 — 여러 날 코드", _spread([span.width for span in multi])],
        [
            "여러 날 코드의 적재일 수 ÷ 폭(1 이면 하루도 빠짐없이 적재)",
            "-"
            if not coverage
            else f"중앙 {_ratio(float(np.median(coverage)))} · 최소 {_ratio(min(coverage))}",
        ],
        [
            "여러 날 코드가 차지하는 행",
            f"전체의 {_percent(multi_rows / total_rows if total_rows else None, 2)}",
        ],
        [
            "여러 날 코드 가운데 끝 적재일이 목록 창 끝날(오늘)인 코드",
            f"{at_end:,} / {len(multi):,}",
        ],
    ]


def _code_load_day_notes(loads: CodeLoadDays, *, basis: str = "") -> list[str]:
    """전송용 요약의 전 코드 적재일 줄 — 「8-5D 코드 = 1일 + 2–5일 + 6일 이상」(줄 안 검산).

    `basis` 는 넓은 창이 실패해 좁은 창으로 이어 갔을 때만 붙는 칸이다(`iter_bigdataquery`)."""
    if loads.failure is not None:
        return [_note("8-5D", loads.failure, basis)]
    spans = list(loads.spans.values())
    one = sum(1 for span in spans if span.days == 1)
    few = sum(1 for span in spans if 2 <= span.days <= 5)
    many = sum(1 for span in spans if span.days >= 6)
    return [_note("8-5D", f"{len(spans):,} = {one:,} + {few:,} + {many:,}", basis)]


def _day_rows(frame: pd.DataFrame | None) -> dict[date, int]:
    """적재일 조회 결과 → 날마다 행 수. 날짜로 읽지 못한 값은 뺀다."""
    if frame is None or frame.empty or "load_day" not in frame.columns:
        return {}
    counts = (
        pd.to_numeric(frame["row_count"], errors="coerce")
        if "row_count" in frame.columns
        else pd.Series(np.nan, index=frame.index)
    )
    result: dict[date, int] = {}
    for value, count in zip(frame["load_day"], counts, strict=True):
        day = _as_day(value)
        if day is not None:
            result[day] = result.get(day, 0) + (0 if pd.isna(count) else int(count))
    return result


_EMPTY: Final = "\x00"

# RQ 16 표가 원천에서 읽는 칸(`services/reference_transformer.py`). 사본 확인의 「행이 다른
# 키」는 이 칸만 견준다 — 계산에 들지 않는 스냅샷 칸(기준정보년월·설비대여평가DESC·기존 결과
# `WF수(매)` 등)이 적재마다 흔들려도 값 바뀜으로 잡히지 않게 한다. `양산구분` 은 `CS` 에서,
# 보유대수는 `설비보유 + 설비대수변화관리` 에서, `가용대수` 는 거기서 `설비대여평가` 를 빼 나온다.
# 테스트가 그 모듈의 칸 이름과 대조한다.
RQ_SOURCE_COLUMNS: Final[tuple[str, ...]] = (
    "계획기초정보여부",
    "생산계획년월",
    "CS",
    "제품정보",
    "Stack",
    "CUSTOM",
    "Capa Code",
    "Customer",
    "생산수량",
    "제품타입",
    "Pack Code",
    "WF 구분",
    "EDS_수율",
    "BE_수율",
    "구분_Chip",
    "Net Die",
    "구분_EQ",
    "공정",
    "설비보유",
    EQUIPMENT_CHANGE_COLUMN,
    "설비대여평가",
    "CAPA_RUN_RATE",
    "편중률",
    "모듈수",
    "RUN_DAY",
    "Lot 측정률",
    "WF측정률",
    "Area_Name",
    "STEP_SEQ",
    "MCP_SEQ",
    "소요기준",
    "UPEH",
    "ST",
)


@lru_cache(maxsize=1)
def _numeric_columns() -> frozenset[str]:
    """계약상 숫자 칸(`number`·`integer`)과 파생이 수로 읽는 글자 칸(변화대수). 숫자 정규화는 이
    칸에만 한다."""
    return frozenset(
        column.name
        for column in load_core_data_contract().columns
        if column.dtype in {"number", "integer"} or column.name == EQUIPMENT_CHANGE_COLUMN
    )


def canonical_values(values: pd.Series, *, numeric: bool) -> pd.Series:
    """한 칸의 값을 견주기 꼴로.

    숫자 칸은 값마다 숫자로 읽어 실수 글자로 맞춘다(정수·실수·숫자 글자·Decimal·참거짓이 날마다
    갈려 와도 같은 값, 빈 글자는 빈 값). 읽히지 않는 값은 글자 그대로 둔다. 글자 칸은 손대지
    않는다 — 숫자처럼 보이는 긴 코드가 실수로 합쳐지지 않게 한다.
    """
    text = values.astype("string")
    if not numeric:
        return text.fillna(_EMPTY)
    text = text.str.strip()
    text = text.mask(text.eq("").fillna(False).astype(bool)).replace({"True": "1", "False": "0"})
    number = pd.to_numeric(text, errors="coerce")
    canonical = number.astype("Float64").astype("string")
    return canonical.where(number.notna(), text).fillna(_EMPTY)


def _signatures(frame: pd.DataFrame, columns: Iterable[str]) -> pd.Series:
    """행마다 `columns` 의 해시(있는 칸만, 이름 순). 값은 남기지 않는다."""
    numeric = _numeric_columns()
    present = sorted({str(column) for column in columns} & {str(c) for c in frame.columns})
    if not present:
        return pd.Series(np.zeros(len(frame), dtype="uint64"), index=frame.index)
    unique = frame.loc[:, ~frame.columns.duplicated()]
    unique.columns = [str(column) for column in unique.columns]
    canonical = pd.DataFrame(
        {column: canonical_values(unique[column], numeric=column in numeric) for column in present},
        index=frame.index,
    )
    return pd.util.hash_pandas_object(canonical, index=False)


def row_signatures(frame: pd.DataFrame) -> pd.Series:
    """행마다 모든 칸의 해시(적재 시각은 상세 SQL 에 없다)."""
    return _signatures(frame, frame.columns)


def _renamed(frame: pd.DataFrame) -> pd.DataFrame:
    """칸 이름을 앱처럼 `SOURCE_COLUMN_MAPPING` 으로 맞춘다(엔진이 별칭을 소문자로 돌려줄 때)."""
    renamed = frame.rename(columns=dict(SOURCE_COLUMN_MAPPING))
    return renamed.loc[:, ~renamed.columns.duplicated()]


def plan_line_key_columns() -> list[str]:
    """계획 줄 키 — `RQ_PKG_PLAN` 업무 키. `양산구분` 은 `CS` 에서 나오는 파생 칸이라 뺀다."""
    keys = load_core_data_contract().derived_keys["RQ_PKG_PLAN"]
    return [key for key in keys if key != "양산구분"]


def finest_key_columns() -> list[str]:
    """가장 잘게 나눈 키 — 계획 줄 키(`Pack Code` 포함) ∪ 경로 키(`REQB_COLUMNS`).

    원천이 Pack Code 마다 같은 경로를 되풀이하므로 경로 키만으로는 행을 가르지 못한다.
    """
    route = [key for key in REQB_COLUMNS if key != "양산구분"]
    return list(dict.fromkeys([*plan_line_key_columns(), *route]))


def _row_keys(frame: pd.DataFrame, keys: Sequence[str]) -> pd.Series | None:
    """행마다 키 해시. 키 칸이 하나라도 없으면 `None` — 있는 칸만으로 대신 세지 않는다."""
    if any(key not in frame.columns for key in keys):
        return None
    return _signatures(frame, keys)


@dataclass(frozen=True)
class DayLoad:
    """적재일 하루치 — 업무 칸 행 서명, 모든 칸 서명, 키. 값은 담지 않는다.

    `finest` 는 가장 잘게 나눈 키마다 그 키의 업무 칸 행 서명 집합이다(키 칸이 없으면 `None`).
    """

    day: date
    rows: int
    business: frozenset[int]
    full: frozenset[int]
    pairs: frozenset[tuple[int, int]]
    plan_keys: frozenset[int] | None
    finest: dict[int, frozenset[int]] | None


def day_load(day: date, frame: pd.DataFrame) -> DayLoad:
    renamed = _renamed(frame)
    business = _signatures(renamed, RQ_SOURCE_COLUMNS)
    full = row_signatures(renamed)
    plan = _row_keys(renamed, plan_line_key_columns())
    finest_ids = _row_keys(renamed, finest_key_columns())
    finest: dict[int, frozenset[int]] | None = None
    if finest_ids is not None:
        grouped: dict[int, set[int]] = {}
        for key, signature in zip(finest_ids.tolist(), business.tolist(), strict=True):
            grouped.setdefault(int(key), set()).add(int(signature))
        finest = {key: frozenset(values) for key, values in grouped.items()}
    return DayLoad(
        day=day,
        rows=len(renamed),
        business=frozenset(int(value) for value in business.tolist()),
        full=frozenset(int(value) for value in full.tolist()),
        pairs=frozenset(
            (int(b), int(f)) for b, f in zip(business.tolist(), full.tolist(), strict=True)
        ),
        plan_keys=None if plan is None else frozenset(int(value) for value in plan.tolist()),
        finest=finest,
    )


@dataclass(frozen=True)
class DayFacts:
    """고른 날 하나의 사실 — 기준 날과 견준 수. 기준 날 줄은 견준 칸이 `None` 이다.

    키 칸이 없어 셀 수 없는 칸도 `None` 이고 출력에서 「칸 없음」 이 된다(`compared` 로 가른다).
    """

    label: str
    rows: int
    distinct: int
    plan_keys: int | None
    finest_keys: int | None
    conflicts: int | None
    compared: bool = False
    only_day_plan: int | None = None
    only_day_finest: int | None = None
    only_reference_plan: int | None = None
    only_reference_finest: int | None = None
    changed: int | None = None
    other_only: int = 0


def day_facts(label: str, day: DayLoad, reference: DayLoad | None) -> DayFacts:
    """그날을 기준 날과 견준다. `reference` 가 `None` 이면 그날이 기준 날이다."""
    finest = day.finest
    base = DayFacts(
        label=label,
        rows=day.rows,
        distinct=len(day.business),
        plan_keys=None if day.plan_keys is None else len(day.plan_keys),
        finest_keys=None if finest is None else len(finest),
        conflicts=None if finest is None else sum(1 for rows in finest.values() if len(rows) > 1),
    )
    if reference is None:
        return base
    plan_pair = (
        (len(day.plan_keys - reference.plan_keys), len(reference.plan_keys - day.plan_keys))
        if day.plan_keys is not None and reference.plan_keys is not None
        else (None, None)
    )
    finest_pair: tuple[int | None, int | None] = (None, None)
    changed: int | None = None
    if finest is not None and reference.finest is not None:
        mine, theirs = set(finest), set(reference.finest)
        finest_pair = (len(mine - theirs), len(theirs - mine))
        changed = sum(1 for key in mine & theirs if finest[key] != reference.finest[key])
    other_only = sum(
        1
        for business, full in day.pairs
        if business in reference.business and full not in reference.full
    )
    return DayFacts(
        label=label,
        rows=base.rows,
        distinct=base.distinct,
        plan_keys=base.plan_keys,
        finest_keys=base.finest_keys,
        conflicts=base.conflicts,
        compared=True,
        only_day_plan=plan_pair[0],
        only_day_finest=finest_pair[0],
        only_reference_plan=plan_pair[1],
        only_reference_finest=finest_pair[1],
        changed=changed,
        other_only=other_only,
    )


@dataclass(frozen=True)
class CopyDays:
    """사본 확인에서 받을 날 — 날짜 차례로, 기준 날과 오늘(적재 중일 수 있는 날)."""

    picks: tuple[date, ...]
    reference: date
    in_progress: date | None


def pick_copy_days(days: Sequence[date], *, today: date | None, max_days: int) -> CopyDays:
    """받을 날을 고른다 — 기준 날은 늘 든다.

    끝 적재일이 오늘이면 먼저 오늘을 빼고 기준 날을 「오늘 전 마지막 적재일」로 정한다. 남은
    몫은 끝 앞날 → 첫 적재일 → 그 사이 고르게 차례로 채운다. 오늘은 `max_days` 가 3 이상일
    때만 견주는 날로 넣는다.
    """
    ordered = sorted(days)
    in_progress = ordered[-1] if today is not None and ordered[-1] >= today else None
    base = ordered[:-1] if in_progress is not None else ordered
    reference = base[-1]
    budget = max(max_days, 2) - 1
    picks = {reference}
    if in_progress is not None and max_days >= 3:
        picks.add(in_progress)
        budget -= 1
    pool = base[:-1]
    if budget >= 1 and pool:
        picks.add(pool[-1])
    if budget >= 2 and len(pool) >= 2:
        picks.add(pool[0])
    if budget >= 3 and len(pool) >= 3:
        picks.update(_pick_evenly(pool[1:-1], budget - 2))
    return CopyDays(picks=tuple(sorted(picks)), reference=reference, in_progress=in_progress)


def _position_label(day: date, days: Sequence[date], chosen: CopyDays) -> str:
    """실제 자리에서 이름을 만든다 — 그 자리가 아니면 「끝 앞날」 을 붙이지 않는다."""
    ordered = sorted(days)
    base = [value for value in ordered if value != chosen.in_progress]
    if day == chosen.in_progress:
        name = "오늘 — 적재 중일 수 있음"
    elif day == chosen.reference:
        name = "기준 날"
    elif day == base[0]:
        name = "첫 적재일"
    elif len(base) >= 2 and day == base[-2]:
        name = "끝 앞날"
    else:
        name = "가운데"
    return f"{name} ({ordered.index(day) + 1}/{len(ordered)})"


@dataclass
class CopyCheck:
    """여러 날 적재된 코드 하나 — 고른 날마다의 사실. 판정은 내리지 않는다(사외가 한다).

    `failure` 는 코드 전체가 멈춘 까닭(`적재일 조회 실패(…)` · `기준 날 상세 조회 실패(…)`)이다.
    기준 날이 아닌 날이 다시 물어도 실패하면 그날만 `failed_days`(자리, 꼴)에 두고 나머지 날은
    견준다. `retried` 는 첫 번이 실패해 다시 물어 받은 조회 수다.
    """

    extra: bool
    load_days: int = 0
    day_rows: tuple[int, ...] = ()
    note: str = ""
    days: list[DayFacts] = field(default_factory=list)
    failure: str | None = None
    failed_days: list[tuple[str, str]] = field(default_factory=list)
    retried: int = 0


def check_copies(
    probe: BigDataQueryProbe,
    code: str,
    window: QueryWindow,
    *,
    extra: bool,
    today: date | None = None,
    bounded: bool = True,
    max_days: int = DEFAULT_COPY_DAYS,
) -> CopyCheck:
    """`window` 안의 적재일을 세고 고른 날(`pick_copy_days`)을 하루씩 받아 기준 날과 견준다.

    하루치는 앱과 같은 상세 SQL 을 그날 하루 창으로 부른 것이다 — 상세 SQL 이 적재 시각으로만
    거르므로 그 창이 곧 그날 적재분이다. `bounded` 가 아니면(전 코드 조회가 없어 등록일 창으로
    셌으면) 기준 날이 창 끝날일 때 그렇게 적는다.

    조회는 모두 `ask_twice` 로 묻는다(실패하면 한 번 더). 기준 날을 먼저 받는다 — 기준 날이 두 번
    다 실패하면 견줄 수 없어 다른 날은 묻지 않고 코드 전체를 실패로 둔다. 다른 날이 두 번 다
    실패하면 그날만 빼고 견준다.
    """
    result = CopyCheck(extra=extra)
    asked = ask_twice(partial(probe.load_days, code, window))
    if asked.frame is None:
        result.failure = f"적재일 {asked.failure}"
        return result
    result.retried += int(asked.retried)
    by_day = _day_rows(asked.frame)
    days = sorted(by_day)
    result.load_days = len(days)
    result.day_rows = tuple(by_day[day] for day in days)
    if len(days) < 2:
        return result
    chosen = pick_copy_days(days, today=today, max_days=max_days)
    notes = ["기준 날 = 오늘 전 마지막 적재일" if chosen.in_progress else "기준 날 = 끝 적재일"]
    if chosen.in_progress is not None and chosen.in_progress not in chosen.picks:
        notes.append("오늘 적재는 `--bdq-copy-days` 3 이상에서 견준다")
    if not bounded and chosen.in_progress is None and chosen.reference >= window.end_date:
        notes.append("기준 날이 창 끝날에 닿음(창 밖에도 적재가 있을 수 있다)")
    result.note = " · ".join(notes)
    loads: dict[date, DayLoad] = {}
    order = [chosen.reference, *(day for day in chosen.picks if day != chosen.reference)]
    for day in order:
        asked = ask_twice(
            partial(probe.detail_frame, code, QueryWindow(start_date=day, end_date=day))
        )
        if asked.frame is None:
            if day == chosen.reference:
                result.failure = f"기준 날 상세 {asked.failure}"
                return result
            result.failed_days.append((_position_label(day, days, chosen), f"상세 {asked.failure}"))
            continue
        result.retried += int(asked.retried)
        loads[day] = day_load(day, asked.frame)
    reference = loads[chosen.reference]
    result.days = [
        day_facts(
            _position_label(day, days, chosen),
            loads[day],
            None if day == chosen.reference else reference,
        )
        for day in chosen.picks
        if day in loads
    ]
    return result


@dataclass(frozen=True)
class CopyTarget:
    code: str
    extra: bool
    window: QueryWindow
    bounded: bool


def _copy_targets(
    picked: Sequence[str],
    results: dict[str, SampleResult],
    loads: CodeLoadDays | None,
    *,
    max_codes: int = DEFAULT_COPY_CODES,
) -> list[CopyTarget]:
    """사본을 볼 코드 — 표본의 여러 날 코드(적재일이 많은 순)를 먼저, 모자라면 전 코드 조회의
    여러 날 코드에서 고르게 채워 모두 `max_codes` 개까지.

    창은 표본의 넓은 창에 전 코드 조회가 준 첫·끝 적재일을 더한 것이다 — 매일 다시 적재되는
    코드는 등록일 ±30 일 창 밖에서도 적재가 이어져, 그 창의 끝날을 「끝 적재일」로 잘못 보게
    된다. 전 코드 조회가 없으면 넓은 창만 쓰고 `bounded` 를 끈다.
    """
    if max_codes <= 0:
        return []
    spans = loads.spans if loads is not None else {}
    sampled: list[tuple[int, CopyTarget]] = []
    for code in picked:
        result = results[code]
        span = spans.get(code)
        days = span.days if span is not None else len(_day_rows(result.load_days))
        if days < 2 or result.wide_window is None:
            continue
        window = result.wide_window
        if span is not None:
            window = QueryWindow(
                start_date=min(window.start_date, span.first),
                end_date=max(window.end_date, span.last),
            )
        sampled.append((days, CopyTarget(code, False, window, span is not None)))
    sampled.sort(key=lambda item: -item[0])
    targets = [target for _, target in sampled[:max_codes]]
    chosen = set(picked)
    candidates = sorted(
        (code for code, span in spans.items() if span.days > 1 and code not in chosen),
        key=lambda code: (spans[code].days, spans[code].last, code),
    )
    for code in _pick_evenly(candidates, max_codes - len(targets)):
        span = spans[code]
        targets.append(
            CopyTarget(code, True, QueryWindow(start_date=span.first, end_date=span.last), True)
        )
    return targets


DAY_FACT_HEADERS: Final = (
    "자리(적재일 차례)",
    "행",
    "고유 행(업무 칸)",
    "계획 줄 키",
    "가장 잘게 나눈 키",
    "그날에만 있는 키 — 계획 줄 · 잘게",
    "기준 날에만 있는 키 — 계획 줄 · 잘게",
    "두 날 모두 있는 키 가운데 행이 다른 키",
    "업무 칸은 같고 그 밖 칸만 다른 행",
    "하루 안 충돌 키",
)
_NO_COLUMNS: Final = "칸 없음"


def _known(value: int | None) -> str:
    return _NO_COLUMNS if value is None else f"{value:,}"


def day_fact_row(facts: DayFacts) -> list[str]:
    head = [
        facts.label,
        f"{facts.rows:,}",
        f"{facts.distinct:,}",
        _known(facts.plan_keys),
        _known(facts.finest_keys),
    ]
    if not facts.compared:
        return [*head, "-", "-", "-", "-", _known(facts.conflicts)]
    return [
        *head,
        f"{_known(facts.only_day_plan)} · {_known(facts.only_day_finest)}",
        f"{_known(facts.only_reference_plan)} · {_known(facts.only_reference_finest)}",
        _known(facts.changed),
        f"{facts.other_only:,}",
        _known(facts.conflicts),
    ]


def _day_rows_cell(values: Sequence[int]) -> str:
    if not values:
        return "-"
    return f"{min(values):,} · {float(np.median(values)):,.0f} · {max(values):,}"


def copy_lines(index: int, check: CopyCheck) -> list[str]:
    """코드 하나의 줄 — 머리 한 줄과 고른 날마다 한 줄의 표. 코드는 번호로만 적는다."""
    head = f"- 코드 {index} · {'여러 날 코드 더함' if check.extra else '표본'}"
    if check.failure is not None:
        return [f"{head} — {check.failure}", ""]
    summary = (
        f"{head} — 적재일 {check.load_days:,}일 · 날별 행 최소 · 중앙 · 최대 "
        + _day_rows_cell(check.day_rows)
    )
    if not check.days:
        return [f"{summary} · 여러 날이 아님", ""]
    tail = [
        f"- 코드 {index} 견주지 못한 날 — {label}: {failure}"
        for label, failure in check.failed_days
    ]
    if check.retried:
        tail.append(
            f"- 코드 {index} 첫 번이 실패해 {RETRY_PAUSE_SECONDS:g}초 뒤 다시 물어 받은 조회 "
            f"{check.retried:,}"
        )
    return [
        f"{summary} · {check.note}",
        "",
        *_table(DAY_FACT_HEADERS, [day_fact_row(facts) for facts in check.days]),
        "",
        *([*tail, ""] if tail else []),
    ]


def _summed(values: Iterable[int | None]) -> str:
    """견준 날들의 칸 합. 칸이 없는 날이 하나라도 있으면 「칸 없음」."""
    numbers = list(values)
    if any(value is None for value in numbers):
        return _NO_COLUMNS
    return f"{sum(value for value in numbers if value is not None):,}"


def copy_note(index: int, check: CopyCheck, *, basis: str = "") -> str:
    """전송용 요약의 사본 줄 — 「8-5C1 표본 적재일 · 견준 날 · 그날에만 · 기준 날에만 ·
    행이 다른 키 · 그 밖 칸만 · 하루 안 충돌」.

    그날에만 ~ 그 밖 칸만 네 칸은 견준 날마다 더한 합이고, 하루 안 충돌은 받은 날 전부(기준 날
    포함)를 더한 합이다 — 날마다 같은 꼴로 충돌하면 하루 값의 날 수 배다. 판정은 없다.

    조회가 흔들린 때만 끝에 칸이 붙는다 — 다시 물어도 못 받은 날이 있으면 「못 받음 n <첫 실패
    꼴>」(견준 날 · 합은 받은 날만), 첫 번이 실패해 다시 물어 받은 조회가 있으면 「다시 n」. `basis`
    는 넓은 창이 실패해 좁은 창으로 이어 갔을 때만 맨 끝에 붙는다(`iter_bigdataquery`).
    """
    key = f"8-5C{index}"
    kind = "더함" if check.extra else "표본"
    if check.failure is not None:
        return _note(key, f"{kind} {check.failure}", basis)
    compared = [facts for facts in check.days if facts.compared]
    shaky = [
        *(
            [f"못 받음 {len(check.failed_days):,} {check.failed_days[0][1]}"]
            if check.failed_days
            else []
        ),
        *([f"다시 {check.retried:,}"] if check.retried else []),
    ]
    if not compared and not check.failed_days:
        return _note(key, f"{kind} {check.load_days:,}일", "여러 날 아님", *shaky, basis)
    return _note(
        key,
        f"{kind} {check.load_days:,}일",
        f"{len(compared):,}",
        _summed(facts.only_day_finest for facts in compared),
        _summed(facts.only_reference_finest for facts in compared),
        _summed(facts.changed for facts in compared),
        _summed(facts.other_only for facts in compared),
        _summed(facts.conflicts for facts in check.days),
        *shaky,
        basis,
    )


def _copy_parts(
    probe: BigDataQueryProbe,
    picked: Sequence[str],
    results: dict[str, SampleResult],
    loads: CodeLoadDays | None,
    *,
    today: date,
    max_codes: int,
    max_days: int,
    notes: list[str] | None = None,
    basis: str = "",
) -> Iterator[list[str]]:
    """사본 확인을 머리와 코드마다 한 조각으로 내준다 — 끝난 코드는 바로 찍힌다."""
    notes = [] if notes is None else notes
    days = max(max_days, 2)
    title = (
        "**여러 날 적재 — 날마다 무엇이 같고 다른가** — 표본의 여러 날 코드(적재일이 많은 순)를 "
        "먼저, 모자라면 전 코드 조회의 여러 날 코드에서 고르게 채워 최대 "
        f"{max_codes}개(코드는 찍지 않는다)를, 기준 날·끝 앞날·첫 적재일·그 사이에서 최대 "
        f"{days}일을 "
        "앱과 같은 상세 SQL 로 하루씩 다시 받아 기준 날과 견준다. **판정은 내리지 않는다 — 수만 "
        "옮기고 정본 개발 에이전트가 정한다**(칸 뜻은 런북 8-5)."
    )
    if max_codes <= 0 or max_days <= 0:
        notes.append(_note("8-5C", "껐다"))
        yield [
            title,
            "",
            "- 사본 확인은 `--bdq-copy-codes 0` 또는 `--bdq-copy-days 0` 이라 껐다.",
            "",
        ]
        return
    if any(results[code].load_failure for code in picked):
        notes.append(_note("8-5C", "적재일 조회 실패"))
        yield [title, "", "- 적재일 조회가 실패해 건너뛴다.", ""]
        return
    targets = _copy_targets(picked, results, loads, max_codes=max_codes)
    if not targets:
        notes.append(_note("8-5C", "여러 날 코드 0"))
        yield [title, "", "- 여러 날 적재된 코드가 표본에도 전 코드 조회에도 없다.", ""]
        return
    yield [title, ""]
    for index, target in enumerate(targets, start=1):
        check = check_copies(
            probe,
            target.code,
            target.window,
            extra=target.extra,
            today=today,
            bounded=target.bounded,
            max_days=days,
        )
        notes.append(copy_note(index, check, basis=basis))
        yield copy_lines(index, check)


def iter_bigdataquery(
    *,
    today: date,
    sample: int = DEFAULT_SAMPLE,
    margin_days: int = DEFAULT_MARGIN_DAYS,
    max_window: bool = True,
    wide_days: int = CATALOG_MAX_DAYS,
    code_days: bool = True,
    copy_codes: int = DEFAULT_COPY_CODES,
    copy_days: int = DEFAULT_COPY_DAYS,
    probe: BigDataQueryProbe | None = None,
    notes: list[str] | None = None,
) -> Iterator[list[str]]:
    """8-5 를 조각마다 내준다 — 부르는 쪽이 조각이 끝나는 대로 찍는다.

    `notes` 에는 전송용 요약 줄(목록 · 전 코드 적재일과 그 검산 · 표본 · 사본 코드마다)을 더한다.
    """
    notes = [] if notes is None else notes
    lines = _heading("8-5", "BigDataQuery — 목록·등록일·코드·적재일·사본", "bdq")
    account = (
        "있음" if resolve_user_name() else "없음(Windows 는 없어도 된다 — 로그인 이름으로 묻는다)"
    )
    if probe is None:
        if not is_bigdataquery_package_available():
            notes.append(_note("8-5", "건너뜀 — 패키지 없음"))
            yield [
                *lines,
                "- `bigdataquery` 패키지가 없다 — 사외 PC 이거나 맨 `uv sync` 가 지웠다"
                "(4-1 의 되돌리기). "
                "이 절은 건너뛴다.",
                "",
            ]
            return
        if not (is_bigdataquery_catalog_configured() and is_bigdataquery_adapter_configured()):
            notes.append(_note("8-5", "건너뜀 — SQL 없음"))
            yield [*lines, "- 목록 또는 상세 SQL 이 설정되지 않았다 — 이 절은 건너뛴다.", ""]
            return
        try:
            probe = CompanyProbe()
        except Exception as exc:  # 패키지를 불러오다 실패
            notes.append(_note("8-5", f"패키지 {_bdq_failure(exc)}"))
            yield [*lines, f"- 패키지를 불러오지 못함 — {_bdq_failure(exc)}", ""]
            return
    # 머리말·준비 줄과 목록 표 머리는 조회 전에 내보낸다 — 첫 조회에서 멈춰도 블록 제목이 남는다.
    yield [
        *lines,
        f"- 준비 — 패키지 있음 · SQL 설정됨 · 요청자 계정(`{BDQ_USER_NAME_ENV}`) {account}",
        "",
    ]
    catalog_headers = [
        "목록 조회",
        "기간",
        "결과",
        "초",
        "목록 행(DISTINCT)",
        "코드·PLAN",
        "코드",
        f"코드·PLAN {CATALOG_BUSY_ROWS:,} 넘음",
    ]
    yield _table(catalog_headers, [])
    windows = [
        (
            f"기본(오늘−{CATALOG_DEFAULT_DAYS}일 ~ 오늘)",
            QueryWindow(start_date=today - timedelta(days=CATALOG_DEFAULT_DAYS), end_date=today),
        )
    ]
    if max_window:
        windows.append(
            (
                f"상한 {wide_days}일"
                if wide_days == CATALOG_MAX_DAYS
                else f"넓은 창 {wide_days}일",
                QueryWindow(start_date=today - timedelta(days=wide_days - 1), end_date=today),
            )
        )
    runs: list[CatalogRun] = []
    for label, window in windows:
        runs.append(_run_catalog(probe, label, window))
        yield _table(catalog_headers, [_catalog_row(runs[-1])])[2:]
    widest = next((run for run in reversed(runs) if run.frame is not None), None)
    if widest is None or widest.frame is None:
        notes.append(_note("8-5L", *(_catalog_note(run) for run in runs)))
        yield ["", "- 목록 조회가 모두 실패해 나머지는 건너뛴다.", ""]
        return
    frame = widest.frame
    distinct, invalid = _code_rule_split(frame["simulation_code"])
    # 넓은 창이 실패해 좁은 창으로 이어 가면 아래 수는 모두 좁은 창의 것이다 — 줄이 따로 옮겨져도
    # 직전 리뷰의 넓은 창 값과 견주지 않게 요약 줄마다 그 창을 적는다.
    narrowed = runs[-1] is not widest
    basis = f"기준 {widest.window.days:,}일" if narrowed else ""
    # 요약 — 「8-5L 창마다 일·행·초 · 위반 규칙 위반 코드/코드」.
    notes.append(
        _note(
            "8-5L",
            *(_catalog_note(run) for run in runs),
            f"위반 {len(invalid):,}/{len(distinct):,}",
            basis,
        )
    )
    lines = ["", f"- 아래는 `{widest.label}` 목록 기준"]
    if narrowed:
        lines.append(
            f"- `{runs[-1].label}` 목록이 실패해 전 코드 적재일 · 표본 · 사본도 "
            f"{widest.window.days:,}일 창에서 잰다 — 직전 리뷰의 넓은 창 값과 견주지 않는다"
            "(읽는 법은 런북 8-5)"
        )
    lines.extend(describe_registered_at(frame["regist_data"]))
    per_pair = (
        frame.assign(
            _code=frame["simulation_code"].astype("string").str.strip(),
            _plan=frame["plan_code"].astype("string").str.strip(),
            _at=[format_registered_at(value) for value in frame["regist_data"]],
        )
        .groupby(["_code", "_plan"], dropna=False)["_at"]
        .nunique()
    )
    if not per_pair.empty:
        lines.append(
            "- 코드·PLAN 하나의 서로 다른 등록시각 수 — "
            f"중앙 {_ratio(float(per_pair.median()))} · 최대 "
            f"{int(per_pair.max()):,} (1 보다 크면 `reg_date` 가 적재 단위 시각이다)"
        )
    lines.append(describe_codes(frame["simulation_code"]))
    lines.append("")
    yield lines

    loads: CodeLoadDays | None = None
    if code_days:
        loads = _run_code_load_days(probe, widest.window)
        notes.extend(_code_load_day_notes(loads, basis=basis))
        yield [*_table(["전 코드 적재일", "값"], _code_load_day_rows(loads)), ""]
    else:
        notes.append(_note("8-5D", "건너뜀"))
        yield ["- 전 코드 적재일 조회는 `--bdq-no-code-days` 라 건너뛰었다.", ""]

    if sample <= 0:
        notes.append(_note("8-5S", "건너뜀"))
        yield [
            "- 표본 적재일 확인과 사본 확인(전 코드 조회로 더하는 코드 포함)은 `--bdq-sample 0` "
            "이라 건너뛰었다.",
            "",
        ]
        return
    picked, results, valid, readable = _sample_codes(
        probe, frame, sample=sample, margin_days=margin_days, today=today
    )
    sampled = [results[code] for code in picked]
    measured = [r for r in sampled if r.default_rows is not None and r.wide_rows is not None]
    pairs = [
        (r.default_rows, r.wide_rows)
        for r in measured
        if r.default_rows is not None and r.wide_rows is not None
    ]
    same = sum(1 for narrow, wide in pairs if narrow == wide)
    missing = [(wide - narrow) / wide for narrow, wide in pairs if wide]
    total_wide = sum(wide for _, wide in pairs)
    total_missing = sum(wide - narrow for narrow, wide in pairs)
    detail_failures = [r.failure for r in sampled if r.failure]
    margin = max(margin_days, DETAIL_WINDOW_DAYS_BEFORE, DETAIL_WINDOW_DAYS_AFTER)

    def _seconds_spread(values: list[float]) -> str:
        if not values:
            return "-"
        return f"중앙 {_seconds(float(np.median(values)))} · 최대 {_seconds(max(values))}"

    rows: list[list[str]] = [
        [
            "표본",
            f"{len(picked):,} 코드 (규칙을 지키는 코드 {valid:,} · "
            f"등록일을 읽은 코드 {readable:,} 가운데 "
            "첫 등록일 순으로 고르게)",
        ],
        [
            "상세 조회(앱과 같은 SQL)",
            f"{len(measured):,} / {len(picked):,} 성공"
            + (f" · {detail_failures[0]}" if detail_failures else ""),
        ],
        [
            f"기본 창({_DEFAULT_WINDOW}) 행 = 넓은 창(±{margin}일) 행",
            f"{same:,} / {len(measured):,}",
        ],
        [
            "기본 창이 놓친 행",
            f"전체의 {_percent(total_missing / total_wide if total_wide else None, 2)} · "
            "코드별 최대 "
            f"{_percent(max(missing) if missing else None, 2)}",
        ],
        [
            "상세 조회 초 — 기본 창",
            _seconds_spread([cast(float, r.default_seconds) for r in measured]),
        ],
        [
            "상세 조회 초 — 넓은 창",
            _seconds_spread([cast(float, r.wide_seconds) for r in measured]),
        ],
        *_load_day_stats(sampled),
    ]
    # 요약 — 「8-5S 기본 창 행 = 넓은 창 행인 코드/잰 코드 · 기본 창이 놓친 행 %」.
    notes.append(
        _note(
            "8-5S",
            f"{same:,}/{len(measured):,}",
            _percent(total_missing / total_wide if total_wide else None, 2),
            basis,
        )
    )
    yield [*_table(["표본 적재일", "값"], rows), ""]
    yield from _copy_parts(
        probe,
        picked,
        results,
        loads,
        today=today,
        max_codes=copy_codes,
        max_days=copy_days,
        notes=notes,
        basis=basis,
    )


# ---------------------------------------------------------------------------------- 실행


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="사내 실데이터 확인(읽기 전용). 앱을 끈 뒤 돌린다 — 런북 8장."
    )
    parser.add_argument(
        "--only",
        default=",".join(DEFAULT_CHECKS),
        help=(
            f"돌릴 블록을 쉼표로({', '.join(CHECKS)}). 기본은 BigDataQuery 를 뺀 일곱 — 런북은"
            " bdq 를 부르지 않는다(꼭 필요하면 정본 개발 에이전트가 사용자에게 먼저 요청하고"
            " 사용자가 직접 돌린다)"
        ),
    )
    parser.add_argument("--database", type=Path, default=DUCKDB_PATH, help="시뮬레이션 DuckDB")
    parser.add_argument(
        "--equipment-database", type=Path, default=EQUIPMENT_DUCKDB_PATH, help="설비 DuckDB"
    )
    parser.add_argument(
        "--dataset-id",
        default=None,
        help="비우면 원천에서 온 것 가운데 리비전 1 계산이 서는 가장 최근 데이터셋(런북 8-2)",
    )
    parser.add_argument(
        "--census-all-revisions",
        action="store_true",
        help="8-10 센서스를 저장된 모든 리비전으로 본다(기본은 활성·공식버전 대상 리비전 — "
        "8-12 는 이 옵션과 상관없이 늘 모든 리비전이다)",
    )
    parser.add_argument(
        "--bdq-sample",
        type=int,
        default=DEFAULT_SAMPLE,
        help="적재일을 볼 표본 코드 수(0 이면 표본 적재일과 사본 확인을 모두 건너뛴다)",
    )
    parser.add_argument(
        "--bdq-margin-days",
        type=int,
        default=DEFAULT_MARGIN_DAYS,
        help="표본의 넓은 창 — 원천 등록일 앞뒤 며칠",
    )
    parser.add_argument(
        "--bdq-no-max-window",
        action="store_true",
        help=f"{CATALOG_MAX_DAYS}일 목록 조회를 건너뛴다(너무 오래 걸릴 때)",
    )
    parser.add_argument(
        "--bdq-wide-days",
        type=int,
        default=CATALOG_MAX_DAYS,
        help=f"넓은 목록 창의 일수(기본 {CATALOG_MAX_DAYS} — 그 창이 서버에서 실패할 때 줄인다, "
        f"{CATALOG_DEFAULT_DAYS + 2} ~ {CATALOG_MAX_DAYS})",
    )
    parser.add_argument(
        "--bdq-no-code-days",
        action="store_true",
        help="전 코드 적재일 조회(GROUP BY 한 번)를 건너뛴다",
    )
    parser.add_argument(
        "--bdq-copy-codes",
        type=int,
        default=DEFAULT_COPY_CODES,
        help="사본을 볼 여러 날 코드 수(0 이면 사본 확인을 끈다)",
    )
    parser.add_argument(
        "--bdq-copy-days",
        type=int,
        default=DEFAULT_COPY_DAYS,
        help="코드마다 다시 받을 적재일 수(끝 날 포함, 0 이면 끈다, 2 보다 작으면 2)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="같은 출력을 이 파일에도 블록마다 덧붙인다(UTF-8). 저장소 밖 경로를 준다 — 런북 8-0",
    )
    parser.add_argument(
        "--check-summary",
        type=Path,
        default=None,
        metavar="파일",
        help="DB 를 열지 않고, 손으로 옮겨 적은 전송용 요약 줄의 확인 코드·줄 안 검산·"
        "8-10 · 8-12 줄 수만 다시 셈한다(정본 개발 에이전트가 받은 리뷰 압축본에 돌린다 — "
        "런북 8-6)",
    )
    parser.add_argument(
        "--prev-summary",
        type=Path,
        default=None,
        metavar="파일",
        help="--check-summary 와 함께 — 앞 판 리뷰 압축본. `=` 로 접힌 줄을 그 판 값으로 채워 다시 "
        "셈한다(DB 를 열지 않는다)",
    )
    parser.add_argument("--today", type=date.fromisoformat, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    # 홀로 주면 압축본 확인이 아니라 DB 확인(인자 없으면 운영 DB)으로 넘어간다 — 열기 전에 멈춘다.
    if args.prev_summary is not None and args.check_summary is None:
        parser.error("--prev-summary 는 --check-summary 와 함께만 쓴다")
    if not CATALOG_DEFAULT_DAYS + 2 <= args.bdq_wide_days <= CATALOG_MAX_DAYS:
        parser.error(
            f"--bdq-wide-days 는 {CATALOG_DEFAULT_DAYS + 2} ~ {CATALOG_MAX_DAYS} 다 — "
            "넓은 창을 빼려면 --bdq-no-max-window"
        )
    return args


def _use_utf8_stdout() -> None:
    # Windows 콘솔 기본 코드페이지(cp949)는 이 출력의 기호를 못 쓴다.
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass


class _Sink:
    """조각이 끝나는 대로 화면과 `--output` 파일에 쓴다 — 중간에 멈춰도 앞 조각은 남는다."""

    def __init__(self, path: Path | None) -> None:
        self._file: TextIO | None = (
            None if path is None else path.open("w", encoding="utf-8", newline="\n")
        )

    def emit(self, text: str) -> None:
        print(text, flush=True)
        if self._file is not None:
            self._file.write(text + "\n")
            self._file.flush()

    def close(self) -> None:
        if self._file is not None:
            self._file.close()


_BLOCK_TITLES: Final[dict[str, str]] = {
    "env": "8-1",
    "legacy": "8-2",
    "reqb": "8-3",
    "equipment": "8-4",
    "bdq": "8-5",
    "census": "8-10",
    "grid": "8-11",
    "blank": "8-12",
}


def _block_parts(
    name: str,
    session: Session,
    args: argparse.Namespace,
    *,
    now: datetime,
    today: date,
    probe: BigDataQueryProbe | None,
) -> Iterator[list[str]]:
    if name == "env":
        yield check_env(session, now=now)
    elif name == "legacy":
        yield check_legacy(session)
    elif name == "reqb":
        yield check_reqb(session)
    elif name == "equipment":
        yield check_equipment(session)
    elif name == "census":
        yield from iter_census(session, all_revisions=args.census_all_revisions)
    elif name == "grid":
        yield check_grid_sizes(session)
    elif name == "blank":
        yield check_blank_stops(session)
    else:
        yield from iter_bigdataquery(
            today=today,
            sample=args.bdq_sample,
            margin_days=args.bdq_margin_days,
            max_window=not args.bdq_no_max_window,
            wide_days=args.bdq_wide_days,
            code_days=not args.bdq_no_code_days,
            copy_codes=args.bdq_copy_codes,
            copy_days=args.bdq_copy_days,
            probe=probe,
            notes=session.notes,
        )


SUMMARY_HEADING: Final = "### 전송용 요약 (`inspect_real_data_checks.py` — 범례 런북 8-6)"
_INTERRUPTED: Final = "(중단 — 여기까지)"


def summary_lines(notes: Sequence[str], *, interrupted: bool = False) -> list[str]:
    """돌린 블록이 모은 줄을 한 절로 — 블록 출력 뒤에 따로 찍는다. 줄마다 끝에 확인 코드를 단다.

    머리 아래 줄만 옮겨 적는 몫이다 — 읽는 법은 런북 8-6 범례 한 곳에 둔다(요약에 안내문을 두면 옮겨
    적을 줄로 잘못 읽힌다). 멈춘 실행(`Ctrl+C`)이면 머리 바로 아래에 「(중단 — 여기까지)」 를 둔다.
    """
    lines = [SUMMARY_HEADING, ""]
    if interrupted:
        lines.append(_INTERRUPTED)
    lines.extend(f"{note} #{summary_code(_summary_body(note))}" for note in notes)
    return [*lines, ""]


# 옮겨 적은 8-10 — 머리의 `0 아님 k/n` 과 `합 S`, 아래 수 줄(`8-10 C<번호> <수>` — 꼴을 나눠 센
# 줄은 뒤에 `= 이름 수 + 이름 수` 가 붙고 그 식은 줄 안 검산이 본다). 칸 가름은 `_CELL_SEP` 꼴이면
# 된다(손으로 옮기며 가운뎃점을 바꿔 쓴 줄).
_CENSUS_HEAD: Final = re.compile(
    rf"^8-10\s+\S+\s+[\d,]+{_CELL_SEP}0\s*아님\s*(?P<k>\d+)\s*/\s*\d+.*{_CELL_SEP}"
    r"합\s*(?P<sum>[\d,]+)"
)
_CENSUS_ALL_ZERO: Final = re.compile(rf"^8-10\s+\S+\s+[\d,]+{_CELL_SEP}모두\s*0\b")
_CENSUS_ITEM: Final = re.compile(r"^8-10\s+C\s*\d+\s+(?P<count>[\d,]+)\s*(?:=.*)?$")
# 옮겨 적은 8-12 — 머리의 `걸림 m`(걸림이 재는 상한을 넘으면 `잰 k`)만큼 `8-12K` 줄이 있고, 자세히
# 잰 리비전(`8-12K` 에 `쓰는키` 칸이 있다)은 다섯 키가 다 있어야 한다. 까닭만 적은 `8-12K`(`됨` ·
# 다른 꼴 · `실패`)는 그 줄뿐이다.
_BLANK_HEAD: Final = re.compile(
    rf"^8-12\s+\S+\s+[\d,]+{_CELL_SEP}걸림\s*(?P<found>[\d,]+)"
    rf"(?:{_CELL_SEP}잰\s*(?P<measured>[\d,]+))?\s*$"
)
_BLANK_ITEM: Final = re.compile(
    r"^8-12(?P<key>[KDRSL])\s+S\s*(?P<scenario>\d+)\s*r\s*(?P<revision>\d+)(?P<rest>.*)$"
)
_BLANK_MEASURED_CELL: Final = re.compile(r"쓰는\s*키")
_BLANK_LINE_KEYS: Final = "KDRSL"


@dataclass
class _BlankGroup:
    """옮겨 적은 8-12 머리 하나와 그 아래 줄."""

    number: int
    expected: int
    stops: int = 0
    measured: set[str] = field(default_factory=set)
    keys: dict[str, set[str]] = field(default_factory=dict)

    def add(self, item: re.Match[str]) -> None:
        label = f"S{item.group('scenario')} r{item.group('revision')}"
        self.keys.setdefault(label, set()).add(item.group("key"))
        if item.group("key") == "K":
            self.stops += 1
            if _BLANK_MEASURED_CELL.search(item.group("rest")):
                self.measured.add(label)

    def problems(self) -> list[str]:
        found = []
        if self.stops != self.expected:
            found.append(
                f"줄 {self.number} — 8-12 머리(잰 리비전 {self.expected:,})와 아래 8-12K 줄"
                f"({self.stops:,}줄)이 다르다 — 줄이 빠졌거나 겹쳤다"
            )
        for label, keys in self.keys.items():
            wanted = _BLANK_LINE_KEYS if label in self.measured or "K" not in keys else "K"
            missing = [f"8-12{key}" for key in wanted if key not in keys]
            if missing:
                found.append(
                    f"줄 {self.number} — 8-12 {label} 아래 {' · '.join(missing)} 줄이 없다 "
                    "— 줄이 빠졌다"
                )
        return found


def _numbers(text: str) -> list[float]:
    return [float(number) for number in _SUMMARY_NUMBER.findall(text.replace(",", ""))]


# 항 끝에 붙인 괄호 덧말(`안함 0 (다른 칸 2)`) — 손으로 쓴 줄이 마지막 항 뒤에 `;` 없이 붙인다.
_TRAILING_ASIDE: Final = re.compile(r"(?:\s*\([^()]*\))+\s*$")
# `=+` · `+=` — 손으로 ` + ` 를 치다 `=` 를 함께 친 꼴(사내 리뷰 202610231430 ·
# `B 11 = 기록 11 =+ …`).
_STRAY_PLUS: Final = re.compile(r"=\s*\+|\+\s*=")
# 항 가름 — 띄어쓰기가 빠진 `3+ x` · `3 +x` 도 가름이다(`+` 는 식 칸 안에서 더하기로만 쓴다).
_PLUS: Final = re.compile(r"\s*\+\s*")


def _without_aside(text: str) -> str:
    """끝의 괄호 덧말을 뗀 글 — 떼면 수가 남지 않으면(`(12)` 처럼 수가 괄호에만 있으면) 그대로."""
    bare = _TRAILING_ASIDE.sub("", text)
    return bare if bare != text and _numbers(bare) else text


def _plus_parts(text: str) -> list[str]:
    """식 오른쪽을 `+` 로 가른 항(빈 항은 뺀다)."""
    return [part for part in _PLUS.split(text) if part.strip()]


def _term_value(text: str) -> float | None:
    """항의 값 — 끝의 괄호 덧말을 뗀 뒤 마지막 수. 수가 없으면 None."""
    numbers = _numbers(_without_aside(text))
    return numbers[-1] if numbers else None


@dataclass(frozen=True)
class EquationCheck:
    """줄 안 `합 = 항 + 항` 식 하나 — 서는지와, 서지만 손 전사 꼴이 다르면 그 까닭(`form`)."""

    holds: bool
    form: str | None = None


_FORM_MISSING_PLUS: Final = "항 사이 ` + ` 가 빠진 것으로 읽으면 수가 맞다"
_FORM_STRAY_PLUS: Final = "`=+` 를 ` + ` 로 읽으면 수가 맞다"
_FORM_UNREAD: Final = "`=+` 가 있어 식으로 읽지 못했다 — 눈으로 셈한다"


def _split_reading_holds(total: float, parts: Sequence[str]) -> bool:
    """항마다 든 수를 모두 따로 더하면 합이 서는가(항 사이 ` + ` 가 빠진 꼴 — `확정 70 완료 0`)."""
    split = [number for part in parts for number in _numbers(_without_aside(part))]
    return len(split) > len(parts) and math.isclose(total, sum(split))


def _equation(cell: str, *, coded: bool) -> EquationCheck | None:
    """칸 하나의 식. 식이 아니거나 수가 아닌 칸(실패 등)이면 None.

    손으로 쓴 줄(`coded=False`)은 항이 둘 이상인 식만 셈한다 — `8장 = <stamp> …` 처럼 띄어 쓴
    접은 줄을 식으로 읽지 않게. 항 하나짜리는 항 사이 ` + ` 가 빠진 꼴(`이 층 486 = 표 342
    묶음 넘침 144`)로 읽어 수가 맞을 때만 꼴로 알린다(틀려도 맞지 않는다고 하지 않는다 — 식이 아닐
    수 있다).
    """
    if " = " not in cell:
        return EquationCheck(holds=True, form=_FORM_UNREAD) if _STRAY_PLUS.search(cell) else None
    left, right = cell.split(" = ", 1)
    stray = _STRAY_PLUS.search(right) is not None
    right = _STRAY_PLUS.sub("+", right)
    # 끝 괄호 덧말은 칸 전체에서 먼저 뗀다 — 덧말 안의 `+` 가 항을 가르지 않게. 떼면 수 없는 항이
    # 생기면(`미기록 (3)` 처럼 그 항의 수가 괄호에만 있으면) 떼지 않는다 — 그 수가 항의 값이다.
    bare = _plus_parts(_TRAILING_ASIDE.sub("", right))
    parts = bare if bare and all(_numbers(part) for part in bare) else _plus_parts(right)
    total = _term_value(left)
    terms = [_term_value(part) for part in parts]
    if total is None or not parts or any(term is None for term in terms):
        return EquationCheck(holds=True, form=_FORM_UNREAD) if stray else None
    if not coded and len(parts) < 2 and not stray:
        if _split_reading_holds(total, parts):
            return EquationCheck(holds=True, form=_FORM_MISSING_PLUS)
        return None
    if math.isclose(total, sum(cast(float, term) for term in terms)):
        return EquationCheck(holds=True, form=_FORM_STRAY_PLUS if stray else None)
    if _split_reading_holds(total, parts):
        return EquationCheck(holds=True, form=_FORM_MISSING_PLUS)
    return EquationCheck(holds=False)


def _equations(body: str, *, coded: bool = True) -> Iterator[EquationCheck]:
    """줄 안의 `합 = 항 + 항` 식마다 — 칸(` · ` — 손으로 옮긴 줄은 `;` · `, ` 도)마다 본다."""
    for cell in _CELL_SPLIT.split(body):
        checked = _equation(cell, coded=coded)
        if checked is not None:
            yield checked


@dataclass(frozen=True)
class TranscriptCheck:
    """압축본 다시 셈 — `problems` 는 맞지 않는 것(다시 옮겨 달라고 할 줄), `forms` 는 수는 맞는데
    손 전사 꼴이 다른 줄(다시 청하지 않는다 — 바로잡은 사본에서 가름만 고친다)."""

    problems: list[str]
    forms: list[str]


# 접힌 줄 — 정보 · 안전 줄은 앞 리뷰 압축본에 값으로 있던 것과 같으면 `=` 로 접어 옮긴다
# (2026-12-12 보드 답 fold-rule (가)). 판정 줄과 열린 물음 줄은 늘 값이다. 접는 꼴은 둘이다 — 모은
# 줄 `8장 =<stamp> <키> <키> …` 와 한 줄 `<키> =`(`8-4 =` · `8-10 C11 =`). `--prev-summary` 를 주면
# 접힌 키를 앞 판의 같은 키 줄로 채워 다시 센다.
REGISTRY_PATH: Final = PROJECT_ROOT / "docs" / "reference" / "review_lines.json"
FOLD_VALUE: Final = "value"
FOLD_SAME: Final = "same"
# 등록부 항목에 `fold` 칸이 없을 때 늘 값으로 받는 판정 줄 — 기존 결과 대조의 판정 둘(부하량 ·
# 소요대수 — 등록부도 둘 다 value). 물음(open) 항목의 키도 늘 값이다. 나머지는 접어도 된다.
JUDGMENT_KEYS: Final = frozenset({"8-2L", "8-2R"})
# 모은 줄의 키 — 8-10 수 줄은 한 줄 꼴처럼 `8-10 C11` 로 띄어 적어도 `8-10C11` 로 읽는다.
_FOLD_TOKEN: Final = re.compile(r"8-\d+[A-Za-z]?\d*(?:\s+C\s*\d+(?![\w-]))?")
_FOLDED_MANY: Final = re.compile(r"^8장\s*=\s*(?P<stamp>\d{12})?(?:\s+(?P<keys>8-.*))?$")
_FOLDED_ONE: Final = re.compile(
    r"^(?P<key>8-\d+[A-Za-z]?\d*)(?:\s+(?P<sub>C\s*\d+))?\s*=\s*(?P<stamp>\d{12})?\s*$"
)
_LINE_KEY: Final = re.compile(r"^(?P<key>8-\d+[A-Za-z]?\d*)(?:\s+(?P<sub>C\s*\d+)(?=\s|$))?")
_REVIEW_STAMP: Final = re.compile(r"^(?P<stamp>\d{12})(?:\s|$)")


def _item_fold(item: Mapping[str, object], base: str) -> str:
    """등록부 항목 하나의 접기 갈래 — `fold` 칸이 정본이고, 없으면 물음 · 판정 키만 늘 값."""
    declared = item.get("fold")
    if declared in (FOLD_VALUE, FOLD_SAME):
        return str(declared)
    if item.get("kind") == "open" or base in JUDGMENT_KEYS:
        return FOLD_VALUE
    return FOLD_SAME


def fold_classes(registry: Mapping[str, object]) -> dict[str, str]:
    """등록부(`docs/reference/review_lines.json`)에서 8장 요약 키마다 접기 갈래(`value` · `same`).

    키는 `summary:<키>[#칸]` 의 `<키>` 다 — 한 줄에 걸린 항목(칸 몫 포함) 가운데 하나라도 늘 값이면
    그 줄은 늘 값이다(`8-4` 의 `M` · `D` 칸이 물음이면 `8-4` 줄 전체).
    """
    classes: dict[str, str] = {}
    items = registry.get("items")
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        for key in item.get("keys", []):
            if not isinstance(key, str) or not key.startswith("summary:"):
                continue
            base = key.removeprefix("summary:").split("#", 1)[0]
            if classes.get(base) != FOLD_VALUE:
                classes[base] = _item_fold(item, base)
    return classes


@lru_cache(maxsize=1)
def registry_fold_classes() -> dict[str, str] | None:
    """저장소 등록부의 접기 갈래 — 읽지 못하면 None(판정 키만 늘 값으로 본다)."""
    try:
        registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return fold_classes(registry) if isinstance(registry, dict) else None


def fold_class(key: str, classes: Mapping[str, str] | None) -> str:
    """요약 키 하나의 접기 갈래 — 등록부에 없는 키는 판정 키만 늘 값이다."""
    if classes is not None and key in classes:
        return classes[key]
    return FOLD_VALUE if key in JUDGMENT_KEYS else FOLD_SAME


def _line_key(body: str) -> str | None:
    """요약 줄의 키 — 8-10 수 줄은 `8-10C11` 처럼 C 번호까지(등록부 키와 같은 꼴)."""
    found = _LINE_KEY.match(body)
    if found is None:
        return None
    sub = found.group("sub")
    return found.group("key") + ("" if sub is None else re.sub(r"\s+", "", sub))


def _folded(body: str) -> tuple[list[str], str | None] | None:
    """접힌 줄이면 (키들, 적은 stamp), 아니면 None."""
    one = _FOLDED_ONE.match(body)
    if one is not None:
        sub = one.group("sub")
        key = one.group("key") + ("" if sub is None else re.sub(r"\s+", "", sub))
        return [key], one.group("stamp")
    many = _FOLDED_MANY.match(body)
    if many is None:
        return None
    keys = [re.sub(r"\s+", "", key) for key in _FOLD_TOKEN.findall(many.group("keys") or "")]
    return keys, many.group("stamp")


@dataclass(frozen=True)
class PreviousSummary:
    """앞 판 압축본 — 값으로 옮겨 온 요약 줄(확인 코드가 있는 줄)을 키마다, 그 판 stamp."""

    lines: dict[str, list[str]]
    stamp: str | None


def previous_summary(lines: Iterable[str]) -> PreviousSummary:
    """앞 판 압축본에서 키마다 값 줄을 모은다 — 그 판에서도 접혔던 줄은 값이 없는 것으로 본다."""
    found: dict[str, list[str]] = {}
    stamp: str | None = None
    for raw in lines:
        text = _summary_body(raw)
        head = _REVIEW_STAMP.match(text)
        if stamp is None and head is not None:
            stamp = head.group("stamp")
        if _SUMMARY_CODE.match(text) is None:
            continue
        key = _line_key(text)
        if key is not None:
            found.setdefault(key, []).append(text)
    return PreviousSummary(lines=found, stamp=stamp)


def _expand_folds(
    lines: Iterable[str],
    previous: PreviousSummary | None,
    classes: Mapping[str, str] | None,
    problems: list[str],
) -> Iterator[tuple[int, str]]:
    """(줄 번호, 줄) — 접힌 줄은 앞 판의 같은 키 줄로 채워 그 줄 번호로 내준다.

    늘 값 줄(판정 · 열린 물음)이 접혔거나, 앞 판에 값으로 없던 키가 접혔거나, 적은 stamp 가 앞 판과
    다르면 맞지 않는 것이다. 늘 값 키는 앞 판 값으로 채우지 않는다(이 판의 값이 없다). 앞 판을
    받지 않았으면 채우지 않고 늘 값 줄만 본다.
    """
    for number, raw in enumerate(lines, start=1):
        folded = _folded(_summary_body(raw))
        if folded is None:
            yield number, raw
            continue
        keys, stamp = folded
        if not keys:
            problems.append(f"줄 {number} — `=` 로 접은 줄인데 키가 없다")
            continue
        values = [key for key in keys if fold_class(key, classes) == FOLD_VALUE]
        for key in values:
            problems.append(
                f"줄 {number} — 늘 값으로 옮기는 줄(판정 · 열린 물음)을 `=` 로 접었다: `{key}`"
            )
        if previous is None:
            continue
        if stamp is not None and previous.stamp is not None and stamp != previous.stamp:
            problems.append(f"줄 {number} — 접은 줄의 stamp 가 앞 판 압축본의 stamp 와 다르다")
        for key in keys:
            if key in values:
                continue
            filled = previous.lines.get(key)
            if not filled:
                problems.append(
                    f"줄 {number} — 앞 판 압축본에 값으로 없던 줄을 `=` 로 접었다: `{key}`"
                )
                continue
            for text in filled:
                yield number, text


def review_transcript(
    lines: Iterable[str],
    *,
    previous: PreviousSummary | None = None,
    classes: Mapping[str, str] | None = None,
) -> TranscriptCheck:
    """손으로 옮겨 적은 리뷰 압축본을 다시 셈한다.

    다섯을 본다. 줄 끝 확인 코드(`#NN`)가 그 줄의 수로 다시 셈한 것과 같은지, 요약 키(`8-…`)로
    시작하는 줄에 확인 코드가 있는지, 줄 안 `합 = 항 + 항` 식이 서는지(손으로 쓴 줄 — 판정 · B ·
    A · 7장요청 같은 것 — 도 항이 둘 이상인 식은 본다), 8-10 머리의 `0 아님 k` · `합 S` 가 그
    아래(다음 8-10 머리 전까지) 수 줄의 개수 · 합과 같은지, 8-12 머리의 `걸림`(또는 `잰`)이 그 아래
    `8-12K` 줄 수와 같고 자세히 잰 리비전마다 다섯 키가 있는지. 8-10 · 8-12 는 머리마다 따로
    센다 — 요약이 둘 이상 든 파일(다시 돌린 블록을 함께 붙인 리뷰 전문 같은 것)도 본다. 멈춘
    실행(`_INTERRUPTED`)은 8-12 머리까지만 찍고 끝날 수 있어 8-12 줄 수를 보지 않는다. 줄 앞의
    목록 표지는 떼고 보고, 칸 가름은 ` · ` 대신 `;` · `, ` 로 바꿔 쓴 것도 같은 칸으로 읽는다.

    손 전사 꼴은 맞지 않는 것으로 세지 않고 `forms` 에 둔다 — 띄어쓰기 빠진 `3+ x` 는 그대로 읽고,
    마지막 항 뒤 괄호 덧말(`안함 0 (다른 칸 2)`)은 떼고 읽는다. 항 사이 ` + ` 가 빠진 식(`확정 70
    완료 0`) · `=+` 로 친 식은 그렇게 읽어 수가 맞으면 꼴이다. 글자 없는 키로 시작하지만 스크립트가
    찍는 꼴이 아닌 줄(`8-2 CS …` 메모)은 확인 코드를 요구하지 않고 꼴로 알린다.

    `=` 로 접힌 줄(`8장 =<stamp> <키> …` · `<키> =`)은 늘 값 줄(판정 · 열린 물음 — 등록부
    `fold`)이면 맞지 않는 것이다. 앞 판 압축본(`previous`)을 주면 접힌 키를 그 판의 같은 키 줄로
    채워 위 다섯을 그대로 다시 세고, 앞 판에 값으로 없던 키가 접혔으면 맞지 않는 것이다. `classes`
    를 주지 않으면 저장소 등록부를 읽는다.
    """
    problems: list[str] = []
    forms: list[str] = []
    groups: list[tuple[int, int, int, list[int]]] = []
    blank_groups: list[_BlankGroup] = []
    interrupted = False
    if classes is None:
        classes = registry_fold_classes()
    entries = list(_expand_folds(lines, previous, classes, problems))
    for number, raw in entries:
        interrupted = interrupted or _INTERRUPTED in raw
        text = _summary_body(raw)
        coded = _SUMMARY_CODE.match(text)
        body = text if coded is None else coded.group("body")
        if coded is None:
            if _SUMMARY_KEY.match(text):
                if _BARE_KEY.match(text) and not _BARE_KEY_SHAPE.match(text):
                    forms.append(
                        f"줄 {number} — `8-` 키로 시작하지만 요약 줄 꼴이 아니라 메모로 읽었다"
                        "(확인 코드를 보지 않는다 — 메모는 `8장 메모` 로 시작한다)"
                    )
                else:
                    problems.append(f"줄 {number} — 8장 요약 줄인데 확인 코드(`#NN`)가 없다")
        elif summary_code(body) != coded.group("code"):
            problems.append(f"줄 {number} — 확인 코드가 맞지 않는다(그 줄의 수를 다시 본다)")
        checks = list(_equations(body, coded=coded is not None))
        if not all(checked.holds for checked in checks):
            problems.append(f"줄 {number} — 줄 안 검산 식이 서지 않는다")
        forms.extend(
            f"줄 {number} — 줄 안 식: {form}"
            for form in dict.fromkeys(checked.form for checked in checks if checked.form)
        )
        head = _CENSUS_HEAD.match(body)
        if head is not None:
            groups.append(
                (number, int(head.group("k")), int(head.group("sum").replace(",", "")), [])
            )
        elif _CENSUS_ALL_ZERO.match(body):
            groups.append((number, 0, 0, []))
        blank_head = _BLANK_HEAD.match(body)
        if blank_head is not None:
            expected = blank_head.group("measured") or blank_head.group("found")
            blank_groups.append(_BlankGroup(number, int(expected.replace(",", ""))))
        blank_item = _BLANK_ITEM.match(body)
        if blank_item is not None:
            if blank_groups:
                blank_groups[-1].add(blank_item)
            else:
                problems.append(f"줄 {number} — 8-12 줄인데 위에 8-12 머리 줄이 없다")
        item = _CENSUS_ITEM.match(body)
        # 머리 없는 수 줄은 이 판의 꼴이다 — 8-10 은 `C11` 한 줄로 접었다(줄 안 식이 선다).
        if item is not None and groups:
            groups[-1][3].append(int(item.group("count").replace(",", "")))
    for number, listed, total, items in groups:
        if len(items) != listed or sum(items) != total:
            problems.append(
                f"줄 {number} — 8-10 머리(0 아님 {listed} · 합 {total:,})와 아래 수 줄"
                f"({len(items)}줄 · 합 {sum(items):,})이 다르다 — 줄이 빠졌거나 겹쳤다"
            )
    if not interrupted:
        for group in blank_groups:
            problems.extend(group.problems())
    return TranscriptCheck(problems=problems, forms=forms)


def check_transcript(lines: Iterable[str], *, previous: PreviousSummary | None = None) -> list[str]:
    """`review_transcript` 의 맞지 않는 것만 — 비면 다 맞다(손 전사 꼴은 세지 않는다)."""
    return review_transcript(lines, previous=previous).problems


def _read_lines(path: Path) -> list[str] | None:
    try:
        return path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        print(f"파일을 읽지 못함 — {_failure(exc)}")
        return None


def _check_summary(path: Path, previous_path: Path | None = None) -> int:
    """`--check-summary` — 받은 리뷰 압축본 파일을 다시 셈해 맞지 않는 줄 번호만 찍는다.

    값은 찍지 않는다. 맞지 않는 줄이 있거나 확인 코드가 있는 줄이 하나도 없으면 1 이다. 수는
    맞는데 손 전사 꼴만 다른 줄은 첫 줄 끝에 `꼴 n` 을 달고 맞지 않는 것 뒤에 `(꼴)` 로 찍는다 —
    종료 코드에 들지 않는다. `--prev-summary` 로 앞 판 압축본을 주면 `=` 로 접힌 줄을 그 판 값으로
    채워 함께 센다 — 확인 코드가 있는 줄 수에 채운 줄도 들고 그 수를 괄호로 단다. 앞 판 없이 접힌
    줄이 있으면 그 줄 수를 `접힌 줄 n 못 셈` 으로 달아 다 센 것처럼 보이지 않게 한다(종료 코드는
    그대로).
    """
    lines = _read_lines(path)
    if lines is None:
        return 2
    previous = None
    if previous_path is not None:
        before = _read_lines(previous_path)
        if before is None:
            return 2
        previous = previous_summary(before)
    folded = {n for n, line in enumerate(lines, start=1) if _folded(_summary_body(line))}
    filled = list(_expand_folds(lines, previous, registry_fold_classes(), []))
    coded = sum(1 for _, line in filled if _SUMMARY_CODE.match(_summary_body(line)))
    borrowed = sum(1 for number, _ in filled if number in folded)
    checked = review_transcript(lines, previous=previous)
    forms = f" · 꼴 {len(checked.forms):,}" if checked.forms else ""
    took = f"(앞 판에서 채움 {borrowed:,})" if borrowed else ""
    unread = ""
    if folded and previous is None:
        unread = f" · 접힌 줄 {len(folded):,} 못 셈(--prev-summary 없음)"
    print(
        f"확인 코드가 있는 줄 {coded:,}{took}{unread} · 맞지 않는 것 "
        f"{len(checked.problems):,}{forms}"
    )
    for problem in checked.problems:
        print(f"- {problem}")
    for form in checked.forms:
        print(f"- (꼴) {form}")
    return 1 if checked.problems or not coded else 0


_HEADER: Final = (
    "<!-- inspect_real_data_checks.py — 아래 블록을 리뷰 문서 "
    "「실데이터 확인」 절에 그대로 붙인다 -->\n"
)


def main(argv: Sequence[str] | None = None, *, probe: BigDataQueryProbe | None = None) -> int:
    _use_utf8_stdout()
    args = parse_args(argv)
    if args.check_summary is not None:
        previous = None if args.prev_summary is None else Path(args.prev_summary)
        return _check_summary(Path(args.check_summary), previous)
    # `--output` 은 먼저 비우고 머리 한 줄부터 쓴다 — 일찍 끝나는 길(블록 이름 틀림·DB 잠김)에서도
    # 지난 실행의 파일이 새것처럼 남지 않는다.
    sink = _Sink(None if args.output is None else Path(args.output))
    try:
        sink.emit(_HEADER)
        return _run(args, sink, probe=probe)
    finally:
        sink.close()


def _opens_app_database(session: Session, *, simulation: bool, equipment: bool) -> bool:
    """고른 블록이 앱이 여는 운영 DB 자리를 여는가. 사본만 열면 사용자 앱과 겹치지 않는다.

    판정은 `settings.is_operational_database_place` 다 — 같은 파일(하드링크·긴 경로 접두 포함)·운영
    `data/` 아래·git 저장소 안이면 운영으로 보고 앱 프로세스를 먼저 본다.
    """
    operational = (DUCKDB_PATH, EQUIPMENT_DUCKDB_PATH)
    targets = []
    if simulation:
        targets.append(session.simulation_path)
    if equipment:
        targets.append(session.equipment_path)
    return any(is_operational_database_place(path, operational) for path in targets)


def _run(args: argparse.Namespace, sink: _Sink, *, probe: BigDataQueryProbe | None) -> int:
    selected = [name.strip() for name in str(args.only).split(",") if name.strip()]
    unknown = [name for name in selected if name not in CHECKS]
    if unknown or not selected:
        sink.emit(f"모르는 블록: {unknown or '(없음)'} — 고를 수 있는 것: {', '.join(CHECKS)}")
        return 2
    now = datetime.now()
    today = args.today or now.date()
    session = Session(
        simulation_path=Path(args.database),
        equipment_path=Path(args.equipment_database),
        dataset_id=args.dataset_id,
    )
    needs_simulation = any(
        name in selected for name in ("env", "legacy", "reqb", "census", "grid", "blank")
    )
    needs_equipment = any(name in selected for name in ("env", "equipment", "census"))
    if _opens_app_database(session, simulation=needs_simulation, equipment=needs_equipment):
        # 앱은 rerun 동안만 DB 를 쥔다(`pinned_connections`) — 쉬는 앱은 아래 잠금 확인을 지나치고,
        # 그동안 이 연결이 사용자 앱의 rerun 을 막는다. 판정은 화면 확인 스크립트와 같은 것을 쓴다.
        from check_deploy_screens import running_app_count

        running = running_app_count()
        if running:
            sink.emit(_APP_RUNNING_MESSAGE)
            return 1
        if running is None:
            sink.emit(_SCAN_FAILED_NOTE)
        # 새 진입(`run_web_server.py` — 바꾼 뒤의 새 화면)도 사용자 앱이다 — 같은 함수로 센다.
        # 살피지 못한 줄은 한 번만 찍는다.
        from check_deploy_screens import running_web_app_count

        web_running = running_web_app_count()
        if web_running:
            sink.emit(_APP_RUNNING_MESSAGE)
            return 1
        if web_running is None and running is not None:
            sink.emit(_SCAN_FAILED_NOTE)
    if needs_simulation:
        session.simulation, session.simulation_failure, locked = _open_read_only(
            session.simulation_path
        )
        session.locked |= locked
    if needs_equipment:
        session.equipment, session.equipment_failure, locked = _open_read_only(
            session.equipment_path
        )
        session.locked |= locked
    if session.locked:
        session.close()
        sink.emit(_LOCK_MESSAGE)
        return 1
    if session.simulation is not None and _before_custom(session.simulation):
        sink.emit(_before_custom_line(session.simulation))
    elif session.simulation is not None:
        route_line = _route_exception_line(session)
        if route_line is not None:
            sink.emit(route_line)
    interrupted = False
    try:
        for name in CHECKS:
            if name not in selected:
                continue
            title = _BLOCK_TITLES[name]
            try:
                for part in _block_parts(name, session, args, now=now, today=today, probe=probe):
                    sink.emit("\n".join(part))
            except KeyboardInterrupt:
                # 열린 표에 붙지 않게 빈 줄을 먼저 둔다. 멈춤은 요약을 찍은 뒤 그대로 밖으로 보낸다.
                interrupted = True
                sink.emit(f"\n- `{title}` 블록이 멈췄다 — 중단(KeyboardInterrupt)\n")
                session.notes.append(_note(title, "멈춤 중단"))
                raise
            except Exception as exc:  # 한 블록이 멈춰도 다음 블록은 잰다. 문구는 찍지 않는다
                sink.emit(f"\n- `{title}` 블록이 멈췄다 — {_failure(exc)}\n")
                session.notes.append(_note(title, f"멈춤 {_failure(exc)}"))
    finally:
        session.close()
        # 멈춘 실행(`Ctrl+C`)도 잰 데까지의 요약을 남긴다 — 사외로 가는 것은 이 요약뿐이다. 시간
        # 제한으로 프로세스가 죽으면 여기도 닿지 않는다(런북 8-0 — 그때는 멈춘 블록 이름만 옮긴다).
        sink.emit("\n".join(summary_lines(session.notes, interrupted=interrupted)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
