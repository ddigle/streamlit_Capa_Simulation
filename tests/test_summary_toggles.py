# Purpose: 입장 화면 Summary 토글 셋의 값이 HOME 의 같은 토글과 같은 계산·형식인지 검증한다.

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import duckdb
import pandas as pd
import pytest

from capa_simulation.components import intro_summary
from capa_simulation.components.home_lob_figures import bottleneck_rate_deltas
from capa_simulation.services.advance_load import (
    apply_advance_to_density,
    apply_advance_to_securement,
    apply_advance_to_wafer,
    build_advance_load_ratio,
    unapplicable_advance_months,
)
from capa_simulation.services.advance_shipment import advance_shipment_notes
from capa_simulation.services.dashboard import (
    build_bottleneck_capacity,
    build_monthly_bottleneck_ranking,
    build_monthly_bottlenecks_from_ranking,
    build_production_lob_summary,
)
from capa_simulation.services.month_columns import month_label
from capa_simulation.services.official_summary import (
    OfficialSummary,
    build_advance_summary,
    build_comparison_summary,
    build_official_summary,
)
from capa_simulation.services.plan_gap import (
    DENSITY_GAP_FORMAT,
    GAP_EPSILON,
    WAFER_GAP_FORMAT,
    WAFER_GAP_SCALE,
    format_gap,
    plan_gap_texts,
    visible_gap,
)
from capa_simulation.services.route_load_exceptions import (
    BUFFER_X_CORE_CHIP,
    NO_ROUTE_LOAD_EXCEPTIONS,
    RouteLoadDeclaration,
)
from capa_simulation.services.securement_rate import warning_need_units
from capa_simulation.services.securement_threshold import SecurementThresholds

MONTHS = [202610, 202611, 202612, 202701, 202702, 202703]
LABELS = [month_label(month) for month in MONTHS]
INCLUDED = ["P-A", "P-B"]
THRESHOLDS = SecurementThresholds(1.095, 0.995)
# 라인 그룹 FRONT 공정(선행 B/O 변동률을 거는 공정). P-A 는 그룹 밖이라 선행을 켜도 그대로다.
ADVANCE_PROCESSES = ("P-B",)


def _density() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": MONTHS,
            "년월": LABELS,
            "부하량": [14.97, 15.24, 14.8, 14.33, 0.5, 15.42],
        }
    )


def _wafer() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": MONTHS,
            "년월": LABELS,
            "Wafer 부하량": [211000.0, 215000, 209000, 202000, 9000, 214000],
        }
    )


def _securement() -> pd.DataFrame:
    rows = []
    for index, month in enumerate(MONTHS):
        rows.append((month, "P-A", 0.98 + index * 0.01, 32.0, 33.0))
        rows.append((month, "P-B", 1.2 - index * 0.04, 50.0, 41.0))
    return pd.DataFrame(rows, columns=["생산계획년월", "공정", "확보율", "가용대수", "소요대수"])


def _volume() -> pd.DataFrame:
    rows = [(month, "PROD-A", 100.0, 500.0, False) for month in MONTHS]
    return pd.DataFrame(
        rows, columns=["생산계획년월", "제품정보", "Wafer 부하량", "생산수량", "과거"]
    )


def _summary() -> OfficialSummary:
    return build_official_summary(
        months=MONTHS,
        monthly_density=_density(),
        monthly_wafer=_wafer(),
        securement_rate=_securement(),
        product_volume=_volume(),
        slot_volume=_volume(),
        display_order=None,
        included_processes=INCLUDED,
        thresholds=THRESHOLDS,
    )


# 202612 에 +3 · 202701 에 -1.5 · 202702 는 계획(0.5)보다 큰 -2 라 반영하지 못한다 · 기간 밖 202801.
ADVANCE_ROWS = pd.DataFrame(
    {"생산계획년월": [202612, 202701, 202702, 202801], "선행 물량": [3.0, -1.5, -2.0, 4.0]}
)


def _home_advance_frames() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """HOME 이 「선행 B/O」를 켰을 때 `Capa LOB 현황` 이 쓰는 프레임(`app_pages/home.py` 차례 —
    선행 전 B/N 은 선행 전 확보율로 따로 매긴다)."""
    ratio = build_advance_load_ratio(_density(), ADVANCE_ROWS)
    density = apply_advance_to_density(_density(), ratio)
    wafer = apply_advance_to_wafer(_wafer(), ratio)
    securement = apply_advance_to_securement(_securement(), ratio, processes=ADVANCE_PROCESSES)
    bottlenecks = build_monthly_bottlenecks_from_ranking(
        build_monthly_bottleneck_ranking(securement, INCLUDED)
    )
    lob_summary = build_production_lob_summary(density, wafer, bottlenecks)
    baseline = build_production_lob_summary(
        _density(),
        _wafer(),
        build_monthly_bottlenecks_from_ranking(
            build_monthly_bottleneck_ranking(_securement(), INCLUDED)
        ),
    )
    return lob_summary, baseline, bottlenecks, build_bottleneck_capacity(density, bottlenecks)


def _advance_summary(processes: tuple[str, ...] = ADVANCE_PROCESSES) -> Any:
    return build_advance_summary(
        months=MONTHS,
        monthly_density=_density(),
        monthly_wafer=_wafer(),
        securement_rate=_securement(),
        included_processes=INCLUDED,
        advance_rows=ADVANCE_ROWS,
        advance_processes=processes,
        thresholds=THRESHOLDS,
    )


def test_advance_values_come_from_the_same_functions_as_home() -> None:
    """같은 달·같은 입력에서 HOME 「선행 B/O」의 Density·Wafer·B/N 공정 · 확보율·증감 글자와
    같다."""
    base = _summary()
    advance = _advance_summary()
    lob_summary, baseline, bottlenecks, capacity = _home_advance_frames()

    assert list(advance.density) == pytest.approx(list(lob_summary["부하량"]))
    assert list(advance.wafer) == pytest.approx(list(lob_summary["Wafer 부하량"]))
    # B/N 확보율은 HOME 막대 글과 같은 LOB 확보율(그 달 B/N Capa ÷ 선행 반영 계획)이다.
    rates = [month.rate if month else None for month in advance.bottlenecks]
    assert rates == pytest.approx(list(capacity["확보율"]))
    assert rates == pytest.approx(list(lob_summary["확보율"]))
    # 변동률은 FRONT 공정(P-B)에만 곱해 B/N 이 바뀔 수 있다 — 26.12 는 P-A(그대로 100%) 대신 P-B
    # (112% × 14.8/17.8)가 B/N 이 된다. 27.01 은 P-B 가 올라 B/N 이 P-A 그대로다.
    assert [m.process for m in advance.bottlenecks if m] == list(bottlenecks["공정"])
    assert [m.process if m else None for m in base.bottlenecks] == ["P-A"] * 5 + ["P-B"]
    assert [m.process if m else None for m in advance.bottlenecks] == [
        "P-A",
        "P-A",
        "P-B",
        "P-A",
        "P-A",
        "P-B",
    ]
    # 증감 글자는 HOME 이 값 위에 적는 것과 같은 함수·형식이다.
    home_density = plan_gap_texts(lob_summary, baseline, "부하량", DENSITY_GAP_FORMAT)
    home_wafer = plan_gap_texts(
        lob_summary, baseline, "Wafer 부하량", WAFER_GAP_FORMAT, scale=WAFER_GAP_SCALE
    )
    assert list(advance.density_delta) == home_density
    assert list(advance.wafer_delta) == home_wafer
    assert advance.density_delta[2] == "+3.00" and advance.density_delta[3] == "-1.50"
    # B/N 막대 안 증감은 HOME 과 같은 글자(`bottleneck_rate_deltas` — 선행 전 B/N 과의 차이라 공정이
    # 바뀐 달도 끈 때와 켠 때의 차이다). FRONT 밖 공정(P-A)이 B/N 인 27.01 도 계획이 줄어든 만큼
    # 확보율이 오른다(101% × 14.33/12.83 ≈ 113% — 순위는 그대로).
    assert list(advance.rate_delta) == bottleneck_rate_deltas(capacity, baseline)
    third = base.bottlenecks[2]
    assert third is not None and advance.bottlenecks[2] is not None
    expected = f"{(advance.bottlenecks[2].rate - third.rate) * 100:+.0f}%"
    assert advance.rate_delta[2] == expected and advance.rate_delta[0] == ""
    fourth = advance.bottlenecks[3]
    assert fourth is not None and fourth.rate == pytest.approx(1.01 * 14.33 / 12.83)
    assert advance.rate_delta[3] == "+12%"
    # 계획이 0 이하가 되는 달은 반영하지 못한다(HOME 경고와 같은 규칙). 기간 밖 입력은 보지 않는다.
    assert advance.applied == (202612, 202701)
    assert advance.unapplied == (202702,)


def test_the_advance_payload_judges_each_month_and_keeps_the_summary_shape() -> None:
    base = _summary()
    advance = build_advance_summary(
        months=MONTHS,
        monthly_density=_density(),
        monthly_wafer=_wafer(),
        securement_rate=_securement(),
        included_processes=INCLUDED,
        advance_rows=ADVANCE_ROWS,
        advance_processes=ADVANCE_PROCESSES,
        thresholds=THRESHOLDS,
    )
    payload = intro_summary.advance_payload(
        MONTHS, advance, thresholds=THRESHOLDS, process_label=lambda process: process
    )
    plain = intro_summary.summary_payload(
        base,
        release_name="공식 v1",
        scenario_name="DEMO",
        thresholds=THRESHOLDS,
        process_label=lambda process: process,
    )

    assert payload["available"] is True
    assert json.loads(json.dumps(payload)) == payload
    # 요약과 같은 반올림·같은 모양이라 JS 가 달마다 그 사이를 잇는다.
    assert len(payload["density"]) == len(plain["density"]) == len(MONTHS)
    assert set(payload["bn"][2]) == set(plain["bn"][2])
    assert payload["density"][2] == pytest.approx(round(14.8 + 3.0, 2))
    assert payload["bn"][2]["status"] == THRESHOLDS.status(advance.bottlenecks[2].rate, 202612)  # type: ignore[union-attr]
    assert payload["unapplied"] == ["27.02"]


def test_turning_the_advance_on_recounts_the_bottleneck_units_with_the_advanced_demand() -> None:
    """선행 B/O 를 켠 Summary 는 소요 · 가용 · 부족 대수를 선행 반영 소요대수로 다시 센다 — 켠
    뒤에만 「부족」 이 된 달도 막대 판정과 같은 「부족 n대」 다(HOME 은 대수를 바꾸지 않는다).

    합성: FRONT 공정 DEMO-F1 가용 40 · 소요 36(111% 확보) 인 달에 계획 10 → 12.5(변동률 0.8)라
    확보율 89%(부족), 선행 반영 소요 45 대."""
    months = [202610, 202611]
    labels = [month_label(month) for month in months]
    density = pd.DataFrame({"생산계획년월": months, "년월": labels, "부하량": [10.0, 10.0]})
    wafer = pd.DataFrame(
        {"생산계획년월": months, "년월": labels, "Wafer 부하량": [100000.0, 100000.0]}
    )
    securement = pd.DataFrame(
        [
            (202610, "DEMO-F1", 40.0 / 36.0, 40.0, 36.0),
            (202610, "DEMO-P1", 50.0 / 40.0, 50.0, 40.0),
            (202611, "DEMO-F1", 40.0 / 36.0, 40.0, 36.0),
            (202611, "DEMO-P1", 50.0 / 40.0, 50.0, 40.0),
        ],
        columns=["생산계획년월", "공정", "확보율", "가용대수", "소요대수"],
    )
    rows = pd.DataFrame({"생산계획년월": [202610], "선행 물량": [2.5]})
    included = ["DEMO-F1", "DEMO-P1"]
    base = build_official_summary(
        months=months,
        monthly_density=density,
        monthly_wafer=wafer,
        securement_rate=securement,
        product_volume=_volume().iloc[:0],
        slot_volume=_volume().iloc[:0],
        display_order=None,
        included_processes=included,
        thresholds=THRESHOLDS,
    )
    advance = build_advance_summary(
        months=months,
        monthly_density=density,
        monthly_wafer=wafer,
        securement_rate=securement,
        included_processes=included,
        advance_rows=rows,
        advance_processes=("DEMO-F1",),
        thresholds=THRESHOLDS,
    )

    before, after = base.bottlenecks[0], advance.bottlenecks[0]
    assert before is not None and after is not None
    assert THRESHOLDS.status(before.rate, 202610) == "secure" and before.short_units == 0
    assert after.process == "DEMO-F1" and after.rate == pytest.approx(40.0 / 45.0)
    assert THRESHOLDS.status(after.rate, 202610) == "shortage"
    # 소요는 선행 반영(36 ÷ 0.8 = 45), 가용은 그대로, 부족 대수는 같은 식(경고 기준까지)으로
    # 다시 센다.
    assert after.required == pytest.approx(45.0) and after.available == 40.0
    assert after.short_units == warning_need_units(45.0, 40.0, THRESHOLDS.warning_for(202610))
    assert after.short_units is not None and after.short_units > 0
    # 선행이 걸리지 않은 달은 대수도 그대로다.
    assert advance.bottlenecks[1] == base.bottlenecks[1]
    payload = intro_summary.advance_payload(
        months, advance, thresholds=THRESHOLDS, process_label=str
    )
    assert payload["bn"][0]["need"] == 45.0 and payload["bn"][0]["have"] == 40.0
    assert payload["bn"][0]["short"] == after.short_units
    assert payload["bn"][0]["status"] == "shortage"
    # 라인 그룹에 FRONT 공정이 없으면 B/N 순위는 그대로지만, B/N 확보율 · 대수는 늘어난 계획을
    # 따른다(LOB 확보율 = B/N Capa ÷ 선행 반영 계획 — 이 달은 B/N 이 같은 공정이라 FRONT 일 때와
    # 같다).
    untouched = build_advance_summary(
        months=months,
        monthly_density=density,
        monthly_wafer=wafer,
        securement_rate=securement,
        included_processes=included,
        advance_rows=rows,
        advance_processes=(),
        thresholds=THRESHOLDS,
    )
    assert [month.process if month else None for month in untouched.bottlenecks] == [
        month.process if month else None for month in base.bottlenecks
    ]
    assert untouched.bottlenecks == advance.bottlenecks


def test_unapplied_advance_months_match_the_home_warning_when_a_month_has_no_load() -> None:
    """부하량 0 인 달에 선행을 넣지 않았으면 HOME 경고와 Summary 어느 쪽도 그 달을 적지 않는다."""
    density = _density()
    density.loc[density["생산계획년월"].eq(202610), "부하량"] = 0.0
    rows = pd.DataFrame({"생산계획년월": [202612, 202702], "선행 물량": [3.0, -2.0]})

    advance = build_advance_summary(
        months=MONTHS,
        monthly_density=density,
        monthly_wafer=_wafer(),
        securement_rate=_securement(),
        included_processes=INCLUDED,
        advance_rows=rows,
        advance_processes=ADVANCE_PROCESSES,
        thresholds=THRESHOLDS,
    )
    home_warning = unapplicable_advance_months(build_advance_load_ratio(density, rows))

    assert home_warning == [202702]
    assert list(advance.unapplied) == home_warning


def test_advance_without_an_applied_month_is_off_with_a_reason() -> None:
    for rows, reason in (
        (
            pd.DataFrame({"생산계획년월": [202801], "선행 물량": [1.0]}),
            intro_summary.ADVANCE_OFF_EMPTY,
        ),
        (
            pd.DataFrame({"생산계획년월": [202702], "선행 물량": [-5.0]}),
            intro_summary.ADVANCE_OFF_UNAPPLICABLE,
        ),
    ):
        advance = build_advance_summary(
            months=MONTHS,
            monthly_density=_density(),
            monthly_wafer=_wafer(),
            securement_rate=_securement(),
            included_processes=INCLUDED,
            advance_rows=rows,
            advance_processes=ADVANCE_PROCESSES,
            thresholds=THRESHOLDS,
        )
        payload = intro_summary.advance_payload(
            MONTHS, advance, thresholds=THRESHOLDS, process_label=str
        )
        assert payload == {"available": False, "reason": reason}


def _comparison_frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    # 202703 은 비교 시나리오에 없다. 202611 은 같은 값이라 GAP 을 적지 않는다.
    months = MONTHS[:5]
    density = pd.DataFrame(
        {
            "생산계획년월": months,
            "년월": [month_label(month) for month in months],
            "부하량": [14.0, 15.24, 15.8, 14.33 - 1e-4, 1.5],
        }
    )
    wafer = pd.DataFrame(
        {
            "생산계획년월": months,
            "년월": [month_label(month) for month in months],
            "Wafer 부하량": [200000.0, 215030, 219000, 202000, 9000],
        }
    )
    return density, wafer


def test_gap_is_the_raw_plan_minus_the_comparison_like_home() -> None:
    """HOME 은 GAP 을 선행 **전** 요약에서 잰다(`build_lob_summary_figures` 의 `raw_summary`)."""
    comparison_density, comparison_wafer = _comparison_frames()
    comparison = build_comparison_summary(
        months=MONTHS,
        monthly_density=_density(),
        monthly_wafer=_wafer(),
        comparison_density=comparison_density,
        comparison_wafer=comparison_wafer,
    )
    # HOME 의 같은 계산: 월 축 라벨로 맞춘 원 요약과 비교 표의 차이.
    raw = build_production_lob_summary(
        _density(),
        _wafer(),
        pd.DataFrame({"생산계획년월": MONTHS, "확보율": [1.0] * len(MONTHS)}),
    ).set_index("년월")
    aligned_density = comparison_density.set_index("년월").reindex(LABELS)
    aligned_wafer = comparison_wafer.set_index("년월").reindex(LABELS)
    home_density = plan_gap_texts(raw, aligned_density, "부하량", DENSITY_GAP_FORMAT)
    home_wafer = plan_gap_texts(
        raw, aligned_wafer, "Wafer 부하량", WAFER_GAP_FORMAT, scale=WAFER_GAP_SCALE
    )

    assert list(comparison.density_gap) == home_density
    assert list(comparison.wafer_gap) == home_wafer
    assert comparison.density_gap[0] == "+0.97" and comparison.density_gap[2] == "-1.00"
    # 0 으로 보이는 차이(1e-4 억Gb, 30 매)와 비교 쪽에 없는 달은 적지 않는다.
    assert comparison.density_gap[3] == "" and comparison.wafer_gap[1] == ""
    assert comparison.density[-1] is None and comparison.density_gap[-1] == ""
    payload = intro_summary.comparison_payload(comparison, name="DEMO r3")
    assert payload["available"] is True and payload["name"] == "DEMO r3"
    assert payload["wafer"][0] == pytest.approx(200.0)


def test_gap_without_any_comparison_month_is_off() -> None:
    empty = pd.DataFrame({"생산계획년월": [202801], "년월": ["28.01"], "부하량": [1.0]})
    empty_wafer = empty.rename(columns={"부하량": "Wafer 부하량"})
    comparison = build_comparison_summary(
        months=MONTHS,
        monthly_density=_density(),
        monthly_wafer=_wafer(),
        comparison_density=empty,
        comparison_wafer=empty_wafer,
    )
    assert not comparison.covered
    assert intro_summary.comparison_payload(comparison, name="x") == {
        "available": False,
        "reason": intro_summary.COMPARISON_OFF_UNCOVERED,
    }


def test_shipment_notes_are_home_corner_notes() -> None:
    rows = pd.DataFrame(
        {"생산계획년월": [202611, 202701, 202702, 202801], "선행 입고": [1.234, 0.04, -0.5, 9.0]}
    )
    notes = [text for text, _hover in advance_shipment_notes(rows, LABELS)]
    payload = intro_summary.shipment_payload(notes)

    assert payload == {"available": True, "notes": ["", "+1.2", "", "", "-0.5", ""]}
    # 0 으로 보이는 값(`+0.0`)만 남았거나 기간에 입력이 없으면 끈다.
    only_zero = pd.DataFrame({"생산계획년월": [202701], "선행 입고": [0.04]})
    assert intro_summary.shipment_payload(
        [text for text, _hover in advance_shipment_notes(only_zero, LABELS)]
    ) == {"available": False, "reason": intro_summary.SHIPMENT_OFF_EMPTY}


def test_gap_text_rules_are_shared_with_home() -> None:
    """HOME `home_lob_figures` 와 Summary 가 같은 형식·숨김 규칙을 쓴다(같은 모듈)."""
    from capa_simulation.components import home_lob_figures

    assert vars(home_lob_figures)["plan_gap_texts"] is plan_gap_texts
    assert vars(home_lob_figures)["GAP_EPSILON"] is GAP_EPSILON
    assert format_gap(0.004, DENSITY_GAP_FORMAT) == ""
    assert format_gap(-0.006, DENSITY_GAP_FORMAT) == "-0.01"
    assert format_gap(40.0, WAFER_GAP_FORMAT, scale=WAFER_GAP_SCALE) == ""
    assert format_gap(60.0, WAFER_GAP_FORMAT, scale=WAFER_GAP_SCALE) == "+0.1K"
    assert format_gap(None, DENSITY_GAP_FORMAT) == ""
    assert visible_gap("-0.00") == ""


# --------------------------------------------------------------- 비교 대상 확인과 비활성 까닭


class _Repo:
    def __init__(self, revisions: list[str], *, fail: Exception | None = None) -> None:
        self.revisions = revisions
        self.fail = fail
        self.calls = 0

    def list_revisions(self, scenario_id: str) -> list[SimpleNamespace]:
        self.calls += 1
        if self.fail is not None:
            raise self.fail
        return [
            SimpleNamespace(revision_id=revision, revision_no=index + 1)
            for index, revision in enumerate(self.revisions)
        ]

    def list_scenarios(self, *, include_archived: bool = False) -> list[SimpleNamespace]:
        return [SimpleNamespace(scenario_id="S-CMP", scenario_name="DEMO 비교")]


def _profile(scenario_id: str | None, revision_id: str | None) -> SimpleNamespace:
    return SimpleNamespace(version=3, scenario_id=scenario_id, revision_id=revision_id)


def _part(monkeypatch: pytest.MonkeyPatch, repo: _Repo, profile: SimpleNamespace) -> dict[str, Any]:
    monkeypatch.setattr(intro_summary, "get_scenario_repository", lambda path: repo)
    release = SimpleNamespace(revision_id="R-OFFICIAL")
    return intro_summary.comparison_part(
        "db",
        release,  # type: ignore[arg-type]
        profile,  # type: ignore[arg-type]
        months=MONTHS,
        monthly_density=_density(),
        monthly_wafer=_wafer(),
        load_plan=lambda revision_id: _comparison_frames(),
    )


def test_gap_is_off_when_there_is_nothing_to_compare(monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _Repo(["R-1", "R-2"])
    cases = {
        intro_summary.COMPARISON_OFF_NONE: _profile(None, None),
        intro_summary.COMPARISON_OFF_SELF: _profile("S-CMP", "R-OFFICIAL"),
        intro_summary.COMPARISON_OFF_MISSING: _profile("S-CMP", "R-GONE"),
    }
    for reason, profile in cases.items():
        assert _part(monkeypatch, repo, profile) == {"available": False, "reason": reason}
    # 비교 대상이 없거나 공식버전 자신이면 DB 를 보지 않는다.
    assert repo.calls == 1
    ready = _part(monkeypatch, repo, _profile("S-CMP", "R-2"))
    assert ready["available"] is True and ready["name"] == "DEMO 비교 r2"


class _VanishingRepo(_Repo):
    """처음 확인할 때는 리비전이 있고, 그 뒤 다시 보면 다른 세션이 지워 없다."""

    def list_revisions(self, scenario_id: str) -> list[SimpleNamespace]:
        listed = super().list_revisions(scenario_id)
        self.revisions = []
        return listed


def test_a_comparison_revision_deleted_before_its_plan_is_read_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """확인과 계획 읽기 사이에 지운 리비전은 처음부터 없던 리비전과 같은 까닭으로 GAP 만 끈다.

    계획 읽기는 지운 리비전에서 `KeyError` 를 낸다(빈 계획이 아니다). 일시적 실패가 아니라 서버에
    남아도 되지만, 「만들지 못함」 이 아니라 「찾을 수 없음」 이어야 다시 고르라는 안내가 맞다.
    리비전이 그대로 있는데 난 `KeyError`(데이터 모양 오류)는 그 토글의 「만들지 못함」 으로 남는다.
    """

    def read_deleted(revision_id: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        raise KeyError(f"리비전을 찾을 수 없습니다: {revision_id}")

    def build(repo: _Repo) -> dict[str, Any]:
        monkeypatch.setattr(intro_summary, "get_scenario_repository", lambda path: repo)
        return intro_summary._guarded(
            "GAP",
            lambda: intro_summary.comparison_part(
                "db",
                SimpleNamespace(revision_id="R-OFFICIAL"),  # type: ignore[arg-type]
                _profile("S-CMP", "R-1"),  # type: ignore[arg-type]
                months=MONTHS,
                monthly_density=_density(),
                monthly_wafer=_wafer(),
                load_plan=read_deleted,
            ),
        )

    assert build(_VanishingRepo(["R-1"])) == {
        "available": False,
        "reason": intro_summary.COMPARISON_OFF_MISSING,
    }
    kept = build(_Repo(["R-1"]))
    assert kept["available"] is False
    assert kept["reason"].startswith("GAP 값을 만들지 못했습니다: KeyError")


def test_a_db_failure_while_checking_the_comparison_is_not_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """DB 잠금으로 GAP 을 끈 결과가 서버 캐시에 남으면 다음 확인 때도 GAP 이 꺼져 있다 — 올린다."""
    repo = _Repo([], fail=duckdb.IOException("잠김"))
    with pytest.raises(duckdb.IOException):
        intro_summary._guarded("GAP", lambda: _part(monkeypatch, repo, _profile("S-CMP", "R-1")))


def test_a_data_error_turns_off_only_that_toggle() -> None:
    def broken() -> dict[str, Any]:
        raise ValueError("선행 물량 모양")

    payload = intro_summary._guarded("선행 B/O", broken)
    assert payload["available"] is False
    assert payload["reason"].startswith("선행 B/O 값을 만들지 못했습니다: ValueError")


# --------------------------------------------------------------- Wafer 글자와 요약 배선


@pytest.mark.parametrize(
    ("wafer", "expected"),
    [(148460.0, 148), (148500.0, 148), (148501.0, 149), (149500.0, 150), (499.0, 0), (None, None)],
)
def test_wafer_is_sent_as_the_integer_home_writes(
    wafer: float | None, expected: int | None
) -> None:
    """Wafer 는 HOME 칸 글자(`{:,.0f}K`)와 같은 정수로 보낸다 — 소수 한 자리로 보내고 브라우저가
    다시 반올림하면 148,460매가 HOME 「148K」, 요약 「149K」가 됐다(두 번 반올림)."""
    assert intro_summary._wafer_payload([wafer]) == [expected]
    if wafer is not None and expected is not None:
        assert f"{wafer / 1_000:,.0f}K" == f"{expected:,}K"


class _Release(SimpleNamespace):
    pass


def _wired(
    monkeypatch: pytest.MonkeyPatch,
    past: Any = None,
    route_exceptions: RouteLoadDeclaration = NO_ROUTE_LOAD_EXCEPTIONS,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """`_build` 를 가짜 HOME 계산에 물린다. EDP 를 포함한 계획은 일부러 다른 값(+100)이다.

    계획 원천은 26.10 ~ 27.04 일곱 달이고 프리셋 시작월(26.01)은 요약의 달을 자르지 않는다 — 요약은
    HOME 기본 조회기간과 같은 범위(모든 달)를 낸다(2026-11-02 사용자 요청(검수표) home-02)."""
    seen: dict[str, Any] = {}
    plan = pd.DataFrame({"생산계획년월": MONTHS + [202704]})
    snapshot = SimpleNamespace(
        tables={"RQ_PKG_PLAN": plan, "RQ_DISPLAY_ORDER": None},
        preset=SimpleNamespace(start_month=202601, included_processes=INCLUDED),
    )
    with_edp = _density().assign(부하량=_density()["부하량"] + 100)
    wafer_with_edp = _wafer().assign(**{"Wafer 부하량": _wafer()["Wafer 부하량"] + 100_000})

    def cache_key(**kwargs: Any) -> tuple[Any, ...]:
        seen["key"] = kwargs
        return ("home", kwargs["start_month"], kwargs["end_month"])

    monkeypatch.setattr(intro_summary, "load_scenario_snapshot", lambda path, rev: snapshot)
    monkeypatch.setattr(intro_summary, "reference_version_for_revision", lambda rev: 7)
    monkeypatch.setattr(intro_summary, "build_home_simulation_cache_key", cache_key)
    monkeypatch.setattr(
        intro_summary,
        "get_home_simulation",
        lambda **kwargs: (with_edp, None, wafer_with_edp, _securement(), None, _volume()),
    )
    monkeypatch.setattr(
        intro_summary,
        "get_home_lob_without_edp",
        lambda **kwargs: (_density(), None, _wafer(), _volume()),
    )
    monkeypatch.setattr(
        intro_summary, "get_process_labels", lambda: SimpleNamespace(format_func=lambda: str)
    )
    release = _Release(
        revision_id="R-OFFICIAL",
        release_name="공식 v1",
        scenario_name="DEMO",
        official_release_id="O",
    )
    payload = intro_summary._build(
        "db",
        release,  # type: ignore[arg-type]
        THRESHOLDS,
        past,
        route_exceptions=route_exceptions,
    )
    return payload, seen


ALL_MONTHS = [*MONTHS, 202704]


def test_past_months_widen_the_summary_like_the_default_home(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """과거 구간은 HOME 기본(켬)처럼 요약의 달을 앞으로 넓힌다 — 계산 키의 달도 HOME 기본 조회기간과
    같은 범위(26.08 ~ 27.04)다. 과거 달의 Density·Wafer 는 월별 실적, B/N 은 과거 확보율이고 그 달을
    `past` 로 적는다. 빈 달(26.09 — 과거 입력이 없다)도 칸으로 둔다."""
    past = SimpleNamespace(
        version=3,
        monthly=pd.DataFrame(
            {"생산계획년월": [202608], "Density": [8.5], "Wafer Total": [120000.0]}
        ),
        securement=pd.DataFrame({"생산계획년월": [202608], "공정": ["P-A"], "확보율": [1.2]}),
    )
    payload, seen = _wired(monkeypatch, past)
    assert (seen["key"]["start_month"], seen["key"]["end_month"]) == (202608, 202704)
    assert payload["months"][:3] == ["26.08", "26.09", "26.10"]
    assert payload["past"][:3] == [True, False, False]
    assert payload["density"][:3] == [8.5, None, pytest.approx(14.97)]
    assert payload["wafer"][0] == 120
    assert payload["bn"][0]["process"] == "P-A" and payload["bn"][0]["short"] is None
    assert payload["bn"][1] is None
    context = payload[intro_summary._CONTEXT]
    assert context["months"][0] == 202608 and len(context["months"]) == 9


def test_the_summary_folds_the_declaration_it_was_given_into_the_home_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """요약 계산은 받은 부하 예외 선언 판을 HOME 계산 키 빌더에 그대로 넘긴다 — 공식 시나리오를 연
    HOME 과 같은 판으로 접혀 칸을 나눈다(선언을 읽어 넘기지 않으면 공식버전 확보율이 선언 전 값으로
    남는다)."""
    declaration = {"DEMO-P1": BUFFER_X_CORE_CHIP}
    _, plain = _wired(monkeypatch)
    _, declared = _wired(monkeypatch, route_exceptions=declaration)
    assert dict(plain["key"]["route_exceptions"]) == {}
    assert dict(declared["key"]["route_exceptions"]) == declaration


def test_the_summary_and_its_parts_use_the_edp_free_plan_of_every_month(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """요약·선행 B/O·GAP 은 HOME 토글 기본값(EDP 제외)의 계획과 요약의 모든 달 키를 쓴다 — EDP 를
    포함한 프레임이 들어가면 값이 100 만큼 어긋나 실패한다."""
    payload, seen = _wired(monkeypatch)
    context = payload[intro_summary._CONTEXT]
    assert payload["density"][0] == pytest.approx(14.97)
    assert payload["months"] == [month_label(month) for month in ALL_MONTHS]
    assert payload["count"] == 7 and payload["window"] == 6
    assert seen["key"]["start_month"] == MONTHS[0] and seen["key"]["end_month"] == ALL_MONTHS[-1]
    assert context["months"] == ALL_MONTHS
    assert context["home_key"] == ("home", MONTHS[0], ALL_MONTHS[-1])
    # 선행 B/O 는 프로필의 행으로, 같은 EDP 제외 계획에 건다.
    advance = intro_summary._advance_part(
        context,
        SimpleNamespace(rows=ADVANCE_ROWS),  # type: ignore[arg-type]
        THRESHOLDS,
        str,
        advance_processes=ADVANCE_PROCESSES,
    )
    assert advance["density"][2] == pytest.approx(round(14.8 + 3.0, 2))
    # GAP 은 같은 키·EDP 제외로 비교 계획을 환산한다.
    calls: list[dict[str, Any]] = []

    def comparison_plan(**kwargs: Any) -> tuple[pd.DataFrame, pd.DataFrame, None]:
        calls.append(kwargs)
        density, wafer = _comparison_frames()
        return density, wafer, None

    monkeypatch.setattr(intro_summary, "get_home_comparison_plan", comparison_plan)
    monkeypatch.setattr(intro_summary, "load_scenario_plan", lambda path, rev: pd.DataFrame())
    monkeypatch.setattr(intro_summary, "get_scenario_repository", lambda path: _Repo(["R-1"]))
    gap = intro_summary._comparison_part(
        "db",
        _Release(revision_id="R-OFFICIAL"),  # type: ignore[arg-type]
        _profile("S-CMP", "R-1"),  # type: ignore[arg-type]
        context,
    )
    assert calls[0]["include_edp"] is False
    assert calls[0]["cache_key"] == context["home_key"]
    assert calls[0]["comparison_revision_id"] == "R-1"
    assert gap["density_gap"][0] == "+0.97"
