# Purpose: 새 화면 「다시 읽는 동안 흐림」 이 지금 앱 낡음 흐림과 같고 스피너가 없는지 지킨다.

"""다시 읽는 동안 흐림 그물(React 시험 빌드 T4 — 결정 9 「지금 앱과 같은 모습 · 동작」).

새 화면의 흐림 꼴이 지금 앱 낡음 흐림(STALE_DIM_DELAY · Streamlit 낡음 불투명도)과 같고, 화면이
읽는 동안 아이콘 스피너로 돌아가지 않는지를 Node 없이 지킨다. 지금 앱은 회차가 도는 동안
Streamlit 이 아직 다시 그리지 않은 요소를 낡음 불투명도로 흐리고, 앱 규칙
(`components/sidebar_style.py` STALE_DIM_DELAY)이 그 흐림을 늦춰 짧은 회차는 흐리지 않는다. 새
화면은 그 두 값을 `frontend/src/styles/screens.css` 한 규칙으로 옮겼다 — 어느 한쪽 값만 바뀌면
여기서 걸린다.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import streamlit

from capa_simulation.components.sidebar_style import STALE_DIM_DELAY

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "frontend" / "src"
SCREENS_CSS = SRC / "styles" / "screens.css"


def _rule(selector: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", SCREENS_CSS.read_text(encoding="utf-8"), flags=re.S)
    for head, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        if " ".join(head.split()) == selector:
            return " ".join(body.split())
    return ""


def _streamlit_stale_opacity() -> str | None:
    """설치된 Streamlit 프런트 묶음의 테마 낡음 불투명도(`stale:.33` 꼴) — 찾지 못하면 None."""
    static = Path(streamlit.__file__).parent / "static" / "static" / "js"
    for path in sorted(static.glob("*.js")):
        matched = re.search(
            r"\bstale:(0?\.\d+)\b", path.read_text(encoding="utf-8", errors="ignore")
        )
        if matched:
            return matched.group(1)
    return None


def _keyframes(name: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", SCREENS_CSS.read_text(encoding="utf-8"), flags=re.S)
    matched = re.search(rf"@keyframes\s+{re.escape(name)}\s*\{{(.*?)\}}\s*\}}", text, flags=re.S)
    return " ".join(matched.group(1).split()) if matched else ""


def test_the_dim_waits_as_long_as_the_current_app_and_comes_back_at_once() -> None:
    # 0s 길이 · STALE_DIM_DELAY 기다림 · forwards — 기다림 동안은 그대로, 그 뒤 곧바로 낡음
    # 불투명도. 표지가 떨어지면 애니메이션이 걷혀 곧바로 돌아온다(바탕 규칙 없음).
    body = _rule("[data-stale='true']")
    assert body == f"animation: capa-stale-dim 0s linear {STALE_DIM_DELAY} forwards;"
    assert _rule("[data-stale]") == ""


def test_the_dim_is_the_streamlit_stale_opacity() -> None:
    stale = _streamlit_stale_opacity()
    if stale is None:
        pytest.skip("설치된 Streamlit 묶음에서 낡음 불투명도를 찾지 못함 — 판올림 뒤 다시 본다")
    assert float(stale) == pytest.approx(0.33)
    assert "to { opacity: 0.33;" in _keyframes("capa-stale-dim")


def _streamlit_block_stale_timing() -> str | None:
    """설치된 Streamlit 묶음에서 묶음 머리(탭 줄 · 펼침 머리)의 낡음 흐림 시간(`1s ease-in 0.5s`
    꼴) — 못 찾으면 None."""
    static = Path(streamlit.__file__).parent / "static" / "static" / "js"
    for path in sorted(static.glob("*.js")):
        matched = re.search(
            r"=`([^`]+)`,\w+=\{opacity:\w+\.stale,transition:`opacity \$\{\w+\}`\}",
            path.read_text(encoding="utf-8", errors="ignore"),
        )
        if matched:
            return matched.group(1)
    return None


def test_group_heads_dim_slowly_like_the_streamlit_default() -> None:
    # 지금 앱 탭 줄 · 펼침 머리는 data-stale 속성 없이 Streamlit 기본 흐림(앱 규칙
    # STALE_DIM_DELAY 밖)으로 천천히 흐린다 — 새 앱 머리 표지(data-stale-slow · parts 머리)는
    # 그 시간 그대로다.
    timing = _streamlit_block_stale_timing()
    if timing is None:
        pytest.skip("설치된 Streamlit 묶음에서 묶음 머리 흐림 시간을 찾지 못함 — 판올림 뒤 다시")
    assert timing == "1s ease-in 0.5s"
    slow = f"animation: capa-stale-dim-slow {timing} forwards;"
    assert _rule("[data-stale-slow='true']") == slow
    assert "to { opacity: 0.33;" in _keyframes("capa-stale-dim-slow")
    heads = (
        "[data-stale='parts'] > .capa-stale-split > .capa-stale-head,"
        " [data-stale='parts'] > .capa-stale-split > .capa-stale-split > .capa-stale-head"
    )
    assert _rule(heads) == slow
    # 머리 밖 맏칸은 지금 앱 낡음 흐림 그대로(0.3초 뒤 곧바로), 겹친 표지는 한 번만.
    eldest = "[data-stale='parts'] > :not(.capa-stale-split):not(.capa-stale-keep):not(dialog)"
    assert _rule(eldest) == f"animation: capa-stale-dim 0s linear {STALE_DIM_DELAY} forwards;"
    nested = "[data-stale='parts'] > :not(.capa-stale-keep) [data-stale='true']"
    assert _rule(nested) == "opacity: 1 !important;"


def test_a_dim_inside_a_dim_is_not_dimmed_twice() -> None:
    # 애니메이션 값을 덮는 것은 !important 뿐이다 — 안쪽 시계는 그대로 돈다.
    assert _rule("[data-stale='true'] [data-stale='true']") == "opacity: 1 !important;"


def test_screens_do_not_spin_an_icon_while_they_read() -> None:
    # 읽는 동안 화면 칸에 아이콘 스피너(progress_activity)를 세우지 않는다 — 앞 내용은 흐리고, 처음
    # 읽기는 빈 자리다. 단추 안 「누르는 중」 표지(지금 st.button 의 진행 꼴)는 읽기 표지가 아니라
    # 둔다.
    allowed = {
        "screens/home_settings/parts.tsx",  # 저장 단추 누르는 중
    }
    found = {
        path.relative_to(SRC).as_posix()
        for path in (SRC / "screens").rglob("*.tsx")
        if not path.name.endswith(".test.tsx")
        and "progress_activity" in path.read_text(encoding="utf-8")
    }
    assert found <= allowed, sorted(found - allowed)


# 다시 읽는 동안 앞 내용을 흐리는 화면(T4) — 갈래를 합칠 때 표지가 빠지면 여기서 걸린다.
STALE_SCREENS = (
    "screens/calculation_result/index.tsx",
    "screens/process_capa_detail/index.tsx",
    "screens/standard_target_capa/index.tsx",
    "screens/static_capa/index.tsx",
    "screens/home/index.tsx",
    "screens/available_equipment_status/Summary.tsx",
    "screens/available_equipment_status/Gap.tsx",
    "screens/required_shortening/qual.tsx",
    "screens/required_shortening/index.tsx",
    "screens/constraint_simulation/index.tsx",
    "screens/reference_data/index.tsx",
    "screens/load_conversion/ConversionTab.tsx",
    "screens/load_conversion/GridTab.tsx",
    "screens/voc/index.tsx",
)


def test_screens_that_read_again_carry_the_dim_mark() -> None:
    missing = [
        name
        for name in STALE_SCREENS
        if "data-stale={staleMark(" not in (SRC / name).read_text(encoding="utf-8")
    ]
    assert missing == []
