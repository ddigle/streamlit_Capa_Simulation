# Purpose: 생산 계획 새 서버 창구 — 편집본 · 편집 표 · 적용 · 붙여넣기 · 가상 제품 · 저장 · 환산.

"""생산 계획 창구(`/api/v1` 아래 — 경로 목록은 `routes()`).

지금 화면 `app_pages/load_conversion.py` 와 사이드바 시나리오 팝업 「신규 리비전 저장」
(`components/scenario_status._render_revision_save`)이 부르는 저장소 · 서비스 함수를 그대로 부른다
(결정 1 — 지금 화면에 다시 잇지 않는다). 화면 파일은 부르지 않는다.

- **편집본**(`api.plan_workspace` → `api.scenario_edits`)은 탭마다 하나이고 기준 정보와 함께
  쓴다(지금 앱 `active_scenario` 한 칸). 계산 대상 질의 `source=draft:<ws>` 가 그 편집본이다 —
  다른 계산 화면(HOME · 산출 결과 …)도 같은 번호로 저장 전 편집본을 계산한다(`calc_entry`).
- **편집 표**는 바닥 창구(`api.grid_drafts`)의 편집본 꾸러미(`BOOK`)에 PKG PLAN · 수율 양식을
  올린다 — 칸 고침 · 되돌리기 · 다시 실행은 바닥 창구(`/grid-drafts/{id}/ops` · `undo` · `redo`)
  그대로이고, **적용 · 편집 취소 · 붙여넣기**만 여기서 한다(편집본 표를 바꾸므로). 양식 열쇠에 양식
  내용 지문이 들어 있어, 적용이 그 표 내용을 바꾸지 않았으면 같은 초안이 남고 바꿨으면 새 초안이
  된다(지금 `_grid_survivors` · `mark_own_change` 와 같은 결과).
- **쓰기 대조**: 화면은 본 편집본 판(`expected_epoch`)과 편집 표 판(`expected_rev`)을 싣는다.
  다르면 409 — 지금 `_still_drawn` 이 낡은 누름을 버리는 자리.
- **등급**: 편집 · 적용은 등급을 보지 않는다(열람도 내 화면에서 계산해 봄 — 11-18 결정). 리비전
  저장은 서버가 실제 등급(`scenario.revision_save` — 실무자부터)을 본다. 저장소 감사 벽이 뒤에 한
  번 더 선다.
- **알림 글**은 서버가 짓는다(결정 4) — 화면 파일의 글을 `production_plan_view` 에 한 벌 두고 시험이
  묶는다.

처리기는 저장소 · 계산 일을 스레드 풀 일꾼 하나에서 처음부터 끝까지 돌린다(`app.py` 머리말).
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import plan_workspace as pw
from capa_simulation.api import production_plan_view as view
from capa_simulation.api import scenario_edits, scenario_save
from capa_simulation.api.drafts import DraftKey
from capa_simulation.api.write_gate import grade_refusal, idempotent, once_per_body
from capa_simulation.korea_time import kst_clock

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource
    from capa_simulation.api.grid_drafts import GridDraft

TABLE_PATHS: Final[Mapping[str, str]] = {"pkg": view.PLAN_TABLE, "yield": view.YIELD_TABLE}
BODY_LIMIT: Final = 4_000_000
# 「신규 리비전 저장」 본문 상한 — 이름 · 메모 · 버림 확인 · 판 · 기간 · 포함 · 기준 칸뿐이라
# 붙여넣기 표(`BODY_LIMIT`)만큼 받지 않는다. 같은 본문 거름(`once_per_body`)이 이 상한까지만 지문을
# 떠, 작업공간이 없는 주소로 큰 본문을 보내도 요청마다 큰 JSON 을 풀지 않는다(사이드바 저장 16KB 와
# 같은 결).
REVISION_BODY_LIMIT: Final = 64 * 1024
# 붙여넣기 · 적용 · 등록 성공 알림 아이콘(화면 파일 `APPLIED_ICON`).
APPLIED_ICON: Final = "published_with_changes"
PASTE_EMPTY_TEXT: Final = "적용할 표를 Excel에서 복사해 붙여넣으세요."
PLAN_PASTE_DONE: Final = (
    "붙여넣기 표를 PKG PLAN 탭에 올렸습니다. "
    "확인 후 「변경사항 적용」을 눌러야 전역 계획값에 반영됩니다."
)
STALE_TEXT: Final = "다른 곳에서 이 편집본이 바뀌었습니다 — 표를 다시 받은 뒤 누르세요."
# 쓰기 본문에 본 편집본 판이 없을 때(화면은 늘 싣는다 — 직접 부른 요청 몫).
EPOCH_MISSING_TEXT: Final = (
    "본 편집본 판(expected_epoch)이 없어 쓰지 않았습니다 — 화면을 다시 여세요."
)


class PlanError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# 업무 규칙 거절 — HTTP 오류가 아니라 200 응답의 `refusal` 칸이다(`screens-edit.md` 3 ⑧ 「업무 규칙
# 거부 글」 — 지금 화면도 그 자리 알림 · 알림창 글일 뿐 화면 오류가 아니다). 낡은 판 · 겹침 · 등급은
# 4xx 그대로다.
REFUSALS: Final = frozenset(
    {
        "bad_cells",
        "refused",
        "empty_paste",
        "paste_refused",
        "pending",
        "verdict",
        "seen_missing",
    }
)


def _refusable(item: pw.PlanWorkspace, work: Any) -> dict[str, Any]:
    """`work()` 를 돌리고, 업무 규칙 거절이면 그 글을 `refusal` 칸에 실은 200 답으로 바꾼다."""
    try:
        result: dict[str, Any] = work()
    except PlanError as error:
        if error.code not in REFUSALS:
            raise
        return {"refusal": {"code": error.code, "text": error.message}, "ws": _summary(item)}
    return result


# --------------------------------------------------------------------------- 공통
def _who() -> tuple[str, str]:
    from capa_simulation.api.grid_drafts import _who as who

    return who()


def _database() -> str:
    from capa_simulation.api.app import database

    return database()


def _reply(data: Any, *, status: int = 200, versions: dict[str, Any] | None = None) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data, status=status, versions=versions)


def _refuse(status: int, code: str, message: str) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(status, code, message)


def _guarded(error: Exception) -> JSONResponse:
    from capa_simulation.api.calc_entry import SourceError
    from capa_simulation.api.grid_drafts import GridDraftError

    if isinstance(error, (PlanError, pw.WorkspaceError, SourceError, GridDraftError)):
        return _refuse(error.status, error.code, error.message)
    raise error


async def _body(request: Request, limit: int = BODY_LIMIT) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > limit:
        raise PlanError(413, "too_large", "보낸 글이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise PlanError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise PlanError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _open_base(source_text: str | None) -> CalcSource:
    from capa_simulation.api import calc_entry

    ref = calc_entry.parse_source(source_text)
    if ref.kind == "draft":
        # 편집본 번호로 열면 그 편집본의 바탕 리비전이다(같은 탭이면 같은 편집본이 다시 열린다 —
        # 남의 번호 · 다른 탭의 번호는 404).
        return scenario_edits.resolve(str(ref.ident)).base
    return calc_entry.open_source(_database(), ref)


@dataclass(frozen=True)
class Target:
    """한 요청의 계산 대상 — 편집본(있으면)과 그 바탕 · 내용 · 붙여넣기 대기."""

    base: CalcSource
    active: Mapping[str, Any]
    item: pw.PlanWorkspace | None

    @property
    def unsaved(self) -> bool:
        return self.item is not None and self.item.unsaved

    @property
    def staged(self) -> pd.DataFrame | None:
        return None if self.item is None else self.item.staged


def _target(source_text: str | None) -> Target:
    """질의 `source` — `draft:<ws>` 면 그 편집본, 아니면 저장된 리비전(빈 값 = 최신 공식버전)."""
    if source_text and source_text.startswith("draft:"):
        user, tab = _who()
        item = pw.BOOK.get(source_text.removeprefix("draft:"), user, tab)
        return Target(item.base, item.active, item)
    base = _open_base(source_text)
    return Target(base, base.active, None)


def _selected(base: CalcSource, start: str | None, end: str | None) -> tuple[int, int]:
    from capa_simulation.api import calc_entry

    return calc_entry.selected_period(base, start, end)


def _period(base: CalcSource, start: str | None, end: str | None) -> tuple[int, int]:
    """고른 조회기간 → 편집 기간(고른 기간 ∩ PKG PLAN 범위). 겹치지 않으면 409(그 글)."""
    try:
        return view.effective_period(base, _selected(base, start, end))
    except ValueError as error:
        raise PlanError(409, "no_plan_months", str(error)) from error


def _meta(target: Target, selected: tuple[int, int]) -> dict[str, Any]:
    from capa_simulation.api.app import served_meta

    return {
        **served_meta(),
        "period": list(selected),
        "revision": target.base.revision_id,
        "source": "" if target.item is None else f"draft:{target.item.ws_id}",
    }


def _versions(target: Target) -> dict[str, Any]:
    return {
        "content_token": str(target.active["content_token"]),
        "revision_id": target.base.revision_id,
        "scenario_id": target.base.scenario_id,
        "epoch": None if target.item is None else target.item.epoch,
    }


def _choice(query: Mapping[str, str]) -> view.ConversionChoice:
    from capa_simulation.services.load_calculator import MONTHLY_AGGREGATIONS

    basis = query.get("basis") or "PKG"
    if basis not in view.DEMAND_BASES:
        raise PlanError(422, "bad_basis", "소요기준이 아닙니다(PKG · Chip · Wafer · Density).")
    aggregation = query.get("aggregation") or "total"
    if aggregation not in MONTHLY_AGGREGATIONS:
        raise PlanError(422, "bad_aggregation", "집계 기준이 아닙니다.")
    return view.ConversionChoice(
        basis=basis,
        aggregation=aggregation,
        detail=query.get("detail") == "1",
        edp=query.get("edp") == "1",
    )


def _mode(query: Mapping[str, str]) -> str:
    from capa_simulation.api.figures import parse_mode

    mode = parse_mode(query.get("theme"))
    return mode or "light"


# --------------------------------------------------------------------------- 화면 값 묶음
def _conversion_view(query: Mapping[str, str]) -> tuple[dict[str, Any], Target]:
    from capa_simulation.api.figures import build_in_mode

    target = _target(_text(query.get("source")))
    selected = _selected(target.base, query.get("from"), query.get("to"))
    choice = _choice(query)
    mode = _mode(query)
    try:
        period = view.effective_period(target.base, selected)
        done = view.conversion(target.base, target.active, period, choice, unsaved=target.unsaved)
    except ValueError as error:
        from capa_simulation.page_bootstrap import bootstrap_error_message

        blocks = view.conversion_blocks(
            target.base,
            target.active,
            selected,
            None,
            mode=mode,
            error=bootstrap_error_message(error),
        )
        return {"blocks": blocks, "meta": _meta(target, selected)}, target
    # 수율 표 멈춤은 지금 화면 앞머리가 탭과 상관없이 세워 보는 몫 — 환산 탭 알림에도 선다.
    yield_error = view.yield_tables(target.base, target.active, period)[3]
    blocks = build_in_mode(
        mode,  # type: ignore[arg-type]
        lambda: view.conversion_blocks(
            target.base, target.active, selected, done, mode=mode, yield_error=yield_error
        ),
    )
    return {"blocks": blocks, "meta": _meta(target, selected)}, target


def _no_revision_view(query: Mapping[str, str]) -> dict[str, Any]:
    """공식버전이 없어 계산 대상(빈 값 = 최신 공식버전)을 못 연 회차 — 거절이 아니라 그 장면
    덩이(`view.no_revision_blocks` — 지금 화면 머리 문맥 멈춤과 같은 꼴, 결정 9)."""
    from capa_simulation.api import calc_entry
    from capa_simulation.api.app import served_meta

    selected = calc_entry.default_period(query.get("from"), query.get("to"))
    meta = {**served_meta(), "period": list(selected), "revision": None, "source": ""}
    return {"blocks": view.no_revision_blocks(selected), "meta": meta}


def conversion_route(request: Request) -> JSONResponse:
    """GET /views/load-conversion — 환산 탭 덩이(제목 · 조건 · 카드 · 월 표 그림 쌍 · ST-05).
    공식버전이 없으면 200 과 함께 「불러온 리비전 없음」 장면 덩이(제목 · 조건 · 회색 줄 ·
    SC-01)."""
    from capa_simulation.api import calc_entry

    try:
        data, target = _conversion_view(request.query_params)
    except calc_entry.NoRevision:
        return _reply(_no_revision_view(request.query_params))
    except Exception as error:  # noqa: BLE001 — 거절 꼴만 걸러 내고 나머지는 다시 올린다
        return _guarded(error)
    return _reply(data, versions=_versions(target))


def edit_view_route(request: Request) -> JSONResponse:
    """GET /views/load-conversion/edit — PKG PLAN · 수율 탭 덩이(그리드 본문 · 탭 알림)."""
    query = request.query_params
    try:
        target = _target(_text(query.get("source")))
        selected = _selected(target.base, query.get("from"), query.get("to"))
        period = _period(target.base, query.get("from"), query.get("to"))
        tables = view.plan_tables(target.base, target.active, period, staged=target.staged)
        blocks = view.grid_blocks(target.base, target.active, tables)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply({"blocks": blocks, "meta": _meta(target, selected)}, versions=_versions(target))


def files_view_route(request: Request) -> JSONResponse:
    """GET /views/load-conversion/files — 내려받기 덩이(환산 CSV — 지문 대조 몫)."""
    query = request.query_params
    try:
        target = _target(_text(query.get("source")))
        selected = _selected(target.base, query.get("from"), query.get("to"))
        period = _period(target.base, query.get("from"), query.get("to"))
        done = view.conversion(
            target.base, target.active, period, _choice(query), unsaved=target.unsaved
        )
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply({"blocks": view.files_blocks(done), "meta": _meta(target, selected)})


def _csv(name: str, body: bytes) -> Response:
    from urllib.parse import quote

    return Response(
        body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


def conversion_csv_route(request: Request) -> Response:
    """GET /views/load-conversion/conversion.csv — 환산 표 CSV(지금 「CSV 다운로드」 바이트)."""
    query = request.query_params
    try:
        target = _target(_text(query.get("source")))
        period = _period(target.base, query.get("from"), query.get("to"))
        done = view.conversion(
            target.base, target.active, period, _choice(query), unsaved=target.unsaved
        )
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _csv(done.csv_name, done.csv)


def excluded_csv_route(request: Request) -> Response:
    """GET /views/load-conversion/excluded-plans.csv — 제외한 계획 전체."""
    from capa_simulation.services.excel_csv import excel_csv_bytes

    query = request.query_params
    try:
        target = _target(_text(query.get("source")))
        period = _period(target.base, query.get("from"), query.get("to"))
        done = view.conversion(
            target.base, target.active, period, _choice(query), unsaved=target.unsaved
        )
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _csv(done.excluded_name, excel_csv_bytes(done.excluded))


def locked_csv_route(request: Request) -> Response:
    """GET /views/load-conversion/locked-yield.csv — 편집 불가 수율 행 전체."""
    query = request.query_params
    try:
        target = _target(_text(query.get("source")))
        period = _period(target.base, query.get("from"), query.get("to"))
        tables = view.plan_tables(target.base, target.active, period, staged=target.staged)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _csv(view.LOCKED_YIELD_FILE_NAME, view.locked_yield_csv(tables.locked))


# --------------------------------------------------------------------------- 편집본
def _open_workspace(source_text: str | None) -> pw.PlanWorkspace:
    return scenario_edits.open_for(_open_base(source_text))


def _workspace(request: Request) -> pw.PlanWorkspace:
    user, tab = _who()
    return pw.BOOK.get(str(request.path_params["ws"]), user, tab)


def _table(request: Request) -> str:
    table = TABLE_PATHS.get(str(request.path_params["table"]))
    if table is None:
        raise PlanError(404, "bad_table", "편집 표 이름이 아닙니다(pkg · yield).")
    return table


def _check_epoch(item: pw.PlanWorkspace, body: Mapping[str, Any]) -> None:
    """「나중 저장 거절」(R4) — 쓰기는 화면이 본 편집본 판을 늘 싣는다. 빠지면 대조를 건너뛰지 않고
    거절한다(직접 부른 요청 · 다른 화면이 같은 창구를 쓸 때도 대조가 선다). 판을 싣지 않는 사이드바
    팝업 저장만 이 대조 없이 「불러올 때 본 최신」 으로 거른다(`revision_save_sync`)."""
    expected = body.get("expected_epoch")
    if isinstance(expected, bool) or not isinstance(expected, int):
        raise PlanError(422, "epoch_missing", EPOCH_MISSING_TEXT)
    if expected != item.epoch:
        raise PlanError(409, "stale_ws", STALE_TEXT)


def _pending_counts(item: pw.PlanWorkspace) -> dict[str, int]:
    """그 편집본 표마다 적용 전 칸 수(바닥 꾸러미에서 지금 그 표 초안)."""
    from capa_simulation.services.edit_grid import change_counts

    counts: dict[str, int] = {}
    for table in (view.PLAN_TABLE, view.YIELD_TABLE):
        grid = _GRID_SLOTS.get((item.ws_id, table))
        counts[table] = int(change_counts(grid.draft)[0]) if grid is not None else 0
    return counts


def pending_counts(item: pw.PlanWorkspace) -> dict[str, int]:
    """그 편집본 표마다 적용 전 칸 수 — 바깥 틀 변경 목록(`shell_changes`)이 읽는 공개 이름."""
    return _pending_counts(item)


def _slot(table: str) -> str:
    return f"plan:{table}"


# 편집본 · 표 → 지금 열린 바닥 편집본(바닥 꾸러미는 사람 · 탭 · 칸 하나라 편집본 번호로 따로 쥔다).
_GRID_SLOTS: dict[tuple[str, str], GridDraft] = {}


def _drop_grid(item: pw.PlanWorkspace, table: str) -> None:
    """그 표의 바닥 편집본을 버린다(양식이 바뀐 쓰기 뒤 — 다음 열기가 새로 짓는다)."""
    from capa_simulation.api import grid_drafts as gd

    known = _GRID_SLOTS.pop((item.ws_id, table), None)
    if known is not None:
        gd.BOOK.close(known.handle.draft_id, item.key.user)


def _tables(item: pw.PlanWorkspace, period: tuple[int, int]) -> view.PlanTables:
    """그 편집본 · 편집 기간의 양식. 붙여넣기 대기 표는 올린 기간에만 산다 — 기간이 바뀌면 행 · 달
    구성이 맞지 않아 버린다(지금 `reset_editors_on_source_change` 가 원본 토큰이 바뀐 회차에
    `PLAN_STAGED_KEY` 를 비우는 것과 같다)."""
    if item.staged is not None and item.staged_period != period:
        item.staged = None
        item.staged_period = None
        _drop_grid(item, view.PLAN_TABLE)
    return view.plan_tables(item.base, item.active, period, staged=item.staged)


def clear() -> None:
    """시험 · 다시 세움 — 편집본과 표 칸을 모두 비운다."""
    _GRID_SLOTS.clear()
    pw.BOOK.clear()


def _forget_grids(item: pw.PlanWorkspace) -> None:
    """편집본을 버릴 때(저장 · 버리기 · 다른 리비전) 그 편집본의 두 표 바닥 편집본도 닫는다."""
    for table in (view.PLAN_TABLE, view.YIELD_TABLE):
        _drop_grid(item, table)


if not any(getattr(hook, "__module__", "") == __name__ for hook in scenario_edits.FORGET_HOOKS):
    scenario_edits.FORGET_HOOKS.append(_forget_grids)


def _other_apply_note(item: pw.PlanWorkspace, period: tuple[int, int]) -> dict[str, Any] | None:
    """다른 화면(기준 정보)의 적용이 편집본을 바꾼 뒤 처음 표를 여는 때 — 지금 `_grid_survivors`:
    붙여넣기 대기는 버리고, 초안이 있는 표는 양식 내용이 같으면 남기고 다르면 버린 뒤 한 번
    알린다."""
    from capa_simulation import alerts
    from capa_simulation.components.scenario_edit_bar import OTHER_APPLY_DROPPED_NOTICE
    from capa_simulation.services.edit_grid import change_counts

    if not item.other_change(pw.SCREEN):
        return None
    staged = item.staged is not None
    item.staged = None
    item.staged_period = None
    tables = view.plan_tables(item.base, item.active, period, staged=None)
    dropped: list[str] = []
    for table in (view.PLAN_TABLE, view.YIELD_TABLE):
        grid = _GRID_SLOTS.get((item.ws_id, table))
        cells = int(change_counts(grid.draft)[0]) if grid is not None else 0
        if grid is None or not cells:
            continue
        template = tables.plan_template if table == view.PLAN_TABLE else tables.yield_template
        same = template is not None and view.template_digest(
            grid.template, ordered=False
        ) == view.template_digest(template, ordered=False)
        if same and not (staged and table == view.PLAN_TABLE):
            continue
        _drop_grid(item, table)
        dropped.append(f"{view.TABLE_TITLES[table]} {cells:,}칸")
    if staged:
        _drop_grid(item, view.PLAN_TABLE)
        dropped.append(pw.STAGED_NAME)
    if not dropped:
        return None
    text = OTHER_APPLY_DROPPED_NOTICE.format(tables=" · ".join(dropped))
    note = dict(
        alerts.event_note(
            alerts.FLASH_CODES["warning"], text=text, full=text, origin="plan_other_apply"
        )
    )
    note["flash"] = "warning"
    note["page"], note["href"] = view.TITLE, view.VIEW
    return note


def _summary(item: pw.PlanWorkspace) -> dict[str, Any]:
    counts = _pending_counts(item)
    return {
        **item.summary(),
        "pending": view.pending_names(counts, item.staged is not None),
        "pending_cells": counts,
    }


def workspace_route_sync(body: Mapping[str, Any]) -> dict[str, Any]:
    item = _open_workspace(_text(body.get("source")))
    return {**_summary(item), "texts": view.screen_texts()}


async def workspace_route(request: Request) -> JSONResponse:
    """POST /plan/workspaces {source?} — 그 리비전의 편집본을 열거나(있으면 그것) 짓는다."""
    try:
        body = await _body(request)
        data = await run_in_threadpool(workspace_route_sync, body)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def _grid_draft(item: pw.PlanWorkspace, table: str, tables: view.PlanTables) -> GridDraft:
    """그 표의 바닥 편집본 — 양식(내용 지문 · 기간)이 같으면 있던 초안 그대로, 다르면 새로."""
    from capa_simulation.api import grid_drafts as gd
    from capa_simulation.services.edit_grid import build_index

    template = tables.plan_template if table == view.PLAN_TABLE else tables.yield_template
    if template is None:
        raise PlanError(409, "yield_stopped", view.yield_stop_text(tables.yield_error))
    spec = view.grid_spec(table, template)
    digest = view.template_digest(template, ordered=False)
    period = (tables.start, tables.end)
    key = DraftKey(
        user=item.key.user,
        tab=item.key.tab,
        family="scenario",
        target=f"plan:{item.ws_id}:{table}:{period[0]}-{period[1]}:{digest}",
    )
    title = view.TABLE_TITLES[table]

    def build(handle: Any) -> GridDraft:
        return gd.GridDraft(
            handle=handle,
            source=gd.TableSource(table, title, None, spec.fmt, title),
            spec=spec,
            template=template,
            index=build_index(template, spec),
            revision_id=item.base.revision_id,
            period=period,
            content_token=item.content_token,
        )

    grid, made = gd.BOOK.open(key, _slot(table), build, time.time())
    if not made and view.template_digest(grid.template) != view.template_digest(template):
        # 줄 차례만 바뀐 양식(표시순서) — 초안 · 이력은 업무 키라 두고 양식 · 색인만 새 차례로.
        with grid.lock:
            grid.template = template
            grid.index = build_index(template, spec)
            grid.rev += 1
    _GRID_SLOTS[(item.ws_id, table)] = grid
    return grid


def _grid_state(item: pw.PlanWorkspace, table: str, tables: view.PlanTables) -> dict[str, Any]:
    from capa_simulation.api import grid_drafts as gd

    grid = _grid_draft(item, table, tables)
    with grid.lock:
        state = gd.state_payload(grid, with_shell=True)
    state["shell"]["keyCols"] = view.key_columns(grid.spec)
    # 적용 기록 · 적용 되돌리기 있음(grid-09 · grid-17 — 이 탭 편집본 안).
    state["shell"].update(gd.apply_shell(item.edit_id, table, item.epoch, grid))
    state["table"] = table
    # 양식 차례 지문 — 같은 편집본 번호에서 이 값이 바뀌면 화면이 껍데기를 갈아 끼운다.
    state["stamp"] = view.template_digest(grid.template)
    return state


def _tab_extras(item: pw.PlanWorkspace, table: str, tables: view.PlanTables) -> dict[str, Any]:
    """탭 알림 · 잘린 표 CSV 단추 — 수율 탭이 열린 때만 ST-06(지금 「숨은 자리는 세지 않는다」)."""
    if table != view.YIELD_TABLE:
        return {"alerts": [], "staged": item.staged is not None}
    scope = view.scope_of(item.base, item.active, (tables.start, tables.end))
    note, clipped = view.locked_yield_note(tables.locked, scope=scope)
    extras: dict[str, Any] = {"alerts": [note]}
    if clipped:
        extras["locked_csv"] = {"label": view.LOCKED_YIELD_CSV_LABEL}
    return extras


def grid_open_sync(item: pw.PlanWorkspace, table: str, body: Mapping[str, Any]) -> dict[str, Any]:
    with item.lock:
        period = _period(item.base, _text(body.get("from")), _text(body.get("to")))
        dropped = _other_apply_note(item, period)
        tables = _tables(item, period)
        if table == view.YIELD_TABLE and tables.yield_template is None:
            # 수율 표를 세울 수 없는 원천 — 이 탭만 멈춘다(멈춤 글 · ST-20). PKG PLAN 은 그대로.
            text = view.yield_stop_text(tables.yield_error)
            stop = view.data_error_note(text, tab=view.YIELD_TAB_NAME)
            return {
                "stopped": text,
                "stopMark": view.error_place(text),
                "alerts": [stop] if dropped is None else [dropped, stop],
                "ws": _summary(item),
            }
        extras = _tab_extras(item, table, tables)
        if dropped is not None:
            extras["alerts"] = [dropped, *extras["alerts"]]
        return {
            "grid": _grid_state(item, table, tables),
            **extras,
            "period": list(period),
            "ws": _summary(item),
        }


async def grid_open_route(request: Request) -> JSONResponse:
    """POST /plan/workspaces/{ws}/grids/{pkg|yield} {from?, to?} — 그 표 편집본(껍데기 · 초안)."""
    try:
        item = _workspace(request)
        table = _table(request)
        body = await _body(request)
        data = await run_in_threadpool(grid_open_sync, item, table, body)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def _errors_notice(grid: GridDraft) -> str:
    """칸 오류 거절 — `plan_grid.error_notice` 와 같은 글(앞 다섯 곳 — 마크다운 막기는 화면이
    글을 글로 그리므로 뺀다)."""
    from capa_simulation.components.plan_grid import ERROR_PLACES, ERRORS_NOTICE
    from capa_simulation.services.edit_grid import change_counts, change_list

    errors = change_counts(grid.draft)[2]
    places = []
    for entry in change_list(grid.index, grid.draft):
        if entry.bad is None:
            continue
        row = grid.template.iloc[entry.row]
        parts = [str(row[column]) for column in grid.spec.key_columns]
        places.append(f"{' · '.join(parts)} · {entry.month}")
        if len(places) == ERROR_PLACES:
            break
    return ERRORS_NOTICE.format(n=f"{errors:,}", places=", ".join(places))


def _revision_tail(text: str) -> str:
    """`with_revision_save_tail` 와 같은 꼬리 — 등급은 서버가 본 실제 등급."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.scenario_edit_bar import REVISION_SAVE_TAIL

    body = text.rstrip()
    if not request_context.screen_allowed("scenario.revision_save"):
        return body
    return f"{body} {REVISION_SAVE_TAIL}"


def _notice(text: str, *, kind: str = "success", icon: str | None = APPLIED_ICON) -> dict[str, Any]:
    return {"text": text, "kind": kind, "icon": icon}


def _settled_grid(item: pw.PlanWorkspace, table: str, body: Mapping[str, Any]) -> GridDraft:
    from capa_simulation.api import grid_drafts as gd

    user = item.key.user
    draft_id = body.get("draft_id")
    if not isinstance(draft_id, str):
        raise PlanError(422, "no_draft", "편집 표 번호가 없습니다.")
    grid = gd.BOOK.get(draft_id, user)
    if grid.spec.table != table or not grid.handle.key.target.startswith(f"plan:{item.ws_id}:"):
        raise PlanError(409, "stale_grid", STALE_TEXT)
    return grid


def _apply_yield_table(
    item: pw.PlanWorkspace,
    tables: view.PlanTables,
    edited: pd.DataFrame,
    origin: str,
    note: str,
) -> str:
    """`_apply_yield` 와 같은 길 — 뺀 행을 되붙여 편집 기간을 갈아 끼운다. 알림 글을 돌려준다."""
    from capa_simulation.services.load_calculator import (
        restore_locked_yield_rows,
        yield_from_edit_table,
    )

    pw.month_updates(
        item,
        {view.YIELD_TABLE: restore_locked_yield_rows(yield_from_edit_table(edited), tables.locked)},
        tables.start,
        tables.end,
    )
    return _revision_tail(f"{view.YIELD_TAB_NAME} {origin} 활성 시나리오에 적용했습니다.{note}")


def apply_sync(item: pw.PlanWorkspace, table: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """「변경사항 적용」 — 지금 `_apply_plan_click` · `_apply_yield_click` 과 같은 차례."""
    from capa_simulation.api import grid_drafts as gd
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services.edit_grid import change_counts, merge_into_template
    from capa_simulation.services.load_calculator import (
        attach_plan_attributes,
        plan_from_edit_table,
    )
    from capa_simulation.services.month_columns import month_label

    with item.lock:
        _check_epoch(item, body)
        period = _period(item.base, _text(body.get("from")), _text(body.get("to")))
        tables = _tables(item, period)
        grid = _settled_grid(item, table, body)
        with grid.lock:
            if body.get("expected_rev") != grid.rev:
                raise PlanError(409, "stale", gd.STALE_NOTICE)
            cells = change_counts(grid.draft)[0]
            staged = table == view.PLAN_TABLE and item.staged is not None
            if not cells and not staged:
                # 고친 칸도 붙여넣기 대기도 없는 누름 — 아무것도 하지 않는다(알림도 없다).
                return {"noop": True, "ws": _summary(item)}
            if change_counts(grid.draft)[2]:
                raise PlanError(409, "bad_cells", _errors_notice(grid))
            merged = (
                merge_into_template(grid.template, grid.spec, grid.draft)
                if grid.draft is not None
                else grid.template
            )
            # 적용 되돌리기 · 적용 기록(grid-09 · grid-17) — 칸을 고쳐 「변경사항 적용」 한 길만
            # (붙여넣기 대기 표가 낀 적용은 held_part). 앞 값은 적용 전 양식을 같은 길로 지은 표.
            applied = gd.applied_cells(grid) if not staged else []
            before = grid.template
        try:
            restore: dict[str, Any] | None = None
            if applied and table == view.PLAN_TABLE:
                restore = {
                    view.PLAN_TABLE: attach_plan_attributes(
                        plan_from_edit_table(before), tables.plan_rows
                    )
                }
            elif applied:
                from capa_simulation.services.load_calculator import (
                    restore_locked_yield_rows,
                    yield_from_edit_table,
                )

                restore = {
                    view.YIELD_TABLE: restore_locked_yield_rows(
                        yield_from_edit_table(before), tables.locked
                    )
                }
            if table == view.PLAN_TABLE:
                updated = attach_plan_attributes(plan_from_edit_table(merged), tables.plan_rows)
                pw.month_updates(item, {view.PLAN_TABLE: updated}, tables.start, tables.end)
                item.staged = None
                text = _revision_tail(
                    "PKG PLAN을 전역 계획값에 반영했습니다. "
                    f"{month_label(tables.start)}–{month_label(tables.end)} "
                    "구간의 환산·소요대수·확보율과 홈 대시보드가 이 계획으로 다시 계산됩니다."
                )
            else:
                assert tables.yield_template is not None
                text = _apply_yield_table(
                    item,
                    tables,
                    merged,
                    "편집값을",
                    view.removed_yield_note(tables.yield_template, merged),
                )
        except ValueError as error:
            raise PlanError(422, "refused", bootstrap_error_message(error)) from error
        if restore is not None:
            _record_apply(item, table, period, applied, (restore, tables.start, tables.end))
        return _after_change(item, table, period, _notice(text))


def _record_apply(
    item: pw.PlanWorkspace,
    table: str,
    period: tuple[int, int],
    cells: list[list[Any]],
    restore: tuple[dict[str, Any], int, int],
) -> None:
    """적용 한 번을 남긴다 — 적용 뒤 그 표의 새 편집 표(양식 지문이 바뀌어 새로 섬)를 먼저 세워 그
    번호 · 판과 편집본 판을 함께 적는다(그대로일 때만 되돌림)."""
    from capa_simulation.api import grid_drafts as gd

    tables = _tables(item, period)
    if table == view.YIELD_TABLE and tables.yield_template is None:
        return
    grid = _grid_draft(item, table, tables)
    record = gd.AppliedRecord(
        at=kst_clock(time.time(), "%H:%M"),
        cells=cells,
        restore=restore,
        epoch=item.epoch,
        draft_id=grid.handle.draft_id,
        rev=grid.rev,
    )
    gd.record_apply(item.edit_id, table, record)


def undo_apply_sync(item: pw.PlanWorkspace, table: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """적용 되돌리기(grid-09 apply-undo (가)) — 빈 이력에서 온 되돌리기. 그 표 마지막 적용 뒤
    편집본 · 편집 표가 그대로면 앞 값을 다시 적용(적용과 같은 차례 — pw.month_updates)하고 새
    편집 표 · 알림을 돌려준다. 아니면 「되돌릴 편집이 없습니다」."""
    from capa_simulation.api import grid_drafts as gd

    with item.lock:
        _check_epoch(item, body)
        period = _period(item.base, _text(body.get("from")), _text(body.get("to")))
        grid = _settled_grid(item, table, body)
        record = gd.undo_target(item.edit_id, table, item.epoch, grid)
        if record is None:
            raise PlanError(409, "nothing", gd.UNDO_EMPTY)
        restore, start, end = record.restore
        pw.month_updates(item, restore, start, end)
        gd.pop_apply(item.edit_id, table)
        title = view.PKG_PLAN_TAB_NAME if table == view.PLAN_TABLE else view.YIELD_TAB_NAME
        text = gd.APPLY_UNDONE.format(title=title, n=len(record.cells))
        return _after_change(item, table, period, _notice(text, kind="info", icon=None))


async def undo_apply_route(request: Request) -> JSONResponse:
    """POST …/grids/{pkg|yield}/undo-apply {draft_id, expected_epoch, from, to}."""
    try:
        item = _workspace(request)
        table = _table(request)
        body = await _body(request)
        data = await run_in_threadpool(_refusable, item, lambda: undo_apply_sync(item, table, body))
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def _after_change(
    item: pw.PlanWorkspace, table: str, period: tuple[int, int], notice: dict[str, Any]
) -> dict[str, Any]:
    """편집본이 바뀐 뒤 — 그 표의 새 편집본(양식이 같으면 같은 초안)과 꼬리."""
    tables = _tables(item, period)
    out: dict[str, Any] = {"notice": notice, "ws": _summary(item), "period": list(period)}
    if table == view.YIELD_TABLE and tables.yield_template is None:
        out["stopped"] = view.yield_stop_text(tables.yield_error)
        out["stopMark"] = view.error_place(out["stopped"])
        return out
    out["grid"] = _grid_state(item, table, tables)
    out.update(_tab_extras(item, table, tables))
    return out


async def apply_route(request: Request) -> JSONResponse:
    """POST …/grids/{pkg|yield}/apply {draft_id, expected_rev, expected_epoch, from, to}."""
    try:
        item = _workspace(request)
        table = _table(request)
        body = await _body(request)
        data = await run_in_threadpool(_refusable, item, lambda: apply_sync(item, table, body))
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def discard_sync(item: pw.PlanWorkspace, table: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """「편집 취소」 — 그 표 초안 · 이력(PKG PLAN 은 붙여넣기 대기도)을 버린다."""
    from capa_simulation.api import grid_drafts as gd

    with item.lock:
        _check_epoch(item, body)
        period = _period(item.base, _text(body.get("from")), _text(body.get("to")))
        grid = _settled_grid(item, table, body)
        if table == view.PLAN_TABLE and item.staged is not None:
            item.staged = None
            item.staged_period = None
            _drop_grid(item, table)
        else:
            gd.discard(grid)
        tables = _tables(item, period)
        return {
            "grid": _grid_state(item, table, tables),
            **_tab_extras(item, table, tables),
            "ws": _summary(item),
            "period": list(period),
        }


async def discard_route(request: Request) -> JSONResponse:
    """POST …/grids/{pkg|yield}/discard {draft_id, expected_epoch, from, to}."""
    try:
        item = _workspace(request)
        table = _table(request)
        body = await _body(request)
        data = await run_in_threadpool(discard_sync, item, table, body)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def paste_sync(item: pw.PlanWorkspace, table: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """「Excel 붙여넣기」 — PKG PLAN 은 대기 표로 올리고(적용 아님), 수율은 곧바로 적용한다."""
    from capa_simulation.api.react_words import react_words
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services.load_calculator import (
        PLAN_EDITOR_DIMENSIONS,
        YIELD_EDITOR_DIMENSIONS,
        plan_from_edit_table,
    )
    from capa_simulation.services.reference_csv import parse_reference_edit_clipboard

    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        raise PlanError(422, "empty_paste", PASTE_EMPTY_TEXT)
    with item.lock:
        _check_epoch(item, body)
        period = _period(item.base, _text(body.get("from")), _text(body.get("to")))
        tables = _tables(item, period)
        try:
            if table == view.PLAN_TABLE:
                imported = parse_reference_edit_clipboard(
                    text,
                    tables.plan_source,
                    list(PLAN_EDITOR_DIMENSIONS),
                    view.PKG_PLAN_TAB_NAME,
                )
                plan_from_edit_table(imported)
                item.staged = imported
                item.staged_period = period
                notice = _notice(PLAN_PASTE_DONE)
            else:
                if tables.yield_template is None:
                    raise PlanError(409, "yield_stopped", view.yield_stop_text(tables.yield_error))
                imported = parse_reference_edit_clipboard(
                    text, tables.yield_template, list(YIELD_EDITOR_DIMENSIONS), view.YIELD_TAB_NAME
                )
                notice = _notice(
                    _apply_yield_table(
                        item,
                        tables,
                        imported,
                        "붙여넣기 데이터를",
                        view.removed_yield_note(tables.yield_template, imported),
                    )
                )
        except ValueError as error:
            # 거부 글이 가리키는 단추 이름은 새 화면 이름이다(「CSV 양식 내려받기」 — N-7).
            refused = react_words(bootstrap_error_message(error))
            raise PlanError(422, "paste_refused", refused) from error
        # 붙여넣은 표가 그리드의 새 원본이다 — 앞 원본에 붙은 초안 · 이력은 버린다.
        _drop_grid(item, table)
        return _after_change(item, table, period, notice)


async def paste_route(request: Request) -> JSONResponse:
    """POST …/paste/{pkg|yield} {text, expected_epoch, from, to}."""
    try:
        item = _workspace(request)
        table = _table(request)
        body = await _body(request)
        data = await run_in_threadpool(_refusable, item, lambda: paste_sync(item, table, body))
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def template_csv_route(request: Request) -> Response:
    """GET …/paste/{pkg|yield}/template.csv — 붙여넣기 양식(지금 「CSV 양식 다운로드」)."""
    from capa_simulation.services.load_calculator import (
        PLAN_EDITOR_DIMENSIONS,
        YIELD_EDITOR_DIMENSIONS,
    )
    from capa_simulation.services.reference_csv import reference_edit_csv_bytes

    query = request.query_params
    try:
        item = _workspace(request)
        table = _table(request)
        with item.lock:
            period = _period(item.base, _text(query.get("from")), _text(query.get("to")))
            tables = _tables(item, period)
        if table == view.PLAN_TABLE:
            data = reference_edit_csv_bytes(tables.plan_source, list(PLAN_EDITOR_DIMENSIONS))
            name = f"RQ_PKG_PLAN_{period[0]}_{period[1]}.csv"
        else:
            if tables.yield_template is None:
                raise PlanError(409, "yield_stopped", view.yield_stop_text(tables.yield_error))
            data = reference_edit_csv_bytes(tables.yield_template, list(YIELD_EDITOR_DIMENSIONS))
            name = f"RQ_YLD_{period[0]}_{period[1]}.csv"
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _csv(name, data)


# --------------------------------------------------------------------------- 가상 제품
def _dropped(item: pw.PlanWorkspace, tables: view.PlanTables) -> dict[str, int]:
    """등록하면 버려질 편집 — 표마다 적용 전 칸 수 · 붙여넣기 대기의 바뀐 칸 수."""
    from capa_simulation.services.load_calculator import count_plan_value_changes

    counts = _pending_counts(item)
    dropped = {view.TABLE_TITLES[table]: cells for table, cells in counts.items() if cells}
    if item.staged is not None:
        pasted = count_plan_value_changes(tables.default_plan, item.staged)
        if pasted:
            dropped[pw.STAGED_NAME] = pasted
    return dropped


def _registered(item: pw.PlanWorkspace) -> dict[str, Any] | None:
    from capa_simulation.services.virtual_product import records_to_frame

    if not item.virtual:
        return None
    frame = records_to_frame(tuple(item.virtual))
    return {
        "columns": [str(column) for column in frame.columns],
        "rows": [[None if value != value else str(value) for value in row] for row in frame.values],
    }


def virtual_options_sync(item: pw.PlanWorkspace, query: Mapping[str, str]) -> dict[str, Any]:
    from capa_simulation.services.virtual_product import available_source_products

    with item.lock:
        period = _period(item.base, _text(query.get("from")), _text(query.get("to")))
        tables = _tables(item, period)
        candidates = available_source_products(item.active["tables"])
        dropped = _dropped(item, tables)
        options = [
            {"product": str(row["제품정보"]), "stack": str(row["Stack"])}
            for _, row in candidates.iterrows()
        ]
        return {
            "options": options,
            "labels": [f"{option['product']} · {option['stack']}" for option in options],
            "dropped": (
                f"적용 안 한 편집 {sum(dropped.values()):,}개 버림 · {' · '.join(dropped)}"
                if dropped
                else None
            ),
            "drop_help": view.VIRTUAL_DROP_HELP if dropped else None,
            "registered": _registered(item),
            "ws": _summary(item),
        }


def virtual_options_route(request: Request) -> JSONResponse:
    """GET …/virtual-product — 기준 제품 후보 · 버려질 편집 줄 · 이 편집본에서 등록한 목록."""
    try:
        item = _workspace(request)
        data = virtual_options_sync(item, request.query_params)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def virtual_register_sync(item: pw.PlanWorkspace, body: Mapping[str, Any]) -> dict[str, Any]:
    """「가상 제품 등록」 — 지금 `_virtual_product_dialog` 의 등록 몫과 같은 차례 · 같은 글."""
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services.korean_particle import with_object_particle
    from capa_simulation.services.virtual_product import (
        VirtualProductRecord,
        VirtualProductRequest,
        clone_product,
        cloned_plan_months,
    )

    with item.lock:
        _check_epoch(item, body)
        period = _period(item.base, _text(body.get("from")), _text(body.get("to")))
        tables = _tables(item, period)
        staged_paste = item.staged is not None
        dropped_edits = [
            view.TABLE_TITLES[table] for table, cells in _pending_counts(item).items() if cells
        ]
        try:
            request = VirtualProductRequest(
                source_product=str(body.get("source_product") or ""),
                source_stack=str(body.get("source_stack") or ""),
                product=str(body.get("product") or ""),
                stack=str(body.get("stack") or ""),
            )
            updates = clone_product(item.active["tables"], request)
        except ValueError as error:
            raise PlanError(422, "refused", bootstrap_error_message(error)) from error
        pw.table_updates(item, updates)
        item.virtual.append(VirtualProductRecord.from_request(request))
        item.staged = None
        item.staged_period = None
        # 복제는 계획 · 수율 두 표에 행을 더한다 — 두 그리드 초안과 붙여넣기 대기를 비운다.
        for table in (view.PLAN_TABLE, view.YIELD_TABLE):
            _drop_grid(item, table)
        months = cloned_plan_months(updates, request)
        shown = ", ".join(str(month) for month in months[:6]) + (
            f" 외 {len(months) - 6}개월" if len(months) > 6 else ""
        )
        hint = (
            " 아래 표에서 계획 수량을 입력하세요."
            if any(tables.start <= month <= tables.end for month in months)
            else (
                " 복제된 계획이 모두 조회기간 밖이라 지금 PKG PLAN 표에는 없습니다 — 조회기간을 "
                f"넓혀야 PKG PLAN 표에 나타납니다(복제된 계획 달: {shown or '없음'})."
            )
        )
        normalized = request.normalized()
        text = (
            f"가상 제품 {normalized.product} · {with_object_particle(normalized.stack)} "
            f"등록했습니다. 기준정보 {len(updates)}종을 복제했습니다."
            + hint
            + (
                " 적용하지 않았던 붙여넣기 표는 버렸습니다 — 다시 붙여넣으세요."
                if staged_paste
                else ""
            )
            + (
                f" 적용하지 않았던 {'·'.join(dropped_edits)} 표 편집도 버렸습니다."
                if dropped_edits
                else ""
            )
        )
        return _after_change(item, view.PLAN_TABLE, period, _notice(text))


async def virtual_register_route(request: Request) -> JSONResponse:
    """POST …/virtual-product {source_product, source_stack, product, stack, expected_epoch}."""
    try:
        item = _workspace(request)
        body = await _body(request)
        data = await run_in_threadpool(_refusable, item, lambda: virtual_register_sync(item, body))
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def uncounted_sync(item: pw.PlanWorkspace) -> dict[str, Any]:
    with item.lock:
        base, active = item.base, dict(item.active)
    note = view.uncounted_demand_note(base, active)
    return {"alerts": [] if note is None else [note]}


async def uncounted_route(request: Request) -> JSONResponse:
    """GET …/uncounted-demand — PKG PLAN 적용 뒤 소요대수에 들지 않은 수요(ST-04). 적용 응답을 먼저
    주고 화면이 따로 부른다(시나리오 전체 기간 계산 — 지금도 그리드를 그린 뒤 센다)."""
    try:
        item = _workspace(request)
        data = await run_in_threadpool(uncounted_sync, item)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


# --------------------------------------------------------------------------- 리비전 저장
def home_include(raw: Any) -> tuple[str, ...] | None:
    """본문 `include` — 그 탭의 HOME 판정 대상 포함 목록(결정 7 — 브라우저가 들고 `/views/home` 에
    include 로 싣는 값, 보이지 않는 공정도 든다). 없으면(null) 그 탭이 이 리비전에서 공정 필터를
    고치지 않은 것이라 불러온 프리셋 그대로다. 꼴이 다르면 422."""
    if raw is None:
        return None
    if not isinstance(raw, (list, tuple)) or not all(isinstance(name, str) for name in raw):
        raise PlanError(422, "bad_include", "HOME 공정 필터 꼴이 다릅니다.")
    return tuple(dict.fromkeys(name.strip() for name in raw if name.strip()))


def _preset(
    item: pw.PlanWorkspace,
    selected: tuple[int, int],
    tables: Mapping[str, Any],
    standard_target: Mapping[str, Any] | None = None,
    include: Sequence[str] | None = None,
) -> Any:
    """새 리비전 프리셋 — 불러온 리비전 프리셋 + 고른 조회기간 + 공정 필터. 공정 필터는 그 탭의 HOME
    포함 목록(`home_include` — 없으면 불러온 프리셋 값)을 저장할 `RQ_REQB` 공정으로 거른 것이다(지금
    `capture_scenario_preset` 이 세션 `PROCESS_SELECTION_KEY` 에 하는 거름 — 출처는 세션 칸 대신
    브라우저 값). 표준 목표 여섯 칸은 그 탭이 표준 목표 화면에서 푼 값(`scenario_save.
    standard_target_fields` — 없으면 불러온 프리셋 그대로), 판정 기준 칸은 새 앱에 화면 값이 없어
    불러온 프리셋 그대로다(가정)."""
    available = set(tables["RQ_REQB"]["공정"].astype("string").str.strip().dropna().tolist())
    preset = item.base.preset
    chosen = preset.included_processes if include is None else include
    return replace(
        preset,
        start_month=int(selected[0]),
        end_month=int(selected[1]),
        included_processes=tuple(
            dict.fromkeys(str(name) for name in chosen if str(name) in available)
        ),
        **dict(standard_target or {}),
    )


def revision_save_sync(
    item: pw.PlanWorkspace, body: Mapping[str, Any], *, screen_epoch: bool = True
) -> dict[str, Any]:
    """「신규 리비전 저장」 — 지금 `_render_revision_save` 의 저장 몫과 같은 판정 · 대조 · 글.

    대조는 둘이다. 편집본 판(`_check_epoch` — 생산 계획 화면은 늘 싣는다. 사이드바 팝업
    `scenario_save.save` 는 싣지 않아 `screen_epoch=False` 로 부르고, 실어 오면 대조한다)과 그
    편집본을 지을 때 실은 「불러올 때 본 최신」(`item.seen_latest` — 모르면 거절, 저장소가 쓰기
    잠금 안에서 지금 최신과 견준다). 편집본 잠금을 기다리는 사이 앞 요청이 그 편집본을 저장 ·
    버려 닫았으면 쓰지 않는다(겹친 둘째 요청 — 닫힌 편집본의 옛 내용을 다시 쓰지 않게)."""
    from capa_simulation.api import calc_entry
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.components.capacity_gate import revision_save_verdict
    from capa_simulation.components.scenario_management import virtual_product_save_notice
    from capa_simulation.components.scenario_status import (
        PENDING_SAVE_REFUSAL,
        revision_unchanged_notice,
    )
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import (
        get_scenario_repository,
        load_global_route_load_exceptions,
    )
    from capa_simulation.persistence.repository import (
        REVISION_CONFLICT_MESSAGE,
        REVISION_TABLES,
        RevisionUnchanged,
        ScenarioRevisionConflict,
    )
    from capa_simulation.services.korean_particle import object_particle
    from capa_simulation.services.scenario_virtual_products import (
        inherit_virtual_product_records,
        virtual_product_records,
    )

    refused = grade_refusal("scenario.revision_save")
    if refused is not None:
        raise PlanError(403, *refused)
    include = home_include(body.get("include"))
    with item.lock:
        if not scenario_edits.EDITS.live(item):
            raise pw.WorkspaceError(404, "ws_not_found", scenario_edits.NOT_FOUND_TEXT)
        if screen_epoch or body.get("expected_epoch") is not None:
            _check_epoch(item, body)
        # 편집본은 기준 정보와 함께 쓰는 한 벌이다 — 두 화면의 적용이 이미 같은 표 위에 차례로
        # 쌓였다(지금 앱 `active_scenario`). 적용 전 편집은 두 화면 표 초안을 함께 센다.
        pending = view.pending_names(_pending_counts(item), item.staged is not None)
        pending += scenario_save.reference_pending(item)
        if pending and body.get("discard_confirmed") is not True:
            raise PlanError(409, "pending", PENDING_SAVE_REFUSAL)
        if item.seen_latest is None:
            raise PlanError(409, "seen_missing", scenario_edits.SEEN_MISSING_TEXT)
        active = item.active
        selected = _selected(item.base, _text(body.get("from")), _text(body.get("to")))
        database = item.base.database
        try:
            verdict = revision_save_verdict(
                item.base.reference_version,
                active,  # type: ignore[arg-type]
                dict(item.base.reference_tables),
                route_exceptions=load_global_route_load_exceptions(database).declaration,
                labels=lambda: process_labels(database),
            )
        except BOOTSTRAP_ERRORS as error:
            raise PlanError(
                500,
                "save_failed",
                f"신규 리비전을 저장하지 못했습니다: {bootstrap_error_message(error)}",
            ) from error
        if not verdict.allowed:
            raise PlanError(409, "verdict", verdict.message or "")
        revision_tables = {
            name: active["tables"][name] for name in REVISION_TABLES if name in active["tables"]
        }
        repository = get_scenario_repository(database)
        parent = virtual_product_records(repository.list_virtual_products(item.base.revision_id))
        records = inherit_virtual_product_records(parent, tuple(item.virtual), revision_tables)
        rows = [
            {
                "product": record.product,
                "stack": record.stack,
                "source_product": record.source_product,
                "source_stack": record.source_stack,
            }
            for record in records
        ]
        name = str(body.get("name") or "")
        note_text = str(body.get("note") or "").strip() or None
        try:
            saved = repository.save_revision(
                item.base.scenario_id,
                revision_tables,
                _preset(item, selected, revision_tables, body.get("standard_target"), include),
                revision_name=name,
                parent_revision_id=item.base.revision_id,
                note=note_text,
                virtual_products=rows,
                skip_unchanged=True,
                expected_active_revision_id=item.seen_latest,
            )
        except ScenarioRevisionConflict as error:
            raise PlanError(409, "conflict", REVISION_CONFLICT_MESSAGE) from error
        except RevisionUnchanged as error:
            return {
                "saved": False,
                "notice": _notice(
                    revision_unchanged_notice(error.revision_no), kind="info", icon="info"
                ),
                "ws": _summary(item),
            }
        except BOOTSTRAP_ERRORS as error:
            raise PlanError(
                500,
                "save_failed",
                f"신규 리비전을 저장하지 못했습니다: {bootstrap_error_message(error)}",
            ) from error
        number = str(saved.revision.revision_no)
        text = (
            f"신규 리비전 r{number}{object_particle(number)} 저장했습니다."
            + virtual_product_save_notice(len(rows))
        )
        # 저장한 리비전을 올린다 — 이 탭의 편집본은 그 리비전 그대로의 새 편집본이 된다(지금
        # `activate_saved_revision` — 두 화면 그리드 초안 · 붙여넣기 대기도 함께 비워진다:
        # 편집본을 버리면 `FORGET_HOOKS` 가 그 초안을 닫는다).
        pw.BOOK.close(item.ws_id, item.user)
        # 그 편집본의 적용 기록 · 적용 되돌리기도 함께 걷는다(grid-17 — 리비전 저장 뒤 비움).
        from capa_simulation.api import grid_drafts as gd

        gd.forget_applied(item.edit_id)
        calc_entry.forget_rechecks()
        new_base = calc_entry.open_source(
            database, calc_entry.SourceRef("revision", saved.revision.revision_id)
        )
        fresh = pw.BOOK.open(item.user, item.tab, new_base, saved.revision.revision_id)
        # 탭은 저장한 리비전으로 선다 — 본 최신은 방금 쓴 리비전이다(지금
        # `activate_saved_revision`). 같은 누름을 다시 보낸 요청(옛 리비전)은 이 표지에 걸린다.
        scenario_edits.EDITS.note_loaded(
            item.user,
            item.tab,
            scenario_edits.LoadNote(
                saved.revision.revision_id,
                saved.scenario.scenario_id,
                saved.revision.revision_id,
            ),
        )
        warning = None
        if verdict.message:
            from capa_simulation.components.required_exclusion_notice import REQUIRED_TAB_GOTO

            # 소요대수에 들지 않은 수요의 「그 화면으로」 는 저장한 리비전을 고른 시나리오 관리 ›
            # 목록 관리 「점검」 칸이다 — 그 리비전은 경고 줄이 들고 간다(지금 scenario_status
            # `_render_revision_save`).
            warning = {
                "text": verdict.message,
                "kind": "warning",
                "icon": "warning",
                "goto": list(REQUIRED_TAB_GOTO) if verdict.exclusion else None,
                "target": [saved.scenario.scenario_id, saved.revision.revision_id]
                if verdict.exclusion
                else None,
            }
        return {
            "saved": True,
            "revision_id": saved.revision.revision_id,
            "revision_no": saved.revision.revision_no,
            "notice": _notice(text, icon="save_as"),
            "warning": warning,
            "ws": _summary(fresh),
        }


async def revision_save_route(request: Request) -> JSONResponse:
    """POST …/revision {name, note, discard_confirmed, expected_epoch, from, to}."""
    try:
        item = _workspace(request)
        body = await _body(request, REVISION_BODY_LIMIT)
        data = await run_in_threadpool(_refusable, item, lambda: revision_save_sync(item, body))
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def routes() -> list[Route]:
    """`/api/v1` 아래에 꽂는 경로 — `api_app()` 의 끝 `/{rest:path}` 보다 **앞에** 둔다."""
    base = "/plan/workspaces/{ws}"
    return [
        Route("/views/load-conversion", conversion_route, methods=["GET"]),
        Route("/views/load-conversion/edit", edit_view_route, methods=["GET"]),
        Route("/views/load-conversion/files", files_view_route, methods=["GET"]),
        Route("/views/load-conversion/conversion.csv", conversion_csv_route, methods=["GET"]),
        Route("/views/load-conversion/excluded-plans.csv", excluded_csv_route, methods=["GET"]),
        Route("/views/load-conversion/locked-yield.csv", locked_csv_route, methods=["GET"]),
        Route("/plan/workspaces", workspace_route, methods=["POST"]),
        Route(base + "/grids/{table}", grid_open_route, methods=["POST"]),
        Route(base + "/grids/{table}/apply", apply_route, methods=["POST"]),
        Route(base + "/grids/{table}/discard", discard_route, methods=["POST"]),
        Route(base + "/grids/{table}/undo-apply", undo_apply_route, methods=["POST"]),
        Route(base + "/paste/{table}", paste_route, methods=["POST"]),
        Route(base + "/paste/{table}/template.csv", template_csv_route, methods=["GET"]),
        Route(base + "/virtual-product", virtual_options_route, methods=["GET"]),
        Route(base + "/virtual-product", virtual_register_route, methods=["POST"]),
        Route(
            base + "/revision",
            once_per_body(idempotent(revision_save_route), limit=REVISION_BODY_LIMIT),
            methods=["POST"],
        ),
        Route(base + "/uncounted-demand", uncounted_route, methods=["GET"]),
    ]
