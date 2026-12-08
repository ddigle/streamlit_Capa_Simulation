# Purpose: 자동 갱신의 자동 off 판정이 그 달 미적용(가용 0 · 소요 > 0 · 확보율 0) 달을 빼는지 본다.

"""자동 off 도 「0% 달 빼고 판정」 (2026-12-08 사용자 답).

HOME Capa LOB 의 B/N 순위는 가용대수 0 · 소요대수 > 0 · 확보율 0 인 (달, 공정)을 그 달
미적용으로 보고 그 달에만 뺀다. 자동 갱신의 자동 off 가 그 달까지 최저 확보율로 세면 가용 0 달
하나로 공정이 통째로 꺼져, 자동 갱신이 낸 공식버전의 HOME 에서는 다른 달에서도 그 공정이 B/N
에서 빠진다. 그래서 자동 off 판정도 HOME 순위와 같은 함수(`dashboard.unapplied_process_months`)로
그 달을 빼고 센다. 모든 달이 빠진 공정은 판정할 달이 없어 끄지 않는다.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from auto_update_fakes import ALL_PROCESSES, WAFER, FakeBigDataQuery, new_repository
from auto_update_fakes import catalog_frame as _catalog
from auto_update_fakes import fixed_clock as _clock
from auto_update_fakes import official_w40 as _official_w40
from auto_update_fakes import source_frame as _source

import capa_simulation.services.auto_official_update as rules
from capa_simulation.auto_official_update_runner import run_auto_official_update
from capa_simulation.services import dashboard
from capa_simulation.services.auto_official_update import (
    DEFAULT_THRESHOLD,
    STATUS_PUBLISH_SKIPPED,
    STATUS_PUBLISHED,
    TRIGGER_MANUAL,
    ProcessMinimum,
    auto_off_processes,
    included_after_off,
    process_minimum_rates,
)
from capa_simulation.services.dashboard import (
    build_monthly_bottleneck_ranking,
    build_monthly_bottlenecks_from_ranking,
)
from capa_simulation.services.securement_rate import calculate_securement_rate

PROCESSES = ("DEMO_A", "DEMO_B")
MONTHS = [202601, 202601, 202602, 202602]


def _rates(available: list[float], required: list[float]) -> pd.DataFrame:
    """26.01 · 26.02 두 달 × DEMO_A · DEMO_B 의 원 확보율 프레임(자동 갱신이 판정에 받는 꼴)."""
    return calculate_securement_rate(
        pd.DataFrame({"생산계획년월": MONTHS, "공정": list(PROCESSES) * 2, "가용대수": available}),
        pd.DataFrame({"생산계획년월": MONTHS, "공정": list(PROCESSES) * 2, "소요대수": required}),
    )


def _off(rates: pd.DataFrame) -> tuple[ProcessMinimum, ...]:
    return auto_off_processes(process_minimum_rates(rates), DEFAULT_THRESHOLD, PROCESSES)


def _off_any(rates: pd.DataFrame) -> tuple[ProcessMinimum, ...]:
    return auto_off_processes(process_minimum_rates(rates), DEFAULT_THRESHOLD, ("DEMO_A",))


def _top(rates: pd.DataFrame, included: list[str]) -> dict[int, str]:
    ranking = build_monthly_bottleneck_ranking(rates, included)
    top = build_monthly_bottlenecks_from_ranking(ranking)
    return dict(zip(top["생산계획년월"].astype(int), top["공정"], strict=True))


def test_the_judgment_uses_the_home_ranking_function() -> None:
    """두 벌로 짓지 않는다 — HOME 순위가 쓰는 판정 함수를 그대로 부른다."""
    assert vars(rules)["unapplied_process_months"] is dashboard.unapplied_process_months


def test_an_unapplied_month_does_not_turn_the_process_off() -> None:
    """반박 R1 사례 — DEMO_A 는 26.01 가용 0(미적용) · 26.02 85% 다."""
    rates = _rates([0.0, 9.0, 8.5, 9.0], [3.0, 10.0, 10.0, 10.0])
    assert _top(rates, list(PROCESSES))[202602] == "DEMO_A"

    assert process_minimum_rates(rates) == (
        ProcessMinimum("DEMO_A", 0.85, 202602),
        ProcessMinimum("DEMO_B", 0.9, 202601),
    )
    off = {minimum.process for minimum in _off(rates)}
    assert off == set()
    included = included_after_off(PROCESSES, off, ())
    # 자동 갱신이 낸 공식버전 프리셋으로 그려도 26.02 B/N 은 DEMO_A 다(그 달에서만 빠짐).
    assert _top(rates, list(included)) == {202601: "DEMO_B", 202602: "DEMO_A"}


def test_another_month_below_the_threshold_still_turns_it_off() -> None:
    """가용 0 달은 빼되 다른 달이 기준 미만이면 여전히 off — 근거는 그 다른 달이다."""
    rates = _rates([0.0, 9.0, 5.0, 9.0], [3.0, 10.0, 10.0, 10.0])

    assert _off(rates) == (ProcessMinimum("DEMO_A", 0.5, 202602),)


def test_a_process_unapplied_in_every_month_stays_on() -> None:
    """모든 달이 그 달 미적용이면 판정할 달이 없다 — 끄지 않는다."""
    rates = _rates([0.0, 9.0, 0.0, 9.0], [3.0, 10.0, 10.0, 10.0])

    assert [minimum.process for minimum in process_minimum_rates(rates)] == ["DEMO_B"]
    off = {minimum.process for minimum in _off(rates)}
    assert off == set()
    assert included_after_off(PROCESSES, off, ()) == PROCESSES


def test_rows_without_counts_are_judged_as_before() -> None:
    """가용 · 소요 칸이 없는 프레임, 가용이 빈 줄은 빼지 않는다 — 확보율 0 그대로 기준 미만이다."""
    without_counts = pd.DataFrame(
        {"생산계획년월": [202601, 202602], "공정": ["DEMO_A", "DEMO_A"], "확보율": [0.0, 0.9]}
    )
    assert _off_any(without_counts) == (ProcessMinimum("DEMO_A", 0.0, 202601),)

    blank_available = without_counts.assign(
        가용대수=pd.array([None, 9.0], dtype="Float64"),
        소요대수=pd.array([3.0, 10.0], dtype="Float64"),
    )
    assert _off_any(blank_available) == (ProcessMinimum("DEMO_A", 0.0, 202601),)


def test_a_run_keeps_a_process_whose_only_low_month_is_unapplied(tmp_path: Path) -> None:
    """회차 끝까지 — 가용 0 달 하나뿐인 공정은 끄지 않고 그대로 공식으로 올린다."""
    repository = new_repository(tmp_path / "auto_off_unapplied.duckdb")
    _official_w40(repository)
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={"SIM-W41": _source(zero_available=[(WAFER, 202603)])},
    )

    result = run_auto_official_update(
        repository, trigger=TRIGGER_MANUAL, sources=fake.sources, clock=_clock
    )

    run = result.run
    assert run is not None and run.status == STATUS_PUBLISHED
    assert (run.auto_off_count, run.inherited_off_count) == (0, 0)
    assert run.source_registered_at == datetime(2026, 10, 12, 9, 0)
    filtered = repository.load_revision(str(run.filtered_revision_id))
    assert filtered.preset.included_processes == ALL_PROCESSES
    assert repository.list_auto_official_update_exclusions(run_ids=[run.run_id]) == []


def test_a_run_with_only_unapplied_processes_left_is_not_published(tmp_path: Path) -> None:
    """모든 공정이 모든 달 그 달 미적용이면 끄지는 않지만 B/N 이 빈 공식버전이라 지정하지 않는다."""
    repository = new_repository(tmp_path / "auto_off_all_unapplied.duckdb")
    _official_w40(repository)
    months = range(202601, 202613)
    fake = FakeBigDataQuery(
        _catalog(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")),
        frames={
            "SIM-W41": _source(
                zero_available=[(name, month) for name in ALL_PROCESSES for month in months]
            )
        },
    )

    result = run_auto_official_update(
        repository, trigger=TRIGGER_MANUAL, sources=fake.sources, clock=_clock
    )

    run = result.run
    assert run is not None
    assert (run.status, run.stage) == (STATUS_PUBLISH_SKIPPED, "judge")
    assert run.auto_off_count == 0 and run.filtered_revision_id is None
    assert run.reason is not None
    assert "남는 공정 3개가 모두 확보율로 판정할 수 없는 공정" in run.reason
    assert "모든 달 그 달 미적용" in run.reason
