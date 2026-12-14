# Purpose: 새 화면 결과물이 지문 목록 · 반입 정책에 맞는지 Node 없이 보고 지문 목록을 다시 쓴다.

"""새 화면 결과물 검사(Node 없음 — 사외 · 사내 관문 모두에서 돈다).

결과물(`frontend/release/`)은 사외에서만 짓고(Node) 커밋해 배포 ZIP 에 싣는다. 사내에는 Node 가
없으므로 「받은 결과물이 커밋된 대로인가 · 정책에 맞는가」 를 파이썬이 본다.

1. 지문 목록(`frontend/release.sha256` — 파일마다 sha256, 이름 차례, LF)이 디스크와 같다 — 빠짐 ·
   남음 · 다름이 없다. 빌드 감싸개가 아니라 이 스크립트가 쓴다(`--write`).
2. 입구 문서(`index.html` 과 곁의 `*.html` — 커뮤니티 게임 문서 등)가 가리키는 결과물 파일과 이름표
   (`.vite/manifest.json`)의 파일 · 입구 문서가 모두 있다.
3. 바깥에서 **받아 오는** 주소가 없다 — 입구 문서의 `src` · `href`, CSS 의 `url()` ·
   `@import`, JS 의 `import` 가 `http(s)://` · `//` 로 시작하지 않는다. 사내 PC 는 바깥에 못
   나간다. JS 글 전체를 훑지는 않는다(이름공간 · 오류 설명 주소가 많다 — 받아 오는 주소가 아니다).
4. 소스 지도(`.map` · `sourceMappingURL`)가 없다.
5. 꾸러미 라이선스가 허용 목록 안이다(`export_frontend_licenses` — 잠금 파일만 읽는다).
6. 고정한 접두(`base: '/'`)대로 지어졌다 — 입구 문서마다 스크립트 주소가 `/assets/` 로 시작한다.

결과물이 없으면(지문 목록도 없음) 볼 것이 없다 — 지금 앱만 싣는 판(main)은 그대로 지난다. 지문
목록만 있고 결과물이 없거나 그 반대면 실패다.

    .venv/bin/python scripts/check_frontend_release.py          # 검사(실패면 종료 1)
    .venv/bin/python scripts/check_frontend_release.py --write  # 빌드 뒤 지문 목록을 다시 쓴다
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import export_frontend_licenses as licenses  # noqa: E402

RELEASE_NAME: Final = "frontend/release"
LISTING_NAME: Final = "frontend/release.sha256"
ASSET_PREFIX: Final = "/assets/"
# 받아 오는 바깥 주소의 머리.
_EXTERNAL: Final = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:)?//")
_HTML_REFERENCE: Final = re.compile(r"""\b(?:src|href)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_CSS_URL: Final = re.compile(r"""url\(\s*["']?([^"')\s]+)["']?\s*\)""", re.IGNORECASE)
_CSS_IMPORT: Final = re.compile(r"""@import\s+(?:url\()?\s*["']([^"']+)["']""", re.IGNORECASE)
_JS_IMPORT: Final = re.compile(
    r"""(?:\bimport\s*\(\s*|\bimport\s+[^;'"]*?from\s*|\bimport\s*)["'](https?:)?//"""
)
_SOURCE_MAP: Final = re.compile(r"[#@]\s*sourceMappingURL=")
_SCRIPT_SRC: Final = re.compile(r"""<script\b[^>]*\bsrc\s*=\s*["']([^"']+)["']""", re.IGNORECASE)


def release_files(root: Path) -> list[str]:
    """결과물 폴더의 파일(폴더 기준 상대 경로 · `/` · 이름 차례)."""
    folder = root / RELEASE_NAME
    if not folder.is_dir():
        return []
    return sorted(
        path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def render_listing(root: Path) -> str:
    """지문 목록 글 — `sha256sum` 꼴(`<sha256>  <경로>`), 이름 차례, LF."""
    folder = root / RELEASE_NAME
    lines = [f"{_sha256(folder / name)}  {name}" for name in release_files(root)]
    return "".join(f"{line}\n" for line in lines)


def read_listing(text: str) -> dict[str, str]:
    """지문 목록 → 경로: sha256. 꼴이 어긋난 줄은 `ValueError`."""
    found: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        digest, separator, name = line.partition("  ")
        if not separator or not re.fullmatch(r"[0-9a-f]{64}", digest) or not name:
            raise ValueError(f"{LISTING_NAME} {number}번째 줄의 꼴이 어긋남")
        found[name] = digest
    return found


def listing_problems(root: Path) -> list[str]:
    """지문 목록 = 디스크(1). 둘 다 없으면 볼 것이 없다."""
    listing = root / LISTING_NAME
    files = release_files(root)
    if not listing.is_file():
        return [f"{LISTING_NAME} 이 없는데 결과물이 있음"] if files else []
    try:
        expected = read_listing(listing.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [str(error)]
    folder = root / RELEASE_NAME
    problems = [f"빠짐 {name}" for name in sorted(set(expected) - set(files))]
    problems += [f"남음 {name}" for name in files if name not in expected]
    problems += [
        f"다름 {name}"
        for name in files
        if name in expected and _sha256(folder / name) != expected[name]
    ]
    return problems


def entry_pages(root: Path) -> list[str]:
    """결과물 맨 위의 입구 문서 — `index.html` 이 먼저, 나머지는 이름 차례."""
    folder = root / RELEASE_NAME
    pages = sorted(path.name for path in folder.glob("*.html") if path.is_file())
    return sorted(pages, key=lambda name: (name != "index.html", name))


def _page_problems(folder: Path, page_name: str) -> list[str]:
    """입구 문서 하나의 정책(2 · 3 · 6) — 바깥 주소 · 가리키는 파일 · 스크립트 접두."""
    problems: list[str] = []
    page = (folder / page_name).read_text(encoding="utf-8")
    for reference in _HTML_REFERENCE.findall(page):
        if _EXTERNAL.match(reference):
            problems.append(f"입구 문서 {page_name}: 바깥 주소를 가리킴 {reference}")
        elif reference.startswith(ASSET_PREFIX) and not (folder / reference.lstrip("/")).is_file():
            problems.append(f"입구 문서 {page_name}: 가리키는 파일이 없음 {reference}")
    scripts = _SCRIPT_SRC.findall(page)
    if not scripts or not all(src.startswith(ASSET_PREFIX) for src in scripts):
        problems.append(
            f"입구 문서 {page_name}: 스크립트 주소가 접두 {ASSET_PREFIX} 가 아님 {scripts}"
        )
    return problems


def policy_problems(root: Path) -> list[str]:
    """정책(2 ~ 6) — 결과물이 없으면 빈 목록."""
    folder = root / RELEASE_NAME
    files = release_files(root)
    if not files:
        return []
    if not (folder / "index.html").is_file():
        return ["index.html 이 없음"]
    problems: list[str] = []
    for page_name in entry_pages(root):
        problems += _page_problems(folder, page_name)
    manifest = folder / ".vite" / "manifest.json"
    if manifest.is_file():
        entries = json.loads(manifest.read_text(encoding="utf-8"))
        for key, entry in entries.items():
            for name in [entry.get("file"), *entry.get("css", []), *entry.get("assets", [])]:
                if name and not (folder / name).is_file():
                    problems.append(f"이름표가 가리키는 파일이 없음 {name}")
            if entry.get("isEntry") and key.endswith(".html") and not (folder / key).is_file():
                problems.append(f"이름표의 입구 문서가 없음 {key}")
    for name in files:
        path = folder / name
        if name.endswith(".map"):
            problems.append(f"소스 지도 {name}")
            continue
        if path.suffix not in (".css", ".js", ".mjs"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if _SOURCE_MAP.search(text):
            problems.append(f"소스 지도 주석 {name}")
        if path.suffix == ".css":
            for reference in [*_CSS_URL.findall(text), *_CSS_IMPORT.findall(text)]:
                if _EXTERNAL.match(reference):
                    problems.append(f"CSS 가 바깥 주소를 가리킴 {name} {reference}")
        elif _JS_IMPORT.search(text):
            problems.append(f"JS 가 바깥 주소에서 모듈을 받아 옴 {name}")
    listing = json.loads(licenses.render())
    problems += [f"허용 목록 밖 라이선스 {line}" for line in licenses.refusals(listing)]
    return problems


def problems(root: Path = PROJECT_ROOT) -> list[str]:
    """결과물 검사 전부(1 ~ 6) — 빈 목록이면 통과. 결과물도 지문 목록도 없으면 빈 목록."""
    return [*listing_problems(root), *policy_problems(root)]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="새 화면 결과물을 Node 없이 검사한다.")
    parser.add_argument("--write", action="store_true", help="지문 목록을 디스크대로 다시 쓴다")
    args = parser.parse_args(argv)
    if args.write:
        target = PROJECT_ROOT / LISTING_NAME
        target.write_text(render_listing(PROJECT_ROOT), encoding="utf-8", newline="\n")
        print(f"{LISTING_NAME} ({len(release_files(PROJECT_ROOT))}파일)")
    found = problems(PROJECT_ROOT)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
