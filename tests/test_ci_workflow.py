# Purpose: Actions 작업의 시험 조각 · 판정 · Windows 작업의 설치가 약속대로인지 검사한다.

"""`.github/workflows/ci.yml` 의 작업 계약(사용자 결정 A7 「추가」 · 남은 결정 보드 r7).

사내는 Windows 에서 4관문을 돈다. 사외 CI 가 Linux 뿐이라 Windows 에서만 깨지는 시험(경로
구분자 · 명령줄 길이 · 권한 비트 — 사내 리뷰 202610271800 발견 2 의 16개)이 리뷰 한 바퀴 뒤에야
보였다. 그래서 둘째 작업이 Windows 에서 pytest 를 돌리고 빨가면 판 결론도 빨갛다(`continue-on-error`
없음 — 두면 Windows 에서만 깨진 결함이 초록 판에 묻힌다). 설치는 Linux 작업과 같은 줄이어야 Windows
차이와 설치 차이를 가를 수 있다.

시험은 두 작업 모두 같은 수의 조각으로 나눈다(`scripts/run_test_shard.py`). 한 러너로는 시간 안에
끝나지 못해 초록도 빨강도 나오지 않았다 — 끝나지 못한 판이 Windows 실패를 사내까지 보냈다.

작업 로그는 저장소 관리자 권한이라 정본 개발 세션(인증 없는 공개 API)이 읽지 못한다. 그래서 시험
단계가 junit 파일을 남기고, 빨간 판에만 도는 단계가 실패 시험을 공개로 읽히는 check-run 주석으로
옮긴다.

Actions 는 여기서 돌릴 수 없고 개발 환경에 YAML 해석기가 없어, 작업 덩어리를 들여쓰기로 잘라 줄을
견준다 — 이 파일의 들여쓰기 꼴(작업 두 칸 · 키 네 칸 · 단계 여섯 칸)이 계약이다.
"""

from __future__ import annotations

import re
from pathlib import Path

import capa_simulation.settings as settings

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"
LINUX_JOB = "verify"
WINDOWS_JOB = "windows-pytest"
VERDICT_JOB = "verify-result"
FRONTEND_JOB = "frontend"
JOB_HEAD = re.compile(r"^  ([A-Za-z0-9_-]+):\s*$")
JUNIT_FILE = "${{ runner.temp }}/junit-shard.xml"
SHARD_RUN = (
    "run: uv run --no-sync python scripts/run_test_shard.py "
    "--shard ${{ matrix.shard }} --of ${{ strategy.job-total }} --junitxml " + JUNIT_FILE
)
ANNOTATION_STEP = "실패 시험 주석"
ANNOTATION_RUN = f"uv run --no-sync python scripts/ci_failure_annotations.py {JUNIT_FILE}"
WINDOWS_TEST_STEPS = [
    "테스트 (Windows)",
    "테스트 (Windows — 임시 폴더 따로)",
]
SAME_DRIVE_TEMP = {name: "${{ runner.temp }}" for name in ("TMPDIR", "TEMP", "TMP")}
FAKE_DATABASE_STEP = "가짜 운영 DB 두기"
# conftest 문지기가 막는 저장소 DB 자리 — 수집 때(시험이 갈아끼우기 전) 잡은 저장소 상대 경로.
OPERATIONAL_DATABASES = tuple(
    path.relative_to(settings.PROJECT_ROOT).as_posix()
    for path in (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
)
TEST_STEPS = {LINUX_JOB: ["4/4 테스트"], WINDOWS_JOB: WINDOWS_TEST_STEPS}


def _jobs() -> dict[str, list[str]]:
    """`jobs:` 아래 작업 이름 → 그 덩어리의 줄(주석 · 빈 줄 뺌)."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = lines.index("jobs:") + 1
    jobs: dict[str, list[str]] = {}
    current: str | None = None
    for line in lines[start:]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            break
        head = JOB_HEAD.match(line)
        if head is not None:
            current = head.group(1)
            jobs[current] = []
        elif current is not None:
            jobs[current].append(line.rstrip())
    return jobs


def _job_keys(block: list[str]) -> dict[str, str]:
    """작업 바로 아래 키(네 칸 들여쓰기) → 값."""
    keys: dict[str, str] = {}
    for line in block:
        found = re.match(r"^    ([A-Za-z-]+):\s*(.*)$", line)
        if found is not None:
            keys[found.group(1)] = found.group(2)
    return keys


def _step_keys(block: list[str], name: str) -> dict[str, str]:
    """`- name: <name>` 단계 바로 아래 키(여덟 칸 들여쓰기) → 값."""
    keys: dict[str, str] = {}
    for line in block[block.index(f"      - name: {name}") + 1 :]:
        if line.startswith("      - "):
            break
        found = re.match(r"^        ([A-Za-z-]+):\s*(.*)$", line)
        if found is not None:
            keys[found.group(1)] = found.group(2)
    return keys


def _step_env(block: list[str], name: str) -> dict[str, str]:
    """`- name: <name>` 단계의 `env:` 아래 변수(열 칸 들여쓰기) → 값."""
    env: dict[str, str] = {}
    inside = False
    for line in block[block.index(f"      - name: {name}") + 1 :]:
        if line.startswith("      - "):
            break
        if re.match(r"^        [A-Za-z-]+:", line):
            inside = line == "        env:"
            continue
        found = re.match(r"^          ([A-Za-z_]+):\s*(.*)$", line)
        if inside and found is not None:
            env[found.group(1)] = found.group(2)
    return env


def _install_lines(block: list[str]) -> list[str]:
    """설치 몫 — uv 를 까는 액션 줄과 그 설정, 파이썬 · 의존성 설치 `run:` 줄."""
    picked: list[str] = []
    for line in block:
        text = line.strip()
        if text.startswith(("uses: astral-sh/setup-uv", "- uses: astral-sh/setup-uv")):
            picked.append(text.removeprefix("- "))
        elif text.startswith(("enable-cache:", "cache-dependency-glob:", "fetch-depth:")):
            picked.append(text)
        elif text.startswith(("run: uv python ", "run: uv sync ")):
            picked.append(text)
    return picked


def _step_names(block: list[str]) -> list[str]:
    return [
        line.strip().removeprefix("- name: ")
        for line in block
        if line.strip().startswith("- name: ")
    ]


def _run_lines(block: list[str]) -> list[str]:
    return [line.strip() for line in block if line.strip().startswith("run: ")]


def _matrix_shards(block: list[str]) -> list[int]:
    [line] = [line.strip() for line in block if line.strip().startswith("shard: [")]
    return [int(item) for item in line.removeprefix("shard: [").removesuffix("]").split(",")]


def _steps_guarded_to_the_first_shard(block: list[str]) -> list[str]:
    """`if: matrix.shard == 1` 이 걸린 단계의 이름."""
    named = [
        line.strip().removeprefix("- name: ")
        for line, following in zip(block, block[1:], strict=False)
        if line.strip().startswith("- name: ") and following.strip() == "if: matrix.shard == 1"
    ]
    return named


def test_the_workflow_has_a_windows_pytest_job_whose_red_reddens_the_run() -> None:
    jobs = _jobs()
    # 새 화면 결과물 작업은 시험 작업 셋 밖이다(아래 frontend 시험이 본다) — 떼고 셋을 맞댄다.
    assert jobs.pop(FRONTEND_JOB)
    assert set(jobs) == {LINUX_JOB, WINDOWS_JOB, VERDICT_JOB}

    linux, windows = _job_keys(jobs[LINUX_JOB]), _job_keys(jobs[WINDOWS_JOB])
    assert windows["runs-on"] == "windows-latest"
    # 작업 단위든 단계 단위든 두지 않는다 — 두면 Windows 조각이 빨개도 판은 초록이다.
    for name in (WINDOWS_JOB, LINUX_JOB):
        assert not [line for line in jobs[name] if "continue-on-error" in line], name
    # Windows 러너는 같은 시험이 더 느리다.
    assert int(windows["timeout-minutes"]) >= int(linux["timeout-minutes"])
    # 사외 저장소에서만 — 배포 세트에 실려 사내 GitHub 에서 돌면 지울 수 없는 빨간 X 가 남는다.
    assert windows["if"] == linux["if"]


def test_the_windows_job_installs_exactly_like_the_linux_job() -> None:
    jobs = _jobs()
    linux, windows = _install_lines(jobs[LINUX_JOB]), _install_lines(jobs[WINDOWS_JOB])

    assert windows == linux
    assert "run: uv python install 3.10.11" in windows
    assert "run: uv sync --frozen --python 3.10.11" in windows
    assert "fetch-depth: 0" in windows


def test_the_windows_job_runs_the_same_shard_line_and_only_tests() -> None:
    jobs = _jobs()

    assert SHARD_RUN in _run_lines(jobs[LINUX_JOB])
    windows_runs = _run_lines(jobs[WINDOWS_JOB])
    assert SHARD_RUN in windows_runs
    assert not any("ruff" in line or "mypy" in line for line in windows_runs)
    assert any(line.strip() == "PYTHONIOENCODING: utf-8" for line in jobs[WINDOWS_JOB])


def test_only_the_first_windows_shard_gives_the_runner_its_own_temp_root() -> None:
    """사내 넷 동시 줄의 보존 정책을 Windows 에서 먼저 보는 조각은 하나뿐이다.

    Linux 판정 조각은 기본 꼴 그대로다.
    """
    jobs = _jobs()
    windows = jobs[WINDOWS_JOB]
    own_root = [line for line in _run_lines(windows) if "--basetemp-root" in line]

    assert own_root == [SHARD_RUN + " --basetemp-root ${{ runner.temp }}/capa-basetemp"]
    assert own_root[0].startswith(SHARD_RUN)
    guards = [line.strip() for line in windows if line.strip().startswith("if: matrix.shard")]
    assert guards == ["if: matrix.shard != 1", "if: matrix.shard == 1"]
    assert not any("--basetemp-root" in line for line in _run_lines(jobs[LINUX_JOB]))


def test_the_windows_test_steps_keep_the_temp_folder_on_the_checkout_drive() -> None:
    """시험이 `-c <저장소>/pyproject.toml` 로 띄운 안쪽 pytest 가 다른 드라이브의 tmp_path 를
    모으면 수집 사슬이 드라이브 뿌리부터 서서 Windows 정션을 연다(WinError 5) — 시험 두 단계
    모두 임시 폴더를 체크아웃과 같은 드라이브의 `runner.temp` 에 둔다. `runner` 문맥은 작업
    단위 `env` 에서 쓸 수 없다."""
    jobs = _jobs()
    windows = jobs[WINDOWS_JOB]
    steps = [
        line.strip().removeprefix("- name: ")
        for line in windows
        if line.strip().startswith("- name: 테스트")
    ]

    assert steps == WINDOWS_TEST_STEPS
    for name in steps:
        env = _step_env(windows, name)
        assert {key: env.get(key) for key in SAME_DRIVE_TEMP} == SAME_DRIVE_TEMP, name
        assert env.get("PYTHONIOENCODING") == "utf-8", name
    assert "env" not in _job_keys(windows)
    assert not any(re.match(r"^\s+(TMPDIR|TEMP|TMP):", line) for line in jobs[LINUX_JOB])


def test_both_jobs_cut_the_tests_into_the_same_shards() -> None:
    """같은 번호가 같은 파일이어야 Windows 빨간 조각을 Linux 같은 번호와 견준다."""
    jobs = _jobs()
    linux, windows = _matrix_shards(jobs[LINUX_JOB]), _matrix_shards(jobs[WINDOWS_JOB])

    assert linux == windows
    assert linux == list(range(1, len(linux) + 1))
    assert len(linux) > 1


def test_no_job_runs_the_whole_suite_on_one_runner() -> None:
    """옛 줄이 돌아오면 다시 시간 안에 못 끝나 초록도 빨강도 나오지 않는다."""
    runs = [line for block in _jobs().values() for line in _run_lines(block)]

    assert not any("-m pytest" in line for line in runs)


def test_every_shard_finishes_with_its_own_result() -> None:
    """앞 조각이 빨갛다고 뒤 조각을 끊으면 그 뒤로 결과가 없다."""
    jobs = _jobs()

    for name in (LINUX_JOB, WINDOWS_JOB):
        assert any(line.strip() == "fail-fast: false" for line in jobs[name]), name


def test_the_static_checks_run_once_not_on_every_shard() -> None:
    assert _steps_guarded_to_the_first_shard(_jobs()[LINUX_JOB]) == [
        "1/4 포맷",
        "2/4 린트",
        "3/4 타입",
    ]


def test_every_linux_shard_runs_the_tests_with_files_at_the_operational_database_places() -> None:
    """사내 저장소의 `data/` 에는 운영 DB 가 있다 — 파일이 있을 때만 여는 길(`page_bootstrap.
    no_revision_message` 따위)을 tmp 로 돌리지 않은 시험은 문지기에 걸려 사내 4관문만 빨갛다.
    Linux 조각은 모두(판정이 모으는 쪽) 시험 앞에 그 자리에 빈 파일을 둔다. Windows 조각은 DB
    없이 돌아 세션 끝 「저장소 DB 를 만들었으면 실패」 를 맡는다(파일이 처음부터 있으면 그 판정이
    보지 못한다)."""
    jobs = _jobs()
    linux, windows = jobs[LINUX_JOB], jobs[WINDOWS_JOB]
    steps = _step_names(linux)

    assert steps.index("3/4 타입") < steps.index(FAKE_DATABASE_STEP) < steps.index("4/4 테스트")
    # `if:` 가 없어야 모든 조각이다.
    assert _step_keys(linux, FAKE_DATABASE_STEP) == {
        "run": "touch " + " ".join(OPERATIONAL_DATABASES)
    }
    assert FAKE_DATABASE_STEP not in _step_names(windows)
    assert not [line for line in windows if ".duckdb" in line]


def test_the_verdict_stands_on_every_linux_shard_and_also_when_they_stop() -> None:
    jobs = _jobs()
    verdict = _job_keys(jobs[VERDICT_JOB])
    repository = _job_keys(jobs[LINUX_JOB])["if"]

    assert verdict["needs"] == LINUX_JOB
    # `always()` 면 밀려 취소된 판의 판정이 빨갛게 끝나 같은 커밋에 빨강과 초록이 함께 남는다.
    assert verdict["if"] == f"${{{{ !cancelled() && {repository} }}}}"
    # 초록은 `success` 하나뿐이다 — 끊긴 조각의 `cancelled` 는 빨강 쪽으로 간다.
    block = [line.strip() for line in jobs[VERDICT_JOB]]
    assert 'if [ "${{ needs.verify.result }}" = "success" ]; then' in block
    assert "exit 1" in block


def test_a_test_step_that_runs_too_long_stops_as_a_failure_not_as_a_cancel() -> None:
    """작업 상한에 끊긴 결과는 `cancelled` 라 취소된 판과 값이 같다 — 단계 상한이 먼저 끊는다."""
    linux = _jobs()[LINUX_JOB]

    step_limit = int(_step_keys(linux, "4/4 테스트")["timeout-minutes"])
    assert step_limit < int(_job_keys(linux)["timeout-minutes"])


def test_each_shard_says_which_shard_it_was_in_the_summary() -> None:
    jobs = _jobs()

    for name in (LINUX_JOB, WINDOWS_JOB):
        summary = [line for line in jobs[name] if "조각 ${{ matrix.shard }}/" in line]
        assert len(summary) == 2, name


def test_a_red_test_step_leaves_its_failures_as_public_annotations() -> None:
    """작업 로그는 저장소 관리자 권한이라 정본 개발 세션(인증 없는 공개 API)이 읽지 못한다 — 시험
    단계가 junit 파일을 남기고, 빨간 판에만 도는 단계가 실패 시험 이름과 까닭 첫 줄을 check-run
    주석으로 옮긴다. 결과 파일은 `PYTEST_ADDOPTS` 로 주지 않는다 — 시험이 안에서 띄우는 pytest 도
    그 값을 받아 같은 파일을 덮는다."""
    jobs = _jobs()

    for name in (LINUX_JOB, WINDOWS_JOB):
        block = jobs[name]
        shard_runs = [line for line in _run_lines(block) if "scripts/run_test_shard.py" in line]
        assert len(shard_runs) == len(TEST_STEPS[name]), name
        assert all(line.startswith(SHARD_RUN) for line in shard_runs), name
        step = _step_keys(block, ANNOTATION_STEP)
        assert step == {"if": "failure()", "run": ANNOTATION_RUN}, name
        steps = _step_names(block)
        tests = [steps.index(test) for test in TEST_STEPS[name]]
        assert max(tests) < steps.index(ANNOTATION_STEP) < steps.index("결과 한 줄"), name
    assert "PYTEST_ADDOPTS" not in WORKFLOW.read_text(encoding="utf-8")
    # 주석 단계는 판정을 바꾸지 않는다 — 판정 작업은 Linux 조각만 기다린다.
    assert ANNOTATION_STEP not in "\n".join(jobs[VERDICT_JOB])


def test_the_frontend_job_rebuilds_the_release_from_the_lock_file_and_compares() -> None:
    """새 화면 결과물은 사외에서 지어 커밋한다(사내 · 이미지에 Node 없음) — CI 가 잠금 파일로
    다시 지어 커밋과 같은지(추적 밖 파일까지 — `git status`) · Node 없는 결과물 검사 · 라이선스를
    본다. Linux 한 곳 · 사외 저장소에서만 돈다(장부 A4). 반입 조건(결정 기록 2026-12-09)의 라이선스
    빨간 줄 · 반입 꾸러미는 막고, 공개 취약점(npm audit) 한 단계만 막지 않는다."""
    jobs = _jobs()
    frontend = jobs[FRONTEND_JOB]
    keys = _job_keys(frontend)

    assert keys["runs-on"] == "ubuntu-latest"
    assert keys["if"] == _job_keys(jobs[LINUX_JOB])["if"]
    assert "strategy" not in keys, "조각 없이 한 곳에서만"
    text = [line.strip() for line in frontend]
    assert "node-version-file: frontend/.nvmrc" in text
    assert "cache-dependency-path: frontend/package-lock.json" in text
    runs = _run_lines(frontend)
    for command in ("npm ci", "npm run typecheck", "npm run lint", "npm test", "npm run build"):
        assert f"run: {command}" in runs, command
    assert "run: npm install" not in runs, "잠금 파일을 다시 풀지 않는다"
    steps = _step_names(frontend)
    assert steps.index("5/8 결과물 다시 짓기") < steps.index("6/8 결과물 대조")
    compare = "\n".join(frontend[frontend.index("      - name: 6/8 결과물 대조") :])
    assert (
        "git status --porcelain --untracked-files=all -- frontend/release frontend/release.sha256"
        in compare
    )
    assert "python3 scripts/check_frontend_release.py" in compare
    assert "python3 scripts/export_frontend_licenses.py --check" in compare
    assert "::error title=" in compare
    assert not any("npm" in line for line in jobs[WINDOWS_JOB])


def test_the_frontend_job_blocks_on_the_license_red_line_and_records_the_audit() -> None:
    """반입 조건(결정 기록 「운영·배포」 2026-12-09) — 라이선스 빨간 줄 · 반입 꾸러미는 다시 지은 뒤
    막고, 공개 취약점(npm audit)은 빌드마다 돌리되 그 단계 하나만 막지 않는다(관계없는 권고가 싣는
    날을 빨갛게 하지 않게 — 결과는 공개 주석 · 단계 요약으로 남김)."""
    frontend = _jobs()[FRONTEND_JOB]
    steps = _step_names(frontend)
    red_line, audit = "7/8 라이선스 빨간 줄 · 반입 꾸러미", "8/8 공개 취약점(npm audit)"

    assert steps.index("6/8 결과물 대조") < steps.index(red_line) < steps.index(audit)
    assert steps.index(audit) < steps.index("결과 한 줄")
    assert "continue-on-error" not in _step_keys(frontend, red_line)
    gate = "\n".join(frontend[frontend.index(f"      - name: {red_line}") :])
    assert "python3 scripts/build_frontend_import_pack.py --check" in gate
    assert _step_keys(frontend, audit)["continue-on-error"] == "true"
    assert _step_keys(frontend, audit)["working-directory"] == "frontend"
    audit_block = frontend[frontend.index(f"      - name: {audit}") :]
    audit_block = audit_block[: audit_block.index("      - name: 결과 한 줄")]
    assert any("npm audit --json" in line for line in audit_block)
    assert any("::warning title=" in line for line in audit_block)
    assert any("GITHUB_STEP_SUMMARY" in line for line in audit_block)
    # 막지 않는 단계는 그 하나뿐이다 — 나머지가 빨가면 판 결론도 빨갛다.
    assert [line.strip() for line in frontend if "continue-on-error" in line] == [
        "continue-on-error: true"
    ]
