# Purpose: 새 화면 토큰 생성물이 파이썬 토큰 · 테마 설정과 같은지를 Node 없이 지킨다.

"""토큰 어긋남 그물(결정 5 — 사전 작업 5).

생성물(`frontend/src/tokens/gen/`)을 메모리에서 다시 뽑아 커밋된 바이트와 견준다. 파이썬만으로
돌아 Node 가 없는 사내 관문에서도 선다. 뽑기가 원천의 무엇도 조용히 놓치지 않는지(테마 네 표 ·
참 거짓 값 · 상수 목록)도 여기서 본다 — 시제품 뽑기는 어두운 사이드바 다섯 값과 참 거짓 값 셋을
말없이 버렸다.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_design_tokens as export  # noqa: E402

from capa_simulation.design import tokens  # noqa: E402

_CSS_DECLARATION = re.compile(r"^\s*(--[A-Za-z0-9-]+):\s*(.*);$")


def _declarations(css: str) -> list[tuple[str, str]]:
    return [
        (matched.group(1), matched.group(2))
        for line in css.splitlines()
        if (matched := _CSS_DECLARATION.match(line))
    ]


def _blocks(css: str) -> dict[str, list[str]]:
    """선택자 → 그 안의 변수 이름(차례 그대로)."""
    blocks: dict[str, list[str]] = {}
    selector: list[str] = []
    current: list[str] | None = None
    for line in css.splitlines():
        if line.endswith("{"):
            selector.append(line[:-1].strip())
            current = blocks.setdefault(" ".join(selector), [])
            continue
        if line.endswith(","):
            selector.append(line.strip())
            continue
        if line == "}":
            selector, current = [], None
            continue
        matched = _CSS_DECLARATION.match(line)
        if matched and current is not None:
            current.append(matched.group(1))
    return blocks


def test_the_generated_files_are_the_generators_output() -> None:
    """파이썬 값을 고치고 생성물을 안 고치면 여기서 빨강이다(뽑기 스크립트를 돌려 함께 커밋)."""
    outputs = export.render()
    stale = [
        name
        for name, text in outputs.items()
        if (export.OUT_DIR / name).read_text(encoding="utf-8") != text
    ]

    assert not stale, (
        f"토큰 생성물이 원천과 다릅니다: {stale} — `{export.GENERATOR}` 를 돌려 함께 커밋합니다."
    )
    assert export.main(["--check"]) == 0


def test_the_generated_files_are_lf_and_utf8() -> None:
    for name in export.render():
        raw = (export.OUT_DIR / name).read_bytes()
        assert b"\r" not in raw, name
        raw.decode("utf-8")


def test_every_module_constant_is_either_exported_or_skipped_on_purpose() -> None:
    """새 대문자 상수는 뽑을지 뺄지 정해야 지나간다(`dir()` 로 고르면 import 한 이름이 섞인다)."""
    found = set(export.module_constant_names(export.TOKENS_SOURCE.read_text(encoding="utf-8")))
    declared = set(export.EXPORTED_CONSTANTS) | set(export.SKIPPED_CONSTANTS)

    assert not found - declared, f"목록에 없는 상수: {sorted(found - declared)}"
    assert not declared - found, f"tokens.py 에 없는 상수: {sorted(declared - found)}"
    assert not set(export.EXPORTED_CONSTANTS) & set(export.SKIPPED_CONSTANTS)
    assert "TYPE_CHECKING" not in found


def test_both_palettes_reach_the_css_with_the_same_names() -> None:
    blocks = _blocks(export.render()["tokens.css"])
    light = [
        name for name in blocks[':root, :root[data-theme="light"]'] if name.startswith("--capa-")
    ]
    dark = [name for name in blocks[':root[data-theme="dark"]'] if name.startswith("--capa-")]

    assert light == dark
    for mode in ("light", "dark"):
        for name in tokens._PALETTES[mode]:
            assert any(item.startswith(f"--capa-{export.kebab(name)}") for item in light), name


def test_the_expander_hover_is_the_measured_value_in_both_themes() -> None:
    # 펼침 상자 머리 마우스 올림 바탕은 Streamlit 이 테마에서 짓는 값(설정에 없음) — 잰 값 두 벌이
    # 밝게 · 어둡게 칸에 같은 이름으로 선다.
    css = export.render()["tokens.css"]
    light = css.split(':root[data-theme="dark"]')[0]
    dark = css.split(':root[data-theme="dark"]')[1]

    assert export.EXPANDER_HOVER == {
        "light": "rgba(150, 176, 202, 0.15)",
        "dark": "rgba(172, 172, 185, 0.15)",
    }
    assert "--st-expander-hover-background-color: rgba(150, 176, 202, 0.15);" in light
    assert "--st-expander-hover-background-color: rgba(172, 172, 185, 0.15);" in dark


def test_the_metric_delta_pill_is_the_measured_gray_slot_in_both_themes() -> None:
    # 지표 카드 회색 줄 알약은 회색 슬롯(grayColor)의 10% · 20% 바탕과 명도 ∓15% 글자 — 잰 값이 그
    # 셈과 1 안쪽(color2k 반올림)이다.
    css = export.render()["tokens.css"]
    light, dark = css.split(':root[data-theme="dark"]')
    theme = export.collect()["streamlit"]
    gray = {mode: str(theme[mode]["grayColor"]) for mode in ("light", "dark")}

    for mode, block in (("light", light), ("dark", dark)):
        values = export.METRIC_DELTA[mode]
        assert f"--st-metric-delta-background-color: {values['fill']};" in block
        assert f"--st-metric-delta-color: {values['ink']};" in block
        red, green, blue = (int(gray[mode][i : i + 2], 16) for i in (1, 3, 5))
        alpha = {"light": 0.1, "dark": 0.2}[mode]
        assert values["fill"] == f"rgba({red}, {green}, {blue}, {alpha})"
        shifted = export.shift_lightness(gray[mode], export.BADGE_SHIFT[mode])
        measured = [int(part) for part in values["ink"][4:-1].split(",")]
        expected = [int(shifted[i : i + 2], 16) for i in (1, 3, 5)]
        assert all(abs(a - b) <= 1 for a, b in zip(measured, expected, strict=True))


def test_the_dialog_shadow_is_the_measured_value_in_both_themes() -> None:
    # st.dialog 그림자는 Streamlit 이 테마에서 짓는 값(설정에 없음) — 잰 값 두 벌(밝게 검정 16% ·
    # 어둡게 70%)이 같은 이름으로 선다.
    light, dark = export.render()["tokens.css"].split(':root[data-theme="dark"]')

    assert "--st-dialog-shadow: 0 4px 16px rgba(0, 0, 0, 0.16);" in light
    assert "--st-dialog-shadow: 0 4px 16px rgba(0, 0, 0, 0.7);" in dark


def test_every_theme_value_in_the_four_tables_is_declared() -> None:
    """설정의 테마 네 표 값(참 거짓 · 배열 포함)이 하나도 빠지지 않고 CSS 변수가 된다."""
    config = export.read_theme_config(export.CONFIG_FILE.read_text(encoding="utf-8"))
    tables = export.theme_tables(config)
    css = export.render()["tokens.css"]
    names = {name for name, _value in _declarations(css)}

    for _path, slot, prefix in export.THEME_TABLES:
        assert tables[slot], f"{slot} 표가 비었습니다"
        for key, value in tables[slot].items():
            expected = [name for name, _ in export.css_pairs(prefix, key, value)]
            assert expected and set(expected) <= names, (slot, key)
    booleans = [key for key, value in tables["light"].items() if isinstance(value, bool)]
    assert booleans, "참 거짓 값이 설정에 없습니다 — 이 시험의 전제가 바뀌었습니다"
    assert set(tables["darkSidebar"]) - {"headingFontWeights", "baseRadius"}


def test_the_dark_block_overrides_the_dark_sidebar_values() -> None:
    blocks = _blocks(export.render()["tokens.css"])
    dark = blocks[':root[data-theme="dark"]']
    config = export.read_theme_config(export.CONFIG_FILE.read_text(encoding="utf-8"))

    for key in config["theme"]["dark"]["sidebar"]:
        assert f"--st-sidebar-{export.kebab(key)}" in dark, key


def test_css_variable_names_are_unique_ascii_per_block() -> None:
    for selector, names in _blocks(export.render()["tokens.css"]).items():
        assert len(names) == len(set(names)), selector
        assert all(name.isascii() for name in names), selector


def test_badge_ink_follows_the_streamlit_lightness_shift() -> None:
    """글자색 셈이 브라우저 실측(E2E 2026-10-26 — 밝은 테마 배지 글자)과 채널마다 1 안이다."""
    for color, measured in (("#0B5A54", "#031715"), ("#1D4ED8", "#143694")):
        shifted = export.shift_lightness(color, export.BADGE_SHIFT["light"])
        assert all(
            abs(int(shifted[i : i + 2], 16) - int(measured[i : i + 2], 16)) <= 1 for i in (1, 3, 5)
        ), (color, shifted, measured)
    declared = dict(_declarations(export.render()["tokens.css"]))
    for slot in export.BADGE_SLOTS:
        assert f"--st-{slot}-text-color" in declared


def test_unit_suffixed_constants_carry_their_unit() -> None:
    declared = dict(_declarations(export.render()["tokens.css"]))

    assert declared["--capa-table-row-height"] == f"{tokens.TABLE_ROW_HEIGHT_PX}px"
    assert declared["--capa-header-band"] == f"{tokens.HEADER_BAND_REM:g}rem"
    assert declared["--st-base-font-size"].endswith("px")


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ('[theme]\nprimaryColor = { a = "b" }\n', "모르는 값 꼴"),
        ('[theme]\nchart = [\n  "#000000",\n]\n', "한 줄에 닫히지 않은 배열"),
        ("[theme]\nwhen = 2026-12-01T00:00:00\n", "값 뒤에 남은 글"),
        ('[theme]\nprimaryColor = "#000000" extra\n', "값 뒤에 남은 글"),
        ('[theme]\nprimaryColor = "#000000"\nprimaryColor = "#FFFFFF"\n', "같은 키를 두 번"),
        ("[theme]\njust words\n", "모르는 줄"),
    ],
)
def test_the_reader_stops_on_shapes_it_does_not_know(text: str, reason: str) -> None:
    with pytest.raises(export.ThemeConfigError, match=reason):
        export.read_theme_config(text)


def test_the_reader_keeps_hashes_inside_strings_and_trailing_comments() -> None:
    parsed: dict[str, Any] = export.read_theme_config(
        '[theme]\nprimaryColor = "#0F766E" # 강조\nflag = true\nsizes = ["1px", "2px"]\n'
        '[theme.dark.sidebar]\ntextColor = "#E9E9EC"\n'
    )

    assert parsed["theme"]["primaryColor"] == "#0F766E"
    assert parsed["theme"]["flag"] is True
    assert parsed["theme"]["sizes"] == ["1px", "2px"]
    assert parsed["theme"]["dark"]["sidebar"]["textColor"] == "#E9E9EC"


def test_a_missing_theme_table_stops_the_export() -> None:
    with pytest.raises(export.ThemeConfigError, match="표가 없습니다"):
        export.theme_tables(export.read_theme_config('[theme]\nprimaryColor = "#000000"\n'))
