# Purpose: 탭 줄 자산의 트리거·접근성·색 계약을 글자로, 기록·누름 구획을 node 로 검사한다.

"""AppTest 는 탭 줄 JS 를 돌리지 못한다. 자산 글자로 드러나는 약속을 여기서 붙잡고, DOM 을 모르는
순수 구획(`// <tabs-…>`)은 node(없으면 bun)로 떼어 돌린다 — 없으면 건너뛰고 CI 에서는 실패한다.
나머지 동작은 브라우저로 본다."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from js_runner import run_js_json

from capa_simulation.components import grid_shared, page_tabs

ASSETS = page_tabs._ASSETS
HTML = (ASSETS / "page_tabs.html").read_text(encoding="utf-8")
CSS = (ASSETS / "page_tabs.css").read_text(encoding="utf-8")
JS = (ASSETS / "page_tabs.js").read_text(encoding="utf-8")
# 떠나기 신호 조각 — 등록 글이 탭 줄 JS 앞에 잇는다(`page_tabs.registered_js`).
LEAVE_JS = grid_shared.leave_js()
_LEAVE_SECTIONS = ("capa-leave", "capa-leave-window")


def test_the_strip_sends_only_one_shot_triggers() -> None:
    """누름은 트리거 넷(`select`·`close`·`pin`·`move`)뿐이다 — 남는 상태 값은 앱 전체를 다시 돌린다.
    `move` 는 끌어서 차례 바꾸기(2026-11-02 사용자 요청)다."""
    assert "setStateValue" not in JS
    assert set(re.findall(r"S\.send\('([a-z]+)'", JS)) == {"select", "close", "pin", "move"}
    source = Path(page_tabs.__file__).read_text(encoding="utf-8")
    for name in ("on_select_change", "on_close_change", "on_pin_change", "on_move_change"):
        assert name in source


def test_the_process_and_implementing_marks_sit_beside_the_name_with_their_own_tips() -> None:
    """탭 이름 곁 표지 둘(2026-11-09 보드 C1 (라) · T8) — 깔때기(공용 공정)와 「구현중」. 이름 다음,
    점 앞에 서고 제 풍선(`title`)을 단다(탭 이름 풍선보다 안쪽). 깔때기는 강조색이고 그 화면에 없는
    공정이 있으면 주황이다. 알림 칸이 회차 끝에 보내는 사건(같은 이름)으로 지금 탭 표지를 바로잡고,
    떠날 때 듣기를 걷는다. 트리거는 늘지 않는다."""
    build = JS[JS.index("const build = (id) => {") : JS.index("const paint = (item, tab) => {")]
    assert "tab.append(glyph, label, proc, wip, dot, sr)" in build
    paint = JS[JS.index("const paint = (item, tab) => {") :]
    paint = paint[: paint.index("\n  }\n")]
    assert "paintProcessMark(item, tab.proc)" in paint
    assert "setAttr(P.wip, 'title', wip || null)" in paint
    marker = JS[JS.index("function paintProcessMark(") :]
    marker = marker[: marker.index("\n}\n")]
    assert "setAttr(mark, 'title', title)" in marker and "is-proc-miss" in marker
    alert_js = (ASSETS.parent / "alert_center_assets" / "alert_center.js").read_text(
        encoding="utf-8"
    )
    event = "const PROCESS_EVENT = 'capa-process-here'"
    assert event in JS and event in alert_js
    assert "window.addEventListener(PROCESS_EVENT, S.onProcess)" in JS
    assert "window.removeEventListener(PROCESS_EVENT, S.onProcess)" in JS
    funnel = re.search(r"\.capa-tabs-proc \{([^}]*)\}", CSS)
    missing = re.search(r"\.capa-tabs-item\.is-proc-miss \.capa-tabs-proc \{([^}]*)\}", CSS)
    assert funnel is not None and missing is not None
    assert "color: var(--st-primary-color);" in funnel.group(1)
    assert "var(--capa-tabs-pending)" in missing.group(1)
    assert page_tabs.TEXT["wip"] == "구현중"


def test_the_tab_funnel_is_the_chips_outline_funnel_at_the_chips_size() -> None:
    """탭 깔때기는 머리 공정 칩 · 판과 같은 path 상수 하나(UI-CON-04)이고 사이드바 값 칸 아이콘
    (`filter_alt`)처럼 속이 빈 선 꼴이다 — 칠한 세모 0.75rem 은 탭 펼침 꺾쇠(▾)로 읽혔다. 크기는 칩
    깔때기(13px)와 같은 0.8125rem 이다."""
    alert_js = (ASSETS.parent / "alert_center_assets" / "alert_center.js").read_text(
        encoding="utf-8"
    )
    alert_css = (ASSETS.parent / "alert_center_assets" / "alert_center.css").read_text(
        encoding="utf-8"
    )
    pattern = r"const FUNNEL_PATH = '([^']+)'"
    tab = re.search(pattern, JS)
    chip = re.search(pattern, alert_js)
    assert tab is not None and chip is not None
    assert tab.group(1) == chip.group(1)
    # 바깥 깔때기와 그 안을 파낸 세모 — 두 겹의 닫힌 path 다.
    assert tab.group(1).lower().count("z") == 2
    size = re.search(r"\.capa-tabs-proc svg \{([^}]*)\}", CSS)
    chip_size = re.search(r"\.chip\.proc \.funnel \{([^}]*)\}", alert_css)
    assert size is not None and chip_size is not None
    assert "width: 0.8125rem;" in size.group(1) and "width: 13px;" in chip_size.group(1)


def test_the_implementing_mark_shrinks_to_a_ring_when_the_name_is_cut() -> None:
    """좁은 창에서 탭 이름이 말줄임되면 「구현중」 글 표지를 흐린 고리 점으로 줄여 이름 자리를 먼저
    지킨다(UI-ACC-02 — 1283px · 탭 8개에서 「Dynamic… [구현중]」). 글은 크기 0 으로 남아 읽기 도구가
    읽고 풍선도 그대로다. 그릴 때 · 목록 폭이 바뀔 때 · 글꼴이 들 때 · 지금 탭 공정 표지가 바뀔 때
    다시 잰다 — 늘 글 표지로 되돌린 뒤 재어 오락가락하지 않는다."""
    tight = re.search(r"\.capa-tabs-item\.is-wip-tight \.capa-tabs-wip \{([^}]*)\}", CSS)
    assert tight is not None
    assert "font-size: 0;" in tight.group(1) and "border-radius: 50%;" in tight.group(1)
    assert "display: none" not in tight.group(1)
    fit = JS[JS.index("function fitWip(") :]
    fit = fit[: fit.index("\n}\n")]
    assert fit.index("classList.remove('is-wip-tight')") < fit.index("scrollWidth")
    assert JS.count("fitWip(S.items.values())") == 4
    resize = JS[JS.index("S.resizer = new ResizeObserver(") :]
    assert "fitWip(S.items.values())" in resize[: resize.index("})")]
    out = _node(
        "console.log(JSON.stringify([wipTight(120, 80), wipTight(80, 80), wipTight(80.4, 80)]))"
    )
    assert out == [True, False, False]


def test_a_cut_pinned_tab_name_shrinks_every_implementing_mark() -> None:
    """고정 탭 이름이 잘리면 「구현중」 표지(지금 탭 포함)를 점으로 줄인다 — 표지를 단 탭 제 이름만
    보면, 줄지 않는 지금 탭(`.is-active`)의 글 표지 폭을 닫기 여유가 없는 고정 탭 HOME 이 떠안아
    1600px · 탭 10개 · 지금 탭이 구현 중일 때 「H…」 로 잘렸다(통합 재측정). 보이는 탭 어느 하나라도
    말줄임이면 줄이고, 표지가 없으면 아무것도 하지 않는다. 점으로 줄여도 깔때기 표지 몫이 남아
    HOME 이 여전히 7px 모자랐다 — 고정 탭도 지금 탭처럼 줄지 않는다(제 폭, 길어야 15rem)."""
    pinned = _rule(".capa-tabs-item.is-pinned")
    assert "flex-shrink: 0;" in pinned and "min-width" not in pinned
    fit = JS[JS.index("function fitWip(") :]
    fit = fit[: fit.index("\n}\n")]
    assert "wipShrink(labels)" in fit
    assert "item.__parts.label.scrollWidth" in fit and "if (!item.hidden) shown.push(item)" in fit
    assert fit.index("const labels = shown.map(") < fit.index("for (const item of marked)")
    out = _node(
        """
console.log(JSON.stringify([
  wipShrink([[31, 22], [80, 80], [128, 128]]),
  wipShrink([[31, 31], [80, 80]]),
  wipShrink([[31, 30.6], [80, 80]]),
  wipShrink([]),
]))
"""
    )
    assert out == [True, False, False, False]


def test_strip_only_presses_carry_the_order_the_script_already_drew() -> None:
    """고정·차례·닫기는 누르자마자 서버 규칙(`<tabs-order>`)으로 그리고 그
    차례(`order`)·고정(`pins`)을 싣는다 — 서버(`page_tabs._settle_drawn`)는 같은 차례면 페이지를
    다시 돌리지 않는다(2026-11-02 사용자 요청 — 핀 고정에 페이지 로딩). 차례 바꾸기는 묶어 보내고
    (`flushMove`), 고정·닫기는 지금 그림과 번호(`claimDrawn` — 담긴 차례를 데려간다)를, 고르기는
    담긴 차례가 있을 때만 그것을 싣는다(2026-11-03 사용자 검수 — 연달아 옮기면 불필요한 로딩)."""
    move = re.search(r"S\.send\('move', \{([^}]*)\}\)", JS)
    assert move is not None
    assert all(f"{name}:" in move.group(1) for name in ("order", "pins")) and "seq" in move.group(1)
    pin = re.search(r"S\.send\('pin', \{([^}]*)\}\)", JS)
    assert pin is not None and "...claimDrawn()" in pin.group(1)
    sent_close = re.search(r"S\.send\('close', \{([^}]*)\}\)", JS)
    assert sent_close is not None and "...carried" in sent_close.group(1)
    claim = JS[JS.index("const claimDrawn = () => {") :]
    claim = claim[: claim.index("\n  }\n")]
    assert "order: drawn.ids, pins: drawn.pinned, seq: claimOrder(" in claim
    select = JS[
        JS.index("const sendSelect = (item, opened = null, asked = null, resent = false) => {") :
    ]
    select = select[: select.index("\n  }\n")]
    assert "S.moves.due !== null ? claimDrawn() : {}" in select
    click = JS[JS.index("list.onclick = (event) => {") :]
    click = click[: click.index("\n  }\n")]
    assert click.index("pinnedOrder(") < click.index("arrange(plan)") < click.index("S.send('pin'")
    close = JS[JS.index("const closeNow = (item) => {") :]
    close = close[: close.index("\n  }\n")]
    # 닫기는 숨기기 전에 그림을 담는다 — 닫는 탭이 제자리에 있어야 서버가 보이는 이웃으로 옮긴다.
    assert (
        close.index("const carried = claimDrawn()")
        < close.index("item.hidden = true")
        < close.index("syncControls()")
        < close.index("S.send('close'")
    )


def test_tabs_are_dragged_with_pointer_events_and_a_keyboard_alternative() -> None:
    """HTML5 끌어 놓기가 아니라 포인터 이벤트다 — 그림자 DOM·가로로 넘치는 목록 안에서 축을 묶고
    고정 묶음 앞에서 멈추고 터치 길게 누르기를 다뤄야 한다. 끈 뒤의 누름은 고르기가 아니다(화면을
    옮기지 않는다). 키보드 대안은 `Ctrl+Shift+←/→` 이고 단추가 `aria-keyshortcuts` 로 알린다. 놓을
    자리는 세로 막대가 말하고 옮긴 뒤 읽기 도구에 알린다."""
    assert "draggable" not in JS + HTML and "dragstart" not in JS
    assert "list.onpointerdown = (event) => {" in JS and "startDrag(event)" in JS
    for event in ("pointermove", "pointerup", "pointercancel"):
        assert f"['{event}'," in JS
    click = JS[JS.index("list.onclick = (event) => {") :]
    assert click.index("dragClick(S.dragEndAt") < click.index("const button = ")
    assert "event.ctrlKey" in JS and "event.shiftKey" in JS and "keyboardMove(" in JS
    assert "const MOVE_KEYS = 'Control+Shift+ArrowLeft Control+Shift+ArrowRight'" in JS
    assert "setAttr(P.tab, 'aria-keyshortcuts', pinned ? null : MOVE_KEYS)" in JS
    assert 'class="capa-tabs-drop" aria-hidden="true" hidden' in HTML
    assert 'class="capa-tabs-announce capa-tabs-sr" role="status"' in HTML
    assert "text.moved" in JS and page_tabs.TEXT["moved"].startswith("{label} 탭을 {index}번째로")
    # 끄는 중에 새 data 가 오면 끌기를 접는다 — 새 data 가 탭을 다시 놓는다.
    head = JS[JS.index("export default function") :]
    folded = head.index("if (S.drag && S.endDrag) S.endDrag(false, true)")
    assert folded < head.index("const paint =")
    # 비수동 touchmove 로만 끄는 동안의 목록 굴리기를 막는다.
    assert "list.addEventListener('touchmove', S.onTouchMove, { passive: false })" in JS
    assert "list.removeEventListener('touchmove', S.onTouchMove)" in JS


def test_the_strip_is_a_labelled_nav_of_buttons_without_the_tab_role() -> None:
    """패널이 없는 이동 목록이다. 탭 역할을 쓰면 배포 화면 확인의 `get_by_role("tab")` 이
    본문 탭보다 이 줄을 먼저 잡는다."""
    for text in (HTML, CSS, JS):
        assert not re.search(r"""role\s*[=:,]\s*['"]tab""", text)
        assert "'role'" not in text
    assert "<nav" in HTML and "aria-label" in HTML
    assert "aria-current" in JS and "'page'" in JS
    assert "aria-label" in JS and "aria-pressed" in JS


def test_the_active_tab_is_kept_in_view_without_scrolling_the_page() -> None:
    assert ".scrollIntoView(" not in JS
    assert "scrollLeft" in JS


def test_colours_come_from_streamlit_variables_and_the_data_palette() -> None:
    """등록 CSS 는 테마를 따라오지 않는다 — 색은 `--st-*` 와 data 의 팔레트(점 색)로만 쓴다."""
    used = set(re.findall(r"var\((--[a-z-]+)", CSS))
    assert used <= {
        "--st-background-color",
        "--st-text-color",
        "--st-primary-color",
        "--st-font",
        "--capa-tabs-pending",
    }, used
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b", CSS)
    assert "palette" in JS and "--capa-tabs-pending" in JS


def test_the_data_carries_the_pending_colour_and_every_text_the_script_reads() -> None:
    from capa_simulation.page_tabs_state import INITIAL_STRIP

    data = page_tabs.tabs_data(
        INITIAL_STRIP,
        active=INITIAL_STRIP.paths[0],
        hrefs={},
        marks={},
        leave="",
        epoch=1,
        notice=None,
    )
    assert set(data["palette"]) == {"pending"}
    read = set(re.findall(r"text\.([a-z]+)", JS))
    assert read <= set(data["text"]), read - set(data["text"])


def _rule(selector: str) -> str:
    """`selector` 로 시작하는 CSS 규칙 하나의 몸통."""
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    assert match is not None, selector
    return match.group(1)


def test_a_hidden_pin_takes_no_taps_and_touch_devices_pin_only_the_current_tab() -> None:
    """숨은 핀(opacity 0)이 누름을 받으면 터치로 탭 이름 오른쪽을 누를 때 이동 대신 고정이 된다
    (서피스). 숨은 동안은 `pointer-events: none`, 가리키거나 포커스가 들 때만 받는다. 가리킬 수 없는
    기기에서는 지금 탭이 아닌 탭의 핀을 아예 두지 않는다."""
    hidden = ".capa-tabs-item:not(.is-pinned):not(.is-active) .capa-tabs-pin"
    assert "opacity: 0" in _rule(hidden) and "pointer-events: none" in _rule(hidden)
    shown = ".capa-tabs-item:not(.is-pinned):not(.is-active):focus-within .capa-tabs-pin"
    assert "opacity: 1" in _rule(shown) and "pointer-events: auto" in _rule(shown)
    touch = re.search(r"@media \(hover: none\)\s*\{(.*?)\n\}", CSS, re.S)
    assert touch is not None
    assert hidden in touch.group(1) and "display: none" in touch.group(1)


def test_the_current_tab_keeps_room_for_its_name_when_the_strip_is_crowded() -> None:
    """탭 10개면 모두 최소 폭으로 줄고 지금 탭은 핀·× 가 자리를 먹어 이름이 「A.」 로 줄었다(1024px
    E2E). 지금 탭은 줄지 않는다(제 폭, 길어야 15rem). 최소 폭을 넓히지는 않는다 — 탭이 적을 때도
    HOME 처럼 짧은 지금 탭이 넓어져(헤드리스 Chrome 108 → 184px) 탭을 옮길 때마다 뒤 탭들이 옆으로
    밀렸다. 좁은 창(휴대폰 폭)에서는 고정하지 않은 지금 탭의 핀도 두지 않는다 — 고정한 탭의 핀(고정
    풀기)은 남는다."""
    active = _rule(".capa-tabs-item.is-active")
    assert "flex-shrink: 0;" in active
    assert "min-width" not in active
    assert "max-width: 15rem;" in _rule(".capa-tabs-item")
    narrow = re.search(r"@media \(max-width: 640px\)\s*\{(.*?)\n\}", CSS, re.S)
    assert narrow is not None
    rule = re.search(
        r"\.capa-tabs-item\.is-active:not\(\.is-pinned\) \.capa-tabs-pin \{([^}]*)\}",
        narrow.group(1),
    )
    assert rule is not None and "display: none" in rule.group(1)


def test_a_resting_tab_lends_its_close_room_to_the_name() -> None:
    """안 고른 탭의 × 는 가리키거나 초점이 들 때만 보이고 누름을 받는다. 칸이 최소 폭으로 줄면 ×
    자리가 먼저 줄어 이름에 간다 — 탭 10칸 · 1283px 에서 이름이 「생…」 한 음절이었다(설계 규칙
    UI-ACC-02, 사용자 답 narrow). 칸 폭은 그대로라 가리켜도 이웃 탭이 밀리지 않고, 터치 기기는 × 를
    늘 둔다."""
    hover = re.search(r"@media \(hover: hover\)\s*\{(.*?)\n\}", CSS, re.S)
    assert hover is not None
    tab = ".capa-tabs-item:not(.is-pinned):not(.is-active)"
    rest = re.search(re.escape(f"{tab} .capa-tabs-x") + r" \{([^}]*)\}", hover.group(1))
    assert rest is not None
    assert "flex: 0 1000000 1.5rem" in rest.group(1) and "min-width: 0" in rest.group(1)
    assert "opacity: 0" in rest.group(1) and "pointer-events: none" in rest.group(1)
    live = re.search(
        re.escape(f"{tab}:focus-within .capa-tabs-x") + r" \{([^}]*)\}", hover.group(1)
    )
    assert live is not None
    assert "flex: none" in live.group(1) and "pointer-events: auto" in live.group(1)
    touch = re.search(r"@media \(hover: none\)\s*\{(.*?)\n\}", CSS, re.S)
    assert touch is not None and ".capa-tabs-x" not in touch.group(1)


def test_the_strip_raises_its_notices_in_the_alert_center_and_keeps_no_notice_box() -> None:
    """상한 알림 · 공식 복귀 알림은 탭 줄 칸이 아니라 같은 문서의 알림 칸(오른쪽 아래 알림창 한 꼴 ·
    Alarm 기록 — 2026-11-03 결정 보드 D3)에 낸다. 탭 줄의 옛 알림 칸(`.capa-tabs-notice`)은 걷었다 —
    한 칸이라 뒤 알림이 앞 알림을 덮었다(설계 1장). 알림 칸이 아직 서지 않았으면(탭 줄이 먼저
    그려진다) 담아 두고 칸이 설 때 꺼낸다. 코드 · 단계는 파이썬 등록부가 data 로 준다."""
    assert "capa-tabs-notice" not in HTML and "capa-tabs-notice" not in CSS
    assert "capa-tabs-notice" not in JS
    raise_alert = JS[JS.index("function raiseAlert(note) {") :]
    raise_alert = raise_alert[: raise_alert.index("\n}\n")]
    assert "window.__capaAlerts" in raise_alert and "window.__capaAlertQueue" in raise_alert
    assert JS.count("flash('limit',") == 2
    from capa_simulation import alerts
    from capa_simulation.page_tabs_state import TabStrip

    data = page_tabs.tabs_data(
        TabStrip(paths=(), pinned=frozenset()),
        active=None,
        hrefs={},
        marks={},
        leave="",
        epoch=0,
        notice=None,
    )
    assert data["alerts"] == {
        kind: {"code": code, "level": alerts.spec(code).level}
        for kind, code in page_tabs.ALERT_CODES.items()
    }
    assert [alerts.spec(code).kind for code in page_tabs.ALERT_CODES.values()] == ["event"] * 3
    # 짧은 글(알림창)은 60자 안팎이고 전문(패널 · 로그)은 옛 글 그대로다.
    for short in (page_tabs.RETURN_SHORT, page_tabs.THEME_RETURN_SHORT):
        assert len(short.format(label="「셋업 가속안」 r3")) <= alerts.SHORT_LIMIT
    assert "const SHORT_LIMIT = 60" in JS and alerts.SHORT_LIMIT == 60


def test_an_alert_center_go_to_page_rides_the_strips_own_move() -> None:
    """알림 칸 「그 화면으로」(`capa-open-page` — {href, opened})는 탭 줄의 이동 길을 탄다 — 열린
    탭이면 탭 고르기(떠나기 확인 · 한 번에 하나), 아니면 그 화면 링크를 눌러 상한 거름(`S.onLink`)이
    받는다. 처리기는 문서에 하나이고 컴포넌트가 내려갈 때 걷는다."""
    handler = JS[JS.index("S.onOpenPage = (event) => {") :]
    handler = handler[: handler.index("window.addEventListener(OPEN_PAGE_EVENT, S.onOpenPage)")]
    assert "select(item, opened)" in handler and "link.click()" in handler
    assert "const OPEN_PAGE_EVENT = 'capa-open-page'" in JS
    assert "window.removeEventListener(OPEN_PAGE_EVENT, S.onOpenPage)" in JS
    from capa_simulation.components import alert_center

    center = (alert_center._ASSETS / "alert_center.js").read_text(encoding="utf-8")
    assert "const OPEN_PAGE_EVENT = 'capa-open-page'" in center


def test_a_go_to_page_tells_the_alert_center_only_when_its_own_move_is_sent() -> None:
    """「그 화면으로」 사건의 `opened` 는 그 누름의 이동을 실제로 보낼 때만 부른다 — 알림 칸이
    그때만 닿은 화면에서 탭 길 · 대상을 잇는다(검토 지적 — 막힌 뒤 손으로 간 화면이 고름을
    옮겼다). 떠나기 확인을 취소하거나(`leaveOk`) 상한에 걸리면(`refusal`) 부르지 않고,
    붙들기(`<tabs-hold>`) · 줄 서기(`<tabs-queue>`) · 붙든 링크 다시 누르기를 지나도 그 누름의
    것만 들고 간다 — 다른 누름이 덮으면 버린다. 이미 그 탭이거나 그 탭으로 가는 중이면 곧바로
    부른다."""
    handler = JS[JS.index("S.onOpenPage = (event) => {") :]
    handler = handler[: handler.index("window.addEventListener(OPEN_PAGE_EVENT, S.onOpenPage)")]
    assert "const opened = typeof detail.opened === 'function' ? detail.opened : null" in handler
    assert "else if (opened) opened()" in handler
    assert "S.linkOpened = opened\n      link.click()\n      S.linkOpened = null" in handler
    send = JS[
        JS.index("const sendSelect = (item, opened = null, asked = null, resent = false) => {") :
    ]
    send = send[: send.index("\n  }\n")]
    assert (
        send.index("if (!askedAlready && !leaveOk()) return")
        < send.index("S.send('select'")
        < send.index("if (opened) opened()")
    )
    select = JS[JS.index("const select = (item, opened = null) => {") :]
    select = select[: select.index("\n  }\n")]
    # 기다리는 누름은 마지막 하나 — 알림도 함께 갈아 끼우고, 그 탭으로 가는 중이면 곧바로 부른다.
    assert select.index("S.waitOpen = null") < select.index("if (verdict === 'wait') {")
    assert "if (opened && flight !== null && flight.id === item.dataset.id) opened()" in select
    assert "else if (opened) S.waitOpen = { id: item.dataset.id, opened }" in select
    assert "sendSelect(item, opened)" in select and "sendSelect(target, opened)" in select
    settle = JS[JS.index("  function settle() {") :]
    settle = settle[: settle.index("\n  }\n")]
    assert "const opened = waited !== null && waited.id === next ? waited.opened : null" in settle
    assert "leaveThen(item, (chosen) => sendSelect(chosen, opened), since)" in settle
    assert settle.index("if (S.queue.flight !== null) {") < settle.index("S.waitOpen = null")
    link = JS[JS.index("S.onLink = (event) => {") :]
    link = link[: link.index("document.addEventListener('click', S.onLink, true)")]
    assert link.index("const opened = S.linkOpened") < link.index("if (event.defaultPrevented")
    assert "gate.hold(() => replayLink(href, opened))" in link
    # 상한을 지난 링크 누름은 떠나기 확인을 지난 뒤에만 알린다 — 취소하면 열기 표지를 되돌리고
    # 부르지 않는다.
    passed = link[link.index("if (!why) {") : link.index("flash('limit', why)")]
    assert passed.index("!leaveOk()") < passed.index("S.linkFlight = before")
    assert passed.index("S.linkFlight = before") < passed.index("if (opened) opened()")
    assert link.index("if (opened) opened()") < link.index("flash('limit', why)")
    replay = JS[JS.index("const replayLink = (href, opened) => {") :]
    replay = replay[: replay.index("\n    }\n")]
    assert "S.linkOpened = opened\n      link.click()\n      S.linkOpened = null" in replay


def test_the_pin_keeps_one_name_and_tells_its_state_with_aria_pressed() -> None:
    """이름까지 「고정 풀기」로 바꾸면 읽기 도구가 상태를 두 번 말한다."""
    assert "text.unpin" not in JS and "unpin" not in page_tabs.TEXT
    assert "setAttr(P.pin, 'aria-label', fill(text.pin, { label }))" in JS
    assert "setAttr(P.pin, 'aria-pressed'" in JS


def test_the_strip_refuses_page_links_at_the_limit_before_streamlit_moves() -> None:
    """상한에서 열린 탭이 아닌 화면으로 가는 링크 누름은 옮기기 전에 막는다 — 서버가 옮긴 뒤
    되돌리면 두 화면이 브라우저 기록에 쌓여 뒤로가기가 갇힌다. 문서 capture 단계에서 Streamlit(React
    뿌리)보다 먼저 받고, 걸어 둔 처리기는 컴포넌트가 내려갈 때 걷는다. 기록은 쌓지 않는다."""
    assert 'a[data-testid="stPageLink-NavLink"]' in JS
    assert "document.addEventListener('click', S.onLink, true)" in JS
    assert "document.removeEventListener('click', S.onLink, true)" in JS
    assert "event.preventDefault()" in JS and "event.stopPropagation()" in JS
    # 기록을 만지는 것은 탭 이동의 기록 한 칸 구획(`// <tabs-history>`)뿐이다.
    outside = re.sub(r"// <tabs-history>\n.*?\n// </tabs-history>", "", JS, flags=re.S)
    assert "pushState(" not in outside and "replaceState(" not in outside
    # 같은 알림 글을 서버(되돌림 안전망·파이썬 도우미)와 JS 가 함께 쓴다.
    from capa_simulation.page_tabs_state import LIMIT_NOTICE, limit_notice

    assert page_tabs.TEXT["limit"] == LIMIT_NOTICE
    assert limit_notice("생산 계획") == LIMIT_NOTICE.format(max=10, label="생산 계획")


# ---------------------------------------------------------------- JS 순수 구획(node)

_SECTIONS = (
    "tabs-history",
    "tabs-hold",
    "tabs-grid",
    "tabs-queue",
    "tabs-press",
    "tabs-order",
    "tabs-batch",
    "tabs-drag",
    "tabs-links",
    "tabs-edges",
    "tabs-wip",
    "tabs-focus",
    "tabs-return",
    "tabs-nav",
)


def _sections() -> str:
    parts = []
    for name in _LEAVE_SECTIONS:
        match = re.search(rf"// <{name}>\n(?P<body>.*?)\n// </{name}>", LEAVE_JS, re.S)
        assert match, f"leave.js 에 // <{name}> 구획이 없습니다"
        parts.append(match.group("body"))
    for name in _SECTIONS:
        match = re.search(rf"// <{name}>\n(?P<body>.*?)\n// </{name}>", JS, re.S)
        assert match, f"page_tabs.js 에 // <{name}> 구획이 없습니다"
        parts.append(match.group("body"))
    return "\n".join(parts)


def _node(runner: str, *, prelude: str | None = None) -> Any:
    """`prelude`(기본은 순수 구획들) 뒤에 `runner` 를 붙여 node 로 돌리고 찍은 JSON 을 읽는다."""
    return run_js_json(
        (_sections() if prelude is None else prelude) + "\n" + runner, what="탭 줄 JS 구획 시험"
    )


_HISTORY_RUNNER = """
// 브라우저 기록 대역 — 칸 목록과 지금 칸. 프런트처럼 `history.pushState` 를 부를 때마다 찾는다.
const entries = ['http://app.test/calculation_result']
let index = 0
let now = 0
const history = {
  state: {},
  pushState(state, title, url) {
    entries.splice(index + 1)
    entries.push(new URL(url, entries[index]).href)
    index += 1
  },
  replaceState(state, title, url) {
    entries[index] = new URL(url, entries[index]).href
  },
}
guardHistory(history, () => entries[index], () => now, 1000)
const out = {}
const here = () => entries[index].replace('http://app.test', '')
const back = () => { index -= 1 }
// 같은 화면의 주소 인자 바꾸기(서버의 `st.query_params` 쓰기)는 칸을 더하지 않는다.
history.pushState({}, '', '/calculation_result?a=1')
out.sameScreen = [entries.length, here()]
// 탭 이동 — st.switch_page 의 두 번 쌓기: 지금 경로(주소 인자 다시 적기) → 옮긴 경로.
history.pushState({}, '', '/calculation_result?theme=dark')
history.pushState({}, '', '/load_conversion?theme=dark')
out.tabMove = [entries.length, here()]
// 링크로 들어와 인자를 지우는 화면 — 인자 달린 칸(다른 경로)을 쌓고, 지우기는 그 칸 바꾸기다.
history.pushState({}, '', '/process_capa_detail?process=A&month=202610&theme=dark')
history.pushState({}, '', '/process_capa_detail?theme=dark')
out.linkArrival = [entries.length, here()]
// 뒤로가기 한 번이면 직전 화면이다 — 인자 달린 칸이 남지 않아 그 화면에 갇히지 않는다.
back()
out.back = here()
process.stdout.write(JSON.stringify(out))
"""

_LEAVING_RUNNER = """
const entries = ['http://app.test/']
let index = 0
let now = 0
const history = {
  state: {},
  pushState(state, title, url) {
    entries.splice(index + 1)
    entries.push(new URL(url, entries[index]).href)
    index += 1
  },
  replaceState(state, title, url) {
    entries[index] = new URL(url, entries[index]).href
  },
}
guardHistory(history, () => entries[index], () => now, 1000)
const out = {}
const all = () => entries.map((url) => url.replace('http://app.test', ''))
// HOME 칸 — st.switch_page 가 떠나는 HOME 칸에 옮길 화면 인자를 적고(같은 경로)
// 곧이어 옮긴 화면을 쌓는다. 공정 Capa 상세는 받은 인자를 지운다.
history.pushState({}, '', '/?process=A&month=202607&from=home')
now = 60
history.pushState({}, '', '/process_capa_detail?process=A&month=202607&from=home')
now = 200
history.pushState({}, '', '/process_capa_detail')
out.home = [all(), index]
// 인자를 지운 직후 다른 화면으로 옮겨도 지운 칸(인자 달린 칸)을 되살리지 않는다.
now = 300
history.pushState({}, '', '/required_shortening')
out.consumed = all()
// 같은 경로 바꾸기 뒤 늦게 온 다른 경로 쌓기(기다림 밖)는 되돌리지 않는다.
now = 1000
history.pushState({}, '', '/required_shortening?k=1')
now = 2500
history.pushState({}, '', '/space_status?k=1')
out.late = all().slice(-2)
process.stdout.write(JSON.stringify(out))
"""


def test_a_screen_move_stacks_one_history_entry_and_back_leaves_a_link_target() -> None:
    """화면 이동 한 번은 브라우저 기록 한 칸이다. 서버가 주소 인자를 바꾸면 Streamlit 프런트가 지금
    경로로 한 칸 쌓는다 — `st.switch_page` 는 떠나는 화면 주소로 먼저 쌓아 뒤로가기 한 번이
    제자리였고(E2E 결함, 명세 B3 「뒤로가기 → 이전 화면」), 링크 인자를 받아 지우는 화면(공정 Capa
    상세 `?process=` 등)은 인자 달린 칸 뒤에 또 쌓아 뒤로가기가 그 화면에 갇혔다(E2E 결함). 같은
    경로의 쌓기는 늘 그 칸 바꾸기로 돌린다."""
    out = _node(_HISTORY_RUNNER)

    assert out["sameScreen"] == [1, "/calculation_result?a=1"]
    assert out["tabMove"] == [2, "/load_conversion?theme=dark"]
    assert out["linkArrival"] == [3, "/process_capa_detail?theme=dark"]
    assert out["back"] == "/load_conversion?theme=dark"


_QUEUE_RUNNER = """
const MS = 1000
const GRACE = 400
const ids = ['home', 'plan', 'ref', 'calc']
const out = {}
// 산출 결과(calc)에서 생산 계획 → 곧바로 기준 정보. 둘째 누름은 기다리고 마지막 누름만 남긴다.
let q = createSelectQueue()
out.first = pressSelect(q, 'plan', 'calc', 0, MS)
sentSelect(q, 'plan', 'calc', 0)
out.second = pressSelect(q, 'home', 'calc', 100, MS)
out.third = pressSelect(q, 'ref', 'calc', 150, MS)
// 아직 옮긴 화면의 data 가 오지 않았다(지금 탭 그대로) — 보내지 않는다.
out.early = settleSelect(q, 'calc', 200, MS, ids, false, GRACE)
// 옮긴 화면의 탭 줄이 막 왔고 그 회차가 아직 돈다 — 잠깐(GRACE) 기다린다.
out.running = settleSelect(q, 'plan', 300, MS, ids, true, GRACE)
// 그 회차가 다 돌았다 — 기다리던 마지막 누름(가벼운 화면은 GRACE 안에 끝나 전과 같다).
out.settled = settleSelect(q, 'plan', 400, MS, ids, false, GRACE)
out.idle = [q.flight, q.waiting, pressSelect(q, 'plan', 'plan', 500, MS)]
// 기다리던 누름이 옮긴 화면 자신이면 할 일이 없다.
q = createSelectQueue()
sentSelect(q, 'plan', 'calc', 0)
pressSelect(q, 'plan', 'calc', 50, MS)
out.same = settleSelect(q, 'plan', 300, MS, ids, false, GRACE)
// 옮긴 화면이 끝내 오지 않거나 회차가 계속 돌면 기다림이 다 된 뒤 보낸다.
q = createSelectQueue()
sentSelect(q, 'plan', 'calc', 0)
pressSelect(q, 'ref', 'calc', 50, MS)
out.timeout = [
  settleSelect(q, 'calc', 999, MS, ids, true, GRACE),
  settleSelect(q, 'calc', 1000, MS, ids, true, GRACE),
]
out.late = pressSelect(q, 'ref', 'calc', 1200, MS)
// 그 사이 닫힌 탭은 보내지 않는다. 지금 탭 닫기(옮길 이웃은 서버가 정한다)도 같은 기다림이다.
q = createSelectQueue()
sentSelect(q, null, 'calc', 0)
pressSelect(q, 'ref', 'calc', 50, MS)
out.closed = settleSelect(q, 'plan', 300, MS, ['home', 'plan'], false, GRACE)
process.stdout.write(JSON.stringify(out))
"""


def test_taps_while_a_tab_move_is_in_flight_wait_and_only_the_last_is_sent() -> None:
    """옮기는 동안 누른 탭은 옮긴 화면의 탭 줄이 오고 그 회차가 다 돈 뒤(가벼운 화면)에 마지막
    누름만 보낸다 — 0.1~0.2초 간격으로 두 탭을 누르면 둘째 누름이 떠나는 화면 주소로 회차를 청하거나
    탭 줄이 온 그리기 안에서 보내져 트리거 값을 잃어 둘 다 먹히지 않았다(E2E 결함, `_on_select`
    「빠른 두 번 누름도 마지막 누름이 맞다」)."""
    out = _node(_QUEUE_RUNNER)

    assert (out["first"], out["second"], out["third"]) == ("send", "wait", "wait")
    assert out["early"] is None
    assert out["running"] is None
    assert out["settled"] == "ref"
    assert out["idle"] == [None, None, "none"]
    assert out["same"] is None
    assert out["timeout"] == [None, "ref"]
    assert out["late"] == "send"
    assert out["closed"] is None


_SLOW_SCREEN_RUNNER = """
const MS = 10000
const GRACE = 1000
const ids = ['home', 'plan', 'ref']
const out = {}
// 생산 계획(plan)에서 HOME 탭 — HOME 첫 계산이 몇 초 돈다(회차 표지가 늘 「돈다」).
let q = createSelectQueue()
sentSelect(q, 'home', 'plan', 0)
out.arrive = settleSelect(q, 'home', 300, MS, ids, true, GRACE)
out.inGrace = settleSelect(q, 'home', 1250, MS, ids, true, GRACE)
out.afterGrace = settleSelect(q, 'home', 1300, MS, ids, true, GRACE)
out.cleared = q.flight === null
// 계산 중(2초)에 누른 생산 계획 탭은 기다리지 않고 곧바로 간다 —
// 서버가 곧바로 새 회차로 받는다(runner.fastReruns).
out.press = pressSelect(q, 'plan', 'home', 2000, MS)
// HOME 탭 뒤 0.15초에 누른 기준 정보 탭은 HOME 탭 줄이 온 뒤 GRACE 에 간다 —
// HOME 이 끝나기를 기다리지 않는다.
q = createSelectQueue()
sentSelect(q, 'home', 'plan', 0)
out.rapidPress = pressSelect(q, 'ref', 'plan', 150, MS)
out.rapid = [
  settleSelect(q, 'home', 300, MS, ids, true, GRACE),
  settleSelect(q, 'home', 1299, MS, ids, true, GRACE),
  settleSelect(q, 'home', 1300, MS, ids, true, GRACE),
]
// 탭 줄을 처음 본 때부터 센다 — 늦게 본 탭 줄은 그때부터다(회차가 끝나면 그 전에도 간다).
q = createSelectQueue()
sentSelect(q, 'home', 'plan', 0)
pressSelect(q, 'ref', 'plan', 100, MS)
out.lateArrival = [
  settleSelect(q, 'plan', 2000, MS, ids, true, GRACE),
  settleSelect(q, 'home', 2500, MS, ids, true, GRACE),
  settleSelect(q, 'home', 3499, MS, ids, true, GRACE),
  settleSelect(q, 'home', 3500, MS, ids, true, GRACE),
]
process.stdout.write(JSON.stringify(out))
"""


def test_a_tap_while_the_moved_screen_still_computes_is_sent_after_a_short_grace() -> None:
    """옮긴 화면이 오래 돌 때(HOME 첫 계산) 누른 탭은 그 회차가 끝나기를 기다리지 않는다 — 탭
    줄이 온 뒤 `MOVED_GRACE_MS` 가 지나면 보내고 서버가 곧바로 새 회차로 받는다(`fastReruns`).
    회차 끝까지만 기다리면 누른 탭이 HOME 계산과 브라우저 그리기가 끝날 때까지 묶였다(사내 리뷰
    202610271800 발견 3 — HOME 로딩 끝 + 약 2초)."""
    out = _node(_SLOW_SCREEN_RUNNER)

    assert [out["arrive"], out["inGrace"], out["afterGrace"]] == [None, None, None]
    assert out["cleared"] is True
    assert out["press"] == "send"
    assert out["rapidPress"] == "wait"
    assert out["rapid"] == [None, None, "ref"]
    assert out["lateArrival"] == [None, None, None, "ref"]
    assert "const MOVED_GRACE_MS = 1000" in JS
    assert "BUSY_MS, open, running, MOVED_GRACE_MS)" in JS


_LOST_RUNNER = """
const QUIET = 600
const IDLE = 2000
const ids = ['home', 'plan', 'ref', 'mod']
const out = {}
const send = (q, id, at, extra = {}) => {
  sentSelect(q, id, 'mod', at, { path: '/mod', ...extra })
  return q.flight
}
// 모듈 화면(mod)의 단추 회차가 막 끝난 뒤 Space(plan) 탭 — 트리거가 지워져
// 서버는 모듈 화면을 다시 돈다. 회차 표지: 보낼 때는 앞 회차의 「돈다」 가 남아
// 있다가 → 「돌지 않음」(10) → 트리거 없는 회차 「돈다」(40) → 끝(120).
let q = createSelectQueue()
let run = createRunMark(true)
let f = send(q, 'plan', 0)
markRun(run, false, 10)
out.staleEnd = lostSelect(f, 'mod', '/mod', false, run, 700, QUIET, IDLE)
markRun(run, true, 40)
out.running = lostSelect(f, 'mod', '/mod', true, run, 700, QUIET, IDLE)
markRun(run, false, 120)
out.quiet = [
  lostSelect(f, 'mod', '/mod', false, run, 719, QUIET, IDLE),
  lostSelect(f, 'mod', '/mod', false, run, 720, QUIET, IDLE),
]
// 기다리던 누름이 없으면 그 고르기를 다시 보낸다 — 다시 보낸 고르기는 또 보내지 않는다.
out.again = resendTarget(q, 'mod', ids)
out.cleared = [q.flight, q.waiting]
f = send(q, 'plan', 800, { resent: true })
out.resentOnce = lostSelect(f, 'mod', '/mod', false, run, 5000, QUIET, IDLE)
// 그 사이 누른 탭이 있으면 마지막 누름을 보낸다(마지막 누름이 이긴다) — 닿지 않은 고르기는 버린다.
q = createSelectQueue()
f = send(q, 'plan', 0)
pressSelect(q, 'ref', 'mod', 30, 10000)
out.last = resendTarget(q, 'mod', ids)
// 마지막 누름이 지금 화면이거나 닫힌 탭이면 보내지 않는다.
q = createSelectQueue()
send(q, 'plan', 0)
pressSelect(q, 'mod', 'mod', 30, 10000)
out.backHere = resendTarget(q, 'mod', ids)
q = createSelectQueue()
send(q, 'plan', 0)
out.closedTab = resendTarget(q, 'mod', ['home', 'mod'])
// 닿은 고르기: 서버가 st.switch_page 로 그 회차를 일찍 끝내고(돌지 않음 — 회차 끝
// GC) 옮긴 화면 회차가 선다. 옮긴 화면의 탭 줄이 왔으면(arrived · 지금 탭이 바뀜)
// 닿은 것이다.
q = createSelectQueue()
run = createRunMark(false)
f = send(q, 'plan', 0)
markRun(run, true, 20)
markRun(run, false, 60)
out.switchGap = lostSelect(f, 'mod', '/mod', false, run, 400, QUIET, IDLE)
markRun(run, true, 450)
out.arrivedActive = lostSelect(f, 'plan', '/mod', true, run, 2000, QUIET, IDLE)
f.arrived = 500
markRun(run, false, 900)
out.arrived = lostSelect(f, 'mod', '/mod', false, run, 5000, QUIET, IDLE)
// 보낸 뒤 회차 표지가 한 번도 바뀌지 않았으면(짧은 회차가 한 그리기에 접힘) 더 오래 기다린다.
q = createSelectQueue()
run = createRunMark(false)
f = send(q, 'plan', 0)
out.idle = [
  lostSelect(f, 'mod', '/mod', false, run, 1999, QUIET, IDLE),
  lostSelect(f, 'mod', '/mod', false, run, 2000, QUIET, IDLE),
]
// 주소가 바뀌었으면(뒤로가기 · 링크) 다른 길로 옮긴 것이다. 지금 탭 닫기(id
// 없음)는 다시 보내지 않는다.
out.otherPath = lostSelect(f, 'mod', '/other', false, run, 5000, QUIET, IDLE)
q = createSelectQueue()
f = send(q, null, 0)
out.closing = lostSelect(f, 'mod', '/mod', false, run, 5000, QUIET, IDLE)
// 회차 표지는 「돈다」 · 「돌지 않음」 이 바뀐 때만 적는다(돈다 → 다시 청함은 같은 「돈다」).
run = createRunMark(false)
markRun(run, scriptRunning('running'), 5)
markRun(run, scriptRunning('rerunRequested'), 9)
out.mark = [run.startedAt, run.changedAt, scriptRunning('notRunning'), scriptRunning(null)]
process.stdout.write(JSON.stringify(out))
"""


def test_a_tab_select_that_never_reached_the_server_is_sent_once_more() -> None:
    """앞 회차 끝(`script_finished`)을 받은 직후 몇 ms 안에 누른 탭은 Streamlit 1.63
    프런트가 회차 요청을 보내기 전에 트리거 칸을 지워(`removeInactiveWidgetState` —
    Components v2 트리거 칸은 요소 id 가 아니다) 서버에 닿지 않았다. 요청은 트리거 없이
    나가 지금 화면이 다시 돌고 탭 줄은 10초 뒤 기다림을 말없이 놓았다(T1 — 모듈 「하나
    더」 · Capa Chatbot 추천 질문 직후 Space 탭, CPU 1배 약 5~10ms · 4배 약 25ms 창).
    보낸 뒤 선 회차가 끝나 `LOST_QUIET_MS` 동안 조용한데 옮긴 화면의 탭 줄이 오지
    않았으면 그 사이 누른 마지막 탭, 없으면 그 고르기를 한 번만 다시 보낸다. 닿은
    고르기는 `st.switch_page` 로 회차를 일찍 끝내 옮긴 화면이 곧 서므로 그 사이의 짧은
    「돌지 않음」 으로는 다시 보내지 않는다."""
    out = _node(_LOST_RUNNER)

    assert out["staleEnd"] is False
    assert out["running"] is False
    assert out["quiet"] == [False, True]
    assert out["again"] == {"id": "plan", "again": True}
    assert out["cleared"] == [None, None]
    assert out["resentOnce"] is False
    assert out["last"] == {"id": "ref", "again": False}
    assert out["backHere"] is None
    assert out["closedTab"] is None
    assert out["switchGap"] is False
    assert out["arrivedActive"] is False
    assert out["arrived"] is False
    assert out["idle"] == [False, True]
    assert out["otherPath"] is False
    assert out["closing"] is False
    assert out["mark"] == [5, 5, False, False]
    assert "const LOST_QUIET_MS = 600" in JS and "const LOST_IDLE_MS = 2000" in JS


def test_the_lost_select_check_watches_the_run_mark_and_resends_without_asking_again() -> None:
    """닿지 않은 고르기는 회차 표지가 바뀐 때(`MutationObserver` — 100ms 마다 보는
    `settle` 은 수십 ms 회차를 놓친다)로 가리고, 기다림 끝(`settleSelect`)보다 먼저
    본다. 다시 보낼 때 화면은 그대로라 앞서 물어 지나온 떠나기는 다시 묻지 않고, 떠날 때
    지켜보기를 걷는다."""
    settle = JS[JS.index("  function settle() {") :]
    settle = settle[: settle.index("\n  }\n")]
    assert settle.index("lostSelect(S.queue.flight") < settle.index("settleSelect(S.queue")
    assert "resendLost(open)" in settle
    resend = JS[JS.index("  function resendLost(open) {") :]
    resend = resend[: resend.index("\n  }\n")]
    assert "resendTarget(S.queue, S.data.active, open)" in resend
    assert "sendSelect(chosen, opened, lost.leave, target.again), lost.at)" in resend
    watch = JS[JS.index("const appRoot = document.querySelector(APP_ROOT)") :]
    watch = watch[: watch.index("\n  }\n")]
    observer = "new MutationObserver(() => markRun(S.run, readRun(), Date.now(), HOLD_QUIET_MS))"
    assert observer in watch
    assert "attributeFilter: ['data-test-script-state']" in watch
    cleanup = JS[JS.rindex("return () => {") :]
    assert "if (S.runWatch) S.runWatch.disconnect()" in cleanup
    moving = JS[JS.index("const moving = (id, resent = false) => {") :]
    moving = moving[: moving.index("\n  }\n")]
    assert "path: window.location.pathname, leave: S.data.leave || '', resent" in moving


def test_new_data_never_sends_a_trigger_from_inside_the_component_render() -> None:
    """새 data 로 부품이 다시 불릴 때 보낸 이동·붙든 누름은 그 함수 **밖**(다음 차례)에서 본다.
    탭 줄이 온 그리기 안에서 트리거를 보내면 Streamlit 프런트가 그 값을 회차 요청에 싣지 않아
    누름이 사라졌다(사외 사본 30번 중 4번 — 서버에 닿은 요청에 탭 줄 칸이 없었다)."""
    tail = JS[JS.rindex("// 새 data 가 왔다") : JS.rindex("return () => {")]
    assert "S.settleTimer = setTimeout(() => settle(), 0)" in tail
    assert "S.holdTimer = setTimeout(() => release(), 0)" in tail
    assert "if (S.queue.flight !== null) settle()" not in JS
    assert "if (S.hold) release()" not in JS


_HOLD_RUNNER = """
const out = {}
// 편집표에서 막 손을 뗀 누름인가 — 누를 때 포커스가 편집표였거나 마지막 편집표 입력이 5초 안이다.
out.pending = [
  editPending(1000, -Infinity, true, 5000),
  editPending(1000, 900, false, 5000),
  editPending(9000, 900, false, 5000),
]
// 칸을 쓰는 중에 탭을 누름 — 편집기가 바깥 누름에 편집을 적용해 회차를 청한다.
// 서버가 답하기 전(돌지 않음·data 그대로)에는 기다리고, 회차가 도는 동안도 기다리며,
// 새 data(편집 회차의 탭 줄 — leave 가 찼다)가 오고 회차가 끝나면 그때 묻고 보낸다.
const before = { leave: '' }
const after = { leave: '기준 정보 · UPEH' }
const hold = { at: 0, data: before }
out.flow = [
  holdVerdict(hold, 100, false, before, 400, 10000),
  holdVerdict(hold, 200, true, before, 400, 10000),
  holdVerdict(hold, 300, true, after, 400, 10000),
  holdVerdict(hold, 350, false, after, 400, 10000),
]
// 편집이 회차를 청하지 않았으면(값이 같다) 최소 기다림 뒤 보낸다.
// 회차가 끝없이 돌면 최대 기다림 뒤 보낸다.
out.noRun = [
  holdVerdict(hold, 399, false, before, 400, 10000),
  holdVerdict(hold, 400, false, before, 400, 10000),
]
out.cap = holdVerdict(hold, 10000, true, before, 400, 10000)
// 붙든 사이 주소가 바뀌었으면(뒤로가기 · 본문 이동) 회차가 도는 중이어도 곧바로 버린다.
const placed = { at: 0, data: before, path: '/list' }
out.moved = [
  holdVerdict(placed, 100, true, before, 400, 10000, '/'),
  holdVerdict(placed, 100, false, after, 400, 10000, '/'),
  holdVerdict(placed, 10000, true, before, 400, 10000, '/'),
]
out.stayed = [
  holdVerdict(placed, 100, true, before, 400, 10000, '/list'),
  holdVerdict(placed, 500, false, after, 400, 10000, '/list'),
]
process.stdout.write(JSON.stringify(out))
"""


def test_a_press_right_after_a_table_edit_waits_for_that_edit_before_asking_to_leave() -> None:
    """떠나기 확인은 앞 회차 data 의 `leave` 로 정한다. 편집표 칸을 쓰는 중이거나 Enter 직후 0.2초
    안에 다른 탭을 누르면 그 편집을 실은 회차가 아직 돌아오지 않아 확인 없이 옮기고 편집이 말없이
    사라졌다(E2E 결함 — 기준 정보 UPEH). 편집표에서 막 손을 뗀 누름은 그 회차가 돌아올 때까지
    붙들었다가 새 data 로 묻는다."""
    out = _node(_HOLD_RUNNER)

    assert out["pending"] == [True, True, False]
    assert out["flow"] == ["wait", "wait", "wait", "go"]
    assert out["noRun"] == ["wait", "go"]
    assert out["cap"] == "go"
    assert out["moved"] == ["drop", "drop", "drop"]
    assert out["stayed"] == ["wait", "go"]


def test_leaving_presses_consult_the_edit_hold_before_asking() -> None:
    """다른 탭 고르기와 지금 탭 × 는 묻기(`leaveOk`) 전에 편집표에서 막 손을 뗀 누름인지
    본다. 누르는 순간의 편집표 포커스는 `pointerdown`(포커스가 탭으로 옮기기 전)에서 적는다."""
    select = JS[JS.index("const select = (item, opened = null) => {") :]
    assert select.index("const pending = leaving()") < select.index("if (fresh() && !pending)")
    assert select.index("if (fresh() && !pending)") < select.index("holding(item")
    close = JS[JS.index("const close = (item) => {") :]
    assert close.index("leaving()") < close.index("!fresh()") < close.index("closeNow(item)")
    assert "S.pressFromGrid = S.gridFocused" in JS
    assert "document.addEventListener(type, S.onEdit, true)" in JS
    assert "document.removeEventListener(type, S.onEdit, true)" in JS


def test_a_switch_page_leaves_the_leaving_entry_with_its_own_address() -> None:
    """`st.switch_page` 의 첫 쌓기는 떠나는 칸 주소를 옮길 화면 인자로 바꾼다 — HOME 칸이면 HOME
    기록 칸이 `/?process=…&from=home` 이 되어, 뒤로가기로 돌아온 HOME 에서 사이드바로 옮기면 그
    인자가 따라가 링크처럼 적용됐다(E2E 결함 — HOME 칸 이동이 세 칸을 쌓고 첫 칸이 인자 달린 HOME).
    옮긴 화면을 곧이어 같은 인자로 쌓으면 떠나는 칸을 원래 주소로 되돌린다. 링크 인자를 받아 지운
    칸은 되살리지 않는다."""
    out = _node(_LEAVING_RUNNER)

    assert out["home"] == [["/", "/process_capa_detail"], 1]
    assert out["consumed"] == ["/", "/process_capa_detail", "/required_shortening"]
    assert out["late"] == ["/required_shortening?k=1", "/space_status?k=1"]


def test_moving_taps_arm_the_queue_first_and_the_history_guard_is_one_per_document() -> None:
    """다른 탭 고르기와 지금 탭 닫기(서버가 이웃으로 옮긴다)는 트리거를 보내기 **전에** 누름
    기다림을 건다. 기록 지킴이는 걸고 풀지 않고 늘 걸려 있다 — 문서에 하나다."""
    send_select = JS.index("S.send('select'")
    assert JS.rindex("moving(item.dataset.id, resent)", 0, send_select) > JS.rindex(
        "busy(item)", 0, send_select
    )
    send_close = JS.index("S.send('close'")
    assert 0 < JS.rindex("if (leaving) moving(null)", 0, send_close)
    assert "historyGuard" not in JS
    assert "if (!window.__capaHistoryGuard) {" in JS
    assert "window.__capaHistoryGuard = guardHistory(window.history" in JS
    # 옮긴 화면 회차가 다 돌았는지는 Streamlit 뿌리의 회차 표지로 본다(1.63 프런트 속성).
    assert "data-test-script-state" in JS and "'running'" in JS


_PRESS_RUNNER = """
const MS = 500
const PX = 8
const out = {}
// 「기준 정보」(ref) × 를 (300, 20) 에서 누른 직후 —
// 숨긴 자리로 「산출 결과」(calc) 의 × 나 핀이 당겨 왔다.
const last = { id: 'ref', at: 1000, x: 300, y: 20 }
out.doubleClick = strayPress(last, 'calc', 1002, 300, 20, MS, PX)
out.slowSecond = strayPress(last, 'calc', 1300, 301, 21, MS, PX)
// 더블클릭 창이 지난 누름·자리를 옮긴 누름·같은 탭의 둘째 누름(핀 두 번)은 그대로 받는다.
out.afterWindow = strayPress(last, 'calc', 1500, 300, 20, MS, PX)
out.moved = strayPress(last, 'calc', 1100, 340, 20, MS, PX)
out.sameTab = strayPress(last, 'ref', 1002, 300, 20, MS, PX)
out.first = strayPress(null, 'calc', 1002, 300, 20, MS, PX)
process.stdout.write(JSON.stringify(out))
"""


def test_a_second_press_that_lands_on_the_tab_that_slid_under_the_pointer_is_dropped() -> None:
    """× 를 더블클릭하면 누른 탭은 남고 × 자리로 밀려 들어온 이웃 탭이 닫혔다 — 닫은 탭을 누르자마자
    숨겨 이웃이 당겨 오고, 같은 프레임의 'close' 둘은 마지막 것만 서버에 닿았다(E2E 결함 — 지금 탭의
    왼쪽 탭이면 지금 탭이 고정되고, 0.3초 간격 두 번이면 탭 둘이 닫혔다). 닫기·고정 뒤 더블클릭
    창(0.5초) 안에 같은 자리로 온 누름이 다른 탭에 닿으면 버린다."""
    out = _node(_PRESS_RUNNER)

    assert out == {
        "doubleClick": True,
        "slowSecond": True,
        "afterWindow": False,
        "moved": False,
        "sameTab": False,
        "first": False,
    }


def test_every_press_on_the_strip_consults_the_double_press_guard_first() -> None:
    """× ·핀·탭 누름과 가운데 단추 닫기 모두 보내기 전에 앞 닫기·고정 누름의 꼬리인지
    본다. 닫기·고정만 그 누름을 적는다(고르기는 목록을 움직이지 않는다). 키보드로 누른
    단추(`detail` 0)는 좌표가 없어 보지 않는다."""
    click = JS[JS.index("list.onclick = (event) => {") :]
    click = click[: click.index("\n  }\n")]
    assert click.index("if (stray(event, item)) return") < click.index("close(item)")
    assert click.index("if (stray(event, item)) return") < click.index("S.send('pin'")
    assert click.index("if (stray(event, item)) return") < click.index("select(item)")
    assert click.count("pressed(event, item)") == 2
    aux = JS[JS.index("list.onauxclick = (event) => {") :]
    aux = aux[: aux.index("\n  }\n")]
    assert aux.index("if (stray(event, item)) return") < aux.index("pressed(event, item)")
    assert aux.index("pressed(event, item)") < aux.index("close(item)")
    assert "event.detail > 0" in JS


_ORDER_RUNNER = """
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const out = cases.map((c) => {
  if (c.op === 'pin') return pinnedOrder(c.ids, c.pinned, c.id, c.pin)
  if (c.op === 'move') return movedOrder(c.ids, c.pinned, c.id, c.before)
  if (c.op === 'closable') return closableIds(c.ids, c.pinned)
  if (c.op === 'merge') return mergedOrder(c.ids, c.pinned, c.want)
  const plan = keyboardMove(c.ids, c.pinned, c.id, c.step)
  return plan === null ? null : movedOrder(c.ids, c.pinned, c.id, plan.before).ids
})
process.stdout.write(JSON.stringify(out))
"""


def _order_cases() -> tuple[list[dict[str, Any]], list[Any]]:
    """`<tabs-order>` 과 서버 규칙을 맞댈 표 — (JS 에 줄 경우, 파이썬 답)."""
    from capa_simulation.navigation import (
        CAPA_CHATBOT,
        HOME,
        LOAD_CONVERSION,
        SCENARIO_MANAGEMENT,
    )
    from capa_simulation.page_tabs_state import TabStrip, arranged, moved, pinned_to

    h, a, b, c = HOME.path, LOAD_CONVERSION.path, SCENARIO_MANAGEMENT.path, CAPA_CHATBOT.path
    gone = "app_pages/gone.py"
    strips = [
        TabStrip((h, a, b, c), frozenset({h})),
        TabStrip((h, c, a, b), frozenset({h, c})),
        TabStrip((a, b, c), frozenset()),
        TabStrip((h, a), frozenset({h, a})),
        TabStrip((a,), frozenset()),
    ]
    cases: list[dict[str, Any]] = []
    answers: list[Any] = []
    for strip in strips:
        ids, pins = list(strip.paths), [p for p in strip.paths if p in strip.pinned]
        base = {"ids": ids, "pinned": pins}
        cases.append({**base, "op": "closable"})
        answers.append([p for p in ids if strip.closable(p)])
        # 그린 차례 입히기(`arranged` — 2026-11-03 묶어 보내기): 뒤집은 차례 · 모르는 탭 · 빠진 탭 ·
        # 겹침.
        for want in (
            list(reversed(ids)),
            [gone, *ids[1:], ids[0]],
            ids[1:],
            [*ids[:1], *ids[:1], *reversed(ids)],
            [],
        ):
            cases.append({**base, "op": "merge", "want": want})
            result = arranged(strip, want)
            answers.append(
                {
                    "ids": list(result.paths),
                    "pinned": [p for p in result.paths if p in result.pinned],
                }
            )
        for target in [*ids, gone]:
            for pin in (True, False):
                cases.append({**base, "op": "pin", "id": target, "pin": pin})
                result = pinned_to(strip, target, pin)
                answers.append(
                    {
                        "ids": list(result.paths),
                        "pinned": [p for p in result.paths if p in result.pinned],
                    }
                )
            for before in [*ids, gone, None]:
                cases.append({**base, "op": "move", "id": target, "before": before})
                result = moved(strip, target, before)
                answers.append(
                    {
                        "ids": list(result.paths),
                        "pinned": [p for p in result.paths if p in result.pinned],
                    }
                )
            if target == gone:
                continue
            for step in (-1, 1):
                cases.append({**base, "op": "key", "id": target, "step": step})
                index, to = ids.index(target), ids.index(target) + step
                if target in strip.pinned or to < len(pins) or to >= len(ids):
                    answers.append(None)
                else:
                    swapped = list(ids)
                    swapped[index], swapped[to] = swapped[to], swapped[index]
                    answers.append(swapped)
    return cases, answers


def test_the_script_draws_presses_with_the_same_rules_as_the_server() -> None:
    """누르자마자 그린 차례가 서버 목록과 같아야 페이지를 다시 돌리지 않는다 —
    고정(`pinned_to`)·차례 (`moved`)·닫기 단추(`closable`)를 파이썬과 같은 표로 맞댄다. 키보드 한
    칸은 이웃과 자리를 바꾸고 고정 묶음을 넘지 않는다."""
    cases, answers = _order_cases()
    got = run_js_json(
        _sections() + "\n" + _ORDER_RUNNER, what="탭 줄 JS 구획 시험", stdin=json.dumps(cases)
    )
    wrong = [
        (case, want, have)
        for case, want, have in zip(cases, answers, got, strict=True)
        if want != have
    ]
    assert not wrong, wrong[:3]
    assert len(cases) > 150


_BATCH_RUNNER = """
const out = {}
const H = 'h', A = 'a', B = 'b', C = 'c', D = 'd'
const start = { ids: [H, A, B, C, D], pinned: [H] }
// 끝 탭 D 를 80ms 간격으로 왼쪽 · 왼쪽 · 오른쪽 · 왼쪽 — 그릴 때마다 담고, 쉼(400ms) 안에는
// 기다린다.
const batch = createMoveBatch()
let drawn = start
let sends = 0
const verdicts = []
let t = 0
for (const step of [-1, -1, 1, -1]) {
  const plan = keyboardMove(drawn.ids, drawn.pinned, D, step)
  drawn = movedOrder(drawn.ids, drawn.pinned, D, plan.before)
  dueMove(batch, drawn, t)
  verdicts.push(moveVerdict(batch, drawn, knownOrder(batch, start), t + 50, 400, false, 10000))
  t += 80
}
out.burstWaits = verdicts
// 마지막 누름 뒤 399ms 는 아직 쉼, 400ms 에 보낸다 — 앱이 돌면 끝날 때까지(길어야 10초) 더
// 기다린다.
const last = t - 80
out.quiet = [
  moveVerdict(batch, drawn, knownOrder(batch, start), last + 399, 400, false, 10000),
  moveVerdict(batch, drawn, knownOrder(batch, start), last + 400, 400, true, 10000),
  moveVerdict(batch, drawn, knownOrder(batch, start), last + 10000, 400, true, 10000),
  moveVerdict(batch, drawn, knownOrder(batch, start), last + 400, 400, false, 10000),
]
const verdict = (b, d, known, now, busy) =>
  moveVerdict(b, d, knownOrder(b, known), now, 400, busy, 10000)
const seq = claimOrder(batch, drawn, last + 400)
sends += 1
const after = verdict(batch, drawn, start, last + 900, false)
out.sent = { seq, ids: batch.sent.ids, due: batch.due, after }
// 보낸 차례가 data 에 오기 전에 다시 처음 차례로 되돌리면 — 서버가 아는 것은 보낸 차례라 보낸다.
dueMove(batch, start, last + 1000)
out.backToStartAfterSend = verdict(batch, start, start, last + 1400, false)
// 보내기 전에 되돌아오면(왼쪽 갔다 오른쪽) 서버가 이미 아는 차례 — 보내지 않는다.
const round = createMoveBatch()
const left = movedOrder(start.ids, start.pinned, D, C)
dueMove(round, left, 0)
dueMove(round, start, 80)
out.roundTrip = moveVerdict(round, start, knownOrder(round, start), 480, 400, false, 10000)
// 새 data — 앞 번호(낡은 data)는 보낸 그림을 놓지 않고 그 차례를 data 목록에 입힌다(새 탭 E 는
// 뒤에).
const fresh = createMoveBatch()
const moved = { ids: [H, D, A, B, C], pinned: [H] }
claimOrder(fresh, moved, 0)
const stale = { ids: [H, A, B, C, D, 'e'], pinned: [H] }
dataArrived(fresh, 0, 300, 2000)
out.staleShown = shownOrder(fresh, stale)
out.staleKept = fresh.sent !== null
// 서버가 받은 번호가 오면 놓고 data 그대로.
dataArrived(fresh, 1, 600, 2000)
const confirmed = { ids: [H, D, A, B, C, 'e'], pinned: [H] }
out.confirmed = { sent: fresh.sent, shown: shownOrder(fresh, confirmed) }
// 받은 흔적 없이 2초가 지난 data — 곧 다시 보내게 담는다(번호는 data 의 것 아래로 붙이지 않는다).
const lost = createMoveBatch()
claimOrder(lost, moved, 0)
dataArrived(lost, 0, 2500, 2000)
const again = verdict(lost, moved, start, 2500, false)
out.lost = { due: lost.due && lost.due.ids, sent: lost.sent, verdict: again }
const resumed = createMoveBatch()
dataArrived(resumed, 57, 0, 2000)
out.resumedSeq = claimOrder(resumed, moved, 0)
out.sends = sends
process.stdout.write(JSON.stringify(out))
"""


def test_consecutive_tab_moves_are_drawn_at_once_and_sent_once_after_a_pause() -> None:
    """연달아 옮긴 차례는 곧바로 그리고 서버에는 마지막 그림만 한 번 보낸다(`<tabs-batch>`,
    2026-11-03 사용자 검수 — 「몇 번 연속으로 좌우로 움직이는 경우 불필요한 로딩이 발생하거나 멈추는
    경우」). 쉼 안의 누름은 기다리고, 앱이 돌면 끝날 때까지(길어야 `BUSY_MS`) 더 기다린다. 서버가
    아는 차례(data, 아직 따라오지 않은 보낸 그림이 있으면 그것)와 같으면 보내지 않는다. 새 data 가
    앞 번호면 보낸 그림을 그 위에 입혀 보이고, 서버가 받은 번호가 오면 놓으며, 받은 흔적 없이 오래면
    다시 담는다."""
    out = _node(_BATCH_RUNNER)
    assert out["burstWaits"] == ["wait"] * 4
    assert out["quiet"] == ["wait", "wait", "send", "send"]
    assert out["sent"] == {"seq": 1, "ids": ["h", "a", "d", "b", "c"], "due": None, "after": "idle"}
    assert out["backToStartAfterSend"] == "send"
    assert out["roundTrip"] == "drop"
    assert out["staleShown"] == {"ids": ["h", "d", "a", "b", "c", "e"], "pinned": ["h"]}
    assert out["staleKept"] is True
    assert out["confirmed"] == {
        "sent": None,
        "shown": {"ids": ["h", "d", "a", "b", "c", "e"], "pinned": ["h"]},
    }
    assert out["lost"] == {"due": ["h", "d", "a", "b", "c"], "sent": None, "verdict": "send"}
    assert out["resumedSeq"] == 58
    assert out["sends"] == 1


def test_a_move_waits_for_a_running_app_and_presses_take_the_unsent_order_along() -> None:
    """차례 바꾸기는 누를 때 보내지 않는다 — 담고(`dueMove`) 쉼 뒤 `flushMove` 가 앱 · 옮기는 누름 ·
    붙든 누름 · 끌기가 끝났을 때 보낸다. 새 data 가 오면 그 그림을 먼저 입혀 놓아(`shownOrder`)
    옮기던 탭이 data 차례로 밀렸다 돌아오지 않는다. 키보드 대안은 그린 뒤 초점을 옮긴 탭에 둔다."""
    commit = JS[JS.index("function commitMove(item, before) {") :]
    commit = commit[: commit.index("\n  }\n")]
    assert "S.send(" not in commit
    assert commit.index("arrange(plan)") < commit.index("dueMove(S.moves, plan, Date.now())")
    assert "setTimeout(() => flushMove(), MOVE_SEND_MS)" in commit
    flush = JS[JS.index("function flushMove() {") :]
    flush = flush[: flush.index("\n  }\n")]
    for wait in ("appRunning()", "S.queue.flight !== null", "S.hold !== null", "S.drag.on"):
        assert wait in flush, wait
    assert flush.index("moveVerdict(") < flush.index("claimOrder(") < flush.index("S.send('move'")
    head = JS[JS.index("export default function") :]
    place = head.index("const placed = shownOrder(S.moves, dataOrder)")
    assert head.index("dataArrived(S.moves,") < place < head.index("placed.ids.forEach(")
    assert "const MOVE_SEND_MS = 400" in JS
    keys = JS[JS.index("list.onkeydown = (event) => {") :]
    keys = keys[: keys.index("\n  }\n")]
    assert keys.index("commitMove(item, plan.before)") < keys.index("tab.focus(")
    assert "clearTimeout(S.moveTimer)" in JS[JS.rindex("return () => {") :]


_DRAG_RUNNER = """
const out = {}
// 마우스·펜 — 가로로 5px 를 넘어야 끌기다. 세로만 움직이면 끌지 않는다.
out.mouse = [dragStarts('mouse', 5, 0, 0, 5, 350), dragStarts('mouse', -6, 0, 0, 5, 350),
  dragStarts('pen', 0, 40, 900, 5, 350)]
// 터치 — 길게 누른 뒤에야 끌기, 그 전에 움직이면 목록 굴리기라 그만둔다.
out.touch = [dragStarts('touch', 2, 2, 100, 5, 350), dragStarts('touch', 9, 0, 100, 5, 350),
  dragStarts('touch', 2, 1, 350, 5, 350)]
// 놓을 자리 — 다른 탭 가운데를 지난 수. 고정 탭 수(1) 아래로는 내려가지 않는다.
const mids = [40, 140, 240, 340]
out.slots = [dropSlot(mids, 10, 1), dropSlot(mids, 141, 1), dropSlot(mids, 239, 1),
  dropSlot(mids, 500, 1), dropSlot(mids, 10, 0)]
// 가장자리 굴리기 — 가장자리에 가까울수록 빠르고 안쪽에서는 멈춘다.
out.edge = [edgeSpeed(100, 100, 600, 32, 12), edgeSpeed(120, 100, 600, 32, 12),
  edgeSpeed(300, 100, 600, 32, 12), edgeSpeed(590, 100, 600, 32, 12), edgeSpeed(700, 100, 600, 32,
  12)]
// 끈 뒤 400ms 안의 누름만 버린다.
out.click = [dragClick(null, 0, 400), dragClick(1000, 1399, 400), dragClick(1000, 1400, 400)]
process.stdout.write(JSON.stringify(out))
"""


def test_a_drag_starts_past_a_slop_stops_at_the_pinned_group_and_swallows_its_click() -> None:
    """끌기 판정 — 마우스는 가로 5px 문턱(그 전의 누름은 고르기·고정·× 그대로), 터치는 350ms 길게
    누르기 (그 전에 움직이면 목록 굴리기). 놓을 자리는 다른 탭 가운데를 지난 수이고 고정 묶음
    앞으로는 가지 않는다. 가장자리에서는 목록을 굴린다. 끈 뒤의 click 은 고르기로 보내지 않는다."""
    out = _node(_DRAG_RUNNER)

    assert out["mouse"] == ["wait", "drag", "wait"]
    assert out["touch"] == ["wait", "cancel", "drag"]
    assert out["slots"] == [1, 2, 2, 4, 0]
    assert out["edge"] == [-12, -5, 0, 9, 12]
    assert out["click"] == [False, True, False]


_DRAG_BOUND_RUNNER = """
const out = {}
// 넘친 줄(사본 1000px · 탭 10개 — 반박 검토 측정): 끄는 탭(91px) 밖 아홉 탭의 left.
// 모두 91px 로 줄었다. scrollWidth 928.
const lefts = [0, 186, 279, 372, 465, 558, 651, 744, 837]
const mids = lefts.map((left) => left + 91 / 2)
const low = 91
const high = 928 - 91
// 오른쪽 가장자리까지 끌었다 — 끄는 탭이 끝(high)에 묶인다. 맨 끝 자리(9)다.
const end = dragLeft(1000, low, high)
out.end = [end.left, end.bound, dropSlot(mids, end.left + 91 / 2, 1, end.bound)]
// 가운데만 보던 옛 판정은 끝에서 둘째(8)였다.
out.centerOnly = dropSlot(mids, high + 91 / 2, 1, null)
// 넘치지 않는 줄(사본 1500px): 고정 HOME(0·91)·VOC(93·91)·공정 Capa 상세(186·134) 앞으로
// 가용설비 현황(128px)을 끈다 — 고정 묶음 바로 뒤(1)다. 옛 판정은 끄는 탭 가운데가 이미 VOC
// 가운데를 지나 2였다.
const short = [45.5, 93 + 45.5, 186 + 67]
const front = dragLeft(-50, 91, 1155 - 128)
out.front = [front.left, front.bound, dropSlot(short, front.left + 64, 1, front.bound)]
out.frontCenterOnly = dropSlot(short, 91 + 64, 1, null)
// 두 끝 사이는 가운데로 센다. 고정 탭이 없으면 앞 끝은 맨 앞(0)이다.
const middle = dragLeft(300, low, high)
out.middle = [middle.left, middle.bound, dropSlot(mids, middle.left + 45.5, 1, middle.bound)]
out.noPin = dropSlot(mids, 0, 0, 'low')
process.stdout.write(JSON.stringify(out))
"""


def test_a_tab_dragged_against_either_end_lands_in_that_end_slot() -> None:
    """끄는 탭이 끝(고정 묶음 바로 뒤·목록 끝)에 묶이면 그 끝 자리다. 가운데만 보면 끄는 탭이 이웃
    탭보다 넓거나 같을 때 끝 자리에 못 놓였다 — 넘친 줄은 맨 끝에 놓을 수 없었고(끝에서 둘째),
    넘치지 않아도 긴 이름 탭을 짧은 이름 탭 앞에 놓을 수 없었다(2026-11-02 반박 검토)."""
    out = _node(_DRAG_BOUND_RUNNER)

    assert out["end"] == [837, "high", 9]
    assert out["centerOnly"] == 8
    assert out["front"] == [91, "low", 1]
    assert out["frontCenterOnly"] == 2
    assert out["middle"] == [300, None, 3]
    assert out["noPin"] == 0
    # 그리기도 그 판정을 쓴다 — 묶은 왼쪽과 닿은 끝을 함께 넘긴다.
    assert "dragLeft(d.x - box.left + list.scrollLeft - d.grab, d.low, high)" in JS
    assert "d.slot = dropSlot(mids, left + d.width / 2, d.pinned, bound)" in JS


_HELD_RELEASE_RUNNER = """
const out = {}
let held = 1
let endedAt = 1000
const step = (type, pointer, now) => {
  const next = heldRelease(held, type, pointer, now)
  held = next.held
  if (next.endedAt !== null) endedAt = next.endedAt
  return [held, next.endedAt]
}
// Esc 로 끌기를 접었다(1000ms) — 포인터 1 은 아직 눌려 있다. 다른 포인터의 놓음은 상관없다.
out.otherPointer = step('pointerup', 2, 1500)
// 손떨림 뒤 1800ms 에 놓았다 — 그 click(1801ms)은 버린다. 접은 시각부터만 세던 옛 판정은
// 버리지 못했다.
out.release = step('pointerup', 1, 1800)
out.click = [dragClick(endedAt, 1801, 400), dragClick(1000, 1801, 400)]
// 놓은 뒤에는 지켜보지 않는다 — 다음 누름의 click 은 고르기다.
out.afterRelease = step('pointerup', 1, 2600)
out.laterClick = dragClick(endedAt, 2600, 400)
// 놓음을 놓쳤다(창 밖에서 놓음) — 같은 포인터의 새 누름이 기다림을 거둔다. 그 누름의 click 은
// 고르기다.
held = 1
endedAt = 1000
out.missed = step('pointerdown', 1, 5000)
out.missedClick = dragClick(endedAt, 5100, 400)
// 포인터 취소 뒤에는 click 이 없다 — 기다림만 거둔다.
held = 1
out.cancel = step('pointercancel', 1, 6000)
out.none = heldRelease(null, 'pointerup', 1, 7000)
process.stdout.write(JSON.stringify(out))
"""


def test_a_drag_cancelled_with_escape_swallows_the_click_of_its_release() -> None:
    """Esc(또는 끄는 중 새 data)로 접은 끌기는 포인터가 아직 눌려 있다 — 그 포인터를 놓을 때의
    click 도 고르기로 보내지 않는다. 접은 시각부터 0.4초만 버리면 손을 떼기 전 작은 움직임 뒤 0.4초
    넘어 놓은 click 이 그 탭으로 화면을 옮겼다(2026-11-02 반박 검토 — 사본 1280: Esc · 3단계 되돌림
    · 0.8초 뒤 놓기 → `/reference_data`)."""
    out = _node(_HELD_RELEASE_RUNNER)

    assert out["otherPointer"] == [1, None]
    assert out["release"] == [None, 1800]
    assert out["click"] == [True, False]
    assert out["afterRelease"] == [None, None]
    assert out["laterClick"] is False
    assert out["missed"] == [None, None]
    assert out["missedClick"] is False
    assert out["cancel"] == [None, None]
    assert out["none"] == {"held": None, "endedAt": None}
    # Esc 와 끄는 중 새 data 는 눌린 포인터를 지켜보게 접고, 포인터 취소·떼어 냄은 그러지 않는다.
    assert "key.stopPropagation()\n        endDrag(false, true)\n" in JS
    assert "if (S.drag && S.endDrag) S.endDrag(false, true)" in JS
    assert "if (own(cancel)) endDrag(false) }" in JS
    end = JS[JS.index("const endDrag = (commit, pressed = false) => {") :]
    assert end.index("S.dragEndAt = Date.now()") < end.index("if (pressed) watchRelease(d.pointer)")
    watch = "for (const type of RELEASE_EVENTS) window.addEventListener(type, S.onRelease, true)"
    assert watch in JS
    cleanup = JS[JS.rindex("return () => {") :]
    assert "stopRelease()" in cleanup


_DRAG_PRESS_RUNNER = """
const out = {}
// 끌기를 1000ms 에 놓았다. 키보드로 누른 단추(Enter · Space — detail 0)는 놓은 자리의 click 이
// 아니다 — 창 안이어도 거르지 않는다. 포인터 누름(detail 1 · 2)과 detail 을 모르는 부름(옛 꼴)은
// 창 안이면 거른다.
out.keyboard = [dragClick(1000, 1060, 400, 0), dragClick(1000, 1399, 400, 0)]
out.pointer = [
  dragClick(1000, 1060, 400, 1), dragClick(1000, 1060, 400, 2), dragClick(1000, 1060, 400),
]
// 새 포인터 누름이 창을 닫는다(`list.onpointerdown` 이 `S.dragEndAt` 을 비운다) — 그 누름의
// click 은 창 안 시각이어도 고르기다.
out.afterPress = dragClick(null, 1060, 400, 1)
process.stdout.write(JSON.stringify(out))
"""


def test_a_fresh_press_or_a_key_press_right_after_a_drag_is_not_swallowed() -> None:
    """끌기를 놓은 뒤 0.4초(`DRAG_CLICK_MS`) 안의 누름은 놓은 자리의 click 으로 보아 버렸다 —
    놓은 자리의 click 이 오지 않은 끌기(헤드리스 Chrome 이 차례를 바꾼 끌기를 놓을 때)는 그 창이
    다음 진짜 누름(× · 핀 · 고르기 · 키보드 Enter)을 삼켰다(2026-11-03 탭 묶어 보내기 재검 — 놓은
    뒤 60 · 200 · 330ms 누름 무시). 2026-11-19 사용자 권장대로 — 새 포인터 누름이 창을 닫고 키보드
    누름(`detail` 0)은 거르지 않는다. 놓은 자리의 click(같은 누름의 포인터 click)은 그대로
    버린다."""
    out = _node(_DRAG_PRESS_RUNNER)

    assert out["keyboard"] == [False, False]
    assert out["pointer"] == [True, True, True]
    assert out["afterPress"] is False
    press = JS[JS.index("list.onpointerdown = (event) => {") :]
    press = press[: press.index("\n  }\n")]
    assert press.index("S.dragEndAt = null") < press.index("startDrag(event)")
    click = JS[JS.index("list.onclick = (event) => {") :]
    assert "dragClick(S.dragEndAt, Date.now(), DRAG_CLICK_MS, event.detail)" in click
    # 끌기를 놓을 때(`endDrag`)와 접은 끌기의 포인터를 놓을 때(`heldRelease`)만 창을 연다.
    assert JS.count("S.dragEndAt = Date.now()") == 1
    assert "if (next.endedAt !== null) S.dragEndAt = next.endedAt" in JS


_LINKS_RUNNER = """
const MS = 1000
const pages = {
  '': 'HOME', plan: '생산 계획', ref: '기준 정보', calc: '산출 결과',
  wip_status: '표준 대비 재공 현황', dynamic_capa: '현황 요약',
  a: 'A', b: 'B', c: 'C', d: 'D', e: 'E',
}
const nine = ['', 'plan', 'ref', 'calc', 'a', 'b', 'c', 'd', 'e']
const verdict = (open, href, flight, epoch, now) =>
  linkVerdict(pages, open, 10, href, linkOpening(flight, epoch, now, MS))
const out = {}
// 탭 9개 — 사이드바 「표준 대비 재공 현황」 링크는 10번째 탭을 여는 누름이라 지나 보내고 적는다.
out.first = verdict(nine, 'wip_status', null, 5, 0)
const flight = { href: 'wip_status', at: 0, epoch: 5 }
// 0.05초 뒤 — 그 탭이 아직 data 에 오지 않았다(같은 epoch). 둘째 화면 링크는 상한이다.
out.second = verdict(nine, 'dynamic_capa', flight, 5, 50)
// 같은 링크를 다시 누름·열린 탭·모르는 주소는 그대로 지나간다.
out.sameLink = verdict(nine, 'wip_status', flight, 5, 60)
out.openTab = verdict(nine, 'plan', flight, 5, 60)
out.unknown = verdict(nine, 'https://example.invalid/', flight, 5, 60)
// 그 탭이 온 data(epoch 가 올랐다) — 이제 열린 탭 10개로 센다.
const ten = [...nine, 'wip_status']
out.arrived = [linkOpening(flight, 6, 300, MS), verdict(ten, 'dynamic_capa', flight, 6, 300)]
// 그 탭이 끝내 오지 않으면(서버가 열지 않았다) 기다림이 다 된 뒤에는 세지 않는다.
out.expired = [linkOpening(flight, 5, 1000, MS), verdict(nine, 'dynamic_capa', flight, 5, 1000)]
// 탭 8개면 앞 누름이 여는 탭을 세어도 9개라 둘째 링크도 연다.
out.room = verdict(nine.slice(1), 'dynamic_capa', flight, 5, 50)
// 앞 누름의 화면이 이미 열린 탭이면 두 번 세지 않는다(8 + 그 탭 = 9개).
out.counted = verdict([...nine.slice(1), 'wip_status'], 'dynamic_capa', flight, 5, 50)
process.stdout.write(JSON.stringify(out))
"""


def test_a_second_page_link_before_the_first_link_tab_arrives_counts_that_tab() -> None:
    """상한 거름은 앞 회차 data 의 탭 목록으로 센다. 탭 9개에서 사이드바 링크 둘을 0.05~0.1초
    간격으로 누르면 첫 링크가 연 10번째 탭이 data 에 오기 전에 둘째 누름이 탭 9개로 세어 거름을
    지났다 — 서버 되돌림(`switch_to_queued_tab`)이 두 화면을 기록에 쌓아 뒤로가기 두 번이 모두 그
    화면·상한 알림에 갇혔다(2026-10-27 E2E). 지나 보낸 링크가 여는 탭은 그 탭이 data 에 올
    때까지(같은 epoch) 열린 탭으로 센다."""
    out = _node(_LINKS_RUNNER)

    assert out["first"] == "open"
    assert out["second"] == "refuse"
    assert (out["sameLink"], out["openTab"], out["unknown"]) == ("pass", "pass", "pass")
    assert out["arrived"] == [None, "refuse"]
    assert out["expired"] == [None, "open"]
    assert out["room"] == "open"
    assert out["counted"] == "open"


def test_the_link_guard_counts_and_records_the_link_it_lets_through() -> None:
    """화면 링크 거름은 `<tabs-links>` 로 정하고, 새 탭을 여는 누름이면 지나 보내며 적는다(다음
    누름이 함께 센다). 적은 누름은 그 탭이 data 에 오면(epoch) 세지 않는다."""
    refusal = JS[JS.index("const refusal = (href) => {") :]
    refusal = refusal[: refusal.index("\n  }\n")]
    counted = "linkOpening(S.linkFlight, D.epoch, now, BUSY_MS)"
    assert f"linkVerdict(pages, open, D.max, href, {counted})" in refusal
    assert "if (verdict === 'open') S.linkFlight = { href, at: now, epoch: D.epoch }" in refusal
    assert "linkFlight: null" in JS


_INSTALL_PRELUDE = """
const calls = []
globalThis.window = {
  location: { href: 'http://app.test/constraint_simulation?process=A&theme=light' },
  history: {
    state: {},
    pushState(state, title, url) { calls.push(['push', String(url)]) },
    replaceState(state, title, url) { calls.push(['replace', String(url)]) },
  },
}
"""

_INSTALL_RUNNER = """
const first = window.__capaHistoryGuard
installHistoryGuard()
// 첫 회차가 링크 인자를 지운다 — Streamlit 프런트가 지금 경로로 쌓는다.
window.history.pushState({}, '', '/constraint_simulation?theme=light')
process.stdout.write(JSON.stringify({
  installed: first === window.history,
  once: window.__capaHistoryGuard === first,
  calls,
}))
"""


def test_the_intro_overlay_installs_the_history_guard_before_the_first_run_drops_link_args() -> (
    None
):
    """새 브라우저 탭으로 링크 인자 화면(제약 시뮬레이션·공정 Capa 상세 `?process=`)에 들어오면 그
    화면이 첫 회차에 인자를 지우는 주소 메시지가 탭 줄 JS 가 마운트되기 전에 닿아(탭 줄은 페이지
    바로 앞이다) 기록이 한 칸 더 쌓였다 — 뒤로가기 첫 번이 화면은 그대로 둔 채 주소의 인자만
    되살렸다(2026-10-26 E2E). 회차 맨 앞(부트스트랩 전)의 입장 화면 JS 가 모듈을 읽는 순간
    지킴이를 건다. 글은 탭 줄 자산의 구획 그대로이고 탭 줄도 같은 함수를 안전망으로 부른다."""
    from capa_simulation.components import intro_overlay
    from capa_simulation.components.history_guard import history_guard_script

    guard = history_guard_script()
    registered = intro_overlay._registered_js()
    assert registered.startswith(guard)
    assert guard.rstrip().endswith("installHistoryGuard()")
    assert registered.index("installHistoryGuard()") < registered.index("export default")
    for name in ("tabs-history", "tabs-history-install"):
        body = re.search(rf"// <{name}>\n(?P<body>.*?)\n// </{name}>", JS, re.S)
        assert body is not None and body.group("body") in guard
    strip = JS[JS.index("export default function") :]
    assert "installHistoryGuard()" in strip
    assert "guardHistory(" not in strip

    out = _node(_INSTALL_RUNNER, prelude=_INSTALL_PRELUDE + guard)

    assert out == {
        "installed": True,
        "once": True,
        "calls": [["replace", "/constraint_simulation?theme=light"]],
    }


_EDGES_RUNNER = """
const out = {
  fits: overflowEdges(0, 355, 355),
  start: overflowEdges(0, 649, 355),
  middle: overflowEdges(140.5, 649, 355),
  end: overflowEdges(294, 649, 355),
  nearEnd: overflowEdges(293.4, 649, 355),
  subpixel: overflowEdges(0, 355.6, 355),
}
process.stdout.write(JSON.stringify(out))
"""


def test_an_overflowing_strip_marks_the_side_that_has_more_tabs() -> None:
    """390px 에서 탭이 여럿이면 목록이 지금 탭 쪽으로 굴러 HOME 등 왼쪽 탭이 화면 밖에 있는데,
    넘친다는 표지가 없어 더 있는 줄 몰랐다(E2E — 목록 scrollWidth 649 / clientWidth 355). 넘치면
    탭이 더 있는 쪽에만 가장자리 흐림과 화살표를 단다 — 굴릴 때·목록 폭이 바뀔 때·data 가 바뀔 때
    다시 본다."""
    out = _node(_EDGES_RUNNER)

    assert out["fits"] == {"start": False, "end": False}
    assert out["start"] == {"start": False, "end": True}
    assert out["middle"] == {"start": True, "end": True}
    assert out["end"] == {"start": True, "end": False}
    assert out["nearEnd"] == {"start": True, "end": False}
    assert out["subpixel"] == {"start": False, "end": False}
    assert "list.addEventListener('scroll', S.onScroll, { passive: true })" in JS
    assert "list.removeEventListener('scroll', S.onScroll)" in JS
    assert "S.resizer.observe(list)" in JS and "S.resizer.disconnect()" in JS
    for side, edge in (("start", "before"), ("end", "after")):
        assert f"nav.classList.toggle('has-more-{side}', more.{side})" in JS
        mask = _rule(f".capa-tabs.has-more-{side} .capa-tabs-list")
        # 접두 없는 `mask-image` 는 Chrome 120 부터라 접두 꼴도 둔다(입장 화면 `.stage.masked`
        # 와 같다).
        assert "\n  mask-image:" in mask and "-webkit-mask-image:" in mask
        assert f".capa-tabs.has-more-{side}::{edge}" in CSS
    marks = _rule(".capa-tabs::before,\n.capa-tabs::after")
    assert "pointer-events: none" in marks and "opacity: 0" in marks
    # 지금 탭을 보이게 굴릴 때도 흐림 폭만큼 띄운다 — 가장자리 탭이 흐림 밑에 깔리지 않게.
    assert "const EDGE_PX = 32" in JS and "black 2rem" in CSS
    assert "list.scrollLeft, list.clientWidth, EDGE_PX)" in JS


_REVEAL_RUNNER = """
const out = {
  // 1024px · 탭 10개 — 목록 689px(내용 988px)가 끝(299)까지 굴러 있고 지금 탭(가용설비
  // 현황)은 맨 끝 838~988 이다. 사이드바를 접었다 펴니 굴린 위치가 0 으로 돌아갔다 — 지금
  // 탭이 오른쪽 밖이다. 끝 너머 값은 브라우저가 끝으로 줄인다.
  expanded: revealScroll(838, 988, 0, 689, 32),
  // 1024 → 390 으로 좁히니 위치 299 그대로 목록이 355px 로 줄었다 — 지금 탭이 오른쪽 밖이다.
  narrowed: revealScroll(838, 988, 299, 355, 32),
  // 이미 흐림 밖에 온전히 보이면 그대로다.
  shown: revealScroll(500, 650, 299, 689, 32),
  // 왼쪽 밖(HOME)은 흐림 폭만큼 띄워 왼쪽 끝으로, 0 아래로는 가지 않는다.
  left: revealScroll(0, 120, 299, 689, 32),
  partly: revealScroll(300, 420, 299, 689, 32),
}
process.stdout.write(JSON.stringify(out))
"""


def test_the_current_tab_is_brought_back_into_view_when_the_strip_width_changes() -> None:
    """탭을 옮길 때만 지금 탭까지 굴려 사이드바를 접었다 펴거나(굴린 위치가 0 으로 돌아간다) 창을
    좁히면(위치 그대로 목록만 준다) 지금 탭이 목록 밖에 남았다(2026-10-30 E2E — 1024px 탭 10개,
    가용설비 현황이 지금 탭). 목록 폭이 바뀔 때도 같은 계산(`revealScroll`)으로 맞춘다. 이미 보이면
    그대로라 data 만 다시 올 때는 사람이 굴려 둔 위치를 두는 것과 같다."""
    out = _node(_REVEAL_RUNNER)

    assert out["expanded"] == 988 - 689 + 32
    assert out["narrowed"] == 988 - 355 + 32
    assert out["shown"] == 299
    assert out["left"] == 0
    assert out["partly"] == 300 - 32
    observer = re.search(r"new ResizeObserver\(\(\) => \{(.*?)\}\)", JS, re.S)
    assert observer is not None
    assert "S.reveal()" in observer.group(1)
    assert observer.group(1).index("S.reveal()") < observer.group(1).index("S.onScroll()")


_FOCUS_RUNNER = """
const ids = ['home', 'plan', 'ref', 'calc']
const MS = 10000
const out = {
  middle: focusAfterClose(ids, 'plan'),
  last: focusAfterClose(ids, 'calc'),
  first: focusAfterClose(ids, 'home'),
  alone: focusAfterClose(['home'], 'home'),
  missing: focusAfterClose(ids, 'gone'),
  // 키보드 누름 뒤 옮긴 화면이 다 섰고 초점이 body 로 빠졌고 다른 입력이 없다 — 돌려준다.
  lost: refocusAfterMove(1000, 990, true, false, 2000, MS),
  sameMs: refocusAfterMove(1000, 1000, true, false, 2000, MS),
  // 옮긴 화면 회차가 아직 돈다 — 기다리던 누름은 잠깐 뒤 보내도 초점은 화면이 다 서야 본다.
  running: refocusAfterMove(1000, 990, false, true, 2500, MS),
  // 회차가 끝내 끝나지 않아도 키보드 누름에서 `ms` 가 지나면 그때 본다.
  overdue: refocusAfterMove(1000, 990, true, true, 11000, MS),
  // 초점이 탭 줄·본문 어딘가에 남았다 — 두기.
  kept: refocusAfterMove(1000, 990, false, false, 2000, MS),
  // 그 뒤 사용자가 키·포인터로 움직였다 — 기다리는 중이어도 그만둔다.
  moved: refocusAfterMove(1000, 1500, true, false, 2000, MS),
  movedWhileRunning: refocusAfterMove(1000, 1500, true, true, 2000, MS),
  // 마우스로 누른 이동이다 — 두기.
  mouse: refocusAfterMove(null, -Infinity, true, false, 2000, MS),
}
process.stdout.write(JSON.stringify(out))
"""


def test_keyboard_focus_stays_on_the_strip_when_a_tab_closes_or_the_screen_moves() -> None:
    """키보드로 탭 × 에서 Enter·Space 를 누르면 숨긴 단추의 초점이 body 로 빠졌다(E2E d16).
    키보드 초점이 있던 탭을 닫으면 숨기기 **전에** 이웃 탭으로 옮긴다 — 서버가 지금 탭을 닫고 옮겨
    가는 이웃과 같은 규칙(오른쪽, 없으면 왼쪽)이다. 키보드로 옮긴 화면이 다 선 뒤 초점이 body 로
    빠졌으면(그 사이 다른 입력이 없을 때만) 지금 탭으로 돌려준다. 기다리던 누름은 옮긴 화면 회차가
    끝나기 전에도 보내므로(`MOVED_GRACE_MS`) 초점은 그 회차가 다 설 때까지 따로 기다린다."""
    out = _node(_FOCUS_RUNNER)

    assert (out["middle"], out["last"], out["first"]) == ("ref", "ref", "plan")
    assert out["alone"] is None and out["missing"] is None
    assert (out["lost"], out["sameMs"], out["overdue"]) == ("focus", "focus", "focus")
    assert out["running"] == "wait"
    assert (out["kept"], out["moved"], out["movedWhileRunning"], out["mouse"]) == (
        "drop",
        "drop",
        "drop",
        "drop",
    )
    close_now = JS[JS.index("const closeNow = (item) => {") :]
    close_now = close_now[: close_now.index("\n  }\n")]
    # 키보드 초점(`:focus-visible`)일 때만 옮긴다 — 마우스로 누른 × 도 초점을 받는데, 그때
    # 옮기면 이웃 탭의 숨은 핀이 `:focus-within` 으로 드러나 남았다(헤드리스 Chrome — 마우스 뒤
    # 이웃 핀 opacity 1).
    assert "item.contains(focused) && focused.matches(':focus-visible')" in close_now
    # 이웃은 보이는 차례(목록 DOM)로 고른다 — 만든 차례(`S.items`)는 고정한 탭이 왼쪽으로 옮긴
    # 차례와 어긋난다.
    assert "[...list.children].filter((other) => !other.hidden)" in close_now
    assert close_now.index("next.__parts.tab.focus(") < close_now.index("item.hidden = true")
    # 키보드 누름(`detail` 0)만 적고, 옮긴 화면이 다 서면(`settle` 이 더 보낼 누름이 없을 때)
    # 돌려줄지 본다.
    assert "if (event.detail === 0) S.keyPressAt = Date.now()" in JS
    settle = JS[JS.index("function settle() {") : JS.index("const appRunning = () => {")]
    assert "if (!item) {\n      restoreFocus()\n      return\n    }" in settle
    # 회차가 아직 돌면(`MOVED_GRACE_MS` 로 기다리던 누름을 먼저 보냈을 수 있다) 다 설 때까지
    # 다시 본다.
    restore = JS[JS.index("function restoreFocus() {") :]
    restore = restore[: restore.index("\n  }\n")]
    verdict = "refocusAfterMove(S.keyPressAt, S.inputAt, lost, appRunning(), Date.now(), BUSY_MS)"
    assert verdict in restore
    assert "S.focusTimer = setTimeout(() => restoreFocus(), SETTLE_POLL_MS)" in restore
    assert "clearTimeout(S.focusTimer)" in JS[JS.index("  return () => {") :]
    assert "document.addEventListener(type, S.onInput, true)" in JS
    assert "document.removeEventListener(type, S.onInput, true)" in JS


# ---------------------------------------- 새로 읽은 문서의 공식 복귀 알림(개선 거리 I1)

_RETURN_RUNNER = """
const text = %s
const out = {}
// 띠 CSS 변수 — 따옴표 친 퍼센트 인코딩 글이면 이름, `none`·빈 값·깨진 글이면 빈 글.
out.marks = [
  returnMark(' "%%E3%%80%%8C%%EC%%85%%8B%%EC%%97%%85%%20B%%E3%%80%%8D%%20r8"'),
  returnMark("'%%EA%%B0%%80'"),
  returnMark('none'),
  returnMark(''),
  returnMark('"%%E3%%80"'),
]
// 떠날 때 적을 값 — 떠나는 까닭에 맞는 변수(테마 단추 몫, 새로고침 몫)를 읽고, 이름이 없으면 적지
// 않는다(앞 문서 몫을 지우지 않는다).
const named = '"%%E3%%80%%8C%%EC%%85%%8B%%EC%%97%%85%%20B%%E3%%80%%8D%%20r8"'
out.records = [
  returnRecord(named, named, true),
  returnRecord(named, named, false),
  returnRecord('none', 'none', true),
  // 공식 시나리오의 옛 리비전 — 테마 단추 몫에만 이름이 있다(새로고침은 가정일 때만).
  returnRecord(named, 'none', false),
  returnRecord(named, 'none', true),
]
// 새로 읽은 문서의 알림 — 테마 단추와 새로고침이 다른 글이다. 적어 둔 값이 없거나 꼴이
// 어긋나면 알리지 않는다.
out.notices = [
  returnNotice(out.records[0], text),
  returnNotice(out.records[1], text),
  returnNotice(null, text),
  returnNotice('{', text),
  returnNotice('{"label": ""}', text),
]
process.stdout.write(JSON.stringify(out))
"""


def test_a_reloaded_document_tells_once_that_the_equipment_scenario_went_back_to_official() -> None:
    """테마 단추·새로고침은 새 세션이라 가정 설비 시나리오가 아무 확인 없이 공식으로 돌아갔다(E2E
    1~3회차 — 「셋업 실무 r8 → 운영 일정 r6 공식 v3」, 개선 거리 I1). 띠 CSS 변수에 그 이름이
    실리고(테마 단추 몫은 공식 발행 쌍이 아니면 모두, 새로고침 몫은 가정일 때만), 문서를 떠날 때
    까닭에 맞는 몫을 적어 새로 읽은 문서가 한 번 알린다 — 새 세션마다 알리지 않는다. 공식
    시나리오 옛 리비전을 보던 F5 는 적지 않는다(E2E 10-31)."""
    out = _node(_RETURN_RUNNER % json.dumps(page_tabs.TEXT, ensure_ascii=False))

    assert out["marks"] == ["「셋업 B」 r8", "가", "", "", ""]
    assert [json.loads(record) if record else None for record in out["records"]] == [
        {"label": "「셋업 B」 r8", "cause": "theme"},
        {"label": "「셋업 B」 r8", "cause": "reload"},
        None,
        None,
        {"label": "「셋업 B」 r8", "cause": "theme"},
    ]
    themed, reloaded, *rest = out["notices"]
    assert themed == page_tabs.THEME_RETURN_NOTICE.format(label="「셋업 B」 r8")
    assert reloaded == page_tabs.RETURN_NOTICE.format(label="「셋업 B」 r8")
    assert themed.startswith("테마를 바꾸며") and reloaded.startswith("새로고침해")
    assert rest == ["", "", ""]


def test_the_return_notice_reads_the_header_variable_and_the_theme_switch_mark() -> None:
    """변수 이름은 띠(`app_header`)와, 테마 표지는 테마 단추(`theme_toggle`)와 같은 글이다. 떠날 때
    적는 처리기와 알리기는 문서에 하나다(탭 줄이 다시 마운트돼도 두 번 알리지 않는다)."""
    from capa_simulation.components.app_header import (
        EQUIPMENT_RELOAD_RETURN_VARIABLE,
        EQUIPMENT_RETURN_VARIABLE,
    )
    from capa_simulation.components.theme_toggle import THEME_SWITCH_STORAGE_KEY

    assert f"const RETURN_VARIABLE = '{EQUIPMENT_RETURN_VARIABLE}'" in JS
    assert f"const RELOAD_RETURN_VARIABLE = '{EQUIPMENT_RELOAD_RETURN_VARIABLE}'" in JS
    # 떠날 때 두 몫을 다 읽어 까닭(테마 표지)으로 고른다.
    leave = JS[JS.index("window.addEventListener('pagehide',") :]
    leave = leave[: leave.index("})")]
    assert "style.getPropertyValue(RETURN_VARIABLE)" in leave
    assert "style.getPropertyValue(RELOAD_RETURN_VARIABLE)" in leave
    assert f"const THEME_SWITCH_KEY = '{THEME_SWITCH_STORAGE_KEY}'" in JS
    assert "if (!window.__capaReturnWatch) {" in JS
    assert "window.addEventListener('pagehide'," in JS
    assert "if (!window.__capaReturnChecked) {" in JS
    assert "flash(theme ? 'themed' : 'returned', message," in JS
    # 알리기 전에 떠난 문서의 몫은 지우지 않는다 — 떠날 때 이름이 없으면 적지 않는다.
    assert "if (record !== null) storage.setItem(RETURN_KEY, record)" in JS
    # 탭 줄이 없던 문서(부트스트랩 오류)에서 누른 테마 단추의 표지는 떠날 때 읽히지 않고 남는다 —
    # 새 문서가 처음 볼 때 지우지 않으면 그 문서의 다음 새로고침을 테마 전환 글로 알린다.
    first = JS.index("if (!window.__capaReturnChecked) {")
    checked = JS[first : JS.index("if (!window.__capaReturnWatch) {")]
    assert "window.sessionStorage.removeItem(THEME_SWITCH_KEY)" in checked


def test_the_theme_button_leave_goes_through_the_same_edit_hold() -> None:
    """탭 줄 밖의 떠나기(테마 단추)도 편집표에서 막 손을 뗀 누름이면 그 편집 회차가 돌아올 때까지
    붙든다(개선 거리 I4). 탭 줄이 그릴 때마다 붙들기 처리를 문서에 걸고 내려갈 때 걷는다 — 누를 때
    편집표 포커스를 적고(`press`), 막 손을 뗀 누름이 아니면 곧바로, 아니면 탭 누름과 같은 붙듦
    (`S.hold` — `release` 가 `holdVerdict` 로 놓는다)에 싣는다."""
    gate = JS[JS.index("const gate = {") : JS.index("window.__capaLeaveGate = gate")]
    assert "press: () => { S.pressFromGrid = S.gridFocused }" in gate
    assert gate.index("const pending = leaving()") < gate.index("if (fresh() && !pending)")
    assert gate.index("if (fresh() && !pending)") < gate.index("S.hold = { id: null")
    assert "release()" in gate
    assert "if (window.__capaLeaveGate === gate) delete window.__capaLeaveGate" in JS
    # 붙든 테마 누름은 탭이 아니다 — 놓을 때 탭 표지를 건드리지 않고 부른 쪽을 잇는다.
    release = JS[JS.index("function release() {") :]
    release = release[: release.index("\n  }\n")]
    assert "const held = S.items.get(hold.id)" in release and "hold.go()" in release


_UNLOAD_RUNNER = """
// 창 · 문서 대역 — 걸린 `beforeunload` 처리기를 모으고, 떠날 때 CSS 변수 값을 돌려준다.
const fakeWindow = (value, extra) => {
  const win = {
    handlers: [],
    addEventListener(type, fn) { this.handlers.push([type, fn]) },
    getComputedStyle(element) {
      if (value === null) throw new Error('detached')
      return { getPropertyValue: (name) => (name === UNSAVED_VARIABLE ? value : '') }
    },
  }
  return Object.assign(win, extra || {})
}
const leave = (win) => {
  const event = {
    prevented: false,
    returnValue: undefined,
    preventDefault() { this.prevented = true },
  }
  for (const [type, fn] of win.handlers) if (type === 'beforeunload') fn(event)
  return [event.prevented, event.returnValue === undefined ? null : event.returnValue]
}
const doc = { documentElement: {} }
const out = {}
const cases = {
  clean: [''],
  none: ['0'],
  dirty: ['1'],
  spaced: [' 1 '],
  themeAsked: ['1', { [RELOAD_ASKED]: true }],
  themeSync: ['1', { __capaThemeReloading: true }],
  detached: [null],
}
for (const [name, [value, extra]] of Object.entries(cases)) {
  const win = fakeWindow(value, extra)
  installUnloadGuard(win, doc)
  out[name] = leave(win)
}
// 처리기는 문서에 하나다 — 탭 줄이 다시 마운트돼 두 번 불러도 하나만 건다.
const twice = fakeWindow('1')
installUnloadGuard(twice, doc)
installUnloadGuard(twice, doc)
out.handlers = twice.handlers.map(([type]) => type)
// 표지는 떠나는 순간 읽는다 — 건 뒤에 편집이 생기거나 사라져도 그때의 값으로 묻는다.
let live = ''
const late = fakeWindow('')
late.getComputedStyle = () => ({ getPropertyValue: () => live })
installUnloadGuard(late, doc)
live = '1'
out.lateDirty = leave(late)
live = ''
out.lateClean = leave(late)
process.stdout.write(JSON.stringify(out))
"""


def _unload_block() -> str:
    match = re.search(r"// <tabs-unload>\n(?P<body>.*?)\n// </tabs-unload>", JS, re.S)
    assert match, "page_tabs.js 에 // <tabs-unload> 구획이 없습니다"
    return match.group("body")


def test_a_reload_or_tab_close_asks_only_while_there_are_unsaved_edits() -> None:
    """새로고침·브라우저 탭 닫기는 새 세션이라 저장 전 설비 편집·적용 전 편집이 말없이 사라졌다
    (E2E #101·#119 — 테마 단추는 묻는데 새로고침은 묻지 않았다, 개선 거리 I3). 탭 줄 JS 가 문서에
    `beforeunload` 처리기를 하나 걸고, 떠나는 순간 저장 안 함 표지(테마 단추와 같은 CSS 변수)가
    '1' 일 때만 브라우저 확인 창을 띄운다. 편집이 없으면 묻지 않는다. 테마 단추가 이미 물은 새로
    읽기와 열릴 때의 테마 키 맞추기 새로고침도 묻지 않는다. 표지를 못 읽으면 묻지 않는다."""
    out = _node(_UNLOAD_RUNNER, prelude=_unload_block())

    assert out["clean"] == [False, None]
    assert out["none"] == [False, None]
    assert out["dirty"] == [True, ""]
    assert out["spaced"] == [True, ""]
    assert out["themeAsked"] == [False, None]
    assert out["themeSync"] == [False, None]
    assert out["detached"] == [False, None]
    assert out["handlers"] == ["beforeunload"]
    assert out["lateDirty"] == [True, ""]
    assert out["lateClean"] == [False, None]


def test_the_unload_guard_reads_the_theme_button_marker_and_is_installed_by_the_strip() -> None:
    """확인 창의 표지는 테마 단추가 읽는 CSS 변수(`unsaved_edits_marker` — 탭 점과 한 벌의 판정)와
    같은 이름이고, 테마 단추가 새로 읽기 직전에 다는 창 표지도 같은 이름이다 — 둘이 어긋나면 테마
    단추가 물은 뒤 브라우저가 한 번 더 묻거나, 편집이 있는데 묻지 않는다. 탭 줄이 그릴 때 문서에
    건다(처리기는 문서에 하나 — `installUnloadGuard` 가 거른다)."""
    from capa_simulation.components.theme_toggle import (
        RELOAD_ASKED_FLAG,
        UNSAVED_EDITS_CSS_VARIABLE,
    )

    block = _unload_block()
    assert f"const UNSAVED_VARIABLE = '{UNSAVED_EDITS_CSS_VARIABLE}'" in block
    assert f"const RELOAD_ASKED = '{RELOAD_ASKED_FLAG}'" in block
    assert "win.addEventListener('beforeunload'," in block
    body = JS[JS.index("export default function (component) {") :]
    assert body.count("installUnloadGuard(window, document)") == 1
    # 처리기는 컴포넌트가 내려가도 걷지 않는다(떠날 때의 표지를 그때 읽는다).
    cleanup = body[body.rindex("  return () => {") :]
    assert "beforeunload" not in cleanup


_NAV_VERDICT_RUNNER = """
const out = {}
const base = {
  type: 'traverse', cancelable: true, sameDocument: true,
  from: 'http://app.test/b', to: 'http://app.test/', key: 'k1', delta: -1,
}
const g = createNavGuard()
out.push = navVerdict(g, { ...base, type: 'push' }, 0, 1000)
out.replace = navVerdict(g, { ...base, type: 'replace' }, 0, 1000)
out.reload = navVerdict(g, { ...base, type: 'reload' }, 0, 1000)
out.uncancelable = navVerdict(g, { ...base, cancelable: false }, 0, 1000)
out.crossDocument = navVerdict(g, { ...base, sameDocument: false }, 0, 1000)
const site = 'http://app.test'
const at = (from, to) => navVerdict(g, { ...base, from: site + from, to: site + to }, 0, 1000)
out.hashOnly = at('/b#x', '/b#y')
out.hashBack = at('/b#x', '/b')
out.hashOtherSearch = at('/b?p=1', '/b#y')
out.otherSearch = at('/b?process=x', '/b')
out.sameUrl = at('/b', '/b')
out.badUrl = navHashOnly('not a url', '#x')
out.traverse = navVerdict(g, base, 0, 1000)

const h = createNavGuard()
out.idle = [navHeld(h, base, 0, false, navToken(h)), h.held]
const t1 = navToken(h)
out.hold = [navHeld(h, base, 10, true, t1), h.held]
// 붙든 동안 또 온 뒤로도 붙들기에 다시 묻고, 목적지는 마지막 것 하나다.
out.whileHeld = navVerdict(h, { ...base, key: 'k0' }, 20, 1000)
const t2 = navToken(h)
out.retarget = [
  navHeld(h, { ...base, key: 'k0', delta: -2 }, 20, true, t2),
  h.held.key, h.held.delta, h.held.token === t2,
]
out.staleRelease = [navRelease(h, t1), h.held !== null]
out.release = navRelease(h, t2)
out.releaseTwice = [navRelease(h, t2), h.held]
// 다시 붙들 때 붙들 것이 없으면 기다리던 다시 가기를 걷는다.
const t3 = navToken(h)
navHeld(h, base, 30, true, t3)
out.idleAgain = [navHeld(h, base, 40, false, navToken(h)), h.held, navRelease(h, t3)]

// 다시 쏜 이동의 표지 — 목적지가 맞으면 걷고 지나 보낸다. 같은 칸으로 가는 다음 뒤로는 다시 묻는다.
navMark(h, 'k0', 100)
out.replay = [navVerdict(h, { ...base, key: 'k0' }, 150, 1000), h.replay]
out.nextBack = navVerdict(h, { ...base, key: 'k0' }, 160, 1000)
const mark = navMark(h, 'k0', 200)
out.otherKey = [navVerdict(h, { ...base, key: 'k9' }, 210, 1000), h.replay !== null]
// 걷기는 그 다시 가기의 표지일 때만 — 같은 key 의 다른 몫(앞 다시 가기)은 지금 표지를 걷지 않는다.
navUnmark(h, { key: 'k0', at: 100 })
out.unmarkOther = h.replay !== null
navUnmark(h, mark)
out.unmark = h.replay
navMark(h, 'k0', 300)
out.expired = [navVerdict(h, { ...base, key: 'k0' }, 1300, 1000), h.replay]
navMark(h, 'k0', 400)
const ourPush = { ...base, type: 'push', key: 'k0' }
out.pushKeepsMark = [navVerdict(h, ourPush, 410, 1000), h.replay !== null]
const ourUncancelable = { ...base, key: 'k0', cancelable: false }
out.uncancelableOurs = [navVerdict(h, ourUncancelable, 420, 1000), h.replay]
navMark(h, 'k0', 500)
const ourHash = { ...base, key: 'k0', from: 'http://app.test/#a', to: 'http://app.test/#b' }
out.hashOurs = [navVerdict(h, ourHash, 510, 1000), h.replay]
navMark(h, '', 600)
out.emptyKey = navVerdict(h, { ...base, key: '' }, 610, 1000)
// 막을 수 없는 이동이 지나가면 기다리던 다시 가기를 걷는다.
const t4 = navToken(h)
navHeld(h, base, 700, true, t4)
out.uncancelableClears = [
  navVerdict(h, { ...base, cancelable: false }, 710, 1000), h.held, navRelease(h, t4),
]

const event = {
  navigationType: 'traverse', cancelable: true,
  destination: { url: 'http://app.test/', key: 'k1', index: 2, sameDocument: true },
}
out.facts = navFacts(event, { index: 3 }, 'http://app.test/b')
const ahead = { ...event, destination: { ...event.destination, index: 4 } }
out.forward = navFacts(ahead, { index: 3 }, 'x').delta
out.bare = navFacts({ navigationType: 'push', destination: { url: 'http://app.test/c' } }, null, '')
out.empty = navFacts({}, undefined, undefined)
process.stdout.write(JSON.stringify(out))
"""


def test_the_back_guard_verdict_holds_only_same_document_cancelable_traverses() -> None:
    """브라우저 뒤로 · 앞으로 판정(`<tabs-nav>`). Streamlit 1.63 은 `popstate` 를 받자마자 앱 칸
    값만 실은 이동 요청을 보내 popstate 로는 막지 못한다 — 그보다 먼저 오는 Navigation API
    `navigate` 의 같은 문서 `traverse` 만 손댄다. traverse 가 아님 · 막을 수 없음 · 다른 문서 ·
    같은 화면의 해시만 다름은 지나 보내고(조회 인자가 다르면 Streamlit 이 화면을 다시 돌려 붙든다),
    우리가 다시 쏜
    이동(표지 + 목적지 key)은 표지를 걷고 지나 보낸다. 표지는 목적지가 맞는 사건이면 어느 갈래든,
    상한이 지나도 걷힌다 — 같은 칸으로 가는 다음 뒤로를 놓치지 않는다. 붙들 것이 없으면 지나
    보내고(지연 0), 붙든 동안 또 온 뒤로는 다시 묻고 마지막 목적지 하나만 남긴다 — 낡은 붙들기가
    놓여도 아무것도 하지 않는다. 막을 수 없는 이동이 지나가면 기다리던 다시 가기를 걷는다."""
    out = _node(_NAV_VERDICT_RUNNER)

    passes = ("push", "replace", "reload", "uncancelable", "crossDocument", "hashOnly", "hashBack")
    for name in passes:
        assert out[name] == "pass", name
    for name in ("hashOtherSearch", "otherSearch", "sameUrl", "traverse"):
        assert out[name] == "try", name
    assert out["badUrl"] is False
    assert out["idle"] == ["pass", None]
    assert out["hold"] == ["hold", {"key": "k1", "delta": -1, "at": 10, "token": 2}]
    assert out["whileHeld"] == "try"
    assert out["retarget"] == ["retarget", "k0", -2, True]
    assert out["staleRelease"] == [None, True]
    assert out["release"] == {"key": "k0", "delta": -2, "at": 20, "token": 3}
    assert out["releaseTwice"] == [None, None]
    assert out["idleAgain"] == ["pass", None, None]
    assert out["replay"] == ["replay-pass", None]
    assert out["nextBack"] == "try"
    assert out["otherKey"] == ["try", True]
    assert out["unmarkOther"] is True
    assert out["unmark"] is None
    assert out["expired"] == ["try", None]
    assert out["pushKeepsMark"] == ["pass", True]
    assert out["uncancelableOurs"] == ["pass", None]
    assert out["hashOurs"] == ["pass", None]
    assert out["emptyKey"] == "try"
    assert out["uncancelableClears"] == ["pass", None, None]
    assert out["facts"] == {
        "type": "traverse",
        "cancelable": True,
        "sameDocument": True,
        "from": "http://app.test/b",
        "to": "http://app.test/",
        "key": "k1",
        "delta": -1,
    }
    assert out["forward"] == 1
    assert out["bare"] == {
        "type": "push",
        "cancelable": False,
        "sameDocument": False,
        "from": "",
        "to": "http://app.test/c",
        "key": "",
        "delta": 0,
    }
    assert out["empty"]["type"] == "" and out["empty"]["delta"] == 0


_NAV_INSTALL_RUNNER = """
;(async () => {
  let now = 1000
  Date.now = () => now
  const flush = async () => {
    for (let i = 0; i < 6; i += 1) await Promise.resolve()
  }
  const timers = []
  const runTimers = () => {
    for (const fn of timers.splice(0)) fn()
  }
  const log = []
  const handlers = []
  let mode = 'ok'
  const failure = (name) => {
    const error = new Error(name)
    error.name = name
    return error
  }
  const rejected = (name) => {
    const committed = Promise.reject(failure(name))
    const finished = Promise.reject(failure(name))
    return { committed, finished }
  }
  const navigation = {
    currentEntry: { index: 3 },
    addEventListener(type, fn) { handlers.push([type, fn]) },
    traverseTo(key) {
      log.push('traverseTo:' + key)
      if (mode === 'throw') throw failure('InvalidStateError')
      if (mode === 'reject') return rejected('InvalidStateError')
      if (mode === 'abort') return rejected('AbortError')
      if (mode === 'pending') {
        return { committed: new Promise(() => {}), finished: new Promise(() => {}) }
      }
      if (mode === 'committed') {
        return { committed: Promise.resolve(), finished: new Promise(() => {}) }
      }
      return { committed: Promise.resolve(), finished: Promise.resolve() }
    },
  }
  const editor = { blur() { log.push('blur') } }
  const host = { shadowRoot: { activeElement: editor } }
  const body = {}
  const document = { body, activeElement: body }
  // glide 칸 편집기(틀 `.gdg-clip-region` 안 입력)와 격자 — 바깥 누름을 받으면 glide 처럼
  // 격자로 초점을 돌린다.
  const canvas = { blur() { log.push('blur:canvas'); document.activeElement = body } }
  const glideInput = {
    closest(selector) { return selector === '.gdg-clip-region' ? {} : null },
    blur() { log.push('blur:input') },
  }
  body.dispatchEvent = (e) => {
    log.push(['press', e.kind, e.type, e.bubbles, e.composed].join(':'))
    if (document.activeElement === glideInput) document.activeElement = canvas
    return true
  }
  const gate = {
    answer: false, loss: false, okay: true, fns: [],
    hold(fn) { log.push('hold'); this.fns.push(fn); return this.answer },
    ask() { log.push('ask'); return this.okay },
    loses() { return this.loss },
    inGrid(node) { return node === host || node === glideInput || node === canvas },
    blurred(typed) { log.push('blurred:' + typed) },
  }
  const last = () => gate.fns[gate.fns.length - 1]
  const win = {
    navigation, document, location: { href: 'http://app.test/b' },
    history: { go(delta) { log.push('go:' + delta) } },
    setTimeout(fn) { timers.push(fn); return timers.length },
    __capaLeaveGate: gate,
  }
  const event = (destination = {}, over = {}) => {
    const e = {
      navigationType: 'traverse', cancelable: true, prevented: false,
      destination: {
        url: 'http://app.test/', key: 'k2', index: 2, sameDocument: true, ...destination,
      },
      ...over,
    }
    e.preventDefault = () => { e.prevented = true }
    return e
  }
  const fire = (e) => {
    for (const [type, fn] of handlers) if (type === 'navigate') fn(e)
    return e.prevented
  }
  const step = (fn) => {
    log.length = 0
    return fn()
  }
  const out = {}

  const bare = {}
  installNavGuard(bare)
  out.noApi = bare.__capaNavGuard === undefined
  installNavGuard(win)
  installNavGuard(win)
  out.listeners = handlers.map(([type]) => type)
  const guard = win.__capaNavGuard

  // 쉬는 편집기 — 붙들기가 기다릴 것이 없으면 막지 않는다(지연 0).
  out.idle = step(() => [fire(event()), log.slice(), guard.held])
  // traverse 가 아님 · 해시만 다름 · 다른 문서 · 목적지 없음은 붙들기에 묻지 않는다.
  out.passes = step(() => [
    fire(event({}, { navigationType: 'push' })),
    fire(event({ url: 'http://app.test/b#x' })),
    fire(event({ url: 'http://other.test/', sameDocument: false })),
    fire({
      navigationType: 'traverse', cancelable: true, prevented: false,
      preventDefault() { this.prevented = true },
    }),
    log.slice(),
  ])
  // 칸에 쓰는 중 — 깊은 활성 요소를 blur 한 뒤 붙들기에 묻고, 붙들었으면 막는다.
  document.activeElement = host
  gate.answer = true
  out.held = step(() => [fire(event()), log.slice(), guard.held.key, guard.held.delta])
  // 붙든 동안 또 뒤로 — 다시 묻고 목적지는 마지막 것, 낡은 붙들기가 놓여도 아무것도 하지 않는다.
  document.activeElement = body
  const older = () => event({ url: 'http://app.test/x', key: 'k1', index: 1 })
  out.again = step(() => [fire(older()), log.slice(), guard.held.key])
  out.stale = step(() => {
    gate.fns[gate.fns.length - 2]()
    return [log.slice(), guard.held !== null]
  })
  // 놓이면 탭 줄과 같은 확인을 지나 표지를 달고 같은 목적지로 다시 간다.
  out.replayed = step(() => {
    last()()
    return [log.slice(), guard.replay && guard.replay.key, guard.held]
  })
  // 다시 쏜 이동은 붙들기에 묻지 않고 지나 보내며 표지를 걷는다.
  out.replayPass = step(() => [fire(older()), log.slice(), guard.replay])
  await flush()
  // 같은 칸으로 가는 다음 뒤로는 다시 붙든다.
  out.nextBack = step(() => [fire(older()), log.slice()])
  // 확인을 취소하면 다시 가지 않는다 — 이미 막았으니 주소 · 본문 그대로다.
  gate.okay = false
  out.cancelled = step(() => {
    last()()
    return [log.slice(), guard.replay, guard.held]
  })
  gate.okay = true
  // 붙든 동안 막을 수 없는 이동이 지나가면 기다리던 다시 가기를 걷는다.
  fire(event())
  out.uncancelable = step(() => [fire(event({}, { cancelable: false })), log.slice(), guard.held])
  out.afterUncancelable = step(() => {
    last()()
    return log.slice()
  })
  // 기다릴 것은 없어도 떠나면 사라지는 편집이 있으면 막고 곧바로 놓아 묻는다.
  gate.answer = false
  gate.loss = true
  timers.length = 0
  out.loses = step(() => [fire(event()), log.slice(), timers.length])
  out.losesReleased = step(() => {
    runTimers()
    return [log.slice(), guard.replay && guard.replay.key]
  })
  out.losesReplay = step(() => [fire(event()), log.slice(), guard.replay])
  await flush()
  gate.loss = false
  gate.answer = true
  // 다시 가기가 거절되면 표지를 걷고 history.go 로 한 번 — 던져도 같다.
  mode = 'reject'
  fire(event())
  out.rejected = await (async () => {
    log.length = 0
    last()()
    await flush()
    return [log.slice(), guard.replay]
  })()
  mode = 'throw'
  fire(event())
  out.thrown = step(() => {
    last()()
    return [log.slice(), guard.replay]
  })
  // 칸 차이를 모르는 사건(목적지 칸 번호 없음 — delta 0)은 다시 가기가 거절되거나 던져도
  // history.go 를 부르지 않는다 — go(0) 은 새로고침이라 지키려던 편집과 그 접속의 편집이
  // 모두 사라진다.
  mode = 'reject'
  fire(event({ index: undefined }))
  out.rejectedNoDelta = await (async () => {
    log.length = 0
    last()()
    await flush()
    return [log.slice(), guard.replay]
  })()
  mode = 'throw'
  fire(event({ index: undefined }))
  out.thrownNoDelta = step(() => {
    last()()
    return [log.slice(), guard.replay]
  })
  // 다른 이동이 끊은 다시 가기는 그 이동에 맡긴다.
  mode = 'abort'
  fire(event())
  out.aborted = await (async () => {
    log.length = 0
    last()()
    await flush()
    return [log.slice(), guard.replay]
  })()
  // 다시 간 이동의 committed 만 이루어져도(그 사건 · 상한 타이머 없이) 표지를 걷는다.
  mode = 'committed'
  fire(event())
  timers.length = 0
  last()()
  const committedMark = guard.replay && guard.replay.key
  await flush()
  out.committedOnly = [committedMark, guard.replay, timers.length]
  // 약속이 끝나지 않아도 표지는 상한에 걷힌다.
  mode = 'pending'
  fire(event())
  timers.length = 0
  last()()
  out.pendingMark = [guard.replay && guard.replay.key, timers.length]
  // 다시 간 이동이 닿은 뒤 같은 칸으로 또 붙들어 다시 가도 앞 다시 가기의 상한 타이머는
  // 새 표지를 걷지 않는다.
  fire(event())
  fire(event())
  last()()
  timers.shift()()
  out.olderTimer = [guard.replay && guard.replay.key, timers.length]
  runTimers()
  out.pendingCleared = guard.replay
  mode = 'ok'
  // glide 칸 편집기에 쓰는 중 — blur 로는 확정하지 않으니 body 에 바깥 누름(문서 capture
  // 단계 pointerdown)을 보내 확정시키고, glide 가 돌린 격자 초점도 뺀 뒤 쓰는 중이었다고
  // 알리고 붙들기에 묻는다.
  win.PointerEvent = class {
    constructor(type, init) { Object.assign(this, init, { type, kind: 'pointer' }) }
  }
  win.Event = class {
    constructor(type, init) { Object.assign(this, init, { type, kind: 'event' }) }
  }
  document.activeElement = glideInput
  out.glide = step(() => [fire(event()), log.slice(), document.activeElement === body])
  fire(event({}, { cancelable: false }))
  // PointerEvent 가 없으면 Event 로 같은 사건을 보낸다.
  delete win.PointerEvent
  document.activeElement = glideInput
  out.glideEvent = step(() => [fire(event()), log.slice()])
  fire(event({}, { cancelable: false }))
  // 격자에만 초점(열린 칸 편집기 없음)이면 바깥 누름 없이 blur 만 — 쓰는 중이 아니다.
  document.activeElement = canvas
  out.gridOnly = step(() => [fire(event()), log.slice()])
  fire(event({}, { cancelable: false }))
  document.activeElement = body
  // 붙들기가 던지면 지나 보낸다.
  const hold = gate.hold
  gate.hold = () => { throw new Error('boom') }
  out.thrownHold = step(() => [fire(event()), guard.held])
  gate.hold = hold
  // 탭 줄이 내려가 붙들기가 없으면 지나 보낸다.
  delete win.__capaLeaveGate
  out.noGate = step(() => [fire(event()), log.slice(), guard.held])
  process.stdout.write(JSON.stringify(out))
})()
"""


def test_the_back_guard_holds_through_the_strip_gate_and_goes_again_to_the_last_target() -> None:
    """뒤로 · 앞으로 지킴이(`<tabs-nav-install>`)를 창 대역으로 돌린다. Navigation API 가 없으면
    걸지 않고, 문서에 한 번만 건다. 깊은 활성 요소가 편집표 안이면 blur 한 뒤(칸이 제 focusout
    길로 확정) 탭 줄 붙들기(`__capaLeaveGate.hold`)에 묻고 붙들었을 때만 막는다 — 쉬는 편집기는
    지연이 없다. 기다릴 것이 없어도 떠나면 사라지는 편집이 있으면 막고 곧바로 놓아 묻는다. 놓이면
    탭 줄과 같은 확인(`ask`)을 지나 표지를 달고 같은 목적지로 다시 가고(`traverseTo`), 취소면 아무
    것도 하지 않는다. 붙든 동안 또 온 뒤로는 마지막 목적지 하나로 한 번만 가고, 막을 수 없는 이동은
    기다리던 다시 가기를 걷는다. 다시 가기가 거절되면 history.go 로 한 번, 다른 이동이 끊었으면
    맡긴다. 표지는 다시 간 이동이 닿거나 약속이 끝나거나 상한에 걷힌다 — 앞 다시 가기의 상한
    타이머는 같은 칸으로 다시 간 새 표지를 걷지 않는다."""
    sections = []
    for name in ("tabs-nav", "tabs-nav-install"):
        match = re.search(rf"// <{name}>\n(?P<body>.*?)\n// </{name}>", JS, re.S)
        assert match, f"page_tabs.js 에 // <{name}> 구획이 없습니다"
        sections.append(match.group("body"))

    out = _node(_NAV_INSTALL_RUNNER, prelude="\n".join(sections))

    assert out["noApi"] is True
    assert out["listeners"] == ["navigate"]
    assert out["idle"] == [False, ["hold"], None]
    assert out["passes"] == [False, False, False, False, []]
    assert out["held"] == [True, ["blur", "blurred:false", "hold"], "k2", -1]
    assert out["again"] == [True, ["hold"], "k1"]
    assert out["stale"] == [[], True]
    assert out["replayed"] == [["ask", "traverseTo:k1"], "k1", None]
    assert out["replayPass"] == [False, [], None]
    assert out["nextBack"] == [True, ["hold"]]
    assert out["cancelled"] == [["ask"], None, None]
    assert out["uncancelable"] == [False, [], None]
    assert out["afterUncancelable"] == []
    assert out["loses"] == [True, ["hold"], 1]
    assert out["losesReleased"] == [["ask", "traverseTo:k2"], "k2"]
    assert out["losesReplay"] == [False, [], None]
    assert out["rejected"] == [["ask", "traverseTo:k2", "go:-1"], None]
    assert out["thrown"] == [["ask", "traverseTo:k2", "go:-1"], None]
    assert out["rejectedNoDelta"] == [["ask", "traverseTo:k2"], None]
    assert out["thrownNoDelta"] == [["ask", "traverseTo:k2"], None]
    assert out["committedOnly"] == ["k2", None, 1]
    assert out["aborted"] == [["ask", "traverseTo:k2"], None]
    assert out["pendingMark"] == ["k2", 1]
    assert out["olderTimer"] == ["k2", 1]
    assert out["pendingCleared"] is None
    press = "press:pointer:pointerdown:true:true"
    assert out["glide"] == [True, [press, "blur:canvas", "blurred:true", "hold"], True]
    assert out["glideEvent"] == [
        True,
        ["press:event:pointerdown:true:true", "blur:canvas", "blurred:true", "hold"],
    ]
    assert out["gridOnly"] == [True, ["blur:canvas", "blurred:false", "hold"]]
    assert out["thrownHold"] == [False, None]
    assert out["noGate"] == [False, [], None]


def test_the_back_guard_is_a_navigate_listener_on_the_strip_gate_not_a_popstate_one() -> None:
    """뒤로 · 앞으로는 popstate 로 막지 않는다 — 캡처 단계 popstate 처리기는 Streamlit 이 이미 이동
    요청을 보낸 뒤라 못 막고, 다시 쏜 PopStateEvent 는 주소와 본문을 어긋나게 한다. 탭 줄이 그릴 때
    `navigate` 지킴이를 문서에 한 번 걸고(걸고 풀지 않는다 — 붙들기는 사건 때의 `__capaLeaveGate`
    를 읽는다), 붙들기 · 확인 · 편집표 판정은 탭 줄 붙들기와 같은 함수다(새 길을 만들지 않는다).
    머리 설명은 지금 동작(Navigation API 가 있으면 붙듦, 없거나 막을 수 없으면 지나 보냄)을
    말한다."""
    assert "'popstate'" not in JS and "PopStateEvent" not in JS
    install = re.search(r"// <tabs-nav-install>\n(?P<body>.*?)\n// </tabs-nav-install>", JS, re.S)
    assert install is not None
    block = install.group("body")
    assert "navigation.addEventListener('navigate'," in block
    assert "const navigation = win.navigation" in block
    assert "win.__capaLeaveGate" in block and "gate.hold(release(token))" in block
    assert block.index("blurEditor(gate)") < block.index("gate.hold(release(token))")
    assert "navigation.traverseTo(held.key)" in block and "win.history.go(held.delta)" in block
    assert "event.preventDefault()" in block
    body = JS[JS.index("export default function (component) {") :]
    assert body.count("installNavGuard(window)") == 1
    cleanup = body[body.rindex("  return () => {") :]
    assert "installNavGuard" not in cleanup and "navigate" not in cleanup
    gate = JS[JS.index("const gate = {") : JS.index("window.__capaLeaveGate = gate")]
    assert "ask: () => navLeaveAsked(S.queue.flight, S.data && S.data.leave) || leaveOk()," in gate
    loses = "loses: () => Boolean(S.data && S.data.leave) && !navLeaveAsked("
    assert loses + "S.queue.flight, S.data.leave)," in gate
    assert "node.closest(S.gridSelector)" in gate
    assert "blurred: (typed) => {" in gate
    order = [
        block.index(part) for part in ("pressOutside(doc)", "active.blur()", "gate.blurred(typed)")
    ]
    assert order == sorted(order)
    assert "const NAV_GLIDE_EDITOR = '.gdg-clip-region'" in block
    head = JS[: JS.index("const ICON_FONT")]
    assert "막지 못한다 —" not in head and "Navigation API" in head and "`navigate`" in head


_GATE_RUNNER = """
(() => {
  // 시계·타이머 대역 — `advance(t)` 가 t 까지 걸린 타이머를 차례로 부른다.
  let now = 0
  Date.now = () => now
  const timers = []
  const setTimeout = (fn, ms) => {
    timers.push({ fn, at: now + (ms || 0), live: true })
    return timers.length
  }
  const clearTimeout = (id) => { if (id && timers[id - 1]) timers[id - 1].live = false }
  const advance = (to) => {
    for (;;) {
      const due = timers.filter((t) => t.live && t.at <= to).sort((a, b) => a.at - b.at)[0]
      if (!due) break
      due.live = false
      now = Math.max(now, due.at)
      due.fn()
    }
    now = to
  }
  let scriptState = 'notRunning'
  const document = { querySelector: () => ({ getAttribute: () => scriptState }) }
  const window = { location: { pathname: '/list' } }
  %(constants)s
  const mount = (S, log) => {
    const setAttr = (element, name, value) => { if (element) element[name] = value }
    const busy = (item) => setAttr(item.__parts.tab, 'aria-busy', 'true')
    const sendSelect = (item) => log.push('tab:' + item.dataset.id)
    // 떠나기 확인(탭 줄과 같은 `leaveOk`)과 닫기가 부르는 것의 대역.
    const leaveOk = () => {
      if (!S.data.leave) return true
      log.push('confirm')
      return S.okay !== false
    }
    const nav = { getRootNode: () => ({ activeElement: null }) }
    const list = { children: [] }
    const syncControls = () => {}
    const claimDrawn = () => ({})
    const moving = () => log.push('moving')
    %(slice)s
    return { gate, select, close }
  }
  const strip = (log) => {
    const parts = { tab: {}, close: { hidden: false } }
    const tab = { dataset: { id: 'b' }, hidden: false, __parts: parts }
    const S = {
      items: new Map([['b', tab]]), queue: createSelectQueue(), data: { active: 'a' },
      editAt: -Infinity, gridFocused: false, pressFromGrid: false, hold: null, holdTimer: 0,
      run: createRunMark(false), gridSelector: 'GRID',
      send: (type, payload) => log.push(type + ':' + payload.id),
    }
    return { S, tab, ...mount(S, log) }
  }
  const theme = (log) => () => log.push('theme')
  const out = {}

  // 편집표와 상관없는 누름 — 곧바로 잇는다.
  let log = []
  let T = strip(log)
  T.gate.press()
  T.gate.go(theme(log))
  out.fresh = [log.slice(), T.S.hold]

  // 사이드바 링크 — 붙들면 참이고 누른 쪽이 기본 동작을 막는다. 아니면 거짓이고 그대로 간다.
  timers.length = 0; now = 1000; log = []; T = strip(log)
  out.linkFresh = [T.gate.hold(theme(log)), log.slice()]
  T.S.editAt = now
  out.linkHeld = [T.gate.hold(theme(log)), log.slice()]
  advance(now + 500)
  out.linkLate = log.slice()

  // 칸 편집기에 쓰는 중 — 편집 회차가 도는 동안 붙들고, 끝나고 새 data 가 오면 잇는다.
  timers.length = 0; now = 1000; log = []; T = strip(log)
  T.S.gridFocused = true
  T.S.editAt = now
  T.gate.press()
  T.gate.go(theme(log))
  out.typingHeld = [log.slice(), T.S.hold ? ['held', T.S.hold.id] : null]
  scriptState = 'running'
  advance(2000)
  out.typingWhileRunning = log.slice()
  scriptState = 'notRunning'
  T.S.data = { active: 'a' }
  advance(2100)
  out.typingAfterRun = [log.slice(), T.S.hold, T.tab.__parts.tab['aria-busy'] || null]

  // 막 Enter 한 직후(포커스는 이미 단추) — 회차가 아직 돌지 않아도 0.4초는 기다린다.
  timers.length = 0; now = 10000; log = []; T = strip(log)
  T.S.editAt = now - 1000
  T.gate.press()
  T.gate.go(theme(log))
  advance(10300)
  out.enterEarly = log.slice()
  advance(10500)
  out.enterLate = log.slice()

  // 붙든 사이 탭을 누르면 마지막 누름(탭)만 남는다 — 테마 누름은 버려진다.
  timers.length = 0; now = 20000; log = []; T = strip(log)
  T.S.gridFocused = true
  T.S.editAt = now
  T.gate.press()
  T.gate.go(theme(log))
  T.S.pressFromGrid = T.S.gridFocused
  T.select(T.tab)
  T.S.data = { active: 'a' }
  advance(21000)
  out.dropped = log.slice()

  // 회차가 끝나지 않아도 붙들기는 `BUSY_MS` 에서 놓는다.
  timers.length = 0; now = 30000; log = []; T = strip(log)
  T.S.gridFocused = true
  T.S.editAt = now
  T.gate.press()
  T.gate.go(theme(log))
  scriptState = 'running'
  advance(30000 + BUSY_MS - 200)
  out.capEarly = log.slice()
  advance(30000 + BUSY_MS + 200)
  out.capLate = log.slice()

  // 붙든 사이 뒤로가기로 주소가 바뀌면 — 붙든 누름은 다시 돌지 않고 표지도 걷는다.
  timers.length = 0; now = 40000; log = []; T = strip(log)
  T.S.editAt = now
  out.backHeld = T.gate.hold(theme(log))
  window.location.pathname = '/'
  advance(40500)
  out.backTheme = [log.slice(), T.S.hold]
  window.location.pathname = '/list'

  timers.length = 0; now = 50000; log = []; T = strip(log)
  T.S.editAt = now
  T.select(T.tab)
  out.backTabBusy = T.tab.__parts.tab['aria-busy'] || null
  window.location.pathname = '/'
  scriptState = 'running'
  advance(50500)
  scriptState = 'notRunning'
  out.backTab = [log.slice(), T.S.hold, T.tab.__parts.tab['aria-busy'] || null]
  window.location.pathname = '/list'

  // 브라우저 뒤로 · 앞으로가 쓰는 판정 — 떠나기 확인(`ask`) · 떠나면 사라지는 편집(`loses`) ·
  // 편집표 안(`inGrid`).
  timers.length = 0; now = 60000; log = []; T = strip(log)
  const inside = { closest: (selector) => (selector === 'GRID' ? {} : null) }
  out.navClean = [T.gate.ask(), T.gate.loses(), log.slice()]
  T.S.data = { active: 'a', leave: '설비 마스터 · 비가동 일정' }
  out.navLeave = [T.gate.loses(), T.gate.ask(), log.slice()]
  // 날아가는 고르기가 같은 떠나기 글을 이미 물어 지나왔으면 다시 묻지 않는다.
  log.length = 0
  T.S.queue.flight = { id: 'b', at: now, leave: '설비 마스터 · 비가동 일정' }
  out.navFlight = [T.gate.loses(), T.gate.ask(), log.slice()]
  // 떠나기 글이 그 뒤 바뀌었으면 묻는다.
  T.S.data = { active: 'a', leave: '설비 마스터 · 기존 보유대수' }
  out.navFlightChanged = [T.gate.loses(), T.gate.ask(), log.slice()]
  T.S.queue.flight = null
  out.navGrid = [T.gate.inGrid(inside), T.gate.inGrid(null), T.gate.inGrid({})]
  // 코드 blur 뒤 — 초점 표지를 지금 활성 요소로 다시 맞추고, 칸 편집기를 닫았으면 쓰는 중에
  // 누른 것으로 적는다.
  T.S.data = { active: 'a' }
  T.S.gridFocused = true
  document.activeElement = {}
  T.gate.blurred(false)
  out.navBlurred = [T.S.gridFocused, T.S.pressFromGrid]
  document.activeElement = inside
  T.gate.blurred(false)
  out.navStillInside = [T.S.gridFocused, T.S.pressFromGrid]
  document.activeElement = {}
  T.gate.blurred(true)
  out.navTyped = [T.S.gridFocused, T.S.pressFromGrid]
  // 칸 입력 창(`EDIT_MS`)을 넘겨 쓰던 글이어도 붙든다.
  log.length = 0
  out.navTypedHeld = T.gate.hold(theme(log))
  advance(60500)
  out.navTypedLater = log.slice()
  delete document.activeElement

  // 붙든 사이 지금 탭이 아닌 탭을 닫아도 붙든 누름은 남는다 — 닫기는 화면을 떠나지 않는다.
  timers.length = 0; now = 70000; log = []; T = strip(log)
  T.S.editAt = now
  out.closeHeld = T.gate.hold(theme(log))
  const other = {
    dataset: { id: 'c' }, hidden: false, __parts: { tab: {}, close: { hidden: false } },
  }
  T.S.items.set('c', other)
  T.close(other)
  out.closeOther = [log.slice(), T.S.hold !== null, other.hidden]
  T.S.data = { active: 'a' }
  advance(70500)
  out.closeOtherLater = [log.slice(), T.S.hold]
  process.stdout.write(JSON.stringify(out))
})()
"""


def test_the_leave_gate_holds_a_theme_press_until_the_edit_run_returns() -> None:
    """테마 단추가 지나는 붙들기(`window.__capaLeaveGate`)를 탭 줄 JS 그대로 node 에서 돌린다(개선
    거리 I4). 편집표와 상관없는 누름은 곧바로 잇고, 칸에 쓰는 중이거나 막 Enter 한 직후의 누름은
    편집 회차가 돌아올 때까지(최소 0.4초, 최대 `BUSY_MS`) 붙든다. 붙든 사이 탭을 누르면 테마
    누름은 버려지고 탭 누름만 잇는다."""
    lines = [
        re.search(rf"^const {name} = .+$", JS, re.M)
        for name in ("BUSY_MS", "SETTLE_POLL_MS", "HOLD_MS", "HOLD_QUIET_MS", "EDIT_MS", "APP_ROOT")
    ]
    constants = "\n".join(line.group(0) for line in lines if line is not None)
    assert len(constants.splitlines()) == len(lines)
    start = JS.index("  const appRunning = () => {")
    end = JS.index("  window.__capaLeaveGate = gate")
    runner = _GATE_RUNNER % {"constants": constants, "slice": JS[start:end]}

    out = _node(runner)

    assert out["fresh"] == [["theme"], None]
    assert out["linkFresh"] == [False, []]
    assert out["linkHeld"] == [True, []]
    assert out["linkLate"] == ["theme"]
    assert out["typingHeld"] == [[], ["held", None]]
    assert out["typingWhileRunning"] == []
    assert out["typingAfterRun"] == [["theme"], None, None]
    assert out["enterEarly"] == []
    assert out["enterLate"] == ["theme"]
    assert out["dropped"] == ["tab:b"]
    assert out["capEarly"] == []
    assert out["capLate"] == ["theme"]
    assert out["backHeld"] is True
    assert out["backTheme"] == [[], None]
    assert out["backTabBusy"] == "true"
    assert out["backTab"] == [[], None, None]
    assert out["navClean"] == [True, False, []]
    assert out["navLeave"] == [True, True, ["confirm"]]
    assert out["navFlight"] == [False, True, []]
    assert out["navFlightChanged"] == [True, True, ["confirm"]]
    assert out["navGrid"] == [True, False, False]
    assert out["navBlurred"] == [False, False]
    assert out["navStillInside"] == [True, False]
    assert out["navTyped"] == [False, True]
    assert out["navTypedHeld"] is True
    assert out["navTypedLater"] == ["theme"]
    assert out["closeHeld"] is True
    assert out["closeOther"] == [["close:c"], True, True]
    assert out["closeOtherLater"] == [["close:c", "theme"], None]


def test_a_sidebar_link_press_right_after_a_table_edit_waits_for_its_run() -> None:
    """표 칸을 쓰다 사이드바 링크를 터치로 누르면 초점이 빠지며 출납이 곧바로 나가고, 그 회차가 지금
    화면 주소로 돌아 링크 이동을 덮었다(2026-11-07 E2E — 톡 3/3 이동 안 함). 탭 누름과 같은 붙들기를
    지난 뒤 같은 링크를 다시 누른다 — 상한 거름은 다시 누를 때 한 번만 돈다(열기 표지를 적는다)."""
    on_link = JS[
        JS.index("S.onLink = (event) => {") : JS.index(
            "document.addEventListener('click', S.onLink, true)"
        )
    ]
    assert on_link.index("S.linkReplay === href") < on_link.index("refusal(")
    assert "gate.hold(() => replayLink(href, opened))" in on_link
    held = on_link[on_link.index("gate.hold(") : on_link.index("refusal(")]
    assert "event.preventDefault()" in held and "event.stopPropagation()" in held
    # 누르는 순간 표에 있던 초점을 적는다 — 링크 click 때는 이미 표를 떠났다.
    on_input = JS[JS.index("S.onInput = (event) => {") : JS.index("S.onInput, true)")]
    assert "closest(PAGE_LINK)" in on_input and "S.pressFromGrid = S.gridFocused" in on_input
    # 다시 누를 때는 그 사이 다시 지어졌을 수 있는 링크를 주소로 찾는다.
    replay = JS[
        JS.index("const replayLink = (href, opened) => {") : JS.index("S.onLink = (event) => {")
    ]
    assert "querySelectorAll(PAGE_LINK)" in replay
    assert "S.linkReplay = href" in replay and "link.click()" in replay


def test_the_equipment_master_grid_and_its_side_panels_count_as_edit_tables() -> None:
    """떠나기 붙들기가 편집표로 보는 Components v2 칸은 설비 마스터 표와 오른쪽 칸의 key, 기준 정보
    · 생산 계획 범용 편집 그리드의 호스트 key, 시나리오 목록 표 셋이다 — 그 모듈의 key 를 바꾸면 이
    묶음도 같이 바뀌어야 한다(`page_tabs` 는 읽을 때 컴포넌트를 등록하는 그 모듈을 불러오지 않는다).
    탭 줄 data 의 `grids` 로 실려 JS 가 그릴 때마다 선택자를 다시 짓는다."""
    from capa_simulation.components import access_list_grid
    from capa_simulation.components import equipment_master_grid as emg
    from capa_simulation.components.scenario_list_state import MOUNT_KEYS
    from capa_simulation.page_tabs_state import INITIAL_STRIP
    from capa_simulation.plan_grid_keys import HOSTS
    from capa_simulation.reference_grid_keys import GRID_HOST

    assert page_tabs.ACCESS_LIST_GRID_HOST == access_list_grid.HOST
    assert set(page_tabs.EDIT_HOST_KEYS) == {
        emg.GRID_KEY,
        *(emg.side_key(panel) for panel in emg.SIDE_PANELS),
        GRID_HOST,
        *HOSTS.values(),
        access_list_grid.HOST,
        *MOUNT_KEYS,
    }
    assert emg.LOADER_KEY not in page_tabs.EDIT_HOST_KEYS
    data = page_tabs.tabs_data(
        INITIAL_STRIP,
        active=INITIAL_STRIP.paths[0],
        hrefs={},
        marks={},
        leave="",
        epoch=1,
        notice=None,
    )
    assert data["grids"] == list(page_tabs.EDIT_HOST_KEYS)
    assert "S.gridSelector = gridSelector(GRID, data.grids)" in JS
    assert "node.closest(S.gridSelector)" in JS
    assert "node.closest(GRID)" not in JS


_EDIT_HOST_RUNNER = """
(() => {
  let now = 0
  Date.now = () => now
  const timers = []
  const setTimeout = (fn, ms) => {
    timers.push({ fn, at: now + (ms || 0), live: true })
    return timers.length
  }
  const clearTimeout = (id) => { if (id && timers[id - 1]) timers[id - 1].live = false }
  const advance = (to) => {
    for (;;) {
      const due = timers.filter((t) => t.live && t.at <= to).sort((a, b) => a.at - b.at)[0]
      if (!due) break
      due.live = false
      now = Math.max(now, due.at)
      due.fn()
    }
    now = to
  }
  let scriptState = 'notRunning'
  const listeners = []
  const document = {
    querySelector: () => ({ getAttribute: () => scriptState }),
    addEventListener: (type, fn) => listeners.push([type, fn]),
  }
  const window = { location: { pathname: '/list' } }
  %(constants)s
  // DOM 대역 — `closest` 는 그 칸이나 조상이 맞는 선택자 조각(쉼표로 가른 것)이
  // 하나라도 있으면 맞는다.
  const node = (...marks) => ({
    closest: (selector) =>
      selector.split(',').some((part) => marks.includes(part.trim())) ? {} : null,
  })
  const fire = (type, target) => {
    for (const [kind, fn] of listeners) if (kind === type) fn({ type, target })
  }
  const mount = (S, log) => {
    const setAttr = (element, name, value) => { if (element) element[name] = value }
    const busy = (item) => setAttr(item.__parts.tab, 'aria-busy', 'true')
    const sendSelect = (item) => log.push('tab:' + item.dataset.id)
    %(slice)s
    if (!S.onEdit) {
%(edit)s
    }
    return { gate }
  }
  // 칸 편집기에 쓰는 중(Enter 전) 테마 단추를 누른다 — 문서 capture 단계에서 보면
  // 그림자 DOM 칸 편집기의 focusin·keydown 대상은 그림자 호스트다. 누르는 순간
  // (pointerdown) 붙들기에 편집표 포커스를 적고, 초점이 단추로 옮긴 뒤 놓는다. 편집
  // 회차가 돌고 끝나 새 data 가 오면 그때 잇는다.
  const press = (grids, target) => {
    timers.length = 0; listeners.length = 0; now = 1000; scriptState = 'notRunning'
    const log = []
    const S = {
      items: new Map(), queue: createSelectQueue(), data: { active: 'a', grids },
      editAt: -Infinity, gridFocused: false, pressFromGrid: false, hold: null, holdTimer: 0,
      gridSelector: gridSelector(GRID, grids), run: createRunMark(false),
    }
    const T = mount(S, log)
    fire('focusin', target)
    fire('keydown', target)
    now = 7000
    T.gate.press()
    fire('focusin', node())
    T.gate.go(() => log.push('theme'))
    const at = log.slice()
    scriptState = 'running'
    advance(7100)
    const running = log.slice()
    scriptState = 'notRunning'
    S.data = { ...S.data }
    advance(7200)
    return [at, running, log.slice()]
  }
  const hosts = ['equipment_grid_table', 'equipment_grid_side_detail']
  const out = {}
  out.gridHost = press(hosts, node('.st-key-equipment_grid_table'))
  out.sideHost = press(hosts, node('.st-key-equipment_grid_side_detail'))
  out.withoutHosts = press(undefined, node('.st-key-equipment_grid_table'))
  out.otherHost = press(hosts, node('.st-key-equipment_grid_loader'))
  out.glide = press(hosts, node('.gdg-clip-region'))
  out.selector = gridSelector('.base', ['equipment_grid_table', 'a b', 'x"]', 3, ''])
  process.stdout.write(JSON.stringify(out))
})()
"""


def test_a_theme_press_while_typing_in_the_equipment_master_grid_waits_for_the_edit() -> None:
    """설비 마스터 표(그림자 DOM Components v2)의 칸 편집기에 쓰는 중(Enter 전) 누른 테마
    단추는 그 편집 회차가 돌아올 때까지 붙든다(E2E 결함 — 문서 capture 단계 대상이 그림자
    호스트로 바뀌어 glide 격자 선택자에 들지 않았다. 누름이 회차 왕복보다 짧으면 저장 안 함
    표지가 서기 전이라 확인 없이 새로 읽어 친 글이 사라졌다). data `grids` 의 key 칸
    (`.st-key-<key>`)으로 알아본다 — 그 key 가 없으면 붙들지 않는 것이 결함의 꼴이다. glide
    격자는 그대로 붙들고, 묶음 밖 칸(불러오기)은 붙들지 않는다."""
    lines = [
        re.search(rf"^const {name} = .+$", JS, re.M)
        for name in (
            "GRID",
            "BUSY_MS",
            "SETTLE_POLL_MS",
            "HOLD_MS",
            "HOLD_QUIET_MS",
            "EDIT_MS",
            "APP_ROOT",
        )
    ]
    constants = "\n".join(line.group(0) for line in lines if line is not None)
    assert len(constants.splitlines()) == len(lines)
    start = JS.index("  const appRunning = () => {")
    end = JS.index("  window.__capaLeaveGate = gate")
    edit_start = JS.index("    const inGrid = (node) =>")
    listen = "    for (const type of ['focusin', 'keydown', 'paste', 'cut', 'input'])"
    edit_end = JS.index(listen, edit_start)
    runner = _EDIT_HOST_RUNNER % {
        "constants": constants,
        "slice": JS[start:end],
        "edit": JS[edit_start:edit_end]
        + listen
        + " document.addEventListener(type, S.onEdit, true)",
    }

    out = _node(runner)

    assert out["gridHost"] == [[], [], ["theme"]]
    assert out["sideHost"] == [[], [], ["theme"]]
    assert out["glide"] == [[], [], ["theme"]]
    assert out["withoutHosts"][0] == ["theme"]
    assert out["otherHost"][0] == ["theme"]
    assert out["selector"] == ".base, .st-key-equipment_grid_table"


_EDITORS_VERDICT_RUNNER = """
const out = {}
const data = { leave: '' }
const hold = { at: 0, data, path: '/list' }
const editors = (busy, seen, quiet) => ({ busy, seen, quiet, quietMs: 300 })
out.verdicts = [
  // 명부의 편집기가 busy(보낼 것 · ack 대기)면 0.4초가 지나도 기다린다.
  holdVerdict(hold, 500, false, data, 400, 10000, '/list', editors(true, true, 999)),
  // busy 였다가 걷혔다 — 새 data 없이도 회차 끝 뒤 조용함이 차면 0.4초 전에 보낸다.
  holdVerdict(hold, 200, false, data, 400, 10000, '/list', editors(false, true, 50)),
  holdVerdict(hold, 200, false, data, 400, 10000, '/list', editors(false, true, 300)),
  // 0.4초가 지났어도 조용함이 차기 전(ack 를 그린 구역 회차가 앱 전체로 올라가는 두 회차 사이)에는
  // 놓지 않는다.
  holdVerdict(hold, 500, false, data, 400, 10000, '/list', editors(false, true, 10)),
  holdVerdict(hold, 900, false, data, 400, 10000, '/list', editors(false, true, 300)),
  // 명부가 busy 를 본 적 없으면(glide 격자 · 명부에 오르지 않은 편집기) 새 data 를 0.4초 기다린다.
  holdVerdict(hold, 200, false, data, 400, 10000, '/list', editors(false, false, 999)),
  holdVerdict(hold, 400, false, data, 400, 10000, '/list', editors(false, false, 999)),
  // 회차가 돌면 기다리고, 상한 · 주소 바뀜은 그대로다.
  holdVerdict(hold, 200, true, data, 400, 10000, '/list', editors(false, true, 999)),
  holdVerdict(hold, 10000, true, data, 400, 10000, '/list', editors(true, true, 0)),
  holdVerdict(hold, 200, false, data, 400, 10000, '/', editors(false, true, 999)),
]
process.stdout.write(JSON.stringify(out))
"""


def test_a_hold_waits_for_busy_editors_and_skips_the_new_data_wait_once_they_clear() -> None:
    """붙든 누름은 떠나기 명부의 편집기가 busy 인 동안 기다리고, busy 였다가 걷혔으면 새 data 를
    0.4초 기다리지 않는다 — 편집기만 도는 구역 회차는 탭 줄 data 를 다시 보내지 않아 그 기다림이 늘
    붙는다. 대신 누른 지 얼마가 지났든 회차 끝 뒤 조용함(`HOLD_QUIET_MS`)이 차야 놓는다 — ack 를
    그린 구역 회차가 본문 뒤에서 앱 전체로 올라가는 두 회차 사이(회차 끝 GC)에 놓으면 떠나기 표지가
    서기 전이다. 명부가 busy 를 본 적 없는 붙들기는 새 data 를 0.4초 기다린다."""
    out = _node(_EDITORS_VERDICT_RUNNER)

    assert out["verdicts"] == [
        "wait",
        "wait",
        "go",
        "wait",
        "go",
        "wait",
        "go",
        "wait",
        "go",
        "drop",
    ]


_BUSY_GATE_RUNNER = """
(() => {
  let now = 0
  Date.now = () => now
  const timers = []
  const setTimeout = (fn, ms) => {
    timers.push({ fn, at: now + (ms || 0), live: true })
    return timers.length
  }
  const clearTimeout = (id) => { if (id && timers[id - 1]) timers[id - 1].live = false }
  const advance = (to) => {
    for (;;) {
      const due = timers.filter((t) => t.live && t.at <= to).sort((a, b) => a.at - b.at)[0]
      if (!due) break
      due.live = false
      now = Math.max(now, due.at)
      due.fn()
    }
    now = to
  }
  let scriptState = 'notRunning'
  const document = { querySelector: () => ({ getAttribute: () => scriptState }) }
  const window = new EventTarget()
  window.location = { pathname: '/list' }
  window.CustomEvent = globalThis.CustomEvent || class extends Event {}
  %(constants)s
  const mount = (S, log) => {
    const setAttr = (element, name, value) => { if (element) element[name] = value }
    const busy = (item) => setAttr(item.__parts.tab, 'aria-busy', 'true')
    const sendSelect = (item) => log.push('tab:' + item.dataset.id + '@' + (now - S.t0))
    %(slice)s
    return { gate, select }
  }
  const strip = (log, t0) => {
    timers.length = 0
    now = t0
    scriptState = 'notRunning'
    const parts = { tab: {}, close: { hidden: false } }
    const tab = { dataset: { id: 'b' }, hidden: false, __parts: parts }
    const S = {
      items: new Map([['b', tab]]), queue: createSelectQueue(), data: { active: 'a' },
      editAt: -Infinity, editGlide: false, glideAt: -Infinity, gridFocused: false,
      pressFromGrid: false, hold: null, holdTimer: 0, run: createRunMark(false), t0,
    }
    return { S, tab, ...mount(S, log) }
  }
  // 묶어 보내는 편집기 대역 — 신호에 곧바로 보내고(`flush`) ack 까지 busy.
  const editor = (log) => {
    const E = { queued: 0, sent: 0, acked: 0 }
    E.handle = joinLeaving(window, {
      busy: () => E.queued > E.acked,
      flush: () => { if (E.queued > E.sent) { E.sent = E.queued; log.push('flush') } },
    })
    return E
  }
  // 신호에 보낸 편집의 구역 회차 — `start` 에 돌기 시작해 `end` 에 ack 를 싣고 끝난다(탭 줄 data 는
  // 그대로).
  const scopeRun = (T, E, start, end) => {
    advance(start)
    scriptState = 'running'
    markRun(T.S.run, true, now)
    advance(end)
    E.acked = E.queued
    scriptState = 'notRunning'
    markRun(T.S.run, false, now)
  }
  // ack 를 그린 구역 회차가 본문 뒤에서 올린 앱 전체 회차 — 앞 회차 끝(회차 끝 GC 틈) 뒤 `start` 에
  // 돌기 시작해 `end` 에 끝난다.
  const appRun = (T, start, end) => {
    advance(start)
    scriptState = 'running'
    markRun(T.S.run, true, now)
    advance(end)
    scriptState = 'notRunning'
    markRun(T.S.run, false, now)
  }
  const out = {}
  const at = (log, t0) => (label) => () => log.push(label + '@' + (now - t0))

  // 손을 뗀 지 오래된 누름 · 보낼 것 없음 — 신호만 쏘고 곧바로 잇는다.
  let log = []
  let T = strip(log, 0)
  let E = editor(log)
  T.gate.go(at(log, 0)('theme'))
  out.idle = [log.slice(), T.S.hold]
  E.handle.drop()

  // 손을 뗀 지 오래된 누름이어도 묶어 둔 op 가 있으면 — 신호에 곧바로 보내고 붙든다. 편집 회차가
  // ack 를 싣고 끝나면 조용함(`HOLD_QUIET_MS`) 뒤, 0.4초 전에 잇는다(새 data 를 기다리지 않는다).
  log = []
  T = strip(log, 1000)
  E = editor(log)
  E.queued = 1
  T.gate.go(at(log, 1000)('theme'))
  out.flushed = [log.slice(), T.S.hold !== null]
  scopeRun(T, E, 1020, 1160)
  advance(1600)
  out.busyHeld = log.slice()
  E.handle.drop()

  // 탭 고르기도 같다 — 신호 · 붙듦 · ack 뒤 조용함.
  log = []
  T = strip(log, 2000)
  E = editor(log)
  E.queued = 1
  T.select(T.tab)
  scopeRun(T, E, 2020, 2160)
  advance(2600)
  out.tab = log.slice()
  E.handle.drop()

  // 구역 회차가 0.4초 넘게 돌아 ack 를 싣고 본문 뒤에서 앱 전체로 올라간다 — 두 회차
  // 사이(회차 끝 GC 100ms)에 놓지 않고, 올라간 앱 전체 회차가 끝난 뒤 조용함이 차야 잇는다.
  log = []
  T = strip(log, 5000)
  E = editor(log)
  E.queued = 1
  T.gate.go(at(log, 5000)('theme'))
  scopeRun(T, E, 5020, 5450)
  advance(5550)
  out.gapHeld = log.slice()
  appRun(T, 5550, 5750)
  advance(6400)
  out.afterApp = log.slice()
  E.handle.drop()

  // 짧은 구역 회차가 한 그리기에 접혀 회차 표지가 바뀌지 않은 채 ack 가 오고, 80ms 뒤 앱 전체
  // 회차가 선다 — busy 가 걷힌 것을 본 때부터 조용함을 세어 그 틈에 놓지 않는다.
  log = []
  T = strip(log, 7000)
  E = editor(log)
  E.queued = 1
  T.gate.go(at(log, 7000)('theme'))
  advance(7150)
  E.acked = E.queued
  advance(7230)
  out.foldedGap = log.slice()
  appRun(T, 7230, 7430)
  advance(8000)
  out.foldedAfter = log.slice()
  E.handle.drop()

  // glide 격자(`st.data_editor`) 편집(키 — 손댄 때) 뒤 누름 — 그 뒤 선 회차 줄이 끝나고
  // 조용함이 차야 잇는다(새 data 0.4초 대신).
  log = []
  T = strip(log, 3000)
  E = editor(log)
  E.queued = 1
  T.S.editAt = 3000
  T.S.editGlide = true
  T.S.glideAt = 3000
  T.gate.go(at(log, 3000)('theme'))
  scopeRun(T, E, 3020, 3160)
  advance(3600)
  out.glide = log.slice()
  E.handle.drop()

  // ack 가 끝내 오지 않으면 `BUSY_MS` 에서 놓는다.
  log = []
  T = strip(log, 10000)
  E = editor(log)
  E.queued = 1
  T.gate.go(at(log, 10000)('theme'))
  advance(10000 + BUSY_MS - 200)
  out.capEarly = log.slice()
  advance(10000 + BUSY_MS + 200)
  out.capLate = log.slice().map((item) => item.split('@')[0])
  E.handle.drop()

  // 내린 편집기(명부에서 빠짐)는 붙들기를 묶지 않는다.
  log = []
  T = strip(log, 30000)
  E = editor(log)
  E.queued = 1
  E.handle.drop()
  T.gate.go(at(log, 30000)('theme'))
  out.dropped = log.slice()
  process.stdout.write(JSON.stringify(out))
})()
"""


def test_a_leaving_press_flushes_batched_edits_and_waits_for_their_ack() -> None:
    """떠나는 누름(테마 단추 · 사이드바 링크가 지나는 `gate`, 탭 고르기)은 붙들기 판정 **전에**
    떠나기 신호를 쏜다. 묶어 둔 op 가 있는 편집기는 그 자리에서 보내고 ack 가 올 때까지 busy 라,
    손을 뗀 지 오래된 누름도 붙든다. 그 편집 회차(구역 회차 — 탭 줄 data 는 그대로)가 ack 를 싣고
    끝나면 조용함(`HOLD_QUIET_MS`) 뒤에 잇는다(새 data 를 기다리지 않는다). 그 회차가 본문 뒤에서
    앱 전체로 올라가면 두 회차 사이에 놓지 않고 올라간 회차가 끝난 뒤 조용함을 기다린다. glide 격자
    편집 뒤도 그 편집 뒤 선 회차 줄의 끝 뒤 조용함을 기다리고, ack 가 끝내 오지 않으면 `BUSY_MS`
    에서 놓는다."""
    names = ("GRID", "BUSY_MS", "SETTLE_POLL_MS", "HOLD_MS", "HOLD_QUIET_MS", "EDIT_MS", "APP_ROOT")
    lines = [re.search(rf"^const {name} = .+$", JS, re.M) for name in names]
    constants = "\n".join(line.group(0) for line in lines if line is not None)
    assert len(constants.splitlines()) == len(lines)
    start = JS.index("  const appRunning = () => {")
    end = JS.index("  window.__capaLeaveGate = gate")
    runner = _BUSY_GATE_RUNNER % {"constants": constants, "slice": JS[start:end]}

    out = _node(runner)

    assert out["idle"] == [["theme@0"], None]
    assert out["flushed"] == [["flush"], True]
    assert out["busyHeld"] == ["flush", "theme@500"]
    assert out["tab"] == ["flush", "tab:b@500"]
    assert out["gapHeld"] == ["flush"], "두 회차 사이(0.4초 넘음)에 놓지 않는다"
    assert out["afterApp"] == ["flush", "theme@1100"]
    assert out["foldedGap"] == ["flush"], "회차 표지가 바뀌지 않아도 ack 직후 틈에 놓지 않는다"
    assert out["foldedAfter"] == ["flush", "theme@800"]
    assert out["glide"] == ["flush", "theme@500"]
    assert out["capEarly"] == ["flush"]
    assert out["capLate"] == ["flush", "theme"]
    assert out["dropped"] == ["theme@0"]


_GLIDE_RUN_RUNNER = """
const out = {}
// 회차 줄 — 앞 회차가 끝난 뒤 조용함(300ms) 안에 다시 선 회차(구역 회차가 앱 전체로
// 올라감)는 같은 줄이다.
let run = createRunMark(false)
markRun(run, true, 200, 300)
markRun(run, false, 7300, 300)
markRun(run, true, 7350, 300)
out.chain = [run.chainAt, run.startedAt]
markRun(run, false, 7500, 300)
markRun(run, true, 9000, 300)
out.newChain = run.chainAt
// 넷째 인자가 없으면 회차마다 새 줄이다.
const plain = createRunMark(false)
markRun(plain, true, 5)
markRun(plain, false, 9)
markRun(plain, true, 10)
out.plain = plain.chainAt
// glide 격자에 손댄 때(0) 뒤 5초 안에 선 줄(200)이 아직 돈다 — 칸 입력 창이 지나도(6초) 붙든다.
run = createRunMark(false)
markRun(run, true, 200, 300)
out.running = [
  glideRunPending(run, 0, 6000, 300, 5000),
  glideRunPending(run, -Infinity, 6000, 300, 5000),
  glideRunPending(run, 250, 6000, 300, 5000),
]
// 줄이 끝난 뒤 조용함이 차기 전(구역 회차와 앱 전체 회차 사이)에도 붙들고, 차면 놓는다.
markRun(run, false, 7300, 300)
out.quiet = [glideRunPending(run, 0, 7350, 300, 5000), glideRunPending(run, 0, 7600, 300, 5000)]
// 손댄 뒤 5초 넘어 선 줄은 그 편집이 부른 회차가 아니다.
out.seen = [
  glideRunSeen(run, 0, 5000),
  glideRunSeen(run, 300, 5000),
  glideRunSeen(run, -6000, 5000),
]
// 새 손댄 때 — 줄이 남은 동안(7350)은 옮기지 않고, 조용해진 뒤(7600)는 옮긴다.
out.touched = [glideTouched(run, 0, 7350, 300, 5000), glideTouched(run, 0, 7600, 300, 5000)]
process.stdout.write(JSON.stringify(out))
"""


def test_the_run_chain_marks_whether_a_glide_edit_run_is_still_pending() -> None:
    """glide 격자(`st.data_editor` — 떠나기 명부 밖) 편집이 부른 회차를 알아보는 순수 판정.
    회차 표지는 앞 회차가 끝난 뒤 조용함 안에 다시 선 회차를 같은 줄로 잇는다(`chainAt` — 구역
    회차가 앱 전체로 올라가는 두 회차). 손댄 때 뒤 칸 입력 창 안에 선 줄이 아직 돌거나 조용함이
    차지 않았으면 그 편집의 회차가 남았다(`glideRunPending`)."""
    out = _node(_GLIDE_RUN_RUNNER)

    assert out["chain"] == [200, 7350]
    assert out["newChain"] == 9000
    assert out["plain"] == 10
    assert out["running"] == [True, False, False]
    assert out["quiet"] == [True, False]
    assert out["seen"] == [True, False, False]
    assert out["touched"] == [0, 7600]


_GLIDE_RUN_GATE_RUNNER = """
(() => {
  let now = 0
  Date.now = () => now
  const timers = []
  const setTimeout = (fn, ms) => {
    timers.push({ fn, at: now + (ms || 0), live: true })
    return timers.length
  }
  const clearTimeout = (id) => { if (id && timers[id - 1]) timers[id - 1].live = false }
  const advance = (to) => {
    for (;;) {
      const due = timers.filter((t) => t.live && t.at <= to).sort((a, b) => a.at - b.at)[0]
      if (!due) break
      due.live = false
      now = Math.max(now, due.at)
      due.fn()
    }
    now = to
  }
  let scriptState = 'notRunning'
  let listeners = []
  const document = {
    querySelector: () => ({ getAttribute: () => scriptState }),
    addEventListener: (type, fn) => listeners.push([type, fn]),
  }
  const window = new EventTarget()
  window.location = { pathname: '/list' }
  window.CustomEvent = globalThis.CustomEvent || class extends Event {}
  %(constants)s
  const node = (...marks) => ({
    closest: (selector) =>
      selector.split(',').some((part) => marks.includes(part.trim())) ? {} : null,
  })
  const glide = node('.gdg-clip-region')
  const button = node()
  const fire = (type, target) => {
    for (const [kind, fn] of listeners) if (kind === type) fn({ type, target })
  }
  const mount = (S, log) => {
    const setAttr = (element, name, value) => { if (element) element[name] = value }
    const busy = (item) => setAttr(item.__parts.tab, 'aria-busy', 'true')
    const sendSelect = (item) => log.push('tab:' + item.dataset.id + '@' + (now - S.t0))
    %(slice)s
    if (!S.onEdit) {
%(edit)s
    }
    if (!S.onInput) {
%(input)s
    }
    return { gate, select }
  }
  const strip = (log, t0) => {
    timers.length = 0
    listeners = []
    now = t0
    scriptState = 'notRunning'
    const parts = { tab: {}, close: { hidden: false } }
    const tab = { dataset: { id: 'b' }, hidden: false, __parts: parts }
    const S = {
      items: new Map([['b', tab]]), queue: createSelectQueue(), data: { active: 'a' },
      editAt: -Infinity, editGlide: false, glideAt: -Infinity, gridFocused: false,
      pressFromGrid: false, hold: null, holdTimer: 0, run: createRunMark(false), t0,
      gridSelector: gridSelector(GRID, []), inputAt: -Infinity,
    }
    return { S, tab, ...mount(S, log) }
  }
  // 회차 표지 — 탭 줄 MutationObserver 처럼 조용함으로 줄을 잇는다.
  const mark = (T, state) => {
    scriptState = state
    markRun(T.S.run, state === 'running', now, HOLD_QUIET_MS)
  }
  const at = (log, t0) => (label) => () => log.push(label + '@' + (now - t0))
  // 작은 편집표 칸을 고쳐 Enter(0) — 무거운 편집 회차가 200 에 서서 7.25초 돌고(구역
  // 회차) 70ms 틈 뒤 앱 전체로 올라가 0.2초 더 돈다. 회차가 서면 glide 가 격자 안에서
  // 초점을 옮긴다(focusin). `touch` 는 그 회차가 도는 동안의 손댐(격자 안 키 · 누름),
  // `press` 는 떠나는 누름이다.
  const slow = (pressAt, touch, press) => {
    const log = []
    const T = strip(log, 0)
    fire('focusin', glide)
    fire('keydown', glide)
    advance(200)
    mark(T, 'running')
    advance(230)
    fire('focusin', glide)
    touch(T)
    advance(pressAt)
    press(T, log)
    const held = [log.slice(), T.S.hold !== null]
    advance(7250)
    mark(T, 'notRunning')
    advance(7319)
    const gap = log.slice()
    mark(T, 'running')
    advance(7520)
    mark(T, 'notRunning')
    advance(8200)
    return [held, gap, log.slice()]
  }
  const none = () => {}
  const theme = (T, log) => {
    fire('focusin', button)
    T.gate.go(at(log, 0)('theme'))
  }
  const out = {}
  // 칸 입력 창을 넘긴 6초 뒤 누름 — 붙들고, 두 회차 사이 틈에 놓지 않고 줄 끝 뒤 조용함
  // 뒤에 잇는다.
  out.theme = slow(6000, none, theme)
  out.tab = slow(6000, none, (T) => T.select(T.tab))
  // 회차가 도는 동안 격자 안 키(1초) · 누름(1.5초) — 손댄 때를 옮기지 않아 6.5초 뒤 누름도 붙든다.
  out.touched = slow(6500, () => {
    advance(1000)
    fire('keydown', glide)
    advance(1500)
    fire('pointerdown', glide)
  }, theme)
  // 편집표에 초점이 남은 채 누름(테마 · 탭) — 떠나는 누름이 손댄 때를 옮겨 틈에 놓지 않는다.
  out.fromGrid = slow(6000, none, (T, log) => {
    T.gate.press()
    theme(T, log)
  })
  out.tabFromGrid = slow(6000, none, (T) => {
    T.S.pressFromGrid = T.S.gridFocused
    T.select(T.tab)
  })

  // 그 편집 회차가 이미 끝나 조용한 뒤(칸 입력 창 안) 누름 — 전처럼 새 data 를 0.4초 기다린다.
  let log = []
  let T = strip(log, 20000)
  fire('keydown', glide)
  advance(20200)
  mark(T, 'running')
  advance(20400)
  mark(T, 'notRunning')
  advance(21000)
  T.gate.go(at(log, 20000)('theme'))
  advance(21600)
  out.settled = log.slice()

  // 첫 칸 회차(50200 ~ 50400)의 줄 끝 조용함 안에 둘째 칸을 고치고(50600) 초점을 빼 곧바로
  // 누름(50720) — 둘째 칸 회차(50860 ~ 51060)가 서기 전에 놓지 않는다.
  log = []
  T = strip(log, 50000)
  fire('focusin', glide)
  fire('keydown', glide)
  advance(50200)
  mark(T, 'running')
  advance(50400)
  mark(T, 'notRunning')
  advance(50600)
  fire('keydown', glide)
  advance(50700)
  fire('focusin', button)
  advance(50720)
  T.gate.go(at(log, 50000)('theme'))
  advance(50860)
  mark(T, 'running')
  advance(51060)
  mark(T, 'notRunning')
  advance(51600)
  out.second = log.slice()

  // 쉬는 편집기(손댄 뒤 그 회차가 끝난 지 오래) — 붙들지 않고 곧바로 잇는다.
  log = []
  T = strip(log, 30000)
  fire('keydown', glide)
  advance(30200)
  mark(T, 'running')
  advance(30400)
  mark(T, 'notRunning')
  advance(38000)
  T.gate.go(at(log, 30000)('theme'))
  out.idle = [log.slice(), T.S.hold]

  // 앞 회차 줄이 끝나 조용해진 뒤의 새 편집은 손댄 때를 옮긴다 — 그 편집의 긴 회차도 붙든다.
  log = []
  T = strip(log, 40000)
  fire('keydown', glide)
  advance(40200)
  mark(T, 'running')
  advance(40400)
  mark(T, 'notRunning')
  advance(41000)
  fire('keydown', glide)
  advance(41200)
  mark(T, 'running')
  advance(47000)
  T.gate.go(at(log, 40000)('theme'))
  const again = [log.slice(), T.S.hold !== null]
  advance(47500)
  mark(T, 'notRunning')
  advance(48000)
  out.again = [again, log.slice()]
  process.stdout.write(JSON.stringify(out))
})()
"""


def test_a_leaving_press_waits_for_a_slow_glide_edit_run_past_the_typing_window() -> None:
    """가용설비 현황 작은 편집표(glide `st.data_editor` — 떠나기 명부 밖)를 고친 뒤 그 편집
    회차가 칸 입력 창(`EDIT_MS` 5초)보다 길면, 창이 닫힌 뒤의 떠나는 누름(브라우저 뒤로 ·
    탭 · 테마)을 붙들지 않아 옛 data(떠나기 글 없음)로 묻지 않고 떠나 편집이 사라졌다(사내
    리뷰 202612011100 발견 3 — 합성 사본에서 편집 회차를 늦춰 재현). 손댄 때 뒤에 선 회차
    줄이 돌면 붙들고, 구역 회차와 앱 전체 회차 사이 틈에 놓지 않고 줄이 끝난 뒤
    조용함(`HOLD_QUIET_MS`)이 차야 잇는다. 그 줄이 도는 동안의 손댐 · 편집표 초점에서 떠나는
    누름은 손댄 때를 옮기지 않는다. 그 규칙은 기다림만 더한다 — 줄 끝 조용함 뒤에는 새 data ·
    0.4초 판정 그대로라 그 사이 고친 둘째 칸의 회차도 기다린다. 쉬는 편집기는 붙들지 않는다."""
    names = (
        "GRID",
        "PAGE_LINK",
        "BUSY_MS",
        "SETTLE_POLL_MS",
        "HOLD_MS",
        "HOLD_QUIET_MS",
        "EDIT_MS",
        "APP_ROOT",
    )
    lines = [re.search(rf"^const {name} = .+$", JS, re.M) for name in names]
    constants = "\n".join(line.group(0) for line in lines if line is not None)
    assert len(constants.splitlines()) == len(lines)
    start = JS.index("  const appRunning = () => {")
    end = JS.index("  window.__capaLeaveGate = gate")
    edit_start = JS.index("    const inGrid = (node) =>")
    edit_listen = (
        "    for (const type of ['focusin', 'keydown', 'paste', 'cut', 'input'])"
        " document.addEventListener(type, S.onEdit, true)"
    )
    input_start = JS.index("    S.onInput = (event) => {")
    input_listen = (
        "    for (const type of ['keydown', 'pointerdown'])"
        " document.addEventListener(type, S.onInput, true)"
    )
    runner = _GLIDE_RUN_GATE_RUNNER % {
        "constants": constants,
        "slice": JS[start:end],
        "edit": JS[edit_start : JS.index(edit_listen, edit_start) + len(edit_listen)],
        "input": JS[input_start : JS.index(input_listen, input_start) + len(input_listen)],
    }

    out = _node(runner)

    held = [[[], True], [], ["theme@7900"]]
    assert out["theme"] == held, "칸 입력 창이 지나도 붙들고 틈에 놓지 않는다"
    assert out["tab"] == [[[], True], [], ["tab:b@7900"]]
    assert out["touched"] == held, "회차가 도는 동안의 손댐은 손댄 때를 옮기지 않는다"
    assert out["fromGrid"] == held, "편집표 초점에서 떠나는 누름도 틈에 놓지 않는다"
    assert out["tabFromGrid"] == [[[], True], [], ["tab:b@7900"]]
    assert out["settled"] == ["theme@1400"]
    assert out["second"] == ["theme@1420"], "줄 끝 조용함 안에 고친 둘째 칸의 회차를 기다린다"
    assert out["idle"] == [["theme@8000"], None]
    assert out["again"] == [[[], True], ["theme@7800"]]


_QUEUED_LEAVE_RUNNER = """
(() => {
  let now = 0
  Date.now = () => now
  const timers = []
  const setTimeout = (fn, ms) => {
    timers.push({ fn, at: now + (ms || 0), live: true })
    return timers.length
  }
  const clearTimeout = (id) => { if (id && timers[id - 1]) timers[id - 1].live = false }
  const advance = (to) => {
    for (;;) {
      const due = timers.filter((t) => t.live && t.at <= to).sort((a, b) => a.at - b.at)[0]
      if (!due) break
      due.live = false
      now = Math.max(now, due.at)
      due.fn()
    }
    now = to
  }
  let scriptState = 'notRunning'
  const document = {
    querySelector: () => ({ getAttribute: () => scriptState }), activeElement: null, body: {},
  }
  const window = new EventTarget()
  window.location = { pathname: '/list' }
  window.CustomEvent = globalThis.CustomEvent || class extends Event {}
  %(constants)s
  const mount = (S, log) => {
    const setAttr = (element, name, value) => { if (element) element[name] = value }
    const busy = (item) => setAttr(item.__parts.tab, 'aria-busy', 'true')
    const sendSelect = (item, opened = null, asked = null, resent = false) =>
      log.push('tab:' + item.dataset.id + '@' + (now - S.t0) + (resent ? ':again' : ''))
    %(slice)s
    return { settle }
  }
  const tab = (id) => ({
    dataset: { id }, hidden: false, __parts: { tab: {}, close: { hidden: false } },
  })
  const strip = (log, t0) => {
    timers.length = 0
    now = t0
    scriptState = 'notRunning'
    const S = {
      items: new Map([['a', tab('a')], ['b', tab('b')], ['c', tab('c')]]),
      queue: createSelectQueue(), data: { active: 'a', leave: '' }, waitOpen: null,
      keyPressAt: null,
      editAt: -Infinity, editGlide: false, gridFocused: false, pressFromGrid: false, hold: null,
      holdTimer: 0, settleTimer: 0, focusTimer: 0, run: createRunMark(false), t0,
    }
    return { S, ...mount(S, log) }
  }
  // 묶어 보내는 편집기 대역 — 신호에 곧바로 보내고(`flush`) ack 까지 busy.
  const editor = (log) => {
    const E = { queued: 0, sent: 0, acked: 0 }
    E.handle = joinLeaving(window, {
      busy: () => E.queued > E.acked,
      flush: () => { if (E.queued > E.sent) { E.sent = E.queued; log.push('flush') } },
    })
    return E
  }
  const scopeRun = (T, E, start, end) => {
    advance(start)
    scriptState = 'running'
    markRun(T.S.run, true, now)
    advance(end)
    E.acked = E.queued
    scriptState = 'notRunning'
    markRun(T.S.run, false, now)
  }
  // 보낸 고르기 b 가 서버에 닿지 않았다 — 보낸 뒤 선 회차(트리거 없는 회차)가 60 에 끝나고
  // 조용하다.
  const lose = (T) => {
    sentSelect(T.S.queue, 'b', 'a', T.S.t0, { path: '/list', leave: '' })
    markRun(T.S.run, true, T.S.t0 + 20)
    markRun(T.S.run, false, T.S.t0 + 60)
  }
  const out = {}

  // 다시 보냄 — 그 사이 묶어 둔 op 가 없으면 곧바로(떠나기 신호만) 다시 보낸다.
  let log = []
  let T = strip(log, 0)
  let E = editor(log)
  lose(T)
  advance(700)
  T.settle()
  out.resendIdle = log.slice()
  E.handle.drop()

  // 다시 보냄 — 기다리는 동안 칸을 고쳐 op 가 묶음 타이머에 있다. 떠나기 신호에 곧바로
  // 보내고, 그 ack 가 오고 조용함이 찬 뒤에 다시 보낸다.
  log = []
  T = strip(log, 1000)
  E = editor(log)
  lose(T)
  E.queued = 1
  advance(1700)
  T.settle()
  out.resendHeld = [log.slice(), T.S.hold !== null]
  scopeRun(T, E, 1720, 1860)
  advance(2400)
  out.resendAfter = log.slice()
  E.handle.drop()

  // 줄 선 누름 — b 로 옮기는 동안 c 를 눌렀다. b 화면의 탭 줄이 오고 그 회차가 끝났을 때
  // 묶어 둔 op 가 있으면 떠나기 신호 · 붙들기를 지난다.
  log = []
  T = strip(log, 3000)
  E = editor(log)
  sentSelect(T.S.queue, 'b', 'a', 3000, { path: '/list', leave: '' })
  pressSelect(T.S.queue, 'c', 'a', 3050, 10000)
  T.S.data = { active: 'b', leave: '' }
  E.queued = 1
  advance(3400)
  T.settle()
  out.queuedHeld = log.slice()
  scopeRun(T, E, 3420, 3560)
  advance(4100)
  out.queuedAfter = log.slice()
  E.handle.drop()

  // 다시 보냄 — 편집표(glide) 입력이 앞 고르기를 보낸 뒤면 붙들고(명부 밖이라 0.4초), 그 전
  // 입력(앞 누름의 붙들기가 이미 기다림)이면 곧바로 보낸다.
  log = []
  T = strip(log, 6000)
  E = editor(log)
  lose(T)
  T.S.editAt = 6300
  advance(6700)
  T.settle()
  advance(7300)
  out.glideAfter = log.slice()
  E.handle.drop()
  log = []
  T = strip(log, 8000)
  E = editor(log)
  T.S.editAt = 7900
  lose(T)
  advance(8700)
  T.settle()
  out.glideBefore = log.slice()
  E.handle.drop()
  process.stdout.write(JSON.stringify(out))
})()
"""


def test_queued_and_resent_selects_flush_editors_and_wait_for_their_ack() -> None:
    """기다리던 누름(옮기는 동안 누른 탭)과 서버에 닿지 않아 다시 보내는 고르기도 화면을
    떠난다 — 누르는 자리처럼 떠나기 신호를 쏘고, 묶어 둔 op 가 있는 편집기는 그 자리에서 보내며
    ack 가 오고 조용함(`HOLD_QUIET_MS`)이 찬 뒤에 보낸다. 신호 없이 보내면 그 사이 칸을 고친 op 가
    묶음 타이머에 남은 채 화면이 옮겨져 부품이 내려가며 사라진다. 보낼 것이 없으면 곧바로 보내고,
    다시 보낸 고르기는 앞서 물어 지나온 떠나기를 그대로 들고 간다. 명부 밖 편집표(glide) 입력은 앞
    고르기를 보낸 뒤의 것만 붙든다."""
    names = (
        "BUSY_MS",
        "SETTLE_POLL_MS",
        "HOLD_MS",
        "HOLD_QUIET_MS",
        "EDIT_MS",
        "APP_ROOT",
        "LOST_QUIET_MS",
        "LOST_IDLE_MS",
        "MOVED_GRACE_MS",
    )
    lines = [re.search(rf"^const {name} = .+$", JS, re.M) for name in names]
    constants = "\n".join(line.group(0) for line in lines if line is not None)
    assert len(constants.splitlines()) == len(lines)
    start = JS.index("  function settle() {")
    end = JS.index("  window.__capaLeaveGate = gate")
    runner = _QUEUED_LEAVE_RUNNER % {"constants": constants, "slice": JS[start:end]}

    out = _node(runner)

    assert out["resendIdle"] == ["tab:b@700:again"]
    assert out["resendHeld"] == [["flush"], True]
    assert out["resendAfter"] == ["flush", "tab:b@1200:again"]
    assert out["queuedHeld"] == ["flush"]
    assert out["queuedAfter"] == ["flush", "tab:c@900"]
    assert out["glideAfter"] == ["tab:b@1100:again"]
    assert out["glideBefore"] == ["tab:b@700:again"]


def test_a_sidebar_link_asks_the_same_leave_question_once_on_its_replay() -> None:
    """사이드바 화면 링크도 탭 줄과 같은 떠나기 확인(`leave` — 가용설비 현황 작은 편집표 둘의 적용
    안 한 편집 포함)을 묻는다 — 붙든 누름은 막고 다시 누를 때(새 data) 한 번 묻는다. 상한 거름이
    적은 열기 표지는 취소하면 되돌리고, 지금 화면의 링크는 묻지 않는다. 알림 칸 「그 화면으로」 의
    링크 누름도 같은 처리기라 한 번만 묻는다."""
    link = JS[JS.index("S.onLink = (event) => {") :]
    link = link[: link.index("document.addEventListener('click', S.onLink, true)")]
    held = link[link.index("gate.hold(") : link.index("refusal(")]
    assert "leaveOk" not in held, "붙든 누름에서는 묻지 않는다"
    passed = link[link.index("if (!why) {") : link.index("flash('limit', why)")]
    assert "linkPath(href) === linkPath(here.__href)" in passed
    assert "if (!staying && !leaveOk())" in passed
    assert link.index("const before = S.linkFlight") < link.index("refusal(")
    opener = JS[JS.index("S.onOpenPage = (event) => {") :]
    opener = opener[: opener.index("window.addEventListener(OPEN_PAGE_EVENT, S.onOpenPage)")]
    assert "leaveOk" not in opener


_LINK_LEAVE_RUNNER = """
(() => {
  const PAGE_LINK = 'a.page-link'
  let confirms = 0
  let answer = true
  const window = { __capaLeaveGate: null, confirm: () => { confirms += 1; return answer } }
  const links = []
  const document = { querySelectorAll: () => links }
  const S = {
    linkReplay: null, linkOpened: null, linkFlight: null,
    items: new Map([['a', { __href: 'page_a' }]]), data: { active: 'a', leave: '' },
  }
  const leaveOk = () => !S.data.leave || window.confirm('?')
  const flashes = []
  const flash = (kind) => flashes.push(kind)
  let refused = ''
  // 상한 거름 대역 — 진짜처럼 지나 보내는 누름의 열기 표지를 적는다.
  const refusal = (href) => {
    if (!refused) S.linkFlight = { href }
    return refused
  }
  %(link_path)s
  %(slice)s
  const press = (href) => {
    const event = {
      button: 0, defaultPrevented: false, prevented: false,
      target: { closest: () => ({ getAttribute: () => href, target: '' }) },
      preventDefault() { this.prevented = true },
      stopPropagation() {},
    }
    S.onLink(event)
    return event.prevented
  }
  const reset = (leave) => {
    confirms = 0
    answer = true
    refused = ''
    S.linkFlight = null
    S.linkReplay = null
    S.data = { active: 'a', leave }
    window.__capaLeaveGate = null
  }
  const out = {}
  reset('')
  out.clean = [press('page_b'), confirms]
  reset('비가동 일정')
  answer = false
  out.cancel = [press('page_b'), confirms, S.linkFlight]
  reset('비가동 일정')
  out.accept = [press('page_b'), confirms, S.linkFlight && S.linkFlight.href]
  reset('비가동 일정')
  out.samePage = [press('page_a'), confirms]
  reset('비가동 일정')
  refused = '상한'
  out.limit = [press('page_b'), confirms, flashes.slice()]
  // 붙든 누름 — 막고 묻지 않는다. 다시 누를 때(같은 링크) 한 번 묻는다.
  reset('비가동 일정')
  let held = null
  window.__capaLeaveGate = { hold: (fn) => { held = fn; return true } }
  links.push({ getAttribute: () => 'page_b', click: () => press('page_b') })
  out.held = [press('page_b'), confirms]
  held()
  out.replayed = [confirms, S.linkReplay]
  process.stdout.write(JSON.stringify(out))
})()
"""


def test_a_sidebar_link_leave_question_runs_once_and_restores_the_open_mark_on_cancel() -> None:
    """사이드바 화면 링크 처리기(`S.onLink`)를 탭 줄 JS 그대로 node 에서 돌린다 — 적용 안 한 편집이
    없으면 묻지 않고, 있으면 다른 화면 링크에서 한 번 묻는다. 취소하면 누름을 막고 상한 거름의 열기
    표지를 되돌린다. 지금 화면의 링크 · 상한에 걸린 링크는 묻지 않는다. 붙든 누름은 묻지 않고 다시
    누를 때 한 번 묻는다."""
    link_path = re.search(r"^function linkPath\(href\) \{\n.*?\n\}\n", JS, re.M | re.S)
    assert link_path is not None
    start = JS.index("    const replayLink = (href, opened) => {")
    end = JS.index("    document.addEventListener('click', S.onLink, true)")
    runner = _LINK_LEAVE_RUNNER % {"link_path": link_path.group(0), "slice": JS[start:end]}

    out = _node(runner, prelude="")

    assert out["clean"] == [False, 0]
    assert out["cancel"] == [True, 1, None]
    assert out["accept"] == [False, 1, "page_b"]
    assert out["samePage"] == [False, 0]
    assert out["limit"] == [True, 0, ["limit"]]
    assert out["held"] == [True, 0]
    assert out["replayed"] == [1, None]
