# Purpose: 새 서버 HOME B/N Top 5 가 지금 앱 그림 그대로인지와 막대 키보드 자리를 고정한다.

"""새 서버 HOME B/N Top 5 — 지금 앱(Streamlit)과 같은 그림 함수가 지은 월 그림 하나.

달이 가로로 펼쳐지고(월 그림 폭 = 달 수 × 달 칸 폭) 달 칸마다 B/N 공정 막대 다섯 이하가 순위
차례로 나란히 선다. `home/top5.keys` 는 그 막대마다 보이지 않는 단추 자리 — 한 달의 자리는 위 ·
높이가 같고 왼쪽만 다르다. 장면은 `test_web_home_scenes` 의 빈 저장소(내장 시드 공식버전)다.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import test_web_home_scenes as scenes
from test_web_home_scenes import Scene, _bootstrapped

from capa_simulation.design import tokens
from capa_simulation.process_detail_state import HOME_CELL_LINK_FIELDS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fp_core  # noqa: E402

scene = scenes.scene
TOP5 = "B/N Capa Top 5"
COLUMN = tokens.MONTH_COLUMN_WIDTH_PX


def _decoded(value: Any) -> Any:
    if isinstance(value, dict):
        if {"dtype", "bdata"} <= set(value):
            return fp_core.decode_bdata(value)
        return {key: _decoded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_decoded(item) for item in value]
    return value


def _bars(figure: dict[str, Any]) -> list[tuple[float, list[Any]]]:
    """Top 5 값 막대(같은 이름 trace 모두 — 확보율 보정 달은 둘째 trace)의 (x, customdata 행)."""
    bars = [
        (float(x), list(row))
        for trace in figure["data"]
        if trace.get("name") == TOP5
        for x, row in zip(trace["x"], trace["customdata"], strict=True)
    ]
    return sorted(bars, key=lambda item: item[0])


def test_the_top5_is_one_month_figure_with_five_standing_bars_side_by_side_per_month(
    scene: Scene,
) -> None:
    blocks = _bootstrapped(scene)
    labels = blocks["home/axis"]["month_labels"]
    months = _decoded(blocks["home/lob.months"])
    assert all(trace.get("orientation") != "h" for trace in months["data"])
    traces = [trace for trace in months["data"] if trace.get("name") == TOP5]
    assert traces and {(t["xaxis"], t["yaxis"]) for t in traces} == {("x2", "y2")}
    layout = months["layout"]
    assert layout["width"] == len(labels) * COLUMN
    assert list(layout["xaxis2"]["range"]) == [-0.5, len(labels) - 0.5]
    by_month: dict[int, list[float]] = defaultdict(list)
    for x, _row in _bars(months):
        month = round(x)
        assert 0 <= month < len(labels) and abs(x - month) < 0.5
        by_month[month].append(x)
    assert by_month and all(1 <= len(xs) <= 5 for xs in by_month.values())
    # 막대가 선 달 칸의 수가 여럿 — 달이 한 그림 안에서 가로로 이어진다.
    assert len(by_month) > 1


def test_each_top5_key_sits_on_its_bar_and_a_months_keys_share_one_row(scene: Scene) -> None:
    blocks = _bootstrapped(scene)
    months = _decoded(blocks["home/lob.months"])
    keys = blocks["home/top5.keys"]["items"]
    linked = [(x, row) for x, row in _bars(months) if row[-len(HOME_CELL_LINK_FIELDS)] is not None]
    assert keys and len(keys) == len(linked)
    rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for key, (x, row) in zip(keys, linked, strict=True):
        assert abs(key["left"] + key["width"] / 2 - (x + 0.5) * COLUMN) < 1e-6
        assert key["link"] == row[-len(HOME_CELL_LINK_FIELDS) :]
        assert key["label"].startswith(f"{row[0]} · {row[1]} · 확보율 ")
        rows[str(row[0])].append(key)
    assert len({key["top"] for key in keys}) == 1
    assert len({key["height"] for key in keys}) == 1
    for month_keys in rows.values():
        assert len(month_keys) <= 5
        lefts = [key["left"] for key in month_keys]
        assert lefts == sorted(lefts) and len(set(lefts)) == len(lefts)
        column = int(lefts[0] // COLUMN)
        assert lefts[-1] + month_keys[-1]["width"] <= (column + 1) * COLUMN
