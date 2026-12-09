# Purpose: 새 판 쪽 파일 · 새 서버 꾸러미를 지금 Streamlit 입구가 들이지 않는지 닫힘으로 본다.

"""지금 입구의 import 닫힘(보드 6 — 지금 앱 src 0 줄 · 새 판 쪽 파일은 자유).

새 판(React · 새 서버)만 쓰는 새 파일은 지금 앱 파일을 고치지 않고 따로 둔다. 그 파일이 「새 판 쪽」
이려면 지금 Streamlit 입구(`capa_server.py` · `app.py` · `app_pages/*.py`)가 들이지 않아야 한다 —
들이면 지금 앱 거동이 그 파일에 기대게 된다. 이 시험은 입구에서 AST 로 모든 import(함수 안 늦은
import 포함)를 따라간 저장소 파일 닫힘에 `NEW_SIDE_FILES` 와 새 서버 꾸러미(`capa_simulation.api`)가
없는지 본다. 목록은 개편 지킴 도구(worklog `guard_check.py` 의 NEW_SIDE)와 한 벌이다 — 그 도구는
목록 파일의 손을 지금 앱 손으로 세지 않는 대신 이 시험의 목록과 같은지 맞댄다.
"""

from __future__ import annotations

import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ROOTS = (PROJECT_ROOT / "src", PROJECT_ROOT)
NEW_SIDE_FILES = (
    "src/capa_simulation/auth/request_context.py",
    "src/capa_simulation/module_window.py",
    "src/capa_simulation/module_window_page.py",
    "src/capa_simulation/screen_links.py",
    "src/capa_simulation/services/edit_grid_texts.py",
)
NEW_SERVER_PACKAGE = "src/capa_simulation/api/"


def _resolve(name: str) -> Path | None:
    for root in ROOTS:
        candidate = root.joinpath(*name.split("."))
        if (candidate / "__init__.py").is_file():
            return candidate / "__init__.py"
        if candidate.with_suffix(".py").is_file():
            return candidate.with_suffix(".py")
    return None


def _module_of(path: Path) -> str:
    for root in ROOTS:
        try:
            parts = list(path.relative_to(root).with_suffix("").parts)
        except ValueError:
            continue
        return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
    return ""


def _imported_names(node: ast.AST, package: str) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        if node.level:
            base = package.split(".")[: len(package.split(".")) - (node.level - 1)]
            head = ".".join(base + ([node.module] if node.module else []))
        else:
            head = node.module or ""
        return [head] + [f"{head}.{alias.name}" for alias in node.names]
    return []


def entry_closure() -> set[str]:
    """지금 입구가 들이는 저장소 `.py` 닫힘(저장소 뿌리 기준 경로)."""
    seen: set[Path] = set()
    todo = [
        PROJECT_ROOT / "capa_server.py",
        PROJECT_ROOT / "app.py",
        *sorted((PROJECT_ROOT / "app_pages").glob("*.py")),
    ]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        module = _module_of(path)
        package = module if path.name == "__init__.py" else module.rpartition(".")[0]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            for name in _imported_names(node, package):
                parts = name.split(".")
                for end in range(1, len(parts) + 1):
                    found = _resolve(".".join(parts[:end]))
                    if found is not None and found not in seen:
                        todo.append(found)
    return {path.relative_to(PROJECT_ROOT).as_posix() for path in seen}


def test_the_closure_reaches_the_current_app_including_late_imports() -> None:
    """셈이 헛돌지 않는다 — 입구 · 화면 · 함수 안에서만 들이는 지금 앱 파일까지 닿는다."""
    closure = entry_closure()

    assert {"capa_server.py", "app.py", "src/capa_simulation/alerts.py"} <= closure
    # 지금 그리드 껍데기는 화면 함수 안 늦은 import 로도 닿는 지금 앱 파일이다.
    assert "src/capa_simulation/components/edit_grid.py" in closure
    assert len(closure) > 300


def test_the_streamlit_entry_never_imports_the_new_side_files() -> None:
    closure = entry_closure()

    assert [path for path in NEW_SIDE_FILES if path in closure] == []
    assert sorted(path for path in closure if path.startswith(NEW_SERVER_PACKAGE)) == []


def test_every_new_side_file_exists() -> None:
    """목록이 낡지 않는다 — 옮기거나 지운 파일은 목록에서도 걷는다."""
    assert [path for path in NEW_SIDE_FILES if not (PROJECT_ROOT / path).is_file()] == []
