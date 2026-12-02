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
