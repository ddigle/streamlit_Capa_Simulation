# Purpose: 상태 없음 · 상태 모름 · 무리 견줌(가운데 값 · 흩어짐 · 구간 · 문턱)을 손셈과 맞댄다.

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from capa_simulation.services.space_live_layer import (
    BASIS_MODEL,
    BASIS_PROCESS,
    MACHINE_COLUMN,
    UNJUDGED,
    WHY_COLUMN,
    BoolGrid,
    EfficiencyReading,
    StateReading,
    StateSpan,
    band_of,
    diff_text,
    efficiency_kinds,
    efficiency_lines,
    efficiency_name,
    efficiency_window,
    elapsed_text,
    judge_efficiency,
    kind_counts,
    live_roster,
    machine_keys,
    machine_table,
    mixed_rows,
    state_kinds,
    state_lines,
    usable_days,
    watch_rows,
    watch_text,
)
from capa_simulation.services.space_unit_state import unit_boundaries, unit_states_at

TODAY = date(2026, 12, 16)
FIRST, LAST = efficiency_window(TODAY)
NO_DOWNTIME = pd.DataFrame({"설비명": [], "시작일": [], "종료일": []})
NOW = datetime(2026, 12, 16, 3, 0, tzinfo=timezone.utc)


def _status(*rows: Mapping[str, object]) -> pd.DataFrame:
    base = {
        "공정소분류": "P",
        "Model": "M",
        "가용여부": True,
        "기존설비여부": "Y",
        "Qual일정": None,
        "설비지분": 1.0,
    }
    frame = pd.DataFrame([{**base, "설비키": row["설비명"], **row} for row in rows])
    frame["Qual일정"] = pd.to_datetime(frame["Qual일정"])
    return frame


def _roster(
    status: pd.DataFrame, downtime: pd.DataFrame = NO_DOWNTIME
) -> tuple[pd.DataFrame, pd.DataFrame]:
    boundaries = unit_boundaries(status, downtime, today=TODAY)
    states = unit_states_at(boundaries, as_of=TODAY)
    keys = {name: f"k-{name}" for name in status["설비명"]}
    return live_roster(status, states, keys), boundaries


def _reading(gaps: list[int], *, days: int = 28, minutes: int = 1000) -> EfficiencyReading:
    actual = np.repeat(np.array(gaps)[:, None] + 850, 28, axis=1)
    ran = np.zeros_like(actual)
    ran[:, :days] = minutes
    return EfficiencyReading(
        tuple(f"m{i}" for i in range(len(gaps))),
        FIRST,
        actual,
        np.full_like(actual, 850),
        ran,
        False,
    )


def _machines(*groups: tuple[str | None, str | None, int]) -> pd.DataFrame:
    rows = [(process, model) for process, model, count in groups for _ in range(count)]
    return pd.DataFrame(
        rows, columns=["공정소분류", "Model"], index=[f"m{i}" for i in range(len(rows))]
    )


def _lines(out: pd.DataFrame, row: int, why: str | None = None) -> list[tuple[str, str]]:
    return efficiency_lines({str(name): value for name, value in out.iloc[row].items()}, why)


def _name(out: pd.DataFrame, row: int) -> str:
    return efficiency_name({str(name): value for name, value in out.iloc[row].items()})


def _held(count: int) -> BoolGrid:
    return np.ones((count, 28), dtype=bool)


# ------------------------------------------------------------------ 명단
def test_units_the_app_knows_are_not_running_get_no_state() -> None:
    status = _status(
        {"설비명": "run"},
        {"설비명": "pre", "기존설비여부": "N", "반입일정": "2027-01-05", "가용여부": False},
        {"설비명": "store", "보관유무": "Y", "가용여부": False},
        {
            "설비명": "stop",
            "정지일정": "2026-12-01",
            "반출/이설일정": "2027-02-01",
            "가용여부": False,
        },
        {"설비명": "off", "가용여부": False},
        {
            "설비명": "setup",
            "기존설비여부": "N",
            "반입일정": "2026-12-01",
            "Qual일정": "2027-01-20",
            "가용여부": False,
        },
    )
    downtime = pd.DataFrame({"설비명": ["off"], "시작일": ["2026-12-10"], "종료일": [None]})
    roster, _ = _roster(status, downtime)
    why = roster[WHY_COLUMN]
    assert pd.isna(why[0])
    assert why[1:].tolist() == ["반입 전", "보관", "정지 중", "운영 비가동", "셋업 진행중"]
    spans = {key: StateSpan("run", NOW) for key in roster[MACHINE_COLUMN]}
    kinds = state_kinds(roster, StateReading(spans, False))
    assert kinds[0] == "run" and kinds[1:].isna().all(), "원천이 말해도 붙이지 않는다"


def test_a_silent_or_unreadable_source_is_unknown() -> None:
    roster, _ = _roster(_status({"설비명": "a"}, {"설비명": "b"}, {"설비명": "c"}))
    reading = StateReading({"k-a": StateSpan("down", NOW), "k-b": StateSpan("??", NOW)}, False)
    assert state_kinds(roster, reading).tolist() == ["down", "unknown", "unknown"]


def test_modules_share_one_machine_key() -> None:
    """묶음의 열쇠는 이름을 바꿔도, 옛 묶음에 새 모듈이 들어와도 그대로다."""
    status = _status(*({"설비명": f"B{part}", "설비키": "B", "설비지분": 0.25} for part in "ABCD"))
    keys = {"BA": "n02", "BB": "n9f", "BC": "n11", "BD": "ffff"}
    assert machine_keys(status, keys).tolist() == ["n9f"] * 4
    renamed = status.assign(설비명=["XA", "XB", "XC", "XD"], 설비키="X")
    assert machine_keys(renamed, {"X" + name[1]: key for name, key in keys.items()}).eq("n9f").all()
    assert machine_keys(status, {}).tolist() == ["BD"] * 4


def test_a_stopped_module_has_no_state_while_the_others_do() -> None:
    """까닭은 행마다 제 것이다 — 멈춘 모듈 상자가 「가동」 으로 칠해지지 않는다. 대수는 지분이라
    설비 한 대가 상태 · 상태 없음으로 나뉘어도 합이 그대로다."""
    setup = {"Qual일정": "2027-01-20", "기존설비여부": "N", "반입일정": "2026-12-01"}
    stop = {"정지일정": "2026-12-01", "반출/이설일정": "2027-02-01"}
    status = _status(
        {"설비명": "BA", "설비키": "B"},
        {"설비명": "BB", "설비키": "B", "가용여부": False, **stop},
        {"설비명": "BC", "설비키": "B", "가용여부": False, **setup, "반입일정": "2027-01-05"},
        {"설비명": "CA", "설비키": "C", "가용여부": False, **stop},
        {"설비명": "CB", "설비키": "C", "가용여부": False, **setup},
    )
    roster, _ = _roster(status)
    assert roster[WHY_COLUMN].fillna("-").tolist() == [
        "-",
        "정지 중",
        "반입 전",
        "정지 중",
        "셋업 진행중",
    ]
    reading = StateReading({key: StateSpan("pm", NOW) for key in roster[MACHINE_COLUMN]}, False)
    kinds = state_kinds(roster, reading)
    assert kinds[0] == "pm" and kinds[1:].isna().all()
    shares = pd.Series([1 / 3] * 3 + [0.5] * 2)
    assert kind_counts(kinds, shares) == {"absent": 1.666667, "pm": 0.333333}


def test_counts_are_machines_not_rows() -> None:
    kinds = pd.Series(["run", "run", "run", pd.NA, "down"], dtype="string")
    counts = kind_counts(kinds, pd.Series([0.25, 0.25, 0.25, 0.25, 1.0]))
    assert counts == {"absent": 0.25, "down": 1.0, "run": 0.75}, "합은 늘 배치 대수다"


# ------------------------------------------------------------------ 견줌에 드는 날
def test_only_available_days_count() -> None:
    status = _status(
        {"설비명": "old"},
        {"설비명": "new", "기존설비여부": "N", "반입일정": "2026-11-01", "Qual일정": "2026-12-06"},
        {"설비명": "off"},
        {"설비명": "stop", "정지일정": "2026-12-12", "반출/이설일정": "2027-02-01"},
        {"설비명": "store", "보관유무": "Y"},
        # 정지일정이 빈 채 나간 설비 · 반출/이설일정이 빈 채 멈춘 설비 — 정지 중이 아니라 이탈이다.
        {"설비명": "gone", "반출/이설일정": "2026-09-30"},
        {"설비명": "left", "정지일정": "2026-12-12"},
    )
    downtime = pd.DataFrame({"설비명": ["off"], "시작일": ["2026-12-01"], "종료일": ["2026-12-03"]})
    _, boundaries = _roster(status, downtime)
    days = usable_days(status, boundaries, FIRST).sum(axis=1).tolist()
    assert days == [28, 10, 25, 24, 0, 0, 24]


def test_the_window_is_the_four_weeks_before_today() -> None:
    assert (FIRST, LAST) == (date(2026, 11, 18), date(2026, 12, 15))


def test_a_group_counts_a_day_when_any_module_was_available() -> None:
    status = _status(
        {"설비명": "BA", "설비키": "B"}, {"설비명": "BB", "설비키": "B"}, {"설비명": "C"}
    )
    roster, _ = _roster(status)
    usable = np.zeros((3, 28), dtype=bool)
    usable[0, :5] = usable[1, 3:9] = True
    table, held = machine_table(status, roster, usable)
    assert table.index.tolist() == ["k-BB", "k-C"]
    assert held.sum(axis=1).tolist() == [9, 0]


# ------------------------------------------------------------------ 견줌
def test_the_hand_worked_group() -> None:
    """Gap −1.2 −0.5 +0.3 −0.8 −9.1 +0.1 −2.0 → 가운데 −0.8, |차이| 의 가운데 0.9 → 흩어짐 1.33%,
    2.5배 3.3% → −9.1 은 차이 −8.3 이라 들여다볼 설비."""
    out = judge_efficiency(
        _machines(("P", "M", 7)), _held(7), _reading([-12, -5, 3, -8, -91, 1, -20])
    )
    assert out["median"].tolist() == [-8.0] * 7
    assert out["spread"].iloc[0] == pytest.approx(9 * 1.4826)
    assert out["diff"].tolist() == [-4, 3, 11, 0, -83, 9, -12]
    assert out["kind"].tolist() == ["mid"] * 4 + ["low2"] + ["mid"] * 2
    assert out["watch"].tolist() == [False] * 4 + [True] + [False] * 2
    assert _lines(out, 4) == [
        ("기준과의 차이", "−9.1%"),
        ("무리 가운데 값", "−0.8% · 같은 모델 7대"),
        ("무리와의 차이", "−8.3%"),
        ("4주 효율", "75.9% · 기준 85.0%"),
        ("실적 있는 날", "28일"),
    ]
    assert [_name(out, row) for row in (0, 4)] == ["±3% 안", "−8% · 들여다볼 설비"]


def test_both_thresholds_must_hold() -> None:
    quiet = judge_efficiency(_machines(("P", "M", 5)), _held(5), _reading([0, 0, 0, 0, -49]))
    assert not quiet["watch"].any(), "흩어짐이 0 이어도 5% 안쪽은 짚지 않는다"
    edge = judge_efficiency(_machines(("P", "M", 5)), _held(5), _reading([0, 0, 0, 0, 50]))
    assert edge["watch"].tolist() == [False] * 4 + [True], "딱 5% 는 든다 · 잘하는 쪽도 짚는다"
    # |차이| 0 10 30 40 70 → 흩어짐 4.4% · 2.5배 11.1%
    noisy = judge_efficiency(_machines(("P", "M", 5)), _held(5), _reading([0, 10, -30, 40, -70]))
    assert noisy["kind"].iloc[4] == "low2" and not noisy["watch"].any()


def test_the_spread_threshold_is_two_and_a_half_times() -> None:
    """|차이| 0 10 20 20 x → 가운데 20 · 흩어짐 29.65 → 2.5배는 74.13 이다. 그 바로 안 · 밖."""
    machines = _machines(("P", "M", 5))
    inside = judge_efficiency(machines, _held(5), _reading([0, 10, 20, -20, -74]))
    assert inside["spread"].iloc[0] == pytest.approx(20 * 1.4826) and not inside["watch"].any()
    beyond = judge_efficiency(machines, _held(5), _reading([0, 10, 20, -20, -75]))
    assert beyond["watch"].tolist() == [False] * 4 + [True]


@pytest.mark.parametrize(
    ("diff", "band"),
    [
        (-61, "low2"),
        (-60, "low1"),
        (-31, "low1"),
        (-30, "mid"),
        (0, "mid"),
        (30, "mid"),
        (31, "high1"),
        (60, "high1"),
        (61, "high2"),
    ],
)
def test_band_edges(diff: int, band: str) -> None:
    assert band_of(diff) == band


def test_time_weights_the_average_and_idle_days_do_not_count() -> None:
    reading = _reading([0] * 5)
    reading.actual[0, 0], reading.minutes[0, 0] = 0, 0
    reading.actual[1, :14], reading.minutes[1, :14] = 750, 250
    out = judge_efficiency(_machines(("P", "M", 5)), _held(5), reading)
    assert out["days"].tolist() == [27, 28, 28, 28, 28]
    assert out["gap"].tolist() == [0, -20, 0, 0, 0], "(14×250×750 + 14×1000×850) ÷ (14×1250) = 830"


def test_mixed_products_compare_by_gap() -> None:
    """기준이 다른 제품을 돌린 설비도 Gap 으로 견준다 — 실적만 보면 4대가 나쁘다."""
    reading = _reading([0] * 9)
    reading.actual[5:] -= 100
    reading.standard[5:] -= 100
    assert judge_efficiency(_machines(("P", "M", 9)), _held(9), reading)["kind"].eq("mid").all()


def test_units_that_left_are_not_peers() -> None:
    """지난달에 나간 옛 모델 6대가 설비 마스터에 남아 있어도 무리에 들지 않는다 — 대수에 섞이지
    않고, 5대를 채운 모델로 세어져 섞은 무리의 짚기를 막지도 않는다."""
    status = _status(
        *(
            {"설비명": f"old{number}", "Model": "옛", "반출/이설일정": "2026-09-30"}
            for number in range(6)
        ),
        *({"설비명": f"new{number}", "Model": "A" if number < 3 else "B"} for number in range(6)),
    )
    roster, boundaries = _roster(status)
    table, held = machine_table(status, roster, usable_days(status, boundaries, FIRST))
    out = judge_efficiency(table, held, _reading([0] * 11 + [-90]), watch_mixed=True)
    assert out["peers"].iloc[6:].tolist() == [6] * 6 and out["kind"].iloc[:6].eq(UNJUDGED).all()
    assert out["watch"].tolist() == [False] * 11 + [True]
    assert _lines(out, 11)[1] == ("무리 가운데 값", "0.0% · 모델 섞어 6대")


def test_too_few_days_leave_the_group() -> None:
    reading = _reading([0, 0, 0, 0, -90])
    reading.minutes[4, 19:] = 0
    out = judge_efficiency(_machines(("P", "M", 5)), _held(5), reading)
    assert out["kind"].eq(UNJUDGED).all(), "19일인 설비가 빠져 무리도 4대다"
    assert out["peers"].tolist() == [4, 4, 4, 4, 0]
    assert _lines(out, 4)[0] == ("판정 안 함", "실적 있는 날 19일 — 20일부터")
    assert _lines(out, 4, "정지 중")[0] == ("판정 안 함", "정지 중")
    assert _lines(out, 0)[0] == ("판정 안 함", "견줄 같은 모델 4대 — 5대부터")


def test_small_models_widen_to_the_process() -> None:
    gaps = [0] * 5 + [0, -90]
    out = judge_efficiency(_machines(("P", "M", 5), ("P", "N", 2)), _held(7), _reading(gaps))
    assert out["basis"].tolist() == [BASIS_MODEL] * 5 + [BASIS_PROCESS] * 2
    assert out["kind"].iloc[6] == "low2" and not out["watch"].iloc[6], "칠하되 짚지 않는다"
    assert _name(out, 6) == "−6% 아래 · 모델 섞어 견줌"
    alone = judge_efficiency(_machines(("P", "M", 4), ("P", "N", 3)), _held(7), _reading(gaps))
    assert alone["basis"].eq(BASIS_PROCESS).all() and not alone["watch"].any()
    assert _lines(alone, 6)[1] == ("무리 가운데 값", "0.0% · 모델 섞어 7대")
    few = judge_efficiency(
        _machines(("P", "M", 2), ("P", "N", 2)), _held(4), _reading([0, 0, 0, -90])
    )
    assert few["kind"].eq(UNJUDGED).all()


@pytest.mark.parametrize("model", [None, "each"], ids=["빈 칸", "3대씩"])
def test_a_source_without_model_gaps_points_inside_the_process(model: str | None) -> None:
    """5대를 채운 모델이 하나도 없는 공정은 `watch_mixed` 일 때만 섞은 무리에서 짚는다 — 사내 모델
    칸이 잘게 갈리거나 비어 있어도 가상 값 시연에 들여다볼 설비가 선다."""
    groups = [("P", model and f"M{number}", 3) for number in range(3)]
    machines, reading = _machines(*groups), _reading([0] * 8 + [-90])
    assert not judge_efficiency(machines, _held(9), reading)["watch"].any()
    out = judge_efficiency(machines, _held(9), reading, watch_mixed=True)
    assert out["watch"].tolist() == [False] * 8 + [True]
    assert _name(out, 8) == "−9% · 들여다볼 설비 · 모델 섞어 견줌"


def test_one_full_model_keeps_the_mixed_rest_unpointed() -> None:
    machines, reading = _machines(("P", "M", 5), ("P", "N", 2)), _reading([0] * 6 + [-90])
    out = judge_efficiency(machines, _held(7), reading, watch_mixed=True)
    assert out["basis"].iloc[6] == BASIS_PROCESS and not out["watch"].any()


def test_blank_names_have_no_group_and_case_does_not_split() -> None:
    machines = _machines((None, "M", 5), ("P", None, 5), ("Q", "M", 3), (" q ", "m", 2))
    out = judge_efficiency(machines, _held(15), _reading([0] * 15))
    assert out["kind"].iloc[:5].eq(UNJUDGED).all()
    assert _lines(out, 0)[0] == ("판정 안 함", "견줄 설비 없음")
    assert out["basis"].iloc[5:10].eq(BASIS_PROCESS).all()
    assert out["basis"].iloc[10:].eq(BASIS_MODEL).all()


def test_mixed_machines_are_counted_over_the_bands() -> None:
    """구간 대수는 칠한 색 그대로이고 합이 배치 대수다 — 모델을 섞어 견준 설비는 겹쳐 센다."""
    status = _status(
        *({"설비명": f"u{number}", "Model": "M" if number < 5 else "N"} for number in range(7))
    )
    roster, boundaries = _roster(status)
    table, held = machine_table(status, roster, usable_days(status, boundaries, FIRST))
    judged = judge_efficiency(table, held, _reading([0] * 4 + [-90] + [0] * 2))
    shares = status["설비지분"]
    assert kind_counts(efficiency_kinds(roster, judged), shares) == {"low2": 1.0, "mid": 6.0}
    assert shares[mixed_rows(roster, judged)].sum() == 2.0
    assert watch_rows(roster, judged).tolist() == [False] * 4 + [True] + [False] * 2


def test_a_unit_that_is_not_here_yet_has_no_band() -> None:
    """반입 전은 NA(효율 없음), 서 있는 설비는 멈춰 있어도 지난 4주의 판정이 선다."""
    status = _status(
        *({"설비명": f"u{number}"} for number in range(5)),
        {"설비명": "stop", "정지일정": "2026-12-12", "반출/이설일정": "2027-02-01"},
        {"설비명": "pre", "기존설비여부": "N", "반입일정": "2027-01-05", "가용여부": False},
    )
    roster, boundaries = _roster(status)
    table, held = machine_table(status, roster, usable_days(status, boundaries, FIRST))
    kinds = efficiency_kinds(roster, judge_efficiency(table, held, _reading([0] * 7)))
    assert kinds[:6].eq("mid").all() and pd.isna(kinds[6])


def test_no_machines() -> None:
    out = judge_efficiency(_machines(), _held(0), _reading([]))
    assert out.empty and "watch" in out.columns


# ------------------------------------------------------------------ 글
def test_texts() -> None:
    assert [elapsed_text(m) for m in (0, 35, 60, 130, 1440, 1620)] == [
        "0분",
        "35분",
        "1시간",
        "2시간 10분",
        "1일",
        "1일 3시간",
    ]
    assert [diff_text(value) for value in (-83, 61, 0)] == ["−8.3%", "+6.1%", "0.0%"]
    assert [watch_text(value) for value in (-83, -85, 64, 50)] == ["−8%", "−9%", "+6%", "+5%"]


def test_state_lines_carry_no_clock_time() -> None:
    span = StateSpan("down", NOW - timedelta(minutes=80))
    assert state_lines("down", span, NOW) == [("상태", "고장"), ("이어진 시간", "1시간 20분")]
    assert state_lines("unknown", None, NOW) == [("상태", "상태 모름")]
