# Purpose: 이유 없이 떠도는 파일·실재하지 않는 문서 참조·포트 없는 문서 실행 줄을 막는다.

"""파일 구조 위생.

사내·사외 두 에이전트가 같은 저장소를 번갈아 읽는다. 한쪽이 지운 파일의 이름이 문서에
남거나, 아무도 쓰지 않는 모듈이 굴러다니면 **읽는 쪽이 그것을 찾아 헤맨다.** 사내는 쓸 수
있는 양이 적어 그 탐색이 곧 손실이고, 끝내 「이 파일이 안 보인다」가 리뷰에 적힌다.

이 검사들을 별도 감사 스크립트로 두지 않은 이유는 하나다 — **강제되지 않는 감사는 돌지
않는다.** 여기 있으면 검증 4종에 실려 매번 돈다.

여기 담는 것은 **판정이 명확한 것**뿐이다. 「이 문서가 아직 유효한가」처럼 사람이 봐야
하는 것은 검사로 만들지 않고 배포 송장의 추세 수치로 넘긴다.
"""

import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# 최상위에 있어도 되는 것. 새 항목이 늘면 이 목록을 함께 고치며 「왜 필요한가」를 정한다.
# 목록을 손대지 않고 파일만 늘어나는 것이 곧 떠도는 파일이다.
ALLOWED_TOP_LEVEL = {
    # `docker/Dockerfile-prod` 의 `COPY . /project/` 가 빌드 컨텍스트를 통째로 담는다.
    # 실데이터·비밀값·`.venv` 가 이미지에 실리는 것을 막는 자리라 `docker/` 안이 아니라
    # 최상위에 있어야 한다 — Docker 는 컨텍스트 뿌리에서만 이 파일을 읽는다.
    ".dockerignore",
    ".gitattributes",
    # 사외 전용 CI. 배포 세트가 `git ls-files` 전부라 사내 ZIP 에도 실리는데, 워크플로 안의
    # `if: github.repository == ...` 가 사내에서 스스로 꺼진다(`.github/workflows/ci.yml`).
    ".github/",
    ".gitignore",
    # GitHub Pages 의 Jekyll 을 끄는 빈 표지. 켜 두면 사내에만 있는 md 의 Liquid 구문 오류 하나로
    # 자료실 빌드 전체가 실패하는데 사외 시험은 그 md 를 보지 못한다. Pages 는 사이트 뿌리에서만
    # 읽는다.
    ".nojekyll",
    ".streamlit/",
    "AGENTS.md",
    "CLAUDE.md",
    "HANDOFF.md",
    "README.md",
    "app.py",
    "app_pages/",
    # C-DEP 운영 진입점(`streamlit run capa_server.py`). `app.py` 를 `st.App` 으로 감싸 통합인증
    # 경로 · 문지기를 붙인다. Streamlit 이 `.streamlit/config.toml` · `static/` 을 진입 파일 옆에서
    # 찾으므로 `app.py` 와 같은 루트여야 한다.
    "capa_server.py",
    "config/",
    # 사내 GitHub Pages 첫 화면 — `site/catalog.json` 으로 만든 자료 목록. Pages 가 저장소 뿌리를
    # 그대로 내보내므로 여기 있어야 한다(`scripts/build_site_index.py`).
    "index.html",
    "data/",
    # 사내 WebIDE 의 CI/CD 가 읽는 이미지 정의. 이 폴더가 없어 Docker Build 단계에서
    # 파이프라인이 실패했다(2026-09-23 사내 확인). 배포 세트에 반드시 실려야 한다.
    "docker/",
    "docs/",
    # 새 화면(React) 소스 · 생성물 · 꾸러미 잠금 파일. `package.json` 을 저장소 뿌리에 두지 않으려고
    # 한 폴더에 모은다 — 뿌리의 `package.json` 을 보고 Node 빌드를 붙이는 배포 틀이 있을 수 있다.
    "frontend/",
    "pyproject.toml",
    "pyrightconfig.json",
    # `uv.lock` 에서 뽑은 그림자. 컨테이너가 `uv` 없이 설치할 수 있는 유일한 길이다.
    # `tests/test_requirements_export.py` 가 락과의 어긋남을 막는다.
    "requirements.txt",
    "requirements-company.txt",
    "scripts/",
    # 사내 GitHub Pages 로 띄우는 자료(`site/<폴더>/index.html`) · 목록 정본 `catalog.json`. 한
    # 파일로 서는 단독 문서라 폐쇄망 브라우저로 바로 열린다. 2026-09-20 사용자 결정으로 배포
    # 세트에 포함한다.
    "site/",
    "src/",
    # Streamlit 정적 서빙(`.streamlit/config.toml` `enableStaticServing`)은 `app.py` 옆의 `static/`
    # 만 `app/static/…` 으로 보낸다. 페이지 제목·상자 제목·큰 숫자의 Archivo 부분 글꼴
    # (`static/fonts/`)이 여기 있다 — 사내 PC 는 외부 글꼴 서버(Google Fonts)에 못 나간다.
    "static/",
    "tests/",
    "uv.lock",
}

# **사내에만 생기는 최상위 항목.** 있어도 되고 없어도 된다. 사외에는 둘 다 없지만, 사내에서는
# 배포 적용기가 `.deploy/applied.json` 을 쓰고 리뷰 문서가 `review/` 에 쌓여 추적으로 올라간다.
# 위 필수 목록에 넣으면 사외에서 「선언에는 있는데 없다」로 깨지고, 아무 데도 안 적으면
# **사내에서만** 「선언되지 않은 항목」으로 깨진다 — 사내는 그것을 진짜 결함으로 보아 리뷰에
# 적고 사외에서는 재현되지 않는다. 이 저장소가 없애려는 바로 그 실패 유형이라 따로 둔다.
# `modules/` 는 모듈 자리다(모델 2 — 사내가 정본, 사외에는 없다). 모듈 코드는 코어 시험이
# 아니라 `scripts/check_module.py` 가 본다. **전부 소문자로 적는다**(`_core_tracked` 가 소문자로
# 견준다).
INTERNAL_ONLY_TOP_LEVEL = {".deploy/", "review/", "modules/"}


def _tracked(pattern: str = "") -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files", *([pattern] if pattern else [])],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def _core_tracked(paths: Iterable[str]) -> list[str]:
    """사내에만 생기는 최상위(`INTERNAL_ONLY_TOP_LEVEL`) 아래를 뺀 추적 목록 — 코어만 남긴다.

    저장소 전체를 훑는 검사가 모듈·리뷰 글까지 읽으면 **사내에서만** 깨진다 — cp949 로 저장한
    모듈 파일이 UTF-8 읽기를 죽이고, 모듈 글이 코어 문서를 가리켜 「아무도 안 가리키는 문서」 를
    가린다. 대소문자를 가리지 않는다(Windows 에서 `Modules/…` 로 커밋될 수 있다). 시험 견본
    `tests/fixtures/modules/` 는 코어라 남는다.
    """
    prefixes = tuple(INTERNAL_ONLY_TOP_LEVEL)
    return [path for path in paths if not path.lower().startswith(prefixes)]


def test_core_tracked_drops_only_the_internal_only_top_level() -> None:
    paths = [
        "app.py",
        "modules/demo/page.py",
        "Modules/demo/page.py",
        "review/2026.md",
        ".deploy/applied.json",
        "tests/fixtures/modules/demo_ok/demo_ok_page.py",
        "src/capa_simulation/module_api.py",
        "docs/modules.md",
    ]

    assert _core_tracked(paths) == [
        "app.py",
        "tests/fixtures/modules/demo_ok/demo_ok_page.py",
        "src/capa_simulation/module_api.py",
        "docs/modules.md",
    ]
    assert "modules/" in INTERNAL_ONLY_TOP_LEVEL
    assert all(entry == entry.lower() for entry in INTERNAL_ONLY_TOP_LEVEL)


def test_agents_does_not_name_modules_that_no_longer_exist() -> None:
    """파일별 책임(`docs/reference/files/`)과 규칙(`docs/rules/`)이 **없는 파일**을 가리키지 않는다.

    `test_documentation_inventory` 는 「모듈이 문서에 있나」 한 방향만 본다. 반대가 비어
    있었다 — 파일을 지웠는데 이름이 문서에 남으면 읽는 쪽이 없는 파일을 찾는다. 사내에서
    그 탐색은 되돌려 받을 수 없는 비용이다. 생성 색인 `docs/reference/module_index.md` 는
    추적 파일로만 쓰이므로 보지 않는다(색인이 최신인지는 등재 시험이 본다).
    """
    references = sorted((PROJECT_ROOT / "docs" / "reference" / "files").glob("*.md"))
    rules = sorted((PROJECT_ROOT / "docs" / "rules").glob("*.md"))
    assert references, "docs/reference/files/*.md 를 찾지 못했습니다."
    assert rules, "docs/rules/*.md 를 찾지 못했습니다."
    mentioned = sorted(
        {
            name
            for path in (*references, *rules)
            for name in re.findall(r"`([\w./-]+\.py)`", path.read_text(encoding="utf-8"))
        }
    )
    assert mentioned, "파일별 책임 · 규칙 문서에서 `.py` 이름을 하나도 모으지 못했습니다."

    tracked = set(_tracked("*.py"))
    basenames = {Path(path).name for path in tracked}
    # 등재는 전체 경로·줄인 표기·파일명 어느 쪽이어도 된다(정방향 검사와 같은 규칙).
    stale = [
        name
        for name in mentioned
        if name not in tracked
        and Path(name).name not in basenames
        and not any(path.endswith("/" + name) for path in tracked)
    ]

    assert not stale, (
        "파일별 책임 · 규칙 문서(docs/reference/files · docs/rules)가 실재하지 않는 파일을 "
        "가리킵니다. 파일을 지우거나 옮겼으면 같은 변경에서 문서도 고칩니다:\n" + "\n".join(stale)
    )


def test_no_source_module_is_left_unreferenced() -> None:
    """`src/` 에 아무도 쓰지 않는 모듈을 남기지 않는다.

    읽는 쪽은 그것이 살아 있는 코드인지 알 수 없어 일단 읽는다. 지울 것은 지워야 한다.
    """
    py_files = _core_tracked(_tracked("*.py"))
    sources = {path: (PROJECT_ROOT / path).read_text(encoding="utf-8") for path in py_files}

    orphans = []
    for path in py_files:
        if not path.startswith("src/capa_simulation/") or path.endswith("__init__.py"):
            continue
        dotted = path[len("src/") :].removesuffix(".py").replace("/", ".")
        module = Path(path).stem
        referenced = any(
            other != path and (dotted in text or f"import {module}" in text or f"{module}." in text)
            for other, text in sources.items()
        )
        if not referenced:
            orphans.append(path)

    assert not orphans, (
        "어디서도 쓰이지 않는 모듈이 있습니다. 쓰이는 곳이 생길 때까지 두지 말고 "
        "지우거나, 쓰는 곳을 같은 변경에서 만듭니다:\n" + "\n".join(orphans)
    )


def test_every_page_file_is_declared_in_navigation() -> None:
    """`app_pages/` 의 화면은 모두 `navigation` 에 등록돼 있다.

    전수 렌더 검사(`tests/test_all_pages_render.py`)는 목록을 `ALL_SPECS` 에서 받는다. 그래서
    **등록되지 않은 페이지는 애초에 검사 대상이 아니다** — 열리지 않는 화면이 아무 신호 없이
    저장소에 남고, 배포 ZIP 에는 실려 사내로 간다. 읽는 쪽은 그것이 살아 있는 화면인 줄 알고
    읽는다. 등록과 파일을 여기서 맞춰 둔다.

    반대 방향(선언에는 있는데 파일이 없다)도 같이 본다. 그쪽은 앱이 시작조차 못 한다.
    """
    import sys

    sys.path.insert(0, str(PROJECT_ROOT / "src"))
    from capa_simulation.navigation import ALL_SPECS

    declared = {spec.path for spec in ALL_SPECS}
    present = {path for path in _tracked("app_pages/*.py") if not path.endswith("__init__.py")}

    unregistered = sorted(present - declared)
    missing = sorted(declared - present)

    assert not unregistered, (
        "`navigation.py` 에 등록되지 않은 화면입니다. 사이드바에 올리거나 지웁니다 — "
        "둘 다 아니면 열 수 없는 화면이 배포본에 실립니다:\n" + "\n".join(unregistered)
    )
    assert not missing, (
        "선언에는 있는데 파일이 없습니다. 이 상태로는 앱이 시작하지 못합니다:\n"
        + "\n".join(missing)
    )


def test_the_top_level_stays_the_declared_set() -> None:
    """최상위에 정체불명 파일이 늘지 않는다.

    떠도는 파일은 대개 여기서 시작한다 — 임시 스크립트, 받아 둔 산출물, 실험 폴더.
    새 항목이 필요하면 위 목록을 함께 고치며 「왜 필요한가」를 정한다.
    """
    top = {path.split("/")[0] + ("/" if "/" in path else "") for path in _tracked()}

    unexpected = sorted(top - ALLOWED_TOP_LEVEL - INTERNAL_ONLY_TOP_LEVEL)
    vanished = sorted(ALLOWED_TOP_LEVEL - top)

    assert not unexpected, (
        "최상위에 선언되지 않은 항목이 있습니다. 정말 필요하면 "
        f"`ALLOWED_TOP_LEVEL` 에 함께 적습니다:\n{unexpected}"
    )
    assert not vanished, f"선언에는 있는데 저장소에 없는 항목입니다. 목록에서 지우세요:\n{vanished}"


def test_every_docs_file_is_reachable_from_somewhere() -> None:
    """`docs/` 의 문서는 어디선가 가리켜져야 한다.

    아무도 가리키지 않는 문서는 읽히지 않으면서 낡고, 낡은 채로 남아 읽는 쪽을 오도한다.
    """
    tracked = _core_tracked(_tracked())
    texts = {
        path: (PROJECT_ROOT / path).read_text(encoding="utf-8", errors="ignore") for path in tracked
    }

    unlinked = [
        path
        for path in tracked
        if path.startswith("docs/")
        and path.endswith(".md")
        and not any(
            other != path and (path in text or Path(path).name in text)
            for other, text in texts.items()
        )
    ]

    assert not unlinked, (
        "어디서도 가리켜지지 않는 문서입니다. 진입점(`CLAUDE.md`·`README.md`·`AGENTS.md`)"
        " 에서 링크하거나 지웁니다:\n" + "\n".join(unlinked)
    )


# 앱 실행 줄을 찾는 꼴. `streamlit run … app.py` 를 말로만 적은 산문(말줄임)은 걸리지 않는다.
_APP_LAUNCH_LINE = re.compile(r"-m streamlit run \S*app\.py")

# 포트 검사에서 빼는 문서(지금은 없다 — 명령 요약의 Windows 꼴 줄도 포트를 적는다).
_LAUNCH_PORT_EXEMPT: set[str] = set()


def test_documented_app_launch_lines_name_the_port() -> None:
    """문서가 따라 치게 하는 앱 실행 줄은 `--server.port` 를 적는다.

    포트를 빼면 Streamlit 은 그 포트가 막혔을 때 **알리지 않고** 다음 번호로 옮겨 서고, 늘 쓰는
    주소는 그 포트를 쥔 다른 것에 닿는다. 적으면 「Port … is not available」 로 멈춘다(런북 4-2).
    한 문서만 고치면 나머지 문서로 그 길이 다시 열리므로 추적 문서 전부를 본다.
    """
    missing = [
        f"{path}:{number}: {line.strip()}"
        # 사내 리뷰는 옛 명령을 옮겨 적는 기록이라 보지 않는다(사내만 깨지고 고칠 수도 없다).
        # 모듈 글도 담당자 몫이다.
        for path in _core_tracked(_tracked("*.md"))
        if path not in _LAUNCH_PORT_EXEMPT
        for number, line in enumerate(
            (PROJECT_ROOT / path).read_text(encoding="utf-8").splitlines(), start=1
        )
        if _APP_LAUNCH_LINE.search(line) and "--server.port" not in line
    ]

    assert not missing, (
        "포트를 적지 않은 앱 실행 줄입니다. `--server.port <번호>` 를 붙입니다"
        "(까닭은 `docs/internal_update_runbook.md` 4-2):\n" + "\n".join(missing)
    )


def _ignored(path: str) -> bool:
    """`.gitignore` 가 그 경로를 무시하는가(추적 여부와 상관없이 규칙만 본다)."""
    completed = subprocess.run(
        ["git", "check-ignore", "--no-index", "-q", path],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert completed.returncode in (0, 1), completed.stderr
    return completed.returncode == 0


def test_module_data_is_ignored_but_module_code_is_not() -> None:
    """모듈 데이터(`data/modules/<id>/`)는 git 밖이고, 모듈 코드(`modules/<id>/`)는 사내가
    커밋한다 — 무시되면 담당자 커밋이 비고 CD 이미지에 화면이 오르지 않는다."""
    assert _ignored("data/modules/demo/a.csv")
    assert _ignored("data/modules/demo/store.duckdb")
    assert not _ignored("modules/demo/page.py")
    assert not _ignored("modules/demo/module.json")
    assert not _ignored("tests/fixtures/modules/demo_ok/demo_ok_page.py")


def _ruff_rc(command: str, path: str, source: str) -> int:
    """저장소 설정으로 `ruff <command>` 가 그 경로의 글을 검사하면 1, 검사 밖이면 0 을 낸다."""
    extra = ["--check"] if command == "format" else []
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            command,
            *extra,
            "--no-cache",
            "--force-exclude",
            "--stdin-filename",
            path,
            "-",
        ],
        cwd=PROJECT_ROOT,
        input=source,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=120,
    )
    assert completed.returncode in (0, 1), completed.stderr
    return completed.returncode


@pytest.mark.parametrize(
    ("path", "checked"),
    [
        ("modules/demo_x/x.py", False),
        ("modules/demo_x/tests/test_demo_x_smoke.py", False),
        ("tests/fixtures/modules/demo_x/x.py", True),
        ("src/capa_simulation/modules/x.py", True),
    ],
)
def test_core_ruff_leaves_only_the_root_modules_folder_out(path: str, checked: bool) -> None:
    """코어 관문(`ruff check .`·`ruff format --check .`)은 뿌리의 `modules/` 만 빼고 본다.

    사내 4관문 수가 사외와 같아야 하고, 모듈은 `scripts/check_module.py` 가 경로를 직접 주어
    같은 규칙으로 따로 본다. 제외를 맨 `modules` 로 적으면 모든 깊이가 빠져 시험 견본까지 검사
    밖으로 나간다 — `./modules` 여야 한다(`pyproject.toml`).
    """
    assert _ruff_rc("check", path, "import os\n") == int(checked)
    assert _ruff_rc("format", path, "x=1\n") == int(checked)
