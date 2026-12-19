# Purpose: Space 층 보기 「레이아웃 인쇄」 의 자리 · 판 · 인쇄 문서 배선과 파이썬 재료를 본다.

"""2026-12-01 요청 「Space 레이아웃만 인쇄」 첫 판(결정 보드 권장안을 임시 기본값으로 — 사용자 답
대기). 맞추는 셈은 `tests/test_space_print_fit_js.py` 가 node 로 보고, 여기서는 그 셈을 화면에 잇는
자리를 글로 붙든다 — 단추는 층 보기 도구 줄의 「전체 보기 · 고른 곳 보기」 곁(배치 편집 · FAB 에는
없음), 판에는 칸 이름과 고를 단추만(설명은 풍선), 인쇄는 숨은 iframe 의 인쇄 전용 문서(새 창 · 파일
내려받기 없음), 실패 · 빼고 찍은 설비명은 알림창. 파이썬 쪽은 늘 밝은 팔레트 · 어두운 → 밝은 색 표 ·
제목 칸 낱말 · 알림 글이다. 실제 인쇄 창 · 종이 모습은 브라우저로 본다.

"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from alert_marks import flashed
from js_runner import run_js_json
from streamlit.testing.v1 import AppTest
from test_equipment_availability import _baseline, _downtime
from test_equipment_pages import PROJECT_ROOT, _page_script
from test_space_layout_edit import _master
from test_space_module_group import _js_decl

from capa_simulation.components import space_layout, space_layout_editor
from capa_simulation.components.space_layout import (
    LEGEND_PRE_ARRIVAL,
    LEGEND_UNCONFIRMED,
    ColorChoice,
    default_color_choice,
    space_legend_entries,
)
from capa_simulation.design import theme, tokens
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

ASSETS = space_layout_editor._ASSETS
JS = (ASSETS / "editor.js").read_text(encoding="utf-8")
HTML = (ASSETS / "editor.html").read_text(encoding="utf-8")
CSS = (ASSETS / "editor.css").read_text(encoding="utf-8")
PRINT_JS = (ASSETS / "print_fit.js").read_text(encoding="utf-8")
PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
NOTE_KEY = "test_fake_print_note"


def _section() -> str:
    start = JS.index(
        "// ---------------------------------------------------------------- 레이아웃 인쇄"
    )
    return JS[
        start : JS.index(
            "// ---------------------------------------------------------------- 화면 고정", start
        )
    ]


# ------------------------------------------------------------------------------- 자리 · 판


def test_the_button_sits_beside_the_view_buttons_in_the_floor_view_toolbar_only() -> None:
    """대상 곁(UI-LAY-03) — 「전체 보기 · 고른 곳 보기」 묶음 바로 뒤. 배치 편집(저장 전 값) · FAB
    에는 서지 않는다(`sle-view-only` · `sle-floor-only`). 머리 띠 「Print」 는 그대로다."""
    zoom_end = HTML.index("</div>", HTML.index('class="sle-zoom-sel"'))
    button = HTML.index('class="sle-print-toggle"')
    assert zoom_end < button < HTML.index('class="sle-undo"')
    host = HTML[HTML.rindex("<span", 0, button) : button]
    assert "sle-floor-only" in host and "sle-view-only" in host
    assert ">레이아웃 인쇄<" in HTML
    assert 'aria-controls="sle-print"' in HTML


def test_the_settings_panel_carries_field_names_and_choices_but_no_sentences() -> None:
    """판에는 칸 이름 다섯과 고를 단추 · 최소 글자 숫자 칸 · 「인쇄」 만 — 하는 법은 풍선(title)과
    Guide 다(UI-TXT-01 · 02)."""
    start = HTML.index('<section class="sle-print')
    panel = HTML[start : HTML.index("</section>", start)]
    fields = re.findall(r'data-field="(\w+)"', panel)
    assert fields == ["paper", "pages", "minPt", "margin", "scope"]
    visible = re.sub(r'title="[^"]*"|aria-label="[^"]*"', "", panel)
    words = [text.strip() for text in re.findall(r">([^<>]+)<", visible) if text.strip()]
    assert words == [
        *("레이아웃 인쇄", "×", "용지", "장수", "최소 글자", "pt", "여백", "범위", "인쇄"),
    ]
    assert all(len(word) <= 7 for word in words)
    assert "[hidden] { display: none; }" in CSS[CSS.index(".sle-print[hidden]") :][:40]


def test_esc_closes_the_panel_first_wherever_the_focus_is() -> None:
    """마우스로 연 판은 초점이 판 밖(단추)에 남는다 — 편집기 몸의 Esc 도 단축키 판처럼 판을 먼저
    닫고 고른 것 풀기 · 풍선 걷기로 넘어가지 않는다. 「호기 정보」 창 안(도구 줄에서 Tab 으로 들어온
    때)의 Esc 도 창보다 판이 먼저다. 판 안 초점의 Esc 는 판이 받는다."""
    keydown = JS[JS.index("  host.onkeydown = (event) => {") :]
    line = (
        "if (event.key === 'Escape' && printOpen()) "
        "{ event.preventDefault(); setPrintOpen(false, true); return }"
    )
    closes = keydown.index(line)
    assert keydown.index("if (event.key === 'Escape' && keysOpen())") < closes
    assert closes < keydown.index("if (event.key === 'Escape' && S.tipFor && !tipBox.hidden)")
    assert closes < keydown.index("if (VIEW) {")
    inside = JS[
        JS.index("    sheetBox.onkeydown = (event) => {") : JS.index("    // 펼침 밖을 누르면")
    ]
    assert (
        "if (keysOpen()) setKeysOpen(false, true)\n"
        "        else if (printOpen()) setPrintOpen(false, true)\n"
        "        else escapeSheet(true)"
    ) in inside
    section = _section()
    assert "if (event.key === 'Escape') { event.preventDefault(); setPrintOpen(false, true) }" in (
        section
    )


def test_enter_in_the_minimum_letter_box_keeps_the_focus_inside_the_panel() -> None:
    """「최소 글자」 칸의 Enter 는 값만 정하고 초점을 칸에 남긴다 — 초점을 놓으면(`blur`) 문서
    몸으로 빠져 이어 누른 Esc 가 판에 닿지 않고 판이 열린 채 남는다."""
    section = _section()
    keydown = section[section.index("printMinInput.onkeydown = ") :]
    assert keydown.startswith(
        "printMinInput.onkeydown = (event) => "
        "{ if (event.key === 'Enter') printMinInput.onchange() }"
    )
    assert "printMinInput.blur()" not in section


def test_unmounting_drops_the_outside_press_listener_and_the_print_frame() -> None:
    """판 밖 누르기는 문서에서 한 번만 듣고(`S.onPrintPointer`) 내릴 때 떼며, 남은 인쇄 틀도
    걷는다."""
    section = _section()
    assert "document.addEventListener('pointerdown', S.onPrintPointer, true)" in section
    cleanup = JS[
        JS.index("  return () => {", JS.index("Streamlit 은 마지막 실행이 돌려준 정리 함수")) :
    ]
    assert "document.removeEventListener('pointerdown', S.onPrintPointer, true)" in cleanup
    assert "if (S.printFrame) S.printFrame.remove()" in cleanup


def test_after_printing_the_focus_comes_back_from_the_frame_to_the_print_button() -> None:
    """인쇄 창을 닫아 틀을 걷을 때(`afterprint`) 초점을 틀이 쥐고 있었으면 인쇄 전 자리(「레이아웃
    인쇄」 단추)로 돌린다 — 틀과 함께 걷히면 초점이 body 로 빠져 Esc(고른 것 풀기) · 단축키가
    편집기에 닿지 않는다. 틀이 쥐지 않았으면(사용자가 이미 다른 곳을 눌렀으면) 초점을 옮기지
    않는다."""
    section = _section()
    run = section[section.index("  function runPrint() {") : section.index("const PRINT_FIELDS")]
    done = run[run.index("const done = () => {") : run.index("const go = () => {")]
    held = "const held = frame.getRootNode().activeElement === frame"
    assert held in done
    assert done.index(held) < done.index("frame.remove()")
    assert "if (held) printToggle.focus({ preventScroll: true })" in done
    assert "win.addEventListener('afterprint', () => setTimeout(done, 0))" in run


def test_choices_are_remembered_in_this_browser_only() -> None:
    """고른 값은 이 브라우저(localStorage)에만 — 파이썬으로 보내지 않는다(React 결정 7 쪽)."""
    section = _section()
    assert "const PRINT_STORE_KEY = 'capa.space.print.v1'" in section
    assert "printChoice(stored)" in section
    assert "setStateValue(" not in section


def test_the_minimum_letter_is_a_number_box_whose_blank_shows_the_automatic_letter() -> None:
    """「최소 글자」 는 적는 칸이다(사내 요청 「정수 칸 3 ~ 20pt(비우면 자동)」) — 적을 수 있는
    범위는 순수 셈 표가 주고, 비면 안내 글이 지금 고른 값에서 종이에 설 가장 작은 설비명 글자를
    보인다. 들지 않아 빠질 이름이 있으면 인쇄 전에 그 수를 칸 곁 값으로 보인다. 적은 값은 순수 셈이
    거르고(`printChoice`), 초점이 칸에 있으면 적던 글을 덮지 않는다. 용지 · 장수를 골라도 적은 값은
    그대로 남는다."""
    panel = HTML[HTML.index('<section class="sle-print') :]
    box = panel[panel.index('<input class="sle-print-minpt"') :]
    assert 'type="number"' in box[: box.index(">")] and "aria-label" in box[: box.index(">")]
    section = _section()
    assert "printMinInput.min = String(PRINT_SETTINGS.minPtRange[0])" in section
    assert "printMinInput.max = String(PRINT_SETTINGS.minPtRange[1])" in section
    fit = section[
        section.index("function syncPrintPt() {") : section.index("function syncPrint() {")
    ]
    assert "if (!isFocused(printMinInput)) showPrintPt()" in fit
    assert "plan && plan.leastPt ? `자동 ${plan.leastPt}` : '자동'" in fit
    assert "printMiss.textContent = left ? `이름 빠짐 ${left}` : ''" in fit
    assert "S.printChoice = printChoice({ ...S.printChoice, [field]: value })" in section
    assert (
        "S.printChoice = printChoice({ ...S.printChoice, minPt: printMinInput.value })" in section
    )
    assert "printCaptions(plan.view, plan.mpu, plan.markMinPt, em)" in section
    assert "{ hidden, minPt: plan.minPt }" in section


def test_typing_a_minimum_letter_does_not_rebuild_the_buttons() -> None:
    """글자를 적다가 곧바로 장수 단추를 누르면 칸의 값 확정(change)이 누름보다 먼저 온다 — 그때 판
    단추를 다시 세우면 누르던 단추가 사라져 누름이 먹지 않는다. 값 확정은 칸 몫(`syncPrintPt`)만
    다시 그린다."""
    section = _section()
    change = section[section.index("printMinInput.onchange = () => {") :]
    change = change[: change.index("\n  }\n")]
    assert "syncPrintPt()" in change and "syncPrint()" not in change
    fit = section[
        section.index("function syncPrintPt() {") : section.index("function syncPrint() {")
    ]
    assert "replaceChildren" not in fit


_SYNC_PRINT = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
let made = 0
let active = null
let panel = null
function node(tag) {
  const out = {
    tagName: tag.toUpperCase(), className: '', type: '', dataset: {}, attrs: {}, children: [],
    parentElement: null, textContent: '', disabled: false, onclick: null,
    setAttribute(name, value) { out.attrs[name] = String(value) },
    getAttribute(name) { return name in out.attrs ? out.attrs[name] : null },
    removeAttribute(name) { delete out.attrs[name] },
    append(...kids) { for (const kid of kids) { kid.parentElement = out; out.children.push(kid) } },
    replaceChildren(...kids) {
      for (const kid of out.children) kid.parentElement = null
      out.children = []
      out.append(...kids)
    },
    querySelectorAll() {
      const found = []
      const walk = (at) => {
        for (const kid of at.children) {
          if (kid.tagName === 'BUTTON' && kid.dataset.pick) found.push(kid)
          walk(kid)
        }
      }
      walk(out)
      return found
    },
    focus() { active = out },
    get isConnected() {
      let at = out
      while (at.parentElement) at = at.parentElement
      return at === panel
    },
  }
  return out
}
const document = { createElement: (tag) => { if (tag === 'button') made += 1; return node(tag) } }
panel = node('section')
const boxes = {}
for (const [field] of input.fields) {
  boxes[field] = node('div')
  panel.append(boxes[field])
}
panel.querySelector = (selector) => boxes[/data-field="([^"]+)"/.exec(selector)[1]]
const printPanel = panel
const PRINT_FIELDS = input.fields
const S = { printChoice: { ...input.choice } }
const PRINT = {}
const printGo = node('button')
const printOpen = () => true
const expanded = (list) => list
const selectedItems = () => []
const noPickReason = () => '고른 호기 없음'
const printChoice = (choice) => choice
const rememberPrint = () => {}
const bindTip = () => {}
const syncPrintPt = () => {}
const printValueWord = (field, value) => `${field}:${value}`
const lockWith = (button, reason) => { button.disabled = Boolean(reason) }
const setText = (one, text) => { if (one.textContent !== text) one.textContent = text }
const setAttr = (one, name, value) => {
  if (one.getAttribute(name) !== value) one.setAttribute(name, value)
}
%s
const pick = (key) => panel.querySelectorAll().find((button) => button.dataset.pick === key)
const checked = () => panel.querySelectorAll()
  .filter((button) => button.getAttribute('aria-checked') === 'true')
  .map((button) => button.dataset.pick)
syncPrint()
const first = made
pick('paper|A4').focus()
const held = active
pick('paper|A3').stamp = 'A3'
syncPrint()
const again = { made: made - first, held: active === held && held.isConnected, checked: checked() }
pick('paper|A3').onclick()
const pressed = { made: made - first, kept: pick('paper|A3').stamp === 'A3', checked: checked() }
PRINT_FIELDS[1][1].push(9)
syncPrint()
const grown = {
  made: made - first,
  pages: boxes.pages.children.map((spot) => spot.children[0].dataset.pick),
  paperKept: pick('paper|A3').stamp === 'A3',
  locked: pick('scope|pick').disabled,
}
process.stdout.write(JSON.stringify({ first, again, pressed, grown }))
"""


def test_a_rerun_keeps_the_print_choice_buttons_and_the_focus_on_them() -> None:
    """판이 열린 채 회차가 다시 와도(저절로 다시 묻는 색 기준 · 기준일 · 오늘 넘어감) 고를 단추를
    다시 세우지 않는다 — 다시 세우면 초점을 쥔 단추가 문서에서 빠져 초점이 사라지고 Esc 가 판에 닿지
    않는다. 같은 단추에 고른 표시 · 잠금만 고친다(누름도 그 단추 그대로). 고를 값이 바뀐 칸만 다시
    세운다."""
    start = JS.index("    printMiss.textContent = left ? `이름 빠짐 ${left}` : ''\n  }\n")
    start = JS.index("\n  }\n", start) + len("\n  }\n")
    code = JS[start : JS.index("  S.printSync = syncPrint", start)]
    fields = [
        ["paper", ["A4", "A3"]],
        ["pages", [1, 2, 4]],
        ["margin", [0, 5]],
        ["scope", ["floor", "pick"]],
    ]
    choice = {"paper": "A4", "pages": 1, "margin": 5, "scope": "floor", "minPt": None}
    out = run_js_json(
        _SYNC_PRINT % code,
        what="인쇄 판 단추 회차",
        stdin=json.dumps({"fields": fields, "choice": choice}),
    )
    assert out["first"] == 9
    assert out["again"] == {
        "made": 0,
        "held": True,
        "checked": ["paper|A4", "pages|1", "margin|5", "scope|floor"],
    }
    assert out["pressed"] == {
        "made": 0,
        "kept": True,
        "checked": ["paper|A3", "pages|1", "margin|5", "scope|floor"],
    }
    assert out["grown"] == {
        "made": 4,
        "pages": ["pages|1", "pages|2", "pages|4", "pages|9"],
        "paperKept": True,
        "locked": True,
    }


# ------------------------------------------------------------------------------- 인쇄 전용 문서


def test_printing_uses_a_hidden_frame_document_not_a_new_window_or_a_file() -> None:
    """인쇄 전용 문서는 숨은 iframe(그 문서만의 @page — 앱 전역 인쇄 여백과 안 부딪힘)이고 그 창의
    인쇄를 부른다. 새 창(팝업 막힘) · 파일 내려받기 단추는 없다(설비 화면 내려받기 = 관리자와
    부딪히지 않게)."""
    section = _section()
    assert "document.createElement('iframe')" in section
    assert "frame.srcdoc = doc" in section
    assert "win.print()" in section
    assert "printPageCss(plan.sheet)" in section
    for banned in ("window.open(", "download", "createObjectURL", "parentWindow.print"):
        assert banned not in section, banned
    frame = CSS[CSS.index(".sle-print-frame {") :]
    frame = frame[: frame.index("}")]
    assert "opacity: 0" in frame and "pointer-events: none" in frame
    assert "position: fixed" in frame and "display: none" not in frame


def test_the_print_document_is_tied_to_the_page_not_to_mm() -> None:
    """도면 · 제목 칸 자리는 쪽에 견준 %(순수 셈 `printPlace`)로만 적는다 — 폭 · 높이 · 자리를 mm 로
    적으면 1mm 가 종이의 1mm 로 찍히지 않는 인쇄에서 그림이 종이 일부에만 남는다. 쪽 칸이 창 크기의
    100% 라 숨은 틀은 고른 용지 크기다(mm 는 이 두 줄뿐)."""
    section = _section()
    section = section[: section.index("const PRINT_FIELDS")]
    assert "node.setAttribute('style', printPlace(plan.sheet, {" in section
    assert "map.setAttribute('style', printPlace(plan.sheet, page.map))" in section
    assert re.findall(r".*\}mm.*", section) == [
        "    frame.style.width = `${plan.sheet.w}mm`",
        "    frame.style.height = `${plan.sheet.h}mm`",
    ]


def test_the_title_strip_stays_inside_the_sheet_margins_and_off_the_stamp_edge() -> None:
    """제목 칸은 도면 아래 남는 자리를 다 쓰되 쪽의 여백(`plan.sheet` 의 left · right · foot) 안에
    선다 — 사내 프린터가 출력한 사람 정보를 찍는 짧은 변까지다. 여백 고르기는 「5mm · 표기 자리만」
    이다. 그 변은 늘 비우므로 「여백 없음」 이라 하지 않는다."""
    section = _section()
    band = section[section.index("function printBandSvg(") :]
    assert "Math.max(plan.sheet.h - plan.sheet.foot - plan.band.top, 1)" in band
    assert "const width = printRoomW(plan.sheet)" in band
    assert "{ left: plan.sheet.left, top: plan.band.top, w: width, h: height }" in band
    assert "if (field === 'margin') return value ? `${value}mm` : '표기 자리만'" in section
    start = HTML.index('<section class="sle-print')
    panel = HTML[start : HTML.index("</section>", start)]
    assert "용지의 짧은 변 1cm(A3 는 1.4cm)는 늘 비웁니다" in panel and "여백 없음" not in panel


def test_names_come_from_the_material_and_screen_text_is_dropped() -> None:
    """화면 그림을 떠서 쓰되 글자는 모두 걷고(작아서 안 만들어진 이름이 소리 없이 빠지지 않게)
    이름표는 도면 재료와 순수 셈에서 다시 쓴다 — 설비명 · 영역 · 기둥 · 그 밖 요소 이름표."""
    section = _section()
    drawing = section[section.index("function printDrawing(") :]
    assert "'text', 'title']" in drawing
    for source in ("plan.units", "plan.zones", "plan.columns", "printCaptions("):
        assert source in drawing, source
    assert "printMaterial()" in section and "S.items.values()" in section


def test_a_moduled_unit_is_drawn_as_one_box_with_the_heaviest_module_look() -> None:
    """모듈로 나뉜 설비(`plan.merged`)는 배율과 상관없이 Main 설비 하나로 그린다(2026-12-15 요청).
    재료는 모듈마다 Main 설비명(`group`)을 싣고, 화면 그림을 뜬 뒤 첫 모듈 상자(면 · 테 · 빗금 ·
    표지 자리)를 모듈을 감싼 범위로 넓히고 나머지 모듈 상자를 걷는다. 따로 붙는 Main 설비명 알약은
    없다. 테 · 빗금은 짜기가 정한 꼴(`bundle.look` — 모듈 가운데 가장 무거운 상태, 배포 점검 보드 답
    D2 (다))대로 상태 class 를 모두 다시 단다(꼴에 없는 것은 걷음 — 첫 모듈 꼴이 남지 않게). 재료의
    모듈 꼴(`looks`)은 화면 상자의 상태 class 다. 「!」 · 운영 비가동은 짜기가 합친 표지
    (`plan.badges[lead]`)대로 단다 — 모듈 하나라도 있으면. 설비명은 짜기가 첫 모듈 이름으로 실은
    Main 설비명(`plan.units`)이다."""
    section = _section()
    material = section[
        section.index("function printMaterial(") : section.index("function printTitle(")
    ]
    assert (
        "looks: PRINT_BUNDLE_LOOKS.flat().filter((look) => group.classList.contains(look))"
        in material
    )
    assert "group: item.group ? String(item.group) : null," in material
    assert "sle-group-name-pill" not in section and "sle-group-name-text" not in section
    drawing = section[
        section.index("function printDrawing(") : section.index("function printDocument(")
    ]
    merged = drawing[drawing.index("for (const bundle of plan.merged || [])") :]
    merged = merged[: merged.index("for (const node of base.querySelectorAll('*'))")]
    assert "if (id !== bundle.lead) units.get(id)?.remove()" in merged
    assert (
        "lead.querySelectorAll('.sle-rect, .sle-hatch, .sle-ring-out, .sle-ring')" in merged
        and "setBox(node, bundle.x, bundle.top, bundle.w, bundle.h)" in merged
    )
    assert (
        "for (const look of PRINT_BUNDLE_LOOKS.flat()) "
        "lead.classList.toggle(look, (bundle.look || []).includes(look))" in merged
    )
    assert "lead.classList.toggle('has-flag', Boolean(badge && badge.flag))" in merged
    assert "lead.classList.toggle('is-offline', Boolean(badge && badge.offline))" in merged
    # 표지 다시 놓기(plan.badges) · 설비명(plan.units)보다 앞이다.
    assert drawing.index("plan.merged") < drawing.index("Object.entries(plan.badges || {})")


def test_left_out_names_ride_in_every_page_title_strip() -> None:
    """빠진 설비명(`plan.missing` — 인쇄 물음 보드 답 P4 (다))은 쪽마다 제목 칸 칸으로 싣는다 — 글은
    순수 셈 `printTitleCells` 가 파이썬 낱말로 짓는다. 알림창 글(`printNote`)은 그대로다."""
    section = _section()
    document = section[
        section.index("function printDocument(") : section.index("function sendPrintNote(")
    ]
    assert "prefix: plan.prefix, missing: plan.missing })" in document
    assert (
        "if (failed || hidden) sendPrintNote("
        "failed ? { failed: true } : { hidden, minPt: plan.minPt })" in section
    )


def test_mark_captions_are_pushed_inside_the_print_range_like_column_labels() -> None:
    """요소 이름표(「출입문」 같은)는 화면 자리 규칙대로 선 뒤 찍을 범위 안으로 민다 — 글 폭은 인쇄
    글꼴로 잰 굵은 글(700, `.sle-mark-text`)이고 밀기는 순수 셈(`printCaptionInside`)이다."""
    section = _section()
    start = section.index("function printCaptions(")
    captions = section[start : section.index("function printHostCss(")]
    width = "em(caption.text, 700) * caption.size"
    assert f"printCaptionInside(caption, {width}, caption.size * 1.2, view)" in captions
    # 이름표 넷(글자 · 베이 번호 · 도형 · 문 같은 요소)이 모두 밀기를 지난다.
    assert captions.count("out.push(") == 1
    assert captions.count("put({") == 4


def test_the_pick_scope_takes_the_pick_view_button_material() -> None:
    """「고른 곳」 범위는 「고른 곳 보기」 단추와 같은 재료로 잰다 — 같은 고른 것(묶음째), 지금
    무대의 전체 보기 상자(`baseBox()`) · 여백(`margin()`), 단추의 확대 상한(`zoomToBox` 기본
    `MAX_ZOOM` — 목록 줄 찾아가기의 `LIST_ROW_ZOOM` 이 아니다). 두 셈이 같다는 맞대기는
    `test_space_print_fit_js` 다."""
    section = _section()
    picked = "expanded(selectedItems())"
    assert (
        f"printPickView({picked}, {{ w: W(), h: H() }}, baseBox(), margin(), MAX_ZOOM)" in section
    )
    button = JS[JS.index("  zoomSel.onclick = () => {") :][:160]
    assert f"const list = {picked}" in button and "zoomToBox(bbox(list))" in button
    assert "function zoomToBox(box, cap = MAX_ZOOM) {" in JS


def test_failures_and_left_out_names_reach_the_alarm_only_when_there_is_something() -> None:
    """빠진 설비명 · 인쇄 실패만 `printNote` 를 한 번 보낸다(보내면 앱이 한 번 돈다 — UI-NTF-02 ·
    03)."""
    section = _section()
    assert section.count("setTriggerValue('printNote'") == 1
    assert "if (failed || hidden) sendPrintNote(" in section
    assert "sendPrintNote({ failed: true })" in section


def test_the_dark_theme_still_prints_light() -> None:
    """인쇄 문서는 밝은 팔레트 변수(`print.palette`)와 색 바꾸기 표(`print.recolor`)로 칠한다."""
    section = _section()
    assert "PRINT.palette" in section and "PRINT.recolor" in section
    assert "printRecolor(" in section


def test_the_pure_fit_file_is_registered_ahead_of_the_editor() -> None:
    joined = space_layout_editor._EDITOR_JS
    assert PRINT_JS in joined
    assert joined.index("const PRINT_SETTINGS") < joined.index("export default function")


# ------------------------------------------------------------------------------- 파이썬 재료


def test_the_print_payload_is_light_whatever_the_theme() -> None:
    with theme.pinned_mode("light"):
        light = space_layout_editor._palette()
    with theme.pinned_mode("dark"):
        payload = space_layout_editor._print_payload(
            ("C1", "2F"), "설비 시나리오 · 운영 · r3", True
        )
    assert payload["palette"] == light
    # 편집기가 읽는 칸만 싣는다(영역 · 그룹 색은 `recolor` 표로 바꾼다).
    assert sorted(payload) == ["assumption", "palette", "recolor", "words"]
    assert payload["assumption"] is True
    words = payload["words"]
    assert words["title"] == "C1 2F 레이아웃"
    assert words["scenario"] == "설비 시나리오 · 운영 · r3"
    for key in (
        "asOf",
        "printed",
        "scale",
        "page",
        "prefix",
        "assumption",
        "missing",
        "missingMore",
        "improveRange",
    ):
        assert words[key] == space_layout_editor.PRINT_WORDS[key]
    assert "{date}" in words["asOf"] and "{mm}" in words["scale"] and "{n}" in words["page"]
    assert words["missing"] == "이름 빠짐 {n} — {names}"
    assert words["missingMore"] == "{names} 외 {n}"
    # 개선 섬의 조회 범위 칸 — 편집기가 `{from}` · `{to}` 에 범위 끝 날짜를 끼운다(S7).
    assert "{from}" in words["improveRange"] and "{to}" in words["improveRange"]


def test_the_recolor_table_maps_dark_group_colours_and_is_empty_in_light() -> None:
    with theme.pinned_mode("light"):
        assert space_layout_editor.print_recolor() == {}
    with theme.pinned_mode("dark"):
        table = space_layout_editor.print_recolor()
    dark_default = tokens.palette_value("dark", "SPACE_UNIT_DEFAULT_FILL").upper()
    light_default = tokens.palette_value("light", "SPACE_UNIT_DEFAULT_FILL").upper()
    if dark_default != light_default:
        assert table[dark_default] == light_default
    assert all(re.fullmatch(r"#[0-9A-F]{6}", key) for key in table)
    assert all(re.fullmatch(r"#[0-9A-F]{6}", value) for value in table.values())


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (
            {"hidden": 3, "minPt": 7},
            "C1 2F 레이아웃 인쇄 · 최소 글자로 들어가지 않은 설비명 3개를 빼고 "
            "찍었습니다(최소 7pt)",
        ),
        (
            {"hidden": 1, "minPt": 6},
            "C1 2F 레이아웃 인쇄 · 최소 글자로 들어가지 않은 설비명 1개를 빼고 "
            "찍었습니다(최소 6pt)",
        ),
        ({"failed": True}, "C1 2F 레이아웃 인쇄 · 인쇄 문서를 만들지 못했습니다"),
        ({"hidden": 0}, None),
        ({"hidden": True}, None),
        ({}, None),
    ],
)
def test_the_note_text_says_what_happened(payload: Mapping[str, Any], expected: str | None) -> None:
    text = space_layout_editor.print_note_text(("C1", "2F"), payload)
    if expected is None:
        assert text is None
    else:
        assert text is not None and text.startswith(expected)


def test_a_note_from_an_old_drawing_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    got: list[Mapping[str, Any]] = []

    class _Slot:
        def __init__(self, key: str, kind: object) -> None:
            self.key = key

        def peek(self) -> object:
            return {"printNote": stored[self.key]}

    stored = {"now": {"epoch": "e2", "hidden": 2}, "old": {"epoch": "e1", "hidden": 2}}
    monkeypatch.setattr(space_layout_editor, "SessionSlot", _Slot)
    space_layout_editor._dispatch_print_note("now", "e2", got.append)
    space_layout_editor._dispatch_print_note("old", "e2", got.append)
    space_layout_editor._dispatch_print_note("now", "e2", None)
    assert got == [{"epoch": "e2", "hidden": 2}]


def test_legend_entries_carry_the_print_swatch_material() -> None:
    """범례 칸은 화면 견본(`css`)과 함께 인쇄 견본 재료(`look` · `fill`)를 싣고, 편집기로 가는 길이
    둘을 남긴다."""
    with theme.pinned_mode("light"):
        choice: ColorChoice = default_color_choice()
        counts = {LEGEND_PRE_ARRIVAL: 2, LEGEND_UNCONFIRMED: 1, space_layout.LEGEND_DEFAULT: 5}
        entries = space_legend_entries(counts, choice=choice)
    looks = {entry["label"].split(" ")[0]: entry["look"] for entry in entries}
    assert looks["반입"] == "pre" and looks["미확인"] == "flag" and looks["그"] == "fill"
    default = next(entry for entry in entries if entry["look"] == "fill")
    assert re.fullmatch(r"#[0-9A-Fa-f]{6}", default["fill"])
    cleaned = space_layout_editor._clean_legend({"entries": entries, "asOf": ""})
    assert cleaned is not None
    assert [entry.get("look") for entry in cleaned["entries"]] == [
        entry["look"] for entry in entries
    ]
    assert all("fill" in entry for entry in cleaned["entries"] if entry["look"] == "fill")
    junk = space_layout_editor._clean_legend(
        {"entries": [{"label": "x", "css": "", "inner": "", "look": 3, "fill": "red"}]}
    )
    assert junk is not None and junk["entries"] == [{"label": "x", "css": "", "inner": ""}]


def test_shortening_legend_marks_say_how_they_print() -> None:
    """「필요 단축」 범례의 임박 테는 배지째 종이에 없어 인쇄 제목 칸이 빼는 모양(`imminent`)이고,
    「흐림」 은 흐린 기본 면(`dim`)으로 그린다 — 회색 면 견본으로 잘못 서지 않게."""
    with theme.pinned_mode("light"):
        entries = space_layout.shortening_legend_entries({"s": 2}, {}, dim=True)
    looks = {entry["label"]: entry.get("look") for entry in entries}
    assert looks["임박 테"] == "imminent"
    assert looks["흐림 = 단축 없음"] == "dim"
    cleaned = space_layout_editor._clean_legend({"entries": entries, "asOf": ""})
    assert cleaned is not None
    assert {entry["label"]: entry.get("look") for entry in cleaned["entries"]} == looks
    assert "imminent" in PRINT_JS[PRINT_JS.index("const PRINT_SCREEN_ONLY_LOOKS") :][:80]
    assert "look === 'dim'" in _section()


# ------------------------------------------------------------------------------- 화면(AppTest)


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """`_EDITOR` 대역 — 받은 data 를 적고, `NOTE_KEY` 가 있으면 층 보기가 인쇄 뒤 `printNote` 를
    보낸 것처럼 `on_printNote_change` 를 부른다(AppTest 는 JS 를 못 돌린다)."""
    recorded: list[dict[str, Any]] = []

    def _stub(**kwargs: Any) -> None:
        import streamlit as st

        data = kwargs["data"]
        recorded.append(data)
        note = st.session_state.pop(NOTE_KEY, None)
        if note is not None and data.get("mode") == "view" and data.get("scope") == "floor":
            st.session_state[kwargs["key"]] = {"printNote": {"epoch": data["epoch"], **note}}
            kwargs["on_printNote_change"]()

    monkeypatch.setattr(space_layout_editor, "_EDITOR", _stub)
    return recorded


def _open(tmp_path: Path) -> AppTest:
    database = tmp_path / "space_print.duckdb"
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    repository.save_snapshot(_baseline(), _master(), _downtime())
    clear_equipment_repository()
    app = AppTest.from_string(_page_script(PAGE, database), default_timeout=90)
    app.query_params["floor"] = "C1-1F"
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    return app


def _floor_view(calls: list[dict[str, Any]]) -> dict[str, Any]:
    found = [c for c in calls if c.get("scope") == "floor" and c.get("mode") == "view"]
    assert found
    return found[-1]


def test_the_floor_view_carries_the_print_material_and_left_out_names_reach_the_alarm(
    tmp_path: Path, calls: list[dict[str, Any]]
) -> None:
    """층 보기 data `print` 는 제목 칸 낱말(층 이름을 채운 제목 · 값 자리 남은 기준일)과 밝은
    팔레트를 싣고, 브라우저가 빠진 설비명을 알려 오면 알림창 · Alarm 한 마디다. 옛 epoch 값 · 알릴
    것 없는 값은 버린다."""
    app = _open(tmp_path)
    data = _floor_view(calls)
    words = data["print"]["words"]
    assert words["title"] == "C1 1F 레이아웃"
    assert words["asOf"] == "기준일 {date}"
    assert data["print"]["palette"]["font"] == data["palette"]["font"]

    app.session_state[NOTE_KEY] = {"hidden": 2, "minPt": 7}
    app.run()
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    notes = [note.value.replace("\\", "") for note in flashed(app, "info")]
    assert any(
        "C1 1F 레이아웃 인쇄 · 최소 글자로 들어가지 않은 설비명 2개" in note for note in notes
    ), notes

    for stale in ({"hidden": 5, "minPt": 7, "epoch": "old"}, {"hidden": 0}):
        app.session_state[NOTE_KEY] = stale
        app.run()
        app.run()
        assert not any("설비명 5개" in note.value for note in flashed(app, "info"))

    # 인쇄 문서를 짓지 못하면 실패 알림창(오류 단계) 한 마디다(UI-NTF-02).
    app.session_state[NOTE_KEY] = {"failed": True}
    app.run()
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    errors = [note.value.replace("\\", "") for note in flashed(app, "error")]
    assert any("C1 1F 레이아웃 인쇄 · 인쇄 문서를 만들지 못했습니다" in note for note in errors), (
        errors
    )


def test_the_live_print_tables_cover_every_face_in_dark_and_are_empty_in_light() -> None:
    """새 두 색 기준을 켠 어두운 화면의 인쇄 — 열두 면이 모두 밝은 면으로 바뀌고 글자색은 면으로
    찾는다(어두운 「가동」 의 흰 글자는 밝은 면에서 검정이다). 있던 색 바꿈표와 같은 열쇠는 같은
    값을 낸다. 밝은 화면은 바꿀 것이 없다."""
    with theme.pinned_mode("light"):
        assert space_layout_editor.print_live_colors() == ({}, {})
    with theme.pinned_mode("dark"):
        fills, inks = space_layout_editor.print_live_colors()
        recolor = space_layout_editor.print_recolor()
    now, light, light_inks = (
        tokens.palette_value(mode, name)
        for mode, name in (
            ("dark", "SPACE_LIVE_FILLS"),
            ("light", "SPACE_LIVE_FILLS"),
            ("light", "SPACE_LIVE_INKS"),
        )
    )
    assert len(now) == 12
    for code, fill in now.items():
        assert fills[fill.upper()] == light[code].upper(), code
        assert inks[fill.upper()] == light_inks[code].upper(), code
    assert tokens.palette_value("dark", "SPACE_LIVE_INKS")["run"] == "#FFFFFF"
    assert inks[now["run"].upper()] == "#111111"
    assert {key: value for key, value in recolor.items() if fills.get(key, value) != value} == {}


def _drawing() -> str:
    section = _section()
    return section[
        section.index("function printDrawing(") : section.index("function printDocument(")
    ]


def test_a_bundle_wears_the_face_of_its_first_judged_module() -> None:
    """새 색 기준에서 모듈로 나뉜 설비는 **판정이 있는 첫 모듈**의 면 · 글자 · 빗금 · 들여다볼
    테다 — 첫 모듈만 멈춘(운영 비가동) 묶음이 빈 면으로 찍히지 않게. 모두 판정이 없거나 다른 색
    기준이면 지금처럼 첫 모듈 것이다."""
    drawing = _drawing()
    picker = drawing[
        drawing.index("const faceOf = (id) => {") : drawing.index(
            "for (const bundle of plan.merged || [])"
        )
    ]
    items = {
        "A": {"id": "A", "fill": "#F7F8FA"},
        "B": {"id": "B", "fill": "#9C1A24", "live": {"code": "down", "watch": ""}},
        "C": {"id": "C", "fill": "#A3C4B3", "live": {"code": "run", "watch": ""}},
        "solo": {"id": "solo", "fill": "#FBDC7E", "live": {"code": "idle"}},
    }
    script = f"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const S = {{ items: new Map(Object.entries(input.items)) }}
const out = input.cases.map(([on, ids, id]) => {{
  const LIVE = on ? {{}} : null
  const plan = {{ merged: ids.length ? [{{ lead: ids[0], ids }}] : [] }}
  {picker}
  return faceOf(id).id
}})
process.stdout.write(JSON.stringify(out))
"""
    cases = [
        [True, ["A", "B", "C"], "A"],
        [True, ["C", "B"], "C"],
        [False, ["A", "B", "C"], "A"],
        [True, ["A"], "A"],
        [True, ["A", "B"], "solo"],
    ]
    out = run_js_json(script, what="묶음 면", stdin=json.dumps({"items": items, "cases": cases}))
    assert out == ["B", "C", "A", "A", "solo"]


def test_a_bundle_hatch_and_watch_ring_follow_the_wrapped_box() -> None:
    """한 객체로 묶은 설비의 판정 빗금 · 들여다볼 테는 모듈을 감싼 범위로 다시 긋고, 들여다볼 테는
    면을 준 모듈의 것이다(반입 전 점선 테와는 섞지 않는다 — 테 자리가 하나다). 선은 밝은 면의 글자색
    이고 `print.inks` 가 면으로 찾는다."""
    drawing = _drawing()
    merged = drawing[drawing.index("for (const bundle of plan.merged || [])") :]
    merged = merged[: merged.index("for (const node of base.querySelectorAll('*'))")]
    assert "lead.querySelector('.sle-rect').style.fill = face.fill" in merged
    assert (
        "lead.classList.toggle('is-watch', Boolean(face.live && face.live.watch) "
        "&& !lead.classList.contains('is-pre'))" in merged
    )
    redo = drawing[drawing.index("const inks = ") : drawing.index("const labels = el('g'")]
    assert "find((one) => one.lead === group.dataset.id) || { x: item.x, top: svgTop(item)" in redo
    assert "liveHatch(box.x, box.top, box.w, box.h, LIVE_HATCH_STEP)" in redo
    assert "box.w + grow * 2, box.h + grow * 2" in redo
    assert "inks[String(item.fill || '').toUpperCase()]" in redo
    assert "if (!item || !LIVE) continue" in redo
    # 이름 글자색도 면을 준 모듈의 것이다 — 첫 모듈(멈춤 · 빈 면)의 검정이 짙은 면에 남지 않게.
    names = drawing[drawing.index("for (const label of plan.units || [])") :]
    assert "const unit = faceOf(label.id)" in names
    # 반출/이설 예정 테에 닿는 이름은 테두리를 가늘게 두르고, 판정 글은 짜기가 테 안쪽에 놓은
    # 자리에 그린다.
    assert "const rim = exitRim(label.id)" in names
    assert "const spot = said ? label.live : null" in names and "printLiveSpot(" not in drawing
    assert "printRecolor((LIVE && unit && unit.ink) || (live && live.style.fill), recolor)" in names


def test_the_judged_word_material_follows_what_the_drawing_wears() -> None:
    """짜기(`printPlan`)가 이름 꼴 · 판정 글 자리를 함께 고르도록 편집기가 설비마다 판정 글과
    테가 상자 안으로 들어온 몫(mm)을 준다(`printLiveOf` — `printPlanFor` 가 넘긴다). 그리기와
    같은 판정이다: 낱 설비는 화면 상자의 class(반출/이설 예정 테 2.5px · 들여다볼 테와 겹치면
    3.25px · 들여다볼 테만이면 바탕색 한 겹이 1.25px 들어온다), 묶음은 판정이 있는 첫 모듈의
    글 · 들여다볼 테와 짜기가 정한 꼴(반입 전이면 들여다볼 테 없음)이다. 다른 색 기준이거나
    글이 없으면 null."""
    section = _section()
    assert "em, live: printLiveOf })" in section[section.index("function printPlanFor(") :]
    decls = "\n".join(
        _js_decl(head)
        for head in (
            "const PRINT_WATCH_PX = ",
            "function printRimPx(exit, watch) {",
            "function printLiveOf(unit) {",
        )
    )
    script = f"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const out = input.cases.map(([on, items, classes, unit]) => {{
  const LIVE = on ? {{}} : null
  const S = {{
    items: new Map(Object.entries(items)),
    groups: new Map(Object.entries(classes).map(([id, list]) => [
      id, {{ classList: {{ contains: (name) => list.includes(name) }} }},
    ])),
  }}
  {decls}
  const got = printLiveOf(unit)
  return got && {{ text: got.text, px: +(got.rim * 96 / 25.4).toFixed(4) }}
}})
process.stdout.write(JSON.stringify(out))
"""
    down = {"live": {"text": "고장", "watch": ""}}
    low = {"live": {"text": "−11%", "watch": "low"}}
    items = {
        "A": {"id": "A"},
        "B": {"id": "B", **low},
        "C": {"id": "C", **down},
        "D": {"id": "D", "live": {"code": "run"}},
    }
    one = {"id": "C", "looks": []}
    cases = [
        [True, items, {"C": []}, one],
        [True, items, {"C": ["is-exitplan"]}, one],
        [True, items, {"C": ["is-exitplan", "is-watch"]}, one],
        [True, items, {"C": ["is-watch"]}, one],
        [False, items, {"C": ["is-watch"]}, one],
        [True, items, {"D": ["is-watch"]}, {"id": "D", "looks": []}],
        [True, items, {}, {"id": "A", "ids": ["A", "B", "C"], "look": []}],
        [True, items, {}, {"id": "A", "ids": ["A", "B"], "look": ["is-exitplan", "is-stopped"]}],
        [True, items, {}, {"id": "A", "ids": ["A", "B"], "look": ["is-pre"]}],
        [True, items, {}, {"id": "A", "ids": ["A", "C"], "look": []}],
        [True, items, {}, {"id": "A", "ids": ["A", "D", "B"], "look": []}],
    ]
    out = run_js_json(script, what="판정 글 재료", stdin=json.dumps({"cases": cases}))
    assert out == [
        {"text": "고장", "px": 0},
        {"text": "고장", "px": 2.5},
        {"text": "고장", "px": 3.25},
        {"text": "고장", "px": 1.25},
        None,
        None,
        {"text": "−11%", "px": 1.25},
        {"text": "−11%", "px": 3.25},
        {"text": "−11%", "px": 0},
        {"text": "고장", "px": 0},
        None,
    ]
