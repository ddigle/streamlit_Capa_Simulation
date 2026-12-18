# Purpose: 개선 카드 새 화면 상수 다섯이 서버 상수와 같은지 글로 맞댄다.
"""새 화면(`frontend/src/improve/*.ts` · Space 현황 3D 핀 부르기)이 서버 값을 글로 옮겨 둔 상수
다섯(기본 범위 날 수 · 사진 동시 받기 수 · 「데이터 Error」 표지 글 · 끈 서버 멈춤의 「HOME 으로」 ·
3D 가정 배치 잠김 까닭) — 한쪽만 바뀌면 빨갛다."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from capa_simulation.api import improve_gate, improve_views, pending_view
from capa_simulation.components import data_error_mark
from capa_simulation.services import improve_range

IMPROVE_FRONT = Path(__file__).resolve().parents[1] / "frontend" / "src" / "improve"


def _front_constant(file: str, name: str) -> str:
    text = (IMPROVE_FRONT / file).read_text(encoding="utf-8")
    found = re.findall(rf"^export const {name} = (.+?)\s*$", text, flags=re.MULTILINE)
    assert len(found) == 1, f"{file} 의 {name} 선언이 하나가 아니다: {found}"
    return str(found[0])


@pytest.mark.parametrize(
    ("file", "name", "server"),
    [
        ("query.ts", "DEFAULT_DAYS", str(improve_range.DEFAULT_DAYS)),
        ("api.ts", "PHOTO_PARALLEL", str(improve_gate.PHOTO_READERS)),
        ("storeState.ts", "MARK_TEXT", f"'{data_error_mark.MARK_LABEL}'"),
        ("storeState.ts", "HOME_TEXT", f"'{pending_view.HOME_LINK_LABEL}'"),
        (
            "../screens/space_status/improvePins.ts",
            "LOCKED_TEXT",
            f"'{improve_views.LOCKED_TEXT}'",
        ),
    ],
)
def test_the_front_constant_matches_the_server(file: str, name: str, server: str) -> None:
    assert _front_constant(file, name) == server
