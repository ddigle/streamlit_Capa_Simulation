# Purpose: BDQ 로그인 하위 프로세스의 가벼운 불러오기 길 시험 — 판 고정 · 전체로 돌아감 · 길 칸.

"""가벼운 불러오기 길 시험(`io/bdq_login_child.py` · `io/bdq_login.py`).

가벼운 길은 진짜 하위 프로세스로만 태운다 — 시험 프로세스 안에서 돌리면 빈 꾸러미와
`pyarrow` 막음이 시험 프로세스의 `sys.modules` 에 심긴다. 가짜 패키지는
`tests/bdq_light_support.py` 가 시험마다 임시 자리에 짓는다. 값은 모두 합성이다.
"""

from __future__ import annotations

import io
import os
import sys
import types
from collections.abc import Iterator
from pathlib import Path

import pytest
from bdq_light_support import OTHER_VERSION, build_light_package
from bdq_login_support import (
    ACCOUNT,
    ADMIN_ID,
    PASSWORD,
    FakeBdq,
    running_mock,
    switch_on,
    target_of,
    use_fake_bdq,
)
from s3_mock_store import MockStore

from capa_simulation.audit import events
from capa_simulation.io import bdq_login, bdq_login_child
from capa_simulation.io import bdq_login_store as store
from capa_simulation.io import container_start_report as report_contract
from capa_simulation.io.s3_small import S3Target

POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="시그널 죽음은 POSIX 의 것")
# 끄개 — 문서에 적힌 이름 그대로.
SWITCH = "CAPA_BDQ_LOGIN_LIGHT"
# 가벼운 길이 판 하위 꾸러미 `__init__` 을 거치지 않고 `server_auth` 를 불러온 흔적.
LIGHT_LOADED = "server_auth ready=0 pyarrow=blocked"
# 전체 길(판 하위 꾸러미 `__init__` 다음)에서 `pyarrow` 막음 없이 불러온 흔적.
FULL_LOADED = "server_auth ready=1 pyarrow=open"
# 가짜 `pyarrow` 를 불러온 흔적.
ARROW_LOADED = "pyarrow_import"
# 가벼운 길을 시도했다가 전체로 돌아간 진단의 길(화면 「불러오기 light→full」).
BACK_TO_FULL = report_contract.CHILD_LOAD_FALLBACK


@pytest.fixture(autouse=True)
def _fresh_state() -> Iterator[None]:
    bdq_login.forget_state()
    yield
    bdq_login.forget_state()


@pytest.fixture()
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeBdq:
    found = use_fake_bdq(monkeypatch, tmp_path)
    monkeypatch.delenv(SWITCH, raising=False)
    return found


@pytest.fixture()
def mock_s3() -> Iterator[tuple[MockStore, S3Target]]:
    with running_mock() as (mock, endpoint):
        yield mock, target_of(mock, endpoint)


def light_package(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    version: str | None = None,
    folder: bool = True,
    nest: bool = True,
    pyarrow: bool = False,
) -> Path:
    """가짜 패키지를 짓고 하위 프로세스가 그 자리만 찾게 한다."""
    root = tmp_path / "light-site"
    if version is None:
        build_light_package(root, folder=folder, nest=nest, pyarrow=pyarrow)
    else:
        build_light_package(root, version=version, folder=folder, nest=nest, pyarrow=pyarrow)
    monkeypatch.setenv("PYTHONPATH", str(root))
    return root


def scene(monkeypatch: pytest.MonkeyPatch, *names: str) -> None:
    monkeypatch.setenv("FAKE_BDQ_SCENE", ",".join(names))


def traces(fake: FakeBdq) -> list[str]:
    if not fake.log.is_file():
        return []
    return fake.log.read_text(encoding="utf-8").splitlines()


# --- 가벼운 길 -----------------------------------------------------------------------------


def test_the_pinned_version_logs_in_on_the_light_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake: FakeBdq
) -> None:
    """판이 맞고 판 폴더가 있으면 꾸러미 `__init__` 둘을 돌리지 않고 `server_auth` 만 불러와
    로그인한다 — `nest_asyncio.apply()` 는 부르고 `pyarrow` 는 막는다. 진단에 길이 실린다."""
    light_package(monkeypatch, tmp_path)
    result = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert result.outcome == bdq_login.OUTCOME_OK
    seen = traces(fake)
    assert "package_init" not in seen and "version_init" not in seen
    assert seen.count("nest_apply") == 1 and LIGHT_LOADED in seen
    assert {"sibling config", "sibling meta", "sibling util", "sibling exceptions"} <= set(seen)
    assert fake.logins() == 1
    assert result.diag is not None
    assert (result.diag.stage, result.diag.load) == ("time", bdq_login_child.LOAD_LIGHT)
    assert result.diag.bigdataquery == bdq_login_child.LIGHT_VERSION


@pytest.mark.parametrize(
    ("version", "folder", "nest", "names", "switch", "tried", "load"),
    [
        pytest.param(OTHER_VERSION, True, True, (), "", False, "full", id="other_version"),
        pytest.param(None, False, True, (), "", False, "full", id="no_version_folder"),
        pytest.param(None, True, True, (), " OFF ", False, "full", id="switch_off"),
        pytest.param(None, True, True, ("light_no_login",), "", True, BACK_TO_FULL, id="no_login"),
        pytest.param(
            None,
            True,
            True,
            ("light_login_not_callable",),
            "",
            True,
            BACK_TO_FULL,
            id="login_not_callable",
        ),
        pytest.param(
            None, True, True, ("light_no_token_time",), "", True, BACK_TO_FULL, id="no_token_time"
        ),
        pytest.param(None, True, False, (), "", False, BACK_TO_FULL, id="no_nest_asyncio"),
    ],
)
def test_without_every_light_condition_the_child_takes_the_full_path(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    fake: FakeBdq,
    version: str | None,
    folder: bool,
    nest: bool,
    names: tuple[str, ...],
    switch: str,
    tried: bool,
    load: str,
) -> None:
    """판 · 판 폴더 · 끄개 · `login`/`getTokenTime` · `nest_asyncio` 가운데 하나라도 어긋나면 같은
    프로세스에서 지금처럼 전체 import 로 로그인한다. `tried` 는 가벼운 길이 `server_auth` 까지
    불러 보았는지다. 진단의 길은 가벼운 길 문(판 · 판 폴더 · 끄개)을 지나 그 길을 시작했다가
    돌아갔으면 `light_full`(「불러오기 light→full」), 문 앞에서 갈렸으면 `full` 이다."""
    light_package(monkeypatch, tmp_path, version=version, folder=folder, nest=nest)
    scene(monkeypatch, *names)
    if switch:
        monkeypatch.setenv(SWITCH, switch)
    result = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert result.outcome == bdq_login.OUTCOME_OK
    seen = traces(fake)
    assert "package_init" in seen and "version_init" in seen and FULL_LOADED in seen
    assert (LIGHT_LOADED in seen) is tried
    assert fake.logins() == 1
    assert result.diag is not None and result.diag.load == load
    assert ("불러오기 light→full" in result.diag.text) is (load == BACK_TO_FULL)


@pytest.mark.parametrize("name", ["light_import_raises", "light_import_exit"])
def test_a_server_auth_import_failure_clears_the_shells_and_loads_the_real_package(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake: FakeBdq, name: str
) -> None:
    """가벼운 길의 `server_auth` import 가 예외(`SystemExit` 까지)면 심은 빈 꾸러미와 `pyarrow`
    막음을 걷고 전체 길로 간다 — 빈 꾸러미가 남았으면 `login` 이 없어 `login()` 의 try 안에서
    터져 거절이 된다."""
    light_package(monkeypatch, tmp_path)
    scene(monkeypatch, name)
    result = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert result.outcome == bdq_login.OUTCOME_OK
    seen = traces(fake)
    assert seen.index(LIGHT_LOADED) < seen.index("package_init") < seen.index(FULL_LOADED)
    assert fake.logins() == 1
    assert result.diag is not None and result.diag.load == BACK_TO_FULL


@pytest.mark.parametrize("name", ["login_late_pyarrow", "time_late_pyarrow"])
def test_the_pyarrow_block_lasts_only_while_loading_so_a_late_import_still_works(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake: FakeBdq, name: str
) -> None:
    """`pyarrow` 는 `server_auth` 를 불러오는 동안만 막는다 — `login()` · `getTokenTime` 이
    직접 늦게 불러와도 가벼운 길에만 있는 실패가 단계 줄 `login` 뒤(거절 · 확인 못 함)로 나오지
    않는다."""
    light_package(monkeypatch, tmp_path, pyarrow=True)
    scene(monkeypatch, name)
    result = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert result.outcome == bdq_login.OUTCOME_OK
    seen = traces(fake)
    assert "package_init" not in seen and LIGHT_LOADED in seen
    assert seen.index(LIGHT_LOADED) < seen.index(ARROW_LOADED)
    assert result.diag is not None
    assert (result.diag.stage, result.diag.load) == ("time", bdq_login_child.LOAD_LIGHT)


@pytest.mark.parametrize(
    ("names", "load", "loaded"),
    [
        pytest.param(
            ("nest_loads_pyarrow", "login_late_pyarrow"),
            bdq_login_child.LOAD_LIGHT,
            ["server_auth ready=0 pyarrow=loaded"],
            id="light",
        ),
        pytest.param(
            ("nest_loads_pyarrow", "light_import_raises"),
            BACK_TO_FULL,
            ["server_auth ready=0 pyarrow=loaded", "server_auth ready=1 pyarrow=loaded"],
            id="back_to_full",
        ),
    ],
)
def test_a_pyarrow_loaded_before_the_block_is_neither_blocked_nor_dropped(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    fake: FakeBdq,
    names: tuple[str, ...],
    load: str,
    loaded: list[str],
) -> None:
    """막기 전에 이미 불린 `pyarrow`(빈 꾸러미를 채우며 불림)는 막지 않고, 전체 길로 돌아갈 때도
    걷지 않는다 — 같은 모듈을 다시 불러오지 않는다."""
    light_package(monkeypatch, tmp_path, pyarrow=True)
    scene(monkeypatch, *names)
    result = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert result.outcome == bdq_login.OUTCOME_OK
    seen = traces(fake)
    assert [line for line in seen if line.startswith("server_auth ")] == loaded
    assert seen.count(ARROW_LOADED) == 1
    assert result.diag is not None and result.diag.load == load


def test_the_light_path_binds_the_version_package_on_the_top_package(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake: FakeBdq
) -> None:
    """빈 맨 위 꾸러미에 판 하위 꾸러미가 속성으로 묶인다 — `login()` 이 맨 위부터 점 이름으로
    형제 모듈까지 따라가도 선다(import 가 하던 묶기)."""
    light_package(monkeypatch, tmp_path)
    scene(monkeypatch, "login_walks_attributes")
    result = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert result.outcome == bdq_login.OUTCOME_OK
    seen = traces(fake)
    assert "package_init" not in seen and "walked" in seen
    assert result.diag is not None and result.diag.load == bdq_login_child.LOAD_LIGHT


def test_a_light_only_token_time_failure_is_unconfirmed_after_a_real_login(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake: FakeBdq
) -> None:
    """`getTokenTime` 이 빈 꾸러미 탓으로만 실패하면(판 하위 꾸러미 전역을 `from . import` 로
    찾음) 로그인은 되어 토큰이 바뀌어도 「확인 못 함(남은 시간 모름)」 이다 — 거절이 아니다. 끄개를
    넣으면 전체 길로 성공한다."""
    light_package(monkeypatch, tmp_path)
    scene(monkeypatch, "time_package_global")
    result = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert (result.outcome, result.reason, result.error_kind) == (
        bdq_login.OUTCOME_UNCONFIRMED,
        bdq_login.REASON_REMAINING_UNKNOWN,
        "builtins.ImportError",
    )
    assert result.diag is not None
    assert (result.diag.stage, result.diag.load) == ("time", bdq_login_child.LOAD_LIGHT)
    # 진단의 오류 칸은 표지의 예외 종류다 — 화면은 traceback 꼴(`builtins.` 를 뗌).
    assert result.diag.error == "builtins.ImportError"
    assert " · stderr - · 오류 ImportError · bigdataquery " in result.diag.text
    assert fake.logins() == 1 and fake.token_path().is_file()
    monkeypatch.setenv(SWITCH, "off")
    again = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert again.outcome == bdq_login.OUTCOME_OK
    assert again.diag is not None and again.diag.load == bdq_login_child.LOAD_FULL


@POSIX_ONLY
def test_a_kill_while_loading_on_the_light_path_is_still_cut_before_sending(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake: FakeBdq
) -> None:
    """가벼운 길의 불러오기 중 바깥 SIGKILL 도 마지막 단계 줄이 `import` 라 「불러오는 중 끊김」
    이다 — 비밀번호를 보내기 전이다."""
    light_package(monkeypatch, tmp_path)
    scene(monkeypatch, "light_import_kill")
    result = bdq_login.attempt_login(ACCOUNT, PASSWORD)
    assert (result.outcome, result.reason) == (
        bdq_login.OUTCOME_UNAVAILABLE,
        bdq_login.REASON_IMPORT_KILLED,
    )
    assert fake.logins() == 0
    assert result.diag is not None
    assert (result.diag.exit_code, result.diag.stage, result.diag.load) == (
        -9,
        "import",
        bdq_login_child.LOAD_LIGHT,
    )


def test_a_name_error_inside_a_light_login_is_rejected_and_the_next_entry_goes_light_again(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    fake: FakeBdq,
    mock_s3: tuple[MockStore, S3Target],
) -> None:
    """가벼운 길의 `login()` 안 구조 오류(꾸러미 전역을 기대한 `NameError`)도 지금 규칙대로
    거절이다 — 비밀번호가 이미 갔을 수 있다. Admin 에서 다시 넣으면 다음 하위도 가벼운 길로 간다
    (하위는 지난 시도를 모른다). 끄개를 넣으면 전체 길로 성공해 저장된다."""
    _, target = mock_s3
    switch_on(monkeypatch)
    monkeypatch.setattr(store, "app_target", lambda: target)
    light_package(monkeypatch, tmp_path)
    scene(monkeypatch, "light_login_name_error")
    for turn in (1, 2):
        outcome = bdq_login.login_from_form(ACCOUNT, PASSWORD, ADMIN_ID)
        assert not outcome.saved
        result = outcome.result
        assert (result.outcome, result.reason, result.error_kind) == (
            bdq_login.OUTCOME_REJECTED,
            bdq_login.REASON_LOGIN_RAISED,
            "builtins.NameError",
        )
        assert result.diag is not None
        assert (result.diag.stage, result.diag.load) == ("login", bdq_login_child.LOAD_LIGHT)
        assert result.diag.error == "builtins.NameError"
        assert fake.logins() == turn
    monkeypatch.setenv(SWITCH, "off")
    outcome = bdq_login.login_from_form(ACCOUNT, PASSWORD, ADMIN_ID)
    assert outcome.saved and outcome.result.outcome == bdq_login.OUTCOME_OK
    assert outcome.result.diag is not None
    assert outcome.result.diag.load == bdq_login_child.LOAD_FULL


# --- 하위 본문(프로세스 안 — 패키지를 심지 않는다) ----------------------------------------------


def _token_time(_account: str) -> dict[str, int]:
    return {"remaining_hours": 8, "remaining_minutes": 0}


def _emitted(lines: list[str]) -> list[tuple[str, str]]:
    found = [bdq_login.parse_step(line.encode()) for line in lines]
    return [(step.stage, step.load) for step in found]


def test_a_light_miss_emits_the_import_step_again_on_the_full_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """가벼운 길이 실패해 전체로 돌아가면 `import` 단계 줄을 한 번 더(길 = 전체) 낸다 — 부르는
    쪽은 마지막 단계 줄을 읽고, 앞 줄의 가벼운 길을 보아 「돌아감」 으로 가른다(진단
    「불러오기 light→full」)."""
    module = types.ModuleType("bigdataquery")
    module.__dict__.update(login=lambda: None, getTokenTime=_token_time)
    monkeypatch.setitem(sys.modules, "bigdataquery", module)
    monkeypatch.setattr(bdq_login_child, "light_folder", lambda _found, _environ: (["d"], "d/p"))
    monkeypatch.setattr(bdq_login_child, "load_light", lambda _places, _folder: None)
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{ACCOUNT}\n"))
    lines: list[str] = []
    marker = bdq_login_child.run(lines.append)
    assert marker == bdq_login_child.marker_line("done", minutes=480)
    light, full = bdq_login_child.LOAD_LIGHT, bdq_login_child.LOAD_FULL
    assert _emitted(lines) == [("import", light), ("import", full), ("login", full), ("time", full)]
    step = bdq_login.parse_step("\n".join(lines).encode())
    assert (step.load, step.fallback) == (full, True)
    diag = bdq_login.child_diag(0, 1.0, "\n".join(lines).encode(), b"", secrets=())
    assert diag.load == BACK_TO_FULL and " · 불러오기 light→full" in diag.text
    # 끊겨 마지막 줄이 앞 줄과 같은 전체 길 import 여도 돌아감이다 — 가벼운 길만 있으면 아니다.
    assert bdq_login.parse_step("\n".join(lines[:2]).encode()).fallback
    assert not bdq_login.parse_step(lines[0].encode()).fallback


def test_a_light_hit_carries_the_light_load_on_every_step_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    bound = types.SimpleNamespace(login=lambda: calls.append("login"), getTokenTime=_token_time)
    monkeypatch.setattr(bdq_login_child, "light_folder", lambda _found, _environ: (["d"], "d/p"))
    monkeypatch.setattr(bdq_login_child, "load_light", lambda _places, _folder: bound)
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{ACCOUNT}\n"))
    lines: list[str] = []
    assert bdq_login_child.run(lines.append) == bdq_login_child.marker_line("done", minutes=480)
    light = bdq_login_child.LOAD_LIGHT
    assert _emitted(lines) == [("import", light), ("login", light), ("time", light)]
    assert calls == ["login"]


def test_the_light_gate_reads_the_switch_version_and_folder_without_loading(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """가벼운 길 문은 끄개 · 설치 판 · 이미 불러옴 · 꾸러미 자리 · 판 폴더만 본다 — 맨 위 이름의
    자리 찾기는 꾸러미 코드를 돌리지 않는다."""
    root = build_light_package(tmp_path / "site")
    other = build_light_package(tmp_path / "other", folder=False)
    pinned = bdq_login_child.LIGHT_VERSION
    monkeypatch.delitem(sys.modules, "bigdataquery", raising=False)
    monkeypatch.syspath_prepend(str(root))
    found = bdq_login_child.light_folder(pinned, {})
    assert found is not None
    places, folder = found
    assert Path(folder) == root / "bigdataquery" / bdq_login_child.version_package()
    assert [Path(place) for place in places] == [root / "bigdataquery"]
    assert "bigdataquery" not in sys.modules
    assert bdq_login_child.light_folder(OTHER_VERSION, {}) is None
    assert bdq_login_child.light_folder(pinned, {SWITCH: "Off"}) is None
    monkeypatch.setitem(sys.modules, "bigdataquery", types.ModuleType("bigdataquery"))
    assert bdq_login_child.light_folder(pinned, {}) is None
    monkeypatch.delitem(sys.modules, "bigdataquery")
    monkeypatch.syspath_prepend(str(other))
    assert bdq_login_child.light_folder(pinned, {}) is None


def test_the_switch_reads_off_like_the_other_switches_and_reaches_the_child() -> None:
    assert bdq_login_child.LIGHT_SWITCH_ENV == SWITCH
    assert bdq_login_child.light_switch_on({})
    assert bdq_login_child.light_switch_on({SWITCH: "no"})
    assert not bdq_login_child.light_switch_on({SWITCH: " OFF "})
    assert bdq_login.child_environment({SWITCH: "off"})[SWITCH] == "off"


# --- 단계 줄 · 진단의 길 칸 --------------------------------------------------------------------


def test_every_step_line_parses_with_its_load() -> None:
    """단계 줄의 길 칸과 부르는 쪽 정규식이 맞물린다 — 모르는 칸이면 단계가 빈 글이 되어 import
    단계 끊김이 「불러오는 중 끊김」 으로 읽히지 않는다."""
    versions = {"bigdataquery": "2.5.0", "getpass_asterisk": "-"}
    for stage in bdq_login_child.STEP_STAGES:
        for load in bdq_login_child.STEP_LOADS:
            line = bdq_login_child.step_line(stage, versions, load)
            assert bdq_login.parse_step(line.encode()) == bdq_login.StepLine(stage, load, versions)
            assert bdq_login.parse_steps(line.encode()) == (stage, versions)
    light_import = bdq_login_child.step_line("import", versions, bdq_login_child.LOAD_LIGHT)
    assert bdq_login.killed_before_send(-9, bdq_login.parse_steps(light_import.encode())[0])
    assert bdq_login_child.step_line("login", versions).endswith(
        f" load={bdq_login_child.LOAD_FULL} place={bdq_login_child.PLACE_UNKNOWN}"
    )
    odd = light_import.replace(" load=light", " load=half")
    assert bdq_login.parse_step(odd.encode()) == bdq_login.StepLine()
    assert bdq_login.parse_steps(odd.encode()) == ("", {})
    assert tuple(bdq_login_child.STEP_LOADS) == report_contract.CHILD_LOADS


def test_a_step_line_without_the_load_cell_still_gives_its_stage() -> None:
    """끝 칸 `load` 가 없는 단계 줄도 단계 · 판을 준다(길은 빈 글) — 하위 본문과 부르는 쪽의 꼴이
    어긋나도 import 단계 끊김을 「불러오는 중 끊김」 으로 읽는다."""
    versions = {"bigdataquery": "2.5.0", "getpass_asterisk": "-"}
    line = f"{bdq_login_child.STEP_MARKER} stage=import bigdataquery=2.5.0 getpass_asterisk=-"
    assert bdq_login.parse_step(line.encode()) == bdq_login.StepLine("import", "", versions)
    assert bdq_login.killed_before_send(-9, bdq_login.parse_steps(line.encode())[0])


def test_the_diag_carries_the_load_only_when_known() -> None:
    spec = next(item for item in events.SPECS if item.name == "admin_bdq_login_set")
    diag = report_contract.ChildDiag(-9, "SIGKILL", 2.9, "import", "", "2.5.0", "-", load="light")
    fields = diag.fields()
    assert fields["load"] == "light" and set(fields) <= spec.det_keys
    assert "load" in events.DET_LABELS
    assert diag.text == (
        "종료 -9(SIGKILL) · 2.9초 · 단계 import · stderr - · bigdataquery 2.5.0 · "
        "getpass_asterisk - · 불러오기 light"
    )
    assert diag.code.endswith(" getpass_asterisk=- load=light")
    assert report_contract.parse_child(fields) == diag
    unknown = report_contract.ChildDiag(-9, "SIGKILL", 2.9, "import", "", "2.5.0", "-")
    assert "load" not in unknown.fields() and "불러오기" not in unknown.text
    odd = report_contract.parse_child({**fields, "load": "half"})
    assert odd is not None and odd.load == ""


def test_the_diag_carries_the_place_the_error_and_the_fallback_only_when_known() -> None:
    """진단의 칸 셋 — 패키지 자리(낱말 하나) · 표지의 예외 종류(화면은 `builtins.` 를 뗌) · 가벼운
    길에서 돌아감(「light→full」). 모르면 칸 · 조각이 없고, 낯선 값은 빈 값으로 읽는다."""
    spec = next(item for item in events.SPECS if item.name == "admin_bdq_login_set")
    diag = report_contract.ChildDiag(
        1,
        "",
        3.4,
        "time",
        "ImportError",
        "DEMO-1.0",
        "-",
        load=BACK_TO_FULL,
        place="user",
        error="builtins.ImportError",
    )
    assert diag.text == (
        "종료 1 · 3.4초 · 단계 time · stderr ImportError · 오류 ImportError · "
        "bigdataquery DEMO-1.0@user · getpass_asterisk - · 불러오기 light→full"
    )
    fields = diag.fields()
    assert (fields["place"], fields["error"], fields["load"]) == (
        "user",
        "builtins.ImportError",
        BACK_TO_FULL,
    )
    assert set(fields) <= spec.det_keys and {"place", "error"} <= set(events.DET_LABELS)
    assert report_contract.parse_child(fields) == diag
    plain = report_contract.ChildDiag(0, "", 1.0, "time", "", "DEMO-1.0", "-", load="full")
    assert "place" not in plain.fields() and "error" not in plain.fields()
    assert " · bigdataquery DEMO-1.0 · " in plain.text and "오류" not in plain.text
    odd = report_contract.parse_child({**fields, "place": "/home/x", "error": "a b"})
    assert odd is not None and (odd.place, odd.error) == ("", "")
