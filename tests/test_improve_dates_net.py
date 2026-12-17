# Purpose: 개선 카드 전 · 후 날짜 크기 견줌이 improve_range 한 곳에만 있는지 AST 로 붙든다.

"""개선 모듈 날짜 견줌 그물.

「진행 중 / 완료」 · 「범위에 드는가」 를 화면 · 창구 · 내보내기마다 따로 셈하면 같은 기간인데도
2D 지도 · 목록 · 보고의 수가 어긋난다. 그래서 전 · 후 날짜를 `<` · `<=` · `>` · `>=` 로 견주는
일은 `services/improve_range.py` 에만 둔다. 이 그물은 이름이 `improve` 로 시작하는 `src` 의
파이썬 파일을 모두 훑어, 견줌의 한쪽이 `before` · `after` 칸(속성 `x.before` · 이름 `after` ·
첨자 `x["before"]`)이면 멈춘다. 다른 모듈은 `improve_range` 의 함수를 부른다.
"""

from __future__ import annotations

import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT_ROOT / "src" / "capa_simulation"
OWNER = "src/capa_simulation/services/improve_range.py"
DATE_FIELDS = frozenset({"before", "after"})
ORDERING = (ast.Lt, ast.LtE, ast.Gt, ast.GtE)


def _is_date_field(node: ast.expr) -> bool:
    if isinstance(node, ast.Attribute):
        return node.attr in DATE_FIELDS
    if isinstance(node, ast.Name):
        return node.id in DATE_FIELDS
    if isinstance(node, ast.Subscript):
        key = node.slice
        return isinstance(key, ast.Constant) and key.value in DATE_FIELDS
    return False


def date_comparisons(source: str) -> list[int]:
    """크기 견줌(`<` · `<=` · `>` · `>=`)의 이웃 한 쌍 가운데 한쪽이 전 · 후 날짜 칸인 줄 번호."""
    lines: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Compare):
            continue
        operands = [node.left, *node.comparators]
        for position, operator in enumerate(node.ops):
            if not isinstance(operator, ORDERING):
                continue
            if _is_date_field(operands[position]) or _is_date_field(operands[position + 1]):
                lines.append(node.lineno)
                break
    return lines


def _improve_sources() -> list[Path]:
    return sorted(path for path in SOURCE.rglob("improve*.py") if path.is_file())


def test_the_net_catches_every_shape_of_date_comparison() -> None:
    planted = "\n".join(
        [
            "a = card.before <= day",
            "b = day > row.after",
            "c = start <= card.before <= end",
            "d = before < today",
            "e = body['after'] >= first",
            "f = card.before == day",
            "g = len(photos_before) < 3",
            "h = card.n_after >= 1",
            "i = x < y < card.after",
        ]
    )
    assert date_comparisons(planted) == [1, 2, 3, 4, 5, 9]


def test_only_improve_range_compares_before_and_after_dates() -> None:
    sources = _improve_sources()
    names = {path.relative_to(PROJECT_ROOT).as_posix() for path in sources}
    assert OWNER in names, "improve_range.py 가 없다 — 그물이 빈 채로 지나지 않게 멈춘다."
    assert date_comparisons((PROJECT_ROOT / OWNER).read_text(encoding="utf-8")), (
        "improve_range.py 에 날짜 견줌이 없으면 그물이 무엇을 막는지 알 수 없다."
    )
    found: dict[str, list[int]] = {}
    for path in sources:
        name = path.relative_to(PROJECT_ROOT).as_posix()
        if name == OWNER:
            continue
        lines = date_comparisons(path.read_text(encoding="utf-8"))
        if lines:
            found[name] = lines
    assert not found, (
        "전 · 후 날짜 견줌은 services/improve_range.py 의 함수(state_on · period · in_range · "
        f"started_in · check_dates)로 한다: {found}"
    )
