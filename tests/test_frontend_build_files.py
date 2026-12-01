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


def test_build_settings_are_pinned_in_the_config_file() -> None:
    """접두 · 결과물 폴더를 명령 줄에서 바꾸면 결과물 지문이 바뀐다 — 설정 파일에 못박는다."""
    config = (FRONTEND / "vite.config.ts").read_text(encoding="utf-8")

    assert "base: '/'" in config
    assert "outDir: 'release'" in config
    assert "license: true" in config and "manifest: true" in config
    assert "sourcemap: false" in config
    ignored = (FRONTEND / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "node_modules/" in ignored and "release/" in ignored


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


def test_the_font_copies_are_byte_identical_to_the_app_fonts() -> None:
    for name in ("archivo-700.woff2", "archivo-800.woff2", "OFL.txt"):
        copy = FRONTEND / "src" / "assets" / "fonts" / name
        original = PROJECT_ROOT / "static" / "fonts" / name
        assert copy.read_bytes() == original.read_bytes(), name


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
