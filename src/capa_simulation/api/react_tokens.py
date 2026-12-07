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

`design/tokens.py` 는 Streamlit 테마 모듈을 끌어오므로 늘 함수 안에서 늦게 읽는다 — 기동 ·
껍데기 길이 이 모듈을 들여도 Streamlit 이 따라오지 않는다.
"""

from __future__ import annotations

from typing import Final, Literal

RowStep = Literal["compact", "regular", "relaxed"]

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
