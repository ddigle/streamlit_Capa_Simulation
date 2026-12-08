# Purpose: 세션 띠 글 · 규칙 값 생성물이 원천과 같고 띠 갈래가 문지기 까닭 낱말과 맞는지 지킨다.

"""세션 띠 생성물 그물(장부 D1 · D2 · D3).

React 바깥 틀은 「다시 로그인」 · 재시작 · 끊김 띠, 로그인 늘리기, 공지 받기의 글 · 경로 · 시간을
생성물 `frontend/src/text/gen/session.ts` 에서만 읽는다. 원천(지금 툴바 스크립트 상수 · 알림 칸 글 ·
`api/shell_texts.SESSION_TEXT`)이 바뀌면 생성물을 다시 지어 함께 커밋해야 한다.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_session_texts as export  # noqa: E402

from capa_simulation.api import shell_texts  # noqa: E402
from capa_simulation.auth import names  # noqa: E402


def test_the_generated_file_is_fresh() -> None:
    assert export.main(["--check"]) == 0


def test_band_kinds_are_the_gate_reasons_and_the_legacy_fallback() -> None:
    bands = export.payload()["bands"]
    assert set(bands) == {names.REASON_OTHER, names.REASON_DENIED, names.REASON_UNREAD, "legacy"}
    for band in bands.values():
        assert band["notice"] and band["label"]


def test_new_app_texts_do_not_shadow_the_current_app_texts() -> None:
    texts = export.payload()["texts"]
    for key, value in shell_texts.SESSION_TEXT.items():
        assert texts[key] == value
    assert len(texts) == 7 + len(shell_texts.SESSION_TEXT)


def test_the_refresh_request_and_notice_path_are_the_current_ones() -> None:
    data = export.payload()
    assert data["paths"]["refresh"] == names.REFRESH_PATH
    assert data["paths"]["notice"] == names.NOTICE_PATH
    assert data["headers"]["refresh"] == names.REFRESH_HEADER
    assert data["headers"]["refreshValue"] == names.REFRESH_HEADER_VALUE
    # 공지는 10초마다 · 늘리기는 5분마다(지금 툴바 스크립트 값 그대로).
    assert data["times"]["noticePollMs"] == 10_000
    assert data["times"]["refreshGapMs"] == 5 * 60 * 1000


def test_the_notice_fixture_has_the_shape_of_the_board_payload() -> None:
    """React 공지 받기 시험의 견본(`frontend/src/state/notice.fixture.json`)은 공지판 꼴 그대로다 —
    손으로 지은 꼴이 시험만 지나고 실제 꼴에서 깨지지 않게(열쇠 · 알림 표지 칸 · 코드)."""
    import json
    from datetime import datetime, timedelta

    from capa_simulation import notice_board
    from capa_simulation.korea_time import KST

    fixture = json.loads(
        (PROJECT_ROOT / "frontend" / "src" / "state" / "notice.fixture.json").read_text("utf-8")
    )
    now = datetime(2026, 11, 17, 17, 40, tzinfo=KST)
    notice_board.reset()
    try:
        live = {"none": notice_board.payload(now)}
        sent = notice_board.send("합성 공지", now + timedelta(minutes=40), now=now)
        live["standing"] = notice_board.payload(now)
        notice_board.withdraw(sent.id, now=now)
        live["withdrawn"] = notice_board.payload(now)
    finally:
        notice_board.reset()
    assert set(fixture) == set(live)
    for name, payload in live.items():
        held = fixture[name]
        assert set(held) == set(payload), name
        assert held["rev"] == payload["rev"], name
        assert set(held["note"]) == set(payload["note"]), name
        assert held["note"]["code"] == payload["note"]["code"] == notice_board.NOTICE_CODE
        assert held["note"]["active"] == payload["note"]["active"], name
        assert held["note"]["scope"] == payload["note"]["scope"], name
        if payload["notice"] is None:
            assert held["notice"] is None, name
        else:
            assert set(held["notice"]) == set(payload["notice"]), name
