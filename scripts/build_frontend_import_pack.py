# Purpose: 새 화면 결과물의 반입 꾸러미(CycloneDX 꾸러미 목록 · 사람이 읽는 표)를
# 커밋한 파일로 짓고 라이선스 빨간 줄을 본다.

"""새 화면 반입 꾸러미(결정 기록 「운영·배포」 2026-12-09 — 반입 「됨」 은 사용자 결정).

그 결정의 조건 하나가 「배포마다 꾸러미 목록(CycloneDX SBOM) · 사람이 읽는 표 · 라이선스
전문을 그 판과 함께 저장소에 남긴다」 이다. 이 스크립트가 앞의 둘을
`docs/react/import_pack/` 에 짓는다. 라이선스 전문은 빌드가 결과물과 함께 내는 고지 파일
`frontend/release/.vite/license.md` 다(커밋 · 배포 ZIP 에 실림 — 꾸러미에는 sha256 만). 그 고지에
짧은 고지(라이선스 이름 · 저작자)만 든 꾸러미 — 다른 꾸러미 한 파일 안에 묶인 것 — 의 전문은
원본 npm 꾸러미의 라이선스 파일을 바이트 그대로 `docs/react/import_pack/licenses/` 에 옮겨
커밋한다(손으로 받음 — 이 스크립트는 그 파일을 짓지도 지우지도 않고 `INNER` 에 쥔 sha256 으로
본다). 원본에 라이선스 파일이 없는 꾸러미는 원본이 적은 고지(README 의 라이선스 절 따위)를 그대로
옮기고, 표 · `--check` 는 그것을 전문이라 부르지 않고 「원본 고지 그대로(전문 파일 없음 —
<라이선스>)」 라 부른다(`LicenseText.full`).

**사외 전용 — 사내에서 돌려 쓰지 않는다.** 결과물은 사외에서만 짓고(Node) 이 꾸러미도 그
뒤 사외에서 다시 지어 함께 커밋한다. `--check` 는 커밋한 파일만 읽고(Node ·
`node_modules` 없음) 쓰지 않으므로 사내 관문(pytest)에서도 돈다.

원천(모두 커밋한 파일):

- `frontend/package-lock.json` · `package.json` — 판 · 받은 주소 · SHA-512 무결성 값 ·
  SPDX 라이선스 · 들이는 관계. 꾸러미 목록의 칸은 `npm sbom --package-lock-only` 와
  같다(purl · 받은 주소 · 해시 · 라이선스) — Node 없이 같은 값을 낸다.
- `frontend/release/.vite/license.md` — 빌드(Vite `build.license`)가 결과물에 실제로 묶은
  npm 꾸러미와 그 전문, 끝에 한 파일 안에 묶인 꾸러미 · 글꼴 고지
  (`vite.config.ts` 의 capa-bundled-notices).
- `frontend/release.sha256` — 결과물 지문 목록(`check_frontend_release` 가 씀).
- 허용 목록과 꾸러미 밖 결과물 파일(`BUNDLED_FILES`)의 주인은 `export_frontend_licenses`
  다 — 이 스크립트는 그것을 부른다(같은 표를 두 벌 두지 않는다).

빨간 줄(GPL 계열 · 상용 제한 — 있으면 쓰지 않고 종료 1):

1. 잠금 파일 · 꾸러미 밖 결과물 파일의 라이선스가 허용 목록 안이다(`refusals`).
2. 결과물 고지 파일이 적은 꾸러미가 잠금 파일에 같은 판 · 라이선스의 런타임 항목이다.
3. 결과물 JS · CSS · HTML 에 GPL 계열 · 상용 제한 낱말이 없다(고지는 1 · 2 가 본다).
4. 한 파일 안에 묶인 꾸러미 표(`INNER`)가 `BUNDLED_FILES` 의 그 줄과 맞는다.
5. 묶은 꾸러미의 잠금 파일 판이 안에 든 꾸러미 판을 찾은 판(`InnerFile.host_version`)과 같고,
   `licenses/` 의 원본 글 파일(전문 · 원본 고지 그대로)이 모두 있고 sha256 이 `INNER` 에 쥔 값과
   같다(빠짐 · 바뀜).

잠금 파일 · 결과물이 바뀌면 꾸러미가 낡아 `--check` 가 실패한다(일련번호 · 머리에 두
지문). 공개 취약점 검사(`npm audit`)는 Node 몫이라 사외 CI `frontend` 작업에서 돈다(막지
않음 — 결과는 기록).

    .venv/bin/python scripts/build_frontend_import_pack.py          # 짓는다(사외)
    .venv/bin/python scripts/build_frontend_import_pack.py --check  # 낡음 · 빨간 줄이면 1
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
import uuid
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import export_frontend_licenses as licenses  # noqa: E402

GENERATOR: Final = "scripts/build_frontend_import_pack.py"
PACK_DIR: Final = "docs/react/import_pack"
SBOM_NAME: Final = f"{PACK_DIR}/sbom.cdx.json"
TABLE_NAME: Final = f"{PACK_DIR}/packages.md"
# 짧은 고지만 든 꾸러미의 원본 라이선스 파일 자리(`LicenseText.file` 은 `PACK_DIR` 아래 상대 경로).
LICENSE_DIR: Final = f"{PACK_DIR}/licenses"
LOCK_NAME: Final = "frontend/package-lock.json"
PACKAGE_NAME: Final = "frontend/package.json"
NVMRC_NAME: Final = "frontend/.nvmrc"
RELEASE_NAME: Final = "frontend/release"
LISTING_NAME: Final = "frontend/release.sha256"
NOTICE_NAME: Final = "frontend/release/.vite/license.md"
ROOT_REF: Final = "capa-simulation-frontend"

# 결과물 고지 파일의 꾸러미 머리(Vite build.license 꼴)와 그 뒤 꾸러미 밖 고지 절의 머리.
_PACKAGE_HEAD: Final = re.compile(r"^## (\S+) - (\S+) \((.*)\)$")
_OTHER_SECTION: Final = "# 꾸러미가 아닌 결과물 파일"
# GPL 계열 · 상용 제한 낱말. 결과물 JS · CSS · HTML 만 훑는다 — 고지 파일에는 Unlicense
# 전문의 「commercial or non-commercial」 처럼 허용하는 글이 든다.
RED_WORDS: Final = re.compile(
    r"\b(?:A|L)?GPL(?:-\d(?:\.\d)?)?\b"
    r"|GNU (?:Lesser |Library |Affero )?General Public License"
    r"|\bSSPL\b|Server Side Public License|Commons Clause|\bBUSL\b|Business Source License"
    r"|SEE LICENSE IN|\bUNLICENSED\b|\bnon-commercial\b|\bproprietary\b"
)
_SCANNED_SUFFIXES: Final = (".js", ".mjs", ".css", ".html")

# 직접 고른 꾸러미의 쓰임(표 A 의 설명 칸).
USE: Final[Mapping[str, str]] = {
    "react": "화면 틀(React)",
    "react-dom": "화면 틀(React 를 브라우저에 그림)",
    "scheduler": "React 의 작업 차례(react-dom 이 들임)",
    "@tanstack/react-query": "서버 창구 응답 받기 · 잠깐 기억",
    "@tanstack/query-core": "위 꾸러미의 바탕",
    "zustand": "화면 상태(고른 값 · 열린 탭) 기억",
    "plotly.js-dist-min": "그림(지금 앱 plotly 그림과 같은 엔진)",
    "vega": "그림(지금 앱 Altair 그림과 같은 엔진)",
    "vega-lite": "그림(Altair 그림 명세 → vega)",
    "vega-embed": "그림(vega 그림을 화면에 붙임)",
}


@dataclass(frozen=True)
class LicenseText:
    """짧은 고지만 든 꾸러미의 원본 라이선스 글 — 원본 npm 꾸러미 안 파일을 바이트 그대로 옮긴 것.
    `file` 은 `PACK_DIR` 아래 상대 경로, `origin` 은 받은 꾸러미와 그 안 파일, `basis` 는 판 근거
    (판이 정확히 안 맞으면 그 사실도 여기 적는다). 같은 파일을 두 판이 함께 쓸 수 있다. `full` 이
    거짓이면 원본에 라이선스 파일이 없어 원본이 적은 고지를 그대로 옮긴 것이다 — 전문이 아니다
    (`text_kind`)."""

    file: str
    sha256: str
    origin: str
    basis: str
    full: bool = True


@dataclass(frozen=True)
class InnerItem:
    """한 파일 안에 묶인 꾸러미 하나. `from_lock` 이면 잠금 파일의 같은 이름 꾸러미 판을 쓰고,
    판이 없으면 판 표기 없음이다. `full_text` 는 고지 파일에 전문이 있는가, `text` 는 고지에
    짧은 고지만 들 때 이 꾸러미 폴더에 둔 원본 라이선스 파일이다."""

    name: str
    license: str
    version: str | None = None
    from_lock: bool = False
    full_text: bool = False
    text: LicenseText | None = None


@dataclass(frozen=True)
class InnerFile:
    """`host_version` 은 안에 든 꾸러미 판 · 전문을 찾은 묶은 꾸러미 판 — 잠금 파일 판이 이와
    다르면 빨간 줄이다(묶은 꾸러미를 올리면 안의 판 · 전문을 다시 찾는다)."""

    items: tuple[InnerItem, ...]
    version_note: str
    host_version: str | None = None


_NPM: Final = "https://registry.npmjs.org"
# plotly.min.js 안 꾸러미 판의 근거 — plotly.js 원본 저장소 태그의 잠금 파일 둘. stackgl 쪽은
# 저장소에 커밋된 미리 묶은 파일(stackgl_modules/index.js)의 잠금 파일이다.
_PLOTLY_TAG: Final = "plotly.js v3.7.0 태그"
_PLOTLY_LOCK: Final = f"{_PLOTLY_TAG} package-lock.json"
_STACKGL_LOCK: Final = f"{_PLOTLY_TAG} stackgl_modules/package-lock.json"
_BUFFER_SHA: Final = "06bafa45fdad2579ba0e43b0c9b2c6290287c99c4203c300254a462b38a307f6"


def _npm_origin(name: str, version: str, member: str = "package/LICENSE") -> str:
    return f"{_NPM}/{name}/-/{name}-{version}.tgz 의 {member}"


# 한 파일 안에 묶여 잠금 파일 · Vite 목록에 안 보이는 꾸러미. 열쇠는 `BUNDLED_FILES` 의
# `path`(라이선스 · 고지 파일은 그 줄이 주인 — 여기와 맞는지는 빨간 줄 4 가 본다).
INNER: Final[Mapping[str, InnerFile]] = {
    "frontend/node_modules/plotly.js-dist-min/plotly.min.js": InnerFile(
        items=(
            InnerItem(
                "buffer",
                "MIT",
                version="5.7.1",
                text=LicenseText(
                    "licenses/buffer.txt",
                    _BUFFER_SHA,
                    _npm_origin("buffer", "5.7.1"),
                    f"{_STACKGL_LOCK} — 미리 묶은 stackgl 파일 안 사본. 그 사본은 babel 로"
                    " 바뀌어 코드 대조는 5.x 까지만 맞음(6.x 의 BigInt 읽기 없음). 6.0.3 과"
                    " LICENSE 바이트 같음",
                ),
            ),
            InnerItem(
                "buffer",
                "MIT",
                version="6.0.3",
                text=LicenseText(
                    "licenses/buffer.txt",
                    _BUFFER_SHA,
                    _npm_origin("buffer", "6.0.3"),
                    f"{_PLOTLY_LOCK}(개발 항목 — 빌드가 브라우저용으로 묶음). plotly.min.js 에"
                    " 6.x 의 readBigUInt64LE 가 있음",
                ),
            ),
            InnerItem("ieee754", "BSD-3-Clause", version="1.2.1", full_text=True),
            InnerItem(
                "is-buffer",
                "MIT",
                version="1.1.6",
                text=LicenseText(
                    "licenses/is-buffer.txt",
                    "c7cc929b57080f4b9d0c6cf57669f0463fc5b39906344dfc8d3bc43426b30eac",
                    _npm_origin("is-buffer", "1.1.6"),
                    f"{_STACKGL_LOCK} — 묶인 코드가 그 판 index.js 와 같음",
                ),
            ),
            InnerItem(
                "pad-left",
                "MIT",
                version="1.0.2",
                text=LicenseText(
                    "licenses/pad-left.txt",
                    "daca23d50b0f54d36d6da1b16c82dfea6461e2ae20de0e869957e44cc6d34781",
                    _npm_origin("pad-left", "1.0.2"),
                    f"{_STACKGL_LOCK} — 묶인 코드가 그 판 index.js 와 같음",
                ),
            ),
            InnerItem(
                "repeat-string",
                "MIT",
                version="1.6.1",
                text=LicenseText(
                    "licenses/repeat-string.txt",
                    "3672fb6ef1c214578dfee689643516c2685f61ab08d130517ca8ea24f383a840",
                    _npm_origin("repeat-string", "1.6.1"),
                    f"{_STACKGL_LOCK} — 묶인 코드가 그 판 index.js 와 같음(LICENSE 의 해는"
                    " 2014-2016, 묶인 법적 주석은 2014-2015 — 원본 그대로)",
                ),
            ),
            InnerItem(
                "native-promise-only",
                "MIT",
                version="0.8.1",
                text=LicenseText(
                    "licenses/native-promise-only.txt",
                    "9bb0e52c0c21ea627e2b52942855783cb41203b9008ca99069b1f9e0bdb675cf",
                    _npm_origin(
                        "native-promise-only", "0.8.1", "package/README.md 끝 절 「## License」"
                    ),
                    f"법적 주석 v0.8.1 · {_PLOTLY_LOCK} 같음. 꾸러미 · 원본 저장소에 LICENSE 파일이"
                    " 없어 README 의 License 절(MIT · getify.mit-license.org)을 그대로 옮김 — MIT"
                    " 전문 아님",
                    full=False,
                ),
            ),
            InnerItem(
                "polybooljs",
                "MIT",
                version="1.2.2",
                text=LicenseText(
                    "licenses/polybooljs.txt",
                    "6a3969e97bc3b992c17bfdcd6fcabd9b5688650cc0078235d512c014e86b716e",
                    _npm_origin("polybooljs", "1.2.2"),
                    _PLOTLY_LOCK,
                ),
            ),
            InnerItem(
                "safe-buffer",
                "MIT",
                version="5.2.1",
                text=LicenseText(
                    "licenses/safe-buffer.txt",
                    "c7cc929b57080f4b9d0c6cf57669f0463fc5b39906344dfc8d3bc43426b30eac",
                    _npm_origin("safe-buffer", "5.2.1"),
                    f"{_PLOTLY_LOCK} — 법적 주석 머리(「safe-buffer. MIT License.」)는 5.2.x 에만"
                    " 있음. 같은 잠금 파일의 겹친 판 5.1.2 도 주석 없이 함께 들었을 수 있음(LICENSE"
                    " 바이트 같음)",
                ),
            ),
            InnerItem(
                "assert",
                "MIT",
                version="2.1.0",
                text=LicenseText(
                    "licenses/assert.txt",
                    "6239c6144c31e58cf925c34483606969c555574d64ffa96518ab5d7f45c75d43",
                    _npm_origin("assert", "2.1.0"),
                    f"{_PLOTLY_LOCK}(개발 항목 — 빌드가 브라우저용으로 묶음) · stackgl 잠금 파일도"
                    " 같은 판",
                ),
            ),
            InnerItem(
                "object-assign",
                "MIT",
                version="4.1.1",
                text=LicenseText(
                    "licenses/object-assign.txt",
                    "6fb9754611c20f6649f68805e8c990e83261f29316e29de9e6cedae607b8634c",
                    _npm_origin("object-assign", "4.1.1", "package/license"),
                    _PLOTLY_LOCK,
                ),
            ),
            InnerItem("maplibre-gl", "BSD-3-Clause", version="4.7.1", full_text=True),
        ),
        version_note=(
            f"판은 {_PLOTLY_TAG}의 잠금 파일 둘(package-lock.json · stackgl_modules/"
            "package-lock.json)에서 찾음(묶은 파일 안 법적 주석에 판이 적힌 것은"
            " native-promise-only · maplibre-gl 뿐) — 원본 글 파일이 있는 꾸러미의 판 근거는 B-1"
        ),
        host_version="3.7.0",
    ),
    "frontend/node_modules/vega-embed/build/embed.js": InnerFile(
        items=(
            InnerItem("fast-json-patch", "MIT", from_lock=True, full_text=True),
            InnerItem("semver", "ISC", from_lock=True, full_text=True),
        ),
        version_note="판은 잠금 파일의 같은 이름 꾸러미 판(묶은 파일 안에는 판 표기 없음)",
    ),
    "frontend/node_modules/d3-delaunay/dist/d3-delaunay.mjs": InnerFile(
        items=(
            InnerItem("delaunator", "ISC", from_lock=True, full_text=True),
            InnerItem("robust-predicates", "Unlicense", from_lock=True, full_text=True),
        ),
        version_note="판은 잠금 파일의 같은 이름 꾸러미 판(묶은 파일 안에는 판 표기 없음)",
    ),
}


@dataclass(frozen=True)
class Bundled:
    """결과물 고지 파일이 적은 npm 꾸러미 하나."""

    name: str
    version: str
    license: str
    has_text: bool


@dataclass
class Facts:
    """원천에서 읽은 값 — 산출 둘과 빨간 줄이 함께 쓴다."""

    lock: dict[str, dict[str, Any]]
    lock_sha: str
    package: dict[str, Any]
    node_version: str
    bundled: list[Bundled]
    keys: dict[tuple[str, str], str]
    release: dict[str, str]
    listing_sha: str
    notice_sha: str
    parents: dict[str, list[str]]


def _name(key: str) -> str:
    return key.rsplit("node_modules/", 1)[-1]


def _resolve(lock: Mapping[str, Any], frm: str, dep: str) -> str | None:
    """Node 의 꾸러미 찾기 차례 — 들이는 자리에서 위로 올라가며 `node_modules/<dep>` 를 찾는다."""
    place = frm
    while True:
        candidate = f"{place}/node_modules/{dep}" if place else f"node_modules/{dep}"
        if candidate in lock:
            return candidate
        if not place:
            return None
        place = place.rsplit("/node_modules/", 1)[0] if "/node_modules/" in place else ""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bundled(text: str) -> list[Bundled]:
    """결과물 고지 파일의 npm 꾸러미 절(이름 · 판 · 라이선스 · 전문이 있나)."""
    found: list[Bundled] = []
    head: tuple[str, str, str] | None = None
    body: list[str] = []
    for line in [*text.splitlines(), _OTHER_SECTION]:
        matched = _PACKAGE_HEAD.match(line.strip())
        if matched or line.startswith(_OTHER_SECTION):
            if head is not None:
                found.append(Bundled(*head, has_text=any(part.strip() for part in body)))
            if not matched:
                break
            head = (matched.group(1), matched.group(2), matched.group(3))
            body = []
        elif head is not None:
            body.append(line)
    return found


def read_facts(root: Path) -> Facts:
    lock_bytes = (root / LOCK_NAME).read_bytes()
    lock_document = json.loads(lock_bytes)
    if lock_document.get("lockfileVersion") != 3:
        raise ValueError("package-lock.json 이 v3 이 아닙니다")
    lock: dict[str, dict[str, Any]] = lock_document["packages"]
    notice = (root / NOTICE_NAME).read_bytes()
    bundled = read_bundled(notice.decode("utf-8"))
    keys: dict[tuple[str, str], str] = {}
    for item in bundled:
        matches = sorted(
            key
            for key, entry in lock.items()
            if key and _name(key) == item.name and entry.get("version") == item.version
        )
        if matches:
            keys[(item.name, item.version)] = matches[0]
    listing = (root / LISTING_NAME).read_text(encoding="utf-8")
    release: dict[str, str] = {}
    for line in listing.splitlines():
        digest, _, name = line.partition("  ")
        release[name] = digest
    parents: dict[str, list[str]] = defaultdict(list)
    for key, entry in lock.items():
        names = [*(entry.get("dependencies") or {}), *(entry.get("optionalDependencies") or {})]
        for dep in names:
            target = _resolve(lock, key, dep)
            if target:
                parents[target].append(key)
    return Facts(
        lock=lock,
        lock_sha=_sha256(lock_bytes),
        package=json.loads((root / PACKAGE_NAME).read_text(encoding="utf-8")),
        node_version=(root / NVMRC_NAME).read_text(encoding="utf-8").strip(),
        bundled=bundled,
        keys=keys,
        release=release,
        listing_sha=_sha256(listing.encode("utf-8")),
        notice_sha=_sha256(notice),
        parents=dict(parents),
    )


def _host_name(path: str) -> str:
    rest = path.split("node_modules/", 1)[1].split("/")
    return "/".join(rest[:2]) if rest[0].startswith("@") else rest[0]


def _inner_version(item: InnerItem, lock: Mapping[str, Any]) -> str | None:
    if not item.from_lock:
        return item.version
    versions = sorted(
        {
            str(entry.get("version"))
            for key, entry in lock.items()
            if key and _name(key) == item.name
        }
    )
    return versions[0] if len(versions) == 1 else None


def _inner_of(name: str) -> str | None:
    """그 꾸러미가 묶은 파일의 `INNER` 열쇠 — 없으면 None."""
    return next((path for path in INNER if _host_name(path) == name), None)


def red_lines(root: Path, facts: Facts) -> list[str]:
    """빨간 줄 1 ~ 5(5 의 원본 글 파일 빠짐 · 바뀜은 `license_text_problems`) — 빈 목록이면
    통과."""
    listing = licenses.collect({"lockfileVersion": 3, "packages": facts.lock})
    problems = list(licenses.refusals(listing))
    for package in facts.bundled:
        key = facts.keys.get((package.name, package.version))
        label = f"{package.name}@{package.version}"
        if key is None:
            problems.append(f"결과물 고지의 {label} 이 잠금 파일에 없음")
            continue
        entry = facts.lock[key]
        if entry.get("dev"):
            problems.append(f"개발 항목이 결과물에 묶임 {label}")
        if entry.get("license") != package.license:
            problems.append(
                f"결과물 고지의 라이선스가 잠금 파일과 다름 {label} "
                f"{package.license} ≠ {entry.get('license')}"
            )
    folder = root / RELEASE_NAME
    for name in sorted(facts.release):
        if not name.endswith(_SCANNED_SUFFIXES) or not (folder / name).is_file():
            continue
        text = (folder / name).read_text("utf-8", errors="replace")
        hits = sorted(set(RED_WORDS.findall(text)))
        if hits:
            problems.append(f"결과물 {name} 에 GPL 계열 · 상용 제한 낱말 {' · '.join(hits)}")
    rows = {
        row["path"]: row for row in licenses.BUNDLED_FILES if not row["path"].endswith(".woff2")
    }
    for path in sorted(set(rows) | set(INNER)):
        if path not in rows or path not in INNER:
            problems.append(f"묶인 꾸러미 표와 BUNDLED_FILES 가 다름 {path}")
            continue
        stated = {part.strip() for part in rows[path]["license"].split(" AND ")}
        if stated != {inner.license for inner in INNER[path].items}:
            problems.append(f"묶인 꾸러미 라이선스가 BUNDLED_FILES 와 다름 {path}")
        host = _host_name(path)
        if not any(package.name == host for package in facts.bundled):
            problems.append(f"결과물 고지에 없는 묶은 꾸러미 {host}")
        for inner in INNER[path].items:
            if inner.from_lock and _inner_version(inner, facts.lock) is None:
                problems.append(f"묶인 꾸러미 {inner.name} 의 판을 잠금 파일에서 하나로 못 찾음")
            if not inner.full_text and inner.text is None:
                problems.append(
                    f"묶인 꾸러미 {inner.name} 의 라이선스 전문 없음(고지는 짧은 고지뿐 ·"
                    " licenses/ 에 원본 파일 없음)"
                )
        expected = INNER[path].host_version
        if expected is not None:
            found = sorted(
                {
                    str(entry.get("version"))
                    for key, entry in facts.lock.items()
                    if _name(key) == host
                }
            )
            if found != [expected]:
                problems.append(
                    f"묶은 꾸러미 {host} 의 잠금 파일 판({' · '.join(found) or '없음'})이 안에 든"
                    f" 꾸러미 판 · 전문을 찾은 판({expected})과 다름"
                )
    return problems + license_text_problems(root)


def text_kind(text: LicenseText, license_id: str) -> str:
    """표 · `--check` 가 원본 글 파일을 부르는 이름 — 원본 라이선스 파일이면 「전문」, 원본에 그
    파일이 없어 원본이 적은 고지를 그대로 옮긴 것이면 전문이라 부르지 않는다."""
    if text.full:
        return "전문"
    return f"원본 고지 그대로(전문 파일 없음 — {license_id})"


def _b1_name(text: LicenseText, license_id: str) -> str:
    """표 B 가 B-1 의 파일을 가리키는 말 — 「원본 전문」 이거나 「원본 고지 그대로(…)」."""
    return "원본 전문" if text.full else text_kind(text, license_id)


def license_text_names() -> dict[str, str]:
    """`INNER` 가 쥔 원본 글 파일 — 저장소 경로 → `--check` 줄이 그 파일을 부르는 이름."""
    names: dict[str, str] = {}
    for inner_file in INNER.values():
        for inner in inner_file.items:
            if inner.text is not None:
                name = "라이선스 전문" if inner.text.full else text_kind(inner.text, inner.license)
                names[f"{PACK_DIR}/{inner.text.file}"] = name
    return names


def license_texts() -> dict[str, set[str]]:
    """`INNER` 가 쥔 원본 글 파일 — 저장소 경로 → 쥔 sha256(같은 파일을 두 판이 쓰면 한 줄)."""
    pinned: dict[str, set[str]] = defaultdict(set)
    for inner_file in INNER.values():
        for inner in inner_file.items:
            if inner.text is not None:
                pinned[f"{PACK_DIR}/{inner.text.file}"].add(inner.text.sha256)
    return dict(pinned)


def license_text_problems(root: Path) -> list[str]:
    """빨간 줄 5 의 뒤쪽 — 원본 글 파일이 빠지거나 바이트가 바뀌었다(받은 원본을 손대지 않는다)."""
    problems: list[str] = []
    names = license_text_names()
    for path, pinned in sorted(license_texts().items()):
        file = root / path
        if not file.is_file():
            problems.append(f"{names[path]} 파일 빠짐 {path}")
            continue
        actual = _sha256(file.read_bytes())
        if pinned != {actual}:
            expected = " · ".join(sorted(pinned))
            problems.append(f"{names[path]} 파일 바뀜 {path} sha256 {actual} ≠ {expected}")
    return problems


def _purl(name: str, version: str) -> str:
    return f"pkg:npm/{name.replace('@', '%40', 1) if name.startswith('@') else name}@{version}"


def _license_choice(expression: str) -> dict[str, Any]:
    if re.fullmatch(r"[A-Za-z0-9.+-]+", expression):
        return {"license": {"id": expression}}
    return {"expression": expression}


def _sri_hashes(integrity: str) -> list[dict[str, str]]:
    names = {"sha512": "SHA-512", "sha384": "SHA-384", "sha256": "SHA-256", "sha1": "SHA-1"}
    algorithm, _, encoded = integrity.partition("-")
    if algorithm not in names or not encoded:
        return []
    return [{"alg": names[algorithm], "content": base64.b64decode(encoded).hex()}]


def _fonts(root: Path, facts: Facts) -> list[dict[str, Any]]:
    by_digest = {digest: name for name, digest in facts.release.items()}
    rows: list[dict[str, Any]] = []
    for row in licenses.BUNDLED_FILES:
        if not row["path"].endswith(".woff2"):
            continue
        data = (root / row["path"]).read_bytes()
        digest = _sha256(data)
        rows.append(
            {**row, "sha256": digest, "bytes": len(data), "release_file": by_digest.get(digest)}
        )
    return rows


def _inner_ref(host: str, inner: InnerItem, lock: Mapping[str, Any]) -> str:
    """안에 든 꾸러미의 bom-ref(`host` 는 묶은 꾸러미의 「이름@판」) — 판을 알면 판까지(같은
    이름 두 판이 한 파일에 들 수 있다)."""
    version = _inner_version(inner, lock)
    suffix = f"@{version}" if version else ""
    return f"{host}/bundled/{inner.name}{suffix}"


def _inner_components(package: Bundled, path: str, facts: Facts) -> list[dict[str, Any]]:
    notice = next(row["notice"] for row in licenses.BUNDLED_FILES if row["path"] == path)
    subs: list[dict[str, Any]] = []
    for inner in INNER[path].items:
        sub: dict[str, Any] = {
            "bom-ref": _inner_ref(f"{package.name}@{package.version}", inner, facts.lock),
            "type": "library",
            "name": inner.name,
        }
        version = _inner_version(inner, facts.lock)
        if version:
            sub["version"] = version
            sub["purl"] = _purl(inner.name, version)
        sub["licenses"] = [_license_choice(inner.license)]
        sub["properties"] = [
            {"name": "capa:bundled-in", "value": path},
            {"name": "capa:notice-file", "value": notice},
            {"name": "capa:version-note", "value": INNER[path].version_note},
        ]
        if inner.text is not None:
            sub["properties"] += [
                {"name": "capa:license-text", "value": f"{PACK_DIR}/{inner.text.file}"},
                {"name": "capa:license-text.kind", "value": text_kind(inner.text, inner.license)},
                {"name": "capa:license-text.sha256", "value": inner.text.sha256},
                {"name": "capa:license-text.origin", "value": inner.text.origin},
                {"name": "capa:version-basis", "value": inner.text.basis},
            ]
        subs.append(sub)
    return subs


def _components(root: Path, facts: Facts) -> list[dict[str, Any]]:
    components: list[dict[str, Any]] = []
    for package in sorted(facts.bundled, key=lambda b: (b.name, b.version)):
        key = facts.keys[(package.name, package.version)]
        entry = facts.lock[key]
        component: dict[str, Any] = {
            "bom-ref": f"{package.name}@{package.version}",
            "type": "library",
            "name": package.name,
            "version": package.version,
            "scope": "required",
            "purl": _purl(package.name, package.version),
            "licenses": [_license_choice(str(entry.get("license", "")))],
        }
        hashes = _sri_hashes(str(entry.get("integrity", "")))
        if hashes:
            component["hashes"] = hashes
        if entry.get("resolved"):
            component["externalReferences"] = [
                {"type": "distribution", "url": str(entry["resolved"])}
            ]
        text = NOTICE_NAME if package.has_text else "원문 없음"
        component["properties"] = [
            {"name": "cdx:npm:package:path", "value": key},
            {"name": "capa:license-text", "value": text},
        ]
        path = _inner_of(package.name)
        if path is not None:
            component["components"] = _inner_components(package, path, facts)
        components.append(component)
    for font in _fonts(root, facts):
        components.append(
            {
                "bom-ref": f"file:{Path(font['path']).name}",
                "type": "file",
                "name": Path(font["path"]).name,
                "description": font["name"],
                "licenses": [_license_choice(font["license"])],
                "hashes": [{"alg": "SHA-256", "content": font["sha256"]}],
                "properties": [
                    {"name": "capa:source-path", "value": font["path"]},
                    {"name": "capa:release-file", "value": font["release_file"] or "없음"},
                    {"name": "capa:notice-file", "value": font["notice"]},
                    {"name": "capa:origin", "value": font["source"]},
                ],
            }
        )
    return components


def _dependencies(facts: Facts) -> list[dict[str, Any]]:
    known = {(package.name, package.version) for package in facts.bundled}
    key_to_ref = {key: f"{n}@{v}" for (n, v), key in facts.keys.items() if (n, v) in known}
    direct = sorted(
        key_to_ref[f"node_modules/{name}"]
        for name in facts.package.get("dependencies", {})
        if f"node_modules/{name}" in key_to_ref
    )
    found: list[dict[str, Any]] = [{"ref": ROOT_REF, "dependsOn": direct}]
    for (name, version), key in sorted(facts.keys.items()):
        if (name, version) not in known:
            continue
        on = {
            key_to_ref[target]
            for dep in (facts.lock[key].get("dependencies") or {})
            if (target := _resolve(facts.lock, key, dep)) and target in key_to_ref
        }
        path = _inner_of(name)
        if path is not None:
            on |= {
                _inner_ref(f"{name}@{version}", inner, facts.lock) for inner in INNER[path].items
            }
        found.append({"ref": f"{name}@{version}", "dependsOn": sorted(on)})
    return found


def render_sbom(root: Path, facts: Facts) -> str:
    vite = facts.lock.get("node_modules/vite", {}).get("version", "")
    npm = str(facts.package.get("packageManager", "")).removeprefix("npm@")
    serial = uuid.uuid5(uuid.NAMESPACE_URL, f"{ROOT_REF}/{facts.lock_sha}/{facts.listing_sha}")
    tools = [
        {"type": "application", "name": "node", "version": facts.node_version},
        {"type": "application", "name": "npm", "version": npm},
        {"type": "application", "name": "vite", "version": vite},
    ]
    properties = {
        "capa:scope": "결과물에 실제로 묶인 것만(결과물 고지 파일 기준) — 개발 도구와 잠금 "
        "파일에만 있는 항목은 뺌(사람이 읽는 표 E · F)",
        "capa:generator": GENERATOR,
        "capa:package-lock.sha256": facts.lock_sha,
        "capa:release.file-count": str(len(facts.release)),
        "capa:release.listing.sha256": facts.listing_sha,
        "capa:license-text": NOTICE_NAME,
        "capa:license-text.sha256": facts.notice_sha,
        "capa:serial": "일련번호는 잠금 파일 · 지문 목록 sha256 의 UUIDv5, 시각은 적지 "
        "않음 — 같은 입력이면 같은 바이트",
    }
    document = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{serial}",
        "version": 1,
        "metadata": {
            "lifecycles": [{"phase": "build"}],
            "tools": {"components": tools},
            "component": {
                "bom-ref": ROOT_REF,
                "type": "application",
                "name": ROOT_REF,
                "version": str(facts.package.get("version", "")),
                "description": "새 화면 결과물(frontend/release) — 사외에서 빌드한 정적 "
                "파일(JS · CSS · 글꼴 · HTML)",
            },
            "properties": [{"name": k, "value": v} for k, v in properties.items()],
        },
        "components": _components(root, facts),
        "dependencies": _dependencies(facts),
    }
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def _who(facts: Facts, key: str) -> str:
    if "/node_modules/" not in key and _name(key) in facts.package.get("dependencies", {}):
        return "직접"
    names = sorted({_name(p) if p else "(앱)" for p in facts.parents.get(key, [])})
    more = f" 외 {len(names) - 3}" if len(names) > 3 else ""
    return "← " + ", ".join(names[:3]) + more


def _not_bundled_reason(facts: Facts, key: str, inner_hosts: Mapping[str, str]) -> str:
    name = _name(key)
    if name in inner_hosts:
        return f"결과물에는 {inner_hosts[name]} 의 묶은 파일 안 사본으로 든다(B 표)"
    if name.startswith("@types/") or name in ("csstype", "vega-typings"):
        return "타입 정의(코드 검사용 글 — 브라우저 코드 없음)"
    roots: set[str] = set()
    seen: set[str] = set()
    todo = [key]
    while todo:
        current = todo.pop()
        for parent in facts.parents.get(current, []):
            if not parent or parent in seen:
                continue
            seen.add(parent)
            entry = facts.lock[parent]
            if entry.get("bin") and not entry.get("dev"):
                roots.add(_name(parent))
            todo.append(parent)
    if roots:
        tools = " · ".join(sorted(roots))
        return (
            f"명령줄 도구 쪽 의존({tools} 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음"
        )
    return "결과물에 코드가 묶이지 않음(결과물 고지 파일에 없음)"


def _kb(size: int) -> str:
    return f"{size / 1024:,.1f}"


def _head(facts: Facts) -> list[str]:
    return [
        "# 새 화면 반입 꾸러미 — 결과물에 드는 오픈소스 표",
        "",
        "> 생성물 — 손대지 않는다. `scripts/build_frontend_import_pack.py` 로 다시 짓고"
        "(사외 — 결과물을 지은 뒤),"
        " `tests/test_frontend_import_pack.py` 가 낡음을 막는다. 기계용 꾸러미 목록은"
        " [`sbom.cdx.json`](sbom.cdx.json)(CycloneDX 1.5).",
        "",
        "- **무엇.** 사외에서 지어 배포 ZIP 에 싣는 새 화면 결과물(`frontend/release/`)에"
        " 드는 오픈소스와 그 라이선스. 반입은 선례 근거 사용자 결정이고(결정 기록"
        " 「운영·배포」 2026-12-09), 조건대로 배포마다 이 표 · 꾸러미 목록 · 라이선스"
        " 전문을 그 판과 함께 남긴다.",
        f"- **라이선스 전문.** 결과물 고지 파일 `{NOTICE_NAME}`(빌드가 냄 — 결과물과 함께"
        f" 커밋 · 배포 ZIP 에 실림, sha256 `{facts.notice_sha}`). A 는 그 파일의"
        " 「## 이름 - 판」 절, B · C 는 끝의 「꾸러미가 아닌 결과물 파일 · 꾸러미 한 파일"
        " 안에 묶인 꾸러미」 절이다. B 가운데 그 절에 짧은 고지만 든 꾸러미는 원본 npm"
        " 꾸러미의 라이선스 파일을 바이트 그대로 [`licenses/`](licenses/) 에 둔다(B-1 — 원본에"
        " 라이선스 파일이 없으면 원본 고지 그대로).",
        f"- **지문.** 잠금 파일 sha256 `{facts.lock_sha}` · 결과물 {len(facts.release)}파일"
        f" · 지문 목록 `{LISTING_NAME}` sha256 `{facts.listing_sha}`. 어느 하나가 바뀌면"
        " 이 표가 낡는다(`--check`).",
        "- **빨간 줄(GPL 계열 · 상용 제한).** 없음 — 잠금 파일 · 꾸러미 밖 결과물 파일이"
        " 허용 목록 안(`scripts/export_frontend_licenses.py`), 결과물 고지의 꾸러미가 잠금"
        " 파일의 런타임 항목과 같은 판 · 라이선스, 결과물 JS · CSS · HTML 의 GPL 계열 ·"
        " 상용 제한 낱말 0. 있으면 이 표를 짓지 않는다.",
        "- **공개 취약점.** `npm audit` 는 사외 CI `frontend` 작업이 빌드마다 돌려"
        " 기록한다(막지 않음). 한 파일 안에 묶인 꾸러미(B)는 그 파일을 실은 꾸러미의"
        " 판으로만 본다.",
        "- 출처는 모두 공개 npm 레지스트리다. 받은 파일의 무결성 값(SHA-512)은 꾸러미"
        " 목록의 `hashes` 칸에 있다.",
        "",
    ]


def _table_a(facts: Facts) -> list[str]:
    bundled = sorted(facts.bundled, key=lambda b: (b.name, b.version))
    by_license = Counter(package.license for package in bundled)
    lines = [
        f"## A. 결과물에 드는 npm 꾸러미 — {len(bundled)}개",
        "",
        "라이선스 갈래: " + " · ".join(f"{k} {v}" for k, v in sorted(by_license.items())),
        "",
        "| # | 꾸러미 | 판 | 라이선스 | 누가 들이나 · 쓰임 | 전문 |",
        "|---|---|---|---|---|---|",
    ]
    for number, package in enumerate(bundled, 1):
        key = facts.keys[(package.name, package.version)]
        note = _who(facts, key)
        if package.name in USE:
            note += f" — {USE[package.name]}"
        if key.count("node_modules/") > 1:
            note += f" (겹친 판 — `{key}`)"
        text = "있음" if package.has_text else "원문 없음"
        lines.append(
            f"| {number} | `{package.name}` | {package.version} | {package.license}"
            f" | {note} | {text} |"
        )
    return lines


def _table_b(facts: Facts) -> list[str]:
    count = sum(len(inner.items) for inner in INNER.values())
    lines = [
        "",
        f"## B. 다른 꾸러미 한 파일 안에 미리 묶여 드는 것 — {count}개",
        "",
        "잠금 파일 · Vite 목록에는 묶은 꾸러미 한 줄로만 보인다. 고지는 저장소 고지 파일에서"
        " 결과물 고지 파일 끝에 붙는다.",
        "",
        "| 묶은 꾸러미(파일) | 안에 든 꾸러미 | 판 | 라이선스 | 고지 |",
        "|---|---|---|---|---|",
    ]
    notices = {row["path"]: row["notice"] for row in licenses.BUNDLED_FILES}
    for path, inner_file in INNER.items():
        where = f"`{_host_name(path)}` (`{path.split('node_modules/', 1)[1]}`)"
        for inner in inner_file.items:
            version = _inner_version(inner, facts.lock) or "판 표기 없음"
            kind = "전문" if inner.full_text else "짧은 고지(라이선스 이름 · 저작자)"
            text = "" if inner.text is None else f" · {_b1_name(inner.text, inner.license)} B-1"
            lines.append(
                f"| {where} | `{inner.name}` | {version} | {inner.license}"
                f" | {kind} — `{notices.get(path, '')}`{text} |"
            )
    lines.append("")
    lines += [
        f"- 판 칸: `{_host_name(path)}` — {item.version_note}" for path, item in INNER.items()
    ]
    return lines + _table_b1(facts)


def _table_b1(facts: Facts) -> list[str]:
    rows = [
        (path, inner, inner.text)
        for path, item in INNER.items()
        for inner in item.items
        if inner.text is not None
    ]
    if not rows:
        return []
    files = len(license_texts())
    notices = len({text.file for _, _, text in rows if not text.full})
    title = f"원본 라이선스 전문 — {len(rows)}줄 · 파일 {files}개"
    if notices:
        title = (
            f"원본 라이선스 글 — {len(rows)}줄 · 파일 {files}개(전문 {files - notices} ·"
            f" 원본 고지 그대로 {notices})"
        )
    lines = [
        "",
        f"### B-1. 짧은 고지만 든 꾸러미의 {title}",
        "",
        "결과물 고지에는 묶은 파일의 법적 주석(라이선스 이름 · 저작자)만 남는다. 그 꾸러미 원본의"
        " 라이선스 파일을 공개 npm 레지스트리 꾸러미에서 바이트 그대로 옮겨"
        " [`licenses/`](licenses/) 에 둔다 — 생성물이 아니고 손대지 않는다. 원본에 라이선스 파일이"
        " 없는 꾸러미는 원본이 적은 고지(README 의 라이선스 절 따위)를 그대로 옮기고 꼴 칸에"
        " 「원본 고지 그대로(전문 파일 없음 — 라이선스)」 라 적는다 — 표준 라이선스 글을 지어 넣지"
        " 않는다. sha256 은 생성기가 쥐고 있어 파일이 빠지거나 바뀌면 `--check` 빨간 줄이다. 판은"
        " 묶은 꾸러미 원본 저장소의 잠금 파일에서 찾았고, 정확히 안 맞는 것은 판 근거 칸에 적는다.",
        "",
        "| 묶은 꾸러미 | 안에 든 꾸러미 | 판 | 파일 | sha256 | 꼴 | 원본 | 판 근거 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for path, inner, text in rows:
        version = _inner_version(inner, facts.lock) or "판 표기 없음"
        lines.append(
            f"| `{_host_name(path)}` | `{inner.name}` | {version}"
            f" | [`{text.file}`]({text.file}) | `{text.sha256}`"
            f" | {text_kind(text, inner.license)} | {text.origin} | {text.basis} |"
        )
    return lines


def _table_c_d(root: Path, facts: Facts) -> list[str]:
    fonts = _fonts(root, facts)
    lines = [
        "",
        f"## C. 꾸러미가 아닌 결과물 파일(글꼴) — {len(fonts)}개",
        "",
        "| 결과물 안 이름 | 무엇 | 라이선스 | 크기(KB) | 출처 |",
        "|---|---|---|---|---|",
    ]
    for font in fonts:
        lines.append(
            f"| `{font['release_file'] or '없음'}` | {font['name']} | {font['license']}"
            f" | {_kb(int(font['bytes']))} | {font['source']} |"
        )
    return [
        *lines,
        "",
        "## D. 우리 화면 코드",
        "",
        "- `frontend/src`(이 저장소 코드 — 오픈소스 꾸러미 아님). 결과물 CSS 는 우리 코드에서"
        " 나오고, 그림 엔진이 JS 안에서 넣는 자기 모양 글은 그 꾸러미 몫이다.",
    ]


def _table_e(facts: Facts) -> list[str]:
    known = {(package.name, package.version) for package in facts.bundled}
    inner_hosts = {
        inner.name: _host_name(path) for path, item in INNER.items() for inner in item.items
    }
    keys = [
        key
        for key, entry in sorted(facts.lock.items())
        if key and not entry.get("dev") and (_name(key), entry.get("version")) not in known
    ]
    lines = [
        "",
        f"## E. 잠금 파일의 런타임 항목이지만 결과물에 들지 않는 것 — {len(keys)}개",
        "",
        "반입 대상이 아니다(결과물에 코드가 없다). 잠금 파일을 읽는 사람이 「왜 A 에 없나」"
        " 를 물을 수 있어 적는다.",
        "",
        "| 꾸러미 | 판 | 라이선스 | 들이는 꾸러미 | 까닭 |",
        "|---|---|---|---|---|",
    ]
    for key in keys:
        entry = facts.lock[key]
        by = ", ".join(sorted({_name(p) for p in facts.parents.get(key, []) if p})[:3]) or "(앱)"
        reason = _not_bundled_reason(facts, key, inner_hosts)
        lines.append(
            f"| `{_name(key)}` | {entry.get('version', '')} | {entry.get('license', '')}"
            f" | {by} | {reason} |"
        )
    return lines


def _table_f(facts: Facts) -> list[str]:
    dev = [(key, entry) for key, entry in sorted(facts.lock.items()) if key and entry.get("dev")]
    by_license = Counter(str(entry.get("license", "")) for _, entry in dev)
    manager = facts.package.get("packageManager", "")
    lines = [
        "",
        f"## F. 개발 도구 — 결과물에 들지 않음 · 반입 대상 아님 — {len(dev)}개",
        "",
        "사외에서만 쓴다. 꾸러미 폴더(`node_modules/`)는 커밋하지 않아 배포 ZIP 에 실리지"
        " 않고, 사내에는 설치 · 빌드가 없다. Node.js"
        f" {facts.node_version} · {manager} 도 사외(개발 PC · 사외 CI)에서만 쓴다.",
        "",
        "라이선스 갈래: " + " · ".join(f"{k} {v}" for k, v in sorted(by_license.items())),
        "",
        "| 꾸러미 | 판 | 라이선스 | 플랫폼 한정 |",
        "|---|---|---|---|",
    ]
    for key, entry in dev:
        platform = "/".join([*entry.get("os", []), *entry.get("cpu", [])])
        lines.append(
            f"| `{_name(key)}` | {entry.get('version', '')} | {entry.get('license', '')}"
            f" | {platform} |"
        )
    return lines


def render_table(root: Path, facts: Facts) -> str:
    lines = [
        *_head(facts),
        *_table_a(facts),
        *_table_b(facts),
        *_table_c_d(root, facts),
        *_table_e(facts),
        *_table_f(facts),
    ]
    return "\n".join(lines) + "\n"


def render(root: Path) -> tuple[dict[str, str], list[str]]:
    """산출 둘(경로 → 글)과 빨간 줄. 빨간 줄이 있으면 산출은 빈 사전이다."""
    facts = read_facts(root)
    problems = red_lines(root, facts)
    if problems:
        return {}, problems
    return {SBOM_NAME: render_sbom(root, facts), TABLE_NAME: render_table(root, facts)}, []


def main(argv: Sequence[str] | None = None, root: Path = PROJECT_ROOT) -> int:
    parser = argparse.ArgumentParser(description="새 화면 반입 꾸러미를 짓거나 견준다.")
    parser.add_argument("--check", action="store_true", help="쓰지 않고, 낡음 · 빨간 줄이면 1")
    args = parser.parse_args(argv)
    outputs, problems = render(root)
    if problems:
        print("라이선스 빨간 줄 — 반입 꾸러미를 짓지 않습니다:\n" + "\n".join(problems))
        return 1
    folder = root / PACK_DIR
    present = set()
    if folder.is_dir():
        present = {p.relative_to(root).as_posix() for p in folder.rglob("*") if p.is_file()}
    stale = sorted(
        path
        for path, text in outputs.items()
        if not (root / path).is_file() or (root / path).read_text(encoding="utf-8") != text
    )
    # 원본 글 파일(전문 · 원본 고지 그대로)은 손으로 받은 원본이라 짓지도 지우지도 않는다(빠짐 ·
    # 바뀜은 빨간 줄 5).
    extra = sorted(present - set(outputs) - set(license_texts()))
    if args.check:
        if stale or extra:
            print(
                "반입 꾸러미가 낡았다 — `python scripts/build_frontend_import_pack.py` 로 다시 지어"
                " 함께 커밋한다."
            )
            for path in stale:
                print(f"  다름: {path}")
            for path in extra:
                print(f"  남음: {path}")
            return 1
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    for path in stale:
        (root / path).write_text(outputs[path], encoding="utf-8", newline="\n")
    for path in extra:
        (root / path).unlink()
    print(f"{PACK_DIR} (바뀜 {len(stale)} · 지움 {len(extra)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
