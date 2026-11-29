# Purpose: 「시트 엑셀」 통 세션 기억(`sheet_download`)의 차례 · 몇 벌 · 거름을 잰다.

"""`sheet_download` 의 세션 칸 기억 — 같은 키는 다시 짓지 않고, 새 것이 맨 뒤이며 넘치면 가장 오래된
것부터 버리고, 「가장 최근 것」 은 맨 뒤에서부터 고른다.

세션 칸은 사전으로 바꿔 끼운다(실행 문맥 없이 칸 읽기 · 쓰기만 본다).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
import streamlit as st

from capa_simulation.components import sheet_download

MEMO = "demo_sheet_memo"


@pytest.fixture
def state(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    fake: dict[str, object] = {}
    monkeypatch.setattr(st, "session_state", fake)
    return fake


def _builder(data: bytes, calls: list[bytes]) -> Callable[[], bytes]:
    def build() -> bytes:
        calls.append(data)
        return data

    return build


def test_same_key_is_not_built_again(state: dict[str, object]) -> None:
    calls: list[bytes] = []
    first = sheet_download.remembered_bytes(MEMO, ("a", 1), _builder(b"one", calls))
    again = sheet_download.remembered_bytes(MEMO, ("a", 1), _builder(b"two", calls))
    assert (first, again, calls) == (b"one", b"one", [b"one"])


def test_newest_goes_last_and_oldest_drops_first(state: dict[str, object]) -> None:
    calls: list[bytes] = []
    for number in (1, 2, 3):
        sheet_download.remembered_bytes(
            MEMO, ("a", number), _builder(f"v{number}".encode(), calls), limit=2
        )
    assert state[MEMO] == [(("a", 2), b"v2"), (("a", 3), b"v3")]


def test_latest_picks_the_most_recent_match(state: dict[str, object]) -> None:
    state[MEMO] = [
        (("a", 1), b"old"),
        (("b", 1), b"other"),
        (("a", 2), b"new"),
        (("b", 2), b"other-new"),
    ]
    picked = sheet_download.latest_remembered_bytes(MEMO, lambda key: key[0] == "a")
    assert picked == b"new"


def test_latest_skips_odd_entries_and_missing_slot(state: dict[str, object]) -> None:
    assert sheet_download.latest_remembered_bytes(MEMO, lambda key: True) is None
    state[MEMO] = "not a list"
    assert sheet_download.latest_remembered_bytes(MEMO, lambda key: True) is None
    state[MEMO] = [(("a", 1), b"kept"), ("a", "text"), (("a", 2),), "loose"]
    assert sheet_download.latest_remembered_bytes(MEMO, lambda key: True) == b"kept"


def test_failed_build_is_not_remembered(state: dict[str, object]) -> None:
    def broken() -> bytes:
        raise RuntimeError("짓기 실패 대역")

    with pytest.raises(RuntimeError):
        sheet_download.remembered_bytes(MEMO, ("a", 1), broken)
    assert MEMO not in state
