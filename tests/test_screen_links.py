# Purpose: 링크 낱말 표가 지금 화면 선언 · 인자 이름 상수와 같고 생성물이 최신인지 지킨다.

"""링크 낱말 표 그물(사전 작업 6).

표(`capa_simulation.screen_links`)는 낱말을 고치지 않고 목록만 둔다. 그래서 「표 = 지금 코드」 를
기계가 본다 — 화면 선언(`navigation.ALL_SPECS` · 새 화면 전용 `REACT_SPECS`)의 주소 · 파일 이름 ·
제목, 인자 이름 상수의 값,
표에 적은 만드는 곳 · 읽는 곳이 아직 있는지. 화면 파일(`app_pages/`)은 import 하면 그 화면을
그리므로 AST 로 읽는다. 표에 없는 새 인자 상수(`…_PARAM = "…"`)를 만들면 여기서 막힌다.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_screen_links as export  # noqa: E402

from capa_simulation import module_registry, navigation, screen_links  # noqa: E402

_PARAM_CONSTANT = re.compile(r"^[A-Z][A-Z0-9_]*_PARAM$")
_SCANNED = ("app.py", "app_pages", "src/capa_simulation")


def _module_strings(path: Path) -> dict[str, str]:
    """파일 맨 위의 `이름 = "글"` · `이름: Final = "글"` 대입."""
    found: dict[str, str] = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        target: ast.expr | None = None
        value: ast.expr | None = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign):
            target, value = node.target, node.value
        if (
            isinstance(target, ast.Name)
            and isinstance(value, ast.Constant)
            and isinstance(value.value, str)
        ):
            found[target.id] = value.value
    return found


def _scanned_files() -> list[Path]:
    files: list[Path] = []
    for place in _SCANNED:
        path = PROJECT_ROOT / place
        files.extend([path] if path.is_file() else sorted(path.rglob("*.py")))
    return files


def test_the_screen_table_is_the_navigation_declaration() -> None:
    """주소 낱말 · 화면 파일 이름 · 제목 · 기본 화면이 화면 선언과 하나하나 같다."""
    declared = [
        (Path(spec.path).stem, spec.href, spec.title, spec.default)
        for spec in (*navigation.ALL_SPECS, *navigation.REACT_SPECS)
    ]
    listed = [
        (screen.screen_id, screen.href, screen.title, screen.default)
        for screen in screen_links.SCREENS
    ]

    assert listed == declared


def test_only_the_default_screen_lives_at_the_root() -> None:
    roots = [screen for screen in screen_links.SCREENS if screen.path == "/"]
    assert [screen.screen_id for screen in roots] == ["home"]
    hrefs = [screen.href for screen in screen_links.SCREENS]
    assert len(hrefs) == len(set(hrefs))
    assert all("-" not in href for href in hrefs), "코어 주소에 하이픈이 생기면 모듈 주소와 겹친다"


def test_every_param_constant_in_the_app_is_listed() -> None:
    """지금 코드의 인자 이름 상수(`…_PARAM`) 값은 모두 표에 있다 — 새 낱말은 표부터."""
    words = screen_links.link_words()
    missing = [
        f"{path.relative_to(PROJECT_ROOT).as_posix()}:{name}={value!r}"
        for path in _scanned_files()
        for name, value in _module_strings(path).items()
        if _PARAM_CONSTANT.match(name) and value not in words
    ]

    assert not missing, "링크 낱말 표에 없는 주소 인자:\n" + "\n".join(missing)


def test_each_listed_word_matches_its_source_constant() -> None:
    sources = [(param.source, param.name) for param in screen_links.LINK_PARAMS]
    sources += [
        (source, name)
        for source, name in zip(
            screen_links.DROPPED_PARAM_SOURCES, screen_links.DROPPED_PARAMS, strict=True
        )
    ]
    for source, name in sources:
        file, _, constant = source.partition(":")
        values = _module_strings(PROJECT_ROOT / file)
        assert values.get(constant) == name, source


def test_listed_makers_and_readers_still_exist() -> None:
    """표가 가리키는 곳이 사라지면(옮김 · 이름 바꿈) 표를 같이 고친다."""
    for param in screen_links.LINK_PARAMS:
        for place in (*param.makers, *param.readers):
            file, _, function = place.partition(":")
            text = (PROJECT_ROOT / file).read_text(encoding="utf-8")
            if function:
                assert re.search(rf"^def {re.escape(function)}\(", text, re.MULTILINE), place
        assert param.screen_id in {screen.screen_id for screen in screen_links.SCREENS}


def test_the_same_word_pairs_point_at_each_other() -> None:
    names = {param.name for param in screen_links.LINK_PARAMS}
    for param in screen_links.LINK_PARAMS:
        if param.same_as is not None:
            assert param.same_as in names, param
    assert {("process", "proc")} <= {
        (param.name, param.same_as) for param in screen_links.LINK_PARAMS
    }


def test_module_addresses_follow_the_registry_shape() -> None:
    address = screen_links.module_address("demo_tool", "first_page")

    assert address == module_registry.page_url_path("demo_tool", "first_page")
    matched = screen_links.MODULE_ADDRESS.fullmatch(address)
    assert matched is not None and matched.groups() == ("demo_tool", "first_page")
    assert screen_links.MODULE_ADDRESS.fullmatch("static_capa") is None


def test_the_router_file_is_the_generators_output() -> None:
    assert export.OUT_FILE.read_text(encoding="utf-8") == export.render(), (
        f"`{export.GENERATOR}` 를 돌려 함께 커밋합니다."
    )
    assert export.main(["--check"]) == 0


def test_fixed_values_match_the_app_constants() -> None:
    detail = _module_strings(PROJECT_ROOT / "src/capa_simulation/process_detail_state.py")
    space = _module_strings(
        PROJECT_ROOT / "src/capa_simulation/components/space_shortening_view.py"
    )
    fixed = {f"{param.screen_id}.{param.name}": param.values for param in screen_links.LINK_PARAMS}

    assert fixed["process_capa_detail.from"] == (
        detail["FROM_HOME"],
        detail["FROM_GAP"],
        detail["FROM_SHORTENING"],
    )
    assert fixed["space_status.layer"] == (space["LAYER_SHORT"],)


def test_the_improve_map_link_words_are_the_navigation_constants() -> None:
    """목록 → 개선 지도 다섯 낱말 · 개선 지도 가장자리 → 목록 네 낱말은 `navigation` 상수
    그대로이고, 짓고 읽는 곳은 화면 소스 한 파일이다."""
    params = screen_links.params_of("improve_map")

    assert [param.name for param in params] == [
        navigation.IMPROVE_FLOOR_PARAM,
        navigation.IMPROVE_CARD_PARAM,
        navigation.IMPROVE_FROM_PARAM,
        navigation.IMPROVE_TO_PARAM,
        navigation.IMPROVE_CATS_PARAM,
    ]
    for param in params:
        assert param.makers == param.readers == ("frontend/src/improve/link.ts",)
        assert param.source.startswith("src/capa_simulation/navigation.py:IMPROVE_")
    cards = screen_links.params_of("improve_cards")
    assert [param.name for param in cards] == [
        navigation.IMPROVE_FIND_PARAM,
        navigation.IMPROVE_FLOOR_PARAM,
        navigation.IMPROVE_FROM_PARAM,
        navigation.IMPROVE_TO_PARAM,
    ]
    for param in cards:
        assert param.makers == param.readers == ("frontend/src/improve/link.ts",)
        assert param.source.startswith("src/capa_simulation/navigation.py:IMPROVE_")
