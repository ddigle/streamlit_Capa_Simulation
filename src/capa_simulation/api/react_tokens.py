# Purpose: React 판(새 화면)만 쓰는 토큰 이름을 한 곳에 둔다 — 값은 design/tokens.py 상수를 읽는다.

"""React 판 토큰 이름(결정 5 — 값의 주인은 `design/tokens.py` 하나).

지금 앱(Streamlit) 토큰 모듈은 고치지 않고, React 판이 새로 붙이는 **이름**만 여기에 둔다. 값은
모두 `design/tokens.py` 의 상수 · 팔레트를 읽는다 — 이 모듈이 새로 정하는 값은 지금 토큰 모듈에
상수가 없는 것뿐이고, 그 출처를 곁에 적는다.

- **표 줄 높이 단계 셋**(`row_steps`) — 촘촘 27 · 보통 30 · 넉넉 34px. 표 종류마다 한 단계를
  고르고(12-07 density (가)) 표 부품은 낱값 대신 이 단계를 읽는다. 생성물에는
  `--capa-row-step-<단계>`(CSS) · `TOKENS.rowSteps.<단계>`(TS)로 뽑힌다
  (`scripts/export_design_tokens.py`). HOME 월 축 표(Plotly 표 · 증감 · B/N 막대 줄)와 그림
  시트는 월 축 정렬 그림이라 밖이다.

- **그림 색 역할 네 벌**(`chart_roles`) — 분류 · 순차 · 발산 · 판정. 앞 셋은 새 서버가 그림 견본을
  굽는 값(`STREAMLIT_CHART_THEMES` 의 범주 · 연속 · 발산 — 어두운 쪽 순차는 뒤집힌 차례 그대로),
  판정은 확보율 세 계단(`STATUS_SHORTAGE` · `STATUS_WARNING` · `STATUS_SECURE`)이다. 새 색 값은
  들이지 않는다. 눈금 함수 둘(`status_step_colorscale` · `delta_diverging_colorscale`)은 그 역할에서
  눈금을 짓는다 — 지금 앱 확보율 히트맵 · 효율 실적 Gap 히트맵이 손으로 짓는 눈금과 같은 값이다.
  뜻이 정해진 이름 팔레트(설비 상태 · 제품 비중 · Space 색 기준)는 역할 벌로 옮기지 않는다.

`design/tokens.py` 는 Streamlit 테마 모듈을 끌어오므로 늘 함수 안에서 늦게 읽는다 — 기동 ·
껍데기 길이 이 모듈을 들여도 Streamlit 이 따라오지 않는다.
"""

from __future__ import annotations

from typing import Final, Literal

RowStep = Literal["compact", "regular", "relaxed"]
ChartRole = Literal["categorical", "sequential", "diverging", "status"]

# 단계 이름 차례(촘촘 → 넉넉).
ROW_STEP_NAMES: Final[tuple[RowStep, ...]] = ("compact", "regular", "relaxed")
# 넉넉 단계 — 지금 토큰 모듈에 상수가 없는 값이다. 지금 앱 설비 마스터 그리드의 줄 높이
# (`components/equipment_master_grid_assets/grid.js` 의 `ROW_H` · `grid_shared_assets/cells.css`
# 의 `.emg-row`)와 같은 34px.
ROW_STEP_RELAXED_PX: Final = 34


def row_steps() -> dict[RowStep, int]:
    """표 줄 높이 단계 셋(px). 촘촘 = 월별 Plotly 표 줄(`TABLE_ROW_HEIGHT_PX`), 보통 = 편집
    그리드 줄(`MONTH_GRID_ROW_HEIGHT_PX`), 넉넉 = 설비 마스터 줄(`ROW_STEP_RELAXED_PX`)."""
    from capa_simulation.design import tokens

    return {
        "compact": tokens.TABLE_ROW_HEIGHT_PX,
        "regular": tokens.MONTH_GRID_ROW_HEIGHT_PX,
        "relaxed": ROW_STEP_RELAXED_PX,
    }


# ------------------------------------------------------------------ 그림 색 역할 네 벌(views-05)
CHART_ROLE_NAMES: Final[tuple[ChartRole, ...]] = (
    "categorical",
    "sequential",
    "diverging",
    "status",
)
# 판정 역할 — 확보율 세 계단을 낮은 쪽부터(부족 → 경고 → 확보). 지금 토큰 팔레트 이름 그대로.
STATUS_ROLE_TOKENS: Final = ("STATUS_SHORTAGE", "STATUS_WARNING", "STATUS_SECURE")


def chart_roles(mode: str) -> dict[ChartRole, tuple[str, ...]]:
    """테마 `mode` 의 그림 색 역할 네 벌 — 값은 지금 토큰(견본 값 · 팔레트) 그대로."""
    from capa_simulation.design import tokens

    theme = tokens.STREAMLIT_CHART_THEMES[mode]
    return {
        "categorical": tuple(theme["categorical"]),
        "sequential": tuple(theme["sequential"]),
        "diverging": tuple(theme["diverging"]),
        "status": tuple(str(tokens.palette_value(mode, name)) for name in STATUS_ROLE_TOKENS),
    }


def status_step_colorscale(mode: str) -> list[list[float | str]]:
    """판정 역할의 계단 눈금 — 계단 사이에서 색이 섞이지 않게 경계마다 두 번씩 적는다(확보율
    히트맵 눈금 꼴)."""
    steps = chart_roles(mode)["status"]
    scale: list[list[float | str]] = []
    for index, color in enumerate(steps):
        scale.append([index / len(steps), color])
        scale.append([(index + 1) / len(steps), color])
    return scale


def delta_diverging_colorscale(mode: str) -> list[list[float | str]]:
    """증감 발산 눈금 — 0 = 가장 음수(감소색), 0.5 = 면, 1 = 가장 양수(증가색)."""
    from capa_simulation.design import tokens

    return [
        [0.0, str(tokens.palette_value(mode, "DELTA_DECREASE"))],
        [0.5, str(tokens.palette_value(mode, "SURFACE"))],
        [1.0, str(tokens.palette_value(mode, "DELTA_INCREASE"))],
    ]
