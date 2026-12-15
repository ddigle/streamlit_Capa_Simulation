# Purpose: 지문 대조 바닥(fp_core)의 정규화 · 요약값 · 견줌 규칙과 직렬화 함정을 잡는지 고정한다.

"""지문 대조 바닥 — 설계 `react-1201/fingerprint.md` 4장 규칙 · 6-3 실패 줄 · 9장 직렬화 함정."""

from __future__ import annotations

import datetime as dt
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import fp_core  # noqa: E402

HEADER = {"input": "합성", "today": "2026-11-02"}


def _frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": [202611, 202612, 202701],
            "공정": ["DEMO_공정_A", "DEMO_공정_B", "DEMO_공정_A"],
            "확보율": [0.96096096096096, 1.0400000049, 0.2186767653112],
            "소요대수": [33.3, 19.230769230769, 0.012345678912],
        }
    )


def _manifest(blocks: dict[str, fp_core.Block], **header: Any) -> dict[str, Any]:
    return fp_core.manifest({**HEADER, **header}, blocks)


def _codes(found: list[fp_core.Finding]) -> list[str]:
    return [finding.code for finding in found]


def test_blank_values_and_number_shapes_fold_to_one_form() -> None:
    assert [fp_core.canon(v) for v in (None, math.nan, pd.NA, pd.NaT, np.float64("nan"))] == [
        None
    ] * 5
    assert (
        fp_core.canon(-0.0) == 0 and fp_core.canon(3.0) == 3 and isinstance(fp_core.canon(3.0), int)
    )
    assert fp_core.canon(math.inf) == "+inf" and fp_core.canon(-math.inf) == "-inf"
    assert fp_core.canon(np.int64(7)) == 7 and fp_core.canon(np.bool_(True)) is True
    # 느슨 = 유효숫자 10자리, 엄격 = 최단 표기 그대로.
    assert fp_core.canon(0.123456789012345, loose=True) == 0.123456789
    assert fp_core.canon(0.123456789012345) == 0.123456789012345


def test_dates_become_iso_text_and_month_integers_stay_integers() -> None:
    assert fp_core.canon(pd.Timestamp("2026-11-02")) == "2026-11-02"
    assert fp_core.canon(dt.datetime(2026, 11, 2, 9, 30)) == "2026-11-02T09:30:00"
    aware = dt.datetime(2026, 11, 2, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=9)))
    assert fp_core.canon(aware) == "2026-11-02"  # UTC 로 옮기면 0시 정각 → 날짜만
    assert fp_core.canon(202611) == 202611


def test_visible_text_strips_markup_icons_and_badges() -> None:
    markdown = "#### :material/priority_high: 경고 기준 미달 :red-badge[집중 관리]"
    assert fp_core.visible_text(markdown) == "경고 기준 미달 집중 관리"
    assert fp_core.visible_text("<style>p{}</style><b>값</b>&nbsp;12") == "값 12"


def test_the_same_frame_gives_the_same_block_and_index_is_kept_apart() -> None:
    frame = _frame()
    shifted = frame.set_axis([10, 11, 12])  # 거르기 뒤 남은 이름표
    left, right = fp_core.table_block(frame), fp_core.table_block(shifted)

    assert left["loose"] == right["loose"] and left["index"] is None and right["index"]
    found = fp_core.compare(_manifest({"t": left}), _manifest({"t": right}))
    assert _codes(found) == ["index"] and not fp_core.failed(found)


def test_json_split_roundtrip_is_equal_but_to_json_default_truncates() -> None:
    """설계 4-1 표 — `json.dumps(to_dict("split"))` 는 같고, `to_json` 기본(10자리)은 값을
    자른다."""
    frame = _frame()
    base = _manifest({"t": fp_core.table_block(frame)})

    split = json.loads(json.dumps(frame.to_dict("split")))
    same = pd.DataFrame(split["data"], columns=split["columns"])
    assert not fp_core.compare(base, _manifest({"t": fp_core.table_block(same)}))

    cut = json.loads(frame.to_json(orient="split"))
    truncated = pd.DataFrame(cut["data"], columns=cut["columns"])
    found = fp_core.compare(base, _manifest({"t": fp_core.table_block(truncated)}))
    assert fp_core.failed(found) and "column-values" in _codes(found)


def test_one_changed_cell_names_the_column_and_row() -> None:
    frame = _frame()
    changed = frame.copy()
    changed["소요대수"] = changed["소요대수"].mask(changed.index == 1, changed["소요대수"] * 1.01)
    left = _manifest({"t": fp_core.table_block(frame, keep_values=True)})
    right = _manifest({"t": fp_core.table_block(changed, keep_values=True)})

    found = fp_core.compare(left, right, show_values=True)
    lines = [finding.line() for finding in found]
    assert any("다른 열 1개 ['소요대수']" in line for line in lines), lines
    assert any("처음 다른 행 위치 [1]" in line for line in lines), lines
    assert any("행 1 — 소요대수: 19.23076923 → 19.42307692" in line for line in lines), lines
    hidden = fp_core.compare(left, right)
    assert not any("소요대수" in finding.line() for finding in hidden), (
        "값 없는 판은 열 이름도 해시로"
    )


def test_row_order_only_and_float_tail_only_are_told_apart() -> None:
    frame = _frame()
    reordered = frame.iloc[::-1].reset_index(drop=True)
    found = fp_core.compare(
        _manifest({"t": fp_core.table_block(frame)}),
        _manifest({"t": fp_core.table_block(reordered)}),
    )
    assert _codes(found) == ["row-order"]

    tail = frame.copy()
    tail["확보율"] = tail["확보율"] + 1e-15
    found = fp_core.compare(
        _manifest({"t": fp_core.table_block(frame)}), _manifest({"t": fp_core.table_block(tail)})
    )
    assert _codes(found) == ["float-tail"] and not fp_core.failed(found)


def test_row_order_still_compares_the_visible_text_apart_from_the_order() -> None:
    """행 차례만 다른 표도 보이는 글(머리 줄 · 나머지 줄 모음)은 견준다 — 행 차례 줄 하나로 돌아서면
    칸 서식 다름이 그 뒤에 숨는다. 보이는 줄이 행과 함께 차례만 움직였으면 더 내지 않는다."""
    frame = pd.DataFrame({"a": [1, 2]})
    turned = frame.iloc[::-1].reset_index(drop=True)
    left = fp_core.table_block(frame, display=[["a"], ["1대"], ["2대"]])
    moved = fp_core.table_block(turned, display=[["a"], ["2대"], ["1대"]])
    formatted = fp_core.table_block(turned, display=[["a"], ["2.0대"], ["1대"]])
    one_sided = fp_core.table_block(turned, display_missing="text-null")

    found = fp_core.compare(_manifest({"t": left}), _manifest({"t": moved}))
    assert _codes(found) == ["row-order"]
    found = fp_core.compare(_manifest({"t": left}), _manifest({"t": formatted}))
    assert _codes(found) == ["row-order", "display"], _codes(found)
    assert "행 차례 말고도" in found[1].detail and "왼쪽에만 1 · 오른쪽에만 1" in found[1].detail
    found = fp_core.compare(_manifest({"t": left}), _manifest({"t": one_sided}))
    assert [(f.code, f.severity) for f in found] == [
        ("row-order", "fail"),
        ("display-missing", "fail"),
    ]


def test_header_mismatch_refuses_to_compare() -> None:
    block = {"t": fp_core.text_block(["같음"])}
    found = fp_core.compare(_manifest(block), _manifest(block, today="2026-11-09"))
    assert _codes(found) == ["header"] and fp_core.failed(found)
    found = fp_core.compare(
        _manifest(block, period=[202601, 202812]), _manifest(block, period=[1, 2])
    )
    assert _codes(found) == ["header"]
    assert not fp_core.compare(_manifest(block, period=[202601, 202812]), _manifest(block))
    # 어둡게 회차(머리 theme)는 두 쪽이 같은 테마일 때만 견준다 — 한쪽만 어둡게면 멈춘다.
    found = fp_core.compare(_manifest(block, theme="dark"), _manifest(block))
    assert _codes(found) == ["header"] and "theme" in found[0].line()
    assert not fp_core.compare(_manifest(block, theme="dark"), _manifest(block, theme="dark"))


def test_missing_and_kind_mismatch_are_failures() -> None:
    left = _manifest({"a": fp_core.text_block(["x"]), "b": fp_core.text_block(["y"])})
    right = _manifest({"a": fp_core.items_block(["x"])})
    assert _codes(fp_core.compare(left, right)) == ["kind", "missing"]
    assert _codes(fp_core.compare(left, right, only=["b"])) == ["missing"]


def test_plotly_packed_arrays_compare_equal_to_plain_arrays() -> None:
    """Plotly 6 은 숫자 배열을 `bdata` 로 꾸려 싣는다 — 풀어 견주면 직접 지은 그림과 같다(설계
    4-1)."""
    figure = go.Figure(go.Bar(x=["26.11", "26.12"], y=np.array([1.5, 2.25])))
    packed = fp_core.figure_block(pio.to_json(figure))
    plain = fp_core.figure_block(figure.to_plotly_json())
    assert packed["data"] == plain["data"]

    recolored = go.Figure(go.Bar(x=["26.11", "26.12"], y=[1.5, 2.25], marker_color="#123456"))
    found = fp_core.compare(
        _manifest({"f": packed}), _manifest({"f": fp_core.figure_block(pio.to_json(recolored))})
    )
    assert _codes(found) == ["figure-style"] and not fp_core.failed(found)


def test_point_rows_carry_customdata_and_bar_color_without_the_direction() -> None:
    """그림 덩이의 `trace_rows` 는 trace 마다 점 행([customdata 행, 막대 색, 풍선 꼴 글]) 요약이다 —
    세운 막대와 x · y 를 뒤바꾼 눕힌 막대가 같은 점 행 다중집합을 낸다(꾸린 배열도 풀어서). 풍선이
    다른 칸을 보이면(「Capa」 줄에 Wafer Capa 칸) 점 행이 다르다. 앞 칸(값 · trace · 꼴 해시)은
    그대로이고, customdata · 점마다 색이 없는 trace 는 빈 목록이다."""
    custom = np.array([["2026-11", "P1", 0.95], ["2026-11", "P2", 0.8]], dtype=object)
    colors = ["#00AA00", "#CC0000"]
    hover = "%{customdata[1]}<br>확보율 %{customdata[2]:.1%}<extra></extra>"
    upright = go.Figure(
        go.Bar(
            x=[0, 1], y=[0.95, 0.8], customdata=custom, marker={"color": colors},
            hovertemplate=hover,
        )
    )  # fmt: skip
    lying = go.Figure(
        go.Bar(
            x=[0.8, 0.95],
            y=[1, 0],
            orientation="h",
            customdata=custom[::-1],
            marker={"color": colors[::-1]},
            hovertemplate=hover,
        )
    )
    up, down = fp_core.figure_block(pio.to_json(upright)), fp_core.figure_block(pio.to_json(lying))
    assert up["trace_digests"] != down["trace_digests"]
    assert len(up["trace_rows"][0]) == 2
    assert sorted(up["trace_rows"][0]) == sorted(down["trace_rows"][0])

    recolored = go.Figure(
        go.Bar(
            x=[0, 1], y=[0.95, 0.8], customdata=custom, marker={"color": colors[::-1]},
            hovertemplate=hover,
        )
    )  # fmt: skip
    other = fp_core.figure_block(pio.to_json(recolored))
    assert (other["data"], other["trace_digests"]) == (up["data"], up["trace_digests"])
    assert sorted(other["trace_rows"][0]) != sorted(up["trace_rows"][0])
    rehovered = go.Figure(
        go.Bar(
            x=[0.8, 0.95], y=[1, 0], orientation="h", customdata=custom[::-1],
            marker={"color": colors[::-1]}, hovertemplate=hover.replace("[2]", "[1]"),
        )
    )  # fmt: skip
    wrong = fp_core.figure_block(pio.to_json(rehovered))
    assert sorted(wrong["trace_rows"][0]) != sorted(up["trace_rows"][0])
    assert set(up) == {"kind", "n_traces", "data", "trace_digests", "style", "trace_rows"}

    plain = fp_core.figure_block(pio.to_json(go.Figure(go.Bar(x=[1], y=[2]))))
    assert plain["trace_rows"] == [[]]


def test_annotation_font_and_anchor_are_figure_values() -> None:
    """F4 — 그림 주석의 글꼴(색 · 크기 · 서체)과 붙는 자리 · 밀림 · 화살표는 값이다(주석 글꼴 색은
    자료에 따라 바뀌는 뜻 있는 색). 다르면 그림 값 실패, 같으면 조용하다."""

    def noted(color: str, xanchor: str = "left") -> fp_core.Block:
        figure = go.Figure(go.Bar(x=["26.11"], y=[1.5]))
        figure.add_annotation(
            text="모자람",
            x="26.11",
            y=1.5,
            xanchor=xanchor,
            yshift=6,
            showarrow=False,
            font={"color": color, "size": 12},
        )
        return fp_core.figure_block(pio.to_json(figure))

    base = noted("#A14100")
    assert not fp_core.compare(_manifest({"f": base}), _manifest({"f": noted("#A14100")}))
    for other in (noted("#1D4ED8"), noted("#A14100", xanchor="right")):
        found = fp_core.compare(_manifest({"f": base}), _manifest({"f": other}))
        assert _codes(found) == ["figure"] and fp_core.failed(found)


def test_browser_cell_text_follows_the_column_config() -> None:
    number = {"type_config": {"type": "number", "format": "%.1f대"}}
    # JS toFixed 는 반을 0 에서 먼 쪽으로 — 파이썬 `%` 는 2.25 → "2.2" 라 흉내가 다르면 거짓 실패가
    # 난다.
    assert fp_core.browser_cell_text(2.25, number) == "2.3대"
    assert fp_core.browser_cell_text(None, number) == ""
    assert (
        fp_core.browser_cell_text(2.7, {"type_config": {"type": "number", "format": "%d대"}})
        == "2대"
    )
    choice = {"type_config": {"type": "selectbox", "options": [{"value": "A", "label": "표시 A"}]}}
    assert fp_core.browser_cell_text("A", choice) == "표시 A"
    bar = {"type_config": {"type": "progress", "format": "percent"}}
    assert fp_core.browser_cell_text(0.96096, bar) == "96.10%"
    # `localized` 는 Intl 기본 꼴(세 자리 쉼표 — Admin 「모듈 상태」 회차 시간 칸), 모르는 꼴은
    # 흉내 내지 않는다.
    localized = {"type_config": {"type": "number", "format": "localized"}}
    assert fp_core.browser_cell_text(12345, localized) == "12,345"
    assert (
        fp_core.browser_cell_text(1, {"type_config": {"type": "number", "format": "compact"}})
        is None
    )


def test_browser_cell_text_groups_thousands_and_formats_datetimes() -> None:
    """F3 — 보이는 글 견주기를 켠 표의 칸 꼴: Streamlit sprintf-js 의 세 자리 끊음 깃발(`%,d`)과
    날짜 · 시각 칸 moment 꼴(YYYY-MM-DD HH:mm). 모르는 moment 낱말은 흉내 내지 않는다."""
    grouped = {"type_config": {"type": "number", "format": "%,d"}}
    assert fp_core.browser_cell_text(16050, grouped) == "16,050"
    assert fp_core.browser_cell_text(641, grouped) == "641"
    assert fp_core.printf_cell(-1234.5, "%,.2f") == "-1,234.50"
    stamp = {"type_config": {"type": "datetime", "format": "YYYY-MM-DD HH:mm"}}
    assert fp_core.browser_cell_text(pd.Timestamp("2026-12-01 22:19:41"), stamp) == (
        "2026-12-01 22:19"
    )
    assert fp_core.browser_cell_text(None, stamp) == ""
    unknown = {"type_config": {"type": "datetime", "format": "MMM D, YYYY"}}
    assert fp_core.browser_cell_text(pd.Timestamp("2026-12-01"), unknown) is None


def test_printf_cell_follows_the_sprintf_js_sign_flag_and_escaped_percent() -> None:
    """F2 — 칸 설정 꼴 `%+.1f%%`(확보율 교차검증 차이 칸): Streamlit sprintf-js 는 0 이상(−0
    포함)이면 「+」, 음수면 「-」 를 붙이고 `%%` 는 「%」 다."""
    signed = {"type_config": {"type": "number", "format": "%+.1f%%"}}
    assert fp_core.browser_cell_text(5.5, signed) == "+5.5%"
    assert fp_core.browser_cell_text(-0.0, signed) == "+0.0%"
    assert fp_core.browser_cell_text(-0.04, signed) == "-0.0%"
    assert fp_core.browser_cell_text(-123.4, signed) == "-123.4%"
    assert fp_core.printf_cell(1234.5, "%+,.1f") == "+1,234.5"
    assert fp_core.printf_cell(0, "%+d") == "+0"
    assert fp_core.printf_cell(-0.04, "%.1f") == "-0.0"
    assert fp_core.printf_cell(3, "100%% %d개") == "100% 3개"


def test_browser_display_reads_the_styler_text_where_no_format_wins() -> None:
    """F2 — Styler 표(지금 `percent_table`)는 꼴을 뺀 수 칸 · 글 칸에서 Styler 표시 글을 보이고, 칸
    설정 꼴이 있는 칸은 그 꼴이 이긴다(Streamlit `getCellFromArrow`)."""
    frame = pd.DataFrame({"공정": ["A"], "확보율": [51.429], "차이": [457.1]})
    styled = pd.DataFrame({"공정": ["A"], "확보율": ["5,142.9%"], "차이": ["457.100000"]})
    config: dict[str, Any] = {
        "확보율": {"type_config": {"type": "number", "format": None}},
        "차이": {"type_config": {"type": "number", "format": "%+.1f%%"}},
    }
    assert fp_core.browser_display(frame, config, styled) == [
        ["공정", "확보율", "차이"],
        ["A", "5,142.9%", "+457.1%"],
    ]
    # Styler 가 없으면 꼴 없는 수 칸은 Streamlit 기본 수 꼴이다.
    assert fp_core.browser_display(frame, config) == [
        ["공정", "확보율", "차이"],
        ["A", "51.429", "+457.1%"],
    ]


def test_browser_display_builds_header_and_cells_or_gives_up() -> None:
    frame = pd.DataFrame({"년월": ["26.11"], "가용대수": [9.0]})
    config: dict[str, Any] = {
        "년월": {"type_config": {"type": "text"}},
        "가용대수": {"label": "가용", "type_config": {"type": "number", "format": "%.1f대"}},
    }
    assert fp_core.browser_display(frame, config) == [["년월", "가용"], ["26.11", "9.0대"]]
    config["가용대수"]["type_config"]["format"] = "compact"
    assert fp_core.browser_display(frame, config) is None


def test_a_row_moving_between_tables_is_told_by_its_key_not_by_shifted_positions() -> None:
    """한 행이 표에서 빠지면 열쇠(년월 · 공정)로 맞춰 「열쇠 1 빠짐」 만 말한다 — 밀린 뒤 행들
    때문에 모든 열 · 모든 자리가 다르다고 하지 않고, 바뀌지 않은 행끼리 짝짓지 않는다(F2)."""
    full = pd.DataFrame(
        {
            "년월": ["26.11", "26.12", "27.01", "27.02"],
            "공정": ["DEMO_A", "DEMO_B", "DEMO_A", "DEMO_C"],
            "확보율": [0.9, 0.8, 0.95, 0.7],
        }
    )
    keys = ("년월", "공정")
    left = fp_core.table_block(full, key_columns=keys, keep_values=True)
    right = fp_core.table_block(
        full.drop(index=1).reset_index(drop=True), key_columns=keys, keep_values=True
    )
    found = fp_core.compare(_manifest({"t": left}), _manifest({"t": right}), show_values=True)
    codes = _codes(found)
    assert "column-values" not in codes and "first-rows" not in codes
    keyed = next(f for f in found if f.code == "keyed-rows")
    assert "빠진 열쇠 1 · 새 열쇠 0 · 같은 열쇠에서 바뀐 행 0" in keyed.detail
    assert [f.detail for f in found if f.code == "keyed-keys"] == ["열쇠 빠짐 1 — [26.12 · DEMO_B]"]

    changed = full.copy()
    changed.loc[2, "확보율"] = 0.5
    found = fp_core.compare(
        _manifest({"t": left}),
        _manifest({"t": fp_core.table_block(changed, key_columns=keys, keep_values=True)}),
        show_values=True,
    )
    assert "다른 열 1개 ['확보율']" in next(f.detail for f in found if f.code == "column-values")
    assert [f.detail for f in found if f.code == "keyed-values"] == [
        "[27.01 · DEMO_A] — 확보율: 0.95 → 0.5"
    ]
    # 열쇠가 겹치면 자리 견줌으로 물러선다.
    twice = pd.concat([full, full.iloc[[0]]], ignore_index=True)
    found = fp_core.compare(
        _manifest({"t": fp_core.table_block(twice, key_columns=keys)}),
        _manifest({"t": fp_core.table_block(full, key_columns=keys)}),
    )
    assert "keyed-rows" not in _codes(found) and "rows" in _codes(found)


def test_display_difference_fails_and_names_the_column() -> None:
    """값이 같아도 보이는 글(소수 자리 · 반올림 · 표시명 · 머리)이 다르면 실패다 — 화면에 보이는
    그대로가 견줄 값이다(D1 · F1)."""
    frame = pd.DataFrame({"a": [1], "b": [2]})
    left = fp_core.table_block(frame, display=[["a", "b"], ["1대", "2대"]], keep_values=True)
    right = fp_core.table_block(frame, display=[["a", "b"], ["1대", "2.0대"]], keep_values=True)
    found = fp_core.compare(_manifest({"t": left}), _manifest({"t": right}), show_values=True)
    assert _codes(found) == ["display", "display-values"] and fp_core.failed(found)
    assert "다른 열 1개 ['b']" in found[0].detail and "처음 다른 줄 [1]" in found[0].detail
    header = fp_core.table_block(frame, display=[["a", "B 다른 머리"], ["1대", "2대"]])
    found = fp_core.compare(_manifest({"t": left}), _manifest({"t": header}))
    assert fp_core.failed(found) and "다른 열 1개 [1]" in found[0].detail, "값 없는 판은 열 위치"


def test_a_display_that_one_side_could_not_build_is_not_skipped_silently() -> None:
    """서버가 보일 글을 비운 칸(text null)은 실패, 흉내가 모르는 칸 꼴 · 한쪽만 지은 것은 경고 —
    어느 쪽도 「줄 0」 으로 지나가지 않는다(D1 · F4)."""
    frame = pd.DataFrame({"a": [1]})
    built = fp_core.table_block(frame, display=[["a"], ["1대"]])
    text_null = fp_core.table_block(frame, display_missing="text-null")
    unknown = fp_core.table_block(frame, display_missing="unknown-format")
    bare = fp_core.table_block(frame)

    found = fp_core.compare(_manifest({"t": built}), _manifest({"t": text_null}))
    assert [(f.code, f.severity) for f in found] == [("display-missing", "fail")]
    assert "오른쪽 못 지음" in found[0].detail
    found = fp_core.compare(_manifest({"t": unknown}), _manifest({"t": built}))
    assert [(f.code, f.severity) for f in found] == [("display-missing", "warn")]
    assert not fp_core.failed(found) and fp_core.failed(found, strict=True)
    found = fp_core.compare(_manifest({"t": bare}), _manifest({"t": built}))
    assert [(f.code, f.severity) for f in found] == [("display-missing", "warn")]
    assert not fp_core.compare(_manifest({"t": bare}), _manifest({"t": bare}))
    with pytest.raises(ValueError):
        fp_core.table_block(frame, display_missing="모르는 까닭")


def test_heading_icon_badge_color_and_metric_tone_are_a_shape_warning() -> None:
    """보이는 글에서 걷는 아이콘 · 배지 색, 지표 카드 상태색은 `style` 해시로 따로 — 다르면 꼴
    경고(웨이브 관문 `--strict` 는 실패)다. 서버처럼 꼴을 칸으로 내린 쪽은 같은 모양을 준다(D2)."""
    markup = "#### :material/priority_high: 경고 기준 미달 :red-badge[집중 관리]"
    assert fp_core.markup_style([markup]) == [["priority_high"], ["red-badge"]]
    left = fp_core.text_block([markup])
    same = fp_core.text_block(
        ["경고 기준 미달 집중 관리"], style=[["priority_high"], ["red-badge"]]
    )
    gray = fp_core.text_block(
        ["경고 기준 미달 집중 관리"], style=[["priority_high"], ["gray-badge"]]
    )
    assert left == same
    found = fp_core.compare(_manifest({"h": left}), _manifest({"h": gray}))
    assert [(f.code, f.severity) for f in found] == [("text-style", "warn")]

    pairs = [["미달 공정", "7개"], ["월 최대", "3대"]]
    toned = fp_core.metrics_block(pairs, tones=["attention", None], keep_values=True)
    plain = fp_core.metrics_block(pairs, keep_values=True)
    assert fp_core.metrics_block(pairs, tones=["neutral", "neutral"]) == fp_core.metrics_block(
        pairs
    )
    found = fp_core.compare(_manifest({"m": toned}), _manifest({"m": plain}), show_values=True)
    assert [(f.code, f.severity) for f in found] == [("metrics-style", "warn")]
    assert "['attention', 'neutral'] → ['neutral', 'neutral']" in found[0].detail
    assert fp_core.failed(found, strict=True) and not fp_core.failed(found)


def test_alerts_drop_volatile_and_page_fields_and_accept_server_text() -> None:
    shown = {
        "id": "a1",
        "code": "ST-01",
        "kind": "state",
        "level": "check",
        "short": "소요대수에 안 든 계획 수요 3건",
        "full": "긴 글",
        "page": "Static Capa",
        "href": "static_capa",
        "active": True,
        "fp": "f",
        "scope": "s",
    }
    server = {k: v for k, v in shown.items() if k not in ("id", "page", "href", "short")}
    server["text"] = shown["short"]
    left, right = fp_core.alerts_block([shown]), fp_core.alerts_block([server])
    assert left["digest"] == right["digest"] and left["codes"] == [("ST-01", 1)]
    assert not fp_core.compare(_manifest({"a": left}), _manifest({"a": right}))


def test_only_the_manual_downtime_alerts_may_name_their_scope_differently() -> None:
    """입력 비가동 알림 둘(`RS-05` · `EQ-23`)은 새 앱만 이름표에 설비 시나리오를 적는다 — 글은
    견준다. 다른 알림의 이름표 차이는 실패다."""

    def differs(code: str, field: str) -> bool:
        note = {"code": code, "kind": "state", "active": True, "short": "글", "scope_label": "설비"}
        blocks = [fp_core.alerts_block([one]) for one in (note, {**note, field: "다름"})]
        return bool(blocks[0]["digest"] != blocks[1]["digest"])

    for code in ("RS-05", "EQ-23"):
        assert not differs(code, "scope_label") and differs(code, "short")
    assert differs("RS-04", "scope_label")


def test_values_are_not_written_unless_asked() -> None:
    blocks = [
        fp_core.table_block(_frame()),
        fp_core.text_block(["DEMO 글"]),
        fp_core.items_block([["DEMO", "값"]]),
        fp_core.metrics_block([["이름", "1건"]]),
        fp_core.value_block({"DEMO": 1}),
    ]
    text = json.dumps(blocks, ensure_ascii=False)
    assert "DEMO" not in text and "공정" not in text and "values" not in text


def test_files_are_told_apart_by_their_bytes() -> None:
    csv_bytes = "﻿년월,값\n26.11,1\n".encode()
    block = fp_core.file_block("표.csv", csv_bytes)
    assert block["kind"] == "csv" and block["bom"] is True and block["n_rows"] == 1
    assert fp_core.file_block("x.bin", b"\x00\x01")["kind"] == "file"
    assert fp_core.file_block("x", lambda: b"")["deferred"] is True


def test_a_download_with_the_same_bytes_but_another_name_fails() -> None:
    """F2 — 내려받기 파일 이름(`name_digest`)도 견준다. 바이트가 같아도 이름이 다르면(날짜 ·
    리비전 · 주차 꼬리) 실패다 — CSV · 엑셀 · zip · 그 밖 파일 모두."""
    import io
    import zipfile

    csv_bytes = "﻿년월,값\n26.11,1\n".encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("a.txt", "DEMO")
    pairs = [
        ("Capa_Conversion_PKG_202611.csv", "Capa_Conversion_PKG_302611.csv", csv_bytes),
        ("묶음_r3.zip", "묶음_r4.zip", buffer.getvalue()),
        ("x_26-W45.bin", "x_36-W45.bin", b"\x00\x01"),
    ]
    for left, right, data in pairs:
        same = fp_core.compare(
            _manifest({"f": fp_core.file_block(left, data)}),
            _manifest({"f": fp_core.file_block(left, data)}),
        )
        assert not same, left
        found = fp_core.compare(
            _manifest({"f": fp_core.file_block(left, data)}),
            _manifest({"f": fp_core.file_block(right, data)}),
        )
        assert [item.code for item in found if item.severity == "fail"] == ["file-name"], left


def test_load_manifest_refuses_other_shapes() -> None:
    with pytest.raises(ValueError):
        fp_core.load_manifest(json.dumps({"schema": "다른 것"}))
    assert fp_core.load_manifest(json.dumps(_manifest({})))["header"] == HEADER


def test_exact_binary_halves_round_away_from_zero_on_both_sides() -> None:
    """F8 — 합성 표본에는 정확히 반에 걸린 보이는 값이 없어, 새 서버 표 글
    반올림(`cell_text.js_fixed`
    — JS toFixed)과 지문 쪽 흉내(`fp_core.printf_cell` — sprintf-js)가 짝수 반올림으로 갈려도 지문이
    짚지 못했다. 이진으로 정확히 반인 값(32.25 · 0.125 · 2.5)을 두 쪽이 같은 글(0 에서 먼 쪽)로
    내는지
    여기서 붙든다 — 파이썬 `%` 서식은 짝수 쪽(「0.12」)이라 그대로 쓰면 다르다."""
    from capa_simulation.api import cell_text

    pairs = [(32.25, 1, "대", "32.3대"), (0.125, 2, "", "0.13"), (2.5, 0, "점", "3점")]
    for value, digits, unit, shown in pairs:
        assert fp_core.printf_cell(value, f"%.{digits}f{unit}") == shown
        assert cell_text.fixed_unit(value, digits, unit) == shown
    assert "%.2f" % 0.125 == "0.12"  # noqa: UP031 — printf 꼴 반올림 자체를 본다


def test_a_frame_index_difference_fails_only_where_both_sides_carry_it() -> None:
    """표 색인 칸(`frame_index` — 등록표 `normalize.frame_index` 덩이만 두 쪽이 싣는다)은 표 값
    해시 밖이라 따로 견준다 — 다르면 실패(한쪽만 기본 색인이면 그렇다고), 한쪽에 칸이 없으면
    견주지 않는다(12차 b49)."""
    frame = _frame()
    cells = [{"value": 3, "text": "3"}, {"value": 2, "text": "2"}, {"value": 0, "text": "0"}]
    left_block = {**fp_core.table_block(frame), "frame_index": fp_core.frame_index_digest(cells)}
    same = {**fp_core.table_block(frame), "frame_index": fp_core.frame_index_digest(cells)}
    assert fp_core.frame_index_digest(None) is None and fp_core.frame_index_digest([]) is None
    assert not fp_core.compare(_manifest({"t": left_block}), _manifest({"t": same}))
    for other, wording in (
        (fp_core.frame_index_digest(None), "한쪽만 기본 색인"),
        (fp_core.frame_index_digest(list(reversed(cells))), "값 다름"),
    ):
        found = fp_core.compare(
            _manifest({"t": left_block}), _manifest({"t": {**same, "frame_index": other}})
        )
        assert [(f.code, f.severity) for f in found] == [("frame-index", "fail")]
        assert wording in found[0].detail
    plain = fp_core.table_block(frame)
    assert not fp_core.compare(_manifest({"t": left_block}), _manifest({"t": plain}))
