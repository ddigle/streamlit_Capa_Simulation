# Purpose: 관리 영역 페이지를 시험 DB 로 돌리는 AppTest 스크립트 글을 짓는 시험 도우미다.

"""관리 영역 시험이 함께 쓰는 페이지 스크립트 글.

`settings.DUCKDB_PATH` 를 시험 DB 로 돌려 둔 뒤 페이지 파일을 `__main__` 으로 돌린다. 설비 페이지용
`test_equipment_pages._page_script(page, path)` 와 달리 페이지를 관리 영역 하나로 정해 둔다.
"""

from __future__ import annotations

from pathlib import Path

_PAGE = Path(__file__).resolve().parents[1] / "app_pages" / "admin_area.py"


def admin_area_script(database_path: Path) -> str:
    """시험 DB `database_path` 로 관리 영역 페이지를 돌리는 AppTest 스크립트 글."""
    return f"""
from pathlib import Path

import capa_simulation.settings as settings

settings.DUCKDB_PATH = Path({str(database_path)!r})

source = Path({str(_PAGE)!r})
exec(
    compile(source.read_text(encoding="utf-8"), str(source), "exec"),
    {{"__name__": "__main__"}},
)
"""
