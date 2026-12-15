# Purpose: 파이썬 토큰과 Streamlit 테마 설정을 새 화면용 CSS · TS · JSON 생성물로 뽑는다.

"""색 · 글꼴 · 간격 값 뽑기(결정 5 — 파이썬이 주인).

원천은 둘이고, 두 원천에 없는 글꼴 · 글자 크기 값 두 묶음(`STREAMLIT_TYPE` · `APP_TYPE` — 아래
상수의 주석에 출처)을
이 파일에 둔다.

- `src/capa_simulation/design/tokens.py` — 두 팔레트(`_PALETTES` 의 `light` · `dark`)와 테마 무관
  상수. 상수는 `dir()` 의 대문자 이름이 아니라 **목록(`EXPORTED_CONSTANTS`)** 으로 고른다 — 모듈
  맨 위 대입을 AST 로 훑은 이름이 목록과 다르면 시험이 빨강이다(`TYPE_CHECKING` 같은 import 이름이
  섞이지 않고, 새 상수는 뽑을지 뺄지 정해야 지나간다).
- `.streamlit/config.toml` 의 테마 네 표(`[theme]` · `[theme.sidebar]` · `[theme.dark]` ·
  `[theme.dark.sidebar]`). 참 거짓 · 배열 값까지 다 뽑는다. 읽기는 이 파일에 쓰인 꼴만 받는 작은
  읽개다 — 모르는 꼴(안쪽 표 글 · 여러 줄 배열 · 날짜)을 만나면 조용히 건너뛰지 않고 멈춘다.
  (파이썬 3.10 이라 `tomllib` 이 없고, `toml` · `tomli` 는 Streamlit 이 끌어오는 꾸러미라 기대지
  않는다.)

더 짓는 값 둘 — 배지 · 알림 글자색과 secondary 단추 바탕. Streamlit 1.63 은 색 슬롯 값을
밝은 테마는 HSL 명도 15% 어둡게, 어두운 테마는 15% 밝게 해 글자색으로 쓴다(어느 파일에도 값이
없다 — `tests/test_design_tokens.py` 의 같은 셈). 새 화면은 그 값을 `--st-<슬롯>-text-color`
로 받는다. 단추 바탕은 바탕색 명도를 올린 값(`BUTTON_SURFACE_SHIFT` — 실측)이고
`--st-button-background-color`(본문) · `--st-sidebar-button-background-color`(사이드바)로 받는다.
펼침 상자 머리 마우스 올림 바탕(`EXPANDER_HOVER` — 실측)은 `--st-expander-hover-background-color`,
지표 카드 회색 줄 알약(`METRIC_DELTA` — 실측)은 `--st-metric-delta-background-color` ·
`--st-metric-delta-color`, 팝업 그림자(`DIALOG_SHADOW` — 실측)는 `--st-dialog-shadow` 다. 테마
단추 칠(지금 `theme_toggle` 의 `paint` — 반대 팔레트의 `SURFACE` · `TEXT`)은
`--capa-theme-toggle-fill` · `--capa-theme-toggle-ink` 다.

생성물(`frontend/src/tokens/gen/` — 손대지 않음):

- 표 줄 높이 단계 셋(`rowSteps`) — React 판 토큰 이름 모듈 `api/react_tokens.row_steps` 의 촘촘 ·
  보통 · 넉넉(값은 `tokens.py` 상수를 읽는다). 테마 무관 칸에 `--capa-row-step-<단계>`(px)로 —
  표 부품은 줄 높이 낱값 대신 이 단계를 읽는다(UI-ACC-01).
- 풍선 지연(`tip`) — 지금 앱 `components/tip_delay.TIP_DELAY_MS` 를 단위 붙은 값 하나로
  (`--capa-tip-delay: 1000ms` — 공용 풍선 · 편집 그리드 머리 풍선이 읽는 앱 전체 지연, 설계 규칙
  UI-NAV-04). 지금 앱 껍데기 스타일 `:root` 의 같은 이름 · 같은 값이다.
- `tokens.css` — `:root` 에 테마 무관 상수, `:root` · `[data-theme="light"]` 에 밝은 값,
  `:root[data-theme="dark"]` 에 어두운 값. 이름은 `SURFACE_PAGE` → `--capa-surface-page`, 설정
  키는 `primaryColor` → `--st-primary-color`(사이드바는 `--st-sidebar-…`). 튜플 · 배열은 `-0 … -n`,
  사전은 열쇠가 모두 ASCII 면 열쇠 이름, 하나라도 아니면 차례 번호다(CSS 이름을 ASCII 로 둔다 —
  진짜 열쇠는 TS · JSON 에 있다). `_PX` · `_REM` 상수는 꼬리를 떼고 값에 `px` · `rem` 을 붙인다
  (`TABLE_ROW_HEIGHT_PX` → `--capa-table-row-height: 27px`).
- `tokens.ts` — 같은 값을 열쇠 그대로(그림 감싸개 · 캔버스가 JS 로 읽을 때).
- `tokens.json` — 원값(시험 · 문서용).

글꼴 · 글자 크기 두 묶음은 `:root` 테마 무관 칸에 `--st-font` · `--st-font-sizes-*`(Streamlit 이
스스로 정하는 값)와
`--capa-type-*`(지금 앱 CSS 에 박힌 값)로 나간다.

머리 줄의 지문은 원천 파일 바이트가 아니라 **뽑은 값**의 sha256 이다 — 주석만 고쳐도, 줄 끝이
다른 판에서도 생성물이 흔들리지 않게.

사용:

    .venv/bin/python scripts/export_design_tokens.py          # 생성물을 쓴다
    .venv/bin/python scripts/export_design_tokens.py --check  # 다르면 실패한다(쓰지 않는다)
"""

from __future__ import annotations

import argparse
import ast
import colorsys
import hashlib
import json
import re
import sys
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

TOKENS_SOURCE = PROJECT_ROOT / "src" / "capa_simulation" / "design" / "tokens.py"
CONFIG_FILE = PROJECT_ROOT / ".streamlit" / "config.toml"
OUT_DIR = PROJECT_ROOT / "frontend" / "src" / "tokens" / "gen"
GENERATOR = "scripts/export_design_tokens.py"

# 테마 무관 상수 가운데 새 화면에 뽑는 것. `tokens.py` 맨 위 대문자 대입은 이 목록이나
# `SKIPPED_CONSTANTS` 둘 중 하나에 꼭 든다(`tests/test_frontend_design_tokens.py`).
EXPORTED_CONSTANTS: tuple[str, ...] = (
    "TRANSPARENT",
    "HIT_TARGET",
    "INTRO_PALETTE",
    "FONT_FAMILY",
    "FONT_FAMILY_NUMERIC",
    "FONT_FAMILY_DISPLAY",
    "DELTA_FONT_SIZE_PX",
    "HEADER_BAND_REM",
    "MAIN_TOP_PADDING_REM",
    "BLOCK_GAP_REM",
    "PAGE_TABS_LIFT_REM",
    "TABLE_HEADER_HEIGHT_PX",
    "TABLE_ROW_HEIGHT_PX",
    "MONTH_GRID_ROW_HEIGHT_PX",
    "MONTH_COLUMN_WIDTH_PX",
    "SCROLLBAR_HEIGHT_PX",
    "SECTION_TITLE_SHEET_GAP_PX",
    "SECTION_GAP_PX",
    "OUTER_BORDER_WIDTH_PX",
    "GRID_LINE_WIDTH_PX",
    "GROUP_BORDER_WIDTH_PX",
    "BAR_OUTLINE_WIDTH_PX",
    "BAR_CORNER_RADIUS_WIDE_PX",
    "BAR_CORNER_RADIUS_MEDIUM_PX",
    "BAR_CORNER_RADIUS_NARROW_PX",
    "SPACE_BLOCK_TINT_ALPHA",
    "CLASSIFICATION_MIN_WIDTH_PX",
    "CLASSIFICATION_MAX_WIDTH_PX",
    "CLASSIFICATION_TEXT_UNIT_PX",
    "CLASSIFICATION_HORIZONTAL_PADDING_PX",
    "CATALOG_LIST_ROW_HEIGHT_PX",
    "CATALOG_LIST_VISIBLE_ROWS",
    "TABLE_MONTH_SCROLL_THRESHOLD",
    "DASHBOARD_MONTH_SCROLL_THRESHOLD",
)
# 뽑지 않는 대문자 대입과 그 까닭. 지금은 없다.
SKIPPED_CONSTANTS: Mapping[str, str] = {
    "STREAMLIT_CHART_THEMES": (
        "새 서버가 그림 견본을 굽는 값(api/figures.py) — 화면 CSS 변수가 아니다"
    ),
}

# 테마 네 표 — (설정 표 경로, 생성물 칸 이름, CSS 앞머리).
THEME_TABLES: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("theme",), "light", "st"),
    (("theme", "sidebar"), "sidebar", "st-sidebar"),
    (("theme", "dark"), "dark", "st"),
    (("theme", "dark", "sidebar"), "darkSidebar", "st-sidebar"),
)
# 배지 · 알림 색 슬롯(`tests/test_design_tokens.py` `BADGE_COLOR_SLOTS` 와 같은 다섯).
BADGE_SLOTS: tuple[str, ...] = ("green", "blue", "orange", "yellow", "red")
BADGE_SHIFT: Mapping[str, float] = {"light": -0.15, "dark": 0.15}
# secondary 단추(st.button · 팝오버 단추 · 내려받기 단추) 바탕 — Streamlit 1.63 이 테마
# 바탕색에서 짓는 값(설정에 없음). 머리 없는 Chrome 실측(R1): 본문은 밝게 #FFFFFF · 어둡게
# rgb(26, 26, 30) — 바탕색(backgroundColor) HSL 명도 +0.03, 사이드바는 어둡게 rgb(33, 33, 39)
# — 사이드바 바탕색 명도 +0.02 와 같다(밝게는 1 로 잘려 흰색).
# → `--st-button-background-color` · `--st-sidebar-button-background-color`
BUTTON_SURFACE_SHIFT: Mapping[str, float] = {"main": 0.03, "sidebar": 0.02}
# 펼침 상자(st.expander) 머리 마우스 올림 바탕 — Streamlit 1.63 이 테마에서 짓는 값(설정에 없음).
# 머리 없는 Chrome 실측 (10차 type-ui exprobe — 공정 Capa 상세 「산출 근거」 · 필요 단축 「공정 진척
# 보드」 · VOC 글 머리, 올린 뒤 0.9초): 밝게 rgba(150, 176, 202, 0.15) · 어둡게 rgba(172, 172, 185,
# 0.15), 바탕 바뀜 0.15초. 바탕색이 바뀌면 다시 잰다.
# → `--st-expander-hover-background-color`
EXPANDER_HOVER: Mapping[str, str] = {
    "light": "rgba(150, 176, 202, 0.15)",
    "dark": "rgba(172, 172, 185, 0.15)",
}
# 팝업(st.dialog) 그림자 — Streamlit 1.63 이 테마에서 짓는 값(설정에 없음). 실측(10차 type-ui
# dlghead — 가용설비 「엑셀·CSV로 한꺼번에」 · 조회기간 · 시나리오 팝업): 밝게 0 4px 16px 검정 16% ·
# 어둡게 70%. → `--st-dialog-shadow`
DIALOG_SHADOW: Mapping[str, str] = {
    "light": "0 4px 16px rgba(0, 0, 0, 0.16)",
    "dark": "0 4px 16px rgba(0, 0, 0, 0.7)",
}
# 지표 카드 값 아래 회색 줄(st.metric delta — 색 · 화살표 끔) 알약 — Streamlit 1.63 이 회색
# 슬롯(grayColor)에서 짓는 값(설정에 없음). 실측(10차 type-ui noteprobe — 제약 시뮬레이션 · 공정
# Capa 상세 지표 카드): 바탕은 회색의 10%(밝게) · 20%(어둡게), 글자는 회색을 명도 15% 어둡게 · 밝게
# 한 색(배지 글자색 셈과 같은 꼴 — color2k 반올림까지 실측 값으로 둔다).
# → `--st-metric-delta-background-color` · `--st-metric-delta-color`
METRIC_DELTA: Mapping[str, Mapping[str, str]] = {
    "light": {"fill": "rgba(100, 105, 115, 0.1)", "ink": "rgb(64, 67, 74)"},
    "dark": {"fill": "rgba(155, 155, 166, 0.2)", "ink": "rgb(196, 196, 202)"},
}
# 단위를 붙이는 설정 키 — Streamlit 이 px 로 읽는 맨 수.
CONFIG_PX_KEYS = frozenset({"baseFontSize"})

# 글꼴 · 글자 크기(R1 — 지금 앱 값으로 한 번에). 두 원천(`tokens.py` · `config.toml`)에 없는 값만
# 둔다.
# 뿌리 글자는 설정 `baseFontSize`(`--st-base-font-size`, 14px)이고 rem 은 모두 그 위에서 잰다.
#
# - `streamlitType` — Streamlit 1.63 이 스스로 정하는 값. `font` 는 설정 `[theme] font` 를 적지
# 않았을 때의
#   본문 글꼴(웹글꼴 Source Sans — 꾸러미가 싣는 파일, 한글은 그 뒤 `sans-serif` 로 떨어진다),
# `fontSizes*` 는
#   테마 글자 크기 단계(위젯 이름 · 마크다운 · 캡션 · 단추 · 탭 · 지표 이름 · 표 칸 · 표 머리가
# `sm`, 지표 값이
#   `threeXl`), `iconSizesBase` 는 위젯 칸 아이콘 크기(단추 · 팝오버 단추 · 페이지 링크 ·
#   내려받기의 Material 아이콘 — 글 안 `:material/…:` 아이콘은 둘레 글 크기 1em).
#   → `--st-font` · `--st-font-sizes-sm` · `--st-icon-sizes-base` …
# - `appType` — 지금 앱 CSS 에 박힌 값(사이드바 `components/sidebar_style.py` · 머리 띠 툴바
#   `alert_center_assets/alert_center.css` · 서체 `components/typography.py` · 표 진행 막대 glide
# range-cell).
#   → `--capa-type-…`
STREAMLIT_TYPE: Mapping[str, str] = {
    "font": '"Source Sans", sans-serif',
    "fontSizesTwoSm": "0.75rem",
    "fontSizesSm": "0.875rem",
    "fontSizesMd": "1rem",
    "fontSizesMdLg": "1.125rem",
    "fontSizesLg": "1.25rem",
    "fontSizesXl": "1.5rem",
    "fontSizesThreeXl": "2.25rem",
    "iconSizesBase": "1rem",
}
# 위젯 치수(R1 — 지금 앱 실측) — Streamlit 1.63 이 스스로 정하는 단추 꼴.
# - `minElementHeight` 는 테마 `sizes.minElementHeight`(단추 · 팝오버 단추 · 내려받기 · 폼 제출 ·
#   tertiary 단추가 모두 이 높이 — 뿌리 14px 에서 35px).
# - `buttonPadding` 은 단추 안 여백(spacing xs · md — tertiary 는 0).
# - `buttonLineHeight` 는 단추 글 줄 높이(lineHeights base).
# → `--st-min-element-height` · `--st-button-padding` · `--st-button-line-height`
STREAMLIT_SIZES: Mapping[str, str] = {
    "minElementHeight": "2.5rem",
    "buttonPadding": "0.25rem 0.75rem",
    "buttonLineHeight": "1.6",
}
APP_TYPE: Mapping[str, str] = {
    # 사이드바 — 「조회 조건」 0.8rem/700 · HOME 1.38rem/700(상자 머리 1rem/700 · 조건 이름 · 앱
    # 정보 0.75rem 은
    # Streamlit 단계 md · twoSm 그대로).
    "conditionTitleSize": "0.8rem",
    "navHomeSize": "1.38rem",
    # 사이드바 상자 표지 — 단독 링크 상자 끝 `→`(arrow_forward) 16px · 펼치는 상자 머리
    # `⌄`(expand_more) 18px(`components/sidebar_style.py` 의 `_LINK_MARKER_SIZE` ·
    # `_SUMMARY_MARKER_SIZE`).
    "navLinkMarkerSize": "16px",
    "navSummaryMarkerSize": "18px",
    # 머리 띠 툴바 단추(Guide · Alarm · Print · 테마) — 13px · 600 · 줄 높이 1.
    "toolbarFontSize": "13px",
    # 표 진행 막대 칸 글 — glide range-cell 이 표 글 크기(sm 12.25px)의 0.9 를 유효 숫자 셋으로 자른
    # 값.
    "tableProgressFontSize": "11px",
    # 서체 — 화면 제목(h1) 800, 소제목(h2 ~ h4) · 지표 값 · 큰 숫자 700, 모두 제목 글꼴(Archivo 부분
    # 글꼴).
    "headingOneWeight": "800",
    "headingWeight": "700",
}


# ------------------------------------------------------------------ 설정 읽개


class ThemeConfigError(ValueError):
    """설정 파일에서 이 읽개가 모르는 꼴을 만났다 — 조용히 건너뛰지 않는다."""


_HEADER = re.compile(r"^\[([A-Za-z0-9_.]+)\]\s*(#.*)?$")
_KEY = re.compile(r"^([A-Za-z0-9_]+)\s*=\s*(.+)$")
_NUMBER = re.compile(r"[+-]?\d+(\.\d+)?")


def _parse_value(text: str, at: int, where: str) -> tuple[Any, int]:
    """`text[at:]` 의 값 하나와 그 끝 자리. 글자(겹따옴표) · 정수 · 소수 · 참 거짓 · 배열만."""
    if text.startswith('"', at):
        out: list[str] = []
        index = at + 1
        while index < len(text):
            char = text[index]
            if char == "\\":
                if index + 1 >= len(text) or text[index + 1] not in '"\\':
                    raise ThemeConfigError(f"{where}: 모르는 이스케이프")
                out.append(text[index + 1])
                index += 2
                continue
            if char == '"':
                return "".join(out), index + 1
            out.append(char)
            index += 1
        raise ThemeConfigError(f"{where}: 닫히지 않은 글자")
    if text.startswith("[", at):
        items: list[Any] = []
        index = at + 1
        while True:
            while index < len(text) and text[index] == " ":
                index += 1
            if index >= len(text):
                raise ThemeConfigError(f"{where}: 한 줄에 닫히지 않은 배열")
            if text[index] == "]":
                return items, index + 1
            item, index = _parse_value(text, index, where)
            if isinstance(item, list):
                raise ThemeConfigError(f"{where}: 배열 안 배열")
            items.append(item)
            while index < len(text) and text[index] == " ":
                index += 1
            if index < len(text) and text[index] == ",":
                index += 1
    for word, value in (("true", True), ("false", False)):
        if text.startswith(word, at):
            return value, at + len(word)
    matched = _NUMBER.match(text, at)
    if matched:
        raw = matched.group(0)
        return (float(raw) if "." in raw else int(raw)), matched.end()
    raise ThemeConfigError(f"{where}: 모르는 값 꼴")


def read_theme_config(text: str) -> dict[str, Any]:
    """`config.toml` 을 표 경로 → 값 사전으로 읽는다. 이 파일에 쓰인 꼴만 받는다."""
    root: dict[str, Any] = {}
    table = root
    for number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        where = f"config.toml:{number}"
        if not line or line.startswith("#"):
            continue
        header = _HEADER.match(line)
        if header:
            table = root
            for part in header.group(1).split("."):
                child = table.setdefault(part, {})
                if not isinstance(child, dict):
                    raise ThemeConfigError(f"{where}: 값 이름을 표로 다시 씀")
                table = child
            continue
        key = _KEY.match(line)
        if not key:
            raise ThemeConfigError(f"{where}: 모르는 줄")
        start = line.index("=") + 1
        while line[start] == " ":
            start += 1
        value, end = _parse_value(line, start, where)
        rest = line[end:].strip()
        if rest and not rest.startswith("#"):
            raise ThemeConfigError(f"{where}: 값 뒤에 남은 글")
        if key.group(1) in table:
            raise ThemeConfigError(f"{where}: 같은 키를 두 번 씀")
        table[key.group(1)] = value
    return root


def theme_tables(config: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """테마 네 표 — 안쪽 표는 빼고 값만. 표가 없으면 멈춘다(다른 이름으로 옮겨 갔다는 뜻)."""
    tables: dict[str, dict[str, Any]] = {}
    for path, slot, _prefix in THEME_TABLES:
        node: Any = config
        for part in path:
            if not isinstance(node, Mapping) or part not in node:
                raise ThemeConfigError(f"[{'.'.join(path)}] 표가 없습니다")
            node = node[part]
        tables[slot] = {key: value for key, value in node.items() if not isinstance(value, dict)}
    return tables


# ------------------------------------------------------------------ 토큰 원천


def module_constant_names(source: str) -> list[str]:
    """`tokens.py` 맨 위에서 대문자 이름에 값을 대입한 이름들.

    `if TYPE_CHECKING:` 안은 실행되지 않으므로 뺀다.
    """
    names: list[str] = []
    for node in ast.parse(source).body:
        targets: list[ast.expr] = []
        if isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
        elif isinstance(node, ast.Assign):
            targets = list(node.targets)
        for target in targets:
            if (
                isinstance(target, ast.Name)
                and target.id.isupper()
                and not target.id.startswith("_")
            ):
                names.append(target.id)
    return names


def shift_lightness(hex_color: str, amount: float) -> str:
    """color2k `darken` / `lighten` 과 같다 — HSL 명도에 `amount` 를 더하고 0 ~ 1 로 자른다."""
    red, green, blue = (int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
    lightness = min(1.0, max(0.0, lightness + amount))
    channels = colorsys.hls_to_rgb(hue, lightness, saturation)
    return "#" + "".join(f"{round(channel * 255):02X}" for channel in channels)


def _plain(value: Any, where: str) -> Any:
    """JSON 에 담을 값 — 사전(차례 그대로) · 튜플(배열) · 글자 · 수 · 참 거짓만."""
    if isinstance(value, bool | str):
        return value
    if isinstance(value, int | float):
        return value
    if isinstance(value, Mapping):
        return {str(key): _plain(item, f"{where}.{key}") for key, item in value.items()}
    if isinstance(value, tuple | list):
        return [_plain(item, f"{where}[]") for item in value]
    raise TypeError(f"{where}: 뽑을 수 없는 값 꼴 {type(value).__name__}")


def tip_values() -> dict[str, str]:
    """풍선 값 — 지금 앱 `tip_delay` 의 앱 전체 지연(밀리초 글). CSS 이름은 지금 앱
    `TIP_DELAY_VARIABLE` 과 같다(`--capa-tip-delay` — `tests/test_web_tip_delay.py` 가 맞댄다)."""
    from capa_simulation.components import tip_delay

    return {"tipDelay": f"{tip_delay.TIP_DELAY_MS}ms"}


def row_step_values() -> dict[str, int]:
    """표 줄 높이 단계 셋 — React 판 토큰 이름 모듈(`api/react_tokens`)의 단계 차례 그대로."""
    from capa_simulation.api import react_tokens

    steps = react_tokens.row_steps()
    return {name: steps[name] for name in react_tokens.ROW_STEP_NAMES}


def collect() -> dict[str, Any]:
    """두 원천에서 뽑은 원값 한 벌(`tokens.json` 의 몸통)."""
    from capa_simulation.design import tokens

    palettes = {
        mode: {
            name: _plain(tokens._PALETTES[mode][name], name)
            for name in sorted(tokens._PALETTES[mode])
        }
        for mode in ("light", "dark")
    }
    constants = {name: _plain(getattr(tokens, name), name) for name in sorted(EXPORTED_CONSTANTS)}
    streamlit = theme_tables(read_theme_config(CONFIG_FILE.read_text(encoding="utf-8")))
    badge_ink = {
        mode: {
            slot: shift_lightness(str(streamlit[mode][f"{slot}Color"]), BADGE_SHIFT[mode])
            for slot in BADGE_SLOTS
        }
        for mode in ("light", "dark")
    }
    sidebar_of = {"light": "sidebar", "dark": "darkSidebar"}
    button_surface = {
        mode: {
            "main": shift_lightness(
                str(streamlit[mode]["backgroundColor"]), BUTTON_SURFACE_SHIFT["main"]
            ),
            "sidebar": shift_lightness(
                str(streamlit[sidebar_of[mode]]["backgroundColor"]),
                BUTTON_SURFACE_SHIFT["sidebar"],
            ),
        }
        for mode in ("light", "dark")
    }
    return {
        "palettes": palettes,
        "constants": constants,
        "streamlit": {slot: streamlit[slot] for _path, slot, _prefix in THEME_TABLES},
        "badgeInk": badge_ink,
        "buttonSurface": button_surface,
        "expanderHover": dict(EXPANDER_HOVER),
        "metricDelta": {mode: dict(values) for mode, values in METRIC_DELTA.items()},
        "dialogShadow": dict(DIALOG_SHADOW),
        # 테마 단추는 반대 테마의 옷을 입는다(지금 theme_toggle paint — 가려는 쪽 팔레트의
        # 면 · 글자).
        "themeToggle": {
            mode: {
                "fill": palettes[other]["SURFACE"],
                "ink": palettes[other]["TEXT"],
            }
            for mode, other in (("light", "dark"), ("dark", "light"))
        },
        "streamlitType": dict(STREAMLIT_TYPE),
        "streamlitSizes": dict(STREAMLIT_SIZES),
        "appType": dict(APP_TYPE),
        "tip": tip_values(),
        "rowSteps": row_step_values(),
    }


# ------------------------------------------------------------------ 이름 · 값 글


def kebab(name: str) -> str:
    """`SURFACE_PAGE` → `surface-page`, `primaryColor` → `primary-color`,
    `SPACE3D_WALL` → `space3d-wall`."""
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[0-9])(?=[A-Z][a-z])", "-", name)
    return re.sub(r"[^a-z0-9]+", "-", spaced.lower()).strip("-")


def _number_text(value: int | float) -> str:
    return str(value) if isinstance(value, int) else f"{value:g}"


def _scalar_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return _number_text(value)
    return str(value)


def css_pairs(prefix: str, name: str, value: Any, unit: str = "") -> Iterator[tuple[str, str]]:
    """값 하나를 (CSS 변수 이름, 값 글) 줄로 편다."""
    base = f"--{prefix}-{kebab(name)}"
    if isinstance(value, Mapping):
        keys = [str(key) for key in value]
        ascii_keys = all(key.isascii() and kebab(key) for key in keys)
        for index, key in enumerate(keys):
            suffix = kebab(key) if ascii_keys else str(index)
            yield from css_pairs(prefix, f"{name}-{suffix}", value[key], unit)
        return
    if isinstance(value, list | tuple):
        for index, item in enumerate(value):
            yield from css_pairs(prefix, f"{name}-{index}", item, unit)
        return
    text = _scalar_text(value)
    if unit and isinstance(value, int | float) and not isinstance(value, bool):
        text += unit
    yield base, text


def _constant_unit(name: str) -> str:
    if name.endswith("_PX"):
        return "px"
    if name.endswith("_REM"):
        return "rem"
    return ""


def _block(selector: str, pairs: Sequence[tuple[str, str]]) -> str:
    body = "".join(f"  {name}: {value};\n" for name, value in pairs)
    return f"{selector} {{\n{body}}}\n"


def _theme_pairs(prefix: str, table: Mapping[str, Any]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for key in sorted(table):
        unit = "px" if key in CONFIG_PX_KEYS else ""
        pairs.extend(css_pairs(prefix, key, table[key], unit))
    return pairs


def css_sections(payload: Mapping[str, Any]) -> dict[str, list[tuple[str, str]]]:
    """CSS 세 묶음 — 상수 · 밝게 · 어둡게."""
    constants: list[tuple[str, str]] = []
    for name, value in payload["constants"].items():
        unit = _constant_unit(name)
        stem = name.removesuffix(f"_{unit.upper()}") if unit else name
        constants.extend(css_pairs("capa", stem, value, unit))
    for name, value in payload["streamlitType"].items():
        constants.extend(css_pairs("st", name, value))
    for name, value in payload["streamlitSizes"].items():
        constants.extend(css_pairs("st", name, value))
    for name, value in payload["appType"].items():
        constants.extend(css_pairs("capa-type", name, value))
    for name, value in payload["tip"].items():
        constants.extend(css_pairs("capa", name, value))
    for name, value in payload["rowSteps"].items():
        constants.extend(css_pairs("capa-row-step", name, value, "px"))
    modes: dict[str, list[tuple[str, str]]] = {}
    for mode, sidebar in (("light", "sidebar"), ("dark", "darkSidebar")):
        pairs: list[tuple[str, str]] = []
        for name, value in payload["palettes"][mode].items():
            pairs.extend(css_pairs("capa", name, value))
        pairs.extend(_theme_pairs("st", payload["streamlit"][mode]))
        pairs.extend(_theme_pairs("st-sidebar", payload["streamlit"][sidebar]))
        for slot, ink in payload["badgeInk"][mode].items():
            pairs.append((f"--st-{slot}-text-color", ink))
        surface = payload["buttonSurface"][mode]
        pairs.append(("--st-button-background-color", surface["main"]))
        pairs.append(("--st-sidebar-button-background-color", surface["sidebar"]))
        pairs.append(("--st-expander-hover-background-color", payload["expanderHover"][mode]))
        pairs.append(("--st-metric-delta-background-color", payload["metricDelta"][mode]["fill"]))
        pairs.append(("--st-metric-delta-color", payload["metricDelta"][mode]["ink"]))
        pairs.append(("--st-dialog-shadow", payload["dialogShadow"][mode]))
        pairs.append(("--capa-theme-toggle-fill", payload["themeToggle"][mode]["fill"]))
        pairs.append(("--capa-theme-toggle-ink", payload["themeToggle"][mode]["ink"]))
        modes[mode] = pairs
    return {"constants": constants, "light": modes["light"], "dark": modes["dark"]}


def digest(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def render() -> dict[str, str]:
    """생성물 세 파일의 글(파일 이름 → 글). 같은 원천이면 같은 바이트다."""
    payload = collect()
    mark = digest(payload)
    head = f"생성물 — 손대지 않음 · 짓는 곳 {GENERATOR} · 값 지문 {mark}"
    sections = css_sections(payload)
    css = (
        f"/* {head} */\n"
        + _block(":root", sections["constants"])
        + _block(':root,\n:root[data-theme="light"]', sections["light"])
        + _block(':root[data-theme="dark"]', sections["dark"])
    )
    body = json.dumps(payload, ensure_ascii=False, indent=2)
    ts = (
        f"// {head}\n"
        f"export const TOKENS = {body} as const\n\n"
        "export type ThemeMode = keyof typeof TOKENS.palettes\n"
        "export type PaletteName = keyof typeof TOKENS.palettes.light\n"
        "export type ConstantName = keyof typeof TOKENS.constants\n"
    )
    document = {"_generated": head, **payload}
    return {
        "tokens.css": css,
        "tokens.ts": ts,
        "tokens.json": json.dumps(document, ensure_ascii=False, indent=2) + "\n",
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="새 화면용 토큰 생성물을 쓰거나 검사한다.")
    parser.add_argument("--check", action="store_true", help="쓰지 않고 다르면 실패한다")
    args = parser.parse_args(argv)
    outputs = render()
    stale = [
        name
        for name, text in outputs.items()
        if not (OUT_DIR / name).is_file() or (OUT_DIR / name).read_text(encoding="utf-8") != text
    ]
    if args.check:
        if stale:
            print("토큰 생성물이 원천과 다릅니다 — 돌려서 함께 커밋합니다: " + ", ".join(stale))
            return 1
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in outputs.items():
        (OUT_DIR / name).write_text(text, encoding="utf-8", newline="\n")
    place = OUT_DIR.relative_to(PROJECT_ROOT).as_posix()
    print(f"{place}: {', '.join(outputs)} (바뀜 {len(stale)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
