# Purpose: 게임 문서 약속(색 · HTML 주입 · 인라인 · 바깥 주소 · 다리 · 문법 · 글 다듬기)을 본다.

"""커뮤니티 화면이 같은 출처 iframe 으로 띄우는 게임 문서(`/village.html`)의 파일 약속.

게임은 남이 보낸 이름 · 말을 그리므로 HTML 로 넣는 길(`innerHTML` 등)을 아예 두지 않고, 문서에는
인라인 스크립트 · 꼴 · 바깥 주소를 두지 않는다(사내 PC 는 바깥에 못 나간다). 색은 `palette.js`
한곳에 이름으로 두고 본문 · 꼴 파일은 이름만 쓴다. 남의 글을 다듬는 규칙(`rules/text.js` 의
`cleanText`)은 허브와 같아야 한다 — 제어 문자(Cc) · `<` · `>` 만 걷고 코드 포인트로 자른다(이모지
결합 글자가 깨지지 않게).

Purpose 머리 · HTML 주입 · 직접 통신 · 모듈 문법은 입구 `game.js` 하나가 아니라
`frontend/village` 아래 모든 게임 모듈(`.js` · `.mjs`)에 건다 — 하위 폴더까지 훑어 나눈 모듈이 그물
밖으로 빠지지 않게. 그물이 모르는 스크립트 꼴(`.ts` · `.cjs` 등)은 그 아래 두지 않는다. 부모 다리는
입구가 `window.parent` 로 잡고, 다른 모듈은 부모 · 위 창을 잡거나 `postMessage` 를 쓰지 않는다.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from js_runner import check_js_module, run_js_json

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND = PROJECT_ROOT / "frontend"
PAGE = FRONTEND / "village.html"
GAME_DIR = FRONTEND / "village"
GAME = GAME_DIR / "game.js"
PALETTE = GAME_DIR / "palette.js"
COLORS_MAX = 500
STYLE = GAME_DIR / "village.css"
TEXT_RULES = GAME_DIR / "rules" / "text.js"
_COLOR_LITERAL = re.compile(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(")
_HTML_SINK = re.compile(
    r"\.innerHTML\b|\.outerHTML\b|insertAdjacentHTML|document\.write|\beval\s*\(|new\s+Function\b"
)
_NETWORK = re.compile(
    r"\bfetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts|window\.claude"
)
# 다리 밖으로 닿는 길 — 부모 · 위 창 · 연 창 · 담은 틀을 잡거나 창 사이 말(postMessage)을 보냄.
# 입구 game.js 의 `window.parent`(다리 잡기)만 둔다. `top` 은 화면 자리 말(r.top · 'header.top' ·
# 지역 이름 top)과 갈리게, 창 이름 뒤에 오거나 맨 앞 이름에 `.` 이 붙을 때만 잡는다.
_BRIDGE_REACH = re.compile(
    r"\bparent\b|\bopener\b|\bframeElement\b|\bpostMessage\b"
    r"|\b(?:window|self|globalThis)\s*\.\s*top\b|(?<![\w.$])top\s*\."
)
_EXTERNAL = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:|//)")
# 그물이 훑는 게임 모듈 꼴과, 훑지 않아 두면 안 되는 스크립트 꼴(들이려면 그물을 함께 넓힌다)
_MODULE_SUFFIXES = frozenset({".js", ".mjs"})
_OTHER_SCRIPT_SUFFIXES = frozenset({".cjs", ".ts", ".mts", ".cts", ".jsx", ".tsx", ".wasm"})


def _scripts_under(root: Path) -> list[Path]:
    """그물이 훑는 게임 모듈(`.js` · `.mjs`) — 하위 폴더까지."""
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix in _MODULE_SUFFIXES)


def _other_scripts_under(root: Path) -> list[Path]:
    """그물이 훑지 않는 스크립트 꼴(`.ts` · `.cjs` 등) — 하위 폴더까지."""
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix in _OTHER_SCRIPT_SUFFIXES)


def _game_modules() -> list[Path]:
    """`frontend/village` 아래 모든 게임 모듈 — 하위 폴더까지(`glob("*.js")` 는 하위를 빠뜨린다)."""
    modules = _scripts_under(GAME_DIR)
    assert GAME in modules and PALETTE in modules, "게임 모듈을 훑는 자리가 바뀌었는가"
    return modules


def _reaches(line: str, *, entry: bool = False) -> bool:
    """다리 밖으로 닿는 자리인가 — 입구(`entry`)는 다리를 잡는 `window.parent` 를 빼고 본다."""
    return bool(_BRIDGE_REACH.search(line.replace("window.parent", "") if entry else line))


def _label(path: Path) -> str:
    """실패 말 · 시험 id 에 쓰는 이름 — 하위 폴더에 같은 파일 이름이 있어도 갈리게 폴더까지."""
    return path.relative_to(FRONTEND).as_posix()


def _code_lines(path: Path) -> list[tuple[int, str]]:
    """주석 줄(`//` 로 시작)을 뺀 줄 — 규칙을 적은 설명 줄이 걸리지 않게."""
    return [
        (number, line)
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if not line.lstrip().startswith("//")
    ]


class _PageScan(HTMLParser):
    """게임 문서의 스크립트 · 꼴 · 주소를 모은다."""

    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[dict[str, str | None]] = []
        self.inline_script = False
        self.styles = 0
        self.style_attrs: list[str] = []
        self.handlers: list[str] = []
        self.addresses: list[str] = []
        self._in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        if tag == "script":
            self.scripts.append(found)
            self._in_script = True
        if tag == "style":
            self.styles += 1
        for name, value in attrs:
            if name == "style":
                self.style_attrs.append(tag)
            if name.startswith("on"):
                self.handlers.append(f"{tag}[{name}]")
            if name in {"src", "href"} and value is not None:
                self.addresses.append(value)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_script = False

    def handle_data(self, data: str) -> None:
        if self._in_script and data.strip():
            self.inline_script = True


def test_the_game_files_start_with_their_purpose() -> None:
    for path in _game_modules():
        assert path.read_text(encoding="utf-8").startswith("// Purpose: "), _label(path)
    assert STYLE.read_text(encoding="utf-8").startswith("/* Purpose: ")


def test_the_palette_stays_small() -> None:
    """서로 다른 색이 500 을 넘지 않는다 — 새 그림은 있는 사다리를 먼저 쓴다."""
    found = re.findall(r"#[0-9a-f]{6}(?![0-9a-f])", PALETTE.read_text(encoding="utf-8").lower())
    assert 200 < len(set(found)) <= COLORS_MAX


def test_colors_live_only_in_the_palette() -> None:
    """색 글자는 `palette.js` 에만 — 게임 문서 · 본문 · 꼴은 이름만 쓴다."""
    files = sorted(path for path in GAME_DIR.rglob("*") if path.is_file()) + [PAGE]
    assert PALETTE in files
    found = [
        f"{_label(path)}:{number}"
        for path in files
        if path != PALETTE
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if _COLOR_LITERAL.search(line)
    ]
    assert not found, "팔레트 밖 색 글자:\n" + "\n".join(found)
    assert _COLOR_LITERAL.search(PALETTE.read_text(encoding="utf-8"))


def test_the_game_never_writes_html_from_strings() -> None:
    """남이 보낸 이름 · 말이 HTML 로 들어갈 길이 없다 — HTML 로 넣는 API 를 하나도 쓰지 않는다."""
    found = [
        f"{_label(path)}:{number}"
        for path in _game_modules()
        for number, line in _code_lines(path)
        if _HTML_SINK.search(line)
    ]
    assert not found, "HTML 주입 자리:\n" + "\n".join(found)


def test_the_game_talks_only_through_the_parent_bridge() -> None:
    """게임은 스스로 바깥에 나가지 않는다 — 소통은 부모가 단 `capaVillage` 하나로만."""
    found = [
        f"{_label(path)}:{number}"
        for path in _game_modules()
        for number, line in _code_lines(path)
        if _NETWORK.search(line)
    ]
    assert not found, "직접 통신 자리:\n" + "\n".join(found)
    reach = [
        f"{_label(path)}:{number}"
        for path in _game_modules()
        for number, line in _code_lines(path)
        if _reaches(line, entry=path == GAME)
    ]
    assert not reach, "다리 밖으로 닿는 자리(입구 다리 하나로만):\n" + "\n".join(reach)
    assert "window.parent" in GAME.read_text(encoding="utf-8")


def test_the_page_has_no_inline_code_or_outside_address() -> None:
    scan = _PageScan()
    scan.feed(PAGE.read_text(encoding="utf-8"))

    assert scan.scripts, "게임 본문 스크립트가 없음"
    assert all(script.get("src") and script.get("type") == "module" for script in scan.scripts)
    assert not scan.inline_script
    assert scan.styles == 0
    assert not scan.style_attrs
    assert not scan.handlers
    assert scan.addresses
    assert not [a for a in scan.addresses if _EXTERNAL.match(a) or not a.startswith("/")]


# 다리 그물이 잡아야 하는 줄 · 지나보내야 하는 줄(지금 모듈의 꼴)
_REACH_CAUGHT = [
    "window.parent.capaVillage.room.presence({ x: 1 });",
    "const p = window.parent;",
    "parent.postMessage({ t: 'x' }, '*');",
    "self.parent.capaVillage.me();",
    "globalThis.top.location.href;",
    "const w = window.top;",
    "top.capaVillage.room.presence({});",
    "window.opener.focus();",
    "window.frameElement.remove();",
    "channel.postMessage(1);",
]
_REACH_PASSED = [
    "const r = cv.getBoundingClientRect(); y = r.top;",
    "let top = st.bottom; top = Math.min(top, r.top);",
    "for (const q of ['header.top', '.bottom', '#side']) q;",
    "el.parentElement.append(x); el.parentNode;",
]


def test_the_bridge_net_catches_reaches_around_the_entry() -> None:
    """다리 그물 — 부모 · 위 창 · 연 창을 잡거나 창 사이 말을 보내는 줄은 잡고, 화면 자리
    `top` 같은 말은 지나보낸다. 입구는 다리를 잡는 `window.parent` 하나만 둔다."""
    assert [line for line in _REACH_CAUGHT if not _reaches(line)] == []
    assert [line for line in _REACH_PASSED if _reaches(line)] == []
    assert not _reaches("const p = window.parent;", entry=True)
    assert _reaches("window.parent.postMessage(1, '*');", entry=True)


def test_the_nets_walk_every_script_file(tmp_path: Path) -> None:
    """그물은 하위 폴더의 `.mjs` 까지 훑고, 그물이 모르는 스크립트 꼴은 `frontend/village`
    아래 두지 않는다."""
    for name in ("a.js", "feats/b.mjs", "rules/c.ts", "art/d.cjs", "e.css"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("// Purpose: 시험\n", encoding="utf-8")
    walked = [path.relative_to(tmp_path).as_posix() for path in _scripts_under(tmp_path)]
    other = [path.relative_to(tmp_path).as_posix() for path in _other_scripts_under(tmp_path)]
    assert walked == ["a.js", "feats/b.mjs"]
    assert other == ["art/d.cjs", "rules/c.ts"]
    assert not _other_scripts_under(GAME_DIR), "그물이 모르는 스크립트 꼴 — 그물을 함께 넓힌다"


@pytest.mark.parametrize("path", _game_modules(), ids=_label)
def test_the_game_modules_parse_as_es_modules(path: Path) -> None:
    completed = check_js_module(path.read_text(encoding="utf-8"), what=_label(path))

    assert completed.returncode == 0, completed.stderr


# 허브의 글 다듬기와 같은 답이어야 한다(제어 문자 · < > 만 걷고 코드 포인트로 자름, 공백은 그대로).
CLEAN_VECTORS: list[tuple[str, int, str]] = [
    ("안녕하세요", 80, "안녕하세요"),
    ("<b>hi</b>", 80, "bhi/b"),
    ("a\u0000b\u001fc\u007fd\u0085e", 80, "abcde"),
    ("\t줄\n바꿈\r", 80, "줄바꿈"),
    ("👨‍👩‍👧 가족", 80, "👨‍👩‍👧 가족"),
    ("❤️ 좋아", 80, "❤️ 좋아"),
    ("​x", 80, "​x"),
    ("x" * 100, 80, "x" * 80),
    ("가나다라마바사아자차카타파하", 12, "가나다라마바사아자차카타"),
    ("😀😀😀😀", 3, "😀😀😀"),
    ("<<>>", 80, ""),
]


def test_clean_text_follows_the_hub_rule() -> None:
    source = TEXT_RULES.read_text(encoding="utf-8")
    match = re.search(
        r"^export function cleanText\(s, max\) \{\n.*?^\}", source, re.MULTILINE | re.DOTALL
    )
    assert match, "rules/text.js 에 내보낸 cleanText 가 없음"
    script = (
        match.group(0).removeprefix("export ")
        + "\nconst cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
        + "\nprocess.stdout.write(JSON.stringify(cases.map(([s, max]) => cleanText(s, max))));"
    )
    cases = [[text, limit] for text, limit, _ in CLEAN_VECTORS]

    got = run_js_json(script, what="village cleanText", stdin=json.dumps(cases))

    assert got == [expected for _, _, expected in CLEAN_VECTORS]
