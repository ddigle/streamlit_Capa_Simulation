# Purpose: 새 화면 풍선 지연 · 나타남이 지금 앱 tip_delay 값과 같고 화면 CSS 가 그 값을 읽는지 본다.

"""새 화면의 풍선은 공용 풍선 부품 하나(`frontend/src/ui/Tip.tsx` · `tip.css`)가 짓는다(시험
빌드 틈 T9 — 결정 9, 개편 shell-13 이 표 부품 잠긴 단추 · 공정 타일까지 모음).

값은 지금 앱 `components/tip_delay.py` 와 같아야 한다 — 마우스 지연(`TIP_DELAY_MS`), 누른 초점이
그만큼 이르게 뜨는 몫(`STREAMLIT_TIP_OPEN_MS` — 지금 Streamlit 도움말 풍선이 초점으로 열면
0.8초 · 키보드 초점은 개편 kbd-tip (가)로 곧바로), 나타남(`TIP_KEYFRAMES` · `TIP_FADE_MS`). 새 화면
CSS 에 손으로 지었던 풍선(공정 Capa 상세 · 표준 목표 · HOME 설정 · 제약 시뮬레이션)은 공용 부품을
부르고, 공정 고르기 판 타일은 공용 부품 'tile' 갈래(시계만 다름 — 마우스만 · 떼면 곧바로 닫힘)다.
브라우저에서 0.9초엔 없고 1.1초엔 있는지는 두 앱 사본으로 잰다(갈래 기록 — vitest 는 가짜 시계로
부품의 시각을 본다).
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
    assert re.search(r"import \{ Help as TipHelp(, [A-Za-z, ]+)? \} from './Tip\.tsx'", controls)
    assert "<TipHelp " in controls and "st-help-bubble" not in controls
    assert "from '../Tip.tsx'" in stlike and "<TipHelp " in stlike
    # 옛 CSS :hover 풍선 상자(곧바로 뜨던 것)는 없다.
    for path in (UI / "controls.css", UI / "stlike" / "stlike.css"):
        css = _read(path)
        assert not re.search(r"\.st-help-bubble\b|\.stl-tip\b(?!wrap)|\.stl-help-mark\b", css), (
            path.name
        )


# 화면 CSS 에 손으로 지은 풍선이 있던 자리 — 모두 공용 풍선 부품(ui/Tip.tsx — Streamlit 풍선 모습 ·
# Esc 닫힘 · 한 번에 하나 · 이어 가기)을 부른다. 공정 고르기 판 타일은 공용 부품 'tile' 갈래다
# (아래 시험).
_SCREEN_TIP_SOURCES = (
    ("process_capa_detail/Controls.tsx", "process_capa_detail/process_capa_detail.css", "pcd-tip"),
    (
        "standard_target_capa/widgets.tsx",
        "standard_target_capa/standard_target.css",
        "stc-help-bubble",
    ),
    ("home_settings/parts.tsx", "home_settings/settings.css", "hs-tip"),
    ("constraint_simulation/widgets.tsx", "constraint_simulation/constraint.css", "data-tip"),
)


@pytest.mark.parametrize(("source", "css", "old"), _SCREEN_TIP_SOURCES)
def test_screen_tooltips_are_the_shared_tip_part_not_hand_css(
    source: str, css: str, old: str
) -> None:
    name = re.compile(rf"(?<![\w-]){re.escape(old)}(?![\w-])")
    code = _read(SCREENS / source)
    assert "from '../../ui/Tip.tsx'" in code
    assert 'role="tooltip"' not in code and not name.search(code)
    sheet = _read(SCREENS / css)
    assert not name.search(sheet)
    assert tip_delay.TIP_KEYFRAMES not in sheet and tip_delay.TIP_DELAY_VARIABLE not in sheet


def test_the_process_tile_tooltip_waits_the_app_delay_in_the_shared_box() -> None:
    # 공정 고르기 판(HOME 공정 필터 포함) 타일 풍선은 공용 풍선 부품의 'tile' 갈래(앱 전체 지연을
    # 시계가 잼 — tipDelayMs)이고 상자도 공용이다 — `className` 을 주지 않아 tip.css 의 꼴 ·
    # 나타남(`TIP_KEYFRAMES` · `TIP_FADE_MS` — 첫 시험이 값을 맞댐)으로 선다.
    code = _read(UI / "kit" / "ProcessPicker.tsx")
    assert "from '../Tip.tsx'" in code and "useTip('start', { kind: 'tile' })" in code
    assert '<TipBubble tip={tip} text="">' in code
    assert "data-tip=" not in code and 'role="tooltip"' not in code
    # 판 · HOME 의 CSS 는 제 풍선 상자 · 지연 · 나타남을 짓지 않는다(글 줄바꿈만 판 몫).
    for path in (UI / "kit" / "processPicker.css", SCREENS / "home" / "home.css"):
        css = re.sub(r"/\*.*?\*/", "", _read(path), flags=re.S)
        assert not re.search(r":hover::(?:after|before)|attr\(data-tip", css), path.name
        assert tip_delay.TIP_KEYFRAMES not in css, path.name
        assert tip_delay.TIP_DELAY_VARIABLE not in css, path.name


# 따로 지은 풍선(role="tooltip" 을 제 손으로 짓는 부품)은 머리 풍선 둘만 남는다 — 편집 표 값 칸
# 머리 · 읽기 표 칸 머리(개편 shell-13 의 미룬 몫 〔F09〕 — 머리 지연 0.53초 · 공용 꼴 새 물음
# 뒤). 표 부품 잠긴 단추(GridTip) · 공정 고르기 판 타일은 공용 부품을 부른다.
_HELD_HEAD_TIPS = ("grid/view/EditGrid.tsx", "ui/DataTable.tsx")


def test_the_only_hand_built_tooltips_left_are_the_two_held_head_tips() -> None:
    src = PROJECT_ROOT / "frontend" / "src"
    built = sorted(
        path.relative_to(src).as_posix()
        for path in src.rglob("*.tsx")
        if not path.name.endswith(".test.tsx")
        and path.relative_to(src).as_posix() != "ui/Tip.tsx"
        and re.search(r"role=[\"'{]+tooltip", _read(path))
    )
    assert built == sorted(_HELD_HEAD_TIPS)
    grid_tip = _read(SCREENS / "available_equipment_status" / "GridTip.tsx")
    assert "useTip('end', { kind: 'grid' })" in grid_tip and "<TipBubble " in grid_tip
    # 손으로 지은 CSS 풍선(속성 글을 ::after 로 띄움)도 없다.
    hover = [
        path.relative_to(src).as_posix()
        for path in src.rglob("*.css")
        if "gen" not in path.parts and re.search(r"content:\s*attr\(data-tip", _read(path))
    ]
    assert hover == []


# 브라우저 title 로 뜨던 풍선 자리 — 지금 앱은 Streamlit 풍선(위젯 · 단추 · 팝오버 help=)이라 공용
# 풍선 부품으로 옮겼다(파일, 부품 함수). 그 함수 몸에 title 속성이 없고 공용 부품(TipHelp · useTip ·
# Tipped)이나 그것을 지닌 공용 단추 · 팝오버(ui/kit — 브라우저 title 을 쓰는 옛 겉은 빼고) · 공용
# 토글(ui/kit/Toggle)을 부른다.
_TITLE_TIP_PARTS = (
    ("calculation_result/controls.tsx", "HelpTip"),
    ("admin_area/parts.tsx", "Button"),
    ("admin_area/parts.tsx", "LinkButton"),
    ("admin_area/parts.tsx", "Help"),
    ("admin_area/parts.tsx", "Popover"),
    ("space_status/widgets.tsx", "Help"),
    ("space_status/widgets.tsx", "StPopover"),
    ("required_shortening/parts.tsx", "Help"),
    ("required_shortening/parts.tsx", "WeeksToggle"),
    ("required_shortening/parts.tsx", "Popover"),
    ("required_shortening/index.tsx", "SettingsBox"),
    ("available_equipment_status/controls.tsx", "SettingsBox"),
    ("home/HomeSidebar.tsx", "Toggle"),
)


def _function_body(code: str, name: str) -> str:
    match = re.search(rf"^(?:export )?function {name}\(", code, re.M)
    assert match is not None, name
    end = code.index("\n}\n", match.start())
    return code[match.start() : end]


@pytest.mark.parametrize(("source", "part"), _TITLE_TIP_PARTS)
def test_title_tooltips_are_the_shared_tip_part(source: str, part: str) -> None:
    body = _function_body(_read(SCREENS / source), part)
    assert not re.search(r"\stitle=\{", body), f"{source} {part}"
    # 공용 단추 · 팝오버의 옛 겉 — 겉 표의 풍선 길이 공용 풍선(브라우저 title 이 아님)이다.
    look = re.search(r'<Kit(Button|Popover) look="(\w+)"', body)
    if look is not None:
        kit = _read(SCREENS.parent / "ui" / "kit" / f"{look[1]}.tsx")
        skin = kit[kit.index(f"\n  {look[2]}: {{") :]
        skin = skin[: skin.index("\n  },\n")]
        assert "useTip('center')" in kit and "<TipBubble tip={tip}" in kit
        assert re.search(r"\btip: '(self|wrap|held|open)'", skin), f"{source} {part} {look[2]}"
        return
    if "<KitToggle " in body:
        # 공용 토글은 옛 겉 모두 풍선 글을 ⓘ(공용 풍선 부품)로만 연다.
        toggle = _read(SCREENS.parent / "ui" / "kit" / "Toggle.tsx")
        assert "import { Help } from '../Tip.tsx'" in toggle and " title=" not in toggle
        assert toggle.count("<Help text={props.help}") == 2, "감싼 겉 · 단추 겉 두 길 모두 ⓘ"
        return
    assert re.search(r"\b(TipHelp|useTip|Tipped|TipBubble)\b", body), f"{source} {part}"


def test_the_equipment_master_head_help_is_the_shared_tip_part() -> None:
    code = _read(SCREENS / "available_equipment_status" / "Master.tsx")
    head = code[code.index('data-testid="equipment_master_head_help"') - 200 :]
    head = head[: head.index("</span>") + 7]
    assert "title=" not in head and "<TipHelp " in head
