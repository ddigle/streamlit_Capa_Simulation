# Purpose: Main 설비로 묶은 모듈 행이 대수 축에서 설비 한 대로 세어지는지 고정한다.

"""모듈 행 넷 = 설비 한 대.

CoW Bonder 처럼 모듈로 관리하는 공정은 설비 한 대(APW01)를 모듈 행 넷(APW01A~D)으로 적고
`Main 설비` 로 묶는다. 대수 축(「몇 대인가」)은 묶음을 한 대로 세고, 능력 축(「몇 대 몫을
하나」)은 모듈 행의 환산비(0.25)를 더한다. 비모듈 행은 지금까지와 똑같이 행 하나가 한 대다.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from test_equipment_csv import _read_whole_master

from capa_simulation.components.equipment_explorer import _rows_label
from capa_simulation.components.space_layout import (
    LEGEND_DEFAULT,
    LEGEND_OFFLINE,
    default_color_choice,
    equipment_unit_total,
    space_legend_counts,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_availability import (
    build_equipment_lifecycle_spans,
    build_equipment_status_as_of,
    build_inactive_equipment,
    build_milestone_transition_events,
    build_weekly_equipment_availability,
)
from capa_simulation.services.equipment_contract import (
    BASELINE_COLUMNS,
    DOWNTIME_COLUMNS,
    EQUIPMENT_COLUMNS,
    PARENT_EQUIPMENT_COLUMN,
)
from capa_simulation.services.equipment_csv import equipment_csv_bytes
from capa_simulation.services.equipment_units import (
    MODULE_RATIO_SUM_COLUMNS,
    UNIT_KEY_COLUMN,
    UNIT_SHARE_COLUMN,
    format_unit_count,
    held_unit_shares,
    module_group_warnings,
    module_ratio_sum_content,
    module_ratio_sum_full,
    module_ratio_sum_groups,
    module_ratio_sum_mark,
    placed_unit_rows,
    static_unit_shares,
    unit_keys,
    unit_transitions,
)
from capa_simulation.services.equipment_validation import (
    UnitGroupCollisionError,
    prepare_equipment_master,
    unit_group_collision_message,
)
from capa_simulation.services.monthly_equipment_availability import (
    available_subtotal,
    build_monthly_equipment_availability,
)
from capa_simulation.services.space_unit_state import unit_boundaries

PROCESS = "DEMO_Bonder"


def _row(
    unit: str,
    parent: str | None,
    ratio: float,
    *,
    arrival: str = "2026-01-05",
    qual: str = "2026-01-20",
    removal: str | None = None,
    building: str = "C1",
) -> dict[str, object]:
    row: dict[str, object] = {column: None for column in EQUIPMENT_COLUMNS}
    row.update(
        {
            "설비명": unit,
            "공정소분류": PROCESS,
            "공정대분류": "B/N",
            "공정구분": "L1",
            "투자구분": "양산",
            "사용기준": "HBM",
            "동": building,
            "층": "1F",
            "반입일정": arrival,
            "Qual일정": qual,
            "Qual상태": "완료",
            "정지일정": removal,
            "보관유무": "N",
            "기존설비여부": "N",
            "레이아웃표시": "N",
            "환산비": ratio,
            PARENT_EQUIPMENT_COLUMN: parent,
        }
    )
    return row


def _modules(**overrides: Mapping[str, object]) -> pd.DataFrame:
    """APW01 의 모듈 넷(환산비 0.25) + 비모듈 설비 DA01(환산비 1.2)."""
    rows = [_row(f"APW01{suffix}", "APW01", 0.25) for suffix in "ABCD"]
    rows.append(_row("DA01", None, 1.2))
    for row in rows:
        row.update(overrides.get(str(row["설비명"]), {}))
    return pd.DataFrame(rows, columns=list(EQUIPMENT_COLUMNS))


def _pm(unit: str = "APW01B") -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "설비명": unit,
                "비가동유형": "고장",
                "시작일": "2026-03-01",
                "종료일": "2026-03-31",
                "상세사유": "PM",
                "비고": None,
            }
        ],
        columns=list(DOWNTIME_COLUMNS),
    )


def _no_downtime() -> pd.DataFrame:
    return pd.DataFrame(columns=list(DOWNTIME_COLUMNS))


def _no_baseline() -> pd.DataFrame:
    return pd.DataFrame(columns=list(BASELINE_COLUMNS))


# ------------------------------------------------------------------- 설비키·지분


def test_the_key_is_the_parent_when_given_and_the_unit_otherwise() -> None:
    frame = pd.DataFrame({"설비명": ["A1", "A2", "B1"], PARENT_EQUIPMENT_COLUMN: ["A", "  ", None]})

    assert unit_keys(frame).tolist() == ["A", "A2", "B1"]
    # 컬럼이 없던 표(옛 리비전·옛 양식)는 행 하나가 한 대다.
    assert unit_keys(frame.drop(columns=[PARENT_EQUIPMENT_COLUMN])).tolist() == ["A1", "A2", "B1"]


def test_held_shares_split_one_among_the_modules_held_at_that_moment() -> None:
    keys = pd.Series(["A", "A", "A", "A", "B"])

    # 넷 다 보유 → 0.25 씩.
    all_held = held_unit_shares(keys, pd.Series([True, True, True, True, True]))
    assert all_held.tolist() == [0.25, 0.25, 0.25, 0.25, 1.0]
    # 하나를 반출하면 남은 셋이 한 대를 채우고, 반출된 모듈은 0 이다.
    one_out = held_unit_shares(keys, pd.Series([True, True, True, False, True]))
    assert one_out.tolist() == pytest.approx([1 / 3, 1 / 3, 1 / 3, 0.0, 1.0])
    # 아무것도 보유 중이 아니면(입고 전) 행 수로 나눈다 — 「입고 예정 1대」.
    none_held = held_unit_shares(keys, pd.Series([False, False, False, False, False]))
    assert none_held.tolist() == [0.25, 0.25, 0.25, 0.25, 1.0]
    for shares in (all_held, one_out, none_held):
        assert shares.groupby(keys).sum().tolist() == pytest.approx([1.0, 1.0])


def test_static_shares_ignore_holding() -> None:
    keys = pd.Series(["A", "A", "B"])

    assert static_unit_shares(keys).tolist() == [0.5, 0.5, 1.0]


def test_fractional_counts_are_written_without_trailing_zeros() -> None:
    assert format_unit_count(3.0) == "3"
    assert format_unit_count(0.25) == "0.25"
    assert format_unit_count(0.75) == "0.75"
    assert format_unit_count(1 / 3) == "0.33"
    assert format_unit_count(1234.5) == "1,234.5"
    assert format_unit_count(0.999999999) == "1"


# ----------------------------------------------------------------------- 검증


def test_the_parent_is_normalized_and_old_frames_without_it_still_pass() -> None:
    frame = _modules(APW01A={PARENT_EQUIPMENT_COLUMN: "  APW01 "}, DA01={"Main 설비": "  "})

    prepared = prepare_equipment_master(frame)

    assert prepared[PARENT_EQUIPMENT_COLUMN].tolist()[:1] == ["APW01"]
    assert pd.isna(prepared.loc[prepared["설비명"].eq("DA01"), PARENT_EQUIPMENT_COLUMN].item())
    legacy = prepare_equipment_master(frame.drop(columns=[PARENT_EQUIPMENT_COLUMN]))
    assert legacy[PARENT_EQUIPMENT_COLUMN].isna().all()


def test_a_parent_that_is_also_a_standalone_unit_is_rejected() -> None:
    """APW01 을 설비 행으로도, 모듈 묶음으로도 두면 같은 설비를 두 번 센다."""
    frame = pd.concat(
        [_modules(), pd.DataFrame([_row("APW01", None, 1.0)], columns=list(EQUIPMENT_COLUMNS))],
        ignore_index=True,
    )

    with pytest.raises(UnitGroupCollisionError, match="Main 설비") as raised:
        prepare_equipment_master(frame)

    # 충돌한 **양쪽 설비명**을 적는다 — 설비 행과 그 이름을 Main 설비로 적은 모듈 행 넷.
    assert raised.value.collisions == {"APW01": ("APW01A", "APW01B", "APW01C", "APW01D")}
    message = str(raised.value)
    assert "설비 행 APW01 · 모듈 행 APW01A, APW01B, APW01C, APW01D" in message
    # 저장 경로의 고칠 길: 두 행이 모두 지금 편집본에 있으니 한쪽을 지운다.
    assert "한쪽만 남기세요" in message
    assert "붙여넣기" not in message


def test_a_paste_collision_names_where_each_side_came_from() -> None:
    """붙여넣기는 설비명 기준 upsert 라 이미 있는 행을 지우지 못한다 — 출처와 그 사실을 말한다.

    점검 A3(2026-10-08): 저장본에 모듈 행 12A·12B 가 있는데 설비 행 12 를 붙여넣으면 「설비 행을
    지우고 모듈 행만 남기세요: ['12']」라고만 해, 붙여넣은 것이 바로 그 설비 행이라 거꾸로 읽혔다.
    """
    collisions = {"SMP-DAF-12": ("SMP-DAF-12A", "SMP-DAF-12B")}
    modules = {"SMP-DAF-12A", "SMP-DAF-12B"}

    message = unit_group_collision_message(collisions, pasted={"SMP-DAF-12"}, existing=modules)

    assert "설비 행 SMP-DAF-12(붙여넣기) · 모듈 행 SMP-DAF-12A, SMP-DAF-12B(편집본)" in message, (
        message
    )
    # 편집본은 저장 안 한 편집을 담을 수 있다 — 「저장된」이 아니라 「이미 있는(편집본의)」 행이다.
    assert "붙여넣기는 이미 있는(편집본의) 행을 지우지 않습니다 — " in message
    assert "설비 마스터 표에서 지운 뒤 다시 미리보세요" in message
    assert "직접 편집" not in message
    assert "두 곳 모두" not in message
    # 양쪽이 모두 붙여넣은 표 안에 있으면 붙여넣을 표를 고친다.
    inside = unit_group_collision_message(
        collisions, pasted={"SMP-DAF-12", "SMP-DAF-12A", "SMP-DAF-12B"}
    )
    assert "붙여넣을 표에서 한쪽을 빼고 다시 미리보세요." in inside
    assert "직접 편집" not in inside


def test_a_name_pasted_again_over_the_buffer_is_marked_as_both() -> None:
    """편집본에도 있는 이름을 다시 붙여넣었으면 출처는 둘 다다 — 한 곳에서만 빼면 다시 막힌다."""
    collisions = {"SMP-DAF-12": ("SMP-DAF-12A", "SMP-DAF-12B")}
    existing = {"SMP-DAF-12", "SMP-DAF-12A", "SMP-DAF-12B"}

    message = unit_group_collision_message(collisions, pasted={"SMP-DAF-12"}, existing=existing)

    assert "설비 행 SMP-DAF-12(붙여넣기·편집본) · 모듈 행 SMP-DAF-12A, SMP-DAF-12B(편집본)" in (
        message
    ), message
    assert message.endswith(" (붙여넣기·편집본) 이름은 두 곳 모두에서 빼야 합니다.")
    # 모두 붙여넣었더라도 편집본에 있던 이름이 끼면 붙여넣을 표만 고쳐서는 풀리지 않는다.
    every = unit_group_collision_message(collisions, pasted=existing, existing=existing)
    assert "붙여넣을 표에서 한쪽을 빼고" not in every
    assert "설비 마스터 표에서 지운 뒤" in every


def test_a_collision_already_in_the_buffer_is_not_blamed_on_the_paste() -> None:
    """붙여넣은 이름이 충돌에 하나도 없으면 편집본 안의 충돌이다 — 설비 마스터 표에서 고치라고만
    한다(지금 화면에 있는 자리 — 옛 「직접 편집」 은 개편 D 로 없어졌다)."""
    collisions = {"SMP-DAF-12": ("SMP-DAF-12A",)}

    message = unit_group_collision_message(
        collisions, pasted={"OTHER-01"}, existing={"SMP-DAF-12", "SMP-DAF-12A", "OTHER-01"}
    )

    assert "설비 행 SMP-DAF-12(편집본) · 모듈 행 SMP-DAF-12A(편집본)" in message, message
    assert message.endswith(
        "붙여넣기 전 편집본에 이미 있던 충돌입니다 — 설비 마스터 표에서 한쪽을 지운 뒤 다시 "
        "미리보세요."
    )
    assert "붙여넣기는" not in message


@pytest.mark.parametrize("column", ["동", "공정소분류", "투자구분"])
def test_modules_of_one_unit_must_agree_on_filter_columns(column: str) -> None:
    """필터가 설비 하나를 쪼개면 지분 합이 1 이 아니게 된다."""
    value = "C2" if column == "동" else "OTHER"
    frame = _modules(APW01D={column: value})

    with pytest.raises(ValueError, match="Main 설비"):
        prepare_equipment_master(frame)


def test_modules_whose_ratios_were_left_at_one_are_flagged() -> None:
    inflated = prepare_equipment_master(
        _modules(**{f"APW01{suffix}": {"환산비": 1.0} for suffix in "ABCD"})
    )

    assert module_group_warnings(inflated)
    assert "APW01" in module_group_warnings(inflated)[0]
    assert module_group_warnings(prepare_equipment_master(_modules())) == []


def _ratio_groups() -> pd.DataFrame:
    """Main 설비 묶음 다섯 — 합 1.2(0.6 둘) · 1(0.25 넷) · 0.99(0.33 셋 — 허용 오차 안) ·
    2(빈 환산비 둘 — 1 로 셈) · 0.9(0.3 셋), 한 줄 묶음 하나(0.5 — 묶음이 아니다), 비모듈 설비
    하나(1.2)."""
    rows = [
        _row("DEMO-M1", "DEMO-MAIN-01", 0.6),
        _row("DEMO-M2", " DEMO-MAIN-01 ", 0.6),
        *(_row(f"DEMO-Q{n}", "DEMO-MAIN-02", 0.25) for n in range(4)),
        *(_row(f"DEMO-T{n}", "DEMO-MAIN-03", 0.33) for n in range(3)),
        _row("DEMO-B1", "DEMO-MAIN-04", None),  # type: ignore[arg-type]
        _row("DEMO-B2", "DEMO-MAIN-04", None),  # type: ignore[arg-type]
        *(_row(f"DEMO-L{n}", "DEMO-MAIN-05", 0.3) for n in range(3)),
        _row("DEMO-S1", "DEMO-MAIN-06", 0.5),
        _row("DEMO-DA01", None, 1.2),
    ]
    return pd.DataFrame(rows, columns=list(EQUIPMENT_COLUMNS))


def test_module_groups_whose_ratios_do_not_add_up_to_one_are_listed() -> None:
    """Main 설비 묶음의 환산비 합이 1(±0.01)이 아니면 점검 결과에 Main 설비 · 모듈 수 ·
    합(넷째 자리) 한 줄씩 — 0.6 둘(1.2) · 빈 환산비 둘(1 로 세어 2) · 0.3 셋(0.9). 0.25 넷 ·
    0.33 셋(0.99 — 부동소수 끝자리로 경계 밖에 새지 않는다)은 맞고, 한 줄 묶음 · 비모듈 설비는
    묶음이 아니다. Main 설비 앞뒤 공백은 걷어 한 묶음이다. 계산 · 저장은 그대로라 저장 정규화도
    받는다."""
    frame = _ratio_groups()
    groups = module_ratio_sum_groups(frame)
    assert list(groups.columns) == list(MODULE_RATIO_SUM_COLUMNS)
    assert groups.to_dict("records") == [
        {PARENT_EQUIPMENT_COLUMN: "DEMO-MAIN-01", "모듈 수": 2, "환산비 합": 1.2},
        {PARENT_EQUIPMENT_COLUMN: "DEMO-MAIN-04", "모듈 수": 2, "환산비 합": 2.0},
        {PARENT_EQUIPMENT_COLUMN: "DEMO-MAIN-05", "모듈 수": 3, "환산비 합": 0.9},
    ]
    saved = prepare_equipment_master(frame)
    assert module_ratio_sum_content(module_ratio_sum_groups(saved)) == [
        ("DEMO-MAIN-01", 1.2),
        ("DEMO-MAIN-04", 2.0),
        ("DEMO-MAIN-05", 0.9),
    ]
    assert module_ratio_sum_mark(groups) == "합이 1 이 아닌 모듈 환산비 묶음 3개"
    full = module_ratio_sum_full(groups)
    assert full is not None
    assert full.startswith("합이 1 이 아닌 모듈 환산비 묶음 3개 — ")
    assert "DEMO-MAIN-01 1.2, DEMO-MAIN-04 2, DEMO-MAIN-05 0.9." in full
    assert "환산비 칸" in full


def test_module_groups_that_add_up_to_one_raise_nothing() -> None:
    """합이 맞는 표 · 묶음 없는 표 · 빈 표 · Main 설비 칸이 없는 표는 빈 결과(같은 칸)이고 글이
    없다."""
    for frame in (
        _modules(),
        _modules().drop(columns=[PARENT_EQUIPMENT_COLUMN]),
        _modules().iloc[0:0],
        _modules().assign(**{PARENT_EQUIPMENT_COLUMN: None}),
    ):
        groups = module_ratio_sum_groups(frame)
        assert groups.empty and list(groups.columns) == list(MODULE_RATIO_SUM_COLUMNS)
        assert module_ratio_sum_mark(groups) is None
        assert module_ratio_sum_full(groups) is None


def test_the_full_text_names_five_groups_and_counts_the_rest() -> None:
    """전문은 앞 다섯 묶음만 이름과 합으로 적고 나머지는 「외 n개」 다."""
    rows = [
        _row(f"DEMO-G{group}-{n}", f"DEMO-MAIN-{group:02d}", 0.6)
        for group in range(1, 8)
        for n in range(2)
    ]
    groups = module_ratio_sum_groups(pd.DataFrame(rows, columns=list(EQUIPMENT_COLUMNS)))
    full = module_ratio_sum_full(groups)
    assert full is not None
    assert "DEMO-MAIN-05 1.2 외 2개." in full and "DEMO-MAIN-06" not in full


# ---------------------------------------------------------------------- 대수 축


def test_one_module_down_is_a_quarter_of_a_unit_in_the_weekly_count() -> None:
    weekly = build_weekly_equipment_availability(
        _no_baseline(),
        _modules(),
        _pm(),
        start_date=date(2026, 3, 9),
        end_date=date(2026, 3, 15),
    )

    row = weekly.loc[weekly["공정소분류"].eq(PROCESS)].iloc[0]
    # APW01 한 대 + DA01 한 대. 모듈 넷이 넷으로 세어지면 5가 된다.
    assert row["총대수"] == 2.0
    assert row["가용대수"] == 1.75
    assert row["비가동대수"] == 0.25
    assert row["운영비가동대수"] == 0.25


def test_removing_one_module_leaves_the_unit_whole() -> None:
    frame = _modules(APW01D={"정지일정": "2026-05-10"})

    status = build_equipment_status_as_of(frame, _no_downtime(), as_of=date(2026, 6, 15))
    shares = status.set_index("설비명")[UNIT_SHARE_COLUMN]

    assert shares["APW01D"] == 0.0
    assert shares[["APW01A", "APW01B", "APW01C"]].sum() == pytest.approx(1.0)
    assert status.groupby(UNIT_KEY_COLUMN)[UNIT_SHARE_COLUMN].sum().round(9).eq(1.0).all()


def test_a_unit_not_yet_arrived_is_one_planned_unit() -> None:
    frame = _modules(
        **{f"APW01{s}": {"반입일정": "2026-09-01", "Qual일정": "2026-09-20"} for s in "ABCD"}
    )

    status = build_equipment_status_as_of(frame, _no_downtime(), as_of=date(2026, 6, 15))
    planned = status.loc[status["상태"].eq("입고 예정"), UNIT_SHARE_COLUMN].sum()

    assert planned == pytest.approx(1.0)


def test_spans_split_where_a_sibling_changes_the_share_only_when_asked() -> None:
    frame = _modules(APW01D={"정지일정": "2026-05-10"})
    start, end = date(2026, 4, 1), date(2026, 6, 30)

    plain = build_equipment_lifecycle_spans(frame, _no_downtime(), start_date=start, end_date=end)
    shared = build_equipment_lifecycle_spans(
        frame, _no_downtime(), start_date=start, end_date=end, with_unit_share=True
    )

    # Gantt 가 보는 구간은 그대로다 — APW01A 는 석 달 내내 「가용」 한 구간.
    assert UNIT_SHARE_COLUMN not in plain.columns
    assert len(plain.loc[plain["설비명"].eq("APW01A")]) == 1
    # 대수를 셀 구간은 D 가 빠지는 날 끊긴다(0.25 → 1/3).
    module_a = shared.loc[shared["설비명"].eq("APW01A")]
    assert module_a[UNIT_SHARE_COLUMN].round(6).tolist() == [0.25, round(1 / 3, 6)]
    assert module_a["상태"].unique().tolist() == ["가용"]


def test_monthly_counts_units_while_the_converted_count_sums_ratios() -> None:
    frame = _modules()
    spans = build_equipment_lifecycle_spans(
        frame,
        _no_downtime(),
        start_date=date(2025, 12, 1),
        end_date=date(2026, 7, 31),
        with_unit_share=True,
    )
    cutoff = pd.DataFrame({"공정": [PROCESS], "제품구분": ["*"], "Cutoff일수": [0]})

    monthly = build_monthly_equipment_availability(
        spans,
        _no_baseline(),
        cutoff,
        [202606],
        conversion_ratios=dict(zip(frame["설비명"], frame["환산비"], strict=True)),
    )
    subtotal = available_subtotal(monthly).iloc[0]

    # 대수: APW01 1대 + DA01 1대. 능력: 0.25 × 4 + 1.2.
    assert subtotal["Dynamic가용대수"] == pytest.approx(2.0)
    assert subtotal["Dynamic가용환산대수"] == pytest.approx(2.2)


def test_transition_events_carry_the_unit_key() -> None:
    events = build_milestone_transition_events(
        _modules(),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 31),
        as_of=date(2026, 1, 31),
    )

    arrivals = events.loc[events["전환단계"].eq("입고")]
    assert len(arrivals) == 5
    assert arrivals.drop_duplicates([UNIT_KEY_COLUMN, "전환단계", "전환일"]).shape[0] == 2


# ------------------------------------------------------------------ 입력·저장


def test_a_paste_without_the_parent_column_is_still_accepted() -> None:
    """Main 설비 컬럼이 없는 옛 표도 그대로 읽힌다."""
    frame = _modules().drop(columns=[PARENT_EQUIPMENT_COLUMN])
    content = frame.to_csv(sep="\t", index=False)

    result = _read_whole_master(content)

    assert result[PARENT_EQUIPMENT_COLUMN].isna().all()
    assert len(result) == 5


def test_the_parent_survives_a_csv_round_trip() -> None:
    prepared = prepare_equipment_master(_modules())

    result = _read_whole_master(equipment_csv_bytes(prepared))

    assert result[PARENT_EQUIPMENT_COLUMN].tolist()[:4] == ["APW01"] * 4
    assert result["환산비"].tolist()[:4] == [0.25] * 4


def test_the_parent_survives_a_save_and_load(tmp_path: Path) -> None:
    repository = DuckDBEquipmentRepository(tmp_path / "equipment.duckdb")
    repository.initialize()
    prepared = prepare_equipment_master(_modules())

    saved = repository.save_snapshot(_no_baseline(), prepared, _no_downtime(), note="모듈")
    loaded = repository.load_snapshot(saved.revision.revision_id).equipment

    assert loaded[PARENT_EQUIPMENT_COLUMN].isna().tolist() == [False] * 4 + [True]
    assert loaded[PARENT_EQUIPMENT_COLUMN].dropna().tolist() == ["APW01"] * 4
    assert loaded["환산비"].tolist() == [0.25, 0.25, 0.25, 0.25, 1.2]


# ------------------------------------------------------------------ 표기·화면 집계


def test_a_zero_never_prints_with_a_minus_sign() -> None:
    assert format_unit_count(-0.0) == "0"
    assert format_unit_count(-0.000001) == "0"


def _one_removed_one_down() -> pd.DataFrame:
    """D 를 반출해 남은 셋이 1/3 씩, 그중 B 가 PM. 1/3 짜리 합끼리 빼면 -0.0 이 남는다."""
    frame = _modules(APW01D={"정지일정": "2026-02-01"})
    return build_equipment_status_as_of(frame, _pm_mid_march(), as_of=date(2026, 3, 15))


def _pm_mid_march() -> pd.DataFrame:
    return _pm("APW01B").assign(시작일="2026-03-01")


def _space_counts(rows: pd.DataFrame, downtime: pd.DataFrame) -> dict[str, float]:
    """층 상세 범례 대수(공정구분 기준·모두 켬). 이 표의 공정구분(L1)은 그룹 밖이라
    「그 밖」이다."""
    boundaries = unit_boundaries(rows, downtime, today=date(2026, 3, 15))
    return space_legend_counts(
        rows, boundaries, choice=default_color_choice(), as_of=date(2026, 3, 15)
    )


def test_space_counts_add_up_without_a_negative_zero() -> None:
    counts = _space_counts(_one_removed_one_down(), _pm_mid_march())

    assert counts == pytest.approx({LEGEND_DEFAULT: 1 + 1, LEGEND_OFFLINE: 1 / 3}, abs=1e-6)
    # 정지해 도면에서 빠진(반출/이설일정이 없어 정지일이 도면 이탈일) 모듈은 어느 칸에도
    # 들지 않는다. 음수 0 도 남지 않는다.
    assert all(math.copysign(1.0, value) == 1.0 for value in counts.values())


def test_one_placed_module_places_the_whole_unit() -> None:
    """상자는 모듈 한 행에만 그린다. 그래도 설비는 통째로 배치된 것이다."""
    status = build_equipment_status_as_of(_modules(), _no_downtime(), as_of=date(2026, 3, 15))
    placed = status.loc[status["설비명"].isin(["APW01A", "DA01"])]

    counted = placed_unit_rows(status, placed)

    assert _space_counts(counted, _no_downtime()) == {LEGEND_DEFAULT: 2.0}
    assert equipment_unit_total(counted) == 2.0
    assert len(counted) == 5


def test_one_down_module_per_unit_is_not_read_as_whole_units() -> None:
    """설비마다 모듈 하나씩 멈추면 행 수와 설비 수가 같다 — 그래도 「2대」가 아니다."""
    frame = pd.concat(
        [
            _modules(),
            pd.DataFrame(
                [_row(f"APW02{suffix}", "APW02", 0.25) for suffix in "ABCD"],
                columns=list(EQUIPMENT_COLUMNS),
            ),
        ],
        ignore_index=True,
    )
    downtime = pd.concat([_pm("APW01B"), _pm("APW02C")], ignore_index=True)

    inactive = build_inactive_equipment(frame, downtime, as_of=date(2026, 3, 15))

    assert _rows_label(inactive, partial=True) == "호기 행 2 · 설비 2대에 걸침"
    # 비모듈 행만 있으면 지금까지와 같다.
    only_da = build_inactive_equipment(frame, _pm("DA01"), as_of=date(2026, 3, 15))
    assert _rows_label(only_da, partial=True) == "1대"


def test_a_unit_transition_is_confirmed_when_any_module_is() -> None:
    """Qual상태가 모듈마다 다르면 정렬 순서가 답을 정하면 안 된다."""
    frame = _modules(APW01A={"Qual상태": "계획"}, APW01C={"Qual상태": "계획"})
    frame.loc[frame["설비명"].eq("APW01D"), "Qual상태"] = "계획"
    events = build_milestone_transition_events(
        frame,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 31),
        as_of=date(2026, 1, 31),
    )

    qual = unit_transitions(events).loc[lambda table: table["전환단계"].eq("Qual")]

    # APW01B 하나만 완료 — 설비 APW01 의 Qual 은 확정·완료로 센다. DA01 도 완료다.
    assert qual.set_index(UNIT_KEY_COLUMN)["Qual확정"].to_dict() == {"APW01": True, "DA01": True}


@pytest.mark.parametrize("header", ["Main 설비(선택)", "모체호기(선택)", "모체 호기(선택)"])
def test_a_misspelled_parent_header_is_rejected_not_blanked(header: str) -> None:
    content = (
        _modules().rename(columns={PARENT_EQUIPMENT_COLUMN: header}).to_csv(sep="\t", index=False)
    )

    with pytest.raises(ValueError, match="Main 설비 열 이름이 다릅니다"):
        _read_whole_master(content)


def test_a_csv_header_with_a_trailing_space_is_still_the_parent() -> None:
    prepared = prepare_equipment_master(_modules())
    payload = (
        equipment_csv_bytes(prepared).decode("utf-8-sig").replace("Main 설비", "Main 설비 ", 1)
    )

    result = _read_whole_master(payload.encode("utf-8-sig"))

    assert result[PARENT_EQUIPMENT_COLUMN].tolist()[:4] == ["APW01"] * 4
