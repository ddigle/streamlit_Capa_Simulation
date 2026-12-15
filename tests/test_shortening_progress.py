# Purpose: 필요 단축 일정 진척 비교의 짝짓기·상태·요약·범위 차이·CSV 표를 고정한다.

"""필요 단축 일정 진척 비교(`services/shortening_progress.py`).

과거·현재는 같은 목표의 호기 표 두 벌이다. 날짜는 손으로 셀 수 있게 잡았다 — 단축일수 = 확보 시점
(기존 Qual) − 필요 시점(목표 Qual).
"""

from __future__ import annotations

import random
from datetime import date, timedelta

import pandas as pd
import pytest
from test_required_shortening import JUNE, MAY, _plan, _unit

from capa_simulation.services.required_shortening import KIND_NEW, KIND_SHORTENED, LEVEL_COLUMN
from capa_simulation.services.shortening_baseline import freeze_plan
from capa_simulation.services.shortening_progress import (
    BASELINE_UNIT_COLUMN,
    PROGRESS_COLUMNS,
    PROGRESS_EXPORT_COLUMNS,
    PROGRESS_IMPROVED,
    PROGRESS_KEPT_NEW,
    PROGRESS_LAPSED,
    PROGRESS_NEW,
    PROGRESS_OUT_OF_SCOPE,
    PROGRESS_REBASED,
    PROGRESS_RESOLVED,
    PROGRESS_UNCHANGED,
    PROGRESS_WORSENED,
    ProgressSummary,
    compare_progress,
    progress_export_frame,
    rename_suspects,
    scope_difference,
    summarize_progress,
)
from capa_simulation.services.unit_lineage import NO_LINEAGE, UnitLineage, unit_lineage

LG = "Laser Grooving"
DA = "DAF Attach"
TODAY = date(2026, 1, 1)
"""손으로 만든 표의 모든 시점보다 앞 — `필요 시점 지남` 이 없다."""


def _real(
    process: str, unit: str, need: date, secure: date, *, modules: int = 1
) -> dict[str, object]:
    return {
        "공정": process,
        "호기": unit,
        "구분": KIND_SHORTENED,
        "기존 Qual": secure,
        "목표 Qual": need,
        "단축일수": (secure - need).days,
        "모듈 수": modules,
    }


def _virtual(process: str, unit: str, need: date) -> dict[str, object]:
    return {
        "공정": process,
        "호기": unit,
        "구분": KIND_NEW,
        "기존 Qual": None,
        "목표 Qual": need,
        "단축일수": None,
        "모듈 수": 1,
    }


def _spare(process: str, unit: str, need: date) -> dict[str, object]:
    """Static 기준의 남는 호기 — 당긴 「단축」 줄인데 확보 시점 · 단축일수가 없다(일정 없음)."""
    return {
        "공정": process,
        "호기": unit,
        "구분": KIND_SHORTENED,
        "기존 Qual": None,
        "목표 Qual": need,
        "단축일수": None,
        "모듈 수": 1,
    }


def _frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    columns = ["공정", "호기", "구분", "기존 Qual", "목표 Qual", "단축일수", "모듈 수"]
    frame = pd.DataFrame(rows, columns=columns)
    for column in ("단축일수", "모듈 수"):
        frame[column] = pd.to_numeric(frame[column]).astype("Int64")
    return frame


def _missing(value: object) -> bool:
    """`Int64` 빈칸 — `to_dict` 이 `pd.NA` 나 None 으로 준다."""
    return value is None or value is pd.NA


def _by_unit(rows: pd.DataFrame, process: str) -> dict[str, dict[str, object]]:
    chosen = rows.loc[rows["공정"].eq(process)]
    return {
        str(row["호기"]): {str(key): value for key, value in row.items()}
        for row in chosen.to_dict("records")
    }


def test_a_unit_present_both_times_is_improved_worsened_or_unchanged() -> None:
    """필요 +18일·확보 −13일이면 단축일수가 31일 준다. 필요가 9일 당겨지면 9일 는다."""
    past = _frame(
        [
            _real(LG, "SMP-LG-11", date(2027, 1, 5), date(2027, 3, 10)),
            _real(LG, "SMP-LG-12", date(2027, 3, 1), date(2027, 4, 20)),
            _real(LG, "SMP-LG-13", date(2027, 4, 1), date(2027, 5, 1)),
            _real(LG, "SMP-LG-14", date(2027, 4, 1), date(2027, 5, 1)),
        ]
    )
    current = _frame(
        [
            _real(LG, "SMP-LG-11", date(2027, 1, 23), date(2027, 2, 25)),
            _real(LG, "SMP-LG-12", date(2027, 2, 20), date(2027, 4, 20)),
            _real(LG, "SMP-LG-13", date(2027, 4, 1), date(2027, 5, 1)),
            # 두 시점이 같은 날수만큼 움직이면 단축일수는 그대로다 — 이동은 따로 남는다.
            _real(LG, "SMP-LG-14", date(2027, 4, 11), date(2027, 5, 11)),
        ]
    )

    rows = compare_progress(past, current, current_processes=[LG], today=TODAY)

    assert list(rows.columns) == list(PROGRESS_COLUMNS)
    units = _by_unit(rows, LG)
    improved = units["SMP-LG-11"]
    assert improved["상태"] == PROGRESS_IMPROVED
    assert (improved["과거 단축일수"], improved["현재 단축일수"]) == (64, 33)
    assert improved["단축일수 증감"] == -31
    assert improved["필요 시점 이동(일)"] == 18
    assert improved["확보 시점 이동(일)"] == -13
    assert improved["과거 필요 시점"] == date(2027, 1, 5)
    assert improved["현재 확보 시점"] == date(2027, 2, 25)
    worsened = units["SMP-LG-12"]
    assert worsened["상태"] == PROGRESS_WORSENED
    assert worsened["단축일수 증감"] == 9
    assert (worsened["필요 시점 이동(일)"], worsened["확보 시점 이동(일)"]) == (-9, 0)
    assert units["SMP-LG-13"]["상태"] == PROGRESS_UNCHANGED
    moved = units["SMP-LG-14"]
    assert moved["상태"] == PROGRESS_UNCHANGED
    assert (moved["필요 시점 이동(일)"], moved["확보 시점 이동(일)"]) == (10, 10)


def test_a_unit_only_now_is_new_and_only_then_is_resolved() -> None:
    past = _frame([_real(DA, "SMP-DAF-11", date(2026, 10, 20), date(2026, 11, 25))])
    current = _frame([_real(DA, "SMP-DAF-13", date(2027, 5, 20), date(2027, 6, 15))])

    rows = compare_progress(past, current, current_processes=[DA], today=TODAY)

    units = _by_unit(rows, DA)
    resolved = units["SMP-DAF-11"]
    assert resolved["상태"] == PROGRESS_RESOLVED
    assert resolved["현재 필요 시점"] is None and _missing(resolved["현재 단축일수"])
    # 한쪽에만 있는 호기는 없는 쪽을 0일로 세어 합계 차이와 맞는다.
    assert resolved["단축일수 증감"] == -36
    new = units["SMP-DAF-13"]
    assert new["상태"] == PROGRESS_NEW
    assert new["단축일수 증감"] == 26
    assert _missing(new["필요 시점 이동(일)"])
    summary = summarize_progress(rows, [DA])
    assert (summary.past_days, summary.current_days, summary.change) == (36, 26, -10)
    assert (summary.new, summary.resolved) == (1, 1)


def test_a_resolved_and_a_new_unit_in_one_process_are_flagged_as_a_possible_rename() -> None:
    """기준선은 저장할 때의 설비명으로 굳어 있다. 그 뒤 이름을 바꾼 호기는 옛 이름 「해소」·새 이름
    「신규 필요」 두 줄로 갈린다 — 이름으로만 짝지으므로 둘을 잇지 않고, 그 공정을 알린다. 가상
    호기(추가N)·범위 밖·다른 공정만의 해소나 신규는 알리지 않는다."""
    past = _frame(
        [
            _real(DA, "SMP-DAF-11", date(2027, 5, 20), date(2027, 6, 15)),
            _real(LG, "SMP-LG-11", date(2027, 1, 5), date(2027, 3, 10)),
            _virtual(LG, "추가1", date(2027, 4, 1)),
            _real("Out", "SMP-OUT-1", date(2027, 1, 5), date(2027, 3, 10)),
        ]
    )
    current = _frame(
        [
            _real(DA, "SMP-DAF-11R", date(2027, 5, 20), date(2027, 6, 15)),
            _real(LG, "SMP-LG-11", date(2027, 1, 5), date(2027, 3, 10)),
            _virtual(LG, "추가1", date(2027, 4, 1)),
            _virtual(LG, "추가2", date(2027, 4, 1)),
        ]
    )

    rows = compare_progress(past, current, current_processes=[LG, DA], today=TODAY)

    assert rename_suspects(rows) == (DA,)
    assert rename_suspects(rows, [LG]) == ()
    one_side = compare_progress(
        past.iloc[:1], current.iloc[0:0], current_processes=[DA], today=TODAY
    )
    assert rename_suspects(one_side) == ()


def test_a_module_bundle_pairs_by_its_unit_key() -> None:
    """모듈 묶음은 설비키(Main 설비) 한 줄이다 — 그 키끼리 짝짓고 모듈 수를 싣는다."""
    past = _frame([_real(DA, "G9", date(2027, 4, 10), date(2027, 5, 20), modules=2)])
    current = _frame([_real(DA, "G9", date(2027, 3, 31), date(2027, 5, 10), modules=2)])

    rows = compare_progress(past, current, current_processes=[DA], today=TODAY)

    (row,) = rows.to_dict("records")
    assert (row["호기"], row["모듈 수"], row["상태"]) == ("G9", 2, PROGRESS_UNCHANGED)
    assert (row["필요 시점 이동(일)"], row["확보 시점 이동(일)"]) == (-10, -10)


def test_virtual_units_pair_by_their_order_within_the_process() -> None:
    """추가N 은 공정 안 차례로 짝짓는다. 과거에만 있으면 해소(신규 투자 불필요)다."""
    past = _frame(
        [
            _virtual(LG, "추가2", date(2027, 6, 1)),
            _virtual(LG, "추가1", date(2027, 5, 15)),
            _virtual(DA, "추가1", date(2027, 3, 1)),
        ]
    )
    current = _frame(
        [
            _virtual(LG, "추가1", date(2027, 5, 25)),
            _virtual(DA, "추가1", date(2027, 3, 1)),
            _virtual(DA, "추가2", date(2027, 4, 1)),
        ]
    )

    rows = compare_progress(past, current, current_processes=[LG, DA], today=TODAY)

    lg = _by_unit(rows, LG)
    assert list(lg) == ["추가1", "추가2"]
    assert lg["추가1"]["상태"] == PROGRESS_KEPT_NEW
    assert lg["추가1"]["필요 시점 이동(일)"] == 10
    assert _missing(lg["추가1"]["단축일수 증감"])
    assert lg["추가2"]["상태"] == PROGRESS_RESOLVED
    da = _by_unit(rows, DA)
    assert da["추가1"]["상태"] == PROGRESS_KEPT_NEW
    assert da["추가2"]["상태"] == PROGRESS_NEW
    summary = summarize_progress(rows)
    assert (summary.past_virtual, summary.current_virtual) == (3, 3)
    # 가상 호기는 단축일수가 없어 일수 합에 들지 않는다.
    assert (summary.past_days, summary.current_days) == (0, 0)
    assert (summary.kept_new, summary.new, summary.resolved) == (2, 1, 1)


def test_a_real_unit_and_a_virtual_unit_never_pair() -> None:
    """당긴 호기와 가상 호기는 짝짓는 풀이 다르다 — 이름이 같아도 섞이지 않는다."""
    past = _frame([_real(LG, "추가1", date(2027, 1, 1), date(2027, 2, 1))])
    current = _frame([_virtual(LG, "추가1", date(2027, 1, 10))])

    rows = compare_progress(past, current, current_processes=[LG], today=TODAY)

    assert set(zip(rows["구분"], rows["상태"], strict=True)) == {
        (KIND_NEW, PROGRESS_NEW),
        (KIND_SHORTENED, PROGRESS_RESOLVED),
    }


def test_a_baseline_process_outside_the_current_scope_is_not_resolved() -> None:
    """기준선 공정이 지금 맞댄 공정에 없으면 짝짓지 않는다 — 해소가 아니라 「지금 범위 밖」."""
    past = _frame(
        [
            _real("Old Process", "OLD-1", date(2027, 1, 1), date(2027, 2, 1)),
            _real(LG, "SMP-LG-11", date(2027, 1, 5), date(2027, 3, 10)),
        ]
    )
    current = _frame([_real(LG, "SMP-LG-11", date(2027, 1, 5), date(2027, 3, 10))])

    rows = compare_progress(past, current, current_processes=[LG, DA], today=TODAY)

    # 지금 맞댄 공정이 먼저, 범위 밖 공정이 뒤다. 짝이 없는 DA 는 행이 없다.
    assert list(rows["공정"]) == [LG, "Old Process"]
    out = _by_unit(rows, "Old Process")["OLD-1"]
    assert out["상태"] == PROGRESS_OUT_OF_SCOPE
    assert _missing(out["단축일수 증감"])
    in_scope = summarize_progress(rows, [LG, DA])
    assert in_scope == ProgressSummary(past_days=64, current_days=64, unchanged=1)
    outside = summarize_progress(rows, ["Old Process"])
    assert (outside.out_of_scope, outside.past_days, outside.current_days) == (1, 31, 0)


def test_rows_inside_a_process_follow_the_secure_date_then_the_virtual_units() -> None:
    past = _frame([_real(LG, "LG-9", date(2027, 1, 1), date(2027, 1, 20))])
    current = _frame(
        [
            _virtual(LG, "추가1", date(2027, 1, 2)),
            _real(LG, "LG-2", date(2027, 1, 1), date(2027, 3, 1)),
            _real(LG, "LG-1", date(2027, 1, 1), date(2027, 3, 1)),
        ]
    )

    rows = compare_progress(past, current, current_processes=[LG], today=TODAY)

    assert list(rows["호기"]) == ["LG-9", "LG-1", "LG-2", "추가1"]


def test_empty_inputs_give_an_empty_typed_frame() -> None:
    rows = compare_progress(_frame([]), _frame([]), current_processes=[LG], today=TODAY)

    assert rows.empty and list(rows.columns) == list(PROGRESS_COLUMNS)
    assert summarize_progress(rows) == ProgressSummary()


def test_the_scope_difference_names_months_and_processes() -> None:
    same = scope_difference(
        baseline_months=(202610, 202706),
        baseline_processes=[LG, DA],
        months=[202610, 202706],
        processes=[DA, LG],
    )
    assert not same.differs

    moved = scope_difference(
        baseline_months=(202610, 202706),
        baseline_processes=[LG, "Old Process"],
        months=[202611, 202612, 202707],
        processes=[LG, DA],
    )
    assert moved.months_differ and moved.current_months == (202611, 202707)
    assert (moved.added, moved.removed) == ((DA,), ("Old Process",))


def test_the_progress_csv_frame_follows_the_screen_order_with_iso_dates() -> None:
    past = _frame(
        [
            _real(LG, "SMP-LG-11", date(2027, 1, 5), date(2027, 3, 10)),
            _real(DA, "SMP-DAF-11", date(2026, 10, 20), date(2026, 11, 25)),
        ]
    )
    current = _frame([_real(LG, "SMP-LG-11", date(2027, 1, 23), date(2027, 2, 25))])
    rows = compare_progress(past, current, current_processes=[LG, DA], today=TODAY)

    frame = progress_export_frame(rows, level=1.1, processes=[DA, LG])

    assert list(frame.columns) == list(PROGRESS_EXPORT_COLUMNS)
    assert list(frame["공정"]) == [DA, LG]
    assert set(frame[LEVEL_COLUMN]) == {110}
    assert frame.loc[1, "과거 필요 시점"] == "2027-01-05"
    assert frame.loc[0, "현재 필요 시점"] is None
    assert list(frame["상태"]) == [PROGRESS_RESOLVED, PROGRESS_IMPROVED]
    # 화면에 없는 공정은 싣지 않는다.
    assert progress_export_frame(rows, level=1.1, processes=[DA])["공정"].tolist() == [DA]


def test_a_frozen_plan_compared_with_a_faster_schedule_reads_as_improved() -> None:
    """실제 계산 두 벌 — C3 의 Qual 이 6/15 → 6/1 로 당겨지면 C3 의 단축일수가 14일 준다."""
    units = [_unit("A1", date(2026, 5, 1)), _unit("B2", date(2026, 5, 31))]
    before = _plan([*units, _unit("C3", date(2026, 6, 15))], {MAY: 12 + 20 / 31})
    after = _plan([*units, _unit("C3", date(2026, 6, 1))], {MAY: 12 + 20 / 31})
    baseline_units = freeze_plan(before, name="이전").units
    past = baseline_units.loc[baseline_units[LEVEL_COLUMN].eq(100)].drop(columns=LEVEL_COLUMN)

    rows = compare_progress(
        past, after.at(1.0).units, current_processes=after.processes, today=after.today
    )

    units_by = _by_unit(rows, "Die Attach")
    assert units_by["A1"]["상태"] == PROGRESS_UNCHANGED
    assert units_by["B2"]["상태"] == PROGRESS_UNCHANGED
    assert units_by["C3"]["상태"] == PROGRESS_IMPROVED
    assert units_by["C3"]["확보 시점 이동(일)"] == -14
    assert units_by["C3"]["필요 시점 이동(일)"] == 0
    assert units_by["C3"]["단축일수 증감"] == -14
    summary = summarize_progress(rows)
    assert summary.change == -14 == summary.current_days - summary.past_days
    assert summary.past_days == pytest.approx(11 + 41 + 45)


def test_a_baseline_need_before_today_is_lapsed_and_not_counted_as_progress() -> None:
    """마스터·소요가 같아도 오늘만 4/1 → 5/25 로 지나면 지금 계획은 오늘보다 앞으로 당길 수 없어,
    필요 시점이 오늘로 밀려 단축일수가 줄거나(B2·C3) 후보에서 빠진다(A1). 그건 진척이 아니다."""
    units = [
        _unit("A1", date(2026, 5, 1)),
        _unit("B2", date(2026, 5, 31)),
        _unit("C3", date(2026, 6, 15)),
    ]
    required = {MAY: 12 + 20 / 31, JUNE: 12 + 20 / 31}
    then = _plan(units, required, today=date(2026, 4, 1))
    now = _plan(units, required, today=date(2026, 5, 25))
    baseline_units = freeze_plan(then, name="이전").units
    past = baseline_units.loc[baseline_units[LEVEL_COLUMN].eq(100)].drop(columns=LEVEL_COLUMN)

    # 저장한 그날의 계획과 견주면 아무것도 지나지 않았다 — 모두 변동 없음.
    same_day = compare_progress(
        past, then.at(1.0).units, current_processes=then.processes, today=then.today
    )
    assert set(same_day["상태"]) == {PROGRESS_UNCHANGED}

    rows = compare_progress(
        past, now.at(1.0).units, current_processes=now.processes, today=now.today
    )

    by_unit = _by_unit(rows, "Die Attach")
    assert {name: row["상태"] for name, row in by_unit.items()} == dict.fromkeys(
        ("A1", "B2", "C3"), PROGRESS_LAPSED
    )
    assert all(_missing(row["단축일수 증감"]) for row in by_unit.values())
    # 두 줄은 그대로 남는다 — B2 는 지금 필요 시점이 오늘 그 자체다.
    assert by_unit["B2"]["현재 필요 시점"] == now.today
    assert by_unit["A1"]["현재 필요 시점"] is None
    summary = summarize_progress(rows, now.processes)
    assert (summary.past_days, summary.current_days, summary.change) == (0, 0, 0)
    assert (summary.improved, summary.resolved, summary.lapsed) == (0, 0, 3)
    current_days = int(rows["현재 단축일수"].fillna(0).sum())
    assert summary.lapsed_current_days == current_days > 0


def test_a_need_on_today_is_still_compared_and_a_virtual_unit_can_lapse() -> None:
    """오늘 바로 그날은 지금 계획도 닿는다(엄격한 `<`). 필요 시점이 지난 추가N 은 홀로 서고 남은
    추가N 끼리 차례로 짝짓는다 — 지금 계획에는 오늘보다 앞의 신규 필요가 서지 않는다."""
    today = date(2027, 1, 5)
    past = _frame(
        [
            _real(LG, "SMP-LG-11", today, date(2027, 3, 10)),
            _real(LG, "SMP-LG-12", today - timedelta(days=1), date(2027, 3, 10)),
            _virtual(LG, "추가1", today - timedelta(days=1)),
            _virtual(LG, "추가2", date(2027, 6, 1)),
        ]
    )
    current = _frame(
        [
            _real(LG, "SMP-LG-11", today, date(2027, 3, 1)),
            _real(LG, "SMP-LG-12", today, date(2027, 3, 10)),
            _virtual(LG, "추가1", date(2027, 6, 1)),
        ]
    )

    rows = compare_progress(past, current, current_processes=[LG], today=today)

    by_unit = _by_unit(rows, LG)
    assert by_unit["SMP-LG-11"]["상태"] == PROGRESS_IMPROVED
    assert by_unit["SMP-LG-11"]["단축일수 증감"] == -9
    assert by_unit["SMP-LG-12"]["상태"] == PROGRESS_LAPSED
    virtual = rows.loc[rows["구분"].eq(KIND_NEW), "상태"].tolist()
    assert virtual == [PROGRESS_LAPSED, PROGRESS_KEPT_NEW]
    kept = rows.loc[rows["상태"].eq(PROGRESS_KEPT_NEW)].iloc[0]
    assert (kept["과거 필요 시점"], kept["현재 필요 시점"]) == (date(2027, 6, 1), date(2027, 6, 1))
    summary = summarize_progress(rows)
    # 견준 것은 SMP-LG-11 과 추가N 한 쌍 — 지난 둘은 일수·추가N 대수 양쪽에서 빠진다.
    assert (summary.past_days, summary.current_days) == (64, 55)
    assert (summary.past_virtual, summary.current_virtual, summary.lapsed) == (1, 1, 2)


# ------------------------------------------------------------------ 기준 바뀜(남는 호기 ↔ 날짜)


def test_a_unit_that_was_or_became_a_static_spare_is_counted_apart_as_a_basis_change() -> None:
    """결과 보드 여쭘-4 a — 남는 호기(현재 일정 없음)와 날짜를 받은 호기가 서로 바뀐 것은 진척이
    아니라 범위 바뀜이다. `기준 바뀜` 으로 따로 세고 늘고 줆 · 합계 · 개선/악화 대수에서 뺀다.

    네 방향: 남는 → 날짜(전에는 빈칸을 0일로 세어 「10일 늘어남」), 날짜 → 남는(전에는 「14일
    줄임」), 남는 → 남는(양쪽 0일 — 변동 없음, 필요 시점 이동만), 날짜 → 날짜(그대로 견줌). 한쪽에만
    있는 남는 호기는 해소 · 신규 필요 그대로이고, 추가N 은 차례끼리만 짝지어 이름 있는 남는 호기와
    섞이지 않는다.
    """
    need = date(2027, 4, 25)
    past = _frame(
        [
            _spare(LG, "SMP-LG-16", need),
            _real(LG, "SMP-LG-17", need, date(2027, 5, 9)),
            _spare(LG, "SMP-LG-18", need),
            _real(LG, "SMP-LG-19", need, date(2027, 5, 15)),
            _spare(LG, "SMP-LG-20", need),
            _virtual(LG, "추가1", date(2027, 6, 1)),
        ]
    )
    current = _frame(
        [
            _real(LG, "SMP-LG-16", need, date(2027, 5, 5)),
            _spare(LG, "SMP-LG-17", need),
            _spare(LG, "SMP-LG-18", date(2027, 5, 1)),
            _real(LG, "SMP-LG-19", need, date(2027, 5, 7)),
            _virtual(LG, "추가1", date(2027, 6, 1)),
            _virtual(LG, "추가2", date(2027, 6, 1)),
            _spare(DA, "SMP-DA-21", need),
        ]
    )

    rows = compare_progress(past, current, current_processes=[LG, DA], today=TODAY)

    units = {**_by_unit(rows, LG), **_by_unit(rows, DA)}
    assert {name: row["상태"] for name, row in units.items()} == {
        "SMP-LG-16": PROGRESS_REBASED,
        "SMP-LG-17": PROGRESS_REBASED,
        "SMP-LG-18": PROGRESS_UNCHANGED,
        "SMP-LG-19": PROGRESS_IMPROVED,
        "SMP-LG-20": PROGRESS_RESOLVED,
        "추가1": PROGRESS_KEPT_NEW,
        "추가2": PROGRESS_NEW,
        "SMP-DA-21": PROGRESS_NEW,
    }
    rebased, back = units["SMP-LG-16"], units["SMP-LG-17"]
    assert _missing(rebased["과거 단축일수"]) and rebased["현재 단축일수"] == 10
    assert back["과거 단축일수"] == 14 and _missing(back["현재 단축일수"])
    for row in (rebased, back):
        # 두 줄은 그대로 보이되 견주지 않는다 — 증감 · 확보 시점 이동이 빈칸, 필요 시점 이동은
        # 적는다.
        assert _missing(row["단축일수 증감"]) and _missing(row["확보 시점 이동(일)"])
        assert row["필요 시점 이동(일)"] == 0
    assert units["SMP-LG-18"]["단축일수 증감"] == 0
    assert units["SMP-LG-18"]["필요 시점 이동(일)"] == 6
    assert units["SMP-LG-19"]["단축일수 증감"] == -8

    summary = summarize_progress(rows)
    # 견준 당긴 호기는 SMP-LG-18(0 → 0) · 19(20 → 12) · 20(0 → 없음) · SMP-DA-21(없음 → 0) — 기준
    # 바뀜 둘은 양쪽 합계에서 빠져 증감이 그대로 합계의 차이다.
    assert (summary.past_days, summary.current_days, summary.change) == (20, 12, -8)
    assert (summary.improved, summary.worsened, summary.unchanged) == (1, 0, 1)
    assert (summary.new, summary.resolved, summary.kept_new) == (2, 1, 1)
    assert (summary.rebased, summary.rebased_current_days, summary.lapsed) == (2, 10, 0)
    assert (summary.past_virtual, summary.current_virtual) == (1, 2)
    # 기준 바뀜은 이름 바꿈 의심(같은 공정의 당긴 호기 해소 + 신규 필요)에 들지 않는다.
    assert rename_suspects(rows) == ()

    frame = progress_export_frame(rows, level=1.1, processes=[LG, DA]).set_index("호기")
    assert frame.at["SMP-LG-16", "상태"] == "기준 바뀜"
    assert pd.isna(frame.at["SMP-LG-16", "단축일수 증감"])
    assert frame.at["SMP-LG-16", "과거 확보 시점"] is None
    assert frame.at["SMP-LG-16", "현재 확보 시점"] == "2027-05-05"


def test_a_basis_change_whose_need_date_passed_is_lapsed_first_and_out_of_scope_stays_outside() -> (
    None
):
    """겹침 — 필요 시점 지남이 기준 바뀜보다 먼저다. 기준선의 필요 시점이 오늘보다 앞이면 날짜를
    받았어도 지금 계획은 오늘보다 앞으로 당길 수 없어 견줄 수 없다 — 그 몫은 `lapsed_current_days`
    하나에만 들고 기준 바뀜으로 세지 않는다. 오늘 바로 그날은 견주므로 기준 바뀜이다. 지금 맞대지
    않는 공정의 남는 호기는 범위 밖이다."""
    today = date(2027, 1, 5)
    past = _frame(
        [
            _spare(LG, "SMP-LG-16", today - timedelta(days=1)),
            _spare(LG, "SMP-LG-17", today),
            _real(LG, "SMP-LG-18", today - timedelta(days=1), date(2027, 1, 20)),
            _spare("Old Process", "OLD-1", date(2027, 3, 1)),
        ]
    )
    current = _frame(
        [
            _real(LG, "SMP-LG-16", today, date(2027, 1, 15)),
            _real(LG, "SMP-LG-17", today, date(2027, 1, 12)),
            _spare(LG, "SMP-LG-18", today),
        ]
    )

    rows = compare_progress(past, current, current_processes=[LG], today=today)

    by_unit = _by_unit(rows, LG)
    assert by_unit["SMP-LG-16"]["상태"] == PROGRESS_LAPSED
    assert by_unit["SMP-LG-17"]["상태"] == PROGRESS_REBASED
    assert by_unit["SMP-LG-18"]["상태"] == PROGRESS_LAPSED
    assert _by_unit(rows, "Old Process")["OLD-1"]["상태"] == PROGRESS_OUT_OF_SCOPE
    summary = summarize_progress(rows, [LG])
    assert (summary.lapsed, summary.lapsed_current_days) == (2, 10)
    assert (summary.rebased, summary.rebased_current_days) == (1, 7)
    assert (summary.past_days, summary.current_days) == (0, 0)


# ── 이름을 바꾼 호기 ────────────────────────────────────────────────────────────


def _lineage(past: dict[str, str], current: dict[str, str]) -> UnitLineage:
    """호기 이름 → 호기 키 두 벌로 지은 지도(모두 한 행 호기)."""
    return unit_lineage(
        tuple((name, "", key) for name, key in past.items()),
        tuple((name, "", key) for name, key in current.items()),
    )


def test_a_renamed_unit_is_one_row_under_its_name_now() -> None:
    """기준선 때 D07 이던 호기를 D31 로 바꿨다 — 지도 없이는 「해소」 · 「신규 필요」 두 줄과 의심
    공정이고, 지도가 있으면 지금 이름 한 줄 「개선」 이다. 단축일수 합계는 같고 대수 갈래만
    바뀐다."""
    need = date(2027, 3, 2)
    past = _frame([_real(LG, "D07", need, date(2027, 3, 16))])
    current = _frame([_real(LG, "D31", date(2027, 3, 7), date(2027, 3, 16))])

    apart = compare_progress(past, current, current_processes=[LG], today=TODAY)
    linked = compare_progress(
        past,
        current,
        current_processes=[LG],
        today=TODAY,
        lineage=_lineage({"D07": "1"}, {"D31": "1"}),
    )

    assert {unit: row["상태"] for unit, row in _by_unit(apart, LG).items()} == {
        "D07": PROGRESS_RESOLVED,
        "D31": PROGRESS_NEW,
    }
    assert rename_suspects(apart) == (LG,)
    (row,) = _by_unit(linked, LG).values()
    assert (row["호기"], row[BASELINE_UNIT_COLUMN]) == ("D31", "D07")
    assert (row["상태"], row["과거 단축일수"], row["현재 단축일수"]) == (PROGRESS_IMPROVED, 14, 9)
    assert (row["필요 시점 이동(일)"], row["확보 시점 이동(일)"]) == (5, 0)
    assert rename_suspects(linked) == ()
    before, after = summarize_progress(apart), summarize_progress(linked)
    assert (before.past_days, before.current_days) == (after.past_days, after.current_days)
    assert (before.resolved, before.new, after.improved) == (1, 1, 1)
    assert (after.resolved, after.new) == (0, 0)


def test_the_csv_ends_with_the_baseline_name_of_a_renamed_unit_only() -> None:
    """끝 칸 「기준선 호기」 는 이름이 바뀐 줄만 채운다 — 앞 칸과 그 차례는 그대로다."""
    need, secure = date(2027, 3, 1), date(2027, 3, 11)
    rows = compare_progress(
        _frame([_real(LG, "D07", need, secure), _real(LG, "D08", need, secure)]),
        _frame([_real(LG, "D31", need, secure), _real(LG, "D08", need, secure)]),
        current_processes=[LG],
        today=TODAY,
        lineage=_lineage({"D07": "1", "D08": "2"}, {"D31": "1", "D08": "2"}),
    )
    frame = progress_export_frame(rows, level=1.1, processes=[LG])
    assert list(frame.columns) == [
        LEVEL_COLUMN,
        "공정",
        "호기",
        "구분",
        "상태",
        "과거 필요 시점",
        "과거 확보 시점",
        "과거 단축일수",
        "현재 필요 시점",
        "현재 확보 시점",
        "현재 단축일수",
        "단축일수 증감",
        "필요 시점 이동(일)",
        "확보 시점 이동(일)",
        "모듈 수",
        "기준선 호기",
    ]
    assert dict(zip(frame["호기"], frame["기준선 호기"], strict=True)) == {
        "D08": None,
        "D31": "D07",
    }


def test_swapped_and_chained_names_follow_the_unit_not_the_name() -> None:
    """맞바꾼 A↔B 는 이름이 그대로 둘 있어도 호기를 따라가고, 「A→B 뒤 새 A」 의 새 A 는 신규다."""
    need = date(2027, 3, 1)

    def secure(days: int) -> date:
        return need + timedelta(days=days)

    past = _frame([_real(LG, "A", need, secure(10)), _real(LG, "B", need, secure(20))])
    swapped = compare_progress(
        past,
        _frame([_real(LG, "A", need, secure(20)), _real(LG, "B", need, secure(10))]),
        current_processes=[LG],
        today=TODAY,
        lineage=_lineage({"A": "1", "B": "2"}, {"B": "1", "A": "2"}),
    )
    rows = _by_unit(swapped, LG)
    assert {unit: row["상태"] for unit, row in rows.items()} == {
        "A": PROGRESS_UNCHANGED,
        "B": PROGRESS_UNCHANGED,
    }
    assert {unit: row[BASELINE_UNIT_COLUMN] for unit, row in rows.items()} == {"A": "B", "B": "A"}

    again = compare_progress(
        _frame([_real(LG, "A", need, secure(10))]),
        _frame([_real(LG, "A", need, secure(30)), _real(LG, "B", need, secure(10))]),
        current_processes=[LG],
        today=TODAY,
        lineage=_lineage({"A": "1"}, {"B": "1", "A": "9"}),
    )
    rows = _by_unit(again, LG)
    assert (rows["B"]["상태"], rows["B"][BASELINE_UNIT_COLUMN]) == (PROGRESS_UNCHANGED, "A")
    assert (rows["A"]["상태"], rows["A"][BASELINE_UNIT_COLUMN]) == (PROGRESS_NEW, None)


def test_a_renamed_unit_that_was_not_pulled_then_still_shows_its_old_name() -> None:
    """기준선 때는 당기지 않던 호기가 이름이 바뀐 뒤 「신규 필요」 로 섰다 — 그때 있던 호기임을 키로
    아니 그때 이름을 채운다. 빈 칸은 이름이 그대로인 호기와 그때 없던 호기뿐이고, 요약과 의심 공정은
    이름을 채우든 아니든 같다."""
    need, secure = date(2027, 3, 1), date(2027, 3, 11)
    current = _frame([_real(LG, name, need, secure) for name in ("B", "C", "NEW")])
    rows = compare_progress(
        _frame([]),
        current,
        current_processes=[LG],
        today=TODAY,
        lineage=_lineage({"A": "1", "C": "3"}, {"B": "1", "C": "3", "NEW": "9"}),
    )
    found = _by_unit(rows, LG)
    assert {row["상태"] for row in found.values()} == {PROGRESS_NEW}
    assert {unit: row[BASELINE_UNIT_COLUMN] for unit, row in found.items()} == {
        "B": "A",
        "C": None,
        "NEW": None,
    }
    frame = progress_export_frame(rows, level=1.1, processes=[LG]).set_index("호기")
    assert frame.at["B", BASELINE_UNIT_COLUMN] == "A"
    plain = compare_progress(_frame([]), current, current_processes=[LG], today=TODAY)
    assert summarize_progress(rows) == summarize_progress(plain)
    assert rename_suspects(rows) == rename_suspects(plain) == ()


def test_a_removed_unit_whose_name_was_taken_keeps_its_own_row() -> None:
    """B 를 지우고 A 를 B 로 바꿨다 — 과거 줄 둘이 같은 이름으로 모여도 하나가 덮이지 않는다."""
    need = date(2027, 3, 1)
    rows = compare_progress(
        _frame([_real(LG, "A", need, date(2027, 3, 11)), _real(LG, "B", need, date(2027, 3, 21))]),
        _frame([_real(LG, "B", need, date(2027, 3, 11))]),
        current_processes=[LG],
        today=TODAY,
        lineage=_lineage({"A": "1", "B": "2"}, {"B": "1"}),
    )
    found = {
        (row["호기"], row["상태"], row["과거 단축일수"], row[BASELINE_UNIT_COLUMN])
        for row in rows.to_dict("records")
    }
    assert found == {("B", PROGRESS_UNCHANGED, 10, "A"), ("B", PROGRESS_RESOLVED, 20, None)}
    assert summarize_progress(rows).past_days == 30


def test_only_units_without_evidence_stay_suspected_renames() -> None:
    """해소 · 신규 필요가 함께여도 두 호기가 그때도 지금도 있음을 키로 알면 이름 바꿈이 아니다. 키가
    사라진 해소와 새 키의 신규 필요(엑셀 · CSV 로 통째로 바꾼 꼴)만 의심으로 남는다."""
    need, secure = date(2027, 3, 1), date(2027, 3, 11)
    past = _frame([_real(LG, "A", need, secure)])
    current = _frame([_real(LG, "B", need, secure)])

    def suspects(lineage: UnitLineage) -> tuple[str, ...]:
        return rename_suspects(
            compare_progress(past, current, current_processes=[LG], today=TODAY, lineage=lineage)
        )

    assert suspects(NO_LINEAGE) == (LG,)
    assert suspects(_lineage({"A": "1", "C": "3"}, {"B": "9", "C": "3"})) == (LG,)
    assert suspects(_lineage({"A": "1", "B": "2"}, {"A": "1", "B": "2"})) == ()
    assert suspects(_lineage({"A": "1", "B": "2"}, {"Z": "1", "B": "2"})) == ()
    assert suspects(_lineage({"A": "1"}, {"A": "1", "B": "9"})) == ()


def test_a_resolved_or_out_of_scope_renamed_unit_shows_its_name_now() -> None:
    """짝이 없는 줄도 지금 이름 · 그때 이름으로 선다 — 설비 마스터에서 찾을 이름이 지금 이름이다."""
    need, secure = date(2027, 3, 1), date(2027, 3, 11)
    rows = compare_progress(
        _frame([_real(LG, "A", need, secure), _real(DA, "C", need, secure)]),
        _frame([]),
        current_processes=[LG],
        today=TODAY,
        lineage=_lineage({"A": "1", "C": "3"}, {"A2": "1", "C2": "3"}),
    )
    assert [
        (row["공정"], row["호기"], row["상태"], row[BASELINE_UNIT_COLUMN])
        for row in rows.to_dict("records")
    ] == [(LG, "A2", PROGRESS_RESOLVED, "A"), (DA, "C2", PROGRESS_OUT_OF_SCOPE, "C")]


def test_a_virtual_unit_is_paired_by_its_number_whatever_the_names_say() -> None:
    need = date(2027, 3, 1)
    rows = compare_progress(
        _frame([_virtual(LG, "추가1", need)]),
        _frame([_virtual(LG, "추가1", need)]),
        current_processes=[LG],
        today=TODAY,
        lineage=_lineage({"추가1": "1"}, {"EQ-9": "1"}),
    )
    (row,) = rows.to_dict("records")
    assert (row["호기"], row["상태"]) == ("추가1", PROGRESS_KEPT_NEW)
    assert row[BASELINE_UNIT_COLUMN] is None


def test_a_plan_of_another_revision_is_paired_by_name_only() -> None:
    """남이 막 이름을 바꿔 지도만 새것이면(화면의 계획은 아직 옛 이름) 잇지 않는다 — 걸면 같은 이름
    으로 잘 맞던 두 줄이 갈린다."""
    need, secure = date(2027, 3, 1), date(2027, 3, 11)
    same = _frame([_real(LG, "A", need, secure)])
    rows = compare_progress(
        same, same, current_processes=[LG], today=TODAY, lineage=_lineage({"A": "1"}, {"Z": "1"})
    )
    (row,) = rows.to_dict("records")
    assert (row["호기"], row["상태"], row[BASELINE_UNIT_COLUMN]) == ("A", PROGRESS_UNCHANGED, None)


@pytest.mark.parametrize("seed", range(30))
def test_linking_moves_units_between_states_but_never_loses_days(seed: int) -> None:
    """어떤 지도를 걸어도 두 시점의 단축일수 원합은 행에 그대로 남고, 지금 합계 + 뺀 몫(필요 시점
    지남 · 기준 바뀜)도 같다 — 바뀌는 것은 대수 갈래뿐이다."""
    rng = random.Random(seed)
    today = date(2027, 2, 1)
    past_keys = {f"P{index}": str(index) for index in range(8)}
    names = [f"P{index}" for index in range(8)] + [f"N{index}" for index in range(4)]
    current_keys = dict(zip(rng.sample(names, 8), rng.sample(range(12), 8), strict=True))
    lineage = _lineage(past_keys, {name: str(key) for name, key in current_keys.items()})

    def plan(units: list[str]) -> pd.DataFrame:
        rows = []
        for unit in units:
            need = today + timedelta(days=rng.randint(-20, 60))
            if rng.random() < 0.2:
                rows.append(_spare(LG, unit, need))
            else:
                rows.append(_real(LG, unit, need, need + timedelta(days=rng.randint(1, 40))))
        return _frame(rows)

    past = plan(rng.sample(list(past_keys), 6))
    current = plan(rng.sample(list(current_keys), 6))
    rows = compare_progress(past, current, current_processes=[LG], today=today, lineage=lineage)
    assert int(rows["과거 단축일수"].sum()) == int(past["단축일수"].sum())
    assert int(rows["현재 단축일수"].sum()) == int(current["단축일수"].sum())
    assert len(rows) == 12 - int(
        (rows["과거 필요 시점"].notna() & rows["현재 필요 시점"].notna()).sum()
    )
    total = summarize_progress(rows)
    assert total.current_days + total.lapsed_current_days + total.rebased_current_days == int(
        current["단축일수"].sum()
    )
