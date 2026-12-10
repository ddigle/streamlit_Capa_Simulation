# Purpose: 필요 단축 일정 쓰기(기준선 · 누적 기록 · 최종 목표 · 공용 조건)를 저장소 함수로 받는다.

"""필요 단축 일정 쓰기(설계 `api-catalog.md` F23 ~ F30).

지금 화면 콜백(`shortening_progress_panel._save_baseline` · `_delete_baseline`,
`shortening_cumulative._save_record` · `_delete_record` · `_save_goal`,
`required_shortening_panel._save_month_range` · `_save_processes`)이 부르는 **같은 저장소 함수**를
부른다(결정 1 — 지금 화면에 다시 잇지 않는다). 등급은 서버가 본다 — 창구가 먼저
`write_gate.grade_refusal` 로 걸러 403(새 판은 누구나 창구를 바로 부를 수 있어 거절 한 번 =
감사 한 줄 — `audit/work.py`), 저장소의 벽(`@audited`)이 마지막으로 막는다. 쓴 뒤에는 지금
콜백이 비우는 캐시를 같이 비운다.

**「보인 계획 = 얼린 계획」**(설계 `screens-calc.md` 6장 ⑧) — 기준선 저장과 「이번 주 값 넣기」 로
남기는
기록은 브라우저가 본 계획을 받지 않고 서버가 **같은 질의로 계획을 다시 세워** 그것을 얼린다. 요청에
화면이 받은 계획 지문(`shortening_view.plan_token` · `screen_token`)을 싣고, 다시 세운 지문과
다르면(그 사이 남의 설비 · Cut-off · 시나리오 저장이 끼었거나 날이 바뀜) 쓰지 않고 409
`plan_changed`
다 — 「보지 않은 계획」 을 얼리지 않는다. 거절 규칙(샘플 fleet · 공식 발행 쌍 아님)도 서버가 본다.

두 번 누름은 화면이 단추를 잠가 막고, 서버도 거른다 — 기준선은 같은 질의 · 본문의 둘째 요청이 첫
답(`write_gate.once_per_body` — 창 밖은 저장소의 같은 이름 거절), 기록은 본 값(`expectedDays`) 대조,
목표는 본 version 대조(같은 값이면 「바뀐 것이 없음」).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api.write_gate import once_per_body, tab_wrote

PLAN_CHANGED: Final = (
    "화면을 연 뒤 계획이 바뀌었습니다(다른 사용자의 설비 · Cut-off · 시나리오 저장이나 날짜가 "
    "바뀜) — 새로 그린 화면을 보고 다시 누르세요."
)
DEFAULT_CHANGED: Final = (
    "화면을 연 뒤 고를 수 있는 기간 · 공정이 바뀌었습니다 — 새로 그린 화면을 보고 다시 누르세요."
)
_MONTHS_SOURCE: Final = "필요 단축 일정 조회 기간"
_PROCESSES_SOURCE: Final = "필요 단축 일정 공정 선택"
# 쓰기 본문 상한 — 기준선(이름 · 저장한 사람 · 계획 지문) · 기록 · 목표 · 공용 조회 조건(고를 수
# 있는 공정 이름 목록). 넘는 본문은 풀지 않고 413 이다(기준선 같은 본문 거름도 이 값으로 본다).
BODY_LIMIT: Final = 64 * 1024


class WriteRefused(Exception):
    """쓰지 않는다 — 창구가 상태 코드 · 코드 · 글로 낸다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _grade(action: str) -> None:
    """창구 앞 등급 판정 — 거절은 감사 한 줄(`grade_refusal`)과 403 거절 글."""
    from capa_simulation.api.write_gate import grade_refusal

    refused = grade_refusal(action)
    if refused is not None:
        raise WriteRefused(403, *refused)


async def _body(request: Request) -> Mapping[str, Any]:
    raw = await request.body()
    if len(raw) > BODY_LIMIT:
        raise WriteRefused(413, "too_large", "보낸 글이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise WriteRefused(422, "bad_body", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, Mapping):
        raise WriteRefused(422, "bad_body", "본문이 JSON 객체가 아닙니다.")
    return value


def _done(result: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"result": result, "message": message, **extra}


def _reopen(request: Request) -> Any:
    """같은 질의로 화면 재료를 다시 연다(계획을 다시 세운다)."""
    from capa_simulation.api import shortening_view

    try:
        return shortening_view.open_view(request.query_params)
    except shortening_view.ViewRequestError as error:
        raise WriteRefused(error.status, error.code, error.message) from error


def _error_text(exc: BaseException) -> str:
    from capa_simulation.page_bootstrap import bootstrap_error_message

    return bootstrap_error_message(exc)


# --------------------------------------------------------------------------- 기준선
def save_baseline(request: Request, body: Mapping[str, Any]) -> dict[str, Any]:
    """「기준선 저장」 — 다시 세운 계획(다섯 목표)을 얼린다(`freeze_plan` → 저장소)."""
    from capa_simulation.api import shortening_view
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        clear_shortening_baseline_cache,
        get_equipment_repository,
    )
    from capa_simulation.services.shortening_baseline import (
        BaselineNameInvalidError,
        BaselineNameTakenError,
        baseline_name_taken_message,
        freeze_plan,
        normalize_saved_by,
    )

    _grade("shortening.baseline")
    opened = _reopen(request)
    if opened.keyed is None:
        raise WriteRefused(409, "no_plan", "계획이 서지 않아 기준선을 저장하지 않습니다.")
    # 보인 계획 — 진척 비교가 기준선의 기준으로 바꿔 그렸으면 그 계획(지금 `_render_body` 가
    # 「기준선 저장」 문맥을 그 계획으로 다시 짓는다).
    from capa_simulation.api.shortening_progress_view import shown_keyed

    try:
        keyed = shown_keyed(opened, shortening_view.parse_ask(request.query_params))
    except shortening_view.ViewRequestError as error:
        raise WriteRefused(error.status, error.code, error.message) from error
    if str(body.get("token") or "") != shortening_view.plan_token(keyed):
        raise WriteRefused(409, "plan_changed", PLAN_CHANGED)
    refusal = shortening_view.baseline_refusal(opened)
    if refusal is not None:
        raise WriteRefused(409, "refused", refusal)
    saved_by = normalize_saved_by(body.get("savedBy"))
    try:
        draft = freeze_plan(
            keyed.plan,
            name=body.get("name"),
            provenance=shortening_view.provenance(opened, saved_by),
        )
        summary = get_equipment_repository(opened.equipment_db).save_shortening_baseline(draft)
        tab_wrote()
    except BaselineNameTakenError as exc:
        raise WriteRefused(
            409,
            "name_taken",
            "기준선을 저장하지 않았습니다 — " + baseline_name_taken_message(exc.name),
        ) from exc
    except BaselineNameInvalidError as exc:
        raise WriteRefused(422, "name_invalid", f"기준선을 저장하지 않았습니다 — {exc}") from exc
    except BOOTSTRAP_ERRORS as exc:
        raise WriteRefused(
            500, "save_failed", f"기준선을 저장하지 않았습니다 — {_error_text(exc)}"
        ) from exc
    clear_shortening_baseline_cache()
    return _done(
        "saved",
        f"기준선을 저장했습니다 — 「{summary.name}」. "
        "「진척 비교」에서 고르면 지금 결과와 견줍니다.",
        baseline={"id": summary.baseline_id, "name": summary.name},
    )


def delete_baseline(request: Request, body: Mapping[str, Any]) -> dict[str, Any]:
    """「기준선 지우기」 — 확인 체크가 있어야 지운다(지금 팝오버 규칙)."""
    from capa_simulation.api import shortening_view
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        clear_shortening_baseline_cache,
        get_equipment_repository,
        load_shortening_baselines,
    )

    _grade("shortening.baseline")
    if body.get("confirm") is not True:
        raise WriteRefused(422, "confirm", "「정말 지웁니다」를 체크한 뒤 지우세요.")
    baseline_id = str(request.path_params["baseline_id"])
    database = shortening_view.equipment_database()
    name = next(
        (s.name for s in load_shortening_baselines(database) if s.baseline_id == baseline_id),
        str(body.get("name") or baseline_id),
    )
    try:
        deleted = get_equipment_repository(database).delete_shortening_baseline(baseline_id)
        tab_wrote()
    except BOOTSTRAP_ERRORS as exc:
        raise WriteRefused(
            500, "delete_failed", f"기준선을 지우지 못했습니다 — {_error_text(exc)}"
        ) from exc
    clear_shortening_baseline_cache()
    if not deleted:
        return _done("unchanged", f"이미 지워진 기준선입니다 — 「{name}」. 목록을 다시 읽었습니다.")
    return _done("deleted", f"기준선을 지웠습니다 — 「{name}」.")


# --------------------------------------------------------------------------- 누적 진척 기록
def _week(request: Request) -> Any:
    from capa_simulation.services.shortening_progress_log import ProgressWeek

    try:
        return ProgressWeek.parse(str(request.path_params["week"]))
    except ValueError as error:
        raise WriteRefused(422, "bad_week", "주차 꼴이 아닙니다(예 26-W48).") from error


def _expected(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise WriteRefused(422, "bad_expected", "본 값 꼴이 아닙니다.")
    return int(value)


def _fill_snapshot(request: Request, token: str) -> Any:
    """「이번 주 값 넣기」 로 채운 기록의 스냅숏 — 같은 질의로 다시 세운 화면의 호기 표(지문
    대조)."""
    from capa_simulation.api import shortening_view
    from capa_simulation.services.required_shortening import level_percent
    from capa_simulation.services.shortening_progress_reasons import snapshot_draft

    opened = _reopen(request)
    if opened.keyed is None or not opened.plan.processes:
        raise WriteRefused(409, "no_plan", "지금 화면의 계획이 서지 않아 넣지 않습니다.")
    scope = opened.scope
    expected = shortening_view.screen_token(
        opened.keyed, level=opened.level, scope=scope, selected=bool(opened.selected)
    )
    if token != expected:
        raise WriteRefused(409, "plan_changed", PLAN_CHANGED)
    refusal = shortening_view.baseline_refusal(opened)
    if refusal is not None:
        raise WriteRefused(
            409, "refused", "기준선과 같은 까닭으로 지금 화면 값은 넣지 않습니다 — " + refusal
        )
    plan = opened.plan
    months = opened.months
    return snapshot_draft(
        plan.at(opened.level).units,
        scope,
        level_percent=level_percent(opened.level),
        basis=plan.basis,
        selected=bool(opened.selected),
        today=plan.today,
        months=(int(months[0]), int(months[-1])),
        cutoff_days=dict(plan.cutoff_days),
        provenance=shortening_view.provenance(opened),
    )


def save_record(request: Request, body: Mapping[str, Any]) -> dict[str, Any]:
    """기록 한 줄 넣기 · 고치기 — 그 주에서 본 값(`expectedDays`)과 저장소가 대조한다."""
    from capa_simulation.api import shortening_view
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        clear_shortening_progress_cache,
        get_equipment_repository,
    )
    from capa_simulation.services.shortening_progress_log import (
        ProgressLogConflictError,
        ProgressLogInvalidError,
        normalize_progress_days,
    )

    _grade("shortening.progress_log")
    week = _week(request)
    try:
        days = normalize_progress_days(body.get("days"))
    except ProgressLogInvalidError as exc:
        raise WriteRefused(422, "bad_days", _error_text(exc)) from exc
    expected = _expected(body.get("expectedDays"))
    token = body.get("fill")
    snapshot = _fill_snapshot(request, str(token)) if token else None
    database = shortening_view.equipment_database()
    try:
        wrote = get_equipment_repository(database).save_shortening_progress_entry(
            week,
            days,
            expected_days=expected,
            recorded_by=str(body.get("savedBy") or "").strip(),
            snapshot=snapshot,
        )
        tab_wrote()
    except ProgressLogConflictError as exc:
        clear_shortening_progress_cache()
        raise WriteRefused(409, "conflict", _error_text(exc)) from exc
    except BOOTSTRAP_ERRORS as exc:
        raise WriteRefused(
            500, "save_failed", f"기록을 저장하지 못했습니다 — {_error_text(exc)}"
        ) from exc
    clear_shortening_progress_cache()
    if not wrote:
        return _done(
            "unchanged", f"바뀐 것이 없습니다 — {week.label} 기록이 이미 {days:,}일입니다."
        )
    return _done("saved", f"누적 진척 기록을 저장했습니다 — {week.label} · {days:,}일.")


def delete_record(request: Request, body: Mapping[str, Any]) -> dict[str, Any]:
    """기록 한 줄 지우기 — 본 값으로 대조(본 적 없는 값은 지우지 않는다)."""
    from capa_simulation.api import shortening_view
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        clear_shortening_progress_cache,
        get_equipment_repository,
    )
    from capa_simulation.services.shortening_progress_log import ProgressLogConflictError

    _grade("shortening.progress_log")
    week = _week(request)
    expected = _expected(body.get("expectedDays"))
    database = shortening_view.equipment_database()
    try:
        deleted = get_equipment_repository(database).delete_shortening_progress_entry(
            week, expected_days=expected
        )
        tab_wrote()
    except ProgressLogConflictError as exc:
        clear_shortening_progress_cache()
        raise WriteRefused(409, "conflict", _error_text(exc)) from exc
    except BOOTSTRAP_ERRORS as exc:
        raise WriteRefused(
            500, "delete_failed", f"기록을 지우지 못했습니다 — {_error_text(exc)}"
        ) from exc
    clear_shortening_progress_cache()
    if not deleted:
        return _done("unchanged", f"이미 지워진 기록입니다 — {week.label}.")
    return _done("deleted", f"누적 진척 기록을 지웠습니다 — {week.label}.")


def save_goal(request: Request, body: Mapping[str, Any]) -> dict[str, Any]:
    """최종 목표 저장 · 지우기(`goal: null`) — 본 version 과 저장소가 대조한다."""
    from capa_simulation.api import shortening_view
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.equipment_cache import (
        clear_shortening_progress_cache,
        get_equipment_repository,
    )
    from capa_simulation.services.shortening_progress_log import (
        ProgressGoal,
        ProgressLogInvalidError,
        ProgressWeek,
        normalize_progress_days,
    )

    _grade("shortening.progress_goal")
    raw = body.get("goal")
    goal: ProgressGoal | None
    if raw is None:
        goal = None
    else:
        if not isinstance(raw, Mapping) or raw.get("days") is None or not raw.get("week"):
            raise WriteRefused(422, "goal_incomplete", "목표 일수와 목표 주차를 함께 적으세요.")
        try:
            goal = ProgressGoal(
                normalize_progress_days(raw["days"]), ProgressWeek.parse(str(raw["week"]))
            )
        except (ProgressLogInvalidError, ValueError) as exc:
            raise WriteRefused(422, "bad_goal", _error_text(exc)) from exc
    expected = _expected(body.get("expectedVersion"))
    if expected is None:
        # 본 version 없이는 대조할 수 없다 — 「대조 없음」(시드 · 스크립트 길)으로 쓰지 않는다(지금
        # 화면은 늘 expected_version 을 넘긴다 · 자동 갱신 설정 저장의 seen_missing 과 같은 꼴).
        from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE

        raise WriteRefused(409, "seen_missing", SEEN_MISSING_MESSAGE)
    database = shortening_view.equipment_database()
    try:
        version = get_equipment_repository(database).save_shortening_progress_goal(
            goal, expected_version=expected, saved_by=str(body.get("savedBy") or "").strip()
        )
        tab_wrote()
    except ProfileVersionConflict as exc:
        clear_shortening_progress_cache()
        raise WriteRefused(409, "conflict", _error_text(exc)) from exc
    except BOOTSTRAP_ERRORS as exc:
        raise WriteRefused(
            500, "save_failed", f"최종 목표를 저장하지 못했습니다 — {_error_text(exc)}"
        ) from exc
    clear_shortening_progress_cache()
    if version is None:
        return _done("unchanged", "바뀐 것이 없습니다 — 최종 목표가 그대로입니다.")
    message = (
        "누적 진척 최종 목표를 지웠습니다."
        if goal is None
        else f"누적 진척 최종 목표를 저장했습니다 — {goal.days:,}일 · {goal.week.label}."
    )
    return _done("saved", message, version=version)


# --------------------------------------------------------------------------- 공용 조회 조건
def save_filter(request: Request, body: Mapping[str, Any]) -> dict[str, Any]:
    """공용 조회 조건 — 기간(`start` · `end`) 또는 공정(`processes`). 관리자부터, 아래 등급은 쓰지
    않고 `skipped` 로 답한다(지금 화면은 세션에만 남긴다 — 화면 값은 브라우저가 든다).

    셋을 함께 실으면 조건 카드 「모두의 기본으로 저장」 단추다(`save_default`) — 새 화면은
    고르는 순간에는 이 창구를 부르지 않는다(12-07 개편 보드 shared-default (가))."""
    from capa_simulation.auth import request_context
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        clear_shortening_filter_cache,
        get_equipment_repository,
    )

    if not request_context.screen_allowed("shortening.filter_default"):
        return _done("skipped", "")
    opened = _reopen(request)
    if "processes" in body and "start" in body and "end" in body:
        return save_default(opened, body, picked=_picked_processes(request))
    database = opened.equipment_db
    try:
        repository = get_equipment_repository(database)
        if "processes" in body:
            selected = body.get("processes")
            visible = list(opened.ordered)
            if not isinstance(selected, list) or any(str(v) not in visible for v in selected):
                return _done("skipped", "")
            wrote = repository.save_shortening_filter_processes(
                [str(v) for v in selected], visible=visible, source=_PROCESSES_SOURCE
            )
            tab_wrote()
        else:
            start, end = body.get("start"), body.get("end")
            if start not in opened.month_options or end not in opened.month_options:
                return _done("skipped", "")
            wrote = repository.save_shortening_filter_months(start, end, source=_MONTHS_SOURCE)
            tab_wrote()
    except BOOTSTRAP_ERRORS:
        return _done("skipped", "")
    if wrote:
        clear_shortening_filter_cache()
    return _done("saved" if wrote else "unchanged", "")


def _picked_processes(request: Request) -> bool:
    """이 화면(세션)이 공정을 골랐나 — 화면 값 질의에 `processes` 가 실렸나(빈 목록 = 판을 비워
    「적용」 한 것도 고른 것). 고르지 않은 화면의 카드 공정은 공용 프로필에서 읽은 값이다."""
    from capa_simulation.api import shortening_view

    try:
        return shortening_view.parse_ask(request.query_params).processes is not None
    except shortening_view.ViewRequestError:
        return True


def save_default(opened: Any, body: Mapping[str, Any], *, picked: bool = True) -> dict[str, Any]:
    """「모두의 기본으로 저장」 — 화면에 보인 기간과 공정을 함께 공용 조회 조건으로 쓴다(지금
    콜백 `_save_month_range` · `_save_processes` 가 부르는 같은 저장소 함수 둘, 같은 출처 글).
    둘 다 지금 고를 수 있는 값이고 같은 질의(화면 값)로 다시 연 카드의 기간 · 공정과 같아야
    하며, 아니면 아무것도 쓰지 않는다(그 사이 시나리오 · 설비가 바뀜 · 새 카드가 오기 전 누름).
    결과는 지금 저장 단추처럼 알림 글로 답한다 — 창구가 사건 알림(FL)으로 싣는다. 공정을
    비우면 「미선택 = 목표 미달 공정 전체」 라 공용 설정 공정도 빈다(저장소
    `merge_filter_processes` 규칙 그대로).

    이 화면이 공정을 고르지 않았으면(`picked` 거짓 — 화면 값 질의에 공정이 없음) 공정 몫은 쓰지
    않는다(리드 L21 D7) — 카드 공정은 공용 프로필에서 읽은 값이라, 그 공정이 이 시나리오에서 모두
    고를 수 없어 판이 빈 채 누르면 빈 판 저장으로 공용 설정 공정이 지워진다. 그때 결과 글의 공정
    몫은 공용 설정에 남은 공정이다."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        clear_shortening_filter_cache,
        get_equipment_repository,
    )
    from capa_simulation.services.month_columns import month_label

    start, end, selected = body["start"], body["end"], body["processes"]
    visible = list(opened.ordered)
    months_ok = start in opened.month_options and end in opened.month_options
    if (
        not months_ok
        or not isinstance(selected, list)
        or any(str(v) not in visible for v in selected)
    ):
        raise WriteRefused(409, "filter_changed", DEFAULT_CHANGED)
    chosen = [str(v) for v in selected]
    # 보인 값 = 저장 값 — 같은 질의(화면 값)로 다시 연 카드의 기간 · 공정과 몸이 같아야 쓴다.
    # 고른 뒤 새 카드가 오기 전에 누른 몸(앞 카드 값)은 화면 값과 달라 쓰지 않는다.
    shown = (opened.months[0], opened.months[-1]) if opened.months else None
    if shown != (start, end) or chosen != list(opened.selected):
        raise WriteRefused(409, "filter_changed", DEFAULT_CHANGED)
    wrote_months = False
    try:
        repository = get_equipment_repository(opened.equipment_db)
        wrote_months = repository.save_shortening_filter_months(start, end, source=_MONTHS_SOURCE)
        wrote_processes = picked and repository.save_shortening_filter_processes(
            chosen, visible=visible, source=_PROCESSES_SOURCE
        )
        tab_wrote()
    except BOOTSTRAP_ERRORS as exc:
        if wrote_months:
            clear_shortening_filter_cache()  # 기간은 이미 썼다 — 새 세션이 옛 캐시를 읽지 않게
        raise WriteRefused(
            500, "save_failed", f"모두의 기본 조회 조건을 저장하지 못했습니다 — {_error_text(exc)}"
        ) from exc
    if not (wrote_months or wrote_processes):
        return _done("unchanged", "바뀐 것이 없습니다 — 모두의 기본 조회 조건이 그대로입니다.")
    clear_shortening_filter_cache()
    low, high = sorted((int(start), int(end)))
    kept = chosen if picked else [str(v) for v in getattr(opened.profile, "processes", ())]
    scope = f"공정 {len(kept)}개" if kept else "공정 전체"
    period = f"{month_label(low)} ~ {month_label(high)}"
    return _done("saved", f"모두의 기본 조회 조건을 저장했습니다 — {period} · {scope}.")


# --------------------------------------------------------------------------- 창구
Handler = Callable[[Request, Mapping[str, Any]], dict[str, Any]]


def event_note(kind: str, message: str) -> dict[str, Any]:
    """결과 알림 한 칸(지금 `flash.queue_flash` 가 내는 사건 알림 — 종류별 코드 `FL-01` ~ `FL-04`).
    화면은 봉투 맨 위 `alerts` 를 알림창 · Alarm 으로 보낸다(글 · 코드는 서버가 — 결정 4)."""
    from capa_simulation import alerts
    from capa_simulation.api.shortening_view import TITLE, VIEW

    code = alerts.FLASH_CODES[kind]
    return {
        "id": alerts.new_id(),
        "code": code,
        "kind": "event",
        "level": alerts.spec(code).level,
        "short": alerts.short_text(message),
        "full": message,
        "page": TITLE,
        "href": VIEW,
    }


_REFUSAL_KINDS: Final[Mapping[int, str]] = {403: "warning", 409: "warning", 422: "warning"}
# 업무 규칙 거절 — HTTP 오류가 아니라 200 응답의 `refusal` 칸이다(생산 계획 `REFUSALS` 와 같은 꼴 —
# 지금 화면도 그 자리 글 · 알림창 글일 뿐 화면 오류가 아니다). 같은 이름 · 이름 꼴 · 확인 체크 ·
# 계획 없음 · 샘플 fleet 같은 거절 규칙 · 적은 일수와 목표 꼴. 낡은 판(`plan_changed`) · 겹친
# 저장(`conflict`) · 요청 꼴(`bad_body` · `bad_week` · `bad_expected`) · 등급(403)은 4xx 그대로다.
BUSINESS_REFUSALS: Final = frozenset(
    {
        "name_taken",
        "name_invalid",
        "confirm",
        "no_plan",
        "refused",
        "bad_days",
        "goal_incomplete",
        "bad_goal",
    }
)


def refusal_body(error: WriteRefused) -> dict[str, Any]:
    """업무 규칙 거절의 200 봉투 — 결과 알림(FL-03)은 봉투 맨 위 `alerts`, 글은 `data.refusal`."""
    return {
        "data": {
            "result": "refused",
            "message": error.message,
            "refusal": {"code": error.code, "text": error.message},
        },
        "alerts": [event_note("warning", error.message)],
        "versions": {},
    }


def _route(handler: Handler) -> Callable[[Request], Any]:
    """비동기 껍질 — 본문만 읽고 처리는 스레드 풀 동기 함수 하나(스레드 로컬이 섞이지 않게)."""
    from starlette.concurrency import run_in_threadpool

    async def endpoint(request: Request) -> JSONResponse:
        from capa_simulation.api import shortening_view

        try:
            body = await _body(request)
            shortening_view.warm_imports()
            data = await run_in_threadpool(handler, request, body)
        except (WriteRefused, shortening_view.ViewRequestError) as error:
            if isinstance(error, WriteRefused) and error.code in BUSINESS_REFUSALS:
                return JSONResponse(refusal_body(error))
            kind = _REFUSAL_KINDS.get(error.status, "error")
            return JSONResponse(
                {
                    "data": None,
                    "alerts": [event_note(kind, error.message)],
                    "versions": {},
                    "error": error.code,
                    "message": error.message,
                },
                status_code=error.status,
            )
        message = str(data.get("message") or "")
        kind = "success" if data.get("result") in ("saved", "deleted") else "info"
        notes = [event_note(kind, message)] if message else []
        return JSONResponse({"data": data, "alerts": notes, "versions": {}})

    return endpoint


def routes() -> list[Route]:
    return [
        Route(
            "/shortening/baselines",
            once_per_body(_route(save_baseline), limit=BODY_LIMIT),
            methods=["POST"],
        ),
        Route("/shortening/baselines/{baseline_id}", _route(delete_baseline), methods=["DELETE"]),
        Route("/shortening/cumulative/weeks/{week}", _route(save_record), methods=["PUT"]),
        Route("/shortening/cumulative/weeks/{week}", _route(delete_record), methods=["DELETE"]),
        Route("/shortening/cumulative/goal", _route(save_goal), methods=["PUT"]),
        Route("/shortening/filter-profile", _route(save_filter), methods=["PUT"]),
    ]
