# Purpose: 공통 부품 규격 머리 문서와 갈래 하위 문서가 색인 · 머리 · 몸으로 잇는지 지킨다.

"""공통 부품 규격 문서 그물(docs/react/kit.md 2장 · 4장).

머리 문서(`docs/react/kit.md`)는 색인 · 세 층 · 공통 규칙이고, 갈래 K1 ~ K13 규격은 하위 문서
(`docs/react/kit/k<두 자리 번호>-<부품>.md`) 한 장씩이다. 크기 상한은 `tests/test_doc_budget.py` 가
본다. 여기서는 나눔이 깨지지 않게 본다.

- 하위 문서 이름은 갈래 번호 꼴이고 번호에 빈 자리가 없으며, 머리 문서가 적은 「K1 ~ Kn」 과
  수가 같다.
- 머리 문서의 `kit/` 링크는 모두 있는 파일을 가리키고, 2장 색인 표는 하위 문서를 모두 · 한
  번씩 잇는다(링크 글은 그 갈래 이름 「K<n> 」 으로 시작).
- 옮길 것이 남은 갈래(하위 문서에 「③ 남음」)는 2장 표의 지금 단계도 「③ 남음」 이고, 여러 갈래가 선
  줄은 남은 갈래 번호를 적는다. 남은 것이 없는데 「③ 남음」 으로 두지도 않는다.
- 하위 문서마다 첫 줄이 제 갈래 머리 「# K<n> 」 이고, 머리 문서 가리킴 줄(제 갈래 번호)이 있으며,
  그 아래 몸이 비지 않는다.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "docs" / "react" / "kit.md"
KIT_DIR = ROOT / "docs" / "react" / "kit"

NAME = re.compile(r"^k(\d{2})-[a-z0-9-]+\.md$")
# 마크다운 링크 글 · 대상 — 대상이 `kit/` 로 시작하는 것만.
LINK = re.compile(r"\[([^\]]+)\]\((kit/[^)\s]+)\)")
POINTER = "(머리 문서 [`docs/react/kit.md`](../kit.md))"


def _subdocs() -> dict[int, Path]:
    """갈래 번호 → 하위 문서. 이름이 갈래 번호 꼴이 아니면 실패한다."""
    found: dict[int, Path] = {}
    for path in sorted(KIT_DIR.glob("*.md")):
        match = NAME.match(path.name)
        assert match, f"하위 문서 이름은 k<두 자리 번호>-<부품>.md 꼴이다: {path.name}"
        found[int(match.group(1))] = path
    assert found, "공통 부품 갈래 하위 문서를 하나도 찾지 못했다"
    return found


def _chapter(text: str, number: int) -> str:
    start = text.index(f"\n## {number}. ")
    following = text.find("\n## ", start + 1)
    return text[start : following if following != -1 else len(text)]


def test_the_subdocs_are_numbered_without_gaps_like_the_head() -> None:
    numbers = sorted(_subdocs())
    assert numbers == list(range(1, len(numbers) + 1)), numbers
    head = KIT.read_text(encoding="utf-8")
    assert f"K1 ~ K{len(numbers)} " in head, (
        f"머리 문서가 적은 갈래 수가 하위 문서와 다름 — 하위 문서 K1 ~ K{len(numbers)}"
    )


def test_the_index_links_every_subdoc_once_and_only_files_that_exist() -> None:
    text = KIT.read_text(encoding="utf-8")
    broken = [target for _, target in LINK.findall(text) if not (KIT.parent / target).is_file()]
    assert not broken, f"없는 하위 문서를 가리키는 링크: {broken}"
    index = LINK.findall(_chapter(text, 2))
    targets = [target for _, target in index]
    subdocs = _subdocs()
    expected = {number: f"kit/{path.name}" for number, path in subdocs.items()}
    missing = sorted(set(expected.values()) - set(targets))
    assert not missing, f"2장 색인 표에 없는 하위 문서: {missing}"
    assert len(targets) == len(set(targets)), f"2장 색인 표에 두 번 선 하위 문서: {targets}"
    for label, target in index:
        number = next(n for n, t in expected.items() if t == target)
        assert label.startswith(f"K{number} "), (label, target)


def test_the_index_stage_says_what_the_subdocs_still_have_to_move() -> None:
    by_target = {f"kit/{path.name}": number for number, path in _subdocs().items()}
    bodies = {number: path.read_text(encoding="utf-8") for number, path in _subdocs().items()}
    left = "③ 남음"
    assert any(left in body for body in bodies.values()), "남은 갈래가 없으면 이 시험을 걷는다"
    for row in _chapter(KIT.read_text(encoding="utf-8"), 2).splitlines():
        numbers = [by_target[target] for _, target in LINK.findall(row) if target in by_target]
        if not numbers:
            continue
        stage = row.rstrip(" |").rsplit(" | ", 1)[1]
        remaining = [number for number in numbers if left in bodies[number]]
        assert bool(remaining) == (left in stage), (numbers, remaining, stage)
        if len(numbers) > 1 and remaining:
            named = [number for number in numbers if re.search(rf"\bK{number}\b", stage)]
            assert named == remaining, (remaining, stage)


def test_each_subdoc_has_its_branch_head_the_pointer_and_a_body() -> None:
    for number, path in _subdocs().items():
        lines = path.read_text(encoding="utf-8").splitlines()
        assert lines and lines[0].startswith(f"# K{number} "), (path.name, lines[:1])
        pointers = [i for i, line in enumerate(lines) if line.startswith("> ") and POINTER in line]
        assert len(pointers) == 1, f"{path.name} 의 머리 문서 가리킴 줄은 하나다"
        assert f"갈래 K{number} " in lines[pointers[0]], path.name
        body = [line for line in lines[pointers[0] + 1 :] if line.strip()]
        assert body, f"{path.name} 의 몸이 비었다 — 갈래 규격을 적거나 색인에서 걷는다"
