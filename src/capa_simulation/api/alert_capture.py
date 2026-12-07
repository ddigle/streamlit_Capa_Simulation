# Purpose: 지금 알림 함수가 낸 표지를 그리지 않고 요청 스레드에서 받아 모은다.

"""알림 표지 받아 모으기 — 새 서버가 지금 알림 함수를 그대로 부른다.

지금 화면 조각(`render_capacity_assumption_notice` · `alert_capacity_exclusions` · …)은 표지를 지어
`alerts.emit` 으로 그린다. 새 서버에는 Streamlit 회차가 없으므로 그 몸을 한 벌 더 짓는 대신(Static
Capa 선례) 함수를 그대로 부르고 표지만 받는다 — 글 · 지문 · 표가 지금 앱과 같은 함수에서 나온다.

- `captured(page, href)` 안에서만 `alerts.emit` · `alerts.current_page` 를 바꿔 끼운다. 바꿔 낀
  함수는 안으로 들어온 스레드의 부름만 받고 다른 스레드는 원래 함수로 보낸다. 들고 나는 일은
  잠금 하나로 줄을 세운다(알림 짓기는 ms 단위다).
- `current_page` 는 이 화면 이름 · 주소를 돌려준다 — 지금 앱은 `app.py` 가 회차마다 세션에 적는
  값이다(`alerts.note_page`). 전문 첫머리(「산출 결과 › 대당 Capa — …」)가 이 값에서 나온다.
- 나간 뒤에는 늘 원래 함수로 되돌린다(시험이 그 사이 다른 대역을 끼웠어도 그 대역으로).
- 받은 표지마다 딸린 표(`tables`)의 공정 칸에 든 공정을 뽑아 `processes` 로 붙인다(개편 1차
  views-14 — Alarm 판 「공정」 거르기). 공정 칸이 없는 표지에는 붙이지 않는다. 지금 알림 함수 ·
  지금 앱 알림 칸은 그대로다(지문 알림 견줄 칸 밖).
"""

from __future__ import annotations

import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Final

_LOCK = threading.Lock()
# 딸린 표의 공정 칸 이름(지금 알림 표 `components/state_alerts.alert_table` 의 `PROCESS_COLUMN` 과
# 같은 글 — 표시명은 표의 `shown` 칸).
PROCESS_COLUMN: Final = "공정"


def note_processes(note: Mapping[str, Any]) -> list[dict[str, Any]]:
    """표지의 딸린 표들에 든 공정 — 공정 칸 값마다 `{"name": 원래 이름, "label": 표시명,
    "rows": 그 공정 줄 수}`, 처음 나온 차례. 앞부분만 실은 표는 실은 줄만 센다. 빈 값은 뺀다."""
    found: dict[str, dict[str, Any]] = {}
    for table in note.get("tables") or ():
        if not isinstance(table, Mapping):
            continue
        columns = list(table.get("columns") or ())
        if PROCESS_COLUMN not in columns:
            continue
        at = columns.index(PROCESS_COLUMN)
        shown = (table.get("shown") or {}).get(PROCESS_COLUMN) or {}
        for row in table.get("rows") or ():
            value = row[at] if at < len(row) else None
            if value is None or not str(value).strip():
                continue
            name = str(value)
            hit = found.setdefault(
                name, {"name": name, "label": str(shown.get(name, name)), "rows": 0}
            )
            hit["rows"] += 1
    return list(found.values())


@contextmanager
def captured(page: str, href: str) -> Iterator[list[dict[str, Any]]]:
    """이 안에서 낸 알림 표지(그리지 않음)를 목록으로 받는다. 화면 · 주소가 빈 표지에는 이 화면을
    단다."""
    from capa_simulation import alerts

    bucket: list[dict[str, Any]] = []
    owner = threading.get_ident()
    with _LOCK:
        original_emit = alerts.emit
        original_page = alerts.current_page

        def emit(notes: Any, *, slot: Any = None, drain: bool = True) -> None:
            if threading.get_ident() != owner:
                original_emit(notes, slot=slot, drain=drain)
                return
            bucket.extend(dict(note) for note in notes)

        def current_page() -> tuple[str, str]:
            if threading.get_ident() != owner:
                return original_page()
            return page, href

        alerts.emit = emit  # type: ignore[assignment]
        alerts.current_page = current_page
        try:
            yield bucket
        finally:
            alerts.emit = original_emit  # type: ignore[assignment]
            alerts.current_page = original_page
    for note in bucket:
        if not note.get("page"):
            note["page"], note["href"] = page, href
        processes = note_processes(note)
        if processes:
            note["processes"] = processes
