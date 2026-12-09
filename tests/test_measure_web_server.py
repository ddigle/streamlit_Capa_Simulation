# Purpose: 새 서버 재기 도구의 띄우기 거절 · 서버 환경 · 셈 · 결과 표를 지킨다.

"""새 서버 재기 도구(`scripts/measure_web_server.py` — 장부 J8).

포트를 열거나 서버를 띄우지 않는다 — 띄우기 앞 거절 · 띄우는 서버 환경 · 편집본 값 · 셈 · 메모리
읽기(가짜 `/proc`) · 결과 표만 본다. 실제 재기는 합성 표본 사본으로 돌려 확인했다(갈래 기록).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import measure_web_server as tool  # noqa: E402


def test_the_launch_refuses_people_ports_the_live_db_and_a_folder_without_the_db(
    tmp_path: Path,
) -> None:
    (tmp_path / tool.DB_FILES[0]).write_bytes(b"")
    assert tool.check_launch(tmp_path, 8501) is not None
    assert tool.check_launch(tmp_path, 8519) is not None
    assert tool.check_launch(tool.LIVE_DATA_DIR, 8790) is not None
    assert tool.check_launch(tmp_path / "none", 8790) is not None
    assert tool.check_launch(tmp_path, 8790) is None


def test_the_launched_server_runs_without_sign_in_operation_marks_or_modules(
    tmp_path: Path,
) -> None:
    given = {
        "ADFS_CLIENT_ID": "x",
        "CAPA_SSO": "on",
        "APP_ENV": "prod",
        "CAPA_AUTO_OFFICIAL_UPDATE": "1",
        "KEEP": "1",
    }
    env = tool.server_env(given, tmp_path, None)
    assert not {"ADFS_CLIENT_ID", "CAPA_SSO", "APP_ENV", "CAPA_AUTO_OFFICIAL_UPDATE"} & set(env)
    assert env["KEEP"] == "1"
    assert env[tool.MODULES_ENV] == "off"
    assert env["PYTHONPATH"] == str(PROJECT_ROOT / "src")
    assert env["TMPDIR"] == str(tmp_path / "tmp")
    assert tool.HEAVY_LIMIT_ENV not in env
    assert tool.server_env(given, tmp_path, "1")[tool.HEAVY_LIMIT_ENV] == "1"


def test_the_dropped_opt_in_is_the_scheduler_cell() -> None:
    """빼는 자동 갱신 허락 칸은 예약 모듈이 읽는 그 이름이다(사본 위에 예약 스레드가 서지 않게)."""
    from capa_simulation.auto_update_scheduler import ENV_VAR

    assert ENV_VAR in tool.DROPPED_ENV


def test_each_tab_edits_a_slightly_different_value_inside_the_range() -> None:
    values = [tool.edited_value(0.8, index) for index in range(20)]
    assert len(set(values)) == 20
    assert all(0.78 < value < 0.8 for value in values)
    assert tool.edited_value(0, 0) == 0.001
    assert tool.edited_value(None, 1) == 0.002


def test_the_spread_and_the_front_cut_counts() -> None:
    assert tool.spread([]) == {"first": None, "median": None, "last": None}
    assert tool.spread([3.0, 1.0, 2.0]) == {"first": 1.0, "median": 2.0, "last": 3.0}
    assert tool.over_cut([10.0, 61.0, 130.0], (60.0, 120.0)) == {"60": 2, "120": 1}


def test_memory_reads_rss_and_peak_from_proc(tmp_path: Path) -> None:
    (tmp_path / "42").mkdir()
    (tmp_path / "42" / "status").write_text(
        "Name:\tpython\nVmHWM:\t  716800 kB\nVmRSS:\t  512000 kB\nThreads:\t9\n",
        encoding="utf-8",
    )
    assert tool.memory_mb(42, proc=tmp_path) == {"rss": 500.0, "peak": 700.0}
    assert tool.memory_mb(7, proc=tmp_path) == {"rss": None, "peak": None}
    assert tool.memory_mb(None) == {"rss": None, "peak": None}


def _burst(n: int, last: float) -> dict[str, Any]:
    return {
        "n": n,
        "wall": last,
        "first": 0.1,
        "median": last / 2,
        "last": last,
        "statuses": ["200"],
        "over_cut": {"60": 0, "120": 0},
        "health_max": 0.01,
        "health_fail": 0,
        "shell_max": 0.2,
        "rss_peak_seen": 350.0,
        "memory_after": {"rss": 340.0, "peak": 360.0},
    }


def test_the_report_names_the_longest_requests_and_both_bursts() -> None:
    result = {
        "boot_seconds": 0.5,
        "memory_idle": {"rss": 164.0, "peak": 170.0},
        "shell_first": 0.9,
        "home_first": {"seconds": 1.5, "status": 200, "wire": 85_000, "size": 767_000},
        "home_again": {"first": 0.05, "median": 0.06, "last": 0.07},
        "views_first": [
            {"path": "/views/static-capa", "seconds": 0.05, "status": 200},
            {"path": "/views/process-capa-detail", "seconds": 2.0, "status": 200},
        ],
        "draft_home": {"seconds": 1.0, "status": 200},
        "same_revision": [_burst(20, 0.65)],
        "own_drafts": [{**_burst(20, 33.8), "statuses": ["200", "None"]}],
        "memory_end": {"rss": 335.0, "peak": 368.0},
    }
    text = "\n".join(tool.report(result))
    assert "뜨는 시간 0.50초" in text
    assert "첫 HOME 1.50초" in text
    assert text.index("/views/process-capa-detail") < text.index("/views/static-capa")
    assert "같은 리비전 HOME 동시(늘 있는 장면):" in text
    assert "탭마다 다른 편집본 HOME 동시(가장 나쁜 장면):" in text
    assert "상태 200,None" in text
    assert "프로세스 최고(VmHWM) 368MB" in text


def test_a_store_without_an_official_revision_stops_with_a_reason() -> None:
    lines = tool.report({"memory_idle": {"rss": None, "peak": None}, "stopped": "까닭"})
    assert lines[-1] == "멈춤: 까닭"


@pytest.mark.parametrize(
    "argv",
    [
        ["--data-dir", "x"],
        ["--base", "http://127.0.0.1:1", "--steps", "a"],
        ["--base", "http://127.0.0.1:1", "--steps", "0"],
    ],
)
def test_bad_arguments_stop_before_anything_runs(argv: list[str]) -> None:
    assert tool.main(argv) == 2


def test_the_two_ways_cannot_be_given_together() -> None:
    with pytest.raises(SystemExit):
        tool.build_parser().parse_args(["--data-dir", "x", "--base", "y"])
