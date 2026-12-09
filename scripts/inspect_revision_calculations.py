# Purpose: 저장된 모든 리비전의 Capa 계산을 읽기 전용으로 다시 돌려 상태와 개수만 찍는다.

"""전 리비전 계산 집계 — 사내 런북 6-3(실 DB 사본 확인)이 부른다.

사내가 배포 `202610120655` 뒤 실 DB 사본으로 손수 잰 「전 리비전 54 계산: 멈춤 1 ·
원천 등록 44 · 복제 4 · 연도 이동 3 · 공식버전 정상 · 확보율 오류 0」을 배포마다 같은
꼴로 다시 잴 수 있게 스크립트로 둔다(그 리뷰 3장 요청). 리뷰 문서에 **그대로 붙이는
Markdown 블록**을 찍는다.

    uv run --no-sync python scripts/inspect_revision_calculations.py \\
        --database <DB 사본> --output <저장소 밖 파일>

**리비전마다 하는 일.** 앱이 리비전을 읽는 길(`repository._load_reference_frame` —
리비전 표 14장은 `rev_data`, 데이터셋 표 둘은 `ref_data`)로 16표를 읽어, 앱의 전체
기간 계산과 같은 차례로 돌린다 — 대당 Capa(`calculate_unit_capacity`) → 소요대수
(`calculate_required_equipment`) → 확보율(`calculate_securement_rate`, `RQ_EQP_AVBL`
÷ 소요대수). 경로 키가 없는 옛 리비전은 앱이 불러오기를 막으므로
(`revision_compatibility`) 계산하지 않고 「불러오기 막힘」으로 센다.

**0039 전 사본.** 사본의 마이그레이션 최고 번호가 `0039`(CUSTOM 칸) 전이면 CUSTOM 키 표에 칸이
없다. 이 스크립트는 마이그레이션하지 않으므로 그 표를 0039 와 같은 뜻 — 모든 행이 빈 값 표지 —
으로 채워 읽고(`revision_compatibility.custom_blank_filled`) 머리에 `사본 0039 전` 한 줄을 찍는다.
0039 뒤 사본은 채우지 않는다 — 칸이 없으면 계산이 그대로 멈춰 드러난다.

**부하 예외 선언.** 앱은 지금 선언(`0040` 판 이력의 마지막 줄)을 모든 리비전에 건다(AGENTS 6장
「공정별 부하 산출 예외」). 이 스크립트도 사본에서 그 판을 한 번 읽어(`read_route_load_exceptions` —
같은 `read_only` 연결) 모든 리비전의 소요대수에 넘긴다. 선언이 있으면 머리에 판 · 공정 수 한
줄(이름은 찍지 않는다)을 찍는다. 선언 표가 없는 사본(0039 뒤 · 0040 전)은 빈 선언으로 셈하고 머리에
`사본 0040 전` 한 줄을 찍는다 — 0039 전 사본은 `사본 0039 전` 줄이 그 사실까지 말한다. 공식버전 줄
바로 뒤에는 최신 공식 리비전 하나를 선언 켬 · 끔으로 셈해 견준 한 줄(`- 부하 예외 — 선언 n · 바뀐 줄
m · 그밖 다른키 k · HOME Wafer 다른달 h`, 선언이 없으면 `선언 없음`)을 찍는다. 끔 계산은 선언이 그
리비전의 WF 경로에 닿을 때만 돈다. HOME Wafer 계획은 선언을 받지 않는 길이라 그 칸은 지금 코드에서
늘 0 이다(그 길이 바뀌면 드러난다).

소요대수까지 서면 **저장·발행 검사가 그다음에 보는 Density 환산**도 돌린다
(`capacity_gate.density_error` — HOME 의 `RQ_PKG_PLAN` × `RQ_CHIP_EQ` 를 조회기간이 아닌
시나리오 전체 기간으로, EDP 계획까지). 대당 Capa·소요대수는 `구분_EQ` 를 쓰지 않아 `계산` 이
`됨` 인 리비전도 여기서 멈출 수 있고, 멈추면 그 리비전은 저장할 때 경고가 붙고 공식버전으로
지정할 수 없다. 확보율과는 서로 기대지 않아 둘 다 재고, `계산` 칸과 따로 `Density` 칸에
적는다(「Density 멈춤」).

계산이 끝나면 세 가지를 센다.

- **소요대수에 닿지 않은 계획 줄** — 생산수량이 0 보다 큰 `RQ_PKG_PLAN` 행 가운데,
  그 계획 줄(월·양산구분·제품정보·Stack·Capa Code·Customer·CS)이 부하량이 0 보다 큰
  소요대수 행에 하나도 없는 행. 부하량 환산에서 빠졌거나(Chip·수율 기준 없음) 이어질
  `RQ_REQB` 경로가 없는 계획이다 — 소요대수에서 흔적 없이 빠지면 확보율이 낙관된다
  (정적 감사 P1·P2·E3). 제외 목록에 남았는지와 상관없이 결과 표만 보고 센다.
- **겹친 경로 키** — 소요대수 결과에서 `RQ_REQB` 업무 키 13 이 같은 행 가운데
  둘째부터의 수. `WF 구분` 은 대소문자를 무시하고 견준다. 표기만 다른 두 행이 같은 부하를
  두 번 받는 자리다(P4). 계산은 다른 표기 차이를 접지만 `WF 구분` 의 대소문자는 두므로, 한
  경로가 `Buffer`·`BUFFER` 두 행으로 저장된 옛 리비전은 두 행 모두 계산된다 — PKG Buffer 는
  `WF 구분` 없이 부하량이 붙어 그 경로의 소요대수가 두 배이고, CHIP·WF 는 부하량도 두 표기로 날
  때(Chip 구성·수율도 두 표기) 두 배다. 새 등록은 `core_data_derivation.unify_case_variants`
  가 표기를 맞춰 겹치지 않는다.
- **제외 행** — 대당 Capa·소요대수 결과가 `attrs` 로 들고 있는 제외 목록의 행 수.

**지키는 것** — `inspect_real_data_checks.py` 와 같다.

- **읽기만 한다.** DB 를 `read_only=True` 로 열고 저장소(Repository)를 만들지 않는다
  — `initialize()` 는 마이그레이션을 건다(쓰기다).
- **사본에만 돌린다.** `--database` 는 기본값이 없다. 앱은 연산마다 연결을 열고 닫아 쉬는
  동안에는 운영 DB 도 열리지만, 이 스크립트가 수 분 동안 쥐는 사이 사용자 앱의 연결은 다른
  프로세스 잠금으로 곧바로 실패한다. 그래서 **사본** 경로를 늘 적어 준다(런북 6-3). 운영 DB
  자리 — 운영 DB 와 같은 파일(하드링크·Windows 긴 경로 접두·UNC 공유처럼 글자가 달라도),
  운영 `data/` 그 자체나 그 아래, git 작업 트리 안 — 는 받지 않고 DB 를 열기 전에 멈춘다
  (종료 2, `settings.is_operational_database_place`). 그래서 사본은 저장소 밖에 두고 저장소에서
  이 스크립트로 연다(사본 트리의 스크립트는 사본의 `data/` 를 운영 자리로 본다). 사내에서는 사본도
  사내 DB 라 사용자가 별도 PowerShell 창에서 돌리고 에이전트는 `--output` 파일만 읽는다(런북 0장 ·
  6-3 a — 권한 템플릿에 allow 가 없다).
- **값을 찍지 않는다.** 개수·상태·초만 찍는다. 시나리오·리비전은 이름 대신 차례
  번호(`S3`·`r2`)로 적는다. 예외는 종류(클래스 이름)와 그 문구에 든 **계약 표
  이름(`RQ_*` 16개)** 만 적는다 — 이 앱의 오류 문구에는 공정·제품 이름이 실린다. 대당 Capa 가
  기준정보 표를 붙이다 멈춘 것과 경로의 바탕 표(`RQ_UPEH`) 자체가 깨진 것
  (`unit_capacity.ReferenceJoinError`)은 문구 대신 그 예외가 든 꼴(`ReferenceJoinProblem` — 빈 값·
  연결값 없음·연결 키 중복·`빈 값(UPEH)` 같은 이름과 키·경로 수, 앞뒤 공백만 다른 키 수)을 적는다.
  종류는 `ValueError` 로 적는다(`failure_kind`) — 지난 리뷰와 견준다.

사외에서 돌린 수는 합성 표본의 `샘플 관측` 일 뿐 업무 사실이 아니다(AGENTS.md 10-1).
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Final, TextIO

import duckdb
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from capa_simulation.persistence.models import RouteLoadExceptionState  # noqa: E402
from capa_simulation.persistence.repository import (  # noqa: E402
    REFERENCE_TABLES,
    _load_reference_frame,
)
from capa_simulation.persistence.route_load_exception_store import (  # noqa: E402
    BEFORE_ROUTE_EXCEPTION_COPY,
    read_route_load_exceptions,
)
from capa_simulation.services.dashboard import (  # noqa: E402
    build_monthly_wafer_load_from_load,
    home_aggregation_wafer_load,
)
from capa_simulation.services.frame_contracts import match_key  # noqa: E402
from capa_simulation.services.load_calculator import calculate_chip_and_wafer_loads  # noqa: E402
from capa_simulation.services.required_equipment import (  # noqa: E402
    REQB_COLUMNS,
    REQUIRED_EQUIPMENT_EXCLUSIONS_ATTR,
    calculate_required_equipment,
)
from capa_simulation.services.revision_compatibility import (  # noqa: E402
    BEFORE_CUSTOM_COPY,
    CUSTOM_MIGRATION,
    custom_blank_filled,
    route_key_incompatible_tables,
)
from capa_simulation.services.route_load_exceptions import (  # noqa: E402
    NO_ROUTE_LOAD_EXCEPTIONS,
    RouteLoadDeclaration,
    route_load_changed_rows,
    route_load_targets,
)
from capa_simulation.services.securement_rate import calculate_securement_rate  # noqa: E402
from capa_simulation.services.unit_capacity import (  # noqa: E402
    CAPACITY_EXCLUSIONS_ATTR,
    ReferenceJoinError,
    ReferenceJoinProblem,
    calculate_unit_capacity,
    failure_kind,
)
from capa_simulation.settings import (  # noqa: E402
    DUCKDB_PATH,
    EQUIPMENT_DUCKDB_PATH,
    is_operational_database_place,
)

# `capacity_gate` 는 Streamlit 캐시 래퍼 모듈을 함께 불러온다. 실행 문맥 밖이라 래퍼마다 「No
# runtime found」 경고가 표준 오류에 한 줄씩(수십 줄) 찍혀 사내 창을 덮으므로 불러오는 동안만 끈다.
# 끝나면 불러오기 전 단계로 되돌린다 — `benchmark_home.py` 는 로그를 끈 채 이 모듈을 불러온다.
_LOGGING_DISABLED: Final = logging.root.manager.disable
logging.disable(max(_LOGGING_DISABLED, logging.WARNING))
try:
    from capa_simulation.components.capacity_gate import density_error  # noqa: E402
finally:
    logging.disable(_LOGGING_DISABLED)

# 원천 종류(`app_meta.dataset.source_type`, 앱이 적는 값)를 묶어 부르는 이름. 표 차례다.
SOURCE_GROUPS: Final[tuple[tuple[str, str], ...]] = (
    ("BIGDATAQUERY", "원천 등록(BigDataQuery)"),
    ("CSV_CORE_DATA", "원천 등록(CSV)"),
    ("BUILTIN_SYNTHETIC_SEED", "내장 시드"),
    ("DUCKDB_SCENARIO_CLONE", "복제"),
    ("SCENARIO_YEAR_SHIFT", "연도 이동"),
    ("SCENARIO_MONTH_MERGE", "월 병합"),
    ("SCENARIO_EXTRA_PROCESS", "부대공정 얹기"),
)
# 계획 줄 — `RQ_PKG_PLAN` 업무 키에서 Pack Code 를 뺀 것. 부하량이 이 단위로 접힌다. `CUSTOM`
# 이 없으면 한 부품이 소요대수에 닿지 않아도 같은 제품의 다른 부품이 닿으면 닿은 것으로 접힌다.
PLAN_LINE_KEYS: Final[tuple[str, ...]] = (
    "생산계획년월",
    "양산구분",
    "제품정보",
    "Stack",
    "CUSTOM",
    "Capa Code",
    "Customer",
    "CS",
)
CALCULATED: Final = "됨"
STOPPED: Final = "멈춤"
SECUREMENT_STOPPED: Final = "확보율 멈춤"
BLOCKED: Final = "불러오기 막힘"
UNREADABLE: Final = "읽지 못함"
STATUSES: Final[tuple[str, ...]] = (CALCULATED, STOPPED, SECUREMENT_STOPPED, BLOCKED, UNREADABLE)
# `계산` 칸과 따로 세는 저장·발행 검사의 Density 환산 멈춤. 집계 표의 칸 이름이기도 하다.
DENSITY_STOPPED: Final = "Density 멈춤"
DENSITY_STAGE: Final = "Density"
# 공식버전 줄에서 이력이 가리키는 모든 리비전(최신 공식도 든다)의 Density 멈춤 수. 판정값인 최신
# 공식의 `Density` 칸과 섞이지 않게 이름을 따로 단다.
HISTORY_DENSITY_STOPPED: Final = "지난 공식버전 포함 Density 멈춤"

_HEADER: Final = "<!-- inspect_revision_calculations.py — 아래 블록을 리뷰 문서에 붙인다 -->\n"
_LOCK_MESSAGE: Final = (
    "DB 를 열지 못했습니다 — 다른 프로세스가 지금 쥐고 있다. 운영 DB 는 앱이 쉬는 동안 열리기도 "
    "하지만 그동안 사용자 앱의 연결이 막힌다 — 런북 6-3 대로 사본을 떠 `--database` 로 준다."
)


@dataclass(frozen=True)
class RevisionRow:
    """한 리비전의 자리 — 이름은 들고 다니지 않는다."""

    scenario_no: int
    revision_no: int
    revision_id: str
    dataset_id: str | None
    source_group: str
    archived: bool
    official: tuple[int, ...]


@dataclass
class Outcome:
    """한 리비전을 돌린 결과. 실패는 단계·예외 종류·문구 속 계약 표 이름과 꼴(개수만)을 든다."""

    status: str
    stage: str | None = None
    kind: str | None = None
    tables: tuple[str, ...] = ()
    # 대당 Capa 기준정보 연결에서 멈췄으면 그 꼴 — 꼴 이름·개수·컬럼 이름만 든다(값은 없다).
    problem: ReferenceJoinProblem | None = None
    plan_lines: int | None = None
    unreached_lines: int | None = None
    duplicate_route_keys: int | None = None
    capacity_exclusions: int | None = None
    required_exclusions: int | None = None
    # 저장·발행 검사의 Density 환산 — `CALCULATED` 나 `STOPPED`. Capa 계산이 서지 않아 재지
    # 않았으면 None 이다. 멈추면 예외 종류와 문구 속 계약 표 이름만 든다.
    density: str | None = None
    density_kind: str | None = None
    density_tables: tuple[str, ...] = ()
    seconds: float = 0.0


@dataclass
class Totals:
    """원천 묶음 하나의 합."""

    scenarios: set[int] = field(default_factory=set)
    revisions: int = 0
    statuses: Counter[str] = field(default_factory=Counter)
    density_stopped: int = 0
    unreached_revisions: int = 0
    duplicate_revisions: int = 0


def source_group(source_type: str | None) -> str:
    text = str(source_type or "")
    for prefix, label in SOURCE_GROUPS:
        if text.startswith(prefix):
            return label
    return f"그 밖(`{text}`)" if text else "그 밖(빈 값)"


def contract_tables_in(message: str) -> tuple[str, ...]:
    """문구에 든 계약 표 이름만. 그 밖의 글자(공정·제품 이름)는 버린다."""
    return tuple(name for name in REFERENCE_TABLES if name in message)


def _line_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """계획 줄 키를 계산과 같은 꼴로 맞춘다 — 월은 정수, 글자는 앞뒤 공백을 뗀다."""
    prepared = frame.loc[:, list(PLAN_LINE_KEYS)].copy()
    month = pd.to_numeric(prepared["생산계획년월"], errors="coerce")
    prepared["생산계획년월"] = month.astype("Int64")
    for column in PLAN_LINE_KEYS[1:]:
        prepared[column] = prepared[column].astype("string").str.strip()
    return prepared


def unreached_plan_lines(plan: pd.DataFrame, required: pd.DataFrame) -> tuple[int, int]:
    """(생산수량 > 0 인 계획 행 수, 그 가운데 계획 줄이 소요대수에 닿지 않은 행 수).

    닿았다는 것은 그 계획 줄의 소요대수 행이 하나라도 부하량 > 0 이라는 뜻이다.
    """
    quantity = pd.to_numeric(plan["생산수량"], errors="coerce")
    planned = _line_frame(plan.loc[quantity.gt(0)])
    if planned.empty:
        return 0, 0
    load = pd.to_numeric(required["부하량"], errors="coerce")
    reached = _line_frame(required.loc[load.gt(0)]).drop_duplicates()
    joined = planned.merge(reached, on=list(PLAN_LINE_KEYS), how="left", indicator=True)
    return len(planned), int(joined["_merge"].eq("left_only").sum())


def duplicate_route_keys(required: pd.DataFrame) -> int:
    """`RQ_REQB` 업무 키 13 이 같은 소요대수 행 가운데 둘째부터의 수(`WF 구분` 대소문자 무시).

    계산(`required_equipment._prepare_reqb`)은 다른 표기 차이(`WF`·`Wafer`, `Main`·`MAIN`,
    앞뒤 공백)를 이미 접어 결과에는 글자 그대로 같은 행이 남지 않는다. 접지 않는 것은
    `WF 구분` 의 대소문자 하나라 그것만 무시하고 견준다(`match_key` — Buffer 판정과 같은 규칙).
    """
    if required.empty:
        return 0
    keys = required.loc[:, REQB_COLUMNS].assign(**{"WF 구분": match_key(required["WF 구분"])})
    return int(keys.duplicated().sum())


def _exclusion_rows(frame: pd.DataFrame, attr: str) -> int:
    excluded = frame.attrs.get(attr)
    return len(excluded) if isinstance(excluded, pd.DataFrame) else 0


def _failed(stage: str, exc: BaseException) -> Outcome:
    """멈춘 리비전 — 단계·예외 종류·문구 속 계약 표 이름, 기준정보 연결 오류면 그 꼴."""
    problem = exc.problem if isinstance(exc, ReferenceJoinError) else None
    return Outcome(
        STOPPED,
        stage=stage,
        kind=failure_kind(exc),
        tables=contract_tables_in(str(exc)),
        problem=problem,
    )


def density_check(tables: Mapping[str, pd.DataFrame]) -> tuple[str, str | None, tuple[str, ...]]:
    """(상태, 예외 종류, 문구 속 계약 표 이름) — 저장·발행 검사의 Density 환산.

    검사 함수(`capacity_gate.density_error`)를 그대로 부른다 — 검사가 바뀌면 이 집계도 따라간다.
    그 함수는 `ValueError` 를 잡아 문구로 돌려준다. 그 밖의 예외도 다음 리비전을 재도록 종류로만
    남긴다(그 예외는 앱의 검사도 멈춘다).
    """
    try:
        error = density_error(tables)
    except Exception as exc:  # 문구는 찍지 않는다
        return STOPPED, type(exc).__name__, contract_tables_in(str(exc))
    if error is None:
        return CALCULATED, None, ()
    return STOPPED, ValueError.__name__, contract_tables_in(error)


def calculate(tables: dict[str, pd.DataFrame], route_exceptions: RouteLoadDeclaration) -> Outcome:
    """앱의 전체 기간 계산과 같은 차례로 돌린다. 예외는 단계와 종류로만 남긴다.

    `route_exceptions` 는 사본의 지금 부하 예외 선언 판이다(앱이 모든 리비전에 거는 것과 같다 —
    `_run` 이 사본에서 한 번 읽는다. 0040 전 사본이면 빈 선언)."""
    blocked = route_key_incompatible_tables(tables)
    if blocked:
        return Outcome(BLOCKED, stage="경로 키 없음", tables=tuple(blocked))
    try:
        unit_capacity = calculate_unit_capacity(
            upeh=tables["RQ_UPEH"],
            run_rate=tables["RQ_RUN_RATE"],
            vital=tables["RQ_VITAL"],
            module=tables["RQ_MODULE"],
            run_day=tables["RQ_RUN_DAY"],
            lot_ratio=tables["RQ_LOT_RATIO"],
            wf_ratio=tables["RQ_WF_RATIO"],
        )
    except Exception as exc:  # 한 리비전이 멈춰도 다음 리비전은 잰다. 문구는 찍지 않는다
        return _failed("대당 Capa", exc)
    try:
        required = calculate_required_equipment(
            reqb=tables["RQ_REQB"],
            plan=tables["RQ_PKG_PLAN"],
            yield_data=tables["RQ_YLD"],
            chip_qty=tables["RQ_CHIP_QTY"],
            unit_capacity=unit_capacity,
            route_exceptions=route_exceptions,
        )
    except Exception as exc:  # 위와 같다
        return _failed("소요대수", exc)
    plan_lines, unreached = unreached_plan_lines(tables["RQ_PKG_PLAN"], required)
    outcome = Outcome(
        CALCULATED,
        plan_lines=plan_lines,
        unreached_lines=unreached,
        duplicate_route_keys=duplicate_route_keys(required),
        capacity_exclusions=_exclusion_rows(unit_capacity, CAPACITY_EXCLUSIONS_ATTR),
        required_exclusions=_exclusion_rows(required, REQUIRED_EQUIPMENT_EXCLUSIONS_ATTR),
    )
    # 저장·발행 검사(`capacity_gate._gate_check`)와 같이 Capa 계산이 서면 Density 환산을 본다.
    # 확보율과는 서로 기대지 않아 둘 다 잰다 — 한쪽이 멈춰도 다른 쪽을 가리지 않는다.
    outcome.density, outcome.density_kind, outcome.density_tables = density_check(tables)
    try:
        calculate_securement_rate(tables["RQ_EQP_AVBL"], required)
    except Exception as exc:  # 위와 같다
        failed = _failed("확보율", exc)
        outcome.status = SECUREMENT_STOPPED
        outcome.stage, outcome.kind, outcome.tables = failed.stage, failed.kind, failed.tables
    return outcome


def list_revisions(
    connection: duckdb.DuckDBPyConnection, *, active_only: bool
) -> list[RevisionRow]:
    """시나리오는 만든 차례, 리비전은 번호 차례.

    `active_only` 면 시나리오마다 활성 리비전과 공식버전이 가리키는 리비전만 남긴다.
    """
    official: dict[str, list[int]] = {}
    for release_no, revision_id in connection.execute(
        "SELECT release_no, revision_id FROM app_meta.official_release ORDER BY release_no"
    ).fetchall():
        official.setdefault(str(revision_id), []).append(int(release_no))
    rows = connection.execute(
        """
        SELECT s.scenario_id, s.status, s.active_revision_id, d.dataset_id, d.source_type,
               r.revision_id, r.revision_no
        FROM app_meta.scenario AS s
        JOIN app_meta.scenario_revision AS r ON r.scenario_id = s.scenario_id
        LEFT JOIN app_meta.dataset AS d ON d.scenario_id = s.scenario_id
        ORDER BY s.created_at, s.scenario_id, r.revision_no
        """
    ).fetchall()
    numbers: dict[str, int] = {}
    revisions: list[RevisionRow] = []
    for scenario_id, status, active_id, dataset_id, source_type, revision_id, revision_no in rows:
        scenario_no = numbers.setdefault(str(scenario_id), len(numbers) + 1)
        releases = tuple(official.get(str(revision_id), ()))
        if active_only and str(revision_id) != str(active_id) and not releases:
            continue
        revisions.append(
            RevisionRow(
                scenario_no=scenario_no,
                revision_no=int(revision_no),
                revision_id=str(revision_id),
                dataset_id=None if dataset_id is None else str(dataset_id),
                source_group=source_group(source_type),
                archived=str(status) != "ACTIVE",
                official=releases,
            )
        )
    return revisions


def migration_level(connection: duckdb.DuckDBPyConnection) -> int | None:
    """사본의 마이그레이션 최고 번호. 기록 표를 읽지 못하면 None 이다."""
    try:
        row = connection.execute("SELECT max(version) FROM app_meta.schema_migration").fetchone()
    except duckdb.Error:
        return None
    return None if row is None or row[0] is None else int(row[0])


def before_custom_migration(level: int | None) -> bool:
    """CUSTOM 칸(0039) 전 사본인가 — 번호를 읽지 못했으면 채우지 않는다."""
    return level is not None and level < CUSTOM_MIGRATION


def load_tables(
    connection: duckdb.DuckDBPyConnection, revision: RevisionRow, *, fill_custom: bool = False
) -> dict[str, pd.DataFrame]:
    """리비전 하나의 16표. `fill_custom` 이면(0039 전 사본) CUSTOM 키 표에 칸을 채운다."""
    if revision.dataset_id is None:
        raise LookupError("데이터셋 없음")
    tables = {
        name: _load_reference_frame(
            connection, name, revision_id=revision.revision_id, dataset_id=revision.dataset_id
        )
        for name in REFERENCE_TABLES
    }
    return custom_blank_filled(tables) if fill_custom else tables


def inspect_revision(
    connection: duckdb.DuckDBPyConnection,
    revision: RevisionRow,
    *,
    route_exceptions: RouteLoadDeclaration,
    fill_custom: bool = False,
) -> Outcome:
    started = time.perf_counter()
    try:
        tables = load_tables(connection, revision, fill_custom=fill_custom)
    except Exception as exc:  # 읽지 못한 리비전도 다음 리비전은 잰다
        outcome = Outcome(UNREADABLE, stage="읽기", kind=type(exc).__name__)
    else:
        outcome = calculate(tables, route_exceptions)
    outcome.seconds = time.perf_counter() - started
    return outcome


# ------------------------------------------------------------------------- 부하 예외 켬 · 끔
#
# 사용자 요청 E 의 확인 줄(「그 밖의 공정 소요대수 · HOME Wafer 계획이 이 변경 전후 같음」 —
# 2026-11-22 답 Q8 ⑤). 최신 공식 리비전 하나를 지금 선언 켬 · 끔으로 셈해 견준다.

# 켬 · 끔에서 견주는 소요대수 결과의 값 칸.
COMPARED_VALUES: Final[tuple[str, ...]] = ("부하량", "소요대수")
EXCEPTION_LINE_HEAD: Final = "- 부하 예외 — "
NO_DECLARATION: Final = "선언 없음"
_ON: Final = " 켬"
_OFF: Final = " 끔"


@dataclass(frozen=True)
class ExceptionComparison:
    """최신 공식 리비전 하나의 켬 · 끔 견줌 — 경로 키 · 달의 수만 든다(이름 · 값 없음).

    - `changed` — 산식이 바꾸는 줄(`route_load_changed_rows` — 선언 공정의 소요기준 WF `Core` ·
      `Top_Dummy`) 가운데 값이 달라졌거나 한쪽에만 있는(바탕이 없어 켬에서 빠진) 경로 키.
    - `other` — 그 밖의 경로 키 가운데 그런 것. 0 이어야 한다.
    - `home_months` — HOME `Wafer 계획` 달 합이 켬 · 끔에서 다른 달. 0 이어야 한다.
    """

    changed: int
    other: int
    home_months: int


def home_wafer_months(tables: Mapping[str, pd.DataFrame]) -> pd.DataFrame:
    """HOME `Wafer 계획` 의 달 합 — 앱 HOME 과 같은 함수 차례(Chip · Wafer 부하량 →
    `home_aggregation_wafer_load` → `build_monthly_wafer_load_from_load`)를 시나리오 전체 기간으로.

    이 길은 부하 예외 선언을 받지 않는다(Wafer 매수 집계는 선언 밖 — AGENTS 6장 「공정별 부하 산출
    예외」 (d)). 그래서 켬 · 끔 달 합이 다른 달은 지금 코드에서 늘 0 이고, 그 길이 선언을 받게
    바뀌거나 계산이 입력 표를 제자리에서 고치면 드러난다.
    """
    _, wafer = calculate_chip_and_wafer_loads(
        tables["RQ_PKG_PLAN"], tables["RQ_YLD"], tables["RQ_CHIP_QTY"]
    )
    return build_monthly_wafer_load_from_load(home_aggregation_wafer_load(wafer))


def differing_months(before: pd.DataFrame, after: pd.DataFrame) -> int:
    """두 HOME Wafer 달 합(`home_wafer_months`)에서 값이 다르거나 한쪽에만 있는 달 수."""
    month, value = "생산계획년월", "Wafer 부하량"
    merged = before[[month, value]].merge(
        after[[month, value]], on=month, how="outer", suffixes=(_OFF, _ON), indicator=True
    )
    left = pd.to_numeric(merged[value + _OFF], errors="coerce").to_numpy(dtype="float64")
    right = pd.to_numeric(merged[value + _ON], errors="coerce").to_numpy(dtype="float64")
    same = np.isclose(left, right, rtol=1e-9, atol=1e-9, equal_nan=True)
    return int((merged["_merge"].ne("both").to_numpy() | ~same).sum())


def _keyed_values(required: pd.DataFrame) -> pd.DataFrame:
    """경로 키(`REQB_COLUMNS`)마다 값 칸의 합 — 결과에 같은 키가 둘 이상이어도(옛 리비전의 겹친 경로
    키) 견줄 수 있게 더한다."""
    keyed = required.loc[:, [*REQB_COLUMNS, *COMPARED_VALUES]].copy()
    for column in REQB_COLUMNS:
        if column == "생산계획년월":
            keyed[column] = pd.to_numeric(keyed[column], errors="coerce").astype("Int64")
        else:
            keyed[column] = keyed[column].astype("string")
    for column in COMPARED_VALUES:
        keyed[column] = pd.to_numeric(keyed[column], errors="coerce")
    return keyed.groupby(REQB_COLUMNS, as_index=False, dropna=False)[list(COMPARED_VALUES)].sum(
        min_count=1
    )


def required_differences(
    on: pd.DataFrame, off: pd.DataFrame, declaration: RouteLoadDeclaration
) -> tuple[int, int]:
    """(바뀐 줄, 그밖 다른키) — 켬 · 끔 소요대수 결과를 경로 키로 맞대 값(`COMPARED_VALUES`)이
    다르거나 한쪽에만 있는 키를, 산식이 바꾸는 줄(`route_load_changed_rows`)과 그 밖으로 가른다."""
    merged = _keyed_values(on).merge(
        _keyed_values(off), on=REQB_COLUMNS, how="outer", suffixes=(_ON, _OFF), indicator=True
    )
    differs = merged["_merge"].ne("both")
    for column in COMPARED_VALUES:
        left = merged[column + _ON].to_numpy(dtype="float64", na_value=np.nan)
        right = merged[column + _OFF].to_numpy(dtype="float64", na_value=np.nan)
        same = np.isclose(left, right, rtol=1e-9, atol=1e-9, equal_nan=True)
        differs = differs | pd.Series(~same, index=merged.index)
    rewritten = route_load_changed_rows(merged, declaration)
    return int((differs & rewritten).sum()), int((differs & ~rewritten).sum())


def compare_route_exceptions(
    tables: Mapping[str, pd.DataFrame], declaration: RouteLoadDeclaration
) -> ExceptionComparison:
    """리비전 하나를 선언 켬 · 끔으로 셈해 견준다(`ExceptionComparison`).

    끔 계산은 선언이 그 리비전의 소요기준 WF 경로에 닿을 때만 돈다 — 닿지 않으면 소요대수 계산이
    같은 판정(`route_load_targets`)으로 예외를 걸지 않아 켬 · 끔 결과가 같으므로 두 수가 0 이다.
    HOME Wafer 달 합은 끔 쪽을 선언 계산 앞에서, 켬 쪽을 그 뒤에서 같은 표 묶음으로 따로 잰다.
    """
    home_off = home_wafer_months(tables)
    changed = other = 0
    if route_load_targets(tables["RQ_REQB"], declaration).any():
        unit_capacity = calculate_unit_capacity(
            upeh=tables["RQ_UPEH"],
            run_rate=tables["RQ_RUN_RATE"],
            vital=tables["RQ_VITAL"],
            module=tables["RQ_MODULE"],
            run_day=tables["RQ_RUN_DAY"],
            lot_ratio=tables["RQ_LOT_RATIO"],
            wf_ratio=tables["RQ_WF_RATIO"],
        )

        def required(chosen: RouteLoadDeclaration) -> pd.DataFrame:
            return calculate_required_equipment(
                reqb=tables["RQ_REQB"],
                plan=tables["RQ_PKG_PLAN"],
                yield_data=tables["RQ_YLD"],
                chip_qty=tables["RQ_CHIP_QTY"],
                unit_capacity=unit_capacity,
                route_exceptions=chosen,
            )

        off = required(NO_ROUTE_LOAD_EXCEPTIONS)
        on = required(declaration)
        changed, other = required_differences(on, off, declaration)
    home_on = home_wafer_months(tables)
    return ExceptionComparison(
        changed=changed, other=other, home_months=differing_months(home_off, home_on)
    )


def _latest_official(
    revisions: Sequence[RevisionRow], outcomes: Sequence[Outcome]
) -> tuple[RevisionRow, Outcome] | None:
    """공식버전 이력이 가리키는 리비전 가운데 가장 늦게 발행한 것과 그 결과. 이력이 없으면 None."""
    official = [
        (revision, outcome)
        for revision, outcome in zip(revisions, outcomes, strict=True)
        if revision.official
    ]
    if not official:
        return None
    return max(official, key=lambda pair: max(pair[0].official))


def exception_comparison_line(
    connection: duckdb.DuckDBPyConnection,
    revisions: Sequence[RevisionRow],
    outcomes: Sequence[Outcome],
    declaration: RouteLoadDeclaration,
    *,
    fill_custom: bool = False,
) -> str:
    """공식버전 줄 곁 한 줄 — `- 부하 예외 — 선언 n · 바뀐 줄 m · 그밖 다른키 k · HOME Wafer
    다른달 h`.

    선언이 비면 `선언 없음` 이다(선언 표가 없는 0040 전 사본도 같다 — 머리 줄이 그 사실을 말한다).
    공식버전 이력이 없거나 최신 공식의 소요대수가 서지 않았으면(멈춤 · 불러오기 막힘 · 읽지 못함)
    견주지 않고 그 까닭만, 견주다 멈추면 예외 종류만 적는다.
    """
    if not declaration:
        return EXCEPTION_LINE_HEAD + NO_DECLARATION
    head = f"{EXCEPTION_LINE_HEAD}선언 {len(declaration):,}"
    latest = _latest_official(revisions, outcomes)
    if latest is None:
        return f"{head} · 공식버전 이력 없음"
    revision, outcome = latest
    if outcome.status not in (CALCULATED, SECUREMENT_STOPPED):
        return f"{head} · 견주지 못함(최신 공식 {outcome.status})"
    try:
        compared = compare_route_exceptions(
            load_tables(connection, revision, fill_custom=fill_custom), declaration
        )
    except Exception as exc:  # 문구는 찍지 않는다 — 공식버전 줄과 표는 그대로 남긴다
        return f"{head} · 견주지 못함({failure_kind(exc)})"
    return (
        f"{head} · 바뀐 줄 {compared.changed:,} · 그밖 다른키 {compared.other:,} · "
        f"HOME Wafer 다른달 {compared.home_months:,}"
    )


# ------------------------------------------------------------------------------------ 출력


def _count(value: int | None) -> str:
    return "-" if value is None else f"{value:,}"


def _table(headers: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines


def describe(outcome: Outcome) -> str:
    """리비전 한 줄의 계산 칸."""
    if outcome.status == CALCULATED:
        return CALCULATED
    named = ", ".join(outcome.tables) or None
    shape = None if outcome.problem is None else outcome.problem.summary()
    detail = " · ".join(part for part in (outcome.kind, named, shape) if part is not None)
    stage = outcome.stage or ""
    return f"{outcome.status} — {stage}" + (f"({detail})" if detail else "")


def describe_density(outcome: Outcome) -> str:
    """리비전 한 줄의 Density 칸. Capa 계산이 서지 않아 재지 않았으면 `-` 다."""
    if outcome.density is None:
        return "-"
    if outcome.density == CALCULATED:
        return CALCULATED
    named = ", ".join(outcome.density_tables) or None
    detail = " · ".join(part for part in (outcome.density_kind, named) if part is not None)
    return f"{outcome.density}" + (f"({detail})" if detail else "")


def _totals(revisions: Sequence[RevisionRow], outcomes: Sequence[Outcome]) -> dict[str, Totals]:
    order = [label for _, label in SOURCE_GROUPS]
    groups: dict[str, Totals] = {}
    for revision, outcome in zip(revisions, outcomes, strict=True):
        totals = groups.setdefault(revision.source_group, Totals())
        totals.scenarios.add(revision.scenario_no)
        totals.revisions += 1
        totals.statuses[outcome.status] += 1
        totals.density_stopped += int(outcome.density == STOPPED)
        totals.unreached_revisions += int(bool(outcome.unreached_lines))
        totals.duplicate_revisions += int(bool(outcome.duplicate_route_keys))
    known = [label for label in order if label in groups]
    others = sorted(label for label in groups if label not in order)
    return {label: groups[label] for label in (*known, *others)}


def _totals_row(label: str, totals: Totals) -> list[str]:
    return [
        label,
        _count(len(totals.scenarios)),
        _count(totals.revisions),
        *(_count(totals.statuses[status]) for status in STATUSES),
        _count(totals.density_stopped),
        _count(totals.unreached_revisions),
        _count(totals.duplicate_revisions),
    ]


def _official_line(revisions: Sequence[RevisionRow], outcomes: Sequence[Outcome]) -> str:
    """공식버전 한 줄 — 최신 공식의 상태가 판정값이고, 이력 전체의 수는 그 뒤에 따로 적는다.

    최신 공식은 모두의 첫 화면이고 거기서 저장·발행이 이어지므로 그 `Density` 칸이 `됨` 이어야
    한다. 지난 공식버전의 Density 멈춤은 그 시나리오를 다시 열어 저장할 때만 경고가 붙어 수만
    적는다 — 한데 세어 판정값으로 읽으면 지난 공식 하나가 멀쩡한 최신 공식을 막은 것처럼 보인다.
    """
    official = [
        (revision, outcome)
        for revision, outcome in zip(revisions, outcomes, strict=True)
        if revision.official
    ]
    newest = _latest_official(revisions, outcomes)
    if newest is None:
        return "- 공식버전 — 이력 없음"
    latest, latest_outcome = newest
    statuses = Counter(outcome.status for _, outcome in official)
    counted = " · ".join(
        f"{status} {statuses[status]:,}" for status in STATUSES if statuses[status]
    )
    # 최신 공식도 든 이력 전체의 수. 없다는 것도 확인한 값이라 0 이어도 적는다(읽는 법).
    density_stopped = sum(outcome.density == STOPPED for _, outcome in official)
    return (
        f"- 공식버전 — 최신 공식 "
        f"v{max(latest.official)}(S{latest.scenario_no} r{latest.revision_no}) "
        f"{describe(latest_outcome)} · {DENSITY_STAGE} {describe_density(latest_outcome)} · "
        f"이력이 가리키는 리비전 {len(official):,}개: {counted} · "
        f"{HISTORY_DENSITY_STOPPED} {density_stopped:,}"
    )


def summary_lines(
    revisions: Sequence[RevisionRow],
    outcomes: Sequence[Outcome],
    *,
    active_only: bool,
    exception_line: str | None = None,
) -> list[str]:
    """합계 표 · 공식버전 줄 · 멈춘 리비전의 갈래. `exception_line` 은 공식버전 줄 바로 뒤에 두는
    부하 예외 켬 · 끔 한 줄(`exception_comparison_line`)이다."""
    groups = _totals(revisions, outcomes)
    overall = Totals()
    for totals in groups.values():
        overall.scenarios |= totals.scenarios
        overall.revisions += totals.revisions
        overall.statuses.update(totals.statuses)
        overall.density_stopped += totals.density_stopped
        overall.unreached_revisions += totals.unreached_revisions
        overall.duplicate_revisions += totals.duplicate_revisions
    scope = (
        "시나리오마다 활성 리비전과 공식버전이 가리키는 리비전(`--active-only`)"
        if active_only
        else "모든 리비전(보관 포함)"
    )
    headers = (
        "원천",
        "시나리오",
        "리비전",
        *STATUSES,
        DENSITY_STOPPED,
        "닿지 않은 계획 줄이 있는 리비전",
        "겹친 경로 키가 있는 리비전",
    )
    rows = [
        *(_totals_row(label, totals) for label, totals in groups.items()),
        _totals_row("**합계**", overall),
    ]
    lines = [
        f"- 범위 — {scope}",
        "",
        *_table(headers, rows),
        "",
        _official_line(revisions, outcomes),
        *([exception_line] if exception_line is not None else []),
    ]
    stops = Counter(
        (
            outcome.status,
            outcome.stage or "",
            outcome.kind or "-",
            ", ".join(outcome.tables) or "-",
            "-" if outcome.problem is None else outcome.problem.label,
        )
        for outcome in outcomes
        if outcome.status != CALCULATED
    )
    stops.update(
        (
            DENSITY_STOPPED,
            DENSITY_STAGE,
            outcome.density_kind or "-",
            ", ".join(outcome.density_tables) or "-",
            "-",
        )
        for outcome in outcomes
        if outcome.density == STOPPED
    )
    if stops:
        lines.extend(
            [
                "- 멈춘 리비전의 갈래 — 단계 · 예외 종류 · 문구에 든 계약 표 이름 · 꼴(문구는 "
                "찍지 않는다). `Density 멈춤` 은 `계산` 칸과 따로 세어, 확보율에서도 멈춘 리비전은 "
                "두 줄에 든다",
                "",
                *_table(
                    ("상태", "단계", "예외 종류", "문구가 가리키는 표", "꼴", "리비전"),
                    (
                        [status, stage, kind, named, shape, _count(count)]
                        for (status, stage, kind, named, shape), count in sorted(stops.items())
                    ),
                ),
            ]
        )
    return lines


REVISION_HEADERS: Final[tuple[str, ...]] = (
    "시나리오",
    "리비전",
    "원천",
    "보관",
    "공식",
    "계산",
    "Density(저장·발행 검사)",
    "계획 줄(닿지 않음 / 생산수량 > 0)",
    "겹친 경로 키",
    "제외 행(대당 Capa · 소요대수)",
    "초",
)


def revision_row(revision: RevisionRow, outcome: Outcome) -> list[str]:
    """리비전 표 한 줄. 끝나는 대로 찍는다."""
    lines = (
        "-"
        if outcome.plan_lines is None
        else f"{_count(outcome.unreached_lines)} / {_count(outcome.plan_lines)}"
    )
    exclusions = (
        "-"
        if outcome.capacity_exclusions is None
        else f"{_count(outcome.capacity_exclusions)} · {_count(outcome.required_exclusions)}"
    )
    return [
        f"S{revision.scenario_no}",
        f"r{revision.revision_no}",
        revision.source_group,
        "보관" if revision.archived else "-",
        ", ".join(f"v{number}" for number in revision.official) or "-",
        describe(outcome),
        describe_density(outcome),
        lines,
        _count(outcome.duplicate_route_keys),
        exclusions,
        f"{outcome.seconds:.1f}",
    ]


READING_GUIDE: Final[tuple[str, ...]] = (
    "",
    "- 읽는 법 — `멈춤` 은 앱의 계산 페이지·저장 검사·발행 검사가 멈추는 리비전이다"
    "(대당 Capa 나 소요대수에서 기준정보 계약을 어겼다). `확보율 멈춤` 은 소요대수까지 "
    "섰는데 가용대수(`RQ_EQP_AVBL`)가 없는 공정·달이 있는 리비전이다. `불러오기 막힘` 은 "
    "경로 키 계약보다 앞서 저장돼 앱이 불러오지 않는 리비전이다.",
    "- `꼴` 은 대당 Capa 가 기준정보 한 표를 경로에 붙이다 멈춘 모양이다 — 같은 "
    "`ValueError · RQ_…` 라도 고칠 길이 다르다. `빈 값`(경로가 쓰는 칸이 비었다 — 기준 정보 "
    "편집에서 채운다. 어차피 빠질 경로 — Main UPEH 0 이하 · 효율 0 이하 · 측정률 음수 — 에만 붙은 "
    "빈 칸은 이제 멈추지 않는다) · `숫자 아님` · `연결값 없음`(경로가 쓰는 키의 행이 그 "
    "표에 없다) · `연결 키 중복`(`(앞뒤 공백만 다름)` 이면 원천에서 공백만 다른 이름이 두 행으로 "
    "저장된 것) · `연결 키 빈 값(컬럼)` · `월 형식` · `Area_Name 값` · `컬럼 없음(컬럼)`. "
    "리비전 표의 `계산` 칸은 그 꼴의 키 · 경로(또는 행) 수를 함께 적는다 — 값과 이름은 적지 "
    "않는다.",
    "- `RQ_UPEH` 꼴은 경로의 바탕 표 자체가 깨진 것이다 — `빈 값(UPEH)` · `빈 값(ST)` · "
    "`0 이하(ST)` 는 Main 행 UPEH · MI 행 ST 칸(기준 정보 「UPEH」 에서 고친다), 그 밖의 꼴은 "
    "위와 같은 이름이다. 그 표는 한 행이 곧 경로라 키와 경로 수가 같다. 이 셋은 빠질 경로를 "
    "빼기 전에 그 표의 칸을 보므로 빠질 경로에서도 멈추고, 8-12 는 이 꼴을 남음 · 빠짐 · "
    "안붙음으로 가르지 않는다 — 8-12 가 그 리비전을 재면 `8-12K` 는 같은 꼴 · 같은 수의 까닭 한 "
    "줄뿐이고, 8-12 에 걸리지 않았거나 재지 않았으면(걸림이 상한을 넘은 `잰 k`) 줄이 없다. "
    "「`남음` · 경로 = 6-3 a 빈 값 키 · 경로」 맞대기는 8-12 가 재는 네 표(`RQ_RUN_RATE` · "
    "`RQ_VITAL` · `RQ_MODULE` · `RQ_RUN_DAY`)의 `빈 값` 에만 쓴다.",
    "- `Density` 칸은 저장·발행 검사가 Capa 계산 다음에 보는 HOME 의 Density 환산"
    "(`RQ_PKG_PLAN` × `RQ_CHIP_EQ`)이다 — 조회기간이 아니라 시나리오 전체 기간이고 EDP 계획도 "
    "넣는다. `계산` 이 `됨` 이어도 여기서 멈추면(대개 계획이 있는 제품의 `구분_EQ`·`구분_Chip` "
    "이 0 이하) 그 리비전은 저장할 때 경고가 붙고 공식버전으로 지정할 수 없다. `-` 는 Capa "
    "계산이 서지 않아 재지 않은 것이다.",
    "- **최신 공식의 `Density` 칸이 `됨` 이어야 한다** — 지난 공식버전의 Density 멈춤은 그 "
    "시나리오를 다시 열어 저장할 때만 경고가 붙는다(「발견」에 수만 옮긴다). 최신 공식이 "
    "멈추면 거기서 이어 저장하는 리비전마다 경고가 붙고 공식 발행이 거절된다(고칠 때까지) — "
    "그 칸과 갈래 표의 `Density 멈춤` 줄을 그대로 옮긴다. `지난 공식버전 포함 Density 멈춤` "
    "은 최신 공식도 든 이력 전체의 수이고 0 이어도 적는다.",
    "- `닿지 않음` 은 생산수량이 있는데 소요대수 결과에 그 계획 줄이 하나도 없는 계획 "
    "행 수다 — 부하량 환산에서 빠졌거나 이어질 경로가 없다. `겹친 경로 키` 는 같은 "
    "`RQ_REQB` 업무 키(`WF 구분` 은 대소문자 무시)가 두 번 이상 계산된 행 수다 — 한 경로가 "
    "`WF 구분` 표기만 달리 두 행으로 저장된 옛 리비전이고, 두 행이 모두 부하량을 받으면 그 "
    "경로의 소요대수가 두 배다. 둘 다 0 이 아니어도 계산은 선다 — 수를 그대로 옮긴다.",
    "- `부하 예외` 줄은 최신 공식 리비전 하나를 지금 선언 켬 · 끔으로 다시 셈해 견준 것이다"
    "(선언이 없으면 `선언 없음`). `바뀐 줄` 은 산식이 바꾸는 줄(선언 공정의 소요기준 WF `Core` · "
    "`Top_Dummy`) 가운데 부하량 · 소요대수가 달라졌거나 바탕이 없어 빠진 경로 키 수이고, `그밖 "
    "다른키` 는 그 밖의 경로 키 가운데 달라진 수다 — 0 이어야 한다. `HOME Wafer 다른달` 은 HOME "
    "Wafer 계획 달 합이 켬 · 끔에서 다른 달 수로 0 이어야 한다 — HOME Wafer 는 선언을 받지 않는 "
    "길(Chip · Wafer 부하량)이라 지금 코드에서는 늘 0 이고, 그 길이 바뀌면 드러난다. 선언이 그 "
    "리비전의 WF 경로에 닿지 않으면 끔 계산을 하지 않고 두 수가 0 이다.",
    "- 시나리오·리비전은 만든 차례 번호다(이름이 아니다). 같은 DB 를 다시 돌리면 같은 "
    "번호가 나온다.",
)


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


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="전 리비전 Capa 계산 집계(읽기 전용). 운영 DB 는 사본으로 준다 — 런북 6-3."
    )
    parser.add_argument(
        "--database",
        type=Path,
        required=True,
        help="시뮬레이션 DuckDB 사본(런북 6-3). 운영 DB 자리(저장소 data/ 아래)는 거절한다",
    )
    parser.add_argument(
        "--active-only",
        action="store_true",
        help="시나리오마다 활성 리비전과 공식버전 대상 리비전만 돌린다(오래 걸릴 때)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="같은 출력을 이 파일에도 쓴다(UTF-8). 저장소 밖 경로를 준다",
    )
    return parser.parse_args(argv)


def _use_utf8_stdout() -> None:
    # Windows 콘솔 기본 코드페이지(cp949)는 이 출력의 기호를 못 쓴다.
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass


_OPERATIONAL_REFUSAL: Final = (
    "운영 DB 자리(운영 DB 와 같은 파일 · 운영 `data/` 와 그 아래 · git 저장소 안)는 받지 "
    "않는다 — DB 를 열지 않았다. 저장소 밖 런북 6-3 사본의 경로를 저장소에서 준다"
    "(`--database <사본 폴더>/data/capa_simulation.duckdb`)."
)


def operational_path(path: Path) -> bool:
    """사용자 앱이 여는 운영 DB 자리인가(`settings.is_operational_database_place`).

    운영 DB 와 같은 파일, 운영 `data/`(`settings.DUCKDB_PATH` 의 폴더와 이 저장소의 `data/`) 그
    자체나 그 아래, git 작업 트리 안을 막는다. `data/` 아래 다른 이름도 막는 것은 사본을 거기 두면
    운영 DB 와 한 폴더라 경로 한 글자 틀림이 곧 운영 DB 를 쥐는 일이 되기 때문이다. 경로는 찍지
    않는다.
    """
    return is_operational_database_place(
        path, (DUCKDB_PATH, EQUIPMENT_DUCKDB_PATH, PROJECT_ROOT / "data" / DUCKDB_PATH.name)
    )


def _open_read_only(path: Path) -> tuple[duckdb.DuckDBPyConnection | None, str | None, int]:
    """(연결, 실패 한 줄, 종료 코드). 파일 경로는 찍지 않는다 — 이름만."""
    if not path.exists():
        return None, f"`{path.name}` 파일이 없다", 2
    try:
        return duckdb.connect(str(path), read_only=True), None, 0
    except duckdb.IOException:
        return None, _LOCK_MESSAGE, 1
    except duckdb.Error as exc:
        return None, f"`{path.name}` 파일을 열지 못했다 — {type(exc).__name__}", 2


def _before_custom_line(level: int | None) -> str:
    """0039 전 사본 한 줄 — 사본을 고치지 않고 읽을 때만 채웠다는 것."""
    return (
        f"- {BEFORE_CUSTOM_COPY} — 마이그레이션 최고 {level} · CUSTOM 키 표는 0039 와 같이 "
        "모든 행을 빈 값 표지(`-`)로 채워 읽었다(사본은 고치지 않는다)"
    )


def copy_route_exceptions(
    connection: duckdb.DuckDBPyConnection,
) -> RouteLoadExceptionState | None:
    """사본의 부하 예외 선언 판 이력 — 표가 없으면(0040 전 사본) None 이다(표를 만들지 않는다)."""
    return read_route_load_exceptions(connection)


def copy_route_declaration(state: RouteLoadExceptionState | None) -> RouteLoadDeclaration:
    """사본 판의 선언 — 선언 표가 없는 사본(0039 뒤 · 0040 전)은 빈 선언으로 센다(그 사실은
    `route_exception_line` 의 `사본 0040 전` 줄이 말한다). 지문 1단(`fp_service.py`)도 이 갈래를
    빌린다 — 빈 선언을 적는 자리를 따로 두지 않는다."""
    return NO_ROUTE_LOAD_EXCEPTIONS if state is None else state.declaration


def route_exception_line(state: RouteLoadExceptionState | None, *, level: int | None) -> str | None:
    """머리 한 줄 — 0040 전 사본이면 빈 선언으로 셈했다는 것, 선언이 있으면 판 · 공정 수(이름
    없음). 선언 표가 있고 비었으면 줄이 없다. 0039 전 사본은 부르지 않는다(`사본 0039 전` 줄이
    함께 말한다)."""
    if state is None:
        shown = "-" if level is None else str(level)
        return (
            f"- {BEFORE_ROUTE_EXCEPTION_COPY} — 마이그레이션 최고 {shown} · 부하 예외 선언 표가 "
            "없어 빈 선언으로 셈했다(사본은 고치지 않는다)"
        )
    if not state.declaration:
        return None
    return (
        f"- 부하 예외 선언 판 {state.seq} · 공정 {len(state.declaration):,} — 모든 리비전의 "
        "소요대수를 그 선언으로 셈했다(앱과 같다 · 공정 이름은 찍지 않는다)"
    )


def main(argv: Sequence[str] | None = None) -> int:
    _use_utf8_stdout()
    args = parse_args(argv)
    # `--output` 은 먼저 비우고 머리 한 줄부터 쓴다 — 일찍 끝나도 지난 실행의 파일이
    # 새것처럼 남지 않는다.
    sink = _Sink(None if args.output is None else Path(args.output))
    try:
        sink.emit(_HEADER)
        return _run(args, sink)
    finally:
        sink.close()


def _run(args: argparse.Namespace, sink: _Sink) -> int:
    path = Path(args.database)
    if operational_path(path):
        sink.emit(_OPERATIONAL_REFUSAL)
        return 2
    connection, failure, code = _open_read_only(path)
    if connection is None:
        sink.emit(str(failure))
        return code
    started = time.perf_counter()
    outcomes: list[Outcome] = []
    try:
        revisions = list_revisions(connection, active_only=bool(args.active_only))
    except duckdb.Error as exc:
        connection.close()
        sink.emit(
            f"리비전 목록을 읽지 못했다 — {type(exc).__name__}"
            "(앱이 한 번도 열지 않아 표가 없는 DB 일 수 있다)"
        )
        return 2
    try:
        scenarios = len({revision.scenario_no for revision in revisions})
        archived = len({revision.scenario_no for revision in revisions if revision.archived})
        level = migration_level(connection)
        fill_custom = before_custom_migration(level)
        route_state = copy_route_exceptions(connection)
        route_exceptions = copy_route_declaration(route_state)
        route_line = None if fill_custom else route_exception_line(route_state, level=level)
        sink.emit(
            "\n".join(
                [
                    "### 전 리비전 계산 (`inspect_revision_calculations.py`)",
                    "",
                    f"- 실행 {datetime.now():%Y-%m-%d %H:%M} · DB `{path.name}` · 시나리오 "
                    f"{scenarios:,}(보관 {archived:,}) · 리비전 {len(revisions):,}",
                    *([_before_custom_line(level)] if fill_custom else []),
                    *([route_line] if route_line is not None else []),
                    "",
                    *_table(REVISION_HEADERS, ()),
                ]
            )
        )
        # 리비전마다 끝나는 대로 한 줄 — 중간에 멈춰도 그때까지의 줄이 남는다.
        for revision in revisions:
            outcome = inspect_revision(
                connection, revision, route_exceptions=route_exceptions, fill_custom=fill_custom
            )
            outcomes.append(outcome)
            sink.emit("| " + " | ".join(revision_row(revision, outcome)) + " |")
        # 공식버전 줄 곁 켬 · 끔 한 줄 — 연결이 열린 동안 최신 공식 하나를 다시 읽어 견준다.
        exception_line = exception_comparison_line(
            connection, revisions, outcomes, route_exceptions, fill_custom=fill_custom
        )
    except KeyboardInterrupt:
        sink.emit(f"\n- 멈췄다 — 중단(KeyboardInterrupt) · 리비전 {len(outcomes):,}개까지 잼\n")
        raise
    finally:
        connection.close()
    sink.emit(
        "\n".join(
            [
                "",
                *summary_lines(
                    revisions,
                    outcomes,
                    active_only=bool(args.active_only),
                    exception_line=exception_line,
                ),
                *READING_GUIDE,
                f"- 걸린 시간 {time.perf_counter() - started:.1f}초",
            ]
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
