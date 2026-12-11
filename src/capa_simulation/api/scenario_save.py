# Purpose: 한 탭의 시나리오 편집본(생산 계획 · 기준 정보)을 보고 · 버리고 · 한 리비전에 담는다.

"""사이드바 시나리오 팝업의 편집본 창구(결정 7 · 9 — 지금 앱 `scenario_status` 팝업과 같은 동작).

지금 앱은 시나리오 편집본이 세션 칸 하나(`active_scenario`)라, 기준 정보 · 생산 계획에서 적용한
편집이 한 벌에 쌓이고 사이드바 시나리오 팝업의 「새 리비전 저장」 이 그 한 벌을 저장하며,
「불러오기」 는 저장하지 않은 편집이 있으면 「변경을 버리고 불러오기」 확인을 받아야 한다.

새 서버도 그 한 벌을 탭마다 하나 든다(`scenario_edits.EDITS` — 생산 계획 창구는 `plan_workspace`
이름으로 같은 편집본을 쓴다). 두 화면이 같은 표를 고쳐도 나중 적용이 앞 적용 위에 쌓이므로 저장할
때 합칠 것이 없다.

- **상태**(`GET /scenario-edits/state`): 그 탭의 저장하지 않은 편집 · 적용 전 편집 이름(지금
  `pending_edit_labels` 꼴 — 「PKG PLAN 3칸」 · 「기준 정보 · UPEH 2칸」) · 편집본 꼬리(번호 · 판)와
  팝업 글.
- **버리기**(`POST /scenario-edits/discard`): 「변경을 버리고 불러오기」 를 체크한 불러오기가
  리비전을 바꾸기 전에 부른다. 그 탭의 편집본과 두 화면 표 초안을 버린다(`FORGET_HOOKS`).
- **저장**(`POST /scenario-edits/revision`): 그 리비전의 편집본(없으면 그 탭이 그 리비전에 서
  있을 때만 리비전 그대로 연다)을 한 리비전으로 저장한다(`production_plan.revision_save_sync` —
  판정 · 대조 · 글이 지금 `_render_revision_save` 와 같다). 대조 값은 그 탭이 불러올 때 본
  최신이다(`save`).
- **버리면 사라지는 것**(`has_work` — 저장하지 않은 편집 · 적용 전 편집)은 한 판정이다. 팝업의
  「변경을 버리고 불러오기」 확인(화면 `needsDiscard`) · 확인 없이 누른 불러오기 거절
  (`scenario_mgmt` 불러오기 확인 창구) · 새로고침 뒤 이어 쓰기(`resume_source`)가 함께 쓴다 — 셋이
  어긋나면 확인 없이 편집이 버려지거나 편집 화면이 409 에 멈춘다.
- **새로고침 뒤 이어 쓰기**(`resume_source` — 상태 설계 3-3 권고): 탭 표지(sessionStorage)는
  새로고침에도 남고 편집본 열쇠는 (사람, 탭)이라 서버 편집본은 그대로다. 껍데기 첫 상태(아직
  리비전을 세우지 않은 탭 — 질의 `resume`)가 그 편집본의 리비전으로 서야 계산 화면은 편집본으로,
  편집 화면은 409 없이 이어진다. 버리면 사라지는 것이 없으면 지금처럼 최신 공식버전 · 프리셋이다.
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
from capa_simulation.api.write_gate import idempotent, once_per_body

if TYPE_CHECKING:
    from capa_simulation.api.calc_entry import CalcSource
    from capa_simulation.api.scenario_edits import ScenarioEdit

BODY_LIMIT: Final = 16 * 1024
REFERENCE_PAGE: Final = "기준 정보"


class SaveError(Exception):
    """창구가 그대로 상태 · 코드 · 글로 내는 거절."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 편집본 보기
def reference_edit(item: ScenarioEdit) -> ScenarioEdit:
    """생산 계획 편집본과 같은 탭의 기준 정보 편집본 — 한 벌이라 같은 편집본이다(옛 이름)."""
    return item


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


def reference_counts(edit: ScenarioEdit) -> dict[str, int]:
    """기준 정보 편집 표마다 적용 전 칸 수 — 바깥 틀 변경 목록(`shell_changes`)이 읽는 공개 이름."""
    return _reference_counts(edit)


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


def pending_names(held: ScenarioEdit) -> list[str]:
    """그 편집본의 적용 전 편집 이름 — 생산 계획(바닥 칸 · 붙여넣기 대기) 다음 기준 정보(지금
    `pending_edit_labels` 꼴 「PKG PLAN 3칸」 · 「기준 정보 · UPEH 2칸」)."""
    from capa_simulation.api import production_plan
    from capa_simulation.api import production_plan_view as view

    counts = production_plan._pending_counts(held)
    return [*view.pending_names(counts, held.staged is not None), *reference_pending(held)]


def has_work(held: ScenarioEdit) -> bool:
    """버리면 사라지는 것이 있나 — 저장하지 않은 편집(적용 · 붙여넣기 대기 · 가상 제품) 또는 적용 전
    편집(화면 `needsDiscard` 와 같은 몫 — `state` 의 `unsaved or pending`)."""
    return held.dirty or bool(pending_names(held))


def tab_has_work() -> bool:
    """요청한 사람 · 탭이 버리면 사라지는 것을 쥔 편집본을 들었나(탭 머리가 없으면 거짓)."""
    user, tab = _who()
    if tab == scenario_edits.NO_TAB:
        return False
    held = scenario_edits.EDITS.slot(user, tab)
    return held is not None and has_work(held)


# 껍데기 첫 상태가 이어 쓰기를 청하는 질의 이름 — 값은 브라우저가 그 탭에 적어 둔 마지막 계산
# 대상(`revision:<id>` · 없으면 빈 글), 곁 칸은 그때 조회기간.
RESUME_QUERY: Final = "resume"
RESUME_FROM: Final = "resume_from"
RESUME_TO: Final = "resume_to"


def resume_source(query: Mapping[str, str]) -> tuple[Any, str | None, str | None] | None:
    """껍데기 첫 상태(질의 `resume` — 아직 리비전을 세우지 않은 탭)가 열 계산 대상과 조회기간.

    그 탭이 버리면 사라지는 것을 쥔 편집본(`has_work`)을 들었으면 그 편집본(`draft:<번호>` — 머리 띠
    「미저장 변경」 이 첫 응답부터 선다)이다. 조회기간은 브라우저가 적어 둔 이 탭의 마지막 값이 그
    편집본 리비전의 것일 때만 그 값(바닥 칸 초안 · 붙여넣기 대기는 편집 기간에 묶여 기간이 바뀌면
    버려진다), 아니면 리비전 프리셋이다. 편집본이 없거나 버릴 것이 없으면 None — 지금처럼 최신
    공식버전 · 프리셋(새로고침 = 새 세션). 판정의 주인은 서버 편집본이다(브라우저 값은 조회기간
    힌트일 뿐 — 탭 복제 · 서버 재시작 뒤에는 편집본이 없어 무시된다)."""
    from capa_simulation.api.calc_entry import SourceRef

    user, tab = _who()
    if tab == scenario_edits.NO_TAB:
        return None
    held = scenario_edits.EDITS.slot(user, tab)
    if held is None or not has_work(held):
        return None
    start: str | None = None
    end: str | None = None
    if query.get(RESUME_QUERY) == f"revision:{held.revision_id}":
        start = query.get(RESUME_FROM) or None
        end = query.get(RESUME_TO) or None
        # 꼴이 깨진 힌트(손으로 고친 탭 저장소 등)는 버리고 프리셋 — 첫 상태가 422 로 막혀 탭이 서지
        # 못하는 일이 없게.
        if not all(_month_text(value) for value in (start, end) if value is not None):
            start = end = None
    return SourceRef("draft", held.edit_id), start, end


def note_first_state(source: CalcSource, latest: Mapping[str, str] | None = None) -> None:
    """껍데기 첫 상태(질의 `resume` — 화면이 아직 리비전을 세우지 않은 탭)가 탭을 세운 리비전을
    「불러온」 것으로 적는다(`scenario_edits.note_loaded`). 이어 쓰는 편집본이면 그 편집본이 든 본
    최신을 그대로 적는다 — 새로고침은 불러오기가 아니어서 지금 최신으로 바꾸면 그 사이 남의 저장을
    본 것이 된다. 그 밖(최신 공식버전)은 리비전을 열기 앞에서 읽은 최신(`latest` —
    `scenario_edits.latest_revisions`)이다 — 연 뒤에 읽으면 그 사이 남의 저장을 본 것으로 적는다
    (보수 — 그 사이 저장이 있으면 그 탭의 저장은 충돌이다). 그때 없던 시나리오(첫 시드가 연 자리에서
    섰다) · `latest` 를 주지 않은 부름은 지금 저장소의 최신이다.

    첫 상태는 탭마다 한 번이다(`scenario_edits` 머리말 — 화면은 리비전을 세우기 전에만 `resume`
    을 싣는다)."""
    if source.source.kind == "draft":
        user, tab = _who()
        held = scenario_edits.EDITS.find(user=user, tab=tab, revision_id=source.revision_id)
        if held is None or held.seen_latest is None:
            return
        scenario_edits.note_loaded(
            source.database, source.scenario_id, source.revision_id, held.seen_latest
        )
        return
    seen = None if latest is None else latest.get(source.scenario_id)
    scenario_edits.note_loaded(source.database, source.scenario_id, source.revision_id, seen)


def _month_text(value: str) -> bool:
    """「YYYYMM」 · 「YYYY-MM」 꼴의 달인가(`calc_entry._month` 가 받는 꼴)."""
    digits = value.replace("-", "").strip()
    return digits.isdigit() and len(digits) == 6 and 1 <= int(digits[4:]) <= 12


def merged_active(item: ScenarioEdit, edit: ScenarioEdit | None = None) -> dict[str, Any]:
    """저장 · 복제가 싣는 활성 dict — 두 화면 적용이 이미 한 벌에 쌓여 있다(옛 이름)."""
    return item.active


def drafts_on(source: CalcSource) -> tuple[ScenarioEdit | None, ScenarioEdit | None]:
    """요청한 사람 · 탭이 그 리비전 위에 쥔 편집본(없으면 None) — 복제가 싣는다. 옛 꼴(생산 계획 ·
    기준 정보 둘)대로 같은 편집본을 두 번 돌려준다."""
    user, tab = _who()
    held = scenario_edits.EDITS.find(user=user, tab=tab, revision_id=source.revision_id)
    return held, held


def load_forgotten(source: CalcSource) -> bool:
    """요청한 탭이 그 리비전을 불러온 기록이 서버에 없나 — 사이드바 저장이 `SEEN_MISSING_TEXT` 로
    막는 것과 같은 판정(쥔 편집본이 있으면 그 편집본이 든 본 최신, 없으면 그 탭의 불러오기 표지).
    참이면 화면에 보이던 편집이 서버에 없을 수 있어(서버가 다시 섰다 · 수명이 편집을 버렸다) 복제가
    편집 없이 서면 저장된 것처럼 보인다. 그 탭에 편집이 있었는지는 서버가 알 수 없다 — 편집본도
    같은 메모리에 있었다."""
    user, tab = _who()
    held = scenario_edits.EDITS.find(user=user, tab=tab, revision_id=source.revision_id)
    if held is not None:
        return held.seen_latest is None
    return scenario_edits.EDITS.seen_for(user, tab, source.revision_id) is None


def carried_active(
    source: CalcSource, plan: ScenarioEdit | None, edit: ScenarioEdit | None
) -> dict[str, Any]:
    """복제가 싣는 활성 dict — 리비전 위에 그 탭의 저장 안 한 편집(지금 `ensure_active_scenario` —
    저장하지 않은 편집을 포함한다)."""
    held = plan if plan is not None else edit
    return source.active if held is None else held.active


def forget_carried(plan: ScenarioEdit | None, edit: ScenarioEdit | None) -> None:
    """복제가 실은 편집본을 버린다 — 새 시나리오가 올라오면 지금 앱도 편집본을 새로 짓는다."""
    for held in {id(item): item for item in (plan, edit) if item is not None}.values():
        scenario_edits.EDITS.drop(held.edit_id, user=held.user)


def drop_reference(edit: ScenarioEdit | None, user: str) -> None:
    """편집본과 그 두 화면 표 초안을 버린다(저장에 실었거나 「변경을 버리고 불러오기」)."""
    if edit is not None:
        scenario_edits.EDITS.drop(edit.edit_id, user=user)


# --------------------------------------------------------------------------- 창구 일
def _who() -> tuple[str, str]:
    return scenario_edits.request_who()


def state(source_text: str | None) -> dict[str, Any]:
    """그 탭의 저장하지 않은 편집 · 적용 전 편집 이름 · 편집본 꼬리 · 저장할 수 있나 · 팝업 글."""
    from capa_simulation.api import calc_entry
    from capa_simulation.api import production_plan_view as view
    from capa_simulation.auth import request_context
    from capa_simulation.components.scenario_management import DISCARD_LOCK_HELP
    from capa_simulation.components.scenario_status import LOAD_MODE, SAVE_MODE

    user, tab = _who()
    calc_entry.parse_source(source_text)
    held = scenario_edits.EDITS.slot(user, tab)
    pending: list[str] = []
    unsaved = False
    draft: dict[str, Any] | None = None
    if held is not None:
        unsaved = held.unsaved or bool(held.virtual)
        pending += pending_names(held)
        draft = {
            "id": held.edit_id,
            "epoch": held.epoch,
            "revision_id": held.revision_id,
            "unsaved": held.unsaved,
        }
    texts = view.screen_texts()
    return {
        "unsaved": unsaved,
        "pending": pending,
        "draft": draft,
        "can_save": request_context.screen_allowed("scenario.revision_save"),
        "texts": {
            "modes": [LOAD_MODE, SAVE_MODE],
            "discard": "변경을 버리고 불러오기",
            "discard_lock": DISCARD_LOCK_HELP,
            "pending_notice": (
                " 의 적용하지 않은 편집은 저장에 들어가지 않고, 저장·불러오기를 하면 사라집니다."
            ),
            # 「편집 되돌리기」 — 저장하지 않은 편집이 있을 때만 불러오기 곁에 선다(지금
            # scenario_status 팝업).
            "reset": "편집 되돌리기",
            "reset_help": (
                "저장하지 않은 모든 화면의 편집을 버리고 올라와 있는 리비전으로 되돌립니다."
            ),
            "reset_done": "저장하지 않은 편집을 버렸습니다.",
            **{key: value for key, value in texts.items() if key.startswith("save")},
        },
    }


def discard() -> dict[str, Any]:
    """그 탭의 편집본과 두 화면 표 초안을 버린다(초안은 `FORGET_HOOKS` 가 닫는다)."""
    user, tab = _who()
    held = scenario_edits.EDITS.slot(user, tab)
    if held is None:
        return {"discarded": False}
    scenario_edits.EDITS.drop(held.edit_id, user=user)
    return {"discarded": True}


# 리비전 프리셋에 싣는 표준 목표 여섯 칸(B04 — 지금 `capture_scenario_preset` 이 세션 칸에서 읽는
# 것).
STANDARD_TARGET_FIELDS: Final = (
    "start",
    "end",
    "processes",
    "show_detail",
    "detail_level",
    "output_metric",
)


def standard_target_fields(raw: Any) -> dict[str, Any] | None:
    """본문 `standard_target`(그 탭이 표준 목표 화면에서 푼 여섯 칸) → `ScenarioPreset` 칸. 비면
    None —
    그 탭이 이 리비전에서 표준 목표를 연 적이 없으면 불러온 프리셋 그대로다(지금 「한 번도 열지 않은
    세션이 저장해도 직전 설정이 날아가지 않게」). 꼴이 다르면 `SaveError` 422."""
    from datetime import date

    if raw is None:
        return None
    if not isinstance(raw, Mapping) or set(raw) != set(STANDARD_TARGET_FIELDS):
        raise SaveError(422, "bad_standard_target", "표준 목표 칸 꼴이 다릅니다.")

    def day(value: Any) -> date | None:
        if value is None:
            return None
        try:
            return date.fromisoformat(str(value))
        except ValueError as error:
            raise SaveError(
                422, "bad_standard_target", f"표준 목표 조회일이 날짜가 아닙니다: {value}"
            ) from error

    processes = raw["processes"]
    if not isinstance(processes, list) or not all(isinstance(item, str) for item in processes):
        raise SaveError(422, "bad_standard_target", "표준 목표 공정 꼴이 다릅니다.")
    return {
        "standard_target_start_date": day(raw["start"]),
        "standard_target_end_date": day(raw["end"]),
        "standard_target_processes": tuple(
            dict.fromkeys(item.strip() for item in processes if item.strip())
        ),
        "standard_target_show_detail": bool(raw["show_detail"]),
        "standard_target_detail_level": str(raw["detail_level"]),
        "standard_target_output_metric": str(raw["output_metric"]),
    }


def save(body: Mapping[str, Any]) -> dict[str, Any]:
    """그 리비전의 편집본을 한 리비전으로 — 생산 계획 신규 리비전 저장과 같은 판정 · 글. 본문
    `standard_target` 이 있으면 새 리비전 프리셋의 표준 목표 여섯 칸을 그것으로(B04).

    같은 누름의 둘째 요청(같은 본문)은 창구 감싸개(`write_gate.once_per_body`)가 첫 답으로 돌려준다.
    **대조**는 그 탭이 그 리비전을 불러올 때 본 최신이다(지금 `_render_revision_save` 의
    `seen_latest_revision_id` — 규칙 5장 25). 그 탭이 그 리비전 위에 편집본을 쥐지 않았고 그
    리비전에 서 있지도 않으면(창 밖에 다시 보낸 같은 누름 — 첫 저장이 탭을 새 리비전으로 옮겼다 ·
    불러오지 않은 탭 · 서버가 다시 선 뒤 표지가 없는 탭 — 그 리비전이 지금 최신이어도) 편집본을 짓지
    않고 `SEEN_MISSING_TEXT` 로 거절한다 — 지으면 그 탭이 쥔 새 리비전 편집본을 버리고, 옛 리비전
    내용이 새 최신으로 서 첫 저장을 말없이 되돌린다.
    팝업은 편집본 판(`expected_epoch`)을 싣지 않는다(화면 몫 — 실으면 대조한다). 서버 판으로 채워
    대조한 척하지 않는다."""
    from capa_simulation.api import production_plan
    from capa_simulation.api.write_gate import grade_refusal

    # 등급 벽이 먼저다(열람에게 「다시 불러와」 가 아니라 등급 거절) — 저장 몫도 한 번 더 본다.
    refused = grade_refusal("scenario.revision_save")
    if refused is not None:
        raise production_plan.PlanError(403, *refused)
    body = {**body, "standard_target": standard_target_fields(body.get("standard_target"))}
    source = body.get("source")
    base = production_plan._open_base(source if isinstance(source, str) else None)
    user, tab = _who()
    held = scenario_edits.EDITS.find(user=user, tab=tab, revision_id=base.revision_id)
    if held is None and scenario_edits.EDITS.seen_for(user, tab, base.revision_id) is None:
        return {"refusal": {"code": "seen_missing", "text": scenario_edits.SEEN_MISSING_TEXT}}
    item = scenario_edits.open_for(base)
    return production_plan._refusable(
        item, lambda: production_plan.revision_save_sync(item, body, screen_epoch=False)
    )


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
        Route(
            "/scenario-edits/revision",
            once_per_body(idempotent(save_route), limit=BODY_LIMIT),
            methods=["POST"],
        ),
    ]
