# Purpose: 선행 B/O 정규화와 Capa 부하 변동률 산출의 계약을 고정한다.

from pathlib import Path

import pandas as pd
import pytest

from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.services.advance_load import (
    ADVANCE_CAPACITY_FACTOR_COLUMN,
    ADVANCE_PROCESS_GROUP,
    advance_target_processes,
    apply_advance_to_density,
    apply_advance_to_required,
    apply_advance_to_securement,
    apply_advance_to_wafer,
    build_advance_load_ratio,
    empty_advance_load,
    merge_advance_load_edits,
    prepare_advance_load,
    unapplicable_advance_months,
)
from capa_simulation.services.dashboard import (
    build_bottleneck_capacity,
    build_monthly_bottleneck_details_from_ranking,
    build_monthly_bottleneck_ranking,
    build_monthly_bottleneck_top5_from_ranking,
    build_monthly_bottlenecks_from_ranking,
    build_production_lob_summary,
    lob_bottleneck_rates,
)
from capa_simulation.services.process_group import PROCESS_GROUPS

MONTHS = [202601, 202602, 202603]


def _monthly_density() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": MONTHS,
            "년월": ["26.01", "26.02", "26.03"],
            "부하량": [10.0, 20.0, 40.0],
        }
    )


def _advance() -> pd.DataFrame:
    # 1월에 2 앞당겨 넣고, 그만큼 3월 물량이 줄어든다.
    return pd.DataFrame({"생산계획년월": [202601, 202603], "선행 물량": [2.0, -2.0]})


def test_zero_and_blank_months_are_dropped_because_they_mean_nothing_was_entered() -> None:
    prepared = prepare_advance_load(
        pd.DataFrame(
            {
                "생산계획년월": [202601, 202602, 202603],
                "선행 물량": [2.0, 0.0, None],
            }
        )
    )

    assert prepared["생산계획년월"].tolist() == [202601]
    assert prepared["선행 물량"].tolist() == [2.0]


def test_a_repeated_month_is_rejected_before_it_reaches_the_primary_key() -> None:
    with pytest.raises(ValueError, match="같은 달이 두 번"):
        prepare_advance_load(
            pd.DataFrame({"생산계획년월": [202601, 202601], "선행 물량": [1.0, 2.0]})
        )


def test_a_month_outside_yyyymm_is_rejected() -> None:
    with pytest.raises(ValueError, match="YYYYMM"):
        prepare_advance_load(pd.DataFrame({"생산계획년월": [202613], "선행 물량": [1.0]}))


def test_capacity_is_unchanged_because_plan_and_rate_move_inversely() -> None:
    """선행 투입은 물량을 앞으로 옮긴 것이지 설비를 늘린 것이 아니다.

    FRONT 공정의 `계획 × 확보율` 이 정확히 그대로여야 한다. 이 성질이 깨지면 선행을 켤 때마다 Capa
    막대가 움직여 무엇이 늘었는지 읽을 수 없다.
    """
    density = _monthly_density()
    ratio = build_advance_load_ratio(density, _advance())
    securement = pd.DataFrame(
        {
            "생산계획년월": MONTHS,
            "공정": ["Process-A"] * 3,
            "확보율": [1.2, 1.0, 0.8],
        }
    )

    adjusted_density = apply_advance_to_density(density, ratio)
    adjusted_securement = apply_advance_to_securement(securement, ratio, processes=("Process-A",))

    before = density["부하량"].to_numpy() * securement["확보율"].to_numpy()
    after = adjusted_density["부하량"].to_numpy() * adjusted_securement["확보율"].to_numpy()
    assert after == pytest.approx(before)
    # 계획은 입력한 만큼 정확히 움직인다. 화면 GAP 이 입력값과 같아야 확인이 된다.
    assert adjusted_density["부하량"].tolist() == [12.0, 20.0, 38.0]


def test_wafer_plan_moves_with_the_same_ratio_as_density() -> None:
    density = _monthly_density()
    ratio = build_advance_load_ratio(density, _advance())
    wafer = pd.DataFrame({"생산계획년월": MONTHS, "Wafer 부하량": [1_000.0, 2_000.0, 4_000.0]})

    adjusted = apply_advance_to_wafer(wafer, ratio)

    assert adjusted["Wafer 부하량"].to_numpy() == pytest.approx([1_200.0, 2_000.0, 3_800.0])


def test_the_advance_group_is_front_and_a_known_line_group() -> None:
    assert ADVANCE_PROCESS_GROUP == "FRONT"
    assert ADVANCE_PROCESS_GROUP in PROCESS_GROUPS


def test_the_target_processes_are_the_front_keys_of_the_shared_line_group() -> None:
    """열쇠는 그룹 단추와 같은 정규화(앞뒤 공백 · U+00A0, 대소문자는 가림)다. 다른 그룹 · 목록 밖
    그룹 줄은 들지 않고, 대응이 없으면 빈 묶음이라 어느 공정에도 걸지 않는다."""
    assignments = (
        ("DEMO-F2", "FRONT"),
        ("\u00a0DEMO-F1 ", "front"),
        ("DEMO-P1", "PKG"),
        ("DEMO-X1", "DEMO-그룹"),
    )

    assert advance_target_processes(assignments) == ("DEMO-F1", "DEMO-F2")
    assert advance_target_processes(()) == ()


def test_only_front_processes_take_the_factor_so_the_bottleneck_can_change() -> None:
    """변동률은 라인 그룹 FRONT 공정에만 곱한다 — 그 밖 공정(다른 그룹 · 그룹 없음)은 그대로라
    한 달의 B/N 이 선행 입력으로 바뀔 수 있다(합성: PKG 공정 0.9 가 B/N 이던 달에 FRONT 공정
    1.0 이 10/12 를 곱해 0.83 으로 내려와 B/N 이 된다)."""
    density = _monthly_density()
    ratio = build_advance_load_ratio(density, _advance())
    securement = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601, 202601, 202601],
            "공정": ["DEMO-F1", "DEMO-P1", " DEMO-F2", "DEMO-N1"],
            "확보율": [1.0, 0.9, 1.5, 1.2],
            "기준 확보율": [1.1, 1.0, 1.5, 1.2],
        }
    )

    adjusted = apply_advance_to_securement(securement, ratio, processes=("DEMO-F1", "DEMO-F2"))

    # 공정 칸은 원본 글자 그대로 맞댄다(앞 공백 공정도 열쇠로 FRONT).
    assert adjusted["확보율"].to_numpy() == pytest.approx([10 / 12, 0.9, 1.5 * 10 / 12, 1.2])
    assert adjusted["공정"].tolist() == securement["공정"].tolist()
    # 확보율 보정의 조정 전 값도 같은 행에 같은 수를 곱한다(증감 영역이 거짓으로 부풀지 않게).
    assert adjusted["기준 확보율"].to_numpy() == pytest.approx(
        [1.1 * 10 / 12, 1.0, 1.5 * 10 / 12, 1.2]
    )
    processes = ["DEMO-F1", "DEMO-P1", "DEMO-F2", "DEMO-N1"]

    def bottleneck(frame: pd.DataFrame) -> str:
        ranking = build_monthly_bottleneck_ranking(frame, processes)
        return str(build_monthly_bottlenecks_from_ranking(ranking)["공정"].iloc[0])

    assert bottleneck(securement) == "DEMO-P1"
    assert bottleneck(adjusted) == "DEMO-F1"
    # FRONT 공정이 없으면(라인 그룹을 나누지 않음) 선행을 켜도 확보율이 그대로다.
    untouched = apply_advance_to_securement(securement, ratio, processes=())
    assert untouched["확보율"].tolist() == securement["확보율"].tolist()


def _capacities(
    density: pd.DataFrame, wafer: pd.DataFrame, securement: pd.DataFrame
) -> dict[str, list[tuple[int, str, float]]]:
    """HOME 이 Capa 를 내는 네 자리 — LOB Wafer Capa · B/N Capa(기준 포함) · Top 5 · 상세 B/N."""
    ranking = build_monthly_bottleneck_ranking(securement, ["DEMO-F1", "DEMO-P1"])
    top = build_monthly_bottlenecks_from_ranking(ranking)
    lob = build_production_lob_summary(density, wafer, top).merge(
        top[["생산계획년월", "공정"]], on="생산계획년월"
    )
    capacity = build_bottleneck_capacity(density, top)
    top5 = build_monthly_bottleneck_top5_from_ranking(ranking, density, monthly_wafer=wafer)
    details = build_monthly_bottleneck_details_from_ranking(ranking, wafer, rank_limit=5)

    def rows(frame: pd.DataFrame, column: str) -> list[tuple[int, str, float]]:
        return sorted(
            (int(month), str(process), float(value))
            for month, process, value in zip(
                frame["생산계획년월"], frame["공정"], frame[column], strict=True
            )
        )

    return {
        "LOB Wafer Capa": rows(lob, "Wafer Capa"),
        "B/N Capa": rows(capacity, "B/N Capa"),
        "기준 B/N Capa": rows(capacity, "기준 B/N Capa"),
        "Top 5 B/N Capa": rows(top5, "B/N Capa"),
        "Top 5 Wafer Capa": rows(top5, "Wafer Capa"),
        "기준 Top 5 Wafer Capa": rows(top5, "기준 Wafer Capa"),
        "상세 B/N Wafer Capa": rows(details, "Wafer Capa"),
    }


@pytest.mark.parametrize(
    "front",
    [(), ("DEMO-F1",), ("DEMO-F1", "DEMO-P1")],
    ids=["라인 그룹 없음", "FRONT 하나", "모두 FRONT"],
)
def test_the_advance_changes_no_capacity_of_any_process(front: tuple[str, ...]) -> None:
    """선행은 B/N 과 확보율을 바꿀 수 있고 Capa 는 바꾸지 않는다 — 어느 공정이 B/N 이어도 Capa 는
    `기존 계획 × 선행 전 확보율` 이다. FRONT 밖 공정은 확보율이 그대로라 곱하지 않은 변동률을
    `Capa 변동률` 칸에 싣는다(라인 그룹을 하나도 저장하지 않은 극단이 첫 칸 — 그대로 곱하면 B/N
    Capa 가 선행 비율만큼 부푼다)."""
    density = _monthly_density()
    wafer = pd.DataFrame({"생산계획년월": MONTHS, "Wafer 부하량": [1_000.0, 2_000.0, 4_000.0]})
    securement = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601, 202602, 202602, 202603, 202603],
            "공정": ["DEMO-F1", "DEMO-P1"] * 3,
            "가용대수": [10.0, 9.0, 10.0, 9.5, 10.0, 9.0],
            "소요대수": [10.0, 10.0, 10.0, 10.0, 10.0, 10.0],
            "확보율": [1.0, 0.9, 1.0, 0.95, 1.0, 0.9],
            "기준 확보율": [1.05, 0.9, 1.0, 1.0, 1.0, 0.92],
        }
    )
    ratio = build_advance_load_ratio(density, _advance())
    advanced = apply_advance_to_securement(securement, ratio, processes=front)
    month_ratio = dict(zip(ratio["생산계획년월"], ratio["변동률"], strict=True))

    # FRONT 행은 확보율에 곱했으니 1, 그 밖 행은 그 달 변동률이다.
    assert advanced[ADVANCE_CAPACITY_FACTOR_COLUMN].tolist() == pytest.approx(
        [
            1.0 if process in front else month_ratio[month]
            for month, process in zip(securement["생산계획년월"], securement["공정"], strict=True)
        ]
    )
    after = _capacities(
        apply_advance_to_density(density, ratio), apply_advance_to_wafer(wafer, ratio), advanced
    )
    plan = dict(zip(MONTHS, density["부하량"], strict=True))
    wafer_plan = dict(zip(MONTHS, wafer["Wafer 부하량"], strict=True))
    keys = list(zip(securement["생산계획년월"], securement["공정"], strict=True))
    rate = dict(zip(keys, securement["확보율"], strict=True))
    base_rate = dict(zip(keys, securement["기준 확보율"], strict=True))
    # 기존 계획 × 선행 전 확보율(보정 전 Capa 는 선행 전 기준 확보율).
    expected = {
        "LOB Wafer Capa": lambda key: wafer_plan[key[0]] * rate[key],
        "B/N Capa": lambda key: plan[key[0]] * rate[key],
        "기준 B/N Capa": lambda key: plan[key[0]] * base_rate[key],
        "Top 5 B/N Capa": lambda key: plan[key[0]] * rate[key],
        "Top 5 Wafer Capa": lambda key: wafer_plan[key[0]] * rate[key],
        "기준 Top 5 Wafer Capa": lambda key: wafer_plan[key[0]] * base_rate[key],
        "상세 B/N Wafer Capa": lambda key: wafer_plan[key[0]] * rate[key],
    }
    for name, rows in after.items():
        assert [value for *_, value in rows] == pytest.approx(
            [expected[name]((month, process)) for month, process, _ in rows]
        ), name
    # B/N 은 FRONT 하나일 때만 바뀐다 — 1월 FRONT 1.0 × 10/12 가 PKG 0.9 아래로 내려와 그 달 B/N
    # Capa 는 새 B/N 공정의 선행 전 Capa(10 × 1.0)다.
    bottleneck = {month: process for month, process, _ in after["B/N Capa"]}
    assert bottleneck[202601] == ("DEMO-F1" if front == ("DEMO-F1",) else "DEMO-P1")
    assert {bottleneck[202602], bottleneck[202603]} == {"DEMO-P1"}


@pytest.mark.parametrize(
    "front",
    [(), ("DEMO-F1",), ("DEMO-F1", "DEMO-P1")],
    ids=["라인 그룹 없음", "FRONT 하나", "모두 FRONT"],
)
def test_the_lob_rate_is_the_bottleneck_capa_over_the_advanced_plan(
    front: tuple[str, ...],
) -> None:
    """월 LOB 확보율(막대 글 · 판정 색 · 과부족 · 증감 글 · 요약 엑셀 · 입장 Summary)은 그 달 B/N 의
    Capa ÷ 선행 반영 계획이다(2026-12-15 보드 NA-RULE 메모 답 — 막대 높이(Capa)는 그대로, 글자는
    늘어난 계획으로: 10억Gb 100% 와 20억Gb 50% 가 같은 높이). 그래서 Density · Wafer 두 줄 모두
    `확보율 × 선행 반영 계획 = Capa` 로 검산되고(확보율 보정의 조정 전 값도), 어느 공정이 B/N 이든
    `선행 전 확보율 × 변동률` 이다. B/N 을 고르는 순위와 Top 5 · 상세 B/N 의 확보율은 그대로다 —
    FRONT 밖 공정은 선행 전 확보율이다."""
    density = _monthly_density()
    wafer = pd.DataFrame({"생산계획년월": MONTHS, "Wafer 부하량": [1_000.0, 2_000.0, 4_000.0]})
    securement = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601, 202602, 202602, 202603, 202603],
            "공정": ["DEMO-F1", "DEMO-P1"] * 3,
            "가용대수": [10.0, 9.0, 10.0, 9.5, 10.0, 9.0],
            "소요대수": [10.0, 10.0, 10.0, 10.0, 10.0, 10.0],
            "확보율": [1.0, 0.9, 1.0, 0.95, 1.0, 0.9],
            "기준 확보율": [1.05, 0.9, 1.0, 1.0, 1.0, 0.92],
        }
    )
    ratio = build_advance_load_ratio(density, _advance())
    advanced = apply_advance_to_securement(securement, ratio, processes=front)
    advanced_density = apply_advance_to_density(density, ratio)
    advanced_wafer = apply_advance_to_wafer(wafer, ratio)
    ranking = build_monthly_bottleneck_ranking(advanced, ["DEMO-F1", "DEMO-P1"])
    top = build_monthly_bottlenecks_from_ranking(ranking)

    lob = build_production_lob_summary(advanced_density, advanced_wafer, top)
    capacity = build_bottleneck_capacity(advanced_density, top)

    # 검산 — 막대 글(확보율) × 그 달 선행 반영 계획 = 막대 높이 · 표의 Wafer Capa.
    assert (lob["확보율"] * lob["Wafer 부하량"]).to_numpy() == pytest.approx(
        lob["Wafer Capa"].to_numpy()
    )
    assert (capacity["확보율"] * capacity["부하량"]).to_numpy() == pytest.approx(
        capacity["B/N Capa"].to_numpy()
    )
    assert (capacity["기준 확보율"] * capacity["부하량"]).to_numpy() == pytest.approx(
        capacity["기준 B/N Capa"].to_numpy()
    )
    # 값 — 어느 공정이 B/N 이든 선행 전 확보율 × 그 달 변동률(FRONT 여부와 상관없이 같다).
    month_ratio = dict(zip(ratio["생산계획년월"], ratio["변동률"], strict=True))
    keys = list(zip(securement["생산계획년월"], securement["공정"], strict=True))
    rate = dict(zip(keys, securement["확보율"], strict=True))
    base_rate = dict(zip(keys, securement["기준 확보율"], strict=True))
    shown = list(zip(capacity["생산계획년월"], capacity["공정"], strict=True))
    assert capacity["확보율"].to_numpy() == pytest.approx(
        [rate[key] * month_ratio[key[0]] for key in shown]
    )
    assert capacity["기준 확보율"].to_numpy() == pytest.approx(
        [base_rate[key] * month_ratio[key[0]] for key in shown]
    )
    assert lob["확보율"].tolist() == capacity["확보율"].tolist()
    # FRONT 공정이 B/N 인 달은 순위 확보율 그대로(이미 선행 반영 확보율)다 — 끝자리까지.
    ranked = dict(zip(top["생산계획년월"], top["확보율"], strict=True))
    for (month, process), value in zip(shown, capacity["확보율"], strict=True):
        if process in front:
            assert value == ranked[month]
    # Capa 변동률 칸은 곱해 걷혔다 — 뒤에서 두 번 곱하지 않는다.
    assert ADVANCE_CAPACITY_FACTOR_COLUMN not in capacity.columns
    assert ADVANCE_CAPACITY_FACTOR_COLUMN not in lob.columns
    # B/N 을 고르는 쪽(순위 · Top 5)은 공정 확보율 그대로 — FRONT 밖 공정은 선행 전 확보율.
    top5 = build_monthly_bottleneck_top5_from_ranking(
        ranking, advanced_density, monthly_wafer=advanced_wafer
    )
    expected_top5 = [
        rate[(month, process)] * (month_ratio[month] if process in front else 1.0)
        for month, process in zip(top5["생산계획년월"], top5["공정"], strict=True)
    ]
    assert top5["확보율"].to_numpy() == pytest.approx(expected_top5)


def test_without_the_advance_the_lob_rate_is_the_ranking_rate() -> None:
    """선행을 끄면(`Capa 변동률` 칸 없음) 월 LOB 확보율은 순위 확보율 그대로이고 프레임도 그대로다
    — LOB 확보율 셈은 선행을 켠 화면에서만 숫자를 바꾼다."""
    density = _monthly_density()
    securement = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601, 202602, 202603],
            "공정": ["DEMO-F1", "DEMO-P1", "DEMO-F1", "DEMO-F1"],
            "확보율": [1.0, 0.9, 1.1, 0.95],
        }
    )
    top = build_monthly_bottlenecks_from_ranking(
        build_monthly_bottleneck_ranking(securement, ["DEMO-F1", "DEMO-P1"])
    )

    assert lob_bottleneck_rates(top) is top
    capacity = build_bottleneck_capacity(density, top)
    assert capacity["확보율"].tolist() == top["확보율"].tolist()
    assert capacity["B/N Capa"].tolist() == (density["부하량"] * top["확보율"]).tolist()


def test_the_advanced_required_units_pair_with_the_lob_rate() -> None:
    """선행 반영 소요대수(입장 Summary 만 쓴다)는 모든 공정의 소요를 그 달 변동률로 나눈다 — 가용은
    그대로라 `가용 ÷ 소요` 가 그 공정이 B/N 일 때의 LOB 확보율(`확보율 × Capa 변동률` — FRONT
    공정은 선행 반영 확보율, FRONT 밖 공정은 선행 전 확보율 × 변동률)과 같다. 변동률 표 밖 달은
    그대로다."""
    density = _monthly_density()
    ratio = build_advance_load_ratio(density, _advance())
    securement = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601, 202602, 202603],
            "공정": ["DEMO-F1", "DEMO-P1", "DEMO-F1", "DEMO-F1"],
            "가용대수": [30.0, 18.0, 30.0, 30.0],
            "소요대수": [30.0, 20.0, 30.0, 30.0],
            "확보율": [1.0, 0.9, 1.0, 1.0],
        }
    )

    advanced = apply_advance_to_required(
        apply_advance_to_securement(securement, ratio, processes=("DEMO-F1",)), ratio
    )

    assert advanced["소요대수"].to_numpy() == pytest.approx([36.0, 24.0, 30.0, 30.0 * 38 / 40])
    assert advanced["가용대수"].tolist() == securement["가용대수"].tolist()
    assert (advanced["확보율"] * advanced[ADVANCE_CAPACITY_FACTOR_COLUMN]).to_numpy() == (
        pytest.approx((advanced["가용대수"] / advanced["소요대수"]).to_numpy())
    )


def test_a_month_driven_to_zero_is_left_unapplied_instead_of_dividing_by_zero() -> None:
    """한 달의 과한 입력 때문에 대시보드 전체가 사라지면 어디가 잘못됐는지 볼 수 없다."""
    density = _monthly_density()
    ratio = build_advance_load_ratio(
        density,
        pd.DataFrame({"생산계획년월": [202602], "선행 물량": [-20.0]}),
    )

    assert unapplicable_advance_months(ratio) == [202602]
    assert ratio["변동률"].tolist() == [1.0, 1.0, 1.0]
    assert apply_advance_to_density(density, ratio)["부하량"].tolist() == [10.0, 20.0, 40.0]


def test_an_empty_profile_changes_nothing() -> None:
    density = _monthly_density()
    ratio = build_advance_load_ratio(density, empty_advance_load())

    assert ratio["변동률"].tolist() == [1.0, 1.0, 1.0]
    assert unapplicable_advance_months(ratio) == []


def _density_with_a_zero_month() -> pd.DataFrame:
    # Past Data 월별 실적은 Density 0 을 받는다(빈칸만 막는다) — 생산 시작 전 달 같은 꼴.
    return pd.DataFrame({"생산계획년월": [202606, 202607, 202608], "부하량": [0.0, 3.0, 4.0]})


def test_a_zero_load_month_without_an_entry_is_not_reported_as_unapplied() -> None:
    """선행을 넣지 않은 달은 부하량이 0 이어도 「적용하지 못한 달」이 아니다.

    그 달은 변동률을 낼 수 없지만 적용할 것도 없었다. 경고에 올리면 사용자가 넣지도 않은
    선행 입력을 찾게 된다. 입장 화면 Summary 는 입력이 있는 달만 세므로 두 화면 말도 갈린다.
    """
    density = _density_with_a_zero_month()

    ratio = build_advance_load_ratio(
        density, pd.DataFrame({"생산계획년월": [202608], "선행 물량": [1.0]})
    )

    assert unapplicable_advance_months(ratio) == []
    assert ratio["변동률"].tolist() == pytest.approx([1.0, 1.0, 0.8])
    empty_ratio = build_advance_load_ratio(density, empty_advance_load())
    assert unapplicable_advance_months(empty_ratio) == []


def test_an_entry_on_a_zero_load_month_is_still_reported() -> None:
    """부하량 0 인 달에 실제로 넣은 선행은 걸 수 없으니 여전히 알린다."""
    ratio = build_advance_load_ratio(
        _density_with_a_zero_month(),
        pd.DataFrame({"생산계획년월": [202606, 202607], "선행 물량": [1.0, -5.0]}),
    )

    assert unapplicable_advance_months(ratio) == [202606, 202607]
    assert ratio["변동률"].tolist() == [1.0, 1.0, 1.0]
    assert ratio["선행 물량"].tolist() == [0.0, 0.0, 0.0]


def test_the_shared_profile_round_trips_and_bumps_its_version(tmp_path: Path) -> None:
    """표시명 프로필과 같은 결이다 — 현재본만 남기고 교체마다 version 이 오른다."""
    repository = DuckDBScenarioRepository(tmp_path / "scenario.duckdb")
    repository.initialize()

    assert repository.load_global_advance_load().version == 0

    saved = repository.replace_global_advance_load(_advance(), source="웹 직접 편집")

    assert saved.version == 1
    assert saved.rows["생산계획년월"].tolist() == [202601, 202603]
    assert saved.rows["선행 물량"].tolist() == [2.0, -2.0]

    cleared = repository.replace_global_advance_load(empty_advance_load(), source="전체 해제")

    # 0건 저장도 정상이며 캐시 키가 version 을 보므로 번호는 올라야 한다.
    assert cleared.version == 2
    assert cleared.rows.empty


def test_editing_a_narrow_view_keeps_the_months_it_could_not_show() -> None:
    """조회기간을 좁힌 채 저장한 사람이 다른 달의 입력을 모르는 새 날리면 안 된다."""
    stored = pd.DataFrame({"생산계획년월": [202601, 202605], "선행 물량": [2.0, -2.0]})

    merged = merge_advance_load_edits(stored, [202601, 202602], [3.0, 1.5])

    assert merged["생산계획년월"].tolist() == [202601, 202602, 202605]
    assert merged["선행 물량"].tolist() == [3.0, 1.5, -2.0]


def test_clearing_a_visible_month_to_zero_removes_only_that_month() -> None:
    stored = pd.DataFrame({"생산계획년월": [202601, 202605], "선행 물량": [2.0, -2.0]})

    merged = merge_advance_load_edits(stored, [202601], [0.0])

    assert merged["생산계획년월"].tolist() == [202605]


def test_a_negative_entry_survives_the_editor_round_trip(tmp_path: Path) -> None:
    """기투입 차감은 음수로 넣는다. 부호가 도중에 잘리면 선행 기능의 반쪽이 사라진다."""
    repository = DuckDBScenarioRepository(tmp_path / "scenario.duckdb")
    repository.initialize()

    merged = merge_advance_load_edits(empty_advance_load(), [202601, 202603], [2.5, -2.5])
    saved = repository.replace_global_advance_load(merged, source="테스트")

    assert saved.rows["선행 물량"].tolist() == [2.5, -2.5]


def test_a_month_outside_the_ratio_keeps_its_own_values() -> None:
    """변동률 표에 없는 달은 손대지 않는다.

    변동률은 월별 부하량에서 만드는데 확보율·Wafer 는 거기 없는 달을 가질 수 있다 — 과거
    구간을 공정별 확보율에만 넣고 월별 실적에는 넣지 않으면 그렇다. 없는 달을 결측으로
    곱하면 그 달이 오류도 경고도 없이 빈칸이 된다.
    """
    monthly_density = pd.DataFrame({"생산계획년월": [202601, 202603], "부하량": [50.0, 80.0]})
    ratio = build_advance_load_ratio(
        monthly_density, pd.DataFrame({"생산계획년월": [202601], "선행 물량": [10.0]})
    )

    securement = pd.DataFrame(
        {
            "생산계획년월": [202601, 202602, 202603],
            "공정": ["A", "A", "A"],
            "확보율": [1.5, 1.4, 1.2],
        }
    )
    applied = apply_advance_to_securement(securement, ratio, processes=("A",))
    assert not applied["확보율"].isna().any()
    # 202602 는 변동률 표에 없으므로 그대로다.
    assert float(applied.loc[applied["생산계획년월"].eq(202602), "확보율"].iloc[0]) == 1.4

    wafer = pd.DataFrame({"생산계획년월": [202601, 202602], "Wafer 부하량": [1000.0, 2000.0]})
    applied_wafer = apply_advance_to_wafer(wafer, ratio)
    assert not applied_wafer["Wafer 부하량"].isna().any()
    assert (
        float(applied_wafer.loc[applied_wafer["생산계획년월"].eq(202602), "Wafer 부하량"].iloc[0])
        == 2000.0
    )
