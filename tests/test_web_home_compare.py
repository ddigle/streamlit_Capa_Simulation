# Purpose: HOME 견주기 개편(한쪽 줄 · 표 위 보기 셋 · 거르기 · 눕힌 Top 5)을 새 서버에서 고정한다.

"""HOME 견주기 개편의 서버 몫(개편 1차 home-compare — views-13 · views-11 · views-12 · views-33).

장면은 `test_web_home_scenes` 와 같은 빈 저장소(첫 요청이 내장 시드를 공식버전으로 세움)이고,
비교 대상은 같은 시나리오의 새 리비전(계획만 바꿈)이다. 지금 앱 그림 함수는 기본값이 지금 꼴인
새 인자로만 켜지므로(지킴 예외 — 더하기만), 끈 판이 지금과 같은지는 그 함수 시험
(`test_plan_detail_one_side_rows`)이 본다.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import test_web_home_scenes as scenes
from test_web_home_scenes import Scene, _bootstrapped, _view

from capa_simulation.api import home_view

# 장면 고정물(빈 저장소 · 새 서버)은 HOME 장면 시험의 것을 그대로 쓴다.
scene = scenes.scene


def _comparison_revision(
    scene: Scene, *, factor: float = 0.5, drop_product: str | None = None
) -> list[str]:
    """활성 공식버전과 같은 시나리오의 새 리비전 — 계획 수량에 `factor` 를 곱하고, `drop_product` 를
    주면 그 제품 줄을 뺀다(그 제품은 현재에만 있는 줄이 된다)."""
    from capa_simulation.persistence.cache import load_scenario_snapshot
    from capa_simulation.persistence.repository import REVISION_TABLES, DuckDBScenarioRepository

    repository = DuckDBScenarioRepository(scene.database)
    official = repository.latest_official_release()
    assert official is not None
    base = load_scenario_snapshot(str(scene.database), official.revision_id)
    tables = {name: base.tables[name] for name in REVISION_TABLES if name in base.tables}
    plan = tables["RQ_PKG_PLAN"].copy()
    plan["생산수량"] = pd.to_numeric(plan["생산수량"], errors="coerce") * factor
    if drop_product is not None:
        plan = plan.loc[plan["제품정보"].astype(str) != drop_product].reset_index(drop=True)
    tables["RQ_PKG_PLAN"] = plan
    saved = repository.save_revision(
        official.scenario_id, tables, base.preset, revision_name="비교"
    )
    return [str(official.scenario_id), str(saved.revision.revision_id)]


def _first_product(scene: Scene) -> str:
    from capa_simulation.persistence.cache import load_scenario_snapshot
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    official = DuckDBScenarioRepository(scene.database).latest_official_release()
    assert official is not None
    plan = load_scenario_snapshot(str(scene.database), official.revision_id).tables["RQ_PKG_PLAN"]
    return str(plan["제품정보"].astype(str).iloc[0])


def _annotations(blocks: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return list(blocks[f"home/{name}"]["layout"].get("annotations") or [])


def _pills(blocks: dict[str, Any]) -> list[str]:
    return [
        str(item["text"])
        for item in _annotations(blocks, "plan_detail.labels")
        if item.get("bordercolor") is not None
    ]


def _plan_gaps(blocks: dict[str, Any]) -> list[str]:
    return [
        str(item.get("text", ""))
        for item in _annotations(blocks, "plan_detail.months")
        if str(item.get("text", "")).startswith(("+", "-"))
    ]


# --------------------------------------------------------------------------- views-13 한쪽 줄
def test_a_product_only_in_the_current_plan_gets_the_current_only_pill(scene: Scene) -> None:
    """현재에만 있는 제품 줄 곁에 「현재만」 알약 — 차이 칸은 지금처럼 없는 쪽을 0 으로(+n K)."""
    _bootstrapped(scene)
    product = _first_product(scene)
    pair = _comparison_revision(scene, factor=1.0, drop_product=product)
    blocks = _view(scene.app, cmp=pair, gap=1)["blocks"]
    pills = _pills(blocks)
    assert pills and set(pills) == {"현재만"}, pills
    gaps = _plan_gaps(blocks)
    assert gaps and all(text.startswith("+") for text in gaps), gaps


def test_no_pill_when_both_plans_hold_the_same_rows(scene: Scene) -> None:
    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    blocks = _view(scene.app, cmp=pair, gap=1)["blocks"]
    assert _pills(blocks) == []
    assert _plan_gaps(blocks)


def test_one_side_rows_reads_only_the_compared_months() -> None:
    current = pd.DataFrame(
        {"제품정보": ["A", "B", "C", "D"], "26.01": [5.0, 0, 0, 0], "26.02": [1.0, 2.0, None, 0]}
    )
    comparison = pd.DataFrame({"제품정보": ["A", "B", "C", "D"], "26.02": [1.0, None, 3.0, 0]})
    assert home_view.one_side_rows(current, comparison, {"26.02"}) == (
        None,
        "current",
        "comparison",
        None,
    )
    # 과거 달(26.01)에만 있는 줄은 표지가 없다.
    past_only = pd.DataFrame({"제품정보": ["P"], "26.01": [9.0], "26.02": [None]})
    empty_month: dict[str, Any] = {"26.02": [None]}
    assert home_view.one_side_rows(
        past_only, past_only.iloc[:, :1].assign(**empty_month), {"26.02"}
    ) == (None,)


# --------------------------------------------------------------------------- views-11 표 보기 셋
def _summary(scene: Scene, **params: Any) -> dict[str, Any]:
    from asgi_driver import http
    from test_web_home_scenes import _q
    from xlsx_read import read_workbook

    response = http(scene.app, "GET", f"/api/v1/views/home/summary.xlsx?{_q(**params)}")
    assert response.status == 200, response.body[:300]
    return read_workbook(response.body)


def _lob_gaps(blocks: dict[str, Any]) -> list[str]:
    return [
        str(item.get("text", "")).strip()
        for item in _annotations(blocks, "lob.months")
        if str(item.get("text", "")).strip().startswith(("+", "-"))
    ]


def test_the_card_drops_the_gap_toggle_and_the_titles_carry_the_view_buttons(scene: Scene) -> None:
    blocks = _bootstrapped(scene)
    labels = [item["label"] for item in blocks["home/card.view"]["toggles"]["items"]]
    assert "GAP" not in labels and len(labels) == 6
    views = blocks["home/table_views"]
    assert [option["label"] for option in views["options"]] == ["값", "차이", "% 차이"]
    assert (views["lob"], views["plan"], views["stopped"]) == ("value", "value", False)


def test_the_diff_view_draws_exactly_the_gap_on_figures(scene: Scene) -> None:
    """「차이」 는 지금 GAP 켬 그림 그대로 — 옛 질의 `gap=1`(두 표 차이로 읽음)과 덩이가 같다."""
    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    legacy = _view(scene.app, cmp=pair, gap=1)["blocks"]
    both = _view(scene.app, cmp=pair, lob_view="diff", plan_view="diff")["blocks"]
    for name in ("lob.months", "plan_detail.months", "plan_detail.labels", "dumbbell"):
        assert both[f"home/{name}"] == legacy[f"home/{name}"], name
    assert _lob_gaps(both) and _plan_gaps(both)


def test_each_table_follows_its_own_view(scene: Scene) -> None:
    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    off = _view(scene.app, cmp=pair)["blocks"]
    lob_only = _view(scene.app, cmp=pair, lob_view="diff", plan_view="value")["blocks"]
    assert _lob_gaps(lob_only) and not _plan_gaps(lob_only)
    assert lob_only["home/plan_detail.months"] == off["home/plan_detail.months"]
    # 「시나리오 비교 · 차이 큰 분류」 는 계획 세부수량 보기가 차이 · % 차이일 때만.
    assert "home/dumbbell.label" not in lob_only and "home/dumbbell" not in lob_only
    plan_only = _view(scene.app, cmp=pair, lob_view="value", plan_view="pct")["blocks"]
    assert not _lob_gaps(plan_only)
    assert plan_only["home/lob.months"] == off["home/lob.months"]
    assert "home/dumbbell.label" in plan_only


def test_the_percent_view_writes_two_decimal_signed_percents(scene: Scene) -> None:
    """계획 절반과 견주면 차이 · % 차이 모두 증가 — % 는 (현재 ÷ 비교 − 1) × 100 = +100.00%."""
    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    blocks = _view(scene.app, cmp=pair, lob_view="pct", plan_view="pct")["blocks"]
    plan = _plan_gaps(blocks)
    assert plan and all(text.endswith("%") for text in plan), plan
    assert all(len(text.split(".")[-1]) == 3 for text in plan), plan
    assert "+100.00%" in plan
    lob = _lob_gaps(blocks)
    assert lob and all(text.endswith("%") for text in lob), lob


def test_the_value_view_never_reads_the_comparison_plan(scene: Scene, monkeypatch: Any) -> None:
    from capa_simulation.services import simulation_cache

    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    calls: list[object] = []
    real = simulation_cache.get_home_comparison_plan

    def counted(*args: Any, **kwargs: Any) -> Any:
        calls.append(kwargs.get("comparison_revision_id"))
        return real(*args, **kwargs)

    monkeypatch.setattr(simulation_cache, "get_home_comparison_plan", counted)
    _view(scene.app, cmp=pair, lob_view="value", plan_view="value")
    assert calls == []
    _view(scene.app, cmp=pair, lob_view="value", plan_view="diff")
    assert calls


def test_without_a_comparison_scenario_the_views_lock_with_the_gap_reason(scene: Scene) -> None:
    from capa_simulation.components.home_preference import GAP_LOCKED_HELP

    _bootstrapped(scene)
    blocks = _view(scene.app, cmp=[], lob_view="diff", plan_view="pct")["blocks"]
    views = blocks["home/table_views"]
    assert views["locked"] is True and views["help"] == GAP_LOCKED_HELP
    assert (views["lob"], views["plan"]) == ("value", "value")
    assert not _lob_gaps(blocks) and not _plan_gaps(blocks)


def test_a_bad_view_is_refused() -> None:
    import pytest

    with pytest.raises(home_view.HomeQueryError):
        home_view.parse_query({"lob_view": "gap"})
    assert home_view.parse_query({"gap": "1"}).plan_view == "diff"
    assert home_view.parse_query({"gap": "1", "plan_view": "value"}).plan_view == "value"
    assert home_view.parse_query({}).lob_view == "value"


def test_the_summary_names_the_views_and_its_sheets_follow_them(scene: Scene) -> None:
    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    sheets = _summary(scene, cmp=pair, lob_view="pct", plan_view="value")
    lob = sheets["LOB 요약"]
    heading = {
        lob.cells[(row, 0)].value: lob.cells.get((row, 1)) and lob.cells[(row, 1)].value
        for row in range(1, 12)
        if (row, 0) in lob.cells
    }
    assert heading["차이 보기"] == "Capa LOB 현황 % 차이 · 계획 세부수량 값"
    assert "GAP" not in str(heading["표시 조건"])
    assert "시나리오 비교" not in sheets
    # 화면 글 「+100.00%」 는 칸 값 1.0 · % 숫자 꼴로 적힌다(`_text_value` — 화면 글을 수로).
    gap_rows = [row for row in range(60) if lob.row(row)[1:2] == ["비교 GAP"]]
    assert gap_rows
    assert all(
        "%" in str(lob.cells[(row, column)].number_format)
        for row in gap_rows
        for column in range(2, len(lob.row(row)))
        if (row, column) in lob.cells and lob.cells[(row, column)].value is not None
    )

    percent = _summary(scene, cmp=pair, lob_view="value", plan_view="pct")
    assert percent["시나리오 비교"].row(_header_row(percent["시나리오 비교"]))[-1] == "% 차이"
    plan = percent["계획 세부수량"]
    subs = [row for row in range(80) if "└ 비교 GAP" in plan.row(row)]
    filled = [
        plan.cells[(row, column)]
        for row in subs
        for column in range(len(plan.row(row)))
        if (row, column) in plan.cells and isinstance(plan.cells[(row, column)].value, float)
    ]
    assert filled and all("%" in str(cell.number_format) for cell in filled)


def _header_row(sheet: Any) -> int:
    return next(row for row in range(40) if sheet.row(row)[:1] == ["분류"])


def test_a_comparison_stop_offers_the_view_buttons_above_the_mark(scene: Scene) -> None:
    from test_home_page import _save_plan_with_blank_product_type

    _bootstrapped(scene)
    scenario_id, revision_id = _save_plan_with_blank_product_type(scene.database, publish=False)
    blocks = _view(scene.app, cmp=[scenario_id, revision_id], lob_view="diff", plan_view="diff")[
        "blocks"
    ]
    assert blocks["home/error"]["code"] == "HM-01"
    assert set(blocks["home/error"]) == {"code", "message", "mark", "next", "line"}
    assert blocks["home/table_views"]["stopped"] is True
    again = _view(scene.app, cmp=[scenario_id, revision_id], lob_view="value", plan_view="value")[
        "blocks"
    ]
    assert "home/error" not in again
    assert again["home/table_views"]["stopped"] is False


# --------------------------------------------------------------------------- views-12 거르기
def _eight_rows() -> tuple[pd.DataFrame, pd.DataFrame]:
    """합성 DEMO 8줄 — E · H 는 두 시나리오가 같고, F 는 현재에만(3K), G 는 비교에만(4K), 나머지는
    조금 · 많이 다르다."""
    names = [f"DEMO-PKG-{letter}" for letter in "ABCDEFGH"]
    current = pd.DataFrame(
        {"제품정보": names, "26.01": [120.0, 50.0, 30.0, 10.0, 7.0, 3.0, None, 9.0]}
    )
    comparison = pd.DataFrame(
        {"제품정보": names, "26.01": [100.0, 44.0, 26.0, 9.0, 7.0, None, 4.0, 9.0]}
    )
    return current, comparison


def _query(**params: str) -> home_view.HomeQuery:
    return home_view.parse_query(params)


def test_the_filters_drop_equal_rows_then_small_differences_counting_the_missing_side_as_zero() -> (
    None
):
    current, comparison = _eight_rows()
    months = {"26.01"}
    changed = home_view.plan_filter_mask(current, comparison, months, _query(changed="1"))
    assert sum(changed) == 6
    assert [name for name, keep in zip(current["제품정보"], changed, strict=True) if not keep] == [
        "DEMO-PKG-E",
        "DEMO-PKG-H",
    ]
    both = home_view.plan_filter_mask(
        current, comparison, months, _query(changed="1", over="1", k="3")
    )
    # |차이| > 3K — A(20) · B(6) · C(4) · G(4, 비교에만 — 없는 쪽 0) · F 는 3 이라 빠짐 · D 는 1.
    assert [name for name, keep in zip(current["제품정보"], both, strict=True) if keep] == [
        "DEMO-PKG-A",
        "DEMO-PKG-B",
        "DEMO-PKG-C",
        "DEMO-PKG-G",
    ]
    five = home_view.plan_filter_mask(current, comparison, months, _query(over="1", k="5"))
    assert sum(five) == 2
    assert home_view.plan_filter_mask(current, comparison, months, _query()) == [True] * 8


def test_filter_query_values_are_read_and_bad_ones_refused() -> None:
    import pytest

    q = _query(changed="1", over="1", k="2.5")
    assert (q.changed_only, q.over_on, q.over_k, q.filters_on, q.wants_comparison) == (
        True,
        True,
        2.5,
        True,
        True,
    )
    assert _query().over_k == home_view.FILTER_K_DEFAULT
    for bad in ({"changed": "yes"}, {"k": "-1"}, {"k": "many"}, {"k": "inf"}, {"k": "nan"}):
        with pytest.raises(home_view.HomeQueryError):
            home_view.parse_query(bad)
    assert home_view.filters_text(q) == "바뀐 줄만 · 차이 2.5K 넘는 것만"


def _plan_height(blocks: dict[str, Any]) -> float:
    return float(blocks["home/plan_detail.months"]["layout"]["height"])


def test_changed_only_keeps_just_the_rows_that_moved(scene: Scene) -> None:
    """내장 시드는 조회기간에 계획 줄이 하나 — 같은 계획과 견주면 「바뀐 줄만」 이 그 줄을 숨기고,
    계획 절반과 견주면 남긴다."""
    _bootstrapped(scene)
    same = _comparison_revision(scene, factor=1.0)
    hidden = _view(scene.app, cmp=same, plan_view="diff", changed="1")["blocks"]
    assert hidden["home/plan_detail.empty"]["items"] == [home_view.FILTER_EMPTY_TEXT]
    assert _plan_gaps(hidden) == []
    # 「값」 보기에서도 거른다(비교와 맞대 고름).
    assert "home/plan_detail.empty" in _view(scene.app, cmp=same, changed="1")["blocks"]
    halved = _comparison_revision(scene, factor=0.5)
    full = _view(scene.app, cmp=halved, plan_view="diff")["blocks"]
    kept = _view(scene.app, cmp=halved, plan_view="diff", changed="1")["blocks"]
    assert "home/plan_detail.empty" not in kept
    assert kept["home/plan_detail.months"] == full["home/plan_detail.months"]
    plain = _view(scene.app, cmp=halved, changed="1")["blocks"]
    assert _plan_height(plain) == _plan_height(kept)
    assert _plan_gaps(plain) == []


def test_filters_off_leave_the_plan_detail_as_it_was(scene: Scene) -> None:
    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    plain = _view(scene.app, cmp=pair, plan_view="diff")["blocks"]
    off = _view(scene.app, cmp=pair, plan_view="diff", changed="0", over="0", k="9")["blocks"]
    for name in ("plan_detail.labels", "plan_detail.months", "card.view"):
        if name == "card.view":
            continue
        assert off[f"home/{name}"] == plain[f"home/{name}"], name


def test_an_empty_filter_result_leaves_one_empty_line_in_place_of_the_table(scene: Scene) -> None:
    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    blocks = _view(scene.app, cmp=pair, plan_view="diff", over="1", k="999999")["blocks"]
    empty = blocks["home/plan_detail.empty"]
    assert empty["items"] == [home_view.FILTER_EMPTY_TEXT]
    assert empty["top"] > 0 and empty["height"] > 0
    assert _plan_height(blocks) == empty["top"] + empty["height"]
    card = blocks["home/card.view"]["toggles"]["filters"]
    assert card["over"]["value"] is True and card["over"]["k"] == 999999


def test_the_filters_lock_without_a_comparison_and_in_a_stop(
    scene: Scene, monkeypatch: Any
) -> None:
    from capa_simulation.components.home_preference import GAP_LOCKED_HELP
    from capa_simulation.services import simulation_cache

    _bootstrapped(scene)
    filters = _view(scene.app, cmp=[])["blocks"]["home/card.view"]["toggles"]["filters"]
    assert filters["changed"]["disabled"] and filters["over"]["disabled"]
    assert filters["changed"]["help"] == GAP_LOCKED_HELP
    assert [filters["changed"]["label"], filters["over"]["label"], filters["over"]["unit"]] == [
        "바뀐 줄만",
        "차이",
        "K 넘는 것만",
    ]
    pair = _comparison_revision(scene, factor=0.5)
    open_filters = _view(scene.app, cmp=pair)["blocks"]["home/card.view"]["toggles"]["filters"]
    assert not open_filters["changed"]["disabled"] and open_filters["changed"]["help"] is None

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 계산 오류")

    monkeypatch.setattr(simulation_cache, "get_home_simulation", broken)
    stopped = _view(scene.app, cmp=pair)["blocks"]
    assert stopped["home/error"]["code"] == "HM-01"
    locked = stopped["home/card.view"]["toggles"]["filters"]
    assert (
        locked["changed"]["disabled"]
        and locked["changed"]["help"] == home_view.LINE_CLASS_STOPPED_HELP
    )


def test_the_summary_writes_the_filters_and_the_filtered_rows(scene: Scene) -> None:
    _bootstrapped(scene)
    same = _comparison_revision(scene, factor=1.0)
    sheets = _summary(scene, cmp=same, plan_view="diff", changed="1")
    lob = sheets["LOB 요약"]
    heading = {
        lob.cells[(row, 0)].value: lob.cells.get((row, 1)) and lob.cells[(row, 1)].value
        for row in range(1, 14)
        if (row, 0) in lob.cells
    }
    assert heading["거르기"] == "바뀐 줄만"
    plan = sheets["계획 세부수량"]
    full = _summary(scene, cmp=same, plan_view="diff")["계획 세부수량"]
    assert len([row for row in range(200) if full.row(row)]) > len(
        [row for row in range(200) if plan.row(row)]
    )
    unfiltered = _summary(scene, cmp=same, plan_view="diff")["LOB 요약"]
    assert "거르기" not in {
        unfiltered.cells[(row, 0)].value for row in range(1, 14) if (row, 0) in unfiltered.cells
    }
