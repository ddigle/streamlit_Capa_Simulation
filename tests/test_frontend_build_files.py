# Purpose: 새 화면 빈 틀의 판 고정 · 빌드 설정 · 라이선스 · 글꼴 사본 · 색 글자를 Node 없이 본다.

"""새 화면 빌드 검사(사전 작업 8 의 파이썬 몫).

Node 가 없는 자리(사내 관문)에서도 도는 그물이다 — 꾸러미 판이 정확히 고정됐는지, 결과물 폴더 ·
주소 접두가 설정 파일에 못박혔는지, 잠금 파일의 라이선스가 허용 목록 안인지, 지금 앱과 같아야 하는
값(브라우저 제목 · 테마 키 · 글꼴 파일)이 갈라지지 않았는지 본다. 결과물 지문 대조 · 타입 · 시험 ·
린트는 Node 가 있는 자리(개발 PC · 사외 CI)의 몫이다.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND = PROJECT_ROOT / "frontend"
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_frontend_licenses as licenses  # noqa: E402

from capa_simulation import settings  # noqa: E402

_EXACT = re.compile(r"^\d+\.\d+\.\d+$")
_COLOR_LITERAL = re.compile(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(")


def _package() -> dict[str, object]:
    return dict(json.loads((FRONTEND / "package.json").read_text(encoding="utf-8")))


def test_package_json_lives_only_in_the_frontend_folder() -> None:
    assert not (PROJECT_ROOT / "package.json").exists()
    assert not (PROJECT_ROOT / "package-lock.json").exists()
    assert (FRONTEND / "package-lock.json").is_file()


def test_every_package_version_is_pinned_exactly() -> None:
    package = _package()
    for field in ("dependencies", "devDependencies"):
        versions = package[field]
        assert isinstance(versions, dict) and versions, field
        loose = {name: spec for name, spec in versions.items() if not _EXACT.match(str(spec))}
        assert not loose, f"정확히 고정되지 않은 판({field}): {loose}"
    assert str(package["packageManager"]).startswith("npm@")
    engines = package["engines"]
    assert isinstance(engines, dict) and engines.get("node")
    npmrc = (FRONTEND / ".npmrc").read_text(encoding="utf-8").splitlines()
    assert "engine-strict=true" in npmrc and "save-exact=true" in npmrc
    assert _EXACT.match((FRONTEND / ".nvmrc").read_text(encoding="utf-8").strip())


def test_the_lock_file_matches_package_json() -> None:
    lock = json.loads((FRONTEND / "package-lock.json").read_text(encoding="utf-8"))
    package = _package()
    root = lock["packages"][""]
    for field in ("dependencies", "devDependencies"):
        assert root[field] == package[field], field
        for name, version in dict(package[field]).items():  # type: ignore[call-overload]
            assert lock["packages"][f"node_modules/{name}"]["version"] == version, name


def test_the_license_list_is_current_and_allowed() -> None:
    text = licenses.render()

    assert licenses.OUT_FILE.read_text(encoding="utf-8") == text, (
        f"`{licenses.GENERATOR}` 를 돌려 함께 커밋합니다."
    )
    assert licenses.refusals(json.loads(text)) == []
    assert licenses.main(["--check"]) == 0


@pytest.mark.parametrize(
    ("expression", "dev", "expected"),
    [
        ("MIT", False, True),
        ("MPL-2.0", False, False),
        ("MPL-2.0", True, True),
        ("(MIT OR GPL-3.0)", False, True),
        ("MIT AND GPL-3.0", False, False),
        ("SEE LICENSE IN LICENSE.md", True, False),
        ("", False, False),
    ],
)
def test_the_allow_list_reads_spdx_expressions(expression: str, dev: bool, expected: bool) -> None:
    permitted = licenses.DEV_ALLOWED if dev else licenses.RUNTIME_ALLOWED
    assert licenses.allowed(expression, permitted) is expected


def test_the_unlicense_is_taken_only_for_the_named_package() -> None:
    """Unlicense 는 robust-predicates(Altair 그림 엔진이 묶은 것) 하나에만 받는다 — 같은 라이선스의
    다른 꾸러미 · 다른 결과물 파일 줄이 새로 들어오면 멈춘다."""

    def listing(name: str, path: str) -> dict[str, Any]:
        return {
            "runtime": [{"name": name, "version": "1.0.0", "license": "Unlicense"}],
            "dev": [],
            "bundled_files": [{"path": path, "license": "ISC AND Unlicense"}],
        }

    delaunay = "frontend/node_modules/d3-delaunay/dist/d3-delaunay.mjs"
    assert licenses.refusals(listing("robust-predicates", delaunay)) == []
    assert len(licenses.refusals(listing("other-package", "frontend/node_modules/x/x.js"))) == 2
    assert "Unlicense" not in licenses.RUNTIME_ALLOWED


def test_build_settings_are_pinned_in_the_config_file() -> None:
    """접두 · 결과물 폴더를 명령 줄에서 바꾸면 결과물 지문이 바뀐다 — 설정 파일에 못박는다."""
    config = (FRONTEND / "vite.config.ts").read_text(encoding="utf-8")

    assert "base: '/'" in config
    assert "outDir: 'release'" in config
    assert "license: true" in config and "manifest: true" in config
    assert "sourcemap: false" in config
    ignored = (FRONTEND / ".gitignore").read_text(encoding="utf-8").splitlines()
    # 결과물(release/)은 커밋한다 — 사외에서 지어 배포 ZIP 에 싣는다(`test_frontend_release.py`).
    assert "node_modules/" in ignored and "release/" not in ignored


def test_the_browser_title_and_theme_key_match_the_current_app() -> None:
    page = (FRONTEND / "index.html").read_text(encoding="utf-8")
    toggle = PROJECT_ROOT / "src/capa_simulation/components/theme_toggle.py"
    constants = {
        node.targets[0].id: node.value.value
        for node in ast.parse(toggle.read_text(encoding="utf-8")).body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }

    assert f"<title>{settings.APP_NAME}</title>" in page
    assert f"getItem('{constants['THEME_APP_KEY']}')" in page
    assert "=== 'Dark'" in page


def test_the_document_language_is_the_current_app_document_language() -> None:
    # 글꼴 줄에 없는 글자(한글 · 「—」 · 「×」 · 숫자)를 브라우저가 문서 언어별 대체 글꼴로
    # 그리므로, 새 앱 문서 언어는 지금 앱
    # (Streamlit 이 싣는 index.html)의 언어와 같아야 칸 폭 · 줄 높이가 갈라지지 않는다.
    import streamlit

    def html_lang(text: str) -> str | None:
        head = re.search(r"<html\b[^>]*>", text)
        found = re.search(r'\blang="([^"]*)"', head.group(0)) if head else None
        return found.group(1) if found else None

    streamlit_page = Path(streamlit.__file__).parent / "static" / "index.html"
    current = streamlit_page.read_text(encoding="utf-8")
    page = (FRONTEND / "index.html").read_text(encoding="utf-8")

    assert html_lang(current) is not None
    assert html_lang(page) == html_lang(current)


# 지금 앱 부품 뿌리 가운데 문서와 다른 언어(lang="ko")를 다는 것 → 새 앱 짝 뿌리가 든 파일. Space
# 편집기(space_layout_editor
# editor.html)는 새 앱이 지금 html 을 그대로 받아 싣는다(/space/editor/assets).
_KO_ROOTS = {
    "page_tabs_assets/page_tabs.html": ("shell/PageTabs.tsx", 1),
    "equipment_master_grid_assets/grid.html": (
        "screens/available_equipment_status/Loader.tsx",
        1,
    ),
    "scenario_list_grid_assets/grid.html": ("screens/scenario_management/ListGrid.tsx", 1),
    # 공용 공정 판의 몸 — 공용 팝업 옛 겉 calc 가 단다.
    "process_field_assets/process_field.html": ("ui/kit/Dialog.tsx", 1),
    "date_panel_assets/date_panel.html": ("ui/stlike/DateRangeField.tsx", 1),
    "month_range_picker_assets/month_range.html": ("ui/stlike/MonthRangePicker.tsx", 1),
}
# 같은 지금 부품의 나머지 짝 뿌리(설비 마스터 표 · 오른쪽 칸, 리비전 머리, 제약 날짜 칸).
_KO_MORE = (
    "screens/available_equipment_status/MasterGrid.tsx",
    "screens/available_equipment_status/MasterSide.tsx",
    "screens/scenario_management/DetailPanel.tsx",
    "screens/constraint_simulation/widgets.tsx",
)


def test_component_roots_keep_the_current_component_language() -> None:
    components = PROJECT_ROOT / "src/capa_simulation/components"
    found = {
        path.relative_to(components).as_posix()
        for path in components.glob("*_assets/*.html")
        if re.search(r'^<[a-z]+\b[^>]*\blang="ko"', path.read_text(encoding="utf-8"))
    }
    found.discard("space_layout_editor_assets/editor.html")

    assert found == set(_KO_ROOTS)
    for _asset, (file, count) in _KO_ROOTS.items():
        source = (FRONTEND / "src" / file).read_text(encoding="utf-8")
        assert source.count('lang="ko"') + source.count("bodyLang: 'ko'") >= count
    for file in _KO_MORE:
        source = (FRONTEND / "src" / file).read_text(encoding="utf-8")
        assert 'lang="ko"' in source or "'ko'" in source


def test_the_font_copies_are_byte_identical_to_the_app_fonts() -> None:
    for name in ("archivo-700.woff2", "archivo-800.woff2", "OFL.txt"):
        copy = FRONTEND / "src" / "assets" / "fonts" / name
        original = PROJECT_ROOT / "static" / "fonts" / name
        assert copy.read_bytes() == original.read_bytes(), name


def test_the_body_font_copy_is_the_streamlit_package_file() -> None:
    """본문 글꼴(--st-font)은 지금 앱이 싣는 Streamlit 꾸러미의 Source Sans 파일과 같은 바이트다 —
    꾸러미를
    올려 파일이 바뀌면 사본도 같이 바꾼다(두 앱 글자 폭이 갈라지지 않게)."""
    import streamlit

    media = Path(streamlit.__file__).parent / "static" / "static" / "media"
    originals = sorted(media.glob("SourceSansVF-Upright.ttf.*.woff2"))
    assert len(originals) == 1, originals
    copy = FRONTEND / "src" / "assets" / "fonts" / "source-sans-vf-upright.woff2"
    assert copy.read_bytes() == originals[0].read_bytes()
    listed = {row["path"] for row in licenses.BUNDLED_FILES}
    assert "frontend/src/assets/fonts/source-sans-vf-upright.woff2" in listed


def test_hand_written_styles_use_tokens_not_color_literals() -> None:
    """손으로 쓴 CSS · TSX 에는 색 글자를 두지 않는다 — 색은 `tokens.css` 변수만(UI-ACC-01)."""
    hand_written = [
        path
        for path in sorted((FRONTEND / "src").rglob("*"))
        if path.suffix in {".css", ".ts", ".tsx"} and "gen" not in path.parts
    ]
    assert hand_written
    found = [
        f"{path.relative_to(FRONTEND).as_posix()}:{number}"
        for path in hand_written
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if _COLOR_LITERAL.search(line)
    ]

    assert not found, "색 글자 리터럴:\n" + "\n".join(found)


def test_every_non_code_asset_is_a_listed_bundled_file_or_its_notice() -> None:
    """결과물에 드는 꾸러미 밖 파일(글꼴 등)은 모두 라이선스 목록(`BUNDLED_FILES`)에 있고, 고지
    파일이 있으며, 빌드가 그 고지를 결과물 고지 파일에 붙인다 — 새 파일이 들어오면 그물이
    운다(D7)."""
    assets = licenses.ASSETS_DIR.relative_to(PROJECT_ROOT).as_posix() + "/"
    listed = {item["path"] for item in licenses.BUNDLED_FILES if item["path"].startswith(assets)}
    notices = {item["notice"] for item in licenses.BUNDLED_FILES}
    code = {".ts", ".tsx", ".css"}
    found = {
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in licenses.ASSETS_DIR.rglob("*")
        if path.is_file() and path.suffix not in code
    }
    assert found - notices == listed, "목록에 없는 결과물 파일 또는 없는 파일"
    for item in licenses.BUNDLED_FILES:
        assert (PROJECT_ROOT / item["notice"]).is_file(), item
        extra = licenses.BUNDLED_EXCEPTIONS.get(item["path"], frozenset())
        assert licenses.bundled_allowed(item["license"], extra), item
    # 자산 폴더 밖 줄은 꾸러미 한 파일 안에 묶인 꾸러미다 — 그 꾸러미가 잠금 파일에 있어야 한다.
    lock = json.loads((FRONTEND / "package-lock.json").read_text(encoding="utf-8"))
    for item in licenses.BUNDLED_FILES:
        if item["path"].startswith(assets):
            continue
        package = item["path"].removeprefix("frontend/").split("/")[1]
        assert f"node_modules/{package}" in lock["packages"], item
    assert not licenses.bundled_allowed("MIT AND GPL-3.0")
    assert licenses.bundled_allowed("MIT AND BSD-3-Clause")
    config = (PROJECT_ROOT / "frontend" / "vite.config.ts").read_text(encoding="utf-8")
    assert "capa-bundled-notices" in config and "bundled_files" in config
    built = PROJECT_ROOT / "frontend" / "release" / ".vite" / "license.md"
    if built.is_file():
        text = built.read_text(encoding="utf-8")
        for item in licenses.BUNDLED_FILES:
            assert f"파일: {item['path']}" in text, item["path"]
