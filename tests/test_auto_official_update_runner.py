# Purpose: 자동 갱신 한 회차를 가짜 BigDataQuery·주입 시계로 돌려 등록·판정·발행·기록을 검증한다.

"""자동 갱신 한 회차(`auto_official_update_runner.run_auto_official_update`).

사외에서는 BigDataQuery 를 부를 수 없다 — 목록·상세 조회는 가짜를, 원천은 내장 합성 시드의
78컬럼을 쓴다(공정 셋, 확보율 245~1,270% — 샘플 관측, `services/builtin_seed.py` 의 리터럴).
확보율을 낮추려면 그 달의 `설비보유` 를 `설비대여평가` 와 같게 해 가용을 0 으로 만든다.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from auto_update_fakes import (
    ALL_PROCESSES,
    CHIP,
    FINAL,
    NOW,
    SEED_SOURCE,
    WAFER,
    FakeBigDataQuery,
    new_repository,
)
from auto_update_fakes import catalog_frame as _catalog
from auto_update_fakes import fixed_clock as _clock
from auto_update_fakes import official_w40 as _official_w40
from auto_update_fakes import publish_snapshot as _publish
from auto_update_fakes import register_code as _register
from auto_update_fakes import source_frame as _source
from conftest import DEMO_CUSTOM_TABLE

import capa_simulation.auto_official_update_runner as runner
import capa_simulation.services.auto_official_update as rules
from capa_simulation.auto_official_update_runner import (
    ALREADY_CLAIMED_MESSAGE,
    BUSY_MESSAGE,
    AutoUpdateSources,
    DetailRequest,
    abandon_interrupted_runs,
    current_official_baseline,
    run_auto_official_update,
)
from capa_simulation.io import company_bigdataquery_adapter as adapter
from capa_simulation.io.company_bigdataquery_adapter import QueryWindow
from capa_simulation.io.core_data_source import CoreDataBatch, CoreDataProvider
from capa_simulation.persistence.models import (
    AutoOfficialUpdateRun,
    ScenarioCreate,
    ScenarioPreset,
    ScenarioSnapshot,
)
from capa_simulation.persistence.repository import (
    REVISION_TABLES,
    DuckDBScenarioRepository,
    OfficialReleaseMoved,
)
from capa_simulation.scenario_registration import BIGDATAQUERY_PIPELINE_VERSION
from capa_simulation.services.auto_official_update import (
    FILTERED_REVISION_NAME,
    MISSING_WEEK_MESSAGE,
    STATUS_ERROR,
    STATUS_PUBLISH_SKIPPED,
    STATUS_PUBLISHED,
    STATUS_SKIPPED,
    TRIGGER_MANUAL,
    TRIGGER_SCHEDULED,
    AutoUpdateConfig,
    MissingOfficialWeek,
    ProcessMinimum,
)
from capa_simulation.services.core_data_derivation import CUSTOM_BLANK
from capa_simulation.services.core_data_pipeline import (
    prepare_core_data_dataset,
    reference_conflict_memo,
)
from capa_simulation.services.custom_source_check import (
    CUSTOM_SOURCE_COLUMNS,
    SWITCHED_OFF_MEMO,
    attach_custom_values,
)
from capa_simulation.services.route_load_exceptions import (
    BUFFER_X_CORE_CHIP,
    RouteLoadDeclaration,
)
from capa_simulation.services.simulation_cache import CapacityOutcome, full_capacity_outcome


@pytest.fixture
def repository(tmp_path: Path) -> DuckDBScenarioRepository:
    return new_repository(tmp_path / "auto_runner.duckdb")


def _save_filtered(
    repository: DuckDBScenarioRepository, snapshot: ScenarioSnapshot, included: Sequence[str]
) -> ScenarioSnapshot:
    """사람이 공정 필터에서 공정을 빼고 리비전을 저장한 것."""
    return repository.save_revision(
        snapshot.scenario.scenario_id,
        {name: snapshot.tables[name] for name in REVISION_TABLES},
        ScenarioPreset(
            start_month=snapshot.preset.start_month,
            end_month=snapshot.preset.end_month,
            included_processes=tuple(included),
            secure_threshold=snapshot.preset.secure_threshold,
            warning_threshold=snapshot.preset.warning_threshold,
        ),
        revision_name="수동 공정 필터",
        parent_revision_id=snapshot.revision.revision_id,
    )


def _run(
    repository: DuckDBScenarioRepository,
    fake: FakeBigDataQuery,
    *,
    trigger: str = TRIGGER_MANUAL,
    **kwargs: object,
) -> AutoOfficialUpdateRun:
    result = run_auto_official_update(
        repository,
        trigger=trigger,  # type: ignore[arg-type]
        sources=fake.sources,
        clock=_clock,
        **kwargs,  # type: ignore[arg-type]
    )
    assert result.not_run_reason is None
    assert result.run is not None
    return result.run


def test_without_a_week_on_the_official_version_nothing_happens(
    repository: DuckDBScenarioRepository,
) -> None:
    from capa_simulation.application_bootstrap import ensure_initial_scenario

    ensure_initial_scenario(repository)
    fake = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_ERROR, "baseline")
    assert run.reason is not None and MISSING_WEEK_MESSAGE in run.reason
    assert fake.catalog_windows == [] and fake.requests == []
    assert len(repository.list_scenarios()) == 1
    with pytest.raises(MissingOfficialWeek):
        current_official_baseline(repository)


def test_an_empty_store_has_no_official_week(repository: DuckDBScenarioRepository) -> None:
    with pytest.raises(MissingOfficialWeek, match="아직 공식버전이 없습니다"):
        current_official_baseline(repository)


def test_no_newer_code_only_records_a_skip(repository: DuckDBScenarioRepository) -> None:
    _official_w40(repository)
    fake = FakeBigDataQuery(
        _catalog(
            ("PSM W40", "SIM-W40", "2026-10-05 09:00:00"),
            ("PSM W39", "SIM-W39", "2026-10-08 09:00:00"),
            ("PSS W45", "SIM-PSS", "2026-10-14 09:00:00"),
        )
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_SKIPPED, "select")
    assert run.reason is not None and run.reason.startswith("새 코드 없음")
    assert (run.baseline_release_no, run.baseline_week, run.candidate_count) == (1, 40, 0)
    assert fake.catalog_windows == [
        QueryWindow(start_date=date(2026, 9, 15), end_date=date(2026, 10, 15))
    ]
    assert fake.requests == []
    assert len(repository.list_scenarios()) == 1
    assert repository.latest_official_release() is not None
    assert repository.latest_official_release().release_no == 1  # type: ignore[union-attr]


def test_a_new_week_is_registered_judged_and_published(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository, legacy=(1.10, 1.00))
    fake = FakeBigDataQuery(
        _catalog(
            ("PSM W41", "SIM-W41", "2026-10-11 09:00:00"),
            ("PSM W41", "SIM-W41", "2026-10-12 09:00:00"),
        ),
        frames={"SIM-W41": _source(low_available=[(WAFER, 202603)])},
    )
    published: list[str] = []

    run = _run(repository, fake, after_publish=lambda: published.append("cleared"))

    assert (run.status, run.stage) == (STATUS_PUBLISHED, "done")
    assert (run.simulation_code, run.simulation_week, run.official_release_no) == (
        "SIM-W41",
        41,
        2,
    )
    assert run.source_registered_at == datetime(2026, 10, 12, 9, 0)
    assert (run.auto_off_count, run.inherited_off_count) == (1, 0)
    # 소요대수에 들지 않은 수요가 없으면 사유에 경고가 붙지 않는다.
    assert run.reason == (
        "공식 v2 지정 · W41 SIM-W41 · "
        "자동 갱신 · 기준 확보율 80% · off 1공정 · 이어받은 수동 off 0공정"
    )
    assert runner.split_published_reason(run.reason) == (run.reason, "")
    assert published == ["cleared"]
    # 상세 조회는 화면 등록의 기본 창과 같다 — 등록일 7일 전 ~ 3일 뒤(오늘을 넘지 않는다).
    request = fake.requests[0]
    assert request.window == QueryWindow(start_date=date(2026, 10, 4), end_date=date(2026, 10, 15))
    assert run.detail_window == "2026-10-04 ~ 2026-10-15"

    release = repository.latest_official_release()
    assert release is not None and release.release_no == 2
    assert release.release_name == "PSM W41 (SIM-W41) 공식안"
    assert release.note == "자동 갱신 · 기준 확보율 80% · off 1공정 · 이어받은 수동 off 0공정"
    assert release.revision_id == run.filtered_revision_id

    base = repository.load_revision(str(run.base_revision_id))
    filtered = repository.load_revision(str(run.filtered_revision_id))
    assert base.scenario.scenario_name == run.created_scenario_name == "PSM W41 (SIM-W41)"
    assert base.scenario.source_registered_at == datetime(2026, 10, 12, 9, 0)
    assert base.revision.revision_no == 1 and base.preset.included_processes == ALL_PROCESSES
    assert base.revision.note is not None
    assert base.revision.note.startswith("자동 갱신 등록 · 원천 PLAN PLAN A(PLAN-A)")
    assert base.revision.note.endswith("상세 조회기간 2026-10-04 ~ 2026-10-15")
    assert (filtered.revision.revision_no, filtered.revision.revision_name) == (
        2,
        FILTERED_REVISION_NAME,
    )
    assert filtered.revision.parent_revision_id == base.revision.revision_id
    assert filtered.preset.included_processes == (CHIP, FINAL)
    # 레거시 확보·경고 값은 직전 공식버전 프리셋에서 실어 온다.
    assert (filtered.preset.secure_threshold, filtered.preset.warning_threshold) == (1.10, 1.00)
    assert filtered.scenario.active_revision_id == filtered.revision.revision_id

    exclusions = repository.list_auto_official_update_exclusions(run_ids=[run.run_id])
    assert [(row.process, row.kind, row.min_month) for row in exclusions] == [
        (WAFER, "AUTO", 202603)
    ]
    # 가용이 아주 작은 양수라(0 이면 그 달 미적용으로 판정에서 빠진다) 최저 확보율도 0 에 가깝다.
    assert exclusions[0].min_rate is not None and 0 < exclusions[0].min_rate < 0.001
    assert exclusions[0].filtered_revision_id == run.filtered_revision_id


def test_the_auto_registration_saves_like_the_manual_one(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    fake = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))

    run = _run(repository, fake)

    scenario = next(
        item for item in repository.list_scenarios() if item.scenario_id == run.created_scenario_id
    )
    assert (scenario.source_simulation_code, scenario.source_simulation_name) == (
        "SIM-W41",
        "PSM W41",
    )
    assert scenario.source_type == "BIGDATAQUERY"
    assert BIGDATAQUERY_PIPELINE_VERSION == "bigdataquery-core-data-v6"
    assert repository.load_source_row_count(scenario.scenario_id) == len(SEED_SOURCE)


def test_an_already_registered_code_is_skipped_even_if_archived(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    archived = _register(
        repository, code="SIM-W42", name="PSM W42", registered_at=datetime(2026, 10, 13, 9, 0)
    )
    repository.archive_scenario(archived.scenario.scenario_id)
    fake = FakeBigDataQuery(
        _catalog(
            ("PSM W42", "SIM-W42", "2026-10-13 09:00:00"),
            ("PSM W41", "SIM-W41", "2026-10-12 09:00:00"),
        )
    )

    run = _run(repository, fake)

    assert run.status == STATUS_PUBLISHED and run.simulation_code == "SIM-W41"


def test_the_same_week_is_taken_when_a_newer_code_arrives(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    fake = FakeBigDataQuery(
        _catalog(
            ("PSM W40 수정", "SIM-W40B", "2026-10-07 09:00:00"),
            ("PSM W40 옛", "SIM-W40A", "2026-10-03 09:00:00"),
        )
    )

    run = _run(repository, fake)

    assert run.status == STATUS_PUBLISHED and run.simulation_code == "SIM-W40B"
    assert run.candidate_count == 1


def test_a_manual_off_on_the_previous_official_is_inherited(
    repository: DuckDBScenarioRepository,
) -> None:
    base = _register(
        repository, code="SIM-W40", name="PSM W40", registered_at=datetime(2026, 10, 5, 9, 0)
    )
    _publish(repository, _save_filtered(repository, base, (CHIP, WAFER)))
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        # 손으로 뺀 공정이 이번에 기준 미만이어도 이어받은 수동 off 로 남는다.
        frames={"SIM-W41": _source(low_available=[(FINAL, 202605), (WAFER, 202603)])},
    )

    run = _run(repository, fake)

    assert run.status == STATUS_PUBLISHED
    assert (run.auto_off_count, run.inherited_off_count) == (1, 1)
    filtered = repository.load_revision(str(run.filtered_revision_id))
    assert filtered.preset.included_processes == (CHIP,)
    rows = repository.list_auto_official_update_exclusions(run_ids=[run.run_id])
    assert [(row.process, row.kind, row.min_month) for row in rows] == [
        (WAFER, "AUTO", 202603),
        (FINAL, "INHERITED", 202605),
    ]
    release = repository.latest_official_release()
    assert release is not None and release.note is not None
    assert release.note.endswith("off 1공정 · 이어받은 수동 off 1공정")


def test_an_earlier_auto_off_is_judged_again_and_a_later_manual_off_is_kept(
    repository: DuckDBScenarioRepository,
) -> None:
    """자동 리비전 2 에서 사람이 리비전 3 을 저장해 발행해도 리비전 2 의 자동 off 는 자동이다."""
    _official_w40(repository)
    first = _run(
        repository,
        FakeBigDataQuery(
            _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
            frames={"SIM-W41": _source(low_available=[(WAFER, 202603)])},
        ),
    )
    auto_revision = repository.load_revision(str(first.filtered_revision_id))
    _publish(repository, _save_filtered(repository, auto_revision, (FINAL,)))

    second = _run(
        repository,
        FakeBigDataQuery(_catalog(("PSM W42", "SIM-W42", "2026-10-14 09:00:00"))),
    )

    assert second.status == STATUS_PUBLISHED
    assert (second.auto_off_count, second.inherited_off_count) == (0, 1)
    filtered = repository.load_revision(str(second.filtered_revision_id))
    # WAFER 는 이번 데이터에서 기준을 넘어 돌아오고, 사람이 뺀 CHIP 은 그대로 빠진다.
    assert filtered.preset.included_processes == (FINAL, WAFER)


def test_a_broken_capacity_calculation_registers_but_does_not_publish(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": _source(broken_run_rate_month=202612)},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_PUBLISH_SKIPPED, "judge")
    assert run.reason is not None and "Capa 계산이 실패" in run.reason
    assert "공식으로 지정하지 않았습니다" in run.reason and "발행" not in run.reason
    assert run.base_revision_id is not None and run.filtered_revision_id is None
    assert len(repository.list_revisions(str(run.created_scenario_id))) == 1
    release = repository.latest_official_release()
    assert release is not None and release.release_no == 1


def test_a_registration_whose_capacity_stops_says_how_to_fix_it_in_the_run_record(
    repository: DuckDBScenarioRepository,
) -> None:
    """자동 갱신도 화면 등록과 같은 길로 저장 전에 대당 Capa 를 돌려 본다(2026-11-01 결정 A1).

    리비전 1 메모에 꼴·개수가 남고, 실행 기록 사유 끝에 푸는 길(기준 정보 화면 그 표 → 다음
    리비전)이 붙는다. 칸을 고쳐 다음 리비전으로 푸는 꼴이라 끝 꼬리 「…손으로 지정하세요」 는
    그대로다(원천에서 새 코드로 등록만 「…은 남겼습니다」 까지 — 검수 보드 sc-runner-word).
    """
    _official_w40(repository)
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": _source(broken_run_rate_month=202612)},
    )

    run = _run(repository, fake)

    assert run.reason is not None
    assert "기준 정보 화면 「효율」 표에서 그 칸에 0보다 큰 값을 넣고" in run.reason
    assert run.reason.count("r2부터 계산이 섭니다") == 1
    assert run.reason.endswith("손으로 지정하세요.")
    base = repository.load_revision(str(run.base_revision_id))
    assert "대당 Capa 계산 멈춤(RQ_RUN_RATE 빈 값 키 " in (base.revision.note or "")


def test_a_plan_only_source_says_how_to_fix_it_in_the_run_record(
    repository: DuckDBScenarioRepository,
) -> None:
    """계획 행만 있는 원천은 계산이 0행으로 끝나 「남는 공정이 없어」 갈래로 지정을 건너뛴다 — 그
    갈래에도 등록 점검의 푸는 길(원천에 경로 행을 넣어 새 코드로 등록)을 사유 끝에 한 번
    붙인다(검수 보드 st-runner-hint). 푸는 길이 원천에서 새 코드로 등록이라 끝은 「…은
    남겼습니다」 까지다 — 계산이 서지 않는 시나리오를 손으로 지정하라고 하지 않는다(검수 보드
    sc-runner-word)."""
    _official_w40(repository)
    frame = _source()
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": frame.loc[frame["계획기초정보여부"].eq("Y")].reset_index(drop=True)},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_PUBLISH_SKIPPED, "judge")
    assert run.reason is not None and "남는 공정이 없어" in run.reason
    hint = "원천에 경로 행을 넣어 새 코드로 등록하세요."
    kept = "등록한 시나리오 「PSM W41 (SIM-W41)」은 남겼습니다."
    assert run.reason.count(hint) == 1
    assert run.reason.index(hint) < run.reason.index(kept)
    assert run.reason.endswith(kept)
    assert "손으로 지정" not in run.reason and "다시 받지 않으니" not in run.reason
    assert repository.latest_official_release().release_no == 1  # type: ignore[union-attr]


def test_a_route_only_source_is_not_designated_and_says_how_to_fix_it(
    repository: DuckDBScenarioRepository,
) -> None:
    """경로 행만 있는 원천은 소요가 없어 판정할 공정이 남지 않는다 — 지정하지 않고, 등록 점검이 잡은
    빈 계획 표의 푸는 길(원천에 계획 행을 넣어 새 코드로 등록)을 사유 끝에 붙인다(검수 보드
    st-route-only). 끝은 「…은 남겼습니다」 까지다(검수 보드 sc-runner-word)."""
    _official_w40(repository)
    frame = _source()
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": frame.loc[frame["계획기초정보여부"].eq("N")].reset_index(drop=True)},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage, run.official_release_no) == (
        STATUS_PUBLISH_SKIPPED,
        "judge",
        None,
    )
    assert run.reason is not None
    assert run.reason.count("원천에 계획 행을 넣어 새 코드로 등록하세요.") == 1
    assert run.reason.endswith("등록한 시나리오 「PSM W41 (SIM-W41)」은 남겼습니다.")
    assert "손으로 지정" not in run.reason
    base = repository.load_revision(str(run.base_revision_id))
    assert (base.revision.note or "").endswith(
        "HOME · 생산 계획 · 표준 목표 계산 멈춤(빈 표 RQ_PKG_PLAN)"
    )
    assert repository.latest_official_release().release_no == 1  # type: ignore[union-attr]


def test_a_securement_failure_registers_but_does_not_publish(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": _source(missing_available=[(WAFER, 202603)])},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_PUBLISH_SKIPPED, "judge")
    assert run.reason is not None and "확보율 계산이 실패" in run.reason
    assert run.created_scenario_id is not None and run.filtered_revision_id is None
    assert repository.latest_official_release().release_no == 1  # type: ignore[union-attr]


def test_when_every_process_is_off_nothing_is_published(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": _source(low_available=[(name, 202604) for name in ALL_PROCESSES])},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_PUBLISH_SKIPPED, "judge")
    assert run.reason is not None and "남는 공정이 없어" in run.reason
    assert run.filtered_revision_id is None and run.auto_off_count == 3
    rows = repository.list_auto_official_update_exclusions(run_ids=[run.run_id])
    assert {row.process for row in rows} == set(ALL_PROCESSES)
    assert all(row.filtered_revision_id is None for row in rows)
    assert repository.latest_official_release().release_no == 1  # type: ignore[union-attr]


def test_a_failed_publish_check_keeps_the_filtered_revision(
    repository: DuckDBScenarioRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    _official_w40(repository)
    real = full_capacity_outcome
    calls: list[int] = []

    def fail_on_publish_check(
        scenario_tables: object, reference_tables: object, *, route_exceptions: RouteLoadDeclaration
    ) -> CapacityOutcome:
        calls.append(1)
        if len(calls) == 1:
            return real(
                scenario_tables,  # type: ignore[arg-type]
                reference_tables,  # type: ignore[arg-type]
                route_exceptions=route_exceptions,
            )
        return CapacityOutcome(None, None, "RQ_RUN_RATE 시험 오류")

    monkeypatch.setattr(runner, "full_capacity_outcome", fail_on_publish_check)
    fake = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_PUBLISH_SKIPPED, "publish")
    assert run.reason is not None and "RQ_RUN_RATE 시험 오류" in run.reason
    assert run.filtered_revision_id is not None and run.official_release_no is None
    assert repository.latest_official_release().release_no == 1  # type: ignore[union-attr]


def test_the_round_judges_and_checks_with_the_saved_route_exception_declaration(
    repository: DuckDBScenarioRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    """부하 예외 선언은 판정 앞에서 저장소로 한 번 읽어 판정과 발행 검사가 같은 판으로 셈한다(배경
    스레드라 캐시 래퍼 없이). 실행 기록 사유 · 리비전 2 · 공식버전 메모 끝에 「부하 예외 판 n」 이
    붙고 공정 이름은 싣지 않는다 — 선언이 없으면 조각이 없다(앞 시험들의 사유 그대로)."""
    _official_w40(repository)
    declaration = {WAFER: BUFFER_X_CORE_CHIP}
    repository.append_route_load_exceptions(
        expected_seq=0, entries=declaration, applied_by=None, source_place="test"
    )
    real = full_capacity_outcome
    seen: list[dict[str, str]] = []

    def spy(
        scenario_tables: object, reference_tables: object, *, route_exceptions: RouteLoadDeclaration
    ) -> CapacityOutcome:
        seen.append(dict(route_exceptions))
        return real(
            scenario_tables,  # type: ignore[arg-type]
            reference_tables,  # type: ignore[arg-type]
            route_exceptions=route_exceptions,
        )

    monkeypatch.setattr(runner, "full_capacity_outcome", spy)
    fake = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))

    run = _run(repository, fake)

    assert seen == [declaration, declaration]
    assert run.status == STATUS_PUBLISHED and run.reason is not None
    head, _warning = runner.split_published_reason(run.reason)
    assert head.endswith(" · 부하 예외 판 1")
    assert WAFER not in run.reason
    release = repository.latest_official_release()
    assert release is not None and release.note is not None
    assert release.note.endswith(" · 부하 예외 판 1")
    filtered = repository.load_revision(str(run.filtered_revision_id))
    assert filtered.revision.note is not None
    assert filtered.revision.note.endswith(" · 부하 예외 판 1")


def test_uncounted_demand_is_published_with_its_count_in_the_run_log(
    repository: DuckDBScenarioRepository,
) -> None:
    """소요대수에 들지 않은 수요는 발행을 막지 않고 실행 기록 사유 끝에 건수로 남는다(리뷰 load R7).

    화면 발행이 성공 문구 밑에 띄우는 경고와 같은 문장(시나리오 전체 기간)이다. 공식버전 메모는
    자동 갱신 메모 그대로 둔다 — 화면 발행도 메모는 지정한 사람의 글 그대로다.
    """
    _official_w40(repository)
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": _source(blank_first_plan=True)},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage, run.official_release_no) == (STATUS_PUBLISHED, "done", 2)
    assert run.reason is not None
    memo, warning = run.reason.split(". ", 1)
    assert memo == (
        "공식 v2 지정 · W41 SIM-W41 · "
        "자동 갱신 · 기준 확보율 80% · off 0공정 · 이어받은 수동 off 0공정"
    )
    assert warning.startswith("소요대수에 들지 않은 수요가 있습니다(시나리오 전체 기간) — ")
    assert "생산수량이 비어 계획 없음으로 본 계획 1건" in warning
    # 실행 기록 표의 칸에도 실린다 — Markdown 굵게 표시를 떼고 남긴다.
    assert "확보율이 실제보다 높게" in warning and "**" not in warning
    # 「지금 실행」 결과가 성공 알림 뒤 경고로 따로 내도록 사유를 그대로 다시 가른다.
    assert runner.split_published_reason(run.reason) == (memo, warning)
    release = repository.latest_official_release()
    assert release is not None
    assert release.note == "자동 갱신 · 기준 확보율 80% · off 0공정 · 이어받은 수동 off 0공정"


def test_blank_cs_rows_are_dropped_and_named_in_the_run_log_apart_from_the_warning(
    repository: DuckDBScenarioRepository,
) -> None:
    """자동 갱신도 화면 등록과 같이 CS 가 빈 행은 빼고 저장한다(2026-10-27 사용자 결정).

    뺀 수는 리비전 1 메모 끝과 실행 기록 사유의 발행 줄 끝에 남고, 소요대수 밖 수요 경고와는
    섞이지 않는다 — 「지금 실행」 결과가 사유를 다시 갈라 경고만 따로 띄운다. 공식버전이 되는
    리비전 2 와 발행 메모에도 같은 조각이 붙어, 공식버전 목록만 보는 사람도 원천 일부를 뺀 판인
    줄 안다.
    """
    _official_w40(repository)
    frame = _source(blank_first_plan=True)
    plans = frame.index[frame["계획기초정보여부"].eq("Y")]
    routes = frame.index[frame["계획기초정보여부"].eq("N")]
    frame.loc[plans[-1], "CS"] = pd.NA
    frame.loc[routes[-1], "CS"] = "  "
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": frame},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_PUBLISHED, "done")
    assert run.reason is not None
    head, warning = runner.split_published_reason(run.reason)
    assert head.startswith("공식 v2 지정 · W41 SIM-W41 · 자동 갱신 · ")
    memo = "CS 빈 행 2개(계획 1행 · 경로 1행) 뺌"
    assert head.endswith(f" · {memo}")
    assert head.count(memo) == 1
    assert warning.startswith("소요대수에 들지 않은 수요가 있습니다(시나리오 전체 기간) — ")
    assert "CS 빈 행" not in warning
    base = repository.load_revision(str(run.base_revision_id))
    assert base.revision.note is not None
    assert base.revision.note.endswith(f"상세 조회기간 2026-10-05 ~ 2026-10-15 · {memo}")
    filtered = repository.load_revision(str(run.filtered_revision_id))
    release = repository.latest_official_release()
    assert release is not None
    auto_memo = "자동 갱신 · 기준 확보율 80% · off 0공정 · 이어받은 수동 off 0공정"
    assert filtered.revision.note == release.note == f"{auto_memo} · {memo}"
    assert base.tables["RQ_PKG_PLAN"]["양산구분"].notna().all()
    assert repository.load_source_row_count(base.scenario.scenario_id) == len(SEED_SOURCE)


def test_the_run_reason_and_official_note_carry_custom_and_conflict_memos(
    repository: DuckDBScenarioRepository,
) -> None:
    """자동 갱신도 화면 등록과 같은 원천 조각 — CUSTOM 원천 대조(BigDataQuery 등록이면 늘)와
    업무 키 충돌 — 을 리비전 1 메모, 실행 기록 사유의 발행 줄 끝(CS 빈 행 조각 앞), 리비전 2 ·
    공식버전 메모에 남긴다(설계 B-stop §2). 소요대수 밖 수요 경고와 섞이지 않는다 — 대조 조각 안의
    「—」 가 사유를 가르지 않는다. 합성 시드 — 샘플 관측."""
    _official_w40(repository)
    frame = _source(blank_first_plan=True)
    plans = frame.index[frame["계획기초정보여부"].eq("Y")]
    routes = frame.index[frame["계획기초정보여부"].eq("N")]
    twin = frame.loc[[plans[-2]]].copy()
    twin["생산수량"] = pd.to_numeric(twin["생산수량"]) + 1
    frame = pd.concat([frame, twin], ignore_index=True)
    frame.loc[routes[-1], "CS"] = "  "
    cells = frame.groupby(["Capa Code", "생산계획년월"]).size().rename("행수").reset_index()
    cells["CUSTOM"] = "DEMO_CUSTOM_" + cells["Capa Code"].astype(str)
    cells["행수"] = cells["행수"].mask(cells.index == 0, cells["행수"] + 1)
    check = attach_custom_values(frame, cells.loc[:, list(CUSTOM_SOURCE_COLUMNS)])[1]
    assert check.warns
    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-W41",
            simulation_name="PSM W41",
            source_type="BIGDATAQUERY",
            frame=frame,
        ),
        repository.load_global_display_order().rules,
    )
    conflict_memo = reference_conflict_memo(prepared.reference_conflicts)
    assert conflict_memo.startswith("업무 키 충돌 ")
    blank_memo = prepared.blank_cs.memo()
    assert blank_memo.startswith("CS 빈 행 1개(")
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": frame},
        checks={"SIM-W41": check},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_PUBLISHED, "done")
    assert run.reason is not None
    pieces = f"{check.memo()} · {conflict_memo} · {blank_memo}"
    head, warning = runner.split_published_reason(run.reason)
    assert head.startswith("공식 v2 지정 · W41 SIM-W41 · 자동 갱신 · ")
    assert head.endswith(f" · {pieces}")
    assert warning.startswith("소요대수에 들지 않은 수요가 있습니다(시나리오 전체 기간) — ")
    assert check.memo() not in warning and conflict_memo not in warning
    base = repository.load_revision(str(run.base_revision_id))
    assert base.revision.note is not None
    assert base.revision.note.endswith(f"상세 조회기간 2026-10-05 ~ 2026-10-15 · {pieces}")
    filtered = repository.load_revision(str(run.filtered_revision_id))
    release = repository.latest_official_release()
    assert release is not None
    auto_memo = "자동 갱신 · 기준 확보율 80% · off 0공정 · 이어받은 수동 off 0공정"
    assert filtered.revision.note == release.note == f"{auto_memo} · {pieces}"


def test_a_source_with_every_cs_blank_stops_at_registration_with_the_reason(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    frame = _source()
    frame["CS"] = pd.NA
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": frame},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_ERROR, "register")
    assert run.reason is not None and "CS 가 모두 비어" in run.reason
    assert run.created_scenario_id is None
    assert repository.latest_official_release().release_no == 1  # type: ignore[union-attr]


def test_a_scheduled_day_runs_once_and_manual_runs_always_run(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    fake = FakeBigDataQuery(_catalog(("PSM W39", "SIM-W39", "2026-10-01 09:00:00")))

    first = run_auto_official_update(
        repository, trigger=TRIGGER_SCHEDULED, sources=fake.sources, clock=_clock
    )
    again = run_auto_official_update(
        repository, trigger=TRIGGER_SCHEDULED, sources=fake.sources, clock=_clock
    )
    other_day = run_auto_official_update(
        repository,
        trigger=TRIGGER_SCHEDULED,
        run_day=date(2026, 10, 16),
        sources=fake.sources,
        clock=_clock,
    )
    manual = [
        run_auto_official_update(
            repository, trigger=TRIGGER_MANUAL, sources=fake.sources, clock=_clock
        )
        for _ in range(2)
    ]

    assert first.run is not None and first.run.run_key == "scheduled:2026-10-15"
    assert (again.run, again.not_run_reason) == (None, ALREADY_CLAIMED_MESSAGE)
    assert other_day.run is not None and other_day.run.run_date == date(2026, 10, 16)
    assert all(result.run is not None for result in manual)
    assert len(repository.list_auto_official_update_runs()) == 4


def test_overlapping_runs_in_one_process_do_not_claim(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    fake = FakeBigDataQuery(_catalog())
    started = threading.Event()
    release = threading.Event()

    def slow_catalog(window: QueryWindow) -> pd.DataFrame:
        started.set()
        release.wait(timeout=10)
        return fake.fetch_catalog(window)

    results: list[object] = []
    worker = threading.Thread(
        target=lambda: results.append(
            run_auto_official_update(
                repository,
                trigger=TRIGGER_SCHEDULED,
                sources=AutoUpdateSources(
                    fetch_catalog=slow_catalog, detail_provider=fake.provider
                ),
                clock=_clock,
            )
        )
    )
    worker.start()
    try:
        assert started.wait(timeout=10)
        overlapping = run_auto_official_update(
            repository, trigger=TRIGGER_MANUAL, sources=fake.sources, clock=_clock
        )
    finally:
        release.set()
        worker.join(timeout=30)

    assert (overlapping.run, overlapping.not_run_reason) == (None, BUSY_MESSAGE)
    assert len(results) == 1
    assert len(repository.list_auto_official_update_runs()) == 1


def test_a_catalog_failure_is_recorded_with_its_stage(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)

    def unavailable(window: QueryWindow) -> pd.DataFrame:
        raise RuntimeError("현재 환경에 bigdataquery 패키지가 없습니다.")

    result = run_auto_official_update(
        repository,
        trigger=TRIGGER_MANUAL,
        sources=AutoUpdateSources(fetch_catalog=unavailable),
        clock=_clock,
    )

    assert result.run is not None
    assert (result.run.status, result.run.stage) == (STATUS_ERROR, "catalog")
    assert result.run.reason == (
        "목록 조회 단계에서 멈췄습니다 — 현재 환경에 bigdataquery 패키지가 없습니다."
    )
    assert result.run.finished_at == NOW


def test_a_run_without_the_custom_table_variable_fails_in_register_and_the_next_run_retries_the_code(  # noqa: E501 — 이름이 설계 그대로다
    repository: DuckDBScenarioRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CUSTOM 원천 표 환경변수가 없으면 실제 상세 조회 공급자(`bigdataquery_detail_provider`)가
    패키지를 부르기 전에 멈춰 회차가 등록 단계 오류로 끝난다. 시나리오를 만들지 않아 받은 코드에
    들지 않으므로 변수를 넣은 다음 회차가 같은 코드를 다시 받는다. 가짜는 조회 실행 자리(패키지)
    뿐이다."""
    _official_w40(repository)
    catalog = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))
    main = _source()
    cells = main.groupby(["Capa Code", "생산계획년월"]).size().rename("행수").reset_index()
    custom = cells.assign(CUSTOM="DEMO_CUSTOM_A").loc[:, list(CUSTOM_SOURCE_COLUMNS)]
    table = DEMO_CUSTOM_TABLE
    asked: list[str] = []
    loads: list[str] = []

    def get_data(*, param: str, **_kwargs: object) -> pd.DataFrame:
        asked.append(param)
        return (custom if table in param else main).copy()

    def load() -> SimpleNamespace:
        loads.append("bigdataquery")
        return SimpleNamespace(getData=get_data)

    monkeypatch.setattr(adapter, "load_bigdataquery_module", load)
    monkeypatch.delenv(adapter.BDQ_CUSTOM_TABLE_ENV)
    sources = AutoUpdateSources(fetch_catalog=catalog.fetch_catalog)
    assert sources.detail_provider is runner.bigdataquery_detail_provider

    first = run_auto_official_update(
        repository, trigger=TRIGGER_MANUAL, sources=sources, clock=_clock
    ).run

    assert first is not None
    assert (first.status, first.stage) == (STATUS_ERROR, "register")
    assert first.reason is not None
    assert first.reason.startswith(
        f"상세 조회·등록 단계에서 멈췄습니다 — {adapter.CUSTOM_TABLE_MISSING}"
    )
    assert first.created_scenario_id is None
    assert (loads, asked) == ([], [])
    assert runner.received_codes(repository) == set()

    monkeypatch.setenv(adapter.BDQ_CUSTOM_TABLE_ENV, table)
    second = run_auto_official_update(
        repository, trigger=TRIGGER_MANUAL, sources=sources, clock=_clock
    ).run

    assert second is not None
    assert (second.simulation_code, second.status) == ("SIM-W41", STATUS_PUBLISHED)
    assert second.created_scenario_id is not None
    assert asked == [adapter.build_custom_query("SIM-W41"), asked[1]]
    assert "'SIM-W41'" in asked[1]
    assert runner.received_codes(repository) == {"SIM-W41"}


def test_a_switched_off_run_registers_blank_parts_and_carries_the_switch_memo(
    repository: DuckDBScenarioRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CUSTOM 원천 끄개(`CAPA_BDQ_CUSTOM_SOURCE=off`)를 내리면 실제 상세 조회 공급자
    (`bigdataquery_detail_provider`)가 CUSTOM 원천 표를 묻지 않고(변수가 없어도) 모든 부품을 구분
    없음으로 등록한다. 자동 갱신은 그대로 공식으로 올리고(2026-11-24 사용자 답 Q2 (가))
    「CUSTOM 원천 붙이지 않음」 조각이 리비전 1 메모 · 실행 기록 사유의 발행 줄 쪽 · 리비전 2 ·
    공식버전 메모에 남는다(끄개 이름은 없다). 가짜는 조회 실행 자리(패키지)뿐이다. 합성 시드 —
    샘플 관측."""
    _official_w40(repository)
    catalog = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))
    main = _source()
    asked: list[str] = []

    def get_data(*, param: str, **_kwargs: object) -> pd.DataFrame:
        asked.append(param)
        return main.copy()

    monkeypatch.setattr(
        adapter, "load_bigdataquery_module", lambda: SimpleNamespace(getData=get_data)
    )
    monkeypatch.delenv(adapter.BDQ_CUSTOM_TABLE_ENV)
    monkeypatch.setenv(adapter.BDQ_CUSTOM_SOURCE_ENV, "off")
    sources = AutoUpdateSources(fetch_catalog=catalog.fetch_catalog)
    assert sources.detail_provider is runner.bigdataquery_detail_provider

    run = run_auto_official_update(
        repository, trigger=TRIGGER_MANUAL, sources=sources, clock=_clock
    ).run

    assert run is not None
    assert (run.simulation_code, run.status, run.stage) == ("SIM-W41", STATUS_PUBLISHED, "done")
    [query] = asked
    assert "'SIM-W41'" in query and DEMO_CUSTOM_TABLE not in query
    assert run.reason is not None
    head, _warning = runner.split_published_reason(run.reason)
    assert head.startswith("공식 v2 지정 · W41 SIM-W41 · 자동 갱신 · ")
    assert f" · {SWITCHED_OFF_MEMO}" in head
    assert adapter.BDQ_CUSTOM_SOURCE_ENV not in run.reason
    base = repository.load_revision(str(run.base_revision_id))
    assert base.revision.note is not None
    assert f"상세 조회기간 2026-10-05 ~ 2026-10-15 · {SWITCHED_OFF_MEMO}" in base.revision.note
    assert set(repository.load_source_data(base.scenario.scenario_id)["CUSTOM"]) == {CUSTOM_BLANK}
    filtered = repository.load_revision(str(run.filtered_revision_id))
    release = repository.latest_official_release()
    assert release is not None
    assert filtered.revision.note == release.note
    assert release.note is not None and f" · {SWITCHED_OFF_MEMO}" in release.note


class _PackageError(Exception):
    """사내 패키지 예외 종류 흉내 — 문구에 조회한 표 이름을 싣는다."""


@pytest.mark.parametrize("record_fails", [False, True], ids=["회차 멈춤 줄", "기록 실패 줄"])
def test_a_custom_query_failure_keeps_the_table_name_out_of_the_log(
    repository: DuckDBScenarioRepository,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    record_fails: bool,
) -> None:
    """CUSTOM 원천 표 조회가 실패하면 실행 기록 사유가 표 이름을 가리듯 로그도 감싼 패키지
    원문(`__cause__` — 표 이름이 그대로 든다)을 싣지 않는다. 회차 멈춤 줄과, 그 실패를 기록하지
    못했을 때의 줄(그 예외의 문맥이 조회 실패다) 모두다. 합성 표 이름이다."""
    _official_w40(repository)
    catalog = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))
    named = f"'{DEMO_CUSTOM_TABLE.upper()}' (table {DEMO_CUSTOM_TABLE.split('.')[-1].title()})"

    def get_data(*, param: str, **_kwargs: object) -> pd.DataFrame:
        raise _PackageError(f"AnalysisException: Could not resolve table reference: {named}")

    monkeypatch.setattr(
        adapter, "load_bigdataquery_module", lambda: SimpleNamespace(getData=get_data)
    )
    if record_fails:

        def refuse(*_args: object, **_kwargs: object) -> None:
            raise RuntimeError("실행 기록을 쓰지 못함")

        monkeypatch.setattr(runner._RunLog, "finish", refuse)
    caplog.set_level(logging.ERROR, logger=runner.__name__)

    run = run_auto_official_update(
        repository,
        trigger=TRIGGER_MANUAL,
        sources=AutoUpdateSources(fetch_catalog=catalog.fetch_catalog),
        clock=_clock,
    ).run

    logged = caplog.text.casefold()
    schema, name = DEMO_CUSTOM_TABLE.casefold().split(".")
    assert "단계에서 멈췄습니다" in caplog.text
    assert schema not in logged and name not in logged
    assert ("실패를 기록하지 못했습니다" in caplog.text) is record_fails
    assert run is not None
    if not record_fails:
        assert (run.status, run.stage) == (STATUS_ERROR, "register")
        assert run.reason is not None and adapter.CUSTOM_TABLE_MASK in run.reason
        assert schema not in run.reason.casefold() and name not in run.reason.casefold()


def test_a_registration_failure_keeps_nothing_half_made(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    # 같은 이름의 다른 코드 시나리오가 이미 있다 — 이름 중복으로 저장이 막힌다.
    _register(
        repository, code="SIM-OTHER", name="PSM W41", registered_at=datetime(2026, 10, 1, 9, 0)
    )
    repository.rename_scenario(
        next(
            item.scenario_id
            for item in repository.list_scenarios()
            if item.source_simulation_code == "SIM-OTHER"
        ),
        "PSM W41 (SIM-W41)",
    )
    fake = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_ERROR, "register")
    assert run.reason is not None and "같은 이름의 시나리오" in run.reason
    assert run.created_scenario_id is None
    assert len(repository.list_scenarios()) == 2


def test_an_unexpected_error_names_its_type(repository: DuckDBScenarioRepository) -> None:
    _official_w40(repository)

    def broken_provider(request: DetailRequest) -> CoreDataProvider:
        raise TypeError("예상하지 못한 결함")

    result = run_auto_official_update(
        repository,
        trigger=TRIGGER_MANUAL,
        sources=AutoUpdateSources(
            fetch_catalog=FakeBigDataQuery(
                _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00"))
            ).fetch_catalog,
            detail_provider=broken_provider,
        ),
        clock=_clock,
    )

    assert result.run is not None
    assert result.run.status == STATUS_ERROR and result.run.stage == "register"
    assert result.run.reason == "상세 조회·등록 단계에서 멈췄습니다 — TypeError: 예상하지 못한 결함"


def test_a_failing_cache_clear_after_publishing_still_counts_as_published(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)

    def failing_clear() -> None:
        raise RuntimeError("캐시 정리 실패")

    run = _run(
        repository,
        FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00"))),
        after_publish=failing_clear,
    )

    assert run.status == STATUS_PUBLISHED


def test_the_keyword_and_threshold_come_from_the_saved_settings(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)
    repository.replace_auto_official_update_settings(
        AutoUpdateConfig(enabled=True, check_time=NOW.time(), keyword="WEEKLY", threshold=0.5),
        expected_version=0,
    )
    fake = FakeBigDataQuery(
        _catalog(
            ("PSM W43", "SIM-PSM", "2026-10-14 09:00:00"),
            ("weekly W41", "SIM-WEEKLY", "2026-10-12 09:00:00"),
        ),
        frames={"SIM-WEEKLY": _source(low_available=[(WAFER, 202603)])},
    )

    run = _run(repository, fake)

    assert (run.keyword, run.threshold, run.settings_version) == ("WEEKLY", 0.5, 1)
    assert run.simulation_code == "SIM-WEEKLY"
    release = repository.latest_official_release()
    assert release is not None and release.note is not None
    assert "기준 확보율 50%" in release.note


def test_runs_cut_off_by_a_stopped_app_are_closed(repository: DuckDBScenarioRepository) -> None:
    run_id = repository.claim_auto_official_update_run(
        run_key="scheduled:2026-10-14",
        trigger_kind=TRIGGER_SCHEDULED,
        run_date=date(2026, 10, 14),
        started_at=datetime(2026, 10, 14, 7, 0),
        keyword="PSM",
        threshold=0.8,
        settings_version=0,
    )
    assert run_id is not None

    closed = abandon_interrupted_runs(repository, started_before=NOW, now=NOW)

    run = repository.load_auto_official_update_run(run_id)
    assert closed == 1 and run.status == STATUS_ERROR
    assert run.reason == runner.INTERRUPTED_REASON


# ---------------------------------------------------------------------------
# 리뷰에서 재현한 잘못된 발행(2026-10-15)
# ---------------------------------------------------------------------------


def _clone(repository: DuckDBScenarioRepository, snapshot: ScenarioSnapshot) -> ScenarioSnapshot:
    """「복제」와 같은 꼴 — 부모 없는 새 시나리오, 세션 프리셋 그대로."""
    return repository.create_scenario(
        ScenarioCreate(
            scenario_name="PSM W41 사람 수정본",
            source_simulation_code="CLONE-1",
            source_simulation_name="PSM W41 사람 수정본",
            source_type=runner.CLONE_SOURCE_TYPE,
            pipeline_version="duckdb-rq-snapshot-v3",
            source_registered_at=datetime(2026, 10, 12, 9, 0),
        ),
        snapshot.tables,
        snapshot.preset,
        source_data=None,
        revision_tables={name: snapshot.tables[name] for name in REVISION_TABLES},
        revision_name="복제",
    )


def test_an_auto_off_carried_into_a_clone_is_judged_again(
    repository: DuckDBScenarioRepository,
) -> None:
    """자동 리비전 2 를 복제해 공식으로 지정해도 그 자동 off 는 사람이 끈 공정이 되지 않는다."""
    _official_w40(repository)
    first = _run(
        repository,
        FakeBigDataQuery(
            _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
            frames={"SIM-W41": _source(low_available=[(WAFER, 202603)])},
        ),
    )
    clone = _clone(repository, repository.load_revision(str(first.filtered_revision_id)))
    assert WAFER not in clone.preset.included_processes
    _publish(repository, clone)

    second = _run(
        repository,
        FakeBigDataQuery(_catalog(("PSM W42", "SIM-W42", "2026-10-14 09:00:00"))),
    )

    assert second.status == STATUS_PUBLISHED
    assert (second.auto_off_count, second.inherited_off_count) == (0, 0)
    filtered = repository.load_revision(str(second.filtered_revision_id))
    assert filtered.preset.included_processes == ALL_PROCESSES
    # HOME 표지도 복제본에서 같은 근거를 읽는다.
    marks = runner.auto_off_marks(
        repository, clone.scenario.scenario_id, clone.revision.revision_id
    )
    assert marks == {WAFER: "자동 off(확보율 0%, 26.03)"}


def test_a_manual_off_in_a_clone_is_still_inherited(repository: DuckDBScenarioRepository) -> None:
    """복제본에서 사람이 더 뺀 공정(가장 최근 자동 회차가 빼지 않은 것)은 그대로 이어받는다."""
    _official_w40(repository)
    first = _run(
        repository,
        FakeBigDataQuery(
            _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
            frames={"SIM-W41": _source(low_available=[(WAFER, 202603)])},
        ),
    )
    auto_revision = repository.load_revision(str(first.filtered_revision_id))
    narrowed = _save_filtered(repository, auto_revision, (FINAL,))
    _publish(repository, _clone(repository, narrowed))

    second = _run(
        repository,
        FakeBigDataQuery(_catalog(("PSM W42", "SIM-W42", "2026-10-14 09:00:00"))),
    )

    assert (second.auto_off_count, second.inherited_off_count) == (0, 1)
    filtered = repository.load_revision(str(second.filtered_revision_id))
    assert filtered.preset.included_processes == (FINAL, WAFER)


def test_a_received_code_is_not_received_again_after_its_scenario_is_deleted(
    repository: DuckDBScenarioRepository,
) -> None:
    """사람이 자동 발행을 되돌리고 그 시나리오를 지워도 다음 회차가 같은 코드를 되살리지 않는다."""
    w40 = _official_w40(repository)
    fake = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))
    first = _run(repository, fake)
    assert first.status == STATUS_PUBLISHED
    _publish(repository, w40)
    repository.archive_scenario(str(first.created_scenario_id))
    repository.delete_scenario(str(first.created_scenario_id))

    second = _run(repository, fake)

    assert second.status == STATUS_SKIPPED
    assert second.reason is not None
    assert "1건은 자동 갱신이 이미 받았다가 시나리오가 지워진 코드" in second.reason
    assert len(fake.requests) == 1
    latest = repository.latest_official_release()
    assert latest is not None and latest.scenario_id == w40.scenario.scenario_id
    assert runner.received_codes(repository) == {"SIM-W41"}


def test_a_newer_official_version_set_during_the_round_is_not_overwritten(
    repository: DuckDBScenarioRepository,
) -> None:
    """회차 도중 사람이 더 새 주차를 공식 지정하면 옛 기준으로 고른 코드를 그 위에 덮지 않는다."""
    _official_w40(repository)
    fake = FakeBigDataQuery(_catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))

    def provider_meanwhile_published(request: DetailRequest) -> CoreDataProvider:
        newer = _register(
            repository, code="SIM-W42", name="PSM W42", registered_at=datetime(2026, 10, 14, 9, 0)
        )
        _publish(repository, newer)
        return fake.provider(request)

    run = run_auto_official_update(
        repository,
        trigger=TRIGGER_MANUAL,
        sources=AutoUpdateSources(
            fetch_catalog=fake.fetch_catalog, detail_provider=provider_meanwhile_published
        ),
        clock=_clock,
    ).run

    assert run is not None
    assert (run.status, run.stage) == (STATUS_PUBLISH_SKIPPED, "publish")
    assert run.reason is not None and "회차 도중 공식버전이 바뀌어(공식 v1 → v2)" in run.reason
    # 새 회차의 사유는 화면 낱말 「지정」 으로 적는다(검수 보드 sc-runner-word — 옛 기록은 그대로).
    assert "발행" not in run.reason
    assert run.filtered_revision_id is not None and run.official_release_no is None
    latest = repository.latest_official_release()
    assert latest is not None and latest.release_no == 2
    assert latest.source_simulation_code == "SIM-W42"


def test_a_guarded_publish_refuses_when_the_latest_official_moved(
    repository: DuckDBScenarioRepository,
) -> None:
    w40 = _official_w40(repository)

    with pytest.raises(OfficialReleaseMoved, match="공식 v0 → v1"):
        repository.publish_official_revision(
            w40.scenario.scenario_id,
            w40.revision.revision_id,
            release_name="다시",
            expected_latest_release_no=0,
        )

    release = repository.publish_official_revision(
        w40.scenario.scenario_id,
        w40.revision.revision_id,
        release_name="다시",
        expected_latest_release_no=1,
    )
    assert release.release_no == 2


def test_only_processes_without_a_rate_left_is_not_published(
    repository: DuckDBScenarioRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    """남는 공정이 모두 확보율 행이 없는 공정이면 B/N 이 빈 공식버전이 된다 — 발행하지 않는다."""
    _official_w40(repository)
    real = rules.process_minimum_rates

    def without_final(securement: pd.DataFrame) -> tuple[ProcessMinimum, ...]:
        # FINAL 은 `RQ_REQB` 에만 있고 확보율 행이 없는 공정인 셈이다.
        return tuple(minimum for minimum in real(securement) if minimum.process != FINAL)

    monkeypatch.setattr(runner, "process_minimum_rates", without_final)
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": _source(low_available=[(CHIP, 202603), (WAFER, 202603)])},
    )

    run = _run(repository, fake)

    assert (run.status, run.stage) == (STATUS_PUBLISH_SKIPPED, "judge")
    assert run.reason is not None
    assert "남는 공정 1개가 모두 확보율로 판정할 수 없는 공정" in run.reason
    assert "등록한 시나리오 「PSM W41 (SIM-W41)」은 남겼습니다" in run.reason
    assert run.filtered_revision_id is None
    assert repository.latest_official_release().release_no == 1  # type: ignore[union-attr]


def test_a_system_exit_in_a_round_is_recorded_and_raised_again(
    repository: DuckDBScenarioRepository,
) -> None:
    """Exception 밖의 예외도 실제 사유로 남긴다. 실행 흐름은 삼키지 않고, 잠금은 풀린다."""
    _official_w40(repository)

    def exiting_provider(request: DetailRequest) -> CoreDataProvider:
        raise SystemExit("사내 패키지가 끝냈다")

    with pytest.raises(SystemExit):
        run_auto_official_update(
            repository,
            trigger=TRIGGER_MANUAL,
            sources=AutoUpdateSources(
                fetch_catalog=FakeBigDataQuery(
                    _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00"))
                ).fetch_catalog,
                detail_provider=exiting_provider,
            ),
            clock=_clock,
        )

    [run] = repository.list_auto_official_update_runs()
    assert (run.status, run.stage) == (STATUS_ERROR, "register")
    assert run.reason == "상세 조회·등록 단계에서 멈췄습니다 — SystemExit: 사내 패키지가 끝냈다"
    again = run_auto_official_update(
        repository,
        trigger=TRIGGER_MANUAL,
        sources=FakeBigDataQuery(_catalog()).sources,
        clock=_clock,
    )
    assert again.run is not None


def test_a_manual_token_names_the_round_so_the_screen_can_find_it(
    repository: DuckDBScenarioRepository,
) -> None:
    _official_w40(repository)

    run = _run(repository, FakeBigDataQuery(_catalog()), manual_token="abc123")

    assert run.run_key.endswith(":abc123")
    found = repository.find_manual_auto_official_update_run("abc123")
    assert found is not None and found.run_id == run.run_id
    assert repository.find_manual_auto_official_update_run("zzz") is None
    assert repository.find_manual_auto_official_update_run("%") is None
