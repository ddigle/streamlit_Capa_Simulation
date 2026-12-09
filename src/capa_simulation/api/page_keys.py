# Purpose: 새 서버가 지금 화면 파일(app_pages)의 최상위 글 상수(세션 · 위젯 키)를 import 없이
# 읽는다.

"""지금 화면 파일의 키 상수 읽기(AGENTS 14-5 — 세션 · 위젯 키는 주인 한 곳에서 선언하고 나머지는
그 값을 읽는다).

키의 주인이 화면 파일(`app_pages/*.py`)이면 새 서버는 그 파일을 import 하지 못한다(import 하면
화면을 그린다). 그래서 그 파일의 최상위 대입 — `NAME = "…"` 또는 `NAME: Final = "…"` — 을 구문
나무로 읽어 값을 푼다. 없거나 글이 아니면 기동에서 넘어진다(조용히 다른 값으로 서지 않는다).
파일마다 한 번만 읽는다.

키를 import 되는 주인 모듈 상수로 옮겨 화면과 새 서버가 함께 들이게 되면 이 모듈은 걷는다.
"""

from __future__ import annotations

import ast
import functools
from pathlib import Path

from capa_simulation import settings


@functools.cache
def _top_level_texts(path: Path) -> dict[str, str]:
    """`path` 의 최상위 글 상수 — 이름 하나에 글을 대입한 문장(`NAME = "…"` · `NAME: T = "…"`)만."""
    texts: dict[str, str] = {}
    for statement in ast.parse(path.read_text(encoding="utf-8"), filename=str(path)).body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target, value = statement.targets[0], statement.value
        elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
            target, value = statement.target, statement.value
        else:
            continue
        if (
            isinstance(target, ast.Name)
            and isinstance(value, ast.Constant)
            and isinstance(value.value, str)
        ):
            texts[target.id] = value.value
    return texts


def page_constant(page: str, name: str, *, root: Path = settings.PROJECT_ROOT) -> str:
    """지금 화면 파일 `app_pages/<page>` 의 최상위 글 상수 `name` 의 값 — 없으면 `LookupError`."""
    path = root / "app_pages" / page
    try:
        return _top_level_texts(path)[name]
    except KeyError:
        raise LookupError(f"{path.name} 에 글 상수 {name} 이 없습니다") from None
