# Purpose: 편집 표 「단축키」 판 글이 frontend 키 등록부 범용 갈래 줄과 하나씩 맞는지 본다.
"""grid-01 — 판 글은 서버가 짓고(결정 4) 줄은 브라우저 등록부가 가진다. 두 쪽이 같은 줄 id 를 써야
판 줄마다 글이 선다(빈 칸 0) · 등록부에 없는 줄 글이 남지 않는다."""

from __future__ import annotations

import re
from pathlib import Path

from capa_simulation.api import grid_drafts

ROOT = Path(__file__).resolve().parents[1]
KEYS_TS = (ROOT / "frontend" / "src" / "grid" / "core" / "keys.ts").read_text(encoding="utf-8")


def _generic_ids() -> set[str]:
    body = KEYS_TS[KEYS_TS.index("export const GRID_KEYS") :]
    found: set[str] = set()
    for match in re.finditer(
        r"id: '(?P<id>[A-Za-z]+)',\s*mode: '\w+',.*?flavors: (?P<flavors>[A-Z]+)", body, re.S
    ):
        if match.group("flavors") in ("BOTH", "GENERIC"):
            found.add(match.group("id"))
    return found


def test_every_generic_key_row_has_its_panel_text() -> None:
    ids = _generic_ids()
    assert {"undo", "redo", "find", "move", "commit"} <= ids
    texts = {key[len("keyDo.") :] for key in grid_drafts.KEYS_TEXTS if key.startswith("keyDo.")}
    assert ids == texts
    assert all(str(value).strip() for value in grid_drafts.KEYS_TEXTS.values())
    for name in ("keys", "keysTitle", "keysClose"):
        assert grid_drafts.KEYS_TEXTS[name]


def test_the_panel_texts_ride_in_the_shell_texts() -> None:
    """껍데기 글 표는 지금 그리드 글 표 + 보내기 상태 글(SEND_TEXTS) — 판 글은 SEND_TEXTS 안이다."""
    assert set(grid_drafts.KEYS_TEXTS) <= set(grid_drafts.SEND_TEXTS)
