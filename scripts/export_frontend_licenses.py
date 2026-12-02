# Purpose: 새 화면 꾸러미 잠금 파일에서 라이선스 목록을 뽑고 허용 목록 밖이면 멈춘다(Node 없이).

"""새 화면 꾸러미 라이선스 목록(반입 첨부 · 허용 목록 그물).

원천은 `frontend/package-lock.json`(잠금 파일 v3 — 꾸러미마다 `license` 칸이 있다)과 저장소에 든
글꼴이다. 생성물 `frontend/third-party/licenses.json` 은

- `runtime` — 결과물에 들 수 있는 꾸러미(`dev` 가 아닌 항목). 허용: `RUNTIME_ALLOWED` 와 꾸러미 이름
  단위 예외(`PACKAGE_EXCEPTIONS` — robust-predicates 의 Unlicense 하나).
- `dev` — 개발 도구(결과물에 안 듦). 허용: `RUNTIME_ALLOWED` + MPL-2.0(CSS 처리기 lightningcss).
- `bundled_files` — 꾸러미가 아닌데 결과물에 드는 파일(Archivo · Source Sans 3 글꼴 — SIL OFL 1.1,
Material
  Symbols Rounded — Apache-2.0)과 꾸러미 한 파일 안에 묶여 잠금 파일에 안 보이는 꾸러미(그림 엔진
  plotly.js-dist-min 이 묶은 것 — 고지 `frontend/src/charts/plotly-notices.txt`, Altair 그림 엔진의
  vega-embed · d3-delaunay 가 묶은 것 — 고지 `frontend/src/charts/vega-notices.txt`). Vite 의
  `build.license` 는 npm 꾸러미만 모으고 엔진 조각의 법적 주석은 지우므로 여기 따로 적고, 빌드가 그
  고지 전문을 결과물 고지 파일 끝에 붙인다(`vite.config.ts` 의 capa-bundled-notices). 묶인 꾸러미
  줄의 라이선스는 `A AND B` 꼴일 수 있다 — 낱낱이 모두 허용 목록 안이어야 한다(`bundled_refusals`).

결과물에 실제로 묶인 꾸러미의 라이선스 전문은 빌드가 `frontend/release/.vite/license.md` 로 낸다.

사용:

    .venv/bin/python scripts/export_frontend_licenses.py          # 목록을 쓴다(허용 밖이면 실패)
    .venv/bin/python scripts/export_frontend_licenses.py --check  # 다르거나 허용 밖이면 실패
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND = PROJECT_ROOT / "frontend"
LOCK_FILE = FRONTEND / "package-lock.json"
OUT_FILE = FRONTEND / "third-party" / "licenses.json"
GENERATOR = "scripts/export_frontend_licenses.py"

RUNTIME_ALLOWED: Final = frozenset(
    {"MIT", "Apache-2.0", "ISC", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "Zlib"}
)
DEV_ALLOWED: Final = RUNTIME_ALLOWED | {"MPL-2.0"}
# 꾸러미 이름 단위 예외 — 허용 목록 밖 라이선스를 그 꾸러미 하나에만 받는다(같은 라이선스의 다른
# 꾸러미가 새로 들어오면 멈춘다).
PACKAGE_EXCEPTIONS: Final[Mapping[str, frozenset[str]]] = {
    # 퍼블릭 도메인 바침(고지 의무 없음) — Altair 그림 엔진(vega-voronoi → d3-delaunay)이 묶은
    # robust-predicates 하나(지금 앱 Streamlit 1.63 프런트 묶음도 같은 것을 싣는다).
    "robust-predicates": frozenset({"Unlicense"}),
}
# 꾸러미 밖 결과물 파일 줄의 예외 — 그 파일이 묶은 꾸러미의 이름 단위 예외를 따른다.
BUNDLED_EXCEPTIONS: Final[Mapping[str, frozenset[str]]] = {
    "frontend/node_modules/d3-delaunay/dist/d3-delaunay.mjs": (
        PACKAGE_EXCEPTIONS["robust-predicates"]
    ),
}
BUNDLED_FILES: Final = (
    {
        "path": "frontend/src/assets/fonts/archivo-700.woff2",
        "name": "Archivo (부분 글꼴 700)",
        "license": "OFL-1.1",
        "notice": "frontend/src/assets/fonts/OFL.txt",
        "source": "저장소 static/fonts/archivo-700.woff2 사본(지금 앱 글꼴)",
    },
    {
        "path": "frontend/src/assets/fonts/archivo-800.woff2",
        "name": "Archivo (부분 글꼴 800)",
        "license": "OFL-1.1",
        "notice": "frontend/src/assets/fonts/OFL.txt",
        "source": "저장소 static/fonts/archivo-800.woff2 사본(지금 앱 글꼴)",
    },
    {
        "path": "frontend/src/assets/fonts/source-sans-vf-upright.woff2",
        "name": "Source Sans 3 (본문 글꼴 3.052 가변 · 바로 선 꼴)",
        "license": "OFL-1.1",
        "notice": "frontend/src/assets/fonts/SourceSans-OFL.txt",
        "source": (
            "streamlit 1.63.0 꾸러미 static/static/media/"
            "SourceSansVF-Upright.ttf.BsWL4Kly.woff2 사본 · "
            "고지는 adobe-fonts/source-sans LICENSE.md"
        ),
    },
    {
        "path": "frontend/src/assets/fonts/material-symbols-rounded.woff2",
        "name": "Material Symbols Rounded (아이콘 글꼴)",
        "license": "Apache-2.0",
        "notice": "frontend/src/assets/fonts/MaterialSymbols-LICENSE.txt",
        "source": (
            "streamlit 1.63.0 꾸러미 static/static/media/"
            "MaterialSymbols-Rounded.Bc71WqoX.woff2 사본"
        ),
    },
    {
        "path": "frontend/node_modules/plotly.js-dist-min/plotly.min.js",
        "name": (
            "plotly.js-dist-min 3.7.0 안에 묶인 꾸러미(buffer · ieee754 · is-buffer · pad-left · "
            "repeat-string · native-promise-only · polybooljs · safe-buffer · assert · "
            "object-assign · maplibre-gl)"
        ),
        "license": "MIT AND BSD-3-Clause",
        "notice": "frontend/src/charts/plotly-notices.txt",
        "source": "npm 꾸러미 plotly.js-dist-min 3.7.0 의 plotly.min.js(그림 엔진 한 파일)",
    },
    {
        "path": "frontend/node_modules/vega-embed/build/embed.js",
        "name": "vega-embed 7.1.0 안에 묶인 꾸러미(fast-json-patch · semver)",
        "license": "MIT AND ISC",
        "notice": "frontend/src/charts/vega-notices.txt",
        "source": "npm 꾸러미 vega-embed 7.1.0 의 build/embed.js(Altair 그림 엔진 조각)",
    },
    {
        "path": "frontend/node_modules/d3-delaunay/dist/d3-delaunay.mjs",
        "name": "d3-delaunay 6.0.6 안에 묶인 꾸러미(delaunator · robust-predicates)",
        "license": "ISC AND Unlicense",
        "notice": "frontend/src/charts/vega-notices.txt",
        "source": "npm 꾸러미 d3-delaunay 6.0.6 의 dist/d3-delaunay.mjs(vega-voronoi 가 들임)",
    },
)
# 결과물에 드는 꾸러미 밖 파일이 놓이는 자리 — 여기 든 코드 아닌 파일은 모두 위 목록이나 고지
# 파일이어야 한다(시험이 지킨다). 빌드는 위 목록의 고지를 결과물 고지 파일에 붙인다
# (`frontend/vite.config.ts` 의 capa-bundled-notices).
ASSETS_DIR = FRONTEND / "src" / "assets"


def _name(key: str) -> str:
    return key.rsplit("node_modules/", 1)[-1]


def allowed(expression: str, permitted: frozenset[str]) -> bool:
    """SPDX 식 하나가 허용 목록 안인가 — `A OR B` 는 하나만 맞아도 된다(`AND` 는 받지 않음)."""
    text = expression.strip().removeprefix("(").removesuffix(")")
    if " AND " in text or not text:
        return False
    return any(part.strip() in permitted for part in text.split(" OR "))


def collect(lock: Mapping[str, Any]) -> dict[str, Any]:
    if lock.get("lockfileVersion") != 3:
        raise ValueError("package-lock.json 이 v3 이 아닙니다")
    runtime: list[dict[str, str]] = []
    dev: list[dict[str, str]] = []
    for key, entry in sorted(lock["packages"].items()):
        if not key:
            continue
        row = {
            "name": _name(key),
            "version": str(entry.get("version", "")),
            "license": str(entry.get("license", "")),
        }
        (dev if entry.get("dev") else runtime).append(row)
    return {
        "_generated": f"생성물 — 손대지 않음 · 짓는 곳 {GENERATOR} · 원천 package-lock.json",
        "runtime": runtime,
        "dev": dev,
        "bundled_files": list(BUNDLED_FILES),
    }


def bundled_allowed(expression: str, extra: frozenset[str] = frozenset()) -> bool:
    """꾸러미 밖 결과물 파일 줄의 라이선스 — 글꼴 OFL 이거나, `A AND B` 의 낱낱이 모두 허용
    목록(과 그 파일 몫 예외 `extra`) 안이다(한 파일 안에 여러 꾸러미가 묶이면 그 모두를 따른다)."""
    parts = [part.strip() for part in expression.split(" AND ")]
    return bool(expression.strip()) and all(
        part == "OFL-1.1" or part in RUNTIME_ALLOWED or part in extra for part in parts
    )


def _package_allowed(row: Mapping[str, str], permitted: frozenset[str]) -> bool:
    extra = PACKAGE_EXCEPTIONS.get(row["name"], frozenset())
    return allowed(row["license"], permitted | extra)


def refusals(listing: Mapping[str, Any]) -> list[str]:
    """허용 목록 밖 항목(사람이 읽는 줄)."""
    bad = [
        f"runtime {row['name']}@{row['version']} {row['license'] or '(라이선스 없음)'}"
        for row in listing["runtime"]
        if not _package_allowed(row, RUNTIME_ALLOWED)
    ]
    bad += [
        f"dev {row['name']}@{row['version']} {row['license'] or '(라이선스 없음)'}"
        for row in listing["dev"]
        if not _package_allowed(row, DEV_ALLOWED)
    ]
    bad += [
        f"bundled {row['path']} {row['license'] or '(라이선스 없음)'}"
        for row in listing.get("bundled_files", [])
        if not bundled_allowed(row["license"], BUNDLED_EXCEPTIONS.get(row["path"], frozenset()))
    ]
    return bad


def render() -> str:
    lock = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    return json.dumps(collect(lock), ensure_ascii=False, indent=2) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="새 화면 라이선스 목록을 쓰거나 검사한다.")
    parser.add_argument("--check", action="store_true", help="쓰지 않고 다르면 실패한다")
    args = parser.parse_args(argv)
    text = render()
    bad = refusals(json.loads(text))
    if bad:
        print("허용 목록 밖 라이선스:\n" + "\n".join(bad))
        return 1
    current = OUT_FILE.read_text(encoding="utf-8") if OUT_FILE.is_file() else None
    if args.check:
        if current != text:
            print(f"잠금 파일과 다름: {OUT_FILE.name} — 이 스크립트를 돌려 함께 커밋합니다.")
            return 1
        return 0
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUT_FILE.relative_to(PROJECT_ROOT).as_posix()} (바뀜 {int(current != text)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
