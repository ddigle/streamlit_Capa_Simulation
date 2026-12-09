# Purpose: 새 서버가 지금 화면 파일의 최상위 글 상수를 두 대입 꼴 모두 읽고, 없거나 글이 아니면
# 넘어지는지 본다.

"""지금 화면 파일 키 상수 읽기(`api/page_keys.py` — AGENTS 14-5 「키는 주인 한 곳」).

새 서버는 화면 파일을 import 하지 못해 키 상수 줄을 구문 나무로 읽는다. 화면 파일이 키를
`NAME = "…"` 로 적든 `NAME: Final = "…"` 로 적든 같은 값을 읽고, 그 밖(최상위가 아닌 자리 · 글이
아닌 값 · 없음)은 조용히 다른 값으로 서지 않고 넘어진다. 화면 파일 꼴은 합성 `demo_*` 다.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from capa_simulation.api.page_keys import page_constant

_PAGE = "demo_page.py"


def _root(tmp_path: Path, text: str) -> Path:
    (tmp_path / "app_pages").mkdir()
    (tmp_path / "app_pages" / _PAGE).write_text(text, encoding="utf-8")
    return tmp_path


def test_a_key_is_read_from_either_assignment_form(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        "from typing import Final\n"
        "\n"
        'DEMO_PLAIN = "demo_plain_key"\n'
        'DEMO_FINAL: Final = "demo_final_key"\n'
        "DEMO_WRAPPED: Final = (\n"
        '    "demo_wrapped_key"\n'
        ")\n",
    )

    assert page_constant(_PAGE, "DEMO_PLAIN", root=root) == "demo_plain_key"
    assert page_constant(_PAGE, "DEMO_FINAL", root=root) == "demo_final_key"
    assert page_constant(_PAGE, "DEMO_WRAPPED", root=root) == "demo_wrapped_key"


@pytest.mark.parametrize(
    "name", ["DEMO_COUNT", "DEMO_BARE", "DEMO_NESTED", "DEMO_INNER", "DEMO_NONE"]
)
def test_a_key_that_is_not_a_top_level_text_stops_the_boot(tmp_path: Path, name: str) -> None:
    root = _root(
        tmp_path,
        "from typing import Final\n"
        "\n"
        "DEMO_COUNT = 3\n"
        "DEMO_BARE: Final[str]\n"
        "if True:\n"
        '    DEMO_NESTED = "demo_nested_key"\n'
        "\n"
        "\n"
        "def demo() -> None:\n"
        '    DEMO_INNER = "demo_inner_key"\n',
    )

    with pytest.raises(LookupError, match=name):
        page_constant(_PAGE, name, root=root)


def test_the_new_server_keys_come_from_the_page_files() -> None:
    """새 서버의 화면 파일 키 셋은 지금 화면 파일 줄에서 읽은 값이다(글자로 다시 적지 않는다)."""
    from capa_simulation.api import home_view, space_editor

    assert home_view.PROCESS_FIELD_KEY == page_constant("home.py", "PROCESS_FIELD_KEY")
    assert space_editor.FAB_VIEWER_KEY == page_constant("space_status.py", "FAB_VIEWER_KEY")
    assert space_editor.FAB_EDITOR_KEY == page_constant("space_status.py", "FAB_EDITOR_KEY")
