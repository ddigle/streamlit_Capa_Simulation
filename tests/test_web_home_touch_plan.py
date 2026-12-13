# Purpose: HOME 계획 세부수량 · 시나리오 비교 덤벨 손질(L2a)이 허용한 차이만 내는지 지킨다.

"""HOME 차트 손질 L2a(`api.home_touch` 의 L2a 묶음).

- 계획 세부수량(`plan_detail.months`): 라 값 글 오른쪽 맞춤(`plan_right_align`) · 나 빈 칸 「–」
  (`plan_blanks`) · 다 차이 보기 칸 바탕(`plan_diff_tint`).
- 시나리오 비교 덤벨(`dumbbell`): 가 차이 없는 줄 빼기(`comparison_rows` · `dumbbell_note`) · 다
  차이 값 열(`dumbbell_column`) · 라 화살표 · 줄 안내선(`dumbbell_arrows`).
- **장면 시험**(`home_scene` — 내장 시드 · 비교 짝 계획 절반): 그 카드 줄 하나만 뺀 응답
  (`specs_without`)과 견줘 그 덩이의 허용한 경로 밖 · 다른 덩이 바뀜 0 을 질의 꼴 넷에서 본다.
- **함수 시험**: 합성 표(없음 · 0 · 작은 값 · 줄어든 칸 · 과거 달 · 연 합계 · 비교에만 있는 줄 ·
  넘치는 긴 값 · 찌꺼기 줄 · 비교 0)를 지금 그림 함수로 그린 뒤 손질을 건다(맥락은 가짜 `frames` ·
  `done`). 배열 길이가 바뀌면 `changed_paths` 는 그 배열 경로 하나만 내므로 앞 칸(원래 점 · 도형)이
  그대로인지는 따로 본다.
- 표본 고유 수를 박지 않는다 — 기대값은 합성 표 · 응답에서 센다.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import date
from types import SimpleNamespace
from typing import Any, cast

import pandas as pd
import pytest
from home_touch_support import (
    SHAPES,
    HomeScene,
    changed_paths,
    home_scene,
    home_specs,
    outside,
    specs_without,
)

from capa_simulation.api import home_touch, home_view
from capa_simulation.api.home_touch import Spec, TouchContext
from capa_simulation.design import theme, tokens


@pytest.fixture(scope="module")
def scene(tmp_path_factory: pytest.TempPathFactory) -> Iterator[HomeScene]:
    with home_scene(tmp_path_factory.mktemp("home-touch-plan")) as made:
        yield made


def _only_allowed(
    scene: HomeScene,
    monkeypatch: pytest.MonkeyPatch,
    ledger: str,
    block: str,
    allowed: Callable[[Spec], Sequence[str]],
) -> list[tuple[Spec, Spec]]:
    """질의 꼴 넷에서 그 카드 줄만 뺀 응답(전)과 지금 응답(후)을 견준다 — 그 덩이는 허용 경로 밖
    바뀜 0, 다른 덩이는 바뀜 0. 그 덩이의 (전, 후) 짝을 돌려준다."""
    pairs: list[tuple[Spec, Spec]] = []
    for shape in SHAPES:
        query = scene.query(shape)
        before = specs_without(scene.app, query, monkeypatch, ledger)
        after = home_specs(scene.app, query)
        assert set(before) == set(after), shape
        for name in after:
            paths = changed_paths(before[name], after[name])
            if name == block:
                assert not outside(paths, allowed(after[name])), (shape, outside(paths, []))
                pairs.append((before[name], after[name]))
            else:
                assert paths == [], (shape, name, paths[:5])
    return pairs


def _in_mode(mode: str, build: Callable[[], Any]) -> Any:
    with theme.pinned_mode(cast(Any, mode)):
        return build()


def _light(name: str) -> str:
    """밝음 테마의 토큰 값."""
    return str(_in_mode("light", lambda: getattr(tokens, name)))


def _context(done: Any, tables: Any, mode: str, notes: dict[str, Any] | None = None) -> Any:
    return TouchContext(
        done=cast(Any, done),
        frames=cast(Any, SimpleNamespace(plan_detail=lambda: tables)),
        mode=cast(Any, mode),
        today=date(2026, 12, 14),
        label_width=260,
        notes=dict(notes or {}),
    )


def _blend(base: str, top: str, alpha: float) -> str:
    """불투명 바탕 위에 `top` 을 `alpha` 로 얹은 색(#RRGGBB)."""
    low = [int(base.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    high = [int(top.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    mixed = [round(b * (1 - alpha) + t * alpha) for b, t in zip(low, high, strict=True)]
    return "#" + "".join(f"{value:02X}" for value in mixed)


# --------------------------------------------------------------------------- 합성 계획 세부수량
# 26.10 은 과거 달(견줄 짝 없음), 27.03 은 표에 열이 없는 달, 26년 · 27년 은 연 합계 칸이다.
MONTHS = ("26.10", "26.11", "26.12", "26년", "27.01", "27.02", "27.03", "27년")
PAST = frozenset({"26.10"})
GAP = frozenset({"26.11", "26.12", "27.01", "27.02", "27.03"})
YEARS = ("26년", "27년")
DIMS = ("제품정보", "Stack")
NAN = float("nan")
# 줄마다 (제품, Stack, 달 → 값). 없음은 NaN, 0 은 0, 0.3 은 「0K」 로 적히는 작은 값이다.
CURRENT_ROWS = (
    ("DEMO-A", "8H", {"26.10": 50.0, "26.11": 100.0, "26.12": 120.0, "27.01": NAN, "27.02": 0.0}),
    ("DEMO-B", "8H", {"26.10": NAN, "26.11": 0.3, "26.12": 80.0, "27.01": 90.0, "27.02": 95.0}),
    ("DEMO-D", "12H", {"26.10": NAN, "26.11": NAN, "26.12": NAN, "27.01": 40.0, "27.02": 45.0}),
)
COMPARISON_ROWS = (
    ("DEMO-A", "8H", {"26.11": 110.0, "26.12": 60.0, "27.01": NAN, "27.02": 0.0}),
    ("DEMO-B", "8H", {"26.11": 0.3, "26.12": 80.2, "27.01": 50.0, "27.02": 95.0}),
    ("DEMO-D", "12H", {"26.11": NAN, "26.12": NAN, "27.01": 40.0, "27.02": 40.0}),
    # 비교에만 있는 줄 — 현재 쪽은 비어 있다.
    ("DEMO-C", "16H", {"26.11": NAN, "26.12": 15.0, "27.01": 15.0, "27.02": NAN}),
)
# 넘치는 긴 값(자르는 축에 따로 서는 글).
WIDE_VALUE = 123_456_789.0


def _frame(rows: Sequence[tuple[str, str, Mapping[str, float]]]) -> pd.DataFrame:
    months = [month for month in MONTHS if month not in YEARS and month != "27.03"]
    return pd.DataFrame(
        {
            "제품정보": [product for product, _, _ in rows],
            "Stack": [stack for _, stack, _ in rows],
            **{month: [values.get(month, NAN) for _, _, values in rows] for month in months},
        }
    )


def _plan_case(
    view: str = home_view.TABLE_VIEW_VALUE,
    mode: str = "light",
    *,
    wide: bool = False,
) -> tuple[Spec, Any]:
    """합성 표를 지금 그림 함수(`build_plan_detail_figures`)로 그린 월 칸 그림 spec 과 가짜 맥락.
    `view` 가 값이 아니면 비교와 줄을 맞춘 차이 보기 판이다(`Frames.plan_detail` 과 같은 길)."""
    from capa_simulation.components.home_figures import build_plan_detail_figures
    from capa_simulation.components.home_summary_workbook import PlanDetailTables
    from capa_simulation.services.dashboard import (
        add_detail_year_totals,
        align_detail_with_comparison,
    )

    current = _frame(CURRENT_ROWS)
    if wide:
        current.loc[0, "26.12"] = WIDE_VALUE
    compared = view != home_view.TABLE_VIEW_VALUE
    aligned = None
    sides = None
    if compared:
        current, aligned = align_detail_with_comparison(
            current, _frame(COMPARISON_ROWS), list(DIMS)
        )
        sides = home_view.one_side_rows(current, aligned, GAP)
    tables = PlanDetailTables(
        detail=add_detail_year_totals(current, list(DIMS), YEARS),
        dimensions=DIMS,
        comparison_detail=aligned,
        row_sides=sides,
        percent=view == home_view.TABLE_VIEW_PERCENT,
    )
    done = SimpleNamespace(
        month_labels=list(MONTHS),
        year_total_labels=list(YEARS),
        gap_month_labels=GAP,
        past_month_labels=PAST,
        values={"applied_comparison_revision_id": "demo-revision" if compared else None},
        query=SimpleNamespace(plan_view=view, lob_view=home_view.TABLE_VIEW_VALUE, mode=mode),
    )

    def build() -> Spec:
        _labels, months = build_plan_detail_figures(
            production_detail=tables.detail,
            month_labels=list(MONTHS),
            detail_dimensions=list(DIMS),
            comparison_detail=tables.comparison_detail,
            year_total_labels=YEARS,
            gap_month_labels=GAP,
            past_month_labels=PAST,
            row_sides=tables.row_sides,
            percent=tables.percent,
        )
        return home_touch.specs_of({"m": months})["m"] or {}

    return _in_mode(mode, build), _context(done, tables, mode)


def _touch(spec: Spec, ctx: Any, *functions: Callable[[Spec, Any], Spec]) -> Spec:
    """손질을 차례로 건다(테마 핀 안 — 토큰을 그 테마로 읽음)."""

    def run() -> Spec:
        out = spec
        for function in functions:
            out = function(out, ctx)
        return out

    result: Spec = _in_mode(ctx.mode, run)
    return result


def _value_index(spec: Spec) -> int:
    [index] = home_touch.roles("plan_detail.months", spec)["value_text"]
    return index


def _grid(ctx: Any) -> tuple[float, float]:
    """(머리 높이, 줄 높이) — 그림 함수와 같은 셈."""
    from capa_simulation.components.home_dimensions import (
        lower_delta_row_height,
        table_row_height,
    )
    from capa_simulation.components.home_plan_detail_figures import (
        DETAIL_HEADER_FONT_SIZE_PX,
        DETAIL_VALUE_FONT_SIZE_PX,
    )

    return (
        table_row_height(DETAIL_HEADER_FONT_SIZE_PX),
        lower_delta_row_height(DETAIL_VALUE_FONT_SIZE_PX),
    )


def _row_of(y: float, ctx: Any) -> int:
    header, row = _grid(ctx)
    return math.floor((y - header) / row)


def _blank_cells(ctx: Any) -> set[tuple[int, int]]:
    """데이터에서 센 빈 칸(칸, 줄) — 열이 없는 달 · 없음 · 0(연 합계는 그 해 달이 모두 없으면 0)."""
    detail = ctx.frames.plan_detail().detail
    out: set[tuple[int, int]] = set()
    for column, month in enumerate(MONTHS):
        for row in range(len(detail)):
            value = detail[month].iloc[row] if month in detail.columns else NAN
            if pd.isna(value) or float(value) == 0:
                out.add((column, row))
    return out


def _delta_cells(spec: Spec, ctx: Any) -> set[tuple[int, int]]:
    """그림이 증감 주석을 적은 칸(칸, 줄) — 주석 자리(paper)에서 거꾸로 셈."""
    header, row = _grid(ctx)
    height = float(spec["layout"]["height"])
    out: set[tuple[int, int]] = set()
    for note in spec["layout"].get("annotations") or []:
        column = math.floor(float(note["x"]) * len(MONTHS) + 1e-9)
        top = (1 - float(note["y"])) * height
        out.add((column, round((top - header) / row)))
    return out


# --------------------------------------------------------------------------- 합성 덤벨
def _dumbbell_frame(rows: Sequence[tuple[str, float, float]]) -> pd.DataFrame:
    from capa_simulation.components.plan_comparison_dumbbell import (
        COMPARISON_NAME,
        CURRENT_NAME,
        DIFFERENCE_COLUMN,
        ROW_LABEL_COLUMN,
    )

    return pd.DataFrame(
        {
            ROW_LABEL_COLUMN: [label for label, _, _ in rows],
            CURRENT_NAME: [current for _, current, _ in rows],
            COMPARISON_NAME: [comparison for _, _, comparison in rows],
            DIFFERENCE_COLUMN: [current - comparison for _, current, comparison in rows],
        }
    )


# 차이 큰 순(`plan_comparison_rows` 꼴) — 줄어든 줄 · 늘어난 줄 · 새로 생긴 줄(비교 0) · 작은 차이.
DUMBBELL_ROWS = (
    ("DEMO-A · 8H", 11_000.0, 12_000.0),
    ("DEMO-B · 12H", 3_000.0, 2_500.0),
    ("DEMO-N · 16H", 400.0, 0.0),
    ("DEMO-C · 8H", 900.0, 950.0),
)
# 두 계획 합의 소수점 찌꺼기 줄(화면 꼴로 「+0 · −0」) — 차이 큰 순의 맨 끝에 선다.
DUMBBELL_RESIDUE = (
    ("DEMO-R · 8H", 2_272.2229, 2_272.2229 - 4.5e-13),
    ("DEMO-S · 12H", 946.1144, 946.1144 + 1.1e-13),
)


def _dumbbell_case(
    rows: Sequence[tuple[str, float, float]] = DUMBBELL_ROWS, mode: str = "light"
) -> tuple[Spec, Any]:
    """덤벨 줄(거르기 전)로 그림 함수가 그린 spec(거른 줄)과 가짜 맥락."""
    from capa_simulation.components.home_summary_workbook import PlanDetailTables
    from capa_simulation.components.plan_comparison_dumbbell import plan_comparison_figure

    raw = _dumbbell_frame(rows)
    kept, dropped = home_touch.comparison_rows(raw)
    assert kept is not None
    tables = PlanDetailTables(detail=pd.DataFrame(), dimensions=DIMS, comparison_rows=raw)
    done = SimpleNamespace(query=SimpleNamespace(mode=mode))

    def build() -> Spec:
        return home_touch.specs_of({"d": plan_comparison_figure(kept)})["d"] or {}

    spec = _in_mode(mode, build)
    return spec, _context(done, tables, mode, {"dumbbell.dropped": dropped})


def _column_notes(spec: Spec) -> list[dict[str, Any]]:
    return [
        note
        for note in spec["layout"].get("annotations") or []
        if note.get("xref") == "paper" and note.get("yref") == "y"
    ]


def _arrows(spec: Spec) -> list[dict[str, Any]]:
    return [note for note in spec["layout"].get("annotations") or [] if note.get("showarrow")]


# --------------------------------------------------------------------------- hc-plan-ra 라
# --------------------------------------------------------------------------- hc-plan-na 나
# --------------------------------------------------------------------------- hc-plan-da 다
# --------------------------------------------------------------------------- hc-cmp-ga 가
# --------------------------------------------------------------------------- hc-cmp-da 다
# --------------------------------------------------------------------------- hc-cmp-ra 라
