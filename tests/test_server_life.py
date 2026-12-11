# Purpose: 서버 생애 표지(정상 끝 · 갑자기 끝 · 첫 시작 · 쓰기 못 하는 자리)와 앱 로거를 지킨다.

"""서버 생애 표지 · 앱 로거(`capa_simulation.server_life`).

- 한 실행은 `begin` → (수명 훅 끝) `end` 다. 다음 실행은 새 프로세스라 시험은 판정을 비우고
  (`server_life.reset`) 다시 `begin` 해 그 차례를 흉내 낸다 — 표지는 시작 결과 파일 옆(tmp)이다.
- 「서버 시작 점검」 의 「앞 서버 끝」 줄(`container_start_check.life_line`)은 두 화면이 함께 쓰는
  사실 줄(`report_fact_lines`)에 들고, 새 서버 창구에도 같은 글로 실린다.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette

from capa_simulation import server_life, settings
from capa_simulation.components import container_start_check as screen
from capa_simulation.components.literal_markdown import literal_markdown
from capa_simulation.io.container_start_report import STEPS, parse_report

STARTED = "2026-12-12T03:00:00Z"
ENDED = "2026-12-12T03:10:05Z"
NEXT = "2026-12-12T03:12:00Z"
# 위 둘의 KST 시각(진단 펼침 시각 꼴) — 사실 줄은 마크다운이라 글자 그대로 막아 싣는다.
STARTED_KST = literal_markdown("2026-12-12 12:00:00")
ENDED_KST = literal_markdown("2026-12-12 12:10:05")


@pytest.fixture
def report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """시작 스크립트가 남긴 결과 파일(합성 값) — 표지는 그 옆에 선다."""
    path = tmp_path / "data" / "temp" / "container_start.json"
    path.parent.mkdir(parents=True)
    steps = {name: {"status": "ok", "reason": "있음"} for name in STEPS}
    path.write_text(json.dumps({"steps": steps}), encoding="utf-8")
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", path)
    return path


def _next_process() -> None:
    """다음 실행 — 프로세스 값(판정 · 앱 로거)을 비운다. 표지 파일은 디스크에 남는다."""
    server_life.reset()


def _marker() -> dict[str, Any]:
    return dict(json.loads(server_life.life_path().read_text(encoding="utf-8")))


# ---------------------------------------------------------------- 네 갈래
def test_a_first_start_has_no_previous_mark_and_writes_running(report: Path) -> None:
    state = server_life.begin(now=STARTED)

    assert server_life.life_path() == report.with_name(server_life.LIFE_NAME)
    assert state is not None and state.written
    assert state.previous == server_life.PreviousEnd(server_life.END_NONE)
    assert _marker() == {"version": 1, "state": "running", "started_at_utc": STARTED}
    assert screen.life_line(state) == "**앞 서버 끝** · 모름 — 앞 표지 없음"


def test_a_clean_end_leaves_the_mark_and_the_next_start_reads_it(report: Path) -> None:
    server_life.begin(now=STARTED)
    assert server_life.end(now=ENDED)
    assert _marker()["state"] == "ended"

    _next_process()
    state = server_life.begin(now=NEXT)

    assert state is not None
    assert state.previous == server_life.PreviousEnd(server_life.END_CLEAN, STARTED, ENDED)
    assert screen.life_line(state) == f"**앞 서버 끝** · 정상 끝 · {ENDED_KST}"
    assert _marker() == {"version": 1, "state": "running", "started_at_utc": NEXT}


def test_a_sudden_end_leaves_running_and_the_next_start_notices(report: Path) -> None:
    """수명 훅의 끝을 지나지 못한 실행(SIGKILL · OOM)은 「도는 중」 을 남긴다."""
    server_life.begin(now=STARTED)

    _next_process()
    state = server_life.begin(now=NEXT)

    assert state is not None
    assert state.previous == server_life.PreviousEnd(server_life.END_SUDDEN, STARTED)
    assert (
        screen.life_line(state) == f"**앞 서버 끝** · 갑자기 끝 — 끝 표지 없음 · 시작 {STARTED_KST}"
    )


def test_a_place_it_cannot_write_does_not_stop_the_start(report: Path) -> None:
    """표지 자리에 폴더가 서 있으면(읽지도 쓰지도 못함) 기동은 이어 가고 줄이 그 사실을 보인다."""
    server_life.life_path().mkdir()

    state = server_life.begin(now=STARTED)

    assert state is not None and not state.written
    assert state.previous.kind == server_life.END_UNREAD
    assert not server_life.end(now=ENDED)
    assert screen.life_line(state) == (
        "**앞 서버 끝** · 모름 — 표지를 읽지 못함 · 이번 표지를 쓰지 못함"
    )
    assert sorted(path.name for path in report.parent.iterdir()) == [
        report.name,
        server_life.LIFE_NAME,
    ], "쓰다 남은 임시 파일이 없다"


def test_a_failed_write_keeps_the_previous_reading(
    report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """앞 표지는 읽었는데 이번 「도는 중」 을 못 쓰면 앞 끝은 그대로 보이고 꼬리가 붙는다."""
    server_life.begin(now=STARTED)
    server_life.end(now=ENDED)
    _next_process()

    def refuse(*_args: object) -> None:
        raise PermissionError("쓰기 거절")

    monkeypatch.setattr(os, "replace", refuse)
    state = server_life.begin(now=NEXT)

    assert state is not None and not state.written
    assert state.previous.kind == server_life.END_CLEAN
    assert screen.life_line(state) == (
        f"**앞 서버 끝** · 정상 끝 · {ENDED_KST} · 이번 표지를 쓰지 못함"
    )
    assert _marker()["state"] == "ended", "앞 표지는 그대로 남는다"


# ---------------------------------------------------------------- 문 · 한 번 · 꼴
def test_a_place_without_the_start_script_reads_and_writes_nothing(tmp_path: Path) -> None:
    """결과 파일이 없는 자리(개발 · 사내 PC)는 표지를 보지 않아 줄도 없다."""
    assert not settings.CONTAINER_START_REPORT_PATH.exists()

    assert server_life.begin(now=STARTED) is None
    assert server_life.current() is None
    assert not server_life.end(now=ENDED)
    assert not server_life.life_path().exists()
    assert screen.life_line(server_life.current()) is None


def test_the_reading_is_once_per_process(report: Path) -> None:
    """다시 불러도 처음 판정을 쥔다 — 제 「도는 중」 을 앞 실행의 갑자기 끝으로 읽지 않는다."""
    first = server_life.begin(now=STARTED)

    again = server_life.begin(now=NEXT)

    assert again is first and server_life.current() is first
    assert first is not None and first.previous.kind == server_life.END_NONE
    assert _marker()["started_at_utc"] == STARTED


@pytest.mark.parametrize(
    "body",
    [
        "{ 반쯤 쓰다 끊긴 글".encode(),
        json.dumps(["running"]).encode(),
        json.dumps({"state": "모르는 낱말"}).encode(),
        b"\xff\xfe\x00 UTF-8 \xc3",
    ],
)
def test_a_mark_of_another_shape_reads_as_unknown(report: Path, body: bytes) -> None:
    """꼴이 어긋나거나 UTF-8 이 아닌 표지도 기동 맨 앞에서 예외를 내지 않고 모름으로 읽힌다."""
    server_life.life_path().write_bytes(body)

    state = server_life.begin(now=STARTED)

    assert state is not None and state.written
    assert state.previous == server_life.PreviousEnd(server_life.END_UNREAD)
    assert screen.life_line(state) == "**앞 서버 끝** · 모름 — 표지를 읽지 못함"


def test_moments_of_another_shape_are_dropped(report: Path) -> None:
    payload = {"state": "ended", "started_at_utc": "<script>", "ended_at_utc": 5}
    server_life.life_path().write_text(json.dumps(payload), encoding="utf-8")

    state = server_life.begin(now=STARTED)

    assert state is not None
    assert state.previous == server_life.PreviousEnd(server_life.END_CLEAN)
    assert screen.life_line(state) == "**앞 서버 끝** · 정상 끝"


# ---------------------------------------------------------------- 지금 입구의 수명 훅
def test_the_streamlit_lifespan_marks_the_end_only_when_it_finishes(report: Path) -> None:
    async def run(fail: bool) -> None:
        async with server_life.lifespan(None):
            if fail:
                raise RuntimeError("끝 전에 넘어짐")

    server_life.begin(now=STARTED)
    with pytest.raises(RuntimeError):
        asyncio.run(run(True))
    assert server_life.read_previous().kind == server_life.END_SUDDEN

    asyncio.run(run(False))
    assert server_life.read_previous().kind == server_life.END_CLEAN


# ---------------------------------------------------------------- 「서버 시작 점검」 줄
def test_the_line_sits_after_the_report_lines_on_both_screens(report: Path) -> None:
    """두 화면이 함께 쓰는 사실 줄 끝에 서고, 새 서버 창구에도 같은 글이다."""
    from capa_simulation.api import start_check_view
    from capa_simulation.api.app import ApiHeaders
    from capa_simulation.auth import request_context

    parsed = parse_report(json.loads(report.read_text(encoding="utf-8")))
    assert parsed is not None
    before = screen.report_fact_lines(parsed)
    server_life.begin(now=STARTED)

    lines = screen.report_fact_lines(parsed)

    assert lines == [*before, "**앞 서버 끝** · 모름 — 앞 표지 없음"]
    request_context.install_api_judge()
    app = ApiHeaders(Starlette(routes=start_check_view.routes()))
    body = json.loads(http(app, "GET", "/admin/start-check").body)
    facts = body["data"]["blocks"][start_check_view.BLOCK]["facts"]
    shown = ["".join(part["text"] for part in line) for line in facts]
    assert shown[len(lines) - 1] == "앞 서버 끝 · 모름 — 앞 표지 없음"


# ---------------------------------------------------------------- 앱 로거
def test_the_app_logger_prints_warnings_once_with_time_and_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert server_life.install_app_logger()
    assert not server_life.install_app_logger(), "두 번 달지 않는다"
    sso = logging.getLogger("capa_simulation.sso")
    sso_propagate = sso.propagate
    sso.propagate = False
    try:
        logging.getLogger("capa_simulation.demo_part").warning("경고 한 줄")
        logging.getLogger("capa_simulation.demo_part").info("버리는 줄")
        sso.warning("통합인증 줄")
    finally:
        sso.propagate = sso_propagate

    printed = capsys.readouterr().out.splitlines()
    assert len(printed) == 1
    assert printed[0].endswith(" WARNING capa_simulation.demo_part 경고 한 줄")
    assert printed[0][:4].isdigit(), "시각이 앞에 선다"


def test_begin_hangs_the_app_logger_even_without_the_report() -> None:
    server_life.begin(now=STARTED)
    server_life.begin(now=STARTED)

    marked = [
        handler
        for handler in logging.getLogger(server_life.APP_LOGGER).handlers
        if getattr(handler, "_capa_app_stdout", False)
    ]
    assert len(marked) == 1
    server_life.reset()
    assert not any(
        getattr(handler, "_capa_app_stdout", False)
        for handler in logging.getLogger(server_life.APP_LOGGER).handlers
    )
