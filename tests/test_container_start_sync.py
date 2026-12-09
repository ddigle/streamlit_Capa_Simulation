# Purpose: 시작 스크립트의 임시 응답 · 프로필 · 점검 · 두 DB 받기 차례와 결과 칸을 고정한다.

"""시작 스크립트의 동기화 몫(`scripts/container_start.py`).

앱이 뜨는 길이 둘로 갈린다 — `managed` 는 「이번 실행의 `boot-pull` 이 종료 코드 0」 한 길뿐이고,
그 밖은 어떤 실패에도 뜬다. 하위 프로세스 · `exec` · 임시 응답은 가짜다. 임시 응답 자체는
`test_container_stage.py` 가, 실제 `aws` 왕복은 `test_object_storage_real_aws.py` 가 본다. 값은 모두
합성이다.
"""

from __future__ import annotations

import configparser
import json
import os
import signal
import socket
import stat
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from types import FrameType, SimpleNamespace

import pytest

import capa_simulation.settings as settings
from capa_simulation.auth import names as sso_names
from capa_simulation.components import container_start_check as start_check
from capa_simulation.io import container_start_report as report_contract
from capa_simulation.io import object_storage

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import container_stage  # noqa: E402
import container_start  # noqa: E402
from s3_mock_store import MockStore, start_mock  # noqa: E402

FAKE_ACCESS_KEY = "FAKE-s3-access-key-0001"
FAKE_SECRET_KEY = "FAKE-s3-secret-key-0123456789-abcdefghij"
FAKE_BUCKET = "Demo_ops_bucket"
FAKE_PROFILE = "demo-container-profile"
FAKE_ARTIFACTORY_TOKEN = "FAKE-artifactory-token-0000"
FAKE_BDQ_TOKEN = "FAKE-bdq-login-token-0000"
CLOSED_ENDPOINT = "http://127.0.0.1:9"
POINTER_KEY = "generations/heads/999999999999__s000000000001__e000000000001__0123abcd.json"
DOWNLOADED = {
    "kind": None,
    "action": "downloaded",
    "seq": 7,
    "previous_upload_utc": "2026-11-07T00:00:00Z",
    "total_bytes": 2048,
    "seconds": 2.5,
}

Answer = subprocess.CompletedProcess[str] | BaseException


def _line(stdout: str = "", code: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout=stdout, stderr="")


def _boot(payload: Mapping[str, object], code: int = 0) -> subprocess.CompletedProcess[str]:
    noise = "import 잡음\n"
    return _line(noise + json.dumps(payload, ensure_ascii=False) + "\n", code)


def _failed(kind: str) -> subprocess.CompletedProcess[str]:
    return _boot({"kind": kind, "action": None, "seq": None}, code=1)


def _is_boot_pull(args: Sequence[str]) -> bool:
    return "boot-pull" in args


class Runner:
    """하위 프로세스 대역. 부른 차례를 `log` 에 남긴다."""

    def __init__(
        self,
        log: list[str],
        boot: Sequence[Answer] = (),
        *,
        aws: Callable[[Sequence[str]], Answer] | None = None,
    ) -> None:
        self.log = log
        self.boot = list(boot)
        self.aws = aws or (lambda args: _line(f"aws-cli/{report_contract.AWS_CLI_VERSION} Python"))
        self.calls: list[list[str]] = []
        self.envs: list[dict[str, str]] = []

    def __call__(
        self, args: Sequence[str], *, timeout: float, env: Mapping[str, str]
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(args))
        self.envs.append(dict(env))
        if args[0] == "aws":
            self.log.append("aws")
            return _raise_or_give(self.aws(args))
        if _is_boot_pull(args):
            self.log.append("boot-pull")
            return _raise_or_give(self.boot.pop(0))
        code = args[2]
        if container_start.PROBE_MARKER in code:
            self.log.append("설치 확인")
            return _line(f"{container_start.PROBE_MARKER} ok 9.9.9\n")
        return _line(f"{container_start._DUCKDB_PROBE_MARKER} 800.0 MiB | 2\n")

    @property
    def boot_calls(self) -> int:
        return sum(1 for call in self.calls if _is_boot_pull(call))


def _raise_or_give(answer: Answer) -> subprocess.CompletedProcess[str]:
    if isinstance(answer, BaseException):
        raise answer
    return answer


class FakeStage(container_stage.Stage):
    """임시 응답에 알린 차례를 적는다 — (「begin」, 받는 서버) · (「step」, 단계) ·
    (「attempt」, n) · (「fail」, n, 갈래, 기다릴 초)."""

    def __init__(self, log: list[str]) -> None:
        super().__init__(None)
        self.log = log
        self.shown: list[tuple[object, ...]] = []
        self.facts: list[container_stage.StageFacts | None] = []
        self.log.append("임시 응답")

    def begin(self, *, managed: bool) -> None:
        self.shown.append(("begin", managed))

    def step(self, name: str) -> None:
        self.shown.append(("step", name))

    def attempt(self, number: int) -> None:
        self.shown.append(("attempt", number))

    def fail(
        self,
        number: int,
        kind: str,
        *,
        wait_seconds: float,
        facts: container_stage.StageFacts | None = None,
        entry: container_stage.EntryHold | None = None,
    ) -> None:
        self.shown.append(("fail", number, kind, wait_seconds))
        self.facts.append(facts)

    @property
    def failures(self) -> list[tuple[object, ...]]:
        return [event for event in self.shown if event[0] == "fail"]

    def close(self) -> None:
        if "닫기" not in self.log:
            self.log.append("닫기")


class Stay(Exception):
    """물러나는 차례를 끊는 시험 표지 — 실제로는 영원히 되풀이한다."""


@pytest.fixture
def box(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    monkeypatch.setattr(
        settings, "CONTAINER_START_REPORT_PATH", tmp_path / "temp" / "container_start.json"
    )
    monkeypatch.setattr(
        object_storage,
        "CAPABILITIES_PATH",
        PROJECT_ROOT / "config" / "object_storage_capabilities.json",
    )
    log: list[str] = []
    stages: list[FakeStage] = []

    def open_stage(port: int, **_options: object) -> container_stage.Stage:
        stage = FakeStage(log)
        stages.append(stage)
        return stage

    monkeypatch.setattr(container_stage, "open_stage", open_stage)
    home = tmp_path / "home"
    home.mkdir()
    previous = Path.cwd()
    yield SimpleNamespace(folder=tmp_path, home=home, log=log, stages=stages, slept=[])
    os.chdir(previous)


def _environ(box: SimpleNamespace, **extra: str) -> dict[str, str]:
    return {
        "HOME": str(box.home),
        "PATH": "/usr/bin",
        "HOSTNAME": "demo-pod-0",
        sso_names.ENV_S3_ACCESS_KEY: FAKE_ACCESS_KEY,
        sso_names.ENV_S3_SECRET_KEY: FAKE_SECRET_KEY,
        sso_names.ENV_S3_BUCKET: FAKE_BUCKET,
        sso_names.ENV_S3_ENDPOINT: CLOSED_ENDPOINT,
        object_storage.PROFILE_ENV: FAKE_PROFILE,
        "CAPA_ARTIFACTORY_TOKEN": FAKE_ARTIFACTORY_TOKEN,
        "CAPA_BDQ_TOKEN": FAKE_BDQ_TOKEN,
        **extra,
    }


def _managed(box: SimpleNamespace, **extra: str) -> dict[str, str]:
    return _environ(box, CAPA_S3_SYNC_MODE="managed", **extra)


def _start(
    box: SimpleNamespace,
    environ: Mapping[str, str],
    runner: Runner,
    *,
    stay_after: int | None = None,
) -> list[tuple[str, list[str], dict[str, str]]]:
    """시작 스크립트를 돌린다. `stay_after` 번 물러나면 끊는다 — 앱이 뜨지 않았는지 보려고."""
    launched: list[tuple[str, list[str], dict[str, str]]] = []

    def exec_app(file: str, args: list[str], env: dict[str, str]) -> None:
        box.log.append("앱")
        launched.append((file, list(args), dict(env)))

    def sleep(seconds: float) -> None:
        box.slept.append(seconds)
        if stay_after is not None and len(box.slept) >= stay_after:
            raise Stay

    container_start.main(
        ["--credential-dir", str(box.folder / "credential")],
        environ=dict(environ),
        runner=runner,
        exec_app=exec_app,
        sleep=sleep,
    )
    return launched


def _report() -> dict[str, object]:
    written = json.loads(settings.CONTAINER_START_REPORT_PATH.read_text(encoding="utf-8"))
    assert isinstance(written, dict)
    return written


def _sync() -> dict[str, object]:
    sync = _report()["sync"]
    assert isinstance(sync, dict)
    return sync


def _step(name: str) -> dict[str, str]:
    steps = _sync()["steps"]
    assert isinstance(steps, dict)
    step = steps[name]
    assert isinstance(step, dict)
    return step


# --------------------------------------------------------------------------- 차례
def test_the_stage_comes_first_and_the_app_only_after_the_pull(box: SimpleNamespace) -> None:
    runner = Runner(box.log, [_boot(DOWNLOADED)])

    launched = _start(box, _managed(box), runner)

    assert len(launched) == 1
    assert box.log[0] == "임시 응답"
    assert box.log.index("aws") < box.log.index("설치 확인") < box.log.index("boot-pull")
    assert box.log[-3:] == ["boot-pull", "닫기", "앱"]


def test_the_stage_follows_the_steps_of_a_pulling_server(box: SimpleNamespace) -> None:
    """단계마다 알린다 — 설치 단계에 「데이터 받는 중」 이 서지 않게(머리글은 단계를 따른다)."""
    _start(box, _managed(box), Runner(box.log, [_boot(DOWNLOADED)]))

    assert box.stages[0].shown == [
        ("begin", True),
        ("step", container_stage.STEP_INSTALL),
        ("step", container_stage.STEP_PULL),
        ("attempt", 1),
    ]


def test_a_local_server_does_as_before_apart_from_the_stage(box: SimpleNamespace) -> None:
    """키도 모드도 없으면 프로필 · 점검 · 받기를 건너뛰고 시각대 줄만 남긴다. 설치 240초는 임시
    응답이 덮는다."""
    environ = {"HOME": str(box.home), "PATH": "/usr/bin"}
    runner = Runner(box.log)

    launched = _start(box, environ, runner)

    assert len(launched) == 1
    assert box.log == ["임시 응답", "설치 확인", "닫기", "앱"]
    assert not (box.home / ".aws").exists()
    sync = _sync()
    assert list(sync) == ["steps"]
    steps = sync["steps"]
    assert isinstance(steps, dict) and list(steps) == [report_contract.SYNC_STEP_TIMEZONE]
    assert box.stages[0].shown == [("begin", False), ("step", container_stage.STEP_INSTALL)]


def test_keys_without_the_mode_check_the_way_but_do_not_pull(box: SimpleNamespace) -> None:
    """첫 CI/CD 로 aws 판 · 연결을 보는 판 — 앱은 빈 디스크로 뜬다."""
    runner = Runner(box.log)

    launched = _start(box, _environ(box), runner)

    assert len(launched) == 1
    assert runner.boot_calls == 0
    assert (box.home / ".aws" / "credentials").is_file()
    assert _step(report_contract.SYNC_STEP_PULL)["status"] == report_contract.STATUS_SKIPPED
    assert _step(report_contract.SYNC_STEP_CLI)["status"] == report_contract.STATUS_OK


def _bucket_with(*keys: str) -> Callable[[Sequence[str]], Answer]:
    """목록에 포인터가 있는 버킷을 답하는 aws 대역."""

    def answer(args: Sequence[str]) -> Answer:
        if "list-objects-v2" in args:
            return _line(json.dumps({"Contents": [{"Key": key} for key in keys]}))
        return _line(f"aws-cli/{report_contract.AWS_CLI_VERSION} Python")

    return answer


def _reachable_ecs(monkeypatch: pytest.MonkeyPatch) -> None:
    ok = container_start.StepResult(report_contract.STATUS_OK, "닿음")
    monkeypatch.setattr(container_start, "ecs_step", lambda _url: ok)


@pytest.mark.parametrize(
    "extra",
    [{}, {"CAPA_S3_SYNC_MODE": "local"}, {"CAPA_S3_SYNC_MODE": " local "}],
    ids=["blank", "local", "local-with-spaces"],
)
def test_a_forgotten_mode_over_a_bucket_with_generations_leaves_a_mark(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, extra: dict[str, str]
) -> None:
    """모드 칸을 빠뜨렸거나 `local` 로 남긴 CI/CD — 알리지 않으면 빈 시드 앱에 저장한 것이 다음
    CI/CD 에 사라진다. 이 스크립트가 도는 C-DEP 에서는 빈 칸과 `local` 이 같은 길이다(표가 빈 값을
    받지 않아 `local` 을 적는다 — 리뷰 202611111500 보드 R2)."""
    _reachable_ecs(monkeypatch)
    runner = Runner(box.log, aws=_bucket_with(POINTER_KEY))

    launched = _start(box, _environ(box, **extra), runner)

    assert len(launched) == 1
    assert _sync()["head_ignored"] is True
    reason = _step(report_contract.SYNC_STEP_PULL)["reason"]
    assert "버킷의 정본을 받지 않음" in reason and "비었거나 local" in reason


@pytest.mark.parametrize(
    ("keys", "extra"),
    [
        ((), {}),
        ((), {"CAPA_S3_SYNC_MODE": "local"}),
        ((POINTER_KEY,), {"CAPA_S3_SYNC_MODE": "Local"}),
        ((POINTER_KEY,), {"CAPA_S3_SYNC_MODE": " "}),
    ],
    ids=["empty-bucket", "local-empty-bucket", "mistyped-mode", "only-spaces"],
)
def test_no_mark_without_a_forgotten_mode(
    box: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    keys: tuple[str, ...],
    extra: dict[str, str],
) -> None:
    """이관 전의 첫 CI/CD 는 알릴 것이 없다. 앱이 바른 `local` 로 읽지 않는 값(다른 철자 · 공백만)은
    앱이 `SY-01` 로 알리므로 표지를 세우지 않는다."""
    _reachable_ecs(monkeypatch)

    _start(box, _environ(box, **extra), Runner(box.log, aws=_bucket_with(*keys)))

    assert _step(report_contract.SYNC_STEP_BUCKET)["status"] == report_contract.STATUS_OK
    assert not _sync().get("head_ignored")
    assert _sync()["head_unchecked"] == []


def test_a_mistyped_mode_does_not_pull_and_the_app_still_starts(box: SimpleNamespace) -> None:
    """2026-10-22 결정 (다) — 앱은 뜨고 `SY-01` 이 알린다. 올리지도 않으니 정본을 덮지 않는다."""
    runner = Runner(box.log)

    launched = _start(box, _environ(box, CAPA_S3_SYNC_MODE="Managed"), runner)

    assert len(launched) == 1
    assert runner.boot_calls == 0
    assert _step(report_contract.SYNC_STEP_PULL)["status"] == report_contract.STATUS_SKIPPED


def test_a_broken_config_with_the_mode_set_stays_rather_than_start_empty(
    box: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """모드는 환경변수에 있다 — 설정 파일이 깨졌다고 `local` 로 내려앉아 빈 DB 로 뜨면 안 된다."""
    broken = tmp_path / "object_storage.json"
    broken.write_text("{", encoding="utf-8")
    monkeypatch.setattr(object_storage, "CONFIG_PATH", broken)
    runner = Runner(box.log, [_failed("config")])

    with pytest.raises(Stay):
        _start(box, _managed(box), runner, stay_after=1)

    assert runner.boot_calls == 1
    assert "앱" not in box.log


def test_a_broken_config_without_the_mode_still_starts_the_app(
    box: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = tmp_path / "object_storage.json"
    broken.write_text("{", encoding="utf-8")
    monkeypatch.setattr(object_storage, "CONFIG_PATH", broken)

    launched = _start(box, {"HOME": str(box.home)}, Runner(box.log))

    assert len(launched) == 1


# --------------------------------------------------------------------------- 받기
def test_a_failed_pull_backs_off_and_only_success_starts_the_app(box: SimpleNamespace) -> None:
    runner = Runner(
        box.log, [_failed("unreachable"), _failed("timeout"), _failed("other"), _boot(DOWNLOADED)]
    )

    launched = _start(box, _managed(box), runner)

    assert box.slept == [5, 10, 20]
    assert len(launched) == 1
    assert runner.boot_calls == 4
    assert box.stages[0].failures == [
        ("fail", 1, "unreachable", 5),
        ("fail", 2, "timeout", 10),
        ("fail", 3, "other", 20),
    ]
    # 시도마다 「받는 중」 을 먼저 알린다 — 앞 실패 낱말이 다음 시도 내내 남지 않게.
    assert [event for event in box.stages[0].shown if event[0] == "attempt"] == [
        ("attempt", number) for number in (1, 2, 3, 4)
    ]
    assert _sync()["pull_attempts"] == 4


def test_each_try_clears_the_download_mark_that_the_stage_asks_about(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """받기는 하위 프로세스라 실제 내려받기로 넘어간 순간은 그 프로세스가 남기는 표지로만 안다 —
    시도마다 앞 시도(앞 실행)의 표지를 지우고 그 자리를 넘기며, 임시 응답은 그 표지를 묻는다.
    앱으로 넘어가며 지운다."""
    asked: dict[str, object] = {}

    def open_stage(port: int, **options: object) -> container_stage.Stage:
        asked.update(options)
        stage = FakeStage(box.log)
        box.stages.append(stage)
        return stage

    monkeypatch.setattr(container_stage, "open_stage", open_stage)
    mark = container_start.boot_download_mark()
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.touch()
    given: list[Path] = []
    left: list[bool] = []
    seen: list[bool | None] = []

    def ask() -> bool | None:
        question = asked.get("download_seen")
        return bool(question()) if callable(question) else None

    class Downloading(Runner):
        def __call__(
            self, args: Sequence[str], *, timeout: float, env: Mapping[str, str]
        ) -> subprocess.CompletedProcess[str]:
            if _is_boot_pull(args):
                path = Path(args[list(args).index("--download-mark") + 1])
                given.append(path)
                left.append(path.exists())
                seen.append(ask())
                path.touch()
                seen.append(ask())
            return super().__call__(args, timeout=timeout, env=env)

    runner = Downloading(box.log, [_failed("corrupt"), _boot(DOWNLOADED)])

    # 받기 실패는 영원히 되풀이한다 — 시험이 어긋나도 멈추게 세 번째 물러남에서 끊는다.
    launched = _start(box, _managed(box), runner, stay_after=3)

    assert len(launched) == 1
    assert given == [mark, mark] and mark.parent == settings.CONTAINER_START_REPORT_PATH.parent
    assert left == [False, False]
    assert seen == [False, True, False, True]
    assert not mark.exists()


def test_an_empty_remote_keeps_waiting_and_never_starts_the_app(box: SimpleNamespace) -> None:
    """이관 전이다. 빈 DB 로 떠서 정본을 덮는 길을 막는다."""
    runner = Runner(box.log, [_failed("remote_empty")] * 8)

    with pytest.raises(Stay):
        _start(box, _managed(box), runner, stay_after=8)

    assert runner.boot_calls == 8
    assert "앱" not in box.log
    assert box.slept == [5, 10, 20, 40, 60, 60, 60, 60]


HUMAN_KINDS = [
    "config",
    "cli_missing",
    "denied",
    "no_bucket",
    "disk_full",
    "corrupt",
    "forked",
    "diverged",
    "schema_newer",
]


@pytest.mark.parametrize("kind", HUMAN_KINDS)
def test_what_only_a_person_can_fix_is_not_hurried(box: SimpleNamespace, kind: str) -> None:
    """다시 해도 풀리지 않는 갈래는 300초마다다(2026-11-14 보드 D10) — 화면 표지는 「점검 중」."""
    runner = Runner(box.log, [_failed(kind)])

    with pytest.raises(Stay):
        _start(box, _managed(box), runner, stay_after=1)

    assert box.slept == [300]
    assert container_start.BOOT_HUMAN_KINDS == tuple(HUMAN_KINDS)
    # 300초 갈래와 임시 화면의 「점검 중」 갈래는 한 묶음이다 — 갈라지면 300초인데 「다시 시도」
    # 가 선다.
    assert set(container_start.BOOT_HUMAN_KINDS) == set(container_stage.HUMAN_SCREENS)


@pytest.mark.parametrize("kind", ["unreachable", "timeout", "other", "remote_empty"])
def test_what_clears_by_itself_keeps_the_short_backoff(box: SimpleNamespace, kind: str) -> None:
    runner = Runner(box.log, [_failed(kind)] * 2)

    with pytest.raises(Stay):
        _start(box, _managed(box), runner, stay_after=2)

    assert box.slept == [5, 10]


def test_the_names_and_numbers_of_a_stay_reach_the_stage(box: SimpleNamespace) -> None:
    """머문 까닭의 이름 · 수(D9)는 끝줄에서 임시 응답까지 간다 — 값이 아니다."""
    line = {
        "kind": "schema_newer",
        "action": None,
        "seq": 41,
        "datasets": ["equipment"],
        "file_version": 40,
        "code_version": 38,
    }
    runner = Runner(box.log, [_boot(line, code=1)])

    with pytest.raises(Stay):
        _start(box, _managed(box), runner, stay_after=1)

    assert box.stages[0].facts == [
        container_stage.StageFacts(
            seq=41, datasets=("equipment",), file_version=40, code_version=38
        )
    ]


def test_the_boot_line_facts_are_a_closed_shape() -> None:
    """수 칸은 0 이상의 정수만, DB 이름은 아는 이름만 — 끝줄의 다른 꼴은 버린다."""
    parsed = container_start.parse_boot_line(
        json.dumps(
            {
                "kind": "disk_full",
                "seq": 3,
                "needed_bytes": "300 MB",
                "free_bytes": -1,
                "datasets": ["simulation", "s3://Demo_ops_bucket", 7],
                "file_version": True,
                "code_version": 12,
            }
        )
    )

    assert (parsed.needed_bytes, parsed.free_bytes) == (None, None)
    assert parsed.datasets == ("simulation",)
    assert (parsed.file_version, parsed.code_version) == (None, 12)


@pytest.mark.parametrize("name", list(container_start.SYNC_REQUIRED_ENVIRONMENT))
def test_a_missing_bucket_or_key_is_not_pulled_at_all(box: SimpleNamespace, name: str) -> None:
    """주소 · 버킷 · 프로필은 사내 값이라 기본값이 없다 — 하나라도 비면 받지 않고 머문다."""
    environ = _managed(box)
    del environ[name]
    runner = Runner(box.log)

    with pytest.raises(Stay):
        _start(box, environ, runner, stay_after=2)

    assert runner.boot_calls == 0
    assert box.stages[0].shown[-1][:3] == ("fail", 2, "config")
    facts = box.stages[0].facts[-1]
    assert facts is not None and facts.missing_environment == (name,)
    assert "앱" not in box.log


@pytest.mark.parametrize(
    "answer",
    [
        _line("", 0),
        _line("끝줄이 JSON 아님\n", 0),
        _boot({**DOWNLOADED, "kind": "denied"}, code=0),
        _boot({**DOWNLOADED, "action": None}, code=0),
        _boot({**DOWNLOADED, "seq": None}, code=0),
        _boot(DOWNLOADED, code=1),
        _line("", -9),
        OSError("실행 실패"),
        subprocess.TimeoutExpired(["boot-pull"], 1),
    ],
    ids=[
        "빈 출력",
        "JSON 아님",
        "성공 코드에 실패 갈래",
        "동작 없음",
        "세대 없음",
        "실패 코드에 성공 글",
        "죽임",
        "실행 실패",
        "시간 초과",
    ],
)
def test_only_exit_zero_with_a_good_line_starts_the_app(
    box: SimpleNamespace, answer: Answer
) -> None:
    runner = Runner(box.log, [answer])

    with pytest.raises(Stay):
        _start(box, _managed(box), runner, stay_after=1)

    assert "앱" not in box.log


def test_an_unexpected_exception_in_the_pull_keeps_trying(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`check_and_record` 의 「예외에도 앱은 뜬다」 가 여기에는 없다 — 예외가 곧 빈 앱이 된다."""

    def explode(runner: object, env: object) -> container_start.BootPull:
        raise RuntimeError("예상 못 한 실패")

    monkeypatch.setattr(container_start, "boot_pull_once", explode)

    with pytest.raises(Stay):
        _start(box, _managed(box), Runner(box.log), stay_after=3)

    assert "앱" not in box.log
    assert box.stages[0].shown[-1][:3] == ("fail", 3, "other")


def test_failed_checks_do_not_stand_in_for_the_pull(box: SimpleNamespace) -> None:
    """앞 점검이 다 실패해도 판정은 받기가 한다 — `HOME` 이 없어도 받으면 뜬다."""
    environ = _managed(box)
    del environ["HOME"]
    runner = Runner(box.log, [_boot(DOWNLOADED)], aws=lambda _a: FileNotFoundError("aws"))

    launched = _start(box, environ, runner)

    assert len(launched) == 1
    assert _step(report_contract.SYNC_STEP_PROFILE)["status"] == report_contract.STATUS_FAILED


def test_sigterm_is_handled_all_the_way_through_the_pull(box: SimpleNamespace) -> None:
    """처리기가 없는 PID 1 은 SIGTERM 을 흘린다 — 멈추지 못한 컨테이너가 된다."""
    outer = signal.getsignal(signal.SIGTERM)

    runner = Runner(box.log, [_failed("unreachable"), _boot(DOWNLOADED)])
    seen: list[object] = []

    def exec_app(file: str, args: list[str], env: dict[str, str]) -> None:
        seen.append(signal.getsignal(signal.SIGTERM))

    def sleep(_seconds: float) -> None:
        seen.append(signal.getsignal(signal.SIGTERM))

    container_start.main(
        ["--credential-dir", str(box.folder / "credential")],
        environ=_managed(box),
        runner=runner,
        exec_app=exec_app,
        sleep=sleep,
    )

    assert seen == [container_start._exit_on_sigterm, container_start._exit_on_sigterm]
    assert signal.getsignal(signal.SIGTERM) is outer


def test_a_sigterm_during_the_wait_ends_the_script_without_the_app(box: SimpleNamespace) -> None:
    def interrupted(_seconds: float) -> None:
        handler = signal.getsignal(signal.SIGTERM)
        assert callable(handler)
        frame: FrameType | None = None
        handler(signal.SIGTERM, frame)

    launched: list[str] = []

    with pytest.raises(SystemExit) as caught:
        container_start.main(
            ["--credential-dir", str(box.folder / "credential")],
            environ=_managed(box),
            runner=Runner(box.log, [_failed("unreachable")]),
            exec_app=lambda file, args, env: launched.append(file),
            sleep=interrupted,
        )

    assert caught.value.code == 128 + signal.SIGTERM
    assert launched == []
    assert box.log[-1] == "닫기", "소켓을 닫고 끝난다"


# --------------------------------------------------------------------------- 프로필
def test_the_profile_is_private_and_says_what_the_profile_command_prints(
    box: SimpleNamespace, keeps_permission_bits: bool
) -> None:
    _start(box, _environ(box), Runner(box.log))

    folder = box.home / ".aws"
    if keeps_permission_bits:
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700
        for name in ("credentials", "config"):
            assert stat.S_IMODE((folder / name).stat().st_mode) == 0o600
    storage = object_storage.load_settings(
        environ={
            sso_names.ENV_S3_ENDPOINT: CLOSED_ENDPOINT,
            sso_names.ENV_S3_BUCKET: FAKE_BUCKET,
            object_storage.PROFILE_ENV: FAKE_PROFILE,
        }
    )
    assert storage.profile == FAKE_PROFILE
    keys = configparser.ConfigParser()
    keys.read(folder / "credentials", encoding="utf-8")
    assert keys[storage.profile]["aws_access_key_id"] == FAKE_ACCESS_KEY
    assert keys[storage.profile]["aws_secret_access_key"] == FAKE_SECRET_KEY
    config = configparser.ConfigParser()
    config.read(folder / "config", encoding="utf-8")
    section = config[f"profile {storage.profile}"]
    for name, value in object_storage.profile_settings(storage):
        parent, dot, leaf = name.partition(".")
        if dot:
            assert f"{leaf} = {value}" in section[parent]
        else:
            assert section[name] == value


def test_no_key_is_left_in_the_report_the_log_or_a_child(
    box: SimpleNamespace, capsys: pytest.CaptureFixture[str]
) -> None:
    """키는 `~/.aws` 에만 있다. aws 실패 글에 키가 들어 있어도 갈래 낱말만 남는다."""

    def aws(args: Sequence[str]) -> Answer:
        if "--version" in args:
            return _line(f"aws-cli/{report_contract.AWS_CLI_VERSION}")
        leaked = f"An error occurred (403) {FAKE_ACCESS_KEY} {FAKE_SECRET_KEY} {FAKE_BUCKET}"
        return subprocess.CompletedProcess([], 254, stdout="", stderr=leaked)

    runner = Runner(box.log, [_boot(DOWNLOADED)], aws=aws)
    environ = _managed(box)

    launched = _start(box, environ, runner)

    written = capsys.readouterr().out + json.dumps(_report(), ensure_ascii=False)
    for secret in (FAKE_ACCESS_KEY, FAKE_SECRET_KEY, FAKE_ARTIFACTORY_TOKEN, FAKE_BDQ_TOKEN):
        assert secret not in written
    assert FAKE_BUCKET not in written
    assert CLOSED_ENDPOINT not in written
    for env in runner.envs:
        for name in container_start.CHILD_WITHHELD_ENVIRONMENT:
            assert name not in env
    [(_file, _args, app_env)] = launched
    assert "CAPA_ARTIFACTORY_TOKEN" not in app_env and "CAPA_BDQ_TOKEN" not in app_env
    assert app_env[sso_names.ENV_S3_SECRET_KEY] == FAKE_SECRET_KEY, "앱이 읽고 지운다"


def test_a_key_with_a_line_break_cannot_add_lines_to_the_file(box: SimpleNamespace) -> None:
    environ = _environ(box)
    environ[sso_names.ENV_S3_SECRET_KEY] = "demo\n[other]"

    _start(box, environ, Runner(box.log))

    assert _step(report_contract.SYNC_STEP_PROFILE)["status"] == report_contract.STATUS_FAILED
    assert not (box.home / ".aws").exists()


def test_a_missing_endpoint_is_named_on_the_lines_not_read_as_a_bad_address(
    box: SimpleNamespace,
) -> None:
    """주소가 비면 「주소 꼴이 틀림」 이 아니라 넣을 CD 환경변수 이름을 댄다. 프로필도 안 만든다."""
    environ = _environ(box)
    del environ[sso_names.ENV_S3_ENDPOINT]
    runner = Runner(box.log)

    _start(box, environ, runner)

    missing = f"CD 환경변수 {object_storage.ENDPOINT_ENV} 없음"
    assert _step(report_contract.SYNC_STEP_PROFILE) == {
        "status": report_contract.STATUS_FAILED,
        "reason": f"{missing} — 만들지 않음",
    }
    assert _step(report_contract.SYNC_STEP_ECS) == {
        "status": report_contract.STATUS_FAILED,
        "reason": missing,
    }
    assert _step(report_contract.SYNC_STEP_BUCKET)["status"] == report_contract.STATUS_SKIPPED
    assert not (box.home / ".aws").exists()
    assert not [call for call in runner.calls if call[:2] == ["aws", "s3api"]]
    assert _sync()["head_unchecked"] == [object_storage.ENDPOINT_ENV]


def test_a_missing_profile_name_is_named_and_no_bucket_command_runs(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """프로필 이름이 비면 `~/.aws` 를 쓰지 않고 버킷 목록도 부르지 않는다 — 빈 `--profile` 이면
    어느 프로필로 갈지 aws 의 기본이 정한다."""
    reached = container_start.StepResult(report_contract.STATUS_OK, "HTTP 403 닿음")
    monkeypatch.setattr(container_start, "ecs_step", lambda _endpoint: reached)
    environ = _environ(box)
    del environ[object_storage.PROFILE_ENV]
    runner = Runner(box.log)

    _start(box, environ, runner)

    missing = f"CD 환경변수 {object_storage.PROFILE_ENV} 없음"
    assert _step(report_contract.SYNC_STEP_PROFILE)["reason"] == f"{missing} — 만들지 않음"
    assert _step(report_contract.SYNC_STEP_BUCKET) == {
        "status": report_contract.STATUS_FAILED,
        "reason": missing,
    }
    assert not (box.home / ".aws").exists()
    assert not [call for call in runner.calls if call[:2] == ["aws", "s3api"]]
    # 버킷을 못 보았으니 `head_ignored` 가 거짓이어도 믿을 수 없다 — 앱이 `SY-06` 으로 이름을 댄다.
    assert _sync()["head_ignored"] is False
    assert _sync()["head_unchecked"] == [object_storage.PROFILE_ENV]


@pytest.mark.parametrize("extra", [{"CAPA_S3_SYNC_MODE": "Local"}, {}], ids=["mistyped", "managed"])
def test_no_unchecked_mark_where_the_app_says_something_else(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, extra: dict[str, str]
) -> None:
    """틀린 모드 값은 앱이 `SY-01` 로 알리고, `managed` 는 받지 않고 머물러 앱이 뜨지 않는다 —
    표지가 쓸 데가 없다."""
    _reachable_ecs(monkeypatch)
    environ = _managed(box) if not extra else _environ(box, **extra)
    del environ[object_storage.PROFILE_ENV]

    if extra:
        _start(box, environ, Runner(box.log))
    else:
        with pytest.raises(Stay):
            _start(box, environ, Runner(box.log), stay_after=1)

    assert _sync()["head_unchecked"] == []


def test_a_missing_value_in_managed_mode_names_it_on_the_console(
    box: SimpleNamespace, capsys: pytest.CaptureFixture[str]
) -> None:
    """임시 화면에 머무는 동안 Admin 은 없다 — 컨테이너 출력 한 줄이 넣을 이름을 댄다."""
    environ = _managed(box)
    del environ[object_storage.PROFILE_ENV]

    with pytest.raises(Stay):
        _start(box, environ, Runner(box.log), stay_after=1)

    printed = capsys.readouterr().out
    assert f"config · CD 환경변수 {object_storage.PROFILE_ENV} 없음 · 300초 뒤 다시" in printed


def test_a_profile_name_cannot_break_the_section_header(box: SimpleNamespace) -> None:
    _start(box, _environ(box, CAPA_S3_PROFILE="demo]\n[evil"), Runner(box.log))

    assert _step(report_contract.SYNC_STEP_PROFILE)["status"] == report_contract.STATUS_FAILED


def test_an_unwritable_home_is_a_failed_line_not_a_stopped_start(box: SimpleNamespace) -> None:
    (box.home / ".aws").write_text("폴더 자리에 파일", encoding="utf-8")

    launched = _start(box, _environ(box), Runner(box.log))

    assert len(launched) == 1
    assert _step(report_contract.SYNC_STEP_PROFILE)["status"] == report_contract.STATUS_FAILED


# --------------------------------------------------------------------------- 점검 줄
@pytest.mark.parametrize(
    ("answer", "status", "reason"),
    [
        (_line("aws-cli/1.46.3 Python/3.10.11 Linux"), "ok", "1.46.3"),
        (_line("aws-cli/2.36.8 Python/3.14"), "failed", "판 다름 2.36.8"),
        (FileNotFoundError("aws"), "failed", "명령 없음"),
        (_line("", 1), "failed", "실행 실패"),
        (_line("찍힌 것이 판이 아님", 0), "failed", "실행 실패"),
        (subprocess.TimeoutExpired(["aws"], 1), "failed", "실행 실패"),
        (PermissionError("aws"), "failed", "실행 실패"),
    ],
    ids=["같음", "판 다름", "명령 없음", "실패 코드", "못 읽음", "시간 초과", "권한"],
)
def test_the_aws_line_tells_three_failures_apart(
    box: SimpleNamespace, answer: Answer, status: str, reason: str
) -> None:
    _start(box, _environ(box), Runner(box.log, aws=lambda _a: answer))

    assert _step(report_contract.SYNC_STEP_CLI) == {"status": status, "reason": reason}


def test_an_aws_line_on_stderr_is_read_as_well(box: SimpleNamespace) -> None:
    """옛 판은 `--version` 을 표준 오류로 찍는다."""
    answer = subprocess.CompletedProcess([], 0, stdout="", stderr="aws-cli/1.46.3 Python")

    _start(box, _environ(box), Runner(box.log, aws=lambda _a: answer))

    assert _sync()["aws_version"] == "1.46.3"


@pytest.fixture
def mock_store() -> Iterator[tuple[MockStore, str]]:
    store = MockStore()
    server, endpoint = start_mock(store)
    yield store, endpoint
    server.shutdown()
    server.server_close()


def test_a_403_from_the_store_means_it_was_reached(mock_store: tuple[MockStore, str]) -> None:
    """인증 없는 요청이라 403 이 정상이다."""
    _store, endpoint = mock_store

    result = container_start.ecs_step(endpoint)

    assert result == container_start.StepResult("ok", "HTTP 403 닿음")


def test_a_server_error_is_not_reached(mock_store: tuple[MockStore, str]) -> None:
    store, endpoint = mock_store
    store.force["GET"] = (503, "SlowDown")

    assert container_start.ecs_step(endpoint).status == "failed"


def test_a_closed_port_reads_as_refused() -> None:
    assert container_start.ecs_step(CLOSED_ENDPOINT).reason == "연결 거부"


def test_an_unknown_name_reads_as_not_resolved(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_name(*_args: object, **_kwargs: object) -> list[object]:
        raise socket.gaierror(-2, "Name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", no_name)

    assert container_start.ecs_step("http://store.example.invalid:9020").reason == "이름 못 풂"


def test_a_silent_port_reads_as_timed_out() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as silent:
        silent.bind(("127.0.0.1", 0))
        silent.listen()
        port = silent.getsockname()[1]

        result = container_start.ecs_step(f"http://127.0.0.1:{port}", timeout=0.2)

    assert result.reason == "시간 초과"


def test_a_strange_address_is_refused_without_opening_it() -> None:
    assert container_start.ecs_step("file:///etc/passwd").reason == "주소 꼴이 틀림"


@pytest.mark.parametrize(
    ("stderr", "reason"),
    [
        ("An error occurred (AccessDenied) when calling", "저장소가 거절"),
        ("An error occurred (NoSuchBucket) when calling", "버킷 없음"),
        ("Could not connect to the endpoint URL", "저장소에 닿지 못함"),
    ],
)
def test_the_bucket_line_gives_the_word_not_the_message(
    box: SimpleNamespace, mock_store: tuple[MockStore, str], stderr: str, reason: str
) -> None:
    _store, endpoint = mock_store

    def aws(args: Sequence[str]) -> Answer:
        if "--version" in args:
            return _line(f"aws-cli/{report_contract.AWS_CLI_VERSION}")
        return subprocess.CompletedProcess([], 254, stdout="", stderr=f"{stderr} {endpoint}")

    environ = _environ(box)
    environ[sso_names.ENV_S3_ENDPOINT] = endpoint
    _start(box, environ, Runner(box.log, aws=aws))

    assert _step(report_contract.SYNC_STEP_BUCKET)["reason"] == reason
    assert endpoint not in json.dumps(_report(), ensure_ascii=False)


def test_the_bucket_is_not_listed_when_the_store_was_not_reached(box: SimpleNamespace) -> None:
    runner = Runner(box.log)

    _start(box, _environ(box), runner)

    assert _step(report_contract.SYNC_STEP_BUCKET)["status"] == report_contract.STATUS_SKIPPED
    aws_calls = [call for call in runner.calls if call[0] == "aws"]
    assert [call[1] for call in aws_calls] == ["--version"]


def test_the_children_find_aws_on_the_path_they_were_given(box: SimpleNamespace) -> None:
    runner = Runner(box.log)

    _start(box, _environ(box), runner)

    [env] = [env for call, env in zip(runner.calls, runner.envs, strict=True) if call[0] == "aws"]
    assert env["PATH"] == "/usr/bin"
    assert env["HOME"] == str(box.home)
    assert env["AWS_REQUEST_CHECKSUM_CALCULATION"] == "when_required"


def test_the_duckdb_probe_really_runs() -> None:
    """이 컨테이너가 고른 한도 · 스레드 · 시각대 이름. 코드 글자가 틀리면 빈 값이 되어 조용히
    사라진다."""
    environ = {**os.environ}

    facts = container_start.duckdb_defaults(container_start.run_command, environ)

    assert facts["duckdb_memory_limit"]
    assert str(facts["duckdb_threads"]).isdecimal()
    # 이름 꼴(`_ZONE_NAME`) 밖의 시각대 이름이면 칸이 없다 — 있으면 그 꼴이다.
    zone = facts.get("duckdb_timezone")
    assert zone is None or container_start._ZONE_NAME.fullmatch(str(zone))


# --------------------------------------------------------------------------- 시각대
@pytest.mark.parametrize(
    ("offset", "zone", "status", "reason"),
    [
        (9 * 3600, "Asia/Seoul", "ok", "UTC+9 · DuckDB Asia/Seoul"),
        (0, "UTC", "failed", "UTC+0 — UTC+9 아님 · DuckDB UTC"),
        (-9 * 3600, "UTC", "failed", "UTC-9 — UTC+9 아님 · DuckDB UTC"),
        (-(3 * 3600 + 1800), None, "failed", "UTC-3:30 — UTC+9 아님 · DuckDB 모름"),
        (None, "Asia/Seoul", "skipped", "UTC 오프셋 모름 · DuckDB Asia/Seoul"),
    ],
)
def test_the_timezone_step_judges_the_offset_only(
    offset: int | None, zone: str | None, status: str, reason: str
) -> None:
    """수(UTC 오프셋)로만 판정하고 DuckDB 시각대 이름은 보이기만 한다 — 못 읽었으면 건너뜀."""
    assert container_start.timezone_step(offset, zone) == container_start.StepResult(status, reason)


@pytest.mark.parametrize(
    ("stdout", "zone"),
    [
        ("capa-duckdb-zone Asia/Seoul\n", "Asia/Seoul"),
        ("capa-duckdb-zone Etc/GMT-9\n", "Etc/GMT-9"),
        ("capa-duckdb-zone \n", None),
        ("capa-duckdb-zone Asia/Seoul; DEMO\n", None),
        ("capa-duckdb-zone " + "A" * 65 + "\n", None),
        ("nothing here\n", None),
    ],
)
def test_an_odd_duckdb_zone_reads_as_unknown(stdout: str, zone: str | None) -> None:
    assert container_start.duckdb_zone(stdout) == zone


def test_a_probe_without_the_zone_still_gives_the_limit_and_threads() -> None:
    """시각대 줄이 없거나 꼴이 틀려도 한도 · 스레드 줄은 선다 — 서로 다른 표지 줄이다."""
    marker = container_start._DUCKDB_PROBE_MARKER

    def runner(
        args: Sequence[str], *, timeout: float, env: Mapping[str, str]
    ) -> subprocess.CompletedProcess[str]:
        return _line(f"{marker} 800.0 MiB | 2\ncapa-duckdb-zone Asia/Seoul; DEMO\n")

    assert container_start.duckdb_defaults(runner, {}) == {
        "duckdb_memory_limit": "800.0 MiB",
        "duckdb_threads": "2",
    }


@pytest.mark.parametrize(
    ("offset", "verdict", "row"),
    [
        (9 * 3600, "모두 정상", ("시각대", "정상", "UTC+9 · DuckDB Asia/Seoul")),
        (0, "실패 있음", ("시각대", "실패", "UTC+0 — UTC+9 아님 · DuckDB Asia/Seoul")),
    ],
)
def test_the_timezone_row_rides_the_report_the_title_and_ad01(
    box: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    offset: int,
    verdict: str,
    row: tuple[str, str, str],
) -> None:
    """시작 스크립트가 점검 단계에서 재 결과 파일의 동기화 칸에 남기고, 앱은 그 줄을 표에 싣는다 —
    UTC+9 이 아니면 제목 판정이 「실패 있음」 이고 시작 점검 알림(`AD-01`)의 실패 단계에 든다."""
    monkeypatch.setattr(container_start, "local_utc_offset", lambda: offset)

    class ZoneRunner(Runner):
        def __call__(
            self, args: Sequence[str], *, timeout: float, env: Mapping[str, str]
        ) -> subprocess.CompletedProcess[str]:
            answer = super().__call__(args, timeout=timeout, env=env)
            if args[0] != "aws" and not _is_boot_pull(args):
                if container_start._DUCKDB_PROBE_MARKER in answer.stdout:
                    answer.stdout += "capa-duckdb-zone Asia/Seoul\n"
            return answer

    monkeypatch.setattr(
        container_start, "ecs_step", lambda _url: container_start.StepResult("ok", "닿음")
    )
    _start(box, _managed(box), ZoneRunner(box.log, [_boot(DOWNLOADED)]))

    parsed = report_contract.read_container_start_report()
    assert parsed is not None and parsed.sync is not None
    label, status, reason = row
    assert _step(report_contract.SYNC_STEP_TIMEZONE) == {
        "status": {"정상": "ok", "실패": "failed"}[status],
        "reason": reason,
    }
    assert _sync()["duckdb_timezone"] == "Asia/Seoul"
    assert start_check.sync_rows(parsed)[-1] == row
    failed = start_check.failed_start_steps(parsed)
    assert ((label, reason) in failed) is (status == "실패")
    # 다른 단계를 모두 정상으로 둔 같은 결과 — 시각대 줄 하나가 제목 판정을 가른다.
    alone = replace(
        parsed,
        steps={name: report_contract.StartStep("ok", "정상") for name in parsed.steps},
        sync=replace(
            parsed.sync,
            steps={
                report_contract.SYNC_STEP_TIMEZONE: parsed.sync.steps[
                    report_contract.SYNC_STEP_TIMEZONE
                ]
            },
        ),
        bdq_login=None,
    )
    assert report_contract.report_verdict(alone) == verdict


class ZoneRunner(Runner):
    """DuckDB 탐침 답에 시각대 이름 줄(`Asia/Seoul`)을 더하는 대역."""

    def __call__(
        self, args: Sequence[str], *, timeout: float, env: Mapping[str, str]
    ) -> subprocess.CompletedProcess[str]:
        answer = super().__call__(args, timeout=timeout, env=env)
        if args[0] != "aws" and not _is_boot_pull(args):
            if container_start._DUCKDB_PROBE_MARKER in answer.stdout:
                answer.stdout += "capa-duckdb-zone Asia/Seoul\n"
        return answer


class BrokenProbeRunner(Runner):
    """DuckDB 탐침이 `duckdb_defaults` 가 잡지 않는 예외로 깨지는 대역."""

    def __call__(
        self, args: Sequence[str], *, timeout: float, env: Mapping[str, str]
    ) -> subprocess.CompletedProcess[str]:
        if args[0] != "aws" and not _is_boot_pull(args):
            if container_start._DUCKDB_PROBE_MARKER in args[2]:
                self.calls.append(list(args))
                raise RuntimeError("탐침이 깨짐")
        return super().__call__(args, timeout=timeout, env=env)


def _keyless(box: SimpleNamespace) -> dict[str, str]:
    """S3 키도 `managed` 도 없는 시작."""
    return {"HOME": str(box.home), "PATH": "/usr/bin"}


def _explode(*_args: object, **_kwargs: object) -> dict[str, object]:
    raise RuntimeError("점검이 깨짐")


SEOUL_ROW = ("시각대", "정상", "UTC+9 · DuckDB Asia/Seoul")


@pytest.mark.parametrize(
    ("offset", "row"),
    [(9 * 3600, SEOUL_ROW), (0, ("시각대", "실패", "UTC+0 — UTC+9 아님 · DuckDB Asia/Seoul"))],
)
def test_a_start_without_keys_still_leaves_the_timezone_row(
    box: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    offset: int,
    row: tuple[str, str, str],
) -> None:
    """S3 키도 `managed` 도 없는 시작에도 점검 단계와 같은 「시각대」 줄 하나가 선다 — 다른
    동기화 줄 · 사실 줄은 그대로 없고, 판정은 그 줄 몫만 더한다(UTC+9 이 아니면 「실패 있음」 ·
    `AD-01`)."""
    monkeypatch.setattr(container_start, "local_utc_offset", lambda: offset)

    launched = _start(box, _keyless(box), ZoneRunner(box.log))

    assert len(launched) == 1
    assert box.log == ["임시 응답", "설치 확인", "닫기", "앱"]
    label, status, reason = row
    assert _sync() == {
        "steps": {
            report_contract.SYNC_STEP_TIMEZONE: {
                "status": {"정상": "ok", "실패": "failed"}[status],
                "reason": reason,
            }
        },
        "duckdb_timezone": "Asia/Seoul",
    }
    assert f"시각대 — {status}: {reason}" in capsys.readouterr().out
    parsed = report_contract.read_container_start_report()
    assert parsed is not None
    assert start_check.sync_rows(parsed) == [row]
    assert start_check.sync_fact_lines(parsed, "2026-11-07T00:01:40Z") == []
    assert ((label, reason) in start_check.failed_start_steps(parsed)) is (status == "실패")
    without = report_contract.report_verdict(replace(parsed, sync=None))
    expected = "실패 있음" if status == "실패" else without
    assert report_contract.report_verdict(parsed) == expected


@pytest.mark.parametrize("managed", [True, False], ids=["managed", "keys-only"])
def test_a_check_that_stopped_halfway_still_leaves_the_timezone_row(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, managed: bool
) -> None:
    """점검이 도중에 멈춰 받기로 넘어간 시작에도 같은 「시각대」 줄이 선다 — 받기 줄은 그대로다."""
    monkeypatch.setattr(container_start, "local_utc_offset", lambda: 9 * 3600)
    monkeypatch.setattr(container_start, "prepare_sync", _explode)
    environ = _managed(box) if managed else _environ(box)

    launched = _start(box, environ, ZoneRunner(box.log, [_boot(DOWNLOADED)] if managed else []))

    assert len(launched) == 1
    parsed = report_contract.read_container_start_report()
    assert parsed is not None
    pull = ("DB 받기", "정상", "세대 7 · 받음") if managed else ("DB 받기", "건너뜀", "받기 전")
    assert start_check.sync_rows(parsed) == [pull, SEOUL_ROW]


def test_a_stopped_check_without_keys_leaves_the_timezone_row_alone(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """키 없는 시작에서 점검이 멈춰도 받기 줄 없이 「시각대」 줄 하나다."""
    monkeypatch.setattr(container_start, "local_utc_offset", lambda: 9 * 3600)
    monkeypatch.setattr(container_start, "prepare_sync", _explode)

    launched = _start(box, _keyless(box), ZoneRunner(box.log))

    assert len(launched) == 1
    parsed = report_contract.read_container_start_report()
    assert parsed is not None
    assert start_check.sync_rows(parsed) == [SEOUL_ROW]


@pytest.mark.parametrize("managed", [False, True], ids=["keyless", "managed"])
def test_a_broken_probe_still_leaves_the_row_and_starts_the_app(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, managed: bool
) -> None:
    """탐침이 예상하지 못한 예외로 깨져도 줄은 이름 「모름」 으로 서고 앱은 뜬다 — `managed` 는 그
    예외로 점검이 멈춰 받기로 넘어간 길이다."""
    monkeypatch.setattr(container_start, "local_utc_offset", lambda: 9 * 3600)
    environ = _managed(box) if managed else _keyless(box)
    runner = BrokenProbeRunner(box.log, [_boot(DOWNLOADED)] if managed else [])

    launched = _start(box, environ, runner)

    assert len(launched) == 1
    parsed = report_contract.read_container_start_report()
    assert parsed is not None
    row = ("시각대", "정상", "UTC+9 · DuckDB 모름")
    pull = [("DB 받기", "정상", "세대 7 · 받음")] if managed else []
    assert start_check.sync_rows(parsed) == [*pull, row]


@pytest.mark.parametrize(
    ("files", "memory", "cpu"),
    [
        ({"memory.max": "1073741824\n", "cpu.max": "200000 100000\n"}, 1 << 30, 2.0),
        ({"memory.max": "max\n", "cpu.max": "max 100000\n"}, None, None),
        (
            {
                "memory/memory.limit_in_bytes": "2147483648\n",
                "cpu/cpu.cfs_quota_us": "150000\n",
                "cpu/cpu.cfs_period_us": "100000\n",
            },
            1 << 31,
            1.5,
        ),
        (
            {
                "memory/memory.limit_in_bytes": "9223372036854771712\n",
                "cpu/cpu.cfs_quota_us": "-1\n",
                "cpu/cpu.cfs_period_us": "100000\n",
            },
            None,
            None,
        ),
        ({}, None, None),
    ],
    ids=["v2 제한", "v2 없음", "v1 제한", "v1 없음", "못 읽음"],
)
def test_cgroup_limits_are_read_from_both_layouts(
    tmp_path: Path, files: dict[str, str], memory: int | None, cpu: float | None
) -> None:
    for name, text in files.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    facts = container_start.machine_facts({"HOSTNAME": "demo-pod-0"}, cgroup_root=tmp_path)

    assert facts["memory_limit_bytes"] == memory
    assert facts["cpu_limit"] == cpu
    assert facts["pod"] == "demo-pod-0"
    assert isinstance(facts["disk_free_bytes"], int)


# --------------------------------------------------------------------------- 결과 칸
def test_the_report_carries_the_pull_and_the_machine(box: SimpleNamespace) -> None:
    _start(box, _managed(box), Runner(box.log, [_boot(DOWNLOADED)]))

    parsed = report_contract.read_container_start_report()

    assert parsed is not None and parsed.sync is not None
    sync = parsed.sync
    assert sync.steps[report_contract.SYNC_STEP_PULL] == report_contract.StartStep(
        "ok", "세대 7 · 받음"
    )
    assert sync.pull_seconds == 2.5
    assert sync.pull_attempts == 1
    assert sync.previous_upload_utc == "2026-11-07T00:00:00Z"
    assert sync.pod == "demo-pod-0"
    assert sync.started_at_utc is not None
    assert sync.duckdb_memory_limit == "800.0 MiB"
    assert sync.duckdb_threads == "2"
    assert sync.disk_total_bytes is not None
    assert sync.logical_cores is not None


def test_a_pull_that_kept_the_disk_says_so(box: SimpleNamespace) -> None:
    kept = {**DOWNLOADED, "action": "kept"}

    _start(box, _managed(box), Runner(box.log, [_boot(kept)]))

    assert _step(report_contract.SYNC_STEP_PULL)["reason"] == "세대 7 · 그대로"


def test_the_check_table_and_lines_show_the_new_values(box: SimpleNamespace) -> None:
    _start(box, _managed(box), Runner(box.log, [_boot(DOWNLOADED)]))
    parsed = report_contract.read_container_start_report()
    assert parsed is not None and parsed.sync is not None

    rows = start_check.sync_rows(parsed)
    lines = start_check.sync_fact_lines(parsed, "2026-11-07T00:01:40Z")

    assert [row[0] for row in rows] == list(report_contract.SYNC_STEP_LABELS.values())
    joined = "\n".join(lines)
    assert "**/project 디스크** · 여유 " in joined
    assert "**pod 끝** · pod\\-0" in joined
    assert "demo" not in joined, "압축본에 옮기는 자리 — 사내 식별값을 통째로 싣지 않는다"
    assert "**DuckDB 기본값** · memory_limit" in joined
    assert "받기 2.5초" in joined
    assert "**앞 pod 마지막 올림 → 이번 앱 준비** · 100초" in joined


def test_the_app_response_is_measured_from_the_start_of_the_script() -> None:
    sync = report_contract.SyncStart(
        steps={},
        started_at_utc="2026-11-07T00:00:00Z",
        pull_seconds=30.25,
        previous_upload_utc="2026-11-06T23:59:00Z",
    )
    report = report_contract.ContainerStartReport(
        written_at="",
        steps={},
        bigdataquery_version=None,
        token_file_exists=None,
        token_file_modified_at=None,
        user_name_masked=None,
        missing_environment=(),
        pip_tail=(),
        sync=sync,
    )

    lines = start_check.sync_fact_lines(report, "2026-11-07T00:00:45Z")

    assert lines == [
        "받기 30.2초 · 앱 응답까지 45초",
        "**앞 pod 마지막 올림 → 이번 앱 준비** · 105초",
    ]


def test_lines_with_nothing_to_show_are_left_out() -> None:
    report = report_contract.ContainerStartReport(
        written_at="",
        steps={},
        bigdataquery_version=None,
        token_file_exists=None,
        token_file_modified_at=None,
        user_name_masked=None,
        missing_environment=(),
        pip_tail=(),
        sync=report_contract.SyncStart(steps={}),
    )

    assert start_check.sync_fact_lines(report, None) == []
    assert start_check.sync_rows(report) == []


def test_an_old_report_has_no_sync_and_no_new_lines(box: SimpleNamespace) -> None:
    """옛 판 시작 스크립트가 키 없이 쓴 결과 파일(동기화 칸 없음) — 시각대 줄도 서지 않는다."""
    _start(box, {"HOME": str(box.home)}, Runner(box.log))
    old = {name: value for name, value in _report().items() if name != "sync"}
    parsed = report_contract.parse_report(old)

    assert parsed is not None and parsed.sync is None
    assert start_check.sync_rows(parsed) == []
    assert start_check.sync_fact_lines(parsed, None) == []


@pytest.mark.parametrize(
    "broken",
    [
        {"steps": "아님"},
        {"steps": {"aws_cli": {"status": "모름", "reason": "x"}}},
        {"steps": {"aws_cli": "아님"}, "pull_seconds": "느림", "pull_attempts": True},
        {"disk_free_bytes": "많음", "logical_cores": 1.5, "cpu_limit": "많음"},
        {"steps": {}, "pull_seconds": 10**400, "cpu_limit": 10**400},  # 실수로 넘침
    ],
)
def test_a_broken_sync_part_does_not_lose_the_rest(
    box: SimpleNamespace, broken: dict[str, object]
) -> None:
    _start(box, {"HOME": str(box.home)}, Runner(box.log))
    data = {**_report(), "sync": broken}

    parsed = report_contract.parse_report(data)

    assert parsed is not None and parsed.sync is not None
    assert parsed.sync.steps == {}
    assert parsed.sync.pull_seconds is None
    assert parsed.sync.cpu_limit is None
    assert parsed.sync.disk_free_bytes is None


def test_a_failed_sync_line_turns_the_title_to_failed(box: SimpleNamespace) -> None:
    runner = Runner(box.log, aws=lambda _a: FileNotFoundError("aws"))
    _start(box, _environ(box), runner)
    parsed = report_contract.read_container_start_report()

    assert parsed is not None
    assert report_contract.report_verdict(parsed) == "실패 있음"


def test_the_app_notes_when_it_was_ready_only_once(box: SimpleNamespace) -> None:
    _start(box, {"HOME": str(box.home)}, Runner(box.log))

    report_contract.note_app_ready()
    first = report_contract.read_app_ready()
    report_contract.app_ready_path().write_text(
        json.dumps({"ready_at_utc": "2026-11-07T00:00:00Z"}), encoding="utf-8"
    )
    report_contract.note_app_ready()

    assert first is not None
    assert report_contract.read_app_ready() == "2026-11-07T00:00:00Z"


def test_a_new_start_forgets_the_last_ready_time(box: SimpleNamespace) -> None:
    _start(box, {"HOME": str(box.home)}, Runner(box.log))
    report_contract.note_app_ready()

    _start(box, {"HOME": str(box.home)}, Runner(box.log))

    assert report_contract.read_app_ready() is None


def test_a_place_the_script_never_ran_gets_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """개발 · 사내 PC 는 `capa_server.py` 로 띄워도 파일을 늘리지 않는다."""
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", tmp_path / "container_start.json")

    report_contract.note_app_ready()

    assert list(tmp_path.iterdir()) == []


def test_the_server_entry_notes_readiness_after_building_the_app() -> None:
    source = (PROJECT_ROOT / "capa_server.py").read_text(encoding="utf-8")

    assert source.index("app = st.App(") < source.index("note_app_ready()\n")


@pytest.mark.parametrize(
    ("earlier", "later", "seconds"),
    [
        ("2026-11-07T00:00:00Z", "2026-11-07T00:01:00Z", 60.0),
        (None, "2026-11-07T00:01:00Z", None),
        ("2026-11-07T00:00:00Z", None, None),
        ("어제", "2026-11-07T00:01:00Z", None),
        ("2026-11-07T00:00:00", "2026-11-07T00:01:00Z", None),
    ],
)
def test_seconds_between_refuses_what_it_cannot_read(
    earlier: str | None, later: str | None, seconds: float | None
) -> None:
    assert report_contract.seconds_between(earlier, later) == seconds


def test_the_image_pins_aws_on_its_own_line_with_the_checked_version() -> None:
    dockerfile = (PROJECT_ROOT / "docker" / "Dockerfile-prod").read_text(encoding="utf-8")
    lines = [line.strip() for line in dockerfile.splitlines()]
    expected = f"RUN pip install awscli=={report_contract.AWS_CLI_VERSION} --no-cache-dir"

    assert expected in lines
    assert lines.index(expected) > next(
        index for index, line in enumerate(lines) if "/project/requirements.txt" in line
    )


def test_a_key_in_the_build_context_stays_out_of_the_image() -> None:
    ignored = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    assert "**/.aws/" in ignored


def test_the_wrong_mode_does_not_block_the_stage_or_the_report(box: SimpleNamespace) -> None:
    """모드가 틀려도 점검 값은 남는다 — 그래서 고칠 줄을 Admin 에서 본다."""
    _start(box, _environ(box, CAPA_S3_SYNC_MODE="틀린값"), Runner(box.log))

    assert _step(report_contract.SYNC_STEP_CLI)["status"] == report_contract.STATUS_OK


def test_an_unexpected_failure_in_the_checks_does_not_stop_the_pull(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*_args: object, **_kwargs: object) -> dict[str, object]:
        raise RuntimeError("점검이 깨짐")

    monkeypatch.setattr(container_start, "prepare_sync", explode)

    launched = _start(box, _managed(box), Runner(box.log, [_boot(DOWNLOADED)]))

    assert len(launched) == 1
    assert _step(report_contract.SYNC_STEP_PULL)["status"] == report_contract.STATUS_OK


def test_a_failed_stage_does_not_stop_the_start(
    box: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(port: int, **_options: object) -> container_stage.Stage:
        raise OSError("못 잡음")

    monkeypatch.setattr(container_stage, "open_stage", explode)

    launched = _start(box, {"HOME": str(box.home)}, Runner(box.log))

    assert len(launched) == 1
