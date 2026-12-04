# Purpose: 새 화면 그림 자리가 기다리는 동안 · 못 받을 때 앞 그림을 남기는지 Node 없이 지킨다.

"""앞 그림 남기기 그물(React 시험 빌드 T12 — 결정 9 · UI-PRF-03).

그림을 따로 받는 자리가 새 그림을 기다리는 동안 · 못 받을 때 앞 그림을 남기고(그림 칸 높이
지킴), 접힌 히트맵을 미리 받아 두는지 본다. 그림 감싸개 꼴(오류 때도 그림 값 높이 · 남은 그림
흐림)은 vitest(`charts/PlotlyFigure.test.tsx` · `charts/useHeldFigure.test.tsx`)가 본다. 여기서는
그림을 따로 받는 화면 자리가 그 길을 쓰는지만 — 갈래를 합칠 때 빠지면 걸린다.
"""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "frontend" / "src"


def _text(name: str) -> str:
    return (SRC / name).read_text(encoding="utf-8")


def test_the_heatmap_holds_its_last_figure_and_is_fetched_while_folded() -> None:
    text = _text("screens/calculation_result/index.tsx")
    assert "useHeldFigure(" in text
    # 펼친 상자와 앞서 받아 두기가 같은 질의(같은 키)를 쓴다 — 지금 앱은 접힌 상자 안에 히트맵을
    # 미리 그려 둔다.
    assert text.count("heatmapQuery(") >= 3


def test_the_weekly_chart_holds_its_last_figure_only_while_its_query_is_on() -> None:
    text = _text("screens/required_shortening/index.tsx")
    assert "useHeldFigure(" in text
    assert "weeksOn ?" in text
    assert "placeholderData: keepPreviousData" in _text("screens/required_shortening/api.ts")


def test_the_chart_box_keeps_the_figure_height_even_on_error() -> None:
    for name in ("charts/PlotlyFigure.tsx", "charts/VegaFigure.tsx"):
        text = _text(name)
        assert "style={{ minHeight: height }}" in text, name
        assert "hidden={state === 'error'}" not in text, name
