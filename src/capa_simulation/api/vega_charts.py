# Purpose: Altair 그림을 지금 st.altair_chart 와 같은 Vega-Lite 명세 · 자료와 그 테마의 Streamlit 그림 설정으로 내린다.

"""Altair 그림 창구 꼴(결정 4 — 그림은 서버가 짓는다).

지금 앱은 Altair 그림을 `st.altair_chart(chart, width="stretch")` 로 그린다. Streamlit 1.63 이 하는
일은 둘로 갈린다.

- **파이썬 쪽**(`streamlit.elements.vega_charts`): 기본 Altair 견본을 끈 채(`"none"`) `chart.to_dict()`
  를 부르고, 자료 틀은 이름(`{"name": …}`)만 명세에 남겨 따로 싣는다. 명세에 `autosize` 가 없으면
  넣고(한 그림 · 폭 맞춤이면 `fit` · `padding`), 범례 제목이 `null` 이면 빈칸 하나로 바꾼다(Vega-Lite
  범례 자리 문제). 이름 없는 매개 · 겹친 그림 이름은 차례 번호로 고정한다.
- **브라우저 쪽**(`ArrowVegaLiteChart`): 테마 설정(`applyStreamlitTheme`)을 명세 설정 밑에 깔고, 폭을
  그림 칸 폭으로, 아래 여백 20 을 넣은 뒤 vega-embed 로 그리고 자료를 넣는다.

여기서는 파이썬 쪽을 같은 규칙으로 하고(`vega_lite_spec`), 브라우저 쪽 테마 설정은 지금 앱이 그
테마에서 실제로 vega-embed 에 넘긴 값을 그대로 싣는다(`STREAMLIT_VEGA_CONFIG`). 화면
(`frontend/src/charts/VegaFigure.tsx`)은 Streamlit 브라우저 쪽 손질(폭 · 아래 여백 · 설정 깔기)만 하고
같은 vega-embed 판 · 같은 부름 꼴(`EMBED_OPTIONS`)로 그린다.

자료 이름은 지금 앱(Arrow 바이트 해시)과 다르다 — 그리는 데는 뜻이 없고, 지문은 이름을 차례 번호로
바꿔 견준다(`scripts/fp_core.vega_value`). 날짜 칸은 ISO 날짜 글이다(지금 앱 브라우저는 시각 수로
바꿔 넣는다 — 그림이 날짜 칸을 쓰지 않는 동안 그리는 결과는 같다).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import threading
from collections.abc import Mapping
from contextlib import nullcontext
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    import altair as alt
    import pandas as pd

SCHEMA: Final = "capa-vega/1"
# Streamlit 1.63 ArrowVegaLiteChart 가 vega-embed 에 넘기는 부름 꼴(expr 는 vega-embed 가 싣는
# vega-interpreter — `ast` 를 켜면 vega-embed 가 스스로 쓴다).
EMBED_OPTIONS: Final[Mapping[str, Any]] = {
    "ast": True,
    "tooltip": {"disableDefaultStyle": True},
    "defaultStyle": False,
    "actions": False,
}
# 브라우저 쪽이 명세에 아래 여백이 없으면 넣는 값(그림 칸 아래 축 글이 잘리지 않게).
PADDING_BOTTOM_PX: Final = 20

_CATEGORY_LIGHT: Final = ["#3F3F46", "#71717A", "#A1A1AA", "#D4D4D8"]
_CATEGORY_DARK: Final = ["#D4D4D8", "#A1A1AA", "#71717A", "#52525B"]
_DIVERGING: Final = [
    "#7d353b", "#bd4043", "#ff4b4b", "#ff8c8c", "#ffc7c7",
    "#a6dcff", "#60b4ff", "#1c83e1", "#0054a3", "#004280",
]  # fmt: skip
_RAMP_LIGHT: Final = [
    "#e4f5ff", "#c7ebff", "#a6dcff", "#83c9ff", "#60b4ff",
    "#3d9df3", "#1c83e1", "#0068c9", "#0054a3", "#004280",
]  # fmt: skip
_RAMP_DARK: Final = list(reversed(_RAMP_LIGHT))


def _theme_config(
    *,
    background: str,
    heading: str,
    gray70: str,
    gray30: str,
    category: list[str],
    ramp: list[str],
) -> dict[str, Any]:
    """Streamlit 1.63 `applyStreamlitTheme` 의 결과 꼴. 크기는 이 앱 `baseFontSize = 14` 의 rem 값이다
    (twoSm 0.75rem = 10.5 · sm 0.875rem = 12.25 · md 1rem = 14, 간격 lg 1rem = 14 · sm 0.5rem = 7 ·
    twoXS 0.25rem = 3.5, 그림 기본 높이 21.875rem = 306.25 · 폭 25rem = 350)."""
    font = '"Source Sans", sans-serif, "Source Sans", sans-serif'
    return {
        "font": font,
        "background": background,
        "fieldTitle": "verbal",
        "autosize": {"type": "fit", "contains": "padding"},
        "title": {
            "align": "left",
            "anchor": "start",
            "color": heading,
            "titleFontStyle": "normal",
            "fontWeight": 600,
            "fontSize": 14,
            "orient": "top",
            "offset": 26,
        },
        "header": {
            "titleFontWeight": 400,
            "titleFontSize": 14,
            "titleColor": gray70,
            "titleFontStyle": "normal",
            "labelFontSize": 10.5,
            "labelFontWeight": 400,
            "labelColor": gray70,
            "labelFontStyle": "normal",
        },
        "axis": {
            "labelFontSize": 10.5,
            "labelFontWeight": 400,
            "labelColor": gray70,
            "labelFontStyle": "normal",
            "titleFontWeight": 400,
            "titleFontSize": 12.25,
            "titleColor": gray70,
            "titleFontStyle": "normal",
            "ticks": False,
            "gridColor": gray30,
            "domain": False,
            "domainWidth": 1,
            "domainColor": gray30,
            "labelFlush": True,
            "labelFlushOffset": 1,
            "labelBound": False,
            "labelLimit": 100,
            "titlePadding": 14,
            "labelPadding": 14,
            "labelSeparation": 3.5,
            "labelOverlap": True,
        },
        "legend": {
            "labelFontSize": 12.25,
            "labelFontWeight": 400,
            "labelColor": gray70,
            "titleFontSize": 12.25,
            "titleFontWeight": 400,
            "titleFontStyle": "normal",
            "titleColor": gray70,
            "titlePadding": 3.5,
            "labelPadding": 14,
            "columnPadding": 7,
            "rowPadding": 3.5,
            "padding": 7,
            "symbolStrokeWidth": 3.5,
        },
        "range": {
            "category": list(category),
            "diverging": list(_DIVERGING),
            "ramp": list(ramp),
            "heatmap": list(ramp),
        },
        "view": {
            "columns": 1,
            "strokeWidth": 0,
            "stroke": "transparent",
            "continuousHeight": 306.25,
            "continuousWidth": 350,
        },
        "concat": {"columns": 1},
        "facet": {"columns": 1},
        "mark": {"tooltip": {"content": "encoding"}, "color": category[0]},
        "bar": {"binSpacing": 3.5, "discreteBandSize": {"band": 0.85}},
        "axisDiscrete": {"grid": False},
        "axisXPoint": {"grid": False},
        "axisTemporal": {"grid": False},
        "axisXBand": {"grid": False},
    }


# 지금 앱(Streamlit 1.63 · `.streamlit/config.toml`)이 테마마다 vega-embed 에 넘긴 그림 설정 — 합성
# 표본 사본을 머리 없는 Chrome 으로 띄워 ArrowVegaLiteChart 의 vega-embed 부름에서 뜬 값(2026-12-03,
# 가용설비 Summary › Main 주차 막대). 바탕 · 제목 색 · 범주 색은 config.toml 의 backgroundColor ·
# textColor · chartCategoricalColors(시험이 맞댄다), 회색 둘(gray70 · gray30)과 발산 · 연속 색은
# Streamlit 기본값이다. Streamlit 을 올리면 다시 떠서 견준다.
STREAMLIT_VEGA_CONFIG: Final[Mapping[str, Mapping[str, Any]]] = {
    "light": _theme_config(
        background="#F7F8FA",
        heading="#18181B",
        gray70="#808495",
        gray30="#e6eaf1",
        category=_CATEGORY_LIGHT,
        ramp=_RAMP_LIGHT,
    ),
    "dark": _theme_config(
        background="#131316",
        heading="#E9E9EC",
        gray70="#e6eaf1",
        gray30="#31333F",
        category=_CATEGORY_DARK,
        ramp=_RAMP_DARK,
    ),
}

# Altair 의 견본 · 자료 변환기는 프로세스 전역이다 — 바꿨다 되돌리는 동안 다른 요청이 끼지 않게.
_ALTAIR_LOCK = threading.Lock()
_TRANSFORMER = "capa_named_dataset"
_COMPOSITE = re.compile(r'"(vconcat|hconcat|facet|layer|concat|repeat)"')


def _named_dataset(data: Any, datasets: dict[str, pd.DataFrame]) -> dict[str, str]:
    """Altair 자료 변환기 — 틀을 이름(행 해시)으로 바꾸고 틀은 `datasets` 에 둔다."""
    import pandas as pd

    frame = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    name = hashlib.sha256(
        json.dumps(_records(frame), ensure_ascii=False, sort_keys=False).encode("utf-8")
    ).hexdigest()[:32]
    datasets[name] = frame
    return {"name": name}


def _cell(value: Any) -> Any:
    """자료 한 칸의 JSON 꼴 — 자정 날짜는 날짜 글, 시각은 ISO 글, 빈 값은 null."""
    import numpy as np
    import pandas as pd

    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        number = float(value)
        return None if math.isnan(number) or math.isinf(number) else number
    if isinstance(value, pd.Timestamp):
        if value == value.normalize() and value.tzinfo is None:
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    return value if isinstance(value, str) else str(value)


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    columns = [str(column) for column in frame.columns]
    return [
        {column: _cell(value) for column, value in zip(columns, row, strict=True)}
        for row in frame.itertuples(index=False, name=None)
    ]


def _prepare(spec: dict[str, Any]) -> dict[str, Any]:
    """Streamlit `_prepare_vega_lite_spec`(폭 맞춤 `width="stretch"`) · `_patch_null_legend_titles`."""
    spec = dict(spec)
    if "autosize" not in spec:
        encoding = spec.get("encoding")
        is_facet = "facet" in spec or (
            isinstance(encoding, Mapping) and any(x in encoding for x in ("row", "column", "facet"))
        )
        nested = "vconcat" in spec and any(
            isinstance(item, Mapping)
            and any(k in item for k in ("hconcat", "vconcat", "concat", "layer", "facet", "repeat"))
            for item in spec.get("vconcat") or []
        )
        if "vconcat" in spec:
            spec["autosize"] = {"type": "pad" if nested else "fit-x", "contains": "padding"}
        elif is_facet:
            spec["autosize"] = {"type": "pad", "contains": "padding"}
        else:
            spec["autosize"] = {"type": "fit", "contains": "padding"}
    encoding = spec.get("encoding")
    color = encoding.get("color") if isinstance(encoding, Mapping) else None
    if isinstance(color, dict):
        if "title" in color and color.get("title") is None:
            color["title"] = " "
        legend = color.get("legend")
        if isinstance(legend, dict) and "title" in legend and legend.get("title") is None:
            legend["title"] = " "
    return spec


def _reset_counter(prefix: str, text: str) -> str:
    """Streamlit `_reset_counter_pattern` — Altair 가 매긴 이름 번호를 나온 차례 1, 2, … 로."""
    matches = list(dict.fromkeys(re.findall(rf'"{prefix}[0-9a-z]+"', text)))
    marker = "__replace_prefix_o9hd101n22e1__"
    for counter, match in enumerate(matches, start=1):
        text = text.replace(match, f'"{marker}{prefix}{counter}"')
    return text.replace(marker, "")


def _stable(spec: dict[str, Any]) -> dict[str, Any]:
    """Streamlit `_stabilize_vega_json_spec` — 매개(`params`) · 겹친 그림 이름 번호 고정."""
    text = json.dumps(spec, ensure_ascii=False)
    if '"params"' in text:
        text = _reset_counter("param_", text)
    if _COMPOSITE.search(text):
        text = _reset_counter("view_", text)
    return dict(json.loads(text))


def vega_lite_spec(chart: alt.TopLevelMixin) -> tuple[dict[str, Any], dict[str, pd.DataFrame]]:
    """`st.altair_chart(chart, width="stretch")` 가 그림 칸에 싣는 명세와 자료(이름 → 틀)."""
    import altair as alt

    datasets: dict[str, pd.DataFrame] = {}
    alt.data_transformers.register(_TRANSFORMER, _named_dataset)
    with _ALTAIR_LOCK:
        theme = alt.theme.enable("none") if alt.theme.active == "default" else nullcontext()
        with theme, alt.data_transformers.enable(_TRANSFORMER, datasets=datasets):
            spec = chart.to_dict()
    carried = spec.pop("datasets", None)
    if carried:
        # 자료를 이름 붙은 묶음으로 이미 든 그림(`alt.Chart.from_json`) — 그 자료도 함께 싣는다.
        import pandas as pd

        for name, values in dict(carried).items():
            datasets.setdefault(str(name), pd.DataFrame(values))
    return _stable(_prepare(spec)), datasets


def altair_payload(chart: alt.TopLevelMixin, *, mode: str) -> dict[str, Any]:
    """화면 그림 감싸개(`VegaFigure`)가 그대로 받는 꼴 — 명세 · 자료(이름 → 행) · 테마 설정 · 표지."""
    picked = "dark" if mode == "dark" else "light"
    spec, frames = vega_lite_spec(chart)
    return {
        "spec": spec,
        "datasets": {name: _records(frame) for name, frame in frames.items()},
        "config": json.loads(json.dumps(STREAMLIT_VEGA_CONFIG[picked])),
        "chart": {
            "schema": SCHEMA,
            "theme": picked,
            "embed": dict(EMBED_OPTIONS),
            "padding_bottom": PADDING_BOTTOM_PX,
        },
    }
