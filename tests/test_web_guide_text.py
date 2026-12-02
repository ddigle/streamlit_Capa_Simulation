# Purpose: 새 서버가 Guide 원문을 지금 st.markdown 과 같은 풀이의 글 나무로 바꾸는지 지킨다.

"""Guide 글 나무(`api.guide_text` — L50 권장: 서버가 바꿔 내리고 화면은 그리기만).

지금 화면은 원문을 `st.markdown`(CommonMark + GFM)으로 그린다. 이 시험은 그 풀이에서 Guide 원문이
기대는
꼴(겹친 목록 · 번호 목록 · 느슨한 목록 · 게으른 이어짐 · 표 정렬 · 코드 · 역슬래시 · 한글 곁 굵게)을
못박고,
원문 전부가 이 풀이가 아는 꼴만 쓰는지 훑는다. 두 앱의 Guide 대화상자 DOM 을 견준 기록은 갈래 기록에
있다(스물두 원문 모두 같음 — 브라우저 판).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from capa_simulation.api.guide_text import TAGS, guide_tree, inline, unsupported

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GUIDES = sorted((PROJECT_ROOT / "src" / "capa_simulation" / "guides").glob("*.md"))
RENDERER = PROJECT_ROOT / "frontend" / "src" / "ui" / "GuideTree.tsx"


def _tags(nodes: list[Any]) -> set[str]:
    found: set[str] = set()
    for node in nodes:
        if isinstance(node, dict):
            found.add(node["tag"])
            found |= _tags(node["children"])
    return found


def test_nested_bullets_stay_nested_and_continuation_lines_join_the_item() -> None:
    tree = guide_tree("- 위\n  - 안 하나\n    이어 씀\n  - 안 둘\n- 다음\n")
    assert tree == [
        {
            "tag": "ul",
            "children": [
                {
                    "tag": "li",
                    "children": [
                        "위",
                        {
                            "tag": "ul",
                            "children": [
                                {"tag": "li", "children": ["안 하나\n이어 씀"]},
                                {"tag": "li", "children": ["안 둘"]},
                            ],
                        },
                    ],
                },
                {"tag": "li", "children": ["다음"]},
            ],
        }
    ]


def test_numbered_items_form_one_list_and_keep_their_start() -> None:
    assert guide_tree("1. 하나\n2. 둘\n")[0] == {
        "tag": "ol",
        "children": [{"tag": "li", "children": ["하나"]}, {"tag": "li", "children": ["둘"]}],
    }
    assert guide_tree("3. 셋\n4. 넷\n")[0]["start"] == 3


def test_a_blank_line_between_items_makes_every_item_a_paragraph() -> None:
    tree = guide_tree("- 하나\n\n- 둘\n")
    assert tree[0]["children"] == [
        {"tag": "li", "children": [{"tag": "p", "children": ["하나"]}]},
        {"tag": "li", "children": [{"tag": "p", "children": ["둘"]}]},
    ]


def test_a_lazy_line_continues_the_item_paragraph() -> None:
    tree = guide_tree("- 첫 줄\n들여 쓰지 않은 이어짐\n\n문단\n")
    assert tree[0]["children"] == [{"tag": "li", "children": ["첫 줄\n들여 쓰지 않은 이어짐"]}]
    assert tree[1] == {"tag": "p", "children": ["문단"]}


def test_tables_carry_alignment_and_escaped_pipes() -> None:
    tree = guide_tree("| 이름 | 값 |\n|:--|--:|\n| `a\\|b` | **2** |\n")
    head, body = tree[0]["children"]
    assert head["children"][0]["children"][0] == {
        "tag": "th",
        "children": ["이름"],
        "align": "left",
    }
    assert body["children"][0]["children"] == [
        {"tag": "td", "children": [{"tag": "code", "children": ["a|b"]}], "align": "left"},
        {"tag": "td", "children": [{"tag": "strong", "children": ["2"]}], "align": "right"},
    ]


def test_inline_follows_the_commonmark_flanking_rules() -> None:
    assert inline("**적용 전 (n)** 에") == [{"tag": "strong", "children": ["적용 전 (n)"]}, " 에"]
    # 닫는 ** 가 구두점(」) 뒤 · 글자 앞이면 닫지 못한다 — 지금 화면도 별표가 그대로 보인다.
    assert inline("**「앱」**을") == ["**「앱」**을"]
    assert inline("redirect\\_uri · a_b_c") == ["redirect_uri · a_b_c"]
    assert inline("7일 전 ~ 3일 뒤") == ["7일 전 ~ 3일 뒤"]
    assert inline("`` a`b `` 와 `x`") == [
        {"tag": "code", "children": ["a`b"]},
        " 와 ",
        {"tag": "code", "children": ["x"]},
    ]


@pytest.mark.parametrize("path", GUIDES, ids=lambda path: path.stem)
def test_every_guide_uses_only_what_the_converter_draws_like_the_current_screen(path: Path) -> None:
    """원문에 링크 · 인용 · 펜스 코드 · HTML · 가로줄 · 강제 줄바꿈이 생기면 이 풀이를 넓혀야
    한다(지금
    화면과 다르게 그리게 된다). 나무는 정해 둔 태그만 쓴다."""
    text = path.read_text(encoding="utf-8")
    assert unsupported(text) == []
    tree = guide_tree(text)
    assert tree
    assert _tags(tree) <= TAGS


def test_the_screen_renderer_draws_exactly_the_server_tags() -> None:
    """화면 그리기(`ui/GuideTree.tsx`)가 받는 태그 목록이 서버 나무의 태그와 같다 — 한쪽만 늘면 그
    마디를
    버리거나 그리지 못한다."""
    source = RENDERER.read_text(encoding="utf-8")
    listed = re.search(r"GUIDE_TAGS = new Set\(\[(.*?)\]\)", source, re.S)
    assert listed is not None
    assert set(re.findall(r"'([a-z0-9]+)'", listed.group(1))) == set(TAGS)
