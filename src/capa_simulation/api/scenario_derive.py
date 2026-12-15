# Purpose: 새 서버 시나리오 관리 「월 머지」 · 「부대공정 얹기」 창구 — 미리보기와 새 시나리오 저장.

"""시나리오 관리 › Capa 시나리오 › 「월 머지」 · 「부대공정 얹기」(장부 K2 — 점검표 다음 웨이브).

지금 화면(`components/scenario_month_merge.py` · `components/scenario_extra_overlay.py`)과
**같은 함수 · 상수**를 부른다. 원본 고르기(시나리오 · 리비전 씨앗)는 연도 Shift 창구
(`/scenario-mgmt/shift/sources`)를 역할마다(베이스 · 덧붙일 · 바탕) 같이 쓴다 — 지금
`render_source_selector` 가 역할 이름만 다른 한 상자이다.

- **월 머지 미리보기**(`GET /scenario-mgmt/merge/preview?base=&donor=&start=&end=&policy=`):
  지금 `_render_merge` 의 차례 그대로 덩이를 쌓는다 — 월 없는 4표 비교 → 덧붙일 월 범위
  (없으면 거부) → 겹침 수 · 겹치는 월 처리 → 합치기 거부(고칠 칸 바로 아래) → 월별 출처 →
  월 축 · 빈 달 · 12개 월표 미리보기 · 막는 결손 · 계획 키 결손 → 가상제품 이력 · 부대공정
  섞임 → 저장 칸. 중간에 막히면 그 자리까지 쌓은 덩이와 거부 글 · 잠긴 저장 단추(`locked`)를
  낸다(지금 화면이 그 앞까지 그리고 오류 · 잠긴 단추를 세우는 것과 같다).
- **부대공정 얹기 미리보기**(`GET /scenario-mgmt/extra/preview?revision=`): 활성 판 · 섞인
  바탕 거부 · 합친 결과 표 · 저장 칸. 합치기는 등록 점검을 품어 몇 초가 걸려 (DB, 바탕
  리비전, 판 차례)마다 한 번만 돌리고 프로세스 메모(상한 `OVERLAY_MEMO_LIMIT`)에 둔다 — 지금
  화면의 세션 메모 자리.
- **저장**(`POST /scenario-mgmt/merge` · `/scenario-mgmt/extra`): 같은 입력으로 다시 셈한 뒤 지금
  `render_derived_save` 의 차례(등급 → 리비전 막힘 → 월 → 계산 검사 → 저장 → 알림)다. 월 머지는 계산
  검사의 「편집 전」 이 두 원본이고 두 원본의 가상제품 이력 · 부대공정 출처를 잇는다. 얹기는 새 판의
  출처 줄 · 바탕에서 끈 공정을 지킨 포함 공정 · 합친 결과 알림을 함께 낸다.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from typing import TYPE_CHECKING, Any, Final, cast
from uuid import uuid4

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from capa_simulation.api.scenario_mgmt import (
    MAX_DRAFT_BYTES,
    Refused,
    _can,
    _database,
    _envelope,
    _forget_rechecks,
    _handled,
    _notice,
    _plain,
    _posting,
    _repository,
    _text,
)
from capa_simulation.api.write_gate import once_per_body

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.persistence.models import ExtraProcessProvenance, ScenarioSnapshot
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.services.extra_process_merge import (
        ActiveExtraPack,
        ExtraMergeReport,
        MergeResult,
    )
    from capa_simulation.services.virtual_product import VirtualProductRecord

MERGE_OPERATION: Final = "SCENARIO_MONTH_MERGE"
# 「겹치는 월 처리」 칸 풍선 — 지금 화면 `segmented_control(help=)` 의 글(시험이 원문과 맞댄다).
OVERLAP_HELP: Final = (
    "선택한 쪽의 월 전체를 12개 월표에 동일하게 적용합니다. "
    "서로의 행을 섞지 않습니다. 원본 리비전이나 월 범위를 바꾸면 다시 고릅니다."
)
# 얹기 합치기 동안의 돌기 글 — 지금 화면 `st.spinner` 의 글.
OVERLAY_SPINNER: Final = "부대공정 판을 얹고 계산을 점검하는 중입니다..."
NO_DONOR_MONTHS: Final = "덧붙일 시나리오에 월 데이터가 없습니다."
NO_SAVE_MONTHS: Final = "저장할 월 데이터가 없습니다."
# 얹기 메모 상한 — (DB, 바탕 리비전, 판 차례)마다 합친 결과 한 벌(리비전 하나 크기의 표).
OVERLAY_MEMO_LIMIT: Final = 4
_POLICIES: Final = ("reject", "base", "donor")


# --------------------------------------------------------------------------- 공통
def derive_texts() -> dict[str, str]:
    """월 머지 · 부대공정 얹기 화면 글 — 지금 화면 상수 · 글 그대로(`screen_texts` 에 함께 실린다).
    원본 상자 이름은 지금 `render_source_selector(label=…)` 의 「{역할} 시나리오 · 리비전」 이다."""
    from capa_simulation.components import scenario_month_merge as merge

    texts = {
        f"{key}_{part}": f"{label} {word}"
        for key, label in (("merge_base", "베이스"), ("merge_donor", "덧붙일"), ("extra", "바탕"))
        for part, word in (("scenario", "시나리오"), ("revision", "리비전"))
    }
    return {
        **texts,
        "merge_comparison": "월 없는 기준정보 4표",
        "merge_range": "덧붙일 월 범위",
        "merge_overlap": "겹치는 월 처리",
        "merge_overlap_help": OVERLAP_HELP,
        "merge_overlap_count": "겹침",
        "merge_sources": "저장 전 월별 출처",
        "merge_preview": "12개 월표 미리보기",
        "merge_locked_help": merge.LOCKED_SAVE_HELP,
        "extra_spinner": OVERLAY_SPINNER,
    }


def _snapshot(repository: DuckDBScenarioRepository, revision_id: str) -> ScenarioSnapshot:
    """고른 리비전의 원본 16표(공용 표시순서 미적용) — 시나리오 · 리비전 요약은 지금 목록에서 다시
    읽는다(지금 `_source_snapshot` — 이름이 바뀌면 출처 메모 · 기본 이름이 새 이름을 쓴다)."""
    from capa_simulation.persistence.cache import load_scenario_snapshot

    try:
        loaded = load_scenario_snapshot(_database(), revision_id, apply_global_display_order=False)
    except (LookupError, ValueError) as error:
        raise Refused(404, "revision_not_found", "그 리비전을 찾지 못했습니다.") from error
    scenario = next(
        (
            item
            for item in repository.list_scenarios()
            if item.scenario_id == loaded.scenario.scenario_id
        ),
        None,
    )
    if scenario is None:
        raise Refused(404, "scenario_not_found", "그 시나리오를 찾지 못했습니다.")
    revision = next(
        (
            item
            for item in repository.list_revisions(scenario.scenario_id)
            if item.revision_id == revision_id
        ),
        loaded.revision,
    )
    return replace(loaded, scenario=scenario, revision=revision)


def _cell(value: Any) -> dict[str, Any]:
    import math

    if hasattr(value, "item"):
        value = value.item()
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return {"value": None, "text": ""}
    if isinstance(value, bool):
        return {"value": value, "text": str(value)}
    if isinstance(value, int):
        return {"value": value, "text": f"{value:,}"}
    return {"value": value if isinstance(value, float) else str(value), "text": str(value)}


def _table(frame: pd.DataFrame) -> dict[str, Any]:
    """지금 `st.dataframe(frame, hide_index=True)` 한 벌 — 칸 · 줄과 표 도구 막대 CSV."""
    from capa_simulation.api.table_csv import offer

    columns = [str(column) for column in frame.columns]
    rows = [[_cell(value) for value in row] for row in frame.itertuples(index=False, name=None)]
    return offer(
        {"columns": [{"name": name, "label": name} for name in columns], "rows": rows}, frame
    )


def _line(label: str, value: str, tail: str, help_text: str) -> dict[str, Any]:
    """값 줄 — 지금 `st.caption(f"**{label}** :orange[{value}] · {tail}", help=…)`."""
    return {"label": label, "value": value, "tone": "orange", "tail": tail, "help": help_text}


def _virtual_block(records: tuple[VirtualProductRecord, ...]) -> dict[str, Any] | None:
    """「함께 저장할 가상제품 복제 이력 · n건」 펼침(지금 `render_derived_save`)."""
    from capa_simulation.services.virtual_product import records_to_frame

    if not records:
        return None
    return {
        "label": f"함께 저장할 가상제품 복제 이력 · {len(records)}건",
        "table": _table(records_to_frame(records)),
    }


def _save_block(
    tables: Mapping[str, pd.DataFrame],
    *,
    provenance: str,
    default_name: str,
    virtual: tuple[VirtualProductRecord, ...],
) -> dict[str, Any] | None:
    """저장 칸 — 새 시나리오를 저장할 수 없는 등급이면 없다(지금 `render_derived_save` 첫
    줄). 리비전 막힘 · 월 없음이면 칸 대신 그 글(`error`)만."""
    from capa_simulation.services.revision_compatibility import revision_block_reason
    from capa_simulation.services.scenario_transform import scenario_months

    if not _can("scenario.create"):
        return None
    blocked = revision_block_reason(dict(tables))
    if blocked:
        return {"error": blocked}
    if not scenario_months(dict(tables)):
        return {"error": NO_SAVE_MONTHS}
    return {
        "provenance": provenance,
        "default_name": default_name,
        "virtual": _virtual_block(virtual),
    }


@dataclass
class _Derived:
    """저장할 것 한 벌 — 지금 `render_derived_save` 의 인자."""

    tables: dict[str, pd.DataFrame]
    source: ScenarioSnapshot
    operation: str
    provenance: str
    virtual: tuple[VirtualProductRecord, ...] = ()
    gate_sources: tuple[ScenarioSnapshot, ...] = ()
    extra_process: Sequence[ExtraProcessProvenance] = ()
    included_processes: tuple[str, ...] | None = None
    extra_report: ExtraMergeReport | None = None


def _save(work: _Derived, name: str, note: str) -> Response:
    """지금 `render_derived_save` 의 제출 몫 — 리비전 막힘 → 월 → 계산 검사 → 저장 → 알림."""
    from capa_simulation.components.capacity_gate import derived_save_verdict
    from capa_simulation.components.extra_process_notice import extra_report_message
    from capa_simulation.components.process_labels import get_process_labels
    from capa_simulation.components.scenario_transform import (
        derived_saved_message,
        saved_button_help,
    )
    from capa_simulation.page_bootstrap import route_exceptions_of
    from capa_simulation.persistence.models import ScenarioCreate
    from capa_simulation.services.revision_compatibility import revision_block_reason
    from capa_simulation.services.scenario_transform import scenario_months

    tables = work.tables
    blocked = revision_block_reason(tables)
    if blocked:
        raise Refused(409, "revision_blocked", blocked)
    months = scenario_months(tables)
    if not months:
        raise Refused(409, "no_months", NO_SAVE_MONTHS)
    verdict = derived_save_verdict(
        tables,
        work.gate_sources or (work.source,),
        route_exceptions=route_exceptions_of(_database()).declaration,
        labels=get_process_labels,
    )
    if not verdict.allowed:
        raise Refused(409, "calculation_refused", _plain(verdict.message or ""))
    preset = replace(
        work.source.preset,
        start_month=months[0],
        end_month=months[-1],
        included_processes=(
            work.included_processes
            if work.included_processes is not None
            else tuple(sorted(tables["RQ_REQB"]["공정"].dropna().astype(str).unique()))
        ),
        standard_target_processes=(),
        standard_target_start_date=None,
        standard_target_end_date=None,
        standard_target_show_detail=False,
    )
    created = ScenarioCreate(
        scenario_name=name,
        source_simulation_code=f"{work.operation}-{uuid4().hex[:12]}",
        source_simulation_name=work.source.scenario.scenario_name,
        source_type=work.operation,
        pipeline_version="scenario-transform-v1",
    )
    full_note = work.provenance + (f"\n사용자 메모: {note.strip()}" if note.strip() else "")
    try:
        made = _repository().create_scenario(
            created,
            tables,
            preset,
            revision_name="초기 리비전",
            note=full_note,
            virtual_products=[asdict(record) for record in work.virtual],
            extra_process=work.extra_process,
        )
    except ValueError as error:
        raise Refused(409, "create_refused", str(error)) from error
    _forget_rechecks()
    saved_name = made.scenario.scenario_name
    notices = [_notice("success", _plain(derived_saved_message(saved_name)))]
    if verdict.message:
        from capa_simulation.components.required_exclusion_notice import REQUIRED_TAB_GOTO

        # 원본부터 있던 계산 오류는 저장을 막지 않는다 — 저장 뒤 경고(지금 저장 칸 위 알림).
        notices.append(
            _notice(
                "warning",
                _plain(verdict.message),
                goto=list(REQUIRED_TAB_GOTO) if verdict.exclusion else None,
                target=[made.scenario.scenario_id, made.revision.revision_id]
                if verdict.exclusion
                else None,
            )
        )
    report = work.extra_report
    if report is not None and report.version is not None:
        # 합친 결과(등록과 같은 꼴 — 지금 `queue_extra_report`).
        if report.dropped or report.graduated or report.failed is not None:
            notices.append(_notice("warning", _plain(extra_report_message(report))))
        else:
            notices.append(_notice("info", _plain(report.flash_text())))
    return _envelope(
        {
            "scenario_id": made.scenario.scenario_id,
            "revision_id": made.revision.revision_id,
            "saved_help": _plain(saved_button_help(saved_name)),
            "notices": notices,
        }
    )


# --------------------------------------------------------------------------- 월 머지
@dataclass
class MergeWork:
    """월 머지 한 벌 — 화면 덩이(`payload`)와 저장할 것(`derived` — 막히면 None)."""

    payload: dict[str, Any]
    derived: _Derived | None = None


def _month_options(months: Sequence[int]) -> list[dict[str, Any]]:
    from capa_simulation.settings import format_month

    return [{"value": int(month), "label": format_month(int(month))} for month in months]


def merge_work(
    base_revision: str,
    donor_revision: str,
    start: int | None,
    end: int | None,
    policy: str | None,
) -> MergeWork:
    """지금 `render_scenario_month_merge` 의 차례 그대로 덩이를 쌓는다(모듈 설명)."""
    from capa_simulation.page_bootstrap import bootstrap_error_message

    repository = _repository()
    payload: dict[str, Any] = {"locked": False, "error": None}
    work = MergeWork(payload)
    try:
        _merge_steps(repository, work, base_revision, donor_revision, start, end, policy)
    except ValueError as error:
        # 고른 원본 · 월 범위 · 겹침 처리로 고치는 거부(겹침 · 이력 충돌) — 쌓은 덩이 아래 오류 한
        # 줄과 잠긴 저장 단추(지금 `render_scenario_month_merge` 의 except). 새 화면은 평글로 그려
        # 물결표를 막지 않은 글을 싣는다.
        payload["error"] = bootstrap_error_message(error, markdown=False)
        payload["locked"] = True
        payload.pop("save", None)
        work.derived = None
    return work


def _merge_steps(
    repository: DuckDBScenarioRepository,
    work: MergeWork,
    base_revision: str,
    donor_revision: str,
    start: int | None,
    end: int | None,
    policy_text: str | None,
) -> None:
    from capa_simulation.api.app import business_today
    from capa_simulation.components import scenario_month_merge as merge
    from capa_simulation.components.scenario_transform import (
        carried_extra_process,
        month_table_summary,
        source_description,
    )
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services.extra_process_merge import month_merge_mixing
    from capa_simulation.services.scenario_month_merge import (
        OverlapPolicy,
        compare_non_monthly_tables,
        gap_examples,
        merge_scenario_months,
        merged_table_gaps,
        plan_key_gaps,
        preview_month_sources,
    )
    from capa_simulation.services.scenario_transform import (
        copy_scenario_tables,
        format_month_range,
        format_month_runs,
        missing_calendar_months,
        scenario_months,
    )
    from capa_simulation.services.scenario_virtual_products import (
        merge_result_virtual_products,
        virtual_product_records,
    )
    from capa_simulation.settings import format_month

    payload = work.payload
    base = _snapshot(repository, base_revision)
    donor = _snapshot(repository, donor_revision)
    base_tables = copy_scenario_tables(base.tables)
    donor_tables = copy_scenario_tables(donor.tables)
    comparison = compare_non_monthly_tables(base_tables, donor_tables)
    payload["comparison"] = _table(comparison)
    donor_months = [int(month) for month in scenario_months(donor_tables)]
    if not donor_months:
        payload["error"] = NO_DONOR_MONTHS
        payload["locked"] = True
        return
    payload["months"] = _month_options(donor_months)
    payload["today"] = business_today().isoformat()
    start_month = start if start in donor_months else donor_months[0]
    end_month = end if end in donor_months else donor_months[-1]
    payload["start"], payload["end"] = start_month, end_month
    sources = preview_month_sources(base_tables, donor_tables, start_month, end_month)
    overlap = [
        int(month)
        for month in sources.loc[sources["베이스"] & sources["덧붙일 쪽"], "생산계획년월"].tolist()
    ]
    policy: OverlapPolicy = "reject"
    if overlap:
        if policy_text in _POLICIES:
            policy = cast("OverlapPolicy", policy_text)
        payload["overlap"] = {
            "count": len(overlap),
            "options": [
                {"value": key, "label": label} for key, label in merge.OVERLAP_LABELS.items()
            ],
        }
        if policy != "reject":
            sources = preview_month_sources(
                base_tables, donor_tables, start_month, end_month, overlap_policy=policy
            )
    payload["policy"] = policy
    result: dict[str, pd.DataFrame] | None = None
    try:
        result = merge_scenario_months(
            base_tables, donor_tables, start_month, end_month, overlap_policy=policy
        )
    except ValueError as error:
        # 합치기의 거부는 고칠 칸 바로 아래(지금 UI-LAY-03) — 평글 자리라 막지 않은 글.
        payload["merge_error"] = bootstrap_error_message(error, markdown=False)
    payload["sources"] = _table(merge._month_source_display(sources, base, donor))
    if result is None:
        payload["locked"] = True
        return
    result_months = scenario_months(result)
    payload["axis"] = f"12개 표의 월 축 일치 · {format_month_range(result_months)}"
    lines: list[dict[str, Any]] = []
    empty_months = missing_calendar_months(result_months)
    if empty_months:
        payload["empty"] = _line(
            "빈 달",
            f"{len(empty_months)}개월",
            format_month_runs(empty_months),
            merge.EMPTY_MONTHS_HELP,
        )
    preview = month_table_summary(base_tables, label="베이스").merge(
        month_table_summary(result, label="결과"), on="표", validate="one_to_one"
    )
    preview["행 수 증감"] = preview["결과 행 수"] - preview["베이스 행 수"]
    payload["preview"] = _table(preview)
    gaps = merged_table_gaps(result)
    payload["blocking"] = list(gaps.blocking)
    for gap in plan_key_gaps(result):
        lines.append(
            _line(
                f"{gap.table} 없음",
                f"제품 {gap.products}개 · 계획 {gap.rows}행",
                gap_examples(gap.keys),
                merge.plan_gap_help(gap),
            )
        )
    payload["lines"] = lines
    if gaps.blocking:
        payload["locked"] = True
        return
    history = merge_result_virtual_products(
        virtual_product_records(repository.list_virtual_products(base.revision.revision_id)),
        virtual_product_records(repository.list_virtual_products(donor.revision.revision_id)),
        base_tables=base_tables,
        donor_tables=donor_tables,
        result_tables=result,
    )
    month_origin = {
        int(month): str(origin)
        for month, origin in sources[["생산계획년월", "선택 출처"]].itertuples(
            index=False, name=None
        )
    }
    extra_mixing = month_merge_mixing(
        result["RQ_REQB"],
        month_origin,
        {
            "베이스": repository.load_scenario_extra_process(base.scenario.scenario_id),
            "덧붙일 쪽": repository.load_scenario_extra_process(donor.scenario.scenario_id),
        },
    )
    for title, names, help_text in (
        ("부대공정 판 섞임", extra_mixing.versions, merge.EXTRA_VERSIONS_HELP),
        ("부대공정 · BDQ 행 섞임", extra_mixing.bdq, merge.EXTRA_BDQ_HELP),
    ):
        if names:
            lines.append(_line(title, f"{len(names)}개", ", ".join(names), help_text))
    if history.mixed:
        lines.append(
            _line(
                "가상·실제 섞임",
                f"{len(history.mixed)}개",
                merge._record_keys(history.mixed),
                merge.MIXED_PRODUCTS_HELP,
            )
        )
    if history.dropped:
        lines.append(
            _line(
                "보존 안 함",
                f"{len(history.dropped)}건",
                merge._record_keys(history.dropped),
                merge.DROPPED_HISTORY_HELP,
            )
        )
    differences = comparison.loc[comparison["비교"].ne("같음"), "표"].tolist()
    provenance = (
        f"월 머지\n베이스: {source_description(base)}\n덧붙일 쪽: {source_description(donor)}\n"
        f"덧붙인 월 범위: {format_month(start_month)} ~ {format_month(end_month)} (양 끝 포함)\n"
        f"겹치는 월 처리: {merge.OVERLAP_LABELS[policy]}\n"
        f"겹치는 월: {', '.join(format_month(month) for month in overlap) if overlap else '없음'}\n"
        "월별 선택 출처:\n"
        + "\n".join(
            f"{format_month(month)}: {origin}"
            for month, origin in sources[["생산계획년월", "선택 출처"]].itertuples(
                index=False, name=None
            )
        )
        + "\n월 없는 4표:\n"
        + "\n".join(
            f"{name}: {rule} · 보충 {count}행"
            for name, rule, count in comparison[["표", "합치는 규칙", "보충 행 수"]].itertuples(
                index=False, name=None
            )
        )
        + f"\n두 원본의 무월 표 차이: {', '.join(differences) if differences else '없음'}\n"
        f"가상제품 복제 이력: {len(history.records)}건 보존 (동일 이력 중복 제거, 원본 충돌 차단, "
        "결과 표에 남은 제품만)"
        + (f" · 결과 표에 없어 뺀 이력 {len(history.dropped)}건" if history.dropped else "")
        + (f"\n가상·실제가 섞인 제품: {merge._record_keys(history.mixed)}" if history.mixed else "")
        + (f"\n결과의 빈 달: {format_month_runs(empty_months)}" if empty_months else "")
        + "".join(f"\n경고: {message}" for message in gaps.warnings)
    )
    payload["save"] = _save_block(
        result,
        provenance=provenance,
        default_name=f"{base.scenario.scenario_name} · 월 머지",
        virtual=history.records,
    )
    work.derived = _Derived(
        tables=result,
        source=base,
        operation=MERGE_OPERATION,
        provenance=provenance,
        virtual=history.records,
        gate_sources=(base, donor),
        # 두 원본의 부대공정 판을 모두 적는다 — 판이 다르면 한 공정이 두 판을 갖는다(설계 D20).
        extra_process=carried_extra_process(
            repository,
            ((base, "월 머지 베이스"), (donor, f"월 머지 덧붙임 {start_month}~{end_month}")),
            mixed=extra_mixing.bdq,
        ),
    )


def _month(raw: object) -> int | None:
    text = "" if raw is None else str(raw).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError as error:
        raise Refused(422, "bad_month", "월은 YYYYMM 정수입니다.") from error


def _merge_inputs(values: Mapping[str, Any]) -> tuple[str, str, int | None, int | None, str]:
    base = str(values.get("base") or "")
    donor = str(values.get("donor") or "")
    if not base or not donor:
        raise Refused(422, "missing_revision", "베이스 · 덧붙일 리비전을 고르세요.")
    policy = str(values.get("policy") or "reject")
    if policy not in _POLICIES:
        raise Refused(422, "bad_policy", "겹치는 월 처리 값이 아닙니다.")
    return base, donor, _month(values.get("start")), _month(values.get("end")), policy


@_handled
def merge_preview_route(request: Request) -> Response:
    work = merge_work(*_merge_inputs(request.query_params))
    return _envelope(work.payload)


def merge_save_route(request: Request, body: Mapping[str, Any]) -> Response:
    """월 머지 「새 시나리오로 저장」 — 같은 입력으로 다시 셈한 뒤 저장한다. 막힌 입력이면 그 글."""
    work = merge_work(*_merge_inputs(body))
    payload = work.payload
    if work.derived is None:
        message = (
            payload.get("error")
            or payload.get("merge_error")
            or next(iter(payload.get("blocking") or ()), None)
            or "저장할 수 없는 머지입니다."
        )
        raise Refused(409, "merge_blocked", _plain(str(message)))
    save = payload.get("save")
    if isinstance(save, dict) and save.get("error"):
        raise Refused(409, "revision_blocked", str(save["error"]))
    return _save(work.derived, _text(body, "name"), _text(body, "note"))


# --------------------------------------------------------------------------- 부대공정 얹기
_OVERLAY_MEMO: OrderedDict[tuple[str, str, int], MergeResult] = OrderedDict()
_OVERLAY_LOCK = threading.Lock()


def forget_overlay_memo() -> None:
    """얹기 메모를 비운다(시험 · 새 DB)."""
    with _OVERLAY_LOCK:
        _OVERLAY_MEMO.clear()


def _overlay(
    source: ScenarioSnapshot, previous: tuple[str, ...], active: ActiveExtraPack
) -> MergeResult:
    """합친 결과 — (DB, 바탕 리비전, 판 차례)마다 한 번(지금 `_overlay` 의 세션 메모 자리)."""
    from capa_simulation.services.extra_process_merge import overlay_extra_processes
    from capa_simulation.services.scenario_transform import copy_scenario_tables

    key = (_database(), source.revision.revision_id, int(active.version.seq))
    with _OVERLAY_LOCK:
        held = _OVERLAY_MEMO.get(key)
        if held is not None:
            _OVERLAY_MEMO.move_to_end(key)
            return held
    result = overlay_extra_processes(copy_scenario_tables(source.tables), previous, active)
    with _OVERLAY_LOCK:
        _OVERLAY_MEMO[key] = result
        while len(_OVERLAY_MEMO) > OVERLAY_MEMO_LIMIT:
            _OVERLAY_MEMO.popitem(last=False)
    return result


@dataclass
class OverlayWork:
    payload: dict[str, Any]
    derived: _Derived | None = None


def overlay_work(revision_id: str) -> OverlayWork:
    """지금 `_render` 의 차례 — 활성 판 → 섞인 바탕 거부 → 합친 결과 → 저장 칸."""
    from capa_simulation.components import scenario_extra_overlay as overlay
    from capa_simulation.scenario_registration import load_active_extra_pack, provenance_records
    from capa_simulation.services.extra_process_merge import (
        overlay_included_processes,
        split_previous,
    )
    from capa_simulation.services.scenario_virtual_products import virtual_product_records

    repository = _repository()
    active = load_active_extra_pack(repository)
    if active is None:
        return OverlayWork({"active": None})
    payload: dict[str, Any] = {"active": int(active.version.seq)}
    work = OverlayWork(payload)
    source = _snapshot(repository, revision_id)
    extras = split_previous(repository.load_scenario_extra_process(source.scenario.scenario_id))
    if extras.mixed:
        # 바탕 상자 바로 아래의 거부 — 바탕을 바꾸면 풀린다(UI-NTF-03).
        payload["refusal"] = overlay.MIXED_REFUSAL.format(count=len(extras.mixed))
        payload["mixed"] = _table(overlay._mixed_frame(extras))
        return work
    previous = extras.stripped
    result = _overlay(source, previous, active)
    report = result.report
    payload["caption"] = overlay.RESULT_TITLE.format(
        version=active.version.version_no, counts=report.counts_text()
    ) + (f" · {overlay.STRIPPED_LINE.format(count=len(previous))}" if previous else "")
    payload["outcomes"] = _table(overlay._outcome_frame(result))
    if not report.merged:
        return work
    virtual = virtual_product_records(repository.list_virtual_products(source.revision.revision_id))
    provenance = overlay._provenance_text(source, active, result, len(previous))
    payload["save"] = _save_block(
        result.tables,
        provenance=provenance,
        default_name=(f"{source.scenario.scenario_name} · 부대공정 판 {active.version.version_no}"),
        virtual=virtual,
    )
    work.derived = _Derived(
        tables=result.tables,
        source=source,
        operation=overlay.OVERLAY_OPERATION,
        provenance=provenance,
        virtual=virtual,
        extra_process=provenance_records(report),
        included_processes=overlay_included_processes(
            source.preset.included_processes, previous, report
        ),
        extra_report=report,
    )
    return work


@_handled
def extra_preview_route(request: Request) -> Response:
    revision = request.query_params.get("revision") or ""
    if not revision:
        raise Refused(422, "missing_revision", "바탕 리비전을 고르세요.")
    return _envelope(overlay_work(revision).payload)


def extra_save_route(request: Request, body: Mapping[str, Any]) -> Response:
    """부대공정 얹기 「새 시나리오로 저장」 — 본 판 차례(`version`)가 지금 활성 판이어야 한다."""
    revision = _text(body, "revision_id", required=True)
    work = overlay_work(revision)
    payload = work.payload
    if payload.get("active") is None or payload.get("active") != body.get("version"):
        raise Refused(
            409, "extra_version_changed", "활성 부대공정 판이 바뀌었습니다 — 결과를 다시 봅니다."
        )
    if payload.get("refusal"):
        raise Refused(409, "extra_mixed", str(payload["refusal"]))
    if work.derived is None:
        raise Refused(409, "extra_nothing", "합친 부대공정이 없어 저장하지 않습니다.")
    save = payload.get("save")
    if isinstance(save, dict) and save.get("error"):
        raise Refused(409, "revision_blocked", str(save["error"]))
    return _save(work.derived, _text(body, "name"), _text(body, "note"))


def routes() -> list[Route]:
    """`scenario_mgmt.routes()` 가 함께 싣는다."""
    return [
        Route("/scenario-mgmt/merge/preview", merge_preview_route, methods=["GET"]),
        Route(
            "/scenario-mgmt/merge",
            once_per_body(_posting(merge_save_route), limit=MAX_DRAFT_BYTES),
            methods=["POST"],
        ),
        Route("/scenario-mgmt/extra/preview", extra_preview_route, methods=["GET"]),
        Route(
            "/scenario-mgmt/extra",
            once_per_body(_posting(extra_save_route), limit=MAX_DRAFT_BYTES),
            methods=["POST"],
        ),
    ]
