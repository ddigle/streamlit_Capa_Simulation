# Purpose: 입장 화면 등록 내용(틀·스타일·부분 글꼴)·같은 페이로드·Summary·사이드바 라벨을 검증한다.

from __future__ import annotations

import base64
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import pytest
import streamlit as st
from js_runner import run_js_json

import capa_simulation.components.intro_overlay as intro_overlay
from capa_simulation.auth import grades
from capa_simulation.components.home_rendering import HOME_LOADING_STAGES
from capa_simulation.design import tokens
from capa_simulation.settings import APP_LABEL, APP_NAME, APP_SUBTITLE

ASSETS = intro_overlay._ASSETS
# 시험 자리에 두는 영상 파일의 바이트(`_demo_videos`).
_DEMO_MP4 = b"\x00\x00\x00\x18ftypmp42"


def _url(path: Path) -> str:
    """정적 서빙 주소 — 파일이 있으면 내용 지문(sha256 앞 8자)이 붙는다."""
    url = f"app/static/intro/{path.name}"
    if not path.is_file():
        return url
    return f"{url}?v={hashlib.sha256(path.read_bytes()).hexdigest()[:8]}"


def _demo_url(name: str) -> str:
    """시험 자리에 둔 영상 한 판의 주소."""
    return f"app/static/intro/{name}.mp4?v={hashlib.sha256(_DEMO_MP4).hexdigest()[:8]}"


# 커버 바탕 영상 목록 — 파일이 다 있을 때 입장 화면이 처음 뜰 때의 값에 싣는 것
# (`intro_overlay.intro_videos`). 첫 장면 그림은 저장소 그림 그대로다.
_VIDEO_NAMES = (
    "capa-launch",
    "capa-fable-dusk",
    "capa-fable-night",
    "capa-pixel",
    "capa-chip",
    "capa-contour",
    "capa-dots",
    "capa-topo",
)
_VIDEO_LIST = [
    {
        "video": _demo_url(name),
        "poster": _url(intro_overlay.INTRO_VIDEO_DIR / f"{name}-poster.jpg"),
        "until": until,
        "look": look,
        "start": start,
    }
    for name, until, look, start in zip(
        _VIDEO_NAMES,
        (34.0, 13.1, 13.0, 26.4, 0.0, 0.0, 0.0, 0.0),
        ("felt", "dusk", "night", "pixel", "chip", "contour", "dots", "topo"),
        (0.0, 8 / 30, 8 / 30, 0.0, 0.0, 0.0, 0.0, 0.0),
        strict=True,
    )
]


def _prelude_constant(js: str, name: str) -> str:
    match = re.search(rf"^const {name} = (.+);$", js, flags=re.MULTILINE)
    assert match, f"등록 JS 앞에 {name} 상수가 없습니다."
    return str(json.loads(match.group(1)))


def test_bundled_fonts_are_woff2_shipped_with_their_license() -> None:
    """사내망에는 외부 글꼴이 없다. 부분 글꼴 둘이 저장소에 있고 OFL 라이선스가 곁에 있어야 한다."""
    license_text = (ASSETS / "OFL.txt").read_text(encoding="utf-8")

    for name in ("archivo-capa.woff2", "archivo-capa-number.woff2"):
        assert (ASSETS / name).read_bytes()[:4] == b"wOF2", name
    assert "SIL Open Font License, Version 1.1" in license_text
    # 예약 글꼴 이름(Reserved Font Name)이 있으면 부분 글꼴에 원래 이름을 쓸 수 없다.
    copyright_line = license_text.splitlines()[0]
    assert "Reserved Font Name" not in copyright_line


def test_registered_js_carries_the_assets_verbatim() -> None:
    """화면 틀·스타일·글꼴은 등록 JS 앞의 상수로 실린다 — 파일과 한 글자도 달라지면 안 된다."""
    js = intro_overlay._registered_js()

    assert _prelude_constant(js, "OVERLAY_HTML") == (ASSETS / "intro.html").read_text(
        encoding="utf-8"
    )
    assert _prelude_constant(js, "OVERLAY_CSS") == (ASSETS / "intro.css").read_text(
        encoding="utf-8"
    )
    assert (
        base64.b64decode(_prelude_constant(js, "FONT_DATA"))
        == (ASSETS / "archivo-capa.woff2").read_bytes()
    )
    assert (
        base64.b64decode(_prelude_constant(js, "NUMBER_FONT_DATA"))
        == (ASSETS / "archivo-capa-number.woff2").read_bytes()
    )
    assert js.endswith((ASSETS / "intro.js").read_text(encoding="utf-8"))
    # 한 줄짜리 문자열은 Components v2 가 파일 경로로 읽는다.
    assert "\n" in js


def test_every_display_string_is_covered_by_the_font_subset() -> None:
    """부분 글꼴에 없는 글자는 조용히 본문 글꼴로 떨어진다. 타이틀은 CSS 가 대문자로 바꾼다.

    시트의 달(`26.10`)은 표시 글꼴, 차트 숫자·단위는 숫자 글꼴이다.
    """
    covered = set(intro_overlay.FONT_SUBSET_TEXT)
    shown = intro_overlay.BRAND + intro_overlay.DETAIL_LABEL + intro_overlay.SUMMARY_LABEL
    shown += intro_overlay.INTRODUCE_LABEL
    shown += "".join(line + line.upper() for line in intro_overlay.TITLE_LINES)
    shown += "0123456789."

    assert set(shown) <= covered, sorted(set(shown) - covered)
    assert set("0123456789.%K") <= set(intro_overlay.NUMBER_FONT_SUBSET_TEXT)


def test_the_button_into_the_app_reads_home() -> None:
    """앱으로 들어가는 단추 이름은 `Home` 이다(2026-12-04 사용자 결정 — 전에는 `Detail`). 입장 화면
    첫 단추 · Summary 머리 줄로 옮겨 간 단추 · 전체 화면 틀 머리 단추가 한 글자(`text.detail`)를
    쓰고, JS 가 값이 비었을 때 쓰는 글자도 같다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")

    assert intro_overlay.DETAIL_LABEL == "Home"
    assert intro_overlay._data()["text"]["detail"] == "Home"
    assert js.count('text.detail || "Home"') == 3
    assert '"Detail"' not in js


def test_title_lines_are_the_app_name_label_and_subtitle() -> None:
    """타이틀 두 줄은 앱 이름의 메인 라벨과 부제다(2026-10-17 사용자 결정). 머리 줄·사이드바
    라벨의 두 줄(`BRAND` · `BRAND_SUBTITLE`)과 같은 글자이고, 화면에는 CSS 가 대문자로 바꿔
    「S.PKG CAPA / AX MANAGEMENT」 로 보인다(2026-10-18 사용자 결정 — 표기 그대로의 소문자는 첫 로딩
    화면에 어울리지 않았다)."""
    assert (intro_overlay.BRAND, intro_overlay.BRAND_SUBTITLE) == (APP_LABEL, APP_SUBTITLE)
    assert intro_overlay.TITLE_LINES == (APP_LABEL, APP_SUBTITLE)
    assert " ".join(intro_overlay.TITLE_LINES) == APP_NAME
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    title = re.search(r"\n\.title \{([^}]*)\}", css)
    assert title and "text-transform: uppercase;" in title.group(1)


def test_title_floor_follows_the_room_left_by_the_side_padding() -> None:
    """둘째 줄 「AX MANAGEMENT」(7.39em)는 바닥 44px 에서 약 325px 다. 좌우 여백이 16px 에 멈추는
    360px 보다 좁은 창에서는 그 자리에 7.45em 이 드는 크기로 바닥이 내려가야 한 줄을 지킨다(320px
    창이면 약 39px). 바닥과 여백이 같은 변수(`--side`)를 봐야 한쪽만 바뀌지 않는다."""
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    entry = re.search(r"\n\.entry \{([^}]*)\}", css)
    title = re.search(r"\n\.title \{([^}]*)\}", css)
    assert entry is not None and title is not None
    assert "--side: clamp(16px, 4.5vw, 64px);" in entry.group(1)
    assert re.search(r"padding: [^;]* var\(--side\) [^;]*;", entry.group(1))
    floor = "min(44px, (100vw - 2 * var(--side)) / 7.45)"
    assert f"font-size: clamp({floor}, 6.6vw, 94px);" in title.group(1)


def test_steps_follow_the_order_they_actually_finish() -> None:
    """요약은 부트스트랩 뒤·페이지 앞에서 보내 HOME 막대보다 먼저 찬다. 여섯 칸은 CSS 격자와 같다.

    `reach` 는 앞에서부터 끝난 만큼 채운다 — 늦게 끝나는 단계가 앞에 서면 그 뒤가 한꺼번에 찬다.
    """
    steps = intro_overlay._steps()
    thresholds = [step["until"] for step in steps if "until" in step]

    assert len(steps) == 6
    assert "repeat(6," in (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert [step.get("signal") for step in steps] == ["boot", "summary", None, None, None, "end"]
    assert thresholds == sorted(thresholds)
    assert set(thresholds) <= {stage.percent for stage in HOME_LOADING_STAGES}
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    for signal in ("boot", "summary"):
        assert f'step.signal === "{signal}"' in js


def test_render_sends_the_hide_rule_first_and_an_unchanging_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """칸을 접는 규칙이 컴포넌트보다 먼저 가고, 페이로드는 회차마다 같다.

    같아야 Streamlit 이 큰 등록 메시지를 다시 보내지 않고 JS 도 다시 불리지 않는다.
    """
    calls: list[tuple[str, Any]] = []
    monkeypatch.setattr(st, "html", lambda body: calls.append(("html", body)))
    monkeypatch.setattr(intro_overlay, "_INTRO", lambda **kwargs: calls.append(("intro", kwargs)))

    intro_overlay.render_intro_overlay()
    intro_overlay.render_intro_overlay()

    assert [kind for kind, _ in calls] == ["html", "intro", "html", "intro"]
    hide = calls[0][1]
    assert f".st-key-{intro_overlay.INTRO_OVERLAY_KEY}" in hide
    assert "display:none" in hide
    first, second = calls[1][1], calls[3][1]
    assert first["key"] == intro_overlay.INTRO_OVERLAY_KEY
    assert json.dumps(first["data"], sort_keys=True) == json.dumps(second["data"], sort_keys=True)
    assert first["data"]["palette"] == dict(tokens.INTRO_PALETTE)
    assert first["data"]["brand"] == intro_overlay.BRAND
    assert first["data"]["subtitle"] == intro_overlay.BRAND_SUBTITLE


def test_theme_reload_is_predicted_with_the_toggle_scripts_own_rule() -> None:
    """테마 새로고침을 미리 알아채는 규칙은 theme_toggle 과 **같은 규칙 문자열**이다.

    다르면 새로고침이 올 때 인트로가 이미 돌고 있어 끊겼다가 처음부터 다시 돌거나, 오지 않을
    새로고침을 10초 기다린다. 입장 화면은 예측만 하고 아무것도 적지 않는다.
    """
    from capa_simulation.components import theme_toggle
    from capa_simulation.design.theme import THEME_QUERY_PARAM

    theme = intro_overlay._data()["theme"]
    registered = intro_overlay._registered_js()
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")

    assert theme == {"param": THEME_QUERY_PARAM, "button_id": theme_toggle.THEME_BUTTON_ID}
    assert theme_toggle.THEME_RULE_SCRIPT in registered
    assert registered.index(theme_toggle.THEME_RULE_SCRIPT) < registered.index(js)
    pending = _function_source(js, "themeReloadPending")
    assert "capaTheme.resolve(window)" in pending
    assert "state.stale" in pending and "theme.param" in pending
    # 테마 스크립트가 먼저 돌아 이미 새로고침을 걸었으면 그 표지로 안다.
    assert "window.__capaThemeReloading === true" in pending
    assert "parentWindow.__capaThemeReloading = true;" in theme_toggle._SCRIPT
    # 테마 저장 키를 따로 만들지 않고, 테마를 저장소에 쓰지 않는다. 입장 화면이 `localStorage` 에
    # 쓰는 것은 소개 영상의 「마지막으로 본 영상」(`LAST_CLIP_KEY`) 하나뿐이다.
    assert "stActiveTheme" not in js and "storage_prefix" not in js
    assert not re.search(r"capaTheme\.(sync|choose)", js)
    assert re.findall(r"localStorage\.setItem\(([^,)]+)", js) == ["LAST_CLIP_KEY"]
    assert "theme.button_id" in js


def _scene_source(js: str) -> str:
    start = js.index("function scene(port, gridOf) {")
    end = js.index("\n}\n", start)
    return js[start : end + 2]


def test_the_scene_runs_in_a_worker_with_a_main_thread_fallback() -> None:
    """움직임은 워커의 OffscreenCanvas 에서 돈다 — 첫 로딩 동안 메인 스레드가 막혀도 끊기지 않는다.

    워커·OffscreenCanvas 를 못 쓰거나 워커가 죽으면 같은 장면을 메인 스레드에서 돌린다.
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")

    assert "transferControlToOffscreen" in js
    assert "new Worker(" in js
    assert "scene.toString()" in js
    assert "runOnMain(" in js and "worker.onerror" in js
    # 덮개를 걷을 때 장면을 멈추고 워커를 닫는다.
    assert "sceneHandle.stop()" in js and "worker.terminate()" in js


def _function_source(js: str, name: str) -> str:
    start = js.index(f"function {name}(")
    end = js.index("\n}\n", start)
    return js[start : end + 2]


def test_the_scene_uses_no_name_from_outside_itself() -> None:
    """`scene()` 과 그와 함께 실어 보내는 `summaryGrid()` 는 문자열로 바뀌어 워커에서 돈다 —
    이 파일의 다른 이름을 쓰면 워커에서 죽는다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    top_level = set(re.findall(r"^(?:const|let|function|async function) (\w+)", js, re.MULTILINE))
    for name in ("scene", "summaryGrid"):
        body = _function_source(js, name)
        own = set(re.findall(r"\b(?:const|let|function) (\w+)", body))
        outside = {item for item in top_level - own - {name} if re.search(rf"\b{item}\b", body)}
        assert not outside, (name, sorted(outside))
    assert "(${scene.toString()})(self, ${summaryGrid.toString()})" in js


def test_the_scene_and_the_page_share_one_timeline() -> None:
    """원형 펼침 시각은 장면(워커)과 입장 화면 글자(메인)가 따로 들고 있다 — 같아야 맞물린다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    body = _scene_source(js)

    def value(pattern: str, text: str) -> int:
        found = re.search(pattern, text)
        assert found, pattern
        return int(found.group(1))

    assert value(r"const REVEAL_AT_MS = (\d+);", js) == value(r"const REVEAL_AT = (\d+);", body)
    assert value(r"const REVEAL_MS = (\d+);", js) == value(r"const REVEAL_MS = (\d+);", body)


def test_nothing_is_drawn_until_the_intro_begins() -> None:
    """테마 새로고침을 기다리는 동안 장면은 비워 두고 HTML 바탕(앱 바탕색) 한 장만 보인다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")

    assert "if (!beginAt) return;" in _scene_source(js)
    assert (
        html.index('class="intro-bg"') < html.index('class="scene"') < html.index('class="entry"')
    )


def test_intro_never_talks_back_to_python() -> None:
    """Enter 는 브라우저 안에서 끝난다. 값을 보내면 rerun 이 걸려 첫 실행을 끊는다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")

    assert not re.search(r"set(State|Trigger)Value\s*\(", js)


def test_the_sidebar_label_and_the_overlay_agree_on_one_id() -> None:
    """사이드바 라벨은 테마 iframe 스크립트가 세우고 입장 화면 JS 가 꾸민다 — 같은 id 다."""
    from capa_simulation.components import intro_summary

    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    script = intro_summary.summary_label_script()

    assert f'const SUMMARY_LABEL_ID = "{intro_overlay.SUMMARY_LABEL_ID}";' in js
    assert f'"{intro_overlay.SUMMARY_LABEL_ID}"' in script
    # 누르면 입장 화면 JS 가 연다. 누를 수 없는 표시면 아무것도 하지 않는다. 스크립트 자체는 상태가
    # 없어 회차마다 같은 문자열이다.
    assert "api.openSummary(label)" in script
    assert 'if (label.getAttribute("aria-disabled") === "true") return;' in script
    assert script == intro_summary.summary_label_script()
    # 툴바 Summary 단추는 걷었다(2026-10-06 사용자 결정 — 툴바는 Guide·Print·테마).
    assert "capa-summary-button" not in js and "SUMMARY_BUTTON_ID" not in js
    assert not hasattr(intro_summary, "summary_toolbar_script")


def test_the_summary_payload_reaches_the_overlay_without_talking_back() -> None:
    """요약 값은 따로 오는 컴포넌트가 창에 두고 오버레이에 넘긴다 — 파이썬으로는 되보내지 않는다."""
    from capa_simulation.components import intro_summary

    assert "window.__capaSummary = summary;" in intro_summary._JS
    assert "api.setSummary(summary)" in intro_summary._JS
    # 파이썬으로 가는 길은 trigger 하나뿐이다 — 「준비 중」 몫을 다시 받아 오기(rerun 한 번). 바탕
    # 영상은 정적 서빙 주소로 받아 받기 trigger 가 없다.
    assert re.findall(r"set(State|Trigger)Value\s*\(", intro_summary._JS) == ["Trigger"]
    assert 'window.__capaSummaryRefresh = () => component.setTriggerValue("refresh"' in (
        intro_summary._JS
    )
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert "window.__capaSummary !== undefined" in js


def test_the_summary_hides_its_slot_before_it_is_drawn(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.components import intro_summary

    calls: list[tuple[str, Any]] = []
    monkeypatch.setattr(st, "html", lambda body: calls.append(("html", body)))
    monkeypatch.setattr(
        intro_summary, "_SUMMARY", lambda **kwargs: calls.append(("summary", kwargs))
    )
    monkeypatch.setattr(
        intro_summary, "official_summary_data", lambda path: {"available": False, "reason": "x"}
    )

    intro_summary.render_intro_summary("db")

    assert [kind for kind, _ in calls] == ["html", "summary"]
    assert f".st-key-{intro_summary.INTRO_SUMMARY_KEY}" in calls[0][1]
    assert calls[1][1]["key"] == intro_summary.INTRO_SUMMARY_KEY
    assert calls[1][1]["on_refresh_change"] is intro_summary._refresh_requested
    # 소개 영상 목록은 이 칸이 아니라 입장 화면이 처음 뜰 때의 값에 실린다.
    assert "on_teaser_change" not in calls[1][1]
    assert "teaser" not in calls[1][1]["data"]


def test_the_sidebar_label_is_the_wordmark_in_the_app_theme() -> None:
    """사이드바 머리칸의 앱 이름 라벨은 입장 화면 심볼·워드마크와 같은 모양이고 색은 앱
    테마를 따른다(2026-10-06 사용자 결정). 두 테마 값을 다 싣고 고르므로 iframe 내용은 테마와
    상관없이 같은 문자열이다. 글꼴은 입장 화면 JS 가 본 문서에 등록한 부분 글꼴을 다시 쓴다(파일을
    두 번 싣지 않는다).
    """
    from capa_simulation.components import intro_summary, theme_toggle

    script = intro_summary.summary_label_script()
    for mode in ("light", "dark"):
        for name in ("TEXT", "TEXT_MUTED", "ACCENT", "SURFACE", "BORDER"):
            assert str(tokens.palette_value(mode, name)) in script, (mode, name)
    # 고르는 규칙은 테마 버튼과 같은 한 벌이다.
    assert "capaTheme.resolve(parentWindow)" in script
    assert f"querySelector('{theme_toggle.SIDEBAR_HEADER_SLOT}')" in script
    # 입장 화면 워드마크와 같은 글꼴(Archivo 800 · 폭 75%)과 글자.
    assert '\\"CapaIntroDisplay\\"' in script
    assert "font-weight: 800; font-stretch: 75%;" in script
    assert intro_overlay.BRAND in script
    assert set(intro_overlay.BRAND) <= set(intro_overlay.FONT_SUBSET_TEXT)
    assert "FontFace" not in script and "woff2" not in script
    # 입장 화면 심볼과 같은 C 링 + 3×3 다이(모양 대조는 아래 메인 심볼 테스트).
    assert script.count("<rect ") == 9
    assert intro_overlay.MARK_RING_PATH in script
    # 키보드로 닿고(실제 단추) 읽는 이름은 앱 이름 전체다.
    assert 'label = doc.createElement("button");' in script
    assert intro_overlay.SUMMARY_LABEL_ARIA in script
    assert intro_overlay.SUMMARY_LABEL_ARIA == f"{APP_NAME} — Summary 열기"


def _px_value(rule: str, name: str) -> float:
    found = re.search(rf"(?:^|[;{{\s]){re.escape(name)}: ([\d.]+)px", rule)
    assert found, name
    return float(found.group(1))


def _label_rule(css: str, part: str = "") -> str:
    """사이드바 라벨 CSS 에서 `#capa-brand-label{part} {` 로 시작하는 줄의 규칙 하나."""
    begin = css.index(f"\n#{intro_overlay.SUMMARY_LABEL_ID}{part} {{") + 1
    return css[begin : css.index("}", begin)]


def _clip_margin(rule: str) -> float:
    """`overflow: clip` 으로 자르는 규칙의 `overflow-clip-margin`(px) — 자르는 선이 칸 밖으로 나간
    몫."""
    assert "overflow: clip;" in rule and "overflow: hidden" not in rule, rule
    return _px_value(rule, "overflow-clip-margin")


def test_the_sidebar_label_stacks_the_name_and_subtitle_in_the_label_height() -> None:
    """사이드바 라벨은 심볼 옆에 앱 이름 두 줄(위 워드마크 · 아래 작은 부제)을 쌓는다(2026-10-17
    사용자 요청). 두 줄 묶음이 라벨 높이(34px) 안에 서서 머리칸이 높아지지 않는다. 두 줄은 틈 없이
    붙인다 — 위 줄은 대문자뿐이라 줄높이를 글자보다 낮춘다(10-18 사용자 요청 「간격을 좁혀」). 묶음
    위를 2px 띄워 글자(위 줄 대문자 윗선 ~ 부제 기준선)의 가운데를 심볼·접기 버튼의 가운데에 맞춘다
    — 줄 상자만 가운데에 두면 글자가 위로 떠 보였다(같은 날 사용자 지적). 두 줄 칸과 라벨은 `clip`
    으로 자르고 자르는 선을 줄 상자 아래로 내려, 글꼴 상자가 줄높이보다 큰 글꼴(맑은 고딕·Noto Sans
    KR)에서도 「g」 꼬리가 잘리지 않는다. 부제는 본문 글꼴의 옅은 글자다. Summary 단추는 묶음 밖
    오른쪽이다."""
    from capa_simulation.components import intro_summary

    script = intro_summary.summary_label_script()
    # 심볼과 두 줄 묶음은 한 덩이(`capa-brand-name`)이고 Summary 단추는 그 밖이다.
    name = re.escape("""'<span class="capa-brand-name">' + "<svg """)
    text = re.escape('<span class="capa-brand-text"><span class="capa-brand-word">')
    sub = re.escape('<span class="capa-brand-sub">')
    hint = re.escape('<span class="capa-brand-hint" aria-hidden="true"><svg ')
    assert re.search(
        rf"{name}[^\n]*</svg>\"\s*\+ '{text}{re.escape(APP_LABEL)}</span>'"
        rf"\s*\+ '{sub}{re.escape(APP_SUBTITLE)}</span></span></span>'\s*\+ '{hint}",
        script,
    )
    for mode in ("light", "dark"):
        css = intro_summary._label_css(mode)
        label = _label_rule(css)
        block = _label_rule(css, " .capa-brand-text")
        word = _label_rule(css, " .capa-brand-word")
        subtitle = _label_rule(css, " .capa-brand-sub")
        assert "flex-direction: column; align-items: flex-start; justify-content: center;" in block
        height = _px_value(label, "height")
        # 라벨에 테두리를 두지 않는다 — 테두리가 있으면 라벨이 그 안쪽에서 잘라 부제 아래 몫을
        # 먹는다(사내 리뷰 202610182227, 투명 테두리 1px 로 g 꼬리 0.3~1px 잘림). 올렸을 때 윤곽은
        # 안쪽 그림자다.
        assert "border: 0;" in label and "box-sizing: border-box;" in label
        inner = height
        assert "gap: 0;" in block
        assert _px_value(word, "line-height") < _px_value(word, "font-size")
        lift = _px_value(block, "padding-top")
        stack = lift + _px_value(word, "line-height") + _px_value(subtitle, "line-height")
        assert 0 < lift <= 2 and stack <= inner
        # 부제 줄 상자는 라벨 안이고(칸 상자가 밖이면 화면 확인이 잘림으로 센다), 넘친 잉크를 자르는
        # 선은 두 줄 칸과 라벨 모두 `overflow-clip-margin` 만큼 밖이다. 줄 상자 아래로 2px — Noto
        # Sans CJK KR 의 「g」 잉크(줄 상자 아래 1px) + 배율 화소 맞춤 1px — 가 두 선 안이다.
        lines = _label_rule(css, " .capa-brand-word, #capa-brand-label .capa-brand-sub")
        assert "padding" not in subtitle and "margin" not in subtitle
        line_bottom = (inner - stack) / 2 + stack
        assert line_bottom <= height
        clip = min(line_bottom + _clip_margin(lines), height + _clip_margin(label))
        assert clip - line_bottom >= 2
        # 위 줄은 워드마크 글꼴 그대로, 아래 줄은 더 작은 본문 글꼴 500 · 옅은 글자색.
        assert _px_value(word, "font-size") == 18
        assert _px_value(subtitle, "font-size") == 11
        assert "font-weight: 500;" in subtitle and "CapaIntroDisplay" not in subtitle
        assert f"color: {tokens.palette_value(mode, 'TEXT_MUTED')};" in subtitle
        # 「g」 꼬리가 잘리지 않게 부제 줄높이는 글자보다 크다.
        assert _px_value(subtitle, "line-height") > _px_value(subtitle, "font-size")


def test_the_sidebar_hint_stands_whole_or_drops_and_never_cuts_the_name() -> None:
    """Summary 단추(26px 윤곽 네모 안 요약 막대 그림 — 2026-10-18 사용자 결정 B안)는 통째로 서거나
    통째로 빠진다 — 라벨이 줄바꿈 flex 라 심볼·두 줄 묶음(한 덩이) 옆에 다 들어가지 않으면 둘째 줄로
    내려가 라벨 높이 밖에서 가려지고, 그동안 묶음은 줄지 않는다. 그래서 `S.PKG CA…` 가 서지 않는다.
    사이드바 폭은 사용자가 끌어 바꾸므로 머리칸 폭도 컨테이너 질의로 본다 — 좁으면 단추를 아예
    빼고(글자 「Summary」 이던 때 240px → 단추라 222px), 더 좁으면 심볼과
    두 줄을 줄인다. 줄이는 문턱은 18px 두 줄이 들어가는 머리칸 폭(약 182px)보다 넉넉히 위다. 줄마다
    말줄임은 그래도 모자랄 때의 마지막 길이다."""
    from capa_simulation.components import intro_summary, theme_toggle

    css = intro_summary._label_css("light")
    container = (
        f"{theme_toggle.SIDEBAR_HEADER_SLOT} {{ container: capa-sidebar-head / inline-size; }}"
    )
    assert container in css
    label = _label_rule(css)
    assert "display: inline-flex; flex-wrap: wrap; align-items: center;" in label
    assert "height: 34px;" in label and _clip_margin(label) > 0
    name = _label_rule(css, " .capa-brand-name")
    assert "flex: 0 1 auto; min-width: 0;" in name
    # 단추는 줄지 않는다 — 들어가지 않으면 줄을 바꿔 빠진다. 글자가 아니라 폭이 글꼴과 상관없다.
    hint = _label_rule(css, " .capa-brand-hint")
    assert "flex: none;" in hint
    assert "ellipsis" not in hint and "min-width" not in hint and "margin" not in hint
    assert "width: 26px; height: 26px;" in hint and "border: 1px solid" in hint
    assert "font-size" not in hint
    assert "width: 16px; height: 16px;" in _label_rule(css, " .capa-brand-hint svg")
    hover = css[
        css.index('#capa-brand-label:hover:not([aria-disabled="true"]) .capa-brand-hint {') :
    ]
    assert "border-color: " in hover[: hover.index("}")]
    # 라벨 심볼 크기 규칙은 단추 그림에 걸리지 않는다.
    assert "\n#capa-brand-label svg {" not in css
    assert "width: 30px; height: 30px;" in _label_rule(css, " .capa-brand-name > svg")
    queries = re.findall(r"@container capa-sidebar-head \(width < (\d+)px\) \{", css)
    assert [int(width) for width in queries] == [222, 190]
    first = css[css.index("@container capa-sidebar-head (width < 222px)") :]
    assert re.match(r"[^{]*\{\s*#capa-brand-label \.capa-brand-hint \{ display: none; \}", first)
    compact = css[css.index("@container capa-sidebar-head (width < 190px)") :]
    compact = compact[: compact.index("\n}\n")]
    assert ".capa-brand-name { gap: 4px; }" in compact
    assert "svg { width: 24px; height: 24px;" in compact
    assert ".capa-brand-word { font-size: 15px;" in compact
    assert ".capa-brand-sub { font-size: 10px;" in compact
    lines = _label_rule(css, " .capa-brand-word, #capa-brand-label .capa-brand-sub")
    assert "text-overflow: ellipsis;" in lines and _clip_margin(lines) > 0


def test_the_summary_head_label_is_the_same_two_lines() -> None:
    """입장 화면·Summary 머리 줄의 라벨도 사이드바와 같은 두 줄이다 — 위 줄 워드마크(Home 이
    도킹하면 같은 글자가 된다), 아래 줄 본문 글꼴 500 · 11px 옅은 부제. 줄높이·틈도 사이드바와 같아
    (16px + 틈 없이 14px) 두 줄 사이가 같고, 합(30px)이 머리 줄 높이(34px) 안이라 머리 줄과 그 밑
    토글 둘째 줄(휴대폰)의 자리가 그대로다."""
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    assert (
        '<span class="brand" data-slot="brand"><span class="brand-word"></span>'
        '<span class="brand-sub"></span></span>'
    ) in html
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert """$('[data-slot="brand"] .brand-word').textContent = data.brand || "";""" in js
    assert """$('[data-slot="brand"] .brand-sub').textContent = data.subtitle || "";""" in js
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\n\.brand-word,\n\.btn\.docked \{\s*font: 800 18px/1 var\(--display\);", css)
    brand = re.search(r"\n\.brand \{([^}]*)\}", css)
    sub = re.search(r"\n\.brand-sub \{([^}]*)\}", css)
    head = re.search(r"\n\.head \{([^}]*)\}", css)
    assert brand and sub and head
    assert "flex-direction: column;" in brand.group(1) and "gap: 0;" in brand.group(1)
    # 위 2px 로 글자 묶음의 가운데를 심볼 가운데에 맞춘다 — 사이드바 라벨과 같다.
    assert "padding-top: 2px;" in brand.group(1)
    word = re.search(r"\n\.brand-word \{([^}]*)\}", css)
    assert word and "line-height: 16px;" in word.group(1)
    # 좁은 창의 입장 화면에서 웨이퍼 맵 위에 얹혀도 옅은 부제가 읽히게 장면 바탕색 그늘을 두른다.
    assert "text-shadow: 0 0 2px var(--surface), 0 0 6px var(--surface);" in brand.group(1)
    assert '"--surface": palette.surface,' in js
    assert "font: 500 11px/14px var(--body);" in sub.group(1)
    assert "color: var(--muted);" in sub.group(1)
    height = re.search(r"height: (\d+)px;", head.group(1))
    assert height and 2 + 16 + 14 <= int(height.group(1))
    # 사이드바 라벨과 같은 줄높이다.
    from capa_simulation.components import intro_summary

    label_css = intro_summary._label_css("light")
    assert "line-height: 16px;" in _label_rule(label_css, " .capa-brand-word")
    assert "line-height: 14px;" in _label_rule(label_css, " .capa-brand-sub")
    assert "padding-top: 2px;" in _label_rule(label_css, " .capa-brand-text")


def test_the_entry_title_hands_its_name_to_the_head_label_on_leaving() -> None:
    """입장 단계에서는 타이틀이 앱 이름을 맡아 머리 줄 라벨 글자를 띄우지 않는다(같은 말이 두 번
    보였다). Home · Summary 를 누르면 타이틀이 작아지고 옅어지며 라벨 자리로 점점 빨라지며 날아가
    사라지고, 잠깐 쉰 뒤 라벨이 톡 튀어나온 다음에야 본래 전환이 잇는다 — 합쳐 1초 안이다(2026-10-18
    사용자 요청). 한 번만 돌고, 움직임을 줄인 사용자에게는 날지 않고 라벨만 나타난다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    timing = re.search(
        r"const TITLE_HANDOFF = Object\.freeze\(\{ "
        r"flyMs: (\d+), pauseMs: (\d+), popMs: (\d+) \}\);",
        js,
    )
    assert timing
    fly, pause, pop = (int(value) for value in timing.groups())
    assert pause > 0 and fly + pause + pop <= 1000
    # 입장 화면이 띄우는 글자에 머리 줄 라벨은 없다.
    reveal = _between(js, "function revealEntry(delay) {", "function begin() {")
    assert '$$(".head > .logo, .main > *")' in reveal and ".brand" not in reveal
    # 첫 로딩에 메인 스레드가 막혀도 제때 서게 시작 시각을 문서 시각에 박는다.
    assert reveal.index("const base = document.timeline") < reveal.index("part.animate(")
    assert 'if (typeof base === "number") animation.startTime = base;' in reveal
    hand = _between(js, "async function handOffTitle() {", "function dockDetail(animate) {")
    assert hand.index("if (handedOff) return;") < hand.index("handedOff = true;")
    reduced = hand[hand.index("if (reduce) {") : hand.index("const from = ")]
    assert 'title.style.opacity = "0";' in reduced and "translate(" not in reduced
    # 타이틀 상자 → 라벨 상자, 높이 비율로 줄이며 점점 빨라진다(IN). 투명해진 뒤 쉬고, 라벨이 튄다.
    assert "const scale = from.height ? to.height / from.height : 1;" in hand
    assert '[{ opacity: 1, transform: "none" }, { opacity: 0, transform: move }]' in hand
    assert "{ duration: H.flyMs, easing: IN }" in hand
    assert hand.index("H.flyMs, easing: IN") < hand.index("H.pauseMs") < hand.index("H.popMs")
    assert '{ opacity: 1, transform: "scale(1.12)", offset: 0.55 }' in hand
    # 두 길 모두 본래 전환 앞에서 기다린다. Summary 길은 타이틀을 다시 움직이지 않는다.
    detail = _between(js, "async function toDetail(origin = detail) {", "function hide() {")
    assert 'if (mode === "intro") await handOffTitle();' in detail
    assert detail.index("await handOffTitle();") < detail.index("holeAt(origin)")
    entry = _between(js, "async function summaryFromEntry(", "function snapToSummary(")
    assert entry.index("await handOffTitle();") < entry.index('mode = "summary";')
    assert "anim(title," not in entry
    # Summary 를 원래 화면에서 열 때는 라벨이 처음부터 서 있다.
    snap = _between(js, "function snapToSummary(", "function holeAt(")
    assert '$$(".head > .logo, .head > .brand").forEach' in snap


_RECT = re.compile(r'<rect [^>]*?x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)" rx="(\d+)"')
_RING = re.compile(r'<path [^>]*?d="([^"]+)"[^>]*>')


def _mark_parts(svg: str) -> tuple[list[str], list[tuple[int, ...]]]:
    """SVG 문자열에서 링 경로(d)와 다이 사각형(x, y, 폭, 높이, 모서리)을 뽑는다. 색은 자리마다 달라
    대조하지 않는다."""
    rings = _RING.findall(svg)
    dies = [tuple(int(value) for value in match) for match in _RECT.findall(svg)]
    return rings, dies


def test_the_main_mark_has_one_geometry_everywhere() -> None:
    """메인 심볼(C 링 + 3×3 다이, 2026-10-07 사용자 결정)은 입장 화면 머리 줄·입장 화면 가운데
    장면·사이드바 라벨·탭 아이콘 네 곳에 그린다. 한 곳만 고치면 서로 다른 심볼이 된다.

    링은 반지름 41 원의 오른쪽 ±35° 를 연 호다 — 위쪽 끝(−35°)에서 큰 호(1)·반시계(0)로 왼쪽을
    돌아 아래쪽 끝(+35°)에 닿는다. 다이는 크기 12 · 모서리 2 를 28 · 44 · 60 의 곱에 둔다.
    """
    from capa_simulation.components import intro_summary
    from capa_simulation.settings import FAVICON_PATH

    radius, opening = 41, math.radians(35)
    x_end = 50 + radius * math.cos(opening)
    y_top, y_bottom = 50 - radius * math.sin(opening), 50 + radius * math.sin(opening)
    ring = f"M{x_end:.2f} {y_top:.2f} A41 41 0 1 0 {x_end:.2f} {y_bottom:.2f}"
    assert intro_overlay.MARK_RING_PATH == ring
    assert intro_overlay.MARK_DIE_ORIGINS == (28, 44, 60)
    dies = [(x, y, 12, 12, 2) for y in (28, 44, 60) for x in (28, 44, 60)]

    # 입장 화면 머리 줄: 상수 둘과 그것을 쓰는 틀.
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert _prelude_constant(js, "MARK_RING") == ring
    found = re.search(r"^const MARK_DIES = \[([\d, ]+)\];$", js, flags=re.MULTILINE)
    assert found and tuple(int(v) for v in found.group(1).split(",")) == (28, 44, 60)
    head = _function_source(js, "brandMark")
    assert 'd="${MARK_RING}" pathLength="100" fill="none"' in head
    assert 'stroke-width="9" stroke-linecap="round"' in head
    assert 'x="${x}" y="${y}" width="12" height="12" rx="2"' in head
    assert "MARK_DIES.forEach((y, row) =>" in head and "MARK_DIES.forEach((x, col) =>" in head

    # 가운데 장면(워커라 상수를 못 본다): 같은 호·굵기·다이 중심(28 + 6 = 34 …)·크기.
    scene = _scene_source(js)
    assert "const RIM_OPEN = (35 * Math.PI) / 180;" in scene
    assert "const RIM_LEN = 41 * (TAU - 2 * RIM_OPEN);" in scene
    assert "g.arc(50, 50, 41, -RIM_OPEN, RIM_OPEN, true);" in scene
    assert "g.lineWidth = 9;" in scene
    assert "symbolDies.push({ x: 50 + x * 16, y: 50 + y * 16, order, fill });" in scene
    assert [50 + step * 16 - 6 for step in (-1, 0, 1)] == [28, 44, 60]
    assert "const s = 12 * (0.3 + 0.7 * e);" in scene
    assert "A44" not in js and "93.9" not in js

    # 사이드바 라벨과 탭 아이콘.
    for svg in (intro_summary._label_icon(), FAVICON_PATH.read_text(encoding="utf-8")):
        rings, rects = _mark_parts(svg)
        assert rings == [ring]
        assert sorted(rects, key=lambda r: (r[1], r[0])) == dies
        assert 'stroke-width="9"' in svg and 'stroke-linecap="round"' in svg


def test_the_head_mark_draws_scans_while_loading_then_spins_once() -> None:
    """입장 화면 머리 심볼의 움직임(2026-10-07 사용자 결정 — 모션 시안 넷 중 셋).

    머리가 처음 설 때 「그리며 모이기」, 아직 읽는 동안 「검사 스캔」 반복, 준비되면 그 바퀴를
    마치고 「반동 스핀」 한 번. 앱에서 Summary 를 열 때도 「그리며 모이기」 한 번. 움직임 줄이기면
    아무것도 걸지 않는다(그린 그대로의 심볼). 링은 바깥 `<svg>` 상자째 돌아 합성기가 돌린다.
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")

    head = _function_source(js, "brandMark")
    assert head.count("<svg ") == 2
    assert '<svg class="mark-ring"' in head and '<svg class="mark-dies"' in head
    assert ".logo .die {\n  transform-box: fill-box;\n  transform-origin: center;\n}" in css
    assert "grid-area: 1 / 1;" in css

    motion = _function_source(js, "markMotion")
    for name in ("function draw(delay)", "function scan()", "function spin()", "settle(isReady)"):
        assert name in motion, name
    assert 'host.querySelector(".mark-ring")' in motion
    # 그리며 모이기: 대시를 당겨 긋고, 바깥 여덟 다이 뒤에 가운데가 마지막.
    assert "strokeDashoffset" in motion and "MARK_DRAW_ORDER.forEach" in motion
    order = re.search(r"^const MARK_DRAW_ORDER = (\[[\d, ]+\]);$", js, flags=re.MULTILINE)
    assert order and sorted(json.loads(order.group(1))) == [0, 1, 2, 3, 5, 6, 7, 8]
    # 스캔: 다이를 회색(die-idle)에서 제 색으로. 스핀: 회전 키프레임이 시안과 같다.
    assert 'const idle = palette["die-idle"];' in motion
    for frame in ("rotate(-30deg) scale(.94)", "rotate(374deg) scale(1.02)", "rotate(360deg)"):
        assert frame in motion, frame
    settle = motion[motion.index("async function settle(isReady)") :]
    assert settle.index("while (!isReady())") < settle.index("await scan()")
    assert settle.index("await scan()") < settle.index("await spin()")

    # 언제 거는가: 머리가 떠오를 때(움직임 줄이기가 아닐 때만) 그리고, 준비 여부로 이어 간다.
    begin = _function_source(js, "createOverlay")
    begin = begin[begin.index("  function begin() {") :]
    begin = begin[: begin.index("\n  }\n")]
    reduced, moving = begin.split("} else {")
    assert "mark." not in reduced
    assert "mark.draw(REVEAL_AT_MS + TEXT_AFTER_REVEAL_MS)" in moving
    assert "mark.settle(() => ready)" in moving
    opening = js[
        js.index("async function openFromApp(button)") : js.index(
            "async function toDetail(origin = detail)"
        )
    ]
    assert "if (!reduce) mark.draw(MARK_REDRAW_AFTER_MS);" in opening
    summary_from_entry = js[js.index("async function summaryFromEntry()") :]
    summary_from_entry = summary_from_entry[: summary_from_entry.index("\n  }\n")]
    assert "mark." not in summary_from_entry
    hide = js[js.index("  function hide() {") :]
    assert "mark.cancel();" in hide[: hide.index("\n  }\n")]


def _label_css_rules(css: str) -> tuple[str, str]:
    """움직임 줄이기가 아닐 때만 거는 블록과 그 밖을 나눈다."""
    start = css.index("@media (prefers-reduced-motion: no-preference) {")
    end = css.index("\n}\n", start)
    return css[start:end], css[:start] + css[end:]


def test_the_sidebar_label_spins_every_twelve_seconds_and_nudges_on_hover() -> None:
    """사이드바 라벨의 C 링은 12초마다 「반동 스핀」을 한 번 하고(첫 바퀴는 2초 뒤), 올리거나 Tab
    초점이 닿으면 「살짝 감기」를 한다(2026-10-07 사용자 결정). CSS 만으로 돈다 — 타이머·rerun 이
    없다. 두 움직임이 서로의 transform 을 덮지 않게 링을 `<g>` 두 겹(바깥 감기 · 안 스핀)에, 가운데
    다이도 두 겹(바깥 숨 · 안 톡)에 싼다. 다이는 돌지 않는다. 움직임 줄이기면 걸지 않는다."""
    from capa_simulation.components import intro_summary

    icon = intro_summary._label_icon()
    assert '<g class="capa-mark-turn"><g class="capa-mark-spin"><path ' in icon
    assert '<g class="capa-mark-breathe"><rect class="capa-mark-pop" ' in icon
    assert icon.count("<g ") == 3

    for mode in ("light", "dark"):
        css = intro_summary._label_css(mode)
        moving, still = _label_css_rules(css)
        # 움직임은 모두 그 블록 안에서만 건다.
        assert "animation:" not in still
        assert "animation: capa-mark-spin 12s 2s infinite;" in moving
        assert "animation: capa-mark-pop 12s linear 2s infinite;" in moving
        assert "animation: capa-mark-nudge 0.52s;" in moving
        assert "animation: capa-mark-breathe 0.52s linear;" in moving
        assert ':hover:not([aria-disabled="true"]) .capa-mark-turn' in moving
        assert ":focus-visible .capa-mark-turn" in moving
        for name in ("spin", "pop", "nudge", "breathe"):
            assert f"@keyframes capa-mark-{name} {{" in still, name
        # 1.5초 모션을 12초 주기의 앞 12.5% 에 넣었다(시안 15% · 62% · 76% · 88% → ×0.125).
        spin = still[still.index("@keyframes capa-mark-spin {") :]
        for offset, frame in (
            ("1.875%", "rotate(-30deg) scale(.94)"),
            ("7.75%", "rotate(374deg) scale(1.02)"),
            ("9.5%", "rotate(354deg) scale(1)"),
            ("11%", "rotate(364deg) scale(1)"),
            ("12.5%, 100%", "rotate(360deg) scale(1)"),
        ):
            assert re.search(rf"{re.escape(offset)} \{{\s*transform: {re.escape(frame)};", spin)
        # 링은 뷰박스 가운데(50, 50)를 축으로, 가운데 다이는 제 가운데를 축으로 움직인다.
        assert "transform-box: view-box; transform-origin: 50px 50px;" in css
        assert "transform-box: fill-box; transform-origin: center;" in css


def test_the_centre_die_is_the_brand_warm_token_in_both_themes() -> None:
    """가운데 다이는 두 곳 모두 주황이다(2026-10-07 사용자 결정 — 상태색이 아니라 심볼의 고정
    강조색). 사이드바 라벨은 앱 테마 토큰(`BRAND_DIE_WARM`)을, 입장 화면은 자기 팔레트의
    `die-warn` 을 쓴다. 나머지 다이는 앱 강조색 그대로다."""
    from capa_simulation.components import intro_summary

    icon = intro_summary._label_icon()
    assert icon.count('fill="var(--capa-brand-core)"') == 1
    assert icon.count('fill="var(--capa-brand-die)"') == 8
    for mode in ("light", "dark"):
        css = intro_summary._label_css(mode)
        warm = tokens.palette_value(mode, "BRAND_DIE_WARM")
        accent = tokens.palette_value(mode, "ACCENT")
        assert f"--capa-brand-core: {warm};" in css
        assert f"--capa-brand-die: {accent};" in css
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    head = _function_source(js, "brandMark")
    assert 'row === 1 && col === 1 ? palette["die-warn"] : palette.accent' in head


def test_the_sidebar_label_says_why_it_cannot_open_the_summary() -> None:
    """요약이 없으면 라벨은 그대로 보이되 누를 수 없고, 풍선에 까닭을 단다. 라벨은 앱
    이름이기도 해서 감추지 않는다 — 입장 화면 JS 는 `display` 를 만지지 않고 `aria-disabled` 와
    `title` 만 정한다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    sync = js[js.index("function syncToolbar()") : js.index("api.setSummary = (payload) =>")]
    assert 'label.setAttribute("aria-disabled", can ? "false" : "true");' in sync
    assert "reason || text.label_off" in sync and "text.label_waiting" in sync
    assert "style.display" not in sync
    release = js[js.index("function release()") : js.index("function setInert(on)")]
    assert 'label.setAttribute("aria-disabled", "true");' in release
    assert "style.display" not in release
    text = intro_overlay._data()["text"]
    assert text["label_open"] == intro_overlay.SUMMARY_LABEL_OPEN
    assert text["label_waiting"] == intro_overlay.SUMMARY_LABEL_WAITING
    assert text["label_off"] == intro_overlay.SUMMARY_LABEL_OFF


def test_summary_rows_keep_only_the_production_caption() -> None:
    """행 이름 아래 설명은 단위가 필요한 생산계획만 남긴다(2026-10-03 사용자 결정).

    B/N 확보율·월별 시트는 범례가 뜻을 나른다. 설명이 없는 행은 빈 줄도 만들지 않는다 — 빈 줄의
    음수 여백이 범례를 행 이름 쪽으로 끌어올린다.
    """
    rows = intro_overlay._data()["text"]["rows"]

    assert [row["title"] for row in rows] == ["생산계획", "B/N 확보율", "월별 시트"]
    assert [row.get("sub") for row in rows] == ["Density · 억Gb", None, None]
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert '${row.sub ? `<div class="s">' in js
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\.sum-label \.t \{\s*font: 800 20px/", css)


def test_summary_threshold_text_is_the_rounded_label_and_the_line_stays_exact() -> None:
    """기준선 이름표는 파이썬이 사사오입한 글자(`*_label`)를 쓰고, 선 자리는 정확한 숫자다.

    기준은 달마다 온다 — 같은 값이 이어지는 달끼리 한 구간으로 묶어 계단으로 긋고, 이름표는
    구간마다 단다(2026-10-06 사용자 결정). 구간과 이름표 자리는 배치(`layoutSummary`)가 한 번 정하고
    `drawBars` 는 그리기만 한다.
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    scene = js[js.index("function layoutSummary(") : js.index("function drawSheets(")]

    assert "[sum.warning || [], sum.warning_label || []," in scene
    assert "[sum.secure || [], sum.secure_label || []," in scene
    assert "yBar(run.v)" in scene and "last.v === v" in scene
    assert "run.label" in scene


def test_summary_bar_tooltip_names_the_warning_threshold_of_the_short_count() -> None:
    """B/N 막대 말풍선의 「부족 N대」는 그 달 경고 기준까지 센 대수라
    (`official_summary.short_units`) 소요·보유 옆에 그 달 경고 기준 이름표를 함께 적는다 — 대수를
    적는 달에만."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    tip = js[js.index("function tipHtml(") : js.index('stage.addEventListener("pointermove"')]

    assert 'const counted = b.status === "shortage" && b.short;' in tip
    assert "const basis = counted ? ` · 경고 기준 ${escapeHtml((summary.warning_label" in tip
    assert "보유 ${b.have}대${basis}</span>" in tip


def test_summary_legend_names_three_states_without_numbers() -> None:
    """범례는 「확보 · 경고 · 부족」 세 이름만이고 기준 숫자를 적지 않는다.

    막대 밑 상태 글자(`status`)도 지금은 같은 이름이지만 범례 이름은 따로 보낸다 — 둘은 뜻이
    갈릴 수 있는 자리다(범례는 색의 뜻, 상태 글자는 그 달의 판정).
    """
    text = intro_overlay._data()["text"]
    assert text["legend"] == {"secure": "확보", "warning": "경고", "shortage": "부족"}
    assert text["status"]["secure"] == "확보"
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    labels = js[js.index("function buildLabels(") :]
    labels = labels[: labels.index("const legend =")]
    assert "legendText.secure" in labels and "secure_label" not in labels


def test_summary_axis_and_bar_labels_match_the_point_value_size() -> None:
    """생산계획 달 이름, 막대 밑 공정 이름·상태(부족 대수)는 점 위 값 글자와 같은 14px 다.

    상태 글자는 칸 폭을 넘을 때만(휴대폰 폭) 여섯 칸을 함께 줄인다 — 기본 크기는 14px 그대로다.
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    scene = js[js.index("function drawLine(") : js.index("function drawSheets(")]
    layout = js[js.index("function layoutSummary(") : js.index("function layoutSheets(")]

    assert "g.font = `700 14px ${numStack}`;" in scene
    assert "sum.months.forEach" in scene
    month_font = scene[: scene.index("sum.months.forEach")].rsplit("g.font = ", 1)[1]
    assert month_font.startswith("`500 14px ")
    assert "fit(b.process" in scene
    process_font = scene[: scene.index("fit(b.process")].rsplit("g.font = ", 1)[1]
    assert process_font.startswith("`500 14px ")
    assert "g.font = `700 ${statusPx}px ${bodyStack}`;" in scene
    assert "fitPx(shown.map(statusText), 700, 14, " in layout
    assert "10.5px" not in scene and "700 13px" not in scene


def _between(js: str, start: str, end: str) -> str:
    return js[js.index(start) : js.index(end, js.index(start))]


def test_summary_sheet_text_is_fitted_once_in_the_layout() -> None:
    """월별 시트의 이름·값·단위는 칸 폭을 재어 겹치지 않게 놓는다.

    재지 않으면 1100px 창에서 값이 「Density」를 덮는다. 배치(`layoutSheets`)가 가장 긴 글자를
    한 번 재어 여섯 칸의 모양을 정하고 `drawSheets` 는 그 값으로 그리기만 한다 — 한 줄(18px) →
    값 줄이기(바닥 14px) → 이름을 값 위 줄로 → 시트 접기 차례다. 재는 글자는 세기가 끝난 마지막
    값이라 움직임을 줄여도(`reduce`) 같은 배치다.
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    layout = _between(js, "function layoutSheets(", "function drawLine(")
    draw = _between(js, "function drawSheets(", "function drawSummary(")

    assert "const SHEET_VALUE_PX = 18;" in js and "const SHEET_VALUE_FLOOR = 14;" in js
    assert "widest(" in layout and "valueText(v, row.digits)" in layout
    assert "stacked" in layout and "wrap = true" in layout
    assert "cnt" not in layout and "reduce" not in layout
    assert "const sheet = layoutSheets(G, n);" in js
    # 그리기는 배치가 정한 크기·모양만 쓴다 — 고정 18px 값 글자나 프레임마다 재는 일이 없다.
    assert "measureText" not in draw and "700 18px" not in draw
    assert "g.font = `700 ${px}px ${numStack}`;" in draw
    assert "const px = mA > 0 ? K.px + (K.pxA - K.px) * mA : K.px;" in draw
    assert "K.stacked" in draw and "s.kv[r]" in draw
    # 너무 작은 도넛은 그리지 않고, 말풍선 자리도 함께 없앤다.
    assert "fits >= 40 ? fits : 0" in layout
    assert "if (!s.box) return;" in js


def test_summary_labels_pick_a_free_spot_once_in_the_layout() -> None:
    """눈금 글자·기준선 이름표는 점·값·막대·확보율 글자와 겹치지 않는 자리를 배치에서 한 번 고른다.

    자리가 없으면 눈금 글자는 쓰지 않고(값은 점 위에 있다), 기준선 이름표는 글자만 피하는 자리를
    다시 찾아 바탕을 깔아 단다 — 그것도 없으면 쓰지 않는다(기본 자리에 깐 바탕이 낮은 휴대폰 창에서
    확보율 글자를 덮었다, 2026-10-30 E2E — 그린 결과는 `test_intro_scene_behavior`).
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    layout = _between(js, "function layoutSummary(", "function layoutSheets(")
    draw_line = _between(js, "function drawLine(", "function drawBars(")
    draw_bars = _between(js, "function drawBars(", "function drawSheets(")

    assert layout.count("freeSpot(") == 3
    assert "lineObstacles" in layout and "barObstacles" in layout and "backed: true" in layout
    assert "textObstacles" in layout and "spots[0]" not in layout
    assert "V.tickLabels" in draw_line and "fillText(`${v.toFixed(" not in draw_line
    assert "spot.backed" in draw_bars and "measureText" not in draw_bars
    assert "if (!spot) continue;" in draw_bars and "lowestShown" in draw_bars


def test_summary_rows_stand_above_the_charts_on_narrow_screens() -> None:
    """760px 이하에서는 행 이름 칸을 없애고 이름을 각 줄 위 띠에 올린다 — 칸을 남기면 여섯 달 칸이
    30px 로 줄어 달·값·막대 글자가 서로 겹친다(390px). 경계는 intro.css 의 @media 와 같다.
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    grid = _function_source(js, "summaryGrid")
    place = _between(js, "function placeLabels(", "function scheduleLabels(")

    assert "const narrow = W <= 760;" in grid
    assert "const labelW = narrow ? 0 :" in grid and "head: heads[2]" in grid
    assert "row.y - row.head" in place
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    narrow_block = css[css.index("@media (max-width: 760px) {") : css.index("@keyframes slide")]
    assert re.search(r"\.sum-label \{\s*flex-direction: row;", narrow_block)
    # 도넛을 그리지 않는 화면은 제품 범례도 걷는다 — 장면이 돌려준 도넛 말풍선 자리로 안다.
    assert 'labels.classList.toggle("no-mix", !hits.some((h) => h.k === "seg"));' in js
    assert ".sum-labels.no-mix .sum-label:nth-child(3) .legend" in css


def test_closing_the_summary_returns_focus_to_the_sidebar_label() -> None:
    """사이드바 라벨로 연 요약을 Esc·Home 로 닫으면 포커스가 그 라벨로 돌아간다.

    돌려주지 않으면 body 에 남아 키보드 사용자가 제자리를 잃었다(2026-10-05 E2E — Guide 는
    `#capa-guide-button` 으로 돌려준다). 연 단추가 없는 입장(처음 입장 화면·거기서 연
    Summary·티저)은 아래 `test_entering_without_an_opener_lands_focus_on_the_current_tab` 이 본다.
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    opening = js[js.index("async function openFromApp(button)") :]
    assert "opener = button || null;" in opening[: opening.index("snapToSummary()")]
    closing = js[js.index("async function toDetail(origin = detail)") : js.index("function hide()")]
    assert closing.index("hide();") < closing.index("opener.focus(")
    assert "opener = null;" in closing


def test_entering_without_an_opener_lands_focus_on_the_current_tab() -> None:
    """처음 입장 화면에서 Home(Enter)로 들어가거나 거기서 연 Summary 를 Esc 로 닫으면 초점이
    body 로 빠졌다(E2E — 사이드바 라벨로 연 Summary 는 라벨로 돌아오는 것과 달랐다). 연 단추가
    없으면 화면 탭 줄의 지금 탭(그림자 DOM 안), 탭 줄이 없으면 본문 첫 제목으로 초점을 둔다."""
    from capa_simulation.components import app_header

    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    closing = js[js.index("async function toDetail(origin = detail)") : js.index("function hide()")]
    assert "if (opener && opener.isConnected) opener.focus({ preventScroll: true });\n" in closing
    assert closing.index("opener.focus(") < closing.index("else focusLanding();")
    landing = js[js.index("function focusLanding() {") :]
    landing = landing[: landing.index("\n  }\n")]
    assert landing.index("holder.shadowRoot.querySelector(landing.current)") < landing.index(
        "document.querySelector(landing.heading)"
    )
    assert 'heading.setAttribute("tabindex", "-1")' in landing
    data = intro_overlay._data()
    assert data["landing"] == intro_overlay.LANDING_FOCUS
    assert data["landing"]["tabs"] == app_header.PAGE_TABS_SELECTOR
    # 지금 탭 선택자는 탭 줄 JS 가 다는 표지 그대로다.
    # 탭 줄 모듈은 읽으면 컴포넌트를 등록하므로(`app.py` 에서만 불러온다) 자산 파일을 읽는다.
    tabs_js = (ASSETS.parent / "page_tabs_assets" / "page_tabs.js").read_text(encoding="utf-8")
    assert data["landing"]["current"] == '.capa-tabs-tab[aria-current="page"]'
    assert "tab.className = 'capa-tabs-tab'" in tabs_js
    assert "setAttr(P.tab, 'aria-current', active ? 'page' : null)" in tabs_js


def test_tab_stays_inside_the_overlay_while_it_is_open() -> None:
    """덮개가 서 있으면 Tab · Shift+Tab 이 덮개 안 단추만 돈다(2026-10-06 E2E).

    아래 앱(#root)은 inert 지만 덮개 호스트가 body 의 마지막이라, Home 다음 Tab 이 페이지를
    떠나 브라우저 주소창으로 나갔다. Esc 로 닫는 길과 툴바 단추로 포커스를 돌려주는 길은 그대로다.
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    on_key = js[js.index("function onKey(event)") :]
    on_key = on_key[: on_key.index("\n  }\n")]
    assert 'mode !== "hidden" && event.key === "Tab"' in on_key
    assert on_key.index("cycleFocus(event)") < on_key.index('event.key === "Escape"')
    assert 'mode === "summary" && event.key === "Escape") toDetail();' in on_key
    cycle = js[js.index("function cycleFocus(event)") : js.index("function onFocusIn(event)")]
    assert "event.preventDefault();" in cycle
    assert "shadow.activeElement" in cycle
    focusables = js[js.index("function focusables()") : js.index("function cycleFocus(event)")]
    for guard in ("!el.disabled", "!el.hidden", 'visibility !== "hidden"'):
        assert guard in focusables, guard
    assert 'document.addEventListener("focusin", onFocusIn);' in js
    assert 'document.removeEventListener("focusin", onFocusIn);' in js


def test_the_phone_summary_does_not_overflow_and_shows_the_release_chip_whole() -> None:
    """390px Summary 무대의 가로 scrollWidth 가 639 였다(E2E) — 읽기 도구용 표에 바로 1px 를 주면
    표는 내용 폭으로 늘어 무대를 넘친다. 표는 1px 칸 안에 두어 칸의 overflow 가 넘침을 가둔다.
    머리 칩(공식버전 이름)은 휴대폰 폭 머리 줄에 70px 남짓만 남아 「70공정 합…」 으로 잘렸다 —
    520px 이하에서는 토글 줄 오른쪽으로 내려 남는 폭을 다 쓴다. 넓은 창의 머리 줄은 그대로다.

    칩은 모든 폭에서 자르지 않는다 — 768px 안팎(기간 글자가 서는 빠듯한 머리 줄)에서 칩이 93px 로
    줄어 말줄임이 됐고, 320px 에서는 온전한 토글 이름 셋이 줄을 먹어 칩이 42px 였다(2026-10-30
    E2E). 칩은 두 줄까지 접히고, 360px 아래에서는 토글이 짧은 이름이 된다.

    요약 기간 묶음(기간 글자 · −·+ — 2026-11-02 사용자 요청(검수표) home-02)은 줄지 않고 칩이 남는
    폭만큼 준다(칩이 줄지 않으면 768px 에서 칩이 기간 글자를 덮었다 — 사본 브라우저 확인). 760px
    이하에서는 둘째 줄(토글 줄) 오른쪽 끝, 520px 이하(둘째 줄을 토글과 칩이 다 쓴다)에서는 생산계획
    이름 띠의 오른쪽 끝으로 내려 칩이 전처럼 남는 폭을 다 쓴다(320 ~ 1440px 폭마다 칩 · 기간 글자
    겹침 없음 · 칩 잘림 없음 · 가로 넘침 없음 — 사본 브라우저 확인)."""
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert '<div class="sr"><table data-slot="table"></table>' in html
    assert "<table class=" not in html
    sr = re.search(r"\n\.sr \{([^}]*)\}", css)
    assert sr is not None and "overflow: hidden;" in sr.group(1) and "width: 1px;" in sr.group(1)
    # 토글 셋과 칩을 싼 칸은 넓은 창에서 상자가 없다 — 머리 줄 flex 항목은 그대로 둘이다.
    assert re.search(r"\n\.tail \{\s*display: contents;\s*\}", css)
    head = html[html.index('<header class="head">') : html.index("</header>")]
    assert '<span class="tail"><span class="toggles"' in head
    phone = re.search(r"@media \(max-width: 520px\) \{(.*?)\n\}", css, re.S)
    assert phone is not None
    tail = re.search(r"\.tail \{([^}]*)\}", phone.group(1))
    assert tail is not None
    for rule in ("position: absolute;", "top: 40px;", "left: 0;", "right: 0;", "display: flex;"):
        assert rule in tail.group(1), rule
    assert re.search(r"\.tail \.toggles \{\s*position: static;", phone.group(1))
    # 칩을 접는 규칙은 휴대폰 폭만이 아니라 모든 폭의 것이다.
    assert ".asof .chip" not in phone.group(1)
    chip = re.search(r"\n\.asof \.chip \{([^}]*)\}", css)
    assert chip is not None
    assert "-webkit-line-clamp: 2;" in chip.group(1) and "white-space: normal;" in chip.group(1)
    assert "text-overflow" not in chip.group(1)
    # 위아래 여백은 테두리다 — padding 이면 접힌 셋째 줄이 그 여백에 비친다.
    assert "padding: 0 7px;" in chip.group(1) and "border-block:" in chip.group(1)
    # 요약 기간 묶음은 줄지 않고 칩이 남는 폭(`.asof`)만큼 준다.
    window = re.search(r"\n\.window \{([^}]*)\}", css)
    assert window is not None and "flex: none;" in window.group(1)
    assert "flex: 0 1 auto;" in chip.group(1) and "max-width: 100%;" in chip.group(1)
    # 기간 글자는 줄거나 숨지 않는다 — 옮기는 대상이라 늘 다 읽혀야 한다.
    assert ".asof .period" not in css and not re.search(r"\.period \{[^}]*display: none", css)
    head = html[html.index('<header class="head">') : html.index("</header>")]
    assert head.index('data-slot="asof"') < head.index('data-slot="window"')
    assert '<span class="window" data-slot="window"><span class="period"></span>' in head
    hidden = css[
        css.index("@media (max-width: 760px) {") : css.index("@media (max-width: 520px) {")
    ]
    lowered = re.search(r"\.window \{([^}]*)\}", hidden)
    assert lowered is not None
    for rule in ("position: absolute;", "top: 44px;", "right: 0;"):
        assert rule in lowered.group(1), rule
    assert re.search(r"\.asof \.chip \{\s*flex: 0 1 auto;\s*max-width: none;", hidden)
    assert re.search(r"\.tail \.window \{\s*top: 38px;", phone.group(1))
    tiny = re.search(r"@media \(max-width: 359px\) \{(.*?)\n\}", css, re.S)
    assert tiny is not None
    assert re.search(r"\.tg \.full \{\s*display: none;", tiny.group(1))
    assert re.search(r"\.tg \.short \{\s*display: inline;", tiny.group(1))
    assert css.index("@media (max-width: 760px)") < css.index("@media (max-width: 359px)")


def test_the_summary_period_shifts_in_the_browser_with_reasons_at_the_ends() -> None:
    """요약 기간 −·+(2026-11-02 사용자 요청(검수표) home-02). 기간 글자 바로 옆 18px 네모 둘이고
    입장 화면에서는 보이지 않는다(Tab 차례도 없다). 끝에 닿으면 `disabled` 가 아니라 `aria-disabled`
    로 두고 풍선·읽는 이름에 까닭을 단다(토글과 같다). 옮기기는 브라우저 안에서만 한다 — 파이썬으로
    보내는 길(`setTriggerValue`·`__capaSummaryRefresh`)을 부르지 않는다. 고른 창은 이 탭의
    sessionStorage 에 첫 달 이름으로 남고, 옮긴 뒤 새 기간을 낭독기에 알린다."""
    text = intro_overlay._data()["text"]
    window = text["window"]
    assert (window["prev"], window["next"]) == ("한 달 이전으로", "한 달 다음으로")
    assert "{month}" in window["first"] and "{month}" in window["last"]
    assert "months" not in text  # 「시작월부터 N개월」 꼬리는 없다(창은 지난달부터 옮겨 다닌다)
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    head = html[html.index('<header class="head">') : html.index("</header>")]
    for name in ("prev", "next"):
        button = re.search(rf'<button type="button" class="sh {name}"[^>]*>', head)
        assert button is not None and 'aria-disabled="true"' in button.group(0)
        assert " disabled" not in button.group(0)
    assert (
        head.index('class="period"') < head.index('class="sh prev"') < head.index('class="sh next"')
    )
    assert 'data-slot="live" role="status" aria-live="polite"' in html
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\n\.window \{[^}]*visibility: hidden;", css)
    assert re.search(r"\.stage\.summary \.window \{\s*visibility: visible;", css)
    sh = re.search(r"\n\.sh \{([^}]*)\}", css)
    assert sh is not None and "width: 18px;" in sh.group(1) and "height: 18px;" in sh.group(1)
    assert re.search(r'\.sh\[aria-disabled="true"\] \{[^}]*cursor: not-allowed;', css)
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    shift = _between(
        js,
        "function shiftWindow(delta)",
        "/* ------------------------------------------------ 상태",
    )
    assert "setTriggerValue" not in shift and "__capaSummaryRefresh" not in shift
    assert "rememberWindow(windowChoice.label);" in shift
    assert 'live.textContent = `${windowText.moved || ""} ${summary.period}`.trim();' in shift
    assert 'if (button.getAttribute("aria-disabled") === "true") return;' in shift
    assert 'const WINDOW_KEY = "capa-summary-window";' in js
    assert "window.sessionStorage.setItem(WINDOW_KEY, label);" in js
    # 값이 다시 와도 고른 창을 지킨다 — 오버레이를 다시 만들어도(`api.summaryWindow`) 같다.
    assert (
        "const windowChoice = api.summaryWindow"
        " || (api.summaryWindow = { label: rememberedWindow() });" in js
    )
    set_summary = _between(js, "function setSummary(payload) {", "function buildLabels() {")
    assert "windowedSummary(full, windowStartFor(full, windowChoice.label))" in set_summary


# --------------------------------------------------------- Summary 토글 셋(선행 B/O·선행 입고·GAP)


def test_summary_toggles_sit_right_after_the_docked_detail() -> None:
    """토글 셋은 머리 줄에서 Home(도킹 자리) 바로 오른쪽이다 — Tab 차례가 Home 다음이고, 입장
    화면에서는 보이지 않다가 Summary 가 조립될 때 떠오른다."""
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    head = html[html.index('<header class="head">') : html.index("</header>")]
    assert (
        head.index('data-slot="dock"')
        < head.index('data-slot="toggles"')
        < head.index('data-slot="asof"')
    )
    assert 'role="group"' in head
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\.toggles \{[^}]*visibility: hidden;", css)
    assert re.search(r"\.stage\.summary \.toggles \{\s*visibility: visible;", css)
    # 휴대폰 폭에서는 머리 줄 밑 둘째 줄로 내린다 — 머리 줄과 Home 은 움직이지 않는다.
    narrow = css[css.index("@media (max-width: 760px) {") : css.index("@keyframes slide")]
    assert re.search(r"\.toggles \{\s*position: absolute;", narrow)
    # 머리 줄이 빠듯하면 라벨은 한 줄을 지키고 기간 글자·공식버전 칩이 준다(768px 에서 라벨이
    # 접혔다).
    assert re.search(r"\.brand \{\s*flex: none;\s*white-space: nowrap;", css)
    assert re.search(r"\n\.asof \.chip \{\s*flex: 0 1 auto;\s*min-width: 0;", css)
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    entry = _between(js, "async function summaryFromEntry(", "function snapToSummary(")
    assert entry.index("dockDetail(true);") < entry.index("revealToggles(true);")
    snap = _between(js, "function snapToSummary(", "function holeAt(")
    assert "revealToggles(false);" in snap
    # 떠오르는 동안(아직 투명한 동안)은 inert 로 묶어 Tab 이 닿지 않고, 덮개 안 Tab 순환도 건너뛴다.
    # 「summary」 를 거는 그 자리에서 묶는다 — 토글은 그 순간부터 보이는 자리(투명)다.
    assert (
        entry.index('stage.classList.add("summary");')
        < entry.index("if (!reduce) toggleBox.inert = true;")
        < entry.index("dockDetail(true);")
    )
    reveal = _between(
        js, "function revealToggles(", "/* ------------------------------------------------ 상태"
    )
    assert "toggleBox.inert = moving.length > 0;" in reveal
    assert "if (round === revealRound) toggleBox.inert = false;" in reveal
    focusables = _between(js, "function focusables()", "function cycleFocus(event)")
    assert '!el.closest("[inert]")' in focusables


def test_summary_toggles_are_pressed_buttons_with_reasons_when_off() -> None:
    """누름 상태는 `aria-pressed` 이고, 켤 수 없으면 `aria-disabled` 로 두고 풍선에 까닭을 단다 —
    `disabled` 가 아니라 Tab 으로 닿아 까닭을 읽는다. Space · Enter 는 단추가 click 으로 바꾼다."""
    text = intro_overlay._data()["text"]
    assert [item["key"] for item in text["toggles"]] == ["advance", "shipment", "comparison"]
    assert [item["label"] for item in text["toggles"]] == ["선행 B/O", "선행 입고", "GAP"]
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    toggles = _between(js, "const view = api.view ||", "function revealToggles(")
    assert 'aria-pressed="false" aria-disabled="true"' in toggles
    assert 'button.setAttribute("aria-pressed"' in toggles
    # 「준비 중」이면 켜기만 잠근다 — 켜 둔 것은 끌 수 있다.
    assert (
        'button.setAttribute("aria-disabled", can || (pending && view[key]) ? "false" : "true");'
        in (toggles)
    )
    assert "if (!view[key] && !canToggle(key)) return;" in toggles
    assert 'if (button.getAttribute("aria-disabled") === "true") return;' in toggles
    assert "button.title = toggleTitle(spec);" in toggles
    # 켤 수 없다고 정해진 토글만 끈다 — 요약이 잠깐 없거나(일시적 실패) 그 몫이 「준비 중」이면 고른
    # 상태를 지킨다. 상태는 탭이 살아 있는 동안만(창의 `__capaIntro`) 기억한다.
    assert "if (summary && part && !part.available && !pending) view[key] = false;" in toggles
    assert "sessionStorage" not in toggles and "localStorage" not in toggles
    # 라벨은 본문 글꼴이다 — 부분 글꼴에 한글·`B`·`/` 가 없다.
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\.tg \{[^}]*font: 600 13px/1 var\(--body\);", css)
    assert not set("B/선행입고") <= set(intro_overlay.FONT_SUBSET_TEXT)


def test_summary_toggles_change_only_the_browser_and_move_from_where_they_are() -> None:
    """토글은 장면에 `view` 메시지만 보낸다(rerun 없음). 장면은 누를 때마다 **지금 값에서** 새
    목표로 트윈을 다시 걸고, 움직임을 줄였으면 바로 바뀐다. 워커가 죽으면 마지막 `view` 를
    되살린다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert (
        'sceneHandle.post({ type: "view", view: { ...view }, instant: !!instant, restart });' in js
    )
    # 켜 둔 채 「준비 중」이던 토글에 값이 닿으면 그 토글만 꺼진 자리에서 다시 움직여 들어온다.
    assert "postView(!viewSent, viewSent ? arrived : []);" in js
    assert "for (const key of m.restart || [])" in _scene_source(js)
    assert '"summary-on", "view", "run", "resize"' in js
    scene = _scene_source(js)
    assert "function retarget(ch, want, t, instant)" in scene
    assert "const cur = tweenValue(tw, t, OUT);" in scene
    assert "retarget(ch, want[ch], t, reduce || !!m.instant)" in scene
    # 기본 모습은 토글이 없던 때와 같은 배치다 — 토글 값이 범위 안이면 축을 넓히지 않는다.
    layout = _between(js, "function layoutSummary(", "function layoutSheets(")
    assert "const lineBase = lineLayout(lineCtx, range, sum.density, null, null);" in layout
    assert "return hi === range.hi && lo === range.lo ? range : { lo, hi };" in layout
    draw_line = _between(js, "function drawLine(", "function drawBars(")
    assert "const now = lineNow();" in draw_line and "now.yLine(" in draw_line


def test_reduced_motion_draws_on_messages_instead_of_a_frame_loop() -> None:
    """움직임을 줄였으면 그림이 시간에 따라 바뀌지 않는다 — 프레임 루프를 세우지 않고 그림을 바꾸는
    메시지(토글 포함)를 받을 때만 한 번 그린다(B4: 정지 그림을 매 프레임 다시 그려 CPU 를 썼다)."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    scene = _scene_source(js)
    loop = scene[scene.index("  function loop() {") :]
    loop = loop[: loop.index("\n  }\n")]
    assert (
        loop.index("if (reduce) {") < loop.index("paintOnce();") < loop.index("nextFrame(frame);")
    )
    handler = scene[scene.index("port.onmessage = (event) => {") :]
    for kind in ("begin", "progress", "resize", "summary-on", "view"):
        branch = handler[handler.index(f'm.type === "{kind}"') :]
        branch = branch[: branch.index("} else if")]
        assert "loop();" in branch, kind
    summary_branch = handler[handler.index('m.type === "summary")') :]
    summary_branch = summary_branch[: summary_branch.index("} else if")]
    assert "layoutSummary();" in summary_branch and "loop();" in summary_branch


def test_opening_the_summary_asks_once_for_pending_parts() -> None:
    """「준비 중」 몫(페이지 뒤에서 만드는 GAP)이 있을 때만, 한 번 열 때 한 번만 다시 받아 온다 —
    평소 Summary 열기에는 rerun 이 없다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    ask = _between(js, "function askRefreshIfPending()", "let revealRound = 0;")
    assert "if (refreshAsked || !summary || !summary.toggles) return;" in ask
    assert 'if (!waiting || typeof window.__capaSummaryRefresh !== "function") return;' in ask
    assert ask.index("refreshAsked = true;") < ask.index("window.__capaSummaryRefresh();")
    for opening in ("async function summaryFromEntry(", "async function openFromApp(button)"):
        body = js[js.index(opening) :]
        body = body[: body.index("\n  }\n")]
        assert body.index("refreshAsked = false;") < body.index("askRefreshIfPending();"), opening
    assert js.count("window.__capaSummaryRefresh();") == 1


def test_the_entry_veil_covers_the_title_to_its_right_end() -> None:
    """넓은 화면의 그늘은 80% 구간을 타이틀 글자의 오른쪽 끝(+24px)까지 늘리고 그 뒤 화면 폭의
    20% 에 걸쳐 걷는다 — 둘째 줄 「AX MANAGEMENT」 가 웨이퍼에 겹쳐도 글자 밑이 바탕색 80% 다
    (2026-10-18 사용자 결정 D안, 자리·크기는 그대로). 끝을 모르면 원래 모양(36% → 68%)이고 62% 를
    넘지 않는다. 메인 스레드가 글꼴이 올라온 뒤와 창 크기가 바뀔 때 타이틀 끝을 재어 장면에
    보낸다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    veil = _between(
        js, "function drawVeil() {", "/* ------------------------------------------------"
    )
    assert "const hold = Math.min(0.62, Math.max(0.36, (titleRight + 24) / W));" in veil
    assert "grad.addColorStop(hold, rgba(surface, 0.8));" in veil
    assert "grad.addColorStop(Math.max(0.68, hold + 0.2), rgba(surface, 0));" in veil
    handler = _between(js, '} else if (m.type === "clear") {', '} else if (m.type === "summary") {')
    assert "titleRight = Math.max(0, Number(m.x) || 0);" in handler
    measure = _between(js, "function postTitleClear() {", "const onResize = () => {")
    assert 'if (mode !== "intro" || handedOff) return;' in measure
    assert "range.getBoundingClientRect().right" in measure
    assert "title: box(title), main: box(main)" in measure
    assert 'sceneHandle.post({ type: "clear", x: right,' in measure
    resize = _between(js, "const onResize = () => {", "window.addEventListener")
    assert "postTitleClear();" in resize
    assert "document.fonts.ready.then(postTitleClear);" in js


def test_the_summary_back_arrow_returns_to_the_entry_cover() -> None:
    """Summary 머리 줄의 ← 단추는 Home 바로 왼쪽에 서고 입장 화면(커버)으로 돌아간다(2026-10-19
    사용자 요청 — 커버로 돌아갈 길이 없었다). 입장 화면에서는 보이지 않아 Tab 차례도 없다. 돌아가면
    장면은 차트를 걷고 웨이퍼 색·그늘을 입장 모습으로 되돌리며(`summary-off`), 되살린 장면이 걷은
    요약을 다시 조립하지 않게 그 메시지가 `summary-on` 의 다시 보낼 자리를 대신한다. 타이틀이 다시
    이름을 맡아 다음 Home · Summary 가 넘겨주기 모션을 다시 한다."""
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    dock = html[html.index('data-slot="dock"') : html.index('data-slot="toggles"')]
    assert '<button type="button" class="back">' in dock
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\.back \{\s*display: none;", css)
    assert re.search(r"\.stage\.summary \.back \{\s*display: inline-flex;", css)
    assert intro_overlay._data()["text"]["back_title"]

    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert 'back.addEventListener("click", () => entryFromSummary());' in js
    back = _between(js, "function entryFromSummary() {", "function holeAt(")
    assert 'if (busy || mode !== "summary") return;' in back
    assert 'mode = "intro";' in back
    assert (
        'sceneHandle.post({ type: "summary-off", at: absoluteNow(), ms: reduce ? 0 : BACK_MS });'
        in back
    )
    assert 'stage.classList.remove("summary");' in back
    assert "undockDetail();" in back
    assert "handedOff = false;" in back
    assert back.index("handedOff = false;") < back.index("postTitleClear();")
    undock = _between(js, "function undockDetail() {", "function entryFromSummary() {")
    assert "actions.insertBefore(detail, actions.firstChild);" in undock

    handler = _between(
        js, '} else if (m.type === "summary-off") {', '} else if (m.type === "view") {'
    )
    assert "sumAt = 0;" in handler
    assert "veil = 1;" in handler
    assert "to: { veil: 1 }" in handler
    assert 'm.type === "summary-off" ? "summary-on" : m.type' in js


def _demo_videos(tmp_path: Any, monkeypatch: pytest.MonkeyPatch, names: Any = None) -> None:
    """시험 자리에 소개 영상 파일을 둔다 — `names` 가 없으면 목록 전부."""
    for name in intro_overlay.INTRO_VIDEO_NAMES if names is None else names:
        (tmp_path / f"{name}.mp4").write_bytes(_DEMO_MP4)
    monkeypatch.setattr(st, "session_state", {})
    monkeypatch.setattr(intro_overlay, "intro_video_path", lambda name: tmp_path / f"{name}.mp4")
    monkeypatch.setattr(
        intro_overlay, "intro_still_path", lambda name: tmp_path / f"{name}-still.jpg"
    )


def test_the_cover_carries_the_backdrop_videos_from_its_first_payload(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """바탕 영상 목록은 입장 화면이 처음 뜰 때의 값(`videos`)에 실린다(2026-12-03 사용자 요청 —
    카드가 아니라 커버 바탕에) — 로딩 내내 바탕에 서야 해서 요약 칸을 기다리지 않는다. 한 편은 정적
    서빙 주소(영상 · 첫 장면 그림)와 바탕에서 그 편이 끝난 것으로 보는 초(`until` — 엔드 카드
    앞, 0 이면 끝까지)이고, 차례는 `INTRO_VIDEOS` 그대로, 파일이 없는 이름은 빠진다. 하나도
    없으면 빈 목록이다 —
    바탕은 웨이퍼 맵이고 단추 줄과 Introduce 가 서지 않을 뿐 앱은 그대로다. 받기 trigger · rerun 은
    없다."""
    from capa_simulation.components import intro_summary

    names = intro_overlay.INTRO_VIDEO_NAMES
    assert names == _VIDEO_NAMES and len(set(names)) == len(names)
    _demo_videos(tmp_path, monkeypatch)
    assert intro_overlay.intro_videos() == _VIDEO_LIST
    assert intro_overlay._data()["videos"] == _VIDEO_LIST
    (tmp_path / f"{names[0]}.mp4").unlink()
    assert intro_overlay.intro_videos() == _VIDEO_LIST[1:]
    for name in names[1:]:
        (tmp_path / f"{name}.mp4").unlink()
    assert intro_overlay._data()["videos"] == []
    assert not hasattr(intro_summary, "teaser_payload")
    assert "teaser" not in intro_summary._JS and "__capaTeaser" not in intro_summary._JS
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert "setTeaser" not in js and "__capaTeaser" not in js
    assert "let films = (Array.isArray(data.videos) ? data.videos : [])" in js


def test_every_grade_gets_the_intro_videos_on_the_operational_server(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """운영 서버(통합인증 켜짐)에서도 등급과 상관없이 누구에게나 바탕 영상이 있다(2026-12-02 사용자
    결정 — 2026-11-24 「운영 서버의 Introduce 는 개발자에게만」 을 거뒀다). 「이 등급으로 보기」 ·
    운영 + 통합인증 꺼짐 · 운영 아님도 같다 — 구현 중 화면 숨김(`screen.unfinished`)과 묶이지
    않는다."""
    from grade_support import as_grade, operational_sso_off, preview, unrestricted

    from capa_simulation.components import sso_identity

    _demo_videos(tmp_path, monkeypatch)
    for grade in (grades.VIEWER, grades.EDITOR, grades.MANAGER, grades.DEVELOPER):
        as_grade(monkeypatch, grade)
        assert intro_overlay._data()["videos"] == _VIDEO_LIST, grade
    as_grade(monkeypatch, grades.EDITOR)
    assert sso_identity.unfinished_hidden()
    assert intro_overlay._data()["videos"] == _VIDEO_LIST
    preview(monkeypatch, grades.MANAGER)
    assert intro_overlay._data()["videos"] == _VIDEO_LIST
    operational_sso_off(monkeypatch)
    assert intro_overlay._data()["videos"] == _VIDEO_LIST
    unrestricted(monkeypatch)
    assert intro_overlay._data()["videos"] == _VIDEO_LIST
    assert "grade_hooks" not in intro_overlay.__dict__


_PICK_RUNNER = """
const LAST_CLIP_KEY = "capa-intro-last-clip";
const asked = new Set();
const store = { value: null };
const window = {
  localStorage: {
    getItem: (key) => { asked.add(key); return store.value; },
    setItem: (key, value) => { store.value = value; },
  },
};
PICK
const list = [{ video: "a" }, { video: "b" }, { video: "c" }];
store.value = "b";
const seen = new Set();
for (let i = 0; i < 300; i += 1) seen.add(pickClip(list).video);
store.value = "a";
const single = pickClip([{ video: "a" }]).video;
store.value = "zz";
const fresh = new Set();
for (let i = 0; i < 300; i += 1) fresh.add(pickClip(list).video);
store.value = "a";
const next = new Set();
for (let i = 0; i < 300; i += 1) next.add(pickClip(list, "c").video);
window.localStorage = { getItem: () => { throw new Error("blocked"); } };
const blocked = pickClip(list) !== null;
console.log(JSON.stringify({
  seen: [...seen].sort(), single, fresh: [...fresh].sort(), next: [...next].sort(), blocked,
  empty: pickClip([]), asked: [...asked],
}));
"""


def test_the_cover_picks_a_random_video_but_not_the_one_seen_last() -> None:
    """처음 거는 편은 목록에서 무작위이되, 둘 이상이면 이 브라우저가 바로 전에 띄운 편
    (`localStorage` `capa-intro-last-clip`)은 뺀다(2026-12-02 사용자 결정 — 권장안 「직전 제외
    무작위」). 받지 못한 편을 건너뛸 때는 그 편(`current`)을 뺀다. 한 편뿐이면 그것을,
    저장소를 못 쓰면 그냥 무작위로 고른다. 바탕에 거는 순간 그 편을 「봤다」 로 적는다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert 'const LAST_CLIP_KEY = "capa-intro-last-clip";' in js
    pick = _between(js, "function pickClip(list, current) {", "// 「다음 영상」 · 로딩 중")
    out = run_js_json(_PICK_RUNNER.replace("PICK", pick), what="소개 영상 고르기 시험")
    assert out["seen"] == ["a", "c"]
    assert out["single"] == "a"
    assert out["fresh"] == ["a", "b", "c"]
    assert out["next"] == ["a", "b"]
    assert out["blocked"] is True
    assert out["empty"] is None
    assert out["asked"] == ["capa-intro-last-clip"]
    load = _between(js, "function loadFilm(next) {", "function playFilm() {")
    assert load.index("backdrop.src = cut.src;") < load.index("rememberClip();")
    remember = _between(js, "function rememberClip() {", "function clipReady() {")
    assert "window.localStorage.setItem(LAST_CLIP_KEY, film.video);" in remember
    assert "pickClip(" not in remember and "setItem" not in pick


_FOLLOW_RUNNER = """
FOLLOW
const list = [{ video: "a" }, { video: "b" }, { video: "c" }];
let at = "b";
const tour = [];
for (let i = 0; i < 4; i += 1) { at = followingClip(list, at).video; tour.push(at); }
console.log(JSON.stringify({
  tour, lost: followingClip(list, "zz").video, single: followingClip([{ video: "a" }], "a").video,
  empty: followingClip([], "a"),
}));
"""


def test_next_video_goes_down_the_list_in_order() -> None:
    """「다음 영상」(과 로딩 중 한 편이 끝나 넘어갈 때)은 무작위가 아니라 목록(`INTRO_VIDEOS`)
    차례로 지금 편의 다음 편이고 끝에서는 처음으로 돈다 — 처음 거는 편만 무작위다(2026-12-16 사용자
    요청). 지금 편이 목록에 없으면 첫 편, 한 편뿐이면 그 편이다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    follow = _between(js, "function followingClip(list, current) {", "// 바탕에 건 편을")
    out = run_js_json(
        _FOLLOW_RUNNER.replace("FOLLOW", follow),
        what="다음 영상 차례 시험",
    )
    assert out == {"tour": ["c", "a", "b", "c"], "lost": "a", "single": "a", "empty": None}
    nxt = _between(js, "function nextFilm() {", "function setLook(look) {")
    assert "const next = followingClip(films, film.video);" in nxt
    assert "pickClip(" not in nxt and "Math.random" not in follow
    assert "nextFilm();" in _between(js, "function filmReachedEnd() {", "function repeatFilm() {")
    assert 'filmNext.addEventListener("click", () => nextFilm());' in js


def test_introduce_opens_the_video_inside_the_overlay_and_closes_back_to_the_cover() -> None:
    """단추 줄의 크게 보기와 셋째 단추 Introduce 는 바탕에 건 편을 오버레이 안 전체 화면 틀에 소리와
    함께 띄운다(2026-12-01 — 틀 · 원형 펼침 · 머리 ← + Home 은 2026-10-19 결정 그대로). 바탕이
    돌던 자리에서 이어 보고 엔드 카드까지 끝까지 본다. 틀이 덮은 동안 장면은 쉰다. ← · Esc 는 원이
    그 단추로 접히며 커버로, 틀 머리 Home 은 그 단추에서 곧장 앱으로 간다. 셋 모두 틀의 재생을
    멈추고 본 자리를 바탕에 넘긴다 — 엔드 카드를 지났으면 바탕도 그 편이 끝난 것으로 본다
    (`filmReachedEnd` — 로딩 중이면 다음 편, 그 뒤면 처음부터)."""
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    actions = html[html.index('<div class="actions">') : html.index('<p class="hint"')]
    assert actions.index("btn summary") < actions.index("btn introduce")
    assert '<div class="teaser" hidden>' in html
    assert (
        '<video class="deck" controls playsinline preload="none" disablepictureinpicture></video>'
        in html
    )
    assert "<iframe" not in html
    head = html[html.index('<div class="teaser-head">') :]
    assert head.index("teaser-back") < head.index("teaser-detail")
    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\.teaser\[hidden\] \{\s*display: none;", css)
    assert re.search(r"\.btn\.introduce:disabled \.play \{\s*display: none;", css)

    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    shown = _between(js, "// Introduce 도 들어갈 수 있을 때 선다", "let reasonText")
    assert "const showIntroduce = can && clipReady();" in shown
    assert "teaserDetail.disabled = !can;" in js
    opener = _between(
        js, "async function openTeaser(origin = introduceButton) {", "// 전체 화면 틀 → 커버."
    )
    assert 'if (busy || mode !== "intro" || !clipReady()) return;' in opener
    assert "const from = backdrop.ended ? 0 : backdrop.currentTime || 0;" in opener
    assert opener.index("pauseFilm();") < opener.index("deckVideo.play()")
    assert "deckVideo.src = film.video;" in opener
    assert "deckVideo.muted = false;" in opener
    assert 'mode = "teaser";' in opener
    assert "clipPath: `circle(0px at ${x}px ${y}px)`" in opener
    assert 'sceneHandle.post({ type: "pause" })' in opener
    pauser = _between(js, "function pauseTeaser() {", "async function openTeaser(")
    assert "deckVideo.pause();" in pauser
    assert "if (past) filmReachedEnd();" in pauser
    assert "nextFilm" not in pauser
    assert "backdrop.currentTime = deckVideo.currentTime;" in pauser
    closer = _between(js, "async function closeTeaser(instant = false) {", "/* ----")
    assert closer.index("pauseTeaser();") < closer.index("teaserLayer.hidden = true;")
    assert 'sceneHandle.post({ type: "resume", ...size() });' in closer
    assert closer.index('mode = "intro";') < closer.index("if (!instant) resumeFilm();")
    assert "opener.focus({ preventScroll: true });" in closer
    assert 'else if (mode === "teaser" && event.key === "Escape") closeTeaser();' in js
    assert "toDetail(teaserDetail)" in js
    assert 'introduceButton.addEventListener("click", () => openTeaser(introduceButton));' in js
    assert 'filmExpand.addEventListener("click", () => openTeaser(filmExpand));' in js
    leaving = _between(js, "async function toDetail(origin = detail) {", "function hide() {")
    assert leaving.index("pauseFilm();") < leaving.index('if (mode === "teaser") pauseTeaser();')
    assert "const radius = holeAt(origin);" in js
    hide = _between(js, "function hide() {", "mark.cancel();")
    assert hide.index("pauseFilm();") < hide.index("teaserLayer.hidden = true;")
    assert "deckVideo.pause();" in hide
    assert '"button, [href], input, select, textarea, video[controls], [tabindex]"' in js


_FILM_END_RUNNER = """
const log = [];
const state = { enter: false, films: 2, clip: true, mode: "intro", seekFails: false };
const backdrop = {
  _t: 30.5,
  get currentTime() { return this._t; },
  set currentTime(v) {
    if (state.seekFails) throw new Error("no metadata");
    this._t = v;
    log.push("seek:" + v);
  },
};
let mode = "intro";
const clipReady = () => state.clip;
const canEnter = () => state.enter;
const nextFilm = () => log.push("next");
const playFilm = () => log.push("play");
let films = [];
let film = null;
END
REPEAT
const run = (setup) => {
  log.length = 0;
  backdrop._t = 30.5;
  setup();
  films = Array.from({ length: state.films }, (_, i) => ({ video: "v" + i }));
  mode = state.mode;
  filmReachedEnd();
  return [...log];
};
console.log(JSON.stringify({
  loading: run(() => Object.assign(state, { enter: false, films: 2, clip: true, mode: "intro" })),
  entered: run(() => Object.assign(state, { enter: true })),
  single: run(() => Object.assign(state, { enter: false, films: 1 })),
  teaser: run(() => Object.assign(state, { enter: true, films: 2, mode: "teaser" })),
  broken: run(() => Object.assign(state, { mode: "intro", clip: false })),
  noSeek: run(() => Object.assign(state, { clip: true, seekFails: true })),
  lit: run(() => {
    Object.assign(state, { enter: true, films: 2, seekFails: false });
    film = { video: "v1", start: 0.25 };
  }),
}));
"""


def test_after_loading_the_backdrop_repeats_the_film_instead_of_moving_on() -> None:
    """바탕의 한 편이 끝났을 때(엔드 카드 앞 `until` · 끝 · 전체 화면 틀에서 끝까지 본 때) — 들어갈
    수 있게 되기 전(로딩 중)에는 다른 편으로 넘어가고, 그 뒤(`Home` 이 켜진 뒤 — 늦어서 먼저 들어갈
    수 있게 된 때도)에는 지금 편을 처음부터 다시 돈다(2026-12-08 결정 보드 2번 (나) — 누르려는 순간
    꼴이 바뀌지 않게, 다른 편은 「다음 영상」 으로만). 남은 편이 하나뿐이면 로딩 중에도 다시 돈다
    (엔드 카드에서 멈추지 않는다). 되감기는 엔드 카드 앞에서 하므로 맨 영상의 `loop` 를 쓰지 않고,
    커버가 보일 때만 이어 돈다(틀 · Summary 에서는 돌아올 때). 「다음 영상」 단추와 받지 못한 편의
    갈아 끼우기는 그대로 다른 편으로 간다. 옮겨 가는 동안(`busy` — Summary · Home · 틀 · 꼴 바꿈)의
    timeupdate · ended 는 받지 않는다 — 멈출 때 오는 timeupdate 가 떠나는 바탕을 다시 돌리거나 꼴을
    바꾸는 중 나가는 편을 되감던 것(독립 검토)."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    end = _between(js, "  function filmReachedEnd() {", "  // 지금 편을 처음(처음 도는 초")
    repeat = _between(js, "  function repeatFilm() {", "  // 바탕에서는 엔드 카드")
    out = run_js_json(
        _FILM_END_RUNNER.replace("END", end).replace("REPEAT", repeat),
        what="바탕 한 편 끝 시험",
    )
    assert out["loading"] == ["next"]
    assert out["entered"] == ["seek:0", "play"]
    assert out["single"] == ["seek:0", "play"]
    assert out["teaser"] == ["seek:0"]
    assert out["broken"] == []
    assert out["noSeek"] == ["play"]
    # 처음 도는 초가 있는 편(검은 화면에서 밝아지며 여는 지평선 둘)은 그 초로 되감는다.
    assert out["lit"] == ["seek:0.25", "play"]
    assert "const canEnter = () => (ready || fallback) && introDone;" in js
    timeupdate = _between(js, 'backdrop.addEventListener("timeupdate", () => {', "});")
    ended = _between(js, 'backdrop.addEventListener("ended", () => {', "});")
    for listener in (timeupdate, ended):
        assert 'mode === "intro" && !busy' in listener and "filmReachedEnd();" in listener
        assert "nextFilm" not in listener
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    backdrop = html[html.index('<video class="backdrop"') :]
    assert " loop" not in backdrop[: backdrop.index(">")]
    assert 'filmNext.addEventListener("click", () => nextFilm());' in js
    failed = _between(
        js, 'backdrop.addEventListener("error", () => {', "if (films.length) loadFilm("
    )
    assert "filmReachedEnd" not in failed and "loadFilm(pickClip(films, broken));" in failed


def test_the_cover_backdrop_plays_the_films_behind_the_entry_and_moves_on() -> None:
    """바탕 영상(2026-12-03 사용자 요청 — 오른쪽 카드가 아니라 커버 바탕에, 커버 인터페이스도 거기에
    맞춰서).

    - 영상은 커버 바탕 전체(`.intro-bg` 위 · 장면 캔버스 밑)이고 시작(begin) 때 드러난다 — 장면의
      원형 펼침이 웨이퍼 맵 대신 영상을 열고 글자 자리에 그늘을 얹는다. 넓은 화면의 배치 · 모양 ·
      그늘은 편마다다(꼴 — `test_each_film_brings_its_own_cover_look`).
    - 소리 없이 돈다(브라우저는 누르기 전에는 소리 없는 자동재생만 허락한다). 준비가 끝나도
      멈추지 않는다 — 한 편이 엔드 카드 앞(`until`)이나 끝에 닿으면 로딩 중에는 바로 전 편을 뺀
      다른 편으로 넘어가고(켜 둔 소리는 다음 편에도 잇는다), 들어갈 수 있게 된 뒤에는 그 편을
      처음부터 다시 돈다(`test_after_loading_the_backdrop_repeats_the_film_instead_of_moving_on`).
    - 단추 줄(몇째 편 점 · 소리 · 다음 영상 · 크게 보기)은 인트로 장면이 끝난 커버에서 떠오르고
      Summary 에서는 걷힌다.
    - 커버를 떠나면(Summary · Home · 감춤 · 전체 화면 틀) 멈추고 소리를 끈다. Summary 에서는 멈춘
      바탕이 무채색으로 가라앉고, 커버로 돌아오면 소리 없이 이어 돈다.
    - 동작 줄이기면 돌리지 않는다(첫 장면 그림). 받지 못한 편은 목록에서 빼고 다른 편을 걸고,
      하나도 못 받으면 바탕을 웨이퍼 맵으로 되돌리고 단추 줄과 Introduce 를 걷는다.
    """
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    assert (
        '<video class="backdrop" muted playsinline preload="auto" disablepictureinpicture '
        'aria-hidden="true" tabindex="-1"></video>' in html
    )
    assert html.index('<div class="intro-bg">') < html.index('<video class="backdrop"')
    assert html.index('<video class="backdrop"') < html.index('<canvas class="scene"')
    start = html.index('<div class="film" role="group" hidden>')
    bar = html[start : html.index('<div class="teaser"')]
    assert bar.index("film-dots") < bar.index("film-sound") < bar.index("film-next")
    assert bar.index("film-next") < bar.index("film-expand")
    assert "clip" not in html

    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\.backdrop \{[^}]*z-index: 1;[^}]*object-fit: cover;[^}]*opacity: 0;", css)
    assert re.search(r"\.stage\.film-on \.backdrop \{\s*opacity: 1;", css)
    assert re.search(r"\.stage\.summary \.backdrop \{\s*filter: grayscale\(1\);", css)
    assert "data-frame" not in css
    assert re.search(r"\.film\[hidden\],\s*\.stage\.summary \.film \{\s*display: none;", css)
    assert ".clip" not in css

    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    # 바탕은 장면이 원형 펼침을 처음 그린 프레임(`revealed`)에서 드러난다 — 워커가 막 뜨는 동안 맨
    # 영상이 그늘 없이 비치지 않게.
    begin = _between(js, "function begin() {", "/* ----")
    assert "film-on" not in begin and "revealFilm" not in begin
    reveal = _between(js, "function revealFilm() {", "// 단추 줄은")
    assert reveal.index('stage.classList.add("film-on");') < reveal.index("playFilm();")
    assert 'if (mode === "intro") playFilm();' in reveal
    assert "if (!clipReady() || reduce) return;" in _between(
        js, "function playFilm() {", "// 커버를 떠날 때"
    )
    assert 'm.type === "revealed"' in js and "revealFilm();" in js
    assert re.search(r"if \(rp > 0 && film && !revealSent\) \{\s*revealSent = true;", js)
    finished = _between(js, "function introFinished() {", "/* ----")
    assert finished.index("introDone = true;") < finished.index("showFilmBar();")
    nxt = _between(js, "function nextFilm() {", "// 점(지금 몇째 편)")
    assert "const next = followingClip(films, film.video);" in nxt
    assert "loadFilm(next);" in nxt
    assert "backdrop.muted = !audible;" in nxt
    assert "film.until && backdrop.currentTime >= film.until) filmReachedEnd();" in js
    assert 'if (mode === "intro" && !busy) filmReachedEnd();' in js
    pause = _between(js, "function pauseFilm() {", "// 커버로 돌아왔을 때")
    assert "backdrop.pause();" in pause and "backdrop.muted = true;" in pause
    to_summary = _between(js, "async function summaryFromEntry() {", "await handOffTitle();")
    assert "pauseFilm();" in to_summary
    back = _between(js, "function entryFromSummary() {", "async function openFromApp(")
    assert "resumeFilm();" in back and "showFilmBar();" in back
    failed = _between(
        js, 'backdrop.addEventListener("error", () => {', "if (films.length) loadFilm("
    )
    assert "films = films.filter((item) => item.video !== broken);" in failed
    assert 'sceneHandle.post({ type: "film", on: false, look: "", tone: "" });' in failed
    assert "delete stage.dataset.look;" in failed
    assert 'stage.classList.remove("film-on");' in failed
    # 장면은 영상이 있으면 원형 펼침 안쪽에 웨이퍼 맵 대신 그늘만 그린다.
    assert "film: films.length > 0," in js
    assert "dataset.frame" not in js
    back_fn = _between(js, "function drawBack(clock) {", "function drawFilmVeil() {")
    assert back_fn.index("if (!film) {") < back_fn.index("g.clearRect(0, 0, W, H);")
    assert "drawMap(clock);" in back_fn
    # 단추 줄 이름은 파이썬 한 곳(`text.film`)에서 온다.
    film_text = intro_overlay._data()["text"]["film"]
    assert set(film_text) == {"label", "sound_on", "sound_off", "next", "next_title", "expand"}
    assert film_text["sound_on"] == "소리 켜기" and film_text["next"] == "다음 영상"
    assert "clip" not in intro_overlay._data()["text"]


def test_each_film_brings_its_own_cover_look() -> None:
    """편마다 커버 꼴(2026-12-04 사용자 요청 「각 페이지별로 영상에 맞는 인터페이스 디자인이
    개별적으로 필요해보임. 버튼 구성과 타이틀만 유지한상태에서 위치, 형태 등등 자유롭게 변형해도
    좋으니 배경 영상과 어울리게」).

    - 꼴은 `INTRO_VIDEOS` 셋째 칸이다 — 저녁 바다 `dusk`(화면 가득한 영상 가운데) · 밤 능선
      `night`(지평선 아래 땅에 선 줄) · 펠트 `felt` 와 픽셀 `pixel`(커버 판이 비워 둔 자리 —
      `test_wide_screens_lay_the_cover_cut_and_anchor_the_cover_in_its_empty_area`). JS 는 아는 꼴만
      받고 모르는 값은 꼴 없이(기본 배치) 선다.
    - 꼴 규칙은 넓은 화면(761px 이상)에서 영상이 선 동안(`film-on`)만 걸린다 — 좁은 화면 · 영상 없음
      · 받지 못한 편은 기본 배치다. HTML 은 하나라 단추 셋 · 타이틀 · 단계 막대 · 상태 줄은 꼴마다
      같다.
    - 판(`.plate` — 밤 능선의 눈금 선)은 `.main` 의 첫 아이라 글자와 함께 떠오르고 Summary 로 갈 때
      옅어진다.
    - 장면은 꼴을 받아(`film` 메시지의 `look`) 넓은 화면의 그늘을 꼴마다 그린다. 저녁 바다도 밤
      능선처럼 영상이 화면 위끝부터 아래끝까지 보인다 — 위아래 검은 띠를 그리지 않고, 영상 단추
      줄은 오른쪽 위 심볼 줄에 선다(2026-12-15 사용자 「위아래가 짤려서 로고위치와 맞지 않음」).
    - 커버가 보이는 동안 꼴이 바뀌면 커버가 옅어진 뒤 편과 꼴을 함께 바꾸고 다시 선다 — 그동안
      누름을 받지 않는다. 다른 때(틀 · Summary · 떠나는 중 · 동작 줄이기 · 같은 꼴)는 바로 바꾼다.
    """
    looks = [look for _, _, look in intro_overlay.INTRO_VIDEOS]
    assert looks == ["felt", "dusk", "night", "pixel", "chip", "contour", "dots", "topo"]
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert f"const FILM_LOOKS = {json.dumps(looks)};" in js
    assert 'look: FILM_LOOKS.includes(item.look) ? item.look : "",' in js

    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    main = html[html.index('<section class="main">') : html.index("</section>")]
    assert main.splitlines()[1].strip() == '<div class="plate" aria-hidden="true"></div>'

    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert re.search(r"\.plate \{\s*display: none;", css)
    wide = css[
        css.index("/* ---------------------------------------------------------------- 편마다") :
    ]
    wide = wide[: wide.index("@keyframes caret")]
    assert wide.count("@media (min-width: 761px)") == 4
    selectors = [
        line.strip()
        for line in wide.splitlines()
        if line.strip().startswith(".") and line.rstrip().endswith(("{", ","))
    ]
    assert selectors
    assert all(
        sel.startswith(('.stage.film-on[data-look="', '.stage.film-on:is([data-look="'))
        for sel in selectors
    ), selectors
    for look in looks:
        assert f'[data-look="{look}"]' in wide
    # 머리 줄은 입장 화면에서만 펠트를 따른다(Summary 머리 줄은 기본). Summary 로 옮겨 간 Home 은
    # `.actions` 밖이다.
    assert '.stage.film-on[data-look="felt"]:not(.summary) .head .logo {' in wide
    assert '.stage.film-on[data-look="pixel"] .actions .btn .bg {' in wide
    assert "--bar" not in css
    # 영상 단추 줄 — 저녁 바다와 밤 능선은 심볼과 같은 줄(`.entry` 위 여백과 같은 값)이다.
    assert "padding: clamp(18px, 3vw, 36px) var(--side)" in css
    for look in ("dusk", "night", "topo"):
        film = _between(wide, f'.stage.film-on[data-look="{look}"] .film {{', "}")
        assert "top: clamp(18px, 3vw, 36px);" in film and "bottom: auto;" in film

    set_look = _between(js, "function setLook(look) {", "// 점(지금 몇째 편)")
    assert "stage.dataset.look = look;" in set_look
    assert 'sceneHandle.post({ type: "film", on: clipReady(), look: look || "",' in set_look
    assert 'tone: film ? film.look : "" });' in set_look
    assert "setLook(lookFor(film, coverFits(film)));" in _between(
        js, "function loadFilm(next) {", "function playFilm()"
    )
    nxt = _between(js, "function nextFilm() {", "function setLook(look) {")
    assert "|| swapping) return;" in nxt
    assert (
        'if (reduce || busy || mode !== "intro" || !filmShown || '
        'lookFor(next, coverFits(next)) === (stage.dataset.look || "")) {' in nxt
    )
    out_at = nxt.index("{ duration: LOOK_SWAP.outMs,")
    assert nxt.index("entry.inert = true;") < out_at < nxt.index("change();", out_at)
    # 다 옅어진 뒤 — 커버에 남아 있으면 편과 꼴을 바꾸고, 다시 서는 애니메이션을 건다.
    tail = nxt[out_at:]
    assert tail.index('if (mode !== "intro") {') < tail.index("change();")
    assert tail.index("change();") < tail.index("lookSwaps = parts.map")
    assert 'fill: "backwards"' in nxt and nxt.index("entry.inert = false;") > out_at
    assert "const LOOK_SWAP = { outMs: 240, inMs: 520 };" in js
    # 묶으면 초점이 걷힌다 — 커버 안에 있던 초점을 다시 선 뒤 되돌린다.
    assert nxt.index("const focused = shadow.activeElement;") < nxt.index("entry.inert = true;")
    assert "focused.focus({ preventScroll: true });" in nxt[nxt.index("entry.inert = false;") :]
    # 꼴 · 영상 표지가 바뀌면 글자 묶음 상자를 다음 프레임에 다시 잰다(첫 편도 — 그늘이 기본 배치
    # 자리에 남지 않게).
    assert "window.requestAnimationFrame(postTitleClear);" in _between(
        js, "function remeasure() {", "// 점(지금 몇째 편)"
    )
    assert "remeasure();" in set_look
    reveal = _between(js, "function revealFilm() {", "// 단추 줄은")
    assert reveal.index('stage.classList.add("film-on");') < reveal.index("remeasure();")
    to_summary = _between(js, "async function summaryFromEntry() {", "function snapToSummary()")
    assert 'anim($(".plate"), [{ opacity: 1 }, { opacity: 0 }]' in to_summary

    handler = _between(js, '} else if (m.type === "film") {', '} else if (m.type === "clear") {')
    assert 'if (typeof m.look === "string") filmLook = m.look;' in handler
    veil = _between(js, "function drawFilmVeil() {", "function narrowVeil() {")
    # 좁은 화면은 꼴보다 먼저 — 위쪽 안개에 글자가 서는 지형 편만 덮지 않는다.
    narrow = veil.index('if (filmTone !== "topo") narrowVeil();')
    assert veil.index("if (W <= 760) {") < narrow < veil.index("OPEN_LOOKS.includes(filmLook)")
    for look, fn in (("dusk", "duskVeil"), ("night", "nightVeil")):
        assert f'filmLook === "{look}") {fn}();' in veil
    # 펠트 · 픽셀은 커버 판 위에서만 걸리고, 판이 글자 자리를 비워 두고 둘레를 그려 그늘을 얹지
    # 않는다.
    assert "else if (OPEN_LOOKS.includes(filmLook)) {" in veil
    assert 'const OPEN_LOOKS = ["felt", "pixel", "chip", "dots", "topo"];' in js
    assert "else sideVeil();" in veil
    assert "const LOOK_DIM = { felt: 0, dusk: 0.24, night: 0.1, pixel: 0, chip: 0," in js
    # 저녁 바다 그늘은 화면 위끝에서 시작해 아래끝에서 끝난다 — 불투명한 띠를 그리지 않는다.
    dusk = _between(js, "function duskVeil() {", "function nightVeil() {")
    assert "g.createLinearGradient(0, 0, 0, reach)" in dusk
    assert "g.createLinearGradient(0, H, 0, H * 0.5)" in dusk
    assert "#000" not in dusk and "duskBar" not in js
    assert '"resize", "film", "clear"].includes(key)' in js


_COVER_RUNNER = """
const WIDE_QUERY = "(min-width: 761px) and (min-aspect-ratio: 5/4) and (max-aspect-ratio: 12/5)";
const LOOK_QUERY = "(min-width: 761px)";
const LABEL_QUERY = "(min-aspect-ratio: 7/5)";
const FIT_QUERY = "(min-width: 1024px) and (min-height: 576px) and (min-aspect-ratio: 5/4)";
const SPAN_QUERY = "(min-width: 761px) and (min-aspect-ratio: 5/4)";
const COVER_LOOKS = ["felt", "pixel"];
const WIDE_LOOKS = ["chip", "contour", "dots"];
const LABEL_LOOKS = ["chip"];
const FIT_LOOKS = ["felt"];
const queries = [WIDE_QUERY, LOOK_QUERY, LABEL_QUERY, FIT_QUERY, SPAN_QUERY];
const media = Object.fromEntries(queries.map((q) => [q, { matches: true }]));
const asked = [];
let reduce = false;
const window = { matchMedia: (query) => { asked.push(query); return media[query]; } };
FITS
const felt = { video: "a.mp4", cover: "a-cover.mp4", look: "felt" };
const pixel = { video: "p.mp4", cover: null, look: "pixel" };
const dusk = { video: "b.mp4", cover: null, look: "dusk" };
const chip = { video: "c.mp4", cover: null, look: "chip", plain: "c-plain.mp4" };
const dots = { video: "d.mp4", cover: null, look: "dots", plain: "d-plain.mp4" };
const topo = { video: "t.mp4", cover: null, look: "topo" };
const looks = () => [felt, pixel, dusk].map((f) => lookFor(f, coverFits(f)));
const fresh = () => [chip, dots, topo].map((f) => [lookFor(f, coverFits(f)), cutFor(f).src]);
const out = {};
out.wide = [coverFits(felt), coverFits(pixel), coverFits(dusk), ...looks()];
const pixelCut = { video: "p.mp4", cover: "p-cover.mp4", look: "pixel" };
media[FIT_QUERY].matches = false;
const feltSmall = coverFits(felt);
out.small = [feltSmall, lookFor(felt, feltSmall), cutFor(felt).src, coverFits(pixelCut)];
media[FIT_QUERY].matches = true;
media[WIDE_QUERY].matches = false;
const feltFlat = coverFits(felt);
out.flat = [feltFlat, lookFor(felt, feltFlat), cutFor(felt).src, coverFits(pixelCut)];
media[FIT_QUERY].matches = false;
const feltLow = coverFits(felt);
out.flatLow = [feltLow, lookFor(felt, feltLow), cutFor(felt).src, coverFits(pixelCut)];
media[FIT_QUERY].matches = true;
media[WIDE_QUERY].matches = true;
out.freshWide = fresh();
media[LABEL_QUERY].matches = false;
out.freshShort = fresh();
media[WIDE_QUERY].matches = false;
media[FIT_QUERY].matches = false;
media[SPAN_QUERY].matches = false;
out.tall = [coverFits(felt), ...looks()];
out.freshTall = fresh();
media[LOOK_QUERY].matches = false;
out.narrow = looks();
out.freshNarrow = fresh();
coverBroken.add("d-plain.mp4");
out.plainBroken = cutFor(dots).src;
media[WIDE_QUERY].matches = true;
media[LOOK_QUERY].matches = true;
media[SPAN_QUERY].matches = true;
media[FIT_QUERY].matches = true;
out.cuts = [cutFor(felt).src];
coverBroken.add("a-cover.mp4");
out.cuts.push(cutFor(felt).src);
out.broken = [coverFits(felt), lookFor(felt, coverFits(felt))];
out.none = [coverFits(null), lookFor(null, false)];
const posters = { poster: "s-poster.jpg", coverPoster: "s-cover-poster.jpg" };
const still = { video: "s.mp4", cover: "s-cover.mp4", look: "felt", ...posters };
const stills = { ...still, still: "s-still.jpg", coverStill: "s-cover-still.jpg" };
const pick = () => [cutFor(still).poster, cutFor(stills).poster];
out.posters = [pick()];
reduce = true;
out.posters.push(pick());
media[SPAN_QUERY].matches = false;
out.posters.push(pick());
out.asked = asked;
console.log(JSON.stringify(out));
"""


def test_wide_screens_lay_the_cover_cut_and_anchor_the_cover_in_its_empty_area(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """커버 판(2026-12-05 사용자 요청 「인터페이스가 영상 내 구성요소처럼 배치되서 어우러지게끔
    영상부터 다시 제작」 — 앞의 크림 카드 · 픽셀 창은 영상을 가리고 얹은 듯했다).

    - 펠트 · 픽셀은 같은 편의 커버 판(`INTRO_COVER_CUTS`)이 있어 넓은 화면의 바탕에 그 판을 깐다 —
      영상이 커버 글자 · 단추 자리를 비워 두고 둘레를 그린다(펠트: 편집기의 빈 미리보기 칸, 픽셀:
      타이틀 화면 왼쪽). 전체 화면 틀(Introduce · 크게 보기)은 원래 판이다. 두 판은 시각이 같아 틀과
      바탕이 자리를 주고받는다.
    - 커버 판 파일이 없으면 그 편의 값에 `cover` 를 싣지 않는다.
    - 커버 판은 넓고 5:4 보다 덜 세로로 긴 창(`WIDE_QUERY`)에서만 — 좁은 창 · 세로로 긴 창 · 이
      문서에서 받지 못한 판은 원래 판에 기본 배치(꼴 없음)다. 창이 그 경계를 넘나들면 돌던 자리 ·
      소리 · 재생을 이어 판을 갈아 끼운다. 커버 판을 받지 못하면 편을 빼지 않고 원래 판으로 갈아
      끼운다.
    - 글자 묶음과 단추 줄은 영상 좌표로 박는다 — 덮어 맞춘 영상의 그린 폭(`--fw`) · 한 영상
      픽셀(`--u`) · 왼쪽 위(`--fx` · `--fy`)를 CSS 가 셈하고, 가로로 잘릴 때 남기는 쪽(`--ax`)이
      영상의 `object-position` 과 같다(픽셀은 왼쪽 — 빈자리가 왼쪽).
    - 펠트는 덮지 않고 통째로 보이게 가운데 맞춘다(`contain` — `--fw` 가 min, 2026-12-16 사용자 요청
      「일정하게」) — 편집기가 영상 가장자리까지 차 있어 덮으면 창 비율 따라 머리 줄 · 타임라인이나
      왼쪽이 잘렸다. 남는 띠는 영상 가장자리 색을 늘여 잇고, 타이틀이 날아드는 영상 속 앱 이름 자리
      (`feltMarkRect`)도 같은 셈이다. 그 꼴은 판이 폭 1024px 아래로 줄지 않고 5:4 부터인 창
      (`FIT_QUERY` — 아주 납작한 창 포함)에서 서고, 그보다 작은 넓은 창은 커버 글자 · 단추가
      미리보기 칸을 넘어 커버 판에 기본 배치다.
    """
    assert intro_overlay.INTRO_COVER_CUTS == {
        "capa-launch": "capa-launch-cover",
        "capa-pixel": "capa-pixel-cover",
    }
    assert set(intro_overlay.INTRO_COVER_CUTS) <= set(intro_overlay.INTRO_VIDEO_NAMES)
    _demo_videos(tmp_path, monkeypatch, names=(*_VIDEO_NAMES, "capa-launch-cover"))
    entries = {
        e["video"].rsplit("/", 1)[1].split("?", 1)[0]: e for e in intro_overlay.intro_videos()
    }
    assert entries["capa-launch.mp4"]["cover"] == _demo_url("capa-launch-cover")
    assert entries["capa-launch.mp4"]["cover_poster"] == (
        _url(intro_overlay.INTRO_VIDEO_DIR / "capa-launch-cover-poster.jpg")
    )
    assert "cover" not in entries["capa-pixel.mp4"]
    assert "cover" not in entries["capa-fable-dusk.mp4"]

    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert (
        'const WIDE_QUERY = "(min-width: 761px) and (min-aspect-ratio: 5/4) and '
        '(max-aspect-ratio: 12/5)";' in js
    )
    assert 'const LOOK_QUERY = "(min-width: 761px)";' in js
    assert 'const COVER_LOOKS = ["felt", "pixel"];' in js
    assert "cover: item.cover ? String(item.cover) : null," in js
    assert "coverPoster: item.cover_poster ? String(item.cover_poster) : null," in js
    fits = _between(js, "const wide = typeof window.matchMedia", "// 지금 편을 다른 판")
    out = run_js_json(_COVER_RUNNER.replace("FITS", fits), what="커버 판 고르기 시험")
    # 넓은 창: 펠트는 커버 판 위에 꼴, 커버 판 파일이 없는 픽셀은 꼴 없음(원래 판에 기본 배치),
    # 지평선은 꼴.
    assert out["wide"] == [True, False, False, "felt", "", "dusk"]
    # 펠트 커버 판은 통째로 맞춘다 — 판이 1024px 아래로 줄어드는 작은 넓은 창(`FIT_QUERY` 밖)은 커버
    # 판을 꼴 없이(원래 판 미리보기의 큰 글자가 커버 타이틀과 겹치지 않게), 잘리지 않으니 아주
    # 납작한 창(`WIDE_QUERY` 밖 · `FIT_QUERY` 안)에서는 꼴까지. 덮어 맞추는 픽셀은 `WIDE_QUERY`
    # 만 본다.
    assert out["small"] == [True, "", "a-cover.mp4", True]
    assert out["flat"] == [True, "felt", "a-cover.mp4", False]
    # 낮고 아주 납작한 창(`FIT_QUERY` · `WIDE_QUERY` 밖, `SPAN_QUERY` 안)도 커버 판을 꼴 없이 —
    # 원래 판 미리보기의 큰 글자가 커버 타이틀과 겹치지 않게.
    assert out["flatLow"] == [True, "", "a-cover.mp4", False]
    # 세로로 긴 창: 커버 판 없이 원래 판 — 펠트 · 픽셀은 꼴 없음, 지평선은 꼴.
    assert out["tall"] == [False, "", "", "dusk"]
    # 좁은 창: 꼴과 상관없이 한 배치.
    assert out["narrow"] == ["", "", ""]
    assert out["broken"] == [False, ""]
    assert out["cuts"] == ["a-cover.mp4", "a.mp4"]
    # 영상 좌표에 박은 새 꼴은 넓은 창의 비율 안에서만 선다. 타이틀을 영상이 그리는 편이 꼴 없이
    # 서면 글자 없는 판을 깐다(커버 글자 타이틀과 겹치지 않게) — 그 판을 받지 못하면 원래 판이다.
    assert out["freshWide"] == [["chip", "c.mp4"], ["dots", "d.mp4"], ["topo", "t.mp4"]]
    # 칩은 이름표가 들어오지 않는 좁은 비율(7:5 아래)에서 꼴은 두고 글자 없는 판을 깐다.
    assert out["freshShort"] == [["chip", "c-plain.mp4"], ["dots", "d.mp4"], ["topo", "t.mp4"]]
    assert out["freshTall"] == [["", "c-plain.mp4"], ["", "d-plain.mp4"], ["topo", "t.mp4"]]
    assert out["freshNarrow"] == [["", "c-plain.mp4"], ["", "d-plain.mp4"], ["", "t.mp4"]]
    assert out["plainBroken"] == "d.mp4"
    assert out["none"] == [False, ""]
    # 동작 줄이기에서는 그 판의 정지 그림이 있으면 첫 장면 그림 대신 건다(커버 판 · 원래 판 따로).
    assert out["posters"] == [
        ["s-cover-poster.jpg", "s-cover-poster.jpg"],
        ["s-cover-poster.jpg", "s-cover-still.jpg"],
        ["s-poster.jpg", "s-still.jpg"],
    ]
    assert sorted(set(out["asked"])) == sorted(
        {
            "(min-width: 761px)",
            "(min-width: 761px) and (min-aspect-ratio: 5/4) and (max-aspect-ratio: 12/5)",
            "(min-aspect-ratio: 7/5)",
            "(min-width: 1024px) and (min-height: 576px) and (min-aspect-ratio: 5/4)",
            "(min-width: 761px) and (min-aspect-ratio: 5/4)",
        }
    )
    assert (
        'const FIT_QUERY = "(min-width: 1024px) and (min-height: 576px) and '
        '(min-aspect-ratio: 5/4)";' in js
    )
    assert 'const FIT_LOOKS = ["felt"];' in js
    assert "watch(fitWide, true);" in js and "watch(fitWide, false);" in js
    assert 'const SPAN_QUERY = "(min-width: 761px) and (min-aspect-ratio: 5/4)";' in js
    assert "watch(spanWide, true);" in js and "watch(spanWide, false);" in js
    load = _between(js, "function loadFilm(next) {", "function playFilm()")
    assert "setLook(lookFor(film, coverFits(film)));" in load
    assert "const cut = cutFor(film);" in load and "backdrop.src = cut.src;" in load
    swap = _between(js, "function swapCut() {", "function playFilm()")
    assert 'if (!clipReady() || mode !== "intro") return;' in swap
    assert "const at = cutRestore ? cutRestore.at : backdrop.currentTime || 0;" in swap
    assert "backdrop.src = want;" in swap and "backdrop.muted = muted;" in swap
    # 받기 전에 다시 바뀌거나 편이 바뀌면 옛 자리 잇기를 걷는다 — 판이 다르면 잇지 않고, 커버를
    # 떠났으면 돌리지 않는다.
    assert "dropCutRestore();" in swap
    assert 'if (!pending || backdrop.getAttribute("src") !== pending.want) return;' in swap
    assert 'if (pending.playing && mode === "intro" && !busy) playFilm();' in swap
    assert "dropCutRestore();" in load
    assert 'query.addEventListener("change", onWide);' in js
    assert "if (offWide) offWide();" in _between(js, "api.stop = () => {", "const anim = ")
    resume = _between(js, "function resumeFilm() {", "// 시작(begin)에는")
    assert resume.index("swapCut();") < resume.index("playFilm();")
    failed = _between(js, 'backdrop.addEventListener("error", () => {', "const broken = film")
    assert "if (film && src && (src === film.cover || src === film.plain)) {" in failed
    assert "coverBroken.add(src);" in failed and "swapCut();" in failed
    pause = _between(js, "function pauseTeaser() {", "// 커버 → 전체 화면 틀.")
    assert 'if (film && deckVideo.getAttribute("src") === film.video) {' in pause
    opener = _between(js, "async function openTeaser(", "async function closeTeaser(")
    assert "deckVideo.src = film.video;" in opener

    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    wide_css = css[
        css.index("/* ---------------------------------------------------------------- 편마다") :
    ]
    assert re.search(
        r'\.stage\.film-on\[data-look="felt"\],\s*\.stage\.film-on\[data-look="pixel"\],\s*'
        r'\.stage\.film-on\[data-look="chip"\],\s*\.stage\.film-on\[data-look="contour"\],\s*'
        r'\.stage\.film-on\[data-look="dots"\],\s*\.stage\.film-on\[data-look="topo"\] \{\s*'
        r"--fw: max\(100vw, calc\(100vh \* 16 / 9\)\);\s*--u: calc\(var\(--fw\) / 1920\);\s*"
        r"--fx: calc\(\(100vw - var\(--fw\)\) \* var\(--ax\)\);\s*"
        r"--fy: calc\(\(100vh - var\(--fw\) \* 9 / 16\) / 2\);",
        wide_css,
    )
    assert "object-position: calc(var(--ax) * 100%) 50%;" in wide_css
    assert (
        '\n  .stage.film-on[data-look="pixel"] {\n    --ax: 0;\n  }' in wide_css
        and '\n  .stage.film-on[data-look="felt"] {\n    --ax: 0.5;\n'
        "    --fw: min(100vw, calc(100vh * 16 / 9));\n  }"
        in wide_css
    )
    # 펠트의 `--fw: min` 은 같은 특이도의 공통 `max` 규칙보다 뒤에 와야 이긴다 — 앞에 서면 글자 ·
    # 단추 자리가 덮어 맞춘 셈으로 돌아가 통째로 맞춘 영상과 어긋난다.
    assert wide_css.index("--fw: max(100vw, calc(100vh * 16 / 9));") < wide_css.index(
        "--fw: min(100vw, calc(100vh * 16 / 9));"
    )
    felt_fit = wide_css[wide_css.index('\n  .stage.film-on[data-look="felt"] .backdrop {') :]
    side = felt_fit.split("}", 1)[0]
    assert "object-fit: contain;" in side
    assert "left / 50% 100% no-repeat," in side and "right / 50% 100% no-repeat;" in side
    tall = felt_fit[felt_fit.index("@media (max-aspect-ratio: 16/9) {") :].split("}", 1)[0]
    assert '.stage.film-on[data-look="felt"] .backdrop {' in tall
    assert "top / 100% 50% no-repeat," in tall and "bottom / 100% 50% no-repeat;" in tall
    load_w = wide_css[wide_css.index('\n  .stage.film-on[data-look="felt"] .load {') :]
    assert (
        "max-width: max(calc(640 * var(--u)), min(440px, calc(1080 * var(--u))));"
        in load_w.split("}", 1)[0]
    )
    # 여덟 편 점 줄이 단추 줄을 왼쪽으로 늘려 영상 머리 줄 캐릭터 위에 얹혀 — 펠트는 점을 걷는다.
    felt_dots = _between(wide_css, '\n  .stage.film-on[data-look="felt"] .film-dots {', "}")
    assert "display: none;" in felt_dots
    # 편집기가 1400px 아래로 그려지면 영상 단추 줄이 머리 줄 캐릭터를 덮어 그림만 남긴다.
    small_bar = css[
        css.index(
            "@media (min-width: 761px) and (max-width: 1399px), "
            "(min-width: 761px) and (max-height: 787px) {"
        ) :
    ]
    assert '.stage.film-on[data-look="felt"] .film-btn .txt {\n    display: none;' in small_bar
    mark = _between(js, "function feltMarkRect() {", "async function handOffTitle() {")
    assert "const fw = Math.min(w, (h * 16) / 9);" in mark and "const fx = (w - fw) / 2;" in mark
    for look, slot, bar in (
        ("felt", (672, 140, 1080, 684), (114, 1800)),
        ("pixel", (96, 300, 684, 620), (126, 1824)),
    ):
        main = wide_css[
            wide_css.index(f'\n  .stage.film-on[data-look="{look}"] .main {{\n    left:') :
        ]
        main = main.split("}", 1)[0]
        x, y, w, h = slot
        assert f"left: calc(var(--fx) + {x} * var(--u));" in main, look
        assert f"top: calc(var(--fy) + {y} * var(--u));" in main, look
        assert f"width: calc({w} * var(--u));" in main, look
        assert f"height: calc({h} * var(--u));" in main, look
        film = wide_css[wide_css.index(f'.stage.film-on[data-look="{look}"] .film {{') :]
        film = film.split("}", 1)[0]
        top, right = bar
        assert f"top: max(8px, calc(var(--fy) + {top} * var(--u) - 17px));" in film, look
        assert f"right: max(8px, calc(100vw - var(--fx) - {right} * var(--u)));" in film, look


def test_the_four_looping_films_place_or_draw_the_title() -> None:
    """새 편 넷(2026-12-15 사용자 요청 「칩, 윤곽, 망점, Topographic 이렇게 4개 진행해보자」 —
    타이틀 배너와 영상 속 문구가 겹치지 않게, 윤곽 · 망점은 영상 속 글자를 타이틀과 합치고, 지형은
    바탕으로 깔고 타이틀을 그 위에).

    - 넷 다 초가 0 이다 — 끝이 처음으로 이어져 엔드 카드가 없고, 들어갈 수 있게 된 뒤(또는 한
      편뿐이면)에는 되감지 않고 브라우저가 이어 돌린다.
    - 칩 · 지형은 HTML 타이틀이 먹색으로 영상 속 빈 면(왼쪽 · 안개)에 선다. 윤곽 · 망점은 타이틀을
      영상이 그려 HTML 타이틀을 자리 없이 감춘다 — 지우지 않는다(대화 상자의 이름이다). 떠날 때
      날아갈 글자가 없어 넘겨주기를 건너뛰고 머리 줄 라벨은 Summary 가 조립될 때 떠오른다.
    - 윤곽은 단추가 서는 아래쪽과 머리 줄에만 그늘을 얹고, 나머지 셋은 얹지 않는다.
    """
    loops = {name: look for name, until, look in intro_overlay.INTRO_VIDEOS if not until}
    assert loops == {
        "capa-chip": "chip",
        "capa-contour": "contour",
        "capa-dots": "dots",
        "capa-topo": "topo",
    }
    assert intro_overlay.INTRO_PLAIN_CUTS == {
        "capa-chip": "capa-chip-plain",
        "capa-contour": "capa-contour-plain",
        "capa-dots": "capa-dots-plain",
    }
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    assert 'const WIDE_LOOKS = ["chip", "contour", "dots"];' in js
    assert 'const FILM_TITLE_LOOKS = ["contour", "dots"];' in js
    assert 'const LABEL_QUERY = "(min-aspect-ratio: 7/5)";' in js
    assert 'const LABEL_LOOKS = ["chip"];' in js
    assert "deckVideo.loop = !film.until;" in js
    update = _between(js, 'backdrop.addEventListener("timeupdate", () => {', "});")
    assert "backdrop.loop = !!film && !film.until && (canEnter() || films.length < 2);" in update
    hand = _between(js, "async function handOffTitle() {", "// Home 이 심볼")
    assert "brandLate = !!filmMark || inFilm;" in hand
    # 윤곽 · 망점은 커버 머리 심볼이 내내 보인다 — Summary 조립 때 라벨만 늦게 띄우고 심볼은 다시
    # 띄우지 않는다(다시 띄우면 지연 동안 투명도 0 에 붙잡혀 꺼졌다 켜진다). 펠트만 심볼도 늦다.
    assert "logoLate = !!filmMark;" in hand and "logoLate = !!filmMark || inFilm" not in hand
    late = _between(js, "if (brandLate) {", "anim(asof,")
    assert (
        'const late = logoLate ? [$(".head > .brand"), $(".head > .logo")] : [$(".head > .brand")];'
    ) in late
    assert "late.forEach((el) =>" in late and late.count('".head > .logo"') == 1
    # 펠트는 커버 심볼을 CSS 로 감춰 두어 Summary 가 되는 순간 드러난다 — 떠오를 때까지 투명하게
    # 쥐었다가 떠오르기가 시작되면 걷는다(쥐지 않으면 잠깐 보였다 꺼졌다 떠오른다).
    entry = _between(js, "async function summaryFromEntry() {", "if (brandLate) {")
    assert entry.index('stage.classList.add("summary");') < entry.index(
        'const logoHold = logoLate ? $(".head > .logo").animate([{ opacity: 0 }, { opacity: 0 }]'
    )
    assert late.index("late.forEach((el) =>") < late.index("if (logoHold) logoHold.cancel();")
    assert hand.index("if (inFilm) return;") < hand.index("title.getBoundingClientRect()")
    veil = _between(js, "function drawFilmVeil() {", "function narrowVeil() {")
    assert 'filmLook === "contour") contourVeil();' in veil

    # 꼴이 서지 않는 창에서는 글자 자리를 그 편의 바탕색으로 덮고(밝은 영상이 잿빛이 되지 않게)
    # 글자색도 그 위에 맞춘다 — 어두운 윤곽만 장면 바탕색이다.
    tones = _between(js, "const VEIL_TONE = {", "};")
    assert [key for key in loops.values() if f"{key}: [" in tones] == ["chip", "dots", "topo"]
    side = _between(js, "function narrowVeil() {", "function topVeil(")
    assert "rgba(surface," not in side and side.count("const tone = veilTone();") == 2

    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    ink = _between(
        css,
        '\n.stage.film-on:is([data-film="chip"], [data-film="topo"]) .main {',
        "}",
    )
    assert "--text: #14202b;" in ink and "text-shadow: none;" in ink
    cream = _between(css, '\n.stage.film-on[data-film="dots"] .main {', "}")
    assert "--text: #fff3dc;" in cream
    low = _between(css, "@media (min-width: 761px) and (max-height: 600px) {", "\n}\n")
    assert ".film-dots {" in low and "display: none;" in low
    assert '[data-look="chip"] .film-btn .txt {' in low
    # 단계 이름(글자 크기 고정)이 말줄임으로 잘리지 않게 펠트처럼 바닥 440px 까지 편다 — 칩은 오른쪽
    # 그림에 닿는 좁은 창에서 긴 이름 칸만 넓힌다.
    centre = _between(
        css,
        '.stage.film-on:is([data-look="topo"], [data-look="contour"], [data-look="dots"]) .load {',
        "}",
    )
    assert "width: max(calc(600 * var(--u)), min(440px, calc(1080 * var(--u))));" in centre
    chip_load = _between(css, '.stage.film-on[data-look="chip"] .load {', "}")
    assert "max-width: max(calc(600 * var(--u)), min(440px, calc(1080 * var(--u))));" in chip_load
    chip_steps = _between(css, '.stage.film-on[data-look="chip"] .steps {', "}")
    assert "grid-template-columns: repeat(6, minmax(max-content, 1fr));" in chip_steps
    hidden = _between(
        css,
        '.stage.film-on:is([data-look="contour"], [data-look="dots"]) .title {',
        "}",
    )
    assert "clip-path: inset(50%);" in hidden and "display: none" not in hidden
    html = (ASSETS / "intro.html").read_text(encoding="utf-8")
    assert 'aria-labelledby="capa-intro-title"' in html + js
    for look, slot in (
        ("chip", (None, 250, 684, 580)),
        ("topo", (440, 150, 1040, 500)),
        ("contour", (None, 752, None, None)),
        ("dots", (None, 704, None, None)),
    ):
        rules = css.split(f'\n  .stage.film-on[data-look="{look}"] .main {{\n')[1:]
        main = next(r for r in (rule.split("}", 1)[0] for rule in rules) if "top: calc(" in r)
        for prop, base, value in zip(
            ("left", "top", "width", "height"),
            ("var(--fx) + ", "var(--fy) + ", "", ""),
            slot,
            strict=True,
        ):
            if value is not None:
                assert f"{prop}: calc({base}{value} * var(--u));" in main, (look, prop)
    # 칩은 좁은 창에서 왼쪽 빈 면을 영상 좌표 100 까지 잘라 오른쪽 그림을 더 보이고, 타이틀도 그만큼
    # 따라간다 — 영상의 자리와 글자의 자리가 같은 `--fx` 를 쓴다.
    crop = "--fx: calc(-1 * clamp(0px, calc(1600 * var(--u) - 100vw), calc(100 * var(--u))));"
    assert crop in css
    assert "object-position: var(--fx) 50%;" in css
    assert "left: calc(96 * var(--u) + 0.4 * var(--fx));" in css


def test_the_cover_review_fixes_hold() -> None:
    """2026-12-06 코드 검토(독립 검토자 · 반박 검증)에서 남은 결함을 고친 자리.

    - 꼴이 바뀌어 옅어졌다 다시 서는 동안은 `busy` 다 — 묶인 커버에서 초점이 body 로 빠져 Enter 가
      Home 으로 읽혔다. 그 사이 커버를 떠났으면 편을 바꾸지 않고 묶음을 푼다.
    - 틀(Introduce · 크게 보기)을 닫으면 연 단추의 지금 자리로 접고, 커버로 돌아온 뒤 장면 그늘의
      자리를 다시 잰다. Summary 에서 돌아올 때도 글자가 다 선 뒤 한 번 더 잰다.
    - Summary 가 밝은 펠트 편을 짙게(0.97) 덮는 것은 배치 꼴이 아니라 그 편의 꼴(`tone`)을 본다 —
      원래 판 · 좁은 화면에서도.
    - 펠트 커버 판에서는 타이틀이 영상 머리 줄의 앱 이름 자리로 들어가고, 커버 라벨 · 심볼은 Summary
      가 조립될 때 떠오른다(영상 속 앱 이름 위에 겹쳐 튀어나왔다).
    - 픽셀 꼴의 멈춘 단계는 실패 색이고, 꼴마다 Summary · Introduce 의 올림 색이 남는다. 픽셀 단추는
      빈자리 폭에 맞춰 영상 픽셀로 줄어든다. 밤 능선은 1400px 아래에서 쌓인다(그보다 좁으면 둘째
      줄이 한 줄로 들지 않았다).
    """
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    nxt = _between(js, "function nextFilm() {", "function setLook(look) {")
    assert nxt.index("busy = true;") < nxt.index("entry.inert = true;")
    after = nxt[nxt.index("Promise.all(lookSwaps") :]
    assert after.index('if (mode !== "intro") {') < after.index("change();")
    assert after.count("busy = false;") == 2
    close = _between(js, "async function closeTeaser(", "/* ----")
    assert "teaserOpener.getBoundingClientRect()" in close
    assert close.index('mode = "intro";') < close.index("remeasure();")
    back = _between(js, "function entryFromSummary() {", "function holeAt(")
    assert "revealAnimations.get(part).finished" in back
    assert 'tone: film ? film.look : ""' in js
    assert 'if (typeof m.tone === "string") filmTone = m.tone;' in js
    assert "(DEEP_TONES.includes(filmTone) ? 0.97 : 0.94)" in js
    assert 'const DEEP_TONES = ["felt", "chip", "contour", "dots", "topo"];' in js
    hand = _between(js, "async function handOffTitle() {", "// Home 이 심볼")
    assert 'const filmMark = stage.dataset.look === "felt" ? feltMarkRect() : null;' in hand
    assert "const to = filmMark || brand.getBoundingClientRect();" in hand
    assert "if (filmMark) return;" in hand
    assert "if (brandLate) {" in _between(
        js, "async function summaryFromEntry() {", "function snapToSummary()"
    )

    css = (ASSETS / "intro.css").read_text(encoding="utf-8")
    assert '.stage.film-on[data-look="pixel"] .steps li.failed .track {' in css
    for look, buttons in (
        ("felt", ("summary",)),
        ("dusk", ("summary", "introduce")),
        ("pixel", ("summary", "introduce")),
    ):
        for button in buttons:
            hover = f".actions .btn.{button}:not(:disabled):hover .bg"
            assert f'.stage.film-on[data-look="{look}"] {hover}' in css
    assert "min-width: max(100px, calc(148 * var(--u)));" in css
    assert "@media (min-width: 761px) and (max-width: 1399px) {" in css


def _mp4_seconds(data: bytes) -> float:
    """MP4 의 `mvhd` 상자에서 길이(초)를 읽는다."""
    at = data.index(b"mvhd") + 4
    if data[at] == 1:
        scale = int.from_bytes(data[at + 20 : at + 24], "big")
        length = int.from_bytes(data[at + 24 : at + 32], "big")
    else:
        scale = int.from_bytes(data[at + 12 : at + 16], "big")
        length = int.from_bytes(data[at + 16 : at + 20], "big")
    return length / scale


def test_the_intro_videos_are_bundled_web_mp4s_served_from_static() -> None:
    """소개 영상은 저장소 `static/intro/` 의 MP4 와 첫 장면 그림 쌍이다 — 외부 요청 없이 사내
    오프라인에서 서고, Streamlit 정적 서빙(`app/static/…`, 문서 기준 상대 경로)으로 받는다. 웹용으로
    다시 묶어 `moov` 가 `mdat` 앞에 있어야(+faststart) 다 받기 전에 재생이 시작된다. 배포 ZIP 에
    실리므로 한 편 · 전체 크기 상한을 둔다(커버 판 둘을 더해 2026-12-06 에 16MB → 22MB, 새 편 넷과
    글자 없는 판 셋을 더해 2026-12-15 에 → 40MB). 정지 그림(`<판>-still.jpg`)은 첫 장면이 어두운
    픽셀의 두 판에만 있다. 바탕에서 끝으로 보는 초(`until`)는 그 편 길이
    안이고, 커버 판도 그 초보다 길다(바탕은 커버 판을 그 초까지 돌린다). 초가 0 인 편은 끝까지 돌고
    이어 돈다 — 글자 없는 판은 원래 판과 길이가 같아야 자리를 주고받는다."""
    root = ASSETS.parents[3]
    total = 0
    cuts = (*intro_overlay.INTRO_COVER_CUTS.values(), *intro_overlay.INTRO_PLAIN_CUTS.values())
    for cut in cuts:
        data = intro_overlay.intro_video_path(cut).read_bytes()
        assert data[4:8] == b"ftyp", cut
        assert 0 <= data.index(b"moov") < data.index(b"mdat"), f"{cut} 가 +faststart 가 아닙니다."
        assert len(data) < 8 * 1024 * 1024, cut
        assert (intro_overlay.INTRO_VIDEO_DIR / f"{cut}-poster.jpg").read_bytes()[
            :3
        ] == b"\xff\xd8\xff"
        total += len(data)
    for name in intro_overlay.INTRO_VIDEO_NAMES:
        video = intro_overlay.intro_video_path(name)
        poster = intro_overlay.intro_poster_path(name)
        assert video == root / "static" / "intro" / f"{name}.mp4"
        entry = intro_overlay.intro_video_entry(name)
        assert entry["video"].split("?")[0] == "app/" + video.relative_to(root).as_posix()
        assert entry["poster"].split("?")[0] == "app/" + poster.relative_to(root).as_posix()
        assert (entry["video"], entry["poster"]) == (_url(video), _url(poster)), name
        data = video.read_bytes()
        assert data[4:8] == b"ftyp", name
        assert 0 <= data.index(b"moov") < data.index(b"mdat"), f"{name} 가 +faststart 가 아닙니다."
        assert len(data) < 8 * 1024 * 1024, name
        assert entry["start"] == intro_overlay.INTRO_START_AT.get(name, 0.0), name
        assert 0 <= entry["start"] < 1, name
        if entry["until"]:
            assert 5 < entry["until"] < _mp4_seconds(data) - 1, name
        else:
            assert 10 < _mp4_seconds(data) < 30, name
        plain = intro_overlay.INTRO_PLAIN_CUTS.get(name)
        if plain:
            plain_data = intro_overlay.intro_video_path(plain).read_bytes()
            assert abs(_mp4_seconds(plain_data) - _mp4_seconds(data)) < 0.05, plain
            assert entry["plain"] == _url(intro_overlay.intro_video_path(plain))
            assert entry["plain_poster"] == _url(intro_overlay.intro_poster_path(plain))
        else:
            assert "plain" not in entry, name
        assert poster.read_bytes()[:3] == b"\xff\xd8\xff", name
        cover_cut = intro_overlay.INTRO_COVER_CUTS.get(name)
        if cover_cut:
            cut_data = intro_overlay.intro_video_path(cover_cut).read_bytes()
            assert entry["until"] < _mp4_seconds(cut_data), cover_cut
            assert entry["cover"] == _url(intro_overlay.intro_video_path(cover_cut))
            assert entry["cover_poster"] == _url(intro_overlay.intro_poster_path(cover_cut))
        else:
            assert "cover" not in entry, name
        total += len(data)
    assert total < 40 * 1024 * 1024
    stills = ("capa-pixel", "capa-pixel-cover")
    for name in stills:
        assert intro_overlay.intro_still_path(name).read_bytes()[:3] == b"\xff\xd8\xff", name
    pixel = intro_overlay.intro_video_entry("capa-pixel")
    assert pixel["still"] == _url(intro_overlay.intro_still_path("capa-pixel"))
    assert pixel["cover_still"] == _url(intro_overlay.intro_still_path("capa-pixel-cover"))
    for name in intro_overlay.INTRO_VIDEO_NAMES:
        if name != "capa-pixel":
            entry = intro_overlay.intro_video_entry(name)
            assert "still" not in entry and "cover_still" not in entry, name
    assert sorted(p.name for p in intro_overlay.INTRO_VIDEO_DIR.iterdir()) == sorted(
        [
            *(
                f"{name}{tail}"
                for name in (*intro_overlay.INTRO_VIDEO_NAMES, *cuts)
                for tail in (".mp4", "-poster.jpg")
            ),
            *(f"{name}-still.jpg" for name in stills),
        ]
    )
    assert not (ASSETS / "capa-teaser.html").exists()
    assert not hasattr(intro_overlay, "INTRODUCE_TEASER_PATH")


def test_intro_urls_carry_a_content_fingerprint(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """정적 서빙 주소 끝에 내용 지문(`?v=` — sha256 앞 8자)이 붙는다 — 두 서버 모두 정적 파일에
    캐시 기한 없이 ETag 만 주어, 이름은 같고 내용만 바뀐 영상 · 그림을 전에 본 브라우저가 묻지 않고
    옛 캐시에서 꺼냈다(배포 검토에서 드러남 — 새 서식에 옛 인코딩이 섞였다). 내용이 바뀌면 지문도
    바뀌고, 같은 파일은 한 번만 센다. 파일이 없으면 지문 없이 낸다."""
    _demo_videos(tmp_path, monkeypatch, names=("capa-pixel",))
    intro_overlay._content_digest.cache_clear()
    first = intro_overlay.intro_video_entry("capa-pixel")["video"]
    assert first == _demo_url("capa-pixel")
    assert re.fullmatch(r"app/static/intro/capa-pixel\.mp4\?v=[0-9a-f]{8}", first)
    misses = intro_overlay._content_digest.cache_info().misses
    assert intro_overlay.intro_video_entry("capa-pixel")["video"] == first
    assert intro_overlay._content_digest.cache_info().misses == misses
    (tmp_path / "capa-pixel.mp4").write_bytes(_DEMO_MP4 + b"\x00")
    changed = intro_overlay.intro_video_entry("capa-pixel")["video"]
    assert changed != first and changed == _url(tmp_path / "capa-pixel.mp4")
    assert intro_overlay.intro_static_url(tmp_path / "none.jpg") == "app/static/intro/none.jpg"


def test_films_start_on_their_poster_and_reduced_motion_waits_on_a_still(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """첫 장면 그림은 바탕이 처음 도는 장면이다(2026-12-16 사용자 지적 「처음 시작할때 화면 중앙에
    잠깐 S.PKG CAPA 글자가 나타났다가 사라지는데」 — 그림이 엔드 카드였다). 검은 화면에서 밝아지며
    여는 지평선 둘은 다 밝아진 8번째 장이 그림이고, 바탕은 영상 정보가 오면 그 초(`start`)로 옮겨
    돈다 — 그림 뒤에 검게 꺼졌다 밝아지지 않는다. 처음으로 되감을 때 · 판을 갈아 끼울 때도 그
    초보다 앞으로 가지 않는다. 받기 전에 다른 편 · 판으로 바뀌면 옮기지 않는다.

    동작 줄이기는 그림 한 장에서 기다린다 — 첫 장면이 어두운 판(픽셀 — 빈 웨이퍼부터 그린다)은
    따로 둔 정지 그림(`<판>-still.jpg`)을 건다. 파일이 있는 판만 값에 싣는다."""
    assert intro_overlay.INTRO_START_AT == {
        "capa-fable-dusk": 8 / 30,
        "capa-fable-night": 8 / 30,
    }
    assert set(intro_overlay.INTRO_START_AT) <= set(intro_overlay.INTRO_VIDEO_NAMES)
    _demo_videos(tmp_path, monkeypatch, names=("capa-pixel", "capa-pixel-cover"))
    (tmp_path / "capa-pixel-cover-still.jpg").write_bytes(b"\xff\xd8\xff")
    entry = intro_overlay.intro_video_entry("capa-pixel")
    assert entry["cover_still"] == _url(tmp_path / "capa-pixel-cover-still.jpg")
    assert "still" not in entry and entry["start"] == 0.0
    (tmp_path / "capa-pixel-still.jpg").write_bytes(b"\xff\xd8\xff")
    assert intro_overlay.intro_video_entry("capa-pixel")["still"] == (
        _url(tmp_path / "capa-pixel-still.jpg")
    )

    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    films = _between(js, "let films = (Array.isArray(data.videos)", "const backdrop = ")
    assert "start: Number(item.start) > 0 ? Number(item.start) : 0," in films
    assert "still: item.still ? String(item.still) : null," in films
    assert "coverStill: item.cover_still ? String(item.cover_still) : null," in films
    load = _between(js, "function loadFilm(next) {", "function playFilm()")
    assert "if (film.start) {" in load and "backdrop.currentTime = mine.start;" in load
    # 옮기는 때는 영상 정보가 온 때(길이를 알아야 옮길 수 있고, 첫 장이 그려지기 전이다).
    seek = _between(load, "if (film.start) {", "rememberClip();")
    assert '"loadedmetadata",' in seek and "{ once: true }," in seek
    assert "canplay" not in seek and "loadeddata" not in seek
    assert (
        'if (film !== mine || backdrop.getAttribute("src") !== cut.src '
        "|| backdrop.currentTime >= mine.start) return;"
    ) in load
    assert "const at = Math.max(pending.at, film.start || 0);" in load
    repeat = _between(js, "function repeatFilm() {", 'backdrop.addEventListener("timeupdate"')
    assert "backdrop.currentTime = (film && film.start) || 0;" in repeat
    cut = _between(js, "function cutFor(item) {", "// 지금 편을 다른 판")
    assert "poster: (reduce && item.coverStill) || item.coverPoster" in cut
    assert "poster: (reduce && item.still) || item.poster" in cut
    assert "return { src: item.plain, poster: item.plainPoster };" in cut


_DIALOGS_RUNNER = """
// 팝업 대역 — `querySelector` 는 대화 상자 칸을, `dispatchEvent` 는 받은 키를 적는다.
class KeyboardEvent {
  constructor(type, init) { Object.assign(this, init, { type }) }
}
const box = (log) => ({ dispatchEvent: (event) => { log.push(event); return true } })
const dialog = (inner) => ({
  querySelector: (selector) => (selector === DIALOG_BOX ? inner : null),
})
const doc = (dialogs) => ({
  defaultView: { KeyboardEvent },
  querySelectorAll: (selector) => (selector === STREAMLIT_DIALOG ? dialogs : []),
})
const out = {}
const inner = []
const sent = new WeakSet()
out.count = dismissDialogs(doc([dialog(box(inner))]), sent)
out.keys = inner.map((event) => [event.type, event.key, event.bubbles, sent.has(event)])
// 대화 상자 칸이 없으면 팝업 칸에 보낸다.
const outer = []
const bare = {
  querySelector: () => null,
  dispatchEvent: (event) => { outer.push(event.key); return true },
}
out.bare = [dismissDialogs(doc([bare]), new WeakSet()), outer]
out.none = dismissDialogs(doc([]), new WeakSet())
const node = (inert, hidden) => ({
  inert,
  getAttribute: (name) => (name === 'aria-hidden' ? hidden : null),
})
out.blocked = [
  blockedHost(node(true, null)),
  blockedHost(node(false, 'true')),
  blockedHost(node(false, null)),
  blockedHost(null),
]
process.stdout.write(JSON.stringify(out))
"""


def _intro_block(js: str, name: str) -> str:
    match = re.search(rf"// <{name}>\n(?P<body>.*?)\n// </{name}>", js, re.S)
    assert match, f"intro.js 에 // <{name}> 구획이 없습니다"
    return match.group("body")


def test_a_streamlit_dialog_under_the_cover_is_closed_so_the_first_press_enters() -> None:
    """없는 화면 주소(꺼진 모듈 화면 포함)로 처음 오면 Streamlit 의 「Page not found」 팝업이 덮개
    밑에 열려, body 직속 덮개 호스트를 inert 로 묶었다 — 보이지 않는 팝업이 Home 첫 누름(과
    키보드 Enter)을 먹었다(E2E 결함). 덮개가 보이는 동안 호스트가 묶이면 그 팝업에 Esc 를 보내
    닫는다(첫 누름이 하던 일 — 팝업 글은 전처럼 보이지 않는다). 글이 아니라 팝업 자리로 고르고,
    보낸 Esc 는 덮개 키 처리(Summary 의 Esc)가 지나친다."""
    js = (ASSETS / "intro.js").read_text(encoding="utf-8")
    out = run_js_json(
        _intro_block(js, "intro-dialogs") + "\n" + _DIALOGS_RUNNER, what="입장 화면 JS 구획 시험"
    )
    assert out["count"] == 1
    assert out["keys"] == [["keydown", "Escape", True, True]]
    assert out["bare"] == [1, ["Escape"]]
    assert out["none"] == 0
    assert out["blocked"] == [True, True, False, False]
    assert not re.search(r"[\"'`]Page not found", js)

    # 덮개가 보이는 동안만, 호스트가 묶일 때(그리고 만든 직후 한 번) 닫는다. 멈출 때
    # 지켜보기를 푼다.
    section = js[
        js.index("const dialogKeys = new WeakSet();") : js.index("  if (intro) {\n    render();")
    ]
    assert 'if (!alive || mode === "hidden" || !blockedHost(host)) return;' in section
    assert "dismissDialogs(document, dialogKeys);" in section
    assert (
        'blockWatch.observe(host, { attributes: true, attributeFilter: ["inert", "aria-hidden"] });'
        in section
    )
    assert section.rstrip().endswith("closeStrayDialogs();")
    stop = js[js.index("  api.stop = () => {") :]
    assert "if (blockWatch) blockWatch.disconnect();" in stop[: stop.index("\n  };\n")]
    on_key = js[js.index("function onKey(event)") :]
    on_key = on_key[: on_key.index("\n  }\n")]
    assert on_key.index("if (dialogKeys.has(event)) return;") < on_key.index(
        'event.key === "Escape"'
    )
