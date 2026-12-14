# Purpose: HOME 계획 세부수량 · 시나리오 비교 덤벨 손질(L2a)이 허용한 차이만 내는지 지킨다.

"""HOME 차트 손질 L2a(`api.home_touch` 의 L2a 묶음).

- 계획 세부수량(`plan_detail.months`): 라 값 글 오른쪽 맞춤(`plan_right_align`) · 나 빈 칸 「–」
  (`plan_blanks`) · 다 차이 보기 칸 바탕(`plan_diff_tint`).
- 시나리오 비교 덤벨(`dumbbell`): 가 차이 없는 줄 빼기(`comparison_rows` · `dumbbell_note`) · 다
  차이 값 열(`dumbbell_column`) · 라 화살표 · 줄 안내선(`dumbbell_arrows`).
- **장면 시험**(`home_scene` — 내장 시드 · 비교 짝 계획 절반): 그 카드 줄 하나만 뺀 응답
  (`specs_without`)과 견줘 그 덩이의 허용한 경로 밖 · 다른 덩이 바뀜 0 을 질의 꼴 넷에서 본다.
  시드에 없는 꼴(빈 칸 · 찌꺼기 덤벨 줄)은 시험 안에서만 심는다(`_plant_blank` ·
  `_plant_residue` — monkeypatch, 장면은 그대로).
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
    바뀜 0, 다른 덩이는 바뀜 0. 그 덩이의 (전, 후) 짝을 돌려준다. 넷 가운데 적어도 한 꼴에서는 그
    덩이가 실제로 바뀌어야 한다(장면에 손질할 꼴이 없어 헛돌지 않게). 장면 시드에 없는 꼴은 여기서
    심는다 — 계획 세부수량은 빈 칸(`_plant_blank`), 덤벨은 찌꺼기 분류(`_plant_residue`). 시험이
    먼저 심었으면 다시 심지 않는다."""
    if block == "plan_detail.months":
        _plant_blank(monkeypatch)
    elif block == "dumbbell":
        _plant_residue(monkeypatch)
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
    assert any(changed_paths(before, after) for before, after in pairs), (
        f"{ledger}: 질의 꼴 넷 모두에서 {block} 바뀜 0 — 장면이 손질을 헛돈다"
    )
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
    # DEMO-A 27.01 은 현재가 비고 비교만 있는 칸(양쪽에 있는 줄)이다.
    ("DEMO-A", "8H", {"26.11": 110.0, "26.12": 60.0, "27.01": 50.0, "27.02": 0.0}),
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
# 두 계획이 정확히 같은 분류(`plan_comparison_rows` 가 줄로 내지 않음).
DUMBBELL_SAME = ("DEMO-Z · 8H", 700.0, 700.0)
# 덤벨 합성 세부수량의 달(견줄 달 하나 — 기간 합계 = 그 달 값).
DUMBBELL_MONTH = "26.12"


def _dumbbell_details(
    rows: Sequence[tuple[str, float, float]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """덤벨 줄(「제품 · Stack」, 현재, 비교)을 한 달짜리 현재 · 비교 세부수량 두 장으로."""
    parts = [label.split(" · ") for label, _, _ in rows]

    def frame(values: Sequence[float]) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "제품정보": [product for product, _ in parts],
                "Stack": [stack for _, stack in parts],
                DUMBBELL_MONTH: list(values),
            }
        )

    return (
        frame([current for _, current, _ in rows]),
        frame([comparison for _, _, comparison in rows]),
    )


def _dumbbell_case(
    rows: Sequence[tuple[str, float, float]] = DUMBBELL_ROWS, mode: str = "light"
) -> tuple[Spec, Any]:
    """덤벨 분류(줄 이름 · 현재 · 비교)를 세부수량 두 장으로 두고 지금 길(`plan_comparison_rows` →
    `comparison_rows` → 그림 함수)로 그린 spec(거른 줄)과 가짜 맥락(`done` 에 두 세부수량 · 분류
    칸 · 견줄 달)."""
    from capa_simulation.components.home_summary_workbook import PlanDetailTables
    from capa_simulation.components.plan_comparison_dumbbell import (
        plan_comparison_figure,
        plan_comparison_rows,
    )

    current, comparison = _dumbbell_details(rows)
    months = frozenset({DUMBBELL_MONTH})
    raw = plan_comparison_rows(current, comparison, dimensions=DIMS, months=months)
    kept, dropped = home_touch.comparison_rows(raw)
    assert kept is not None
    tables = PlanDetailTables(detail=pd.DataFrame(), dimensions=DIMS, comparison_rows=raw)
    done = SimpleNamespace(
        query=SimpleNamespace(mode=mode),
        production_detail=current,
        comparison_detail=comparison,
        plan_detail_dimensions=list(DIMS),
        gap_month_labels=months,
    )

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


# --------------------------------------------------------------------------- 장면에 심기
# 심은 감싸개 표지 — 두 번 심어도 한 번만 감싼다.
PLANTED = "_l2a_planted"


def _plant_blank(monkeypatch: pytest.MonkeyPatch) -> None:
    """장면 계획 세부수량 첫 줄의 첫 견줄 달 값을 비운다(비교 쪽 값은 그대로 — 양쪽에 있는 줄의
    「현재 없음 · 비교 > 0」 칸). 그림과 손질이 같은 프레임(`Frames.plan_detail`)을 읽는다."""
    import dataclasses

    real = home_view.Frames.plan_detail
    if getattr(real, PLANTED, False):
        return

    def blanked(self: Any) -> Any:
        tables = real(self)
        months = [
            month
            for month in self.done.month_labels
            if month in self.done.gap_month_labels and month in tables.detail.columns
        ]
        if tables.detail.empty or not months:
            return tables
        detail = tables.detail.copy()
        detail[months[0]] = pd.to_numeric(detail[months[0]], errors="coerce").astype(float)
        detail.loc[detail.index[0], months[0]] = NAN
        return dataclasses.replace(tables, detail=detail)

    setattr(blanked, PLANTED, True)
    monkeypatch.setattr(home_view.Frames, "plan_detail", blanked)


# 장면에 심는 덤벨 찌꺼기 분류(두 계획 합의 소수점 찌꺼기 — 화면 꼴 「+0 · −0」).
PLANTED_RESIDUE = (
    ("DEMO 찌꺼기 · 8H", 2_272.2229, 2_272.2229 - 4.5e-13),
    ("DEMO 찌꺼기 · 12H", 946.1144, 946.1144 + 1.1e-13),
)


def _plant_residue(monkeypatch: pytest.MonkeyPatch) -> set[str]:
    """덤벨 줄 끝에 소수점 찌꺼기 분류 줄(`PLANTED_RESIDUE`)을 붙이고 그 이름들을 돌려준다. 그림 ·
    손질 · 요약 엑셀이 함께 읽는 `plan_comparison_rows` 를 감싸므로 셋이 같은 줄을 본다(장면 시드는
    분류가 하나뿐이라 있는 분류를 찌꺼기로 바꾸면 덤벨이 빈다)."""
    from capa_simulation.components import plan_comparison_dumbbell as dumbbell

    real = dumbbell.plan_comparison_rows
    planted = {label for label, _, _ in PLANTED_RESIDUE}
    if getattr(real, PLANTED, False):
        return planted

    def with_residue(*args: Any, **kwargs: Any) -> pd.DataFrame | None:
        rows = real(*args, **kwargs)
        if rows is None:
            return rows
        return pd.concat([rows, _dumbbell_frame(PLANTED_RESIDUE)], ignore_index=True)

    setattr(with_residue, PLANTED, True)
    monkeypatch.setattr(dumbbell, "plan_comparison_rows", with_residue)
    return planted


# --------------------------------------------------------------------------- hc-plan-ra 라
def test_plan_values_end_on_one_right_edge_per_column_and_the_year_totals_too() -> None:
    spec, ctx = _plan_case()
    after = _touch(spec, ctx, home_touch.plan_right_align)
    value = _value_index(after)
    trace = after["data"][value]
    assert trace["textposition"] == "middle left"
    before_x = spec["data"][value]["x"]
    assert len(trace["x"]) == len(before_x)
    # 값 글 오른쪽 끝(px) = 칸 왼쪽 + 0.86 × 칸 폭 — 달 · 연 합계 칸 모두 같은 자리.
    width = tokens.MONTH_COLUMN_WIDTH_PX
    ends: dict[int, set[float]] = {}
    for old, new in zip(before_x, trace["x"], strict=True):
        column = math.floor(old)
        assert old == column + 0.5
        ends.setdefault(column, set()).add(round(new * width, 6))
    assert {MONTHS.index(year) for year in YEARS} <= set(ends)
    assert all(edge == {round((column + 0.86) * width, 6)} for column, edge in ends.items())
    # 머리 달 이름은 가운데 그대로.
    [header] = home_touch.roles("plan_detail.months", after)["header_text"]
    assert after["data"][header] == spec["data"][header]
    assert spec["data"][value]["textposition"] == "middle center"


def test_plan_delta_notes_end_on_the_value_right_edge() -> None:
    spec, ctx = _plan_case(home_view.TABLE_VIEW_DIFF)
    after = _touch(spec, ctx, home_touch.plan_right_align)
    notes = after["layout"]["annotations"]
    assert notes and len(notes) == len(spec["layout"]["annotations"])
    width = len(MONTHS) * tokens.MONTH_COLUMN_WIDTH_PX
    value_ends = {round(x * tokens.MONTH_COLUMN_WIDTH_PX, 6) for x in after["data"][1]["x"]}
    for old, new in zip(spec["layout"]["annotations"], notes, strict=True):
        assert new["xanchor"] == "right" and old["xanchor"] == "center"
        assert {key: value for key, value in new.items() if key not in ("x", "xanchor")} == {
            key: value for key, value in old.items() if key not in ("x", "xanchor")
        }
        column = math.floor(old["x"] * len(MONTHS))
        assert round(new["x"] * width, 6) == round(
            (column + 0.86) * tokens.MONTH_COLUMN_WIDTH_PX, 6
        )
        assert round(new["x"] * width, 6) in value_ends


def test_plan_values_that_may_overflow_stay_centred_on_their_clipping_axis() -> None:
    """넘쳐 자르는 축에 따로 선 긴 값 글은 가운데 그대로다 — 오른쪽으로 붙이면 앞자리만 잘려
    끝자리가 온전한 작은 수로 읽힌다. 나머지 값 글은 오른쪽으로 옮긴다."""
    spec, ctx = _plan_case(wide=True)
    clipped = home_touch.roles("plan_detail.months", spec)["other"]
    # 긴 값 칸(26.12)과 그 해 연 합계 칸이 저마다 자르는 축에 선다.
    assert len(clipped) == 2
    assert all(spec["data"][index]["cliponaxis"] is True for index in clipped)
    after = _touch(spec, ctx, home_touch.plan_right_align)
    for index in clipped:
        assert after["data"][index] == spec["data"][index]
        assert after["data"][index]["textposition"] == "middle center"
    assert after["data"][_value_index(after)]["textposition"] == "middle left"


def test_plan_right_align_changes_only_value_x_and_delta_note_anchors(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    def allowed(spec: Spec) -> list[str]:
        value = _value_index(spec)
        return [
            f"data[{value}].x",
            f"data[{value}].x[*]",
            f"data[{value}].textposition",
            "layout.annotations[*].x",
            "layout.annotations[*].xanchor",
        ]

    pairs = _only_allowed(scene, monkeypatch, "hc-plan-ra", "plan_detail.months", allowed)
    assert any(changed_paths(before, after) for before, after in pairs)


def test_plan_values_keep_the_row_middle_when_no_comparison_is_attached(scene: HomeScene) -> None:
    """GAP 이 꺼진 판(비교 없음)은 분류 칸 · 월 칸 값 글이 같은 눈높이(행 한가운데)에 선다 — 오른쪽
    맞춤은 가로만 옮긴다. 지금 앱 시험의 새 화면 짝 —
    `test_home_page::test_both_detail_columns_center_when_the_gap_toggle_is_off`."""
    from capa_simulation.components.plotly_layout import table_text_y

    specs = home_specs(scene.app, scene.query("base"))
    label, month = specs["plan_detail.labels"], specs["plan_detail.months"]
    header, row = _grid(None)
    centered = round(table_text_y(0, 14, markup=True), 6)
    for name, spec in (("분류", label), ("월", month)):
        values = spec["data"][1]
        assert list(values["text"]), name
        assert all(text and "<" not in text for text in values["text"]), name
        assert {round((y - header) % row, 6) for y in values["y"]} == {centered}, name
    assert label["layout"]["height"] == month["layout"]["height"]
    assert month["data"][1]["textposition"] == "middle left"
    assert {round(x % 1, 6) for x in month["data"][1]["x"]} == {0.86}


# --------------------------------------------------------------------------- hc-plan-na 나
def _right_aligned(spec: Spec) -> Spec:
    """값 글을 칸 오른쪽 안쪽으로 옮긴 꼴(라 와 같은 자리 — 라 를 걷어도 이 시험은 선다)."""
    value = _value_index(spec)
    data = list(spec["data"])
    trace = data[value]
    data[value] = {
        **trace,
        "x": [math.floor(x) + home_touch.PLAN_RIGHT_INSET for x in trace["x"]],
        "textposition": "middle left",
    }
    return {**spec, "data": data}


def test_plan_blanks_write_a_muted_dash_in_every_cell_the_figure_leaves_blank() -> None:
    spec, ctx = _plan_case()
    aligned = _right_aligned(spec)
    after = _touch(aligned, ctx, home_touch.plan_blanks)
    value = _value_index(after)
    before_trace, trace = aligned["data"][value], after["data"][value]
    kept = len(before_trace["x"])
    # 새 trace 없이 값 글 trace 꼬리에 점을 더한다 — 앞 점은 그대로, 다른 trace · 레이아웃도 그대로.
    assert len(after["data"]) == len(spec["data"])
    points = [f"data[{value}].{key}" for key in ("x", "y", "text", "textfont.color")]
    assert changed_paths(aligned, after) and not outside(changed_paths(aligned, after), points)
    for key in ("x", "y", "text"):
        assert trace[key][:kept] == before_trace[key][:kept], key
    dashes = list(zip(trace["x"][kept:], trace["y"][kept:], trace["text"][kept:], strict=True))
    assert {text for _, _, text in dashes} == {home_touch.PLAN_BLANK_TEXT}
    placed = {(math.floor(x), _row_of(y, ctx)) for x, y, _ in dashes}
    assert len(placed) == len(dashes)
    # 「–」 자리 = 데이터에서 센 빈 칸 전부(없음 · 0 · 열이 없는 달 · 그 해 달이 모두 없는 연 합계).
    assert placed == _blank_cells(ctx)
    year_26 = MONTHS.index("26년")
    assert (year_26, 2) in placed and (MONTHS.index("27.03"), 0) in placed
    # 작은 값(0.3 — 「0K」 로 적힘)은 값 글이 있어 「–」 가 서지 않는다.
    assert (MONTHS.index("26.11"), 1) not in placed
    # 값 글이 있는 칸과 「–」 칸은 겹치지 않고 둘이 모든 칸을 덮는다.
    values = {
        (math.floor(x), _row_of(y, ctx))
        for x, y in zip(trace["x"][:kept], trace["y"][:kept], strict=True)
    }
    assert not values & placed
    assert len(values | placed) == len(MONTHS) * len(CURRENT_ROWS)
    # 가로 자리는 값 글을 따르고(라 — 칸 + 0.86), 세로는 그 줄 값 글 자리다.
    assert {round(x % 1, 6) for x, _, _ in dashes} == {0.86}
    rows_y = {_row_of(y, ctx): y for y in before_trace["y"]}
    assert all(y == rows_y[_row_of(y, ctx)] for _, y, _ in dashes if _row_of(y, ctx) in rows_y)
    # 글 색은 점마다 — 값은 지금 색, 「–」 는 TEXT_MUTED(밝음 값), 과거 칸(26.10)의 「–」 는 TEXT.
    colors = trace["textfont"]["color"]
    assert colors[:kept] == [before_trace["textfont"]["color"]] * kept
    expected = [
        _light("TEXT") if MONTHS[math.floor(x)] in PAST else _light("TEXT_MUTED")
        for x, _, _ in dashes
    ]
    assert colors[kept:] == expected
    assert _light("TEXT") in expected and _light("TEXT_MUTED") in expected
    assert {key: value for key, value in trace["textfont"].items() if key != "color"} == {
        key: value for key, value in before_trace["textfont"].items() if key != "color"
    }


def test_plan_blanks_stay_centred_without_the_right_align() -> None:
    spec, ctx = _plan_case()
    after = _touch(spec, ctx, home_touch.plan_blanks)
    trace = after["data"][_value_index(after)]
    kept = len(spec["data"][_value_index(spec)]["x"])
    assert {round(x % 1, 6) for x in trace["x"][kept:]} == {0.5}
    assert trace["textposition"] == "middle center"


def test_plan_blanks_in_the_diff_view_sit_on_the_value_line_and_leave_the_delta_line() -> None:
    from capa_simulation.components.plotly_layout import table_text_y

    spec, ctx = _plan_case(home_view.TABLE_VIEW_DIFF)
    after = _touch(_right_aligned(spec), ctx, home_touch.plan_blanks)
    points = [f"data[{_value_index(after)}].{key}" for key in ("x", "y", "text", "textfont.color")]
    assert not outside(changed_paths(_right_aligned(spec), after), points)
    trace = after["data"][_value_index(after)]
    kept = len(spec["data"][_value_index(spec)]["x"])
    header, row = _grid(ctx)
    top = round(table_text_y(0, 14, markup=False), 6)
    assert {round((y - header) % row, 6) for y in trace["y"]} == {top}
    placed = {
        (math.floor(x), _row_of(y, ctx))
        for x, y in zip(trace["x"][kept:], trace["y"][kept:], strict=True)
    }
    assert placed == _blank_cells(ctx)
    # 비교에만 있는 줄은 값 칸이 모두 「–」 이고 증감 주석은 손대지 않는다.
    only = list(ctx.frames.plan_detail().row_sides).index("comparison")
    assert {column for column, row_index in placed if row_index == only} == set(range(len(MONTHS)))
    assert after["layout"]["annotations"] == spec["layout"]["annotations"]


def test_plan_blank_text_is_the_en_dash() -> None:
    assert home_touch.PLAN_BLANK_TEXT == "\u2013"


def test_plan_blanks_grow_customdata_with_the_points_when_the_value_trace_carries_it() -> None:
    spec, ctx = _plan_case()
    value = _value_index(spec)
    data = list(spec["data"])
    carried = [[index] for index in range(len(data[value]["x"]))]
    data[value] = {**data[value], "customdata": carried}
    after = _touch({**spec, "data": data}, ctx, home_touch.plan_blanks)
    grown = after["data"][value]
    assert len(grown["customdata"]) == len(grown["x"]) > len(carried)
    assert grown["customdata"] == [*carried, *([None] * (len(grown["x"]) - len(carried)))]


def _cell_fill(spec: Spec, column: int, row: int, ctx: Any) -> str:
    """그 칸 가운데를 덮는 마지막 칠한 paper 사각형의 색(칸 면색 · 과거 칸 면색 · 차이 보기
    바탕)."""
    header, height_row = _grid(ctx)
    height = float(spec["layout"]["height"])
    x = (column + 0.5) / len(MONTHS)
    y = 1 - (header + (row + 0.5) * height_row) / height
    fills = [
        str(shape["fillcolor"])
        for shape in spec["layout"]["shapes"]
        if shape.get("type") == "rect"
        and shape.get("xref") == "paper"
        and str(shape.get("fillcolor", "")).startswith("#")
        and min(shape["x0"], shape["x1"]) <= x <= max(shape["x0"], shape["x1"])
        and min(shape["y0"], shape["y1"]) <= y <= max(shape["y0"], shape["y1"])
    ]
    assert fills, (column, row)
    return fills[-1]


# 합성 표에서 「–」 가 서는 칸 바탕(흰 칸 · 연 합계 · 과거 둘) — 시험이 모두 밟는지 본다.
PLAIN_SURFACES = ("SURFACE", "SURFACE_YEAR_TOTAL", "SURFACE_PAST", "SURFACE_PAST_SUBTLE")


def test_plan_blank_dashes_keep_four_point_five_on_the_surface_they_stand_on() -> None:
    """「–」 는 서는 칸 바탕(줄무늬 둘 · 연 합계 · 과거 셋) 어디서도 4.5:1 — 과거 칸은 TEXT 라서다.
    차이 보기 바탕이 칠해진 칸 위 하한은 다 카드 시험이 본다."""
    from test_design_tokens import contrast_ratio

    surfaces: set[tuple[str, str]] = set()
    for mode in ("light", "dark"):
        spec, ctx = _plan_case(mode=mode)
        after = _touch(spec, ctx, home_touch.plan_blanks)
        trace = after["data"][_value_index(after)]
        kept = len(spec["data"][_value_index(spec)]["x"])
        for x, y, ink in zip(
            trace["x"][kept:], trace["y"][kept:], trace["textfont"]["color"][kept:], strict=True
        ):
            fill = _cell_fill(after, math.floor(x), _row_of(y, ctx), ctx)
            surfaces.add((mode, fill))
            assert contrast_ratio(ink, fill) >= 4.5, (mode, x, y, ink, fill)
        wanted = _in_mode(mode, lambda: {str(getattr(tokens, name)) for name in PLAIN_SURFACES})
        assert wanted <= {fill for seen, fill in surfaces if seen == mode}


def test_plan_blanks_add_points_only(scene: HomeScene, monkeypatch: pytest.MonkeyPatch) -> None:
    def allowed(spec: Spec) -> list[str]:
        value = _value_index(spec)
        return [
            f"data[{value}].{key}" for key in ("x", "y", "text", "textfont.color", "customdata")
        ]

    _plant_blank(monkeypatch)
    pairs = _only_allowed(scene, monkeypatch, "hc-plan-na", "plan_detail.months", allowed)
    # 심은 빈 칸이 질의 꼴 넷 모두에서 「–」 점 하나 이상을 세운다.
    for before, after in pairs:
        value = _value_index(after)
        grown = after["data"][value]["text"][len(before["data"][value]["text"]) :]
        assert grown and set(grown) == {home_touch.PLAN_BLANK_TEXT}


# --------------------------------------------------------------------------- hc-plan-da 다
def _data_diff_cells(ctx: Any) -> dict[tuple[int, int], float]:
    """데이터에서 센 차이 칸(칸, 줄) → 차이 — 견줄 달(GAP)과 연 합계(그 해 견줄 달의 합)만, 없는
    쪽은 0, |차이| 0.5 이상. 그림 글은 보지 않는다."""
    tables = ctx.frames.plan_detail()

    def amount(frame: pd.DataFrame, month: str, row: int) -> float:
        if month not in frame.columns:
            return 0.0
        value = pd.to_numeric(frame[month], errors="coerce").iloc[row]
        return 0.0 if pd.isna(value) else float(value)

    out: dict[tuple[int, int], float] = {}
    for column, month in enumerate(MONTHS):
        if month in YEARS:
            members = [m for m in GAP if m.startswith(month[:2] + ".") and m in tables.detail]
        else:
            members = [month] if month in GAP else []
        if not members:
            continue
        for row in range(len(tables.detail)):
            difference = sum(
                amount(tables.detail, m, row) - amount(tables.comparison_detail, m, row)
                for m in members
            )
            if abs(difference) >= 0.5:
                out[(column, row)] = difference
    return out


def test_plan_tint_paints_every_compared_cell_whose_data_differs() -> None:
    spec, ctx = _plan_case(home_view.TABLE_VIEW_DIFF)
    after = _touch(spec, ctx, home_touch.plan_diff_tint)
    assert changed_paths(spec, after) == ["layout.shapes"]
    shapes = after["layout"]["shapes"]
    old = spec["layout"]["shapes"]
    assert shapes[: len(old)] == old
    added = shapes[len(old) :]
    assert added and all(shape["layer"] == "below" for shape in added)
    header, row = _grid(ctx)
    height = float(spec["layout"]["height"])
    painted: dict[tuple[int, int], dict[str, Any]] = {}
    for shape in added:
        column = round(shape["x0"] * len(MONTHS))
        index = round(((1 - shape["y1"]) * height - header) / row)
        assert shape["x1"] == pytest.approx((column + 1) / len(MONTHS))
        assert shape["y0"] == pytest.approx(1 - (header + (index + 1) * row) / height)
        painted[(column, index)] = shape
    # 칠한 칸 = 데이터 차이 칸 전부 — 그림이 증감 글을 적는 칸보다 넓다.
    differs = _data_diff_cells(ctx)
    assert set(painted) == set(differs)
    deltas = _delta_cells(spec, ctx)
    assert deltas < set(painted)
    # 양쪽에 있는 줄에서 현재가 비고 비교만 있는 칸(DEMO-A 27.01 · 그 해 27년)은 증감 글이 없어도
    # 칠한다(줄어든 칸 — 파랑, 가장 진함).
    for month in ("27.01", "27년"):
        cell = (MONTHS.index(month), 0)
        assert cell in painted and cell not in deltas
        assert painted[cell]["fillcolor"] == _light("DELTA_DECREASE")
        assert painted[cell]["opacity"] == home_touch.PLAN_TINT_CAP["light"]
    # 과거 달(견줄 짝 없음)과 0.5 아래 차이(DEMO-B 26.12 −0.2)는 칠하지 않는다.
    assert all(column != MONTHS.index("26.10") for column, _ in painted)
    assert (MONTHS.index("26.12"), 1) not in painted
    # 색 방향 = 데이터 차이 부호, 불투명은 바닥 ~ 밝음 상한.
    for cell, shape in painted.items():
        token = "DELTA_DECREASE" if differs[cell] < 0 else "DELTA_INCREASE"
        assert shape["fillcolor"] == _light(token)
        assert home_touch.PLAN_TINT_FLOOR <= shape["opacity"] <= home_touch.PLAN_TINT_CAP["light"]
    # 줄어든 칸(DEMO-A 26.11 −10/110) · 가장 진한 칸(DEMO-A 26.12 +60/120 — 비율 0.5 ≥ 0.2).
    assert painted[(MONTHS.index("26.11"), 0)]["fillcolor"] == _light("DELTA_DECREASE")
    assert painted[(MONTHS.index("26.12"), 0)]["opacity"] == home_touch.PLAN_TINT_CAP["light"]
    assert painted[(MONTHS.index("26.11"), 0)]["opacity"] == home_touch.plan_tint_opacity(
        10 / 110, "light"
    )
    assert all("rgb" not in str(shape["fillcolor"]) for shape in added)


def test_plan_tint_opacity_ramps_from_the_floor_to_the_theme_cap() -> None:
    assert (home_touch.PLAN_TINT_FLOOR, home_touch.PLAN_TINT_FULL_RATIO) == (0.05, 0.20)
    assert dict(home_touch.PLAN_TINT_CAP) == {"light": 0.15, "dark": 0.20}
    assert home_touch.plan_tint_opacity(0.0, "light") == 0.05
    assert home_touch.plan_tint_opacity(0.10, "light") == 0.10
    assert home_touch.plan_tint_opacity(0.20, "light") == 0.15
    assert home_touch.plan_tint_opacity(0.05, "dark") == 0.0875
    assert home_touch.plan_tint_opacity(1.0, "dark") == 0.20


def test_plan_tint_follows_the_same_cells_in_the_percent_view_and_stays_off_in_the_value_view() -> (
    None
):
    diff_spec, diff_ctx = _plan_case(home_view.TABLE_VIEW_DIFF)
    percent_spec, percent_ctx = _plan_case(home_view.TABLE_VIEW_PERCENT)
    diff = _touch(diff_spec, diff_ctx, home_touch.plan_diff_tint)["layout"]["shapes"]
    percent = _touch(percent_spec, percent_ctx, home_touch.plan_diff_tint)["layout"]["shapes"]
    assert diff == percent
    value_spec, value_ctx = _plan_case()
    out = _touch(value_spec, value_ctx, home_touch.plan_diff_tint)
    assert out == value_spec and out is not value_spec


def test_plan_tint_caps_keep_the_delta_text_at_four_point_five_on_every_painted_surface() -> None:
    from test_design_tokens import contrast_ratio

    measured: dict[str, float] = {}
    for mode in ("light", "dark"):
        spec, ctx = _plan_case(home_view.TABLE_VIEW_DIFF, mode)
        after = _touch(spec, ctx, home_touch.plan_diff_tint)
        cap = home_touch.PLAN_TINT_CAP[mode]
        added = after["layout"]["shapes"][len(spec["layout"]["shapes"]) :]
        assert max(shape["opacity"] for shape in added) == cap

        def check(mode: str = mode, cap: float = cap) -> None:
            for surface in ("SURFACE", "SURFACE_SUBTLE", "SURFACE_YEAR_TOTAL"):
                for ink in ("DELTA_INCREASE", "DELTA_DECREASE"):
                    color = getattr(tokens, ink)
                    ratio = contrast_ratio(color, _blend(getattr(tokens, surface), color, cap))
                    measured[f"{mode} {surface} {ink}"] = ratio
                    assert ratio >= 4.5, (mode, surface, ink, round(ratio, 2))

        _in_mode(mode, check)
    # 밝음 0.20 은 연 합계 칸 위 주황 글이 4.5 아래라 상한을 낮췄다.
    over = _in_mode(
        "light",
        lambda: contrast_ratio(
            tokens.DELTA_INCREASE,
            _blend(tokens.SURFACE_YEAR_TOTAL, tokens.DELTA_INCREASE, 0.20),
        ),
    )
    assert over < 4.5 <= min(value for key, value in measured.items() if key.startswith("light"))


def test_plan_blank_dashes_on_painted_cells_keep_three_to_one() -> None:
    """차이 보기에서 현재가 빈 칸(「–」 가 서는 칸 — 나)을 칠하면 늘 줄어든 쪽 · 상한 불투명이다
    (현재 0 이라 바뀐 비율 1). 그 바탕 위 「–」(TEXT_MUTED)는 4.5:1 아래라 빈 칸 표지(비텍스트)
    3:1 을 하한으로 둔다(답 전 기본 — 여쭐 것, 다른 안 TEXT 는 4.5 넘음). 칸 바탕은 과거 칸이 아닌
    셋(과거 달은 견줄 짝이 없어 칠하지 않음)이다. 나 를 걷어도 서는 셈이다(토큰 · 다 의 도형만)."""
    from test_design_tokens import contrast_ratio

    for mode in ("light", "dark"):
        spec, ctx = _plan_case(home_view.TABLE_VIEW_DIFF, mode)
        after = _touch(spec, ctx, home_touch.plan_diff_tint)
        header, row = _grid(ctx)
        height = float(spec["layout"]["height"])
        painted = {
            (
                round(shape["x0"] * len(MONTHS)),
                round(((1 - shape["y1"]) * height - header) / row),
            ): shape
            for shape in after["layout"]["shapes"][len(spec["layout"]["shapes"]) :]
        }
        blank_and_painted = _blank_cells(ctx) & set(painted)
        assert blank_and_painted
        cap = home_touch.PLAN_TINT_CAP[mode]
        decrease = _in_mode(mode, lambda: str(tokens.DELTA_DECREASE))
        assert all(painted[cell]["fillcolor"] == decrease for cell in blank_and_painted)
        assert all(painted[cell]["opacity"] == cap for cell in blank_and_painted)

        def check(mode: str = mode, cap: float = cap) -> None:
            for surface in ("SURFACE", "SURFACE_SUBTLE", "SURFACE_YEAR_TOTAL"):
                tinted = _blend(getattr(tokens, surface), tokens.DELTA_DECREASE, cap)
                assert contrast_ratio(tokens.TEXT_MUTED, tinted) >= 3.0, (mode, surface)
                assert contrast_ratio(tokens.TEXT, tinted) >= 4.5, (mode, surface)

        _in_mode(mode, check)


def test_plan_tint_only_appends_shapes(scene: HomeScene, monkeypatch: pytest.MonkeyPatch) -> None:
    _plant_blank(monkeypatch)
    pairs = _only_allowed(
        scene, monkeypatch, "hc-plan-da", "plan_detail.months", lambda _spec: ["layout.shapes"]
    )
    grown = [(before, after) for before, after in pairs if changed_paths(before, after)]
    assert grown, "차이 보기 판에 칠한 칸이 없다"
    for before, after in grown:
        old = before["layout"]["shapes"]
        assert after["layout"]["shapes"][: len(old)] == old
        added = after["layout"]["shapes"][len(old) :]
        assert all(shape["type"] == "rect" and shape["layer"] == "below" for shape in added)
        # 심은 빈 칸(현재 없음 · 비교 > 0)은 증감 글 없이 칠한다 — 칠한 칸이 증감 글보다 많다.
        assert len(added) > len(after["layout"]["annotations"])


# --------------------------------------------------------------------------- hc-cmp-ga 가
def test_comparison_rows_drop_the_rows_whose_difference_shows_as_zero() -> None:
    from capa_simulation.components.plan_comparison_dumbbell import (
        DIFFERENCE_COLUMN,
        DIFFERENCE_TEXT_FORMAT,
        ROW_LABEL_COLUMN,
    )

    raw = _dumbbell_frame(
        [
            ("A", 10.0, 0.0),
            ("B", 5.6, 5.0),
            ("C", 3.0, 3.0 - 0.5),
            ("D", 2.0, 2.0 + 0.4),
            ("E", 1.0, 1.0 - 1e-12),
        ]
    )
    copy = raw.copy()
    kept, dropped = home_touch.comparison_rows(raw)
    assert raw.equals(copy)
    assert kept is not None
    shown = [DIFFERENCE_TEXT_FORMAT.format(value) for value in raw[DIFFERENCE_COLUMN]]
    assert shown == ["+10", "+1", "+0", "-0", "+0"]
    assert list(kept[ROW_LABEL_COLUMN]) == ["A", "B"] and dropped == 3
    assert kept.equals(raw.iloc[:2].reset_index(drop=True))
    # 모두 0 이면 줄이 없다(빈 글 길), 빼는 줄이 없으면 받은 표 그대로, 없으면 없음.
    assert home_touch.comparison_rows(raw.iloc[2:]) == (None, 3)
    same, none_dropped = home_touch.comparison_rows(raw.iloc[:2])
    assert same is not None and none_dropped == 0 and same.equals(raw.iloc[:2])
    assert home_touch.comparison_rows(None) == (None, 0)


def test_dumbbell_note_counts_every_category_without_a_shown_difference() -> None:
    """n = 견준 분류 가운데 화면 단위 차이 0 인 분류 수 — 소수점 찌꺼기(줄에서 뺌) + 정확히 0
    (처음부터 줄이 아님)."""
    spec, ctx = _dumbbell_case([*DUMBBELL_ROWS, *DUMBBELL_RESIDUE, DUMBBELL_SAME])
    assert ctx.notes["dumbbell.dropped"] == len(DUMBBELL_RESIDUE)
    assert home_touch.dumbbell_same_count(ctx) == len(DUMBBELL_RESIDUE) + 1
    after = _touch(spec, ctx, home_touch.dumbbell_note)
    assert changed_paths(spec, after) == ["layout.annotations"]
    [note] = after["layout"]["annotations"][len(spec["layout"].get("annotations") or []) :]
    assert note["text"] == "차이 없음 3줄"
    assert (note["x"], note["y"], note["xref"], note["yref"]) == (1, 1, "paper", "paper")
    assert (note["xanchor"], note["yanchor"], note["xshift"]) == ("right", "bottom", -24)
    assert home_touch.DUMBBELL_NOTE_INSET_PX == 24
    assert note["font"]["size"] == 12 and note["font"]["color"] == _light("TEXT_MUTED")
    # 모든 분류에 차이가 보이면 손질 없음.
    plain_spec, plain = _dumbbell_case()
    assert home_touch.dumbbell_same_count(plain) == 0
    unchanged = _touch(plain_spec, plain, home_touch.dumbbell_note)
    assert unchanged == plain_spec and unchanged is not plain_spec


def test_dumbbell_note_leaves_out_differing_categories_beyond_the_top_rows() -> None:
    """차이가 있지만 위 12줄 밖이라 그리지 않은 분류는 「차이 없음」 에 들지 않는다."""
    from capa_simulation.components.plan_comparison_dumbbell import DEFAULT_TOP_N

    many = [
        (f"DEMO-M{index:02d} · 8H", 1_000.0 + 100 * index, 900.0)
        for index in range(DEFAULT_TOP_N + 2)
    ]
    spec, ctx = _dumbbell_case([*many, DUMBBELL_RESIDUE[0], DUMBBELL_SAME])
    drawn = {str(label) for trace in spec["data"] for label in trace["y"]}
    assert len(drawn) == DEFAULT_TOP_N
    # 그린 12 · 숨은 차이 2 · 찌꺼기 1 · 같음 1 — 「차이 없음」 은 찌꺼기 · 같음 둘뿐이다.
    assert ctx.notes["dumbbell.dropped"] == 0
    assert home_touch.dumbbell_same_count(ctx) == 2
    texts = [
        n["text"] for n in _touch(spec, ctx, home_touch.dumbbell_note)["layout"]["annotations"]
    ]
    assert "차이 없음 2줄" in texts


def test_dumbbell_note_stands_apart_from_the_difference_header() -> None:
    """「차이 없음 n줄」(그림 칸 안 · 오른쪽 끝 맞춤)과 「차이」 열 머리(여백 · 왼쪽 맞춤)는 같은
    범례 줄에서 24px 넘게 떨어진다 — 표에 든 덤벨 손질을 표 차례로 모두 건다."""
    touches = [t.fn for t in home_touch.TOUCHES_L2A if t.block == "dumbbell"]
    spec, ctx = _dumbbell_case([*DUMBBELL_ROWS, *DUMBBELL_RESIDUE])
    after = _touch(spec, ctx, *touches)
    notes = after["layout"]["annotations"]
    [same] = [note for note in notes if str(note.get("text", "")).startswith("차이 없음")]
    headers = [note for note in notes if note.get("text") == "<b>차이</b>"]
    assert same["xanchor"] == "right" and same["xshift"] <= 0
    for header in headers:
        assert (header["x"], header["xanchor"], header["yref"]) == (1, "left", "paper")
        # 두 글 상자 사이 = 머리 왼쪽 끝(그림 칸 끝 + xshift) − 주석 오른쪽 끝(그림 칸 끝 + xshift).
        assert header["xshift"] - same["xshift"] >= 24


def test_the_dumbbell_draws_only_the_shown_rows_and_the_summary_sheet_keeps_them_all(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """덤벨 줄 거르기는 그림만 — 요약 엑셀 「시나리오 비교」 시트는 거르기 전 줄 그대로다."""
    from asgi_driver import http
    from xlsx_read import read_workbook

    from capa_simulation.components import plan_comparison_dumbbell as dumbbell
    from capa_simulation.components.home_summary_workbook import COMPARISON_SHEET

    residue = _plant_residue(monkeypatch)
    query = scene.query("gap")
    specs = home_specs(scene.app, query)
    spec = specs["dumbbell"]
    labels = {str(label) for trace in spec["data"] for label in trace["y"]}
    assert labels and not labels & residue
    assert (
        spec["layout"]["height"] == len(labels) * dumbbell.ROW_HEIGHT_PX + dumbbell.CHART_CHROME_PX
    )
    # n = 찌꺼기 줄 + 정확히 0 인 분류(견준 분류 − 줄 — 견준 분류는 차이 보기 표 줄, 표 그림
    # 높이에서 셈). 그린 줄은 모두 차이가 보이고 12줄 안이다.
    assert len(labels) < dumbbell.DEFAULT_TOP_N
    header, row_height = _grid(None)
    categories = round((specs["plan_detail.months"]["layout"]["height"] - header) / row_height)
    same = len(residue) + max(0, categories - len(labels) - len(residue))
    notes = [note["text"] for note in spec["layout"]["annotations"]]
    assert f"차이 없음 {same}줄" in notes

    response = http(scene.app, "GET", f"/api/v1/views/home/summary.xlsx?{query}")
    assert response.status == 200, response.body[:300]
    sheet = read_workbook(response.body)[COMPARISON_SHEET]
    written = {str(value) for value in sheet.column(0) if value is not None}
    assert labels | residue <= written

    # 모두 0 이면 덤벨 대신 지금 빈 글 덩이.
    monkeypatch.setattr(
        dumbbell, "plan_comparison_rows", lambda *_a, **_k: _dumbbell_frame(PLANTED_RESIDUE)
    )
    from home_touch_support import home_blocks

    blocks = home_blocks(scene.app, query)
    assert "home/dumbbell" not in blocks
    assert blocks["home/dumbbell.empty"] == {"items": [home_view.DUMBBELL_SAME_TEXT]}


def test_dumbbell_note_only_adds_one_note(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    residue = _plant_residue(monkeypatch)
    pairs = _only_allowed(
        scene, monkeypatch, "hc-cmp-ga", "dumbbell", lambda _spec: ["layout.annotations"]
    )
    assert pairs
    for before, after in pairs:
        # 가 의 주석 하나만 더해진다(표 차례상 뒤 손질의 주석보다 앞에 선다).
        notes = after["layout"]["annotations"]
        [added] = [note for note in notes if str(note.get("text", "")).startswith("차이 없음 ")]
        assert [note for note in notes if note is not added] == before["layout"]["annotations"]
        assert int(str(added["text"]).split()[-1].removesuffix("줄")) >= len(residue)


# --------------------------------------------------------------------------- hc-cmp-da 다
def test_dumbbell_column_writes_each_difference_and_percent_in_one_right_column() -> None:
    from capa_simulation.components.plotly_layout import table_text_max_width_px

    spec, ctx = _dumbbell_case()
    after = _touch(spec, ctx, home_touch.dumbbell_column)
    [current] = home_touch.roles("dumbbell", after)["current"]
    allowed = [f"data[{current}].{key}" for key in ("mode", "text")]
    assert not outside(
        changed_paths(spec, after), [*allowed, "layout.margin.r", "layout.annotations"]
    )
    assert after["data"][current]["mode"] == "markers" and "text" not in after["data"][current]
    assert spec["data"][current]["mode"] == "markers+text"
    assert after["layout"]["margin"]["r"] == home_touch.DUMBBELL_COLUMN_MARGIN_PX
    header = [note for note in after["layout"]["annotations"] if note.get("yref") == "paper"]
    assert [note["text"] for note in header] == ["<b>차이</b>"]
    # 열 자리는 그림 칸 오른쪽 끝에서 14px, 여백 150px(머리 · 줄 같은 자리).
    assert (home_touch.DUMBBELL_COLUMN_SHIFT_PX, home_touch.DUMBBELL_COLUMN_MARGIN_PX) == (14, 150)
    assert (header[0]["x"], header[0]["xanchor"], header[0]["xshift"]) == (1, "left", 14)
    column = _column_notes(after)
    assert [note["y"] for note in column] == [label for label, _, _ in DUMBBELL_ROWS]
    expected = {
        "DEMO-A · 8H": ("<b>-1,000</b>", "-8.3%", "DELTA_DECREASE"),
        "DEMO-B · 12H": ("<b>+500</b>", "+20.0%", "DELTA_INCREASE"),
        "DEMO-N · 16H": ("<b>+400</b>", None, "DELTA_INCREASE"),
        "DEMO-C · 8H": ("<b>-50</b>", "-5.3%", "DELTA_DECREASE"),
    }
    for note in column:
        number, percent, ink = expected[note["y"]]
        assert note["text"].startswith(number)
        assert (percent in note["text"]) if percent else note["text"] == number
        assert note["font"]["color"] == _light(ink)
        assert (note["x"], note["xanchor"], note["xshift"]) == (1, "left", 14)
        # 글 상자는 그림 칸 오른쪽 밖(여백 안)에 선다 — 점 · 선(그림 칸 안)과 겹치지 않는다.
        shown = note["text"].replace("<b>", "").replace("</b>", "")
        plain = shown.split("<span")[0] + (percent or "")
        room = home_touch.DUMBBELL_COLUMN_MARGIN_PX - note["xshift"]
        assert table_text_max_width_px(plain, note["font"]["size"]) <= room


def test_dumbbell_column_changes_only_its_paths(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    def allowed(spec: Spec) -> list[str]:
        [current] = home_touch.roles("dumbbell", spec)["current"]
        return [
            f"data[{current}].mode",
            f"data[{current}].text",
            "layout.margin.r",
            "layout.annotations",
        ]

    _only_allowed(scene, monkeypatch, "hc-cmp-da", "dumbbell", allowed)


# --------------------------------------------------------------------------- hc-cmp-ra 라
# plotly 화살촉 꼴 2(arrowhead 2 — `arrow_paths` 의 「M-3.7,-2.5V2.5L1.3,0Z」)의 물러섬 · 길이(촉 폭
# 1 당 px). 화살 길이가 「틈 + 물러섬 × 폭」 이하면 plotly 가 화살을 통째로 숨긴다.
HEAD_BACKOFF = 1.3
HEAD_LENGTH = 5.0
# 지은 화면 묶음 · 오른쪽 차례 편 꼴에서 잰 덤벨 그림 칸 폭(px — 1440 · 1280, 샘플 관측).
PLOT_WIDTHS = (655, 495)


def _link_shapes(spec: Spec) -> list[dict[str, Any]]:
    """그림 함수가 줄마다 그은 비교 → 현재 잇는 선(데이터 축 가로 선)."""
    return [
        shape
        for shape in spec["layout"].get("shapes") or []
        if shape.get("type") == "line" and shape.get("xref", "x") == "x"
    ]


def _guide_shapes(spec: Spec) -> list[dict[str, Any]]:
    return [
        shape
        for shape in spec["layout"].get("shapes") or []
        if shape.get("type") == "line" and shape.get("xref") == "paper"
    ]


def test_dumbbell_arrows_keep_the_links_and_add_a_head_and_a_guide_per_row() -> None:
    spec, ctx = _dumbbell_case()
    after = _touch(spec, ctx, home_touch.dumbbell_arrows)
    assert not outside(changed_paths(spec, after), ["layout.shapes", "layout.annotations"])
    kept = DUMBBELL_ROWS
    # 잇는 선(증감 색)은 그림 함수 그대로 — 안내선이 덮지 않게 그 앞에 안내선을 둔다.
    links = spec["layout"]["shapes"]
    assert len(links) == len(kept) and all(shape["type"] == "line" for shape in links)
    guides = after["layout"]["shapes"][: len(kept)]
    assert after["layout"]["shapes"][len(kept) :] == links
    assert _link_shapes(after) == links and _guide_shapes(after) == guides
    assert [guide["y0"] for guide in guides] == [label for label, _, _ in kept]
    for guide in guides:
        assert (guide["xref"], guide["x0"], guide["x1"], guide["layer"]) == ("paper", 0, 1, "below")
        assert guide["y0"] == guide["y1"] and guide["line"] == {
            "color": _light("BORDER"),
            "width": 1,
        }
    # 화살촉은 줄마다 하나 — 머리는 현재 점(데이터), 꼬리는 머리에서 잰 14px(늘면 왼쪽에서).
    assert (home_touch.DUMBBELL_ARROW_STANDOFF_PX, home_touch.DUMBBELL_ARROW_LENGTH_PX) == (6, 14)
    arrows = _arrows(after)
    assert after["layout"]["annotations"][-len(kept) :] == arrows and len(arrows) == len(kept)
    for arrow, (label, current, comparison) in zip(arrows, kept, strict=True):
        assert (arrow["x"], arrow["y"], arrow["xref"], arrow["yref"]) == (current, label, "x", "y")
        assert (arrow["axref"], arrow["ayref"], arrow["ay"]) == ("pixel", "pixel", 0)
        assert arrow["ax"] == (-14 if current >= comparison else 14)
        assert (arrow["arrowhead"], arrow["arrowwidth"], arrow["standoff"]) == (2, 1.5, 6)
        assert arrow["text"] == "" and "startstandoff" not in arrow
        token = "DELTA_INCREASE" if current >= comparison else "DELTA_DECREASE"
        assert arrow["arrowcolor"] == _light(token)
    # 점 꼴은 그대로(비교 속 빈 원 · 현재 채운 원).
    assert after["data"] == spec["data"]


def test_dumbbell_heads_stand_on_every_row_even_when_the_points_overlap() -> None:
    """그림 칸 폭 655 · 495px 에서 줄마다 방향 표지(화살촉)가 선다. 꼬리를 비교 점(데이터)에
    매면 두 점 간격이 「틈 + 촉 물러섬」 보다 짧은 줄은 plotly 가 화살을 숨기지만, 꼬리를 화면
    거리로 두면 간격과 상관없이 늘 선다 — 합성 줄에 그런 짧은 줄(DEMO-C 50 차이)이 든다."""
    spec, ctx = _dumbbell_case()
    after = _touch(spec, ctx, home_touch.dumbbell_arrows)
    arrows = {arrow["y"]: arrow for arrow in _arrows(after)}
    # x 축은 0 부터 자동 범위(덤벨 점 여유 5% 남짓) — 간격은 넉넉히 작게 어림한다.
    span = max(max(current, comparison) for _, current, comparison in DUMBBELL_ROWS) * 1.1
    for width in PLOT_WIDTHS:
        hidden_if_anchored = []
        for label, current, comparison in DUMBBELL_ROWS:
            arrow = arrows[label]
            backoff = arrow["standoff"] + HEAD_BACKOFF * arrow["arrowwidth"]
            # plotly 가 그리는 화살(길이 > 물러섬)이고 촉이 통째로 선다(길이 ≥ 틈 + 촉 길이).
            assert abs(arrow["ax"]) > backoff, (width, label)
            assert abs(arrow["ax"]) >= arrow["standoff"] + HEAD_LENGTH * arrow["arrowwidth"]
            if abs(current - comparison) / span * width < backoff:
                hidden_if_anchored.append(label)
        assert hidden_if_anchored == ["DEMO-C · 8H"], width
    # 방향 표지가 없는 줄 0 — 줄마다 촉 하나 · 잇는 선 하나.
    assert set(arrows) == {label for label, _, _ in DUMBBELL_ROWS}
    assert len(_link_shapes(after)) == len(DUMBBELL_ROWS)


def test_dumbbell_arrows_change_only_shapes_and_notes(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    pairs = _only_allowed(
        scene,
        monkeypatch,
        "hc-cmp-ra",
        "dumbbell",
        lambda _spec: ["layout.shapes", "layout.annotations"],
    )
    for before, after in pairs:
        old = before["layout"]["shapes"]
        rows = len(_link_shapes(before))
        # 앞에 안내선을 더할 뿐 잇는 선은 그대로, 주석은 꼬리에 화살촉만 더한다.
        assert rows and after["layout"]["shapes"][-len(old) :] == old
        assert len(after["layout"]["shapes"]) == len(old) + rows
        notes = before["layout"].get("annotations") or []
        assert after["layout"]["annotations"][: len(notes)] == notes
        assert len(_arrows(after)) == rows


def test_the_dumbbell_touches_run_in_table_order_and_line_up() -> None:
    """가 → 다 → 라 를 함께 얹은 덩이(표에 든 카드만 — 하나를 걷어도 남은 꼴을 본다): 줄 수 = 화살촉
    수 = 안내선 수 = 잇는 선 수 = 열 글 수, 차이 글은 그림 칸 밖, 「차이 없음」 · 「차이」 머리는 한
    번씩."""
    order = ("dumbbell_note", "dumbbell_column", "dumbbell_arrows")
    touches = [touch for touch in home_touch.TOUCHES_L2A if touch.block == "dumbbell"]
    names = [touch.fn.__name__ for touch in touches]
    assert names == [name for name in order if name in names] and "dumbbell_arrows" in names
    spec, ctx = _dumbbell_case([*DUMBBELL_ROWS, *DUMBBELL_RESIDUE])
    after = _touch(spec, ctx, *(touch.fn for touch in touches))
    rows = {str(label) for trace in after["data"] for label in trace["y"]}
    arrows = _arrows(after)
    assert len(rows) == len(arrows) == len(_guide_shapes(after)) == len(_link_shapes(after))
    assert {arrow["y"] for arrow in arrows} == rows
    assert all(arrow["xref"] == "x" and arrow["axref"] == "pixel" for arrow in arrows)
    texts = [note["text"] for note in after["layout"]["annotations"]]
    if "dumbbell_column" in names:
        column = _column_notes(after)
        assert len(column) == len(rows) and {note["y"] for note in column} == rows
        assert all(note["xref"] == "paper" and note["x"] == 1 for note in column)
        assert texts.count("<b>차이</b>") == 1
    if "dumbbell_note" in names:
        assert texts.count(f"차이 없음 {len(DUMBBELL_RESIDUE)}줄") == 1
        assert not rows & {label for label, _, _ in DUMBBELL_RESIDUE}
