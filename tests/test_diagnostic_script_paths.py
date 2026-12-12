# Purpose: WF 구분·재이관 진단 스크립트 셋이 DB 경로 없이 이름만 찍고 사본은 앱을 안 보는지 본다.

"""사내 런북은 이 셋의 출력을 리뷰 문서에 그대로 붙인다. 리뷰 문서는 사내에서 사외로 나가는
유일한 것이고, DB 절대경로에는 사내 사용자 폴더 이름이 든다. 그래서 같은 8장의 형제 스크립트
(`inspect_real_data_checks.py`·`inspect_revision_calculations.py`)처럼 파일 **이름만** 찍어야 한다.

세 갈래를 본다 — 파일이 없을 때, 빈 DB 를 열 때(정상 갈래의 첫 줄), 앱이 잠근 DB 를 열지 못할 때.
마지막 갈래의 DuckDB 문구는 DB 경로와 잠근 파이썬 실행 파일 경로를 함께 싣는다.
`inspect_wf_division` 은 하나 더 — 쉬는 사용자 앱이 프로세스로 보일 때 DB 를 열지 않고 고정 문구
한 줄로 멈춘다.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import ModuleType
from typing import NoReturn

import duckdb
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import audit_top_remigration  # noqa: E402
import check_deploy_screens  # noqa: E402
import inspect_top_remigration  # noqa: E402
import inspect_wf_division  # noqa: E402

SCRIPTS = (inspect_wf_division, inspect_top_remigration, audit_top_remigration)
DB_NAME = "capa_simulation.duckdb"


def _point_at(monkeypatch: pytest.MonkeyPatch, script: ModuleType, tmp_path: Path) -> Path:
    path = tmp_path / DB_NAME
    monkeypatch.setattr(script, "DUCKDB_PATH", path)
    # 사용자 앱 프로세스 훑기(`inspect_wf_division`)는 이 기계에 무엇이 떠 있는지에 달렸다 — 막는다.
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: 0)
    monkeypatch.setattr(check_deploy_screens, "running_web_app_count", lambda *_a, **_k: 0)
    return path


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda module: module.__name__)
def test_missing_database_prints_only_the_file_name(
    script: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _point_at(monkeypatch, script, tmp_path)

    assert script.main() == 1

    out = capsys.readouterr().out
    assert out.splitlines() == [f"DB 파일이 없습니다: {DB_NAME}"]
    assert str(tmp_path) not in out


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda module: module.__name__)
def test_first_line_names_the_file_without_its_folder(
    script: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = _point_at(monkeypatch, script, tmp_path)
    duckdb.connect(str(path)).close()

    assert script.main() == 0

    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"파일 {DB_NAME}"
    assert str(tmp_path) not in out


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda module: module.__name__)
def test_lock_failure_keeps_the_advice_but_drops_the_paths(
    script: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = _point_at(monkeypatch, script, tmp_path)
    path.touch()
    holder = tmp_path / ".venv" / "bin" / "python"

    def _locked(*_args: object, **_kwargs: object) -> NoReturn:
        raise duckdb.IOException(
            f'IO Error: Could not set lock on file "{path}": '
            f"Conflicting lock is held in {holder} (PID 4242)"
        )

    monkeypatch.setattr(script.duckdb, "connect", _locked)

    assert script.main() == 1

    out = capsys.readouterr().out
    assert "앱이 떠 있으면 먼저 끄세요" in out
    assert "IOException" in out
    assert str(tmp_path) not in out


def test_a_resting_user_app_stops_the_wf_division_count_before_it_opens_the_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """앱은 rerun 동안만 DB 를 쥐므로 쉬는 앱은 잠금 갈래에 안 잡힌다 — 프로세스를 먼저
    본다(런북 8장 뒤에 돌린다). 열지 않았으니 예외 종류 줄도 없다."""
    path = _point_at(monkeypatch, inspect_wf_division, tmp_path)
    duckdb.connect(str(path)).close()
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: 1)

    def _must_not_open(*_args: object, **_kwargs: object) -> NoReturn:
        raise AssertionError("사용자 앱이 떠 있으면 DB 를 열지 않는다")

    monkeypatch.setattr(duckdb, "connect", _must_not_open)

    assert inspect_wf_division.main() == 1

    out = capsys.readouterr().out
    assert out.splitlines() == [
        "사용자 앱이 떠 있습니다 — DB 는 열지 않았습니다. 앱을 끈 뒤 다시 칩니다(런북 1-1)."
    ]


def test_a_resting_new_entry_app_stops_the_division_count_with_the_same_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """새 진입(`run_web_server.py` — 바꾼 뒤의 새 화면)도 사용자 앱이다 — 화면 확인 스크립트의 같은
    함수로 세고 같은 한 줄로 멈춘다. 사본은 그것도 보지 않는다."""
    path = _point_at(monkeypatch, inspect_wf_division, tmp_path / "live")
    path.parent.mkdir()
    duckdb.connect(str(path)).close()
    monkeypatch.setattr(check_deploy_screens, "running_web_app_count", lambda *_a, **_k: 1)

    assert inspect_wf_division.main() == 1
    assert capsys.readouterr().out.splitlines() == [
        "사용자 앱이 떠 있습니다 — DB 는 열지 않았습니다. 앱을 끈 뒤 다시 칩니다(런북 1-1)."
    ]

    def must_not_look(*_args: object, **_kwargs: object) -> int:
        raise AssertionError("사본만 열 때는 사용자 앱 프로세스를 훑지 않는다")

    monkeypatch.setattr(check_deploy_screens, "running_web_app_count", must_not_look)
    copy = tmp_path / "copy" / DB_NAME
    copy.parent.mkdir()
    duckdb.connect(str(copy)).close()
    assert inspect_wf_division.main(["--database", str(copy)]) == 0


def test_a_copy_given_with_database_is_counted_while_the_user_app_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """사본(`--database`)은 사용자 앱과 겹치지 않는다 — 앱이 떠 있어도 프로세스를 보지 않고 센다
    (런북 6-3 사본으로 앱을 끄지 않고 돌린다). 첫 줄은 이름과 사본이라는 것만 찍는다."""
    _point_at(monkeypatch, inspect_wf_division, tmp_path / "live")
    copy = tmp_path / "copy" / DB_NAME
    copy.parent.mkdir()
    duckdb.connect(str(copy)).close()

    def must_not_look(*_args: object, **_kwargs: object) -> int:
        raise AssertionError("사본만 열 때는 사용자 앱 프로세스를 훑지 않는다")

    monkeypatch.setattr(check_deploy_screens, "running_app_count", must_not_look)

    assert inspect_wf_division.main(["--database", str(copy)]) == 0

    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"파일 {DB_NAME} · 사본(`--database` — 앱 프로세스는 보지 않음)"
    assert str(tmp_path) not in out


def test_database_naming_the_operational_file_still_looks_for_the_user_app(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`--database` 가 운영 DB 자체면 인자 없이 부른 것과 같다 — 앱이 떠 있으면 열지 않는다."""
    path = _point_at(monkeypatch, inspect_wf_division, tmp_path)
    duckdb.connect(str(path)).close()
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: 1)

    assert inspect_wf_division.main(["--database", str(path)]) == 1

    assert capsys.readouterr().out.splitlines() == [
        "사용자 앱이 떠 있습니다 — DB 는 열지 않았습니다. 앱을 끈 뒤 다시 칩니다(런북 1-1)."
    ]


def test_a_hard_link_to_the_operational_database_still_looks_for_the_user_app(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """글자가 다른 운영 DB(하드링크 — Windows 의 긴 경로 접두·UNC 공유도 같은 꼴)는 사본이 아니다 —
    앱 프로세스를 보고, 떠 있으면 열지 않는다."""
    path = _point_at(monkeypatch, inspect_wf_division, tmp_path / "live")
    path.parent.mkdir()
    duckdb.connect(str(path)).close()
    linked = tmp_path / "linked.duckdb"
    os.link(path, linked)
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: 1)

    assert inspect_wf_division.main(["--database", str(linked)]) == 1

    assert capsys.readouterr().out.splitlines() == [
        "사용자 앱이 떠 있습니다 — DB 는 열지 않았습니다. 앱을 끈 뒤 다시 칩니다(런북 1-1)."
    ]


def test_output_gets_the_same_lines_as_the_screen_in_utf8(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """사내 에이전트는 `--output` 파일을 읽어 옮긴다(런북 0장 — 콘솔을 대화에 붙이지 않게) — 파일에
    화면과 같은 줄이 UTF-8 로 남고, 지난 실행의 글은 비운다."""
    _point_at(monkeypatch, inspect_wf_division, tmp_path / "live")
    copy = tmp_path / "copy" / DB_NAME
    copy.parent.mkdir()
    duckdb.connect(str(copy)).close()
    output = tmp_path / "wf_division.md"
    output.write_text("지난 실행\n", encoding="utf-8")

    assert inspect_wf_division.main(["--database", str(copy), "--output", str(output)]) == 0

    screen = capsys.readouterr().out
    written = output.read_bytes().decode("utf-8")
    assert written == screen
    assert "지난 실행" not in written
    assert (
        written.splitlines()[0] == f"파일 {DB_NAME} · 사본(`--database` — 앱 프로세스는 보지 않음)"
    )


def test_output_keeps_the_refusal_line_when_the_user_app_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """앱이 떠 있어 DB 를 열지 않고 멈춰도 그 한 줄이 파일에 남는다 — 에이전트는 파일로 까닭을
    읽는다."""
    path = _point_at(monkeypatch, inspect_wf_division, tmp_path)
    duckdb.connect(str(path)).close()
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: 1)
    output = tmp_path / "wf_division.md"

    assert inspect_wf_division.main(["--output", str(output)]) == 1

    capsys.readouterr()
    assert output.read_text(encoding="utf-8").splitlines() == [
        "사용자 앱이 떠 있습니다 — DB 는 열지 않았습니다. 앱을 끈 뒤 다시 칩니다(런북 1-1)."
    ]
