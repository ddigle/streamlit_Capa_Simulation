# Purpose: 도면(`editor.js`)이 설비 판정의 글자 · 빗금 · 테를 상자에 놓는 셈과 키보드로 간 호기 이름의 표지를 node 로 본다.

"""색 기준 「설비 상태」 · 「효율 차이」 의 글자 자리(`liveSpot`)와 빗금 길(`liveHatch`)은 편집기의
`// <live-text>` 토막이고, 부품을 만들고 걷는 일은 `syncLive` 하나다. 토막을 글자 그대로 떼어
돌린다. `syncLive` 는 DOM 대역으로 — 무엇을 만들고 치우는가와 배율을 몇 번 재는가만 본다.
"""

from __future__ import annotations

import re
from typing import Any

import pytest
from space_editor_js import between
from test_space_module_group import _node

_TEXT = between("// <live-text>", "// </live-text>")
_SPOTS = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
process.stdout.write(JSON.stringify({
  spots: input.spots.map((one) => liveSpot(one)),
  hatches: input.hatches.map((one) => liveHatch(...one)),
}))
"""
# 전체 보기(1600)의 C1 2F 상자 하나에 짧은 글 두 자 — 이름표는 숨은 배율이다.
_BOX: dict[str, Any] = {
    "w": 39,
    "h": 26,
    "em": 2.12,
    "name": 0,
    "flag": False,
    "offline": False,
    "corner": 0,
    "rim": 0,
    "cap": 14,
}
# 그 상자가 다른 호기와 겹쳤을 때 오른쪽 위 삼각의 변(높이의 0.4).
_CORNER = 10.4


def _spots(*changes: dict[str, Any]) -> list[dict[str, float] | None]:
    out = _node(_SPOTS % _TEXT, {"spots": [{**_BOX, **one} for one in changes], "hatches": []})
    return list(out["spots"])


def _lines(*boxes: tuple[float, ...]) -> list[list[tuple[float, float, float, float]]]:
    out = _node(_SPOTS % _TEXT, {"spots": [], "hatches": [list(box) for box in boxes]})
    number = r"(-?[\d.]+)"
    pattern = re.compile(rf"M{number} {number}L{number} {number}")
    return [
        [tuple(float(value) for value in found) for found in pattern.findall(path)]  # type: ignore[misc]
        for path in out["hatches"]
    ]


def test_the_word_stands_in_the_middle_when_the_name_is_hidden() -> None:
    (plain,) = _spots({})
    assert plain is not None
    assert (plain["x"], plain["y"]) == (19.5, 13)
    assert 11.5 < plain["px"] <= 12


def test_the_word_steps_aside_for_the_corner_badges() -> None:
    """「!」 는 오른쪽 위, 비가동은 왼쪽 위다 — 하나면 옆으로 비키고, 둘이면 그 아래 띠로 간다."""
    flag, both = _spots({"flag": True}, {"flag": True, "offline": True})
    assert flag is not None and both is not None
    assert flag["x"] == pytest.approx(11.75) and flag["y"] == 13
    assert flag["px"] == pytest.approx(9.67, abs=0.01)
    assert both["x"] == 19.5 and both["y"] == pytest.approx(20.75)


def test_the_word_clears_the_overlap_corner_and_the_flag_it_pushes_in() -> None:
    """다른 호기와 겹치면 오른쪽 위에 삼각이 서고 「!」 가 그만큼 안으로 들어온다 — 글자는 「!」
    아래 띠로 내려간다. 「!」 가 없으면 삼각에 닿지 않는 동안 가운데 그대로다."""
    flag, alone, tight = _spots(
        {"flag": True, "corner": _CORNER},
        {"corner": _CORNER},
        {"w": 30, "corner": _CORNER},
    )
    assert flag is not None and alone is not None and tight is not None
    assert flag["x"] == 19.5 and flag["y"] == pytest.approx(20.75)
    assert flag["px"] == pytest.approx(9.03, abs=0.01)
    assert (alone["x"], alone["y"]) == (19.5, 13)
    assert tight["x"] < 15 or tight["y"] > 13, "가운데 글자가 삼각에 닿는 폭이면 비킨다"


def test_the_word_goes_under_a_shown_name_and_hides_when_too_small() -> None:
    """이름은 옮기지도 줄이지도 않는다 — 글자가 이름 아래 띠로 간다. 화면 7px 아래면 통째로
    숨긴다(자르거나 줄임표를 달지 않는다)."""
    named, tiny, narrow = _spots(
        {"w": 63, "h": 42, "name": 8}, {"w": 13, "h": 8}, {"w": 10, "h": 10}
    )
    assert named is not None
    assert named["x"] == 31.5 and named["y"] == pytest.approx(33.9)
    assert tiny is None and narrow is None


def test_the_word_never_touches_the_box_edge_the_name_or_a_badge() -> None:
    """상자 크기 · 이름 · 표식 · 겹침 삼각 · 테를 바꿔 가며 — 글자 칸이 상자 안이고 이름 · 표식과
    겹치지 않는다."""
    cases = [
        {
            "w": w,
            "h": h,
            "em": em,
            "name": name,
            "flag": flag,
            "offline": offline,
            "corner": min(11, w * 0.4, h * 0.4) if lapped else 0,
            "rim": rim,
        }
        for w in (20, 31, 39, 61, 90)
        for h in (12, 21, 26, 41, 60)
        for em in (1.06, 2.12, 2.9)
        for name in (0, 7, 10)
        for flag in (False, True)
        for offline in (False, True)
        for lapped in (False, True)
        for rim in (0, 2.5)
    ]
    shown = 0
    for case, spot in zip(cases, _spots(*cases), strict=True):
        if spot is None:
            continue
        shown += 1
        half_w, half_h = spot["px"] * case["em"] / 2, spot["px"] * 0.39
        left, right = spot["x"] - half_w, spot["x"] + half_w
        top, bottom = spot["y"] - half_h, spot["y"] + half_h
        assert left >= case["rim"] and right <= case["w"] - case["rim"], (case, spot)
        assert top >= 0 and bottom <= case["h"] + 0.01, (case, spot)
        # 삼각의 빗변은 (폭 − 변, 0) 에서 (폭, 변) 이다.
        assert not case["corner"] or right - (case["w"] - case["corner"]) < top, (case, spot)
        if case["name"]:
            assert top >= case["h"] / 2 + case["name"] * 0.39 - 0.01, (case, spot)
            continue
        badge = min(7, case["w"] * 0.3, case["h"] * 0.3)
        if badge < 3:
            continue
        under = top >= badge * 2
        pushed = badge * 2 + 1.5 + case["corner"]
        assert not case["flag"] or under or right <= case["w"] - pushed, (case, spot)
        assert not case["offline"] or under or left >= badge * 2 + 1.5, (case, spot)
    assert shown > len(cases) // 4


def test_the_judgement_hatch_leans_the_other_way_and_stays_inside() -> None:
    """정지 중 빗금과 반대로 왼쪽 위 → 오른쪽 아래다. 선은 상자 안에서 끝나고, 가운데를 지나는 선이
    없어 가운데 글자(「?」)가 선 위에 서지 않는다. 아주 작은 상자에도 선이 남는다."""
    wide, small = _lines((0, 0, 6, 4, 1.2), (10, 20, 1.9, 1.9, 1.2))
    assert len(wide) == 6 and len(small) == 2
    for lines, (x0, y0, w, h) in ((wide, (0, 0, 6, 4)), (small, (10, 20, 1.9, 1.9))):
        for x1, y1, x2, y2 in lines:
            assert x1 < x2 and y1 < y2
            assert x0 <= x1 and x2 <= x0 + w and y0 <= y1 and y2 <= y0 + h
            # 기울기 1 인 선과 상자 가운데의 거리 — 선 사이(1.2)의 절반이다.
            away = abs((x0 + w / 2 - x1) - (y0 + h / 2 - y1)) / 2**0.5
            assert away > 0.55


_SYNC = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
let made = 0
const el = (tag, attrs) => {
  made += 1
  return node(tag, attrs)
}
function node(tag, attrs) {
  const kept = { ...(attrs || {}) }
  const vars = {}
  const classes = new Set(kept.class ? [kept.class] : [])
  const out = {
    tag, kept, vars, classes, parent: null, textContent: '', children: [],
    get parentNode() { return out.parent },
    get childElementCount() { return out.children.length },
    append: (...made) => { for (const one of made) { one.parent = out; out.children.push(one) } },
    style: { setProperty: (k, v) => { vars[k] = v }, removeProperty: (k) => { delete vars[k] } },
    setAttribute: (k, v) => { kept[k] = v }, getAttribute: (k) => kept[k],
    classList: {
      contains: (k) => classes.has(k),
      toggle: (k, on) => { if (on) classes.add(k); else classes.delete(k) },
    },
    before: (one) => { one.parent = out.parent }, after: (one) => { one.parent = out.parent },
    remove: () => {
      if (out.parent) out.parent.children = out.parent.children.filter((one) => one !== out)
      out.parent = null
    },
  }
  return out
}
const setBox = (one, x, y, w, h) => { Object.assign(one.kept, { x, y, width: w, height: h }) }
const svgTop = (item) => item.y
const labelEm = () => 2
const textScale = () => 1
const [HALO_GAP_PX, FOCUS_GAP_PX, FILTER_GAP_PX, WATCH_PX, LIVE_HATCH_STEP] = [3, 5, 5, [2, 4], 1.2]
const CORNER_PX = 11
// 호기 겹(`.sle-items`) 바로 위에 서는 겹 하나 — `layer.after` 가 세우고 `remove` 가 걷는다.
const sheet = node('svg')
const marks = node('g', { class: 'sle-marks' })
const layer = {
  after: (one) => sheet.append(one),
  get nextElementSibling() { return sheet.children[0] || marks },
}
const svg = node('svg')
%s
%s
const group = node('g')
const [filterRing, focusRing] = [node('rect'), node('rect')]
const label = node('text', { 'font-size': 0.1 })
label.style.display = 'none'
const inside = { '.sle-label': label, '.sle-focus-ring': focusRing, '.sle-filter-ring': filterRing }
group.querySelector = (name) => inside[name]
group.__parts = {}
for (const name of ['halo', 'hatch', 'ringOut', 'ring', 'arrival']) {
  const part = node(name)
  part.parent = group
  group.__parts[name] = part
}
let measured = 0
const seen = input.turns.map((live) => {
  group.classList.toggle('is-watch', Boolean(live && live.watch))
  for (const name of ['is-exitplan', 'is-filter-out', 'is-overlap', 'has-flag']) {
    group.classList.toggle(name, Boolean(live && live[name]))
  }
  const item = { x: 0, y: 0, w: 6, h: 4, fill: '#FFFFFF', ink: '#111111', live }
  syncLive(group, item, () => { measured += 1; return 0.1 })
  const { liveHatch, liveText, halo, ring } = group.__parts
  const raised = sheet.children[0] ? sheet.children[0].children : []
  const at = liveText && liveText.style.display === '' ? [liveText.kept.x, liveText.kept.y] : null
  return {
    at, ring: ring.kept.x, focus: focusRing.kept.x, filter: filterRing.kept.x,
    layers: sheet.children.length,
    raised: raised.map((one) => ({
      w: one.vars['--watch-w'], out: one.classes.has('is-filter-out'),
      names: one.children.map((each) => each.kept.class),
      x: one.children.map((each) => each.kept.x),
    })),
    made, measured, hatch: Boolean(liveHatch && liveHatch.parent),
    text: liveText && liveText.parent && liveText.style.display === '' ? liveText.textContent : '',
    parts: Object.keys(group.__parts).length, classes: [...group.classes],
    vars: Object.keys(group.vars), halo: halo.kept.x,
  }
})
process.stdout.write(JSON.stringify({ seen }))
"""


def _turns(*lives: dict[str, Any] | None) -> list[dict[str, Any]]:
    source = _SYNC % (
        _TEXT,
        between("  function raiseWatch(group, on, ring, around) {", "  // ---"),
    )
    return list(_node(source, {"turns": list(lives)})["seen"])


def _live(**parts: Any) -> dict[str, Any]:
    return {"code": "mid", "name": "±3% 안", "text": "", "hatch": False, "watch": "", **parts}


def test_parts_are_made_only_for_marked_units_and_removed_when_the_mark_goes() -> None:
    """면만 있는 호기(「±3% 안」 · 「가동」)와 다른 색 기준의 호기에는 부품도 배율 재기도 없다.
    판정이 걷히면 글 · 빗금 · 테가 남기던 것(class · CSS 변수 · 밀어낸 후광 틈)까지 되돌린다."""
    plain, off, watch, hatched, gone, again = _turns(
        _live(),
        None,
        _live(code="low2", text="−8%", watch="low"),
        _live(code="unknown", text="?", hatch=True),
        _live(),
        None,
    )
    for quiet in (plain, off):
        assert (quiet["made"], quiet["measured"], quiet["parts"]) == (0, 0, 5)
    # 글 · 빗금 길 둘과 위 겹(겹 · 테 묶음 · 테 둘) 넷.
    assert watch["made"] == 6 and watch["text"] == "−8%" and watch["parts"] == 7
    assert watch["vars"] == ["--watch-w"] and watch["halo"] < -0.3
    assert hatched["hatch"] and hatched["text"] == "?" and hatched["made"] == 6
    assert hatched["classes"] == ["is-hatched"] and hatched["vars"] == ["--live-fill"]
    assert hatched["halo"] == pytest.approx(-0.3)
    for empty in (gone, again):
        assert not empty["hatch"] and empty["text"] == "" and empty["parts"] == 5
        assert empty["classes"] == [] and empty["vars"] == []
        assert empty["halo"] == pytest.approx(-0.3)
    # 배율은 부품을 맞출 때만 잰다 — 걷은 다음 회차에는 재지 않는다.
    assert again["measured"] == gone["measured"] == 3


def test_the_watch_ring_stands_outside_the_box_and_over_the_neighbours() -> None:
    """들여다볼 테는 상자 바깥을 감싸고(이름을 덮지 않는다), 같은 테가 호기 겹 위에 한 벌 더 서서
    붙어 선 이웃이 덮지 못한다. 후광 · 초점 테 · 필터 테는 그 굵기만큼 더 밖이다. 걷히면 위 겹까지
    사라진다. 반출 예정 노랑과 겹친 테는 가장자리에 걸쳐 안쪽 절반이 늘 보이므로 올리지 않는다."""
    low = _live(code="low2", text="−8%", watch="low")
    watch, faded, leaving, gone = _turns(
        low, {**low, "is-filter-out": True}, {**low, "is-exitplan": True}, _live()
    )
    # 배율 0.1(화면 1px = 0.1칸) · 상자 60 × 40px → 테 4px, 가운데 선은 2px 밖.
    assert watch["ring"] == pytest.approx(-0.2)
    (rings,) = watch["raised"]
    assert rings["names"] == ["sle-watch-out", "sle-watch-in"] and rings["w"] == "4.00px"
    assert rings["x"] == pytest.approx([-0.2, -0.2]) and not rings["out"]
    assert watch["halo"] == pytest.approx(-0.7)
    assert watch["focus"] == watch["filter"] == pytest.approx(-0.9)
    assert faded["raised"][0]["out"] and faded["made"] == watch["made"]
    assert leaving["raised"] == [] and leaving["layers"] == 0 and leaving["ring"] == 0
    assert leaving["halo"] == pytest.approx(-0.725), "노랑을 감싼 굵은 테(바깥 4.25px) 밖이다"
    assert gone["layers"] == 0 and gone["ring"] == 0 and gone["focus"] == pytest.approx(-0.5)


def test_an_overlapped_unit_moves_its_word_away_from_the_pushed_flag() -> None:
    """겹침 삼각이 선 호기는 그 변(11px)까지 넘겨 자리를 잡는다 — 「!」 가 삼각 옆으로 들어와
    있다."""
    down = _live(code="down", text="고장")
    flag, lapped = _turns(
        {**down, "has-flag": True}, {**down, "has-flag": True, "is-overlap": True}
    )
    # 상자 60px 에서 「!」 15.5px 을 뺀 가운데, 삼각까지 빼면 5.5px 더 왼쪽.
    assert flag["at"] == pytest.approx([2.225, 2.0])
    assert lapped["at"] == pytest.approx([1.675, 2.0])


_FOCUS = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const VIEW = true
const isUnit = () => true
const S = { asOf: 'd', dataAsOf: 'd', items: new Map([['a', { id: 'a' }]]) }
const tip = { textContent: '' }
const group = { dataset: { id: 'a' }, querySelector: () => tip, __tipAt: null }
// 한 회차 — 컴포넌트 함수가 새로 불려 표지(LIVE_MARK)가 새 값이고, 상자는 첫 회차에만 짓는다.
function round(LIVE_MARK, first) {
%s
  const unitTip = (item) => liveWords(item.live)
%s
  if (first) {
%s
  }
}
const seen = input.rounds.map(([mark, name], index) => {
  S.items.get('a').live = { name }
  round(mark, index === 0)
  group.__tipAt = null
  group.onfocus()
  return tip.textContent
})
process.stdout.write(JSON.stringify({ seen }))
"""


def test_the_keyboard_name_is_written_by_the_round_that_is_on_screen() -> None:
    """호기 상자는 색 기준을 바꿔도 다시 짓지 않는다 — 상자를 지은 회차의 함수를 쥐면 키보드로 간
    호기의 이름에서 「(가상 데이터)」 가 빠져 지어낸 값이 실제 값처럼 읽힌다. 되돌린 뒤에는 표지가
    남지 않는다."""
    source = _FOCUS % (
        between("  const liveWords = (live) =>", "  function unitWords("),
        between("  function freshenTip(group) {", "  // 같은 epoch 회차에 받은"),
        between("    if (VIEW) group.onfocus = ", "    appendHandles(group)"),
    )
    rounds = [["", "가용"], ["가상 데이터", "고장"], ["", "가용"]]
    assert _node(source, {"rounds": rounds})["seen"] == ["가용", "고장(가상 데이터)", "가용"]
