# Purpose: 새 입구 「점검 중」 이 까닭 갈래 셋과 까닭 코드를 값 없이 보이는지 지킨다.

"""새 입구 「점검 중」 의 까닭 갈래 · 코드(반박 X1 · 통합 열린 점 6).

새 입구(`scripts/run_web_server.py --cdep`)가 판정 · 기동 · 앱 세우기에서 멈추면 지금 화면으로
물러서지 않고 시작 임시 응답 「점검 중」 을 쥔다. C-DEP 에는 셸 · 로그가 없고 앱이 서지 않아 Admin
「서버 시작 점검」 도 열 수 없으므로 그 화면이 까닭의 유일한 창이다.

- 화면 제목이 판정 거절(`start_refused`) · 기동 실패(`boot_failed`) · DB 마이그레이션 멈춤(코드
  `migration:` 머리)으로 갈린다.
- 참고 줄 · 접힌 진단에 까닭 코드(값 · 경로 · 비밀값 없는 짧은 낱말)와 「입구 칸을 걷고 CI/CD 하면
  지금 화면」 · 「이 동안 상태 검사 200」 줄이 선다. 예외 글(경로 · 비밀값)은 지나지 않는다.
- 마이그레이션 판의 되돌리는 줄은 코드 꼴로 갈린다 — 판 올리기 실패(DB · 파일 번호 · `-changed`)는
  「고친 판 필요」, 예외 종류(잠김 · 열기 · IO · 깨진 DB)는 「다음 시도(5분)에 설 수 있음」.
- 결과 파일 `entry` 칸에 같은 코드가 남는다.
- 시작 스크립트의 실패(까닭 없음)는 앞 까닭을 걷고 지금 판 그대로다.
"""

from __future__ import annotations

import http.client
import json
import socket
import sys
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import duckdb
import pytest
from sso_support import use_config

from capa_simulation import settings, sync_boot
from capa_simulation.api import cdep_entry, host
from capa_simulation.api.app import remember_data_dir
from capa_simulation.auth import names as sso_names
from capa_simulation.auth.config import SsoMode
from capa_simulation.persistence._migration_core import MigrationChanged, MigrationFailed
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.services.object_storage_manifest import FAILURE_CONFIG

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import container_stage  # noqa: E402
import container_start  # noqa: E402
import run_web_server  # noqa: E402

INDEX = "<!doctype html><title>Capa</title><div id=root></div>"
# 예외 글에 섞인 값 — 화면 · 상태 줄에 나오면 안 된다.
SENTINEL_PATH = "/srv/zz-sentinel/data"
SENTINEL_SECRET = "ZZ-SENTINEL-secret-0123456789"


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    return root


@pytest.fixture
def cdep_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """C-DEP 표지가 선 프로세스의 저장소 `data/`(tmp) — 통합인증은 꺼짐 칸으로 끈다."""
    data = tmp_path / "data"
    simulation = data / host.SIMULATION_DB_NAME
    equipment = data / host.EQUIPMENT_DB_NAME
    monkeypatch.setattr(settings, "DATA_DIR", data)
    monkeypatch.setattr(settings, "DUCKDB_PATH", simulation)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", equipment)
    monkeypatch.setattr(
        sync_boot, "MANAGED_PATHS", {simulation: "simulation", equipment: "equipment"}
    )
    monkeypatch.setenv(sso_names.ENV_CDEP_CONTAINER, sso_names.CDEP_CONTAINER_VALUE)
    monkeypatch.setenv(sso_names.ENV_SSO, "off")
    return data


@pytest.fixture(autouse=True)
def _restore_data_place() -> Iterator[None]:
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    yield
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    remember_data_dir(None)


@pytest.fixture
def report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """시작 스크립트가 남긴 결과 파일(입구 칸 react)."""
    path = tmp_path / "data" / "temp" / "container_start.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    cell = container_start.entry_cell("react", "react", None)
    path.write_text(json.dumps({"steps": {}, "entry": cell}), encoding="utf-8")
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", path)
    return path


class FakeStage:
    """임시 응답 대역 — 쥔 까닭(`EntryHold`)만 모은다."""

    def __init__(self) -> None:
        self.entries: list[Any] = []

    def step(self, name: str) -> None:
        pass

    def attempt(self, number: int) -> None:
        pass

    def fail(self, number: int, kind: str, *, wait_seconds: float, entry: Any = None) -> None:
        assert kind == FAILURE_CONFIG
        self.entries.append(entry)

    def close(self) -> None:
        pass


class _Stop(Exception):
    """「점검 중」 쥐기 되풀이를 시험에서 끊는 표지."""


def _stop(_seconds: float) -> None:
    raise _Stop


def _args(*extra: str) -> Any:
    return run_web_server.build_parser().parse_args(
        ["--cdep", "--host", "0.0.0.0", "--port", "8080", *extra]
    )


def _no_calls() -> dict[str, Callable[..., object]]:
    return {name: (lambda *_a: None) for name in cdep_entry.BOOT_ORDER}


def _held_once(**options: Any) -> FakeStage:
    """`serve_cdep` 를 첫 「점검 중」 쥐기까지 돌린다."""
    stage = FakeStage()
    with pytest.raises(_Stop):
        run_web_server.serve_cdep(
            _args(*options.pop("extra", ())),
            open_stage=lambda _port, _env: stage,
            serve=lambda *_a, **_k: pytest.fail("멈추면 새 서버를 띄우지 않는다"),
            sleep=_stop,
            **options,
        )
    return stage


def _state(hold: container_stage.EntryHold | None, **changes: Any) -> container_stage.StageState:
    return container_stage.StageState(
        started_at=1000.0,
        attempt=1,
        kind=FAILURE_CONFIG,
        failed_at=1010.0,
        next_at=1310.0,
        entry=None if hold is None else hold.checked(),
        **changes,
    )


# ---------------------------------------------------------------- 낱말 · 화면
def test_the_reason_words_are_one_table() -> None:
    assert container_stage.ENTRY_REFUSED == cdep_entry.REASON_START_REFUSED
    assert container_stage.ENTRY_BOOT == cdep_entry.REASON_BOOT_FAILED
    assert run_web_server.REASON_START_REFUSED == cdep_entry.REASON_START_REFUSED
    assert run_web_server.REASON_BOOT_FAILED == cdep_entry.REASON_BOOT_FAILED
    assert container_stage.ENTRY_MIGRATION_PREFIX.startswith(container_stage.ENTRY_MIGRATION)
    assert container_stage.ENTRY_ROLLBACK.count(container_start.ENTRY_ENV) == 1


@pytest.mark.parametrize(
    ("reason", "code", "screen"),
    [
        ("start_refused", "missing_setting:CAPA_CDEP_CONTAINER", "start_refused"),
        ("start_refused", "import_error:capa_simulation.api.host", "start_refused"),
        ("boot_failed", "boot:RuntimeError", "boot_failed"),
        ("start_refused", "migration:simulation-0041", "migration"),
        ("boot_failed", "migration:equipment-IOException", "migration"),
    ],
)
def test_each_hold_has_its_own_title_and_carries_the_code(
    reason: str, code: str, screen: str
) -> None:
    view = container_stage.stage_view(_state(container_stage.EntryHold(reason, code)))

    title, why, label = container_stage.ENTRY_SCREENS[screen]
    assert (view.tone, view.chip) == (container_stage.TONE_CHECK, container_stage.CHIP_MAINTENANCE)
    assert (view.title, view.reasons) == (title, (why,))
    assert view.reference == f"{reason} · {code}"
    rollback = {
        "migration:simulation-0041": container_stage.ENTRY_MIGRATION_ROLLBACK,
        "migration:equipment-IOException": container_stage.ENTRY_MIGRATION_RETRY,
    }.get(code, container_stage.ENTRY_ROLLBACK)
    assert view.diagnostics == (
        f"{label} · {reason}",
        f"까닭 코드 {code}",
        rollback,
        container_stage.ENTRY_HEALTH,
        "시도 1회",
    )
    assert (view.until, view.until_label) == (1310.0, container_stage.LABEL_NEXT_CHECK)
    trying = container_stage.stage_view(
        replace(_state(container_stage.EntryHold(reason, code)), attempt=2, trying=True)
    )
    assert trying.progress == "다시 확인하는 중" and trying.title == title


def test_the_migration_hold_does_not_send_the_operator_to_the_entry_field() -> None:
    """마이그레이션 멈춤은 입구 칸을 걷어도 풀리지 않는다 — 지금 화면도 첫 접속 때 같은
    마이그레이션을 건다. 그 판은 「걷고 CI/CD 하면 지금 화면」 줄 대신 「고친 판 필요」 줄을
    싣는다."""
    hold = container_stage.EntryHold("start_refused", "migration:simulation-0041")
    view = container_stage.stage_view(_state(hold))

    assert container_stage.ENTRY_ROLLBACK not in view.diagnostics
    assert container_stage.ENTRY_MIGRATION_ROLLBACK in view.diagnostics
    assert container_stage.ENTRY_HEALTH in view.diagnostics


@pytest.mark.parametrize(
    ("code", "release"),
    [
        ("migration:simulation-0041", True),
        ("migration:equipment-0007-changed", True),
        ("migration:simulation", True),
        ("migration:simulation-changed", True),
        ("migration:equipment-IOException", False),
        ("migration:simulation-ConnectionException", False),
        ("migration:simulation-PermissionError", False),
    ],
)
def test_a_migration_stop_by_the_database_waits_for_the_next_try_not_a_new_release(
    code: str, release: bool
) -> None:
    """판 올리기 실패(파일 번호 · 바뀐 파일 · 번호 없음 — `host.migration_code`)만 「고친 판 필요」
    다. 예외 종류 코드(잠김 · 열기 · IO · 깨진 DB)는 DB 를 쥔 것이 풀리면 다음 시도에 설 수 있어
    「다음 시도(5분)에 설 수 있음 · 계속되면 칸을 걷고 CI/CD」 를 싣는다(런북 초안 5-1 과 같은 말) —
    제목 · 까닭은 같은 판이다."""
    view = container_stage.stage_view(_state(container_stage.EntryHold("start_refused", code)))

    assert view.title == container_stage.ENTRY_SCREENS["migration"][0]
    assert container_stage.ENTRY_ROLLBACK not in view.diagnostics
    lines = (container_stage.ENTRY_MIGRATION_ROLLBACK, container_stage.ENTRY_MIGRATION_RETRY)
    expected, other = lines if release else lines[::-1]
    assert expected in view.diagnostics and other not in view.diagnostics


def test_the_retry_line_names_the_hold_interval() -> None:
    """「다음 시도(5분)」 는 새 입구가 「점검 중」 을 쥐고 다시 해 보는 간격이다."""
    assert run_web_server.HOLD_SECONDS == 5 * 60
    assert "다음 시도(5분)" in container_stage.ENTRY_MIGRATION_RETRY


def test_the_three_titles_differ_from_each_other_and_from_the_setting_screen() -> None:
    titles = {title for title, _why, _label in container_stage.ENTRY_SCREENS.values()}
    assert len(titles) == 3
    assert container_stage.HUMAN_SCREENS[FAILURE_CONFIG][0] not in titles


@pytest.mark.parametrize(
    "code",
    [
        "",
        f"missing_setting:{SENTINEL_PATH}",
        "boot:두 낱말",
        "Boot:RuntimeError",
        f"import_error:{'x' * 120}",
        "a:b:c:d:e",
        "boot:RuntimeError\n<script>",
    ],
)
def test_a_code_that_is_not_a_short_word_is_not_shown(code: str) -> None:
    view = container_stage.stage_view(_state(container_stage.EntryHold("start_refused", code)))

    assert view.reference == f"start_refused · {container_stage.ENTRY_CODE_UNKNOWN}"
    assert f"까닭 코드 {container_stage.ENTRY_CODE_UNKNOWN}" in view.diagnostics


def test_an_unknown_reason_word_keeps_the_setting_screen() -> None:
    assert container_stage.EntryHold("fallback", "boot:X").checked() is None
    view = container_stage.stage_view(_state(container_stage.EntryHold("fallback", "boot:X")))
    assert view == container_stage.stage_view(_state(None))
    assert view.title == container_stage.HUMAN_SCREENS[FAILURE_CONFIG][0]


# ---------------------------------------------------------------- 임시 응답(진짜 포트)
def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _ask(port: int, path: str) -> tuple[int, dict[str, str], str]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", path)
        answer = connection.getresponse()
        return answer.status, dict(answer.getheaders()), answer.read().decode("utf-8")
    finally:
        connection.close()


def test_a_start_script_failure_clears_the_entry_and_renders_as_before() -> None:
    port = _free_port()
    opened = container_stage.open_stage(port)
    assert opened.bound
    try:
        opened.fail(1, FAILURE_CONFIG, wait_seconds=300)
        before = container_stage.stage_view(opened._server.display.read())  # type: ignore[union-attr]
        hold = container_stage.EntryHold("boot_failed", "boot:ValueError")
        opened.fail(2, FAILURE_CONFIG, wait_seconds=300, entry=hold)
        held = opened._server.display.read()  # type: ignore[union-attr]
        assert held.entry == hold
        opened.fail(3, FAILURE_CONFIG, wait_seconds=300)
        after = opened._server.display.read()  # type: ignore[union-attr]
    finally:
        opened.close()

    assert after.entry is None
    view = container_stage.stage_view(after)
    assert (view.title, view.reference) == (before.title, before.reference)
    assert view.diagnostics[:2] == before.diagnostics[:2]


def test_the_page_shows_the_title_and_code_but_not_the_error_text(
    report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """진짜 임시 응답으로 판정 거절을 쥔다 — 쪽 · 상태 줄에 제목 · 코드 · 되돌리는 줄이 서고, 예외
    글의 경로 · 비밀값은 없다. 상태 검사는 200 + 임시 응답 표지다(CI/CD 는 성공으로 보인다)."""
    port = _free_port()
    seen: dict[str, Any] = {}

    def refuse(_environ: object) -> object:
        raise host.HostStartError(
            f"폴더 {SENTINEL_PATH} 비밀 {SENTINEL_SECRET}",
            code=f"missing_setting:{sso_names.ENV_CDEP_CONTAINER}",
        )

    def look(_seconds: float) -> None:
        seen["page"] = _ask(port, "/")
        seen["status"] = _ask(port, container_stage.STATUS_SUFFIX)
        seen["health"] = _ask(port, container_stage.HEALTH_SUFFIX)
        raise _Stop

    monkeypatch.setattr(cdep_entry, "preflight", refuse)
    args = _args()
    args.port = port
    with pytest.raises(_Stop):
        run_web_server.serve_cdep(args, sleep=look)

    code = f"missing_setting:{sso_names.ENV_CDEP_CONTAINER}"
    page = seen["page"][2]
    title = container_stage.ENTRY_SCREENS["start_refused"][0]
    assert title in page and code in page
    assert container_stage.ENTRY_ROLLBACK in page and container_stage.ENTRY_HEALTH in page
    assert title in seen["status"][2]
    for text in (page, seen["status"][2]):
        assert SENTINEL_PATH not in text and SENTINEL_SECRET not in text
    status, headers, body = seen["health"]
    assert (status, body) == (200, "ok") and headers.get(container_stage.STAGE_HEADER) == "1"
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert (cell["reason"], cell["code"]) == ("start_refused", code)


# ---------------------------------------------------------------- 까닭 코드 — 갈래마다
def test_a_missing_mark_is_a_missing_setting_code(
    report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(sso_names.ENV_CDEP_CONTAINER, raising=False)

    stage = _held_once()

    assert stage.entries == [
        container_stage.EntryHold("start_refused", "missing_setting:CAPA_CDEP_CONTAINER")
    ]
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert cell["code"] == "missing_setting:CAPA_CDEP_CONTAINER"


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (
            ModuleNotFoundError("없음", name="capa_simulation.api.zz_broken"),
            "import_error:capa_simulation.api.zz_broken",
        ),
        (ImportError("없음", name=SENTINEL_PATH), "import_error"),
        (ImportError("없음"), "import_error"),
        (OSError(SENTINEL_PATH), "preflight:OSError"),
    ],
)
def test_an_import_or_unexpected_failure_in_the_preflight_gets_a_word_code(
    report: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException, code: str
) -> None:
    def broken(_environ: object) -> object:
        raise error

    monkeypatch.setattr(cdep_entry, "preflight", broken)

    stage = _held_once()

    assert stage.entries == [container_stage.EntryHold("start_refused", code)]
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert (cell["reason"], cell["code"]) == ("start_refused", code)


def _fail_initialize(
    monkeypatch: pytest.MonkeyPatch, repository: type, error: BaseException
) -> None:
    def initialize(_self: object) -> object:
        raise error

    monkeypatch.setattr(repository, "initialize", initialize)


def _sql_failure(text: str) -> MigrationFailed:
    try:
        try:
            raise duckdb.ProgrammingError(f"{SENTINEL_SECRET} {SENTINEL_PATH}")
        except duckdb.ProgrammingError as cause:
            raise MigrationFailed(text) from cause
    except MigrationFailed as error:
        return error


@pytest.mark.parametrize(
    ("repository", "error", "code"),
    [
        (
            DuckDBScenarioRepository,
            _sql_failure(
                "시뮬레이션 마이그레이션을 적용하지 못했습니다: 0041_global_process_group.sql"
            ),
            "migration:simulation-0041",
        ),
        (
            DuckDBEquipmentRepository,
            MigrationChanged("이미 적용된 설비 마이그레이션이 변경되었습니다: 0007_zz.sql"),
            "migration:equipment-0007-changed",
        ),
        (
            DuckDBScenarioRepository,
            MigrationFailed("시뮬레이션 마이그레이션을 적용하지 못했습니다"),
            "migration:simulation",
        ),
        (
            DuckDBEquipmentRepository,
            duckdb.IOException(f"Could not set lock on file {SENTINEL_PATH}"),
            "migration:equipment-IOException",
        ),
    ],
    ids=["sql", "changed", "no-number", "locked"],
)
def test_a_migration_stop_is_its_own_screen_with_the_database_and_number(
    cdep_data: Path,
    report: Path,
    monkeypatch: pytest.MonkeyPatch,
    repository: type,
    error: BaseException,
    code: str,
) -> None:
    _fail_initialize(monkeypatch, repository, error)

    stage = _held_once()

    assert stage.entries == [container_stage.EntryHold("start_refused", code)]
    view = container_stage.stage_view(_state(stage.entries[0]))
    assert view.title == container_stage.ENTRY_SCREENS["migration"][0]
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert (cell["reason"], cell["code"]) == ("start_refused", code)


def test_a_real_changed_migration_carries_the_database_and_file_number(tmp_path: Path) -> None:
    """진짜 판 올리기 길(`initialize` 를 바꾸지 않음) — 적용된 파일의 체크섬을 바꾸면 그 파일 번호가
    코드에 실린다(예외 글 끝 `: <파일 이름>` 을 읽는다)."""
    simulation = tmp_path / host.SIMULATION_DB_NAME
    equipment = tmp_path / host.EQUIPMENT_DB_NAME
    DuckDBScenarioRepository(simulation).initialize()
    with duckdb.connect(str(simulation)) as connection:
        first = connection.execute(
            "SELECT version, name FROM app_meta.schema_migration ORDER BY version LIMIT 1"
        ).fetchone()
        assert first is not None
        connection.execute(
            "UPDATE app_meta.schema_migration SET checksum = 'zz' WHERE version = ?", [first[0]]
        )

    with pytest.raises(host.HostStartError) as caught:
        host.migrate_databases(simulation, equipment)

    number = str(first[1]).split("_", 1)[0]
    assert caught.value.code == f"migration:simulation-{number}-changed"
    assert container_stage.EntryHold("start_refused", caught.value.code).checked() == (
        container_stage.EntryHold("start_refused", caught.value.code)
    )


def test_the_migration_screen_words_are_the_streamlit_boot_stop_words() -> None:
    """마이그레이션 멈춤 판의 제목은 지금 앱 시작 실패 판의 같은 갈래 글(한 개념 한 이름)이다."""
    title = container_stage.ENTRY_SCREENS["migration"][0]
    assert host.START_UPDATE_LINE.startswith(title)


def test_a_failing_sso_start_is_a_boot_code_and_a_failing_build_is_a_build_code(
    cdep_data: Path, report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def sso_fails() -> object:
        raise ValueError(SENTINEL_SECRET)

    calls = {**_no_calls(), "start_sso": sso_fails}
    stage = _held_once(calls=calls)
    assert stage.entries == [container_stage.EntryHold("boot_failed", "boot:ValueError")]

    def build_fails(*_a: object, **_k: object) -> object:
        raise KeyError(SENTINEL_SECRET)

    monkeypatch.setattr(cdep_entry, "build_app", build_fails)
    stage = _held_once(calls=_no_calls())
    assert stage.entries == [container_stage.EntryHold("boot_failed", "build:KeyError")]
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert (cell["reason"], cell["code"], cell["detail"]) == (
        "boot_failed",
        "build:KeyError",
        "KeyError",
    )


def test_a_missing_gate_is_a_plug_code(cdep_data: Path, www: Path) -> None:
    assert use_config().mode is SsoMode.ON
    plan = cdep_entry.preflight({sso_names.ENV_CDEP_CONTAINER: sso_names.CDEP_CONTAINER_VALUE})

    with pytest.raises(host.HostStartError) as caught:
        host.build_host(plan, www, require_data_dir=True)

    assert caught.value.code == "plug:session_gate"
    assert run_web_server.entry_code(caught.value, run_web_server.PHASE_BUILD) == caught.value.code


def test_the_data_place_refusals_carry_their_side(
    cdep_data: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = tmp_path / "other"
    other.mkdir()
    with pytest.raises(host.HostStartError) as outside:
        host.data_paths(other)
    assert outside.value.code == "data_place:outside"

    monkeypatch.setattr(sync_boot, "MANAGED_PATHS", {tmp_path / "x.duckdb": "simulation"})
    with pytest.raises(host.HostStartError) as diverged:
        host.data_paths(cdep_data)
    assert diverged.value.code == "data_place:diverged"


def test_a_success_after_a_hold_clears_the_code(
    cdep_data: Path, www: Path, report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[int] = []

    def flaky(*_a: object, **_k: object) -> object:
        built.append(1)
        if len(built) == 1:
            raise RuntimeError("한 번 넘어짐")
        return "app"

    monkeypatch.setattr(cdep_entry, "build_app", flaky)
    stage = FakeStage()
    run_web_server.serve_cdep(
        _args("--www", str(www)),
        open_stage=lambda _port, _env: stage,
        serve=lambda *_a, **_k: None,
        calls=_no_calls(),
        sleep=lambda _seconds: None,
    )

    assert stage.entries == [container_stage.EntryHold("boot_failed", "build:RuntimeError")]
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert (cell["reason"], cell["code"], cell["attempts"]) == (None, "", 2)
