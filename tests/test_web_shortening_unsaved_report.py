# Purpose: 필요 단축 일정이 탭 편집본으로 돌 때 내려받기 이름 꼬리 · 진척 보고 조건 표지 · 기준선
# 거절이 지금 앱과 같은지 본다.

"""「진척 보고」 미저장 표지 되살림(2026-12-02 끝 검토 R10 (가) — 2026-11-29 결정, 가정 묶음 RS3).

계산 화면이 탭 편집본(`source=draft:<번호>`)으로 돌므로 「저장된 리비전만 연다」 는 바탕이 무너졌다.
지금 앱(`required_shortening_panel` · `shortening_progress_panel`)처럼 —

- 저장하지 않은 기준 정보 · 생산 계획 고침이 있으면 내려받기 다섯(CSV 셋 · 진척 비교 CSV ·
  진척 보고) 이름에 꼬리 `_unsaved`(`edited_file_name`), 「진척 보고」 진척 비교 · 이행 지연 머리에
  「조건 표지」 줄(`UNSAVED_SCENARIO_MARK`), 기준선 · 「이번 주 값 넣기」 는 거절(`_save_context`).
- 이 탭에 저장하지 않은 설비 편집이 있으면 「조건 표지」 에 `UNSAVED_EQUIPMENT_MARK`(먼저). 화면의
  `<a download>` 는 탭 머리를 싣지 못해 탭 표지를 질의 `tab` 으로 싣는다.
- 저장된 리비전으로 물으면 꼬리 · 표지가 없다.

DB · 업무 「오늘」 은 `test_web_required_shortening` 의 시험 서버, 편집 적용은
`test_web_scenario_draft_source` 의 도우미(기준 정보 편집 표 적용)다.
"""

from __future__ import annotations

import inspect
import io
import json
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest
import test_web_required_shortening as base
from asgi_driver import http
from test_web_required_shortening import DAY, VIEW
from test_web_scenario_draft_source import TAB, _ref_apply, _revision

from capa_simulation.api import scenario_edits, shortening_view
from capa_simulation.components import required_shortening_panel
from capa_simulation.components.required_shortening_panel import (
    UNSAVED_EQUIPMENT_MARK,
    UNSAVED_SCENARIO_MARK,
)

FILE_KEYS = shortening_view.FILE_KEYS
CSV_KEYS = tuple(key for key in FILE_KEYS if key != shortening_view.REPORT_XLSX)


@pytest.fixture
def host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """`test_web_required_shortening` 의 시험 서버 그대로 — 편집본 칸은 시험마다 비운다."""
    from capa_simulation.api import grid_drafts, production_plan

    scenario_edits.EDITS.clear()
    grid_drafts.BOOK.clear()
    production_plan.clear()
    yield from base.host._get_wrapped_function()(tmp_path, monkeypatch)
    scenario_edits.EDITS.clear()
    grid_drafts.BOOK.clear()
    production_plan.clear()


def _get(app: Any, target: str, tab: str | None = TAB) -> Any:
    headers = {} if tab is None else {"x-capa-tab": tab}
    return http(app, "GET", target, headers=headers)


def _blocks(app: Any, query: str) -> dict[str, Any]:
    response = _get(app, f"{VIEW}?{DAY}&{query}")
    body = json.loads(response.body)
    assert response.status == 200, body
    return dict(body["data"]["blocks"])


def _baseline(app: Any, revision: str) -> str:
    query = f"source=revision:{revision}"
    token = _blocks(app, query)["required_shortening/save"]["token"]
    response = http(
        app,
        "POST",
        f"/api/v1/shortening/baselines?{DAY}&{query}",
        headers={"content-type": "application/json", "x-capa-tab": TAB},
        body=json.dumps({"name": "기준선 U", "token": token}).encode("utf-8"),
    )
    body = json.loads(response.body)
    assert response.status == 200, body
    return str(body["data"]["baseline"]["id"])


def _names(blocks: dict[str, Any]) -> dict[str, str]:
    return {
        item["key"]: item["fileName"] for item in blocks["required_shortening/downloads"]["items"]
    }


def _report(app: Any, query: str, tab: str | None = TAB) -> tuple[str, str]:
    """「진척 보고」 — (받은 이름, 글자 전부)."""
    key = shortening_view.REPORT_XLSX
    response = _get(app, f"{VIEW}/files/{key}?{DAY}&{query}", tab=tab)
    assert response.status == 200, response.body[:200]
    disposition = str(response.header("content-disposition"))
    name = unquote(disposition.split("UTF-8''", 1)[1])
    with zipfile.ZipFile(io.BytesIO(response.body)) as archive:
        strings = archive.read("xl/sharedStrings.xml").decode("utf-8")
    return name, strings


def _draft(app: Any, revision: str) -> str:
    _ref_apply(app, revision, "RQ_RUN_RATE", 0.31)
    held = scenario_edits.EDITS.slot("", TAB)
    assert held is not None and held.unsaved
    return str(held.edit_id)


def test_a_saved_revision_has_no_tail_and_no_condition_marks(host: Any) -> None:
    revision = _revision(host)
    baseline_id = _baseline(host, revision)
    query = f"source=revision:{revision}&compare={baseline_id}"
    names = _names(_blocks(host, query))
    assert set(names) == set(FILE_KEYS)
    assert not any("_unsaved" in name for name in names.values()), names
    name, strings = _report(host, query)
    assert name == names[shortening_view.REPORT_XLSX]
    assert "진척 비교" in strings and "조건 표지" not in strings


def test_an_applied_edit_tails_every_download_and_marks_the_report(host: Any) -> None:
    revision = _revision(host)
    baseline_id = _baseline(host, revision)
    draft = _draft(host, revision)
    query = f"source=draft:{draft}&compare={baseline_id}"
    names = _names(_blocks(host, query))
    assert set(names) == set(FILE_KEYS)
    for key, name in names.items():
        assert name.endswith(("_unsaved.csv", "_unsaved.xlsx")), (key, name)
    name, strings = _report(host, query)
    assert name == names[shortening_view.REPORT_XLSX]
    assert "조건 표지" in strings and UNSAVED_SCENARIO_MARK in strings
    assert UNSAVED_EQUIPMENT_MARK not in strings
    # 받은 CSV 이름도 꼬리(서버가 짓는 이름 한 곳).
    for key in CSV_KEYS:
        response = _get(host, f"{VIEW}/files/{key}?{DAY}&{query}")
        assert response.status == 200, key
        assert "_unsaved" in unquote(str(response.header("content-disposition"))), key


def test_an_applied_edit_refuses_the_baseline_and_the_week_fill_like_now(host: Any) -> None:
    """지금 `_save_context` 처럼 기준선 · 「이번 주 값 넣기」 를 거절한다 — 그 편집은 이 탭에만
    있다. 글은 지금 함수의 글 그대로다."""
    # 지금 함수의 글은 두 조각 글자로 이어 쓴다 — 그 두 조각을 이은 것이 새 서버 글이다.
    source = inspect.getsource(required_shortening_panel._save_context)
    head = "저장하지 않은 시나리오 편집이 있어 기준선을 저장하지 않습니다 — 사이드바에서 "
    tail = "시나리오를 저장하거나 편집을 되돌린 뒤 다시 누르세요."
    assert f'"{head}"' in source and f'"{tail}"' in source
    assert head + tail == shortening_view.UNSAVED_SCENARIO_REFUSAL
    revision = _revision(host)
    draft = _draft(host, revision)
    query = f"source=draft:{draft}"
    blocks = _blocks(host, query)
    assert blocks["required_shortening/save"]["refusal"] == shortening_view.UNSAVED_SCENARIO_REFUSAL
    token = blocks["required_shortening/save"]["token"]
    response = http(
        host,
        "POST",
        f"/api/v1/shortening/baselines?{DAY}&{query}",
        headers={"content-type": "application/json", "x-capa-tab": TAB},
        body=json.dumps({"name": "기준선 X", "token": token}).encode("utf-8"),
    )
    body = json.loads(response.body)
    # 업무 거절은 200 답의 거절(가정 묶음 A10) — 결과 알림 FL-03 이 그 글이다.
    assert response.status == 200 and body["data"]["result"] == "refused", body
    assert body["alerts"][0]["full"] == shortening_view.UNSAVED_SCENARIO_REFUSAL
    fill = blocks["required_shortening/cumulative"]["fill"]
    assert fill["locked"] is True and fill["token"] is None
    assert fill["help"].endswith(shortening_view.UNSAVED_SCENARIO_REFUSAL)
    # 저장된 리비전으로 물으면 거절이 없다.
    assert (
        _blocks(host, f"source=revision:{revision}")["required_shortening/save"]["refusal"] is None
    )


def test_an_unsaved_equipment_edit_of_the_download_tab_marks_the_report_first(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """설비 편집본은 사람 · 탭마다라 내려받기가 질의 `tab` 으로 실은 탭을 본다(머리 없는
    `<a download>`). 표지 차례는 지금처럼 설비 → 시나리오."""
    from capa_simulation.api import equipment_scenario_tools, space_draft

    seen: list[tuple[str, str]] = []

    def unsaved() -> int:
        seen.append(space_draft.who())
        return 1

    monkeypatch.setattr(equipment_scenario_tools, "unsaved_edits", unsaved)
    revision = _revision(host)
    baseline_id = _baseline(host, revision)
    draft = _draft(host, revision)
    query = f"source=draft:{draft}&compare={baseline_id}"
    seen.clear()
    _name, strings = _report(host, f"{query}&tab={TAB}", tab=None)
    assert seen and set(seen) == {("", TAB)}, seen
    marks = f"{UNSAVED_EQUIPMENT_MARK} · {UNSAVED_SCENARIO_MARK}"
    assert marks in strings
    # 질의 탭이 칸에 들면 편집본도 그 탭 것만 읽는다(머리와 같은 엄격함) — 남의 탭 표지면 없다.
    response = _get(
        host, f"{VIEW}/files/{shortening_view.REPORT_XLSX}?{DAY}&{query}&tab=other01", tab=None
    )
    assert response.status == 404
    # 탭 머리가 있으면 머리가 이긴다(질의 표지는 머리 없는 내려받기만).
    seen.clear()
    _report(host, f"{query}&tab=other01", tab=TAB)
    assert set(seen) == {("", TAB)}, seen
