# Purpose: Space 편집기의 문 · 반입구 연결 층 정규화 · 선택 칸 · 복사 · 그림 글을 node 로 검사한다.

"""문 · 반입구의 「연결 층」 편집기 몫.

순수 판정(`linkName` · `cleanLook` · `lookText`)은 `// <mark-look>` 구획이고 파이썬
`floor_layout_mark.mark_look` 과 대조한다. 선택 칸 「연결」(`syncLinkProps` · `setLinks` — 여럿
골라도 고른 문 · 반입구 모두에, 되돌리기 한 번)과 이름표 글(`sideCaption` — 「→ C1 2F」)은 editor.js
글자 그대로 떼어 node 로 돌린다(node · bun 이 없으면 건너뛰고 CI 에서는 실패 —
`test_space_module_group._node`). 복사 · 붙여넣기는 `test_space_editor_tools._run_clipboard` 를
그대로 쓴다. 배선 · 실제 모습은 자산 글자와 브라우저로 본다.
"""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from space_editor_js import JS
from space_editor_js import between as _between
from space_editor_js import block as _block
from test_space_editor_tools import _run_clipboard
from test_space_module_group import _js_decl, _node

from capa_simulation.components import space_layout_editor
from capa_simulation.services.floor_layout_mark import LINK_NAME_MAX, link_name, mark_look

ASSETS = space_layout_editor._ASSETS
CSS = (ASSETS / "editor.css").read_text(encoding="utf-8")
HTML = (ASSETS / "editor.html").read_text(encoding="utf-8")
_LOOK = re.compile(r"// <mark-look>\n(?P<body>.*?)\n\s*// </mark-look>", re.S)

_PURE_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
process.stdout.write(JSON.stringify({
  max: LINK_NAME_MAX,
  names: input.names.map((value) => linkName(value)),
  looks: input.looks.map(([kind, look]) => lookText(cleanLook(look, kind))),
  allowed: input.allowed.map((value) => lookAllowed('link', value, 'door')),
}))
"""


@pytest.mark.parametrize(
    "raw",
    ["C1 2F", " C1-2F ", "C1 -  2F", "C2--1F", "동관 지하1", "", "  - ", "A" * 11 + " " + "B" * 12],
)
def test_the_editor_folds_a_link_like_python(raw: str) -> None:
    out = _node(_PURE_RUNNER % _block(_LOOK), {"names": [raw], "looks": [], "allowed": []})
    assert out["max"] == LINK_NAME_MAX
    assert out["names"] == [link_name(raw)]


@pytest.mark.parametrize("kind", ["door", "shutter"])
@pytest.mark.parametrize(
    "look",
    [{"link": "C1 2F"}, {"link": " C1-2F "}, {"link": ""}, {"link": None}, {}],
)
def test_the_editor_and_python_agree_on_the_canonical_link_text(kind: str, look: Any) -> None:
    """편집기가 쥐고 보내는 정규 글이 파이썬 `mark_look` 과 같다 — 같은 값이면 바뀜 판정 · 지문이
    갈리지 않는다."""
    payload = {"names": [], "looks": [[kind, json.loads(json.dumps(look))]], "allowed": []}
    (text,) = _node(_PURE_RUNNER % _block(_LOOK), payload)["looks"]
    assert text == mark_look({"look": look}, kind, "M1")


def test_the_editor_drops_bad_links_the_server_would_refuse() -> None:
    """파이썬은 틀린 꼴을 거부하지만 편집기는 그릴 수 있는 것만 쥔다 — 틀린 꼴 · 다른 종류의 link 는
    뺀다. 판정은 정규 글만 받는다(빈 글 · 접지 않은 글은 아니다)."""
    out = _node(
        _PURE_RUNNER % _block(_LOOK),
        {
            "names": ["C1", 12, None, "C1 2F 3"],
            "looks": [
                ["door", {"link": "C1"}],
                ["door", {"link": 12}],
                ["shutter", {"link": "A" * 12 + " " + "B" * 12}],
                ["arrow", {"link": "C1 2F"}],
                ["zone", {"link": "C1 2F"}],
            ],
            "allowed": ["C1 2F", "C1-2F", "", 3],
        },
    )
    assert out["names"] == ["", "", "", ""]
    assert out["looks"] == ["", "", "", "", ""]
    assert out["allowed"] == [True, False, False, False]


# ------------------------------------------------------------------------------- 선택 칸


_INSPECTOR_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
const FAB = input.fab
const MIXED = '__mixed'
const LINK_TARGETS = input.targets
class Option { constructor(text, value) { this.text = text; this.value = value } }
const markLink = { options: [], value: '', replaceChildren(...nodes) { this.options = nodes } }
const linkProps = { hidden: true }
const S = { items: new Map(), groups: new Map(), selection: [] }
const undo = []
const pushUndo = (ops) => undo.push(ops)
const drawn = []
const position = (_group, item) => drawn.push(item.id)
const drawSelectionBox = () => {}
const updateStatus = () => {}
let resynced = 0
const syncInspector = () => { resynced += 1 }
const selectedItems = () => S.selection.map((id) => S.items.get(id))
%s
for (const [id, kind, look] of input.marks) {
  S.items.set(id, { id, kind, look: cleanLook(look, kind), x: 1, y: 1, w: 4, h: 4 })
}
const steps = {}
const sync = () => {
  syncLinkProps(selectedItems())
  return {
    hidden: linkProps.hidden,
    options: markLink.options.map((o) => [o.text, o.value]),
    value: markLink.value,
  }
}
for (const [name, ids, value] of input.steps) {
  S.selection = ids
  if (value !== null) setLinks(value)
  steps[name] = { ...sync(), looks: ids.map((id) => lookText(S.items.get(id).look)) }
}
const op = undo[0] ? undo[0][0] : null
if (op) Object.assign(S.items.get(op.id), op.before)
process.stdout.write(JSON.stringify({
  steps,
  undo: undo.map((ops) => ops.map((o) => [o.op, o.id, lookText(o.before.look)])),
  undone: op ? lookText(S.items.get(op.id).look) : null,
  drawn,
  resynced,
}))
"""
_INSPECTOR_DECLS = (
    "const isMark = ",
    "const snapshot = ",
    "const linkOf = ",
)


def _inspector(**payload: Any) -> dict[str, Any]:
    body = "\n".join(_js_decl(head) for head in _INSPECTOR_DECLS)
    body += "\n" + _between("  const isLinkable = ", "  // 고른 것 가운데 뒤집을 수 있는 것")
    return _node(_INSPECTOR_RUNNER % (_block(_LOOK), body), payload)


def test_the_link_field_lists_the_targets_and_sets_every_chosen_door_in_one_undo() -> None:
    """「연결」 칸 — 고른 것 가운데 문 · 반입구가 있으면 선다. 목록은 「연결 없음」 + `linkTargets`
    에 고른 것이 가리킨 목록 밖 층 (비활성이 되었거나 없는 층 — 값이 「연결 없음」 으로 잘못 보이지
    않게)을 더한다. 값이 다르면 「여러 값」. 바꾸면 고른 문 · 반입구 모두의 모양 값(look.link)을
    갈아 끼우고 되돌리기 한 번이다(영역은 건드리지 않는다). 「연결 없음」 은 키를 뺀다."""
    out = _inspector(
        fab=False,
        targets=["C1 2F", "C2 1F"],
        marks=[
            ["S1", "shutter", {"link": "C1 2F"}],
            ["D1", "door", {"link": "C9 1F"}],
            ["D2", "door", {}],
            ["Z1", "zone", {}],
        ],
        steps=[
            ["zoneOnly", ["Z1"], None],
            ["one", ["S1"], None],
            ["mixed", ["S1", "D1", "Z1"], None],
            ["set", ["S1", "D1", "D2", "Z1"], "C2 1F"],
            ["same", ["S1", "D1"], "C2 1F"],
            ["clear", ["D2"], ""],
        ],
    )
    steps = out["steps"]
    assert steps["zoneOnly"]["hidden"] is True
    one = steps["one"]
    assert one["hidden"] is False and one["value"] == "C1 2F"
    assert one["options"] == [
        ["여러 값", "__mixed"],
        ["연결 없음", ""],
        ["C1 2F", "C1 2F"],
        ["C2 1F", "C2 1F"],
    ]
    mixed = steps["mixed"]
    assert mixed["value"] == "__mixed"
    assert mixed["options"][-1] == ["C9 1F", "C9 1F"]
    assert steps["set"]["looks"] == ['{"link":"C2 1F"}'] * 3 + [""]
    assert steps["set"]["value"] == "C2 1F"
    assert steps["clear"]["looks"] == [""] and steps["clear"]["value"] == ""
    # 되돌리기 — 「set」 한 번(셋), 바뀐 것 없는 「same」 은 기록이 없고 칸만 다시 맞춘다, 「clear」
    # 한 번.
    assert out["undo"] == [
        [
            ["set", "S1", '{"link":"C1 2F"}'],
            ["set", "D1", '{"link":"C9 1F"}'],
            ["set", "D2", ""],
        ],
        [["set", "D2", '{"link":"C2 1F"}']],
    ]
    assert out["resynced"] == 1
    assert out["undone"] == '{"link":"C1 2F"}'
    assert out["drawn"] == ["S1", "D1", "D2", "D2"]


def test_fab_has_no_link_field() -> None:
    out = _inspector(
        fab=True,
        targets=["C1 1F"],
        marks=[["S1", "shutter", {"link": "C1 2F"}]],
        steps=[["one", ["S1"], None]],
    )
    assert out["steps"]["one"]["hidden"] is True


def test_a_copied_door_keeps_its_link_in_the_look_only() -> None:
    """Ctrl+C/V 요소 복사(`clipOf` → `readMark`)에 연결 층이 모양 값으로 따라간다. 바깥 `link`(FAB
    층 블록의 연결 · 파이썬이 펼친 칸)는 문 · 반입구에 쥐지 않는다."""
    out = _run_clipboard(
        fab=False,
        blocked=False,
        marks=[
            ["D1", "door", 10, 20, 4, 4, {"link": "C9 9F", "look": {"link": "C1 2F"}}],
            ["S1", "shutter", 40, 20, 8, 4, {"label": "반입구", "look": {"link": "C2-1F"}}],
        ],
        copy=["D1", "S1"],
    )
    assert out["paste1"]["marks"] == [
        ["door", '{"link":"C1 2F"}', ""],
        ["shutter", '{"link":"C2 1F"}', "반입구"],
    ]
    assert [item[-1] for item in out["paste1"]["items"]] == ["", ""]


def test_a_door_pasted_on_the_floor_it_links_to_drops_the_link() -> None:
    """다른 층에서 복사한 문 · 반입구를 그것이 가리키던 층에 붙이면 연결을 뗀다(자기 층으로 가는
    통로는 없다 — 3D 도 통로로 치지 않는다). 다른 층을 가리키는 연결은 그대로 따라간다."""
    out = _run_clipboard(
        fab=False,
        blocked=False,
        floor="C1 2F",
        marks=[
            ["D1", "door", 10, 20, 4, 4, {"look": {"link": "C1-2F"}}],
            ["S1", "shutter", 40, 20, 8, 4, {"label": "반입구", "look": {"link": "C1 3F"}}],
        ],
        copy=["D1", "S1"],
    )
    assert out["paste1"]["marks"] == [
        ["door", "", ""],
        ["shutter", '{"link":"C1 3F"}', "반입구"],
    ]


# ------------------------------------------------------------------------------- 그림 글


_CAPTION_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
const MARK_KINDS = { door: { name: '문' }, shutter: { name: '반입구' }, arrow: { name: '동선' } }
%s
const rows = input.marks.map((m) => [sideCaption(m), markTitle(m)])
process.stdout.write(JSON.stringify({ rows }))
"""


def test_a_linked_door_draws_an_arrow_to_its_floor_beside_its_label() -> None:
    """문 · 반입구의 바깥 이름표는 이름표 뒤에 「→ C1 2F」 를 잇는다 — 이름표가 없으면 연결 층만,
    연결이 없으면 이름표 그대로. 풍선 · 선택 칸 이름도 연결 층을 단다. 동선은 연결이 없다."""
    decls = "\n".join(
        _js_decl(head)
        for head in (
            "const bayCaption = ",
            "const linkOf = ",
            "const sideCaption = ",
            "const markKindName = ",
            "const markTitle = ",
        )
    )
    out = _node(
        _CAPTION_RUNNER % (_block(_LOOK), decls),
        {
            "marks": [
                {"kind": "door", "label": "", "look": {"link": "C1 2F"}},
                {"kind": "shutter", "label": "반입구 북", "look": {"link": "C1 2F"}},
                {"kind": "shutter", "label": "반입구", "look": {}},
                {"kind": "door", "label": "", "look": {}},
                {"kind": "arrow", "label": "동선", "look": {"link": "C1 2F"}},
            ]
        },
    )
    assert out["rows"] == [
        ["→ C1 2F", "문 · → C1 2F"],
        ["반입구 북 → C1 2F", "반입구 · 반입구 북 · → C1 2F"],
        ["반입구", "반입구 · 반입구"],
        ["", "문"],
        ["동선", "동선 · 동선"],
    ]


def test_the_link_text_is_drawn_on_screen_and_on_paper_from_the_same_caption() -> None:
    """화면(`drawMark`)과 레이아웃 인쇄(`printCaptions`)가 같은 이름표 글(`sideCaption`)을 같은 자리
    규칙으로 쓴다 — 이름표 없는 연결된 문도 선다. 글자 색은 이름표 색(요소 글자색)이다."""
    draw = _between("function drawMark(", "function appendHandles(")
    assert "const words = sideCaption(item)" in draw
    assert "if (words && caption.shown && (item.kind === 'shutter'" in draw
    assert "shape.append(text(words, placement[0], placement[1], fs, placement[2]))" in draw
    captions = _between("function printCaptions(", "function printHostCss(")
    assert "} else if (sideCaption(item) && (item.kind === 'shutter'" in captions
    assert (
        "put({ text: sideCaption(item), x: spot[0], y: spot[1], size: fs, anchor: spot[2], ink })"
        in captions
    )


# ------------------------------------------------------------------------------- 배선


def test_the_link_field_is_wired_like_the_other_inspector_fields() -> None:
    """선택 칸 「연결」 은 층에만(FAB 층 블록 「연결」 과 같은 낱말 · 같은 꼴의 고르기) 서고, 여럿
    고른 선 칸처럼 숨길 때 자리를 비운다. 적용값은 모양 값으로 싣고(바깥 `link` 는 층 블록만) 바뀜
    판정 · 되돌리기는 모양 값을 따른다."""
    props = HTML[HTML.index('class="sle-linkprops') : HTML.index('class="sle-turns"')]
    assert 'class="sle-linkprops sle-floor-only" hidden role="group" aria-label="연결 층"' in props
    assert '<span>연결</span><select class="sle-mark-link" aria-label="연결 층"></select>' in props
    assert '<span>연결</span><select class="sle-block-link" aria-label="연결 층"></select>' in HTML
    assert ".sle-lineprops, .sle-linkprops { display: flex;" in CSS
    assert ".sle-linkprops[hidden]" in CSS
    # 고를 층은 data `linkTargets`(층 이름 글 목록 — FAB 층 블록 「연결」 과 같은 칸)이다.
    assert (
        "const LINK_TARGETS = (Array.isArray(data.linkTargets) ? data.linkTargets : []).map(String)"
        in JS
    )
    inspector = _between("  function syncInspector() {", "  function syncLineProps(")
    assert "syncLinkProps(chosen)" in inspector
    assert (
        "markLink.onchange = () => { if (markLink.value !== MIXED) setLinks(markLink.value) }" in JS
    )
    payload = _between("const marksPayload = ", "...S.passthrough")
    assert "look: cleanLook(m.look, m.kind)," in payload
    assert "...(m.kind === 'block' ? { link: m.link || '' } : {})," in payload
    read = _between("const readMark = ", "function initFromData(")
    assert "link: String(raw.kind) === 'block' ? String(raw.link || '') : ''," in read
    assert "|| lookText(o.look) !== lookText(item.look)" in _between(
        "function isChanged(", "function isRenamed("
    )
