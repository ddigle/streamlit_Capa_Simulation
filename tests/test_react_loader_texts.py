# Purpose: React 가용설비 불러오기 줄 글 표(Loader.tsx LT)가 지금 표 컴포넌트(grid.js) 글과 같은지 맞댄다.

"""가용설비 설비 마스터 불러오기 줄(`frontend/.../Loader.tsx` 의 `LT`)은 지금 표 컴포넌트
(`equipment_master_grid_assets/grid.js`)의 글을 손으로 옮긴 글 표다(결정 4 의 예외 — 가정 B3 에
적음). 서버가 내리지 않으므로 지금 글이 바뀌면 말없이 갈린다. 글 표의 고정 글(글 · 수를 넣는 문장의
고정 조각)이 grid.js 에 그대로 있는지 본다(D7)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOADER = ROOT / "frontend" / "src" / "screens" / "available_equipment_status" / "Loader.tsx"
GRID_JS = (
    ROOT / "src" / "capa_simulation" / "components" / "equipment_master_grid_assets" / "grid.js"
)
ENTRY = re.compile(
    r"^\s*(\w+):\s*(?:'((?:[^'\\]|\\.)*)'|\([^)]*\)\s*=>\s*`([^`]*)`)", re.MULTILINE
)


def _text_table() -> dict[str, list[str]]:
    source = LOADER.read_text(encoding="utf-8")
    start = source.index("const LT = {")
    block = source[start : source.index("} as const", start)]
    table: dict[str, list[str]] = {}
    for found in ENTRY.finditer(block):
        key, plain, template = found.group(1), found.group(2), found.group(3)
        if plain is not None:
            table[key] = [plain]
        else:
            table[key] = [part for part in re.split(r"\$\{[^}]*\}", template) if part.strip()]
    return table


def test_every_loader_text_is_the_current_grid_text() -> None:
    table = _text_table()
    # 글 표가 통째로 읽혔는지(빈 표로 조용히 통과하지 않게).
    assert len(table) >= 30 and {"placeholder", "alertsTip", "firstTip", "matchAll"} <= set(table)
    grid = GRID_JS.read_text(encoding="utf-8")
    missing = {
        key: part
        for key, parts in table.items()
        for part in parts
        if part.strip() not in grid
    }
    assert not missing, f"grid.js 에 없는 불러오기 줄 글(지금 글이 바뀌었으면 Loader.tsx 도): {missing}"
