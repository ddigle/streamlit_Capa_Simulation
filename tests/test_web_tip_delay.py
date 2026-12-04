# Purpose: 새 화면 풍선 지연 · 나타남이 지금 앱 tip_delay 값과 같고 화면 CSS 가 그 값을 읽는지 본다.

"""새 화면의 풍선은 공용 풍선 부품 하나(`frontend/src/ui/Tip.tsx` · `tip.css`)가 짓는다(시험
빌드 틈 T9 — 결정 9).

값은 지금 앱 `components/tip_delay.py` 와 같아야 한다 — 마우스 지연(`TIP_DELAY_MS`), 초점이
그만큼 이르게 뜨는 몫(`STREAMLIT_TIP_OPEN_MS` — 지금 Streamlit 도움말 풍선이 초점으로 열면
0.8초), 나타남(`TIP_KEYFRAMES` · `TIP_FADE_MS`). 새 화면 CSS 에 손으로 지은 풍선(공정 Capa
상세 · 표준 목표 · HOME 설정 · 제약 시뮬레이션 · HOME 공정 단추)도 같은 사용자 정의 속성과
애니메이션을 읽는다. 브라우저에서 0.9초엔 없고 1.1초엔 있는지는 두 앱 사본으로 잰다(갈래 기록 —
vitest 는 가짜 시계로 부품의 시각을 본다).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from capa_simulation.components import tip_delay

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UI = PROJECT_ROOT / "frontend" / "src" / "ui"
SCREENS = PROJECT_ROOT / "frontend" / "src" / "screens"
DELAY = tip_delay.TIP_DELAY_MS


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_the_root_value_is_the_generated_token_and_the_keyframes_are_the_app_values() -> None:
    # 지연 값은 토큰 생성물 한 곳(`scripts/export_design_tokens.py` 가 tip_delay 에서 뽑음)에만
    # 선다 — 손으로 적은 값(tip.css · 화면 CSS)은 없다.
    tokens = _read(PROJECT_ROOT / "frontend" / "src" / "tokens" / "gen" / "tokens.css")
    assert f"  {tip_delay.TIP_DELAY_VARIABLE}: {DELAY}ms;\n" in tokens
    assert tokens.count(f"{tip_delay.TIP_DELAY_VARIABLE}:") == 1
    hand = [
        path.name
        for path in (PROJECT_ROOT / "frontend" / "src").rglob("*.css")
        if "gen" not in path.parts and f"{tip_delay.TIP_DELAY_VARIABLE}:" in _read(path)
    ]
    assert hand == []
    css = _read(UI / "tip.css")
    keyframes = re.search(r"@keyframes (\S+) \{(.*?)\n\}", css, re.S)
    assert keyframes is not None
    assert keyframes.group(1) == tip_delay.TIP_KEYFRAMES
    # 기다리는 동안 보이지 않게 — 투명만이 아니라 visibility 도 바꾼다.
    assert "visibility: hidden" in keyframes.group(2) and "visibility: visible" in keyframes.group(
        2
    )
    assert f"animation: {tip_delay.TIP_KEYFRAMES} {tip_delay.TIP_FADE_MS}ms ease-in both;" in css


def test_the_part_falls_back_to_the_same_delay_and_opens_focus_earlier_by_the_streamlit_lead() -> (
    None
):
    source = _read(UI / "Tip.tsx")
    assert f"export const TIP_DELAY_FALLBACK_MS = {DELAY}\n" in source
    assert f"export const TIP_FOCUS_LEAD_MS = {tip_delay.STREAMLIT_TIP_OPEN_MS}\n" in source
    assert f"const TIP_VARIABLE = '{tip_delay.TIP_DELAY_VARIABLE}'" in source


def test_the_two_old_tooltip_parts_are_callers_of_the_one_part() -> None:
    controls = _read(UI / "controls.tsx")
    stlike = _read(UI / "stlike" / "stlike.tsx")
    assert "import { Help as TipHelp } from './Tip.tsx'" in controls
    assert "<TipHelp " in controls and "st-help-bubble" not in controls
    assert "from '../Tip.tsx'" in stlike and "<TipHelp " in stlike
    # 옛 CSS :hover 풍선 상자(곧바로 뜨던 것)는 없다.
    for path in (UI / "controls.css", UI / "stlike" / "stlike.css"):
        css = _read(path)
        assert not re.search(r"\.st-help-bubble\b|\.stl-tip\b(?!wrap)|\.stl-help-mark\b", css), (
            path.name
        )


_SCREEN_TIPS = (
    (
        "process_capa_detail/process_capa_detail.css",
        ".pcd-help:hover .pcd-tip {",
        ".pcd-help:focus-within .pcd-tip {",
    ),
    (
        "standard_target_capa/standard_target.css",
        ".stc-reason:hover .stc-help-bubble {",
        ".stc-reason:focus-within .stc-help-bubble {",
    ),
    (
        "home_settings/settings.css",
        ".hs-tipped:hover .hs-tip {",
        ".hs-tipped:focus-within .hs-tip {",
    ),
    (
        "constraint_simulation/constraint.css",
        ".cs-segment[data-tip]:hover::after {",
        ".cs-segment[data-tip]:focus-visible::after {",
    ),
)


def _rule(css: str, head: str) -> str:
    """머리 줄이 `head` 인 마지막 규칙의 몸 — 같은 고르개가 앞의 「보임」 규칙 묶음에도
    끼어 있다."""
    start = css.rindex("\n" + head) + 1
    return css[start : css.index("}", start)]


@pytest.mark.parametrize(("name", "mouse_head", "focus_head"), _SCREEN_TIPS)
def test_screen_tooltips_wait_the_app_delay_for_the_mouse_and_less_the_lead_for_focus(
    name: str, mouse_head: str, focus_head: str
) -> None:
    css = _read(SCREENS / name)
    fade = f"{tip_delay.TIP_KEYFRAMES} {tip_delay.TIP_FADE_MS}ms ease-in"
    assert f"animation: {fade} var({tip_delay.TIP_DELAY_VARIABLE}, {DELAY}ms) both;" in _rule(
        css, mouse_head
    )
    lead = tip_delay.STREAMLIT_TIP_OPEN_MS
    focus_delay = f"calc(var({tip_delay.TIP_DELAY_VARIABLE}, {DELAY}ms) - {lead}ms)"
    assert f"animation: {fade} {focus_delay} both;" in _rule(css, focus_head)
    # 마우스 규칙이 초점 규칙보다 앞 — 둘 다 걸리면(올린 채 초점) 초점 시각이 이긴다.
    assert css.rindex("\n" + mouse_head) < css.rindex("\n" + focus_head)


def test_the_home_process_tile_tooltip_waits_the_app_delay() -> None:
    css = _read(SCREENS / "home" / "home.css")
    rule = _rule(css, ".capa-home-tile:hover::after {")
    fade = f"{tip_delay.TIP_KEYFRAMES} {tip_delay.TIP_FADE_MS}ms ease-in"
    assert f"animation: {fade} var({tip_delay.TIP_DELAY_VARIABLE}, {DELAY}ms) both;" in rule
