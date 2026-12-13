# Purpose: HOME 주요공정 · 상세 B/N 손질이 허용한 차이 밖에서는 받은 그림 그대로임을 지킨다.

"""HOME 주요공정 · 상세 B/N 손질(갈래 L3 — 2026-12-13 HOME 차트 개선 보드 답 home-key · home-bn).

- **띠**(`home_touch.bn_thin_bars` — hc-bn-na): 상세 B/N 월 그림의 막대 역할(길 · 증감 · 값 ·
  증가 테)이 칸 가운데 아래 띠 자리(y − 9.5 · 폭 4 · 테 0)로 가고 이름 글은 2.2px 오른다. 맨 앞
  투명 표적(누름 · 풍선)은 그대로다. 질의 꼴 넷(보정 켬 · 끔 포함)에서 이 카드 줄만 뺀 응답과 견줘
  허용 밖 바뀜 0 — 허용은 막대 역할 trace 의 `y` · `width` · `marker.line`, 이름 trace 의 `y`
  뿐이다(판정 색 배열 · customdata · 풍선 글은 그대로). 합성 표본이 세우지 못하는 증가 테는 그림
  함수에 손으로 지은 줄로 본다.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any, cast

import pandas as pd
import pytest
from home_touch_support import (
    FIGURE_NAMES,
    SHAPES,
    HomeScene,
    _bottleneck_cells,
    changed_paths,
    home_blocks,
    home_scene,
    home_specs,
    outside,
    plain_values,
    specs_without,
)

from capa_simulation.api import home_touch
from capa_simulation.api.figures import spec_of
from capa_simulation.api.home_touch import TouchContext
from capa_simulation.services.securement_threshold import SecurementThresholds

THRESHOLDS = SecurementThresholds(1.095, 0.995)


@pytest.fixture(scope="module")
def scene(tmp_path_factory: pytest.TempPathFactory) -> Iterator[HomeScene]:
    """S0 장면 + 주요공정 프리셋 하나(표본 B/N 공정 — 주요공정 줄이 서게)."""
    from capa_simulation.persistence.cache import clear_global_key_process_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    with home_scene(tmp_path_factory.mktemp("home-key-bn")) as made:
        cells = _bottleneck_cells(home_blocks(made.app))
        processes = list(dict.fromkeys(process for process, _, _ in cells))
        DuckDBScenarioRepository(made.database).replace_global_key_process_presets(
            [("시험 프리셋", processes)], source="시험"
        )
        clear_global_key_process_cache()
        try:
            yield made
        finally:
            clear_global_key_process_cache()


def _without(scene: HomeScene, shape: str, monkeypatch: pytest.MonkeyPatch, ledger: str) -> Any:
    return specs_without(scene.app, scene.query(shape), monkeypatch, ledger)


def _same_except(
    before: Mapping[str, Any], after: Mapping[str, Any], allowed: Mapping[str, Sequence[str]]
) -> None:
    """덩이마다 바뀐 경로가 그 덩이 허용 목록 안 — 목록에 없는 덩이는 바뀌지 않는다."""
    assert set(before) == set(after)
    for name in before:
        moved = outside(changed_paths(before[name], after[name]), allowed.get(name, ()))
        assert not moved, (name, moved[:12])


# --------------------------------------------------------------------------- hc-bn-na 띠
def _strip_allowed(spec: Mapping[str, Any]) -> list[str]:
    found = home_touch.roles("bottleneck.months", spec)
    bars = [index for role in home_touch.BN_BAR_ROLES for index in found[role]]
    return [
        *(f"data[{index}].{field}" for index in bars for field in ("y*", "width", "marker.line*")),
        *(f"data[{index}].y*" for index in found["name"]),
    ]


@pytest.mark.parametrize("shape", SHAPES)
def test_the_bottleneck_bars_drop_to_a_strip_and_nothing_else_moves(
    scene: HomeScene, shape: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = _without(scene, shape, monkeypatch, "hc-bn-na")
    after = home_specs(scene.app, scene.query(shape))
    _same_except(before, after, {"bottleneck.months": _strip_allowed(before["bottleneck.months"])})
    old, new = before["bottleneck.months"], after["bottleneck.months"]
    found = home_touch.roles("bottleneck.months", old)
    assert found == home_touch.roles("bottleneck.months", new)
    assert found["hit"] and found["track"] and found["value"] and found["name"]
    for role in home_touch.BN_BAR_ROLES:
        for index in found[role]:
            drawn = new["data"][index]
            assert plain_values(drawn["y"]) == pytest.approx(
                [
                    value - home_touch.BN_STRIP_DROP_PX
                    for value in plain_values(old["data"][index]["y"])
                ]
            ), role
            assert drawn["width"] == home_touch.BN_STRIP_WIDTH_PX
            assert drawn["marker"]["line"]["width"] == 0
            assert drawn["marker"]["color"] == old["data"][index]["marker"]["color"]
    for index in found["name"]:
        assert plain_values(new["data"][index]["y"]) == pytest.approx(
            [value + home_touch.BN_NAME_LIFT_PX for value in plain_values(old["data"][index]["y"])]
        )
    for index in found["hit"]:
        assert new["data"][index] == old["data"][index]


def test_the_strip_stays_inside_its_row_above_the_row_rule() -> None:
    """띠(가운데 − 9.5 ± 2)는 줄 아래 금(가운데 − 14.5)과 겹치지 않고, 이름 글 자리(12px 글
    가운데)와도 떨어진다 — 「데이터 1 = 1px」 그림이라 px 셈 그대로."""
    from capa_simulation.components.home_bottleneck_figures import (
        BOTTLENECK_NAME_INK_DROP_RATIO,
        BOTTLENECK_NAME_MAX_FONT_PX,
    )
    from capa_simulation.components.home_dimensions import BOTTLENECK_DETAIL_ROW_HEIGHT_PX

    half_row = BOTTLENECK_DETAIL_ROW_HEIGHT_PX / 2
    strip_bottom = -home_touch.BN_STRIP_DROP_PX - home_touch.BN_STRIP_WIDTH_PX / 2
    strip_top = -home_touch.BN_STRIP_DROP_PX + home_touch.BN_STRIP_WIDTH_PX / 2
    name_center = (
        -BOTTLENECK_NAME_MAX_FONT_PX * BOTTLENECK_NAME_INK_DROP_RATIO + home_touch.BN_NAME_LIFT_PX
    )
    assert strip_bottom > -half_row
    assert name_center - BOTTLENECK_NAME_MAX_FONT_PX / 2 > strip_top
    assert name_center + BOTTLENECK_NAME_MAX_FONT_PX / 2 < half_row


def _bottleneck_frame(rows: Sequence[tuple[str, int, str, float, float]]) -> pd.DataFrame:
    """그림 함수 입력 — (년월, 순위, 공정, 확보율, 기준 확보율)."""
    return pd.DataFrame(
        {
            "년월": [month for month, *_ in rows],
            "생산계획년월": [int("20" + month.replace(".", "")) for month, *_ in rows],
            "순위": [rank for _, rank, *_ in rows],
            "공정": [process for _, _, process, *_ in rows],
            "확보율": [rate for *_, rate, _ in rows],
            "기준 확보율": [base for *_, base in rows],
            "확보율 증감": [(rate - base) * 100 for *_, rate, base in rows],
            "실행 비고": ["시험" if rate != base else "" for *_, rate, base in rows],
            "가용대수": [10.0 for _ in rows],
            "소요대수": [9.0 for _ in rows],
            "Wafer Capa": [24000.0 for _ in rows],
        }
    )


def test_a_hand_built_increase_ring_and_delta_also_drop_to_the_strip() -> None:
    """합성 표본이 세우지 못하는 증가 테(늘린 확보율이 막대를 자르는 띠 안)는 손으로 지은 줄로 —
    늘린 줄 · 줄인 줄 · 그대로인 줄 하나씩."""
    from capa_simulation.components.home_figures import build_bottleneck_detail_figures

    frame = _bottleneck_frame(
        [
            ("26.12", 1, "DEMO-RAISED", 1.20, 1.00),
            ("26.12", 2, "DEMO-LOWERED", 0.90, 1.10),
            ("26.12", 3, "DEMO-SAME", 1.05, 1.05),
        ]
    )
    _, months = build_bottleneck_detail_figures(
        monthly_bottleneck_details=frame, month_labels=["26.12"], thresholds=THRESHOLDS
    )
    source = spec_of(months)
    found = home_touch.roles("bottleneck.months", source)
    assert found["ring"] and found["delta"], found
    touched = home_touch.bn_thin_bars(source, cast(TouchContext, None))
    assert not outside(changed_paths(source, touched), _strip_allowed(source))
    for role in home_touch.BN_BAR_ROLES:
        for index in found[role]:
            assert touched["data"][index]["width"] == home_touch.BN_STRIP_WIDTH_PX
            assert touched["data"][index]["marker"]["line"]["width"] == 0


def test_only_the_bottleneck_months_block_carries_the_strip_row() -> None:
    rows = [touch for touch in home_touch.TOUCHES_L3 if touch.ledger == "hc-bn-na"]
    assert [touch.block for touch in rows] == ["bottleneck.months"]
    assert "bottleneck.months" in FIGURE_NAMES
