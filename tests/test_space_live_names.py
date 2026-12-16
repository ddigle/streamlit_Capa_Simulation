# Purpose: 새 화면이 손으로 든 새 색 기준 이름 · 판정 부호 목록이 파이썬 상수와 같은지 본다.

"""`frontend/src/space/live.ts` 는 색 기준 「설비 상태」 · 「효율 차이」 의 이름과 판정 부호를
스스로 든다. 이름이 어긋나면 화면이 그 기준을 새 기준으로 알아보지 못하고(표지 줄 · 되돌리기 ·
시드가 함께 멎는다), 부호가 어긋나면 서버가 실은 판정을 화면이 조용히 버린다.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from capa_simulation.components import space_layout_editor
from capa_simulation.services import space_color_basis

LIVE = Path(__file__).resolve().parent.parent / "frontend" / "src" / "space" / "live.ts"


def _listed(name: str) -> list[str]:
    """`export const 이름 = [ … ] as const` 한 줄의 글 목록."""
    found = re.search(
        rf"^export const {name} = (\[.*\]) as const$", LIVE.read_text(encoding="utf-8"), re.M
    )
    assert found is not None, name
    values = ast.literal_eval(found.group(1))
    assert all(isinstance(value, str) for value in values)
    return list(values)


def test_the_screen_knows_the_same_two_bases_in_the_same_order() -> None:
    assert _listed("LIVE_BASES") == list(space_color_basis.LIVE_BASES)


def test_the_screen_reads_every_code_the_server_sends_and_no_other() -> None:
    codes = _listed("LIVE_CODES")
    assert len(codes) == len(set(codes))
    assert set(codes) == set(space_layout_editor._LIVE_CODES)
