# Purpose: React 판 화면별 점검표가 생성기 출력과 같고 AppTest 시험 · 화면을 빠짐없이 싣는지 지킨다.

"""React 판 화면별 점검표(`docs/react/checklist/`) 그물.

생성기는 `scripts/build_react_checklist.py`(화면 표 · 조각 주인 표는 `scripts/react_screen_map.py`).
시험 이름 · docstring · `assert` 글을 고치면 점검표가 낡으므로 생성기를 다시 돌려 함께 커밋한다.
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_react_checklist import OUT_DIR, SHARED_ID, main, render  # noqa: E402
from react_screen_map import ADMIN_DIAG, CONST_ONLY, SHELL_ADD, screens  # noqa: E402


@pytest.fixture(scope="module")
def rendered() -> dict[str, str]:
    return render(ROOT)


def test_the_checklist_is_the_generators_output(rendered: dict[str, str]) -> None:
    """커밋된 점검표는 지금 시험 · 화면 선언으로 다시 지은 글과 바이트까지 같고 남는 파일이 없다."""
    stale = [
        path for path, text in rendered.items() if (ROOT / path).read_text(encoding="utf-8") != text
    ]
    present = {p.relative_to(ROOT).as_posix() for p in (ROOT / OUT_DIR).rglob("*") if p.is_file()}
    extra = sorted(present - set(rendered))
    assert not stale and not extra, (
        "docs/react/checklist 가 낡았다 — `python scripts/build_react_checklist.py` 로 다시"
        f" 지어 함께 커밋한다.\n다름: {stale}\n남음: {extra}"
    )


def test_the_screen_table_matches_the_navigation_declaration() -> None:
    """AST 로 읽은 화면 표가 앱이 쓰는 선언(`ALL_SPECS`)과 같다 — 화면 id · 제목 · 주소 · 구현중."""
    from capa_simulation.navigation import ALL_SPECS

    declared = [(Path(s.path).stem, s.title, s.href, s.implementing) for s in ALL_SPECS]
    read = [(s.id, s.title, s.href, s.implementing) for s in screens(ROOT)]
    assert sorted(read) == sorted(declared)


def _apptest_tests() -> set[str]:
    """몸통에서 AppTest 를 바로 부르는 `test_` 함수 — 점검표가 반드시 실어야 하는 바닥."""
    out: set[str] = set()
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        bodies: list[tuple[str, ast.AST]] = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                bodies.append((node.name, node))
            elif isinstance(node, ast.ClassDef):
                bodies += [
                    (f"{node.name}::{sub.name}", sub)
                    for sub in node.body
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
        for qual, body in bodies:
            if qual.split("::")[-1].startswith("test_") and any(
                isinstance(sub, ast.Name) and sub.id == "AppTest" for sub in ast.walk(body)
            ):
                out.add(f"tests/{path.name}::{qual}")
    return out


def test_every_screen_has_a_page_and_every_apptest_test_a_row(rendered: dict[str, str]) -> None:
    """화면(선언 전부)과 공용 묶음이 저마다 JSON · md 를 갖고, AppTest 를 부르는 시험은 모두
    한 줄 이상이다."""
    index = json.loads(rendered[f"{OUT_DIR}/index.json"])
    ids = [row["screen"] for row in index["screens"]]
    assert ids == [s.id for s in screens(ROOT)] + [SHARED_ID]
    for sid in ids:
        assert f"{OUT_DIR}/{sid}.json" in rendered and f"{OUT_DIR}/{sid}.md" in rendered
    rows: set[str] = set()
    for sid in ids:
        page = json.loads(rendered[f"{OUT_DIR}/{sid}.json"])
        assert page["screen"] == sid
        for item in page["items"]:
            rows.add(item["id"])
            assert item["sentence"] and item["checks"], item["id"]
            for check in item["checks"]:
                assert (check["find"] is None) == (check["expect"] == "manual"), item["id"]
    missing = sorted(_apptest_tests() - rows)
    assert not missing, f"점검표에 없는 AppTest 시험: {missing[:20]}"
    assert index["totals"]["items"] == len(rows)
    rule_ids = [rule["id"] for rule in index["rules"]]
    assert rule_ids and len(rule_ids) == len(set(rule_ids))


# ------------------------------------------------------------- 합성 나무로 생성기 자체를 본다
DEMO_TEST = '''# Purpose: 합성 견본.
from streamlit.testing.v1 import AppTest

PAGE = "app_pages/demo_page.py"
WORDS = ("하나", "둘")


def test_the_demo_page_says_hello() -> None:
    """데모 화면은 인사 글을 보인다(UI-TXT-01)."""
    app = AppTest.from_file(PAGE).run()
    assert not app.exception
    assert "데모 인사" in app.markdown[0].value
    assert "옛 글" not in [m.value for m in app.caption]
    assert app.button(key="demo_go")
    for word in WORDS:
        assert word in app.sidebar.markdown[0].value
    if app.sidebar.markdown:
        assert "조건 글" in app.sidebar.markdown[0].value
    assert "갈래 하나" in app.markdown[0].value or "갈래 둘" in app.markdown[0].value


def test_a_plain_helper_is_not_a_screen_test() -> None:
    assert 1 + 1 == 2
'''


def _demo_tree(root: Path) -> None:
    files = {
        "app.py": "# Purpose: 합성 견본.\n",
        "app_pages/demo_page.py": "# Purpose: 합성 견본.\n",
        "src/capa_simulation/__init__.py": "",
        "src/capa_simulation/navigation.py": (
            '# Purpose: 합성 견본.\nDEMO = PageSpec("app_pages/demo_page.py", "데모")\n'
        ),
        "src/capa_simulation/components/__init__.py": "",
        "docs/design_rules.md": (
            "#### UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다\n\n- 판단: 지우면 무엇을 못 하나?\n"
        ),
        "tests/test_demo_page.py": DEMO_TEST,
    }
    for name in (*CONST_ONLY, *ADMIN_DIAG, *SHELL_ADD):
        files[f"src/capa_simulation/components/{name}.py"] = "# Purpose: 합성 견본.\n"
    for name, text in files.items():
        place = root / name
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text(text, encoding="utf-8")


def test_the_generator_writes_then_check_passes_and_an_edited_test_fails(tmp_path: Path) -> None:
    _demo_tree(tmp_path)
    assert main(["--check"], root=tmp_path) == 1
    assert main([], root=tmp_path) == 0
    assert main(["--check"], root=tmp_path) == 0

    page = json.loads((tmp_path / OUT_DIR / "demo_page.json").read_text(encoding="utf-8"))
    (item,) = page["items"]
    assert item["id"] == "tests/test_demo_page.py::test_the_demo_page_says_hello"
    assert item["sentence"] == "데모 화면은 인사 글을 보인다(UI-TXT-01)."
    assert item["rules"] == ["UI-TXT-01"]
    assert item["checks"] == [
        {"find": {"text": "데모 인사"}, "expect": "present", "where": ["value", "markdown"]},
        {"find": {"text": "옛 글"}, "expect": "absent", "where": ["value", "caption"]},
        {"find": {"element": "button", "key": "demo_go"}, "expect": "present"},
        {"find": {"text": "하나"}, "expect": "present", "where": ["value", "markdown", "sidebar"]},
        {"find": {"text": "둘"}, "expect": "present", "where": ["value", "markdown", "sidebar"]},
        {
            "find": {"text": "조건 글"},
            "expect": "present",
            "where": ["value", "markdown", "sidebar"],
            "conditional": True,
        },
    ]
    assert page["counts"]["screen_checks"] == 5
    markdown = (tmp_path / OUT_DIR / "demo_page.md").read_text(encoding="utf-8")
    assert "## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다" in markdown
    assert "> 판단: 지우면 무엇을 못 하나?" in markdown

    test_file = tmp_path / "tests" / "test_demo_page.py"
    test_file.write_text(
        DEMO_TEST.replace("인사 글을 보인다", "인사 글을 크게 보인다"), encoding="utf-8"
    )
    assert main(["--check"], root=tmp_path) == 1
    (tmp_path / OUT_DIR / "stray.md").write_text("떠도는 파일\n", encoding="utf-8")
    assert main([], root=tmp_path) == 0
    assert not (tmp_path / OUT_DIR / "stray.md").exists()
    assert main(["--check"], root=tmp_path) == 0


def test_a_vanished_hand_table_component_stops_the_generator(tmp_path: Path) -> None:
    """손 보정 표의 조각이 사라지면 조용히 다른 몫으로 가르지 않고 멈춘다."""
    _demo_tree(tmp_path)
    (tmp_path / "src/capa_simulation/components" / f"{SHELL_ADD[0]}.py").unlink()
    with pytest.raises(SystemExit, match=SHELL_ADD[0]):
        main(["--check"], root=tmp_path)


def test_an_alias_is_followed_and_an_unresolved_core_text_is_not_dropped(tmp_path: Path) -> None:
    """코어 별칭 상수(`ALIAS = BASE`)는 한 단계 따라가 그 글을 찾을 것으로 두고(그 글이 바뀌면
    --check 가 운다), 끝내 풀지 못한 코어 이름은 조용히 빼지 않고 「못 푼 기대」 손으로 볼 줄로
    남긴다(D8)."""
    _demo_tree(tmp_path)
    (tmp_path / "src/capa_simulation/texts.py").write_text(
        '# Purpose: 합성.\nBASE = "원래 안내"\nALIAS = BASE\nMADE = "".join(["지은", "글"])\n',
        encoding="utf-8",
    )
    test = tmp_path / "tests/test_demo_page.py"
    source = DEMO_TEST.replace(
        "from streamlit.testing.v1 import AppTest",
        "from streamlit.testing.v1 import AppTest\n\nfrom capa_simulation.texts import ALIAS, MADE",
    ).replace(
        '    assert app.button(key="demo_go")',
        "    assert ALIAS in app.markdown[1].value\n    assert MADE in app.markdown[2].value\n"
        '    assert app.button(key="demo_go")',
    )
    test.write_text(source, encoding="utf-8")
    assert main([], root=tmp_path) == 0
    page = json.loads((tmp_path / OUT_DIR / "demo_page.json").read_text(encoding="utf-8"))
    checks = page["items"][0]["checks"]
    assert {"find": {"text": "원래 안내"}, "expect": "present", "where": ["value", "markdown"]} in (
        checks
    )
    assert {"find": None, "expect": "manual", "note": "못 푼 기대", "source": "MADE"} in checks
    markdown = (tmp_path / OUT_DIR / "demo_page.md").read_text(encoding="utf-8")
    assert "못 푼 기대 `MADE`" in markdown
    (tmp_path / "src/capa_simulation/texts.py").write_text(
        '# Purpose: 합성.\nBASE = "바뀐 안내"\nALIAS = BASE\nMADE = "".join(["지은", "글"])\n',
        encoding="utf-8",
    )
    assert main(["--check"], root=tmp_path) == 1


def test_every_disposition_row_points_at_a_current_checklist_item() -> None:
    """점검표 처분 기록(`docs/react/checklist_eval/`)의 항목 id 는 지금 점검표에 있어야 한다 —
    시험이 바뀌거나 사라지면 처분이 지킨 적 없는 항목을 가리키는 것이 드러난다(D8). 처분 합계도
    맞는다."""
    eval_dir = ROOT / "docs" / "react" / "checklist_eval"
    pages = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in (ROOT / OUT_DIR).glob("*.json")
        if path.stem not in ("index",)
    }
    known = {
        item["id"].removeprefix("tests/").replace(".py::", "::")
        for page in pages.values()
        for item in page.get("items", [])
    }
    files = sorted(eval_dir.glob("*.json"))
    assert files, "처분 기록이 없다"
    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        missing = [row["id"] for row in record["rows"] if row["id"] not in known]
        assert not missing, (path.name, missing[:5])
        counted: dict[str, int] = {}
        for row in record["rows"]:
            counted[row["verdict"]] = counted.get(row["verdict"], 0) + 1
        assert counted == record["summary"], path.name
