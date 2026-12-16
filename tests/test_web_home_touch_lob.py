# Purpose: HOME 생산계획 LOB 덩이 손질(Top 5 100% 선 · 과부족 · 제품 비중 · 범례)을 카드마다 지킨다.

"""HOME 생산계획 LOB 덩이 손질(`api.home_touch` L1 묶음 — 2026-12-13 HOME 차트 개선 보드 답).

장면은 손질 시험 장면(`home_touch_support.home_scene` — 비교 시나리오 · 확보율 보정 두 줄)에
**달 예외 판정 기준** 하나를 더 심는다 — 보정을 심지 않은 첫 계산 달에 확보 115% · 경고 105%(그림
함수의 Top 5 점선이 그 달만 계단을 짓는다). 표본 고유 값(달 · 공정 · 확보율)은 응답에서 읽는다.

- **hc-top5**: Top 5 점선은 고정 100% 선 하나(높이 99.5% — 달 예외 달도 같은 높이) · 달 칸
  구간마다 · 110% 선 없음, 라벨 칸 오른쪽 끝 이름표 「100% ┄」 가 선 높이에 선다. 허용 밖 바뀜
  0(점선 밖 도형 · 주석은 차례까지 그대로).
- **hc-lob-capa**: B/N 막대 풍선의 Capa 는 두 보기 모두 그 달 B/N Capa(계획 × 확보율 — 보정 뒤)다.
  보정으로 오른 달이 있는 막대 trace 의 풍선 글만 바뀌고 막대 높이 · 조각 · 테는 그대로다.
- **hc-lob-da**: 과부족 보기(`lob_chart=gap`)의 B/N 막대 = (확보율 − 1) × 100 · 0 에서, 막대 색 ·
  customdata(이동 정보) · 폭 · 글 · 풍선 Capa 는 확보 현황 막대 그대로, 축 =
  ±(계산 달 최대 차 × 1.35), 꺾은선 없음, 보정 켬에서 증감 조각 · 테가 보정 전 → 후 자리, 범위 밖
  막대 칸은 LOB 칸 안에서 잘림, 0 선 · 이름표 「100%」, 기본 보기는 덩이가 바이트까지 같음, 고르기
  덩이 · 질의 오류, 짧은 막대의 막대 끝 밖 글 자리(고르기 덩이 `texts` — 판정 끔 막이 합침).
- **hc-share-ga**: 도넛 조각 색 · 조각 글 색은 같은 칸의 새 색(두 테마 · 여섯 칸), 「기타」 는
  그대로, 범례 ■ = 그 제품 조각 색, 칠한 조각 글 대비 ≥ 4.5:1, 허용 밖 바뀜 0(조각 색 · 글 색 ·
  범례 색 span 만).
- **hc-share-da**: `home/share.legend` 항목 = 범례 주석(같은 차례 · 온전한 이름 = 도넛 조각 이름),
  칸 상자 = 주석 자리(라벨 칸 200 px)이고 칸끼리 겹치지 않는다, 흐린 색은 그 테마 `BORDER`.
- **hc-head-da**: `home/legend` 경고 · 부족 수 = 계산 달(과거 실적 칸 뺌) LOB 판정 달 수(그 달
  기준 — 기준을 올린 달은 부족), 확보 수 없음, 보정을 켜 막대 판정이 바뀌면 수도 따라가고 과부족
  보기에서도 같다.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any

import pandas as pd
import pytest
from home_touch_support import (
    SHAPES,
    VIEW_PATH,
    HomeScene,
    changed_paths,
    home_blocks,
    home_scene,
    home_specs,
    outside,
    plain_values,
    specs_without,
)

from capa_simulation.api import home_marks, home_touch
from capa_simulation.api.home_touch import Touch, TouchContext
from capa_simulation.design import tokens
from capa_simulation.design.tokens import palette_value
from capa_simulation.services.securement_threshold import judgment_boundary

# 심는 달 예외 판정 기준(비율) — 기본(110 · 100)과 다른 경계(114.5% · 104.5%)라 그림 함수
# 점선이 그 달만 계단을 짓는다.
EXCEPTION_SECURE: float = 1.15
EXCEPTION_WARNING: float = 1.05


@dataclass(frozen=True)
class Seeded:
    """손질 시험 장면 + 달 예외 기준을 심은 달 둘(생산계획년월 수) — `exception_month` 는 Top 5
    점선 계단(확보 115% · 경고 105%), `flipped_month` 는 그 달 LOB B/N 확보율보다 높은 기준(그
    달 LOB 판정이 기본 기준과 갈려 부족). `past_query` 는 첫 계산 달 앞 달 과거 실적을 심은
    조회기간."""

    scene: HomeScene
    exception_month: int
    flipped_month: int
    past_query: str


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Seeded]:
    from home_touch_support import _bottleneck_cells

    from capa_simulation.persistence.cache import (
        clear_global_past_data_cache,
        clear_global_securement_threshold_cache,
    )
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.services.past_data import (
        PAST_DETAIL_COLUMNS,
        PAST_SECUREMENT_COLUMNS,
        empty_past_table,
    )

    with home_scene(tmp_path_factory.mktemp("home-touch-lob")) as scene:
        first = home_blocks(scene.app)
        links = [item["link"] for item in first["home/top5.keys"]["items"]]
        months = sorted({int(link[1]) for link in links})
        adjusted = {month for _, month, _ in scene.adjusted}
        exception, flipped = [month for month in months if month not in adjusted][:2]
        lob_rates = {month: rate for _, month, rate in _bottleneck_cells(first)}
        flip = float(math.ceil(lob_rates[flipped]) + 1)
        repository = DuckDBScenarioRepository(scene.database)
        threshold = repository.load_global_securement_threshold()
        repository.replace_global_securement_threshold(
            threshold.default_secure,
            threshold.default_warning,
            pd.DataFrame(
                {
                    "생산계획년월": [exception, flipped],
                    "확보 기준": [EXCEPTION_SECURE, flip],
                    "경고 기준": [EXCEPTION_WARNING, flip],
                }
            ),
            source="시험",
            expected_version=threshold.version,
        )
        start = months[0]
        past = start - 1 if start % 100 > 1 else start - 89
        process = str(links[0][0])
        repository.replace_global_past_data(
            {
                "월별": pd.DataFrame(
                    {"생산계획년월": [past], "Density": [9.0], "Wafer Total": [120_000.0]}
                ),
                "계획": empty_past_table(PAST_DETAIL_COLUMNS),
                "확보율": pd.DataFrame(
                    [(past, process, 0.5)], columns=list(PAST_SECUREMENT_COLUMNS)
                ),
            },
            source="시험",
        )
        clear_global_securement_threshold_cache()
        clear_global_past_data_cache()
        try:
            yield Seeded(scene, exception, flipped, f"from={past}&to={months[-1]}&past=1")
        finally:
            clear_global_securement_threshold_cache()
            clear_global_past_data_cache()


def _dots(spec: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [shape for shape in spec["layout"].get("shapes") or [] if home_touch._top5_dot(shape)]


def _month_runs(blocks: Mapping[str, Any]) -> list[tuple[int, int]]:
    """응답 월 축에서 이어진 달 칸 구간(연 합계 칸 — 「26년」 꼴 — 에서 끊김)."""
    labels = blocks["home/axis"]["month_labels"]
    runs: list[tuple[int, int]] = []
    for index, label in enumerate(labels):
        if str(label).endswith("년"):
            continue
        if runs and runs[-1][1] == index - 1:
            runs[-1] = (runs[-1][0], index)
        else:
            runs.append((index, index))
    return runs


# --------------------------------------------------------------------------- hc-top5
@pytest.mark.parametrize("shape", SHAPES)
def test_top5_draws_one_fixed_100_line_per_month_run_without_the_110_line(
    seeded: Seeded, shape: str
) -> None:
    """점선은 고정 100%(판정 경계 99.5%) 한 높이뿐이고 달 칸 구간마다 하나 — 연 합계 칸에서
    끊긴다."""
    blocks = home_blocks(seeded.scene.app, seeded.scene.query(shape))
    dots = _dots(blocks["home/lob.months"])
    line = judgment_boundary(home_touch.TOP5_REFERENCE_RATIO)
    assert line == pytest.approx(0.995)
    assert {(dot["y0"], dot["y1"]) for dot in dots} == {(line, line)}
    assert [(dot["x0"] + 0.5, dot["x1"] - 0.5) for dot in dots] == _month_runs(blocks)
    assert all(dot["layer"] == "above" and dot["line"]["width"] == 1 for dot in dots)


def test_the_exception_month_no_longer_steps_the_line(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """심은 달 예외 기준 — 그림 함수는 그 달만 계단(114.5% · 104.5%)을 짓고 손질 뒤에는 그
    달도 99.5% 한 높이다(판정은 막대 색 — 그 달 막대 판정은 그 달 기준 그대로)."""
    query = seeded.scene.query("base")
    before = _dots(specs_without(seeded.scene.app, query, monkeypatch, "hc-top5")["lob.months"])
    after = _dots(home_specs(seeded.scene.app, query)["lob.months"])
    heights = {dot["y0"] for dot in before}
    assert judgment_boundary(EXCEPTION_SECURE) in heights
    assert judgment_boundary(EXCEPTION_WARNING) in heights
    assert judgment_boundary(1.10) in heights
    assert {dot["y0"] for dot in after} == {judgment_boundary(1.0)}
    marks = home_blocks(seeded.scene.app, query)["home/marks"]
    exception_rows = [
        row for row in marks["top5"] if row[-2] and int(row[-2][1]) == seeded.exception_month
    ]
    assert exception_rows, "예외 달 Top 5 칸"


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("shape", SHAPES)
def test_top5_label_sits_on_the_line_at_the_label_column_right_edge(
    seeded: Seeded, shape: str, theme: str
) -> None:
    blocks = home_blocks(seeded.scene.app, seeded.scene.query(shape, theme=theme))
    months, labels = blocks["home/lob.months"], blocks["home/lob.labels"]
    [note] = [
        note
        for note in labels["layout"]["annotations"]
        if note.get("text") == home_touch.TOP5_LABEL_TEXT
    ]
    assert (note["x"], note["xref"], note["xanchor"], note["yanchor"]) == (
        1,
        "paper",
        "right",
        "middle",
    )
    assert note["font"]["size"] == home_touch.LOB_LINE_LABEL_FONT_PX
    # 이름표 종이 y = 월 그림의 선 자리(px)를 라벨 그림(같은 높이 · 여백) 종이 좌표로 — 라벨 그림의
    # y2 축(같은 range · domain)에 선 높이를 둔 자리와 같다.
    line = judgment_boundary(home_touch.TOP5_REFERENCE_RATIO)
    plot = home_marks._Plot.of(months)
    assert plot is not None
    axis = plot.axis("y2")
    assert axis is not None
    px = plot.y(line, axis)
    label_axis = labels["layout"]["yaxis2"]
    low, high = label_axis["domain"]
    expected = low + line / label_axis["range"][1] * (high - low)
    assert note["y"] == pytest.approx(expected, abs=0.01 / plot.plot_height)
    # 남긴 선 높이는 px 둘째 자리까지라 그만큼만 갈린다.
    assert note["y"] == pytest.approx(
        1 - (px - plot.top) / plot.plot_height, abs=0.006 / plot.plot_height
    )


@pytest.mark.parametrize("shape", SHAPES)
def test_top5_changes_only_the_dotted_shapes_and_adds_one_label(
    seeded: Seeded, shape: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """허용 밖 바뀜 0 — 이 카드 줄만 뺀 응답과 견주어 월 그림은 점선 도형만, 라벨 그림은 이름표 주석
    하나만 바뀐다(점선 밖 도형 · 주석은 차례까지 그대로)."""
    query = seeded.scene.query(shape)
    before = specs_without(seeded.scene.app, query, monkeypatch, "hc-top5")
    after = home_specs(seeded.scene.app, query)
    for name in before:
        paths = changed_paths(before[name], after[name])
        allowed = {"lob.months": ["layout.shapes"], "lob.labels": ["layout.annotations"]}
        assert not outside(paths, allowed.get(name, [])), (name, paths)
    months_before, months_after = before["lob.months"], after["lob.months"]
    assert [s for s in months_before["layout"]["shapes"] if not home_touch._top5_dot(s)] == [
        s for s in months_after["layout"]["shapes"] if not home_touch._top5_dot(s)
    ]
    notes_before = before["lob.labels"]["layout"]["annotations"]
    notes_after = after["lob.labels"]["layout"]["annotations"]
    assert notes_after[: len(notes_before)] == notes_before
    assert [note["text"] for note in notes_after[len(notes_before) :]] == [
        home_touch.TOP5_LABEL_TEXT
    ]


def test_no_top5_means_no_line_and_no_label() -> None:
    """Top 5 가 비면(그림 함수도 점선을 긋지 않음) 선 · 이름표 · 남긴 값이 없다 — 새 사전은
    돌려준다."""
    from types import SimpleNamespace

    ctx: Any = SimpleNamespace(
        frames=SimpleNamespace(
            lob=lambda: SimpleNamespace(monthly_top5=pd.DataFrame(), year_totals={})
        ),
        done=SimpleNamespace(
            top5_band_profile=SimpleNamespace(band=(0.5, 2.0)), month_labels=["26.01"]
        ),
        notes={},
        label_width=200,
    )
    spec = {"data": [], "layout": {"shapes": [{"type": "rect"}], "height": 701, "margin": {}}}
    out = home_touch.top5_reference(spec, ctx)
    assert out == spec and out is not spec
    assert "top5.line_px" not in ctx.notes
    labels = {"data": [], "layout": {"annotations": [], "height": 701, "margin": {}}}
    out = home_touch.top5_label(labels, ctx)
    assert out == labels and out is not labels


# --------------------------------------------------------------------------- hc-lob-capa
def _capa_balloons(trace: Mapping[str, Any]) -> list[str]:
    """막대마다 풍선에 서는 Capa 글 — 풍선 꼴이 막대 높이를 읽으면 그 높이, 글을 읽으면 그 글."""
    template = trace["hovertemplate"]
    if "Capa %{hovertext} 억Gb" in template:
        return [str(text) for text in trace["hovertext"]]
    assert "Capa %{y:,.2f} 억Gb" in template
    return [f"{value:,.2f}" for value in plain_values(trace["y"])]


@pytest.mark.parametrize("chart", ["cover", "gap"])
@pytest.mark.parametrize("shape", SHAPES)
def test_the_balloon_capa_is_the_plan_times_the_rate_of_the_same_balloon(
    seeded: Seeded, shape: str, chart: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """풍선의 Capa 와 확보율은 서로 맞는다 — Capa = 그 달 계획 × 확보율 = 표 · 요약 엑셀의 B/N Capa.
    보정으로 오른 달도 보정 뒤 값이다(값 막대 높이는 보정 전에서 끊긴다)."""
    query = seeded.scene.query(shape, lob_chart=chart)
    ctx = _context(seeded.scene.app, query, monkeypatch)
    spec = home_specs(seeded.scene.app, query)["lob.months"]
    frame = ctx.frames.lob().bottleneck_capacity.set_index("년월")
    seen: set[str] = set()
    for index in _roles(spec)["lob_bar"]:
        trace = spec["data"][index]
        for custom, shown in zip(trace["customdata"], _capa_balloons(trace), strict=True):
            row = frame.loc[custom[0]]
            assert shown == f"{row['부하량'] * custom[1]:,.2f}" == f"{row['B/N Capa']:,.2f}"
            seen.add(custom[0])
    assert seen == set(frame.index.astype(str))
    if shape == "execution":
        # 장면의 둘째 달 보정은 올림 — 보정 전 · 뒤 Capa 가 풍선 자릿수에서 갈린다.
        raised = frame[frame["B/N Capa"] > frame["기준 B/N Capa"]]
        assert any(
            f"{row['B/N Capa']:,.2f}" != f"{row['기준 B/N Capa']:,.2f}"
            for _, row in raised.iterrows()
        )


@pytest.mark.parametrize("shape", SHAPES)
def test_only_the_bars_with_a_raised_month_change_their_balloon(
    seeded: Seeded, shape: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """허용 밖 바뀜 0 — 보정으로 오른 달이 있는 막대 trace 의 풍선 글 · 풍선 꼴만 바뀌고, 오른 달이
    없는 그림은 그대로다."""
    query = seeded.scene.query(shape)
    without = specs_without(seeded.scene.app, query, monkeypatch, "hc-lob-capa")
    touched = home_specs(seeded.scene.app, query)
    for name in touched:
        paths = changed_paths(without[name], touched[name])
        if name == "lob.months" and shape == "execution":
            assert paths
            assert not outside(paths, ["data[*].hovertext*", "data[*].hovertemplate"]), paths
        else:
            assert paths == [], (name, paths)


# --------------------------------------------------------------------------- hc-lob-da
GAP_LEDGER = "hc-lob-da"
# 과부족 보기 질의 꼴 넷 — 손질 시험 꼴(기본 · 보정 · 선행 · 차이 보기)에 `lob_chart=gap`.
GAP_SHAPES = SHAPES


def _gap_query(seeded: Seeded, shape: str, **extra: Any) -> str:
    return seeded.scene.query(shape, lob_chart="gap", **extra)


def _roles(spec: Mapping[str, Any]) -> dict[str, list[int]]:
    return home_touch.roles("lob.months", spec)


def _context(app: Any, query: str, monkeypatch: pytest.MonkeyPatch) -> TouchContext:
    """손질 뒤 맥락(시험 줄 하나를 표 끝에 붙여 잡음 — 덩이는 그대로)."""
    held: list[TouchContext] = []

    def keep(spec: dict[str, Any], ctx: TouchContext) -> dict[str, Any]:
        held.append(ctx)
        return {**spec}

    with monkeypatch.context() as patch:
        patch.setattr(
            home_touch, "TOUCHES", (*home_touch.TOUCHES, Touch("hc-test", "lob.months", keep))
        )
        home_specs(app, query)
    [ctx] = held
    return ctx


def _expected_span(ctx: TouchContext) -> float:
    """계산 달의 가장 큰 |확보율 − 100%|(보정 전 확보율 포함) × 1.35 — 계산 결과에서 다시 셈."""
    from capa_simulation.services.month_columns import month_label

    frame = ctx.frames.lob().bottleneck_capacity
    calculated = {month_label(int(month)) for month in ctx.done.calculated_months}
    rows = frame.loc[frame["년월"].astype(str).isin(calculated)]
    columns = [column for column in ("확보율", "기준 확보율") if column in rows.columns]
    gaps = [abs(float(rate) - 1) * 100 for column in columns for rate in rows[column].dropna()]
    assert gaps
    return max(max(gaps), home_touch.LOB_GAP_MIN_PEAK) * home_touch.LOB_GAP_HEADROOM


@pytest.mark.parametrize("shape", GAP_SHAPES)
def test_gap_bars_stand_at_rate_minus_100_and_keep_the_bar_colour_link_and_text(
    seeded: Seeded, shape: str
) -> None:
    """막대 값 = (확보율 − 1) × 100(0 에서), 막대 색 · customdata · 폭 · 글 · 머리 꼴은 확보 현황
    막대 그대로 — 누르면 같은 공정 · 같은 달 상세(customdata 꼬리 그대로). 풍선 Capa 는 확보 현황
    풍선과 같은 글이고 나머지 풍선 글은 그대로다."""
    cover = home_specs(seeded.scene.app, seeded.scene.query(shape))["lob.months"]
    gap = home_specs(seeded.scene.app, _gap_query(seeded, shape))["lob.months"]
    before = [cover["data"][index] for index in _roles(cover)["lob_bar"]]
    after = [gap["data"][index] for index in _roles(gap)["lob_bar"]]
    assert len(before) == len(after) >= 1
    for old, new in zip(before, after, strict=True):
        for key in ("name", "marker", "customdata", "width", "text", "x", "insidetextanchor"):
            assert new.get(key) == old.get(key), key
        rates = [row[1] for row in new["customdata"]]
        assert plain_values(new["y"]) == pytest.approx(
            [None if rate is None else (rate - 1) * 100 for rate in rates]
        )
        assert new["base"] == 0
        assert new["hovertext"] == _capa_balloons(old)
        assert new["hovertemplate"] == old["hovertemplate"].replace("%{y:,.2f}", "%{hovertext}")
        assert "%{y" not in new["hovertemplate"]


@pytest.mark.parametrize("shape", GAP_SHAPES)
def test_gap_axis_is_one_symmetric_span_and_the_lines_are_gone(
    seeded: Seeded, shape: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    query = _gap_query(seeded, shape)
    ctx = _context(seeded.scene.app, query, monkeypatch)
    gap = home_specs(seeded.scene.app, query)["lob.months"]
    span = _expected_span(ctx)
    assert home_touch.lob_gap_span(ctx) == pytest.approx(span)
    assert gap["layout"]["yaxis"]["range"] == pytest.approx([-span, span])
    found = _roles(gap)
    assert found["density_line"] == [] and found["density_before_line"] == []
    # 꺾은선은 없고 점 trace 는 0 선 위 보이지 않는 누름 점 하나뿐이다.
    [hits] = [trace for trace in gap["data"] if trace.get("type") == "scatter"]
    assert hits["mode"] == "markers" and set(plain_values(hits["y"])) == {0}
    zero = [
        shape
        for shape in gap["layout"]["shapes"]
        if shape.get("yref") == "y" and shape.get("xref") == "x"
    ]
    blocks = home_blocks(seeded.scene.app, query)
    assert [(line["x0"] + 0.5, line["x1"] - 0.5) for line in zero] == _month_runs(blocks)
    assert {(line["y0"], line["y1"]) for line in zero} == {(0, 0)}
    assert all(line["line"]["width"] == home_touch.LOB_GAP_ZERO_WIDTH_PX for line in zero)
    # 축은 계산 달에서만 잡는다 — 굴려도 같은 눈금(시트 하나). 축 자리(domain)는 기본 보기와 같다.
    cover = home_specs(seeded.scene.app, seeded.scene.query(shape))["lob.months"]
    assert gap["layout"]["yaxis"]["domain"] == cover["layout"]["yaxis"]["domain"]


def test_gap_axis_leaves_out_the_past_actual_months(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """과부족 축은 계산 달에서만 잡는다 — 과거 실적 달(장면이 조회기간 앞 달에 심은 실적)은 차가
    계산 달 최대 차보다 커도 축을 넓히지 않는다(그 막대는 LOB 칸 끝에서 잘리고 풍선에 실제 값).
    시험 장면의 계산 달 확보율은 100% 와 아주 멀어, 과거 실적 달 확보율만 그보다 두 배 먼 값으로
    바꾼(시험 손질) 판에서 본다."""
    from capa_simulation.services.month_columns import month_label

    query = f"{seeded.past_query}&lob_chart=gap"
    ctx = _context(seeded.scene.app, query, monkeypatch)
    span = _expected_span(ctx)
    calculated = {month_label(int(month)) for month in ctx.done.calculated_months}
    real = home_touch._lob_rates
    # 과거 실적 달이 LOB 확보율에 든다 — 거르기가 볼 것이 있다.
    assert set(real(ctx)) - calculated
    far = 1 + 2 * span / home_touch.LOB_GAP_HEADROOM / 100

    def rates(context: TouchContext) -> dict[str, tuple[float | None, float | None]]:
        return {
            label: pair if label in calculated else (far, far)
            for label, pair in real(context).items()
        }

    monkeypatch.setattr(home_touch, "_lob_rates", rates)
    assert home_touch.lob_gap_span(ctx) == pytest.approx(span)
    gap = home_specs(seeded.scene.app, query)["lob.months"]
    assert gap["layout"]["yaxis"]["range"] == pytest.approx([-span, span])


def test_the_corrected_months_keep_their_delta_pieces_and_ring_on_the_gap_axis(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """보정 켬 — 증감 조각은 보정 전 → 후 차 자리(같은 customdata · 풍선, 색은 100% 에서 같은
    쪽으로 더 멀어진 달만 테 없는 옅은 면 — 칠 규칙은 아래 단위 시험), 늘어난 달 테는 0 에서 보정
    뒤 차까지. 역할 찾기가 확보 현황과 같은 수를 낸다."""
    query = _gap_query(seeded, "execution")
    ctx = _context(seeded.scene.app, query, monkeypatch)
    cover = home_specs(seeded.scene.app, seeded.scene.query("execution"))["lob.months"]
    gap = home_specs(seeded.scene.app, query)["lob.months"]
    before, after = _roles(cover), _roles(gap)
    for role in ("lob_bar", "lob_delta", "lob_ring", "top5_bar", "top5_delta", "share_pie"):
        assert len(after[role]) == len(before[role]), role
    assert after["lob_delta"] and after["lob_ring"]
    frame = ctx.frames.lob().bottleneck_capacity.set_index("년월")
    labels = list(ctx.done.month_labels)
    [old], [new] = (
        (cover["data"][i] for i in before["lob_delta"]),
        (gap["data"][i] for i in after["lob_delta"]),
    )
    for key in ("x", "customdata", "hovertemplate", "width"):
        assert new[key] == old[key], key
    crossed = 0
    lights: list[str | None] = []
    for place, bottom, height in zip(new["x"], new["base"], new["y"], strict=True):
        row = frame.loc[labels[round(place)]]
        now, prior = (row["확보율"] - 1) * 100, (row["기준 확보율"] - 1) * 100
        lights.append(
            tokens.GAP_AREA_SHORTFALL
            if now < prior <= 0
            else tokens.GAP_AREA_SURPLUS
            if now > prior >= 0
            else None
        )
        if now * prior < 0:
            # 100% 를 넘나든 보정 — 조각은 0 선 건너편 보정 전 몫만(보정 뒤 막대 판정 색을
            # 덮지 않음).
            crossed += 1
            assert (bottom, bottom + height) == pytest.approx(tuple(sorted((0.0, prior))))
        else:
            assert bottom == pytest.approx(min(now, prior))
            assert height == pytest.approx(abs(now - prior))
    # 장면은 첫 계산 달 B/N 을 80% 로 내림 — 보정 전 넘침 → 뒤 모자람.
    assert crossed >= 1
    # 칠 — 100% 에서 더 멀어진 달만 옅은 면(나머지 조각 색 · 테 굵기 0 은 확보 현황 그대로).
    old_colors = old["marker"]["color"]
    assert new["marker"]["line"] == old["marker"]["line"]
    assert new["marker"]["color"] == [
        color if light is None else light for light, color in zip(lights, old_colors, strict=True)
    ]
    [ring] = (gap["data"][i] for i in after["lob_ring"])
    [old_ring] = (cover["data"][i] for i in before["lob_ring"])
    assert ring["x"] == old_ring["x"] and ring["marker"] == old_ring["marker"]
    assert "base" not in ring
    for place, height in zip(ring["x"], ring["y"], strict=True):
        assert height == pytest.approx((frame.loc[labels[round(place)]]["확보율"] - 1) * 100)


def test_only_months_moved_further_from_100_paint_a_light_piece_without_a_ring() -> None:
    """보정으로 100% 에서 같은 쪽으로 더 멀어진 달(보정 전이 딱 100% 인 달 포함)만 조각이 테 없는
    옅은 면이다 — 더 모자라진 달은 `GAP_AREA_SHORTFALL`, 넘침이 더 커진 달은 `GAP_AREA_SURPLUS`.
    밑의 판정 색 막대(0 ~ 보정 뒤)가 비친다. 조각 테는 확보 현황 그대로(굵기 0) — 막대 테가 조각
    밑으로 보인다. 100% 를 넘나든 달 · 100% 쪽으로 돌아온 달은 색 그대로, 자리(base · y)는 칠과
    상관없이 같은 셈이다."""
    dec, inc = tokens.DELTA_AREA_DECREASE, tokens.DELTA_AREA_INCREASE
    labels = ["27.01", "27.02", "27.03", "27.04", "27.05", "27.06", "27.07"]
    rates = {
        "27.01": (0.90, 0.98),  # 98% → 90% — 더 모자라짐
        "27.02": (1.02, 0.96),  # 96% → 102% — 넘나듦
        "27.03": (0.95, 0.90),  # 90% → 95% — 아래에서 100% 쪽으로 돌아옴
        "27.04": (1.10, 1.04),  # 104% → 110% — 넘침이 더 커짐
        "27.05": (0.95, 1.00),  # 100% → 95% — 보정 전 딱 100%, 모자람 쪽
        "27.06": (1.06, 1.00),  # 100% → 106% — 보정 전 딱 100%, 넘침 쪽
        "27.07": (1.04, 1.10),  # 110% → 104% — 위에서 100% 쪽으로 돌아옴
    }
    trace = {
        "type": "bar",
        "x": [0, 1, 2, 3, 4, 5, 6],
        "y": [1, 1, 1, 1, 1, 1, 1],
        "base": [0, 0, 0, 0, 0, 0, 0],
        "marker": {"color": [dec, inc, inc, inc, dec, inc, dec], "line": {"width": 0}},
        "customdata": [["a"], ["b"], ["c"], ["d"], ["e"], ["f"], ["g"]],
    }
    piece = home_touch._gap_pieces(trace, labels, rates)
    assert piece["base"] == pytest.approx([-10.0, -4.0, -10.0, 4.0, -5.0, 0.0, 4.0])
    assert piece["y"] == pytest.approx([8.0, 4.0, 5.0, 6.0, 5.0, 6.0, 6.0])
    short, surplus = tokens.GAP_AREA_SHORTFALL, tokens.GAP_AREA_SURPLUS
    assert piece["marker"]["color"] == [short, inc, inc, surplus, short, surplus, dec]
    assert piece["marker"]["line"] == {"width": 0}
    assert piece["customdata"] == trace["customdata"]
    # 옅은 면 달 → 옅은 면의 0 선 쪽 끝(보정 전 차) — 막대 글을 옮길지 보는 재료.
    assert home_touch._gap_lit([piece]) == pytest.approx({0: -2.0, 3: 4.0, 4: 0.0, 5: 0.0})
    # 더 멀어진 달이 없으면 칠은 바이트까지 그대로다.
    calm = {
        **rates,
        "27.01": (0.98, 0.90),
        "27.04": (1.04, 1.10),
        "27.05": (1.0, 1.0),
        "27.06": (1.0, 1.0),
    }
    assert home_touch._gap_pieces(trace, labels, calm)["marker"] == trace["marker"]


@pytest.mark.parametrize(
    ("pair", "light", "place"),
    [
        ((0.90, 0.98), "GAP_AREA_SHORTFALL", (-10.0, 8.0)),  # 98% → 90% — 더 모자라짐
        ((1.10, 1.04), "GAP_AREA_SURPLUS", (4.0, 6.0)),  # 104% → 110% — 넘침이 더 커짐
    ],
    ids=["shorter", "surplus_grew"],
)
def test_the_served_gap_figure_paints_only_the_month_moved_further_from_100(
    seeded: Seeded,
    monkeypatch: pytest.MonkeyPatch,
    pair: tuple[float, float],
    light: str,
    place: tuple[float, float],
) -> None:
    """응답 길 — 첫 보정 달 확보율만 바꾼(시험 손질) 판에서 응답 그림의 증감 조각이 그 달만 테 없는
    옅은 면(모자람 · 넘침 쪽 옅은 색)이고, 나머지 조각 칠은 손질 전 과부족 응답 그대로, 조각 테 ·
    customdata 는 확보 현황 그대로임을 본다(합성 표본 · 시험 장면에 그런 달이 없거나 드묾)."""
    query = _gap_query(seeded, "execution")
    cover = home_specs(seeded.scene.app, seeded.scene.query("execution"))["lob.months"]
    [old] = (cover["data"][i] for i in _roles(cover)["lob_delta"])
    plain = home_specs(seeded.scene.app, query)["lob.months"]
    [unpatched] = (plain["data"][i] for i in _roles(plain)["lob_delta"])
    ctx = _context(seeded.scene.app, query, monkeypatch)
    target = list(ctx.done.month_labels)[round(old["x"][0])]
    real = home_touch._lob_rates

    def rates(context: TouchContext) -> dict[str, tuple[float | None, float | None]]:
        return {**real(context), target: pair}

    monkeypatch.setattr(home_touch, "_lob_rates", rates)
    gap = home_specs(seeded.scene.app, query)["lob.months"]
    [new] = (gap["data"][i] for i in _roles(gap)["lob_delta"])
    assert new["marker"]["color"] == [
        getattr(tokens, light),
        *unpatched["marker"]["color"][1:],
    ]
    assert new["marker"]["line"] == old["marker"]["line"] == {"width": 0}
    assert new["customdata"] == old["customdata"] and new["x"] == old["x"]
    assert (new["base"][0], new["y"][0]) == pytest.approx(place)


def _label_spec(values: list[float]) -> dict[str, Any]:
    """막대 글 옮김 단위 시험 그림 — 높이 300px · 축 ±30(1 = 5px · 0 선 150px), 한 줄 글."""
    return {
        "data": [
            {
                "type": "bar",
                "name": home_touch.LOB_BAR_NAME,
                "x": list(range(len(values))),
                "y": values,
                "base": 0,
                "width": 0.7,
                "text": ["<span style='font-size:22px'><b>1%</b></span>"] * len(values),
                "textposition": "auto",
                "insidetextanchor": "start",
            }
        ],
        "layout": {
            "height": 300,
            "width": 500,
            "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
            "xaxis": {"range": [-0.5, len(values) - 0.5], "domain": [0, 1]},
            "yaxis": {"range": [-30, 30], "domain": [0, 1]},
        },
    }


def test_a_label_the_light_piece_would_cover_moves_past_the_bar_end_when_there_is_room() -> None:
    """옅은 면 달의 막대 글이 0 선 쪽 끝(막대 안 자리)에서 옅은 면에 닿으면(0 선 → 옅은 면 끝 <
    틈 + 글 어림) 막대 끝 밖으로 — 막대 끝에서 LOB 칸 끝까지 틈 + 글 어림이 남을 때만. 옅은 면이
    글에서 먼 달 · 자리가 모자란 달(축 끝 가까이) · 옅은 면이 없는 달은 그대로(`auto`), 옮긴 글은
    막대가 길어도 막대 끝 밖 글 자리(판정 끔 막)를 받는다."""
    reach = home_touch.LOB_GAP_TEXT_PAD_PX + home_touch.gap_text_px("<b>1%</b>")
    assert 25 < reach < 50  # 1 = 5px — 아래 값은 이 어림을 사이에 둔다.
    spec = _label_spec([20.0, 20.0, -20.0, 26.0, 20.0])
    lit = {
        0: 4.0,  # 104% → 120% — 옅은 면 끝 20px(< 어림), 밖 자리 50px
        1: 12.0,  # 112% → 120% — 옅은 면 끝 60px, 글이 막대 안 판정 색 위
        2: -2.0,  # 98% → 80% — 모자람 쪽, 밖 자리 50px(아래)
        3: 0.0,  # 100% → 126% — 밖 자리 20px(< 어림) — 칸 끝에서 잘리므로 그대로
    }
    moved = home_touch._gap_text_out(spec, lit)
    [bar] = moved["data"]
    assert bar["textposition"] == ["outside", "auto", "outside", "auto", "auto"]
    assert {key: value for key, value in bar.items() if key != "textposition"} == {
        key: value for key, value in spec["data"][0].items() if key != "textposition"
    }
    boxes = {row[0]: row[1:] for row in home_touch.gap_text_boxes(moved)}
    assert set(boxes) == {0, 2}
    assert boxes[0][1] + boxes[0][3] == pytest.approx(150 - 20 * 5)  # 막대 끝(위)에 붙음
    assert boxes[2][1] == pytest.approx(150 + 20 * 5)  # 막대 끝(아래)에 붙음
    assert boxes[0][3] == boxes[2][3] == pytest.approx(reach)
    assert home_touch.gap_text_boxes(spec) == []
    # 옮길 글이 없으면 그림은 그대로(스칼라 `auto`).
    assert home_touch._gap_text_out(spec, {1: 12.0, 3: 0.0}) is spec
    assert home_touch._gap_text_out(spec, {}) is spec


def test_the_served_gap_figure_moves_the_covered_label_of_a_light_month(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """응답 길 — 첫 보정 달 보정 전 확보율만 99% 로 바꾼(시험 손질 — 보정 뒤는 그대로라 더
    모자라진 달) 판에서, 축 여유를 크게 올려 밖 자리를 두면 그 달 막대 글만 막대 끝 밖이고 판정
    끔 막 글 자리가 막대 끝에서 바깥으로 뻗는다. 옮긴 글은 모두 옅은 면 달이다."""
    query = _gap_query(seeded, "execution")
    ctx = _context(seeded.scene.app, query, monkeypatch)
    plain = home_specs(seeded.scene.app, query)["lob.months"]
    [piece] = (plain["data"][i] for i in _roles(plain)["lob_delta"])
    labels = list(ctx.done.month_labels)
    target = labels[round(piece["x"][0])]
    rate = ctx.frames.lob().bottleneck_capacity.set_index("년월").loc[target, "확보율"]
    assert rate < 0.99  # 장면은 첫 계산 달 B/N 을 80% 로 내림.
    real = home_touch._lob_rates

    def rates(context: TouchContext) -> dict[str, tuple[float | None, float | None]]:
        return {**real(context), target: (float(rate), 0.99)}

    monkeypatch.setattr(home_touch, "_lob_rates", rates)
    monkeypatch.setattr(home_touch, "LOB_GAP_HEADROOM", 3.0)
    blocks = home_blocks(seeded.scene.app, query)
    spec = blocks["home/lob.months"]
    roles = _roles(spec)
    [lit_piece] = (spec["data"][i] for i in roles["lob_delta"])
    lit = home_touch._gap_lit([lit_piece])
    assert lit[round(piece["x"][0])] == pytest.approx(-1.0)
    outside_months = set()
    for index in roles["lob_bar"]:
        trace = spec["data"][index]
        positions = trace["textposition"]
        if isinstance(positions, str):
            assert positions == "auto"
            continue
        assert set(positions) <= {"auto", "outside"}
        outside_months |= {
            round(place)
            for place, position in zip(trace["x"], positions, strict=True)
            if position == "outside"
        }
    assert round(piece["x"][0]) in outside_months
    assert outside_months <= set(lit)
    texts = {row[0] for row in blocks["home/lob_chart"]["texts"]}
    assert outside_months <= texts


@pytest.mark.parametrize("shape", GAP_SHAPES)
def test_gap_changes_only_the_lob_traces_axis_range_and_zero_lines(
    seeded: Seeded, shape: str
) -> None:
    """허용 밖 바뀜 0 — 확보 현황과 견주어 월 그림은 LOB x 축 trace · y 축 범위 · 0 선만, 라벨
    그림은 이름표 주석 하나와 행 제목 올림만. Top 5 · 도넛 trace 와 그 밖 도형은 차례까지 그대로."""
    cover = home_specs(seeded.scene.app, seeded.scene.query(shape))
    gap = home_specs(seeded.scene.app, _gap_query(seeded, shape))
    for name in cover:
        paths = changed_paths(cover[name], gap[name])
        allowed = {
            "lob.months": ["data", "data[*]*", "layout.yaxis.range*", "layout.shapes"],
            "lob.labels": ["layout.annotations"],
        }
        assert not outside(paths, allowed.get(name, [])), (name, paths)
    months_cover, months_gap = cover["lob.months"], gap["lob.months"]
    lob_roles = ("lob_bar", "lob_delta", "lob_ring", "density_line", "density_before_line")

    def keep(spec: Mapping[str, Any]) -> list[Any]:
        found = _roles(spec)
        gone = {index for role in lob_roles for index in found[role]}
        # 과부족 보기의 0 선 누름 점(역할 밖 점 trace)도 LOB 몫이다.
        return [
            trace
            for index, trace in enumerate(spec["data"])
            if index not in gone and trace.get("type") != "scatter"
        ]

    assert keep(months_gap) == keep(months_cover)
    shapes_cover = months_cover["layout"]["shapes"]
    assert months_gap["layout"]["shapes"][: len(shapes_cover)] == shapes_cover
    notes_cover = cover["lob.labels"]["layout"]["annotations"]
    notes_gap = gap["lob.labels"]["layout"]["annotations"]
    assert len(notes_gap) == len(notes_cover) + 1
    assert notes_gap[-1]["text"] == home_touch.LOB_GAP_LABEL_TEXT
    for old, new in zip(notes_cover, notes_gap, strict=False):
        if home_touch.LOB_TITLE in old["text"]:
            assert new == {**old, "yshift": pytest.approx(new["yshift"])} and new["yshift"] > 0
        else:
            assert new == old


def test_the_zero_label_sits_on_the_zero_line(seeded: Seeded) -> None:
    gap = home_specs(seeded.scene.app, _gap_query(seeded, "base"))
    plot = home_marks._Plot.of(gap["lob.months"])
    assert plot is not None
    axis = plot.axis("y")
    assert axis is not None
    px = plot.y(0.0, axis)
    [note] = [
        note
        for note in gap["lob.labels"]["layout"]["annotations"]
        if note["text"] == home_touch.LOB_GAP_LABEL_TEXT
    ]
    assert (note["x"], note["xanchor"]) == (1, "right")
    assert note["y"] == pytest.approx(1 - (px - plot.top) / plot.plot_height, abs=0.006 / 701)
    # 위아래 같은 폭 축이라 0 선은 LOB 칸 가운데.
    low, high = gap["lob.months"]["layout"]["yaxis"]["domain"]
    assert note["y"] == pytest.approx((low + high) / 2, abs=1e-4)


def test_out_of_range_bars_are_cut_at_the_lob_cell_and_keep_their_real_values(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """축 여유를 낮춰(시험 손질) 가장 큰 차의 막대가 범위를 넘게 하면 그 칸 상자(marks)는 LOB 칸
    안에서 잘린다 — 모자람 쪽은 Top 5 칸 위끝을 넘지 않는다. 풍선 값(customdata 확보율 · Capa 글)은
    자르지 않은 실제 값이다."""
    monkeypatch.setattr(home_touch, "LOB_GAP_HEADROOM", 0.5)
    blocks = home_blocks(seeded.scene.app, _gap_query(seeded, "execution"))
    gap = blocks["home/lob.months"]
    plot = home_marks._Plot.of(gap)
    assert plot is not None
    low, high = gap["layout"]["yaxis"]["domain"]
    top = plot.top + (1 - high) * plot.plot_height
    bottom = plot.top + (1 - low) * plot.plot_height
    span = gap["layout"]["yaxis"]["range"][1]
    beyond = [
        (round(place), value, row)
        for index in _roles(gap)["lob_bar"]
        for place, value, row in zip(
            gap["data"][index]["x"],
            plain_values(gap["data"][index]["y"]),
            gap["data"][index]["customdata"],
            strict=True,
        )
        if value is not None and abs(value) > span
    ]
    assert beyond, "범위를 넘는 막대"
    rows = {row[0]: row for row in blocks["home/marks"]["lob"]}
    for m, value, custom in beyond:
        _, _, _, rate, _x, y, _w, h, _link = rows[m]
        assert top - 0.01 <= y and y + h <= bottom + 0.01, (m, y, h)
        assert rate == f"{custom[1]:.0%}"
        assert value == pytest.approx((custom[1] - 1) * 100)


def test_the_cover_view_answers_byte_for_byte_like_the_lane_was_never_there(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """기본 보기(질의 없음 · `lob_chart=cover`)는 이 카드 줄을 모두 뺀 응답과 덩이가 바이트까지 같다
    (고르기 덩이 하나 더 섬)."""
    plain = home_blocks(seeded.scene.app, seeded.scene.query("execution"))
    named = home_blocks(seeded.scene.app, seeded.scene.query("execution", lob_chart="cover"))
    with monkeypatch.context() as patch:
        patch.setattr(
            home_touch,
            "TOUCHES",
            tuple(row for row in home_touch.TOUCHES if row.ledger != GAP_LEDGER),
        )
        patch.setattr(
            home_touch,
            "EXTRA_BLOCKS",
            tuple(row for row in home_touch.EXTRA_BLOCKS if row.ledger != GAP_LEDGER),
        )
        without = home_blocks(seeded.scene.app, seeded.scene.query("execution"))
    for blocks in (plain, named):
        assert blocks.pop("home/lob_chart")["value"] == "cover"
        assert json.dumps(blocks, sort_keys=True) == json.dumps(without, sort_keys=True)


@pytest.mark.parametrize("chart", ["cover", "gap"])
def test_the_chart_block_names_the_two_views(seeded: Seeded, chart: str) -> None:
    """고르기 덩이 — 두 보기 · 고른 값 · 잠김. 막대 끝 밖 글 자리(`texts`)는 과부족 보기에만 실린다
    (확보 현황 덩이는 그대로)."""
    blocks = home_blocks(seeded.scene.app, seeded.scene.query("base", lob_chart=chart))
    texts = blocks["home/lob_chart"].pop("texts", None)
    assert (texts is None) == (chart == "cover")
    assert blocks["home/lob_chart"] == {
        "options": [
            {"value": "cover", "label": "확보 현황"},
            {"value": "gap", "label": "과부족"},
        ],
        "value": chart,
        "locked": False,
    }


def test_a_figure_without_bn_bars_locks_the_gap_view() -> None:
    """B/N 막대가 없는 그림은 과부족으로 그릴 것이 없다 — 손질 없음 · 고르기 잠김(보기는 확보
    현황)."""
    from types import SimpleNamespace

    ctx: Any = SimpleNamespace(
        done=SimpleNamespace(query=SimpleNamespace(lob_chart="gap")), notes={}
    )
    spec = {"data": [{"type": "scatter", "name": "Density"}], "layout": {}}
    out = home_touch.lob_gap(spec, ctx)
    assert out == spec and out is not spec
    assert home_touch.lob_chart({"lob.months": spec}, ctx) == {
        "options": [
            {"value": "cover", "label": "확보 현황"},
            {"value": "gap", "label": "과부족"},
        ],
        "value": "cover",
        "locked": True,
    }
    assert home_touch.lob_chart({"lob.months": None}, ctx) is None


def test_an_unknown_chart_value_is_a_bad_query(seeded: Seeded) -> None:
    from asgi_driver import http

    refused = http(seeded.scene.app, "GET", f"{VIEW_PATH}?lob_chart=bars")
    assert refused.status == 422
    assert json.loads(refused.body)["error"] == "bad_query"


# --------------------------------------------------------------------------- hc-share-ga
SHARE_LEDGER = "hc-share-ga"
THEMES = ("light", "dark")


def _pies(spec: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [spec["data"][index] for index in _roles(spec)["share_pie"]]


def _contrast(one: str, other: str) -> float:
    """WCAG 대비(상대 휘도 비)."""

    def luminance(color: str) -> float:
        channels = [int(color.lstrip("#")[at : at + 2], 16) / 255 for at in (0, 2, 4)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    high, low = sorted((luminance(one), luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("shape", ["base", "execution"])
def test_donut_slices_take_the_new_colour_of_the_same_slot_and_other_stays_grey(
    seeded: Seeded, shape: str, theme: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    query = seeded.scene.query(shape, theme=theme)
    before = specs_without(seeded.scene.app, query, monkeypatch, SHARE_LEDGER)["lob.months"]
    after = home_specs(seeded.scene.app, query)["lob.months"]
    old = [str(color).upper() for color in palette_value(theme, "PRODUCT_SHARE_COLORS")]
    new = list(palette_value(theme, "HOME_SHARE_COLORS"))
    inks = list(palette_value(theme, "HOME_SHARE_LABEL_INKS"))
    swapped = 0
    for left, right in zip(_pies(before), _pies(after), strict=True):
        colors = zip(left["marker"]["colors"], right["marker"]["colors"], strict=True)
        texts = zip(left["textfont"]["color"], right["textfont"]["color"], strict=True)
        for (was, now), (ink_was, ink_now) in zip(colors, texts, strict=True):
            if was.upper() in old:
                slot = old.index(was.upper())
                assert (now, ink_now) == (new[slot], inks[slot])
                swapped += 1
            else:
                assert was == palette_value(theme, "PRODUCT_SHARE_OTHER")
                assert (now, ink_now) == (was, ink_was)
    assert swapped


@pytest.mark.parametrize("theme", THEMES)
def test_legend_swatches_match_their_slices_and_slice_labels_stay_readable(
    seeded: Seeded, theme: str
) -> None:
    specs = home_specs(seeded.scene.app, seeded.scene.query("base", theme=theme))
    painted: dict[str, str] = {}
    for pie in _pies(specs["lob.months"]):
        for name, color, ink, text in zip(
            pie["labels"],
            pie["marker"]["colors"],
            pie["textfont"]["color"],
            pie["text"],
            strict=True,
        ):
            painted.setdefault(name, color)
            assert painted[name] == color, name
            if text:
                assert _contrast(color, ink) >= 4.5, (name, color, ink)
    entries = 0
    for note in specs["lob.labels"]["layout"]["annotations"]:
        match = home_touch._LEGEND_ENTRY.fullmatch(str(note.get("text") or ""))
        if match is None:
            continue
        name = str(note.get("hovertext") or match.group(2))
        swatch = home_touch._LEGEND_SWATCH.search(match.group(1))
        assert swatch is not None
        if name in painted:
            assert swatch.group(2) == painted[name], name
            entries += 1
    assert entries >= 2


def test_all_six_slots_and_other_follow_the_slot_map() -> None:
    """표본은 제품이 둘뿐이라 여섯 칸 바꿈 표는 그림 꼴 견본으로 본다(두 테마)."""
    from types import SimpleNamespace

    for theme in THEMES:
        old = list(palette_value(theme, "PRODUCT_SHARE_COLORS"))
        other = palette_value(theme, "PRODUCT_SHARE_OTHER")
        old_inks = list(palette_value(theme, "PRODUCT_SHARE_LABEL_INKS"))
        ctx: Any = SimpleNamespace(mode=theme)
        spec: dict[str, Any] = {
            "data": [
                {
                    "type": "pie",
                    "labels": [*(f"P{slot}" for slot in range(len(old))), "기타"],
                    "marker": {"colors": [*old, other], "line": {"width": 2}},
                    "textfont": {
                        "color": [*old_inks, palette_value(theme, "PRODUCT_SHARE_OTHER_INK")],
                        "size": 11,
                    },
                }
            ],
            "layout": {
                "annotations": [
                    {"text": f'<span style="color:{color}">■</span> P{slot}', "font": {"size": 13}}
                    for slot, color in enumerate([*old, other])
                ]
            },
        }
        assert len(old) == 6
        out = home_touch.share_colors(spec, ctx)
        [pie] = out["data"]
        assert pie["marker"]["colors"] == [*palette_value(theme, "HOME_SHARE_COLORS"), other]
        assert pie["textfont"]["color"] == [
            *palette_value(theme, "HOME_SHARE_LABEL_INKS"),
            palette_value(theme, "PRODUCT_SHARE_OTHER_INK"),
        ]
        assert pie["marker"]["line"] == {"width": 2} and pie["textfont"]["size"] == 11
        assert spec["data"][0]["marker"]["colors"] == [*old, other]
        legend = home_touch.share_legend_colors(spec, ctx)
        swatches = [
            home_touch._LEGEND_SWATCH.search(note["text"]).group(2)  # type: ignore[union-attr]
            for note in legend["layout"]["annotations"]
        ]
        assert swatches == [*palette_value(theme, "HOME_SHARE_COLORS"), other]


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("shape", SHAPES)
def test_share_colours_change_only_slice_colours_inks_and_swatch_spans(
    seeded: Seeded, shape: str, theme: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    query = seeded.scene.query(shape, theme=theme)
    before = specs_without(seeded.scene.app, query, monkeypatch, SHARE_LEDGER)
    after = home_specs(seeded.scene.app, query)
    allowed = {
        "lob.months": ["data[*].marker.colors[*]", "data[*].textfont.color[*]"],
        "lob.labels": ["layout.annotations[*].text"],
    }
    for name in before:
        paths = changed_paths(before[name], after[name])
        assert not outside(paths, allowed.get(name, [])), (name, paths)
    assert changed_paths(before["lob.months"], after["lob.months"])

    def plain(note: Mapping[str, Any]) -> str:
        return home_touch._LEGEND_SWATCH.sub(r"\1\3", str(note.get("text") or ""))

    notes_before = before["lob.labels"]["layout"]["annotations"]
    notes_after = after["lob.labels"]["layout"]["annotations"]
    assert [plain(note) for note in notes_before] == [plain(note) for note in notes_after]


# --------------------------------------------------------------------------- hc-share-da
def _legend_notes(spec: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """범례 주석(온전한 이름 · 주석) — 그림 차례."""
    found = []
    for note in spec["layout"].get("annotations") or []:
        match = home_touch._LEGEND_ENTRY.fullmatch(str(note.get("text") or ""))
        if match and (note.get("font") or {}).get("size") == 13:
            found.append((str(note.get("hovertext") or match.group(2)), note))
    return found


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("shape", ["base", "execution", "gap"])
def test_share_legend_keys_sit_on_the_legend_entries_and_name_the_slices(
    seeded: Seeded, shape: str, theme: str
) -> None:
    blocks = home_blocks(seeded.scene.app, seeded.scene.query(shape, theme=theme))
    legend = blocks["home/share.legend"]
    labels = blocks["home/lob.labels"]
    width = home_view_width()
    notes = _legend_notes(labels)
    assert [item["product"] for item in legend["items"]] == [name for name, _ in notes]
    assert legend["muted"] == palette_value(theme, "BORDER")
    sliced = {name for pie in _pies(blocks["home/lob.months"]) for name in pie["labels"]}
    assert {item["product"] for item in legend["items"]} <= sliced
    plot = home_marks._Plot.of(labels, width=float(width))
    assert plot is not None
    boxes = []
    for item, (_, note) in zip(legend["items"], notes, strict=True):
        box = item["box"]
        middle = plot.top + (1 - note["y"]) * plot.plot_height
        assert box["y"] + box["h"] / 2 == pytest.approx(middle, abs=0.01)
        assert box["x"] == pytest.approx(note["x"] * width, abs=0.01)
        assert 0 <= box["x"] and box["x"] + box["w"] <= width
        boxes.append(box)
    for index, one in enumerate(boxes):
        for other in boxes[index + 1 :]:
            apart = (
                one["x"] + one["w"] <= other["x"]
                or other["x"] + other["w"] <= one["x"]
                or one["y"] + one["h"] <= other["y"]
                or other["y"] + other["h"] <= one["y"]
            )
            assert apart, (one, other)


def home_view_width() -> int:
    from capa_simulation.api.home_view import HOME_LABEL_WIDTH_PX

    return HOME_LABEL_WIDTH_PX


def test_legend_boxes_follow_the_figure_rows_columns_and_the_single_entry() -> None:
    """그림 함수의 범례 칸 셈 — 두 칸(왼쪽 0.06 · 오른쪽 0.53 폭 비율, 칸 폭 − 오른쪽 틈 6), 세
    줄까지 18px · 네 줄 16px, 항목이 하나면 가운데."""
    plot = home_marks._Plot.of({"layout": {"height": 701, "margin": {}}}, width=200.0)
    assert plot is not None
    left = home_touch._legend_box({"x": 0.06, "y": 0.05}, plot, rows=2, single=False)
    right = home_touch._legend_box({"x": 0.53, "y": 0.05}, plot, rows=4, single=False)
    alone = home_touch._legend_box({"x": 0.5, "y": 0.05}, plot, rows=1, single=True)
    assert (left["x"], left["w"], left["h"]) == (12, 88, 18)
    assert (right["x"], right["w"], right["h"]) == (106, 88, 16)
    assert alone["x"] == pytest.approx(100 - 44) and alone["w"] == 88
    assert left["y"] + 9 == pytest.approx(701 * 0.95)


def test_no_legend_entries_means_no_share_legend_block(seeded: Seeded) -> None:
    """범례 주석과 항목 수가 갈리면(그림이 바뀌면) 덩이를 세우지 않는다 — 단추를 엉뚱한 칸에 얹지
    않는다."""
    from types import SimpleNamespace

    ctx: Any = SimpleNamespace(
        label_width=200,
        frames=SimpleNamespace(lob=lambda: SimpleNamespace(product_share_cells={})),
    )
    labels = {"layout": {"height": 701, "margin": {}, "annotations": []}}
    assert home_touch.share_legend({"lob.labels": labels}, ctx) is None
    assert home_touch.share_legend({"lob.labels": None}, ctx) is None
    assert "home/share.legend" in home_blocks(seeded.scene.app, seeded.scene.query("base"))


# --------------------------------------------------------------------------- hc-head-da
def _expected_legend(ctx: TouchContext) -> dict[str, Any]:
    """계산 달 LOB B/N 판정 달 수 — 계산 결과 · 판정 기준에서 다시 셈(그 달 기준)."""
    from capa_simulation.services.month_columns import month_label

    frame = ctx.frames.lob().bottleneck_capacity
    calculated = {month_label(int(month)) for month in ctx.done.calculated_months}
    counts = Counter(
        ctx.done.thresholds.status(float(rate), int(month))
        for label, rate, month in zip(
            frame["년월"], frame["확보율"], frame["생산계획년월"], strict=True
        )
        if str(label) in calculated and pd.notna(rate)
    )
    return {
        "items": [
            {"verdict": "secure", "label": "확보", "count": None},
            {"verdict": "warning", "label": "경고", "count": counts["warning"]},
            {"verdict": "shortage", "label": "부족", "count": counts["shortage"]},
        ]
    }


LOOKS = (*SHAPES, "lob_gap", "past")


def _look_query(seeded: Seeded, look: str) -> str:
    if look == "lob_gap":
        return _gap_query(seeded, "base")
    if look == "past":
        return seeded.past_query
    return seeded.scene.query(look)


@pytest.mark.parametrize("look", LOOKS)
def test_the_legend_counts_calculated_lob_months_by_their_own_threshold(
    seeded: Seeded, look: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    query = _look_query(seeded, look)
    ctx = _context(seeded.scene.app, query, monkeypatch)
    blocks = home_blocks(seeded.scene.app, query)
    assert blocks["home/legend"] == _expected_legend(ctx)
    # 셈은 marks LOB 줄 판정과 같다(막대 색과 같은 길) — 과거 실적 칸은 판정이 없어 빠진다.
    verdicts = Counter(row[2] for row in blocks["home/marks"]["lob"])
    items = {item["verdict"]: item["count"] for item in blocks["home/legend"]["items"]}
    assert (items["warning"], items["shortage"]) == (verdicts["warning"], verdicts["shortage"])
    # 기준을 올린 달은 그 달 기준으로 부족이다(기본 기준이면 확보).
    flipped = [
        row
        for row in blocks["home/marks"]["lob"]
        if row[-1] and int(row[-1][1]) == seeded.flipped_month
    ]
    assert [row[2] for row in flipped] == ["shortage"]
    if look == "past":
        assert None in verdicts


def test_the_counts_follow_the_toggles_and_stay_in_the_gap_view(seeded: Seeded) -> None:
    """보정을 켜 B/N 확보율을 80% 로 내린 달이 부족으로 바뀌면 부족 수가 하나 는다 — 과부족 보기는
    같은 판정이라 같은 수다."""

    def counts(query: str) -> tuple[int, int]:
        items = {
            item["verdict"]: item["count"]
            for item in home_blocks(seeded.scene.app, query)["home/legend"]["items"]
        }
        assert items["secure"] is None
        return items["warning"], items["shortage"]

    base = counts(seeded.scene.query("base"))
    corrected = counts(seeded.scene.query("execution"))
    assert corrected[1] == base[1] + 1
    assert counts(_gap_query(seeded, "base")) == base
    assert counts(_gap_query(seeded, "execution")) == corrected


def test_no_marks_means_no_legend_block() -> None:
    from types import SimpleNamespace

    ctx: Any = SimpleNamespace(notes={})
    assert home_touch.legend({}, ctx) is None
    ctx.notes["marks"] = {"lob": [[0, "P", "warning"], [1, "P", "secure"], [2, None, None]]}
    assert home_touch.legend({}, ctx) == {
        "items": [
            {"verdict": "secure", "label": "확보", "count": None},
            {"verdict": "warning", "label": "경고", "count": 1},
            {"verdict": "shortage", "label": "부족", "count": 0},
        ]
    }


def test_gap_hit_points_carry_the_bar_link_and_balloon_on_the_zero_line(seeded: Seeded) -> None:
    """과부족 보기 — 100% 에 가까운 달은 막대 높이가 거의 0 이라 0 선 위 보이지 않는 점이 그 달
    막대와 같은 이동 정보 · 풍선을 싣는다(누르면 같은 공정 · 달 상세)."""
    gap = home_specs(seeded.scene.app, _gap_query(seeded, "execution"))["lob.months"]
    bars = [gap["data"][index] for index in _roles(gap)["lob_bar"]]
    [hits] = [trace for trace in gap["data"] if trace.get("type") == "scatter"]
    assert plain_values(hits["x"]) == [place for bar in bars for place in plain_values(bar["x"])]
    assert hits["customdata"] == [row for bar in bars for row in bar["customdata"]]
    assert hits["hovertext"] == [text for bar in bars for text in bar["hovertext"]]
    assert hits["hovertemplate"] == bars[0]["hovertemplate"]
    assert hits["marker"]["size"] == home_touch.LOB_GAP_HIT_PX
    assert hits["marker"]["color"] == tokens.TRANSPARENT
    assert _roles(gap)["other"] and all(
        gap["data"][index].get("type") == "scatter" for index in _roles(gap)["other"]
    )


def _gap_bar_points(spec: Mapping[str, Any]) -> list[tuple[int, float, str, str]]:
    """과부족 막대 점마다 (달 칸 번호, 값(%), 막대 글, 글 자리 `textposition`) — 글이 있고 값이 0
    이 아닌 점만."""
    points = []
    for index in _roles(spec)["lob_bar"]:
        trace = spec["data"][index]
        positions = trace.get("textposition", "auto")
        if isinstance(positions, str):
            positions = [positions] * len(trace["x"])
        for place, value, text, position in zip(
            plain_values(trace["x"]),
            plain_values(trace["y"]),
            trace["text"],
            positions,
            strict=True,
        ):
            if value and text:
                points.append((round(place), float(value), str(text), str(position)))
    return points


@pytest.mark.parametrize("headroom", [None, 400.0])
@pytest.mark.parametrize("shape", GAP_SHAPES)
def test_gap_text_boxes_reach_past_short_bar_ends_inside_the_lob_cell(
    seeded: Seeded, shape: str, headroom: float | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """판정 끔 막이 막대 끝 밖 글까지 덮게 — `home/lob_chart.texts` 는 막대 안 높이가 글 어림보다
    낮은 막대(와 글을 막대 끝 밖에 세운 옅은 면 달 막대)마다 그 달 칸(marks LOB 줄)과 같은 폭으로
    막대 끝(넘침 위 · 모자람 아래)에서 틈 + 글 어림만큼 뻗고, LOB 칸(축 domain) 안이다. 긴 막대(글이
    막대 안)는 글 자리가 없다. 막(화면)은 칸 상자에 이 자리를 합친다 — 합친 상자가 막대 끝 밖 글
    자리를 품는다.

    시험 장면의 확보율은 100% 와 멀어 막대가 대개 길다 — 축 여유를 크게 올린(시험 손질) 판에서는
    모든 막대가 짧아져 넘침 · 모자람 양쪽 글 자리를 다 본다."""
    if headroom is not None:
        monkeypatch.setattr(home_touch, "LOB_GAP_HEADROOM", headroom)
    blocks = home_blocks(seeded.scene.app, _gap_query(seeded, shape))
    spec = blocks["home/lob.months"]
    plot = home_marks._Plot.of(spec)
    assert plot is not None
    axis = plot.axis("y")
    assert axis is not None
    low, high = spec["layout"]["yaxis"]["domain"]
    top = plot.top + (1 - high) * plot.plot_height
    bottom = plot.top + (1 - low) * plot.plot_height
    zero = plot.y(0.0, axis)
    span = spec["layout"]["yaxis"]["range"][1]
    texts = {row[0]: row[1:] for row in blocks["home/lob_chart"]["texts"]}
    cells = {row[0]: row[4:8] for row in blocks["home/marks"]["lob"]}
    pad = home_touch.LOB_GAP_TEXT_PAD_PX
    short = 0
    for m, value, text, position in _gap_bar_points(spec):
        end = plot.y(max(-span, min(span, value)), axis)
        need = home_touch.gap_text_px(text)
        if abs(end - zero) - 2 * pad >= need and position != "outside":
            assert m not in texts, (m, value)
            continue
        short += 1
        x, y, w, h = texts[m]
        cell_x, cell_y, cell_w, cell_h = cells[m]
        assert (x, w) == pytest.approx((cell_x, cell_w), abs=0.01)
        assert top - 0.01 <= y and y + h <= bottom + 0.01
        # 막대 끝에 붙어 바깥쪽으로 틈 + 글 어림(LOB 칸 끝에서 잘림).
        if value > 0:
            assert y + h == pytest.approx(end, abs=0.01) and y + h <= zero + 0.01
            assert y == pytest.approx(max(end - pad - need, top), abs=0.01)
        else:
            assert y == pytest.approx(end, abs=0.01) and y >= zero - 0.01
            assert y + h == pytest.approx(min(end + pad + need, bottom), abs=0.01)
        # 막(칸 상자 ∪ 글 자리)이 막대 몸통과 글 자리를 함께 품는다.
        union_top, union_bottom = min(cell_y, y), max(cell_y + cell_h, y + h)
        assert union_top <= min(end, zero) + 0.01 and union_bottom >= max(end, zero) - 0.01
    points = _gap_bar_points(spec)
    assert len(texts) == short
    if headroom is not None:
        # 축 여유를 올린 판은 모든 막대가 짧아 모두 글 자리가 있다 — 보정 켬 장면은 첫 계산 달
        # B/N 을 80% 로 내려 모자람(아래) 글 자리도 본다.
        assert short == len(points) >= 1
        signs = {value > 0 for _, value, _, _ in points}
        assert True in signs and (False in signs or shape != "execution")


def test_the_text_height_guess_is_not_below_the_drawn_label_ink() -> None:
    """글 어림은 그린 글 높이보다 낮지 않다 — 그림 함수 글 꼴 그대로 한 줄(확보율) · 두 줄(증감 +
    확보율). 기준 높이는 샘플 관측(Linux Chrome 막대 글 상자 — 한 줄 25px · 두 줄 31.6px)과
    Calibri 글꼴 상자(위 0.952em · 아래 0.269em — 사내 Windows 셈)의 큰 쪽이다."""
    from capa_simulation.components.home_lob_figures import (
        LOB_BAR_LABEL_FONT_SIZE_PX,
        _bar_rate_text,
    )

    one = _bar_rate_text(1.13)
    two = f"+3%<br>{_bar_rate_text(1.08)}"
    calibri_one = (0.952 + 0.269) * LOB_BAR_LABEL_FONT_SIZE_PX
    calibri_two = (
        0.952 * tokens.DELTA_FONT_SIZE_PX
        + 1.3 * tokens.DELTA_FONT_SIZE_PX
        + 0.269 * LOB_BAR_LABEL_FONT_SIZE_PX
    )
    assert home_touch.gap_text_px(one) >= max(25.0, calibri_one)
    assert home_touch.gap_text_px(two) >= max(31.6, calibri_two)
    assert home_touch.gap_text_px(two) > home_touch.gap_text_px(one)
