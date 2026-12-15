# Purpose: 두 설비 시나리오 리비전의 날짜 · 한쪽에만 있는 호기 · 가용 차이 셈을 지킨다.

"""일정 견주기 셈(`services/equipment_scenario_compare.py`)과 그 캐시 열쇠.

두 리비전은 저장소가 합친 한 벌 그대로 넣는다 — 호기는 호기 키로 맞물린다. 설비는 모두 합성이다.
가용은 화면들이 쓰는 같은 함수로 한쪽씩 낸 값과 견준다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from test_equipment_availability import _equipment
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _seeded,
    _session,
    _set,
    _with_downtime,
    _with_unit,
)
from test_unit_lineage import _rename

from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentSnapshot,
)
from capa_simulation.services import simulation_cache
from capa_simulation.services.equipment_availability import build_equipment_lifecycle_spans
from capa_simulation.services.equipment_scenario_compare import (
    BASE_SIDE,
    OTHER_SIDE,
    ScenarioComparison,
    compare_equipment_scenarios,
    shift_words,
)
from capa_simulation.services.manual_downtime import ManualRow, apply_manual_downtime
from capa_simulation.services.monthly_equipment_availability import (
    build_monthly_equipment_availability,
    span_date_range,
)
from capa_simulation.services.securement_cross_check import dynamic_available_equipment

PROCESS = "Process-A"
MONTHS = (202608, 202609, 202610)
CUTOFF = pd.DataFrame(
    {"공정": [PROCESS], "제품구분": ["*"], "Cutoff일수": [5.0], "비고": pd.Series([None])}
)


def _edited(
    repository: DuckDBEquipmentRepository,
    scenario_id: str,
    equipment: Any = None,
    downtime: Any = None,
) -> EquipmentSnapshot:
    """그 시나리오 최신에 고침을 저장하고 새 최신을 돌려준다."""
    session = _session(repository, scenario_id)
    repository.save_equipment(
        _request(
            session,
            scenario_id,
            equipment=None if equipment is None else equipment(session.equipment),
            downtime=None if downtime is None else downtime(session.downtime),
        )
    )
    return _session(repository, scenario_id)


def _compare(
    base: EquipmentSnapshot,
    other: EquipmentSnapshot,
    base_manual: tuple[ManualRow, ...] = (),
    other_manual: tuple[ManualRow, ...] = (),
) -> ScenarioComparison:
    return compare_equipment_scenarios(
        base,
        other,
        base_manual=base_manual,
        other_manual=other_manual,
        cutoff=CUTOFF,
        months=MONTHS,
    )


def _rows(frame: pd.DataFrame, *columns: str) -> list[tuple[Any, ...]]:
    return [tuple(row) for row in frame.loc[:, list(columns)].itertuples(index=False, name=None)]


def _available(snapshot: EquipmentSnapshot, manual: tuple[ManualRow, ...]) -> dict[int, float]:
    """한쪽의 달마다 가용(환산 − 입력 비가동) — 다른 화면이 내는 길 그대로."""
    baseline, equipment, downtime = snapshot.calculation_frames()
    span = span_date_range(MONTHS, CUTOFF)
    assert span is not None
    spans = build_equipment_lifecycle_spans(
        equipment, downtime, start_date=span[0], end_date=span[1], with_unit_share=True
    )
    ratios = dict(zip(equipment["설비명"], equipment["환산비"], strict=True))
    monthly = build_monthly_equipment_availability(
        spans, baseline, CUTOFF, MONTHS, conversion_ratios=ratios
    )
    applied, _ = apply_manual_downtime(dynamic_available_equipment(monthly), manual)
    return dict(zip(applied["생산계획년월"], applied["가용대수"], strict=True))


def test_the_same_revision_has_nothing_to_compare(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    here = _session(repository)

    result = _compare(here, _session(repository))

    assert result.changes.empty and result.one_sided.empty and result.availability.empty
    assert (result.dated_units, result.noted_units, result.uncut_processes) == (0, 0, ())


def test_a_moved_date_says_how_many_days_later_or_earlier(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    plan = _clone(repository).equipment_scenario_id
    other = _edited(
        repository,
        plan,
        lambda frame: _set(
            _set(_set(frame, "EQ-02", "Qual일정", "2026-09-03"), "EQ-02", "물류일정", "2026-08-09"),
            "EQ-01",
            "정지일정",
            "2026-12-01",
        ),
    )

    result = _compare(_session(repository), other)

    assert _rows(
        result.changes, "설비명", "공정", "항목", BASE_SIDE, OTHER_SIDE, "차이", "한쪽"
    ) == [
        ("EQ-01", PROCESS, "정지일정", "", "2026-12-01", "", OTHER_SIDE),
        ("EQ-02", PROCESS, "물류일정", "2026-08-10", "2026-08-09", "1일 빠름", ""),
        ("EQ-02", PROCESS, "Qual일정", "2026-08-21", "2026-09-03", "13일 늦음", ""),
    ]
    assert result.changes["일수"].tolist() == [pd.NA, -1, 13]
    assert result.dated_units == 2
    assert (shift_words(1_200), shift_words(-3), shift_words(0)) == ("1,200일 늦음", "3일 빠름", "")


def test_downtime_lines_are_paired_by_kind_and_nearest_start(tmp_path: Path) -> None:
    """기준에 비가동 셋, 견줄 쪽에 둘 — 사라진 줄이 다른 줄과 잘못 짝지어지지 않는다."""
    repository = _seeded(tmp_path)
    for start, end in (("2026-10-01", "2026-10-05"), ("2027-01-10", None)):
        _edited(
            repository,
            OPERATIONS,
            downtime=lambda frame, start=start, end=end: _with_downtime(
                frame, "EQ-01", "고장", start, end=end
            ),
        )
    plan = _clone(repository).equipment_scenario_id

    def moved(frame: pd.DataFrame) -> pd.DataFrame:
        kept = frame.loc[frame["시작일"].ne(pd.Timestamp("2026-08-10"))].copy()
        autumn = kept["시작일"].eq(pd.Timestamp("2026-10-01"))
        kept.loc[autumn, ["시작일", "종료일"]] = [
            pd.Timestamp("2026-10-04"),
            pd.Timestamp("2026-10-12"),
        ]
        return kept.reset_index(drop=True)

    result = _compare(_session(repository), _edited(repository, plan, downtime=moved))

    assert _rows(result.changes, "항목", BASE_SIDE, OTHER_SIDE, "차이", "한쪽") == [
        ("비가동 고장", "2026-08-10 ~ 2026-08-20", "", "", BASE_SIDE),
        (
            "비가동 고장",
            "2026-10-01 ~ 2026-10-05",
            "2026-10-04 ~ 2026-10-12",
            "시작 3일 늦음 · 종료 7일 늦음",
            "",
        ),
    ]


def test_a_unit_whose_memo_or_reason_alone_differs_is_not_counted_as_a_date(
    tmp_path: Path,
) -> None:
    repository = _seeded(tmp_path)
    plan = _clone(repository).equipment_scenario_id

    def reason(frame: pd.DataFrame) -> pd.DataFrame:
        return frame.assign(상세사유="베어링 교체")

    other = _edited(
        repository, plan, lambda frame: _set(frame, "EQ-02", "시나리오 메모", "가속"), reason
    )

    result = _compare(_session(repository), other)

    assert _rows(result.changes, "설비명", "항목", BASE_SIDE, OTHER_SIDE, "날짜") == [
        (
            "EQ-01",
            "비가동 고장",
            "2026-08-10 ~ 2026-08-20 · 부품 교체",
            "2026-08-10 ~ 2026-08-20 · 베어링 교체",
            False,
        ),
        ("EQ-02", "시나리오 메모", "", "가속", False),
    ]
    assert (result.dated_units, result.noted_units) == (0, 2)
    assert result.availability.empty


def test_units_scheduled_on_one_side_only_stand_apart_from_the_date_changes(
    tmp_path: Path,
) -> None:
    """새 호기를 함께 넣지 않은 시나리오에는 그 호기의 일정이 없다 — 날짜 차이에 섞지 않는다."""
    repository = _seeded(tmp_path)
    plan = _clone(repository).equipment_scenario_id
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(session.equipment, "EQ-NEW", 70),
            propagate_new_units=False,
        )
    )

    result = _compare(_session(repository, plan), _session(repository))

    assert _rows(result.one_sided, "설비명", "공정", "있는 쪽", "반입일정") == [
        ("EQ-NEW", PROCESS, OTHER_SIDE, pd.Timestamp("2026-08-04"))
    ]
    assert result.changes.empty
    assert not result.availability.empty


def test_a_renamed_unit_stays_one_unit(tmp_path: Path) -> None:
    """이름을 바꾸기 앞 리비전과 견줘도 한쪽에만 있는 호기가 생기지 않는다(호기 키로 맞댄다)."""
    repository = _seeded(tmp_path)
    old = _session(repository).schedule
    assert old is not None
    _rename(repository, "EQ-02", "EQ-32")
    latest = _edited(
        repository, OPERATIONS, lambda frame: _set(frame, "EQ-32", "Qual일정", "2026-08-25")
    )

    before = _session(repository, OPERATIONS, old.schedule_revision_id)
    result = _compare(before, latest)

    assert result.one_sided.empty
    assert _rows(result.changes, "설비명", "항목", "차이") == [("EQ-32", "Qual일정", "4일 늦음")]


def test_available_units_use_each_revisions_own_manual_downtime(tmp_path: Path) -> None:
    """가용은 그 리비전의 입력 비가동을 뺀 값이고, 차이 가운데 입력 비가동 때문인 몫을 가른다."""
    repository = _seeded(tmp_path)
    plan = _clone(repository).equipment_scenario_id
    other = _edited(repository, plan, lambda frame: _set(frame, "EQ-02", "Qual일정", "2026-09-10"))
    base = _session(repository)
    ours, theirs = ((PROCESS, 202609, 0.25),), ((PROCESS, 202609, 1.0), (PROCESS, 202610, 0.5))

    result = _compare(base, other, ours, theirs)

    left, right = _available(base, ours), _available(other, theirs)
    assert left != right
    assert {
        month: (before, after, gap)
        for month, before, after, gap in _rows(
            result.availability, "생산계획년월", BASE_SIDE, OTHER_SIDE, "차이"
        )
    } == {
        month: (left[month], right[month], pytest.approx(right[month] - left[month]))
        for month in MONTHS
        if abs(right[month] - left[month]) > 1e-9
    }
    share = dict(_rows(result.availability, "생산계획년월", "입력비가동몫"))
    assert share[202609] == pytest.approx(-0.75)
    assert share[202610] == pytest.approx(-0.5)


def _gaps(result: ScenarioComparison) -> dict[int, Any]:
    return {
        month: pytest.approx((before, after, gap))
        for month, before, after, gap in _rows(
            result.availability, "생산계획년월", BASE_SIDE, OTHER_SIDE, "차이"
        )
    }


# 손으로 세는 자 — Cut-off 5일이면 2026-08 은 7/27 ~ 8/26(31일), 2026-09 는 8/27 ~ 9/25(30일)이고,
# 상태가 바뀐 날의 다음 날부터 센다. 기존 보유 2대는 날짜가 없어 늘 2대다.


def test_the_available_gap_counts_modules_by_their_conversion_ratio(tmp_path: Path) -> None:
    """모듈 둘(환산비 0.5 씩)이 설비 한 대다. 한 모듈이 늦게 들어오면 대수로는 남은 모듈이 한 대를
    채우지만 능력은 준다 — 견주기는 환산으로 센다."""
    equipment = _equipment().assign(환산비=0.5, **{"Main 설비": "APW1"})
    equipment.loc[1, "X좌표"] = 22
    repository = _seeded(tmp_path, equipment)
    _edited(repository, OPERATIONS, downtime=lambda frame: frame.iloc[0:0])
    plan = _clone(repository).equipment_scenario_id
    other = _edited(
        repository,
        plan,
        lambda frame: _set(
            _set(frame, "EQ-02", "반입일정", "2026-09-05"), "EQ-02", "Qual일정", "2026-09-15"
        ),
    )

    result = _compare(_session(repository), other)

    # EQ-01 은 양쪽 모두 8/10 부터, EQ-02 는 기준 8/22 부터 · 견줄 쪽 9/16 부터 반 대 몫이다.
    assert _gaps(result) == {
        202608: (2 + 0.5 * (17 + 5) / 31, 2 + 0.5 * 17 / 31, -0.5 * 5 / 31),
        202609: (3.0, 2 + 0.5 + 0.5 * 10 / 30, -0.5 * 20 / 30),
    }


def test_a_unit_with_a_stop_date_is_available_until_that_day(tmp_path: Path) -> None:
    """정지일정이 적힌 호기는 상태 이름이 「정지 예정」 이어도 그 전날까지 가용이다 — Qual 을 옮긴
    차이가 사라지지 않는다."""
    equipment = _equipment()
    equipment.loc[1, "정지일정"] = "2026-12-01"
    repository = _seeded(tmp_path, equipment)
    plan = _clone(repository).equipment_scenario_id
    other = _edited(repository, plan, lambda frame: _set(frame, "EQ-02", "Qual일정", "2026-09-10"))

    result = _compare(_session(repository), other)

    # EQ-01 은 8/11 ~ 8/21 비가동이라 8월에 6일, EQ-02 는 기준 8/22 부터 · 견줄 쪽 9/11 부터다.
    assert _gaps(result) == {
        202608: (2 + (6 + 5) / 31, 2 + 6 / 31, -5 / 31),
        202609: (4.0, 3.5, -0.5),
    }


def test_a_downtime_difference_alone_changes_the_available_units(tmp_path: Path) -> None:
    """설비 마스터 칸은 모두 같고 비가동 종료일만 다르다 — 일정이 같다고 같은 가용으로 보지
    않는다."""
    repository = _seeded(tmp_path)
    plan = _clone(repository).equipment_scenario_id
    other = _edited(
        repository,
        plan,
        downtime=lambda frame: frame.assign(종료일=pd.Timestamp("2026-09-05")),
    )

    result = _compare(_session(repository), other)

    assert _rows(result.changes, "설비명", "항목", "차이") == [
        ("EQ-01", "비가동 고장", "종료 16일 늦음")
    ]
    # EQ-01 이 8/11 ~ 8/21 대신 8/11 ~ 9/6 동안 빠진다. EQ-02 는 양쪽 모두 8/22 부터다.
    assert _gaps(result) == {
        202608: (2 + (6 + 5) / 31, 2 + (1 + 5) / 31, -5 / 31),
        202609: (4.0, 4 - 11 / 30, -11 / 30),
    }


def test_a_process_with_units_on_one_side_only_counts_zero_on_the_other(tmp_path: Path) -> None:
    """견줄 쪽에만 일정이 있는 호기가 그 공정의 하나뿐인 설비다 — 기준에는 그 공정의 줄이 없고
    0대다."""
    repository = _seeded(tmp_path)
    plan = _clone(repository).equipment_scenario_id
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(session.equipment, "EQ-NEW", 70, 공정소분류="Process-B"),
            propagate_new_units=False,
        )
    )

    result = compare_equipment_scenarios(
        _session(repository, plan),
        _session(repository),
        base_manual=(),
        other_manual=(),
        cutoff=pd.concat([CUTOFF, CUTOFF.assign(공정="Process-B")], ignore_index=True),
        months=MONTHS,
    )

    assert set(result.availability["공정"]) == {"Process-B"}
    assert _gaps(result) == {
        202608: (0.0, 17 / 31, 17 / 31),
        202609: (0.0, 1.0, 1.0),
        202610: (0.0, 1.0, 1.0),
    }


def test_manual_downtime_beyond_the_available_units_stops_at_zero(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    here = _session(repository)
    plain = _available(here, ())

    result = _compare(here, here, (), ((PROCESS, 202610, 500.0),))

    assert _rows(result.availability, "생산계획년월", OTHER_SIDE, "차이", "입력비가동몫") == [
        (202610, 0.0, pytest.approx(-plain[202610]), pytest.approx(-plain[202610]))
    ]


def test_processes_without_a_cutoff_are_named(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    here = _session(repository)

    result = compare_equipment_scenarios(
        here, here, base_manual=(), other_manual=(), cutoff=CUTOFF.iloc[0:0], months=MONTHS
    )

    assert result.uncut_processes == (PROCESS,)
    assert result.availability.empty


def test_revisions_read_against_different_ledgers_are_refused(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    before = _session(repository)
    _rename(repository, "EQ-02", "EQ-32")

    with pytest.raises(ValueError, match="공통 대장이 달라"):
        _compare(before, _session(repository))


def test_the_cache_key_covers_every_input(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    base = _session(repository)
    plan = _clone(repository).equipment_scenario_id
    other = _edited(repository, plan, lambda frame: _set(frame, "EQ-02", "Qual일정", "2026-09-10"))
    inputs: dict[str, Any] = {
        "base_manual": ((PROCESS, 202609, 0.25),),
        "other_manual": (),
        "cutoff": CUTOFF,
        "months": MONTHS,
    }
    key = simulation_cache.equipment_comparison_cache_key(base.token, other.token, **inputs)
    for changed in (
        {"base_manual": ()},
        {"other_manual": ((PROCESS, 202609, 0.25),)},
        {"cutoff": CUTOFF.assign(Cutoff일수=6.0)},
        {"months": MONTHS[:2]},
    ):
        assert key != simulation_cache.equipment_comparison_cache_key(
            base.token, other.token, **{**inputs, **changed}
        )
    assert key != simulation_cache.equipment_comparison_cache_key(other.token, base.token, **inputs)
    # 계산할 달 밖의 입력 비가동은 결과를 바꾸지 않아 열쇠도 가르지 않는다.
    assert key == simulation_cache.equipment_comparison_cache_key(
        base.token,
        other.token,
        **{**inputs, "other_manual": ((PROCESS, 203001, 1.0),)},
    )
    cached = simulation_cache.get_equipment_scenario_comparison(key, base, other, CUTOFF)
    fresh = compare_equipment_scenarios(base, other, **inputs)
    for name in ("changes", "one_sided", "availability"):
        pd.testing.assert_frame_equal(getattr(cached, name), getattr(fresh, name))
