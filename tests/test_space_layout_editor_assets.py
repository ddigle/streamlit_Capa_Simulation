# Purpose: Space 배치 편집기 자산(HTML·CSS·JS)의 뷰어 크기·서랍·단추·층 블록 계약을 글자로 검사한다.

"""AppTest 는 편집기 JS 를 돌리지 못한다. 그래서 크기 바꾸기가 재실행을 일으키지 않는다는
것, 높이 손잡이·서랍 자리, 단추 결처럼 자산 글자로 드러나는 약속을 여기서 붙잡는다. 실제 동작은
브라우저로 본다.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from test_space_module_group import _js_decl, _node

from capa_simulation.components import space_layout_editor
from capa_simulation.components.page_guide import load_guide
from capa_simulation.design import tokens
from capa_simulation.services.equipment_contract import (
    EQUIPMENT_STATUSES,
    STATUS_EXIT_PLANNED,
    STATUS_STOP_PLANNED,
    STATUS_STOPPED,
)

ASSETS = space_layout_editor._ASSETS
HTML = (ASSETS / "editor.html").read_text(encoding="utf-8")
CSS = (ASSETS / "editor.css").read_text(encoding="utf-8")
JS = (ASSETS / "editor.js").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    """`selector {` 로 시작하는 첫 규칙의 본문."""
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    assert match, f"{selector} 규칙이 없습니다."
    return match.group(1)


def test_placeholders_use_the_muted_ink_of_the_theme() -> None:
    """미배치 호기 찾기·새 호기 설비명 칸의 자리표시 글이 브라우저 기본(#757575)이면 어두운 테마
    바탕에서 4.5:1 에 못 미친다(설비 마스터 표와 같은 꼴, 2026-10-26 E2E). TEXT_MUTED 로 그린다."""
    rule = re.search(r"\.sle input::placeholder\s*\{(?P<body>[^}]*)\}", CSS)
    assert rule, "editor.css 에 자리표시 규칙이 없다"
    assert "color: var(--sle-muted)" in rule.group("body") and "opacity: 1" in rule.group("body")


def test_every_css_variable_comes_from_the_palette() -> None:
    """색은 등록 CSS 가 아니라 회차마다 `data.palette` 로 온다.

    CSS 가 쓰는 `--sle-*` 는 모두 그 안에 있어야 한다."""
    used = set(re.findall(r"var\(--sle-([a-z-]+)", CSS))

    assert used <= set(space_layout_editor._palette()), used - set(space_layout_editor._palette())


def test_the_stage_fills_the_column_and_the_svg_fills_the_stage() -> None:
    """옛 78vh 상한(SVG max-width)은 없다. 무대가 높이를 갖고 SVG 는 무대를 100%×100% 채운다."""
    assert "78vh" not in JS and "maxWidth" not in JS
    canvas = _rule(".sle-canvas")
    assert "width: 100%" in canvas and "height: 100%" in canvas
    assert "height:" in _rule(".sle-stage")


def test_the_height_handle_is_a_horizontal_separator_under_the_stage() -> None:
    stage = HTML.index('<div class="sle-stage">')
    handle = HTML.index('class="sle-resize"')
    tag = HTML[HTML.rindex("<div", 0, handle) : HTML.index(">", handle)]

    assert stage < handle
    assert 'role="separator"' in tag and 'aria-orientation="horizontal"' in tag
    assert 'tabindex="0"' in tag


def test_resizing_stays_in_the_browser() -> None:
    """크기는 파이썬으로 보내지 않는다(보내면 페이지 전체가 다시 돈다). 보내는 것은 `적용` 과 FAB 층
    블록의 `열기`·FAB 도구 줄 「설비 찾기」 에서 고른 설비(`find`)·층 상세 뷰어에서 누른
    호기(`pick`)·「설비 찾기」 로 맞출 호기가 그 날 숨음(`focusHidden`)·배치 편집 「호기 정보」
    창 칸 판정 요청(`sheetCheck`, 트리거)·레이아웃 인쇄가 빼고 찍은 설비명 · 실패(`printNote`,
    트리거 — 알릴 것이 있을 때만), 그리고 기준일 `asOf`(상태 — 페이더를 놓을 때·FAB 「오늘로」)
    뿐이다. 적용 전 상태 `edits` 와 층 보기에서 고른 호기 `chosen` 은 React 판 저장 줄 깃발을 켠
    판만 보낸다(지금 앱 부품은 깃발이 없어 보내지 않는다 — `test_space_editor_reform_js`). 개선 지도
    섬(data `improve`)의 넣는 자리 · 누른 핀 · 누른 도면 밖 표지 · 넣기 취소(`improvePoint` ·
    `improvePin` · `improveOff` · `improveCancel`, 트리거)는 그 칸이 있을 때만 보낸다
    (`test_space_improve_hooks_js`)."""
    assert sorted(re.findall(r"setStateValue\('([A-Za-z]+)'", JS)) == [
        "asOf",
        "asOf",
        "chosen",
        "edits",
    ]
    assert JS.count("setStateValue(") == 4
    assert sorted(re.findall(r"setTriggerValue\('([A-Za-z]+)'", JS)) == [
        "apply",
        "find",
        "focusHidden",
        "improveCancel",
        "improveOff",
        "improvePin",
        "improvePoint",
        "navigate",
        "pick",
        "printNote",
        "sheetCheck",
    ]
    # 무대 관찰자는 한 번만 만들고, 실행마다 새로 정의되는 S.onResize 를 부른다. 둘째 관찰자는
    # 스크롤 고정 중 본문 내용 상자를 본다(켤 때 만들고 끌 때 끊는다). 내릴 때 둘 다 끊는다.
    assert JS.count("new ResizeObserver(") == 2
    assert "if (!S.ro &&" in JS and "S.onResize = " in JS
    assert "S.ro.disconnect()" in JS
    assert "S.mainRo = new ResizeObserver(" in JS and JS.count("S.mainRo.disconnect()") == 2


def test_a_plain_wheel_scrolls_the_page_even_when_zoomed() -> None:
    """휠은 Ctrl/Cmd 와 함께일 때만 확대이고, 맨 휠은 확대 중에도 도면을 옮기지 않는다.

    확대한 도면이 먼저 굴러가다 끝에 닿아야 페이지가 굴러가면 도면 위아래 단추로 가는 스크롤이
    꼬였다(2026-10-10 사용자 요청). 맨 휠이 도면을 옮기는 것은 편집기에서 호기·요소를 끌어 옮기거나
    크기를 바꾸는 동안뿐이다. 예외는 화면 고정(도구 줄 「화면 고정」 — 2026-11-03 사용자 요청)이다 —
    페이지가 굴러가지 않으니 맨 휠이 도면을 옮기고 늘 막는다."""
    assert JS.count("onwheel") == 1
    start = JS.index("svg.onwheel = (event) => {")
    body = JS[start : JS.index("\n  }\n", start)]
    zoom = body.index("if (event.ctrlKey || event.metaKey) {")
    lock = body.index("if (S.lock) {")
    guard = body.index(
        "const placing = S.drag && (S.drag.mode === 'move' || S.drag.mode === 'resize' "
        "|| S.drag.mode === 'range')"
    )
    pan = body.index("panBy(", guard)

    assert zoom < lock < guard < pan
    locked = body[lock:guard]
    assert "event.preventDefault()" in locked and "panBy(" in locked and "return" in locked
    assert "if (!placing || S.view.z <= 1) return" in body[guard:pan]
    assert body.count("panBy(") == 2


def test_every_browser_storage_access_is_guarded() -> None:
    """사생활 창·막힌 저장소에서는 localStorage 가 던진다. 모든 접근이 try 안이다."""
    lines = JS.splitlines()
    uses = [n for n, line in enumerate(lines) if "localStorage." in line]

    assert uses
    for n in uses:
        assert any(line.strip() == "try {" for line in lines[max(0, n - 3) : n]), lines[n]


def test_the_tray_is_a_right_panel_beside_the_stage() -> None:
    """편집 모드의 미배치 칸은 무대 **오른쪽 옆** 칸이다(2026-11-03 사용자 요청 — 겹쳐 열린 서랍이
    오른쪽 248px 도면을 가렸다). 왼쪽 도구 칸 · 칸막이 · 무대 · 칸막이 · 미배치 칸이 한 가로
    칸(grid)이고 칸마다 자리를 박아 숨은 칸이 있어도 밀리지 않는다. 좁은 편집기(900px 아래)에서만 두
    칸이 무대 위 겹침 서랍이다."""
    body = HTML.index('<div class="sle-body">')
    left = HTML.index('<aside class="sle-side is-left"')
    split_left = HTML.index('class="sle-split is-left"')
    stage = HTML.index('<div class="sle-stage">')
    split_right = HTML.index('class="sle-split is-right')
    right = HTML.index('<aside class="sle-side is-right')
    tray = HTML.index('class="sle-side-box sle-tray"')
    handle = HTML.index('class="sle-resize"')

    assert body < left < split_left < stage < split_right < right < tray < handle
    assert 'aria-expanded="false"' in HTML[right:tray]
    assert "display: grid" in _rule(".sle-body")
    for selector, column in (
        (".sle-side.is-left", 1),
        (".sle-split.is-left", 2),
        (".sle-split.is-right", 4),
        (".sle-side.is-right", 5),
    ):
        assert f"grid-column: {column}" in _rule(selector), selector
    assert "grid-column: 3" in _rule(".sle-stage")
    # 칸 상자는 칸을 채우고(내용 높이가 줄 높이를 늘리지 않게) 머리 아래가 굴러간다.
    assert "position: absolute" in _rule(".sle-side-box") and "inset: 0" in _rule(".sle-side-box")
    assert "overscroll-behavior: contain" in _rule(".sle-side-scroll, .sle-tray-scroll")
    narrow = _rule(".sle.is-narrow .sle-body > .sle-side")
    assert "position: absolute" in narrow and "var(--side-panel-w" in narrow


def test_buttons_follow_the_app_button_grain() -> None:
    """앱 단추와 같은 결 — 모서리 8px · 굵기 600 · 테두리 BORDER · 글자 TEXT · 도구 줄 높이."""
    button = _rule(".sle button:where(:not(.capa-date-root button))")

    assert "border-radius: 8px" in button
    assert "font-weight: 600" in button
    assert "var(--sle-border)" in button and "var(--sle-ui-text)" in button
    height = re.search(r"(?<![-\w])height: (\d+)px", button)
    assert height and 26 <= int(height.group(1)) <= 28
    # 도구 줄은 한 줄·고정 높이다(고를 때 도면이 튀지 않게).
    toolbar = _rule(".sle-toolbar")
    assert "flex-wrap: nowrap" in toolbar and re.search(r"(?<![-\w])height: \d+px", toolbar)
    # 좁은 열에서 도구 줄이 옆으로 밀려도 편집을 보내는 `적용` 은 오른쪽 끝에 붙어 보인다.
    apply = _rule(".sle-apply-host")
    assert "position: sticky" in apply and "right: 0" in apply


def test_the_inspector_lives_in_the_left_panel_and_hides_unused_fields() -> None:
    """선택 칸은 왼쪽 도구 칸 「선택」 묶음이다(2026-11-03 사용자 요청). 옛 자리는 도면 **위**라
    칸이 생기고 사라질 때 도면이 튀어 숨긴 칸도 자리를 남겼다(visibility) — 옆 칸에서는 도면이
    움직이지 않으므로 자리 없이 숨긴다(display none). 번갈아 보이는 칸은 한 칸(`.sle-inspector-ext`)
    안 차례다."""
    left = HTML.index('<aside class="sle-side is-left"')
    stage = HTML.index('<div class="sle-stage">')
    ext = HTML.index('class="sle-inspector-ext"')
    assert left < HTML.index('data-sec="inspector"') < ext < stage
    assert ext < HTML.index('class="sle-field sle-sendto"') < HTML.index('class="sle-markprops"')
    hidden = _rule(
        ".sle-markprops[hidden], .sle-sendto[hidden], .sle-zone-only[hidden], "
        ".sle-mark-rotate[hidden], .sle-module-tile[hidden],\n.sle-group-name[hidden], "
        ".sle-block-props[hidden]"
    )
    sendto = HTML[HTML.index('class="sle-field sle-sendto"') : HTML.index('class="sle-markprops"')]
    assert 'class="sle-module-tile" hidden' in sendto
    assert "display: none" in hidden and "visibility: hidden" not in hidden
    # 이름 줄은 칸 폭 안에서 줄을 바꾼다(긴 모듈 묶음 안내도 다 읽힌다).
    assert "overflow-wrap: anywhere" in _rule(".sle-inspector-title")
    # Guide 가 선택 칸을 「아래」 라고 부르지 않는다(리뷰 rules-3).
    guide = (ASSETS.parents[1] / "guides" / "space_status.md").read_text(encoding="utf-8")
    assert "아래 선택 칸" not in JS and "아래 선택 칸" not in guide
    assert "층 블록의 연결 층·색·`열기`" in guide or "왼쪽 칸 「선택」 에 `연결`" in guide


def test_the_inspector_stacks_its_fields_inside_the_panel_width() -> None:
    """390px 창에서 층 보내기 칸이 한 줄로 553px 을 차지해 선택 칸 밖으로 넘치고 본문이 596px 로
    넓어졌던 일 (2026-10-26 E2E)이 다시 없게 — 왼쪽 칸 안 칸들은 세로로 쌓이고(이름표 | 칸 두 열)
    글·고르기 칸은 칸 폭을 채운다(넘치지 않는다)."""
    stacked = _rule(
        ".sle-inspector-ext, .sle-markprops, .sle-markprops-kind, .sle-zone-props, "
        ".sle-block-props, .sle-sendto"
    )
    assert "flex-direction: column" in stacked and "min-width: 0" in stacked
    fill = _rule('.sle-inspector-ext input[type="text"], .sle-inspector-ext select')
    assert "width: 100%" in fill and "min-width: 0" in fill
    assert "repeat(2, minmax(0, 1fr))" in _rule(".sle-fields")


def test_only_a_floor_block_in_the_fab_viewer_opens_a_floor() -> None:
    """누르면 열리는 것은 보기 전용 FAB 의 층 블록뿐이다. 끌었으면 열지 않고, 키보드(Enter·
    Space)로도 연다. 영역·글자는 꾸밈이라 눌림을 받지 않는다. 층 블록은 FAB 범위에서만 그린다."""
    assert JS.count("setTriggerValue('navigate'") == 1
    assert (
        "Boolean(VIEW && FAB && item && item.kind === 'block' && item.link && !blockOff(item))"
        in JS
    )
    assert "if (!drag.travelled) openFloor(item)" in JS
    assert "(event.key === 'Enter' || event.key === ' ')" in JS
    assert "group.setAttribute('tabindex', '0')" in JS
    assert "const drawable = (kind) => Boolean(MARK_KINDS[kind]) && (kind !== 'block' || FAB)" in JS
    assert "pointer-events: none !important" in _rule(
        ".sle.is-view.is-fab .sle-mark:not(.mark-block), "
        ".sle.is-view.is-fab .sle-mark:not(.mark-block) *"
    )
    # 블록 대수는 epoch 밖의 `data.linkStats` 로 온다(같은 epoch 회차에도 글자를 다시 쓴다).
    assert "const LINK_STATS = data.linkStats || {}" in JS


def test_the_fab_editor_shows_only_fab_tools() -> None:
    """FAB 편집(`scope="fab"`)에는 호기가 없다 — 트레이 서랍·반입구·문·기둥·설비 금지가 숨고,
    층 블록 넣기와 블록 속성(연결 층·색·[열기])은 FAB 에만 선다."""
    rule = _rule(".sle.is-fab .sle-floor-only, .sle:not(.is-fab) .sle-fab-only")
    assert "display: none !important" in rule
    for kind in ("shutter", "door", "column"):
        assert f'class="sle-floor-only" data-kind="{kind}"' in HTML
    assert 'class="sle-fab-only" data-kind="block"' in HTML
    assert '<aside class="sle-side is-right sle-edit-only sle-floor-only"' in HTML
    assert 'class="sle-split is-right sle-edit-only sle-floor-only"' in HTML
    props = HTML[HTML.index('class="sle-block-props') :]
    assert props.index('class="sle-block-link"') < props.index('class="sle-block-open"')
    assert HTML.index('class="sle-markprops-kind"') < HTML.index('class="sle-block-props')


def test_the_inspector_open_is_locked_while_fab_edits_are_unapplied() -> None:
    """[열기] 는 적용하지 않은 FAB 편집이 있으면 잠긴다(열면 편집기가 내려가 그 편집이 사라진다).
    여는 길은 보기 전용 블록과 같은 `openFloor` 하나다 — `navigate` 를 보내는 자리는 하나뿐이다."""
    assert "blockOpen.disabled = pending || !mark.link" in JS
    assert "function hasPendingEdits()" in JS and "markChangeCount() > 0 || canvasChanged()" in JS
    assert "blockOpen.onclick = () => openFloor(selectedMark(), true)" in JS
    assert "(fromInspector && opensFromInspector(item))" in JS
    assert "!VIEW && FAB && item && item.kind === 'block' && item.link && !hasPendingEdits()" in JS


def test_an_inactive_floor_block_is_grey_hatched_and_never_opens() -> None:
    """비활성 층을 가리키는 블록은 회색 면 + 영역 빗금 + 흐린 사유 글자로 그리고, 보기에서 눌러도·
    Enter 로도 열리지 않으며 고르지도 않는다(강조 테두리가 서지 않는다). 편집에서는 그대로 옮기고
    [열기] 만 꺼진다. 사유는 연결 층의 `linkStats.inactive` 에서 온다(줄임·글자 그대로는 아래 node
    시험)."""
    assert "LINK_STATS[item.link].inactive" in JS
    # 사유 줄이 대수 줄을 대신한다(풍선에는 대수가 남고 「누르면 열기」 는 없다).
    assert (
        "if (blockOff(item)) return { main: [String(blockHead(item)), "
        "clipOff(blockOff(item))], short: '' }"
    ) in JS
    assert (
        "[blockHead(item), '비활성', blockOff(item), stats.placed, stats.unplaced, stats.layout]"
        in JS
    )
    # 면·빗금·글자: 인라인 고른 색과 「글자 색」 을 달지 않는다(인라인이 CSS 를 이긴다).
    draw = JS[JS.index("} else if (item.kind === 'block') {") : JS.index("function appendHandles(")]
    assert "group.classList.toggle('is-inactive', Boolean(off))" in draw
    assert "item.color && markColors[item.color] && !off" in draw
    assert "class: 'sle-block-hatch'" in draw and "fill: 'url(#sle-hatch)'" in draw
    assert "const ink = blockOff(item) ? '' : fontInk(item)" in JS
    # 보기 FAB 에서 비활성이면 Tab 이 건너뛴다(초점·역할을 걷는다).
    assert "group.removeAttribute('tabindex')" in draw
    # 보기 누름: 블록 위인지는 종류로 정해 비활성 블록을 고르지 않는다 — 열지 말지는 `openFloor` 가
    # 거른다.
    assert "S.lastViewOnBlock = Boolean(FAB && item && item.kind === 'block')" in JS
    assert "S.lastViewOnBlock = opensFloor(item)" not in JS
    # 편집 [열기] 잠금과 선택 칸 경로.
    assert "blockOpen.disabled = pending || !mark.link || Boolean(blockOff(mark))" in JS
    assert "item.link && !hasPendingEdits() && !blockOff(item)" in JS
    # 올리면 선택 줄에 어디서 여는지 알린다.
    hint = JS[JS.index("S.showBlockHint = (group) => {") : JS.index("const opensFromInspector")]
    assert hint.index("blockOff(item)") < hint.index("if (!opensFloor(item))")
    assert "「비활성 층」에서 엽니다" in hint
    # CSS: 회색 면이 고른 색을 이기고, 사유 글자는 muted, 보기에서는 손가락·강조 테두리가 없다.
    assert "fill: var(--sle-block-off) !important" in _rule(
        ".mark-block.is-inactive .sle-block-fill"
    )
    assert "fill: var(--sle-muted)" in _rule(".mark-block.is-inactive .sle-mark-text")
    assert "cursor: default" in _rule(".sle.is-view.is-fab .mark-block.is-inactive")
    assert "stroke: var(--sle-muted)" in _rule(
        ".sle.is-view.is-fab .mark-block.is-inactive:hover .sle-block-border"
    )


_OFF_DECLS = (
    "const blockHead = ",
    "const blockOff = ",
    "const BLOCK_OFF_CHARS = ",
    "const clipOff = ",
    "const blockLines = ",
    "const opensFloor = ",
    "const blockTip = ",
)
_OFF_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const VIEW = true
const FAB = true
const LINK_STATS = input.stats
%s
const out = {}
for (const item of input.items) {
  const { main, short } = blockLines(item)
  out[item.link] = { lines: main, short, tip: blockTip(item), opens: opensFloor(item) }
}
process.stdout.write(JSON.stringify(out))
"""


def test_an_inactive_block_shortens_a_long_reason_and_the_tip_keeps_it_whole() -> None:
    """사유는 직접 적는 글이다(2026-10-26 결정 — 20자까지). 블록 안 줄은 8글자까지이고 넘으면
    7글자 + 「…」(코드 포인트로 센다 — 이모지 반쪽이 남지 않는다), 풍선에는 다 보인다. 마크다운·
    HTML 글자도 글자 그대로 싣는다(node 로 선언을 그대로 돌린다)."""
    reasons = {
        "C1 1F": "생산라인 아님",
        "C1 2F": "생산라인 아님(사무·창고 등)",
        "C1 3F": "12345678",
        "C1 4F": "123456789",
        "C1 5F": "\U0001f600" * 9,
        "C1 6F": "<b>x</b> & ~y~ *z*",
        "C2 1F": "창고 임시보 관리구역",
    }
    stats = {
        link: {"placed": "배치 3대", "unplaced": "미배치 1대", "inactive": reason}
        for link, reason in reasons.items()
    }
    stats["C2 2F"] = {"placed": "배치 2대", "occupancy": "점유율 1.0%"}
    items = [{"kind": "block", "link": link, "label": ""} for link in stats]
    decls = "\n".join(_js_decl(head) for head in _OFF_DECLS)
    out = _node(_OFF_RUNNER % decls, {"stats": stats, "items": items})

    shown = {link: out[link]["lines"] for link in reasons}
    assert shown == {
        "C1 1F": ["C1 1F", "생산라인 아님"],
        "C1 2F": ["C1 2F", "생산라인 아님…"],
        "C1 3F": ["C1 3F", "12345678"],
        "C1 4F": ["C1 4F", "1234567…"],
        "C1 5F": ["C1 5F", "\U0001f600" * 7 + "…"],
        "C1 6F": ["C1 6F", "<b>x</b…"],
        # 자른 끝의 빈칸은 뗀다.
        "C2 1F": ["C2 1F", "창고 임시보…"],
    }
    for link, reason in reasons.items():
        assert out[link]["tip"] == f"{link} · 비활성 · {reason} · 배치 3대 · 미배치 1대"
        assert out[link]["opens"] is False
        assert out[link]["short"] == ""
    assert out["C2 2F"] == {
        "lines": ["C2 2F", "배치 2대"],
        "short": "",
        "tip": "C2 2F · 배치 2대 · 점유율 1.0% · 누르면 열기",
        "opens": True,
    }


def test_a_reason_reaches_the_page_only_as_text() -> None:
    """사유 글은 사람이 적은 글이다 — 편집기는 HTML 로 읽는 길이 아예 없고(`innerHTML` 류 없음),
    블록 글자·풍선·선택 줄은 `textContent`·`title` 로만 싣는다."""
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert sink not in JS
    assert "node.textContent = value" in JS
    draw = JS[JS.index("const tip = group.querySelector('title')") :]
    assert "if (tip) tip.textContent = words" in draw
    hint = JS[JS.index("S.showBlockHint = (group) => {") : JS.index("const opensFromInspector")]
    assert "pickBox.textContent = `${item.link} · 비활성(${blockOff(item)})" in hint


def test_an_inactive_floor_block_keeps_a_dark_dashed_frame_and_a_mark_when_narrow() -> None:
    """390px FAB 에서 작은 비활성 블록은 사유 줄이 빠지고 빗금이 흐려 사용 층과 거의 갈리지 않았다
    (E2E r1). 테는 흐린 글자색의 굵은 점선(화면 px)이고, 사유 줄이 빠질 만큼 작으면 이름 앞에 「⊘」
    가 남는다(`blockTextLayout` 의 `off` — node 시험은 `test_space_block_text_js.py`)."""
    border = _rule(".mark-block.is-inactive .sle-block-border")
    assert "stroke: var(--sle-muted)" in border
    assert "stroke-dasharray" in border and "stroke-width: 2" in border
    # 자동 글자의 화면 상한(13px)은 배율 글자 배율을 따른다(`// <text-scale>`).
    assert (
        "blockTextLayout(main, short, Boolean(off), lw, lh, upp, emWidth, 13 * ts, Boolean(LIVE))"
        in JS
    )


def test_a_selected_inactive_block_keeps_the_accent_frame_in_the_fab_editor() -> None:
    """FAB 편집기에서는 비활성 블록도 고르고 묶는다. 점선 테 규칙은 고름 테(`.is-selected`·
    `.is-grouped`)와 같은 무게라 뒤에 오면 고른 블록의 강조색 테를 덮는다 — 비활성 블록의 고름 테
    규칙이 점선 테보다 무겁고 뒤에 있어야 한다."""
    selector = (
        ".mark-block.is-inactive.is-selected .sle-block-border, "
        ".mark-block.is-inactive.is-grouped .sle-block-border"
    )
    picked = _rule(selector)
    assert "stroke: var(--sle-accent)" in picked and "stroke-width: 3" in picked
    assert CSS.index(".mark-block.is-inactive .sle-block-border {") < CSS.index(selector)
    assert CSS.index(".mark-block.is-selected .sle-block-border") < CSS.index(selector)


def test_a_narrow_floor_viewer_moves_its_summary_to_a_second_line() -> None:
    """390px 층 상세에서 확대 묶음 뒤 「배치 n대 · 미배치 · 점유율」 이 도구 줄 밖으로 밀려 보이지
    않았다(E2E r1). 층 보기 도구 줄은 「레이아웃 인쇄」 를 아이콘만으로 접은 다음(①, 단추 하나가
    늘어 둘째 줄로 가는 창 폭이 넓어지지 않게 — 낭독기용 글은 남김) ⑥(둘째 줄)이고, 둘째 줄의
    요약은 말줄임 대신 줄을 바꾼다(FAB 도 같다)."""
    fit = _between(
        "function fitToolbar() {",
        "// ---------------------------------------------------------------- 높이 손잡이",
    )
    assert "const VIEW_FIT_STEPS = ['is-vfit1', 'is-fit6']" in JS
    assert "const steps = !VIEW ? EDIT_FIT_STEPS : FAB ? FIT_STEPS : FLOOR_FIND ? " in fit
    assert "FIND_FIT_STEPS : VIEW_FIT_STEPS\n" in fit
    folded = _rule(".sle-toolbar.is-vfit1 .sle-print-toggle-word")
    assert "display: none" not in folded and "clip-path: inset(50%)" in folded
    assert 'class="sle-print-toggle-word">레이아웃 인쇄</span>' in HTML
    summary = _rule(".sle-toolbar.is-fit6 .sle-summary")
    assert "white-space: normal" in summary and "overflow: visible" in summary


def test_a_dropped_unit_keeps_the_drawer_open_and_is_revealed() -> None:
    """놓아도 칸은 열어 둔다(이어서 놓는다). 넓은 화면의 오른쪽 칸은 도면을 덮지 않아 서랍
    몫(`trayReserve`)· 꺼내 보이기(`revealFromTray`)가 없고, 좁은 화면 겹침 서랍에서만 놓은 호기가
    서랍 아래면 화면을 옮겨 보이고 서랍이 열려 있는 동안만 서랍 폭만큼 더 옮길 수 있다 — 접으면
    제자리로 돌아온다."""
    place = JS[JS.index("function placeFromTray(") : JS.index("function addMark(")]
    assert "setDrawer(false)" not in place
    assert "revealFromTray(shown)" in place
    reserve = JS[JS.index("function trayReserve()") : JS.index("function clampView(")]
    assert "!host.classList.contains('is-narrow')" in reserve
    reveal = JS[JS.index("function revealFromTray(") : JS.index("function clearSelection(")]
    assert "!host.classList.contains('is-narrow')" in reveal
    clamp = JS[JS.index("function clampView(") : JS.index("function applyView(")]
    assert "trayReserve()" in clamp and "center + reserve" in clamp
    opened = JS[JS.index("function setPanelOpen(") : JS.index("function layoutPanels(")]
    assert "applyView(" in opened
    assert "서랍이 접힙니다" not in HTML


def test_every_mark_takes_a_font_size_and_colour_from_the_inspector() -> None:
    """글자 크기·색 두 칸은 도면 요소 속성(`.sle-markprops`) 안이다 — 숨을 때도 자리를 지켜 선택 칸
    크기가 그대로다. 색은 팔레트의 `mark-text-<키>` 로 와 테마를 따라간다."""
    from capa_simulation.services.floor_layout_mark import MARK_COLOR_KEYS, MARK_FONT_SIZES

    props = HTML[HTML.index('class="sle-markprops"') : HTML.index('class="sle-markprops-kind"')]
    assert 'class="sle-mark-font-size"' in props and 'class="sle-mark-font-color"' in props
    palette = space_layout_editor._palette()
    assert {f"mark-text-{key}" for key in MARK_COLOR_KEYS} <= set(palette)
    assert "`var(--sle-mark-text-${item.fontColor})`" in JS
    assert list(MARK_FONT_SIZES) == [9, 11, 13, 16, 20, 24]
    # 손대지 않은 요소가 바뀐 것으로 보이지 않게 원본 비교와 보내는 값이 두 칸을 함께 본다.
    assert "(o.fontSize ?? null) !== (item.fontSize ?? null)" in JS
    assert "fontSize: m.fontSize ?? null, fontColor: m.fontColor || ''" in JS
    assert "fontSize: fontSizeOf(raw.fontSize), fontColor: String(raw.fontColor || '')" in JS


def test_a_tinted_floor_block_is_painted_opaque_from_the_palette() -> None:
    """색을 고른 FAB 층 블록 면은 불투명이다(2026-10-07 사용자 결정 — 뒤가 비치지 않는다).

    색은 파이썬이 캔버스 위에 미리 섞어 팔레트의 `block-tint-<키>` 로 보낸다 — JS 에 색을 적지 않고,
    CSS `color-mix()` 나 `fill-opacity` 로 브라우저에 맡기지 않는다. 블록 글자는 `SURFACE` 테두리를
    두른다(글자 색이 색 블록과 바로 맞닿지 않게)."""
    from capa_simulation.services.floor_layout_mark import MARK_COLOR_KEYS

    palette = space_layout_editor._palette()
    assert {f"block-tint-{key}" for key in MARK_COLOR_KEYS} <= set(palette)
    assert "`var(--sle-block-tint-${item.color})`" in JS
    assert "is-tinted" not in JS and "is-tinted" not in CSS
    assert "fill-opacity" not in _rule(".sle-block-fill")
    assert "color-mix" not in CSS and "color-mix" not in JS
    label = _rule(".sle-mark-text")
    assert "paint-order: stroke" in label and "stroke: var(--sle-surface)" in label


def test_a_named_column_writes_its_name_in_the_middle_without_the_cross() -> None:
    """기둥(2026-10-16 사용자 결정): 이름이 있으면 X 두 줄 없이 이름을 기둥 가운데에 돌리지 않고
    쓴다(자동 11px·고른 크기, 넘치면 넘쳐 그린다). 이름이 없으면 지금처럼 X 다."""
    draw = JS[JS.index("function drawMark(") : JS.index("function appendHandles(")]
    column = draw[
        draw.index("} else if (item.kind === 'column') {") : draw.index(
            "} else if (item.kind === 'text') {"
        )
    ]
    assert "if (!item.label) {" in column and column.count("sle-column-cross") == 2
    # 이름은 돌리는 `inner` 밖, 상자 가운데(cx, cy)에 이름표 크기(fs)로 쓴다.
    assert (
        "if (item.kind === 'column' && item.label && caption.shown) "
        "shape.append(text(item.label, cx, cy, fs))" in draw
    )
    # 이름표 크기는 기준 크기(고른 크기, 없으면 LABEL_PX)에 배율 글자 배율을 곱한 것이다
    # (`// <text-scale>`).
    assert "const caption = scaledText(item.fontSize || LABEL_PX, ts)" in draw
    assert "const fs = caption.px * upp" in draw and "const LABEL_PX = 11" in JS
    outside = draw[
        draw.index("// 반입구·문·동선의 이름표는") : draw.index("const tip = group.querySelector")
    ]
    assert "'column'" not in outside


def test_unit_colours_and_boundary_dates_pass_all_three_paths() -> None:
    """호기의 면·글자(`fill`·`ink`)와 경계 날짜는 세 곳을 모두 지나야 도면에 닿는다 — 파이썬
    `_clean_items` 화이트리스트, 첫 회차의 `readUnit`, 같은 epoch 회차의 합치기. 하나라도 빠지면
    체크·기준일을 바꾼 회차에 색이 옛 값으로 남는다. 이름 `group`·`arrived` 는 이미 다른 뜻이다."""
    fields = (
        "fill",
        "ink",
        "storage",
        "realFrom",
        "exitOn",
        "stopOn",
        "delays",
        "offline",
        "flag",
        "layer",
        "dim",
    )
    cleaned = space_layout_editor._clean_items(
        [
            {
                "id": "U1",
                "x": 1,
                "y": 1,
                "w": 2,
                "h": 2,
                "fill": tokens.SPACE_LINE_TYPE_FILLS["PKG"],
                "ink": "red",
                "storage": 1,
                "realFrom": "0000-01-01",
                "exitOn": "2027-01-01",
                "stopOn": "2026/12/01",
                "delays": [["2026-09-01", None], ["bad", "2026-10-01"], "x"],
                "offline": (("2026-10-10", "2026-10-20"),),
                "flag": True,
                "layer": "m",
                "dim": True,
            }
        ]
    )[0]
    assert set(fields) <= set(cleaned)
    assert cleaned["fill"] == tokens.SPACE_LINE_TYPE_FILLS["PKG"] and cleaned["ink"] == ""
    assert cleaned["storage"] is True and cleaned["flag"] is True
    assert (cleaned["realFrom"], cleaned["exitOn"], cleaned["stopOn"]) == (
        "0000-01-01",
        "2027-01-01",
        None,
    )
    assert cleaned["delays"] == [["2026-09-01", None]]
    assert cleaned["offline"] == [["2026-10-10", "2026-10-20"]]
    blank = space_layout_editor._clean_items([{"id": "U2", "x": 1, "y": 1, "w": 2, "h": 2}])[0]
    assert blank["fill"] == "" and blank["realFrom"] is None and blank["delays"] == []
    # 「필요 단축」 칸은 값이 있을 때만 실린다(끈 동안 payload 그대로) — 모르는 구간·참이 아닌 dim
    # 은 버린다.
    assert cleaned["layer"] == "m" and cleaned["dim"] is True
    assert "layer" not in blank and "dim" not in blank
    odd = space_layout_editor._clean_items(
        [{"id": "U3", "x": 1, "y": 1, "w": 2, "h": 2, "layer": "q", "dim": 1}]
    )[0]
    assert "layer" not in odd and "dim" not in odd

    look = JS[JS.index("const unitLook = (raw) => ({") : JS.index("const readUnit = (raw)")]
    for field in fields:
        assert f"{field}: " in look, field
    assert "group" not in look and "arrived" not in look
    read = JS[JS.index("const readUnit = (raw)") : JS.index("const readMark = (raw)")]
    assert "...unitLook(raw)" in read
    merge = JS[JS.index("// 같은 epoch: 기하는") : JS.index("svg.onmousedown")]
    assert "...unitLook(raw)" in merge and "Object.assign(item, next)" in merge
    assert "refreshUnits(touched, previous)" in merge and "repaint()" in merge
    # 받은 값을 견주는 칸에 면·글자·경계 날짜가 다 든다 — 빠지면 그 값만 바뀐 회차를 「그대로」로
    # 본다.
    key = JS[JS.index("const sameLook = (o, n) =>") : JS.index("function refreshUnits(")]
    for field in fields:
        assert f"o.{field}" in key, field
    # 기준일은 epoch 밖의 `asOf` 로 온다 — 새 epoch 는 그대로 쓰고, 같은 epoch 는 `adoptAsOf` 가
    # 가른다.
    assert "S.asOf = AS_OF" in JS and "data.asOf" in JS and "adoptAsOf(AS_OF)" in merge


def test_the_unit_tip_does_not_repeat_what_the_stage_name_says() -> None:
    """풍선·선택 줄은 상태 이름(일정 기준)과 기준일의 판정 글자를 잇는다. 이름이 이미 말하는 뜻은
    거듭 적지 않는다 — 「반출/이설 예정」과 정지만 적힌 「정지 예정」은 도면 이탈 날짜를 이름에
    붙이고, 「정지」·「보관 설비」·「운영 비가동」이면 그 판정 낱말을 뺀다. JS 가 견주는 이름은
    파이썬 상태 이름 목록에 있어야 한다(이름을 바꾸면 여기서 걸린다)."""
    words = JS[JS.index("function unitWords(item) {") : JS.index("const zoneColor")]
    compared = set(re.findall(r"stage [!=]== '([^']+)'", words))
    assert compared == {
        STATUS_EXIT_PLANNED,
        STATUS_STOP_PLANNED,
        STATUS_STOPPED,
        "보관 설비",
        "운영 비가동",
    }
    assert compared <= set(EQUIPMENT_STATUSES)
    assert "!item.stopOn" in words and "${stage} ${item.exitOn}" in words
    tip = JS[JS.index("const unitTip = (item) => {") : JS.index("const sameGeometry")]
    pick = JS[JS.index("function pickText(item) {") : JS.index("function updateStatus()")]
    for line in (tip, pick):
        assert "const { stage, words } = unitWords(item)" in line
        assert "item.stage" not in line
    assert "stateWords" not in JS


def test_the_editor_draws_no_meaning_rings_only_edit_marks() -> None:
    """배치 편집 화면의 테는 선택·묶음·다른 층·겹침 전용이다(2026-10-16 — 표 #15). 의미
    표시(반입 전·반출/이설 예정 테, 빗금, 「!」, 비가동 표식, 겹침 꼭지, 선택 후광)는 보기 화면만
    그린다 — CSS 규칙은 `.sle.is-view` 아래에만, JS 는 보기에서만 부품을 만들고 class 를 단다."""
    for meaning in ("is-pre", "is-exitplan", "is-stopped", "has-flag", "is-offline", "is-gone"):
        rules = [line for line in CSS.splitlines() if f".{meaning}" in line]
        assert rules, meaning
        assert all(".sle.is-view" in line for line in rules), (meaning, rules)
    shown = [
        selector.strip()
        for selectors, body in re.findall(r"([^{}]+)\{([^}]*)\}", CSS)
        if "display: inline" in body
        for selector in selectors.split(",")
    ]
    for part in (
        ".sle-halo",
        ".sle-ring",
        ".sle-ring-out",
        ".sle-hatch",
        ".sle-flag",
        ".sle-corner",
    ):
        found = [selector for selector in shown if selector.endswith(part)]
        assert found and all(selector.startswith(".sle.is-view") for selector in found), part
    edit_rings = [line for line in CSS.splitlines() if "is-selected .sle-rect" in line]
    assert edit_rings and all(line.startswith(".sle:not(.is-view)") for line in edit_rings)
    paint = JS[JS.index("function paintUnit(group, item) {") : JS.index("function buildMark(")]
    first_class = paint.index("group.classList.toggle(")
    assert paint.index("if (!VIEW) return") < first_class
    build = JS[JS.index("function buildGroup(item) {") : JS.index("function paintUnit(")]
    assert "if (VIEW) {" in build and "group.append(rect, label, tip)" in build
    # 보기 화면의 호기 겹침은 테가 아니라 오른쪽 위 꼭지 삼각이다.
    assert ".sle.is-view .sle-unit.is-overlap .sle-corner" in CSS
    assert "polygon" in build and "sle-corner" in build


def test_a_picked_module_bundle_in_the_view_is_one_solid_line_without_module_halos() -> None:
    """층 보기에서 모듈을 누르면 묶음 둘레 실선 하나만 서고 모듈 후광은 없다(2026-11-12 Space 시안
    보드 답 5-1 「view」). 후광을 빼는 판정(`markSelection`)과 실선 상자를 그리는 판정
    (`drawSelectionBox`)은 한 함수 `viewBundled` — 이 층 도면에 그린 모듈 둘 이상(`placedMembers`)
    이다. 숨은 모듈 · 미배치 줄까지 세는 `groupCounts` 는 쓰지 않는다: 줄은 둘인데 도면에 선
    모듈이 하나인 묶음은 낱 호기처럼 후광이다. 편집 화면은 그대로 범위 테두리다."""
    assert (
        "const viewBundled = (m) => VIEW && isUnit(m) && Boolean(m.group)"
        " && placedMembers(m).length >= 2" in JS
    )
    select = _between("function markSelection() {", "const overlaps =")
    assert "const counts = VIEW ? null : groupCounts()" in select
    assert "VIEW ? viewBundled(m) : " in select
    assert "const bundles = new Set(chosen.filter(bundled).map((m) => m.group))" in select
    assert "S.selection.has(id) && !(item && item.group && bundles.has(item.group))" in select
    box = _between("function drawSelectionBox() {", "function proxyHandles(")
    assert "class: chosen.some(viewBundled) ? 'sle-group-box is-bundle' : 'sle-group-box'" in box
    # 실선 2px — 편집 범위 테두리와 같은 굵기, 점선 상자와 같은 여백(GROUP_PAD).
    bundle = _rule(".sle.is-view .sle-group-box.is-bundle")
    assert "stroke-width: 2" in bundle and "stroke-dasharray: none" in bundle
    assert "stroke-dasharray: 5 3" in _rule(".sle-group-box")
    # 후광은 보기의 `is-selected` 에만 선다 — 묶음 모듈은 그 class 를 받지 않는다.
    assert ".sle.is-view .sle-unit.is-selected .sle-halo { display: inline; }" in CSS


def test_a_unit_label_is_fitted_by_its_measured_width() -> None:
    """호기 이름표는 잰 글자 폭으로 상자 폭에 맞춘다. 글자 수 어림(한 글자 0.62em)은 한글·굵은
    대문자를 덜 쳐서 C1 4F 의 「설비호기1」이 상자를 넘어 옆 「SAMPLE1」과 붙어 보였다(2026-10-08).
    재는 굵기는 이름표 CSS 의 굵기와 같아야 한다. 7px 아래 숨김 규칙은 그대로다."""
    position = JS[JS.index("function position(") : JS.index("function drawMark(")]
    assert "labelEm(item.label)" in position
    assert "item.label.length" not in position
    assert "fontSize / upp < UNIT_LABEL_MIN_PX ? 'none' : ''" in position
    assert "const UNIT_LABEL_MIN_PX = 7" in JS
    measure = JS[JS.index("const labelEm = ") : JS.index("const snapshot = ")]
    assert "measureText(text)" in measure and "`600 100px ${" in measure
    assert "font-weight: 600" in _rule(".sle-label")
    # 서체를 받는 중에 잰 값은 기억하지 않는다 — 받기 전 대체 서체의 폭이 굳지 않게.
    assert "document.fonts.status === 'loaded'" in measure


def test_dropping_from_the_tray_keeps_the_tray_scroll_position() -> None:
    """놓은 뒤에도 서랍 스크롤이 보던 자리다(2026-10-08 사용자 요청 — 이어서 놓을 때마다 맨 위로
    돌아갔다).

    `renderItems` 가 서랍 목록을 비웠다 다시 채우는 동안 목록 높이가 줄어 브라우저가 스크롤을 0 으로
    잘라 낸다. 비우기 전에 서랍(`.sle-tray`, 스크롤 칸)의 `scrollTop` 을 기억했다 다 채운 뒤
    되돌린다.
    """
    body = JS[JS.index("function renderItems()") : JS.index("function markSelection()")]
    assert body.index("const trayTop = trayScroll.scrollTop") < body.index(
        "trayList.replaceChildren()"
    )
    assert body.index("trayList.append(") < body.index("trayScroll.scrollTop = trayTop")
    assert "const trayScroll = q('.sle-tray-scroll')" in JS


def test_several_tray_chips_can_be_picked_and_dropped_together() -> None:
    """Ctrl(⌘)+누르기로 서랍 칩을 하나씩 더하거나 빼고, Shift+누르기로 기준 칩부터 그 칩까지(보이는
    차례) 고르며(2026-10-23 사용자 요청 — Ctrl+Shift 는 그 범위를 더한다), 고른 칩 하나를 끌면 모두
    한 격자로 함께 놓인다.

    배치는 모듈 설비를 한 번에 놓는 격자(`placeFromTray`)를 그대로 쓴다. 고르지 않은 칩을 끌면
    지금처럼 그 칩만 놓이고, 수식키 없이 누르면 그 칩 하나만 골라진다. 놓은 뒤에는 놓은 것이 모두
    골라진 채다. 범위 판정은 `tests/test_space_editor_tools.py` 가 node 로 돌린다.
    """
    chip = JS[JS.index("function buildChip(") : JS.index("function renderItems()")]
    assert "const keys = { ctrl: event.ctrlKey || event.metaKey, shift: event.shiftKey }" in chip
    assert "placeManyFromTray(lead, picked, p, free)" in chip
    assert "() => pickChip(lead, list, keys)" in chip
    pick = JS[JS.index("function pickChip(") : JS.index("function placeManyFromTray(")]
    assert "trayRangeIds(order, S.trayAnchor, lead.id)" in pick
    assert "visible: !chip.hidden" in pick and "keys.ctrl ? [...S.selection]" in pick
    assert "S.trayAnchor = lead.id" in pick and "if (keys.ctrl) toggleTrayPick(list)" in pick
    many = JS[JS.index("function placeManyFromTray(") : JS.index("function placeFromTray(")]
    assert "placeFromTray(lead, list, p," in many
    place = JS[JS.index("function placeFromTray(") : JS.index("function addMark(")]
    assert "S.selection = new Set(onePerGroup(name ? shown.map((m) => m.id) : [lead.id]))" in place
    for key in ("칩 Ctrl+클릭", "칩 Shift+클릭", "칩 Ctrl+Shift+클릭"):
        assert f"['{key}', " in JS, key


def test_the_tray_lists_units_by_name_and_can_be_searched() -> None:
    """서랍 칩은 보이는 이름의 오름차순(숫자는 수로)이고, 검색 칸에 이름 일부를 치면 그 호기만
    남아 바로 끌어 놓을 수 있다(2026-10-08 사용자 요청). 검색은 목록을 다시 만들지 않고 칩만
    감추며, 가려진 칩은 고른 채여도 함께 놓이지 않는다. 검색어가 있으면 Esc 는 서랍을 접기 전에
    검색어부터 지운다."""
    entries = JS[JS.index("function trayEntries(") : JS.index("function trayMatches(")]
    assert "TRAY_ORDER.compare(chipName(a), chipName(b))" in entries
    assert "new Intl.Collator('ko', { numeric: true" in JS
    assert 'class="sle-tray-search"' in HTML and 'type="search"' in HTML
    assert 'class="sle-tray-empty" hidden' in HTML
    apply = JS[JS.index("function applyTrayFilter(") : JS.index("function buildChip(")]
    assert "chip.hidden = !visible" in apply and "trayCount.textContent" in apply
    # 칸 머리 수는 칩 수(설비 대수)이고 묶음 칩이 모듈 여럿을 담으면 묶음 칩의 모듈만 세어 곁에
    # 적는다 — 요약 · 층 목록의 「미배치 1대」 와 칩의 「모듈 4」 가 같은 칸에서 만난다(점검 g6-26).
    # 단독 호기 칩은 모듈로 세지 않는다(2026-11-08 사용자 답 d13 — 칩 「모듈 n」 의 합과 같게).
    assert "if (chip.__entry.lead.group) {" in apply
    assert "modules += chip.__entry.list.length" in apply
    assert "modules === groups ? `${total}대` : `${total}대(모듈 ${modules})`" in apply
    assert "searching ? `${shown}/${count}` : count" in apply
    # 접힌 단추 「미배치 N」 도 설비 대수(칩 수)다 — 모듈 행 수가 아니다(d13).
    render = JS[JS.index("function renderItems(") : JS.index("function repaint(")]
    assert (
        "drawerCount.textContent = leaving.length ? `${tray.length} · 보냄 ${leaving.length}` "
        ": String(tray.length)"
    ) in render
    picked = JS[JS.index("function pickedTrayEntries(") : JS.index("function toggleTrayPick(")]
    assert "trayMatches(entry)" in picked
    assert "traySearch.onkeydown" in JS and "S.trayQuery = ''" in JS


# ---------------------------------------------------------------- 기준일 페이더(2026-10-16 결정 5)


def _between(start: str, end: str) -> str:
    return JS[JS.index(start) : JS.index(end)]


def test_the_date_row_tops_the_floor_view_and_the_editor_pins_it_as_a_toolbar_chip() -> None:
    """층 보기 도면 상자 맨 위 한 줄(36px)이 기준일 페이더(날짜 칩·트랙·「오늘」)다. 배치 편집은 그
    줄 대신 도구 줄 제목 옆 칩 「YYYY-MM-DD 고정」(핀 아이콘)이다(2026-11-03 결정 D12 — 여백 걷기).
    FAB 에는 없다(`sle-floor-only`). 무대 기본 높이는 층 보기에만 그 줄과 틈만큼 덜어 낸다. 「필요
    단축」 보기의 고정 줄(`sle-pinned`)은 같은 줄 자리다. 편집 중 날을 바꾸는 법(배치 편집을 끄고
    페이더)은 칩 풍선과 Guide 가 말한다."""
    row = HTML[HTML.index('<div class="sle-daterow') : HTML.index('<div class="sle-toolbar">')]
    assert HTML.index('class="sle-daterow') < HTML.index('class="sle-toolbar"')
    assert 'class="sle-daterow sle-floor-only sle-view-only"' in row
    fader = row[row.index('class="sle-fader ') : row.index('class="sle-pinned ')]
    assert "sle-view-only" in fader
    assert 'type="range"' in fader and 'step="1"' in fader
    for part in ("sle-fader-date", "sle-fader-rel", "sle-fader-note", "sle-fader-ticks"):
        assert f'class="{part}"' in fader, part
    assert 'class="sle-fader-today"' in fader and ">오늘</button>" in fader
    # 날짜는 입력의 `aria-valuetext` 가 말한다 — 끄는 동안 프레임마다 바뀌는 칩은 낭독
    # 영역으로 두지 않는다.
    assert "aria-live" not in fader
    assert "setAttr(faderInput, 'aria-valuetext'" in JS
    pinned = row[row.index('class="sle-pinned ') :]
    # 고정 줄은 「필요 단축」 보기(`is-view.is-pinned`)에만 선다 — 층 편집에는 기준일 줄째
    # 걷히고(`sle-view-only`) 도구 줄 칩이 기준일을 말하며, 그 보기에서는 JS 가 뒷글을 「 · 오늘
    # 고정」 으로 쓴다. 그래서 고정 줄의 HTML 기본 글은 어느 보기에서도 화면에 서지 않아 글자를
    # 맞대지 않는다.
    assert "sle-edit-only" in pinned
    assert "display: flex !important" in _rule(".sle.is-view.is-pinned .sle-pinned")
    assert "host.classList.toggle('is-pinned', ASOF_PINNED)" in JS
    # 걷은 하는 법 꼬리(「배치 편집을 끄면 페이더로 바꿉니다」)는 HTML 에 두지 않는다 — 그 뜻은
    # 아래 도구 줄 칩 풍선과 Guide 「기준일은 편집하는 동안 고정」 단락이 말한다(설계 규칙
    # UI-TXT-01 · 02 — 규칙집 6-39).
    assert "페이더로 바꿉니다" not in HTML
    assert "height: 36px" in _rule(".sle-daterow")
    assert "const DATE_ROW_PX = 36" in JS
    assert (
        "const CHROME_PX = VIEW_CHROME_PX + (FAB || !VIEW ? 0 : DATE_ROW_PX + 8)"
        " + (VIEW ? 0 : STATUS_ROW_PX)"
    ) in JS
    toolbar = HTML[HTML.index('<div class="sle-toolbar">') : HTML.index('<div class="sle-body">')]
    chip = toolbar[toolbar.index('class="sle-pinchip ') :]
    assert toolbar.index('class="sle-title"') < toolbar.index('class="sle-pinchip ')
    assert 'class="sle-pinchip sle-edit-only sle-floor-only"' in toolbar
    assert 'class="sle-pinchip-date"' in chip and "고정" in chip
    tag = chip[: chip.index(">")]
    assert (
        'title="기준일은 편집하는 동안 고정입니다 — '
        '바꾸려면 배치 편집을 끄고 도면 위 페이더를 씁니다"'
    ) in tag
    guide = " ".join(load_guide("space_status").replace("**", "").split())
    assert (
        "기준일은 편집하는 동안 고정입니다 — 도구 줄 제목 옆 칩 「YYYY-MM-DD 고정」 이 말하고"
    ) in guide
    assert "날을 바꾸려면 배치 편집을 끄고 페이더를 씁니다" in guide
    assert "if (!VIEW && !FAB) setText(pinChipDate, S.asOf" in JS
    assert "window.innerHeight - CHROME_PX" in JS
    assert "gap: 8px" in _rule(".sle")
    assert "if (PINNED) setText(pinnedDate, `기준일 ${S.asOf" in JS
    assert "const PINNED = (!VIEW && !FAB) || ASOF_PINNED" in JS


def test_the_fader_spans_the_range_python_sends_with_today_in_bold() -> None:
    """범위·오늘은 파이썬이 보낸다(`asOfMin`·`asOfMax`·`today` — `space_unit_state.as_of_range`).
    눈금은 달마다, 분기는 길게 글자를 달고, 오늘은 굵은 강조색 눈금과 「오늘」 글자다. 칩은
    「날짜 · 오늘」 또는 「날짜 · +3개월 2주」다."""
    assert "dayOr(data.today)" in JS and "dayOr(data.asOfMin)" in JS and "dayOr(data.asOfMax)" in JS
    build = _between("function buildFader() {", "function showFader() {")
    assert "'sle-tick is-quarter'" in build and "'sle-tick is-today'" in build
    assert "'sle-tick-label is-today', today, '오늘'" in build
    assert "faderInput.max = String(hi - lo)" in build
    assert "background: var(--sle-accent)" in _rule(".sle-tick.is-today")
    rel = _between("function relText(T) {", "const lowDay = ")
    assert "'오늘'" in rel and "개월" in rel and "주" in rel and "일" in rel
    show = _between("function showFader() {", "function setAsOf(T) {")
    assert "setText(faderRel, `· ${relText(S.asOf)}`)" in show
    assert "faderRel.classList.toggle('is-today', isToday)" in show


def test_the_fader_keys_move_a_day_a_month_or_to_the_ends_and_stay_in_the_fader() -> None:
    """←/→ 하루, PageUp/PageDown 한 달, Home/End 범위 끝, 두 번 누르기·「오늘」 단추는 오늘. 키는
    도면 단축키(화면 이동·확대)로 새지 않는다. 「오늘」 단추는 누르면 꺼지므로 초점을 먼저 페이더로
    옮긴다(키보드로 누른 초점이 문서 맨 앞으로 떨어지지 않게)."""
    keys = _between("faderInput.onkeydown = (event) => {", "if (PINNED)")
    for expected in (
        "ArrowLeft: now - 1",
        "ArrowRight: now + 1",
        "PageDown: addMonths(now, -1)",
        "PageUp: addMonths(now, 1)",
        "Home: lowDay()",
        "End: highDay()",
    ):
        assert expected in keys, expected
    assert keys.index("event.stopPropagation()") < keys.index("const next = {")
    assert "event.preventDefault()" in keys
    fader = _between("if (FADER) {\n    buildFader()", "if (PINNED)")
    assert "faderInput.ondblclick" in fader and "jumpTo(TODAY)" in fader
    today = fader[fader.index("faderToday.onclick = () => {") : fader.index("faderInput.onkeydown")]
    assert today.index("faderInput.focus({ preventScroll: true })") < today.index("jumpTo(TODAY)")


def test_dragging_paints_in_frames_and_releasing_sends_the_date_once() -> None:
    """끄는 동안 서버 회차는 없다 — `input` 은 requestAnimationFrame 으로 프레임마다 마지막 날만
    칠하고(`paintAsOf` — 앞 날과 새 날 사이에 경계 날짜가 든 호기만, 그중 판정 부호가 바뀐
    상자만), 손을 떼면(`change`·`pointerup`) `setStateValue` 를 한 번 보낸다. 키는 누를 때마다
    보내지 않고 멈춘 뒤 한 번이다. 파이썬이 이미 쥐었거나 곧 쥘 날이면 보내지 않는다. 겹침은 짝을
    한 번 구해 두고 숨김이 바뀐 프레임에만 다시 본다."""
    fader = _between("if (FADER) {\n    buildFader()", "if (PINNED)")
    oninput = fader[fader.index("faderInput.oninput") : fader.index("faderInput.onchange")]
    assert "setStateValue" not in oninput and "setAsOf(" in oninput
    assert "faderInput.onchange = () => commitAsOf()" in fader
    assert "S.commitTimer = setTimeout(commitAsOf, KEY_COMMIT_MS)" in fader
    frame = _between("function setAsOf(T) {", "function commitAsOf() {")
    assert "requestAnimationFrame(flushAsOf)" in frame and "if (!S.faderFrame)" in frame
    assert "paintAsOf(previous)" in frame
    commit = _between("function commitAsOf() {", "const jumpTo = ")
    assert commit.count("setStateValue('asOf', T)") == 1
    assert "const expected = S.sent.size ? S.lastSent : S.dataAsOf" in commit
    assert "if (T && T !== expected)" in commit
    paint = _between("function buildEvents() {", "// 풍선 글은 올려 둘 때")
    # 두 날 사이(앞날 < 날 ≤ 뒷날)의 경계 날짜만 찾는다 — 운영 비가동은 끝날 다음 날에 바뀐다.
    assert "isoOf(dayNumber(until) + 1)" in paint and "events[mid][0] <= lo" in paint
    assert "paintUnits(previous && S.events ? changedBetween(previous, S.asOf) : null)" in paint
    # 숨김이 바뀐 때만 겹침을 다시 본다. 기하(`position`)는 건드리지 않는다.
    assert "if (flipped.length) markOverlaps(flipped)" in paint and "position(" not in paint
    overlap = _between("function markOverlaps(flipped) {", "// 끄는 동안에는 움직이는 것만")
    view = overlap[: overlap.index("const units = [...S.items.values()]")]
    assert "const pairs = overlapPairs()" in view and "for (let b = a + 1" not in view
    pairs = _between("function overlapPairs() {", "// 끄는 동안에는 움직이는 것만")
    assert "if (S.adjacency) return S.adjacency" in pairs and "OVERLAP_CELL" in pairs
    render = _between("function renderItems()", "function markSelection()")
    assert "S.adjacency = null" in render and "if (VIEW && !FAB) buildEvents()" in render
    unit = _between("function paintUnit(group, item) {", "function buildMark(")
    assert "if (group.__paint === code) return" in unit


def test_a_same_epoch_run_keeps_the_browser_date_and_repaints_nothing_unchanged() -> None:
    """같은 epoch 회차에 받은 기준일이 지난 회차와 같으면(끄는 중·보낸 날이 아직 안 돌아옴·다른
    위젯의 회차) 브라우저가 칠한 날을 지키고, 보낸 날이 돌아오면 맞았다고 보며, 파이썬이 따로 바꾼
    날만 따른다. 받은 호기 값이 쥔 값과 같으면 다시 칠하지 않는다(전체 `repaint` 는 1,289대에
    70~100ms)."""
    adopt = _between(
        "function adoptAsOf(incoming) {",
        "// ------------------------------------------------------------- 회차마다",
    )
    assert "if (incoming === S.dataAsOf) return ''" in adopt
    assert "if (S.sent.has(incoming)) {" in adopt
    assert "if (S.faderBusy || S.commitTimer) return ''" in adopt
    merge = JS[JS.index("// 같은 epoch: 기하는") : JS.index("svg.onmousedown")]
    assert "if (sameLook(item, next)) continue" in merge
    refresh = _between("function refreshUnits(touched, previous) {", "function isChanged(item) {")
    assert "if (!touched.length && !previous) {" in refresh and "paintUnits(ids)" in refresh
    assert "if (touched.length) buildEvents()" in refresh
    # 상태 이름은 파이썬이 쥔 날의 것이다 — 다른 날을 보는 동안에는 「(그날 기준)」을 단다.
    words = _between("function unitWords(item) {", "const zoneColor")
    assert "`${named}(${S.dataAsOf} 기준)`" in words


def test_the_fab_toolbar_shows_the_as_of_date_a_back_to_today_button_and_unconfirmed_units() -> (
    None
):
    """FAB 전체에는 페이더가 없다. 도구 줄 요약 앞에 「기준일 …」, 오늘이 아니면 「오늘로」,
    미확인이 있으면 「! 미확인 N대」(0 이면 숨김). 「오늘로」는 누르면 꺼지고 숨으므로 초점을 먼저
    도면으로 옮긴다."""
    toolbar = HTML[HTML.index('<div class="sle-toolbar">') : HTML.index('class="sle-summary')]
    for part in ("sle-asof", "sle-totoday", "sle-flagnote"):
        tag = toolbar[
            toolbar.rindex("<", 0, toolbar.index(part)) : toolbar.index(">", toolbar.index(part))
        ]
        assert "sle-fab-only" in tag and "sle-view-only" in tag, part
    assert '>오늘<span class="sle-totoday-tail">로</span></button>' in toolbar
    assert 'aria-label="기준일을 오늘로"' in toolbar
    fab = JS[
        JS.index("fabAsOf.hidden = !S.asOf") : JS.index(
            "// ---------------------------------------------------------------- 높이 손잡이"
        )
    ]
    assert "setText(fabAsOfDate, S.asOf || '')" in fab
    assert "fabToToday.hidden = !TODAY || !S.asOf || S.asOf === TODAY" in fab
    assert "setStateValue('asOf', TODAY)" in fab
    click = fab[fab.index("fabToToday.onclick = () => {") : fab.index("const flagged")]
    assert click.index("svg.focus({ preventScroll: true })") < click.index(
        "fabToToday.disabled = true"
    )
    assert "flagNote.hidden = flagged === 0" in fab
    assert "setText(flagCount, `${flagged.toLocaleString('ko-KR')}대`)" in fab
    assert "display: none" in _rule(
        ".sle-asof[hidden], .sle button.sle-totoday[hidden], .sle-flagnote[hidden]"
    )


def test_a_narrow_fab_toolbar_folds_step_by_step_and_keeps_the_summary_whole() -> None:
    """사이드바를 연 1024px 창처럼 FAB 도구 줄이 넘치면 `fitToolbar` 가 접는 차례를 하나씩
    더한다 — ① 선택 안내·「기준일」·「미확인」 말머리(화면에서만 — 낭독기용으로 남김), ② 미확인
    대수(「!」만), ③ 「오늘로」 → 「오늘」. 그래도 넘치면 ⑥ 둘째 줄이다. 대수 글자는 반만 잘리지
    않는다."""
    toolbar = HTML[HTML.index('<div class="sle-toolbar">') : HTML.index('<div class="sle-body">')]
    assert '<span class="sle-asof-label">기준일 </span>' in toolbar
    assert 'class="sle-flagnote-word">미확인 </span>' in toolbar
    fit = _between(
        "function fitToolbar() {",
        "// ---------------------------------------------------------------- 높이 손잡이",
    )
    assert "const FIT_STEPS = ['is-fit1', 'is-fit2', 'is-fit3', 'is-fit6']" in JS
    assert fit.index(
        "toolbar.classList.remove(...FIT_STEPS, ...EDIT_FIT_STEPS, ...VIEW_FIT_STEPS)"
    ) < fit.index("const steps =")
    assert "if (toolbar.scrollWidth <= toolbar.clientWidth) return" in fit
    resize = _between("S.onResize = () => {", "if (!S.ro && typeof ResizeObserver")
    assert "fitToolbar()" in resize
    hidden = _rule(
        ".sle-toolbar.is-fit1 .sle-asof-label, .sle-toolbar.is-fit1 .sle-flagnote-word, "
        ".sle-toolbar.is-fit2 .sle-flagnote-text"
    )
    assert "display: none" not in hidden and "clip-path: inset(50%)" in hidden
    # 비어 있는 선택 줄은 안내 글을 늘 세우지 않는다 — 그 말은 풍선(`pickTip`)이다(설계 규칙
    # UI-TXT-01).
    assert "attr(data-hint)" not in CSS and ".sle-pick:empty::before" not in CSS
    assert "setAttr(pickBox, 'title', pickBox.textContent || pickTip)" in JS
    # 빈 선택 줄은 글이 없어 높이가 0 이 되지 않게 줄 높이로 늘어선다 — 그 풍선에 마우스를 올릴
    # 자리다(2026-11-04 검토 — 높이 0 이면 풍선이 뜰 수 없었다).
    assert "align-self: stretch" in _rule(".sle-pick:empty")
    assert "dataset.hint" not in JS
    assert "display: none" in _rule(".sle-toolbar.is-fit3 .sle-totoday-tail")
    # 대수 글자(미확인)는 말줄임으로 반만 잘리지 않는다 — 접을 때는 통째로.
    assert "ellipsis" not in _rule(".sle-flagnote")
    assert "flex: none" in _rule(".sle-toolbar > *")
    assert "flex" not in _rule(".sle-summary")


def test_a_fab_toolbar_too_narrow_moves_its_date_and_summary_to_a_second_line() -> None:
    """사이드바를 연 1100px 창에서 FAB 제목·기준일·요약이 넘친 폭을 나눠 먹어 「S.PKG F…」·
    「2026-…」 로 반만 남았고, 1283px 창은 제목이 먼저 줄어 넘침 판정이 사라져 접는 차례가 하나도
    걸리지 않았다(2026-11-07 점검 g6-09).

    제목은 줄지 않고(그래야 넘침이 보인다) 날짜·요약도 말줄임하지 않는다 — 말머리를 접은 다음 ⑥
    기준일·「오늘」·미확인·요약을 둘째 줄로 내린다. 보기에서 숨는 빈 칸이 온 폭 줄바꿈이 된다. 한 줄
    설계의 까닭(고를 때 높이가 튀지 않음)은 두 줄도 창 폭으로만 정해져 그대로다."""
    title = _rule(".sle-title")
    assert "flex: none" in title and "ellipsis" not in title and "min-width" not in title
    assert ".sle-toolbar.is-fit4" not in CSS and ".sle-toolbar.is-fit5" not in CSS
    wrap = _rule(".sle-toolbar.is-fit6")
    assert "flex-wrap: wrap" in wrap and "height: auto" in wrap
    spacer = _rule(".sle-toolbar.is-fit6 .sle-spacer")
    assert "display: block" in spacer and "flex: 0 0 100%" in spacer
    # 빈 칸은 선택 줄 바로 뒤, 기준일·미확인·요약 앞이다 — 첫 줄은 확대 묶음과 선택 줄.
    toolbar = HTML[HTML.index('<div class="sle-toolbar">') : HTML.index('<div class="sle-body">')]
    assert (
        toolbar.index('class="sle-pick')
        < toolbar.index('class="sle-spacer"')
        < toolbar.index('class="sle-asof')
        < toolbar.index('class="sle-summary')
    )
    # ⑥ 은 말머리를 다 접은 뒤 마지막 차례다(말머리만 접어 맞으면 둘째 줄로 내리지 않는다).
    assert "'is-fit3', 'is-fit6']" in JS


def test_a_narrow_edit_toolbar_keeps_the_lock_and_the_sheet_buttons_reachable() -> None:
    """사이드바를 연 1100px 창의 층 편집에서 도구 줄(948px)이 편집기 폭(765px)을 넘어 「화면 고정」
    이 줄 밖으로 밀리고 「호기 정보」 는 오른쪽 끝에 붙은 「적용」 에 덮였다 — 도구 줄은 굴림
    막대를 숨겨 옆으로 밀 길도 없었다(리뷰 browser-1). 편집도 접는 차례를 탄다 — ① 「호기
    정보」·「화면 고정」 은 아이콘만·기준일 칩은 날짜만(낭독기용 글은 남김), 그래도 넘치면 ⑥ 빈 칸
    뒤(「호기 정보」·「화면 고정」·「적용」)를 둘째 줄로 내리고 그 줄에서는 글을 다시 세운다. 무대
    높이를 재기 전에 접는다(둘째 줄이 무대를 내린다)."""
    assert "const EDIT_FIT_STEPS = ['is-efit1', 'is-fit6']" in JS
    resize = _between("S.onResize = () => {", "if (!S.ro && typeof ResizeObserver")
    assert resize.index("fitToolbar()") < resize.index("alignLock()") < resize.index("fitStage()")
    hidden = _rule(
        ".sle-toolbar.is-efit1:not(.is-fit6) .sle-sheet-toggle-word, "
        ".sle-toolbar.is-efit1:not(.is-fit6) .sle-keys-toggle-word,\n"
        ".sle-toolbar.is-efit1:not(.is-fit6) .sle-lock-word,\n"
        ".sle-toolbar.is-efit1 .sle-pinchip-word"
    )
    assert "display: none" not in hidden and "clip-path: inset(50%)" in hidden
    toolbar = HTML[HTML.index('<div class="sle-toolbar">') : HTML.index('<div class="sle-body">')]
    for word in (
        "sle-sheet-toggle-word",
        "sle-keys-toggle-word",
        "sle-lock-word",
        "sle-pinchip-word",
    ):
        assert f'class="{word}"' in toolbar, word
    # 둘째 줄은 「빼기·지우기」 뒤 빈 칸에서 갈린다 — 「호기 정보」·「화면 고정」·「적용」 이 함께
    # 내려간다.
    assert (
        toolbar.index('class="sle-unplace')
        < toolbar.index('class="sle-spacer"')
        < toolbar.index('class="sle-sheet-toggle')
        < toolbar.index('class="sle-lock"')
        < toolbar.index('class="sle-apply')
    )


def test_the_pre_arrival_ring_is_drawn_thick() -> None:
    """반입 예정(실물 없음) 테는 굵은 점선이다(2026-10-23 사용자 요청 — 2px 은 면색 위에서 잘 안
    보였다). 범례 견본(`space_layout._mark_swatches`)은 3px 이다."""
    ring = _rule(".sle.is-view .sle-unit.is-pre .sle-ring")
    match = re.search(r"stroke-width: ([\d.]+)", ring)
    assert match and float(match.group(1)) >= 3 and "stroke-dasharray" in ring


def test_the_shortening_view_pins_the_date_and_draws_badges_only_when_python_says_so() -> None:
    """색 기준 「필요 단축」(명세 6-7·10-3 T-B4). 파이썬이 `asOfPinned` 를 실은 층 보기만 기준일
    고정 줄을 세우고(페이더 숨김 — `is-pinned`), 배지(`shortBadges`)를 그리며, 모든 호기의 지연·보관
    면을 칠하지 않는다(결정 D12). 표시된 호기는 겹쳐 숨기지 않는다(`<view-cover>`). 흐림·고정 규칙은
    보기 아래에만 있고, `is-dim` 토글은 `if (!VIEW) return` 뒤다. 배지만 바뀐 같은 epoch 회차는 배지
    지문으로 다시 그린다."""
    assert "typeof data.asOfPinned === 'string'" in JS
    assert "host.classList.toggle('is-pinned', ASOF_PINNED)" in JS
    assert "const FADER = VIEW && !FAB && !ASOF_PINNED" in JS
    assert "Array.isArray(data.shortBadges)" in JS
    colours = JS[JS.index("function unitColors(item, st) {") : JS.index("const color = (item)")]
    assert colours.index("if (item.layer)") < colours.index("st.delay")
    assert "st.delay && !ASOF_PINNED" in colours and "st.storage && !ASOF_PINNED" in colours
    cover = JS[JS.index("function coveredBy(") : JS.index("// </view-cover>")]
    assert "if (item.layer) return false" in cover
    paint = JS[JS.index("function paintUnit(group, item) {") : JS.index("function buildMark(")]
    assert paint.index("if (!VIEW) return") < paint.index("group.classList.toggle('is-dim'")
    assert "JSON.stringify(SHORT_BADGES)" in JS and "S.badgeKey !== badgeKey" in JS
    assert "drawShortBadges()" in JS[JS.index("function drawGroupNames() {") :]
    assert "// <short-badge>" in JS and "function badgeSpot(" in JS
    # 고정 줄 뒷글 — 보기는 data 글, 편집기는 HTML 글 그대로.
    # 줄에 선 글은 표지 한 마디이고 왜 고정인지는 그 줄 풍선이다(설계 규칙 UI-TXT-01).
    assert "ASOF_PINNED ? ' · 오늘 고정' : S.pinnedNoteDefault" in JS
    assert "setAttr(pinnedRow, 'title', ASOF_PINNED ? data.asOfPinned : '')" in JS
    assert '<g class="sle-short-badges"></g>' in HTML
    for rule in (".sle.is-view .sle-unit.is-dim", ".sle.is-view.is-pinned .sle-fader"):
        assert rule in CSS, rule
    assert ".sle.is-view.is-pinned .sle-pinned { display: flex !important; }" in CSS
    dim_rules = [line for line in CSS.splitlines() if ".is-dim" in line]
    assert dim_rules and all(".sle.is-view" in line for line in dim_rules)
    # 블록 셋째 줄(단축)은 비활성 블록에 서지 않는다(사유 줄만).
    lines = JS[JS.index("const blockLines = (item) => {") : JS.index("const opensFloor")]
    assert lines.index("if (blockOff(item))") < lines.index("stats.short")


def test_the_shortcut_panel_measures_its_width_after_clearing_the_old_spot() -> None:
    """단축키 판은 왼쪽 자리(`left`)를 지운 뒤 폭을 잰다. 큰 창에서 놓인 자리가 남은 채 재면 판이
    편집기 오른쪽 끝까지의 자리만큼 눌려, 창을 줄인 뒤 다시 열 때 설명이 한 글자씩 세로로 쌓였다."""
    place = JS[JS.index("function placeKeys() {") : JS.index("function setKeysOpen(")]
    assert place.index("keysPanel.style.left = ''") < place.index("keysPanel.offsetWidth")


def test_the_new_unit_size_inputs_shrink_inside_the_form() -> None:
    """호기 추가 폼의 크기 칸은 폼 폭 안에서 줄어든다 — 글자 폭으로 못박으면 좁은 칸에서 폼
    테두리를 넘어 칸 끝에서 잘린다."""
    size = _rule('.sle-form-row input[type="number"]')
    assert "flex: 1" in size and "min-width: 0" in size
    assert "width: 4.2em" not in size


def test_the_canvas_and_the_unplaced_panel_keep_one_name_on_screen() -> None:
    """층 캔버스는 사이드바 · 층 목록과 같은 「캔버스」, 오른쪽 칸은 「미배치 칸」 한 이름이다(설계
    규칙 UI-CON-02). 코드 이름(`sle-tray` · 주석의 트레이)은 화면 글이 아니라 그대로 둔다."""
    assert "편집 영역" not in HTML + JS + CSS
    assert "트레이" not in HTML
    code = "\n".join(line for line in JS.splitlines() if not line.lstrip().startswith("//"))
    literals = re.findall(r"'[^'\n]*'|`[^`\n]*`", code)
    assert not [text for text in literals if "트레이" in text]
    assert 'class="sle-sec-head" aria-expanded="true">캔버스</button>' in HTML
    assert "add('캔버스 ', " in JS


_TIP_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const S = {}
const node = () => ({
  attrs: {}, dataset: {}, disabled: false,
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null },
  setAttribute(k, v) { this.attrs[k] = v; if (k === 'data-tip') this.dataset.tip = v },
  removeAttribute(k) { delete this.attrs[k] },
  closest: () => null,
})
const setText = (n, text) => { n.textContent = text }
const setAttr = (n, name, value) => n.setAttribute(name, value)
const TIP_GAP_PX = 6
const box = (left, top, width, height) => (
  { left, top, right: left + width, bottom: top + height, width, height }
)
const host = { getBoundingClientRect: () => box(100, 50, 1000, 600) }
const tipBox = { hidden: true, offsetWidth: 200, offsetHeight: 30, style: {}, textContent: '' }
const seen = (b) => ({
  disabled: b.disabled,
  tab: b.parentElement.getAttribute('tabindex'),
  why: b.parentElement.dataset.tip,
  shown: !tipBox.hidden, text: tipBox.textContent, left: tipBox.style.left, top: tipBox.style.top,
})
const button = node()
button.parentElement = node()
button.parentElement.getBoundingClientRect = () => box(input.left, input.top, 60, 27)
let held = null
const isFocused = (n) => n === held
button.focus = () => { held = button }
button.parentElement.focus = () => { held = button.parentElement }
const out = []
if (input.scroll) {
  const spot = button.parentElement
  let top = input.top
  spot.getBoundingClientRect = () => box(input.left, top, 60, 27)
  spot.closest = () => ({ getBoundingClientRect: () => box(100, 200, 200, 300) })
  lockWith(button, '잠김')
  showTip(spot)
  const steps = []
  for (const next of input.scroll) {
    top = next
    placeTip(spot)
    steps.push({ shown: !tipBox.hidden, top: tipBox.style.top, kept: S.tipFor === spot })
  }
  process.stdout.write(JSON.stringify({ steps }))
  process.exit(0)
}
if (input.focus) {
  held = button
  lockWith(button, '되돌릴 것 없음')
  const locked = held === button.parentElement
  lockWith(button, '')
  process.stdout.write(JSON.stringify({ locked, freed: held === button }))
  process.exit(0)
}
lockWith(button, '고른 것 없음')
out.push(seen(button))
showTip(button.parentElement)
out.push(seen(button))
lockWith(button, '고른 것이 도면에 없음')
out.push(seen(button))
lockWith(button, '')
out.push(seen(button))
showTip(button.parentElement)
out.push(seen(button))
process.stdout.write(JSON.stringify({ steps: out }))
"""


def _tip_source() -> str:
    return "\n".join(
        _js_decl(head)
        for head in (
            "function placeTip(",
            "function cancelTipWait(",
            "function hideTip(",
            "function showTip(",
            "function setTip(",
            "function lockWith(",
        )
    )


def test_a_locked_button_says_why_only_while_it_is_locked() -> None:
    """꺼진 단추는 마우스 · 초점을 받지 않아 감싼 칸이 받는다(설계 규칙 UI-INP-07) — 잠긴 동안만
    칸이 탭 자리이고 풍선이 까닭을 말한다. 까닭이 바뀌면 떠 있는 풍선이 따라가고, 풀리면 풍선을
    걷으며 칸은 탭 자리에서 빠지고 다시 올려도 뜨지 않는다."""
    result = _node(_tip_source() + _TIP_RUNNER, {"left": 300, "top": 60})
    locked, shown, changed, freed, again = result["steps"]

    assert locked == {
        "disabled": True,
        "tab": "0",
        "why": "고른 것 없음",
        "shown": False,
        "text": "",
    }
    assert shown["shown"] is True and shown["text"] == "고른 것 없음"
    assert changed["shown"] is True and changed["text"] == "고른 것이 도면에 없음"
    assert freed["disabled"] is False and freed["tab"] is None and freed["shown"] is False
    assert again["shown"] is False


def test_keyboard_focus_follows_the_lock_between_the_button_and_its_host() -> None:
    """잠기는 단추의 초점은 칸으로, 풀리는 칸의 초점은 단추로 옮겨 간다 — 키보드가 끊기지 않는다."""
    moved = _node(_tip_source() + _TIP_RUNNER, {"left": 300, "top": 60, "focus": True})
    assert moved == {"locked": True, "freed": True}


def test_the_reason_tip_opens_under_the_button_and_stays_inside_the_editor() -> None:
    """풍선은 단추 아래 왼쪽 맞춤이고 편집기 오른쪽 끝을 넘지 않는다. 아래에 자리가 없으면 위로
    뒤집는다."""
    source = _tip_source() + _TIP_RUNNER

    under = _node(source, {"left": 300, "top": 60})["steps"][1]
    assert (under["left"], under["top"]) == ("200px", "43px")
    edge = _node(source, {"left": 1080, "top": 60})["steps"][1]
    assert edge["left"] == "800px"
    bottom = _node(source, {"left": 300, "top": 610})["steps"][1]
    assert bottom["top"] == "524px"


def test_the_tip_follows_its_host_and_hides_while_the_side_scroll_carries_it_away() -> None:
    """왼쪽 칸이 구르면 풍선이 칸을 따라가고, 칸이 굴림 밖으로 나가면 숨는다. 초점이 머문 채
    칸이 돌아오면 다시 뜬다 — 풍선 임자(`S.tipFor`)는 숨은 동안에도 남는다."""
    inside, partly, out_below, back, out_above = _node(
        _tip_source() + _TIP_RUNNER, {"left": 300, "top": 240, "scroll": [300, 490, 500, 240, 173]}
    )["steps"]

    assert inside == {"shown": True, "top": "283px", "kept": True}
    assert partly == {"shown": True, "top": "473px", "kept": True}
    assert out_below == {"shown": False, "top": "473px", "kept": True}
    assert back == {"shown": True, "top": "223px", "kept": True}
    assert out_above["shown"] is False and out_above["kept"] is True
    assert "q('.sle-side-scroll').onscroll = () => { if (S.tipFor) placeTip(S.tipFor) }" in JS


def test_every_toolbar_button_that_can_lock_sits_in_a_tip_host() -> None:
    """도구 줄 · 기준일 줄의 잠기는 단추는 감싼 칸 안이고 `disabled` 를 직접 쓰지 않는다 — 까닭 없이
    잠기는 길이 없다. 칸은 편집 전용 표지를 함께 달아 보기에서 빈 탭 자리로 남지 않고, 「적용」 의
    오른쪽 끝 붙음은 칸이 맡는다(단추는 칸 안이라 sticky 가 듣지 않는다)."""
    for name in (
        "sle-zoom-out",
        "sle-zoom-in",
        "sle-zoom-sel",
        "sle-undo",
        "sle-reset",
        "sle-unplace",
        "sle-apply",
        "sle-fader-today",
    ):
        wrapped = re.search(
            rf'<span class="sle-tiphost[^>]*><button type="button" class="{name}"', HTML
        )
        assert wrapped, name
    for name in ("sle-undo", "sle-reset", "sle-unplace", "sle-apply"):
        host = re.search(
            rf'<span class="(sle-tiphost[^"]*)"[^>]*><button type="button" class="{name}"', HTML
        )
        assert host and "sle-edit-only" in host.group(1), name
    for name in ("zoomOut", "zoomIn", "zoomSel", "applyButton", "resetButton", "undoButton"):
        assert f"{name}.disabled =" not in JS, name
    assert "unplaceButton.disabled =" not in JS
    assert ".sle-tiphost > button:disabled" in CSS and "pointer-events: none" in CSS
    assert 'class="sle-tip" id="sle-tip" role="tooltip" hidden' in HTML
    tip = _rule(".sle-tip")
    for rule in ("background: var(--sle-text)", "color: var(--sle-surface)", "font-size: 12px"):
        assert rule in tip


def test_the_tip_opens_by_mouse_and_keyboard_and_esc_hides_it() -> None:
    """마우스는 올려 둔 동안(앱 전체 풍선 지연 뒤 — `hoverTip`), 키보드는 초점이 머무는 동안(곧바로
    — `showTip`)이다 — 누른 초점에는 뜨지 않는다. 떠 있는 풍선은 Esc 가 먼저 걷고 고른 것 · 붓은
    그대로다."""
    bind = _js_decl("function bindTip(")
    assert "spot.onpointerenter = () => hoverTip(spot)" in bind
    assert "spot.onfocus = () => { if (spot.matches(':focus-visible')) showTip(spot) }" in bind
    keys = JS[JS.index("host.onkeydown = (event) => {") :]
    assert keys.index(
        "S.tipFor && !tipBox.hidden) { event.preventDefault(); hideTip(); return }"
    ) < keys.index("if (VIEW) {")


_TIP_WAIT_RUNNER = """
const S = {}
const TIP_DELAY_MS = 1000
const TIP_GAP_PX = 6
const timers = []
let now = 0
globalThis.setTimeout = (run, ms) => { timers.push({ run, at: now + ms }); return timers.length }
globalThis.clearTimeout = (id) => { if (id) timers[id - 1] = null }
const advance = (ms) => {
  now += ms
  timers.forEach((timer, index) => {
    if (timer && timer.at <= now) { timers[index] = null; timer.run() }
  })
}
const box = (left, top, width, height) => (
  { left, top, right: left + width, bottom: top + height, width, height }
)
const host = { getBoundingClientRect: () => box(100, 50, 1000, 600) }
const tipBox = { hidden: true, offsetWidth: 200, offsetHeight: 30, style: {}, textContent: '' }
const setText = (n, text) => { n.textContent = text }
const spot = (tip) => ({
  dataset: { tip }, isConnected: true, closest: () => null,
  getBoundingClientRect: () => box(300, 60, 60, 27),
})
const a = spot('고른 것 없음')
const b = spot('변경 없음')
const out = {}
hoverTip(a)
out.at0 = !tipBox.hidden
advance(900)
out.at900 = !tipBox.hidden
hoverTip(a)
advance(150)
out.at1050 = [!tipBox.hidden, tipBox.textContent]
// 다른 칸으로 옮기면 떠 있던 풍선을 걷고 다시 기다린다.
hoverTip(b)
out.moved = !tipBox.hidden
advance(999)
out.movedEarly = !tipBox.hidden
advance(1)
out.movedLate = [!tipBox.hidden, tipBox.textContent]
// 뜨기 전에 떠나면(hideTip) 뜨지 않는다.
hideTip()
hoverTip(a)
advance(500)
hideTip()
advance(1000)
out.leftEarly = !tipBox.hidden
// 키보드 초점(showTip)은 곧바로이고 기다리던 마우스 풍선을 지운다.
hoverTip(b)
showTip(a)
out.focus = [!tipBox.hidden, tipBox.textContent]
advance(2000)
out.focusKept = tipBox.textContent
// 까닭이 빈 칸은 기다리지 않는다.
hoverTip(spot(''))
advance(2000)
out.empty = [!tipBox.hidden, timers.filter(Boolean).length]
// 기다리는 동안 칸이 사라지면 띄우지 않는다.
const gone = spot('사라짐')
hoverTip(gone)
gone.isConnected = false
advance(1000)
out.gone = !tipBox.hidden
process.stdout.write(JSON.stringify(out))
"""


def test_a_mouse_tip_waits_the_app_tip_delay_and_the_keyboard_tip_does_not() -> None:
    """마우스로 올린 칸의 까닭 풍선은 앱 전체 풍선 지연(껍데기 스타일 `--capa-tip-delay` — 못 읽으면
    1초) 뒤에 뜬다(2026-11-21 사용자 결정 — 설계 규칙 UI-NAV-04). 같은 칸 위에서 다시 올라와도
    기다림을 다시 세지 않고, 다른 칸으로 옮기면 걷고 다시 기다린다. 뜨기 전에 떠나면 뜨지 않는다.
    키보드 초점은 곧바로다. 배치 편집 표 칸도 같은 `hoverTip` 이다."""
    source = "\n".join(
        _js_decl(head)
        for head in (
            "function tipDelayMs(",
            "function placeTip(",
            "function cancelTipWait(",
            "function hideTip(",
            "function hoverTip(",
            "function showTip(",
        )
    )
    out = _node(source + _TIP_WAIT_RUNNER, {})
    assert out["at0"] is False
    assert out["at900"] is False
    assert out["at1050"] == [True, "고른 것 없음"]
    assert out["moved"] is False and out["movedEarly"] is False
    assert out["movedLate"] == [True, "변경 없음"]
    assert out["leftEarly"] is False
    assert out["focus"] == [True, "고른 것 없음"] and out["focusKept"] == "고른 것 없음"
    assert out["empty"] == [False, 0]
    assert out["gone"] is False
    assert "const TIP_DELAY_MS = 1000" in JS
    assert "getPropertyValue('--capa-tip-delay')" in _js_decl("function tipDelayMs(")
    sheet = JS[JS.index("sheetBodyRows.onpointerover = (event) => {") :]
    assert "if (cell) hoverTip(cell)" in sheet[: sheet.index("sheetBodyRows.onkeydown")]


_TIP_KEY_RUNNER = """
const spot = { matches: () => false }
const showTip = () => {}
const hideTip = () => {}
bindTip(spot)
const press = (key, target) => {
  let stopped = false
  spot.onkeydown({ key, target, preventDefault() { stopped = true } })
  return stopped
}
process.stdout.write(JSON.stringify({
  own: press(' ', spot), enter: press('Enter', spot), inner: press(' ', { tagName: 'BUTTON' }),
}))
"""


def test_space_on_a_locked_host_does_not_scroll_the_page_but_reaches_what_is_inside() -> None:
    """칸은 눌리지 않으므로 칸 자신이 받은 Space 는 본문을 굴리지 않게 막는다. 칸 안의 켜진
    단추 · 입력 칸이 받은 키와 다른 키는 그대로 간다."""
    pressed = _node(_js_decl("function bindTip(") + _TIP_KEY_RUNNER, {})
    assert pressed == {"own": True, "enter": False, "inner": False}


def test_the_toolbar_reasons_are_short_values() -> None:
    """잠긴 까닭은 짧은 값이다 — 변경 0건이면 「적용」 · 「처음 상태로」 가 함께 잠긴다."""
    status = JS[JS.index("function updateStatus() {") : JS.index("function commitTyping(")]
    assert "const noChange = changed === 0 ? '적용 안 한 변경 없음' : ''" in status
    # 막힌 「호기 정보」 창 칸이 있어도 「적용」 이 잠긴다 — 까닭은 그 수 한 마디다.
    assert (
        "const applyLock = noChange || (blockedCells ? "
        "`「호기 정보」 막힌 칸 ${blockedCells}개` : '')" in status
    )
    assert "lockWith(applyButton, applyLock)" in status
    assert "lockWith(resetButton, noChange)" in status
    assert "lockWith(undoButton, S.undo.length === 0 ? '되돌릴 것 없음' : '')" in status
    assert "(chosen.length ? '고른 것이 도면에 없음' : '고른 것 없음')" in JS
    assert "lockWith(zoomOut, S.view.z <= 1 ? '전체 보기보다 줄일 수 없음' : '')" in JS
    assert "lockWith(zoomIn, S.view.z >= MAX_ZOOM ? '최대 배율' : '')" in JS
    assert "setTip(faderToday.parentElement, isToday ? '이미 오늘' : '')" in JS


def test_the_reset_button_warns_before_it_drops_the_undo_history() -> None:
    """「처음 상태로」 는 실행 취소 기록까지 지운다 — 누르기 전에 풍선이 말한다(UI-NTF-09)."""
    reset = re.search(r'class="sle-reset"[^>]*title="([^"]*)"', HTML)
    assert (
        reset
        and reset.group(1) == "적용 안 한 변경을 모두 버립니다 — 실행 취소로 돌아오지 않습니다"
    )
    click = JS[JS.index("resetButton.onclick = () => {") :]
    assert "S.undo = []" in click[: click.index("for (const button of")]


def test_a_locked_canvas_panel_says_why_in_a_tip_and_red_text_is_only_for_a_refusal() -> None:
    """가정 시나리오의 꺼진 캔버스 칸은 오류가 아니다 — 까닭은 칸을 감싼 묶음의 풍선이고(마우스 ·
    키보드), 빨간 글(`.sle-area-note`)은 방금 거부(`S.note`)에만 쓴다(설계 규칙 UI-INP-07)."""
    assert "areaNote.textContent = S.note\n" in JS
    assert "areaNote.textContent = data.canvasLock" not in JS
    assert "S.note || (data.canvasEditable" not in JS
    assert "setTip(q('.sle-area'), canvasLocked ? canvasLockReason : '')" in JS
    assert "q('.sle-area').classList.toggle('is-locked', canvasLocked)" in JS
    assert "bindTip(q('.sle-area'))" in JS
    assert ".sle-area.is-locked :disabled" in CSS
    assert "color: var(--sle-danger)" in _rule(".sle-area-note")


_ZONE_TAG_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const H = () => 100
const svgTop = (item) => H() - (item.y + item.h)
const isUnit = (item) => item.unit === true
const seenModule = (item) => item.seen !== false
const S = { items: new Map(input.items.map((item, k) => [k, item])) }
const lifted = []
const zoneTagsLayer = { append: (node) => lifted.push(node) }
const el = (tag, attrs) => ({
  tag, attrs, children: [], removed: false,
  append(...nodes) { this.children.push(...nodes) },
  remove() { this.removed = true },
})
const part = (name) => ({
  name, style: {}, cloneNode() { return { name, style: { ...this.style } } },
})
const nodes = [part('tag'), part('name')]
const group = { __tagBox: input.box, querySelectorAll: () => nodes }
%s
%s
const look = () => {
  const copy = group.__tagCopy
  return {
    shown: nodes.map((n) => n.style.display),
    lifted: lifted.filter((c) => !c.removed).length,
    at: copy ? copy.attrs.transform : null,
    layer: copy ? copy.attrs.class : null,
    clones: copy ? copy.children.map((c) => [c.name, c.style.display]) : null,
  }
}
syncZoneTag(group)
const first = look()
const held = group.__tagCopy
syncZoneTag(group)
const again = { ...look(), same: group.__tagCopy === held }
S.items = new Map((input.after || []).map((item, k) => [k, item]))
syncZoneTag(group)
process.stdout.write(JSON.stringify({ first, again, after: look() }))
"""
# 영역 왼쪽 10 · 위 변 20(도면 좌표 — 아래로 +), 꼬리표 폭 30 · 높이 4.
_TAG = {"x": 10, "top": 20, "w": 30, "h": 4, "left": 10}


def _zone_tag(
    items: Sequence[Mapping[str, object]],
    after: Sequence[Mapping[str, object]] = (),
    box: Mapping[str, float] = _TAG,
) -> dict[str, dict[str, object]]:
    lift = _js_decl("function zoneTagLift(")
    source = _ZONE_TAG_RUNNER % (lift, _js_decl("function syncZoneTag("))
    payload = {"items": list(items), "after": list(after), "box": dict(box)}
    return dict(_node(source, payload))


def test_a_zone_label_under_a_unit_is_lifted_just_outside_the_top_edge() -> None:
    """호기가 영역 이름표를 덮으면 그 꼬리표 · 글을 호기 위 겹(`sle-zone-tags`)에 다시
    세운다 — 자리는 위 변 바로 바깥(이름표 높이만큼 위)이고, 영역 겹의 제 이름표는 숨긴다
    (UI-ACC-04 — 2026-11-12 보드 7-1 (가)). 이름표 윗선 좌표는 도면(아래로) 좌표이고 호기 `y` 는
    위로 재는 값이다(`svgTop`). 같은 자리를 다시 보면 새로 세우지 않는다(페이더 칸마다 돈다)."""
    # 윗선 76 ~ 80 은 도면 좌표 20 ~ 24 — 이름표 상자와 넓이가 겹친다.
    over = {"unit": True, "x": 20, "y": 76, "w": 6, "h": 4}
    out = _zone_tag([over], after=[])
    assert out["first"] == {
        "shown": ["none", "none"],
        "lifted": 1,
        "at": "translate(10 16)",
        "layer": "sle-zone-tagcopy",
        "clones": [["tag", ""], ["name", ""]],
    }
    assert out["again"]["same"] is True and out["again"]["lifted"] == 1
    # 호기가 떠나면 올린 이름표를 걷고 제 이름표가 다시 선다.
    assert out["after"] == {
        "shown": ["", ""],
        "lifted": 0,
        "at": None,
        "layer": None,
        "clones": None,
    }


def test_a_covered_zone_label_at_the_top_of_the_drawing_stays_in_place_above_the_units() -> None:
    """위 변 위에 이름표 높이만큼 자리가 없으면(도면 위 끝) 제자리에 세우되 호기 위 겹이다 — 덮인 채
    잘려 보이지 않는다. 맞닿기만 하면 겹침이 아니고, 작아 숨는 배율(자리 없음)이면 올리지 않는다."""
    top = {**_TAG, "top": 2}
    over = {"unit": True, "x": 20, "y": 94, "w": 6, "h": 4}
    out = _zone_tag([over], box=top)
    assert out["first"]["at"] == "translate(10 2)" and out["first"]["shown"] == ["none", "none"]
    touching = {"unit": True, "x": 40, "y": 76, "w": 6, "h": 4}
    assert _zone_tag([touching])["first"]["lifted"] == 0
    assert _zone_tag([])["first"]["shown"] == ["", ""]
    hidden = _node(
        _ZONE_TAG_RUNNER.replace("group = { __tagBox: input.box,", "group = { __tagBox: null,")
        % (_js_decl("function zoneTagLift("), _js_decl("function syncZoneTag(")),
        {"items": [over], "after": [], "box": dict(_TAG)},
    )
    assert hidden["first"]["lifted"] == 0 and hidden["first"]["shown"] == ["", ""]


def test_only_units_on_screen_lift_a_zone_label() -> None:
    """기준일에 보이지 않는 호기와 호기 아닌 요소는 이름표를 올리지 않는다."""
    gone = {"unit": True, "seen": False, "x": 20, "y": 76, "w": 6, "h": 4}
    mark = {"unit": False, "x": 20, "y": 76, "w": 6, "h": 4}
    out = _zone_tag([gone, mark])
    assert out["first"]["shown"] == ["", ""] and out["first"]["lifted"] == 0


def test_a_lifted_zone_label_sits_between_the_marks_and_the_main_names_and_takes_no_press() -> None:
    """올린 이름표의 겹은 위 겹 요소(`sle-marks`)와 Main 설비명(`sle-group-names`) 사이다 —
    Main 설비명 · 묶음 날짜가 이긴다. 누르기는 받지 않고(영역은 테두리 띠로 잡힌다) 얇은 테를
    두른다. 다시 그리기는 그 겹을 비운다. 자리는 배율마다 정해지고(`drawMark`), 호기가 움직이거나
    기준일로 보이는 호기가 바뀌면(`markOverlaps`) 다시 본다. 글이 꼬리표보다 길면 글 끝까지
    잰다. 영역 풍선에도 이름이 남는다."""
    layers = ("sle-marks", "sle-zone-tags", "sle-group-names")
    order = [HTML.index(f'<g class="{name}"') for name in layers]
    assert order == sorted(order)
    assert "pointer-events: none" in _rule(".sle-zone-tags")
    assert "stroke: var(--sle-border)" in _rule(".sle-zone-tagcopy .sle-zone-tag")
    render = JS[JS.index("  function renderItems() {") :]
    render = render[: render.index("S.groups = new Map()")]
    assert "zoneTagsLayer.replaceChildren()" in render
    draw = JS[JS.index("function drawMark(") : JS.index("function appendHandles(")]
    assert "words.classList.add('sle-zone-name')" in draw
    assert "w: Math.max(tagW, emWidth(name) * fs + fs * 0.9)" in draw
    # 그리기가 이름표를 새로 만들므로(배율마다) 도면에 붙인 뒤에 본다.
    assert draw.index("shape.append(inner)") < draw.index("syncZoneTag(group)")
    assert "tip.textContent = `${markTitle(item)}${item.keepOut ? ' · 설비 금지' : ''}`" in draw
    marks = JS[JS.index("function markOverlaps(flipped) {") :]
    assert marks.index("syncZoneTag(group)") < marks.index("if (VIEW) {")


_PARSE_RUNNER = """
const source = require('fs').readFileSync(0, 'utf8')
const body = JSON.parse(source).body
new Function(body)
process.stdout.write(JSON.stringify({ parsed: true }))
"""


def test_the_editor_script_parses_as_a_whole() -> None:
    """다른 시험은 선언을 글자로 떼어 돌려 파일 전체의 문법은 보지 못한다 — 같은 이름을 두 번
    선언하면 브라우저에서만 편집기가 통째로 안 뜬다. 파일 전체를 파서에 넣어 본다."""
    assert JS.startswith("export default function (component) {")
    body = JS.replace("export default function (component) {", "return function (component) {", 1)
    assert _node(_PARSE_RUNNER, {"body": body})["parsed"] is True


# ------------------------------------------------ 캔버스 칸의 하한(2026-11-12 보드 답 1-4)

_CANVAS_FLOOR_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const SCALE = 10
const ceilTo = (v) => Math.ceil(v * SCALE - 1e-9) / SCALE
const RESERVED = input.reserved
const OVERLAY_LIMITS = input.overlay
const onCanvas = (m) => m.placed && !m.moveTo
const S = {
  items: new Map(input.items.map((m) => [m.id, m])),
  ghosts: new Map(input.ghosts.map((m) => [m.id, m])),
}
%s
const ext = extents()
const parts = extentParts()
process.stdout.write(JSON.stringify({
  ext,
  right: canvasLimitWords('right', ext.right, parts, ceilTo),
  top: canvasLimitWords('top', ext.top, parts, ceilTo),
}))
"""


def _canvas_floor(
    items: Sequence[Mapping[str, object]],
    *,
    reserved: Mapping[str, float],
    overlay: Sequence[Mapping[str, object]] = (),
    ghosts: Sequence[Mapping[str, object]] = (),
) -> dict[str, object]:
    decls = "\n".join(
        _js_decl(head)
        for head in ("function extentParts(", "const extents = ", "function canvasLimitWords(")
    )
    return _node(
        _CANVAS_FLOOR_RUNNER % decls,
        {
            "items": list(items),
            "ghosts": list(ghosts),
            "reserved": dict(reserved),
            "overlay": list(overlay),
        },
    )


def test_the_canvas_field_will_not_go_below_units_marks_hidden_units_or_a_hypothetical_layout() -> (
    None
):
    """「배치 편집」 「캔버스」 칸은 놓인 호기 · 요소, 도면에 안 보이는 호기(`RESERVED` · 숨은
    모듈), 다른 가정 설비 시나리오의 이 층 배치 차이(`OVERLAY_LIMITS`)보다 작게 줄이지 못한다 — 걷은
    「캔버스 편집」 팝업이 미리 말하던 것이다. 막은 글은 하한에 닿은 까닭 갈래를 모두 말한다."""
    unit = {"id": "EQ-01", "placed": True, "x": 0, "y": 0, "w": 50, "h": 40}
    mark = {"id": "MK", "placed": True, "x": 60, "y": 0, "w": 2, "h": 2}
    away = {"id": "EQ-09", "placed": True, "moveTo": "C2 2F", "x": 0, "y": 0, "w": 300, "h": 300}
    out = _canvas_floor(
        [unit, mark, away],
        reserved={"right": 80, "top": 20},
        overlay=[{"name": "셋업 실무", "right": 90.04, "top": 30}],
    )
    assert out["ext"] == {"right": 90.1, "top": 40}
    assert out["right"] == "가정 설비 시나리오 「셋업 실무」 배치"
    assert out["top"] == "호기·요소"

    # 하한에 함께 닿으면 모두 말한다. 숨은 모듈은 지금 자리로 「도면에 안 보이는 호기」 다.
    ghost = {"id": "EQ-05", "placed": True, "x": 70, "y": 0, "w": 10, "h": 40}
    tied = _canvas_floor([unit, mark], reserved={"right": 62, "top": 0}, ghosts=[ghost])
    assert tied["ext"] == {"right": 80, "top": 40}
    assert tied["right"] == "도면에 안 보이는 호기"
    assert tied["top"] == "호기·요소 · 도면에 안 보이는 호기"


def test_the_canvas_refusal_names_what_reaches_the_floor() -> None:
    """`setCanvas` 의 거부 글은 「… 아래로 줄일 수 없습니다(<까닭>가 거기까지 놓여 있습니다)」 —
    까닭은 `canvasLimitWords` 이고 조사는 `withJosa` 가 고른다. 칸을 끈 편집기(가정 설비
    시나리오)는 그 앞에서 돌아간다."""
    body = JS[
        JS.index("function setCanvas(") : JS.index("// 트레이 칩·팔레트에서 끌어 도면에 놓는다.")
    ]
    why = "${withJosa(canvasLimitWords(axis, ext[axis], parts, ceilTo), '이')}"
    assert why + " 거기까지 놓여 있습니다" in body
    assert body.index("data.canvasEditable === false") < body.index("extentParts()")
    assert "data.canvasLimits?.overlay" in JS


def test_every_button_the_editor_hides_has_its_own_hidden_rule() -> None:
    """편집기 단추 서식(`.sle button:where(…) { display: inline-flex }`)은 브라우저의 `[hidden]`
    기본 규칙보다 세다 — JS 가 `hidden` 을 다는 단추마다 `[hidden] { display: none }` 규칙이 없으면
    감춘 단추가 그대로 보인다(E2E — 「호기 정보」 창의 「CSV」 가 등급 밖 사람에게 섰다). 머리
    `q('.이름')` 으로 쥔 단추 가운데 `.hidden =` 을 적는 것을 모두 본다."""
    buttons = {
        name
        for classes in re.findall(r'<button[^>]*\bclass="([^"]*)"', HTML)
        for name in classes.split()
    }
    held = dict(re.findall(r"const (\w+) = q\('\.([\w-]+)'\)", JS))
    hidden = set(re.findall(r"\b(\w+)\.hidden = ", JS))
    checked = sorted(held[name] for name in hidden if held.get(name) in buttons)
    missing = [
        name
        for name in checked
        if not re.search(rf"\.{re.escape(name)}\[hidden\][^{{]*\{{[^}}]*display: none", CSS)
    ]

    assert "sle-sheet-csv" in checked
    assert missing == []


def test_opening_a_floor_asks_first_while_a_floor_draft_would_be_lost() -> None:
    """층 사용 편집 초안이 있을 때 파이썬이 싣는 `openConfirm`(epoch 밖)이 있으면 블록 누름 · 선택
    칸 [열기] 는 브라우저 확인 창으로 먼저 묻고(「취소」 면 열지 않는다), 「확인」 은 `navigate`
    의 `discard` 로 함께 보낸다 — 파이썬은 그 표지가 없는 열기를 초안을 두고 열지
    않는다(2026-11-19)."""
    declared = "const OPEN_CONFIRM = typeof data.openConfirm === 'string' ? data.openConfirm : ''"
    assert declared in JS
    body = JS[JS.index("  function openFloor(") : JS.index("  function pickText(")]
    ask = body.index("window.confirm(OPEN_CONFIRM.replace('{target}', item.link))")
    sent = "setTriggerValue('navigate', { epoch: S.epoch, target: item.link, discard })"
    assert body.index("const discard = Boolean(OPEN_CONFIRM)") < ask < body.index(sent)


def _js(start: str, end: str) -> str:
    """편집기 글에서 `start` 부터 그 뒤 첫 `end` 앞까지."""
    begin = JS.index(start)
    return JS[begin : JS.index(end, begin)]


def test_a_changed_judgement_reaches_every_place_that_decides_to_repaint() -> None:
    """색 기준 「설비 상태」 · 「효율 차이」 의 호기 판정(`live`)은 네 자리에 함께 있어야 한다 —
    받은 값 읽기(`unitLook`) · 바뀌었나(`sameLook`) · 다시 칠할까(`paintUnit` 의 부호) ·
    풍선(`unitTip`). 하나라도 빠지면 다시 받은 답에 칠이나 풍선이 옛 상태로 남는다. 겹쳐 숨긴 반입
    예정의 예외(`coveredBy` — `layer`)와는 잇지 않는다."""
    assert "live: liveOf(raw.live)" in _js("const unitLook = (raw) => ({", "const readUnit")
    same = _js("const sameLook = (o, n) =>", "\n\n")
    assert "JSON.stringify(o.live || null) === JSON.stringify(n.live || null)" in same
    paint = _js("function paintUnit(group, item) {", "function buildMark(")
    code = next(line for line in paint.splitlines() if "const code = " in line)
    for part in (
        "LIVE ?",
        "item.live.code",
        "item.live.hatch",
        "item.live.watch",
        "item.live.text",
    ):
        assert part in code, part
    assert "item.live.lines" in _js("const unitTip = (item) => {", "const sameGeometry")
    assert "live" not in _js("function coveredBy(", "// </view-cover>")


def test_judgement_parts_are_built_in_one_place_and_the_scale_is_measured_once() -> None:
    """판정 부품(빗금 길 · 글자)은 `syncLive` 만 만든다 — 다른 색 기준의 도면 · 배치 편집 · 지금
    앱의 DOM 이 그대로인 까닭이다. `paintUnit` 은 배율을 재지 않는다(큰 층에서 호기마다 화면 배치를
    다시 셈하지 않게) — `position` 은 이미 잰 값을, `paintUnits` 는 한 번 잰 값을 준다."""
    sync = _js("function syncLive(group, item, measure) {", "// ---")
    for made in ("class: 'sle-live-hatch' }", "class: 'sle-live-text' }"):
        assert sync.count(made) == 1, made
    # 인쇄는 떠 낸 사본에 다시 짓는다 — 화면 부품이 아니다.
    screen = JS[: JS.index("function printDrawing(")]
    assert screen.count("'sle-live-hatch'") == 1 and screen.count("'sle-live-text'") == 1
    assert "sle-live" not in HTML
    assert sync.index("return") < sync.index("measure()")
    paint = _js("function paintUnit(group, item) {", "function buildMark(")
    assert "syncLive(" not in paint and "unitsPerPx(" not in paint
    units = _js("function paintUnits(ids) {", "function paintAsOf(")
    assert "const measure = () => upp || (upp = unitsPerPx())" in units
    assert "if (wasCode !== group.__paint) syncLive(group, item, measure)" in units
    assert "syncLive(group, item, () => upp)" in _js(
        "function position(", "function unitLabelSize("
    )


def test_the_made_up_data_sign_lives_on_the_stage_and_in_the_legend_only() -> None:
    """「가상 데이터」 표지는 무대 오른쪽 아래 모서리 하나와 범례 첫 줄이다 — 도면만 잘라 찍어도
    남고, 누름이 지나가 밑의 호기를 고른다. 판정은 보기에서만 읽는다(배치 편집에 잘못 실려도 그리지
    않는다)."""
    assert "const LIVE = VIEW && data.live" in JS
    assert HTML.count("sle-virtual") == 1
    stage = HTML[
        HTML.index('<div class="sle-stage">') : HTML.index('<div class="sle-split is-right')
    ]
    assert '<b class="sle-virtual" hidden></b>' in stage
    assert "host.querySelectorAll('.sle-stage > .sle-virtual')" in JS
    assert "mark.className = 'sle-virtual'" in _js("function drawLegend() {", "// ---")
    assert "display: none" in _rule(".sle-virtual[hidden]")
    corner = _rule(".sle-stage > .sle-virtual")
    for part in ("position: absolute", "right:", "bottom:", "pointer-events: none"):
        assert part in corner, part
    assert "position: relative" in _rule(".sle-stage")


def test_the_stop_hatch_takes_the_letter_colour_only_under_the_new_bases() -> None:
    """짙은 면(「고장」 · 「−6% 아래」) 위에서 기본 정지 빗금은 묻힌다 — 새 색 기준에서만 그 상자
    글자색 무늬를 쓴다. 다른 색 기준은 기본 무늬 그대로이고, 끄면 글자색 무늬를 걷는다."""
    paint = _js("function paintUnit(group, item) {", "function buildMark(")
    assert "LIVE && st.stopped ? stopHatch(look.ink) : 'url(#sle-unit-hatch)'" in paint
    calls = [line.strip() for line in JS.splitlines() if "stopHatch(" in line]
    assert len(calls) == 3, calls
    drawing = _js("function printDrawing(", "function printDocument(")
    used = drawing.index("stopHatch(")
    assert drawing.rindex("!LIVE) continue", 0, used) < used
    assert (
        """if (!LIVE) for (const node of host.querySelectorAll('pattern[id^="sle-unit-hatch-"]'))"""
        in JS
    )
    made = _js("function stopHatch(ink, root = svg) {", "\n  }\n")
    assert "cloneNode(true)" in made and "style.stroke = ink" in made


def test_the_fab_block_tip_marks_only_the_judgement_line_as_made_up() -> None:
    """FAB 전체 층 블록 풍선은 셋째 줄(「들여다볼 설비 8대」) 뒤에만 「(가상 데이터)」 를 붙인다 —
    배치 대수 · 점유율은 실제 값이다."""
    tip = _js("const blockTip = (item) => {", "const hasSize")
    assert "part === stats.short && LIVE_MARK ? `${part}(${LIVE_MARK})` : part" in tip
    words = _js("const liveWords = (live) =>", "\n")
    assert "`${live.name}${LIVE_MARK ? `(${LIVE_MARK})` : ''}`" in words


def test_the_legend_is_redrawn_when_only_the_sign_or_the_note_changes() -> None:
    """범례는 같은 값이면 다시 그리지 않는다 — 그 견줌에 표지와 짧은 줄(「09:10 에 지은 값」)도
    든다. 빠지면 대수가 같은 다음 5분 칸에 옛 시각이 남는다."""
    legend = _js("function drawLegend() {", "// ---")
    assert "JSON.stringify([legend, LIVE_MARK, LIVE_NOTES])" in legend
    assert "if (S.legendKey === key) return" in legend


def test_the_watch_ring_is_seen_and_stands_over_the_neighbours() -> None:
    """들여다볼 설비(반입한 호기만)의 굵은 테 — 바탕색 한 겹 위에 짙은 테이고 굵기는 JS 가 준다.
    호기 겹 위에 한 벌 더 선 테(`raiseWatch`)도 같은 꼴이며 누르기를 받지 않는다. 필터로 흐린
    호기는 위 겹을 숨긴다. 겹은 들여다볼 설비가 있을 때만 있다."""
    paint = _js("function paintUnit(group, item) {", "function buildMark(")
    assert "classList.toggle('is-watch', st.real && Boolean(item.live && item.live.watch))" in paint
    view = ".sle.is-view .sle-unit.is-watch "
    for raised, own, ink, wide in (
        ("sle-watch-out", "sle-ring-out", "--sle-surface", "calc(var(--watch-w) + 2.5px)"),
        ("sle-watch-in", "sle-ring", "--sle-short-imminent", "var(--watch-w)"),
    ):
        rule = _rule(f".{raised}, {view}.{own}")
        assert "display: inline" in rule, raised
        assert f"stroke: var({ink})" in rule and f"stroke-width: {wide}" in rule, raised
    assert "fill: none" in _rule(".sle-watch-out, .sle-watch-in")
    assert "pointer-events: none" in _rule(".sle-watches")
    assert "display: none" in _rule(".sle-watch.is-filter-out")
    assert "sle-watch" not in HTML
    # 확대 · 축소로 다시 놓는 초점 테도 굵은 테 밖이다.
    assert "FOCUS_GAP_PX * unitsPerPx() + (group.__watchOut || 0)" in JS
    assert "'.sle-watches')?.remove()" in _js("function renderItems() {", "S.groups = new Map()")
    assert "group.__watchRing.classList.toggle('is-filter-out'" in _js(
        "function paintFilter(", "function paintChipFilter("
    )


def test_a_new_overlap_puts_the_word_and_the_ring_back_in_their_places() -> None:
    """겹침이 새로 선 호기는 「!」 자리를 다시 놓으며 테 · 후광도 가장자리로 되돌아온다 — 판정
    부품을 바로 뒤에 다시 맞춘다. 배율은 그 회차에 한 번만 잰다."""
    view = _js("function markOverlaps(flipped) {", "S.overlapPairs = 0")
    assert "const measure = () => upp || (upp = unitsPerPx())" in view
    moved = view.index("positionUnitMarks(group, item, svgTop(item))")
    assert moved < view.index("syncLive(group, item, measure)")


def test_the_words_of_a_judgement_keep_the_made_up_data_sign() -> None:
    """풍선 첫 줄 · 선택 줄의 판정에 늘 표지가 붙는다 — 화면을 찍은 그림만 봐도 실제 값으로 읽히지
    않게."""
    words = _js("function unitWords(item) {", "const zoneColor")
    assert "const words = item.live ? [liveWords(item.live)] : []" in words


def test_the_printed_judgement_is_drawn_for_paper() -> None:
    """종이의 정지 빗금은 밝은 면의 글자색이고(어두운 화면의 글자색은 흰 종이에 묻힌다), 들여다볼
    테는 화면처럼 호기 겹 위로 올린다 — 화면의 위 겹은 걷고 제 상자의 테를 옮긴다."""
    drawing = _js("function printDrawing(", "function printDocument(")
    assert "stopHatch(inkOf(item) || item.ink, base)" in drawing
    assert "'.sle-watches'" in drawing[: drawing.index("for (const selector of drop)")]
    placed = drawing.index("group.querySelectorAll('.sle-ring-out, .sle-ring')")
    assert placed < drawing.index("base.querySelector('.sle-items').after(raised)")


def test_the_unit_tip_is_fresh_for_the_mouse_and_for_the_keyboard() -> None:
    """호기 풍선 글(`<title>` — 화면 읽기 이름이기도 하다)은 올려 둘 때와 키보드 초점이 올 때 지금
    칠한 기준일 · 색 기준으로 새로 쓴다 — 초점만 옮기는 사람에게 앞 색 기준의 글이 남지 않는다."""
    build = _between("function buildGroup(item) {", "// 면·글자 색과 보기 화면의")
    # 상자는 회차를 넘어 남으므로 지금 회차의 함수를 부른다(`test_space_live_text_js.py` 가 돌린다).
    assert "if (VIEW) group.onfocus = () => S.freshenTip(group)" in build
    over = _between("svg.onpointerover = (event) => {", "svg.onpointerout")
    assert "if (unit) freshenTip(unit)" in over
