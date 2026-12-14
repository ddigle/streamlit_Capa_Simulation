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

import html
import json
import re
from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from types import SimpleNamespace
from typing import Any, cast

import pandas as pd
import pytest
from home_touch_support import (
    FIGURE_NAMES,
    SHAPES,
    HomeScene,
    _bottleneck_cells,
    changed_paths,
    figure_specs,
    home_blocks,
    home_scene,
    home_specs,
    outside,
    plain_values,
    specs_without,
)

from capa_simulation.api import home_touch, home_view
from capa_simulation.api.figures import spec_of
from capa_simulation.api.home_touch import TouchContext
from capa_simulation.design import tokens
from capa_simulation.services.securement_threshold import SecurementThresholds

THRESHOLDS = SecurementThresholds(1.095, 0.995)
WIDTH = home_view.HOME_LABEL_WIDTH_PX
# 주요공정 라벨 그림 표 머리 글(그림 함수 `build_key_process_heatmap_figures` 가 다는 글 그대로).
KEY_PROCESS_HEAD = "<b>주요공정</b>"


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


# --------------------------------------------------------------------------- hc-key-na 첫 부족
def _key_context(
    rows: Sequence[tuple[str, int, float]],
    processes: Sequence[str],
    *,
    calculated: Sequence[int],
    thresholds: SecurementThresholds = THRESHOLDS,
    labels: Any = None,
    width: int = WIDTH,
) -> TouchContext:
    """그림 함수 · 손질이 읽는 몫만 — (공정, 달, 확보율) 줄 · 고른 공정 · 계산 달."""
    from capa_simulation.components.process_labels import ProcessLabels
    from capa_simulation.services.month_columns import month_label

    rates = pd.DataFrame(
        {
            "생산계획년월": [month for _, month, _ in rows],
            "공정": [process for process, _, _ in rows],
            "확보율": [rate for _, _, rate in rows],
            "가용대수": [1.0 for _ in rows],
            "소요대수": [1.0 for _ in rows],
        }
    )
    months = sorted({month for _, month, _ in rows} | set(calculated))
    done = SimpleNamespace(
        securement_rate=rates,
        applied_key_processes=list(processes),
        month_labels=[month_label(month) for month in months],
        calculated_months=set(calculated),
        thresholds=thresholds,
        labels=labels or ProcessLabels(),
    )
    return TouchContext(
        done=cast(Any, done),
        frames=cast(Any, None),
        mode="light",
        today=date(2026, 12, 14),
        label_width=width,
    )


def _key_labels(ctx: TouchContext) -> dict[str, Any]:
    """그림 함수로 지은 라벨 그림에 라벨 칸 200 손질(hc-frame-na)까지 건 것 — 이 카드의 「전」."""
    from capa_simulation.components.home_figures import build_key_process_heatmap_figures

    done = ctx.done
    figure, _ = build_key_process_heatmap_figures(
        securement_rate=done.securement_rate,
        key_processes=done.applied_key_processes,
        month_labels=done.month_labels,
        thresholds=done.thresholds,
        process_labels=done.labels,
    )
    return home_touch.fit_labels(spec_of(figure), ctx, block="key_process.labels")


def _notes(spec: Mapping[str, Any]) -> list[dict[str, Any]]:
    return list((spec.get("layout") or {}).get("annotations") or [])


def _first_short_rows(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[float, str]:
    """더한 주석(머리 빼고) — 줄 가운데 y → 「■ 26.12」 의 달 글."""
    added = _notes(after)[len(_notes(before)) :]
    assert added and added[0]["text"] == home_touch.KEY_FIRST_SHORT_HEAD
    return {
        round(float(note["y"]), 9): html.unescape(re.sub(r"<[^>]+>", "", note["text"])).split()[-1]
        for note in added[1:]
    }


def _check_key_touch(before: Mapping[str, Any], after: Mapping[str, Any]) -> None:
    """허용 밖 바뀜 0 — 주석 앞 몫(받은 주석)은 `text` · `x` 만, 그 뒤는 더한 주석, 그 밖은
    그대로."""
    old, new = _notes(before), _notes(after)
    assert len(new) >= len(old)
    moved = outside(changed_paths(old, new[: len(old)]), ("[*].text", "[*].x"))
    assert not moved, moved
    rest = [
        changed_paths(
            {**before, "layout": {**before["layout"], "annotations": None}},
            {**after, "layout": {**after["layout"], "annotations": None}},
        )
    ]
    assert rest == [[]]
    for note in new[len(old) :]:
        assert (note["xref"], note["yref"], note["xanchor"]) == ("paper", "paper", "center")
        assert note["font"]["size"] == home_touch.KEY_FIRST_SHORT_FONT_PX


def test_the_first_short_month_is_the_first_calculated_month_judged_short() -> None:
    """과거 실적 달의 부족은 셈 밖 · 판정은 달 예외 기준(그 달 기준이면 경고) · 확보율이 빈 달은
    건너뜀 · 부족이 없는 줄은 빈칸."""
    exception = SecurementThresholds(1.095, 0.995, monthly=((202701, 1.0, 0.9),))
    ctx = _key_context(
        [
            ("DEMO-PAST", 202611, 0.80),
            ("DEMO-PAST", 202612, 1.20),
            ("DEMO-PAST", 202702, 0.95),
            ("DEMO-EXC", 202612, float("nan")),
            ("DEMO-EXC", 202701, 0.95),
            ("DEMO-EXC", 202702, 0.97),
            ("DEMO-NONE", 202612, 1.20),
            ("DEMO-NONE", 202701, 1.00),
        ],
        ["DEMO-PAST", "DEMO-EXC", "DEMO-NONE"],
        calculated=[202612, 202701, 202702],
        thresholds=exception,
    )
    assert home_touch.key_first_shorts(ctx) == {"DEMO-PAST": 202702, "DEMO-EXC": 202702}
    before = _key_labels(ctx)
    after = home_touch.key_first_short(before, ctx)
    _check_key_touch(before, after)
    names = [
        note for note in _notes(after)[: len(_notes(before))] if note["text"].startswith("DEMO")
    ]
    shorts = _first_short_rows(before, after)
    by_name = {note["text"]: shorts.get(round(float(note["y"]), 9)) for note in names}
    assert by_name == {"DEMO-PAST": "27.02", "DEMO-EXC": "27.02", "DEMO-NONE": None}
    marks = [note["text"] for note in _notes(after)[len(_notes(before)) + 1 :]]
    assert all(
        f'<span style="color:{tokens.STATUS_SHORTAGE}">■</span> <b>' in text for text in marks
    )
    # 표 머리 「주요공정」 도 제 칸(이름 칸) 가운데에 선다 — 「첫 부족」 머리와 나란히.
    [head] = [note for note in _notes(after) if note["text"] == KEY_PROCESS_HEAD]
    [received] = [note for note in _notes(before) if note["text"] == KEY_PROCESS_HEAD]
    assert float(received["x"]) == pytest.approx(0.5)
    assert float(head["x"]) == pytest.approx((WIDTH - home_touch.KEY_FIRST_SHORT_PX) / 2 / WIDTH)


@pytest.mark.parametrize(
    "name",
    [
        "DEMO-A",
        "DEMO 아주 긴 이름의 주요공정 Compression Mold Line",
        "A & B <공정> " * 4,
        "DEMO_WAFER_INSPECTION_MAIN_LINE",
        "M" * 30,
        "W" * 30,
    ],
    ids=["short", "long", "escaped", "upper", "m", "w"],
)
def test_the_name_fits_its_column_and_never_meets_the_first_short_month(name: str) -> None:
    """이름은 잰 글꼴 폭(`_table_label_width_units` — 글꼴마다 잰 가장 넓은 폭, 브라우저 실측보다
    넓게 잡음)으로 왼쪽 칸 안쪽 여백 안이고, 첫 부족 글은 넉넉한 셈(`table_text_max_width_px`)
    으로도 그 끝 밖에서 선다 — 대문자 · 넓은 글자 이름(브라우저에서 반각 0.6 셈 줄임이 12.8px
    덮던 꼴)도."""
    from capa_simulation.components.home_dimensions import (
        KEY_PROCESS_NAME_FONT_SIZE_PX,
        KEY_PROCESS_NAME_INSET_PX,
    )
    from capa_simulation.components.home_figure_common import _table_label_width_units
    from capa_simulation.components.plotly_layout import table_text_max_width_px

    ctx = _key_context(
        [(name, 202612, 0.5), ("DEMO-B", 202612, 1.5)], [name, "DEMO-B"], calculated=[202612]
    )
    before = _key_labels(ctx)
    after = home_touch.key_first_short(before, ctx)
    _check_key_touch(before, after)
    names_px = WIDTH - home_touch.KEY_FIRST_SHORT_PX
    drawn = _notes(after)[1]
    text = html.unescape(drawn["text"])
    assert text == name or (text.endswith("…") and name.startswith(text[:-1]))
    name_right = (
        float(drawn["x"]) * WIDTH
        + _table_label_width_units(text) * KEY_PROCESS_NAME_FONT_SIZE_PX / 2
    )
    [short] = _notes(after)[len(_notes(before)) + 1 :]
    short_left = (
        float(short["x"]) * WIDTH
        - table_text_max_width_px(short["text"], home_touch.KEY_FIRST_SHORT_FONT_PX) / 2
    )
    assert name_right <= names_px - KEY_PROCESS_NAME_INSET_PX + 1e-9
    assert short_left >= names_px - KEY_PROCESS_NAME_INSET_PX
    head = _notes(after)[len(_notes(before))]
    assert float(head["x"]) * WIDTH + table_text_max_width_px(head["text"], 12) / 2 <= WIDTH


def test_no_key_process_keeps_the_notice_and_adds_nothing() -> None:
    ctx = _key_context([("DEMO-A", 202612, 0.5)], [], calculated=[202612])
    before = _key_labels(ctx)
    assert home_touch.key_first_short(before, ctx) == before


@pytest.mark.parametrize("shape", SHAPES)
def test_the_key_labels_answer_the_first_short_month_the_marks_judge(
    scene: HomeScene, shape: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """응답 길 — 이 카드 줄만 뺀 응답과 견줘 허용 밖 바뀜 0, 줄마다 첫 부족 달 = marks 가 판정한 그
    공정 칸(계산 달 — 판정이 있는 칸) 가운데 가장 앞 부족 칸의 달."""
    before = _without(scene, shape, monkeypatch, "hc-key-na")
    blocks = home_blocks(scene.app, scene.query(shape))
    after = figure_specs(blocks)
    _same_except(before, after, {"key_process.labels": ("layout.annotations",)})
    _check_key_touch(before["key_process.labels"], after["key_process.labels"])
    marks = blocks["home/marks"]
    labels = blocks["home/axis"]["month_labels"]
    first: dict[str, int] = {}
    for m, process, verdict, *_ in marks["key"]:
        if verdict == "shortage" and (process not in first or m < first[process]):
            first[process] = m
    if shape == "execution":
        assert first, "보정 켬 판에 부족 칸이 없다 — 장면이 첫 계산 달 B/N 을 80% 로 내린다"
    shorts = _first_short_rows(before["key_process.labels"], after["key_process.labels"])
    assert sorted(shorts.values()) == sorted(labels[m] for m in first.values())


# --------------------------------------------------------------------------- hc-bn-da 접기
def _hits(block: Mapping[str, Any]) -> list[tuple[str, float, Any]]:
    """표적 막대 점 — (달 글, 위 기준 칸 가운데 px, customdata) 차례대로."""
    found = home_touch.roles("bottleneck.months", block)
    [hit] = found["hit"]
    trace = block["data"][hit]
    height = float(block["layout"]["height"])
    return [
        (str(custom[0]), round(height - float(y), 6), custom)
        for y, custom in zip(plain_values(trace["y"]), trace["customdata"], strict=True)
    ]


def _rank_notes(block: Mapping[str, Any]) -> dict[str, float]:
    """라벨 그림 순위 글 → 위 기준 px(종이 좌표 y 를 그림 높이로)."""
    height = float(block["layout"]["height"])
    return {
        str(note["text"]): round((1 - float(note["y"])) * height, 6)
        for note in _notes(block)
        if str(note.get("text", "")).isdigit()
    }


def _role_points(block: Mapping[str, Any], height: float) -> dict[str, list[str]]:
    """그림 역할(표적 밖 — 막대 넷 · 이름 글)마다 위 기준 `height` 안 점 — 점마다 그 trace 의
    점 칸(`y` 는 위 기준 px) · 공통 칸(폭 · 테 · 글꼴 …)을 한 줄 JSON 으로, 차례 없이."""
    figure_height = float(block["layout"]["height"])
    found = home_touch.roles("bottleneck.months", block)
    points: dict[str, list[str]] = {}
    for role in (*home_touch.BN_BAR_ROLES, "name"):
        rows: list[str] = []
        for index in found[role]:
            trace = dict(block["data"][index])
            marker = dict(trace.pop("marker", None) or {})
            ys = [figure_height - float(value) for value in plain_values(trace.pop("y"))]
            arrays: dict[str, list[Any]] = {
                field: plain_values(trace.pop(field))
                for field in ("x", "base", "text")
                if isinstance(trace.get(field), list | Mapping)
            }
            if isinstance(marker.get("color"), list):
                arrays["marker.color"] = list(marker.pop("color"))
            shared = json.dumps({**trace, "marker": marker}, sort_keys=True, default=str)
            for at, top in enumerate(ys):
                if top < height:
                    point = {field: values[at] for field, values in arrays.items()}
                    rows.append(json.dumps([shared, round(top, 6), point], default=str))
        points[role] = sorted(rows)
    return points


@pytest.mark.parametrize("shape", SHAPES)
def test_the_fold_block_carries_the_fold_geometry_and_no_pair_when_ranks_fit(
    scene: HomeScene, shape: str
) -> None:
    from capa_simulation.components.home_dimensions import (
        BOTTLENECK_DETAIL_HEADER_HEIGHT_PX,
        BOTTLENECK_DETAIL_ROW_HEIGHT_PX,
    )

    blocks = home_blocks(scene.app, scene.query(shape))
    ranks = max(row[-1] for row in blocks["home/marks"]["bn"])
    assert blocks["home/bottleneck.fold"] == {
        "head": BOTTLENECK_DETAIL_HEADER_HEIGHT_PX,
        "row": BOTTLENECK_DETAIL_ROW_HEIGHT_PX,
        "fold_rank": home_touch.BN_FOLD_RANK,
        "ranks": ranks,
        "height": BOTTLENECK_DETAIL_HEADER_HEIGHT_PX
        + home_touch.BN_FOLD_RANK * BOTTLENECK_DETAIL_ROW_HEIGHT_PX,
    }
    pair = {"home/bottleneck.labels.fold", "home/bottleneck.months.fold"}
    assert (pair <= set(blocks)) == (ranks > home_touch.BN_FOLD_RANK)


@pytest.mark.parametrize("shape", ["base", "execution", "gap"])
def test_the_folded_pair_keeps_the_top_rows_where_the_received_figure_has_them(
    scene: HomeScene, shape: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """표본 순위가 접는 순위(10)를 넘지 않아 접는 순위를 2 로 낮춰 응답 길을 돈다 — 짝의 줄은
    순위 ≤ 2 뿐이고, 그 줄의 칸 가운데 px · 풍선 칸 · 순위 글 px 가 받은 덩이와 같으며, 설정 ·
    누름 꼴도 같다. 받은 덩이에 건 손질은 짝에도 같이 걸린다 — 역할 trace 마다 공통 칸과 위 열
    줄 점이 받은 덩이와 같다(카드 값을 박지 않아 어느 카드 줄을 걷어도 같은 셈)."""
    from capa_simulation.components.home_dimensions import (
        BOTTLENECK_DETAIL_HEADER_HEIGHT_PX,
        BOTTLENECK_DETAIL_ROW_HEIGHT_PX,
    )

    fold = 2
    monkeypatch.setattr(home_touch, "BN_FOLD_RANK", fold)
    blocks = home_blocks(scene.app, scene.query(shape))
    ranks = max(row[-1] for row in blocks["home/marks"]["bn"])
    assert ranks > fold, "표본 상세 B/N 순위가 둘 이하 — 접는 순위를 더 낮춰야 한다"
    full, pair = blocks["home/bottleneck.months"], blocks["home/bottleneck.months.fold"]
    height = BOTTLENECK_DETAIL_HEADER_HEIGHT_PX + fold * BOTTLENECK_DETAIL_ROW_HEIGHT_PX
    assert pair["layout"]["height"] == height == blocks["home/bottleneck.fold"]["height"]
    assert blocks["home/bottleneck.labels.fold"]["layout"]["height"] == height
    kept = [hit for hit in _hits(full) if hit[1] < height]
    assert kept and _hits(pair) == kept
    for name in ("labels", "months"):
        received, folded = blocks[f"home/bottleneck.{name}"], blocks[f"home/bottleneck.{name}.fold"]
        assert folded["config"] == received["config"]
        assert folded["chart"] == received["chart"]
    labels = _rank_notes(blocks["home/bottleneck.labels.fold"])
    assert labels == {
        rank: px
        for rank, px in _rank_notes(blocks["home/bottleneck.labels"]).items()
        if int(rank) <= fold
    }
    # 겹층 칸(marks — 받은 덩이에서 잼)의 위 두 줄 자리가 짝 칸 자리와 같다.
    top = [row for row in blocks["home/marks"]["bn"] if row[-1] <= fold]
    assert sorted((row[5] + row[7] / 2) for row in top) == sorted(hit[1] for hit in _hits(pair))
    # 받은 덩이에 건 손질이 짝에도 같이 걸렸다 — 어느 카드 줄을 걷어도 같은 셈이다.
    assert _role_points(pair, height) == _role_points(full, height)


def test_the_fold_lines_add_blocks_only_and_leave_every_other_block_alone(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(home_touch, "BN_FOLD_RANK", 2)
    with_fold = home_blocks(scene.app, scene.query("execution"))
    kept = tuple(extra for extra in home_touch.EXTRA_BLOCKS if extra.ledger != "hc-bn-da")
    monkeypatch.setattr(home_touch, "EXTRA_BLOCKS", kept)
    without = home_blocks(scene.app, scene.query("execution"))
    added = set(with_fold) - set(without)
    assert added == {
        "home/bottleneck.fold",
        "home/bottleneck.labels.fold",
        "home/bottleneck.months.fold",
    }
    assert {name: with_fold[name] for name in without} == without


class _Frames:
    """요청 프레임 칸 흉내 — 상세 B/N 표와 한 번 짓기 칸(`home_view.Frames._once` 꼴)."""

    def __init__(self, table: pd.DataFrame) -> None:
        self.table = table
        self.held: dict[str, Any] = {}

    def bottleneck_details(self) -> pd.DataFrame:
        return self.table

    def _once(self, name: str, build: Any) -> Any:
        if name not in self.held:
            self.held[name] = build()
        return self.held[name]


def test_the_pair_draws_only_ranks_within_the_fold_and_none_when_ranks_fit() -> None:
    """함수 길 — 스무 순위 표에서 짝은 순위 ≤ 10 줄만 그리고, 열 순위 표에서는 짓지 않는다."""
    rows = [
        (month, rank, f"DEMO-P{rank:02d}", 0.9 + rank / 100, 0.9 + rank / 100)
        for month in ("26.12", "27.01")
        for rank in range(1, 21)
    ]
    frame = _bottleneck_frame(rows)

    def context(table: pd.DataFrame) -> TouchContext:
        from capa_simulation.components.process_labels import ProcessLabels

        done = SimpleNamespace(
            month_labels=["26.12", "27.01"],
            thresholds=THRESHOLDS,
            labels=ProcessLabels(),
            year_total_labels=(),
            past_month_labels=set(),
        )
        return TouchContext(
            done=cast(Any, done),
            frames=cast(Any, _Frames(table)),
            mode="light",
            today=date(2026, 12, 14),
            label_width=WIDTH,
        )

    ctx = context(frame)
    assert home_touch.bn_rank_count(ctx) == 20
    pair = home_touch.bn_fold_pair(ctx)
    assert pair is not None
    labels, months = pair
    names = {custom[1] for _, _, custom in _hits(months)}
    assert names == {f"DEMO-P{rank:02d}" for rank in range(1, home_touch.BN_FOLD_RANK + 1)}
    assert sorted(_rank_notes(labels), key=int) == [
        str(rank) for rank in range(1, home_touch.BN_FOLD_RANK + 1)
    ]
    assert home_touch.bn_fold_pair(ctx) is pair
    ten = context(frame.loc[frame["순위"] <= home_touch.BN_FOLD_RANK])
    assert home_touch.bn_fold_pair(ten) is None
    assert home_touch.bn_fold({"bottleneck.months": None}, ten) is None
