# Purpose: 사내 배포 ZIP 을 세트 규칙대로 만들어 금지·제외 파일을 검사하고 메일 조각으로 나눈다.

"""사내 배포 ZIP 만들기.

배포 세트는 `git ls-files` 전체에 운영에 필요한 몇 개를 더한 것이다. `tests/`·`scripts/` 도
넣는다 — 사내 PC 에서 단독으로 돌려 보고 검증할 수 있어야 한다.

**빼는 파일은 없다.** 사내 전용 `bigdataquery` 를 `requirements-company.txt` 로 옮긴 뒤로
`pyproject.toml` 과 `uv.lock` 이 사내·사외에서 같아졌다. 예전에는 사내 선언에만 Artifactory
인덱스가 손으로 들어가 있어 두 파일을 빼야 했고, 그래서 **의존성을 바꾸면 ZIP 만으로는 사내에
반영되지 않는** 예외가 있었다. 지금은 그 예외가 없다.

목록을 비운 채로 두는 이유는 다시 빼야 할 파일이 생겼을 때 규칙이 들어갈 자리를 남기기
위해서다 — 규칙이 주석으로만 있으면 다음 배포에서 조용히 어긋난다.

사용:

    .venv/bin/python scripts/build_deploy_package.py --out ~/projects/Deploy --stamp <STAMP>

목록은 `git ls-files` 에서 오고 내용은 작업 트리에서 읽는다. 그래서 추적 파일에 커밋하지 않은
수정이 있거나 HEAD 가 `origin/main` 과 다르면 멈춘다 — 송장의 커밋과 ZIP 내용이 어긋난 채로
나가지 않게 한다(`--no-tag` 시험 빌드는 알리기만 한다). 같은 stamp 의 태그 `deploy/<stamp>` 가
이미 있어도 ZIP 을 쓰기 전에 멈춘다 — 확인한 ZIP 을 덮지 않는다. 런북 7장은 그 배포 하나의
안내라 stamp 선언·자리표·화면 확인 수(압축본 기대 `A n` 과 `check_deploy_screens.py` 항목 수)가
이번 빌드와 어긋나면 시험 빌드부터 멈춘다.

**나누기는 다 만든 ZIP 에 한 걸음 더 하는 일이다**(`--split <ZIP>`). 메일 한 통에 붙지 않는
ZIP 을 바이트째 `<stamp>.zip.001` · `.002` … 로 자르고 ZIP 전체 · 조각마다 sha256 을 찍는다.
조각 수는 크기로 정한다 — 조각마다 `MAX_PIECE_BYTES` 이하가 되는 가장 적은 수이고, ZIP 이 그
이하면 나누지 않고 그렇다고만 찍는다(`--parts N` 이 그 수를 덮는다).
곁에 조각 메일마다 같은 본문 파일 `<stamp>.zip.mail.txt`(사내 합치기 두 줄 · 끝 줄 ZIP sha256 —
CRLF)도 쓴다 — 사용자가 메모장에서 열어 메일 본문에 통째로 붙여, 긴 합치기 줄을 터미널 화면에서
복사하다 줄바꿈에 끊기지 않게 한다.
ZIP · 송장 · 태그는 건드리지 않고 git · 런북도 보지 않는다 — 확인을 마치고 태그까지 단 ZIP 은
다시 만들 수 없으므로(같은 stamp 태그에서 멈추고, 다시 만들면 `built_at` 이 바뀌어 바이트가
달라진다) 그 ZIP 을 그대로 자른다. 사내는 조각을 한 줄로 이어(`cmd /c copy /b`) 원래 ZIP 으로
되돌린 뒤 지금처럼 적용한다(런북 2-1).

    .venv/bin/python scripts/build_deploy_package.py --split ~/projects/Deploy/<STAMP>.zip

사외 빌드 자리는 데스크탑 WSL 이다 — 런북 수치 재기부터 ZIP 전달까지는
`docs/wsl_dev_environment.md` 5장.

**새 화면 결과물(`frontend/release/`)을 싣는 판은 빌드 전에 결과물 검사를 한 번 더 본다**
(`check_frontend_release.problems` — 지문 목록 = 디스크 · 바깥 주소 · 소스 지도 · 라이선스 · 접두).
CI 는 병합을 막지 않고 이 빌더는 CI 를 보지 않으므로 ZIP 을 만드는 순간의 마지막 문이 여기다.
결과물도 지문 목록도 없는 판(지금 앱만 싣는 main)은 볼 것이 없어 그대로 지난다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path

# Windows 콘솔은 cp949 라 그냥 두면 이 스크립트의 한글 안내가 `UnicodeEncodeError` 로
# 죽는다 — ZIP 은 이미 만들어진 뒤라 더 나쁘다.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# ZIP 안에 함께 넣는 송장. 사내는 이것을 읽어 **무엇을 받았는지** 안다 — 파일만 보내면
# 어느 커밋인지, 온전히 왔는지, 무엇이 달라졌는지 알 길이 없다.
MANIFEST_NAME = "DEPLOY_MANIFEST.json"
# 매니페스트 형식이 바뀌면 올린다. 사내 적용기가 읽을 수 있는지 이 값으로 가른다.
MANIFEST_VERSION = 1
# 배포마다 남기는 태그. 다음 배포가 「직전 배포 이후 무엇이 바뀌었나」를 여기서 구한다.
DEPLOY_TAG_PREFIX = "deploy/"

# 사내에만 있는 자리. 여기에 해당하는 경로는 **보내지도 않고 지우지도 않는다** —
# 리뷰 기록과 적용 이력은 사내가 만든 것이라 사외 배포가 건드리면 안 된다. `modules/` 는
# 모듈 자리다(모델 2 — 정본이 사내라 사외에는 그 폴더가 없다. 시험 견본은
# `tests/fixtures/modules/`). 사외에 추적되면 빌드가 멈춘다. **전부 소문자로 적는다** — 대조가
# `lower()` 를 거친다(`apply_deploy_package.is_preserved` 와 같은 꼴 — `Modules/…` 도 잡는다).
INTERNAL_ONLY_PREFIXES: tuple[str, ...] = ("review/", ".deploy/", ".claude/", "modules/")

# `git ls-files` 에 없지만 보내야 하는 파일. **지금은 비어 있다.**
#
# 한때 여기에 `data/input/RQ_DISPLAY_ORDER.csv` 가 있었다. 두 가지가 잘못이었다.
# ① 그 파일에는 실제 고객명·제품명·공정명이 들어 있고 배포는 메일로 나간다 — `.gitignore`
#    가 일부러 뺀 값을 첨부로 내보내는 길이 된다.
# ② **데이터 정본은 사내다.** 보내면 사내가 실데이터로 만든 표시순서를 사외 개발 PC 의
#    사본이 매 적용마다 덮는다. 무시 파일이라 덮이면 `git checkout -- .` 로도 돌아오지
#    않는다. 지금 적용기는 그런 항목이 든 ZIP 을 풀기 전에 멈추지만(`member_problems`),
#    사내에서 도는 것은 사내가 적용 전에 가진 판이라 그 거절이 없는 옛 판일 수 있다.
# 표시순서 부트스트랩은 `config/bootstrap_display_order.json` 이 맡고, 사내는 이미 자기
# 사본을 갖고 있다.
EXTRA_FILES: tuple[str, ...] = ()

# 추적되지만 보내지 않는 파일. 지금은 비어 있다 — 사내 전용 패키지를
# `requirements-company.txt` 로 뺀 뒤로 선언과 잠금이 양쪽에서 같아졌다.
EXCLUDED_FILES: frozenset[str] = frozenset()

# 들어가면 안 되는 것. `git ls-files` 로 시작하므로 보통은 걸릴 일이 없지만, 한 번 새면
# 되돌릴 수 없는 종류라(실데이터·비밀값) 보내기 전에 다시 본다.
FORBIDDEN_SUFFIXES: tuple[str, ...] = (
    ".xlsb",
    ".xlsx",
    ".xlsm",
    ".duckdb",
    ".db",
    ".wal",
    ".sync.json",
    # 키 · 인증서 파일. 통합인증의 서명 인증서는 환경변수로만 받는다 — 파일로 저장소에 들어오면
    # (특히 개인키) 메일 배포로 새어 되돌릴 수 없다. 공개키 인증서도 사내 값이라 싣지 않는다.
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".cer",
    ".crt",
    ".der",
    ".jks",
)
# `sync_generation.json` 은 두 DB 의 게시 상태 파일이다 — `.sync.json` 사이드카와 같이 싣지 않는다.
FORBIDDEN_NAMES: tuple[str, ...] = (".env", "secrets.toml", "sync_generation.json")
# `data/input/` 이 여기 있는 것은 위 `EXTRA_FILES` 의 결정을 규칙으로 못 박은 것이다 —
# 그 아래는 실데이터 자리이므로 무엇이 들어오든 보내지 않는다(`.gitkeep` 만 예외).
# `data/modules/` 는 모듈 데이터 자리다(git·이미지 밖).
FORBIDDEN_PREFIXES: tuple[str, ...] = (
    "data/input/",
    "data/output/",
    "data/temp/",
    "data/modules/",
)

# 위 폴더 아래여도 보내는 파일. 빈 폴더를 만들어 두는 자리표이지 데이터가 아니다.
PLACEHOLDER_NAMES: tuple[str, ...] = (".gitkeep",)


def tracked_files(root: Path) -> list[str]:
    """`git ls-files` 결과. 경로 구분자는 git 이 쓰는 `/` 그대로 둔다."""
    completed = subprocess.run(
        # 기본 quotePath 는 한글 경로를 `"docs/\354…"` 처럼 따옴표·8진수로 내어 그 파일을 못 읽는다.
        ["git", "-c", "core.quotePath=false", "ls-files"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def deploy_set(tracked: Iterable[str], *, extras: Sequence[str] = EXTRA_FILES) -> list[str]:
    """보낼 파일 목록. 제외 목록을 빼고 추가 파일을 더한 뒤 한 번만 남긴다."""
    selected = [path for path in tracked if path not in EXCLUDED_FILES]
    for extra in extras:
        if extra not in selected:
            selected.append(extra)
    return sorted(set(selected))


def forbidden_entries(paths: Iterable[str]) -> list[str]:
    """배포하면 안 되는 경로. 빈 목록이어야 보낼 수 있다."""
    flagged: list[str] = []
    for path in paths:
        lowered = path.lower()
        name = lowered.rsplit("/", 1)[-1]
        if name in PLACEHOLDER_NAMES:
            continue
        if (
            lowered.endswith(FORBIDDEN_SUFFIXES)
            or name in FORBIDDEN_NAMES
            or lowered.startswith(FORBIDDEN_PREFIXES)
        ):
            flagged.append(path)
    return flagged


def git_output(root: Path, *args: str) -> str:
    """git 한 줄 실행. 실패하면 빈 문자열 — 태그가 하나도 없는 첫 배포가 정상이다."""
    completed = subprocess.run(
        # 경로를 내는 호출(변경 목록·추적 안 된 파일)이 한글 이름을 원래 철자로 받도록 인용을 끈다.
        ["git", "-c", "core.quotePath=false", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.strip() if completed.returncode == 0 else ""


# 보낸 ZIP 이 가리키는 커밋은 원격에도 있어야 한다. 사내 리뷰가 그 커밋을 부르면 사외가
# 언제든 다시 꺼내 볼 수 있어야 하고, 다음 배포의 변경 목록도 그 위에서 구한다.
UPSTREAM_REF = "origin/main"


def source_problems(root: Path, *, upstream: str = UPSTREAM_REF) -> list[str]:
    """ZIP 내용이 HEAD(= 푸시한 커밋)와 같다고 말할 수 없게 만드는 것. 빈 목록이어야 보낸다.

    목록은 `git ls-files` 에서 오지만 내용은 작업 트리에서 읽으므로(`file_digests`·
    `build_archive`) 커밋하지 않은 수정은 ZIP 에 실리고, 송장의 `commit` 은 그 수정이 없는
    HEAD 를 가리킨다. 사내 리뷰가 그 커밋으로 재현하려 하면 같은 코드가 아니다.
    """
    problems: list[str] = []
    dirty = git_output(root, "status", "--porcelain", "--untracked-files=no").splitlines()
    if dirty:
        listed = ", ".join(line.strip() for line in dirty[:5])
        more = f" 외 {len(dirty) - 5}개" if len(dirty) > 5 else ""
        problems.append(f"추적 파일에 커밋하지 않은 수정이 {len(dirty)}개 있습니다: {listed}{more}")
    head = git_output(root, "rev-parse", "--verify", "--quiet", "HEAD")
    remote = git_output(root, "rev-parse", "--verify", "--quiet", f"{upstream}^{{commit}}")
    if not remote:
        problems.append(
            f"{upstream} 가지를 찾지 못했습니다 — 원격에 올린 커밋인지 가릴 수 없습니다."
        )
    elif head != remote:
        counts = git_output(root, "rev-list", "--left-right", "--count", f"{upstream}...HEAD")
        behind, _, ahead = counts.partition("\t")
        problems.append(
            f"HEAD({head[:7]})가 {upstream} 가지({remote[:7]})와 다릅니다 — "
            f"앞선 커밋 {ahead or '?'} · 뒤진 커밋 {behind or '?'}. "
            "main 을 푸시한 뒤 다시 만듭니다."
        )
    return problems


def untracked_entries(root: Path) -> list[str]:
    """추적도 무시도 되지 않는 파일. ZIP 에 실리지 않으므로 막지 않고 알리기만 한다.

    새 모듈을 `git add` 하지 않은 채 빌드하면 이 목록에만 나타나고 ZIP 에서는 빠진다.
    """
    listed = git_output(root, "ls-files", "--others", "--exclude-standard")
    return [line.strip() for line in listed.splitlines() if line.strip()]


def previous_deploy_tag(root: Path, *, before: str) -> str:
    """직전 배포 태그. 이름이 `deploy/YYYYMMDDHHMM` 이라 사전순이 곧 시간순이다.

    이번 stamp(`before`) 이상인 태그는 직전이 아니다 — 같은 stamp 로 남은 태그를 고르면
    송장이 자기 자신과 견주고, 지우지 않은 더 늦은 시험 태그를 고르면 기준이 미래가 된다.
    """
    bound = f"{DEPLOY_TAG_PREFIX}{before}"
    listed = git_output(root, "tag", "--list", f"{DEPLOY_TAG_PREFIX}*")
    tags = sorted(tag for line in listed.splitlines() if (tag := line.strip()) and tag < bound)
    return tags[-1] if tags else ""


def change_entries(root: Path, previous_tag: str) -> dict[str, list[str]]:
    """직전 배포 이후 무엇이 바뀌었나. **손으로 적지 않고 git 이 만든다.**

    손으로 적은 목록은 실제와 어긋날 수 있고, 어긋나면 사내가 그 틀린 기준으로 판단한다.
    """
    if not previous_tag:
        return {}
    listed = git_output(root, "diff", "--name-status", f"{previous_tag}..HEAD")
    changes: dict[str, list[str]] = {}
    for line in listed.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        # 이름이 바뀐 항목은 `R100\told\tnew` 로 온다. 옛 이름은 삭제, 새 이름은 추가로 편다.
        status = parts[0][:1]
        if status == "R" and len(parts) >= 3:
            changes.setdefault("D", []).append(parts[1])
            changes.setdefault("A", []).append(parts[2])
            continue
        changes.setdefault(status, []).append(parts[1])
    return {status: sorted(paths) for status, paths in sorted(changes.items())}


def file_digests(root: Path, paths: Iterable[str]) -> dict[str, str]:
    """보내는 파일마다 sha256. 사내가 적용 뒤 이걸로 전량 대조한다."""
    digests: dict[str, str] = {}
    for path in paths:
        digest = hashlib.sha256((root / path).read_bytes()).hexdigest()
        digests[path] = f"sha256:{digest}"
    return digests


def build_manifest(root: Path, paths: Sequence[str], *, stamp: str) -> dict[str, object]:
    """ZIP 에 함께 넣는 송장."""
    previous_tag = previous_deploy_tag(root, before=stamp)
    return {
        "manifest_version": MANIFEST_VERSION,
        "stamp": stamp,
        "zip_name": f"{stamp}.zip",
        "built_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "commit": git_output(root, "rev-parse", "HEAD"),
        "commit_subject": git_output(root, "log", "-1", "--format=%s"),
        "previous_deploy": previous_tag.removeprefix(DEPLOY_TAG_PREFIX),
        "previous_commit": git_output(root, "rev-parse", previous_tag) if previous_tag else "",
        "changes": change_entries(root, previous_tag),
        # 보내지 않지만 **사내 것을 남겨야 하는** 파일. 적용기가 이 목록을 보고 지우지
        # 않는다 — 없으면 사내 Artifactory 인덱스와 락이 적용 때마다 사라진다.
        "kept_on_target": sorted(EXCLUDED_FILES),
        "hygiene": hygiene_report(root, paths),
        "file_count": len(paths),
        "files": file_digests(root, paths),
    }


def hygiene_report(root: Path, paths: Sequence[str]) -> dict[str, object]:
    """막지 않고 **알리기만** 하는 위생 수치.

    판정이 명확한 것(고아 모듈·없는 파일 참조·정체불명 최상위 파일)은 이미
    `tests/test_repository_hygiene.py` 가 막는다. 여기 담는 것은 그 반대 — 옳고 그름이
    없어 검사로 만들 수 없지만 **조용히 자라는** 것들이다.

    문서는 지우는 사람이 없으면 늘기만 한다. 늘어난 문서는 읽는 쪽의 비용이고, 사내는 쓸
    수 있는 양이 적어 그 비용이 먼저 나타난다. 숫자를 송장에 실어 사내 리뷰가 추세를 보게
    한다 — 배포를 막을 일은 아니다.
    """
    documents = sorted(path for path in paths if path.endswith(".md"))
    lines = {
        path: len((root / path).read_text(encoding="utf-8", errors="ignore").splitlines())
        for path in documents
    }
    return {
        "tracked_files": len(paths),
        "document_count": len(documents),
        "document_lines": sum(lines.values()),
        "largest_documents": [
            {"path": path, "lines": count}
            for path, count in sorted(lines.items(), key=lambda item: -item[1])[:5]
        ],
    }


def frontend_release_problems(root: Path) -> list[str]:
    """새 화면 결과물 검사(Node 없음) — 빈 목록이면 통과(결과물이 없는 판도 빈 목록)."""
    from check_frontend_release import problems

    return problems(root)


def internal_only_entries(paths: Iterable[str]) -> list[str]:
    """사내 전용 자리를 침범하는 경로. 하나라도 있으면 사내 기록·모듈을 덮는다.

    대소문자를 가리지 않는다 — 사외에 `Modules/…` 가 커밋돼도 사내 Windows 에서는 같은 폴더다.
    """
    return sorted(path for path in paths if path.lower().startswith(INTERNAL_ONLY_PREFIXES))


def build_archive(
    root: Path,
    paths: Sequence[str],
    destination: Path,
    *,
    manifest: Mapping[str, object] | None = None,
) -> int:
    """ZIP 을 만들고 넣은 항목 수를 돌려준다. 없는 파일은 그 자리에서 멈춘다.

    매니페스트는 자기 자신을 해시하지 않으므로 `files` 에 들어가지 않는다.
    """
    missing = [path for path in paths if not (root / path).is_file()]
    if missing:
        raise FileNotFoundError(f"배포 세트에 없는 파일이 있습니다: {', '.join(missing[:5])}")
    if MANIFEST_NAME in paths:
        raise ValueError(f"배포 세트에 {MANIFEST_NAME} 이 있습니다 — 송장과 이름이 부딪힙니다.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(root / path, arcname=path)
        if manifest is not None:
            archive.writestr(
                MANIFEST_NAME,
                json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True),
            )
    return len(paths)


# 런북 7장은 **그 배포 하나**를 위한 안내다. 첫 줄이 자기 stamp 를 선언한다.
RUNBOOK = Path("docs/internal_update_runbook.md")
RUNBOOK_STAMP_PATTERN = re.compile(r"이 절은 stamp `(\d{12})` 배포용이다")


def runbook_stamp_mismatch(stamp: str) -> bool:
    """런북 7장이 다른 배포를 가리키면 막는다. 막는 쪽이 옳다는 근거가 있다.

    2026-09-23 배포(`202609231559`)가 7장의 stamp 를 `202609210815` 로 둔 채 나갔다.
    내용은 그 배포 기준으로 이미 갱신돼 있었는데 헤더만 남아, **사내가 「이 절은 내 것이
    아니다」로 읽을 수 있는 상태**로 도착했다(사내 리뷰 지적). 7장 스스로가 「stamp 가
    다르면 네 것이 아니다」라고 적어 두었으므로 이 어긋남은 안내를 통째로 무력화한다.

    경고가 아니라 **실패**로 둔다. 빌드는 다시 하면 되지만, 잘못된 안내가 실린 ZIP 은
    이미 메일로 나간 뒤다.
    """
    path = PROJECT_ROOT / RUNBOOK
    if not path.exists():
        return False
    found = RUNBOOK_STAMP_PATTERN.search(path.read_text(encoding="utf-8"))
    if found is None:
        print(f"{RUNBOOK} 7장에서 stamp 선언을 찾지 못했습니다.", file=sys.stderr)
        print("  형식: 이 절은 stamp `YYYYMMDDHHMM` 배포용이다", file=sys.stderr)
        return True
    declared = found.group(1)
    if declared == stamp:
        return False
    print(f"{RUNBOOK} 7장이 다른 배포를 가리킵니다.", file=sys.stderr)
    print(f"  7장 선언 {declared} · 지금 만드는 것 {stamp}", file=sys.stderr)
    print("  7장을 이번 배포 기준으로 고치고 그 stamp 를 --stamp 로 넘기세요.", file=sys.stderr)
    print(
        "  **stamp 를 먼저 정하고** 문서에 적은 뒤 빌드합니다 — 순서를 바꾸면 또 어긋납니다.",
        file=sys.stderr,
    )
    return True


# 7장 초안의 자리표. 배포 때 stamp 와 사내 흉내 적용에서 잰 값으로 바꾼다.
RUNBOOK_PLACEHOLDERS = ("<STAMP>", "{APPLY_FACTS}")


def leftover_placeholders(text: str) -> dict[str, int]:
    """런북 글에 남은 자리표와 그 수. 없으면 빈 사전이다."""
    return {mark: text.count(mark) for mark in RUNBOOK_PLACEHOLDERS if mark in text}


def runbook_placeholders_left() -> bool:
    """7장 자리표가 하나라도 남았으면 막는다.

    stamp 선언 대조는 머리의 한 곳만 본다. 리뷰 문서 이름·기준선 이름의 stamp 자리표와 적용 수치
    자리표가 남은 채 나가면 사내 에이전트가 `review/<STAMP>.md` 같은 이름을 그대로 쓴다.
    """
    path = PROJECT_ROOT / RUNBOOK
    if not path.exists():
        return False
    left = leftover_placeholders(path.read_text(encoding="utf-8"))
    if not left:
        return False
    print(f"{RUNBOOK} 에 채우지 않은 자리표가 남았습니다.", file=sys.stderr)
    for mark, count in left.items():
        print(f"  {mark} {count}곳", file=sys.stderr)
    return True


# 7장 압축본 기대의 화면 확인 수(`A n = 기록 n + 미기록 0 + 안함 0`)와 화면 확인 스크립트의 항목
# 선언(`ITEMS` 의 `Item("키", …)` 줄). 스크립트를 부르지 않고 글로 센다 — 앱 모듈을 불러오지 않는다.
SCREENS_SCRIPT = Path("scripts/check_deploy_screens.py")
SCREEN_ITEMS_PATTERN = re.compile(
    r"^ITEMS: tuple\[Item, \.\.\.\] = \((?P<body>.*?)^\)$", re.S | re.M
)
SCREEN_ITEM_PATTERN = re.compile(r'^\s+Item\("[^"]+"', re.M)
SCREEN_COUNT_PATTERN = re.compile(r"`A (\d+) = 기록 \1 \+ 미기록 0 \+ 안함 0`")


def screen_item_count(root: Path) -> int | None:
    """화면 확인 스크립트가 선언한 항목 수(`--list` 줄 수와 같다). 스크립트나 선언이 없으면 None."""
    path = root / SCREENS_SCRIPT
    if not path.exists():
        return None
    found = SCREEN_ITEMS_PATTERN.search(path.read_text(encoding="utf-8"))
    return None if found is None else len(SCREEN_ITEM_PATTERN.findall(found.group("body")))


def runbook_screen_count_mismatch() -> bool:
    """런북 7장의 화면 확인 수 기대가 스크립트 항목 수와 다르면 막는다.

    7장은 그 배포의 기록이라 배포 뒤에 더한 항목은 다음 배포 7장이 싣는다(`docs/TODO.md` 「다음
    배포 — 화면 확인 항목」). 시험(`tests/test_check_deploy_screens.py`)은 그 사이를 허락해 7장이
    `ITEMS` 의 앞머리이기만 하면 통과한다 — 그래서 7장을 고치지 않은 채 다음 배포를 빌드해도 관문이
    막지 않았다(2026-10-26 리뷰). stamp 대조와 같은 자리에서 막는다: 사내는 7장의 `A n` 을 기대로
    받아 적으므로 수가 어긋난 ZIP 은 「미기록」 이 아닌 칸을 기대 밖으로 센다.
    """
    count = screen_item_count(PROJECT_ROOT)
    path = PROJECT_ROOT / RUNBOOK
    if count is None or not path.exists():
        return False
    text = path.read_text(encoding="utf-8")
    chapter = text.split("\n## 7. ", 1)[-1].split("\n## 8. ", 1)[0]
    expected = {int(total) for total in SCREEN_COUNT_PATTERN.findall(chapter)}
    if expected == {count}:
        return False
    print(f"{RUNBOOK} 7장의 화면 확인 수가 스크립트와 다릅니다.", file=sys.stderr)
    shown = ", ".join(str(value) for value in sorted(expected)) or "없음"
    print(
        f"  7장 `A n = 기록 n + 미기록 0 + 안함 0` 의 n {shown} · {SCREENS_SCRIPT} {count}개",
        file=sys.stderr,
    )
    print(
        "  7장 A 표 · 압축본 기대를 `check_deploy_screens.py --list` 와 같게 고친 뒤 빌드합니다"
        "(배포 뒤 더한 항목은 docs/TODO.md 「다음 배포 — 화면 확인 항목」).",
        file=sys.stderr,
    )
    return True


# 메일 조각. 이름은 `<ZIP 이름>.001` 꼴 — 사내 Windows 에서 이름 차례대로
# `cmd /c copy /b` 로 잇는다. 본문 파일은 `<ZIP 이름>.mail.txt` — 서피스 메모장에서 그대로
# 열리게 CRLF.
# 조각 하나의 상한(바이트). 지난 배포에서 메일 한 통에 붙여 보낸 조각 크기다 — 메일 한도 수 자체는
# 저장소에 적지 않으므로(주소와 같은 자리 — `docs/wsl_dev_environment.md` 5장 4) 한 통으로 보낸 적이
# 있는 크기를 넘지 않게 한다. 조각 수는 조각마다 이 값 이하가 되는 가장 적은 수(`piece_count`)이고
# `--parts` 가 덮는다.
MAX_PIECE_BYTES = 14_226_096
PIECE_DIGITS = 3
MAX_PARTS = 10**PIECE_DIGITS - 1
MAIL_BODY_SUFFIX = ".mail.txt"
_READ_CHUNK = 1 << 20


class SplitProblem(ValueError):
    """나누지 못하는 까닭. 조각을 하나도 쓰기 전에 멈춘다(이어 본 해시가 다를 때만 쓴 뒤)."""


def piece_names(zip_name: str, parts: int) -> list[str]:
    """조각 파일 이름 — `<ZIP 이름>.001` 부터 차례대로."""
    return [f"{zip_name}.{index:0{PIECE_DIGITS}d}" for index in range(1, parts + 1)]


def piece_sizes(total: int, parts: int) -> list[int]:
    """조각마다의 바이트 수. 앞 조각이 많아야 1바이트 더 크다 — 가장 큰 조각을 되도록 작게."""
    quotient, remainder = divmod(total, parts)
    return [quotient + (1 if index < remainder else 0) for index in range(parts)]


def piece_count(total: int, limit: int) -> int:
    """조각마다 `limit` 바이트 이하가 되는 가장 적은 조각 수(올림 나눗셈 — 1 이면 나누지 않는다).

    고르게 나누므로(`piece_sizes`) 가장 큰 조각은 ⌈total / 수⌉ 이고, 수가 ⌈total / limit⌉ 이면
    total ≤ 수 × limit 이라 그 값은 limit 을 넘지 않는다.
    """
    if limit < 1:
        raise SplitProblem(f"조각 상한은 1 바이트 이상입니다(상한 {limit:,})")
    return max(1, -(-total // limit))


def combine_line(zip_name: str, parts: int) -> str:
    """사내에서 조각을 원래 ZIP 으로 잇는 한 줄(PowerShell 창 — 맨 `copy` 는 `Copy-Item` 이라
    `/b` · `+` 를 모른다). `/b` 가 없으면 `+` 잇기가 글 모드라 `0x1A` 에서 끊고 끝에 붙인다.
    `/y` 는 다시 받아 다시 칠 때 덮을지 묻지 않게 한다.
    """
    return f"cmd /c copy /y /b {'+'.join(piece_names(zip_name, parts))} {zip_name}"


def merge_lines(zip_name: str, parts: int) -> list[str]:
    """사내 PowerShell 창에 붙일 두 줄 — 잇기 · 이은 ZIP 해시.

    찍는 `사내` 줄과 메일 본문 파일이 이 한 곳에서 온다.
    """
    return [combine_line(zip_name, parts), f"(Get-FileHash {zip_name}).Hash"]


def mail_body_path(archive: Path) -> Path:
    """조각 메일마다 같은 본문 파일 — ZIP 곁 `<ZIP 이름>.mail.txt`."""
    return archive.with_name(archive.name + MAIL_BODY_SUFFIX)


def mail_body(zip_name: str, parts: int, whole_sha256: str) -> bytes:
    """메일 본문 파일의 바이트 — 사내 합치기 두 줄과 끝 줄 ZIP 전체 sha256, 줄마다 CRLF(메모장).

    빌더가 아는 것만 싣는다 — 지난 본문 한 줄 · 주소는 사용자가 메일에서 그 위에 쓴다. 글자는
    ASCII 뿐이라 메모장 인코딩을 타지 않는다.
    """
    return "".join(f"{line}\r\n" for line in [*merge_lines(zip_name, parts), whole_sha256]).encode(
        "ascii"
    )


def sha256_of(paths: Sequence[Path]) -> str:
    """파일들을 차례대로 이은 바이트의 sha256(16진 소문자 — `sha256sum` 꼴)."""
    digest = hashlib.sha256()
    for path in paths:
        with path.open("rb") as handle:
            while chunk := handle.read(_READ_CHUNK):
                digest.update(chunk)
    return digest.hexdigest()


def leftover_pieces(archive: Path) -> list[Path]:
    """같은 ZIP 의 지난 조각과 본문 파일. 남은 채 나누면 새 두 조각 곁에 옛 `.003` 이 섞여
    사내가 셋을 잇고, 옛 본문 파일은 옛 조각 수의 합치기 줄을 싣는다. 나누지 않는 판(메일 한
    통)에서도 남으면 `scp <ZIP>.*` 가 옛 조각 · 본문 파일을 함께 넘긴다.
    """
    pattern = f"{archive.name}.{'[0-9]' * PIECE_DIGITS}"
    body = mail_body_path(archive)
    return sorted([*archive.parent.glob(pattern), *([body] if body.exists() else [])])


def split_archive(
    archive: Path, parts: int | None = None, *, limit: int | None = None
) -> list[Path]:
    """다 만든 ZIP 을 `parts` 조각으로 바이트째 나눠 ZIP 곁에 쓰고 조각 경로를 돌려준다.

    `parts` 를 주지 않으면 조각마다 `limit`(기본 `MAX_PIECE_BYTES`) 이하가 되는 가장 적은 수로
    정하고, 그 수가 1 이면(ZIP 이 상한 이하 — 메일 한 통) 아무것도 쓰지 않고 빈 목록을 돌려준다.
    같은 ZIP 의 지난 조각 · 본문 파일(`leftover_pieces`)이 남아 있으면 나누든 안 나누든 쓰기 전에
    멈춘다. ZIP 은 읽기만 한다. 쓴 조각을 차례대로 다시 읽어 이은 해시가 ZIP 해시와 같아야 그 곁에
    메일 본문 파일(`mail_body_path`)을 쓰고 끝난다.
    """
    if not archive.is_file():
        raise SplitProblem(f"ZIP 이 없습니다: {archive}")
    if archive.suffix.lower() != ".zip":
        raise SplitProblem(f"이름이 .zip 으로 끝나는 배포 ZIP 만 나눕니다: {archive.name}")
    if not zipfile.is_zipfile(archive):
        raise SplitProblem(f"ZIP 으로 읽히지 않습니다: {archive}")
    total = archive.stat().st_size
    if parts is None:
        parts = piece_count(total, MAX_PIECE_BYTES if limit is None else limit)
    elif parts < 2:
        raise SplitProblem(
            "조각 수는 2 이상입니다 — 한 통에 들면 나누지 않고 ZIP 을 그대로 보냅니다"
            f"(--parts {parts})"
        )
    if parts > MAX_PARTS:
        raise SplitProblem(f"조각 수가 너무 많습니다(조각 {parts}개 · 많아야 {MAX_PARTS})")
    if parts > total:
        raise SplitProblem(f"ZIP 바이트 수보다 조각이 많습니다(크기 {total:,} · --parts {parts})")
    leftovers = leftover_pieces(archive)
    if leftovers:
        listed = ", ".join(path.name for path in leftovers)
        raise SplitProblem(
            f"지난 조각 · 본문 파일이 남아 있습니다 — 지운 뒤 다시 나눕니다: {listed}"
        )
    if parts == 1:
        return []

    pieces = [archive.with_name(name) for name in piece_names(archive.name, parts)]
    with archive.open("rb") as source:
        for piece, size in zip(pieces, piece_sizes(total, parts), strict=True):
            with piece.open("xb") as target:
                left = size
                while left:
                    chunk = source.read(min(_READ_CHUNK, left))
                    if not chunk:
                        raise SplitProblem(f"ZIP 을 읽다가 끝이 먼저 왔습니다: {piece.name}")
                    target.write(chunk)
                    left -= len(chunk)
    whole = sha256_of([archive])
    if sha256_of(pieces) != whole:
        raise SplitProblem(
            "조각을 이은 해시가 ZIP 과 다릅니다 — 조각을 지우고 다시 나눕니다: "
            + ", ".join(piece.name for piece in pieces)
        )
    with mail_body_path(archive).open("xb") as target:
        target.write(mail_body(archive.name, parts, whole))
    return pieces


def split_main(archive: Path, parts: int | None = None) -> int:
    """`--split` — 조각과 메일 본문 파일을 쓰고, 보고에 옮길 크기 · 해시와 사내 합치기 줄을
    찍는다. 조각 수를 주지 않았는데 ZIP 이 상한 이하면 쓰지 않고 그렇다고만 찍는다(종료 0) —
    지난 조각 · 본문 파일이 남아 있으면 그때도 멈춘다(종료 1).
    """
    limit = MAX_PIECE_BYTES
    try:
        pieces = split_archive(archive, parts, limit=limit)
    except (SplitProblem, OSError) as problem:
        print("나누지 않았습니다.", problem, file=sys.stderr)
        return 1
    size = archive.stat().st_size
    print(f"ZIP   {archive} ({size:,} bytes) sha256 {sha256_of([archive])}")
    if not pieces:
        print(
            f"나눔 없음  ZIP 크기 {size:,} bytes ≤ 조각 상한 {limit:,} bytes — 메일 한 통."
            " 조각 · 본문 파일을 쓰지 않았습니다(ZIP 을 그대로 보냅니다)."
        )
        return 0
    how = "--parts" if parts is not None else f"조각마다 상한 {limit:,} bytes 이하"
    print(f"조각 수  {len(pieces)} ({how})")
    largest = max(piece.stat().st_size for piece in pieces)
    if largest > limit:
        print(
            f"주의  가장 큰 조각 {largest:,} bytes > 조각 상한 {limit:,} bytes — 메일 한 통으로"
            " 보낸 적이 없는 크기입니다(조각 · 본문 파일을 지우고 --parts 를 늘리거나 빼고 다시"
            " 나눕니다)."
        )
    for index, piece in enumerate(pieces, start=1):
        print(
            f"조각 {index}/{len(pieces)}  {piece.name} ({piece.stat().st_size:,} bytes) "
            f"sha256 {sha256_of([piece])}"
        )
    print(f"이음  조각 {len(pieces)}개를 이름 차례대로 이은 sha256 = ZIP sha256 (확인함)")
    for line in merge_lines(archive.name, len(pieces)):
        print(f"사내  {line}")
    print(
        f"본문  {mail_body_path(archive)} "
        "(조각 메일마다 같음 — 위 사내 두 줄 · 끝 줄 ZIP sha256, CRLF)"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="사내 배포 ZIP 을 만든다.")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="ZIP 을 둘 폴더. 파일 이름은 `YYYYMMDDHHMM.zip` 으로 짓는다.",
    )
    parser.add_argument(
        "--stamp",
        default=None,
        help="파일 이름에 쓸 시각. 생략하면 지금 시각을 쓴다.",
    )
    parser.add_argument(
        "--list-only",
        action="store_true",
        help="ZIP 을 만들지 않고 보낼 목록만 출력한다.",
    )
    parser.add_argument(
        "--no-tag",
        action="store_true",
        help=(
            "배포 태그를 남기지 않는다. 시험 삼아 만들어 볼 때만 쓴다 — "
            "커밋·푸시 검사는 알리기만 한다."
        ),
    )
    parser.add_argument(
        "--split",
        type=Path,
        default=None,
        metavar="ZIP",
        help=(
            "다 만든 ZIP 을 메일 조각(`<ZIP>.001` …)으로 나누고 sha256 을 찍으며, "
            "조각 메일마다 같은 본문 파일 `<ZIP>.mail.txt` 를 곁에 쓴다. "
            "같은 ZIP 의 지난 조각 · 본문 파일이 남아 있으면 나누지 않는 판이어도 멈춘다. "
            "ZIP 을 만들지 않고 git · 런북도 보지 않는다."
        ),
    )
    parser.add_argument(
        "--parts",
        type=int,
        default=None,
        help=(
            "--split 의 조각 수. 주지 않으면 조각마다 "
            f"{MAX_PIECE_BYTES:,} 바이트 이하가 되는 가장 적은 수(그 이하인 ZIP 은 나누지 않는다)."
        ),
    )
    args = parser.parse_args(argv)

    if args.split is not None:
        if args.out is not None or args.stamp is not None or args.list_only or args.no_tag:
            parser.error("--split 은 --parts 하고만 씁니다(ZIP 은 먼저 만들어 둡니다).")
        return split_main(args.split, args.parts)
    if args.parts is not None:
        parser.error("--parts 는 --split 과 함께 씁니다.")

    paths = deploy_set(tracked_files(PROJECT_ROOT))
    flagged = forbidden_entries(paths)
    if flagged:
        print("배포하면 안 되는 파일이 세트에 있습니다:", file=sys.stderr)
        for path in flagged:
            print(f"  - {path}", file=sys.stderr)
        return 1

    # 사외에 `review/` 같은 폴더가 생기면 ZIP 에 실려 사내 리뷰 기록을 덮는다.
    intruding = internal_only_entries(paths)
    if intruding:
        print("사내 전용 자리를 침범하는 파일이 세트에 있습니다:", file=sys.stderr)
        for path in intruding:
            print(f"  - {path}", file=sys.stderr)
        print(f"  ({', '.join(INTERNAL_ONLY_PREFIXES)} 경로는 사내만 씁니다)", file=sys.stderr)
        return 1

    # 새 화면 결과물이 지문 목록 · 정책과 어긋난 채로 나가지 않게 한다(사내에는 Node 가 없다).
    release = frontend_release_problems(PROJECT_ROOT)
    if release:
        print("빌드를 멈춥니다 — 새 화면 결과물이 지문 목록 · 정책과 다릅니다:", file=sys.stderr)
        for line in release[:10]:
            print(f"  - {line}", file=sys.stderr)
        print(
            "  frontend 에서 npm run build 뒤 scripts/check_frontend_release.py --write 로"
            " 지문 목록을 다시 쓰고 함께 커밋합니다.",
            file=sys.stderr,
        )
        return 1

    if args.list_only:
        for path in paths:
            print(path)
        print(f"\n총 {len(paths):,}개")
        return 0

    if args.out is None:
        parser.error("ZIP 을 만들려면 --out 이 필요합니다(--list-only 는 예외).")
    stamp = args.stamp or datetime.now().strftime("%Y%m%d%H%M")
    # 둘 다 돌린 뒤 가른다 — stamp 선언이 자리표 그대로여도 남은 자리표 수가 함께 찍혀
    # 한 번에 채운다.
    stamp_blocked = runbook_stamp_mismatch(stamp)
    if runbook_placeholders_left() or stamp_blocked:
        return 1
    if runbook_screen_count_mismatch():
        return 1
    # 시험 빌드(흉내 저장소로 런북 수치를 잴 때)는 커밋·푸시 전이라 늘 걸린다. 보내지 않는
    # ZIP 이므로 알리기만 하고, 태그를 남기는 빌드 — 보낼 ZIP — 만 멈춘다.
    problems = source_problems(PROJECT_ROOT)
    if problems:
        if not args.no_tag:
            print(
                "빌드를 멈춥니다 — 보낼 ZIP 은 푸시한 커밋과 내용이 같아야 합니다.", file=sys.stderr
            )
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            print("  커밋하고 main 을 푸시한 뒤 다시 만듭니다.", file=sys.stderr)
            return 1
        print("시험 빌드(--no-tag)라 멈추지 않습니다 — 이 ZIP 은 보내지 않습니다:")
        for problem in problems:
            print(f"  - {problem}")
    # 같은 stamp 의 태그가 남아 있으면 그 이름의 ZIP 은 이미 만들어 확인까지 했을 수 있다.
    # 다시 만들면 그 ZIP 을 덮고, 태그는 옛 커밋에 남아 다음 배포의 변경 목록 기준이 보낸 것과
    # 어긋난다.
    tag = f"{DEPLOY_TAG_PREFIX}{stamp}"
    if not args.no_tag and git_output(
        PROJECT_ROOT, "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"
    ):
        print(f"빌드를 멈춥니다 — {tag} 태그가 이미 있습니다.", file=sys.stderr)
        print(
            "  그 ZIP 을 다시 보낼 때는 다시 만들지 않고, 고쳐 다시 만들 때는 "
            f"`git tag -d {tag}` 뒤에 만듭니다.",
            file=sys.stderr,
        )
        return 1
    untracked = untracked_entries(PROJECT_ROOT)
    if untracked:
        print(f"알림  추적하지 않는 파일 {len(untracked)}개는 ZIP 에 실리지 않습니다:")
        for path in untracked[:10]:
            print(f"  ? {path}")
        if len(untracked) > 10:
            print(f"  … 외 {len(untracked) - 10}개")
    destination = args.out / f"{stamp}.zip"
    manifest = build_manifest(PROJECT_ROOT, paths, stamp=stamp)
    count = build_archive(PROJECT_ROOT, paths, destination, manifest=manifest)
    size = destination.stat().st_size
    print(f"{destination} ({size:,} bytes, 엔트리 {count:,}개 + 송장)")
    commit = str(manifest["commit"])
    previous = str(manifest["previous_deploy"])
    print(f"출처 {commit[:7]}  {manifest['commit_subject']}")
    if previous:
        changes = manifest["changes"]
        summary = (
            ", ".join(f"{status} {len(paths_)}" for status, paths_ in sorted(changes.items()))
            if isinstance(changes, dict) and changes
            else "변경 없음"
        )
        print(f"직전 {previous} 대비 — {summary}")
    else:
        print("직전 배포 태그가 없습니다 — 첫 배포로 기록합니다.")

    if not args.no_tag:
        tagged = subprocess.run(
            ["git", "tag", tag],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if tagged.returncode == 0:
            print(
                f"태그 {tag} — 다음 배포가 여기서 변경 목록을 구합니다. "
                f"확인을 마치면 `git push origin {tag}`."
            )
        else:
            print(f"{tag} 태그를 남기지 못했습니다: {tagged.stderr.strip()}", file=sys.stderr)

    hygiene = manifest["hygiene"]
    if isinstance(hygiene, dict):
        print(
            f"위생  파일 {hygiene['tracked_files']:,}개 · "
            f"문서 {hygiene['document_count']}개 {hygiene['document_lines']:,}줄 "
            "(막지 않습니다 — 추세만 봅니다)"
        )
    print(f"제외: {', '.join(sorted(EXCLUDED_FILES)) if EXCLUDED_FILES else '없음'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
