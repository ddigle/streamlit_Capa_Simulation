# Purpose: HOME 생산계획 LOB 덩이 손질(Top 5 100% 선 · 과부족 · 제품 비중 · 범례)을 카드마다 지킨다.

"""HOME 생산계획 LOB 덩이 손질(`api.home_touch` L1 묶음 — 2026-12-13 HOME 차트 개선 보드 답).

장면은 손질 시험 장면(`home_touch_support.home_scene` — 비교 시나리오 · 확보율 보정 두 줄)에
**달 예외 판정 기준** 하나를 더 심는다 — 보정을 심지 않은 첫 계산 달에 확보 115% · 경고 105%(그림
함수의 Top 5 점선이 그 달만 계단을 짓는다). 표본 고유 값(달 · 공정 · 확보율)은 응답에서 읽는다.

- **hc-top5**: Top 5 점선은 고정 100% 선 하나(높이 99.5% — 달 예외 달도 같은 높이) · 달 칸
  구간마다 · 110% 선 없음, 라벨 칸 오른쪽 끝 이름표 「100% ┄」 가 선 높이에 선다. 허용 밖 바뀜
  0(점선 밖 도형 · 주석은 차례까지 그대로).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any

import pandas as pd
import pytest
from home_touch_support import (
    SHAPES,
    HomeScene,
    changed_paths,
    home_blocks,
    home_scene,
    home_specs,
    outside,
    specs_without,
)

from capa_simulation.api import home_marks, home_touch
from capa_simulation.services.securement_threshold import judgment_boundary

# 심는 달 예외 판정 기준(비율) — 기본(110 · 100)과 다른 경계(114.5% · 104.5%)라 그림 함수
# 점선이 그 달만 계단을 짓는다.
EXCEPTION_SECURE: float = 1.15
EXCEPTION_WARNING: float = 1.05


@dataclass(frozen=True)
class Seeded:
    """손질 시험 장면 + 달 예외 기준을 심은 달(`exception_month` — 생산계획년월 수)."""

    scene: HomeScene
    exception_month: int


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Seeded]:
    from capa_simulation.persistence.cache import clear_global_securement_threshold_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    with home_scene(tmp_path_factory.mktemp("home-touch-lob")) as scene:
        links = [item["link"] for item in home_blocks(scene.app)["home/top5.keys"]["items"]]
        months = sorted({int(link[1]) for link in links})
        adjusted = {month for _, month, _ in scene.adjusted}
        exception = next(month for month in months if month not in adjusted)
        repository = DuckDBScenarioRepository(scene.database)
        threshold = repository.load_global_securement_threshold()
        repository.replace_global_securement_threshold(
            threshold.default_secure,
            threshold.default_warning,
            pd.DataFrame(
                {
                    "생산계획년월": [exception],
                    "확보 기준": [EXCEPTION_SECURE],
                    "경고 기준": [EXCEPTION_WARNING],
                }
            ),
            source="시험",
            expected_version=threshold.version,
        )
        clear_global_securement_threshold_cache()
        try:
            yield Seeded(scene, exception)
        finally:
            clear_global_securement_threshold_cache()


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
