# Purpose: HOME 손질 차례 표 · 역할 찾기 · 빈 표의 무손 이음을 지킨다.

"""HOME 차트 손질 이음(`api.home_touch`).

- **빈 표의 무손 이음**: 손질 · 새 덩이 표가 비면 응답 덩이가 손질 길을 거치지 않은 덩이(그림을
  `figure_payload(Figure)` 로 바로 실은 지금 길)와 바이트까지 같다 — 질의 꼴 넷 × 테마 둘.
- **표 차례**: 이은 표 차례(덩이 차례가 아님)로 걸리고, 앞 줄이 `ctx.notes` 에 남긴 값을 뒤 줄이
  읽으며, 새 덩이는 손질 **뒤** 사전을 받는다. 이음 차례 · 장부 id 는 이름으로 못박는다.
- **역할**: `roles` 가 질의 꼴 넷(기본 · 확보율 보정 · 선행 B/O · 차이 보기)에서 trace 마다 역할
  하나를 고른다 — 있는 꼴만 단언하고 수는 응답에서 센다(합성 표본).
- **손질 함수 그물**: 표에 든 모든 줄(뒤 갈래 줄 포함)이 받은 사전을 고치지 않고 새 사전을
  돌려주는지 본다.
- 덤벨 줄 거르기는 줄 단계이고 `plan_detail().comparison_rows` 는 그대로다(요약 엑셀이 같은 줄).
"""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator, Mapping
from datetime import date
from pathlib import Path
from typing import Any, cast

import pandas as pd
import pytest
from home_touch_support import (
    FIGURE_NAMES,
    SHAPES,
    HomeScene,
    changed_paths,
    home_blocks,
    home_body,
    home_scene,
    home_specs,
    outside,
    plain_values,
    untouched_specs,
)

from capa_simulation.api import home_marks, home_touch, home_view
from capa_simulation.api.home_touch import Extra, Touch, TouchContext


@pytest.fixture(scope="module")
def scene(tmp_path_factory: pytest.TempPathFactory) -> Iterator[HomeScene]:
    with home_scene(tmp_path_factory.mktemp("home-touch")) as made:
        yield made


def _meta(spec: Mapping[str, Any]) -> Any:
    return (spec.get("layout") or {}).get("meta")


def _marked(spec: dict[str, Any], _ctx: TouchContext) -> dict[str, Any]:
    """시험 손질 — 새 사전에 layout.meta 표지 하나."""
    return {**spec, "layout": {**spec["layout"], "meta": {"touched": "hc-test"}}}


# --------------------------------------------------------------------------- 빈 표의 무손 이음
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("shape", SHAPES)
def test_an_empty_table_answers_byte_for_byte_like_the_figures_it_was_built_from(
    scene: HomeScene, shape: str, theme: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.api import figures

    query = scene.query(shape, theme=theme)
    kinds: list[str] = []
    real = figures.figure_payload

    def spy(figure: Any, **kwargs: Any) -> dict[str, Any]:
        kinds.append("spec" if isinstance(figure, Mapping) else type(figure).__name__)
        return real(figure, **kwargs)

    monkeypatch.setattr(figures, "figure_payload", spy)
    monkeypatch.setattr(home_touch, "TOUCHES", ())
    monkeypatch.setattr(home_touch, "EXTRA_BLOCKS", ())
    seamed = home_body(scene.app, query)["data"]["blocks"]
    assert kinds and set(kinds) == {"spec"}, kinds

    # 손질 길을 거치지 않는 길 — 그림을 사전으로 풀지 않고 Figure 그대로 figure_payload 에 싣는다.
    kinds.clear()
    monkeypatch.setattr(home_touch, "specs_of", dict)
    monkeypatch.setattr(home_touch, "apply_all", lambda specs, _ctx: specs)
    monkeypatch.setattr(home_touch, "extras", lambda _specs, _ctx: {})
    plain = home_body(scene.app, query)["data"]["blocks"]
    assert kinds and set(kinds) == {"Figure"}, kinds

    assert list(seamed) == list(plain)
    assert json.dumps(seamed, ensure_ascii=False) == json.dumps(plain, ensure_ascii=False)
    figures_in_answer = {name for name in seamed if "data" in (seamed[name] or {})}
    wanted = {f"home/{name}" for name in FIGURE_NAMES} | (
        {"home/dumbbell"} if shape == "gap" else set()
    )
    assert figures_in_answer == wanted


# --------------------------------------------------------------------------- 표 차례 · 새 덩이
def test_rows_run_in_table_order_and_extras_read_the_touched_specs(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`lob.labels` 는 덩이 차례로는 `lob.months` 보다 앞이지만, 표에서 뒤에 단 줄은 뒤에 걸려 앞
    줄이 남긴 값을 읽는다. 새 덩이는 손질 뒤 사전을 받고 앞 덩이 결과를 `ctx.notes` 로 읽는다."""

    def first(spec: dict[str, Any], ctx: TouchContext) -> dict[str, Any]:
        ctx.notes["order"] = ["lob.months"]
        return _marked(spec, ctx)

    def second(spec: dict[str, Any], ctx: TouchContext) -> dict[str, Any]:
        ctx.notes["order"] = [*ctx.notes["order"], "lob.labels"]
        return spec

    def seen(specs: Mapping[str, dict[str, Any] | None], ctx: TouchContext) -> dict[str, Any]:
        lob = specs["lob.months"]
        assert lob is not None
        return {"meta": _meta(lob), "order": ctx.notes["order"]}

    def after(_specs: Mapping[str, dict[str, Any] | None], ctx: TouchContext) -> dict[str, Any]:
        return {"read": ctx.notes["probe.seen"]["order"]}

    monkeypatch.setattr(
        home_touch,
        "TOUCHES",
        (Touch("hc-test", "lob.months", first), Touch("hc-test", "lob.labels", second)),
    )
    monkeypatch.setattr(
        home_touch,
        "EXTRA_BLOCKS",
        (
            Extra("hc-test", "probe.seen", seen),
            Extra("hc-test", "probe.none", lambda _specs, _ctx: None),
            Extra("hc-test", "probe.after", after),
        ),
    )
    blocks = home_blocks(scene.app)
    assert blocks["home/probe.seen"] == {
        "meta": {"touched": "hc-test"},
        "order": ["lob.months", "lob.labels"],
    }
    assert blocks["home/probe.after"] == {"read": ["lob.months", "lob.labels"]}
    assert "home/probe.none" not in blocks
    assert _meta(blocks["home/lob.months"]) == {"touched": "hc-test"}
    # 새 덩이는 응답 끝에 붙는다.
    assert list(blocks)[-2:] == ["home/probe.seen", "home/probe.after"]


def test_apply_runs_only_the_rows_of_one_block_in_table_order() -> None:
    calls: list[str] = []

    def mark(tag: str) -> Any:
        def fn(spec: dict[str, Any], _ctx: TouchContext) -> dict[str, Any]:
            calls.append(tag)
            return {**spec, "seen": [*spec.get("seen", []), tag]}

        return fn

    table = (
        Touch("hc-test-a", "lob.months", mark("a")),
        Touch("hc-test-b", "lob.labels", mark("b")),
        Touch("hc-test-c", "lob.months", mark("c")),
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(home_touch, "TOUCHES", table)
        ctx = cast(TouchContext, None)
        assert home_touch.apply("lob.months", {"data": []}, ctx) == {"data": [], "seen": ["a", "c"]}
        assert calls == ["a", "c"]
        out = home_touch.apply_all({"lob.months": {"data": []}, "dumbbell": None}, ctx)
        assert out == {"lob.months": {"data": [], "seen": ["a", "c"]}, "dumbbell": None}


def test_every_row_in_the_table_returns_a_new_spec_and_leaves_its_input_alone(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """표에 든 모든 줄(뒤 갈래 줄 포함) + 시험 줄 둘을 감싸 받은 사전을 맞댄다."""
    rows: list[tuple[str, str, bool, bool]] = []

    def guarded(touch: Touch) -> Touch:
        def fn(spec: dict[str, Any], ctx: TouchContext) -> dict[str, Any]:
            before = copy.deepcopy(spec)
            out = touch.fn(spec, ctx)
            rows.append((touch.ledger, touch.block, spec == before, out is not spec))
            return out

        return Touch(touch.ledger, touch.block, fn)

    table = (
        *home_touch.TOUCHES,
        Touch("hc-test", "lob.months", _marked),
        Touch("hc-test", "dumbbell", _marked),
    )
    monkeypatch.setattr(home_touch, "TOUCHES", tuple(guarded(touch) for touch in table))
    for shape in SHAPES:
        specs = home_specs(scene.app, scene.query(shape))
        assert _meta(specs["lob.months"]) == {"touched": "hc-test"}, shape
        if "dumbbell" in specs:
            assert _meta(specs["dumbbell"]) == {"touched": "hc-test"}
    assert ("hc-test", "dumbbell") in {(ledger, block) for ledger, block, _, _ in rows}
    broken = [row for row in rows if not (row[2] and row[3])]
    assert not broken, f"받은 사전을 고쳤거나 그 사전을 그대로 돌려준 줄: {broken}"


def test_untouched_specs_empty_the_table_only_for_that_call(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(home_touch, "TOUCHES", (Touch("hc-test", "lob.months", _marked),))
    before = untouched_specs(scene.app, "", monkeypatch)
    after = home_specs(scene.app)
    assert _meta(before["lob.months"]) is None
    assert changed_paths(before["lob.months"], after["lob.months"]) == ["layout.meta"]
    assert len(home_touch.TOUCHES) == 1


# --------------------------------------------------------------------------- 맥락
def test_the_context_carries_the_request_today_theme_and_label_width(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.api import shortening_view
    from capa_simulation.components.home_dimensions import DASHBOARD_LABEL_COLUMN_WIDTH_PX

    held: list[TouchContext] = []

    def keep(spec: dict[str, Any], ctx: TouchContext) -> dict[str, Any]:
        held.append(ctx)
        return spec

    monkeypatch.setattr(home_touch, "TOUCHES", (Touch("hc-test", "lob.months", keep),))
    body = home_body(scene.app, scene.query("base", theme="dark", today="2026-03-15"))
    [ctx] = held
    # 스위치가 꺼져 있으면 질의 today 를 읽지 않는다 — 요청의 업무 오늘(응답 머리와 같은 값).
    assert ctx.today == date.fromisoformat(body["data"]["meta"]["today"])
    assert ctx.mode == "dark" and ctx.done.query.mode == "dark"
    assert ctx.label_width == DASHBOARD_LABEL_COLUMN_WIDTH_PX
    assert ctx.notes == {"dumbbell.dropped": 0}

    monkeypatch.setenv(shortening_view.TODAY_QUERY_ENV, "1")
    held.clear()
    home_body(scene.app, scene.query("base", today="2026-03-15"))
    assert [item.today for item in held] == [date(2026, 3, 15)]
    from asgi_driver import http

    refused = http(scene.app, "GET", "/api/v1/views/home?today=not-a-date")
    assert refused.status == 422
    assert json.loads(refused.body)["error"] == "bad_today"


# --------------------------------------------------------------------------- 덤벨 줄
def test_comparison_rows_hand_back_the_same_frame_when_no_row_shows_zero() -> None:
    """빼는 줄이 없으면 받은 표 그대로다(거르기 규칙은 `test_web_home_touch_plan.py`)."""
    frame = pd.DataFrame({"분류": ["A"], "현재": [2.0], "비교": [1.0], "차이": [1.0]})
    rows, dropped = home_touch.comparison_rows(frame)
    assert rows is frame and dropped == 0
    assert home_touch.comparison_rows(None) == (None, 0)


def test_dumbbell_rows_are_filtered_at_the_row_step_and_the_detail_rows_stay(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """덤벨은 줄 단계(`comparison_rows`)가 돌려준 줄을 그리고, 뺀 줄 수는 `ctx.notes` 로 넘어가며,
    `plan_detail().comparison_rows`(요약 엑셀이 읽는 줄)는 그대로다."""
    from capa_simulation.components.plan_comparison_dumbbell import CURRENT_NAME

    held: dict[str, Any] = {}

    def doubled(rows: pd.DataFrame | None) -> tuple[pd.DataFrame | None, int]:
        assert rows is not None and not rows.empty
        held["rows"], held["copy"] = rows, rows.copy()
        return rows.assign(**{CURRENT_NAME: rows[CURRENT_NAME] * 2}), 7

    def probe(spec: dict[str, Any], ctx: TouchContext) -> dict[str, Any]:
        held["dropped"] = ctx.notes["dumbbell.dropped"]
        held["detail"] = ctx.frames.plan_detail().comparison_rows
        return spec

    monkeypatch.setattr(home_touch, "comparison_rows", doubled)
    monkeypatch.setattr(home_touch, "TOUCHES", (Touch("hc-test", "dumbbell", probe),))
    specs = home_specs(scene.app, scene.query("gap"))
    assert held["detail"] is held["rows"] and held["rows"].equals(held["copy"])
    assert held["dropped"] == 7
    dumbbell = specs["dumbbell"]
    [current] = home_touch.roles("dumbbell", dumbbell)["current"]
    drawn = sorted(float(value) for value in plain_values(dumbbell["data"][current]["x"]))
    assert drawn == sorted(float(value) * 2 for value in held["copy"][CURRENT_NAME])

    # 모두 빠지면 지금 빈 글 길(그림 대신 「두 시나리오의 계획 물량이 같습니다.」).
    monkeypatch.setattr(home_touch, "comparison_rows", lambda rows: (rows.iloc[0:0], len(rows)))
    blocks = home_blocks(scene.app, scene.query("gap"))
    assert "home/dumbbell" not in blocks
    assert blocks["home/dumbbell.empty"] == {"items": [home_view.DUMBBELL_SAME_TEXT]}


# --------------------------------------------------------------------------- 역할
@pytest.mark.parametrize("shape", SHAPES)
def test_roles_give_every_trace_one_role_by_name_axis_and_shape(
    scene: HomeScene, shape: str
) -> None:
    specs = home_specs(scene.app, scene.query(shape))
    assert set(specs) == set(FIGURE_NAMES) | ({"dumbbell"} if shape == "gap" else set())
    found = {name: home_touch.roles(name, spec) for name, spec in specs.items()}
    for name, spec in specs.items():
        assert set(found[name]) == set(home_touch.ROLES[name]), name
        flat = sorted(index for indices in found[name].values() for index in indices)
        assert flat == list(range(len(spec["data"]))), name
    adjusted = shape == "execution"

    data = specs["lob.months"]["data"]
    lob = found["lob.months"]
    assert lob["other"] == []
    # 보정한 달은 값 막대가 네모 머리 둘째 trace 로 갈린다(같은 이름).
    assert len(lob["lob_bar"]) == (2 if adjusted else 1)
    assert all(data[i]["type"] == "bar" and data[i]["name"] == "B/N 공정" for i in lob["lob_bar"])
    assert len(lob["density_line"]) == 1
    assert len(lob["density_before_line"]) == (1 if shape == "advance" else 0)
    assert data[lob["density_line"][0]]["name"] == "Density"
    assert lob["share_pie"] == [i for i, trace in enumerate(data) if trace["type"] == "pie"]
    assert lob["top5_bar"] and all(data[i]["xaxis"] == "x2" for i in lob["top5_bar"])
    assert bool(lob["lob_delta"]) == adjusted and bool(lob["lob_ring"]) == adjusted
    assert bool(lob["top5_delta"]) == adjusted
    for role, axis in (("lob", "x"), ("top5", "x2")):
        for index in lob[f"{role}_delta"] + lob[f"{role}_ring"]:
            assert data[index].get("name") is None and data[index]["xaxis"] == axis
        assert all("base" in data[i] for i in lob[f"{role}_delta"])
        assert all(data[i]["hoverinfo"] == "skip" for i in lob[f"{role}_ring"])

    bars = specs["bottleneck.months"]["data"]
    bn = found["bottleneck.months"]
    assert bn["hit"] == [0] and bn["other"] == []
    assert len(bn["track"]) == len(bn["value"]) == len(bn["name"]) == 1
    assert bool(bn["delta"]) == adjusted
    [track], [value] = bn["track"], bn["value"]
    assert isinstance(bars[track]["marker"]["color"], str)
    assert isinstance(bars[value]["marker"]["color"], list)
    assert all(track < index < value for index in bn["delta"])
    assert all(index > value for index in bn["ring"])
    assert bars[bn["name"][0]]["mode"] == "text"

    key = found["key_process.months"]
    assert [len(key[role]) for role in ("hit", "cell", "text", "other")] == [1, 1, 1, 0]

    plan_data = specs["plan_detail.months"]["data"]
    plan = found["plan_detail.months"]
    assert len(plan["header_text"]) == len(plan["value_text"]) == 1
    assert plan["header_text"][0] < plan["value_text"][0]
    assert all(text.startswith("<b>") for text in plan_data[plan["header_text"][0]]["text"])
    # 월 칸 그림에는 표적 막대가 없고, 자르는 축 글(있으면)만 other 다.
    assert plan["hit"] == []
    assert plan["other"] == [i for i, trace in enumerate(plan_data) if trace.get("xaxis")]

    for name in home_touch.LABEL_BLOCKS:
        label_data = specs[name]["data"]
        bars = [i for i, trace in enumerate(label_data) if trace.get("type") == "bar"]
        assert found[name]["hit"] == bars, name
        assert len(found[name]["other"]) == len(label_data) - len(bars), name

    if shape == "gap":
        dumbbell = found["dumbbell"]
        assert [len(dumbbell[role]) for role in ("current", "comparison", "other")] == [1, 1, 0]


def test_roles_split_unnamed_bars_into_delta_and_ring_on_each_axis() -> None:
    """합성 표본이 세우지 못하는 꼴(Top 5 · 상세 B/N 증가 테 — 표본 확보율이 막대를 자르는 띠
    위라 늘림이 보이지 않음)도 같은 규칙으로 가른다 — 손으로 지은 trace 꼴."""
    lob = {
        "data": [
            {"type": "bar", "name": "B/N 공정", "xaxis": "x"},
            {"type": "bar", "xaxis": "x", "base": [0]},
            {"type": "bar", "xaxis": "x", "hoverinfo": "skip"},
            {"type": "scatter", "name": "Density (선행 B/O 전)", "xaxis": "x"},
            {"type": "scatter", "name": "Density", "xaxis": "x"},
            {"type": "bar", "name": "B/N Capa Top 5", "xaxis": "x2"},
            {"type": "bar", "xaxis": "x2", "base": [0]},
            {"type": "bar", "xaxis": "x2", "hoverinfo": "skip"},
            {"type": "pie"},
            {"type": "bar", "name": "다른 막대", "xaxis": "x"},
            {"type": "bar", "xaxis": "x3"},
            {"type": "scatter", "name": "다른 선"},
        ]
    }
    assert home_touch.roles("lob.months", lob) == {
        "lob_bar": [0],
        "lob_delta": [1],
        "lob_ring": [2],
        "density_line": [4],
        "density_before_line": [3],
        "top5_bar": [5],
        "top5_delta": [6],
        "top5_ring": [7],
        "share_pie": [8],
        "other": [9, 10, 11],
    }
    skip = {"type": "bar", "orientation": "h", "hoverinfo": "skip"}
    bottleneck = {
        "data": [
            {"type": "bar", "orientation": "h", "hovertemplate": "%{customdata[0]}"},
            {**skip, "marker": {"color": "track"}},
            {**skip, "marker": {"color": ["delta"]}},
            {**skip, "marker": {"color": ["value"]}},
            {**skip, "marker": {"color": "ring"}},
            {"type": "scatter", "mode": "text", "hoverinfo": "skip"},
        ]
    }
    assert home_touch.roles("bottleneck.months", bottleneck) == {
        "hit": [0],
        "track": [1],
        "delta": [2],
        "value": [3],
        "ring": [4],
        "name": [5],
        "other": [],
    }
    labels = {"data": [{"type": "scatter"}, {"type": "bar", "hoverinfo": "text"}]}
    assert home_touch.roles("plan_detail.labels", labels) == {"hit": [1], "other": [0]}
    plan = {
        "data": [
            {"type": "scatter", "mode": "text"},
            {"type": "scatter", "mode": "text"},
            {"type": "scatter", "mode": "text", "xaxis": "x2"},
        ]
    }
    assert home_touch.roles("plan_detail.months", plan) == {
        "header_text": [0],
        "value_text": [1],
        "hit": [],
        "other": [2],
    }


def test_roles_of_an_unknown_block_are_all_other() -> None:
    assert home_touch.roles("nothing", {"data": [{}, {}]}) == {"other": [0, 1]}
    assert home_touch.roles("lob.months", {"data": []})["lob_bar"] == []


# --------------------------------------------------------------------------- 이음
def test_the_seams_are_pinned_by_name_and_every_row_has_a_ledger(
    scene: HomeScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert home_touch.TOUCHES == (
        *home_touch.TOUCHES_L0B,
        *home_touch.TOUCHES_L1,
        *home_touch.TOUCHES_L2A,
        *home_touch.TOUCHES_L3,
    )
    assert home_touch.EXTRA_BLOCKS == (
        *home_touch.EXTRA_L0A,
        *home_touch.EXTRA_L1,
        *home_touch.EXTRA_L2B,
        *home_touch.EXTRA_L3,
    )
    for rows in (home_touch.TOUCHES, home_touch.EXTRA_BLOCKS):
        pairs = [(row.ledger, row.block) for row in rows]
        assert all(ledger.startswith("hc-") for ledger, _ in pairs), pairs
        assert len(set(pairs)) == len(pairs), pairs
    known = {name for name, _config, _click in home_view.FIGURE_BLOCKS} | {"dumbbell"}
    assert {touch.block for touch in home_touch.TOUCHES} <= known
    # 새 덩이는 있는 덩이 이름을 덮지 않는다.
    extra_names = {f"home/{extra.block}" for extra in home_touch.EXTRA_BLOCKS}
    monkeypatch.setattr(home_touch, "EXTRA_BLOCKS", ())
    assert not extra_names & set(home_blocks(scene.app, scene.query("gap")))
    # 갈래 함수 자리는 머리 주석 차례대로, 표는 그 뒤(표가 부를 함수가 먼저 선다).
    source = Path(home_touch.__file__).read_text(encoding="utf-8")
    heads = [
        "# ---- L0b 라벨 칸 200 · 띠 40 ----",
        "# ---- L2a 계획 세부수량 · 덤벨 ----",
        "# ---- L1 생산계획 LOB 덩이 ----",
        "# ---- L2b 요약 ----",
        "# ---- L3 주요공정 · 상세 B/N ----",
    ]
    places = [source.index(head) for head in heads]
    assert places == sorted(places)
    assert places[-1] < source.index("TOUCHES_L0B: tuple[Touch, ...]")
    # 묶음마다 바로 위에 칸막이 주석 한 줄 — 이웃 묶음을 나란히 채워도 합칠 때 줄이 맞닿지 않는다.
    lines = source.splitlines()
    bundles = [
        f"{name}: tuple[{kind}, ...]"
        for kind, names in (
            ("Touch", ("TOUCHES_L0B", "TOUCHES_L1", "TOUCHES_L2A", "TOUCHES_L3", "TOUCHES")),
            ("Extra", ("EXTRA_L0A", "EXTRA_L1", "EXTRA_L2B", "EXTRA_L3", "EXTRA_BLOCKS")),
        )
        for name in names
    ]
    for bundle in bundles:
        [at] = [index for index, line in enumerate(lines) if line.startswith(bundle)]
        assert lines[at - 1].startswith("# "), bundle


def test_marks_answers_the_empty_shape_for_now() -> None:
    made = home_marks.marks({}, cast(TouchContext, None))
    assert made == {
        "cols": [],
        "lob": [],
        "top5": [],
        "key": [],
        "bn": [],
        "now": None,
        "lob_label": None,
    }
    assert set(made) == set(home_marks.Marks.__annotations__)


# --------------------------------------------------------------------------- 바뀐 경로 도우미
def test_changed_paths_name_every_changed_added_and_removed_leaf() -> None:
    before = {
        "data": [{"y": [1, 2, 3], "name": "a"}, {"x": [0]}],
        "layout": {"width": 10, "xaxis": {"range": [0, 1]}},
    }
    after = {
        "data": [{"y": [1, 9, 3], "name": "a", "text": ["t"]}, {"x": [0, 1]}],
        "layout": {"xaxis": {"range": [0, 1.0]}, "height": 5},
    }
    assert changed_paths(before, after) == [
        "data[0].y[1]",
        "data[0].text",
        "data[1].x",
        "layout.width",
        "layout.height",
    ]
    assert changed_paths(before, copy.deepcopy(before)) == []
    assert changed_paths({"a": [1]}, {"a": {"b": 1}}) == ["a"]
    assert changed_paths({"a": True}, {"a": 1}) == ["a"]
    assert changed_paths(1, 2) == [""]


def test_plain_values_unpack_typed_arrays() -> None:
    import base64

    import numpy as np

    packed = base64.b64encode(np.array([1.5, 2.0]).tobytes()).decode()
    assert plain_values({"dtype": "f8", "bdata": packed}) == [1.5, 2.0]
    assert plain_values([1, 2]) == [1, 2]
    assert plain_values(None) == []


def test_outside_keeps_brackets_literal_and_star_wide() -> None:
    paths = ["data[0].y[1]", "data[12].y", "data[3].marker.color", "layout.shapes[2].x0"]
    assert outside(paths, ["data[*].y*"]) == ["data[3].marker.color", "layout.shapes[2].x0"]
    assert outside(paths, ["data[*].y"]) == [
        "data[0].y[1]",
        "data[3].marker.color",
        "layout.shapes[2].x0",
    ]
    # `[1]` 은 글자 무리가 아니라 글자 그대로다.
    assert outside(["data[1].y", "data1.y"], ["data[1]*"]) == ["data1.y"]
    assert outside(paths, ["data[?].*", "layout.*"]) == ["data[12].y"]
    assert outside([], ["*"]) == []
