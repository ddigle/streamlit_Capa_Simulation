# Purpose: HOME 겹층 재료(home/marks)의 칸 자리 · 판정 · 이번 달 · 라벨 칸 LOB 행 자리를 지킨다.

"""HOME 겹층 재료(`api.home_marks` — 새 덩이 `home/marks`).

- **자리**: 질의 꼴 넷(기본 · 확보율 보정 · 선행 B/O · 차이 보기)과 과거 실적 판에서 marks 칸
  자리가 그림 덩이의 막대 · 칸 자리와 1px 안이다. 기대 자리는 응답의 그림 덩이(손질 뒤 그대로)에서
  이 시험이 따로 센다(축 범위 · 자리 · 막대 폭 · base).
- **판정 · 값**: 판정은 계산 결과의 확보율 × `thresholds.status` 이고, 과거 실적 · 연 합계 칸은
  `None` 이다. 이동 정보가 있는 칸은 그 정보(그림 customdata 끝)의 공정 · 달 · 확보율과 같다.
- **Top 5 자리** = `top5.keys` 자리(같은 셈 — 손질 표를 비운 판).
- **손질 뒤 · 읽기만**: marks 는 손질 뒤 사전에서 재고, 나머지 덩이는 marks 줄이 없는 응답과
  바이트까지 같다.
- **이번 달**: 시험 판 스위치의 질의 `today` 가 월 축 안 · 밖.

장면은 손질 시험 장면(`home_touch_support.home_scene`)에 주요공정 프리셋 하나(첫 응답의 B/N
공정)와 첫 계산 달 앞 달의 과거 실적, 그리고 보정을 심지 않은 계산 달 하나의 달 예외 판정 기준을
더 심는다 — 합성 표본은 주요공정 히트맵 · 과거 칸 · 달 예외가 비어 있어서다(달 예외가 없으면 「그
달 기준」 과 「기본 기준」 판정이 갈리지 않는다). 공정 · 달은 첫 응답에서 읽는다.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd
import pytest
from home_touch_support import (
    SHAPES,
    HomeScene,
    figure_specs,
    home_blocks,
    home_scene,
    plain_values,
)

from capa_simulation.api import home_marks, home_touch
from capa_simulation.api.home_touch import Extra, Touch, TouchContext

PAST: str = "past"
LOOKS = (*SHAPES, PAST)
TOLERANCE_PX = 1.0


@dataclass(frozen=True)
class Seeded:
    """심은 장면 — 과거 실적 판 질의(첫 계산 달 앞 달부터)와 심은 주요공정 · 과거 달 · 달 예외
    기준을 심은 계산 달."""

    scene: HomeScene
    past_query: str
    key_processes: tuple[str, ...]
    past_month: int
    exception_month: int

    def query(self, look: str, **extra: Any) -> str:
        if look == PAST:
            return "&".join(
                part for part in (self.past_query, self.scene.query("base", **extra)) if part
            )
        return self.scene.query(look, **extra)


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Seeded]:
    from capa_simulation.persistence.cache import (
        clear_global_key_process_cache,
        clear_global_past_data_cache,
        clear_global_securement_threshold_cache,
    )
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.services.past_data import (
        PAST_DETAIL_COLUMNS,
        PAST_SECUREMENT_COLUMNS,
        empty_past_table,
    )

    with home_scene(tmp_path_factory.mktemp("home-marks")) as scene:
        links = [item["link"] for item in home_blocks(scene.app)["home/top5.keys"]["items"]]
        months = sorted({int(link[1]) for link in links})
        processes = tuple(dict.fromkeys(str(link[0]) for link in links))[:2]
        first = months[0]
        past = first - 1 if first % 100 > 1 else first - 89
        repository = DuckDBScenarioRepository(scene.database)
        repository.replace_global_key_process_presets([("시험 그룹", processes)], source="시험")
        repository.replace_global_past_data(
            {
                "월별": pd.DataFrame(
                    {"생산계획년월": [past], "Density": [9.0], "Wafer Total": [120_000.0]}
                ),
                "계획": empty_past_table(PAST_DETAIL_COLUMNS),
                "확보율": pd.DataFrame(
                    [(past, processes[0], 1.1)], columns=list(PAST_SECUREMENT_COLUMNS)
                ),
            },
            source="시험",
        )
        adjusted = {month for _, month, _ in scene.adjusted}
        exception = next(month for month in months if month not in adjusted)
        # 그 달 Top 5 칸 확보율보다 높은 확보 · 경고 기준 — 그 칸은 기본 기준과 다른 판정(부족)이다.
        rates = [float(link[2]) for link in links if int(link[1]) == exception]
        secure = warning = float(math.ceil(max(rates)) + 1)
        threshold = repository.load_global_securement_threshold()
        repository.replace_global_securement_threshold(
            threshold.default_secure,
            threshold.default_warning,
            pd.DataFrame(
                {"생산계획년월": [exception], "확보 기준": [secure], "경고 기준": [warning]}
            ),
            source="시험",
            expected_version=threshold.version,
        )
        clear_global_key_process_cache()
        clear_global_past_data_cache()
        clear_global_securement_threshold_cache()
        past_query = f"from={past}&to={months[-1]}&past=1"
        yield Seeded(scene, past_query, processes, past, exception)


def _marks(blocks: Mapping[str, Any]) -> dict[str, Any]:
    made: dict[str, Any] = blocks["home/marks"]
    return made


def _rows(made: Mapping[str, Any], name: str) -> list[dict[str, Any]]:
    """배열 줄 → 칸 이름 사전(`top5` · `bn` 은 끝 칸이 순위)."""
    cols = list(made["cols"])
    ranked = name in ("top5", "bn")
    out = []
    for row in made[name]:
        assert len(row) == len(cols) + (1 if ranked else 0), (name, row)
        cell = dict(zip(cols, row, strict=False))
        if ranked:
            cell["rank"] = row[-1]
        out.append(cell)
    return out


# --------------------------------------------------------------------------- 기대 자리(따로 셈)
def _axis(layout: Mapping[str, Any], name: str) -> tuple[float, float, float, float]:
    found = layout[f"{name[0]}axis{name[1:]}"]
    start, end = (float(value) for value in found["range"])
    low, high = (float(value) for value in (found.get("domain") or (0.0, 1.0)))
    return start, end, low, high


def _px_x(layout: Mapping[str, Any], value: float, name: str) -> float:
    start, end, low, high = _axis(layout, name)
    margin = layout.get("margin") or {}
    left, right = float(margin.get("l", 0)), float(margin.get("r", 0))
    room = float(layout["width"]) - left - right
    return left + (low + (value - start) / (end - start) * (high - low)) * room


def _px_y(layout: Mapping[str, Any], value: float, name: str) -> float:
    start, end, low, high = _axis(layout, name)
    clipped = min(max(value, min(start, end)), max(start, end))
    margin = layout.get("margin") or {}
    top, bottom = float(margin.get("t", 0)), float(margin.get("b", 0))
    room = float(layout["height"]) - top - bottom
    share = low + (clipped - start) / (end - start) * (high - low)
    return top + (1 - share) * room


def _each(value: Any, count: int, default: float) -> list[float]:
    if value is None:
        return [default] * count
    if isinstance(value, (int, float)):
        return [float(value)] * count
    return [float(item) for item in plain_values(value)]


def _upright_boxes(spec: Mapping[str, Any], axis: str) -> dict[float, list[float]]:
    """세운 막대(그 x 축) 점마다 상자 → 놓인 x 별로 합친 [왼, 위, 오른, 아래]."""
    layout = spec["layout"]
    y_axis = "y" if axis == "x" else f"y{axis[1:]}"
    out: dict[float, list[float]] = {}
    for trace in spec["data"]:
        if trace.get("type") != "bar" or trace.get("orientation") == "h":
            continue
        if (trace.get("xaxis") or "x") != axis:
            continue
        xs = plain_values(trace["x"])
        ys = plain_values(trace["y"])
        widths = _each(trace.get("width"), len(xs), 0.8)
        bases = _each(trace.get("base"), len(xs), 0.0)
        for x, y, width, base in zip(xs, ys, widths, bases, strict=True):
            left = _px_x(layout, x - width / 2, axis)
            right = _px_x(layout, x + width / 2, axis)
            ends = sorted((_px_y(layout, base, y_axis), _px_y(layout, base + y, y_axis)))
            box = [left, ends[0], right, ends[1]]
            held = out.setdefault(round(float(x), 6), box)
            out[round(float(x), 6)] = [
                min(held[0], box[0]),
                min(held[1], box[1]),
                max(held[2], box[2]),
                max(held[3], box[3]),
            ]
    return out


def _hit_boxes(spec: Mapping[str, Any]) -> list[tuple[int, list[float]]]:
    """누운 표적 막대(풍선 있는 막대) 칸마다 (달 칸 번호, [왼, 위, 오른, 아래])."""
    layout = spec["layout"]
    out = []
    for trace in spec["data"]:
        if trace.get("type") != "bar" or trace.get("hoverinfo") == "skip":
            continue
        assert trace.get("orientation") == "h"
        ys = plain_values(trace["y"])
        lengths = plain_values(trace["x"])
        bases = _each(trace.get("base"), len(ys), 0.0)
        thick = float(trace["width"])
        for y, length, base in zip(ys, lengths, bases, strict=True):
            box = [
                _px_x(layout, base, "x"),
                _px_y(layout, y + thick / 2, "y"),
                _px_x(layout, base + length, "x"),
                _px_y(layout, y - thick / 2, "y"),
            ]
            out.append((round(base), box))
    return out


def _close(row: Mapping[str, Any], box: Sequence[float]) -> bool:
    left, top, right, bottom = box
    wanted = (left, top, right - left, bottom - top)
    got = (row["x"], row["y"], row["w"], row["h"])
    return all(abs(a - b) <= TOLERANCE_PX for a, b in zip(got, wanted, strict=True))


# --------------------------------------------------------------------------- 자리
@pytest.mark.parametrize("look", LOOKS)
def test_marks_sit_on_the_bars_and_cells_of_the_figure_blocks(seeded: Seeded, look: str) -> None:
    from capa_simulation.components.home_dimensions import (
        LOB_PLOT_AREA_HEIGHT_PX,
        LOB_TOP5_LABEL_ZONE_PX,
        LOB_TOP_MARGIN_PX,
    )

    blocks = home_blocks(seeded.scene.app, seeded.query(look))
    made = _marks(blocks)
    specs = figure_specs(blocks)
    assert made["cols"] == list(home_marks.COLS)
    assert set(made) == set(home_marks.Marks.__annotations__)

    lob = _rows(made, "lob")
    bars = _upright_boxes(specs["lob.months"], "x")
    assert lob and len(lob) == len(bars)
    for row in lob:
        assert _close(row, bars[float(row["m"])]), (look, row)

    top5 = _rows(made, "top5")
    slots = _upright_boxes(specs["lob.months"], "x2")
    assert top5 and len(top5) == len(slots)
    _, _, low, high = _axis(specs["lob.months"]["layout"], "y2")
    top = LOB_TOP_MARGIN_PX + (1 - high) * LOB_PLOT_AREA_HEIGHT_PX
    height = (high - low) * LOB_PLOT_AREA_HEIGHT_PX + LOB_TOP5_LABEL_ZONE_PX
    by_month: dict[int, list[float]] = {}
    for place in sorted(slots):
        by_month.setdefault(round(place), []).append(place)
    for row in top5:
        place = by_month[row["m"]][row["rank"] - 1]
        left, _, right, _ = slots[place]
        assert _close(row, (left, top, right, top + height)), (look, row)

    for name, block in (("key", "key_process.months"), ("bn", "bottleneck.months")):
        rows = _rows(made, name)
        hits = _hit_boxes(specs[block])
        assert rows and len(rows) == len(hits), (look, name)
        for row in rows:
            assert any(m == row["m"] and _close(row, box) for m, box in hits), (look, name, row)
        # 칸 자리는 서로 겹치지 않는다(칸 하나 = 줄 하나).
        assert len({(row["x"], row["y"]) for row in rows}) == len(rows)


# marks 를 읽어 짓는 새 덩이(이음에서 marks 뒤 — `ctx.notes["marks"]`): 판정 범례 달 수(hc-head-da).
MARKS_READERS: frozenset[str] = frozenset({"legend"})


@pytest.mark.parametrize("look", LOOKS)
def test_marks_only_read_so_every_other_block_stays_byte_for_byte(
    seeded: Seeded, look: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """marks 는 읽기만 한다 — marks 줄을 뺀 응답과 나머지 덩이가 바이트까지 같다(그림 덩이 지문
    그대로). marks 를 읽어 짓는 새 덩이(`MARKS_READERS`)는 marks 와 함께 뺀다."""
    query = seeded.query(look)
    with_marks = home_blocks(seeded.scene.app, query)
    gone = {"marks", *MARKS_READERS}
    kept = tuple(extra for extra in home_touch.EXTRA_BLOCKS if extra.block not in gone)
    monkeypatch.setattr(home_touch, "EXTRA_BLOCKS", kept)
    without = home_blocks(seeded.scene.app, query)
    assert "home/marks" in with_marks and "home/marks" not in without
    rest = {
        name: block for name, block in with_marks.items() if name.removeprefix("home/") not in gone
    }
    assert list(rest) == list(without)
    assert json.dumps(rest, ensure_ascii=False) == json.dumps(without, ensure_ascii=False)


def test_marks_measure_the_touched_specs(seeded: Seeded, monkeypatch: pytest.MonkeyPatch) -> None:
    """손질 뒤 사전에서 잰다 — LOB B/N 막대를 좁히는 시험 손질을 걸면 marks 폭도 따라 좁아진다."""

    def narrow(spec: dict[str, Any], _ctx: TouchContext) -> dict[str, Any]:
        data = [
            {**trace, "width": 0.35}
            if trace.get("type") == "bar" and (trace.get("xaxis") or "x") == "x"
            else trace
            for trace in spec["data"]
        ]
        return {**spec, "data": data}

    before = _rows(_marks(home_blocks(seeded.scene.app)), "lob")
    monkeypatch.setattr(home_touch, "TOUCHES", (Touch("hc-test", "lob.months", narrow),))
    after = _rows(_marks(home_blocks(seeded.scene.app)), "lob")
    column = 100
    assert {row["w"] for row in before} == {70}
    assert {row["w"] for row in after} == {0.35 * column}
    assert [row["x"] + row["w"] / 2 for row in after] == [row["x"] + row["w"] / 2 for row in before]


def test_lob_boxes_stop_at_the_axis_range(seeded: Seeded, monkeypatch: pytest.MonkeyPatch) -> None:
    """막대 값 끝은 축 범위로 자른다 — 시험 손질로 LOB 축 위끝을 낮추면, 그 위로 솟는 막대의
    상자 위끝은 축 자리 위끝(그림 칸 위끝)에 멈춘다."""

    def squash(spec: dict[str, Any], _ctx: TouchContext) -> dict[str, Any]:
        axis = spec["layout"]["yaxis"]
        low, high = sorted(float(value) for value in axis["range"])
        lowered = {**axis, "range": [low, low + (high - low) * 0.3]}
        return {**spec, "layout": {**spec["layout"], "yaxis": lowered}}

    monkeypatch.setattr(home_touch, "TOUCHES", (Touch("hc-test", "lob.months", squash),))
    blocks = home_blocks(seeded.scene.app)
    spec = figure_specs(blocks)["lob.months"]
    ceiling = _px_y(
        spec["layout"], max(float(value) for value in spec["layout"]["yaxis"]["range"]), "y"
    )
    lob = _rows(_marks(blocks), "lob")
    bars = _upright_boxes(spec, "x")
    assert lob and len(lob) == len(bars)
    for row in lob:
        assert _close(row, bars[float(row["m"])]), row
        assert row["y"] >= ceiling - TOLERANCE_PX, row
    assert any(abs(row["y"] - ceiling) <= TOLERANCE_PX for row in lob)


def test_top5_places_are_the_keyboard_targets(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`top5.keys` 는 손질 전 Figure 에서 센다 — 손질 표를 비운 판에서 같은 셈인지 본다."""
    monkeypatch.setattr(home_touch, "TOUCHES", ())
    for look in LOOKS:
        blocks = home_blocks(seeded.scene.app, seeded.query(look))
        keys = blocks["home/top5.keys"]["items"]
        linked = [row for row in _rows(_marks(blocks), "top5") if row["link"] is not None]
        assert len(linked) == len(keys) > 0, look
        for row, key in zip(linked, keys, strict=True):
            box = (key["left"], key["top"], key["left"] + key["width"], key["top"] + key["height"])
            assert _close(row, box), (look, row, key)
            assert row["link"] == key["link"]


# --------------------------------------------------------------------------- 판정 · 값
def _holding(monkeypatch: pytest.MonkeyPatch) -> list[TouchContext]:
    """marks 줄을 감싸 그 요청의 맥락을 잡는다."""
    held: list[TouchContext] = []

    def keep(specs: Mapping[str, dict[str, Any] | None], ctx: TouchContext) -> dict[str, Any]:
        held.append(ctx)
        return home_marks.marks(specs, ctx)

    rows = tuple(
        Extra(extra.ledger, extra.block, keep) if extra.block == "marks" else extra
        for extra in home_touch.EXTRA_BLOCKS
    )
    assert any(extra.block == "marks" for extra in rows)
    monkeypatch.setattr(home_touch, "EXTRA_BLOCKS", rows)
    return held


def _expected(ctx: TouchContext, name: str, row: Mapping[str, Any]) -> tuple[Any, ...]:
    """계산 결과에서 그 칸의 공정 · 판정 · 확보율 글 · 달 · 계산 달인가 · 기본 기준 판정(과거 칸은
    판정 None)."""
    from capa_simulation.services.month_columns import month_label

    done = ctx.done
    label = done.month_labels[row["m"]]
    frame: pd.DataFrame
    if name == "lob":
        frame = ctx.frames.lob().bottleneck_capacity
        found = frame.loc[frame["년월"].astype(str) == label]
    elif name == "top5":
        frame = ctx.frames.lob().monthly_top5
        found = frame.loc[(frame["년월"].astype(str) == label) & (frame["순위"] == row["rank"])]
    else:
        frame = ctx.frames.bottleneck_details() if name == "bn" else done.securement_rate
        same = pd.Series(
            [month_label(int(value)) == label for value in frame["생산계획년월"]], index=frame.index
        )
        found = frame.loc[
            same & (frame["순위"] == row["rank"])
            if name == "bn"
            else same & (frame["공정"] == row["process"])
        ]
    assert len(found) == 1, (name, row)
    process = str(found["공정"].iloc[0])
    rate = float(found["확보율"].iloc[0])
    month = int(found["생산계획년월"].iloc[0])
    computed = month in {int(value) for value in done.calculated_months}
    verdict = done.thresholds.status(rate, month) if computed else None
    plain = done.thresholds.status(rate, None) if computed else None
    return process, verdict, f"{rate:.0%}", month, computed, plain


@pytest.mark.parametrize("look", LOOKS)
def test_verdicts_come_from_the_data_and_skip_past_and_year_total_cells(
    seeded: Seeded, look: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = _holding(monkeypatch)
    made = _marks(home_blocks(seeded.scene.app, seeded.query(look)))
    [ctx] = held
    labels = list(ctx.done.month_labels)
    totals = set(ctx.done.year_total_labels)
    past_cells = 0
    # 그 달 기준(달 예외)이 기본 기준과 다른 판정을 낸 칸 — 판정이 달을 받는지 본다.
    by_month = 0
    for name in ("lob", "top5", "key", "bn"):
        rows = _rows(made, name)
        assert rows, (look, name)
        for row in rows:
            if row["process"] is None:
                assert row["verdict"] is None and row["link"] is None, (name, row)
                continue
            process, verdict, rate, month, computed, plain = _expected(ctx, name, row)
            assert (row["process"], row["verdict"], row["rate"]) == (process, verdict, rate)
            assert labels[row["m"]] not in totals or row["verdict"] is None
            if not computed:
                past_cells += 1
                assert row["link"] is None, (name, row)
                continue
            if verdict != plain:
                assert month == seeded.exception_month, (name, row)
                by_month += 1
            # 이동 정보(그림 customdata 끝)는 같은 공정 · 달 · 확보율이다.
            link = row["link"]
            assert link[0] == row["process"], (name, row)
            assert int(link[1]) == month, (name, row)
            assert f"{float(link[2]):.0%}" == row["rate"], (name, row)
    # 과거 실적 판은 네 그림 모두 과거 칸이 서고 판정 없이 실린다.
    assert (past_cells >= 4) is (look == PAST), (look, past_cells)
    assert by_month > 0, look


def test_the_corrected_month_reads_the_corrected_rate(seeded: Seeded) -> None:
    """확보율 보정을 켜면 내린 달의 B/N 칸 판정 · 값이 보정 뒤 확보율을 따른다(그림 막대 색과 같은
    길 — 데이터)."""
    base = {
        (row["m"], row["rank"]): row for row in _rows(_marks(home_blocks(seeded.scene.app)), "bn")
    }
    corrected = _rows(_marks(home_blocks(seeded.scene.app, seeded.query("execution"))), "bn")
    lowered_process, lowered_month, _ = seeded.scene.adjusted[0]
    changed = [
        row
        for row in corrected
        if row["link"] is not None
        and row["process"] == lowered_process
        and int(row["link"][1]) == lowered_month
    ]
    assert len(changed) == 1
    [row] = changed
    assert row["rate"] == "80%" and row["verdict"] == "shortage"
    assert base[(row["m"], row["rank"])]["rate"] != row["rate"]


# --------------------------------------------------------------------------- 이번 달 · 라벨 칸
def test_now_is_the_request_today_month_when_it_is_on_the_axis(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.api import shortening_view
    from capa_simulation.services.month_columns import month_label

    blocks = home_blocks(seeded.scene.app)
    labels = blocks["home/axis"]["month_labels"]
    computed = [label for label in labels if "." in label]
    inside = computed[len(computed) // 2]
    year, month = 2000 + int(inside[:2]), int(inside[3:])
    monkeypatch.setenv(shortening_view.TODAY_QUERY_ENV, "1")
    made = _marks(
        home_blocks(seeded.scene.app, seeded.query("base", today=f"{year}-{month:02d}-15"))
    )
    assert made["now"] == {"m": labels.index(inside), "label": inside}
    assert month_label(year * 100 + month) == inside
    outside = date(year + 30, 1, 1).isoformat()
    assert _marks(home_blocks(seeded.scene.app, seeded.query("base", today=outside)))["now"] is None


def test_lob_label_is_the_lob_bar_row_of_the_label_column(seeded: Seeded) -> None:
    blocks = home_blocks(seeded.scene.app)
    made = _marks(blocks)
    specs = figure_specs(blocks)
    layout = blocks["home/layout"]
    box = made["lob_label"]
    labels = specs["lob.labels"]["layout"]
    months = specs["lob.months"]["layout"]
    low, high = (float(value) for value in labels["yaxis"]["domain"])
    assert box["x"] == 0 and box["w"] == layout["label_width"]
    assert abs(box["y"] - (1 - high) * float(labels["height"])) <= TOLERANCE_PX
    assert abs(box["h"] - (high - low) * float(labels["height"])) <= TOLERANCE_PX
    # 월 칸 B/N 막대 행과 같은 높이 띠(두 칸 짝).
    month_low, month_high = (float(value) for value in months["yaxis"]["domain"])
    assert abs(box["y"] - (1 - month_high) * float(months["height"])) <= TOLERANCE_PX
    assert abs(box["h"] - (month_high - month_low) * float(months["height"])) <= TOLERANCE_PX


def test_marks_answer_size_per_cell(seeded: Seeded) -> None:
    """응답 크기(샘플 관측 — 보고용). 칸 하나가 너무 커지지 않게만 본다(상세 B/N 780칸 어림)."""
    made = _marks(home_blocks(seeded.scene.app))
    cells = sum(len(made[name]) for name in ("lob", "top5", "key", "bn"))
    size = len(json.dumps(made, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    assert cells > 0
    assert size / cells < 256, (size, cells)
