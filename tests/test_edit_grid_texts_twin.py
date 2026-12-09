# Purpose: 새 서버 편집 그리드 글 표가 지금 앱 그리드 껍데기의 글 짓기와 한 벌인지 묶는다.

"""편집 그리드 글 표 쌍둥이.

지금 앱 파일은 고치지 않는다(보드 6 — 지금 앱 src 0 줄) — 그래서 그리드 글 짓기가 두 곳에 있다.
지금 앱은 `components/edit_grid`(원본), 새 서버 편집본 창구(`api/grid_drafts`)는 Streamlit 을
들이지 않는 `services/edit_grid_texts` 를 읽는다. 이 시험이 두 쪽의 함수 몸(설명 글 뺌) · 상수 ·
그 몸이 읽는 바깥 이름이 같은지, 같은 표에서 같은 글을 짓는지 본다 — 한쪽만 고치면 빨강이다.
"""

from __future__ import annotations

import ast
import builtins
import json
from pathlib import Path
from typing import Any

import pytest

from capa_simulation.components import edit_grid
from capa_simulation.services import edit_grid_texts
from capa_simulation.services.edit_grid import GridSpec, ValueFormat

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CURRENT = PROJECT_ROOT / "src" / "capa_simulation" / "components" / "edit_grid.py"
TWIN = PROJECT_ROOT / "src" / "capa_simulation" / "services" / "edit_grid_texts.py"
# 쌍둥이가 맡는 이름 — 새 서버가 부르는 넷과 그 넷이 기대는 것.
TWIN_NAMES = (
    "CHANGES_BUTTON",
    "_bound_text",
    "CHOICE_ERROR_ITEMS",
    "CHOICE_ERROR_CHARS",
    "choice_error",
    "_rows_texts",
    "texts",
    "_base_texts",
    "texts_for_empty",
)


def _top_level(path: Path) -> dict[str, ast.AST]:
    """파일 맨 위 함수 · 이름 대입을 이름으로 — 함수는 설명 글을 걷은 몸."""
    found: dict[str, ast.AST] = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.FunctionDef):
            body = node.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                node.body = body[1:]
            found[node.name] = node
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name):
                found[target.id] = node
    return found


def test_the_twin_names_have_the_same_bodies_as_the_current_grid_shell() -> None:
    current, twin = _top_level(CURRENT), _top_level(TWIN)

    different = [
        name
        for name in TWIN_NAMES
        if name not in current
        or name not in twin
        or ast.dump(current[name]) != ast.dump(twin[name])
    ]
    assert not different, f"지금 그리드 껍데기와 갈라진 글 짓기: {different}"
    # 쌍둥이 파일에는 맡은 이름 밖의 함수 · 상수를 두지 않는다(둘 다 고칠 곳이 늘지 않게).
    assert set(twin) == set(TWIN_NAMES)


def test_the_outside_names_the_twin_bodies_read_are_the_same_objects() -> None:
    """몸이 같아도 읽는 바깥 이름(`format_value` · `LOCKED_TOAST` · 조사 붙이기 …)이 다른 것을
    가리키면 글이 갈린다 — 두 모듈에서 같은 것이어야 한다."""
    twin = _top_level(TWIN)
    read = {
        node.id
        for name in TWIN_NAMES
        for node in ast.walk(twin[name])
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
    }
    outside = sorted(
        name
        for name in read - set(TWIN_NAMES)
        if hasattr(edit_grid_texts, name) and not hasattr(builtins, name)
    )

    assert outside, "바깥 이름을 하나도 못 찾음 — 시험이 헛돎"
    apart = [
        name
        for name in outside
        if getattr(edit_grid, name, None) is not getattr(edit_grid_texts, name)
    ]
    assert apart == [], f"두 쪽이 다른 것을 읽는 이름: {apart}"


_TEXT = ValueFormat("text", 0)
# 글이 갈리는 표 꼴 — 수(정수 · 상한) · 퍼센트 경계 · 유효숫자 · 글 · 고르기 · 후보 칸, 줄 규칙.
# 값은 합성.
SPECS = (
    GridSpec(
        "DEMO_FIXED", "데모 수", ("공정",), ("202601", "202602"),
        ValueFormat("fixed", 1, integer=True, max_value=1000.0),
    ),
    GridSpec(
        "DEMO_PERCENT", "데모 수율", ("공정",), ("수율",), ValueFormat("percent", 2, max_value=1.0)
    ),
    GridSpec("DEMO_SIG", "데모 유효", ("공정",), ("값",), ValueFormat("sig", 3, min_value=None)),
    GridSpec(
        "DEMO_ROWS", "데모 명단", ("No.",), ("계정", "이름", "등급"), _TEXT,
        column_formats=(
            ("계정", ValueFormat("text", 0, pattern=r"[a-z.]+", max_length=12)),
            ("이름", _TEXT),
            ("등급", ValueFormat("choice", 0, options=("열람", "실무자", "관리자", "개발자"))),
        ),
        id_column="_id",
        label_column="_label",
        row_ops=True,
    ),
    GridSpec(
        "DEMO_SUGGEST", "데모 공정", ("No.",), ("참조", "STEP"), _TEXT,
        column_formats=(
            ("참조", ValueFormat("suggest", 0, max_length=8)),
            ("STEP", ValueFormat("suggest", 0)),
        ),
        id_column="_id",
    ),
)  # fmt: skip


@pytest.mark.parametrize("spec", SPECS, ids=[spec.table for spec in SPECS])
def test_the_two_sides_build_the_same_texts_for_the_same_table(spec: GridSpec) -> None:
    for label in ("적용 전 변경", "저장 전 변경"):
        current: Any = edit_grid.texts(spec, changes_label=label)
        twin: Any = edit_grid_texts.texts(spec, changes_label=label)
        assert json.dumps(current, ensure_ascii=False, sort_keys=True) == json.dumps(
            twin, ensure_ascii=False, sort_keys=True
        )


def test_the_two_sides_build_the_same_empty_texts_and_choice_errors() -> None:
    label = "적용 전 변경"
    assert edit_grid.texts_for_empty(changes_label=label) == edit_grid_texts.texts_for_empty(
        changes_label=label
    )
    for options in (["A", "B"], [f"항목{n}" for n in range(12)]):
        assert edit_grid.choice_error(options) == edit_grid_texts.choice_error(options)
    assert edit_grid.CHANGES_BUTTON == edit_grid_texts.CHANGES_BUTTON
