# Purpose: BigDataQuery 로 받은 원천을 세션 없이 시나리오(리비전 1)로 저장하는 등록 경로를 제공한다.

"""BigDataQuery 원천 → 시나리오 저장. 화면 등록과 공식버전 자동 갱신이 같은 길을 지난다.

화면(`components/bigdataquery_registration.py`)은 폼 값을 읽고 조회 중 안내를 그리고 저장한 뒤 그
세션에서 새 리비전을 활성화한다. 자동 갱신은 세션이 없는 배경 작업이다. 둘 다 저장 자체 — 원천
메타데이터·파이프라인 버전·리비전 메모의 상세 조회기간과 원천 조각(CUSTOM 원천 대조 · 업무 키 충돌 —
`source_check_memo`), CS 가 비어 뺀 행 수, 저장 전에 한 번 돌려 본 대당 Capa 의
멈춤(`RegistrationCapacityCheck`) — 는 여기 한 곳에서 정한다. 그래서 자동으로 받은 시나리오와 손으로
받은 시나리오가 같은 꼴로 남는다.

Streamlit 을 import 하지 않고 세션을 읽지 않는다. 프리셋은 부르는 쪽이 만든다 — 화면은 세션의 레거시
확보·경고 값을 실은 `capture_full_data_scenario_preset`, 자동 갱신은 세션 없는
`full_data_scenario_preset` 이다.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

import pandas as pd

from capa_simulation.io.company_bigdataquery_adapter import QueryWindow
from capa_simulation.persistence.models import (
    ExtraProcessProvenance,
    ScenarioCreate,
    ScenarioPreset,
    ScenarioSnapshot,
)
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.services.core_data_derivation import unread_change_memo
from capa_simulation.services.core_data_pipeline import (
    PreparedCoreDataset,
    reference_conflict_memo,
)
from capa_simulation.services.extra_process_merge import (
    ActiveExtraPack,
    ExtraMergeReport,
    ExtraPackVersion,
    provenance_rows,
)
from capa_simulation.services.extra_process_pack import read_pack_zip
from capa_simulation.services.korean_particle import with_subject_particle, with_topic_particle
from capa_simulation.services.unit_capacity import (
    JOIN_BLANK_VALUE,
    JOIN_NO_MATCH,
    JOIN_NONPOSITIVE,
    JOIN_NOT_NUMERIC,
    ReferenceJoinError,
    ReferenceJoinProblem,
    calculate_unit_capacity,
)

BIGDATAQUERY_PIPELINE_VERSION: Final = "bigdataquery-core-data-v6"
_LOGGER = logging.getLogger(__name__)

# 대당 Capa 를 멈춘 표 → 기준 정보 화면의 표(종류 단추 글, 낫표까지 — 앱이 지은 이름이다).
# 모듈수(`RQ_MODULE`)는 편집·리비전 대상이 아니다.
_EDIT_TABS: Final = {
    "RQ_UPEH": "「UPEH」",
    "RQ_RUN_RATE": "「효율」",
    "RQ_VITAL": "「여유율」",
    "RQ_RUN_DAY": "「일수」",
    "RQ_LOT_RATIO": "「Lot측정률」",
    "RQ_WF_RATIO": "「WF측정률」",
}
# 편집표에서 그 칸을 채우거나 고치면 풀리는 꼴 — 「0 이하」 는 여유율 · 일수와 UPEH 표 MI 행 ST 다
# (모듈수는 `fix_hint` 가 먼저 가른다). 나머지 꼴(컬럼 · 월 형식 · 연결 키 · Area_Name)은 표 자체가
# 깨져 편집표가 서지 않는다.
_CELL_SHAPES: Final = frozenset(
    {JOIN_BLANK_VALUE, JOIN_NOT_NUMERIC, JOIN_NO_MATCH, JOIN_NONPOSITIVE}
)
# 글로만 받은 멈춤(계산이 직접 낸 것은 꼴을 든다) 가운데 칸 하나를 채우거나 고치면 풀리는 글 — 0
# 이하와 UPEH 표의 값 칸 멈춤. 그 밖의 글(컬럼 없음·월 형식·연결 키 누락·Area_Name·키 중복)은 표
# 자체가 깨진 꼴이다.
_CELL_MESSAGE_MARKERS: Final = ("0보다 커야 합니다", "누락값 또는 숫자가 아닌 값")
_TABLE_NAME = re.compile(r"^(RQ_[A-Z_]+)")
# 원천의 경로 행(계획기초정보여부 N)에서 나오고 계산 화면이 행을 읽어야 서는 표 → 기준 정보 화면의
# 표(종류 단추 글). 파생은 셋 다 공정(STEP 구성은 Area_Name)이 든 행만 고르므로 함께 빈다 — 경로
# 행이 없는 원천이거나, 경로 행이 모두 CS 가 비어 파생에서 빠진 원천이다
# (`core_data_derivation.BlankCsDrop`). 대당 Capa 는 멈추지 않고 0행으로 끝나, 그 리비전을 불러온
# 계산 화면이 조회기간 자리에서 처음 멈춘다(내부 표 이름 글로). 측정률 표는 비어도 계산이 1.0
# 가정으로 도는 정당한 상태라 넣지 않는다.
ROUTE_TABLES: Final = {
    "RQ_UPEH": "「UPEH」",
    "RQ_REQB": "「STEP 구성」",
    "RQ_EQP_AVBL": "「가용대수」",
}
# 원천의 계획 행(계획기초정보여부 Y)에서만 나오는 표 → 화면 이름(생산 계획 화면의 탭 이름). 경로
# 행만 있는 원천이면 빈다 — 대당 Capa · 소요대수는 서지만(소요 0) 이 표의 달로 조회기간을 정하는
# HOME · 생산 계획 · 표준 목표가 조회기간 자리에서 처음 멈춘다(화면 글은 경로 표와 같은 꼴 —
# `page_bootstrap.empty_source_table_stop`). 경로 표와 따로 둔다 — 빈 경로 표의 까닭
# 가르기(`_empty_fix`)는 경로 표 셋의 수로 가른다.
PLAN_TABLES: Final = {"RQ_PKG_PLAN": "「PKG PLAN」"}
# 빈 계획 표가 멈추는 화면 — 알림 · 메모의 머리. 경로 표 · 기준정보 꼴은 대당 Capa 계산이 멈춘다.
_PLAN_STOP_SCOPE: Final = "HOME · 생산 계획 · 표준 목표 계산"
_CAPACITY_STOP_SCOPE: Final = "대당 Capa 계산"


@dataclass(frozen=True)
class RegistrationCapacityCheck:
    """저장 전에 등록할 원천으로 대당 Capa 를 한 번 돌려 본 결과(2026-11-01 사용자 결정 — 알리기만).

    멈춰도 **저장은 한다.** 막으면 원천을 다시 받아야만 풀리지만, 기준 정보 편집에서 그 칸을 채워 새
    리비전으로 저장하면 서는 꼴이 많다(사내 리뷰 202610271800 발견 1 — S27 r1 은 등록은 됐고 계산할
    때 처음 멈췄다). 그래서 등록한 사람에게 무엇이 멈췄고 어떻게 푸는지 알린다 — 화면 등록은 저장
    알림 밑 경고 띠, 자동 갱신은 실행 기록 사유 — 와 리비전 메모의 꼴·개수.

    `error` 는 계산 페이지와 같은 글(키 예시를 싣는다), `problem` 은 기준정보 연결 오류의 꼴·개수(값
    없음)다. 멈추지 않았으면 둘 다 None 이다. `empty` 는 계산 화면이 행을 읽어야 서는데 빈 경로 표
    (`ROUTE_TABLES` 차례)다 — 그때 `error` 는 그 표를 화면 이름으로 든 글이다. `blank_cs_routes` 는
    CS 가 비어 파생에서 뺀 경로 행 수로, 빈 경로 표의 까닭(원천에 경로 행이 없나, 있는데 CS 가
    비었나)과 고칠 곳을 가른다. `empty_plan` 은 빈 계획 표(`PLAN_TABLES` — 경로 행만 있는 원천)다 —
    그때 멈추는 것은 대당 Capa 가 아니라 HOME · 생산 계획 · 표준 목표다(`stop_scope`).
    """

    error: str | None = None
    problem: ReferenceJoinProblem | None = None
    empty: tuple[str, ...] = ()
    blank_cs_routes: int = 0
    empty_plan: tuple[str, ...] = ()

    @property
    def stopped(self) -> bool:
        return self.error is not None

    @property
    def stop_scope(self) -> str:
        """멈추는 계산 — 알림 · 메모의 머리(「대당 Capa 계산」 · 「HOME · 생산 계획 · 표준 목표
        계산」)."""
        return _PLAN_STOP_SCOPE if self.empty_plan else _CAPACITY_STOP_SCOPE

    @property
    def table(self) -> str | None:
        """멈춘 표 이름. 기준정보 연결 오류가 아니면 글 머리의 표 이름이다."""
        if self.problem is not None:
            return self.problem.table
        if self.empty:
            return self.empty[0]
        if self.empty_plan:
            return self.empty_plan[0]
        if self.error is None:
            return None
        match = _TABLE_NAME.match(self.error)
        return match.group(1) if match else None

    def memo(self) -> str:
        """리비전 메모 끝에 붙이는 조각 — 꼴과 개수만(값·이름 없음). 멈추지 않았으면 빈 글."""
        if not self.stopped:
            return ""
        if self.problem is not None:
            return f"대당 Capa 계산 멈춤({self.problem.table} {self.problem.summary()})"
        if self.empty:
            return f"대당 Capa 계산 멈춤(빈 표 {' · '.join(self.empty)})"
        if self.empty_plan:
            return f"{self.stop_scope} 멈춤(빈 표 {' · '.join(self.empty_plan)})"
        return f"대당 Capa 계산 멈춤({self.table or '기준정보'})"

    @property
    def fixed_at_source(self) -> bool:
        """푸는 길이 원천에서 새 코드로 등록인가 — 빈 경로 표 · 빈 계획 표 · 모듈수 · 표 자체가
        깨진 꼴(`fix_hint` 가 「…새 코드로 등록하세요」 로 끝나는 갈래). 그 리비전은 앱에서 고쳐
        지정할 길이 없어 자동 갱신 사유 끝을 「…은 남겼습니다」 까지만 쓴다(검수 보드
        sc-runner-word). 멈추지 않았으면 거짓이다."""
        if not self.stopped:
            return False
        if self.empty or self.empty_plan or self.table == "RQ_MODULE":
            return True
        return not self._cell_fixable()

    def fix_hint(self, revision_no: int) -> str:
        """어떻게 푸는지 — 고칠 표와 다음 리비전 번호."""
        if self.empty:
            # 앞말은 계산 멈춤 알림의 모듈수 글(`page_bootstrap.calculation_stop_notice`)과 같다.
            return f"앱에서 고칠 수 없어 새 리비전으로는 풀리지 않습니다 — {self._empty_fix()}"
        if self.empty_plan:
            return (
                "앱에서 고칠 수 없어 새 리비전으로는 풀리지 않습니다 — 원천에 계획 행을 넣어 새 "
                "코드로 등록하세요."
            )
        table = self.table
        if table == "RQ_MODULE":
            return (
                "모듈수(RQ_MODULE)는 앱에서 고칠 수 없어 새 리비전으로는 풀리지 않습니다 — 원천을 "
                "고쳐 새 코드로 등록하세요."
            )
        if not self._cell_fixable():
            return (
                "표 자체가 깨진 꼴(컬럼 · 월 형식 · 연결 키 · Area_Name)이라 기준 정보 화면에서는 "
                "고칠 수 없습니다 — 원천을 고쳐 새 코드로 등록하세요."
            )
        tab = _EDIT_TABS.get(table or "")
        where = f"기준 정보 화면 {tab} 표" if tab else "기준 정보 화면"
        return (
            f"{where}에서 그 칸에 0보다 큰 값을 넣고 「변경사항 적용」 뒤 새 리비전으로 저장하면 "
            f"r{revision_no + 1}부터 계산이 섭니다."
        )

    def _empty_fix(self) -> str:
        """빈 경로 표를 원천에서 푸는 길. 셋이 함께 비지 않은 꼴은 파생에서 나오지 않아 까닭을
        단정하지 않는다."""
        if len(self.empty) < len(ROUTE_TABLES):
            return "원천을 고쳐 새 코드로 등록하세요."
        if self.blank_cs_routes:
            return "원천 경로 행의 CS 를 채워 새 코드로 등록하세요."
        return "원천에 경로 행을 넣어 새 코드로 등록하세요."

    def _cell_fixable(self) -> bool:
        """기준 정보 편집표의 칸을 채우거나 고쳐 풀리는 꼴인가."""
        if self.problem is not None:
            return self.problem.shape in _CELL_SHAPES
        return any(marker in (self.error or "") for marker in _CELL_MESSAGE_MARKERS)

    def notice(self, revision_no: int) -> str:
        """화면 등록의 경고 띠 — 저장은 됐고 그 리비전의 계산이 멈춘다. 멈추지 않았으면 빈 글."""
        if self.error is None:
            return ""
        revision = with_topic_particle(f"r{revision_no}")
        # 「…합니다.」 로 끝나는 글도 있다 — 마침표를 겹치지 않는다.
        error = self.error.rstrip().rstrip(".")
        scope = with_subject_particle(self.stop_scope)
        return f"저장은 했지만 {revision} {scope} 멈춥니다 — {error}. {self.fix_hint(revision_no)}"


def check_registration_capacity(
    tables: Mapping[str, pd.DataFrame], *, blank_cs_routes: int = 0
) -> RegistrationCapacityCheck:
    """등록할 기준정보 표로 대당 Capa 를 한 번 계산해 본다 — 계산 페이지가 처음 멈출 자리를 미리
    본다.

    소요대수까지 가지 않는다 — 원천에서 바로 고칠 수 있는 기준정보 연결 오류를 보려는 것이고, 한
    번에 합성 표본 약 0.2초다(샘플 관측). 기준정보 계약 위반(`ValueError`)만 결과로 담고, 다른
    예외는 코드 결함이라 그대로 올린다(`simulation_cache._capacity_outcome` 과 같은 갈래).

    계산 앞에서 빈 경로 표(`ROUTE_TABLES`)부터 본다 — 계획 행만 있는 원천은 계산이 0행으로 끝나
    멈춤으로 잡히지 않는다(2026-11-08 사용자 결정 U3 — 등록은 그대로 하고 「계산 멈춤」 으로
    알린다). 경로 행이 있어도 모두 CS 가 비면 파생이 빼 같은 표가 빈다 — `blank_cs_routes`(CS 가
    비어 뺀 경로 행 수, `BlankCsDrop.route_rows`)로 글의 까닭과 고칠 곳을 가른다. 경로 행만 있는
    원천(빈 계획 표 `PLAN_TABLES`)도 계산 앞에서 같은 꼴로 잡는다 — 그때 멈추는 것은 HOME · 생산
    계획 · 표준 목표 계산이다(`RegistrationCapacityCheck.stop_scope`).
    """
    empty = tuple(name for name in ROUTE_TABLES if tables[name].empty)
    if empty:
        emptied = f"{' · '.join(ROUTE_TABLES[name] for name in empty)} 표가 비었습니다."
        if len(empty) < len(ROUTE_TABLES):
            error = emptied
        elif blank_cs_routes:
            error = (
                f"CS 가 빈 경로 행 {blank_cs_routes:,}개를 빼자 공정이 든 행이 남지 않아 {emptied}"
            )
        else:
            error = f"공정이 든 경로 행(계획기초정보여부 N)이 없는 원천이라 {emptied}"
        return RegistrationCapacityCheck(error, empty=empty, blank_cs_routes=blank_cs_routes)
    # 반대로 경로 행만 있는 원천(계획 0행)은 계획 표가 빈다(검수 보드 st-route-only — U3 와 같은
    # 꼴). 계획 행의 CS 가 모두 비어 빈 꼴은 파생이 이미 막았다(`_drop_blank_cs_rows`).
    empty_plan = tuple(name for name in PLAN_TABLES if tables[name].empty)
    if empty_plan:
        return RegistrationCapacityCheck(
            f"계획 행(계획기초정보여부 Y)이 없는 원천이라 "
            f"{' · '.join(PLAN_TABLES[name] for name in empty_plan)} 표가 비었습니다.",
            empty_plan=empty_plan,
        )
    try:
        calculate_unit_capacity(
            upeh=tables["RQ_UPEH"],
            run_rate=tables["RQ_RUN_RATE"],
            vital=tables["RQ_VITAL"],
            module=tables["RQ_MODULE"],
            run_day=tables["RQ_RUN_DAY"],
            lot_ratio=tables["RQ_LOT_RATIO"],
            wf_ratio=tables["RQ_WF_RATIO"],
        )
    except ReferenceJoinError as exc:
        return RegistrationCapacityCheck(str(exc), exc.problem)
    except ValueError as exc:
        return RegistrationCapacityCheck(str(exc))
    return RegistrationCapacityCheck()


@dataclass(frozen=True)
class BigDataQueryRegistration:
    """등록 한 번의 결과 — 저장한 리비전 1 과 저장 전에 돌려 본 대당 Capa."""

    snapshot: ScenarioSnapshot
    capacity: RegistrationCapacityCheck


def source_check_memo(prepared: PreparedCoreDataset) -> str:
    """원천을 받은 그대로 두고 알린 것의 메모 조각 — CUSTOM 원천 대조(BigDataQuery 등록이면 늘
    — `CustomSourceCheck.memo`) · 업무 키 충돌(`reference_conflict_memo`) · 0 대로 본 변화대수 칸
    (`unread_change_memo`)을 그 차례로 잇는다. 뒤의 둘은 있을 때만이다.

    리비전 1 메모(`save_bigdataquery_scenario`)와 자동 갱신의 실행 기록 사유 · 리비전 2 · 공식버전
    메모가 같은 조각을 쓴다. CSV · 시드 · 가짜 공급자는 대조가 없고(None) 충돌이 없으면 빈 글이다.
    """
    check = prepared.batch.custom_check
    parts = (
        "" if check is None else check.memo(),
        reference_conflict_memo(prepared.reference_conflicts),
        unread_change_memo(prepared.unread_changes),
    )
    return " · ".join(part for part in parts if part)


def registration_note(note: str, window: QueryWindow) -> str:
    """리비전 1 메모 — 적은 메모 뒤에 실제로 조회한 상세 기간을 붙인다.

    기간을 넓혀 다시 받은 리비전과 기본 창으로 받은 리비전이 어떻게 다른지 나중에 알 수 있어야 한다.
    """
    return " · ".join(part for part in (note.strip(), f"상세 조회기간 {window.label()}") if part)


def load_active_extra_pack(repository: DuckDBScenarioRepository) -> ActiveExtraPack | None:
    """DB 에 적용된 활성 부대공정 판과 그 내용 — 등록 · 자동 갱신 · 얹기가 S3 대신 읽는다.

    끈 동안 · 판이 없으면 None 이다. 적용 때 검사를 지난 판이라 다시 읽어 거절되는 일은 코드의
    검사가 그 사이 엄해졌을 때뿐이다 — 그때도 등록을 막지 않고 판을 빼고 로그를 남긴다.
    """
    active = repository.load_extra_process_state().active
    if active is None or active.sha256 is None or active.version_no is None:
        return None
    try:
        reading = read_pack_zip(repository.load_extra_process_content(active.sha256))
    except (KeyError, TypeError, ValueError) as exc:
        # 판 내용이 없거나(지운 sha) 꼴이 다른 값 — 등록 · 자동 갱신을 막지 않고 판을 뺀다.
        _LOGGER.warning(
            "활성 부대공정 판(%s) — 내용을 읽지 못해 합치지 않습니다(%s).",
            active.version_no,
            type(exc).__name__,
        )
        return None
    if reading.pack is None:
        _LOGGER.warning(
            "활성 부대공정 판(%s) — 다시 읽지 못해 합치지 않습니다(거절 %d건).",
            active.version_no,
            len(reading.problems),
        )
        return None
    return ActiveExtraPack(
        ExtraPackVersion(active.seq, active.version_no, active.sha256), reading.pack
    )


def provenance_records(report: ExtraMergeReport | None) -> tuple[ExtraProcessProvenance, ...]:
    """합치기 보고 → 데이터셋 출처 줄(설계 D18). 판이 없으면 빈 묶음이다."""
    if report is None:
        return ()
    return tuple(
        ExtraProcessProvenance(
            process_name=str(row["process_name"]),
            version_seq=int(str(row["version_seq"])),
            version_no=int(str(row["version_no"])),
            sha256=str(row["sha256"]),
            outcome=str(row["outcome"]),
            rule=None if row["rule"] is None else str(row["rule"]),
            reason=None if row["reason"] is None else str(row["reason"]),
            row_counts=None if row["row_counts"] is None else str(row["row_counts"]),
        )
        for row in provenance_rows(report)
    )


def save_bigdataquery_scenario(
    repository: DuckDBScenarioRepository,
    prepared: PreparedCoreDataset,
    preset: ScenarioPreset,
    *,
    scenario_name: str,
    revision_name: str,
    note: str,
    extra: ExtraMergeReport | None = None,
) -> BigDataQueryRegistration:
    """조회·변환을 마친 원천을 새 시나리오와 리비전 1 로 저장한다. 세션을 활성화하지 않는다.

    저장하기 **전에** 대당 Capa 를 한 번 돌려 보고(`check_registration_capacity`) 멈춰도 저장한다 —
    부르는 쪽이 결과의 `capacity` 로 등록한 사람에게 알린다. 리비전 메모 끝에는 저장한 리비전에
    남는 기록을 이 차례로 붙인다 — CUSTOM 원천 대조 · 업무 키 충돌(`source_check_memo`), CS 가
    비어 표에서 뺀 행 수(`BlankCsDrop.memo`), 부대공정 판(`ExtraMergeReport.memo`), 대당 Capa
    멈춤의 꼴·개수(`RegistrationCapacityCheck.memo` — 늘 끝). 이름 중복(보관본 포함)·원천 코드
    불변 검사는 저장소가 쓰기 트랜잭션 안에서 한다.

    `extra` 는 `prepared` 에 이미 합친 부대공정 판의 보고다
    (`core_data_pipeline.fetch_registration_dataset`) — 메모 조각(「부대공정 판 3 · 2 합침」)과
    데이터셋 출처 줄을 남긴다.
    """
    capacity = check_registration_capacity(
        prepared.reference_tables, blank_cs_routes=prepared.blank_cs.route_rows
    )
    extra_memo = "" if extra is None else extra.memo()
    pieces = (source_check_memo(prepared), prepared.blank_cs.memo(), extra_memo, capacity.memo())
    memos = [memo for memo in pieces if memo]
    if memos:
        note = " · ".join(part for part in (note.strip(), *memos) if part)
    snapshot = repository.create_scenario(
        ScenarioCreate(
            scenario_name=scenario_name,
            source_simulation_code=prepared.batch.simulation_code,
            source_simulation_name=prepared.batch.simulation_name,
            source_type=prepared.batch.source_type,
            pipeline_version=BIGDATAQUERY_PIPELINE_VERSION,
            source_registered_at=prepared.batch.source_registered_at,
        ),
        prepared.reference_tables,
        preset,
        source_data=prepared.source_data,
        revision_name=revision_name,
        note=note,
        extra_process=provenance_records(extra),
    )
    return BigDataQueryRegistration(snapshot, capacity)
