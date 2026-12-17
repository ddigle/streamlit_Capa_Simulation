# Purpose: 새 서버 Admin 「서버 시작 점검」 창구가 지금 펼침과 같은 갈래 · 글을 싣고 부하 재기가
# 서는지 본다.

"""새 서버 「서버 시작 점검」(`api.start_check_view` — 장부 E3).

- 견본 결과 파일(합성 값)을 시험 자리에 두고 창구를 끝까지 부른다 — 단계 표 · 판정 · 사실 줄 ·
  「복사」 글이 지금 펼침의 같은 함수에서 나온 글과 같다(두 벌의 그물). 이 시험 프로세스에는
  Streamlit 실행 문맥이 없다 — 늦게 들이는 순수 함수가 문맥 없이 도는지도 여기서 본다.
- 결과 파일 없음(개발 PC) · 못 읽음 · CD 서버인데 없음의 세 갈래.
- 메모리 줄의 세션 칸은 탭 칸, 부하는 창구 요청이 넣는다(`RequestLoad`).
- 이 모듈은 Streamlit 을 들이지 않는다(하위 프로세스).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from capa_simulation import load_metrics, settings
from capa_simulation.api import admin_walls, start_check_view
from capa_simulation.api.app import ApiHeaders
from capa_simulation.auth import grades, request_context
from capa_simulation.io.container_start_report import CD_ONLY_ENVIRONMENT

PROJECT_ROOT = Path(__file__).resolve().parents[1]
V = "/api/v1"

REPORT: dict[str, Any] = {
    "version": 1,
    "written_at": "2026-12-09T09:00:00+09:00",
    "steps": {
        "install": {"status": "failed", "reason": "설치 시도 실패 — pip 종료 코드 1"},
        "token": {"status": "ok", "reason": "토큰 파일을 씀"},
        "user_name": {"status": "ok", "reason": "있음"},
    },
    "bigdataquery_version": None,
    "token_file": {"exists": True, "modified_at": "2026-12-09T09:00:00+09:00"},
    "user_name": {"present": True, "masked": "de***"},
    "missing_environment": ["CAPA_DEMO_EMPTY"],
    "pip_tail": ["ERROR: No matching distribution found for bigdataquery==9.9.9"],
}


@pytest.fixture(autouse=True)
def _fresh() -> Iterator[None]:
    request_context.install_api_judge()
    start_check_view.reset()
    yield
    start_check_view.reset()


def _app() -> Any:
    return ApiHeaders(Starlette(routes=start_check_view.routes()))


def _get(app: Any) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", "/admin/start-check")
    return response.status, json.loads(response.body)


def _section(app: Any) -> dict[str, Any]:
    status, body = _get(app)
    assert status == 200, body
    return dict(body["data"]["blocks"][start_check_view.BLOCK])


def _write_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str) -> Path:
    path = tmp_path / "container_start.json"
    path.write_text(body, encoding="utf-8")
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", path)
    return path


def _text(parts: list[dict[str, str]]) -> str:
    return "".join(part["text"] for part in parts)


def test_a_development_pc_has_no_start_check() -> None:
    assert _section(_app()) == {"visible": False}


def test_the_report_is_shown_with_the_same_steps_and_copy_as_the_current_panel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components import container_start_check as screen
    from capa_simulation.io.container_start_report import read_container_start_report

    _write_report(tmp_path, monkeypatch, json.dumps(REPORT, ensure_ascii=False))

    shown = _section(_app())

    report = read_container_start_report()
    assert report is not None
    assert shown["visible"] is True
    assert shown["title"] == f"서버 시작 점검 · {screen.start_verdict(report)}"
    assert "실패" in shown["title"]
    rows = shown["steps"]["rows"]
    assert [row[1] for row in rows] == ["실패", "정상", "정상", "건너뜀", "정상", "건너뜀"]
    assert [row[0] for row in rows][3:] == ["통합인증", "CUSTOM 원천 표", "DuckDB 메모리 한도"]
    widths = {column["name"]: column.get("px") for column in shown["steps"]["columns"]}
    assert widths == {"단계": 150, "결과": 70, "까닭": 690}
    assert _text(shown["caption"]) == "시작 기록 · 2026-12-09 09:00:00 · scripts/container_start.py"
    facts = [_text(line) for line in shown["facts"]]
    assert facts[: len(screen.report_fact_lines(report))] == [
        _text(start_check_view.line_parts(line)) for line in screen.report_fact_lines(report)
    ]
    assert any(line.startswith("메모리 지금 · RSS ") and "편집본 쥔 탭 " in line for line in facts)
    assert any(line.startswith("cgroup 메모리 지금 · ") for line in facts)
    assert [line.split(" · ")[0] for line in facts[-3:]] == ["화면 응답", "CPU", "동시 세션"]
    assert shown["token"]["button"] is None
    assert _text(shown["token"]["line"]).startswith("지금 토큰 · ")
    assert _text(shown["missing"]) == "시작 때 비어 있던 CD 환경변수 · CAPA_DEMO_EMPTY"
    assert shown["pip"]["lines"] == REPORT["pip_tail"]
    copy = shown["copy"]
    assert copy.startswith(shown["title"] + "\n\n")
    assert "단계\t결과\t까닭" in copy
    assert "설치 시도 실패 — pip 종료 코드 1" in copy
    assert "지금 토큰 · " in copy
    assert "No matching distribution found for bigdataquery==9.9.9" in copy


def test_the_token_button_is_offered_to_a_real_developer_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_report(tmp_path, monkeypatch, json.dumps(REPORT, ensure_ascii=False))
    monkeypatch.setattr(admin_walls, "real_developer", lambda: True)

    button = _section(_app())["token"]["button"]

    assert button["label"] == "토큰 넣기"
    assert button["apply"] == "넣기"
    assert isinstance(button["disabled"], bool) and button["help"]


def test_the_entry_cell_becomes_one_fact_line_after_the_report_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """입구 칸을 넣고 띄운 서버는 결과 파일 `entry` 칸을 입구 줄 하나로 보인다(바꾸는 날 런북이 보는
    줄) — 사실 줄 끝 · 메모리 줄 앞. 칸이 없으면 줄도 없다(위 시험)."""
    from capa_simulation.components import container_start_check as screen
    from capa_simulation.io.container_start_report import read_container_start_report

    entry: dict[str, object] = {"asked": "react", "used": "react", "reason": None, "detail": ""}
    entry |= {"boot_failed": ["start_object_sync"], "attempts": 2}
    _write_report(tmp_path, monkeypatch, json.dumps({**REPORT, "entry": entry}, ensure_ascii=False))
    report = read_container_start_report()
    assert report is not None

    facts = [_text(line) for line in _section(_app())["facts"]]

    after = facts[len(screen.report_fact_lines(report))]
    assert after == (
        "입구 · 새 화면(React) · 칸 CAPA_FRONTEND = react · 2번째 시도에 뜸 · "
        "실패한 기동 단계 start_object_sync"
    )
    assert facts[len(screen.report_fact_lines(report)) + 1].startswith("메모리 지금 · ")
    assert start_check_view.entry_lines() == [
        "**입구** · 새 화면(React) · 칸 `CAPA_FRONTEND` = `react` · 2번째 시도에 뜸 · "
        "실패한 기동 단계 `start_object_sync`"
    ]


def test_an_unreadable_report_is_its_own_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_report(tmp_path, monkeypatch, "{ 반쯤 쓰다 끊긴 글")

    shown = _section(_app())

    assert shown["title"] == "서버 시작 점검 · 결과 파일을 읽지 못함"
    assert "읽지 못했습니다" in _text(shown["notice"])
    assert shown["copy"].startswith(shown["title"] + "\n\n")
    assert "steps" not in shown


@pytest.mark.parametrize(
    ("verdict", "tone"),
    [("모두 정상", "ok"), ("건너뜀 있음", "wait"), ("실패 있음", "bad")],
)
def test_the_list_row_carries_the_title_verdict_and_its_tone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verdict: str, tone: str
) -> None:
    """Admin 목록 줄 둘째 줄(보드 답 D4-A) — 펼침 제목 끝 판정 낱말 그대로와 그 점(정상 · 건너뜀
    볼 것 · 실패)."""
    from capa_simulation.components import container_start_check as screen

    _write_report(tmp_path, monkeypatch, json.dumps(REPORT, ensure_ascii=False))
    monkeypatch.setattr(screen, "start_verdict", lambda _report: verdict)

    shown = _section(_app())

    assert shown["title"] == f"서버 시작 점검 · {verdict}"
    assert (shown["verdict"], shown["tone"]) == (verdict, tone)


def test_a_report_that_cannot_be_read_is_a_bad_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """결과 파일을 못 읽음 · 결과 없음은 목록 줄도 그 제목 끝 낱말과 bad 점."""
    _write_report(tmp_path, monkeypatch, "{ 반쯤 쓰다 끊긴 글")
    shown = _section(_app())
    assert (shown["verdict"], shown["tone"]) == ("결과 파일을 읽지 못함", "bad")

    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", tmp_path / "absent.json")
    monkeypatch.setenv(CD_ONLY_ENVIRONMENT[0], "demo-value")
    shown = _section(_app())
    assert (shown["verdict"], shown["tone"]) == ("결과 없음", "bad")


def test_a_cd_server_without_a_report_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(CD_ONLY_ENVIRONMENT[0], "demo-value")

    shown = _section(_app())

    assert shown["visible"] is True
    assert shown["title"] == "서버 시작 점검 · 결과 없음"
    assert "demo-value" not in json.dumps(shown, ensure_ascii=False)


def test_a_sync_server_adds_the_sync_rows_key_expiry_and_downtime_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S3 키나 `managed` 가 있는 서버(결과 파일 동기화 칸) — 동기화 줄 · S3 키 기한 줄이 표에,
    cgroup 한도 · 다운 시간 · 앞 pod 올림 간격이 사실 줄에 선다(지금 펼침과 같은 글 — 합성 값)."""
    ok = {"status": "ok", "reason": "정상"}
    report = {
        **REPORT,
        "steps": {"install": ok, "token": ok, "user_name": ok},
        "pip_tail": [],
        "missing_environment": [],
        "sync": {
            "steps": {
                "aws_profile": {"status": "ok", "reason": "씀"},
                "aws_cli": {"status": "failed", "reason": "판 다름 2.36.8"},
                "ecs": {"status": "ok", "reason": "HTTP 403 닿음"},
                "bucket": ok,
                "boot_pull": {"status": "ok", "reason": "세대 7 · 받음"},
            },
            "started_at_utc": "2026-12-09T00:00:00Z",
            "disk_free_bytes": 42949672960,
            "disk_total_bytes": 107374182400,
            "pod": "demo-pod-0",
            "memory_limit_bytes": 1073741824,
            "cpu_limit": 2.0,
            "logical_cores": 8,
            "duckdb_memory_limit": "800.0 MiB",
            "duckdb_threads": "2",
            "pull_seconds": 2.5,
            "previous_upload_utc": "2026-12-08T23:59:00Z",
        },
    }
    path = _write_report(tmp_path, monkeypatch, json.dumps(report, ensure_ascii=False))
    (path.parent / "container_app_ready.json").write_text(
        json.dumps({"ready_at_utc": "2026-12-09T00:00:45Z"}), encoding="utf-8"
    )

    shown = _section(_app())

    assert shown["title"] == "서버 시작 점검 · 실패 있음"
    assert [row[0] for row in shown["steps"]["rows"]][3:] == [
        "통합인증",
        "AWS 프로필",
        "aws CLI",
        "ECS 연결",
        "버킷 목록",
        "DB 받기",
        "S3 키 기한",
        "CUSTOM 원천 표",
        "DuckDB 메모리 한도",
    ]
    facts = [_text(line) for line in shown["facts"]]
    assert "/project 디스크 · 여유 40.0 GiB · 전체 100.0 GiB" in facts
    assert "한도 · 메모리 1.0 GiB · CPU 2 · 논리 코어 8" in facts
    assert "받기 2.5초 · 앱 응답까지 45초" in facts
    assert "앞 pod 마지막 올림 → 이번 앱 준비 · 105초" in facts
    assert "pod 끝 · pod-0" in facts
    assert "aws CLI\t실패\t판 다름 2.36.8" in shown["copy"]


def test_a_locked_admin_area_refuses_the_start_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_report(tmp_path, monkeypatch, json.dumps(REPORT, ensure_ascii=False))
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))

    status, body = _get(_app())

    assert status == 403
    assert body["error"] == "admin_locked"
    assert body["data"] is None


def test_line_parts_keep_labels_codes_and_escaped_text_as_letters() -> None:
    parts = start_check_view.line_parts("**자리** · `CAPA_X` · de\\*\\*\\* \\(합성\\)")

    assert parts == [
        {"kind": "strong", "text": "자리"},
        {"kind": "text", "text": " · "},
        {"kind": "code", "text": "CAPA_X"},
        {"kind": "text", "text": " · de*** (합성)"},
    ]


def test_api_requests_feed_the_load_lines_and_the_tab_count() -> None:
    async def ok(request: Request) -> PlainTextResponse:
        return PlainTextResponse("ok")

    app = Starlette(
        routes=[Route("/api/v1/me", ok), Route("/assets/x.js", ok)],
        middleware=[Middleware(start_check_view.RequestLoad)],
    )

    for tab in ("tab-a", "tab-b", "tab-a", "bad mark!"):
        assert http(app, "GET", f"{V}/me", headers={"x-capa-tab": tab}).status == 200
    assert http(app, "GET", "/assets/x.js", headers={"x-capa-tab": "tab-c"}).status == 200

    assert start_check_view.recent_tabs() == 2
    assert load_metrics.response_view().runs == 4
    assert start_check_view.load_lines()[0].startswith("**화면 응답** · 최근 1시간 4회")
    assert start_check_view.load_lines()[2].startswith("**동시 세션** · 지금 2")
    later = start_check_view.TAB_WINDOW_SECONDS + 1
    assert start_check_view.recent_tabs(time.monotonic() + later) == 0


def test_polled_marks_are_left_out_of_the_response_samples_but_keep_the_tab() -> None:
    """줄 차례 · HOME 계산 단계 · Admin 진단(동기화가 서는 서버에서 5초마다) 물음은 화면이 거듭
    묻는 진단 · 표지라 「화면 응답」 표본에 넣지 않는다(지금 앱 부하 줄이 프래그먼트만 도는 회차를
    세지 않는 것과 같은 뜻) — 느린 받기 하나에 빠른 물음이 덧붙어 느린 쪽이 묽어지지 않는다. 탭 칸은
    그대로 적고, 사람이 누른 가벼운 창구(칩 누름 확인)는 센다."""
    from capa_simulation.api import admin_diag, community, heavy_gate, home_view

    paths = {route.path for route in home_view.ROUTES}
    assert f"{home_view.VIEW_PATH}/progress" in paths
    assert "/admin/diag" in {route.path for route in admin_diag.routes()}
    assert start_check_view.UNTIMED_PATHS == {
        f"{V}{heavy_gate.LINE_PATH}",
        f"{V}{home_view.VIEW_PATH}/progress",
        f"{V}/admin/diag",
        community.STATUS_PATH,
        community.SYNC_PATH,
        community.OPEN_PATH,
        community.SAVE_PATH,
    }

    async def ok(request: Request) -> PlainTextResponse:
        return PlainTextResponse("ok")

    app = Starlette(
        routes=[
            Route(f"{V}/views/home", ok),
            Route(f"{V}/views/home/progress", ok),
            Route(f"{V}/views/home/chip-check", ok),
            Route(f"{V}/gate/line", ok),
            Route(f"{V}/admin/diag", ok),
        ],
        middleware=[Middleware(start_check_view.RequestLoad)],
    )

    for _ in range(5):
        assert http(app, "GET", f"{V}/gate/line", headers={"x-capa-tab": "tab-q"}).status == 200
        progress = http(app, "GET", f"{V}/views/home/progress", headers={"x-capa-tab": "tab-h"})
        assert progress.status == 200
        assert http(app, "GET", f"{V}/admin/diag", headers={"x-capa-tab": "tab-q"}).status == 200
    assert http(app, "GET", f"{V}/views/home").status == 200
    assert http(app, "GET", f"{V}/views/home/chip-check").status == 200

    # 읽은 값은 5초 동안 다시 쓰므로(`RESPONSE_CACHE_SECONDS`) 요청을 모두 보낸 뒤 한 번 읽는다.
    assert load_metrics.response_view().runs == 2
    assert start_check_view.recent_tabs() == 2


def test_the_start_check_view_does_not_bring_streamlit() -> None:
    env = {
        key: value for key, value in os.environ.items() if not key.startswith(("CAPA_", "ADFS_"))
    }
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    code = (
        "import json, sys\n"
        "import capa_simulation.api.start_check_view\n"
        "print(json.dumps(sorted(n for n in sys.modules if n.split('.')[0] == 'streamlit')))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=PROJECT_ROOT,
        timeout=120,
        check=True,
    )

    assert json.loads(done.stdout.strip().splitlines()[-1]) == []


def test_the_heavy_gate_and_home_memory_counts_sit_between_memory_and_load_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """무거운 계산 문(`heavy_gate.diag_lines`)의 두 줄이 메모리 줄 뒤 · 부하 줄 앞의 사실 줄(굵게
    라벨 · 값)로 서고 「복사」 에도 든다 — 문이 감싼 서버는 상한 · 기다림 상한까지."""
    from capa_simulation.api import heavy_gate

    async def inner(scope: Any, receive: Any, send: Any) -> None:  # 감쌀 앱 — 부르지 않는다
        raise AssertionError("부르지 않는다")

    monkeypatch.setattr(heavy_gate, "_GATES", type(heavy_gate._GATES)())
    held = heavy_gate.wrap(inner, {heavy_gate.WAIT_ENV: "45"})  # 약한 참조 — 시험 동안 쥔다
    _write_report(tmp_path, monkeypatch, json.dumps(REPORT, ensure_ascii=False))

    shown = _section(_app())

    facts = [_text(line) for line in shown["facts"]]
    labels = [line.split(" · ")[0] for line in facts]
    at = labels.index("HOME 응답 기억")
    assert labels[at + 1] == "무거운 계산 문"
    assert labels[at + 2 :] == ["개선", "개선 정리", "화면 응답", "CPU", "동시 세션"]
    assert labels[at - 1].startswith("DuckDB")
    gate = facts[at + 1]
    assert gate.startswith(f"무거운 계산 문 · 동시 0/{heavy_gate.DEFAULT_LIMIT} · 줄 0(최고 0)")
    assert "기다림 상한 45초" in gate
    assert shown["facts"][at + 1][0] == {"kind": "strong", "text": "무거운 계산 문"}
    assert gate in shown["copy"] and facts[at] in shown["copy"]
    assert held.limit == heavy_gate.DEFAULT_LIMIT


def test_a_server_without_the_gate_says_the_gate_is_open() -> None:
    from capa_simulation.api import heavy_gate

    saved = dict(heavy_gate._GATES)
    heavy_gate._GATES.clear()
    try:
        memory, gate = start_check_view.gate_lines()
    finally:
        heavy_gate._GATES.update(saved)
    assert memory.startswith("**HOME 응답 기억** · ")
    assert gate == "**무거운 계산 문** · 열림(상한 없음 · 응답 기억 안 씀)"


def test_the_improve_lines_sit_after_the_gate_lines_with_memory_values_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """개선 줄 둘이 문 줄 뒤 · 부하 줄 앞에 서고 「복사」 에도 든다. 저장소를 짓지 않는다(S3 0) —
    탐침 · 정리를 한 번도 돌리지 않은 서버는 `탐침 안잼` · `안 돎` 이다."""
    from capa_simulation.io import improve_cleanup, improve_store

    def never() -> None:
        raise AssertionError("서버 시작 점검이 개선 저장소를 지었다")

    monkeypatch.setattr(improve_store, "store", never)
    monkeypatch.setattr(improve_store, "current", lambda: None)
    monkeypatch.setattr(improve_cleanup, "last_tally", lambda: None)
    _write_report(tmp_path, monkeypatch, json.dumps(REPORT, ensure_ascii=False))

    shown = _section(_app())

    facts = [_text(line) for line in shown["facts"]]
    labels = [line.split(" · ")[0] for line in facts]
    at = labels.index("개선")
    assert labels[at - 1] == "무거운 계산 문"
    assert labels[at + 1] == "개선 정리"
    assert facts[at] == f"개선 · {improve_store.status_word()} · 탐침 안잼"
    assert facts[at + 1] == "개선 정리 · 안 돎"
    assert shown["facts"][at][0] == {"kind": "strong", "text": "개선"}
    assert facts[at] in shown["copy"] and facts[at + 1] in shown["copy"]


def test_the_improve_lines_carry_the_card_count_probe_and_cleanup_tally(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import datetime, timezone

    from capa_simulation.io import improve_cleanup, improve_store

    probe = improve_store.ProbeResult(
        at=datetime(2026, 12, 17, 18, 0, tzinfo=timezone.utc),
        conditional="지킴",
        missing="404",
        delete="됨",
    )
    tally = improve_cleanup.CleanupTally(
        at=datetime(2026, 12, 17, 18, 10, tzinfo=timezone.utc),
        deleted=False,
        cards=0,
        photos=0,
        objects=0,
        skipped=0,
        error=None,
    )
    monkeypatch.setattr(improve_store, "status_word", lambda: "ready")
    monkeypatch.setattr(improve_store, "memory_card_count", lambda: 3)
    monkeypatch.setattr(improve_store, "probe_result", lambda: probe)
    monkeypatch.setattr(improve_cleanup, "last_tally", lambda: tally)

    assert start_check_view.improve_lines() == [
        "**개선** · ready · 카드 3 · 조건쓰기 지킴 · 없는키 404 · 지우기 됨",
        "**개선 정리** · 셈만 · 지울 카드 0 · 지울 사진 0 · 건너뜀 0 · 마지막 12-18 03:10",
    ]

    monkeypatch.setattr(improve_store, "status_word", lambda: "꺼짐")
    monkeypatch.setattr(improve_store, "memory_card_count", lambda: None)
    monkeypatch.setattr(improve_store, "probe_result", lambda: None)
    assert start_check_view.improve_lines()[0] == "**개선** · 꺼짐 · 탐침 안잼"


def test_improve_lines_that_fall_over_leave_no_line(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.io import improve_store

    def broken() -> str:
        raise RuntimeError("demo")

    monkeypatch.setattr(improve_store, "status_word", broken)

    assert start_check_view.improve_lines() == []
