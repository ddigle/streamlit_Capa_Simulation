# Purpose: React 판 화면별 읽기 · 쓰기 · 기억 목록이 생성기 출력과 같고 빠짐없는지 지킨다.

"""React 판 화면별 읽기 · 쓰기 · 기억 목록(`docs/react/screen_io.*`) 그물.

생성기는 `scripts/build_react_screen_io.py`, 손 보정 표 · 창구 사본은 `docs/react/source/`.
화면 코드가 부르는 서버 함수 · 세션 칸이 바뀌면 목록이 낡으므로 생성기를 다시 돌려 함께 커밋한다.
"""

from __future__ import annotations

import ast
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_react_screen_io import (  # noqa: E402
    BASE_ID,
    CATALOG,
    OUT_JSON,
    OUT_MD,
    RULES,
    main,
    render,
    scan,
)
from react_screen_map import (  # noqa: E402
    ADMIN_DIAG,
    COMMON_ID,
    CONST_ONLY,
    SHELL_ADD,
    SHELL_ID,
    screens,
)
from session_state_baseline import SESSION_STATE_SITES  # noqa: E402


@pytest.fixture(scope="module")
def rendered() -> dict[str, str]:
    return render(ROOT)


def test_the_screen_io_list_is_the_generators_output(rendered: dict[str, str]) -> None:
    stale = [
        path for path, text in rendered.items() if (ROOT / path).read_text(encoding="utf-8") != text
    ]
    assert sorted(rendered) == sorted([OUT_JSON, OUT_MD])
    assert not stale, (
        "docs/react/screen_io 가 낡았다 — `python scripts/build_react_screen_io.py` 로 다시 지어"
        f" 함께 커밋한다: {stale}"
    )


def test_the_session_sites_are_the_baseline_sites_and_all_are_classified(
    rendered: dict[str, str],
) -> None:
    """세션 칸 자리 셈이 `tests/session_state_baseline.py` 와 파일마다 같고, 넷 가름에서 빠진
    칸이 없다."""
    found = scan(ROOT)
    per_file = Counter(site.file for site in found.sites if not site.slot)
    assert dict(per_file) == SESSION_STATE_SITES
    data = json.loads(rendered[OUT_JSON])
    assert data["totals"]["session_sites"] == sum(SESSION_STATE_SITES.values())
    assert data["totals"]["unclassified"] == 0
    declared = 0
    for file in found.trees:
        tree = ast.parse((ROOT / file).read_text(encoding="utf-8"))
        declared += sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and getattr(node.func, "id", getattr(node.func, "attr", "")) == "SessionSlot"
            and node.args
        )
    assert data["totals"]["session_slots"] == declared


def test_every_screen_and_every_catalog_row_is_listed(rendered: dict[str, str]) -> None:
    data = json.loads(rendered[OUT_JSON])
    ids = [group["id"] for group in data["groups"]]
    assert ids == [s.id for s in screens(ROOT)] + [SHELL_ID, COMMON_ID, BASE_ID]
    catalog = json.loads((ROOT / CATALOG).read_text(encoding="utf-8"))
    linked = {link["id"] for group in data["groups"] for link in group["catalog"]}
    assert {row["id"] for row in catalog["rows"]} == linked
    assert data["catalog_unlinked"] == []


# ------------------------------------------------------------- 합성 나무로 생성기 자체를 본다
DEMO_PAGE = """# Purpose: 합성 견본.
import streamlit as st

from capa_simulation.persistence.cache import get_scenario_repository
from capa_simulation.services.demo import load_demo

st.session_state["demo_filter_v1"] = load_demo()
get_scenario_repository().save_demo([])
"""
DEMO_REPOSITORY = """# Purpose: 합성 견본.
class DemoRepository:
    @audited("data_demo_save")
    def save_demo(self, rows):
        return rows

    def list_demo(self):
        return []
"""


def _demo_tree(root: Path) -> None:
    files = {
        "app.py": "# Purpose: 합성 견본.\n",
        "app_pages/demo_page.py": DEMO_PAGE,
        "src/capa_simulation/__init__.py": "",
        "src/capa_simulation/navigation.py": (
            '# Purpose: 합성 견본.\nDEMO = PageSpec("app_pages/demo_page.py", "데모")\n'
        ),
        "src/capa_simulation/components/__init__.py": "",
        "src/capa_simulation/services/demo.py": (
            "# Purpose: 합성 견본.\ndef load_demo():\n    return 1\n"
        ),
        "src/capa_simulation/persistence/cache.py": (
            "# Purpose: 합성 견본.\ndef get_scenario_repository():\n    return None\n"
        ),
        "src/capa_simulation/persistence/repository.py": DEMO_REPOSITORY,
    }
    for name in (*CONST_ONLY, *ADMIN_DIAG, *SHELL_ADD):
        files[f"src/capa_simulation/components/{name}.py"] = "# Purpose: 합성 견본.\n"
    for name, text in files.items():
        place = root / name
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text(text, encoding="utf-8")
    rules = {
        "rules": [["filter", "B", "T", "보기 조건"]],
        "func_rules": [],
        "key_overrides": {},
        "slot_overrides": {},
    }
    catalog = {
        "rows": [
            {
                "id": "Z01",
                "section": "Z. 합성",
                "route": "GET /api/demo",
                "kind": "읽기",
                "long": "",
                "used_by": "전부",
                "functions": ["load_demo"],
                "modules": [],
            }
        ]
    }
    for name, data in ((RULES, rules), (CATALOG, catalog)):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_the_generator_writes_then_check_passes_and_a_new_session_key_fails(tmp_path: Path) -> None:
    _demo_tree(tmp_path)
    assert main(["--check"], root=tmp_path) == 1
    assert main([], root=tmp_path) == 0
    assert main(["--check"], root=tmp_path) == 0

    data = json.loads((tmp_path / OUT_JSON).read_text(encoding="utf-8"))
    (demo,) = [g for g in data["groups"] if g["id"] == "demo_page"]
    assert {(r["module"], r["function"]) for r in demo["reads"]} == {
        ("services.demo", "load_demo"),
        ("persistence.cache", "get_scenario_repository"),
    }
    assert demo["writes"] == [
        {
            "module": "persistence.repository.DemoRepository",
            "function": "save_demo",
            "guard": "audited(data_demo_save)",
            "sites": 1,
        }
    ]
    assert demo["memory"] == [
        {"group": "BT", "key": "demo_filter_v1", "label": "보기 조건", "slot": False, "sites": 1}
    ]
    assert demo["catalog"] == [
        {"id": "Z01", "route": "GET /api/demo", "kind": "읽기", "by": ["load_demo"]}
    ]
    (shell,) = [g for g in data["groups"] if g["id"] == SHELL_ID]
    assert [link["by"] for link in shell["catalog"]] == [["화면"]]

    page = tmp_path / "app_pages" / "demo_page.py"
    page.write_text(DEMO_PAGE + 'st.session_state["demo_open_v1"] = True\n', encoding="utf-8")
    assert main(["--check"], root=tmp_path) == 1


def test_a_hand_table_line_for_a_vanished_key_stops_the_generator(tmp_path: Path) -> None:
    _demo_tree(tmp_path)
    rules = json.loads((tmp_path / RULES).read_text(encoding="utf-8"))
    rules["key_overrides"]["demo_gone_v1"] = ["X", "", "위젯 장치"]
    (tmp_path / RULES).write_text(json.dumps(rules, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit, match="demo_gone_v1"):
        main(["--check"], root=tmp_path)


def test_a_catalog_screen_word_without_an_alias_stops_the_generator(tmp_path: Path) -> None:
    _demo_tree(tmp_path)
    catalog = json.loads((tmp_path / CATALOG).read_text(encoding="utf-8"))
    catalog["rows"][0]["used_by"] = "새 화면"
    (tmp_path / CATALOG).write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit, match="새 화면"):
        main(["--check"], root=tmp_path)
