# Purpose: 화면 확인 스크립트 새 화면 판의 더하기만 · 앱 명령 · 사용자 앱 살피기 · 결과 글을 잰다.

"""새 화면 판(`check_deploy_screens.py --ui web` — 장부 L4).

- **지금 화면 판은 그대로다.** `--ui` 를 주지 않으면 `--list` · 항목 묶음 · 빌더가 세는 항목 수가
  지금과 같고 새 판 길을 타지 않는다.
- **새 판.** 새 서버 진입 명령 · 사본 폴더 거절 · 새 진입 사용자 앱 살피기 · 사전 확인 · 결과 글
  (수와 고정 글자만)을 본다. 브라우저로 도는 한 바퀴는 사외 합성 표본으로 따로 돌린다.
"""

from __future__ import annotations

import io
import sys
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_deploy_package  # noqa: E402
import check_deploy_screens as screens  # noqa: E402
from check_deploy_screens import ITEMS, WEB_ITEMS  # noqa: E402

# 자동 픽스처가 진짜 프로세스 살피기를 막기 전에 잡아 둔다 — 셈 규칙은 가짜 목록으로 시험한다.
REAL_RUNNING_WEB_APP_COUNT = screens.running_web_app_count


@pytest.fixture(autouse=True)
def _no_real_process_scan(monkeypatch: pytest.MonkeyPatch) -> None:
    """어느 시험도 진짜 프로세스를 살피지 않는다."""
    monkeypatch.setattr(screens, "running_app_count", lambda: 0)
    monkeypatch.setattr(screens, "running_web_app_count", lambda: 0)


def _run(argv: list[str]) -> tuple[int, str]:
    out = io.StringIO()
    with redirect_stdout(out):
        code = screens.run(argv)
    return code, out.getvalue()


# ------------------------------------------------------------------ 지금 화면 판은 그대로


def test_without_ui_the_list_and_the_items_are_the_current_screen_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_web(*_args: Any) -> int:
        raise AssertionError("--ui 없이 새 판 길을 탔다")

    monkeypatch.setattr(screens, "run_web", no_web)

    code, out = _run(["--list"])

    assert code == screens.EXIT_OK
    assert out == screens.render_item_list(ITEMS) + "\n"
    assert _run(["--list", "--ui", "streamlit"]) == (code, out)
    assert screens.items_for(screens.UI_STREAMLIT) is ITEMS
    assert screens.parse_args([]).ui == screens.UI_STREAMLIT


def test_the_builder_still_counts_only_the_current_screen_items() -> None:
    """빌더(7장 수 대조)가 세는 항목 묶음은 `ITEMS` 하나다 — 새 판 묶음은 수에 들지 않는다."""
    assert build_deploy_package.screen_item_count(PROJECT_ROOT) == len(ITEMS)


def test_the_web_set_does_not_share_a_key_with_the_current_set() -> None:
    current = {item.key for item in ITEMS}
    web = [item.key for item in WEB_ITEMS]

    assert len(web) == len(set(web))
    assert not current & set(web)
    assert all(key.startswith("web_") for key in web)
    assert not any(item.writes for item in WEB_ITEMS)


# ------------------------------------------------------------------ 새 판 — 목록 · 고르기 · 거절


def test_web_list_prints_the_web_set_without_opening_anything() -> None:
    code, out = _run(["--ui", "web", "--list"])

    assert code == screens.EXIT_OK
    assert out == screens.render_item_list(WEB_ITEMS) + "\n"


def test_web_unknown_item_key_stops() -> None:
    code, out = _run(["--ui", "web", "--items", "toolbar"])

    assert code == screens.EXIT_NOT_READY
    assert "모르는 항목" in out


def test_web_without_a_copy_folder_stops_before_playwright(tmp_path: Path) -> None:
    code, out = _run(["--ui", "web", "--output", str(tmp_path / "screens.md")])

    assert code == screens.EXIT_NOT_READY
    assert "--web-data-dir" in out


def test_the_copy_folder_must_be_outside_the_repository_and_hold_the_simulation_db(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "copy"
    folder.mkdir()

    assert screens.refused_web_data_dir(None) is not None
    assert screens.refused_web_data_dir(PROJECT_ROOT / "data") is not None
    assert screens.refused_web_data_dir(tmp_path / "none") is not None
    assert screens.refused_web_data_dir(folder) is not None
    (folder / screens.WEB_SIMULATION_DB).write_bytes(b"")
    assert screens.refused_web_data_dir(folder) is None


# -------------------------------------------------------------- 새 판 — 앱 명령 · 사용자 앱 살피기


def test_the_web_app_command_is_the_new_entry_on_this_pc_with_the_copy_folder(
    tmp_path: Path,
) -> None:
    command = screens.web_command(8779, tmp_path)

    assert command[0] == sys.executable
    assert Path(command[1]) == PROJECT_ROOT / "scripts" / "run_web_server.py"
    assert command[2:] == ["--port", "8779", "--host", "127.0.0.1", "--data-dir", str(tmp_path)]


def test_the_web_app_keeps_the_current_lifetime_and_swaps_only_the_command(
    tmp_path: Path,
) -> None:
    seen: list[list[str]] = []

    def popen(command: list[str], **_options: Any) -> Any:
        seen.append(command)
        return object()

    app = screens.web_app(8779, tmp_path, popen=popen)
    app._popen(screens.app_command(8779), cwd=str(PROJECT_ROOT))

    assert isinstance(app, screens.StreamlitApp)
    assert seen == [screens.web_command(8779, tmp_path)]
    assert app._path_probe({}, PROJECT_ROOT) == screens.web_data_paths(tmp_path)
    assert app._expected_paths == screens.web_data_paths(tmp_path)


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("/x/.venv/bin/python scripts/run_web_server.py --port 8765 --data-dir /c", True),
        ('"C:\\x\\python.exe" C:\\repo\\scripts\\run_web_server.py --port 8552', True),
        ("bash -c python scripts/run_web_server.py", False),
        ("grep run_web_server.py", False),
        ("/x/python -m streamlit run app.py", False),
    ],
)
def test_a_web_app_command_line_is_python_running_the_new_entry(
    command: str, expected: bool
) -> None:
    assert screens.is_web_app_command(command) is expected


def test_web_apps_are_counted_by_the_same_rule_as_the_current_entries(tmp_path: Path) -> None:
    """이 저장소의 진입(절대 · 작업 폴더 기준 상대)과 작업 폴더를 모르는 상대 경로는 세고, 다른
    폴더의 진입은 세지 않는다. 살피지 못하면 None."""
    other = tmp_path / "other"
    listed = [
        ("python scripts/run_web_server.py --port 1", str(PROJECT_ROOT)),
        (f"python {PROJECT_ROOT / 'scripts' / 'run_web_server.py'} --port 2", None),
        ("python scripts/run_web_server.py --port 3", None),
        (f"python {other / 'scripts' / 'run_web_server.py'} --port 4", None),
        ("python scripts/run_web_server.py --port 5", str(other)),
    ]

    def failed() -> list[tuple[str, str | None]]:
        raise OSError("no proc")

    assert REAL_RUNNING_WEB_APP_COUNT(PROJECT_ROOT, list_commands=lambda: listed) == 3
    assert REAL_RUNNING_WEB_APP_COUNT(PROJECT_ROOT, list_commands=failed) is None


# ------------------------------------------------------------------ 새 판 — 사전 확인


def _preflight_args(port: int = 8779, ignore: bool = False) -> Any:
    return screens.parse_args(
        ["--ui", "web", "--port", str(port)] + (["--ignore-other-apps"] if ignore else [])
    )


@pytest.mark.parametrize(
    ("current", "web", "line"),
    [
        (1, 0, "미룸 — 사용자 앱이 떠 있습니다"),
        (0, 1, "미룸 — 사용자 앱이 떠 있습니다"),
        (None, 0, "미룸 — 프로세스를 살피지 못했습니다"),
        (0, None, "미룸 — 프로세스를 살피지 못했습니다"),
    ],
)
def test_web_preflight_defers_for_either_user_app(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, current: int | None, web: int | None, line: str
) -> None:
    monkeypatch.setattr(screens, "running_app_count", lambda: current)
    monkeypatch.setattr(screens, "running_web_app_count", lambda: web)

    with redirect_stdout(io.StringIO()):
        blocked = screens.web_preflight(_preflight_args(), screens.web_data_paths(tmp_path))

    assert blocked == (screens.EXIT_DEFERRED, line)


def test_web_preflight_stops_on_a_taken_port(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(screens, "port_in_use", lambda port: True)

    with redirect_stdout(io.StringIO()):
        blocked = screens.web_preflight(_preflight_args(), screens.web_data_paths(tmp_path))

    assert blocked is not None and blocked[0] == screens.EXIT_NOT_READY


def test_web_preflight_passes_with_free_copy_and_port(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(screens, "port_in_use", lambda port: False)

    assert screens.web_preflight(_preflight_args(), screens.web_data_paths(tmp_path)) is None


# -------------------------------------------------------------- 새 판 — 결과 글(수 · 고정 글자만)


def test_health_summary_says_same_only_for_the_contract() -> None:
    assert screens.summarize_web_health(200, {}, b"ok") == "같음(200 · ok · 임시 머리 없음)"
    assert screens.summarize_web_health(200, {"x-capa-stage": "1"}, b"<html>") == (
        "다름(상태 200 · 임시 머리 있음)"
    )
    assert screens.summarize_web_health(503, {}, b"") == "다름(상태 503 · 임시 머리 없음)"


def test_api_mark_summary() -> None:
    assert screens.summarize_web_api_mark(
        200, {"x-capa-api": "1", "content-type": "application/json"}
    ) == ("판 머리 있음 · JSON · 상태 200")
    assert screens.summarize_web_api_mark(200, {"content-type": "text/html"}) == (
        "판 머리 없음 · JSON 아님 · 상태 200"
    )


def test_screens_summary_counts_only() -> None:
    states = {
        "a": {"visible": True, "chars": 10, "error": False},
        "b": {"visible": True, "chars": 0, "error": False},
        "c": {"visible": True, "chars": 5, "error": True},
        "d": {"visible": False, "chars": 0, "error": False, "timed_out": True},
    }

    assert screens.summarize_web_screens(states) == (
        "화면 4 · 선 화면 1 · 멈춤 판 1 · 빈 화면 1 · 시간 넘김 1"
    )


def test_web_items_refuse_the_current_screen_skeleton() -> None:
    plain = screens.Screen(object(), "http://127.0.0.1:1/")

    with pytest.raises(TypeError):
        screens.check_web_console(plain)


def test_the_web_block_title_replaces_only_the_title() -> None:
    facts = screens.RunFacts(channel="chrome", stamp="적용 기록 없음", allow_writes=False)
    block = screens.render_block([], total=len(WEB_ITEMS), facts=facts)
    web = block.replace(screens.BLOCK_TITLE, screens.WEB_BLOCK_TITLE, 1)

    assert screens.WEB_BLOCK_TITLE in web and screens.BLOCK_TITLE not in web
    assert web.count("\n") == block.count("\n")
