# Purpose: Guide 원문(마크다운)을 지금 앱 st.markdown 과 같은 풀이의 글 나무로 바꿔 화면이 그리기만
# 하게 한다.

"""Guide 글 나무(L50 권장 — 서버가 보기 좋은 글로 바꿔 내린다).

지금 앱은 Guide 원문(`guides/<화면>.md`)을 `st.markdown` 으로 그린다 — 브라우저의 CommonMark + GFM
풀이다.
새 서버는 같은 풀이 규칙으로 원문을 **글 나무**로 바꿔 내리고, 화면은 정해 둔 태그만 그린다(HTML
글을
내리지 않는다 — 화면이 innerHTML 을 쓰지 않는다). 원문은 요청마다 다시 읽는다 — 지금처럼 글만 고치면
다음 Guide 부터 바뀐다(배포 없이).

마디는 글자(`str`) 또는 `{"tag": 태그, "children": [...]}` 이고, 번호 목록은 `start`(1 이 아닐 때),
표
칸은 `align`(정렬 줄이 정했을 때)을 더 단다. 태그는 `TAGS` 뿐이다.

풀이 범위 — Guide 원문이 쓰는 꼴만(`unsupported` 가 원문 전부를 훑어 모르는 꼴을 시험에서 막는다):

- 블록: ATX 머리(`#` ~ `######`) · 문단(줄바꿈은 그대로 — 브라우저가 빈칸으로 보인다) · 글머리표 ·
번호
  목록(겹침 · 이어 쓰는 줄 · 게으른 이어짐 · 느슨한 목록은 칸마다 문단) · GFM 표(정렬 줄) · 들여 쓴
  코드(4칸).
- 줄 안: 코드(백틱) · 역슬래시 풀기 · 굵게 · 기울임(`*` · `_` — CommonMark 둘레 규칙과 「셋의 배수」
규칙) ·
  지움선(`~` · `~~` — GFM).
- 없는 것: 링크 · 그림 · 인용 · 펜스 코드 · HTML · 밑줄 머리(setext) · 가로줄 · 줄 끝 강제 줄바꿈.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Final

Node = Any  # str | dict[str, Any]

TAGS: Final = frozenset(
    {
        "h1", "h2", "h3", "h4", "h5", "h6", "p", "ul", "ol", "li",
        "table", "thead", "tbody", "tr", "th", "td",
        "strong", "em", "del", "code", "pre",
    }
)  # fmt: skip

_ATX: Final = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
_ATX_CLOSE: Final = re.compile(r"(?:^|[ \t]+)#+[ \t]*$")
_ITEM: Final = re.compile(r"^( {0,3})([-*+]|\d{1,9}[.)])(?=[ \t]|$)")
_DELIMITER_CELL: Final = re.compile(r"^:?-+:?$")
_ASCII_PUNCTUATION: Final = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")

# 원문에 있으면 이 풀이가 지금 화면과 다르게 그릴 꼴(`unsupported`) — 링크 · 그림 · 인용 · 펜스 코드
# ·
# HTML 태그 · 가로줄(밑줄 머리 포함) · 줄 끝 강제 줄바꿈.
_UNSUPPORTED: Final = (
    ("링크 · 그림", re.compile(r"!?\[[^\]]*\]\([^)]*\)")),
    ("인용", re.compile(r"^ {0,3}>")),
    ("펜스 코드", re.compile(r"^ {0,3}(```|~~~)")),
    ("HTML", re.compile(r"</?[A-Za-z][A-Za-z0-9-]*(?:\s[^>]*)?/?>")),
    (
        "가로줄 · 밑줄 머리",
        re.compile(r"^ {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,}|=+)[ \t]*$"),
    ),
    ("강제 줄바꿈", re.compile(r"(?:  |\\)$")),
)


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _blank(line: str) -> bool:
    return not line.strip()


def _el(tag: str, children: list[Node], **extra: Any) -> dict[str, Any]:
    node: dict[str, Any] = {"tag": tag, "children": children}
    node.update({key: value for key, value in extra.items() if value is not None})
    return node


# ---------------------------------------------------------------- 줄 안


def _is_punctuation(char: str) -> bool:
    """CommonMark 0.31 의 구두점 — ASCII 구두점과 유니코드 P · S 범주(「」 · − 도 든다)."""
    if not char:
        return False
    return char in _ASCII_PUNCTUATION or unicodedata.category(char)[0] in ("P", "S")


def _is_space(char: str) -> bool:
    return not char or char.isspace()


@dataclass
class _Delim:
    char: str
    count: int
    length: int
    can_open: bool
    can_close: bool
    index: int  # 마디 목록 안 자리


def _flanking(before: str, after: str) -> tuple[bool, bool]:
    left = not _is_space(after) and (
        not _is_punctuation(after) or _is_space(before) or _is_punctuation(before)
    )
    right = not _is_space(before) and (
        not _is_punctuation(before) or _is_space(after) or _is_punctuation(after)
    )
    return left, right


def _scan(text: str) -> tuple[list[Node], list[_Delim]]:
    """코드 · 역슬래시를 먼저 풀고 `*` · `_` · `~` 덩이를 표지로 남긴다."""
    nodes: list[Node] = []
    delims: list[_Delim] = []
    buffer: list[str] = []
    index = 0

    def flush() -> None:
        if buffer:
            nodes.append("".join(buffer))
            buffer.clear()

    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] in _ASCII_PUNCTUATION:
            buffer.append(text[index + 1])
            index += 2
            continue
        if char == "`":
            run = len(text[index:]) - len(text[index:].lstrip("`"))
            run_end = index + run
            closing = re.compile(r"(?<!`)" + "`" * run + r"(?!`)")
            found = closing.search(text, run_end)
            if found is None:
                buffer.append("`" * run)
                index = run_end
                continue
            body = text[run_end : found.start()].replace("\n", " ")
            if len(body) >= 2 and body[0] == " " and body[-1] == " " and body.strip(" "):
                body = body[1:-1]
            flush()
            nodes.append(_el("code", [body]))
            index = found.end()
            continue
        if char in "*_~":
            run = len(text[index:]) - len(text[index:].lstrip(char))
            before = text[index - 1] if index > 0 else ""
            after = text[index + run] if index + run < len(text) else ""
            left, right = _flanking(before, after)
            if char == "_":
                can_open = left and (not right or _is_punctuation(before))
                can_close = right and (not left or _is_punctuation(after))
            else:
                can_open, can_close = left, right
            if char == "~" and run > 2:
                buffer.append(char * run)
                index += run
                continue
            flush()
            delims.append(_Delim(char, run, run, can_open, can_close, len(nodes)))
            nodes.append(char * run)
            index += run
            continue
        buffer.append(char)
        index += 1
    flush()
    return nodes, delims


def _merge(nodes: list[Node]) -> list[Node]:
    merged: list[Node] = []
    for node in nodes:
        if node == "":
            continue
        if isinstance(node, str) and merged and isinstance(merged[-1], str):
            merged[-1] += node
        else:
            merged.append(node)
    return merged


def inline(text: str) -> list[Node]:
    """줄 안 풀이 — CommonMark 「강조 처리」 를 그대로 따른다(가장 가까운 여는 표지를 찾아
    감싼다)."""
    nodes, delims = _scan(text)
    # 마디 목록은 감쌀 때 줄어드므로 표지 자리를 마디 자체(표지 글 조각 상자)로 다시 잡는다.
    slots: list[list[Node]] = [[node] for node in nodes]
    marks: dict[int, _Delim] = {delim.index: delim for delim in delims}
    order = [delim.index for delim in delims]
    closer_at = 0
    while closer_at < len(order):
        closer = marks[order[closer_at]]
        if not closer.can_close or closer.count == 0:
            closer_at += 1
            continue
        opener_at = closer_at - 1
        found = None
        while opener_at >= 0:
            opener = marks[order[opener_at]]
            if opener.char == closer.char and opener.can_open and opener.count > 0:
                if opener.char == "~":
                    if opener.count == closer.count:
                        found = opener_at
                        break
                elif not (
                    (opener.can_close or closer.can_open)
                    and (opener.length + closer.length) % 3 == 0
                    and not (opener.length % 3 == 0 and closer.length % 3 == 0)
                ):
                    found = opener_at
                    break
            opener_at -= 1
        if found is None:
            closer_at += 1
            continue
        opener = marks[order[found]]
        if opener.char == "~":
            use, tag = opener.count, "del"
        else:
            use = 2 if opener.count >= 2 and closer.count >= 2 else 1
            tag = "strong" if use == 2 else "em"
        inner: list[Node] = []
        for slot_index in range(opener.index + 1, closer.index):
            inner.extend(slots[slot_index])
            slots[slot_index] = []
        opener.count -= use
        closer.count -= use
        slots[opener.index] = [opener.char * opener.count] if opener.count else []
        slots[opener.index].append(_el(tag, _merge(_finish(inner))))
        # 여는 표지와 닫는 표지 사이의 표지는 글자로 남는다.
        for between in order[found + 1 : closer_at]:
            marks[between].count = 0
        order = order[: found + 1] + order[closer_at:]
        closer_at = found + 1
        slots[closer.index] = [closer.char * closer.count] if closer.count else []
        if closer.count == 0:
            closer_at += 1
    flat: list[Node] = []
    for slot in slots:
        flat.extend(slot)
    return _merge(_finish(flat))


def _finish(nodes: list[Node]) -> list[Node]:
    return [node for node in nodes if node != ""]


# ---------------------------------------------------------------- 블록


def _item_start(line: str) -> tuple[str, int, int | None, int] | None:
    """목록 칸 첫 줄이면 (표지 꼴, 내용 들여쓰기, 번호, 표지 들여쓰기). 표지 꼴은 글머리 글자 또는
    번호 끝
    글자(`.` · `)`) — 꼴이 바뀌면 새 목록이다."""
    matched = _ITEM.match(line)
    if matched is None:
        return None
    marker = matched.group(2)
    lead = len(matched.group(1))
    rest = line[matched.end() :]
    spaces = len(rest) - len(rest.lstrip(" "))
    if not rest.strip():
        content = lead + len(marker) + 1
    elif spaces > 4:
        content = lead + len(marker) + 1
    else:
        content = lead + len(marker) + spaces
    if marker[-1] in ".)":
        return marker[-1], content, int(marker[:-1]), lead
    return marker, content, None, lead


def _heading(line: str) -> dict[str, Any] | None:
    matched = _ATX.match(line)
    if matched is None:
        return None
    body = _ATX_CLOSE.sub("", matched.group(2) or "").strip()
    return _el(f"h{len(matched.group(1))}", inline(body))


def _cells(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|") and not text.endswith("\\|"):
        text = text[:-1]
    cells: list[str] = []
    current: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] == "|":
            current.append("|")
            index += 2
            continue
        if char == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
        index += 1
    cells.append("".join(current).strip())
    return cells


def _table_start(lines: list[str], index: int) -> list[str] | None:
    """표 머리 줄 + 정렬 줄이면 정렬 칸들."""
    if index + 1 >= len(lines) or "|" not in lines[index]:
        return None
    delimiter = lines[index + 1]
    if "-" not in delimiter or not set(delimiter.strip()) <= set("|:- \t"):
        return None
    aligns = _cells(delimiter)
    if not all(_DELIMITER_CELL.match(cell) for cell in aligns):
        return None
    if len(_cells(lines[index])) != len(aligns):
        return None
    return aligns


def _align(cell: str) -> str | None:
    if cell.startswith(":") and cell.endswith(":"):
        return "center"
    if cell.endswith(":"):
        return "right"
    if cell.startswith(":"):
        return "left"
    return None


def _table(lines: list[str], index: int, aligns: list[str]) -> tuple[dict[str, Any], int]:
    align = [_align(cell) for cell in aligns]
    width = len(align)

    def row(line: str, tag: str) -> dict[str, Any]:
        cells = (_cells(line) + [""] * width)[:width]
        return _el("tr", [_el(tag, inline(cell), align=align[at]) for at, cell in enumerate(cells)])

    head = _el("thead", [row(lines[index], "th")])
    body: list[Node] = []
    index += 2
    while index < len(lines) and not _blank(lines[index]):
        line = lines[index]
        if _heading(line) or _item_start(line) or _indent(line) >= 4:
            break
        body.append(row(line, "td"))
        index += 1
    children: list[Node] = [head]
    if body:
        children.append(_el("tbody", body))
    return _el("table", children), index


def _interrupts_paragraph(line: str) -> bool:
    if _heading(line) is not None:
        return True
    start = _item_start(line)
    if start is None:
        return False
    rest = line[_ITEM.match(line).end() :]  # type: ignore[union-attr]
    if not rest.strip():
        return False  # 빈 칸 목록은 문단을 끊지 않는다
    return start[2] is None or start[2] == 1


def _paragraph(lines: list[str], index: int) -> tuple[dict[str, Any], int]:
    # 문단 줄의 앞뒤 빈칸(공백 · 탭만 — CommonMark)은 떼고 줄바꿈은 그대로 둔다.
    taken = [lines[index].strip(" \t")]
    index += 1
    while index < len(lines):
        line = lines[index]
        if _blank(line) or _interrupts_paragraph(line):
            break
        taken.append(line.strip(" \t"))
        index += 1
    return _el("p", inline("\n".join(taken))), index


@dataclass
class _Item:
    lines: list[str] = field(default_factory=list)


def _lazy(item_lines: list[str]) -> bool:
    """칸의 마지막 열린 블록이 문단이라 게으른 이어짐을 받는가(빈 줄 뒤 · 표 · 머리 뒤는 아니다)."""
    if not item_lines or _blank(item_lines[-1]):
        return False
    probe = _blocks_with_tail(item_lines)
    return probe == "p"


def _blocks_with_tail(lines: list[str]) -> str | None:
    """끝 블록의 꼴(게으른 이어짐 판정용) — 끝 블록이 목록이면 그 마지막 칸 안을 따라간다."""
    blocks, tail = _parse(lines)
    return tail if blocks else None


def _list(lines: list[str], index: int) -> tuple[dict[str, Any], int]:
    first = _item_start(lines[index])
    assert first is not None
    kind, _, start, _ = first
    items: list[_Item] = []
    loose = False
    while index < len(lines):
        begin = _item_start(lines[index])
        if begin is None or begin[0] != kind:
            break
        _, content, _, _ = begin
        item = _Item()
        item.lines.append(lines[index][content:])
        index += 1
        while index < len(lines):
            line = lines[index]
            if _blank(line):
                item.lines.append("")
                index += 1
                continue
            if _indent(line) >= content:
                item.lines.append(line[content:])
                index += 1
                continue
            # 들여쓰기가 모자란 목록 칸 첫 줄은 이 칸을 닫는다(같은 목록의 다음 칸이거나 새 목록).
            if _item_start(line) is not None:
                break
            # 들여쓰기가 모자란 줄 — 빈 줄 바로 뒤가 아니고 끝 블록이 문단이면 게으른 이어짐.
            if not _blank(item.lines[-1]) and not _interrupts_paragraph(line) and _lazy(item.lines):
                if _table_start(lines, index) is None:
                    item.lines.append(line.strip(" \t"))
                    index += 1
                    continue
            break
        # 칸 끝의 빈 줄은 칸 사이 빈 줄 — 다음 칸이 같은 목록이면 느슨하다.
        trailing = 0
        while item.lines and _blank(item.lines[-1]):
            item.lines.pop()
            trailing += 1
        items.append(item)
        if trailing:
            if index < len(lines):
                follow = _item_start(lines[index])
                if follow is not None and follow[0] == kind:
                    loose = True
                    continue
            # 목록이 끝났다 — 끝의 빈 줄은 목록 밖의 것이다(감싼 칸의 느슨함 판정이 본다).
            index -= trailing
            break
    nodes: list[Node] = []
    for item in items:
        blocks, _ = _parse(item.lines)
        # 칸 안 블록 사이에 빈 줄이 있으면 느슨하다(겹친 목록 안의 빈 줄은 그 목록 몫).
        if _has_blank_between(item.lines):
            loose = True
        nodes.append(blocks)
    children: list[Node] = []
    for blocks in nodes:
        if loose:
            body = blocks
        else:
            body = []
            for block in blocks:
                if isinstance(block, dict) and block.get("tag") == "p":
                    body.extend(block["children"])
                else:
                    body.append(block)
        children.append(_el("li", _merge(body)))
    if kind in ".)":
        return _el("ol", children, start=start if start != 1 else None), index
    return _el("ul", children), index


def _has_blank_between(lines: list[str]) -> bool:
    """칸 안에서 이 칸의 블록 둘 사이에 빈 줄이 있나 — 겹친 목록 · 코드 안 빈 줄은 빼고 본다."""
    index = 0
    seen_block = False
    while index < len(lines):
        line = lines[index]
        if _blank(line):
            index += 1
            if seen_block and index < len(lines) and not _blank(lines[index]):
                return True
            continue
        seen_block = True
        start = _item_start(line)
        if start is not None:
            _, index = _list(lines, index)
            continue
        if _indent(line) >= 4:
            index += 1
            continue
        aligns = _table_start(lines, index)
        if aligns is not None:
            _, index = _table(lines, index, aligns)
            continue
        if _heading(line) is not None:
            index += 1
            continue
        _, index = _paragraph(lines, index)
    return False


def _parse(lines: list[str]) -> tuple[list[Node], str | None]:
    """블록 나무와 끝 블록 꼴(`p` 면 게으른 이어짐을 받는다)."""
    blocks: list[Node] = []
    tail: str | None = None
    index = 0
    while index < len(lines):
        line = lines[index]
        if _blank(line):
            index += 1
            tail = None
            continue
        if _indent(line) >= 4:
            code: list[str] = []
            while index < len(lines) and (_blank(lines[index]) or _indent(lines[index]) >= 4):
                code.append(lines[index][4:] if len(lines[index]) > 4 else "")
                index += 1
            while code and not code[-1].strip():
                code.pop()
            blocks.append(_el("pre", [_el("code", ["\n".join(code) + "\n"])]))
            tail = "pre"
            continue
        heading = _heading(line)
        if heading is not None:
            blocks.append(heading)
            index += 1
            tail = "h"
            continue
        aligns = _table_start(lines, index)
        if aligns is not None:
            table, index = _table(lines, index, aligns)
            blocks.append(table)
            tail = "table"
            continue
        if _item_start(line) is not None:
            listed, index = _list(lines, index)
            blocks.append(listed)
            tail = _list_tail(listed, lines, index)
            continue
        paragraph, index = _paragraph(lines, index)
        blocks.append(paragraph)
        tail = "p"
    return blocks, tail


def _list_tail(listed: dict[str, Any], lines: list[str], index: int) -> str | None:
    """목록이 끝 블록이면 그 마지막 칸이 문단으로 끝났을 때만 게으른 이어짐을 받는다(빈 줄로
    끝났으면 아님)."""
    if index > 0 and _blank(lines[index - 1]):
        return None
    last = listed["children"][-1] if listed["children"] else None
    if not isinstance(last, dict) or not last["children"]:
        return None
    tail = last["children"][-1]
    if isinstance(tail, dict) and tail.get("tag") in ("ul", "ol"):
        return _list_tail(tail, lines, index)
    if (
        isinstance(tail, dict)
        and tail.get("tag") in ("table", "pre")
        or (isinstance(tail, dict) and str(tail.get("tag", "")).startswith("h"))
    ):
        return None
    return "p"


def guide_tree(markdown: str) -> list[Node]:
    """Guide 원문 → 블록 나무."""
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4).split("\n")
    blocks, _ = _parse(lines)
    return blocks


def unsupported(markdown: str) -> list[str]:
    """이 풀이가 지금 화면(`st.markdown`)과 다르게 그릴 꼴이 원문에 있으면 「줄 번호: 꼴」 목록."""
    found: list[str] = []
    for number, line in enumerate(markdown.splitlines(), start=1):
        plain = re.sub(r"`+[^`]*`+", "", line)
        for name, pattern in _UNSUPPORTED:
            if pattern.search(plain):
                found.append(f"{number}: {name}")
    return found
