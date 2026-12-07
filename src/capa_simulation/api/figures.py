# Purpose: 서버 Plotly 그림을 브라우저 꼴(테마 견본 · 설정 · 누름)로 싣고 확보율 히트맵 창구를 낸다.

"""그림 바닥 — 서버가 짓고 브라우저는 그린다(결정 4 · 설계 `frontend.md` 8장).

- **짓기**: 지금 앱의 그림 함수(`components/*`)를 그대로 부른다. 화면 파일은 부르지 않는다(import
  하면 화면을 그림). 테마는 요청 값(`theme=light|dark`)으로 `design.theme.pinned_mode` 안에서 짓는다
  — 색이 그림에 구워지므로 같은 그림도 테마마다 JSON 이 다르다.
- **직렬화**: Streamlit 과 같은 `plotly.io.to_json(figure, validate=False)` 를 풀어 싣는다(Plotly 6
  의 `bdata` 꾸린 배열 그대로 — 지문 대조 `scripts/fp_core.figure_block` 가 푼다). 응답의 `data` ·
  `layout`(견본 밖)은 지금 앱이 브라우저로 보내는 `proto.spec` 과 같다.
- **견본(`layout.template`)만 서버가 고친다.** 지금 그림의 견본은 Streamlit 을 import 할 때 깔리는
  `"streamlit"` 견본이고, 그 안의 색은 자리표시(번호 1–40 을 여섯 자리로 적은 `#0000NN`)다. 지금
  앱에서는 Streamlit 프런트가 그리기 직전에 그 자리를 테마 색으로 바꾸고 견본 layout 에 축 · 여백 ·
  글꼴 기본값을 얹는다 (y 축 `automargin` 이 여기서 온다 — 없으면 공정 이름 눈금이 잘린다). 새
  화면에는 Streamlit 프런트가 없으므로 그 손질을 여기서 테마마다 굽는다(`streamlit_template`). 값은
  Streamlit 1.63 프런트가 `.streamlit/config.toml` 두 테마로 푼 것을 지금 앱 화면에서 받아 적은
  것이다(`STREAMLIT_THEMES` — 값은 색 토큰 모듈의 `STREAMLIT_CHART_THEMES`). 범주 색이 넷뿐이라
  다섯째부터 `"undefined"` 가 들어가는 것까지 지금 앱과 같게 둔다(결정 9 — 모습 개선은 옮긴 뒤
  따로). Streamlit 의 마지막 손질 하나(제목 굵게)는 견본 밖이라 브라우저 감싸개
  (`frontend/src/charts/prepare.ts`)가 한다.
- **trace 종류**: 그림 바닥이 받는 종류(`REGISTERED_TRACES` — `frontend/src/charts/traces.ts` 와
  같은 목록, 시험이 묶는다) 밖이면 짓지 않고 거절한다. 엔진(plotly.js-dist-min)은 모든 trace 를
  그리지만, 쓰는 것만 고른 묶음으로 바꾸면 plotly.js 가 등록 안 한 trace 를 오류 없이 산점도로
  그리므로 미리 막아 둔다.
- **누름**: 이동에 필요한 값은 그림의 `customdata` 끝에 있다(HOME 칸 — `process_detail_state.
  HOME_CELL_LINK_FIELDS`). 응답 `chart.click` 에 그 꼴(갈래 · 칸 이름 차례)을 실어 브라우저가 끝에서
  센다.
- **창구**(`ROUTES` — `/api/v1` 아래에 꽂는다): 이 판은 산출 결과 확보율 히트맵 하나다. 화면 값
  묶음(산출 결과 창구)이 생기면 그 묶음이 `securement_heatmap` 을 불러 같은 덩이로 싣는다.

계산 · 그림 함수 import 는 함수 안에 둔다 — 그 모듈들이 아직 Streamlit 을 끌어온다(`calc_entry`
머리말).


"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Literal

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import calc_entry

if TYPE_CHECKING:
    import pandas as pd
    import plotly.graph_objects as go

    from capa_simulation.api.react_tokens import ChartRole

Mode = Literal["light", "dark"]
MODES: Final[tuple[Mode, ...]] = ("light", "dark")
FIGURE_SCHEMA: Final = "capa-figure/1"
# 그림 바닥이 받는 trace 종류(`frontend/src/charts/traces.ts` 의 `REGISTERED_TRACES`). 지금 앱 셈
# (49e8ae8f): Scatter · Bar · Heatmap · Table · Pie · Waterfall(+ px.timeline 은 Bar).
REGISTERED_TRACES: Final = frozenset({"scatter", "bar", "heatmap", "pie", "waterfall", "table"})

# 산출 결과 확보율 히트맵 — 지문 등록표 덩이 id 와 창구 경로.
HEATMAP_BLOCK: Final = "calculation_result@확보율/heatmap"
HEATMAP_EMPTY_BLOCK: Final = "calculation_result@확보율/heatmap.empty"
HEATMAP_PATH: Final = "/figures/calculation-result/securement-heatmap"
HEATMAP_EMPTY_TEXT: Final = "히트맵으로 그릴 확보율이 없습니다."
NO_DEMAND_MESSAGE: Final = "선택 범위에 소요대수 산출 기준이 없습니다."


class FigureError(ValueError):
    """그림을 브라우저 꼴로 실을 수 없다(등록 밖 trace · 견본 밖 자리표시 색)."""


# --------------------------------------------------------------------------- Streamlit 차트 테마
@dataclass(frozen=True)
class StreamlitTheme:
    """Streamlit 프런트가 테마 하나로 푼 차트 값 — 자리표시 색 바꿈과 견본 layout 기본값의 재료."""

    categorical: tuple[str, ...]
    sequential: tuple[str, ...]
    diverging: tuple[str, ...]
    increasing: str
    decreasing: str
    total: str
    # 축 눈금 선 · 격자(자리표시 35) · 흐린 글자(자리표시 36, gray70) · 범례 글자(자리표시 37,
    # gray90).
    grid: str
    faded: str
    legend: str
    background: str
    faded_05: str
    background_mix: str
    border: str
    heading: str
    body: str


# Streamlit 1.63 기본 글꼴(본문)과 config.toml `headingFont` 를 프런트가 이어 붙인 글 그대로.
STREAMLIT_BODY_FONT: Final = '"Source Sans", sans-serif, "Source Sans", sans-serif'
STREAMLIT_HEADING_FONT: Final = (
    "Noto Sans KR, Malgun Gothic, 'Apple SD Gothic Neo', sans-serif, \"Source Sans\", sans-serif"
)
# rem → px(기본 글자 14px): twoSm 0.75 · sm 0.875 · md 1, 간격 twoXS 0.25 · sm 0.5 · xl 1.25 ·
# twoXL 1.5.
_TWO_SM: Final = 10.5
_SM: Final = 12.25
_MD: Final = 14


class _StreamlitThemes(Mapping[Mode, StreamlitTheme]):
    """테마 둘 — 값은 색 토큰 모듈(`design/tokens.STREAMLIT_CHART_THEMES` — 색은 그 모듈에만)에 두고
    처음 쓸 때 읽는다. 그 모듈은 Streamlit 을 끌어오므로 기동 · 껍데기 경로가 들이지 않게 늦춘다."""

    def __init__(self) -> None:
        self._built: dict[Mode, StreamlitTheme] | None = None

    def _themes(self) -> dict[Mode, StreamlitTheme]:
        if self._built is None:
            from capa_simulation.api.react_tokens import chart_roles
            from capa_simulation.design import tokens

            built: dict[Mode, StreamlitTheme] = {}
            for mode in MODES:
                # 범주 · 연속 · 발산 칸은 그림 색 역할 벌(`react_tokens.chart_roles`)에서 — 같은 값.
                roles = chart_roles(mode)
                values = dict(tokens.STREAMLIT_CHART_THEMES[mode])
                values.update({role: roles[role] for role, _offset in _ROLE_SLOTS})
                built[mode] = StreamlitTheme(**values)
            self._built = built
        return self._built

    def __getitem__(self, mode: Mode) -> StreamlitTheme:
        return self._themes()[mode]

    def __iter__(self) -> Iterator[Mode]:
        return iter(MODES)

    def __len__(self) -> int:
        return len(MODES)


STREAMLIT_THEMES: Final[Mapping[Mode, StreamlitTheme]] = _StreamlitThemes()


# 자리표시 색 번호 첫 칸 — 그림 색 역할 이름과 Streamlit 프런트의 자리표시 차례(범주 · 연속 · 발산
# 열 칸씩).
_ROLE_SLOTS: Final[tuple[tuple[ChartRole, int], ...]] = (
    ("categorical", 1),
    ("sequential", 11),
    ("diverging", 21),
)


def _placeholder(number: int) -> str:
    """자리표시 색 글 — `#` 뒤에 번호를 여섯 자리 0 채움으로(번호 1–40)."""
    return f"#{number:06d}"


def placeholder_colors(palette: StreamlitTheme) -> dict[str, str]:
    """자리표시 색 → 테마 색. 범주 · 연속 · 발산 열 칸씩, 그다음 증감 · 회색 · 바탕.

    범주 색이 열보다 적으면 Streamlit 프런트처럼 남는 자리에 `"undefined"` 를 쓴다(plotly.js 는 그
    `colorway` 를 버리고 기본 색 순서로 그린다 — 지금 앱 모습 그대로).


    """
    colors: dict[str, str] = {}
    for role, offset in _ROLE_SLOTS:
        values: tuple[str, ...] = getattr(palette, role)
        for index in range(10):
            colors[_placeholder(offset + index)] = (
                values[index] if index < len(values) else "undefined"
            )
    tail = (
        palette.increasing,
        palette.decreasing,
        palette.total,
        palette.grid,
        palette.faded,
        palette.legend,
        palette.background,
        palette.faded_05,
        palette.background_mix,
    )
    colors.update({_placeholder(32 + index): value for index, value in enumerate(tail)})
    return colors


# 견본 밖에 남으면 안 되는 자리표시 색 — `placeholder_colors` 의 열쇠 그대로(번호 31 은
# 자리표시가 아니다). Streamlit 프런트는 그림 JSON 글 전체에서 이 글을 `replaceAll` 로 바꾸므로
# 앞뒤 글자와 상관없이 글 조각으로 찾는다. 진짜 검정(번호 0) 같은 보통 색은 걸리지 않는다.
PLACEHOLDER: Final = re.compile(
    "|".join(re.escape(_placeholder(number)) for number in (*range(1, 31), *range(32, 41)))
)


# 「streamlit」 견본의 범주 색 자리 — 받은 그림 견본의 colorway 가 이것이 아니면 Streamlit 이 깐
# 견본이 아니다.
STREAMLIT_TEMPLATE_COLORWAY: Final = tuple(_placeholder(index) for index in range(1, 11))


def template_layout(palette: StreamlitTheme) -> dict[str, Any]:
    """Streamlit 프런트가 견본 layout 에 얹는 기본값(`applyStreamlitThemeTemplateLayout` 꼴)."""
    axis_title = {"font": {"color": palette.faded, "size": _SM}}
    tick_font = {"color": palette.faded, "size": _TWO_SM}
    body_tick = {"family": STREAMLIT_BODY_FONT, "size": _TWO_SM}
    return {
        "font": {
            "color": palette.faded,
            "family": STREAMLIT_BODY_FONT,
            "size": _TWO_SM,
            "weight": 400,
        },
        "title": {
            "color": palette.heading,
            "subtitleColor": palette.body,
            "font": {"family": STREAMLIT_HEADING_FONT, "size": _MD, "color": palette.heading},
            "pad": {"l": 3.5},
            "xanchor": "left",
            "x": 0,
        },
        "legend": {
            "title": {"font": {"size": _TWO_SM, "color": palette.faded}, "side": "top"},
            "valign": "top",
            "bordercolor": "transparent",
            "borderwidth": 0,
            "font": {"size": _TWO_SM, "color": palette.legend},
        },
        "paper_bgcolor": palette.background,
        "plot_bgcolor": palette.background,
        "yaxis": {
            "ticklabelposition": "outside",
            "zerolinecolor": palette.grid,
            "title": {**copy.deepcopy(axis_title), "standoff": 21},
            "tickcolor": palette.grid,
            "tickfont": dict(tick_font),
            "gridcolor": palette.grid,
            "minor": {"gridcolor": palette.grid},
            "automargin": True,
        },
        "xaxis": {
            "zerolinecolor": palette.grid,
            "gridcolor": palette.grid,
            "showgrid": False,
            "tickfont": dict(tick_font),
            "tickcolor": palette.grid,
            "title": {**copy.deepcopy(axis_title), "standoff": 17.5},
            "minor": {"gridcolor": palette.grid},
            "zeroline": False,
            "automargin": True,
            "rangeselector": {
                "bgcolor": palette.background,
                "bordercolor": palette.grid,
                "borderwidth": 1,
                "x": 0,
            },
        },
        "margin": {"pad": 7, "r": 0, "l": 0},
        "hoverlabel": {
            "bgcolor": palette.background,
            "bordercolor": palette.border,
            "font": {"color": palette.faded, "family": STREAMLIT_BODY_FONT, "size": _TWO_SM},
        },
        "coloraxis": {
            "colorbar": {
                "thickness": 16,
                "xpad": 21,
                "ticklabelposition": "outside",
                "outlinecolor": "transparent",
                "outlinewidth": 8,
                "len": 0.75,
                "y": 0.5745,
                "title": copy.deepcopy(axis_title),
                "tickfont": dict(tick_font),
            }
        },
        "ternary": {
            "gridcolor": palette.faded,
            "bgcolor": palette.background,
            "title": {"font": {"family": STREAMLIT_BODY_FONT, "size": _SM}},
            "color": palette.faded,
            "aaxis": {
                "gridcolor": palette.faded,
                "linecolor": palette.faded,
                "tickfont": dict(body_tick),
            },
            "baxis": {
                "linecolor": palette.faded,
                "gridcolor": palette.faded,
                "tickfont": dict(body_tick),
            },
            "caxis": {
                "linecolor": palette.faded,
                "gridcolor": palette.faded,
                "tickfont": dict(body_tick),
            },
        },
    }


def _merge(target: dict[str, Any], extra: Mapping[str, Any]) -> None:
    for key, value in extra.items():
        if isinstance(value, Mapping) and isinstance(target.get(key), dict):
            _merge(target[key], value)
        else:
            target[key] = copy.deepcopy(value)


def _replace_placeholders(value: Any, colors: Mapping[str, str]) -> Any:
    text = json.dumps(value, ensure_ascii=False)
    for placeholder, color in colors.items():
        text = text.replace(placeholder, color)
    return json.loads(text)


def streamlit_template(
    template: Mapping[str, Any] | None, mode: Mode, *, font_color_set: bool
) -> dict[str, Any]:
    """그림 견본 하나를 Streamlit 프런트가 그리기 전에 하던 대로 테마 `mode` 에 맞춰 손질한다.

    차례도 그 프런트와 같다 — 자리표시 색 바꿈 → 견본 layout 기본값 얹기 → 그림 layout 이 글자색을
    정했으면 견본 trace 기본 중 icicle(흰) · sankey(흐린 글자) 글자색 지우기.


    """
    palette = STREAMLIT_THEMES[mode]
    themed: dict[str, Any] = _replace_placeholders(
        dict(template or {}), placeholder_colors(palette)
    )
    layout = themed.setdefault("layout", {})
    _merge(layout, template_layout(palette))
    if font_color_set:
        wipe = {"icicle": "white", "sankey": palette.faded}
        for kind, defaults in (themed.get("data") or {}).items():
            color = wipe.get(kind)
            if color is None or not isinstance(defaults, list):
                continue
            for item in defaults:
                font = item.get("textfont") if isinstance(item, dict) else None
                if isinstance(font, dict) and font.get("color") == color:
                    del font["color"]
                    if not font:
                        del item["textfont"]
    return themed


# --------------------------------------------------------------------------- 그림 → 응답 꼴
@dataclass(frozen=True)
class ClickSpec:
    """누름이 싣는 이동 정보의 꼴 — `customdata` 끝에서 센 칸 이름 차례."""

    kind: str
    fields: tuple[str, ...]

    def as_json(self) -> dict[str, Any]:
        return {"kind": self.kind, "fields": list(self.fields), "from": "customdata-tail"}


def home_cell_click() -> ClickSpec:
    """HOME 칸 누름(공정 Capa 상세로 이동) — `process_detail_state.HOME_CELL_LINK_FIELDS`."""
    from capa_simulation.process_detail_state import HOME_CELL_LINK_FIELDS

    return ClickSpec("home_cell", tuple(HOME_CELL_LINK_FIELDS))


def spec_of(figure: go.Figure) -> dict[str, Any]:
    """지금 앱이 브라우저로 보내는 것과 같은 직렬화(`st.plotly_chart` → `pio.to_json`)."""
    import plotly.io as pio

    loaded: dict[str, Any] = json.loads(pio.to_json(figure, validate=False))
    return loaded


def trace_types(spec: Mapping[str, Any]) -> list[str]:
    return sorted({str(trace.get("type") or "scatter") for trace in spec.get("data") or []})


def figure_payload(
    figure: go.Figure | Mapping[str, Any],
    *,
    mode: Mode,
    config: Mapping[str, Any],
    click: ClickSpec | None = None,
) -> dict[str, Any]:
    """브라우저 그림 감싸개(`PlotlyFigure`)가 그대로 받는 꼴 — `Plotly.react` 가 읽는 `data` ·
    `layout` · `config` 에 `chart`(꼴 판 · 테마 · trace 종류 · 누름 꼴)를 더한다.

    `figure` 는 Figure 이거나 이미 `spec_of` 로 푼 사전이다. 견본이 「streamlit」 견본이 아니거나
    견본 밖에 자리표시 색이 남으면(Streamlit 프런트는 그것도 바꿨다) 지금 앱과 다르게 그려지므로
    멈춘다.


    """
    spec = dict(figure) if isinstance(figure, Mapping) else spec_of(figure)
    kinds = trace_types(spec)
    unknown = sorted(set(kinds) - REGISTERED_TRACES)
    if unknown:
        raise FigureError(f"브라우저 그림 묶음에 없는 trace 종류: {', '.join(unknown)}")
    layout = dict(spec.get("layout") or {})
    template = layout.pop("template", None)
    colorway = ((template or {}).get("layout") or {}).get("colorway")
    if tuple(colorway or ()) != STREAMLIT_TEMPLATE_COLORWAY:
        # 그림 견본은 Streamlit 을 import 할 때 기본값이 되는 「streamlit」 견본이어야 서버 손질이
        # 지금 앱과 같다. 계산 · 그림 모듈이 Streamlit 없이 돌게 되면 plotly 기본 견본이 조용히
        # 깔리므로 여기서 멈춘다.
        raise FigureError("그림 견본이 Streamlit 「streamlit」 견본(자리표시 색)이 아니다")
    outside = json.dumps([spec.get("data") or [], layout], ensure_ascii=False)
    stray = sorted(set(PLACEHOLDER.findall(outside)))
    if stray:
        raise FigureError(f"견본 밖에 Streamlit 자리표시 색이 있다: {', '.join(stray)}")
    font = layout.get("font")
    font_color_set = isinstance(font, Mapping) and font.get("color") is not None
    layout["template"] = streamlit_template(template, mode, font_color_set=font_color_set)
    return {
        "data": spec.get("data") or [],
        "layout": layout,
        "config": dict(config),
        "chart": {
            "schema": FIGURE_SCHEMA,
            "theme": mode,
            "traces": kinds,
            "click": None if click is None else click.as_json(),
        },
    }


def build_in_mode(mode: Mode, build: Any) -> Any:
    """`build()` 을 테마 `mode` 로 못박고 부른다(토큰은 부를 때 읽는다 — 스레드 칸이라 다른 요청에
    새지 않는다)."""
    from capa_simulation.design import theme

    with theme.pinned_mode(mode):
        return build()


def figure_slot(height: int, *, code: str, empty: str | None = None) -> dict[str, Any]:
    """그림 자리 — 그림 덩이와 따로 먼저 싣는 높이(px) · 빈 글 · 못 그림 마크 두 칸 글(12-07
    개편 views-25). 브라우저 그림 그릇(`PlotlyFigure` · `VegaFigure` 의 `slot`)이 처음 열기(그림이
    오기 전) · 빈 · 못 그림 · 채움 넷을 이 높이 하나로 세운다 — 그림이 없는 답에도 싣는다. 높이는
    그 그림 함수가 쓰는 높이와 같은 값을 넘긴다(그림 값 높이 = 자리 높이). 빈 글은 지금 앱 글
    그대로, 마크 글은 서버 `MARK_LABEL` · `MARK_NEXT`(까닭 글 없음 — 까닭은 알림창 · Alarm),
    `code` 는 그 화면 마크의 알림 코드(마크 `data-code`)."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT

    return {
        "height": int(height),
        "empty": empty,
        "code": code,
        "mark": MARK_LABEL,
        "next": MARK_NEXT,
    }


# ------------------------------------------------------------------- 산출 결과 확보율 히트맵
@dataclass(frozen=True)
class HeatmapResult:
    """히트맵 한 번의 결과 — 그릴 확보율이 없으면 `payload` 가 None 이다(빈 글 덩이를 싣는다)."""

    start: int
    end: int
    payload: dict[str, Any] | None
    processes: tuple[str, ...]
    error: str | None = None
    stage: str | None = None


def securement_table(
    source: calc_entry.CalcSource, start: int, end: int, processes: Sequence[str]
) -> pd.DataFrame:
    """산출 결과 확보율 탭이 히트맵에 넘기는 표 — 지금 화면(`app_pages/calculation_result.py`)의
    차례 그대로: 결과 키 → 확보율 → 월 표 → 표시순서(산출 결과 · 확보율) → 공용 공정 거름."""
    from capa_simulation.persistence.cache import load_global_route_load_exceptions
    from capa_simulation.scenario_state import scenario_month_table
    from capa_simulation.services.display_order import apply_display_order
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT
    from capa_simulation.services.securement_rate import securement_rate_to_month_table
    from capa_simulation.services.simulation_cache import (
        get_prepared_display_order,
        get_scenario_securement_rate,
        scenario_cache_key,
    )

    active = source.active
    tables = active["tables"]
    route = load_global_route_load_exceptions(source.database)
    key = scenario_cache_key(
        source.reference_version, active, start, end, route_exceptions=route.declaration
    )
    rate = get_scenario_securement_rate(
        key,
        _scenario_tables=tables,
        _reference_tables=dict(source.reference_tables),
        _available_equipment=scenario_month_table(active, "RQ_EQP_AVBL", start, end),  # type: ignore[arg-type]
    )
    table = apply_display_order(
        securement_rate_to_month_table(rate),
        get_prepared_display_order(source.reference_tables["RQ_DISPLAY_ORDER"]),
        PAGE_CALCULATION,
        TAB_SECUREMENT,
    )
    return _filtered(table, processes)


def _filtered(table: pd.DataFrame, processes: Sequence[str]) -> pd.DataFrame:
    """`column_filter._filtered_rows` 와 같다 — 빈 선택은 전체, 다 남으면 원본 사본."""
    chosen = [name for name in processes if name]
    filtered = table if not chosen else table.loc[table["공정"].isin(chosen)]
    return table.copy() if len(filtered) == len(table) else filtered.copy()


def securement_heatmap(
    source: calc_entry.CalcSource,
    selected: tuple[int, int],
    *,
    mode: Mode,
    processes: Sequence[str] = (),
) -> HeatmapResult:
    """산출 결과 확보율 히트맵(`components.securement_heatmap.build_securement_heatmap`)."""
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.components.plotly_layout import hover_chart_config
    from capa_simulation.components.securement_heatmap import build_securement_heatmap
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import load_global_securement_threshold
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.securement_rate import SECUREMENT_DIMENSIONS

    labels = process_labels(source.database)
    first, last = available_month_range(source.active["tables"]["RQ_REQB"], "RQ_REQB")
    start, end = max(selected[0], first), min(selected[1], last)
    if start > end:
        message = f"{NO_DEMAND_MESSAGE} (데이터 범위 {month_label(first)}–{month_label(last)})"
        return HeatmapResult(0, 0, None, (), message, "unavailable")
    try:
        thresholds = load_global_securement_threshold(source.database).thresholds
        table = securement_table(source, start, end, processes)
    except BOOTSTRAP_ERRORS as exc:
        return HeatmapResult(0, 0, None, (), bootstrap_error_message(exc, labels=labels), "stopped")
    figure = build_in_mode(
        mode,
        lambda: build_securement_heatmap(
            table,
            dimension_columns=SECUREMENT_DIMENSIONS,
            thresholds=thresholds,
            labels=labels,
        ),
    )
    shown = tuple(str(name) for name in table["공정"].drop_duplicates().tolist())
    if figure is None:
        return HeatmapResult(start, end, None, shown)
    payload = figure_payload(figure, mode=mode, config=hover_chart_config())
    return HeatmapResult(start, end, payload, shown)


# --------------------------------------------------------------------------- 창구
def parse_mode(raw: str | None) -> Mode | None:
    """질의 `theme` — 비우면 밝게, 그 밖의 값이면 None(창구가 422)."""
    value = (raw or "light").strip().lower()
    if value == "dark":
        return "dark"
    if value == "light":
        return "light"
    return None


def securement_heatmap_route(request: Request) -> JSONResponse:
    """`GET /api/v1/figures/calculation-result/securement-heatmap` — 산출 결과 확보율 히트맵.

    질의: `source` · `from` · `to` · `today`(화면 값 묶음과 같다) · `theme`(light | dark) ·
    `process`(공용 공정 — 여러 번, 비우면 전체). 그릴 것이 없으면 그림 덩이 대신 빈 글 덩이를
    싣는다.


    """
    from capa_simulation.api.app import _meta, _versions, envelope, refusal

    query = request.query_params
    mode = parse_mode(query.get("theme"))
    if mode is None:
        return refusal(422, "bad_theme", "테마 값이 아닙니다(light · dark).")
    try:
        ref = calc_entry.parse_source(query.get("source"))
        source = calc_entry.open_source(_database(), ref)
        selected = calc_entry.selected_period(source, query.get("from"), query.get("to"))
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    try:
        done = securement_heatmap(source, selected, mode=mode, processes=query.getlist("process"))
    except FigureError as error:
        return refusal(500, "figure_refused", f"그림을 브라우저 꼴로 싣지 못했습니다 — {error}")
    if done.error is not None:
        return refusal(409, done.stage or "stopped", done.error)
    blocks: dict[str, Any] = (
        {HEATMAP_BLOCK: done.payload}
        if done.payload is not None
        else {HEATMAP_EMPTY_BLOCK: {"items": [HEATMAP_EMPTY_TEXT]}}
    )
    # 머리 · 판 표지는 화면 값 묶음(Static Capa 창구)과 같은 함수로 짓고, 그림 몫만 더한다.
    meta = {
        **_meta(request, selected, source),
        "applied": [done.start, done.end],
        "theme": mode,
        "processes": list(done.processes),
    }
    return envelope({"blocks": blocks, "meta": meta}, versions=_versions(source))


def _database() -> str:
    from capa_simulation.api.app import database

    return database()


ROUTES: Final[tuple[Route, ...]] = (Route(HEATMAP_PATH, securement_heatmap_route, methods=["GET"]),)
