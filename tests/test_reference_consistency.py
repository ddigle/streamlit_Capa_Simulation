# Purpose: 기준정보 편집이 계산에 필요한 다른 표의 행·값을 깨뜨리면 적용 전에 걸리는지 검증한다.

"""**저장은 되는데 화면에서 터지는 일**을 저장 경계에서 막는지 본다.

사내에서 실제로 겪은 순서가 이랬다(2026-09-23). `RQ_UPEH` 의 빈 월 칸에 값을 넣고 적용
→ 정상 완료 → Capa LOB Summary 로 가니 「RQ_LOT_RATIO 연결값이 없는 대당 Capa 기준이
있습니다」. 빈 칸을 채우는 것은 값 수정이 아니라 **경로를 하나 더 만드는 일**인데, 저장
경계에 표 사이 정합성을 보는 검사가 없었다.

여기서 고정하는 것은 셋이다 — 새 조합을 찾는가, 측정률 두 표를 **함께** 보는가,
**이미 어긋나 있던 것은 건드리지 않는가.**

끝의 묶음은 적용 경계의 검증 조합(`validate_upeh_edit`·`validate_required_edit`)이 위 판정을
정해진 순서로 묶어 문구 그대로 하나의 오류로 내는지 본다.
"""

from __future__ import annotations

from collections.abc import Mapping

import pandas as pd
import pytest

from capa_simulation.alerts import SHORT_LIMIT, short_text
from capa_simulation.services.core_data_derivation import CUSTOM_BLANK
from capa_simulation.services.reference_consistency import (
    added_performance_keys,
    cleared_keys_in_use,
    describe_cleared_keys_in_use,
    describe_missing_path_rows,
    describe_missing_ratio_rows,
    describe_nonpositive_keys_in_use,
    missing_ratio_rows,
    missing_required_rows,
    nonpositive_keys_in_use,
    revived_ratio_notice,
    revived_route_rows,
    validate_required_edit,
    validate_upeh_edit,
)
from capa_simulation.services.unit_capacity import PERFORMANCE_KEYS


def _row(month: int, process: str = "Process-A", stack: str = "8") -> dict[str, object]:
    return {
        "생산계획년월": month,
        "Area_Name": "Main",
        "공정": process,
        "STEP_SEQ": 10,
        "MCP_SEQ": 1,
        "양산구분": "양산",
        "제품정보": "DEMO-A",
        "Stack": stack,
        "CUSTOM": CUSTOM_BLANK,
        "WF 구분": "Top",
    }


def _upeh(rows: list[dict[str, object]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["소요기준"] = "WF"
    frame["UPEH"] = 100.0
    frame["ST"] = 0.0
    return frame


def _ratio(rows: list[dict[str, object]], value_column: str) -> pd.DataFrame:
    frame = pd.DataFrame(rows) if rows else pd.DataFrame(columns=PERFORMANCE_KEYS)
    frame[value_column] = 1.0
    return frame


def _tables(
    lot_rows: list[dict[str, object]], wf_rows: list[dict[str, object]]
) -> dict[str, pd.DataFrame]:
    return {
        "RQ_LOT_RATIO": _ratio(lot_rows, "Lot 측정률"),
        "RQ_WF_RATIO": _ratio(wf_rows, "WF측정률"),
    }


def test_filling_an_empty_month_is_reported_as_a_new_path() -> None:
    """빈 칸 채우기는 값 수정이 아니라 행 추가다. 그것이 이 검사의 출발점이다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])

    added = added_performance_keys(before, after)

    assert len(added) == 1
    assert added.loc[0, "생산계획년월"] == 202609


def test_both_ratio_tables_are_reported_at_once() -> None:
    """Lot 만 채우면 다음 조인에서 WF 로 같은 문구가 이어진다. 한 번에 알린다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    added = added_performance_keys(before, after)

    missing = missing_ratio_rows(added, _tables([_row(202608)], [_row(202608)]))

    assert set(missing) == {"RQ_LOT_RATIO", "RQ_WF_RATIO"}
    message = describe_missing_ratio_rows(missing)
    assert "Lot측정률" in message and "WF측정률" in message
    # 어느 달 어느 경로인지 말해 줘야 그 칸을 찾을 수 있다.
    assert "202609" in message and "Process-A" in message


def test_a_path_that_already_has_ratio_rows_passes() -> None:
    """측정률이 갖춰진 경로를 채우는 것은 막을 이유가 없다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    added = added_performance_keys(before, after)

    missing = missing_ratio_rows(
        added, _tables([_row(202608), _row(202609)], [_row(202608), _row(202609)])
    )

    assert missing == {}


def test_a_pre_existing_gap_does_not_block_an_unrelated_edit() -> None:
    """**이미 어긋나 있던 것은 건드리지 않는다.**

    막으면 상관없는 칸 하나를 고치려던 사람이 자기가 만들지 않은 문제에 걸려 아무것도
    못 한다. 되돌릴 길까지 막는 셈이다.
    """
    # 202608 은 처음부터 측정률이 없다. 편집은 그 행을 건드리지 않았다.
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608)])

    added = added_performance_keys(before, after)

    assert added.empty
    assert missing_ratio_rows(added, _tables([], [])) == {}


def test_only_one_side_missing_is_reported_alone() -> None:
    """Lot 은 있고 WF 만 없으면 WF 만 말한다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    added = added_performance_keys(before, after)

    missing = missing_ratio_rows(added, _tables([_row(202608), _row(202609)], [_row(202608)]))

    assert set(missing) == {"RQ_WF_RATIO"}


def test_whitespace_and_month_shape_do_not_create_false_gaps() -> None:
    """조인과 **같은 규칙으로** 줄여야 없는 결손을 있다고 하지 않는다.

    `_join_reference` 는 월 정규화·공백 제거·`Area_Name` 정규화를 거쳐 맞댄다.
    """
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    ratio_row = _row(202609)
    ratio_row["공정"] = " Process-A "
    ratio_row["Area_Name"] = "main"
    lot = [_row(202608), ratio_row]

    added = added_performance_keys(before, after)
    missing = missing_ratio_rows(added, _tables(lot, [_row(202608), _row(202609)]))

    assert missing == {}


def test_the_missing_ratio_message_matches_the_one_point_zero_assumption() -> None:
    """측정률 행이 없으면 계산은 멈추지 않고 1.0 으로 가정한다(40a09b8).

    그 뒤로도 문구가 「계산 화면을 열 때 … 멈춥니다」였다. 막는 것은 정책으로 남기되(새 경로는
    측정률을 먼저 갖춘다) 이유는 지금 동작대로 말한다.
    """
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    missing = missing_ratio_rows(
        added_performance_keys(before, after), _tables([_row(202608)], [_row(202608)])
    )

    message = describe_missing_ratio_rows(missing)

    assert "멈춥니다" not in message
    assert "1.0 으로 가정" in message


def _run_rate(values: dict[tuple[int, str], float | None]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"생산계획년월": month, "공정": process, "양산구분": "양산", "CAPA_RUN_RATE": value}
            for (month, process), value in values.items()
        ]
    )


def test_clearing_a_cell_an_upeh_path_uses_is_reported() -> None:
    """효율·여유율·일수는 중립값이 없어, 경로가 쓰는 칸을 비우면 계산 전체가 멈춘다(결함 4).

    **쓰는 경로가 없는 칸을 비우는 것은 막지 않는다.** 처음부터 비어 있던 칸도 이번 편집이 만든
    문제가 아니라 세지 않는다.
    """
    before = _run_rate(
        {
            (202608, "Process-A"): 0.9,
            (202609, "Process-A"): 0.9,
            (202608, "Process-B"): 0.9,
            (202609, "Process-B"): None,
        }
    )
    # A 의 202609 와 B 의 202608 을 비웠다. B 의 202609 는 처음부터 비어 있었다.
    after = _run_rate({(202608, "Process-A"): 0.9})
    upeh = _upeh([_row(202608), _row(202609), _row(202609, "Process-B")])

    cleared = cleared_keys_in_use("RQ_RUN_RATE", before, after, "CAPA_RUN_RATE", {"RQ_UPEH": upeh})

    assert cleared.to_dict("records") == [
        {"생산계획년월": 202609, "공정": "Process-A", "양산구분": "양산"}
    ]
    message = describe_cleared_keys_in_use("효율", "RQ_RUN_RATE", cleared)
    assert "「효율」 표에서 값을 지운 칸 1개" in message
    assert "202609 · 공정=Process-A / 양산구분=양산" in message
    assert "RQ_RUN_RATE 연결값이 없는 대당 Capa 기준" in message


def test_a_path_the_calculation_skips_does_not_hold_a_cell() -> None:
    """BOX·PCB 소요기준 행은 조인 전에 빠진다. 그 행만 쓰는 칸은 비워도 계산이 멈추지 않는다."""
    before = _run_rate({(202608, "Process-A"): 0.9})
    after = before.head(0)
    upeh = _upeh([_row(202608)])
    upeh["소요기준"] = " box "

    assert cleared_keys_in_use(
        "RQ_RUN_RATE", before, after, "CAPA_RUN_RATE", {"RQ_UPEH": upeh}
    ).empty


def test_the_cleared_message_asks_for_a_value_above_zero() -> None:
    """「그 칸에 값을 넣거나」로는 0 을 넣어도 되는 줄 안다. 여유율·일수의 0 도 계산을 멈춘다."""
    cleared = pd.DataFrame([{"생산계획년월": 202608, "공정": "Process-A"}])

    message = describe_cleared_keys_in_use("일수", "RQ_RUN_DAY", cleared)

    assert "0보다 큰 값을 넣거나" in message


# ---------------------------- 2026-09-29 2차 리뷰: 새 경로의 효율·여유율·일수, 쓰는 칸의 0


def _required_tables(
    run_rate: Mapping[int, float | None],
    vital: Mapping[int, float | None],
    run_day: Mapping[int, float | None],
) -> dict[str, pd.DataFrame]:
    """Process-A·양산 한 경로가 쓰는 세 표. 값이 `None` 인 달은 행이 없다."""

    def frame(values: Mapping[int, float | None], value_column: str, mass: bool) -> pd.DataFrame:
        rows = [
            {
                "생산계획년월": month,
                "공정": "Process-A",
                **({"양산구분": "양산"} if mass else {}),
                value_column: value,
            }
            for month, value in values.items()
            if value is not None
        ]
        columns = ["생산계획년월", "공정", *(["양산구분"] if mass else []), value_column]
        return pd.DataFrame(rows, columns=columns)

    return {
        "RQ_RUN_RATE": frame(run_rate, "CAPA_RUN_RATE", True),
        "RQ_VITAL": frame(vital, "편중률", True),
        "RQ_RUN_DAY": frame(run_day, "RUN_DAY", False),
    }


def _calculation_halts(upeh: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> bool:
    """그 표들로 대당 Capa 를 돌리면 멈추는가. 측정률 표가 없으면 비워 1.0 가정으로 둔다."""
    from capa_simulation.services.unit_capacity import calculate_unit_capacity

    ratio = pd.DataFrame(columns=PERFORMANCE_KEYS)
    try:
        calculate_unit_capacity(
            upeh,
            tables["RQ_RUN_RATE"],
            tables["RQ_VITAL"],
            pd.DataFrame({"공정": ["Process-A"], "모듈수": [1.0]}),
            tables["RQ_RUN_DAY"],
            tables.get("RQ_LOT_RATIO", ratio.assign(**{"Lot 측정률": pd.Series(dtype="float64")})),
            tables.get("RQ_WF_RATIO", ratio.assign(**{"WF측정률": pd.Series(dtype="float64")})),
        )
    except ValueError:
        return True
    return False


def test_filling_a_month_without_a_run_rate_row_is_reported_with_the_tab_and_key() -> None:
    """측정률만 보던 검사가 효율을 보지 않아, 효율 행이 없는 달을 채우면 계산 전체가 멈췄다.

    막을 때는 어느 탭 어느 (월, 키)인지와 멈추는 까닭을 말한다. 측정률 결손이 없으면 「1.0 으로
    가정」 문구는 나오지 않는다 — 효율에는 중립값이 없다.
    """
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    tables = _required_tables(
        run_rate={202608: 0.9},
        vital={202608: 1.0, 202609: 1.0},
        run_day={202608: 30.0, 202609: 30.0},
    )

    missing = missing_required_rows(before, after, tables)

    assert list(missing) == ["RQ_RUN_RATE"]
    assert missing["RQ_RUN_RATE"][["생산계획년월", "공정", "양산구분"]].to_dict("records") == [
        {"생산계획년월": 202609, "공정": "Process-A", "양산구분": "양산"}
    ]
    message = describe_missing_path_rows({}, missing)
    assert "「효율」 표에 1건 — 202609 · 공정=Process-A / 양산구분=양산" in message
    assert "RQ_RUN_RATE 연결값이 없는 대당 Capa 기준이 있습니다" in message
    assert "1.0 으로 가정" not in message
    # 막지 않았다면 계산이 정말 멈췄다 — 검사가 계산과 같은 것을 본다.
    assert _calculation_halts(after, tables)


def test_the_check_mirrors_which_values_stop_the_calculation() -> None:
    """여유율·일수 0 은 계산을 멈추고(없는 것과 같다), 효율 0 은 그 경로만 제외한다(있는 것)."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    cases = {
        "vital zero": ({202608: 0.9, 202609: 0.9}, {202608: 1.0, 202609: 0.0}, None, "RQ_VITAL"),
        "run day zero": ({202608: 0.9, 202609: 0.9}, {202608: 1.0, 202609: 1.0}, 0.0, "RQ_RUN_DAY"),
        "run rate zero": ({202608: 0.9, 202609: 0.0}, {202608: 1.0, 202609: 1.0}, None, None),
        "all present": ({202608: 0.9, 202609: 0.9}, {202608: 1.0, 202609: 1.0}, None, None),
    }
    for name, (run_rate, vital, run_day_0609, reported) in cases.items():
        tables = _required_tables(
            run_rate, vital, {202608: 30.0, 202609: 30.0 if run_day_0609 is None else run_day_0609}
        )

        missing = missing_required_rows(before, after, tables)

        assert list(missing) == ([reported] if reported else []), name
        assert _calculation_halts(after, tables) is bool(reported), name
    tables = _required_tables(
        {202608: 0.9, 202609: 0.9}, {202608: 1.0, 202609: 0.0}, {202608: 30.0, 202609: 30.0}
    )
    message = describe_missing_path_rows({}, missing_required_rows(before, after, tables))
    assert "(지금 값 0)" in message
    assert "RQ_VITAL의 편중률 값은 0보다 커야 합니다" in message


def test_ratio_and_required_gaps_come_in_one_message() -> None:
    """측정률과 효율이 함께 빠졌으면 한 오류문이다. 따로 알리면 하나를 채운 뒤 또 막힌다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    tables = _required_tables(
        run_rate={202608: 0.9}, vital={202608: 1.0}, run_day={202608: 30.0, 202609: 30.0}
    )
    ratio = missing_ratio_rows(
        added_performance_keys(before, after), _tables([_row(202608)], [_row(202608)])
    )

    message = describe_missing_path_rows(ratio, missing_required_rows(before, after, tables))

    for label in ("「효율」", "「여유율」", "「Lot측정률」", "「WF측정률」"):
        assert label in message, label
    assert "「일수」" not in message
    assert "측정률은 `1` 이 중립값" in message


def test_ratio_only_gaps_keep_the_ratio_message() -> None:
    """효율·여유율·일수가 갖춰졌으면 문구는 예전 측정률 문구 그대로다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    ratio = missing_ratio_rows(
        added_performance_keys(before, after), _tables([_row(202608)], [_row(202608)])
    )

    assert describe_missing_path_rows(ratio, {}) == describe_missing_ratio_rows(ratio)


def test_required_rows_skip_box_paths_and_pre_existing_gaps() -> None:
    """계산이 쓰지 않는 BOX 경로와, 이번 편집이 만들지 않은 결손은 막지 않는다."""
    before = _upeh([_row(202608)])
    tables = _required_tables(run_rate={}, vital={}, run_day={})

    box = _upeh([_row(202608), _row(202609)])
    box.loc[1, "소요기준"] = " box "
    assert missing_required_rows(before, box, tables) == {}
    # 202608 은 처음부터 세 표 모두 없었다. 편집은 그 경로를 새로 만들지 않았다.
    assert missing_required_rows(before, before.copy(), tables) == {}


def _vital(values: dict[tuple[int, str], float]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"생산계획년월": month, "공정": process, "양산구분": "양산", "편중률": value}
            for (month, process), value in values.items()
        ]
    )


def test_a_zero_in_a_cell_an_upeh_path_uses_is_reported() -> None:
    """여유율·일수의 0 은 비움과 같이 계산 전체를 멈춘다. 쓰는 칸만, 이번 편집이 만든 것만 센다."""
    before = _vital(
        {(202608, "Process-A"): 1.0, (202608, "Process-B"): 1.0, (202609, "Process-A"): 0.0}
    )
    # A·B 의 202608 을 0 으로 했다. B 는 쓰는 UPEH 경로가 없고, A 의 202609 는 원래 0 이었다.
    after = _vital(
        {(202608, "Process-A"): 0.0, (202608, "Process-B"): 0.0, (202609, "Process-A"): 0.0}
    )
    upeh = _upeh([_row(202608), _row(202609)])

    found = nonpositive_keys_in_use("RQ_VITAL", before, after, "편중률", {"RQ_UPEH": upeh})

    assert found.to_dict("records") == [
        {"생산계획년월": 202608, "공정": "Process-A", "양산구분": "양산", "편중률": 0.0}
    ]
    message = describe_nonpositive_keys_in_use("여유율", "RQ_VITAL", "편중률", found)
    assert "「여유율」 표에 0 이하 값을 넣은 칸 1개" in message
    assert "202608 · 공정=Process-A / 양산구분=양산 (넣은 값 0)" in message
    assert "RQ_VITAL의 편중률 값은 0보다 커야 합니다" in message
    # 음수도 같다(붙여넣기는 편집기의 하한을 지나지 않는다).
    negative = _vital({(202608, "Process-A"): -1.0})
    assert not nonpositive_keys_in_use(
        "RQ_VITAL", before, negative, "편중률", {"RQ_UPEH": upeh}
    ).empty


# ---------------------------- 적용 경계의 검증 조합(기준 정보 화면의 격자 적용·붙여넣기가 부른다)


def test_upeh_edit_validation_raises_the_one_combined_message() -> None:
    """측정률과 효율·여유율·일수 결손을 **한 오류문**으로 낸다 — 두 판정을 합친 문구 그대로다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    scenario_tables = {
        **_tables([_row(202608)], [_row(202608)]),
        **_required_tables(
            run_rate={202608: 0.9}, vital={202608: 1.0}, run_day={202608: 30.0, 202609: 30.0}
        ),
        "RQ_UPEH": before,
    }
    expected = describe_missing_path_rows(
        missing_ratio_rows(
            added_performance_keys(before, after),
            {name: scenario_tables[name] for name in ("RQ_LOT_RATIO", "RQ_WF_RATIO")},
        ),
        missing_required_rows(before, after, scenario_tables),
    )
    assert "「효율」" in expected and "「Lot측정률」" in expected

    with pytest.raises(ValueError) as raised:
        validate_upeh_edit(before, after, scenario_tables)

    assert str(raised.value) == expected


def test_upeh_edit_validation_passes_a_path_whose_rows_are_all_present() -> None:
    """측정률·효율·여유율·일수가 모두 있는 달을 채우는 것은 막지 않는다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    both = [_row(202608), _row(202609)]
    scenario_tables = {
        **_tables(both, both),
        **_required_tables(
            run_rate={202608: 0.9, 202609: 0.9},
            vital={202608: 1.0, 202609: 1.0},
            run_day={202608: 30.0, 202609: 30.0},
        ),
    }

    validate_upeh_edit(before, after, scenario_tables)


def test_upeh_edit_validation_needs_every_table_it_checks() -> None:
    """활성 시나리오에 검사할 표가 없으면 조용히 통과하지 않고 `KeyError` 로 멈춘다."""
    before = _upeh([_row(202608)])

    with pytest.raises(KeyError):
        validate_upeh_edit(before, before.copy(), _tables([_row(202608)], [_row(202608)]))


def _mi_upeh(st_values: list[float], bases: list[str] | None = None) -> pd.DataFrame:
    """Process-A·MI 경로 한 줄씩(달마다). MI 행은 ST 를 편집하고 UPEH 는 비어 있다."""
    months = [202608 + index for index in range(len(st_values))]
    frame = _upeh([{**_row(month), "Area_Name": "MI"} for month in months])
    return frame.assign(UPEH=None, ST=st_values, 소요기준=bases or ["WF"] * len(st_values))


def _mi_scenario_tables(months: list[int]) -> dict[str, pd.DataFrame]:
    rows = [{**_row(month), "Area_Name": "MI"} for month in months]
    return {
        **_tables(rows, rows),
        **_required_tables(
            run_rate=dict.fromkeys(months, 0.9),
            vital=dict.fromkeys(months, 1.0),
            run_day=dict.fromkeys(months, 30.0),
        ),
    }


@pytest.mark.parametrize("st_value", [0.0, -5.0])
def test_upeh_edit_validation_blocks_a_mi_st_that_becomes_zero_or_less(st_value: float) -> None:
    """MI 행 ST 0·음수는 대당 Capa 전체를 「MI 행 ST 값은 0보다 커야」로 멈춘다(사내 감사 E4).

    편집기 하한이 0 이라 0 을 받는다. 적용 경계에서 어느 (월, 경로)에 무슨 값을 넣었는지 적어
    막는다.
    """
    before = _mi_upeh([36.0, 36.0])
    after = _mi_upeh([36.0, st_value])

    with pytest.raises(ValueError) as raised:
        validate_upeh_edit(before, after, _mi_scenario_tables([202608, 202609]))

    message = str(raised.value)
    assert "MI 행 ST" in message and "0보다 커야" in message
    assert "202609" in message and "공정=Process-A" in message
    assert f"넣은 값 {st_value:g}" in message
    assert "202608 ·" not in message


def test_upeh_edit_validation_leaves_a_pre_existing_or_unused_mi_st_alone() -> None:
    """원래 0 이던 칸과 계산이 쓰지 않는 BOX 경로의 0 은 이번 편집이 만든 문제가 아니다."""
    before = _mi_upeh([0.0, 36.0, 36.0], bases=["WF", "WF", "BOX"])
    after = _mi_upeh([0.0, 40.0, 0.0], bases=["WF", "WF", "BOX"])

    validate_upeh_edit(before, after, _mi_scenario_tables([202608, 202609, 202610]))


def test_required_edit_validation_joins_cleared_then_nonpositive() -> None:
    """여유율의 쓰는 칸 하나를 비우고 하나를 0 으로 하면 두 문구를 그 순서로 한 오류문에 잇는다."""
    before = _vital({(202608, "Process-A"): 1.0, (202609, "Process-A"): 1.0})
    after = _vital({(202608, "Process-A"): 0.0})
    upeh = _upeh([_row(202608), _row(202609)])
    cleared = cleared_keys_in_use("RQ_VITAL", before, after, "편중률", {"RQ_UPEH": upeh})
    nonpositive = nonpositive_keys_in_use("RQ_VITAL", before, after, "편중률", {"RQ_UPEH": upeh})
    assert not cleared.empty and not nonpositive.empty
    expected = " ".join(
        [
            describe_cleared_keys_in_use("여유율", "RQ_VITAL", cleared),
            describe_nonpositive_keys_in_use("여유율", "RQ_VITAL", "편중률", nonpositive),
        ]
    )

    with pytest.raises(ValueError) as raised:
        validate_required_edit("RQ_VITAL", "여유율", before, after, "편중률", {"RQ_UPEH": upeh})

    assert str(raised.value) == expected


def test_required_edit_validation_lets_a_zero_run_rate_through() -> None:
    """효율 0 은 그 경로만 제외라 계산이 멈추지 않는다. 비우지 않았으면 막지 않는다."""
    before = _run_rate({(202608, "Process-A"): 0.9})
    after = _run_rate({(202608, "Process-A"): 0.0})
    upeh = _upeh([_row(202608)])

    validate_required_edit("RQ_RUN_RATE", "효율", before, after, "CAPA_RUN_RATE", {"RQ_UPEH": upeh})


def test_required_edit_validation_reports_only_the_cleared_cell_for_run_rate() -> None:
    """효율에서 쓰는 칸을 비우면 비운 칸 문구 하나만 낸다(0 이하 검사는 여유율·일수뿐)."""
    before = _run_rate({(202608, "Process-A"): 0.9})
    after = before.head(0)
    upeh = _upeh([_row(202608)])
    cleared = cleared_keys_in_use("RQ_RUN_RATE", before, after, "CAPA_RUN_RATE", {"RQ_UPEH": upeh})

    with pytest.raises(ValueError) as raised:
        validate_required_edit(
            "RQ_RUN_RATE", "효율", before, after, "CAPA_RUN_RATE", {"RQ_UPEH": upeh}
        )

    assert str(raised.value) == describe_cleared_keys_in_use("효율", "RQ_RUN_RATE", cleared)


# ---------------------- 「경로가 쓰는 칸」 은 제외 뒤에도 남는 경로가 쓰는 칸이다(2026-11-01 사용자
# 결정) 대당 Capa 는 Main UPEH 0 이하 · 효율 0 이하 · 측정률 음수인 경로를 먼저 빼고, 남은
# 경로에서만 빈 값 · 행 없음 · 0 이하로 멈춘다(0655 결정 7). 편집 검사가 빠질 경로의 칸까지 막으면
# 계산이 받는 편집을 편집기만 막는다. 거꾸로 계산이 멈출 편집은 지금처럼 막는다 — 같은 표로 계산을
# 돌려 맞대 본다.


def _two_process_upeh(upeh_b: float = 100.0) -> pd.DataFrame:
    upeh = _upeh([_row(202608), _row(202608, "Process-B")])
    upeh.loc[1, "UPEH"] = upeh_b
    return upeh


def _halts(upeh: pd.DataFrame, tables: Mapping[str, pd.DataFrame]) -> bool:
    """A·B 두 공정으로 대당 Capa 를 돌리면 멈추는가. 없는 표는 두 공정 모두 정상값이다."""
    from capa_simulation.services.unit_capacity import calculate_unit_capacity

    healthy = {
        "RQ_RUN_RATE": _run_rate({(202608, "Process-A"): 0.9, (202608, "Process-B"): 0.9}),
        "RQ_VITAL": _vital({(202608, "Process-A"): 1.0, (202608, "Process-B"): 1.0}),
        "RQ_RUN_DAY": pd.DataFrame(
            {"생산계획년월": [202608] * 2, "공정": ["Process-A", "Process-B"], "RUN_DAY": 30.0}
        ),
        **_tables(
            [_row(202608), _row(202608, "Process-B")], [_row(202608), _row(202608, "Process-B")]
        ),
    }
    merged = {**healthy, **tables}
    try:
        calculate_unit_capacity(
            upeh,
            merged["RQ_RUN_RATE"],
            merged["RQ_VITAL"],
            pd.DataFrame({"공정": ["Process-A", "Process-B"], "모듈수": [1.0, 1.0]}),
            merged["RQ_RUN_DAY"],
            merged["RQ_LOT_RATIO"],
            merged["RQ_WF_RATIO"],
        )
    except ValueError:
        return True
    return False


def test_clearing_a_run_rate_cell_only_a_zero_upeh_route_uses_is_allowed() -> None:
    before = _run_rate({(202608, "Process-A"): 0.9, (202608, "Process-B"): 0.9})
    after = _run_rate({(202608, "Process-A"): 0.9})
    upeh = _two_process_upeh(upeh_b=0.0)
    tables = {"RQ_UPEH": upeh, "RQ_RUN_RATE": before}

    assert cleared_keys_in_use("RQ_RUN_RATE", before, after, "CAPA_RUN_RATE", tables).empty
    validate_required_edit("RQ_RUN_RATE", "효율", before, after, "CAPA_RUN_RATE", tables)
    assert not _halts(upeh, {"RQ_RUN_RATE": after})


def test_clearing_a_zero_run_rate_revives_its_route_and_is_still_blocked() -> None:
    """효율 0 으로 빠지던 경로는 그 칸을 비우면 남는다 — 고친 뒤 값으로 가려야 막는다."""
    before = _run_rate({(202608, "Process-A"): 0.9, (202608, "Process-B"): 0.0})
    after = _run_rate({(202608, "Process-A"): 0.9})
    upeh = _two_process_upeh()
    tables = {"RQ_UPEH": upeh, "RQ_RUN_RATE": before}

    cleared = cleared_keys_in_use("RQ_RUN_RATE", before, after, "CAPA_RUN_RATE", tables)

    assert cleared["공정"].tolist() == ["Process-B"]
    with pytest.raises(ValueError, match="「효율」 표에서 값을 지운 칸 1개"):
        validate_required_edit("RQ_RUN_RATE", "효율", before, after, "CAPA_RUN_RATE", tables)
    assert _halts(upeh, {"RQ_RUN_RATE": after})


@pytest.mark.parametrize(
    "dropping",
    [
        pytest.param({"RQ_RUN_RATE": {"Process-B": 0.0}}, id="효율 0"),
        pytest.param({"RQ_WF_RATIO": {"Process-B": -0.5}}, id="WF측정률 음수"),
        pytest.param({"RQ_LOT_RATIO": {"Process-B": -0.5}}, id="Lot 측정률 음수"),
        pytest.param({"RQ_WF_RATIO": {"Process-B": 0.0}}, id="WF측정률 0"),
        pytest.param({"RQ_LOT_RATIO": {"Process-B": 0.0}}, id="Lot 측정률 0"),
        pytest.param({"RQ_UPEH": {"Process-B": 0.0}}, id="Main UPEH 0"),
    ],
)
def test_a_zero_or_cleared_vital_on_a_route_that_is_dropped_anyway_is_allowed(
    dropping: dict[str, dict[str, float]],
) -> None:
    upeh = _two_process_upeh(upeh_b=dropping.get("RQ_UPEH", {}).get("Process-B", 100.0))
    tables: dict[str, pd.DataFrame] = {"RQ_UPEH": upeh}
    if "RQ_RUN_RATE" in dropping:
        tables["RQ_RUN_RATE"] = _run_rate({(202608, "Process-A"): 0.9, (202608, "Process-B"): 0.0})
    for table_name, column in (("RQ_LOT_RATIO", "Lot 측정률"), ("RQ_WF_RATIO", "WF측정률")):
        if table_name in dropping:
            ratio = _ratio([_row(202608), _row(202608, "Process-B")], column)
            ratio.loc[1, column] = dropping[table_name]["Process-B"]
            tables[table_name] = ratio
    before = _vital({(202608, "Process-A"): 1.0, (202608, "Process-B"): 1.0})
    zeroed = _vital({(202608, "Process-A"): 1.0, (202608, "Process-B"): 0.0})
    cleared = _vital({(202608, "Process-A"): 1.0})

    assert nonpositive_keys_in_use("RQ_VITAL", before, zeroed, "편중률", tables).empty
    assert cleared_keys_in_use("RQ_VITAL", before, cleared, "편중률", tables).empty
    for after in (zeroed, cleared):
        validate_required_edit("RQ_VITAL", "여유율", before, after, "편중률", tables)
        assert not _halts(upeh, {**tables, "RQ_VITAL": after})
    # 같은 편집이 남는 경로의 칸이면 지금처럼 막는다.
    live = {"RQ_UPEH": _two_process_upeh()}
    assert not nonpositive_keys_in_use("RQ_VITAL", before, zeroed, "편중률", live).empty
    assert _halts(live["RQ_UPEH"], {"RQ_VITAL": zeroed})


def test_a_new_route_whose_ratio_is_zero_needs_no_run_rate_row() -> None:
    """측정률 0 인 새 경로는 소요가 늘 0 이라 계산이 그 경로의 효율·여유율·일수를 보지 않는다 —
    UPEH 0 경로와 같이 세 표의 행이 없어도 선다(편집 검사는 계산보다 엄하지 않다 — 규칙 7장).
    0 이 아니면 지금처럼 세 표를 기다리고, 계산도 멈춘다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    tables = {
        **_required_tables(run_rate={202608: 0.9}, vital={202608: 1.0}, run_day={202608: 30.0}),
        **_tables([_row(202608), _row(202609)], [_row(202608), _row(202609)]),
    }
    tables["RQ_WF_RATIO"].loc[1, "WF측정률"] = 0.0

    assert missing_required_rows(before, after, tables) == {}
    assert not _calculation_halts(after, tables)
    tables["RQ_WF_RATIO"].loc[1, "WF측정률"] = 0.5
    assert set(missing_required_rows(before, after, tables)) == {
        "RQ_RUN_RATE",
        "RQ_VITAL",
        "RQ_RUN_DAY",
    }
    assert _calculation_halts(after, tables)


def test_a_new_route_with_zero_upeh_needs_no_run_rate_row() -> None:
    """UPEH 의 빈 달에 0 을 넣어 만든 경로는 빠질 경로다 — 효율·여유율·일수 행이 없어도 선다."""
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    after.loc[1, "UPEH"] = 0.0
    tables = _required_tables(run_rate={202608: 0.9}, vital={202608: 1.0}, run_day={202608: 30.0})

    assert missing_required_rows(before, after, tables) == {}
    assert not _calculation_halts(after, tables)
    # 0 보다 큰 값이면 새 경로는 남는다 — 지금처럼 세 표를 기다린다.
    after.loc[1, "UPEH"] = 50.0
    assert set(missing_required_rows(before, after, tables)) == {
        "RQ_RUN_RATE",
        "RQ_VITAL",
        "RQ_RUN_DAY",
    }
    assert _calculation_halts(after, tables)


# ---------------------- 빠지던 경로를 살리는 편집은 새 경로와 같다(2026-11-01 사용자 결정의
# 짝) 빠지는 동안은 그 경로에만 붙은 빈 칸 · 행 없음이 계산을 멈추지 않는다. 그 경로를
# 살리면(UPEH · 효율 0 이하 → 0 보다 큼) 계산이 멈추므로, 적용 검사가 느슨하면 적용은 성공으로
# 알리고 계산 전체가 멈춘다 — 「검사는 계산이 멈추는 조건과 같게 둔다」(AGENTS 7장). 결정 7
# 이전에는 그 앞 상태가 이미 멈춰 있어 이 편집이 만든 멈춤이 아니었다.


def _zero_upeh_route(month: int) -> pd.DataFrame:
    upeh = _upeh([_row(202608), _row(month)])
    upeh.loc[1, "UPEH"] = 0.0
    return upeh


def test_reviving_a_zero_upeh_route_needs_its_rows_like_a_new_route() -> None:
    before = _zero_upeh_route(202609)
    after = before.copy()
    after.loc[1, "UPEH"] = 50.0
    tables = _required_tables(run_rate={202608: 0.9}, vital={202608: 1.0}, run_day={202608: 30.0})
    ratio_tables = _tables([_row(202608), _row(202609)], [_row(202608), _row(202609)])
    assert not _calculation_halts(before, tables)
    assert _calculation_halts(after, tables)

    assert set(missing_required_rows(before, after, tables)) == {
        "RQ_RUN_RATE",
        "RQ_VITAL",
        "RQ_RUN_DAY",
    }
    with pytest.raises(ValueError, match="0 이하에서 다시 살린 경로가 쓰는 기준정보 행이 없습니다"):
        validate_upeh_edit(before, after, {**tables, **ratio_tables})


def test_reviving_a_zero_run_rate_route_needs_its_vital_and_run_day_rows() -> None:
    upeh = _upeh([_row(202608), _row(202609)])
    tables = _required_tables(
        run_rate={202608: 0.9, 202609: 0.0}, vital={202608: 1.0}, run_day={202608: 30.0}
    )
    before = tables["RQ_RUN_RATE"]
    after = _run_rate({(202608, "Process-A"): 0.9, (202609, "Process-A"): 0.9})
    assert not _calculation_halts(upeh, tables)
    assert _calculation_halts(upeh, {**tables, "RQ_RUN_RATE": after})

    with pytest.raises(ValueError) as raised:
        validate_required_edit(
            "RQ_RUN_RATE", "효율", before, after, "CAPA_RUN_RATE", {**tables, "RQ_UPEH": upeh}
        )

    message = str(raised.value)
    assert message.startswith(
        "「효율」 표에서 0 이하이던 칸을 0보다 크게 바꿔 다시 계산에 드는 경로가 쓰는 "
        "기준정보 행이 없습니다. 「여유율」 표에 1건 — "
    )
    assert "「일수」 표에 1건" in message
    assert message.endswith("「변경사항 적용」을 누른 뒤 효율을 다시 적용하세요.")


def test_reviving_a_run_rate_route_whose_rows_are_there_or_that_stays_dropped_passes() -> None:
    upeh = _upeh([_row(202608), _row(202609)])
    tables = _required_tables(
        run_rate={202608: 0.9, 202609: 0.0},
        vital={202608: 1.0, 202609: 1.0},
        run_day={202608: 30.0, 202609: 30.0},
    )
    before = tables["RQ_RUN_RATE"]
    after = _run_rate({(202608, "Process-A"): 0.9, (202609, "Process-A"): 0.9})

    validate_required_edit(
        "RQ_RUN_RATE", "효율", before, after, "CAPA_RUN_RATE", {**tables, "RQ_UPEH": upeh}
    )
    # 행이 없어도 Main UPEH 0 으로 여전히 빠지는 경로면 살아나지 않는다.
    sparse = _required_tables(
        run_rate={202608: 0.9, 202609: 0.0}, vital={202608: 1.0}, run_day={202608: 30.0}
    )
    still_dropped = _zero_upeh_route(202609)
    validate_required_edit(
        "RQ_RUN_RATE",
        "효율",
        before,
        after,
        "CAPA_RUN_RATE",
        {**sparse, "RQ_UPEH": still_dropped},
    )
    assert not _calculation_halts(still_dropped, {**sparse, "RQ_RUN_RATE": after})


# ---------------------- 측정률 편집이 0 이하에서 살린 경로는 같은 판정으로 보되 막지 않고 알린다
# (2026-12-08 사용자 결정). 측정률 0 이하 경로는 그 경로의 효율·여유율·일수를 보지 않으므로, 그
# 칸을 양수 · 빈칸(1.0)으로 고치면 그 경로의 빈 칸 · 행 없음이 계산을 멈춘다. 적용은 그대로 하고
# 무엇이 멈추는지와 고칠 칸을 알린다.

_RATIO_COLUMNS = {"RQ_LOT_RATIO": "Lot 측정률", "RQ_WF_RATIO": "WF측정률"}


def _ratio_tables(**dropped: float | None) -> dict[str, pd.DataFrame]:
    """202608 · 202609 두 달 Process-A 경로의 측정률 두 표. `dropped` 는 표 이름마다 202609 칸
    값이고 `None` 이면 그 달 행이 없다(빈칸 — 1.0)."""
    tables = _tables([_row(202608), _row(202609)], [_row(202608), _row(202609)])
    for table_name, value in dropped.items():
        column = _RATIO_COLUMNS[table_name]
        if value is None:
            tables[table_name] = tables[table_name].iloc[:1].reset_index(drop=True)
        else:
            tables[table_name].loc[1, column] = value
    return tables


def _sparse_route_tables() -> dict[str, pd.DataFrame]:
    """202609 의 효율·여유율·일수 행이 없는 Process-A 경로와 UPEH."""
    return {
        "RQ_UPEH": _upeh([_row(202608), _row(202609)]),
        **_required_tables(run_rate={202608: 0.9}, vital={202608: 1.0}, run_day={202608: 30.0}),
    }


@pytest.mark.parametrize("table_name", ["RQ_LOT_RATIO", "RQ_WF_RATIO"])
@pytest.mark.parametrize(
    ("was", "now"),
    [
        pytest.param(0.0, 0.5, id="0 → 양수"),
        pytest.param(0.0, None, id="0 → 빈칸"),
        pytest.param(-0.5, 0.5, id="음수 → 양수"),
    ],
)
def test_reviving_a_zero_ratio_route_is_noticed_with_the_rows_to_fill(
    table_name: str, was: float, now: float | None
) -> None:
    base = _sparse_route_tables()
    before = _ratio_tables(**{table_name: was})
    after = _ratio_tables(**{table_name: now})
    assert not _calculation_halts(base["RQ_UPEH"], {**base, **before})
    assert _calculation_halts(base["RQ_UPEH"], {**base, **after})

    missing = revived_route_rows(
        table_name, before[table_name], after[table_name], {**base, **before}
    )
    found = revived_ratio_notice(
        table_name, before[table_name], after[table_name], {**base, **before}
    )

    assert set(missing) == {"RQ_RUN_RATE", "RQ_VITAL", "RQ_RUN_DAY"}
    assert found is not None
    short, full = found
    label = {"RQ_LOT_RATIO": "Lot측정률", "RQ_WF_RATIO": "WF측정률"}[table_name]
    assert short == f"{label} 적용 뒤 계산 멈춤 — 고칠 칸 효율 1건 · 여유율 1건 · 일수 1건"
    assert full.startswith(
        f"「{label}」 적용은 했지만 대당 Capa 계산이 멈춥니다 — 0 이하이던 칸을 고쳐 다시 계산에 "
        "드는 경로가 쓰는 기준정보 행이 없습니다. 「효율」 표에 1건 — 202609 · 공정=Process-A / "
        "양산구분=양산."
    )
    assert "「RQ_RUN_RATE 연결값이 없는 대당 Capa 기준이 있습니다」" in full
    assert full.endswith(f"그 경로의 소요를 0 으로 두려면 「{label}」 칸을 다시 0 으로 두세요.")


@pytest.mark.parametrize("table_name", ["RQ_LOT_RATIO", "RQ_WF_RATIO"])
def test_the_short_ratio_notice_keeps_every_count_when_many_routes_revive(table_name: str) -> None:
    """붙여넣기로 경로 1,234개를 한 번에 살려도 짧은 글이 알림창 글 상한에 잘리지 않는다 — 뒤에 선
    표의 건수가 남는다."""
    rows = [_row(202609, f"Process-{number:04d}") for number in range(1_234)]
    base = {"RQ_UPEH": _upeh(rows), **_required_tables(run_rate={}, vital={}, run_day={})}
    before, after = _tables(rows, rows), _tables(rows, rows)
    before[table_name][_RATIO_COLUMNS[table_name]] = 0.0

    found = revived_ratio_notice(
        table_name, before[table_name], after[table_name], {**base, **before}
    )

    assert found is not None
    short, full = found
    assert short.endswith("고칠 칸 효율 1,234건 · 여유율 1,234건 · 일수 1,234건")
    assert len(short) <= SHORT_LIMIT and short_text(short) == short
    assert "「효율」 표에 1,234건 — " in full and " 외 1,231건" in full


def test_a_ratio_edit_that_revives_nothing_new_is_not_noticed() -> None:
    base = _sparse_route_tables()
    zero = _ratio_tables(RQ_LOT_RATIO=0.0)
    revived = _ratio_tables(RQ_LOT_RATIO=0.5)

    # 다른 측정률이 0 이라 여전히 소요 0 경로 — 계산도 멈추지 않는다.
    still_zero = {**base, "RQ_WF_RATIO": _ratio_tables(RQ_WF_RATIO=0.0)["RQ_WF_RATIO"]}
    assert (
        revived_ratio_notice(
            "RQ_LOT_RATIO", zero["RQ_LOT_RATIO"], revived["RQ_LOT_RATIO"], still_zero
        )
        is None
    )
    assert not _calculation_halts(
        base["RQ_UPEH"], {**still_zero, "RQ_LOT_RATIO": revived["RQ_LOT_RATIO"]}
    )
    # 효율 0 으로 여전히 빠지는 경로.
    dropped = {
        **base,
        **_required_tables(
            run_rate={202608: 0.9, 202609: 0.0}, vital={202608: 1.0}, run_day={202608: 30.0}
        ),
    }
    assert (
        revived_ratio_notice("RQ_LOT_RATIO", zero["RQ_LOT_RATIO"], revived["RQ_LOT_RATIO"], dropped)
        is None
    )
    # 살린 경로의 세 표 행이 다 있다.
    whole = {
        **base,
        **_required_tables(
            run_rate={202608: 0.9, 202609: 0.9},
            vital={202608: 1.0, 202609: 1.0},
            run_day={202608: 30.0, 202609: 30.0},
        ),
    }
    assert (
        revived_ratio_notice("RQ_LOT_RATIO", zero["RQ_LOT_RATIO"], revived["RQ_LOT_RATIO"], whole)
        is None
    )
    # 처음부터 살아 있던 경로의 측정률을 고친 것 — 이번 편집이 만든 멈춤이 아니다.
    live = _ratio_tables(RQ_LOT_RATIO=0.8)
    assert (
        revived_ratio_notice("RQ_LOT_RATIO", live["RQ_LOT_RATIO"], revived["RQ_LOT_RATIO"], base)
        is None
    )
    # 양수를 0 으로 내리는 것은 경로를 빼는 쪽이다.
    assert (
        revived_ratio_notice("RQ_LOT_RATIO", revived["RQ_LOT_RATIO"], zero["RQ_LOT_RATIO"], base)
        is None
    )


def test_a_revived_ratio_route_quotes_the_halt_each_table_would_raise() -> None:
    """여유율은 행이 있고 0 이하, 일수는 값이 빈 행 — 계산이 낼 멈춤 글을 표마다 고른다."""
    base = _sparse_route_tables()
    base.update(
        _required_tables(
            run_rate={202608: 0.9, 202609: 0.9},
            vital={202608: 1.0, 202609: 0.0},
            run_day={202608: 30.0},
        )
    )
    base["RQ_RUN_DAY"] = _with_blank_row(base["RQ_RUN_DAY"], "RUN_DAY", 202609)
    before = _ratio_tables(RQ_WF_RATIO=0.0)
    after = _ratio_tables(RQ_WF_RATIO=0.7)

    found = revived_ratio_notice(
        "RQ_WF_RATIO", before["RQ_WF_RATIO"], after["RQ_WF_RATIO"], {**base, **before}
    )

    assert found is not None
    short, full = found
    assert short.endswith("고칠 칸 여유율 1건 · 일수 1건")
    assert "「여유율」 표에 1건 — 202609 · 공정=Process-A / 양산구분=양산 (지금 값 0)" in full
    assert "「RQ_VITAL의 편중률 값은 0보다 커야 합니다」" in full
    assert "「RQ_RUN_DAY의 RUN_DAY 값이 빈 대당 Capa 기준이 있습니다」" in full
    assert _calculation_halts(base["RQ_UPEH"], {**base, **after})


def test_a_ratio_notice_is_only_for_the_ratio_tables() -> None:
    base = _sparse_route_tables()
    assert revived_route_rows("RQ_VITAL", base["RQ_VITAL"], base["RQ_VITAL"], base) == {}


# ---------------------- 거절 글이 인용하는 멈춤 글은 계산이 실제로 내는 글이다(E2E 2026-11-02).
# 행은 있고 값만 빈 칸(BigDataQuery 원천의 빈 효율)은 계산이 「… 값이 빈 …」 으로 멈춘다 —
# 「연결값이 없는」 은 행이 정말 없을 때다. 거절 판정은 그대로이고 괄호 안 인용만 가른다.


def _calculation_error(upeh: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> str:
    """그 표들로 대당 Capa 를 돌려 멈춘 글(멈추지 않으면 빈 글)."""
    from capa_simulation.services.unit_capacity import calculate_unit_capacity

    ratio = pd.DataFrame(columns=PERFORMANCE_KEYS)
    try:
        calculate_unit_capacity(
            upeh,
            tables["RQ_RUN_RATE"],
            tables["RQ_VITAL"],
            pd.DataFrame({"공정": ["Process-A"], "모듈수": [1.0]}),
            tables["RQ_RUN_DAY"],
            ratio.assign(**{"Lot 측정률": pd.Series(dtype="float64")}),
            ratio.assign(**{"WF측정률": pd.Series(dtype="float64")}),
        )
    except ValueError as error:
        return str(error)
    return ""


def _with_blank_row(table: pd.DataFrame, value_column: str, month: int) -> pd.DataFrame:
    """그 달의 Process-A 행을 값 칸만 빈 채로 더한다."""
    row = {column: table[column].iloc[0] for column in table.columns}
    row.update({"생산계획년월": month, value_column: None})
    return pd.concat([table, pd.DataFrame([row])], ignore_index=True)


@pytest.mark.parametrize("revive", [False, True], ids=["새 경로", "살린 경로"])
def test_a_route_whose_run_rate_row_is_blank_quotes_the_blank_value_halt(revive: bool) -> None:
    tables = _required_tables(
        run_rate={202608: 0.9},
        vital={202608: 1.0, 202609: 1.0},
        run_day={202608: 30.0, 202609: 30.0},
    )
    tables["RQ_RUN_RATE"] = _with_blank_row(tables["RQ_RUN_RATE"], "CAPA_RUN_RATE", 202609)
    before = _zero_upeh_route(202609) if revive else _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    halt = "RQ_RUN_RATE의 CAPA_RUN_RATE 값이 빈 대당 Capa 기준이 있습니다"
    assert _calculation_error(after, tables).startswith(halt)

    message = describe_missing_path_rows({}, missing_required_rows(before, after, tables))

    assert "「효율」 표에 1건 — 202609 · 공정=Process-A / 양산구분=양산" in message
    assert f"「{halt}」" in message
    assert "연결값이 없는" not in message


def test_a_revived_run_rate_route_whose_vital_row_is_blank_quotes_the_blank_value_halt() -> None:
    upeh = _upeh([_row(202608), _row(202609)])
    tables = _required_tables(
        run_rate={202608: 0.9, 202609: 0.0}, vital={202608: 1.0}, run_day={202608: 30.0}
    )
    tables["RQ_VITAL"] = _with_blank_row(tables["RQ_VITAL"], "편중률", 202609)
    before = tables["RQ_RUN_RATE"]
    after = _run_rate({(202608, "Process-A"): 0.9, (202609, "Process-A"): 0.9})
    halt = "RQ_VITAL의 편중률 값이 빈 대당 Capa 기준이 있습니다"
    assert _calculation_error(upeh, {**tables, "RQ_RUN_RATE": after}).startswith(halt)

    with pytest.raises(ValueError) as raised:
        validate_required_edit(
            "RQ_RUN_RATE", "효율", before, after, "CAPA_RUN_RATE", {**tables, "RQ_UPEH": upeh}
        )

    message = str(raised.value)
    # 여유율은 행이 있고 값만 비었고, 일수는 행이 없다 — 표마다 제 멈춤 글이다.
    assert f"「{halt}」" in message
    assert "「RQ_RUN_DAY 연결값이 없는 대당 Capa 기준이 있습니다」" in message
    assert "RQ_VITAL 연결값이 없는" not in message


def test_a_route_whose_run_rate_is_not_a_number_quotes_the_not_numeric_halt() -> None:
    tables = _required_tables(
        run_rate={202608: 0.9},
        vital={202608: 1.0, 202609: 1.0},
        run_day={202608: 30.0, 202609: 30.0},
    )
    run_rate = _with_blank_row(tables["RQ_RUN_RATE"], "CAPA_RUN_RATE", 202609).astype(
        {"CAPA_RUN_RATE": "object"}
    )
    run_rate.loc[1, "CAPA_RUN_RATE"] = "높음"
    tables["RQ_RUN_RATE"] = run_rate
    before = _upeh([_row(202608)])
    after = _upeh([_row(202608), _row(202609)])
    halt = "RQ_RUN_RATE의 CAPA_RUN_RATE 컬럼에 숫자가 아닌 값이 있습니다"
    assert _calculation_error(after, tables).startswith(halt)

    message = describe_missing_path_rows({}, missing_required_rows(before, after, tables))

    assert f"「{halt}」" in message
    assert "연결값이 없는" not in message
