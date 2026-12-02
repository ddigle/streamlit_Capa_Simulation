# Purpose: Python·PowerShell · 새 화면 TS 파일의 Purpose 헤더와 SQL 마이그레이션 카탈로그 등록을
# 검증한다.

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRECTORIES = ("app_pages", "scripts", "src", "tests")
HEADER_SUFFIXES = {".py", ".ps1"}
PURPOSE_PREFIX = "# Purpose: "
MIGRATION_CATALOG = PROJECT_ROOT / "docs" / "migration_catalog.md"
# 새 화면 소스(L16) — `frontend/src` 의 `.ts` · `.tsx` 는 `//` 로 쓴다. 결과물 · `node_modules` 는
# 이 폴더 밖이다.
FRONTEND_SOURCE = PROJECT_ROOT / "frontend" / "src"
FRONTEND_SUFFIXES = {".ts", ".tsx"}
FRONTEND_PURPOSE_PREFIX = "// Purpose: "
# 생성물은 Purpose 대신 생성기 머리로 갈음한다 — 짓는 스크립트가 있어야 한다(손으로 단 표지가
# 아니다).
GENERATED_HEADER = re.compile(r"^// 생성물 — 손대지 않음 · 짓는 곳 (scripts/[\w./-]+\.py)\b")


def _source_files() -> list[Path]:
    # 루트의 파이썬 파일 전부(`app.py` · 운영 진입점 `capa_server.py`).
    files = sorted(PROJECT_ROOT.glob("*.py"))
    for directory in SOURCE_DIRECTORIES:
        files.extend(
            path
            for path in (PROJECT_ROOT / directory).rglob("*")
            if path.is_file() and path.suffix.lower() in HEADER_SUFFIXES
        )
    return sorted(set(files))


def _relative_posix(path: Path) -> str:
    return path.relative_to(PROJECT_ROOT).as_posix()


def test_all_source_files_declare_a_purpose() -> None:
    errors: list[str] = []
    for path in _source_files():
        header = path.read_text(encoding="utf-8-sig").splitlines()[:1]
        relative_path = path.relative_to(PROJECT_ROOT)
        if not header:
            errors.append(f"{relative_path}: 파일이 비어 있어 Purpose 헤더가 없습니다.")
            continue
        if not header[0].startswith(PURPOSE_PREFIX) or not header[0][len(PURPOSE_PREFIX) :].strip():
            errors.append(f"{relative_path}:1: {PURPOSE_PREFIX.strip()} 항목이 없습니다.")

    assert not errors, "\n" + "\n".join(errors)


def _frontend_files() -> list[Path]:
    return sorted(
        path
        for path in FRONTEND_SOURCE.rglob("*")
        if path.is_file() and path.suffix in FRONTEND_SUFFIXES and "node_modules" not in path.parts
    )


def test_all_frontend_sources_declare_a_purpose() -> None:
    """새 화면 `.ts` · `.tsx` 도 첫 줄 `// Purpose: <한 문장>` 이다(L16). 생성물은 생성기 머리로
    갈음한다."""
    files = _frontend_files()
    assert files, "frontend/src 에 TS 파일이 없다 — 훑는 자리가 바뀌었는가"
    errors: list[str] = []
    for path in files:
        header = path.read_text(encoding="utf-8-sig").splitlines()[:1]
        relative_path = path.relative_to(PROJECT_ROOT)
        first = header[0] if header else ""
        generated = GENERATED_HEADER.match(first)
        if generated:
            if not (PROJECT_ROOT / generated.group(1)).is_file():
                errors.append(
                    f"{relative_path}:1: 생성물 머리의 생성기가 없습니다({generated.group(1)})."
                )
            continue
        body = first[len(FRONTEND_PURPOSE_PREFIX) :].strip()
        if not first.startswith(FRONTEND_PURPOSE_PREFIX) or not body:
            errors.append(f"{relative_path}:1: {FRONTEND_PURPOSE_PREFIX.strip()} 항목이 없습니다.")

    assert not errors, "\n" + "\n".join(errors)


def test_all_immutable_sql_migrations_are_documented_without_modification() -> None:
    catalog = MIGRATION_CATALOG.read_text(encoding="utf-8")
    migrations = sorted((PROJECT_ROOT / "src" / "capa_simulation" / "persistence").rglob("*.sql"))

    missing = [
        _relative_posix(path) for path in migrations if f"`{_relative_posix(path)}`" not in catalog
    ]

    assert not missing, "SQL 마이그레이션 카탈로그 누락:\n" + "\n".join(missing)
