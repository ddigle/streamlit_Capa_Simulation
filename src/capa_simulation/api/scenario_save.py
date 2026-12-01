# Purpose: 한 탭의 시나리오 편집본 둘(생산 계획 · 기준 정보)을 보고 · 버리고 · 한 리비전에 저장한다.

"""사이드바 시나리오 팝업의 편집본 창구(결정 7 · 9 — 지금 앱 `scenario_status` 팝업과 같은 동작).

지금 앱은 시나리오 편집본이 세션 칸 하나(`active_scenario`)라, 기준 정보 · 생산 계획에서 적용한
편집이 한 벌에 쌓이고 사이드바 시나리오 팝업의 「새 리비전 저장」 이 그 한 벌을 저장하며,
「불러오기」 는 저장하지 않은 편집이 있으면 「변경을 버리고 불러오기」 확인을 받아야 한다.

새 서버는 그 한 벌을 아직 두 책에 든다 — 생산 계획 편집본(`plan_workspace.BOOK` — 탭마다 하나)과
기준 정보 편집본(`scenario_edits.EDITS` — 탭 · 리비전마다 하나). 앱 전역 계산 원천을 편집본으로
옮기는 일(두 책을 하나로)은 설계 크기라 이 판에 없다. 그 전까지 이 모듈이 두 책을 한 번에 본다.

- **상태**(`GET /scenario-edits/state`): 그 탭의 저장하지 않은 편집 · 적용 전 편집 이름(지금
  `pending_edit_labels` 꼴 — 「PKG PLAN 3칸」 · 「기준 정보 · UPEH 2칸」)과 팝업 글.
- **버리기**(`POST /scenario-edits/discard`): 「변경을 버리고 불러오기」 를 체크한 불러오기가
  리비전을 바꾸기 전에 부른다. 두 책의 그 탭 편집본과 그 표 초안을 버린다.
- **저장**(`POST /scenario-edits/revision`): 그 리비전의 생산 계획 편집본(없으면 리비전 그대로
  연다)에 같은 탭 · 리비전의 기준 정보 편집본 표를 얹어 한 리비전으로 저장한다(`production_plan.
  revision_save_sync` — 판정 · 대조 · 글이 지금 `_render_revision_save` 와 같다). 두 편집본이 같은
  표를 함께 고쳤으면 어느 쪽도 조용히 버리지 않고 저장하지 않는다(`both_changed`).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import scenario_edits

if TYPE_CHECKING:
    from capa_simulation.api.calc_entry import CalcSource
    from capa_simulation.api.plan_workspace import PlanWorkspace
    from capa_simulation.api.scenario_edits import ScenarioEdit

BODY_LIMIT: Final = 16 * 1024
# 두 편집본이 같은 표를 함께 고친 때(생산 계획 가상 제품 등록이 기준 정보 표에 행을 더하고 그
# 표를 기준 정보 화면에서도 고침). 이 판은 두 책을 표 단위로만 합쳐 어느 쪽도 버리지 않고 저장하지
# 않는다 — 나갈 길은 편집을 버리고 다시 하는 것뿐이라 그 길을 말한다(두 책을 하나로 합치면 사라질
# 거절).
BOTH_CHANGED_TEXT: Final = (
    "생산 계획과 기준 정보가 같은 표({tables})를 함께 고쳐 이 판에서는 한 리비전에 싣지 "
    "못했습니다 — 「불러오기」 구획에서 「변경을 버리고 불러오기」 로 편집을 버린 뒤, 한 화면씩 "
    "고쳐 저장하세요."
)
REFERENCE_PAGE: Final = "기준 정보"


class SaveError(Exception):
    """창구가 그대로 상태 · 코드 · 글로 내는 거절."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 두 책 보기
def reference_edit(item: PlanWorkspace) -> ScenarioEdit | None:
    """생산 계획 편집본과 같은 사람 · 탭 · 리비전의 기준 정보 편집본(없으면 None)."""
    return scenario_edits.EDITS.find(
        user=item.key.user, tab=item.key.tab, revision_id=item.base.revision_id
    )


def _reference_counts(edit: ScenarioEdit) -> dict[str, int]:
    """기준 정보 편집 표마다 적용 전 칸 수(그 편집본에 걸린 표 초안)."""
    from capa_simulation.api import grid_drafts, reference_data
    from capa_simulation.services import edit_grid as eg

    counts: dict[str, int] = {}
    with reference_data._LINKS_LOCK:
        links = list(reference_data._LINKS.items())
    for draft_id, (edit_id, table, _effective, _selected) in links:
        if edit_id != edit.edit_id:
            continue
        try:
            item = grid_drafts.BOOK.get(draft_id, edit.user)
        except grid_drafts.GridDraftError:
            continue
        cells = int(eg.change_counts(item.draft)[0])
        if cells:
            counts[table] = counts.get(table, 0) + cells
    return counts


def reference_pending(edit: ScenarioEdit | None) -> list[str]:
    """기준 정보의 적용 전 편집 이름 — 「기준 정보 · UPEH 2칸」(지금 `pending_edit_labels` 꼴)."""
    if edit is None:
        return []
    from capa_simulation.api import reference_data

    rules = reference_data.rules()
    return [
        f"{REFERENCE_PAGE} · {rules[table].title} {cells:,}칸"
        for table, cells in _reference_counts(edit).items()
        if table in rules
    ]


def merged_active(item: PlanWorkspace, edit: ScenarioEdit | None) -> dict[str, Any]:
    """생산 계획 편집본 표에 기준 정보 편집본이 고친 표를 얹은 활성 dict. 둘이 같은 표를 고쳤으면
    `PlanError(409, both_changed)`."""
    from capa_simulation.api.production_plan import PlanError

    if edit is None or not edit.changed:
        return item.active
    overlap = sorted(item.changed_tables() & edit.changed)
    if overlap:
        raise PlanError(409, "both_changed", BOTH_CHANGED_TEXT.format(tables=", ".join(overlap)))
    tables = dict(item.active["tables"])
    for name in edit.changed:
        tables[name] = edit.active["tables"][name]
    return {**item.active, "tables": tables}


def drafts_on(source: CalcSource) -> tuple[PlanWorkspace | None, ScenarioEdit | None]:
    """요청한 사람 · 탭이 그 리비전 위에 쥔 편집본 둘(없으면 None) — 복제가 싣는다."""
    from capa_simulation.api import plan_workspace as pw

    user, tab = _who()
    plan = pw.BOOK.slot_item(user, tab)
    if plan is not None and plan.base.revision_id != source.revision_id:
        plan = None
    edit = scenario_edits.EDITS.find(user=user, tab=tab, revision_id=source.revision_id)
    return plan, edit


def carried_active(
    source: CalcSource, plan: PlanWorkspace | None, edit: ScenarioEdit | None
) -> dict[str, Any]:
    """복제가 싣는 활성 dict — 리비전(또는 생산 계획 편집본) 위에 기준 정보 편집 표를 얹는다(지금
    `ensure_active_scenario` — 저장하지 않은 편집을 포함한다)."""
    if plan is not None:
        return merged_active(plan, edit)
    if edit is None or not edit.changed:
        return source.active
    tables = dict(source.active["tables"])
    for name in edit.changed:
        tables[name] = edit.active["tables"][name]
    return {**source.active, "tables": tables}


def forget_carried(plan: PlanWorkspace | None, edit: ScenarioEdit | None) -> None:
    """복제가 실은 편집본을 버린다 — 새 시나리오가 올라오면 지금 앱도 편집본을 새로 짓는다."""
    from capa_simulation.api import plan_workspace as pw
    from capa_simulation.api import production_plan
    from capa_simulation.api import production_plan_view as view

    if plan is not None:
        for table in (view.PLAN_TABLE, view.YIELD_TABLE):
            production_plan._drop_grid(plan, table)
        pw.BOOK.close(plan.ws_id, plan.key.user)
    if edit is not None:
        drop_reference(edit, edit.user)


def _close_reference_grids(edit: ScenarioEdit) -> None:
    from capa_simulation.api import grid_drafts, reference_data

    with reference_data._LINKS_LOCK:
        links = [
            draft_id
            for draft_id, (edit_id, *_rest) in reference_data._LINKS.items()
            if edit_id == edit.edit_id
        ]
        for draft_id in links:
            reference_data._LINKS.pop(draft_id, None)
    for draft_id in links:
        grid_drafts.BOOK.close(draft_id, edit.user)


def drop_reference(edit: ScenarioEdit | None, user: str) -> None:
    """기준 정보 편집본과 그 표 초안을 버린다(저장에 실었거나 「변경을 버리고 불러오기」)."""
    if edit is None:
        return
    _close_reference_grids(edit)
    scenario_edits.EDITS.drop(edit.edit_id, user=user)


# --------------------------------------------------------------------------- 창구 일
def _who() -> tuple[str, str]:
    return scenario_edits.request_who()


def state(source_text: str | None) -> dict[str, Any]:
    """그 탭의 저장하지 않은 편집 · 적용 전 편집 이름 · 저장할 수 있나 · 팝업 글."""
    from capa_simulation.api import calc_entry, production_plan
    from capa_simulation.api import plan_workspace as pw
    from capa_simulation.api import production_plan_view as view
    from capa_simulation.auth import grades
    from capa_simulation.components.scenario_management import DISCARD_LOCK_HELP
    from capa_simulation.components.scenario_status import LOAD_MODE, SAVE_MODE

    user, tab = _who()
    ref = calc_entry.parse_source(source_text)
    revision_id = ref.ident if ref.kind == "revision" else None
    plan = pw.BOOK.slot_item(user, tab)
    pending: list[str] = []
    unsaved = False
    if plan is not None:
        unsaved = plan.unsaved or bool(plan.virtual)
        counts = production_plan._pending_counts(plan)
        pending += view.pending_names(counts, plan.staged is not None)
    edits = scenario_edits.EDITS.held(user=user, tab=tab)
    for edit in edits:
        if revision_id is not None and edit.revision_id != revision_id and not edit.changed:
            continue
        unsaved = unsaved or bool(edit.changed)
        pending += reference_pending(edit)
    texts = view.screen_texts()
    return {
        "unsaved": unsaved,
        "pending": pending,
        "can_save": grades.allowed("scenario.revision_save"),
        "texts": {
            "modes": [LOAD_MODE, SAVE_MODE],
            "discard": "변경을 버리고 불러오기",
            "discard_lock": DISCARD_LOCK_HELP,
            "pending_notice": (
                " 의 적용하지 않은 편집은 저장에 들어가지 않고, 저장·불러오기를 하면 사라집니다."
            ),
            **{key: value for key, value in texts.items() if key.startswith("save")},
        },
    }


def discard() -> dict[str, Any]:
    """그 탭의 두 책 편집본(모든 리비전)과 그 표 초안을 버린다."""
    from capa_simulation.api import plan_workspace as pw
    from capa_simulation.api import production_plan
    from capa_simulation.api import production_plan_view as view

    user, tab = _who()
    dropped = False
    plan = pw.BOOK.slot_item(user, tab)
    if plan is not None:
        for table in (view.PLAN_TABLE, view.YIELD_TABLE):
            production_plan._drop_grid(plan, table)
        pw.BOOK.close(plan.ws_id, user)
        dropped = True
    for edit in scenario_edits.EDITS.held(user=user, tab=tab):
        drop_reference(edit, user)
        dropped = True
    return {"discarded": dropped}


def save(body: Mapping[str, Any]) -> dict[str, Any]:
    """그 리비전의 편집본 둘을 한 리비전으로 — 생산 계획 신규 리비전 저장과 같은 판정 · 글."""
    from capa_simulation.api import production_plan

    source = body.get("source")
    item = production_plan._open_workspace(source if isinstance(source, str) else None)
    if body.get("expected_epoch") is None:
        body = {**body, "expected_epoch": item.epoch}
    return production_plan._refusable(item, lambda: production_plan.revision_save_sync(item, body))


# --------------------------------------------------------------------------- 창구
def _reply(data: Any) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data)


def _refuse(error: Any) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(error.status, error.code, error.message)


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > BODY_LIMIT:
        raise SaveError(413, "too_large", "보낸 글이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise SaveError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise SaveError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


def _guarded(error: Exception) -> JSONResponse:
    from capa_simulation.api import plan_workspace as pw
    from capa_simulation.api.calc_entry import SourceError
    from capa_simulation.api.grid_drafts import GridDraftError
    from capa_simulation.api.production_plan import PlanError

    if isinstance(error, (SaveError, PlanError, pw.WorkspaceError, SourceError, GridDraftError)):
        return _refuse(error)
    raise error


async def state_route(request: Request) -> JSONResponse:
    """GET /scenario-edits/state?source=revision:<id>."""
    try:
        data = await run_in_threadpool(state, request.query_params.get("source"))
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


async def discard_route(request: Request) -> JSONResponse:
    """POST /scenario-edits/discard — 「변경을 버리고 불러오기」 를 체크한 불러오기의 앞."""
    try:
        await _body(request)
        data = await run_in_threadpool(discard)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


async def save_route(request: Request) -> JSONResponse:
    """POST /scenario-edits/revision {source, name, note, discard_confirmed, from, to}."""
    try:
        body = await _body(request)
        data = await run_in_threadpool(save, body)
    except Exception as error:  # noqa: BLE001
        return _guarded(error)
    return _reply(data)


def routes() -> list[Route]:
    """`/api/v1` 아래에 꽂는 경로."""
    return [
        Route("/scenario-edits/state", state_route, methods=["GET"]),
        Route("/scenario-edits/discard", discard_route, methods=["POST"]),
        Route("/scenario-edits/revision", save_route, methods=["POST"]),
    ]
