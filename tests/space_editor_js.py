# Purpose: Space 편집기 JS(`editor.js`) 글 · 구획 떼기 · 편집기 대역을 함께 쓰는 시험 도우미다.

"""Space 배치 편집기 시험이 함께 쓰는 것.

`JS` 는 편집기 자산 `editor.js` 를 한 번 읽은 글이고, `between` · `block` 은 그 글에서 시험이
node 로 돌리거나 글자를 대조할 조각을 뗀다. 편집기 JS 는 AppTest 가 돌리지 못해
`install_fake_editor` 가 `_EDITOR` 를 대역으로 바꾼다 — 받은 data 를 적고 세션 칸(`apply_key`)에
넣어 둔 적용값을 꺼내 돌려준다.
"""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any

import pytest

from capa_simulation.components import space_layout_editor

JS = (space_layout_editor._ASSETS / "editor.js").read_text(encoding="utf-8")


def between(start: str, end: str) -> str:
    """`start` 가 처음 나오는 자리부터 그 뒤 첫 `end` 앞까지의 글."""
    begin = JS.index(start)
    return JS[begin : JS.index(end, begin)]


def block(pattern: re.Pattern[str]) -> str:
    """`pattern` 이 찾은 구획의 `body` 무리. 없으면 시험 실패."""
    match = pattern.search(JS)
    assert match, pattern.pattern
    return match.group("body")


def install_fake_editor(monkeypatch: pytest.MonkeyPatch, apply_key: str) -> list[dict[str, Any]]:
    """편집기를 대역으로 바꾸고 마운트마다 받은 data 목록을 돌려준다."""
    calls: list[dict[str, Any]] = []

    def _stub(**kwargs: Any) -> SimpleNamespace:
        import streamlit as st

        calls.append(kwargs["data"])
        return SimpleNamespace(apply=st.session_state.pop(apply_key, None))

    monkeypatch.setattr(space_layout_editor, "_EDITOR", _stub)
    return calls
