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
