# Purpose: Space 현황 새 서버의 공용 공정 줄(B7)과 공정 필터가 지금 화면 규칙대로 서는지 지킨다.

"""Space 현황 「공정」 조건 줄(B7 — 지금 `render_process_filter(…, screen="Space")`).

- 줄 글은 지금 함수 그대로다(「전체 n공정」 · 첫 공정 · 「Mold 외 2개」 · 출처 「… 에서」 · 없는
  공정이면 빈 깔때기 아이콘). 선택지는 기준일 상태 표의 원본 공정소분류다.
- 질의 `process`(공용 공정 값)가 이 화면 선택지에 있으면 도면 행을 그 공정으로 거르고 도구 줄 요약
  맨 앞에 「공정 필터 n개 · 」 를 단다(지금 `_space_rows` · `_filter_mark`). 없으면 전체 — 필터 없는
  길은 지금과 같은 data 다(`test_web_space_editor` 의 견줌이 지킨다).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

from test_web_space_status import _api, _fresh, _get, fleet  # noqa: F401 — 시험 바탕을 같이 쓴다


def test_the_process_row_reads_all_processes_without_a_shared_value(fleet: Path) -> None:  # noqa: F811
    app = _api(fleet)
    view = _get(app, "/views/space-status")
    row = view["process"]
    options = row["options"]
    assert options and row["value"] == f"전체 {len(options)}공정"
    assert row["status"] is None and row["selected"] == [] and row["accent"] is False
    assert row["icon"] == "filter_alt" and row["picker"]["count"] == "선택 {n} / {total}"


def test_a_shared_process_filters_the_drawing_and_marks_the_summary(fleet: Path) -> None:  # noqa: F811
    app = _api(fleet)
    options = _get(app, "/views/space-status")["process"]["options"]
    first, second = options[0], options[1]
    query = f"process={quote(first)}&process={quote(second)}&origin={quote('HOME')}"
    row = _get(app, f"/views/space-status?{query}")["process"]
    assert row["selected"] == [first, second]
    assert row["value"] == f"{first} 외 1개"
    assert row["status"] == {"text": "HOME 에서"}
    assert row["help"] == f"{first} · {second}"
    fab = json.dumps(_get(app, f"/space/fab/view?{query}"), ensure_ascii=False)
    assert "공정 필터 2개 · 배치 " in fab
    plain = json.dumps(_get(app, "/space/fab/view"), ensure_ascii=False)
    assert "공정 필터" not in plain


def test_a_process_this_screen_lacks_keeps_everything_and_says_so(fleet: Path) -> None:  # noqa: F811
    app = _api(fleet)
    row = _get(app, f"/views/space-status?process={quote('DEMO 없는 공정')}")["process"]
    assert row["selected"] == [] and row["missing"] == ["DEMO 없는 공정"]
    assert row["icon"] == "filter_alt_off"
    assert row["value"] == f"전체 {len(row['options'])}공정"


def test_a_filtered_floor_edit_applies_only_the_moved_unit(fleet: Path) -> None:  # noqa: F811
    """공정 필터를 건 층 편집기는 거른 호기만 싣고, 같은 필터로 보낸 적용은 옮긴 호기 하나만
    편집본에 얹는다(지금 화면 — 같은 회차의 거른 행으로 편집기 · 적용을 함께 짓는다). 필터 없이 보낸
    적용은 편집기 epoch 가 달라 「다시 서는 사이」 로 거절한다."""
    from asgi_driver import http

    from capa_simulation.api import space_editor
    from capa_simulation.services.fab_layout import floor_param

    app = _api(fleet)
    located = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None).rows[
        "located"
    ]
    first = located.iloc[0]
    process = str(first["공정소분류"])
    floor = floor_param((str(first["동"]), str(first["층"])))
    query = f"process={quote(process)}"
    editor = _get(app, f"/space/floors/{floor}/editor?{query}")["editor"]["data"]
    everything = _get(app, f"/space/floors/{floor}/editor")["editor"]["data"]
    assert 0 < len(editor["items"]) <= len(everything["items"])
    unit = next(item for item in editor["items"] if item["placed"] and not item["group"])
    change = {key: unit[key] for key in ("id", "x", "y", "w", "h")}
    body = {
        "epoch": editor["epoch"],
        "cells": [],
        "changes": [change],
        "ghosts": [],
        "renames": [],
        "canvas": None,
        "marks": None,
        "groupLabels": [],
        "stack": None,
    }

    def apply(path: str) -> dict[str, Any]:
        answer = http(
            app,
            "POST",
            f"/api/v1{path}",
            body=json.dumps(body).encode(),
            headers={"content-type": "application/json"},
        )
        assert answer.status == 200
        result: dict[str, Any] = json.loads(answer.body)["data"]
        return result

    if editor["epoch"] != everything["epoch"]:
        assert apply(f"/space/floors/{floor}/apply")["accepted"] is False
    accepted = apply(f"/space/floors/{floor}/apply?{query}")
    assert accepted["accepted"] is True, accepted
    assert accepted["draft"]["changes"] == 1
