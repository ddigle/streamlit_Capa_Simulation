# Purpose: 개선 카드 답 꼴을 frontend 의 types.ts 타입과 열쇠 집합으로 맞대는 시험 도우미를 둔다.

"""`frontend/src/improve/types.ts` 읽개 — 창구 · 보기 시험이 함께 쓴다.

`export type 이름 = …` 을 글로 읽어 객체 꼴의 칸(선택 칸 `?` 포함)을 풀고, 답 값의 열쇠 집합이
그 칸과 맞는지 본다. 모르는 이름 · 원시 꼴은 넘긴다.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TYPES = PROJECT_ROOT / "frontend" / "src" / "improve" / "types.ts"
API_TYPES = PROJECT_ROOT / "frontend" / "src" / "api" / "types.ts"


def _top_split(text: str, separator: str) -> list[str]:
    """괄호 깊이 0 에서만 가른다."""
    parts: list[str] = []
    depth, start = 0, 0
    for position, character in enumerate(text):
        if character in "{[(<":
            depth += 1
        elif character in "}])>":
            depth -= 1
        elif depth == 0 and character == separator:
            parts.append(text[start:position])
            start = position + 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


def type_table(path: Path) -> dict[str, str]:
    """`export type 이름 = …` → 오른쪽 글(주석을 걷는다)."""
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    found: dict[str, str] = {}
    heads = list(re.finditer(r"export type (\w+)\s*=", text))
    for position, head in enumerate(heads):
        end = heads[position + 1].start() if position + 1 < len(heads) else len(text)
        found[head.group(1)] = text[head.end() : end].strip()
    return found


def _members(body: str) -> dict[str, tuple[str, bool]]:
    """`{ a: X; b?: Y }` → {a: (X, 거짓), b: (Y, 참)} — 참은 선택 칸."""
    inner = body.strip()[1:-1]
    members: dict[str, tuple[str, bool]] = {}
    for line in _top_split(inner.replace("\n", ";"), ";"):
        match = re.fullmatch(r"(\w+)(\??)\s*:\s*(.+)", line, flags=re.S)
        assert match is not None, line
        members[match.group(1)] = (match.group(3).strip(), bool(match.group(2)))
    return members


class Shapes:
    """types.ts 의 타입을 풀어 답 값과 열쇠 집합으로 맞댄다(모르는 이름 · 원시 꼴은 넘긴다)."""

    def __init__(self, table: dict[str, str]) -> None:
        self.table = table

    def _plain(self, expr: str) -> str:
        expr = expr.strip()
        parts = _top_split(expr, "|")
        kept = [part for part in parts if part != "null"]
        return kept[0] if len(kept) == 1 else expr

    def members(self, expr: str) -> dict[str, tuple[str, bool]] | None:
        """객체 꼴이면 칸 → (타입 글, 선택 칸인가), 아니면 None."""
        expr = self._plain(expr)
        if expr in self.table:
            return self.members(self.table[expr])
        record = re.fullmatch(r"Record<(.+),\s*(\w+)>", expr, flags=re.S)
        if record is not None:
            keys = re.findall(r"'(\w+)'", record.group(1))
            return dict.fromkeys(keys, (record.group(2), False))
        parts = _top_split(expr, "&")
        if len(parts) > 1:
            merged: dict[str, tuple[str, bool]] = {}
            for part in parts:
                found = self.members(part)
                assert found is not None, part
                merged.update(found)
            return merged
        if expr.startswith("{"):
            return _members(expr)
        return None

    def fields(self, expr: str) -> dict[str, str] | None:
        """객체 꼴이면 칸 → 타입 글, 아니면 None."""
        found = self.members(expr)
        return None if found is None else {name: kind for name, (kind, _) in found.items()}

    def check(self, value: Any, expr: str, where: str) -> None:
        """값이 그 타입 꼴인가 — 객체는 열쇠가 칸 안이고 선택 칸이 아닌 칸은 모두 있다."""
        expr = self._plain(expr)
        if value is None:
            return
        if expr.endswith("[]"):
            assert isinstance(value, list), where
            item = expr[:-2].strip()
            if item.startswith("(") and item.endswith(")"):
                item = item[1:-1]
            for position, element in enumerate(value[:3]):
                self.check(element, item, f"{where}[{position}]")
            return
        members = self.members(expr)
        if members is None:
            return
        assert isinstance(value, dict), where
        needed = {name for name, (_, optional) in members.items() if not optional}
        assert needed <= set(value) <= set(members), (where, sorted(set(value) ^ set(members)))
        for name in set(value):
            self.check(value[name], members[name][0], f"{where}.{name}")


def improve_shapes() -> Shapes:
    return Shapes(type_table(TYPES))
