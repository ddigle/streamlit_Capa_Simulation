# Purpose: 새 서버 창구가 「데이터 Error」 마크 두 칸 글과 그 알림을 지금 앱 갈래로 싣는지 지킨다.

"""지금 앱의 오류 자리는 `components.data_error_mark.place_html` 하나다 — 빈 상태 글이면 회색 한
줄, 아니면 칠한 「! 데이터 Error」 칸 + 「Alarm 확인 필요」 칸 두 칸 상자다(글은 상수 둘). 새 화면은
그 두 글을 서버에서 받는다(결정 4) — 창구가 마크 글을 실을 때 둘째 칸 글도 함께 싣는지, 마크 글을
상수 대신 손으로 적지 않았는지 본다(그물). 생산 계획 환산 탭 · 수율 탭 멈춤처럼 지금 앱이
`render_data_error(message)` 로 마크만 세우는 자리는 오류 글을 마크 글로 싣지 않는다. 그 자리의
알림은 낱말 표의 감싸개(`react_words.data_error_note`) 하나로 짓는다.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT

API = Path(__file__).resolve().parents[1] / "src" / "capa_simulation" / "api"
# 마크 글 칸 — `"mark": …MARK_LABEL` 또는 Space 층 자리 `"text": MARK_LABEL`.
_MARK_FIELD = re.compile(r'^(\s*)"(mark|text)": [^\n]*\bMARK_LABEL\b[^\n]*\n', re.M)
_NEXT_FIELD = re.compile(r'^\s*"next": [^\n]*\bMARK_NEXT\b')


def test_every_mark_field_the_server_sends_carries_the_second_cell_text() -> None:
    sites = 0
    for path in sorted(API.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for match in _MARK_FIELD.finditer(text):
            sites += 1
            follow = text[match.end() :].split("\n", 1)[0]
            where = f"{path.name}: {match.group(0).strip()}"
            assert _NEXT_FIELD.match(follow), f"{where} 뒤에 next 칸 없음"
    # 마크를 싣는 창구 자리(화면 열다섯 남짓) — 줄어들면 그물이 비었다.
    assert sites >= 15


def test_no_view_writes_the_mark_text_by_hand() -> None:
    hand = [
        path.name
        for path in sorted(API.glob("*.py"))
        if re.search(r'"(mark|text)": "데이터 Error"', path.read_text(encoding="utf-8"))
    ]
    assert hand == []


def test_the_conversion_and_yield_stops_place_the_mark_not_the_error_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """환산 탭 오류 · 수율 탭 멈춤 — 지금 `render_data_error(message)` 는 마크(빈 상태면 회색 한
    줄)만 세우고 글은 ST-20 알림으로 보낸다. 빈 상태 글은 없는 저장소 자리에서 고른다 — 저장소
    `data/` 에 DB 가 있는 트리(사내 관문)에서 운영 자리를 열지 않게."""
    import capa_simulation.settings as settings
    from capa_simulation.api import production_plan_view as view
    from capa_simulation.page_bootstrap import empty_state, no_revision_message

    text = view.yield_stop_text("연결 키 결측")
    assert view.error_place(text) == {"mark": MARK_LABEL, "next": MARK_NEXT, "line": None}
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "absent" / "capa_simulation.duckdb")
    blank = no_revision_message()
    state = empty_state(blank)
    assert state is not None
    assert view.error_place(blank) == {"mark": None, "next": None, "line": state.line}


def test_every_error_note_the_server_sends_leaves_through_the_word_table() -> None:
    """지금 앱이 짓는 「데이터 Error」 · 빈 상태 알림(`data_error_mark.data_error_note`)을 창구는
    낱말 표의 감싸개로만 부른다 — 공식버전 없음 알림(SC-01)은 어느 화면이 내도 같은 줄이라, 한
    화면만 옛 단추 이름을 실으면 알림 글이 화면마다 오간다. 감싸개는 원문으로 갈래를 고른 뒤 그
    알림 글만 새 화면 이름으로 바꾸고, 다른 알림 글은 그대로다."""
    from capa_simulation import page_bootstrap
    from capa_simulation.api import react_words

    direct = sorted(
        f"{path.name}:{node.lineno}"
        for path in API.glob("*.py")
        if path.name != "react_words.py"
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module == "capa_simulation.components.data_error_mark"
        and any(alias.name == "data_error_note" for alias in node.names)
    )
    assert direct == []
    assert {page_bootstrap.MISSING_OFFICIAL_CODE} == react_words.SHARED_NOTE_CODES
    archived = react_words.data_error_note(page_bootstrap.ARCHIVED_ONLY_MESSAGE, code="ST-20")
    assert archived["code"] == "SC-01" and "「보관함」 › 「되살리기」" in archived["short"]
    text = "「CSV 양식 다운로드」 로 받은 양식이 아닙니다."
    other = react_words.data_error_note(text, code="ST-20")
    assert (other["code"], other["full"]) == ("ST-20", text)
