# Purpose: 게임 문서 약속(팔레트 색 · HTML 주입 · 인라인 · 바깥 주소 · 문법 · 글 다듬기)을 본다.

"""커뮤니티 화면이 같은 출처 iframe 으로 띄우는 게임 문서(`/village.html`)의 파일 약속.

게임은 남이 보낸 이름 · 말을 그리므로 HTML 로 넣는 길(`innerHTML` 등)을 아예 두지 않고, 문서에는
인라인 스크립트 · 꼴 · 바깥 주소를 두지 않는다(사내 PC 는 바깥에 못 나간다). 색은 `palette.js`
한곳에 이름으로 두고 본문 · 꼴 파일은 이름만 쓴다. 남의 글을 다듬는 규칙(`rules/text.js` 의
`cleanText`)은 허브와 같아야 한다 — 제어 문자(Cc) · `<` · `>` 만 걷고 코드 포인트로 자른다(이모지
결합 글자가 깨지지 않게).

Purpose 머리 · HTML 주입 · 직접 통신 · 모듈 문법은 입구 `game.js` 하나가 아니라
`frontend/village` 아래 모든 `.js` 에 건다 — 하위 폴더까지 훑어 나눈 모듈이 그물 밖으로 빠지지
않게. 부모 다리는 입구가 잡는다.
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
STYLE = GAME_DIR / "village.css"
TEXT_RULES = GAME_DIR / "rules" / "text.js"
_COLOR_LITERAL = re.compile(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(")
_HTML_SINK = re.compile(
    r"\.innerHTML\b|\.outerHTML\b|insertAdjacentHTML|document\.write|\beval\s*\(|new\s+Function\b"
)
_NETWORK = re.compile(
    r"\bfetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts|window\.claude"
)
_EXTERNAL = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:|//)")


def _game_modules() -> list[Path]:
    """`frontend/village` 아래 모든 `.js` — 하위 폴더까지(`glob("*.js")` 는 하위를 빠뜨린다)."""
    modules = sorted(GAME_DIR.rglob("*.js"))
    assert GAME in modules and PALETTE in modules, "게임 모듈을 훑는 자리가 바뀌었는가"
    return modules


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
