# Purpose: 확인 묶음이 단계를 차례로 이어 요약을 다시 쓰고 운영 자리 · 모르는 키를 거절하는지 본다.

"""`scripts/run_deploy_checks.py` 의 약속 — 단계 스크립트는 가짜(러너 대역 · 가짜 스크립트 파일)로
바꿔 끼우고 차례 · 이어 감 · 요약 다시 쓰기 · 거절 · `--list` · `--steps` 를 본다. 끝의 한 시험은
합성 DB 사본으로 빠른 단계(7-8 개수)를 실제 스크립트로 돌린다.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from capa_simulation.application_bootstrap import ensure_initial_scenario
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.persistence.repository import DuckDBScenarioRepository

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import run_deploy_checks as bundle  # noqa: E402

DEFAULT_KEYS = ["counts", "real", "legacy", "revisions", "upeh", "screens"]
CODE_FILES = {
    "app.py": "# Purpose: 합성 앱\n",
    "app_pages/demo_page.py": "# Purpose: 합성 화면\n",
    "src/demo_pkg/__init__.py": "",
    "scripts/check_deploy_screens.py": "# Purpose: 합성 화면 확인\n",
}


def _write_code(root: Path, changed: str | None = None) -> None:
    for name, text in CODE_FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + ("# 다름\n" if name == changed else ""), encoding="utf-8")


@pytest.fixture
def layout(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    """(가짜 저장소, 사본 시뮬레이션 DB, 사본 설비 DB, 요약 파일) — 사본은 사본 트리 data 에."""
    root = tmp_path / "repo"
    _write_code(root)
    (root / "data").mkdir()
    tree = tmp_path / "e2e"
    _write_code(tree)
    (tree / "data").mkdir()
    database = tree / "data" / bundle.DATABASE_NAME
    equipment = tree / "data" / bundle.EQUIPMENT_NAME
    database.write_bytes(b"demo")
    equipment.write_bytes(b"demo")
    return root, database, equipment, tmp_path / "out" / "deploy-checks.md"


def _argv(database: Path, equipment: Path, output: Path, *extra: str) -> list[str]:
    return [
        "--database",
        str(database),
        "--equipment-database",
        str(equipment),
        "--output",
        str(output),
        "--playwright-dir",
        str(output.parent / "pw"),
        *extra,
    ]


def _key(command: list[str]) -> str:
    output = Path(command[command.index("--output") + 1])
    return output.suffixes[-2].lstrip(".")


StepBody = Callable[[str, Path], int]


class FakeRunner:
    """단계 스크립트 대역 — 부른 차례 · 명령을 적고, 부를 때마다 요약의 상태 줄을 읽어 둔다."""

    def __init__(self, summary: Path, bodies: dict[str, StepBody] | None = None) -> None:
        self.summary = summary
        self.bodies = bodies or {}
        self.calls: list[list[str]] = []
        self.states: list[str] = []
        self.cwds: list[Path] = []
        self.pythonpaths: list[str] = []

    def __call__(self, command: list[str], cwd: Path, env: dict[str, str]) -> tuple[int, bytes]:
        self.calls.append(command)
        self.cwds.append(cwd)
        self.pythonpaths.append(env["PYTHONPATH"])
        text = self.summary.read_text(encoding="utf-8")
        self.states.append(next(line for line in text.splitlines() if line.startswith("- 상태 ")))
        key = _key(command)
        output = Path(command[command.index("--output") + 1])
        body = self.bodies.get(key)
        if body is not None:
            return body(key, output), b""
        output.write_text(f"합성 {key} 블록\n", encoding="utf-8")
        return 0, b""

    @property
    def keys(self) -> list[str]:
        return [_key(command) for command in self.calls]


def _summary(output: Path) -> str:
    return output.read_text(encoding="utf-8")


def _row(text: str, key: str) -> list[str]:
    line = next(line for line in text.splitlines() if line.startswith("| ") and f"`{key}`" in line)
    return [cell.strip() for cell in line.strip("|").split("|")]


def test_default_runs_every_step_but_home_in_the_fixed_order(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout
    runner = FakeRunner(output)

    code = bundle.main(_argv(database, equipment, output), root=root, runner=runner)

    assert code == bundle.EXIT_OK
    assert runner.keys == DEFAULT_KEYS
    text = _summary(output)
    assert "- 상태 끝 — 종료 0" in text
    assert "- 단계 6 = 종료0 6 + 그밖 0 + 안함 0 + 남음 0" in text
    # 묶음이 돌리지 않는 칸이 없으면 사용자 몫 표를 두지 않는다.
    assert bundle.BOUNDARY_USER not in text
    for key in DEFAULT_KEYS:
        assert f"<!-- 단계 {key} — 결과 파일 deploy-checks.{key}." in text
        assert f"합성 {key} 블록" in text


def test_steps_follow_the_bundle_order_not_the_given_order(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout
    runner = FakeRunner(output)

    code = bundle.main(
        _argv(database, equipment, output, "--steps", "home,counts,screens"),
        root=root,
        runner=runner,
    )

    assert code == bundle.EXIT_OK
    assert runner.keys == ["counts", "screens", "home"]


@pytest.mark.parametrize(
    ("steps", "needle"),
    [
        ("counts,nope", "모르는 단계: nope"),
        ("legacy,nope", "모르는 단계: nope"),
        (",", "모르는 단계: (없음)"),
    ],
)
def test_unknown_steps_stop_before_anything_runs(
    layout: tuple[Path, ...], capsys: pytest.CaptureFixture[str], steps: str, needle: str
) -> None:
    root, database, equipment, output = layout
    runner = FakeRunner(output)

    code = bundle.main(
        _argv(database, equipment, output, "--steps", steps), root=root, runner=runner
    )

    assert code == bundle.EXIT_NOT_READY
    assert runner.calls == []
    assert needle in capsys.readouterr().out


def test_list_shows_keys_minutes_boundaries_and_the_optional_steps(
    capsys: pytest.CaptureFixture[str],
) -> None:
    def never(*_args: object) -> tuple[int, bytes]:
        raise AssertionError("--list 는 단계를 돌리지 않는다")

    assert bundle.main(["--list"], runner=never) == bundle.EXIT_OK

    out = capsys.readouterr().out
    for step in bundle.STEPS:
        assert f"| `{step.key}` | {step.title} | {step.minutes} | {step.boundary} |" in out
    assert "| `legacy` | 8장 8-2 기존 결과 대조 | 10~30분 | (가) | 돎 |" in out
    for key in ("wf", "home"):
        assert re.search(rf"\| `{key}` \|.*\| 선택\(--steps 로\) \|", out)
    assert bundle.BOUNDARY_USER not in out


def test_a_failing_step_does_not_stop_the_next(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout

    def broken(key: str, path: Path) -> int:
        path.write_text("- `8-1` 블록이 멈췄다 — IOException\nDB 를 열지 못했습니다\n", "utf-8")
        return 1

    runner = FakeRunner(output, {"real": broken})

    code = bundle.main(_argv(database, equipment, output), root=root, runner=runner)

    assert code == bundle.EXIT_STEP_PROBLEM
    assert runner.keys == DEFAULT_KEYS
    text = _summary(output)
    assert "- 상태 끝 — 종료 1" in text
    row = _row(text, "real")
    assert (row[4], row[6], row[7]) == ("1", "`deploy-checks.real.md`", "DB 를 열지 못했습니다")
    assert "- 단계 6 = 종료0 5 + 그밖 1 + 안함 0 + 남음 0" in text


def test_the_summary_is_rewritten_before_each_step(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout
    runner = FakeRunner(output)

    bundle.main(
        _argv(database, equipment, output, "--steps", "counts,real,upeh"), root=root, runner=runner
    )

    assert [state.split(" · 지금 ")[0] for state in runner.states] == [
        "- 상태 진행 중 — 0/3",
        "- 상태 진행 중 — 1/3",
        "- 상태 진행 중 — 2/3",
    ]
    assert all(
        f"지금 `{key}`(" in state for key, state in zip(runner.keys, runner.states, strict=True)
    )


def test_an_interrupt_leaves_the_summary_up_to_that_step(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout

    def interrupted(key: str, path: Path) -> int:
        raise KeyboardInterrupt

    runner = FakeRunner(output, {"revisions": interrupted})

    with pytest.raises(KeyboardInterrupt):
        bundle.main(_argv(database, equipment, output), root=root, runner=runner)

    text = _summary(output)
    assert "- 상태 끊김 — 중단(KeyboardInterrupt) · 4/6" in text
    assert _row(text, "revisions")[4] == "끊김"
    assert _row(text, "upeh")[4] == "남음"
    assert "합성 real 블록" in text


def test_deferred_screens_keep_the_scripts_own_line(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout

    def deferred(key: str, path: Path) -> int:
        path.write_text(
            "<!-- check_deploy_screens.py -->\n\n### 화면 확인\n\n"
            "- 미룸 — 사용자 앱이 떠 있습니다\n",
            encoding="utf-8",
        )
        return 3

    runner = FakeRunner(output, {"screens": deferred})

    code = bundle.main(_argv(database, equipment, output), root=root, runner=runner)

    assert code == bundle.EXIT_STEP_PROBLEM
    row = _row(_summary(output), "screens")
    assert row[4] == "3"
    assert row[7] == "미룸 — 사용자 앱이 떠 있습니다"


def test_commands_carry_the_copies_and_the_blocks_of_each_step(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout
    runner = FakeRunner(output)

    bundle.main(
        _argv(database, equipment, output, "--steps", ",".join([*DEFAULT_KEYS, "wf", "home"])),
        root=root,
        runner=runner,
    )

    by_key = dict(zip(runner.keys, runner.calls, strict=True))
    tree = database.parent.parent
    assert Path(by_key["screens"][1]) == tree / "scripts" / "check_deploy_screens.py"
    assert by_key["screens"][by_key["screens"].index("--port") + 1] == str(bundle.DEFAULT_PORT)
    assert all(
        Path(by_key[key][1]).parent == root / "scripts" for key in by_key if key != "screens"
    )
    real = by_key["real"]
    assert real[real.index("--only") + 1] == "env,reqb,equipment,census,grid,blank"
    legacy = by_key["legacy"]
    assert Path(legacy[1]).name == "inspect_real_data_checks.py"
    assert legacy[legacy.index("--only") + 1] == "legacy"
    for key in ("real", "legacy", "counts"):
        command = by_key[key]
        assert command[command.index("--database") + 1] == str(database.resolve())
        assert command[command.index("--equipment-database") + 1] == str(equipment.resolve())
    # WF 구분은 사본 시뮬레이션 DB 하나 — 인자를 빠뜨리면 운영 DB 를 여는 스크립트다.
    wf = by_key["wf"]
    assert Path(wf[1]).name == "inspect_wf_division.py"
    assert wf[2:] == ["--database", str(database.resolve()), "--output", wf[-1]]
    assert Path(wf[-1]).name == "deploy-checks.wf.txt"
    for key in ("upeh", "home"):
        assert by_key[key][by_key[key].index("--data-dir") + 1] == str(database.parent)
    flat = [part for command in runner.calls for part in command]
    assert "--ignore-other-apps" not in flat
    assert runner.cwds[runner.keys.index("screens")] == tree
    assert runner.pythonpaths[runner.keys.index("screens")].startswith(str(tree / "src"))
    assert runner.pythonpaths[0].startswith(str(root / "src"))


def test_ignore_other_apps_goes_only_to_the_screens(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout
    runner = FakeRunner(output)

    bundle.main(_argv(database, equipment, output, "--ignore-other-apps"), root=root, runner=runner)

    flagged = [
        key
        for key, command in zip(runner.keys, runner.calls, strict=True)
        if "--ignore-other-apps" in command
    ]
    assert flagged == ["screens"]


@pytest.mark.parametrize("place", ["data", "git"])
def test_an_operational_place_is_refused_before_any_step(
    layout: tuple[Path, ...], tmp_path: Path, place: str
) -> None:
    root, database, equipment, output = layout
    if place == "data":
        refused = root / "data" / bundle.DATABASE_NAME
    else:
        (tmp_path / "other" / ".git").mkdir(parents=True)
        refused = tmp_path / "other" / "data" / bundle.DATABASE_NAME
        refused.parent.mkdir()
    refused.write_bytes(b"demo")
    runner = FakeRunner(output)

    code = bundle.main(_argv(refused, equipment, output), root=root, runner=runner)

    assert code == bundle.EXIT_NOT_READY
    assert runner.calls == []
    text = _summary(output)
    assert "- 상태 멈춤 — 운영 DB 자리" in text
    assert str(refused.parent) not in text


def test_an_output_inside_the_repository_is_refused_and_not_written(
    layout: tuple[Path, ...],
) -> None:
    root, database, equipment, _ = layout
    inside = root / "review" / "deploy-checks.md"
    runner = FakeRunner(inside)

    code = bundle.main(_argv(database, equipment, inside), root=root, runner=runner)

    assert code == bundle.EXIT_NOT_READY
    assert runner.calls == []
    assert not inside.exists()


def test_missing_copies_are_named_without_their_folder(
    layout: tuple[Path, ...], capsys: pytest.CaptureFixture[str]
) -> None:
    root, database, equipment, output = layout
    equipment.unlink()

    code = bundle.main(_argv(database, equipment, output), root=root, runner=FakeRunner(output))

    assert code == bundle.EXIT_NOT_READY
    out = capsys.readouterr().out
    assert f"사본 파일이 없다: {bundle.EQUIPMENT_NAME}" in out
    assert str(equipment.parent) not in out


def test_screens_are_skipped_without_a_matching_copy_tree(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout
    _write_code(database.parent.parent, changed="app_pages/demo_page.py")
    runner = FakeRunner(output)

    code = bundle.main(_argv(database, equipment, output), root=root, runner=runner)

    assert code == bundle.EXIT_STEP_PROBLEM
    assert "screens" not in runner.keys
    row = _row(_summary(output), "screens")
    assert row[4] == "안 함"
    assert row[7] == "안 함 — 사본 트리 코드가 저장소와 다름 1파일 — 사본 트리를 다시 뜬다"


def test_screens_are_skipped_without_playwright(layout: tuple[Path, ...]) -> None:
    root, database, equipment, output = layout
    argv = _argv(database, equipment, output)
    del argv[argv.index("--playwright-dir") : argv.index("--playwright-dir") + 2]
    runner = FakeRunner(output)

    bundle.main(argv, root=root, runner=runner)

    assert _row(_summary(output), "screens")[7] == "안 함 — --playwright-dir 없음"


def test_copies_outside_a_copy_tree_skip_only_the_screens(
    layout: tuple[Path, ...], tmp_path: Path
) -> None:
    root, database, equipment, output = layout
    loose = tmp_path / "loose"
    loose.mkdir()
    moved = [shutil.copy(path, loose / path.name) for path in (database, equipment)]
    runner = FakeRunner(output)

    bundle.main(_argv(Path(moved[0]), Path(moved[1]), output), root=root, runner=runner)

    assert runner.keys == ["counts", "real", "legacy", "revisions", "upeh"]
    assert _row(_summary(output), "screens")[7].startswith("안 함 — 사본 트리 없음")


def test_a_crash_keeps_only_the_exception_kind(layout: tuple[Path, ...]) -> None:
    """실제 하위 프로세스 — 가짜 스크립트가 식별값이 든 문구로 죽어도 요약에는 종류 이름만."""
    root, database, equipment, output = layout
    (root / "scripts" / "inspect_db_counts.py").write_text(
        "raise ValueError('DEMO_PRODUCT 를 찾지 못함')\n", encoding="utf-8"
    )

    code = bundle.main(
        _argv(database, equipment, output, "--steps", "counts"),
        root=root,
        runner=bundle.run_process,
    )

    assert code == bundle.EXIT_STEP_PROBLEM
    text = _summary(output)
    assert _row(text, "counts")[7] == "처리 안 된 예외 ValueError"
    assert "DEMO_PRODUCT" not in text


def test_a_traceback_on_a_zero_exit_keeps_the_steps_own_gist(layout: tuple[Path, ...]) -> None:
    """종료 0 이면 끝까지 돈 단계다 — 표준 오류의 스레드 Traceback 이 요지를 덮지 않는다."""
    root, database, equipment, output = layout

    def runner(command: list[str], cwd: Path, env: dict[str, str]) -> tuple[int, bytes]:
        Path(command[command.index("--output") + 1]).write_text(
            "migration 41 equipment_migration 37 dup_names 0\n", encoding="utf-8"
        )
        return 0, b"Traceback (most recent call last):\nRuntimeError: DEMO_PRODUCT\n"

    code = bundle.main(
        _argv(database, equipment, output, "--steps", "counts"), root=root, runner=runner
    )

    assert code == bundle.EXIT_OK
    assert _row(_summary(output), "counts")[7] == "줄 1 · 실패 0 · 번호 41/37"


def test_a_relative_playwright_folder_is_given_to_the_screens_as_absolute(
    layout: tuple[Path, ...], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """화면 확인은 사본 트리에서 돈다 — 친 자리의 상대 경로가 사본 트리 기준으로 바뀌지 않게."""
    root, database, equipment, output = layout
    monkeypatch.chdir(tmp_path)
    argv = _argv(database, equipment, output, "--steps", "screens")
    argv[argv.index("--playwright-dir") + 1] = "pw"
    runner = FakeRunner(output)

    bundle.main(argv, root=root, runner=runner)

    screens = runner.calls[0]
    assert screens[screens.index("--playwright-dir") + 1] == str(tmp_path / "pw")


@pytest.mark.parametrize(
    ("key", "text", "expected"),
    [
        (
            "counts",
            "migration 40 equipment_migration 37 dup_names 0\ngroups 0\nplan 실패 ValueError\n",
            "줄 3 · 실패 1 · 번호 40/37",
        ),
        (
            "revisions",
            "| **합계** | 9 | 17 | 16 | 1 | 0 | 0 | 0 | 0 | 9 | 2 |\n"
            "- 공식버전 — 최신 공식 v4(S4 r3) 됨 · Density 됨 · 이력이 가리키는 리비전 4개\n",
            "리비전 17 = 됨 16 + 멈춤 1 + 확보율멈춤 0 + 막힘 0 + 읽지못함 0; 겹친키 2; "
            "최신공식Density ok",
        ),
        (
            "revisions",
            "| **합계** | 1 | 2 | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |\n"
            "- 공식버전 — 최신 공식 v1(S1 r2) 됨 · Density 멈춤 — ValueError · 이력\n",
            "리비전 2 = 됨 2 + 멈춤 0 + 확보율멈춤 0 + 막힘 0 + 읽지못함 0; 겹친키 0; "
            "최신공식Density ng",
        ),
        ("upeh", json.dumps({"assumed_seconds": 1.25}), "가정 1.25초 ng"),
        (
            "screens",
            "- 앱 기동 1초 · 입장 화면 9초 · 항목 36 — 기록 35 · 미기록 1 · 안 함 0 · "
            "걸린 시간 5분 2초 · **예산 넘어 1 항목 안 돎**\n",
            "A 36 = 기록 35 + 미기록 1 + 안함 0 · 예산 넘어 1 항목 안 돎",
        ),
        (
            "home",
            json.dumps(
                {
                    "phases": [
                        {"phase": "cold_summary", "seconds": 2.5, "figure_count": 8},
                        {"phase": "on_edp", "skipped": "입력 없음"},
                    ]
                }
            ),
            "단계 2 · 건너뜀 1 · cold 2.5초",
        ),
        (
            "real",
            "### 8-1. 환경\n### 8-3. 원천\n- `8-4` 블록이 멈췄다 — IOException\n"
            "### 전송용 요약 (x)\n\n- 8-1 S 41/41 #03\n- 8-3 1 #47\n",
            "블록 2 · 멈춤 1 · 요약 줄 2",
        ),
        (
            "legacy",
            "### 8-2. 기존 결과 대조\n\n### 전송용 요약 (x)\n\n- 8-2L W 0.1% #11\n",
            "블록 1 · 멈춤 0 · 요약 줄 1",
        ),
        (
            "wf",
            "`WF 구분` 값 분포\n\n    ref_data.rq_reqb       TOP 0\n"
            "    rev_data.rq_reqb       읽지 못함 — CatalogException\n",
            "표 2 · 읽지 못함 1",
        ),
    ],
)
def test_each_gist_folds_the_block_to_counts_and_ok_ng(key: str, text: str, expected: str) -> None:
    step = next(step for step in bundle.STEPS if step.key == key)

    assert bundle.gist(step, 0, text, None) == expected


def test_the_runbook_calls_only_the_bundles_own_step_keys() -> None:
    """런북 · 7장 쓰기 규칙이 `--steps` 로 부르는 키는 묶음의 키다 — 자리표나 없는 키가 서지
    않게. 런북 6-2 는 키를 모두 적는다(7장이 그 이름으로 조각을 나눈다). 정례에서 뺀 WF 구분
    확인(`wf`)은 선택 단계라 기본 단계에 들지 않는다 — `--steps` 에 넣을 때만 돈다."""
    keys = {step.key for step in bundle.STEPS}
    runbook = (PROJECT_ROOT / "docs" / "internal_update_runbook.md").read_text(encoding="utf-8")
    rules = (PROJECT_ROOT / "docs" / "rules" / "15-runbook-writing.md").read_text(encoding="utf-8")
    named = {
        key
        for text in (runbook, rules)
        for found in re.findall(r"--steps ([a-z][a-z,]*)", text)
        for key in found.split(",")
        if key
    }
    section = runbook[runbook.index("## 6-2. ") : runbook.index("## 6-3. ")]

    assert named, "런북에 `--steps` 줄이 없다"
    assert named <= keys, sorted(named - keys)
    assert not named & {share.key for share in bundle.USER_SHARES}
    assert all(f"`{key}`" in section for key in keys), section[:200]
    default, _ = bundle.select_steps(None)
    assert default is not None
    assert "wf" not in {step.key for step in default}
    assert next(step for step in bundle.STEPS if step.key == "wf").optional


def test_the_crash_kind_is_read_from_the_last_traceback_line() -> None:
    stderr = (
        b'Traceback (most recent call last):\n  File "x.py", line 1\n'
        b"duckdb.duckdb.IOException: IO Error: DEMO_PATH\n"
    )

    assert bundle.crash_kind(stderr) == "처리 안 된 예외 IOException"
    assert bundle.crash_kind(b"progress only\n") is None


@pytest.fixture(scope="module")
def synthetic_copy(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    folder = tmp_path_factory.mktemp("bundle_copy") / "data"
    folder.mkdir()
    simulation = DuckDBScenarioRepository(folder / bundle.DATABASE_NAME)
    simulation.initialize()
    ensure_initial_scenario(simulation)
    DuckDBEquipmentRepository(folder / bundle.EQUIPMENT_NAME).initialize()
    return folder / bundle.DATABASE_NAME, folder / bundle.EQUIPMENT_NAME


def test_the_fast_steps_run_for_real_on_a_synthetic_copy(
    synthetic_copy: tuple[Path, Path], tmp_path: Path
) -> None:
    database, equipment = synthetic_copy
    output = tmp_path / "deploy-checks.md"

    code = bundle.main(
        [
            "--database",
            str(database),
            "--equipment-database",
            str(equipment),
            "--output",
            str(output),
            "--steps",
            "counts",
        ]
    )

    assert code == bundle.EXIT_OK
    text = _summary(output)
    assert _row(text, "counts")[4] == "0"
    assert _row(text, "counts")[7].startswith("줄 6 · 실패 0 · 번호 ")
    assert "```text\nmigration " in text
    assert " dup_names 0 dup_baselines 0 " in text
    assert str(database.parent) not in text
