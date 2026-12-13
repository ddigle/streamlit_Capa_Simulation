# Purpose: Admin 「설정 판 이력」 — 공용 설정 다섯의 판을 한 표(설정 · 판 · 저장 시각 · 출처 · 바뀐
# 줄)로 모아 GET /admin/setting-history 로 낸다.

"""Admin 「설정 판 이력」(보드 답 D4-B 나 — 「이력」 창 = 작업 기록 + 설정 판 이력 모아 보기).

공용 설정 다섯(Proc Rename · 표시순서 관리 · 라인 그룹 · 부하 예외 · 부대공정)의 판을 새것 먼저 한
표에 싣는다. 화면은 줄을 누르면 그 설정의 편집 면으로 간다(`target` — 목록 줄 이름). 편집 면 곁의 판
이력 표(부하 예외 · 부대공정)는 그대로 둔다.

- **판이 남는 자리**: 부하 예외(`route_load_exception_version`) ·
  부대공정(`extra_process_version`)은 판 이력 표가 있다. 표시명 · 표시순서 · 라인 그룹은 지금 판
  하나만 남는다(저장마다 머리를 갈아 씀) — 그 셋은 한 줄씩이다.
- **바뀐 줄**: 앞 판과 견준 바뀐 줄 수(더함 + 뺌 — 같은 공정의 산식이 바뀌면 둘). 앞 판 내용을
  남기는 부하 예외만 센다. 첫 판은 그 판의 줄 수다. 앞 판을 남기지 않는 셋의 둘째 판부터와
  부대공정의 뒤 판(내용은 sha 로만 남아 견주려면 판 묶음을 풀어야 함)은 비운다 — 지어내지
  않는다(머리 풍선이 말한다).
- **출처**: 표시명 · 표시순서 · 라인 그룹은 프로필 머리 출처(앱이 적는 낱말 또는 저장한 사람이 적은
  변경 메모 — 지금 제목 줄 판 글과 같은 값), 부하 예외는 저장 자리, 부대공정은 판
  갈래(`kind_label`).
- 공정명 · 규칙 내용은 싣지 않는다(수만). 읽기만 — Admin 잠금(`read_gate`)을 지난다.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

VIEW: Final = "admin_area"
BLOCK: Final = f"{VIEW}/setting_history"
TITLE: Final = "설정 판 이력"
RENAME: Final = "Proc Rename"
ORDER: Final = "표시순서 관리"
GROUP: Final = "라인 그룹"
ROUTE: Final = "부하 예외"
EXTRA: Final = "부대공정"
SETTINGS: Final = (RENAME, ORDER, GROUP, ROUTE, EXTRA)
COLUMNS: Final = ("설정", "판", "저장 시각", "출처", "바뀐 줄")
CHANGED_HELP: Final = (
    "앞 판과 견준 바뀐 줄 수(더함 + 뺌) — 앞 판 내용을 남기는 부하 예외만 셉니다. "
    "첫 판은 그 판의 줄 수입니다. 지금 판만 남기는 Proc Rename · 표시순서 관리 · "
    "라인 그룹의 둘째 판부터와 부대공정의 뒤 판은 비웁니다."
)
TIME_FORMAT: Final = "%Y-%m-%d %H:%M"


@dataclass(frozen=True)
class VersionRow:
    """한 줄 — 설정(목록 줄 이름) · 판 글 · 저장 시각 · 출처 · 바뀐 줄(모르면 None)."""

    setting: str
    version: str
    at: datetime | None
    source: str
    changed: int | None


def profile_rows(setting: str, profile: Any, lines: int) -> list[VersionRow]:
    """지금 판 하나만 남는 프로필 — 저장한 적이 없으면(판 0) 줄이 없다. 첫 판의 바뀐 줄은 그 판의 줄
    수."""
    version = int(profile.version)
    if version <= 0:
        return []
    source = str(profile.source or "").strip()
    changed = lines if version == 1 else None
    return [VersionRow(setting, f"v{version}", profile.updated_at, source, changed)]


def route_rows(state: Any) -> list[VersionRow]:
    """부하 예외 판마다 — 바뀐 줄은 앞 판과 견준 (공정, 산식) 줄의 더함 + 뺌."""
    rows: list[VersionRow] = []
    before: set[tuple[str, str]] = set()
    for item in state.history:
        now = {(str(process), str(formula)) for process, formula in item.entries}
        rows.append(
            VersionRow(
                ROUTE,
                f"판 {int(item.seq)}",
                item.created_at,
                str(item.source_place or ""),
                len(now ^ before),
            )
        )
        before = now
    return rows


def extra_rows(state: Any) -> list[VersionRow]:
    """부대공정 판 이력 줄마다 — 판 번호(「끄기」 줄은 빈칸) · 갈래 · 첫 내용 판의 행 수."""
    rows: list[VersionRow] = []
    first = True
    for item in state.history:
        changed: int | None = None
        if item.version_no is not None and first:
            counts = json.loads(item.row_counts) if item.row_counts else {}
            changed = sum(int(value) for value in counts.values()) if counts else None
            first = False
        rows.append(
            VersionRow(
                EXTRA,
                "" if item.version_no is None else f"판 {int(item.version_no)}",
                item.created_at,
                str(item.kind_label),
                changed,
            )
        )
    return rows


def collect(database: str) -> list[VersionRow]:
    """다섯 설정의 판 — 새것 먼저(시각을 모르는 줄은 끝)."""
    from capa_simulation.persistence.cache import (
        get_scenario_repository,
        load_global_display_order,
        load_global_process_group,
        load_global_process_rename,
    )

    repository = get_scenario_repository(database)
    rename = load_global_process_rename(database)
    order = load_global_display_order(database)
    group = load_global_process_group(database)
    rows = [
        *profile_rows(RENAME, rename, len(rename.rules)),
        *profile_rows(ORDER, order, len(order.rules)),
        *profile_rows(GROUP, group, len(group.assignments)),
        *route_rows(repository.load_route_load_exceptions()),
        *extra_rows(repository.load_extra_process_state()),
    ]
    return sorted(rows, key=lambda row: (row.at is None, -(row.at.timestamp() if row.at else 0)))


def block(rows: Sequence[VersionRow]) -> dict[str, Any]:
    """표 덩이 — 줄 갈 곳(`targets` — 목록 줄 이름)과 설정 고름 글(`settings` — 줄이 있는 설정, 차례
    그대로)."""
    import pandas as pd

    from capa_simulation.api.admin_area import _table

    values = [
        [
            row.setting,
            row.version,
            "" if row.at is None else format(row.at, TIME_FORMAT),
            row.source,
            None if row.changed is None else f"{row.changed:,}줄",
        ]
        for row in rows
    ]
    frame = pd.DataFrame(values, columns=list(COLUMNS))
    table = _table(
        [(name, name) for name in COLUMNS],
        values,
        extra={"바뀐 줄": {"help": CHANGED_HELP}},
        frame=frame,
    )
    present = {row.setting for row in rows}
    return {
        "title": TITLE,
        "table": table,
        "targets": [row.setting for row in rows],
        "settings": [name for name in SETTINGS if name in present],
        "count": len(rows),
        "last": "" if not rows or rows[0].at is None else format(rows[0].at, TIME_FORMAT),
    }


def history_view(request: Request) -> JSONResponse:
    """GET /admin/setting-history — 다섯 설정의 판 한 표."""
    from capa_simulation.api import admin_area, calc_entry, read_gate
    from capa_simulation.api.app import database, envelope, refusal, served_meta

    del request
    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    try:
        rows = collect(database())
    except calc_entry.SourceError as error:
        return refusal(503, "no_database", str(error))
    return envelope({"blocks": {BLOCK: block(rows)}, "meta": served_meta()})


def routes() -> list[Route]:
    """`api/app.py` 가 꽂는 창구(`admin_diag.routes` 가 함께 꽂는다)."""
    return [Route("/admin/setting-history", history_view, methods=["GET"])]
