# Purpose: 사내 수정(런북 1-5)의 커밋 제목 · 리뷰 양식의 지시 줄 · 권한 템플릿의 고정 제외가
# 맞는지 고정한다.

"""사내 수정 허용(2026-12-18 사용자 결정 — 런북 0장 · 1-5).

사내에서도 코어를 고칠 수 있지만 사내 판은 임시다 — `temp: 지시 <MMDD-n> …` 커밋으로 남기고
리뷰 「사외 요청」 의 `지시` 줄로 정본 개발 에이전트에게 전하며, 다음 ZIP 이 정본 판으로 덮는다.
지시 id 가 커밋 제목과 리뷰 줄을 잇는 끈이라 두 문서의 꼴이 함께 있어야 한다.

권한 템플릿은 코어 편집을 막지 않고(사람은 고치기 전 사용자 OK 로 본다) 고정 제외만 막는다.
그 가운데 확인 스크립트는 셸 줄이 부르는 이름에서 뽑아 본다 — 셸 줄에 스크립트를 더하면서
편집 막기를 빠뜨리면, 고쳐 날 값을 찍게 한 스크립트를 묻지 않고 돌릴 수 있다(런북 0장 경계).
"""

import json
import re
from fnmatch import fnmatchcase
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNBOOK = PROJECT_ROOT / "docs" / "internal_update_runbook.md"
DUAL_ENV = PROJECT_ROOT / "docs" / "dual_env_workflow.md"
TEMPLATE = PROJECT_ROOT / "docs" / "internal_claude_settings.json"
MIGRATIONS = (
    "src/capa_simulation/persistence/migrations",
    "src/capa_simulation/persistence/equipment_migrations",
)
# 사내에서도 고치지 않는 코어 파일(2026-12-18 사용자 답 — 런북 0장) — 마이그레이션 실행기 · 데이터
# 경계 판정 · 기동 · 프론트 의존성. 이름이 바뀌면 막기가 빈 줄이 되므로 파일이 있는지도 본다.
BOUNDARY_FILES = (
    "src/capa_simulation/persistence/migration_runner.py",
    "src/capa_simulation/persistence/equipment_migration_runner.py",
    "src/capa_simulation/persistence/_migration_core.py",
    "src/capa_simulation/settings.py",
    "scripts/container_stage.py",
    "scripts/container_start.py",
    "frontend/package.json",
    "frontend/package-lock.json",
)
# 확인 스크립트(셸 줄에서 뽑아 따로 본다) 말고 템플릿이 막는 고정 제외 전부(런북 0장) — 실데이터 ·
# 비밀 · 마이그레이션과 그 실행기 · 데이터 경계 판정 · 기동 · 사내판 자리 · 자료실 · CD ·
# 무시 파일 · 사내 자리 · 봉인 · 의존성(프론트 포함).
FIXED_EXCLUSIONS = frozenset(
    {
        "data/**",
        ".streamlit/secrets.toml",
        *(f"{folder}/**" for folder in MIGRATIONS),
        *BOUNDARY_FILES,
        "static/*/local/**",
        "site/**",
        "docker/**",
        ".github/**",
        ".gitignore",
        ".gitattributes",
        ".dockerignore",
        ".claude/**",
        "docs/internal_claude_settings.json",
        "modules/**",
        "review/guide/accepted.json",
        "/*.html",
        "/requirements*.txt",
        "/*.toml",
        "/*.lock",
    }
)
# 셸 줄이 부르는 `scripts/` 의 파이썬 파일 — `/` · `\` · 규칙 글의 `\\` 꼴 모두.
CALLED_SCRIPT = re.compile(r"scripts[/\\]+(\w+\.py)")


def _section(text: str, start: str, end: str) -> str:
    begin = text.index(start)
    return text[begin : text.index(end, begin + len(start))]


def _permissions() -> dict[str, list[str]]:
    permissions: dict[str, list[str]] = json.loads(TEMPLATE.read_text(encoding="utf-8"))[
        "permissions"
    ]
    return permissions


def _edit_paths(rules: list[str]) -> list[str]:
    return [rule[len("Edit(") : -1] for rule in rules if rule.startswith("Edit(")]


def test_the_runbook_names_the_internal_edit_commit_by_its_instruction_id() -> None:
    """1-5 가 꼴의 정본이다 — 커밋 제목의 지시 id 를 리뷰 지시 줄 · 다음 7장 답이 같은 id 로
    받는다."""
    # 1-5 다음 절은 1-7 이다(1-7 이 1-6 앞) — 다음 `###` 머리까지 본다.
    edit_rule = _section(RUNBOOK.read_text(encoding="utf-8"), "### 1-5. ", "\n### ")

    assert "temp: 지시 <MMDD-n>" in edit_rule


def test_the_review_form_carries_the_instruction_under_the_request_line() -> None:
    """지시서는 「사외 요청」 의 하위 꼴이다 — 새 차례 키가 아니라 양식의 `사외요청` 줄에 지시가
    선다."""
    form = _section(DUAL_ENV.read_text(encoding="utf-8"), "### 양식", "전문 — ")
    requests = [line for line in form.splitlines() if line.startswith("사외요청 ")]

    assert requests, "양식에 `사외요청` 줄이 없다"
    assert any("지시" in line for line in requests), requests


def test_the_template_blocks_only_the_fixed_exclusions_of_the_core() -> None:
    """코어 소스 편집 막기는 걷었고, 고정 제외(마이그레이션 두 폴더와 그 실행기 · 데이터 경계 판정 ·
    기동 · 실데이터 · 의존성 같은 것)와 셸 줄이 부르는 확인 스크립트는 막는다 — 편집 막기는 그 둘과
    꼭 같다(넓은 막기가 돌아오거나 고정 제외 하나가 빠지면 실패한다). 기동 스크립트 둘은
    `scripts/` 에 있어도 고정 제외 쪽으로 센다. 코어에 `Edit` allow 를 더하지 않고 `git add` 는
    `review` 만 연다 — 코어 경로는 묻는 자리다."""
    permissions = _permissions()
    deny, allow = permissions["deny"], permissions["allow"]
    denied = _edit_paths(deny)

    for core in ("src/**", "app_pages/**", "scripts/**"):
        assert f"Edit({core})" not in deny, core
    for folder in MIGRATIONS:
        assert (PROJECT_ROOT / folder).is_dir(), folder
        assert f"Edit({folder}/**)" in deny, folder

    for path in BOUNDARY_FILES:
        assert (PROJECT_ROOT / path).is_file(), path
        assert f"Edit({path})" in deny, path

    shell = [rule for rule in [*allow, *deny] if rule.startswith(("Bash(", "PowerShell("))]
    called = {name for rule in shell for name in CALLED_SCRIPT.findall(rule)}
    script_patterns = [
        path for path in denied if path.startswith("scripts/") and path not in BOUNDARY_FILES
    ]
    assert called, "셸 줄에서 부르는 스크립트를 하나도 찾지 못했다"
    for name in sorted(called):
        assert (PROJECT_ROOT / "scripts" / name).is_file(), name
        assert any(fnmatchcase(f"scripts/{name}", path) for path in script_patterns), name
    for path in script_patterns:
        assert list(PROJECT_ROOT.glob(path)), f"Edit({path}) 가 맞는 파일이 없다"
    assert set(denied) - set(script_patterns) == FIXED_EXCLUSIONS
    assert len(denied) == len(set(denied)), denied

    assert _edit_paths(allow) == ["review/**"]
    assert [rule for rule in allow if "git add" in rule] == [
        "Bash(git add review:*)",
        "PowerShell(git add review:*)",
    ]
